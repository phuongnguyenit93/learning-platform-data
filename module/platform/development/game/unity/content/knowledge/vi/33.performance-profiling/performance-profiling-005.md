# Đọc Timeline, call hierarchy và các vùng công việc trong frame

Một trò chơi Unity đang chạy ở khoảng 40 FPS. Trong Profiler, bạn thấy các nhãn `PlayerLoop`, `Update.ScriptRunBehaviourUpdate`, `Camera.Render`, `GC.Alloc` và `Gfx.WaitForPresentOnGfxThread`. Có phải chỉ cần chọn dòng có thời gian lớn nhất rồi tối ưu? **Không.** Dòng đó có thể chứa nhiều hàm con, là thời gian CPU đang chờ GPU/VSync, hoặc là một sample tổng hợp của nhiều lời gọi chứ không phải một hàm chạy lâu.

Bài thuộc chương **Đo hiệu năng** của **GAME_UNITY** — phát triển và phát hành trò chơi bằng Unity, tổ chức Scene, GameObject và Prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **đọc một frame theo thời gian (Timeline)**, **lần theo cây mẫu gọi (Hierarchy/call hierarchy)** và phân biệt **những vùng công việc thực tế** ở main thread, render thread, worker threads và GPU trước khi quyết định tối ưu.

**Phạm vi:** cách đo dựa trên **Unity Profiler > CPU Usage** trong các phiên bản Unity hiện đại. Tên marker, menu và các panel chi tiết có thể khác giữa Unity 2022 LTS, Unity 6 và các package/render pipeline. Số liệu trong ví dụ là **dữ liệu giả định để thực hành suy luận**, không phải benchmark của một thiết bị thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Thiết lập một phép đo đủ tin cậy trên **Development Build/Player** và hiểu sai lệch khi đo trong Editor.
- Chọn frame bất thường, đọc **mốc thời gian** và các **thread lanes** trong Timeline.
- Phân biệt **Main Thread**, **Render Thread**, **Job Worker**, công việc GPU và thời gian đợi.
- Đọc Hierarchy/Raw Hierarchy/Inverted Hierarchy, biết ý nghĩa `Total`, `Self`, `Calls`, `Time ms` và `GC Alloc`.
- Lần từ một vùng `PlayerLoop` qua subsystem tới marker của C# mà không cộng thời gian của các sample lồng nhau.
- Biết dấu hiệu của các marker chờ như `WaitForTargetFPS`, `Gfx.WaitForRenderThread` và `Gfx.WaitForPresentOnGfxThread`.
- Dùng `ProfilerMarker.Auto()` để tạo vùng đo có tên rõ ràng trong logic gameplay.
- So sánh baseline và một thay đổi A/B theo **median/p95, spike, allocations** thay vì chỉ nhìn FPS tức thời.
- Phân biệt **CPU-bound, GPU-bound, VSync/frame cap, GC spike** và dữ liệu chưa đủ để kết luận.
- Thực hành kiểm tra một script cố ý cấp phát trong `Update` và phiên bản tái sử dụng bộ nhớ.

## 2. Trước khi đọc: frame time, FPS và ngân sách

**FPS** cho biết số khung hình trên một giây, còn **frame time** cho biết một khung hình mất bao lâu:

\[
\text{frame time (ms)} \approx \frac{1000}{\text{FPS}}.
\]

| Mục tiêu | Ngân sách một frame xấp xỉ | Ví dụ tình huống |
| --- | ---: | --- |
| 30 FPS | 33,33 ms | Trò chơi trên phần cứng mobile bị giới hạn tốc độ khung hình. |
| 60 FPS | 16,67 ms | Nhiều trò chơi hành động và mục tiêu phổ biến trên desktop/mobile. |
| 90 FPS | 11,11 ms | Một số mục tiêu XR/hiển thị tốc độ cao. |
| 120 FPS | 8,33 ms | Thiết bị màn hình cao tần số, cần rất chặt chi phí frame. |

Đây là **ngân sách tổng** chứ không phải “CPU được 16,67 ms cộng thêm GPU được 16,67 ms rồi vẫn đạt 60 FPS”. CPU và GPU có thể **làm việc chồng lấn**, nên thời gian frame thực tế thường bị giới hạn bởi phần việc/tắc nghẽn dài nhất trong chuỗi xử lý và cách trình bày frame. Hãy quan sát cả **CPU active time**, **GPU time**, **VSync** và độ trễ hàng đợi trước khi kết luận.

Ví dụ frame mất **25 ms** tương đương khoảng **40 FPS** nếu tốc độ chạy liên tục ở mức đó và không có giới hạn/trễ bổ sung. Một frame 25 ms xen giữa 200 frame 16 ms là **spike**, không có nghĩa game liên tục chạy 40 FPS.

### 2.1. Phân biệt ba câu hỏi

1. **Frame nào chậm?** Xem đồ thị frame time và phân bố qua nhiều frame.
2. **Trong frame đó CPU làm gì, khi nào và trên thread nào?** Dùng **Timeline**.
3. **Nhánh gọi/marker nào tốn thời gian, có bao nhiêu lần gọi và cấp phát bao nhiêu?** Dùng **Hierarchy**.

GPU rendering cost, texture bandwidth và draw call cần thêm **GPU Profiler/Frame Debugger/Frame Timing** theo hỗ trợ của thiết bị; **không suy GPU ms chỉ từ CPU Usage “Rendering”**.

## 3. Bản đồ một frame Unity

```text
Thời gian thực tăng  ───────────────────────────────────────────────►

Main Thread     [PlayerLoop....................................]
                  [Input][Update......][FixedUpdate][Animation][UI]
                                        [chờ render/job]         [...]

Render Thread              [Gfx.ProcessCommands.....][Present/wait]

Job Workers           [Job A...]   [Job B......]   [idle...]

GPU                 [draw/shaders for queued work..............]

Các vùng chỉ có tính minh họa: có thể chạy chồng lấn;
thứ tự và độ dài thay đổi theo PlayerLoop, SRP, platform và frame.
```

| Vùng | Công việc thường gặp | Cách đọc đúng |
| --- | --- | --- |
| **Main Thread** | PlayerLoop, MonoBehaviour Update/LateUpdate, input, phần logic AI/gameplay, tổ chức lệnh render, nhiều bước physics/UI. | Tìm sample con và đoạn đợi; không gộp hết vào “script của người dùng”. |
| **Render Thread** | Nhận/xử lý lệnh đồ họa từ main thread và gửi tới graphics API theo pipeline. | Xem có đang xử lý command hay **đợi command/present**. |
| **Job Worker threads** | Các jobs chạy song song: Transform/Animation/Physics/Jobs do gameplay lên lịch theo hệ. | Vùng worker chạy cùng lúc không được cộng như thời gian nối tiếp. |
| **GPU** | Rasterization, shader, post-processing, compute, trình bày hình ảnh. | CPU Timeline chỉ cho manh mối về chờ; cần phép đo GPU thật khi hỗ trợ. |
| **Editor overhead** | Layout/Inspector/Scene view, console, reload/editor-only work. | Có thể làm kết quả Editor khác Player; phân biệt `EditorLoop` với `PlayerLoop` khi xuất hiện. |

Một frame Unity cũng có thể gồm **nhiều bước FixedUpdate** nếu simulation cần bắt kịp thời gian, hoặc không có bước fixed ở frame cụ thể. Không giả định “mỗi frame luôn có đúng một Physics step”. Trong Timeline, hãy xem **số lần lặp marker** và thời điểm chúng thực sự xuất hiện.

## 4. Chuẩn bị phép đo để tránh tối ưu nhầm

### 4.1. Ưu tiên Player có thể tái hiện

1. Khóa **Unity Editor version, render pipeline, Graphics API, Quality level, resolution, render scale và target FPS** của lượt thử.
2. Tạo **Development Build**, bật **Autoconnect Profiler** hoặc kết nối Player theo hỗ trợ của Build Profiles/Build Settings.
3. Chạy trên **thiết bị đích** hoặc phần cứng đại diện; tránh so kết quả PC Editor với điện thoại như cùng một môi trường.
4. Mở **Window > Analysis > Profiler** (tên menu có thể khác) rồi chọn **đúng Player** ở mục Target/Attach to Player.
5. Bật module **CPU Usage**; thêm GPU Usage, Memory, Rendering, Physics hoặc UI nếu cần và thiết bị có hỗ trợ.
6. Để game qua giai đoạn khởi động, shader warm-up, tải Asset/Scene, rồi ghi dữ liệu ở **cùng tình huống gameplay**.
7. Chụp một khoảng gồm **nhiều frame** (ví dụ 200–500) và ghi frame spike/median/p95; không chỉ chọn một frame may mắn.
8. **Tắt Deep Profile** khi đo baseline thường. Chỉ dùng khi không đủ marker và chấp nhận overhead, rồi quay về đo bình thường.

**Profiler thu thập dữ liệu cũng có overhead.** Development Build không phản ánh hoàn toàn Release Build; dùng nó để định vị nguyên nhân, sau đó **đối chiếu** bằng build/phép đo phù hợp phát hành. Deep Profiling và call stacks chi tiết có thể làm thay đổi timing/memory nhiều hơn baseline.

### 4.2. Những thứ phải giữ cố định khi so sánh

| Yếu tố | Nếu không giữ cố định sẽ xảy ra gì? |
| --- | --- |
| Độ phân giải / render scale | GPU fill-rate và UI layout khác, khó so với thay đổi script. |
| `QualitySettings.vSyncCount` / `Application.targetFrameRate` | Thời gian chờ VSync/frame cap đổi, có thể che chênh lệch CPU. |
| Số NPC / particle / Camera / light | Khối lượng công việc thực tế khác. |
| Scene, save-state, vị trí Camera | Culling, AI, Physics contacts, visible objects thay đổi. |
| Build target / graphics API | CPU/GPU/driver/render scheduling khác. |
| Tình trạng thiết bị | Nhiệt độ, pin, chế độ tiết kiệm điện và tác vụ nền ảnh hưởng clock. |
| Logging, Profiler modules, Deep Profile | Thêm overhead/GC và thay đổi cách lấy mẫu. |

**Không cần tắt VSync bằng mọi giá trên mọi nền tảng** để có phép đo có nghĩa. Với iOS/Android và thiết bị cố định tốc độ trình bày, hãy ghi rõ frame cap rồi đo **CPU active time/GPU time** trong giới hạn có thể; tách câu hỏi “đủ ngân sách không?” khỏi “thiết bị trình bày ở bao nhiêu FPS?”.

## 5. Timeline: đọc thứ tự và mối quan hệ giữa các thread

Trong **CPU Usage**, chọn một frame trên đồ thị rồi chọn **Timeline** ở vùng chi tiết:

1. Xác nhận **đã chọn một frame** (ví dụ #410) có spike thật.
2. Phóng to vùng **Main Thread**; tìm `PlayerLoop` và những khoảng chiếm nhiều thời gian.
3. Mở rộng sample **bằng các nhóm lồng nhau** để thấy Update, Physics, Rendering, Animation, UI hoặc marker custom.
4. So tại cùng mốc thời gian với **Render Thread** và **Job Worker**: thread khác đang bận, chờ hay idle?
5. Chọn sample lớn và đọc **tooltip/marker name**, thời điểm bắt đầu/kết thúc và children. Nếu cần, chuyển sang **Hierarchy/Raw Hierarchy** để xem tổng thời gian/calls.
6. So ít nhất **một frame bình thường** và **frame spike** trong cùng capture.

**Timeline trả lời “khi nào”.** Chiều ngang là thời gian, các hàng là thread, màu và sample lồng nhau chỉ **nhóm công việc**. Một khoảng màu lớn chưa có nghĩa bạn đã tìm thấy hàm cụ thể tạo tắc nghẽn.

### 5.1. Đọc ví dụ frame giả định

Giả sử frame #410 có:

```text
CPU Main Thread:  [0 ..................................... 24 ms]
    [0..3] Input/PlayerLoop setup
    [3..14] Update.ScriptRunBehaviourUpdate
             [4..11] Lab.FrameWork
               [4.4..10] Lab.GridQuery
    [14..19] Physics2D simulation/callbacks
    [19..22] UI layout/render preparation
    [22..24] Other/transition

Render Thread:        [6..18] Gfx.ProcessCommands
Job Worker 0:          [7..13] Job scheduling/execution
GPU frame duration: 14 ms (đo độc lập nếu hỗ trợ)
```

**Kết luận có thể rút ra:** CPU Main Thread hoạt động khoảng 24 ms trong hình minh họa, lớn hơn ngân sách **16,67 ms cho 60 FPS**; GPU duration giả định 14 ms. Đây là một **ứng viên CPU-bound** cần phân tích sâu ở Update/Physics/UI; còn tốc độ trình bày cuối cùng vẫn phụ thuộc pipeline và sync. Không cộng **24 + 12 + 6 + 14 ms**, vì các khoảng trên các thread/GPU có thể **chồng nhau**.

**Chưa thể kết luận:** “`Lab.GridQuery` chiếm 5,6 ms nên tối ưu nó chắc chắn tăng FPS đúng 5,6 ms.” Có thể còn việc chờ, scheduling, CPU/GPU overlap hoặc phần việc khác trở thành nút thắt sau thay đổi.

### 5.2. Xem job worker mà không nhầm thời gian

Nếu Job A chạy 6 ms trên Worker 1 và Job B chạy 5 ms trên Worker 2 **song song**, tổng lượng work có thể tương ứng khoảng 11 ms-CPU trên hai worker, nhưng đường thời gian hoàn tất của hai job có thể chỉ khoảng 6 ms. Tối ưu cần xem:

- Main Thread **lên lịch job** tại đâu.
- Worker bắt đầu chạy **sau bao lâu**; có chờ job/dependency không.
- Main Thread có phải **chờ hoàn tất** bằng marker kiểu `WaitForJobGroupID`/job wait hay không.
- Job nào nằm trên **critical path**, không chỉ job có Total cao nhất.

Ở các bản Unity mới, Timeline có thể có panel **Jobs Info** và dữ liệu dependency; bản cũ có ít thông tin hơn. Dùng màn hình thật của Editor đang chạy để đối chiếu, không ép một ảnh chụp hướng dẫn của phiên bản khác lên mọi project.

## 6. Hierarchy: đọc call hierarchy thay vì chỉ nhìn thanh màu

**Hierarchy** nhóm các sample theo **nhánh lồng nhau/call site** trên **một thread đã chọn**. Đây là **cây Profiler markers đã được instrument**, **không phải danh sách đầy đủ mọi lời gọi C#** khi chưa bật Deep Profile hoặc chưa thêm marker. Một số hàm không hiện thành node riêng vì Unity không instrument chúng ở mức đó.

| Cột thường gặp | Ý nghĩa | Câu hỏi nên đặt |
| --- | --- | --- |
| **Total / Time ms** | Thời gian tính cả các sample con thuộc nhánh. | Nhánh nào chứa nhiều công việc? |
| **Self / Self ms** | Thời gian của node **không tính các sample con**. | Node có tự tốn CPU hay chỉ đang chứa/huy động công việc con? |
| **Calls** | Số lần marker được gọi trong frame ở cấu trúc đang nhóm. | Đắt vì mỗi lần lâu hay vì lặp nhiều lần? |
| **GC Alloc** | Số byte cấp phát managed được ghi nhận theo profiler cho mẫu trong frame. | Có allocation lặp trong Update gây áp lực GC không? |
| **Thread selector** | Chọn Main/Render/Worker để xem cây của thread đó. | Mình đang đọc đúng thread gây vấn đề? |
| **Call details/related data** | Thông tin thêm khi phiên bản/marker hỗ trợ. | Ai gọi marker; object nào liên quan? |

**Total và Self thường có cả bản % lẫn milliseconds**, tùy phiên bản/cấu hình cột. `Time ms` không phải “lượng CPU cần giải quyết độc lập với các thread khác”, mà là thời gian trong ngữ cảnh marker/thread đang quan sát.

### 6.1. Ví dụ tính Self

Một nhánh marker giả định:

```text
Lab.FrameWork       Total 7.2 ms    Self 0.7 ms    Calls 1
├── Lab.GridQuery   Total 5.8 ms    Self 5.8 ms    Calls 20
└── Lab.Aggregate   Total 0.7 ms    Self 0.7 ms    Calls 20
```

Kiểm phép tính: **7,2 − 5,8 − 0,7 = 0,7 ms** là Self của `Lab.FrameWork` trong ví dụ (giả định không có children khác, số làm tròn đủ chính xác). Nếu bạn lấy **7,2 + 5,8 + 0,7 = 13,7 ms** để báo “script tốn 13,7 ms”, bạn đã **đếm trùng** thời gian của children.

Nếu `Lab.GridQuery` được gọi 20 lần với Total 5,8 ms, **thời gian trung bình theo marker call khoảng 0,29 ms**, nhưng các lần có thể không đều: một truy vấn nặng bất thường có thể bị che bởi số trung bình. Dùng **Raw Hierarchy** hoặc Timeline để xem từng occurrence.

### 6.2. Hierarchy, Raw Hierarchy và Inverted Hierarchy

| Chế độ | Cách trình bày | Khi dùng |
| --- | --- | --- |
| **Hierarchy** | Gộp samples cùng nhánh/marker. | Tìm đường đi từ PlayerLoop đến hệ code tốn thời gian, so Total/Self/Calls. |
| **Raw Hierarchy** | Giữ các sample occurrences riêng, không gộp cùng nhánh. | Kiểm một lần gọi bị spike trong 20 lần gọi giống nhau. |
| **Inverted Hierarchy** | Đảo cây quanh marker/contributions theo call stack. | Tìm các call sites/nhánh cha cùng dẫn tới một hàm hoặc allocation đắt, nếu phiên bản hỗ trợ. |

Một số tài liệu/UI gọi phần này là **call hierarchy** hoặc **call stack hierarchy**. Tên hiện trong Profiler thường là **Hierarchy**. Khi một marker có nhiều cha khác nhau, Inverted Hierarchy giúp thấy **ai gọi một công việc chung** thay vì phải duyệt hết nhiều nhánh từ root.

### 6.3. Cách điều tra một vùng chậm

1. Trong Timeline, chọn mẫu lớn `Update.ScriptRunBehaviourUpdate`.
2. Chuyển sang **Hierarchy**, chọn **Main Thread**.
3. Mở `PlayerLoop → Update…` và tìm custom markers/MonoBehaviour methods.
4. Sort theo **Time ms/Total** để tìm nhánh lớn, sau đó nhìn **Self ms** để biết công việc thực ở đâu.
5. Sort theo **Calls** để tìm những operation nhỏ nhưng lặp quá nhiều.
6. Sort theo **GC Alloc** để xác định nhánh cấp phát managed.
7. Nếu marker tổng hợp che một lần gọi bất thường, xem **Raw Hierarchy** rồi quay lại Timeline để xác định **thời điểm**.

Đừng sửa code theo tên marker lớn nhất khi chưa biết nó là **parent, self-work hay wait**.

## 7. Diễn giải các nhóm công việc quen thuộc trong frame

Các marker dưới đây là **manh mối**, không phải API đồng nhất ở mọi Unity/render pipeline.

| Nhóm/marker có thể gặp | Ý nghĩa thường gặp | Đi sâu vào đâu? |
| --- | --- | --- |
| `PlayerLoop` | Phần lớn cập nhật runtime trên Main Thread. | Mở children thay vì tối ưu “PlayerLoop” chung chung. |
| `Update.ScriptRunBehaviourUpdate` | Những `Update` của MonoBehaviour và công việc được Unity gom vào nhánh này tùy phiên bản. | Xác định script/custom marker và Calls. |
| `FixedUpdate.PhysicsFixedUpdate` / `Physics2D` | Simulation/callback liên quan Physics. | Xem số fixed ticks, contacts, rigidbodies, broadphase, collision callback. |
| `PreLateUpdate` / `LateUpdate` | Camera follow, animation finalization hoặc behavior ở cuối frame. | Phân biệt thuật toán camera với chờ/render work. |
| `Camera.Render` / SRP render markers | Chuẩn bị/lập lịch culling/draw; tổ chức render passes phía CPU. | Xem render thread/GPU time; không đồng nhất với GPU shader cost. |
| `Canvas.BuildBatch` / UI layout markers | UI mesh/layout batching và cập nhật Canvas. | Có LayoutGroup/ContentSizeFitter hoặc nhiều Graphic bị dirty không? |
| `Animation.Update` / Animator markers | Update Animator, skinning hoặc animation systems. | Số Animator, animation layers, root motion. |
| `GC.Alloc` | Cấp phát managed heap. | Bao nhiêu bytes/call; ở nơi chạy mỗi frame hay chỉ lúc load? |
| `GC.Collect` / GC markers | Thời gian chạy bộ gom rác. | Có mẫu allocations xảy ra từ những frame trước không? |
| `Gfx.WaitForRenderThread` | Main Thread chờ Render Thread theo cơ chế multithreaded rendering. | Xem render thread đang xử lý gì cùng thời điểm. |
| `WaitForTargetFPS` | Chờ do giới hạn FPS/sync theo ngữ cảnh. | So CPU active time, target FPS và VSync. |

**Chú ý tên cụ thể:** những mục như `Physics2D`/`Camera.Render` là nhãn giúp bạn định hướng; Unity có thể thay đổi tên, phân cấp và cách instrument giữa phiên bản. Đừng viết automated parser chỉ phụ thuộc duy nhất vào một tên UI sample mà không kiểm version.

### 7.1. Marker không chứng minh nguồn gốc lỗi

Một đoạn `Physics2D` dài có thể do **nhiều bước mô phỏng** vì frame trước bị chậm, không hẳn collider nào cũng tốn hơn bình thường. Một `Canvas.BuildBatch` lớn có thể do code gameplay thay đổi text/UI mỗi frame, chứ không phải “hệ UI tự nhiên chậm”. Một `Update` chậm có thể chủ yếu do chờ kết quả job ở con. Cần lần về **hành vi khởi phát** qua call hierarchy và timeline.

## 8. Wait markers: CPU bận hay CPU đang chờ?

Đây là nơi dễ đọc sai nhất. Một sample chờ có **độ dài thời gian thực** nhưng trong khoảng đó thread có thể **không làm CPU work đáng kể**.

| Marker/hiện tượng | Cách hiểu ban đầu | Chưa thể kết luận nếu thiếu gì? |
| --- | --- | --- |
| `WaitForTargetFPS` dài | Có thể đang chờ giới hạn frame rate/VSync. | Không thể kết luận gameplay script chậm; đối chiếu frame cap và CPU active time. |
| `Gfx.WaitForPresentOnGfxThread` dài | Main Thread đợi quá trình render/present; có thể liên quan GPU, VSync hoặc hàng đợi. | Cần xem Render Thread/GPU Profiler và cấu hình sync. |
| `Gfx.WaitForRenderThread` dài | Main Thread chờ Render Thread xử lý command stream. | Cần đọc Render Thread đang **xử lý** hay đang **chờ present**. |
| `Gfx.WaitForCommands` / marker đợi command | Render Thread không có đủ lệnh từ Main Thread. | Có thể Main Thread là nút thắt; xem timeline cùng thời điểm. |
| `WaitForJobGroupID` / job completion wait | Thread chờ một nhóm Job hoàn tất. | Cần xem job dependency, worker occupancy và công việc trước khi schedule. |
| Idle sample | Thread đang rảnh hoặc đang đợi việc. | Không mặc định coi là tốn CPU cần tối ưu. |

**Không cộng “wait time + script time” rồi nói GPU đã tiêu tốn từng ấy milliseconds.** Các lớp chờ, submit và present phụ thuộc nhiều frame trong pipeline; một wait ở frame CPU hiện tại có thể liên hệ công việc GPU của frame trước.

### 8.1. Phân biệt CPU-bound và GPU-bound bằng dấu hiệu

```mermaid
flowchart TD
    A["Frame time cao so với mục tiêu"]
    B{"Main/Render Thread active<br/>time cao?"}
    C["Mở CPU Timeline/Hierarchy<br/>tìm work + call sites"]
    D{"Có present/wait marker dài?"}
    E["Kiểm GPU frame time,<br/>VSync/frame cap và render thread"]
    F["Kiểm đồng thời CPU/GPU,<br/>đừng kết luận chỉ từ một marker"]
    A --> B
    B -->|"Có"| C
    B -->|"Không / chưa rõ"| D
    D -->|"Có"| E
    D -->|"Không / thiếu dữ liệu"| F
```

Ví dụ: game khóa ở **60 FPS**, Main Thread active 6 ms, GPU frame time 8 ms, nhưng frame elapsed khoảng 16,67 ms và có `WaitForTargetFPS` dài. Đây là **dấu hiệu game đang chờ target FPS**, chưa phải vấn đề hiệu năng cần tối ưu. Nếu target 60 nhưng GPU frame time 24 ms, cần ưu tiên điều tra **GPU** (post-processing, resolution, overdraw, shadows, rendering), không mặc định tối ưu mọi `Update`.

**GPU module không phải lúc nào cũng khả dụng** trên mọi Graphics API/thiết bị, và capture có thể làm thay đổi thời gian. Nếu thiếu GPU ms đáng tin, nêu rõ **kết luận tạm**, dùng Frame Timing, các GPU profiling tools phù hợp hoặc phép thử thay đổi resolution/render scale để kiểm giả thuyết.

## 9. Cài custom marker vào C# để thấy chính xác vùng gameplay

Unity không nhất thiết hiện từng hàm C# trong CPU Usage khi chỉ đo thường. Nếu một MonoBehaviour có ba bước riêng như **CollectCandidates → FilterTargets → ApplyResults**, hãy chủ động đặt tên vùng công việc bằng `Unity.Profiling.ProfilerMarker`.

### 9.1. Mẫu đo ngắn, an toàn

```csharp
using Unity.Profiling;

public sealed class EnemySearchService
{
    private static readonly ProfilerMarker SearchMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Game.EnemySearch");

    public void Search()
    {
        using (SearchMarker.Auto())
        {
            // Thuật toán tìm mục tiêu ở đây.
        }
    }
}
```

- `ProfilerMarker` là struct có thể dùng để đánh dấu vùng; giữ nó ở **static readonly** thay vì tạo mới mỗi `Update`.
- `marker.Auto()` tạo **scope**; Begin khi vào và End khi rời, kể cả có exception/return theo cơ chế `using`.
- Đặt tên có hệ thống, ví dụ `Game.AI.Perception`, `Game.AI.Decision`, `Game.UI.Rebuild`, để có thể tìm marker theo subsystem.
- **Không đặt marker quanh một khối quá rộng rồi kết luận nguyên nhân**; thêm 2–3 marker con cho các giai đoạn có khả năng tối ưu riêng.
- `ProfilerMarker` hỗ trợ quan sát ở những môi trường profiling thích hợp; marker không thay thế đồng hồ đo thực tế của Release Player.

**Đừng tạo chuỗi marker động theo tên mỗi enemy** trong `Update`. Nó dễ làm tăng số lượng marker/overhead và khó gộp so sánh. Dùng một marker chung và xem `Calls`/Related Data theo công cụ nếu cần.

## 10. Thực hành: một script có hai chế độ allocation

Mục tiêu là **thấy một vùng scan trong Timeline**, kiểm **Calls** trong Hierarchy và so **GC Alloc** khi tạo danh sách liên tục so với tái sử dụng.

### 10.1. Tạo Scene

1. Tạo Scene `ProfilerFrameLab`, Main Camera và một Empty GameObject `ProfilerLab`.
2. Tạo file `Assets/Scripts/ProfilerFrameStudy.cs` bên dưới, gắn script vào `ProfilerLab`.
3. Đặt thử `Target Count = 200`, `Queries Per Frame = 10`, `Search Radius = 8`. Script tạo các GameObject rỗng làm mục tiêu khi `Awake`; chúng **không có MeshRenderer/Collider** để hạn chế chi phí phụ.
4. Cho cả hai chế độ cùng một số mục tiêu và số truy vấn. `Allocate Every Query` = true là bản **cố ý tạo rác**.
5. Bật CPU Usage Profiler, **đợi sau lúc Awake tạo mục tiêu** rồi ghi các frame ổn định.

### 10.2. Code `ProfilerFrameStudy.cs`

```csharp
using System.Collections.Generic;
using Unity.Profiling;
using UnityEngine;

public sealed class ProfilerFrameStudy : MonoBehaviour
{
    private static readonly ProfilerMarker FrameMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Lab.FrameWork");

    private static readonly ProfilerMarker QueryMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Lab.GridQuery");

    private static readonly ProfilerMarker AggregateMarker =
        new ProfilerMarker(
            ProfilerCategory.Scripts, "Lab.Aggregate");

    [SerializeField, Range(1, 2000)]
    private int targetCount = 200;

    [SerializeField, Range(1, 100)]
    private int queriesPerFrame = 10;

    [SerializeField, Min(0.1f)]
    private float searchRadius = 8f;

    [SerializeField]
    private bool allocateEveryQuery = true;

    private Transform[] candidates;
    private readonly List<Transform> reusableHits =
        new List<Transform>(128);

    public int LastResultCount { get; private set; }

    private void Awake()
    {
        // Chỉ tạo fixture ở Awake; không đưa chi phí này
        // vào phép đo steady-state Update.
        candidates = new Transform[targetCount];

        for (int i = 0; i < targetCount; i++)
        {
            GameObject go = new GameObject("Candidate");
            go.transform.SetParent(transform, false);
            go.transform.localPosition =
                new Vector3(i % 25, 0f, i / 25);
            candidates[i] = go.transform;
        }
    }

    private void Update()
    {
        if (candidates == null)
            return;

        int total = 0;
        Vector3 center = transform.position;
        float sqrRadius = searchRadius * searchRadius;

        using (FrameMarker.Auto())
        {
            for (int pass = 0; pass < queriesPerFrame; pass++)
            {
                // Chế độ A cố ý cấp phát list mới ở mỗi pass.
                // Chế độ B tái sử dụng buffer và Clear().
                List<Transform> hits = allocateEveryQuery
                    ? new List<Transform>(128)
                    : reusableHits;
                hits.Clear();

                using (QueryMarker.Auto())
                {
                    for (int i = 0; i < candidates.Length; i++)
                    {
                        Transform candidate = candidates[i];
                        if (candidate == null)
                            continue;

                        Vector3 delta = candidate.position - center;
                        if (delta.sqrMagnitude <= sqrRadius)
                            hits.Add(candidate);
                    }
                }

                using (AggregateMarker.Auto())
                {
                    total += hits.Count;
                }
            }
        }

        // Không Debug.Log mỗi frame để tránh nhiễu Profiler.
        LastResultCount = total;
    }
}
```

### 10.3. Điều gì phải thấy?

Sau khi **Capture** một frame, mở Timeline của Main Thread:

```text
PlayerLoop
└── Update.ScriptRunBehaviourUpdate
    └── ProfilerFrameStudy.Update
        └── Lab.FrameWork                 (1 call)
            ├── Lab.GridQuery            (10 calls)
            └── Lab.Aggregate            (10 calls)
```

Tên/độ sâu một số node runtime có thể khác theo scripting backend và chế độ Profiling. Những marker do script tạo là `Lab.FrameWork`, `Lab.GridQuery` và `Lab.Aggregate`.

Đổi sang Hierarchy:

- `Lab.FrameWork` là parent, bao gồm các lần query và aggregate.
- `Lab.GridQuery` có **Calls xấp xỉ 10 mỗi Update** ở bản ví dụ (trừ khi Update không chạy/Profiler gộp frame theo điều kiện khác).
- `Lab.Aggregate` cũng có Calls xấp xỉ 10; chi phí rất nhỏ vì chỉ cộng số lượng.
- Khi `allocateEveryQuery = true`, vùng tương ứng có **managed allocation** từ `new List<Transform>(128)` mỗi pass.
- Khi chuyển sang **false**, allocation lặp từ việc tạo List này được loại bỏ sau khi buffer ổn định; thời gian CPU có thể giảm hoặc không giảm nhiều tùy phần cứng và khối lượng việc.

**Lưu ý vị trí marker:** việc tạo list nằm **bên trong `Lab.FrameWork` nhưng bên ngoài `Lab.GridQuery`**. Vì vậy trong Hierarchy, GC Alloc có thể quy về **Lab.FrameWork/self/parent** theo chế độ hiển thị, **không nhất thiết nằm ở Lab.GridQuery**. Đây là điểm chủ đích để luyện đọc **đúng nơi allocation xảy ra**, không đoán theo tên “Query”.

### 10.4. So sánh A/B một cách công bằng

| Bước | Chế độ A | Chế độ B |
| --- | --- | --- |
| Scene/targetCount | 200 mục tiêu | **Giữ nguyên** |
| queriesPerFrame | 10 | **Giữ nguyên** |
| searchRadius | 8 | **Giữ nguyên** |
| allocateEveryQuery | **true** | **false** |
| Marker cần xem | Lab.FrameWork, Lab.GridQuery, GC Alloc | Cùng các marker |
| Kết quả logic | `LastResultCount` sau Update | Phải **bằng A** với cùng trạng thái Scene |

Chạy A và B trên cùng cấu hình thiết bị/Player. **Đừng kết luận A chậm hơn B từ một frame đơn lẻ**: chụp đủ nhiều frame, lấy median/p95 và số allocation trên khung hình ổn định; bỏ qua spike `Awake` lúc sinh `Candidate`. Nếu muốn đo cả chi phí khởi tạo nhiều GameObject, tạo **bài đo startup riêng**.

**Cảnh báo bản demo:** số target lớn và nhiều queries cố ý tạo CPU work; **không để script thử nghiệm hoạt động trong bản phát hành**. Chuyển toggle trong Inspector khi Play Mode có thể đổi tham số runtime, nhưng kết quả đo **Editor** vẫn chịu Editor overhead. Muốn so Player build, dựng hai cấu hình scene/prefab có cùng số lượng và chỉ khác cờ phân bổ.

## 11. Từ Timeline sang quyết định tối ưu thực sự

Giả sử sau một lần capture có bảng dữ liệu **giả định**, không phải đo tự động:

| Marker | Total ms | Self ms | Calls | GC Alloc |
| --- | ---: | ---: | ---: | ---: |
| `Lab.FrameWork` | 6,0 | 0,8 | 1 | 12.800 B |
| `Lab.GridQuery` | 5,0 | 5,0 | 10 | 0 B |
| `Lab.Aggregate` | 0,2 | 0,2 | 10 | 0 B |

**Diễn giải:**

1. `Lab.FrameWork` **6,0 ms Total** đã bao gồm **5,0 + 0,2 ms** ở hai nhánh con; Self còn **0,8 ms**.
2. `Lab.GridQuery` **0 B GC Alloc** trong bảng **không chứng minh cả vòng Update không cấp phát**, vì list được tạo ở vùng parent.
3. Nếu chỉ bỏ `new List`, allocation có thể giảm, nhưng **5,0 ms của quét Transform** vẫn còn. Để giảm CPU, cần giảm `queriesPerFrame`, số target quét, hoặc dùng spatial partitioning/caching theo nhu cầu gameplay.
4. Có thể giảm GC Alloc mà FPS chưa đổi đáng kể. **Đây vẫn là cải thiện có ý nghĩa** nếu giảm nguy cơ GC spike về sau, nhưng cần đo thực để xác nhận tác động.

### 11.1. Phân biệt công việc lặp nhiều lần với công việc dài mỗi lần

Hai trường hợp cùng 5 ms:

- **100 calls × 0,05 ms**: hãy kiểm tại sao gọi quá nhiều; có thể throttling, caching hoặc gom batch.
- **1 call × 5 ms**: hãy đi sâu thuật toán/loop, dữ liệu lớn, chờ tài nguyên hay cấp phát.

Hierarchy **Calls** giúp chọn kiểu tối ưu. Timeline/Raw Hierarchy giúp biết có **một call bất thường** hay tất cả call đều tương tự. Chưa chắc tối ưu bằng giảm Calls là đúng nếu nghiệp vụ cần cập nhật mỗi lần; có thể cần chia tải qua frame hoặc thay thuật toán.

### 11.2. Biểu đồ không tự giải thích nhân quả

Ví dụ `Canvas.BuildBatch` tăng sau khi Player thay trang bị, có thể là do một script set text/icon mỗi frame, gây UI dirty/rebuild. Giảm số Canvas không chắc là nguyên nhân chính; cần kiểm **source cập nhật**, số Graphic/dirty flags và marker liên quan.

Tương tự, `Gfx.WaitForPresentOnGfxThread` tăng sau khi bật post-processing có thể là GPU chậm hơn, nhưng cũng có thể do frame sync; **GPU time và A/B rendering** mới giúp phân biệt.

## 12. GC Alloc và những spike cách xa nguyên nhân

**`GC Alloc` không phải thời gian chạy GC.** Nó biểu diễn cấp phát bộ nhớ managed được profiler ghi nhận. Bộ gom rác có thể chạy **sau nhiều frame** khi các đối tượng được cấp phát trước đó cần thu hồi.

| Quan sát | Khả năng | Cần kiểm |
| --- | --- | --- |
| Mỗi Update có 4 KB GC Alloc | Tạo List, LINQ, closure, boxing, string, array mới liên tục. | Hierarchy sort GC Alloc, call sites, code thực. |
| Có `GC.Collect` spike 8 ms sau vài giây | Bộ gom rác xử lý heap tích lũy từ nhiều frame. | Chuỗi allocations trước spike, Memory/GC module, tần suất. |
| Frame load Scene có vài MB allocation | Tạo object/cache/deserialize trong startup. | Đây có thể là allocation có chủ đích, khác với per-frame GC. |
| GC Alloc giảm nhưng CPU time tương đương | Loại rác không thay đổi phần CPU nặng nhất. | Đo cả frame stability/p95 và main-thread active time. |

**Ví dụ:** 4 KB/frame × 60 frame/s ≈ **240 KB/s**, xấp xỉ **14 MiB/phút** dữ liệu cấp phát managed (nếu tốc độ ổn định; đây **không phải dung lượng heap tăng ròng** vì GC có thể thu hồi). Con số nhỏ mỗi frame có thể cộng dồn thành áp lực thu gom đáng kể.

**Không “sửa rác” bằng `GC.Collect()` mỗi frame.** Điều đó thường chỉ chuyển chi phí thu gom thành spike có chủ đích. Ưu tiên giảm allocation ở hot path, reuse buffer, object pooling hợp lý và kiểm các nguồn cấp phát thật bằng Profiler.

## 13. Phương pháp điều tra một vấn đề hiệu năng từ đầu đến cuối

### 13.1. Quy trình 8 bước

1. **Nêu triệu chứng đo được:** ví dụ “trên Android thiết bị A, frame p95 từ 18 ms tăng lên 28 ms khi có 30 NPC”.
2. **Tái hiện ổn định:** dùng cùng Scene, số NPC, camera, chất lượng, độ phân giải, input và thiết bị.
3. **Lấy baseline:** lưu capture, phiên bản build, điều kiện đo, median/p95 và frame spike.
4. **Mở Timeline:** chọn frame điển hình và spike; xác định **thread**, **work vs wait** và vùng nằm trên đường găng.
5. **Mở Hierarchy:** đi theo **Total → Self → Calls → GC Alloc**, kiểm thread selector; dùng Raw/Inverted nếu cần.
6. **Thêm custom markers có mục tiêu:** phân tách đoạn code nghi ngờ, không bật Deep Profile cho mọi phép đo.
7. **Thay một yếu tố, đo A/B:** ví dụ reuse list, giảm tần suất AI query, giảm Canvas dirty updates hoặc giảm pixel cost, nhưng **giữ gameplay output đúng**.
8. **Xác minh trên Player target:** xem p95/spike/GC và chất lượng gameplay; ghi tác dụng phụ, rollback nếu hiệu quả không đáng hoặc làm sai trò chơi.

### 13.2. Mẫu bảng ghi kết quả

| Phiên bản/biến thể | Target & Scene | Median frame ms | p95 frame ms | CPU main active ms | GPU ms | GC Alloc/frame | Nhận xét |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline A | … | … | … | … | … | … | Có một spike mỗi 2 s? |
| A sau warm-up | … | … | … | … | … | … | Loại startup khỏi steady-state. |
| B chỉ reuse List | … | … | … | … | … | … | Logic result giống A? |
| C giảm tần suất scan | … | … | … | … | … | … | AI vẫn phản ứng đủ nhanh? |

Đây là **mẫu để điền số liệu đo thực tế**, không phải các giá trị Unity mặc định. Nếu GPU Profiler không hỗ trợ thiết bị, ghi **N/A** và giải thích giới hạn; không tự bịa GPU time từ một wait marker.

### 13.3. Median và p95 dùng để làm gì?

Với 100 frame time đã sắp tăng dần:

- **Median (p50):** thời gian ở khoảng giữa, đại diện một frame “thường thấy”.
- **p95:** ngưỡng mà khoảng 95% frame không vượt quá; nhấn mạnh những frame chậm hơn số đông.
- **Max:** frame chậm nhất, dễ bị ảnh hưởng bởi sự kiện rất hiếm hoặc tác vụ ngoài luồng kiểm soát.

Nếu A có median 16 ms, p95 35 ms; B có median 17 ms, p95 20 ms, B có thể **mượt hơn nhiều** dù median hơi cao hơn. Khi tối ưu game, đừng chỉ nhìn một con số FPS trung bình rồi bỏ qua stutter.

## 14. Những sai lầm khi đọc call hierarchy

| Sai lầm | Vì sao sai | Cách đọc lại |
| --- | --- | --- |
| Cộng Total của parent với Total của child. | Đếm trùng vùng lồng nhau. | So **Total vs Self**, chỉ cộng những đoạn không trùng. |
| Tổng thời gian mọi thread = thời gian frame. | Thread chạy song song, sample overlap. | Đọc Timeline theo **cùng trục thời gian** và critical path. |
| Thấy wait marker lớn rồi bảo CPU algorithm chậm. | Thread có thể đang chờ VSync/GPU/job. | Xem thread liên quan, sync và GPU metrics. |
| Thấy marker `Rendering` lớn rồi khẳng định GPU chậm. | CPU render submission khác GPU shader execution. | Đo GPU frame time/capture khi có hỗ trợ. |
| Chọn frame spike nhưng tối ưu dựa trên Hierarchy của frame bình thường. | Chẩn đoán sai thời điểm. | Chọn đúng frame ở graph trước khi đổi view. |
| Sort theo GC Alloc rồi bỏ qua CPU ms. | Allocation và CPU time trả lời hai câu hỏi khác nhau. | Đánh giá cả hai, theo mục tiêu frame stability. |
| Chỉ xem Main Thread khi render thread/worker bị nghẽn. | Bỏ qua hàng đợi và dependency. | So các lanes song song. |
| Bật Deep Profile rồi coi timing là baseline. | Deep Profile thay đổi overhead và behavior. | Dùng để truy tìm nguyên nhân, đo lại thường. |
| Dùng fps trong Editor làm kết luận thiết bị. | EditorLoop, Scene view, hardware khác target. | Ghi Development Player, xác minh Release. |
| Một frame “đẹp” chứng minh tối ưu. | Phân bố frame có spike/biến động. | Lấy nhiều frame, median/p95 và A/B. |
| Thấy `GC.Alloc = 0` ở một child rồi nói cả subsystem không tạo rác. | Allocation có thể ở parent/caller hoặc frame khác. | Xem cây gốc, call site và nhiều frame. |
| Thay nhiều thứ cùng lúc rồi quy hết lợi ích cho một thay đổi. | Không kiểm soát biến. | Thử A/B **một nhóm thay đổi**, giữ Scene/output. |

**Quy tắc đọc:** **Timeline để tìm thời điểm/thread → Hierarchy để phân rã nhánh → Self/Calls/GC Alloc để đặt giả thuyết → đo A/B để kiểm chứng**. Đây là cách tránh tối ưu theo màu sắc biểu đồ.

## 15. Bài tập tự kiểm tra

Mỗi bài là một tình huống **độc lập**. Trả lời trước khi đọc phần tự đối chiếu.

### Bài 1 — Tổng thời gian lồng nhau

Một marker `Game.Tick` có Total **9 ms**; hai child lần lượt **6 ms** và **2 ms**, không có child khác. Self của `Game.Tick` bằng bao nhiêu? Có thể cộng 9 + 6 + 2 để báo tổng công việc không?

### Bài 2 — Số lời gọi

`AI.Scan` có Total **12 ms** và Calls **40**. Nếu giả sử các lời gọi tương tự nhau, thời gian trung bình một call xấp xỉ bao nhiêu? Cần view nào để kiểm một call đặc biệt chậm?

### Bài 3 — Song song

Worker A chạy job 7 ms, Worker B chạy job 5 ms và **cùng bắt đầu một thời điểm**, không có dependency. Có thể nói frame kéo dài thêm 12 ms chỉ vì hai job này không? Vì sao?

### Bài 4 — WaitForTargetFPS

Game giới hạn 60 FPS; CPU active 5 ms và GPU frame time 7 ms, nhưng Profiler frame elapsed gần 16,67 ms với `WaitForTargetFPS` dài. Đây có chắc là bottleneck không?

### Bài 5 — CPU hay GPU?

Main thread active 7 ms, render thread active 5 ms, GPU frame time 25 ms, mục tiêu 60 FPS, giả sử số đo đáng tin và không bị giới hạn bên ngoài. Nên điều tra phần nào trước? Có được kết luận chỉ từ `Camera.Render` CPU marker không?

### Bài 6 — GC phân tầng

`Lab.FrameWork` hiển thị 12.800 B GC Alloc, nhưng child `Lab.GridQuery` 0 B. Script tạo `new List` bên ngoài marker Query. Lỗi Profiler hay số liệu có thể hoàn toàn đúng?

### Bài 7 — FixedUpdate

Trong một frame có ba nhóm Physics FixedUpdate. Có nên lập tức kết luận “Collider của Enemy bị lỗi”? Nêu ít nhất ba thứ cần kiểm trước.

### Bài 8 — Deep Profiling

Một dev bật Deep Profile rồi thấy `Update` tăng từ 3 ms lên 9 ms. Có thể coi 9 ms là runtime production cost không? Cần đo lại bằng cách nào?

### Bài 9 — Kết quả A/B

Baseline có median **16 ms**, p95 **34 ms**; bản mới median **17 ms**, p95 **21 ms**, cùng thiết bị và nội dung. Phiên bản nào có thể cho cảm giác mượt hơn? Vì sao không quyết định chỉ bằng median?

### Bài 10 — Tối ưu đúng mục tiêu

Một script có 50 NPC, mỗi NPC tìm mục tiêu 20 lần/giây; nhiều call nhỏ làm Main Thread chậm. Bạn có thể đề xuất hai biện pháp giảm work nào ngoài “đổi List thành array”? Phải kiểm gameplay thế nào?

### Tự đối chiếu

1. **Bài 1:** Self = **9 − 6 − 2 = 1 ms**. Không cộng Total parent vào children vì bị đếm trùng.
2. **Bài 2:** **12/40 = 0,3 ms/call** nếu phân bố đều. Dùng **Raw Hierarchy hoặc Timeline** xem từng occurrence.
3. **Bài 3:** Không. Hai job song song có thể hoàn tất sau khoảng **7 ms** trên trục thời gian nếu không bị trì hoãn/dependency; cần xem critical path, chờ schedule và threads.
4. **Bài 4:** Không chắc. Có thể game đang chờ frame cap/VSync; CPU/GPU còn ngân sách. Kiểm target frame rate, VSync và active timings.
5. **Bài 5:** Ưu tiên **GPU** vì 25 ms vượt 16,67 ms. CPU `Camera.Render` chỉ đo phần CPU liên quan render submission, không phải GPU shader cost.
6. **Bài 6:** Có thể đúng. Allocation nằm ở **parent/self** trước khi vào `Lab.GridQuery`. Phải xem vị trí tạo List trong code.
7. **Bài 7:** Kiểm khung hình trước có bị chậm làm Physics bắt kịp không, `Time.fixedDeltaTime`/`maximumDeltaTime`, số Rigidbody/contacts và nội dung FixedUpdate/callbacks.
8. **Bài 8:** Không. Deep Profile làm tăng overhead; dùng nó để tìm call path rồi đo baseline bằng **Profiler bình thường trong Player**, thêm marker chọn lọc nếu cần.
9. **Bài 9:** Bản mới có thể **mượt hơn** vì p95 giảm mạnh dù median tăng 1 ms; kiểm thêm FPS cap, p99, cảm nhận và repeatability.
10. **Bài 10:** Giảm tần suất scan/throttling theo khoảng cách hoặc trạng thái AI, cache target/spatial partitioning, batch queries hoặc dùng perception zones; kiểm thời gian phản ứng AI, khả năng phát hiện player và không làm đổi luật gameplay.

## 16. Checklist và tài liệu tham khảo

- [ ] Đã xác định **FPS mục tiêu, frame-time budget, target device, graphics API, quality và resolution**.
- [ ] Capture từ **đúng Player/build** nếu cần kết luận thiết bị, tách EditorLoop khỏi PlayerLoop.
- [ ] Có nhiều frame ổn định và spike, không chỉ một ảnh chụp FPS.
- [ ] Đã **chọn frame cần phân tích** trước khi đọc Timeline/Hierarchy.
- [ ] Timeline được đọc theo thread và **cùng trục thời gian**, không cộng thời gian các worker song song.
- [ ] Đã phân biệt **Main Thread, Render Thread, Job Worker** và GPU frame time khi có.
- [ ] Sample có tên wait được xem là **điều kiện chờ**, không mặc định là CPU work.
- [ ] Hierarchy dùng đúng thread selector và hiểu **Total vs Self**, Calls và GC Alloc.
- [ ] Dùng Raw/Inverted Hierarchy khi aggregate che call spike hoặc nhiều call sites.
- [ ] Xác minh có thêm custom ProfilerMarker cho vùng gameplay chưa được instrument.
- [ ] `ProfilerMarker` được giữ static readonly và scope Auto đúng; không tạo label/chuỗi mới mỗi frame.
- [ ] Không dùng Deep Profile làm baseline; sau khi điều tra đo lại bằng cấu hình thường.
- [ ] GC Alloc được phân biệt với thời gian `GC.Collect`; tránh cấp phát lặp trong hot path.
- [ ] Khi nghi GPU-bound, đo GPU/Frame Timing/graphics capture theo hỗ trợ target.
- [ ] Tối ưu theo **critical path và tác động gameplay**, không chỉ dòng có màu/Total lớn nhất.
- [ ] Các phép so A/B giữ cố định Scene, Camera, số đối tượng, quality, profiler settings và target.
- [ ] Kết quả được báo bằng **median/p95, CPU active, GPU ms nếu có, GC/frame, số Calls** cùng điều kiện đo.
- [ ] Sau thay đổi, đã xác nhận kết quả logic của trò chơi và thử lại trên build thiết bị đích.

### Tài liệu Unity chính thức

- [Unity 6 — CPU Usage Profiler module introduction](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/cpu/introduction): Timeline, Hierarchy, Inverted/Raw Hierarchy và phân biệt thread.
- [Unity 6 — CPU Usage Profiler module reference](https://docs.unity.com/en-us/engine/6000.6/manual/analysis/profiler/visualizing-data/cpu/cpu): các cột Total, Self, Calls, GC Alloc, Time ms.
- [Unity 6 — Profiler markers reference](https://docs.unity.com/en-us/engine/6000.5/manual/analysis/profiler/markers): `PlayerLoop`, script/render/wait markers và cách diễn giải.
- [Unity 6 — Build Profiles Profiler settings](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/profiler/profiling-applications/build-settings-reference): Development Build, Autoconnect Profiler, Deep Profiling Support.
- [Unity Scripting API — Unity.Profiling.ProfilerMarker](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.html): đặt marker trong mã.
- [Unity Scripting API — ProfilerMarker.Auto](https://docs.unity3d.com/ScriptReference/Unity.Profiling.ProfilerMarker.Auto.html): scope tự động Begin/End.
- [Unity 6 — Frame Timing API counter reference](https://docs.unity.com/en-us/engine/6000.3/manual/analysis/graphics-performance-profiling/profile-rendering/frame-timing-manager/counter-reference): phân biệt CPU Total, Main Thread Active và GPU frame time.

**Ghi nhớ:** **Timeline trả lời “công việc diễn ra khi nào và trên thread nào?”; Hierarchy trả lời “nhánh marker nào tốn Total/Self, gọi bao nhiêu lần và cấp phát bao nhiêu?”**. Một wait marker dài có thể là CPU đang đợi GPU/VSync; một Total lớn có thể chỉ là parent của nhiều child; nhiều worker hoạt động song song không được cộng như thời gian nối tiếp.

Trong **GAME_UNITY**, quy trình hiệu quả nhất là **đo Player trên thiết bị đích → chọn frame và critical path → đọc Timeline → phân rã Hierarchy → thêm marker khi thiếu chi tiết → thay một điều kiện → so A/B và kiểm lại gameplay**. Hiểu đúng cấu trúc frame giúp bạn tối ưu thứ thực sự giới hạn chất lượng trò chơi, thay vì sửa một con số lớn nhưng không làm frame mượt hơn.
