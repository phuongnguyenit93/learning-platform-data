# Chọn chỉ số và thiết bị đo theo trải nghiệm cần cải thiện

Người dùng mở ứng dụng **Study Notes**, chờ danh sách ghi chú xuất hiện, cuộn qua các mục, chỉnh sửa một ghi chú và nhấn **Lưu** khi mất mạng. Có người phản ánh “mở app chậm”, người khác nói “cuộn bị giật”, còn người khác lại thấy “Lưu mãi không xong”. Nếu chỉ nhìn một số **CPU %** hoặc chạy một benchmark trên điện thoại cao cấp, nhóm Android có thể cải thiện con số đẹp trên báo cáo nhưng không giải quyết được điều người dùng đang gặp.

Trong đo hiệu năng, câu hỏi đầu tiên không phải **“dùng profiler nào?”**, mà là **“người dùng muốn hoàn thành hành động nào, ở điều kiện nào, và lúc nào họ cảm thấy hành động đã xong?”**. Từ đó mới chọn một hoặc vài chỉ số đại diện, công cụ có thể đo đúng ranh giới và nhóm thiết bị phản ánh trải nghiệm thực tế.

Bài thuộc chương **Đo hiệu năng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: phát triển Android bằng **Kotlin, Jetpack Compose**, màn hình với **ViewModel/Flow**, dữ liệu **Room**, đồng bộ offline bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Bài tập trung vào **quyết định chọn metric, thiết bị và quy trình đo**, không biến mọi hiện tượng chậm thành cùng một cuộc thử `System.currentTimeMillis()`.

> **Nguyên tắc cốt lõi:** Từ **trải nghiệm cần cải thiện → ranh giới thời gian/sự kiện → metric → công cụ → thiết bị/kịch bản → dữ liệu baseline → thay đổi có kiểm soát → đo lại**. Không kết luận “tối ưu thành công” chỉ vì một lần chạy nhanh hơn trên emulator.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu một **user journey** và **trạng thái hoàn tất nhìn từ người dùng** trước khi chọn metric.
2. Phân biệt **TTID** (Time to Initial Display), **TTFD** (Time to Full Display), thời gian phản hồi tương tác, **frame duration**, **frame overrun**, jank, **ANR**, thời gian ghi Room, đồng bộ WorkManager, memory và energy.
3. Chọn **Macrobenchmark StartupTimingMetric** cho khởi động, **FrameTimingMetric** cho cuộn/chuyển màn, **Perfetto/System Trace** để tìm nguyên nhân và **Microbenchmark** cho đoạn tính toán CPU nhỏ.
4. Giải thích tại sao `frameOverrunMs` và thời gian CPU của frame không giống FPS hay `wall-clock` của một thao tác.
5. Lập một **ma trận thiết bị** theo SoC/RAM/Android API/refresh rate/tình trạng nhiệt/dung lượng và hành vi người dùng, không đánh đồng một emulator với quần thể người dùng.
6. Chọn **baseline**, số lần đo, cùng build/config/fixture, warmup, compiler profile và điều kiện mạng để so sánh trước/sau có ý nghĩa.
7. Tính và diễn giải **median/p50, p90, p95, p99, min/max**, delta tuyệt đối và tỷ lệ cải thiện; biết lúc nào mẫu còn quá nhỏ để kết luận.
8. Phân biệt **độ trễ lưu cục bộ** (Room transaction commit) với **độ trễ đồng bộ server** (WorkManager/HTTP/ACK).
9. Dùng **trace, JankStats, Android Studio Profiler, Android vitals** như các nguồn khác nhau; xác định metric nào đo trong phòng thí nghiệm và metric nào phản ánh thực tế sau khi phát hành.
10. Chọn cách đo CPU, allocation, memory growth, network bytes và power theo đúng triệu chứng thay vì tối ưu tài nguyên không liên quan.
11. Giải bài tập so sánh hai phiên bản trên nhiều thiết bị, tính kết quả đúng theo cùng tập điều kiện và đưa ra thứ tự ưu tiên điều tra.
12. Tạo một **performance measurement plan** có khả năng lặp lại và báo cáo được trong CI trước khi đưa thay đổi lên Google Play.

## 2. Tình huống xuyên suốt: Study Notes chậm ở đâu?

Tất cả số liệu bên dưới là **fixture học tập giả lập**, không phải số đo thật từ thiết bị nào.

| Thuộc tính | Dữ kiện cho bài |
| --- | --- |
| Ứng dụng | `com.example.studynotes`, Kotlin + Jetpack Compose |
| Màn khởi đầu | Danh sách ghi chú từ Room, có đồng bộ WorkManager khi có mạng |
| Dữ liệu list | **500 ghi chú** trong cùng tài khoản `scope-A` |
| Kịch bản mở app | Cold start, mở danh sách từ dữ liệu đã cache; **không đợi Internet** |
| Kịch bản cuộn | Fling danh sách `LazyColumn` có 500 ghi chú, mỗi note có title và preview |
| Kịch bản Save | Sửa `note-17` từ v4→v5; Room commit note + outbox `R5` |
| Kịch bản đồng bộ | R5 PENDING khi offline; Worker gửi khi có mạng và backend ACK |
| Kịch bản power | Màn danh sách để yên 10 phút với cùng lịch nền; so wakeups/energy |
| Build đo | Bản **release-like**, không đo debug làm đại diện phát hành |
| Người dùng bị ảnh hưởng | Máy RAM thấp/SoC chậm, danh sách lớn, hoặc điều kiện mạng kém |

### Bốn lời phàn nàn — bốn phép đo khác nhau

| Người dùng nói | Điều người dùng thực sự chờ | Metric chính nên xem trước |
| --- | --- | --- |
| “Mở app trắng lâu” | Lần vẽ đầu tiên và danh sách sẵn sàng | **TTID**, **TTFD** hoặc thời gian list-content-ready |
| “Cuộn ghi chú bị giật” | Frame được trình bày đúng deadline khi fling | **FrameTimingMetric**: `frameOverrunMs` p95/p99, jank % |
| “Nhấn Lưu thấy quay mãi” | Phản hồi đến khi **Room commit** và UI báo “Đã lưu cục bộ” | **Tap-to-saved-local latency** p50/p95; trace transaction |
| “Tốn pin dù không mở app” | Tác vụ nền không đánh thức máy quá thường | **Power/energy**, wakelocks/wakeups, WorkManager attempts, CPU/network |

Một metric “thời gian đến server ACK” không nói đúng **lưu cục bộ** khi offline. Tương tự, p95 CPU time của một hàm parse JSON không thay thế trải nghiệm cuộn 500 dòng trên màn 90Hz.

## 3. Công thức chọn metric từ một trải nghiệm

Một cách viết mục tiêu tốt phải có đủ:

**[Ai] + [làm gì] + [đang ở trạng thái nào] + [điểm bắt đầu] + [điểm kết thúc cảm nhận được] + [ngưỡng/mức cải thiện mong muốn] + [nhóm thiết bị]**.

Ví dụ:

> “Với người dùng có 500 ghi chú local trên máy cấu hình phổ thông 60Hz, sau cold launch từ màn hình chính, thời gian từ hệ thống nhận launch intent đến khi danh sách sử dụng được phải được đo trên bản release-like; ưu tiên giảm p50/TTFD nhưng không làm tăng tỷ lệ crash hay thiếu dữ liệu.”

**Mỗi kế hoạch đo nên có:**

1. **Journey** có thể tái hiện (cold launch, fling, Save, đồng bộ).
2. **Điểm bắt đầu/kết thúc** được mô tả bằng event, không bằng cảm giác.
3. **Metric chính** thể hiện “nhanh hơn/mượt hơn” đúng journey.
4. **Guardrail metrics** để không làm hỏng việc khác (ANR, memory, pin, lỗi dữ liệu).
5. **Fixture**: số note, attachment, trạng thái Room/cache, network/account.
6. **Device cohort**: SoC, RAM, API, màn hình, thermal.
7. **Build/compilation mode**: release-like/Baseline Profile.
8. **Phân tích thống kê**: percentile/median, số iteration và độ nhiễu.
9. **Kết luận có giới hạn**: cải thiện đo trong điều kiện nào; chưa suy rộng ra mọi máy.

**Nếu chưa nói rõ điểm kết thúc, chưa nên viết benchmark.** TTID thường chỉ đo frame đầu; màn có thể hiện skeleton sớm nhưng vẫn chưa dùng được. Nếu người dùng chờ đến khi 500 ghi chú đã có thể cuộn, cần thêm TTFD hoặc custom content-ready marker đúng semantics.

## 4. Bảng chọn nhanh: triệu chứng → metric → công cụ

| Hành trình | Metric chính | Công cụ đo | Metric phụ/đề phòng |
| --- | --- | --- | --- |
| **Khởi động lạnh** | `timeToInitialDisplayMs` và nếu định nghĩa rõ `timeToFullDisplayMs` | **Macrobenchmark** `StartupTimingMetric` | App startup trace, crash/ANR |
| **Khởi động ấm/nóng** | TTID theo `StartupMode.WARM/HOT` | Macrobenchmark | Độ trễ navigation, state restoration |
| **Cuộn `LazyColumn`** | `frameOverrunMs` p95/p99 và janky frames | **FrameTimingMetric**, Perfetto FrameTimeline | CPU frame duration, GC, memory |
| **Mở màn chi tiết** | Tap→content-ready; frame jank trong transition | Custom trace/`TraceSectionMetric`, Macrobenchmark | DB query, Compose recomposition |
| **Gõ trong TextField** | Input-to-visible-feedback latency, jank/ANR | Perfetto, JankStats, UI journey trace | Main-thread blocking, CPU |
| **Lưu offline** | Tap→Room commit→SavedLocal p50/p95 | App trace/monotonic timing, Room integration | Outbox consistency, IO spikes |
| **Sync WorkManager** | Pending→worker start và worker start→server ACK | Domain timestamps/telemetry + WorkManager | Retry attempts, bytes, power |
| **Mở 500 note local** | Query latency p95, row count, allocation | Room/SQLite profiling, Macro/Micro tùy lớp | UI readiness, memory |
| **Đọc file đính kèm** | Tap→player ready, buffering | Media3 events/custom trace | IO, codec, audio focus |
| **RAM tăng khi đi về màn nhiều lần** | Heap retained/allocations, GC pause | Android Studio Memory Profiler, heap dump | Process kills, jank |
| **Pin tụt khi idle/background** | mWh/rail trend, CPU time/wakeups, network activity | Power Profiler/System Trace, controlled battery tests | Worker frequency, thermal |
| **Lỗi không phản hồi** | User-perceived ANR, input dispatch timeout | Android vitals/Play Console + Perfetto | Blocking IO, binder, locks |
| **Tăng kích thước APK ảnh hưởng install/start** | Size APK/AAB, startup TTID/TTFD | App size tools + Macrobenchmark | Network install friction |

**Không phải metric nào cũng do cùng một thư viện xuất ra.** Ví dụ Macrobenchmark đo thời gian khởi động/frame ở quy mô app, còn domain event `RoomCommit` cần instrument chính xác từ code ứng dụng. Android vitals cho biết trải nghiệm thực tế của người dùng sau release, nhưng ít quyền điều khiển fixture hơn benchmark trong phòng lab.

## 5. Đo startup: TTID khác TTFD

Android phân biệt các kiểu khởi động:

- **Cold:** Process app chưa tồn tại; hệ thống tạo process rồi dựng Activity và UI. Có chi phí code/class initialization, DI, database và rendering.
- **Warm:** Process còn nhưng Activity cần được tạo/khôi phục lại tùy tình huống. Không tính một startup hoàn toàn mới.
- **Hot:** Process/Activity đã sẵn, đưa app trở lại foreground nhanh hơn.

Các mode `StartupMode.COLD`, `WARM`, `HOT` trong Macrobenchmark có mục đích mô phỏng những con đường khác nhau. **Không so kết quả Cold của bản A với Hot của bản B** rồi báo cải thiện 50%.

### TTID: Time to Initial Display

`StartupTimingMetric.timeToInitialDisplayMs` đo từ lúc hệ thống nhận yêu cầu launch đến khi frame đầu của màn đích được vẽ. Đây là **metric chính cho cảm giác trắng màn**. Nhưng frame đầu có thể chỉ là nền, logo hoặc loading placeholder; TTID giảm chưa bảo đảm người dùng đã thao tác được với ghi chú.

### TTFD: Time to Full Display

`StartupTimingMetric.timeToFullDisplayMs` đo đến khi app thông báo “fully drawn” và frame tương ứng được render. Với Compose, có thể dùng **`ReportDrawn`, `ReportDrawnWhen`, `ReportDrawnAfter`** từ AndroidX Activity/Compose, gắn với điều kiện **danh sách thực sự sẵn sàng**, không chỉ với `Activity.onCreate` hay một network callback chạy quá sớm.

Ví dụ ý tưởng trong màn danh sách:

~~~kotlin
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.runtime.Composable

@Composable
fun NotesHomeScreen(
    uiState: NotesHomeUiState
) {
    // Cờ ready phải có nghĩa dữ liệu local đã nạp và
    // màn đã đủ nội dung để người dùng tương tác.
    ReportDrawnWhen {
        uiState.hasLoadedLocalNotes
    }

    // LazyColumn, empty state, loading/error UI...
}
~~~

Đoạn code chỉ thể hiện **cách gắn signal**; `NotesHomeUiState` phải được định nghĩa trong app. Nếu định nghĩa `hasLoadedLocalNotes=true` khi màn đang loading, TTFD trở nên **đẹp nhưng vô nghĩa**. Nếu buộc phải chờ server trả dù app là offline-first, TTFD có thể phản ánh network chậm chứ không phản ánh local startup. Vì vậy định nghĩa “full display” phải ăn khớp sản phẩm.

### Quy tắc quyết định

| Câu hỏi | Chọn metric |
| --- | --- |
| Người dùng thấy blank screen lâu không? | **TTID** |
| App vẽ khung sớm nhưng list loading lâu? | **TTFD/content-ready** |
| App chỉ chậm ở lần mở đầu sau cài đặt? | Cold start với compilation/profile state xác định |
| App chậm sau khi đã dùng nhiều lần? | Warm/hot launch theo journey |
| App khởi động nhanh nhưng bấm ghi chú bị chậm? | Navigation/tap-to-ready metric khác startup |
| App mở màn nhưng crash/ANR trước khi đọc note? | Crash/ANR guardrails; không chỉ đo TTID |

Nguồn chính thức: [Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics) và [App startup time](https://developer.android.com/topic/performance/vitals/launch-time).

## 6. Cuộn và chuyển màn: frame duration, deadline và jank

Một màn hình **60Hz** có chu kỳ làm mới danh nghĩa `1000/60 ≈ 16,67 ms`; **90Hz** là `11,11 ms`; **120Hz** là `8,33 ms`. Tuy nhiên thời gian bắt đầu/kết thúc frame còn phụ thuộc pipeline ứng dụng/RenderThread/GPU/SurfaceFlinger, nên **không** đánh đồng một phép so “CPU frame time dưới 16ms” với “mọi frame 60Hz đều mượt”.

**Metric nên dùng với Macrobenchmark:**

- `FrameTimingMetric.frameDurationCpuMs`: thời gian CPU để sản xuất frame, bao gồm phần app UI và render thread được metric tính.
- `FrameTimingMetric.frameOverrunMs`: frame **trễ deadline bao nhiêu ms**. **Dương** nghĩa trễ deadline; **âm** nghĩa hoàn thành trước deadline. Theo tài liệu, chỉ số này khả dụng từ **Android 12/API 31**.
- Các phân vị `P50, P90, P95, P99` trên frame: **p95/p99** thường bộc lộ những cú giật mà average che mất.

Ví dụ trên **thiết bị 60Hz**, nếu `frameOverrunMs.p95 = +7 ms`, 5% frame chậm nhất có vấn đề đáng xem (cần kiểm phân phối/sample); nếu sau thay đổi `p95 = -1 ms`, tail deadline có vẻ tốt hơn **trong cùng cohort điều kiện**. Không mang kết quả đó áp trực tiếp lên 120Hz nếu cấu hình màn hình/hardware khác.

### Slow và frozen frames

Android mô tả **slow rendering** khoảng trên **16 ms** và **frozen frames** trên **700 ms** trong tài liệu cảnh báo UI. Đây là các mốc phân loại/chẩn đoán được dùng trong ngữ cảnh tài liệu Android; **frame budget thực phụ thuộc refresh rate, pipeline và metric**. Một frame 14 ms có thể đủ với 60Hz nhưng đã lỡ deadline của 120Hz. Không biến “dưới 16 ms là luôn đủ ở mọi máy” thành quy luật.

**Jank không đồng nghĩa ANR**: jank là frame bị trễ, có thể thấy cuộn khựng; ANR là ứng dụng không phản hồi theo điều kiện timeout của hệ thống (ví dụ input dispatch), cần phân tích luồng UI/lock/IO riêng. Không dùng một tỷ lệ jank để thay chỉ số ANR rate.

### Nên đo bao nhiêu thao tác fling?

Định nghĩa hành vi rõ:

~~~text
Journey SCROLL-500-A
  - scope-A có 500 note local, title/preview cố định.
  - Mở màn danh sách, đợi Room Flow sẵn.
  - Đặt LazyColumn ở item 0 trước mỗi iteration.
  - Fling từ đầu xuống qua một đoạn được định nghĩa.
  - Không đồng thời tải ảnh/network trong ca baseline local-only.
  - Đo FrameTimingMetric trong vùng fling.
  - Thu thập frameOverrunMs p50/p95/p99, trace.
~~~

Nếu bản A fling một nửa danh sách còn bản B chỉ fling 10 mục, không thể so metrics. Nếu có thumbnails hoặc lazy paging thật trong sản phẩm, tạo **kịch bản riêng** bao gồm loading, đừng tự xóa hiệu ứng đó khỏi mọi phép đo rồi kết luận người dùng không còn giật.

Tài liệu: [Slow rendering](https://developer.android.com/topic/performance/issues/render), [FrameTimingMetric](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics), [JankStats](https://developer.android.com/reference/androidx/metrics/performance/JankStats).

## 7. Đo thao tác Save: ba ranh giới không được trộn

Trong Study Notes, người dùng chạm nút Lưu tại `T0`, Room ghi note v5 + outbox R5 trong cùng transaction, ViewModel phát trạng thái `SavedLocal`. Khi có mạng WorkManager mới gửi R5 cho server.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Compose/ViewModel
    participant R as Repository
    participant DB as Room
    participant W as WorkManager
    participant S as Server
    U->>C: T0 = tap Lưu
    C->>R: Save note v5
    R->>DB: BEGIN / update note + insert R5 / COMMIT
    DB-->>R: T1 = Room commit success
    R-->>C: SaveCommit
    C-->>U: T2 = render "Đã lưu cục bộ"
    Note over W: Có thể chờ offline nhiều phút/giờ
    W->>S: T3 = gửi R5
    S-->>W: T4 = server ACK
    W->>DB: T5 = ghi nhận synced revision
    DB-->>C: T6 = UI "Đã đồng bộ"
~~~

| Metric | Công thức/ranh giới | Phản ánh trải nghiệm nào? |
| --- | --- | --- |
| **Room transaction latency** | Begin transaction→COMMIT (`T1` trừ mốc begin) | Chi phí lưu SQLite |
| **Tap-to-commit** | `T1 − T0` | Từ user click tới dữ liệu bền vững |
| **Tap-to-SavedLocal** | `T2 − T0` | Khi người dùng **nhìn thấy** lưu hoàn tất |
| **Pending queue age** | Từ R5 commit tới Worker bắt đầu chạy | Độ trễ scheduling/constraints |
| **Worker→server ACK** | `T4 − T3` | Network/backend, không phải Room Save |
| **Tap-to-synced** | `T6 − T0` | Trải nghiệm đồng bộ end-to-end, có thể rất lớn khi offline |
| **Save failure rate** | Số lần Save fail / số lần Save attempt | Guardrail độ tin cậy |
| **Outbox consistency** | Số Save thành công có đủ note+command | Guardrail correctness, phải đạt 100% theo contract |

**Khi offline**, `T4/T6` có thể **chưa xảy ra**; không gán latency “∞” rồi tính p95 lẫn với các lần đã sync, hoặc báo 0ms. Hãy báo riêng số request còn pending, phân phối queue age của phần đã xử lý và tỷ lệ hoàn tất trong cửa sổ quan sát được định nghĩa. Đối với Save local, vẫn có thể đo `T1/T2` khi offline.

### Trace đúng ranh giới với đồng hồ đơn điệu

`SystemClock.elapsedRealtimeNanos()` là đồng hồ đơn điệu của thiết bị, phù hợp đo thời gian trôi qua trong một quá trình thực thi; **không** dùng `System.currentTimeMillis()` để đo latency rồi vô tình bị sai vì đồng hồ hệ thống/NTP đổi.

~~~kotlin
import android.os.SystemClock
import kotlinx.coroutines.CancellationException

interface LatencyRecorder {
    fun record(
        metric: String,
        elapsedMs: Double,
        success: Boolean
    )
}

suspend fun measuredSave(
    repository: NoteRepository,
    request: SaveNoteRequest,
    recorder: LatencyRecorder
): SaveCommit {
    val startNs = SystemClock.elapsedRealtimeNanos()
    var succeeded = false
    try {
        val result = repository.save(request)
        succeeded = true
        return result
    } catch (cancelled: CancellationException) {
        throw cancelled
    } finally {
        val elapsedMs =
            (SystemClock.elapsedRealtimeNanos() - startNs) / 1_000_000.0
        recorder.record(
            metric = "saveRepositoryElapsedMs",
            elapsedMs = elapsedMs,
            success = succeeded
        )
    }
}
~~~

`NoteRepository`, `SaveNoteRequest` và `SaveCommit` là giao diện/kiểu giả định của ứng dụng cần bổ sung. Đoạn này đo **thời gian Repository.save**, bao gồm dispatcher scheduling và encoding bên trong, **không tự gọi nó là thời gian COMMIT thuần của SQLite**. Muốn đo chính xác ranh giới transaction thì đặt mốc begin/commit trong Repository; muốn đo tap-to-visible thì thêm event ở UI sau khi render, không lấy thời điểm `StateFlow.value = SavedLocal` làm bằng chứng đã vẽ lên màn.

Không log title/content, raw note payload, account token hoặc toàn bộ SQL values chỉ để đo Save. Dùng metric name có cardinality thấp và nhãn an toàn (`success/failure`, device cohort, app version) thay vì log raw `noteId` của người dùng.

## 8. WorkManager/offline: chọn latency dựa trên việc nào app kiểm soát được

**Đồng bộ offline** là một trải nghiệm có điều kiện. Người dùng bấm Save lúc 09:00 khi không có mạng; đến 09:45 điện thoại mới có Internet, WorkManager được phép chạy theo constraint/battery/OS scheduling. Không nên gọi 45 phút đó là “Room lưu chậm”.

### Các metric khác nhau

- **Pending age**: thời gian một command R5 đã commit mà chưa được server ACK; gồm cả chờ do offline/constraint.
- **Enqueue-to-start**: khoảng chờ từ yêu cầu WorkManager tới lúc `doWork()` bắt đầu; phải tách cohort **có mạng và đủ điều kiện** với cohort đang constrained.
- **Worker runtime**: từ bắt đầu doWork tới kết quả, phân tách đọc Room, chuẩn bị payload, HTTP, receipt, ghi ACK.
- **Retries per operation**: số lượt thử để R5 được ACK; không đánh đồng Worker `Result.success()` với server đã ACK nếu worker contract có conflict/needs-user-action.
- **Bytes sent/received**: chi phí network cho sync; đo theo request/feature với nhãn đã giảm dữ liệu.
- **Server-confirmed completion**: tỷ lệ commands nhận ACK trong một cửa sổ (ví dụ sau khi mạng sẵn sàng 10 phút). Đây là KPI nếu sản phẩm quan tâm “ghi chú đã đồng bộ khi có mạng”.

### Đừng trộn các trường hợp vào một histogram

| Cohort | Có thể đo và kết luận |
| --- | --- |
| Offline trong toàn bộ thời gian thử | Pending age tăng; không có server ACK; báo tỷ lệ chưa hoàn tất |
| Wi‑Fi ổn định, server test cố định | Worker runtime, network roundtrip, retry count |
| Cellular yếu, loss/latency nhân tạo | Tail latency và backoff; không so trực tiếp với Wi‑Fi |
| Battery saver/Doze/OS constraint | Thời gian chờ scheduler và việc tuân thủ cơ chế nền |
| App logout/chuyển tài khoản | Pending R5 phải còn đúng `scope-A`; không sync bằng credential B |
| Server trả conflict | Task có thể xong vòng Worker nhưng command còn `NEEDS_USER_ACTION` |

**Không cố làm Worker chạy ngay chỉ để giảm số liệu** mà vi phạm chính sách tiết kiệm pin hoặc giới hạn Android background execution. Với dữ liệu offline-first, **correctness guardrail** là R5 không bị mất/lặp/đồng bộ sai account; tốc độ ACK chỉ là một chiều đo.

### Timestamps và đồng hồ

Trong **một process/boot** dùng đồng hồ monotonic cho thời lượng. Nếu các event sống qua restart/reboot hoặc nằm ở backend khác múi giờ, có thể lưu **wall-clock UTC** kèm thông tin/độ tin cậy của đồng hồ và chấp nhận sai lệch vì clock change. Không trừ một timestamp monotonic của thiết bị A với timestamp server B hoặc của boot khác. Với latency mạng, client đo roundtrip từ start tới response trong cùng process, backend đo service latency độc lập; telemetry phải thể hiện rõ nguồn và sai số.

## 9. Khi triệu chứng là memory/GC: metric không phải FPS trung bình

Một màn chi tiết Compose bị giật sau khi mở/đóng 30 lần có thể do object retention, ImageBitmap không được release, nhiều collector Flow hoặc reference tới Activity. Nếu chỉ đo cold startup sẽ không thấy.

| Triệu chứng | Metric phù hợp | Công cụ/ghi chú |
| --- | --- | --- |
| RAM cứ tăng sau các lần mở/đóng màn | Retained heap, retained instances, native allocations | **Android Studio Memory Profiler**, heap dump |
| App bị process kill khi chuyển qua lại | Peak memory/RSS/PSS, LMK indications | Memory Profiler, system trace/log có kiểm soát |
| Gõ/scroll hay đứng ngắn | GC pause, allocation rate, frame overrun tương ứng | Memory/CPU profiler + Perfetto |
| Load ảnh đính kèm rất chậm | Decode time, allocation bytes, memory peak | Trace decode, profiler, UI journey |
| Room query 500 ghi chú làm RAM tăng | Row allocation, cursor/maps, query result size | Allocation profiler, paging/list test |

**Heap đã cấp phát lớn không tự đồng nghĩa memory leak**: GC có thể reclaim, bộ nhớ native/GPU nằm ngoài Java heap và hệ thống quản lý cache. Với nghi ngờ leak, đo **retained objects sau GC/đóng màn**, tìm reference chain, so cùng số lần mở/đóng. Đừng lấy một screenshot heap “sử dụng 200 MiB” rồi suy là lỗi khi chưa biết thiết bị, tải dữ liệu và behavior.

Nếu app dựa vào Compose `remember`/`collectAsStateWithLifecycle`, cần đo cả số Flow collectors hoạt động, lifecycle của player/decoder và retention khi thoát màn; nhưng số lần recomposition tự nó **không** là KPI người dùng. Chỉ tối ưu khi nó gây frame misses, CPU/energy hoặc latency đáng kể.

### Không bật sampling nặng trong lúc đo benchmark chính

CPU method tracing hoặc heap allocation tracking có overhead; số đo trong chế độ profiler **không trực tiếp thay thế** kết quả Macrobenchmark release-like. Quy trình tốt:

1. Dùng benchmark đo và xác nhận regression.
2. Chụp trace/profiler **để chẩn đoán** nguyên nhân.
3. Sửa một nhóm nguyên nhân.
4. Chạy lại benchmark không gắn profiler nặng để xác nhận hiệu quả.

## 10. Năng lượng/pin: cần chỉ số và thiết bị hỗ trợ thật

Người dùng than “app tốn pin lúc không dùng” thì đo **số lần WorkManager chạy**, **network/wakelock/CPU** và **power rail** trong điều kiện kiểm soát, thay vì chỉ đo thời gian render một frame.

Android Studio **Power Profiler** có thể dùng dữ liệu **On Device Power Rails Monitor (ODPM)** trên các thiết bị hỗ trợ. Tài liệu Android nêu ví dụ hỗ trợ trên **Pixel 6 trở lên chạy Android 10/API 29 trở lên**, nhưng **khả năng power rails cụ thể thay đổi theo thiết bị**. ODPM đo mức tiêu thụ **cấp thiết bị/subsystem**, không thể tự suy “chỉ riêng app này đã dùng đúng 100 mWh” từ biểu đồ khi có tác vụ nền khác.

| Mục tiêu | Metric cần cân nhắc | Cách kiểm soát |
| --- | --- | --- |
| Idle 10 phút | Power/energy trend, CPU wakeups, Worker attempts | Cùng độ sáng/mạng/trạng thái app, baseline idle không chạy app |
| Đồng bộ 100 note | Energy per completed sync, bytes/attempts | Server/payload/network cố định, đo nhiều lần |
| Download đính kèm | WLAN/Cellular rail và bytes + thời gian | Cùng file size, cùng network mode |
| CPU nóng khi cuộn | CPU/GPU load/thermal trend và frame misses | Theo dõi thermal, tách mode 60/120Hz |
| App giữ microphone/location trái ý | Sensor usage và permission state | Test policy/UX riêng; không chỉ đo watt |

### Một báo cáo năng lượng cần thành thật

Ví dụ không nên viết “ứng dụng giảm tiêu thụ pin 25%” chỉ từ hai ảnh chụp pin `98% → 97%`, vì độ phân giải và hoạt động nền hệ thống có thể làm sai số lớn. Thay vào đó:

- Dùng cùng thiết bị, cùng mức pin tương đối, độ sáng, radio và điều kiện nhiệt.
- Có **idle control** và một test journey được kích hoạt lặp lại.
- Lưu thời gian đo/độ nhiễu và xem biến động power rails/counters.
- Khi dữ liệu đo ở cấp thiết bị, ghi rõ **không quy trực tiếp toàn bộ mWh cho app**.
- Dùng Android vitals/battery metrics ngoài thực tế để xác nhận xu hướng sau release nếu có dữ liệu đủ.

Tài liệu: [Power Profiler](https://developer.android.com/studio/profile/power-profiler), [System tracing](https://developer.android.com/topic/performance/tracing).

## 11. Ma trận thiết bị: đừng chọn máy duy nhất theo mức giá

Thiết bị đo phải bám **user cohort** và loại triệu chứng, không chọn chỉ vì sẵn có. Với ví dụ Study Notes, lập ba nhóm giả định:

| Thiết bị kiểm thử | SoC/RAM/OS/refresh giả lập | Mục tiêu đo | Ý nghĩa |
| --- | --- | --- | --- |
| **D1 — phổ thông** | SoC yếu, **4 GiB RAM**, Android 13/API 33, **60Hz** | Cold startup, scroll 500, Save/GC | Phơi bày chi phí CPU, RAM và main-thread work |
| **D2 — trung cấp** | SoC tầm trung, **8 GiB**, Android 14/API 34, **90Hz** | Startup/scroll/Room, Baseline Profiles | Kiểm frame budget khắt khe hơn 60Hz |
| **D3 — cao cấp** | SoC nhanh, **12 GiB**, Android 15/API 35, **120Hz** | Scroll 120Hz, regression, nền/thermal | Máy nhanh vẫn có thể miss frame deadline |
| **D4 — pin/power-capable** | Máy hỗ trợ power rails/ODPM, xác nhận bằng công cụ | Idle/Worker energy | Chỉ dùng nếu phần cứng hỗ trợ dữ liệu đo cần thiết |
| **E1 — emulator** | Host máy phát triển/CI quyết định nhiều tài nguyên | Kiểm code path, test hành vi, exploratory | **Không** thay số latency/power từ thiết bị thật |

**D1/D2/D3 chỉ là cấu hình cohort giả lập**, không phải tên model thương mại hoặc khẳng định benchmark thực tế. RAM/GHz/giá không mô tả đủ mọi đặc điểm: bộ lưu trữ UFS/eMMC, firmware, governor, nhiệt, GPU, màn hình, chế độ tiết kiệm pin và Android build cũng ảnh hưởng kết quả. Nếu có telemetry Play Console, dùng device/Android distribution thực của ứng dụng để lựa chọn và gán trọng số.

### Khi nào bắt buộc có nhiều máy?

- **Scroll/UI:** Ít nhất một thiết bị refresh 60Hz và một thiết bị cao hơn nếu người dùng có các màn hình này; cùng thuật toán có thể mượt trên 60Hz nhưng hụt deadline ở 120Hz.
- **Startup:** Có máy SoC/I/O chậm vì cold startup phụ thuộc class loading, disk và initialize; so cùng compile mode.
- **Memory:** Có máy RAM thấp để quan sát memory pressure/process reclaim.
- **Power:** Có máy hỗ trợ power sensor, thêm thiết bị khác để kiểm behavior thực tế dù không có rail telemetry.
- **Compatibility:** Có các API mức tối thiểu và target phổ biến đủ đại diện.
- **WorkManager:** Có phiên bản Android với hạn chế background tương ứng; test Doze/battery saver trên thiết bị thật.

### Mô tả môi trường đo vào báo cáo

~~~text
Device ID: D1 (cohort phổ thông, fixture)
Android: 13 / API 33
Display mode: 60 Hz đã xác nhận lúc đo
RAM: 4 GiB
Build: release-like, app version 1.2.0-measure
Compiler/Baseline Profile: Partial(), profile packaged
Dataset: scope-A / 500 notes / local database preseeded
Network: airplane mode cho journey startup/local Save
Battery: khoảng 70–80%, không battery saver
Thermal: thiết bị nguội/ổn định trước run
Iterations: 10 cold launches / 10 scroll journeys
Date/environment: ghi tại lúc run; phòng ổn định
Output: JSON metrics + Perfetto trace + commit/build hash
~~~

Con số pin 70–80% là **điều kiện ví dụ**, không phải ngưỡng bắt buộc cho mọi phép đo. Với cùng thiết bị, cố giữ mức pin/nhiệt tương đối tương đồng trước/sau.

**Không gộp trực tiếp p95 từ các thiết bị khác nhau** thành một p95 “tổng” nếu nhóm sample có số lần khác nhau hoặc user mix không phản ánh sản phẩm. Giữ kết quả **theo cohort**, sau đó báo có trọng số **chỉ khi nguồn trọng số được xác nhận**.

## 12. Thiết kế protocol A/B: khóa các biến gây nhiễu

Để so **bản A (baseline)** và **bản B (đã tối ưu)**, cần giữ hầu hết biến giống nhau.

### Những điều phải cố định

| Thành phần | Vì sao phải cố định? |
| --- | --- |
| **Thiết bị vật lý** | Khác SoC/I/O/GPU làm timing không so sánh được |
| **Refresh mode** | Deadline frame thay đổi với 60/90/120Hz |
| **Android version/build** | Scheduler, startup, runtime và permissions khác |
| **Build type** | Debug có debugger/checks/không optimize như release |
| **App data** | 500 note khác 5 note; DB size/index/cache khác |
| **Account scope** | Số note/attachment, Room Flow và cache khác |
| **Network** | Offline local vs mạng tốt không cùng journey |
| **CompilationMode** | Không so JIT cold với fully compiled |
| **Baseline Profile** | Profile presence là biến phải khai báo |
| **Thermal/battery saver** | Throttling có thể tăng thời gian đột biến |
| **Background apps** | CPU/memory/GC/I/O/notifications nhiễu |
| **Số lượng iterations** | 1 lượt không ước lượng được tail latency |
| **Scroll gesture** | Fling distance/speed khác sẽ đo frame khác |
| **Độ sáng và radio** | Đặc biệt quan trọng cho energy |
| **Instrumentation overhead** | Debugger/profiler/capture ảnh có thể làm chậm |

### Phân biệt warmup và cold start thật

- Đối với **microbenchmark**, thư viện có warmup để đo hot code path; không tuyên bố đó là cold startup.
- Đối với **Macrobenchmark**, `StartupMode.COLD` kiểm launch khi process không tồn tại; framework chuẩn bị state theo mode trước mỗi iteration.
- **`CompilationMode.Partial()`** và Baseline Profile phản ánh một môi trường khác `CompilationMode.None()`. Chỉ đổi mode khi mục tiêu là **đo ảnh hưởng compilation**.
- Không đo debug app với debugger attached như baseline production.
- Không chạy cùng lúc Android Studio CPU recording nặng nếu mục tiêu là phép đo thời gian không nhiễu.

**Protocol khuyến nghị:** chạy một lô warmup/định tính, sau đó xen kẽ A/B theo từng vòng có thời gian làm nguội hợp lý (`A-B-A-B` thay vì A xong toàn bộ rồi B) để giảm thiên lệch do thiết bị nóng dần. Trong hệ thống benchmark tự động, việc cài hai APK có thể ảnh hưởng compilation/data state; phải kiểm cụ thể **cùng trạng thái cài đặt/profiles**, không chỉ xen kẽ mà giả vờ mọi biến đã được giữ nguyên.

### Không tự lựa mẫu đẹp nhất

Nếu đo cold startup 10 lần, chọn **median** cho typical experience, xem các outlier và variance; tránh báo “best run” rồi gọi là tốc độ thực tế. Nếu mục tiêu là UX bị giật, **p95/p99** mới giúp nhìn các trường hợp chậm; average có thể che khuất.

**Mẫu nhỏ chỉ đủ định hướng:** một lô 5–10 iterations giúp học/cảnh báo regression, nhưng không đủ để tuyên bố hiệu quả đã được chứng minh cho toàn bộ dân số người dùng. Với quyết định phát hành quan trọng, tăng số run, chạy nhiều ngày/thiết bị và xem CI trend.

## 13. Ma trận quyết định: chọn công cụ đo đầu tiên

~~~mermaid
flowchart TD
    A["Bắt đầu bằng trải nghiệm người dùng"] --> B{"Journey nào?"}
    B -->|App mở| C["StartupTimingMetric TTID/TTFD"]
    B -->|Scroll/animation| D["FrameTimingMetric / FrameTimeline"]
    B -->|Tap/save/query| E["App event + TraceSectionMetric"]
    B -->|CPU hot function| F["Microbenchmark"]
    B -->|Memory/GC| G["Memory Profiler"]
    B -->|Battery/idle| H["Power Profiler + wakeups"]
    B -->|ANR/crash ngoài thực tế| I["Android vitals + traces"]
    C --> J["Chọn build, device cohorts, fixture"]
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K["Đo baseline, sửa, đo lại cùng điều kiện"]
~~~

**Macrobenchmark** đo hành vi ứng dụng end-to-end (startup, scroll, navigation), thường chạy **ngoài process app mục tiêu**. **Microbenchmark** đo một đoạn code/hàm lặp lại trong process để tìm chi phí tính toán nhỏ. **Profiler/Perfetto** giúp nhìn **vì sao** chậm. **Android vitals** trả lời “bao nhiêu người dùng thật bị ảnh hưởng” theo định nghĩa và khả năng thu thập của Play Console. Dùng chúng **bổ sung** nhau.

### Một chuỗi điều tra ví dụ

Người dùng phàn nàn scroll giật trên D1:

1. Chạy FrameTimingMetric SCROLL-500-A trên D1, xem `frameOverrunMs.p95/p99` và trace.
2. Thấy các spike trùng `Room query` chạy main thread? Dùng Perfetto/System Trace/CPU Profiler xác nhận.
3. Nếu nguyên nhân nằm ở JSON decode/format mỗi row, mới viết **Microbenchmark** cho hàm chuyển đổi đó.
4. Sửa caching/formatting hoặc chuyển công việc khỏi main đúng lifecycle; không làm thay đổi nghiệp vụ.
5. Chạy lại **FrameTimingMetric trên D1** và các thiết bị D2/D3, giữ cùng scenario; kiểm guardrail memory/battery.
6. Sau rollout, đối chiếu Android vitals hoặc dữ liệu field với lab; không suy người dùng thật đã cải thiện chỉ từ một máy.

## 14. Macrobenchmark đo cold startup trên build release-like

Một phép đo startup nên chạy **trên ứng dụng mục tiêu riêng** với `MacrobenchmarkRule`, không đo bằng JUnit test thông thường nhấn nút trên debug build. Kết quả cần ghi **StartupMode**, **CompilationMode**, phiên bản app và điều kiện dữ liệu.

Cấu trúc Android Gradle thường gồm module app và module benchmark (ví dụ `:macrobenchmark`). Các artifact AndroidX Benchmark, test runner/UiAutomator cần tương thích với AGP/AndroidX hiện tại; có thể dùng template Macrobenchmark của Android Studio và version catalog. Ví dụ test Kotlin:

~~~kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@LargeTest
@RunWith(AndroidJUnit4::class)
class NotesColdStartupBenchmark {

    @get:Rule val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStartHomeWith500Notes() =
        benchmarkRule.measureRepeated(
            packageName = "com.example.studynotes",
            metrics = listOf(StartupTimingMetric()),
            iterations = 10,
            startupMode = StartupMode.COLD,
            compilationMode = CompilationMode.Partial(),
            setupBlock = {
                // Dataset 500 ghi chú đã được nạp trước
                // bằng test fixture, không seed trong vùng đo.
                pressHome()
            }
        ) {
            startActivityAndWait()
        }
}
~~~

**Lưu ý API:** Đoạn trên minh họa các API `MacrobenchmarkRule.measureRepeated`/`StartupMode`/`CompilationMode.Partial` phổ biến; cách cấu hình target app, build variants và benchmark module cần theo version AndroidX/AGP của project. Benchmark **không tự tạo ra 500 ghi chú** — fixture phải được chuẩn bị từ trước với chính sách reset data nhất quán.

**Cách đọc output:**

- `timeToInitialDisplayMs` — từ launch intent đến frame đầu.
- `timeToFullDisplayMs` — chỉ có ý nghĩa nếu app báo fully drawn đúng thời điểm danh sách có thể sử dụng.
- Minimum/median/maximum startup iterations — median hợp lý để báo typical, nhưng vẫn kiểm dispersion/outliers.
- Trace/JSON: lưu lại cùng commit build để điều tra nếu phiên bản B chậm hơn.

**Không làm sai fixture:** Nếu mỗi iteration của benchmark tự thêm 500 note vào Room, cuối lần thứ mười có thể thành 5.000 note — timing tăng vì dữ liệu khác chứ không phải regression. Seed phải **idempotent** và trạng thái Room trước mỗi run được xác nhận.

### Vì sao dùng CompilationMode.Partial?

Đây là một lựa chọn mô phỏng trường hợp app có thể hưởng **Baseline Profile** trên thiết bị người dùng hiện đại. Nó không tự bảo đảm APK đã chứa profile hợp lệ. Khi mục tiêu là đánh giá tác động của Profile, hãy chạy **hai cấu hình có chủ đích** như `CompilationMode.None()` và `Partial()`, giữ cùng thiết bị/fixture và ghi kết quả riêng. `Full()` thường không đại diện cho app cài từ Google Play trên Android mới, không nên dùng như số mặc định để hứa startup với mọi người dùng.

Tài liệu: [Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview), [CompilationMode API](https://developer.android.com/reference/androidx/benchmark/macro/CompilationMode), [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview).

## 15. Macrobenchmark đo cuộn danh sách Compose

Chỉ số ở đây là **frame timing trong lúc fling**, không phải thời gian từ khi user mở app. Dùng **UI Automator** trong benchmark process để thao tác với Compose UI. Khi root của màn bật `testTagsAsResourceId`, test tag có thể được UI Automator tìm như resource ID.

### Gắn tag định danh vùng cần cuộn

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.testTagsAsResourceId

@Composable
fun NotesListForPerf(notes: List<NotePreview>) {
    LazyColumn(
        modifier = Modifier
            .semantics { testTagsAsResourceId = true }
            .testTag("notes_list")
    ) {
        items(
            items = notes,
            key = { it.noteId }
        ) { note ->
            NoteRow(note)
        }
    }
}
~~~

`NotePreview` và `NoteRow` là kiểu/Composable của ứng dụng, không phải API Android có sẵn. Nếu `testTagsAsResourceId` cần áp dụng ở ancestor/root theo cây semantics để UI Automator thấy đúng node, đặt cấu hình ở root của màn theo hướng dẫn Android. **Không** mở tag chứa noteId của người dùng làm sự kiện analytics.

### Viết benchmark đo gesture khi app/list đã sẵn

~~~kotlin
import androidx.benchmark.macro.CompilationMode
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import androidx.test.uiautomator.Until
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@LargeTest
@RunWith(AndroidJUnit4::class)
class NotesScrollBenchmark {

    @get:Rule val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun scroll500Notes() = benchmarkRule.measureRepeated(
        packageName = "com.example.studynotes",
        metrics = listOf(FrameTimingMetric()),
        iterations = 10,
        compilationMode = CompilationMode.Partial(),
        // Không tự reset Activity giữa setup và gesture.
        // Fixture/harness phải đưa list về item 0 mỗi lượt.
        startupMode = null,
        setupBlock = {
            pressHome()
            startActivityAndWait()
            check(
                device.wait(
                    Until.hasObject(By.res("notes_list")),
                    5_000L
                )
            ) { "Danh sách chưa sẵn sàng" }
            // PRECONDITION kiểm bởi harness:
            // list thực sự ở item 0, đủ 500 note.
            // Cần reset list ở đây nếu app nhớ scroll position.
        }
    ) {
        val list = requireNotNull(
            device.findObject(By.res("notes_list"))
        )
        list.setGestureMargin(device.displayWidth / 5)
        list.fling(Direction.DOWN)
    }
}
~~~

**Điểm rất quan trọng:** `startupMode=null` cho phép tự quản việc khởi chạy/chuẩn bị trong `setupBlock`, tránh Macrobenchmark tự đổi process/Activity state giữa setup và measure. Trong snippet, phần reset list về item 0 là **precondition chưa triển khai** vì phụ thuộc route/semantics của ứng dụng; **không được dùng kết quả so sánh thực tế cho tới khi harness thật kiểm và khôi phục được vị trí đầu** (ví dụ test-only reset action). Nếu chưa bảo đảm điều đó, mỗi lần fling sẽ cuộn trên một đoạn khác và kết quả không còn tương đương.

**Tại sao không cho startup trong measure block?** Nếu đo FrameTimingMetric trong lúc vừa `startActivityAndWait()` vừa fling, các frame khởi động có thể làm lệch phân phối frame dùng để đánh giá cuộn. Với hành trình được định nghĩa là **scroll**, hãy đặt việc mở màn/đợi dữ liệu vào setup.

### Các chỉ số đầu ra và công cụ bổ sung

- `frameOverrunMs` p50/p95/p99: chính cho mức chậm deadline, từ API 31 trở lên.
- `frameDurationCpuMs` p95/p99: giúp biết có tắc CPU render/main thread.
- Perfetto **FrameTimeline**: frame nào miss deadline và thread nào bận; dùng phân tích trace của những lượt chậm.
- Có thể dùng **JankStats** để theo dõi janky frames trong session và gắn trạng thái UI theo màn, không biến mỗi callback thành một analytics event quá lớn.
- Trên device có refresh 90/120Hz, đừng dùng cùng **ngưỡng 16,67ms** mà tuyên bố mọi frame đã đạt deadline.

Tài liệu: [Compose Macrobenchmark guide](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview), [JankStats API](https://developer.android.com/reference/androidx/metrics/performance/JankStats).

## 16. Perfetto/TraceSectionMetric: tìm nguyên nhân chứ không đoán

Sau khi biết D1 có nhiều frame overrun, bước kế tiếp là **nhìn Perfetto trace**. Trace có thể hiển thị:

- Main thread `Choreographer#doFrame`, Compose `recompose/layout/draw` nếu tracing tương ứng được bật.
- Các phần CPU scheduling, lock contention, binder calls, disk IO, render thread.
- FrameTimeline để xem frame bị trễ tại **app side** hay ở thành phần khác.
- Các trace sections tự đặt cho đoạn logic quan trọng.
- Cùng thời điểm Worker/Room/JSON decode có đang chiếm CPU không?

### Dấu một phần công việc đồng bộ bằng Trace

Ví dụ bạn nghi formatter tiêu đề làm việc quá nhiều trong `LazyColumn`:

~~~kotlin
import androidx.tracing.trace

fun formatPreview(model: NotePreview): String =
    trace("NotesPreviewFormat") {
        model.title.trim().take(80)
    }
~~~

Đây là **đoạn đồng bộ** nên có thể dùng `trace("...") { ... }` đơn giản. Không bọc một thao tác `suspend` dài trong trace sync section mà giả định nó đo cả coroutine khi chuyển thread. Với `suspend`/HTTP/Room async, dùng ranh giới trace asynchronous hoặc event/latency instrumentation phù hợp; tránh làm overhead trace thành bottleneck.

Nếu benchmark muốn định lượng số lần/tổng thời gian trace section trên một hành trình, có thể dùng `TraceSectionMetric`:

~~~kotlin
// Ý tưởng trong metrics của Macrobenchmark:
val metrics = listOf(
    FrameTimingMetric(),
    TraceSectionMetric(
        "NotesPreviewFormat",
        TraceSectionMetric.Mode.Sum
    )
)
~~~

**TraceSectionMetric đang được tài liệu Android mô tả là experimental**; kiểm phiên bản thư viện, yêu cầu opt-in và setup trước khi dùng làm gate CI. Nó cho biết số lượt và tổng thời gian section, **không tự chứng minh** section đó là nguyên nhân jank nếu frame scheduling còn yếu tố khác.

### Cách đọc một trace

~~~text
Frame 201: overrun +9ms
  main thread:
    Compose:recompose
    NotesPreviewFormat   18 calls / total 6ms
    Room load/Flow mapping
  RenderThread:
    GPU work, frame deadline miss

Hypothesis:
  formatPreview bị lặp qua nhiều rows trong cùng frame.

Thay đổi thử nghiệm:
  cache/compute stable preview ở data layer,
  tránh format trên main thread mỗi recomposition.

Kiểm chứng:
  trace section count/tổng thời gian giảm,
  NHƯNG quan trọng hơn:
  FrameTimingMetric p95/p99 phải tốt lên trên D1,
  không tăng memory quá mức.
~~~

Các con số trace là **giả lập** để hiểu lập luận nhân quả, không phải kết quả được đo. Nếu giảm số lần format nhưng frame timing không đổi, đừng tuyên bố UX đã cải thiện — bottleneck có thể nằm ở đoạn khác.

Tài liệu: [System tracing](https://developer.android.com/topic/performance/tracing), [Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics).

## 17. Microbenchmark chỉ cho hot code path được cô lập

Khi đã dùng Perfetto phát hiện formatter/encoder hot path là bottleneck, **Microbenchmark** đo lặp lại đoạn code ngắn để biết CPU/allocation thay đổi. Không dùng nó thay thế Macrobenchmark startup hoặc một thao tác có network/disk/cache phức tạp.

~~~kotlin
import androidx.benchmark.junit4.BenchmarkRule
import androidx.benchmark.junit4.measureRepeated
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class PreviewFormatterBenchmark {
    @get:Rule val benchmarkRule = BenchmarkRule()

    @Test
    fun formatTitleRepeated() {
        val input =
            "  Kotlin, Room, ViewModel và Compose  ".repeat(4)

        benchmarkRule.measureRepeated {
            formatPreviewText(input)
        }
    }

    private fun formatPreviewText(source: String): String =
        source.trim().take(80)
}
~~~

**Điều kiện để kết quả có nghĩa:**

1. Đo một hàm có chi phí đủ lớn/được gọi nhiều trong thực tế. Một phép `trim().take(80)` có thể quá nhỏ và bị tối ưu hoá/ảnh hưởng bởi caching; mã trên chỉ dạy cấu trúc BenchmarkRule.
2. Tránh chuẩn bị input nặng **trong đoạn đo** nếu muốn chỉ đo formatter.
3. Đa dạng input khi cần tránh benchmark chỉ chạy trên cache hoặc JIT shape hoàn toàn không đại diện.
4. Dùng blackhole/consume strategy của thư viện hoặc test body khiến kết quả không bị tối ưu bỏ, nếu cần theo phiên bản API.
5. Giữ cùng device/build/thermal và xem **allocation metrics** nếu hàm tạo nhiều String.
6. Sau khi cải thiện microbenchmark, **phải quay lại Macrobenchmark journey** để xác nhận cuộn/khởi động có tốt hơn hay không.

**Đặc biệt:** Nếu Room transaction chậm do disk/lock contention, chạy nó 1000 lần trong Microbenchmark có thể đo một cache-warmed path không đại diện cho Save thực. Chọn **trace+domain latency+database load profile** trước khi tự viết vòng lặp với DB.

Tài liệu: [Microbenchmark](https://developer.android.com/topic/performance/benchmarking/microbenchmark-overview).

## 18. Thống kê: đọc median, p95, p99 và delta đúng cách

Giả sử D1 được chạy **5 cold launches** trên mỗi bản để **minh họa phép tính**, trong khi protocol production dự kiến 10+ iterations và nhiều lô.

| Lượt | Bản A — TTID (ms) | Bản B — TTID (ms) |
| --- | ---: | ---: |
| 1 | 910 | 730 |
| 2 | 880 | 740 |
| 3 | 940 | 710 |
| 4 | 900 | 750 |
| 5 | 870 | 720 |

Sắp xếp:

~~~text
A: [870, 880, 900, 910, 940] → median = 900 ms
B: [710, 720, 730, 740, 750] → median = 730 ms

Delta tuyệt đối = 730 - 900 = -170 ms
Mức giảm tương đối = (900 - 730) / 900 × 100%
                  = 18,888...% ≈ 18,9%
~~~

**Kết luận chính xác:** Trong **fixture và thiết bị D1 của 5 lượt giả lập**, median TTID của B thấp hơn A **170 ms (~18,9%)**. **Chưa đủ** để kết luận bản B cải thiện 18,9% với tất cả người dùng hoặc kết quả có ý nghĩa thống kê. Muốn khẳng định cần thêm repetitions, kiểm nhiễu và các cohort.

### Ý nghĩa các phân vị

- **p50 (median)**: 50% quan sát không lớn hơn (theo quy ước phân vị đã chọn), nói về typical performance.
- **p90**: 90% quan sát bằng hoặc nhanh hơn mốc này; phần chậm nhất còn 10%.
- **p95**: 95% quan sát không lớn hơn; hay dùng cho tail latency của UI/save.
- **p99**: 99% không lớn hơn; nhạy với outlier, cần số mẫu lớn hơn.
- **min/max**: có ích để phát hiện bất thường nhưng thường nhiễu hơn.
- **Mean/average**: phản ánh tổng trung bình nhưng dễ bị kéo bởi một lần rất chậm.

Các **thuật toán tính percentile** (nearest-rank, interpolation) có thể cho con số hơi khác trên cùng tập dữ liệu, nhất là ít mẫu. Khi so báo cáo, dùng **cùng công thức/tool**; đừng tự trộn `p95` Android Benchmark với `p95` telemetry khác rồi coi đã cùng định nghĩa.

### Đừng chỉ báo p50 khi người dùng phàn nàn “thỉnh thoảng bị giật”

Ví dụ cùng D1, mỗi bản có frame overrun p50 âm nhưng p99 rất cao:

| Metric scroll | A (giả lập) | B (giả lập) | Nhận xét |
| --- | ---: | ---: | --- |
| `frameOverrunMs.p50` | −4 ms | −5 ms | Typical frame ổn |
| `frameOverrunMs.p95` | +11 ms | +3 ms | Tail cải thiện 8 ms, **vẫn miss deadline** |
| `frameOverrunMs.p99` | +25 ms | +14 ms | Tail nặng vẫn còn |
| `frameDurationCpuMs.p95` | 24 ms | 18 ms | CPU frame work giảm nhưng chưa hết jank |
| Janky frame % theo cùng định nghĩa | 15% | 8% | Cải thiện trong cùng journey |

**B chưa đạt “mượt hoàn toàn”** vì p95 frame overrun vẫn dương. Nếu muốn quyết định release, đặt một ngưỡng/guardrail rõ theo thiết bị và hành trình, không suy từ “giảm 53% jank” rằng mọi frame đều đúng deadline.

### Không cộng các percentile theo phép tính trung bình

Giả sử có p95 trên D1=+3ms, D2=−2ms và D3=−4ms. **Trung bình của ba p95 không phải p95 của toàn bộ người dùng.** Để có p95 tổng hợp cần raw samples/trọng số cohort theo phân phối người dùng và một định nghĩa nhất quán. Báo theo device cohort nếu chưa có dữ liệu đó.

### Khi kết quả sát nhau

Nếu A median 330 ms và B median 335 ms, hiệu ứng chỉ **+5 ms (~1,5% chậm hơn)** trên một máy cao cấp. Nó có thể là nhiễu. Ghi **“chưa có bằng chứng đáng tin về cải thiện”**, thêm run/kiểm build thermal; không làm tròn 335 thành 330 rồi nói ngang bằng mà không nêu mức sai số.

## 19. Từ metric đến giả thuyết tối ưu, rồi đo lại

Một phép đo hữu ích dẫn đến **giả thuyết có thể bị bác bỏ**, không phải danh sách kỹ thuật tối ưu được chọn sẵn.

| Quan sát | Giả thuyết cần trace xác minh | Can thiệp thử | Metric để xác nhận |
| --- | --- | --- | --- |
| Cold TTID cao trên D1 | Main thread init quá nhiều trước frame đầu | Lazy initialize việc không cần lúc startup | TTID/TTFD, correctness |
| TTID tốt nhưng TTFD cao | Room query/Flow mapping tới list chậm | Index/query/paging hoặc tránh mapping lặp | TTFD/content-ready, query latency |
| Scroll p95 frameOverrun dương | Heavy compose/layout/format trong frame | Stable keys, precompute, giảm main-thread work | Frame overrun p95/p99, memory |
| Save p95 tăng khi 500 note | Transaction chậm do IO/index contention | Tối ưu query/index và phạm vi transaction | Tap-to-SavedLocal p95, rollback correctness |
| Idle power cao | Worker retry quá thường, wakeups/network | Exponential backoff/constraints/batching | Energy/wakeups, sync success |
| RAM tăng sau màn detail | Collector/player/Bitmap không release | Đúng lifecycle/dispose, hạn chế cache | Retained heap/GC, frame timing |
| ANR input dispatch | Main thread sync IO hoặc lock | Đẩy IO khỏi UI, giảm lock contention | ANR rate/trace, data correctness |

**Không “tối ưu” bằng cách xóa dữ liệu hoặc bỏ nghiệp vụ:** Giảm TTFD bằng cách chỉ nạp 10 trên 500 note có thể là lựa chọn UX hợp lệ nếu app dùng paging, nhưng phải định nghĩa **người dùng vẫn tìm/cuộn được ghi chú**. Giảm Save latency bằng cách bỏ insert R5 là **sai**, vì ghi chú sẽ không đồng bộ. Giảm năng lượng bằng cách không chạy WorkManager bao giờ cũng là **sai** nếu user yêu cầu sync.

### Baseline Profiles là biện pháp, không phải metric

Baseline Profiles có thể cải thiện startup và các hot paths bằng cách giúp Android Runtime precompile code. **Profile tồn tại không phải bằng chứng app nhanh hơn**. Cần đo trước/sau với cùng compilation scenario và có kiểm case không profile để phân tích phần lợi ích do profile. Nếu benchmark đã chạy `CompilationMode.Partial()` mà APK A không chứa profile, còn B có, hãy ghi đây là **can thiệp cố ý**, không lẫn với thay đổi code.

## 20. Benchmark trong CI: trend, không biến một số thành chân lý

Một test hiệu năng thường trả **số đo có nhiễu**, không phải pass/fail tuyệt đối như một unit test. CI cần lưu kết quả theo **thiết bị, build, commit, journey, dataset, trạng thái compilation và điều kiện chạy**, sau đó mới quyết định regression.

### Metadata cho mỗi batch đo

~~~json
{
  "app": "com.example.studynotes",
  "commit": "abc123-fixture",
  "journey": "COLD-500-A",
  "deviceCohort": "D1",
  "androidApi": 33,
  "refreshHz": 60,
  "dataset": "500-notes-scope-A",
  "buildVariant": "release-like",
  "compilationMode": "Partial",
  "networkMode": "offline",
  "iterations": 10,
  "metric": "timeToInitialDisplayMs",
  "unit": "ms"
}
~~~

Đây là **schema report tự thiết kế**, không phải định dạng JSON đầu ra cố định của AndroidX Benchmark. Không đưa ID ghi chú người dùng, email hoặc nội dung note thật vào CI artifacts. `commit` là mã fixture minh họa, không nhất thiết là Git hash có thật.

### Cách thiết lập CI có ý nghĩa

1. Chạy trên **thiết bị vật lý chuyên dụng hoặc device farm** có khả năng ổn định, không dùng emulator làm duy nhất khi ra quyết định phát hành.
2. Mỗi build chạy cùng journeys đã chọn: cold startup, scroll 500, Save offline; có thể chạy power test ít thường xuyên hơn vì tốn thời gian và cần thiết bị phù hợp.
3. Lưu JSON/traces được Benchmark xuất ra kèm thông tin phiên bản, nhiệt/pin/refresh mode và fixture.
4. So **median và p95/p99** theo từng nhóm thiết bị; hiển thị trend qua nhiều build, không chỉ một điểm.
5. Đặt **warning threshold** và **hard guardrail** theo ngân sách được đội xác nhận, không gán mọi metric một ngưỡng ms duy nhất.
6. Khi regression có vẻ lớn, chạy lại batch, kiểm thermal/environment drift rồi mới blame commit cụ thể.
7. Nếu benchmark có lỗi làm hỏng fixture, đánh dấu **INVALID RUN**, không ghi giá trị 0ms hay loại âm thầm một outlier không có tiêu chí.
8. Sau release, dùng Android vitals và telemetry đã bảo vệ quyền riêng tư để xác nhận lab trend đúng với user cohorts thực.

### Ví dụ chính sách cảnh báo giả lập

| Metric | Cảnh báo nghiên cứu (minh họa) | Không được vi phạm |
| --- | --- | --- |
| Cold TTID median D1 | Tăng trên 10% so baseline sau khi kiểm nhiễu | App không trắng màn kéo dài bất thường |
| Scroll frame overrun D1 p95 | Trở về dương lớn/điều xấu tăng qua build | Không có frozen frames do lỗi mới |
| Tap-to-SavedLocal p95 D1 | **Tăng hơn 5%** so baseline có kiểm chứng | Không bỏ Room transaction/outbox để giảm latency |
| Memory retained sau 30 lượt màn | Retained object tăng liên tục | Không rò Activity/player/file handle |
| Pending sync completion | Tỷ lệ ACK trong cửa sổ khi mạng sẵn giảm | Không mất/lặp/outbox sai account |
| User-perceived ANR | Có regression/cluster mới sau rollout | Ưu tiên xử lý độ ổn định trước cosmetic wins |

**Các ngưỡng % trong bảng là ví dụ do đội giả lập tự đặt, không phải quy định Android/Google Play.** Nếu baseline quá nhiễu hoặc số lượt ít, một warning không đủ kết luận phải rollback; cần kiểm lại. Nhưng một lỗi correctness/outbox bị mất **không thể được hợp thức hóa** bằng tốc độ tốt hơn.

### Lưu Perfetto traces cho lượt xấu

Kết quả AndroidX Benchmark có thể gồm JSON và trace cho các iterations. Chọn trace outlier để điều tra: frame nào chậm, main thread làm gì, có IO/GC/lock chồng lên không. Không cần ghi toàn bộ trace từ mọi máy người dùng lên server; trace có thể chứa process/operation metadata nhạy cảm, nên retention/quyền truy cập phải được kiểm soát.

Nguồn: [Benchmarking in CI](https://developer.android.com/topic/performance/benchmarking/benchmarking-in-ci).

## 21. Dữ liệu sau phát hành: Android vitals không thay thế test có kiểm soát

Sau khi phát hành qua **Google Play**, **Android vitals** giúp nhìn các dấu hiệu người dùng thật: startup quá lâu, ANR/crash, rendering problems và các chỉ số theo thiết bị/phiên bản khi được hệ thống hỗ trợ. Nhưng dữ liệu field phụ thuộc phân phối user, môi trường hệ thống, sample size và cách Android thu thập.

### Khi nào dùng vitals và khi nào dùng lab?

| Câu hỏi | Câu trả lời từ đâu? |
| --- | --- |
| Bản B có giảm TTID trên D1 với fixture 500 note? | **Macrobenchmark** trong lab |
| Người dùng toàn cầu có ít startup chậm hơn sau rollout? | **Android vitals** theo release/cohort |
| Có frame nào trễ vì Main Thread JSON decode? | **Perfetto/System Trace**, có thể phối hợp Composition tracing |
| Có crash/ANR tăng ở Android 13 RAM thấp? | **Play Console/vitals** và stack/trace khi có |
| Số lần WorkManager sync note thành công? | **Domain telemetry** và backend receipts, không suy từ FPS |
| App tốn pin khi background trên một thiết bị? | **Power profiler**/controlled session, bổ sung field metrics |
| Thay một hàm formatter có giảm CPU hot path? | **Microbenchmark**, sau đó kiểm macro journey |

**Đặc biệt:** Android vitals có ngưỡng để xác định một số sự cố (ví dụ slow/frozen frames, excessive startup), nhưng các ngưỡng đó không phải **mục tiêu UX duy nhất** của ứng dụng. Một người dùng có thể thấy chậm ngay cả khi chưa vượt ngưỡng vitals. Mục tiêu nội bộ nên xuất phát từ hành trình thực và thiết bị đã chọn.

### Phân tích rollout an toàn

1. Phát hành theo staged rollout/track phù hợp, so phiên bản A/B với **device/OS distribution** để tránh Simpson's paradox: B có thể có nhiều người dùng máy chậm hơn.
2. Kiểm **user-perceived ANR**, crash, startup và frame indicators; ưu tiên ổn định nếu regression nghiêm trọng.
3. Nếu chỉ D1 xấu còn D2/D3 tốt, khoanh cohort thiết bị/Android version rồi tái hiện trong lab; không chỉ xem một con số tổng hợp.
4. Theo dõi hiệu ứng đủ lâu để vượt qua nhiễu ngày/giờ/network/usage, đồng thời có khả năng rollback nếu có hại.
5. Không đưa PII/note contents vào custom performance metrics; dùng nhãn device, build, journey với cardinality được giới hạn.

### Chỉ số ANR khác frame rendering

**User-perceived ANR rate** đo tỷ lệ người dùng hoạt động bị ANR loại được tính là user-perceived theo Google Play. Đây là metric độ ổn định cấp user/session, **không** phải `frameOverrunMs.p99`. Một phiên render có frame chậm nhưng app vẫn phản hồi không đồng nghĩa ANR, và một Binder/lock deadlock có thể gây ANR không phải do Compose vẽ nhiều. Phải mở cluster/trace đúng loại thay vì “tối ưu FPS” để chữa mọi ANR.

Nguồn: [Android vitals](https://developer.android.com/topic/performance/vitals), [Diagnose and fix ANRs](https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs), [App startup time](https://developer.android.com/topic/performance/issues/launch-time).

## 22. Ma trận kiểm thử quy trình chọn và đo hiệu năng

| Mã | Kịch bản | Điều phải chứng minh |
| --- | --- | --- |
| P01 | User nói “mở app trắng lâu” | Chọn TTID trước, không chọn CPU% tùy tiện |
| P02 | TTID tốt nhưng list 500 ghi chú vẫn loading | Thêm TTFD/content-ready đúng |
| P03 | Startup cold của A so hot B | **Sai** — phải cùng startup mode |
| P04 | A dùng debug, B dùng release | **Sai** — cùng release-like build |
| P05 | Một bản có Baseline Profile, bản kia không | Khai báo biến compilation/profile, không gộp mù |
| P06 | Bật `ReportDrawnWhen` quá sớm | TTFD giả tốt dù list chưa dùng được |
| P07 | User than cuộn giật trên 60Hz | FrameTimingMetric/FrameTimeline, p95/p99 |
| P08 | D1 60Hz, D3 120Hz | Không dùng một deadline 16,67ms cho mọi máy |
| P09 | `frameOverrunMs.p95` dương | Tail frames trễ deadline, cần trace |
| P10 | `frameDurationCpuMs` giảm nhưng overrun không đổi | UX jank chưa chắc tốt lên |
| P11 | Chạy FrameTimingMetric trên API <31 | Không đòi `frameOverrunMs` như API31+ |
| P12 | Fling A 50 items, B 10 items | Dataset/gesture không cùng journey |
| P13 | Benchmark list chưa reset item 0 | Invalid run, bổ sung reset/assert |
| P14 | Đưa startup frames vào đoạn đo scroll | Metric bị lẫn journey, setup lại |
| P15 | Compose runtime tracing chưa bật | Không mặc nhiên có trace sections chi tiết |
| P16 | JankStats bị log mỗi frame kèm note title | Sai privacy/cardinality, aggregate an toàn |
| P17 | User than Save quay lâu offline | Đo tap-to-SavedLocal/Room, không chờ server |
| P18 | Save note v5 nhưng bỏ outbox R5 | Benchmark nhanh hơn là **sai correctness** |
| P19 | Room transaction rollback | Tách duration thành công/thất bại, không gọi SavedLocal |
| P20 | Dùng `System.currentTimeMillis` đo vài ms | Dùng monotonic clock cho elapsed time |
| P21 | Lấy `StateFlow.value` timestamp làm thời điểm frame vẽ | Không đúng tap-to-visible nếu chưa render |
| P22 | WorkManager chưa chạy vì offline | Báo pending/constrained, không gọi DB Save chậm |
| P23 | Worker result success nhưng command conflict | Không tự gán server ACK |
| P24 | User logout A, pending R5 còn | Không sync qua credential B |
| P25 | Network Wi-Fi so với 3G | Phân biệt cohort, không gộp ACK latency |
| P26 | Memory tăng sau 30 lần mở màn | Retained heap/GC, không chỉ TTID |
| P27 | Heap lớn nhưng GC reclaim bình thường | Không gán leak chỉ từ một ảnh profiler |
| P28 | App idle 10 phút mà CPU wakeups cao | Power/wakeups/Worker attempts |
| P29 | D4 không hỗ trợ power rails | Không bịa mWh/ODPM measurements |
| P30 | ODPM ra 100mWh thiết bị | Không quy 100mWh hoàn toàn cho app |
| P31 | Thiết bị vừa nóng sau batch A | Cooldown và kiểm thermal trước B |
| P32 | Dùng emulator báo latency đại diện người dùng | Không kết luận population performance |
| P33 | D1 RAM thấp chỉ thử 5 note | Không tái hiện fixture 500 note |
| P34 | Nâng Android OS giữa A và B | Không còn controlled A/B |
| P35 | Ngưỡng 16ms dùng cho màn 120Hz | Không theo refresh/deadline thực |
| P36 | Chỉ báo giá trị nhỏ nhất trong 10 lượt | Không phản ánh typical/tail, báo median/percentile |
| P37 | Một outlier ANR kéo trung bình lên | Xem phân phối, trace, stability riêng |
| P38 | Mẫu 5 lượt tính p99 | Số mẫu quá nhỏ cho kết luận tail tin cậy |
| P39 | D1 TTID 900→730ms | Mức giảm 170ms ≈18,9%, chỉ trong cohort |
| P40 | D1 frame overrun p95 +11→+3ms | Tốt hơn nhưng vẫn có frame trễ deadline |
| P41 | D1 Save p95 145→155ms | Chậm hơn ≈6,9%, vi phạm guardrail 5% giả lập |
| P42 | D3 TTID 330→335ms | Không khẳng định B nhanh hơn ở D3 |
| P43 | Tính trung bình p95 của D1/D2/D3 | Không tạo thành p95 dân số |
| P44 | Một lần test chạy với profiler nặng | Không dùng làm benchmark production timing |
| P45 | Microbenchmark formatter tốt hơn 20% | Phải quay lại macro scroll journey xác nhận |
| P46 | Trace thiếu event do instrumentation sai | Không được kết luận function không chạy |
| P47 | CI benchmark có kết quả flaky | Ghi environment, rerun và theo dõi trend |
| P48 | CI threshold chưa có baseline đáng tin | Chỉ warning/đo thêm, không fake hard pass |
| P49 | Play vitals user mix thay đổi giữa version | Phân tích theo device/OS/release |
| P50 | App có user-perceived ANR mới | Ưu tiên stability trước cosmetic improvement |
| P51 | Chỉ đo số trung bình CPU toàn app | Không chứng minh UI/user journey tốt hơn |
| P52 | App xóa pending outbox để Save nhanh hơn | Regression correctness nghiêm trọng |
| P53 | Ảnh chụp trace chứa nội dung note thật | Review quyền truy cập/retention/redaction |
| P54 | Không lưu commit/build hash trong report | Không tái lập được kết quả |
| P55 | Device refresh mode tự chuyển trong quá trình đo | Batch không đồng nhất, cần tách/lặp lại |
| P56 | WorkManager wakeup giảm nhưng ACK success cũng giảm | Tối ưu không đạt guardrail chức năng |
| P57 | Save local nhanh nhưng UI phản hồi chậm | Đo thêm tap-to-visible, Compose rendering |
| P58 | D2 khỏe hơn D1 nhưng p95 khác | Giữ cohort riêng, không quy mọi khác biệt cho code |
| P59 | B thay đổi list dataset khi tối ưu | Không so tương đương nếu UX/fixture khác |
| P60 | Có trace nguyên nhân nhưng không chạy lại benchmark | Không thể kết luận thay đổi đã giúp người dùng |

**Để vượt qua bài học**, cần ít nhất: P01–P14 (chọn đúng startup/scroll), P17–P24 (Save/offline boundary), P31–P43 (device/protocol/statistics) và P45/P60 (chẩn đoán phải xác nhận lại). Các trường hợp còn lại mở rộng cho memory, power, CI và phát hành.

### Một số sai lầm phổ biến

- **Dùng FPS trung bình cho mọi thứ:** Không trả lời vì sao app mở trắng 1 giây hay vì sao Save offline đợi.
- **Chỉ đo trên thiết bị mạnh:** Có thể bỏ lỡ bottleneck RAM/CPU/IO của cohort gặp vấn đề.
- **Đo trên debug rồi hứa performance release:** Cấu hình biên dịch khác, debugger/profiler có overhead.
- **So sánh cold A với warm B:** Không cùng trạng thái process/cache.
- **Đặt `reportFullyDrawn` trước khi nội dung chính sẵn:** TTFD nhỏ giả.
- **Lấy một outlier hoặc best run làm thành tích:** Không kiểm phân phối và noise.
- **Tắt Worker/giảm query đến mức không còn dữ liệu:** Hiệu năng nhanh nhưng chức năng sai.
- **Bỏ qua thermal/refresh/network:** Thay đổi môi trường có thể lớn hơn tác dụng code.
- **Tối ưu một hàm trong microbenchmark rồi kết luận cả app mượt:** Chưa kiểm end-to-end journey.
- **Nhìn vitals tổng hợp mà không chia device:** Có thể che regression ở thiết bị phổ thông.

## 23. Bài thực hành: chọn phép đo cho bản B của Study Notes

### Dữ kiện đầy đủ

Nhóm Android đã sửa code khởi tạo và định dạng danh sách ghi chú. Cần đánh giá **bản A baseline** với **bản B candidate** trước khi rollout, không chỉ dựa vào một lần mở ứng dụng. Tất cả số dưới đây **giả lập cho bài tập**, không phải benchmark thực đo.

**Điều kiện chung:** Cùng applicationId `com.example.studynotes`, dataset **500 ghi chú** của `scope-A`, build release-like và `CompilationMode.Partial()`, cùng trạng thái Baseline Profile đã được xác nhận, mạng **OFFLINE** cho startup/list/Save, cùng fixture Room và cùng định nghĩa hành trình. D1/D2/D3 là các **cohort giả lập** đã mô tả ở mục 11. Không có server ACK trong phần Save offline.

| Thiết bị | Android/API | RAM | Refresh | Mục tiêu |
| --- | --- | --- | --- | --- |
| **D1** | Android 13/API 33 | 4 GiB | **60Hz** | Máy phổ thông, ưu tiên startup/scroll |
| **D2** | Android 14/API 34 | 8 GiB | **90Hz** | Kiểm hiệu quả trung cấp |
| **D3** | Android 15/API 35 | 12 GiB | **120Hz** | Kiểm regression/frame budget cao |

D1 có dữ liệu **5 lần cold startup** để tính median thủ công:

| Lượt | A TTID (ms) | B TTID (ms) |
| --- | ---: | ---: |
| 1 | 910 | 730 |
| 2 | 880 | 740 |
| 3 | 940 | 710 |
| 4 | 900 | 750 |
| 5 | 870 | 720 |

D2/D3 có **median startup giả lập** đã tính bằng cùng một protocol, nhưng không cung cấp raw iterations, nên **không đánh giá được variance từ bảng**. Các metric scroll/Save cũng là số tổng hợp giả lập từ phép đo riêng theo journey:

| Metric | D1 A | D1 B | D2 A | D2 B | D3 A | D3 B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Cold **TTID median (ms)** | 900 | 730 | 520 | 475 | 330 | 335 |
| Cold **TTFD median (ms)** | 1400 | 1200 | 860 | 790 | 580 | 600 |
| Scroll `frameOverrunMs.p95` | +11 | +3 | +5 | 0 | −2 | −3 |
| Scroll `frameOverrunMs.p99` | +25 | +14 | +15 | +9 | +3 | +2 |
| Scroll janky frame % (cùng định nghĩa trong cohort) | 15% | 8% | 8% | 5% | 4% | 3% |
| Tap-to-SavedLocal **p95 (ms)** | 145 | 155 | 95 | 92 | 62 | 60 |
| Save thành công có **note+outbox cùng commit** | 100% | 100% | 100% | 100% | 100% | 100% |

**Ngân sách UX giả lập của nhóm:**

- Ưu tiên giảm Cold TTID median trên **D1 xuống không quá 750 ms**.
- Không chấp nhận regression đã được xác nhận của **Tap-to-SavedLocal p95 lớn hơn 5%** trên bất kỳ cohort nào.
- Khi tối ưu scroll, p95 `frameOverrunMs` **càng thấp càng tốt**; mục tiêu dài hạn là không dương trong kịch bản đo, nhưng một cải thiện có thể vẫn còn jank.
- Không đánh đổi **correctness: Room Save note và outbox phải nguyên tử**, không mất/nhân đôi lệnh.
- Chưa có số power/energy được đo, không được kết luận hiệu quả pin.
- D1 chỉ có 5 raw startup iterations nên chưa đủ để tuyên bố cải thiện trên toàn bộ người dùng; cần thêm run/trend trước quyết định phát hành.

### Nhiệm vụ

1. Với lời phàn nàn **“mở app trắng lâu”**, chọn **metric chính**, **tool** và **điểm bắt đầu/kết thúc**.
2. Khi app vẽ background trước nhưng danh sách 500 ghi chú đến chậm, TTID có đủ chưa? Chọn metric bổ sung và điều kiện `ReportDrawnWhen`.
3. Với lời phàn nàn **“cuộn 500 ghi chú bị giật trên D1”**, chọn metric tail nào và công cụ trace để tìm nguyên nhân.
4. Tính frame budget danh nghĩa cho D1/D2/D3 theo `1000 / refreshHz`.
5. Với `frameOverrunMs.p95 = +3ms` của B trên D1, có được kết luận **mọi frame đã mượt** không?
6. Sắp xếp dữ liệu TTID D1 bản A và B, tính median và mức giảm **ms và %**.
7. Tính mức cải thiện TTID median trên **D2** và tình trạng TTID trên **D3**; có nên nói bản B nhanh hơn trên mọi cohort không?
8. Bản B trên D1 có đạt mục tiêu **median TTID ≤ 750ms** không?
9. Tính chênh lệch **Tap-to-SavedLocal p95** ở D1; kiểm **guardrail tăng không quá 5%**.
10. Nếu startup cải thiện nhưng guardrail Save D1 bị vi phạm, nên phát hành ngay chỉ vì TTID giảm không? Cần làm gì tiếp?
11. Tính mức giảm p95 frame overrun của D1 và diễn giải p99 **+14ms** sau tối ưu.
12. Vì sao **p95 của D1, D2, D3 không được cộng rồi chia 3 để gọi là p95 người dùng**?
13. Nếu muốn tìm chính xác lý do scroll còn giật sau tối ưu, chọn **Perfetto/JankStats/Android Studio Profiler** theo thứ tự câu hỏi.
14. Nếu nghi một hàm format preview gây CPU spikes, khi nào dùng **Microbenchmark**? Điều gì phải kiểm lại sau đó?
15. Với Save offline từ note v4→v5 và outbox R5, mốc nào dùng để đo “Đã lưu cục bộ”? Có phải đợi WorkManager ACK không?
16. Nếu thiết bị D1 quá nóng khi chạy bản B, kết luận về giảm 170ms có đáng tin không? Cần sửa protocol gì?
17. Nếu một bản đo trên emulator còn bản kia trên D1 thật, có thể kết luận gì? Cần đo lại như thế nào?
18. Nếu người dùng báo tốn pin lúc idle, chọn metric, tool và loại **thiết bị D4** cần bổ sung.
19. Nêu ít nhất **5 metadata** phải đi kèm mỗi batch đo để CI có thể tái lập.
20. Chọn một cách kiểm tiến độ sau release trong **Android vitals/Play Console** mà không nhầm field data với benchmark lab.
21. Vì sao việc tăng `syncedLocalRevision` mà chưa có server ACK là lỗi correctness, dù giúp báo cáo sync nhanh hơn?
22. Đề xuất một kết luận phát hành **có điều kiện** từ các số đo trên, nêu rõ kết quả đã biết và điểm chưa biết.

### Đáp án tự đối chiếu: tính các con số

**Câu 1–3:** Startup trắng màn dùng `StartupTimingMetric.timeToInitialDisplayMs` trên **Macrobenchmark**, từ launch intent tới frame đầu. Nếu list chưa sẵn, bổ sung **TTFD/content-ready** với điều kiện “500 notes local đã nạp hoặc empty-state chính xác đã render”. Scroll dùng **FrameTimingMetric.frameOverrunMs p95/p99** cùng Perfetto FrameTimeline, không chỉ average FPS.

**Câu 4 — frame budget danh nghĩa:**

~~~text
D1: 1000 / 60 = 16,666...ms ≈ 16,67ms
D2: 1000 / 90 = 11,111...ms ≈ 11,11ms
D3: 1000 / 120 =  8,333...ms ≈  8,33ms
~~~

Đây là **chu kỳ refresh**, không phải một phép tính thay thế toàn bộ deadline rendering pipeline. `frameOverrunMs` là metric sát deadline thực hơn nếu có và đo trong điều kiện phù hợp.

**Câu 5 và 11 — jank:** D1 bản B `frameOverrunMs.p95=+3ms`, nghĩa là ở mốc p95 đã **trễ deadline 3ms**; không thể nói mọi frame mượt. So với A là **+11→+3**, tail cải thiện **8ms**, còn p99 **+25→+14**, vẫn có một số frame rất trễ. Tỷ lệ janky frames giả lập 15%→8% giảm **7 điểm phần trăm**; không gọi đó là “giảm 7% tương đối”. Nếu tính tương đối, `(15−8)/15≈46,7%`.

**Câu 6 — D1 median và tỷ lệ:**

~~~text
D1 A sorted: [870,880,900,910,940]
median A = 900ms

D1 B sorted: [710,720,730,740,750]
median B = 730ms

Delta B-A = -170ms
(900-730)/900 * 100 = 18,888...% ≈ 18,9% faster
~~~

**Câu 7 — D2, D3:**

~~~text
D2: 520 → 475ms; giảm 45ms
     (520-475)/520 * 100 ≈ 8,65% giảm

D3: 330 → 335ms; tăng 5ms
     (335-330)/330 * 100 ≈ 1,52% chậm hơn
~~~

B **không nhanh hơn trên mọi cohort**. Chênh D3 nhỏ, có thể là noise khi chưa có raw distribution; cần thêm run. Không dùng D1 kết luận thay cho D3.

**Câu 8:** D1 B median TTID = **730ms**, đạt mục tiêu giả lập **≤750ms** trong 5 lượt dữ liệu minh họa. Nhưng mục tiêu được đo với ít mẫu, cần xác nhận lại trong protocol/CI ổn định.

**Câu 9 — regression Save D1:**

~~~text
A Save p95 = 145ms
B Save p95 = 155ms
Delta = +10ms
Tăng tương đối = (155-145)/145 * 100 ≈ 6,90%
Guardrail tối đa +5% → VƯỢT NGƯỠNG
~~~

**Câu 10 và 22 — quyết định:** **Chưa nên tuyên bố bản B đã đạt mọi điều kiện để release rộng.** Startup và scroll D1 có tín hiệu cải thiện; nhưng Save D1 p95 **tăng 6,9%**, vượt guardrail giả lập **5%**, còn D3 TTID không cải thiện rõ. Cần chạy thêm các batch trên D1/D3 cùng thermal/build/fixture, xác nhận regression Save là thật, dùng trace tìm nguyên nhân và sửa/đánh giá lại; kiểm không mất Room/outbox. Nếu guardrail tiếp tục bị vi phạm, **không coi đổi nhanh startup là lý do bỏ qua**.

**Câu 12:** p95 là **phân vị của dữ liệu raw**, không thể tính bằng trung bình ba p95 thiết bị. Không có user mix/weighted raw sample hợp lệ thì báo theo cohort, không tạo một chỉ số “toàn người dùng” từ ba số p95.

**Câu 13–14:** Dùng **FrameTimingMetric** xác định frame nào bị trễ; **Perfetto FrameTimeline/Compose tracing** để tìm main-thread/RenderThread/GC/IO; dùng **Microbenchmark** khi đã xác định một hot function CPU có chi phí cần đo độc lập. Phải quay lại **Macrobenchmark scroll journey** xác nhận UX thật cải thiện.

**Câu 15:** Local Save đo **Tap→Room transaction commit→UI render “Đã lưu cục bộ”**. WorkManager ACK là một metric sync **riêng**. Offline có thể chưa có ACK, nhưng Save local vẫn xong; correctness yêu cầu note v5+R5 cùng commit, `syncedLocalRevision` không được tự tăng khi chưa server receipt.

**Câu 16–17:** Nếu B đo trên thiết bị nóng hoặc emulator khác thiết bị A, so sánh không đáng tin. Làm nguội, giữ cùng phần cứng/build/refresh/compilation/data, lặp xen kẽ nếu khả thi và so phân phối; dùng thiết bị vật lý cho performance đại diện.

**Câu 18:** Dùng **Power Profiler/ODPM** trên D4 hỗ trợ power rails (kiểm thiết bị thực tế), đo workload idle/Worker và baseline idle control, cùng brightness/radio/thermal; không kết luận tiêu thụ pin riêng của app trực tiếp từ power rail cấp thiết bị.

**Câu 19:** Metadata tối thiểu: commit/app version, device/SoC, RAM, Android API, refresh mode, build variant, compilation/profile status, fixture 500 notes, network mode, battery/thermal, iteration count, metric/unit. Không chứa nội dung note thật.

**Câu 20:** Sau phát hành, theo dõi **Android vitals startup, user-perceived ANR và rendering metrics** theo device/OS/version, đối chiếu nhóm D1; lab metric chỉ là bằng chứng controlled experiment, vitals phản ánh field theo cách Google thu thập.

**Câu 21:** `syncedLocalRevision` chỉ được tăng sau **server ACK** hợp lệ. Tăng trước làm giao diện nói đã đồng bộ khi R5 còn pending, có thể mất thay đổi nếu app xóa command tưởng đã gửi; đây là **lỗi correctness**, không phải performance win.

### Các biến thể độc lập

Mỗi biến thể dưới đây thay **một hoặc vài điều kiện được ghi rõ**, không được cộng dồn vào dataset ca cơ sở.

**Biến thể A — app chỉ vẽ skeleton sớm hơn**

B giảm TTID D1 từ 900 xuống **600ms**, nhưng `ReportDrawnWhen` báo full khi Room Flow vẫn đang loading và danh sách 500 note chỉ sẵn ở **1.700ms** thay vì 1.400ms của A.

**Đáp án:** TTID tốt hơn nhưng trải nghiệm “mở app để xem ghi chú” **chậm hơn** theo content-ready/TTFD đúng. Sửa định nghĩa fully drawn và đo lại, không tuyên bố cải thiện chỉ dựa 600ms.

**Biến thể B — compilation không đồng nhất**

A chạy `CompilationMode.None()`; B chạy `CompilationMode.Partial()` với Baseline Profile.

**Đáp án:** Không thể quy toàn bộ delta cho code optimization vì đã đổi **compilation state**. Hoặc xác định đây là thí nghiệm *tác động của profile* và báo rõ, hoặc so code A/B trong cùng mode/profile state.

**Biến thể C — D1 bị ép màn 120Hz**

Đổi D1 từ **60Hz** sang **120Hz** trong lúc đo B, còn A giữ 60Hz.

**Đáp án:** Frame deadlines khác, `frameOverrunMs`/jank rate không thể so như cùng điều kiện. Ghi refresh mode thực, đo lại trong cùng mode hoặc báo kết quả theo mode riêng.

**Biến thể D — Worker bị trì hoãn vì offline 45 phút**

R5 đã commit lúc 09:00, điện thoại offline tới 09:45, sau đó Worker chạy 2 giây và server ACK.

**Đáp án:** Tap-to-SavedLocal vẫn tính bằng ms quanh 09:00; pending age khoảng 45 phút (cộng queue/processing tùy mốc), Worker runtime khoảng 2 giây nếu ranh giới đúng. Không gọi Room Save “mất 45 phút”, cũng không ép Worker chạy khi không có mạng.

**Biến thể E — D4 không cung cấp ODPM rails**

Thiết bị D4 được chọn vì có giá cao nhưng Power Profiler không hiển thị rail dữ liệu cần đo.

**Đáp án:** **Không bịa số mWh**; chọn máy hỗ trợ/giải pháp khác, đo wakeups/CPU/network và giới hạn kết luận tương ứng.

**Biến thể F — frame p95 tốt hơn, memory leak mới xuất hiện**

Sau B, scroll overrun D1 giảm nhưng mỗi lần mở/đóng chi tiết note lại giữ thêm một player/collector; sau 30 lượt RAM tăng liên tục.

**Đáp án:** Đây là regression memory/lifecycle, cần profiler/retained reference test và sửa leak. Không chấp nhận “jank tốt” để bỏ qua crash/process-kill risk; chạy lại scroll sau khi sửa.

**Biến thể G — chỉ có p50, không có p95, nhưng user than thỉnh thoảng giật**

Nhóm chỉ đo trung bình FPS và p50 frame duration trên D3.

**Đáp án:** Bổ sung **frameOverrun p95/p99** khi API cho phép, trace ở lượt chậm và đủ frame samples; p50 tốt không phủ nhận một số frame miss deadline nặng.

## 24. Checklist chọn phép đo, tài liệu chính thức và tổng kết

### Checklist trước khi nhận kết quả benchmark

| Nhóm | Câu hỏi xác minh | Đạt khi |
| --- | --- | --- |
| **Trải nghiệm** | Journey thật cần cải thiện đã được mô tả? | Có điểm bắt đầu/kết thúc rõ |
| **Metric chính** | Metric có đo đúng khi user cảm thấy xong? | Startup, scroll, Save, sync không bị trộn |
| **Guardrails** | Có giới hạn correctness/crash/ANR/memory/power? | Không đổi hiệu năng lấy mất dữ liệu |
| **Cold/warm/hot** | A và B có cùng startup mode? | Có |
| **TTFD** | Fully drawn signal phản ánh content usable? | Có |
| **Frame metric** | Đang đo đúng gesture, đúng deadline/refresh? | Có |
| **API support** | Metric như frameOverrunMs có trên API thiết bị? | Có hoặc có fallback phù hợp |
| **Thiết bị** | Có ít nhất cohort bị ảnh hưởng và nhóm đối chiếu? | Không chỉ một flagship/emulator |
| **Build** | Cùng release-like variant, không debugger attached? | Có |
| **Compilation** | Cùng Profile/CompilationMode hoặc thí nghiệm cố ý? | Được ghi rõ |
| **Fixture** | Cùng 500 note và account/data state? | Có |
| **Offline** | Room Save đo độc lập với server ACK? | Có |
| **WorkManager** | Pending, constrained, running và ACK được tách? | Có |
| **Thermal** | Nhiệt/pin/battery saver không làm lệch A/B? | Đã theo dõi |
| **Refresh** | Mode 60/90/120Hz được lưu cùng kết quả? | Có |
| **Độ lặp** | Có nhiều iterations, thống kê median/tail? | Không dùng best run duy nhất |
| **Nhiễu** | Outlier, cache, background apps được xem xét? | Có |
| **Trace** | Có đường chẩn đoán nguyên nhân khi metric xấu? | Perfetto/Profiler hoặc công cụ phù hợp |
| **CI** | Lưu build hash, device, fixture, JSON, trace? | Có |
| **Privacy** | Traces/logs không rò raw note/account/URI/token? | Có |
| **Regression** | Thử nghiệm B có làm Save/jank/memory xấu hơn? | Đã kiểm theo cohort |
| **Phát hành** | Android vitals/field telemetry xác nhận xu hướng? | Có kế hoạch sau rollout |
| **Kết luận** | Báo cả điều đã biết và hạn chế mẫu? | Không suy rộng quá bằng chứng |

### Mẫu một kế hoạch đo ngắn dùng cho dự án thật

~~~text
PERFORMANCE MEASUREMENT PLAN
Product: Study Notes
Goal: cải thiện cold-start danh sách 500 note trên nhóm RAM thấp.

User journey:
  Tap icon → Activity first frame → 500 notes local usable.

Primary:
  Macrobenchmark StartupTimingMetric
  TTID median; TTFD median có ReportDrawnWhen đúng.

Guardrails:
  FrameTimingMetric scroll p95/p99
  Tap-to-SavedLocal p95
  Crash/ANR và Room outbox correctness

Devices:
  D1 low-end 60Hz; D2 mid 90Hz; D3 high 120Hz
  OS, refresh mode, thermal và RAM được lưu.

Build/fixture:
  Release-like; cùng CompilationMode.Partial()
  500 notes, scope-A, offline, preseeded Room fixture.

Protocol:
  Nhiều iterations mỗi thiết bị, nhiều batches;
  kiểm cooling/background load.
  A/B cùng build settings và dataset.

Output:
  median/min/max, p95/p99, delta ms/%,
  raw samples/JSON/traces, commit metadata.

Decision:
  Chỉ chấp nhận khi metric mục tiêu tốt hơn và
  guardrail không bị vi phạm đã xác nhận.
  Theo dõi Android vitals theo device sau rollout.
~~~

### Tài liệu chính thức

- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo startup/scroll app thật với `MacrobenchmarkRule`, `StartupMode`, `CompilationMode`.
- [Android Developers — Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics): `StartupTimingMetric`, `FrameTimingMetric`, `TraceSectionMetric` và giải thích percentile/frame overrun.
- [Android Developers — App startup time](https://developer.android.com/topic/performance/issues/launch-time): cold/warm/hot, TTID/TTFD, điểm fully drawn và chẩn đoán startup.
- [Android Developers — Compose ReportDrawnWhen](https://developer.android.com/reference/kotlin/androidx/activity/compose/package-summary): signal ready-to-display trong Compose.
- [Android Developers — Macrobenchmark API reference](https://developer.android.com/reference/androidx/benchmark/macro/MacrobenchmarkRule): `measureRepeated` và điều kiện setup/measure.
- [Android Developers — CompilationMode API](https://developer.android.com/reference/androidx/benchmark/macro/CompilationMode): None/Partial/Full/Ignore và ý nghĩa profile.
- [Android Developers — Microbenchmark overview](https://developer.android.com/topic/performance/benchmarking/microbenchmark-overview): đo hot code path, allocation và lưu ý cache/nhiệt.
- [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing): Perfetto, CPU/Memory Profiler và system trace.
- [Android Developers — Slow rendering](https://developer.android.com/topic/performance/issues/render): jank, frozen frames, frame timeline và ANR.
- [Android Developers — JankStats](https://developer.android.com/reference/androidx/metrics/performance/JankStats): theo dõi frame jank gắn cửa sổ.
- [Android Developers — Power Profiler](https://developer.android.com/studio/profile/power-profiler): ODPM và giới hạn dữ liệu energy theo phần cứng.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): compiler profiles có thể hỗ trợ startup/hot paths, cần benchmark xác nhận.
- [Android Developers — Benchmarking in CI](https://developer.android.com/topic/performance/benchmarking/benchmarking-in-ci): kết quả có nhiễu, lưu JSON/traces, xu hướng trên thiết bị thật.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): chỉ số chất lượng sau phát hành qua Google Play.
- [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs): nguyên nhân main-thread/lock/IO và cách điều tra.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): tách local source of truth và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): constraints, retry và scheduling background jobs.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): source of truth cho note/outbox và transaction.
- [Android Developers — Compose performance](https://developer.android.com/develop/ui/compose/performance): công cụ điều tra recomposition/layout và khuyến nghị hiệu năng.

**Tổng kết:** Muốn cải thiện hiệu năng Android, bắt đầu bằng **trải nghiệm cần cải thiện**. Nếu người dùng chờ app mở, đo **TTID/TTFD**; nếu cuộn bị giật, đo **frame overrun p95/p99** trên các màn 60/90/120Hz; nếu nút Lưu chậm, đo **tap-to-SavedLocal/Room commit**, không lấy latency WorkManager/Internet làm thay thế; nếu tốn pin, đo **power/wakeups** trên thiết bị hỗ trợ. Dùng **Macrobenchmark** để đánh giá end-to-end, **Perfetto/Profiler** để tìm nguyên nhân, **Microbenchmark** để cô lập hot function, **Android vitals** để kiểm tra xu hướng ngoài thực tế. Giữ **build, compilation, dataset, thermal, refresh mode, network và device cohort** nhất quán; báo **median/tail/distribution** cùng sai số, không chỉ best run. Khi bản B cải thiện cold startup nhưng làm Save chậm hơn guardrail, kết quả đúng là **điều tra và đo lại trước khi khẳng định thắng lợi**. Hiệu năng chỉ có ý nghĩa khi dữ liệu ghi chú vẫn đúng, outbox không mất và ứng dụng tiếp tục phục vụ người dùng trên các thiết bị họ thật sự sử dụng.











