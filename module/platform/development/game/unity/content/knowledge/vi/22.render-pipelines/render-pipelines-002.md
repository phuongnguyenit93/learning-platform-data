# Lựa chọn Built-in, URP hoặc HDRP theo yêu cầu và nền tảng trong Unity

> **Chương:** Render pipeline  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành game Unity với scene, GameObject, prefab, C# và MonoBehaviour; phối hợp hình ảnh, vật lý, animation, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **Built-in Render Pipeline**, **Universal Render Pipeline (URP)** và **High Definition Render Pipeline (HDRP)** dựa trên tính năng, nền tảng mục tiêu và chi phí bảo trì.
2. Giải thích **Scriptable Render Pipeline (SRP)**, Render Pipeline Asset, renderer asset, shader/material và ảnh hưởng của **Quality Settings**.
3. Đánh giá nhu cầu **2D/3D, ánh sáng, bóng, hậu kỳ, XR, đồ họa cao cấp, GPU/bộ nhớ** mà không kết luận một pipeline luôn nhanh hơn pipeline khác.
4. Lập ma trận quyết định có điều kiện loại trừ bắt buộc, phép đo baseline và chi phí chuyển đổi.
5. Lên kế hoạch thử nghiệm một scene đại diện với chất lượng hình ảnh tương đương trên PC/Android và phân tích bằng Profiler, Frame Debugger.
6. Chỉ ra tác động khi đổi pipeline đối với shader, material, lighting, VFX, prefab, scene và các asset/plugin bên thứ ba.

## 1. Render pipeline quyết định điều gì?

Một scene có thể chứa cùng mesh, light, camera và material nhưng cho kết quả khác nhau khi thay **cách Unity thực hiện quá trình dựng hình**. Render pipeline quy định những bước lớn như culling, thiết lập ánh sáng, vẽ vật thể đục/trong suốt, tạo shadow map và post-processing.

```text
Scene + GameObjects + Camera + Lights + Materials
                       |
                       v
                 Render Pipeline
            +----------+----------+
            |          |          |
         Built-in      URP        HDRP
            |          |          |
            +----------+----------+
                       |
                       v
           CPU render work + GPU commands
                       |
                       v
            Frame hiển thị trên thiết bị
```

**Pipeline không thay đổi bản chất gameplay.** AI, physics, input và logic C# thường giữ nguyên khi đổi pipeline, nhưng giao diện hình ảnh, ánh sáng, shader, camera effects, VFX và hiệu năng có thể thay đổi đáng kể. Vì thế lựa chọn pipeline là **quyết định kiến trúc dự án**, không chỉ là một preset làm hình ảnh “đẹp hơn”.

### 1.1. Ba lựa chọn

- **Built-in Render Pipeline:** pipeline truyền thống tích hợp sẵn trong Unity; vẫn gặp ở nhiều dự án cũ và asset legacy. Không được xây dựng dựa trên kiến trúc SRP cho phép tùy biến bằng URP/HDRP renderer features.
- **URP:** pipeline dựa trên **SRP**, nhắm đến phạm vi nền tảng rộng, nhiều cấp phần cứng và nhu cầu điều chỉnh chi phí dựng hình. Phù hợp nhiều dự án mobile, PC, console, 2D và 3D.
- **HDRP:** pipeline SRP hướng tới **đồ họa độ trung thực cao** cho những phần cứng/nền tảng được hỗ trợ. Có bộ tính năng ánh sáng, vật liệu và hiệu ứng cao cấp nhưng thường có yêu cầu GPU/bộ nhớ lớn hơn và workflow phức tạp hơn.

Không nên hiểu rằng **Built-in = luôn nhanh**, **URP = luôn nhẹ**, hay **HDRP = luôn đẹp hơn mọi cấu hình URP**. Một scene URP cấu hình nhiều shadow, post-effect và lights có thể nặng hơn một scene Built-in đơn giản; chất lượng cuối cùng còn phụ thuộc artwork và cấu hình.

## 2. So sánh theo tiêu chí thực tế

| Tiêu chí | Built-in | URP | HDRP |
| --- | --- | --- | --- |
| Định hướng | Tương thích dự án truyền thống; asset/shader legacy. | Khả năng mở rộng nhiều nền tảng và mức hiệu năng. | Hình ảnh cao cấp trên phần cứng mục tiêu phù hợp. |
| Kiến trúc | Pipeline tích hợp truyền thống. | Scriptable Render Pipeline. | Scriptable Render Pipeline. |
| Mobile Android/iOS | Có thể phù hợp, nhất là dự án đang vận hành. | **Ứng viên mặc định đáng thử** cho game mới đa nền tảng. | **Không phải lựa chọn thông dụng cho mobile**; kiểm tra ma trận hỗ trợ của phiên bản trước khi cân nhắc. |
| PC/console | Dùng được với tính năng hỗ trợ của Built-in. | Phù hợp nhiều game stylized/real-time. | Hướng đến PC/console mạnh, theo ma trận hỗ trợ. |
| 2D | Hỗ trợ sprite/2D truyền thống. | Có **2D Renderer/2D Lights** khi sử dụng cấu hình phù hợp. | Không phải lựa chọn điển hình cho pipeline 2D. |
| Shader/Material | Built-in Standard, Legacy và shader viết cho Built-in. | URP Lit/Unlit, Shader Graph và shader viết đúng URP. | HDRP Lit/Unlit, Shader Graph và shader viết đúng HDRP. |
| Ánh sáng/bóng | Hệ thống legacy với tập tính năng riêng. | Nhiều lựa chọn để cân bằng light/shadow/renderer. | Hệ sinh thái hiệu ứng và vật liệu cao cấp hơn trong điều kiện hỗ trợ. |
| Tùy biến render | Có callback/API truyền thống. | Renderer Features/Render Pass/Render Graph theo phiên bản. | Custom Pass và cơ chế mở rộng riêng HDRP. |
| Chi phí chuyển từ Built-in | Không cần chuyển. | Có thể phải chuyển material/shader, post-process và custom rendering. | Thường có khối lượng chuyển đổi, cấu hình lại ánh sáng và kiểm thử lớn hơn. |
| Tối ưu | Đo như một pipeline độc lập. | Điều chỉnh renderer, lights, shadows, render scale theo mục tiêu. | Tinh chỉnh hiệu ứng, chất lượng và phần cứng đích. |

**Lưu ý phiên bản:** tính năng, render path, API shader, renderer feature và nền tảng hỗ trợ thay đổi theo Unity Editor, URP/HDRP package và Graphics API. Bảng trên là **định hướng lựa chọn**, không thay thế tài liệu tương thích của phiên bản dự án.

### 2.1. Khi Built-in có thể vẫn là lựa chọn hợp lý

Một dự án **đang phát hành** sử dụng nhiều shader tùy biến Built-in, asset bên thứ ba chỉ hỗ trợ Built-in và không có mục tiêu hình ảnh mới bắt buộc dùng SRP có thể tiếp tục duy trì Built-in. Lợi ích là **tránh rủi ro hồi quy** do chuyển pipeline khi không có ngân sách QA.

Tuy nhiên, với dự án mới cần 2D lighting/renderer features hoặc hỗ trợ nền tảng rộng về lâu dài, nên **đánh giá URP sớm**. Không nên chọn Built-in chỉ vì từng dùng nó ở project cũ mà không xem nhu cầu mới.

### 2.2. Khi URP thường có lợi thế

URP đáng đưa vào shortlist khi:

- Game cần phát hành **Android + PC** hoặc nhiều mức cấu hình GPU.
- Phong cách **stylized**, low-poly, cel shading hoặc 3D trung bình, ưu tiên chất lượng ổn định và FPS.
- Game 2D muốn dùng hệ **2D Lights/2D Renderer** của URP.
- Nhóm cần Shader Graph, các cơ chế tùy biến render của SRP và pipeline được kiểm soát bằng asset.
- Cần nhiều cấp chất lượng nhưng không cần toàn bộ bộ hiệu ứng vật liệu/ánh sáng chuyên sâu của HDRP.

**URP không tự đảm bảo 60 FPS mobile.** Transparent overdraw, texture bandwidth, shadow maps, render scale, post-processing, shader variants và số lượng lights đều có thể vượt ngân sách của điện thoại.

### 2.3. Khi HDRP đáng cân nhắc

HDRP phù hợp hơn khi **chất lượng hình ảnh là yêu cầu cốt lõi**, chẳng hạn game/visualization 3D trên PC hoặc console mạnh có thiết kế vật liệu, ánh sáng và hiệu ứng phức tạp; team art/technical art có thời gian tuning, profiling, QA đủ rộng.

Đừng chọn HDRP chỉ vì demo trên máy phát triển trông đẹp. Hãy xác minh **nền tảng được hỗ trợ**, Graphics API, GPU tối thiểu, bộ nhớ, mục tiêu FPS và chi phí dựng hình của scene thật. Những tính năng như ray tracing, volumetric effects hoặc chất lượng bóng nâng cao có thể có **ràng buộc phần cứng/API riêng**, không mặc định có trên mọi máy chạy HDRP.

## 3. Chốt các điều kiện bắt buộc trước khi chấm điểm

Trước khi so sánh vẻ đẹp và FPS, lập bảng **điều kiện loại trừ**.

| Điều kiện | Câu hỏi kiểm tra | Vì sao có thể loại pipeline? |
| --- | --- | --- |
| Nền tảng phát hành | Android, iOS, PC, console, Web hay XR? | Package/pipeline có thể không hỗ trợ mọi target và cấu hình đồ họa. |
| Phần cứng thấp nhất | Thiết bị GPU, RAM, graphics API nào bắt buộc chạy? | Một pipeline không đạt yêu cầu tối thiểu dù chạy tốt trên PC dev. |
| Mục tiêu frame | 30/60/90 FPS? p95/p99 frame time chấp nhận bao nhiêu? | Hiệu ứng/render path có thể vượt CPU/GPU budget. |
| Tính năng bắt buộc | 2D lights, custom render feature, shader đặc biệt, XR? | Có thể thiếu hoặc API không phù hợp trong pipeline ứng viên. |
| Asset và middleware | Shader của nhà cung cấp có bản URP/HDRP không? | Asset có thể hiển thị lỗi hoặc phải viết lại shader. |
| Thời gian/nhân lực | Có ngân sách chuyển đổi, làm lại lighting, QA không? | Migration có thể làm lỡ lịch phát hành. |

**Nguyên tắc:** pipeline **không đáp ứng một điều kiện bắt buộc** thì loại khỏi shortlist trước, không dùng một điểm “đẹp” cao để bù. Ví dụ dự án phải chạy trên máy Android phổ thông thì không nên lấy một HDRP demo trên desktop làm baseline lựa chọn.

### 3.1. Dữ liệu cần thu thập từ nhóm dự án

- Danh sách thiết bị đích **có mẫu thử thật**, hoặc ít nhất GPU/OS/Graphics API tối thiểu.
- Mục tiêu thị giác bằng **ảnh tham chiếu** và danh sách tính năng phải có, tránh mô tả “đẹp hơn”.
- Số lượng object, lights, particle, transparencies, shadow-casting objects trong **scene đại diện**.
- Danh sách custom shaders, Shader Graph, post-process effects, RenderTexture, camera stacking và middleware.
- Tài nguyên CPU/GPU, bộ nhớ tối đa, kích thước build cho từng platform.

Những dữ liệu này không phải tất cả đều tính được bằng công thức trước khi dựng scene. Khi chưa biết, ghi rõ **chưa xác minh** thay vì tự đoán pipeline “tối ưu”.

## 4. Hiểu asset cấu hình và Quality Settings của SRP

Trong URP/HDRP, dự án sử dụng **Render Pipeline Asset** để chọn và định cấu hình pipeline. Khi dùng URP, còn có cấu hình renderer phù hợp (chẳng hạn Universal Renderer hoặc 2D Renderer) và các tùy chọn render path/renderer features theo phiên bản.

```text
Project Settings > Graphics
    Default Render Pipeline Asset
                  |
                  v
             URP / HDRP Asset
                  |
          +-------+--------+
          |                |
      Quality Level    Renderer configuration
      override         (theo SRP/version)
          |                |
          +-------+--------+
                  |
                  v
          Pipeline đang hoạt động
```

**Điểm dễ bỏ sót:** ở những phiên bản Unity hỗ trợ, **Quality Settings** có thể ghi đè Render Pipeline Asset của Graphics settings. Bạn đổi asset mặc định trong Graphics nhưng đang chạy một Quality Level trỏ tới asset khác, nên thấy shadow/render scale không khớp mong đợi.

### 4.1. Kiểm tra đúng cấu hình đang chạy

1. Mở **Edit > Project Settings > Graphics**, xem asset pipeline mặc định đang gán. Nếu pipeline asset là `null` trong cấu hình tương ứng và không có override đang hoạt động, Unity dùng Built-in.
2. Mở **Edit > Project Settings > Quality**, kiểm tra từng quality level mà **mỗi platform** có thể chọn và pipeline override (nếu có).
3. Với URP, mở URP Asset và renderer liên quan để xem **HDR, MSAA, shadow distance, render scale, renderer features** theo khả năng phiên bản.
4. Chạy game ở chất lượng/phần cứng thực, ghi log **pipeline asset đang hoạt động**, thay vì suy ra từ tên project hoặc icon asset.
5. Test ít nhất một build đích: Editor đang chọn Quality khác mặc định dành cho Android có thể khiến so sánh sai.

**Không trộn Built-in, URP và HDRP theo ý muốn trong cùng một scene** bằng cách gán một material bất kỳ. Shader pass, hệ lighting và post-processing phụ thuộc pipeline đang render. Việc thay asset pipeline giữa các cấu hình/build không biến material cũ thành tương thích tự động.

### 4.2. Chẩn đoán runtime bằng C#

Tạo file `ActivePipelineReporter.cs` và gắn lên một GameObject ở scene thử nghiệm:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class ActivePipelineReporter : MonoBehaviour
{
    [SerializeField] private bool logOnStart = true;

    private void Start()
    {
        if (logOnStart)
            Report();
    }

    [ContextMenu("Report Active Render Pipeline")]
    public void Report()
    {
        // currentRenderPipeline phản ánh asset SRP đang hoạt động.
        // null nghĩa là Built-in trong cấu hình Unity thông dụng.
        RenderPipelineAsset active =
            GraphicsSettings.currentRenderPipeline;

        string pipelineLabel = active == null
            ? "Built-in Render Pipeline"
            : active.name + " (" + active.GetType().Name + ")";

        int qualityIndex = QualitySettings.GetQualityLevel();
        string qualityName = QualitySettings.names[qualityIndex];

        Debug.Log(
            "Pipeline=" + pipelineLabel +
            "; Quality=" + qualityName +
            "; Platform=" + Application.platform +
            "; GraphicsAPI=" + SystemInfo.graphicsDeviceType +
            "; Resolution=" + Screen.width + "x" + Screen.height,
            this);
    }
}
```

**Cách dùng:** chạy cùng scene trên PC Editor và bản Android Development Build; lưu log cùng Unity/package version, thiết bị, Build ID và quality level. Tên kiểu như `UniversalRenderPipelineAsset` hoặc `HDRenderPipelineAsset` chỉ giúp **chẩn đoán**; không dùng so sánh chuỗi `GetType().Name` làm hệ thống lựa chọn pipeline lâu dài vì tên và package có thể đổi.

Mẫu trên **không tự benchmark GPU/FPS**; nó chỉ xác minh môi trường test. Khi dùng phiên bản Unity cũ, kiểm tra tên API `GraphicsSettings.currentRenderPipeline` và cách cấu hình Graphics/Quality theo tài liệu của phiên bản đó.

## 5. Chênh lệch shader và material là chi phí migration lớn

Một material của Unity chứa **tham chiếu shader + các thuộc tính**. Shader viết cho Built-in không mặc nhiên hoạt động dưới URP/HDRP; ngược lại, shader URP Lit/HDRP Lit không dành cho Built-in.

| Loại nội dung | Khi chuyển pipeline cần kiểm tra |
| --- | --- |
| **Built-in Standard/Legacy Material** | Chuyển sang material/shader tương đương trong URP/HDRP nếu có, sau đó kiểm tra màu, metallic, smoothness, alpha và normal. |
| **Custom ShaderLab/HLSL** | Shader pass/tags, lighting includes, shadow/depth pass, SRP compatibility; có thể phải viết lại. |
| **Shader Graph** | Graph target tương ứng URP/HDRP, node/feature và graph material binding. |
| **Particles / VFX** | Shader particle, transparency, depth, soft particles và VFX Graph tương thích package/pipeline. |
| **Decal, terrain, foliage** | Shader, render feature, instancing, LOD, shadow và transparency. |
| **Post-processing** | Volume framework, camera/post-process settings; Post Processing Stack từ dự án Built-in không tự có kết quả giống SRP. |
| **Asset Store/plugin** | Package có shader variant và hướng dẫn riêng cho URP/HDRP không? |

### 5.1. Dấu hiệu chưa chuyển đúng

- Object hồng (magenta), shader không được pipeline hỗ trợ hoặc compile lỗi.
- Material tối/đổi màu, normal sai; lighting/shadow không tương đương.
- Transparent object biến mất, sorting khác hoặc bị viền.
- Depth-based effects/outline không chạy vì thiếu depth/opaque texture hoặc pass phù hợp.
- Shader variant bị loại khỏi build, chỉ lỗi trên thiết bị đích.
- Sprite 2D lights không hoạt động vì dùng renderer/material không đúng loại.

Unity có **công cụ chuyển đổi vật liệu/render pipeline** ở một số phiên bản. Công cụ giúp chuyển **những shader/material được hỗ trợ**; không cam kết xử lý toàn bộ shader tùy biến hoặc asset bên thứ ba. **Luôn chuyển trên nhánh/sao lưu, review diff, và kiểm tra bằng mắt sau chuyển.**

### 5.2. Tại sao không chuyển pipeline ngay trên dự án chính?

Nếu game đã có hàng trăm prefab và scene tham chiếu nhiều material, migration có thể khiến:

1. Material asset thay shader hoặc lưu lại thuộc tính khác.
2. Lighting/Volumes/Cameras cần cấu hình lại.
3. Custom Renderer Feature/CommandBuffer script phải sửa hoặc thay API.
4. Asset third-party không có bản hỗ trợ, làm toàn bộ VFX lỗi.
5. Quality presets/Graphics settings đổi; thiết bị từng đạt FPS mục tiêu bị tụt.

Đây là rủi ro **đồ họa và dữ liệu dự án**, dù code gameplay vẫn compile. Không coi việc Play Mode chạy được và không báo exception là migration đã thành công.

## 6. Khác biệt kỹ thuật ảnh hưởng trực tiếp đến thiết bị

### 6.1. Forward, Forward+ và Deferred

Trong một số phiên bản URP, nhóm lựa chọn gồm **Forward**, **Forward+** và **Deferred**. HDRP có cấu hình render path riêng. Bạn không cần nắm mọi shader pass để ra quyết định ban đầu, nhưng cần hiểu trade-off:

| Render path | Cân nhắc |
| --- | --- |
| **Forward** | Có thể phù hợp mobile/scene đơn giản; số lights ảnh hưởng tính toán shading và thiết lập của pipeline. |
| **Forward+** | Phương án quản lý nhiều lights khác Forward; hỗ trợ và hiệu quả tùy phiên bản, thiết bị, scene. |
| **Deferred** | Có thể phù hợp một số scene có nhiều lights, nhưng cần G-buffer/băng thông/VRAM, kiểm tra MSAA, transparency và XR. |

**Không suy ra Deferred luôn nhanh hơn nhiều lights trên điện thoại.** Một GPU tile-based, độ phân giải cao hoặc bandwidth hạn chế có thể phản ứng khác desktop. Test với đúng loại lights, shadow casters và camera trong game.

### 6.2. Shadow, post-processing và overdraw

Đối với mobile, những chi phí lớn thường nằm ở:

- Độ phân giải render và **render scale**; tăng lên làm số pixel cần xử lý tăng mạnh.
- Số lượng **shadow-casting lights**, khoảng cách bóng, shadow map size/cascades.
- Transparent particles, UI layering và alpha overdraw.
- Bloom, depth of field, SSAO, volumetric/light effects; có thể thêm pass hoặc intermediate render targets.
- Độ phức tạp shader, số samples, texture memory và normal mapping.

**Ví dụ tính pixel lý tưởng:** giảm render scale từ `1,0` xuống `0,8` làm số pixel đầu ra trung gian theo diện tích còn khoảng `0,8² = 0,64`, tức **giảm 36% số pixel**, *không có nghĩa GPU time giảm đúng 36%* vì nhiều bước vẫn phụ thuộc geometry, memory và phần việc khác.

### 6.3. SRP Batcher, batching và instancing

URP/HDRP có thể tận dụng **SRP Batcher** khi shader/material và cấu hình phù hợp; nhưng SRP Batcher không làm giảm số triangle hay biến toàn bộ đối tượng thành một draw call. GPU Instancing, static batching và các cơ chế render khác giải quyết các nút thắt khác nhau.

Trong Unity, pipeline hỗ trợ SRP Batcher **không đủ** để khẳng định mọi shader trong scene đều tương thích. Để kiểm chứng, dùng Profiler/Frame Debugger và công cụ phân tích shader/material theo Unity version; đo CPU render thread/main thread, draw/SetPass và GPU time theo đúng build.

## 7. Ma trận quyết định thực hành

Sử dụng hai bước: **loại theo điều kiện bắt buộc**, rồi **chấm điểm ứng viên còn lại**.

### 7.1. Ví dụ ba dự án

| Dự án | Nhu cầu chính | Shortlist ban đầu | Hướng lựa chọn |
| --- | --- | --- | --- |
| **A – MobileQuest** | 3D stylized, Android tầm thấp + PC, 60/30 FPS theo thiết bị, ít lights, build nhỏ. | URP; Built-in nếu là project legacy có chứng cứ hiệu năng. | **Ưu tiên thử URP**, benchmark trên Android. |
| **B – CinematicPC** | PC cấu hình mạnh, chất lượng vật liệu/ánh sáng là ưu tiên, team technical art có thời gian. | HDRP và URP chất lượng cao. | **Ưu tiên thử HDRP** nếu hỗ trợ mục tiêu và đạt budget. |
| **C – LegacyArena** | Game Built-in đã phát hành, nhiều custom shaders và middleware chưa có bản SRP. | Built-in; URP nếu có mục tiêu nâng cấp rõ. | **Giữ Built-in trước**, chỉ migration khi lợi ích bù được rủi ro. |

Đây là **hướng đánh giá**, không phải kết luận rằng mọi game 3D mobile phải dùng URP hay mọi game PC cao cấp đều phải dùng HDRP.

### 7.2. Bảng điểm có trọng số

Sau khi loại các pipeline không hỗ trợ platform/tính năng bắt buộc, nhóm có thể chấm từng tiêu chí từ **1 = kém đến 5 = tốt**:

| Tiêu chí | Trọng số (ví dụ MobileQuest) | Cách có bằng chứng |
| --- | ---: | --- |
| Đạt frame time trên thiết bị yếu nhất | 35% | Player build cùng scene và quality target. |
| Chất lượng đồ họa đạt art direction | 20% | Screenshot/video có reference và review art. |
| Hỗ trợ tính năng/nền tảng tương lai | 20% | Ma trận Unity/package, tính năng bắt buộc. |
| Công sức shader/asset/pipeline hiện có | 15% | Audit số asset/shader cần đổi, ước lượng từ spike thực. |
| Độ phức tạp bảo trì/tooling | 10% | Kinh nghiệm nhóm, CI/build và kiểm thử. |

Tổng điểm là `Σ(trọng số × điểm 1..5)`. Ví dụ **URP** có các điểm giả định `(4, 4, 5, 4, 4)` sẽ được:

\[
0{,}35\times4 + 0{,}20\times4 + 0{,}20\times5
+0{,}15\times4 +0{,}10\times4
= 4{,}20/5
\]

**Điểm là mô hình ra quyết định của nhóm, không phải benchmark Unity.** Không chấm HDRP điểm 5 về hiệu năng chỉ vì hình ảnh demo đẹp. Nếu ứng viên không đáp ứng **Android bắt buộc**, nó đã bị loại trước vòng chấm điểm.

## 8. Thiết kế phép thử A/B cho pipeline

Để so sánh có giá trị, dựng **cùng một cảnh chơi đại diện** cho các ứng viên:

```text
PipelineTrial
├── Environment       (cùng mesh, LOD, collider)
├── Characters        (cùng số NPC, skeleton, animation)
├── Lights            (cùng mục tiêu thị giác; thiết lập có thể khác)
├── VFX                (cùng hiệu ứng mong muốn)
├── UI                 (cùng HUD, alpha overdraw)
├── Cameras            (cùng góc nhìn, resolution mục tiêu)
└── TestRoute          (cùng tuyến di chuyển/camera)
```

**So sánh công bằng không có nghĩa ép hai pipeline dùng đúng cùng tham số Inspector.** Chúng có thuật toán, material và post-processing khác nhau. Mục tiêu là **cùng chất lượng hình ảnh chấp nhận được, cùng gameplay, cùng target resolution/FPS**, sau đó đo chi phí.

### 8.1. Cố định điều kiện

1. Dùng cùng **Unity version**, quality mục tiêu, resolution, vsync/frame cap, graphics API phù hợp và scene geometry.
2. Tạo **nhánh/thí nghiệm riêng** cho mỗi pipeline; không vừa benchmark vừa để material magenta hoặc light không hoạt động.
3. Cân chỉnh lighting, shadow, post-processing để đạt **cùng yêu cầu art direction**.
4. Lặp tuyến camera/gameplay, thời lượng và số lượng lights/NPC/VFX.
5. Chạy warm-up/asset loading trước khi đo đoạn ổn định; test cả spike khi vào scene/đổi camera.
6. Đo trên **thiết bị yếu nhất phải hỗ trợ**, thêm một thiết bị đại diện khác; không dùng Editor PC thay Android.
7. Ghi lại baseline, phiên bản package, build ID và asset quality để kết quả có thể tái hiện.

### 8.2. Thu metric đúng

| Metric | Phương pháp | Ý nghĩa |
| --- | --- | --- |
| **CPU main/render thread time** | Profiler CPU Usage/Timeline. | Cost từ culling, setup render, script và render submission. |
| **GPU frame time** | GPU Profiler hoặc công cụ nền tảng/hardware profiling tương thích. | Pixel/vertex processing, post-process, bandwidth và shadow. |
| **p50/p95/p99 frame time** | Frame timing trong player build, trên nhiều lần lặp. | Độ mượt và spike, không chỉ FPS trung bình. |
| **Draw calls / SetPass** | Statistics/Frame Debugger/Profiler. | Chỉ báo chi phí dựng hình, không thay thế GPU time. |
| **Texture/RenderTexture memory** | Memory Profiler/Profiler. | G-buffer, intermediate targets, shadow maps và asset footprint. |
| **Build size / load time** | Build Report và bài test startup. | Chi phí package, shader variants, streaming. |
| **Visual regression** | Screenshot cùng camera/góc, review art. | Phát hiện shadow, tone mapping, transparency, color khác ý định. |

**Đọc số đúng cách:** CPU/GPU có thể thực thi chồng nhau theo pipeline, nên **không cộng tùy tiện** CPU ms với GPU ms để suy ra frame time. GPU timing trên một số máy/API có thể không khả dụng hoặc có overhead; khi đó ghi rõ hạn chế phép đo.

### 8.3. Ví dụ so sánh có số liệu giả định

Game MobileQuest có target 30 FPS trên điện thoại cấp thấp, tức khoảng **33,33 ms/frame**. Kết quả **giả định sau khi đã cân chỉnh chất lượng tương đương**:

| Phương án | p95 frame time | GPU time đại diện | Texture + RT memory | Visual check |
| --- | ---: | ---: | ---: | --- |
| Built-in | 31 ms | 22 ms | 380 MiB | Đạt |
| URP | 27 ms | 19 ms | 355 MiB | Đạt |
| HDRP | Không chạy thử: không nằm trong platform shortlist | — | — | Không áp dụng |

Trong giả định này, **URP là lựa chọn mạnh hơn** cho cảnh đó vì đạt chất lượng, p95 thấp hơn và footprint nhỏ hơn. **Không tổng quát hóa** rằng URP luôn nhanh hơn Built-in theo đúng tỷ lệ 31/27: scene, shader, thiết bị và cấu hình khác có thể đảo kết quả.

Nếu URP giảm p95 nhưng gây lỗi outline bắt buộc hoặc asset VFX bên thứ ba chưa hỗ trợ, cần tính **chi phí sửa và rủi ro phát hành**, không chốt chỉ vì 4 ms cải thiện.

## 9. Kế hoạch chuyển đổi từ Built-in sang URP/HDRP

Không chuyển toàn bộ dự án trong một lần bấm trước deadline. Thực hiện theo từng cổng kiểm tra:

| Giai đoạn | Việc làm | Tiêu chí qua cổng |
| --- | --- | --- |
| **0. Audit** | Liệt kê shader/material, camera, post-process, effects, plugin và phiên bản. | Có danh sách asset/rủi ro/độ lớn công việc. |
| **1. Spike** | Copy/branch project; chọn một scene đại diện và thử pipeline mới. | Tính năng bắt buộc hoạt động, mục tiêu nhìn đạt. |
| **2. Migrate** | Chuyển material được hỗ trợ, viết lại shader custom, sửa lighting và Volumes. | Không còn lỗi shader ở những scene chính. |
| **3. Performance** | Đo scene giống nhau trên thiết bị thấp/trung/cao cần hỗ trợ. | p95/p99 và memory đạt mục tiêu, không chỉ Editor FPS. |
| **4. Regression** | Kiểm tra prefabs, animation, VFX, UI, camera, XR nếu có, scene transitions. | Các bài test nghệ thuật và gameplay đạt. |
| **5. Release gate** | Chốt version, review diff và rollback plan. | Có bản build ổn định và phương án trở lại. |

### 9.1. Những việc dễ bị bỏ sót

- **Material conversion:** không tự chuyển được shader HLSL tùy biến; importer texture/normal cần kiểm tra lại.
- **Lighting:** baked GI, lightmapping, reflection probe, shadow bias có thể khác; cần rebake/test.
- **Post-process:** Volume profile, exposure, tone mapping, ambient occlusion và camera settings khác.
- **Camera:** stacking, overlay UI, RenderTexture, depth/opaque textures và custom script camera.
- **VFX:** particle shaders, VFX Graph targets, transparent sorting, Shader Graph.
- **Build:** shader stripping/variants khác dẫn tới lỗi **chỉ khi build** dù Editor hoạt động.
- **Shader keywords:** tăng số variant có thể tác động build time/size/memory.
- **Middleware:** asset có thể cần bản riêng URP/HDRP hoặc plugin update.

**Tách migration khỏi đổi gameplay.** Khi đổi pipeline, tránh đồng thời refactor AI, physics hoặc thay asset hàng loạt không liên quan, vì khó quy nguyên nhân nếu phát sinh regression.

### 9.2. Khi nào nên dừng migration?

Nếu spike chứng minh tính năng trọng yếu chưa hỗ trợ trên target, chi phí viết lại shader quá lớn, hoặc build thấp nhất không đạt frame time/memory, nên **dừng và báo bằng số liệu**. Đây không phải thất bại: quyết định giữ Built-in/URP hiện tại có thể hợp lý hơn một migration rủi ro cao.

## 10. Chọn theo thể loại và nền tảng

| Tình huống | Pipeline nên ưu tiên đánh giá | Điều phải xác minh |
| --- | --- | --- |
| Game mobile 3D stylized | **URP** | GPU Android/iOS thấp nhất, overdraw, shadow/postprocess, texture memory. |
| Game 2D muốn 2D Lights | **URP với 2D Renderer** | Material/sprite 2D phù hợp, shader 2D, blend style và camera. |
| PC 3D stylized hoặc multiplayer | **URP**, có thể so Built-in nếu legacy | Hiệu năng ở nhiều GPU, shader middleware, build/XR nếu có. |
| PC/console high-end photorealistic | **HDRP** và URP chất lượng cao | Hiệu ứng bắt buộc, GPU/API, memory, asset workflow. |
| Game đã phát hành dùng nhiều Built-in shaders | **Giữ Built-in** làm baseline | ROI chuyển đổi, lịch phát hành và mức độ hỗ trợ Unity về lâu dài. |
| Dự án XR/VR | **Theo ma trận hỗ trợ package + thiết bị**; thường thử URP | Stereo mode, eye resolution, frame budget 72/90 FPS hoặc mục tiêu thiết bị. |

**Không suy từ nhãn “mobile/PC/XR” ra câu trả lời tuyệt đối.** Một game mobile màn hình 2D thuần đơn giản có thể không cần 2D Lights của URP; một game PC không nhất thiết cần HDRP. Cần xem shader, art direction, pipeline toolchain, hardware và khả năng QA thật của đội.

## 11. Khắc phục lỗi khi đổi pipeline

| Hiện tượng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| Material hồng | Shader viết cho pipeline khác, compile lỗi, thiếu variant. | Xem shader/Console và material converter; thay shader phù hợp. |
| Đổi Graphics Settings nhưng hình không đổi | Quality Level đang override pipeline asset. | Kiểm tra Graphics **và** Quality cho target platform. |
| Game Android tối hơn PC | Color space, tonemapping, exposure, shader/texture format khác. | So player build và reference screenshot; kiểm tra Volume, lighting. |
| UI hoặc particle biến mất | Shader transparency/renderer path hoặc camera stacking sai. | Kiểm tra materials, render queue, UI camera/renderer. |
| Shader Graph không chạy ở Built-in | Graph được tạo cho URP/HDRP target. | Sử dụng pipeline tương ứng hoặc shader khác. |
| Mobile tụt FPS dù chuyển URP | Render scale cao, shadows, overdraw, shader, post-processing. | GPU Profiler, Frame Debugger, giảm một feature mỗi lần. |
| HDRP đẹp trên máy dev nhưng không chạy thiết bị | Nền tảng/API/GPU không được package hỗ trợ hoặc cấu hình quá nặng. | Kiểm tra support matrix và hardware target trước migration. |
| Deferred ngốn memory | G-buffer/intermediate targets; resolution quá cao. | Đo RT memory, render path và băng thông. |
| Custom outline/decal bị mất | API render pass/feature khác; depth/normal data chưa có. | Port feature theo version URP/HDRP, bật texture/pass cần thiết. |
| FPS tốt nhưng shader lỗi trong release build | Shader stripping/variants, pipeline mismatch theo quality/platform. | Test player build, kiểm tra shader variant collection/build logs. |
| Đổi quality gây hành vi không đồng nhất | Mỗi quality level dùng asset/renderer/feature khác. | In log active pipeline, kiểm tra tất cả quality được ship. |
| VFX không khớp sau migration | Shader/material và sorting hoặc HDR/color/exposure khác. | Kiểm tra VFX trong scene chính, không chỉ scene test. |

## 12. Bài thực hành quyết định pipeline

**Bối cảnh giả định:** Nhóm phát triển game hành động 3D `ForestArena` bằng Unity, phát hành **Android phổ thông và PC**, đồ họa stylized, nhiều cây và bụi có transparency, 15 enemy đồng thời, một directional light có bóng, một số hiệu ứng skill và UI HUD. Nhóm cần **30 FPS trên điện thoại thấp nhất**, ưu tiên 60 FPS trên PC. Dự án **mới**, không có shader Built-in legacy bắt buộc; nhóm có hai tuần chuẩn bị render pipeline trước khi làm nhiều asset.

Trưởng nhóm muốn chọn một trong **Built-in, URP, HDRP**, nhưng không muốn kết luận bằng cảm tính. Nhóm có thể dựng một scene mẫu và đo trên thiết bị thật.

**Yêu cầu:**

1. Liệt kê ít nhất **bốn điều kiện bắt buộc** để lọc pipeline; đề xuất shortlist và giải thích vì sao không đưa mọi pipeline vào vòng benchmark.
2. Nêu ít nhất **năm yếu tố của scene** có thể làm CPU/GPU nặng, ngay cả khi đã chọn URP.
3. Viết sơ đồ cấu hình **Graphics → Quality → URP Asset → Renderer**, chỉ ra nơi cần kiểm tra khi PC/Android cho kết quả khác nhau.
4. Thiết kế **hai build so sánh** với chất lượng hình ảnh đủ tương đương và cùng tuyến camera; liệt kê ít nhất sáu metric sẽ thu.
5. Sử dụng bảng giả định: Built-in p95 **31 ms**, URP p95 **27 ms** trên Android thấp nhất; cả hai đạt visual check. Tính mục tiêu thời gian mỗi frame ở 30 FPS và nêu ứng viên ưu tiên theo dữ liệu, đồng thời cho biết **một tình huống** phải trì hoãn quyết định.
6. Nêu kế hoạch migration/rollback nếu sau đó nhóm thêm plugin chỉ có shader Built-in hoặc bắt buộc dùng một custom screen-space effect chưa có bản URP.

### Gợi ý tự đối chiếu

- Target Android phổ thông là điều kiện loại trừ các pipeline không hỗ trợ/không phù hợp. **URP là ứng viên chính**, Built-in chỉ làm baseline nếu nhóm muốn so sánh; HDRP không phải shortlist thông dụng cho thiết bị này.
- GPU có thể bị giới hạn bởi transparency/alpha overdraw của tán cây, shadows, particles, UI và post-processing. CPU có thể nặng do draw submission, culling, physics/AI/animation; đừng quy tất cả cho render pipeline.
- Kiểm tra asset mặc định của **Graphics**, override trong **Quality Settings**, URP Asset/Renderer Features và pipeline hoạt động thực trên Android; log `SystemInfo.graphicsDeviceType`.
- 30 FPS → `1000 / 30 ≈ 33,33 ms/frame`. URP p95 27 ms tốt hơn Built-in 31 ms **trong phép thử giả định**, có khoảng dự phòng p95 lớn hơn, nhưng vẫn cần kiểm tra memory, visual regression, plugin compatibility và frame spikes.
- Nếu custom effect hoặc shader plugin không có bản URP, nhóm phải ước lượng chi phí port, làm spike, so với lợi ích đã đo và duy trì đường rollback; không tự chuyển mọi material rồi commit không review.

## 13. Checklist ra quyết định

- [ ] Đã xác định **nền tảng và GPU/Graphics API tối thiểu**, mục tiêu FPS cùng ngân sách bộ nhớ.
- [ ] Có **art direction**, tính năng hình ảnh bắt buộc và danh sách shader/plugin quan trọng.
- [ ] Đã loại pipeline **không hỗ trợ điều kiện bắt buộc** trước khi chấm điểm chủ quan.
- [ ] Không mặc định Built-in nhanh hơn, URP nhẹ hơn hay HDRP đẹp hơn trong mọi cấu hình.
- [ ] Đã kiểm tra Render Pipeline Asset trong **Graphics và Quality Settings** cho từng build target.
- [ ] Có danh sách material/shader/VFX/lighting/camera cần migration khi đổi pipeline.
- [ ] Nếu dùng URP, đã chọn renderer path/feature phù hợp (2D, Forward/Forward+/Deferred theo phiên bản).
- [ ] Đã xác minh shader, transparency, shadows, Volumes và render pass trong **player build**.
- [ ] Phép thử giữ scene, resolution, chất lượng mong muốn và route đại diện **tương đương**.
- [ ] Đã đo CPU main/render thread, GPU, p95/p99 frame time, memory, build size và chất lượng hình ảnh.
- [ ] Có kết quả từ **thiết bị yếu nhất** phải hỗ trợ, không chỉ Unity Editor.
- [ ] Migration được thử trên branch/snapshot, có audit, visual regression, QA và đường rollback.
- [ ] Quyết định được ghi thành một **ngắn gọn architectural decision record**: lựa chọn, bằng chứng, đánh đổi và điều kiện xem lại.

**Ghi nhớ:** **Built-in** có thể hợp lý cho dự án legacy đang ổn định; **URP** thường là ứng viên đầu tiên cho game mới đa nền tảng, đặc biệt mobile/stylized; **HDRP** dành cho yêu cầu hình ảnh cao trên phần cứng được hỗ trợ. Không chọn bằng nhãn marketing: hãy **lọc theo platform/tính năng bắt buộc, đo trên scene thật và thiết bị thật, rồi tính chi phí shader/asset/migration**.

## Tài liệu tham khảo chính thức

- [Unity Manual — Render pipelines](https://docs.unity3d.com/Manual/render-pipelines.html): tổng quan Built-in, URP và HDRP.
- [Unity Manual — Choose a render pipeline](https://docs.unity3d.com/Manual/render-pipelines-feature-comparison.html): so sánh tính năng và lựa chọn theo yêu cầu (đường dẫn có thể khác theo Unity version).
- [Unity Manual — Scriptable Render Pipeline](https://docs.unity3d.com/Manual/ScriptableRenderPipeline.html): khái niệm SRP và asset cấu hình.
- [Unity URP Manual](https://docs.unity3d.com/Packages/com.unity.render-pipelines.universal@17.0/manual/index.html): URP Asset, Universal Renderer, render paths, lighting và performance.
- [Unity HDRP Manual](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/index.html): HDRP, tính năng đồ họa và platform support.
- [Unity Scripting API — GraphicsSettings.currentRenderPipeline](https://docs.unity3d.com/ScriptReference/Rendering.GraphicsSettings-currentRenderPipeline.html): truy xuất SRP asset đang được dùng.
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): kiểm tra draw calls, passes và trạng thái render.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU, GPU, memory và frame time.

> Package/feature/platform support của URP và HDRP thay đổi theo Unity version. Trước khi quyết định kỹ thuật hoặc chuyển pipeline, cần tra **ma trận hỗ trợ của đúng phiên bản Editor và packages đang sử dụng**; những đường dẫn tài liệu package ví dụ ở đây phải được đối chiếu với bản dự án thật.
