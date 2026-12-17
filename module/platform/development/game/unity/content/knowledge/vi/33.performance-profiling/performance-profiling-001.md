# Xác định mục tiêu FPS, frame time và ngân sách theo thiết bị

## 1. Vì sao “game chạy 60 FPS” chưa phải một yêu cầu đủ rõ?

Một game Unity có thể hiển thị **60 FPS** trong Editor trên máy phát triển nhưng chỉ đạt 30–45 FPS trên điện thoại, tụt xuống 20 FPS khi có nhiều hiệu ứng và nóng máy sau 15 phút. Ngược lại, cố đẩy tất cả thiết bị lên 120 FPS có thể làm điện thoại nóng, hao pin và cắt giảm chất lượng hình ảnh không cần thiết.

Để tối ưu một dự án, trước hết cần định nghĩa **thiết bị nào**, **cảnh gameplay nào**, **mục tiêu trải nghiệm gì** và **mức dao động frame time chấp nhận được**. Một chỉ số FPS trung bình không mô tả đầy đủ hiện tượng giật, độ trễ input hoặc frame bị bỏ lỡ.

Trong module `GAME_UNITY`, bài học này thuộc chương **Đo hiệu năng**. Các phần Scene, GameObject, Prefab, C# và MonoBehaviour, vật lý, animation, UI, âm thanh, quản lý tài nguyên và render pipeline đều cùng dùng ngân sách CPU/GPU/bộ nhớ của thiết bị đích. Bài sẽ xây một hợp đồng hiệu năng có thể đo và một quy trình thiết lập ngân sách trước khi tối ưu code.

Sau bài học, bạn có thể:

1. Quy đổi FPS ↔ frame time chính xác và phân biệt **thời gian thực thi** với **thời gian chờ**.
2. Đặt mục tiêu 30/60/90/120 FPS theo loại game, màn hình, nhiệt và mức thiết bị.
3. Phân bổ ngân sách cho main thread, render thread, GPU và các hệ thống gameplay mà **không cộng sai CPU với GPU**.
4. Đọc P50/P95/P99 frame time, stutter, spike và số frame vượt ngưỡng.
5. Lập kịch bản đo có thể lặp lại trên Unity Profiler và Player build.
6. Viết một thành phần C# thu thập frame interval để hỗ trợ QA; biết giới hạn của số liệu này.

## 2. FPS và frame time: hai đơn vị của cùng một nhịp khung hình

**FPS (frames per second)** là số khung hình hiển thị/hoàn tất trong một giây. **Frame time** là khoảng thời gian tính bằng mili-giây (ms) cho mỗi khung hình theo định nghĩa đo.

```text
Frame budget (ms) = 1000 / Target FPS
Equivalent throughput FPS ≈ 1000 / Average frame interval (ms)
```

| Mục tiêu | Ngân sách mỗi frame | Bối cảnh tham khảo |
| ---: | ---: | --- |
| 24 FPS | 41,67 ms | Một lựa chọn rất đặc thù; thường không phù hợp gameplay hành động cần phản hồi nhanh. |
| 30 FPS | 33,33 ms | Thiết bị yếu hơn, game ít đòi hỏi phản xạ hoặc chế độ tiết kiệm pin. |
| 40 FPS | 25,00 ms | Chỉ hữu ích nếu màn hình/hệ thống có nhịp hiển thị phù hợp; không mặc định hoạt động trên mọi thiết bị. |
| 60 FPS | 16,67 ms | Mốc phổ biến của gameplay cần phản hồi mượt. |
| 90 FPS | 11,11 ms | Thiết bị và màn hình tần số cao có hỗ trợ, game có nhu cầu. |
| 120 FPS | 8,33 ms | Game nhạy input và phần cứng/thermal đủ mạnh; ngân sách rất chặt. |

**Ví dụ:** ở 60 FPS, toàn bộ quá trình tạo một frame phải đạt nhịp khoảng 16,67 ms. Nếu một frame mất 25 ms thì nó đã vượt mục tiêu 60 FPS; `1000/25 = 40 FPS` là tốc độ tương đương nếu các frame đều mất 25 ms.

### Màn hình 120 Hz không bảo đảm game chạy 120 FPS

**Hz** là số lần màn hình làm mới mỗi giây, còn FPS là nhịp game cung cấp frame. Màn hình 120 Hz có thể hiển thị một game 60 FPS bằng cách lặp lại một frame qua nhiều lần refresh. Tần số màn hình, VSync, giới hạn FPS, lịch trình của OS, dynamic refresh và công suất phần cứng cùng ảnh hưởng tới kết quả.

Một game yêu cầu 60 FPS nhưng đang chạy trên một chế độ màn hình 90 Hz **không được mặc định** giữ nhịp 60 hoàn hảo. Với một số nền tảng và cơ chế giới hạn frame, các mốc FPS đạt được phụ thuộc ước số/timing của tần số quét. Vì vậy hãy xác nhận **refresh mode thực tế và frame pacing trong Player build**, thay vì chỉ thấy người dùng chọn “60” trong menu.

### FPS trung bình có thể che một cú giật rất rõ

Xét một phép thử có 100 frame:

- 90 frame mất 16 ms mỗi frame.
- 10 frame mất 40 ms mỗi frame.

```text
Total = 90 × 16 + 10 × 40 = 1.840 ms
Average = 1.840 / 100 = 18,4 ms/frame
Throughput ≈ 1000 / 18,4 = 54,35 FPS
Median (P50) = 16 ms
P95 frame time = 40 ms
```

Người dùng có thể nhìn thấy những frame 40 ms như giật, dù con số trung bình khoảng 54 FPS. **P95 frame time** ở đây là 40 ms, cho thấy ít nhất một phần đáng kể frame nằm ở phía chậm. Khi báo cáo, đừng chỉ ghi “FPS trung bình 54”.

**Chú ý toán học:** `1000 / trung bình frame time` không giống **trung bình của các giá trị `1000/frameTime` theo từng frame**. Với phép đo throughput, phải dùng tổng thời gian/số frame hoặc trung bình frame interval cùng định nghĩa đo.

## 3. Chọn mục tiêu FPS từ yêu cầu sản phẩm và thiết bị

Không có một mức FPS tối ưu cho mọi game. Một game giải đố offline dùng nhiều thời gian suy nghĩ có thể ưu tiên pin và nhiệt; một game chiến đấu nhịp nhanh cần độ trễ input thấp hơn, đặc biệt khi điều khiển bằng chuột hoặc gamepad.

### 3.1. Bốn câu hỏi trước khi chốt ngân sách

1. **Trải nghiệm:** game cần phản xạ chính xác và camera quay nhanh, hay là idle/puzzle/chiến thuật?
2. **Nền tảng:** Android/iOS, PC, console hoặc thiết bị XR? Các nền tảng có chính sách đồng bộ khung hình và năng lực CPU/GPU khác nhau.
3. **Thiết bị thấp nhất:** CPU, GPU, RAM, tốc độ lưu trữ và refresh rate nhỏ nhất nào thực sự nằm trong phạm vi hỗ trợ?
4. **Hoàn cảnh tải xấu nhất:** combat 30 NPC, camera thấy nhiều particles, UI mở, Scene streaming, save game, hoặc sau 15 phút khi máy nóng?

### 3.2. Ví dụ bảng mục tiêu theo nhóm thiết bị

| Nhóm mục tiêu minh họa | Mức FPS dự kiến | Điều kiện để chấp nhận |
| --- | --- | --- |
| Mobile cấu hình thấp | 30 FPS ổn định | Chơi combat đông vẫn rõ tín hiệu; không có hitch nghiêm trọng; máy không nóng quá ngưỡng sản phẩm. |
| Mobile trung bình | 60 FPS nếu đủ headroom; có phương án 30 | Chạy lâu không tụt nhịp do thermal; giảm hiệu ứng thứ cấp có chủ đích. |
| Mobile cao cấp/màn hình tần số cao | 60 hoặc 90/120 khi thật sự có lợi | Bản build thực đạt nhịp và pin/nhiệt chấp nhận được; cung cấp lựa chọn chất lượng. |
| Desktop gamepad/chuột | 60 FPS baseline; cho phép cao hơn theo màn hình | Không bị khóa ở một mức FPS tùy tiện; kiểm tra VSync, input latency và các GPU mục tiêu. |
| XR/VR | Theo yêu cầu headset và runtime tương ứng | Nhịp thấp hoặc sai frame pacing có thể gây khó chịu; không dùng bảng mobile phổ thông để kết luận. |

Các giá trị trên là **ví dụ thiết kế**, không phải cam kết hiệu năng của Unity hay yêu cầu bắt buộc cho mọi game. Với thiết bị không giữ được 60 FPS, cần quyết định rõ **hạ chất lượng để giữ 60**, **chọn 30 ổn định**, hay **đổi danh sách thiết bị hỗ trợ**, thay vì để tốc độ dao động liên tục giữa hai ngưỡng.

### Tránh đặt mục tiêu chỉ theo máy của lập trình viên

Máy phát triển có thể dư tài nguyên rất nhiều và chạy Unity Editor với đường render khác Player. Ngay cả trên cùng PC, Editor overhead, Scene View, logging và Deep Profiling thay đổi kết quả đo. Mục tiêu phải xuất phát từ **thiết bị đích và build đại diện phát hành**; Editor dùng để tìm nguyên nhân và phát triển, không phải bằng chứng cuối.

## 4. Frame budget không phải một tổng CPU + GPU

Một frame đi qua nhiều tầng: đọc input, MonoBehaviour, Physics, Animation, cập nhật UI/Scene, chuẩn bị draw calls, gửi lệnh render, GPU raster/shading/post-processing rồi đưa ảnh ra màn hình. CPU và GPU thường **làm việc chồng lấp/pipeline** qua các frame. Do đó không thể lấy **CPU frame time + GPU frame time** làm tổng frame time một cách máy móc.

```mermaid
flowchart LR
    I[Input / MonoBehaviour / AI] --> P[Physics / Animation / UI]
    P --> R[Render preparation - CPU]
    R --> Submit[Submit commands]
    Submit --> GPU[GPU: geometry / lighting / post]
    GPU --> Present[Presentation / VSync]
    Wait[CPU-GPU synchronization / Wait] --> Present
```

Trong một số cấu hình, GPU xử lý frame N trong khi CPU đang chuẩn bị frame N+1. Hiệu năng bền vững thường bị giới hạn bởi **đoạn tốn thời gian nhất của đường xử lý**, cộng các chi phí phụ thuộc, đồng bộ và pacing, chứ không đơn giản là tổng mọi con số profiler.

### 4.1. Ba ngân sách phải theo dõi

| Ngân sách | Điều thể hiện | Ví dụ công cụ |
| --- | --- | --- |
| **CPU main-thread** | Script Update, một phần Physics/Animation, UI, render preparation, load và phối hợp các job | Unity Profiler CPU Usage/Timeline, custom ProfilerMarker. |
| **Render thread/worker/Job System** | Render submission, batch/driver work hoặc job đa luồng theo pipeline | CPU Timeline trên Player, marker worker và render thread. |
| **GPU frame time** | Vertex/fragment/compute, transparency/overdraw, shadows, post, render targets và băng thông | GPU Profiler khi hỗ trợ, Android GPU Inspector/Xcode GPU tools/RenderDoc theo thiết bị. |

**Không đặt CPU budget 16,67 ms rồi GPU budget = 0** chỉ vì “đã dùng hết 16,67 ms”; CPU và GPU có ngân sách riêng. Nhưng cũng không cho rằng mỗi bên có thể dùng 16,67 ms hết cỡ mà sẽ không có rủi ro: đồng bộ, OS, render-ahead, frame pacing và nhiệt vẫn gây spike.

### 4.2. Ví dụ phân bổ cho mục tiêu 60 FPS

Giả sử dự án muốn giữ **vùng đệm** để chịu tải ngẫu nhiên. Nhóm chọn ngân sách tham khảo **11 ms cho công việc trên main thread** và **12 ms GPU**, thay vì tiêu hết 16,67 ms ngay trong Scene thử nghiệm.

| Hạng mục CPU (minh họa) | Ngân sách |
| --- | ---: |
| Gameplay C#/AI/input | 3,0 ms |
| Physics và gameplay collision | 2,0 ms |
| Animation/Animator | 1,5 ms |
| Render preparation/submit trên main thread | 2,0 ms |
| UI và quản lý giao diện | 1,5 ms |
| Logic khác/bảo trì khung hình | 1,0 ms |
| **Tổng công việc CPU main-thread mục tiêu** | **11,0 ms** |

| Hạng mục GPU (minh họa) | Ngân sách |
| --- | ---: |
| Opaque geometry/material shading | 4,0 ms |
| Shadow và lighting | 2,0 ms |
| Transparent particles/VFX | 2,0 ms |
| Post-processing | 2,0 ms |
| UI/compositing | 1,5 ms |
| GPU work khác | 0,5 ms |
| **Tổng công việc GPU mục tiêu** | **12,0 ms** |

Trong ví dụ, headroom danh nghĩa tới mốc 16,67 ms là **5,67 ms ở main thread** và **4,67 ms ở GPU**. Đây là mô hình quản lý dự án, **không phải giới hạn vật lý cố định cho từng hệ Unity**. CPU render thread, Job System, audio thread và sync vẫn cần được đo và có ngân sách/cảnh báo riêng nếu chúng trở thành đường găng.

**Bẫy cộng nhầm:** nếu Profiler cho `Physics.Simulate = 2 ms` và `PlayerLoop = 10 ms`, không được mặc định cộng thành 12 ms nếu Physics đã là **mẫu con** của PlayerLoop. Đọc cây hierarchy và Timeline để tránh đếm lặp.

## 5. Chọn ngân sách thích ứng với tải và chất lượng

Ngay cả trên một máy, ngân sách có thể bị dùng bởi những kịch bản khác nhau:

| Kịch bản | Nguy cơ ưu tiên | Quyết định kiến trúc trước khi tối ưu |
| --- | --- | --- |
| Level yên tĩnh | GPU shading/lighting cơ sở; CPU nhàn | Đo baseline, không tối ưu AI không hoạt động. |
| 40 NPC combat | AI, Animation, Physics, spawn SFX/VFX | Giới hạn đồng thời, tần suất suy nghĩ, batching hành vi. |
| Boss nhiều particle | GPU overdraw và postprocessing | LOD particle, giảm diện tích lớp transparent, giữ telegraph quan trọng. |
| Mở inventory 1.000 vật phẩm | UI rebuild/layout/binding, texture icon | Virtualize list, atlas/asset load, cập nhật theo thay đổi. |
| Đi qua cửa load Scene | Instantiate, deserialize, asset loading, GC, shader warmup | Preload/caching/pooling, chia công việc qua nhiều frame khi cần. |
| Chạy 15 phút trên mobile | Thermal throttling, pin và RAM pressure | Giữ headroom, chọn tier chất lượng và thử sustained performance. |

**Không có nghĩa càng giảm FPS càng tốt.** Giảm FPS mục tiêu thường giảm số lần cập nhật render trong một số thiết kế và có thể tiết kiệm pin, nhưng logic theo `FixedUpdate`, âm thanh, network, background jobs và tốc độ tải không tự giảm cùng một tỷ lệ. Tương tự, bật Dynamic Resolution có thể giúp GPU-bound nhưng ít giúp khi CPU đang nghẽn vì AI/Physics.

### Định nghĩa “sustained” rõ ràng

Một bài đo dài cần ghi:

- Thời gian chạy liên tục (ví dụ 20 phút), các trạng thái combat xen kẽ.
- Nhiệt độ/điều kiện môi trường nếu có công cụ cho phép đo, trạng thái sạc và chế độ tiết kiệm pin.
- Nhiệt/clock/performance state trước và sau phần chơi khi công cụ nền tảng có thể cung cấp.
- P50, P95, P99, số frame vượt budget **theo từng giai đoạn**: phút 0–5, 5–10, 10–20.
- Có giữ visual quality và phản hồi gameplay khi adaptive quality thay đổi hay không.

Lượt đo đầu với máy nguội thường **không đại diện** cho buổi chơi kéo dài.

## 6. Hiểu giới hạn FPS của Unity và tần số quét màn hình

### 6.1. `Application.targetFrameRate` và `QualitySettings.vSyncCount`

Hai thiết lập này liên quan nhịp trình bày frame nhưng có quy tắc theo nền tảng:

- `Application.targetFrameRate` đặt **mục tiêu giới hạn** FPS, không phải bảo đảm tốc độ thực tế. Khi máy quá tải, FPS có thể thấp hơn.
- `QualitySettings.vSyncCount` liên quan đồng bộ theo nhịp làm mới của màn hình trong những nền tảng hỗ trợ. Trên desktop, VSync được bật có thể khiến `Application.targetFrameRate` không quyết định tốc độ như dự kiến.
- Trên thiết bị mobile thông dụng, Unity có cơ chế quản lý khác; `vSyncCount` thường không phải công cụ chính để chọn FPS mobile. `targetFrameRate` và refresh mode/OS có thể quyết định các mốc nhịp thực tế.
- `Application.targetFrameRate = -1` có nghĩa để hệ thống/Unity chọn mặc định tùy nền tảng; không suy rằng nó luôn là “unlimited” trên mobile.

**Không đổi giới hạn frame lúc đang lấy benchmark mà không ghi lại.** Một phép đo **capped** nhằm xác nhận trải nghiệm phát hành; một phép đo **uncapped/benchmark** nhằm xem headroom và nút thắt. Hai số liệu không trực tiếp thay thế nhau.

Ví dụ cấu hình minh họa trong một dự án muốn ưu tiên 30 FPS trên Android/iOS và 60 FPS desktop khi VSync đã được xử lý bằng cấu hình riêng:

```csharp
using UnityEngine;

public sealed class PlatformFrameRatePolicy : MonoBehaviour
{
    [SerializeField, Range(15, 120)] private int mobileTarget = 30;
    [SerializeField, Range(15, 240)] private int desktopTarget = 60;

    private void Awake()
    {
#if UNITY_ANDROID || UNITY_IOS
        Application.targetFrameRate = mobileTarget;
#else
        // Desktop: xem cả QualitySettings.vSyncCount.
        Application.targetFrameRate = desktopTarget;
#endif
    }
}
```

**Giới hạn:** script chỉ đặt **mục tiêu**, không ép refresh rate hiển thị, không hạ GPU load và không chỉnh `QualitySettings.vSyncCount`. Trên desktop có VSync bật, thay `targetFrameRate` có thể không có hiệu quả mong muốn. Trên mobile, mốc FPS thực có thể bị làm tròn/giới hạn theo cách OS và màn hình đồng bộ; kiểm tra trên thiết bị thật. Việc đổi refresh rate bằng API nền tảng nếu cần là bước thiết kế bổ sung, không phải trách nhiệm của script minh họa.

### 6.2. Vì sao thấy 16,67 ms nhưng GPU vẫn nhàn?

Khi frame được giới hạn ở 60 FPS, CPU có thể dành thời gian chờ `WaitForTargetFPS` hoặc VSync; GPU có thể xử lý scene trong 6 ms rồi chờ trình bày. Đừng tối ưu một marker **WaitForTargetFPS** như thể đó là 10 ms C# code chậm.

Trong Unity Profiler, các vùng chờ như `Gfx.WaitForPresentOnGfxThread`, `WaitForTargetFPS` và những marker đồng bộ khác có thể biểu thị pacing hoặc nút thắt GPU tùy phiên bản/pipeline. Hãy đối chiếu **CPU Timeline**, **GPU time**, VSync và phép đo uncapped để tìm công việc thực.

**Ví dụ:**

- Main-thread work 7 ms, GPU 9 ms, frame interval 16,67 ms: nhiều khả năng đang đạt giới hạn 60 và có thời gian chờ.
- Main-thread work 18 ms, GPU 8 ms, frame interval 20–33 ms: nghi CPU-bound hoặc frame pacing đang trượt.
- Main-thread work 9 ms, GPU 23 ms, frame interval 23–33 ms: nghi GPU-bound.

Các dòng trên là **dấu hiệu để đặt giả thuyết**, không phải công thức dự báo FPS tuyệt đối vì frame pipelining và đồng bộ phức tạp hơn.

## 7. Cách đo P50, P95, P99 và frame spike

### 7.1. Thống nhất thuật ngữ

| Chỉ số | Ý nghĩa | Dễ hiểu sai ở đâu |
| --- | --- | --- |
| **Average frame interval** | Tổng thời gian chia số frame; phản ánh throughput trong cửa sổ đo | Một vài hitch có thể bị trung bình che mất. |
| **P50 frame time** | Khoảng giữa phân phối; một nửa frame không chậm hơn ngưỡng này | Không nói gì về những frame tệ nhất. |
| **P95 frame time** | Khoảng 95% frame có time ≤ ngưỡng theo cách tính percentile đã chọn | Cần đủ mẫu; ngưỡng cao nghĩa là tail chậm. |
| **P99 frame time** | Khoảng 99% frame nằm ≤ ngưỡng | Vẫn có thể bỏ sót một cú giật hiếm gặp; ghi thêm worst frame. |
| **Worst frame** | Frame có interval lớn nhất trong bài đo | Có thể là sự kiện hợp lệ (load Scene); cần gắn nhãn. |
| **% over budget** | Tỷ lệ frame có time vượt ngưỡng FPS đích | Cần định nghĩa tolerance và cách bỏ warm-up. |
| **1% low FPS** | Một cách biểu đạt hiệu năng phần đuôi chậm, cách tính phụ thuộc công cụ | Không đồng nhất máy móc với `1000/P99` nếu phần mềm dùng trung bình nhóm frame chậm nhất. |

### Percentile phải tính trên frame time, không đảo tên chỉ số

Nếu sắp xếp frame time tăng dần, có thể dùng **nearest-rank** làm quy ước học tập: phần tử tại vị trí `ceil(p × N)` theo thứ tự một-bắt-đầu. Ví dụ 100 frame, 10 frame 40 ms nằm ở cuối; P95 = 40 ms. Với các thư viện khác, cách nội suy percentile có thể khác; báo rõ định nghĩa để hai báo cáo so được.

**Đối tượng đo đúng:** nếu cần đo khung hình xuất ra màn hình, `Time.unscaledDeltaTime` cung cấp một **ước lượng frame interval trên main thread** theo vòng Update; nó không tự tách CPU/GPU, thời gian hiển thị thật hoặc độ trễ input đến photon. GPU frame time cần công cụ khác.

### Khi nào một frame vượt ngưỡng?

Nếu mục tiêu 60 FPS, ngân sách là 16,67 ms. Một quy ước nội bộ có thể coi frame `> 16,67 ms` là vượt ngân sách. Nhưng **sai số đồng hồ, VSync, refresh mode và cách đo** có thể làm frame dao động vài phần nghìn ms; nên ghi nguyên số đo và có một **tolerance được định nghĩa trước** khi dùng ngưỡng làm điều kiện CI. Không thay tolerance sau khi thấy kết quả để “đẩy” bài thử thành PASS.

## 8. Ví dụ C#: thu thập frame interval mà không cấp phát mỗi frame

Script `FrameBudgetSampler.cs` lưu tối đa **900 frame interval** sau giai đoạn warm-up. Nó dùng một mảng vòng và chỉ tạo bản sao/sắp xếp khi người dùng yêu cầu báo cáo; tránh log và cấp phát string trong mỗi `Update`.

### `FrameBudgetSampler.cs`

```csharp
using System;
using UnityEngine;

public sealed class FrameBudgetSampler : MonoBehaviour
{
    [SerializeField, Range(15, 240)] private int targetFps = 60;
    [SerializeField, Min(0f)] private float warmupSeconds = 5f;
    [SerializeField, Min(120)] private int sampleCapacity = 900;

    private float[] frameMs;
    private float startedAt;
    private int count;
    private int next;

    private void Awake()
    {
        frameMs = new float[Mathf.Max(120, sampleCapacity)];
    }

    private void OnEnable()
    {
        startedAt = Time.realtimeSinceStartup;
        count = 0;
        next = 0;
    }

    private void Update()
    {
        if (Time.realtimeSinceStartup - startedAt < warmupSeconds)
            return;

        float milliseconds = Time.unscaledDeltaTime * 1000f;
        if (milliseconds <= 0f) return;

        frameMs[next] = milliseconds;
        next = (next + 1) % frameMs.Length;
        if (count < frameMs.Length) count++;
    }

    [ContextMenu("Report Frame Budget")]
    public void Report()
    {
        if (frameMs == null || count < 120)
        {
            Debug.LogWarning("Chưa đủ 120 frame sau warm-up.", this);
            return;
        }

        // Tạo bản sao CHỈ khi báo cáo; mảng gốc vẫn ghi tiếp.
        var sorted = new float[count];
        Array.Copy(frameMs, sorted, count);
        Array.Sort(sorted);

        float budgetMs = 1000f / targetFps;
        double sum = 0;
        int overBudget = 0;
        for (int i = 0; i < count; i++)
        {
            float ms = sorted[i];
            sum += ms;
            if (ms > budgetMs) overBudget++;
        }

        double mean = sum / count;
        double overPercent = 100.0 * overBudget / count;

        Debug.Log(
            $"FPS target={targetFps}, budget={budgetMs:F2} ms; " +
            $"samples={count}, mean={mean:F2} ms, " +
            $"throughput~{1000.0 / mean:F1} FPS; " +
            $"P50={Percentile(sorted, 0.50f):F2}, " +
            $"P95={Percentile(sorted, 0.95f):F2}, " +
            $"P99={Percentile(sorted, 0.99f):F2}, " +
            $"worst={sorted[count - 1]:F2} ms, " +
            $"overBudget={overPercent:F1}%", this);
    }

    private static float Percentile(float[] sorted, float p)
    {
        int index = Mathf.CeilToInt(p * sorted.Length) - 1;
        return sorted[Mathf.Clamp(index, 0, sorted.Length - 1)];
    }
}
```

### Cách dùng và đọc kết quả

1. Gắn `FrameBudgetSampler` lên một GameObject chuyên cho **QA**, không đặt lên mọi Enemy.
2. Chọn `targetFps` đúng với **mục tiêu của kịch bản**, không nhất thiết trùng FPS đang quan sát.
3. Nhấn Play/Player build, chạy camera path và tình huống combat đã định trước, **bỏ qua 5 giây warm-up**.
4. Sau khi đã thu ít nhất 120 frame, gọi `Report()` từ một nút QA UI hoặc Inspector Context Menu khi phù hợp. Trên mobile, dùng nút Debug UI vì Context Menu của Editor không có trong Player.
5. Ghi log cùng **thiết bị, chất lượng, resolution, trạng thái nhiệt, cảnh và số NPC**. Thời gian lấy mẫu là phần trăm của cửa sổ gần nhất tối đa 900 frame; không gộp các scene khác nhau mà không phân loại.

**Cảnh báo giới hạn mẫu:**

- `Time.unscaledDeltaTime` mô tả khoảng thời gian giữa các lần cập nhật frame của game, có thể gồm VSync, limiter, OS scheduling và những sự kiện tạm dừng ngắn. Nó không phải **thời gian CPU main thread**, cũng không phải **GPU time**; không dùng nó để gắn nhãn CPU-bound/GPU-bound.
- Mảng vòng giữ **N frame gần nhất**, không phải toàn bộ buổi chơi. Báo cáo khi cần theo cửa sổ có cùng kịch bản; để theo dõi 20 phút, ghi tóm tắt theo từng đoạn thay vì giữ vô hạn frame trong RAM.
- `OnEnable` reset mẫu; bật/tắt GameObject trong lúc đo sẽ bỏ lịch sử. Dữ liệu pause/background có thể tạo interval rất lớn; cần **ghi nhãn** thay vì âm thầm xóa spike bất lợi.
- Báo cáo tạo một mảng, sắp xếp và ghi log nên có thể tạo spike tại frame báo cáo; **không** tính chính frame đó vào kết luận workload nếu nó làm sai kịch bản. Chỉ gọi sau khi thu xong hoặc tạm dừng phép đo.
- Đây là công cụ QA sơ cấp. Muốn đo GPU/CPU sâu, dùng Unity Profiler và công cụ GPU nền tảng. Không kết luận chất lượng 60 FPS chỉ từ vài trăm frame trong Editor.

## 9. Dùng Unity Profiler để tìm nơi tiêu ngân sách

Một phép đo đầy đủ tối thiểu cần **CPU Usage**, **GPU Usage/GPU time** khi được hỗ trợ, **Rendering** và **Memory**. Trong một số bài toán cần xem thêm **Physics**, **Audio** và **UI Toolkit/uGUI**.

### 9.1. Quy trình ghi trace

1. **Build & Run** một Player build cho thiết bị đích, bật Development Build + Autoconnect Profiler khi điều tra. Đặt đúng scene/camera path.
2. Mở **Window → Analysis → Profiler** (menu có thể khác theo phiên bản), chọn Player thay vì Editor.
3. Trong CPU Usage, xem **Timeline** để biết main thread, render thread và job workers đang làm việc hoặc chờ nhau ở đâu.
4. Trong Rendering/GPU, tìm GPU frame time, số draw calls/set pass, shadows, transparents, postprocessing tùy pipeline. Nếu GPU profiling không khả dụng, dùng công cụ GPU của nền tảng.
5. Bật **Deep Profiling** chỉ khi cần điều tra C# chi tiết và chấp nhận overhead; không so kết quả Deep Profile với build phát hành như các phép đo tương đương.
6. Gắn nhãn trace: build ID, Unity version, render pipeline, graphics API, thiết bị, resolution/render scale, scene, target FPS, vSync, thời điểm combat.

### CPU Profiler: đừng nhìn tên marker rồi đoán ngay nguyên nhân

| Dấu hiệu | Giả thuyết ưu tiên | Phép kiểm chứng |
| --- | --- | --- |
| `BehaviourUpdate`/script markers cao | C# Update, AI, duyệt danh sách, allocations | Custom ProfilerMarker quanh hệ cụ thể, thử tắt feature một lần. |
| `Physics.Simulate` cao | Collider phức tạp, số Rigidbody/contacts, timestep | Giảm contacts/solver hoặc đối tượng thử, theo dõi FPS và va chạm gameplay. |
| Animator/Animation cao | Nhiều Animator, rig phức tạp, layer/IK | So số nhân vật và LOD animation, kiểm tra tính đúng hình. |
| Canvas rebuild cao khi mở inventory | Layout, text, tạo quá nhiều Graphic/GameObject | Thử UI virtualization/pool, giảm layout dirty. |
| GC.Collect hoặc allocation spike | Tạo string/list, Instantiate/Destroy, boxing | Theo dõi GC Alloc, pooling và kiểm tra API gây cấp phát. |
| `WaitForTargetFPS` cao | Frame đã bị giới hạn | Kiểm tra FPS target/VSync, không “tối ưu” bằng cách xóa game logic. |
| `Gfx.WaitForPresent...` cao | Có thể chờ GPU/present/VSync tùy pipeline | So GPU timing và capped/uncapped trace trước khi kết luận. |

**Đồng bộ quan trọng:** worker thread có 8 ms job **không có nghĩa main thread phải chờ đủ 8 ms** nếu công việc song song và hoàn thành trước điểm đồng bộ. Ngược lại, một job chỉ 2 ms có thể chặn main thread nếu bắt đầu quá muộn và chạm đúng dependency.

### GPU Profiler: nhìn theo diện tích và pass

| GPU cost | Nguồn thường gặp | Phép thử A/B |
| --- | --- | --- |
| Opaque shading | Nhiều pixel, texture sample, shader phức tạp | Đổi material test Unlit, giảm shader features, giữ geometry/camera path. |
| Shadow | Bóng realtime, cascade, độ phân giải shadow map | Tắt shadow hoặc giảm setting một cấp, so hình và GPU ms. |
| Transparencies | Particles/UI trong suốt, overdraw | Giảm size/lớp hạt; không chỉ giảm hạt sống. |
| Post-process | Bloom, ambient occlusion, motion blur, color grading | Tắt từng hiệu ứng; so GPU time và chất lượng. |
| Render scale | Số pixel của render target | Thử 0,8 và 1,0 trong cùng Scene, xem CPU hay GPU đổi. |
| Compute/VFX Graph | Buffer, dispatch và GPU simulation | Giảm số hạt hoặc update rate, đo tổng GPU không chỉ draw calls. |

**Không có một “mẹo thần kỳ” giảm cả CPU và GPU.** Nếu GPU chiếm 23 ms ở mục tiêu 60 FPS, giảm tần suất AI trên main thread từ 5 xuống 3 ms có thể không nâng FPS đáng kể. Ngược lại, giảm render scale ít giúp khi CPU phải xử lý hàng trăm AI.

## 10. Gắn ProfilerMarker vào code gameplay để quy trách nhiệm

Unity cung cấp `ProfilerMarker` để đặt vùng đo trong C#. Marker không sửa logic gameplay; nó giúp nhóm thấy chính xác các đoạn quan trọng trên CPU Timeline khi profiling.

### `WaveSpawner.cs` — minh họa một vùng đo

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class WaveSpawner : MonoBehaviour
{
    private static readonly ProfilerMarker SpawnMarker =
        new ProfilerMarker("GAME_UNITY.SpawnWave");

    [SerializeField] private GameObject enemyPrefab;
    [SerializeField, Min(0)] private int enemiesPerWave = 10;

    [ContextMenu("Spawn Test Wave")]
    public void SpawnTestWave()
    {
        if (enemyPrefab == null) return;

        using (SpawnMarker.Auto())
        {
            for (int i = 0; i < enemiesPerWave; i++)
            {
                Vector3 position = transform.position +
                    new Vector3(i * 1.5f, 0f, 0f);
                Instantiate(enemyPrefab, position, Quaternion.identity);
            }
        }
    }
}
```

Trong bài stress test, gọi `SpawnTestWave()` một lần rồi tìm marker **GAME_UNITY.SpawnWave** trong Profiler. Đo phần khởi tạo Prefab, Component và việc sinh đối tượng; việc **chúng chạy AI/Physics trong những frame sau** lại là chi phí khác.

**Giới hạn:** code cố ý `Instantiate` để **tạo tình huống đo**, không khuyến nghị spawn vô hạn trong bản game thật. Một hệ sản xuất có thể dùng object pooling, giới hạn số quái đồng thời và chia spawn qua nhiều frame; đo cả lúc pool được prewarm và lúc pool tái sử dụng.

ProfilerMarker nên bao quanh công việc có ý nghĩa và không bị lồng vào hàng nghìn vùng siêu nhỏ khi không cần thiết. Các marker là công cụ quan sát, **không phải API tự tăng tốc** game.

## 11. Phân biệt số liệu FPS, CPU/GPU time và cảm nhận người chơi

Một game giữ FPS nhưng input có thể trễ bởi buffer/frame queue. Một game giữ CPU time tốt nhưng đơ khi load Scene. Một UI phản hồi nhanh có thể được render chậm nếu GPU quá tải. Vì vậy ngoài FPS nên kiểm tra:

- **Frame pacing:** khung hình có được trình bày đều không, hay bị 16–16–50 ms?
- **Input latency:** thời điểm nhấn nút đến khi hành động/hình ảnh phản hồi; FPS cao thường giúp nhưng không phải yếu tố duy nhất.
- **Hitching:** spike do load, GC, shader compilation, first-time asset upload hoặc scene activation.
- **Thermal/performance degradation:** FPS giảm dần sau một khoảng chơi trên mobile.
- **Visual correctness:** render scale, LOD, shadow/VFX giảm quá mức có thể làm người chơi không nhìn thấy tín hiệu nguy hiểm.
- **Memory pressure:** thiếu RAM hoặc VRAM gây stall/unload/reload và có thể dẫn đến OS giết ứng dụng.

**Ví dụ trade-off:** giảm đổ bóng và partículas trên mobile có thể giảm GPU P95 22 → 15 ms, nhưng nếu bóng đang là dấu hiệu tránh đạn thì phiên bản nhẹ phải thay bằng chỉ báo khác. “Tối ưu” không được đánh đổi tính đúng của gameplay mà không kiểm chứng trải nghiệm.

## 12. Thiết kế phép đo công bằng, lặp lại được

### 12.1. Chuẩn bị một `PerformanceLab`

Dựng một Scene có:

- Camera theo một đường di chuyển xác định trong 90 giây, hoặc bản ghi input playback.
- 20–40 NPC prefab có animation, Collider và logic AI theo cấu hình mục tiêu.
- Một số vùng tạo VFX và âm thanh khi combat.
- Một Canvas HUD và một menu inventory được mở ở thời điểm cố định.
- Một đoạn nạp tài nguyên/Scene được gắn marker riêng; không trộn thời gian load vào số liệu combat ổn định trừ khi bài đo yêu cầu.

Tạo **các mức tải**:

| Kịch bản | Đối tượng thay đổi | Mục tiêu phép đo |
| --- | --- | --- |
| **S0 Baseline** | Camera + geometry, không NPC/VFX/UI động | Tìm chi phí render cơ bản. |
| **S1 Gameplay** | 20 NPC, physics/animation, HUD | Chi phí gameplay thường gặp. |
| **S2 Worst combat** | 40 NPC, nhiều VFX đồng thời, shadows | Frame spikes và điểm nghẽn đông nhất. |
| **S3 UI heavy** | Inventory 1.000 mục, đang cuộn và update | CPU rebuild, GPU overdraw của menu. |
| **S4 Streaming** | Load scene/Addressables, cấp phát bộ nhớ | Hitch/load time và peak RAM. |
| **S5 Sustained** | Chuỗi S1/S2 liên tục 20 phút trên mobile | Thermal throttling và frame pacing dài hạn. |

**Không cộng số liệu của S2 và S3 nếu chúng là hai tình huống độc lập.** Nếu gameplay thật có thể đồng thời mở inventory giữa combat, xây **S6 — combined** và đo riêng như một tình huống thực tế, không ước lượng bằng phép cộng GPU/CPU từ hai trace khác nhau.

### 12.2. Những biến cần khóa

Giữ cố định: Unity version, build, render pipeline, graphics API, resolution/render scale, quality preset, VSync/targetFrameRate, số NPC, seed ngẫu nhiên, camera path, thời lượng, setting âm thanh, trạng thái mạng, OS và điều kiện nhiệt.

Trên thiết bị dùng pin, cùng một scene có thể có kết quả khác khi **máy đang sạc, battery saver bật, nhiệt độ cao, app chạy nền**, nên phải ghi bối cảnh đo. Chỉ thay **một biến cần kiểm nghiệm** trong mỗi lượt A/B.

### 12.3. Quy trình trước/sau tối ưu

1. Ghi **baseline trace** trên thiết bị thấp nhất; đánh dấu P50/P95/P99, worst frame, CPU/GPU, peak memory.
2. Tạo **giả thuyết cụ thể**: ví dụ “khói full-screen gây GPU-bound”, không nói chung chung “Unity chậm”.
3. Thay một yếu tố: giảm kích thước hạt hoặc số lớp; **không đồng thời** giảm AI và độ phân giải nếu đang muốn biết tác nhân.
4. Chạy lại cùng Scene/seed/đường camera; so số liệu và ảnh/video để xác nhận chất lượng.
5. Thử **sustained** trên mobile vì mức cải thiện 5 ms khi máy nguội có thể không giữ được khi nóng.
6. Ghi commit/build ID và giữ số liệu để rollback nếu thay đổi gây lỗi gameplay.

## 13. Đặt tiêu chí PASS/FAIL cho từng thiết bị

Nhóm nên lập **performance acceptance criteria** trước khi bắt đầu tối ưu. Dưới đây là một ví dụ, không phải tiêu chuẩn chính thức Unity:

| Thiết bị/Scenario | Target | Tiêu chí minh họa |
| --- | ---: | --- |
| Mobile thấp — S1 bình thường | 30 FPS / 33,33 ms | P95 frame interval ≤ 33,33 ms, không hitch > 100 ms khi gameplay ổn định. |
| Mobile thấp — S2 combat đông | 30 FPS / 33,33 ms | P95 ≤ 33,33 ms; worst frames được giải thích và không lặp quá mức quy định. |
| Mobile trung bình — S1 | 60 FPS / 16,67 ms | P95 ≤ 16,67 ms theo phép đo/tolerance nhóm đã khóa. |
| Mobile trung bình — S5 20 phút | 60 FPS hoặc fallback 30 theo chính sách | Nhịp ổn định sau warm-up, không thermal collapse liên tục. |
| Desktop mục tiêu — S1/S2 | 60 FPS / 16,67 ms | P95 đạt budget; GPU headroom đủ cho setting chất lượng đã công bố. |

**Cần ghi cụ thể:** phép đo frame time lấy từ sampler/Profiler/OS nào; percentile tính theo quy tắc nào; có loại thời gian load đã được thiết kế riêng hay không; tolerance bao nhiêu; số lượng mẫu và thời gian benchmark. Nếu chỉ ghi “P95 ≤ 16,67 ms” mà không định nghĩa nguồn dữ liệu và bài test, các nhóm dễ so số liệu không tương thích.

Một **hitch khi chuyển Scene** có thể được theo dõi theo tiêu chí tải cảnh riêng; điều đó không có nghĩa được phép xóa hitch khỏi tất cả báo cáo. Hãy đánh nhãn và báo cả **gameplay stable** lẫn **transition/load**.

## 14. Bài tập thực hành: chọn mục tiêu cho game 3D trên mobile

**Bối cảnh:** game Unity 3D dùng URP, có Animator, Physics, 40 NPC, particles, AudioSource và HUD. Nhóm nhắm hai mức thiết bị:

- **Thiết bị L:** mobile phổ thông, màn hình 60 Hz; mục tiêu 30 FPS cho cảnh combat.
- **Thiết bị M:** mobile trung bình, màn hình 120 Hz; mục tiêu 60 FPS trong gameplay thường và combat.

Trong một bản Player build thử nghiệm ở cấu hình chất lượng đã khóa, nhóm ghi **số liệu giả định** như sau (không phải benchmark từ Unity):

| Kịch bản | CPU main-thread work | GPU work | P50 frame interval | P95 frame interval | Worst frame |
| --- | ---: | ---: | ---: | ---: | ---: |
| L — Gameplay thường | 13 ms | 22 ms | 33,3 ms | 33,5 ms | 65 ms |
| L — 40 NPC combat | 18 ms | 38 ms | 39 ms | 47 ms | 112 ms |
| M — Gameplay thường | 9 ms | 12 ms | 16,7 ms | 17,0 ms | 35 ms |
| M — 40 NPC combat | 14 ms | 21 ms | 23 ms | 29 ms | 76 ms |

Các cột CPU/GPU work là phép đo riêng trong công cụ profiling; **không** cộng chúng để tính P95 frame interval. Những con số là dữ kiện độc lập cho **bốn kịch bản**, không phải bốn giai đoạn cần cộng dồn.

### Yêu cầu

1. Tính ngân sách frame cho 30 và 60 FPS. Cho biết màn hình 120 Hz của thiết bị M có tự bảo đảm 60 FPS không.
2. Xác định kịch bản nào **không đáp ứng** mục tiêu theo P95 với tiêu chí chặt, rồi nêu mức chênh so với budget.
3. Từ CPU/GPU work, đề xuất nút thắt ưu tiên của combat trên từng thiết bị; giải thích vì sao không nên vội tối ưu Physics nếu GPU cao hơn nhiều.
4. Nếu trên M giảm GPU combat từ 21 xuống 15 ms mà CPU vẫn 14 ms, dự đoán hướng cải thiện và vì sao vẫn cần đo lại P95/thermal.
5. Đề xuất hai thay đổi GPU A/B (ví dụ overdraw particles, shadows, render scale) và một thay đổi CPU A/B (AI update frequency), mỗi lần giữ các biến khác cố định.
6. Thiết kế phép đo S5 kéo dài 20 phút: ghi những biến môi trường, thống kê frame time và chất lượng hiệu ứng.
7. Viết báo cáo PASS/FAIL gồm build ID, device, FPS target, budget, P50/P95/P99/worst, CPU/GPU, % frames over budget, kết luận và bước tiếp theo.

### Tự đối chiếu

- 30 FPS → `1000/30 = 33,33 ms`; 60 FPS → `1000/60 = 16,67 ms`. Màn hình 120 Hz chỉ là khả năng refresh, không phải cam kết game đạt 60 FPS.
- Với tiêu chí P95 **không vượt budget**, L gameplay thường `33,5 > 33,33` (vượt khoảng 0,17 ms), L combat `47 > 33,33` (vượt khoảng 13,67 ms), M gameplay thường `17,0 > 16,67` (vượt khoảng 0,33 ms), M combat `29 > 16,67` (vượt khoảng 12,33 ms). Các chênh nhỏ ở gameplay thường phải xem **tolerance, refresh mode và công cụ đo** trước khi quyết định sản phẩm thực sự FAIL.
- Combat L có GPU 38 ms và CPU 18 ms, M có GPU 21 ms và CPU 14 ms: ưu tiên điều tra **GPU-bound** trước, dù CPU vẫn cần giữ headroom.
- M giảm GPU combat 21 → 15 ms có thể giúp tới gần 60 FPS về mặt throughput, nhưng 15 ms GPU để lại ít headroom so 16,67 ms; render thread, OS, thermal và spikes có thể vẫn khiến P95 vượt.
- Không ghép hai phép đo từ kịch bản khác nhau; phải chạy lại S2 với đúng camera path và chất lượng mới để xem tác động thật.
- Báo kết quả cần phân biệt **thời gian render thực**, thời gian đợi VSync và frame interval quan sát được; không dùng FPS trung bình thay cho P95.

## 15. Lỗi phổ biến khi đặt mục tiêu và đo hiệu năng

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “Cần 60 FPS” nhưng không ghi thiết bị và Scene | Mỗi nhóm đo một bài test khác nhau | Ghi device matrix + kịch bản có seed/camera path. |
| Chỉ đo FPS trung bình | Bỏ sót spikes và hitch dài | Báo P50/P95/P99, worst và % over budget. |
| Cộng main thread và GPU frame time | Ước lượng sai tổng frame | Xem CPU/GPU pipeline, đồng bộ và frame pacing. |
| Đọc `WaitForTargetFPS` là code chậm | Tối ưu sai hướng khi game đã capped | So capped/uncapped và GPU/CPU work. |
| Chỉ thử Editor trên PC | Không phản ánh mobile GPU và thermal | Profile Player build, thử thiết bị yếu nhất. |
| Dùng Deep Profiling để so FPS Release | Overhead làm méo kết quả | Deep Profile để điều tra; Release để xác nhận trải nghiệm. |
| Giảm render scale để chữa CPU-bound | GPU nhẹ hơn nhưng CPU vẫn nghẽn | Xác định đường găng trước thay đổi. |
| Giảm FPS target nhưng không ghi policy | Báo cáo tưởng đã tối ưu render | Phân biệt thay mục tiêu với giảm chi phí frame. |
| Chạy mỗi 10 giây khi máy nguội | Bỏ qua thermal throttling | Có benchmark sustained và theo từng pha. |
| Không kiểm tra chất lượng sau giảm VFX | FPS tăng nhưng mất telegraph gameplay | Có ảnh/video và test tính đọc được của hiệu ứng. |
| Một bài đo gộp nhiều Scene khác nhau | Percentile bị load scene che hoặc bóp méo | Phân loại kịch bản ổn định và chuyển cảnh. |
| So số CPU marker con như các phần độc lập | Đếm lặp hierarchy và budget | Kiểm tra marker nesting trong Profiler Timeline. |

## 16. Checklist trước khi giao một ngân sách hiệu năng

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Đã chọn đúng nhóm thiết bị và mức FPS chưa? | Có model/OS/refresh/graphics API, target, chất lượng và điều kiện chạy. |
| Có chuyển FPS sang mili-giây chưa? | 30 = 33,33 ms; 60 = 16,67 ms; các mức cao khác theo công thức. |
| CPU, render thread và GPU có ngân sách riêng không? | Không cộng sai công việc đồng thời hoặc marker lồng nhau. |
| Đã có headroom cho spikes/thermal chưa? | Ngân sách thường thấp hơn giới hạn frame, có sustained test. |
| Các chỉ số tail latency đã được định nghĩa chưa? | P50/P95/P99/worst/% over budget với nguồn và cách tính rõ. |
| Có kịch bản gameplay tái lập được không? | Camera path, seed, NPC, VFX, UI và thời gian đo cố định. |
| Có đo capped và uncapped đúng mục đích không? | Biết phần nào là pacing/wait, phần nào là chi phí công việc. |
| Đã kiểm tra Player build trên thiết bị đích chưa? | Có Profiler/trace, GPU capture khi cần và số liệu Release. |
| Kết quả A/B có thay một biến và giữ chất lượng không? | Có commit/build ID, số liệu trước/sau và visual verification. |
| Có phân biệt ngân sách frame và ngân sách loading không? | Gameplay stable và scene transition đều được báo cáo riêng. |

**Ghi nhớ:** tối ưu Unity bắt đầu bằng một **mục tiêu đo được trên thiết bị cụ thể**, không phải một lời hứa “60 FPS”. Quy đổi FPS sang ngân sách mili-giây, giữ phần đệm cho nhiệt/spike, phân biệt CPU work với GPU work, kiểm tra P95/P99 và đo bằng Player build trong kịch bản thực tế. Chỉ khi có một **hợp đồng hiệu năng** như vậy, nhóm mới biết phần nào cần tối ưu, có cải thiện thật hay không và mức chất lượng nào phù hợp với thiết bị phát hành.
