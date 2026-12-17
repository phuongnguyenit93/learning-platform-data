# Phân tích draw call, batch, vertex, fragment và bandwidth

Khi một scene Unity chạy chậm, con số **300 draw calls** hoặc **1 triệu triangles** không tự cho biết cần tối ưu gì trước. CPU có thể tốn thời gian chuẩn bị lệnh vẽ; GPU có thể bận biến đổi đỉnh (*vertex*), tô nhiều lần cùng một pixel (*fragment/overdraw*) hoặc đọc/ghi dữ liệu quá lớn qua bộ nhớ (*bandwidth*). Giảm một chỉ số không đúng nút thắt thậm chí làm chất lượng hình giảm mà FPS không tăng.

Bài thuộc chương **Tối ưu GPU** của module `GAME_UNITY`, gắn với việc tổ chức scene, prefab, SpriteRenderer/MeshRenderer, material, shader, hiệu ứng và đo hiệu năng trên thiết bị đích. Mục tiêu là đọc đúng **draw call, batch, vertex, fragment và memory bandwidth**, biết sử dụng Unity Profiler cùng Frame Debugger, đưa ra giả thuyết và kiểm tra bằng thí nghiệm trước–sau. Số liệu, tên marker và tính năng batching thay đổi theo phiên bản Unity, render pipeline (Built-in/URP/HDRP), graphics API và phần cứng; cần xác minh bằng build thực tế.

## 1. Theo dõi một đối tượng đi qua pipeline

Sơ đồ đơn giản của một frame:

```text
MAIN THREAD / RENDER THREAD (CPU)
   Cập nhật scene, culling, sắp xếp renderers
   Chuẩn bị material, shader pass, draw commands
                      │
                      ▼
GPU COMMAND PROCESSING
   Vertex processing  →  Rasterization  →  Fragment shading
   (biến đổi đỉnh)       (tạo fragments)   (tính màu, texture, ánh sáng)
                                               │
                                               ▼
                              Depth/stencil, blending, render target
                                               │
                                               ▼
                                  Graphics memory / bandwidth
                                               │
                                               ▼
                                    Present / hiển thị
```

Đây là cách hình dung để chẩn đoán, **không phải sơ đồ đầy đủ của mọi GPU**. GPU hiện đại có nhiều giai đoạn song song, các pass riêng cho shadow/depth/post-processing, tile-based rendering trên nhiều thiết bị mobile và sự chồng lấp giữa các frame CPU/GPU.

Cùng một prefab có thể tạo chi phí ở nhiều giai đoạn:

- 100 enemy có nhiều **material khác nhau**: tăng thay đổi render state và công việc submission phía CPU.
- 100 enemy có mesh rất chi tiết: tăng vertices/triangles cần xử lý trong những pass liên quan.
- 100 particle lớn, bán trong suốt phủ gần hết màn hình: có thể tăng mạnh fragment work và blending dù số triangles thấp.
- Nhiều render target HDR, bloom và full-screen effects: tạo thêm lượt đọc/ghi buffer và chi phí bandwidth.

**Câu hỏi đúng:** frame đang giới hạn bởi CPU tạo lệnh vẽ, GPU geometry, GPU fragment/fill rate, băng thông hay điểm khác? Chỉ sau khi có bằng chứng mới chọn phương pháp tối ưu.

### 1.1. Draw call và batch không đồng nghĩa FPS

- **Draw call/draw command:** yêu cầu vẽ một nhóm hình học trong một pass với trạng thái render cụ thể. Một mesh có thể được vẽ nhiều lần, ví dụ ở shadow pass và main pass.
- **Batch:** nhóm lệnh vẽ được Unity thống kê hoặc tổ chức để giảm overhead tùy pipeline/cơ chế batching. Tên counter, cách tính batch và số draw calls không nhất thiết khớp một–một.
- **SetPass call:** thay đổi hoặc thiết lập trạng thái shader pass/material, thường là đầu mối của chi phí đổi trạng thái CPU; mức ảnh hưởng tùy pipeline.
- **Triangles/vertices:** số lượng hình học được đưa vào xử lý theo phạm vi counter, không cho biết trực tiếp số pixel bị tô.
- **Fragment:** ứng viên pixel/sample được tạo sau rasterization. Một pixel màn hình có thể bị xử lý nhiều lần do các tam giác chồng nhau hoặc nhiều render passes.

Một frame có **ít draw calls nhưng fragment shader rất đắt** vẫn có thể chậm trên mobile; ngược lại frame có nhiều lệnh vẽ nhỏ có thể nghẽn CPU render submission ngay cả khi GPU chưa bận.

## 2. Công cụ đo: Profiler, Frame Debugger và GPU profiler

### 2.1. Chuẩn bị phép đo có thể tái hiện

1. Chọn **Player build trên thiết bị đích**, ví dụ Android/Windows với đồ họa, độ phân giải và Quality Settings cố định. Editor Play Mode dùng để điều tra nhanh nhưng không thay thế số liệu Player.
2. Chốt kịch bản: cùng scene, camera, số NPC, animation, đèn, particle, UI và khoảng thời gian sau warm-up. Tránh so hai capture khi camera nhìn hai hướng khác nhau.
3. Xác định ngân sách: **60 FPS ≈ 16,67 ms/frame**; **30 FPS ≈ 33,33 ms/frame**. Theo dõi cả p50 và p95/p99 frame time, không chỉ FPS trung bình.
4. Mở **Window → Analysis → Profiler**, chọn Player đang chạy qua kết nối được nền tảng hỗ trợ. Mở CPU Usage, Rendering, GPU Usage (nếu khả dụng) và Memory khi cần.
5. Xác định thời gian CPU làm việc, thời gian CPU **đợi GPU/Present/VSync**, thời gian GPU và biến động theo frame. Nếu không có GPU timer, ghi rõ thiếu dữ liệu.
6. Sử dụng **Frame Debugger** trong môi trường được hỗ trợ để xem thứ tự sự kiện render/pass, material/shader và vì sao batching bị tách.
7. Thay một yếu tố, đo lại cùng điều kiện; lưu kết quả gồm phiên bản Unity, pipeline, graphics API, cấu hình và ảnh/capture.

**Profiler có overhead.** Development Build, chế độ recording và kết nối profiler có thể làm sai lệch frame time. Dùng chúng để tìm hotspot, sau đó xác minh cấu hình phát hành bằng công cụ đo tương thích. Frame Debugger chủ yếu giúp hiểu **những gì được vẽ**, không thay thế phép đo thời gian GPU chính xác trên mọi thiết bị.

### 2.2. Nên mở công cụ nào cho dấu hiệu nào?

| Dấu hiệu | Công cụ/Module đầu tiên | Câu hỏi cần trả lời |
| --- | --- | --- |
| CPU cao, GPU thấp nhưng rất nhiều renderers | CPU Usage Timeline/Rendering | Main/render thread mất thời gian tạo lệnh, culling hay chờ? |
| Nhiều batches/SetPass | Rendering + Frame Debugger | Material, shader variant, pass, sorting hay loại batching đang chia nhóm? |
| GPU time cao khi bật post-process | GPU Usage + Frame Debugger/GPU capture | Pass fullscreen nào chiếm thời gian? |
| GPU cao dù triangles thấp | GPU Usage, thử giảm resolution | Có fragment-heavy/overdraw hoặc bandwidth bottleneck không? |
| Camera quay sang rừng cây là lag | Rendering + GPU/CPU Usage | Tăng vertices, alpha-tested leaves, shadow casters hay overdraw? |
| FPS giảm sau khi tăng render scale | GPU Usage + phép thử resolution | Chi phí phụ thuộc diện tích pixel đến mức nào? |
| Tăng VRAM/RAM khi đổi texture | Memory/Memory Profiler + thông tin asset | Texture format/mipmap/render targets có vượt ngân sách? |

**Vùng chờ trong CPU Timeline** (ví dụ marker chờ present) không mặc nhiên nghĩa là CPU đang tính toán nặng. Tên marker thay đổi theo phiên bản và thiết bị. Cần phân biệt **work** với **wait** và kết hợp GPU timing trước khi kết luận CPU-bound/GPU-bound.

## 3. Phân tích draw calls, batches và SetPass

### 3.1. Vì sao những object giống nhau vẫn không batch?

Một batch có thể bị chia do:

- **Khác material hoặc shader pass**: dù texture nhìn gần giống, hai vật liệu sử dụng shader keywords, pass hoặc trạng thái render khác nhau.
- **Material instance riêng**: script gọi `renderer.material` có thể tạo bản material instance cho renderer; nếu không cần sửa từng instance, cân nhắc `sharedMaterial` trong điều kiện phù hợp hoặc thiết kế dữ liệu per-instance có chủ đích.
- **Sorting/transparency**: sprite/UI và vật thể trong suốt phải giữ thứ tự vẽ để ra hình đúng, nên cơ hội gộp khác opaque objects.
- **Shadow/depth/extra light passes**: một object xuất hiện trong nhiều pass, làm số lệnh không chỉ phụ thuộc số GameObject.
- **Render pipeline/shader không tương thích** với batching mode đang bật.
- **Kích thước mesh, vertex attributes, lightmap/light probe, renderer state** hoặc cơ chế batching có ràng buộc riêng.

Ví dụ: 200 sprite có cùng atlas **có thể** batch tốt khi material/shader, sorting và pipeline tương thích, nhưng không thể khẳng định chúng luôn chỉ tạo một draw call. Dùng **Frame Debugger** để quan sát thực tế, sau đó kiểm tra lại trên target.

### 3.2. Các kỹ thuật thường gặp và cái giá phải trả

| Kỹ thuật | Mục đích | Khi nên dùng / giới hạn |
| --- | --- | --- |
| **SRP Batcher** | Giảm CPU overhead khi thiết lập shader/material cho renderer tương thích trong SRP | Rất hữu ích ở URP/HDRP khi shader và cấu hình hỗ trợ; **không đồng nghĩa giảm số draw calls** |
| **GPU Instancing** | Vẽ nhiều instance của hình học giống nhau với material/shader phù hợp theo lệnh instanced | Hữu ích cho nhiều cây, props, projectile tương tự; có ràng buộc shader, data per-instance, pass và culling |
| **Static batching** | Kết hợp hình học tĩnh để giảm chi phí submission theo pipeline | Có thể tăng bộ nhớ hình học, chi phí build/loading và thay đổi granularity culling; không dùng cho object chuyển động tùy ý |
| **Dynamic batching** | Gộp một số mesh động nhỏ theo điều kiện hỗ trợ | Tính khả dụng và lợi ích phụ thuộc phiên bản/pipeline; phần biến đổi trên CPU có thể đắt hơn lợi ích |
| **Texture/Sprite Atlas** | Gom texture để giảm texture/material switching khi điều kiện khác phù hợp | Đặc biệt hữu ích cho 2D/UI; atlas không tự sửa sorting, shader variant hoặc state mismatch |
| **LOD, frustum/occlusion culling** | Không gửi hình học chi tiết/không nhìn thấy tới các pass cần thiết | Giảm vertices và đôi khi draw submission; culling cũng tốn CPU, cần đo |
| **Material/shader variant consolidation** | Giảm phân mảnh render state | Không gom bằng mọi giá nếu làm shader quá phức tạp hoặc mất tính đúng của hình ảnh |

**SRP Batcher và GPU Instancing là hai cơ chế khác nhau**; không mặc định hiệu quả của cả hai được cộng dồn trên cùng renderer. Với `MaterialPropertyBlock`, hãy kiểm tra tác động lên đường SRP Batcher/instancing của phiên bản đang dùng trước khi dùng đại trà để đổi màu hàng nghìn renderer.

### 3.3. Thực hành với Frame Debugger

Trong Unity Editor, ở phiên bản hỗ trợ, mở **Window → Analysis → Frame Debugger** rồi:

1. Chọn camera/scene mong muốn, bật Frame Debugger và đi qua từng event.
2. Tìm nhóm draw thuộc một prefab, xác định **pass** đang vẽ (shadow, depth, opaque, transparent, UI...).
3. Xem **material/shader**, texture, state và thông tin batching/break reason mà debugger cung cấp.
4. So sánh hai prefab cùng mesh nhưng material khác nhau: số SetPass/batches thay đổi ra sao?
5. Thử thay chúng bằng một material chia sẻ hoặc một đường instancing được hỗ trợ.
6. Ghi số liệu Rendering, CPU render thread và **GPU time** trước–sau. Không tuyên bố tối ưu thành công chỉ vì danh sách event ngắn hơn.

**Lưu ý:** số event/debugger của Editor không bảo đảm bằng Player trên thiết bị đích. URP/HDRP, mobile graphics API và pass cấu hình khác nhau có thể làm kết quả thay đổi.

## 4. Vertex processing: hình học và những lần vẽ lặp

**Vertex processing** biến đổi các đỉnh từ không gian local tới clip/screen, có thể bao gồm skinning, morph hoặc logic shader riêng. Số đỉnh được xử lý phụ thuộc mesh, topology/vertex attributes, instancing, culling, LOD và số render pass.

Một mesh có “10.000 vertices” trong công cụ DCC có thể thành số vertices GPU khác vì **tách UV seams, normals, tangents/material boundaries** hoặc yêu cầu import; do đó cần xem mesh và counter thực tế.

### 4.1. Khi nào giảm triangles/vertices có ích?

- Nhân vật có **SkinnedMeshRenderer** nhiều vertices/bones hoặc shader vertex phức tạp.
- Hàng nghìn object nhỏ trong tầm nhìn, nhiều đối tượng dùng mesh độ chi tiết quá cao.
- Một object được vẽ trong **main pass và nhiều shadow/depth passes**, khiến hình học được xử lý nhiều lần.
- Trên thiết bị mobile, vertex throughput/bandwidth và skinning là giới hạn đã đo.

Các biện pháp: giảm chi tiết mesh theo khoảng cách qua **LODGroup** (hoặc công cụ tương đương), giới hạn bone influences phù hợp, tắt shadow caster không cần thiết, tối ưu số object nhìn thấy và tránh vẽ object ngoài camera. Nhưng mỗi thay đổi phải giữ silhouette/animation/collision đúng ở khoảng cách thực tế.

### 4.2. Vì sao nhiều triangles chưa chắc là nút thắt?

Một cảnh có 1 triệu triangles **opaque**, shader rẻ và culling tốt có thể chạy nhanh hơn một cảnh 20.000 triangles là particle lớn phủ kín màn hình. Trường hợp sau tiêu tốn fragment shading và blending nhiều lần trên cùng pixel.

Thử giảm geometry/LOD mà GPU time hầu như không thay đổi là **bằng chứng chưa ủng hộ giả thuyết vertex-bound**. Thử tiếp giảm overdraw, shader cost hoặc render scale theo từng phép thử riêng.

**Không gộp dữ liệu physics và GPU mesh thành một phép đo.** Collider có thể đơn giản hơn/khác hoàn toàn mesh render, còn tối ưu `Rigidbody` và collision matrix tác động CPU physics chứ không tự giảm fragments.

## 5. Fragment shading và overdraw

Sau rasterization, tam giác tạo fragments. Fragment shader có thể lấy mẫu texture, thực hiện phép tính ánh sáng, normal mapping hoặc hiệu ứng khác; depth/stencil, early/late tests và blending quyết định phần nào được ghi ra render target.

**Overdraw** xảy ra khi cùng vùng pixel bị xử lý/vẽ nhiều lần. Với transparent sprites, VFX, foliage hoặc UI xếp lớp, overdraw dễ cao vì blending/thứ tự vẽ và depth behavior. Không phải mọi fragment bị che đều phải chạy hết shader: **depth testing, early-Z, tile rendering và tối ưu phần cứng** có thể loại bớt việc. Vì vậy công thức “số lớp × số pixel” là ước lượng thô, không phải counter GPU chính xác.

### 5.1. Ba tình huống khác nhau

| Scene | Draw/triangle có thể ít? | Chi phí nổi bật |
| --- | --- | --- |
| Một quad toàn màn hình với shader blur nhiều texture taps | Có | **Fragment shader** và đọc texture |
| Sáu lớp particle/khói trong suốt phủ 70% màn hình | Có | **Overdraw**, blending, fragment work và bandwidth |
| Rừng cây dùng cutout alpha với nhiều vùng lá | Có thể | Alpha discard, nhiều vùng che phủ, shadow passes; hiệu quả early-Z tùy shader/pipeline |

**Cách khảo sát:** xem Rendering/Frame Debugger, overlay visualization như Overdraw ở công cụ/phiên bản phù hợp, dùng GPU capture của nền tảng để quan sát pass, sau đó giảm **riêng** số lớp transparent, độ phân giải hoặc độ phức tạp shader. Khi GPU time giảm rõ mà CPU submission gần như không đổi, giả thuyết fragment/fill rate mạnh hơn.

### 5.2. Giảm fragment cost không chỉ là giảm shader instructions

- Thu nhỏ diện tích màn hình bị phủ bởi particle/sprite; giới hạn kích thước hiệu ứng khi nhìn rất gần camera.
- Hạn chế những tấm hình bán trong suốt khổng lồ có alpha bằng 0 ở phần lớn diện tích; dùng mesh ôm sát hình nếu phù hợp.
- Tránh nhiều full-screen post-effects có thể gộp hoặc bỏ bớt trên cấu hình thấp.
- Điều chỉnh shader, ánh sáng, texture sampling và độ phân giải có kiểm chứng; bật/tắt một hiệu ứng mỗi lần để đo.
- Cân nhắc quy tắc vẽ opaque front-to-back và depth prepass **khi pipeline/chi phí phù hợp**; thêm prepass không phải luôn tối ưu vì bản thân nó cũng tạo pass và bandwidth.
- Kiểm tra **alpha clipping**: nó có thể giảm blending nhưng không tự bảo đảm shader rẻ, nhất là với foliage và shadow passes.

**Đừng dùng việc giảm alpha/độ phân giải làm giải pháp mặc định.** UI và hiệu ứng có yêu cầu đọc rõ, silhouette và gameplay feedback; tối ưu phải kiểm tra hình ảnh ở kích thước thật.

## 6. Bandwidth: dữ liệu được đọc và ghi bao nhiêu?

**Memory bandwidth** liên quan lưu lượng giữa các bộ phận GPU và các mức bộ nhớ/cache khi đọc texture, vertex/index buffer, depth/stencil và render target. Đây là **một tài nguyên khác với dung lượng VRAM đang chiếm**: texture lớn có thể gây áp lực bộ nhớ, còn nhiều lần đọc/ghi cùng một render target có thể gây áp lực bandwidth.

Những nguồn dữ liệu thường đáng xem:

- Texture sampling với độ phân giải lớn, nhiều taps, texture format hoặc mipmap không phù hợp.
- Render targets trung gian của **bloom, blur, post-processing, HDR**.
- Nhiều lượt đọc/ghi color/depth/stencil, resolve MSAA hoặc copy full-screen.
- Transparency/blending và overdraw: có thể cần đọc màu đã có rồi ghi màu mới.
- Shadow maps, reflection cameras, nhiều camera stack hoặc hiệu ứng render-to-texture.

### 6.1. Tính thử một render target

Giả sử target **1920 × 1080**, mỗi pixel **RGBA8 = 4 byte**, chưa tính depth, metadata, padding, compression hay multisampling:

```text
Pixel count = 1920 × 1080 = 2.073.600 pixel
Một lần ghi/đọc toàn target:
2.073.600 × 4 = 8.294.400 byte
≈ 7,91 MiB
```

Một full-screen pass **giả định** đọc một target RGBA8 và ghi một target RGBA8 cùng kích thước có khối lượng dữ liệu logic:

```text
(1 read + 1 write) × 7,91 ≈ 15,82 MiB/frame
15,82 MiB/frame × 60 frame/s ≈ 949 MiB/s
```

Đây là **phép đếm byte lý thuyết của dữ liệu không nén** cho những thao tác đã giả định, **không phải bandwidth đo được trên bus RAM**. Cache, texture compression, tile-based GPU, framebuffer compression, load/store actions, shader samples, MSAA và tối ưu driver có thể làm lưu lượng vật lý rất khác; nhiều pass còn đọc texture hơn một lần.

Với target **1280 × 720**:

```text
1280 × 720 = 921.600 pixel
921.600 × 4 = 3.686.400 byte ≈ 3,52 MiB
Tỉ lệ số pixel: 2.073.600 / 921.600 = 2,25
```

Giảm từ 1920×1080 xuống 1280×720 làm số pixel giảm khoảng **55,6%**. Nếu công việc thuần fragment/pixel là giới hạn, GPU time có thể giảm đáng kể; **không được suy** frame time sẽ tự giảm đúng 2,25 lần, vì còn vertex, CPU, fixed render costs và cách GPU xử lý.

### 6.2. Những thay đổi có thể giúp bandwidth

| Biện pháp | Có thể giảm gì | Đổi lại / phải xác nhận |
| --- | --- | --- |
| Dùng texture compression và mipmaps phù hợp | Kích thước texture/áp lực đọc dữ liệu, cache behavior | Sai format có thể giảm chất lượng hoặc không được platform hỗ trợ |
| Giảm render scale / dynamic resolution | Diện tích target, số fragments và một số lượt đọc ghi | Chất lượng hình, UI readability, anti-aliasing |
| Rút gọn full-screen passes | Số render-target reads/writes | Có thể mất hiệu ứng cần thiết |
| Giảm kích thước/format render texture | Byte mỗi pixel và footprint | HDR/precision, banding, alpha hoặc depth precision |
| Tối ưu transparency/overdraw | Fragment blending và khả năng read/write lặp | Hình ảnh và sorting |
| Điều chỉnh MSAA và depth/resolve | Sample storage/resolve cost tùy pipeline | Răng cưa và chất lượng cạnh |
| Giới hạn camera/reflection/shadow updates | Pass và dữ liệu phải tạo nhiều lần | Độ chính xác phản chiếu/ánh sáng |

Trên nhiều **tile-based mobile GPUs**, cách giữ dữ liệu trong on-chip tile và **load/store render target** ảnh hưởng bandwidth đáng kể. Tuy nhiên, không suy ra một mẹo giảm bandwidth có cùng hiệu quả trên tất cả Adreno/Mali/Apple GPU hoặc graphics API. Cần kiểm chứng bằng GPU profiler/counter nền tảng khi Unity Profiler chưa đủ.

## 7. Thí nghiệm Unity: tách vấn đề batch khỏi overdraw

Để học đúng, không nên đổi hàng loạt material, mesh, shader và camera cùng lúc. Hãy tạo các **scenario độc lập** trong một scene kiểm thử có camera cố định:

- **Scenario A – Shared materials:** 200 cube giống nhau, cùng mesh và material, vị trí ổn định.
- **Scenario B – Different materials:** 200 cube ở **cùng vị trí/hình học** như A nhưng cố tình dùng các material/variants khác để quan sát batches/SetPass và chi phí render submission.
- **Scenario C – Transparency:** một phép thử **riêng** với nhiều quad/sprite bán trong suốt phủ các vùng màn hình, dùng để nghiên cứu fragment/overdraw. So C với phiên bản C đã giảm số lớp; **không dùng A vs C để kết luận batching** vì geometry không tương đương.

Cho ba root `ScenarioShared`, `ScenarioDifferent`, `ScenarioTransparent` là ba GameObject scene, mỗi root chứa prefab test đã dựng sẵn. Script chuyển scenario ở **ngoài vùng đo ổn định**:

```csharp
using UnityEngine;

public sealed class GpuScenarioController : MonoBehaviour
{
    [SerializeField] private GameObject[] scenarioRoots;
    [SerializeField] private int startIndex;

    private int currentIndex = -1;

    private void Start()
    {
        ShowScenario(startIndex);
    }

    // Có thể gắn vào nút debug hoặc gọi từ test coordinator.
    public void ShowScenario(int index)
    {
        if (scenarioRoots == null || index < 0 ||
            index >= scenarioRoots.Length)
        {
            Debug.LogWarning("Scenario index không hợp lệ.", this);
            return;
        }

        if (currentIndex == index)
            return;

        for (int i = 0; i < scenarioRoots.Length; i++)
        {
            GameObject root = scenarioRoots[i];
            if (root != null)
                root.SetActive(i == index);
        }

        currentIndex = index;
    }
}
```

**Cách đọc kết quả:**

1. Gọi `ShowScenario(0)`, đợi animation/shader compilation/loading ổn định; ghi CPU/render thread, batches, SetPass và GPU time của A.
2. Gọi `ShowScenario(1)`, đợi ổn định như A; nếu SetPass/batches và CPU render submission tăng, đó là bằng chứng cho vấn đề material/render state. Đối chiếu Frame Debugger để xác định nguyên nhân thật.
3. Với C, giữ cấu hình shader/texture/camera và thay **riêng số lớp transparent** hoặc diện tích phủ; ghi GPU time. Nếu tăng theo diện tích/lớp, tập trung fragment/overdraw.
4. Lặp lại ở resolution khác. Nếu cùng scene mà giảm resolution làm GPU time giảm mạnh, tăng độ tin cậy của giả thuyết fragment/fill/bandwidth.
5. Chạy trên **Player build đích**, kiểm tra frame time p50/p95 và chất lượng hình ảnh. Không đo những frame ngay lúc gọi `SetActive`: chúng còn có chi phí enable/disable, culling state và khởi tạo.

**Giới hạn:** scenario controller chỉ điều phối test; nó **không tự bật instancing hoặc SRP Batcher**. Bạn cần cấu hình material/shader, render pipeline và đối tượng đúng cho từng phép thử; một test “cùng material” không bảo đảm Unity tạo ít draw calls trong mọi nền tảng.

## 8. Từ số liệu tới kết luận: ví dụ phân tích

Giả sử một game mobile dùng URP ở 1920×1080, mục tiêu 60 FPS. Cảnh có NPC, cây, particle, shadow và UI. Số liệu sau đây **được đặt ra để luyện phương pháp**, không phải benchmark của một thiết bị thực.

| Chỉ số | Baseline | A: gộp material hợp lệ | B: giảm lớp transparent | C: render ở 1280×720 |
| --- | ---: | ---: | ---: | ---: |
| Batches | 330 | 190 | 330 | 330 |
| SetPass Calls | 120 | 30 | 120 | 120 |
| CPU render work/frame đại diện | 4,0 ms | 2,3 ms | 4,0 ms | 4,0 ms |
| GPU time/frame đại diện | 18,0 ms | 17,5 ms | 13,5 ms | 11,8 ms |
| Frame time p95 | 30 ms | 29 ms | 23 ms | 20 ms |

**Các cột A, B, C đều là thí nghiệm riêng khởi đầu từ baseline**, không phải chuỗi nâng cấp cộng dồn. Dữ liệu GPU của frame đại diện và p95 của nhiều frame cũng không được cộng/trừ như một phép đo đơn nhất.

Diễn giải:

- **A:** batches giảm `(330 - 190)/330 ≈ 42,4%`; CPU render work giảm `(4,0 - 2,3)/4,0 = 42,5%`; GPU time chỉ giảm khoảng `2,8%`. Việc giảm draw/batch overhead có ích cho CPU nhưng chưa giải quyết nút thắt GPU chính.
- **B:** giảm số lớp transparent làm GPU time giảm `(18 - 13,5)/18 = 25%` trong mẫu giả định; đây là bằng chứng hướng tới fragment/overdraw, nhưng vẫn cần tách tác động shader và blending.
- **C:** giảm số pixel khoảng 55,6% làm GPU time từ 18 xuống 11,8 ms, giảm khoảng 34,4%; điều này hỗ trợ giả thuyết pixel-related bottleneck, **chưa đủ kết luận chỉ có bandwidth** thay vì shader/fill rate.
- **Tất cả:** p95 thấp nhất vẫn **20 ms > 16,67 ms**. Không được tuyên bố đạt 60 FPS ổn định theo p95 chỉ vì GPU time của frame đại diện dưới ngân sách.

Bước điều tra tiếp theo cho C: xem CPU/physics hoặc các spike scene/UI/GC trong 5% frame chậm; thử thay đổi pass cụ thể và dùng GPU profiler của nền tảng để tách fragment ALU, texture bandwidth hay render target traffic nếu công cụ hỗ trợ.

## 9. Những bẫy đo hiệu năng GPU

| Bẫy | Vì sao kết luận dễ sai | Cách tránh |
| --- | --- | --- |
| “Ít batches hơn nên GPU nhanh hơn” | Batching có thể chủ yếu giảm CPU submission, shader/pixel vẫn tốn | Đo cả CPU render work và GPU time |
| “SRP Batcher = gom draw calls” | SRP Batcher tối ưu cách chuẩn bị state cho renderer tương thích | Kiểm tra counters/Frame Debugger và cơ chế thực |
| “Triangle count thấp nên scene nhẹ” | Fullscreen shader/transparent layers có nhiều fragments | So overdraw, resolution và GPU passes |
| “GPU timer không có nghĩa GPU rảnh” | Nền tảng có thể không hỗ trợ counter hoặc capture | Ghi missing data; dùng công cụ GPU ngoài Unity khi cần |
| “SetPass thấp đồng nghĩa tối ưu hết” | Một shader pass duy nhất có thể cực đắt | Xem fragment, texture sampling, shadow/post |
| “Giảm resolution 2,25 lần là FPS tăng 2,25 lần” | Chỉ pixel-related work thay đổi mạnh; CPU/geometry có fixed costs | Đo frame time và chất lượng hình thật |
| “Static batching luôn miễn phí” | Có thể tăng bộ nhớ/culling granularity/loading cost | Kiểm tra Memory và CPU/GPU sau đổi |
| “GPU Instancing cho mọi object là tốt nhất” | Không phải mọi shader/mesh/renderer dùng được; pass/sorting vẫn tốn | Thử trên các nhóm giống nhau và đo |
| “VRAM còn nhiều thì bandwidth không thể nghẽn” | Dung lượng và tốc độ đọc/ghi là hai tài nguyên khác nhau | Quan sát resolution/passes/counters |
| “Editor tốt thì mobile tốt” | GPU architecture, tiled renderer, API, thermal/driver khác | Profile Player trên thiết bị thật |

## 10. Bài thực hành: xác định nút thắt GPU của scene 3D

### 10.1. Dữ kiện

Bạn phát triển game Unity 3D cho Android, dùng URP và target **60 FPS**. Scene `Harbor` có 80 NPC, 120 thùng gỗ, đèn, nước, particle khói và một HUD. Camera cố định tại điểm khảo sát, các đối tượng có trạng thái giống nhau sau warm-up.

Profiler trên Development Player ghi bộ số liệu **giả định**:

| Quan sát | Giá trị |
| --- | ---: |
| Frame time p50 | 22 ms |
| Frame time p95 | 31 ms |
| CPU render work/frame đại diện | 3,5 ms |
| GPU time/frame đại diện | 19 ms |
| Batches | 360 |
| SetPass Calls | 105 |
| Triangles ghi nhận trong frame | 1,2 triệu |
| Render resolution | 1920 × 1080 |
| Có nhiều lớp particle bán trong suốt phủ màn hình | Có |

Hai phép thử **độc lập với baseline**:

- **Phép thử A:** hợp nhất các material tương thích của thùng gỗ, giữ nguyên mesh/position/shadow; batches còn 210, SetPass còn 40, CPU render work còn 2,2 ms, GPU time còn 18,5 ms, p95 còn 30 ms.
- **Phép thử B:** giảm lớp particle khói từ sáu lớp xuống hai lớp, giữ nguyên resolution/mesh các object khác; GPU time còn 14 ms, p95 còn 23 ms.

Một bài tính **riêng** dùng target RGBA8 1920×1080 và 1280×720, mỗi pixel 4 byte, với phép giả định một pass đọc đúng một target và ghi một target cùng kích thước, bỏ qua cache/compression/metadata.

**Yêu cầu:**

1. Tính ngân sách frame cho 60 FPS. p50 và p95 của baseline có đáp ứng không?
2. Mở module/công cụ nào để xác định có nghẽn CPU render submission và có nghẽn GPU? Vì sao không thể dựa riêng vào 360 batches?
3. Phép thử A giảm batches và CPU render work bao nhiêu phần trăm? Tại sao GPU time chỉ thay đổi ít?
4. Phép thử B giảm GPU time bao nhiêu phần trăm? Điều đó gợi ý nhóm chi phí nào và chưa khẳng định được điều gì?
5. Tính số pixel và dung lượng RGBA8 (byte, MiB) cho hai resolution. Tính tỉ lệ số pixel; nêu vì sao không được dùng phép tính đó làm khẳng định về bandwidth thực đo.
6. Nêu khác biệt giữa **vertex cost**, **fragment/overdraw** và **bandwidth** nếu muốn tối ưu rừng cây hoặc cảnh có particle.
7. Đề xuất tối thiểu bốn phép thử trên Player build để xác minh tối ưu mà không phá hình ảnh hoặc gameplay.

### 10.2. Tự đối chiếu

**Câu 1.** `1000/60 ≈ 16,67 ms/frame`. p50 = 22 ms và p95 = 31 ms đều vượt ngân sách; baseline chưa đáp ứng mục tiêu.

**Câu 2.** Dùng **CPU Usage Timeline** để phân biệt render thread/main thread làm việc hay chờ; **Rendering và Frame Debugger** xem batches, SetPass, shader pass; **GPU Usage/GPU profiler nền tảng** để xác nhận GPU time và pass đắt. 360 batches không chỉ ra shader, fragment hoặc bandwidth đang làm GPU chậm.

**Câu 3.** Batches giảm `(360 - 210)/360 ≈ 41,7%`. CPU render work giảm `(3,5 - 2,2)/3,5 ≈ 37,1%`. GPU time chỉ từ 19 xuống 18,5 ms (khoảng **2,6%**), gợi ý vấn đề chính vẫn nằm ở GPU hoặc một phần pipeline khác không đổi khi gộp material.

**Câu 4.** GPU time giảm `(19 - 14)/19 ≈ 26,3%`. Kết quả ủng hộ giả thuyết **fragment/overdraw/blending** của particle là nguồn chi phí đáng kể, nhưng chưa tách chính xác fragment ALU với texture/bandwidth và chưa chứng minh mọi frame đều hết lag.

**Câu 5.** 1920×1080 có **2.073.600 pixel** và `2.073.600×4 = 8.294.400 byte ≈ 7,91 MiB`. 1280×720 có **921.600 pixel**, `3.686.400 byte ≈ 3,52 MiB`. Tỉ lệ số pixel là **2,25**, tương đương số pixel giảm **55,6%**. Một pass đọc+ghi target RGBA8 về mặt byte logic là khoảng **15,82 MiB/frame** ở 1080p, nhưng bus RAM thật còn cache, tiling, compression, sampling và chính sách load/store.

**Câu 6.** Vertex cost liên quan geometry, skinning, culling và các render pass; fragment/overdraw liên quan diện tích hiển thị, shader per-pixel và layers; bandwidth liên quan byte đọc/ghi texture, depth, render targets và resolve. Giảm triangles không tự giảm số lớp khói phủ pixel, còn giảm render scale không tự giảm số vertices.

**Câu 7.** Ví dụ: (a) Frame Debugger so material/pass của A; (b) GPU capture/phép thử resolution để kiểm tra shader/fill/bandwidth; (c) toggle particle với camera và scene cố định; (d) đo p50/p95, GPU time, CPU submission trên thiết bị thật; (e) kiểm tra shadow, alpha, màu, sự rõ ràng của HUD và phản hồi combat; (f) chạy lâu để kiểm tra thermal throttling và độ ổn định.

### 10.3. Tiêu chí hoàn thành

- Giải thích được **draw call, batch, SetPass, vertex, fragment/overdraw và memory bandwidth** cùng quan hệ của chúng với pipeline Unity.
- Dùng **Profiler + Frame Debugger**, khi cần bổ sung GPU profiler nền tảng để nhận diện nút thắt có bằng chứng.
- Phân biệt **SRP Batcher, GPU Instancing, static/dynamic batching và Sprite Atlas**, hiểu các đánh đổi.
- Biết tính chi phí pixel/render target **dưới giả định rõ** và không nhầm với bandwidth vật lý đo được.
- Thiết kế phép thử có một biến thay đổi, kiểm tra p50/p95 và chất lượng hình trên thiết bị đích.
- Tránh kết luận tối ưu từ một con số batches hoặc triangles mà chưa xác định CPU/GPU/fragment/bandwidth.

**Kết quả cần đạt:** người học phân tích được draw call, batch, vertex, fragment và bandwidth của game Unity trên từng nền tảng, biết chọn công cụ và counter phù hợp, xác định nguyên nhân làm chậm GPU hoặc render submission, thực hiện tối ưu có kiểm soát và xác minh kết quả bằng frame time cùng chất lượng hình ảnh thực tế của Player build.
