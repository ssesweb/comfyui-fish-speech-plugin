import os
import sys
import torch
import requests
import json
import tempfile
import gradio_client
from gradio_client import Client, handle_file
from pathlib import Path
import shutil # 新增导入，用于文件复制
import uuid # 新增导入，用于生成唯一文件名
import folder_paths # 新增导入，用于获取ComfyUI的路径

class FishSpeechAPINode:
    """Fish Speech API 调用节点"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"multiline": True, "default": "请输入要转换的文本"}),
                "reference_audio": ("STRING", {"default": ""}),
                "api_url": ("STRING", {"default": "http://127.0.0.1:7860/"}),
                "reference_text": ("STRING", {"multiline": True, "default": "(hesitating)\n希望鹿鸣2024年比2023年更开心\n(excited) \n嗯，谢谢你，也希望你能更开心哦，过去的一年里面也有很多开心的时候呢"}),
                "chunk_length": ("INT", {"default": 300, "min": 0, "max": 1000, "step": 10}),
                "top_p": ("FLOAT", {"default": 0.8, "min": 0.1, "max": 1.0, "step": 0.1}),
                "repetition_penalty": ("FLOAT", {"default": 1.1, "min": 1.0, "max": 2.0, "step": 0.1}),
                "temperature": ("FLOAT", {"default": 0.8, "min": 0.1, "max": 2.0, "step": 0.1}),
                "seed": ("INT", {"default": 0}),
            }
        }
    
    # 修改 RETURN_TYPES 和 RETURN_NAMES，同时输出路径和AUDIO数据
    RETURN_TYPES = ("STRING", "AUDIO")
    RETURN_NAMES = ("audio_path", "audio_data")
    FUNCTION = "call_fish_speech"
    CATEGORY = "语音生成/Fish Speech"
    OUTPUT_NODE = True # 仍然是输出节点，可以同时提供UI预览

    def call_fish_speech(self, text, reference_audio, api_url, reference_text, 
                        chunk_length, top_p, repetition_penalty, temperature, seed):
        
        output_audio_path_str = "" # 用于返回完整路径字符串
        audio_data_for_comfyui = None # 用于返回ComfyUI的AUDIO字典

        try:
            api_url = api_url.rstrip('/')
            if not api_url.startswith('http'):
                api_url = f"http://{api_url}"
            
            client = Client(api_url)
            
            if reference_audio and os.path.exists(reference_audio):
                ref_audio = handle_file(reference_audio)
            else:
                ref_audio = None
            
            result = client.predict(
                text=text,
                reference_id="",
                reference_audio=ref_audio,
                reference_text=reference_text,
                max_new_tokens=0,
                chunk_length=chunk_length,
                top_p=top_p,
                repetition_penalty=repetition_penalty,
                temperature=temperature,
                seed=seed,
                use_memory_cache="on",
                api_name="/partial"
            )
            
            if result and isinstance(result, tuple) and len(result) > 0:
                gradio_temp_audio_path = result[0] # 这是Gradio服务返回的临时路径
                
                if os.path.exists(gradio_temp_audio_path):
                    # 1. 将Gradio的临时音频文件复制到ComfyUI的输出目录
                    output_dir = folder_paths.get_output_directory()
                    os.makedirs(output_dir, exist_ok=True) # 确保输出目录存在

                    # 生成一个唯一的输出文件名，保留原始扩展名
                    original_filename = os.path.basename(gradio_temp_audio_path)
                    # 确保文件名合法，避免路径问题
                    safe_original_filename = "".join(c for c in original_filename if c.isalnum() or c in ('.', '_', '-')).rstrip('.')
                    if not safe_original_filename:
                        safe_original_filename = "audio.wav" # 兜底
                    
                    unique_filename = f"fish_speech_{uuid.uuid4().hex}_{safe_original_filename}"
                    
                    output_audio_path_str = os.path.join(output_dir, unique_filename)
                    shutil.copy(gradio_temp_audio_path, output_audio_path_str)
                    
                    # 2. 构建ComfyUI的AUDIO类型字典
                    # subfolder应该为空字符串，因为文件直接存储在ComfyUI的根输出目录
                    audio_data_for_comfyui = {
                        "filename": unique_filename,
                        "subfolder": "", # 修正：subfolder应为空字符串，文件直接在output根目录
                        "type": "output"
                    }

                    
                    # 返回UI预览和两个输出
                    return {"ui": {"audio": [audio_data_for_comfyui]}, 
                            "result": (output_audio_path_str, audio_data_for_comfyui)}
            
            # 如果生成失败，返回空路径和None音频数据
            return {"ui": {}, "result": ("", None)}
            
        except Exception as e:
            print(f"调用Fish Speech API失败: {str(e)}") # 打印错误信息
            # 异常发生时，也返回空路径和None音频数据
            return {"ui": {}, "result": ("", None)}



class LLMCallNode:
    """LLM调用节点（用于系统提示词处理）"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "input_text": ("STRING", {"multiline": True, "default": "请输入文本"}),
                "api_base_url": ("STRING", {"default": "https://open.bigmodel.cn/api/paas/v4"}),
                "api_key": ("STRING", {"default": ""}),
                "model_name": ("STRING", {"default": "GLM-4-Flash"}),
            },
            "optional": {
                "system_prompt": ("STRING", {"multiline": True, "default": "请将输入的内容转换为带情绪标记的文本格式"}),
            }
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("processed_text",)
    FUNCTION = "call_llm"
    CATEGORY = "语音生成/LLM处理"

    def call_llm(self, input_text, api_base_url, api_key, model_name, system_prompt=""):
        if not api_key:
            return (input_text,)
        
        try:
            headers = {
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}'
            }
            
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": input_text})
            
            payload = {
                "model": model_name,
                "messages": messages,
                "temperature": 0.7,
                "top_p": 0.9,
                "max_tokens": 1000
            }
            
            response = requests.post(
                f"{api_base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('choices') and len(data['choices']) > 0:
                    result = data['choices'][0]['message']['content']
                    return (result,)
            
            return (input_text,)
            
        except Exception as e:
            print(f"LLM调用失败: {e}")
            return (input_text,)

class AudioInputNode:
    """音频输入节点"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio_path": ("STRING", {"default": ""}),
            }
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("audio_path",)
    FUNCTION = "load_audio"
    CATEGORY = "语音生成/输入"

    def load_audio(self, audio_path):
        if audio_path and os.path.exists(audio_path):
            return (audio_path,)
        return ("",)

class SystemPromptNode:
    """系统提示词节点"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "prompt_text": ("STRING", {"multiline": True, "default": "请将输入的内容转换为带情绪标记的文本格式\n可用的情绪标记符号包括：(angry), (sad), (excited), (surprised)等"}),
            }
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("system_prompt",)
    FUNCTION = "get_prompt"
    CATEGORY = "语音生成/提示词"

    def get_prompt(self, prompt_text):
        return (prompt_text,)

class APISetupNode:
    """API设置节点"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "fish_speech_url": ("STRING", {"default": "http://127.0.0.1:7860/"}),
                "llm_api_url": ("STRING", {"default": "https://open.bigmodel.cn/api/paas/v4"}),
                "llm_api_key": ("STRING", {"default": ""}),
                "llm_model": ("STRING", {"default": "GLM-4-Flash"}),
            }
        }
    
    RETURN_TYPES = ("STRING", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("fish_speech_url", "llm_api_url", "llm_api_key", "llm_model")
    FUNCTION = "setup_api"
    CATEGORY = "语音生成/API设置"

    def setup_api(self, fish_speech_url, llm_api_url, llm_api_key, llm_model):
        return (fish_speech_url, llm_api_url, llm_api_key, llm_model)
class LoadAudioNode:
    """音频加载节点（用于预览）"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio_path": ("STRING", {"default": ""}),
            }
        }
    
    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "load_audio"
    CATEGORY = "语音生成/输入"

    def load_audio(self, audio_path):
        if audio_path and os.path.exists(audio_path):
            # 返回音频文件路径，ComfyUI会处理音频预览
            return (audio_path,)
        return ("",)


class PreviewAudioNode:
    """音频预览节点"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",), # ComfyUI的AUDIO类型在节点间传递时是一个字典
            }
        }
    
    RETURN_TYPES = ()
    FUNCTION = "preview_audio"
    CATEGORY = "语音生成/输出"
    OUTPUT_NODE = True

    def preview_audio(self, audio):
        # ComfyUI的AUDIO类型（字典）可以直接传递给UI进行预览
        # 前端会根据字典中的filename, subfolder, type等信息构建正确的URL
        if audio: # 检查audio是否为空或None，字典在非空时为True
            return {"ui": {"audio": [audio]}}
        return {"ui": {}}

class AudioOutputNode:
    """音频输出节点"""
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio_path": ("STRING", {}),
            }
        }
    
    RETURN_TYPES = ()
    FUNCTION = "output_audio"
    CATEGORY = "语音生成/输出"
    OUTPUT_NODE = True

    def output_audio(self, audio_path):
        if audio_path and os.path.exists(audio_path):
            return {"ui": {"audio": [audio_path]}}
        return {"ui": {}}

# 节点注册
NODE_CLASS_MAPPINGS = {
    "FishSpeechAPINode": FishSpeechAPINode,
    "LLMCallNode": LLMCallNode,
    "AudioInputNode": AudioInputNode,
    "LoadAudioNode": LoadAudioNode,  # 新增
    "PreviewAudioNode": PreviewAudioNode,  # 新增
    "SystemPromptNode": SystemPromptNode,
    "APISetupNode": APISetupNode,
    "AudioOutputNode": AudioOutputNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "FishSpeechAPINode": "Fish Speech API调用",
    "LLMCallNode": "LLM调用处理",
    "AudioInputNode": "音频输入",
    "LoadAudioNode": "加载音频",  # 新增
    "PreviewAudioNode": "预览音频",  # 新增
    "SystemPromptNode": "系统提示词",
    "APISetupNode": "API设置",
    "AudioOutputNode": "音频输出",
}
