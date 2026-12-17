# Gửi lệnh qua ScriptableRenderContext và kiểm tra kết quả từng camera trong Frame Debugger

> **Chương:** Tự viết render pipeline  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi với C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một scene Unity có hai camera: `MainCamera` hiển thị gameplay và `PreviewCamera` nhìn một mô hình trên RenderTexture. Khi chuyển từ pipeline mặc định sang Scriptable Render Pipeline (SRP) tự viết, Game view chỉ thấy màu nền, RenderTexture không cập nhật, còn Frame Debugger không hiện draw event mà bạn mong đợi. Một lỗi khác: camera chính hiển thị opaque mesh nhưng các vật trong suốt bị biến mất, dù mesh, material và camera đều đang bật.

Để sửa đúng, cần hiểu **lệnh render đang được gửi đi đâu, theo thứ tự nào và cho camera nào**. Với một SRP tối giản, `ScriptableRenderContext` là giao diện để yêu cầu culling, thiết lập thuộc tính camera, vẽ renderer/skybox và thực thi các `CommandBuffer`. Chỉ tạo CommandBuffer chưa khiến nó được xử lý: pipeline phải **ExecuteCommandBuffer**, gửi các draw requests, rồi **Submit** đúng cách.

Bài này xây một pipeline học tập, cố ý **chưa làm lighting, shadows hay post-processing**. Nó giúp bạn nhìn rõ tiến trình **mỗi camera** trong Unity Frame Debugger, giải thích nguyên nhân khi output khác kỳ vọng và thiết lập cách kiểm chứng trước khi mở rộng render pipeline cho game thật.

**Giới hạn phiên bản:** ví dụ mã dựa trên mô hình context-based SRP và chữ ký `Render(ScriptableRenderContext, Camera[])` quen thuộc ở các dòng Unity LTS trước RenderGraph. Một số bản Unity mới, đặc biệt các phiên bản Unity 6/RenderGraph và package SRP Core, có overload, cảnh báo deprecated hoặc quy ước callback khác. Nếu dự án dùng API khác, cần điều chỉnh chữ ký/render path theo **chính Editor + SRP package version** của dự án; không ghép API RenderGraph/URP Renderer Feature với đoạn context-based như thể chúng là một hệ. Các hình/giá trị ví dụ trong bài không phải kết quả Unity build đã được đo thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `RenderPipelineAsset`, `RenderPipeline`, `ScriptableRenderContext` và `CommandBuffer`.
2. Giải thích chuỗi **Camera → Culling → SetupCameraProperties → Clear → Opaque → Skybox → Transparent → Submit**.
3. Viết asset SRP tối giản và gắn vào Graphics/Quality Settings đúng chỗ.
4. Tạo một shader có `LightMode = SRPDefaultUnlit` để được pipeline tối giản vẽ.
5. Gọi `Camera.TryGetCullingParameters` và `context.Cull` rồi dùng `CullingResults` đúng cho camera hiện tại.
6. Biết khi nào gọi `context.SetupCameraProperties(camera)` và vì sao không thể dùng ma trận một camera để vẽ camera khác.
7. Sử dụng `CommandBufferPool.Get/Release` và `context.ExecuteCommandBuffer` để clear render target.
8. Dùng `DrawingSettings`, `FilteringSettings`, `SortingSettings` để tách opaque/transparent.
9. Hiểu vì sao `context.DrawSkybox` chỉ nên chạy khi camera cần skybox.
10. Gọi `context.Submit()` theo nhịp đủ dễ phân biệt camera trong Frame Debugger.
11. Kiểm tra Frame Debugger theo **camera, event, target, shader pass, draw và trạng thái**.
12. Chẩn đoán màn hình đen, vật mất, layer sai, thứ tự blend sai hoặc camera render texture không cập nhật.
13. Phân biệt thông tin Frame Debugger với CPU/GPU profiling và kiểm thử trên player thiết bị đích.
14. Đánh giá giới hạn của sample trước khi mở rộng sang lighting/shadows/RenderGraph/XR.

## 2. Mô hình tư duy: render context không phải màn hình

### 2.1. Ai chịu trách nhiệm phần nào?

| Thành phần | Vai trò trong bài | Không nên hiểu nhầm |
| --- | --- | --- |
| `RenderPipelineAsset` | Asset cấu hình/khởi tạo một instance `RenderPipeline`. | Không tự vẽ scene trong Inspector. |
| `RenderPipeline` | Điều phối render cho tập camera được Unity chuyển vào. | Không mặc nhiên có tính năng URP/HDRP. |
| `ScriptableRenderContext` | Giao diện lập lịch culling/draw/command buffer cho render loop. | Không phải một RenderTexture và không chứa trực tiếp pixels mà bạn đọc bằng C#. |
| `Camera` | View/projection, clear flags, target và culling mask. | Có camera trong scene chưa đủ; pipeline phải xử lý nó. |
| `CullingResults` | Những đối tượng/đèn Unity xác định là có thể nhìn thấy với culling parameters. | Culling pass không đồng nghĩa mọi object sẽ được vẽ. |
| `CommandBuffer` | Danh sách lệnh đồ họa như clear, đặt target, đổi global shader state. | Tạo/ghi lệnh chưa đủ; cần ExecuteCommandBuffer. |
| `DrawingSettings` | Chọn shader pass tags, sorting criteria và tùy chọn per-object data. | Không chọn layer/queue một mình. |
| `FilteringSettings` | Giới hạn render queue/layer/renderer eligibility. | Không tự sort renderer. |
| `context.DrawRenderers` | Gửi yêu cầu vẽ renderers phù hợp từ CullingResults. | Không tự thay thế camera setup, clear hay Submit. |
| `context.Submit` | Gửi các công việc đã được ghi/lập lịch cho hệ render để xử lý. | Không có nghĩa GPU hoàn tất mọi lệnh trước khi hàm trả về. |

### 2.2. Luồng một frame có hai camera

```mermaid
flowchart TD
    A["Unity gọi Render(context, cameras)"] --> B{"Còn camera hợp lệ?"}
    B -- "Có" --> C["TryGetCullingParameters(camera)"]
    C --> D["context.Cull(ref params)"]
    D --> E["context.SetupCameraProperties(camera)"]
    E --> F["ExecuteCommandBuffer: Clear theo clearFlags"]
    F --> G["DrawRenderers: opaque + CommonOpaque"]
    G --> H{"clearFlags = Skybox?"}
    H -- "Có" --> I["context.DrawSkybox(camera)"]
    H -- "Không" --> J["Bỏ qua skybox"]
    I --> K["DrawRenderers: transparent + CommonTransparent"]
    J --> K
    K --> L["context.Submit()"]
    L --> B
    B -- "Không" --> M["Hoàn thành lượt render"]
```

Đây là thứ tự **cố tình đơn giản** của bài. SRP thật có thể thêm shadow maps, depth prepass, multiple render targets, post effects, opaque textures, render graph, UI, XR và các bước đồng bộ tài nguyên. Mục đích hiện tại là làm cho mỗi bước **có thể kiểm tra bằng Frame Debugger**.

### 2.3. Hai kiểu gửi việc khác nhau

**Cách 1 — context API trực tiếp**, chẳng hạn:

```csharp
var culling = context.Cull(ref cullingParameters);
context.SetupCameraProperties(camera);
context.DrawRenderers(
    culling, ref drawingSettings, ref filteringSettings);
context.DrawSkybox(camera);
context.Submit();
```

**Cách 2 — ghi lệnh vào CommandBuffer rồi giao cho context**:

```csharp
CommandBuffer cmd = CommandBufferPool.Get("GAME_UNITY/Clear");
cmd.ClearRenderTarget(
    true, true, Color.black);

context.ExecuteCommandBuffer(cmd);
cmd.Clear();
CommandBufferPool.Release(cmd);

context.Submit();
```

Các ví dụ này chỉ minh họa API, **không phải hai vòng render hoàn chỉnh**. `ClearRenderTarget` thêm lệnh vào buffer; `ExecuteCommandBuffer` chuyển các lệnh đó vào context; `Submit` khiến context gửi công việc đã lập lịch xuống tầng render. `CommandBufferPool.Release` được gọi **sau ExecuteCommandBuffer**, không giữ buffer đang dùng qua frame khác.

**Không đồng nhất ExecuteCommandBuffer với Submit.** Có thể có nhiều lần ExecuteCommandBuffer và DrawRenderers trước một Submit. Ngược lại, một Submit chỉ có clear mà không gửi draw nào sẽ tạo ra một output có màu nền nhưng **không có mesh**.

## 3. Tạo scene thí nghiệm cho từng camera

### 3.1. Game scene có hai output

Tạo scene `SRPFrameTraceLab` và các GameObject sau:

| Object | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| `MainCamera` | Perspective, depth 0, clear flags **Solid Color**, background xanh đậm. | Output chính Game view. |
| `PreviewCamera` | Perspective hoặc Orthographic, depth 1, clear flags **Solid Color**, target texture `RT_Preview`. | Output độc lập vào RenderTexture. |
| `OpaqueCube` | Cube ở (0,0,5) với material dùng shader ở mục 6. | Draw opaque dễ nhận biết. |
| `TransparentQuad` | Quad ở gần camera hơn, transparent material cùng SRP pass tag. | Kiểm transparent queue/blending. |
| `LayerOnlyPreview` | Sphere thuộc layer `PreviewOnly`. | Kiểm camera culling masks. |
| `DirectionalLight` | Có thể để trong scene nhưng sample **chưa xử lý lighting**. | Chứng minh mesh vẫn có màu dù chưa render light. |
| `RT_Preview` | RenderTexture 512 × 512. | Xem output riêng qua Inspector/RawImage khi hệ UI được hỗ trợ. |

Với camera thông thường nhìn về hướng +Z, đặt `OpaqueCube` đủ gần trong near/far planes và không bị vật khác che. Tắt post-processing, shadow expectations và các URP-specific effects khi kiểm sample vì pipeline này **không tự triển khai chúng**.

**Không lấy việc có hai camera làm bằng chứng rằng cả hai đều được vẽ.** Bạn phải xác nhận pipeline nhận cả hai camera trong lượt render và mỗi camera có target/view riêng. Trong Frame Debugger hãy chọn đúng camera và xem event của nó, thay vì nhìn một ảnh Game view rồi suy ra camera Preview.

### 3.2. Culling masks để nhìn thấy khác biệt

- `MainCamera.cullingMask`: chọn `Default`, **bỏ `PreviewOnly`**.
- `PreviewCamera.cullingMask`: bật `Default` và `PreviewOnly`.
- `OpaqueCube` ở Default; `LayerOnlyPreview` ở PreviewOnly.
- Trong MainCamera, Sphere không nên xuất hiện; trong PreviewCamera, Sphere có thể xuất hiện nếu nằm trong frustum.

Nếu Sphere xuất hiện trong cả hai, có thể lọc layer chưa đúng, material/render pass có hiệu ứng khác hoặc bạn đang xem nhầm output camera. Nếu Sphere không xuất hiện ở đâu, hãy kiểm `MeshRenderer.enabled`, layer, bounds, shader pass tag và frustum **trước** khi nghĩ tới GPU lỗi.

### 3.3. Camera clear flags: chọn Solid Color trước

Khi học pipeline tối giản, đặt **cả hai camera = Solid Color** để mỗi target được clear độc lập. Sau khi đã quan sát đúng, mới thử:

- **Skybox:** clear depth, vẽ skybox cho camera có skybox hợp lệ.
- **Depth Only:** chỉ clear depth, giữ color đang có trong target.
- **Don't Clear/Nothing:** không clear color hay depth, kết quả có thể phụ thuộc pixel cũ/chưa xác định ở target mới.

Lưu ý clear flags trên camera **không tự chạy thành draw command** trong custom SRP; **pipeline phải diễn giải flags và gửi lệnh clear**. Với nhiều camera cùng ghi một target, việc camera nào clear gì và thứ tự render sẽ ảnh hưởng output cuối.

## 4. Tạo RenderPipelineAsset và gắn pipeline

### 4.1. Asset C# tạo pipeline

Tạo file `Assets/Rendering/FrameTracePipelineAsset.cs`:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

[CreateAssetMenu(
    fileName = "FrameTracePipelineAsset",
    menuName = "GAME_UNITY/Rendering/Frame Trace Pipeline")]
public sealed class FrameTracePipelineAsset : RenderPipelineAsset
{
    protected override RenderPipeline CreatePipeline()
    {
        return new FrameTracePipeline();
    }
}
```

Class `FrameTracePipeline` được định nghĩa ở mục 5, trong **một file runtime C# riêng**. Class không kế thừa `MonoBehaviour` và không gắn lên Camera GameObject.

### 4.2. Đăng ký asset với Unity

1. Để Unity compile hai script asset/pipeline.
2. Trong Project window, dùng `Create → GAME_UNITY → Rendering → Frame Trace Pipeline` để tạo asset.
3. Mở **Project Settings → Graphics**, tìm trường render pipeline asset/SRP Asset của Editor version.
4. Gán asset mới vào Graphics Settings.
5. Mở **Project Settings → Quality**, kiểm mỗi quality level có đang dùng **override render pipeline asset** hay không.
6. Để bài thử nhất quán, dùng cùng asset trong quality đang hoạt động hoặc xóa override không có chủ đích.
7. Mở Game view, chọn đúng scene và thử một camera trước khi bật camera thứ hai.

**Không sửa Graphics/Quality trên một project production mà không có rollback.** Khi đổi SRP asset, các material/shader, renderer settings và postprocessing của URP/HDRP có thể không còn tương thích. Thực hành trên project riêng hoặc bản commit có thể hoàn nguyên.

### 4.3. Tránh nhầm Custom SRP với URP Renderer Feature

Trong **URP**, ta thường xây `ScriptableRendererFeature`/`ScriptableRenderPass` theo API của gói URP; Unity 6 có lộ trình RenderGraph riêng. Bài này tạo **một RenderPipelineAsset mới thay pipeline đang hoạt động**, nên không thừa hưởng renderer features, lighting passes, SSAO, built-in postprocessing hay camera stacking của URP.

Nếu mục tiêu của bạn chỉ là thêm một effect vào URP hiện hữu, lựa chọn kiến trúc có thể là **URP renderer feature**, không phải thay toàn bộ pipeline. Ở đây ta cố ý dùng custom SRP để học **ScriptableRenderContext và Frame Debugger**.

## 5. Pipeline C# tối giản với vòng lặp camera

### 5.1. Mã hoàn chỉnh cho bản context-based

Tạo file `Assets/Rendering/FrameTracePipeline.cs`:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class FrameTracePipeline : RenderPipeline
{
    private static readonly ShaderTagId UnlitTag =
        new ShaderTagId("SRPDefaultUnlit");

    protected override void Render(
        ScriptableRenderContext context,
        Camera[] cameras)
    {
        foreach (Camera camera in cameras)
        {
            if (camera == null || !camera.isActiveAndEnabled)
                continue;

            if (!camera.TryGetCullingParameters(
                out ScriptableCullingParameters cullingParams))
            {
                // Một số camera/target không thể cull.
                // Không submit output sai cho camera này.
                continue;
            }

            CullingResults visible =
                context.Cull(ref cullingParams);

            // View/projection và camera render state
            // phải được thiết lập riêng cho mỗi camera.
            context.SetupCameraProperties(camera);

            ClearCamera(context, camera);
            DrawOpaque(context, camera, visible);

            if (camera.clearFlags == CameraClearFlags.Skybox)
                context.DrawSkybox(camera);

            DrawTransparent(context, camera, visible);

            // Chốt các lệnh đã lập lịch của camera này.
            // Cho ví dụ dễ đọc hơn trong Frame Debugger.
            context.Submit();
        }
    }

    private static void ClearCamera(
        ScriptableRenderContext context,
        Camera camera)
    {
        CameraClearFlags flags = camera.clearFlags;

        // Skybox/Color/Depth đều cần clear depth.
        // Depth/Nothing chủ ý giữ color cũ.
        bool clearDepth = flags != CameraClearFlags.Nothing;
        bool clearColor = flags == CameraClearFlags.Color;

        if (!clearDepth && !clearColor)
            return;

        CommandBuffer cmd =
            CommandBufferPool.Get("GAME_UNITY/Clear Camera");

        try
        {
            cmd.ClearRenderTarget(
                clearDepth,
                clearColor,
                camera.backgroundColor);

            context.ExecuteCommandBuffer(cmd);
        }
        finally
        {
            // ExecuteCommandBuffer đã ghi lại các lệnh.
            // Dọn và trả buffer về pool đúng một lần.
            cmd.Clear();
            CommandBufferPool.Release(cmd);
        }
    }

    private static void DrawOpaque(
        ScriptableRenderContext context,
        Camera camera,
        CullingResults visible)
    {
        SortingSettings sorting =
            new SortingSettings(camera)
            {
                criteria = SortingCriteria.CommonOpaque
            };

        DrawingSettings drawing =
            new DrawingSettings(UnlitTag, sorting)
            {
                perObjectData = PerObjectData.None,
                enableInstancing = true
            };

        FilteringSettings filtering =
            new FilteringSettings(
                RenderQueueRange.opaque,
                camera.cullingMask);

        context.DrawRenderers(
            visible, ref drawing, ref filtering);
    }

    private static void DrawTransparent(
        ScriptableRenderContext context,
        Camera camera,
        CullingResults visible)
    {
        SortingSettings sorting =
            new SortingSettings(camera)
            {
                criteria = SortingCriteria.CommonTransparent
            };

        DrawingSettings drawing =
            new DrawingSettings(UnlitTag, sorting)
            {
                perObjectData = PerObjectData.None,
                enableInstancing = true
            };

        FilteringSettings filtering =
            new FilteringSettings(
                RenderQueueRange.transparent,
                camera.cullingMask);

        context.DrawRenderers(
            visible, ref drawing, ref filtering);
    }
}
```

**Phiên bản API:** các ví dụ đang dùng `DrawRenderers` và `Render(context, Camera[])` dạng context-based. Ở phiên bản Unity mới, các API này có thể đã được đánh dấu obsolete hoặc dùng overload khác (`List<Camera>`, renderer lists/RenderGraph). Hãy lấy compiler/API của **version đang cài** làm nguồn kiểm và viết một adapter tương ứng; đừng chọn một overload ngẫu nhiên chỉ để hết lỗi compile.

### 5.2. Giải mã từng bước mà không đảo thứ tự

**Bước 1 — lấy culling parameters.** `camera.TryGetCullingParameters` có thể trả false cho camera/target không hợp lệ. Cần xử lý trước khi yêu cầu `Cull`; không dùng culling results mặc định cho mọi camera.

**Bước 2 — cull.** `context.Cull(ref cullingParams)` trả `CullingResults` được tạo từ view/frustum/layer và các tùy chọn culling. Đây là **bước lập danh sách ứng viên nhìn thấy**, không phải lệnh vẽ pixel.

**Bước 3 — setup camera.** `context.SetupCameraProperties(camera)` chuẩn bị các state liên quan camera như view/projection và target/context của camera. Mỗi camera phải có call riêng trước các lệnh vẽ; không để phép chiếu của camera A ảnh hưởng camera B.

**Bước 4 — clear.** `CommandBuffer.ClearRenderTarget` tạo lệnh clear. `context.ExecuteCommandBuffer` chuyển lệnh đó vào context. Tên buffer `GAME_UNITY/Clear Camera` giúp nhóm nhận diện phần này trong công cụ debug/profiler tùy Unity version.

**Bước 5 — opaque.** `DrawingSettings` chọn pass `SRPDefaultUnlit` và `CommonOpaque`; `FilteringSettings` chỉ giữ opaque render queue và layers camera cho phép. Kết quả từ `Cull` vẫn có thể chứa renderers không khớp shader pass; chúng sẽ không được vẽ.

**Bước 6 — skybox.** Chỉ yêu cầu khi clear flags là `Skybox`. Phải có skybox material/thiết lập hỗ trợ; nếu không, color của target có thể không được clear khi chỉ clear depth.

**Bước 7 — transparent.** Dùng `RenderQueueRange.transparent` và `CommonTransparent` để các vật trong suốt có thứ tự hữu ích cho alpha blending. Đây chưa phải giải pháp order-independent transparency.

**Bước 8 — Submit.** `context.Submit` gửi những công việc đã lên lịch cho render context. Với vòng lặp này, mỗi camera có một Submit, dễ tách nhiệm vụ khi mới học, dù pipeline tối ưu hơn có thể batch và submit khác.

### 5.3. Vì sao dùng CommandBufferPool?

Nếu mỗi frame tạo `new CommandBuffer()` mà không `Dispose` hoặc không trả pool, có thể tăng overhead/tài nguyên native. `CommandBufferPool.Get` và `Release` giúp tái sử dụng. Quy tắc:

- Tạo buffer cho **mục đích cụ thể** và tên debug dễ nhận biết.
- Ghi commands, `ExecuteCommandBuffer` và sau đó `Clear`/`Release` theo vòng đời.
- Không giữ reference rồi dùng buffer đã trả pool.
- Không nhầm `cmd.Clear()` (xóa danh sách lệnh) với `cmd.ClearRenderTarget(...)` (thêm lệnh clear render target).
- Nếu có exception/early return, dùng `try/finally` để bảo đảm Release.
- `Submit` không tự thay việc Execute các CommandBuffer được ghi trong code.

### 5.4. Khi nào script chưa đủ để thấy mesh?

Mặc dù context đã gọi `DrawRenderers`, shader của material phải có pass **khớp ShaderTagId** và object phải đáp ứng culling, render queue, layer. Một material URP/Lit không nhất thiết có `SRPDefaultUnlit` pass bạn đang yêu cầu. Vì vậy cần một shader dùng riêng cho bài ở mục 6.

## 6. Shader thực hành cho pipeline

### 6.1. Một shader opaque dễ quan sát

Tạo file `Assets/Shaders/TraceOpaque.shader`:

```shaderlab
Shader "GAME_UNITY/TraceOpaque"
{
    Properties
    {
        _BaseColor ("Base Color", Color) = (0.2, 0.8, 0.4, 1)
    }

    SubShader
    {
        Tags
        {
            "Queue" = "Geometry"
            "RenderType" = "Opaque"
        }

        Pass
        {
            Tags { "LightMode" = "SRPDefaultUnlit" }

            ZWrite On
            ZTest LEqual
            Cull Back

            CGPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            fixed4 _BaseColor;

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
            };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    UnityObjectToClipPos(input.positionOS);
                return output;
            }

            fixed4 Frag(Varyings input) : SV_Target
            {
                return _BaseColor;
            }
            ENDCG
        }
    }

    Fallback Off
}
```

Đây là **shader học thuật tối giản**, dùng include kiểu legacy `UnityCG.cginc` để viết phép biến đổi tọa độ ngắn gọn; không phải shader SRP Core HLSL tiêu chuẩn để sản xuất. Với Unity/graphics API có cảnh báo hỗ trợ, dùng thư viện và shader conventions phù hợp SRP version. Ví dụ này không có PBR/lighting, shadow caster, light probes hoặc GI.

**Điểm cốt lõi:** Pass tag `LightMode = SRPDefaultUnlit` phải phù hợp `ShaderTagId("SRPDefaultUnlit")` mà pipeline yêu cầu; `Queue = Geometry` để rơi vào opaque filtering. Nếu bạn đổi pass sang `UniversalForward` mà không đổi pipeline drawing settings, cube có thể **không được vẽ**.

### 6.2. Thêm vật thể trong suốt để thử pass transparent

Tạo shader `GAME_UNITY/TraceTransparent` với logic vertex giống opaque nhưng:

```shaderlab
Shader "GAME_UNITY/TraceTransparent"
{
    Properties
    {
        _BaseColor ("Tint", Color) = (0.2, 0.7, 1, 0.5)
    }
    SubShader
    {
        Tags
        {
            "Queue" = "Transparent"
            "RenderType" = "Transparent"
        }
        Pass
        {
            Tags { "LightMode" = "SRPDefaultUnlit" }
            Blend SrcAlpha OneMinusSrcAlpha
            ZWrite Off
            ZTest LEqual
            Cull Back

            CGPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            fixed4 _BaseColor;
            struct Attributes { float4 positionOS : POSITION; };
            struct Varyings { float4 positionCS : SV_POSITION; };

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    UnityObjectToClipPos(input.positionOS);
                return output;
            }

            fixed4 Frag(Varyings input) : SV_Target
            {
                return _BaseColor;
            }
            ENDCG
        }
    }
    Fallback Off
}
```

Đặt material này lên `TransparentQuad`. Trong pipeline, `DrawOpaque` chạy trước `DrawTransparent`. Frame Debugger cho phép kiểm mỗi draw và kết quả alpha blending theo thứ tự thực. Nếu material có `Queue = Geometry` nhưng đang Blend, nó có thể đi vào opaque pass và sắp xếp sai; **render queue và blend/depth state là hai lớp cấu hình khác nhau**.

### 6.3. Thí nghiệm ShaderTagId có kiểm soát

1. Chạy scene và thấy `OpaqueCube`.
2. Đổi `LightMode` của shader thành một chuỗi khác nhưng **không đổi `UnlitTag` của pipeline**.
3. Kiểm lại Frame Debugger: draw của cube có thể mất khỏi danh sách.
4. Khôi phục `SRPDefaultUnlit` và xác nhận cube trở lại.
5. Kết luận: camera/frustum có thể đúng, nhưng pass tag **không được DrawRenderers chọn**.

Bước này **không** yêu cầu sửa shader URP/Lit của dự án. Chỉ thay shader học tập để tránh gây lỗi dây chuyền trên prefabs khác.

## 7. Per-camera clear, target và thứ tự

### 7.1. Một camera có thể vẽ vào đâu?

| Camera | `targetTexture` | Kết quả mong đợi |
| --- | --- | --- |
| MainCamera | null | Backbuffer/Game view theo thiết lập platform. |
| PreviewCamera | `RT_Preview` | RenderTexture cho màn hình xem trước/Inspector. |
| Camera làm minimap | RenderTexture riêng | Chỉ thể hiện layers/objects mà minimap camera nhìn thấy. |
| Camera thứ hai cùng target | null hoặc cùng RT | Có thể **ghi đè hoặc chồng lên** camera đầu, tùy clear/depth/order. |

`SetupCameraProperties(camera)` sử dụng trạng thái camera để chuẩn bị vẽ. Tuy nhiên custom SRP có thể cần xử lý **target binding, XR render targets, multisampling, dynamic resolution, camera stacking** tùy API/version và thiết kế; code học tập không bảo đảm mọi trường hợp này hoạt động như pipeline tích hợp.

Trong bài, dùng **một camera output Game view và một camera output RenderTexture** để giảm xung đột. Khi RenderTexture không cập nhật, đừng vội tăng camera depth: hãy xem Frame Debugger camera Preview có được xử lý không, render target đúng không, culling/shader pass có draw không.

### 7.2. Clear flags không được thực hiện tự động trong custom pipeline

| `CameraClearFlags` | Lệnh clear mẫu | Nếu bị dùng sai |
| --- | --- | --- |
| **Color / Solid Color** | Clear depth **và color** theo `camera.backgroundColor`. | Vật thể có thể để lại bóng ảnh cũ. |
| **Skybox** | Clear depth, sau đó `DrawSkybox`. | Nếu thiếu skybox, color cũ có thể còn. |
| **Depth Only** | Clear depth, giữ color. | Nếu kỳ vọng nền mới, sẽ nhìn kết quả cũ/không xác định. |
| **Nothing / Don't Clear** | Không clear. | Target mới có thể có nội dung chưa xác định; depth cũ chặn draw. |

Ví dụ code xử lý đúng ý nghĩa cơ bản của clear flags, nhưng **không tự hỗ trợ camera stacking của URP**. Khi các cameras cùng vẽ vào Game view, độ sâu sắp xếp/camera viewport và clear policy phải được thiết kế riêng; không mặc định Unity sẽ sắp xếp và composite như URP.

### 7.3. Culling là điều kiện cần, không phải điều kiện đủ

Một MeshRenderer có thể không được vẽ vì:

- nằm ngoài **camera frustum/near/far planes**;
- layer bị loại bởi `cullingMask`;
- renderer bị disable, object inactive hoặc bị culling bởi cơ chế khác;
- render queue của material không nằm trong `opaque/transparent` mong đợi;
- shader không có pass `SRPDefaultUnlit` được chọn;
- bị depth test chặn hoặc bị vật khác che;
- target/camera setup không đúng;
- không có `Submit`.

Đừng chỉ kiểm camera cullingMask rồi kết luận context bị hỏng. Dùng Frame Debugger và tách từng lớp: **có draw event hay không** trước, sau đó **draw có tác động lên pixel hay không**.

## 8. Mở Frame Debugger và đọc một camera

### 8.1. Công cụ kiểm được điều gì?

Trong Unity Editor, mở **Window → Analysis → Frame Debugger** (đường dẫn menu có thể thay đổi theo Editor version). Bật `Enable` rồi chọn một frame render. Công cụ có thể hiển thị:

- nhóm camera/render pass và chuỗi graphics events;
- Clear Render Target, draw mesh, skybox và các commands khác;
- target và trạng thái RenderTexture tại một event;
- shader/pass, mesh, material, draw call state, blending/depth và các thông tin tương ứng theo backend;
- ảnh kết quả **sau từng sự kiện** để phát hiện lần render nào thay đổi pixel.

Một số phiên bản/graphics APIs hiển thị event names/số lượng nhóm khác nhau. Không phụ thuộc **đúng số thứ tự draw call** trong ví dụ; điều quan trọng là quan hệ **camera → clear → opaque → skybox → transparent** và output quan sát được.

### 8.2. Các bước thực hành

1. Bấm Play trong scene `SRPFrameTraceLab`.
2. Đảm bảo SRP asset hiện tại là **FrameTracePipelineAsset** chứ không phải URP asset Quality override.
3. Mở Frame Debugger, bật Enable.
4. Chọn nhóm/event của **MainCamera** (hoặc camera name tương ứng Unity đang trình bày).
5. Xem event **Clear**: target output, clear color/depth có như `Solid Color` đã đặt?
6. Tiến từng draw tới `OpaqueCube`: shader pass có `SRPDefaultUnlit` và queue opaque không?
7. Kiểm sự kiện skybox: với `Solid Color`, code không gọi `DrawSkybox`.
8. Tiến tới `TransparentQuad`: nó phải xuất hiện ở phần transparent, sau opaque.
9. Đổi sang **PreviewCamera**: xem target có phải `RT_Preview` và Sphere layer PreviewOnly có được vẽ không.
10. Tắt Enable sau kiểm và thoát capture nếu máy bị chậm.

Tùy Editor, Frame Debugger có thể tự lặp frame/render khi bạn bật; nếu timeline thay đổi khi inspect, **tạm dừng game/animation** cho một trạng thái ổn định và chú thích frame index.

### 8.3. Event trace mong đợi — chỉ minh họa

```text
Frame Render
  MainCamera
    Clear Render Target (color + depth)
    Draw Opaque: OpaqueCube (SRPDefaultUnlit)
    Draw Transparent: TransparentQuad (SRPDefaultUnlit)
    Submit / camera boundary (cách hiển thị tùy version)
  PreviewCamera
    Clear Render Target (color + depth)
    Draw Opaque: OpaqueCube
    Draw Opaque: LayerOnlyPreview
    Draw Transparent: TransparentQuad (nếu trong frustum)
```

**Frame Debugger không nhất thiết ghi một event đúng tên `Submit`.** `context.Submit` là điểm kết thúc lập lịch gửi việc, còn UI có thể nhóm render requests theo cách khác. `Cull` và `SetupCameraProperties` cũng có thể **không xuất hiện như một draw event riêng** vì chúng không phải draw command đổi pixel.

### 8.4. Bảng giải thích nhanh khi chọn event

| Điều thấy trong Frame Debugger | Suy luận có căn cứ | Việc kiểm tiếp |
| --- | --- | --- |
| Chỉ có Clear, không có draw | Camera/pipeline có thực thi, nhưng không có renderers được chọn. | Culling, shader tag, render queue, layer, active state. |
| Có draw OpaqueCube nhưng màn hình vẫn màu nền | Draw có thể bị depth/stencil/cull/blend/target che. | Render target, shader clip position, depth test, Camera near/far. |
| OpaqueCube nằm dưới event Preview thay vì Main | Đang xem camera khác hoặc culling mask khác. | Camera name/target/layer và loop order. |
| TransparentQuad vẽ trước opaque | Sorting/pass order/queue sai. | RenderQueueRange và ShaderLab Queue. |
| Clear của camera B làm mất camera A | Hai camera ghi chung target và B clear color. | Target assignment, clear flags, camera order. |
| Một draw bị thiếu chỉ trên Preview | Preview frustum/RT/culling mask khác. | Camera-specific CullingResults và TargetTexture. |
| Không tìm thấy camera Preview | Camera không active/enabled, target/render loop bị bỏ qua. | Inspector, camera list, pipeline setup. |

Frame Debugger trả lời **lệnh nào đã được gửi cho frame** và pixel thay đổi thế nào, **không** chứng minh riêng tổng thời gian GPU hoặc lý do gameplay logic sai. Profiling sẽ được tách ở mục sau.

## 9. Sáu phép thử thay đổi đúng một nguyên nhân

Cách học SRP nhanh nhất không phải lập tức thêm shadow pass, mà là **thay một lệnh, chụp Frame Debugger và giải thích sự khác biệt**. Trước mỗi phép thử, lưu một bản code hoạt động hoặc commit riêng để có thể hoàn nguyên.

### 9.1. Phép thử A — chỉ có Clear

Trong `FrameTracePipeline.Render`, tạm bỏ qua `DrawOpaque` và `DrawTransparent` nhưng vẫn gọi `ClearCamera` và `Submit`.

**Kỳ vọng:** MainCamera hiện màu nền, Frame Debugger cho thấy clear và không có draw mesh từ hai hàm đã bỏ. Nếu vẫn thấy cube, có thể còn một camera/pipeline khác đang render, hoặc bạn chưa kiểm bản code vừa compile.

**Kết luận:** `SetupCameraProperties` và `ClearRenderTarget` không tự động render toàn bộ scene. Cần `Cull` và lệnh `DrawRenderers` để gửi draw.

### 9.2. Phép thử B — ghi CommandBuffer nhưng không Execute

Trong `ClearCamera`, tạm bỏ dòng:

```csharp
context.ExecuteCommandBuffer(cmd);
```

nhưng giữ `cmd.ClearRenderTarget`, `cmd.Clear` và `Release`.

**Kỳ vọng:** lệnh clear vừa ghi **không được gửi** qua context. Các draw còn lại có thể diễn ra, nhưng màu nền/độ sâu phụ thuộc target trước đó và dễ có kết quả khó đoán. Vì thế **không lấy pixel còn hiện trên màn hình làm bằng chứng rằng clear đã chạy**; kiểm danh sách clear events.

Sau phép thử, **khôi phục ExecuteCommandBuffer**. Đây là minh họa trực tiếp rằng tạo và ghi CommandBuffer **không đồng nghĩa đã lập lịch cho GPU**.

### 9.3. Phép thử C — sai ShaderTagId

Giữ `DrawRenderers`, nhưng đổi:

```csharp
private static readonly ShaderTagId UnlitTag =
    new ShaderTagId("UnknownLabPass");
```

Các shader học tập vẫn có `LightMode = SRPDefaultUnlit`.

**Kỳ vọng:** mesh sử dụng các shader này không còn draw event tương ứng. Camera vẫn có clear, culling vẫn có thể diễn ra. Khôi phục đúng ShaderTagId và mesh hiện lại.

**Kết luận:** thiếu draw event không luôn là lỗi culling; **shader pass matching** là một bộ lọc riêng.

### 9.4. Phép thử D — sai render queue

Đổi `"Queue" = "Transparent"` của transparent shader thành `"Queue" = "Geometry"`, giữ `Blend SrcAlpha OneMinusSrcAlpha` và `ZWrite Off`.

**Kỳ vọng:** material có thể được DrawOpaque chọn thay vì DrawTransparent, do filter dựa trên **render queue**. Vì sorting opaque không tối ưu cho blended surfaces, thứ tự lớp trong suốt có thể sai. Hãy hoàn nguyên shader queue sau khi ghi nhận khác biệt.

**Kết luận:** transparent appearance cần cả **queue**, **blend state**, **depth/write state** và **sort policy**, không chỉ alpha khác 1.

### 9.5. Phép thử E — hai camera cùng ghi vào một target

Tạm đặt `PreviewCamera.targetTexture = null` để nó cũng vẽ lên Game view; cho cả hai `Clear Flags = Solid Color` và đặt background khác nhau.

**Kỳ vọng:** camera render sau có thể **clear color và che mất toàn bộ output trước**, tùy thứ tự camera mà pipeline thực sự xử lý. Sử dụng Frame Debugger để xem camera nào được gửi lệnh cuối; **không suy đoán thứ tự chỉ từ tên GameObject**.

Nếu cần lớp phủ, dùng thiết kế target/compositing và clear phù hợp; ví dụ camera B chỉ clear depth trong một target đã có color, nhưng vẫn phải có thứ tự render xác định. Không coi việc đổi `Depth Only` là cách tự động tái hiện URP camera stacking.

### 9.6. Phép thử F — thiếu Submit

Tạm bỏ `context.Submit()` cuối vòng camera và quan sát.

**Kỳ vọng:** lệnh đã lập lịch có thể không được gửi xử lý theo nhịp mà pipeline cần; kết quả frame không đáng tin hoặc không đổi theo ý muốn. Cách Frame Debugger trình bày có thể khác Unity/backend, nên **không khẳng định luôn có một ảnh đen giống nhau**.

Khôi phục `Submit` và kiểm lại cả hai camera. Trong pipeline của bài, mỗi lượt camera thành công có một Submit; đừng Submit quá sớm trước phần transparent rồi quên gửi tiếp phần còn lại.

### 9.7. Bảng ghi nhận cho từng phép thử

| Thí nghiệm | Đã thay đúng một điều? | Camera cần kiểm | Event/target mong đợi | Kết luận |
| --- | --- | --- | --- | --- |
| A | Bỏ draw | Main | Clear có, mesh draw không | Clear ≠ render scene |
| B | Bỏ Execute | Main | Clear command từ buffer không được gửi | Record ≠ Execute |
| C | Sai LightMode tag | Main | Cube không có draw pass khớp | Pass selection |
| D | Đổi Queue | Main | Transparent có thể chuyển sang opaque | Filter ≠ Blend |
| E | Hai camera chung target | Main + Preview | Clear của camera sau che camera trước | Camera order + clear |
| F | Bỏ Submit | Cả hai | Không có ranh giới gửi việc đáng tin | Submit bắt buộc trong flow |

**Chỉ sửa một biến mỗi lần**. Nếu cùng lúc đổi culling mask, shader tag và clear flags, bạn không thể kết luận nguyên nhân event biến mất.

## 10. Chẩn đoán theo camera và theo loại lỗi

### 10.1. Màn hình chỉ có background color

Quy trình:

1. Xem Frame Debugger có **clear event của camera mong đợi** hay không.
2. Nếu không: kiểm SRP asset đang được dùng, camera enabled, pipeline Render và `Submit`.
3. Nếu có: kiểm có draw mesh không.
4. Nếu **không có draw**: kiểm `TryGetCullingParameters`, layer, frustum, render queue, ShaderTagId.
5. Nếu **có draw nhưng không hiện pixels**: xem render target, depth test, culled faces, clip-space shader position, blend/color writes.
6. Nếu mesh xuất hiện trong Preview nhưng không Main: so hai camera độc lập, **không** sửa global shader state trước.

**Dấu hiệu culling khác lỗi shader tag:** trong cả hai trường hợp draw có thể mất, nhưng culling liên quan camera/frustum/layer còn tag liên quan shader pass. Chuyển cùng object giữa camera/layer và thay sang shader `SRPDefaultUnlit` hợp lệ giúp tách nguyên nhân.

### 10.2. Opaque có nhưng transparent không

- Kiểm material `Queue = Transparent` và mesh renderer đang bật.
- Kiểm shader pass `LightMode = SRPDefaultUnlit`.
- Kiểm `RenderQueueRange.transparent` và `SortingCriteria.CommonTransparent` có được gọi.
- Kiểm alpha, `Blend SrcAlpha OneMinusSrcAlpha`, `ZWrite Off`, depth test và việc Quad có quay mặt vào camera không.
- Kiểm Quad có nằm trong frustum hay bị cube opaque chặn depth test.
- Kiểm nó được draw nhưng pixel cuối không thay đổi do alpha = 0 hoặc blend không hợp.
- Nếu draw thứ tự sai giữa nhiều Quad, xét **sorting limitations** của transparent surfaces, không chỉ đổi thành opaque sorting.

### 10.3. Main đúng, Preview RenderTexture sai

- `PreviewCamera` có `targetTexture` trỏ đúng `RT_Preview` không?
- RenderTexture có định dạng/dimensions phù hợp và được tạo hợp lệ không?
- Frame Debugger có liệt kê PreviewCamera trong lượt Render không?
- Camera Preview có `cullingMask`/frustum/near-far phù hợp không?
- Context có `SetupCameraProperties` riêng cho Preview không?
- Có pipeline khác hoặc script khác bind/copy/clear RenderTexture sau camera này không?
- Nếu output xuất hiện trong Frame Debugger nhưng UI RawImage vẫn trống, kiểm **giai đoạn trình bày RT**; đó có thể là lỗi UI/material, không phải render command.

**Không thêm `Graphics.Blit` ngẫu nhiên chỉ để sửa một RenderTexture đen** trước khi biết lỗi nằm ở camera render hay giai đoạn hiển thị texture.

### 10.4. Chỉ sai khi có nhiều camera cùng target

Hai camera đều có thể hoạt động đơn lẻ nhưng sai khi bật cùng lúc. Khi đó:

1. Ghi rõ **camera order thực tế**, clear flags và viewport.
2. Chụp event trace cả hai camera.
3. Kiểm camera sau có clear color không, có depth buffer mới hay giữ buffer cũ?
4. Kiểm camera trước và sau có cùng RenderTexture/backbuffer?
5. Nếu cần overlay, xây quy tắc composite rõ ràng, không dựa vào việc Unity tự gọi stacking như URP.
6. Nếu cần target riêng, giữ `PreviewCamera.targetTexture = RT_Preview`.

Bài học phân biệt **render nhiều camera** với **camera stacking**: custom pipeline có thể xử lý nhiều Camera nhưng không tự cung cấp hệ overlay/compositing đầy đủ.

### 10.5. Không thấy Scene View hoặc gizmos

Ví dụ chỉ giải quyết camera cơ bản trong Game/Preview. Scene View là camera Editor và có thể cần xử lý đặc biệt như **SceneView geometry/wire overlays, editor gizmos, callbacks** theo API của Unity version. Một SRP tối giản có thể chưa hỗ trợ đầy đủ Scene View, selection outlines và gizmos.

Không kết luận render loop hỏng chỉ vì **Scene View không giống Game View**. Với mã Editor-specific, đặt `#if UNITY_EDITOR` quanh phần tham chiếu `UnityEditor` và kiểm document API tương ứng; **không đưa UnityEditor vào runtime assemblies/player build**.

## 11. Camera order, callback và resource lifecycle khi mở rộng

### 11.1. Thứ tự camera có phải do depth quyết định?

Trong bài, `Render` nhận một danh sách/mảng cameras do Unity chuyển vào. Bạn không nên giả định camera được sắp chính xác theo thứ tự của Hierarchy. Nếu sản phẩm cần một **thứ tự composite nhất định**, pipeline phải có chính sách order đã kiểm chứng, có thể dựa vào `Camera.depth` hoặc pipeline-specific camera stack — **không suy diễn order từ thứ tự GameObject**.

Khi xử lý nhiều camera chung target, phải xác định rõ:

- camera nào vẽ nền trước;
- camera nào vẽ overlay;
- camera nào clear color hoặc chỉ clear depth;
- viewport/render scale/multisampling;
- target chứa dữ liệu nào được giữ lại;
- camera nào gọi Submit và khi nào resource được reuse.

Sorting renderer trong **một camera** bằng `CommonOpaque/CommonTransparent` hoàn toàn khác với sorting **các camera với nhau**.

### 11.2. Camera events/callbacks

Một pipeline dùng trong hệ thống lớn có thể cần các event lifecycle như `RenderPipelineManager.beginCameraRendering`, `endCameraRendering` hay callback tương ứng trong `RenderPipeline`. Ví dụ tối giản ở mục 5 không trình bày đầy đủ các callback này để giữ trọng tâm **ScriptableRenderContext**.

Nếu tích hợp hệ thống bên ngoài đang phụ thuộc vào camera/frame callbacks, phải kiểm pipeline thật có phát event đúng theo API/version. Các callback đó **không tự thay `context.Submit`** và cũng không tạo ra shadow/lighting pass.

### 11.3. Temporary render targets và RenderTexture

Ví dụ chỉ clear/vẽ trực tiếp camera target, chưa cấp phát temporary targets. Khi thêm post-processing hoặc depth prepass:

- xác định lifetime: allocate → bind → draw → release;
- không ghi đè target đang được pass khác đọc;
- quản lý MSAA resolve, dynamic resolution và format tương thích;
- đặt profiler markers cho pass;
- theo dõi memory/RT sizes trên thiết bị đích;
- chuyển sang renderer lists/RenderGraph nếu pipeline/version yêu cầu hoặc phù hợp.

Một RenderTexture 1024×1024, RGBA8 không MSAA dùng riêng color buffer tối thiểu khoảng:

\[
1024 \cdot 1024 \cdot 4 = 4\,194\,304\ \text{bytes} \approx 4\ \text{MiB}
\]

Đó là **ước lượng chỉ cho color bytes**; depth/stencil, mipmaps, MSAA, alignment và driver allocations có thể làm footprint thực lớn hơn. Hai camera render tới hai target riêng có thể tăng nhu cầu bandwidth/memory dù cùng scene.

### 11.4. CommandBuffer và state giữa các camera

Nếu camera A đặt một global shader vector bằng command buffer, camera B có thể nhìn thấy state đó trừ khi pipeline thiết lập lại thích hợp. Vì vậy:

- các state camera-specific cần được đặt/cập nhật **cho từng camera**;
- tránh giữ các global material/renderer assumptions ngoài phạm vi hợp đồng;
- CommandBuffer trả pool phải được Clear và không giữ cho camera kế;
- nếu cần marker chẩn đoán, đặt tên lệnh/pass có cấu trúc ổn định;
- không gán vội một biến static chứa `CullingResults` camera A cho camera B.

**Mỗi camera có culling, matrices và target riêng** là bất biến quan trọng nhất của bài.

## 12. Frame Debugger và Profiler bổ sung nhau ra sao?

### 12.1. Frame Debugger phù hợp câu hỏi nào?

- Camera nào đã render?
- Clear color/depth nào được gửi?
- Mesh/material/shader pass nào được draw?
- Opaque/transparent theo thứ tự nào?
- Một draw thay đổi output của target nào?
- Khi thêm/bỏ một command, event list thay ra sao?

Frame Debugger có thể làm dừng/step hoặc instrument việc render, vì vậy **không lấy thời gian khi Frame Debugger đang bật làm benchmark FPS chuẩn**.

### 12.2. Unity Profiler / GPU capture phù hợp câu hỏi nào?

| Câu hỏi | Công cụ thích hợp | Cần lưu ý |
| --- | --- | --- |
| CPU mất thời gian ở culling hoặc setup? | Unity Profiler CPU Timeline và markers. | CPU main/render threads, jobs khác nhau. |
| Số draw calls/batches tăng thế nào? | Profiler Rendering/Frame Debugger. | Nhiều draw không tự chứng minh GPU-bound. |
| GPU tốn thời gian vì shader/overdraw? | GPU Profiler trên backend hỗ trợ; native GPU capture. | GPU timing phải kiểm trên thiết bị/graphics API tương ứng. |
| RenderTexture tăng bao nhiêu bộ nhớ? | Unity Memory Profiler, RT descriptors và OS footprint. | Counters có thể không cộng trực tiếp được. |
| Opaque mesh bị thiếu do shader tag hay culling? | Frame Debugger + Scene/Inspector. | Profile time không tự tìm đúng root cause. |
| Có frame hitch khi bật camera thứ hai? | Player Profiler với workload A/B. | So cùng device/build/config. |

### 12.3. Thí nghiệm A/B hai camera

Một protocol có thể dùng:

1. **A:** MainCamera bật, PreviewCamera tắt.
2. **B:** cả MainCamera và PreviewCamera bật, Preview đổ vào `RT_Preview`.
3. Cùng scene, camera path, number of objects, quality, resolution/render scale, frame cap.
4. Cùng Unity version, player build target và workload.
5. Chạy nhiều lượt, warm-up tương tự, đo CPU/GPU frame time p50/p95, draw counts và RT memory.
6. Không bật Frame Debugger trong các lượt performance benchmark; dùng nó **trước/sau** để kiểm tính đúng và render events.
7. So lại tính đúng: ở B, sphere `PreviewOnly` chỉ xuất hiện trong Preview, không có camera clear làm hỏng Main.

**Bảng giả định, không phải số đo thực tế:**

| Biến thể | CPU render (p50) | GPU frame time (p95) | Draw calls/frame | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| A — Main | 1,1 ms | 9,0 ms | 120 | Camera Preview tắt. |
| B — Main + Preview | 1,7 ms | 11,3 ms | 190 | Preview 512×512, thêm culling/draw. |

Nếu target 60 FPS, ngân sách frame tương đương khoảng \(1000/60 \approx 16,67\) ms. GPU p95 của cả hai biến thể trong **bảng ví dụ** vẫn dưới con số đó, nhưng không đồng nghĩa toàn game luôn đạt 60 FPS: CPU scheduling, present, frame pacing và các scene nặng khác còn ảnh hưởng.

Không cộng CPU render p50 với GPU p95 rồi xem là frame time cuối: CPU và GPU có thể **chồng lấp** qua pipeline. Muốn quyết định tối ưu, kiểm frame timeline và điểm nghẽn thật.

### 12.4. SRP Batcher, instancing và giới hạn shader mẫu

Script đặt `enableInstancing = true` nhưng **không cam kết mọi mesh/material được GPU instancing**. Instancing cần shader/material và cấu hình tương thích, các điều kiện render state thích hợp.

Tương tự, shader học tập dùng `UnityCG.cginc` và property thường, **không tối ưu đúng chuẩn SRP Batcher production**. SRP Batcher cần layout shader/material tương thích (ví dụ constant buffers theo quy ước SRP) và renderer/backend hỗ trợ. Đừng dùng một shader debug để kết luận năng lực batching của URP/HDRP trên thiết bị đích.

## 13. Ranh giới của pipeline học tập và lộ trình mở rộng

Pipeline ở mục 5 hữu ích vì cho thấy **phân công việc cho ScriptableRenderContext**, nhưng cố ý thiếu nhiều phần:

| Tính năng | Mã hiện tại có? | Muốn bổ sung cần gì? |
| --- | --- | --- |
| Culling theo camera | Có, cơ bản. | Culling parameters nâng cao, LOD, camera types. |
| Opaque/transparent draw | Có, một ShaderTagId. | Nhiều pass tags, renderer lists, sorting và material conventions. |
| Skybox | Có khi camera yêu cầu. | Kiểm skybox setup/target và camera config. |
| Directional/point lights | **Chưa**. | Per-object/global lights, shader lighting, light culling/cluster nếu cần. |
| Shadow maps | **Chưa**. | Shadow caster passes, atlas, bias, filtering, synchronization. |
| Post-processing | **Chưa**. | Temporary RTs, full-screen passes/graph, color management. |
| UI/camera stacking | **Chưa đầy đủ**. | Camera order, target compositing, UI render integration. |
| XR/stereo | **Chưa**. | XR-compatible camera targets/eyes, platform APIs và validation. |
| RenderGraph | **Chưa**. | Mô hình resources/pass scheduling theo Unity/package version mới. |
| Production profiling | Chưa đo trên thiết bị thật. | Player GPU/CPU capture và A/B thực tế. |

Khi dùng Unity 6 hoặc SRP Core mới, có thể gặp renderer list APIs, RenderGraph và sự thay đổi của legacy `DrawRenderers`/camera render overloads. Đó là **một kiến trúc triển khai khác**, không nên sửa bằng cách đổi duy nhất tên method rồi giả định resource lifetime y như cũ.

**Quy tắc mở rộng:** trước khi thêm shadow/lighting, hãy giữ baseline có một cube opaque, một quad transparent, một RenderTexture, hai cameras và một Frame Debugger capture có thể tái hiện. Sau mỗi pass mới, chụp lại trace và kiểm camera-specific state.

## 14. Các bài tập tự luyện

### Bài 1 — Vì sao chỉ thấy nền?

Pipeline gọi `SetupCameraProperties`, ghi `cmd.ClearRenderTarget(true, true, Color.black)`, gọi `ExecuteCommandBuffer` và `Submit` nhưng không gọi `DrawRenderers`. Game view chỉ đen dù có Cube. Hãy giải thích pipeline hiện đang làm đúng việc gì và thiếu việc gì.

### Bài 2 — Tính color target memory

Một RenderTexture có kích thước **512×512**, format RGBA8 và không mipmaps/MSAA. Tính color storage tối thiểu theo bytes và MiB (1 MiB = 1.048.576 bytes). Nếu có hai target cùng kích thước, bỏ qua depth/overhead, tổng color memory là bao nhiêu?

### Bài 3 — Sai shader pass

Cube nằm trong frustum, layer đúng, material có `LightMode = UniversalForward`, pipeline chỉ yêu cầu `ShaderTagId("SRPDefaultUnlit")`. Trong Frame Debugger không có draw event Cube. Phải kiểm/sửa phần nào? Tại sao không cần đổi camera position trước?

### Bài 4 — Camera B che camera A

MainCamera và PreviewCamera cùng vẽ vào Game view, cả hai dùng `Solid Color`, Preview được xử lý sau và clear xanh đậm. Kết quả cuối chỉ có output camera B. Đề xuất hai cách xử lý khác nhau, không dựa vào URP stacking tự động.

### Bài 5 — TransparentQuad biến mất

Shader có `Blend SrcAlpha OneMinusSrcAlpha` và alpha 0,5 nhưng `Queue = Geometry`. Pipeline có cả opaque và transparent filtering. Frame Debugger có thể đưa Quad vào pass nào và tại sao? Bạn cần sửa những thuộc tính gì để blend đúng?

### Bài 6 — Sai ranh giới Submit

Bạn gọi `ExecuteCommandBuffer` để clear, vẽ opaque rồi `Submit`. Sau đó gửi `DrawTransparent` nhưng không còn `Submit` tiếp theo. Giải thích vì sao cấu trúc này không bảo đảm kết quả transparent mong đợi. Sửa theo thứ tự hợp lý.

### Bài 7 — Camera-specific culling

`MainCamera` loại layer `PreviewOnly`, còn `PreviewCamera` bao gồm layer đó. Pipeline lại tái sử dụng `CullingResults` của Main cho Preview. Sphere `PreviewOnly` có nguy cơ ra sao, và tại sao cần `Cull` cho từng camera?

### Bài 8 — Chọn công cụ debug đúng

Một người cần biết **draw call nào làm Quad bị che**, còn người khác cần biết **bật PreviewCamera làm GPU p95 tăng bao nhiêu trên Android**. Họ nên dùng công cụ nào và điều kiện thu đo khác nhau thế nào?

### Gợi ý tự đối chiếu

**Bài 1:** Camera matrices được setup và target đã được clear; **không có draw request** gửi mesh. Cần `TryGetCullingParameters`, `Cull`, `DrawingSettings`/`FilteringSettings`, `DrawRenderers`, shader pass phù hợp và `Submit`.

**Bài 2:** \(512\cdot512\cdot4 = 1.048.576\) bytes = **1 MiB** mỗi color target. Hai target = **2 MiB** tối thiểu. Chưa tính depth/stencil, alignment, mipmaps, MSAA hoặc driver allocations.

**Bài 3:** `LightMode` và `ShaderTagId` không khớp. Dùng shader pass `SRPDefaultUnlit` như bài học, hoặc thay pipeline thành tag phù hợp theo thiết kế; vẫn cần kiểm lighting/pipeline compatibility. Camera đang nhìn thấy Cube về mặt frustum nên đổi vị trí không giải quyết nguyên nhân chính.

**Bài 4:** Cách 1: Preview render vào **RenderTexture riêng** rồi hiển thị/composite có kiểm soát. Cách 2: xây thứ tự camera rõ ràng, camera overlay không clear color khi cần giữ nền và dùng viewport/depth/compositing đúng. Không giả định chỉ đặt `Depth Only` là đủ cho mọi setup.

**Bài 5:** Quad có thể được **opaque filtering** chọn do render queue Geometry, dù shader đang blend. Sửa `Queue = Transparent`, giữ `Blend` phù hợp, `ZWrite Off` và sorting transparent; kiểm depth, culling, Alpha và draw order.

**Bài 6:** Submit đầu chỉ gửi commands đã được lập lịch tới thời điểm đó; transparent sau đó cần được submit tiếp hoặc gom toàn bộ draw rồi Submit cuối camera. Mẫu bài đặt `DrawTransparent` **trước một Submit** cho mỗi camera.

**Bài 7:** `CullingResults` Main có thể không chứa Sphere layer PreviewOnly; Preview không thể vẽ đúng nếu dùng kết quả ấy. Cần `TryGetCullingParameters`/`context.Cull` theo mỗi camera và `SetupCameraProperties` riêng.

**Bài 8:** Lỗi thứ tự/draw: **Frame Debugger** xem từng event, render target và depth/blend state. Hiệu năng Android: **player GPU Profiler/native GPU capture** với A/B cùng scene, resolution, quality, device, nhiều lượt; Frame Debugger không phải công cụ đo benchmark khi đang step frames.

## 15. Checklist xác nhận cho mỗi camera

### Cấu hình ban đầu

- [ ] Unity Editor/SRP API version được ghi lại; mã dùng đúng chữ ký Render của version.
- [ ] `RenderPipelineAsset` được tạo và gán đúng trong Graphics/Quality active level.
- [ ] Scene có MainCamera và PreviewCamera; cả hai active, target đúng.
- [ ] OpaqueCube và TransparentQuad dùng shader có pass `LightMode = SRPDefaultUnlit`.
- [ ] `PreviewOnly` layer và culling masks được thiết lập theo mục tiêu.
- [ ] RenderTexture `RT_Preview` tồn tại với dimensions/format phù hợp.

### ScriptableRenderContext và tài nguyên

- [ ] Mỗi camera có `TryGetCullingParameters`/`context.Cull` đúng view/layer.
- [ ] `SetupCameraProperties(camera)` được gọi riêng trước draw của camera ấy.
- [ ] CommandBuffer ghi `ClearRenderTarget` và **được ExecuteCommandBuffer**.
- [ ] CommandBuffer được Clear/Release đúng một lần, không giữ sau khi trả pool.
- [ ] Camera clear flags được dịch thành clear depth/color và skybox phù hợp.
- [ ] Opaque dùng `RenderQueueRange.opaque` và `CommonOpaque`.
- [ ] Transparent dùng `RenderQueueRange.transparent` và `CommonTransparent`.
- [ ] `DrawingSettings` có ShaderTagId khớp shader pass, `FilteringSettings` dùng đúng layer mask.
- [ ] `DrawSkybox` chỉ gọi khi cần và skybox material hợp lệ.
- [ ] `Submit` xảy ra sau khi các lệnh của camera đã được lập lịch.

### Frame Debugger và nghiệm thu

- [ ] Có thể mở Frame Debugger và nhận diện camera cần kiểm.
- [ ] Clear event xuất hiện trước mesh draw và đúng render target.
- [ ] Cube opaque có draw event, Quad transparent có event sau opaque.
- [ ] Sphere `PreviewOnly` xuất hiện ở Preview, không xuất hiện ở Main.
- [ ] Không có clear của camera khác vô ý ghi đè Game view/RenderTexture.
- [ ] Đã thử cố ý bỏ Execute/Draw/Submit hoặc đổi shader tag rồi khôi phục; hiểu kết quả.
- [ ] Có log/screenshot event trace để tái hiện lỗi trong team.
- [ ] Không dùng Frame Debugger đang bật làm FPS benchmark.
- [ ] Nếu game target mobile/XR, đã có plan player profiling/compatibility ngoài Editor.
- [ ] Các giới hạn chưa triển khai (lighting, shadows, post, UI stack, XR, RenderGraph) được ghi rõ.

**Kết luận:** khi tự viết render pipeline, `ScriptableRenderContext` là nơi **lập lịch các lệnh render của từng camera**, còn `CommandBuffer` là cơ chế ghi các lệnh rõ ràng như clear và shader state. Để hiển thị một scene, pipeline cần lấy **culling results riêng**, setup camera, chọn đúng shader pass/render queue, gửi draw commands và **Submit**. Unity Frame Debugger giúp nhìn theo từng camera rằng **đã gửi lệnh nào, đúng thứ tự và tác động lên target nào**; Profiler trên thiết bị đích mới trả lời chi phí thực tế. Nắm chắc chuỗi này sẽ giúp mở rộng GAME_UNITY sang các render pass phức tạp mà vẫn có thể tìm và chứng minh nguyên nhân của từng lỗi hiển thị.
