# Tạo RenderPipelineAsset và kiểm tra vòng đời của RenderPipeline khi đổi cấu hình chất lượng trong Unity

> **Chương:** Tự viết render pipeline  
> **Phạm vi GAME_UNITY:** Phát triển game Unity với scene, GameObject/prefab, camera, shader, ánh sáng, C#/MonoBehaviour và đo CPU/GPU trên thiết bị đích. Bài này xây một **Scriptable Render Pipeline (SRP) nhỏ để học cơ chế**, sau đó kiểm tra **asset cấu hình, instance đang hoạt động và việc giải phóng tài nguyên** khi đổi mức chất lượng. Nó không thay thế URP/HDRP khi dự án cần đầy đủ đổ bóng, hậu xử lý, XR hoặc bộ công cụ render đã được kiểm chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `RenderPipelineAsset` (ScriptableObject cấu hình/factory) với `RenderPipeline` (instance thực hiện lệnh render và có vòng đời `Dispose`).
2. Tạo một custom `RenderPipelineAsset`, override `CreatePipeline()`, rồi thực hiện vòng render cơ bản qua `ScriptableRenderContext`.
3. Cấu hình **Graphics > Default Render Pipeline** và **Quality > Render Pipeline Asset**; giải thích khi nào quality override được dùng và khi nào quay về default.
4. Chuyển chất lượng bằng `QualitySettings.SetQualityLevel` mà không giữ tham chiếu tới pipeline instance đã dispose.
5. Đo `GraphicsSettings.currentRenderPipeline` và `RenderPipelineManager.currentPipeline` **ở những thời điểm khác nhau**, không giả định instance mới được tạo tức thì.
6. Ghi lại constructor/`Dispose(bool)`, kiểm rò rỉ `CommandBuffer`, `Material`, `ComputeBuffer`, `RenderTexture` và sự kiện khi pipeline đổi.
7. Phân biệt **pipeline switch** với thay chất lượng texture, shadow, frame rate hoặc dynamic resolution; đánh giá bằng Unity Profiler/Frame Debugger/player build.
8. Hoàn thành một bài thực hành có timeline chuyển chất lượng, số lần tạo/hủy instance và ngân sách frame.

## 1. Vì sao cần tự viết Render Pipeline?

Unity có **Built-in Render Pipeline**, **Universal Render Pipeline (URP)** và **High Definition Render Pipeline (HDRP)**. Khi cần kiến trúc dựng hình đặc biệt, muốn học cơ chế SRP hoặc kiểm soát culling/draw/submit ở mức thấp, ta có thể xây một pipeline riêng dùng `UnityEngine.Rendering`.

Trong SRP, Unity vẫn cung cấp nhiều thành phần nền như **camera, Renderer, Mesh, Shader, RenderTexture, ScriptableRenderContext và các API đồ họa**, nhưng **lập trình viên quyết định lệnh render nào được đưa vào context, vào lúc nào và tài nguyên nào cần tồn tại**.

### 1.1. Sơ đồ các lớp và vòng đời

```text
                Project Assets
           LearningPipelineLow.asset
           LearningPipelineHigh.asset
                     |
   Graphics Settings default / Quality override
                     |
       GraphicsSettings.currentRenderPipeline
                 (ASSET)
                     |
       RenderPipelineAsset.CreatePipeline()
                     |
       new LearningRenderPipeline(settings)
                 (INSTANCE)
                     |
          Render(context, cameras)
      Cull -> SetupCamera -> Draw -> Submit
                     |
        Đổi quality sang asset khác
                     |
      Dispose instance cũ (tài nguyên)
                     |
        Tạo instance mới khi cần render
```

**Điểm quan trọng:** cùng một loại class `LearningRenderPipeline` có thể được tạo từ **nhiều asset cấu hình**. Asset Low và High là hai `ScriptableObject` khác nhau, còn instance được tạo là đối tượng runtime; không lưu một `RenderPipeline` đang chạy vào ScriptableObject như thể đó là dữ liệu bền vững của project.

### 1.2. Từ pipeline học tập đến pipeline sản xuất

| Khía cạnh | Ví dụ học tập | Pipeline thương mại cần thêm |
| --- | --- | --- |
| Render camera | Cull, clear, opaque, skybox, transparent. | Camera stacking, target textures, depth prepass, HDR, MSAA. |
| Shader | Một shader pass `SRPDefaultUnlit`. | PBR, lighting, shadow caster, shader variants, SRP Batcher. |
| Resource lifecycle | Temporary command buffer / instance cleanup. | RenderGraph hoặc RTHandle/resource pooling, GPU fence, camera history. |
| Quality | Hai assets Low/High. | Per-platform render features, resolution, quality overrides, validation. |
| Debug | Constructor/Dispose logs. | Profiler markers, RenderDoc, Frame Debugger, telemetry. |

**Phạm vi bài:** tạo pipeline đủ nhỏ để thấy **CreatePipeline → Render → Dispose** và tác động khi đổi quality. Không khẳng định ví dụ này hỗ trợ đầy đủ shader Built-in Standard, UI Screen Space - Camera, bóng đổ hay post-processing.

## 2. Asset, instance và cấu hình chất lượng là ba khái niệm khác nhau

| Khái niệm | Loại/đường truy cập | Trách nhiệm |
| --- | --- | --- |
| **Pipeline asset** | Class kế thừa `RenderPipelineAsset`; có `.asset` trong project. | Lưu cấu hình serializable; tạo instance qua `CreatePipeline()`. |
| **Runtime pipeline instance** | Class kế thừa `RenderPipeline`; `RenderPipelineManager.currentPipeline`. | Render camera/context; sở hữu và giải phóng tài nguyên dùng riêng. |
| **Default pipeline asset** | `GraphicsSettings.defaultRenderPipeline`. | Nguồn mặc định khi quality không có override. |
| **Quality-level override** | `QualitySettings.renderPipeline`, hoặc `QualitySettings.GetRenderPipelineAssetAt(index)` cho một mức. | Asset ghi đè ở quality level tương ứng. |
| **Effective active asset** | `GraphicsSettings.currentRenderPipeline`. | Asset cuối cùng được Unity chọn, đã xét default và override. |
| **Quality level** | `QualitySettings.GetQualityLevel()` / `SetQualityLevel(index, true)`. | Mức chất lượng đang chọn và nhiều cài đặt chất lượng khác. |

### 2.1. Quy tắc ưu tiên

```text
QualitySettings.renderPipeline != null ?
    Dùng asset override của quality hiện tại
:
    Dùng GraphicsSettings.defaultRenderPipeline
    (nếu default cũng null -> Built-in Render Pipeline)
```

Ví dụ cấu hình:

| Graphics default | Quality Low override | Quality High override | Active Low | Active High |
| --- | --- | --- | --- | --- |
| `LearningDefault` | `LearningLow` | `LearningHigh` | `LearningLow` | `LearningHigh` |
| `LearningDefault` | Không gán | `LearningHigh` | `LearningDefault` | `LearningHigh` |
| Không gán | `LearningLow` | Không gán | `LearningLow` | Built-in |

**Không nhầm “quality override không gán” với “tắt SRP”** khi Graphics default vẫn có asset. Ngược lại, khi **cả hai không gán**, Unity dùng Built-in Render Pipeline.

### 2.2. Chọn asset khác với có instance mới ngay lập tức

Theo vòng đời Unity, `GraphicsSettings.currentRenderPipeline` cho biết **asset đã được chọn** và được cập nhật ngay khi lựa chọn thay đổi. Nhưng `RenderPipelineManager.currentPipeline` là **instance đã được tạo và render**, có thể là `null` khi startup hoặc còn chưa phản ánh asset mới ngay sau lệnh đổi cấu hình.

Một instance SRP được tạo khi Unity cần thực sự render bằng asset tương ứng. Việc cập nhật `RenderPipelineManager.currentPipeline` có thể cần **ít nhất một lượt render**, đôi khi qua vài lần `Update` tùy thời điểm, Editor camera và nền tảng. Do đó:

- Ghi riêng **thời điểm quality được yêu cầu**, **asset active thay đổi**, **instance cũ dispose** và **instance mới được tạo**.
- Không lấy tham chiếu pipeline cũ rồi gọi method render riêng sau khi đã đổi asset.
- Không kiểm `currentPipeline.GetType()` ngay trong `Awake` mà không kiểm null.
- Để kiểm chứng sau switch, chờ **camera thực sự vẽ frame**, hoặc dùng sự kiện tạo/hủy pipeline có trong Unity version đang dùng.

### 2.3. Hai loại thay đổi chất lượng

**Trường hợp A:** Low và High dùng **hai `RenderPipelineAsset` khác nhau**; engine có lý do tạo một pipeline instance tương ứng với asset mới và dispose instance cũ.

**Trường hợp B:** Low và High đều trỏ tới **cùng một asset** nhưng khác shadow distance, texture quality, VSync hoặc LOD settings. Đổi quality level **không chứng minh** Unity sẽ tạo instance mới; cần quan sát trên phiên bản đang chạy. Một quality change không phải lúc nào cũng đồng nghĩa pipeline swap.

Nếu muốn đo **vòng đời RenderPipeline**, hãy chọn A trước, rồi dùng B làm **đối chứng**.

## 3. Chuẩn bị project và cấu trúc minh họa

Đề xuất cấu trúc để người học tự tạo trong Unity:

```text
Assets/
├── Rendering/
│   ├── LearningPipelineAsset.cs
│   ├── LearningRenderPipeline.cs
│   ├── LearningUnlit.shader
│   ├── LearningPipelineLow.asset
│   └── LearningPipelineHigh.asset
├── Scripts/
│   ├── PipelineQualitySwitcher.cs
│   └── PipelineLifecycleProbe.cs
└── Scenes/
    └── SRPQualityLab.unity
```

**Điều kiện:** Unity Editor hỗ trợ Scriptable Render Pipeline, môi trường đồ họa có camera thật, một scene đơn giản chứa Cube, Plane, Camera và directional light để làm đối chứng. Trong pipeline unlit mẫu, light **không tác động** lên đối tượng — đây là chủ ý để học vòng đời, không phải lỗi lighting.

Chuẩn bị một shader có **LightMode = `SRPDefaultUnlit`**; shader Built-in Standard hoặc URP/Lit **không tự động tương thích** với pipeline học tập. Nếu thấy vật thể không hiện hoặc hồng, trước tiên kiểm shader pass/tag/material và render path, không kết luận sự kiện Dispose gây lỗi.

### 3.1. Quy tắc khi thử trong Editor

- Gán custom pipeline ở **Project Settings > Graphics** hoặc từng level trong **Project Settings > Quality**.
- Chỉ tạo **một** camera Game View cho vòng đo đầu tiên; Scene View/preview cameras trong Editor có thể khiến `Render` được gọi nhiều lần hơn số frame Game View.
- Có thể dùng Development Player build để kiểm kết quả sau cùng, vì Editor có thêm camera/render hooks và các bước reimport/assembly reload.
- Cấu hình lại trước khi test project khác: asset được gán ở Graphics/Quality ảnh hưởng **cả các scene**, không riêng scene demo.

## 4. Tạo RenderPipelineAsset: nơi giữ cấu hình và factory

Tạo file `LearningPipelineAsset.cs`. Hai assets có thể cùng class nhưng khác màu clear và việc vẽ transparent.

```csharp
using UnityEngine;
using UnityEngine.Rendering;

[CreateAssetMenu(
    fileName = "LearningPipeline",
    menuName = "Rendering/Learning SRP Asset")]
public sealed class LearningPipelineAsset : RenderPipelineAsset
{
    [SerializeField]
    private Color fallbackClearColor = new Color(
        0.07f, 0.12f, 0.19f, 1f);

    [SerializeField] private bool drawTransparents = true;
    [SerializeField] private bool dynamicBatching = false;
    [SerializeField] private bool gpuInstancing = true;

    protected override RenderPipeline CreatePipeline()
    {
        // Chụp giá trị cấu hình vào instance mới.
        // Không cache RenderPipeline object trong asset.
        return new LearningRenderPipeline(
            name,
            fallbackClearColor,
            drawTransparents,
            dynamicBatching,
            gpuInstancing);
    }
}
```

**Ý nghĩa của `CreatePipeline()`:** Unity gọi factory khi cần một pipeline instance cho asset active. Không tự gọi method này từ gameplay code để “đổi pipeline” rồi bỏ quên instance vừa tạo; việc chọn pipeline do **Graphics/Quality Settings và render manager** điều phối.

**Giới hạn:** Inspector thay trường trong asset không bảo đảm tất cả instance đang có **lập tức nhận giá trị mới**. Ví dụ cố ý tạo **bản sao cấu hình** ở constructor; khi asset thay đổi, phải dùng cơ chế rebuild/validate của đúng Unity version hoặc yêu cầu chuyển qua asset khác ở ranh giới an toàn. Không dùng `OnValidate` để tự dispose đối tượng do Unity đang quản lý.

## 5. Viết RenderPipeline: tạo, render và giải phóng

Tạo file `LearningRenderPipeline.cs` trong cùng runtime assembly với asset. Mã dưới đây dùng API `ScriptableRenderContext` theo phong cách **Unity 2022.3/2023.x**, đồng thời cung cấp overload camera array cho tương thích. Unity 6 có thể ưu tiên `List<Camera>`, các API vẽ kiểu `DrawRenderers` đang dần được thay bằng **Renderer Lists/RenderGraph**; cần kiểm đúng Editor đang cài khi chuyển sang sản xuất.

### 5.1. Pipeline minh họa không có shadow/lighting

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class LearningRenderPipeline : RenderPipeline
{
    private static int nextInstanceId;
    private static readonly ShaderTagId UnlitPass =
        new ShaderTagId("SRPDefaultUnlit");

    private readonly int instanceId;
    private readonly string assetName;
    private readonly Color fallbackClear;
    private readonly bool drawTransparents;
    private readonly bool dynamicBatching;
    private readonly bool gpuInstancing;

    // Hỗ trợ overload legacy mà không cấp List mới
    // mỗi frame khi Camera[] được sử dụng.
    private readonly List<Camera> legacyCameraList =
        new List<Camera>(4);

    private bool resourcesDisposed;

    public LearningRenderPipeline(
        string sourceAssetName,
        Color clearColor,
        bool renderTransparents,
        bool useDynamicBatching,
        bool useGpuInstancing)
    {
        instanceId = ++nextInstanceId;
        assetName = sourceAssetName;
        fallbackClear = clearColor;
        drawTransparents = renderTransparents;
        dynamicBatching = useDynamicBatching;
        gpuInstancing = useGpuInstancing;

        Debug.Log(
            "[SRP-LIFE] CREATE #" + instanceId +
            " asset=" + assetName);
    }

    // Overload mới không cần chuyển danh sách camera
    // sang array mỗi frame.
    protected override void Render(
        ScriptableRenderContext context,
        List<Camera> cameras)
    {
        BeginContextRendering(context, cameras);

        for (int i = 0; i < cameras.Count; i++)
        {
            Camera camera = cameras[i];
            if (camera == null)
                continue;

            BeginCameraRendering(context, camera);
            RenderCamera(context, camera);
            EndCameraRendering(context, camera);
        }

        EndContextRendering(context, cameras);
        context.Submit();
    }

    // Backward-compatible signature. Unity versions
    // khác nhau có thể gọi một trong hai overload.
    protected override void Render(
        ScriptableRenderContext context,
        Camera[] cameras)
    {
        legacyCameraList.Clear();
        if (cameras != null)
        {
            for (int i = 0; i < cameras.Length; i++)
                legacyCameraList.Add(cameras[i]);
        }

        Render(context, legacyCameraList);
    }

    private void RenderCamera(
        ScriptableRenderContext context,
        Camera camera)
    {
        if (!camera.TryGetCullingParameters(
                out ScriptableCullingParameters parameters))
            return;

        CullingResults visible =
            context.Cull(ref parameters);

        context.SetupCameraProperties(camera);

        // Mẫu tối giản: clear màu/depth mỗi camera,
        // chưa xử lý overlay camera / preserve target.
        CommandBuffer cmd =
            CommandBufferPool.Get("Learning SRP Clear");

        Color clear = camera.clearFlags ==
            CameraClearFlags.Color
            ? camera.backgroundColor : fallbackClear;

        cmd.ClearRenderTarget(true, true, clear);
        context.ExecuteCommandBuffer(cmd);
        CommandBufferPool.Release(cmd);

        var sortingOpaque = new SortingSettings(camera)
        {
            criteria = SortingCriteria.CommonOpaque
        };
        var drawingOpaque =
            new DrawingSettings(UnlitPass, sortingOpaque)
            {
                enableDynamicBatching = dynamicBatching,
                enableInstancing = gpuInstancing
            };
        var filteringOpaque =
            new FilteringSettings(RenderQueueRange.opaque);

        context.DrawRenderers(
            visible, ref drawingOpaque, ref filteringOpaque);

        if (camera.clearFlags == CameraClearFlags.Skybox)
            context.DrawSkybox(camera);

        if (drawTransparents)
        {
            var sortingTransparent = new SortingSettings(camera)
            {
                criteria = SortingCriteria.CommonTransparent
            };
            var drawingTransparent =
                new DrawingSettings(
                    UnlitPass, sortingTransparent)
                {
                    enableDynamicBatching = dynamicBatching,
                    enableInstancing = gpuInstancing
                };
            var filteringTransparent =
                new FilteringSettings(
                    RenderQueueRange.transparent);

            context.DrawRenderers(
                visible,
                ref drawingTransparent,
                ref filteringTransparent);
        }
    }

    protected override void Dispose(bool disposing)
    {
        if (resourcesDisposed)
            return;

        resourcesDisposed = true;
        Debug.Log(
            "[SRP-LIFE] DISPOSE #" + instanceId +
            " asset=" + assetName +
            " disposing=" + disposing);

        // Nếu pipeline sở hữu persistent RenderTexture,
        // ComputeBuffer, Material: giải phóng tại đây.
        // Trong demo, command buffers chỉ mượn từ pool
        // trong từng camera nên không có GPU buffer riêng.
        legacyCameraList.Clear();

        base.Dispose(disposing);
    }
}
```

### 5.2. Đường đi của một camera

```text
Render(context, cameras)
    |
BeginContextRendering
    |
    +-- Camera A
    |   |-- BeginCameraRendering
    |   |-- TryGetCullingParameters
    |   |-- context.Cull
    |   |-- SetupCameraProperties
    |   |-- Get CommandBuffer -> Clear -> Execute -> Release
    |   |-- DrawRenderers(opaque, SRPDefaultUnlit)
    |   |-- DrawSkybox (nếu cần)
    |   |-- DrawRenderers(transparent, SRPDefaultUnlit)
    |   +-- EndCameraRendering
    |
    +-- Camera B ... (nếu có)
    |
EndContextRendering
    |
context.Submit()
```

Các lời gọi `BeginContextRendering/EndContextRendering` và `BeginCameraRendering/EndCameraRendering` thông báo cho listeners dùng sự kiện `RenderPipelineManager`, giúp công cụ và integration nhận đúng ranh giới render. Trong một custom SRP, bạn **cần tự thiết lập những hooks tương ứng** nếu hệ thống phụ thuộc chúng; không chỉ kế thừa class rồi mặc định mọi sự kiện chuẩn đã được phát đúng.

### 5.3. Điều mã này cố ý chưa làm

- **Không dùng shader pass mặc định của URP/HDRP hoặc Built-in Standard**; chỉ vẽ pass được tag `SRPDefaultUnlit`.
- **Không làm PBR/lighting/shadow**, nên directional light trong scene không đổi màu Cube.
- **Không có MSAA/HDR/postprocess/RenderGraph**; `ScriptableRenderContext.DrawRenderers` là API minh họa phong cách cũ và có thể bị cảnh báo ở Unity 6.
- **Không tôn trọng mọi CameraClearFlags**, camera stacking, scene view gizmos, stereo/XR, render textures hay depth-only overlay camera. Trong demo, mọi camera được clear, nên stacking sẽ không đúng.
- **Không tối ưu render order cho mọi camera type**; pipeline sản xuất cần camera sort/target/clear semantics và SRP Batcher tương ứng.
- **Không tự giữ CommandBuffer mãi**: buffer lấy từ pool phải trả về ngay, kể cả khi thêm logic xử lý lỗi. Nếu có nhiều bước mới, nên dùng `try/finally` quanh tài nguyên mượn.
- **Không log trong mỗi frame**; chỉ constructor/Dispose để tránh log làm thay đổi CPU/GC profile.

### 5.4. Shader thử nghiệm để nhìn thấy mesh

Tạo `LearningUnlit.shader`. Đây là **shader debug kiểu CGPROGRAM/UnityCG**, phù hợp mục đích nhận biết pass `SRPDefaultUnlit`; không phải shader production chuẩn SRP Batcher hay ví dụ Shader Graph.

```shaderlab
Shader "LearningSRP/FlatColor"
{
    Properties
    {
        _Color ("Tint", Color) = (0.2, 0.7, 1, 1)
    }

    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }

        Pass
        {
            Tags { "LightMode"="SRPDefaultUnlit" }

            CGPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            fixed4 _Color;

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
                return _Color;
            }
            ENDCG
        }
    }
}
```

Tạo một Material dùng `LearningSRP/FlatColor`, gán lên Cube và Plane. Đặt camera nhìn thấy các mesh này. Khi chuyển chất lượng giữa hai assets, đổi `fallbackClearColor` hoặc màu Camera Background để quan sát bằng mắt, **nhưng nên dựa vào logs và effective asset** để kết luận pipeline instance đã thay.

**Đừng chỉ dùng màu để chứng minh lifecycle:** màu có thể không thay vì camera đang dùng `CameraClearFlags.Color` (lấy camera.backgroundColor thay vì fallback). Hãy đặt camera clear mode phù hợp hoặc chủ động so logs `CREATE/DISPOSE`.

## 6. Dispose: vòng đời tài nguyên của pipeline instance

Các tài nguyên dùng trong SRP có **owner khác nhau**:

| Tài nguyên | Được tạo ở đâu? | Dọn bằng gì? |
| --- | --- | --- |
| `LearningPipelineAsset.asset` | Unity project/importer. | Unity quản lý ScriptableObject asset; **không Destroy asset** mỗi lần đổi quality. |
| `LearningRenderPipeline` | `CreatePipeline()`. | Unity quản lý active instance và gọi `Dispose` khi thay/không còn dùng. |
| `CommandBufferPool.Get` trong một camera | Mỗi lượt render cần commands. | `CommandBufferPool.Release` sau `ExecuteCommandBuffer`. |
| `new CommandBuffer()` sở hữu lâu dài | Pipeline tự cấp phát. | `CommandBuffer.Release()/Dispose()` tương ứng khi không dùng. |
| `new ComputeBuffer(...)` | Pipeline tạo persistent GPU buffer. | `ComputeBuffer.Release()/Dispose()` theo API khi Dispose. |
| `new Material(shader)` runtime | Pipeline hoặc renderer feature tạo. | `Object.Destroy` (hoặc `DestroyImmediate` ở đường Editor đúng ngữ cảnh). |
| `RenderTexture` runtime | Pipeline tạo cho camera history/postprocess. | `Release` và `Destroy` khi không dùng, theo kiểu tài nguyên. |
| Temporary RT từ CommandBuffer | Một render pass/camera. | `ReleaseTemporaryRT`/API cleanup tương ứng, không giữ qua camera vô hạn. |
| Subscriber của `RenderPipelineManager` | Plugin, monitor, scene component. | Unsubscribe ở `OnDisable/OnDestroy`; không tăng listeners qua reload. |

### 6.1. Tại sao `Dispose(bool)` phải idempotent?

Một tài nguyên GPU bị release hai lần hoặc callback còn giữ pointer tới object đã bị dispose có thể làm xuất hiện cảnh báo, lỗi native hoặc tình trạng rò rỉ khó tái hiện. Vì vậy:

- Dùng cờ để **không thực hiện cleanup lặp**.
- Không dùng instance đã có `disposed=true` cho render mới.
- Nếu sở hữu RenderTexture/ComputeBuffer/Material, kiểm null và reset reference sau release.
- Gọi `base.Dispose(disposing)` đúng hợp đồng class cơ sở.
- Không gọi `Dispose` trực tiếp trên `RenderPipelineManager.currentPipeline` từ một UI menu để đổi quality; để Unity quản lý vòng đời khi thay active asset.

### 6.2. CommandBuffer theo frame khác tài nguyên persistent

Mã ở phần 5 chỉ mượn `CommandBuffer` mỗi camera, submit commands vào `ScriptableRenderContext` rồi trả buffer về pool. Đó là **tài nguyên ngắn hạn**; không nhất thiết lưu trong pipeline object.

Ngược lại, một texture history cho TAA hay buffer light clustering có thể được tạo trong constructor hoặc lazy-create; nếu pipeline Low bị hủy để chuyển High mà bạn quên Dispose, những GPU allocations này sẽ **không tự biến mất chỉ vì một field C# bị thay bằng null**.

Lời khuyên: chỉ cấp tài nguyên persistent khi thực sự cần, theo dõi ownership ở pipeline/camera, và kiểm **Memory Profiler, RenderTexture/Graphics memory và repeated quality switch**.

### 6.3. Không suy một đổi quality = một Dispose

Một quality switch có thể đổi **texture quality/LOD/shadows** nhưng không đổi asset pipeline; khi đó không nhất thiết có `Dispose`. Ngược lại, Unity có thể recreate pipeline bởi **reimport, thay asset properties, domain reload hoặc Editor rebuild** không xuất phát từ UI quality.

Vì vậy **log nên chứa cả asset identity, instance ID, frame count, quality level và nguyên nhân switch dự kiến**. Đo trong **player build** để tách những tác động riêng của Editor.

## 7. Cài đặt Graphics Settings và Quality Settings

### 7.1. Tạo hai RenderPipelineAsset

1. Sau khi C# biên dịch, chọn **Assets > Create > Rendering > Learning SRP Asset** (menu do `CreateAssetMenu` cung cấp).
2. Tạo `LearningPipelineLow.asset`, đặt màu clear khác dễ phân biệt, `Draw Transparents=false` để tối giản.
3. Tạo `LearningPipelineHigh.asset`, đặt màu clear thứ hai, `Draw Transparents=true`. Có thể để các tùy chọn batching/instancing khác nhau để quan sát bằng profiler.
4. Vào **Edit > Project Settings > Graphics**; đặt **Default Render Pipeline** về asset phù hợp (ví dụ Low) cho fallback.
5. Vào **Edit > Project Settings > Quality**; tạo/đặt hai quality levels có tên **Low** và **High** trong ví dụ; gán pipeline asset tương ứng cho từng level. Tên thực tế có thể khác giữa project/Unity versions.
6. Chọn quality khởi động và kiểm `GraphicsSettings.currentRenderPipeline` bằng script hoặc Debug Inspector; chạy Game View và quan sát logs `CREATE`.

**Đừng nhầm `GraphicsSettings.defaultRenderPipeline` với `GraphicsSettings.currentRenderPipeline`.** Default không bắt buộc là active: khi quality có override, current trỏ sang override.

### 7.2. Các trường hợp cấu hình kiểm tra

| Case | Default Graphics | Quality hiện tại | Override | Asset mong đợi |
| --- | --- | --- | --- | --- |
| **G1** | Low | Low | Low | Low |
| **G2** | Low | High | High | High |
| **G3** | Low | Medium | Không gán | Low |
| **G4** | Không gán | Medium | Không gán | `null` (Built-in). |
| **G5** | Không gán | High | High | High |

Nếu chuyển từ G2 sang G3, bạn **đã thay asset High bằng Low** dù Medium không có override. Nếu chuyển từ G1 sang G3, **effective asset vẫn Low**, nên không nên suy rằng bắt buộc xuất hiện một `CREATE/DISPOSE` mới.

### 7.3. Không dùng quality switch để vá shader tương thích

Khi chuyển giữa custom SRP và URP/HDRP hoặc Built-in, **material/shader pass, ánh sáng, renderer features, camera scripts và các postprocess volumes** có thể khác nhau. Unity có thể đổi active asset thành công nhưng scene hiển thị sai hoặc hồng do shader không hỗ trợ.

Khi thử G4 (quay về Built-in), dùng material tương thích Built-in. Khi thử G1/G2 (custom SRP), dùng `LearningSRP/FlatColor`. Bài tập lifecycle phải đánh giá **pipeline thật đang active** trước khi đánh giá đồ họa, không dùng shader hỏng làm bằng chứng rằng factory không chạy.

## 8. Script kiểm vòng đời khi đổi quality

Script này được đặt trên một GameObject trong scene `SRPQualityLab`. UI có hai nút **Low** và **High** gọi public methods `SwitchLow()` và `SwitchHigh()`. Hệ đo subscribe `RenderPipelineManager.activeRenderPipelineCreated` và `activeRenderPipelineDisposed`, được hỗ trợ trong các Unity versions đã kiểm; nếu version không có sự kiện tương ứng, hãy dựa vào constructor/Dispose logs trong pipeline và API version-specific.

### 8.1. `PipelineQualitySwitcher.cs`

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class PipelineQualitySwitcher : MonoBehaviour
{
    [SerializeField] private string lowQualityName = "Low";
    [SerializeField] private string highQualityName = "High";

    private bool switching;

    private void OnEnable()
    {
        RenderPipelineManager.activeRenderPipelineCreated
            += OnPipelineCreated;
        RenderPipelineManager.activeRenderPipelineDisposed
            += OnPipelineDisposing;
    }

    private void OnDisable()
    {
        RenderPipelineManager.activeRenderPipelineCreated
            -= OnPipelineCreated;
        RenderPipelineManager.activeRenderPipelineDisposed
            -= OnPipelineDisposing;
    }

    private void Start()
    {
        LogSnapshot("startup");
    }

    public void SwitchLow()
    {
        RequestSwitch(lowQualityName);
    }

    public void SwitchHigh()
    {
        RequestSwitch(highQualityName);
    }

    private void RequestSwitch(string qualityName)
    {
        // Không xếp nhiều quality-switch coroutines.
        if (switching)
            return;

        int qualityIndex =
            Array.IndexOf(QualitySettings.names, qualityName);

        if (qualityIndex < 0)
        {
            Debug.LogWarning(
                "Quality level không tồn tại: " +
                qualityName, this);
            return;
        }

        StartCoroutine(SwitchRoutine(
            qualityName, qualityIndex));
    }

    private IEnumerator SwitchRoutine(
        string qualityName, int targetIndex)
    {
        switching = true;

        RenderPipelineAsset beforeAsset =
            GraphicsSettings.currentRenderPipeline;
        RenderPipeline beforeInstance =
            RenderPipelineManager.currentPipeline;

        Debug.Log(
            "[SRP-SWITCH] Requested quality=" +
            qualityName +
            " frame=" + Time.frameCount +
            " assetBefore=" + AssetName(beforeAsset) +
            " instanceBefore=" + InstanceName(beforeInstance),
            this);

        // true: áp cả những thay đổi chất lượng tốn kém.
        // Chỉ thực hiện ở menu/loading gate nếu có thể.
        QualitySettings.SetQualityLevel(targetIndex, true);

        RenderPipelineAsset selectedAsset =
            GraphicsSettings.currentRenderPipeline;

        Debug.Log(
            "[SRP-SWITCH] Selected asset immediately=" +
            AssetName(selectedAsset) +
            " qualityIndex=" +
            QualitySettings.GetQualityLevel(), this);

        // Không dùng 1 frame như một bảo đảm tuyệt đối.
        // currentPipeline có thể cập nhật khi camera
        // thật sự render ở những frame tiếp theo.
        for (int i = 0; i < 6; i++)
            yield return null;

        RenderPipeline afterInstance =
            RenderPipelineManager.currentPipeline;

        Debug.Log(
            "[SRP-SWITCH] Observed after frames=" +
            InstanceName(afterInstance) +
            " sameInstance=" +
            ReferenceEquals(
                beforeInstance, afterInstance),
            this);

        LogSnapshot("after-request");
        switching = false;
    }

    private void OnPipelineCreated()
    {
        Debug.Log(
            "[SRP-EVENT] CREATED frame=" + Time.frameCount +
            " instance=" + InstanceName(
                RenderPipelineManager.currentPipeline),
            this);
    }

    private void OnPipelineDisposing()
    {
        Debug.Log(
            "[SRP-EVENT] DISPOSING frame=" + Time.frameCount +
            " instance=" + InstanceName(
                RenderPipelineManager.currentPipeline),
            this);
    }

    private void LogSnapshot(string label)
    {
        Debug.Log(
            "[SRP-SNAPSHOT] " + label +
            " default=" + AssetName(
                GraphicsSettings.defaultRenderPipeline) +
            " qualityOverride=" + AssetName(
                QualitySettings.renderPipeline) +
            " effective=" + AssetName(
                GraphicsSettings.currentRenderPipeline) +
            " runtime=" + InstanceName(
                RenderPipelineManager.currentPipeline),
            this);
    }

    private static string AssetName(
        RenderPipelineAsset asset)
    {
        return asset == null ? "<Built-in/null>"
            : asset.name;
    }

    private static string InstanceName(
        RenderPipeline pipeline)
    {
        if (pipeline == null)
            return "<not-created/null>";

        return pipeline.GetType().Name +
            " disposed=" + pipeline.disposed;
    }
}
```

**Giới hạn của phép đo:** đợi 6 frame để **quan sát** không phải bảo đảm instance đã cập nhật, nhất là khi không có camera render. Nếu phải đồng bộ một thao tác cần pipeline thật sự sẵn sàng, dùng **sự kiện `activeRenderPipelineCreated`/điều kiện readiness có timeout theo version**; không truy cập một instance cũ sau switch chỉ vì một phép so object cho kết quả bất ngờ.

### 8.2. Timeline mẫu khi Low và High là hai assets khác nhau

```text
Frame 100: Low đang render (instance #1)
Frame 101: người dùng nhấn High
           QualitySettings.SetQualityLevel(High)
           effective asset -> High (cập nhật lựa chọn)
Frame 102+: Unity disposed pipeline #1
            Unity gọi High.CreatePipeline()
            pipeline #2 được tạo khi camera cần render
Frame sau:  RenderPipelineManager.currentPipeline -> #2
```

Mốc frame là **minh họa**, không phải cam kết mọi Editor/platform đều dispose/create đúng Frame 102. Dùng log `[SRP-LIFE]` trong constructor/Dispose và event để thu timeline thật; một camera Scene View có thể kích hoạt render sớm hơn dự kiến.

### 8.3. Đối chứng: hai quality levels cùng asset

Gán cả Low và High vào `LearningPipelineLow.asset` rồi lặp lại:

- `QualitySettings.GetQualityLevel()` thay đổi.
- `GraphicsSettings.currentRenderPipeline` vẫn trỏ vào **cùng asset**.
- Không bắt buộc có `CreatePipeline()/Dispose` mới chỉ vì thay level.
- Nếu thấy pipeline bị recreate, kiểm yếu tố khác: Editor reload, asset reimport, thay settings hoặc vòng đời render manager; **không kết luận quality API luôn rebuild mọi lần**.

### 8.4. Vì sao không dùng type-changed event làm tín hiệu duy nhất?

Low và High đều sinh instance của **cùng class `LearningRenderPipeline`**. `RenderPipelineManager.activeRenderPipelineTypeChanged` theo tên gọi phản ánh **đổi loại pipeline**, không nhất thiết được gọi khi chỉ đổi **asset/instance cùng type**. Vì vậy đo **effective asset và sự kiện created/disposed**, không dựa duy nhất vào type-changed event.

## 9. Lifecycle event, quality change và memory leak

### 9.1. Chủ thể tạo và hủy có trách nhiệm khác nhau

```text
Project asset
  |
  +-- CreatePipeline()
         |
         +-- Instance A
               |-- Render many frames
               |-- owns persistent GPU objects
               +-- Dispose() on switch/rebuild
                        |
                   release resources
                        |
                   no further Render calls

  +-- CreatePipeline()
         |
         +-- Instance B
               |-- Render many frames
               +-- Dispose() later
```

Một custom `RenderPipelineAsset` có thể sống trong Project/scene mà không có Render() nào chạy; `CreatePipeline` là factory do hệ thống render gọi khi cần. Việc **asset vẫn còn trong bộ nhớ sau một lần switch** không có nghĩa instance cũ bị leak.

### 9.2. Các anti-pattern hay gặp

| Anti-pattern | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Cache `RenderPipelineManager.currentPipeline` trong static field rồi dùng mãi. | Tham chiếu tới instance đã Dispose sau switch. | Chỉ dùng để quan sát hoặc lấy lại sau created event, kiểm `disposed`. |
| Tự `new LearningRenderPipeline()` trong UI và gán vào một biến. | Instance không tham gia lifecycle được Graphics/Quality Settings quản lý. | Chọn `RenderPipelineAsset` qua Graphics/Quality, Unity gọi factory. |
| Tạo `Material`, `RenderTexture` mỗi frame mà không dọn. | Memory/GC/GPU resource tăng theo số frame. | Dùng temporary pool/owner, dispose ở đúng vòng đời. |
| Không `Release` `CommandBufferPool.Get`. | Pool bị mất reuse, tăng allocation. | Get/Execute/Release, kiểm exit paths. |
| Gọi `Dispose` trên pipeline active từ gameplay. | Render manager đang tham chiếu instance không hợp lệ. | Để Unity xử lý khi đổi asset/rebuild. |
| Giữ event subscription từ object đã destroy. | Callback trùng, memory leak, lỗi MissingReference. | Unsubscribe ở `OnDisable/OnDestroy`. |
| Dùng `Time.frameCount` làm bằng chứng chỉ có một Render. | Editor nhiều camera/render views, manual Camera.Render. | Đếm camera/context theo log/profiler, kiểm player build. |
| Đổi quality trong mỗi Update khi FPS thấp. | Recreate/shader warmup/alloc liên tục. | Áp policy ở menu hoặc khi thực sự cần, dùng hysteresis. |

### 9.3. Giải phóng tài nguyên cụ thể nếu mở rộng pipeline

Giả sử về sau thêm một GPU buffer dài hạn:

```csharp
// Mảnh code minh họa nằm trong LearningRenderPipeline.
private ComputeBuffer objectDataBuffer;

private void EnsureBuffer()
{
    if (objectDataBuffer == null)
        objectDataBuffer = new ComputeBuffer(
            count: 128, stride: sizeof(float) * 4);
}

private void ReleaseBuffer()
{
    if (objectDataBuffer == null)
        return;

    objectDataBuffer.Release();
    objectDataBuffer = null;
}
```

`EnsureBuffer()` chỉ chạy khi cần. `ReleaseBuffer()` được gọi từ `Dispose(bool)` của pipeline owner, không từ một camera script không sở hữu buffer. Đây là **mảnh bổ sung**, không phải phần phải chép nguyên vào mã ở phần 5; nếu triển khai, phải khai báo field/method và gọi release đúng một nơi, tránh giữ hai phiên bản Dispose.

### 9.4. Đo rò rỉ theo chu kỳ, không theo một lần đổi

Trên **player build**, làm:

1. Khởi động Low, chờ đủ warmup, đo **graphics memory, native allocations, managed heap và RenderTexture count** làm baseline.
2. Switch Low → High → Low nhiều lần với **khoảng chờ ổn định**, sau mỗi vòng ghi mức memory đã ổn định.
3. Phân biệt **cache/pooling hợp lệ** (tăng ban đầu rồi ổn định) với **leak thực** (tăng lặp lại theo số switches).
4. So Profiler Timeline các frame switch để tìm spike CPU: tạo material/buffer, shader compilation, pipeline rebuild.
5. Kiểm `[SRP-LIFE] CREATE/DISPOSE` và số event listeners, không chỉ nhìn FPS.

**Đừng gọi `GC.Collect()` mỗi lần chuyển quality** để “chữa rò rỉ GPU”: managed GC không tự giải phóng các GPU resources bị giữ bởi owner còn sống.

## 10. Kiểm thử lifecycle theo cấu hình, Editor và player

### 10.1. Quy trình tái hiện trước khi đo

1. Mở `SRPQualityLab`, chỉ bật một Game Camera trong lần đo đầu.
2. Xác nhận **Low asset** và **High asset** là hai `LearningPipelineAsset` riêng biệt.
3. Cấu hình `GraphicsSettings.defaultRenderPipeline` và Quality overrides theo bảng G1–G5.
4. Nhấn Play, quan sát một `CREATE` khi pipeline active lần đầu cần render (số event trong Editor có thể nhiều hơn).
5. Nhấn **High** → chờ camera render → kiểm current asset, Dispose của old instance và Create của new instance.
6. Nhấn **Low** → lặp lại. Sau đó dùng **cùng asset cho cả hai quality** để làm đối chứng.
7. Tắt Play, kiểm có cleanup và không để static listeners từ scene/object cũ sống sai vòng đời.
8. Build standalone player rồi thực hiện các phép đo tương tự; không lấy Editor Scene View làm chuẩn duy nhất về số Render calls.

**Trước mỗi chuỗi đo**, ghi rõ **quality hiện tại, effective asset, runtime instance, loại camera, Unity version và điều kiện cache/warmup**; nếu không, hai lần chuyển quality có thể nhìn giống nhau nhưng thực chất đang dùng asset khác.

### 10.2. Ma trận kiểm thử chức năng

| Mã | Tình huống | Quan sát/tiêu chí đạt |
| --- | --- | --- |
| **R01** | Graphics default Low, quality Low override Low. | Effective asset Low; khi render, có instance `LearningRenderPipeline`. |
| **R02** | Chuyển Low → High, override khác asset. | Asset active chuyển High; instance cũ được dispose và new instance được tạo khi camera render. |
| **R03** | Chuyển High → Low. | Asset trở lại Low; không dùng instance High đã dispose. |
| **R04** | Chuyển Low → Medium không có override, default Low. | Asset vẫn Low; không mặc định đòi Create/Dispose mới. |
| **R05** | Graphics default và quality override đều null. | Effective asset null, Unity dùng Built-in; test shader tương thích riêng. |
| **R06** | Quality Low và High cùng trỏ một asset. | Đổi quality index, nhưng không yêu cầu tạo mới instance chỉ vì quality label thay. |
| **R07** | Startup chưa camera nào render. | `currentPipeline` có thể null; monitor không crash. |
| **R08** | Bấm High rồi Low liên tục. | Switcher chặn overlapping coroutines; trạng thái cuối theo input policy. |
| **R09** | Scene View và Game View cùng hoạt động. | Log Render có thể nhiều cameras; không suy một Render/fixed frame. |
| **R10** | Inspector thay asset parameters. | Kiểm cách Editor rebuild/invalidates pipeline theo version; không giả định instant update. |
| **R11** | Enter/Exit Play Mode, domain reload hoặc disable domain reload. | Không có stale instance reference hoặc listeners trùng; IDs chỉ phục vụ debug. |
| **R12** | Create/Dispose lặp 20 lượt. | Graphics/native memory trở về mức ổn định sau warmup; không tăng đều mỗi switch. |
| **R13** | Shader Built-in Standard trong custom pipeline. | Có thể không được vẽ đúng; test pass `SRPDefaultUnlit` để cô lập nguyên nhân. |
| **R14** | Camera clear flags Skybox/Color/Depth. | So hành vi với giới hạn clear của pipeline demo, không báo camera stacking đạt chuẩn. |
| **R15** | Opaque và transparent render queues. | Objects có supported pass được vẽ theo toggle trong Asset; không hứa PBR/blending hoàn chỉnh. |
| **R16** | Player build Windows/Android. | Pipeline asset thực sự included, shader variants tương thích, không missing material/pass. |
| **R17** | GPU/CPU profiler qua quality switch. | Ghi switch frame spike, steady-state time; phân biệt Editor overhead. |
| **R18** | Dùng Graphics asset URP/HDRP thay custom trong bản test. | Không giả định custom shader hoạt động ở pipeline khác; kiểm compatibility. |
| **R19** | Chuyển quality khi gameplay đang dùng offscreen RenderTexture. | Đánh giá reset/recreate resource cần thiết; không giữ state của pipeline cũ. |
| **R20** | Quality UI gọi SetQualityLevel với tên không tồn tại. | Script cảnh báo, không làm thay đổi active asset hoặc crash. |

### 10.3. Những thông tin nên đưa vào log kiểm thử

```text
BuildId: Windows-2022.3-lab-001
Unity version: ghi chính xác phiên bản đang chạy
Quality request: High
Graphics default asset: LearningPipelineLow
Quality override: LearningPipelineHigh
GraphicsSettings.currentRenderPipeline:
    LearningPipelineHigh
RenderPipelineManager.currentPipeline:
    LearningRenderPipeline (chỉ sau khi camera render)
Lifecycle: DISPOSE #1, CREATE #2
Frame time switch spike: đo bằng Profiler (không suy từ log)
Shader pass: SRPDefaultUnlit
```

Không dùng những **số ID ví dụ** làm điều kiện test tuyệt đối: sau domain reload, Editor tạo thêm render views hoặc một lần asset validation có thể làm thứ tự ID khác. Test hướng vào **effective asset đúng, không có invalid instance được dùng và resource không leak**.

### 10.4. Những thứ Unity Editor có thể khiến kết quả khác player

- **Scene View/Inspector material preview** là những camera/render yêu cầu ngoài Game Camera.
- **Domain/assembly reload và reimport** có thể destroy/recreate pipeline ngoài luồng quality UI.
- **Editor-only gizmos/handles** cần render hooks hoặc rendering paths mà pipeline tối giản chưa hỗ trợ.
- **Managed allocations** và CPU overhead của Editor không phản ánh chính xác player build.
- **Shader compilation/graphics API differences** giữa Windows và Android có thể khiến pipeline demo render khác; cần kiểm mobile GPU thật.

Do đó cần hai cấp bằng chứng: Editor để điều tra lifecycle và **player build** để khẳng định tính đúng đắn/hiệu năng ở thiết bị mục tiêu.

## 11. Đo hiệu năng và ra quyết định đổi chất lượng

### 11.1. Frame budget theo FPS

| Mục tiêu FPS | Ngân sách một frame |
| --- | ---: |
| **30 FPS** | **33,33 ms** |
| **60 FPS** | **16,67 ms** |
| **90 FPS** | **11,11 ms** |
| **120 FPS** | **8,33 ms** |

Đây là **ngân sách tổng mỗi frame**, không chỉ phần custom pipeline. Một game đạt GPU 10 ms nhưng CPU main thread 25 ms chưa thể đạt 60 FPS ổn định. CPU/GPU có thể overlap và VSync/frame cap ảnh hưởng frame pacing; **không lấy CPU+GPU ms cộng đơn giản** rồi tuyên bố đó là frame time.

### 11.2. Đo tạo/hủy pipeline bằng profiler

Nên ghi:

| Metric | Vì sao cần? |
| --- | --- |
| CPU frame time p50/p95/p99 | Biết switch có hitch và frame pacing thay đổi không. |
| GPU frame time p50/p95/p99 | Biết Low/High khác GPU workload ở trạng thái ổn định không. |
| CreatePipeline/Dispose duration | Chi phí chuẩn bị và giải phóng tài nguyên riêng. |
| Managed GC allocations | Phát hiện boxing, string logs hoặc cấp List per frame. |
| Native/Graphics/RenderTexture memory | Phát hiện buffer/texture không được giải phóng. |
| Render calls / draw calls / batches | Thay shader pass, instancing và clear behavior ảnh hưởng work. |
| Shader compile/warmup | Giải thích spike lần đầu khác những lần switch sau. |
| Scene/camera count | Giải thích số lần Render hoặc camera-specific resources. |

Mỗi phép đo nên chạy cùng scene, camera, resolution, platform graphics API và quality configuration; thử cả **cold switch** sau khởi động và **warm switch** sau đã dùng hai assets.

### 11.3. Không switch quality liên tục để đuổi FPS

Một hệ tự động điều chỉnh chất lượng mà chỉ nhìn FPS ở frame vừa rồi rồi đổi pipeline ngay có thể lặp:

```text
FPS tụt một frame -> chọn Low -> pipeline rebuild spike
FPS tăng ngay -> chọn High -> rebuild spike
FPS tụt -> chọn Low -> ...
```

Với hệ adaptive quality, áp **hysteresis**, cửa sổ đo ổn định, giới hạn tần suất switch và phân biệt thay đổi **render scale/shadow quality** nhẹ hơn với thay **toàn RenderPipelineAsset**. Không chuyển asset mỗi frame. Khi cần chuyển renderer lớn, nên chọn ở **settings menu/loading gate** rồi thông báo rõ tác động có thể xảy ra.

## 12. Bài thực hành: đo vòng đời trong game Orbital Yard

**Bối cảnh giả định:** `Orbital Yard` là game Unity có scene với Cube/Plane, một Camera, shader `LearningSRP/FlatColor` và hai pipeline assets `RP_Low`/`RP_High` cùng loại `LearningPipelineAsset`. Graphics default là RP_Low. Quality override: Low = RP_Low; High = RP_High; Medium không có override (kế thừa default).

### 12.1. Dữ liệu cho từng tình huống

| Tình huống | Giá trị giả định |
| --- | --- |
| **L1 — start** | App bắt đầu Low và đã render bằng **instance #1** của RP_Low. |
| **L2 — switch High** | Quality đổi sang High, sau một lượt render Unity dispose #1 và tạo **#2** từ RP_High. |
| **L3 — switch Medium** | Medium không override; effective asset trở về RP_Low, dispose #2 và tạo **#3**. |
| **L4 — switch Low** | Low cũng trỏ RP_Low; giả định trong ca này **không có recreate vì không đổi effective asset**. |
| **L5 — switch High** | Sau camera render, dispose #3 và tạo **#4** từ RP_High. |
| **Hiệu năng Low (steady)** | CPU **4,7 ms**, GPU **5,3 ms**. |
| **Hiệu năng High (steady)** | CPU **5,2 ms**, GPU **12,4 ms**. |
| **Frame switch spike** | Một frame trên player bị **38,0 ms** khi tạo pipeline/chuẩn bị graphics resources, chưa quy trách nhiệm cho stage cụ thể. |
| **Memory test** | Ở Low, graphics memory ổn định **180 MB** sau warmup. Sau nhiều vòng Low ↔ High rồi trở lại Low, một phiên bản bị lỗi tăng **12 MB mỗi vòng**. |

**Phạm vi giả định:** L1–L5 là **một timeline tuần tự**, còn phép đo steady CPU/GPU và memory leak là **những thí nghiệm riêng**. Giả định chỉ có một camera, không reimport/domain reload, không đổi asset ngoài chuỗi. Các con số là dữ liệu workshop, **không phải benchmark Unity thật**.

### 12.2. Yêu cầu thực hành

1. Vẽ timeline effective `RenderPipelineAsset` và active `RenderPipeline` qua L1–L5. Chỉ ra bước nào quality index đổi **nhưng asset không đổi**.
2. Theo L1–L5, có **bao nhiêu instance đã được tạo**, **bao nhiêu lần dispose**, và **bao nhiêu instance còn active** ở cuối? Vì sao không được đem con số này áp vào mọi phiên chạy trong Editor?
3. Nếu ngay sau gọi `SetQualityLevel(High)`, `GraphicsSettings.currentRenderPipeline` đã trỏ RP_High nhưng `RenderPipelineManager.currentPipeline` còn #1, có chứng minh swap thất bại không? Nêu cách xác minh đúng.
4. Tại L3, Medium không override. Asset nào được dùng và vì sao? Nếu Graphics default cũng null thì kết luận thay đổi thế nào?
5. Với thời gian steady, Low và High có nằm trong ngân sách **60 FPS**, **90 FPS** và **120 FPS** nếu xét riêng GPU bottleneck không? Nêu rõ CPU vẫn cần được kiểm.
6. Frame switch **38,0 ms** vượt ngân sách 60 FPS bao nhiêu ms? Một spike này có chứng minh game luôn chỉ đạt 26 FPS không?
7. Sau **5 vòng** switch Low ↔ High và quay Low, nếu graphics memory tăng đều 12 MB/vòng từ 180 MB thì còn bao nhiêu MB? Đó đã là bằng chứng chắc chắn leak chưa, cần thêm những quan sát nào?
8. Nếu Low và High dùng cùng một `RP_Low.asset` nhưng đổi shadow distance, có nên yêu cầu logs CREATE/DISPOSE cho mọi lần đổi mức không?
9. Với shader URP/Lit đặt trên Cube nhưng custom pipeline chỉ vẽ pass `SRPDefaultUnlit`, vật thể có thể không hiển thị. Chẩn đoán theo thứ tự nào để không nhầm với lỗi lifecycle?
10. Thiết kế ma trận tối thiểu **8 ca**: default vs override, same asset, Built-in fallback, quality switch spam, playmode reload, shader compatibility, GPU memory và Android player build.

### 12.3. Gợi ý tự đối chiếu

- **L1–L5:** RP_Low/#1 → RP_High/#2 → RP_Low/#3 → RP_Low/#3 → RP_High/#4. Bước **L4** đổi quality index nhưng effective asset vẫn RP_Low.
- Có **4 instance được tạo**, **3 lần dispose**, **1 instance active** ở cuối **theo giả định timeline**. Trong Editor có thể có scene/preview cameras, reimport và domain reload nên số lượt render/recreate không giống.
- `GraphicsSettings.currentRenderPipeline` phản ánh asset chọn **ngay**, còn `RenderPipelineManager.currentPipeline` có thể chưa cập nhật trước khi camera render; đợi created event/actual render frame, không xem như lỗi.
- **Medium** fallback về Graphics default RP_Low; nếu default cũng null thì Built-in, miễn Medium không có override.
- **Low GPU 5,3 ms:** thấp hơn 16,67; 11,11; 8,33, nên đạt điều kiện GPU budget ở 60/90/120. **High GPU 12,4 ms:** dưới 16,67 nên đủ cho 60, nhưng vượt 11,11 và 8,33 nên không đủ cho 90/120 **nếu GPU là giới hạn**, chưa tính VSync/CPU.
- 38,0 ms vượt 60 FPS budget `38,0−16,67=21,33 ms`. Spike một frame có thể gây giật, không phải kết luận steady FPS luôn là `1000/38≈26,3`.
- Memory sau 5 vòng là `180+5×12=240 MB`. Xu thế tăng đều là **dấu hiệu đáng điều tra**, nhưng cần kiểm cache/warmup, Profiler snapshots, allocations còn giữ owner và memory sau ổn định; không gọi mọi cache tăng ban đầu là leak.
- Hai quality cùng một asset **không bắt buộc tạo instance mới**. Shader URP/Lit không có pass mà custom pipeline vẽ có thể không hiện dù lifecycle đúng; cần kiểm Frame Debugger, pass tags/material/pipeline và camera visibility.

## 13. Những lỗi thường gặp khi tự viết pipeline

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm và xử lý |
| --- | --- | --- |
| `CreatePipeline` không được gọi | Asset chưa được chọn, không có camera render, Editor chưa tới render frame. | Kiểm Graphics/Quality overrides và current effective asset. |
| `currentPipeline=null` ở `Awake` | Instance chưa được tạo khi startup. | Đợi camera render/sự kiện created, kiểm null. |
| Chuyển Low/High nhưng không có Dispose | Cả hai quality trỏ cùng một asset. | So asset references, đừng chỉ so quality name. |
| Có nhiều CREATE logs trong Editor | Preview camera, reimport/domain reload hoặc rebuild. | Test player build và ghi nguyên nhân, không gắn với một frame. |
| Model không vẽ/hồng | Shader thiếu pass `SRPDefaultUnlit` hoặc sai pipeline. | Dùng shader debug đúng tag, kiểm DrawRenderers/Frame Debugger. |
| Background không đổi khi đổi asset | CameraClearFlags.Color dùng camera.backgroundColor. | Thay backgroundColor hoặc chọn clear mode phù hợp cho demo. |
| Scene bị clear nhiều lần | Demo clear mỗi camera, không hỗ trợ stacking. | Viết camera/target clear policy trước sản xuất. |
| Frame CPU/GC tăng do render | Cấp List/CommandBuffer/material/string trong mỗi frame. | Reuse lists, command pool và Profiler; tránh log per camera. |
| Frame giật khi đổi quality | Rebuild graphics resources/shader warmup. | Chuyển ở menu, đo cold/warm switch và budget. |
| GPU memory tăng sau mỗi switch | Persistent buffer/RT/material chưa dispose. | Track owner, thực hiện Dispose đúng API. |
| Callback create/dispose chạy hai lần | Subscriber không unsubscribe sau scene reload. | OnEnable/OnDisable đối xứng, kiểm singleton. |
| Bật shader URP khi custom pipeline active | Custom pipeline thiếu render features/shader passes. | Chọn shader tương thích hoặc dùng URP thay custom. |
| Bật cùng lúc default và override rồi test nhầm | Quên priority của Quality override. | Ghi Graphics default, Quality override, effective asset. |
| Thay `QualitySettings.SetQualityLevel` liên tục | Không có cooldown/hysteresis. | Rate-limit, chuyển khi có lý do thực và kiểm UX. |
| Frame Debugger có draw nhưng ảnh trống | Clear/draw order, camera target hoặc shader lỗi. | Xem render events và render target, không chỉ số draw calls. |

## 14. Checklist nghiệm thu

- [ ] Có đúng một class `RenderPipelineAsset` với `CreatePipeline` tạo instance theo cấu hình, không cache pipeline object bền trong asset.
- [ ] Có class `RenderPipeline` với `Render` và `Dispose(bool)` đúng hợp đồng của Unity version.
- [ ] Render loop có culling, camera setup, clear, draw phù hợp, và `ScriptableRenderContext.Submit`.
- [ ] Mỗi `CommandBufferPool.Get` đều có `Release`, không giữ buffer dùng ngắn hạn vô hạn.
- [ ] Materials/shaders có pass tương thích; debug shader được kiểm trong Player build.
- [ ] Graphics default và per-quality overrides được ghi rõ; effective asset đọc từ `GraphicsSettings.currentRenderPipeline`.
- [ ] Không nhầm `RenderPipelineManager.currentPipeline` có thể cập nhật trễ hoặc null ở startup.
- [ ] Có logs/sự kiện created/disposed và không truy cập pipeline instance đã dispose.
- [ ] Đã kiểm đổi giữa **hai assets khác nhau** và đối chứng **hai levels chung asset**.
- [ ] Có test fallback Built-in khi cả default và override null.
- [ ] Có xử lý resource cleanup cho persistent GPU buffers/textures/materials nếu pipeline được mở rộng.
- [ ] Không giả định demo có PBR/shadow/URP UI camera stacking/RenderGraph/XR đầy đủ.
- [ ] Có test repeated switch/PlayMode reload để phát hiện callbacks trùng và memory không ổn định.
- [ ] Đã đo CPU/GPU, memory/GC và switch frame spikes trên **player build của thiết bị đích**.
- [ ] Có quality-switch policy hợp lý (menu/hysteresis), không rebuild pipeline liên tục vì dao động FPS ngắn.
- [ ] Code được đối chiếu đúng Unity Editor/API version; không dùng đoạn `DrawRenderers` cũ như giải pháp production cho Unity 6 mà không xem API Renderer Lists/RenderGraph.

**Ghi nhớ:** `RenderPipelineAsset` là **cấu hình/factory**, `RenderPipeline` là **instance render có tài nguyên cần dọn**. Quality override chọn asset active theo thứ tự ưu tiên, nhưng instance không bắt buộc đổi tức thời ở cùng frame; và **đổi quality level chưa chắc đổi asset**. Kiểm **asset → Create → Render → Dispose**, sau đó đo thực trên player và đối chiếu bộ nhớ mới là cách xác nhận vòng đời đúng.

## Tài liệu tham khảo chính thức

- [Unity Manual — Tạo Render Pipeline Asset và Render Pipeline instance](https://docs.unity3d.com/Manual/srp-creating-render-pipeline-asset-and-render-pipeline-instance.html): hai lớp, factory và instance.
- [Unity Manual — Change or detect active render pipeline](https://docs.unity3d.com/6000.1/Documentation/Manual/srp-setting-render-pipeline-asset.html): Graphics default, Quality overrides và thay pipeline.
- [Unity Scripting API — RenderPipelineAsset.CreatePipeline](https://docs.unity3d.com/ScriptReference/Rendering.RenderPipelineAsset.CreatePipeline.html): lifecycle factory của SRP.
- [Unity Scripting API — RenderPipeline.Render](https://docs.unity3d.com/ScriptReference/Rendering.RenderPipeline.Render.html): `ScriptableRenderContext` và camera collection overloads.
- [Unity Scripting API — GraphicsSettings.currentRenderPipeline](https://docs.unity3d.com/ScriptReference/Rendering.GraphicsSettings-currentRenderPipeline.html): asset active ở quality level hiện tại.
- [Unity Scripting API — RenderPipelineManager.currentPipeline](https://docs.unity3d.com/ScriptReference/Rendering.RenderPipelineManager-currentPipeline.html): instance active có thể chỉ cập nhật sau khi render.
- [Unity Scripting API — QualitySettings.renderPipeline](https://docs.unity3d.com/ScriptReference/QualitySettings-renderPipeline.html): quality override và fallback.
- [Unity Scripting API — QualitySettings.SetQualityLevel](https://docs.unity3d.com/ScriptReference/QualitySettings.SetQualityLevel.html): đổi quality level.
- [Unity Scripting API — RenderPipelineManager.activeRenderPipelineCreated](https://docs.unity3d.com/ScriptReference/Rendering.RenderPipelineManager-activeRenderPipelineCreated.html): thông báo sau tạo instance.
- [Unity Scripting API — RenderPipelineManager.activeRenderPipelineDisposed](https://docs.unity3d.com/ScriptReference/Rendering.RenderPipelineManager-activeRenderPipelineDisposed.html): thông báo trước hủy instance.
- [Unity Scripting API — ScriptableRenderContext](https://docs.unity3d.com/ScriptReference/Rendering.ScriptableRenderContext.html): Cull, DrawRenderers/RendererList, ExecuteCommandBuffer và Submit.
- [Unity Scripting API — CommandBufferPool](https://docs.unity3d.com/ScriptReference/Rendering.CommandBufferPool.html): mượn/trả command buffers.
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): theo dõi render events và draw calls.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): CPU, GPU và bộ nhớ trên player build.

> **Lưu ý phiên bản:** Unity 2022.3/2023.x và Unity 6 có thể khác về `RenderPipeline.Render` camera overload, SRP event hooks, lệnh `DrawRenderers` cũ và hướng chuyển sang Renderer Lists/RenderGraph. Ví dụ là **pipeline học tập không có PBR/shadow/stacking/XR**, chưa biên dịch và chưa benchmark trong project thực. Hãy kiểm API theo phiên bản Unity đang cài, kiểm shader/pass trên player build và thử đổi quality tại ranh giới an toàn trước khi áp dụng cho trò chơi sản xuất.
