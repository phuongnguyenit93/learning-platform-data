# Đánh giá hiệu năng trên thiết bị yếu và mạng hạn chế

> **Chương:** Hiệu năng và tài nguyên  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; biết cân nhắc giải pháp đa nền tảng.  
> **Trọng tâm:** Xây dựng phép đo **tái hiện được** trên thiết bị có CPU/RAM/bộ nhớ/khả năng tản nhiệt hạn chế và kết nối có băng thông thấp, độ trễ cao, dao động hoặc mất mạng. Phân tích startup, frame rendering, phản hồi nhập liệu, memory, năng lượng, transfer, cache, timeout, offline và đồng bộ; không đánh đồng phép đo trong emulator với khả năng chạy thật của thiết bị yếu.  
> **Giới hạn:** Code, bảng số liệu và ngưỡng trong bài là **fixture minh họa**. Không có benchmark, trace, chạy Android Studio, Instruments, thiết bị hay test backend nào được thực hiện trong quá trình soạn. Các API, UI công cụ và chế độ network emulation phải kiểm lại với OS/SDK/toolchain của dự án; STEP 6 mới là vòng QA học thuật.

**Tình huống mở đầu — FieldNotes:** Kỹ thuật viên dùng điện thoại Android RAM thấp để xem danh sách biên bản, chụp ảnh và lưu nháp ở vùng chỉ có 3G hoặc tín hiệu chập chờn. Trên Wi-Fi văn phòng, màn hình mở rất nhanh; ngoài hiện trường, danh sách trống lâu, tải ảnh chiếm hàng chục giây và nút **“Gửi biên bản”** làm app tưởng treo. Trên iPhone cũ, app không crash nhưng cuộn danh sách giật và máy nóng rõ sau vài lần mở camera. Nếu nhóm chỉ kiểm thử trên máy phát triển mạnh với mạng ổn định, **không có bằng chứng** rằng các thao tác cốt lõi vẫn dùng được trên thiết bị mục tiêu.

Hiệu năng là trải nghiệm đầu cuối: một app có thời gian CPU thấp vẫn có thể chậm vì DNS, TLS, RTT hoặc payload; một API nhanh vẫn có thể tạo UI giật vì decode ảnh trên main thread; một upload thành công vẫn có thể làm mất pin do retry thiếu giới hạn. Mục tiêu không phải “tối ưu mọi thứ”, mà là **chọn chỉ số phản ánh mục đích người dùng, đo bằng môi trường xác định, khoanh nguyên nhân, sửa có kiểm chứng và giữ đúng dữ liệu/quyền**.

## Mục tiêu học tập

Người học hoàn thành bài có thể:

1. Xác định một **hồ sơ thiết bị yếu** theo CPU, RAM khả dụng, storage, OS, nhiệt độ, pin, màn hình và workload thay vì chỉ theo tên/model máy.
2. Phân biệt **latency, throughput, RTT, jitter, packet loss, timeout, offline, captive portal** và ảnh hưởng của từng biến lên request/UI.
3. Thiết lập mục tiêu đo theo **startup, time-to-content, input latency, frame/jank, memory/native buffers, energy/thermal và đồng bộ thành công**, với SLO có chủ thể và điều kiện.
4. Xây quy trình benchmark **cold/warm/hot start, warm-up, nhiều lần chạy, percentile, confidence, release build và kiểm soát nhiễu**.
5. Dùng Android **Macrobenchmark, Perfetto/System Trace, CPU/Memory Profiler, FrameTimeline/JankStats** và công cụ iOS **Instruments, signposts, XCTest metrics, MetricKit**, phân biệt kết quả trực tiếp với tổng hợp trễ.
6. Thiết kế **request/payload, phân trang, ảnh thumbnail, HTTP caching, compression, local database và outbox** phù hợp mạng hạn chế.
7. Áp dụng **timeout, retry có backoff/jitter, idempotency, conflict resolution và xử lý chuyển tài khoản** mà không nhân upload hay phá dữ liệu offline.
8. Kiểm soát ảnh hưởng của **background restrictions, battery saver, thermal throttling, low-memory eviction** trên hai hệ điều hành.
9. Tạo **kịch bản kiểm thử có điều khiển** và phân biệt network proxy/emulator, backend fake, packet shaping và hành vi thật trên thiết bị.
10. Thực hành với bộ dữ liệu FieldNotes, tính các cận thời gian truyền lý tưởng, xác định bottleneck, lập ma trận kiểm thử và báo cáo rõ PASS/FAIL/NOT RUN.

## 1. “Thiết bị yếu” và “mạng chậm” là các điều kiện, không phải nhãn mơ hồ

### 1.1. Cần mô tả khả năng và giới hạn thực

Một máy giá thấp chạy mới có thể mạnh hơn điện thoại cao cấp từ nhiều năm trước. “iPhone cũ” hay “Android 2 GB RAM” chưa cho biết chính xác tốc độ mã hóa, bộ nhớ dành cho app, storage I/O hoặc thermal throttling. Ghi rõ:

| Nhóm | Trường cần ghi | Vì sao quan trọng |
| --- | --- | --- |
| Thiết bị | Model, SoC, kiến trúc CPU/GPU, RAM tổng và RAM khả dụng nếu quan sát được. | CPU/GPU và cạnh tranh bộ nhớ ảnh hưởng frame, decode, GC. |
| Hệ thống | OS/API level, bản vá, chế độ 32/64-bit, giới hạn process nếu có. | Thay scheduler, sandbox, permission, background policy. |
| Lưu trữ | Loại storage, mức dung lượng trống, dữ liệu/cache trong app. | Room/SQLite WAL, photo write và migration có thể chậm. |
| Hiển thị | Độ phân giải, density, refresh rate, font scale, window size. | Budget frame và vùng layout khác nhau. |
| Năng lượng | Battery saver, charging, nhiệt, background/foreground. | CPU clocks và network scheduling thay đổi. |
| Mạng | Technology, down/up throughput, RTT, jitter, loss, DNS/TLS, captive portal. | Xác định request bound bởi byte, round trip hay failure. |
| Workload | Cỡ DB, số rows, số ảnh, concurrent syncs, trạng thái cache. | Một màn hình mới cài khác app đã dùng 6 tháng. |

Thông tin không được OS cung cấp chính xác (như CPU frequency thực) thì báo **không đo được**, không tự bịa theo spec.

### 1.2. Yếu tố “thiết bị yếu” không thể chỉ giả lập bằng giảm RAM

Emulator/simulator chạy trên máy phát triển có thể có **CPU, disk, GPU và nhiệt** khác rất xa thiết bị thật, kể cả khi cấu hình thông số RAM tương tự. Cần hai tầng:

- **Kiểm thử logic có điều khiển:** giảm kích thước window, payload, giả lập mạng, data set lớn; chạy nhanh trong CI.
- **Kiểm thử mục tiêu trên phần cứng thật:** lặp workload với pin/nhiệt, decode ảnh, camera, bộ nhớ và storage I/O.

**Emulator là công cụ tái hiện điều kiện, không chứng nhận thiết bị yếu.**

### 1.3. Mạng hạn chế có nhiều trục độc lập

~~~text
Low throughput:         transfer bytes takes longer.
High RTT:                each sequential round trip is expensive.
High jitter:             response timing varies unpredictably.
Packet loss:            retransmissions and timeouts possible.
DNS/TLS delay:           connection establishment is expensive.
Offline:                 remote service unreachable.
Captive portal:          network appears connected but app API not usable.
Server 429/503:          transport may work, service declines request.
Metered/roaming:         cost and OS/user policy affect transfer decisions.
~~~

Một test “chậm 2 giây mỗi request” không mô phỏng cùng hành vi với 400 kbit/s băng thông, 450 ms RTT và 2% packet loss. Chúng có **bottleneck khác nhau**.

### 1.4. Đừng lấy thông báo “có mạng” làm bằng chứng API khả dụng

Trên Android, callback về `NetworkCapabilities` và validation của OS hữu ích, nhưng trạng thái kết nối **không đảm bảo** backend, credential, DNS hoặc proxy cụ thể đang truy cập được. Trên iOS, `NWPathMonitor` mô tả network path, không chứng nhận một host trả 200. Thiết kế giao diện dựa **request result** và phân biệt offline/auth/server error; tránh disable mọi action chỉ vì monitor báo tạm mất mạng.

### 1.5. Điều kiện biên phải được xác định ngay từ đầu

Một phiên đo lường có thể bắt đầu với cache nóng, hoặc cold app start; có thể đang charging hay battery saver; có thể preload ảnh khi màn hình chưa mở. Ghi lại các yếu tố đó trước khi so sánh phiên bản, nếu không một bản “tối ưu 40%” có thể chỉ là khác cache, nhiệt hoặc network.

### 1.6. User journey quan trọng hơn điểm số tổng hợp

FieldNotes có các tác vụ:

1. Mở app và nhìn thấy danh sách biên bản đã lưu.
2. Mở biên bản R-101 và xem nội dung dù đang offline.
3. Gõ mô tả, chụp và lưu ảnh nháp.
4. Xếp yêu cầu đồng bộ vào outbox.
5. Đồng bộ có xác nhận server khi mạng phục hồi.

Mỗi tác vụ có **độ ưu tiên và tiêu chí trải nghiệm** khác nhau; một benchmark scroll chỉ đo một phần.

## 2. Đặt performance budget và service-level objectives đúng mục tiêu

### 2.1. Performance budget không phải một số “nhanh” chung

Ví dụ các mục tiêu **giả định để thiết kế test**, không phải ngưỡng Android/Apple bắt buộc:

| Tác vụ | Metric | Ngưỡng ví dụ | Điều kiện đo |
| --- | --- | --- | --- |
| Cold start đến danh sách có dữ liệu cục bộ | P95 time-to-meaningful-content | Không quá 2,5 s | Thiết bị mục tiêu, local DB đã seed, mạng offline. |
| Chạm biên bản đã cache → thấy detail | P95 input-to-content latency | Không quá 700 ms | Không fetch mạng bắt buộc, cache có dữ liệu. |
| Cuộn 100 rows sau warm-up | Janky frames ratio / frame timeline | Trong budget dự án | Refresh rate và trace được ghi, không suy mỗi frame >16ms. |
| Nhấn Lưu nháp → transaction local hoàn thành | P95 durable-local-save latency | Không quá 1,0 s | Dữ liệu+ảnh fixture, gần đầy bộ nhớ được test riêng. |
| Phản hồi khi mạng rất chậm | Time to feedback | Không quá 300 ms | Chỉ yêu cầu hiện `Đang gửi`, **không** đòi server ACK trong 300 ms. |
| Upload attachment khi uplink hạn chế | Success/timeout/retry | Theo bandwidth và chính sách | Không hứa upload nhiều MB xong sau vài giây. |
| Offline work | Data loss count | 0 trong các kịch bản kiểm | Cần integration+storage evidence, không chỉ UI toast. |

SLO luôn cần **công việc, cấu hình, cách thu thập và mẫu thống kê**. Nếu đo cỡ ảnh khác, không gọi cùng SLO.

### 2.2. Phân biệt tốc độ UI với độ bền dữ liệu

~~~text
Tap Save
  -> immediate visual acknowledgement: "Đang lưu" (fast UI)
  -> local DB transaction succeeds: "Đã lưu trên thiết bị"
  -> outbox queued: "Chờ đồng bộ"
  -> server commit + verified receipt: "Đã đồng bộ"
~~~

**UI phản hồi nhanh không đồng nghĩa đã lưu bền**, và local saved không đồng nghĩa remote ACK. Việc phân biệt các mốc vừa đúng nghiệp vụ vừa làm phép đo minh bạch.

### 2.3. Startup có nhiều định nghĩa

- **Process/cold startup:** app process chưa chạy; bao gồm khởi tạo process/app.
- **Warm/hot startup:** app/process/activity/scene còn ở những trạng thái khác; thời gian khác cold.
- **TTID:** time to initial display theo công cụ nền tảng, không nhất thiết đã có nội dung hữu ích.
- **TTFD:** time to full display chỉ có ý nghĩa nếu app đánh dấu UI đã hoàn tất hiển thị theo API/công cụ.
- **Time to meaningful content (TTMC):** mốc nghiệp vụ do nhóm định nghĩa, ví dụ list cached thực sự xuất hiện.

Không kết luận app “có nội dung sau 500 ms” chỉ vì splash/loading placeholder render; **phải ghi marker đúng phần nội dung**.

### 2.4. Độ mượt phải tôn trọng refresh rate

Ở 60 Hz, khoảng thời gian giữa hai chu kỳ là khoảng **16,67 ms**; ở 90 Hz là **11,11 ms**; ở 120 Hz là **8,33 ms**. Đây là khoảng chu kỳ lý thuyết **không phải toàn bộ ngân sách CPU app** vì composition, rendering, GPU, scheduler và hệ thống cùng tham gia. Dùng **frame timeline/deadline và actual device refresh rate**, không đặt mọi frame trên 16 ms thành jank trên tất cả màn hình.

### 2.5. Percentile phản ánh tail latency

Average có thể đẹp dù 1/20 lần rất tệ. Nên ghi **median (P50), P90/P95**, max và số mẫu. Với 20 mẫu sắp tăng và nearest-rank convention:

~~~text
Pp index (1-based) = ceil(p × n), with p in [0,1].
For n=20:
P50 = sorted value at index 10.
P90 = sorted value at index 18.
P95 = sorted value at index 19.
~~~

**Phải công bố percentile convention**: công cụ thống kê có thể nội suy khác nearest-rank. P95 từ 20 mẫu rất thiếu ổn định; dùng để học cách đọc, không suy chắc production population.

### 2.6. Quy đổi đơn vị không được sai

- **kbit/s** thường là kilobit/giây; **kB/s** là kilobyte/giây, khác **8 lần** nếu dùng đơn vị thập phân.
- **MB** thập phân = 1.000.000 byte; **MiB** nhị phân = 1.048.576 byte.
- **ms** = mili giây; **s** = giây.
- **RTT** không phải thời gian truyền cả payload.

Một “tải 3 MB trong 6 giây qua 400 kbit/s” có thể là phép tính sai, ngay cả trước khi xét TCP/TLS/packet loss.

### 2.7. Energy và thermal cũng là KPI

Thời gian hoàn thành nhanh chưa đủ nếu gây nóng máy, tụt pin hoặc bị OS hạn chế tác vụ nền. Ghi thermal state/trend, CPU usage, wakeups, radio transfers và battery/energy metrics theo công cụ có sẵn, đồng thời **tránh khẳng định một con số mAh chính xác từ một lần thử**. Pin bị ảnh hưởng bởi màn hình, nhiệt, sóng, tuổi pin và workload nền.

## 3. Thiết kế benchmark tái hiện được và thống kê trung thực

### 3.1. Chia nhóm cold/warm/cache

Một quy trình:

~~~text
Choose exact app build and target device.
Reset fixture (not arbitrary user data).
Cold start run(s) -> capture startup trace.
Warm up image/font/database caches as documented.
Run repeated identical action cycles -> capture timings.
Separate cold-cache from warm-cache results.
Repeat after controlled thermal/rest period.
Compare same scenario before/after code change.
~~~

**Không gộp cold start và warm startup vào cùng một median**. Nếu test network, quy định có reset DNS/TLS/server cache hay không.

### 3.2. Hạn chế nhiễu

Ghi các biến:

- Debug/release, optimization flags, profileable/benchmarkable configuration.
- Android/iOS version, refresh rate, animations, locale và accessibility settings.
- Pin/charging, thermal conditions, CPU throttling và background apps.
- Wi-Fi/cellular routing, DNS, proxy, server location và backend load.
- Cache state, database row count và ảnh decoded/un-decoded.
- Benchmark tool version và sampling interval.

Nếu công cụ đo gây overhead, **nêu loại phép đo**; không so trực tiếp một trace debug-instrumented với release uninstrumented.

### 3.3. Baseline, control và thí nghiệm A/B

Một thay đổi như thêm thumbnail thường có hiệu quả nhờ giảm bytes chứ không chỉ nhờ code. Thiết kế:

~~~text
Baseline B0: full-image 3 MB, current image decoding path.
Variant V1: thumbnail 300 kB, same device and test route.
Network profile: same downstream cap, RTT and loss.
Metrics: transfer bytes, time-to-first-preview, memory peak, CPU decode.
Control: same photo semantics, resolution requirements, CDN cache state.
~~~

Không so B0 trên Wi-Fi với V1 trên emulator throttled khác điều kiện.

### 3.4. Tối thiểu phải có “sample count”

Với đo startup/scroll hoặc RTT, ghi N, median, P95, outliers và nhiệt. Không tự loại mẫu “xấu” vì làm P95 vượt mục tiêu; chỉ loại khi có **nguyên nhân ngoại lai được ghi trước** (ví dụ cuộc gọi đến, profiler crash) và công bố số mẫu đã loại.

### 3.5. Dùng synthetic fixtures ổn định

Một app có 0 reports khác app có 10.000 rows + 200 thumbnails. Thiết kế số lượng dữ liệu:

~~~text
Small: 20 reports, 0 pending uploads.
Medium: 500 reports, 10 pending uploads.
Large: 5,000 reports, 100 pending uploads.
~~~

Các giá trị là **fixture thiết kế**; backend và DB test phải seed đúng. Test độ lớn không tạo dữ liệu người thật hay đồng bộ vào production.

### 3.6. Mọi số cần gắn nguồn đo

Một báo cáo tốt có thể chứa:

~~~text
Metric: Tap-to-local-saved duration
Start marker: Save button intent dispatched
End marker: transaction commit acknowledged
Platform: Android device X, API Y
Build: release-like benchmarkable, commit hash
State: local database seeded with 500 records
Network: offline
Sample count: 30 valid runs
Median: [observed number]
P95: [observed number and method]
Trace: [redacted local evidence]
~~~

Đừng điền số đo giả vào `observed`. Tại bài học này, ví dụ số chỉ để **tính toán lý thuyết** hoặc luyện đọc dữ liệu.

### 3.7. Tránh vanity metrics

Thời gian HTTP response P50 thấp không chứng minh người dùng nhìn thấy danh sách nhanh nếu cần thêm 5 requests, parse JSON, truy vấn DB và layout. Theo dõi **critical path** và **tail latency** của user journey, kèm tổng bytes và số round trips.

### 3.8. Mẫu nhỏ và độ tin cậy

P95 từ 20 runs có thể đổi mạnh nếu thêm một outlier; công cụ có thể report confidence interval hoặc multiple sessions. Trong quyết định phát hành, ưu tiên **nhiều lần lặp trên nhiều máy thuộc target cohort**, phương pháp percentiles nhất quán, và so sánh phân phối/tail, không tuyên bố cải thiện 3% khi sai số lớn hơn chênh lệch.

### 3.9. Khi benchmark thất bại, thu trace đúng lúc

Nếu chỉ 2/50 startup vượt 5 giây, dùng tracing/sampling để biết có cold disk read, CPU scheduling, GC, content provider hoặc backend path. Không đo CPU suốt 1 giờ rồi chỉ nhìn average: cần ghép **trace times** với **user-level marker** và phân biệt launch process với load remote data.

### 3.10. Đơn vị hoàn thành là “hành trình”, không phải màn hình đẹp

Trong FieldNotes, kết quả của test mở biên bản nên gồm **đã hiển thị dữ liệu hợp lệ, ảnh preview có khi cần, nút Save đáp ứng và trạng thái sync đúng**, không chỉ một screenshot có skeleton loading. Nếu test thay bằng fixture rỗng, ghi đó là empty-state test khác.

## 4. Android: cold start, Macrobenchmark, Baseline Profile và trace

### 4.1. Startup trên Android có nhiều pha

~~~text
User launches app
  -> process creation / runtime and class loading
  -> Application and providers startup
  -> Activity creation and first traversal/draw
  -> local DB query / restored navigation state
  -> meaningful list content visible
  -> optional remote refresh/asset loading
~~~

Phần cuối có thể tách khỏi critical path: nếu list offline đã có, đừng bắt UI chờ server 5 giây mới render. Tuy nhiên **đừng đánh dấu fully drawn quá sớm** chỉ để điểm TTID đẹp.

### 4.2. Android Macrobenchmark đo ngoài process được benchmark

Jetpack Macrobenchmark (AndroidX Benchmark) được dùng cho các kịch bản startup, scroll, thao tác lớn trên app target; bản benchmark thường phải **tách module/test process** và chạy target build đáp ứng điều kiện profileable/benchmark. API/version và Gradle cấu hình cần kiểm trên tài liệu AndroidX hiện hành.

~~~kotlin
// Illustrative AndroidX Macrobenchmark test method.
@LargeTest
@RunWith(AndroidJUnit4::class)
class FieldNotesStartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStart() = benchmarkRule.measureRepeated(
        packageName = "com.example.fieldnotes",
        metrics = listOf(StartupTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.COLD,
        setupBlock = {
            // Seed app state through an isolated test fixture.
        }
    ) {
        startActivityAndWait()
    }
}
~~~

**Chưa chạy/build**: imports, namespace, target APK, device, test fixture, build type/profileable và metric support chưa được cấu hình. `startActivityAndWait()` không tự chứng minh report rows đã render; với **TTMC**, cần marker/đồng bộ có kiểm soát phù hợp.

### 4.3. P50/P95 từ benchmark phải đọc đúng điều kiện

Macrobenchmark báo distribution qua iterations tùy metric/version. Nếu chỉ 10 iterations, tail percentile rất kém ổn định. Không so một cold start trên low-end device với hot startup trên máy mạnh. Chạy theo **đúng target cohort** và tách app đã cài lâu/DB lớn khỏi fresh install.

### 4.4. Perfetto và System Trace tìm critical path

Android Studio System Trace/Perfetto có thể hiển thị CPU scheduling, threads, slices, binder, frame timeline và những markers hệ thống/app tùy cấu hình. Khi cold start chậm, phân biệt:

- Main thread đang làm CPU work/JSON parse/DB access.
- Main thread chờ lock/binder/disk I/O.
- CPU không được scheduler cấp đủ thời gian do load/thermal.
- GPU/render thread bận.
- Network result bị đợi trước khi dựng UI.

Không tối ưu “hàm Kotlin dài nhất trong code review” nếu trace cho thấy bottleneck khác.

### 4.5. Baseline Profile giúp hiệu năng thực thi

Android **Baseline Profiles** cung cấp profile hướng dẫn runtime compilation cho các đường thực thi thường dùng; có thể cải thiện startup/jank tùy app/thiết bị/OS. Nó **không** giảm payload 3 MB, thay thế phân trang hay chữa request RTT cao. Test trước/sau trên cùng thiết bị/profile state và kiểm profile thực sự được cài/sử dụng theo toolchain hiện hành.

### 4.6. Startup Profile và khối lượng Application

Startup Profile là một cơ chế riêng hỗ trợ tối ưu class/layout code theo toolchain; Baseline Profile và Startup Profile có mục tiêu khác nhau. Khi xem cold start, kiểm:

- Khởi tạo dependency graph có quá nhiều singleton không dùng ngay?
- Content providers/SDK analytics có block critical path?
- Database migration có chạy trên main thread không?
- Đọc file/lấy token có làm UI bị kẹt?
- Có load mọi thumbnail ngay khi app mở không?

**Lazy initialization** cần đúng ownership và bảo mật, không trì hoãn những kiểm tra bắt buộc như auth/session validation đến mức lộ dữ liệu.

### 4.7. Không chạy I/O nặng trên main thread

~~~kotlin
class ReportRepository(private val dao: ReportDao) {
    suspend fun loadCachedReports(): List<ReportEntity> =
        withContext(Dispatchers.IO) {
            dao.loadReports()
        }
}
~~~

Mẫu giả định `dao.loadReports()` là synchronous DAO method; nếu Room DAO đã `suspend` hoặc trả Flow, có thể không cần bọc `Dispatchers.IO` theo cách này. Mục tiêu là **không block main UI thread** và không tạo `GlobalScope` chỉ để né StrictMode.

### 4.8. Startup cần xử lý remote loading tách biệt

~~~text
Cold start with local data:
  render cached list, timestamp + sync status
  schedule bounded remote refresh

Cold start with no local data:
  render meaningful empty/loading shell quickly
  show clear failure/retry if server unavailable
  avoid claiming network rows already loaded
~~~

Đừng dùng skeleton vĩnh viễn làm “đã cải thiện startup”; đo **time-to-relevant-content** và time-to-feedback riêng.

### 4.9. Startup under account switch

Với user A logout, user B login, cached list A không được xuất hiện dưới B để tiết kiệm vài trăm ms. Repository query/cache cần scoped theo owner, UI marker chỉ ghi TTMC khi **đúng account** và dữ liệu được phép hiển thị. Tối ưu tốc độ không thể bỏ qua security boundary.

### 4.10. Hạn chế benchmark trong debug

Debug build/JDWP/instrumentation/logging có thể thay startup và jank; đo performance trên **release-like/profileable** phù hợp. Với lỗi chỉ tái hiện debug, ghi đó là debug incident; đừng dùng nó để suy universal production latency.

## 5. Android: frame rendering, Compose/Views và cuộn danh sách

### 5.1. UI giật là hiện tượng deadline bị lỡ

Trong 60 Hz, app và hệ thống có khoảng một chu kỳ 16,67 ms để chuẩn bị/phát frame; trên 120 Hz khoảng 8,33 ms. Chỉ số “janky frames” thường dùng platform frame timing/deadline hoặc benchmark metrics chứ không đơn thuần **mọi frame >16 ms trên mọi máy**. Những frame chậm thường gây:

- Vuốt danh sách không theo kịp ngón tay.
- Nhấn nút không hiển thị phản hồi tức thì.
- Chuyển tab/detail đứng hình ngắn.
- Bàn phím xuất hiện và form giật.
- Kéo ảnh/camera preview rớt frames.

**Không gọi 30 fps là lỗi tuyệt đối** trong một luồng preview thiết kế 30 fps; phải biết target và điều kiện UI.

### 5.2. Đo bằng FrameTimeline/JankStats thay vì đoán

Perfetto FrameTimeline và các UI rendering metrics cho biết deadlines, app/UI thread, RenderThread, GPU và các nguyên nhân được hỗ trợ theo Android version. **JankStats** hỗ trợ quan sát những frame chậm và trạng thái UI trong phạm vi API/version của thư viện. Đặt trạng thái như “List scrolling”, “Image decoding”, “Search open” vào trace/metrics theo contract, rồi so trước/sau.

Ví dụ trace:

~~~text
User fling list
  -> main thread constructs many new row models
  -> image decode work blocks UI thread
  -> RenderThread frame completion misses display deadline
  -> visible hitch
~~~

Chứng cứ là **frame và thread trace trùng thời điểm**, không phải vì “Compose vốn chậm hơn Views”.

### 5.3. Compose recomposition không tự là lỗi

Recomposition là cơ chế bình thường. Cần kiểm nó có:

- Rerun tính toán nặng/JSON parse mỗi frame không?
- Đọc một state toàn màn hình khiến mọi row phải update không?
- Dùng unstable keys làm mất item identity không?
- Tạo callback/network request ngoài side-effect APIs không?
- Decode ảnh với kích thước quá lớn ngay trong UI path không?

Tối ưu bằng **state hoisting có ranh giới, immutable snapshots hợp lý, keys ổn định, `remember` cho computation phù hợp và lazy lists**, nhưng hãy đo lại. Bọc mọi thứ bằng `remember` có thể **giữ dữ liệu/bitmap lâu hơn cần thiết**.

### 5.4. LazyColumn với stable keys

~~~kotlin
@Composable
fun ReportList(
    reports: List<ReportSummary>,
    onOpen: (String) -> Unit
) {
    LazyColumn {
        items(
            items = reports,
            key = { report -> report.id }
        ) { report ->
            ReportRow(
                title = report.title,
                onClick = { onOpen(report.id) }
            )
        }
    }
}
~~~

`ReportSummary` và `ReportRow` là placeholders, cần import LazyColumn/items phù hợp. **Key ổn định theo report ID** giúp identity/scroll state của item, nhưng không tự giải quyết thumbnail decode, network round trips hoặc dataset lớn nạp hết vào RAM. Kiểm fake data 20/500/5.000 rows để quan sát GC và jank; nếu dùng Paging 3, test paging boundary/error separately.

### 5.5. Paging không đồng nghĩa ít request hơn trong mọi trường hợp

Pagination tránh tải cả 5.000 reports, nhưng cũng có thể tạo nhiều round trips. Với RTT 450 ms, các pages quá nhỏ (ví dụ 1 row/page) tạo chi phí request rất lớn; với RAM thấp, pages quá lớn khiến parse/DB/render chậm. Chọn page size theo **bytes, rows, backend cost, scroll behavior và measured latency**; đo cả next-page load, prefetch và error retry.

### 5.6. Android Views, RecyclerView và layout work

Với RecyclerView, kiểm:

- Chỉ bind data cần thiết; không parse JSON trong `onBindViewHolder`.
- Stable IDs/diffing nếu semantics cho phép; không `notifyDataSetChanged` toàn bộ khi một row đổi.
- Self-sizing rows với large text không trigger relayout liên tục.
- Drawable/bitmap transformations được cache/downsample có giới hạn.
- Scroll listener không request API mỗi vài pixel mà không throttle.
- ViewHolder không giữ Activity trong static cache.

Thay một `LinearLayout` bằng `ConstraintLayout` không bảo đảm cải thiện; **measure/layout passes phải được đo**.

### 5.7. Image pipeline và decode

Ảnh JPEG 3 MB trên mạng khi giải mã có thể tạo pixel buffer lớn hơn rất nhiều: ví dụ một ảnh **3.000 × 2.000 pixel × 4 byte/pixel ≈ 24 MB** cho một RGBA buffer lý tưởng, chưa tính mipmaps/copies/caches/GPU. File size không phản ánh decoded memory. Cần:

- Server thumbnail phù hợp vùng hiển thị.
- Resize/downsample trước hoặc trong decode bằng image API/library.
- Không giữ full image và thumbnail cùng lúc vô hạn.
- Cache theo size/account, giới hạn bytes/entries.
- Prefetch vừa đủ, hủy prefetch ngoài viewport theo policy.
- Test scroll nhanh khi ảnh request hoàn thành lệch thứ tự.

**Đừng dùng `BitmapFactory.decodeFile` full-resolution trên main thread** của màn hình list.

### 5.8. State và side effects trong UI

Một Composable không được gọi network hoặc ghi DB chỉ vì recomposition:

~~~kotlin
@Composable
fun ReportScreen(reportId: String, vm: ReportViewModel) {
    LaunchedEffect(reportId) {
        vm.loadIfNeeded(reportId)
    }
    // Observe uiState with lifecycle-aware collection.
}
~~~

Minh họa thiếu imports và UI; `LaunchedEffect` có thể restart khi key đổi, repository/VM vẫn phải bảo vệ **late responses**. Test theme/font/window resize không tạo duplicate requests hoặc uploads; hiệu năng và tính đúng đắn cùng bị ảnh hưởng nếu side effect nhân lên.

### 5.9. UI latency trước network

Khi user nhấn Retry trên mạng chậm, nút phải chuyển sang trạng thái `Đang thử lại` nhanh, nhưng không **block main thread chờ HTTP**. Dùng VM state và coroutines với đúng dispatcher/lifecycle. Đo **tap-to-feedback** riêng với **tap-to-server-ACK**.

### 5.10. Instrumented scrolling test

~~~kotlin
// Illustrative AndroidX Macrobenchmark skeleton.
@Test
fun scrollList() = benchmarkRule.measureRepeated(
    packageName = "com.example.fieldnotes",
    metrics = listOf(FrameTimingMetric()),
    iterations = 10,
    setupBlock = {
        startActivityAndWait()
    }
) {
    val list = device.findObject(
        By.res("com.example.fieldnotes", "report_list")
    )
    list.fling(Direction.DOWN)
    device.waitForIdle()
}
~~~

Đây là **phương pháp minh họa chưa build**: phụ thuộc AndroidX Benchmark/UIAutomator version, `device`/imports, view resource id expose, data fixture và scrolling semantics. `FrameTimingMetric` đo frame-level stats của thao tác được hỗ trợ; cần chạy trên device mục tiêu, ổn định thermal, so trước/sau.

## 6. Android: RAM thấp, storage I/O, GC, OOM và process death

### 6.1. Low-memory không chỉ làm app crash

Thiết bị RAM hạn chế dễ:

- Giết process khi background để nhường bộ nhớ.
- GC thường xuyên nếu phân bổ lớn.
- Phải decode lại ảnh/snapshot khi quay lại.
- Cache bị eviction, dẫn đến refetch khi mạng yếu.
- Truy vấn DB nặng gây stalls.
- OOM khi mở camera/video và giữ bitmap list.

Một kịch bản đo phải kiểm **foreground interaction** lẫn **return after background/process death**; không kết luận app ổn vì UI không crash trong 3 lần launch.

### 6.2. Bộ nhớ managed, native và đồ họa

Android Java/Kotlin heap chỉ là một phần footprint; image decoder, JNI buffers, GPU textures, camera `ImageProxy`, mmap và file descriptors có thể nằm ở native/graphics. Dùng Android Studio Memory Profiler/Perfetto/counters phù hợp. Nếu class `ReportActivity` không leak nhưng native image memory tăng, không giả đã giải quyết bottleneck.

### 6.3. Cache có giới hạn phải cùng tồn tại với offline

Cache ảnh có thể được xóa khi memory pressure; **biên bản nháp chưa đồng bộ không được coi là cache có thể xóa**. Tách:

| Loại dữ liệu | Chính sách gợi ý |
| --- | --- |
| Image thumbnail tái tải được | LRU/size-bounded, eviction. |
| Full decoded bitmap | Không giữ vô hạn; release đúng lifecycle. |
| User draft chưa ACK | Durable DB/files, không tự xóa do memory trim. |
| Pending upload metadata | Outbox có transaction/operation ID. |
| Authentication/session | Secure storage/policy và account scope. |
| Transient UI state | Saveable/ViewModel theo lifecycle, không thay durable save. |

Nếu tối ưu RAM bằng cách xóa pending upload để “cache nhẹ”, đó là **mất dữ liệu**, không là thành công.

### 6.4. Kiểm tra load DB theo kích thước thật

Room/SQLite nên có index cho query chính (ví dụ `accountId`, `updatedAt`, `status`) theo access pattern thực. Tránh `SELECT *` toàn bộ 5.000 rows và hàng trăm blob ảnh mỗi lần mở list. Dùng projection/paging và kiểm `EXPLAIN QUERY PLAN` khi cần; **không tự tạo index cho mọi column** vì write/space overhead.

~~~sql
-- Illustrative index for account-scoped newest reports.
CREATE INDEX IF NOT EXISTS idx_report_owner_updated
ON report(account_id, updated_at DESC);

-- A list query should fetch summaries, not full photo blobs.
SELECT id, title, updated_at, sync_state
FROM report
WHERE account_id = ?
ORDER BY updated_at DESC
LIMIT ? OFFSET ?;
~~~

Schema giả định, cần đối chiếu Room entities và pagination/keyset policy. OFFSET cao có thể tốn chi phí; keyset pagination cần sort key ổn định nếu dataset lớn.

### 6.5. Storage gần đầy cần test

Khi còn rất ít dung lượng:

- SQLite transaction có thể fail (`SQLITE_FULL` hoặc lỗi I/O).
- Camera file ghi nửa chừng cần cleanup/recovery.
- DB WAL/checkpoint/migration có thể cần thêm không gian.
- Thumbnail cache có thể tranh dung lượng với drafts.
- App phải hiển thị “Không thể lưu trên thiết bị” đúng; không giả “Đã lưu”.

**Không cố làm đầy bộ nhớ người dùng thật** để test. Dùng dedicated device/simulator và fixture có thể reset, tuân chính sách OS storage.

### 6.6. Memory pressure và system callbacks

Android có `ComponentCallbacks2`/`onTrimMemory` và chính sách runtime theo API level để app có thể nhả caches không thiết yếu. **Không dựa callback sẽ luôn được gọi trước khi process kill**. Persist draft/outbox sớm; khi process được tạo lại, rehydrate đúng account và reconcile jobs.

### 6.7. Process death khác Activity recreation

`ActivityScenario.recreate()` thường mô phỏng configuration recreation, không tương đương low-memory OS process death. Test:

~~~text
T0: draft D-17 locally committed with opId OP-17.
T1: app backgrounded.
T2: OS kills app process during memory pressure.
T3: user reopens app offline.
Expected:
  durable draft still readable;
  pending outbox one entry;
  no duplicate OP-17;
  UI reconstructs without unauthorized account content.
~~~

Không trông chờ `onDestroy()` luôn chạy khi OS kill process; cần transaction/restore robust.

### 6.8. Giảm cấp chất lượng ảnh có kiểm soát

Khi thiết bị yếu:

- Dùng thumbnail vừa viewport thay vì full-size trên list.
- Hạn chế concurrent decodes/uploads theo đo đạc.
- Chọn kích thước camera capture phù hợp business requirement.
- Giữ ảnh gốc cần thiết cho bằng chứng, chỉ dùng compressed preview cho UI.
- Không tự hạ chất lượng ảnh nguồn nếu phá giá trị pháp lý/kỹ thuật.

Nhiều tác vụ đồng thời không tự nhanh hơn trên CPU/RAM yếu; có thể gây contention/GC và làm TTMC tệ hơn.

### 6.9. Debug leak khác giảm workload

Nếu memory tăng vì Activity/Fragment cũ bị listener giữ, cần sửa **ownership**. Nếu memory cao vì giữ 200 thumbnails đã decoded, cân nhắc bounded cache/downsampling. Đừng dùng “force GC” hoặc “restart app” làm chiến lược performance; nó che lỗi và tạo thêm cold starts.

### 6.10. Cần kiểm tính đúng cùng performance

Một tối ưu truy vấn không được bỏ account filter; một image cache không được hiển thị ảnh của user A dưới B; một outbox không được xóa dữ liệu chờ đồng bộ do memory pressure. Đo **latency và correctness** trong cùng test case.

## 7. Android: pin, thermal throttling, mạng nền và giới hạn OS

### 7.1. Nhiệt làm thay đổi kết quả cùng một benchmark

CPU/GPU có thể giảm xung khi nóng; kết quả vòng 1 và vòng 40 có thể khác dù code giống hệt. Khi test camera/upload/scroll:

~~~text
Baseline temperature/thermal state recorded.
Run bounded camera + upload workload.
Record time, CPU/GPU/frame/energy metrics during run.
Record thermal trend at end.
Allow documented cooldown if comparing implementations.
Run control/variant with comparable initial conditions.
~~~

Không đặt máy vào môi trường quá nóng/lạnh hoặc ép stress không an toàn để lấy số đẹp. Không suy thermal throttling từ cảm giác vỏ máy hơi ấm; cần số đo/trạng thái mà OS và công cụ cung cấp.

### 7.2. Battery Saver không chỉ là CPU chậm

Power saver có thể ảnh hưởng background networking, jobs, sync scheduling, display/CPU policy tùy OS/OEM. Test riêng:

- Foreground Save Draft không bị chặn sai.
- Pending uploads bền khi OS trì hoãn worker.
- Nút Retry không tạo nhiều retries khi user nhấn liên tục.
- App báo rõ **“Chờ điều kiện đồng bộ”** thay vì “Đã đồng bộ”.
- Logout A làm worker/account-scoped jobs xử lý đúng quyền.

Không hứa WorkManager chạy vào một giây xác định khi thiết bị battery saver/Doze.

### 7.3. Android WorkManager và constraints

~~~kotlin
val request = OneTimeWorkRequestBuilder<UploadPendingReportsWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

WorkManager.getInstance(context)
    .enqueueUniqueWork(
        "upload-pending-account-scope",
        ExistingWorkPolicy.KEEP,
        request
    )
~~~

Đây là **skeleton**; tên unique work cần **bao gồm hoặc ánh xạ an toàn với account scope** trong thiết kế thực, không dùng một literal chung cho nhiều tài khoản nếu chúng có outbox độc lập. `NetworkType.CONNECTED` không chứng minh backend reachable, không bảo đảm immediately run. WorkManager constraints có thêm lựa chọn tùy phiên bản; cân nhắc metered/data cost, pin và UX.

### 7.4. WorkManager không tự giải quyết exactly-once

Worker có thể retry, app process có thể bị kill giữa server commit và local ACK. Bảo đảm correctness bằng:

~~~text
Durable operationId (same across attempts)
    -> authenticated request for correct owner
    -> server idempotency/revision check
    -> durable receipt
    -> mark local operation ACKED
~~~

**UniqueWork không tương đương server-side idempotency.** Nếu cố tối ưu battery bằng bỏ retry đúng lúc, outbox có thể kẹt; nếu retry vô hạn, pin và data cost tăng.

### 7.5. Background restrictions thay đổi theo OS/OEM

Android Doze, App Standby, battery saver, background execution policy và OEM-specific restrictions không đồng nhất. Tránh dùng một background timer `while(true)` mỗi 5 giây. Dùng platform scheduling cho công việc có thể trì hoãn, và foreground services chỉ khi use case/permission/policy cho phép theo Android version. **Không dùng foreground service để lách mọi giới hạn hệ thống**.

### 7.6. Radio wakeups và batching

Nhiều request nhỏ cách nhau 1 giây có thể giữ radio hoạt động nhiều hơn một batch hợp lý, nhưng batch quá lớn lại tăng latency hoặc mất tính tương tác. Đo:

- Số wakeups/requests mỗi user journey.
- Tổng byte gửi/nhận.
- Kích thước mỗi payload.
- Khoảng thời gian modem active nếu công cụ hỗ trợ.
- Thời gian đến dữ liệu có ý nghĩa.

Đừng gộp **xác nhận Save quan trọng** cùng telemetry không thiết yếu để trì hoãn user feedback.

### 7.7. Tác vụ nền phải chống nhân việc

Nếu Activity `onResume` enqueue 10 workers mà unique policy không phù hợp, dữ liệu vẫn có thể upload nhiều lần; nếu cùng opId thì server idempotency bảo vệ effect, nhưng pin/network cost vẫn tăng. Test restart/retry/reconnect và kiểm số attempts, worker IDs, operation IDs.

### 7.8. Android power profiling

Tùy toolchain, sử dụng Android Studio Profiler, Perfetto/system tracing, `dumpsys batterystats` và thiết bị đo năng lượng nếu có; công cụ Energy Profiler/Battery Historian có khả năng và giao diện thay đổi theo phiên bản. Chỉ kết luận **CPU wakeups/estimated energy** ở mức dữ liệu tool cung cấp, không tự khẳng định chính xác mAh.

### 7.9. UI vẫn phải phản hồi khi thermal throttling

Trên thiết bị quá tải, giảm prefetch/thumbnail decode concurrency, ưu tiên **tap/typing/frame responsiveness** thay vì xử lý ảnh không khẩn cấp. Một `CoroutineDispatcher.IO` có thể có nhiều jobs, nhưng không bảo đảm không tranh CPU hoặc memory; dùng giới hạn concurrency có đo đạc.

### 7.10. Battery-thermal test phải bảo toàn dữ liệu

Kịch bản:

~~~text
Create local draft D-17, queue OP-17.
Enable permitted battery-saving profile on test device.
Background app and wait for scheduled conditions.
Bring app forward and re-open offline.
Expected: D-17 still exists, OP-17 not duplicated,
  status is truthful, user can retry safely.
~~~

Phần “khi nào OS chạy worker” không deterministic; test logic với fake scheduler/worker, và device tests ghi thực tế thời gian/OS conditions.

## 8. iOS: startup, main thread, scrolling và Instruments

### 8.1. iOS cũng phải đo thời điểm nội dung hữu ích

Trên UIKit/SwiftUI, app launch đi qua scene/application lifecycle, tạo window/root view, khôi phục state, đọc local store và render. Một launch screen hiện ngay không đồng nghĩa list đã usable. Thiết lập marker:

~~~text
Launch start marker
  -> first app-controlled frame
  -> list UI with cached report summaries
  -> first usable interaction
  -> optional remote refresh completion
~~~

Không để request remote network làm blocked first meaningful content khi offline list có thể đọc local.

### 8.2. Xcode Instruments: Time Profiler

**Time Profiler** giúp tìm CPU hot paths/call trees: JSON parse, SwiftData/Core Data fetch, image resizing, view updates hoặc crypto. Dùng profile trên **device mục tiêu** hoặc simulator để debug có caveats; gắn với OS/app build, sample interval và workload. CPU hot function không phải bottleneck nếu UI chủ yếu **đang đợi network**; phân biệt CPU-bound, I/O-bound và lock/wait.

### 8.3. Animation Hitches/Core Animation

Các Instruments liên quan animation/rendering (tên/chức năng tùy Xcode version) hỗ trợ chẩn đoán main-thread hitches, commit/render stalls và frame timing. Kiểm scroll list 100 rows sau warm-up, với decoded thumbnails và khi image load song song. **Không giả iPhone 120 Hz chỉ dùng 16,67 ms budget**.

### 8.4. SwiftUI state updates quá rộng

Một `ObservableObject` rất lớn phát `objectWillChange` cho thay đổi status nhỏ có thể làm nhiều view re-evaluate. Với Observation/`@Observable` phiên bản hỗ trợ, dependency tracking có thể tinh hơn, nhưng không miễn đo. Kiểm:

- View identity và stable IDs của `List`/ `ForEach`.
- Không tạo ảnh decode mỗi lần `body` đánh giá.
- Không mở network request từ `body`.
- Không tính/sort 5.000 items lại liên tục khi thay theme.
- Tách state domain khỏi state layout ephemeral.

**Không tối ưu bằng cách giấu mọi update**: UI phải giữ hiển thị đúng trạng thái sync và account.

### 8.5. `@MainActor` không nên bị chặn bởi CPU/I/O nặng

~~~swift
import Foundation

struct ReportSummary: Decodable, Sendable {
    let id: String
    let title: String
}

struct ReportDecoder {
    func decode(_ data: Data) throws -> [ReportSummary] {
        try JSONDecoder().decode([ReportSummary].self, from: data)
    }
}
~~~

Model và decoder là value types minh họa, **không tự chạy trên background executor**. Trong app thật, đưa decode/transform lớn ra khỏi main actor bằng thiết kế structured concurrency/worker actor phù hợp, tránh tự assume `async` đồng nghĩa background. Khi cập nhật UI, commit state trên main actor và kiểm request identity.

### 8.6. `os_signpost`/OSSignposter tạo markers nghiệp vụ

~~~swift
import os

let perfLogger = Logger(
    subsystem: "com.example.fieldnotes",
    category: "Performance"
)
let signposter = OSSignposter(logger: perfLogger)

func loadLocalReport() {
    let state = signposter.beginInterval("LocalReportLoad")
    defer {
        signposter.endInterval("LocalReportLoad", state)
    }
    // Perform real measured operation here.
}
~~~

**Minh họa chưa build/run**: OSSignposter availability, toolchain và object lifetime cần kiểm. Marker phải bắt đầu/kết thúc **quanh công việc thật**; ví dụ no-op sẽ chỉ đo no-op, không thể báo P95 DB load. Không đưa full report title, token hoặc email vào signpost.

### 8.7. XCTest performance tests

~~~swift
import XCTest

final class ReportPerformanceTests: XCTestCase {
    func testSummaryFormattingPerformance() {
        let samples = (0..<500).map { index in
            "Report number " + String(index)
        }
        measure(metrics: [XCTClockMetric()]) {
            _ = samples.map { $0.uppercased() }
        }
    }
}
~~~

Đây là microbenchmark CPU cho string formatting, **không chứng minh scroll performance, launch, network hoặc energy**. `XCTClockMetric` và `measure` có behavior/version theo Xcode. Với UI performance, dùng XCUITest/user flow và Instruments; không dùng một `measure` quá nhỏ để công bố hiệu năng cả app.

### 8.8. MetricKit là telemetry tổng hợp

Apple **MetricKit** cung cấp các metrics/diagnostics của app tùy OS và dữ liệu đủ điều kiện, thường được tổng hợp và giao **không tức thời**; nó không thay trace trực tiếp của một test trên iPhone ngay lúc chạy. Có thể dùng để phát hiện production regressions về launch, hitches, CPU/memory/battery theo API/version/consent policy, với cohorts/OS và aggregation thận trọng.

### 8.9. UIKit, UICollectionView và decoded images

UIKit collection/table views cần cell reuse, prefetch hợp lý, background decoding khi phù hợp, image size đúng viewport. `UIImage` compressed data và rendered decoded buffers khác bytes. UI có thể bị jank khi scale full photo trong cell hoặc heavy Core Image trên main thread; Instruments/Allocations/Memory Graph phân biệt bottleneck.

### 8.10. So sánh với Android phải giữ semantics

Kotlin Macrobenchmark và XCTest metrics không luôn dùng cùng định nghĩa/mốc startup. Khi đối chiếu cross-platform, định nghĩa **user-observable milestones**: “tap R-101 → detail body visible”, “tap Save → durable local commit”, rồi dùng platform tools đo từng milestone và báo riêng kết quả Android/iOS.

## 9. iOS: memory pressure, năng lượng, nhiệt và background restrictions

### 9.1. iPhone cũ không chỉ có CPU yếu

Thiết bị iOS đời cũ còn có hạn chế về RAM và số lớp ảnh/camera buffers có thể tồn tại cùng lúc. Theo dõi process footprint, image decoding, memory graph và pressure; app có thể bị OS kết thúc dưới áp lực bộ nhớ (**jetsam**) mà không có Swift ARC retain cycle. **Một lần jetsam không tự chỉ ra nguyên nhân là leak**.

### 9.2. Instruments Allocations/Leaks/VM và image resources

| Câu hỏi | Công cụ/đường điều tra phù hợp |
| --- | --- |
| Các `UIViewController` cũ còn sống? | Xcode Memory Graph, weak-witness tests. |
| Swift/Obj-C live object allocations tăng? | Instruments Allocations / memory profiling. |
| Retain cycle qua `AnyCancellable`, closure, Timer? | Memory Graph strong-reference path. |
| Pixel buffers/Metal textures tăng? | Instruments phù hợp với graphics/VM/native footprint. |
| Cuộn danh sách bị giật? | Animation hitches/Core Animation, Time Profiler. |
| App bị kill khi mở camera? | OS diagnostics + footprint, buffers, workload, không chỉ Swift stack. |

Một wrapper `UIImage` deinit chưa chắc đồng nghĩa mọi cache và texture liên quan được giải phóng ngay; cần quan sát **resource ownership và memory footprint**.

### 9.3. Cache và dữ liệu chưa đồng bộ

Tương tự Android, cache thumbnail có thể bị eviction nhưng local draft/outbox cần tồn tại theo policy. iOS Caches/tmp có thể bị hệ thống dọn; không đặt dữ liệu **không thể tái tạo** ở đó. Documents/Application Support và data protection/backup policies phải phù hợp sản phẩm. Test khi app bị kill/relaunch offline, không chỉ khi view được tái tạo.

### 9.4. `ProcessInfo.thermalState` và Low Power Mode

Apple cung cấp thermal state và Low Power Mode signals phù hợp API availability. Đo:

~~~text
Initial thermal state; Low Power Mode on/off.
Start photo preview + bounded sync workload.
Record CPU/energy/thermal trend and elapsed operation time.
Reduce nonessential preview/prefetch work if policy requires.
Restore test settings, verify data still intact.
~~~

Nhiệt độ sensor tuyệt đối hoặc mức battery drain mỗi giây có thể không có API chính xác từ sandbox; không suy giả. Không dùng stress test liên tục ở nhiệt cao không an toàn.

### 9.5. Energy Log là quan sát, không là chuẩn mAh

Instruments Energy Log và các diagnostic metrics có thể hỗ trợ nhận diện CPU/network/location/graphics use, tùy Xcode/iOS/tool support. Thử cùng tác vụ dưới pin/nhiệt tương đồng, ghi background activity và radio transfers. Không lấy một con số “Energy Impact” tổng hợp rồi khẳng định tiết kiệm chính xác 17% pin cho toàn bộ người dùng.

### 9.6. BackgroundTasks không chạy theo đồng hồ hẹn giờ chính xác

`BGTaskScheduler`/background processing/fetch có eligibility, OS policy, user settings và constraints; **không có cam kết chạy tại thời điểm `earliestBeginDate`**. Khi upload phải tiếp tục theo nhu cầu, kiểm `URLSession` background configuration và hệ thống background transfer phù hợp use case; không giả một `Task { ... }` trong SwiftUI vẫn chạy sau khi process bị OS kill.

### 9.7. Background URLSession và durable request

Với attachment lớn và mạng chập chờn, background transfer có thể hữu ích theo platform rules, nhưng cần:

- File-based upload/download phù hợp background session.
- Owner/session/account-scoped request identity.
- Durable operation ID và server idempotency.
- Handling callback/relaunch/session reconciliation theo OS.
- Không coi callback không đến ngay là thất bại chắc chắn.
- Cleanup temporary files sau server receipt theo policy.

**Background URLSession không tự giải quyết retry business mutation, account switch hay quyền truy cập backend.**

### 9.8. NSURLSession/URLSession callback và main thread

`URLSession.data(for:)` chạy I/O async, nhưng parse JSON lớn và image decode sau await có thể vẫn thực thi trên actor hiện tại. Đừng đặt synchronous decode 20 ảnh trong `@MainActor` method; dùng worker actor/bounded concurrency, rồi update state an toàn trên MainActor. Test late responses/account identity để tránh tối ưu bằng cách hiển thị cache của user khác.

### 9.9. Tăng tốc hình ảnh nhưng giữ tính toàn vẹn

Thumbnail/preview nên nhỏ phù hợp vùng nhìn. Ảnh nguồn biên bản có giá trị nghiệp vụ có thể cần lưu nguyên gốc/chứng cứ; **đừng thay nguồn bằng JPEG nén chất lượng thấp mà không có product policy và sự chấp thuận**. Tách đường UI preview khỏi đường upload chứng cứ gốc và đo thời gian/cost từng đường.

### 9.10. Kết luận iOS resource tests

Một SwiftUI preview chạy mượt trên simulator hoặc một XCTest unit test nhanh **không chứng minh** iPhone cũ không bị hitches, jetsam, thermal throttling hay network background policy. Báo riêng simulator, device, Instruments và production telemetry cohorts.

## 10. Mô hình định lượng mạng: bandwidth, RTT, jitter và transfer lower bound

### 10.1. Công thức cận dưới lý tưởng

Với payload có kích thước `B` **byte** và link capacity `R` **bit/giây**:

\[
t_{\text{transfer, ideal}} = \frac{8B}{R}.
\]

Đây là **cận dưới lý tưởng của riêng dữ liệu payload** ở đường truyền có tốc độ hữu dụng bằng R: thực tế còn TCP/QUIC/TLS, header, congestion, server latency, RTT, packet loss, app processing và chia sẻ bandwidth. **Không cộng cứng một RTT duy nhất rồi gọi đó là thời gian thực tế**, vì protocol và connection reuse khác nhau.

### 10.2. Bộ số cố định để luyện tính

Giả sử một profile **N-LIMITED** có:

~~~text
Download nominal capacity = 400 kbit/s (decimal).
Upload nominal capacity = 200 kbit/s (decimal).
RTT = 450 ms.
Jitter = variable; example observation +/-100 ms.
Packet loss setting = 2% under the selected test shaper.

Payloads:
  list JSON uncompressed:       600 kB = 600,000 bytes
  list JSON compressed:         120 kB = 120,000 bytes
  preview thumbnail:            300 kB = 300,000 bytes
  full-resolution JPEG:           3 MB = 3,000,000 bytes
  attachment upload:              2 MB = 2,000,000 bytes
~~~

Các con số là **fixture định nghĩa**, không phải số đo của một nhà mạng hay ảnh thật. Compression ratio 600→120 kB chỉ đúng cho mẫu giả này.

### 10.3. Tính từng transfer

| Dữ liệu | Phép tính lý tưởng | Thời gian |
| --- | --- | --- |
| JSON 600 kB tải xuống | 600.000 × 8 / 400.000 | **12 s** |
| JSON 120 kB tải xuống | 120.000 × 8 / 400.000 | **2,4 s** |
| Thumbnail 300 kB tải xuống | 300.000 × 8 / 400.000 | **6 s** |
| JPEG 3 MB tải xuống | 3.000.000 × 8 / 400.000 | **60 s** |
| Attachment 2 MB upload | 2.000.000 × 8 / 200.000 | **80 s** |

Những giá trị này là **thời gian truyền tối thiểu lý tưởng** trong profile đã giả định, **không phải lời hứa completion**. Với 2% packet loss và jitter, thực tế có thể cao hơn nhiều; TCP congestion/window growth, handshake và retransmissions còn ảnh hưởng.

### 10.4. Chênh giữa metadata nén và chưa nén

Trong fixture N-LIMITED, 600 kB → 120 kB tiết kiệm **480 kB, 80% bytes**, cận thời gian chuyển payload giảm **12 − 2,4 = 9,6 s**. Nhưng CPU nén/giải nén, server readiness và request chain có chi phí riêng; trên máy rất yếu cần đo **end-to-end** chứ không chỉ bytes.

### 10.5. Vì sao nhiều request nhỏ cũng chậm?

Nếu client gửi 6 HTTP requests **phải nối tiếp** và mỗi request mất ít nhất một RTT trên connection đã sẵn sàng, riêng round-trip latency có cận lý tưởng khoảng **6 × 450 ms = 2,7 s**, chưa tính bytes và service time. Nếu có HTTP/2/HTTP/3 multiplexing, concurrency hoặc request pipeline, không được cộng toàn bộ RTT theo công thức đó. Mục tiêu là **giảm phụ thuộc tuần tự cần thiết**, không buộc mọi request gộp thành một khối khổng lồ.

### 10.6. DNS/TLS và cache ảnh hưởng cold path

Cold start network có thể bao gồm DNS lookup, TCP/QUIC connection setup, TLS handshake; warm connection có thể reuse. Do đó:

~~~text
Remote list warm connection != first request after launch.
CDN cache hit != cache miss.
Local offline cache != HTTP 304 validation.
Server computation time != network RTT.
~~~

Khi benchmark, ghi connection/cache state và cách network shaping áp dụng lên DNS/TLS/HTTP.

### 10.7. Packet loss làm timing phi tuyến

2% packet loss không có nghĩa “cộng thêm 2% thời gian”. Tùy TCP/QUIC congestion control, retransmission timeout và packet size, một số request có thể bị chậm đặc biệt. Cần **nhiều lần chạy và P95**, kèm status/timeout rate; không chỉ average.

### 10.8. Jitter tác động đến UX và retries

Khi response time dao động, một timeout quá ngắn tạo “retry storm” dù server vẫn đang xử lý. Trong một upload 80 giây cận lý tưởng, đặt deadline 10 giây cho **toàn upload** là không hợp lý theo profile đó. Chọn **connect timeout, inactivity/read/write timeout và overall job deadline** theo API và business action, không nhầm các loại timeout.

### 10.9. Mạng có thể đổi giữa request

Thiết bị chuyển Wi-Fi → cellular, mất mạng trong tunnel hoặc bị captive portal giữa chừng. Test:

- Tải danh sách khi link chuyển interface.
- Upload đang gửi mất kết nối sau một phần bytes.
- Reconnect và retry cùng operation ID.
- Không mất dữ liệu đã lưu cục bộ.
- Status không nói ACK khi response chưa xác minh.

**Một progress bar 100% bytes sent không chứng minh server đã commit**.

### 10.10. Byte budget và UX decision

Nếu người dùng chỉ cần chọn biên bản trong list, tải thumbnail 300 kB còn có thể tốn 6 giây lý tưởng; nhiều thumbnails cần prefetch/cache/priority hợp lý. Tải full image 3 MB ngay khi scroll list làm đường truyền bận 60 giây lý tưởng. Đừng đưa “3 MB ảnh full” lên critical path khi UI chỉ cần một preview nhỏ.

## 11. Thiết kế API và payload tiết kiệm băng thông

### 11.1. Bắt đầu bằng byte budget trên mỗi user journey

Một màn hình list cần **summary**, không cần full JSON của tất cả ảnh/biên bản. Khi định budget:

~~~text
List first page: ID, title, updatedAt, syncStatus, thumbnail URL.
Detail: full description, metadata, a bounded number of image URLs.
Preview: resized thumbnail / progressive appropriate asset.
Original: full attachment only when explicitly needed.
Write: minimal request fields, operationId and baseVersion.
~~~

Đo **on-wire bytes** theo network layer; JSON string length trong IDE không bằng transfer bytes sau compression/TLS/headers.

### 11.2. Pagination dựa theo nhu cầu tương tác

~~~http
GET /v1/reports?limit=20&cursor=opaque-cursor
Authorization: Bearer <token>
Accept-Encoding: gzip, br
~~~

Chỉ là API minh họa, không copy Authorization token thật vào logs. Dùng cursor có **stable order** và account binding theo backend contract. Server phải xác minh quyền với từng request; client tự đặt `accountId` trong query không là ACL. Test cursor stale, duplicate pages, deleted records, đổi sort order và network failure giữa các pages.

### 11.3. Số requests và kích thước page có điểm cân bằng

Page 5 rows làm nhiều sequential pages có chi phí RTT; page 500 rows có thể làm parse/layout chậm trên RAM thấp. Đo:

- Time to first page meaningful render.
- Next-page delay sau user scroll.
- Total bytes trên đường đến 100 rows.
- Parse/DB commit time.
- Peak memory của decoded data.
- Số request thực và mức trùng.

Không chọn “page 100” chỉ vì điện thoại mạnh chạy tốt; giới hạn theo latency/bytes/memory và access pattern.

### 11.4. HTTP compression

JSON text thường nén được đáng kể, ảnh JPEG/PNG/WebP/AVIF đã nén có thể ít lợi nếu gzip thêm. Cân nhắc `Content-Encoding`, `Accept-Encoding`, server/client support và content negotiation. Test **CPU inflate/deflate** trên máy yếu và payload bytes; có thể gzip giúp network nhưng tốn CPU/pin, mặc dù trong nhiều tình huống tổng thời gian vẫn cải thiện.

### 11.5. ETag và conditional requests

~~~http
GET /v1/reports?limit=20
If-None-Match: "etag-for-user-A-list"
~~~

Nếu server trả `304 Not Modified`, client dùng **body đã cache hợp lệ**; `304` không có nghĩa list rỗng. Nếu không có cached body hoặc account B đang active, client phải fetch/handle fallback an toàn. Với dữ liệu nhạy cảm, cache key cần phân vùng theo session/account/permission và tôn trọng HTTP cache directives, không lấy cached content A đưa cho B.

### 11.6. Các lớp cache có tác động khác nhau

| Cache | Lợi ích | Rủi ro |
| --- | --- | --- |
| HTTP response cache | Giảm bytes/RTT trong điều kiện hợp lệ. | Response stale, auth owner khác. |
| Local database | Hiển thị offline và tải đầu nhanh. | Schema/migration, quyền dữ liệu, conflict. |
| Thumbnail disk cache | Không tải lại ảnh đã thấy. | Storage pressure, user data retention. |
| Decoded memory cache | Cuộn nhanh, ít decode lại. | OOM/GC/native memory trên máy yếu. |
| CDN | Giảm server/transfer latency từ edge gần hơn. | Cache invalidation, privacy/cache headers, region. |

Không coi **local cache** là bản sao được backend authorize mới nhất khi quyền user đã bị revoke offline; cần policy rõ khi revalidate và bảo vệ tài khoản.

### 11.7. Các request có thể song song

Nếu các thumbnails độc lập, tải một số lượng bounded song song có thể rút tổng thời gian; nhưng nếu mạng chỉ 400 kbit/s, 10 downloads đồng thời **không làm tăng dung lượng link** và có thể gây contention, memory peak, late callback. Ưu tiên:

1. Data cần cho first meaningful content.
2. Thumbnail trong viewport.
3. Thumbnails gần viewport.
4. Full image khi user yêu cầu.
5. Telemetry/background prefetch nếu budget cho phép.

### 11.8. Batching đúng ranh giới

Gộp status checks vào một request có thể giảm RTT, nhưng một response quá lớn tăng time-to-first-byte/parse. Tránh N+1 API calls trên mỗi row nếu một list summary có thể chứa thông tin cần thiết. Test paging/caching dưới network RTT cao và jitter, không chỉ localhost.

### 11.9. Ảnh preview và định dạng

Chọn ảnh theo **display dimensions, density, format support, content type và bandwidth**. WebP/AVIF/HEIF/PNG/JPEG có tradeoffs chất lượng, decode CPU, OS support và transparency; **không tuyên bố một định dạng luôn tốt nhất**. Đo on-wire size, decode latency, peak memory và ảnh chứng cứ có bị mất chi tiết quan trọng không.

### 11.10. Không bỏ bảo mật để giảm RTT

Không bỏ TLS/authorization, tắt certificate validation, lưu bearer token trong URL hoặc cache response riêng tư công khai để giảm vài chục mili-giây. Tối ưu **kết nối hợp lệ, request reuse, bytes và data model**, không phá security boundary.

## 12. Offline-first, local cache và giao diện phản hồi có ý nghĩa

### 12.1. Mạng yếu là trạng thái bình thường của ứng dụng thực địa

FieldNotes cần đọc/ghi nháp ngay cả khi offline. Thiết kế offline-first:

~~~mermaid
flowchart TD
    U["User edits a report"] --> TX["Local durable transaction"]
    TX --> UI["UI: saved locally / pending sync"]
    TX --> Q["Outbox operationId and owner"]
    Q --> W{"Network/server eligible?"}
    W -->|"No"| KEEP["Keep pending with safe retry policy"]
    W -->|"Yes"| API["Authenticated API request"]
    API --> R{"Server response"}
    R -->|"ACK"| ACK["Store receipt and mark ACKED"]
    R -->|"409"| CON["Conflict workflow / preserve draft"]
    R -->|"Timeout"| KEEP
    KEEP --> W
~~~

Sơ đồ là **mô hình trạng thái**; mũi tên quay về `W` không có nghĩa busy loop. Phải có scheduler/backoff/budget để không đánh thức radio liên tục.

### 12.2. Những trạng thái UI không thể gộp

| Trạng thái | Ý nghĩa thật | UI nên nói |
| --- | --- | --- |
| EDITING | Dữ liệu chỉ ở bộ nhớ, chưa commit. | “Chưa lưu”. |
| LOCAL_SAVED | Transaction local thành công. | “Đã lưu trên thiết bị”. |
| PENDING_SYNC | Outbox operation còn chờ. | “Chờ đồng bộ”. |
| SYNCING | Đang thử gửi, chưa biết kết quả. | “Đang đồng bộ”. |
| SERVER_ACKED | Có receipt server đã commit theo contract. | “Đã đồng bộ”. |
| CONFLICT | Server phiên bản mới hơn hoặc bất đồng. | “Cần giải quyết xung đột”. |
| LOCAL_FAILED | Không thể ghi DB/file. | “Không thể lưu trên thiết bị”. |
| AUTH_REQUIRED | Session không còn hợp lệ. | “Cần đăng nhập lại”. |

Không tự chuyển `PENDING_SYNC` thành `SERVER_ACKED` chỉ vì progress bar đã gửi hết bytes.

### 12.3. Loading skeleton và placeholder có giới hạn

Skeleton có thể giúp nhận thấy app phản hồi, nhưng nếu kéo dài 60 giây vì ảnh full, nó không “giải quyết performance”. Với cache:

~~~text
Show cached report summary and last-synced status.
Show preview placeholder sized to avoid layout shift.
Load low-res thumbnail when possible.
Provide explicit retry/cancel for noncritical media.
Keep local Save available while network is down.
~~~

### 12.4. Không khóa toàn bộ form khi upload

Một ảnh 2 MB cần ít nhất 80 giây truyền lý tưởng qua uplink 200 kbit/s; khóa mọi field và nút Back trong thời gian đó thường tạo UX khó dùng. Cho user tiếp tục công việc, hiển thị progress/status **có thể bị trì hoãn**, nhưng đảm bảo operation identity/version nếu user tiếp tục sửa trong lúc upload.

### 12.5. Local save và offline persistence

Một `ViewModel` chỉ giữ draft trong `StateFlow` không chứng minh dữ liệu bền qua process death. Phải có transaction DB/files, checkpoint/atomic rename theo API, error handling khi storage full, và restore path. Test app kill/reopen offline, account switch, file cleanup và outbox recovery.

### 12.6. Cache stale vs auth stale

Một bản ghi cached có thể hiển thị khi offline nếu user đã xác thực và product policy cho phép; nhưng quyền backend có thể đã bị revoke khi offline. UI cần **offline/stale indication** và revalidation khi reconnect; không gọi data cached là “verified authorized now”. Trong chế độ đa tài khoản, cache owner-scope là bắt buộc.

### 12.7. Search/filter offline

Local full-text search/indexing có thể giảm round trips nhưng tăng storage/index cost trên máy yếu. Nếu user tìm R-101 trong 5.000 reports, đo query/index time và memory; không tạo search request mỗi ký tự khi mất mạng. Dùng debounce cho remote search khi thực cần, hủy/ignore stale results.

### 12.8. Progressive rendering không được sai số liệu

Hiển thị first page nhanh có thể giúp người dùng bắt đầu, nhưng UI nên biểu thị **còn dữ liệu chưa tải** để tránh hiểu sai “đã xem toàn bộ danh sách”. Status counters/tổng số reports cần scope/accuracy rõ; đừng giả count của 20 rows là tổng server records.

### 12.9. Accessibility với mạng chậm

Screen reader/TalkBack/VoiceOver cần status thay đổi có ý nghĩa, không spam “đang tải 1%,2%,3%” liên tục. Text labels cho PENDING/ERROR/SUCCESS phải rõ, nút Retry hoạt động khi network thay đổi, và lối thoát khỏi loading screen không bị kẹt. Performance optimization không được tắt accessibility semantics.

### 12.10. Ranh giới tối ưu

Offline-first có tradeoffs DB/disk/storage, migrations và conflict logic. Chọn **những chức năng thật sự phải hoạt động offline**, đo tác động; không làm cache vô hạn mọi dữ liệu server, cũng không phụ thuộc Internet cho thao tác cứu dữ liệu nháp quan trọng.

## 13. Timeout, retry, backoff và idempotency trên mạng chập chờn

### 13.1. Một request không nên bị retry vô hạn

Phân loại lỗi:

| Kết quả | Hành động ví dụ | Vì sao |
| --- | --- | --- |
| DNS failure/connection reset/timeout | Có thể retry giới hạn với backoff. | Có thể là transient. |
| 408 / 429 / 503 / một số 5xx | Xem Retry-After, budget, server idempotency. | Server bận/giới hạn, có thể đã xử lý một phần. |
| 401 | Refresh/re-auth theo bảo mật; không loop cùng token. | Credential/session không hợp lệ. |
| 403 | Không retry như network timeout. | Không có quyền; không được bypass. |
| 409 | Conflict/version reconciliation. | Không sửa bằng retry y hệt vô hạn. |
| Payload invalid/413 | Điều chỉnh payload sau validation, không retry mù. | Lỗi không transient. |
| Explicit cancel | Tôn trọng cancellation, không retry. | Người dùng/owner dừng tác vụ. |

**HTTP 500/timeout sau POST không bảo đảm server chưa commit**. Retry mutation chỉ an toàn nếu có idempotency/conditional precondition/receipt contract, nếu không cần xác minh trạng thái trước.

### 13.2. Backoff có jitter tránh retry storm

Một policy ví dụ:

~~~text
maxAttempts = 4 (includes first attempt)
baseDelay = 1 second
maxDelay = 8 seconds
boundedJitter = 0..250 milliseconds

Between attempts:
  after attempt 1: around 1.00..1.25 s
  after attempt 2: around 2.00..2.25 s
  after attempt 3: around 4.00..4.25 s
After attempt 4: stop, persist pending/error state.
~~~

Ví dụ này **không phải policy bắt buộc**; cần xem Retry-After, user urgency, battery/metered và job deadline. Test dùng **injected fake clock/jitter** để deterministic, không `Thread.sleep` đoán.

### 13.3. Kotlin suspend retry skeleton

~~~kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

suspend fun <T> retryTransient(
    maxAttempts: Int,
    baseDelayMs: Long,
    maxDelayMs: Long,
    jitterMs: () -> Long,
    retryable: (Exception) -> Boolean,
    action: suspend () -> T
): T {
    require(maxAttempts >= 1)
    require(baseDelayMs >= 0 && maxDelayMs >= baseDelayMs)
    var attempt = 0
    var delayMs = baseDelayMs

    while (true) {
        try {
            return action()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (error: Exception) {
            attempt++
            if (attempt >= maxAttempts || !retryable(error)) {
                throw error
            }
            delay(delayMs + jitterMs().coerceIn(0L, 250L))
            delayMs = (delayMs * 2).coerceAtMost(maxDelayMs)
        }
    }
}
~~~

**Minh họa, chưa build/run**. Với `delayMs * 2` có thể overflow nếu đưa số cực lớn; cần bound/multiply-safe trong production. `retryable` phải kiểm HTTP domain error taxonomy, không trả true cho tất cả `Exception`. Chỉ dùng cho **read operations hoặc mutations có idempotency được xác minh**. Inject delay/scheduler/jitter cho unit tests; không dùng trực tiếp để retry server đã cấm.

### 13.4. Client operationId không tự làm server idempotent

~~~json
{
  "operationId": "OP-17",
  "reportId": "R-101",
  "baseVersion": 3,
  "title": "Kiểm tra trạm bơm"
}
~~~

Server cần **persist idempotency key/operation result với đúng actor/endpoint/payload contract**, và dùng version/concurrency guard; cùng key nhưng payload khác phải có chính sách từ chối/phát hiện. Client retry dùng lại OP-17, không sinh OP-18 khi chỉ mất ACK.

### 13.5. Timeout có nhiều loại

- **Connect timeout:** thời gian thiết lập kết nối.
- **Read/write inactivity timeout:** khoảng không có tiến triển theo library.
- **Per-call deadline:** deadline toàn request/call.
- **Business deadline:** thời điểm workflow nên chuyển trạng thái/có thể hoãn.
- **Background job expiration:** OS có thể hủy hoặc giới hạn phiên tác vụ.

Một attachment 2 MB ở 200 kbit/s cần ít nhất 80 s truyền lý tưởng; đặt **overall deadline 10 s** cho toàn upload là mâu thuẫn profile, trừ khi dùng chunk/resumable workflow với contract khác.

### 13.6. Resumable uploads có tradeoffs

Với media lớn, upload chunks/resumable protocol có thể tránh gửi lại toàn bộ khi mất mạng, nhưng cần server session/chunk offset/checksum/auth và cleanup orphaned chunks. Không tự coi HTTP Range GET là resumable POST upload; upload protocol cần định nghĩa riêng. Test mất mạng tại 10%, 50%, 99% và kiểm bytes được gửi lại, digest, server receipt.

### 13.7. Avoid retry cascades

Nếu WorkManager retry, repository tự retry, HTTP client interceptor tự retry và user nhấn Retry, số attempts có thể nhân nhau:

~~~text
2 work attempts × 3 repository attempts × 2 client retries
  = up to 12 transport attempts per logical operation.
~~~

Đó là **cận đếm tổ hợp giả định**, không phải luôn thực hiện 12; hãy chọn một tầng sở hữu retry budget và đo số attempts end-to-end.

### 13.8. Cancellation không đồng nghĩa rollback

Nếu user đóng màn hình sau khi gửi 100% bytes, server có thể đã commit dù app cancel request. Lưu operationId, kiểm receipt/reconcile khi reconnect. Không hiển thị “Không lưu” chỉ vì client-side cancellation ngay sau commit; không tự upload lại bản khác sinh trùng.

### 13.9. A→B khi đang retry

Retry OP-17 của account A **không được gửi bằng access token của B** khi B login. Work queue có owner scope, credential binding, logout policy và server authorization. Kiểm response muộn không cập nhật list B. Tối ưu network không cho phép dùng một `GlobalScope` không kiểm soát account.

### 13.10. Retry UI cần trung thực

Nếu backend offline, UI có thể cho “Thử lại” hoặc “Đã lưu cục bộ, sẽ thử đồng bộ khi có mạng”; không spam popup cho mỗi attempt. Có retry status và bounded progress, cancellation policy rõ; không hiển thị 100% success chỉ dựa bytes sent.

## 14. Android: công cụ mô phỏng mạng và kiểm thử request thực

### 14.1. Phân loại công cụ theo điều nó thực sự kiểm

| Phương pháp | Kiểm được | Chưa chứng minh |
| --- | --- | --- |
| Fake repository trong JVM unit test | State/error/retry/backoff/cancellation logic. | HTTP/TLS/DNS hoặc radio thật. |
| Mock HTTP server/protocol stub | Request headers, caching, response codes, timeout behavior. | Thông số modem/cellular tại hiện trường. |
| Emulator network settings | Một số profile latency/bandwidth/loss khi tooling hỗ trợ. | CPU/GPU/battery của máy Android yếu thật. |
| Proxy/router/traffic shaper | Băng thông, RTT/jitter/loss ở đường đi cấu hình. | Mọi hành vi OS radio/Doze/cellular mobility. |
| Thiết bị thật với mạng thử nghiệm | UI/network/CPU/memory/radio tương tác trên target. | Mọi vùng phủ sóng và người dùng production. |

Không giả một proxy tự động shape traffic **của mọi process** hoặc mọi HTTPS/QUIC connection; kiểm path, certificate trust, VPN, DNS, direct socket và HTTP/3 nếu có.

### 14.2. Emulator network profile có giới hạn

Android Emulator và Android Studio có controls/tham số network emulation tùy phiên bản, nhưng không phải mọi profile đều hỗ trợ **loss/jitter/MTU/upload** theo cùng cách. Trước khi chạy:

1. Xác định công cụ và cấu hình (downlink, uplink, latency, loss).
2. Chứng minh **effective network** bằng test transfer hoặc counters trong môi trường.
3. Kiểm tra client app traffic thực sự đi qua shaper.
4. Ghi proxy/OS/emulator build; tránh đo CPU “thiết bị yếu” từ emulator.
5. Tắt/restore shaping sau phép đo.

**Chọn sẵn tên “3G” không cung cấp bằng chứng bitrate/RTT chính xác** của môi trường chạy.

### 14.3. Network Inspector hỗ trợ tìm API thừa

Android Studio Network Inspector có thể hiển thị HTTP traffic tương thích theo công cụ/library version. Dùng để xem:

- Có 10 duplicate list requests khi mở một screen không?
- Từng row có tự gọi `GET /image` lặp dù URL/cache key giống?
- Request list có tải full images/base64 payload?
- Retry sau 500 có tạo liên tiếp requests không?
- Có auth token/full PII xuất hiện trong logging không?

Network Inspector **không phải packet capture đầy đủ cho mọi transport/library**, và profiler instrumentation có thể tạo overhead. Nếu traffic không hiện, không suy “app không gửi request”.

### 14.4. `StrictMode` giúp phát hiện main-thread I/O

Trong debug/internal build, Android `StrictMode` có thể cảnh báo disk/network operations ở main thread theo policies; dùng appropriate actions trong development, không bật penalty death trong production tùy tiện. StrictMode không đo tổng thời gian người dùng chờ hoặc xác nhận HTTP được cache; kết hợp trace/metrics.

### 14.5. Mock HTTP server cho integration test

Một test có thể trả response theo sequence:

~~~text
1: GET /reports -> 200, body list summaries
2: GET /reports with If-None-Match -> 304
3: GET /reports -> 503, Retry-After
4: POST /reports/OP-17 -> connection dropped after server commit
5: POST /reports/OP-17 same key -> prior receipt
~~~

MockWebServer (thư viện ngoài, thường thuộc hệ OkHttp) có API tùy phiên bản; đoạn mô tả **fixture test chứ không là mã đã build**. Test cần assert status, account scope, bytes/headers và number of requests. Với case (4), **server fake phải cố tình mô phỏng đã commit** trước khi drop connection, không chỉ đóng socket trước xử lý.

### 14.6. Coroutine runTest và fake scheduler

~~~kotlin
@Test
fun retryStopsAfterThreeTransientAttempts() = runTest {
    var attempts = 0
    try {
        retryTransient(
            maxAttempts = 3,
            baseDelayMs = 1_000L,
            maxDelayMs = 4_000L,
            jitterMs = { 0L },
            retryable = { true }
        ) {
            attempts++
            throw java.io.IOException("fake transient")
        }
        fail("Expected IOException")
    } catch (error: java.io.IOException) {
        assertEquals(3, attempts)
    }
}
~~~

Đoạn code minh họa test trong **JUnit/coroutines-test setup phù hợp**, thiếu imports; `runTest` hỗ trợ virtual time khi `delay` thuộc test scheduler. `retryable={true}` trong test chỉ để mô phỏng **ba transient errors có kiểm soát**, không chép nguyên vào app. Assertion số attempts và delay schedule cần làm rõ nếu code thay đổi.

### 14.7. Kiểm thử HTTP/JSON parser ngoài UI

Throttling trên thiết bị mạnh có thể tái hiện 60-second transfer nhưng không đo được chi phí decode JSON/image trên CPU thấp. Vì vậy chạy:

~~~text
HTTP fixture at shaped link -> capture transfer/parse timing.
Local CPU benchmark with already-downloaded payload -> parse/decode.
Whole-device end-to-end run -> observes interference between them.
~~~

Tách bottleneck rồi đo tích hợp để tránh tối ưu sai nơi.

### 14.8. Monitor network không thay request errors

Đừng chỉ test `ConnectivityManager` callback “unavailable”. Cần kịch bản **network connected but backend unreachable**, DNS failure, 401/403, 429/503, captive portal, partial response, loss during upload và transport switching. Error taxonomy phải đưa về UI đúng và không xóa local drafts.

### 14.9. Android instrumentation trên device yếu

Chạy release-like build với test account, dữ liệu cục bộ seed đúng; cùng hardware và OS baseline:

- First meaningful content offline.
- Cuộn 100 rows với thumbnails và font lớn.
- Nhấn Save khi đang background sync.
- Mở camera/trả ảnh preview và quay về list.
- Upload trong low-bandwidth profile khi battery saver.
- Rotate/process death/relaunch với outbox.

Ghi percentiles/jank/memory/energy cùng **correctness assertions** để không “đạt performance” bằng việc bỏ mất dữ liệu.

### 14.10. Không thực hiện test phá dữ liệu thật

Traffic shaping, tắt mạng, đầy storage, kill process và thay device settings chỉ thực hiện trong môi trường/thiết bị thử nghiệm được phép, có teardown/restore. Không làm mất pending uploads của user thật, không đọc token từ logs và không bẻ TLS production để cài proxy thiếu kiểm soát.

## 15. iOS: network instrumentation, network link conditioning và XCTest

### 15.1. Ba tầng test iOS

~~~text
Swift unit test:
  fake URLSession/network protocol, deterministic status and timing.

XCUITest / integration:
  actual app + simulator/device, UI loading/scroll/retry states.

Instruments + target device:
  actual CPU, memory, energy, network timings, thermal behavior
  under a documented constrained network environment.
~~~

Một `URLProtocol` fake trả 504 có thể chứng minh retry/UI error behavior nhưng **không** chứng minh packet loss hoặc uplink capacity thật.

### 15.2. Xcode/Network Link Conditioner

Các phiên bản Apple tooling có thể cho thiết lập network conditions qua **Network Link Conditioner** (công cụ/profile tùy macOS/iOS, Additional Tools/developer environment) hoặc proxy/shaping tại router. Availability/đường cài đặt khác nhau; không khẳng định mọi simulator có một nút “2% packet loss” sẵn dùng.

Ghi:

~~~text
Tool/version and profile name:
Actual downlink/uplink setting:
Latency model and RTT measurements:
Loss/jitter capabilities:
Affected network interfaces/processes:
VPN/proxy/security restrictions:
Verification transfer and teardown:
~~~

Đừng chỉ ghi “Network Link Conditioner = Very Bad Network” rồi coi đó là benchmark reproducible.

### 15.3. `NWPathMonitor` và reachability

`NWPathMonitor` mô tả path status, expensive/constrained interface properties tùy API; không xác nhận DNS/backend/auth. Dùng nó để điều chỉnh nonessential prefetch hoặc hiển thị hint, nhưng kết quả request vẫn là **nguồn thông tin về thành công/thất bại của API**.

### 15.4. URLSessionTaskMetrics quan sát các pha

~~~swift
import Foundation

final class SessionMetricsDelegate: NSObject, URLSessionTaskDelegate {
    var onMetrics: ((URLSessionTaskMetrics) -> Void)?

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didFinishCollecting metrics: URLSessionTaskMetrics
    ) {
        onMetrics?(metrics)
    }
}
~~~

**Minh họa, chưa build**: cần `URLSession` tạo với delegate, owner lifecycle/invalidation và Swift concurrency isolation phù hợp toolchain. `URLSessionTaskMetrics` hỗ trợ nhiều timing/transaction details tùy protocol/task; không mặc định một task có đúng một transaction hoặc mọi mốc đều non-nil. Dùng markers không chứa URL token/user PII; delegate callback không làm blocking I/O.

### 15.5. URLProtocol test double

Một custom `URLProtocol` có thể trả status 200/304/401/429/503, response delay hoặc fail with `URLError`, khi tạo test-specific `URLSessionConfiguration.protocolClasses`. Với `URLSession` background sessions và một số transport, behavior/khả năng intercept có giới hạn; không dùng `URLProtocol` fake để tuyên bố đã mô phỏng modem/cellular thật.

### 15.6. URLSession policies cần thử thực

Kiểm:

- Request/call timeout policy và behavior khi mạng chuyển interface.
- Cache policy và ETag/304 response.
- `allowsCellularAccess`, `allowsConstrainedNetworkAccess`, `allowsExpensiveNetworkAccess` theo API availability và product policy.
- Background session upload/download semantics và file-based transfer.
- Cancellation, retries và request identity khi app scene closes.
- Không gửi lại POST mutation không idempotent khi client tự động retry.

Không dùng một global “deny expensive network” nếu điều đó **ngăn user lưu dữ liệu quan trọng**; có thể cho user override cho thao tác explicit và hoãn only nonessential prefetch.

### 15.7. XCTest async và deterministic fake

~~~swift
import XCTest
import Foundation

protocol ReportDataLoading: Sendable {
    func loadList() async throws -> Data
}

actor ScriptedLoader: ReportDataLoading {
    private var result: Result<Data, URLError>

    init(result: Result<Data, URLError>) {
        self.result = result
    }

    func loadList() async throws -> Data {
        try result.get()
    }
}

final class ReportLoaderTests: XCTestCase {
    func testNetworkErrorIsObservable() async {
        let loader = ScriptedLoader(
            result: .failure(URLError(.notConnectedToInternet))
        )
        do {
            _ = try await loader.loadList()
            XCTFail("Expected network error")
        } catch {
            XCTAssertTrue(error is URLError)
        }
    }
}
~~~

Đây là **test fake error propagation**, chưa test full ViewModel mapping/retry/caching. Nếu muốn test late callback, dùng actor gate/checked continuation và XCTest expectation thay vì `Task.sleep` đoán. Swift toolchain strict concurrency có thể yêu cầu điều chỉnh actor isolation/type checking.

### 15.8. XCUITest user journey

Kịch bản:

~~~text
App launches with test account A and local cached R-101.
Network profile N-LIMITED applied and verified.
User opens report, sees cached data promptly.
User edits title, taps Save Draft.
App reports LOCAL_SAVED, not SERVER_ACKED.
Network goes offline before upload receipt.
App relaunches; draft intact, outbox still one OP-17.
Network returns; retry sends OP-17, one server business effect.
~~~

XCUITest tự nó không áp dụng network profile; phải cấu hình/kiểm tra môi trường trước. Đây là **script yêu cầu kiểm thử**, chưa chạy.

### 15.9. MetricKit cho production cohort

MetricKit có thể bổ sung các thống kê field về launch, hitches, CPU, memory và diagnostics trong phạm vi OS/app consent. Không dùng aggregate từ người dùng **thiết bị mạnh/mạng tốt** để tuyên bố máy yếu đã đạt SLO. Phân tách cohorts/version khi dữ liệu/khung privacy cho phép và tránh log raw PII.

### 15.10. Khi lỗi chỉ xuất hiện trên iPhone cũ

Xác định trên iPhone đó là:

1. CPU parse/decode hot path?
2. SwiftUI re-evaluation/scroll hitch?
3. Native image memory hoặc jetsam?
4. Storage I/O khi DB lớn?
5. Network RTT/throughput khác?
6. Low Power Mode/thermal influence?

Chạy test trên target và phân tích bằng Instruments/counters, không sửa “mọi thứ” cùng lúc.

## 16. Bộ harness kiểm thử: mạng lỗi, deadline, state và so sánh trước/sau

### 16.1. Kiến trúc test tách ba nguồn bất định

~~~mermaid
flowchart TD
    TEST["Deterministic test scenario"] --> CLOCK["Fake clock / scheduler"]
    TEST --> NET["Fake repository / HTTP protocol"]
    TEST --> DATA["Seeded local DB/files"]
    NET --> ERR["401 / 403 / 409 / 429 / 503 / timeout / ACK-lost"]
    CLOCK --> RETRY["Bounded retry / backoff"]
    DATA --> UI["State holder / UI"]
    ERR --> UI
    RETRY --> UI
    UI --> ASSERT["State, commands, ids, no data loss"]
    ASSERT --> DEVICE["Separate shaped-network + real-device validation"]
~~~

Harness **logic** và **device network shaping** không thay thế nhau; harness xác minh state machine deterministic, thiết bị xác minh CPU/network/OS interaction.

### 16.2. Định nghĩa kịch bản với điểm quan sát rõ

~~~text
Scenario ID: NET-ACK-LOST
Initial: A, R-101 local draft revision 5; OP-17 PENDING.
Network: first POST reaches server and commits, client loses ACK.
Event: scheduled retry of SAME OP-17.
Expected:
  server business effect exactly once;
  client accepts identical receipt;
  local state ACKED only after verified receipt;
  no second report created.
~~~

Một mock chỉ trả timeout mà **không mô phỏng server commit** chưa test đúng tình huống ACK-lost. Đây là nguyên nhân thường gặp gây duplicate dữ liệu ngoài hiện trường.

### 16.3. Test các ngưỡng thời gian theo intent

~~~text
UI feedback deadline: 300 ms (hypothetical)
Local commit budget: 1,000 ms (hypothetical)
Network upload expected minimum: 80,000 ms for 2 MB/200 kbit/s
Background scheduling: no exact due-time guarantee
~~~

Các ngưỡng có **mục đích khác nhau**, không ghép thành một `timeout=1000ms` duy nhất. Khi mạng yếu, UX cần **local progress + durable queue**, không ép server ACK vào local-save deadline.

### 16.4. Assert số attempts và bytes

Một test HTTP-level nên ghi:

- Operation/request ID.
- HTTP method/status/response category.
- Account scope token đã giả lập, không log credential thật.
- Number of attempts, `Retry-After` handling.
- Bytes sent and received by request class.
- Local commit/remote ACK timestamps.
- Whether canceled operation was persisted.

Không chỉ assert “status cuối = SUCCESS”, vì có thể app tạo 5 POSTs và server vô tình đã xử lý 5 lần.

### 16.5. Network failure insertion points

~~~text
Before DNS resolution
During TCP/TLS connection
Before first response byte
Mid-response after partial bytes
Mid-upload after partial bytes
After server commits but before client receives ACK
After ACK but before local DB marks operation ACKED
After user logs out and account B logs in
~~~

Mỗi điểm có semantics khác; test `read timed out` không bao trùm tất cả.

### 16.6. Compare a variant by same profile

~~~text
B0: full JPEG fetched on list page, no thumbnail.
V1: thumbnail 300 kB fetched only for visible rows.

Compare under SAME N-LIMITED profile:
  on-wire bytes, preview latency, memory peak, scroll jank.
Also verify:
  quality enough for list purpose;
  original photo remains available when explicitly opened;
  no auth/cache leak between users.
~~~

Không chấp nhận “faster” nếu V1 vô tình không hiển thị bất kỳ ảnh nào.

### 16.7. CI theo tầng

| Tầng | Khi chạy | Chứng cứ |
| --- | --- | --- |
| Unit | Mỗi PR | Retry policy, cache key, owner scope, state transitions. |
| Repository integration | PR hoặc nightly | 304/503/ACK-lost, DB/outbox consistency. |
| UI automation | Nightly | Save/cancel/offline/reconnect/large data visible. |
| Benchmark device | Nightly/release | Startup/frame/DB latency on real low-end cohort. |
| Network shaping device | Nightly/release | RTT/bandwidth/loss effect with verified profile. |
| Energy/thermal manual/automated | Release | Long-run workload, heat, battery and memory pressure. |

Chỉ một nhóm test xanh không thể thay kết luận toàn bộ; report tầng nào **NOT RUN**.

### 16.8. Detect regression và kiểm định chức năng

Khi thay đổi code giúp giảm 20% median nhưng P95 tăng gấp đôi, có thể ảnh hưởng tail UX. Phân tích **bảng phân phối và trace**. Sau optimization, test login A/B, reimport/retry idempotency, storage full, offline local save, accessibility và background restrictions.

### 16.9. Test contamination và teardown

Nếu test thay network shaping/system font/battery saver:

- Ghi trạng thái ban đầu.
- Dùng dedicated device/test network.
- Xác nhận profile thật sự áp dụng trước mỗi case.
- Restore sau case, không để case khác thừa hưởng network 400 kbit/s.
- Reset fake data, cache state, test account/tokens theo plan.
- Nếu restore thất bại, **dừng hoặc đánh dấu invalid**, không suy ngẫu nhiên là regression.

### 16.10. Report kết quả có độ tin cậy

~~~text
Case ID / User journey:
Platform/device/OS/build:
Network shaping tool and measured effective profile:
Dataset/cache state:
Number of runs / warm-up:
Metric definitions and timing markers:
P50, P90, P95, max, fail rate:
CPU/frame/memory/native/energy if measured:
Correctness assertions:
Actual evidence:
PASS / FAIL / NOT RUN / N/A:
Limitations and remaining risks:
~~~

Không điền số **Expected** vào **Actual** khi test chưa chạy; một phép tính transfer lower bound không phải measured network latency.

## 17. Flutter, React Native, Kotlin Multiplatform và native plugin performance

### 17.1. Chọn đa nền tảng không loại bỏ OS bottleneck

Flutter, React Native và KMP có thể giúp chia sẻ UI/domain code, nhưng cùng một network profile vẫn có **RTT, throughput và loss**; image pipeline vẫn dùng decoded memory/graphics; Android và iOS vẫn áp **background/thermal/memory pressure** riêng. Không gọi framework X nhanh hơn Y chỉ dựa demo hello-world, benchmark trên máy khác hoặc một FPS screenshot.

| Chủ đề | Android native | iOS native | Flutter | React Native | KMP |
| --- | --- | --- | --- | --- | --- |
| CPU/UI | ART/Compose/Views, RenderThread. | Swift/Obj-C/SwiftUI/UIKit, Core Animation. | Dart isolate + engine/rendering. | JS runtime + native rendering/bridges. | Shared Kotlin + platform UI/runtime. |
| Frames | FrameTimeline/Perfetto, Macrobenchmark. | Instruments hitches/Core Animation. | DevTools frame/CPU tooling và device trace. | JS profiler + native frame tools. | Android/iOS tools theo render stack. |
| Memory | Managed + native/GPU. | ARC + native/graphics. | Dart heap + engine/native plugin. | JS heap + native modules/images. | Kotlin/shared objects + platform bridges. |
| Network | OkHttp/Retrofit/URL stack etc. | URLSession/Network.framework. | Dart `http`/Dio, native plugins. | JS fetch/network library + native. | Shared client + platform engine. |
| Background | WorkManager/OS policy. | BGTask/URLSession background. | Plugins must honor Android/iOS policy. | Native modules/services policy. | Platform adapters needed. |

Tùy version/framework, mỗi tool và API khác nhau; điều phải **so được** là user-level SLO và test environment.

### 17.2. Flutter DevTools Performance

Flutter DevTools có các công cụ performance, frame chart/CPU profiling/memory analysis tùy version. Điều tra build mode:

- Không đo production performance từ debug hot reload session.
- Kiểm shader compilation/asset decode, UI vs raster workload.
- Tối ưu `ListView.builder`, item keys và image cache theo profiling.
- Tránh làm JSON parse nặng trên UI isolate nếu dữ liệu lớn; có thể dùng isolate/compute với tradeoff dữ liệu chuyển.
- Kiểm platform views/camera/map plugins trên cả hai OS.

**Một widget test chạy nhanh không chứng minh Flutter raster thread không rớt frame trên device yếu.**

### 17.3. Flutter offline và subscriptions

Networking client/repository cần bounded retries, caching, pending outbox và cleanup streams/timers; state holder/BLoC/Riverpod không tự làm HTTP mutation idempotent. Khi user A→B, provider scope, cache key và background plugin phải theo owner. Test network 400 kbit/s và mất ACK như các nền tảng khác.

### 17.4. React Native JS thread và native UI

Các ứng dụng React Native có JS event loop/bridge hoặc kiến trúc runtime native khác theo version; JS work nặng, parsing, re-renders, asset transforms có thể làm input response chậm, trong khi native main/UI thread cũng có bottleneck riêng. Sử dụng **JS profiling và Android/iOS native profiling**, không suy JS heap stable nghĩa native image memory stable.

### 17.5. React Native lists và network

Với `FlatList`/virtualized lists:

- Stable keys và windowing phù hợp.
- Tránh render 5.000 rows ngay từ đầu.
- Test overscan/windowSize tradeoff giữa RAM và blank cells.
- Thumbnails có size/cache policy.
- Debounce search và hủy stale requests.
- `useEffect` cleanup tránh duplicate network fetch.

Giảm render count chỉ có ý nghĩa nếu UI **không thiếu rows, accessibility focus và scroll position**.

### 17.6. Kotlin Multiplatform shared networking

Một shared repository có thể chia sẻ error taxonomy, paging, retry và offline state machine. Nhưng Ktor/HTTP engine, TLS, caching, background scheduling và thread/actor bridges có thể khác giữa Android/iOS. Kiểm chung bằng **contract tests**, đo riêng trên device:

~~~text
commonTest:
  cache key, pagination invariants, idempotency, retry budget.

androidInstrumented:
  actual network client + Room/WorkManager + CPU/memory/frames.

iOS XCTest/device:
  URLSession/engine behavior + native persistence/background +
  SwiftUI/ARC/energy/thermal measurements.
~~~

### 17.7. Plugin native là một nguồn performance risk

Camera, maps, local database, encryption và image compression plugins có thể tạo native resource leaks hoặc copy large byte arrays qua bridge. Đo **peak memory và transfer copies** khi tải/giải mã 3 MB file; tránh sửa chỉ trong JS/Dart khi native side đang giữ 24 MB decoded buffer.

### 17.8. Differential fixture, không differential pixel

Chia sẻ:

- Report R-101, OP-17, 500 rows/10 pending, same network profile.
- Expected local/remote state.
- Same unit conversion/payload byte budget.
- Same user-level time markers.
- Same correctness cases A→B/ACK-lost/offline.

Không ép Android Macrobenchmark vs iOS XCTest dùng cùng số frame metrics hoặc timestamp semantics; ghi platform-specific tooling và so trải nghiệm tương đương.

### 17.9. Cross-platform build modes

Flutter debug/profile/release, React Native development/production, KMP Kotlin/native runtime optimization và Android/iOS debug instrumentation khác nhau. **So performance trên production-like builds**, dùng debug builds để chẩn đoán. Một cải thiện do build mode đổi không phải bằng chứng code optimization.

### 17.10. Tác động đến lựa chọn công nghệ

Khi team quyết định native/đa nền tảng, cân nhắc khả năng **profile hai OS, xử lý background transfers, giới hạn native image memory, kiểm thử trên thiết bị yếu và mạng mất ổn định**. Tốc độ viết UI không thể thay bằng chứng production performance và data correctness.

## 18. Ma trận 80 ca P01–P80: hiệu năng và tính đúng trên thiết bị/mạng giới hạn

**Đây là test plan, không phải 80 ca đã chạy.** Với mỗi ca, ghi điều kiện thiết bị/OS/build, network profile có kiểm chứng, data/cache state, thao tác, metric và Expected/Actual/evidence. Các ca mặc định **độc lập**, không cộng dồn counters/attempts/trạng thái từ ca trước trừ khi case ghi rõ sequence.

### 18.1. P01–P08: lựa chọn cohort và độ tin cậy benchmark

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P01** | Test chỉ trên máy phát triển mạnh. | Không claim SLO thiết bị yếu PASS; cần target cohort. |
| **P02** | Ghi profile low-end Android thật. | Có model, OS, CPU/RAM, refresh, storage, thermal, battery, app build. |
| **P03** | Ghi profile iPhone đời cũ thật. | Xác định OS/model, Low Power Mode, available storage, app build. |
| **P04** | Trộn 10 cold + 10 warm startups trong một median. | Test/report ngăn trộn modes; tính phân phối riêng. |
| **P05** | 20 mẫu startup sorted, nearest-rank. | P50/P90/P95 với convention và N được ghi. |
| **P06** | So benchmark debug với release-like. | Không claim % cải thiện của code khi build flags khác. |
| **P07** | Thiết bị nóng ở run 40. | Thermal được ghi; không cherry-pick run cho kết luận. |
| **P08** | Chỉ CPU time giảm nhưng user content chưa hiện. | Đo TTMC riêng, không kết luận UX nhanh hơn. |

### 18.2. P09–P16: Android startup và local data

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P09** | Android cold start với 500 cached rows/offline. | Macrobenchmark TTID và TTMC marker tách biệt. |
| **P10** | Warm/hot start từ back stack. | Timings ghi đúng startup mode; không gộp cold. |
| **P11** | Application startup nạp tất cả ảnh full. | Perfetto/root path chỉ ra bottleneck, ưu tiên defer/thumbnail. |
| **P12** | Room query 5.000 rows thiếu index. | Query plan/DB timing cho before/after, không đoán chỉ vì index. |
| **P13** | Login A→B khi cached A còn. | Chỉ data B authorized được coi meaningful content. |
| **P14** | TTFD được báo ngay khi skeleton xuất hiện. | Test marker bác early report; TTMC theo dữ liệu thật. |
| **P15** | Baseline Profile trước/sau trên same device. | Đo actual deployment và startup distribution, không giả universal win. |
| **P16** | Startup offline, remote fetch timeout. | Cached list usable, error/status đúng, không block UI vô hạn. |

### 18.3. P17–P24: Android frame, memory và storage

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P17** | Fling 100 rows ở 60 Hz. | FrameTimeline/JankStats theo actual deadlines, record refresh rate. |
| **P18** | Fling trên device 120 Hz. | Không dùng ngưỡng 16 ms cố định; compare metrics hợp lệ. |
| **P19** | Compose recomposition làm tăng network requests. | Test fake repository bắt request duplication, sửa side effects. |
| **P20** | List decode ảnh 3.000×2.000 tại main thread. | Jank/CPU/decoded memory trace, thử thumbnail/downsample. |
| **P21** | Managed heap ổn nhưng GPU/native tăng. | Có native/graphics profile, không claim “no memory issue”. |
| **P22** | DB 5.000 rows + 100 pending outbox. | List/page query vẫn bounded, không load blobs full. |
| **P23** | Storage gần đầy khi Save Draft. | Local failure rõ, draft recoverable, không false success. |
| **P24** | Process bị kill khi background. | Durable draft/operationId restored, không nhân sync. |

### 18.4. P25–P32: Android năng lượng, WorkManager, thermal

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P25** | Battery Saver on + pending upload. | Outbox bền, status truthful, không đòi worker chạy đúng giây. |
| **P26** | WorkManager NetworkType.CONNECTED nhưng backend 503. | Worker xử lý request result, không coi CONNECTED = server OK. |
| **P27** | App resume 10 lần enqueue retry. | Job/attempt count bounded, không 10 duplicate uploads. |
| **P28** | 2 MB upload ở uplink 200 kbit/s. | Timeout policy không mâu thuẫn 80 s theoretical lower bound. |
| **P29** | Kết hợp camera + upload gây thermal state change. | Time/memory/thermal recorded, không stress quá mức an toàn. |
| **P30** | Nonessential thumbnails prefetch quá nhiều. | Concurrency/bytes được đo, giảm priority khi cần. |
| **P31** | App kill trong lúc server có thể đã commit. | Same operationId receipt reconciliation, không duplicate effect. |
| **P32** | Energy report lấy một lần và công bố mAh tuyệt đối. | Report bác overclaim; cần công cụ/cohort phù hợp. |

### 18.5. P33–P40: iOS startup, Instruments và background

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P33** | iOS launch trên iPhone cũ với local R-101. | Marker đến meaningful list, không chỉ launch screen. |
| **P34** | UIKit/SwiftUI scroll image-heavy list. | Instruments time/hitches/Allocations tìm bottleneck. |
| **P35** | JSON parse lớn trên MainActor. | CPU/thread trace, off-main design giữ UI responsive. |
| **P36** | XCUITest measure string formatting nhỏ. | Chỉ claim microbenchmark, không claim whole-app scroll. |
| **P37** | MetricKit nhận aggregate ngày sau. | Phân biệt delayed field metric với trace tức thì. |
| **P38** | iOS scene background, pending upload. | OS policy/background URLSession expectations đúng, không guarantee schedule. |
| **P39** | iPhone Low Power Mode + camera preview. | Battery/thermal/performance profile đúng môi trường. |
| **P40** | Process killed under memory pressure. | Draft/outbox restored, jetsam không tự gọi ARC retain cycle. |

### 18.6. P41–P48: mạng có RTT cao, băng thông thấp và mất gói

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P41** | JSON 600 kB, 400 kbit/s lý tưởng. | Tính **12 s** payload lower bound, không đoán 1,2 s. |
| **P42** | JSON compressed 120 kB, same network. | **2,4 s**, tiết kiệm 80% bytes so 600 kB fixture. |
| **P43** | Thumbnail 300 kB, downlink 400 kbit/s. | **6 s** ideal transfer; total measured khác. |
| **P44** | Full photo 3 MB, downlink 400 kbit/s. | **60 s** ideal; không block list trên ảnh full. |
| **P45** | Upload 2 MB, uplink 200 kbit/s. | **80 s** ideal; timeout business hợp lý. |
| **P46** | Sáu request tuần tự, RTT 450 ms. | Khoảng **2,7 s RTT-only** theo giả định min một RTT/request. |
| **P47** | Loss 2%, jitter ±100 ms. | Đo nhiều runs/P95; không đơn giản cộng 2% thời gian. |
| **P48** | Network monitor connected nhưng API không truy cập. | Phân loại request error, không claim backend reachable. |

### 18.7. P49–P56: API bytes, caching và pagination

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P49** | First page trả full 5.000 reports. | Đánh giá paging/projection, time-to-first-content giảm theo đo. |
| **P50** | Page size quá nhỏ trên RTT cao. | Request count/round trips được đo, không chọn page vô căn cứ. |
| **P51** | `If-None-Match` trả 304 với cached body hợp lệ. | Dùng đúng cached body owner A, không coi 304 = empty. |
| **P52** | 304 nhưng chưa có cached body. | Safe refetch/fallback, không render dữ liệu bịa. |
| **P53** | User A→B, cùng cache key URL. | B không đọc body A; account/session partition. |
| **P54** | 10 thumbnails đồng thời trên 400 kbit/s. | Concurrency bounded, priority viewport, no guaranteed 10x speed. |
| **P55** | JSON gzip tiết kiệm bytes nhưng CPU decode lớn. | End-to-end CPU/bytes comparison, không chỉ compression ratio. |
| **P56** | CDN cache hit vs miss. | Network/cache state recorded, report tách distributions. |

### 18.8. P57–P64: timeout, retry, offline và transaction

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P57** | RetryTransient với 3 transient failures. | Exactly 3 attempts, bounded delays, no infinite loop. |
| **P58** | API 401/403/409. | Re-auth/deny/conflict theo taxonomy, không blind retry. |
| **P59** | 429/503 kèm Retry-After. | Respects policy and retry budget, không hammer server. |
| **P60** | POST committed, ACK lost, retry OP-17. | One server business effect, same durable operationId. |
| **P61** | User cancels after bytes sent. | Không suy rollback; reconcile receipt, giữ local draft. |
| **P62** | Network offline tại local save. | Local transaction success, outbox pending, UI không báo remote ACK. |
| **P63** | Storage full trước DB commit. | LOCAL_FAILED, không giả thành công, bảo vệ draft. |
| **P64** | User A logout, B login giữa retry A. | Không upload A bằng token B hoặc hiển thị A dưới B. |

### 18.9. P65–P72: đa nền tảng, accessibility và integration

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P65** | Flutter debug profile so với release. | Không suy framework perf từ hot reload mode. |
| **P66** | Flutter Dart heap stable, native camera memory tăng. | Profile native side, không false-pass. |
| **P67** | RN JS fetch/list re-render chậm. | JS + native frame profiles, không tối ưu sai layer. |
| **P68** | KMP shared retry tests PASS, iOS engine chưa đo. | Report COMMON PASS, IOS DEVICE NOT RUN. |
| **P69** | Screen reader trên loading/pending state. | Labels/states accessible, không spam percentage. |
| **P70** | Window compact + large text + poor network. | Save reachable, data persistence không phụ thuộc skeleton. |
| **P71** | Theme/recomposition khi upload. | Không duplicate requests hoặc mất account scope. |
| **P72** | Client cache owner filter bị bỏ để tăng tốc. | Security regression FAIL dù TTMC cải thiện. |

### 18.10. P73–P80: phát hành và chất lượng bằng chứng

| ID | Thiết lập/thao tác | Expected / bằng chứng |
| --- | --- | --- |
| **P73** | Only emulator benchmark available. | Explicit REAL LOW-END DEVICE NOT RUN, no broad claim. |
| **P74** | Only Wi-Fi fast test available. | N-LIMITED transfer and packet-loss tests NOT RUN. |
| **P75** | Proxy profile label nhưng chưa verify effective RTT. | Case invalid/not measured; không báo PASS. |
| **P76** | CPU median cải thiện, P95 user journey xấu đi. | Chẩn đoán tail regression; không chỉ nói “faster”. |
| **P77** | Heap dump/log chứa token/PII. | Evidence security FAIL tới khi sanitized. |
| **P78** | Network shaper còn bật cho test sau. | Teardown/restore failure phát hiện và loại contamination. |
| **P79** | SLO pass với cache warm, cold cache fail. | Báo riêng mỗi condition, không gộp để che lỗi. |
| **P80** | Release gate với chỉ vài unit tests PASS. | Đối chiếu device/network/integration/energy NOT RUN và risk blockers. |

### 18.11. Mẫu evidence cho P60 — mất ACK

~~~text
Case: P60
Layer: fake HTTP server + repository integration + backend contract
Before: account A, R-101 revision 5, OP-17 PENDING
Action:
  POST OP-17 reaches server, business transaction commits;
  client loses HTTP ACK;
  retry sends SAME OP-17 after bounded backoff.
Expected:
  server business commit count = 1;
  client receives existing receipt on retry;
  local operation marked ACKED only after receipt;
  no OP-18 duplicate.
Actual: ...
Evidence: sanitized server operation ledger and client trace
Result: PASS / FAIL / NOT RUN
Unverified:
  cellular radio/thermal unless run in device shaping test.
~~~

### 18.12. Báo cáo không đánh đồng các lớp test

~~~text
UNIT_RETRY_POLICY            PASS / FAIL / NOT RUN
HTTP_REPOSITORY_INTEGRATION  PASS / FAIL / NOT RUN
LOCAL_DB_PROCESS_RESTORE     PASS / FAIL / NOT RUN
ANDROID_MACROBENCHMARK      PASS / FAIL / NOT RUN
IOS_INSTRUMENTS              PASS / FAIL / NOT RUN
SHAPED_NETWORK_DEVICE       PASS / FAIL / NOT RUN
BATTERY_THERMAL_DEVICE       PASS / FAIL / NOT RUN
BACKEND_IDEMPOTENCY_ACL      PASS / FAIL / NOT RUN
~~~

Chỉ ghi PASS nếu **thực chạy với Actual/evidence**. Test không áp dụng được ghi N/A kèm lý do; không dùng N/A để che một điều kiện sản phẩm phải hỗ trợ.

## 19. Bài thực hành FieldNotes: phép tính, profiling và test trong mạng yếu

### 19.1. Bối cảnh và fixture chung

FieldNotes chạy trên Android/iOS, cho kỹ thuật viên xem báo cáo, ghi nháp và gửi ảnh chứng cứ. **Các nhánh A–K dưới đây độc lập** trừ khi mô tả timeline; không cộng số retries, số reports hoặc thời gian từ nhánh này sang nhánh khác.

| Dữ kiện | Giá trị giả định | Ghi chú |
| --- | --- | --- |
| Account A | `user-A`, chỉ được mở R-101 | Tài khoản thử nghiệm. |
| Account B | `user-B`, chỉ được mở R-202 | Không có quyền trên R-101. |
| Local draft | `D-17` của A, localRevision 5 | Có transaction local bền. |
| Upload operation | `OP-17`, owner A, PENDING | Identity giữ qua retries. |
| Dữ liệu list | Small 20, medium 500, large 5.000 rows | Mỗi scenario chọn một fixture. |
| Ảnh | JPEG 3 MB; thumbnail 300 kB | Dùng bytes thập phân. |
| Ảnh hiển thị | 3.000×2.000 pixel, 4 B/pixel RGBA model | Chỉ là decoded-size illustration. |
| Link download | 400 kbit/s | Nominal cap. |
| Link upload | 200 kbit/s | Nominal cap. |
| Link RTT | 450 ms, loss setting 2% | Jitter giả định biến thiên ±100 ms. |
| JSON | 600 kB uncompressed, 120 kB compressed | Ratio 5:1 chỉ trong bài tập. |
| App state | Có local cache cho R-101; B cache riêng. | Không coi cache là quyền backend hiện tại. |
| Test devices | Một low-end Android, một iPhone cũ được nhóm chọn | Phải điền model/OS khi chạy thật. |

**Toàn bộ số liệu là bài tập**, không phải kết quả thật của thiết bị hoặc nhà mạng. Không đưa PII, token hay ảnh thực vào performance artifacts.

### 19.2. Phần A — Đọc mẫu cold startup

Cho **20 số đo giả** (ms), đã sắp tăng, là **một scenario độc lập** từ thiết bị Android mục tiêu với local list seeded:

~~~text
1100 1120 1150 1180 1200
1210 1230 1250 1280 1300
1320 1360 1400 1450 1520
1600 1750 1900 2300 2800
~~~

Yêu cầu:

1. Tính **P50, P90, P95** theo nearest-rank, N=20.
2. Với mục tiêu **P95 ≤ 2.500 ms** giả định, đánh giá kết quả của dataset này, nhưng không gọi thực nghiệm đã PASS.
3. Giải thích vì sao max 2.800 ms và P95 2.300 ms có thể cùng tồn tại.
4. Nêu vì sao sample 20 quá ít để nói “95% users đạt mục tiêu”.
5. Phân biệt cold start, TTID và TTMC nếu endpoint của phép đo là skeleton thay vì local rows.

**Đầu ra A:** bảng số có công thức, convention, percentiles, size, target và phần limitations.

### 19.3. Phần B — Tính bandwidth budget

Dùng đúng profile ở 19.1. Không tự thêm RTT vào công thức `8B/R` làm measured time. Tính:

~~~text
B1: 600 kB list JSON download.
B2: 120 kB compressed JSON download.
B3: 300 kB thumbnail download.
B4: 3 MB original JPEG download.
B5: 2 MB attachment upload.
~~~

Yêu cầu cận lý tưởng, tính % bytes và số giây tiết kiệm B1→B2; B4→B3. Giải thích latency sẽ ra sao khi thêm RTT, loss, TLS và server parse. **Không đoán thực tế sẽ chỉ bằng cận lý tưởng**.

### 19.4. Phần C — RTT và request chain

Giả sử đúng **6 requests tuần tự**, mỗi request tốn ít nhất một RTT 450 ms trên connection đã sẵn sàng, bỏ qua payload. Tính cận RTT-only. Sau đó đề xuất thay đổi:

- Gộp summary fields để giảm N+1.
- Request độc lập có thể chạy song song bounded.
- Prefetch khi viewport gần chạm trang sau.
- Không nhân full-image downloads.
- Xem HTTP connection reuse và cache.

Trả lời: nếu chuyển sáu requests sang HTTP/2 multiplexed, **có được giữ nguyên công thức 6 × RTT không?** Không; cấu trúc phụ thuộc request khác.

### 19.5. Phần D — Decoded image memory

Với ảnh 3.000×2.000 pixels và model RGBA 4 byte/pixel:

~~~text
One fully decoded RGBA image:
  3000 × 2000 × 4 = ? bytes.
Five simultaneously retained decoded images:
  5 × one-image bytes = ? bytes.
~~~

Yêu cầu quy đổi ra MB thập phân và chỉ rõ tại sao không thể coi **file JPEG 3 MB** tương đương decoded memory. Đề xuất downsampling/lazy image loading/cache eviction với lưu ý **ảnh nguồn chứng cứ không bị đổi**. Native buffers/GPU copies có thể làm footprint thật khác phép tính.

### 19.6. Phần E — Retry timeline không có jitter

Scenario độc lập:

~~~text
maxAttempts = 4, including initial attempt.
base backoff = 1 second.
exponential delays = 1, 2, 4 seconds.
All attempts fail transiently.
Jitter = 0 for deterministic test.
No Retry-After provided.
~~~

Yêu cầu tính **thời điểm bắt đầu từng attempt** từ T0 và tổng backoff. Viết test bằng Android `runTest` hoặc Swift fake Clock/actor gate. **Không dùng `Thread.sleep`/ `Task.sleep` tùy hứng**. Sau attempt 4, giữ trạng thái chờ/error đúng, không loop vô hạn.

### 19.7. Phần F — Mất ACK sau server commit

~~~text
Baseline F:
  A has locally saved D-17.
  OP-17 queued for upload.

T0: client sends OP-17.
T1: server commits the mutation exactly once.
T2: connection fails before client receives ACK.
T3: client retries SAME OP-17 after backoff.
T4: server returns stored receipt for OP-17.
~~~

Yêu cầu định nghĩa **đủ ba test tầng**: fake HTTP contract, local DB/outbox receipt transaction, backend authenticated idempotency. Khi client chỉ thấy timeout tại T2, UI ở PENDING/UNKNOWN chứ không SERVER_ACKED; sau verified T4 có thể chuyển ACKED. **Đừng cấp OP-18 mới cho cùng logical mutation**.

### 19.8. Phần G — Offline/low-memory recovery

~~~text
Baseline G:
  Local D-17 revision 5 committed.
  OP-17 PENDING.
  R-101 cached for account A.

T0: app goes offline.
T1: user backgrounds app.
T2: OS kills app process due to memory pressure.
T3: app is relaunched while offline.
~~~

Expected:

- R-101 hiển thị từ đúng cache A theo policy.
- D-17 revision 5 vẫn đọc được từ durable storage.
- Outbox vẫn **một OP-17**.
- Không hiển thị server ACK chưa có.
- Không nhân upload chỉ vì cold start.

Thiết kế test phân biệt **Activity recreation** với actual OS process death; người học ghi evidence từ device.

### 19.9. Phần H — Chuyển tài khoản khi mạng hồi phục

~~~text
Baseline H (independent):
  A has pending OP-17 and cached R-101.
User logs out A, then logs in B.
Network returns; background worker wakes.
~~~

Yêu cầu: không upload A với token B, không render R-101 dưới B, không dùng ETag A làm ETag B. Nêu server ACL cần chứng minh riêng bằng authenticated API tests; performance phải giữ correctness.

### 19.10. Phần I — Thiết kế thực nghiệm thumbnail

Hai biến thể:

~~~text
B0: list downloads full JPEG 3 MB.
V1: list downloads thumbnail 300 kB.
Both use same 400 kbit/s profile and same image semantics.
~~~

Người học cần lập **hàng đợi đo**: time to first preview, bytes, decoded memory peak, frame jank khi cuộn, số request và ảnh gốc vẫn truy cập ở detail. Nếu user cuối cùng cần full photo, có thể trả chi phí **khi mở detail**, không nhất thiết trên first list render.

### 19.11. Phần J — Báo cáo thực nghiệm hai OS

~~~text
Report ID: FIELDNOTES-LOWEND-NET
Device Android / API / SoC / RAM:
Device iOS / iOS version:
Build and commit:
Fixture: A / B / R-101 / D-17 / OP-17
Network shaper / confirmed down/up/RTT/loss:
Cache state and dataset size:
Thermal/battery state:
Action and timing start/end markers:
Runs and percentile convention:
Expected SLO:
Actual values (measured):
Correctness checks:
Perfetto/Instruments/network trace references (sanitized):
PASS / FAIL / NOT RUN:
Known limitations and next experiment:
~~~

**Nếu chưa thực chạy, ghi NOT RUN** chứ không chép đáp án số học từ bài tập vào ô Actual measured.

### 19.12. Worksheet tự làm

~~~text
A. P50 = ... ms; P90 = ... ms; P95 = ... ms
B. JSON 600 kB = ... s; 120 kB = ... s
   bytes saved = ...%; ideal seconds saved = ...
   thumbnail 300 kB = ... s; full photo 3 MB = ... s
   upload 2 MB at 200 kbit/s = ... s
C. Six serial RTTs at 450 ms = ... s
D. One RGBA decoded image = ... MB; five = ... MB
E. Attempt start times: t0=... t1=... t2=... t3=...
   total backoff = ... seconds
F. ACK-lost retry uses operation ID = ...
G. After process kill and offline relaunch:
   draft revision = ..., pending operation count = ...
H. Account B must never receive/can never read ...
I. Which metrics are not proved by ideal bandwidth arithmetic?
J. Which layers are PASS, FAIL, NOT RUN based on your actual runs?
~~~

### 19.13. Đáp án tự đối chiếu — chỉ cho fixture giả

- **A:** Nearest-rank N=20: P50 = giá trị thứ 10 = **1.300 ms**; P90 = thứ 18 = **1.900 ms**; P95 = thứ 19 = **2.300 ms**; max = **2.800 ms**. So với SLO giả định P95 ≤ 2.500 ms thì **dataset ví dụ đạt theo phép tính**, nhưng **không phải test device thực và N=20 quá nhỏ** để suy rộng.
- **B:** 600 kB ở 400 kbit/s = **12 s**; 120 kB = **2,4 s**, tiết kiệm **480 kB = 80% bytes**, **9,6 s** truyền lý tưởng. Thumbnail 300 kB = **6 s**, JPEG 3 MB = **60 s**, tiết kiệm **54 s = 90% bytes** khi chỉ preview; upload 2 MB ở 200 kbit/s = **80 s**.
- **C:** 6 × 450 ms = **2.700 ms = 2,7 s** RTT-only khi có **sáu chuỗi phụ thuộc tuần tự** theo giả định; không dùng con số này cho requests parallel/multiplexed.
- **D:** Một ảnh decoded = **24.000.000 bytes = 24 MB** thập phân; năm ảnh = **120 MB**, chưa tính copies, metadata, caches/GPU. Không coi JPEG file size là decoded memory.
- **E:** Timestamps bắt đầu attempts **0 s, 1 s, 3 s, 7 s**, tổng ba delays **7 s**; sau attempt 4 dừng. Không cộng thời gian network xử lý vào timeline lý tưởng này.
- **F:** Retry giữ **OP-17**, không tạo OP-18; một server business effect khi idempotency contract đúng; client đánh ACKED chỉ khi verified receipt.
- **G:** D-17 **localRevision 5**, **một OP-17** còn PENDING, R-101 cache A được hiện theo policy; không false ACK.
- **H:** User B không được thấy/nhận **R-101, A cached response, A operation hoặc token**; ACL phải test trên backend.
- **I:** Arithmetic không chứng minh DNS/TLS timing, loss effects, CPU decode, frame jank, battery/thermal, real network throughput, backend processing hoặc correctness.
- **J:** Chỉ ghi PASS/FAIL khi có Actual/evidence từ từng tầng, nếu chưa chạy **NOT RUN**.

Đáp án được cố định theo **đơn vị, assumptions và convention của bài tập**, không được dùng làm benchmark cho tất cả Android/iOS devices hoặc “tốc độ 3G” ngoài đời.

## 20. Checklist nghiệm thu, runbook chẩn đoán và tiêu chí release

### 20.1. Kiểm soát môi trường và thiết bị

- [ ] Có ít nhất một **thiết bị Android mục tiêu yếu** và một **thiết bị iOS mục tiêu** nếu sản phẩm hỗ trợ cả hai hệ.
- [ ] Ghi model/SoC/RAM/OS/app build/storage/refresh rate/battery saver/thermal state.
- [ ] Phân biệt số RAM tổng, khả dụng và process footprint; không bịa số unavailable.
- [ ] Chạy release-like/profileable build thích hợp, debug dùng để tìm lỗi.
- [ ] Ghi dataset 20/500/5.000 rows, số ảnh, pending outbox, cache state.
- [ ] Có cold/warm/hot startup scenarios riêng.
- [ ] Có warm-up trước runs cần warm caches.
- [ ] So before/after dưới conditions tương đương, kiểm drift do nhiệt.
- [ ] Có sample count, percentile method, P50/P90/P95, outliers và max.
- [ ] Không tuyên bố mọi thiết bị yếu đạt SLO khi mới thử emulator.

### 20.2. Android UI, startup và tài nguyên

- [ ] Macrobenchmark/Perfetto trace có user-level TTMC marker, không chỉ splash/placeholder.
- [ ] Startup không chờ remote API nếu list offline có thể dùng cached data.
- [ ] Baseline Profile deployment được xác minh nếu dùng.
- [ ] Frame timing/deadlines dựa actual refresh rate.
- [ ] Compose/View rendering không parse/decode ảnh lớn trên main thread.
- [ ] LazyColumn/RecyclerView stable keys/items và bounded work.
- [ ] Paging query không tự load 5.000 full rows/blobs.
- [ ] Room có access patterns/index/query plan hợp lý, owner filter không bị loại.
- [ ] Native image/camera/GL buffers được đo ngoài managed heap.
- [ ] Cache thumbnails/images có byte cap và eviction.
- [ ] Storage near-full và process death không làm mất draft/outbox.
- [ ] UI recomposition/theme/rotation không tạo duplicate network mutation.

### 20.3. Android power/worker

- [ ] Battery saver/Doze/background restrictions được kiểm đúng API/OS.
- [ ] WorkManager constraints không bị hiểu là “backend chắc chắn reachable”.
- [ ] Unique work/account scoped theo session và operation ownership.
- [ ] Worker retry idempotent và không nhân POST khi app reopen.
- [ ] Durable uploads không bị cancel chỉ vì UI owner đóng.
- [ ] Thermal trend/throttling được ghi theo công cụ hợp lệ.
- [ ] Không dùng infinite polling/foreground service để lách mọi background policy.
- [ ] Chỉ số energy/CPU wakeups/bytes được giải thích, không bịa mAh.

### 20.4. iOS CPU, UI, memory và background

- [ ] Instruments Time Profiler/animation hitches được dùng cho scenario thực khi cần.
- [ ] UIKit/SwiftUI list không decode full ảnh trên main actor.
- [ ] `@MainActor` không bị block bởi synchronous expensive parsing.
- [ ] OS signpost start/end bọc đúng operation thật, không gắn vào no-op.
- [ ] XCTest microbenchmark không được dùng chứng minh whole-app UX.
- [ ] MetricKit aggregate được phân biệt với on-device immediate trace.
- [ ] SwiftUI view identity/state update không gây duplicate fetch/save.
- [ ] Memory Graph/Allocations/native graphics và memory pressure có evidence riêng.
- [ ] Low Power Mode/thermal state được ghi khi test.
- [ ] BackgroundTasks/URLSession background không hứa due time cố định.
- [ ] App relaunch/offline vẫn đọc draft, outbox, account scope đúng.
- [ ] Test iPad window/keyboard nếu ảnh hưởng workload và feature thực.

### 20.5. Network, API và transfer budgets

- [ ] Profile shaping ghi công cụ/version và **effective down/up/RTT/loss**, không chỉ nhãn “3G”.
- [ ] kbit/s và kB/s, MB và MiB không bị dùng lẫn.
- [ ] Byte budget đo on-wire sau compression, không chỉ số ký tự JSON.
- [ ] Time-to-content tách với HTTP response duration.
- [ ] 304 được dùng khi có cached body hợp lệ, không coi đó là empty list.
- [ ] Cache/body/ETag phân vùng theo actor/account và obey retention.
- [ ] Pagination có deterministic ordering, cursor validity và error handling.
- [ ] Image thumbnail phù hợp viewport, full photo chỉ khi cần.
- [ ] Concurrency có bound; prefetch không chiếm băng thông của Save/critical actions.
- [ ] Server/HTTP status 401/403/409/429/503 được xử lý khác nhau.
- [ ] Timeout cho upload tương thích cận lý tưởng của payload/bandwidth đã chọn.
- [ ] Retry có bounded budget/backoff/jitter và theo Retry-After khi áp dụng.
- [ ] POST mutation có idempotency/revision/receipt contract; timeout không tự coi rollback.
- [ ] Captive portal, DNS failure, partial response, interface switch và offline được test riêng.

### 20.6. Offline, quyền và an toàn dữ liệu

- [ ] Tap Save có UI feedback nhanh nhưng chỉ báo LOCAL_SAVED sau durable commit.
- [ ] Outbox operationId bền qua crash/process death và dùng lại khi retry.
- [ ] User không bị buộc đợi upload 80 s mới được tiếp tục soạn draft.
- [ ] Full downloaded bytes không được coi là remote ACK.
- [ ] Pending upload được bảo toàn khi OS trì hoãn WorkManager/BGTask.
- [ ] User A→B không dùng token B cho job A.
- [ ] Cache/photo/report A không hiển thị dưới B.
- [ ] Backend ACL được test bằng authenticated requests, không chỉ fake repository.
- [ ] Có 409 conflict handling, không tự rollback edit mới.
- [ ] Dữ liệu nhạy cảm không nằm trong URL/log/signpost/HPROF/screenshot công khai.

### 20.7. CI và báo cáo

- [ ] Unit tests đo logic, không công bố network bandwidth từ fake.
- [ ] HTTP integration tests kiểm 304/503/ACK-lost và request counts.
- [ ] Device benchmark báo target model/OS/N/percentile/thermal.
- [ ] Visual/UI tests assert đúng dữ liệu, nút, error/offline states.
- [ ] Memory/energy/thermal tests ghi đúng phương pháp và thời lượng.
- [ ] Test network settings được reset, không làm nhiễm ca sau.
- [ ] Planned tests P01–P80 có status chính xác PASS/FAIL/NOT RUN/N/A.
- [ ] Data fixtures không dùng account sản xuất.
- [ ] Baselines được review, không auto-accept performance regression.
- [ ] SLO được xác định theo **user journey trên cohort**, không ngưỡng mặc định cho mọi device.

### 20.8. Runbook: cold start chậm trên điện thoại yếu

~~~text
1. Confirm cold vs warm state and local DB/cache fixture.
2. Record TTID and TTMC separately, with exact markers.
3. Capture Perfetto/Macrobenchmark or Instruments trace.
4. Look for synchronous Application startup, provider, disk,
   JSON/DB decode, class loading and first UI draw.
5. Check whether remote API blocked local cached content.
6. Move nonessential work off critical path, preserve auth checks.
7. Re-run same device/build/cache scenario with N samples.
8. Check no stale/unauthorized rows became visible.
~~~

Không gọi “cold start nhanh hơn” nếu chỉ làm splash render sớm còn dữ liệu hữu ích vẫn chậm.

### 20.9. Runbook: cuộn list bị giật, ảnh tải chậm

~~~text
1. Record device refresh rate, dataset and image sizes.
2. Capture frame deadlines, main/UI thread and GPU timeline.
3. Identify decoding, parsing, layout, GC or upload contention.
4. Measure on-wire thumbnails vs full JPEG bytes.
5. Downsample/cache bounded; use lazy item/windowing correctly.
6. Keep stable report identities and state scopes.
7. Re-profile jank and memory after warm-up.
8. Validate no missing images/rows or broken accessibility.
~~~

Đừng “fix jank” bằng ẩn toàn bộ thumbnails; phải bảo đảm UX và bằng chứng đúng.

### 20.10. Runbook: API timeout ở vùng sóng yếu

~~~text
1. Capture actual payload bytes, down/up capacity and RTT.
2. Calculate 8B/R lower bound with correct units.
3. Inspect DNS/TLS/connections, HTTP transaction timings.
4. Check sequential dependency and N+1 requests.
5. Check connect vs read/write vs overall timeout semantics.
6. Evaluate compression/thumbnail/paging when safe.
7. Apply bounded retries with jitter/Retry-After if justified.
8. Do not retry non-idempotent mutation without server contract.
~~~

Nếu upload 2 MB ở uplink 200 kbit/s, cận lý tưởng 80 s không thể chữa chỉ bằng tăng CPU speed.

### 20.11. Runbook: mất ACK khiến tạo báo cáo trùng

~~~text
1. Record one logical operationId and account owner.
2. Check server commit log vs client observed timeout.
3. Check if retry creates a NEW operationId incorrectly.
4. Add server idempotency ledger / version preconditions.
5. Persist receipt and local status transactionally.
6. Test ACK lost after commit + process death + retry.
7. Assert one server business effect, no duplicated report.
8. Verify UI status not prematurely SERVER_ACKED.
~~~

UniqueWork/Task cancellation hoặc disable nút gửi **không thay server-side idempotency**.

### 20.12. Runbook: app nóng hoặc bị kill khi tải ảnh

~~~text
1. Separate managed memory, native image buffers and GPU usage.
2. Inspect full-resolution dimensions and decode concurrency.
3. Capture allocation/thermal/profile on target low-end device.
4. Limit preview size and concurrent image operations.
5. Make image caches bounded, evict under memory pressure.
6. Keep durable drafts/outbox out of evictable cache.
7. Re-run same workload, check native footprint and frames.
8. Check source evidence image fidelity remains acceptable.
~~~

Một `System.gc()` hoặc một log `deinit` không đủ chứng minh native buffers và thermal issues đã xử lý.

### 20.13. Runbook: test results mâu thuẫn

~~~text
Case A: benchmark 800 ms on emulator.
Case B: 2,500 ms on low-end device.

Before changing code:
  verify startup mode, build flags and dataset;
  verify cache warmth and effective network shaping;
  inspect thermals, refresh rates, profiler overhead;
  compare the same TTMC marker definitions;
  review sample N and percentile convention;
  capture traces on the failing cohort.
~~~

**Không lấy trung bình 800 và 2.500 rồi báo “1.650 ms chung”** khi hai cohorts khác điều kiện.

### 20.14. Mười hai câu hỏi chặn phát hành

1. Có bằng chứng trên **thiết bị yếu thật**, không chỉ emulator?
2. Có test **mạng hạn chế** với effective bandwidth/RTT/loss được kiểm không?
3. Cold startup TTMC có được định nghĩa bằng nội dung thật, không chỉ skeleton?
4. Jank metrics có dùng actual device refresh rate?
5. Memory image buffers/native resources có nằm trong phép đo?
6. Storage gần đầy và process death có làm mất draft không?
7. Battery Saver/Low Power Mode có làm worker mất pending outbox?
8. Timeout upload có phù hợp kích thước payload và uplink không?
9. Retry 429/503 có budget, Retry-After và tránh storm không?
10. ACK-lost có tạo double submit hoặc false SERVER_ACKED không?
11. Tối ưu cache/paging có làm lộ dữ liệu account A dưới B không?
12. Tests chưa chạy có được đánh NOT RUN và đánh giá risk trước release không?

Nếu chưa có evidence cho **lưu nháp, quyền tài khoản, mạng mất kết nối, các thao tác thiết yếu và thiết bị mục tiêu**, không được kết luận production-ready chỉ vì một benchmark P50 trên Wi-Fi chạy nhanh.
## 21. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 21.1. Android: hiệu năng và tài nguyên

- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): startup/scroll measurement với AndroidX Benchmark.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): tối ưu runtime compilation và startup/runtime performance.
- [Android Developers — App startup time](https://developer.android.com/topic/performance/vitals/launch-time): khái niệm và đo startup/vitals.
- [Android Developers — Render performance](https://developer.android.com/topic/performance/vitals/render): frame rendering, responsiveness và jank.
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats): theo dõi UI jank theo state.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): performance traces và phân tích bottleneck.
- [Perfetto documentation](https://perfetto.dev/docs/): hệ thống trace, FrameTimeline, CPU scheduling và query.
- [Android Studio — CPU Profiler](https://developer.android.com/studio/profile/cpu-profiler): hot path/call stacks theo tool version.
- [Android Studio — Memory Profiler](https://developer.android.com/studio/profile/memory-profiler): managed/native allocations, heap analysis.
- [Android Studio — Network Inspector](https://developer.android.com/studio/profile/network-profiler): quan sát request traffic theo hỗ trợ library/toolchain.
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview): pagination/large dataset handling.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable/scheduled work theo constraints.
- [Android Developers — Power management](https://developer.android.com/topic/performance/power): power, background policy và energy profiling.
- [Android Developers — StrictMode](https://developer.android.com/reference/android/os/StrictMode): debug main-thread disk/network misuse.

**Version note:** Các AndroidX Benchmark/Compose/JankStats/WorkManager APIs, Baseline Profile setup, Android Studio UI, Android OS background/power policies và danh sách metrics có thể đổi theo versions. Đối chiếu **API level, AndroidX libraries, build type và thiết bị cụ thể** trước khi chạy mẫu.

### 21.2. Apple: iOS performance và networking

- [Apple Developer — Xcode](https://developer.apple.com/xcode/): Instruments, profiling workflows và phiên bản công cụ.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): test metrics, UI testing và performance harness.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): aggregated metrics/diagnostics tùy OS.
- [Apple Developer — OSSignposter](https://developer.apple.com/documentation/os/ossignposter): signpost intervals và instrumentation.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking và background sessions.
- [Apple Developer — URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics): transaction timings, network metrics.
- [Apple Developer — URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol): custom protocol handlers để kiểm thử request trong điều kiện phù hợp.
- [Apple Developer — NWPathMonitor](https://developer.apple.com/documentation/network/nwpathmonitor): network path status, không thay backend reachability.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): background task scheduling constraints.
- [Apple Developer — ProcessInfo](https://developer.apple.com/documentation/foundation/processinfo): thermal/Low Power Mode signals.
- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui): view state/update, list rendering và lifecycle.
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit): table/collection views, image/scene lifecycle.

**Version note:** Availability của Instruments templates, Network Link Conditioner, `URLSession` background rules, Swift strict concurrency, MetricKit delivery và OS thermal settings khác nhau theo Xcode/iOS. Ví dụ là minh họa, **chưa compile/test**, không khẳng định mọi framework cung cấp cùng API trên mọi deployment target.

### 21.3. HTTP, cache, bảo mật và đa nền tảng

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request/response semantics, status codes, conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache behavior và freshness.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): yêu cầu an toàn ứng dụng di động và bảo vệ dữ liệu.
- [Flutter DevTools — Performance](https://docs.flutter.dev/tools/devtools/performance): profiling UI/raster workload trong Flutter.
- [Flutter DevTools — Memory](https://docs.flutter.dev/tools/devtools/memory): Dart heap/memory tools.
- [React Native — Performance overview](https://reactnative.dev/docs/performance): JS/native performance considerations.
- [Kotlin Multiplatform documentation](https://kotlinlang.org/docs/multiplatform.html): shared Kotlin logic và platform-specific adapters/testing.
- [Kotlinx Coroutines Test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): virtual time/test scheduler cho coroutine retry.

Các links là **điểm tham khảo để người học tự kiểm tra tài liệu chính thức/thư viện**, không phải chứng nhận đường dẫn/API bất biến. Trong lượt soạn STEP 4 này không duyệt web hay chạy các công cụ benchmark; chỉ viết nội dung từ context đã được giao. Không dùng mô tả trong bài thay thế **documentation phiên bản đang triển khai**.

### 21.4. Mười hai câu hỏi tự kiểm tra

1. **Vì sao emulator giảm băng thông không là low-end device test?** Host CPU/GPU/disk/thermal khác máy yếu thật, dù network profile mô phỏng được một số trục.
2. **P95 startup 2,3 giây có nghĩa mọi launch không vượt 2,3 giây?** Không. Với nearest-rank N=20, max vẫn 2,8 giây; mẫu nhỏ không suy population chắc chắn.
3. **TTID nhanh có đồng nghĩa người dùng đã thấy report không?** Không. Splash/skeleton có thể render trước dữ liệu; cần TTMC marker.
4. **Vì sao 60 Hz và 120 Hz không nên có cùng ngưỡng 16 ms cứng?** Chu kỳ hiển thị ~16,67 và ~8,33 ms; dùng frame deadline theo actual refresh.
5. **600 kB JSON trên đường 400 kbit/s cần tối thiểu bao lâu?** 600.000×8/400.000 = 12 giây payload ideal.
6. **HTTP 304 trả về, UI có phải xóa danh sách?** Không. Phải có cached body hợp lệ đúng owner; 304 biểu thị resource không đổi theo request condition.
7. **Ảnh JPEG 3 MB có thể tốn 24 MB decoded không?** Có, với model 3.000×2.000×4 byte/pixel.
8. **Vì sao không đặt 10 giây overall timeout cho upload 2 MB ở 200 kbit/s?** Vì riêng payload có cận lý tưởng 80 giây truyền.
9. **WorkManager CONNECTED/NWPath satisfied có nghĩa server reachable không?** Không. Network path không chứng minh DNS/backend/auth.
10. **Client retry POST cùng OP-17 đã đủ exactly-once chưa?** Chưa; cần server-side idempotency ledger/receipt và owner/version contract.
11. **P50 cải thiện nhưng P95 xấu đi có đủ tuyên bố nhanh hơn?** Không; xét tail latency, user journey và SLO.
12. **XCTest string formatting trên simulator chứng minh iPhone cũ đã đạt SLO?** Không; cần on-device startup/frame/thermal/network measurements.

### 21.5. Cây quyết định chẩn đoán bottleneck

~~~text
User reports "slow on weak phone / poor network"
  |
  +-- Cached content available but not shown?
  |      -> startup/main thread/DB/parse/layout trace.
  |
  +-- Scrolling or typing lags?
  |      -> frame deadline, decode, GC, CPU contention.
  |
  +-- Remote data or thumbnail slow?
  |      -> payload bytes, throughput, RTT, DNS/TLS, cache,
  |         sequential requests, server time, packet loss.
  |
  +-- OS kills app or image preview disappears?
  |      -> managed/native/GPU memory, image buffers,
  |         storage, thermal, memory-pressure policy.
  |
  +-- Repeated sync, battery drain or duplicate upload?
  |      -> Work/BGTask scheduling, retry layers,
  |         idempotency ledger, account owner, receipt.
  |
  +-- Emulator/simulator differs from target?
         -> target-device trace, OS, battery saver,
            thermal state, actual network profile.

For every optimization:
  define metric -> reproduce -> trace critical path
    -> make one scoped change -> rerun same profile
    -> verify performance AND data/authorization correctness.
~~~

### 21.6. Những hiểu lầm cần tránh

~~~text
"App has Internet" == backend reachable              -> FALSE.
"HTTP returned 304" == empty data                     -> FALSE.
"UI loading spinner" == content usable                -> FALSE.
"Frame >16ms" == jank on every refresh rate          -> FALSE.
"Emulator is slow" == real low-end performance        -> FALSE.
"Compressed payload 80% smaller" == 80% total faster  -> FALSE.
"Client timeout" == server did not commit            -> FALSE.
"UniqueWork" == backend exactly-once                 -> FALSE.
"URLSession async" == CPU parse leaves MainActor      -> FALSE.
"Managed heap stable" == native images use no RAM     -> FALSE.
"MetricKit" == immediate device benchmark            -> FALSE.
"Unit performance test" == production SLO PASS        -> FALSE.
~~~

Các câu phủ định mô tả **những suy luận không hợp lệ**; trong điều kiện đặc biệt có thể tình cờ trùng kết quả, nhưng vẫn không được dùng làm bằng chứng tổng quát.

### 21.7. Kết luận

**Đánh giá hiệu năng trên thiết bị yếu và mạng hạn chế** là một quy trình đo **điều kiện thật và trải nghiệm thật**, không phải chạy một benchmark rồi chọn con số đẹp. Cần định nghĩa cohort, OS/build, dữ liệu/cache, mức nhiệt/pin, network capacity/RTT/loss và các mốc tương tác như **cold TTMC, tap-to-local-save, frame deadline, preview latency và server ACK**. Một cải thiện CPU hoặc thời gian HTTP trung bình không đủ nếu P95, dữ liệu offline hoặc khả năng thao tác của người dùng xấu đi.

Trên Android, kết hợp **Macrobenchmark, Perfetto, Memory/Network Profilers, Compose/Views traces và WorkManager testing**; trên iOS, dùng **Instruments, XCUITest, signposts, URLSessionTaskMetrics, MetricKit và kiểm chứng background constraints**. Mạng chậm đòi hỏi giảm **bytes không cần thiết, sequential round trips, ảnh full-size trên critical path**; mạng không ổn định đòi hỏi **offline transaction, bounded retry, idempotency, conflict handling và account-scoped caches/jobs**. Những tối ưu này có giá trị chỉ khi không làm mất draft, tạo báo cáo trùng hoặc lộ dữ liệu người dùng khác.

Ma trận **P01–P80** và bài thực hành FieldNotes cung cấp cách chuyển lý thuyết thành **case có điều kiện, công thức, oracle và evidence**. Các cận lý tưởng như ảnh 3 MB cần 60 giây tải ở 400 kbit/s hoặc upload 2 MB cần 80 giây ở 200 kbit/s giúp đặt deadline và thiết kế UX hợp lý, nhưng **không thay các phép đo thực** về jitter/loss/DNS/TLS/CPU/memory/thermal. Kết luận đáng tin cần **lặp lại được trên thiết bị mục tiêu, có Actual, có trace đúng tầng và giữ nguyên tính đúng đắn nghiệp vụ**.
