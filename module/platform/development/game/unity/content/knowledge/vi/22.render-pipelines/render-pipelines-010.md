# Sử dụng công cụ phân tích frame để hiểu các bước render

Một khung hình trong Unity không đơn giản là “Camera vẽ tất cả GameObject một lần”. Để xuất ra hình ảnh cuối, render pipeline có thể tạo shadow map, dựng depth, tô các vật thể opaque, xử lý transparent, áp dụng post-processing và sao chép kết quả ra màn hình. Cùng một Mesh có thể xuất hiện trong **nhiều rendering event**; một hiệu ứng toàn màn hình có thể rất tốn GPU dù chỉ có vài draw call. Vì vậy, trước khi tối ưu Shader, Material hay Renderer Feature, hãy **xem pipeline thực sự làm gì trong một frame**.

Bài thuộc chương **Render pipeline** của **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ kết hợp **Frame Debugger**, **Profiler**, **Render Graph Viewer** (khi URP có hỗ trợ) và **RenderDoc** để đi từ hiện tượng hình ảnh đến bằng chứng về pass, draw call, tài nguyên render và chi phí CPU/GPU.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **frame**, **render pass**, **rendering event**, **draw call**, **render target** và **shader pass**.
- Dùng **Unity Frame Debugger** để bước qua các sự kiện render, xem hình ảnh được dựng từng phần và đọc trạng thái draw call.
- Nhận diện các nhóm bước điển hình: shadow, depth, opaque, skybox, transparent, post-processing, UI và final output.
- Dùng **Render Graph Viewer** của URP để xem quan hệ pass–resource, resource lifetime và pass bị loại bỏ; biết vì sao thông tin đó không trùng hoàn toàn với Frame Debugger.
- Kết hợp **Rendering Profiler / GPU Usage** với thống kê draw call, SetPass, RenderTexture và thời gian frame; tránh kết luận “ít draw call = GPU luôn nhanh hơn”.
- Biết khi nào cần **RenderDoc** để kiểm tra sâu trạng thái pipeline GPU, texture, depth/blend hoặc lịch sử pixel.
- Xây dựng một kịch bản **A/B có kiểm soát** để xác định nguyên nhân hình ảnh sai hoặc frame chậm.
- Đọc kết quả khác nhau giữa Built-in, URP và HDRP mà không nhầm thứ tự pass của một dự án thành quy luật cố định của mọi dự án.

## 2. Bản đồ công cụ: dùng cái nào để trả lời câu hỏi gì?

| Công cụ | Câu hỏi chính | Mở ở đâu? | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Frame Debugger** | “Trong frame này, Unity đã thực thi những sự kiện/draw call nào, theo thứ tự nào?” | **Window > Analysis > Frame Debugger**. | Mạnh về **trật tự và trạng thái**, không phải phép đo chi phí GPU chính xác của từng event. |
| **Game view Stats** | “Tổng batches, SetPass, triangles… khoảng bao nhiêu?” | Bật **Stats** trong Game view. | Tổng quan nhanh; không chỉ ra pass/object gây chi phí. |
| **Profiler > Rendering** | “Số batches, SetPass, vertices, render texture thay đổi thế nào qua thời gian?” | **Window > Analysis > Profiler**. | Các counter không thay thế GPU timing thực tế. |
| **Profiler > CPU Usage** | “CPU đang mất thời gian ở render loop, scripts, culling hay chờ GPU?” | Profiler, module **CPU Usage**, Timeline/Hierarchy. | Marker chờ không luôn có nghĩa GPU là bottleneck; cần đọc ngữ cảnh. |
| **Profiler > GPU Usage** | “GPU mất thời gian ở đâu khi module/API hỗ trợ?” | Profiler, bật module **GPU Usage**. | Phụ thuộc nền tảng, graphics API, setting; có trường hợp không hỗ trợ. |
| **Render Graph Viewer (URP)** | “Pass nào đọc/ghi tài nguyên nào, pass nào bị cull hoặc ghép?” | **Window > Analysis > Render Graph Viewer** trong phiên bản URP hỗ trợ. | Không có ở mọi phiên bản/renderer; không phải trình đo GPU millisecond. |
| **RenderDoc** | “Draw này dùng texture, shader, depth/blend state nào? Một pixel được tạo ra ra sao?” | Capture frame qua tích hợp Editor hoặc ứng dụng tương thích. | Cần graphics API/platform được hỗ trợ; capture có overhead và không thay thế profiling trên thiết bị đích. |

**Quy tắc chọn:** lỗi hình ảnh hoặc thứ tự → bắt đầu bằng **Frame Debugger**; số liệu hiệu năng → bắt đầu bằng **Profiler**; quan hệ pass/resource trong URP Render Graph → **Render Graph Viewer**; nghi ngờ shader, depth, blend, texture ở một draw cụ thể → **RenderDoc**.

## 3. Hiểu một frame trước khi mở công cụ

### 3.1. Các thuật ngữ không đồng nghĩa

| Thuật ngữ | Ý nghĩa thực hành |
| --- | --- |
| **Frame** | Một kết quả hiển thị mà ứng dụng chuẩn bị để trình bày. Một frame có thể gồm nhiều Camera và nhiều pass. |
| **Render pass** | Một công đoạn đọc/ghi các tài nguyên render; trong Render Graph có thể là raster/compute/unsafe pass. |
| **Rendering event** | Đơn vị mà Frame Debugger cho phép duyệt trong trình tự render; có thể là draw call, clear hoặc bước khác. |
| **Draw call** | Lệnh gửi GPU vẽ hình học theo trạng thái render/shader đã chọn; một GameObject không nhất thiết ứng với đúng một draw call. |
| **Shader pass** | Một phần của Shader mô tả một kiểu vẽ, ví dụ forward lighting, shadow caster hoặc depth-only. |
| **Render target** | Texture/buffer mà GPU đang ghi kết quả màu, depth, shadow hoặc dữ liệu trung gian. |
| **Blit / fullscreen pass** | Bước xử lý/sao chép trên vùng ảnh, thường dùng cho hiệu ứng màn hình hoặc chuyển target; không nhất thiết vẽ Mesh trong Scene. |
| **SetPass / state change** | Việc đổi shader pass/trạng thái để vẽ; có thể gây CPU overhead ngay cả khi số draw call không quá lớn. |

**Một Mesh không nhất thiết chỉ xuất hiện một lần.** Một nhân vật có thể được vẽ vào **shadow map**, rồi vào **depth prepass** (nếu pipeline cần), sau đó vào **opaque color pass**. Đây là những công việc có mục tiêu khác nhau, không nhất thiết là render trùng do lỗi.

### 3.2. Luồng render thường thấy — không phải thứ tự bất biến

```mermaid
flowchart TD
    C["Culling và chuẩn bị dữ liệu camera"]
    S["Shadow maps (khi bật bóng)"]
    D["Depth / Depth-Normals prepass (nếu cần)"]
    O["Opaque geometry / G-buffer hoặc forward shading"]
    K["Skybox và các bước camera khác"]
    T["Transparent objects / particles"]
    P["Post-processing / các pass xử lý ảnh"]
    F["Final blit / Output target"]
    U["UI / Overlay theo camera và render mode"]
    C --> S --> D --> O --> K --> T --> P --> F --> U
```

Sơ đồ là **mô hình nhận thức**, không phải lời cam kết tất cả pass đều tồn tại hoặc UI luôn được vẽ cuối cùng. Thứ tự thực tế phụ thuộc:

- **Built-in Render Pipeline / URP / HDRP** và các Asset cài đặt.
- **Forward vs Deferred**, depth texture, SSAO, HDR, MSAA, opaque texture và post-processing.
- **Renderer Features**, Custom Pass, Render Graph optimization và các pass compute.
- **Camera stacking**, RenderTexture, XR, nhiều Camera và kiểu Canvas UI.
- Nền tảng và graphics API, có thể làm một số pass được hợp nhất hoặc sắp xếp lại.

**Hãy xem Event Hierarchy của chính dự án** thay vì cố ép mọi dự án có đúng các bước trong sơ đồ.

## 4. Preflight: xác định render pipeline và cấu hình đang chạy

Trước khi so sánh frame, ghi lại:

1. **Unity Editor version**, package **URP/HDRP** trong **Package Manager** (nếu có) và **Build Target**.
2. Vào **Edit > Project Settings > Graphics**, xem có Render Pipeline Asset hay không; kiểm tra thêm **Project Settings > Quality**, vì Quality level có thể gán asset khác.
3. Với URP, xem **URP Asset** và **Renderer Data** được Camera sử dụng; một Renderer Feature có thể chỉ tồn tại ở một Renderer.
4. Xem Camera: **Render Type (Base/Overlay nếu dùng URP)**, target texture, HDR, post-processing, renderer index, culling mask và camera stack.
5. Cố định **độ phân giải Game view**, render scale, VSync/target frame rate, dynamic resolution và trạng thái Play để những lần so sánh có ý nghĩa.
6. Khi quan sát bằng Frame Debugger, đảm bảo đang chọn đúng **Editor hoặc Player target** và **đúng Camera/RenderTexture**.

### 4.1. Built-in, URP, HDRP khác nhau như thế nào khi đọc frame?

| Pipeline | Điều thường thấy | Điều phải tránh giả định |
| --- | --- | --- |
| **Built-in** | Nhóm draw theo Camera, shader pass, shadow, forward/deferred; Frame Debugger vẫn hữu ích. | Không mặc định có **URP Render Graph Viewer** hoặc **Scriptable Renderer Feature**. |
| **URP** | Pass từ Universal Renderer, có thể xuất hiện `ExecuteRenderGraph` ở phiên bản Render Graph. | Không phải mọi URP đều dùng Render Graph; có phiên bản/Compatibility Mode khác. |
| **HDRP** | Hệ pass phức tạp hơn: depth, G-buffer, lighting, decals, volumetrics, post… tùy setting. | Không lấy số lượng và tên pass của một HDRP Scene làm mẫu chung cho URP. |
| **Custom SRP** | Event và pass do pipeline do nhóm tự viết sắp xếp. | Không thể suy pass chỉ từ tên pipeline; cần đọc cấu hình và Frame Debugger. |

Frame Debugger có thể dùng cho cả các pipeline trên. Riêng **Render Graph Viewer** trong bài được mô tả theo **URP của Unity 6**; nếu menu không có, hãy kiểm tra phiên bản Editor/URP và chế độ renderer trước khi tìm lỗi.

## 5. Thao tác Frame Debugger từ đầu đến cuối

### 5.1. Mở công cụ và chọn frame

1. Mở Scene cần phân tích, vào **Play Mode** nếu cần trạng thái gameplay thực.
2. Chọn **Window > Analysis > Frame Debugger**.
3. Trong thanh công cụ Frame Debugger, chọn **Target = Editor** để quan sát Game view trong Editor; nếu dùng bản build có hỗ trợ attach, chọn Player tương ứng.
4. Bấm **Enable**. Unity hiển thị danh sách **rendering events** của frame đang được phân tích.
5. Chọn sự kiện đầu hoặc dùng thanh **event scrubber**, nút Previous/Next để tiến từng bước.
6. Nhìn **Game view / Render Target Preview**: hình ảnh chỉ gồm kết quả tới sự kiện đang chọn. Mỗi lần tiến thêm, quan sát phần mới xuất hiện.
7. Chọn event chứa một Mesh để xem thông tin Shader, Pass, Render Target, Material và trạng thái liên quan.
8. Khi xong, **Disable** Frame Debugger trước khi đánh giá FPS/hiệu năng bình thường.

**Lưu ý theo phiên bản:** cách Frame Debugger cập nhật/tạm giữ trạng thái có thể khác giữa các Unity release và mục tiêu Editor/Player. Nếu Scene có quá nhiều đối tượng thay đổi mỗi frame, cố định trạng thái gameplay hoặc tạo một Scene nhỏ có thể tái hiện trước khi đọc Event Hierarchy. **Không lấy số FPS khi đang bật Frame Debugger làm hiệu năng bình thường**.

### 5.2. Ba vùng cần đọc

| Khu vực | Bạn cần tìm |
| --- | --- |
| **Event Hierarchy** | Tên nhóm pass/event, thứ tự, Camera, shader pass, draw call, clear, blit… |
| **Event Information / Details** | Draw Calls, Mesh(es), Used Shader, Original Shader, Pass, LightMode, RenderTarget, Batch cause và trạng thái depth/blend khi có. |
| **Output / Render target** | Texture màu, depth, G-buffer, shadow hoặc buffer trung gian đang được xem; kiểm tra đúng target/color channel. |

Với event của SRP Batcher, **Batch cause** (nếu được hỗ trợ/hiển thị) giúp biết vì sao event không được ghép theo hướng tối ưu SRP Batcher với event trước. Đây là **dấu hiệu để điều tra**, không phải bằng chứng duy nhất cho một mức tăng FPS.

### 5.3. Quy trình “tìm object này được vẽ lúc nào”

Giả sử một Cube bị biến mất:

1. Chọn **Camera** và Culling Mask phù hợp; xác nhận Cube có Renderer và nằm trong frustum.
2. Trong Event Hierarchy, tìm nhóm vẽ opaque hoặc transparent tương ứng Material của Cube.
3. Bước qua các event; chú ý thời điểm Cube xuất hiện trên render target.
4. Nếu không có event vẽ Cube: kiểm tra **Culling Mask, layer, renderer.enabled, material queue, occlusion culling, shader support**.
5. Nếu có event nhưng Cube không xuất hiện trong color output: kiểm tra **Depth Test (ZTest)**, **ZWrite**, **Cull**, alpha/Blend, render target và shader output.
6. Nếu Cube xuất hiện rồi biến mất sau pass khác: tìm event **sau đó** đã ghi đè/clear/compose lên target nào.

**Đừng kết luận Cube chưa render chỉ vì không thấy trong màn hình cuối**. Nó có thể được vẽ vào shadow/depth mà không được vẽ vào color target, hoặc color đã bị ghi đè ở pass sau.

## 6. Đọc từng nhóm bước trong một frame

### 6.1. Shadow maps: vật thể được vẽ “lần nữa”

Nếu Camera có Directional Light bật shadow và object có **Cast Shadows**, hệ render có thể vẽ object vào **shadow map** trước color pass. Một bức tường vẽ trong shadow pass chưa tạo màu tường trên màn hình; nó chỉ đóng góp thông tin che khuất ánh sáng.

**Thử:** chọn event shadow, xem RenderTarget và Shader Pass/LightMode có liên quan ShadowCaster; sau đó tiến đến opaque pass để thấy màu thật của tường. Nếu tắt shadow trên Light, các shadow-related events có thể thay đổi hoặc biến mất — tùy pipeline/setting.

### 6.2. Depth prepass / Depth-Normals

Một pipeline có thể cần depth để làm SSAO, screen-space effects, soft particles hoặc tối ưu/điều phối phép thử độ sâu. Khi đó các object opaque có thể được vẽ vào **depth-only** hoặc **depth-normals** trước color pass.

**Thử:** xem target depth; chọn pass và kiểm tra Shader Pass tương ứng. Trong Scene không cần tính năng đó, depth prepass có thể **không tồn tại** hoặc bị thay thế bằng cách lấy depth khác.

### 6.3. Opaque color: phần chính của hình học kín

Opaque thường tận dụng depth testing để tránh vẽ những phần bị che, tùy thứ tự sắp xếp. Một Mesh sử dụng nhiều Material/submesh hoặc nhiều shader pass có thể tạo nhiều draw call.

Đọc các trường:

- **Mesh/Indices/Vertices:** kiểm tra hình học nào được đưa đi vẽ.
- **Used Shader / Pass / Keywords:** xác định shader variant và loại pass.
- **RenderTarget:** chắc chắn đang xem đúng color attachment.
- **ZTest / ZWrite / Cull:** kiểm tra che khuất và hướng mặt tam giác.

Trong Deferred, color/material properties có thể được vẽ vào **G-buffer** rồi sử dụng ở pass lighting; vì thế không phải mọi object đã có màu hoàn chỉnh ngay tại event G-buffer.

### 6.4. Transparent và ParticleSystem

Transparent thường cần **blending** với màu đã có và có thể gây **overdraw** lớn: nhiều lớp bán trong suốt cùng được tô trên một vùng pixel. Những Sprite/ParticleSystem phủ toàn màn hình có thể tốn GPU dù tổng draw call nhỏ.

**Thử:** đặt một ParticleSystem hoặc các Quad dùng Material transparent, xem event của transparent. Nếu tắt nhóm hiệu ứng, tổng draw calls có thể giảm không đáng kể nhưng GPU time có thể giảm rõ rệt do giảm lượng pixel được tô.

Không đánh đồng **sort order của transparent** với opaque: thuật toán xếp và xử lý depth/blend khác, hiện tượng sai thứ tự trong suốt cần xem **Render Queue, ZWrite, sorting settings và pass**.

### 6.5. Post-processing, Blit, UI và output

Bloom, color grading, tone mapping, AA hoặc hiệu ứng custom có thể dùng **fullscreen pass** và RenderTexture trung gian. UI có thể được vẽ theo Canvas render mode/camera stack sau hoặc trong các bước khác.

**Thử:** đi đến các event cuối frame, ghi nhận:

1. Trước post-process, image đang ở render target nào?
2. Pass nào ghi kết quả sau hiệu ứng?
3. Có Final Blit/copy ra backbuffer không?
4. Canvas UI xuất hiện ở Camera nào và sau bước nào?

Một **Renderer Feature** custom đọc/ghi màu Camera có thể phát sinh thêm copy/pass; không nên loại bỏ chỉ vì thấy “pass lạ”. Hãy xác minh mục đích của nó và đo chi phí trước khi tối ưu.

## 7. URP Render Graph Viewer: hiểu pass và tài nguyên

Trong Unity 6 với URP dùng Render Graph, mở **Window > Analysis > Render Graph Viewer**. Công cụ hiển thị một đồ thị đã được URP tối ưu cho Camera/frame đang chọn. Đây là cách tốt để hiểu **pass nào đọc resource nào, pass nào ghi resource nào và vì sao một pass tồn tại hoặc bị loại bỏ**.

### 7.1. Thực hiện một lượt xem

1. Xác minh dự án đang dùng **URP có Render Graph**; phiên bản cũ hoặc **Compatibility Mode** có thể không hiển thị cùng đồ thị.
2. Mở **Render Graph Viewer** và chọn Camera/Render Graph phù hợp.
3. Dùng **Capture / Refresh / Auto Update** tùy UI phiên bản để xem frame cần nghiên cứu.
4. Mở rộng danh sách **passes** và **resources**; chọn một texture trung gian.
5. Theo đường đọc/ghi: **pass tạo resource → những pass sử dụng → lần sử dụng cuối**.
6. Kiểm tra pass bị **culled**, được **merged** hoặc dùng imported/external resource nếu Viewer thể hiện.
7. Nếu có custom Renderer Feature, tìm pass do bạn thêm, xem nó nhận color/depth input và tạo output nào.

**Tên nút/cách chọn Camera có thể khác nhau giữa Unity 6.0 và các bản URP mới hơn.** Hãy đối chiếu tài liệu theo phiên bản package đang cài; khái niệm quan trọng là **quan hệ giữa pass và resource**, không phải vị trí cố định của nút Capture.

### 7.2. Vì sao một pass có thể không xuất hiện trong Frame Debugger?

Trong chế độ Render Graph, Frame Debugger thường nhóm event dưới **`ExecuteRenderGraph`** với các event con gắn nhãn pass/subpass. Tuy nhiên, **Frame Debugger chủ yếu hiển thị các render pass chứa draw call**; có những pass compute, pass bị cull hoặc hoạt động quản lý resource không thể hiện đầy đủ theo cùng cách.

Vì vậy:

| Câu hỏi | Công cụ phù hợp hơn |
| --- | --- |
| Draw call đã dùng Mesh/Shader nào? | Frame Debugger. |
| Pass compute nào đọc và ghi Texture X? | Render Graph Viewer; khi cần kiểm sâu, dùng GPU capture. |
| Pass bị loại bỏ vì output không được sử dụng? | Render Graph Viewer với bộ lọc **Culled** nếu được hỗ trợ. |
| Resource tồn tại từ pass nào tới pass nào? | Render Graph Viewer, xem các liên kết đọc/ghi/lifetime. |
| Pass thực sự tốn bao nhiêu milliseconds GPU? | GPU Profiler/timing hoặc capture hỗ trợ, không suy từ thứ tự đồ thị. |

### 7.3. Resource lifetime không giống lifetime GameObject

Một **texture tạm** trong Render Graph có thể được tạo ngay trước khi pass ghi và được giải phóng/tái sử dụng bộ nhớ sau lần đọc cuối. Đây là tối ưu **bộ nhớ GPU theo frame**. Nó **không** tương đương hủy RenderTexture asset, Prefab hoặc GameObject trong Scene.

**Imported/external resource** có thể tồn tại ngoài Render Graph hoặc qua nhiều frame/Camera; hệ thống không tự sở hữu vòng đời của toàn bộ resource đó. Khi debug rò rỉ RenderTexture của một Renderer Feature, hãy phân biệt resource tạm do graph quản lý với texture do code tự tạo/giữ.

## 8. Profiler: phân biệt thống kê render với chi phí frame

Frame Debugger cho biết **đã xảy ra gì**. Profiler giúp kiểm chứng **chi phí** của những thay đổi đó trong một khoảng thời gian.

### 8.1. Đọc những counter quan trọng

Mở **Window > Analysis > Profiler**, chọn module **Rendering**; có thể bật thêm **CPU Usage**, **GPU Usage** khi được hỗ trợ.

| Chỉ số | Đọc thế nào? | Không nên kết luận |
| --- | --- | --- |
| **Batches** | Số nhóm draw được xử lý trong một frame; có thể bị ảnh hưởng batching/instancing. | “Một batch luôn bằng một GameObject.” |
| **SetPass Calls** | Số lần chuyển shader pass/trạng thái; hữu ích cho CPU rendering overhead. | “Giảm 10 SetPass chắc chắn tăng 10 FPS.” |
| **Triangles / Vertices** | Khối lượng hình học submit/render theo counter tương ứng. | “Hình học là bottleneck” khi chưa có GPU timing. |
| **Render Textures / Changes / Bytes** | Số lượng, memory và thay đổi render target. | “Ít RenderTexture chắc chắn hiệu năng tốt hơn” trong mọi trường hợp. |
| **Shadow Casters** | Số object tham gia đổ bóng theo cách Unity thống kê. | “Mỗi caster chỉ tạo một shadow draw.” |
| **CPU Usage** | Thời gian CPU scripting/render/culling/waiting. | CPU marker **WaitForTargetFPS** là lỗi render. |
| **GPU Usage / GPU time** | Thời gian GPU thực thi các công đoạn khi nền tảng/API cho phép đo. | Có GPU profiler ở mọi thiết bị và API. |

**SRP Batcher không nhất thiết giảm số draw call.** Nó có thể giảm CPU overhead do thay đổi trạng thái giữa các draw, trong khi **GPU instancing** có thể gộp nhiều bản sao Mesh/Material thành ít draw calls hơn. Cả hai là tối ưu khác mục tiêu; nhìn riêng con số Batches có thể gây hiểu nhầm.

### 8.2. CPU-bound hay GPU-bound?

Với mục tiêu 60 FPS:

\[
\text{Ngân sách mỗi frame} = \frac{1000}{60} \approx 16{,}67\ \text{ms}.
\]

Với 30 FPS: khoảng **33,33 ms**; với 120 FPS: khoảng **8,33 ms**.

Ví dụ minh họa (không phải số đo từ một dự án cụ thể):

| Trường hợp | CPU frame work | GPU frame work | Hướng điều tra |
| --- | ---: | ---: | --- |
| A | 19 ms | 9 ms | Có thể **CPU-bound**: script, culling, render thread, batching/SetPass. |
| B | 8 ms | 22 ms | Có thể **GPU-bound**: overdraw, full-screen effects, shadows, shader cost, bandwidth. |
| C | 10 ms | 11 ms | Kiểm thêm VSync, chờ frame, loading spikes, thiết bị và cách đo. |

CPU và GPU có thể **chạy chồng lấp theo pipeline**, nên **không cộng đơn giản 8 + 22 = 30 ms** để suy FPS. Thời gian hiển thị còn bị ảnh hưởng bởi VSync, buffering, độ trễ và đo đạc. Trong trường hợp B, thử giảm render scale hoặc tắt hiệu ứng fullscreen có kiểm soát rồi **đo lại GPU time**.

### 8.3. Giới hạn của GPU Usage Profiler

GPU profiling phụ thuộc **graphics API, platform, hardware và cấu hình**. Không phải mọi bản Android/Vulkan, iOS/Metal hay chế độ Graphics Jobs đều có cùng hỗ trợ trong Unity GPU Usage module. Nếu module không có dữ liệu:

- Kiểm tra bảng hỗ trợ của **đúng phiên bản Unity**.
- Cân nhắc công cụ GPU đặc thù của nền tảng hoặc **RenderDoc** khi API hỗ trợ.
- Vẫn có thể dùng Rendering/CPU Profiler để thu hẹp phạm vi, nhưng **đừng bịa GPU milliseconds** từ draw-call count.

**Hãy profile bản build trên thiết bị đích.** Editor còn có Scene view, Inspector, Profiler/Debugger overhead và môi trường GPU khác bản mobile.

## 9. RenderDoc: khi cần xem sâu draw call và trạng thái GPU

Frame Debugger thường đủ để tìm pass vẽ thừa, RenderTarget sai hoặc thứ tự render. Nếu cần xem **Texture thực sự được bind, các state của pipeline, shader resource, pixel history hoặc dữ liệu buffer**, RenderDoc là công cụ GPU capture bổ sung.

### 9.1. Capture từ Unity Editor (khi hỗ trợ)

1. Cài phiên bản **RenderDoc tương thích** và xác minh **graphics API** hiện tại được công cụ hỗ trợ.
2. Mở Scene cần debug, lưu thay đổi, sau đó dùng tùy chọn **Load RenderDoc** ở tab Game/Scene view nếu Unity phát hiện được phần mềm.
3. Sau khi tích hợp được bật, nhấn nút **capture frame** trên thanh công cụ Game/Scene view.
4. Mở capture trong RenderDoc, chọn một draw/event.
5. Kiểm tra pipeline state, textures, render targets, depth/stencil, mesh data và shader stages ở thời điểm đó.
6. Nếu cần, dùng **Pixel History**/debug shader ở môi trường và API hỗ trợ để tìm lý do một pixel không có màu như kỳ vọng.

Việc tích hợp có thể yêu cầu **khởi tạo lại graphics device**; lưu Scene trước. Không phải mọi OS/API hỗ trợ capture giống nhau. RenderDoc capture có thể thực hiện cho Player tương thích bằng quy trình của RenderDoc, không nhất thiết có cùng nút tích hợp như Editor.

### 9.2. Tình huống RenderDoc phát huy tác dụng

**Vật thể trong suốt bị tối hoặc mất:** Frame Debugger xác định draw call có chạy; RenderDoc cho biết **Blend state, bound textures, depth/stencil state, shader output** và có thể giúp truy vết pixel. Nếu nguyên nhân là import texture sRGB/linear, nhầm alpha hoặc shader variant, cần xem trạng thái/texture thay vì chỉ đếm draw calls.

**Đừng dùng capture có overhead làm thước đo FPS trực tiếp.** Phân tích trạng thái là mục đích chính; số liệu thời gian cần được xác minh bằng công cụ profiling thích hợp trên target.

## 10. Thực hành: phân tích một Scene URP theo từng bước

Mục tiêu: dựng một Scene nhỏ có **opaque, shadow, transparent và post-process**, sau đó quan sát thứ tự frame, số sự kiện và tác động tới GPU/CPU. Nếu dự án đang dùng Built-in/HDRP, vẫn có thể thực hành Frame Debugger; phần Render Graph Viewer chỉ áp dụng khi URP có hỗ trợ.

### 10.1. Chuẩn bị Scene và ba nhóm nội dung

Tạo Scene mới hoặc một Scene thực hành độc lập:

| GameObject | Thiết lập | Mục đích |
| --- | --- | --- |
| **Main Camera** | Camera nhìn toàn bộ vùng; cố định vị trí, FOV và độ phân giải Game view. | Chỉ rõ frame đang xem. |
| **Directional Light** | Bật Cast Shadows; đặt góc để bóng rõ trên sàn. | Sinh shadow-related passes. |
| **Ground** | Plane + Material opaque. | Nhận bóng và có depth/opaque draw. |
| **OpaqueGroup** | 10 Cube; 5 dùng chung Material, 5 dùng các Material khác nhau. | So ảnh hưởng của draw batching/state. |
| **TransparentGroup** | 5–10 Quad/ParticleSystem phủ chồng nhau, Material transparent. | Tạo overdraw có thể quan sát. |
| **PostFxVolume** | Global Volume có Bloom hoặc Color Adjustments nếu URP hỗ trợ; Camera bật Post Processing. | Sinh bước xử lý ảnh. |

**Quan trọng:** nếu Camera/URP Asset chưa bật post-processing tương ứng, việc có Volume trong Hierarchy **không đảm bảo có pass post-process**. Với shadow cũng vậy: cần Light bật shadows, object Cast/Receive Shadow và URP Asset/camera cho phép.

Thiết lập Scene có thể khác nếu dùng Deferred; không cố gọi một pass nào đó “bị thiếu” chỉ vì tên không trùng tài liệu.

### 10.2. Quy trình baseline: không chỉnh setting vội

1. **Save Scene**; Play và để các hiệu ứng ổn định.
2. Ghi **Pipeline/Renderer, độ phân giải, Render Scale, MSAA/HDR, Shadow setting**.
3. Bật **Game view Stats**, ghi Batches, SetPass, Triangles, Vertices.
4. Mở **Profiler > Rendering/CPU/GPU** (nếu được hỗ trợ) và ghi median/range của một khoảng frame đại diện; bỏ qua các frame khởi tạo Scene.
5. Mở **Frame Debugger**, chọn Editor, bấm Enable.
6. Đếm hoặc ghi lại **nhóm event** có ý nghĩa: shadow, opaque/depth, transparent, post, final output.
7. Đi tới draw của một Cube; ghi **Shader/Pass/RenderTarget/Batch cause** nếu có.
8. Đi tới transparent pass; xác nhận các Quad/Particle xuất hiện **sau các bước opaque** trong cấu hình hiện tại.
9. Đi tới post-process; ghi target đầu vào/đầu ra và nhìn khác biệt trước/sau pass.
10. Disable Frame Debugger trước khi đo baseline lần tiếp theo.

### 10.3. Script tùy chọn `FrameStudySwitches.cs`

Script sau chỉ giúp **bật/tắt các nhóm đã tạo** bằng nút trong Game view. Đây là công cụ quan sát nhanh; vì `OnGUI` tạo thêm UI/draw work, **hãy tắt hoặc không dùng script trong phép đo hiệu năng cuối**. Có thể thay bằng cách bật/tắt nhóm ở Edit Mode rồi build A/B.

```csharp
using UnityEngine;

public sealed class FrameStudySwitches : MonoBehaviour
{
    [SerializeField] private GameObject opaqueGroup;
    [SerializeField] private GameObject transparentGroup;
    [SerializeField] private GameObject postFxVolume;
    [SerializeField] private Light shadowLight;

    private LightShadows initialShadows;

    private void Awake()
    {
        if (shadowLight != null)
            initialShadows = shadowLight.shadows;
    }

    private void OnGUI()
    {
        GUILayout.BeginArea(
            new Rect(12, 12, 300, 185), GUI.skin.box);

        GUILayout.Label("FRAME ANALYSIS SCENE");

        if (GUILayout.Button("Toggle opaque objects") &&
            opaqueGroup != null)
        {
            opaqueGroup.SetActive(!opaqueGroup.activeSelf);
        }

        if (GUILayout.Button("Toggle transparent VFX") &&
            transparentGroup != null)
        {
            transparentGroup.SetActive(!transparentGroup.activeSelf);
        }

        if (GUILayout.Button("Toggle post-processing Volume") &&
            postFxVolume != null)
        {
            postFxVolume.SetActive(!postFxVolume.activeSelf);
        }

        if (GUILayout.Button("Toggle light shadows") &&
            shadowLight != null)
        {
            shadowLight.shadows =
                shadowLight.shadows == LightShadows.None
                    ? initialShadows
                    : LightShadows.None;
        }

        GUILayout.EndArea();
    }
}
```

Gắn script lên Empty GameObject, gán các nhóm trong Inspector; khi khởi tạo nhớ đặt **Light.shadows = Soft hoặc Hard**, không phải None, nếu muốn nút Toggle hoạt động hai chiều. Nếu một lựa chọn không tạo thay đổi trong Frame Debugger, kiểm tra Camera/URP Asset/Renderer Feature trước khi cho rằng script bị lỗi.

### 10.4. Chạy từng phép thử A/B

**Phép thử A — Shadow:** giữ mọi thiết lập, bật/tắt Shadows trên Light. So event shadow, Batches/SetPass, GPU time và hình ảnh. Không tắt cả Light vì việc đó thay đổi nhiều thứ ngoài shadows.

**Phép thử B — Transparent:** giữ Camera, lighting, post-process; bật/tắt TransparentGroup. So GPU time và số event. Nếu GPU time giảm mạnh trong khi draw calls giảm ít, nghi ngờ **overdraw/fill-rate/shader cost**, nhưng cần kiểm thêm độ phân giải và GPU capture.

**Phép thử C — Post-process:** bật/tắt PostFxVolume; so các pass fullscreen và GPU time. Nếu pass vẫn tồn tại, có thể pipeline dùng chung pass cho tác vụ khác hoặc Volume không điều khiển nó; phải xem cấu hình cụ thể.

**Phép thử D — Opaque Materials:** so 10 Cube dùng chung Material với 10 Cube dùng các Material/shader khác nhau (giữ hình học/camera cố định). Quan sát SetPass, batches và SRP Batcher behavior, rồi đo CPU rendering overhead.

**Mỗi phép thử bắt đầu từ cùng một baseline**. Không chạy theo chuỗi “tắt shadows → tắt VFX → tắt post” rồi xem thay đổi tổng cộng là lợi ích riêng của post-processing.

### 10.5. Bảng ghi kết quả mẫu

Điền dữ liệu **đo thực tế** của bạn vào mẫu; các dấu gạch chỉ là ô chưa có số:

| Cấu hình | Batches | SetPass | CPU render (ms) | GPU frame (ms) | Nhận xét event |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline | — | — | — | — | Shadow/opaque/transparent/post có mặt? |
| Bỏ shadows | — | — | — | — | Những event shadow nào mất? |
| Bỏ transparent | — | — | — | — | Các draw TransparentGroup nào mất? |
| Bỏ post-process | — | — | — | — | Fullscreen passes có giảm? |
| Dùng chung Material | — | — | — | — | SetPass/Batch cause thay đổi? |

Trong báo cáo kỹ thuật, ghi **phiên bản Unity, thiết bị, GPU/API, độ phân giải, Render Scale, chất lượng shadow và cách thu số**. Một ảnh chụp Event Hierarchy nên ghi kèm Camera, pass và setting — chỉ đưa con số “300 draw calls” là chưa đủ để tái hiện.

## 11. Bốn tình huống chẩn đoán thực tế

### 11.1. “Một object bị vẽ ba lần, có phải render lỗi?”

Bạn thấy Mesh của một nhân vật trong **ShadowCaster**, **DepthOnly** và **ForwardLit**. Đây có thể là hành vi bình thường: tạo bóng, chuẩn bị depth và tô màu. Hãy xác định **đúng mục đích mỗi pass** và tắt tính năng liên quan trong thử nghiệm độc lập. Chỉ đánh dấu render thừa nếu có bằng chứng pass/feature không phục vụ output mong muốn.

### 11.2. “Chỉ 20 draw calls nhưng GPU vẫn chậm”

Một lớp khói transparent phủ gần hết màn hình 10 lần, sử dụng shader phức tạp. Ít draw calls nhưng **rất nhiều pixel** bị blend và tô lại. Frame Debugger chỉ ra những draw đó nằm trong transparent pass; GPU Profiler/capture cho biết chúng tốn thời gian. Thử giảm số lớp particle, kích thước phủ màn hình, overdraw hoặc shader cost rồi đo trên thiết bị đích.

### 11.3. “Có 500 draw calls, vậy SRP Batcher không hoạt động?”

Không thể kết luận thế. SRP Batcher chủ yếu giảm chi phí **thiết lập trạng thái render ở CPU**, không nhất thiết gom 500 object thành một draw. Dùng Frame Debugger xem **Batch cause**, Profiler xem **CPU rendering** và kiểm tra Material/Shader compatibility. Nếu mục tiêu thật là giảm số draw, đánh giá **GPU instancing/mesh batching** phù hợp.

### 11.4. “Tôi thêm Renderer Feature nhưng Frame Debugger không thấy pass”

Trong URP Render Graph, một pass có thể bị **culled** nếu output không được sử dụng, hoặc có thể là pass compute không lộ ra như một draw event. Mở **Render Graph Viewer** để kiểm tra dependency/pass culling; xem cấu hình injection point, Camera, input/output và Render Graph mode. Đừng thêm một Blit vô nghĩa chỉ để làm pass xuất hiện trong Frame Debugger.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Frame Debugger dùng để đo GPU ms.” | Nó chủ yếu dùng **xem thứ tự event và trạng thái**; đo time bằng công cụ profiling/timing hỗ trợ. |
| “Draw calls ít thì game chắc chắn nhanh.” | Còn pixel cost, shader, bandwidth, shadow, overdraw, CPU, memory và resolution. |
| “GameObject = draw call.” | Một object có thể có nhiều Material/pass/Camera; nhiều object cũng có thể được gộp bởi instancing/batching. |
| “SRP Batcher làm giảm mọi draw call.” | SRP Batcher tập trung giảm chi phí CPU render state; không thay thế GPU instancing. |
| “Render Graph Viewer giống Frame Debugger.” | Viewer cho **pass–resource graph**, Frame Debugger cho **render events/draws**. |
| “Pass không thấy trong Frame Debugger nghĩa là không chạy.” | Pass compute, pass không có draw hoặc đã bị cull có thể cần xem graph/capture. |
| “Depth texture chỉ xuất hiện ở đầu frame.” | Tạo/copy depth phụ thuộc pipeline và render features, không có thứ tự cố định. |
| “Profiler trong Editor phản ánh điện thoại.” | Cần kiểm tra bản build và thiết bị đích; một số GPU metric/API không được hỗ trợ. |
| “Disable Debugger không cần thiết.” | Công cụ phân tích có thể gây overhead; phải tắt khi đo gameplay bình thường. |
| “Tắt shadows và VFX cùng lúc chứng minh VFX tốn 6 ms.” | Phải thay **một biến một lần** và so với cùng baseline. |

### 12.1. Nếu Frame Debugger không thấy kết quả mong đợi

Kiểm lần lượt:

1. Đúng **Editor/Player target**, Play Mode và Camera chưa?
2. Render Pipeline Asset có đang bị **Quality override** không?
3. GameObject có **Renderer/Material**, nằm trong Culling Mask và Camera frustum không?
4. Nếu đang tìm shadows, Light/Renderer/pipeline có bật shadows không?
5. Nếu đang tìm post-process, Camera và Volume/Renderer có thực sự bật feature không?
6. Nếu pass liên quan Render Graph, nó có bị culled/merged hoặc không chứa draw call không?
7. Nếu đang xem một RenderTexture, đã chọn **đúng render target**/channel chưa?
8. Nếu kết quả thay đổi quá nhanh, có thể tạo **Scene tái hiện tối thiểu** với chuyển động/camera cố định không?

## 13. Bài tập tự kiểm tra

Hãy giải trước khi xem phần đối chiếu. Các ví dụ số liệu là **giả định để luyện suy luận**, không phải kết quả profiling được đo từ Unity.

### Bài 1 — Phân biệt các pass

Frame Debugger cho thấy `CharacterA` trong ba nhóm: ShadowCaster, DepthOnly và UniversalForward. Hãy nêu mục đích hợp lý của từng nhóm. Vì sao không thể kết luận “đang vẽ trùng vô ích” chỉ từ danh sách này?

### Bài 2 — Chọn công cụ

Bạn muốn biết pass `CustomBloomCombine` đọc texture nào và có bị loại bỏ bởi Render Graph hay không; đồng thời muốn biết một draw sử dụng shader pass nào. Bạn chọn công cụ nào cho từng câu hỏi?

### Bài 3 — GPU-bound hay CPU-bound?

Từ một phép đo giả định: CPU frame work 7 ms, GPU frame work 21 ms, mục tiêu 60 FPS. Nên ưu tiên xem vấn đề CPU batching hay chi phí GPU? Tại sao không cộng 7 + 21 = 28 ms để suy FPS trực tiếp?

### Bài 4 — Overdraw

Bạn tắt TransparentGroup, GPU time giảm từ **20 ms xuống 13 ms**, CPU time gần như giữ nguyên; batches chỉ giảm từ 430 xuống 421. Giả thuyết ưu tiên là gì? Cần thêm phép thử/capture nào để củng cố?

### Bài 5 — SRP Batcher

Sau khi bật SRP Batcher, Batches không giảm đáng kể nhưng CPU rendering time giảm. Đây có thể là kết quả hợp lý không? So sánh ngắn với GPU instancing.

### Bài 6 — Tính ngân sách

Ứng dụng mục tiêu 30, 60 và 120 FPS. Tính ngân sách thời gian xấp xỉ cho một frame ở ba mức trên. Trong phép đo GPU 19 ms, liệu đã đạt ngân sách 60 FPS chưa?

### Bài 7 — Pass không xuất hiện

Trong URP Unity 6, một custom Render Graph pass chỉ tạo texture tạm nhưng output không được pass nào sử dụng. Nó có thể bị cull không? Vì sao Frame Debugger không phải nơi duy nhất để khẳng định chuyện này?

### Bài 8 — Sửa lỗi hiển thị

Một Quad transparent có draw call trong Frame Debugger nhưng hoàn toàn không hiện trên màn hình. Hãy nêu tối thiểu **bốn** thiết lập/trạng thái cần kiểm tra trước khi thay toàn bộ Material.

### Bài 9 — Phương pháp A/B

Bạn tắt shadows, bloom và particle cùng lúc; GPU time giảm 8 ms. Có thể kết luận từng hệ thống tiết kiệm bao nhiêu ms không? Đề xuất một phép đo đúng để biết riêng hiệu quả của bloom.

### Tự đối chiếu

1. **Bài 1:** ShadowCaster tạo bóng, DepthOnly tạo dữ liệu depth, UniversalForward tô màu theo forward. Các pass phục vụ output khác nhau, nên cần xem dependency và mục đích trước khi cho là thừa.
2. **Bài 2:** Render Graph Viewer cho quan hệ texture/pass và culling; Frame Debugger cho draw/shader pass, RenderDoc nếu cần GPU state sâu hơn.
3. **Bài 3:** Ưu tiên GPU: 21 ms vượt ngân sách khoảng 16,67 ms của 60 FPS. CPU/GPU xử lý chồng lấp, frame/present còn chịu VSync và buffering nên không cộng hai số giản đơn.
4. **Bài 4:** Nghi ngờ transparent overdraw/fill-rate hoặc shader pixel cost. Thử giảm độ phân giải/render scale, giảm kích thước particle và xem GPU profiling/RenderDoc; không kết luận chỉ do draw-call count.
5. **Bài 5:** Hợp lý: SRP Batcher giảm CPU overhead của render state trong khi vẫn có nhiều draw; GPU instancing có thể gộp nhiều bản sao Mesh/Material vào ít draw hơn.
6. **Bài 6:** 30 FPS ≈ **33,33 ms**, 60 FPS ≈ **16,67 ms**, 120 FPS ≈ **8,33 ms**. GPU 19 ms chưa đạt ngân sách riêng của 60 FPS.
7. **Bài 7:** Có thể bị cull vì không có output được dùng. Render Graph Viewer cho biết pass bị loại/đọc–ghi resource; Frame Debugger không hiển thị đầy đủ mọi pass compute hoặc pass không có draw.
8. **Bài 8:** Kiểm **Render Queue/sorting**, **ZTest/ZWrite**, **Blend/alpha**, **Cull**, Shader Pass, RenderTarget, Culling Mask, thứ tự fullscreen/post-process và kết quả texture.
9. **Bài 9:** Không. Phải giữ shadows và particle giống baseline, chỉ đổi bloom rồi đo cùng điều kiện; sau đó làm các phép thử độc lập cho shadows/particle.

## 14. Checklist phân tích frame trước khi tối ưu

- [ ] Xác định chính xác **pipeline, Editor/package version, URP/HDRP Renderer và Build Target**.
- [ ] Ghi lại **Camera, RenderTexture, độ phân giải, Render Scale, HDR/MSAA, shadows, post-processing**.
- [ ] Có baseline từ **Profiler/Stats** trước khi thay đổi nội dung Scene.
- [ ] Biết Frame Debugger giúp đọc **trật tự event**, không thay số đo GPU time.
- [ ] Đã xem **Event Hierarchy, Event Information và render target** đúng Camera.
- [ ] Đã phân biệt các pass shadow/depth/opaque/transparent/post và hiểu chúng có thể thay đổi theo pipeline.
- [ ] Với URP Render Graph, kiểm tra pass–resource, culling/merge và imported resource trong **Render Graph Viewer** khi phù hợp.
- [ ] Nếu nghi shader/texture/depth/blend cụ thể, dùng **RenderDoc hoặc công cụ GPU tương thích**.
- [ ] Đọc **Batches, SetPass, CPU, GPU** cùng nhau; không tối ưu chỉ dựa vào một counter.
- [ ] Không nhầm SRP Batcher với GPU instancing hay giả định một GameObject tương ứng một draw.
- [ ] Chỉ đổi **một biến cho mỗi phép thử A/B** và so với cùng baseline.
- [ ] Đã tắt Frame Debugger/capture tool khi đo hiệu năng bình thường.
- [ ] Có số liệu từ **development/release build trên thiết bị đích**, không chỉ từ Game view Editor.
- [ ] Nếu metric GPU không được hỗ trợ trên API/hardware hiện tại, đã dùng công cụ khác và ghi rõ giới hạn.
- [ ] Kết quả đo đi kèm nhận định về **chất lượng hình ảnh**, không đánh đổi bóng/hiệu ứng một cách vô căn cứ.

## 15. Tài liệu tham khảo và kết luận

Các tài liệu Unity chính thức phù hợp để đối chiếu **theo đúng Editor/package version của dự án**:

- [Unity 6 — Introduction to the Frame Debugger](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/profile-rendering/frame-debugger/frame-debugger).
- [Unity 6 — Frame Debugger Event Information](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/profiling/frame-debugger-window-event-information).
- [Unity 6 URP — Analyze a Render Graph](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/render-graph/view).
- [Unity 6 URP — Render Graph Viewer reference](https://docs.unity.com/en-us/engine/6000.0/manual/render-pipelines/universal-render-pipeline/customizing-urp/render-graph/viewer-reference).
- [Unity 6 — Rendering Statistics](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/profiling/rendering-statistics).
- [Unity 6 — GPU Usage Profiler](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/graphics-performance-profiling/profile-rendering/profiler-gpu).
- [Unity 6 — RenderDoc Integration](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/profiling/render-doc-integration).
- [Unity 6 — Introduction to optimizing draw calls](https://docs.unity.com/en-us/engine/6000.0/manual/analysis/graphics-performance-profiling/reduce-draw-calls/optimizing-draw-calls).

**Ghi nhớ:** **Frame Debugger** cho bạn thấy **Unity đã render những gì và theo thứ tự nào**; **Render Graph Viewer** cho thấy **các pass liên hệ với tài nguyên render ra sao**; **Profiler** cho biết **CPU/GPU phải trả giá bao nhiêu** khi phép đo được hỗ trợ; còn **RenderDoc** giúp soi chi tiết trạng thái GPU của một draw cụ thể. Không công cụ nào tự động cho biết cách tối ưu tốt nhất nếu thiếu mục tiêu gameplay, chất lượng hình ảnh và số liệu thiết bị đích.

Với GAME_UNITY, phương pháp hiệu quả là **xác định pipeline → quan sát frame → hình thành giả thuyết → chỉ thay một biến → đo lại trong build → giữ thay đổi có lợi**. Khi làm theo quy trình đó, việc điều chỉnh shadows, shader, material, transparency, RenderTexture hoặc Renderer Feature trở thành quyết định có căn cứ thay vì tối ưu theo cảm giác.
