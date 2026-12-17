# Đánh giá chi phí shader trên GPU mục tiêu

Một vật liệu nước trong Unity có thể trông đẹp trên máy phát triển nhưng làm GPU điện thoại quá tải; ngược lại, shader có nhiều node trong Shader Graph chưa chắc chậm nếu chỉ xuất hiện trên một vật thể nhỏ. **Chi phí shader phụ thuộc không chỉ mã shader, mà còn số pixel/đỉnh thực sự xử lý, số lần vẽ, dữ liệu texture, ánh sáng, render pipeline và GPU chạy nó**.

Bài thuộc chương **Vật liệu và shader** của module **GAME_UNITY**. Khi phát triển và phát hành trò chơi bằng Unity, bạn cần đưa ra lựa chọn vật liệu cho scene, GameObject/prefab, nhân vật và VFX dựa trên **phong cách hình ảnh và ngân sách thiết bị đích**. Bài hướng dẫn đánh giá shader trong URP, HDRP hoặc Built-in Render Pipeline bằng thí nghiệm có đối chứng, Unity Profiler, Frame Debugger và công cụ GPU của nền tảng; không lấy ảnh đẹp trong Editor làm bằng chứng hiệu năng.

**Mục tiêu học tập:**

- Hiểu CPU, GPU và từng giai đoạn shader đóng góp khác nhau vào thời gian render.
- Nhận diện rủi ro từ **vertex/fragment workload**, overdraw, transparency, texture sampling, shader variants và số pass.
- Thiết kế phép thử **A/B cùng scene, camera, vật thể và thiết bị** thay vì đo cảm tính.
- Phân biệt dữ liệu của **Profiler**, **Frame Debugger**, **GPU capture** và **Build Report**.
- Lập ngân sách GPU bằng mili giây mỗi frame và phân tích mức tăng của một vật liệu.
- Viết một component C# để đổi giữa hai Material trên cùng tập Renderer mà không sửa asset dùng chung.
- Quyết định tối ưu hoặc giảm chất lượng shader dựa trên số liệu và khả năng đọc gameplay.

## 1. Đo chi phí nào trước tiên?

Khi nói “shader chậm”, phải làm rõ đang đo cái gì:

| Chỉ số | Trả lời câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **GPU frame time (ms)** | GPU cần bao nhiêu thời gian cho một frame trong điều kiện thử? | Toàn bộ thời gian đó do riêng shader đang xét gây ra. |
| **Chênh lệch GPU time A/B** | Đổi Material A sang B trên cùng workload làm GPU time thay đổi bao nhiêu? | Chênh lệch chỉ do một phép toán shader; còn có pass, blend, texture, state và batching. |
| **CPU render-thread/main-thread time** | CPU tốn bao nhiêu để gửi draw calls, chuẩn bị render và logic? | Fragment shader nào là nút nghẽn trên GPU. |
| **Draw calls, SetPass, số pass** | Có nhiều lần gửi lệnh render/chuyển trạng thái không? | Mỗi draw hoặc mỗi shader đều có chi phí GPU bằng nhau. |
| **GPU counters** | GPU nghẽn texture bandwidth, ALU, occupancy, overdraw hay bộ nhớ? | Công cụ hoặc counter nào cũng được hỗ trợ trên mọi thiết bị. |
| **Kích thước build/shader variants** | Nội dung và biến thể nào được đóng gói/biên dịch? | Tốc độ thực thi của mỗi pixel trên GPU. |

**GPU-bound** nghĩa là giảm lượng công việc GPU có khả năng cải thiện tốc độ khung hình. **CPU-bound** nghĩa là CPU đang là giới hạn chủ đạo; một shader nhẹ hơn có thể làm GPU time giảm nhưng FPS gần như không đổi. Một game có thể luân phiên CPU-bound/GPU-bound theo cảnh, thiết bị và nhiệt độ.

Đừng dùng **FPS trung bình** làm chỉ số duy nhất. Ở 60 FPS, thời gian cho mỗi frame khoảng **16,67 ms**; ở 30 FPS là **33,33 ms**. Nếu VSync hoặc giới hạn FPS đang giữ 60, hai shader có GPU time 8 ms và 13 ms vẫn có thể cùng hiển thị 60 FPS nhưng còn khoảng dự phòng rất khác nhau.

## 2. Workload của shader đến từ đâu?

Một mô hình đơn giản hóa quy trình render:

```text
CPU: culling, chuẩn bị draw, chọn material/pass
               |
               v
GPU: xử lý đỉnh / biến đổi hình học
               |
               v
       rasterization / tạo fragment
               |
               v
       fragment shader + texture lookup
               |
               v
       depth / blending / ghi render target
               |
               v
       post processing / present
```

Thứ tự và cách GPU thực thi có thể phức tạp hơn, tùy API, pipeline và kiến trúc GPU. Một Material có thể tham gia nhiều **pass**: forward/deferred, depth, shadow caster, depth normals hoặc pass phục vụ hiệu ứng riêng. Vì vậy không thể lấy số lệnh của một fragment shader rồi coi đó là toàn bộ chi phí vật liệu.

| Loại công việc | Khi nào tăng đáng kể? | Ví dụ |
| --- | --- | --- |
| **Vertex processing** | Mesh nhiều đỉnh, skinned mesh, biến dạng vertex phức tạp hoặc nhiều lần vẽ. | Cỏ đung đưa bằng vertex shader; nhân vật có skinning. |
| **Fragment/pixel shading** | Vật phủ nhiều diện tích màn hình; nhiều lớp phủ lên nhau; shader phức tạp trên mỗi pixel. | Mặt nước chiếm nửa màn hình; khói alpha blended. |
| **Texture sampling** | Nhiều lần đọc texture, lookup không đồng bộ, mip/compression không phù hợp. | Triplanar mapping, nhiều normal maps, parallax. |
| **Bandwidth/render target** | Nhiều pass toàn màn hình, ghi/đọc nhiều buffer, blending và độ phân giải lớn. | Transparent particles, screen-space refraction. |
| **Pass count** | Material bị vẽ nhiều lần cho light/shadow/depth/effect. | Shader tùy chỉnh có nhiều passes; bóng đổ cho nhiều đèn. |
| **Variants/compilation** | Nhiều keyword, cấu hình ánh sáng và tính năng kết hợp. | Thời gian build, tải shader và spike lần đầu dùng variant. |

**Đánh giá phải theo hình ảnh thật trong game:** shader nặng trên một viên đá nhỏ có thể rẻ hơn shader tưởng nhẹ nhưng áp lên hàng trăm lớp cây alpha-blended chiếm toàn màn hình.

## 3. Vertex-bound, fragment-bound và giới hạn của cách đếm lệnh

### Vertex workload

Vertex shader chạy trên dữ liệu đỉnh và có thể tính biến đổi tọa độ, normal, wind deformation, skinning hoặc displacement. Chi phí thường tăng với **lượng hình học được xử lý** và số lần nó được vẽ.

Thí nghiệm cô lập: dùng cùng shader nhưng lần lượt thay mesh thấp/cao polygon trên cùng vùng màn hình. Nếu GPU time tăng rõ khi polygon tăng mà kích thước trên màn hình không đổi, phần vertex/geometry là một nghi vấn đáng kiểm tra.

Tuy nhiên, số tam giác hiển thị trong Unity Statistics không đủ suy ra tốc độ shader; culling, LOD, batching, cache GPU và số pass còn ảnh hưởng.

### Fragment workload

Fragment shader xử lý dữ liệu cho các mẫu rasterized và có thể đọc texture, tính ánh sáng, blending, alpha clipping hoặc hiệu ứng vật liệu. Chi phí thường tăng với **diện tích phủ trên màn hình**, **overdraw** và mức phức tạp theo pixel.

Ước lượng tư duy:

```text
workload_fragment ~ số pixel được phủ
                  × số lớp thật sự được xử lý
                  × công việc shader mỗi lớp
```

Đây **không** phải phép tính số shader invocations chính xác: early depth test, MSAA/sample shading, GPU tiling, discard, helper invocations và render order có thể thay đổi công việc thực tế.

### Vì sao “nhiều node” không đủ kết luận?

- Shader Graph node có thể được compiler tối ưu/loại bỏ nếu kết quả không dùng tới.
- Một node lấy mẫu texture thường không tương đương một phép cộng; latency và bandwidth phụ thuộc cache, mip level và khả năng phần cứng.
- Một nhánh `if` có thể tiết kiệm hoặc tăng chi phí tùy mức **đồng nhất giữa các pixel** và compiler/GPU.
- Dùng `half` thay `float` trong HLSL/Shader Graph có thể có lợi trên một số GPU mobile hỗ trợ FP16 hiệu quả, nhưng không bảo đảm mọi phép toán hoặc mọi pipeline tự nhanh hơn.
- Shader có ít lệnh vẫn có thể bị giới hạn bởi **texture fetch/bandwidth**; shader có nhiều phép ALU đơn giản vẫn có thể chạy tốt nếu GPU còn tài nguyên tính toán.

**Cách làm đúng:** dùng số lệnh/Shader Graph Complexity như **dấu hiệu để đặt giả thuyết**, sau đó kiểm tra bằng GPU time và các counter có sẵn trên phần cứng mục tiêu.

## 4. Opaque, alpha clip, transparent và overdraw

Chọn **Surface Type** và alpha policy là một trong những quyết định lớn nhất về chi phí shader.

| Kiểu vật liệu | Hành vi thường gặp | Rủi ro |
| --- | --- | --- |
| **Opaque** | Ghi/kiểm tra depth, có cơ hội loại bỏ pixel bị che và tối ưu theo kiến trúc GPU. | Shader nặng nếu che nhiều pixel, nhưng thường dễ tối ưu hơn transparency. |
| **Alpha Clipping (Cutout)** | Bỏ các pixel theo ngưỡng alpha; có thể dùng cho lá, hàng rào. | `clip/discard` và các mẫu alpha có thể làm hiệu quả depth/early-Z thay đổi; cạnh răng cưa. |
| **Transparent/Alpha Blend** | Pha màu với nền, thường cần vẽ theo thứ tự phù hợp, có thể tắt depth writing. | Nhiều lớp overdraw, bandwidth và sort artifacts; hạt/khói lớn rất tốn. |
| **Additive** | Cộng năng lượng màu cho lửa/ánh sáng, hay dùng cho VFX. | Chồng nhiều lớp vẫn phát sinh nhiều lần shading/blending. |

Ví dụ một hiệu ứng khói phủ **40%** màn hình 1920×1080, có trung bình **5 lớp phủ** trong vùng đó:

```text
Pixel toàn màn hình: 1920 × 1080 = 2.073.600
Phần diện tích khói: 2.073.600 × 40% = 829.440 pixel
Số lớp ước lượng: 829.440 × 5 = 4.147.200 lần phủ
```

Con số cuối là **mô hình diện tích × số lớp**, không phải bộ đếm fragment thực tế. Nó cho thấy vì sao giảm kích thước hạt, số lớp hoặc vùng phủ có thể hiệu quả hơn việc tối ưu vài phép toán trong shader khói.

### Những thay đổi nên thử

1. Giảm diện tích màn hình của particle lớn ở cảnh gameplay không cần chúng.
2. Dùng mesh/card cắt theo hình khói thay vì quad trong suốt quá rộng nếu vẫn đáp ứng art direction.
3. Xem có thể dùng Alpha Clipping cho lá, hàng rào thay cho blending liên tục không; so sánh aliasing.
4. Kiểm tra render order, depth write/test và các shader passes; không tắt depth test chỉ để vật thể “luôn hiện” nếu gameplay không cần.
5. Dùng công cụ xem **overdraw** và GPU capture để xác nhận số lần shaded fragment hoặc bandwidth khi nền tảng hỗ trợ.

**Lưu ý:** opaque thường hưởng lợi từ depth rejection, nhưng kiến trúc tile-based GPU và cách sắp xếp pass có thể khác desktop. Không dự đoán kết quả di động chỉ dựa trên desktop.

## 5. Texture sampling, bandwidth và chất lượng import

Một shader có thể dùng một **base map**, một **normal map**, **mask map**, emissive map, height map và texture noise. Số lượng texture property không đồng nghĩa chính xác số lần sampling: shader có thể sample nhiều lần cùng một texture hoặc có path không sử dụng property đó.

Những yếu tố quan trọng:

- **Số và kiểu sample:** triplanar mapping thường lấy mẫu theo nhiều trục; parallax có thể dùng nhiều bước sample.
- **UV coherence:** lookup bất quy tắc có thể dùng cache kém hiệu quả hơn lookup liên tục.
- **Mipmaps:** giúp đọc mức chi tiết phù hợp khi texture ở xa; thiếu mipmap có thể gây shimmer và tiêu tốn bandwidth không cần thiết.
- **Compression/platform override:** texture format phù hợp GPU mục tiêu (ví dụ các lựa chọn ASTC/ETC2 trên mobile khi được hỗ trợ) có thể giảm footprint/bandwidth, nhưng phải kiểm tra chất lượng và khả năng giải mã trên thiết bị thực.
- **Resolution và anisotropic filtering:** texture lớn, nhiều lớp vật liệu và góc nhìn xiên có thể ảnh hưởng chi phí/độ rõ.
- **sRGB/Normal Map import:** phải thiết lập đúng ngữ nghĩa dữ liệu; tối ưu bằng cách thay format mà làm sai normal hoặc màu không phải là cải thiện hợp lệ.

Ví dụ shader đá có thể cần ba texture map, nhưng nếu mục tiêu là game mobile stylized, một **packed mask texture** hoặc ánh sáng/roughness đơn giản có thể giữ hình ảnh đủ tốt. Hãy kiểm tra xem chi phí **sample thực sự** có giảm và chất lượng có còn đạt; packing không tự bảo đảm GPU nhanh hơn vì còn texture formats, channel decode và shader code.

## 6. Render pipeline, shader passes và tính tương thích

**URP**, **HDRP** và **Built-in Render Pipeline** có quy tắc shader, lighting và các pass khác nhau. Không lấy cùng một Material asset rồi mặc định kết quả/budget trên ba pipeline giống nhau.

| Ngữ cảnh | Cần kiểm tra |
| --- | --- |
| **URP Lit/Shader Graph** | Surface Type, Alpha Clipping, receive/cast shadows, additional lights, Renderer Asset, Forward/Deferred và các keyword liên quan. |
| **HDRP Lit/Shader Graph** | Chất lượng vật liệu, lighting features, shadow/depth/motion passes và các hệ hiệu ứng nâng cao đang bật. |
| **Built-in Standard/custom shader** | Forward/Deferred, ForwardAdd/shadow caster/depth passes, keyword và render queue. |
| **Custom HLSL shader** | Shader có đúng LightMode/pass tags, keywords, SRP compatibility và các pass camera/shadow cần hay không. |

Một shader nhẹ nhưng **không render bóng đúng**, thiếu depth/motion pass hoặc mất normal khi đổi pipeline không thể thay thế vật liệu cũ chỉ vì giảm GPU time. Đánh giá phải bảo toàn **đặc tả hình ảnh và chức năng**: nhận sáng, đổ bóng, nhìn qua camera, hiệu ứng gameplay và tương thích build.

### Shader Graph không tự đồng nghĩa chi phí cao

Shader Graph là công cụ biểu diễn logic shader; đầu ra cuối cùng vẫn qua compiler và pipeline. Nên kiểm tra variant/pass thực tế của shader đã build. Với material phức tạp, hãy tạo phương án **A (hiện tại)** và **B (đã giản lược)** có cùng mục tiêu hình ảnh, ví dụ:

- A: triplanar + parallax + normal detail + nhiều mẫu noise.
- B: UV thông thường + normal detail tối giản + mask đã packed.

Nếu B mất nhiều chi tiết quan trọng, đó là **đánh đổi chất lượng**, không phải chiến thắng kỹ thuật vô điều kiện.

## 7. Shader keywords, variants và chi phí không nằm trong mỗi pixel

Các keyword tính năng tạo **shader variants** theo cấu hình lighting, shadows, fog, texture options và các feature riêng. Nhiều variants có thể:

- Tăng thời gian import/build và dung lượng nội dung shader nếu được giữ trong Player.
- Tăng chi phí chuẩn bị hoặc gây **shader compilation/loading stutter** vào lần đầu một biến thể được sử dụng.
- Làm khó việc bảo đảm bản build chứa đúng variant cần cho scene hoặc Addressables.

Không nên diễn giải “100 variants” thành “GPU thực thi 100 shaders trong mỗi draw”. Thông thường một draw sử dụng biến thể cụ thể; số variants chủ yếu ảnh hưởng **biên dịch, lưu trữ và quản lý**, còn chi phí runtime của biến thể đang chọn cần được đo riêng.

**Quy trình kiểm tra:**

1. Xác định keyword nào thực sự cần cho chất lượng/pipeline và các platform target.
2. Tắt các feature không dùng nếu được và phù hợp với shader.
3. Kiểm tra shader stripping/build log theo phiên bản Unity; đừng strip đến mức mất shader cho nội dung tải động.
4. Thử **lần đầu xuất hiện** vật liệu trong Player riêng với phép đo steady-state đã warm-up.
5. Chỉ dùng shader variant warm-up/preload khi đã hiểu nhu cầu và chi phí RAM/khởi động; warm-up hàng loạt không tự miễn phí.

Với shader có nhiều nhánh điều kiện, nên phân biệt **compile-time variants/keywords** với **runtime branching**. Chuyển mọi thứ sang variant có thể làm build phình to; chuyển tất cả sang branch cũng có thể đắt trên GPU. Chọn dựa trên tần suất sử dụng, tính đồng nhất giữa pixel và số liệu thử nghiệm.

## 8. Draw calls, SRP Batcher và GPU Instancing có liên quan thế nào?

Một batch tối ưu CPU không tự giảm fragment shading. Phân biệt ba loại công việc:

| Cơ chế | Thường cải thiện điều gì? | Giới hạn |
| --- | --- | --- |
| **SRP Batcher** (URP/HDRP khi hỗ trợ) | Giảm chi phí CPU chuẩn bị draw cho shader/material tương thích. | Không tự giảm số pixel được render và không thay thế việc đo GPU time. |
| **GPU Instancing** | Có thể vẽ nhiều đối tượng dùng mesh/material phù hợp hiệu quả hơn theo điều kiện instancing. | Phụ thuộc shader/renderer/biến thể, vẫn phải xử lý đỉnh/pixel của các instance. |
| **Static/Dynamic batching** | Có thể giảm một số overhead gửi draw trong ngữ cảnh thích hợp. | Có điều kiện về mesh/material/transform, và có thể phát sinh chi phí riêng. |

Khi sửa shader cho SRP Batcher, layout material constant buffer, shader variant/pass và pipeline hỗ trợ có thể quyết định tính tương thích. Nếu dùng **MaterialPropertyBlock** để đổi màu từng renderer, hãy kiểm tra cảnh báo và SRP Batcher compatibility theo phiên bản; một cách gắn dữ liệu per-object có thể ảnh hưởng batching, dù không trực tiếp làm shader fragment nặng hơn.

**Phân biệt:** material B làm CPU render time giảm 1 ms vì batching tốt hơn, nhưng GPU time không đổi là một kết quả có ích nếu game CPU-bound; đừng ghi nó thành “fragment shader nhanh hơn 1 ms”.

## 9. Công cụ chẩn đoán và điều chúng thật sự cho biết

| Công cụ | Khi dùng | Giới hạn quan trọng |
| --- | --- | --- |
| **Unity Profiler (CPU/GPU modules)** | Đo frame time và vùng render theo khả năng profiler của nền tảng. | GPU profiling/counters không khả dụng hoặc thiếu chi tiết trên một số thiết bị/backend. |
| **Frame Debugger** | Xem draw/pass, material/shader và trình tự render, xác định pass dư hoặc renderer bất ngờ. | **Không phải đồng hồ đo GPU chính xác**; bật debugger có thể ảnh hưởng runtime. |
| **Rendering Statistics** | Ước lượng draw/triangles/batches để định hướng. | Không phải chỉ số thời gian per shader. |
| **RenderDoc** | Capture frame tương thích để xem render targets, draw và tài nguyên đang dùng. | Capture có overhead và chi tiết GPU timing tùy hệ thống/tool. |
| **Android GPU Inspector / Arm Performance Studio / Xcode GPU tools** | Counter và GPU timing chuyên sâu trên thiết bị/kiến trúc hỗ trợ. | Cần chọn đúng công cụ cho GPU, OS, graphics API và quyền truy cập. |
| **Memory Profiler** | Xem texture, mesh, render textures và các object giữ bộ nhớ. | Memory footprint không trực tiếp là shader execution time. |
| **Build/shader compilation logs** | Xem variant, shader stripping, lỗi compile và chi phí build. | Không thay thế đo steady-state GPU frame time. |

### Quy trình khoanh vùng

```mermaid
flowchart TD
    A["GPU frame time tăng"] --> B{"Có GPU-bound không?"}
    B -->|Không rõ| C["Profiler CPU/GPU + cùng build"]
    B -->|Có| D["Thử vật liệu A/B"]
    D --> E{"Chênh lệch lặp lại được?"}
    E -->|Không| F["Kiểm tra noise, warm-up, nhiệt độ"]
    E -->|Có| G["Frame Debugger: pass/overdraw"]
    G --> H["GPU capture: ALU/texture/bandwidth"]
    H --> I["Sửa nguyên nhân, đo lại"]
```

**Đừng chỉ nhìn một frame trong Editor.** Scene View, Gizmos, editor overhead, shader compilation mới, VSync, resolution scaling và API đồ họa có thể khiến số đo khác Player. Khi profiler GPU không hỗ trợ trên nền tảng đích, ghi rõ hạn chế và dùng công cụ vendor/capture phù hợp, không bịa số liệu GPU.

## 10. Chuẩn bị thí nghiệm A/B có khả năng lặp lại

**Mục tiêu:** cùng một cảnh, cùng tập mesh/renderer, chỉ đổi **Material A và B** để xem chênh lệch GPU time trong điều kiện kiểm soát.

Điều kiện tối thiểu:

1. **Cùng thiết bị đích**, hệ điều hành, graphics API, độ phân giải nội bộ, render scale và quality level.
2. **Cùng camera, quỹ đạo, ánh sáng, shadows, hậu kỳ, vật thể nhìn thấy và số instance**.
3. Hai Material phải có mục tiêu hình ảnh tương đương hoặc nêu rõ chất lượng đã đánh đổi.
4. Ghi trạng thái **GPU-bound/CPU-bound**, VSync/FPS cap và trình profiler/capture dùng để lấy số.
5. Thử **A → B → A** sau khi warm-up cả hai, không thay shader liên tục trong đoạn đang lấy mẫu.
6. Chụp hình so sánh, giữ nguyên vùng camera để phát hiện thiếu bóng, sai màu hoặc artefact.

**Trường hợp không thể cô lập một yếu tố:** nếu B thay từ Transparent sang Opaque, thay số pass và trạng thái blending, chênh lệch phản ánh **toàn bộ phương án rendering của Material**, không chỉ độ phức tạp fragment shader. Đây vẫn là phép đo có ích để chọn giải pháp sản phẩm, nhưng phải mô tả đúng.

### Mã C#: đổi Material cho tập Renderer được gán sẵn

Tạo file **`ShaderGpuABSwitcher.cs`**, gắn lên một GameObject điều phối trong scene. Chọn các Renderer có **một material slot** để ví dụ có ý nghĩa rõ ràng.

```csharp
using UnityEngine;

public sealed class ShaderGpuABSwitcher : MonoBehaviour
{
    [SerializeField] private Renderer[] testRenderers;
    [SerializeField] private Material materialA;
    [SerializeField] private Material materialB;

    private Material[] originals;
    private bool ready;

    private void Awake()
    {
        if (testRenderers == null || testRenderers.Length == 0 ||
            materialA == null || materialB == null)
        {
            Debug.LogError(
                "[SHADER_AB_INVALID] Chưa gán Renderer hoặc Material.",
                this);
            enabled = false;
            return;
        }

        originals = new Material[testRenderers.Length];
        for (int i = 0; i < testRenderers.Length; i++)
        {
            Renderer item = testRenderers[i];
            if (item == null || item.sharedMaterials.Length != 1)
            {
                Debug.LogError(
                    "[SHADER_AB_INVALID] Renderer phải có 1 material slot.",
                    this);
                enabled = false;
                return;
            }

            originals[i] = item.sharedMaterial;
        }

        ready = true;
        ShowA();
    }

    [ContextMenu("Show Material A")]
    public void ShowA()
    {
        Apply(materialA, "A");
    }

    [ContextMenu("Show Material B")]
    public void ShowB()
    {
        Apply(materialB, "B");
    }

    private void Apply(Material selected, string label)
    {
        // Chỉ đổi trong Play Mode; không chỉnh Material asset.
        if (!Application.isPlaying || !ready || selected == null)
            return;

        foreach (Renderer item in testRenderers)
        {
            if (item != null)
                item.sharedMaterial = selected;
        }

        Debug.Log("[SHADER_AB_ACTIVE] " + label, this);
    }

    private void OnDisable()
    {
        if (!ready)
            return;

        for (int i = 0; i < testRenderers.Length; i++)
        {
            if (testRenderers[i] != null)
                testRenderers[i].sharedMaterial = originals[i];
        }

        ready = false;
    }
}
```

**Cách chạy:** tạo hai Material A/B với shader/feature muốn so sánh, gán vào script, chọn 20–50 mesh/renderer cùng loại trên scene thử, rồi vào Play Mode. Dùng menu ngữ cảnh **Show Material A/B** trong Editor hoặc nối hai UI Button tới `ShowA()`/`ShowB()` trong Player. Đợi vài giây cho shader/texture ổn định rồi mới lấy mẫu; chuyển Material một lần giữa các lượt đo, không bật/tắt mỗi frame.

Code dùng `Renderer.sharedMaterial` chỉ để **gán tham chiếu asset** vào renderer instance lúc runtime. Không gọi `renderer.material` tạo bản sao Material ngoài ý muốn, và không sửa thuộc tính trực tiếp trên `sharedMaterial` vì có thể ảnh hưởng asset dùng chung. Khi component bị disable, tham chiếu ban đầu được phục hồi. Script này phục vụ **A/B thủ công**, chưa ghi số liệu GPU, và không nên đưa vào bản phát hành cuối như một hệ tối ưu tự động.

**Nếu material có nhiều slot** (submeshes), cần sửa script để gán/cất giữ từng phần tử `sharedMaterials` một cách có chủ đích; ví dụ chỉ hỗ trợ đúng một slot để tránh vô tình đổi texture/material của submesh khác.

## 11. Đọc kết quả: median, p95, headroom và sai số

Để kết luận, lấy nhiều frame sau warm-up, giữ camera cố định hoặc phát lại một tuyến camera xác định. Dùng **median (p50)** để nhìn chi phí điển hình và **p95** để xem những frame chậm; nếu công cụ không xuất được percentile GPU, ghi kết quả hiện có và hạn chế tương ứng. **Không cộng các số CPU/GPU** như thể chúng luôn chạy nối tiếp.

Ví dụ số liệu **giả định cho bài tập**, không phải benchmark của Unity:

| Cấu hình trên cùng thiết bị 1080p | GPU p50 | GPU p95 | Nhận xét |
| --- | ---: | ---: | --- |
| Material A — Lit đơn giản | 11,10 ms | 13,00 ms | Đường nền lựa chọn. |
| Material B — Shader Graph nhiều lớp | 14,90 ms | 17,80 ms | Chậm hơn rõ ở cùng vùng phủ. |
| Trở lại Material A | 11,20 ms | 13,10 ms | Gần lần A đầu, giảm nghi ngờ drift lớn. |

**Tính chênh lệch từ lượt A đầu:**

```text
Delta p50 (B - A) = 14,90 - 11,10 = 3,80 ms
Delta p95 (B - A) = 17,80 - 13,00 = 4,80 ms

Ngân sách 60 FPS = 1000 / 60 ≈ 16,67 ms/frame
Giữ headroom 2 ms → mốc GPU p95 mong muốn <= 14,67 ms
```

Trong ví dụ, A có p95 13,00 ms, còn dư khoảng **3,67 ms** tới mốc frame 16,67 ms (hoặc dư **1,67 ms sau khi đã giữ 2 ms dự phòng**). B có p95 17,80 ms, vượt cả mốc 16,67 ms và không đạt mục tiêu. Vì vậy **B chưa thể đưa vào cấu hình này** nếu điều kiện FPS/headroom là ràng buộc, trừ khi giảm workload hoặc tối ưu shader.

**Quan trọng:** p95 là phân vị của các frame đo được, không phải bảo đảm tuyệt đối mọi frame đều nhanh hơn ngưỡng. Kết quả còn chịu tác động của nhiệt, background tasks, GPU clocks, camera variability và các GPU pass tương tác. Nên chạy nhiều lượt, ghi thời lượng lấy mẫu, device model, graphics API, resolution và điều kiện nhiệt.

## 12. Tối ưu theo nguyên nhân, không theo “số node”

Sau A/B và capture, chọn giải pháp theo **bottleneck được quan sát**:

| Dấu hiệu khi đo | Hướng thử trước | Cần giữ lại điều gì? |
| --- | --- | --- |
| Fragment/pixel workload tăng khi đối tượng gần camera | Giảm shader-per-pixel cost, vùng phủ, overdraw hoặc render resolution có kiểm soát. | Khả năng đọc silhouette/material và chất lượng hình khi camera gần. |
| Nhiều transparent layers chiếm màn hình | Cắt giảm layer/particle size, lựa chọn alpha clip/opaque nếu phù hợp. | Hình khói/lửa, sorting và không xuất hiện cạnh clip xấu. |
| Texture bandwidth/sample cao | Giảm số lookup, trộn mask, mip/compression/platform overrides phù hợp. | Normal detail, màu sRGB đúng và chất lượng texture xa/gần. |
| Vertex cost cao | Giảm polygon, dùng LOD, đơn giản biến dạng vertex hoặc giảm số lần vẽ. | Hình dáng, chuyển động xương/gió và bóng đổ. |
| CPU render overhead cao nhưng GPU chưa đầy | Kiểm tra SRP Batcher/instancing/material variants và draw-state changes. | Không làm mất per-object properties hoặc các pass cần thiết. |
| Spike lần đầu nhìn material | Shader compilation/variant loading, tải texture hoặc tạo resources. | Phân biệt startup/warm-up với steady-state; không che lỗi thiếu variant. |
| Chỉ chậm trên thiết bị mobile | Precision, bandwidth/tiling, texture formats, nhiệt độ, graphics API. | Chất lượng và tương thích đúng với dòng GPU mục tiêu. |

**Cẩn trọng với LOD:** shader LOD và mesh LOD là hai thứ khác nhau. Mesh LOD giảm lượng hình học theo khoảng cách; một hệ material/shader quality tier có thể chọn phiên bản shader ít hiệu ứng hơn. Phải kiểm chứng cả hai khi kết hợp: vật ở xa thường chiếm ít pixel, nên giảm vertex count có thể hữu ích hơn tiếp tục làm fragment shader đơn giản một cách không cần thiết.

### Đừng làm mất tính năng chỉ để có số ms đẹp

Một material B rất nhanh vì **không nhận bóng**, **không ghi depth** hoặc **bỏ normal map** không phải phương án tương đương nếu gameplay cần những thông tin ấy. Nên lập bảng **yêu cầu tối thiểu** trước khi đổi shader:

- Nhận ánh sáng/bóng đúng ý đồ art direction.
- Hiển thị chính xác trong scene ngày/đêm và khi camera di chuyển.
- Tương thích render pipeline, phiên bản Unity, build target và shader variants được giữ lại.
- Không làm mất highlight tương tác, màu phân biệt team, hit flash hoặc hiệu ứng gameplay.
- Không tăng artefact gây khó đọc như shimmer, banding, halo hoặc popping.

## 13. Bài thực hành: đánh giá shader nước và shader đá

**Bối cảnh:** game hành động 3D Unity dùng URP. Có một bãi đá và một hồ nước trong scene, camera gameplay nhìn ngang; mục tiêu 60 FPS ở độ phân giải nội bộ 1920×1080 trên **một GPU đích được chọn trước**. Chúng ta so sánh một shader đá đơn giản với shader đá triplanar, và một vật liệu nước tối giản với nước trong suốt có nhiều lớp hiệu ứng.

### Phần A — chuẩn bị đúng phép thử

1. Tạo scene `ShaderGpuLab` với camera, ánh sáng, cùng một mesh đá nhân thành 20–50 bản và một mặt nước. Cố định camera hoặc chuẩn bị một camera path lặp lại.
2. Tạo hai Material đá: **Rock_A** (UV base map + normal cơ bản) và **Rock_B** (triplanar + noise detail); giữ cùng chế độ Opaque, nhận bóng và yêu cầu chất lượng tương đương nếu được.
3. Dùng `ShaderGpuABSwitcher` trên **tập renderer đá**; hai Material đều được gán trực tiếp trong Inspector và build Player.
4. Kiểm tra trong Frame Debugger rằng A/B có số pass hợp lý, shadow caster không biến mất và camera vẽ cùng tập đối tượng. Chụp hình kiểm tra màu/chi tiết.
5. Trên GPU đích, warm-up A và B, lấy ba lượt **A → B → A**, mỗi lượt có đủ frame ổn định; ghi GPU p50/p95 nếu công cụ hỗ trợ. Nếu CPU-bound, ghi rõ.

### Phần B — nước và overdraw

6. Tạo **Water_A** (Opaque hoặc mô hình tối giản phù hợp thiết kế) và **Water_B** (Transparent, nhiều texture sample và hiệu ứng nước); giữ cùng mesh/camera. Đây là **so sánh hai phương án hình ảnh**, không phải phép đo chỉ riêng fragment ALU.
7. Đặt mặt nước lần lượt chiếm khoảng **10%**, **40%** và **70%** khung hình (có thể thay camera/scale theo các lượt thử đã ghi rõ). Với từng mức phủ, đo A/B độc lập. Nếu chênh lệch tăng rõ cùng diện tích, ghi đó là bằng chứng gợi ý bottleneck theo pixel/overdraw.
8. Kiểm tra có thêm pass depth/transparent, texture lookup hoặc blending không. Với thiết bị hỗ trợ, dùng GPU capture để phân tích thay vì suy luận chỉ từ FPS.

### Phần C — bài toán ngân sách

Giả sử lượt đo ở **40% mặt nước** cho kết quả như bảng ở mục 11: A đạt p95 13,00 ms, B đạt p95 17,80 ms. Yêu cầu:

- Tính **delta p95** khi chuyển A → B.
- Kiểm tra hai phương án so với mục tiêu **60 FPS** và **2 ms headroom GPU**.
- Đề xuất **hai phép thử tiếp theo** để xác định bottleneck: một phép thử về diện tích phủ/overdraw, một phép thử về texture sampling hoặc shader feature.
- Không xóa đi hiệu ứng nước quan trọng mà chưa có xác nhận art direction.

**Đối chiếu:** `17,80 − 13,00 = 4,80 ms`; ngưỡng mong muốn `16,67 − 2,00 = 14,67 ms`. A đạt, B không đạt. Phép thử thứ nhất có thể thay diện tích mặt nước trên màn hình trong khi giữ shader; phép thử thứ hai có thể tắt riêng triplanar/noise/refraction hoặc giảm số texture samples, rồi đo lại. Chỉ kết luận về GPU target đã đo, không tổng quát cho mọi máy.

**Tiêu chí hoàn thành:** có bảng A/B/A theo từng cấu hình, số đo từ **Player trên GPU mục tiêu**, ảnh so sánh chất lượng, phân tích pass/overdraw và quyết định giữ/giảm shader có lý do. Nếu thiết bị không hỗ trợ GPU timing chi tiết, ghi rõ công cụ thay thế và mức độ chắc chắn; không tự ước đoán một giá trị ms.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
| --- | --- | --- |
| Shader B nhiều node nhưng FPS giống A | Cả hai dưới ngưỡng cap, CPU-bound hoặc workload shader quá nhỏ. | Đo GPU time, mở rộng workload có kiểm soát, kiểm tra bottleneck. |
| GPU time cao chỉ khi camera gần nước | Pixel coverage/overdraw/texture sampling tăng. | Thử thay diện tích phủ, kiểm tra transparent và GPU capture. |
| Bật/tắt Material thấy spike rất lớn ngay lập tức | Compile shader variant, tải texture hoặc thay state ngay lúc đo. | Warm-up từng phương án; đo steady-state sau khi ổn định. |
| Editor chạy tốt, Player mobile chậm | GPU/bandwidth, graphics API, thermal và texture compression khác. | Profile đúng Player/GPU đích, kiểm tra platform overrides. |
| Shader nhanh hơn nhưng hình mất bóng | Thiếu shadow/depth pass hoặc feature bị tắt. | Kiểm tra shader pass/render path, đánh giá lại điều kiện tương đương. |
| Draw calls giảm nhưng GPU time không đổi | Tối ưu CPU submission, không giảm shaded pixels. | Phân biệt GPU-bound với CPU-bound. |
| Transparent shader có FPS tệ với nhiều particles | Chồng nhiều lớp alpha blending, overdraw và bandwidth. | Giảm vùng phủ/layer, xét clip/mesh phù hợp. |
| Bản build có shader hồng/feature biến mất | Variant bị strip, shader hoặc render pipeline không tương thích. | Kiểm tra build logs, material/keyword và content pipeline. |
| Dùng `renderer.material` trong thử nghiệm tạo nhiều bản material | Runtime tạo material instances không có chủ ý. | Dùng Material asset được gán sẵn, quản lý instance nếu thật sự cần. |
| Kết quả lượt B khác nhiều sau nhiều phút | Thermal throttling, camera biến đổi, background load hoặc dynamic resolution. | Cố định điều kiện, chạy A/B/A lặp lại, ghi nhiệt/clock nếu có. |

## 15. Tự kiểm tra kiến thức

1. Một shader có 100 node trong Shader Graph có chắc đắt gấp đôi shader 50 node không? Vì sao?
2. GPU p95 cho biết điều gì, và tại sao không nên chỉ nhìn FPS đã bị khóa ở 60?
3. Sự khác nhau giữa tối ưu **vertex workload**, **fragment workload** và **CPU draw overhead** là gì?
4. Vì sao nhiều hạt alpha-blended nhỏ có thể tốn hơn một mesh opaque lớn?
5. Việc chuyển Material Transparent sang Opaque làm GPU time giảm có chứng minh fragment shader code đơn giản hơn không?
6. Vì sao hash, compression, mipmap và texture samples có liên quan đến chi phí GPU?
7. SRP Batcher và GPU Instancing có tự giảm số pixel được shaded không?
8. Frame Debugger có thay cho GPU Profiler để kết luận “shader mất 2 ms” được không?
9. Tại sao cần thử **A → B → A** và warm-up trước khi ghi nhận chênh lệch GPU?
10. Với ngân sách 60 FPS và dự phòng 2 ms, ngưỡng GPU time mong muốn là bao nhiêu, nếu chọn chính sách áp trên p95?

**Gợi ý đối chiếu:**

1. **Không.** Compiler có thể tối ưu node, chi phí texture/ALU khác nhau và workload trên màn hình khác nhau.
2. p95 là phân vị 95% của mẫu GPU frame time; VSync/FPS cap có thể che chênh lệch GPU đáng kể.
3. Vertex xử lý theo hình học, fragment theo vùng pixel/layer, CPU overhead theo công đoạn chuẩn bị và gửi render commands.
4. Transparent thường có overdraw/blending, ít tận dụng loại bỏ pixel bị che hơn opaque.
5. **Không.** Còn thay depth test/write, sorting, blending, passes và render state.
6. Chúng ảnh hưởng lượng dữ liệu cần đọc, cache/bandwidth và chất lượng texture; phải đo để biết có thực sự cải thiện không.
7. **Không trực tiếp.** Chúng chủ yếu xử lý draw/submission hoặc vẽ nhiều instance hiệu quả hơn theo điều kiện phù hợp.
8. **Không.** Frame Debugger giúp xem pass/draw, còn số ms cần GPU timing/capture thích hợp.
9. Để giảm ảnh hưởng lần đầu compile/tải và phát hiện drift do nhiệt/điều kiện chạy.
10. `16,67 − 2,00 = 14,67 ms`; vẫn phải xem CPU, VRAM, hình ảnh và các cảnh nặng khác.

**Ghi nhớ:** chi phí shader là **chi phí thực trên GPU mục tiêu với một workload cụ thể**, không phải số node, tên shader hay cảm nhận trong Editor. Bắt đầu từ ngân sách frame time, cô lập A/B trên cùng scene và build, quan sát GPU time cùng pass/overdraw, rồi tối ưu nguyên nhân thật mà vẫn giữ chất lượng hình ảnh và hành vi gameplay cần thiết.
