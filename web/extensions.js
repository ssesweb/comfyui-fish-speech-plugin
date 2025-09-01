import { app } from "../../scripts/app.js";

// 注册自定义节点类别
app.registerExtension({
    name: "comfyui.fish-speech-plugin",
    async beforeRegisterNodeDef(nodeType, nodeData, app) {
        if (nodeData.name === "FishSpeechAPINode") {
            // 自定义节点样式
        }
    },
});

// 添加节点菜单
const addMenu = app.ui.menu.getMenu("add");
if (addMenu) {
    addMenu.addItem({
        title: "语音生成",
        hasSubmenu: true,
        submenu: {
            items: [
                {
                    title: "Fish Speech API调用",
                    callback: () => {
                        app.graph.addNode("FishSpeechAPINode");
                    }
                },
                {
                    title: "LLM调用处理",
                    callback: () => {
                        app.graph.addNode("LLMCallNode");
                    }
                },
                {
                    title: "音频输入",
                    callback: () => {
                        app.graph.addNode("AudioInputNode");
                    }
                },
                {
                    title: "加载音频",  // 新增
                    callback: () => {
                        app.graph.addNode("LoadAudioNode");
                    }
                },
                {
                    title: "预览音频",  // 新增
                    callback: () => {
                        app.graph.addNode("PreviewAudioNode");
                    }
                },
                {
                    title: "系统提示词",
                    callback: () => {
                        app.graph.addNode("SystemPromptNode");
                    }
                },
                {
                    title: "API设置",
                    callback: () => {
                        app.graph.addNode("APISetupNode");
                    }
                },
                {
                    title: "音频输出",
                    callback: () => {
                        app.graph.addNode("AudioOutputNode");
                    }
                }
            ]
        }
    });
}
