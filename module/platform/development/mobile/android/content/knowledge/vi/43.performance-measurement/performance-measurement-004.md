# Dùng Android Studio Profiler để quan sát CPU cùng bộ nhớ

> **Chương:** Đo hiệu năng  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel và Flow cho luồng trạng thái; Room để lưu ghi chú; WorkManager để đồng bộ offline; kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.

Ứng dụng **NotePocket** cho phép soạn và xem ghi chú ngoại tuyến. Khi người dùng cuộn danh sách hàng nghìn ghi chú, thỉnh thoảng giao diện khựng lại. Sau khi mở rồi đóng màn đính kèm ảnh nhiều lần, lượng bộ nhớ của tiến trình có vẻ tăng dần; vài thiết bị cấu hình thấp còn bị hệ thống kết thúc ứng dụng. Tại sao?

Những phỏng đoán như “Compose chậm”, “Room truy vấn nặng”, “WorkManager ăn RAM” hoặc “GC quá nhiều” đều **chưa phải kết luận**. Muốn xử lý đúng, ta cần quan sát **CPU, thread, frame, allocations, heap và dấu vết tham chiếu** ở thời điểm vấn đề xảy ra. Android Studio Profiler giúp tạo bằng chứng, thu hẹp giả thuyết và xác nhận thay đổi có hiệu quả hay không.

Lộ trình bài:

```mermaid
flowchart TD
    S["Triệu chứng: lag khi cuộn / RAM tăng"] --> P["Đặt kịch bản đo, thiết bị và bản build"]
    P --> L["View Live Telemetry: CPU, threads, memory"]
    L --> Q{"Tín hiệu chính?"}
    Q -->|"Frame trễ, main thread bận"| T["System Trace / Callstack Sample"]
    Q -->|"Allocations, GC, RAM"| M["Java/Kotlin Allocations / Heap Dump"]
    T --> H["Đối chiếu code: Compose/Room/WorkManager"]
    M --> H
    H --> F["Sửa một nguyên nhân có bằng chứng"]
    F --> R["Đo lại cùng kịch bản, nhiều lần"]
    R --> V["Ghi kết quả, giới hạn và hồi quy"]
```

> **Phạm vi:** Bài tập trung vào công cụ **Android Studio Profiler** và cách dùng CPU/memory profiling cho ứng dụng Android. Tên tác vụ ở các bản Android Studio hiện hành thường là **View Live Telemetry**, **Find CPU Hotspots (Callstack Sample)**, **System Trace**, **Track Memory Consumption (Java/Kotlin Allocations)** và **Analyze Memory Usage (Heap Dump)**. Menu có thể đổi theo phiên bản IDE, thiết bị và loại process; khi không thấy một tên nút cụ thể, hãy tìm **tác vụ tương đương** trong Profiler và kiểm tra hướng dẫn của phiên bản đang dùng. Không có trace, thiết bị hay kết quả đo thực tế nào được tạo khi soạn bài này.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đo quan sát** với **đo benchmark có lặp lại và thống kê**; không kết luận từ một spike.
2. Chọn **profileable/low overhead** cho điều tra gần production và **debuggable/complete data** khi cần heap dump, allocation recording.
3. Kết nối Android Studio Profiler với đúng process, chọn profiling task và ghi lại khoảng thời gian xảy ra vấn đề.
4. Đọc CPU usage, thread activity, **System Trace**, scheduling và các sự kiện frame để tìm vùng gây jank.
5. Dùng **Callstack Sample**, **Java/Kotlin method tracing** khi phù hợp, hiểu flame chart, top down, bottom up, self time và total time.
6. Phân biệt **CPU busy**, **main-thread blocked**, **thời gian chờ I/O** và **frame missed deadline**.
7. Đọc **Java heap**, **native/graphics memory**, **RSS**, allocation churn và các dấu mốc GC.
8. Tạo và diễn giải **Heap Dump**: instance count, shallow size, retained size, references, GC roots; phát hiện Activity/Fragment leak và bitmap trùng lặp.
9. Gắn triệu chứng vào luồng **Compose → ViewModel → Flow → Room → WorkManager** mà không gán lỗi cho một thư viện chỉ vì nó xuất hiện trong trace.
10. Dùng tracing annotation nhỏ trong Kotlin để đối chiếu sự kiện mà không ghi dữ liệu người dùng vào trace.
11. Thiết kế đo **trước–sau** với kịch bản, thiết bị, dataset, build variant, warmup và số lần lặp có kiểm soát.
12. Đề xuất thay đổi tối ưu có bằng chứng; xác nhận cả hiệu năng lẫn tính đúng đắn của UI/offline data.
13. Tự phân tích bảng số đo CPU, frame và bộ nhớ giả định; tính chênh lệch, chọn bước điều tra tiếp và tránh kết luận quá mức.

## 1. Hiệu năng Android không chỉ là một con số CPU %

Ứng dụng có thể **CPU cao nhưng vẫn mượt** khi tác vụ nặng chạy ở thread nền và được hệ thống sắp lịch hợp lý. Ngược lại, CPU tổng thể có thể thấp nhưng người dùng thấy khựng vì **main thread bị chặn** khi đợi lock, disk I/O hoặc mạng. Bộ nhớ cũng tương tự: một đồ thị Java heap tăng trong lúc load ảnh **có thể là hành vi cache/GC bình thường**, không tự chứng minh memory leak.

### 1.1. Các câu hỏi cần gắn với công cụ đo

| Triệu chứng | Câu hỏi kỹ thuật | Dữ liệu nên xem trước |
| --- | --- | --- |
| Cuộn ghi chú giật | Frame nào bỏ deadline? Main/RenderThread chạy hay bị block? | **System Trace**, frame timeline, CPU threads. |
| Mở màn mất nhiều giây | Tác vụ nào chạy lúc khởi động? App hay hệ thống? | Profiler từ **startup**, System Trace, callstack. |
| Gõ tìm kiếm bị chậm | Filter, sort, database query hay recomposition chiếm thời gian? | Callstack Sample, Compose tracing, marker tùy chỉnh. |
| Máy nóng, pin hao khi đồng bộ | Worker có lặp không, CPU/network hoạt động lúc nào? | Live CPU/thread, System Trace, WorkManager diagnostics. |
| Mở ảnh nhiều lần rồi RAM tăng | Bitmap/native bytes có được giữ lại hợp lý không? | Memory telemetry, allocations, **Heap Dump**. |
| Xoay màn nhiều lần rồi OOM | Activity/ViewModel/context cũ có bị giữ? | Heap Dump, retained references, GC roots. |
| Có nhiều GC khi cuộn | Đang tạo object quá dày? Object nào, từ stack nào? | Java/Kotlin Allocations, GC timeline. |
| Process bị kill trên máy RAM thấp | Heap/native/RSS, memory pressure và vòng đời ra sao? | Heap Dump, RSS, log hệ thống, thử thiết bị RAM thấp. |

**Quy tắc chẩn đoán:** quan sát tín hiệu → hình thành giả thuyết → ghi lại cách tái hiện → đo bằng công cụ phù hợp → sửa đúng tầng → đo lại. Không thay toàn bộ kiến trúc chỉ vì một biểu đồ màu tăng.

### 1.2. Ba thước đo không đồng nhất

- **CPU usage:** mức tài nguyên tính toán tiến trình sử dụng trong thời gian quan sát, phụ thuộc số lõi, thiết bị, scheduler, profiler mode.
- **Frame duration / jank:** khoảng thời gian tạo/hiển thị frame so với deadline theo tốc độ làm tươi màn hình. Frame trễ có thể do CPU, GPU, lock, I/O, shader hoặc scheduling.
- **Memory footprint:** gồm managed heap, native/graphics, mapped/shared memory tùy biểu đồ; một con số Java heap không đại diện toàn bộ RAM tiến trình.

Ví dụ minh họa: điện thoại 60 Hz có chu kỳ màn hình khoảng `1000/60 ≈ 16,67 ms`; 120 Hz khoảng `8,33 ms`. Đây là **nhịp hiển thị**, không phải quy tắc “mọi hàm Kotlin phải chạy dưới 16,67 ms”. Android có pipeline frame, buffering, đồng bộ CPU/GPU và thiết bị có thể chọn refresh rate khác. Dùng **Frame Timeline/Janky frames** để xem deadline thực của frame thay vì áp một ngưỡng cứng cho mọi thiết bị.

### 1.3. Hợp đồng đo của NotePocket

Thay vì “mở app và nghịch một chút”, định nghĩa thao tác có thể tái hiện:

```text
Thiết bị: 1 máy thật cấu hình tầm trung, API 35, màn 60 Hz
Build: release-derived profileable, cùng phiên bản/ABI
Dataset: 2.000 ghi chú giả với title/preview cố định
Điều kiện: đã login account demo, không dùng dữ liệu thật
Mạng: offline cho bài cuộn; Worker sync được tắt/chờ có kiểm soát
Thao tác: mở NotesList → cuộn từ đầu xuống 100 hàng → về đầu
Số lần: 5 lượt ổn định sau warmup, lưu recording mỗi lượt
Nhãn vấn đề: khựng ở đoạn mở hàng có ảnh thumbnail
```

Các số trên là **cấu hình tình huống học**, không phải dữ liệu đo thật hoặc yêu cầu nền tảng Android. Khi so sánh trước–sau, phải giữ các điều kiện này hoặc ghi rõ yếu tố đã thay đổi.

## 2. Chuẩn bị trước khi mở Android Studio Profiler

### 2.1. Chọn app build: profileable và debuggable khác nhau

Google khuyến nghị dùng **profileable app** để đo hiệu năng với overhead thấp hơn debug; chọn **debuggable app** khi cần Java/Kotlin allocation tracking, heap dump và các tính năng debug mà profileable không hỗ trợ.

| Tính chất | **Profileable (low overhead)** | **Debuggable (complete data)** |
| --- | --- | --- |
| Mục tiêu | Quan sát gần cấu hình release, ít làm méo thời gian chạy. | Điều tra object allocations/heap/callstack khi cần chi tiết. |
| Build thường dùng | Release-derived `profileable`, không bật `debuggable`. | Debug variant/test variant. |
| System Trace, CPU sampling | Phù hợp cho nhiều tác vụ. | Có thể dùng, nhưng overhead/debug flags ảnh hưởng kết quả. |
| Java/Kotlin allocations, Heap Dump | **Không phải mode khuyến nghị/hỗ trợ đầy đủ.** | **Cần debuggable** theo hướng dẫn Profiler hiện hành. |
| Đo so sánh gần production | Ưu tiên. | Không coi là đại diện tuyệt đối cho bản phát hành. |
| Attach debugger | Không phải mục tiêu. | Có thể debug, ảnh hưởng scheduling/timing. |

Trong Android Studio hiện hành, lựa chọn thường xuất hiện dưới menu profile của run configuration:

- **Profile 'app' with low overhead:** chạy phiên bản profileable, phù hợp với task CPU/timeline và điều tra production-like.
- **Profile 'app' with complete data:** chạy debuggable để quan sát heap và allocations chi tiết.

Khi cần khai báo minh họa trong manifest của **bản profileable**:

```xml
<!-- Đặt trong <application> của AndroidManifest.xml
     ở variant/profile configuration thích hợp. -->
<profileable android:shell="true" />
```

Trên công cụ mới cấu hình profileable có thể đã được bật mặc định. **Không** tùy tiện đổi `debuggable=true` cho bản phát hành chỉ để thu heap dump, và không phát hành nhầm các flag của build chẩn đoán. Kiểm tra **merged manifest** và version Android Gradle Plugin cho dự án thực.

### 2.2. Thiết bị, dữ liệu và nhiệt độ là biến thí nghiệm

- **Máy thật:** phản ánh CPU governor, scheduler, nhiệt độ, GPU, RAM và thực trạng sử dụng hơn emulator; dùng ít nhất một cấu hình thấp nếu nhóm người dùng có.
- **Emulator:** tốt cho tái hiện hành vi và automation, nhưng không lấy CPU%/thời gian tuyệt đối làm số liệu đại diện toàn bộ thiết bị thật.
- **API/IDE:** Profiler hỗ trợ nhiều tác vụ trên thiết bị hiện đại, tài liệu chính đề xuất thiết bị **API 29+ có Google Play** và Android Gradle Plugin phù hợp; một số task như callstack có ngưỡng tối thiểu riêng.
- **Môi trường:** giữ ổn định pin/sạc, nhiệt độ, network, power saver, màn hình, font scale, bản Android/Play services; ghi rõ nếu thiết bị đang thermal throttling.
- **Dataset:** dữ liệu giả có kích thước/ảnh nhất quán; tránh kiểm thử bằng ghi chú cá nhân, access token hay thông tin tài khoản thật.
- **Warmup:** chạy kịch bản một vài lần trước khi ghi số cuối; JIT/AOT, cache ảnh/DB và compilation có thể làm lần đầu khác các lần sau.
- **Background:** đóng ứng dụng không liên quan khi có thể; WorkManager sync và sao lưu hệ thống phải được nhận diện nếu chúng ảnh hưởng mẫu.

Không dùng một kết quả “CPU 80% trên emulator” để tuyên bố app sẽ nóng trên mọi điện thoại. Và đừng đánh giá một thay đổi nhỏ chỉ từ hai lượt có hệ số nhiệt khác nhau.

### 2.3. Vị trí của Profiler trong Android Studio

Quy trình mức giao diện, không ràng buộc một phiên bản IDE:

1. Build/chọn **profileable** hoặc **debuggable** theo tác vụ cần xem.
2. Chọn thiết bị/emulator được hỗ trợ và chạy app bằng lệnh **Profile** của Android Studio; hoặc attach vào process phù hợp nếu phiên bản công cụ cho phép.
3. Mở **View → Tool Windows → Profiler** nếu cửa sổ không xuất hiện.
4. Trong tab **Home**, chọn đúng **process của NotePocket**. Nếu app có process nền khác, phải phân biệt với process chính.
5. Chọn một **profiling task** trong danh sách; điều chỉnh bắt đầu **từ startup** hoặc **attach khi đang chạy** tùy điểm cần đo.
6. Bắt đầu recording/live task; làm đúng thao tác kịch bản; dừng khi đủ khoảng cần phân tích.
7. Mở kết quả, khoanh **time range gây vấn đề**, inspect threads/methods/objects; lưu trace/heap dump theo quy định an toàn dữ liệu.
8. Ghi phiên bản app, thiết bị, phương pháp profile và điều kiện vào bảng kết quả để so sánh lần sau.

Cửa sổ **Past Recordings** giữ bản ghi của phiên Android Studio hiện tại; muốn xem lại lâu dài, **export recording** nếu loại trace hỗ trợ. Heap dump/trace có thể chứa tên class, chuỗi, object và trạng thái ứng dụng: xem đây là **dữ liệu nhạy cảm** khi xuất/đính kèm vào issue. <https://developer.android.com/studio/profile>

## 3. View Live Telemetry: khoanh vùng CPU và bộ nhớ khi app đang chạy

Tác vụ **View Live Telemetry** (hay Live View ở một số bản công cụ) hiển thị tổng quan thời gian thực. Nó rất phù hợp để trả lời “vấn đề xảy ra **khi nào**” trước khi chọn recording chi tiết.

### 3.1. Quy trình thao tác

1. Truy cập Profiler → Home → process NotePocket → **View Live Telemetry**.
2. Đợi vài giây khi app idle trên màn NotesList; quan sát nền/giá trị tham chiếu.
3. Bắt đầu đúng thao tác: nhập tìm kiếm, cuộn danh sách, mở/đóng ảnh, chạy đồng bộ nếu kịch bản yêu cầu.
4. Đánh dấu **khoảng thời gian** của thao tác: khi bắt đầu, lúc khựng, khi trở về idle.
5. Đọc cùng lúc CPU usage, số thread, memory trend/GC và những track tương tác mà công cụ cung cấp.
6. Nếu thấy spike tương ứng lag, chuyển sang **System Trace/Callstack** hoặc **Java/Kotlin Allocations/Heap Dump** để hỏi “**vì sao**”.

### 3.2. Đọc live chart đúng nghĩa

| Quan sát | Có thể gợi ý | **Chưa đủ để kết luận** |
| --- | --- | --- |
| CPU usage tăng ngay khi lọc | Filter/sort, decode ảnh, recomposition, GC, Worker cạnh tranh. | Không biết hàm/thread nào gây spike nếu chưa có trace. |
| CPU usage thấp nhưng bấm nút đứng | Main thread có thể đang đợi I/O, lock hoặc binder. | Không đồng nghĩa UI “không liên quan CPU” hay không có bottleneck. |
| Thread count tăng dần | Worker/executor, thread pool hoặc leak thread. | Không xác nhận thread leak nếu chưa xem loại/tuổi và hoạt động. |
| Java heap tăng rồi giảm sau GC | Tạo object tạm thời, cache hoặc bộ gom rác hoạt động. | Không chứng minh memory leak. |
| RAM tăng lặp sau mở ảnh | Bitmap retained, native/graphics cache hoặc decoder. | Chưa biết loại bộ nhớ và ai giữ object. |
| Có dấu GC gần frame trễ | Allocation pressure đáng điều tra. | GC không nhất thiết là nguyên nhân chính của frame đó. |

Mỗi đường trên đồ thị có **đơn vị và phạm vi** riêng. CPU% của **process** không phải CPU% của **main thread**; memory chart có thể biểu diễn Java heap/categories khác **RSS** ở System Trace. Đọc tooltip/legend của chính phiên Profiler.

### 3.3. Kết luận trung gian được phép

Có thể ghi: “Trong 5 lần cuộn, các đoạn giật thường trùng với CPU spike và vài lần GC; cần xem System Trace và Allocations để phân biệt main-thread work với tạo object”.

Không nên ghi: “Compose tạo memory leak vì Java heap đạt 170 MB”. Chỉ một giá trị peak không cho biết object còn được giữ sau khi không dùng, RSS có thay đổi hay ứng dụng có vượt budget không.

## 4. Ghi System Trace để hiểu CPU, thread và khung hình

**System Trace** cung cấp dữ liệu cấp hệ thống về lịch chạy các thread, CPU cores/frequency, các lát công việc được đánh dấu bằng tracing, và frame rendering timeline. Nó thường là lựa chọn đầu tiên khi vấn đề là **UI jank** hoặc độ trễ không xác định, vì có thể thấy **main thread đang chạy, ngủ/chờ hay không được scheduler cấp CPU**.

### 4.1. Các bước tạo System Trace

1. Chọn NotePocket trong Android Studio Profiler.
2. Chọn task **System Trace** (ở một số giao diện mở qua CPU timeline và lựa chọn trace type).
3. Chọn ghi từ **startup** nếu vấn đề xuất hiện khi mở app, hoặc attach khi process đang chạy nếu vấn đề là cuộn/search.
4. Bắt đầu record, làm đúng kịch bản `mở NotesList → cuộn 100 hàng` trong một khoảng ngắn có kiểm soát.
5. Dừng recording, đợi Android Studio parse trace và xem tracks; chọn khoảng thời gian tương ứng với giật.
6. Mở **Display/Frame Lifecycle** hoặc **Janky frames** nếu có, đối chiếu main thread, `RenderThread` và CPU cores ở cùng khoảng thời gian.
7. Chọn một khoảng nhỏ để xem **Thread events**, `Slices`, tên operation và thông tin runtime.

Một trace dài hàng phút có thể rất nặng, khó phân tích và làm Android Studio chậm; ưu tiên ghi **vài giây đúng đoạn tái hiện** rồi mở rộng nếu cần. Chọn chi tiết/tracing categories theo phiên bản IDE và nhu cầu, không bật mọi thứ mặc định nếu chỉ cần latency của UI.

### 4.2. Hiểu các track quan trọng

| Track | Nó diễn tả gì? | Câu hỏi nên hỏi |
| --- | --- | --- |
| **CPU Usage** | Mức CPU tiến trình dùng theo thời gian. | Đoạn peak có trùng tương tác hay Worker không? |
| **Threads** | Các thread đang chạy và trạng thái scheduling/waiting. | `main` bị bận trong hàm nào hay đang chờ resource? |
| **CPU Cores / Frequency** | Thread được schedule lên lõi nào, thay đổi tần số. | CPU có bận/đổi tần do nhiệt hoặc hệ thống? |
| **Display / Frame Lifecycle** | Thời gian các giai đoạn dựng frame. | Frame nào trễ deadline, main/RenderThread/GPU ở đâu? |
| **Janky frames** (khi hỗ trợ) | Khung hình bị chậm; phần vượt deadline. | Vị trí frame trễ có trùng main-thread work không? |
| **Process Memory (RSS)** | RAM vật lý mà process đang dùng, có breakdown khi khả dụng. | RAM thực tế có tăng cùng thumbnail/cache không? |
| **Interactions** | Sự kiện tương tác/lifecycle có ở debuggable mode + phiên bản tương thích. | Tác vụ người dùng nằm ở timestamp nào? |

`RenderThread`, GPU, compositor, disk I/O, binder và thread khác có thể là phần chính của câu chuyện. **Không mặc định trách Compose** khi thấy main thread chờ một frame; inspect phần việc của từng thread và thời điểm.

### 4.3. Những trạng thái thread cần phân biệt

Hãy xem các lát thread như một dòng thời gian:

```text
t0        t1             t2             t3
│         │              │              │
main:
RUNNING ──┤ SLEEP/WAIT ───┤ RUNNABLE ────┤ RUNNING
           │               │              │
Worker:
   │  ROOM query / disk I/O │
   └────────────────────────┘

UI lag có thể xuất hiện khi:
- main RUNNING quá lâu cho một frame;
- main chờ lock/DB/binder;
- main RUNNABLE nhưng không được schedule kịp;
- RenderThread/GPU đang bận;
- hệ thống ở áp lực CPU/thermal.
```

Các tên `RUNNING/RUNNABLE/WAIT/SLEEP` chỉ là hình dung; chính xác các trạng thái/ý nghĩa cần đọc trong trace viewer đang dùng. Một thread **không sử dụng CPU khi chờ** vẫn có thể gây **wall-time latency** rất lớn cho người dùng.

### 4.4. Ví dụ truy nguyên một frame trễ

Giả định trace cho thấy:

```text
Người dùng nhập "Kotlin": t=2,000 s
main: Trace section FilterVisibleNotes, t=2,001→2,033 s
main: Layout/Draw và event khác, t=2,033→2,045 s
Frame timeline: một frame không đáp ứng deadline
CPU worker Room query: t=1,900→1,910 s
```

Dấu vết này khiến **lọc trên main thread 32 ms** đáng điều tra hơn Room query đã kết thúc trước thời điểm giật. Nhưng đây vẫn là quan sát một lần: cần xem số lần trùng lặp, các hoạt động RenderThread/GPU, và lặp kịch bản.

Nếu `FilterVisibleNotes` chạy trên main quá lâu, chuyển một phần biến đổi dữ liệu sang `Dispatchers.Default` hoặc để Room làm filter có index phù hợp **có thể** giúp UI. Tuy nhiên cần đo lại vì chuyển thread cũng có overhead, và tối ưu trong Room có thể làm tăng I/O. Đừng “đổi thread” trước khi hiểu vấn đề cụ thể.

### 4.5. Đọc RSS trong System Trace

**Resident Set Size (RSS)** là lượng trang bộ nhớ vật lý hiện được gắn với process; có thể bao gồm allocations, file mappings và shared pages. RSS không bằng Java heap và cũng không phải “dung lượng app trên bộ nhớ lưu trữ”.

- **Allocated/anonymous RSS:** phần trang riêng không backed bởi file; thường bao gồm heaps/stacks.
- **File Mappings:** các trang được map từ file như code/resources và file mapping khác.
- **Shared:** các trang dùng chung với process khác; đừng cộng riêng toàn bộ shared bytes như thể chỉ app này sở hữu.
- **Total RSS:** tổng resident memory theo cách công cụ trình bày.

Một phép so sánh có ích: Java heap sau GC giảm rõ rệt nhưng RSS vẫn cao; có thể vì native cache, allocator chưa trả trang, graphics hoặc file mappings. Đó không tự là leak. Phải dùng heap dump và kiểm tra native/graphics/bitmap nếu hiện tượng kéo dài.

## 5. Callstack Sample và method tracing để tìm CPU hotspot

Sau khi System Trace nói “main thread bận trong đoạn này”, muốn biết **stack/hàm nào** đang tốn CPU, dùng task **Find CPU Hotspots (Callstack Sample)** hoặc **Java/Kotlin Methods** tùy mục tiêu.

### 5.1. Chọn công cụ đúng sự đánh đổi

| Phương pháp | Dữ liệu thu thập | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **System Trace** | Thread scheduling, frame timeline và trace sections đã instrument. | Tìm tương quan giữa UI, CPU, I/O, GPU và các thread khác; overhead thấp tương đối. | Không liệt kê mọi lời gọi Kotlin nếu chưa có marking/tracing phù hợp. |
| **Callstack Sample** | Mẫu stack tại các khoảng lấy mẫu. | Nhận diện hotspot của Java/Kotlin/native, overhead thấp hơn method instrumentation. | Có thể bỏ lỡ hàm rất ngắn; dữ liệu là **ước lượng theo mẫu**. |
| **Java/Kotlin Method Trace (instrumented)** | Dấu mốc vào/ra các method được instrument. | Thấy rõ số lần gọi/cấu trúc lời gọi và khoảng thực thi. | Overhead lớn, làm méo timing; record ngắn, Google khuyên khoảng **5 giây hoặc ít hơn**. |
| **Trace.beginSection()** | Đo vùng code do developer tự đặt tên trong system trace. | Khoanh đúng operation nghiệp vụ có ý nghĩa. | Chỉ phản ánh vùng đã đánh dấu, không tự phân tích toàn bộ code. |

**Callstack Sample** là một lựa chọn tốt khi thấy CPU spike nhưng chưa biết code path. Dùng method trace khi cần biết điều gì được gọi, bao nhiêu lần hoặc phân biệt nhiều lời gọi nhỏ và đã chấp nhận độ méo của profiling.

### 5.2. Lấy mẫu callstack theo kịch bản

1. Chọn **Find CPU Hotspots (Callstack Sample)** từ Profiler Home.
2. Nếu có, chọn profileable low-overhead và thời điểm bắt đầu thích hợp; sampling Java/native cần thiết bị và API hỗ trợ.
3. Ghi vài lượt tìm kiếm/scroll trong cùng khoảng; dừng và chọn thời gian gây chậm.
4. Mở thread có liên quan: `main` cho thao tác UI, `DefaultDispatcher-worker-*` cho filter coroutine, `Room/QueryExecutor` hoặc thread tương ứng cho DB, `WM.task-*` nếu Worker đang chạy.
5. Xem **Flame Chart**, **Top Down** hoặc **Bottom Up** và điều hướng đến source code để lập giả thuyết.
6. Kiểm tra xem thread đang **tiêu CPU thực** hay chỉ chờ; nếu là wait/scheduling, quay về System Trace để tìm nguyên nhân.

### 5.3. Flame Chart không phải timeline thật

Trong profiler, **Flame Chart** thường **gộp các stack giống nhau** và biểu diễn thời gian/chi phí tương đối cho từng lời gọi. Độ rộng thanh không nhất thiết là vị trí thời gian thực của mọi lần gọi; nếu cần biết xảy ra đúng **lúc nào**, đọc Threads timeline/Call Chart/Trace Events ở vùng đã chọn.

```text
Top Down (theo caller):
MainLoop
└── SearchQueryChanged
    └── computeFilteredNotes
        ├── String.lowercase
        └── List.sortedWith

Bottom Up (theo hotspot):
String.lowercase  800 calls
└── computeFilteredNotes
    └── SearchQueryChanged

Flame Chart:
Các lần computeFilteredNotes được tổng hợp theo stack
=> thanh rộng khi tổng chi phí cao, không phải một lần chạy.
```

Ví dụ số 800 là dữ kiện minh họa, không phải kết quả từ thiết bị thật.

### 5.4. Self time, children time, total time

| Chỉ số | Cách hiểu | Ví dụ |
| --- | --- | --- |
| **Self time** | Thời gian thực hiện trong thân function, **không** tính callees. | Hàm tự duyệt list/hash, không gọi hàm khác lâu. |
| **Children time** | Thời gian trong những function được gọi bởi nó. | Filter gọi decode/locale compare nặng. |
| **Total time** | Self + children trong phạm vi tính của trace. | Hàm tổng chỉ là wrapper nhưng gọi I/O/code nặng. |
| **CPU time** | Thời gian thread thực chạy trên CPU. | Tốn CPU lọc/sort, khác thời gian chờ. |
| **Wall time** | Khoảng thời gian trôi qua từ bắt đầu tới kết thúc. | Bao gồm chờ lock/I/O/scheduling nếu đo elapsed. |

Nếu wrapper `loadNotes()` có **Total time 100 ms, Self time 2 ms**, không tự tối ưu thân wrapper. Mở callees để tìm 98 ms còn lại. Nếu coroutine suspend trong lúc HTTP, wall time của operation có thể cao nhưng không tiêu CPU tương ứng; phân tích bằng trace I/O/network, không gắn nhãn “CPU hotspot”.

### 5.5. Lựa chọn vùng code nên đánh dấu

Trong app NotePocket, các operation có ý nghĩa:

```text
OpenNotesList
  -> LoadLocalNotes
  -> FilterNotes
  -> BuildNoteRow
  -> DecodeThumbnail

SaveNoteLocally
  -> RoomTransaction
  -> UpdateUiState

SyncOutbox
  -> ReadPendingOperations
  -> SendNetworkRequest
  -> ApplyServerAck
```

Không cần instrument từng hàm getter hoặc composable rất nhỏ. Đặt trace label bao quanh **vùng nghiệp vụ có câu hỏi hiệu năng rõ ràng**, và xem marker đó cùng main/RenderThread/GC.

## 6. Tạo trace section Kotlin an toàn cho CPU

Nếu System Trace chưa có tên riêng của thao tác filter, thêm một vài marker cố định bằng `android.os.Trace` hoặc AndroidX Tracing. Không dùng trace label chứa tên người dùng, token, ID ghi chú nhạy cảm hoặc nội dung văn bản.

### 6.1. Ví dụ Kotlin gắn marker ngắn

```kotlin
// performance/TraceMarkers.kt
import android.os.Build
import android.os.Trace

inline fun <T> tracedSection(
    label: String,
    block: () -> T
): T {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.JELLY_BEAN_MR2) {
        Trace.beginSection(label)
    }
    return try {
        block()
    } finally {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.JELLY_BEAN_MR2) {
            Trace.endSection()
        }
    }
}

// Chỉ đánh dấu phần cần điều tra, không log nội dung note.
fun filterNoteTitles(
    all: List<NoteSummary>,
    query: String
): List<NoteSummary> =
    tracedSection("Notes.FilterTitles") {
        all.filter { item ->
            item.title.contains(query, ignoreCase = true)
        }
    }
```

`NoteSummary` là data class của ứng dụng minh họa, ví dụ `data class NoteSummary(val id: String, val title: String)`. `label` ở đây nên là chuỗi **cố định, ngắn** để không lộ dữ liệu người dùng; code production có thể trực tiếp gọi `Trace.beginSection("Notes.FilterTitles")` trong `try/finally` thay vì helper.

**Ranh giới quan trọng:** marker đồng bộ `Trace.beginSection/endSection` chỉ nên bọc một **đoạn chạy đồng bộ trên cùng thread**, không dùng một `beginSection` trước `suspend` rồi `endSection` sau khi coroutine resume trên thread khác. Với coroutines dài, cần tracing/telemetry thiết kế cho async flow hoặc các đoạn sync nhỏ ở từng bước.

### 6.2. Khi nào marker có ích hơn profiler sampling?

Giả sử filter chỉ chạy 4 ms nhưng xảy ra 8 lần trong lúc người dùng gõ: sampling có thể cho thấy một vùng sử dụng CPU khá mơ hồ, còn trace marker `Notes.FilterTitles` giúp nhìn được mỗi lần bắt đầu/kết thúc. Nếu thấy marker lặp lại nhiều hơn số lần UI state thực thay đổi, xem việc collect StateFlow, state hoisting và recomposition.

Không biến mọi marker thành thống kê “thời gian CPU”: elapsed trace section có thể chứa scheduler delay/block, và một marker có thể được gọi nhiều lần trên các thread khác nhau. Đặt trace cạnh thread scheduling rồi mới kết luận.

### 6.3. Tracing Compose

Trên Compose hiện hành, **Composition Tracing** cho phép nhìn tên composable trong system trace khi thêm `androidx.compose.runtime:runtime-tracing` tương thích với Compose BOM. Nếu cần tìm *lý do* recomposition, tài liệu mới còn đề cập **Recomposition Tracing** với state reads/writes, nhưng tính năng này có overhead hơn và phù hợp **debug nguyên nhân**, không dùng dữ liệu đó làm số đo tốc độ đại diện production.

```kotlin
// app/build.gradle.kts — mẫu khai báo nếu dự án đã
// dùng Compose BOM tương thích với runtime tracing.
dependencies {
    implementation(
        platform(
            "androidx.compose:compose-bom:<compatible-bom>"
        )
    )
    implementation(
        "androidx.compose.runtime:runtime-tracing"
    )
}
```

`<compatible-bom>` là placeholder phải chọn theo version catalog/app. Thư viện runtime tracing/Compose Compiler/IDE/Android API phải tương thích; đừng copy một ví dụ tracing cũ với version cố định rồi ép cả dự án hạ phiên bản. Cần phân biệt **composition tracing (phù hợp profiling)** với **recomposition tracing tăng overhead (phù hợp debug)**; khuyến cáo chi tiết và ngưỡng API xem tài liệu chính thức.

### 6.4. Đọc trace trước khi sửa Compose

Nếu trace cho thấy lặp lại `Notes.FilterTitles` trên main mỗi khi người dùng gõ, có một số hướng **giả thuyết**:

- Chuyển filtering/sorting tốn CPU sang **ViewModel/repository** trên dispatcher thích hợp, giữ UI state đơn giản.
- Debounce truy vấn khi sản phẩm chấp nhận giảm số lần lọc, không để nhập liệu mất ký tự.
- Dùng Room `LIKE`/FTS/index cho search có nhiều dữ liệu, đánh giá SQLite query plan thực tế; không buộc duyệt 2.000 note trên main.
- Dùng `LazyColumn` với stable keys cho hàng, tránh decode thumbnail full-size mỗi recomposition.
- Tránh tạo list/formatter/bitmap tốn tài nguyên trong một composable đọc state quá rộng.

Chọn **một thay đổi** có bằng chứng, đo lại System Trace và memory allocations; không tối ưu cả năm cùng lúc rồi không biết bước nào hiệu quả.

## 7. Đọc bộ nhớ: Java heap, native, graphics, RSS và GC

Android có nhiều vùng bộ nhớ. Nếu chỉ nhìn **Java heap**, bạn có thể bỏ sót memory lớn từ image decoder, bitmap native pixels, OpenGL/graphics hoặc thread stacks. Nếu chỉ nhìn **RSS**, bạn không biết object Java nào đang giữ tài nguyên. Hai loại dữ liệu **bổ sung**, không thay thế nhau.

### 7.1. Những nhóm memory hay xuất hiện trong Profiler

| Nhóm | Thường chứa | Điều cần nhớ |
| --- | --- | --- |
| **Java** | Object Kotlin/Java, collections, ViewModel state, entity, strings. | Managed heap có GC; tăng tạm có thể là allocation hợp lệ. |
| **Native** | Bộ nhớ được cấp phát bởi native code/framework, thư viện ảnh, decoder. | Ứng dụng chỉ viết Kotlin vẫn có native allocations. |
| **Graphics** | Buffer phục vụ hiển thị pixel/surface/texture. | Khác Java objects; GPU/RenderThread ảnh hưởng footprint. |
| **Stack** | Bộ nhớ ngăn xếp của các thread. | Nhiều thread hơn có thể tăng footprint. |
| **Code** | DEX, native libraries, runtime code và resources. | Không mặc định là leak nếu code area ổn định. |
| **Others** | Các trang/loại bộ nhớ không phân loại chính xác. | Không tùy tiện quy về một library. |
| **RSS** | Trang bộ nhớ vật lý gắn với process tại thời điểm đo. | Có thể gồm anonymous, file-backed và shared; không bằng Java heap. |

Các cột và category chính xác thay đổi theo task/Android/IDE. **Java heap** thường chỉ phần được managed runtime quản lý; **Native Size** trong heap dump có thể rất lớn với object như `Bitmap`. Vì vậy khi người dùng phàn nàn RAM, phải kiểm tra **cả managed và native/graphics**.

### 7.2. Garbage collection (GC) là hiện tượng bình thường

GC giải phóng object **không còn được tham chiếu** trong managed heap. Khi app cuộn danh sách, việc dựng UI/dữ liệu có thể tạo object tạm:

```text
T0: Java heap 68 MiB
T1: cuộn nhanh → tạo nhiều object → 92 MiB
T2: GC chạy → 70 MiB
T3: không thao tác → khoảng 69–72 MiB
```

Đây **có thể** là allocation churn, không phải leak. Nếu GC diễn ra dày đặc và gần frame jank, cần tìm **đoạn code liên tục tạo object** bằng allocation recording. Nhưng dấu GC xuất hiện gần spike **chưa chứng minh quan hệ nhân quả**; xem System Trace cùng frame timeline.

### 7.3. Dạng tăng “răng cưa” và dấu hiệu giữ object lâu

```text
Trường hợp A — cấp phát tạm:
Heap |     /\      /\      /\
     |____/  \____/  \____/  \____
         alloc   GC  alloc  GC

Trường hợp B — mức đáy sau GC dần tăng:
Heap |       /\       /\         /\
     |  ____/  \_____/  \_______/  \____
     |__                              ↑
              baseline sau GC cao hơn
```

Mẫu B đáng điều tra, nhưng cũng có thể do **cache được thiết kế**, JIT, framework initialization hoặc data state dài hơn. Leak thật cần bằng chứng: **object lẽ ra đã được giải phóng vẫn bị một chuỗi tham chiếu reachable từ GC root giữ lại** khi nó không còn cần.

### 7.4. Heap tăng chưa chắc RSS tăng cùng tỷ lệ

Khi GC giải phóng object Java, runtime/allocator có thể **giữ các trang đã cấp phát để tái sử dụng** thay vì trả tất cả về hệ điều hành ngay. Vì thế:

- **Java live objects** giảm sau GC.
- **Committed heap/RSS** có thể giảm ít hoặc chậm hơn.
- **Native/graphics memory** có thể vẫn tăng vì thumbnail/surface.

Đừng bắt RSS phải trở về chính xác mức ban đầu sau mỗi lần thoát màn. So sánh nhiều vòng và heap dump để xác định **giữ nhầm Activity/Bitmap/observer** hay chỉ bộ nhớ được cache và có thể thu hồi.

## 8. Record Java/Kotlin Allocations để tìm object tạo quá nhiều

Tác vụ **Track Memory Consumption (Java/Kotlin Allocations)** trả lời: “Khi người dùng nhập/tua/scroll, **class nào** được cấp phát nhiều nhất và **stack nào** tạo chúng?”

Tài liệu Android Studio hiện hành yêu cầu **debuggable app (complete data)** để ghi Java/Kotlin allocations. Chế độ record **Full** có thể làm ứng dụng chậm rõ rệt; **Sampled** thu theo mẫu và thường phù hợp khi lượng object lớn.

### 8.1. Quy trình capture allocations

1. Chọn **Profile 'app' with complete data**/debuggable build trong Android Studio.
2. Profiler Home → chọn process NotePocket → **Track Memory Consumption (Java/Kotlin Allocations)**.
3. Chọn mode **Full** khi cần từng object và chấp nhận overhead; **Sampled** khi ghi workload tạo object dày.
4. Ghi baseline idle ngắn, rồi thực hiện chính xác một thao tác cuộn/tìm kiếm/mở ảnh.
5. Dừng recording và chọn **khoảng thời gian** có vấn đề.
6. Mở **Table**: xem class và `Allocations`, `Deallocations`, `Total Count`/remaining size.
7. Chọn class đáng chú ý → **Instance View**, **Allocation Call Stack** hoặc **Visualization** để tìm nơi tạo object.
8. Tạo giả thuyết: có đang tạo list/formatter/bitmap mới **mỗi frame** hay object được reuse hợp lý?
9. Sau khi sửa, đo lại cả allocation pattern lẫn frame jank; không chỉ giảm số object nếu UI vẫn chậm.

### 8.2. Đọc các cột allocations đúng nghĩa

| Chỉ số | Giải thích | Cách dùng |
| --- | --- | --- |
| **Allocations** | Số lần tạo object trong khoảng đã chọn. | Tìm nhóm cấp phát dày gây GC. |
| **Deallocations** | Số object được giải phóng trong khoảng. | Phân biệt object tạm với object còn. |
| **Total Count** | Object còn theo cách task tính (thường Allocations − Deallocations trong range). | Gợi ý object tồn tại cuối khoảng; không tự bằng leak. |
| **Allocations Size / Remaining Size** | Bytes tạo ra và còn lại theo công cụ. | Ưu tiên nơi tiêu nhiều byte, không chỉ đếm instance. |
| **Allocation Call Stack** | Stack cấp phát object. | Tìm code tạo ra object; không suy theo tên class đơn lẻ. |
| **Thread** | Thread cấp phát. | Biết cấp phát trên main hay background. |

Ví dụ giả lập ở một lượt cuộn:

| Class/nhóm | Allocations | Deallocations | Còn lại | Diễn giải ban đầu |
| --- | ---: | ---: | ---: | --- |
| `ArrayList` | 5.000 | 4.960 | 40 | Có thể tạo list lặp; xem stack trong filter. |
| `String` | 16.000 | 15.950 | 50 | Có thể gọi `lowercase()`/format mỗi item. |
| `Bitmap` | 120 | 50 | 70 | Đáng xem kích thước pixel và cache policy. |
| `NoteUiState` | 60 | 58 | 2 | Có thể bình thường với state updates. |

**Số liệu giả định**, không phải output của máy thật. Không ưu tiên `String` chỉ vì count lớn; nếu 70 `Bitmap` giữ native pixels hàng chục MB thì memory footprint có thể nghiêm trọng hơn, dù allocation count ít.

### 8.3. Full vs Sampled làm thay đổi giá trị đo

- **Full:** có thể ghi rất chi tiết nhưng overhead lớn, đặc biệt khi app tạo hàng nghìn object mỗi giây. Số liệu thời gian khi Full không nên dùng làm số “cuộn sẽ mất 50 ms ngoài đời”.
- **Sampled:** ít overhead hơn, nhưng có thể bỏ sót những allocation ngắn/nhỏ. Dùng để tìm **xu hướng và hotspot**, không coi số count là toàn bộ object thật.
- **Allocation recording** tự nó cũng có overhead về CPU/memory. Đo **tốc độ frame** ở profileable low-overhead mode riêng sau khi đã chẩn đoán.

### 8.4. Ví dụ lỗi tạo object trên mỗi recomposition

```kotlin
// Ví dụ rủi ro khi danh sách lớn và query cập nhật liên tục:
@Composable
fun ExpensiveNotesList(
    allNotes: List<NoteUi>,
    query: String
) {
    val visible = allNotes
        .map { note ->
            note.copy(title = note.title.lowercase())
        }
        .filter { note -> note.title.contains(query.lowercase()) }
        .sortedBy { it.title }

    // Mỗi lần cần tính lại có thể tạo nhiều
    // NoteUi và collection tạm. LazyColumn phía dưới
    // không tự giúp đoạn tính list ở trên trở nên rẻ.
    LazyColumn {
        items(visible, key = { it.id }) { note ->
            Text(note.title)
        }
    }
}
```

Đoạn này là **ví dụ phản mẫu**: vừa làm mất chữ hoa tiêu đề gốc, vừa tạo object không cần thiết và so `query.lowercase()` trong mỗi item. Không giữ code này như một “giải pháp” chỉ vì nó chạy.

Một cải tiến nhỏ vẫn cần đo:

```kotlin
// Đưa query normalization ra ngoài vòng lặp:
fun filterNotes(
    allNotes: List<NoteUi>,
    query: String
): List<NoteUi> {
    val normalized = query.trim()
    return allNotes.filter {
        it.title.contains(normalized, ignoreCase = true)
    }
}
```

Khi 2.000 note cần lọc nhiều lần, có thể chuyển xử lý sang ViewModel/repository hoặc truy vấn Room có index phù hợp. Nhưng `remember(allNotes, query) { ... }` chỉ có ích khi dữ liệu/keys immutable hoặc state update đúng: nếu bạn sửa `MutableList` tại chỗ mà Compose không theo dõi, cache kết quả cũ là lỗi tính đúng đắn. Với Room Flow, ưu tiên mô hình immutable snapshot/state stream rõ ràng.

### 8.5. Bớt allocation không đồng nghĩa đã sửa mọi jank

Sau khi chuyển filter, allocations trên main giảm 60%. Nhưng nếu frame vẫn trễ vì `ImageDecoder`/disk I/O hoặc GPU upload bitmap, phải tiếp tục xem System Trace. Một cải tiến đúng cần gắn với **triệu chứng người dùng** (frame/jank, latency, OOM), không chỉ một bảng allocations đẹp.

## 9. Capture Heap Dump để tìm object còn được giữ

**Analyze Memory Usage (Heap Dump)** chụp ảnh trạng thái Java heap tại một thời điểm để kiểm tra **class, instance, size và chuỗi references**. Nó thích hợp khi nghi **memory leak** hoặc nhiều `Bitmap`/object lớn còn lại sau khi rời màn.

Với Android Studio hiện hành, dùng **debuggable/complete data** cho heap dump; heap dump có thể làm bộ nhớ tăng tạm thời và gây pause lúc capture, nên **không** dùng chính đỉnh heap trong lúc dump làm số liệu workload.

### 9.1. Quy trình kiểm tra leak trong NotePocket

1. Mở app debuggable và để về trạng thái ổn định; ghi lượng memory.
2. Vào màn xem ảnh đính kèm, mở/đóng ảnh; lặp 10 lần, hoặc xoay màn nếu nghi Activity leak.
3. Trở về NotesList và bảo đảm các màn ảnh cũ **không còn được dùng**.
4. Cho runtime cơ hội thu hồi object; có thể kích hoạt GC qua công cụ khi phục vụ điều tra, nhưng không xem GC cưỡng bức là hành vi production.
5. Profiler → **Analyze Memory Usage (Heap Dump)** → capture.
6. Xem **Summary** và filter `Activity/Fragment leaks`, `Duplicate Bitmaps` khi phiên bản IDE có hỗ trợ.
7. Chọn class nghi ngờ: `MainActivity`, `PhotoViewerState`, `Bitmap`, `ComposeView`, `NoteImageCache`...
8. Mở từng **instance**, xem **Retained Size/Retained Native Size**, `Fields`, `References` và đường tới **GC Root**.
9. Kiểm tra object còn được giữ vì lifecycle hợp lệ, cache chủ ý, hay **tham chiếu sai**. Sửa đúng chỗ và lặp cùng kịch bản/heap dump.

### 9.2. Các chỉ số trong Heap Dump

| Chỉ số | Nó đo gì? | Cách đọc |
| --- | --- | --- |
| **Total Count** | Số instance class được thấy trong heap snapshot. | Nhiều instance không tự là leak; xét lifecycle. |
| **Shallow Size** | Bytes Java heap trực tiếp của object. | Không tính sâu toàn bộ object nó giữ. |
| **Retained Size** | Tổng lượng Java heap bị giữ lại nếu object/nhánh thống trị không còn reachable. | Tìm object có tác động thu hồi lớn; không chỉ nhìn shallow. |
| **Native Size** | Bộ nhớ native liên quan object, khi có dữ liệu. | Đáng chú ý với `Bitmap` pixels. |
| **Retained Native Size** | Native memory bị giữ lại qua object, khi hỗ trợ. | Giải thích app Kotlin vẫn tăng native RAM. |
| **References / GC Root** | Ai đang tham chiếu tới instance, vì sao nó còn sống. | Đường dẫn xác minh retention/leak. |

Một `Bitmap` có thể có **shallow Java size nhỏ** nhưng **native size lớn**. Nếu chỉ sort theo shallow, bạn có thể bỏ qua hàng chục MB pixel data. Công cụ hiện hành còn hỗ trợ phân tích **duplicate bitmaps** và **Activity/Fragment leaks** trong những bản Android Studio mới; sự hiện diện/tên filter tùy phiên bản.

### 9.3. Shallow vs retained bằng hình dung

```text
GC Root: Application singleton
    |
    v
PhotoCacheManager       Shallow 64 bytes
    |
    +---- Activity cũ    nhiều object theo View/Compose tree
    |         |
    |         +--- Bitmap 1 (native pixels)
    |         +--- State/List/Callbacks
    |
    +---- Bitmap 2 (native pixels)

Shallow(PhotoCacheManager) rất nhỏ,
nhưng Retained(PhotoCacheManager) có thể rất lớn.
```

Nếu một singleton app-scoped giữ `Activity` cũ sau khi người dùng rời Activity, chuỗi reference có thể giữ cả cây Compose và nhiều object khác. **Retained Size** giúp ưu tiên nguồn giữ lại, nhưng giá trị không phải tổng tuyệt đối “nó tự cấp phát” và có thể phụ thuộc dominator/reference graph.

### 9.4. Nhận diện leak và tránh kết luận vội

Một `MainActivity` sau rotation **không tự là leak ngay lập tức**: framework có lifecycle chuyển trạng thái, garbage collector chưa chạy và các tác vụ chuyển tiếp còn đang xử lý. Leak đáng tin khi:

- Activity/Fragment/ComposeView cũ **đáng ra đã hủy**.
- Sau thời gian ổn định/GC, instance đó vẫn reachable.
- Có reference path giữ từ singleton/observer/job/cache không còn hợp lệ.
- Hiện tượng lặp nhiều vòng tạo thêm Activity/bitmap retained và bộ nhớ tăng.

Với NotePocket single-activity, vẫn có thể leak **host Activity**, `ComposeView`, state holder, observer, callback. Không có Fragment không có nghĩa “Compose không thể leak”.

### 9.5. Ví dụ giữ Activity sai trong singleton

```kotlin
// PHẢN MẪU — không dùng trong production.
object PhotoPreviewRegistry {
    var activity: android.app.Activity? = null
}

// Activity đăng ký:
PhotoPreviewRegistry.activity = this

// Khi Activity bị recreate, object có thể
// vẫn giữ tham chiếu tới instance Activity cũ.
```

Cách sửa tùy nhu cầu thực:

- Không lưu `Activity` trong app singleton khi chỉ cần `Context` ứng dụng cho thao tác lâu dài; dùng `applicationContext` nếu nghiệp vụ cho phép.
- Nếu cần observer gắn màn, đăng ký/hủy theo lifecycle, ví dụ `DisposableEffect` có `onDispose`.
- Không capture `Activity`/View trong một lambda giữ dài hạn ở singleton/Worker.
- Không giữ `Bitmap` gốc trong ViewModel/`rememberSaveable` khi ảnh cần lưu bằng file/URI; dùng image loader có caching/downsample và lifecycle phù hợp.
- Nếu dùng một cache có giới hạn, định nghĩa **ngân sách, eviction và mức sử dụng theo vòng đời**.

### 9.6. Ví dụ observer Compose dọn khi rời composition

```kotlin
// Giả định có nguồn observer app-scoped:
interface SyncProgressSource {
    fun addListener(listener: (Int) -> Unit)
    fun removeListener(listener: (Int) -> Unit)
}

@Composable
fun SyncProgressIndicator(
    source: SyncProgressSource
) {
    var progress by remember {
        mutableIntStateOf(0)
    }

    DisposableEffect(source) {
        val listener: (Int) -> Unit = {
            progress = it
        }
        source.addListener(listener)
        onDispose {
            source.removeListener(listener)
        }
    }

    Text("Đồng bộ: $progress%")
}
```

Mẫu này minh họa **cặp add/remove tương ứng**. Để code Kotlin chạy riêng, cần import Compose runtime và UI `Text`, hoặc đặt đoạn trong file đã import chúng:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
```

Đây là **mã ví dụ**, không giả định API `SyncProgressSource` đã tồn tại trong dự án. Khi nguồn phát sự kiện không bảo đảm main thread, phải đưa cập nhật state về đường luồng/thread hợp lệ. App thật có thể dùng `Flow/collectAsStateWithLifecycle` thay cho listener thủ công; dù vậy việc chọn đúng owner/lifecycle vẫn cần kiểm chứng.

## 10. Trường hợp ảnh ghi chú: phân biệt cache hợp lệ, duplicate bitmap và leak

Ứng dụng NotePocket cho phép mở nhiều ảnh đính kèm trong một ghi chú. Bộ nhớ **có thể tăng hợp lý** khi thumbnail được cache để cuộn lại mượt hơn. Nhưng nếu mỗi lần mở màn lại decode ảnh gốc vào nhiều `Bitmap` không giải phóng, footprint có thể tăng nhanh.

### 10.1. Ước lượng kích thước ảnh trước khi kết luận

Ảnh 2.000 × 1.500 pixel ở dạng `ARGB_8888` có kích thước pixel raw xấp xỉ:

\[
2000 \times 1500 \times 4 = 12{,}000{,}000\ \text{bytes} \approx 11.44\ \text{MiB}
\]

Ảnh JPEG lưu trong file có thể chỉ vài trăm KiB hoặc vài MiB vì được nén. **File size JPEG không bằng RAM của bitmap đã decode.** Một ảnh 4.000 × 3.000 pixel `ARGB_8888` cần khoảng **48 MB (thập phân)**, tương đương **45,78 MiB** cho pixel buffer, chưa tính metadata, texture, cache, decoder và nhiều bản sao.

Nếu heap dump cho thấy sáu bitmap giống nhau, mỗi bitmap giữ khoảng 11,44 MiB native pixels, chỉ riêng pixel buffer có thể vượt **68 MiB**, nhưng phải kiểm tra số bản sao thực tế, pixel format và retained references. Không cộng hai lần cùng một vùng memory nếu chart đã bao gồm shared/native accounting.

### 10.2. Cải tiến theo bằng chứng thay vì “xóa mọi cache”

Các hướng hợp lý khi thấy `Duplicate Bitmaps`/allocation churn:

- Đọc ảnh theo **kích thước hiển thị**, downsample trước khi decode; không dựng ảnh gốc 12 MP cho thumbnail 120 dp.
- Dùng một image loader có caching, lifecycle và decode background phù hợp (Coil/Glide); tránh gọi `BitmapFactory.decodeFile` trong thân `@Composable`.
- Dùng URI/path ổn định để cache có thể tái sử dụng cùng tài nguyên; đừng tạo mỗi lần một model key ngẫu nhiên làm cache miss.
- Định nghĩa cache budget/eviction; không giữ list `Bitmap` trong singleton/vĩnh viễn chỉ vì người dùng từng mở màn.
- Nếu ảnh được chia sẻ giữa hai màn, phân biệt **cache chủ ý** (bounded, được dùng lại) với **Activity leak** (tham chiếu đến màn đã hủy).
- Khi dùng WorkManager upload ảnh, truyền **URI/path/ID** nhỏ trong `Data`, không đưa cả pixel buffer vào input.
- Khi thực hiện phép biến đổi ảnh, bảo đảm đóng stream, cursor và object tài nguyên theo API; không chỉ dựa vào GC cho tài nguyên ngoài managed heap.

### 10.3. So sánh ba đồ thị của cùng kịch bản

| Tín hiệu sau 10 lần mở/đóng ảnh | Giả thuyết A: cache hợp lệ | Giả thuyết B: leak |
| --- | --- | --- |
| Heap tăng lúc mở ảnh | Có | Có |
| GC diễn ra | Có thể có | Có thể có |
| Mức sau GC sau nhiều vòng | Ổn định quanh budget hoặc tăng rồi chững | Tiếp tục tăng khi màn đã đóng |
| Heap Dump: Activity cũ | Không còn sau khi hết lifecycle/GC | Vẫn reachable qua nguồn giữ tham chiếu |
| Retained Native Size | Cache có chủ đích, bounded | Bitmap/decoder bị tham chiếu sai quá lâu |
| Sau sửa và test lại | Không nhất thiết phải về 0 | Đường giữ sai biến mất, baseline ổn định hơn |

**Một heap dump không đủ** nếu muốn khẳng định quy luật tăng theo thời gian; nên so snapshot sau nhiều vòng với cùng trạng thái, và xem chuỗi tham chiếu tới GC root. Nếu cần bằng chứng về native memory chuyên sâu ngoài Java heap, có thể phải dùng công cụ bổ sung và OS metrics phù hợp.

## 11. Gắn kết quả Profiler với Compose, ViewModel, Room và WorkManager

Một trace cho thấy `DefaultDispatcher-worker-1` hoặc `WM.task-1` không tự kết luận **Compose hoặc WorkManager có lỗi**. Cần truy theo đường dữ liệu và lifecycle của ứng dụng.

### 11.1. Đọc theo luồng ứng dụng offline-first

```mermaid
sequenceDiagram
    participant UI as Compose UI / main
    participant VM as ViewModel / StateFlow
    participant DB as Room / DB executor
    participant W as WorkManager / CoroutineWorker
    participant API as Backend

    UI->>VM: Nhập query / nhấn Lưu
    VM->>DB: Query hoặc transaction (ngoài main)
    DB-->>VM: Flow phát state
    VM-->>UI: StateFlow → recomposition
    W->>DB: Đọc outbox khi có constraints
    W->>API: Gửi pending operation
    API-->>W: ACK
    W->>DB: Transaction cập nhật sync status
    DB-->>VM: Flow phát state mới
    VM-->>UI: Hiển thị đã đồng bộ
```

**Nút thắt có thể ở nhiều đoạn:**

- **UI:** một `LazyColumn` item decode bitmap lớn trên main, filter danh sách trong composition, hoặc layout quá nhiều node mỗi frame.
- **ViewModel:** biến đổi danh sách hàng nghìn ghi chú khi StateFlow phát mỗi ký tự, không debounce/cancel phù hợp.
- **Room:** query thiếu index/full-text, transaction lớn hoặc gọi blocking main thread.
- **WorkManager:** Worker lấy quá nhiều pending operations hoặc chạy CPU nặng cùng lúc người dùng thao tác; update status quá thường xuyên tạo Flow emissions liên tiếp.
- **Image loader:** cache miss/decode ảnh gốc và graphics/native allocations, đặc biệt khi thumbnail.
- **OS/thiết bị:** thermal throttling, background load, GC, scheduler, storage chậm.

Không suy “tên thread có WM” = WorkManager là nguyên nhân jank. Phải xem nó **cạnh tranh CPU/memory với main vào thời điểm frame trễ** hoặc giữ tài nguyên lâu quá mức không.

### 11.2. Ví dụ ViewModel chuyển filter nặng ra khỏi UI thread

Đây là một mẫu **nghiệp vụ giả định**, không phải thay thế tự động cho code dự án. Giả sử repository phát danh sách đã lưu trong Room và người dùng gõ query:

```kotlin
// domain/NoteSummary.kt
data class NoteSummary(
    val id: String,
    val title: String,
    val preview: String
)
```

```kotlin
// domain/NotesFiltering.kt
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flowOn

fun observeFilteredNotes(
    notes: Flow<List<NoteSummary>>,
    query: Flow<String>,
    dispatcher: CoroutineDispatcher = Dispatchers.Default
): Flow<List<NoteSummary>> =
    combine(notes, query) { all, text ->
        // Khi đo, chú ý: với list rất lớn,
        // filter được thực hiện ở dispatcher chọn.
        all.filter {
            it.title.contains(text.trim(), ignoreCase = true)
        }
    }.flowOn(dispatcher)
```

`flowOn(Dispatchers.Default)` chuyển upstream transformation trong pipeline này khỏi collector/UI thread. Điều đó có thể hữu ích với một transform tốn CPU, nhưng **không bảo đảm app mượt hơn**: chi phí chuyển context, list copies và tần suất Flow emission cũng cần đo. Room DAO Flow thường dùng executor thích hợp cho query; không chuyển DAO sang Default một cách mù quáng và không thay index cần thiết bằng phép `filter` trên toàn bộ dữ liệu nếu số ghi chú rất lớn.

Trong ViewModel, có thể dùng `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...), initial)` để phát UI state; Compose dùng `collectAsStateWithLifecycle()`. Khi cần hủy phép search cũ trước khi xử lý query mới, xem `debounce`/`mapLatest` và cancellation. **Không** nuốt `CancellationException` trong pipeline để rồi cập nhật kết quả search cũ lên màn mới.

### 11.3. Dùng Room/SQLite để thay thuật toán trên main khi phù hợp

Nếu profiler cho thấy `Notes.FilterTitles` chiếm CPU, giải pháp thay thế có thể là truy vấn có index:

```kotlin
// Room DAO minh họa, syntax cần phù hợp schema thật.
@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
            "WHERE ownerAccountId = :owner AND " +
            "title LIKE '%' || :query || '%' " +
            "ORDER BY updatedAt DESC"
    )
    fun observeMatchingNotes(
        owner: String,
        query: String
    ): Flow<List<NoteEntity>>
}
```

**Quan trọng:** `LIKE '%query%'` có leading wildcard thường **không tận dụng B-tree index cho substring search**. Nếu có hàng chục nghìn ghi chú hoặc search phức tạp, cân nhắc **SQLite FTS** hoặc index/chiến lược tìm kiếm khác, kiểm tra `EXPLAIN QUERY PLAN` và thời gian query trên dữ liệu thực. Query ví dụ chưa có escaping/wildcard literal/FTS syntax, nên không dùng trực tiếp cho search text không tin cậy mà bỏ qua thiết kế keyword matching. Room bind arguments chống SQL injection ở phần giá trị bind, nhưng pattern `%`/`_` vẫn có nghĩa đặc biệt trong LIKE.

Đừng tối ưu SQL bằng cách bỏ `WHERE ownerAccountId=:owner`: giảm thời gian query nhưng làm lộ ghi chú của tài khoản khác là lỗi nghiêm trọng hơn hiệu năng.

### 11.4. WorkManager không phải main-thread CPU, nhưng có thể ảnh hưởng gián tiếp

`CoroutineWorker` thường làm việc trên coroutine/worker executor, có thể đọc Room và gọi mạng mà không chặn UI trực tiếp. Dù vậy:

- Upload ảnh lớn có thể khiến memory/native buffers tăng, cạnh tranh CPU với decode thumbnail.
- Retry loop sai có thể làm CPU chạy liên tục khi không có mạng, tiêu pin và gây pressure.
- Cập nhật `syncStatus` quá thường xuyên trong Room có thể tạo UI state churn/recomposition.
- Một Worker đọc cả bảng outbox rồi giữ snapshot lớn trong RAM có thể làm peak heap tăng.
- Nếu Worker gọi API blocking trên main qua một đường callback không đúng, UI vẫn có thể bị block.

Đo **CPU/thread và memory** trong hai điều kiện: sync off và sync on với cùng dataset (hoặc fake backend), rồi đối chiếu. Đừng đổi `ExistingWorkPolicy`/retry chỉ để đẹp biểu đồ mà phá khả năng đồng bộ bền vững.

### 11.5. Khi phát hiện hot loop trong Composable

Tránh thực thi biến đổi dữ liệu nặng trực tiếp trong thân Composable cho mỗi lần state thay:

```kotlin
// Phản mẫu: mỗi recomposition có thể lọc/sort dữ liệu lớn.
@Composable
fun NoteListSlow(
    all: List<NoteSummary>,
    query: String
) {
    val visible = all
        .filter { it.title.contains(query, ignoreCase = true) }
        .sortedByDescending { it.title }
    LazyColumn {
        items(visible, key = { it.id }) {
            Text(it.title)
        }
    }
}
```

Nhưng **không kết luận tất cả lọc trong Compose là sai**. Nếu list nhỏ, chi phí thấp và state ổn định, refactor lớn có thể không đáng. Cần đo tổng frame latency/CPU trước–sau. Với `LazyColumn`, chỉ item composition là lazy; **tạo toàn bộ `visible` trước `LazyColumn` không tự trở thành lazy**.

## 12. Quy trình đo trước–sau có thể lặp lại

Một tối ưu phải được kiểm tra bằng **số liệu so sánh cùng điều kiện** và **tính đúng đắn nghiệp vụ**. Công thức “một lần trước, một lần sau” dễ bị nhiễu bởi thermal, GC, JIT/compilation, caching và một số tác vụ hệ thống.

### 12.1. Phiếu ghi cấu hình phép đo

```text
PERF CASE: NP-PERF-04
Vấn đề: cuộn NotesList có jank; mở/đóng ảnh làm RAM tăng.

Thiết bị: Model Q, Android API 35, màn 60 Hz, RAM 6 GiB
App build: release-derived profileable cho System Trace
           debuggable cho allocations và heap dump
App commit: <id được nhóm ghi trong quy trình thực tế>
Dataset: 2.000 note/50 ảnh mẫu, seed không đổi
Tài khoản: test account, local DB cùng trạng thái ban đầu
Mạng: offline; WorkManager upload không chạy ở bài cuộn
Tình trạng máy: không battery saver/thermal throttling rõ rệt
Warmup: 2 vòng (không tính số liệu)
Đo: 5 vòng sau warmup, cùng thao tác UI
Thước đo chính: janky frame count/ratio, p95 frame duration
Chẩn đoán: CPU trace, FilterNotes time, memory allocation,
            heap after GC và retained references
```

`<id ...>` chỉ là placeholder cho mã revision/build; không lấy số liệu mock này đưa vào báo cáo KPI thực. Trong sản phẩm thật, dùng phiên bản build/commit chính xác để người khác tái hiện.

### 12.2. Cần đồng nhất mục đích đo

| Đang đo | Dùng gì? | Không nên dùng gì để kết luận |
| --- | --- | --- |
| **Tại sao frame giật** | Profileable + System Trace/Janky frames | Chỉ nhìn một con số CPU% live. |
| **Hàm nào tốn CPU** | Callstack Sample / method trace ngắn | Chỉ nhìn tên method trong Logcat. |
| **Object tạo nhiều** | Debuggable + Java/Kotlin Allocations | Dùng CPU peak để đo số object. |
| **Object nào bị giữ** | Debuggable + Heap Dump, references | Chỉ nhìn đường Java heap trước GC. |
| **RAM tiến trình** | RSS/system memory, theo cùng phạm vi | Chỉ dùng shallow size của một class. |
| **Performance regression liên tục** | Macrobenchmark/CI chuẩn hóa + traces | Chỉ đo một lần bằng debug build. |

Tác vụ **Heap Dump** có thể dừng app hoặc tăng memory tạm; không dùng ngay thời điểm capture heap dump để so FPS production. **Java/Kotlin Full Allocations** có overhead rõ; dùng để tìm thủ phạm, rồi đo speed riêng với mode overhead thấp.

### 12.3. Lặp và ghi cả phân tán, không chỉ trung bình

Với thời gian frame, số liệu hữu ích:

- **Median/p50:** mức điển hình.
- **p90/p95/p99:** đuôi phân phối và những trường hợp tệ hơn (đủ số lượng frame để ước lượng).
- **Janky frames:** tỉ lệ frame trễ deadline theo tiêu chí của hệ thống/tool.
- **CPU main thread** ở cùng đoạn (sampling/trace).
- **Peak memory** và mức sau GC khi về cùng trạng thái ổn định.

Nếu có quá ít mẫu, đừng diễn giải p99 như một kết luận tin cậy. Chụp ít nhất vài lượt ở cùng điều kiện và xem **xu hướng/độ biến động**, không chỉ một con số đẹp. Phép kiểm chứng gần production nên dùng công cụ **Macrobenchmark** và build profileable khi cần regression automation; Profiler là công cụ **chẩn đoán nguyên nhân**.

### 12.4. Không sửa ba yếu tố cùng lúc

Ví dụ, bạn đồng thời:

1. Chuyển lọc tìm kiếm ra khỏi main.
2. Đổi image cache.
3. Tắt đồng bộ WorkManager.

Nếu jank giảm, không biết bước nào có tác dụng và có thể đã đánh đổi chức năng offline. Tốt hơn đo baseline, thay một yếu tố nghi ngờ cao nhất, lặp cùng kịch bản, giữ log quyết định. Có thể kiểm tra tương tác giữa thay đổi sau khi từng yếu tố đã được đánh giá.

### 12.5. Kết luận phải kèm phương pháp và giới hạn

Mẫu báo cáo ngắn:

```text
Trước thay đổi: 5 lượt, mỗi lượt 200 frames, thiết bị Q/60Hz.
Sau thay đổi: cùng thiết bị, build profileable, cùng 2.000 note.
Quan sát: tỉ lệ janky frames giảm từ X% xuống Y%,
đo bằng System Trace trên các lượt kịch bản giống nhau.
Hotspot "Notes.FilterTitles" trên main giảm theo trace.
Giới hạn: chỉ đo một model/Android API, workload offline;
chưa đo khi WorkManager upload/thiết bị RAM thấp.
Kế tiếp: kiểm tra UX đúng khi gõ liên tục và test nhiều máy.
```

Tùy product team, có thể dùng bảng lưu thủ công, issue performance và trace artifact. Không gửi **heap dump chứa dữ liệu người dùng thật** lên repository public hoặc bug tracker ngoài phạm vi phê duyệt.

## 13. Ví dụ điều tra đầy đủ: search giật và RAM giữ ảnh

Đây là **bộ số đo giả định để học cách phân tích**, không phải recording đã thực hiện. Mục đích là rèn cách đọc chứng cứ, tính mức thay đổi và chọn bước tiếp theo.

### 13.1. Case A — tìm kiếm “Kotlin” làm main thread bận

Điều kiện cố định:

- Thiết bị Q, màn 60 Hz, bản **profileable**, 2.000 ghi chú giả.
- Offline để tránh Worker upload gây nhiễu.
- Sau warmup, có **5 lượt gõ và cuộn giống nhau**.
- System Trace thấy `Notes.FilterTitles` nằm trên **main thread** trong đoạn tương ứng với gõ.
- Team đề xuất chuẩn hóa query một lần và chuyển lọc tốn CPU sang pipeline ViewModel/repository.

Thời gian `Notes.FilterTitles` theo từng lượt, đơn vị **ms**:

| Lượt | Trước tối ưu | Sau tối ưu |
| --- | ---: | ---: |
| 1 | 30 | 10 |
| 2 | 32 | 9 |
| 3 | 34 | 11 |
| 4 | 31 | 9 |
| 5 | 33 | 11 |
| **Median** | **32** | **10** |

Tính giảm median:

\[
\frac{32-10}{32}\times100\% = 68{,}75\%
\]

Điều này là **thời gian đoạn filter được trace giảm**, không tự động nghĩa hiệu năng tổng ứng dụng tăng 68,75%. Phải xem frame timeline và nguồn đo có cùng overhead/điều kiện không.

Các chỉ số frame được giả định đã tổng hợp trên **1.000 frame mỗi giai đoạn** (200 frame mỗi lượt, 5 lượt):

| Chỉ số | Trước | Sau |
| --- | ---: | ---: |
| Tổng frame quan sát | 1.000 | 1.000 |
| Janky frames theo Profiler | 120 | 40 |
| **Janky frame ratio** | **12%** | **4%** |
| p95 frame duration | 24,0 ms | 16,5 ms |
| Filter median | 32 ms | 10 ms |

Tỉ lệ jank giảm **8 điểm phần trăm** (12% → 4%), tương đương giảm **khoảng 66,7% theo tỉ lệ tương đối**. p95 frame duration giảm:

\[
\frac{24{,}0-16{,}5}{24{,}0}\times100\% = 31{,}25\%
\]

**Kết luận có thể bảo vệ:** Trong kịch bản trên máy Q, thời gian filter ở đoạn trace và tỉ lệ janky frames đều giảm rõ rệt sau thay đổi. Chưa thể khẳng định kết quả trên mọi thiết bị, mọi tốc độ làm tươi hoặc khi WorkManager đang đồng bộ. Cần kiểm tra tính đúng đắn của search, sự kiện khi người dùng gõ liên tục, và đo thêm trên thiết bị cấu hình thấp.

### 13.2. Case B — RAM tăng sau mỗi lần mở ảnh

Điều kiện **độc lập** với Case A: app bản **debuggable** cho Heap Dump và Java/Kotlin allocations; vào ảnh đính kèm 2.000 × 1.500 px, đóng màn rồi quay về danh sách, lặp 3 chu kỳ. Đo ở cùng trạng thái ổn định sau GC và chờ lifecycle hợp lý.

| Điểm đo | Trước sửa: Java/native footprint liên quan (MiB, giả định) | Sau sửa (MiB, giả định) |
| --- | ---: | ---: |
| Trước khi mở ảnh | 72 | 73 |
| Sau đóng ảnh lần 1 | 84 | 74 |
| Sau đóng ảnh lần 2 | 96 | 74 |
| Sau đóng ảnh lần 3 | 108 | 75 |

Trước sửa: mức đáy tăng từ **72 lên 108 MiB**, tức **+36 MiB = +50%** so với baseline trong tình huống giả định. Sau sửa: từ 73 lên 75 MiB, tăng **2 MiB**, khoảng **2,74%**. Chênh lệch này phù hợp với giả thuyết bộ nhớ được giữ qua các lần mở màn, nhưng **không đủ để kết luận leak** nếu chưa có heap references.

Giả sử Heap Dump của bản trước cho thấy:

```text
GC Root
 -> PhotoPreviewRegistry (Application singleton)
 -> old MainActivity / Compose state holder
 -> Bitmap-A, Bitmap-B, Bitmap-C
    (mỗi ảnh 2.000x1.500 ARGB_8888)
```

Ba bitmap raw có pixel buffer khoảng:

\[
3 \times 2000 \times 1500 \times 4
=36{,}000{,}000\ \text{bytes}
\approx34{,}33\ \text{MiB}
\]

Số **34,33 MiB** là ước lượng pixel bytes của ba bitmap, **không nhất thiết đúng bằng** mức tăng giả định 36 MiB, vì còn runtime/framework/allocator overhead và cách accounting của đồ thị. Với reference path trên, hướng sửa có căn cứ là **bỏ singleton giữ Activity**, dùng image loader downsample/cache có budget, và dọn observer trong `onDispose`.

**Kết luận sau sửa:** Mức bộ nhớ sau khi đóng ảnh gần ổn định hơn. Để tuyên bố leak đã hết, phải chụp lại heap và kiểm tra **Activity cũ không còn retained** theo vòng đời sau GC. Chỉ một đồ thị xuống thấp không chứng minh mọi leak đã biến mất.

### 13.3. Case C — CPU tăng khi WorkManager đồng bộ

Giả định một lượt **khác**: khi đang ở NotesList, WorkManager chạy gửi outbox; CPU usage tiến trình tăng, nhưng System Trace cho thấy main thread không bị block và không có thêm janky frames.

Kết luận đúng: `Worker` tiêu CPU là **đáng quan sát về pin/nhiệt/throughput**, nhưng chưa có bằng chứng rằng nó gây lag UI. Tiếp tục kiểm tra duration/retry/throttling/queue và bộ nhớ khi upload. Đừng tắt WorkManager chỉ vì biểu đồ CPU tăng: nó có thể đang thực hiện công việc mà người dùng mong đợi.

### 13.4. Vì sao Case A, B, C phải tách?

- **Case A** dùng build profileable để đánh giá tương đối ít overhead; phép đo tập trung CPU/frame.
- **Case B** dùng debuggable để phân tích heap/allocations, có overhead khác và ngữ cảnh ảnh.
- **Case C** bật WorkManager, làm thay đổi workload/nhiệt/mạng.

Không ghép các giá trị trên thành một báo cáo “thời gian và RAM cải thiện chung trong cùng một lượt đo” nếu chúng đến từ ba kịch bản khác nhau. Nếu muốn so sánh tổng thể, phải thiết kế một thí nghiệm tổng thể riêng với cùng điều kiện.

## 14. Bảng dấu hiệu, nguyên nhân có thể và bước tiếp theo

| Dấu hiệu | **Giả thuyết cần xác minh** | Công cụ / bước kiểm tra |
| --- | --- | --- |
| Không thấy Profiler task cần dùng | Chưa chọn process, thiết bị không hỗ trợ, sai build mode/IDE version. | Chọn đúng process; đọc yêu cầu task/API; profileable vs debuggable. |
| Không lấy được Heap Dump | Đang dùng **profileable** thay vì debuggable. | Profile app with complete data, rồi capture Heap Dump. |
| Java/Kotlin allocations rất chậm | Đang record **Full** trên workload tạo nhiều object. | Dùng Sampled để tìm trend; đo tốc độ bằng profileable riêng. |
| System Trace không có tên hàm Kotlin | System trace chỉ thấy slices đã instrument. | Thêm marker/Compose tracing khi phù hợp hoặc Callstack Sample. |
| CPU spike nhưng không biết thủ phạm | Chỉ nhìn Live Telemetry, chưa có stack/thread. | Callstack Sample, System Trace, time range. |
| CPU thấp, UI vẫn đứng | Main bị chặn lock/binder/I/O hoặc scheduling. | System Trace Threads, inspect WAIT/RUNNABLE và caller. |
| Main thread RUNNING lâu trước frame trễ | Lọc/sort/decode hoặc layout/draw nặng. | Trace marker, Top Down/Bottom Up, Frame Lifecycle. |
| `RenderThread`/GPU trễ | Bottleneck rendering/graphics, không nhất thiết Kotlin filter. | Display/GPU tracks, UI jank tooling. |
| Một method Total lớn, Self nhỏ | Callee chiếm phần lớn thời gian. | Expand Top Down/Call Chart, inspect children. |
| Flame Chart rộng bị tưởng là một lần chậm | Flame aggregates nhiều call stacks giống nhau. | Threads timeline/Call Chart cho thời điểm thật. |
| Method trace báo thời gian tăng đột biến | Instrumentation overhead đáng kể. | Record ≤5s, dùng sampling/system trace cho đo gần production. |
| GC liên tục khi cuộn | Tạo object tạm lớn hoặc allocator pressure. | Allocation tracking, class và stack, frame correlation. |
| Java heap tăng rồi giảm sau GC | Có thể hành vi allocation bình thường. | Lặp nhiều lần, xem mức đáy và heap dump. |
| Java heap giảm nhưng RSS còn cao | Native/graphics/file map/allocator retention. | System Trace RSS, heap native size, image buffers. |
| Heap dump có `Bitmap` shallow nhỏ | Pixel data nằm native. | Native Size, Retained Native Size, image preview. |
| Nhiều Bitmap giống nhau | Duplicate decoding/caching model key sai. | Duplicate Bitmaps filter, allocation stacks và cache policy. |
| Activity cũ còn sau rotation | Singleton/observer/lambda/coroutine giữ context. | Heap Dump reference path, GC root, kiểm tra lifecycle. |
| ViewModel sống lâu hơn Activity | Có thể **bình thường** qua configuration change. | Xem expected ViewModel lifecycle, không mặc định gọi leak. |
| Memory tăng với 2.000 notes | Data/list giữ nhiều, cache lớn hoặc DB loading eager. | Heap list sizes, retained graph, RSS và query design. |
| Worker nhiều thread/CPU | Retry loop, concurrency cao hoặc sync thật đang chạy. | WorkManager status/log, thread timeline, fake backend và constraints. |
| Recording baseline khác nhau | JIT/cache/thermal/background apps và dataset không đồng nhất. | Warmup, cố định biến, 5+ lượt, giữ điều kiện. |
| p95 biến động lớn | Thiếu mẫu, thiết bị bị thermal/thay refresh rate. | Thu nhiều frame/lượt, tách thiết bị và trạng thái thermal. |
| Sửa xong CPU giảm nhưng app vẫn jank | Bottleneck khác: render/I/O/bitmap hoặc GPU. | Quay lại System Trace, không dừng ở CPU%. |
| Heap Dump còn Activity sau một lần quay lại | Object chưa qua GC hoặc lifecycle chưa kết thúc. | Lặp, chờ ổn định, inspect References rồi kết luận. |
| Export heap dump chứa dữ liệu nhạy cảm | Object/strings/bitmap trong app có thể lộ. | Fake data, hạn chế chia sẻ, quyền truy cập và retention. |
| Benchmark trên debug nhưng nói “production giảm 50%” | Overhead/debug variant làm kết quả méo. | Profileable/Macrobenchmark trên build tương ứng và nhiều máy. |

### 14.1. Câu hỏi trước khi quyết định sửa code

1. Vấn đề người dùng nhìn thấy là **latency, jank, OOM hay battery**?
2. Dữ liệu đo có **đúng build/process/thời điểm** không?
3. CPU spike xuất hiện trên **main** hay thread nền?
4. Main đang **RUNNING** hay **WAITING**?
5. Có dấu **frame missed deadline** trùng đoạn không?
6. Java heap, native/graphics và RSS có cùng tăng không?
7. Heap Dump có **reference path** cho object không còn dùng không?
8. Có điều kiện phụ nào như Worker upload, ảnh lớn, network/thermal?
9. Thay đổi sẽ ảnh hưởng **Room/Sync correctness** thế nào?
10. Cách so sánh trước–sau có làm lại được và có đủ số mẫu không?

Nếu không trả lời được câu nào, ghi nhận **chưa đủ bằng chứng** thay vì chọn một “thủ phạm” theo cảm giác.

## 15. Bài thực hành: đọc trace và tìm nguyên nhân CPU/RAM của NotePocket

**Bối cảnh:** Nhóm phát triển NotePocket phát hiện hai vấn đề: khi nhập từ khóa rồi cuộn, UI lag; khi mở ảnh liên tục, bộ nhớ có xu hướng tăng. Bạn là người phân tích profiling, **chưa được kết luận rằng Compose, Room hoặc WorkManager có lỗi** trước khi đọc số đo.

Đây là **dữ liệu tình huống do bài tự xây dựng**, không phải benchmark đã chạy trên thiết bị. Tất cả mốc thời gian tính theo **giây trong session trace**, không phải thời gian UTC. Các ca A/B/C độc lập; không cộng thời gian hoặc bộ nhớ giữa chúng. Khi tính, có thể làm tròn đến hai chữ số thập phân.

### 15.1. Điều kiện chung

| Thuộc tính | Giá trị giả định |
| --- | --- |
| App | NotePocket viết bằng Kotlin, Jetpack Compose, ViewModel, Room, WorkManager. |
| Thiết bị Q | Android API 35, RAM 6 GiB, màn hình 60 Hz. |
| Ghi chú | 2.000 ghi chú giả, 50 ảnh; không sử dụng dữ liệu người thật. |
| Kịch bản search | Gõ “Kotlin”, cuộn 100 hàng và trở lại đầu. |
| Build Case A | Release-derived **profileable**, không debugger attached. |
| Build Case B | **Debuggable/complete data** để lấy allocations và heap dump. |
| Lặp | 2 lần warmup không tính, 5 lần đo chính. |
| Mạng | Case A offline, sync worker không chạy. Case C riêng có Worker. |
| Tiêu chí | Dùng same-device, same-dataset và replay thao tác tương đương trước–sau. |

### 15.2. Case A — CPU và frame

System Trace của bản trước thay đổi:

```text
t=1.950  Người dùng focus search field.
t=2.000  Người dùng nhập "Kotlin".
t=2.001  main: begin Notes.FilterTitles.
t=2.033  main: end Notes.FilterTitles.
t=2.034  main: xử lý layout/render callbacks.
t=2.045  main: kết thúc đoạn công việc chính đang xét.
t=2.050  Frame Timeline đánh dấu một frame janky.

Room query gần nhất kết thúc từ t=1.910,
không có WorkManager worker đang chạy.
```

Sau khi thay đổi thuật toán, nhóm đo lại `Notes.FilterTitles` qua 5 lượt:

| Lượt | Baseline filter (ms) | Sau sửa (ms) |
| --- | ---: | ---: |
| 1 | 30 | 10 |
| 2 | 32 | 9 |
| 3 | 34 | 11 |
| 4 | 31 | 9 |
| 5 | 33 | 11 |

Với frame rendering sau warmup:

| Chỉ số | Baseline | Sau sửa |
| --- | ---: | ---: |
| Tổng số frame | 1.000 | 1.000 |
| Số janky frames | 120 | 40 |
| p95 frame duration | 24,0 ms | 16,5 ms |

### 15.3. Case B — allocations và Heap Dump

Kịch bản mở ảnh 2.000 × 1.500 px (giả định `ARGB_8888`, 4 bytes/pixel), sau đó đóng màn ảnh. Lặp ba lần và đo ở trạng thái đã trở về NotesList, sau thời gian ổn định/GC. Một trace không chạy cùng lúc với Case A.

| Vòng | Trước sửa: mức bộ nhớ liên quan (MiB) | Sau sửa (MiB) |
| --- | ---: | ---: |
| 0 — trước khi mở ảnh | 72 | 73 |
| 1 — sau đóng ảnh | 84 | 74 |
| 2 — sau đóng ảnh | 96 | 74 |
| 3 — sau đóng ảnh | 108 | 75 |

Heap Dump của bản trước ghi nhận các tham chiếu (mô phỏng):

```text
Application singleton PhotoPreviewRegistry
  → MainActivity instance đã bị recreate
  → PhotoPreviewState
  → Bitmap A, Bitmap B, Bitmap C
Mỗi bitmap có vùng pixel raw ~12.000.000 bytes.
```

Allocation recording ở một đoạn cuộn khác (không cộng vào số liệu Heap Dump) cho thấy:

| Class | Allocations | Deallocations | Số object còn theo phép trừ |
| --- | ---: | ---: | ---: |
| `String` | 16.000 | 15.950 | ? |
| `ArrayList` | 5.000 | 4.960 | ? |
| `Bitmap` | 120 | 50 | ? |

### 15.4. Case C — WorkManager (ca độc lập)

Một lần đo riêng cho thấy CPU process tăng khi `NotesSyncWorker` gửi outbox, nhưng System Trace cho thấy main thread không bị chặn và số janky frames không tăng. Người dùng vẫn có thể nhập ghi chú offline.

**Không có** dữ liệu thời gian mạng, pin, nhiệt hoặc số lần retry cho Worker trong đề này.

### 15.5. Câu hỏi

1. Với Case A, nên dùng **profileable/low overhead** hay **debuggable/complete data** để xem System Trace gần production? Vì sao?
2. Ở Case B, tại sao không dùng cùng chế độ Case A khi cần **Java/Kotlin Allocations** và **Heap Dump**?
3. Trong Case A, đoạn `Notes.FilterTitles` ở t=2.001→2.033 kéo dài bao nhiêu **ms**? Đây có tự động là CPU time bằng đúng chừng đó không?
4. Nhìn timeline Case A, nhóm nên kiểm tra **lọc/sort trên main** hay Room query đã kết thúc ở t=1.910 trước? Giải thích mức độ chắc chắn.
5. Có thể tuyên bố một frame janky ở t=2.050 chắc chắn do `Notes.FilterTitles` không? Cần xem thêm gì?
6. Tính **median** thời gian filter trước sửa và sau sửa của Case A.
7. Tính **phần trăm giảm median** filter. Con số đó có phải phần trăm tăng tốc toàn bộ ứng dụng không?
8. Tính **janky frame ratio** trước/sau, **chênh lệch điểm phần trăm** và **mức giảm tương đối**.
9. Tính phần trăm giảm **p95 frame duration** từ 24,0 ms xuống 16,5 ms. Vì sao kết quả vẫn chỉ đại diện kịch bản đã đo?
10. Khi Flame Chart hiển thị một thanh `filterNotes` rất rộng, có thể hiểu đó là **một lần gọi duy nhất** không? Phân biệt Flame Chart với Threads timeline.
11. Một function có **Total time 100 ms**, **Self time 2 ms** trong Top Down. Hướng điều tra tiếp theo là gì?
12. Trong Case B, tính raw pixel memory của **một ảnh** 2.000 × 1.500 `ARGB_8888` bằng bytes và MiB. Có thể suy RAM từ kích thước file JPEG trên đĩa không?
13. Tính mức tăng từ **72 lên 108 MiB** trước sửa, theo MiB và phần trăm baseline. Tính mức tăng từ **73 lên 75 MiB** sau sửa.
14. Heap Dump cho thấy ba bitmap 12.000.000 bytes mỗi cái. Tổng bytes và MiB xấp xỉ bao nhiêu? Có nên ép con số đó **bằng đúng 36 MiB** chênh lệch chart không?
15. Điểm nào trong reference path của Case B đáng nghi nhất về **memory leak**? Cần xác minh gì trước khi kết luận?
16. Một `Bitmap` có Shallow Size nhỏ nhưng Native Size lớn. Vậy nên xem cột nào khi tìm nguyên nhân RAM tăng?
17. Tính **số object còn lại** theo phép trừ Allocations − Deallocations của ba class trong Case B. Nhiều `String` allocations có tự chứng minh leak không?
18. Case C có CPU tăng nhưng jank không tăng. Có đủ bằng chứng để tắt/đổi WorkManager không? Đề xuất bước đo tiếp.
19. **Ca độc lập:** Live Telemetry cho thấy CPU usage thấp nhưng UI đứng khi bấm Lưu. Main trong System Trace đang `WAITING` trên lock. Nên tối ưu tính toán filter hay điều tra đường giữ lock/I/O?
20. **Ca độc lập:** Android Studio không cho ghi heap dump khi app đang chạy profileable. Hãy nêu lựa chọn build/mode và công cụ đúng, cùng một lưu ý về độ méo số đo.
21. **Ca độc lập:** Sau khi thêm `runtime-tracing`, nhóm bật recomposition tracing đầy đủ rồi lấy số đó làm FPS production. Có phù hợp không? Phân biệt trace để **debug lý do recomposition** với trace để **đo**.
22. Liệt kê ít nhất **tám tiêu chí** của một báo cáo đo CPU/bộ nhớ đáng tin, bao gồm thiết bị, build, dữ liệu, kịch bản, số lần lặp, overhead và kết quả kiểm chứng.

## 16. Tự đối chiếu và giải thích kết quả bài thực hành

**1.** Dùng **profileable/low overhead** cho System Trace và kịch bản jank gần production, vì debug và method instrumentation có thể làm méo timing. Cũng cần dùng release-derived variant phù hợp, giữ điều kiện build/device.

**2.** Java/Kotlin allocation recording và Heap Dump theo hướng dẫn Profiler hiện hành cần **debuggable/complete data**. Heap Dump cũng có overhead và pause, không dùng memory peak trong lúc dump để suy production.

**3.** `2.033 − 2.001 = 0,032 giây = **32 ms wall-time của marker**. Nếu thread bị scheduler preempt, chờ resource hoặc có cơ chế khác trong section, **CPU time có thể khác**. Cần xem Threads/scheduling và trace details.

**4.** `Notes.FilterTitles` chạy trên main đúng đoạn tương tác và kéo dài 32 ms, còn Room query đã kết thúc trước đó. **Filter là giả thuyết đáng ưu tiên**, nhưng chưa loại trừ RenderThread/GPU/GC/lock và cần lặp trace để xác nhận.

**5.** Không chắc chắn chỉ từ tương quan thời gian. Xem **Frame Lifecycle/Janky frames**, hoạt động main và RenderThread/GPU, GC/scheduling và thực hiện nhiều lượt. Marker 32 ms gần frame trễ khiến giả thuyết hợp lý, chưa phải bằng chứng nhân quả tuyệt đối.

**6.** Baseline sorted: 30, 31, **32**, 33, 34 → **median = 32 ms**. Sau sửa sorted: 9, 9, **10**, 11, 11 → **median = 10 ms**.

**7.** `(32−10)/32 × 100% = **68,75% giảm median filter**. Đây không có nghĩa toàn bộ app nhanh hơn 68,75% vì còn render/DB/network/GC/GPU, các trường hợp input khác và overhead trace.

**8.** Baseline `120/1000 = 12%`. Sau sửa `40/1000 = 4%`. Giảm **8 điểm phần trăm**; mức giảm tương đối `(12−4)/12 ×100% ≈ 66,67%`. Không nhầm **8 pp** với **8% tương đối**.

**9.** `(24,0−16,5)/24,0 × 100% = **31,25%**. Đây là số giả định trên máy Q, màn 60 Hz, workload offline và dữ liệu cố định; chưa khái quát cho thiết bị khác, 120 Hz hoặc sync đang chạy.

**10.** Không. **Flame Chart có thể gộp nhiều lời gọi cùng stack**, độ rộng thể hiện chi phí cộng gộp chứ không nhất thiết vị trí thời gian một lần gọi. Dùng Threads timeline/Call Chart/Trace Events để xem thời điểm cụ thể.

**11.** Self 2 ms, phần còn lại là children/callees khoảng **98 ms** trong cách tổng hợp giả định; mở **Top Down/callees** để tìm hàm tốn thời gian. Không tự tối ưu thân wrapper 2 ms.

**12.** `2000×1500×4 = **12.000.000 bytes ≈ 11,44 MiB** (chia `1.048.576`). JPEG trên đĩa là ảnh nén, không đại diện kích thước raw bitmap khi decode.

**13.** Trước: `108−72 = **+36 MiB**; `36/72=50%`. Sau: `75−73 = **+2 MiB**; `2/73×100≈2,74%`. Mức sau sửa ổn định hơn, nhưng không tự chứng minh mọi leak đã hết.

**14.** Ba bitmap giữ `3×12.000.000 = **36.000.000 bytes ≈ 34,33 MiB**. Không ép bằng đúng 36 MiB chênh lệch chart vì metadata, native allocator, object graph, caches và measurement/accounting khác nhau.

**15.** **Application singleton giữ `MainActivity` cũ** là dấu hiệu nghi nhất. Xác minh Activity đã qua đúng lifecycle và không còn cần thiết, instance vẫn reachable sau thời gian ổn định/GC, reference path thực sự dẫn từ GC root và lặp nhiều lần tạo retention. Sau sửa phải chụp lại heap.

**16.** Xem **Native Size**, **Retained Native Size** bên cạnh **Retained Size**, instance count và reference path. Bitmap pixel buffer có thể nằm native, không hiện đầy đủ trong Shallow Size Java.

**17.** `String: 16.000−15.950 = **50**`; `ArrayList: 5.000−4.960 = **40**`; `Bitmap: 120−50 = **70**`. Nhiều String allocations có thể chỉ là object ngắn hạn; cần xem bytes, retained, GC và call stack. Không gọi leak khi chưa có bằng chứng giữ object sai.

**18.** Chưa đủ để tắt Worker. CPU tăng có thể là công việc sync hợp lệ; không thấy main-block/jank trong đề. Tiếp tục xem duration, retry, constraints, nhiệt/pin, memory/network traffic và so workload có/không sync; không đánh đổi mất dữ liệu offline để giảm CPU spike.

**19.** Điều tra **lock owner, I/O/binder/database contention** và thread giữ lock; main đang chờ nên tối ưu tính CPU filter có thể không giúp. System Trace và stack của thread giữ lock mới là nguồn bằng chứng tốt.

**20.** Dùng **debuggable/complete data**, chọn **Analyze Memory Usage (Heap Dump)**; heap dump và allocation tracking có overhead, nên không lấy thời gian trong debug/full capture làm thời gian production. Muốn đo frame gần production, dùng profileable/System Trace riêng.

**21.** Không nên. **Recomposition tracing** thêm overhead để debug **state reads/writes và nguyên nhân recomposition**, không phải nguồn FPS đại diện production. **Composition/System Trace profileable** và benchmark đã chuẩn hóa phù hợp hơn để kiểm tra cải thiện tốc độ. Tương thích IDE, Compose BOM/runtime-tracing và API thiết bị cũng cần kiểm tra.

**22.** Ví dụ: build/commit/variant; mode profileable hay debuggable; model/API/RAM/refresh rate; dataset và seed; thao tác/kịch bản/điều kiện mạng; warmup; ít nhất nhiều lượt/số frame; CPU sample/trace config và overhead; metrics median/p95/jank ratio/memory sau GC/retained objects; nhiệt/Worker background; link tới trace an toàn; thay đổi code duy nhất; kết quả trước/sau; test đúng chức năng sau tối ưu và giới hạn của kết luận.

## 17. Checklist đo CPU/bộ nhớ trước khi tối ưu và phát hành

Trước khi đưa kết luận hiệu năng NotePocket vào PR, báo cáo sprint hoặc kế hoạch phát hành Google Play, dùng checklist sau:

- **Triệu chứng người dùng:** mô tả rõ tìm kiếm chậm, cuộn giật, mở ảnh OOM hay sync hao pin; tránh “app chậm” không có cách tái hiện.
- **Thiết bị thật:** ghi model, Android API, RAM, refresh rate, thermal/power state; không dùng kết quả emulator làm SLA cho mọi thiết bị.
- **Build:** dùng **profileable** cho System Trace/latency gần production; **debuggable** khi cần Java/Kotlin Allocations và Heap Dump. Không trộn số benchmark giữa hai mode.
- **Process:** chọn đúng process app; nếu có service/process khác, ghi rõ cái nào đang đo. WorkManager thường chạy trong process app nhưng có thể có cấu hình multi-process.
- **Kịch bản:** dataset giả có seed ổn định, số lượng note/ảnh, network, WorkManager constraints, thứ tự thao tác và điểm bắt đầu/kết thúc.
- **Warmup và số mẫu:** lặp nhiều lần, ghi median/p95/janky count và biến động; không kết luận từ một spike.
- **Live Telemetry:** xem tương quan CPU, thread count, memory, GC và interaction markers để chọn tác vụ cần đào sâu.
- **CPU:** dùng System Trace cho main/RenderThread/GPU/scheduling/frame; Callstack Sample cho hotspot; method trace ngắn khi thật cần từng lời gọi.
- **Frame jank:** xem deadline/frame timeline theo thiết bị; không mặc định một ngưỡng 16,67 ms cho màn 90/120 Hz hay mọi pipeline.
- **Flame Chart:** đọc là tổng hợp call stacks, không nhất thiết timeline một invocation; dùng Top Down/Bottom Up và self/children/total time đúng nghĩa.
- **Tracing Kotlin:** marker ngắn, cố định, không có note content/token/user ID; `beginSection/endSection` phải khép đúng với `try/finally` và cùng thread.
- **Compose:** dùng Composition Tracing khi cần tìm công việc composable; **Recomposition Tracing** có overhead hơn chỉ phục vụ debug nguyên nhân, không dùng để báo cáo FPS production.
- **Memory:** đọc Java, Native, Graphics, Stack, RSS và các GC events; không coi một peak là leak.
- **Allocations:** dùng Full/Sampled theo câu hỏi; truy allocation call stacks, counts/bytes và thread, không chỉ xem tên class.
- **Heap Dump:** kiểm tra shallow/retained/native size, duplicate bitmaps, Activity/Fragment leaks và đường references từ GC roots; phân biệt cache chủ ý với leak.
- **Ảnh:** tính raw pixel buffer, image loader/downsample, cache budget/eviction; file JPEG nhỏ không bảo đảm bitmap nhẹ.
- **Lifecycle:** observer, coroutine, callback và context/Activity không bị giữ bởi singleton sau màn; test xoay màn, mở/đóng nhiều lần.
- **Room:** không block main; query/index/FTS có bằng chứng; giữ `ownerAccountId` đúng khi tối ưu search, không làm sai bảo mật.
- **WorkManager:** tách workload sync khỏi bài cuộn; khi bật sync, đo retry/concurrency/CPU/memory mà **không phá offline reliability**.
- **Sửa có kiểm soát:** thay một nguyên nhân chính; đo trước–sau trên cùng biến, kiểm tra regression trên thiết bị RAM thấp.
- **Tính đúng đắn:** tối ưu CPU không làm search thiếu dữ liệu, mất ghi chú, sai account, hỏng ACK/outbox hay khóa UI khi offline.
- **Bằng chứng lưu trữ:** export trace/heap dump nếu cần; recording trong Past Recordings không nhất thiết tồn tại sau khi đóng Android Studio.
- **Quyền riêng tư:** heap dump/traces có thể chứa chuỗi nội dung note, bitmap, URL hoặc thông tin người dùng. Dùng test data và access control, không upload vào issue public.
- **Đích chất lượng:** sau khi chẩn đoán, dùng benchmark/test tự động cùng điều kiện để bắt hồi quy; profiler chủ yếu giúp hiểu **tại sao**.

### Ghi nhớ

**Android Studio Profiler là kính hiển vi, không phải một điểm số duy nhất.** Hãy bắt đầu từ triệu chứng có thể tái hiện, chọn đúng build, nhìn live CPU/memory, rồi ghi System Trace/Callstack để hiểu **thread và frame**, hoặc Java/Kotlin Allocations/Heap Dump để hiểu **object được tạo và giữ**.

Một đợt CPU cao chưa chứng minh jank, một heap tăng chưa chứng minh leak và việc chạy GC chưa chứng minh bộ nhớ “đã tối ưu”. **Điều thuyết phục là chuỗi bằng chứng:** trace đúng thời điểm → stack/reference path → thay đổi code có nguyên nhân → số liệu trước/sau có lặp lại → chức năng offline-first vẫn đúng.

Với NotePocket, luồng Compose–ViewModel–Room–WorkManager phải được xem như **một hệ thống**: xử lý đúng thread, đúng vòng đời, đúng tài khoản và đúng semantics đồng bộ. Một tối ưu làm giảm CPU nhưng khiến ghi chú mất dữ liệu, quyền sở hữu sai hoặc ảnh không thể phục hồi **không phải tối ưu thành công**.

### Tài liệu tham khảo chính thức

- [Android Developers — Profile your app performance](https://developer.android.com/studio/profile): yêu cầu, profileable vs debuggable, chọn process, task-based Profiler, recordings/export.
- [Android Developers — Inspect your app live](https://developer.android.com/studio/profile/inspect-app-live): live CPU usage, thread activity, memory và Interaction timeline.
- [Android Developers — Record a system trace](https://developer.android.com/studio/profile/cpu-profiler): CPU/threads/cores, Frame Lifecycle, RSS và power tracks.
- [Android Developers — Inspect traces](https://developer.android.com/studio/profile/inspect-traces): Flame Chart, Call Chart, Top Down/Bottom Up, self/children/total và thread events.
- [Android Developers — Sample the callstack](https://developer.android.com/studio/profile/sample-callstack): Find CPU Hotspots, callstack sampling và điều tra function.
- [Android Developers — Record Java/Kotlin methods](https://developer.android.com/studio/profile/record-java-kotlin-methods): method instrumentation, overhead và record ngắn.
- [Android Developers — Record Java/Kotlin allocations](https://developer.android.com/studio/profile/record-java-kotlin-allocations): debug build, Full/Sampled, object counts, allocation stack, memory categories.
- [Android Developers — Capture a heap dump](https://developer.android.com/studio/profile/capture-heap-dump): instance references, retained/native size, memory leaks và duplicate bitmaps.
- [Android Developers — UI jank detection](https://developer.android.com/studio/profile/jank-detection): System Trace, janky frames, main/RenderThread/GPU.
- [Android Developers — System tracing overview](https://developer.android.com/topic/performance/tracing): system tracing tools/Perfetto và phạm vi CPU, graphics, scheduling.
- [Android Developers — Composition and recomposition tracing](https://developer.android.com/develop/ui/compose/tooling/tracing): Compose runtime tracing, overhead và phân biệt mục đích đo/debug.
- [Android Developers — Jetpack Compose performance codelab](https://developer.android.com/codelabs/jetpack-compose-performance): tìm bottleneck bằng trace, Compose và Macrobenchmark.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo performance lặp lại ở mức trải nghiệm app.
- [Android Developers — Manage your app's memory](https://developer.android.com/topic/performance/memory): vòng đời bộ nhớ, GC, áp lực RAM và memory management.
- [Android Developers — Memory usage](https://developer.android.com/topic/performance/issues/memory-usage): RSS, anonymous memory và cách đọc mức sử dụng.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): database/DAO/Flow để tối ưu truy vấn trên dữ liệu thật.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room local-first và đồng bộ không phá dữ liệu.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): scheduling, constraints và tác vụ nền bền vững.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): theo dõi crash/ANR và chất lượng thực tế sau phát hành.
