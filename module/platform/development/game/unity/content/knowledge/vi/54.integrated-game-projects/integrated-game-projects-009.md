# Đo nút thắt CPU, GPU và bộ nhớ trên thiết bị đích

Một game Unity có thể đạt 120 FPS trên PC phát triển nhưng chỉ còn 28–45 FPS trên điện thoại mục tiêu. Có lúc chuyển cảnh bị khựng 250 ms; sau khi đi qua 15 khu vực, ứng dụng thoát mà không có exception C# rõ ràng. Nhóm muốn “tối ưu ngay” bằng cách giảm polygon, tắt AI hoặc gọi `Resources.UnloadUnusedAssets()` liên tục. Nhưng ba hành động ấy có thể đang giải quyết **ba vấn đề khác nhau**: **CPU main/render thread**, **GPU fill/shader/bandwidth**, hoặc **bộ nhớ và vòng đời tài nguyên**.

Trong chương **Thực hành tổng hợp** của **GAME_UNITY**, bài này kết nối các kiến thức Scene, GameObject, Prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tải tài nguyên và đo hiệu năng để thực hiện **một cuộc điều tra có bằng chứng trên Player build và thiết bị đích**. Đích cuối không chỉ là FPS tăng: nhóm phải chỉ ra **triệu chứng, điều kiện đo, thành phần giới hạn, giả thuyết được thử, kết quả trước/sau và mức độ chắc chắn**.

**Phạm vi lab:** dự án game 3D có một màn gameplay, các Prefab/NPC, camera, UI, hiệu ứng và vùng tải nội dung. Có thể triển khai trên Android hoặc iOS/PC cấu hình thấp; ví dụ mặc định là **Android 60 Hz, mục tiêu 60 FPS**, cộng một thử nghiệm 30 FPS. Các con số benchmark và ngưỡng dưới đây **do bài học giả định**, không phải kết quả đã đo hoặc SLA mặc định của Unity. API và khả năng GPU timing/counters tùy **Unity Editor, render pipeline, scripting backend, graphics API và thiết bị**.

> **Nguyên tắc nghiệm thu:** Không kết luận “GPU-bound” chỉ từ FPS thấp, “CPU-bound” chỉ vì thấy `Main Thread` cao trong Editor, hoặc “memory leak” chỉ vì RAM không giảm ngay sau `Destroy`. Phải **so cùng build, cùng máy, cùng cảnh/tình huống, có counter hợp lệ và có can thiệp kiểm chứng một biến tại một thời điểm**.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **frame time** với FPS, **CPU main thread**, **render thread**, **GPU frame time**, **GC spikes** và **memory pressure**.
2. Định nghĩa cấu hình đo có thể tái hiện: **build ID, commit, Unity version, Player Settings, render pipeline, thiết bị/OS, độ phân giải, API đồ họa, nhiệt độ/trạng thái nguồn, cảnh và đường đi**.
3. Tính **ngân sách frame 16,67 ms ở 60 FPS / 33,33 ms ở 30 FPS** và dùng **p50/p95/p99** thay cho FPS trung bình duy nhất.
4. Thu trace bằng **Unity Profiler** trên Player thật; biết khi nào Development Build/Autoconnect Profiler gây overhead và vì sao cần kiểm lại Release Player.
5. Dùng `ProfilerRecorder` và `FrameTimingManager` để thu mẫu nhẹ, đồng thời xử lý **counter không có, GPU timing không hỗ trợ, dữ liệu trễ và pause/background**.
6. Đọc CPU Profiler Timeline/Hierarchy, xác định chi phí `ScriptRunBehaviourUpdate`, `Physics.Simulate`, GC, animation, UI, rendering submission và wait markers.
7. Dùng GPU Profiler, **Frame Debugger** và công cụ nền tảng để điều tra overdraw, fragment shaders, draw calls, GPU bandwidth, shadows và độ phân giải.
8. Chụp **Memory Profiler snapshots**, phân biệt **managed heap, native assets, graphics memory, reserved/used memory, disk cache và OS memory limit**.
9. Thử nghiệm **tắt một tính năng CPU**, **giảm render resolution/hiệu ứng GPU**, và **load/unload nội dung** để phân loại bottleneck và tránh suy nguyên nhân từ một quan sát.
10. Viết bảng kết quả, kiểm giả thuyết trước/sau, tính tỷ lệ cải thiện và đưa ra quyết định tối ưu hợp lý theo **thiết bị yếu nhất cần hỗ trợ**.
11. Triển khai script C# dùng vòng đời đúng cho sampling, ghi log có kiểm soát và load/unload Prefab phục vụ thử retention.
12. Lập checklist QA/phát hành có PASS/FAIL, giới hạn và hướng khắc phục khi kết quả chưa đủ chứng cứ.

## 2. Bài thực hành tổng hợp: cùng một game, ba giả thuyết

Giả sử game **RoadRun Lab** có các thành phần:

- Scene `Level_01` chứa mặt đường/địa hình, 25 NPC di chuyển, xe người chơi, 100–300 vật trang trí và HUD.
- Camera chính dùng URP hoặc một render pipeline mà nhóm đã cấu hình, shadows, post-processing và UI.
- Màn `Garage` tải một Prefab xe qua Addressables rồi giải phóng khi rời màn.
- Máy thử **Device-L** là Android thực, cấu hình thấp thuộc danh sách hỗ trợ của dự án; máy **Device-H** mạnh hơn làm đối chứng.
- Hai chế độ mục tiêu: **60 FPS (16,67 ms/frame)** và **30 FPS (33,33 ms/frame)**. Không trộn số đo của hai chế độ vào một bảng phân vị.

### 2.1. Ba dấu hiệu cần tách

| Quan sát | Giả thuyết có thể đúng | Chưa được kết luận |
| --- | --- | --- |
| FPS thấp ở cảnh đông NPC; p95 `Main Thread` cao. | Gameplay scripts/AI/physics/allocations gây CPU cost. | Chưa biết CPU là **nút thắt giới hạn frame** nếu GPU, VSync hoặc waits cao hơn. |
| Giảm độ phân giải render, GPU ms giảm mạnh; CPU scripting gần như giữ nguyên. | Pixel shading/overdraw/bandwidth có vai trò quan trọng. | Không chắc toàn bộ game đã **GPU-bound** nếu frame vẫn bị cap/CPU. |
| Sau 20 lần mở/đóng Garage, loaded assets/handles tăng đều. | Một owner quên release handle/Prefab hoặc callback đến muộn. | “Total Reserved Memory” không giảm không tự chứng minh **leak**. |

Các quan sát phải có **bằng chứng song song**: thời gian frame (end-to-end), main/render threads, GPU timing khả dụng, memory snapshots/refcounts và can thiệp A/B.

### 2.2. Sơ đồ từ triệu chứng tới sửa chữa

```mermaid
flowchart TD
    A["Player trên thiết bị đích<br/>giảm FPS / hitch / OOM"]
    B["Chốt build + scene + device + workload"]
    C["Đo p50/p95/p99 frame time"]
    D{"Có CPU/GPU/memory evidence?"}
    E["Profiler Timeline / GPU capture / Memory snapshot"]
    F["Thử một biến: CPU feature / render scale / asset lifetime"]
    G{"Đúng giả thuyết và đạt KPI?"}
    H["Giữ thay đổi, regression test"]
    I["Đặt giả thuyết mới; không kết luận sớm"]
    A --> B --> C --> D
    D -->|"Chưa đủ"| E --> F
    D -->|"Có"| F
    F --> G
    G -->|"Có"| H
    G -->|"Không"| I --> E
```

## 3. Frame budget, phân vị và giới hạn của FPS trung bình

Thời gian cho mỗi frame theo tần số mục tiêu:

\[
T_{\text{budget}} = \frac{1000}{F_{\text{target}}}\ \text{ms}.
\]

| Mục tiêu | Budget xấp xỉ | Diễn giải |
| --- | ---: | --- |
| **30 FPS** | **33,33 ms** | Khoảng 33,33 ms cho một hình ở 30 Hz; mobile thường dùng mức này để tiết kiệm điện. |
| **60 FPS** | **16,67 ms** | Vượt budget kéo dài có thể tụt xuống nấc tốc độ thấp hơn khi VSync/cadence áp dụng. |
| **90 FPS** | **11,11 ms** | Phổ biến với một số XR target; không được bê 16,67 ms sang yêu cầu 90 Hz. |
| **120 FPS** | **8,33 ms** | Cần cả CPU, GPU, pipeline và màn hình cho phép. |

**Một frame không nhất thiết dài bằng CPU ms + GPU ms.** CPU và GPU thường **chạy chồng lấp/pipelined**, có waits, queuing và presentation. `max(CPU_work, GPU_work)` là cách trực giác để nghĩ về nút thắt trong steady state, **không phải công thức đo chính xác frame duration** khi có queue, VSync hoặc thermal limits.

### 3.1. Dùng frame time làm đại lượng chính

| Chỉ số | Cách hiểu | Điều không nên làm |
| --- | --- | --- |
| `Frame p50` | 50% frame mẫu có thời lượng ≤ p50. | Chỉ xem p50 rồi bỏ qua spike. |
| `Frame p95` | 95% frame mẫu ≤ p95; 5% chậm nhất vượt mốc. | Coi p95 mỗi cửa sổ bằng global p95. |
| `Frame p99` | Nhấn mạnh phần đuôi, rất nhạy với tải/GC/spikes. | Kết luận từ 10 mẫu rồi gọi là p99 đáng tin. |
| `CPU Main Thread ms` | Công việc và waits trên main thread theo counter cụ thể. | Đồng nhất marker tổng với **thuần scripting work**. |
| `GPU Frame Time ms` | Thời gian GPU báo cho một frame trên thiết bị hỗ trợ. | Dùng giá trị 0 khi unsupported làm “GPU siêu nhanh”. |
| `GC Alloc / GC Used` | Cấp phát managed theo frame, phần heap GC đang dùng. | Gọi đây là toàn bộ memory của game. |

Giả định có 1.800 frame hợp lệ trong một khoảng đo, p50=16,7 ms, p95=31 ms, p99=74 ms: **FPS trung bình có thể khá tốt**, nhưng player vẫn gặp nhiều frame chậm rõ rệt. Phân vị phải gắn **số mẫu, cửa sổ, trạng thái pause và cách xử lý frame đầu sau scene load**.

### 3.2. Các công thức so sánh trước/sau

Giả sử p95 frame time trước tối ưu là 28 ms, sau là 20 ms:

\[
\text{Giảm p95 frame time} =
\frac{28-20}{28}\times100\%\approx28{,}6\%.
\]

Không được viết “FPS tăng 28,6%” từ phép tính trên. Nếu cần quy đổi một frame time sang FPS tương đương, `1000/T` chỉ áp cho **một thời lượng**; **FPS trung bình** không bằng `1000 / mean(frame time)` trong mọi phương pháp lấy mẫu/báo cáo. Ghi rõ metric được dùng.

## 4. Khóa điều kiện đo trước khi tìm bottleneck

Một bảng số đo thiếu **thiết bị, build và điều kiện vận hành** sẽ khó tái hiện và có thể dẫn tới tối ưu sai.

### 4.1. Tạo manifest thử nghiệm

```yaml
experimentId: rr-device-l-2026-12
gameBuildId: android-ci-0281
gitCommit: 7a31bc2
unityVersion: "6000.x"
scriptingBackend: IL2CPP
architecture: ARM64
renderPipeline: URP
graphicsApi: Vulkan
targetFps: 60
qualityLevel: Low-Mobile
renderScale: 1.0
dynamicResolution: off
vsyncPolicy: explicitly-recorded
scene: Level_01
workload: fixed-path-120s
npcCount: 25
deviceTier: low
osVersion: "Android example"
displayResolution: "example: 2400x1080"
powerMode: not-battery-saver
thermalState: cool-warm
sampleWindowSeconds: 60
warmupSeconds: 20
telemetrySchema: perf-lab-v1
```

Đây là **manifest minh họa**, không phải cấu hình mà Unity tự đọc. Build ID, OS, nhiệt trạng thái và độ phân giải **phải được điền từ từng thiết bị thử thật**. Không cần gửi thiết bị ID/serial, email hoặc raw IP lên telemetry để điều tra performance.

### 4.2. Quy trình cố định để đo cùng điều kiện

1. Build **Player cho nền tảng đích**, xác nhận **Graphics/Quality settings** và pipeline render thật, đặc biệt Quality override của URP.
2. Chọn **một Scene**, một lộ trình camera/người chơi có thể lặp, cùng lượng NPC, seed spawn và trạng thái save; có thể dùng input replay được xác nhận.
3. Chạy **warmup 20–30 giây** để shader/cache/initialization ổn định; nếu chủ đích đo **cold startup**, tách thành một ca riêng.
4. Ghi **ít nhất 60 giây gameplay** hoặc đủ số frame để p95/p99 đáng tin; làm **tối thiểu ba lượt** dưới điều kiện gần tương đương.
5. Theo dõi **pin/nguồn, nhiệt độ, mạng, background apps, màn hình, brightness, refresh rate, adaptive quality**, vì thermal throttling và VSync có thể thay số đo.
6. Không cắm cáp debugger/profiler ở một run rồi so với Release chạy không cáp ở run khác và gọi đó là hiệu quả tối ưu của code.
7. Chạy **A/B chỉ đổi một biến có chủ đích**. Nếu tắt NPC mà vừa giảm draw calls vừa giảm logic, đó là một thí nghiệm tổng hợp, **không phân biệt được chi phí CPU và GPU**.

### 4.3. Development Build và Release Build làm hai nhiệm vụ

| Cấu hình | Dùng để | Lưu ý |
| --- | --- | --- |
| **Editor Play Mode** | Kiểm logic nhanh, tạo testcase, bắt exceptions. | Không đại diện timing Player mobile vì Editor, domain reload, Scene view và các công cụ Editor. |
| **Development Build + Autoconnect/Attach Profiler** | Xem chi tiết CPU Timeline/markers, call stacks và GPU modules khi hỗ trợ. | Profiler recording, Deep Profiling và cáp kết nối có **overhead**; tránh so trực tiếp với Release. |
| **Release Player + instrumentation nhẹ** | Kiểm FPS thực, startup, input, thermal, p95 frame time theo setting phát hành. | Không phải mọi profiler marker/counter/GPU timing hoạt động trên mọi target; phải báo `unknown` khi thiếu. |
| **Platform-native profiler** | GPU queue, drivers, memory/thermal/ANR/OS kills. | Yêu cầu driver/hardware, entitlement và graphics API hỗ trợ. |

**Không bật Deep Profiling mặc định cho bài đo FPS.** Deep Profiling có ích khi khoanh vùng một logic rất cụ thể nhưng tăng overhead lớn; thu Timeline thông thường trước, rồi chạy ca chẩn đoán riêng.

## 5. CPU: tìm thứ đang kéo dài main/render thread

CPU Profiler trong Unity có hai cách đọc bổ trợ:

- **Timeline:** xem frames, main thread/render thread/job threads, chờ nhau và thứ tự calls. Phù hợp để phân biệt work với wait.
- **Hierarchy / Raw Hierarchy:** xem tổng thời gian theo marker/function, gọi lồng nhau, GC allocation; phải xác định đang nhìn **Total, Self, Calls, GC Alloc** nào.

### 5.1. Những nhóm marker thường phải kiểm

| Khu vực | Khả năng có chi phí | Hướng điều tra |
| --- | --- | --- |
| `PlayerLoop / ScriptRunBehaviourUpdate` | `Update`, list iteration, AI perception, polling, managed allocations. | Khoanh script, ProfilerMarker, đếm calls và phân bố work. |
| `FixedUpdate / Physics.Simulate` | Collider, solver, contacts, rigidbody; nhiều fixed ticks khi frame chậm. | Physics Profiler, collision matrix, collider/rigidbody counts. |
| Animation | Animator graph/layers, skinning, root motion, constraints. | Animation profiler, số Animator, culling, jobs. |
| UI Canvas rebuild | Thay text/layout mỗi frame, Mask/overdraw, event system. | UI Profiler, tách canvas tĩnh/động, layout dirty chain. |
| Render submission / Culling | CPU xác định visible objects, sorting, batching, SetPass calls. | Rendering Profiler, SRP Batcher, dynamic batching phù hợp. |
| `GC.Collect` / GC.Alloc | Allocations lặp lại; GC spikes khi quản lý bộ nhớ. | Memory/CPU Timeline, tìm alloc callsites trước khi pool. |
| Job worker threads | Công việc Burst/Job System song song. | Jobs module, dependencies và `JobHandle.Complete` waits. |
| `WaitForPresent` / `Gfx.WaitForPresentOnGfxThread` / waits khác | CPU chờ GPU, frame pacing, VSync, present. | **Không** tính wait thành CPU gameplay work; đối chiếu GPU/present state. |

Một main thread chiếm 15 ms trong Profiler **không nhất thiết** có 15 ms công việc CPU chủ động. Nếu 8 ms là `WaitForPresent`, việc giảm số `Update` có thể không tăng FPS khi GPU vẫn là nút thắt.

### 5.2. Ví dụ hai frame có cùng duration nhưng nguyên nhân khác

| Marker / quan sát | Frame CPU-heavy | Frame GPU-heavy |
| --- | ---: | ---: |
| Game scripting + physics (work thực) | 20 ms | 5 ms |
| Render thread/submission (work thực) | 5 ms | 4 ms |
| GPU frame time có hỗ trợ | 9 ms | 25 ms |
| Frame elapsed quan sát | ~23–27 ms | ~26–30 ms |
| `WaitForPresent` | Thường không phải phần chi phối | Có thể cao do chờ GPU/present |

Số liệu là **minh họa**, thời gian thread có thể overlap, không cộng hàng để suy ra frame elapsed. Cần **Timeline và experiments** để xác minh.

### 5.3. Can thiệp CPU có thể kiểm chứng

Giữ **hình ảnh, camera, resolution, shadows, NPC renderers và đồ họa** gần tương đương, chỉ giảm **logic AI** không bắt buộc trong một thử nghiệm điều khiển, chẳng hạn cập nhật perception từ 60 lần/s sang 10 lần/s và giữ trạng thái animation/visual gần như cũ. Quan sát:
- CPU scripting/marker AI giảm có tương ứng không?
- p95 frame elapsed có giảm trong **cùng nhóm GPU timings** không?
- Hành vi NPC có còn đúng hay A/B đã thay gameplay? Nếu lệch, phép thử chỉ giúp khoanh vùng, **không phải bản fix được chấp nhận**.

Các lựa chọn tối ưu sau khi xác minh gồm **tránh allocations trong Update, cache references, batching work, giảm frequency có kiểm chứng, dùng Jobs/Burst cho dữ liệu độc lập, physics layers/collider simplification**. Không chuyển toàn bộ code sang Jobs khi main thread không phải giới hạn.

## 6. GPU: đo pixel/geometry/shader/bandwidth thay vì đoán

GPU-bound thường thể hiện khi GPU **không hoàn tất frame kịp ngân sách**, khiến CPU/Render Thread phải chờ hoặc frame pacing giãn ra. Tuy vậy GPU timestamp query có thể không được hỗ trợ trên một số **graphics API, tile GPU, Editor, XR hoặc player settings**.

### 6.1. Ba nguồn dữ liệu GPU

1. **Unity Profiler (GPU Usage)** khi nền tảng/renderer hỗ trợ, xem GPU marker/estimated frame time. Một số backend không có marker chi tiết; giá trị thiếu là **unknown**.
2. **`FrameTimingManager`** với **Frame Timing Stats enabled** trong Player Settings và graphics API hỗ trợ. API có thể cho `cpuFrameTime/gpuFrameTime`; **sample có độ trễ** so với frame `Update` hiện tại, và không dùng một sample để suy GPU cost của một thao tác cụ thể.
3. **Platform tools**: Android GPU Inspector/Perfetto, Xcode GPU Frame Capture/Metal System Trace, RenderDoc/PIX trên backend hỗ trợ. Dùng chúng để thấy **render passes, texture formats, fragment cost, bandwidth, overdraw, shadowmap và shader variants**.

**Frame Debugger** hữu ích để thấy **thứ tự draw calls/attachments**, không phải thước đo GPU milliseconds đáng tin như profiler/capture. Một draw call lớn với fullscreen fragment shader tốn hơn nhiều draw calls nhỏ cũng có thể xảy ra.

### 6.2. Thử render scale một biến

Giả sử Player hỗ trợ đổi **URP Render Scale** từ 1.0 xuống 0.7. Với cùng camera và màn, số pixel lý thuyết cần xử lý ở những passes theo render scale xấp xỉ:

\[
\frac{0.7^2}{1.0^2}=0.49,
\]

tức còn **49% số pixel** ở các passes chịu ảnh hưởng bởi scale (giảm **51%**), **không** có nghĩa GPU ms chắc giảm 51%. Geometry, shadow maps, UI overlay, post effects, copies, tile memory và CPU submission có scaling khác.

Một thí nghiệm tốt ghi:
- **Before/After GPU frame time** có hợp lệ không?
- **Main thread & render thread** có gần tương đương?
- **Frame p95** có đổi hay vẫn bị cap 30/60 FPS, VSync hay CPU?
- **Kết quả chất lượng hình ảnh** có đáp ứng mục tiêu? Nếu không, render scale thấp chỉ là bằng chứng chẩn đoán.

### 6.3. Thử từng nhóm GPU khác

| Giả thuyết | Can thiệp tối thiểu | Tín hiệu ủng hộ |
| --- | --- | --- |
| Pixel/overdraw-bound | Giảm render scale/overdraw, tạm ẩn fullscreen VFX. | GPU time giảm cùng tỷ lệ xu hướng, CPU work không đổi nhiều. |
| Shadow-heavy | Giảm shadow distance/cascades hoặc số shadow casters. | GPU shadow pass giảm; có thể giảm CPU culling tương ứng. |
| Shader-heavy | Chọn shader variant đơn giản hơn trên một nhóm material. | Shader pass GPU ms giảm; kiểm visual parity. |
| Bandwidth/tile store-heavy | Giảm số offscreen passes/Blit/MSAA resolves. | GPU memory bandwidth/attachments cost giảm trong capture. |
| Geometry/vertex-bound | Giảm vertex density/skin deformation/LOD. | Vertex stage GPU ms hoặc draw cost giảm; cẩn thận CPU culling/draw cũng đổi. |
| CPU render submission-bound | Giảm SetPass/draw calls qua SRP Batcher/instancing phù hợp. | CPU render thread giảm dù GPU thời gian không đổi rõ. |

**Không dùng mẹo tắt toàn bộ scene geometry** để chứng minh GPU bottleneck: việc đó cũng giảm Culling, draw submission, physics triggers, shadows và đôi khi UI, tạo nhiều biến nhiễu.

## 7. Bộ nhớ: ba hệ không thể thay bằng một con số

### 7.1. Phân tầng bộ nhớ Unity

| Loại | Ví dụ | Công cụ nên dùng | Nhầm lẫn thường gặp |
| --- | --- | --- | --- |
| **Managed heap (GC)** | C# objects, List, string, closures, managed arrays. | Unity Memory Profiler managed snapshot, GC Used/Reserved counters. | Cho rằng managed heap = tất cả RAM. |
| **Native Unity objects** | Textures, Meshes, AudioClips, AnimationClips, Assets, native allocators. | Memory Profiler snapshots, native object references. | `Destroy(gameObject)` chắc chắn unload mọi asset đang dùng. |
| **Graphics / GPU resources** | RenderTexture, shadowmaps, buffers, texture residency. | Unity Memory Profiler + platform GPU tools. | “GPU memory = Total Used Memory” hoặc một texture asset size luôn bằng resident bytes. |
| **Reserved memory / allocators** | Heap/buffer đã reserve, free blocks giữ để tái sử dụng. | Profiler allocated vs reserved, OS memory footprints. | Thấy reserved memory không giảm ⇒ kết luận leak. |
| **Addressables disk cache** | AssetBundle download trên disk. | Addressables APIs/cache/system storage. | Cache còn ⇒ resource vẫn nằm trong RAM. |
| **OS memory pressure** | Process RSS/PSS, iOS jetsam, Android LMK. | Android Studio/Perfetto, Xcode Instruments, device logs. | Chỉ nhìn GC mà bỏ qua app bị OS kill. |

**Memory leak** cần chứng cứ retained ownership hoặc bộ nhớ **không đạt plateau sau chu kỳ giống nhau**. Khi tải Scene lần đầu, RAM tăng là bình thường vì shader/material/cache được warm; lần sau có thể giữ **allocated capacity** để tái sử dụng dù không còn instance hiện hữu.

### 7.2. Snapshot A/B/C sau vòng lặp asset

Chạy một lần trên **test build** đã chốt phiên bản, với vùng `Garage`:

- **A — Baseline:** ở Lobby, chưa vào Garage sau một warmup hợp lý.
- **B — Loaded:** mở Garage, tạo Prefab xe, giữ asset handle và các textures đúng lifetime.
- **C — Unloaded:** thoát Garage, Destroy Prefab, Release handle, chờ callback nếu load đang pending, để vài frame settle. Có thể GC/UnloadUnusedAssets **chỉ trong một ca tách biệt**, không mặc định ép mỗi vòng.

Lặp **20–30 chu kỳ** với cùng thứ tự, so **C1/C10/C20/C30**: nếu số `Texture2D` instances, `Mesh` hoặc Addressables handles tăng đều theo vòng và refs dẫn tới một singleton/owner chưa release, đó là bằng chứng mạnh của leak/retention. Nếu **Used** plateau còn **Reserved** cao, cần xem cache/allocator và OS footprint trước khi gọi leak.

### 7.3. Công cụ cho bộ nhớ

- **Unity Memory Profiler package:** snapshot native/managed objects, allocations, reference chains; so diff snapshot A/B/C.
- **Addressables Profiler:** owner/handles/refcounts/AssetBundle dependencies; **Release(handle)** giảm refcount nhưng không đảm bảo texture biến mất tức thì nếu dependency khác giữ.
- **Unity Profiler Memory module:** GC used/reserved, total used/reserved, texture/mesh counters tùy platform.
- **Android Memory/Perfetto, Xcode Instruments:** process memory/thermal/OS kills, đặc biệt quan trọng trên thiết bị RAM thấp.
- **RenderDoc/graphics profiler:** để biết buffer/RT/shadow memory và thời gian GPU; không dùng chỉ một ảnh Memory Profiler làm toàn bộ GPU memory ground truth.

**Quy tắc hồi phục:** Không gọi `Resources.UnloadUnusedAssets()` mỗi lần người chơi đóng một panel để che thiếu `Addressables.Release`. Nó có thể gây hitch và vẫn không giải quyết **reference giữ bởi singleton, pool, listener hay AsyncOperationHandle**. Sửa quyền sở hữu/lifetime trước; dùng unload có chủ đích khi chuyển Scene hoặc loading screen.

## 8. Cây quyết định: dấu hiệu nào ủng hộ CPU, GPU hay bộ nhớ?

Dùng các phép can thiệp có kiểm soát sau khi đã kiểm `ProfilerRecorder`/GPU markers **có dữ liệu hợp lệ**. Không dùng bảng như quy tắc kết luận tự động.

| Dấu hiệu | CPU candidate | GPU candidate | Memory/GC candidate |
| --- | --- | --- | --- |
| Main Thread **active work** p95 cao, GPU time thấp | Mạnh khi Timeline cho thấy scripting/physics thật | Ít ủng hộ | Có thể liên quan nếu GC/allocation cao |
| GPU time p95 cao, giảm mạnh khi giảm render scale | Có thể giảm chút do submission thay | Mạnh với fill/overdraw/bandwidth | Texture memory có thể cùng giảm |
| `WaitForPresent` cao | CPU có thể **đang chờ**, không phải tính toán | Có thể GPU/VSync/pacing | Không đủ |
| GC Alloc/Collect spikes trùng frame dài | Có thể do managed allocation/GC gây hitch | Không đặc hiệu | Mạnh cho managed GC |
| Native/Texture/RenderTexture count tăng qua unload cycles | Không đặc hiệu | Có thể làm GPU memory pressure | Mạnh khi **refs/owner không nhả** |
| OS LMK/jetsam, high memory footprint | Có thể có stalls trước kill | Có thể do graphics memory | Cần xem memory pressure & termination evidence |
| Giảm AI logic nhưng FPS không tăng trong cùng cảnh | CPU workload đã giảm nhưng có thể không phải nút thắt | GPU hoặc cap có thể chi phối | Không đủ |
| Giảm render scale nhưng FPS vẫn 30 | Không loại GPU nếu đang cap | GPU work có thể giảm **nhưng FPS không đổi do cap** | Không đủ |

### 8.1. Phân biệt throughput, latency và frame pacing

`Application.targetFrameRate` và `QualitySettings.vSyncCount` có thể giữ FPS ở ngưỡng 30/60/120; trên mobile VSync/FramePacing chịu chính sách nền tảng và refresh rate. Một build luôn hiện 30 FPS **chưa chắc** không chạy nổi 60 FPS; phải xác nhận cấu hình cap **cùng nguồn đo**.

- Đo `Time.unscaledDeltaTime` phản ánh thời gian giữa frames, **không** riêng CPU hay GPU.
- `ProfilerRecorder` cho một marker có thể chứa **thời gian chờ** và có latency/counter overhead, không phải đồng hồ độc lập cho toàn máy.
- `FrameTimingManager` có thể trả dữ liệu từ **frame trước**, có số lần lấy mẫu hạn chế, GPU time bằng 0 hoặc không có.
- Một `FrameTiming.cpuFrameTime` và `gpuFrameTime` cùng timestamp không bảo đảm GPU và CPU làm việc **tuần tự**; pipeline đang chồng lấp.
- Nếu frame time xấu do thermal throttling, tối ưu có thể giúp máy bớt nóng nhưng kết quả cần **test long-run 10–20 phút**; chạy 30 giây đầu chưa đủ.

### 8.2. Cây chẩn đoán tối thiểu

```mermaid
flowchart TD
    A["p95 frame time vượt target"]
    B{"Counters CPU/GPU<br/>hợp lệ?"}
    C["Development Build Profiler<br/>+ platform trace"]
    D{"Main active work cao?"}
    E["Thử giảm một workload CPU"]
    F{"GPU time cao<br/>hoặc GPU wait?"}
    G["Thử giảm render scale/<br/>một GPU effect"]
    H{"Spikes trùng GC/asset load<br/>hoặc memory trend?"}
    I["Memory Profiler A/B/C<br/>+ ownership / OS logs"]
    J["Kiểm VSync/cap, nhiệt, I/O,<br/>network và frame pacing"]
    A --> B
    B -->|"Không rõ"| C
    B -->|"Có"| D
    C --> D
    D -->|"Có"| E
    D -->|"Không"| F
    E --> F
    F -->|"Có"| G
    F -->|"Không"| H
    G --> H
    H -->|"Có"| I
    H -->|"Không"| J
```

**Đây là sơ đồ định hướng, không phải luồng loại trừ tuyệt đối.** Một game có thể **CPU + GPU đều chạm budget** và bộ nhớ đẩy OS vào tình trạng thiếu; sau khi sửa một vấn đề sẽ lộ ra vấn đề tiếp theo.

## 9. Chuẩn bị lab Unity: Scene, Player Settings, thiết bị

### 9.1. Cấu trúc scene và scripts người học tự tạo

```text
Assets/
├── Scenes/
│   ├── Level_01.unity
│   └── Garage.unity
├── Prefabs/
│   ├── CarPreview.prefab       (Addressable key: perf-car-preview)
│   ├── NPC.prefab
│   └── RoadSegment.prefab
├── Scripts/PerformanceLab/
│   ├── PerfWindowMath.cs
│   ├── DevicePerfProbe.cs
│   └── GarageLoadCycleProbe.cs
└── Tests/EditMode/
    └── PerfWindowMathTests.cs

Level_01 hierarchy:
├── PlayerCar + Rigidbody
├── Road + Terrain
├── NPCs
├── Main Camera
├── HUD
└── PerformanceLab (DevicePerfProbe)
```

Đây là **hướng dẫn để người học tạo** các tệp trong dự án Unity riêng. Trong lượt soạn bài này, worker **chỉ ghi đúng tệp Markdown bài học và field status của YAML được giao**, không tạo các scripts thật.

### 9.2. Cài công cụ

1. Mở **Window > Analysis > Profiler**. Chuẩn bị CPU Usage (Timeline), Rendering, Memory và GPU Usage module **nếu thiết bị/graphics API hỗ trợ**.
2. Cài **Memory Profiler** qua Package Manager khi muốn snapshot/diff retained objects; lưu snapshots kèm buildId/scene/device.
3. Nếu sử dụng **Addressables**, cài package phù hợp Editor và tạo một Prefab có address `perf-car-preview`.
4. Trong **Player Settings** kiểm **IL2CPP/ARM64**, Graphics API, **Frame Timing Stats** (cho `FrameTimingManager`) nếu nền tảng hỗ trợ, target refresh/cap, Quality/URP settings. Đừng thay các cờ này giữa các run A/B.
5. Build **Development Player** để attach Profiler, đồng thời tạo một **Release Player** từ cùng source/quality để kiểm trải nghiệm không có overhead profiler. Ghi **build IDs riêng** cho cả hai loại.
6. Trên Android, dùng thiết bị qua USB/ADB để đọc log và kiểm nhiệt/OS memory; trên iOS, dùng Xcode Devices/Instruments. **Giữ permissions/privacy** tương ứng SDK và quy trình QA.
7. Bật `Deep Profile` **chỉ** khi đã tìm một nghi vấn scripting nhỏ cần phân tích thêm, không dùng nó làm baseline.
8. Tắt mọi test overlay/UI không phải một phần workload tiêu chuẩn hoặc giữ chúng **giống hệt** giữa các runs.

### 9.3. Một kịch bản có thể lặp

Đặt camera theo một spline/lộ trình cố định **120 giây**:
- **0–20s:** warmup; không tính vào p95 gameplay ổn định.
- **20–80s:** đoạn đường đông NPC/đối tượng; lấy mẫu **Window-A**.
- **80–110s:** đoạn có bóng/particle/địa hình nặng; lấy mẫu **Window-B**.
- **110–120s:** chuyển vào Garage, ghi mốc loading; **không trộn** hitch scene transition với steady-state Window-A/B.
- **Sau đó:** test Garage mở/đóng 30 vòng để đo retention **riêng**, không gộp vào distribution gameplay ban đầu.

Tốt nhất dùng fixed seed, input automation hoặc replay. Nếu không thể lặp đường đi chính xác, ghi **camera path/scene trigger** và tăng số lượt đo; không nói đây là A/B định lượng hoàn toàn kiểm soát.

## 10. Code 1 — `PerfWindowMath.cs`: tính phân vị đúng và có thể test

Không nên dồn mọi logic tính toán vào `MonoBehaviour.Update`. Tách một lớp thuần số học để kiểm công thức p50/p95/p99, khối lượng mẫu và các giá trị bất thường.

Tạo `Assets/Scripts/PerformanceLab/PerfWindowMath.cs`:

```csharp
using System;

public static class PerfWindowMath
{
    // Input must be sorted ascending, count > 0.
    // Nearest-rank: rank = ceil(count * p), 1-based.
    public static float NearestRank(
        float[] sorted, int count, float probability)
    {
        if (sorted == null || count < 1 ||
            count > sorted.Length ||
            float.IsNaN(probability) ||
            probability <= 0f || probability > 1f)
            throw new ArgumentOutOfRangeException();

        int index = Math.Max(0,
            Math.Min(count - 1,
                (int)Math.Ceiling(count * probability) - 1));

        return sorted[index];
    }

    public static double PercentReduced(
        double baselineMs, double currentMs)
    {
        if (double.IsNaN(baselineMs) ||
            double.IsInfinity(baselineMs) ||
            double.IsNaN(currentMs) ||
            double.IsInfinity(currentMs) ||
            baselineMs <= 0d || currentMs < 0d)
            throw new ArgumentOutOfRangeException();

        return 100d * (baselineMs - currentMs) / baselineMs;
    }

    public static double BudgetMs(double targetFps)
    {
        if (targetFps <= 0d || double.IsNaN(targetFps) ||
            double.IsInfinity(targetFps))
            throw new ArgumentOutOfRangeException(
                nameof(targetFps));

        return 1000d / targetFps;
    }

    public static bool IsFiniteSample(float value)
    {
        return value >= 0f &&
               !float.IsNaN(value) &&
               !float.IsInfinity(value);
    }
}
```

### 10.1. Định nghĩa mẫu phân vị và ngưỡng

Mã dùng **nearest-rank**: với 100 mẫu đã sort, p95 là giá trị ở **vị trí 95 (1-based)**. Các dashboard dùng **linear interpolation, HDR histogram hoặc TDigest** có thể cho p95 hơi khác; hãy ghi **phương pháp** thay vì so trực tiếp số từ hai thuật toán.

- Không tính median của p95 cửa sổ thành **global p95 của mọi frames**.
- Khi có frame `NaN/Infinity` phải **loại khỏi thống kê nhưng đếm/lưu dấu lỗi dữ liệu**; không giả vờ nó là 0 ms.
- `PercentReduced` tính **% giảm thời lượng**, không có nghĩa trực tiếp % FPS tăng.
- Một p99 ở cửa sổ **20 frames** có ý nghĩa thống kê hạn chế; report số mẫu và chạy nhiều lượt.

## 11. Code 2 — `DevicePerfProbe.cs`: lấy mẫu trên Player

Script này tạo buffer cố định cho **frame elapsed** (không cấp phát array mỗi frame), dùng `ProfilerRecorder` cho một số CPU/memory counters khi có hỗ trợ, thử lấy **GPU Frame Timing** ở thời điểm kết thúc cửa sổ và chỉ log trong Editor/Development Build. Trong Release có thể giữ bộ lấy mẫu và nối vào adapter telemetry đã rà soát quyền riêng tư; **không tự động gửi dữ liệu mạng**.

Tạo `Assets/Scripts/PerformanceLab/DevicePerfProbe.cs`:

```csharp
using System;
using Unity.Profiling;
using UnityEngine;

public sealed class DevicePerfProbe : MonoBehaviour
{
    [Header("Measurement")]
    [SerializeField, Min(5f)]
    private float windowSeconds = 30f;
    [SerializeField] private string sceneId = "Level_01";

    private const int Capacity = 4096;
    private readonly float[] framesMs = new float[Capacity];
    private readonly float[] sortedMs = new float[Capacity];
    private readonly FrameTiming[] gpuTiming = new FrameTiming[1];

    private ProfilerRecorder mainThreadNs;
    private ProfilerRecorder renderThreadNs;
    private ProfilerRecorder gcUsedBytes;
    private ProfilerRecorder gcAllocatedInFrameBytes;
    private ProfilerRecorder systemUsedBytes;

    private int frameCount;
    private int windowId;
    private int ignoreFrames;
    private bool paused;
    private bool focused = true;
    private double windowStarted;
    private double nextWindowEnd;

    private void OnEnable()
    {
        windowStarted = Time.realtimeSinceStartupAsDouble;
        nextWindowEnd = windowStarted + windowSeconds;
        frameCount = 0;
        ignoreFrames = 3;

        mainThreadNs = ProfilerRecorder.StartNew(
            ProfilerCategory.Internal, "Main Thread", 15);
        renderThreadNs = ProfilerRecorder.StartNew(
            ProfilerCategory.Internal, "Render Thread", 15);

        gcUsedBytes = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "GC Used Memory", 15);
        gcAllocatedInFrameBytes = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "GC Allocated In Frame", 15);
        systemUsedBytes = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "System Used Memory", 15);
    }

    private void Update()
    {
        if (paused || !focused)
            return;

        if (ignoreFrames > 0)
        {
            ignoreFrames--;
            return;
        }

        float ms = Time.unscaledDeltaTime * 1000f;
        if (PerfWindowMath.IsFiniteSample(ms) &&
            frameCount < Capacity)
            framesMs[frameCount++] = ms;

        if (Time.realtimeSinceStartupAsDouble >= nextWindowEnd ||
            frameCount >= Capacity)
            FinishWindow();
    }

    private void LateUpdate()
    {
        if (!paused && focused)
        {
            // Requires Frame Timing Stats / supported backend.
            // No guarantee of GPU results on every device.
            FrameTimingManager.CaptureFrameTimings();
        }
    }

    private void FinishWindow()
    {
        double seconds =
            Time.realtimeSinceStartupAsDouble - windowStarted;
        int count = frameCount;

        if (count >= 30)
        {
            Array.Copy(framesMs, sortedMs, count);
            Array.Sort(sortedMs, 0, count);

            float p50 = PerfWindowMath.NearestRank(
                sortedMs, count, 0.50f);
            float p95 = PerfWindowMath.NearestRank(
                sortedMs, count, 0.95f);
            float p99 = PerfWindowMath.NearestRank(
                sortedMs, count, 0.99f);

            // ProfilerRecorder timestamps/durations are
            // not necessarily aligned with window p95.
            double mainMs = RecorderTimeMs(mainThreadNs);
            double renderMs = RecorderTimeMs(renderThreadNs);
            long gcUsed = RecorderBytes(gcUsedBytes);
            long gcAlloc = RecorderBytes(gcAllocatedInFrameBytes);
            long systemUsed = RecorderBytes(systemUsedBytes);

            // Latest frame timing can be delayed/unsupported,
            // so print it separately as one available sample.
            double gpuMs = -1d;
            uint valid = FrameTimingManager.GetLatestTimings(
                1u, gpuTiming);
            if (valid > 0 &&
                gpuTiming[0].gpuFrameTime > 0d)
                gpuMs = gpuTiming[0].gpuFrameTime;

#if UNITY_EDITOR || DEVELOPMENT_BUILD
            Debug.Log(
                "PERF_WINDOW scene=" + sceneId +
                " id=" + windowId +
                " samples=" + count +
                " elapsedSec=" + seconds.ToString("F1") +
                " frameP50Ms=" + p50.ToString("F2") +
                " frameP95Ms=" + p95.ToString("F2") +
                " frameP99Ms=" + p99.ToString("F2") +
                " lastMainMs=" + mainMs.ToString("F2") +
                " lastRenderMs=" + renderMs.ToString("F2") +
                " latestGpuMs=" + gpuMs.ToString("F2") +
                " gcUsedBytes=" + gcUsed +
                " lastGcAllocBytes=" + gcAlloc +
                " systemUsedCounterBytes=" + systemUsed);
#endif
            windowId++;
        }

        frameCount = 0;
        windowStarted = Time.realtimeSinceStartupAsDouble;
        nextWindowEnd = windowStarted + windowSeconds;
    }

    private static double RecorderTimeMs(
        ProfilerRecorder recorder)
    {
        if (!recorder.Valid || recorder.LastValue <= 0)
            return -1d;

        // Built-in timing markers report nanoseconds.
        return recorder.LastValue / 1000000d;
    }

    private static long RecorderBytes(ProfilerRecorder recorder)
    {
        return recorder.Valid ? recorder.LastValue : -1L;
    }

    private void OnApplicationPause(bool isPaused)
    {
        paused = isPaused;
        ResetAfterLifecycleChange();
    }

    private void OnApplicationFocus(bool hasFocus)
    {
        focused = hasFocus;
        ResetAfterLifecycleChange();
    }

    private void ResetAfterLifecycleChange()
    {
        frameCount = 0;
        ignoreFrames = 3;
        windowStarted = Time.realtimeSinceStartupAsDouble;
        nextWindowEnd = windowStarted + windowSeconds;
    }

    private void OnDisable()
    {
        if (mainThreadNs.Valid) mainThreadNs.Dispose();
        if (renderThreadNs.Valid) renderThreadNs.Dispose();
        if (gcUsedBytes.Valid) gcUsedBytes.Dispose();
        if (gcAllocatedInFrameBytes.Valid)
            gcAllocatedInFrameBytes.Dispose();
        if (systemUsedBytes.Valid) systemUsedBytes.Dispose();
    }
}
```

### 11.1. Cách hiểu đúng sáu nhóm log của script

| Trường log | Đúng nghĩa | Không chứng minh |
| --- | --- | --- |
| `samples` / `elapsedSec` | Số frame hợp lệ trong một cửa sổ và thời gian thực. | Không phải số user/sessions. |
| `frameP50Ms, frameP95Ms, frameP99Ms` | Phân vị của `Time.unscaledDeltaTime` trong cửa sổ. | Không tách CPU/GPU hoặc VSync. |
| `lastMainMs` | **Một** mẫu cuối của marker Main Thread (nanoseconds→ms). | Không phải p95 main-thread cả cửa sổ. |
| `lastRenderMs` | **Một** mẫu cuối của Render Thread nếu marker có. | Không phải CPU render work thuần nếu có waits. |
| `latestGpuMs` | Mẫu GPU timing **mới nhất được trả**, nếu >0. | Không nhất thiết trùng frame p95; **−1 là unavailable**, không phải 0. |
| `gcUsedBytes/lastGcAllocBytes/systemUsedCounterBytes` | Những counters Unity ProfilerRecorder trả về nếu hợp lệ. | Không phải tổng RAM GPU hoặc OS RSS/PSS; một số counter không sẵn trên target. |

**Quan trọng:** `ProfilerRecorder.Valid` chỉ cho biết recorder handle hợp lệ; muốn xác minh dữ liệu có ý nghĩa phải kiểm **counter name/category**, đơn vị `ProfilerRecorderHandle.GetDescription()` hoặc Profiler window theo Unity version, sample count và giá trị thực. Những tên `"Main Thread"`, `"Render Thread"`, `"GC Allocated In Frame"` có thể **không cùng khả dụng trong mọi Player**. Trường nào `−1` hoặc không hợp lệ thì ghi **unavailable** và thay bằng profiler tương ứng, **không diễn giải là không có chi phí**.

### 11.2. Những giới hạn còn lại của code

- Script log **một lần mỗi cửa sổ**, không spam `Debug.Log` mỗi frame. `Array.Sort` chỉ chạy lúc kết thúc cửa sổ và tạo CPU work có thể tạo **một spike nhỏ ở đó**; cần loại frame instrumentation khi đo thật nghiêm ngặt hoặc chuyển sort ra ngoài gameplay.
- `FrameTimingManager.CaptureFrameTimings` có overhead, data latency/coverage phụ thuộc backend. Code lấy **một GPU sample**, **không được báo đó là p95 GPU**. Muốn GPU distribution, thiết kế bộ thu timestamps theo frame-ID và chống đọc lại sample cũ, hoặc dùng platform GPU trace.
- Buffer 4.096 frame có thể đầy trước 30 giây trên màn 240 Hz; khi đó cửa sổ bị rút ngắn và `elapsedSec` phản ánh điều đó. Không gộp phân vị từ cửa sổ có điều kiện khác nhau.
- Frame đầu sau pause/focus bị bỏ để tránh `deltaTime` lớn do lifecycle, nhưng không che các hitch thực lúc gameplay; khởi động/tải Scene nên có scenario đo **riêng**.
- `Time.unscaledDeltaTime` vẫn bao gồm present/frame pacing/thermal effects; không gọi nó là pure render CPU time.
- Cửa sổ chưa đủ 30 mẫu không xuất report. Production cần schema dữ liệu riêng cho **missingness, recorder invalid, sample count, buildId và device tier**.
- `systemUsedCounterBytes` phải kiểm nghĩa theo Unity Profiler version; để quyết định OOM/OS kill, dùng **OS-native footprint** và Memory Profiler snapshots.
- Trong Release build, `Debug.Log` ở trong conditional được loại bỏ; để thu telemetry tự động phải xây **adapter được kiểm quyền riêng tư và sampling/quota**, chứ không bật upload raw log vô hạn.

### 11.3. Tạo Development Player và đọc kết quả

1. Gắn `DevicePerfProbe` vào GameObject sống qua đoạn gameplay; không lắp hai instance cùng đo một cảnh.
2. Chọn mục tiêu FPS và VSync/Adaptive Performance policy trong Player/Quality settings và lưu manifest. **Đừng đổi target FPS bằng code giữa các cửa sổ đo**.
3. Build Android Development/IL2CPP và chạy trên Device-L. Dùng logcat hoặc Profiler Console tìm `PERF_WINDOW`; ghi buildId và runId thủ công vào report.
4. Chụp CPU Timeline cùng khoảng thời gian và xem marker nào là **work** hay **wait**. Với GPU không trả sample, mở GPU tool riêng thay vì coi `latestGpuMs=-1` là bằng 0.
5. Chạy Release build cấu hình tương đương để xác thực xu hướng p95 mà profiler attach không làm thay đổi quá nhiều; trong Release cần on-screen debug overlay kiểm soát hoặc telemetry aggregate tích hợp được QA.

## 12. Code 3 — `GarageLoadCycleProbe.cs`: kiểm handle/Prefab khi rời màn

Dùng Addressables Prefab để thử memory retention theo vòng mở/đóng. Một lỗi phổ biến: `LoadAssetAsync<GameObject>` xong rồi `Instantiate`, nhưng screen **không giữ load handle trong lifetime instance**, hoặc người dùng bấm Back trong khi load và callback muộn vẫn tạo GameObject sau khi đã rời màn.

Tạo `Assets/Scripts/PerformanceLab/GarageLoadCycleProbe.cs`:

```csharp
using System;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class GarageLoadCycleProbe : MonoBehaviour
{
    [SerializeField] private string carAddress = "perf-car-preview";
    [SerializeField] private Transform previewRoot;

    private AsyncOperationHandle<GameObject> activeHandle;
    private bool active;
    private bool pending;
    private bool opened;
    private int epoch;

    private GameObject instance;

    // Safe to call from a QA button.
    public void OpenGarage()
    {
        if (!isActiveAndEnabled || pending || active)
            return;

        opened = true;
        int requestEpoch = ++epoch;

        try
        {
            var pendingHandle =
                Addressables.LoadAssetAsync<GameObject>(
                    carAddress);

            pending = true;

            // The callback retains its handle until completion.
            pendingHandle.Completed += op =>
                OnLoaded(op, requestEpoch);
        }
        catch (Exception)
        {
            opened = false;
            pending = false;
            Debug.LogWarning("GARAGE_LOAD_START_FAILED");
        }
    }

    private void OnLoaded(
        AsyncOperationHandle<GameObject> handle, int requestEpoch)
    {
        pending = false;

        bool stale = !opened || requestEpoch != epoch;
        if (stale ||
            handle.Status != AsyncOperationStatus.Succeeded ||
            handle.Result == null)
        {
            Addressables.Release(handle);
            // In a lab, record a count of abandoned/failed.
            return;
        }

        try
        {
            Transform parent = previewRoot != null
                ? previewRoot : transform;

            instance = Instantiate(handle.Result, parent);
            activeHandle = handle;
            active = true;

            // Keep the load handle while instance needs it.
        }
        catch (Exception)
        {
            if (instance != null)
                Destroy(instance);

            instance = null;
            Addressables.Release(handle);
            Debug.LogWarning("GARAGE_INSTANTIATE_FAILED");
        }
    }

    public void CloseGarage()
    {
        opened = false;
        epoch++; // Reject stale completions.

        if (instance != null)
        {
            Destroy(instance);
            instance = null;
        }

        if (active)
        {
            Addressables.Release(activeHandle);
            active = false;
        }

        // Pending callback releases its own handle later.
        // Closing UI is NOT cancellation of a network request.
    }

    private void OnDisable()
    {
        CloseGarage();
    }

    private void OnDestroy()
    {
        CloseGarage(); // Idempotent: avoid double-release.
    }

    public bool FullyReleased => !pending && !active;
}
```

### 12.1. Quyền sở hữu trước khi đo memory

| Tình huống | Khi mở | Khi đóng |
| --- | --- | --- |
| `LoadAssetAsync` rồi `Instantiate` | Màn giữ **load handle** trong khi prefab instance còn tồn tại. | `Destroy(instance)` và `Addressables.Release(activeHandle)` **một lần**. |
| `InstantiateAsync` | Handle/instance thuộc Addressables instance operation. | Dùng `Addressables.ReleaseInstance` theo track-handle API, không trộn cách release. |
| Load đang pending | Callback giữ operation handle. | Đánh dấu epoch cũ, callback sau khi xong **không Instantiate và tự Release**. |
| Preview dùng một Texture chung với HUD | Có **hai owners** hoặc shared service quản lý refcount. | Đóng Garage chưa chắc làm Texture biến mất khi HUD còn dùng. |
| Cache bundle trên disk | Có thể đã tải từ phiên trước. | Release RAM/handle **không xóa disk cache**; không xóa cache để sửa memory retention. |

**Quan trọng:** mã này dành cho **một load tại một thời điểm**; `OpenGarage` từ chối khi `pending=true`. Khi load thất bại/callback stale hoàn tất, QA có thể Open lại bằng request epoch mới. Trong sản phẩm cho phép nhiều requests song song, cần **operation records riêng**, không lưu tất cả vào một `activeHandle`.

### 12.2. Lặp lại mà không gây test nhiễu

1. Chạy **A snapshot** ở Lobby sau warmup, ghi `Texture2D`/`Mesh`/`GameObject`/`AssetBundle` counts và memory.
2. Gọi `OpenGarage`, đợi `FullyReleased=false` chuyển sang **active** theo trạng thái hoặc thấy Preview xuất hiện; chụp **B snapshot**.
3. Gọi `CloseGarage`, đợi **`FullyReleased=true`** (nếu còn pending thì đợi callback) và ít nhất vài frames cho `Destroy` deferred; chụp **C snapshot**.
4. Lặp 20–30 vòng trong điều kiện giống nhau. Chụp C1/C10/C20/C30; **đừng chụp ngay ở cùng frame đã gọi Destroy**.
5. So **Memory Profiler native object reference chains** và Addressables handles nếu memory tăng. `GC Used`, `System Used` và snapshot object count dùng để **gợi ý**, không thay việc xác định owner.
6. Thử race: bấm Back **trước khi tải xong**, chặn callback muộn; bảo đảm không có CarPreview tồn tại ngoài Garage. Đo tải ngoài mạng thì cần phân biệt **asset download latency** với retained live asset.

**Đừng force `GC.Collect` hoặc `Resources.UnloadUnusedAssets` mỗi lần đóng màn** rồi kết luận không leak; chúng thay điều kiện của thí nghiệm và có thể tạo hitch. Nếu muốn một ca “aggressive cleanup”, chạy **riêng**, có report rõ và vẫn tìm owner handle còn giữ.

## 13. NUnit tests cho phép đo, không giả làm Device QA

Đặt `Assets/Tests/EditMode/PerfWindowMathTests.cs`:

```csharp
using NUnit.Framework;

public sealed class PerfWindowMathTests
{
    private const double Eps = 0.000001;

    [Test]
    public void FrameBudgets_AreCorrect()
    {
        Assert.AreEqual(16.6666666667,
            PerfWindowMath.BudgetMs(60), Eps);
        Assert.AreEqual(33.3333333333,
            PerfWindowMath.BudgetMs(30), Eps);
    }

    [Test]
    public void NearestRank_IsCorrectOnTenSamples()
    {
        float[] values = {
            10f, 11f, 12f, 13f, 14f,
            15f, 16f, 17f, 18f, 40f
        };

        Assert.AreEqual(14f,
            PerfWindowMath.NearestRank(
                values, values.Length, 0.5f));
        Assert.AreEqual(40f,
            PerfWindowMath.NearestRank(
                values, values.Length, 0.95f));
        Assert.AreEqual(40f,
            PerfWindowMath.NearestRank(
                values, values.Length, 0.99f));
    }

    [Test]
    public void PercentReduced_IsTimeNotFps()
    {
        Assert.AreEqual(28.5714285714,
            PerfWindowMath.PercentReduced(28, 20), Eps);
    }

    [Test]
    public void InvalidInputs_AreRejected()
    {
        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => PerfWindowMath.BudgetMs(0));

        Assert.Throws<System.ArgumentOutOfRangeException>(
            () => PerfWindowMath.NearestRank(
                new[] { 10f, 20f }, 2, 0f));

        Assert.IsFalse(
            PerfWindowMath.IsFiniteSample(float.NaN));
        Assert.IsFalse(
            PerfWindowMath.IsFiniteSample(float.PositiveInfinity));
    }
}
```

**Giới hạn:** NUnit trên xác minh **phép tính** và điều kiện đầu vào của sampler, nhưng **không chạy GPU, không kiểm physics main thread, không chứng minh Addressables đã Release thật, không đo RAM trên Android/iOS**. Bằng chứng nghiệm thu bắt buộc vẫn là Player/Profiler/OS tools theo ma trận ở các phần sau.

## 14. Đọc báo cáo mẫu và quyết định đúng nút thắt

**Toàn bộ số ở mục này là dữ liệu tình huống do bài tạo, chưa đo trên bất kỳ máy thật nào.** Chúng giúp luyện cách đọc báo cáo, phân loại giả thuyết và tính cải thiện. Mỗi bảng giả định **cùng Device-L, cùng Player/Scene, cùng đường đi, render quality và nhiệt trạng thái tương đương**, ngoại trừ can thiệp được ghi rõ.

### 14.1. Tình huống A — CPU đang giới hạn cảnh NPC

| Điều kiện | Frame p50 | Frame p95 | Frame p99 | CPU Main **active work p95** | GPU frame p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A0 — 25 NPC logic update hằng frame** | 20,5 ms | **28,0 ms** | 48,0 ms | **24,5 ms** | 10,2 ms |
| **A1 — giảm tần suất perception đã kiểm gameplay** | 16,8 ms | **18,0 ms** | 33,0 ms | **13,2 ms** | 10,3 ms |

Tỷ lệ giảm p95 frame: `(28−18)/28×100%≈35,7%`.

**Diễn giải hợp lý:** CPU active work giảm 11,3 ms, GPU tương đương, p95 frame giảm mạnh, **ủng hộ** giả thuyết CPU perception gây giới hạn ở A0. Tuy vậy cần kiểm AI không bị hỏng, đường đi/replay có còn như trước, và FPS cap/VSync; không kết luận chỉ từ một run.

**Điều sai:** “GPU chỉ 10 ms nên nên giảm texture resolution để tối ưu CPU.” Giảm pixel có thể làm GPU nhẹ hơn nhưng không giải quyết **active scripting work**.

### 14.2. Tình huống B — GPU pixel/bandwidth đang giới hạn cảnh nhiều VFX

| Điều kiện | Frame p50 | Frame p95 | Frame p99 | CPU Main active work p95 | GPU frame p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **B0 — Render Scale 1.0** | 20,0 ms | **29,4 ms** | 47,0 ms | 8,2 ms | **24,8 ms** |
| **B1 — Render Scale 0.7** | 16,8 ms | **18,6 ms** | 32,0 ms | 8,1 ms | **15,4 ms** |
| **B2 — tắt AI perception nhưng giữ render scale 1.0** | 20,0 ms | **28,8 ms** | 46,0 ms | 5,7 ms | **24,5 ms** |

Tỷ lệ giảm GPU p95 giữa B0→B1: `(24,8−15,4)/24,8×100%≈37,9%`. Frame p95 giảm `(29,4−18,6)/29,4×100%≈36,7%`.

**Diễn giải hợp lý:** GPU timing giảm rõ khi giảm render scale; CPU active gần không đổi; ngược lại chỉ giảm AI work ít thay đổi frame p95. Có bằng chứng **GPU pixel-dependent work đang góp phần giới hạn**. Bước tiếp theo xem overdraw/shader/post effects trong GPU capture để tìm sửa ít giảm chất lượng hình hơn.

**Điều sai:** “Giảm render scale xuống 0.7 chắc làm mọi GPU pass nhanh gấp đôi.” Pixel count giảm ~51% nhưng shader, shadowmap, geometry, UI, CPU waits và bandwidth không đồng nhất tỷ lệ này.

### 14.3. Tình huống C — RAM/asset retention tăng qua những lần mở Garage

Memory Profiler snapshot ở Lobby sau khi đã thoát Garage và chờ settle:

| Mốc | Total used (ví dụ) | Live CarPreview GameObjects | Retained old Addressables handles | Texture2D instances của gói Garage |
| --- | ---: | ---: | ---: | ---: |
| **C1** — sau 1 vòng | 410 MiB | 0 | 1 | 8 |
| **C10** — sau 10 vòng | 416 MiB | 0 | 10 | 8 |
| **C20** — sau 20 vòng | 417 MiB | 0 | 20 | 8 |
| **C30** — sau 30 vòng | 418 MiB | 0 | 30 | 8 |
| **C30-fixed** — sửa owner, chạy lại cùng 30 vòng | 415 MiB | 0 | **0** | 8 |

**Đây là minh họa có chủ đích cho một lỗi giữ handle**, không phải mặc định của `GarageLoadCycleProbe` đúng ở mục 12. Một bản code **sai** có thể Destroy instance nhưng quên `Addressables.Release`; số handles tăng mỗi vòng dù **cùng một Prefab/bundle và các Texture2D vẫn được tái sử dụng**. Số Texture2D không bắt buộc tăng theo số lần lấy thêm handle của cùng key. Bản **đúng** được kỳ vọng handles thuộc Garage về 0 sau mỗi lần Close; tổng used memory có thể không quay chính xác về 410 MiB vì allocator/cache và các hệ khác.

**Dù tổng used memory gần plateau, 30 handles bị giữ vẫn là lỗi quản lý lifetime.** Nếu mỗi vòng còn sinh material instance, RenderTexture hoặc tải phiên bản texture khác mà không release, memory có thể tăng mạnh hơn; phải xác nhận loại object và reference chain thực, không gán mọi thay đổi bộ nhớ cho handles. Muốn kết luận leak phải chắc rằng run đủ thời gian, thermal/memory conditions tương đương và không có streaming khác chạy song song.

### 14.4. Bảng kết luận hỗn hợp

| Scenario | Bằng chứng mạnh nhất | Quyết định đúng | Không làm |
| --- | --- | --- | --- |
| A | Main active work giảm → p95 elapsed giảm, GPU gần không đổi | Tối ưu script/AI frequency có regression tests. | Tắt GPU shadows chỉ vì FPS thấp. |
| B | Render Scale giảm → GPU ms và p95 giảm | Profile fragment/overdraw/shadow/post và tối ưu có chọn lọc. | Quy mọi chi phí cho CPU vì main thread có `WaitForPresent`. |
| C | Handles/Texture refs tăng theo lượt Close | Tìm đúng owner và Release handle, test race, diff snapshots. | Xóa disk cache và coi đã sửa RAM leak. |

## 15. Quy trình kiểm chứng fix và tránh kết quả dương tính giả

Một optimization chỉ được **accepted** nếu thỏa cả ba lớp: **đúng nguyên nhân — hiệu quả đo được — gameplay không suy giảm**.

### 15.1. Mẫu báo cáo một giả thuyết

```yaml
hypothesisId: H-GPU-02
symptom: "Level_01 / Device-L p95 frame time > 25 ms"
baselineBuild: android-ci-0281
candidateBuild: android-ci-0282
device: "Device-L test unit"
baselineScene: Level_01
experiment:
  onlyIntendedChange: "URP Render Scale 1.0 -> 0.7"
  durationSeconds: 60
  warmupSeconds: 20
  runsPerVariant: 3
metrics:
  frameP95BeforeMs: 29.4
  frameP95AfterMs: 18.6
  gpuP95BeforeMs: 24.8
  gpuP95AfterMs: 15.4
  cpuActiveP95BeforeMs: 8.2
  cpuActiveP95AfterMs: 8.1
  gpuTimingSupported: true
validation:
  visualQualityAccepted: false
  thermalConditionsComparable: true
  rendererAndGameStateComparable: true
conclusion: "GPU pixel cost supported; scale 0.7 is diagnostic, not accepted final fix"
```

**Ý nghĩa quan trọng:** giả thuyết được hỗ trợ nhưng **bản fix chưa PASS** vì chất lượng hình ảnh không được chấp nhận. Phải tìm một optimization có lựa chọn: giảm overdraw, shader/material, shadow distance hoặc post-process phù hợp, rồi đo lại.

### 15.2. Tách “thiết bị khác” khỏi “build khác”

- So **cùng Device-L** trước/sau trong điều kiện tương đương để kiểm regression, tránh đổi cả model điện thoại và code.
- So **Device-L / Device-H** cho scope sản phẩm, nhưng không trộn thành một p95 toàn cục không có device mix.
- Giữ **render resolution**, **screen refresh**, **targetFrameRate**, **Quality/URP asset**, **graphics API**, **save state/scene** như nhau.
- Khi thay logic/physics, kiểm **số NPC, entity lifetime, spawn path và camera replay** có còn nhất quán.
- Đối với networked game, khống chế **server tick, network latency, player count**; hiệu năng frame có thể dao động do sync workloads.

### 15.3. Lặp đo và không tự tạo regression

- Làm **3–5 lượt** baseline và candidate, báo kết quả theo từng lượt và **median run-level p95**, cùng range/variance; không gọi median run p95 là global frame p95.
- Nếu p95 chỉ giảm 0,3 ms trong khi run-to-run variation ±2 ms, **chưa đủ bằng chứng**. Thu thêm run hoặc khép chặt điều kiện.
- Cân bằng thứ tự A/B (A→B→B→A khi có thể) để giảm thermal/order bias; cho máy **cool down** hoặc ghi thermal state.
- Thử **gameplay correctness**, visual parity, QA lưu tiến độ, AI, collider, UI; “tăng FPS bằng cách bỏ enemy update” có thể không được chấp nhận.
- Cần đo **battery, power và thermal** với mobile long run; một tối ưu FPS ngắn hạn có thể đẩy thermal throttling muộn hơn mà chưa được phát hiện.
- Với XR, kiểm **app frame rate, reprojection/dropped frames và motion-to-photon**, không chỉ Unity FPS.

## 16. Ma trận kiểm thử chấp nhận end-to-end

Tất cả ca dưới đây là **test thiết kế cho người học**. Chưa có PASS thật cho tới khi chạy trong dự án và lưu bằng chứng.

| ID | Tình huống | Kỳ vọng / bằng chứng |
| --- | --- | --- |
| **P01** | Một Scene chạy trong Editor và Player Device-L. | Báo số của Player riêng; không xem Editor FPS là Device-L. |
| **P02** | Baseline 60 FPS. | Budget 16,67 ms, cap/refresh/vSync được ghi rõ. |
| **P03** | Baseline 30 FPS. | Budget 33,33 ms; không gộp p95 với run 60 FPS. |
| **P04** | Chạy sau cold start. | Warmup được đánh dấu và tách khỏi steady-state. |
| **P05** | Background/resume giữa đo. | Bỏ/đánh dấu lifecycle frames; không coi frame dài là GPU cost. |
| **P06** | Main Thread counter hợp lệ. | Đơn vị nanoseconds→ms được kiểm, có marker trace. |
| **P07** | Render Thread counter không khả dụng. | Ghi unavailable, dùng Profiler Timeline/GPU tool khác. |
| **P08** | GPU timing có giá trị 0/không hỗ trợ. | Ghi unknown, không báo GPU cost bằng 0. |
| **P09** | FPS cap = 30 trong khi CPU/GPU đều nhẹ. | Nhận diện pacing/cap, không gọi CPU/GPU-bound vội. |
| **P10** | Main Thread có `WaitForPresent` cao. | Tách wait khỏi active CPU work, đối chiếu GPU/present. |
| **P11** | Thử giảm AI work trong cùng cảnh. | CPU active/tổng frame thay đổi có quan hệ rõ, gameplay được xác minh. |
| **P12** | Thử Render Scale 1.0→0.7. | Theo dõi GPU/frame p95/quality, không suy giảm GPU ms = pixel ratio. |
| **P13** | Tắt một fullscreen VFX/shader pass. | GPU capture xác nhận pass/overdraw giảm; kiểm hình ảnh. |
| **P14** | Giảm shadow casters. | GPU & CPU culling/pass thay đổi, không diễn giải đơn nhân sai. |
| **P15** | Tắt hết renderers/NPC đồng thời. | Ghi “confounded test”, không dùng để cô lập GPU/CPU. |
| **P16** | Tạo 60s Timeline với GC spike. | Xem GC Alloc/callsite/GC.Collect và frame time cùng khoảng. |
| **P17** | Mở Garage lần đầu rồi đóng. | Owner handles về 0; snapshot B vs C có giải thích. |
| **P18** | Lặp Garage 30 lần. | Snapshots C1/C10/C20/C30; không tăng retained assets theo lần. |
| **P19** | Back khi Prefab đang tải. | Callback muộn không Instantiate, Release handle đúng một lần. |
| **P20** | `Destroy(instance)` nhưng cố tình thiếu `Release` trong sandbox. | Memory Profiler/Addressables Profiler xác nhận handle tăng; sửa và chứng minh. |
| **P21** | `GC Used` giảm nhưng native memory tăng. | Không tuyên bố RAM đã giải phóng; tìm Texture/Mesh/RT references. |
| **P22** | `Total Reserved` cao nhưng used/refs plateau. | Không kết luận leak chỉ dựa reserved. |
| **P23** | Cần dọn disk cache Addressables. | Tách cache disk với loaded bundles/handles/RAM. |
| **P24** | Android app bị low-memory kill. | Đối chiếu OS memory/LMK logs, không chờ managed exception. |
| **P25** | GPU-bound khi FPS cap đang kích hoạt. | Chạy GPU trace/giảm GPU work; không yêu cầu FPS tăng mới ghi nhận work giảm. |
| **P26** | GPU frame time không khớp frame elapsed hiện tại. | Chấp nhận frame pipeline latency và sample timestamps khác. |
| **P27** | Perf sampler chạy 120s. | Mỗi window có count/elapsed, không allocate mỗi frame hoặc spam log. |
| **P28** | Có 100+ NPC và profiler attached. | Kiểm overhead recorder/deep profile riêng trước khi dùng làm số benchmark Release. |
| **P29** | Máy nóng sau 15 phút. | So early/late windows, thermal/power và target frame pacing. |
| **P30** | Candidate tối ưu FPS nhưng hỏng NPC gameplay/visual. | Đánh fail release gate dù p95 cải thiện. |
| **P31** | So Device-L và Device-H. | Có phân nhóm device tier, không gộp để che hồi quy trên máy yếu. |
| **P32** | Scene streaming gắn nhiều MeshCollider. | CPU physics/collider cooking và memory native được profile. |
| **P33** | So cold/warm Addressables loading. | Ghi cache state/operation IDs, tách loading hitch khỏi gameplay steady-state. |
| **P34** | Thay Unity/URP version giữa baseline/candidate. | Coi là thay đổi môi trường lớn, không ghi “tối ưu duy nhất một biến”. |
| **P35** | QA chuẩn bị phát hành. | Có manifest, captures, snapshots, A/B log, issue owner, threshold và kết luận. |

### 16.1. Những artifact phải có trong một báo cáo PASS

| Artifact | Tại sao bắt buộc |
| --- | --- |
| Build manifest/Player Settings, commit, package versions | Đảm bảo có thể xây lại cùng Player. |
| Device matrix/OS/API, thermal/power, target cap | Tách kỹ thuật và điều kiện phần cứng. |
| Frame-time windows p50/p95/p99 + counts | Nhìn mức điển hình và tail spikes, có mẫu số. |
| CPU Timeline/Hierarchy capture | Tách active work khỏi waits, xác định callsites. |
| GPU timing hoặc platform capture, kèm coverage | Không gán “GPU-bound” khi thiếu GPU evidence. |
| Memory snapshots A/B/C và reference chains | Phân biệt cache, allocator với owner retention. |
| One-variable A/B record và gameplay QA | Kết luận can thiệp tạo hiệu quả thực, không phá tính năng. |
| Kết luận có confidence và unresolved questions | Tránh báo “đã sửa” khi chỉ giảm một symptom. |

## 17. Troubleshooting: “FPS thấp” chưa phải tên lỗi

| Triệu chứng | Nguyên nhân cần cân nhắc | Hành động có bằng chứng |
| --- | --- | --- |
| Editor 120 FPS, Android 25 FPS. | GPU/mobile bandwidth, CPU architecture, thermals, resolution, API differences. | Profile Player Android + device tier, không so Editor trực tiếp. |
| CPU Profiler thấy Main Thread 27 ms nhưng scripting chỉ 6 ms. | Wait/present/graphics sync, physics jobs/waits. | Timeline self vs total, GPU/present counter. |
| Không có GPU chart trên Android. | Backend/GPU timing unsupported hoặc Frame Timing Stats chưa bật. | Kiểm project settings, dùng AGI/Perfetto/capture phù hợp. |
| GPU value trong log bằng −1. | Không có sample hợp lệ từ FrameTimingManager. | Ghi unavailable; không điền 0 vào bảng. |
| FPS đứng chính xác ở 30 dù frame CPU/GPU nhẹ. | Target frame rate/VSync/refresh policy đang cap. | Kiểm targetFrameRate, vSync và platform frame pacing. |
| GPU ms giảm nhưng FPS không tăng. | CPU/cap/VSync vẫn giới hạn hoặc GPU work không phải critical path. | So CPU/GPU active/present và uncap trong test an toàn. |
| Giảm số NPC thì FPS tăng nhưng chưa biết vì sao. | CPU scripts, render submission, GPU overdraw, physics đều đổi. | Thử isolate CPU logic với render gần bất biến. |
| Hình bị giật sau khi load asset. | Shader compilation, disk IO, texture upload, GC hoặc async completion on main. | Timeline đúng load window, asset/network markers, GPU upload. |
| GC Alloc mỗi frame tăng. | String concatenation, LINQ, closures, new arrays/objects trong Update. | Profiler allocation callsites, test pool/cache. |
| Gọi GC.Collect làm RAM giảm, p99 xấu hơn. | Forced GC tạo hitches, không sửa owner/root cause. | Loại allocations và kiểm heap lifecycle. |
| Addressables bundle vẫn trong disk cache khi đóng Garage. | Cache phục vụ tải lần sau, không phải RAM leak. | Kiểm live refcounts và Memory Profiler. |
| GameObject đã Destroy nhưng Texture2D còn. | Shared asset/pool/owner khác, release chưa đúng; native allocator. | Memory reference chains, Addressables Profiler. |
| Total Reserved Memory không giảm. | Allocator giữ capacity và reserved blocks. | So used/retained objects/OS footprint qua nhiều vòng. |
| RAM tăng sau 1 lần load rồi đứng yên. | Warm cache hoặc shader/texture initialization. | So C1/C10/C20/C30 thay vì một mẫu. |
| RAM tăng mỗi vòng mở Garage. | Unreleased handles/event listeners/pools hoặc dependency owner. | Truy chain, sửa ownership, race tests. |
| App thoát trên máy RAM thấp không có C# exception. | OS LMK/jetsam, native crash/driver, thermal kill. | Android/iOS OS logs, native diagnostics và memory counters. |
| p95 tốt nhưng p99 rất cao. | GC, scene load, shader warmup, I/O hoặc rare sync stalls. | Zoom spikes trong Profiler Timeline, marker/breadcrumb correlation. |
| Bật profiler làm FPS xấu. | Development/Deep Profiling/logging overhead. | Tách diagnostic run và Release confirmation. |
| FrameTimingManager báo GPU time lớn hơn frame elapsed. | Asynchronous timing/pipelining, samples khác frame/clock. | Đừng cộng/sánh frame mismatch, dùng capture có frame IDs. |
| Chất lượng hình xuống sau tối ưu GPU. | Render Scale giảm, shadows/post mất. | Chạy visual QA và thử fix ít xâm lấn. |
| Performance chỉ xấu sau 10 phút. | Thermal throttling, leak/caches, battery policy. | So long-run early/late + OS power/thermal. |
| UI Profiler tăng sau mỗi cập nhật text. | Canvas rebuild/layout dirty chain hoặc alloc trong UI. | Split static/dynamic canvases, cache strings, Timeline. |
| Physics chậm khi qua vùng streaming. | MeshCollider cooking/unload và rigidbody reactivation. | Profiler Physics + memory/chunk lifecycle. |
| GPU shadow pass lớn trên một API riêng. | Shader/backend, cascades/resolution, tile memory. | GPU capture trên chính API/device đó, không chỉ Editor. |

### 17.1. Thứ tự debug ngắn nhất để tránh mất công

**Build/device đúng → frame budget và cap → p95/p99 → CPU active vs waits → GPU timing/capture → GC/asset loading/Memory snapshots → một biến A/B → gameplay regression → Player Release xác nhận.**

Nếu chưa xác nhận được counter hoặc hoàn cảnh đo, ghi **“chưa đủ bằng chứng”** và chọn công cụ khác; đừng bù lỗ hổng dữ liệu bằng phỏng đoán.

## 18. Bài tập tự kiểm tra

Các bài dưới đây **độc lập**, số liệu là giả định của lab. Tự tính trước khi mở phần đối chiếu.

### Bài 1 — Frame budget

Game nhắm **60 FPS** trên Android 60 Hz. Mỗi frame có budget bao nhiêu ms? Nếu đổi sang mục tiêu **30 FPS**, budget mới là bao nhiêu?

### Bài 2 — Không cộng CPU và GPU

CPU active work 10 ms, GPU frame time 14 ms và frame elapsed 17 ms. Có nên nói frame cần **10+14=24 ms** nên counter sai? Giải thích.

### Bài 3 — Cải thiện p95

Bản cũ p95 frame time **28 ms**, bản mới **20 ms**. Tính % giảm frame time và giải thích vì sao không gọi ngay là “FPS tăng cùng tỷ lệ”.

### Bài 4 — CPU hay GPU?

Trong cùng cảnh, CPU active main thread **24 ms**, GPU **9 ms**, frame p95 **27 ms**. Giảm tần suất AI làm main thread còn **13 ms** và frame p95 còn **18 ms**, GPU không đổi. Giả thuyết nào được hỗ trợ?

### Bài 5 — Render scale

Render scale giảm từ 1.0 xuống 0.7. Tỷ lệ số pixel lý thuyết của passes theo render scale còn bao nhiêu? Có bảo đảm GPU ms giảm đúng tỷ lệ không?

### Bài 6 — Cap FPS

Một build luôn 30 FPS, CPU active = 7 ms, GPU time = 10 ms. Có được kết luận CPU/GPU không thể chạy 60 FPS không? Cần kiểm gì?

### Bài 7 — GPU counter thiếu

`FrameTimingManager.GetLatestTimings` trả **0 mẫu**, code xuất `latestGpuMs=-1`. Có được ghi GPU time là 0 ms để tính nút thắt không?

### Bài 8 — Memory leak hay allocator?

Memory **Total Reserved** tăng một lần từ 500 MiB lên 560 MiB sau load đầu, sau 20 lần đóng/mở vẫn quanh 560 MiB; Addressables handles của Garage về 0. Đây có phải chứng cứ đủ để kết luận leak không?

### Bài 9 — Lỗi giữ handle

Mỗi lần vào Garage, code dùng `LoadAssetAsync` và `Instantiate` rồi chỉ `Destroy(instance)`. Sau 30 vòng, `Addressables Profiler` thấy 30 handles còn active. Nêu root-cause candidate và cách fix.

### Bài 10 — Chọn công cụ

Bạn cần chứng minh một Texture2D còn retained sau khi đóng Garage **vì một singleton giữ reference**. Nên dùng FPS counter, GPU capture hay **Memory Profiler reference chain/Addressables Profiler**? Vì sao?

### Bài 11 — p95 vs p99

Trong window có p50=16,7 ms, p95=18 ms, p99=120 ms. Game có thể vẫn gây cảm giác giật không? Nên tìm spike ở đâu?

### Bài 12 — “Fix” làm hỏng game

Giảm shader/post-process làm GPU p95 từ 25→16 ms nhưng toàn bộ hiệu ứng cảnh báo va chạm quan trọng biến mất. Có được nghiệm thu fix không?

### Tự đối chiếu

1. **Bài 1:** `1000/60≈16,67 ms` và `1000/30≈33,33 ms`.
2. **Bài 2:** **Không.** CPU/GPU có thể overlap/pipelined, GPU waits, present/cap; không cộng trực tiếp để tính frame elapsed.
3. **Bài 3:** `(28−20)/28≈28,6%` giảm **p95 frame ms**, không đồng nghĩa FPS trung bình tăng 28,6%.
4. **Bài 4:** **CPU gameplay/AI-bound ở baseline** được ủng hộ bởi active work giảm rõ và elapsed p95 giảm với GPU gần không đổi; vẫn cần kiểm nhiều runs và gameplay.
5. **Bài 5:** `0,7²=0,49`, còn **49% pixel** (giảm 51%); GPU time không bắt buộc giảm tương ứng vì các stage khác.
6. **Bài 6:** **Không.** Kiểm targetFrameRate, VSync/platform frame pacing, display refresh, thermal và workload trước khi kết luận.
7. **Bài 7:** **Không.** `−1` nghĩa **unavailable**, không phải GPU cost 0; dùng GPU Profiler/platform tools.
8. **Bài 8:** **Chưa đủ.** Reserved memory có thể plateau do allocator/caches; cần used/retained objects/OS footprint và reference chain.
9. **Bài 9:** Quên giữ và **Release load handle đúng lifetime**; Destroy instance không tự giảm Addressables load handle. Sửa Destroy + Release đúng một lần, kiểm race/pending.
10. **Bài 10:** **Memory Profiler reference chains** kết hợp Addressables Profiler, vì phải tìm **owner giữ Texture/handle**, không phải chỉ thời gian GPU.
11. **Bài 11:** **Có**; 1% frames tới 120 ms tạo stutter đáng kể. Zoom **CPU/GPU Profiler Timeline, GC, loads, shader warmups và frame events** đúng thời điểm.
12. **Bài 12:** **Không PASS**. Đúng hướng tối ưu GPU nhưng vi phạm gameplay/visual acceptance; cần phương án giữ cảnh báo và profile lại.

## 19. Checklist bàn giao, nguồn tham khảo và kết luận

### 19.1. Checklist khi kết thúc một vòng điều tra

- [ ] Có **build ID/commit, Unity/URP version, Player Settings và Quality level** cho baseline/candidate.
- [ ] Có **thiết bị/OS/graphics API/refresh, độ phân giải, nguồn điện, thermal state** và target FPS.
- [ ] Đã đo **trên Player thật**, tách Editor/Development Profiler/Release Player.
- [ ] Warmup và cold-start/scene-load phases **được phân tách**, không trộn vào steady-state.
- [ ] Có đủ **số mẫu, thời gian cửa sổ, p50/p95/p99** và ít nhất ba runs hợp lệ khi so A/B.
- [ ] Đã xác định VSync/frame pacing/`Application.targetFrameRate` để tránh kết luận sai do FPS cap.
- [ ] Đã đọc CPU **Timeline + Hierarchy**, phân biệt active scripting/physics/render submission với WaitForPresent.
- [ ] GPU time có **nguồn/counter khả dụng**, hoặc đã bổ sung platform GPU capture; không báo 0 khi thiếu.
- [ ] Đã thử một **CPU workload** và một **GPU workload/render scale** có giới hạn thay đổi rõ.
- [ ] Mỗi thí nghiệm có ghi **one intended variable, screenshot, thời gian và hiệu ứng gameplay**.
- [ ] Với memory, đã tách **GC used/reserved, native assets, GPU resources, OS footprint và disk cache**.
- [ ] Đã chụp **Memory Profiler snapshots A/B/C**, ít nhất C1/C10/C20/C30 trong bài retention.
- [ ] Addressables handles/owner được Release đúng lifetime; pending callback không Instantiate sau khi rời màn.
- [ ] Không dùng `GC.Collect`/`Resources.UnloadUnusedAssets` liên tục để che thiếu release.
- [ ] Có test long-run cho **nhiệt, pin, memory pressure và frame pacing** trên thiết bị thấp.
- [ ] Đã kiểm **AI/physics/visuals/UI/audio/save/network gameplay** không suy giảm sau tối ưu.
- [ ] Các số thiếu/không hợp lệ được ghi **unknown**, không bịa giá trị để lấp bảng.
- [ ] Có report so **baseline vs candidate p95, GPU timing, CPU markers, memory refs**, kết luận và mức tin cậy.
- [ ] Đã kiểm chứng lại bằng **Release Player** trước khi gọi tối ưu hoàn tất.
- [ ] Chỉ đánh **PASS** nếu đo lường, chức năng và chuẩn vận hành của nhóm đều đạt.

### 19.2. Tài liệu tham khảo chính thức

- [Unity — Profiler overview](https://docs.unity3d.com/Manual/Profiler.html): công cụ CPU/GPU/Memory/Rendering và cách attach Player.
- [Unity — CPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerCPU.html): Timeline/Hierarchy, marker, active work và waits.
- [Unity — GPU Usage Profiler](https://docs.unity3d.com/Manual/ProfilerGPU.html): GPU workload, giới hạn nền tảng.
- [Unity — ProfilerRecorder API](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerRecorder.html): đọc counter từ Editor/Player.
- [Unity — ProfilerRecorderHandle](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerRecorderHandle.html): kiểm thông tin counter và khả dụng.
- [Unity — FrameTimingManager](https://docs.unity3d.com/ScriptReference/FrameTimingManager.html): `CaptureFrameTimings`, `GetLatestTimings`.
- [Unity — FrameTiming struct](https://docs.unity3d.com/ScriptReference/FrameTiming.html): GPU/CPU frame duration và data fields.
- [Unity — Memory Profiler package](https://docs.unity3d.com/Packages/com.unity.memoryprofiler%401.1/manual/index.html): snapshots và memory diff.
- [Unity — Memory Profiler module](https://docs.unity3d.com/Manual/ProfilerMemory.html): managed/native memory và recorder categories.
- [Unity Addressables — Memory management](https://docs.unity.cn/Packages/com.unity.addressables%402.3/manual/MemoryManagement.html): reference counting, `Release` và bundle dependencies.
- [Unity — Frame Debugger](https://docs.unity3d.com/Manual/FrameDebugger.html): từng pass/draw/render target.
- [Unity — Application.targetFrameRate](https://docs.unity3d.com/ScriptReference/Application-targetFrameRate.html): FPS caps và tương tác với vSync/platform.
- [Unity — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html): thời gian giữa frames không bị `timeScale` tác động.
- [Android Developers — Performance/Memory](https://developer.android.com/topic/performance/memory): process pressure, profiling trên Android.
- [Android GPU Inspector](https://developer.android.com/agi): GPU capture và profiling trên thiết bị Android hỗ trợ.
- [Apple Developer — Xcode performance analysis](https://developer.apple.com/documentation/xcode/analyzing-performance-in-your-shipping-app): công cụ chẩn đoán hiệu năng phiên bản phát hành.

**Tổng kết:** Khi một game Unity chậm trên thiết bị thật, hãy tách **frame elapsed**, **CPU active work**, **GPU execution/present** và **memory ownership/pressure**. CPU, GPU và bộ nhớ có thể cùng xấu nhưng không phải cùng một nguyên nhân; một chart đơn lẻ không xác định được bottleneck. Phép thử đáng tin luôn có **mẫu đo hợp lệ, điều kiện cố định, một can thiệp có kiểm soát và đánh giá chức năng**.

Trong **GAME_UNITY**, thực hành tổng hợp được nghiệm thu khi nhóm đi đủ vòng **Player thiết bị đích → manifest/cap/warmup → p50/p95/p99 → CPU Timeline → GPU capture → Memory Profiler snapshots → thử CPU/GPU/asset lifecycle riêng → so A/B → kiểm gameplay → xác nhận Release Player**. Kết quả cuối cùng không phải “máy tôi chạy mượt”, mà là **một báo cáo cho biết nghẽn ở đâu, bằng chứng nào xác nhận, tối ưu nào được chấp nhận và giới hạn nào còn phải theo dõi**.




