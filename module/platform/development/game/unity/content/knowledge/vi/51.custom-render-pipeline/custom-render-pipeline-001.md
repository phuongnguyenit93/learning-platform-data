# Chọn giữa thêm Renderer Feature cho URP và viết một Scriptable Render Pipeline riêng

## Mục tiêu học tập

Một game Unity muốn tạo hiệu ứng viền phát sáng cho kẻ địch bị khóa mục tiêu, che vật thể sau tường hoặc đổi cách xử lý một số lượt vẽ. Nhóm đồ họa đề xuất hai hướng: **thêm Renderer Feature vào Universal Render Pipeline (URP)**, hoặc **viết một Scriptable Render Pipeline (SRP) riêng từ đầu**. Cả hai đều có chữ “scriptable” và đều can thiệp đường dựng hình, nhưng **quyền sở hữu, rủi ro tích hợp và chi phí duy trì khác nhau rất lớn**.

Bài thuộc chương **Tự viết render pipeline** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject/prefab, lập trình hành vi với C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **ra quyết định kiến trúc rendering** trước khi nhóm đầu tư xây hệ thống mới.

Sau bài học, bạn có thể:

1. Phân biệt **URP Asset**, **Renderer Data**, **ScriptableRendererFeature**, **ScriptableRenderPass**, **Render Graph**, **RenderPipelineAsset** và **RenderPipeline**.
2. Xác định vấn đề nào có thể giải bằng **shader/material, Full Screen Pass, Render Objects** hoặc một Renderer Feature do mình viết.
3. Nhận biết khi nào cần thay **toàn bộ chính sách dựng hình** thay vì thêm một pass.
4. Ước lượng các trách nhiệm phải tự gánh khi viết SRP: camera, culling, draw, depth, lighting, shadows, transparency, batching, XR, UI và debugging.
5. Viết mẫu Renderer Feature URP dùng **`RecordRenderGraph`**, khai báo input/output thông qua Render Graph.
6. Viết mẫu SRP tối thiểu với **`RenderPipelineAsset.CreatePipeline`** và **`RenderPipeline.Render`**.
7. Hiểu vì sao SRP tối thiểu **không mặc nhiên có các chức năng tương đương URP**.
8. Lập phương án so sánh chức năng/hiệu năng và đưa ra quyết định **URP extension / custom SRP / không cần code mới**.
9. Kiểm camera stacking, MSAA, HDR, depth, post-processing, Scene View, shader variants và các thiết bị đích.
10. Thử nghiệm với số liệu được khai báo rõ là giả định, không nhầm phép tính lý thuyết với GPU profiling thật.

> **Nguyên tắc chọn:** nếu chỉ cần **một vài lượt dựng hình hoặc hiệu ứng bổ sung**, ưu tiên giữ URP và mở rộng ở điểm thích hợp. Chỉ đầu tư **SRP riêng** khi các ràng buộc cốt lõi không thể giải quyết hợp lý bằng các extension hiện có và nhóm chấp nhận **duy trì cả một hệ thống rendering**.

---

## 1. Đặt các thuật ngữ vào đúng tầng

| Thành phần | Chức năng | Ai sở hữu trong dự án dùng URP? |
| --- | --- | --- |
| **Unity SRP API** | Nền API C# giúp xây render loop, điều phối lệnh GPU. | Unity cung cấp lớp lõi. |
| **Universal Render Pipeline (URP)** | Một render pipeline hoàn chỉnh xây trên SRP; cung cấp rendering, lighting, shadows, camera, shader workflow. | Unity phát triển, nhóm cấu hình/mở rộng. |
| **URP Asset** | Thiết lập global như HDR, MSAA, shadow quality, renderer selection. | Nhóm cấu hình; URP sử dụng. |
| **URP Renderer Data** | Thiết lập renderer cụ thể và danh sách Renderer Features. | Nhóm cấu hình; URP thực thi. |
| **`ScriptableRendererFeature`** | Tạo và enqueue pass để thêm hành vi vào một URP renderer. | Nhóm viết phần mở rộng; URP vẫn giữ render loop. |
| **`ScriptableRenderPass`** | Định nghĩa một hoặc nhiều công đoạn vẽ/copy/tính toán được URP gọi tại injection point. | Nhóm sở hữu pass. |
| **Render Graph** | Mô tả dependency giữa passes và tài nguyên; hệ thống lên lịch và quản lý lifetime tài nguyên. | URP + Core RP quản lý framework, nhóm khai báo pass. |
| **`RenderPipelineAsset`** | Asset cấu hình/factory tạo pipeline instance. | Nếu tự viết SRP, **nhóm** sở hữu. |
| **`RenderPipeline`** | Chính render loop: nhận cameras, cull, setup target, draw và submit. | Nếu tự viết SRP, **nhóm** sở hữu. |
| **Custom shader / Shader Graph** | Định nghĩa cách vật liệu hoặc full-screen effect được tô màu. | Không nhất thiết phải đổi pipeline. |

**Renderer Feature không phải SRP riêng.** Nó chạy **bên trong URP**, kế thừa URP camera culling, renderer scheduling và nhiều công cụ sẵn có. SRP tự viết thì chịu trách nhiệm quyết định **có vẽ scene như thế nào ngay từ đầu**.

### Render pipeline không phải C# MonoBehaviour

- `Update()` của `MonoBehaviour` phục vụ logic gameplay/render-facing scripts, không phải nơi vẽ trực tiếp toàn bộ geometry.
- `CommandBuffer` lên lịch graphics commands; nó không phải hàm “render tất cả” tự động.
- Một pass có thể truy cập texture hiện tại theo đúng điểm chèn, nhưng **không đồng nghĩa có quyền thay mọi quyết định culling/lighting của URP**.
- Unity **Built-in Render Pipeline** không giống URP và cũng không phải tự viết SRP.
- HDRP cũng là SRP được Unity cung cấp; nếu nhu cầu thực tế là hình ảnh cao cấp trên PC/console, hãy đánh giá HDRP thay vì mặc định viết pipeline mới.

Nguồn: [Unity 6 — Render pipelines overview](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/overview), [Scriptable Render Pipeline fundamentals](https://docs.unity.cn/6000.1/Documentation/Manual/ScriptableRenderPipeline.html).

## 2. Sơ đồ ra quyết định từ nhu cầu đến giải pháp

~~~mermaid
flowchart TD
    A["Yêu cầu đồ họa mới"] --> B{"Chỉ cần đổi vật liệu/shader?"}
    B -- Có --> C["Material / Shader Graph / Volume"]
    B -- Không --> D{"URP có Renderer Feature dựng sẵn?"}
    D -- Có --> E["Render Objects / Full Screen Pass"]
    D -- Không --> F{"Thêm pass mới và dùng được render loop URP?"}
    F -- Có --> G["Custom ScriptableRendererFeature + Render Graph"]
    F -- Không --> H{"Yêu cầu thực sự thay core render loop?"}
    H -- Chưa rõ --> I["Làm prototype URP và đo ràng buộc"]
    H -- Có --> J{"Nhóm có năng lực & ngân sách bảo trì SRP?"}
    J -- Không --> K["Điều chỉnh thiết kế / đánh giá pipeline có sẵn"]
    J -- Có --> L["Prototype custom SRP trên branch riêng"]
    L --> M{"Đạt feature parity và target performance?"}
    M -- Không --> K
    M -- Có --> N["Review kiến trúc & migration plan"]
~~~

Đây là **cây quyết định**, không phải “mỗi yêu cầu đặc biệt đều phải đi tới SRP riêng”. Thực tế, nhiều hiệu ứng game được giải bằng **material override**, Shader Graph, Full Screen Pass hoặc một custom pass.

### Ba câu hỏi hữu ích trước khi viết code

1. **Cần thay đổi cái gì?** Một hiệu ứng fullscreen, một nhóm vật thể, hay toàn bộ pipeline scheduling?
2. **Cần chạm vào cái gì?** Camera color/depth/normals/motion vectors; hay culling/shadow atlas/light loop/deferred renderer?
3. **Ai phải bảo trì?** Một pass vài chục dòng; hay một rendering framework phải được cập nhật qua mỗi Unity/graphics API/platform?

**Chỉ khi trả lời câu 1 và 2 cho thấy URP không còn đáp ứng được**, mới cân nhắc thật sự tới câu 3.

## 3. Bảng so sánh hai phương án chính

| Tiêu chí | **Renderer Feature trên URP** | **Custom SRP riêng** |
| --- | --- | --- |
| Phạm vi kiểm soát | Thêm/sửa các pass tại điểm URP hỗ trợ, truy cập frame resources được cung cấp. | Tự điều phối cả render loop và nhiều chính sách nền. |
| Culling/lighting/shadows | URP vẫn quản lý mặc định; mở rộng theo extension points. | Tự xây hoặc tích hợp tương đương. |
| Camera, post-processing, XR | Kế thừa phần lớn hành vi URP, nhưng custom pass vẫn cần test. | Tự hỗ trợ hoặc tuyên bố không hỗ trợ theo product. |
| Render Graph | Là API mặc định của custom pass mới ở Unity 6 URP. | Có thể chọn Core Render Graph hoặc các API SRP khác; **không tự được URP graph**. |
| Material và shader có sẵn | URP Lit/Unlit/Shader Graph chủ yếu tiếp tục hoạt động. | Shader pass tags, lighting keywords và material workflow cần tương thích riêng. |
| Tác động đến project | Thêm Renderer Feature vào đúng Renderer Data và camera path. | Đổi active RenderPipelineAsset, ảnh hưởng tất cả scenes, cameras, materials. |
| Khả năng thử nghiệm | Dễ bật/tắt feature để A/B cùng URP. | So sánh khó hơn vì baseline visuals/feature parity khác nhau. |
| Chi phí bảo trì | Theo dõi API URP/Render Graph của pass. | Theo dõi SRP Core, GPUs, platform, shader/toolchain và toàn bộ hệ pipeline. |
| Tốc độ có sản phẩm đầu | Nhanh cho outline/blur/target mask/post effect. | Chậm: trước hết phải dựng được một frame đúng. |
| Rủi ro migration | Tương đối cục bộ, nhưng vẫn có camera/hardware compatibility. | Cao: assets, shaders, VFX, lighting, scenes, UI, build variants. |

**Renderer Feature không tự “nhanh hơn” SRP riêng trong mọi game.** Tốc độ phụ thuộc **chi phí pass, số render targets, bandwidth, draw calls, shader, overdraw, cache, resolution, thiết bị**. Một custom SRP chỉ vẽ unlit cube có thể nhanh vì **đã bỏ lighting, shadows và post FX**; so nó với URP có đủ tính năng rồi khẳng định “SRP tốt hơn” là sai phép so.

## 4. Yêu cầu nào nên đi theo hướng nào?

| Nhu cầu trong dự án Unity | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Đổi màu khi HP thấp, desaturate, vignette đơn giản | Shader/Volume/Full Screen Pass URP. | Không cần điều khiển culling/lighting. |
| Vẽ lớp outline quanh tương tác | Render Objects + material hoặc custom feature. | Cần vài passes/camera textures. |
| Vẽ kẻ địch xuyên tường theo layer | Render Objects hoặc custom render pass, có depth policy rõ. | URP đã có opaque/transparency và camera. |
| Ghi texture mask của một nhóm vật thể | Custom Renderer Feature + Render Graph. | Tạo render target/pass tùy chỉnh. |
| Compute pass cho hiệu ứng hạt hoặc temporal | URP Render Graph, kiểm API/async compute và target support. | Vẫn dùng URP cho phần lớn scene. |
| Thay thuật toán shadow hoàn toàn | Thử xem URP có extension phù hợp; nếu cần thay light/shadow scheduling nền, đánh giá SRP riêng. | Chi phí tự làm light culling/shadow atlas cao. |
| Renderer nghiên cứu cực tối giản, không cần URP lighting | **Custom SRP prototype**. | Có thể loại bỏ nhiều tính năng có chủ đích. |
| Engine sản phẩm với pipeline vật liệu/lighting độc quyền khác hẳn URP | Custom SRP sau proof-of-concept và phê duyệt chi phí. | Cần kiểm soát sâu và ownership dài hạn. |
| Game 2D sprite có hiệu ứng đặc biệt | Trước hết đánh giá **URP 2D Renderer**, Shader Graph, 2D lighting. | Custom SRP rất dễ phá SpriteRenderer/2D lighting. |
| Dự án VR/multiview và hiệu ứng post riêng | URP feature có hỗ trợ XR; profile XR path. | SRP riêng không tự cung cấp XR single-pass. |

**Đừng đi thẳng tới SRP vì từ khóa “custom”.** Một sản phẩm đồ họa lạ vẫn có thể xây rất tốt trên những cổng URP cung cấp.

## 5. URP không chỉ có một cách mở rộng

### 5.1. Các giải pháp ít mã nhất

- **Shader/material:** khi cần đổi pixel của vật thể do URP đã vẽ.
- **Volume + post-processing có sẵn:** khi vấn đề là effect toàn màn như bloom/color adjustments.
- **Render Objects Renderer Feature:** chọn vật thể theo layer, render queue, shader tags và override material/depth/stencil theo capabilities của phiên bản.
- **Full Screen Pass Renderer Feature:** sử dụng material/shader ở injection point, phù hợp desaturation, blur đơn giản, edge detection hoặc overlay.
- **Custom ScriptableRendererFeature + ScriptableRenderPass:** khi built-in features không diễn đạt được cả chuỗi pass/dependencies.

**Không phải mọi camera texture luôn sẵn có.** Nếu cần depth, normals hoặc motion vectors, hãy khai báo đúng yêu cầu; yêu cầu thêm các texture đó có thể kích hoạt **extra prepass/copy**, tăng bandwidth/CPU/GPU.

### 5.2. Full Screen Pass trong Inspector

Trong Unity 6 URP, một Full Screen Pass Renderer Feature có các lựa chọn như:

| Thuộc tính | Ý nghĩa | Chi phí/rủi ro |
| --- | --- | --- |
| **Injection Point** | Before Rendering Transparents, Before Rendering Post Processing, After Rendering Post Processing. | Effect thay đổi nếu chạy trước hay sau transparents/post. |
| **Pass Material** | Shader Graph Fullscreen hoặc SRP Blit Shader Material. | Shader phải dùng đúng camera color convention; không gắn Lit material tùy tiện. |
| **Requirements: Color/Depth/Normal/Motion** | Bảo đảm nguồn texture cần thiết được tạo. | Có thể thêm opaque copy, depth/normal/motion pass. |
| **Fetch Color Buffer** | Lấy màu tại thời điểm pass để shader dùng. | Có thể đòi intermediate/copy; không nhất thiết trùng `Opaque Texture`. |
| **Bind Depth-Stencil** | Cho pass truy cập depth/stencil. | Có ảnh hưởng hiệu năng; chỉ bật khi cần. |

**Nếu một Full Screen Pass cho ra đúng ảnh với ngân sách đạt**, không cần tự tạo `ScriptableRendererFeature`. Đây là lựa chọn có chi phí sở hữu thấp hơn.

Nguồn: [Full Screen Pass Renderer Feature](https://docs.unity.com/en-us/engine/6000.0/manual/post-processing-and-full-screen-effects/urp/custom-post-processing/renderer-feature-full-screen-pass).

## 6. Unity 6 URP: Render Graph và Compatibility Mode

Unity 6/URP 17 chuyển custom pass mới sang **Render Graph**. Trong Render Graph, bạn **không tự giả định thứ tự tất cả GPU commands** mà khai báo:

1. Các texture/buffer mà pass **đọc**.
2. Các texture/buffer mà pass **ghi**.
3. Các render/compute/blit operations phụ thuộc vào chúng.
4. Những kết quả nào được pass sau dùng, tránh lãng phí pass không được sử dụng.

URP có thể lên lịch, tái sử dụng resource hoặc loại pass không cần thiết theo dependency graph. **Render Graph không miễn phí** và không tự biến shader chậm thành shader nhanh; bạn vẫn chịu trách nhiệm băng thông, overdraw và vật liệu.

### 6.1. API cần nhận diện

~~~text
ScriptableRendererFeature
 ├─ Create()
 └─ AddRenderPasses(renderer, ref renderingData)
       └─ renderer.EnqueuePass(customPass)

ScriptableRenderPass
 ├─ renderPassEvent             (điểm chèn)
 ├─ requiresIntermediateTexture (khi cần đọc camera color)
 └─ RecordRenderGraph(renderGraph, frameData)
       ├─ frameData.Get<UniversalResourceData>()
       ├─ TextureHandle nguồn/đích
       ├─ khai báo pass + texture dependencies
       └─ renderGraph.AddBlitPass(...) hoặc AddRasterRenderPass(...)
~~~

**`RecordRenderGraph` không phải nơi chạy `Graphics.Blit` lên camera back buffer bằng cách truy cập texture tùy ý.** Đối với một pass hậu xử lý, thường phải **đọc từ texture A và ghi ra B**, rồi cập nhật resource hoặc chuyển B vào pipeline đúng cách. Đọc/ghi cùng một texture mà không hiểu API có thể vi phạm hazards và cho kết quả sai.

### 6.2. Compatibility Mode

Unity 6 vẫn có **Compatibility Mode (Render Graph Disabled)** cho custom passes kiểu cũ dựa trên `Execute`/`CommandBuffer` và các API legacy. Tuy nhiên:

- Unity khuyến nghị **Render Graph cho custom features mới**.
- Nhánh không dùng Render Graph **không còn được Unity tiếp tục phát triển/cải tiến** như nhánh mới.
- Một project URP cũ được nâng cấp lên Unity 6 có thể tự bật compatibility để giữ code cũ hoạt động.
- **Không viết một sample `Execute` rồi khẳng định chạy trong Render Graph mặc định.**
- Nếu đang chuyển đổi code cũ, cần test cả kết quả ảnh và lifetime của các RTHandles/RenderTargets.

Đường menu có thể khác theo Unity patch: thường nằm ở **Project Settings > Graphics > Pipeline Specific Settings > URP > Render Graph/Compatibility Mode**. Kiểm đúng phiên bản Editor thay vì đoán vị trí từ hướng dẫn cũ.

Nguồn: [Upgrade to URP 17](https://docs.unity.cn/Manual/urp/upgrade-guide-unity-6.html), [Compatibility Mode](https://docs.unity.cn/Manual/urp/compatibility-mode.html).

## 7. C# mẫu A — Renderer Feature dùng Render Graph

Ví dụ sau thêm **một pass toàn màn** vào URP, đọc camera color, áp material và đưa kết quả cho các pass sau. Mục tiêu học là **cấu trúc Feature–Pass–Render Graph**, không tự viết shader desaturation. Tạo Material bằng **SRP Blit Shader** hoặc shader fullscreen tương thích URP; chỉnh shader/material để hiệu ứng có thể nhìn thấy.

**Điều kiện mẫu:**
- Unity 6, **URP 17** với **Render Graph enabled**.
- Renderer Data là **Universal Renderer (Forward)**, không áp mù cho URP 2D Renderer.
- Chỉ dùng một **Game Camera**, không camera stacking, XR hoặc overlay camera trong bước đầu.
- **MSAA off** để tập trung vào pass và resource; HDR/resolution được kiểm riêng.
- Đặt injection point `BeforeRenderingPostProcessing`, shader pass index 0.
- Material đã được tạo và lưu thành asset, không tạo mới mỗi frame.

Tạo `SingleBlitRendererFeature.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.RenderGraphModule;
using UnityEngine.Rendering.RenderGraphModule.Util;
using UnityEngine.Rendering.Universal;

public sealed class SingleBlitRendererFeature
    : ScriptableRendererFeature
{
    [SerializeField] private Material fullScreenMaterial;

    private SingleBlitPass pass;

    public override void Create()
    {
        pass = new SingleBlitPass();
        pass.renderPassEvent =
            RenderPassEvent.BeforeRenderingPostProcessing;

        pass.Setup(fullScreenMaterial);
    }

    public override void AddRenderPasses(
        ScriptableRenderer renderer,
        ref RenderingData renderingData)
    {
        if (pass == null || fullScreenMaterial == null)
            return;

        // Demo chỉ áp cho Game Camera.
        // Scene View, preview và overlay phải test riêng.
        if (renderingData.cameraData.cameraType !=
            CameraType.Game)
            return;

        renderer.EnqueuePass(pass);
    }

    private sealed class SingleBlitPass : ScriptableRenderPass
    {
        private Material material;

        public void Setup(Material effectMaterial)
        {
            material = effectMaterial;

            // Đọc current camera color, nên cần
            // intermediate color texture, không đọc
            // trực tiếp back buffer như texture input.
            requiresIntermediateTexture = true;
        }

        public override void RecordRenderGraph(
            RenderGraph renderGraph,
            ContextContainer frameData)
        {
            if (material == null)
                return;

            UniversalResourceData resources =
                frameData.Get<UniversalResourceData>();

            if (resources.isActiveTargetBackBuffer)
            {
                // Không được sample back buffer
                // như texture nguồn tại điểm này.
                return;
            }

            TextureHandle source =
                resources.activeColorTexture;

            if (!source.IsValid())
                return;

            TextureDesc destinationDesc =
                renderGraph.GetTextureDesc(source);

            destinationDesc.name =
                "SingleBlitCameraColor";
            destinationDesc.clearBuffer = false;

            TextureHandle destination =
                renderGraph.CreateTexture(destinationDesc);

            var parameters =
                new RenderGraphUtils.BlitMaterialParameters(
                    source, destination, material, 0);

            renderGraph.AddBlitPass(
                parameters, "Single Fullscreen Blit");

            // Các pass sau tham chiếu cameraColor
            // sẽ đọc texture đã xử lý, không cần
            // thêm một blit copy-back trong demo.
            resources.cameraColor = destination;
        }
    }
}
~~~

### Hướng dẫn nối vào scene

1. Tạo một project URP Unity 6 test độc lập hoặc clone branch, không thay pipeline của project production đang chạy.
2. Tạo material từ **SRP Blit Shader**; nếu muốn thấy khác biệt, chỉnh shader (ví dụ đưa output sang grayscale). Một shader copy nguyên ảnh có thể khiến pass “đã chạy” nhưng không nhìn thấy hiệu ứng.
3. Tạo script `SingleBlitRendererFeature.cs`, đợi compile và xem Console.
4. Mở **Renderer Data Asset** thực mà camera dùng; không nhầm với URP Asset tổng.
5. Trong Inspector, **Add Renderer Feature**, thêm `SingleBlitRendererFeature` và gán material.
6. Kiểm active renderer của Camera/Quality. Một feature thêm vào Renderer Data **khác** sẽ không ảnh hưởng game camera đang thử.
7. Mở **Render Graph Viewer** và **Frame Debugger** kiểm pass có được record/thực thi, source/destination texture hợp lệ.
8. Bật/tắt feature; capture ảnh cùng camera để so sánh.
9. Profile GPU frame time và bandwidth trên device thật; không suy hiệu năng từ Scene View.

### Phân tích code

- `Create()` chạy khi feature tạo/reload hoặc thay đổi cấu hình liên quan; nó **không** là callback mỗi frame.
- `AddRenderPasses` được URP gọi theo camera; code kiểm `Game Camera` rồi enqueue một pass. Không enqueue nếu material null.
- `RecordRenderGraph` **khai báo** pass trong graph, chứ không tự gọi `context.Submit()`.
- `UniversalResourceData.activeColorTexture` là texture nguồn; nếu active target là back buffer, code **bỏ qua** vì không được sample như texture thường.
- `requiresIntermediateTexture=true` yêu cầu URP dùng intermediate color khi cần; **có chi phí** copy/băng thông/VRAM tùy đường dựng hình.
- `renderGraph.GetTextureDesc(source)` lấy đặc tính của source để tạo texture tạm qua graph, không giữ một `RenderTexture` permanent cho mỗi frame.
- `AddBlitPass` khai báo đọc từ source và ghi destination bằng material pass 0.
- `resources.cameraColor = destination` chuyển nguồn color mà các pass sau dùng. Đây là một tối ưu tránh **copy-back blit** trong ví dụ.

**Ràng buộc quan trọng:** cách thay `resources.cameraColor` có **caveat với camera stacking, render targets persistent qua camera/frame, XR và các camera đặc biệt**. Unity sample đề cập việc có thể cần quản lý `RTHandle`/lifetime riêng. **Không trình bày đoạn code này là renderer feature production-ready cho mọi camera**. Test camera stacking, overlay, RenderTexture và các frame resources trước khi đưa vào game.

### Khi mã không compile

Thường do nhầm phiên bản URP/Unity, thiếu `com.unity.render-pipelines.universal`, asmdef thiếu reference, hoặc lấy sample của **Compatibility Mode/URP cũ**. Hãy xác minh **package version đã pin trong Package Manager** và API của version đó; không sửa bằng cách bật Compatibility Mode rồi vẫn giữ `RecordRenderGraph` như thể hai đường giống nhau.

Nguồn: [Unity 6 — inject a pass with Renderer Feature](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/inject-a-render-pass/inject-a-pass-using-a-scriptable-renderer-feature), [Render Graph blit](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/render-graph/blit), [Unity Graphics sample — BlitAndSwapColorRendererFeature](https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.universal/Samples~/URPRenderGraphSamples/BlitWithMaterial/BlitAndSwapColorRendererFeature.cs).

## 8. Các sai lầm khi triển khai Renderer Feature

| Triệu chứng | Giả thuyết | Cách kiểm |
| --- | --- | --- |
| Không thấy thay đổi | Material/shader copy nguyên ảnh hoặc gán nhầm Renderer Data. | Renderer selected trên Camera; Frame Debugger, shader output. |
| Camera Game đúng, Scene View khác | Code cố ý filter `CameraType.Game`. | Bỏ filter khi cần nhưng test Editor/preview. |
| Đen màn hình sau blit | Shader không đọc `_BlitTexture` phù hợp, wrong pass, target lỗi. | SRP Blit Shader template, source/dest, shader variants. |
| Không có pass trong graph | Feature disabled/null material/URP khác renderer. | Log một lần ở cấu hình, mở Render Graph Viewer. |
| Chỉ lỗi trên mobile | HDR/MSAA/format/fetch/XR/backend khác. | Capture target Player, test textures và frame timings. |
| Lỗi đọc back buffer | Injection quá muộn hoặc không có intermediate texture. | Check `isActiveTargetBackBuffer`, event và `requiresIntermediateTexture`. |
| Mất camera stack | Reassign cameraColor làm sai persistent buffer semantics. | Thiết kế camera stack path, dùng sample/correct RTHandle lifecycle. |
| Performance giảm dù pass “rất ngắn” | Extra full-screen read/write, copy, MSAA resolve. | GPU time, memory bandwidth, tile GPU, attachment/dependency. |
| Trong Editor chạy, build shader hồng | Shader stripping, asset reference, variant không được include. | Build log, shader variant settings, Player capture. |
| Pass có nhưng biến mất khỏi viewer | Render Graph cull pass vì output không được dùng. | Trace resource dependencies, output assignment. |
| UI cũng bị đổi màu không mong muốn | Injection sau UI compositing/camera stacking. | Chọn injection point và camera type phù hợp. |

**Không dùng một TextureHandle từ frame trước**: Render Graph quản lý lifetime theo graph/frame. Nếu cần history texture temporal, dùng cơ chế persistent resource và ownership phù hợp, không cache `TextureHandle` vào field rồi dùng ở frame sau.

## 9. Chi phí một pass fullscreen: tính trước nhưng phải đo sau

Giả sử pass dùng một texture color tạm có độ phân giải **1920×1080** và format **RGBA16F** (8 byte/pixel), không MSAA:

\[
1920\times1080\times8
=16\,588\,800\ \text{byte}
\approx15{,}82\ \text{MiB}.
\]

Tức **một** texture cùng kích cỡ/format có kích thước thô khoảng **15,82 MiB**. Để so với RGBA8 (4 byte/pixel):

\[
1920\times1080\times4
=8\,294\,400\ \text{byte}
\approx7{,}91\ \text{MiB}.
\]

| Thành phần giả định | Kích thước dữ liệu thô |
| --- | ---: |
| Một full-resolution RGBA16F color target | ~15,82 MiB. |
| Một full-resolution RGBA8 color target | ~7,91 MiB. |
| Hai color targets RGBA16F tồn tại đồng thời | ~31,64 MiB cho riêng 2 bề mặt color thô. |
| Depth, motion vectors, normal, MSAA, history | **Chưa tính**; có thể tăng hoặc được quản lý khác nhau. |

**Không kết luận GPU VRAM của game chắc chắn tăng đúng 15,82 MiB**. Render Graph có thể tái sử dụng bộ nhớ khi lifetimes không chồng nhau; driver có tile memory/compression/alignments, MSAA hoặc render scale; có intermediate buffer URP đã dùng sẵn; instrumentation khác nhau sẽ cho con số process VRAM khác.

### GPU bandwidth không bằng texture size

Một fullscreen pass thường đọc các texels nguồn và ghi texels đích; điều đó có thể tạo lượng truy cập bộ nhớ đáng kể, nhưng chi phí thực tế phụ thuộc:
- Tile-based GPU có giữ tài nguyên on-chip hay phải flush.
- Có downsample/upsample hoặc nhiều shader samples per pixel.
- Blend/overdraw và độ phức tạp fragment shader.
- Input color là HDR hay LDR; có depth/normals/motion đọc thêm.
- Resolution scale 0,5/0,75/1,0 và MSAA.
- Render Graph merge/cull và chất lượng driver.

Nếu frame budget là **16,67 ms** (60 FPS), một shader tốn **2 ms GPU** đã ăn khoảng \(2/16{,}67\approx12\%\) ngân sách frame; **nhưng không được khẳng định pass này tốn 2 ms khi chưa profile**.

## 10. Custom SRP: những gì bạn thực sự phải sở hữu

Viết SRP riêng thường bắt đầu bằng hai class:
- `RenderPipelineAsset` chứa cấu hình và tạo instance bằng `CreatePipeline()`;
- `RenderPipeline` triển khai `Render(ScriptableRenderContext, List<Camera>)`.

Nhưng để đạt mức thực chiến tương đương URP, còn nhiều khối việc:

| Hệ thống | SRP riêng cần nghĩ tới |
| --- | --- |
| **Camera/culling** | Camera order, clear flags, viewport, target textures, frustum/layer/LOD culling. |
| **Render passes** | Opaque, transparent, skybox, depth prepass, decals, custom passes, compositing. |
| **Lighting** | Main/additional lights, light list, probes, BRDF/PBR hoặc stylized lighting. |
| **Shadows** | Shadow maps, atlas, cascades, bias, filtering, per-light/per-object limits. |
| **Materials/shaders** | `LightMode` tags, shader variants/keywords, shader graph integration hoặc shader pipeline riêng. |
| **Post-processing** | HDR/tonemapping, bloom, AA/TAA, motion vectors, history/temporal buffers. |
| **Cameras đặc biệt** | Scene View, preview, reflection probe, UI/camera stacking, offscreen RenderTexture. |
| **GPU performance** | Batching, instancing, SRP Batcher compatibility, render graph scheduling, memory bandwidth. |
| **2D/Particles/VFX** | Sprites, Sorting Layer, particles, VFX Graph, transparency policy và extension integrations. |
| **XR/multiview** | Single-pass instanced/mesh multiview, texture array, stereo projection. |
| **Editor/tooling** | Frame Debugger markers, Render Graph Viewer nếu dùng graph, profiler integration, thumbnails. |
| **Multiplatform** | D3D/Metal/Vulkan/OpenGL ES/console GPU APIs, shader targets và device QA. |
| **Long-term upkeep** | Unity upgrades, API deprecations, plugin integrations, shader stripping và CI matrix. |

Nếu game cố ý **chỉ vẽ hình unlit opaque một camera** thì có thể bỏ nhiều tính năng, nhưng phải **ghi rõ sản phẩm không hỗ trợ** những thứ đó. **“Tự viết SRP” không phải một checkbox giúp mọi frame tự tối ưu.**

Nguồn: [Unity SRP fundamentals](https://docs.unity.cn/6000.1/Documentation/Manual/ScriptableRenderPipeline.html), [Creating a basic SRP asset and instance](https://docs.unity.cn/Manual/srp-creating-render-pipeline-asset-and-render-pipeline-instance.html).

## 11. C# mẫu B — SRP tối thiểu dùng ScriptableRenderContext

Mã sau minh họa **đầu vào camera → culling → setup → clear → draw opaque → skybox → draw transparent → submit**. Nó là **prototype giáo dục**, không phải pipeline có đầy đủ lighting, shader graph, MSAA, shadows, camera stacking và XR.

Tạo `TeachingPipelineAsset.cs`:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

[CreateAssetMenu(menuName = "Rendering/Teaching SRP Asset")]
public sealed class TeachingPipelineAsset
    : RenderPipelineAsset
{
    protected override RenderPipeline CreatePipeline()
    {
        return new TeachingPipeline();
    }
}
~~~

Tạo `TeachingPipeline.cs`:

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class TeachingPipeline : RenderPipeline
{
    // Shader pass của vật liệu phải có tag này
    // hoặc một quy tắc LightMode tương ứng.
    private static readonly ShaderTagId UnlitPass =
        new ShaderTagId("SRPDefaultUnlit");

    protected override void Render(
        ScriptableRenderContext context,
        List<Camera> cameras)
    {
        BeginContextRendering(context, cameras);

        foreach (Camera camera in cameras)
        {
            if (camera == null ||
                !camera.TryGetCullingParameters(
                    out ScriptableCullingParameters culling))
                continue;

            BeginCameraRendering(context, camera);

            CullingResults visible =
                context.Cull(ref culling);

            context.SetupCameraProperties(camera);

            // Demo luôn clear cả depth/color,
            // CHƯA phản ánh CameraClearFlags khác.
            CommandBuffer cmd =
                CommandBufferPool.Get("Teaching SRP Clear");

            cmd.ClearRenderTarget(
                true, true, camera.backgroundColor);

            context.ExecuteCommandBuffer(cmd);
            CommandBufferPool.Release(cmd);

            SortingSettings opaqueSorting =
                new SortingSettings(camera)
                {
                    criteria = SortingCriteria.CommonOpaque
                };

            DrawingSettings drawing =
                new DrawingSettings(
                    UnlitPass, opaqueSorting);

            FilteringSettings opaqueFilter =
                new FilteringSettings(
                    RenderQueueRange.opaque);

            context.DrawRenderers(
                visible, ref drawing, ref opaqueFilter);

            if (camera.clearFlags ==
                CameraClearFlags.Skybox)
            {
                context.DrawSkybox(camera);
            }

            SortingSettings transparentSorting =
                new SortingSettings(camera)
                {
                    criteria =
                        SortingCriteria.CommonTransparent
                };

            drawing.sortingSettings =
                transparentSorting;

            FilteringSettings transparentFilter =
                new FilteringSettings(
                    RenderQueueRange.transparent);

            context.DrawRenderers(
                visible, ref drawing, ref transparentFilter);

            context.Submit();

            EndCameraRendering(context, camera);
        }

        EndContextRendering(context, cameras);
    }
}
~~~

### Đưa sample vào project thử nghiệm

1. Trên **project/branch riêng**, tạo hai scripts và để Unity compile.
2. Tạo asset qua **Assets > Create > Rendering > Teaching SRP Asset**.
3. Gán vào **Project Settings > Graphics > Default Render Pipeline**. Xem **Quality Settings** có override render pipeline khác đang được chọn không.
4. Tạo scene có **một camera** và một mesh/material có **shader pass tag `LightMode=SRPDefaultUnlit`**.
5. Mở Game View; nếu chỉ thấy nền, kiểm shader pass/tag, camera culling mask và Scene View trước khi quy lỗi culling.
6. Tắt asset custom trong Graphics/Quality để quay về pipeline trước; **không giữ dự án sản xuất bị chuyển shader/rendering hồng** chỉ vì muốn thử code.
7. Chụp frame ở cả URP và prototype, ghi rõ các tính năng URP đang mất.

**Không phải URP Lit Shader nào cũng được draw bởi pipeline mẫu.** `DrawingSettings` ở đây chỉ yêu cầu pass `SRPDefaultUnlit`; URP Lit thường dùng các pass/shader variables và light setup của URP. Pipeline mẫu **không chuẩn bị URP lighting**, nên các materials/project assets có thể biến mất hoặc hiển thị sai. Đó là bằng chứng chi phí migration, không tự xem là compiler bug.

### Giới hạn kiến trúc của code SRP này

- `Render(ScriptableRenderContext, List<Camera>)` là overload phù hợp Unity 6; tài liệu cũ cũng có `Camera[]` nhưng có thể gây allocations hơn. Pin Unity patch và kiểm API khi build.
- `TryGetCullingParameters` có thể thất bại; skip camera thay vì dùng culling chưa hợp lệ.
- `SetupCameraProperties` thiết lập các shader globals theo camera, **không tự cấu hình toàn bộ lighting**.
- `CommandBufferPool.Get/Release` tránh giữ command buffer không cần; lệnh được queue tới context trước khi giải phóng.
- `ClearRenderTarget` trong demo **luôn xóa color/depth**, dù camera chỉ định Depth/Nothing. Đây là giới hạn cố ý, khiến overlay camera/multi-camera có thể sai.
- `DrawRenderers` theo `SRPDefaultUnlit` chỉ vẽ những shader passes thích hợp; cần nhiều `ShaderTagId` nếu hỗ trợ các vật liệu khác.
- `DrawSkybox` chỉ gọi cho camera Skybox; prototype chưa xử lý skybox/depth/stencil tối ưu và các target textures.
- `Begin/EndCameraRendering` và `Begin/EndContextRendering` giúp các subscriber vào SRP events; **không thay toàn bộ hỗ trợ Editor/XR**.
- `context.Submit()` ở đây được gọi từng camera theo ví dụ đơn giản, chưa tối ưu scheduling.
- Production SRP thường dùng renderer lists, Render Graph/buffer management, custom shaders, lighting/shadows và test hardware; không khuyến cáo dùng đoạn code này thay URP cho game đang phát hành.

Nguồn: [Unity 6 — RenderPipeline.Render](https://docs.unity.cn/6000.0/Documentation/ScriptReference/Rendering.RenderPipeline.Render.html), [Simple render loop](https://docs.unity.cn/6000.0/Documentation/Manual/srp-creating-simple-render-loop.html), [RenderPipelineAsset/RenderPipeline](https://docs.unity.cn/Manual/srp-creating-render-pipeline-asset-and-render-pipeline-instance.html).

## 12. Quyền sở hữu shader/material khi đổi pipeline

**Đây thường là chi phí bị bỏ sót lớn nhất.** Một game URP có thể có hàng trăm materials, Shader Graphs, particle shaders, post effects và VFX.

### 12.1. Shader pass LightMode

Trong SRP, drawing code thường chọn passes theo `ShaderTagId`. Nếu shader của vật thể **không có pass với tag phù hợp**, render loop sẽ không vẽ đúng vật đó dù mesh có tồn tại.

~~~shaderlab
// Chỉ minh họa tag của một pass.
// Đây KHÔNG phải shader hoàn chỉnh có vertex/fragment.
Pass
{
    Tags { "LightMode" = "SRPDefaultUnlit" }
    // HLSLPROGRAM ... ENDHLSL cần tự viết.
}
~~~

URP Lit vật liệu thường dựa vào các passes như `UniversalForward` hoặc các URP-specific shader properties/keywords. Copy nguyên tag **không cung cấp lighting tương đương URP**.

### 12.2. Kiểm danh sách phụ thuộc

| Asset / hệ | Câu hỏi khi dùng custom SRP |
| --- | --- |
| **URP/Lit Materials** | Shader có pass mới, biến/buffer/lighting được cấp chưa? |
| **Shader Graph** | Pipeline mới có hỗ trợ target phù hợp hay phải viết shaders riêng? |
| **SpriteRenderer/2D Lights** | Rendering order, sorting layer và 2D shadow có được tái tạo? |
| **Particles/Trail/Line** | Pass transparent, depth write, sorting và blend đúng chưa? |
| **VFX Graph** | Target pipeline có integration/shader hỗ trợ không? |
| **Decals** | Projection, depth/normals và deferred/forward policy ra sao? |
| **Reflection probes/Light probes** | Ai cung cấp probe data/keywords? |
| **UI** | Overlay/Camera/World-Space canvases có render đúng sau pipeline switch? |
| **Addressables** | Shaders/variants trong bundles tương thích pipeline mới? |
| **Third-party asset store shaders** | Có quyền/chỗ để sửa và duy trì mỗi version không? |

**Chuyển RenderPipelineAsset không biến shader theo một cách “tự động tương thích”.** Unity có tooling đổi materials khi chuyển pipeline, nhưng migration **không tương đương tự viết lại mọi shader custom và feature**.

## 13. Render Graph resource lifetime và camera cases

### 13.1. TextureHandle không phải RenderTexture bền

Render Graph `TextureHandle` mô tả một tài nguyên trong graph. Không cache handle đó sang frame sau để làm history buffer. Nếu cần temporal accumulation:

- Chọn nguồn dữ liệu/history được quản lý qua frames bằng tài nguyên persistent phù hợp.
- Chỉ rõ ai tạo, resize khi screen resolution/dynamic scaling đổi và ai dispose.
- Xử lý camera stacking, Scene View, XR eye, game camera, overlay camera tách biệt.
- Đảm bảo input/output cùng resolution, format, dimension/slices, MSAA state.

### 13.2. Injection point và thứ tự passes

| Khi chèn | Dữ liệu có thể sẵn/còn thiếu | Tác dụng điển hình |
| --- | --- | --- |
| Trước transparents | Opaque color/depth đã hoặc đang được tạo tùy event/URP settings. | X-ray/outline trước vật liệu trong suốt; cần camera depth. |
| Trước post-processing | Đã có scene color (theo pipeline), có thể cho effect trước tonemap. | Color transforms cần xử lý theo HDR. |
| Sau post-processing | Kết quả đã qua post effects; có thể là LDR/back buffer. | Overlay cuối nhưng dễ đụng back buffer và UI. |
| Camera stack overlay | Có thể chia sẻ/interact với base camera target. | Không reassign cameraColor/clear target mù quáng. |

**Tên event không bảo đảm texture cụ thể có thể đọc bất cứ lúc nào.** Kiểm `UniversalResourceData`, các active handles, URP asset settings và Render Graph Viewer ở đúng version.

### 13.3. Chẩn đoán với graph

- **Pass bị cull:** output không được dùng hoặc dependency không được declare đúng.
- **Temporary texture sai size:** dùng hardcoded 1920×1080 thay vì camera descriptor.
- **HDR artifacts:** nguồn/destination không cùng format hoặc effect viết không gian màu sai.
- **MSAA sampling error:** nguồn multisample nhưng shader/blit không thực hiện resolve thích hợp.
- **XR one eye only:** array slice/dimension/eye handling chưa đúng.
- **Camera stack corruption:** resource persistent/shared giữa cameras bị thay nhưng không quản lý lifetime.

## 14. Đo hiệu năng và xác nhận tính đúng trước khi kết luận

### 14.1. Không dùng FPS Editor làm bằng chứng cuối

Cần ít nhất ba lớp evidence:

| Công cụ | Quan sát | Giới hạn |
| --- | --- | --- |
| **Render Graph Viewer** | Tên pass, dependency, texture lifetime, pass culling/merging. | Không thay GPU frame time đo trên thiết bị. |
| **Frame Debugger** | Draw events, clear/blit và thứ tự các pass. | Có overhead khi bật; không dùng FPS đang debug làm baseline. |
| **Unity Profiler (CPU/GPU)** | Scripts/rendering/GC, GPU timings khi device hỗ trợ. | Deep Profiling/Development có overhead; phải cùng cấu hình. |
| **Platform GPU profiler** | Mobile tiling/bandwidth/overdraw/shader costs khi tools hỗ trợ. | Device/GPU-specific; tránh suy từ PC. |
| **Memory Profiler / OS tools** | Render target/native/graphics memory theo metric. | Không đồng nhất managed heap với total GPU memory. |
| **Screenshot/reference tests** | Ảnh trước/sau và các camera/quality settings. | Không định lượng performance; cần tiêu chí hình ảnh. |

### 14.2. Kế hoạch A/B có đối chứng

**A — URP baseline:** URP scene, renderer/features như hiện tại.

**B — URP + one Feature:** cùng scene/camera/quality, thêm pass cần thiết, so hình và thời gian.

**C — Minimal custom SRP:** chỉ để học kiến trúc. **Không dùng làm phép so “nhanh hơn URP”** nếu C không có cùng shadows, lighting, transparency, particles/UI/post effects.

Nếu muốn so SRP thực cho quyết định sản phẩm, phải đạt **feature parity** hoặc ghi rõ những tính năng nào **chủ động cắt bỏ**. Chỉ so GPU time sau khi visual/quality/camera/scene parity đủ hợp lý.

### 14.3. Các biến cần giữ hoặc ghi lại

- Unity Editor **patch version**, URP package version, graphics API (Vulkan/Metal/D3D), backend (IL2CPP/Mono).
- Device GPU/OS, CPU/GPU thermal state nếu có, resolution, renderScale, HDR/MSAA, SRP Batcher.
- Scene/seed, camera path, số visible renderers, số shadow-casting lights, transparency density.
- Shader variants, dynamic resolution, VSync/target frame rate, XR mode nếu có.
- P50/P95/P99 frame time, GPU render time, memory peak và số pass/copy; cùng thời gian warm-up và sample window.

**Thermal throttling chỉ là giả thuyết nếu frame time tăng**; phải có dữ liệu hệ thống/tần số/tải nền hỗ trợ trước khi quy nguyên nhân.

## 15. Tính chi phí kỹ thuật, không chỉ chi phí frame

Một quyết định custom SRP thường phải lập bảng **chi phí phát triển + bảo trì + rủi ro phát hành**.

| Khoản | Renderer Feature URP | SRP riêng |
| --- | --- | --- |
| Proof-of-concept | Một shader/pass/camera sample. | Pipeline asset, camera clear/culling/draw, shader tối thiểu. |
| Test đúng ảnh | Effect on/off, URP variants. | Tất cả camera/material/lighting/shadow paths. |
| Nâng cấp Unity | Đọc thay đổi API URP/Render Graph. | Đọc SRP Core API + tự hồi quy hệ pipeline. |
| Tài nguyên nghệ thuật | Giữ URP-compatible materials. | Có thể phải đổi/re-author shaders/materials. |
| Support mobile/console | Test pass trên GPU target. | Cần port/test toàn render feature set theo GPU target. |
| Regression khi thêm tính năng | Một số feature có thể bị ảnh hưởng. | Feature mới phải tích hợp vào render loop tự sở hữu. |

### Mẫu quyết định (giả định)

- Game dự kiến **mobile + PC**, một camera chính và UI uGUI.
- Mục tiêu là **outline kẻ địch xuyên tường** và vignette khi HP thấp.
- Team có **1 graphics programmer** phụ trách thêm, không có người chuyên shadow pipeline.
- Game dùng **URP Lit**, baked lights, shadow maps, TextMeshPro, Addressables.
- Budget giả định **60 FPS**, tức khoảng **16,67 ms/frame** cho toàn bộ frame; không có profiler data thực.

**Lựa chọn hợp lý khởi đầu:** URP **Render Objects / Full Screen Pass / custom Renderer Feature**. Tự viết SRP sẽ làm team phải phục hồi nhiều chức năng mà effect không yêu cầu thay.

**Ngoại lệ có căn cứ:** nếu demo chứng minh cần custom scheduling/culling/shader pipeline **không thể đạt qua URP extension** và việc sở hữu pipeline là đầu tư chiến lược (ví dụ renderer nghiên cứu chuyên biệt), mới duyệt prototype SRP riêng.

## 16. Kế hoạch migration an toàn

### Với URP Renderer Feature

1. Ghim Unity/URP version và chụp baseline image/GPU timings.
2. Thêm feature vào **Renderer Data cần dùng**, không thêm vào mọi renderer bất kể camera.
3. Gán shader/material asset; test compile/shader stripping theo Player build.
4. Thêm test cases camera base/overlay, HDR/MSAA, URP 2D/3D khi có.
5. Kiểm Render Graph Viewer/Frame Debugger và GPU cost.
6. Bật feature theo quality tiers nếu effect nặng, giữ fallback không cần texture phức tạp.
7. Release canary/QA theo device, đo P95/graphics memory và log lỗi.
8. Nếu lỗi, **tắt Renderer Feature** hoặc quay về asset/config cũ có kiểm soát; không xóa scene/assets.

### Với custom SRP riêng

1. Tạo **branch/project thử riêng**; không đổi pipeline toàn production project khi chưa có kế hoạch.
2. Liệt kê **must-have features** (lights, shadows, sprites, UI, XR, terrain, shaders).
3. Viết SRP skeleton + shader tương thích và test trên một thiết bị trước.
4. Implement camera/culling/opaque/transparent/clear/targets và test screenshots.
5. Thêm lighting/shadows/post FX/AA/probes theo tiêu chí sản phẩm.
6. Port materials/Shaders/Shader Graph/VFX assets và công cụ nghệ thuật.
7. Kiểm Editor Scene View/preview, streaming/Addressables, build pipeline và shader stripping.
8. So năng lực SRP với URP **cùng mức hình ảnh**; dừng đầu tư nếu không chứng minh lợi ích.
9. Ghi ownership/upkeep, support window và rollback plan.
10. Chỉ khi review chức năng và platform QA PASS mới cân nhắc chuyển active pipeline cho sản phẩm.

**Kế hoạch quay lại URP:** giữ asset/branch URP, manifest shader/material mapping, và không dùng custom SRP để ghi/chỉnh serialized assets không thể hoàn nguyên bằng cách đổi Graphics settings.

## 17. Ma trận kiểm thử lựa chọn pipeline

| ID | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| **P01** | Xác định active pipeline qua Graphics/Quality. | Biết camera đang dùng URP asset/renderer nào, không đo sai renderer. |
| **P02** | Full Screen Pass tạo effect với material. | Effect chạy đúng injection point, không sửa URP core. |
| **P03** | Feature custom material null. | Bỏ enqueue an toàn, camera không đen/exception. |
| **P04** | RecordRenderGraph tạo texture đích. | Source/dest hợp lệ, không sample back buffer. |
| **P05** | Shader output grayscale/vignette. | So screenshot A/B xác nhận thay đổi đúng. |
| **P06** | Render Graph resource dependencies. | Viewer không báo pass bất ngờ bị cull, output dùng đúng. |
| **P07** | RenderGraph Compatibility Mode bật/tắt. | Biết API nào dùng cho mỗi đường, không coi `Execute` tương đương `RecordRenderGraph`. |
| **P08** | CameraType.Game vs SceneView. | Filtering theo yêu cầu; không tác động nhầm Editor view. |
| **P09** | Base/Overlay camera stack. | Không corrupt color buffer hoặc duplicate effect; nếu unsupported phải ghi BLOCKED. |
| **P10** | MSAA 0×/4× và HDR on/off. | Không sample multisample sai, ảnh đúng và chi phí đã đo. |
| **P11** | Dynamic resolution/renderScale. | Temp textures đổi kích cỡ đúng; không stretch. |
| **P12** | Depth/normals/motion inputs cần thiết. | Khai báo đúng, thêm passes có chủ đích và đo chi phí. |
| **P13** | Transparent objects và UI. | Không tô nhầm UI/transparent ở injection point. |
| **P14** | XR/multiview nếu game hỗ trợ. | Không one-eye-only hoặc mismatch target dimensions. |
| **P15** | SRP skeleton tạo asset và render một unlit mesh. | Asset được chọn đúng; culling, draw, submit hoạt động. |
| **P16** | SRP custom sử dụng URP Lit material. | Ghi rõ shader incompatibility; không tuyên bố feature parity. |
| **P17** | Camera clear flags/target textures/custom SRP. | Phân loại các đường chưa hỗ trợ, không gọi demo production-ready. |
| **P18** | Platform PC, Android/iOS Player. | Shader variants, graphics API và feature hoạt động trên target thực. |
| **P19** | GPU/CPU/GC/VRAM budgets. | Có Profiler/graphics trace thực; không suy từ size texture lý thuyết. |
| **P20** | Bật/tắt Renderer Feature/rollback. | Không phải sửa tất cả shaders/scenes; trở lại baseline được. |
| **P21** | 2D sprites/particles/VFX/UI nếu có. | Tương thích hoặc đã đánh dấu explicit unsupported. |
| **P22** | Quyết định nhóm. | Có decision record, owner, bằng chứng, chi phí bảo trì và stop criteria. |

**Không tự đánh PASS** khi chỉ đọc code hoặc thấy Editor Game View. Các ca HDR, camera stacking, XR, shader stripping và thiết bị di động cần chạy trên cấu hình/Player thật nếu thuộc scope.

## 18. Bài thực hành — Chọn kiến trúc cho ArenaVision

### 18.1. Đề bài

Game mẫu **ArenaVision**, Unity 6/URP 17, có:

- Một scene 3D, Main Camera, player dùng URP Lit, kẻ địch có shadow, UI bằng uGUI/TMP.
- Đích phát hành **Android + Windows**; graphics API và OS cụ thể sẽ do QA ghi.
- Yêu cầu 1: kẻ địch bị khóa mục tiêu có **outline thấy khi khuất vật cản**.
- Yêu cầu 2: lúc HP dưới 25%, màn hình có **hiệu ứng giảm bão hòa màu**.
- Yêu cầu 3: giữ URP lighting/shadows, camera, UI và materials đang có.
- Cấu hình bước đầu **một Game Camera, không camera stacking/XR, MSAA off** để test prototype.
- Ngân sách giả định: **60 FPS** (\(\approx16{,}67\) ms/frame) và **peak graphics memory <=512 MiB** cho một tập device mục tiêu. Đây là mục tiêu học tập, không phải số đo.
- Một color target **1920×1080 RGBA16F** cần khoảng **15,82 MiB thô**; Render Graph có thể reuse, không lấy làm GPU VRAM delta chắc chắn.
- Team có **một graphics programmer** và một technical artist, không có nhóm bảo trì shadow/light pipeline.
- Chưa đo GPU timings; thời gian so sánh nếu sau này có phải lấy từ **Player** trên thiết bị đích.

### 18.2. Yêu cầu thực hiện

1. Viết một câu nêu **điểm quyết định**: thay vài passes hay toàn bộ render loop?
2. Tạo bảng **shader/material → built-in Renderer Feature → custom Renderer Feature → custom SRP** và loại trừ lựa chọn thừa.
3. Chọn cách làm outline đầu tiên (Render Objects/mask/edge effect) và viết các texture/depth requirements.
4. Chọn cách làm desaturation đầu tiên (Full Screen Pass/Volume nếu dùng), ghi injection point.
5. Tạo URP renderer feature demo theo mục 7; gán material SRP Blit Shader, thay shader để thấy output thật.
6. Mở Render Graph Viewer; chụp graph trước/sau pass, kiểm color texture tạm và việc output được dùng.
7. Đo/ước tính **kích thước thô** của RGBA16F full-resolution 1920×1080 và giải thích vì sao **không** bằng VRAM peak delta.
8. Chạy A/B cùng scene/camera/quality settings, ghi screenshot và Profiler GPU/CPU/memory trên Windows và Android nếu có.
9. Tạo riêng một `TeachingPipelineAsset` và `TeachingPipeline`, render unlit mesh bằng shader tương thích. Ghi cái gì **chưa** hỗ trợ: URP Lit/shadows/UI/XR/stacking.
10. Hoàn thành P01–P22 với PASS/FAIL/BLOCKED/NOT_APPLICABLE theo khả năng môi trường.
11. Viết **Architecture Decision Record (ADR)** gồm lựa chọn, lý do, giả định, rủi ro, owner, stop/rollback criteria.
12. Đề xuất điều kiện **đảo quyết định** nếu URP custom feature không đáp ứng một ràng buộc có bằng chứng.

### 18.3. Tự đối chiếu

- **Lựa chọn khởi đầu:** **giữ URP**. Desaturation dùng Full Screen Pass hoặc post-processing/Volume thích hợp; outline dùng Render Objects hoặc custom Renderer Feature.
- SRP riêng **chưa có lợi ích đủ căn cứ** cho hai effects; nó còn phải xây lại lighting/shadows, shader compatibility, camera/renderer infrastructure.
- Buffer RGBA16F 1920×1080:
  \(1920\times1080\times8=16\,588\,800\) byte \(\approx15{,}82\) MiB.
- **Không được tuyên bố** 15,82 MiB đó là bộ nhớ thực tăng thêm: Render Graph lifetime, aliasing, MSAA/HDR/renderScale và GPU tiling làm kết quả khác.
- Renderer Feature mẫu phải **chạy trong URP Render Graph**, không dùng legacy `Execute` rồi gán là API mặc định.
- Nếu muốn SRP riêng, prototype không đủ để nhận quyết định sản phẩm cho đến khi chứng minh **feature parity theo scope + device performance + chi phí sở hữu**.
- Lúc không có GPU Profiler/Player evidence, ADR cần ghi **PERFORMANCE_NOT_MEASURED**, không tự ghi PASS.
- Nếu camera stacking hoặc XR được thêm vào sau này, phải mở lại QA gate cho cách swap `cameraColor`.

## 19. Mẫu ADR lựa chọn kiến trúc

~~~text
ADR-ID: RENDER-001
PROJECT: ArenaVision
BASELINE: Unity 6 + pinned URP 17, Windows/Android

PROBLEM:
  Outline selected enemies behind walls; grayscale when HP <25%.

CHOICES:
  A: URP built-in Render Objects + Full Screen Pass
  B: Custom ScriptableRendererFeature + Render Graph
  C: Custom RenderPipelineAsset/RenderPipeline

DECISION (provisional):
  Start with A; move to B only where a required mask/pass
  cannot be composed from built-in features.
  Do not adopt C without demonstrated URP limitation.

REASONS:
  URP lighting/shadows/materials must stay supported.
  Team has one graphics programmer; no SRP platform owner.

RISKS:
  Extra full-screen bandwidth, intermediate textures,
  camera stacking, shader stripping, URP version upgrade.

EVIDENCE REQUIRED:
  Screenshot parity; Render Graph Viewer; Frame Debugger;
  CPU/GPU P95 and graphics memory on Windows + Android.

STOP/REVISIT:
  Budget exceeded, wrong depth/outline behavior, URP
  extension point insufficient, or project scope changes.

ROLLBACK:
  Disable/remove Renderer Feature on the target Renderer Data;
  restore known-good URP renderer asset and material mapping.

STATUS:
  PROPOSED — device profiling not yet performed.
~~~

**Quyết định có thể thay đổi sau số đo**, nhưng không thay đổi chỉ vì “tự viết pipeline nghe linh hoạt hơn”.

## 20. Checklist trước khi chốt kiến trúc

- [ ] Hiểu chính xác nhu cầu: shader, extra pass hay thay core renderer.
- [ ] Đã thử giải bằng built-in URP tools trước khi code mới.
- [ ] Xác định đúng URP Asset, Renderer Data, selected renderer/camera.
- [ ] Ghim Unity/URP patch version và API tương ứng.
- [ ] Custom pass mới dùng Render Graph, không trộn sai Compatibility Mode.
- [ ] Các resources đọc/ghi được khai báo và kiểm trong Render Graph Viewer.
- [ ] Không đọc camera back buffer trực tiếp khi API không hỗ trợ.
- [ ] Không giữ TextureHandle qua frames; persistent resources có owner/lifetime.
- [ ] Biết chi phí intermediate color, depth/normal/motion passes và bandwidth.
- [ ] Có test HDR/MSAA/renderScale, format, shader variants và build stripping.
- [ ] Có chính sách Game/SceneView/Preview, overlay/camera stacking và XR.
- [ ] UI/particles/2D shader/materials hoạt động như yêu cầu.
- [ ] Custom SRP có ownership camera/culling/draw/shadow/light rõ.
- [ ] Không so prototype thiếu ánh sáng với URP đủ tính năng rồi kết luận nhanh hơn.
- [ ] Có ảnh chức năng, Frame Debugger, Profiler và device benchmark.
- [ ] Có ADR, owner, ngân sách bảo trì, stop criteria và rollback path.
- [ ] Các số liệu giả định được phân biệt rõ với kết quả đã đo.
- [ ] Không khẳng định code đã compile hoặc đo Player khi chưa làm.

## 21. Kết luận và tài liệu chính thức

**Renderer Feature URP và SRP riêng là hai mức sở hữu khác nhau.** Nếu chỉ cần thêm vài lượt dựng hình cho outline, mask, grayscale hoặc hậu xử lý, việc **giữ URP + Renderer Feature/Render Graph** giúp tận dụng camera, culling, lighting, materials, XR và công cụ sẵn có. Nếu cần thay đổi thuật toán nền hoặc tạo một rendering architecture khác hẳn, **custom SRP** cho phép kiểm soát sâu hơn nhưng đồng thời đặt **trách nhiệm tương đương một nhóm engine rendering** lên vai dự án.

Một quyết định tốt dựa trên **năng lực yêu cầu, tính đúng của hình ảnh, GPU/memory evidence trên thiết bị đích và chi phí bảo trì dài hạn**, không dựa trên tên API hay kỳ vọng “custom chắc nhanh hơn”.

**Tài liệu Unity chính thức:**

1. [Unity 6 — Render pipelines overview](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/overview): Built-in, URP, HDRP và custom SRP.
2. [Unity — Scriptable Render Pipeline fundamentals](https://docs.unity.cn/6000.1/Documentation/Manual/ScriptableRenderPipeline.html): core concepts và trách nhiệm Asset/Instance.
3. [Unity 6 URP — Custom render pass workflow](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/custom-rendering-pass-workflow-in-urp): khi nào tạo ScriptableRenderPass/RendererFeature.
4. [Unity 6 URP — Inject with Renderer Feature](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/inject-a-render-pass/inject-a-pass-using-a-scriptable-renderer-feature): `Create`, `AddRenderPasses` và enqueue.
5. [Unity 6 URP — Record a Render Graph pass](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/render-graph/write-render-pass): `RecordRenderGraph` và tài nguyên graph.
6. [Unity 6 URP — Render Graph blit](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/render-graph/blit): `AddBlitPass` và resource usage.
7. [Unity URP — Upgrade to Render Graph](https://docs.unity.cn/Manual/urp/upgrade-guide-unity-6.html): Compatibility Mode và migration từ URP cũ.
8. [Unity — Compatibility Mode URP](https://docs.unity.cn/Manual/urp/compatibility-mode.html): legacy passes và giới hạn đường không có Render Graph.
9. [Unity 6 — Full Screen Pass Renderer Feature](https://docs.unity.com/en-us/engine/6000.0/manual/post-processing-and-full-screen-effects/urp/custom-post-processing/renderer-feature-full-screen-pass): injection points và texture requirements.
10. [Unity — Creating RenderPipelineAsset and RenderPipeline](https://docs.unity.cn/Manual/srp-creating-render-pipeline-asset-and-render-pipeline-instance.html): hai class nền SRP.
11. [Unity 6 — Simple SRP render loop](https://docs.unity.cn/6000.0/Documentation/Manual/srp-creating-simple-render-loop.html): culling, setup/draw/submit.
12. [Unity 6 — RenderPipeline.Render](https://docs.unity.cn/6000.0/Documentation/ScriptReference/Rendering.RenderPipeline.Render.html): overload `List<Camera>`/`Camera[]`.
13. [Unity Graphics — URP RenderGraph Samples](https://github.com/Unity-Technologies/Graphics/tree/master/Packages/com.unity.render-pipelines.universal/Samples~/URPRenderGraphSamples): ví dụ pass nhiều loại.
14. [Unity Graphics — Blit and swap camera color](https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.universal/Samples~/URPRenderGraphSamples/BlitWithMaterial/BlitAndSwapColorRendererFeature.cs): caveat khi thay `cameraColor`.
15. [Unity 6 — Profiler](https://docs.unity3d.com/6000.0/Documentation/Manual/Profiler.html): CPU/GPU/memory measurement.

> **Phạm vi:** bài minh họa Unity 6/URP 17 với Render Graph cho custom Renderer Feature và một SRP skeleton dựa trên `ScriptableRenderContext`. Shader/material, package patch, project assets, GPU device và toolchain phải được đối chiếu ở môi trường Unity thực của người học. Mã C# chưa được biên dịch, hai pipeline chưa chạy Player và các chi phí texture là **tính toán lý thuyết**, không phải benchmark. Content QA chuyên sâu thuộc STEP 6.
