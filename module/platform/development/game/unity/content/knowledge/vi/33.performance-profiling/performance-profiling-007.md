# Đánh giá chi phí của deep profiling và công cụ đo

## Mục tiêu học tập

Một game Unity đang chạy khoảng **60 FPS** trên máy phát triển, nhưng khi bật **Deep Profile**, tốc độ giảm còn 20 FPS. Có phải mã gameplay vừa chậm đi ba lần? Hay công cụ đo đã thay đổi chính đối tượng đang được đo? Một cuộc tối ưu không kiểm soát **chi phí của Profiler** có thể đưa nhóm đến kết luận sai, chẳng hạn giảm số NPC hoặc bỏ hiệu ứng hình ảnh dù bản build thông thường không có nghẽn đó.

Bài thuộc chương **Đo hiệu năng** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject/prefab, hành vi C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo trên **thiết bị đích**. Trọng tâm không chỉ là đọc số mili giây, mà là **chọn mức quan sát đủ chi tiết với tác động nhỏ nhất**, phân biệt nguyên nhân hiệu năng với sai số do đo.

Sau bài học, bạn có thể:

1. Giải thích **observer effect** khi instrument mã C# và thu thập CPU/GPU/Memory profiling.
2. Phân biệt **Profiler thông thường, Deep Profiling, ProfilerMarker, ProfilerRecorder, Call Stacks và Profile Analyzer**.
3. Đọc đúng **CPU Timeline/Hierarchy, main/render thread, GPU, GC Alloc, wait markers** mà không cộng nhầm thời gian lồng nhau.
4. Chọn công cụ thích hợp cho bug **CPU script, GC, GPU overdraw, memory leak, loading hitch hoặc audio DSP**.
5. Thiết lập phép đo lặp lại được trên **Editor, Development Build và bản gần release**.
6. Ước lượng, đo và báo cáo **overhead của Deep Profile** mà không biến số đo ấy thành kết luận về FPS thực.
7. Tạo **custom ProfilerMarker** và **ProfilerRecorder** tối giản trong Unity C#.
8. Thiết kế ma trận kiểm thử, báo cáo trước/sau tối ưu và phân biệt kết quả **đã đo** với số liệu minh họa.

> **Quy tắc lựa chọn:** đo từ rộng đến hẹp: **Player trên thiết bị đích → Profiler thông thường → marker có chủ đích/Call Stacks → Deep Profile trong cửa sổ ngắn**. Deep Profile là công cụ **tìm vị trí tốn chi phí**, không phải chế độ mặc định để công bố FPS sản phẩm.

---

## 1. Hiệu năng quan sát được gồm công việc game và chi phí công cụ

Khi chạy profiler, dữ liệu bạn xem không nhất thiết chỉ bao gồm công việc gameplay. Một mô hình trực giác là:

\[
T_{\mathrm{quan\ sát}}
\approx T_{\mathrm{game}}
+T_{\mathrm{instrument}}
+T_{\mathrm{thu\ thập}}
+T_{\mathrm{tác\ động\ hệ\ thống}}
\]

Trong thực tế các phần **không hoàn toàn cộng độc lập**: instrumentation còn đổi cache, memory layout, scheduling, GC frequency và giới hạn nhiệt độ GPU/CPU. Vì thế công thức là **mô hình tư duy**, không phải cách trừ overhead để lấy chính xác thời gian game “thật”.

~~~mermaid
flowchart TD
    A["Game chạy trên thiết bị"] --> B["Instrument CPU/GPU/Memory"]
    B --> C["Tạo samples và counters"]
    C --> D["Lưu/chuyển dữ liệu tới Profiler"]
    D --> E["Hiển thị Timeline/Hierarchy/Graphs"]
    B --> F["Overhead CPU/Memory,<br/>ảnh hưởng scheduling"]
    D --> F
    F --> G["Có thể đổi FPS và hành vi runtime"]
    E --> H["Phân tích nguyên nhân"]
    G --> H
    H --> I["Xác nhận trong build ít instrumentation"]
~~~

### Hai câu hỏi không được trộn

- **Game chạy chậm trong bản người chơi sử dụng?** Đo bằng **target build phù hợp**, không gắn debugger hay Deep Profile, cùng setting/scene/device thực tế.
- **Mã nào có thể gây ra phần CPU chậm?** Có thể bật **Deep Profile trong một cửa sổ hẹp** để thấy các lời gọi C# con, sau đó trở lại profiling thông thường để xác nhận cải thiện.

Nếu bật Deep Profile rồi thấy `NpcBrain.Think` mất nhiều mili giây, có thể đúng là hàm quan trọng cần xem. Nhưng **thời gian tuyệt đối** của nó đã bao gồm instrumentation và không được sao chép nguyên vào ngân sách frame của bản release.

## 2. Chi phí của từng mức đo

| Mức đo | Dữ liệu thường thu | Chi phí / rủi ro | Vai trò phù hợp |
| --- | --- | --- | --- |
| **Bản gần release, không attach Profiler** | FPS/frame pacing quan sát ngoài, game telemetry tối thiểu, số liệu OS/platform nếu có. | Thấp nhất từ công cụ trong Unity; vẫn chịu OS/driver/overlay. | Xác nhận chất lượng cuối cùng. |
| **Development Build + CPU Profiler thông thường** | Built-in markers, CPU Timeline/Hierarchy, GC Alloc, threads. | Có overhead Development Build, Profiler instrumentation/transport. | Khoanh vùng CPU, lịch jobs, scripting. |
| **Bật Call Stacks cho mẫu được chọn** | Đường gọi tới allocations hoặc synchronization markers. | Tăng dữ liệu/chi phí trên marker được chọn. | Tìm nguồn `GC.Alloc` hoặc `JobHandle.Complete` mà chưa bật Deep. |
| **Custom ProfilerMarker** | Thời gian một vùng code được chỉ định. | Thường ít overhead hơn instrument mọi method; vẫn có phí thu mẫu. | Đo AI, save serialization, inventory update. |
| **Deep Profiling** | Gần như mọi lời gọi managed script được instrument. | **Rất tốn CPU/bộ nhớ**, game có thể chậm hoặc hết bộ nhớ. | Đào sâu call chain của một hệ nhỏ. |
| **GPU Profiler/module** | GPU timings/counters theo mức được platform hỗ trợ. | Query/readback/sync, độ trễ và overhead riêng; không phải mọi API có dữ liệu. | Tìm pixel/shader/render workload. |
| **Frame Debugger / GPU capture** | Các render events/draw calls và render state tại khung. | Có thể dừng/replay frame, làm thay đổi timing; không dùng làm benchmark. | Xem vì sao có overdraw, draw pass dư. |
| **Memory Profiler snapshot** | Đồ thị đối tượng/memory ownership tại một thời điểm. | Snapshot có thể pause, dùng RAM/đĩa lớn. | Chẩn đoán memory leak, asset vẫn bị giữ. |
| **Profile Analyzer** | Thống kê nhiều frame/capture đã thu. | Chi phí xử lý/hiển thị chủ yếu sau capture, cần dữ liệu cùng điều kiện. | So sánh baseline và bản tối ưu, phân phối frame. |

**Từ “tốn” luôn phụ thuộc lượng dữ liệu, scene, hardware, build flags và phiên bản Unity.** Không áp một hệ số như “Deep Profile luôn chậm 10 lần” cho mọi dự án.

Nguồn: [Unity 6 – Deep profiling](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/deep-profiling), [Activating Profiler modules](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/modules-activate).

## 3. Deep Profiling thực sự làm gì?

### 3.1. Profiler thông thường nhìn thấy đến đâu?

Unity Profiler vốn đã có **markers** ở nhiều phần engine và điểm gọi MonoBehaviour, chẳng hạn `PlayerLoop`, `Update.ScriptRunBehaviourUpdate`, `Physics.Simulate`, `GC.Alloc`. Không bật Deep Profile, bạn thường thấy:

~~~text
PlayerLoop
└── Update.ScriptRunBehaviourUpdate
    └── BehaviourUpdate
        └── NpcBrain.Update                   1.2 ms
            ├── Physics.Raycast (nếu instrument)
            └── Game.AI.Decision (custom marker)
~~~

Bạn **có thể không thấy** các helper method nhỏ `SelectTarget`, `EvaluateThreat` hoặc `NormalizeScore` nếu chúng chưa được instrument riêng.

### 3.2. Khi bật Deep Profile

Unity instrument nhiều lời gọi C# trong các script, tạo cây chi tiết hơn:

~~~text
NpcBrain.Update
└── NpcBrain.Decide
    ├── NpcBrain.RefreshTargets
    │   └── NpcBrain.SortByThreat
    ├── NpcBrain.ChooseAction
    └── NpcBrain.IssueMoveCommand
~~~

**Đổi lại:** mỗi lời gọi phải kiểm tra/ghi instrumentation, nên một method rất nhỏ được gọi hàng chục nghìn lần có thể có **overhead tương đối lớn**. Capture nhiều frames còn tạo số lượng mẫu lớn khiến giao diện Profiler chậm, truyền dữ liệu nặng và tăng mức sử dụng bộ nhớ.

Unity cảnh báo Deep Profiling phù hợp hơn với ứng dụng nhỏ, script đơn giản; dự án lớn có thể chạy chậm nghiêm trọng hoặc hết bộ nhớ khi bật. **Tắt nút Record không tự loại bỏ toàn bộ overhead** của code đã được instrument, nhất là ở Player build được tạo với Deep Profiling Support. <escape>Đó là lý do phải so sánh build options, không chỉ nút Recording.</escape>

### 3.3. Hai loại overhead khác nhau khi build Player

1. **Deep Profiling Support** trong Build Profiles làm Unity đưa các phép kiểm tra đầu/cuối lời gọi C# vào Player để có thể thu mẫu chi tiết. **Ngay cả lúc không thực sự thu Deep Profile**, các checks vẫn có overhead.
2. **Khi Deep Profile đang thực sự thu dữ liệu**, hệ thống còn ghi timing/call samples và vận chuyển dữ liệu, thường tốn thêm tài nguyên đáng kể.

Vì vậy phép đo kiểu:

~~~text
A = Development Build không Deep Profiling Support
B = Development Build bật Deep Profiling Support, không Record
C = B đang thu Deep Profile
~~~

mới giúp đặt câu hỏi về **instrumentation support cost** và **recording cost** riêng. Không suy rằng B giống A chỉ vì thanh Profiler chưa bật Record.

Nguồn: [Deep Profiling Support – Build Profiles](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/profiling-applications/build-settings-reference), [EditorUserBuildSettings.buildWithDeepProfilingSupport](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityeditor/editoruserbuildsettings/buildwithdeepprofilingsupport).

## 4. Chọn công cụ từ dấu hiệu ban đầu

~~~text
Game chậm hoặc giật?
├── CPU main thread bận? → CPU Timeline/Hierarchy + markers
│   ├── Nghi GC? → GC.Alloc + Call Stacks → Memory Profiler
│   ├── Nghi method C# nhỏ? → ProfilerMarker → Deep Profile ngắn
│   ├── Nghi jobs đồng bộ? → JobHandle.Complete + worker Timeline
│   └── Nghi loading/IO? → File Access / Loading markers
├── GPU/render thread bận? → GPU profiler → Frame Debugger/GPU capture
├── Chậm dần sau nhiều scene? → Memory snapshots + allocations
├── Âm thanh dropout? → Audio Profiler + DSP CPU/streaming
└── Chỉ chậm trong Editor? → Player build/EditorLoop trước
~~~

| Hiện tượng | Công cụ nên bắt đầu | Không nên bắt đầu bằng |
| --- | --- | --- |
| 200 NPC làm CPU tăng | CPU Usage Timeline, custom AI markers, ProfilerRecorder. | GPU capture không có bằng chứng GPU-bound. |
| Spike mỗi lần mở Inventory | GC.Alloc Call Stacks, UI Profiler, Canvas/Layout markers. | Deep Profile toàn project suốt 30 phút. |
| FPS thấp khi Particle System che màn | GPU/frame timings, Frame Debugger, overdraw. | Kết luận từ số `Update()` methods. |
| Memory tăng khi chuyển scene 10 lần | Memory Profiler snapshots, reference paths, Addressables handles. | Chỉ nhìn FPS tại menu. |
| Gameplay đơ khi Addressables load | CPU Timeline + File Access + Async upload markers. | Bật Deep trước khi biết thread/IO nào nghẽn. |
| Âm thanh giật dù FPS ổn | Audio Profiler, DSP CPU/streaming. | Chỉ đo CPU `PlayerLoop`. |
| Chậm chỉ khi xem Scene/Game view trong Editor | Đo Player riêng; tách `EditorLoop` và `PlayerLoop`. | Gọi đó là bottleneck thiết bị mục tiêu. |

**Câu hỏi đầu tiên:** trên thiết bị đích, frame chậm vì **CPU, GPU, đồng bộ hóa hay giới hạn FPS/VSync**? Nếu chưa biết, Deep Profile thường **quá sớm**.

## 5. Đo trong Editor hay Player Build?

### 5.1. Editor có công việc không tồn tại trong bản release

Editor render nhiều cửa sổ, Inspector/Hierarchy, Scene view, asset preview, scripting domain và Profiler UI. Khi profile **Editor Play Mode**, bạn có thể thấy cả:

- `PlayerLoop`: công việc của nội dung gameplay.
- `EditorLoop`: công việc Editor, UI, asset/editor utilities; có thể nằm ngoài gameplay.
- `Profiler.CollectEditorStats`: overhead khi thu một số thống kê Profiler.

**Không cộng EditorLoop vào gameplay rồi khẳng định Player trên Android sẽ chậm y như vậy.** Editor còn giữ dữ liệu texture/read-write, asset caches và các đối tượng chỉ dành cho editor; memory report có thể lớn hơn Player đáng kể.

### 5.2. Ba lớp build nên dùng

| Lớp | Cấu hình | Trả lời |
| --- | --- | --- |
| **R – release-like** | Build gần release, đúng target quality/API, không bật Script Debugging/Deep Profiling, không attach Unity Profiler. | Game thực chạy được bao nhiêu FPS, frame pacing và footprint gần sản phẩm? |
| **D – Development** | Development Build, bật Profiler khi cần, **Deep Profiling Support tắt**. | CPU/GPU/GC/memory markers nằm ở đâu? |
| **DD – Deep diagnostic** | Development Build có Deep Profiling Support, thu **đoạn ngắn** khi cần. | Helper method C# nào đáng phân tích? |

Ở Unity 6, vào **File > Build Profiles**, chọn platform và bật **Development Build**. Các tùy chọn liên quan gồm:

- **Autoconnect Profiler:** Player cố kết nối Profiler theo IP được ghi vào build; hữu ích cho startup nhưng có thể ảnh hưởng kết nối/network.
- **Deep Profiling Support / Deep Profiling:** build script có support để instrument lời gọi; **chỉ bật cho build điều tra**.
- **Script Debugging:** phục vụ attach managed debugger, thay build characteristics; **không cần bật chỉ để xem CPU Profiler thông thường**.
- **Wait For Managed Debugger:** dùng để bắt lỗi startup C#, **không thích hợp cho benchmark**.

Các nhãn có thể thay đổi nhỏ theo bản Unity 6. Khi muốn so sánh overhead, build R/D/DD từ **cùng commit/asset/scene/graphics settings**, ghi rõ mọi flags; đừng so một Editor Deep Profile với Android release rồi dùng chênh lệch làm công thức overhead.

Nguồn: [Unity 6 – Build Profiles Profiler settings](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/profiling-applications/build-settings-reference), [Memory Profiler module – Editor vs Player](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/introduction).

## 6. Đọc CPU Timeline và Hierarchy mà không nhầm thời gian

### 6.1. Inclusive và self time

Một marker có thể bao chứa nhiều marker con:

~~~text
Game.AI.TickBatch         Total 4.0 ms
├── Game.AI.Sense         Total 2.5 ms
├── Game.AI.Decide        Total 1.0 ms
└── Công việc trực tiếp   Self  0.5 ms
~~~

- **Total/Inclusive** gồm marker con: ở ví dụ `TickBatch` là 4,0 ms.
- **Self** loại phần thời gian các marker con: 0,5 ms.

**Đừng cộng Total của cha 4,0 với Total các con 2,5 + 1,0** rồi báo tổng 7,5 ms; đó là **đếm trùng**. Khi so trước/sau, so cùng marker, cùng thread, cùng loại Inclusive/Self và cùng cấu hình profiling.

### 6.2. Main thread, render thread và worker threads

- `PlayerLoop`/`BehaviourUpdate` cho thấy script game trên main thread.
- Render thread có các marker như `Gfx.ProcessCommands` và `Gfx.WaitForPresentOnGfxThread`.
- Worker threads/jobs có những đoạn chạy **song song** với main thread.
- `JobHandle.Complete` có thể cho thấy main thread phải đợi job hoàn thành.
- `GC.Alloc` chỉ dấu managed heap allocation, **không phải** tất cả native/GPU memory.

**Không cộng tổng thời gian của tất cả threads rồi chia cho một frame time** để kết luận frame latency. Một frame có thể có 3 ms main thread và 4 ms worker chạy chồng nhau; latency không nhất thiết là 7 ms.

### 6.3. WaitForTargetFPS không luôn là nghẽn

Các marker nên nhận biết:

| Marker | Cách đọc có điều kiện |
| --- | --- |
| `WaitForTargetFPS` | Game đang đợi mục tiêu FPS/VSync; **chưa phải** bằng chứng game thiếu CPU. |
| `Gfx.WaitForPresentOnGfxThread` | Main/render pipeline đợi present/hoàn thành GPU/VSync; phải xem Timeline và render thread để phân biệt. |
| `Gfx.WaitForCommands` | Render thread đang đợi lệnh mới; có thể main thread là nơi chậm. |
| `Gfx.ProcessCommands` | CPU render thread xử lý draw commands; không đồng nghĩa GPU đã chạy xong. |
| `GC.Alloc` | Có managed allocations tại mẫu; cần xem Call Stack và số lượng mỗi frame. |
| `Physics.Simulate` | Thời gian simulation; đừng quy hết cho C# MonoBehaviour chỉ vì thấy gần `FixedUpdate`. |

Ví dụ **60 FPS target** tương đương \(\approx16{,}67\) ms/frame. Nếu gameplay chỉ dùng 8 ms và phần còn lại chờ VSync, một marker chờ 8 ms **không có nghĩa phải tối ưu 8 ms đó**. Nhưng nếu frame vẫn dài hơn ngưỡng, cần xem CPU/GPU và hàng đợi frame chứ không chỉ marker chờ.

Nguồn: [Unity 6 – Profiler markers reference](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/markers).

## 7. Dùng Call Stacks và ProfilerMarker trước khi bật Deep

### 7.1. Call Stacks cho GC.Alloc/JobHandle.Complete

Nếu Profiler báo một lượng `GC.Alloc` tăng mỗi frame, bạn cần biết **ai cấp phát**, nhưng không nhất thiết phải Deep Profile tất cả code.

Trong **Profiler > CPU Usage**, bật tùy chọn ghi **Call Stacks** cho loại mẫu được hỗ trợ (ví dụ GC allocation, job synchronization). Khi đã capture, chọn mẫu và xem đường gọi. Cách này thường ít dữ liệu hơn instrument toàn bộ method trong game, nhưng **vẫn có overhead riêng** và không phải mọi marker/platform hỗ trợ đầy đủ.

**Quy trình hợp lý:**

1. Capture **không Call Stacks** để xác định spike ở đâu.
2. Bật Call Stacks cho **loại marker cần thiết**.
3. Tái hiện một cửa sổ ngắn.
4. Tắt chế độ thu call stacks, xem dữ liệu đã lưu.
5. Nếu vẫn chưa thấy helper C# nào cần sửa, thêm **ProfilerMarker** ở các vùng nghi vấn.

### 7.2. C# ví dụ: marker cho hai bước AI

Tạo `AiDecisionInstrumentation.cs`, gắn trên GameObject thử nghiệm. Đây là **đoạn mã thực thi có cấu trúc rõ**, không cần bật Deep Profile để thấy hai marker tự tạo.

~~~csharp
using UnityEngine;
using Unity.Profiling;

public sealed class AiDecisionInstrumentation : MonoBehaviour
{
    [SerializeField] private Transform target;
    [SerializeField] private Transform[] agents;
    [SerializeField, Min(0.01f)] private float noticeRadius = 15f;

    // Marker tạo một lần, không new mỗi frame.
    private static readonly ProfilerMarker SenseMarker =
        new ProfilerMarker("Game.AI.SenseBatch");

    private static readonly ProfilerMarker DecideMarker =
        new ProfilerMarker("Game.AI.DecideBatch");

    private int nearbyCount;
    private bool shouldAlert;

    private void Update()
    {
        if (target == null || agents == null)
            return;

        using (SenseMarker.Auto())
        {
            float radiusSq = noticeRadius * noticeRadius;
            Vector3 playerPosition = target.position;
            int found = 0;

            foreach (Transform agent in agents)
            {
                if (agent == null)
                    continue;

                Vector3 difference = agent.position - playerPosition;
                if (difference.sqrMagnitude <= radiusSq)
                    found++;
            }

            nearbyCount = found;
        }

        using (DecideMarker.Auto())
        {
            // Logic ví dụ: không thay thế AI production.
            shouldAlert = nearbyCount > 0;
        }
    }

    public bool ShouldAlert => shouldAlert;
    public int NearbyCount => nearbyCount;
}
~~~

**Nhìn trong Profiler:** dưới `AiDecisionInstrumentation.Update` hoặc marker tương ứng, tìm `Game.AI.SenseBatch` và `Game.AI.DecideBatch`. Trong scene có 300 Agents, `SenseBatch` thường chứa phép đọc Transform và tính khoảng cách; `DecideBatch` rất nhỏ. Đo xem phần nào chiếm thời gian, thay vì thêm Deep Profile toàn bộ script chỉ để biết có vòng lặp.

### Vì sao dùng ProfilerMarker?

- Đặt **tên marker tĩnh**; không tạo string có ID của từng Enemy mỗi frame.
- Dùng `static readonly ProfilerMarker` và `Auto()` để đóng marker đúng khi code return/throw.
- Marker chỉ bao những vùng có **mục đích đo rõ**; nhiều marker cực nhỏ trong vòng lặp hàng chục nghìn lần cũng có thể tăng overhead.
- Trong Unity, `ProfilerMarker.Begin/End` được compile out ở non-Development release; `Auto()` có overhead nhỏ hơn rất nhiều Deep Profile nhưng **không hoàn toàn bằng không** trong mọi build. Luôn đo nếu instrumentation đặt ở hot path.
- Nếu dùng `Profiler.BeginSample("...")` với tên động, có thể tốn hơn so với marker identifier; tránh tạo tên mới theo entity/frame.

**Không thay đổi thuật toán AI chỉ để thấy marker đẹp.** Marker là **thiết bị đo**, không phải giải pháp tối ưu. Khi sửa thật (ví dụ chuyển NPC xa sang decision tick chậm), profile lại bằng cùng điều kiện.

Nguồn: [Unity 6 – Adding Profiler markers](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/customizing/adding-information-code/add-markers-code), [ProfilerMarker API](https://docs.unity.com/en-us/engine/6000.6/script-reference/unity/profiling/profilermarker).

## 8. ProfilerRecorder: đọc counters để tạo màn chẩn đoán nhẹ

`Unity.Profiling.ProfilerRecorder` cho phép code đọc một số **metrics/marker/counter** được Profiler công khai, kể cả nhiều số liệu high-level ở Player Release. Nó **không thay thế** toàn bộ Unity Profiler: số metric, tên và dữ liệu khả dụng phụ thuộc platform/version, và recorder giữ **unmanaged resources** nên phải `Dispose`.

### 8.1. Ví dụ C#: một HUD chẩn đoán, cập nhật mỗi giây

Tạo `ProfilerHealthMonitor.cs`. Mẫu chỉ thu và log trong **Editor/Development Build** (dùng `Debug.isDebugBuild`); không thêm thành phần này vào cấu hình benchmark cuối.

~~~csharp
using UnityEngine;
using Unity.Profiling;

public sealed class ProfilerHealthMonitor : MonoBehaviour
{
    [SerializeField, Min(0.1f)] private float reportSeconds = 1f;

    private ProfilerRecorder mainThread;
    private ProfilerRecorder memory;
    private float nextReportAt;

    private void OnEnable()
    {
        if (!Debug.isDebugBuild)
            return;

        // Main Thread là marker Internal; giá trị thời gian
        // thường được trả về theo nanoseconds.
        mainThread = ProfilerRecorder.StartNew(
            ProfilerCategory.Internal, "Main Thread", 1);

        memory = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "System Used Memory", 1);

        nextReportAt = Time.unscaledTime + reportSeconds;
    }

    private void Update()
    {
        if (!Debug.isDebugBuild ||
            Time.unscaledTime < nextReportAt)
            return;

        nextReportAt = Time.unscaledTime + reportSeconds;

        string cpu = mainThread.Valid && mainThread.Count > 0
            ? (mainThread.LastValue * 1e-6).ToString("F2") + " ms"
            : "N/A";

        string mem = memory.Valid && memory.Count > 0
            ? (memory.LastValue / (1024.0 * 1024.0))
                .ToString("F1") + " MiB"
            : "N/A";

        // Log tối đa một lần mỗi khoảng đặt trước.
        // Tắt script khi benchmark frame time.
        Debug.Log(
            $"[ProfilerHealth] MainThread={cpu}, " +
            $"SystemUsedMemory={mem}",
            this);
    }

    private void OnDisable()
    {
        mainThread.Dispose();
        memory.Dispose();
    }
}
~~~

**Cách dùng:** gắn lên GameObject chẩn đoán trong scene; dùng Profiler xem `Main Thread` có dữ liệu và so với `PlayerLoop`. Mã **không khẳng định main thread time bằng toàn bộ frame latency**; chỉ đọc marker/counter mà hệ thống expose. Nếu recorder `Valid=false` hoặc chưa có sample, hiển thị N/A. Nếu không có data trên một nền tảng, **không đổi N/A thành 0 ms** rồi báo engine không tốn CPU.

### Lưu ý về chính code đo

- `Debug.Log` và format string ở `Update` vẫn **cấp phát và tác động đến timing**, dù chỉ thực hiện mỗi giây. Đây là **diagnostics**, không phải nguồn dữ liệu để chốt p95 FPS.
- `ProfilerRecorder` có overhead và dùng unmanaged resources; phải `Dispose` khi OnDisable. Nếu khởi tạo rồi scene unload mà không Dispose, chính công cụ đo có thể góp phần làm tăng memory.
- Đừng gọi `ProfilerRecorder.StartNew` ở **mỗi frame**; tạo một lần rồi đọc mẫu.
- Không giả định mọi marker có cùng đơn vị: **time markers thường nanoseconds**, còn memory counters là bytes; đọc `UnitType` hoặc tài liệu.
- Lấy giá trị `LastValue` một lần mỗi giây là **lấy mẫu thưa**, không đủ tính p95 chính xác. Muốn thống kê, ghi **cửa sổ mẫu đủ dài**, dùng ring buffer/Recorder options hoặc Profile Analyzer và lưu histogram.
- Nếu thật sự muốn overlay trong release, dùng telemetry API đã kiểm tra platform và chi phí, tránh `Debug.Log`; vẫn phải phân biệt số đo overlay với bản không có overlay.

Nguồn: [Unity 6 – ProfilerRecorder](https://docs.unity.com/en-us/engine/6000.6/script-reference/unity/profiling/profilerrecorder), [ProfilerRecorder.StartNew](https://docs.unity.com/en-us/engine/6000.5/script-reference/unity/profiling/profilerrecorder/startnew).

## 9. Tính chi phí của Deep Profiling bằng phép đo có kiểm soát

### 9.1. Định nghĩa các cấu hình thí nghiệm

| Mã | Build/công cụ | Để trả lời |
| --- | --- | --- |
| **R** | Release-like Player, không attach profiler. | Mức tham chiếu game gần sản phẩm. |
| **D0** | Development Build, Profiler không Deep, module CPU Usage. | Overhead Development + Profiler cơ bản. |
| **D1** | Như D0, bật Call Stacks hoặc custom marker chuyên biệt. | Chi phí chi tiết có mục tiêu. |
| **D2** | Development Build có Deep Profiling Support, chưa capture Deep. | Overhead checks được đưa vào script. |
| **D3** | Như D2, thu Deep Profile trong cửa sổ ngắn. | Overhead recording và call-level diagnostics. |

Trong mọi phép đo, giữ **cùng commit, scene, seed ngẫu nhiên, NPC count, camera path, targetFrameRate/VSync, graphics/API, nhiệt độ và thiết bị** càng giống nhau càng tốt. Nếu build R khác optimization/code variant so D0, không thể quy toàn bộ chênh lệch R↔D0 cho một nguyên nhân đơn lẻ; ghi nhận đây là **chênh lệch toàn cấu hình**.

### 9.2. Ví dụ số liệu giả định

Giả sử game có 200 NPC, một camera đi theo đường xác định trong 90 giây trên cùng điện thoại:

| Cấu hình | Frame time p50 | Frame time p95 | Capture peak memory tăng thêm | Mục đích |
| --- | ---: | ---: | ---: | --- |
| **R** | 11,8 ms | 15,2 ms | Không đo bằng cùng tool | Chất lượng gần release. |
| **D0** | 12,9 ms | 17,0 ms | +20 MiB | Tìm khu vực CPU/GC. |
| **D1** | 13,3 ms | 18,1 ms | +27 MiB | Xem call stacks. |
| **D2** | 14,1 ms | 19,5 ms | +32 MiB | Đo phí build instrumented, chưa deep capture. |
| **D3** | 38,0 ms | 52,0 ms | +165 MiB | Truy lời gọi C# chi tiết. |

**Toàn bộ số trên là ví dụ minh họa, không phải benchmark đo trong Unity hoặc thiết bị người dùng.** Memory “tăng thêm” trong bảng cũng phải xác định chính xác bằng công cụ đo thực tế mới có nghĩa; không tự cộng chúng để tính RAM của game.

### 9.3. Phép tính minh họa

Nếu dùng D0 và D3 trong ví dụ:

\[
\text{Chênh lệch p95}
= 52{,}0 - 17{,}0 = 35{,}0\ \mathrm{ms}.
\]

\[
\text{Tỉ số p95}
=\frac{52{,}0}{17{,}0}\approx3{,}06.
\]

\[
\text{Phần tăng tương đối}
=\frac{52{,}0-17{,}0}{17{,}0}\times100\%
\approx205{,}9\%.
\]

Đọc đúng: **“Cấu hình D3 có p95 cao gấp khoảng 3,06 lần D0 trong ví dụ này.”** Không đọc sai thành **“AI trong bản release chậm gấp 3,06 lần”**. Trong D3, overhead có thể **tập trung vào các method rất ngắn và gọi nhiều lần**, khiến ranking chi phí tương đối thay đổi.

**Đặc biệt:** khác biệt giữa **p95 của D3** và **p95 của D0** không phải lượng thời gian instrument thêm **ở cùng một frame tương ứng**. Percentile được tính trên những phân phối riêng; phương trình chỉ là so chỉ số tổng hợp, không phân rã chính xác chi phí từng lời gọi.

### 9.4. Đo p95 đúng cách

Với \(N\) frame times đã sắp xếp tăng dần \(t_{(1)}\le...\le t_{(N)}\), một định nghĩa đơn giản là:

\[
p95=t_{\left(\lceil0{,}95N\rceil\right)}.
\]

Ví dụ có **120 mẫu**, nearest-rank chọn mẫu thứ **114** sau sắp xếp. Những công cụ thống kê khác có thể dùng **interpolation method** khác; vì vậy báo cáo cần ghi phương pháp.

Ngoài p50/p95, ghi **p99, min/max, số frames vượt budget** và loại spike. Với 60 FPS:

\[
\text{Budget}_{60}=\frac{1000}{60}\approx16{,}67\,\text{ms}.
\]

Với 30 FPS:

\[
\text{Budget}_{30}=\frac{1000}{30}\approx33{,}33\,\text{ms}.
\]

Đây là **ngân sách lý thuyết**, chưa bao gồm yêu cầu headroom phù hợp. Khi hệ thống có FPS cap/VSync, frame time quan sát có thể bị chặn ở 16,67/33,33 ms, làm mất thông tin về headroom CPU/GPU; cần kiểm **CPU/GPU timings và wait markers** thay vì suy ngược chỉ từ FPS.

## 10. GPU, Memory và Frame Debugger cũng có observer effect

### 10.1. GPU Profiler và native GPU captures

Unity GPU Profiling có thể yêu cầu **timestamp queries, driver synchronization hoặc dữ liệu readback**. Một số nền tảng/Graphics API không cung cấp GPU timers theo đúng cách mong muốn hoặc cho kết quả thiếu marker chi tiết; đây là **N/A**, không phải GPU time bằng 0.

Công cụ nền tảng có thể hỗ trợ:

| Nền tảng | Ví dụ công cụ | Hướng dùng |
| --- | --- | --- |
| **Windows (DirectX)** | PIX hoặc GPU tools theo API. | GPU events, queue, draw/compute, memory/bottleneck. |
| **Android (Vulkan/OpenGL ES)** | Android GPU Inspector hoặc GPU profiler của hãng chip. | Shader/render passes, overdraw, bandwidth, GPU counters. |
| **Apple Metal** | Xcode Metal Frame Capture/Instruments. | GPU command timeline, resources, shader và bandwidth. |
| **Unity mọi platform có hỗ trợ** | Unity GPU Usage Profiler + Frame Debugger. | Bắt đầu từ engine-level stats rồi đi sâu khi cần. |

**Frame Debugger** cho phép xem các render events của một khung và lý do batching/draw call; nó có thể dừng/replay draw events, do đó **không dùng FPS trong Frame Debugger** để đánh giá tốc độ bình thường. RenderDoc/Xcode/PIX frame capture có overhead và có thể thay đổi residency/synchronization. Kết quả capture dùng để **giải thích pipeline**, không mặc định là frame-time production.

### 10.2. Memory Profiler snapshot

Một **snapshot** phục vụ trả lời “tài nguyên nào còn được giữ”, ví dụ:

- 100 Texture2D còn sống sau khi unload dungeon?
- Addressables handle nào còn giữ AssetBundle?
- Pooled GameObject và AudioClip có được dọn theo scene không?
- Managed heap vs native heap đang tăng ở đâu?

Để so memory leak:

1. Vào scene A, warm up, snapshot **S0**.
2. Load/unload scene B nhiều lần, để việc unload/GC/asset unload hoàn tất theo chính sách; snapshot **S1**.
3. So **type, size, count, native object references** giữa S0/S1.
4. Lặp lại chu kỳ và snapshot **S2** để xem có xu hướng tăng không.
5. Xác minh trong **Player trên thiết bị đích**; số memory trong Editor bị ảnh hưởng bởi Editor caches, texture Read/Write và chính Profiler.

Snapshot có thể **ngưng gameplay trong lúc capture** và dùng đáng kể bộ nhớ/đĩa; **không benchmark frame time trong khoảnh khắc capture**. Việc snapshot tăng memory tạm thời không tự chứng minh game bị leak.

Nguồn: [Unity Memory Profiler tools](https://unity.com/how-to/analyze-memory-usage-memory-profiling-tools), [Memory Profiler module – Editor limitations](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/introduction).

## 11. Profile Analyzer: so hai capture đúng nghĩa

**Profile Analyzer** giúp tổng hợp marker timings qua nhiều frame, quan sát mean/median/min/max và so **hai tập capture**. Đây là cách tốt hơn nhìn một spike đơn lẻ rồi kết luận tối ưu 20% đã thành công.

### Quy trình A/B

1. Chọn scene thử nghiệm và đường camera/Player cố định.
2. Warm up riêng để shader/asset loading và JIT/initialization không vô tình chi phối đoạn combat cần so.
3. Capture **A – baseline** bằng cấu hình D0. Lưu file capture và metadata.
4. Thực hiện **một thay đổi** (ví dụ giảm tần suất cập nhật AI xa Player), không sửa resolution, VSync hoặc graphics quality.
5. Capture **B – optimized** cùng device, scene, thời lượng và mức profiling.
6. Mở Profile Analyzer **Compare**, xem marker/threads và phân phối frame. Kiểm xem lợi ích một marker có làm marker khác xấu đi không.
7. Xác nhận trong build R (release-like). Nếu B chỉ nhanh hơn lúc Deep Profile, chưa đủ kết luận sản phẩm nhanh hơn.

### Cách đọc bảng so sánh

| Trước/sau | Giá trị thay đổi | Diễn giải đúng |
| --- | --- | --- |
| `Game.AI.SenseBatch` giảm từ 3 ms → 1 ms p50 | Khả năng giảm CPU trong vùng AI. | Kiểm xem NPC detection vẫn đúng, không tăng pathfinding ở frame khác. |
| `GC.Alloc` giảm 4 KiB/frame → 0 gần idle | Allocations giảm trong đoạn đo. | Cần thử spawn/scene transition; “0” không bảo đảm suốt game. |
| `Canvas.BuildBatch` giảm nhưng GPU time tăng | Tối ưu CPU batching có thể làm render state/overdraw khác. | Không tự coi là tối ưu tổng thể. |
| p50 giảm nhưng p95 tăng | Frame trung bình nhanh hơn nhưng nhiều hitch. | Kiểm pooling/prewarm, loading và frame pacing. |
| Editor nhanh nhưng mobile không đổi | Có thể điểm nghẽn thật nằm ở GPU/driver/thermal. | Profile Player build đúng platform. |

**Lưu ý thống kê:** số frame bị VSync cap, thời gian chờ, capture warm-up, thermal throttling và các điểm không tương đồng phải được ghi trong metadata. Profile Analyzer giúp so sánh dữ liệu, **không xóa đi sai lệch của phép đo gốc**.

Nguồn: [Unity – Profile Analyzer](https://unity.com/how-to/optimize-your-game-unity-profile-analyzer).

## 12. Quy trình đo có thể lặp và báo cáo chi phí công cụ

### 12.1. Chuẩn bị trước khi ghi hình

- **Platform/device:** model CPU/GPU, RAM, OS, graphics API, driver và build target.
- **Unity version/project:** Editor version, render pipeline/quality level, scripting backend.
- **Build flags:** Development Build, Script Debugging, Deep Profiling Support, Autoconnect Profiler.
- **Gameplay:** scene, seed, NPC count, spawn pattern, camera trajectory, số physics bodies, effect count.
- **Display:** resolution, dynamic resolution, VSync, targetFrameRate, render scale và graphics settings.
- **Nhiệt/nguồn:** pin/sạc, chế độ tiết kiệm, chạy nóng hay lạnh, app nền.
- **Capture:** Profiler modules active, Deep/Call Stacks on/off, sampling duration, frame count, buffer/stream settings.

Tắt **không cần thiết** các Profiler modules như GPU/UI/Audio khi chỉ điều tra CPU script. Trong Unity 6, một số module có overhead đáng kể; vô hiệu module giúp **ngừng thu dữ liệu module đó**. Tuy nhiên CPU Usage còn có thể được thu ở mức cơ bản vì các module khác phụ thuộc nó. <escape>Không bật toàn bộ module để “được nhiều số hơn” nếu không sử dụng dữ liệu đó.</escape>

### 12.2. Một vòng thử có chứng cứ

1. **R – baseline:** đo FPS, frame pacing, memory high level trên target build, không gắn debugger.
2. **D0 – khoanh vùng:** capture 300–600 frames hoặc cửa sổ đủ dài trong Development Build, chỉ CPU Usage + module liên quan.
3. **D1 – tìm đường gọi:** bật Call Stacks cho marker hẹp hoặc thêm ProfilerMarker tại hệ nghi vấn.
4. **D2/D3 – Deep:** nếu D1 chưa giải thích được, capture **vài giây** ở cảnh nhỏ, không bật hàng loạt module nặng.
5. **Sửa và capture lại:** cùng setup, có thể lặp 3–5 phiên để giảm nhiễu ngẫu nhiên.
6. **Xác nhận R:** chạy lại trên build gần release/thiết bị đích và QA gameplay.

Không tự động “trừ 2 ms overhead” vì đo D0−R ra 2 ms ở một đoạn rồi áp hệ số đó cho mọi scene. Overhead có thể thay đổi theo **số lời gọi, số mẫu, thread, memory pressure và cách thu dữ liệu**.

### 12.3. Form báo cáo gọn

~~~text
Performance Investigation: PERF-007
Scene/Route: SCN_NpcPlaza / 90 s playback, 200 NPCs
Device/OS/GPU: <ghi thực tế>
Unity/SRP/Backend: <ghi thực tế>
Profiler settings: D0 CPU module only, no Deep, Call Stacks OFF
Warm-up: 30 s
Capture: 90 s, >= 3 runs
p50/p95/p99: <ms, ghi từng run và cách tổng hợp>
Main thread / GPU: <ms, N/A nếu không có>
GC Alloc/frame: <bytes, N/A nếu không có>
Top markers: <inclusive/self, thread>
Deep diagnostic separate? <yes/no, note sample range>
Changed code/assets: <một thay đổi>
A/B comparison: <cùng điều kiện, methodology>
Regression tests: <ai correctness, scene lifecycle>
Conclusion: <đã chứng minh / còn giả thuyết>
~~~

**Không đưa token/đường dẫn cá nhân hoặc ảnh có thông tin nhạy cảm** vào file capture chia sẻ ngoài nhóm. Dữ liệu Profiler có thể chứa tên scene, asset, method và thông tin nội bộ của sản phẩm.

## 13. Ma trận kiểm thử kỹ thuật

| ID | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **T01** | Profile Editor Play Mode và Player D0 cùng scene. | Báo khác biệt EditorLoop/PlayerLoop, không gọi Editor là thiết bị đích. |
| **T02** | Chạy D0 với CPU Usage module. | Có marker CPU và frame samples, ghi rõ config. |
| **T03** | Tắt/bật GPU hoặc UI module trong cùng thử nghiệm. | Đo thay đổi overhead và không nhầm N/A với 0. |
| **T04** | Bật Call Stacks cho GC.Alloc, capture ngắn. | Truy đường cấp phát được khi hỗ trợ; ghi overhead. |
| **T05** | Thêm `Game.AI.SenseBatch` và `DecideBatch` markers. | Profiler thấy vùng riêng mà không cần Deep. |
| **T06** | D2 Deep Profiling Support không capture Deep. | Nhận diện build checks overhead, không coi là miễn phí. |
| **T07** | D3 thu Deep 5–10 giây tại cảnh nhỏ. | Thấy C# child call chain và ghi overhead/bộ nhớ. |
| **T08** | Deep Profile ở cảnh lớn nhiều method nhỏ. | Nếu quá tải, dừng và quay D1; không lấy số deep làm FPS release. |
| **T09** | `ProfilerRecorder` trên Main Thread và Memory. | Đọc metric khi Valid/Count>0, Dispose đúng lifecycle. |
| **T10** | Bật VSync/target FPS cap. | Phân biệt WaitForTargetFPS với thời gian gameplay thực. |
| **T11** | So Timeline Main/Render/Worker. | Không cộng double-count thời gian thread chồng nhau. |
| **T12** | GPU profiling không được hỗ trợ trên thiết bị. | Ghi N/A và dùng công cụ platform khác, không báo GPU 0 ms. |
| **T13** | Frame Debugger inspect draw passes. | Tìm được event/material/overdraw; không benchmark khi replay. |
| **T14** | Memory snapshots sau 1 và 10 vòng scene reload. | Nhận diện retained assets/ref ownership; không nhầm snapshot spike với leak. |
| **T15** | Profile Analyzer so capture A/B. | Cùng settings, biết p50/p95/marker inclusive/self. |
| **T16** | Tối ưu AI tick rate, chạy build release-like. | Gameplay đúng và p95 trên thiết bị cải thiện hoặc có kết luận trung thực. |
| **T17** | Chuyển Android/PC với khác backend/graphics API. | Báo từng platform riêng, không trộn capture. |
| **T18** | Build release không bật profiling/debug flags. | Không phát hành Development/Deep/Script Debugging như bản người chơi. |

**Các test phụ thuộc GPU counters hoặc platform profiler chỉ PASS khi công cụ thực sự cung cấp dữ liệu.** Nếu chưa có Android device hoặc GPU timestamps, ghi **BLOCKED/NOT APPLICABLE** kèm lý do, không tự suy diễn.

## 14. Bài thực hành: 200 NPC và ba cấp độ Profiler

### Dữ kiện

Một scene Unity 6 `SCN_NpcPlaza` có:

- 200 NPC dùng `MonoBehaviour.Update` để tính khoảng cách tới Player và chọn trạng thái di chuyển.
- `AiDecisionInstrumentation` hoặc hệ AI hiện hữu được gắn marker cho **sense** và **decide**.
- Camera cố định/chạy theo một quỹ đạo 90 giây; NPC spawn cùng số lượng, cùng vị trí, không có đối tượng thay đổi ngẫu nhiên ngoài dự kiến.
- Target frame rate **60 FPS**, ngân sách lý tưởng **16,67 ms**; test thêm 30 FPS khi platform yêu cầu.
- Một PC và một Android device (nếu có). Unity version, graphics API, nhiệt và quality phải được ghi theo build thực.
- Có ba cấu hình thực hành: **R**, **D0** và **D3**; nếu cần tách instrumentation, đo thêm **D2**.
- **Không có số liệu thời gian thực được cung cấp**; bảng ví dụ ở mục 9 chỉ để học tính toán, không phải kết quả bài lab.

### Nhiệm vụ

1. Mở scene, kiểm số NPC và điều kiện physics/AI giống nhau giữa mỗi run.
2. Gắn custom markers ở hai đoạn sensings/decision, không log mỗi NPC mỗi frame.
3. Xây R build và đo FPS/p95, ghi giới hạn VSync/cap và device.
4. Xây D0 Development Build **không Deep Profiling Support**, chỉ mở CPU module, đo p50/p95/p99 và top CPU markers.
5. Phân biệt inclusive và self time của marker AI; không cộng tổng cha con.
6. Bật Call Stacks cho `GC.Alloc` nếu có allocations đáng kể; chỉ capture cửa sổ hẹp.
7. Chạy D2/D3 trên cùng thiết bị nếu khả thi; nếu memory/CPU quá tải thì dừng. Báo build flags, khoảng capture, số mẫu và chênh lệch so D0.
8. Tính chênh lệch p95 tuyệt đối, tỉ số và phần tăng phần trăm giữa D0/D3 như công thức mục 9. **Không** coi khác biệt này là “AI gameplay chậm hơn” trong R build.
9. Thử sửa **một biến** (ví dụ NPC xa chỉ sense mỗi 0,4 s thay vì mỗi frame, nhưng giữ combat event phản hồi đúng). Đây là thay đổi game có tiêu chí chính xác, không chỉ làm đẹp profiler.
10. Tạo A/B bằng Profile Analyzer từ **cùng D0 config**. Đo ảnh hưởng marker sense, PlayerLoop và GC.
11. Chạy lại R build, xác nhận **frame time** và các ca gameplay: NPC nhìn thấy Player gần, không bỏ phản ứng khẩn cấp, không pathfind sai.
12. Nếu gặp FPS drop do GPU, dừng việc bật Deep, chuyển sang GPU/frame tools và ghi lý do.
13. Lập kết quả PASS/FAIL/BLOCKED cho các ca T01–T18, kèm capture paths, firmware/OS, Unity version và điều kiện đo.

### Tự đối chiếu

- Deep Profile phù hợp để **phân tích phương thức**, không để **công bố số FPS cuối**.
- **Custom markers** giúp đặt câu hỏi đúng vùng code với overhead thấp hơn instrument tất cả methods.
- `ProfilerRecorder` cần check `Valid/Count`, đơn vị và `Dispose`; script chẩn đoán vẫn có overhead.
- **D2 không Deep recording** vẫn có thể chậm hơn D0 vì support code đã được instrument.
- GPU frame capture, Frame Debugger và Memory Snapshot có tác động thu dữ liệu; không dùng số frame time trong lúc capture để benchmark.
- Profile Analyzer chỉ tổng hợp những gì đã capture; **capture không đồng điều kiện** sẽ dẫn tới so sánh sai.
- Khi có FPS cap, chờ VSync không đồng nghĩa CPU đang nghẽn. Muốn biết headroom, xem CPU/GPU workload.
- Cải thiện marker AI phải được **xác nhận trong R build** và không làm hỏng gameplay.

## 15. Checklist trước khi kết luận tối ưu

- [ ] Đã xác định mục tiêu: CPU, GPU, GC, memory, I/O, audio hay startup.
- [ ] Có baseline trên thiết bị đích hoặc nêu rõ giới hạn nếu chỉ có Editor.
- [ ] Unity version, platform/API/backend, scene, build flags, quality, VSync và device được ghi lại.
- [ ] Có warm-up và nhiều lần đo; không dùng một frame duy nhất làm bằng chứng.
- [ ] Chỉ bật những Profiler modules thật sự cần thiết.
- [ ] Không dùng Deep Profile suốt buổi kiểm thử hoặc để chốt FPS.
- [ ] Có thể ưu tiên Call Stacks và custom ProfilerMarker để giảm chi phí quan sát.
- [ ] Deep Profiling Support và Deep Recording được xem là **hai lớp overhead khác nhau**.
- [ ] Không cộng trùng Inclusive/child markers hoặc thời gian song song của threads.
- [ ] Không coi WaitForTargetFPS, GC.Alloc và GPU time là cùng một loại thời gian.
- [ ] Memory snapshots, GPU captures/Frame Debugger được dùng để tìm nguyên nhân, không benchmark runtime.
- [ ] ProfilerRecorder có kiểm validity/units, Dispose đầy đủ, và diagnostics tắt khi chốt số cuối.
- [ ] Profile Analyzer so tập frame cùng cấu hình, có p50/p95/p99 và ghi phương pháp.
- [ ] Thay đổi tối ưu có kiểm thử gameplay, không làm sai AI, scene hoặc render.
- [ ] Có kết quả release-like trên target device và không phát hành build với Script Debugging/Deep Profile.

## 16. Kết luận và tài liệu tham khảo

**Công cụ đo có thể làm thay đổi điều đang được đo.** Trong Unity, profiler thông thường giúp tìm hệ bị nghẽn, marker tự tạo giúp đo một vùng nghiệp vụ, Call Stacks cho biết đường gọi gây cấp phát hoặc chờ đồng bộ, còn Deep Profiling mở rộng chi tiết C# bằng cách instrument nhiều lời gọi và có thể làm CPU/memory tăng rất mạnh. GPU capture và Memory Snapshot cũng có overhead riêng. Vì thế, **quan sát chi tiết để tìm nguyên nhân, quay về mức đo nhẹ để xác nhận**, rồi kiểm lại bản gần release trên thiết bị đích.

**Tài liệu Unity chính thức:**

1. [Profiler introduction — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/introduction): instrumentation-based profiling.
2. [Deep Profiling — Unity 6](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/deep-profiling): mọi lời gọi managed, CPU/memory overhead và giới hạn ứng dụng lớn.
3. [Build Profiles Profiler settings](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/profiling-applications/build-settings-reference): Development Build, Autoconnect, Deep Profiling Support.
4. [EditorUserBuildSettings.buildWithDeepProfilingSupport](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityeditor/editoruserbuildsettings/buildwithdeepprofilingsupport): checks đầu/cuối C# method, phí kể cả chưa capture Deep.
5. [Activating Profiler modules](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/modules-activate): GPU/UI/Audio module overhead và việc tắt module.
6. [Profiler markers reference](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/markers): PlayerLoop, EditorLoop, GC.Alloc, WaitForTargetFPS, render/physics markers.
7. [Adding Profiler markers](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/customizing/adding-information-code/add-markers-code): ProfilerMarker Begin/End/Auto và instrumentation có mục tiêu.
8. [ProfilerMarker API](https://docs.unity.com/en-us/engine/6000.6/script-reference/unity/profiling/profilermarker): chi phí marker và release behavior.
9. [ProfilerRecorder API](https://docs.unity.com/en-us/engine/6000.6/script-reference/unity/profiling/profilerrecorder) và [StartNew](https://docs.unity.com/en-us/engine/6000.5/script-reference/unity/profiling/profilerrecorder/startnew): counters, Valid/LastValue, Dispose.
10. [Unity Profile Analyzer](https://unity.com/how-to/optimize-your-game-unity-profile-analyzer): so sánh capture và thống kê marker qua nhiều frame.
11. [Unity Memory Profiler tools](https://unity.com/how-to/analyze-memory-usage-memory-profiling-tools) và [Memory module limitations](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/memory/introduction).
12. [Profiler modules](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data): CPU, GPU, Memory, UI, Audio, File Access.
13. [Profiling and debugging with Unity tools](https://unity.com/how-to/profiling-and-debugging-tools): Frame Debugger, Profile Analyzer, Memory Profiler và công cụ platform.

> **Phạm vi:** bài dùng khái niệm/công cụ của Unity 6, các nhãn Build Profiles và metric có thể thay đổi theo phiên bản/profile/platform. Số liệu bảng R/D0/D1/D2/D3 là **giả định để học phép tính**, không được dùng làm benchmark thực tế. Code C# chỉ là minh họa đã soạn, chưa được compile/chạy Player trong nhiệm vụ tạo bài. Vòng Content QA học thuật chuyên sâu thuộc STEP 6.
