# Sử dụng Android Profiler, tracing và Instruments theo nền tảng

## Bối cảnh và mục tiêu học tập

Ứng dụng **Kho Di Động** được phát triển bằng SDK gốc trên Android và iOS. Nhân viên kho phải mở ứng dụng nhanh, cuộn danh sách hàng nghìn sản phẩm, quét mã vạch, chụp ảnh phiếu và lưu thao tác ngoại tuyến. Sau một bản phát hành, nhóm nhận thấy ba phản ánh:

- Màn danh sách giật khi cuộn ở điện thoại có màn hình 120 Hz, nhưng ổn trên máy phát triển 60 Hz.
- Sau khi mở/đóng camera nhiều lần, dung lượng bộ nhớ của ứng dụng tiếp tục tăng; đôi khi ứng dụng bị hệ điều hành kết thúc.
- Nút **Lưu phiếu** phản hồi muộn khi đồng bộ mạng dù màn vẫn có thể cuộn và bấm các điều khiển khác.

Một lời khuyên chung “tối ưu code” không đủ. Nhóm cần trả lời **đang tốn thời gian hay tài nguyên ở đâu, đo bằng công cụ nào, phép đo có so sánh được không, và sửa xong đã cải thiện thật chưa**. Bài này đặt trọng tâm vào **Android Studio Profiler, Android tracing/Perfetto và Apple Instruments**, kết nối số đo với vòng đời ứng dụng, nền tảng render, lưu trữ offline, camera, tác vụ nền và trải nghiệm thực tế.

Đây là bài của chương **Hiệu năng và tài nguyên** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, lifecycle, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá thời điểm nên dùng giải pháp đa nền tảng. `SPECIAL_NOTE` được giao là rỗng; không có ràng buộc bổ sung hay dữ liệu case study từ prime. Mọi thiết bị giả định, chỉ số và ngưỡng trong bài là **ví dụ học tập**, không phải cam kết hiệu năng của hệ điều hành.

Sau bài, bạn có thể:

1. Chọn đúng công cụ để tìm **CPU hotspot, blocking main thread, frame jank, startup chậm, allocation/memory leak, network latency, I/O và energy cost**.
2. Phân biệt **sampling profiler**, **method/instrumentation tracing**, **system tracing**, **OS signposts** và **heap/allocation tools**; hiểu overhead của mỗi phương pháp.
3. Sử dụng **Android Studio CPU/Memory Profiler**, **System Trace/Perfetto** và **AndroidX/Android platform tracing** theo kịch bản.
4. Dùng **Xcode Instruments Time Profiler, Hangs, Allocations, Leaks, VM Tracker, Animation Hitches, Points of Interest và Energy tools** phù hợp với phiên bản Xcode.
5. Gắn một luồng nghiệp vụ với **trace sections, timestamps, threads, coroutine/Task ownership, DB spans và HTTP spans** mà không ghi PII.
6. Thiết kế phép đo **lặp lại, có warm-up, phân biệt release/debug, ghi device/OS/thermal state, p50/p95/p99 và phân phối mẫu**.
7. Đọc dấu vết đúng: CPU không đồng nghĩa latency, RSS/PSS không đồng nghĩa Java heap, fps trung bình không chứng minh mượt, network time không tự là Android ANR.
8. Tạo regression guard bằng **Android Macrobenchmark**, performance/unit/integration/device tests iOS và CI release gates theo rủi ro.

**Thông điệp xuyên suốt:** profiling là **quá trình kiểm chứng giả thuyết bằng dữ liệu có ngữ cảnh**. “Lần chạy mới nhanh hơn” chưa đủ nếu thiết bị nóng hơn, build khác compiler, dataset khác hoặc trace đang đo sai giai đoạn.

## 1. Bản đồ công cụ: hỏi đúng câu hỏi trước khi bấm Record

### 1.1. Mỗi công cụ quan sát một phần hệ thống

| Câu hỏi | Android thường dùng | iOS thường dùng | Điều cần xác nhận |
|---|---|---|---|
| Hàm nào tốn CPU? | Android Studio CPU Profiler, sampled Java/Kotlin/native call stacks | Instruments **Time Profiler** | Call tree/hotspot trên thread nào, sample count |
| Main/UI thread bị chặn ở đâu? | **System Trace/Perfetto**, Android vitals/ANR trace | **Hangs** + Time Profiler/Main Thread evidence | Running CPU hay blocked/waiting, owner/dependency |
| Khung hình nào vượt deadline? | **Frame Timeline**, Android Studio jank tooling, Perfetto | **Animation Hitches**, Core Animation, signposts | Refresh rate/viewport và nguyên nhân CPU/GPU/scheduling |
| Startup chậm? | **Macrobenchmark StartupTimingMetric**, System Trace | Instruments launch/Time Profiler, signposted startup phases | Cold/warm/hot context, first UI/fully ready |
| Allocations tăng? | **Memory Profiler**, heap dump, allocation tracker, native memory | **Allocations**, **Leaks**, **VM Tracker**, Memory Graph | Retained objects, cache/lifetime, allocation spike |
| Camera làm memory surge? | Memory/native heap + Perfetto/GPU where supported | Allocations/VM Tracker/Metal/Memory Graph | Pixel buffers, GPU copies, release on close |
| DB/network chậm? | Trace sections + platform/network/database instrumentation | OS signposts + Time Profiler/Network/OS tools | Client wait, server latency, disk commit |
| Tác vụ nền tốn pin? | Battery/energy traces, Perfetto, device power tools | Instruments Energy tools, OS diagnostics/MetricKit | Wakelocks, location, retries, CPU/radio usage |
| Crash/ANR/hang đã xảy ra? | Android vitals, logcat, ANR traces, tombstones | Crash reports, Xcode Organizer, Hangs/MetricKit | Loại sự cố và exact build |

**Tên template và menu có thể thay đổi theo Android Studio/Xcode/OS phiên bản.** Không sao chép nguyên một đường dẫn menu của bản IDE cũ vào runbook mà không kiểm tra giao diện của toolchain đang dùng.

### 1.2. Sampling, tracing và instrumentation khác nhau thế nào?

| Phương pháp | Quan sát | Điểm mạnh | Cạm bẫy |
|---|---|---|---|
| **Sampling CPU** | Lấy các mẫu call stack theo chu kỳ | Overhead tương đối thấp, phát hiện CPU hotspots | Hàm ngắn ít được lấy mẫu; không trực tiếp chứng minh wall-clock |
| **Method tracing** | Ghi sự kiện vào/ra của nhiều methods | Xem call sequence và durations | Overhead có thể lớn, làm thay đổi scheduling |
| **System tracing** | Scheduling, CPU states, frame timeline, binder/IPC, kernel/system slices | Tìm blocked thread, tranh chấp và tương quan hệ thống | Cần chọn trace categories/buffer; không nhất thiết có tên mọi hàm |
| **Custom trace sections/signposts** | Đánh dấu đoạn nghiệp vụ có ý nghĩa | Thấy Save → DB → Network → UI theo timeline | Sai span boundaries có thể tạo kết luận sai |
| **Heap snapshot** | Đồ thị đối tượng còn sống một thời điểm | Retained references/leak suspects | Không phản ánh mọi native/GPU allocations |
| **Allocation recording** | Các lần cấp phát theo thời gian | Tìm churn và peak | Recording overhead, dữ liệu lớn |
| **OS metrics/production telemetry** | Tổng hợp trên thiết bị thật | Ưu tiên đúng cụm device/build | Sampling, privacy, attribution giới hạn |

**Sampling CPU 40%** không có nghĩa người dùng “chờ 40% thời gian”; trong một lệnh chờ network, thread có thể dùng **rất ít CPU** nhưng wall-clock latency rất dài. **Method trace 200 ms** cũng không tự chứng minh production mất 200 ms nếu công cụ ghi từng method tạo overhead đáng kể.

### 1.3. Sơ đồ từ triệu chứng đến profiler

```mermaid
flowchart TD
    S["Triệu chứng thực tế"] --> Q{"Đang ảnh hưởng điều gì?"}
    Q -->|"Cuộn/animation giật"| F["Frame Timeline / Animation Hitches"]
    Q -->|"Mở màn/khởi động chậm"| L["Startup benchmark + Time Profiler"]
    Q -->|"Đơ không nhận input"| T["Thread scheduling / Hangs / ANR trace"]
    Q -->|"Bộ nhớ tăng/OS kill"| M["Heap, Allocations, Leaks, VM/native memory"]
    Q -->|"Lưu/offline sync chậm"| D["App trace sections / signposts + DB/network"]
    Q -->|"Hao pin/nền"| E["Energy and background scheduling traces"]
    F --> H["Giả thuyết gắn thread / frame / resource"]
    L --> H
    T --> H
    M --> H
    D --> H
    E --> H
    H --> X["Reproduce trên profile cố định"]
    X --> FIX["Sửa một nguyên nhân có bằng chứng"]
    FIX --> VERIFY["Đo lại phân phối + regression test"]
```

### 1.4. Phân biệt responsiveness, throughput, latency và năng lượng

- **Latency**: khoảng thời gian từ thao tác đến phản hồi, ví dụ bấm Lưu đến banner “Đã lưu cục bộ”.
- **Throughput**: số phiếu hoặc ảnh xử lý/giây, ví dụ worker gửi 60 phiếu trong 1 phút.
- **Responsiveness**: UI vẫn tiếp nhận input/vẽ frames đúng hạn; request có thể chậm mà UI vẫn responsive.
- **Resource footprint**: Java/Swift heap, native/GPU memory, CPU time, I/O, file descriptors, wakelocks, network bytes.
- **Energy**: năng lượng tiêu thụ theo thời gian và hệ quả lên pin/nhiệt; không suy trực tiếp từ CPU% đơn lẻ.
- **Reliability**: ANR, hang, crash/OOM, mất draft và tác vụ nền không hoàn tất; thường liên quan hiệu năng nhưng cần evidence riêng.

Một cải tiến throughput có thể làm latency của tác vụ ưu tiên thấp tốt hơn nhưng **đồng thời gây jank** nếu dùng CPU/network quá nhiều. Vì thế cần nhiều chỉ số và tiêu chí giữ nguyên bất biến nghiệp vụ.

### 1.5. Cấu trúc của một phiên đo có thể tái lập

```text
Scenario: Open receipt list, scroll through 500 synthetic items
Platform: android / ios
Device: model, chipset, RAM, refresh rate
OS: exact version/build
App: version/build/commit, release/benchmark variant
Data fixture: 500 items, fixed images, same account state
Network: offline or controlled test server with stated latency
Thermal/battery: record initial status, power-saving mode
Startup mode: cold/warm/hot as defined by test harness
Trace: sample/record config, duration, marker names
Repetitions: 20 measured runs after 5 warm-up runs (example)
Metrics: frame p50/p95/p99, missed deadlines, CPU time, peak memory
Decision: threshold/baseline and owner
```

Con số 20 lần đo và 5 lần warm-up chỉ là **ví dụ cách tổ chức thực nghiệm**. Workload phải đủ đại diện và không làm môi trường thay đổi dần vì tích lũy cache, tăng nhiệt hoặc đầy storage; nếu các lần chạy có drift, cần kiểm tra trước khi kết luận.

## 2. Thiết lập thí nghiệm trước khi xem biểu đồ

### 2.1. Debug build không phải release build

Ứng dụng debug có thể chứa debugger hooks, logging nhiều, kiểm tra runtime và chưa tối ưu như bản phát hành. Trên Android, R8/ART compilation, Baseline Profiles và startup behavior có thể thay đổi giữa variants; trên iOS, Swift compiler optimization và debug symbols khác cấu hình release. Vì vậy:

1. **Debug/profiler-friendly build:** điều tra nguyên nhân và tương tác với debugger.
2. **Profileable/benchmark/release-like build:** xác minh hiệu năng gần điều kiện người dùng.
3. **Production release:** theo dõi Android vitals/MetricKit/production telemetry để xác nhận ảnh hưởng ngoài lab.

Không so **debug trước sửa** với **release sau sửa** rồi báo tốc độ cải thiện 40%. Tạo hai bản đo đồng nhất compiler flags, minification, symbols và runtime profiles khi có thể.

### 2.2. Device matrix nhỏ nhưng có chủ đích

| Nhóm thiết bị | Vì sao cần | Ví dụ kiểm |
|---|---|---|
| Android phổ thông/thấp tài nguyên | Memory pressure, CPU, I/O chậm | 500 items, cold launch, camera preview |
| Android màn 120 Hz | Deadline frame ngắn hơn | Cuộn nhanh/animation |
| Android OEM có background limits | Worker scheduling, pin | Outbox sync sau foreground/background |
| iPhone thuộc minimum supported OS | Runtime compatibility, memory/CPU | Launch & navigation |
| iPhone đời mới tần số cao khi hỗ trợ | Frame pacing, animations | List scroll/hitches |
| iPad/split view | Large viewport, multiwindow | Adaptive layout, image memory |

**Không coi simulator/emulator là thước đo duy nhất:** CPU, GPU, nhiệt, file system và performance counters có thể khác thiết bị thật. Simulators hữu ích để tái hiện logic và một số traces, nhưng **quyết định phát hành hiệu năng** nên có representative real-device evidence.

### 2.3. Giữ môi trường ổn định

Trước khi đo:

- Giữ **cùng device, OS, app build mode, dataset, permissions, accounts và state cache** theo kịch bản.
- Ghi **pin/charging, thermal throttling, low-power mode, background apps, brightness/network** nếu ảnh hưởng.
- Không để quá trình tải OTA/update, backup, indexing hoặc debugger pause làm nhiễu.
- Khởi tạo lại app/cache khi mục tiêu là cold path; giữ cache cố định khi đo warm path.
- Cùng orientation, refresh settings và font scale, vì layout/render work thay đổi.
- Dùng synthetic offline/server fixtures; không phát sinh giao dịch thật.
- Tách **tool overhead** khỏi số liệu baseline: method tracing và allocation recording có thể làm app chậm hơn.

Với các phép đo máy thật, có thể dùng **paired experiment** (A và B trên cùng thiết bị, xen kẽ hoặc random order, điều kiện tương đương) để giảm tác động của thay đổi môi trường. Đừng luôn chạy baseline trước khi máy mát, candidate sau khi máy đã nóng.

### 2.4. So sánh phân phối thay vì chọn một lần đẹp nhất

| Chỉ số | Cách hiểu | Hạn chế |
|---|---|---|
| p50 | Trung vị, hành vi điển hình | Có thể che long tail |
| p95 | 95% quan sát không vượt ngưỡng thống kê theo quy tắc percentile đã chọn | Nhạy với size mẫu/definition |
| p99 | Tail hiếm, hữu ích cho stutter/long waits | Cần đủ mẫu để ổn định |
| Max | Quan sát xấu nhất trong sample | Rất nhạy outlier |
| Mean | Tổng / số mẫu | Dễ bị kéo bởi outlier |
| Frame miss rate | Tỷ lệ frames vượt deadline hoặc được OS coi janky theo definition | Không tự là “FPS trung bình” |
| Peak memory | Đỉnh footprint trong khoảng đo | Không chứng minh leak nếu cache tăng rồi ổn định |

Nêu rõ thuật toán percentile (nearest-rank, interpolation hoặc metric provider). Ví dụ trên một sample có **20 giá trị đã sắp xếp**, nearest-rank p95 dùng quan sát thứ `ceil(0,95×20)=19`; nhưng Android/iOS tools có thể dùng cách tính khác.

### 2.5. Ngân sách UI theo refresh rate

```text
60 Hz:  1,000 ms / 60  ≈ 16.67 ms per refresh interval
90 Hz:  1,000 ms / 90  ≈ 11.11 ms
120 Hz: 1,000 ms / 120 ≈  8.33 ms
```

Đây là **refresh interval toán học**, không có nghĩa mọi frame chỉ cần một hàm trên UI thread hoàn tất trong đúng 8,33 ms hoặc một frame chậm 8,34 ms luôn bị OS đánh dấu janky. Rendering có pipeline nhiều giai đoạn, vsync scheduling, buffering, GPU và **OS frame deadlines**; công cụ Frame Timeline/Animation Hitches giúp biết frames nào thật sự missed deadline. Dùng các con số làm **định hướng capacity**, kiểm trên profile tần số cụ thể.

## 3. Android Studio Profiler: CPU, threads và call tree

### 3.1. Một phiên CPU profiling cho danh sách phiếu

Kịch bản điều tra:

1. Cài phiên bản có thể profiling của **Kho Di Động** trên Android device đã chọn; ghi exact build/OS.
2. Tạo **500 phiếu mẫu**, trong đó 50 phiếu có tên dài, ảnh test đã cache.
3. Mở công cụ profiling trong Android Studio cho đúng process/package (một ứng dụng có thể có nhiều process).
4. Chọn **CPU profiling / sampled stacks** phù hợp; ghi mốc bắt đầu.
5. Thực hiện cùng thao tác **mở danh sách → cuộn 3 lần → lọc sản phẩm → dừng**.
6. Dừng capture, khoanh vùng tương tác theo **timeline** thay vì tính toàn bộ thời gian app idle.
7. Xem **hot methods, call tree, flame chart, thread states** nếu công cụ/version hỗ trợ.
8. So với baseline build được đo cùng thiết bị, dataset và phương pháp.

Nếu màn chậm khi cuộn, CPU profiler có thể chỉ ra hàm format tiền/JSON parsing chạy lặp trong bind/recomposition. Nhưng để kết luận **frame nào bỏ deadline**, phải phối hợp **System Trace/Frame Timeline**, không chỉ xếp hạng các hàm sử dụng CPU.

### 3.2. Chọn sampled hay traced methods

| Câu hỏi | Sampling CPU | Instrumented method tracing |
|---|---|---|
| Hàm nào chiếm phần lớn CPU time? | Rất phù hợp | Có thể nhưng overhead đáng kể |
| Thứ tự chính xác của các methods ngắn? | Có thể bỏ sót | Có thể phù hợp nếu instrumentation đủ |
| Lý do main chờ I/O 800 ms? | Samples có thể hiếm vì không chạy CPU | Cần system thread/scheduling trace |
| Số lần một getter bị gọi nhiều bất thường? | Ước lượng, phụ thuộc sampling | Call count theo recording phù hợp |
| So hiệu năng tuyệt đối giữa builds? | Đo trend cẩn trọng | Tracing overhead thường không đại diện absolute latency |

Một CPU sample có thể rơi vào method A 60 lần và method B 10 lần, gợi ý A là hotspot trong **thời gian CPU đang hoạt động**. Nó không chứng minh A có wall time đúng gấp sáu lần B; sampling cadence, inline, stack attribution và blocked time ảnh hưởng kết quả.

### 3.3. Đọc CPU call tree

```text
UI thread (~during scroll):
  ProductList.bindRow
    PriceFormatter.format          [many sampled stacks]
      NumberFormat.getCurrencyInstance
      NumberFormat.format
    ThumbnailPainter.draw
  Recycler/Compose layout work

Worker thread:
  ReceiptRepository.query...
  SQLite cursor mapping
```

Giả thuyết: formatter được tạo lại cho **mỗi row mỗi frame** thay vì cache formatter phù hợp và chuyển đổi giá trị có kiểm soát. Kiểm chứng bằng:

- Record sample trước/sau cùng dataset.
- Đo frame timing trước/sau để biết người dùng có thấy mượt hơn.
- Đảm bảo **locale, currency và formatting chính xác**; tối ưu không được làm sai giá.
- Không tạo shared mutable formatter không thread-safe nếu app truy cập từ nhiều luồng; xem API và isolation.

**Sửa chỗ có sample nhiều** không luôn làm UX tốt hơn: nếu hot method nằm ở worker không tranh CPU đáng kể, còn main block chờ DB lock, tối ưu worker có thể không giảm jank.

### 3.4. Running, runnable, sleeping, blocked là các trạng thái khác nhau

System trace/OS scheduler có thể giúp phân biệt:

- **Running:** thread thực sự đang sử dụng CPU.
- **Runnable:** thread muốn chạy nhưng đang đợi CPU time.
- **Sleeping/waiting:** thread đang chờ event, timer, I/O hoặc đồng bộ.
- **Blocked:** thread chờ lock/IPC/điều kiện theo ngữ cảnh công cụ.

Một method chiếm 900 ms **wall-clock** nhưng chỉ 5 ms CPU có thể là network/lock wait. Một main thread ở trạng thái **Waiting** cũng có thể hoàn toàn bình thường nếu message loop đang idle; cần xem **input/frame pending và OS ANR evidence**.

### 3.5. Thread-count và pool starvation

Một app tạo hàng trăm threads vì mỗi yêu cầu ảnh lập một thread riêng có thể tăng memory, context switches và contention. Nhưng số thread cao không tự chứng minh bottleneck. Kiểm:

1. Thread count theo thời gian và loại tác vụ.
2. Runnable queue, blocked time, pool size và waiting dependencies.
3. Có task nào chờ công việc được xếp **vào chính pool đang bị chặn**?
4. Coroutine dispatchers và blocking adapters có giới hạn concurrency không?
5. Mỗi test run có thread/resource leak từ màn trước không?

Hướng sửa thường là **bounded concurrency, structured cancellation, nonblocking I/O và tách critical path**, không đơn thuần tăng pool size vô hạn.

## 4. Android System Trace, Perfetto và dấu vết nghiệp vụ

### 4.1. Perfetto nhìn thấy gì mà CPU sampling có thể không?

**Perfetto** là nền tảng tracing có thể quan sát **scheduler states, CPU frequency, frames, binder/IPC, app trace events, selected kernel/system sources** tùy Android version và cấu hình. Android Studio **System Trace** có thể hỗ trợ capture/phân tích các dữ liệu loại này. Nó giúp trả lời:

- Main thread bị **descheduled** hay đang chạy CPU?
- Khoảng chậm là **DB I/O, binder call, lock wait hay GPU pipeline**?
- Khung hình nào bỏ deadline khi RecyclerView/Compose render?
- Background sync worker có tranh CPU/IO với UI không?
- Có một burst CPU trước/sau camera preview, GC hay allocation spikes?

Đừng giả mọi trace đều chứa tất cả tracks; **data sources/categories phải được bật và runtime phải hỗ trợ**. Một phần Perfetto có thể được ghi bằng Android Studio, command-line Perfetto, system trace tooling hoặc nguồn dashboard khác.

### 4.2. Trình tự thu System Trace an toàn

1. Chọn **thiết bị có khả năng tái hiện**, app build, workload và khoảng ghi ngắn có nghĩa.
2. Cấu hình trace sources: scheduler/frequency, app trace, frames/rendering, binder/I/O nếu cần.
3. Warm-up/test fixture, rồi bắt đầu capture **trước thao tác mục tiêu**.
4. Thực hiện một lần luồng có điểm bắt đầu/kết thúc rõ; dừng capture sau khi ứng dụng ổn định.
5. Mở timeline, đặt mốc Save/Scroll/Camera và xem **tracks theo thread/process**.
6. Xác định **critical path** và owner chờ (nếu blocked).
7. Xuất artifact được phép (không chứa PII) với metadata và giữ bản baseline cho so sánh.

Một trace ghi quá dài/đủ mọi category có thể gây overhead lớn, làm đầy buffer hoặc giảm độ chính xác. Chọn ít data sources phù hợp giả thuyết trước; nếu cần thêm thông tin mới mở rộng.

### 4.3. Android platform `Trace.beginSection` / `endSection`

Tạo điểm đánh dấu nghiệp vụ **không chứa dữ liệu định danh** trong code Android:

```kotlin
import android.os.Trace

fun loadReceiptListWithTrace(
    repository: ReceiptRepository,
    accountScope: String
): List<Receipt> {
    Trace.beginSection("ReceiptList.load")
    return try {
        repository.queryReceipts(accountScope)
    } finally {
        Trace.endSection()
    }
}
```

Trong mẫu này:

- `ReceiptRepository`/`Receipt` là các kiểu miền giả định của ứng dụng; tên method chỉ minh họa.
- Trace section **bắt đầu/kết thúc trên cùng luồng thực thi**; dùng `try/finally` để luôn đóng.
- Không thêm email, receipt ID, access token hoặc SQL raw statement vào tên section.
- **Không giữ synchronous section xuyên điểm `suspend`** khi coroutine có thể resume ở thread khác: `beginSection/endSection` thuộc mô hình sync/thread trace; cần chia spans theo đoạn sync hoặc dùng API **async tracing/flow/correlation** phù hợp phiên bản.

Một mistake phổ biến là đặt `Trace.beginSection("syncReceipt")` trước network `await` rồi gọi `endSection()` sau resume trên dispatcher khác; timeline sẽ khó diễn giải hoặc sai thread. Theo thiết kế, span async phải được liên kết bằng **ID hoặc asynchronous tracing API** tương ứng.

### 4.4. Đánh dấu đoạn ngắn và đoạn async riêng

```mermaid
sequenceDiagram
    actor User
    participant Main as Android Main/UI
    participant DB as IO / Room
    participant API as HTTP client
    participant Trace as Perfetto
    User->>Main: Tap Save
    Main->>Trace: Instant event Save.tap
    Main->>DB: Suspend for local transaction
    DB->>Trace: Begin/End DB.commit section on IO
    DB-->>Main: Local form + outbox persisted
    Main->>Trace: Mark UI PENDING
    Main->>API: Trigger background sync
    API->>Trace: Mark request start/finish via correlation
    API-->>Main: ACK or pending retry
    Main->>Trace: State update
```

Trên timeline, người dùng có thể nhận **“Đã lưu cục bộ”** ngay sau DB commit, trong khi server đồng bộ tiếp ở background. Không buộc UI đợi toàn bộ network chỉ để báo nút Lưu hoạt động, nếu contract offline-first cho phép. Nhưng vẫn cần test outbox **atomic**, đúng account và idempotency; thay đổi UX không được biến “đang chờ” thành “đã đồng bộ”.

### 4.5. Trace coroutine qua dispatchers

Một coroutine có thể:

1. Bắt đầu trên main dispatcher.
2. Suspend để chờ Room/HTTP.
3. Tiếp tục ở thread worker hoặc main theo context.
4. Bị hủy khi màn đóng, hoặc sống tiếp nếu là app-level sync.

Do đó **thread ID không phải coroutine ID**. Nếu cần follow logical operation xuyên nhiều threads, phải có **các spans/flow/correlation ID**. Không giả “chỉ cần mở main thread track thì thấy toàn bộ `suspend fun`”.

### 4.6. Native/GPU và camera surfaces

Khi camera preview hoặc bản đồ/GL/Metal-like rendering tham gia, app có thể có **GPU/compositor/native work** mà Java/Kotlin CPU profiler không cho biết đầy đủ. Trên Android, xem Frame Timeline, graphics/system traces và native allocation/driver tracks khi thiết bị hỗ trợ; với `SurfaceView` hoặc CameraX/Camera2 hãy phân biệt:

- **App UI overlay**: Compose/View layout và gestures.
- **Camera pipeline**: capture/session, image reader buffers và native processing.
- **Compositor/GPU**: render/present frame và memory.

Một UI overlay vẽ nhanh không chứng minh camera frames không bị drop; ngược lại không nên kết luận UI chính gây lag khi camera provider đang chờ hardware pipeline.

### 4.7. Perfetto trace giúp giải thích lock contention

```text
12:00:00.000 Main: UI.clickSave begins
12:00:00.004 Main: waits for DB_MUTEX
12:00:00.005 Worker: owns DB_MUTEX; doing a long disk transaction
12:00:00.240 Worker: releases DB_MUTEX
12:00:00.241 Main: resumes
12:00:00.260 UI finally updates

Observed wall-clock save feedback ≈ 260 ms
Main directly executed CPU work only ~6 ms in this example.
```

Nếu chỉ xem CPU samples trên main, có thể thấy **rất ít CPU** và kết luận UI không có vấn đề. Nhưng thread scheduling/wait graph cho thấy **main bị blocked 237 ms**, đủ làm người dùng cảm thấy bấm không phản hồi, có thể bỏ nhiều frame deadlines. Sửa bằng transaction/lock ownership đúng và không blocking main; không tăng CPU priority để “chữa” một lock được giữ lâu.

### 4.8. Perfetto trace và bản thân trace có overhead

Trace instrumentation có chi phí: bộ đệm, ghi events, đồng bộ, I/O, parsing. Cần:

- Giữ danh sách marker có giá trị, hạn chế marker trong vòng lặp mỗi pixel/row.
- Tránh tạo tên marker động với PII hoặc hàng nghìn cardinalities.
- Đo lại trên build **release-like** không capture khi kiểm absolute latency.
- Xác nhận cải thiện vẫn tồn tại khi tắt heavy tracing.
- Không upload trace từ production vào public issue vì trace có thể chứa process names, URLs hoặc metadata nhạy cảm.

## 5. Android Memory Profiler: Java heap, native memory và GPU

### 5.1. Heap “lên” chưa chắc là memory leak

Ví dụ app tải danh sách có image thumbnails:

```text
T0: baseline Java heap 60 MiB
T1: open screen: 100 MiB
T2: load 50 image thumbnails: 140 MiB
T3: navigate back: 125 MiB
T4: GC/cache eviction: 90 MiB
T5: repeat 5 times: baseline stabilizes near 90 MiB
```

Heap increase rồi giữ một mức cache ổn định **có thể là hành vi bình thường**, không tự chứng minh leak. Tuy nhiên cache 90 MiB có thể vẫn quá cao trên thiết bị thấp RAM; phải kiểm **memory budget và OS pressure**. Ngược lại, nếu mỗi lần mở/đóng tăng thêm 20 MiB retained và **không plateau** sau GC/cleanup, đó là leak suspect cần tìm retention chain.

### 5.2. Android memory categories không cộng bừa

| Thuật ngữ | Ý nghĩa cơ bản | Lưu ý |
|---|---|---|
| **Java/Kotlin heap** | Managed objects theo ART | Không chứa toàn bộ GPU/native bytes |
| **Native heap** | C/C++/runtime allocations | Có thể gồm buffers/camera libraries |
| **Graphics/GPU memory** | Textures, framebuffers, image buffers theo renderer | Khả năng quan sát khác OS/driver |
| **RSS** | Resident physical pages được map vào process | Chứa shared pages; không là “memory thuộc riêng app” |
| **PSS** | Resident shared pages được phân bổ tỷ lệ | Hữu ích cho footprint trên Android, tùy công cụ |
| **Allocation rate** | Lượng cấp phát theo thời gian | Cao có thể làm GC pressure dù retained heap thấp |
| **Peak memory** | Đỉnh footprint trong workload | Đỉnh ngắn vẫn có thể kích hoạt process kill |

Không cộng `RSS + PSS + Java heap` để ra “tổng RAM”: đây là **các góc nhìn chồng lấn**. Một biểu đồ heap có thể không hiển thị texture GPU; một process bị low-memory kill không nhất thiết từng throw Java `OutOfMemoryError`.

### 5.3. Quy trình tìm leak sau camera

1. **Ghi memory baseline** sau cold start/warm-up.
2. Mở camera synthetic fixture, chụp thử, quay về danh sách; lặp cùng chu kỳ.
3. Dùng **allocation recording** tìm burst lớn; dùng **heap dump** tìm `Activity`/bitmap/callback còn bị giữ sau close.
4. Kiểm **retained references**: static singleton, listener, coroutine scope, global cache, image loader, JNI/global references.
5. Xem native/GPU allocations khi nghi camera/video pipeline.
6. Đóng camera/screen, đợi cleanup theo contract, đo lại có kiểm soát.
7. Xác minh không mất pending outbox hoặc làm crash vì release camera quá sớm.

Heap dump/forced GC là thao tác can thiệp có overhead; không xem “GC vừa chạy làm heap giảm” như chứng cứ fix memory leak.

### 5.4. Bitmap decoded bytes và memory amplification

Với giả định một bitmap lưu **4 bytes/pixel**:

```text
Full image: 6000 × 4000 × 4 = 96,000,000 bytes
                                  ≈ 91.55 MiB

Three full-size images:
    3 × 96,000,000 = 288,000,000 bytes
                   ≈ 274.66 MiB

Thumbnail: 1080 × 720 × 4 = 3,110,400 bytes
                              ≈ 2.97 MiB

Three thumbnails:
    3 × 3,110,400 = 9,331,200 bytes
                   ≈ 8.90 MiB
```

Như vậy riêng ba decoded pixel buffers có thể giảm **278.668.800 bytes ≈ 265,76 MiB** khi dùng ba thumbnails thay ba full-res, theo giả định nêu. Đây **không phải tổng bộ nhớ app**: ảnh nén, temporary copies, mipmaps, native/GPU surfaces và memory budget tùy thiết bị còn phải đo. Với quét mã vạch, ưu tiên crop/downsample và release buffers sau xử lý; **không giữ camera full-resolution frame** cho list thumbnail.

### 5.5. Allocation churn, GC pauses và frame jank

Một màn có nhiều objects ngắn hạn có thể chạy GC thường xuyên. Nhưng **GC event cùng lúc jank** chỉ là tương quan; cần xem thread timeline, allocation spikes và frame deadlines:

- Có allocations lớn trên main trong bind/recomposition không?
- GC pause ảnh hưởng đúng khung hình janky nào?
- Nhiều JSON/bitmap copies có tạo áp lực native heap không?
- Có đơn giản hóa dữ liệu/streaming thay vì cache toàn bộ không?

Đừng giải quyết bằng cách “tắt GC” (không phải chính sách app tùy chọn hợp lệ) hoặc giữ mọi object mãi để tránh allocation; điều đó có thể gây OOM.

### 5.6. Android Studio toolchain và giới hạn

Android Studio thường cung cấp các lựa chọn **CPU/memory profiling, heap dumps, allocation recording và system tracing**, nhưng khả năng profiling chi tiết phụ thuộc Android version, app debuggability/profileability, IDE version và thiết bị. Nếu một button/menu đã đổi tên trong phiên bản mới, tìm **API/tool tương đương trong docs của phiên bản đang dùng**.

**Không nhầm:** Android Studio Layout Inspector/Compose recomposition counts hỗ trợ tìm thành phần recompose, nhưng **số lần recomposition cao không tự là nguyên nhân jank** nếu rendering vẫn đúng deadline. Dùng Perfetto/Frame Timeline để liên kết với vấn đề người dùng.

## 6. Android Frame Timeline, rendering và jank

### 6.1. “FPS 60” không chứng minh cuộn mượt

Ví dụ một animation trên màn 60 Hz có thể vẽ nhiều frames bình thường, xen vài frames dài 60–100 ms. Báo cáo **average FPS** gần 60 vẫn có thể che các stutters mà người dùng nhìn thấy. Vì vậy cần:

- **Frame duration distribution** (p50/p95/p99).
- **Janky/missed-deadline frames** theo đánh giá OS/tool.
- **Longest consecutive hitch / burst** trong tương tác.
- Thread/gpu critical path ở frames tệ nhất.
- Test trên refresh-rate thực và UI state đúng.

Trong Android hiện đại, **Frame Timeline** của Perfetto và metrics từ công cụ hiệu năng có thể giúp phân biệt **actual vs expected present**, pipeline UI/RenderThread/compositor và jank classification. Không thay giá trị OS classification bằng phép so đơn giản `frameTime > 16.67ms` ở mọi thiết bị.

### 6.2. Phân tích một frame bị chậm

```text
Frame #482: expected present at Vsync N

Main/UI:
    Compose state invalidation
    Layout + text measure
RenderThread:
    draw command preparation
GPU:
    raster/submit/present
Scheduler:
    competing background CPU tasks

Actual present misses target by multiple refresh intervals.
```

Đọc timeline để tìm **phần tử quyết định critical path**. Nếu main layout 4 ms nhưng GPU phải chờ 18 ms do blur/shader, tối ưu Kotlin list sorting có thể không giúp. Nếu main đã blocked trên DB mutex 80 ms, GPU có thể rảnh mà vẫn có jank.

### 6.3. Compose: những vị trí nên đo

Khi danh sách giật:

1. **Unstable UI state / recomposition**: component recompose nhiều hơn cần thiết?
2. **Expensive layout**: tính kích thước text, intrinsic measurement nhiều lần?
3. **Image decode**: decode bitmap hoặc transform trên UI path?
4. **Large lists**: dùng `LazyColumn` đúng, key ổn định khi reorder?
5. **Derived data**: mỗi frame lại sort/filter hàng nghìn items?
6. **Main-thread block**: synchronous DB/file/network/lock?
7. **GPU overdraw/shadows**: visuals phức tạp tạo rendering cost?

Không tối ưu bằng cách biến mọi state thành global mutable cache. Hãy giữ **single source of truth và state invalidation đúng**; đo lại cả tính đúng và frame metrics sau mỗi thay đổi.

### 6.4. Kotlin Compose minh họa: tách xử lý dữ liệu

Ví dụ cách tổ chức danh sách đầu vào trước khi render:

```kotlin
data class ProductRow(
    val id: String,
    val title: String,
    val quantity: Int
)

fun prepareVisibleRows(
    rows: List<ProductRow>,
    query: String
): List<ProductRow> {
    val normalized = query.trim().lowercase()
    return rows.asSequence()
        .filter {
            normalized.isEmpty() ||
            it.title.lowercase().contains(normalized)
        }
        .sortedBy(ProductRow::title)
        .toList()
}
```

Đây là **logic thuần** có thể unit test. Nếu dataset lớn và hàm đắt, ViewModel/repository có thể tính qua dispatcher thích hợp hoặc query DB có index, cache theo input version, đưa `List<ProductRow>` immutable đến Compose. **Không** gọi việc sort toàn bộ danh sách trong mỗi `@Composable` như một cách tối ưu chỉ vì hàm ngắn.

### 6.5. Android Macrobenchmark: đo startup trong điều kiện gần người dùng

Jetpack **Macrobenchmark** giúp đo startup, frame timing và một số loại performance measurement thông qua test chạy ứng dụng đích theo cấu hình phù hợp. Một ví dụ **đo cold startup**, đặt trong **benchmark test module riêng** với dependencies và manifest đúng hướng dẫn AndroidX:

```kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
@LargeTest
class WarehouseColdStartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldLaunch() = benchmarkRule.measureRepeated(
        packageName = "com.example.warehouse",
        metrics = listOf(StartupTimingMetric()),
        compilationMode = CompilationMode.DEFAULT,
        startupMode = StartupMode.COLD,
        iterations = 10,
        setupBlock = {
            pressHome()
        }
    ) {
        startActivityAndWait()
    }
}
```

**Ví dụ cần cấu hình đầy đủ benchmark test target:** package app đích, test runner, dependencies phiên bản phù hợp, profiling/compilation restrictions, device state, feature fixture và benchmark variant. `measureRepeated` trả số đo do framework tính; đây **không phải phép đo đã được chạy** trong bài học. Macrobenchmark APIs có thể đổi theo phiên bản AndroidX.

### 6.6. Cold, warm và hot startup

| Tình huống | Khái niệm | Điều cần cố định |
|---|---|---|
| **Cold** | Process không đang chạy và app khởi động lại từ đầu theo test harness | Process state, app storage/cache fixture |
| **Warm** | Một số trạng thái hệ thống có thể còn, activity/process state tùy mô hình | Startup mode của framework |
| **Hot** | App đã có process/state gần đây | Activity lifecycle, task/back stack |

Đừng tự định nghĩa “cold” bằng việc bấm Home rồi mở lại, bởi app process có thể vẫn sống. Dùng startup mode do **benchmark framework** hỗ trợ và ghi rõ method/protocol; Apple instruments cũng cần định nghĩa first launch/relaunch tương ứng thay vì gọi tên giống nhau nhưng đo khác phạm vi.

### 6.7. Startup TTID và TTFD cần phân biệt

Trên Android, **Time to Initial Display (TTID)** và **Time to Full Display (TTFD)** là hai khái niệm khác nhau: UI đầu tiên xuất hiện khác với màn đã đạt trạng thái **đủ dữ liệu để người dùng thao tác theo tiêu chí sản phẩm**. Nếu app vẽ splash/loading nhanh rồi chờ DB 4 giây mới hiển thị phiếu, TTID tốt không đồng nghĩa ready-to-use tốt.

Đo riêng:

```text
T0: process startup
T1: first visual frame visible
T2: offline data restored
T3: home screen ready for input
T4: background sync begins

Initial display ~ T1 - T0
Useful readiness ~ T3 - T0
Background sync has its own completion policy.
```

Nếu dùng API “fully drawn”/`reportFullyDrawn`, đặt marker **đúng thời điểm sản phẩm thật sự ready**, không gọi ngay khi chỉ hiện skeleton. Tên metric và cách Android/benchmark cung cấp dữ liệu có thể thay đổi theo version, cần kiểm source chính thức.

### 6.8. Frame timing benchmark và giới hạn

AndroidX Macrobenchmark có các **frame timing metrics** phù hợp cho measured interaction, nhưng test phải:

- Chạy **đúng thao tác scroll** với dữ liệu/giao diện ổn định.
- Không tính thời gian setup/dump logs vào interaction.
- Không dùng emulator làm release gate duy nhất.
- Kiểm compilation mode/Baseline Profile impact.
- Thu **traces** khi test fail để giải thích, không chỉ report “p95 tăng”.

Một regression guard có thể cho phép **tolerance** đối với biến động đo được; nhưng nếu đã có mốc UX quan trọng (CTA bị đơ hoặc màn delay quá lâu), cần **hard functional/accessibility gate** độc lập.

### 6.9. Baseline Profiles không phải “hồ sơ CPU”

Android **Baseline Profiles** liên quan **tối ưu hóa ART compilation cho critical code paths** và có thể cải thiện startup/runtime trên các bản Android/tooling hỗ trợ. Nó **không giống** file baseline của performance benchmark và không tự biến mọi app thành nhanh hơn:

- Ghi/profile đúng những flows thực quan trọng.
- Kiểm profile packaged/installed và compilation mode hợp lệ.
- Đo **trước/sau trên cùng device/OS** trong kịch bản phù hợp.
- Không chọn compilation mode khác giữa hai bản mà không nêu ảnh hưởng.

### 6.10. Android JankStats và production frames

Jetpack **JankStats** và các công cụ frame metrics có thể cung cấp signal janky frames trong ứng dụng, tùy phiên bản/runtime. Đây là nguồn telemetry bên cạnh benchmark lab; cần lưu ý overhead, session/device mix, privacy, sampling và không log mọi frame vào backend. Không so “5% jank ở 60 Hz” với “5% jank ở 120 Hz” như cùng trải nghiệm mà không xem profile và định nghĩa jank.

## 7. Android energy/network/background resource profiling

### 7.1. CPU thấp không tự nghĩa pin tốt

Ứng dụng có thể chỉ dùng CPU 2–3% trung bình nhưng **đánh thức radio liên tục**, giữ location updates tần suất cao hoặc schedule một worker mỗi phút gây wakeups và năng lượng đáng kể. Công cụ energy/battery/performance traces có thể cho:

- CPU active time và frequency.
- Network transfers, bytes, radio activity theo công cụ.
- Wake locks và background execution nếu OS hỗ trợ.
- GPS/location/sensors/camera use.
- Alarm/jobs/WorkManager scheduling và retry loops.

Đừng suy “battery usage = CPU% × thời gian” vì radio/GPU/display/location và trạng thái năng lượng phần cứng có vai trò khác.

### 7.2. Ví dụ năng lượng của sync outbox

Một worker gửi 20 phiếu theo hai cách:

```text
Approach A: wake once per receipt
    20 network sessions / 20 reconnects (illustrative)

Approach B: batch 20 receipts when constraints allow
    1 bounded session / 1 retry group (illustrative)
```

Batching có thể giảm wakeups/radio setup overhead, nhưng cần giữ **idempotency, account scoping, payload limits, network constraints và cancellation**. Không trì hoãn giao dịch nghiệp vụ critical chỉ để tối ưu pin nếu người dùng cần kết quả tức thì; phân biệt foreground user action và background eventual sync.

### 7.3. WorkManager không được test bằng giờ chạy tuyệt đối

Android có thể trì hoãn công việc nền theo Doze, battery optimization, network, quota và policy OS. Tracing giúp phân biệt:

1. Công việc **chưa được OS schedule**.
2. Công việc **được chạy nhưng bị block**.
3. Worker **thực thi chậm** do DB/network.
4. Worker đã hoàn tất nhưng **UI chưa nhận cập nhật**.

Test đúng cần kiểm **durable pending state, retry/idempotency và eventual completion** theo điều kiện hỗ trợ; không dùng “worker phải chạy sau đúng 30 giây” làm bất biến cho mọi thiết bị.

### 7.4. Network profiler và privacy

Trong Android Studio hoặc qua network instrumentation thích hợp, có thể quan sát **request count, payload size, duration và failure classes**. Song **phần lớn thời gian HTTP không nhất thiết là thời gian CPU**, và công cụ có thể không bắt mọi traffic native/WebView/SDK tùy configuration.

Trong telemetry, chỉ log **method, endpoint category, safe trace ID, status class, timings** theo privacy policy; không lưu Authorization headers, query có PII, body phiếu/ảnh khách hàng hay purchase tokens.

## 8. Xcode Instruments: chọn template theo vấn đề iOS

### 8.1. Instruments khác debugger từng dòng

**Instruments** giúp quan sát **thời gian chạy, call stacks, allocations, object lifetime, memory footprint, rendering hitches, network/energy** và những dữ liệu OS/Swift/Objective-C/native khác tùy toolchain. Trong Xcode, một ứng dụng được profile với cấu hình build/scheme thích hợp; nên chọn thiết bị mục tiêu và record một scenario đã xác định.

| Vấn đề iOS | Instruments/template thường có ích | Cần đọc gì |
|---|---|---|
| CPU hotspot khi lọc danh sách | **Time Profiler** | Sampled call tree, heaviest stacks, MainActor vs worker |
| UI không phản hồi khi tap | **Hangs** và Time Profiler | Hang intervals, main thread state, dependency |
| Scroll/animation giật | **Animation Hitches**, Core Animation/graphics tools khi có | Hitches, frame phases, GPU/UI work |
| Đối tượng tăng liên tục | **Allocations** + **Leaks** | Allocated vs persistent bytes, retain chains |
| Memory image/native/VM tăng | **VM Tracker**, Allocations, Memory Graph | Dirty/resident memory, memory regions, peak |
| Save offline chậm | **Points of Interest / OS Signposts**, Time Profiler | DB transaction/network/UI ready spans |
| Pin tụt khi app nền | **Energy tools/Log** theo Xcode/OS | CPU/radio/location/background wakeups |
| Camera/Metal rendering chậm | **Metal/System Trace** hoặc graphics instruments phù hợp | CPU/GPU pipeline, pixel buffer lifetime |
| Launch lâu | Time Profiler, Hangs/launch instruments theo version | Startup work/first usable frame |

Các công cụ Apple đổi tên/độ khả dụng theo phiên bản Xcode và loại thiết bị. **Không khẳng định mọi template luôn có cùng nhãn hoặc cùng trace data trên mọi iOS**. Tham khảo công cụ và documentation đúng toolchain hiện có.

### 8.2. Time Profiler: CPU sampling và gọi hàm

Một workflow:

1. Chọn **iPhone representative** và scheme Release/profile phù hợp, xác nhận symbols.
2. Chọn **Time Profiler** trong Instruments.
3. Bắt đầu record, thực hiện cùng thao tác **cuộn danh sách 500 sản phẩm và tính tổng số lượng**.
4. Khoanh khoảng scroll/tap trên timeline và kiểm **Call Tree**.
5. Xem **Self Weight / Total Weight**, stack grouping, inverted call tree, hệ thống vs app frames theo khả năng tool.
6. Đặt trọng tâm vào **main thread/MainActor** nếu triệu chứng là UI; worker CPU nếu triệu chứng throughput.
7. Reproduce và so với baseline trong cùng môi trường.

Một method `ReceiptTotals.calculate` chiếm nhiều sampled CPU có thể cần tối ưu, nhưng nếu MainActor chỉ chờ actor khác trả về trong 400 ms, Time Profiler có thể **ít samples trên MainActor**. Bổ sung Hangs/signposts/thread states để biết phần chờ.

### 8.3. iOS Hangs: phân biệt blocked UI và request chậm

Một màn iOS hiển thị spinner 8 giây **chưa tự là hang**: nếu user vẫn cuộn/tap, main run loop đang responsive, vấn đề có thể là HTTP timeout hoặc spinner không có error policy. Ngược lại, nếu app gọi semaphore/wait trên main khiến input không xử lý, Instruments Hangs có thể bắt interval không phản hồi tùy cấu hình.

Phân tích:

- **Main thread đang chạy CPU liên tục?** Tìm hot function/loops.
- **Main thread chờ lock/semaphore/IPC?** Tìm thread/actor sở hữu dependency.
- **UI vẫn responsive nhưng state LOADING vô hạn?** Kiểm async/task/network timeline.
- **App bị OS kết thúc?** Kiểm crash/watchdog/jetsam report riêng; không gọi mọi hang là watchdog.

Không dùng ngưỡng hang của template Xcode làm ngưỡng UX pháp lý/chuẩn chung cho mọi OS; cần chính sách sản phẩm và dữ liệu thực tế.

### 8.4. MainActor không tự tạo background execution

Ví dụ cố ý thiếu tối ưu:

```swift
import Foundation

@MainActor
final class StockScreenModel {
    private(set) var visibleTotal = 0

    func refreshBad(quantities: [Int]) async {
        // Đây là synchronous CPU work trên MainActor.
        // Từ khóa async không tự đẩy nó sang background.
        visibleTotal = quantities.reduce(0, +)
    }
}
```

Với vài chục số, reduce rất nhanh; với tác vụ phân tích dữ liệu lớn, decode/resize nhiều ảnh, có thể tạo hang. Một thiết kế tách pure computation khỏi UI actor:

```swift
import Foundation

struct StockCalculator: Sendable {
    static func sum(_ values: [Int]) -> Int {
        values.reduce(0, +)
    }
}

@MainActor
final class StockScreenModel2 {
    private(set) var visibleTotal = 0
    private var generation = 0

    func refresh(quantities: [Int]) async {
        generation += 1
        let requestedGeneration = generation
        let immutableInput = quantities

        let newTotal = await Task.detached(priority: .userInitiated) {
            StockCalculator.sum(immutableInput)
        }.value

        guard !Task.isCancelled,
              generation == requestedGeneration else {
            return
        }
        visibleTotal = newTotal
    }
}
```

Ở đây `Task.detached` chỉ để **minh họa CPU thuần trên immutable Sendable data**, không phải prescription cho mọi tác vụ. Unstructured/detached tasks có đặc tính ownership và cancellation khác structured tasks; code production cần **bounded scheduling, task handle và session/account fencing**. Khi chi phí tạo task lớn hơn phép tính, tách không có lợi; **profile trước/sau** và dùng concurrency design phù hợp.

### 8.5. SwiftUI: body evaluation, state invalidation và layout

Khi SwiftUI list giật:

1. View state thay đổi quá rộng làm nhiều view cập nhật?
2. Có **format/sort/filter** trên đường render không?
3. Images được decode/resize trên main hay GPU path?
4. Có view identity không ổn định khiến list rows bị dựng lại?
5. Có animation implicit mỗi lần sync state tick?
6. Dữ liệu actor trả về muộn có làm UI render thêm không?
7. Có layout đo text/geometry liên tục ở kích thước lớn?

Instruments/SwiftUI-related tooling theo phiên bản giúp tìm frequent updates và CPU time. Nhưng **số lần `body` được tính không mặc định tỷ lệ thuận frame jank**; cần correlate với Time Profiler/Animation Hitches và critical path để xác định nguyên nhân.

### 8.6. UIKit: layout, Auto Layout và việc chặn main

Một UITableView/UICollectionView có thể chậm vì:

- Cell layout constraints quá phức tạp; layout thrashing.
- Không tái sử dụng cell hoặc đăng ký observers lặp sau mỗi bind.
- Chuyển ảnh full-res vào thumbnail không downsample.
- Thực hiện blocking DB/network trong `cellForItemAt`.
- Recompute attributed text/height cho mọi frame.

Đo bằng **Time Profiler, Core Animation/Animation Hitches** và app-level signposts. Kiểm thời gian scroll và memory allocation sau fix; không tự chọn “tắt Auto Layout” như giải pháp chung nếu vấn đề thật ở image decoding.

## 9. Instruments Allocations, Leaks, VM Tracker và memory pressure

### 9.1. Allocations không đồng nghĩa retained memory

Trong Instruments **Allocations**, tổng bytes đã allocated có thể được deallocate bình thường sau vòng đời thao tác. Một graph tổng allocated bytes tăng không tự chứng minh leak; cần phân biệt:

```text
Allocated over whole scenario (cumulative)
Live/persistent bytes at time T
Peak process footprint
Virtual-memory regions / resident/dirty memory
```

Chúng có ý nghĩa và mẫu số khác nhau; **không cộng bừa** các chỉ số. Một ảnh decode có thể tạo 100 MiB tạm thời rồi giải phóng; vẫn có thể gây memory spike/jetsam trên thiết bị hạn chế mà **không có leak retained lâu dài**.

### 9.2. Leaks tool và Memory Graph

Hai nguồn chứng cứ bổ sung:

- **Leaks**: phát hiện một số allocations không còn reference hợp lệ theo cơ chế công cụ; không bao phủ mọi loại retention bất hợp lý.
- **Memory Graph Debugger**: xem **object references/retain cycles**, tìm ViewModel/UIViewController/UIImage còn sống sau navigation.

Một retain cycle giữ ViewModel sống mãi có thể là lỗi dù Leaks không báo trực tiếp vì object vẫn **reachable** từ singleton. Dùng workflow mở/đóng màn nhiều lần, so retained object count/ownership và đối chiếu system footprint.

### 9.3. Swift closures và Task ownership

Khi app dùng camera callbacks/AsyncSequence, một unstructured task hoặc closure **capture `self` mạnh** có thể kéo dài vòng đời màn và giữ camera resources. Khi rời màn, test cần kiểm **cancel task, stop session, unregister delegate và giảm retained references**; không chỉ test “đã gọi `onDisappear`”.

Ví dụ một model chỉ phụ trách **task render/preview**:

```swift
import Foundation

@MainActor
final class ImageScreenModel {
    private var pending: Task<Void, Never>?
    private(set) var isLoading = false

    func start(fetch: @escaping @Sendable () async -> Void) {
        pending?.cancel()
        isLoading = true
        pending = Task { [weak self] in
            await fetch()
            guard !Task.isCancelled else { return }
            self?.isLoading = false
        }
    }

    func stop() {
        pending?.cancel()
        pending = nil
        isLoading = false
    }
}
```

Đây chỉ là **pattern quản lý task rendering**, không làm `fetch` dừng nếu implementation không cooperative cancellation; task còn có thể chạy nhưng không cập nhật UI. Nếu task là **durable outbox sync**, nó phải có owner ở tầng application/repository, không được mất chỉ vì view biến mất. Đối với camera hardware, vẫn cần **explicit session cleanup**.

### 9.4. VM Tracker và native/GPU footprint

**VM Tracker** giúp xem các vùng virtual memory theo OS/độ khả dụng, trong đó có thể liên quan đến image buffers, mappings, resident/dirty pages và các memory regions khác. **Không dùng số virtual size lớn** làm bằng chứng app dùng tương đương số bytes RAM vật lý. Một image buffer/texture có thể được giữ ở native/graphics memory và không xuất hiện như Swift object trong Memory Graph.

Với iOS camera:

- Đo **process memory footprint** và peak khi capture.
- Kiểm `CVPixelBuffer`/`CMSampleBuffer`/image contexts được release đúng.
- Không giữ `UIImage` full-res khi chỉ cần list thumbnail.
- Kiểm `autoreleasepool` ở batch ObjC/bridged operations khi thực sự phù hợp; không coi nó là thuốc sửa mọi leak.
- Phân biệt **jetsam/low-memory termination** với Swift `EXC_BAD_ACCESS` do invalid pointer.

### 9.5. Downsample ảnh bằng ImageIO

Một cách lấy thumbnail trên iOS là decode đúng kích thước đích thay vì decode ảnh full-res rồi scale:

```swift
import Foundation
import ImageIO
import UIKit

func makeThumbnail(
    data: Data,
    maxPixelSize: Int
) -> UIImage? {
    guard maxPixelSize > 0 else { return nil }

    let sourceOptions: [CFString: Any] = [
        kCGImageSourceShouldCache: false
    ]
    guard let source = CGImageSourceCreateWithData(
        data as CFData,
        sourceOptions as CFDictionary
    ) else { return nil }

    let thumbnailOptions: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixelSize,
        kCGImageSourceShouldCacheImmediately: true
    ]

    guard let cgImage = CGImageSourceCreateThumbnailAtIndex(
        source,
        0,
        thumbnailOptions as CFDictionary
    ) else { return nil }

    return UIImage(cgImage: cgImage)
}
```

Lợi ích: hạn chế **decoded pixel dimensions** theo mục đích hiển thị; vẫn phải kiểm **file format, orientation, color profile, malformed image, input data size và resource limits**. Việc truyền `Data` toàn bộ trong RAM có thể vẫn tăng memory, nên app sản phẩm có thể dùng file URL/streaming source, đồng thời quản lý cache và background decode theo thiết kế. Đừng thực hiện decode ảnh lớn đồng bộ trên MainActor.

### 9.6. Tìm plateau, leak và churn qua nhiều chu kỳ

Một test camera:

```text
Initial footprint: 140 MiB
Open/close #1: 190 -> 155 MiB
Open/close #2: 200 -> 156 MiB
Open/close #3: 199 -> 156 MiB
Open/close #4: 202 -> 157 MiB

Possible interpretation: cache/warm-up plateau around 156 MiB.
```

Đối chiếu:

```text
Initial footprint: 140 MiB
After #1: 165 MiB
After #2: 190 MiB
After #3: 215 MiB
After #4: 240 MiB

Possible interpretation: monotonic retained growth / leak suspect.
```

Hai ví dụ không đủ để khẳng định leak; OS memory accounting/caches khác nhau. Cần **object retain-chain evidence, native/GPU resource lifecycle và thử thêm chu kỳ**. Một ứng dụng có thể dùng memory nhiều nhưng vẫn an toàn trên thiết bị hiện tại, song cần đo trên **minimum-supported hardware** và khi app ở background.

### 9.7. MetricKit và production signals

MetricKit có thể cung cấp **performance/diagnostic aggregates**, ví dụ hang, crash hoặc các metrics OS hỗ trợ, tùy phiên bản iOS và điều kiện thu thập. Nó giúp ưu tiên cụm **app build / device / OS** ngoài phòng lab. Nhưng MetricKit **không phải realtime profiler** cho mọi thao tác; payloads và sampling/cadence phụ thuộc platform. Luôn kết hợp với Instruments cho reproduction cụ thể.

## 10. OS Signposts, Points of Interest và theo dõi async work trên iOS

### 10.1. Vì sao cần app-level spans?

Time Profiler cho biết code **đang dùng CPU ở đâu**; điểm mù xuất hiện khi một operation:

```text
User tapped Save
    25 ms presentation/model validation
    180 ms local database transaction
    900 ms HTTP wait
    15 ms final UI update
Total perceived result ≈ 1,120 ms
```

Nếu chỉ nhìn sampled CPU, 900 ms network wait có thể hầu như không xuất hiện. **Signpost intervals** đánh dấu **wall-clock boundaries của operation**, giúp đặt CPU samples, Hangs, Allocations/Network events và app lifecycle lên cùng timeline.

### 10.2. Swift `OSSignposter`: đánh dấu một interval

Trong toolchain/iOS hỗ trợ `OSSignposter`, có thể dùng:

```swift
import Foundation
import os

struct ReceiptDatabase {
    let saveLocal: @Sendable () async throws -> Void
}

struct ReceiptTrace {
    private let signposter = OSSignposter(
        subsystem: "com.example.warehouse",
        category: "ReceiptPersistence"
    )

    func save(_ database: ReceiptDatabase) async throws {
        let id = signposter.makeSignpostID()
        let state = signposter.beginInterval(
            "SaveLocalReceipt",
            id: id
        )
        defer {
            signposter.endInterval("SaveLocalReceipt", state)
        }
        try await database.saveLocal()
    }
}
```

**Ý nghĩa:** interval mang tên ổn định xuất hiện ở công cụ Instruments/Points of Interest hoặc signpost recording phù hợp. `defer` bảo đảm đóng khoảng đo khi thoát do lỗi. Span đo **wall-clock elapsed time** bao gồm thời gian suspended/đợi, không tự là CPU time.

**Không** đưa account email, mã phiếu, token hoặc HTTP body vào tên signpost. Nếu cần phân biệt phiên, dùng trace/correlation IDs an toàn với cardinality và redaction policy; không tạo vô hạn tên interval động.

### 10.3. Span xuyên điểm `await` cần hiểu thế nào?

Ví dụ trên tạo một **logical operation interval** từ trước khi await đến khi await kết thúc, không phụ thuộc yêu cầu “cùng thread” như synchronous platform trace section của Android. Dù vậy, khi muốn xác định **CPU part vs DB/network wait**, cần:

- Tách intervals con: `InputValidation`, `LocalTransaction`, `NetworkUpload`, `UIApplyResult`.
- Liên kết cùng operation bằng trace identity nếu có, không dựa vào thread ID.
- Ghi failed/canceled outcome qua telemetry an toàn.
- Không bọc mọi request trong một span duy nhất rồi đổ lỗi toàn bộ cho API.

Swift Task có thể suspend và resume trên executor khác; actor isolation giúp xác định quyền truy cập state, còn **thread affinity** không phải một ID logic ổn định cho toàn operation.

### 10.4. Một timeline phân đoạn save

```mermaid
sequenceDiagram
    actor User
    participant Main as MainActor/UI
    participant DB as Persistence Executor
    participant Net as URLSession
    participant Trace as Instruments Signposts
    User->>Main: Tap Save
    Main->>Trace: begin ReceiptSave
    Main->>DB: await transaction
    DB->>Trace: begin/end LocalDB
    DB-->>Main: commit outbox
    Main->>Trace: UI feedback PENDING
    Main->>Net: background upload
    Net->>Trace: begin/end Upload
    Net-->>Main: ack or retry
    Main->>Trace: UI SYNCED if session valid
    Main->>Trace: end ReceiptSave
```

Trong offline-first, có thể **kết thúc user-perceived local-save interval** sau transaction và banner “Chờ đồng bộ”, còn upload được đo bằng span **khác owner/lifetime**. Nếu tiếp tục `ReceiptSave` cho tới HTTP ACK, sẽ đo **sync-to-server latency**, không còn đúng chỉ số “thời gian tới phản hồi Lưu cục bộ”. Việc đặt boundaries phải khớp **contract sản phẩm**.

### 10.5. Signpost `begin/end` và lỗi bất thường

Nếu code có early return/throw mà quên đóng, Instruments có thể hiển thị interval kéo dài sai. Mẫu dùng `defer` giúp xử lý control flow đồng bộ hoặc async sau khi method thực sự resume. Nhưng **process bị OS kill** có thể không kịp gửi end event, nên open interval trong trace không tự chứng minh “deadlock”: cần OS exit/hang evidence.

Với nhiều tasks song song, dùng **signpost identifiers khác nhau** để không lẫn timelines. Nếu mỗi task ghi tên “Upload” giống nhau mà không có correlation/ID, timeline có thể vẫn hiển thị nhiều slices nhưng khó gắn với UI operation cụ thể.

### 10.6. Lỗi do logging làm thay đổi hiệu năng

Log mỗi pixel/frame/row có thể làm chậm app và tạo I/O/battery usage đáng kể, khiến “giữ log để debug jank” **làm jank nặng hơn**. Nên:

1. Chỉ đặt markers ở **ranh giới nghiệp vụ có ý nghĩa**.
2. Bật detailed diagnostics trong build/test hoặc sampling có kiểm soát.
3. Cấu hình privacy/retention và truy cập artifacts.
4. Đo lại khi tracing **không hoạt động** để xác nhận hiệu quả.

### 10.7. Instruments Network/OS activity và request latencies

Tùy bản Xcode/iOS, có công cụ mạng/năng lượng để quan sát request timeline hoặc phải kết hợp `URLSessionTaskMetrics`, app signposts và backend tracing. Không giả Instruments luôn nắm mọi traffic WebView/native SDK. HTTP request duration còn gồm **DNS, connect, TLS, redirects, server time, transfer** tùy trạng thái connection reuse và metrics; cần tách theo API contract trước khi kết luận “code Swift chậm”.

Mọi traces liên quan networking phải **redact auth/purchase tokens, PII query/body, GPS và image metadata** theo chính sách, đặc biệt khi xuất Instruments document sang issue tracker.

## 11. iOS Animation Hitches, launch và năng lượng

### 11.1. Animation Hitches khác Time Profiler

Time Profiler trả lời **phần nào đang dùng CPU**, trong khi Animation Hitches/frame tools giúp tìm **khung hình bị gián đoạn nhịp hiển thị**. Một frame có thể jank vì:

- Main thread không kịp layout/commit.
- CPU worker tranh tài nguyên khiến main bị descheduled.
- GPU/render pipeline quá tải bởi blur, shadows, overdraw, image composition.
- Transition đang chờ decode/sync operation.
- OS refresh behavior hoặc thermal throttling.

Trong Instruments, chọn interval có hitch, **correlate với Time Profiler, signposts và graphics tracks**. Không suy “GPU 80%” trực tiếp bằng “80% frames janky”; cần actual presentation/frame data.

### 11.2. 60 Hz, 120 Hz và hỗ trợ ProMotion

Với iPhone/iPad hỗ trợ variable high refresh, tần số hiển thị có thể thay đổi theo thiết bị, chế độ tiết kiệm pin, animation/UI policies và OS scheduling. Không mặc định mọi iPhone là 60 Hz hoặc mọi thiết bị ProMotion đang chạy 120 Hz liên tục.

```text
Illustrative budget per refresh:
    60 Hz:  ~16.67 ms
    120 Hz: ~ 8.33 ms

Actual hitch classification:
    use OS/tool's timing and presentation data.
```

Một UI animation frame mất 12 ms CPU+GPU pipeline có thể có ý nghĩa khác giữa hai profiles; **so đúng OS/device/refresh state** và ghi các điều kiện để tránh false regression.

### 11.3. Launch instrumentation trên iOS

Một flow cần phân đoạn:

```text
T0 = process launch initiated
T1 = basic UI first visible
T2 = cached database ready
T3 = interactive home screen ready
T4 = optional remote sync completed
```

Apple có các công cụ đo **launch/performance** thông qua Xcode/Instruments/XCTest APIs tùy version; app có thể đánh dấu phase bằng signposts. “Cold launch” phải được mô tả **đúng process/cache/device state**; không đo app warm từ multitasker rồi so với Android cold startup.

Nếu backend chậm nhưng app được thiết kế offline-first, không nên đợi remote config/network trước khi hiển thị một màn an toàn. Hãy đo **time-to-interactive** riêng với **time-to-full-remote-sync**. Tối ưu chỉ số launch bằng cách hiển thị placeholder rỗng mà người dùng không thể làm gì có thể là **metric gaming**.

### 11.4. Test hiệu năng với XCTest: phạm vi thực tế

XCTest có API đo hiệu năng như `measure(metrics:block:)` với các metrics hỗ trợ theo toolchain. Mẫu **synchronous pure CPU workload**:

```swift
import XCTest

final class StockCalculationPerformanceTests: XCTestCase {
    func testSummingManyQuantities() {
        let input = Array(repeating: 2, count: 100_000)

        measure(metrics: [XCTClockMetric(), XCTCPUMetric()]) {
            let result = StockCalculator.sum(input)
            XCTAssertEqual(result, 200_000)
        }
    }
}
```

Đây là **micro/performance test cho một phép tính**, không là bằng chứng app không jank, không đo GPU, không tự chặn launch regression. Cần warm-up, môi trường nhất quán, baseline/tolerance theo XCTest project và compiler optimization phù hợp. Benchmark quá nhỏ cũng có thể bị optimizer/noise chi phối; ghi rõ test target và code paths trong bản phát hành.

### 11.5. Instruments Energy: quan sát tác vụ nền

Nhóm **Kho Di Động** muốn gửi outbox trên iOS khi có điều kiện hợp lệ. Chẩn đoán:

- Task còn thực thi khi app foreground/background?
- CPU bursts có liên quan decode/compaction không?
- Network sessions lặp quá nhiều?
- Location/camera/sensors còn hoạt động sau khi view đóng?
- Background URLSession/BGTaskScheduler có policy và quyền phù hợp?

**Không dùng exact schedule time** cho BGTaskScheduler làm test pass/fail phổ quát: iOS quyết định thời điểm phù hợp dựa trên điều kiện hệ thống. Với tài nguyên và UX, kiểm **durable pending work, idempotent retry, cleanup khi timeout/cancel**, đo energy trên thiết bị thật và giám sát background outcomes thay vì “ép OS chạy đúng 1 phút”.

### 11.6. So sánh Instruments với Android Perfetto

| Tác vụ | Android | iOS | Lưu ý liên nền tảng |
|---|---|---|---|
| CPU hotspots | Android Studio CPU sampling | Time Profiler | Sampling configs/runtime khác |
| Thread scheduling | Perfetto/System Trace | Hangs/Time Profiler/System instruments | Track coverage khác |
| Frame jank/hitches | Frame Timeline/JankStats | Animation Hitches/Core Animation | OS jank definitions khác |
| Managed heap | ART heap dump | Allocations/Memory Graph | Garbage collection vs ARC |
| Native/GPU memory | Native heap, graphics traces | VM Tracker/Allocations/Metal | Footprint accounting khác |
| Business spans | Android Trace sections/async tracing | OS Signposts | Đồng bộ và async boundaries khác |
| Launch | AndroidX Macrobenchmark | XCTest/Instruments launch profiling | Startup modes phải mô tả |
| Energy | Perfetto/battery tools | Instruments Energy tools | Sensor/radio/OS policies khác |

Khi cần so sản phẩm đa nền tảng, hãy so **mục tiêu người dùng** (ví dụ “mở màn hữu ích trong tối đa X ms theo profile”), không so trực tiếp “Android PSS 200 MiB = iOS footprint 200 MiB” hoặc “Android jank score = iOS hitch score”.

## 12. Từ quan sát sang quyết định tối ưu

### 12.1. Một bảng bằng chứng tối thiểu

| Dấu hiệu | Giả thuyết cần kiểm | Công cụ ưu tiên |
|---|---|---|
| CPU samples trong formatter tăng khi cuộn | Format tiền/tên sản phẩm chạy lặp trên UI path | CPU Profiler / Time Profiler + frame trace |
| Main blocked nhưng CPU thấp | Lock/IPC/I/O wait | Perfetto / Hangs + all-thread evidence |
| GPU track quá tải khi blur effect | Compositing/shader bottleneck | Frame Timeline / Animation Hitches/graphics |
| Live heap tăng sau 10 lần mở camera | Retained bitmap/session references | Android Memory / iOS Allocations/Memory Graph |
| Process exit không có exception | OS low-memory kill/jetsam | OS exit reports + native/GPU footprint |
| Save 1,5s nhưng UI vẫn nhận input | DB/network wait/UX response policy | Signposts + DB/network tracing |
| App launch nhanh chỉ khi cache nóng | Cold initialization/compile path | Startup Macrobenchmark / Instruments |
| Battery tệ dù CPU% thấp | Radio/GPS/wakelock/retry policy | Energy/system traces |

**Nguyên tắc điều tra:** không chọn giải pháp trước khi trace chứng minh bottleneck. Nếu UI giật do GPU shader, tăng số coroutine workers không giải quyết; nếu app bị network timeout, tối ưu CPU reducer chưa chắc giảm latency.

### 12.2. Baseline → thay đổi → verify → guard

```mermaid
flowchart TD
    BASE["Record baseline: scenario, build, device, samples"] --> HYP["Form a testable bottleneck hypothesis"]
    HYP --> TRACE["Capture targeted CPU/system/memory trace"]
    TRACE --> FIX["Apply one minimal optimization"]
    FIX --> REPEAT["Repeat comparable release-like measurements"]
    REPEAT --> CHECK{"Improvement without correctness regression?"}
    CHECK -->|"No"| HYP
    CHECK -->|"Yes"| TEST["Add benchmark/functional guard"]
    TEST --> CANARY["Observe production cohorts and energy/memory"]
    CANARY --> DOC["Document evidence and trade-offs"]
```

### 12.3. Tối ưu đúng đường găng, không chỉ tổng CPU

Ví dụ:

```text
Tap Save -> validate 20ms
         -> local DB 120ms
         -> network wait 1,000ms
         -> UI update 20ms
Total to server ACK ≈ 1,160ms.
```

Nếu tối ưu validation từ **20 xuống 5 ms**, tổng còn khoảng **1.145 ms**, chỉ cải thiện ~1,29% về thời gian tới ACK theo giả định đường tuần tự này. Nếu **UX contract** cho phép phản hồi “Đã lưu cục bộ/chờ đồng bộ” sau local DB commit, perceived local save có thể khoảng **140 ms**, còn sync tiếp diễn. Nhưng bắt buộc:

- Local DB và outbox commit **atomic**.
- UI không gắn nhãn **SYNCED** trước server ACK.
- Retry idempotent, operation ID không đổi.
- Nếu user logout/kill app, pending work vẫn được phục hồi đúng account.

Đôi khi giải pháp tốt nhất là **thay đổi critical path có ý nghĩa**, không phải làm mỗi method nhanh thêm 1%.

### 12.4. Kết quả tối ưu cần bao gồm chi phí đổi lại

| Tối ưu | Lợi ích kỳ vọng | Trade-off/test cần giữ |
|---|---|---|
| Cache ảnh thumbnails | CPU/decode giảm, scroll mượt | Memory budget, eviction, ảnh không stale |
| Batch network sync | Radio wakeups giảm | Latency/size/idempotency, fairness |
| Tăng parallelism | Throughput có thể tăng | CPU contention, peak memory, battery |
| Defer noncritical startup | First usable frame nhanh | State recovery/correctness khi mở màn |
| Precompute format/sort | Main time giảm | Invalidation đúng khi locale/data đổi |
| Giảm blur/shadow | GPU cost giảm | UX/design/a11y review |
| Dùng database index | Query latency giảm | Migration/write cost/storage |
| Tách CPU khỏi UI actor/thread | Responsiveness tăng | Cancellation, stale result, task ownership |

Không tối ưu bằng cách tắt logging bảo mật, bỏ permission checks, bỏ data validation hoặc bỏ đồng bộ account identity. Hiệu năng là **một thuộc tính chất lượng** nằm cùng security, reliability, accessibility và data integrity.

## 13. Ma trận 100 tình huống chẩn đoán hiệu năng và tài nguyên

Các mã `PRF-001` đến `PRF-100` là **mục tiêu kiểm tra/quan sát**; không phải 100 tests giống nhau phải tự động hóa toàn bộ. Một item có thể là unit benchmark, device measurement, Instruments/Perfetto trace review, privacy governance hoặc release gate. Với mỗi item được chọn, ghi **workload, metric, công cụ, device/OS/build, test fixture, expected oracle, artifact và owner**.

### 13.1. Thiết kế thí nghiệm và chất lượng số đo

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-001 | Debug baseline vs release-like candidate | Reject invalid comparison |
| PRF-002 | Same build measured on different thermal states | Record/stratify throttling |
| PRF-003 | Cold startup measured after Home only | Process state must be verified |
| PRF-004 | Warm-up absent and JIT/cache dominate | Define repeatable warm-up plan |
| PRF-005 | 20 samples have an outlier | Report distribution, not best run |
| PRF-006 | p95 nearest-rank on 20 sorted samples | Explicit rank 19 |
| PRF-007 | Perfetto tracing on vs off | Estimate tooling overhead |
| PRF-008 | Device 60 Hz vs 120 Hz | Separate refresh-rate profiles |
| PRF-009 | App version/OS missing in performance report | Reject incomplete evidence |
| PRF-010 | Candidate data fixture differs from baseline | Rerun with equal workload |

### 13.2. Android CPU Profiler và scheduling

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-011 | Product formatter dominates sampled stacks | Investigate CPU hotspot; verify frames |
| PRF-012 | Main thread wall time high, CPU samples low | Look for lock/I/O/network wait |
| PRF-013 | CPU samples from worker sorted as main jank root cause | Need frame/critical-path evidence |
| PRF-014 | Method tracing doubles measured duration | Profile overhead must be acknowledged |
| PRF-015 | Main thread idle waiting on Looper | Do not call it hang by default |
| PRF-016 | 200 active threads with pool contention | Inspect queues/states/owners |
| PRF-017 | Coroutine crosses main and IO executors | Correlation ID rather than thread ID |
| PRF-018 | Compose list sorts during each recomposition | Extract/cache pure work and test |
| PRF-019 | Heavy JSON parsing on main | System trace and dispatcher fix |
| PRF-020 | Native camera code absent from Java CPU samples | Use native/system/graphics traces |

### 13.3. Android Perfetto, Frame Timeline và jank

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-021 | Frame misses presentation deadline | Inspect Frame Timeline/jank classification |
| PRF-022 | FPS mean 60 but p99 frame long | Tail/long hitch must be tracked |
| PRF-023 | RenderThread/GPU waits despite fast UI main | Graphics bottleneck evidence |
| PRF-024 | Main blocked on DB mutex 237 ms | All-thread owners/Perfetto wait graph |
| PRF-025 | Binder IPC stalls UI | System trace with relevant source |
| PRF-026 | Perfetto lacks expected GPU track | Tool/device category support checked |
| PRF-027 | Huge trace buffer loses old events | Narrow capture/categories |
| PRF-028 | Android Trace.beginSection without finally | Fix unbalanced sync section |
| PRF-029 | Android sync Trace section spans coroutine suspension | Use async flow or separate spans |
| PRF-030 | Trace event name includes customer email | Privacy failure, redact |
| PRF-031 | 60 Hz vs 120 Hz frame budgets used as OS jank label | Use actual Frame Timeline deadlines |
| PRF-032 | Camera preview uses SurfaceView | Profile hardware/compositor separately |

### 13.4. Android Macrobenchmark và launch

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-033 | Cold launch includes process recreation | Correct Macrobenchmark startup mode |
| PRF-034 | Benchmark compiled differently from production | Variant/compilation config recorded |
| PRF-035 | TTID good but offline data loads slowly | Separate time-to-interactive measurement |
| PRF-036 | `reportFullyDrawn` called at empty skeleton | Correct semantic readiness marker |
| PRF-037 | Benchmark test data changes each iteration | Deterministic fixture reset |
| PRF-038 | Baseline Profile added | Measure with profile/compilation evidence |
| PRF-039 | Baseline Profiles confused with regression baseline | Different concepts documented |
| PRF-040 | Macrobenchmark run only on emulator | Device validation for release |
| PRF-041 | UI startup requires online server | Offline startup fallbacks measured |
| PRF-042 | Startup p95 improves but crash after migration | Upgrade/data correctness gate |

### 13.5. Android memory, power và background

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-043 | Java heap grows once then plateaus | Do not call leak without retention evidence |
| PRF-044 | Live heap grows after each camera reopen | Retained roots/allocations investigation |
| PRF-045 | GPU buffers cause low-memory kill | Native/graphics footprint, OS exit |
| PRF-046 | RSS+PSS+heap summed as total RAM | Reject double-count |
| PRF-047 | Image 6000×4000×4 bytes | Estimate 91.55 MiB/bitmap |
| PRF-048 | Thumbnails replace full-size decodes | Verify memory peak and image quality |
| PRF-049 | Rapid allocations induce GC churn | Correlate allocations/GC with frames |
| PRF-050 | WorkManager retry wakes radio repeatedly | Energy trace + batch/constraints policy |
| PRF-051 | Background task delayed by OS | Measure eventual outcome, not exact minute |
| PRF-052 | Camera/listeners alive after navigation | Lifecycle cleanup test |

### 13.6. iOS Instruments Time Profiler, Hangs và rendering

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-053 | MainActor 200 ms synchronous calculation | Time Profiler + Hangs |
| PRF-054 | Swift `async` method CPU-heavy on MainActor | Async is not automatic background |
| PRF-055 | `Task.detached` used for tiny reducer | Measure task overhead/benefit |
| PRF-056 | UI spinner for 8s yet remains responsive | Network/state wait, not automatically hang |
| PRF-057 | Main thread waits on semaphore | Find owner/dependency, remove blocking wait |
| PRF-058 | SwiftUI body frequent recomputations | Correlate with actual frame hitches |
| PRF-059 | UIKit Auto Layout work dominates samples | Optimize constraints based on evidence |
| PRF-060 | GPU animation hitches with low CPU | Graphics/render tracks |
| PRF-061 | High-refresh iPhone running low-power mode | Record actual refresh policy |
| PRF-062 | Cold launch compared to app warm switch | Fix measurement state definition |

### 13.7. iOS memory, allocations và native resource lifetime

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-063 | Allocations cumulative grows, live bytes stable | Distinguish churn from leak |
| PRF-064 | ViewController retained after close | Memory Graph retaining reference |
| PRF-065 | Leaks tool reports nothing but camera grows | Investigate reachable objects/native resources |
| PRF-066 | VM virtual size large | Do not equate virtual with physical RAM |
| PRF-067 | Three UIImage full-res objects retained | Compute decoded pixel cost |
| PRF-068 | ImageIO thumbnail decode | Verify dimensions/quality and memory |
| PRF-069 | CVPixelBuffer retained after session stop | Native/session lifecycle test |
| PRF-070 | Swift task closure captures screen strongly | Task ownership/cancel/retention guard |
| PRF-071 | Jetsam event after memory spike | OS diagnostics + footprint evidence |
| PRF-072 | Memory plateau after warm-up | Verify budget, not only leak absence |

### 13.8. Signposts, network, async và data integrity

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-073 | OSSignposter interval lacks end on throw | Use defer; no hanging span |
| PRF-074 | Signpost contains phone/email | Redaction and access control |
| PRF-075 | Operation spans cross Swift await | Interpret elapsed wall time vs CPU |
| PRF-076 | HTTP request takes 1s, UI still responsive | Diagnose network/UX, not MainActor hang |
| PRF-077 | Save response marked SYNCED before ACK | Data correctness violation |
| PRF-078 | Outbox local commit 100ms vs remote sync 2s | Separate perceived save/sync metrics |
| PRF-079 | Account A callback updates B screen after logout | Session generation/account-scoped guard |
| PRF-080 | Perfetto and Instruments traces share safe correlation | App-level ID, not shared thread IDs |
| PRF-081 | Database transaction/HTTP span overlap | Draw dependency timeline, not naive sum |
| PRF-082 | Client retry after ACK loss | Stable operation ID/backend idempotency |

### 13.9. CI benchmarks, regression triage, trade-offs

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-083 | CPU optimization shortens method but worsens GPU | Multi-metric guard |
| PRF-084 | Parallelism boosts throughput, peak RAM doubles | Correctness/energy trade-off review |
| PRF-085 | Benchmark CI p95 shifts due to thermal throttling | Quarantine measurement quality, not code blindly |
| PRF-086 | Baseline and candidate sampled 2 runs each | Insufficient stability/confidence |
| PRF-087 | Performance threshold updated with no review | Governance violation |
| PRF-088 | Changed locale alters text layout and frame time | Profile mismatch |
| PRF-089 | CI tools record private image/network payloads | Security/privacy artifact gate |
| PRF-090 | Release regression only on low-end device | Device-segmented metrics and blocker |
| PRF-091 | Product uses cross-platform framework | Profile each platform's native rendering path |
| PRF-092 | p95 improved but p99 worsened badly | Tail analysis before approval |

### 13.10. Release monitoring, incident response và quality gates

| ID | Scenario | Bằng chứng/tiêu chí cần có |
|---|---|---|
| PRF-093 | Android ANR spike after expensive migration | Android vitals + Perfetto + upgrade test |
| PRF-094 | iOS hang spike after new image pipeline | MetricKit/Hangs/Allocations and OS profile |
| PRF-095 | Stable main performance but data outbox loss | Do not pass reliability gate |
| PRF-096 | UI jank on only one refresh-rate class | Targeted device regression |
| PRF-097 | Energy improves but sync latency unacceptable | User-impact trade-off |
| PRF-098 | Production metric changes with rollout cohort mix | Compare matched device/build/OS populations |
| PRF-099 | Fix verified only under heavy profiler | Repeat without instrumentation |
| PRF-100 | Incident closed after performance improvement | Baseline, trace, code change, test and rollout evidence linked |

### 13.11. Cách chọn và thực thi ma trận

**100 mã không phải 100 ảnh, 100 benchmarks hay 100 device runs.** Với từng failure mode:

- **Unit/pure function:** kiểm tính đúng reducer/formatter, cache invalidation, backoff và data bounds.
- **Integration:** DB/network/image decoder/permission adapters, account scope, resource cleanup.
- **Benchmark:** đo startup, frames, CPU/memory trên profile cố định, đủ samples.
- **Device/production:** tái hiện OS scheduling, camera/GPU, energy, ANR/hang, background jobs.
- **Process/governance:** lưu symbol/traces an toàn, nguồn metric, canary/rollback.

Nếu một test chỉ đo **“pass dưới 500 ms”** mà không kiểm app còn ghi đúng phiếu/account, đó **chưa phải điều kiện phát hành đầy đủ**. Chất lượng giải pháp là tổng hợp **latency + tài nguyên + chức năng đúng + privacy + reliability**.

## 14. Bài thực hành: sáu nhánh profiling độc lập

### 14.1. Quy tắc tính toán và điều kiện đề

Nhóm đang tối ưu **Kho Di Động** cho Android và iOS. Có **sáu nhánh A–F độc lập**; không cộng frames, số lần đo, bytes, thời gian hay số jobs giữa các nhánh. Mọi số liệu là **dữ kiện giả lập để học**, không phải kết quả chạy công cụ thật và không phải ngưỡng hiệu năng do Android/Apple ban hành.

Quy ước:

```text
Refresh interval (ms) = 1000 / RefreshRateHz
Frame proxy rate = Count(Durations > SpecifiedInterval) / TotalFrames
MiB = Bytes / 1,048,576
Improvement (%) = (Baseline - Candidate) / Baseline × 100

Nearest-rank percentile pX:
    Sort n observations ascending;
    rank = ceil(X/100 × n), 1-based indexing.

Parallel CI time:
    One shared overhead + maximum lane duration

Sequential CI time:
    Same shared overhead + sum(lane durations)
```

**Quan trọng:** nhánh A cố ý dùng **proxy “frame duration vượt refresh interval”** để luyện toán; đây **không đồng nghĩa Android Frame Timeline janky classification hoặc iOS Animation Hitches**. Sau phép tính vẫn phải trả lời công cụ nào cần dùng để xác định thực tế missed presentation deadlines.

### 14.2. Nhánh A — Số liệu frame ở 60 Hz và 120 Hz

Một đoạn cuộn danh sách tạo đúng **240 frame durations**, đã nhóm theo giá trị (mọi frame trong cùng nhóm có duration giống nhau):

| Nhóm | Số frames | Baseline duration/frame | Candidate duration/frame |
|---|---:|---:|---:|
| G1 | 204 | 12 ms | 7 ms |
| G2 | 24 | 20 ms | 9 ms |
| G3 | 12 | 35 ms | 14 ms |

Hai builds chạy trên **cùng thiết bị/workload** theo giả định. Dùng quy tắc **“frame duration > refresh interval”** làm proxy đếm chậm; dấu so sánh **lớn hơn nghiêm ngặt**, không có frame bằng đúng threshold. Các durations đã cho bao gồm cùng loại đo để so trong bài.

Câu hỏi:

1. Tổng số frames? Trung bình duration baseline là bao nhiêu ms?
2. Với 60 Hz, refresh interval xấp xỉ bao nhiêu ms?
3. Baseline có bao nhiêu frames vượt interval 60 Hz? Tỷ lệ bao nhiêu %?
4. Candidate có bao nhiêu frames vượt interval 60 Hz? Tỷ lệ?
5. Với 120 Hz, baseline và candidate lần lượt có bao nhiêu frames vượt interval, tỷ lệ %?
6. Theo **nearest-rank**, p50/p95/p99 của baseline và candidate là bao nhiêu ms?
7. Vì sao không được báo các tỷ lệ proxy này như **Android OS-reported jank rate** hoặc **iOS hitch rate** mà chưa xem Frame Timeline/Animation Hitches?
8. Nếu nhóm tăng frame rate mà app lại làm mất một phiếu offline khi cuộn, phép đo này có cho phép phát hành không?

### 14.3. Nhánh B — Cold startup distribution và p95 gate

Trên cùng một thiết bị Android với Macrobenchmark, nhóm thu được **12 lần cold launch đã sắp xếp tăng dần**, theo đúng cùng compilation mode và test fixture:

```text
Baseline (ms):
  680, 700, 710, 720, 730, 740,
  750, 760, 780, 810, 900, 1200

Candidate (ms):
  500, 520, 530, 540, 560, 570,
  580, 590, 610, 650, 710, 760
```

Quy tắc percentile là **nearest-rank**; target sản phẩm minh họa là **p95 cold startup ≤ 900 ms**. Gói đo chỉ quan tâm cùng metric startup do công cụ đã xác định; **không tự kết luận** nội dung màn đã fully ready sau metric đó.

Câu hỏi:

1. Rank của p50, p90 và p95 với n = 12 lần đo?
2. p50/p90/p95 baseline là bao nhiêu ms?
3. p50/p90/p95 candidate là bao nhiêu ms?
4. p50 candidate cải thiện bao nhiêu ms và % so baseline?
5. p95 candidate cải thiện bao nhiêu ms và %?
6. Baseline/candidate có đạt p95 gate 900 ms không?
7. Vì sao với chỉ 12 observations, một kết luận về p95 còn cần nhiều runs/devices?
8. Nếu first frame xuất hiện ở 760 ms nhưng màn offline vẫn chờ DB thêm 1.800 ms, cần đo thêm mốc nào?

### 14.4. Nhánh C — Camera decoded buffers và peak memory

Trong nhánh độc lập này, **mỗi frame camera** có kích thước **4.096×3.072 pixels**, decoded pixel format giả định **4 bytes/pixel**. App đang giữ **4 full-resolution frames** đồng thời. Nhóm có phương án chỉ giữ **4 thumbnails 1.024×768 pixels**, cùng 4 bytes/pixel. Giả định các bytes được tính **chỉ cho decoded pixel buffers** (không tính GPU, metadata, compressed files, temporary copies); các kích thước đều không thay đổi theo vòng đời.

Footprint nền của ứng dụng trước khi giữ buffers là **160 MiB**. Để so sánh thuần số học, giả định sau thay đổi, footprint nền vẫn đúng 160 MiB và không phát sinh thành phần nhớ khác.

Câu hỏi:

1. Một full-res frame chiếm bao nhiêu bytes và MiB?
2. Bốn full-res frames chiếm tổng bao nhiêu bytes/MiB?
3. Một thumbnail chiếm bao nhiêu bytes/MiB? Bốn thumbnails?
4. Tiết kiệm bao nhiêu bytes/MiB decoded buffers khi chuyển sang 4 thumbnails?
5. Tổng footprint **ước tính chỉ theo dữ kiện đề** trước và sau là bao nhiêu MiB?
6. Nếu Instruments Allocations không phát hiện ARC object leak, có thể kết luận không còn vấn đề native/GPU memory không?
7. Cần phối hợp những công cụ nào trên Android/iOS để kiểm ảnh hưởng memory thật?

### 14.5. Nhánh D — App signposts và đường găng của Save

Nhóm iOS ghi signposts trong một lần bấm **Lưu phiếu**. Dưới đây là **mốc elapsed từ thời điểm tap**, không phải absolute clock time:

```text
T0 =   0 ms : user tap Save
T1 =  15 ms : validation completes
T2 =  95 ms : local DB + outbox committed
T3 = 115 ms : UI shows PENDING, user can navigate
T4 = 130 ms : background upload request starts
T5 =1430 ms : HTTP ACK arrives
T6 =1450 ms : UI may show SYNCED if screen/session active
```

Giả định events theo đường tuần tự như bảng, không có parallel work làm chồng thời lượng. Nhóm thử hai cách cải tiến **riêng biệt** (không kết hợp):

- **Option V:** validation giảm từ 15 xuống 5 ms, tất cả phần thời lượng sau đó giữ nguyên và timeline dồn sớm tương ứng.
- **Option N:** HTTP request duration giảm từ 1.300 xuống 600 ms, các giai đoạn khác giữ nguyên.

Câu hỏi:

1. Thời gian validation, DB transaction, UI pending update, HTTP request, final UI update?
2. **Time-to-local-feedback** từ tap đến banner PENDING là bao nhiêu ms?
3. **Time-to-server-synced** từ tap đến SYNCED là bao nhiêu ms?
4. Option V giảm thời gian tới SYNCED bao nhiêu ms và %? Thời gian local feedback mới?
5. Option N giảm thời gian tới SYNCED bao nhiêu ms và %? Thời gian local feedback có đổi không?
6. Vì sao một **CPU Time Profiler** đơn độc có thể không phản ánh đúng 1.300 ms HTTP waiting?
7. Nếu không có ACK do mất mạng nhưng local outbox đã commit, UI nên hiển thị PENDING hay SYNCED?
8. Điều gì bảo đảm retry không tạo hai phiếu nghiệp vụ khi server đã commit nhưng client mất ACK?

### 14.6. Nhánh E — CPU samples không giải thích toàn bộ wall time

Một phiên Android CPU sampling ghi đúng **500 sampled call stacks**, phân loại không chồng lấn:

| Địa điểm CPU samples | Số samples |
|---|---:|
| Price formatting | 150 |
| JSON decode | 100 |
| Other work | 250 |

Trong **một tương tác UI cụ thể** nằm trong phiên, Perfetto còn cho thấy **main thread thực chạy CPU 8 ms và chờ DB mutex 240 ms**; tổng time từ input đến UI update **248 ms** (giả định không có thời gian khác). Sau khi sửa lock scope, cùng interaction chỉ còn chờ **40 ms**, CPU time vẫn 8 ms.

Câu hỏi:

1. Tỷ trọng CPU samples ở formatting, JSON decode và other là bao nhiêu %?
2. Có được gọi “formatter là nguyên nhân trực tiếp của 240 ms main wait” từ sample count không?
3. Wall-clock interaction trước/sau sửa lock là bao nhiêu ms?
4. Latency giảm bao nhiêu ms và %?
5. Nếu chỉ xem CPU sampling, vì sao có thể bỏ sót 240 ms?
6. Công cụ nào giúp tìm **owner của DB mutex** và mối quan hệ blocked/waiting?
7. Nếu code được sửa bằng cách xóa lock nhưng làm lost updates trong DB, có nên coi là tối ưu thành công không?

### 14.7. Nhánh F — Battery wakeups và CI critical path

Một worker đồng bộ **24 phiếu offline**:

- **Approach A:** 1 network wakeup/phiếu = 24 wakeups.
- **Approach B:** gom **4 batches, mỗi batch 6 phiếu** = 4 wakeups.

Đề giả định một wakeup là một lần setup theo logic worker; **không cung cấp joules hoặc battery percentage**. Đồng thời CI performance suite có **4 runners độc lập**, bốn lanes và overhead chung **3 phút cộng một lần sau khi các lanes hoàn tất**:

| Lane | Nội dung | Duration |
|---|---|---:|
| L1 | Android Macrobenchmark startup | 6 phút |
| L2 | Perfetto/Android frame analysis | 10 phút |
| L3 | iOS Instruments/Swift UI smoke | 14 phút |
| L4 | Memory device stress | 9 phút |

Nếu chỉ có một runner, các lanes chạy nối tiếp và overhead vẫn 3 phút. Không có queue, startup riêng từng runner hay dependencies khác. Sau một lần tối ưu test infrastructure, **L3 giảm từ 14 xuống 8 phút**, ba lanes còn lại không đổi.

Câu hỏi:

1. Approach A/B dùng bao nhiêu wakeups? Giảm tuyệt đối và tương đối?
2. Có thể kết luận pin tốt hơn **83,33%** từ chỉ số wakeups không?
3. CI wall-clock với 4 runners và với 1 runner ban đầu?
4. Chạy song song tiết kiệm bao nhiêu phút?
5. Critical path ban đầu là lane nào?
6. Khi L3 giảm còn 8 phút, wall-clock song song mới là bao nhiêu? Critical path mới?
7. Vì sao với thiết bị thật/simulator queue và mỗi runner phải boot riêng, công thức có thể không còn đúng?
8. Trước khi gộp 24 phiếu thành batches, cần bảo toàn các invariants offline và tài khoản nào?

### 14.8. Sản phẩm thực hành phải nộp

1. **Performance investigation note** cho hai nền tảng: symptom → tool → trace evidence → root-cause hypothesis → fix.
2. Một Android `Trace.beginSection/endSection` ở đoạn sync, kèm giải thích vì sao không span qua coroutine suspend.
3. Một Swift `OSSignposter` interval có bounded name, no PII và `defer` closure.
4. Một Macrobenchmark cold startup hợp lệ về cấu trúc cùng test fixture; không cần tuyên bố đã đo thật.
5. Một kế hoạch **Android Memory/Perfetto và iOS Allocations/VM/Hangs** cho camera + scroll.
6. Bảng metric p50/p95/p99, frames/interval, peak memory và UX/data correctness gates.
7. Đáp án A–F với **phép tính, đơn vị và điều kiện giả định**; các nhánh độc lập.
8. Tối thiểu **3 unit/domain tests, 3 integration/benchmark cases và 8 device/performance checks**, chọn từ `PRF-001`..`PRF-100`.

## 15. Đáp án và cách tự đối chiếu sáu nhánh

### 15.1. Nhánh A — Frame duration, hai refresh-rate profiles

Tổng số frames = **204 + 24 + 12 = 240**.

```text
Baseline total duration:
  204 × 12 + 24 × 20 + 12 × 35
  = 2,448 + 480 + 420 = 3,348 ms

Baseline mean duration:
  3,348 / 240 = 13.95 ms/frame.

Refresh interval:
  60 Hz  = 1,000 / 60  ≈ 16.6667 ms
  120 Hz = 1,000 / 120 ≈  8.3333 ms
```

**Proxy vượt refresh interval** (chỉ là định nghĩa bài tập):

| Profile | Baseline vượt interval | Baseline proxy % | Candidate vượt interval | Candidate proxy % |
|---|---:|---:|---:|---:|
| **60 Hz** | 24 + 12 = 36 | 36/240 = **15%** | 0 | **0%** |
| **120 Hz** | 204 + 24 + 12 = 240 | **100%** | 24 + 12 = 36 | **15%** |

Với 120 Hz, ngay cả baseline group 12 ms đã vượt khoảng 8,333 ms; với candidate, group 7 ms nằm dưới, nhưng 9 ms và 14 ms vượt. **Không diễn giải 100% là 100% frames OS báo janky**: một pipeline có buffering và các deadlines riêng; cần Android **Frame Timeline/Perfetto** hoặc iOS **Animation Hitches** theo đúng device profile để xác định thực tế.

Percentiles nearest-rank:

```text
n = 240
p50 rank = ceil(0.50 × 240) = 120
p95 rank = ceil(0.95 × 240) = 228
p99 rank = ceil(0.99 × 240) = 238

Sorted baseline:
  positions 1..204   = 12 ms
  positions 205..228 = 20 ms
  positions 229..240 = 35 ms

Baseline p50 = 12 ms
Baseline p95 = 20 ms
Baseline p99 = 35 ms

Sorted candidate:
  positions 1..204   =  7 ms
  positions 205..228 =  9 ms
  positions 229..240 = 14 ms

Candidate p50 =  7 ms
Candidate p95 =  9 ms
Candidate p99 = 14 ms.
```

**Kết luận:** candidate có phân phối durations tốt hơn trong dữ kiện, nhưng chưa chứng minh nguyên nhân hoặc mọi UX state. Nếu tối ưu cuộn gây **mất phiếu offline**, release phải bị chặn bởi data-integrity tests dù frame proxy đẹp hơn.

### 15.2. Nhánh B — p50 giảm 170 ms, p95 giảm 440 ms

```text
n = 12
p50 rank = ceil(0.50 × 12) = 6
p90 rank = ceil(0.90 × 12) = 11
p95 rank = ceil(0.95 × 12) = 12

Baseline:
    p50 = 740 ms (6th)
    p90 = 900 ms (11th)
    p95 = 1200 ms (12th)

Candidate:
    p50 = 570 ms (6th)
    p90 = 710 ms (11th)
    p95 = 760 ms (12th)

p50 improvement:
    740 − 570 = 170 ms
    170 / 740 × 100 ≈ 22.97%

p95 improvement:
    1200 − 760 = 440 ms
    440 / 1200 × 100 ≈ 36.67%
```

Với target `p95 ≤ 900 ms`:

- Baseline **FAIL**: 1.200 ms vượt target.
- Candidate **PASS theo dữ kiện**: 760 ms không vượt target.

Nhưng với n=12, nearest-rank p95 là **giá trị lớn nhất**, rất nhạy với một lần chạy bất thường. Cần nhiều lần đo, lặp trên device/OS cohorts và quan sát thermal/compilation/caches trước khi áp release gate production. Nếu first frame xuất hiện ở 760 ms nhưng DB còn chờ **1.800 ms**, cần đo **time-to-useful/interactable/offline-data-ready** riêng, không quảng cáo rằng người dùng có thể thao tác đầy đủ sau 760 ms.

### 15.3. Nhánh C — 180 MiB decoded buffers được giảm

```text
Full-resolution decoded frame:
    4,096 × 3,072 × 4
    = 50,331,648 bytes
    = 48 MiB.

4 full-res frames:
    4 × 50,331,648 = 201,326,592 bytes
    = 192 MiB.

Thumbnail frame:
    1,024 × 768 × 4 = 3,145,728 bytes
    = 3 MiB.

4 thumbnail frames:
    4 × 3,145,728 = 12,582,912 bytes
    = 12 MiB.

Decoded-buffer reduction:
    201,326,592 − 12,582,912
    = 188,743,680 bytes
    = 180 MiB.

Estimated app footprint under simplified assumptions:
    Before = 160 + 192 = 352 MiB
    After  = 160 + 12  = 172 MiB.
```

**Không có phép tính nào chứng minh app chắc chắn không còn OOM/jetsam.** Thực tế còn native/GPU allocations, camera session buffers, image copies, compressed input, storage/cache, các thiết bị có memory pressure khác nhau. Android cần **Memory Profiler + native/GPU/system trace + OS exit evidence**, iOS cần **Allocations, VM Tracker, Memory Graph, Instruments/OS jetsam diagnostics**, và **thử vòng đời capture nhiều lần**. Nếu Leaks báo rỗng nhưng CVPixelBuffer vẫn bị giữ, app vẫn có thể bị memory pressure.

### 15.4. Nhánh D — 115 ms phản hồi cục bộ, 1.450 ms đồng bộ server

```text
Validation         = T1 - T0 =  15 ms
Local DB commit    = T2 - T1 =  80 ms
UI pending update  = T3 - T2 =  20 ms
Gap before upload  = T4 - T3 =  15 ms
Network roundtrip  = T5 - T4 = 1300 ms
UI synced update   = T6 - T5 =  20 ms

Time to local PENDING = T3 - T0 =  115 ms
Time to remote SYNCED = T6 - T0 = 1450 ms
```

**Option V** — chỉ validation 15 → 5 ms, tiết kiệm 10 ms:

```text
New local feedback = 115 − 10 = 105 ms
New synced time    = 1450 − 10 = 1440 ms
Synced improvement = 10 / 1450 × 100 ≈ 0.69%.
```

**Option N** — chỉ network 1.300 → 600 ms, tiết kiệm 700 ms:

```text
New local feedback = 115 ms (no change)
New synced time    = 1450 − 700 = 750 ms
Synced improvement = 700 / 1450 × 100 ≈ 48.28%.
```

Network waiting thường không tiêu thụ CPU liên tục, nên **Time Profiler không cho thấy toàn bộ elapsed 1.300 ms**; dùng **OSSignposter intervals, URLSessionTaskMetrics, HTTP/server traces** để phân đoạn. Khi không có ACK mà local outbox đã commit, UI phải thể hiện **PENDING/chờ đồng bộ**, không nói SYNCED. Backend retry cần **stable operation ID, idempotency và reconciliation** để không tạo hai logical receipts khi ACK của lần trước bị mất.

### 15.5. Nhánh E — Sửa wait path có ích hơn tối ưu method sai chỗ

Tỷ trọng sampled CPU:

```text
Total CPU samples = 500
Formatting = 150 / 500 × 100 = 30%
JSON decode = 100 / 500 × 100 = 20%
Other = 250 / 500 × 100 = 50%
```

Trong **interaction cụ thể**:

```text
Before: 8 ms running CPU + 240 ms blocked = 248 ms.
After:  8 ms running CPU +  40 ms blocked =  48 ms.

Improvement = 248 − 48 = 200 ms.
Relative improvement = 200 / 248 × 100 ≈ 80.65%.
```

**Không thể suy formatter gây 240 ms wait** chỉ vì chiếm 30% CPU samples của **toàn phiên**. CPU sampling quan sát nơi CPU thực chạy; lúc thread bị **blocked** nó có thể không được sample. Dùng **Perfetto/System Trace all-thread scheduling + lock owner graph**, trace DB mutex/transaction, rồi sửa lock scope hoặc bỏ synchronous wait trên main. Sửa bằng cách bỏ lock mà gây **lost update** là **không chấp nhận**, vì correctness invariant phải giữ.

### 15.6. Nhánh F — Wakeups giảm 83,33%, CI song song 17 phút

```text
Network wakeups:
    A = 24 receipts × 1 wakeup = 24 wakeups
    B = 4 batches × 1 wakeup  =  4 wakeups

Absolute reduction = 24 − 4 = 20 wakeups
Relative reduction = 20 / 24 × 100 ≈ 83.33%.
```

**Không được tuyên bố pin tốt hơn 83,33%**: cần đo joules hoặc energy/thermal/battery data với phần cứng và workload phù hợp. Bytes, radio state, CPU time, retransmission, wake locks và time-to-sync còn ảnh hưởng.

CI trước khi tối ưu:

```text
Four independent runners:
    3 + max(6, 10, 14, 9)
    = 3 + 14
    = 17 minutes.

One sequential runner:
    3 + 6 + 10 + 14 + 9
    = 3 + 39
    = 42 minutes.

Parallel time saving = 42 − 17 = 25 minutes.
Initial critical lane = L3 (14 minutes).

L3 reduced from 14 to 8:
    3 + max(6, 10, 8, 9)
    = 3 + 10
    = 13 minutes.
New critical lane = L2 (10 minutes).
```

Đây là **lý tưởng theo đề**. Thực tế CI có queue, simulator/device startup, artifacts upload, phụ thuộc và sự khác biệt cấu hình, làm critical path khác. Trước khi batching, phải giữ **tài khoản/tenant, operation ID ổn định, atomic local outbox, retry bounded, status PENDING/SYNCED đúng, cancellation và eventual delivery**; không được hy sinh việc gửi đúng phiếu để giảm wakeups.

### 15.7. Câu hỏi tự kiểm

1. “CPU Profiler cho biết mọi wall-clock waits.” — **Sai**; thêm system trace/signposts.
2. “Một thread Waiting trên Android là ANR.” — **Sai**, có thể idle.
3. “Android Trace sync section có thể bao toàn bộ suspend coroutine xuyên threads mà không cần cân nhắc.” — **Sai**.
4. “Time Profiler và Instruments Hangs trả lời hoàn toàn cùng câu hỏi.” — **Sai**.
5. “Heap dump không cho thấy GPU/native resources đầy đủ.” — **Đúng**.
6. “Memory Allocations cumulative cao luôn là leak.” — **Sai**.
7. “p95 tính bằng cách lấy lần chạy nhanh nhất.” — **Sai**.
8. “Startup xuất hiện skeleton nhanh chứng minh mọi dữ liệu đã sẵn sàng.” — **Sai**.
9. “OS Signposts có thể đo wall-clock interval xuyên await, nhưng không tự là CPU time.” — **Đúng**.
10. “Thumbnails có thể giảm decoded memory nhưng vẫn phải kiểm image quality và resource lifetime.” — **Đúng**.
11. “Batch 24 wakeups xuống 4 chứng minh pin tiết kiệm đúng 83,33%.” — **Sai**.
12. “Profiling tốt cần đo lại sau khi tắt heavy instrumentation.” — **Đúng**.

## 16. Anti-patterns khi profiling Android/iOS

| Anti-pattern | Vì sao nguy hiểm | Cách làm đúng |
|---|---|---|
| Chọn tối ưu trước khi profile | Sửa nhầm chỗ, thêm complexity | Bắt đầu từ symptom và testable hypothesis |
| So debug build với release build | Compiler/tool overhead khác | Cùng variant/profiling mode |
| Lấy run nhanh nhất làm benchmark | Selection bias | Nhiều runs + distribution + CI |
| Không ghi device/OS/refresh rate | Không tái hiện so sánh | Environment manifest |
| Chạy baseline trên máy mát, candidate lúc nóng | Thermal confounding | Paired/alternating runs và thermal log |
| Kết luận 120 Hz giống 60 Hz vì cùng FPS trung bình | Tail frames khác | Frame Timeline/Hitches theo profile |
| Dùng 16,67 ms như Android janky definition toàn cầu | Frame deadline phụ thuộc pipeline | OS frame timing classifications |
| Chỉ nhìn FPS trung bình | Che long-tail hitch | p50/p95/p99 và missed deadlines |
| Dùng Time Profiler để đo network wall-clock | CPU samples không thấy waiting đầy đủ | Signpost/HTTP timeline |
| CPU samples ít => app không thể hang | Main có thể blocked | System trace/Hangs/all-thread evidence |
| Thread Waiting => chắc ANR | Looper idle bình thường | Xác nhận input/OS reason và owner |
| Một method chiếm 60% samples => sửa nó là giảm UX 60% | Proportions không tương đương user wait | Correlate with critical path |
| Method tracing suốt cả app rồi lấy absolute latency | Instrumentation overhead lớn | Targeted capture; remeasure off |
| Perfetto ghi tất cả categories liên tục | Buffer/overhead/privacy risk | Chọn nguồn và capture window |
| Không ghi dấu Save/DB/network trên trace | Khó gắn metric với business operation | App trace sections/signposts |
| Trộn Android Trace.beginSection qua coroutine await | Thread-bound sync section sai | Async tracing/correlation |
| Quên gọi Trace.endSection khi exception | Unbalanced section | `try/finally` |
| Signpost thiếu end khi throw | Interval treo/khó đo | `defer` theo boundary |
| Signpost name chứa mã khách hàng/email | Privacy leak/cardinality | Tên ổn định không PII |
| Ghi log cho mỗi frame | Logging tự gây jank | Aggregate/sampling |
| Xem Compose recompositions nhiều là bug mặc định | Không có direct user impact | Đo actual frame deadline |
| Chuyển mọi thứ sang more threads | Context switching/peak memory tăng | Bounded concurrency có benchmark |
| Dùng `runBlocking` trong UI callback | Chặn main, nguy cơ ANR | Suspend/nonblocking + state |
| Dùng `Task.detached` để né mọi Swift actor compiler error | Sai ownership/context, race | Structured design và explicit isolation |
| Đẩy heavy decode vào `@MainActor async` | Async không tự background | Profiling và tách blocking work |
| Giữ SQLite lock trong network call | Main wait dài, deadlock risk | Atomic local transaction + network ngoài lock |
| Bỏ khóa/transaction để giảm latency | Lost update/data corruption | Sửa lock scope giữ invariant |
| Tối ưu startup bằng chỉ hiển thị splash nhanh | Metric đẹp, màn chưa hữu ích | TTID + time-to-interactive |
| Gọi reportFullyDrawn khi app chỉ có skeleton | TTFD đánh giá sai | Ready marker theo product contract |
| So cold/warm/hot không định nghĩa | Process/cache state khác | StartupMode/profile metadata |
| Macrobenchmark chạy trên app không đúng variant | Numbers không đại diện | Separate benchmark module/target config |
| Baseline Profiles bị nhầm benchmark baselines | Tính năng compilation khác metrics | Ghi rõ profile packaging & scenario |
| Dùng emulator làm release gate duy nhất | GPU/thermal/I/O khác | Representative real devices |
| Thấy live heap tăng một lần thì kết luận leak | Cache warm-up có thể plateau | Repeat lifecycle/retain chain |
| Thấy Leaks không báo là native memory ổn | Reachable/graphics resource vẫn retained | VM Tracker/native/GPU evidence |
| Cộng RSS+PSS+heap để tính tổng RAM | Double counting | Hiểu accounting và mẫu số |
| Dùng MiB như MB, không đổi đơn vị | Sai budget ~4,9% | `1 MiB = 1.048.576 B` |
| Full-res bitmap làm thumbnail cho danh sách | Decode và memory spike | Downsample/ImageIO/bounded cache |
| Release pixel buffer ngay khi producer vẫn dùng | Use-after-free/native crash | Ownership/lifetime contracts |
| Chỉ nhìn heap sau GC | Bỏ peak có thể gây jetsam | Peak footprint + allocation timeline |
| UI jank do GPU nhưng chỉ tối ưu Kotlin | Root cause không thay đổi | Graphics/render tracks |
| Battery tiết kiệm tương đương % CPU giảm | Radio/location/display ảnh hưởng | Real energy measurements |
| Ít wakeups hơn => pin giảm cùng tỷ lệ | Thiếu joules/duration | Đo energy và UX trade-offs |
| WorkManager/BGTaskScheduler phải chạy đúng 30 giây | OS không hứa exact scheduling | Eventual recovery test |
| Batch outbox làm mất operation/account IDs | Duplicate/lộ dữ liệu | Atomic outbox/idempotency/session |
| Cứ app thấy PENDING là tính SYNCED | Sai trạng thái người dùng | Separate local save and remote ACK |
| Android PSS = iOS footprint so bằng số thô | Memory accounting khác | So mục tiêu UX/OS-specific budgets |
| Android jank% = iOS hitch% không cần định nghĩa | Tool classification khác | Ghi rõ definitions/refresh |
| Số p95 tăng mà không kiểm dataset | Data/test changes gây nhiễu | Versioned fixtures |
| Thử nghiệm chỉ 2 runs nhưng dùng p99 | Tail không ổn định | Đủ samples, confidence/variance |
| Đặt threshold rất rộng để CI xanh | Regression thật lọt | Calibrate by risk/device/variance |
| Canary không chia theo app build/OS | Device mix che regression | Segmented release metrics |
| Tăng throughput nhưng không đo battery | Tác vụ nền có thể hao pin | Multi-objective guard |
| Tối ưu bằng cách bỏ validation hoặc quyền truy cập | Security correctness regression | Chức năng đúng là hard gate |
| Bỏ data fixtures, dùng production phiếu/ảnh để profile | Rò PII và tạo side effect | Synthetic test tenant |
| Upload Instruments/Perfetto trace public | Có URLs/process metadata nhạy cảm | Private artifacts, redaction/retention |
| Dùng trace bắt với debugger pause để báo user latency | Debugger đổi timing | Benchmark không pause |
| “Sau PR xanh là tối ưu xong” | Chưa biết production cohorts | Canary metrics và post-release review |

### 16.1. Dấu hiệu cần điều tra thay vì tăng CPU threads

Giả sử main blocked chờ DB lock 240 ms, worker đồng thời giữ mutex trong một transaction lớn. Tăng số worker threads có thể khiến **nhiều threads cùng đợi lock**, memory/context switching tăng, trong khi thời gian main vẫn bị chặn. Cần xem:

1. Lock owner và critical section dài ở đâu?
2. Có thể rút transaction ngắn, cập nhật local DB trước rồi network background?
3. Có thể đọc snapshot hoặc query async, không blocking main?
4. Có thể dùng index, batching hoặc transaction granularity khác mà vẫn atomic?
5. Sau sửa, **DB data correctness, outbox and cancellation tests** có xanh?

### 16.2. Tình huống nên dừng tối ưu để kiểm tính đúng

Nếu optimized candidate:

- Giao diện cuộn mượt hơn nhưng nhập sai quantity.
- “Đã đồng bộ” xuất hiện trước server ACK.
- Cache trả dữ liệu tài khoản A cho tài khoản B.
- Bỏ sự kiện camera permission denied/limited access.
- Đã bỏ transaction DB bảo vệ offline outbox.
- Chặn background resource cleanup khiến camera còn hoạt động.

thì **không chấp thuận release dựa trên benchmark tốt hơn**. Test đúng dữ liệu, bảo mật, riêng tư, accessibility và lifecycle là **hard constraints**; hiệu năng chỉ được tối ưu trong vùng hợp lệ đó.

## 17. Runbook mẫu: từ báo cáo “ứng dụng chậm” đến regression guard

### 17.1. Nhận một ticket có khả năng tái hiện

```text
Incident: PERF-LIST-042
User symptom: scroll stutters on Android 120 Hz.
App build: 5.0.1+5011
Device cohort: representative 120 Hz phone
Fixture: 500 synthetic stock rows, 50 large images
Network: offline and all images preloaded
OS/thermal: recorded

Baseline:
    frame p95/p99, OS missed deadlines
    CPU samples during scrolling
    relevant Perfetto scheduling/GPU tracks

Hypothesis:
    full image decode and formatting on main/UI path

Experiments:
    (1) replace images with decoded thumbnails
    (2) move input transformation out of render path
    test one change at a time

Acceptance:
    frame tail distribution improved on same profile
    no wrong product rows/quantities
    memory peak stable, no lifecycle leak
```

**Lỗi thường gặp:** sau khi giảm p95 bằng cách ẩn bớt rows, team chỉ đo framerate mà không kiểm danh sách có đầy đủ sản phẩm. Một optimization hợp lệ phải giữ data identity/sort/filter semantics và accessibility scrolling behavior.

### 17.2. Android điều tra jank theo thứ tự

1. **Collect:** Android vitals/JankStats nếu có + device/refresh/device model.
2. **Reproduce:** fixture 500 items, một profile 120 Hz, app release-like.
3. **Capture:** Frame Timeline/Perfetto, CPU sampling khu vực cuộn.
4. **Correlate:** janky frames xảy ra khi image decode, layout, GPU draw hay bị descheduled?
5. **Fix:** chọn đúng đường găng, ví dụ downsample/throttle image decode.
6. **Verify:** p50/p95/p99 và OS missed deadlines, CPU/memory, correctness.
7. **Guard:** Macrobenchmark/frame timing + representative device nightly.

### 17.3. iOS điều tra launch hang theo thứ tự

1. **Collect:** app build/OS, Xcode Organizer/MetricKit nếu có, support evidence.
2. **Reproduce:** cold startup với DB fixture cũ và offline condition.
3. **Capture:** Instruments Hangs/Time Profiler/OS Signposts.
4. **Correlate:** MainActor startup đang parse/transform/await semaphore hay chỉ load network chậm?
5. **Fix:** defer noncritical work, dùng cached config, tránh synchronous main waits.
6. **Verify:** initial frame + time-to-interactive + data restore và memory.
7. **Guard:** unit migration + device startup measurement + production cohort watch.

### 17.4. Camera memory growth runbook

```mermaid
flowchart LR
    START["Repeat open/capture/close fixture"] --> MEM["Record peak/live native + managed memory"]
    MEM --> ROOT{"Plateau or monotonic retained growth?"}
    ROOT -->|"Plateau"| BUDGET["Check peak against supported device budget"]
    ROOT -->|"Growth"| RETAIN["Inspect retain graph, buffers and session ownership"]
    BUDGET --> FIX["Downsample / bound caches if needed"]
    RETAIN --> FIX
    FIX --> REPEAT["Repeat lifecycle and performance tests"]
    REPEAT --> RELEASE["Review jetsam/OOM/device metrics and data integrity"]
```

Kiểm cùng một bộ ảnh synthetic và cùng số vòng. Đo memory trước/sau khi màn đóng, không chỉ chụp giữa capture. Lưu ý **native buffers/GPU textures** có thể không thấy trong Swift ARC graph hoặc Android Java heap dump.

### 17.5. Cách trình bày kết luận có bằng chứng

Một báo cáo tốt:

> **Trước sửa:** Android 120 Hz, build 5011, scroll 500 items; Perfetto xác nhận cụm missed-deadline frames cùng lúc bitmap decode trên UI path. Sampled CPU cho thấy image transformation nằm trong top expensive stacks; memory peaks tăng khi cuộn.
>
> **Thay đổi:** decode thumbnails ở kích thước đích, giữ cache bounded; không đổi nguồn dữ liệu hay nghiệp vụ.
>
> **Sau sửa:** cùng device/fixture, benchmark và Frame Timeline cho phân phối frame tail tốt hơn; image correctness và offline navigation tests vẫn xanh; chuẩn bị giám sát cohort.

Chỉ đưa số liệu p95/cải thiện phần trăm khi chúng **thực sự được đo**. Bài học hiện tại có số liệu mô phỏng và **không được dùng để tuyên bố app sản phẩm đã đạt benchmark**.

### 17.6. Phản biện một cải tiến không đáng tin

Giả sử một PR báo “startup nhanh 35%” nhưng:

- Baseline là debug build, candidate là release build.
- Candidate chỉ có 2 runs còn baseline 100.
- Device dùng low-power mode khác nhau.
- Candidate chỉ hiển thị placeholder và delay load data thêm.
- Không có OS/app build metadata.

Review nên yêu cầu **chạy lại cùng điều kiện, đo time-to-interactive và chứng minh data restore**. Không cần phán tối ưu chắc chắn sai; chỉ cần kết luận **bằng chứng chưa đủ để chấp thuận**.

## 18. CI, release gates và giám sát sau phát hành

### 18.1. Performance tests nên chạy ở đâu?

| Giai đoạn | Bài kiểm phù hợp | Vì sao |
|---|---|---|
| **Local** | Pure transformation/algorithm benchmark, unit input/state | Fast feedback |
| **Pull request** | Core performance regression, syntax/compile & selected benchmark khi có thiết bị ổn định | Bắt thay đổi rõ ràng |
| **Merge** | Android Macrobenchmark, app-level iOS perf checks, DB/network integration | Phát hiện thay đổi từ tích hợp |
| **Nightly** | Device matrix mở rộng, Perfetto/Instruments targeted traces, camera memory cycles, thermal variants | Chi phí cao hơn, chuyên sâu |
| **Pre-release** | Representative physical devices, startup/jank/energy, upgrade migration, offline recovery | Gate chất lượng trên môi trường gần người dùng |
| **Production** | Android vitals/JankStats theo chính sách, iOS MetricKit/diagnostics, telemetry an toàn | Chứng minh cải thiện và phát hiện regression theo cohort |

Không có một rule chung “macrobenchmark luôn chạy mọi PR” nếu thiết bị/CI quá nhiễu. Chọn **critical smoke ở PR**, tests nặng hơn ở merge/nightly, nhưng các màn **checkout, auth, offline data loss** có thể cần targeted hard gate trước release dù chi phí cao.

### 18.2. Metric và threshold nên do sản phẩm định nghĩa

Ví dụ một **performance budget giả định cho nhóm**:

```text
Scenario: Android cold home launch
Device: low-end reference phone A
Metric: Macrobenchmark p95 startup time
Illustrative budget: <= 900 ms

Scenario: Receipt list scroll 120 Hz
Metric: OS frame missed-deadline rate + p95 frame duration
Budget: calibrated from stable baseline + UX acceptance

Scenario: Camera open/capture/close ×10
Metric: peak/native memory + post-close retained state
Budget: device-tier specific; no monotonic growth

Scenario: Offline Save
Metric: time to local PENDING feedback
Functional invariant: durable outbox and correct account identity
```

**900 ms là target của bài toán**, không phải chuẩn Google/Apple. Trước khi áp dụng threshold:

1. Thu phân phối baseline ổn định trên target devices.
2. Kiểm biến động run-to-run, OS, build và thermal.
3. Chọn threshold có khả năng bắt regression thật nhưng không spam false positives.
4. Có người review và version target theo device tier/use case.
5. Ràng buộc với **functional hard gates**, không hy sinh correctness để đạt budget.

### 18.3. Một regression có thể chỉ nằm ở tail

```text
Build A:
    p50 = 22 ms
    p95 = 60 ms
    p99 = 250 ms

Build B:
    p50 = 18 ms
    p95 = 55 ms
    p99 = 600 ms
```

Build B **nhanh hơn ở p50/p95** nhưng tail p99 tệ hơn rõ. Nếu đó là một màn thanh toán/dữ liệu quan trọng, những lần chậm hiếm vẫn có thể làm người dùng tap lại hoặc tạo duplicate intent. Phải xem **hitch bursts, network/DB/retry traces và sample size** thay vì tuyên bố mọi mặt đã tốt hơn.

### 18.4. Phân biệt performance regression và tool drift

Khi CI báo p95 tăng:

- **Device/OS mới?** Thermal governor, renderer hoặc platform update có thể thay behavior.
- **Test workload đổi?** Fixture tăng data count, remote assets mới?
- **App build mode khác?** R8, Swift optimizations, Baseline Profiles?
- **Tools đổi version?** Sampling frequency, test instrumentation?
- **Cùng cohort production cũng xấu đi?** Hỗ trợ giả thuyết bug thật.
- **Tính đúng thay đổi?** App có thể bỏ validation/persistence nên nhanh giả.

Không auto-update performance baseline khi có regression chưa được hiểu. Với drift thuần hạ tầng, tạo **profile migration** có review và đo lại trên baseline/candidate trong cùng môi trường.

### 18.5. Gắn performance với crash/ANR, pin và số phiếu đồng bộ

Một dashboard vận hành có thể cùng xem:

- Android vitals crash/user-perceived ANR theo definitions của nguồn.
- iOS hangs/crash/jetsam diagnostics khi có.
- Time-to-interactive, p95 screen loading và time-to-local-save.
- Frame tail/hitches trên selected devices.
- Peak memory và OOM/jetsam events theo OS.
- Energy/network usage hoặc proxy vận hành **có giải thích giới hạn**.
- Outbox pending age, retry count, duplicate operation incidents.

Chỉ tối ưu startup mà làm outbox age tăng hàng giờ là regression nghiệp vụ. Chỉ tăng throughput bằng background wakes liên tục có thể hại pin. Giám sát cần **multiple objectives**, phân theo app version, OS/device tier, feature flags và users/sessions theo policy.

### 18.6. Trách nhiệm của từng vai trò

| Vai trò | Quyền và trách nhiệm |
|---|---|
| Android engineer | Macrobenchmark/Profiler/Perfetto, device profiles, ANR triage |
| iOS engineer | Instruments/Signposts, MainActor and memory lifecycle |
| QA/performance engineer | Workload fixtures, statistical methodology, benchmark reliability |
| Design/accessibility | Frame smoothness, dynamic text/readability, UI contract |
| Backend engineer | API latency, idempotency, payload/batching/trace correlation |
| SRE/release owner | Canary cohorts, alerting, rollback/hotfix, release metrics |
| Security/privacy | Trace artifact access, PII redaction, data retention |

Điều tra performance thường **xuyên nhiều tầng**; không giao toàn bộ “màn chậm” cho UI engineer khi dữ liệu cho thấy backend latency là critical path.

## 19. Checklist triển khai và xác minh

### 19.1. Khả năng tái lập phép đo

1. [ ] Có test scenario, mục tiêu người dùng và failure mode rõ.
2. [ ] Có workload fixture synthetic ổn định, không chứa PII.
3. [ ] App build number/source commit và build type đã ghi.
4. [ ] Thiết bị, OS, refresh rate, memory tier được ghi.
5. [ ] Cấu hình release-like/profileability và symbols xác nhận.
6. [ ] Cold/warm/hot state được định nghĩa theo harness.
7. [ ] Cache/network/permissions/account state cố định.
8. [ ] Low-power/thermal/background load được kiểm hoặc ghi.
9. [ ] Warm-up và số lần đo được nêu, không cherry-pick best run.
10. [ ] Đã kiểm profiling/instrumentation overhead.

### 19.2. Android CPU, tracing và rendering

11. [ ] CPU sampling được dùng cho hotspots, không nhầm wall-clock.
12. [ ] Method tracing chỉ dùng khi overhead có thể kiểm soát.
13. [ ] Perfetto/System Trace có categories phù hợp và capture ngắn.
14. [ ] Main thread blocked/waiting có owner graph/timeline.
15. [ ] Không gắn nhãn ANR nếu chỉ thấy main Looper waiting idle.
16. [ ] `Trace.beginSection/endSection` cân đối qua `try/finally`.
17. [ ] Sync trace section không bị kéo qua coroutine suspension sai thread.
18. [ ] Async operations dùng flow/correlation ID an toàn.
19. [ ] Frame Timeline/jank metrics lấy theo refresh/OS definitions.
20. [ ] Có p50/p95/p99 hoặc tail metric theo bài toán.
21. [ ] Compose recomposition được liên hệ với actual frame cost.
22. [ ] Camera/SurfaceView/GPU activity được đo ở renderer phù hợp.
23. [ ] Macrobenchmark startup có benchmark module/target đúng.
24. [ ] Startup TTID không bị đánh đồng time-to-interactive.
25. [ ] Baseline Profiles/compilation mode được version và kiểm chứng.

### 19.3. Android memory, network và background

26. [ ] Java heap/native/graphics/PSS/RSS được hiểu đúng.
27. [ ] Không cộng double-counted memory categories.
28. [ ] Memory leak được xác minh qua nhiều lifecycle cycles/retention.
29. [ ] Allocation churn và GC được correlate với frame jank.
30. [ ] Images được downsample phù hợp với display size.
31. [ ] Android network traces không chứa auth tokens/payloads nhạy cảm.
32. [ ] WorkManager retry/batching bảo vệ operation/account identity.
33. [ ] Tác vụ nền được đo theo OS policy/eventual completion.
34. [ ] Camera/location listeners/resources cleanup đúng lifecycle.
35. [ ] Perfetto/bugreport artifacts có access control/retention.

### 19.4. iOS Instruments, memory và signposts

36. [ ] Time Profiler dùng đúng khoảng tương tác; phân biệt CPU/wait.
37. [ ] Hangs/Time Profiler đo MainActor/main-thread responsiveness.
38. [ ] SwiftUI/UIKit rendering cost được gắn với frame hitches thực.
39. [ ] Animation Hitches/Core Animation/graphics tools được chọn theo giả thuyết.
40. [ ] Allocations cumulative khác retained/peak footprint được hiểu rõ.
41. [ ] Leaks/Memory Graph kiểm closure/observer/Task ownership.
42. [ ] VM Tracker/native/GPU/pixel buffers được kiểm khi app dùng camera.
43. [ ] ImageIO thumbnails có size/orientation/quality phù hợp.
44. [ ] OSSignposter intervals có tên ổn định, đóng đúng, không PII.
45. [ ] Cross-await spans được diễn giải wall-clock, không đồng nhất CPU.
46. [ ] Launch đo first usable frame, không chỉ skeleton.
47. [ ] Background URLSession/BGTaskScheduler không có exact timing assumption.
48. [ ] MetricKit/OS diagnostics dùng bổ sung đúng collection cadence.

### 19.5. Benchmark, CI và release

49. [ ] Mỗi metric có đơn vị, mẫu số và percentile definition.
50. [ ] Baseline/candidate được đo trên same device/fixture/build mode.
51. [ ] Có kiểm sample size, run-to-run variance và outliers.
52. [ ] Các benchmarks quan trọng có real-device validation.
53. [ ] Có performance budget per device tier/use case nếu cần.
54. [ ] Không dùng một metric duy nhất làm bằng chứng mọi mục tiêu đạt.
55. [ ] Sau tối ưu, unit/integration/data correctness tests vẫn xanh.
56. [ ] Offline outbox, authentication và permission invariants không bị thay đổi.
57. [ ] Tail frame/hang/memory regressions có owner và triage policy.
58. [ ] Performance benchmark artifacts và traces liên kết source commit.
59. [ ] Toolchain/OS profile migration có audit và review.
60. [ ] Heavy tracing được tắt khi đo final release-like latency.
61. [ ] Canary/prod metrics có device/OS/build cohort segmentation.
62. [ ] Có kế hoạch rollback/hotfix khi performance release gây ANR/hang/data loss.
63. [ ] Trace artifacts được sanitize; không chứa PII, secrets, camera images thật.
64. [ ] Kết luận gắn scenario, thay đổi code, evidence trước/sau và trade-offs.

## 20. Tài liệu chính thức và công cụ tham khảo

Các tài liệu dưới đây là nơi tra cứu chi tiết **API/configuration tương ứng phiên bản IDE/OS/package đang dùng**. Một số lựa chọn profiling template, AndroidX benchmark metrics, Instruments instruments, signpost APIs và đường dẫn menu thay đổi theo toolchain. **Không xem ví dụ trong bài là lệnh đã chạy hoặc API được kiểm biên dịch trên chính project của người học.**

| Nền tảng/chủ đề | Tài liệu cần đối chiếu |
|---|---|
| Android Studio Profiler | [Android Developers — Profile your app performance](https://developer.android.com/studio/profile) |
| Android CPU profiling | [Android Developers — CPU profiler](https://developer.android.com/studio/profile/cpu-profiler) |
| Android Memory Profiler | [Android Developers — Memory profiler](https://developer.android.com/studio/profile/memory-profiler) |
| Android system tracing | [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing) |
| Android frame rendering | [Android Developers — Slow rendering](https://developer.android.com/topic/performance/vitals/render) |
| Android performance benchmarks | [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) |
| Android Baseline Profiles | [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview) |
| AndroidX JankStats | [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats) |
| Android trace sections API | [Android API — Trace](https://developer.android.com/reference/android/os/Trace) |
| Perfetto | [Perfetto documentation](https://perfetto.dev/docs/) |
| Apple profiling workflow | [Apple — Instruments](https://developer.apple.com/documentation/xcode/instruments) |
| Apple responsiveness | [Apple — Analyzing responsiveness issues in your app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-app) |
| Apple Signposts | [Apple — OSSignposter](https://developer.apple.com/documentation/os/ossignposter) |
| Apple performance testing | [Apple — XCTest](https://developer.apple.com/documentation/xctest) |
| Apple OS diagnostics | [Apple — MetricKit](https://developer.apple.com/documentation/metrickit) |
| Apple image downsampling | [Apple — Image I/O](https://developer.apple.com/documentation/imageio) |
| Apple UIKit/SwiftUI rendering | [Apple — SwiftUI](https://developer.apple.com/documentation/swiftui) |
| Apple background execution | [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) |
| Swift concurrency behavior | [The Swift Programming Language — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) |

**Cảnh báo phiên bản:** Android Studio UI/tên profiler, AndroidX Macrobenchmark instrumentation/setup, API reportFullyDrawn/Frame Timeline, Xcode Instruments templates, `OSSignposter` support, Swift strict concurrency và MetricKit payloads không đồng nhất ở mọi OS/SDK. Khi cần thực thi, đối chiếu **official docs của bản đang dùng**, chạy sample project rồi mới đưa vào CI. Các giá trị 900 ms, 10 iterations, 5 warm-ups và các ngưỡng bài tập đều là dữ kiện minh họa.

## 21. Kết luận

**Android Profiler, Perfetto tracing và Apple Instruments** là ba nhóm công cụ bổ sung nhau để hiểu hiệu năng ứng dụng. CPU sampling giúp phát hiện **CPU hotspots**; system traces, Hangs và frame tools giải thích **blocked threads, scheduling, UI frame deadlines và GPU pipeline**; Memory Profiler, Allocations, Leaks và VM Tracker giúp phân biệt **cấp phát tạm thời, retained objects, peak native/GPU footprint và memory pressure**. Android Macrobenchmark, XCT performance tests, OS signposts và telemetry production giúp chuyển điều tra thủ công thành quy trình có thể lặp và theo dõi sau phát hành.

Phép đo chỉ có giá trị khi **build, thiết bị, OS, fixture, refresh rate, cache, nhiệt độ, vòng đời và phương pháp thống kê** được ghi rõ. Nên đo **time-to-useful/interactive** chứ không chỉ splash screen; đo **time-to-local-feedback** chứ không nhầm với server ACK; dùng **p95/p99** để không bỏ những lần người dùng thấy giật hoặc treo. Sau khi sửa, phải kiểm tra lại **data integrity, account scope, offline outbox, cancellation, privacy và battery cost**, không chỉ một biểu đồ CPU đẹp hơn.

**Điểm cần nhớ:** **Hãy profile trước khi tối ưu; đọc đúng loại thời gian và tài nguyên; chứng minh cải thiện bằng thử nghiệm có thể so sánh; và không bao giờ đánh đổi tính đúng/bảo mật để lấy tốc độ.** Một dấu vết tốt không chỉ chỉ ra đoạn code chậm, mà còn giải thích tại sao người dùng chờ, sửa gì trên critical path và cách ngăn regression ở release tiếp theo.










