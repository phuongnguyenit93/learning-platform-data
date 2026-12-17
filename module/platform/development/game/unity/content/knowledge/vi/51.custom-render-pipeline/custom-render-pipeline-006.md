# Chọn lượt shader theo ShaderTagId và tách hàng đợi vật liệu đục với trong suốt trong Unity

Bạn đang viết một **Scriptable Render Pipeline (SRP)** riêng cho game Unity. Scene có một bức tường không trong suốt, hàng rào alpha-cutout và hai tấm kính màu. Khi dùng một lệnh vẽ tất cả renderer theo cùng thứ tự, tấm kính phía sau có thể che tấm kính phía trước; khi chỉ đổi `Tags { "Queue"="Transparent" }` trong shader, vật thể vẫn có thể che khuất sai vì shader đang ghi vào depth buffer. Một lỗi khác: mesh có trong camera view nhưng **không được vẽ**, bởi pipeline yêu cầu pass `"GameForward"` mà shader chỉ có `"UniversalForward"`. Cả hai đều liên quan tới việc chọn **shader pass** và điều phối **render queue**, nhưng chúng là hai cơ chế khác nhau.

Bài thuộc chương **Tự viết render pipeline** trong module **GAME_UNITY**: phát triển và phát hành trò chơi Unity bằng Scene, GameObject/prefab, C# và MonoBehaviour, tích hợp đồ họa, vật lý, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Chúng ta xây một Custom SRP nhỏ: cull theo camera, chọn shader pass bằng `ShaderTagId`, vẽ **opaque trước**, vẽ skybox, sau đó vẽ **transparent**, thiết lập sort/depth/blend đúng, rồi kiểm kết quả bằng Frame Debugger và profiler.

**Phạm vi phiên bản:** mẫu C# trình bày API SRP kiểu `ScriptableRenderContext.DrawRenderers` + `DrawingSettings`/`FilteringSettings` vốn phổ biến trong các bản Unity LTS trước đây. Ở những bản Unity mới, API này có thể bị đánh dấu obsolete/được định hướng thay bằng **RendererList** và các đường **RenderGraph** phù hợp SRP; không trộn code `DrawRenderers` với một ví dụ RenderGraph chưa triển khai. Các nguyên lý `ShaderTagId`, shader `LightMode`, `RenderQueueRange`, depth, blend và sorting vẫn là trọng tâm; khi triển khai hãy đối chiếu **Scripting API của đúng Unity/Render Pipeline package**. Bài không phải renderer hoàn chỉnh cho production, không tự tái tạo URP/HDRP.

## 1. Kết quả học tập và dấu hiệu làm đúng

Sau bài, bạn có thể:

1. Phân biệt **shader `LightMode` pass tag**, **`Queue` SubShader tag**, **`RenderType` tag** và **`material.renderQueue`**.
2. Hiểu `DrawingSettings` dùng danh sách `ShaderTagId` để ưu tiên **pass hợp lệ**, khác với việc tự động vẽ tất cả pass.
3. Phân loại vật liệu bằng `FilteringSettings(RenderQueueRange.opaque)` và `FilteringSettings(RenderQueueRange.transparent)`, không lọc bằng tên shader.
4. Đặt `SortingCriteria.CommonOpaque` cho lượt đục và `SortingCriteria.CommonTransparent` cho lượt trong suốt; giải thích vì sao thứ tự quan trọng.
5. Chỉ ra vai trò của `ZWrite`, `ZTest`, `Blend` và `Cull` khi shader pass được thực thi.
6. Đọc và sửa mã `RenderPipelineAsset`, `RenderPipeline`, hai shader ví dụ và cách gắn chúng vào Unity Editor.
7. Xác định nguyên nhân mesh không render, trong suốt che sai, alpha cutout mất bóng, depth artifacts hay render queue bị override.
8. Dựng bảng kiểm Frame Debugger, test EditMode và case study phân loại queue có đáp án.

**Điều kiện đạt:** trong Camera Game, vật thể `Opaque` và `AlphaTest` vẽ trước, skybox ở giữa, kính `Transparent` vẽ sau. Pass `GameForward` được chọn đúng, object được filter theo queue, cùng một object không bị vẽ lại do vô tình gọi cả hai nhóm, và vị trí trước/sau của kính nhìn đúng trong giới hạn object-level sorting.

## 2. Một object đi qua những bộ lọc nào?

Một mesh chỉ xuất hiện khi nhiều điều kiện cùng đạt. Pipeline không lấy mọi GameObject trong Scene rồi vẽ một cách tùy ý:

~~~text
Camera (frustum, culling mask, shadow distance nếu có)
    |
    v
Camera.TryGetCullingParameters
    |
    v
ScriptableRenderContext.Cull
    |
    +--> object ngoài frustum / bị layer mask loại: không draw
    |
    v
FilteringSettings
    |   RenderQueueRange.opaque hoặc .transparent
    |   layerMask / renderingLayerMask nếu cấu hình
    v
DrawingSettings
    |   ShaderTagId list khớp Pass LightMode?
    |   sorting criteria, per-object data
    v
Shader pass + GPU render state
    |   Cull, ZTest, ZWrite, Blend
    v
Color/depth target của Camera
~~~

**Culling, queue filtering và shader-pass selection là các bước khác nhau.** Ví dụ một object được cull nhìn thấy, có queue `3000` và shader pass `GameForward` hợp lệ: lệnh draw opaque vẫn **không vẽ nó** vì filter chỉ nhận queue đục. Đến lệnh draw transparent, object được xét lại với sort thích hợp.

### 2.1. Những API nào chịu trách nhiệm?

| API/khái niệm | Hỏi điều gì? | Không tự làm việc gì? |
| --- | --- | --- |
| `Camera.TryGetCullingParameters` | Có cấu hình culling hợp lệ cho camera không? | Không tự draw. |
| `context.Cull(ref parameters)` | Renderer nào có thể được xem xét cho camera? | Không chọn thứ tự transparent cuối cùng. |
| `ShaderTagId("GameForward")` | Tên **pass `LightMode`** pipeline cần tìm. | Không quyết định alpha, queue hay depth. |
| `DrawingSettings` | Chọn pass ưu tiên, sort, các per-object data/override phù hợp. | Không định nghĩa `RenderQueueRange` cho lượt draw. |
| `FilteringSettings` | Chọn renderer theo queue và các lớp/filter khác. | Không đổi queue hoặc Blend của vật liệu. |
| `SortingSettings` | Sắp thứ tự draw trong nhóm renderer. | Không sửa lỗi interpenetrating transparent geometry. |
| `CommandBuffer` | Ghi clear, target/viewport, render commands theo API. | Không tự vẽ Scene nếu thiếu draw/renderer list. |
| `context.Submit()` | Gửi các lệnh đã ghi tới thiết bị render. | Không tự thay quy tắc chọn pass/queue. |

**Điểm mấu chốt:** một filter có thể cho object qua nhưng shader không có pass đúng LightMode thì vẫn không draw. Ngược lại, shader có pass đúng nhưng nằm ngoài queue range vẫn không được draw trong lượt đó.

## 3. ShaderTagId chọn `LightMode`, không chọn tên file shader

Trong ShaderLab, một `SubShader` chứa nhiều `Pass`. Một pass có thể khai báo:

~~~shaderlab
Pass
{
    Tags { "LightMode" = "GameForward" }
    // HLSLPROGRAM / render state / code...
}
~~~

Ở C#, `new ShaderTagId("GameForward")` yêu cầu SRP xem xét **pass có `LightMode` tương ứng** trong danh sách ưu tiên. Chuỗi phải khớp; `"GameForward"` không phải tên của shader asset `"Training/Glass"`, không phải tên của `Pass { Name "..." }` và cũng không phải `RenderType`. Tag `LightMode` là **Pass-level tag** cho ý định render của pipeline.

### 3.1. Những tag khác nhau dễ nhầm

| Cấu hình ShaderLab | Đặt ở đâu? | Ý nghĩa trong ví dụ |
| --- | --- | --- |
| `Tags { "LightMode"="GameForward" }` | Trong `Pass`. | Pass được chọn khi `DrawingSettings` chứa `ShaderTagId("GameForward")`. |
| `Tags { "Queue"="Geometry" }` | Trong `SubShader`. | Queue mặc định quanh **2000** của vật liệu, thuộc opaque. |
| `Tags { "Queue"="AlphaTest" }` | Trong `SubShader`. | Queue mặc định quanh **2450**, vẫn thuộc opaque filtering. |
| `Tags { "Queue"="Transparent" }` | Trong `SubShader`. | Queue mặc định quanh **3000**, thuộc transparent filtering. |
| `Tags { "RenderType"="Opaque" }` | Trong `SubShader`. | Metadata thường dùng bởi công cụ/replacement/nhóm shader; không tự đưa object vào filter. |
| `Tags { "RenderPipeline"="..." }` | Trong `SubShader` khi có nhu cầu. | Giới hạn sự phù hợp với render pipeline tương ứng; không thay thế `LightMode`. |
| `Material.renderQueue` | Trên Material instance/asset. | Có thể **override** queue mặc định của shader; cần kiểm Material thực. |

Không đặt `LightMode` ở `SubShader Tags` rồi kỳ vọng pass được tìm, cũng không đặt `Queue` ở `Pass Tags` để giải quyết filtering. Các tag có tên/đường dùng khác nhau theo shader và pipeline; **đừng đổi một tag rồi suy mọi bước đã đồng bộ**.

### 3.2. Một lượt `DrawRenderers` có thể có danh sách pass ưu tiên

~~~csharp
static readonly ShaderTagId GameForward =
    new ShaderTagId("GameForward");
static readonly ShaderTagId DefaultUnlit =
    new ShaderTagId("SRPDefaultUnlit");

// Pass ưu tiên GameForward, cho phép shader untagged
// có default SRP unlit khi thích hợp.
var settings = new DrawingSettings(
    GameForward,
    new SortingSettings(camera)
    {
        criteria = SortingCriteria.CommonOpaque
    });
settings.SetShaderPassName(1, DefaultUnlit);
~~~

**Tư duy đúng:** mảng `ShaderTagId` là danh sách các `LightMode` được chấp nhận/ưu tiên **để tìm một pass phù hợp cho lượt draw đó**, không có nghĩa object được vẽ một lần cho mỗi tag trong danh sách. Nếu muốn một object đi qua **depth-only pass và color pass**, cần tổ chức các lượt/render states riêng và chỉ định đúng tag của từng lượt; không thể chỉ thêm `DepthOnly` vào slot thứ hai và mong cả hai cùng chạy.

### 3.3. `SRPDefaultUnlit` và các pass của URP

Trong một Custom SRP đơn giản, một ShaderLab pass **không khai báo LightMode** có thể được xem như pass mặc định `SRPDefaultUnlit` khi Render Pipeline tìm pass theo cơ chế SRP. Đưa tag này vào danh sách là lựa chọn có chủ đích để hỗ trợ shader không có LightMode chuyên biệt; không có nghĩa mọi shader trong URP/HDRP tự hoạt động.

Ví dụ một shader thuộc URP có thể dùng `"UniversalForward"` hoặc `"UniversalForwardOnly"`. Nếu renderer tự viết chỉ yêu cầu `GameForward` và `SRPDefaultUnlit`, pass URP đó **không tự khớp**. Cả khi bạn thêm `ShaderTagId("UniversalForward")`, shader URP thường phụ thuộc lighting/shadow/depth/texture globals và cấu trúc render targets mà pipeline mẫu **chưa cấp**, vì vậy **không thể coi đây là hỗ trợ URP đầy đủ**.

**Quy tắc workshop:** dùng shader đơn giản có pass `LightMode="GameForward"`. Không copy URP Lit/HDRP Lit sang pipeline riêng rồi mong chỉ cần đổi `ShaderTagId` là có kết quả giống pipeline gốc.

## 4. Render queue phân nhóm **renderer**, không tự bật transparency

Các giá trị queue ShaderLab thường gặp:

| Queue | Giá trị gốc | Render thường dùng |
| --- | ---: | --- |
| `Background` | **1000** | Nền; skybox Unity thường có đường draw riêng. |
| `Geometry` | **2000** | Opaque bình thường, `ZWrite On`. |
| `AlphaTest` | **2450** | Cutout (lá, hàng rào), loại pixel bằng alpha test, thường `ZWrite On`. |
| `GeometryLast` | **2500** | Mốc cuối của dải opaque. |
| `Transparent` | **3000** | Blend, thường `ZWrite Off`. |
| `Overlay` | **4000** | Vật liệu hiệu ứng/overlay, cần kiểm sort và depth riêng. |

Trong đường SRP truyền thống:

- `RenderQueueRange.opaque` lọc queue **0–2500** (bao gồm 2500).
- `RenderQueueRange.transparent` lọc queue **2501–5000** (bao gồm 2501).
- Có thể tạo `RenderQueueRange` tùy biến nếu muốn nhiều lượt như opaque-before-cutout, decals hoặc overlay; nhưng đừng tạo khoảng **chồng nhau** khi object không cần vẽ hai lần.
- Các giá trị này là **render queue**, không phải `SortingLayer`, Unity Layer (camera culling mask) hoặc rendering layer mask.

**Ví dụ:** Material `GlassA` dùng shader có Queue Transparent nhưng bị artist đặt `material.renderQueue = 2000`. Dù shader bật `Blend SrcAlpha OneMinusSrcAlpha`, nó có thể được **draw trong lượt opaque**, không theo sort transparent, gây hình ảnh sai. Ngược lại, Material opaque bị override queue `3000` sẽ bị xếp chung với transparent, dù `ZWrite On` vẫn giữ nguyên nếu pass không thay state.

### 4.1. Queue không đổi `ZWrite`, `Blend` hoặc `ZTest`

Một shader với `Tags { "Queue"="Transparent" }` **chưa tự bật blend** và **chưa tắt depth writes**. GPU render state nằm ở pass:

| Vật liệu | Queue/filter | State phổ biến | Kết quả mong đợi |
| --- | --- | --- | --- |
| Đục | `Geometry` → opaque | `Blend Off`, `ZWrite On`, `ZTest LEqual`. | Ghi màu + depth, che vật phía sau đúng. |
| Cutout | `AlphaTest` → opaque | `clip(...)`, `Blend Off`, `ZWrite On`. | Pixel bị cắt không ghi màu/depth; pixel còn lại là đục. |
| Kính thường | `Transparent` → transparent | `Blend SrcAlpha OneMinusSrcAlpha`, `ZWrite Off`, `ZTest LEqual`. | Nhìn xuyên vật nền theo alpha, dùng depth opaque để che đúng. |
| Hiệu ứng cộng sáng | Transparent/Overlay theo thiết kế | `Blend One One`, `ZWrite Off`; có thể depth test. | Cộng sáng, **không** phải alpha-blend thông thường. |

Nếu material trong suốt có `ZWrite On`, một mặt kính render trước có thể **ghi depth chặn kính render sau**, dù đã blend màu. Tắt depth write giảm lỗi đó nhưng **không giải quyết mọi trường hợp hai mesh transparent giao nhau hoặc mỗi mesh có các mặt ở nhiều độ sâu**. Khi cần order-independent transparency, weighted blended OIT, depth peeling hoặc thiết kế geometry riêng, đó là kỹ thuật mở rộng ngoài renderer nhập môn.

### 4.2. Opaque và transparent có mục tiêu sort khác nhau

- **Opaque:** ưu tiên giảm overdraw/trạng thái và tận dụng depth buffer. `SortingCriteria.CommonOpaque` áp bộ tiêu chí thường dùng cho opaque; không bảo đảm một sort thuần theo khoảng cách chính xác từng tam giác.
- **Transparent:** thường **xa → gần** ở mức renderer để alpha-blending có ý nghĩa. `SortingCriteria.CommonTransparent` là tập tiêu chí thông dụng; không bảo đảm thứ tự đúng tới từng pixel khi các khối trong suốt xuyên nhau.
- **Skybox:** thường vẽ **sau opaque, trước transparent**, thông qua `context.DrawSkybox(camera)` trong pipeline mẫu; nó không được lọc như một MeshRenderer Geometry/Transparent thông thường.

Với màu thẳng (straight alpha), công thức minh họa cho thành phần RGB ở mỗi bước blend:

`C_out = α_source × C_source + (1 − α_source) × C_destination`.

Do phép blend **không giao hoán trong tổng quát**, đổi thứ tự hai lớp kính đỏ/xanh có thể đổi màu cuối cùng. Đó là lý do không nên dùng `CommonOpaque` cho kính chỉ vì muốn tối ưu draw call.

## 5. Cấu hình Project cho Custom SRP tối giản

Ta tạo một `RenderPipelineAsset` lưu trong Project và một `RenderPipeline` thực hiện lệnh vẽ. Pipeline này chỉ hỗ trợ **một camera độc lập mỗi lượt** với clear color/depth cơ bản, một color pass, skybox tùy chọn và **không tự triển khai lighting, shadows, post-processing, camera stacking hoặc XR**.

### 5.1. Các bước Editor

1. Mở Project Unity phù hợp với phiên bản API SRP trong bài; nếu Project đang dùng URP/HDRP, hãy thực hiện trong **bản sao dành cho workshop** vì thay pipeline có thể làm material URP/HDRP mất tương thích.
2. Tạo script `GameRenderPipelineAsset.cs` và `GameRenderPipeline.cs` trong runtime assembly; tham chiếu `UnityEngine.Rendering`.
3. Tạo asset bằng `Assets → Create → GAME_UNITY → Training Pipeline Asset` sau khi biên dịch thành công.
4. Gán asset vào **Project Settings → Graphics** ở vị trí Render Pipeline Asset theo UI của Unity version. Nếu Project dùng Quality Settings có render pipeline override cho từng quality level, kiểm **đúng quality hiện tại** để không vô tình chạy URP asset thay cho custom asset.
5. Tạo hai shader `Training/SRP/Opaque` và `Training/SRP/Transparent` bên dưới, tạo Materials và gán cho Cube/Quad/MeshRenderers.
6. Đặt Camera nhìn thấy: bức tường opaque, tấm kính phía sau và tấm kính phía trước; chọn một skybox hoặc màu nền. Đừng dùng default URP Lit/HDRP Lit để kết luận pipeline mẫu đã đúng.
7. Vào Play Mode hoặc build Player, quan sát bằng **Frame Debugger** xem opaque draw xuất hiện trước transparent draw.

**Đừng sửa Graphics Settings của dự án production chỉ để thử code demo**. Việc đổi render pipeline có thể thay shader compatibility, material upgrade path, renderer features, lighting setup và asset quality settings của cả dự án.

### 5.2. Asset tạo pipeline

Tạo `GameRenderPipelineAsset.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

[CreateAssetMenu(
    menuName = "GAME_UNITY/Training Pipeline Asset")]
public sealed class GameRenderPipelineAsset :
    RenderPipelineAsset
{
    protected override RenderPipeline CreatePipeline()
    {
        return new GameRenderPipeline();
    }
}
~~~

`RenderPipelineAsset` là đối tượng **cấu hình**, Unity dùng nó để tạo instance `RenderPipeline` khi pipeline được chọn. Không đặt logic gameplay hoặc gọi `new GameRenderPipeline()` mỗi frame từ một `MonoBehaviour.Update`. Renderer riêng có vòng đời do Unity quản lý; khi thay asset/quality, Unity có thể tái tạo pipeline.

## 6. RenderPipeline: chọn pass rồi vẽ hai dải queue

Đoạn sau minh họa đường SRP dựa trên `ScriptableRenderContext.DrawRenderers`; trên phiên bản mới áp dụng **RendererList** theo API được hỗ trợ với cùng ý tưởng: culling results, pass tag list, render queue range, sorting và context execution. Tránh copy một API cũ sang phiên bản mới mà bỏ qua compiler warning.

Tạo `GameRenderPipeline.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class GameRenderPipeline : RenderPipeline
{
    // LightMode của Pass, KHÔNG phải tên shader asset.
    private static readonly ShaderTagId ForwardPass =
        new ShaderTagId("GameForward");
    private static readonly ShaderTagId DefaultUnlitPass =
        new ShaderTagId("SRPDefaultUnlit");

    protected override void Render(
        ScriptableRenderContext context, Camera[] cameras)
    {
        foreach (Camera camera in cameras)
        {
            if (camera != null)
                RenderCamera(context, camera);
        }
    }

    private static void RenderCamera(
        ScriptableRenderContext context, Camera camera)
    {
        if (!camera.TryGetCullingParameters(
            out ScriptableCullingParameters cullingParameters))
            return;

        CullingResults culling =
            context.Cull(ref cullingParameters);

        // Thiết lập view/projection/camera target cho camera.
        context.SetupCameraProperties(camera);

        // Demo luôn clear màu và depth: không hỗ trợ
        // camera stacking, overlay hoặc clearFlags đầy đủ.
        CommandBuffer cmd =
            CommandBufferPool.Get("Game SRP Clear");
        try
        {
            cmd.ClearRenderTarget(
                true, true, camera.backgroundColor);
            context.ExecuteCommandBuffer(cmd);
        }
        finally
        {
            CommandBufferPool.Release(cmd);
        }

        // Cùng danh sách pass ưu tiên cho cả hai lượt.
        SortingSettings sorting = new SortingSettings(camera)
        {
            criteria = SortingCriteria.CommonOpaque
        };
        DrawingSettings draw = new DrawingSettings(
            ForwardPass, sorting)
        {
            perObjectData = PerObjectData.None
        };
        draw.SetShaderPassName(1, DefaultUnlitPass);

        // 1) Vẽ Geometry + AlphaTest, queue 0..2500.
        FilteringSettings opaqueFilter = new FilteringSettings(
            RenderQueueRange.opaque);
        context.DrawRenderers(
            culling, ref draw, ref opaqueFilter);

        // 2) Skybox sau opaque, trước transparent.
        if (camera.clearFlags == CameraClearFlags.Skybox)
            context.DrawSkybox(camera);

        // 3) Vẽ transparent, queue 2501..5000.
        sorting.criteria = SortingCriteria.CommonTransparent;
        draw.sortingSettings = sorting;
        FilteringSettings transparentFilter =
            new FilteringSettings(RenderQueueRange.transparent);
        context.DrawRenderers(
            culling, ref draw, ref transparentFilter);

        context.Submit();
    }
}
~~~

### 6.1. Đọc pipeline theo thứ tự thực thi

1. **`TryGetCullingParameters`:** nếu Camera không có culling parameters hợp lệ, bỏ qua Camera đó; không lấy geometry bằng `GameObject.FindObjectsOfType` để render.
2. **`context.Cull`:** tạo `CullingResults` dựa trên camera frustum, culling mask và các quy tắc culling của engine.
3. **`SetupCameraProperties`:** thiết lập camera target/matrices cần thiết trước khi phát draw commands.
4. **Clear:** ghi lệnh xóa depth + color. Ví dụ này không triển khai chính sách `CameraClearFlags.Depth`/`Nothing` và không stack camera.
5. **`DrawingSettings`:** yêu cầu `GameForward`, fallback `SRPDefaultUnlit`. `SetShaderPassName(1, ...)` thêm lựa chọn ở vị trí 1, **không** vẽ lại pass 2.
6. **Opaque:** `RenderQueueRange.opaque`, `CommonOpaque`. Tấm tường opaque và hàng rào alpha-cutout thuộc lượt này.
7. **Skybox:** chỉ gọi cho camera có `CameraClearFlags.Skybox` theo demo; skybox không phải một vật thể transparent cần sắp cùng kính.
8. **Transparent:** dùng **cùng pass list** nhưng đổi `sortingSettings` và `FilteringSettings`. Kính queue 3000 được xét ở đây, không ở lượt opaque.
9. **`Submit`:** đẩy các lệnh đã ghi tới pipeline GPU. Không quên submit và không submit trước khi vẽ transparent.

### 6.2. Vì sao phải thay cả sort lẫn filter?

Nếu chỉ thay `SortingCriteria.CommonTransparent` mà giữ `FilteringSettings(RenderQueueRange.opaque)`, lượt thứ hai lại xét các object opaque, còn kính 3000 vẫn không được vẽ. Nếu chỉ thay filter sang transparent mà giữ `CommonOpaque`, kính được vẽ nhưng thường **sai thứ tự alpha-blend**. Hai thay đổi là độc lập:

~~~text
Opaque pass:
  Pass list = GameForward -> SRPDefaultUnlit
  Queue     = 0 .. 2500
  Sorting   = CommonOpaque

Skybox:
  context.DrawSkybox(camera)

Transparent pass:
  Pass list = GameForward -> SRPDefaultUnlit
  Queue     = 2501 .. 5000
  Sorting   = CommonTransparent
~~~

**Không render mọi object hai lần:** hai khoảng queue trong ví dụ **không giao nhau**. Nếu tự tạo filter `RenderQueueRange(2000..3000)` rồi lại filter `2501..5000`, object có queue 2700 có thể bị draw ở **cả hai lượt** trừ khi pipeline có kỹ thuật multi-pass cố ý.

### 6.3. Giới hạn quan trọng của renderer mẫu

| Chưa có | Triệu chứng nếu đem vào production | Cần làm khi mở rộng |
| --- | --- | --- |
| Lighting/shadows | Mesh được tô tint nhưng không có chiếu sáng/đổ bóng thật. | Lighting data, shadow passes/maps và shaders tương ứng. |
| Depth-only prepass | Không có pass `DepthOnly` độc lập; opaque vẫn ghi depth khi color draw. | Vẽ lượt depth tách riêng, quản lý depth attachment rõ. |
| Camera stacking/clear flags khác | Camera thứ hai xóa framebuffer của camera trước. | Quản lý target/viewport, `CameraClearFlags` và stack policy. |
| MSAA/HDR/tonemapping | Không đạt chất lượng/đúng gamma như URP/HDRP. | Render textures, color space, load/store actions, post-process. |
| SRP Batcher integration review | Batcher có thể không đạt hiệu quả nếu layout shader/cbuffer không phù hợp. | Shader property layout và profiling trên Player mục tiêu. |
| RendererList/RenderGraph mới | Cảnh báo deprecated hoặc API không còn phù hợp trên Unity release mới. | Port code theo docs version cụ thể, giữ nguyên nguyên lý lọc pass/queue. |
| XR/multiview | Chỉ được thiết kế cho Camera thông thường. | XR-compatible rendering path và culling/render target integration. |
| Gizmos/Scene View overlays | Scene View không có grid/gizmos/debug như pipeline chuẩn. | Editor-only gizmo/Scene view drawing đường được Unity hỗ trợ. |

**Phân biệt lỗi do framework và lỗi do shader:** việc không có shadow hoặc tone mapping ở pipeline mẫu không chứng minh `ShaderTagId` sai; đây là những hệ thống **chưa được triển khai**. Ngược lại, mesh không vẽ dù shader tint đúng có thể do **tag/pass mismatch, queue/layer filtering, culling hoặc render target**.

## 7. Shader opaque: pass `GameForward` và depth write

Tạo shader asset `TrainingOpaque.shader`, rồi Material dùng shader `Training/SRP/Opaque`. Shader tô một màu đơn giản, không cần texture/ánh sáng:

~~~shaderlab
Shader "Training/SRP/Opaque"
{
    Properties
    {
        _Tint ("Tint", Color) = (0.8, 0.4, 0.2, 1)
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
            Tags { "LightMode" = "GameForward" }

            Cull Back
            ZTest LEqual
            ZWrite On
            Blend Off

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
            };

            float4 _Tint;

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    UnityObjectToClipPos(input.positionOS);
                return output;
            }

            float4 Frag(Varyings input) : SV_Target
            {
                return _Tint;
            }
            ENDHLSL
        }
    }

    Fallback Off
}
~~~

**Vì sao mesh hiện?** Shader có `Pass` với `LightMode="GameForward"`, material mặc định vào queue `Geometry=2000`, nên đi qua cả `DrawingSettings` lẫn `opaqueFilter`. GPU sử dụng `ZWrite On` để ghi depth, giúp che mesh phía sau. Dù pass tên tự chọn, không phải thêm logic tên shader vào pipeline.

**Phạm vi shader:** dùng `UnityCG.cginc`/`UnityObjectToClipPos` để demo phép biến đổi vị trí trong môi trường Unity có hỗ trợ include legacy tương ứng. Một pipeline hiện đại hoàn toàn HLSL/SRP có thể dùng CBUFFER `UnityPerMaterial` và các hàm/matrix do pipeline cấp để đạt SRP Batcher, shader variant đúng; bản demo chỉ minh họa pass/queue, **không phải shader hiệu năng chuẩn**.

## 8. Shader transparent: queue và blend phải nhất quán

Tạo shader `TrainingTransparent.shader`:

~~~shaderlab
Shader "Training/SRP/Transparent"
{
    Properties
    {
        _Tint ("Tint", Color) = (0.2, 0.7, 1, 0.35)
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
            Tags { "LightMode" = "GameForward" }

            Cull Back
            ZTest LEqual
            ZWrite Off
            Blend SrcAlpha OneMinusSrcAlpha

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag
            #include "UnityCG.cginc"

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
            };

            float4 _Tint;

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    UnityObjectToClipPos(input.positionOS);
                return output;
            }

            float4 Frag(Varyings input) : SV_Target
            {
                return _Tint;
            }
            ENDHLSL
        }
    }

    Fallback Off
}
~~~

Hai shader dùng cùng `LightMode="GameForward"`. Sự khác biệt trong pipeline đến từ **queue được filter** và trong GPU đến từ **`Blend`/`ZWrite`**:

| Thuộc tính | Opaque shader | Transparent shader |
| --- | --- | --- |
| Pass LightMode | `GameForward` | `GameForward` |
| Queue | `Geometry = 2000` | `Transparent = 3000` |
| Filter khi được draw | `RenderQueueRange.opaque` | `RenderQueueRange.transparent` |
| Sorting | `CommonOpaque` | `CommonTransparent` |
| `ZWrite` | `On` | `Off` |
| `Blend` | `Off` | `SrcAlpha OneMinusSrcAlpha` |
| Alpha output | Thường 1 | 0,35 trong demo (tùy tint material) |

### 8.1. Một số điều người học dễ bỏ sót

- **Kính chưa chắc nhìn xuyên nếu không bật Blend.** Alpha 0,35 trong fragment color **chưa đủ**; phải có `Blend` tương ứng.
- **Kính chưa chắc che đúng nếu chỉ tắt ZWrite.** `ZTest LEqual` còn cho phép depth opaque che kính ở phía sau tường.
- **Thay `renderQueue` trên Material** có thể khiến cùng shader transparent bị đẩy sang lượt opaque. Quan sát **giá trị hiệu lực của từng Material**, không chỉ đọc SubShader tag.
- **`Cull Back`** loại mặt sau. Nếu kính là một mặt phẳng 2 chiều nhìn từ cả hai phía, có thể cần `Cull Off`, nhưng điều này lại tăng overdraw và tạo thêm vấn đề sort trên geometry giao nhau.
- **`ZWrite Off` không phải không kiểm depth**: `ZTest` vẫn so với depth đã có. Tắt cả depth testing (ví dụ `ZTest Always`) là một hành vi khác, thường không phù hợp cho kính trong thế giới 3D.

### 8.2. Hàng rào alpha cutout thuộc dải opaque

Một shader lá cây/hàng rào dùng alpha **cắt pixel** có thể đặt:

~~~shaderlab
SubShader
{
    Tags
    {
        "Queue" = "AlphaTest"
        "RenderType" = "TransparentCutout"
    }
    Pass
    {
        Tags { "LightMode" = "GameForward" }
        ZWrite On
        Blend Off
        // Trong fragment shader, ví dụ:
        // clip(alpha - _Cutoff);
    }
}
~~~

Đây là **đoạn giải thích ShaderLab**, không phải shader hoàn chỉnh biên dịch độc lập vì chưa có `HLSLPROGRAM`/vertex/fragment. `clip(alpha - _Cutoff)` loại pixel có alpha dưới ngưỡng; pixel còn lại ghi depth như opaque. Vì Queue AlphaTest có giá trị cơ bản 2450, nó nằm trong `RenderQueueRange.opaque` — **không tự chuyển cutout vào transparent chỉ vì texture có alpha**.

## 9. Kiểm bằng Frame Debugger trước khi tối ưu shader

Chỉ nhìn màn hình đôi khi không đủ để biết object **không qua filter**, **không có pass hợp lệ** hay **đã vẽ nhưng bị depth/blend che**. Hãy kiểm danh sách draw events ngay từ công cụ của Unity trước khi sửa code một cách đoán mò.

### 9.1. Chuẩn bị Scene `GlassLab`

1. **Camera** nhìn tới ba lớp theo hướng camera forward: một Quad/tường opaque, một tấm kính trong suốt **xa** và một tấm kính trong suốt **gần**. Đặt tấm kính sao cho ít nhất hai lớp chồng hình khi nhìn từ Camera nhưng có độ sâu khác nhau.
2. **Wall:** shader `Training/SRP/Opaque`, queue Geometry, màu cam, `ZWrite On`.
3. **GlassFar:** shader `Training/SRP/Transparent`, queue Transparent, tint xanh dương alpha khoảng 0,35.
4. **GlassNear:** cùng shader transparent, tint đỏ alpha khoảng 0,35, cùng queue 3000 để đo sorting theo độ sâu.
5. **Fence:** vật liệu alpha-cutout đã viết fragment `clip(alpha - _Cutoff)` hợp lệ, queue AlphaTest, đặt cùng view.
6. **Mismatch:** một vật liệu có pass chỉ ghi `LightMode="OtherForward"`, không có `GameForward` hoặc `SRPDefaultUnlit`; dùng để chứng minh pass selection.
7. Gán đúng `GameRenderPipelineAsset`, bật Camera, quan sát trong **Game View** và build test khi cần.

**Thử nghiệm có kiểm soát:** không đồng thời thay cả pass tag, queue, Blend và ZWrite. Chỉ sửa một biến trong một lượt, ghi Frame Debugger/ảnh và so kết quả.

### 9.2. Những gì cần kiểm

Mở **Window → Analysis → Frame Debugger** (vị trí menu tùy bản Unity), enable/capture Frame khi Game View đang render. Tùy phiên bản và nền tảng, Frame Debugger hiển thị các event với tên nhóm khác nhau; nhìn vào **thứ tự và trạng thái từng draw** thay vì dựa vào một nhãn cố định.

| Điểm kiểm | Mong đợi | Nếu sai, kiểm ở đâu? |
| --- | --- | --- |
| Clear color/depth | Lệnh clear trước lượt opaque trong ví dụ. | Camera target, `SetupCameraProperties`, CommandBuffer. |
| Opaque Wall | Một draw với pass `GameForward` ở nhóm opaque. | Frustum/layer, `RenderQueueRange.opaque`, `LightMode`. |
| Fence cutout | Draw cùng nhóm opaque, `ZWrite On`. | Queue AlphaTest=2450, shader `clip` và texture alpha. |
| Skybox | Sau opaque, trước transparent khi camera Skybox. | `CameraClearFlags`, skybox material/settings. |
| GlassFar/Near | Được draw trong transparent, thường far → near khi cùng queue. | `CommonTransparent`, effective material queue, bounds/camera position. |
| Shader mismatch | Không vào color draw pass tương ứng. | `LightMode` pass name vs `ShaderTagId` list. |
| Depth/blending | Tường opaque che kính phía sau, kính nhìn xuyên đúng nơi không bị tường che. | GPU `ZTest`, `ZWrite`, `Blend` và render order. |
| Submit | Các lệnh render được gửi trong vòng camera. | `context.Submit()` và profiler/debugger events. |

Nếu Frame Debugger không hiện object:

~~~text
Không có draw event cho MeshRenderer?
          |
          +--> Camera nhìn thấy object không?
          |    (frustum, active GameObject, layer mask)
          |
          +--> Material effective renderQueue?
          |       0..2500  -> opaque filter
          |       2501..5000 -> transparent filter
          |
          +--> Shader pass LightMode có tên được chấp nhận?
          |       GameForward hoặc SRPDefaultUnlit
          |
          +--> Shader compile có lỗi / SubShader bị bỏ qua?
          |
          +--> Đúng Camera / render target / graphics settings?

Có draw event nhưng ảnh sai?
          |
          +--> Kiểm ZTest / ZWrite / Blend / Cull
          +--> Kiểm sort, renderer bounds, queue override
          +--> Kiểm depth target và thứ tự clear/skybox
~~~

### 9.3. Hai trạng thái “không hiện” không giống nhau

**Không có pass khớp:** `DrawRenderers` không chọn được color pass yêu cầu; object có thể không tạo draw event trong lượt. Đây **không nhất thiết tạo màu hồng**. 

**Shader không biên dịch/thiếu variant:** Unity có thể dùng error shader/magenta hoặc báo lỗi tùy ngữ cảnh. Ở trường hợp này pass/subshader compatibility có thể khác; xem Console và shader compilation logs. Không suy từ mỗi “mesh biến mất” rằng lỗi duy nhất là thiếu `LightMode`.

### 9.4. RenderDoc và Profiler: khi Frame Debugger chưa đủ

Với pipeline chạy trên API/device được hỗ trợ, công cụ như **RenderDoc** có thể giúp kiểm draw call thực, depth/color attachment, rasterizer/blend state và các pixel bị discard. **Unity Profiler** (Rendering/CPU/GPU nếu khả dụng) cho biết số batches, SetPass calls và thời gian render; dùng **Development Build trên Player đích** để tránh kết luận từ Editor.

Kiểm riêng:

- Tăng số object transparent có làm **overdraw/GPU time** tăng không?
- Opaque có sử dụng depth test để bỏ fragment bị che đúng không?
- Có pass nào bị draw hai lần vì filter ranges chồng nhau không?
- Có draw calls bị tăng do tạo quá nhiều shader variants/material instances không?
- Việc bật `Cull Off` cho kính hai mặt có làm số pixel blend tăng đáng kể không?

Không khẳng định sort hay GPU time đã tốt chỉ vì số draw calls thấp; một mesh transparent phủ toàn màn hình có thể ít draw calls nhưng rất tốn fill rate.

## 10. Những ranh giới nâng cao cần biết

### 10.1. Queue ưu tiên trước hay khoảng cách ưu tiên trước?

`CommonTransparent` là **tập tiêu chí sorting**, không phải mệnh lệnh “bất kể render queue nào, luôn sort toàn bộ mesh theo khoảng cách”. Khi các vật có **queue khác nhau**, queue có thể tạo những **nhóm thứ tự ưu tiên**; tùy tiêu chí, vật **gần** có queue thấp có thể vẽ trước vật **xa** queue cao.

Ví dụ:

| Renderer | Camera distance (minh họa) | Render queue | Mong muốn đơn giản |
| --- | ---: | ---: | --- |
| GlassNear | 4 m | 3000 | Vẽ sau GlassFar khi cùng queue. |
| GlassFar | 10 m | 3000 | Vẽ trước GlassNear. |
| PriorityFx | 15 m | 3100 | Có thể được vẽ sau hai kính do queue cao, dù xa hơn. |

**Rút ra:** với hai kính cần blend tự nhiên theo độ sâu, giữ cùng queue khi không có lý do đổi. Chỉ dùng offset render queue để kiểm thứ tự có chủ đích, và chấp nhận rằng đổi queue có thể làm kết quả compositing khác khoảng cách hình học.

### 10.2. Một renderer có nhiều tam giác trong suốt

Transparent object sorting thường ở mức **renderer/bounds**: hai nửa mesh trong suốt giao nhau hoặc một mesh kính bao quanh camera có thể đòi thứ tự khác nhau theo từng pixel. `CommonTransparent` **không sắp lại thứ tự tam giác trong mỗi mesh**. Biện pháp tùy trường hợp:

- Chia mesh thành những renderer có depth ordering hợp lý.
- Dùng alpha cutout thay blend nếu visual chấp nhận được.
- Hạn chế lớp kính overlap hoặc dùng thiết kế geometry không giao nhau.
- Nghiên cứu weighted blended OIT/depth peeling hoặc giải pháp transparency riêng khi cần chất lượng cao.
- Đo tác động fill rate/memory trước khi chọn kỹ thuật nâng cao.

### 10.3. Sorting Layer, rendering layer và queue không cùng mục đích

- `GameObject.layer` và `Camera.cullingMask` quyết định **camera xét renderer nào**.
- `FilteringSettings.layerMask`/`renderingLayerMask` thêm điều kiện lọc cho lượt draw khi cấu hình.
- `Sorting Layer` và `Order in Layer` ảnh hưởng sorting trong những chế độ/renderer tương ứng, đặc biệt 2D; không phải thay thế `RenderQueueRange`.
- `Renderer.sortingFudge`, camera transparency sort mode/axis (khi pipeline hỗ trợ/cấu hình phù hợp) có thể giúp điều chỉnh thứ tự từng đối tượng nhưng không giải quyết transparency xuyên nhau.

Trong scene 2D, một SpriteRenderer có thể dùng logic sorting khác MeshRenderer 3D, và pipeline cần thực hiện đường render tương ứng. Mẫu `DrawRenderers` ở đây **không tự tái tạo mọi 2D Renderer feature/URP 2D lighting**, vì vậy cần test đúng loại renderer đang dùng.

### 10.4. Tổ chức pass bổ sung không được trộn ý nghĩa

Một shader có thể có nhiều pass:

~~~shaderlab
SubShader
{
    Tags { "Queue" = "Geometry" }

    Pass
    {
        Tags { "LightMode" = "DepthOnly" }
        ZWrite On
        ColorMask 0
        // Vertex/fragment depth-only implementation ...
    }
    Pass
    {
        Tags { "LightMode" = "GameForward" }
        ZTest LEqual
        ZWrite On
        // Vertex/fragment color implementation ...
    }
}
~~~

Đây là **khung ý tưởng**, chưa có chương trình HLSL đầy đủ. Nếu cần depth prepass:

1. Gọi draw cho **`ShaderTagId("DepthOnly")`** với appropriate queue/filter và target/depth state.
2. Sau đó gọi color pass dùng **`ShaderTagId("GameForward")`** và depth state đúng (có thể `ZTest Equal` hoặc `LEqual` theo thiết kế).
3. Không thêm `DepthOnly` vào `SetShaderPassName(1, ...)` của color draw rồi mong nó được tự động chạy như lượt thứ hai.

Lưu ý nếu depth prepass đã ghi depth mà color pass dùng `ZTest Equal`, phải xét shader alpha clip, vertex deformation và depth precision; mismatch có thể khiến surface bị thủng/nhấp nháy. Không vội thêm depth prepass chỉ để “tối ưu opaque” khi chưa đo overdraw/performance.

### 10.5. Khi port sang RendererList/RenderGraph

Ở Unity/SRP API mới hơn, có thể xây **RendererListDesc/RendererListParams** từ `CullingResults`, `ShaderTagId`/tag list, render queue range, camera và sorting; rồi ghi/draw RendererList theo cách API của phiên bản đó yêu cầu. Khi dùng **RenderGraph**, resource dependencies, attachments, culling/queue và pass scheduling có hợp đồng riêng.

**Không copy lời gọi mang tên RenderGraph như thể đó là hàm dùng chung mọi Unity LTS.** Bản nào yêu cầu `RendererList`/`RenderGraph` thì đối chiếu API đúng release và thực hiện một bài port riêng, nhưng kiểm lại đúng các bất biến:

- Opaque range không chồng transparent range.
- Pass tag list tìm đúng `LightMode`.
- Transparent sorting khác opaque sorting.
- Depth và blend states không bị lẫn do đổi render target.
- Skybox/clear được đặt vào đúng giai đoạn.
- Frame Debugger/RenderDoc cho thấy số renderers/draw states đúng.

Nếu đang viết **Renderer Feature của URP** thay vì một SRP độc lập, sử dụng cơ chế pass/event/RendererList tương thích phiên bản URP. Không tự gán `GraphicsSettings.renderPipelineAsset` trong từng gameplay MonoBehaviour để “thử queue” vì thay đổi đó có thể làm toàn bộ dự án chuyển renderer giữa runtime.

## 11. Quy tắc thuần C# và NUnit: kiểm ranh giới queue

Phần classification nên có test độc lập với GPU. Ta tạo một policy **giá trị effective render queue đã được xác định**, không nhận chuỗi `"Transparent"` hay nhãn của shader rồi tự suy đoán alpha. Mục tiêu: ngăn một refactor vô tình đổi điều kiện `queue <= 2500` thành `queue < 2500` và làm mất renderer queue 2500.

Tạo `TrainingQueuePolicy.cs` trong runtime assembly:

~~~csharp
using System;
using UnityEngine.Rendering;

public enum TrainingQueueGroup
{
    Unsupported,
    Opaque,
    Transparent
}

public static class TrainingQueuePolicy
{
    public const int OpaqueLast = 2500;
    public const int TransparentFirst = 2501;
    public const int MaxQueue = 5000;

    public static TrainingQueueGroup Classify(
        int effectiveRenderQueue)
    {
        if (effectiveRenderQueue < 0 ||
            effectiveRenderQueue > MaxQueue)
            return TrainingQueueGroup.Unsupported;

        return effectiveRenderQueue <= OpaqueLast
            ? TrainingQueueGroup.Opaque
            : TrainingQueueGroup.Transparent;
    }

    public static SortingCriteria SortingFor(
        TrainingQueueGroup group)
    {
        switch (group)
        {
            case TrainingQueueGroup.Opaque:
                return SortingCriteria.CommonOpaque;
            case TrainingQueueGroup.Transparent:
                return SortingCriteria.CommonTransparent;
            default:
                throw new ArgumentOutOfRangeException(
                    nameof(group));
        }
    }
}
~~~

**Điều kiện đầu vào:** `effectiveRenderQueue` phải là queue cuối cùng mà renderer/material dùng. Nếu dữ liệu cấu hình ghi `-1` để biểu thị “dùng shader default” theo một đường API/tooling cụ thể, phải **resolve giá trị mặc định của shader trước** khi phân loại; code demo trả Unsupported cho `-1` chứ không tự biết Queue tag trong ShaderLab. Test unit này không thay `FilteringSettings` thật.

Tạo `TrainingQueuePolicyTests.cs` trong **EditMode Test Assembly** tham chiếu assembly chứa policy:

~~~csharp
using NUnit.Framework;
using UnityEngine.Rendering;

public sealed class TrainingQueuePolicyTests
{
    [TestCase(0, TrainingQueueGroup.Opaque)]
    [TestCase(1000, TrainingQueueGroup.Opaque)]
    [TestCase(2000, TrainingQueueGroup.Opaque)]
    [TestCase(2450, TrainingQueueGroup.Opaque)]
    [TestCase(2500, TrainingQueueGroup.Opaque)]
    [TestCase(2501, TrainingQueueGroup.Transparent)]
    [TestCase(3000, TrainingQueueGroup.Transparent)]
    [TestCase(4000, TrainingQueueGroup.Transparent)]
    [TestCase(5000, TrainingQueueGroup.Transparent)]
    [TestCase(-1, TrainingQueueGroup.Unsupported)]
    [TestCase(5001, TrainingQueueGroup.Unsupported)]
    public void QueueBoundary_IsClassifiedAsExpected(
        int queue, TrainingQueueGroup expected)
    {
        Assert.AreEqual(
            expected, TrainingQueuePolicy.Classify(queue));
    }

    [Test]
    public void EachQueueGroup_UsesMatchingSortingCriteria()
    {
        Assert.AreEqual(
            SortingCriteria.CommonOpaque,
            TrainingQueuePolicy.SortingFor(
                TrainingQueueGroup.Opaque));

        Assert.AreEqual(
            SortingCriteria.CommonTransparent,
            TrainingQueuePolicy.SortingFor(
                TrainingQueueGroup.Transparent));
    }

    [Test]
    public void UnsupportedGroup_CannotRequestSorting()
    {
        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => TrainingQueuePolicy.SortingFor(
                TrainingQueueGroup.Unsupported));
    }
}
~~~

**Những điều NUnit không kiểm được:**

- Shader `LightMode` thật sự có pass hay compiler đã strip shader variant.
- `Material.renderQueue` được Editor/ShaderLab resolve cuối cùng đúng như input unit test.
- `DrawRenderers` đã gọi đúng filter, camera culling mask và clear/render targets.
- Bán trong suốt có hiện đúng khi các geometry giao nhau; GPU `Blend`, `ZWrite` và trình điều khiển.
- Frame Debugger/Profiler và Player Android/iOS/desktop có kết quả trùng Editor hay không.

Sau khi unit tests PASS, vẫn phải kiểm Frame Debugger trong Unity và build trên target đồ họa thực tế. Đừng biến code `TrainingQueuePolicy` thành một “renderer” mới; renderer vẫn phải dùng `FilteringSettings(RenderQueueRange.opaque/transparent)` theo phiên bản API đã chọn.

## 12. Bài thực hành: chín renderer, hai lượt draw

### 12.1. Dữ kiện của Scene

Team `ForestRunner` triển khai Camera trong Scene `GlassLab`. Camera nhìn thấy các mesh, trừ khi có ghi chú layer excluded. Hệ dùng đúng `GameRenderPipeline` ở mục 6, pass list `GameForward` → `SRPDefaultUnlit`, skybox, và hai filter opaque/transparent. Những giá trị dưới đây là **giả định cho bài tập**, không phải log một Player đã chạy.

| ID | Vật thể | LightMode của pass có thể render | Effective queue | Trạng thái GPU và ghi chú |
| --- | --- | --- | ---: | --- |
| **A** | WallOpaque | `GameForward` | **2000** | Blend Off; ZWrite On. |
| **B** | HedgeCutout | `SRPDefaultUnlit` | **2450** | Alpha clip; ZWrite On. |
| **C** | GlassFar | `GameForward` | **3000** | Alpha 0,35; Blend On; ZWrite Off; cách camera 10 m. |
| **D** | GlassNear | `GameForward` | **3000** | Alpha 0,35; Blend On; ZWrite Off; cách camera 4 m. |
| **E** | WrongQueueGlass | `GameForward` | **2000** | Blend On; ZWrite Off vì Material bị override queue. |
| **F** | LitFromURP | `UniversalForward` | **2000** | Không có hai pass trong pass list của mẫu. |
| **G** | GlowFx | `GameForward` | **4000** | Additive Blend One One; ZWrite Off. |
| **H** | HiddenByLayer | `GameForward` | **2000** | `Camera.cullingMask` loại layer của mesh. |
| **I** | OpaqueHighQueue | `GameForward` | **3000** | Blend Off; ZWrite On dù queue transparent. |

Để đơn giản hóa, giả định mỗi renderer chỉ có **một submesh/material**, camera frustum thấy A–G và I, shader compile hợp lệ, và không có thêm shadow/depth prepass. `H` nằm trong frustum hình học nhưng bị Camera culling mask loại. Các mesh không bị occlusion culling loại trước khi filter.

### 12.2. Câu hỏi

1. Object nào được **draw bởi `opaqueFilter`**, object nào được **draw bởi `transparentFilter`**, object nào không được draw?
2. Vì sao B dùng `SRPDefaultUnlit` vẫn xuất hiện, dù không có `GameForward`?
3. Vì sao F không được draw? Có thể sửa bằng cách đổi `Queue` sang Transparent không?
4. E hiện trong lượt nào và tại sao kính có thể sai hình, dù shader của nó có Blend hợp lệ?
5. I hiện trong lượt nào, và queue 3000 có tự chuyển `Blend Off` thành alpha-blending không?
6. Với C/D cùng queue, nếu hai tấm kính không giao nhau và sắp theo khoảng cách, cái nào thường được draw trước?
7. Có thể thêm `ShaderTagId("UniversalForward")` vào slot 2 để bảo đảm F hiển thị như URP Lit hoàn chỉnh không? Giải thích.
8. Nếu artist đổi queue của `GlassFar` từ 3000 thành **3100**, có được bảo đảm nó vẫn draw trước GlassNear (3000) vì xa hơn không?
9. Nếu một Material có effective queue **2500** và alpha clip, nằm ở opaque hay transparent? Nếu đổi thành **2501** thì sao?
10. Nếu muốn vẽ `DepthOnly` trước `GameForward`, phải thêm một lệnh draw nào, và tại sao không thể chỉ thêm tag vào fallback list?
11. Nêu cách phân biệt **pass mismatch** với **shader compile fail** trong Frame Debugger/Console.
12. Chạy `TrainingQueuePolicyTests` và kiểm A–I bằng Frame Debugger. Ghi các giá trị đo thật khi làm trên Project.

### 12.3. Đáp án phân loại

| Nhóm | IDs | Lý do |
| --- | --- | --- |
| **Opaque draw** | **A, B, E** | Queue 2000/2450 thuộc 0..2500, và có pass trong list. E vẫn vào opaque **dù Blend On**, vì queue bị override. |
| **Transparent draw** | **C, D, G, I** | Queue 3000/4000 thuộc 2501..5000, và có pass hợp lệ. I vẫn vẽ với **Blend Off/ZWrite On**. |
| **Không draw** | **F, H** | F không có `LightMode` trong pass list; H bị Camera culling loại trước. |

Vì `SRPDefaultUnlit` là fallback pass trong `DrawingSettings`, B có thể được render nếu pass đó thực sự khả dụng. `UniversalForward` của F không được tìm trong danh sách mặc định; đổi queue của F **không sửa pass mismatch**. Thêm `UniversalForward` vào pass list có thể giúp chọn **một pass được gọi** nhưng **không tự bổ sung mọi constant buffers, lighting, shadows và render resources** mà URP Lit mong đợi.

**E và I là hai lỗi “lệch ý nghĩa”:**

- E được xếp vào opaque, dùng sort opaque dù vẫn blend. Đổi `Material.renderQueue` về 3000 hoặc sửa cách tạo Material; không cố chữa bằng cách sửa enum SortingCriteria cho mọi opaque.
- I nằm trong transparent group nhưng vẫn Blend Off và ZWrite On. Muốn kính thật, phải cấu hình shader pass phù hợp, không chỉ tăng queue.

Với C và D **cùng queue 3000**, thứ tự thường là **C (xa, 10 m) trước D (gần, 4 m)** theo renderer-level transparent sorting trong các điều kiện giả định. Khi C tăng thành queue 3100, sort có thể ưu tiên nhóm queue khiến **không còn bảo đảm** xa trước gần giữa hai queue; đừng dùng queue override bừa.

**Ranh giới 2500/2501:** queue 2500 thuộc opaque; queue 2501 thuộc transparent. Việc đổi queue **không tự đổi** alpha clip, Blend hay ZWrite. Nếu muốn depth prepass, thêm **lượt draw `ShaderTagId("DepthOnly")` riêng trước color**, không xem fallback list là danh sách multi-pass.

### 12.4. Câu hỏi tình huống mở rộng

Một nghệ sĩ muốn tạo cửa kính gồm 12 mặt phẳng chồng lên nhau. Ở Camera gần, `CommonTransparent` cho màu nhìn ổn nhưng trên camera khác vài mặt bị vẽ sai. Kỹ sư có nên **bật ZWrite On cho toàn bộ kính** để “khóa chiều sâu”?

**Đáp án:** không nên mặc định. Bật ZWrite có thể làm lớp kính vẽ trước chặn các lớp khác, tạo lỗi mới. Hãy kiểm material queue, bounds/renderer sorting, cấu trúc mesh và thiết kế visual trước; khi độ phức tạp đòi hỏi, cân nhắc giải pháp transparency khác (như OIT) và đo chi phí GPU. Một queue offset chỉ là công cụ sắp thứ tự có chủ đích, không phải giải pháp tổng quát cho hình học giao nhau.

## 13. Lỗi thường gặp và cách chẩn đoán theo lớp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm/sửa |
| --- | --- | --- |
| Mesh nhìn thấy trong Scene nhưng Game View trống | Chưa gán đúng RenderPipelineAsset hoặc quality override đang chọn pipeline khác. | Kiểm Graphics/Quality, Inspector material và Console. |
| Không có draw event cho vật liệu tự viết | `LightMode` không khớp `ShaderTagId` trong `DrawingSettings`. | Xem pass tag, `SetShaderPassName`, không đổi queue để chữa lỗi tag. |
| URP Lit không hiện trong Custom SRP | Renderer không chọn pass URP hoặc không cấp URP lighting/shader globals. | Dùng shader của pipeline riêng, không xem hỗ trợ pass là hỗ trợ URP. |
| Mesh magenta sau khi đổi pipeline | Shader lỗi compile hoặc không tương thích với pipeline/subshader/variant. | Console shader errors, Inspector, kiểm includes và pipeline tag. |
| Mesh có pass đúng nhưng không xuất hiện | Camera culling mask, frustum, object inactive, queue ngoài filter. | Frame Debugger theo culling → filter → pass → shader. |
| Hai kính vẽ như vật đục | `Blend Off`, alpha 1 hoặc shader fragment bỏ qua alpha. | Kiểm pass `Blend` và output alpha/material. |
| Kính nhìn xuyên nhưng vẫn che kính phía sau | `ZWrite On` trong transparent pass. | Dùng `ZWrite Off` cho kiểu kính thường, kiểm depth. |
| Kính trước tường nhưng biến mất | `ZTest`/depth bị ghi sai, camera order hoặc vật thật ra sau tường. | Frame Debugger xem depth test, coordinate, clear/depth target. |
| Transparent trông sai thứ tự | Dùng `CommonOpaque` cho filter transparent, queue offsets hoặc renderer bounds. | Dùng `CommonTransparent`, kiểm effective queue và geometry. |
| Kính xuyên nhau vẫn sai sau khi đổi sort | Sorting ở mức renderer, không giải được mọi trường hợp per-pixel. | Chia geometry, cutout hoặc OIT tùy mục tiêu. |
| Hàng rào alpha cutout che một hình chữ nhật | Chỉ chọn Queue AlphaTest nhưng fragment không `clip`/discard. | Viết alpha test thật; queue không tự loại pixel. |
| Hàng rào bị blend như kính, không occlude đúng | Vô tình dùng `Blend On/ZWrite Off` trong AlphaTest queue. | Cutout opaque thường `Blend Off/ZWrite On`. |
| Lượt opaque vẽ cả kính | Material override queue về 2000 hoặc filter range quá rộng. | Kiểm `material.renderQueue` và `RenderQueueRange.opaque`. |
| Lượt transparent vẽ tường | Tường bị override queue lên 3000. | Trả về effective queue phù hợp, không chỉ nhìn shader tag. |
| Object bị draw hai lần | Hai `FilteringSettings` có khoảng queue giao nhau hoặc gọi color draw lặp. | Log/Frame Debugger, làm hai range không giao nhau. |
| Skybox che kính hoặc không xuất hiện | DrawSkybox đặt sai thứ tự hoặc CameraClearFlags/camera skybox setup không phù hợp. | Opaque → skybox → transparent, kiểm Camera settings. |
| Nhiều Camera bị xóa hình | Renderer mẫu luôn clear color+depth, không có camera stacking. | Viết camera target/clear policy riêng trước khi dùng overlay. |
| Editor chạy nhưng Player không hiện shader | Shader bị strip/thiếu variant, graphics API hoặc pipeline asset không vào build. | Test Player và build logs/shader inclusion theo version. |
| FPS giảm mạnh khi thêm nhiều kính | Transparent overdraw/fill rate hoặc Cull Off. | GPU profiler, xem pixel overlap, giảm layers/resolution. |
| CPU/SetPass Calls tăng | Nhiều material variants, shader properties/layout không batch hiệu quả. | Profiler Rendering, shader batching, material instancing. |
| Unity version mới báo API obsolete | `context.DrawRenderers`/SRP flow đã thay đổi theo release. | Port sang RendererList/RenderGraph theo docs chính thức của version. |

### 13.1. Một quy trình chẩn đoán không làm rối scene

Khi kính render sai, hãy **lưu trạng thái trước khi thay đổi** rồi kiểm theo thứ tự:

1. **Có draw event không?** Nếu không, xem Camera culling, layer, queue, pass tag, shader compiler.
2. **Ở nhóm nào?** Kiểm effective render queue 2000/2450/3000 bằng Inspector/Frame Debugger; filter đã chọn đúng nhóm?
3. **Dùng pass nào?** `GameForward` hay `SRPDefaultUnlit`? Có đang dùng shader URP không tương thích?
4. **Render state nào?** Transparent có `Blend SrcAlpha OneMinusSrcAlpha`, `ZWrite Off`, `ZTest LEqual` không?
5. **Thứ tự ra sao?** Opaque/skybox/transparent và far/near khi cùng queue; có queue overrides khác nhau?
6. **Geometry có giao nhau?** Nếu có, sort renderer không thể bảo đảm đúng mọi pixel; xem hướng thay đổi geometry/kỹ thuật.
7. **Đã kiểm GPU thật chưa?** Không chỉ xem Editor; thử build thiết bị đích.

Chỉ sửa **một yếu tố** giữa hai lần capture và ghi kết quả. Nếu sửa LightMode, queue, ZWrite và Blend đồng thời, bạn khó biết thay đổi nào thực sự giải quyết lỗi.

## 14. Ma trận kiểm thử Custom SRP trên Player

Các phép thử sau tách **tính đúng hình ảnh** và **chi phí render**. Không đặt một ngưỡng FPS áp dụng cho mọi máy khi target, render resolution và chất lượng khác nhau.

| Ca | Thiết lập | Tiêu chí PASS |
| --- | --- | --- |
| **R1 — Opaque** | Wall queue 2000, pass `GameForward`. | Có color draw opaque; opaque ghi depth che vật sau đúng. |
| **R2 — AlphaTest** | Fence queue 2450, fragment `clip`. | Vẽ trong opaque; pixel bị cắt không che nền. |
| **R3 — Boundary** | Material thử queue 2500 rồi 2501. | 2500 thuộc opaque, 2501 thuộc transparent; state GPU không tự đổi. |
| **R4 — Two glasses** | Hai kính queue 3000, nằm xa/gần, không giao nhau. | Transparent thường far trước near; alpha-blend nhìn đúng. |
| **R5 — Queue override** | Glass shader Transparent nhưng material queue 2000. | Draw bị đưa vào opaque; sau khi trả 3000, vào transparent. |
| **R6 — Pass mismatch** | Shader chỉ có `OtherForward`. | Không có draw theo pass list; sửa đúng `GameForward` thì có. |
| **R7 — DefaultUnlit** | Shader pass không khai báo LightMode hoặc dùng `SRPDefaultUnlit` phù hợp. | Được chọn theo pass fallback của bản Unity hỗ trợ. |
| **R8 — Layer exclusion** | Một renderer ở layer bị camera loại. | Không xuất hiện dù pass/queue đúng. |
| **R9 — Transparency crossing** | Hai mesh kính xuyên nhau. | Ghi rõ giới hạn sorting, không đánh dấu PASS tuyệt đối nếu vẫn có artifact. |
| **R10 — Multiple cameras** | Hai camera có viewport/clear khác nhau. | **Expected limitation** với demo; chỉ PASS sau khi thiết kế camera stacking bổ sung. |
| **R11 — Different graphics APIs** | Development Player trên Direct3D/Vulkan/Metal/OpenGL theo target hỗ trợ. | Shader compile và render states hợp lệ trên từng API được sản phẩm công bố. |
| **R12 — Profiling** | Thay 2 kính bằng 10, 30 kính cùng fill area. | Đo GPU frame time/overdraw, báo chi phí; không chỉ xem draw calls. |

### 14.1. Mẫu báo cáo kết quả

~~~text
Game                 : ForestRunner / GlassLab
Unity version        : <actual Unity version>
Graphics API         : <actual Player graphics API>
Target               : <Windows/Android/iOS/...>
Render Pipeline Asset: GameRenderPipelineAsset
Pass list            : GameForward, SRPDefaultUnlit
Opaque filter        : 0..2500, CommonOpaque
Transparent filter   : 2501..5000, CommonTransparent
Camera clear         : color + depth; Skybox if selected
Objects              : A-I (exercise)
Missing object       : <ID + reason + screenshot event>
Depth/Blend check    : PASS / FAIL / NOT TESTED
Frame Debugger       : <capture/time>
GPU frame time       : <measured p50/p95 with test conditions>
Result               : PASS / FAIL / LIMITATION
~~~

Đây là **mẫu điền sau khi chạy**, không phải log đã được đo. Trong một pipeline thật, frame timing nên đo trên thiết bị đích với resolution, VSync/frame cap, quality và thermal state được ghi lại; GPU timing có thể không sẵn trên mọi platform. Bỏ trống hoặc đánh dấu **NOT TESTED** thay vì bịa số.

### 14.2. Tiêu chí hiệu năng đáng quan tâm

- Opaque thường có lợi từ depth test/early rejection và một chiến lược sort phù hợp; đo **GPU time** thay vì dựa vào camera distance đơn lẻ.
- Transparent với `ZWrite Off` có thể shader nhiều pixel cho các lớp kính chồng nhau. **10 lớp kính phủ màn hình** không tương đương 10 draw calls rẻ.
- Dùng cutout cho lá/hàng rào khi phù hợp có thể thay đổi cost alpha test và geometry; đừng suy “cutout luôn nhanh hơn mọi blend” mà không đo GPU.
- `SRP Batcher`/GPU instancing yêu cầu shader/material layout và render state phù hợp; custom shader ví dụ chưa tối ưu theo batching thực.
- Shadow/depth prepass, MSAA, HDR, post-process nếu bổ sung sẽ đổi số render passes và bandwidth; cần ma trận perf mới.

## 15. Checklist nghiệm thu bài học

- **Hiểu đúng pass tag:** `ShaderTagId` khớp `Pass Tags { "LightMode"="..." }`, không phải tên shader file, `Pass Name` hoặc `RenderType`.
- **Danh sách pass có chủ đích:** `SetShaderPassName` biểu diễn ưu tiên/lựa chọn pass, không tự vẽ multi-pass cho mỗi tag.
- **Queue đúng dải:** `0..2500` là opaque, `2501..5000` là transparent; Material override được kiểm.
- **Không nhầm queue với GPU state:** shader transparent cần Blend/ZWrite hợp lệ; cutout cần alpha clip và thường ghi depth.
- **Sort đúng lượt:** `CommonOpaque` cho opaque, `CommonTransparent` cho transparent; chấp nhận giới hạn sorting ở mức renderer.
- **Trình tự render hợp lý:** Camera culling → clear → opaque → skybox → transparent → submit.
- **Không lọc hai lần vô ý:** hai range không chồng nhau, một color pass phù hợp cho mỗi renderer trong bài.
- **Kiểm shader compatibility:** GameForward/SRPDefaultUnlit hợp lệ, URP/HDRP shader không tự được hỗ trợ bởi pipeline riêng.
- **Giới hạn demo rõ:** không có shadows/lighting, camera stacking, SRP Batcher tối ưu, XR hay RendererList/RenderGraph mới.
- **Frame Debugger có bằng chứng:** thấy đúng nhóm draw, pass, ZWrite/Blend và thứ tự; nếu object mất, kiểm culling/filter/tag.
- **NUnit qua ranh giới:** kiểm 2450, 2500, 2501, 3000, 5000 và sorting mapping với code policy.
- **Thử Player đúng target:** shader compile và hình ảnh trên graphics API, thiết bị và quality đã công bố.
- **Có đo hiệu năng:** overdraw, GPU frame time, memory/draw state khi tăng số transparent renderers.
- **Không đánh dấu QA đã chạy khi chỉ mới viết:** bài cung cấp code và kịch bản kiểm thử, không thay thế kết quả thực trên Unity Editor/Player.

## Ghi nhớ

**`ShaderTagId` trả lời “vẽ shader pass nào”, còn `RenderQueueRange` trả lời “vẽ nhóm renderer nào”.** Trong Custom SRP, hãy dùng `DrawingSettings` với các `LightMode` được hỗ trợ, dùng `FilteringSettings(RenderQueueRange.opaque)` và `SortingCriteria.CommonOpaque` cho vật liệu đục/cutout, sau đó vẽ skybox và dùng `FilteringSettings(RenderQueueRange.transparent)` cùng `CommonTransparent` cho kính/hiệu ứng blend. **Queue không tự bật Blend hoặc tắt ZWrite**, và transparent sorting ở mức renderer không giải được mọi hình học giao nhau. Chỉ xác nhận renderer đúng khi đã kiểm **culling → pass → queue → sort → depth/blend** bằng Frame Debugger và thử lại trên **Unity Player mục tiêu**.
