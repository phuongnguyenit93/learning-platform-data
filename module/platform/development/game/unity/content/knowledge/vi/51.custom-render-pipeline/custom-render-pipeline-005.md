# Thiết lập đích vẽ, xóa màu và độ sâu bằng CommandBuffer

Một nhóm viết **Scriptable Render Pipeline (SRP)** riêng cho game Unity. Nhóm muốn camera chính vẽ Scene lên màn hình, camera phụ chỉ xóa độ sâu để vẽ thêm vật thể mà **không xóa màu** của camera trước, và một chế độ khác vẽ vào **RenderTexture tạm** trước khi đưa kết quả ra Game View. Khi mới triển khai, toàn màn hình bị đen, vật thể sau che vật thể trước hoặc camera phụ xóa mất cảnh chính. Để phân biệt nguyên nhân, cần hiểu ba thao tác riêng biệt:

1. **Bind target:** chọn đích màu và đích độ sâu mà GPU sẽ ghi vào bằng `CommandBuffer.SetRenderTarget`.
2. **Clear:** đặt lại nội dung color và/hoặc depth/stencil trên **đích đang bind** bằng `CommandBuffer.ClearRenderTarget`.
3. **Submit đúng thứ tự:** đưa commands vào `ScriptableRenderContext` bằng `ExecuteCommandBuffer`, xen với `DrawRenderers`, rồi gọi `Submit`.

Bài thuộc chương **Tự viết render pipeline** của **GAME_UNITY**, dịch vụ phát triển và phát hành trò chơi Unity qua Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đánh giá hiệu năng trên thiết bị đích. Chúng ta xây một **custom SRP tối giản cho Unity 6**; đây **không phải Renderer Feature của URP**, cũng không phải một pass trong Unity 6 Render Graph. Các API `RenderPipeline`, `ScriptableRenderContext` và `CommandBuffer` có thể dùng theo hướng custom SRP truyền thống; khi làm việc trong URP/HDRP phải theo cơ chế Render Graph/render-pass riêng của pipeline đó.

**Phạm vi lab:** camera thường, một mắt (non-XR), một color attachment và một depth/stencil attachment, không MSAA/post-processing/lighting phức tạp. Giá trị màu, kích thước và các ví dụ dung lượng là **giả định thực hành**. Với sản phẩm mobile/XR/camera stacking thực sự cần thêm xử lý viewport, color space, dynamic resolution, render pass load/store và platform compatibility.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **render target color**, **depth**, **stencil**, backbuffer/`CameraTarget` và offscreen `RenderTexture`.
2. Giải thích ý nghĩa của `SetRenderTarget`, `ClearRenderTarget(clearDepth, clearColor, color)`, `ExecuteCommandBuffer` và `Submit` theo đúng trình tự.
3. Tạo `RenderPipelineAsset` và `RenderPipeline` chạy trên **Unity 6** với `Render(ScriptableRenderContext, List<Camera>)`.
4. Viết một `CommandBuffer` bind `BuiltinRenderTextureType.CameraTarget`, chọn clear color/depth theo `Camera.clearFlags`, rồi mới vẽ geometry.
5. Biết tại sao **xóa depth nhưng giữ color** hữu ích cho camera overlay và vì sao **xóa color nhưng giữ depth** có thể làm geometry bị che ngoài ý muốn.
6. Dùng `GetTemporaryRT` / `SetRenderTarget` / `Blit` / `ReleaseTemporaryRT` để tạo offscreen pass với vòng đời được cân bằng.
7. Phân biệt **một RT chứa cả color+depth** với việc **bind color và depth attachments riêng**; không nhầm RenderTexture với source texture thông thường.
8. Hiểu `RenderBufferLoadAction.Load/DontCare`, `RenderBufferStoreAction.Store/DontCare` và điều kiện đọc nội dung cũ hợp lệ.
9. Đối chiếu **reversed Z**, viewport, MSAA, sRGB/Linear, nhiều camera và mobile tile GPUs khi mở rộng.
10. Dùng Frame Debugger/Profiler/RenderDoc để chứng minh **target nào được bind, buffer nào đã clear, draw nào đã ghi vào target**.
11. Dùng ma trận kiểm thử, bài tập số học và checklist để tránh lỗi order, visual artifacts và leak RT trong Player build.

## 2. Render target là gì? Color và depth lưu thông tin khác nhau

Một pipeline cho camera có thể ghi ra **màn hình mặc định (backbuffer)** hoặc một **RenderTexture** (ví dụ minimap, portal, post-processing, UI preview). “RenderTarget” trong `SetRenderTarget` nghĩa là **attachment đang nhận kết quả render**, không phải vị trí Camera hoặc Transform của vật thể.

| Thành phần | Nội dung | Vì sao cần | Clear điển hình |
| --- | --- | --- | --- |
| **Color attachment** | RGBA/HDR pixel color. | Màu cuối, ánh sáng hoặc đầu vào post-process. | Màu nền của camera, ví dụ `Color.gray`. |
| **Depth attachment** | Giá trị z tương đối sau phép chiếu. | Z-test để bề mặt phía trước che bề mặt phía sau. | “Độ sâu xa nhất” theo depth convention. |
| **Stencil attachment** | Các bit đánh dấu pixel để mask/outline. | Đánh dấu vùng sẽ/không được vẽ. | Thường 0 khi bắt đầu vùng mới. |
| **Backbuffer / CameraTarget** | Đích cuối của camera; có thể là màn hình hoặc `Camera.targetTexture`. | Kết quả trình bày ra người chơi/consumer khác. | Theo Camera/thiết kế pipeline. |
| **Temporary RenderTexture** | Color/depth attachment tạm cho một hoặc vài pass. | Offscreen composition, post effects. | Phải khởi tạo trước khi đọc/draw. |

### 2.1. Clear color ≠ clear depth

Hai đối tượng A/B nằm chồng lên nhau trong hình chiếu:

- Khi **clear color nhưng không clear depth**, pixel color được tô lại nhưng **giá trị z cũ** có thể tiếp tục làm Z-test của đối tượng mới thất bại; kết quả là những “lỗ” khó hiểu.
- Khi **clear depth nhưng không clear color**, màu đã có vẫn còn, nhưng vật thể mới không bị z của pass trước chặn. Đây là kiểu **overlay**: giữ cảnh chính, đặt độ sâu về trạng thái ban đầu cho lớp vật thể sau.
- Khi **clear cả hai**, một pass mới bắt đầu từ nền sạch, thích hợp cho camera chính hoặc một RenderTexture tạm chưa có nội dung.
- Khi **không clear**, kết quả chỉ đúng nếu target đã có dữ liệu hợp lệ từ pass/camera trước, bạn có ý định tích lũy và GPU cho phép load lại dữ liệu đó.

**Clear không phải lệnh vẽ vật thể.** Một pass chỉ có `ClearRenderTarget` có thể hiển thị một màu nền nhưng không tạo geometry; để vẽ Mesh/Renderer cần culling, shader pass tag và draw calls.

### 2.2. Đơn vị depth và reversed Z

Theo `SystemInfo.usesReversedZBuffer`, một số graphics API dùng **reversed Z**: near plane gần **1**, far gần **0**, thay vì near gần **0** và far gần **1**. Với một **clear-depth truyền giá trị tường minh ở cấp API**, giá trị nền xa thường là:

```csharp
float farDepth = SystemInfo.usesReversedZBuffer
    ? 0f  // reversed-Z: far plane
    : 1f; // conventional-Z: far plane
```

Cần kiểm trên **graphics backend thật** và xem Frame Debugger. Một overload `ClearRenderTarget(bool,bool,Color)` có mặc định depth 1 theo tài liệu API; **đừng coi con số 1 là “luôn xa nhất trên mọi backend”** khi tự thiết kế thao tác depth. Ở chế độ normal/reversed Z, shader ZTest/projection cần nhất quán. Trong bài mẫu ta truyền `farDepth` tường minh để làm rõ ý nghĩa.

> **Lưu ý:** Khi dùng hệ Render Graph/URP quản lý render passes, depth clear/load có thể được pipeline chuyển thành **attachment load actions**; không đem nguyên cách gọi lệnh thủ công vào giữa một render pass do pipeline khác sở hữu.

## 3. Hai lệnh khác nghĩa: bind target trước, clear sau

Mẫu tối thiểu cho camera target:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

CommandBuffer cmd = CommandBufferPool.Get("Bind and Clear");

cmd.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
cmd.ClearRenderTarget(
    true,   // clearDepth AND stencil
    true,   // clearColor
    new Color(0.1f, 0.2f, 0.3f, 1f),
    SystemInfo.usesReversedZBuffer ? 0f : 1f);

context.ExecuteCommandBuffer(cmd);
cmd.Clear();
CommandBufferPool.Release(cmd);

// Only after recording the state changes above:
context.DrawRenderers(culling, ref drawing, ref filtering);
context.Submit();
```

Ở đoạn trên, `context`, `culling`, `drawing`, `filtering` là biến trong phương thức render có giá trị hợp lệ. **Không đặt đoạn rời này vào MonoBehaviour.Start()**. Bài sẽ tạo `RenderPipelineAsset` và một `RenderPipeline` đầy đủ ở mục 6–8.

### 3.1. CommandBuffer không phải context submit

`CommandBuffer.SetRenderTarget` và `ClearRenderTarget` chỉ **ghi lệnh vào buffer**. `ScriptableRenderContext.ExecuteCommandBuffer(cmd)` đưa các lệnh đó vào **chuỗi lệnh của context**. `context.DrawRenderers` cũng xếp lệnh vào chuỗi đó. `context.Submit` yêu cầu hệ render thực thi các lệnh đã xếp.

```mermaid
sequenceDiagram
    participant P as Custom RenderPipeline
    participant CB as CommandBuffer
    participant C as ScriptableRenderContext
    participant GPU as GPU/backend
    P->>CB: SetRenderTarget(target)
    P->>CB: ClearRenderTarget(color, depth)
    P->>C: ExecuteCommandBuffer(CB)
    P->>CB: Clear() + Release()
    P->>C: DrawRenderers(culling,...)
    P->>C: Submit()
    C->>GPU: Bind + Clear + Draw, đúng thứ tự
```

**Sai thứ tự điển hình:**

```csharp
// SAI: DrawRenderers được schedule trước khi Clear/Bind.
// Khi context submit, geometry có thể bị xóa sau khi đã vẽ.
context.DrawRenderers(culling, ref drawing, ref filtering);

cmd.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
cmd.ClearRenderTarget(true, true, Color.black);
context.ExecuteCommandBuffer(cmd);
context.Submit();
```

Ngay cả khi `ExecuteCommandBuffer` được gọi “trong frame đó”, **vị trí lịch trình** giữa `DrawRenderers` mới là điều quyết định. Lệnh clear sau draw có thể xóa toàn bộ kết quả vừa vẽ.

### 3.2. Pooling và vòng đời CommandBuffer

- `CommandBufferPool.Get(name)` cho buffer có thể tái sử dụng; sau `ExecuteCommandBuffer`, gọi `cmd.Clear()` rồi `CommandBufferPool.Release(cmd)`.
- **`cmd.Clear()` chỉ xóa các commands trong object C# để tái sử dụng**, **không** thay cho `ClearRenderTarget`.
- **`Release(cmd)` không thay `context.Submit()`.** Unity giữ danh sách lệnh đã đăng ký trong context; phải submit để thực thi.
- Đối với một command buffer đã ghi lệnh setup, hãy **Execute trước khi vẽ geometry**; sau khi gọi `ExecuteCommandBuffer` mới nên `Clear()` để tránh đăng ký lại lệnh cũ.
- Không gọi `Graphics.ExecuteCommandBuffer` trong giữa custom `RenderPipeline` để thay `context.ExecuteCommandBuffer` nếu pipeline còn quản lý scheduling/render passes: hai cơ chế có **ngữ cảnh thời điểm khác nhau**, dễ mất trật tự.
- **Lúc exception/early return**, vẫn phải release pooled CommandBuffer; dùng `try/finally` hoặc cấu trúc code không rẽ nhánh trước Release.

## 4. Bốn Camera.clearFlags và mối liên hệ với SetRenderTarget

Trong **Built-in Render Pipeline**, Unity có hành vi ClearFlags riêng. Với **custom SRP**, bạn **phải tự ánh xạ** trạng thái Camera sang clear policy phù hợp; không giả định Camera tự xóa khi pipeline không gọi lệnh.

| `Camera.clearFlags` | Clear color? | Clear depth? | Ý định |
| --- | --- | --- | --- |
| `SolidColor` | **Có** | **Có** | Camera độc lập với nền `camera.backgroundColor`. |
| `Skybox` | **Thường không**, nếu có Skybox vẽ phủ nền | **Có** | Xóa depth, vẽ Skybox làm nền; nếu không có Skybox, fallback clear color. |
| `Depth` | **Không** | **Có** | Camera sau giữ màu của camera trước, reset depth. |
| `Nothing` | **Không** | **Không** | Giữ color/depth hiện có; chỉ an toàn nếu target đã được khởi tạo. |

Đây là **policy được bài lựa chọn** cho demo, không tuyên bố trùng mọi góc cạnh của URP/HDRP/Camera stacking, đặc biệt khi viewport/targetTexture/MSAA khác nhau.

### 4.1. Vì sao Skybox không giống SolidColor?

`CameraClearFlags.Skybox` muốn **vẽ bầu trời**, không chỉ đổ màu. Nếu bạn `ClearRenderTarget(true,true,Color.blue)` rồi **không** gọi `context.DrawSkybox(camera)`, kết quả là **nền xanh phẳng**, không có Skybox. Trong lab: nếu global `RenderSettings.skybox != null`, ta clear depth rồi vẽ Skybox; nếu không có, fallback sang `camera.backgroundColor`. Với **Skybox component riêng của camera**, phải mở rộng logic chọn nguồn vật liệu, không chỉ xét global `RenderSettings.skybox`.

### 4.2. Depth camera chỉ có nghĩa khi có ảnh để giữ

Một camera phụ đặt `ClearFlags=Depth` có thể overlay tốt khi:
- nó render **sau** camera nền;
- cả hai render **đúng cùng color target** hoặc một workflow composition tương đương;
- camera trước đã định nghĩa color;
- depth của camera sau được clear để geometry của overlay không bị vật thể chính che.

Nếu camera phụ là camera **đầu tiên trong frame** hoặc render vào target mới chưa được clear, màu giữ lại là **không xác định**. Trên tile GPU, `Load` khi không có data hợp lệ còn có thể tốn bandwidth hoặc sinh artifact. Chỉ dùng `Depth`/`Nothing` khi bạn chứng minh rõ lifecycle target.

## 5. Hai loại đích vẽ trong bài

### 5.1. `BuiltinRenderTextureType.CameraTarget`

Đây là **render target cuối của camera hiện tại**, không phải luôn “màn hình vật lý”. Nếu Camera có `targetTexture`, CameraTarget trỏ đến đích của Camera theo render context. Ưu điểm: không tự cấp phát một RenderTexture tạm chỉ để hiển thị cảnh.

```csharp
cmd.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
cmd.ClearRenderTarget(true, true, camera.backgroundColor);
```

**Điểm cần quan sát:** `SetRenderTarget` cần một `RenderTargetIdentifier`; `BuiltinRenderTextureType.CameraTarget` có implicit conversion phù hợp. Không nên gọi `RenderTexture.active = ...` ở nơi khác rồi tin rằng SRP command buffer vẫn tự dùng đúng RT đó: **bind đích cụ thể trong pipeline**.

### 5.2. `RenderTexture` offscreen

Một RenderTexture có thể được:
- tạo bằng `new RenderTexture(width,height,depthBits,format)` và quản lý lifetime thủ công;
- tạo thành **Render Texture asset** trong Project để gán `Camera.targetTexture`;
- cấp phát **tạm trong CommandBuffer** bằng `GetTemporaryRT`, sau đó `ReleaseTemporaryRT`.

Trong lab có một option **Use Temporary Target**: bind RT tạm có **color và depth**, clear cả hai, draw, rồi `Blit` color ra CameraTarget. Ta cố ý **không** giữ màu từ frame trước trên RT tạm vì nội dung ban đầu của nó **không được bảo đảm**.

## 6. Chuẩn bị Scene và custom Pipeline Asset

Dùng một **Unity project để thực hành** với custom SRP. Để tránh va chạm với URP/HDRP đang dùng, tạo test project riêng hoặc sao lưu Graphics/Quality settings trước khi thay pipeline.

### 6.1. Các GameObject và tệp người học tự tạo

```text
Assets/
├── Rendering/
│   ├── ClearLabPipelineAsset.cs
│   ├── ClearLabPipeline.cs
│   └── ClearLabUnlit.shader
├── Materials/
│   └── ClearLabGreen.mat       (Shader: ClearLab/UnlitColor)
└── Scenes/
    └── ClearLab.unity
        ├── Main Camera         (Solid Color, depth 0)
        ├── Overlay Camera      (tùy chọn, Depth, depth 1)
        ├── Cube Near
        └── Cube Far
```

Các code ở đây là **nội dung bài học** để người học copy vào dự án Unity của mình, **worker chỉ chỉnh Markdown bài được giao**.

### 6.2. Bật đúng render pipeline

1. Tạo `ClearLabPipelineAsset.cs` và `ClearLabPipeline.cs` từ mục 7–8, chờ Unity compile.
2. Từ Project window: **Create > Rendering > Clear Lab Pipeline Asset** (do `[CreateAssetMenu]` của bài).
3. Gán Pipeline Asset ở **Edit > Project Settings > Graphics > Scriptable Render Pipeline Settings** (hoặc tên mục tương ứng Editor 6.x).
4. Kiểm **Project Settings > Quality**: mỗi quality level có thể **override SRP Asset**; nếu còn asset URP/HDRP ở quality hiện tại, clear lab có thể không được kích hoạt.
5. Tạo shader ở mục 9, Material từ shader đó, gán cho Cube Near/Far. **Material Standard/URP Lit mặc định không có pass tag của custom pipeline**, sẽ không hiện với filter của lab.
6. Chọn Main Camera Clear Flags **Solid Color**, background RGB rõ (ví dụ 0.08/0.12/0.22). Khi chạy Game View, nền phải đúng; Cube có shader phải hiện.
7. Bắt đầu với **một camera**. Thêm Overlay Camera sau khi basic pass đúng và đã chứng minh hai camera cùng render target.

**Không áp dụng ngay cho project sản xuất:** custom SRP tối giản không tự có lights, shadow maps, post effects, render features, XR support, UI camera stack hoặc color grading từ URP. Nếu project đang dùng URP/HDRP thì thay SRP Asset có thể khiến phần lớn vật liệu màu hồng do không tương thích Shader Pass.

## 7. Code 1 — `ClearLabPipelineAsset.cs`

`RenderPipelineAsset` lưu những settings để tái tạo instance của pipeline. Demo có hai mode: **vẽ thẳng CameraTarget**, hoặc **vẽ vào RT tạm rồi copy ra CameraTarget**. Có thêm chế độ **override clear flags** để thử chính xác color-only/depth-only.

```csharp
using UnityEngine;
using UnityEngine.Rendering;

[CreateAssetMenu(
    fileName = "ClearLabPipelineAsset",
    menuName = "Rendering/Clear Lab Pipeline Asset")]
public sealed class ClearLabPipelineAsset : RenderPipelineAsset
{
    [Header("Destination")]
    [SerializeField] private bool useTemporaryTarget;

    [Header("Optional clear override on direct CameraTarget")]
    [SerializeField] private bool overrideCameraClearFlags;
    [SerializeField] private bool clearColor = true;
    [SerializeField] private bool clearDepth = true;
    [SerializeField] private Color overrideColor =
        new Color(0.08f, 0.12f, 0.22f, 1f);

    public bool UseTemporaryTarget => useTemporaryTarget;
    public bool OverrideCameraClearFlags => overrideCameraClearFlags;
    public bool ClearColor => clearColor;
    public bool ClearDepth => clearDepth;
    public Color OverrideColor => overrideColor;

    protected override RenderPipeline CreatePipeline()
    {
        return new ClearLabPipeline(this);
    }
}
```

**Luật thử nghiệm:** nếu bật `UseTemporaryTarget`, demo **luôn clear color và depth của RT tạm** vì chưa có previous valid contents. Những checkbox `ClearColor`/`ClearDepth` trong Asset chỉ áp cho **direct CameraTarget**. Điều đó tránh một tình huống so sánh đánh lừa: giữ color trên một temporary RT vừa mới được cấp phát không có màu nền hợp lệ để giữ.

## 8. Code 2 — `ClearLabPipeline.cs`: pipeline hoàn chỉnh

Mã triển khai **direct camera target** với `Camera.clearFlags` hoặc override từ Asset, và **offscreen temporary RT** luôn clear color+depth trước khi vẽ. Mục đích là nhìn thấy rõ **SetRenderTarget → ClearRenderTarget → ExecuteCommandBuffer → Draw → Submit**, không tối ưu cho XR hoặc deferred rendering.

Tạo `Assets/Rendering/ClearLabPipeline.cs`:

```csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class ClearLabPipeline : RenderPipeline
{
    private static readonly ShaderTagId UnlitTag =
        new ShaderTagId("ClearLabUnlit");

    private static readonly int TempColorDepthId =
        Shader.PropertyToID("_ClearLabTemporaryColorDepth");

    private readonly ClearLabPipelineAsset settings;

    public ClearLabPipeline(ClearLabPipelineAsset settings)
    {
        this.settings = settings;
    }

    protected override void Render(
        ScriptableRenderContext context, List<Camera> cameras)
    {
        // Unity 6: non-allocating List<Camera> SRP signature.
        // Each Camera has its own target/context state.
        foreach (Camera camera in cameras)
        {
            if (camera == null || !camera.isActiveAndEnabled)
                continue;

            RenderCamera(context, camera);
        }
    }

    private void RenderCamera(
        ScriptableRenderContext context, Camera camera)
    {
        // 1. Cull objects visible to this Camera.
        if (!camera.TryGetCullingParameters(
                out ScriptableCullingParameters parameters))
            return;

        CullingResults visible = context.Cull(ref parameters);

        // 2. Prepare view/projection shader globals.
        context.SetupCameraProperties(camera);

        bool offscreen = settings.UseTemporaryTarget;
        Color clearColor = settings.OverrideCameraClearFlags
            ? settings.OverrideColor : camera.backgroundColor;

        // 3. Explicitly choose color/depth clear policy.
        bool shouldClearDepth;
        bool shouldClearColor;

        ResolveClearPolicy(
            camera,
            out shouldClearDepth,
            out shouldClearColor);

        // Temporary RT has no valid previous contents.
        if (offscreen)
        {
            shouldClearDepth = true;
            shouldClearColor = true;
        }

        float farDepth = SystemInfo.usesReversedZBuffer
            ? 0f : 1f;

        CommandBuffer cmd =
            CommandBufferPool.Get("ClearLab Bind And Clear");

        try
        {
            if (offscreen)
            {
                int width = Mathf.Max(1, camera.pixelWidth);
                int height = Mathf.Max(1, camera.pixelHeight);

                // 24-bit depth/stencil storage is requested
                // with one color+depth RenderTexture.
                cmd.GetTemporaryRT(
                    TempColorDepthId,
                    width,
                    height,
                    24,
                    FilterMode.Bilinear,
                    RenderTextureFormat.ARGB32);

                cmd.SetRenderTarget(
                    new RenderTargetIdentifier(TempColorDepthId));
            }
            else
            {
                // Only Load attachments when existing
                // contents need to be preserved.
                RenderBufferLoadAction colorLoad =
                    shouldClearColor
                        ? RenderBufferLoadAction.DontCare
                        : RenderBufferLoadAction.Load;

                RenderBufferLoadAction depthLoad =
                    shouldClearDepth
                        ? RenderBufferLoadAction.DontCare
                        : RenderBufferLoadAction.Load;

                cmd.SetRenderTarget(
                    BuiltinRenderTextureType.CameraTarget,
                    colorLoad, RenderBufferStoreAction.Store,
                    depthLoad, RenderBufferStoreAction.Store);
            }

            if (shouldClearDepth || shouldClearColor)
            {
                cmd.ClearRenderTarget(
                    shouldClearDepth,
                    shouldClearColor,
                    clearColor,
                    farDepth);
            }

            // Must schedule SetRenderTarget + Clear
            // BEFORE DrawRenderers / DrawSkybox.
            context.ExecuteCommandBuffer(cmd);
            cmd.Clear();

            // 4. Draw opaque objects, optionally skybox,
            // then transparent queue (if shader supports it).
            DrawScene(context, visible, camera);

            if (offscreen)
            {
                // 5. Copy color to camera's presentation
                // target before releasing temporary RT.
                cmd.Blit(
                    new RenderTargetIdentifier(TempColorDepthId),
                    BuiltinRenderTextureType.CameraTarget);

                cmd.ReleaseTemporaryRT(TempColorDepthId);
                context.ExecuteCommandBuffer(cmd);
                cmd.Clear();
            }
        }
        finally
        {
            CommandBufferPool.Release(cmd);
        }

        // 6. Submit the scheduled work for this camera.
        context.Submit();
    }

    private void ResolveClearPolicy(
        Camera camera,
        out bool clearDepth,
        out bool clearColor)
    {
        if (settings.OverrideCameraClearFlags)
        {
            clearDepth = settings.ClearDepth;
            clearColor = settings.ClearColor;
            return;
        }

        switch (camera.clearFlags)
        {
            case CameraClearFlags.Skybox:
                clearDepth = true;
                // Fallback to backgroundColor if
                // no global skybox material exists.
                clearColor = RenderSettings.skybox == null;
                break;

            case CameraClearFlags.SolidColor:
                clearDepth = true;
                clearColor = true;
                break;

            case CameraClearFlags.Depth:
                clearDepth = true;
                clearColor = false;
                break;

            case CameraClearFlags.Nothing:
            default:
                clearDepth = false;
                clearColor = false;
                break;
        }
    }

    private static void DrawScene(
        ScriptableRenderContext context,
        CullingResults visible,
        Camera camera)
    {
        var opaqueSort = new SortingSettings(camera)
        {
            criteria = SortingCriteria.CommonOpaque
        };
        var opaqueDraw =
            new DrawingSettings(UnlitTag, opaqueSort);
        var opaqueFilter =
            new FilteringSettings(RenderQueueRange.opaque);

        context.DrawRenderers(
            visible, ref opaqueDraw, ref opaqueFilter);

        if (camera.clearFlags == CameraClearFlags.Skybox &&
            RenderSettings.skybox != null)
            context.DrawSkybox(camera);

        // Transparent materials need a Blend-enabled
        // shader pass with LightMode=ClearLabUnlit;
        // the example shader below is opaque only.
        var transparentSort = new SortingSettings(camera)
        {
            criteria = SortingCriteria.CommonTransparent
        };
        var transparentDraw =
            new DrawingSettings(UnlitTag, transparentSort);
        var transparentFilter =
            new FilteringSettings(RenderQueueRange.transparent);

        context.DrawRenderers(
            visible, ref transparentDraw, ref transparentFilter);
    }
}
```

### 8.1. Đọc từng giai đoạn có ảnh hưởng đến target

| Giai đoạn | Mã | Kết quả cần thấy |
| --- | --- | --- |
| **Cull** | `TryGetCullingParameters`, `context.Cull` | Có `CullingResults` hợp lệ cho đúng camera. |
| **Camera state** | `context.SetupCameraProperties(camera)` | View/projection matrices đúng camera trước draw. |
| **Allocate (offscreen)** | `cmd.GetTemporaryRT` | Có RT tạm gồm color ARGB32 và depth buffer request 24 bit. |
| **Bind** | `cmd.SetRenderTarget` | GPU vẽ vào `CameraTarget` hoặc RT tạm. |
| **Clear** | `cmd.ClearRenderTarget` | Reset đúng color/depth được chọn. |
| **Schedule** | `context.ExecuteCommandBuffer(cmd)` | Những thao tác state đi **trước** geometry draws. |
| **Draw** | `context.DrawRenderers`, `DrawSkybox` | Mesh/skybox được vẽ trên target đang bind. |
| **Present (offscreen)** | `cmd.Blit(...CameraTarget)` | Copy màu từ RT tạm ra target camera. |
| **Release (offscreen)** | `cmd.ReleaseTemporaryRT` | Kết thúc lifetime RT sau copy. |
| **Submit** | `context.Submit()` | Render context gửi lệnh xuống graphics backend. |

### 8.2. Những hạn chế cần nhìn thấy ngay trong code

- Pipeline dùng **legacy DrawRenderers path** của custom SRP; Unity 6 còn hỗ trợ nhưng có các API renderer-list và render-pass hiện đại khác. Dùng code như **bản học tập** chứ không bê nguyên vào URP 6 Render Graph.
- Ở chế độ offscreen, một `Blit` toàn màn có thể **ghi đè color của camera trước**. Vì thế chỉ bật **Use Temporary Target** với **một camera độc lập** trong lab, hoặc tự thiết kế viewport/compositing cho nhiều camera.
- RT tạm trong code dùng `RenderTextureFormat.ARGB32` + depth request 24. Chất lượng **HDR, MSAA, stereo texture array, dynamic resolution, sRGB linear conversion** không được tự động kế thừa tất cả tùy chọn camera.
- Khi không clear color/depth, `RenderBufferLoadAction.Load` chỉ có ý nghĩa khi previous contents **hợp lệ**. Với camera đầu tiên hoặc temporary target mới, dùng `Load` không biến dữ liệu chưa khởi tạo thành nền đúng.
- `CameraClearFlags.Skybox` của Camera có thể có Skybox component riêng. Mẫu ở đây chỉ kiểm `RenderSettings.skybox`, chưa xử lý per-camera custom Skybox material.
- Nếu `TryGetCullingParameters` thất bại, camera bị skip; trong production có thể cần một clear/error-pass cụ thể thay vì giữ frame cũ.
- Khi render vào `Camera.targetTexture`, `BuiltinRenderTextureType.CameraTarget` phản ánh target đó. **Không** vẽ trực tiếp backbuffer rồi hi vọng texture tự có dữ liệu.
- RT tạm `ARGB32` chỉ để làm demo; production cần kiểm graphic format compatibility, sRGB state, HDR format, depth-stencil availability và mobile bandwidth.

## 9. Code 3 — Shader unlit có Pass tag đúng

Trong custom SRP, các `DrawingSettings` ở trên **chỉ vẽ những shader passes có tag `LightMode = ClearLabUnlit`**. Một Mesh dùng Standard/URP Lit mặc định có thể không được vẽ; đừng suy từ “mất cube” rằng `ClearRenderTarget` xóa cả geometry. Tạo `Assets/Rendering/ClearLabUnlit.shader`:

```shaderlab
Shader "ClearLab/UnlitColor"
{
    Properties
    {
        _Color ("Color", Color) = (0.2, 0.85, 0.45, 1)
    }

    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }

        Pass
        {
            Tags { "LightMode" = "ClearLabUnlit" }

            ZWrite On
            ZTest LEqual
            Cull Back

            HLSLPROGRAM
            #pragma vertex Vert
            #pragma fragment Frag

            float4x4 unity_MatrixVP;
            float4x4 unity_ObjectToWorld;
            float4 _Color;

            struct Attributes
            {
                float4 positionOS : POSITION;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
            };

            Varyings Vert(Attributes v)
            {
                Varyings o;
                float4 worldPosition =
                    mul(unity_ObjectToWorld, v.positionOS);
                o.positionCS =
                    mul(unity_MatrixVP, worldPosition);
                return o;
            }

            float4 Frag(Varyings input) : SV_Target
            {
                return _Color;
            }
            ENDHLSL
        }
    }
}
```

Đoạn shader dựa trên ví dụ **SRP-compatible unlit shader** trong Unity Manual; đây là một **pass tối giản**, chưa có shader variants, SRP Batcher, instancing hoặc ánh sáng. `ZWrite On` và `ZTest LEqual` là các thiết lập quan trọng cho phép thử **depth overlap**. `_Color` không được khai trong SRP Batcher-compatible CBUFFER; đó là chủ đích của lab chứ không phải khuyến nghị tối ưu GPU.

### 9.1. Dựng hai Cube để nhìn thấy Z-test

1. Tạo `Cube Near` ở gần camera (ví dụ world Z=2) và `Cube Far` ở xa hơn (ví dụ world Z=4) **cùng chồng nhau trên màn hình**. Hướng camera sao cho Near thực sự gần hơn theo camera-forward, không suy từ Z world nếu Camera quay.
2. Tạo hai Material dùng `ClearLab/UnlitColor`, gán màu khác nhau (xanh/vàng).
3. Bật **Use Temporary Target = false**, **OverrideCameraClearFlags = false**, Main Camera chọn **SolidColor**.
4. Quan sát: vùng Near chồng Far có **màu Near**, không phụ thuộc thứ tự GameObjects trong Hierarchy. Nếu đổi Near/Far positions, màu ở vùng chồng cũng đổi theo độ sâu.
5. Trong Frame Debugger, tìm **Bind/Clear → draw opaque**. Nếu chỉ thấy clear và không có draw, kiểm shader tag, culling mask, clipping planes, pipeline asset, camera orientation.

### 9.2. Kiểm từng cặp clear flags

Để làm rõ tác dụng, bật `OverrideCameraClearFlags = true`, giữ Cube Near/Far nhưng thử từng trường hợp **trong môi trường có ảnh nền hợp lệ**:

| `ClearColor` | `ClearDepth` | Quan sát mong đợi |
| --- | --- | --- |
| true | true | Nền mới, z-buffer sạch; cube gần che cube xa. |
| false | true | Giữ nền color trước, nhưng cube của pass mới không bị z cũ chặn. |
| true | false | Nền đổi màu, nhưng z cũ có thể che các cube khiến chúng “biến mất”. |
| false | false | Giữ cả hai attachments; kết quả phụ thuộc previous contents. |

**Cảnh báo khi thử:** nếu camera đang là camera đầu của frame, hai hàng `false` có thể cho artifact ngẫu nhiên. **Không dùng hình ảnh “tạm đẹp” từ một GPU/Editor để chứng minh Load hợp lệ**; tạo một base camera vẽ vào cùng target trước mới là phép thử depth-only đúng.

## 10. Color-only, depth-only và stencil: những lệnh mẫu

Các mẫu bên dưới được chạy **trong RenderCamera của custom SRP**, sau khi có `ScriptableRenderContext` hợp lệ. Không dùng chúng để thay thế cả pipeline mà chưa có target/submit.

### 10.1. Xóa color và depth — base camera

```csharp
cmd.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);

cmd.ClearRenderTarget(
    clearDepth: true,
    clearColor: true,
    backgroundColor: Color.black,
    depth: SystemInfo.usesReversedZBuffer ? 0f : 1f);

context.ExecuteCommandBuffer(cmd);
cmd.Clear();
// Schedule geometry draws after this.
```

**Tác dụng:** màu đen thay màu cũ và depth về trạng thái xa cho z-test, stencil cũng bị clear cùng depth khi dùng overload bool.

### 10.2. Chỉ xóa depth — overlay camera

```csharp
cmd.SetRenderTarget(
    BuiltinRenderTextureType.CameraTarget,
    RenderBufferLoadAction.Load,
    RenderBufferStoreAction.Store,
    RenderBufferLoadAction.DontCare,
    RenderBufferStoreAction.Store);

cmd.ClearRenderTarget(
    clearDepth: true,
    clearColor: false,
    backgroundColor: Color.clear,
    depth: SystemInfo.usesReversedZBuffer ? 0f : 1f);

context.ExecuteCommandBuffer(cmd);
cmd.Clear();
// Geometry drawn now overlays an already valid color.
```

**Mấu chốt:** `RenderBufferLoadAction.Load` ở color yêu cầu **giữ đúng nội dung trước đó**. Nếu chưa có camera chính vẽ vào cùng target, đừng dùng. `backgroundColor` không có tác dụng khi `clearColor=false`.

### 10.3. Chỉ xóa color — kiểm chứng depth còn giữ

```csharp
cmd.SetRenderTarget(
    BuiltinRenderTextureType.CameraTarget,
    RenderBufferLoadAction.DontCare,
    RenderBufferStoreAction.Store,
    RenderBufferLoadAction.Load,
    RenderBufferStoreAction.Store);

cmd.ClearRenderTarget(
    clearDepth: false,
    clearColor: true,
    backgroundColor: Color.red,
    depth: SystemInfo.usesReversedZBuffer ? 0f : 1f);

context.ExecuteCommandBuffer(cmd);
cmd.Clear();
```

**Kết quả:** color được tô đỏ, **depth từ pass trước vẫn có hiệu lực**. Nếu previous depth có một bề mặt gần, geometry mới ở phía sau có thể bị loại dù nền đỏ. Đây là test rất hữu ích để chứng minh color/depth hoạt động độc lập.

### 10.4. Không xóa gì — pass tiếp tục

```csharp
cmd.SetRenderTarget(
    BuiltinRenderTextureType.CameraTarget,
    RenderBufferLoadAction.Load,
    RenderBufferStoreAction.Store,
    RenderBufferLoadAction.Load,
    RenderBufferStoreAction.Store);

// No ClearRenderTarget call here.
context.ExecuteCommandBuffer(cmd);
cmd.Clear();
```

Chỉ dùng nếu pass trước đã tạo **color lẫn depth** với đúng dimensions, sample count và content validity; nếu không, output không xác định.

### 10.5. Depth và stencil cùng một bool hay chọn riêng?

Unity `ClearRenderTarget(bool clearDepth, ...)` định nghĩa `clearDepth=true` là **xóa depth cùng stencil** khi attachment có stencil. Để chọn rõ các cờ, dùng overload:

```csharp
// Unity 6 overload with RTClearFlags.
cmd.ClearRenderTarget(
    RTClearFlags.Depth | RTClearFlags.Stencil,
    Color.clear,
    SystemInfo.usesReversedZBuffer ? 0f : 1f,
    0u);
```

**Lưu ý:** `RTClearFlags.Stencil` chỉ có ý nghĩa khi target thực sự có stencil attachment. Không đảm bảo mọi RenderTexture depth-format có stencil; kiểm `GraphicsFormat`/descriptor và platform support. Mục đích lab chính là **color/depth**, còn stencil là mở rộng để hiểu overload.

## 11. Color và depth là hai attachment riêng

Trong mã phần 8, ta dùng **một temporary RenderTexture** với `depthBuffer=24`. Để hiểu overload `SetRenderTarget(color, depth)`, hãy tưởng tượng một pipeline đang quản lý **một color texture** và **một depth texture riêng**.

### 11.1. Ví dụ API minh họa cấp phát hai RT tạm

Đoạn code có thể thay phần cấp phát/bind trong một offscreen path chuyên biệt; không chạy thêm song song với `TempColorDepthId` của `ClearLabPipeline` nếu chưa thiết kế lifetimes riêng:

```csharp
int colorId = Shader.PropertyToID("_LabColorSeparate");
int depthId = Shader.PropertyToID("_LabDepthSeparate");
int width = Mathf.Max(1, camera.pixelWidth);
int height = Mathf.Max(1, camera.pixelHeight);

CommandBuffer cmd = CommandBufferPool.Get("Separate Attachments");

cmd.GetTemporaryRT(
    colorId, width, height, 0,
    FilterMode.Bilinear, RenderTextureFormat.ARGB32);

cmd.GetTemporaryRT(
    depthId, width, height, 24,
    FilterMode.Point, RenderTextureFormat.Depth);

cmd.SetRenderTarget(
    new RenderTargetIdentifier(colorId),
    new RenderTargetIdentifier(depthId));

cmd.ClearRenderTarget(
    true, true, Color.cyan,
    SystemInfo.usesReversedZBuffer ? 0f : 1f);

context.ExecuteCommandBuffer(cmd);
cmd.Clear();

// Here: call DrawRenderers against the bound attachments.
// Then, after drawing has been scheduled:

cmd.Blit(
    new RenderTargetIdentifier(colorId),
    BuiltinRenderTextureType.CameraTarget);

// Release only after the last scheduled use.
cmd.ReleaseTemporaryRT(colorId);
cmd.ReleaseTemporaryRT(depthId);
context.ExecuteCommandBuffer(cmd);
cmd.Clear();

CommandBufferPool.Release(cmd);
context.Submit();
```

**Không được quên:** ví dụ trong mục này minh họa **bind, clear, blit, release**, chưa chèn lệnh `DrawRenderers` cụ thể. Muốn thấy geometry, gọi `context.DrawRenderers` **giữa hai lần `ExecuteCommandBuffer`** với `CullingResults/DrawingSettings` hợp lệ như `DrawScene` trong pipeline chính. Nếu không chèn, RT chỉ có màu cyan sau clear.

### 11.2. Điều kiện của hai attachment

- **Kích thước** (width/height), **MSAA sample count** và **array/depth slices** cần tương thích; không bind một color 1920×1080 với depth 1024×1024.
- Color RT ví dụ có `depth=0` vì **depth do RT thứ hai cung cấp**. Depth RT dùng `RenderTextureFormat.Depth`; availability và bit depth thực có thể khác theo GPU/Unity version.
- Với `RenderTextureDescriptor` hiện đại, dùng đúng `graphicsFormat` và `depthStencilFormat` khi cần cấu hình chính xác; tránh dựa mãi vào legacy `RenderTextureFormat` để kết luận memory/stencil format.
- `ClearRenderTarget` chỉ áp lên **attachments đang bind**, không tự xóa mọi RT đã cấp phát trong frame.
- Nếu bạn muốn **MRT** (nhiều color attachments), dùng overload `SetRenderTarget(colors[], depth)` và định nghĩa clear cho từng color khi cần. Đây là một kỹ thuật khác với camera color+depth đơn giản trong bài.

### 11.3. “SetRenderTarget chỉ một rt” khác “SetRenderTarget hai rt”

`cmd.SetRenderTarget(rt)` có ý định bind **color và depth buffers của cùng RT**. `cmd.SetRenderTarget(colorRt, depthRt)` bind hai resource rõ ràng; nếu colorRt **không có depth** mà bạn lại dùng overload một-RT, sẽ không có depth attachment hợp lệ để z-test theo yêu cầu. Với camera target, depth attachment do camera/backend quản lý nên có thể dùng overload phù hợp.

## 12. Nhiều camera: base + overlay, giữ đúng color

Thiết lập **hai camera có cùng target** (cùng Game View/backbuffer) và hai tập layer riêng:

| Camera | Depth/order | Culling mask | ClearFlags | Kỳ vọng |
| --- | ---: | --- | --- | --- |
| `Main Camera` | 0 | `World` | `SolidColor` | Tạo nền và z-buffer sạch, vẽ thế giới. |
| `Overlay Camera` | 1 | `Overlay` | `Depth` | Giữ màu thế giới, xóa depth rồi vẽ overlay. |

**Điều kiện thực hành:** thứ tự camera thực tế của custom `RenderPipeline.Render(List<Camera>)` phải được kiểm; nếu cần **explicit camera sorting/stacking**, triển khai riêng theo camera depth thay vì mặc nhiên dựa vào thứ tự GameObjects. Với overlay, tránh bật `UseTemporaryTarget` trong pipeline mẫu vì `Blit` offscreen toàn màn sẽ **ghi đè** kết quả base.

### 12.1. Thí nghiệm hai màu và một vật thể overlay

1. Trong World layer, vẽ Cube xanh ở giữa màn từ Main Camera.
2. Trong Overlay layer, vẽ Cube đỏ nằm phía “sau” Cube xanh theo camera view, nhưng muốn overlay xuất hiện ở phía trước trong compositing.
3. Đặt Overlay Camera **Depth-only**. Khi color vẫn giữ từ Main và depth bị reset, Cube đỏ có thể che phần pixel chồng do z-buffer không còn giá trị cũ.
4. Đổi Overlay Camera sang `Nothing` (vừa load color vừa load depth) và so kết quả: Cube đỏ có thể bị Cube xanh chặn bởi z-test.
5. Đổi sang `SolidColor`: cảnh chính biến mất vì color bị clear. Chụp ba ảnh, ghi lệnh bind/clear trong Frame Debugger.

**Giải thích:** đặt hai camera cùng màu nền không tạo overlay. Overlay là **lựa chọn không clear color** nhưng **chủ động clear depth**, cùng target và đúng thứ tự.

### 12.2. Camera.targetTexture và viewport không tự ghép UI

Camera có `targetTexture` riêng có thể vẽ vào texture đó qua CameraTarget, nhưng **kết quả không tự xuất hiện trên màn hình camera khác**. Muốn minimap/portal hoặc camera preview, cần đưa texture vào RawImage/Material hoặc pass composite rõ ràng. `Camera.pixelRect` và `Camera.rect` ảnh hưởng viewport/scissor: pipeline mẫu dùng Blit toàn bộ target và chưa thực hiện **camera-stack viewport compositing**. Để sản phẩm đúng, thiết kế viewport/scissor, render scale và target sizes theo Camera từng pass.

## 13. LoadAction, StoreAction và clear: ba ý nghĩa độc lập

`SetRenderTarget` có overload cho **load/store actions** của color và depth. Đây là thông tin đặc biệt quan trọng trên **tile-based mobile GPUs**, nơi một attachment có thể nằm trong tile memory trong suốt render pass.

| Action | Diễn giải | Khi phù hợp |
| --- | --- | --- |
| `RenderBufferLoadAction.Load` | Giữ/đọc nội dung trước của attachment. | Camera overlay, pass cộng dồn sau base. |
| `RenderBufferLoadAction.DontCare` | Nội dung cũ **không cần giữ**, có thể bỏ. | Pass chuẩn bị clear hoặc ghi đè toàn bộ attachment. |
| `RenderBufferStoreAction.Store` | Lưu kết quả để pass/camera sau sử dụng. | Màu cuối, depth dùng lại ở pass sau. |
| `RenderBufferStoreAction.DontCare` | Kết quả sau pass **không cần bảo toàn**. | Depth tạm không được đọc lại, khi backend hỗ trợ. |
| `cmd.ClearRenderTarget` | Ghi lệnh đặt một hoặc nhiều attachments về giá trị rõ ràng. | Khởi tạo color/depth/stencil đầu pass. |

**Đừng trộn `LoadAction.DontCare` với “clear màu 0”.** `DontCare` nghĩa là **nội dung cũ không được bảo đảm**; trước khi đọc vùng nào, pipeline phải **clear hoặc ghi đè vùng đó**. `ClearRenderTarget` mới là thao tác cấp giá trị có chủ đích.

### 13.1. Bảng quyết định theo use case

| Pass | Color load | Depth load | Clear color | Clear depth | Store |
| --- | --- | --- | --- | --- | --- |
| Camera chính, SolidColor | DontCare | DontCare | Có | Có | Color Store; Depth nếu pass sau cần. |
| Overlay Depth-only | Load | DontCare | Không | Có | Color Store; Depth tùy pass sau. |
| Chỉ thay nền màu, giữ z cũ | DontCare | Load | Có | Không | Theo downstream readers. |
| Vẽ thêm lên cùng color/depth | Load | Load | Không | Không | Store dữ liệu cần cho pass kế tiếp. |
| Temporary RT mới | DontCare | DontCare | Có hoặc full overwrite | Có nếu Z-test | Store color trước khi Blit/read. |

Bảng này thể hiện **ý định quản lý attachment**. Unity và graphics API có thể tối ưu clear bằng **render-pass load op**; không phải mọi lệnh C# tương ứng một full-screen draw call thực. Xem **Frame Debugger/RenderDoc** để biết backend thật.

### 13.2. Bốn lỗi load/store hay bị bỏ qua

1. Đặt `Load` cho một offscreen RenderTexture mới và không clear, rồi trông chờ màu trong lần dùng trước. **Không có bảo đảm dữ liệu hợp lệ** khi resource được cấp mới/tái sử dụng từ pool.
2. Đặt `DontCare` ở color nhưng chỉ clear depth; trong khi **Blit/composite cuối** đọc toàn bộ màu, phần chưa vẽ có thể chứa rác.
3. Đặt `StoreAction.DontCare` cho depth rồi pass sau sampling depth hoặc tiếp tục depth-test dựa trên depth cũ. Bạn đã tuyên bố depth không cần giữ.
4. Đặt color `Load` ở mọi pass mobile dù màu sẽ bị xóa hoàn toàn, gây **bandwidth/tile restore** không cần thiết. Tránh đổi load/store chỉ vì “trông vẫn đẹp”; phải đo.

### 13.3. Không thay ClearRenderTarget bằng shader vẽ quad mà không lý do

Một fullscreen draw với shader màu phẳng **có thể** phủ màu, nhưng không nhất thiết reset depth/stencil và có thể tiêu tốn bandwidth, shader dispatch hoặc blend state khác. Dùng `ClearRenderTarget` / attachment load-clear khi ý định là **khởi tạo render target**, không tạo geometry 2 tam giác chỉ để xoá nền.

## 14. Độ sâu, Z-test, reversed Z và viewport

### 14.1. Reversed Z là convention của backend, không phải đơn vị mét

Giá trị depth được lưu thường đã qua phép chiếu phi tuyến; nó **không phải khoảng cách world-space theo mét**. Với conventional Z, far thường ứng với 1; với reversed Z, far thường ứng với 0. `SystemInfo.usesReversedZBuffer` cho biết backend hiện hành. Cặp camera dùng cùng projection convention và render target; nếu tự viết shader ghi SV_Depth hoặc depth sampling, phải áp luật tương ứng.

**Một phép thử để chứng minh clearing depth đúng:** đặt Cube Far và Cube Near chồng pixel, `ZTest LEqual`, clear depth về far. Bỏ lệnh clear depth trong tình huống target chứa depth của frame/camera khác, sau đó quan sát một số Cube bị Z-test loại. Với backend hỗ trợ reversed Z, đổi ngẫu nhiên clear depth từ 0 sang 1 có thể làm gần như mọi bề mặt bị loại. Chỉ dùng ý định **clear to far**, không nhớ máy móc một số nổi.

### 14.2. Depth-only không xóa màu là quan hệ giữa hai passes

`ClearRenderTarget(clearDepth:true, clearColor:false, ...)` không vẽ màu mới. Nó **giữ màu hiện có** ở những pixel không bị geometry mới ghi đè. Nếu camera overlay có vật thể ở giữa màn, màu ở vùng bên ngoài vẫn từ base camera.

Ngược lại, nếu camera overlay vẽ một quad full-screen opaque, dù **không clear color**, quad đó vẫn **ghi đè màu nền**. Điều kiện “không clear” **không** đồng nghĩa “không có thao tác nào ghi color”.

### 14.3. Viewport và scissor

Một custom SRP hoàn chỉnh cần quản lý viewport qua `cmd.SetViewport` hoặc state tương đương trong trường hợp dùng `Camera.pixelRect`. Nếu camera phụ chỉ có vùng nhỏ, thao tác clear có thể tương tác với scissor/viewport theo backend và API; **không giả định** việc đặt Camera.rect là đủ để mọi clear/Blit chỉ diễn ra trong vùng đó.

Đối với split-screen và camera overlay:

- Xác định **target size và rect cho mỗi camera**;
- không clear toàn bộ color target của camera sau nếu cần giữ camera trước;
- kiểm `SetViewport`/scissor và quy tắc clear trên render pass;
- test trên **DX11/DX12/Vulkan/Metal/GLES** theo target thực;
- với MSAA, resolve và viewport phải được quản lý rõ trước final composite.

## 15. Dung lượng RenderTexture, bandwidth và vòng đời

### 15.1. Ước tính bộ nhớ color + depth

Giả sử một offscreen target **1920×1080**, màu **RGBA8 32 bits/pixel = 4 bytes/pixel**, depth/stencil tổng **32 bits/pixel = 4 bytes/pixel**, **1× MSAA**:

\[
N = 1920 \times 1080 = 2\,073\,600\ \text{pixels}.
\]

\[
M_{\mathrm{color}}=N \times 4
=8\,294\,400\ \mathrm{bytes}\approx 7.91\ \mathrm{MiB}.
\]

\[
M_{\mathrm{depth/stencil}}=N \times 4
\approx 7.91\ \mathrm{MiB}.
\]

**Tổng lý thuyết ≈ 15,82 MiB** cho attachments thô trong một bộ RT; chưa gồm resolve texture, tile/cache, alignment, compression, mipmaps hay copies khác.

| Đích (ví dụ) | RGBA8 color | Depth/stencil giả định 4 B/pixel | Tổng lý thuyết |
| --- | ---: | ---: | ---: |
| 1280×720, 1× | ≈3,52 MiB | ≈3,52 MiB | **≈7,03 MiB** |
| 1920×1080, 1× | ≈7,91 MiB | ≈7,91 MiB | **≈15,82 MiB** |
| 1920×1080, 4× MSAA | ≈31,64 MiB raw samples | ≈31,64 MiB raw samples | **≈63,28 MiB**, chưa resolve |

**Đây là ước tính buffer dung lượng**, không phải GPU memory dùng chính xác. Trên tile GPU, memoryless/transient attachments và compression có thể khác đáng kể. Nên dùng GPU memory profiler/backend capture trước khi kết luận tăng 4× MSAA thực tế đúng 4× resident memory.

### 15.2. Sao một Blit có thể tốn chi phí?

Offscreen mode trong lab làm tối thiểu:

```text
Camera geometry --> Temporary RGBA8 + depth
                         |
                         +--> read color
                         |
                         v
                 Blit to CameraTarget
                         |
                         v
                       Display
```

So direct CameraTarget, offscreen mode thêm **color allocation** và ít nhất một đường **read/write color pixels** khi Blit; trên mobile có thể làm giảm lợi thế giữ data trong tile memory. Nếu không có post effect hoặc compositing cần thiết, **không nên giữ offscreen path chỉ để “kiến trúc đẹp”**.

### 15.3. `ReleaseTemporaryRT` và RenderTexture.Release khác nhau

| Cơ chế cấp phát | Cơ chế giải phóng | Ai sở hữu |
| --- | --- | --- |
| `cmd.GetTemporaryRT(id,...)` | `cmd.ReleaseTemporaryRT(id)` | CommandBuffer/frame-pass owner. |
| `RenderTexture.GetTemporary(...)` | `RenderTexture.ReleaseTemporary(rt)` | C# caller giữ RT instance tạm. |
| `new RenderTexture(...)` + `Create()` | `rt.Release(); Destroy(rt)` khi owner kết thúc | Camera/service quản lý RT dài hạn. |
| Render Texture asset trong Project | Unity asset lifecycle; không tự Destroy asset do camera đang dùng | Project/VCS/Asset system. |
| `RTHandle` của SRP Core | `rtHandle.Release()` theo ownership | SRP allocator/manager. |

**Không** dùng `cmd.ReleaseTemporaryRT` để release một RenderTexture được tạo bằng `new RenderTexture`; API phải khớp **cách cấp phát**. Đừng thả temporary RT **trước lệnh Blit/Draw** cuối đang cần resource. Trong thử nghiệm, đo số active RT và RenderTexture memory ở sau hàng trăm lần chuyển Scene/camera, tránh leak theo số frame.

### 15.4. Tối ưu trước khi release thật

- Chỉ dùng RT trung gian khi có **bước xử lý thực sự cần dữ liệu color** sau rendering.
- Chọn độ phân giải theo target (ví dụ UI preview có thể 512×512, không cần 1920×1080).
- Nếu render không cần depth (full-screen image post), target color có thể không cần depth attachment.
- Dùng format HDR khi cần range màu HDR, không ép ARGB32 cho mọi hệ.
- Kiểm MSAA resolve, sRGB/Linear, GPU bandwidth, CPU allocations và backbuffer compositing ở Player build.
- Cân nhắc RenderGraph/RTHandle khi pipeline lớn có nhiều passes và dynamic resolutions; mục tiêu bài này là **nắm nguyên lý bind+clear**, không xây cả render graph.

## 16. Xác minh bằng Frame Debugger, Profiler và GPU capture

### 16.1. Một lượt test có thể tái hiện

1. Mở Scene `ClearLab.unity`, chỉ bật Main Camera, Pipeline Asset direct CameraTarget.
2. Đặt background `(0.08, 0.12, 0.22)`, Cube Near xanh, Cube Far vàng.
3. Nhấn Play, mở **Window > Analysis > Frame Debugger**, bật capture. Nếu cần, tắt Editor Scene View phức tạp để khỏi lẫn camera.
4. Tìm sự kiện **ClearLab Bind And Clear** và các thao tác **SetRenderTarget/Clear** trước **DrawRenderers**. Xác nhận target là `CameraTarget` hoặc RT tạm nếu chọn offscreen.
5. Xem từng draw event, render queue, shader pass tag, culling và target attachments. Chụp event/ảnh trung gian làm bằng chứng.
6. Tắt clearDepth (không clear color) khi có base depth hợp lệ và xem geometry bị occlusion khác. Bật lại để đối chiếu.
7. Bật **Use Temporary Target** với một Camera, kiểm có **temporary RT allocation → clear → draw → blit → release**, không có missing/free-before-use.
8. Build **Development Player** lên thiết bị đích; với Frame Debugger/GPU capture hỗ trợ theo platform, xác minh output và đo GPU timeline/bandwidth.

### 16.2. RenderDoc và GPU Frame Capture

RenderDoc hoặc công cụ native (PIX/Xcode GPU Capture/Android GPU Inspector) có thể hiển thị **render passes, attachment load/store, clear values, depth format, draw calls, resource lifetimes** rõ hơn Unity Frame Debugger. Hãy kiểm công cụ/driver phù hợp backend và chính sách platform; không khẳng định RenderDoc hỗ trợ mọi thiết bị Apple/XR hoặc console.

**Bằng chứng nên lưu cho mỗi ca:**

```text
Unity Editor: 6000.x
SRP Asset: ClearLabPipelineAsset (direct / temporary)
Camera: Main / Overlay
Clear policy: color=?, depth=?
Render target: CameraTarget / TempRT name
Color format: ARGB32 (example)
Depth requested: 24 bits
GPU graphics API: DX11 / Vulkan / Metal / GLES...
Frame capture: Bind -> Clear -> Draw -> [Blit] -> Submit
Observed output: screenshot + target/depth states
Profiler: frame time + GC Alloc + GPU duration
```

Không đặt nhãn **PASS** chỉ vì Game View có một màu nền; phải chứng minh **geometry và depth** vẫn đúng khi hai vật thể chồng nhau.

### 16.3. Câu hỏi khi ảnh cuối sai

- **Màu nền sai:** clear có chạy? đang bind đích khác? camera nào vẽ sau? color space/gamma? post-process/UI phủ?
- **Mất geometry:** shader `LightMode` không đúng, culling/layer, depth clear sai, ZTest, near/far clip, có `Submit`?
- **Còn ảnh cũ:** camera bỏ clear nhưng target có previous frame; xem load actions/submit/swap chain.
- **RenderTexture đen:** không phải CameraTarget được dùng? đã Blit hay chưa? RT được release trước khi đọc? format unsupported?
- **Chỉ một OS/GPU lỗi:** reversed-Z, MSAA, load/store invalid, sRGB state, graphics API khác.
- **Profiler không thấy clear event:** backend tối ưu clear bằng load action; phải xem state/pass record thay vì chờ một draw call tên “Clear”.

## 17. Ma trận kiểm thử chấp nhận

Các tình huống **độc lập**, bắt đầu từ Scene/asset settings đã xác định và ghi lại mode direct/offscreen. Không lấy trạng thái depth/RT sót của ca trước làm baseline của ca sau.

| ID | Setup | Kỳ vọng |
| --- | --- | --- |
| **C01** | Main Camera SolidColor, direct target. | CameraTarget có màu nền, depth clear, Cube Near che Far. |
| **C02** | Main Camera Skybox, có RenderSettings.skybox. | Clear depth; `DrawSkybox` vẽ nền; cube vẫn có depth. |
| **C03** | Camera Skybox nhưng không có Skybox material. | Fallback clear color, không để nền rác. |
| **C04** | Overlay Camera Depth-only, sau base camera. | Giữ color của base, clear depth, overlay geometry được vẽ. |
| **C05** | Overlay Camera Nothing, cùng target đã có depth. | Có thể giữ occlusion của base; xác minh điều kiện load. |
| **C06** | Camera đầu tiên đặt Nothing trên target mới. | **Không chấp nhận** làm output xác định; phải đổi policy/khởi tạo. |
| **C07** | Clear color true, depth false, depth cũ valid. | Nền thay nhưng vật thể mới có thể bị occluded bởi z cũ. |
| **C08** | Clear depth true, color false, color cũ valid. | Không mất màu nền; đối tượng mới không bị depth cũ chặn. |
| **C09** | Cả color và depth clear false, valid prior target. | Giữ nội dung cũ; không được dùng với temporary uninitialized. |
| **C10** | Đổi thứ tự ExecuteCommandBuffer sau DrawRenderers. | Thử âm tính: geometry có thể bị clear mất; fix order. |
| **C11** | Không gọi `context.Submit`. | Render output không được đảm bảo thực thi; fix submit. |
| **C12** | Shader LightMode khác `ClearLabUnlit`. | Không thấy Cube; kiểm pass filter. |
| **C13** | Sai Camera culling mask / clip planes. | Cube không vào CullingResults; clear vẫn thấy. |
| **C14** | Offscreen mode với 1 camera. | Temp RT color/depth → clear → draw → blit → release đúng. |
| **C15** | Offscreen mode với nhiều cameras. | Xác nhận hạn chế Blit toàn màn; không đánh dấu overlay PASS. |
| **C16** | Camera.targetTexture là RenderTexture asset. | Render được vào camera target texture theo pipeline path. |
| **C17** | Bind color RT và depth RT khác kích thước. | Test phát hiện không tương thích; không publish. |
| **C18** | Bind color-only RT rồi kỳ vọng Z-test. | Bài xác định thiếu depth attachment; sửa bind/depth format. |
| **C19** | Reversed-Z backend. | Clear farDepth đúng; near geometry che far. |
| **C20** | Device dùng conventional-Z. | Clear farDepth đúng; không bê 0 cho mọi backend. |
| **C21** | Test Clear depth và stencil với attachment có stencil. | Stencil reset theo cờ đã chọn; không ghi giả vào RT không stencil. |
| **C22** | Bật 4× MSAA nhưng code temp vẫn 1×. | Test phát hiện pipeline không kế thừa MSAA tự động; không tuyên bố parity. |
| **C23** | Dùng color Load ở mobile khi không có prior contents. | Không chấp nhận undefined output; dùng DontCare+Clear/overwrite. |
| **C24** | Capture DX/Vulkan/Metal/GLES theo target. | Color/depth conventions và format đúng trên Player build. |
| **C25** | Tăng/giảm window resolution. | Temp width/height khớp camera hiện tại, không giữ stale size. |
| **C26** | Render 1.000 frames với offscreen RT. | Không tăng RT sống/managed allocations theo frame vì thiếu release. |
| **C27** | HDR/Linear color space. | Màu background/Blit được kiểm sRGB/color conversion, không assume gamma. |
| **C28** | Thêm UI/transparent geometry. | Không coi opaque sample là triển khai blending/UI đầy đủ; cần pass shader hỗ trợ. |
| **C29** | 2 camera cùng target nhưng render order đảo. | Có thể mất base/overlay; phải điều phối camera order rõ. |
| **C30** | Camera Preview/SceneView trong Editor. | Pipeline không bỏ sót camera ngoài GameView; không nhầm test chính. |

### 17.1. Bảng kết quả mẫu

Dữ kiện **minh họa**, chưa đo bằng công cụ:

| Lượt | Target | Clear color | Clear depth | Có geometry | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| T1 | CameraTarget | true | true | Có | Base độc lập. |
| T2 | CameraTarget, sau T1 | false | true | Có | Overlay Depth-only. |
| T3 | Temporary ARGB32+24 | true | true | Có | Phải Blit ra CameraTarget. |
| T4 | Temporary vừa cấp | false | false | Không xác định | **Sai tiền đề** vì chưa init. |

Lưu ảnh Frame Debugger và điều kiện Camera/asset bên cạnh bảng, không dùng những ô này như dữ liệu benchmark GPU của dự án.

## 18. Troubleshooting: từ triệu chứng tới đúng attachment

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/sửa |
| --- | --- | --- |
| Game View đen sau khi chọn SRP Asset. | Pipeline không clear/draw, chưa tạo shader/material đúng. | Kiểm Asset/Quality override, Console, Frame Debugger, ShaderTagId. |
| Nền đúng nhưng Cube biến mất. | LightMode không khớp, layer bị cull, shader không compile. | Material `ClearLab/UnlitColor`, CullingResults, Console shader errors. |
| Cube Far che Cube Near. | Depth attachment không bind, ZTest/clear depth sai, depth convention. | Capture attachment + farDepth + ZTest + near/far orientation. |
| Camera phụ xóa mất cảnh chính. | ClearColor vẫn true, hoặc offscreen Blit phủ toàn target. | Direct target + Depth-only overlay và render order. |
| Camera phụ không hiện vật thể dù không clear color. | Giữ depth cũ che overlay (Nothing thay Depth). | Clear depth với color preserved. |
| Giữ color nhưng thấy pixel rác. | Load khi previous target chưa được định nghĩa. | Base camera khởi tạo trước, DontCare+Clear khi first-use. |
| Bật Skybox nhưng chỉ nền phẳng. | Chưa DrawSkybox hoặc global Skybox null. | Kiểm camera.clearFlags, RenderSettings.skybox và per-camera Skybox. |
| Scene View khác Game View. | Camera list và camera types khác; target setup/quality override. | Log/capture camera name/type trong Debug Build. |
| Camera.targetTexture không có hình. | Vẽ nhầm backbuffer hoặc không có target binding đúng. | `BuiltinRenderTextureType.CameraTarget`, kiểm RT assignment. |
| RenderTexture tạm màu đen. | Quên Blit, release sớm, rẽ nhánh trước draw. | Trace Acquire→Bind→Clear→Draw→Blit→Release. |
| RenderTexture tạm vẫn sống sau Scene unload. | `GetTemporaryRT` thiếu `ReleaseTemporaryRT` hoặc persistent RT thiếu Destroy. | Profiler/Memory Profiler, kiểm owner. |
| GPU frame time tăng rõ khi dùng offscreen. | Thêm buffer, write/read/Blit, bandwidth. | A/B direct vs offscreen trên cùng thiết bị/Scene. |
| Một GPU có z-fighting/đảo độ sâu. | Reversed-Z mismatch, projection hoặc depth precision. | `usesReversedZBuffer`, graphics API capture. |
| Màu sai ở Linear project. | sRGBWrite/format/Blit color conversion không đúng. | Kiểm Linear/Gamma, target format và `GL.sRGBWrite`/shader. |
| Hình bị nhòe trong offscreen. | Bilinear filter, resolution mismatch, extra Blit. | Kiểm filter/RT dimensions và camera rect. |
| Tăng MSAA không thấy khác ở offscreen. | GetTemporaryRT sample count mặc định 1, chưa resolve. | Dùng RenderTextureDescriptor phù hợp, đo resolve. |
| Split-screen bị camera thứ hai ghi đè. | Blit full-screen, viewport/scissor chưa làm. | Implement camera target regions và pass compositor riêng. |
| Xóa color-only mà cube bị “thủng”. | Depth cũ vẫn còn, Z-test loại draws. | Thêm clearDepth nếu muốn reset, hoặc dùng depth đúng để preserve. |
| “Clear” biến thành draw call lạ trong GPU capture. | Backend tối ưu clear/load store theo render pass. | Kiểm attachment loadOp/clearValue, không suy từ tên sự kiện. |
| Editor chạy, Android khác hình. | Tile GPU load/store, format unsupported, sRGB/MSAA. | Capture Player trên device, test load validity. |
| Warning API obsolete ở Unity mới. | DrawRenderers legacy path, các API phiên bản thay đổi. | Kiểm Unity docs/packages, migrate renderer lists/RenderGraph nếu cần. |
| C# CommandBuffer bị dùng lại sai lúc. | Pool.Release quá sớm trước Execute, hoặc Clear không đúng thứ tự. | Theo dõi Execute→Clear→Release và Submit. |

## 19. Bài tập tự kiểm tra và đáp án

### Bài 1 — Chọn đích vẽ

Một Camera chỉ có nhiệm vụ vẽ Game View. Nên bind `BuiltinRenderTextureType.CameraTarget` hay tạo RenderTexture tạm bắt buộc? Khi nào mới cần offscreen RT?

### Bài 2 — Color-only

Bạn vừa có Base Camera vẽ Scene và depth hợp lệ. Camera kế tiếp **clear color=true, clear depth=false**. Điều gì có thể xảy ra với vật thể của Camera kế tiếp?

### Bài 3 — Depth-only

Bạn muốn vẽ icon 3D bên trên cảnh chính, nhưng không muốn mất màu nền. Với same target và base đã render, chọn flags nào? Tại sao?

### Bài 4 — Sai thứ tự

Đoạn code gọi `context.DrawRenderers` trước `ExecuteCommandBuffer(cmd)` trong khi buffer chứa SetRenderTarget + ClearRenderTarget. Có nguy cơ gì dù `Submit` vẫn được gọi?

### Bài 5 — Clear nhưng không Submit

Bạn gọi `cmd.ClearRenderTarget` và `context.ExecuteCommandBuffer`, sau đó quên `context.Submit()`. Có thể coi frame đã hoàn chỉnh không?

### Bài 6 — RT tạm không clear

Bạn vừa `GetTemporaryRT` được một RT mới và đặt `ClearColor=false, ClearDepth=false` vì “trông vẫn có ảnh frame trước”. Điều gì sai?

### Bài 7 — Độ sâu trên reversed Z

Trên backend `SystemInfo.usesReversedZBuffer=true`, near≈1 và far≈0. Giá trị clear depth tường minh để mô tả far nên dùng bao nhiêu, với giả định depth convention này?

### Bài 8 — Dung lượng

RGBA8 color 1920×1080 và depth/stencil giả định 32 bpp, 1× MSAA. Tính tổng dung lượng lý thuyết của hai attachments, không gồm resolve/caches. Nếu giả định raw 4× samples, kích thước ra sao?

### Bài 9 — Overlay bị ghi đè khi Blit

Main Camera vẽ vào backbuffer, Overlay Camera dùng offscreen RT và cuối pass `Blit` cả texture ra CameraTarget. Vì sao cảnh chính có thể biến mất dù Overlay Camera `ClearFlags=Depth`?

### Bài 10 — Khi nào dùng Load?

Một pass sẽ clear toàn bộ color/depth của temporary RT rồi vẽ Scene. Nên chọn `Load` hay `DontCare` cho previous contents? Nếu pass sau muốn tiếp tục đọc depth, store action của depth nên thế nào?

### Tự đối chiếu

1. **Bài 1:** `CameraTarget` là đủ cho vẽ thẳng. Offscreen RT cần khi thật sự có post-processing, portal/minimap, multiple passes hoặc texture consumer khác.
2. **Bài 2:** Nền đổi nhưng **z-buffer cũ còn**, geometry mới có thể bị depth test che, dẫn tới lỗ/mất vật thể.
3. **Bài 3:** `clearDepth=true, clearColor=false`, color `Load`, depth clear, rồi draw overlay; chỉ an toàn khi base đã có màu và same target.
4. **Bài 4:** Lệnh Clear schedule **sau** draw sẽ xóa geometry đã vẽ hoặc đổi target sai; Execute trước DrawRenderers.
5. **Bài 5:** **Không.** `ExecuteCommandBuffer` schedule, `Submit` mới gửi chuỗi lệnh tới backend.
6. **Bài 6:** Nội dung của RT vừa cấp **không được xác định**, có thể là data cũ trong memory pool; phải clear hoặc overwrite đầy đủ trước khi đọc.
7. **Bài 7:** `0f` cho far trong reversed Z; conventional Z far thường `1f`. Phải kiểm cùng depth testing/projection convention.
8. **Bài 8:** `1920×1080×(4+4)=16.588.800 bytes ≈15,82 MiB`. Raw 4× khoảng **63,28 MiB** (trước resolve/optimization).
9. **Bài 9:** RT tạm của Overlay được clear toàn bộ rồi Blit **full-screen**, ghi đè color base. Cần compositing có vùng/mask hoặc direct CameraTarget Depth-only.
10. **Bài 10:** `DontCare` cho attachments sắp clear/overwrite hoàn toàn. Nếu pass sau cần depth, `Store` depth; không đặt `DontCare` khi vẫn định đọc depth về sau.

## 20. Checklist cuối bài và tài liệu Unity

### 20.1. Checklist cấu hình và thực nghiệm

- [ ] Project dùng đúng **custom RenderPipelineAsset**; Graphics và Quality settings không override bằng SRP khác.
- [ ] Chạy trên Unity 6/API phù hợp: `RenderPipeline.Render(ScriptableRenderContext, List<Camera>)` và `CreatePipeline()`.
- [ ] Có shader unlit với `LightMode = ClearLabUnlit` khớp `ShaderTagId`, Material đúng trên Cube.
- [ ] Camera culling parameters hợp lệ, `context.Cull` và `SetupCameraProperties` chạy cho mỗi Camera.
- [ ] `CommandBuffer.SetRenderTarget` bind rõ CameraTarget hoặc RT tạm trước mọi Clear/Draw.
- [ ] `ClearRenderTarget` chọn **clearColor và clearDepth riêng**, truyền farDepth tương thích graphics backend.
- [ ] Cần giữ color thì **color Load + không clear color**; cần depth sạch thì **clear depth**.
- [ ] RT mới được clear/overwrite đầy đủ; không `Load` nội dung chưa khởi tạo.
- [ ] Lệnh SetRenderTarget/Clear được `ExecuteCommandBuffer` **trước** `DrawRenderers/DrawSkybox`.
- [ ] Có `context.Submit()` sau scheduling và không nhầm `cmd.Clear()` với `ClearRenderTarget`.
- [ ] `CommandBufferPool.Get/Release` cân bằng, không release trước Execute hoặc bỏ quên trên path error.
- [ ] `GetTemporaryRT/ReleaseTemporaryRT` cân bằng; RT không release trước Blit/draw cuối cùng.
- [ ] Direct CameraTarget và Offscreen RT được test **riêng**, không dùng Blit toàn màn rồi cho là overlay đúng.
- [ ] Chọn policy đúng cho **SolidColor/Skybox/Depth/Nothing**, có fallback khi Skybox không tồn tại.
- [ ] Hai camera dùng same target và **render order** được kiểm; overlay giữ màu nền, không lấy undefined contents.
- [ ] Đã so color+depth trên cùng RT với **separate color/depth attachments** và kiểm format/size/MSAA tương thích.
- [ ] Có test `targetTexture`, viewport/scissor, depth ZTest và shader pass visibility.
- [ ] Bật Frame Debugger để chứng minh Bind/Clear/Draw/Blit/Release đúng order; GPU capture khi cần xác minh load/store.
- [ ] Đã kiểm reversed Z, color space sRGB/Linear, graphics APIs và MSAA trên **thiết bị đích**.
- [ ] Đã ước tính memory RT và đo thực tế với Unity Profiler/GPU profiler, không chỉ dựa FPS Editor.
- [ ] Khi mở rộng pipeline, dùng render-pass/RenderGraph/RTHandle phù hợp, không tạo thêm RT/blit vô điều kiện.
- [ ] Không coi tài liệu demo là đã được biên dịch/kiểm chứng trên mọi target; cần test Scene/Player build thực.

### 20.2. Tài liệu chính thức

- [Unity 6 — Creating a simple render loop](https://docs.unity.cn/6000.0/Documentation/Manual/srp-creating-simple-render-loop.html): SRP Asset, clear, cull, draw và submit; shader với LightMode.
- [Unity — Scheduling and executing commands in SRP](https://docs.unity3d.com/es/current/Manual/srp-using-scriptable-render-context.html): `ExecuteCommandBuffer`, `Submit`, thứ tự lệnh.
- [Unity 6 — RenderPipeline.Render](https://docs.unity3d.com/ja/6000.0/ScriptReference/Rendering.RenderPipeline.Render.html): overload `List<Camera>` trong Unity 6.
- [Unity 6 — RenderPipelineAsset.CreatePipeline](https://docs.unity.cn/6000.6/Documentation/ScriptReference/Rendering.RenderPipelineAsset.CreatePipeline.html): tạo instance của custom SRP.
- [Unity 6 — CommandBuffer.SetRenderTarget](https://docs.unity.cn/6000.6/Documentation/ScriptReference/Rendering.CommandBuffer.SetRenderTarget.html): overload target, color/depth và load/store.
- [Unity 6 — CommandBuffer.ClearRenderTarget](https://docs.unity.cn/6000.3/Documentation/ScriptReference/Rendering.CommandBuffer.ClearRenderTarget.html): clear color/depth/stencil và clear values.
- [Unity 6 — CommandBuffer.GetTemporaryRT](https://docs.unity.cn/6000.0/Documentation/ScriptReference/Rendering.CommandBuffer.GetTemporaryRT.html): temporary RT và release.
- [Unity 6 — BuiltinRenderTextureType.CameraTarget](https://docs.unity.cn/6000.0/Documentation/ScriptReference/Rendering.BuiltinRenderTextureType.CameraTarget.html): camera's final target.
- [Unity 6 — ScriptableRenderContext.ExecuteCommandBuffer](https://docs.unity3d.com/ja/6000.0/ScriptReference/Rendering.ScriptableRenderContext.ExecuteCommandBuffer.html): command scheduling trước DrawRenderers.
- [Unity 6 — Camera.clearFlags](https://docs.unity.cn/6000.0/Documentation/ScriptReference/Camera-clearFlags.html): Skybox, SolidColor, Depth, Nothing.
- [Unity 6 — SystemInfo.usesReversedZBuffer](https://docs.unity.cn/6000.0/Documentation/ScriptReference/SystemInfo-usesReversedZBuffer.html): reversed-Z depth convention.
- [Unity 6.7 — HLSL platform differences](https://docs.unity.com/en-us/engine/6000.7/manual/materials-and-shaders/shaders/writing-custom/shader-writing/sl/writing-shader-writing-shader-programs-hlsl/sl-platform-differences): reversed Z, API-specific depth/color differences.
- [Unity — RenderTexture Memory](https://docs.unity3d.com/Manual/class-RenderTexture.html): RT configuration, formats, depth.
- [Unity — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): step through frame rendering events.
- [Unity — Profiler overview](https://docs.unity3d.com/Manual/Profiler.html): CPU/GPU frame timing và memory.

**Ghi nhớ:** `SetRenderTarget` xác định **color/depth attachments**, `ClearRenderTarget` reset **đúng những attachments được yêu cầu**, `ExecuteCommandBuffer` chèn lệnh vào **đúng vị trí của render context**, còn `Submit` thực thi lịch trình đó. **Depth-only** giữ màu nhưng bỏ z cũ để vẽ overlay; **Color-only** đổi nền nhưng vẫn chịu z cũ. Temporary RT phải **clear/overwrite trước khi đọc** và **release sau khi dùng xong**.

Trong **GAME_UNITY**, luồng kiểm chứng đúng là **chọn CameraTarget hoặc RT tạm → quyết định load/store → bind → clear color/depth → ExecuteCommandBuffer → cull/draw → Blit nếu offscreen → Release temporary targets → Submit → xem Frame Debugger và GPU capture trên thiết bị đích**. Khi chứng minh được cả **đích vẽ, thứ tự lệnh và ảnh hưởng độc lập của color/depth**, bạn mới có nền tảng chắc chắn để phát triển custom SRP nhiều pass mà không gây nền rác, vật thể biến mất hoặc lãng phí GPU memory.




