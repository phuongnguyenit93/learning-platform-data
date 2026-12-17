# Lấy thông số culling của từng camera và kiểm tra vật thể bị loại khỏi vùng nhìn

> **Chương:** Tự viết render pipeline  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, viết hành vi C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **culling** trong Scriptable Render Pipeline (SRP) và phân biệt **frustum culling, layer filtering, occlusion culling, LOD** với giai đoạn thực sự phát lệnh vẽ.
2. Lấy **`ScriptableCullingParameters` của từng Camera** bằng `Camera.TryGetCullingParameters`, gọi `ScriptableRenderContext.Cull(ref ...)` và dùng `CullingResults` **đúng camera**.
3. Tổ chức một vòng render tối giản để minh họa thứ tự cull → setup camera → clear → opaque → skybox → transparent → submit.
4. Chẩn đoán vì sao một `Renderer` không xuất hiện: camera mask, near/far clip, góc nhìn, bounds, trạng thái GameObject, render queue, shader pass hay shadow pass.
5. Tạo phép kiểm tra **world-space bounds với frustum của từng camera**, biết rằng kết quả này chỉ là **công cụ dự đoán gần đúng**, không phải danh sách renderer đã được Unity cull thực sự.
6. Thiết kế ca kiểm thử với hai camera, layer khác nhau và các đối tượng ở trong/ngoài vùng nhìn; đọc kết quả bằng Frame Debugger, Scene view và Profiler.
7. Tránh làm culling sai khi có **camera stack, XR/stereo, custom projection matrix, reflection camera hoặc nhiều passes**, đồng thời ghi kết quả đo trên thiết bị đích.

## 1. Culling diễn ra ở đâu trong vòng render?

Với một scene có hàng nghìn GameObject, không nên gửi mọi mesh của mọi object đến GPU trong mỗi frame. **Culling** là bước xác định tập dữ liệu **có khả năng cần vẽ** cho một camera/pass theo điều kiện nhìn thấy. Ví dụ một vật thể nằm hoàn toàn sau camera hoặc ngoài góc nhìn không cần được render trong color pass của camera đó.

```mermaid
flowchart TD
    A[Camera: view, projection, culling mask] --> B[TryGetCullingParameters]
    B --> C[Điều chỉnh tham số culling khi cần]
    C --> D[ScriptableRenderContext.Cull]
    D --> E[CullingResults cho camera đang xử lý]
    E --> F[DrawRenderers / RendererList theo shader pass, queue, layer]
    F --> G[GPU: depth/stencil, rasterization, pixel shading]
    G --> H[Output render target]
```

**Culling không đồng nghĩa với “có draw call”:** sau `Cull`, một đối tượng vẫn có thể không được vẽ vì không có shader pass được pipeline yêu cầu, bị bộ lọc `FilteringSettings` loại, nằm trong render queue khác, bị che bởi depth/stencil hoặc do pass không được chạy.

| Khái niệm | Câu hỏi cần trả lời | Thời điểm / điều kiện |
| --- | --- | --- |
| **Frustum culling** | Bounds có giao với khối nhìn của camera không? | Thường ở phía CPU khi chuẩn bị tập có thể nhìn thấy. |
| **Layer culling** | Layer của object có nằm trong `Camera.cullingMask` không? | Là một phần điều kiện đầu vào và/hoặc filtering, khác với render layer của vật liệu/đèn. |
| **Occlusion culling** | Vật thể có bị hình học khác che kín theo hệ occlusion hay không? | Tùy cấu hình/khả năng của pipeline và cảnh; không phải mọi custom SRP tự có đầy đủ cơ chế. |
| **LOD** | Nên dùng mesh/representation nào ở khoảng cách đang thấy? | `LODGroup` có thể chọn LOD hoặc cull ở ngưỡng cuối; không phải phép thử chỉ theo near/far. |
| **Shadow culling** | Vật nào có thể ảnh hưởng tới bóng đổ của light/pass? | Có thể cần vật thể không nhìn thấy trực tiếp từ camera chính. |
| **GPU depth/overdraw** | Pixel của vật có thực sự ghi ra render target không? | Sau draw submission; không thể suy hoàn toàn từ frustum culling. |

### Một object có thể thấy ở camera này nhưng không thấy ở camera kia

Giả sử game có `MainCamera` nhìn từ phía trước và `MapCamera` nhìn toàn cảnh ở góc khác. Cùng một `Renderer` có thể nằm trong frustum của camera bản đồ nhưng nằm ngoài frustum camera chính. Nếu hai camera có `cullingMask` khác nhau, khác biệt càng rõ. Vì vậy:

- **Mỗi camera cần bộ tham số culling riêng**, trừ trường hợp tối ưu chia sẻ đã được chứng minh tương đương tuyệt đối về view/projection/mask và các điều kiện.
- Không mang `CullingResults` của camera thứ nhất dùng mặc định cho camera thứ hai chỉ vì hai camera cùng render một scene.
- Khi so số liệu, ghi rõ **camera name, camera type, layer mask, near/far, target texture, pass**; không đo một camera rồi suy cho toàn bộ frame.

## 2. Các đầu vào của `ScriptableCullingParameters`

API quan trọng trong một custom Scriptable Render Pipeline là:

```csharp
if (!camera.TryGetCullingParameters(
        out ScriptableCullingParameters parameters))
{
    // Không lấy được tham số phù hợp cho camera này:
    // bỏ qua render camera hoặc ghi cảnh báo có kiểm soát.
    return;
}

// Chỉ sửa các trường mà pipeline có trách nhiệm quản lý.
parameters.shadowDistance = Mathf.Min(
    shadowDistance, camera.farClipPlane);

CullingResults results = context.Cull(ref parameters);
```

Đây là **đoạn minh họa trong hàm** đã có `camera`, `context` và `shadowDistance`. Khi gọi `TryGetCullingParameters`, Unity xây các thông số từ camera hiện hành. Một số thuộc tính quan trọng:

| Nguồn / thông số | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `Camera.transform` | Vị trí/hướng nhìn tạo view matrix. | Di chuyển camera làm vùng nhìn thay đổi ở lần culling tiếp theo. |
| `fieldOfView` / `orthographicSize` / `aspect` | Kích thước góc nhìn phối cảnh hoặc orthographic. | Camera UI và camera 3D có thể cần culling khác nhau. |
| `nearClipPlane`, `farClipPlane` | Hai mặt phẳng trước/sau vùng nhìn. | Bounds hoàn toàn trước near hoặc sau far thường bị loại khỏi color view. |
| `Camera.cullingMask` | Bitmask của GameObject layers được camera xét. | Khác với `Renderer.renderingLayerMask` trong cơ chế lighting/render-layer. |
| `ScriptableCullingParameters.cullingMatrix` | Ma trận dùng để kiểm tra vùng nhìn. | Không tự sửa tùy tiện nếu camera có custom projection hoặc XR. |
| `shadowDistance` | Giới hạn khoảng cách xét shadow theo thiết kế pipeline. | Tác động shadow casters; không nên coi đây là `farClipPlane` của color pass. |
| Các tùy chọn culling khác | Các option liên quan tới occlusion, LOD, shadow, lights tùy engine. | Chỉ bật/tắt có chủ đích, kiểm tra API đúng Unity version. |

**Đừng tự dựng lại `ScriptableCullingParameters` từ một ma trận 4×4 nếu không cần.** `Camera.TryGetCullingParameters` còn xử lý các trạng thái camera/engine mà ví dụ đơn giản dễ bỏ quên: chế độ projection, camera đặc biệt, stereo và các tham số culling khác.

### Khi `TryGetCullingParameters` trả `false`

Nếu không thu được tham số culling hợp lệ, **đừng gọi `Cull` trên struct chưa được khởi tạo như thể đó là một camera khác**. Trong custom SRP, thường bỏ qua camera đó và ghi log theo cấu hình debug. Lỗi có thể liên quan loại camera, trạng thái render hoặc những điều kiện không được pipeline hiện tại hỗ trợ; cần đối chiếu Console và API ở Unity version của dự án.

### Không chỉnh `cullingMask` bằng cách xóa thông tin của camera

Thông thường hãy giữ nguyên `cullingMask` mà Unity thu từ camera. Nếu pipeline có logic loại một tập layer cho một pass đặc biệt, hãy **ghi rõ** đang lọc ở đầu vào culling hay chỉ ở bước `FilteringSettings`. Hai nơi này không đồng nghĩa:

- Lọc sớm có thể tiết kiệm một phần công việc nhưng làm `CullingResults` **không chứa** đối tượng bị loại khỏi đầu vào.
- Chỉ lọc khi draw có thể giữ một tập culling rộng hơn để dùng lại cho pass khác, nhưng phải bảo đảm bộ lọc nhất quán với nội dung pass.

Đối với hai camera nhìn khác nhau, trước hết hãy làm **đúng** theo camera, rồi mới cân nhắc tối ưu.

## 3. Mẫu custom SRP: lấy culling cho từng camera trước khi draw

Ví dụ dưới đây dành cho **pipeline học tập** dùng đường thực thi SRP truyền thống (`ScriptableRenderContext.DrawRenderers`). Trong các phiên bản Unity mới hơn, API cũ có thể được đánh dấu deprecated và các hệ **RendererList/RenderGraph** được khuyến nghị. Hãy kiểm tra chữ ký `Render` và API drawing theo **Unity version của project** khi triển khai thực tế; ví dụ không có mục tiêu thay thế URP/HDRP.

### `CameraCullingPipelineAsset.cs`

Tạo ScriptableObject đại diện cho cấu hình của custom pipeline:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

[CreateAssetMenu(
    menuName = "Rendering/Lesson Camera Culling Pipeline")]
public sealed class CameraCullingPipelineAsset
    : RenderPipelineAsset
{
    [SerializeField, Min(0f)]
    private float maxShadowDistance = 30f;

    protected override RenderPipeline CreatePipeline()
    {
        return new CameraCullingPipeline(maxShadowDistance);
    }
}
```

### `CameraCullingPipeline.cs`

Điểm quan trọng là vòng `foreach`: **không có biến `CullingResults` toàn cục dùng chung cho mọi camera**.

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class CameraCullingPipeline : RenderPipeline
{
    private static readonly ShaderTagId UnlitPass =
        new ShaderTagId("SRPDefaultUnlit");

    private readonly float maxShadowDistance;

    public CameraCullingPipeline(float maxShadowDistance)
    {
        this.maxShadowDistance =
            Mathf.Max(0f, maxShadowDistance);
    }

    // Chữ ký Camera[] dùng trong nhiều bản Unity SRP.
    // Bản mới có thể khuyến nghị override với List<Camera>.
    protected override void Render(
        ScriptableRenderContext context, Camera[] cameras)
    {
        foreach (Camera camera in cameras)
        {
            if (camera != null)
                RenderCamera(context, camera);
        }
    }

    private void RenderCamera(
        ScriptableRenderContext context, Camera camera)
    {
        // (1) Xin culling parameters từ chính camera này.
        if (!camera.TryGetCullingParameters(
                out ScriptableCullingParameters parameters))
            return;

        // (2) Chỉ điều chỉnh thông số do pipeline quản lý.
        parameters.shadowDistance = Mathf.Min(
            maxShadowDistance, camera.farClipPlane);

        // (3) CullingResults này chỉ thuộc lần Cull hiện tại.
        CullingResults culling =
            context.Cull(ref parameters);

        // (4) Đặt view/projection, clear render target.
        context.SetupCameraProperties(camera);

        CommandBuffer cmd =
            CommandBufferPool.Get("Lesson Camera Clear");
        cmd.ClearRenderTarget(
            true, true, camera.backgroundColor);
        context.ExecuteCommandBuffer(cmd);
        CommandBufferPool.Release(cmd);

        // (5) Vẽ vật opaque có pass SRPDefaultUnlit.
        var sorting = new SortingSettings(camera)
        {
            criteria = SortingCriteria.CommonOpaque
        };
        var drawing =
            new DrawingSettings(UnlitPass, sorting);
        var filtering =
            new FilteringSettings(RenderQueueRange.opaque);

        context.DrawRenderers(
            culling, ref drawing, ref filtering);

        // (6) Skybox nếu camera được cấu hình phù hợp.
        context.DrawSkybox(camera);

        // (7) Vẽ vật transparent (vẫn cùng culling result).
        sorting.criteria =
            SortingCriteria.CommonTransparent;
        drawing.sortingSettings = sorting;
        filtering.renderQueueRange =
            RenderQueueRange.transparent;

        context.DrawRenderers(
            culling, ref drawing, ref filtering);

        // (8) Gửi công việc render của camera này.
        context.Submit();
    }
}
```

### Những gì pipeline trên **có** và **chưa có**

| Phần | Ví dụ làm gì? | Giới hạn |
| --- | --- | --- |
| Vòng theo camera | Lấy tham số riêng, gọi `Cull` riêng, setup view/projection riêng. | Chưa tối ưu camera stacking, reuse culling hay XR. |
| Vẽ opaque và transparent | Dùng `DrawRenderers` với hai khoảng render queue và sorting khác nhau. | Chỉ chọn shader pass `SRPDefaultUnlit`; những material không có pass đó **không hiện**. |
| Clear | Dọn cả color/depth cho mọi camera để dễ kiểm tra. | **Cố ý bỏ qua `CameraClearFlags`/camera stack**; không dùng thẳng cho overlay camera production. |
| Shadow distance | Chỉnh tham số culling shadow theo một giới hạn. | **Không triển khai shadow map, shadow passes hoặc lighting**; đặt tham số không tự tạo bóng đổ. |
| Skybox | Gọi `DrawSkybox` sau opaque. | Tùy camera, skybox material và cấu hình scene. |
| Submit | Gửi commands của camera theo ví dụ truyền thống. | Chưa có profiling markers, RenderGraph, XR stereo, camera ordering và post-processing. |

Để thấy mesh trong bài thực hành, **đừng dùng một material URP Lit/HDRP Lit rồi kết luận object bị cull nếu không vẽ được**: đây là custom pipeline và shader pass có thể không trùng. Chuẩn bị một shader unlit tối thiểu mang đúng `LightMode` hoặc dùng material đã biết có pass tương thích. Với URP/HDRP production, hãy dùng cơ chế của chính pipeline thay vì dán renderer demo vào đó.

### Shader tối thiểu để cô lập lỗi pass

Tạo shader học tập **`LessonCullingUnlit.shader`**, dùng cho các cube thử nghiệm; không có lighting, texture hoặc shadow:

```shaderlab
Shader "Lesson/CullingUnlit"
{
    SubShader
    {
        Tags { "Queue" = "Geometry" "RenderType" = "Opaque" }
        Pass
        {
            Tags { "LightMode" = "SRPDefaultUnlit" }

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

            Varyings Vert(Attributes input)
            {
                Varyings output;
                output.positionCS =
                    UnityObjectToClipPos(input.positionOS);
                return output;
            }

            float4 Frag(Varyings input) : SV_Target
            {
                return float4(0.95, 0.55, 0.18, 1.0);
            }
            ENDHLSL
        }
    }
}
```

Shader này **chỉ** dùng để chứng minh `DrawRenderers` tìm thấy một pass phù hợp. Nó không vẽ shadow, không tô texture và không chứa cơ chế batching/instancing tùy chỉnh. Nếu shader import khác theo Unity Render Pipeline/Core API version, kiểm tra Console và chọn mẫu shader tương ứng bản Unity, **không sửa `Cull` chỉ vì shader compile thất bại**.

### Kích hoạt custom pipeline an toàn

1. Tạo `CameraCullingPipelineAsset` qua **Assets > Create > Rendering > Lesson Camera Culling Pipeline**.
2. Trong **Project Settings > Graphics**, gán Render Pipeline Asset cho project/scene thử. Kiểm tra cả **Quality Settings** nếu quality level có pipeline override; không để một URP/HDRP asset khác vô tình còn có hiệu lực.
3. Gán `Lesson/CullingUnlit` cho các mesh cần thử, mở **Game view** và Play.
4. Khi kết thúc bài, **trả project về pipeline asset ban đầu**; không commit cấu hình học tập vào project sản xuất mà chưa review.

Một custom SRP **không tự kích hoạt URP Renderer Features, HDRP lighting hoặc post-processing**. Nếu scene dùng các thành phần đó, hãy tạo project/branch nhỏ chuyên dụng để kiểm chứng culling thay vì thay pipeline của toàn game.

## 4. Công cụ kiểm tra bounds với frustum cho từng camera

`CullingResults` không có một danh sách công khai đơn giản cho phép duyệt mọi `Renderer` “đã cull” theo cách như `foreach (Renderer r in results.visibleRenderers)`; **không nên tự bịa API này**. Muốn chẩn đoán một vài đối tượng nghi vấn, có thể đo **world-space AABB** của chúng với các mặt phẳng frustum do `GeometryUtility` tính từ camera.

Đây là **công cụ dự đoán để khoanh vùng nguyên nhân**, không phải bản thay thế cho kết quả nội bộ của SRP.

### `CameraFrustumProbe.cs`

```csharp
using UnityEngine;

[ExecuteAlways]
public sealed class CameraFrustumProbe : MonoBehaviour
{
    [SerializeField] private Camera inspectedCamera;
    [SerializeField] private Renderer[] watchedRenderers;

    [ContextMenu("Inspect Renderer Bounds For This Camera")]
    public void Inspect()
    {
        Camera cam = inspectedCamera != null
            ? inspectedCamera : GetComponent<Camera>();

        if (cam == null)
        {
            Debug.LogWarning(
                "CameraFrustumProbe: chưa gán Camera.", this);
            return;
        }

        Plane[] planes =
            GeometryUtility.CalculateFrustumPlanes(cam);

        if (watchedRenderers == null)
            return;

        foreach (Renderer renderer in watchedRenderers)
        {
            if (renderer == null)
                continue;

            bool active = renderer.gameObject.activeInHierarchy;
            bool rendererEnabled =
                renderer.enabled && !renderer.forceRenderingOff;
            bool layerIncluded =
                (cam.cullingMask &
                 (1 << renderer.gameObject.layer)) != 0;
            bool intersectsFrustum =
                GeometryUtility.TestPlanesAABB(
                    planes, renderer.bounds);

            bool candidate = active && rendererEnabled &&
                layerIncluded && intersectsFrustum;

            Debug.Log(
                $"[FRUSTUM_PROBE] camera={cam.name} " +
                $"type={cam.cameraType} " +
                $"renderer={renderer.name} " +
                $"layer={LayerMask.LayerToName(renderer.gameObject.layer)} " +
                $"active={active} enabled={rendererEnabled} " +
                $"inLayer={layerIncluded} " +
                $"boundsIntersects={intersectsFrustum} " +
                $"approxCandidate={candidate}", renderer);
        }
    }
}
```

### Đọc log theo từng trường, không chỉ theo `approxCandidate`

- `active=false`: đối tượng/cha bị inactive; không liên quan tới frustum.
- `enabled=false`: `Renderer.enabled=false` hoặc `forceRenderingOff=true`; mesh có thể vẫn nằm trong vùng nhìn hình học.
- `inLayer=false`: camera không chọn layer của GameObject; object có thể thấy ở camera thứ hai có mask khác.
- `boundsIntersects=false`: AABB không giao với frustum mà `GeometryUtility` tính từ camera; thường là đối tượng nằm ngoài vùng nhìn.
- `approxCandidate=true`: **chỉ** nói bốn phép kiểm tra trên đều qua; object vẫn có thể không được vẽ do occlusion, LOD, shader pass, render queue, depth, target texture hoặc cơ chế SRP khác.

**Phương pháp có sai số:** `Renderer.bounds` là world-space AABB, thường lớn hơn mesh thật và có thể giao frustum ngay cả khi phần tam giác thực không nằm trong view. Camera có projection matrix tùy chỉnh, stereo/oblique projection, các cấu hình đặc biệt hoặc override culling matrix có thể khiến phép thử frustum từ `GeometryUtility` **không trùng** với kết quả `context.Cull`. Đây không phải cách liệt kê `CullingResults` thật. Tránh dùng `Renderer.isVisible` để khẳng định “camera A nhìn thấy renderer X” vì thuộc tính đó có thể bị tác động bởi **bất kỳ camera hoặc rendering/shadow pass liên quan** và không trả về một camera cụ thể.

## 5. Chẩn đoán: vật thể đã bị cull hay chỉ không được vẽ?

Khi một cube biến mất khỏi màn hình, cần khoanh vùng theo **chuỗi điều kiện** thay vì sửa ngẫu nhiên `camera.farClipPlane`.

```mermaid
flowchart TD
    A[Không thấy vật thể trên camera X] --> B{GameObject active và Renderer enabled?}
    B -->|Không| B1[Sửa trạng thái object/renderer]
    B -->|Có| C{Layer nằm trong camera cullingMask?}
    C -->|Không| C1[Đổi mask hoặc layer có chủ đích]
    C -->|Có| D{Bounds giao frustum của X?}
    D -->|Không| D1[Kiểm tra camera, near/far, FOV, bounds]
    D -->|Có| E{Có draw event phù hợp trong Frame Debugger?}
    E -->|Không| E1[Kiểm tra shader LightMode, queue, filtering, LOD/occlusion]
    E -->|Có| F[Kiểm tra depth/stencil, material, alpha, target và pass]
```

### Danh sách nguyên nhân theo thứ tự dễ kiểm tra

| Hiện tượng | Lớp cần kiểm tra | Phép thử nhanh |
| --- | --- | --- |
| Object không thấy ở bất kỳ camera nào | `activeInHierarchy`, `Renderer.enabled`, `forceRenderingOff`, prefab/scene load. | Bật trạng thái object, kiểm tra `MeshRenderer`/`SkinnedMeshRenderer`. |
| Object chỉ mất ở `MainCamera` | `MainCamera.cullingMask`, near/far, frustum, viewport và camera direction. | Chạy `CameraFrustumProbe` cho đúng camera. |
| AABB giao frustum nhưng không có draw | Có thể bị occlusion/LOD, thiếu shader pass, sai render queue/layer filter hoặc draw pass không chạy. | Frame Debugger: camera/pass có lệnh vẽ mesh đó không? |
| Draw event tồn tại nhưng pixel không hiện | Depth test, stencil, material alpha, blend, clip, render target, clear hoặc camera khác ghi đè. | Bật/tắt pass có kiểm soát, quan sát target và depth trong Frame Debugger. |
| Mesh không xuất hiện khi đổi URP → custom SRP | Shader URP Lit/HDRP Lit không có pass `SRPDefaultUnlit`. | Dùng `Lesson/CullingUnlit`, xác minh vẽ được trước khi chẩn đoán cull. |
| Object ở ngoài hình nhưng vẫn tốn chi phí | Shadow caster/other camera/pass, renderer bounds lớn hoặc các bước CPU khác. | Kiểm tra Frame Debugger từng camera và shadow events. |
| Scene view thấy object nhưng Game view không | Scene view dùng camera riêng với frustum/mask khác. | Đánh dấu tên camera; chỉ so những frame và pass cùng tiêu chí. |
| `Renderer.isVisible=true` dù MainCamera không thấy | Camera khác, Scene view, reflection/shadow-related visibility. | Không dùng `isVisible` thay phép thử per-camera. |
| Mesh biến mất bất thường khi anim/move | Bounds quá nhỏ hoặc chưa phản ánh mesh biến dạng; skinned mesh có culling/bounds riêng. | Kiểm tra world/local bounds, skinned renderer và thử bounds đúng. |

### Culling và filtering khác nhau ở điểm nào?

Trong ví dụ SRP ở mục 3, `context.Cull` tạo tập đầu vào theo camera. Đến lúc draw, `FilteringSettings(RenderQueueRange.opaque)` chỉ yêu cầu các vật thuộc **hàng opaque**; transparent object mặc dù đã qua culling sẽ **không được vẽ ở lượt opaque**. Pipeline cần lượt transparent riêng như ví dụ.

Ngoài render queue, `DrawingSettings` chỉ tìm shader pass có `LightMode` đã cấu hình. Do đó **“không có draw event” không đủ chứng minh frustum culling đã loại mesh**. Nếu thay material bằng shader mẫu mà object xuất hiện, nguyên nhân nhiều khả năng nằm ở **khả năng tương thích shader pass**, không phải camera.

### Shadow caster ngoài camera vẫn có thể hợp lệ

Giả sử một nhân vật đứng ngay ngoài màn hình nhưng chiếu bóng vào mặt đất trong màn hình. Color pass có thể không vẽ nhân vật; **shadow pass** theo góc nhìn light vẫn cần nhân vật làm caster. Custom pipeline trong mục 3 **chưa render shadow**, nhưng trong một SRP đầy đủ:

- Camera culling và **shadow caster culling** phục vụ mục đích khác nhau.
- Các `CullingResults`/thông tin shadow caster có thể được dùng để xây shadow maps, nhưng không suy rằng mọi object không thấy trên camera đều phải biến mất khỏi mọi pass.
- Giảm `shadowDistance` có thể thay shadow casters/chi phí, không nên dùng để sửa lỗi object ở color pass.

## 6. Thực hành hai camera: thiết kế vị trí và layer để dự đoán trước

Tạo scene **`CameraCullingLab`** trên branch/project demo custom SRP. Chọn **Game view 16:9** để các dự đoán theo góc nhìn dễ so. Đặt các cube với `Lesson/CullingUnlit`; chúng có thể dùng một material chung. Đặt layer mới **`World`** và **`Markers`** bằng Layer Inspector.

### Hai camera độc lập

| Thuộc tính | `MainCamera` (A) | `SideCamera` (B) |
| --- | --- | --- |
| Position (world) | `(0, 1, -10)` | `(12, 1, 0)` |
| Rotation | `(0, 0, 0)` → nhìn dọc **+Z** | `(0, 90, 0)` → nhìn dọc **+X** |
| Projection | Perspective, FOV **60°**, aspect **16:9** | Perspective, FOV **60°**, aspect **16:9** |
| Near / Far | **0,3 / 25** world units | **0,3 / 25** world units |
| Culling mask | Chỉ layer `World` | `World` và `Markers` |
| Target | Màn hình chính | **RenderTexture riêng** để không xóa chồng output camera A |
| Shadow | Không dùng trong shader/pipeline demo | Không dùng |

**Vì sao B cần RenderTexture riêng?** Pipeline demo **clear color/depth trước mỗi camera**. Nếu cả hai camera vẽ vào cùng màn hình, camera vẽ sau có thể xóa kết quả camera trước, làm người học nhầm **clear/target overwrite** với culling. Hãy xem RenderTexture B qua Inspector hoặc công cụ quan sát render target; không giả định nó tự hiển thị bằng UI của custom SRP mẫu.

### Những vật thể cần tạo

Các cube dùng scale `(1,1,1)` trừ khi ghi khác. Renderer của tất cả vật demo ban đầu bật; `GameObject.activeInHierarchy = true` ngoại trừ ca kiểm tra trạng thái.

| Tên | Layer | Vị trí world | Dự đoán từ A | Dự đoán từ B |
| --- | --- | --- | --- | --- |
| `FrontCube` | `World` | `(0, 1, 0)` | **Trong view**, draw. | **Ngoài view** vì nằm phía sau hướng +X của B. |
| `RightCube` | `World` | `(18, 1, 0)` | **Ngoài view** theo FOV của A. | **Trong view**, draw. |
| `LayerOnlyAFrustum` | `Markers` | `(0, 1, 3)` | **Giao frustum** nhưng **bị mask loại**. | Ngoài view phía sau B. |
| `LayerVisibleB` | `Markers` | `(18, 1, 1)` | Ngoài view của A. | **Trong view**, layer được chọn. |
| `BehindA` | `World` | `(0, 1, -20)` | **Phía sau A**. | **Phía sau B**. |
| `BeyondFarA` | `World` | `(0, 1, 20)` | Ngoài **far 25** của A (khoảng cách dọc trục ≈30). | Phía sau B. |
| `NearA` | `World` | `(0, 1, -9.9)`, scale **0,1** | Nằm **trước near 0,3**, bounds không giao frustum. | Phía sau B. |
| `InactiveFront` | `World` | `(0, 1, 2)` | Ở trong frustum nhưng **inactive**. | Ngoài view phía sau B. |

Tạo `InactiveFront` bằng một cube có reference trong probe rồi đặt `SetActive(false)` hoặc bỏ dấu Active ở Inspector. Camera A có thể nhìn thấy vị trí của nó theo toán học, nhưng object bị vô hiệu hóa nên không xuất hiện trong draw.

### Cách ghi kết quả từng camera

1. Gán `CameraFrustumProbe` vào A và B. Trong mỗi probe, gán camera tương ứng và danh sách **cùng tám Renderer** để đối chiếu.
2. Trong Inspector của probe A, chạy **`Inspect Renderer Bounds For This Camera`**, ghi log `active`, `enabled`, `inLayer`, `boundsIntersects`, `approxCandidate`.
3. Lặp ở B. Ghi `camera=A/B`, `near/far/FOV`, layer masks và target của mỗi camera.
4. Dùng **Frame Debugger** xem draw events/renderer cho A và B, phân biệt draw opaque/transparent. Kiểm tra `FrontCube` có draw ở A nhưng không ở B; `RightCube` ngược lại. Nếu shader demo không có pass phù hợp, phải sửa shader trước.
5. Đổi một biến ở một lần thử: quay B nhìn `-X`, hoặc bật `Markers` ở mask A, hoặc hạ far clip A, hoặc đổi scale `NearA`. Sau mỗi thay đổi ghi lại probe và draw events.

Đừng dùng **ảnh của Scene view** thay bằng chứng Game view/target texture. Nếu chọn **camera stack hoặc nhiều renderer asset khác nhau** trong cùng test, các dự đoán trên không còn trực tiếp tương ứng pipeline demo; ghi rõ yếu tố được thêm vào.

## 7. Kiểm tra kết quả bằng Frame Debugger, không chỉ nhìn Game view

**Frame Debugger** giúp xem chuỗi sự kiện render và trạng thái ở từng event. Nếu pipeline có shader/pass và command đúng, bạn có thể xác minh mesh được submit ở camera nào, pass opaque hay transparent, render target nào và state của draw.

### Quy trình quan sát

1. Chạy scene **`CameraCullingLab`** bằng pipeline học tập đã chọn. Đảm bảo shader `Lesson/CullingUnlit` thực sự import, không bị hồng (compile error).
2. Mở **Window > Analysis > Frame Debugger**; bật công cụ và chọn frame phù hợp. Cách hiển thị/nhóm sự kiện cụ thể phụ thuộc Unity version, SRP và graphics backend.
3. Xác định các event thuộc **camera A**, theo dõi Clear → opaque draw → skybox (nếu có) → transparent. Xem `FrontCube`; `LayerOnlyAFrustum` không được draw vì camera A không chọn `Markers`.
4. Xác định các event thuộc **camera B**, hoặc target RenderTexture của B. `RightCube` và `LayerVisibleB` là ứng viên được draw; `FrontCube` ở phía sau B.
5. So với `CameraFrustumProbe`: nếu `approxCandidate=false` do **layer**, kết quả thường nhất quán với việc thiếu draw. Nếu `approxCandidate=true` mà thiếu draw, tiếp tục tìm **shader pass/render queue/occlusion/LOD**.
6. Tạm thay material của một cube bằng shader không có `LightMode=SRPDefaultUnlit`. Khi không còn draw, **đừng kết luận thay đổi shader đã sửa frustum culling**.
7. Ghi screenshot/log theo camera, target, build variant; đặt lại shader và pipeline trước khi đo hiệu năng cuối.

### “Thiếu draw event” không có nghĩa “đã bị Cull loại”

Tại tầng dữ liệu, `CullingResults` hỗ trợ sử dụng thông tin visible lights, reflection probes và các hoạt động liên quan shadow/light mapping tùy version; **không có API phổ thông cho phép đơn giản lấy tất cả `Renderer` qua một thuộc tính `visibleRenderers`**. Để biết một renderer cụ thể **được vẽ hay không**, Frame Debugger/RenderDoc và những điểm ghi log ở pipeline có ích hơn việc đoán một danh sách không được API công khai hỗ trợ.

| Kết quả công cụ | Diễn giải được | Điều **không** nên suy ra |
| --- | --- | --- |
| Probe: frustum false | World AABB không giao mặt phẳng frustum mà probe tính. | Không có shadow draw ở mọi camera/light. |
| Probe: frustum true + layer true | Có thể là ứng viên hình học của camera. | Chắc chắn `context.Cull` chọn và `DrawRenderers` vẽ. |
| Frame Debugger có draw mesh | Pipeline đã submit draw event ở pass/target đang xem. | Pixel của mesh chắc chắn hiện trong final image. |
| Frame Debugger thiếu draw mesh | Không thấy draw event của mesh trong pass/frame được quan sát. | Nguyên nhân chắc chắn do frustum culling. |
| Profiler cho CPU culling giảm | Có thể đã giảm chi phí CPU trong kịch bản đo. | GPU time cũng giảm tương ứng, hoặc culling đúng về thị giác. |

**Chẩn đoán culling phải đi cùng dữ liệu camera:** culling mask, frustum/projection, renderer bounds và pass đang xét. Nếu không có dữ kiện này, một ảnh “object biến mất” không phân biệt được culling với shader/material hoặc camera thứ hai xóa màu đè lên kết quả.

## 8. NUnit: kiểm tra hình học frustum có thể tái hiện

Tạo **`CameraFrustumGeometryTests.cs`** trong Edit Mode test assembly của project Unity. Các test tạo `Camera` tạm, kiểm tra toán hình học bằng API `GeometryUtility`, rồi hủy GameObject; **không khởi chạy SRP/Cull hoặc kiểm tra GPU draws**.

```csharp
using NUnit.Framework;
using UnityEngine;

public sealed class CameraFrustumGeometryTests
{
    private static Camera CreateCamera(
        Vector3 position, Quaternion rotation)
    {
        var go = new GameObject("Test-Camera");
        Camera camera = go.AddComponent<Camera>();
        camera.transform.SetPositionAndRotation(
            position, rotation);
        camera.orthographic = false;
        camera.fieldOfView = 60f;
        camera.aspect = 16f / 9f;
        camera.nearClipPlane = 0.3f;
        camera.farClipPlane = 25f;
        return camera;
    }

    private static bool FrustumIntersects(
        Camera camera, Vector3 center, Vector3 size)
    {
        Plane[] planes =
            GeometryUtility.CalculateFrustumPlanes(camera);
        return GeometryUtility.TestPlanesAABB(
            planes, new Bounds(center, size));
    }

    [Test]
    public void CameraA_FrontCubeInside_BehindAndFarOutside()
    {
        Camera camera = CreateCamera(
            new Vector3(0f, 1f, -10f),
            Quaternion.identity);
        try
        {
            Assert.IsTrue(FrustumIntersects(
                camera, new Vector3(0f, 1f, 0f),
                Vector3.one));

            Assert.IsFalse(FrustumIntersects(
                camera, new Vector3(0f, 1f, -20f),
                Vector3.one));

            Assert.IsFalse(FrustumIntersects(
                camera, new Vector3(0f, 1f, 20f),
                Vector3.one));

            Assert.IsFalse(FrustumIntersects(
                camera, new Vector3(0f, 1f, -9.9f),
                Vector3.one * 0.1f));
        }
        finally
        {
            Object.DestroyImmediate(camera.gameObject);
        }
    }

    [Test]
    public void CameraB_SeesRightCubeButNotFrontCube()
    {
        Camera camera = CreateCamera(
            new Vector3(12f, 1f, 0f),
            Quaternion.Euler(0f, 90f, 0f));
        try
        {
            Assert.IsTrue(FrustumIntersects(
                camera, new Vector3(18f, 1f, 0f),
                Vector3.one));

            Assert.IsFalse(FrustumIntersects(
                camera, new Vector3(0f, 1f, 0f),
                Vector3.one));
        }
        finally
        {
            Object.DestroyImmediate(camera.gameObject);
        }
    }

    [Test]
    public void LayerMaskExcludesMarkersFromCameraA()
    {
        Camera camera = CreateCamera(
            new Vector3(0f, 1f, -10f),
            Quaternion.identity);

        const int worldLayerIndex = 8;
        const int markerLayerIndex = 9;
        camera.cullingMask = 1 << worldLayerIndex;

        try
        {
            Assert.IsTrue(
                (camera.cullingMask &
                 (1 << worldLayerIndex)) != 0);
            Assert.IsFalse(
                (camera.cullingMask &
                 (1 << markerLayerIndex)) != 0);

            // Hình học vẫn giao frustum dù bị loại bởi layer.
            Assert.IsTrue(FrustumIntersects(
                camera, new Vector3(0f, 1f, 3f),
                Vector3.one));
        }
        finally
        {
            Object.DestroyImmediate(camera.gameObject);
        }
    }
}
```

**Những giới hạn của NUnit ở đây:**

- Các layer 8 và 9 chỉ là **chỉ số bit minh họa**, không yêu cầu game thật phải đặt tên `World`/`Markers` đúng ở hai slot đó. Chỉ cần chúng khác nhau và được test đúng bit.
- Test xác thực dự đoán frustum cho hai camera có projection thông thường; **không gọi `context.Cull`**, không kiểm tra `Renderer.bounds` của SkinnedMeshRenderer, không kiểm tra occlusion/LOD/shader pass.
- `Object.DestroyImmediate` phù hợp ở **Edit Mode test** để dọn object test; không dùng kiểu dọn này cho GameObject đang tham gia gameplay ở runtime.
- Sau NUnit PASS, vẫn phải chạy **Play Mode/Frame Debugger** với custom SRP thật; một lỗi render do shader pass hoặc target overwrite không được các test hình học này bắt được.

## 9. Những biến thể camera khiến phép thử đơn giản không còn đủ

### Orthographic và camera theo tỉ lệ màn hình

Với camera orthographic, `orthographicSize` quy định **nửa chiều cao vùng nhìn**, còn chiều rộng phụ thuộc aspect. Bounds có thể rời khỏi frustum vì thay đổi aspect khi xoay màn hình, mặc dù vị trí camera không đổi. Đừng dùng FOV 60° của camera perspective để tự tính width cho camera orthographic.

### XR và stereo

Trong XR, góc nhìn của **mắt trái/mắt phải** có thể khác nhau; một mắt thấy phần mesh mà mắt kia không thấy. Khi engine/package hỗ trợ stereo-aware culling, phải dùng **API và render pass tương ứng** thay vì giả định một frustum mono từ `GeometryUtility.CalculateFrustumPlanes(camera)` là đủ cho cả hai mắt. Đoạn pipeline demo không triển khai XR.

### Custom projection và oblique clipping

Camera gắn custom `projectionMatrix` (ví dụ portal/mirror/oblique near plane) có thể có frustum không còn đối xứng. Khi đổi camera projection cho rendering, culling cần **khớp ma trận thực được sử dụng**. Chỉnh `ScriptableCullingParameters.cullingMatrix` sai có thể làm mesh được vẽ ngoài vùng nhìn hoặc biến mất dù shader không lỗi. Chỉ sửa khi có bài toán cụ thể và kiểm thử các mặt phẳng.

### Camera stacking, target texture và thứ tự clear

Với nhiều camera dùng chung target, camera thứ hai có thể **clear** color/depth và che hoàn toàn kết quả camera trước. Điều này xảy ra **sau culling**, không phải culling loại mesh. Custom SRP phải tự xử lý camera ordering, stacking/overlay policy và target load/store khi xây production pipeline. URP camera stack/HDRP custom passes có pipeline-specific semantics riêng; không áp trực tiếp logic clear mọi camera như demo.

### Reflection probes, camera SceneView và camera đặc biệt

Camera dùng cho reflection/preview/SceneView có **cameraType, target và trạng thái** khác camera Game view. Một object có thể xuất hiện trong reflection probe hoặc SceneView nhưng không được camera gameplay nhìn thấy. Nếu pipeline render các camera loại này, ghi log phân biệt và xử lý theo chính sách rõ ràng; không coi `isVisible` là xác nhận camera chính nhìn thấy.

### Occlusion và LOD

- Frustum cho biết **có khả năng nằm trong vùng nhìn**, không biết mesh có bị tường che hoàn toàn hay không.
- Một custom SRP tối giản không mặc nhiên kích hoạt/điều phối đầy đủ **occlusion culling** của mọi pipeline. Để chẩn đoán, so một lượt occlusion bật/tắt **nếu pipeline hỗ trợ và scene có dữ liệu phù hợp**, giữ nguyên các điều kiện khác.
- `LODGroup` có thể chọn LOD thấp hoặc không render khi đủ xa. Đừng kết luận shader lỗi nếu vật chỉ biến mất ở một ngưỡng khoảng cách; xem LOD transitions và culling thresholds.

## 10. Đo hiệu năng culling theo camera, không gán nhầm chi phí

Một mục tiêu của custom SRP là tránh submit công việc vẽ không cần thiết. Tuy nhiên **không phải mọi chi phí frame đều tỷ lệ với số renderer còn lại sau culling**: có chi phí script, animation, physics, preparation, shadow pass, post-processing và GPU.

### Nguyên tắc benchmark

1. Tạo hai cấu hình **có thể tái lập**: camera A hướng vào một nhóm 100 cube và hướng ra ngoài nhóm, hoặc A có/không chọn một layer lớn. Giữ số GameObject, material, shader, light, resolution và quality level giống nhau.
2. Xác nhận Frame Debugger cho thấy **số draw event** thay đổi theo dự kiến; đừng chỉ nhìn số cube trong Scene hierarchy.
3. Trong **Unity Profiler**, quan sát CPU Timeline/Rendering markers liên quan render loop và culling theo **Unity version và SRP đang dùng**, không tự đặt tên một marker như thể bản Unity nào cũng có. Đồng thời đo **GPU time** nếu thiết bị/backend hỗ trợ.
4. Ghi cả **P50/P95 frame time** trên thiết bị đích khi cần; đo trong Player/Development Build đại diện, không bật Deep Profile cho dữ liệu so sánh phát hành.
5. Lặp nhiều frame, bỏ các frame khởi tạo/shader compilation/asset loading theo quy ước benchmark; so các lượt có cùng điều kiện camera di chuyển.
6. Nếu có nhiều camera, ghi **chi phí của từng camera** và tổng frame; thêm camera có thể tăng culling/draw workload dù mỗi camera nhìn ít vật thể.

### Các số đo nên thu

| Trường | Ý nghĩa | Lỗi diễn giải cần tránh |
| --- | --- | --- |
| Camera count/type | Số camera và camera target/render pass trong frame. | Coi SceneView/preview camera là gameplay camera trong build. |
| CPU render/culling duration | Thời gian xử lý chuẩn bị render và culling theo profiler. | Gán toàn bộ CPU frame time cho `Cull`. |
| Draw calls/SetPass events | Công việc draw/state setup sau culling và filtering. | Kết luận `Cull` giữ đúng bao nhiêu renderer chỉ bằng draw count; batching/multi-pass làm khác. |
| GPU frame time/overdraw | Chi phí thực thi GPU của passes được render. | Cho rằng giảm draw calls luôn giảm GPU time đúng tỷ lệ. |
| P50/P95 | Phân bố frame time trong kịch bản đo. | Dùng FPS trung bình để khẳng định không có giật P95. |
| Renderer count được probe | Số **candidate bounds** theo các điều kiện đơn giản. | Gọi đây là danh sách thực tế từ `CullingResults`. |

Ở 60 FPS, ngân sách trung bình một frame khoảng **16,67 ms**; ở 30 FPS khoảng **33,33 ms**. Đây là **ngân sách toàn frame**, không phải khoản thời gian dành riêng cho culling. Nếu culling giảm 0,2 ms CPU nhưng GPU vẫn 20 ms, game chưa tự đạt 60 FPS. Ngược lại, một thay đổi shader/LOD có thể cải thiện GPU đáng kể dù số draw events tương tự.

### Chi phí của chính công cụ debug

`CameraFrustumProbe` tạo một mảng `Plane[]` và kiểm tra từng `Renderer` được gán. Nếu tự động chạy phép thử **mỗi frame cho hàng chục nghìn renderers**, nó có thể tạo CPU/GC overhead không nhỏ và làm méo benchmark. Nên chạy bằng **ContextMenu**/mốc kiểm tra, giới hạn danh sách nghi vấn, ghi log trong Editor/Development Build và tắt probe khi đo hiệu năng thật.

**Không dùng `Debug.Log` mỗi camera mỗi frame trong bản benchmark.** Nếu cần so CPU cost của từng bước, dùng profiler markers/scopes có kiểm soát trong custom pipeline và đo trên Player; log chuỗi lớn có thể che hết lợi ích culling.

## 11. Bài thực hành: xác nhận vật thể bị loại khỏi vùng nhìn

### Bối cảnh

Bạn đang viết **custom SRP đơn giản** cho một game Unity 3D, muốn chắc chắn một camera chỉ vẽ những object phù hợp với vùng nhìn. Tạo scene theo mục 6, gồm **A (`MainCamera`) và B (`SideCamera`)**, các cube `FrontCube`, `RightCube`, `LayerOnlyAFrustum`, `LayerVisibleB`, `BehindA`, `BeyondFarA`, `NearA`, `InactiveFront`.

Điều kiện ban đầu: A nhìn **+Z**, B nhìn **+X**; FOV 60°, near 0,3, far 25, aspect 16:9; A chọn layer `World`, B chọn `World`/`Markers`; vật thể dùng shader `Lesson/CullingUnlit`, riêng `InactiveFront` không active. B render vào **RenderTexture riêng**. Tất cả dự đoán dưới đây dựa trên dữ kiện mô phỏng; chưa phải kết quả máy thật.

### Phần A — Thu thông số và culling cho từng camera

1. Tạo và kích hoạt pipeline asset học tập. Ghi đúng camera name/position/rotation/projection/near/far/culling mask/target.
2. Chạy `CameraFrustumProbe.Inspect()` cho A và B. Ghi các trường `active`, `enabled`, `inLayer`, `boundsIntersects`, `approxCandidate` của **cùng một Renderer** ở hai camera.
3. Mở Frame Debugger và quan sát opaque draw events của A/B. Nếu object không hiện, thử shader unlit có LightMode đúng **trước** khi sửa tham số culling.
4. Hoàn thành bảng quan sát: object nào **giao frustum**, object nào **được layer mask chấp nhận**, object nào **được draw** trên từng camera?

### Phần B — Những ca thay đổi độc lập

Mỗi ca bắt đầu lại từ **điều kiện baseline** ở phần A, chỉ đổi **một yếu tố**. Đừng mang thiết lập của ca trước sang ca sau.

| Ca | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| **C1 — Layer mask** | Thêm `Markers` vào `MainCamera.cullingMask`, không đổi vị trí cube. | `LayerOnlyAFrustum` có được xem xét và draw ở A không? |
| **C2 — Far plane** | Giảm `MainCamera.farClipPlane` từ **25 xuống 8**. | `FrontCube` cách A **10** world units theo +Z còn trong vùng nhìn không? |
| **C3 — Hướng B** | Đổi rotation B từ `(0,90,0)` sang `(0,-90,0)`, giữ nguyên vị trí B. | B còn thấy `RightCube` không? `FrontCube` có chuyển vào view không? |
| **C4 — Renderer off** | Đặt `FrontCube.GetComponent<Renderer>().enabled = false`. | Frustum test và draw event khác nhau thế nào? |
| **C5 — Shader pass** | Thay material của `FrontCube` bằng shader không có `SRPDefaultUnlit`; mask/frustum vẫn giữ. | Có thể kết luận đã bị `context.Cull` loại không? |
| **C6 — Clear/target** | Bỏ RenderTexture của B, để cả A/B vẽ cùng target với pipeline luôn clear. | Vì sao ảnh A có thể biến mất dù A đã submit draw event? |
| **C7 — Near plane** | Giữ A near 0,3, tăng scale `NearA` từ 0,1 lên 1. | Vì sao world AABB bắt đầu **giao** frustum dù pivot còn gần hơn near? |

### Phần C — Tình huống nhầm lẫn cần chẩn đoán

Một nhóm ghi `approxCandidate=true` cho `FrontCube` của A nhưng **không thấy draw event** trong Frame Debugger. Họ lập tức tăng `farClipPlane`. Bạn cần đề xuất **ba phép kiểm tra khác nhau** trước khi kết luận culling sai.

Một nhóm khác lấy `CullingResults` của A để render B nhằm “tiết kiệm một lần Cull”. Với hai vị trí/hướng/culling mask khác nhau trong bài, nêu vì sao đây **không phải tối ưu an toàn**.

Cuối cùng, giả sử `Frame Debugger` cho thấy số draw giảm nhưng P95 frame time không đổi. Bạn nên kiểm tra CPU/GPU, shadow/other cameras, material/shader cost và overhead nào trước khi khẳng định “culling vô ích”?

### Bảng tự đối chiếu

| Ca | Kết quả mong đợi và giải thích |
| --- | --- |
| **Baseline A** | `FrontCube` giao frustum và thuộc layer → có thể draw; `LayerOnlyAFrustum` giao frustum nhưng **mask loại**; `BehindA`, `BeyondFarA` và `NearA` nằm ngoài khối nhìn; `InactiveFront` inactive. |
| **Baseline B** | `RightCube` và `LayerVisibleB` giao frustum và thuộc layer mask; `FrontCube` nằm phía sau B. B chỉ hiện trên **RenderTexture của B**. |
| **C1** | `LayerOnlyAFrustum` có thể draw ở A vì đã chọn `Markers` và bounds nằm trong frustum; shader/pass vẫn phải hợp lệ. |
| **C2** | `FrontCube` nằm ở độ sâu trục **10 > far 8**, bounds cube 1 không chạm mặt phẳng far → bị loại khỏi view A. |
| **C3** | B nhìn sang **-X**, `FrontCube` ở phía trước B và có thể draw; `RightCube` ở **sau** B nên bị loại khỏi frustum. |
| **C4** | `boundsIntersects=true` và layer vẫn đúng, nhưng `enabled=false` → không phải lỗi frustum; **không draw**. |
| **C5** | Thiếu shader pass `SRPDefaultUnlit` → `DrawRenderers` có thể không gửi mesh; **không chứng minh `Cull` đã loại**. |
| **C6** | B clear color/depth trên cùng target nên xóa/mất kết quả A; đây là **render target/clear order**, không phải culling. |
| **C7** | Cube scale 1 có bounds lớn, một phần hình học/bounds qua near plane; `TestPlanesAABB` có thể true dù tâm/pivot gần camera hơn near. |
| **Không thấy draw dù candidate true** | Xem **shader LightMode**, render queue/filtering, và active passes/occlusion/LOD; sau đó kiểm tra target/depth. Không tăng far clip ngẫu nhiên. |
| **Dùng culling result A cho B** | Sai vì view/projection/masks khác nhau; có thể mất `RightCube` hoặc đưa sai objects vào pass của B. |
| **Draw giảm mà P95 không đổi** | Có thể CPU/GPU bottleneck nằm chỗ khác; đo render/culling CPU, GPU shading/overdraw, shadow/other cameras và chi phí đo/debug. |

**Không coi kết quả NUnit hình học là bằng chứng Frame Debugger đã cho đúng draw event.** Ba tầng cần đối chiếu riêng: tham số camera → ứng viên hình học/layer → lệnh vẽ và hình ảnh trên target.

## 12. Troubleshooting: sửa đúng tầng trong custom SRP

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra/sửa |
| --- | --- | --- |
| Không có vật thể nào xuất hiện | Chưa gán đúng custom pipeline asset, shader pass không khớp, camera/target sai hoặc lỗi compile. | Kiểm tra Graphics/Quality asset, shader import, Camera, Frame Debugger và Console trước khi sửa frustum. |
| `TryGetCullingParameters` trả `false` | Camera/trạng thái không cung cấp thông số phù hợp cho lượt render hiện tại. | Log camera type/target một lần, bỏ qua an toàn; kiểm tra Unity API/version và camera setup. |
| Một camera thấy cube, camera kia không | Khác position/rotation/FOV/near-far, layer mask hoặc render target. | So tham số từng camera bằng probe và Frame Debugger; không dùng chung `CullingResults`. |
| Mesh vẫn bị draw khi pivot ra ngoài màn | `Renderer.bounds` vẫn giao frustum; mesh lớn có phần còn trong hình. | Kiểm tra **bounds** thay vì chỉ pivot hoặc tâm transform. |
| Mesh biến mất sớm khi di chuyển | Renderer bounds, clipping distance, LODGroup hoặc skinned bounds không phù hợp. | Kiểm tra bounding box, LOD thresholds, model scale và actual render pass. |
| Bounds trong frustum nhưng không có draw | Camera mask đúng nhưng shader LightMode/queue/filtering không đúng; occlusion/LOD. | Dùng shader `Lesson/CullingUnlit`, xem `DrawRenderers`/Frame Debugger, thử từng điều kiện. |
| Frame Debugger có draw nhưng ảnh đen/trống | Clear target sau draw, ZTest/stencil, material alpha, wrong target hoặc camera khác. | Kiểm tra render target, event sequence, shader Frag và clear flags. |
| A thấy vật nhưng B RenderTexture vẫn đen | B nhìn sai hướng, layer mask khác, RenderTexture chưa gán hoặc shader không tương thích. | Xem `SideCamera`/target trong Inspector, dùng probe và Frame Debugger riêng của B. |
| Đổi `shadowDistance` không làm bóng thay đổi | Pipeline demo **chưa có shadow map rendering**. | Triển khai shadow pass/lighting thật rồi mới thử shadow culling. |
| Đổi `Camera.cullingMask` không ảnh hưởng Shader Graph/URP như mong đợi | Pipeline/renderer feature, pass filtering hoặc project vẫn dùng URP asset khác. | Kiểm tra pipeline asset đang hoạt động và pass thực sự được dùng. |
| `Renderer.isVisible` báo true khi game camera không thấy | Có SceneView, reflection, camera khác hoặc visibility ngoài color pass. | Không dùng isVisible làm phép kiểm tra theo một camera. |
| Frame time xấu hơn khi thêm culling probe | Probe chạy mỗi frame, quét nhiều renderers, tạo planes/logs/GC. | Chỉ chạy ContextMenu và tắt diagnostics trước khi đo. |
| Kết quả khác nhau giữa Game và Scene view | SceneView có camera/target/mask riêng, editor có passes bổ sung. | Đo trong Game view/Player với camera ID và build variant rõ ràng. |
| XR hoặc portal camera cull sai | Frustum mono không đủ, projection/culling matrix không khớp render. | Dùng API stereo/custom projection phù hợp, test từng mắt/pass và không dựa vào probe cơ bản. |

### Checklist hoàn thành bài

1. [ ] Có **đúng một `TryGetCullingParameters` và một `Cull` theo từng camera** trong ví dụ, không dùng bộ culling của A cho B.
2. [ ] Khi cull lỗi, pipeline **không** dùng struct chưa khởi tạo; khi cull thành công, `CullingResults` được đưa vào lượt draw tương ứng.
3. [ ] Pipeline đặt `SetupCameraProperties`, clear có chủ đích, vẽ opaque/transparent và submit; ghi rõ chưa có đầy đủ lighting/shadow/RenderGraph.
4. [ ] Material thử có **shader pass phù hợp** với `DrawingSettings`, không nhầm thiếu pass với frustum loại object.
5. [ ] Hai camera có thông số và target đã ghi; B sử dụng RenderTexture riêng để tránh clear output của A khi thử baseline.
6. [ ] Probe ghi `active`, `enabled`, `inLayer`, `boundsIntersects` của mỗi Renderer trong **đúng camera**.
7. [ ] Frame Debugger xác nhận draw event theo camera và pass; không coi probe là danh sách renderer nội bộ của `CullingResults`.
8. [ ] Đã thử ít nhất các ca: layer mask, far clip, hướng B, Renderer disabled, shader pass, target clear.
9. [ ] NUnit hình học đạt; vẫn có kiểm tra Play Mode/Frame Debugger và build đích khi cần.
10. [ ] Khi đánh giá tối ưu, đo CPU/GPU/P95 trên môi trường nhất quán, **tắt log debug chi phí cao**.

Nếu một điều kiện chưa được xác minh, ghi **NOT_TESTED** thay vì PASS. Đây là bài mẫu cho **pipeline tự viết**, chưa thay cho vòng kiểm thử tương thích URP/HDRP hoặc sản phẩm trên thiết bị đích.

## 13. Câu hỏi tự kiểm tra

1. Vì sao mỗi camera thường phải gọi `TryGetCullingParameters` rồi `context.Cull` riêng?
2. Thứ tự cull, setup camera, clear, opaque, skybox, transparent và submit trong pipeline demo có ý nghĩa gì?
3. `CullingResults` có phải một danh sách công khai gồm mọi `Renderer` có thể duyệt bằng `visibleRenderers` không?
4. Phân biệt **frustum culling**, **layer mask**, **LOD** và **occlusion culling**.
5. Camera A nhìn theo +Z; cube nằm sau A. Có thể sửa bằng cách đổi render queue từ opaque sang transparent không?
6. Tại sao một cube có pivot nằm ngoài near clip vẫn có thể giao frustum nếu bounds đủ lớn?
7. Nếu `CameraFrustumProbe` báo `approxCandidate=true` nhưng không thấy draw, phải kiểm tra những gì?
8. Một object không được vẽ ở color pass có nhất thiết không thể tạo shadow không?
9. Vì sao không dùng `Renderer.isVisible` để khẳng định một camera cụ thể nhìn thấy object?
10. Khi B dùng chung target với A và clear color/depth, vì sao ảnh A mất dù draw của A đã diễn ra?
11. Vì sao shader URP Lit không tự động hoạt động trong custom pipeline chỉ chọn `SRPDefaultUnlit`?
12. `Camera.cullingMask` và `Renderer.renderingLayerMask` khác nhau về mục đích ra sao?
13. Trong baseline, A nhìn +Z, B nhìn +X và vật ở `(18,1,0)`. Camera nào có khả năng thấy `RightCube`?
14. Giảm far A từ 25 xuống 8, `FrontCube` ở độ sâu 10. Kết quả là gì?
15. Các test `GeometryUtility.TestPlanesAABB` xác minh được những gì và **không** xác minh được những gì?
16. Vì sao không nên đo hiệu năng khi probe quét hàng nghìn object và ghi log mỗi frame?
17. Khi thiết kế hỗ trợ XR/custom projection, vì sao cần kiểm tra culling matrices theo từng view?
18. Khi draw calls giảm nhưng P95 frame time không đổi, bạn nên đo thêm dữ liệu nào?

**Gợi ý đáp án:** (1) View, projection, mask và trạng thái của mỗi camera khác nhau. (2) Cull chuẩn bị tập có thể nhìn thấy, setup/clear chuẩn bị target, opaque/transparent dùng sorting khác, submit gửi lệnh. (3) **Không**; đừng bịa API liệt kê renderer. (4) Khối nhìn, chọn layer, độ chi tiết theo khoảng cách và loại phần bị che. (5) Không; object nằm sau frustum không trở thành visible do đổi queue. (6) Frustum kiểm tra **bounds**, không chỉ pivot. (7) Shader pass, render queue/filter, LOD/occlusion, Frame Debugger và target/depth. (8) Không; shadow pass có góc nhìn khác. (9) Thuộc tính visibility không phải danh sách theo camera riêng. (10) B clear output sau A. (11) Shader tags/passes không tương thích và demo chưa thực hiện lighting URP. (12) Camera chọn GameObject layers, rendering layer mask phục vụ một số cơ chế render/light filtering khác. (13) **B**, theo cấu hình baseline. (14) Bị loại khỏi A vì beyond far. (15) Kiểm tra **phép giao AABB–frustum**, không gọi SRP Cull hay xác nhận GPU draw. (16) CPU/GC/log overhead làm méo kết quả. (17) Mỗi view/mắt có projection khác. (18) CPU culling/render, GPU, shadow/other cameras, SetPass, shader/overdraw và workload.

## Kết luận

Trong **custom Scriptable Render Pipeline**, việc lấy `ScriptableCullingParameters` qua **`Camera.TryGetCullingParameters`** rồi gọi **`ScriptableRenderContext.Cull` cho từng camera** là bước cốt lõi để tạo tập đối tượng phù hợp với vùng nhìn. Tuy nhiên, **được culling giữ lại** chưa đồng nghĩa với **được draw**, và **có draw event** chưa đồng nghĩa pixel hiện ra trên target cuối. Muốn tìm vì sao vật thể biến mất, cần đối chiếu **camera frustum, layer mask, Renderer bounds/trạng thái, shader pass, filtering, LOD/occlusion và render target**. Bài thực hành hai camera cùng `CameraFrustumProbe`, NUnit hình học và Frame Debugger giúp tách ba tầng **ứng viên hình học → culling/draw → hình ảnh cuối** mà không nhầm camera này với camera kia. Khi mở rộng sang lighting, shadow, XR hoặc RenderGraph, hãy dùng API phù hợp phiên bản Unity và đo lại trên thiết bị đích, thay vì tối ưu dựa trên số draw calls hoặc một quan sát trong Scene view.







