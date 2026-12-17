# Phân biệt nghẽn CPU, GPU, bộ nhớ, tải tài nguyên và I/O trong Unity

> **Chương:** Đo hiệu năng  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity bằng scene, GameObject và prefab, hành vi C#/`MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **CPU-bound, GPU-bound, áp lực bộ nhớ/GC, tải tài nguyên và I/O** thay vì gọi tất cả hiện tượng giảm FPS là “máy yếu”.
2. Đọc **frame time theo mili giây (ms)**, CPU Main/Render Thread, GPU time, p95/p99, các khoảng đợi và giới hạn VSync/targetFrameRate.
3. Chọn đúng **Unity Profiler, Timeline, GPU Profiler, Frame Debugger, Memory Profiler** và công cụ đo thiết bị để khoanh vùng nút thắt.
4. Nhận biết **memory footprint**, cấp phát liên tục (allocation churn), garbage collection, thiếu bộ nhớ và giữ tham chiếu ngoài ý muốn.
5. Tách độ trễ **đọc file/tải mạng**, giải nén/giải mã, tạo GameObject, upload GPU và kích hoạt scene.
6. Sử dụng `ProfilerMarker` và phép đo wall-clock trong C# để bổ sung dấu mốc chẩn đoán mà không nhầm với thời gian I/O chạy nền.
7. Lập thí nghiệm A/B có kiểm soát, nêu chẩn đoán dựa trên bằng chứng và xác minh thay đổi trên PC/Android.

## 1. Bản đồ các loại nghẽn: triệu chứng giống nhau, nguyên nhân khác nhau

Một cảnh Unity có 120 enemy, bóng đổ realtime, khói particle và vật phẩm được nạp khi người chơi tới gần. Màn hình có thể khựng khi **AI trên CPU** bận tính đường, khi **GPU** phải vẽ quá nhiều pixel trong suốt, khi **GC** thu gom các object C# tạm thời, hoặc khi **storage** đọc asset chậm. Chúng có thể xảy ra **cùng một frame**, nhưng cách sửa không giống nhau.

| Nhóm vấn đề | Tài nguyên/khâu bị giới hạn | Dấu hiệu gợi ý, chưa phải kết luận | Cách kiểm chứng ưu tiên |
| --- | --- | --- | --- |
| **CPU-bound** | Main Thread, Render Thread, Job Workers, native engine work. | `Update`, physics, animation, AI hay render submission chiếm nhiều ms. | CPU Profiler **Timeline/Hierarchy**, marker, platform CPU profiler. |
| **GPU-bound** | Shader, pixel fill-rate, geometry, memory bandwidth, shadows, compute. | GPU frame time dài; giảm resolution hoặc bớt overdraw cải thiện đáng kể. | GPU Profiler/timestamp hỗ trợ, Frame Debugger + GPU tools của platform. |
| **Bộ nhớ/GC** | Managed heap, native allocations, textures/meshes/audio, GPU memory. | Bộ nhớ tiến gần ngưỡng; GC spike; crash/OS kill khi nạp scene. | Memory Profiler snapshots, GC.Alloc/GC collections, OS memory metrics. |
| **Tải tài nguyên (loading)** | Đọc + giải nén/giải mã + tạo object + upload + activation. | Khựng khi tới vùng mới, mở menu lần đầu hoặc chuyển scene. | Timeline CPU, Loading/Asset markers, Memory, loading trace; đo từng pha. |
| **I/O** | Đĩa, flash, file system, mạng/streaming. | Đợi đọc file, tải asset hoặc save; cold-load chậm hơn warm-load. | Công cụ I/O hệ điều hành, timings, queue/throughput, network trace nếu liên quan. |

**Hai khái niệm thường bị trộn:**

- **Bộ nhớ** là dung lượng dữ liệu đang được giữ. **I/O** là việc chuyển dữ liệu từ storage/network sang memory (hoặc ghi ngược lại). Bộ nhớ sử dụng cao không tự chứng minh storage chậm.
- **Tải tài nguyên** là một **pipeline nhiều pha**, trong đó I/O chỉ là một phần. I/O xong vẫn có thể tắc CPU vì giải nén hoặc GPU vì upload texture.

```text
              GAME FRAME / SCENE TRANSITION
                           |
        +------------------+-------------------+
        |                  |                   |
      CPU work           GPU work          Loading pipeline
  gameplay/physics     draw/compute        read/decode/instantiate/upload
        |                  |                   |
        +-------------- synchronization --------+
                           |
                 Frame pacing / Present
                           |
               Screen: FPS, stutter, freeze

               MEMORY FOOTPRINT xuyên suốt:
      managed heap + native + graphics + audio + cache
```

**Quy tắc:** đừng nhìn FPS thấp rồi lập tức giảm polygon, tắt bóng hay tối ưu C#. Bắt đầu bằng **khung hình thực sự tiêu thời gian ở đâu**, sau đó kiểm tra nguyên nhân sâu hơn.

## 2. Frame time là đơn vị quyết định, không phải FPS trung bình

Một giây có 1.000 ms. Với FPS trung bình lý tưởng `f`:

\[
t_{\text{frame}} \approx \frac{1000}{f}\;\text{ms}.
\]

| Mục tiêu | Ngân sách thời gian cho **toàn frame** |
| --- | ---: |
| **30 FPS** | 33,33 ms |
| **60 FPS** | 16,67 ms |
| **90 FPS** | 11,11 ms |
| **120 FPS** | 8,33 ms |

Ví dụ một frame mất **25 ms** thì tốc độ tức thời tương ứng khoảng **40 FPS**; không phải “chậm 25% so với 60 FPS” theo cách tính thời gian, vì budget 60 FPS là 16,67 ms và frame đó vượt ngân sách khoảng **8,33 ms**, tức thời gian tăng ~50%.

### 2.1. Vì sao p95/p99 hữu ích?

Một bản build có **FPS trung bình 60** nhưng cứ mỗi 10 giây xuất hiện một frame **120 ms** sẽ gây cảm giác khựng rõ rệt. FPS trung bình làm mờ những frame hiếm. Hãy thống kê **median/p50, p95, p99 và worst frame time** trên cửa sổ đo được xác định.

| Thống kê | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| Median (p50) | 50% frame có thời gian **không vượt** giá trị này. | Hiệu năng điển hình. |
| p95 | Khoảng 95% frame không vượt giá trị. | Độ ổn định trong tải thường gặp. |
| p99 | Khoảng 99% frame không vượt giá trị. | Giật ngắn, các frame xấu. |
| Max / spike count | Frame xấu nhất/số frame vượt ngưỡng. | Loading, GC, shader compilation, save spikes. |

Ví dụ `p50=14 ms`, `p95=22 ms`, `p99=39 ms` cho thấy cảnh chạy nhanh phần lớn thời gian nhưng **chưa giữ 60 FPS ổn định**. Không lấy `1000/p95` để thay cho cách diễn đạt phân vị frame time: nên công bố **ms** và tỷ lệ frame vượt **16,67 ms**, tránh đảo phân vị gây nhầm.

### 2.2. CPU và GPU có thể chạy chồng lên nhau

Trong nhiều pipeline render, CPU chuẩn bị frame, GPU thực thi lệnh và có **nhiều frame in flight**. Vì vậy không cộng máy móc:

\[
t_{\text{frame}}\ \ne\ t_{\text{CPU Main}} + t_{\text{GPU}}.
\]

Trực giác gần đúng khi đã loại thời gian đợi và pipeline ổn định là **khâu critical path chậm hơn sẽ giới hạn throughput**, nhưng CPU/GPU synchronization, Render Thread, VSync, swap chain và queue depth có thể thay đổi quan hệ này.

Ví dụ CPU critical work **10 ms**, GPU **24 ms**: frame throughput có thể bị GPU giới hạn, chứ không phải **10+24=34 ms**. Ngược lại, Main Thread **27 ms**, GPU **11 ms**: ưu tiên điều tra CPU. Những con số chỉ có giá trị khi **đúng frame/range, timestamp đã ổn định và nguồn đo đáng tin**.

### 2.3. VSync và FPS cap tạo ra thời gian đợi không phải lỗi

Khi `QualitySettings.vSyncCount` hoặc `Application.targetFrameRate` đặt giới hạn, profiler có thể xuất hiện `WaitForTargetFPS`, `Gfx.WaitForPresentOnGfxThread`, `Present` hoặc marker chờ khác tùy Unity/render API.

**Không diễn giải tên marker một cách máy móc**: một marker chờ Present có thể do GPU chưa xong, do VSync/frame pacing, do render-thread coordination, hoặc do platform. Cần đối chiếu GPU time, main/render threads, frame pacing và thử điều kiện giới hạn thích hợp.

Nếu CPU làm 7 ms, GPU làm 8 ms mà game đang **cố ý cap 60 FPS**, khoảng thời gian đợi để trình bày frame đúng nhịp không phải bằng chứng cần tối ưu script. Không tắt VSync trên sản phẩm chỉ để thấy số FPS cao trong Editor; việc đổi cap nên là một **thí nghiệm đo được kiểm soát**.

## 3. Quy trình đo chuẩn trước khi phán đoán

### 3.1. Đặt câu hỏi đo được

Ví dụ **“Ở màn chiến đấu có 80 NPC trên Android cấu hình thấp, p95 frame time lớn hơn 33,33 ms và tăng khi mở 20 hiệu ứng khói”**, thay vì “game hơi giật”. Câu hỏi cần **scenario**, **nền tảng**, **ngưỡng**, **cách tái hiện**.

Trước một đợt profile, ghi:

- Unity **Editor version**, render pipeline và package version phù hợp.
- Thiết bị/OS/GPU/CPU, refresh rate, resolution, quality level, graphics API.
- Build configuration: **Development Build**, **Autoconnect Profiler**, script debugging, deep profiling, graphics jobs/burst/jobs theo dự án.
- Frame cap/VSync/dynamic resolution và trạng thái pin/nhiệt.
- Scene, vị trí camera, số enemy, số particle, loại asset đang tải.
- Trạng thái **cold start** (cache trống/lần đầu) hoặc **warm run** (đã nạp/cache), có mạng hay offline.

**Cẩn thận khi so build:** Development Build và Profiler instrumentation có overhead; thường rất hữu ích để xác định nguyên nhân, nhưng đo quyết định release còn cần so với **player build gần cấu hình phát hành**. Deep Profile dễ tăng chi phí/GC, chỉ bật để điều tra sâu với phạm vi hẹp.

### 3.2. Một lượt đo có thể tái hiện

1. Chọn đúng device và chạy **player build**; Editor Play Mode chỉ là bước tìm sơ bộ.
2. Warm-up shader/asset nếu muốn đo **steady state**; giữ một phép đo **cold load** riêng để chẩn đoán tải lần đầu.
3. Lặp lại một tuyến gameplay/camera cố định, ví dụ đi qua bãi chiến đấu 45 giây, cùng số NPC/hiệu ứng.
4. Ghi ít nhất CPU Main/Render Thread, GPU khi hỗ trợ, frame time distribution, GC.Alloc/collections và memory footprint.
5. Đánh dấu sự kiện nặng (spawn boss, load prefab, save checkpoint) trên Timeline.
6. Lấy **nhiều lượt đo**, phân biệt nhiệt độ và throttling trên mobile; không so lượt đầu máy nguội với lượt sau máy quá nóng rồi cho rằng code xấu đi.
7. Thay **một yếu tố trong thí nghiệm A/B**, ghi lại số liệu và ảnh/trace, sau đó xác minh ở cùng cấu hình.

**Không gộp số đo PC và Android vào một bảng kết luận CPU/GPU chung** nếu hardware, resolution, quality và mục tiêu FPS khác nhau. Có thể so tỷ lệ tương đối trong cùng platform, nhưng kết luận tối ưu phải dựa trên thiết bị đích.

### 3.3. Công cụ nào trả lời câu hỏi nào?

| Công cụ | Chỉ số/câu hỏi chính | Không đủ để kết luận |
| --- | --- | --- |
| **Unity Profiler > CPU Usage (Timeline)** | Main/Render/Worker threads, các samples theo thời gian, công việc vs chờ. | Không thay toàn bộ OS CPU sampling hoặc GPU timing. |
| **CPU Usage (Hierarchy)** | Những samples tốn CPU nhiều; Total/Self time và call count. | Aggregate dễ giấu những spike xuất hiện theo thứ tự cụ thể. |
| **GPU Usage / platform GPU profiler** | Thời gian các pass GPU, khi platform hỗ trợ và trace tin cậy. | Không phải mọi device/render API có timing chính xác. |
| **Frame Debugger** | Thứ tự draw calls, pass, material, renderer và state. | Không trực tiếp đo GPU ms chính xác chỉ vì số draw lớn. |
| **Rendering stats / SRP tooling** | Draw calls, SetPass, batches, triangles/vertices theo khả năng phiên bản. | Draw calls thấp không bảo đảm fill-rate hoặc shader rẻ. |
| **Memory Profiler** | Snapshots, managed/native allocations, textures, meshes, references. | Snapshot không tự chứng minh thời điểm gây frame spike. |
| **GC.Alloc / GC markers** | Dấu cấp phát managed và collection ảnh hưởng main thread. | Không phản ánh mọi native/GPU allocation hoặc peak RSS. |
| **OS/platform I/O profiler** | Storage/network read, queue/wait/throughput và tải tài nguyên. | Số byte đọc không giải thích toàn bộ thời gian decode/instantiate/upload. |
| **Profile Analyzer** (nếu có) | So nhiều frame/captures và phân phối samples. | Không thay quy trình tái hiện hay xác minh trên device. |

**Quan sát và suy luận tách biệt:** Frame Debugger thấy 200 draw calls là **quan sát**; kết luận “GPU nghẽn vì draw calls” còn cần đo GPU hoặc thí nghiệm giảm draw calls và thấy frame time cải thiện.

## 4. Nhận diện CPU-bound

### 4.1. CPU làm gì trong một frame Unity?

- **C# scripts:** `MonoBehaviour.Update/FixedUpdate/LateUpdate`, AI decision, inventory, UI logic.
- **Physics:** 2D/3D simulation, contacts, queries và sync theo thiết lập.
- **Animation:** Animator evaluation, rigging và xử lý blend/motion.
- **Rendering submission:** culling, render pipeline, tạo và gửi draw commands trên CPU/Render Thread.
- **Engine/Jobs/Workers:** xử lý song song hoặc hoàn thành jobs mà Main Thread phải đợi.
- **GC:** thu gom managed allocations, gây pause/spike khi cần.

Vào **Profiler > CPU Usage**, chọn một frame xấu rồi mở **Timeline** để nhìn các thread cùng lúc. Tiếp theo chuyển **Hierarchy** để tìm những sample thực sự chiếm CPU trong nhánh tương ứng.

| Dấu hiệu | Hướng điều tra tiếp |
| --- | --- |
| Main Thread nhiều thời gian trong `ScriptRunBehaviourUpdate` | Xem C# markers, gọi lặp, thuật toán, số enemy, LINQ/alloc. |
| `Physics.Simulate` hoặc FixedUpdate cao | Kiểm tra số collider/rigidbody, fixed timestep, broadphase, queries, backlog. |
| `GC.Collect` tăng theo định kỳ | Kiểm GC.Alloc giữa các frame, string/UI/temp arrays, điều kiện collection. |
| Render Thread có nhiều thời gian xử lý lệnh | Culling/render submission, batches, pipeline settings; đối chiếu GPU. |
| Main Thread đợi worker/job | Xem job thực tế, dependency/synchronization; không quy lỗi chỉ cho dòng Wait. |
| WaitForPresent cao | Có thể GPU/present/VSync; cần GPU timings và thí nghiệm cap. |

**Self Time khác Total Time:** một sample gọi hàm con nặng có **Total Time lớn** dù Self Time nhỏ. Tối ưu chỉ phần self có thể không đủ; cần nhìn call tree/hot path. Với profiler bị ảnh hưởng bởi Deep Profile, đo lại sau khi tắt để chắc thay đổi còn có lợi.

### 4.2. C# mẫu: thêm marker cho đoạn công việc thật

Tạo file **`EnemyDecisionProfile.cs`** trong dự án học tập và gắn vào prefab enemy. Mã minh họa chia marker cho **đưa ra quyết định** và **áp kết quả**, không giả lập một thuật toán AI phức tạp:

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class EnemyDecisionProfile : MonoBehaviour
{
    private static readonly ProfilerMarker DecisionMarker =
        new ProfilerMarker("Gameplay.EnemyDecision");
    private static readonly ProfilerMarker VisualMarker =
        new ProfilerMarker("Gameplay.EnemyVisualUpdate");

    [SerializeField] private Transform target;
    [SerializeField, Min(0.02f)]
    private float decisionInterval = 0.2f;
    [SerializeField, Min(0f)]
    private float detectionRadius = 12f;
    [SerializeField] private Animator animator;

    private float nextDecisionTime;
    private bool detected;

    private void Update()
    {
        // Bước AI được giới hạn tần suất; không lấy Time
        // từ thread khác hoặc khẳng định mọi AI đều rẻ.
        if (Time.time >= nextDecisionTime)
        {
            nextDecisionTime =
                Time.time + decisionInterval;

            using (DecisionMarker.Auto())
            {
                if (target != null)
                {
                    Vector3 delta =
                        target.position - transform.position;
                    detected = delta.sqrMagnitude
                        <= detectionRadius * detectionRadius;
                }
                else
                {
                    detected = false;
                }
            }
        }

        using (VisualMarker.Auto())
        {
            if (animator != null)
                animator.SetBool("TargetDetected", detected);
        }
    }
}
```

**Cách đọc:** trong Profiler CPU Timeline/Hierarchy, xem `Gameplay.EnemyDecision` và `Gameplay.EnemyVisualUpdate` cho 1, 20 và 100 enemy. Mã kiểm khoảng cách bình phương chỉ là cơ chế minh họa; nếu thật dùng navigation, perception hay behavior tree, đặt marker quanh **đoạn công việc thật** để biết nó tăng theo số actor thế nào.

**Không nhầm marker với cơ chế tối ưu:** `ProfilerMarker` giúp quan sát. Chạy `EvaluateDecision` mỗi 0,2 giây là thay đổi tần suất logic, có thể ảnh hưởng AI/gameplay; phải kiểm thử hành vi, không chỉ CPU. Nếu 100 enemy cùng cập nhật trên một frame, có thể cần phân kỳ cập nhật (stagger) để giảm spike.

### 4.3. Vì sao dùng markers thay vì chỉ `Debug.Log`?

Ghi log từng frame tạo string, định dạng, Console/IO overhead, có thể chính nó làm chậm frame hoặc tạo GC.Alloc. Marker nhẹ hơn, hiển thị vị trí/cấp bậc trong Profiler. Nhưng instrument quá nhiều đoạn cực nhỏ cũng làm tăng overhead; đặt marker ở **ranh giới hệ thống** và thu hẹp dần khi điều tra.

## 5. Nhận diện GPU-bound

GPU chịu trách nhiệm thực thi render/compute như vertex processing, rasterization, shader, texture sampling, blending, shadow maps, post-processing và nhiều thao tác memory bandwidth. GPU-bound thường lộ rõ khi số pixel phải xử lý, shader hoặc số pass tăng.

### 5.1. Dấu hiệu cần kết hợp

| Tín hiệu | Gợi ý | Phải loại trừ |
| --- | --- | --- |
| GPU frame time cao hơn budget | GPU có thể giới hạn frame throughput. | CPU/render thread queue, synchronization và độ tin cậy GPU timing. |
| Giảm resolution làm frame time tốt lên rõ | Khả năng có chi phí **pixel/fill-rate/bandwidth**. | Dynamic resolution chỉ áp một số pass; CPU work có thể vẫn như cũ. |
| Tắt một shadow pass làm GPU time giảm | Shadow maps/lighting có thể là nút thắt. | Thay đổi CPU culling/draw submission đi kèm. |
| Khói/particles trong suốt gần camera làm chậm | Transparent overdraw và blending. | Particle simulation trên CPU cũng có thể tăng. |
| Draw calls tăng và CPU Render Thread tăng | Submission overhead CPU có thể đáng kể. | Không kết luận GPU-bound chỉ vì draw calls nhiều. |

**Thí nghiệm độ phân giải:** `1920 × 1080` có **2.073.600 pixel**, còn `1280 × 720` có **921.600 pixel** — tương đương khoảng **2,25 lần** diện tích pixel. Nếu giảm kích thước mỗi chiều xuống `70%`, số pixel mục tiêu gần `0,7² = 49%`, nhưng không nhất thiết mọi buffer/pass và UI scale theo đúng tỷ lệ. Vì thế thay đổi GPU time là **bằng chứng thực nghiệm**, không phải dự đoán tuyệt đối.

### 5.2. Frame Debugger không phải đồng hồ đo GPU

Frame Debugger giúp nhìn **draw order, passes, material, texture bindings và đối tượng bị vẽ**, rất hữu ích để tìm 20 shadow casters hoặc một fullscreen effect chạy nhiều lần. Nhưng nó không đủ để kết luận “pass thứ 3 mất 6 ms” nếu không có GPU timing tương ứng.

Trên Android, dùng **công cụ GPU profiler của nhà sản xuất hoặc hệ đồ họa**, cùng GPU timings Unity khi hỗ trợ. Nếu GPU timing không có hoặc không đáng tin, ghi rõ **chưa xác nhận GPU-bound** và dùng thí nghiệm thay resolution/post-processing với controls giữ nguyên.

### 5.3. Các thay đổi GPU cần đo có mục tiêu

- Giảm **overdraw**, kích thước hạt khói và layer trong suốt khi màn hình bị phủ nhiều.
- Giảm số pass/độ phân giải **realtime shadow**, thử baked light với nội dung phù hợp.
- Đơn giản hóa fragment shader/material và sampling khi pixel shader nặng.
- Giảm texture bandwidth/format, không làm alpha/normal sai trên device.
- Kiểm tra post-processing full-screen, MSAA, HDR, render scale và dynamic resolution.
- Tăng batching/SRP Batcher/instancing **chỉ khi đúng nút thắt**, vì draw calls thường liên quan CPU submission hơn là số pixel.

**Một tối ưu GPU trên PC không mặc nhiên đúng trên Android.** Tile-based GPUs, memory bandwidth, compute support, thermal limits và texture formats có thể tạo nút thắt khác nhau. Phải đo trên target device.

## 6. Nhận diện vấn đề bộ nhớ và GC

**Bộ nhớ đang giữ (footprint)** và **bộ nhớ liên tục được cấp phát rồi giải phóng (churn)** là hai vấn đề khác nhau. Cả hai có thể gây chậm/giật, nhưng **không phải mỗi lần RAM tăng là rò rỉ**.

| Nhóm | Nội dung | Công cụ chẩn đoán |
| --- | --- | --- |
| **Managed heap** | Object C#, arrays, strings, collections. | CPU GC.Alloc, Memory Profiler/managed references. |
| **Native memory** | Native engine allocations, animation/physics/internal subsystems. | Memory Profiler, native categories/platform memory. |
| **Graphics memory** | Textures, render targets, buffers, meshes, driver/GPU. | Memory Profiler và platform GPU memory metrics khi hỗ trợ. |
| **Audio resources** | Decoded/streamed audio clip buffers, native audio. | Memory/Audio Profiler. |
| **Retained assets** | Asset còn được reference bởi scene, singleton, cache hoặc Addressables handles. | Snapshot diff và reference chain. |
| **GC allocation churn** | String formatting, LINQ/to-array, boxing, UI rebuilding tạm thời. | GC.Alloc per frame, collections và timeline spikes. |

### 6.1. Memory leak, retention và peak memory

Giả sử ở `Menu` dùng **600 MB**, vào `Level01` dùng **880 MB**, về `Menu` còn **760 MB**. Tăng 160 MB **chưa đủ chứng minh leak**: Unity có thể giữ cache, memory pool, heap đã mở rộng hoặc asset còn được tham chiếu. Hãy:

1. Chụp snapshot **A** tại Menu ổn định.
2. Vào/ra level cùng một cách, chờ quá trình unload/GC theo quy trình test; chụp **B**.
3. Lặp 3–5 lượt, chụp **C**, so **loại object tăng, references và native/managed ownership**.
4. Xác định tài nguyên nào đáng lẽ được giải phóng nhưng vẫn giữ bởi singleton, static event, pool, scene object hoặc handle.
5. Kiểm tra **peak memory khi chuyển scene**, không chỉ memory sau khi load xong; cùng lúc giữ scene cũ và mới có thể tạo đỉnh vượt ngân sách.

**Không gọi `Resources.UnloadUnusedAssets`/`GC.Collect` mỗi frame** để giảm số trên profiler. Đây là thao tác có thể gây spike; chỉ áp ở pha tải/transition được thiết kế và đo hiệu quả rõ. Một heap reserved không giảm ngay sau GC cũng không tự chứng minh object vẫn còn sống.

### 6.2. Dấu hiệu GC spike

Ví dụ gameplay alloc **120 KB/frame** ở 60 FPS. Trong 10 giây, tổng lượng cấp phát là:

\[
120\ \text{KB/frame}\times60\ \text{frame/s}\times10\ \text{s}
=72.000\ \text{KB}\approx70{,}3\ \text{MiB}.
\]

Đây là **tổng allocation traffic**, không nhất thiết là **tăng footprint 70,3 MiB**; GC có thể thu gom object tạm. Nếu thấy GC markers trùng các frame p99 cao, hãy truy GC.Alloc từ scripts, UI, serialization hoặc third-party code, rồi giảm allocations bằng cache, reuse buffers hoặc thiết kế event-driven khi phù hợp.

**Cảnh báo đơn vị:** `KB` dùng ở phép tính ví dụ như `1 KB=1024 bytes` để ra ~70,3 MiB; thống kê từ tool có thể hiển thị KB (1000) hoặc KiB (1024) tùy nguồn. Khi làm báo cáo thật cần ghi đơn vị đo.

### 6.3. Memory pressure có thể gây I/O gián tiếp

Khi hệ điều hành thiếu RAM, ứng dụng có thể bị kill, bị nén/đẩy trang ra storage hoặc phải unload/reload assets tùy platform. Khi đó thấy I/O tăng **không có nghĩa root cause là file system chậm**: giảm footprint, peak load và số asset đồng thời có thể quan trọng hơn tăng tốc đọc file.

Trên mobile, theo dõi **OS memory pressure, app termination và thiết bị thấp nhất phải hỗ trợ**. Không áp một ngưỡng RAM cố định từ PC vào Android mà không đo nền tảng thật.

## 7. Tải tài nguyên (asset loading) là pipeline nhiều pha

Một prefab boss có mesh, animation, texture, material, âm thanh và script. Khi gọi API tải, game không đơn giản chỉ “đọc file xong là dùng được”. Tùy asset, import/build layout, platform và cách tải, chuỗi công việc có thể gồm:

```text
Yêu cầu Load
    |
    +--> Resolve dependency/asset location
    |        |
    |        v
    |    Storage / network I/O
    |        |
    |        v
    |    Decompress / decode trên CPU
    |        |
    |        v
    |    Dữ liệu asset ở native/managed memory
    |        |
    +--> Texture/mesh buffer upload --> GPU memory
    |                                  |
    +--> Instantiate + Awake/OnEnable |
    |                                  |
    +--> Scene activation / warm-up ---+
    |
    v
Asset thực sự sẵn sàng để gameplay/render
```

**Không phải pipeline luôn chạy tuần tự**: đọc, giải mã và upload có thể được xử lý **song song hoặc pipeline** trong một số cấu hình. Thời gian tổng không được cộng các pha nếu chúng **chồng lấn**. Ngoài ra, callback `Awake`/`OnEnable` của hàng trăm prefab là công việc CPU khác với tốc độ đọc đĩa.

### 7.1. Phân biệt ba mốc quan sát

| Mốc | Ví dụ | Có thể đã hoàn tất? |
| --- | --- | --- |
| **Yêu cầu bắt đầu** | `Resources.LoadAsync`/Addressables load/scene load được gọi. | Chưa chắc đọc hoặc giải mã xong. |
| **Asset load callback hoàn tất** | Async request đánh dấu done; có object/asset handle. | Chưa chắc prefab đã `Instantiate`, scene activated hoặc GPU đã hoàn tất mọi upload. |
| **Đối tượng nhìn thấy và tương tác được** | Prefab đã spawn, dependencies đầy đủ, gameplay ready. | Mới đáp ứng điều kiện game cần; có thể vẫn phát sinh shader/texture streaming ở frame sau. |

Với scene load, một số API cho phép **tách nạp trước khỏi scene activation**. `AsyncOperation.allowSceneActivation=false` có thể giữ quá trình ở ngưỡng gần hoàn thành cho tới khi được kích hoạt; không nên hiểu thanh tiến trình dừng ở 90% là “disk đang chậm 10% cuối”. Khi activation, `Awake/OnEnable/Start` và dựng cảnh có thể tạo CPU spikes dù I/O đã xong.

### 7.2. Phân tích tải theo pha

| Pha | Tín hiệu nổi bật | Hướng xử lý |
| --- | --- | --- |
| **Đọc file/asset bundle** | Thời gian đọc/IO wait cao; cold load chậm hơn warm load. | Tối ưu layout bundle, số lần truy cập, kích thước tải, preload. |
| **Tải qua mạng** | Latency/bandwidth/error/retry cao; offline thất bại. | Cache, batching request, CDN, tải theo vùng, retry/backoff hợp lý. |
| **Giải nén/giải mã** | CPU bận native decode/decompression sau khi byte đã tới. | Chọn compression/load type phù hợp, giảm data, chuyển thời điểm decode. |
| **Instantiate/activation** | Main Thread spike ở clone/Awake/OnEnable/scene activation. | Pooling, spawn phân kỳ, tối giản khởi tạo, chia prefab. |
| **GPU upload/shader warm-up** | Render/GPU spikes, frame đầu thấy hitch hoặc texture đến muộn. | Streaming budget, giảm kích thước texture, warm-up có kiểm chứng. |
| **Unloading** | Hủy nhiều object, unload asset, GC/native release tạo spike. | Đưa vào màn loading/điểm chuyển cảnh thích hợp và đo. |

**Ví dụ:** một màn chuyển cảnh mất **1,2 giây** không chứng minh ổ đĩa đọc 1,2 giây. Nếu trace cho thấy đọc file 0,4 s, giải nén CPU 0,25 s, instantiate/activation 0,5 s, các pha còn lại chồng lên nhau, phải tối ưu theo **critical path** thay vì tăng tốc I/O trên một bước vốn chưa chiếm đa số thời gian.

### 7.3. Asset được tải chưa chắc đã được giải phóng

`Resources`, `AssetBundle`, **Addressables** hoặc scene loading có **vòng đời/ownership khác nhau**. Một prefab bị `Destroy` không tự đảm bảo mọi texture/material dependency được giải phóng ngay. Đặc biệt với Addressables, quản lý **handles/release** theo API và ownership đúng; chỉ load liên tục không release có thể làm footprint tăng từng level.

Khi đánh giá memory sau scene unload, so reference chain/handles với expected lifecycle. Việc gọi `Resources.UnloadUnusedAssets` hay `GC.Collect` chỉ là bước test được kiểm soát, không thay cho một kiến trúc quản lý asset đúng.

## 8. I/O: khi nào thật sự nghẽn storage hoặc network?

I/O có thể là **đọc**, **ghi**, hoặc streaming. Trong Unity game, những nguồn I/O thường gặp:

- Đọc AssetBundles, scene, textures, audio stream.
- Ghi save JSON/checkpoint, logs, screenshots hoặc telemetry buffer.
- Tải asset qua mạng, bản cập nhật nội dung và remote Addressables catalogs.
- Đọc nhiều file nhỏ hoặc truy cập random làm tăng seek/metadata overhead.

### 8.1. Đo latency khác throughput

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Latency** | Thời gian một yêu cầu phải đợi trước khi có kết quả. | Một request nhỏ mất 45 ms vì nhiều bước mở/đọc. |
| **Throughput** | Số byte truyền/đọc mỗi giây. | Một bundle 100 MB đọc được trong 0,5 s ⇒ ~200 MB/s nếu chỉ đo pha đọc. |
| **Queue depth/concurrency** | Bao nhiêu yêu cầu đang xếp hàng/đang chạy. | 50 file nhỏ cùng được yêu cầu gây đợi/hàng đợi dài. |
| **Cold vs warm cache** | Dữ liệu phải lấy từ storage thật hay có sẵn trong bộ nhớ cache. | Lần đầu load 800 ms, lần hai 100 ms. |
| **Synchronous vs asynchronous API** | Có khóa thread gọi trong lúc đợi hay tách yêu cầu ra? | `File.ReadAllBytes` trên main thread có thể gây freeze. |

**Thí nghiệm cold/warm chưa đủ để kết luận I/O:** warm load nhanh hơn cũng có thể do **asset đã giải mã, shader đã warm-up và dependencies đã ở memory**, không chỉ OS disk cache. Dùng profiler/time markers để tách các bước.

### 8.2. Một lời gọi async không có nghĩa mọi bước đều không giật

`Resources.LoadAsync`, Addressables và scene async API giúp tách một số công việc tải khỏi luồng gọi, nhưng **không bảo đảm**:

- Không còn CPU decode hoặc object activation trên Main Thread.
- Không có spike khi texture upload/shader compilation.
- Không có peak memory khi giữ cả scene cũ và scene mới.
- Không có blocking nếu game gọi `WaitForCompletion` hoặc đồng bộ hóa nhầm.

**Hướng chẩn đoán:** đo **wall-clock thời gian request** từ lúc bắt đầu tới hoàn tất; đồng thời dùng Timeline để tìm **frame cụ thể có spike**. Nếu request chờ 1 giây nhưng các frame giữ 16 ms, người chơi có thể chỉ nhìn màn loading; nếu request xong trong 200 ms mà một frame bị block 150 ms lúc instantiate, game vẫn thấy giật mạnh.

### 8.3. Ghi save: I/O hay serialization CPU?

Giả sử checkpoint làm khựng 80 ms. Một lần profile có thể cho thấy:

| Pha | Thời gian ví dụ |
| --- | ---: |
| Chụp state + `JsonUtility.ToJson` | 48 ms CPU |
| Hash/đóng gói | 12 ms CPU |
| Ghi/flush file | 16 ms I/O/wait |
| Đổi tên/commit | 4 ms |
| **Tổng** (giả sử tuần tự) | **80 ms** |

Nếu **60/80 ms** nằm ở snapshot + serialization/hash trên main thread thì đổi SSD có thể cải thiện rất ít. Tối ưu đúng hơn là **giảm lượng dữ liệu, chia thời điểm, chụp state nhanh trên main thread và chuyển serialization/I/O của DTO thuần sang một worker có queue** khi phù hợp; vẫn phải bảo đảm save atomic/recovery theo thiết kế.

Không đưa `Transform` hoặc `GameObject` vào worker thread và gọi Unity API tùy ý. Phải tách dữ liệu thuần trước. Không báo “đã lưu” khi mới đưa request vào hàng đợi; chỉ báo sau khi commit thành công.

## 9. C# mẫu: đo wall-clock của load và marker riêng cho Instantiate

Đoạn này dùng `Resources.LoadAsync` **chỉ để minh họa nguyên tắc đo**. Với dự án lớn có Addressables/AssetBundles, hãy đo tương tự theo request/handle thật của dự án; không chuyển toàn bộ kiến trúc tài nguyên sang `Resources` chỉ vì ví dụ.

Tạo file **`AsyncPrefabLoadProbe.cs`**:

```csharp
using System.Collections;
using Unity.Profiling;
using UnityEngine;

public sealed class AsyncPrefabLoadProbe : MonoBehaviour
{
    private static readonly ProfilerMarker SpawnMarker =
        new ProfilerMarker("Loading.InstantiatePrefab");

    [Header("Relative to a Resources folder")]
    [SerializeField] private string resourcesPath = "Props/Crate";
    [SerializeField] private Transform spawnPoint;

    private bool running;

    [ContextMenu("Probe Async Prefab Load")]
    public void StartProbe()
    {
        if (!isActiveAndEnabled || running)
            return;

        StartCoroutine(LoadAndSpawn());
    }

    private IEnumerator LoadAndSpawn()
    {
        running = true;
        float startTime = Time.realtimeSinceStartup;

        // Giả định có Assets/.../Resources/Props/Crate.prefab.
        ResourceRequest request =
            Resources.LoadAsync<GameObject>(resourcesPath);

        // Chờ nhiều frame; không mở ProfilerMarker xuyên
        // qua yield như thể đây là CPU time của một frame.
        yield return request;

        float requestMs =
            (Time.realtimeSinceStartup - startTime) * 1000f;

        GameObject prefab = request.asset as GameObject;
        if (prefab == null)
        {
            Debug.LogError(
                "Không tìm thấy prefab tại Resources/" +
                resourcesPath, this);
            running = false;
            yield break;
        }

        Vector3 position = spawnPoint != null
            ? spawnPoint.position : transform.position;

        GameObject instance;
        using (SpawnMarker.Auto())
        {
            // Instantiate thực hiện trong Main Thread và
            // có thể gọi Awake/OnEnable của prefab.
            instance = Instantiate(
                prefab, position, Quaternion.identity);
        }

        // Chỉ log một lần, tránh Console spam khi profile.
        Debug.Log(
            "Async request elapsed=" +
            requestMs.ToString("F1") +
            " ms; instantiated=" + instance.name,
            this);

        running = false;
    }
}
```

### 9.1. Cách diễn giải đúng

1. Thêm một prefab **`Props/Crate.prefab`** vào bất kỳ folder `Resources` của dự án học tập, gắn script lên một GameObject và chạy context menu trong Play Mode.
2. `requestMs` đo **wall-clock elapsed** từ lúc gọi API đến lúc request hoàn tất. Nó không phải thời gian CPU làm việc liên tục, không đồng nghĩa “thời gian ổ đĩa đọc”.
3. `Loading.InstantiatePrefab` trên CPU Profiler giúp tìm thời gian gọi `Instantiate`/phần công việc lồng trong lời gọi này ở frame thực thi.
4. Xem Timeline/Loading/Memory cùng thời điểm để phân biệt request chờ I/O với decode, instantiate và các tác vụ upload ở frame khác.
5. Chạy **lần đầu/lần hai**, sau đó thử prefab nhiều component/texture lớn và so số liệu. Phải ghi trạng thái cache và đối tượng đã tồn tại.

**Giới hạn quan trọng:** marker chỉ bao quanh **Instantiate**; shader warm-up, rendering và GPU upload có thể xảy ra trước/sau marker. Nếu không thấy CPU time lớn trong marker, không có nghĩa loading hoàn toàn miễn phí. `Resources` giữ các cơ chế cache/lifecycle riêng, vì vậy ví dụ không chứng minh giải phóng memory; cần quản lý asset theo hệ thống phát hành thật.

## 10. Sơ đồ phân loại khi thấy frame bị chậm

```text
Frame time > ngân sách hoặc có hitch?
                  |
                  v
        Đây là sự kiện kéo dài?
        /                     \
      Có                      Không, chỉ thỉnh thoảng
      |                         |
CPU/GPU frame time          Trùng lúc load/save/spawn/
và thời gian chờ?           GC/scene activation?
      |                         |
  +---+---+                  +--+--------------------+
  |       |                  |                      |
CPU cao  GPU cao         GC/alloc markers       Loading/IO markers
  |       |                  |                      |
AI/Physics/Update      Heap churn / retained    Read vs Decode vs
Render submission      memory?                  Spawn vs GPU Upload?
  |       |
  +---> A/B test với 1 yếu tố thay đổi
                   |
                   v
          Đo lại trên target build
                   |
                   v
            Chấp nhận hay rollback
```

### 10.1. Thứ tự kiểm tra trong một frame xấu

1. **Có cap/VSync không?** Nếu FPS bị giới hạn đúng mong muốn, đừng gọi khoảng đợi frame pacing là nghẽn.
2. **CPU active work có vượt budget?** Xem Main/Render/Jobs, marker, scripts/physics/animation; phân biệt *work* với *wait*.
3. **GPU time có vượt budget?** Nếu GPU timing khả dụng, đối chiếu; kiểm resolution/overdraw/shadows.
4. **Frame có GC collection?** Tìm allocations tạo ra từ đâu và nhớ chỉ số GC.Alloc không bao hết native memory.
5. **Có load/spawn/save đúng frame đó?** Xem I/O wait, decode, instantiate, GPU upload và scene activation.
6. **Memory footprint/peak có bất thường?** So snapshots theo vòng đời chứ không đoán “leak” từ một ảnh.
7. **Thay một yếu tố**, đo lại p50/p95/p99 và visual/gameplay correctness.

**Nếu CPU và GPU cùng cao**, game có thể cần tối ưu cả hai, nhưng vẫn ưu tiên khâu nằm trên critical path hoặc làm các frame xấu nhất. Nếu một thay đổi giảm CPU 5 ms mà GPU vẫn giữ 28 ms, FPS có thể gần như không đổi; điều đó không chứng minh tối ưu CPU vô ích, chỉ cho thấy **GPU vẫn giới hạn frame throughput trong cấu hình hiện tại**.

## 11. Bảng tình huống: đọc chỉ số rồi chọn thí nghiệm

Các số dưới đây là **dữ liệu giả định cho học tập**, đã được gộp qua các lượt chạy có kiểm soát, không phải benchmark phần cứng thật. Các khoảng đo CPU/GPU phải là phần công việc đo được theo cùng scene/platform; thời gian đợi và pipelining được xem xét riêng.

| Ca | Quan sát chính | Chẩn đoán ưu tiên | Thí nghiệm/giải pháp hợp lý |
| --- | --- | --- | --- |
| **A: chiến đấu đông AI** | PC Main CPU 24 ms, GPU 10 ms; giảm số enemy 100→25 làm CPU còn 12 ms. | **CPU-bound** ở workload tăng theo enemy. | CPU Timeline, markers AI/physics, giảm queries/batching/phân kỳ Update; test gameplay. |
| **B: khói phủ màn hình** | Android CPU 9 ms, GPU 29 ms; hạ render scale, GPU giảm còn 17 ms. | **GPU-bound**, nghi fill-rate/overdraw. | GPU trace, giảm particle quads/lớp trong suốt, test shader và quality. |
| **C: giật mỗi 15 giây** | CPU 10 ms, GPU 9 ms bình thường; p99 72 ms, spike trùng GC collection. | **GC/memory churn** cần truy nguồn. | GC.Alloc call tree, giảm string/temp arrays; đo p99 sau thay. |
| **D: tải khu mới** | Bật loading UI, wall-clock 1,2 s; trace thấy I/O + giải nén + instantiate. | **Loading pipeline**, chưa được gọi chung là I/O-bound. | Tách từng pha, kiểm cache, package asset, chia spawn/activation. |
| **E: lặp đổi scene** | Memory sau mỗi vòng tăng 60 MB; references tới texture từ manager còn sống. | **Nghi retained assets**; cần xác minh snapshot. | Memory snapshot diff, kiểm release handles/singletons/event subscriptions. |
| **F: 60 FPS cố định** | CPU làm 6 ms, GPU 7 ms, observed frame ~16,7 ms, VSync on. | **Frame pacing có chủ ý**, không phải CPU/GPU nghẽn. | Kiểm cap/VSync trước khi tối ưu; không chạy theo số WaitForTargetFPS. |

### 11.1. Bằng chứng không được suy quá mức

- **A:** giảm số enemy có thể giảm cả particle/animation; marker riêng giúp biết AI, physics hay rendering submission chiếm nhiều nhất.
- **B:** resolution test ủng hộ pixel-bound, nhưng GPU pass trace mới chỉ ra khói, shadow hay post-processing nào nặng.
- **C:** GC marker **trùng thời điểm** là bằng chứng mạnh; vẫn cần xem allocation source và có hệ khác tạo spike cùng frame không.
- **D:** wall-clock tổng không cho biết tỷ lệ I/O; phải xem các giai đoạn chồng nhau hay tuần tự.
- **E:** memory tăng không tự chứng minh leak; references và vòng lặp tăng lũy tiến mới giúp xác định giữ asset sai.
- **F:** FPS thấp hơn năng lực tối đa có thể là **mục tiêu điện năng/ổn định**, không phải lỗi.

## 12. Quy trình tối ưu: từ giả thuyết tới xác minh

Không nên tối ưu mù theo các “mẹo” cố định như “bật GPU instancing”, “giảm toàn bộ texture”, “dùng object pool cho mọi thứ”. Một thay đổi đúng phải có **giả thuyết**, **điểm đo** và **điều kiện dừng**.

| Bước | Đầu ra mong muốn |
| --- | --- |
| **1. Thu thập baseline** | p50/p95/p99 frame, CPU/GPU ms, peak memory, allocations, load timings, config build. |
| **2. Chọn bottleneck** | Ví dụ `GPU 27 ms ở scene smoke`, không phải “GPU hơi yếu”. |
| **3. Đặt giả thuyết** | `Transparent overdraw` là khâu nặng nhất khi khói chiếm 70% màn hình. |
| **4. Tạo thay đổi tối thiểu** | Giảm half-resolution particles hoặc giới hạn screen coverage ở nhánh thử. |
| **5. A/B cùng điều kiện** | Same device, scene, camera, số effect, render scale khác có kiểm soát. |
| **6. So tradeoffs** | GPU time, p99, quality, memory, CPU và game feedback đều được đánh giá. |
| **7. Chấp nhận/rollback** | Chỉ merge nếu đạt ngân sách và không phá hành vi/visual yêu cầu. |

**Không nhìn một FPS trung bình của một lượt rồi kết luận.** Nếu biến động nhiệt độ và OS background tasks lớn hơn phần cải thiện, chạy lại nhiều lượt với log thiết bị. Lưu profiler captures và đánh dấu code/build revision để đội khác tái hiện.

### 12.1. Tối ưu CPU nhưng không thấy FPS tăng

Giả sử ban đầu CPU 18 ms, GPU 28 ms; sau khi giảm AI work, CPU 12 ms nhưng GPU vẫn 28 ms. Trong pipeline ổn định, throughput có thể vẫn bị GPU giới hạn gần 28 ms/frame. Để đánh giá thay đổi CPU, hãy công bố **CPU ms đã giảm 6 ms**, đồng thời nêu **FPS chưa tăng vì GPU còn là critical path**; không che số liệu.

### 12.2. Tối ưu GPU nhưng làm memory tăng

Một lựa chọn shader/render texture có thể giảm GPU time nhưng tăng render target memory. Nếu Android đã gần memory budget, tăng peak memory gây OS kill còn tệ hơn một chút GPU savings. Vì vậy mỗi thay đổi nên đo **ít nhất** frame time, memory footprint/peak và tính đúng đắn hình ảnh.

### 12.3. Tải nhanh nhưng freeze khi activate

Đưa asset read sang async có thể giảm thời gian Main Thread **đang chờ I/O**, nhưng `Instantiate` 300 GameObject và gọi `Awake` vẫn tạo spike. Có thể preload prefab, chia spawn qua nhiều frame hoặc dùng pooling ở thời điểm kiểm soát được, nhưng **phải xác nhận pool không làm memory vượt ngưỡng và không làm thay đổi gameplay lifecycle**.

## 13. Các lỗi chẩn đoán thường gặp

| Triệu chứng hoặc kết luận sai | Vì sao chưa đúng? | Cách sửa việc đo |
| --- | --- | --- |
| “FPS thấp ⇒ GPU chậm.” | CPU, I/O, GC và frame cap cũng giảm FPS. | CPU/GPU frame time, waits, thí nghiệm có kiểm soát. |
| “CPU Main thấp ⇒ CPU không nghẽn.” | Render Thread, jobs hoặc synchronization vẫn có thể giới hạn. | Xem **toàn Timeline threads**, không chỉ Main. |
| “WaitForPresent cao ⇒ chắc chắn GPU-bound.” | Có thể do VSync/frame pacing hoặc GPU. | So GPU timestamps, cap, present behavior. |
| “Draw calls nhiều ⇒ GPU-bound.” | Submission là chi phí CPU; pixel/shader mới có thể là GPU hot path. | Frame Debugger + CPU render thread + GPU trace. |
| “Bật Deep Profile thấy lag ⇒ code vốn lag.” | Instrumentation overhead có thể rất lớn. | Dùng Deep Profile hẹp, đo lại khi tắt. |
| “RAM tăng 200 MB ⇒ leak.” | Cache, reserved heap, assets chưa unload, peak scene transition. | Snapshot diff/references qua nhiều vòng đời. |
| “GC.Alloc=0 ⇒ không có phân bổ bộ nhớ.” | Native/GPU allocations không hiện ở GC.Alloc. | Memory Profiler/native metrics. |
| “Async load ⇒ không bao giờ hitch.” | Decode, Instantiate, activation, GPU upload có thể tạo spike. | Đo wall time và Timeline từng frame. |
| “Cold load chậm ⇒ SSD lỗi.” | Shader warm-up, decode, dependency resolution cũng có thể xảy ra. | I/O trace, loading marker, cold/warm phân biệt. |
| “Tổng loading bằng tổng mọi stage.” | Các stage có thể chạy chồng nhau. | Đo critical path, xác định overlap. |
| “Giảm resolution không tăng FPS ⇒ GPU tốt.” | Game đang CPU-bound hoặc còn fixed-cost GPU/pass khác. | Kiểm GPU ms và các pass, không chỉ FPS. |
| “Editor đạt 60 FPS ⇒ Android đạt.” | Hardware, throttling, API, render scale khác. | Profile player build trên thiết bị thấp nhất. |
| “Chuyển việc sang worker ⇒ hoàn toàn miễn phí.” | CPU cores, memory bandwidth, sync vẫn hữu hạn. | CPU Timeline, worker times và main thread waits. |
| “Tối ưu load bằng cách giữ mọi asset mãi.” | Peak/retained memory và OS kill có thể tăng. | Load/unload policy, snapshots, device budgets. |

## 14. Bài thực hành: chẩn đoán một bản build ArenaQuest

**Bối cảnh giả định:** Nhóm phát triển game `ArenaQuest` Unity 3D có C# AI, NavMesh, particle, Addressables cho asset nặng và hệ autosave. Build dùng URP, nhắm **60 FPS trên PC** và **30 FPS trên điện thoại Android phổ thông**. Nhóm thu sáu ca đo độc lập, mỗi ca bắt đầu từ một trạng thái test riêng, **không cộng dồn thời gian/counters giữa các ca**.

| Ca | Dữ liệu quan sát | Điều kiện |
| --- | --- | --- |
| **A — NPC** | PC Main CPU **24 ms**, GPU **10 ms**, giảm NPC từ 100 xuống 25 thì CPU **12 ms**. | Không đổi resolution/shadows. |
| **B — khói** | Android CPU **9 ms**, GPU **29 ms**; giảm render scale làm GPU **17 ms**. | Số NPC/particle giữ nguyên. |
| **C — GC** | PC bình thường CPU **10 ms**, GPU **9 ms**; p99 **72 ms**, spike trùng GC. | Các frame xấu diễn ra sau thao tác refresh UI liên tiếp. |
| **D — loading** | Android chuyển khu: wall-clock **1.200 ms**; trace giả định các pha **không chồng nhau**: I/O **650 ms**, decode **250 ms**, spawn/activation **300 ms**. | Đo cold load. |
| **E — memory** | Mobile sau 3 vòng vào/ra level: **650 → 710 → 770 → 830 MB**; snapshot còn references tới asset cũ. | Không đổi graphic quality; cần kiểm cache/handles. |
| **F — cap** | PC CPU **6 ms**, GPU **7 ms**, frame khoảng **16,67 ms**, VSync 60 Hz. | Không có hitch. |

### Yêu cầu

1. Tính budget cho 60 FPS và 30 FPS; nêu ca nào đang vượt budget ở khâu được đo.
2. Chọn **CPU-bound/GPU-bound/GC hoặc memory churn/loading pipeline/memory retention/frame pacing** cho từng ca, và nêu **bằng chứng cụ thể**.
3. Với **A**, tại sao tối ưu AI/physics có cơ sở hơn giảm render scale? Bạn sẽ đặt `ProfilerMarker` vào đoạn nào?
4. Với **B**, giải thích tại sao render scale là thí nghiệm hữu ích. Nếu GPU time vẫn ở 29 ms khi giảm scale, còn khả năng GPU bottleneck nào?
5. Với **C**, chỉ ra công cụ tìm nguyên nhân tạo managed allocations và vì sao `GC.Collect` mỗi frame không phải giải pháp.
6. Với **D**, tính tỷ lệ % thời gian I/O trong **ví dụ không chồng pha**; nếu các pha chạy song song, có còn được cộng để tính total không?
7. Với **E**, nêu cách dùng Memory Profiler snapshot để phân biệt cache hợp lệ và giữ handle sai; đề xuất test unload/reload trong build.
8. Với **F**, giải thích tại sao không nên tối ưu theo marker WaitForTargetFPS khi đang cap 60 FPS.
9. Thiết kế **một lượt A/B có kiểm soát** cho ca bạn chọn, ghi tối thiểu p50/p95/p99, CPU/GPU, memory/GC, thời gian tải (khi liên quan), và tiêu chí pass về gameplay/visual.

### Gợi ý tự đối chiếu

- Budget **60 FPS ≈ 16,67 ms/frame** và **30 FPS ≈ 33,33 ms/frame**.
- **A** nghi CPU-bound vì Main CPU 24 ms lớn hơn budget 60 FPS, GPU 10 ms; CPU giảm rõ khi bớt NPC.
- **B** nghi GPU-bound vì GPU 29 ms trên Android, giảm render scale còn 17 ms; ở mục tiêu **30 FPS**, GPU 29 ms *chưa vượt ngân sách 33,33 ms*, nhưng có thể vẫn là khâu chậm nhất và ảnh hưởng headroom. Không được tuyên bố B chắc chắn fail 30 FPS chỉ dựa vào số này.
- **C** cần truy allocations và GC timeline; một p99 xấu không có nghĩa GPU chậm nếu GPU bình thường chỉ 9 ms.
- **D** I/O chiếm `650/1200 ×100 ≈ 54,2%` trong giả định **các pha không overlap**. Nếu overlap, phải xác định critical path, không cộng tùy tiện.
- **E** tăng `60 MB` sau mỗi vòng, tổng `180 MB` trong ba vòng. Đó là **nghi vấn retained memory**, cần kiểm references và chính sách cache.
- **F** VSync đang giới hạn 60 FPS đúng yêu cầu; CPU/GPU work thấp, khoảng đợi frame pacing là hợp lý.

## 15. Checklist chẩn đoán trước khi tối ưu hiệu năng

- [ ] Đã xác định scene, event, thiết bị, build configuration và FPS mục tiêu.
- [ ] Dùng **frame time ms**, p50/p95/p99, spike count; không chỉ FPS trung bình.
- [ ] Đã kiểm tra VSync, targetFrameRate và những thời gian chờ không phải CPU active work.
- [ ] Đọc CPU Timeline đầy đủ Main/Render/Worker threads, không suy từ một marker Wait.
- [ ] Có GPU timings đáng tin hoặc ghi rõ giới hạn; dùng Frame Debugger cho draw/pass, không coi nó là GPU timer.
- [ ] Dùng thí nghiệm giảm resolution/overdraw/shadows có kiểm soát nếu nghi GPU.
- [ ] Đã phân biệt managed heap, native, graphics/audio memory, peak và retained assets.
- [ ] GC.Alloc/GC spike được truy về nơi tạo object; không gọi GC.Collect liên tục để che lỗi.
- [ ] Đo asset loading theo các pha **read/decode/instantiate/upload/activation**.
- [ ] Không nhầm wall-clock async request với CPU ms một frame hoặc disk I/O time.
- [ ] Phân biệt cold/warm caches, storage, network và serialization/save CPU cost.
- [ ] Có ownership/release rõ cho scene, AssetBundle, Addressables handles và pooled objects.
- [ ] Đã đặt marker ở ranh giới AI/physics/asset spawn hay hệ thống đáng nghi và giới hạn instrumentation overhead.
- [ ] Có A/B test chỉ đổi một yếu tố, nhiều lượt, cùng camera/thiết bị/quality, theo dõi nhiệt độ mobile.
- [ ] Báo đầy đủ tradeoff CPU/GPU/memory/quality và không làm sai gameplay để đổi lấy FPS.
- [ ] Đã xác minh cuối cùng trên **PC/Android player build** hoặc thiết bị phát hành thực tế.

**Ghi nhớ:** Một vấn đề hiệu năng phải được mô tả bằng **thời gian, dung lượng, sự kiện và bằng chứng**. **CPU-bound** cần nhìn workload/thread, **GPU-bound** cần nhìn pass/pixel/shader, **memory/GC** cần nhìn allocation và references, còn **loading** phải tách **I/O, decode, instantiate và upload**. Đo đúng **critical path** và xác nhận bằng A/B trên thiết bị đích sẽ hiệu quả hơn việc áp những mẹo tối ưu không có số liệu.

## Tài liệu tham khảo chính thức

- [Unity Manual — Profiler overview](https://docs.unity3d.com/Manual/Profiler.html): công cụ Profiler và quy trình lấy mẫu.
- [Unity Manual — CPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerCPU.html): Timeline/Hierarchy, threads, samples và GC.
- [Unity Manual — GPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerGPU.html): khả năng GPU profiling và giới hạn platform.
- [Unity Manual — Memory Profiler module](https://docs.unity3d.com/Manual/ProfilerMemory.html): nhóm bộ nhớ và thông tin snapshot cơ bản.
- [Unity Memory Profiler package](https://docs.unity3d.com/Packages/com.unity.memoryprofiler@1.1/manual/index.html): chụp/so sánh snapshot và reference analysis.
- [Unity Manual — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): thứ tự render calls và pass.
- [Unity Scripting API — ProfilerMarker](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.html): đánh dấu sample CPU có tên trong code.
- [Unity Scripting API — Resources.LoadAsync](https://docs.unity3d.com/ScriptReference/Resources.LoadAsync.html): ví dụ request tải tài nguyên bất đồng bộ.
- [Unity Scripting API — SceneManager.LoadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadSceneAsync.html): tải scene, tiến trình và activation.
- [Unity Scripting API — Application.targetFrameRate](https://docs.unity3d.com/ScriptReference/Application-targetFrameRate.html): giới hạn frame rate theo platform.
- [Unity Scripting API — QualitySettings.vSyncCount](https://docs.unity3d.com/ScriptReference/QualitySettings-vSyncCount.html): quan hệ VSync/frame pacing.
- [Unity Addressables documentation](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/index.html): quản lý asset handles, tải/unload dependencies.
- [Unity Manual — Optimizing garbage collection](https://docs.unity3d.com/Manual/performance-garbage-collection-best-practices.html): nguyên nhân allocation và cách giảm GC pressure.

> Tên Profiler markers, counters, khả năng GPU timestamps, Memory Profiler package và loading behavior khác nhau theo Unity Editor, SRP, graphics API và thiết bị. Trước khi áp dụng vào dự án thật, đối chiếu tài liệu **đúng phiên bản Unity/package**, thu thập trace có ngữ cảnh và xác minh trên player build của nền tảng phát hành.
