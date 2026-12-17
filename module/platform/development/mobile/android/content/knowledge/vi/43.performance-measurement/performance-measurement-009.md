# Phân biệt chi phí công cụ debug với hiệu năng của bản phát hành

> **Học phần:** Đo hiệu năng  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình với ViewModel/luồng dữ liệu, lưu bằng Room, đồng bộ offline bằng WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play.  
> **Trọng tâm:** nhận biết khi nào **debugger/profiler/logging/tracing** làm thay đổi hành vi của ứng dụng; phân biệt **chi phí của công cụ quan sát**, **khác biệt giữa bản debug và release**, và **hiệu năng người dùng thực sự trải nghiệm trên bản phát hành**.

## 1. Tình huống: bản debug của Sổ Tay cuộn giật, bản release lại khác

Nhóm phát triển ứng dụng ghi chú **Sổ Tay** bằng Jetpack Compose. Danh sách có 1.000 ghi chú từ Room; màn dùng ViewModel/StateFlow; một WorkManager chạy đồng bộ khi có mạng.

Developer thử cuộn danh sách khi gắn Android Studio debugger và mở Layout Inspector. Thấy khựng, người đó kết luận:

> “Compose không đủ nhanh. Chắc lên Google Play người dùng cũng sẽ thấy giật như vậy.”

Một QA khác cài bản release-like không gắn debugger, cùng dữ liệu thử, lại thấy mượt hơn nhiều. Ai đúng?

**Chưa ai có đủ bằng chứng.** Có ít nhất ba nguồn khác biệt cần tách:

1. **Build khác nhau:** `debuggable`, R8/minification, resource shrinking, compiler/runtime configuration, Baseline Profile, signing/distribution.
2. **Công cụ quan sát khác nhau:** debugger, sampling profiler, method tracing, memory allocation tracker, Layout Inspector, Logcat, StrictMode, LeakCanary.
3. **Điều kiện chạy khác nhau:** thiết bị thật/emulator, nóng máy, pin/nguồn, cache, ART compilation/JIT, mạng, dữ liệu seed, background jobs, startup mode.

Không thể lấy số đo khi **debug + profiler + emulator** làm dự đoán trực tiếp cho **release được phát qua Play trên máy người dùng**.

## 2. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **instrumentation overhead** với hiệu năng nghiệp vụ thực tế.
2. Giải thích tại sao debug và release có thể chạy khác dù cùng mã nguồn.
3. Biết công cụ nào phù hợp để **tìm nguyên nhân**, công cụ nào phù hợp để **đo mức người dùng trải nghiệm**.
4. Thiết kế so sánh cặp **cùng build, bật/tắt công cụ** để ước lượng chi phí quan sát.
5. So sánh **debug vs release-like** mà không gán toàn bộ chênh lệch cho profiler.
6. Chọn Macrobenchmark, Microbenchmark, Perfetto, JankStats, Android Studio Profiler theo mục tiêu.
7. Đo cold/warm/hot startup, cuộn Compose, Room query, đồng bộ WorkManager và xử lý network.
8. Kiểm soát thermal throttling, ART compilation, Baseline Profile, cache, dataset, animation và network.
9. Đọc median/p95/p99 có hiểu giới hạn mẫu, không kết luận từ một lần bấm.
10. Hiểu vì sao method tracing/heap dump có thể làm thay đổi thread scheduling và che hoặc tạo race.
11. Thiết kế performance regression gate cho đúng **artifact** phát hành.
12. Giữ profiling/telemetry an toàn, không log token hay nội dung ghi chú.
13. Viết report tách rõ **triệu chứng**, **quan sát**, **giả thuyết**, **thí nghiệm**, **kết luận**.
14. Dùng dữ liệu beta/Android vitals sau phát hành để bổ sung, không thay thế lab benchmark.

## 3. Mô hình tư duy: phép đo có thể làm thay đổi đối tượng được đo

Một phép đo gần đúng:

```text
Kết quả quan sát
  = hành vi của build được đo
  + tác động của công cụ đo
  + biến thiên thiết bị/OS/runtime
  + sai số phương pháp và môi trường
```

Đây là **mô hình khái niệm**, không phải phương trình cộng tuyến tính luôn đúng. Thành phần có thể **tương tác**:

- Method tracing kéo dài một đoạn xử lý → timeout xảy ra ở một thứ tự khác.
- Heap dump dừng hoặc làm chậm ứng dụng → chu kỳ GC và peak memory thay đổi.
- Debug build chạy chậm → task nền có thời gian “chen vào” khác.
- Perfetto capture làm tăng tải I/O ở một số cấu hình → jank có thể thay đổi.
- Gắn debugger không chỉ cộng thêm một số mili giây cố định; breakpoint có thể dừng thread hoàn toàn.

**Không có công cụ đo bằng không chi phí tuyệt đối.** Mục tiêu là chọn phép đo có **độ nhiễu chấp nhận được**, biết nó đã tác động như thế nào và xác nhận lại trên bản gần release.

## 4. Ba câu hỏi khác nhau cần ba kiểu bằng chứng

| Câu hỏi | Cần ưu tiên | Không đủ để kết luận |
|---|---|---|
| “Người dùng beta mở app mất bao lâu?” | Release-like, Macrobenchmark trên thiết bị thật, telemetry sau rollout. | Stopwatch khi gắn debugger. |
| “Tại sao có khựng ở lúc mở Room?” | Perfetto/system trace, CPU sampling, kiểm main thread và query path. | Chỉ nhìn p95 startup rồi đoán nguyên nhân. |
| “Profiler làm số đo thay đổi bao nhiêu?” | **Cùng artifact + cùng workload**, đo có công cụ và không công cụ; lặp nhiều lần. | So debug+profiler với release không profiler. |

Bước chẩn đoán và bước đánh giá chất lượng cuối là hai công việc liên quan nhưng không đồng nhất.

## 5. Debug build và release build không chỉ khác tên

Một dự án Android có thể dùng các build types:

```kotlin
android {
    buildTypes {
        getByName("debug") {
            isDebuggable = true
        }
        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            isShrinkResources = true
        }
    }
}
```

Đây là **mẫu minh họa Kotlin DSL**; cần bổ sung `namespace`, `compileSdk`, `buildFeatures`, ProGuard/R8 rules, signing, dependencies và DSL/plugin phiên bản thực của dự án. Một số project cố tình không bật shrink ở release; hãy **đọc cấu hình build thực**, không mặc định đoạn trên đúng cho mọi app.

Các khác biệt có thể ảnh hưởng:

- `debuggable=true` cho phép những đường công cụ debug/profile nhất định và có thể thay đổi hành vi runtime.
- R8 có thể tối ưu/inlining/loại mã không dùng, làm call stack và hiệu năng khác.
- Resource shrinking làm kích thước APK/AAB khác; kích thước nhỏ hơn **không tự bảo đảm** mọi tác vụ CPU nhanh hơn.
- Baseline Profiles và trạng thái ART compilation ảnh hưởng startup/scroll.
- Feature flags và debug-only libraries có thể làm init path khác.
- Logging/StrictMode/LeakCanary thường chỉ được cấu hình trong debug, làm baseline đo khác.

**Đừng viết “release luôn nhanh hơn debug” như định luật**. Release thường phản ánh hành vi sản phẩm tốt hơn, nhưng một lỗi R8 keep rule, cache/migration/SDK bản release hoặc bug tối ưu hóa cũng có thể làm release **chậm hoặc hỏng**.

## 6. Cấu hình release-like để đo mà vẫn có thể profile

Bản phân phối chính thức có thể **không debuggable** và không cho gắn mọi công cụ debug. Để benchmark/profiling:

- Tạo một variant **release-like, non-debuggable**, bật minification/feature flags gần release và **`profileable` cho công cụ phù hợp** khi cần.
- Không đổi `debuggable=true` chỉ để Macrobenchmark có thể quan sát; làm vậy có thể khiến benchmark không còn đại diện release.
- Android cung cấp manifest `<profileable android:shell="true" />` cho các công cụ profile có quyền phù hợp trên các phiên bản hỗ trợ. Kiểm đúng yêu cầu của Macrobenchmark/Android Studio và build variant.
- Nếu bật `profileable` trong bản test, cần **ghi rõ nó khác artifact phát hành thật**. So sánh riêng với bản Play-install release khi cần.
- Không phát hành vô tình một build có flag đo, endpoint debug, logging nhạy cảm hoặc signing test.

Mục tiêu là **đại diện hành vi release** mà vẫn đủ khả năng quan sát, không trộn cả “công cụ” và “build” trong một kết luận.

## 7. Ma trận công cụ và mức ảnh hưởng có thể có

| Công cụ/chế độ | Dùng để làm gì | Nguy cơ làm sai lệch số đo |
|---|---|---|
| **Debugger + breakpoint/step** | Kiểm điều khiển từng bước/biến. | Rất cao khi dừng thread; thay timeout, ordering, ANR. |
| **CPU sampling profiler** | Tìm code path tiêu thụ CPU theo mẫu. | Có overhead lấy mẫu/xử lý dữ liệu; tùy tần suất và thiết bị. |
| **Instrumented method tracing** | Theo call tree/từng method entry/exit. | Có thể rất cao, nhất là hot path nhiều method nhỏ. |
| **System trace / Perfetto** | Phân tích scheduling, frame, binder, I/O, trace sections. | Thường hữu ích với mức overhead được kiểm soát, nhưng **không bằng 0**. |
| **Memory allocation recording** | Xem phân bổ bộ nhớ/GC. | Tăng overhead ghi allocation, có thể thay GC/timing. |
| **Heap dump** | Xem object retention, leak roots. | Có thể gây pause, tăng memory/CPU/disk, không đo latency bình thường trong khi dump. |
| **Layout Inspector/Compose inspection** | Xem hierarchy, recomposition và UI state. | Thêm quan sát, attach và có thể ảnh hưởng timing/frame. |
| **StrictMode** | Phát hiện disk/network trên thread không phù hợp. | Có overhead kiểm tra/báo vi phạm; dùng làm detector, không coi số đo là production latency. |
| **LeakCanary** | Phát hiện leak qua weak reference/heap dump. | Tăng chi phí phân tích/dump; thường bật riêng debug. |
| **Logcat/logging chi tiết** | Truy sự kiện và luồng dữ liệu. | Format chuỗi, khóa, I/O, buffer, rò PII; đặc biệt khi log mỗi item/frame. |
| **Macrobenchmark harness** | Đo startup/frame workflow từ process test ngoài app. | Bản thân harness/interaction cũng có chi phí/độ biến thiên, nhưng được thiết kế để đo có hệ thống. |
| **JankStats/frame metrics** | Thu tín hiệu jank trong app. | Có overhead thu metrics/aggregation; production telemetry phải được kiểm soát. |

**Không gán con số overhead cố định** kiểu “Profiler luôn làm chậm 30%”. Ảnh hưởng phụ thuộc công cụ, chế độ, sampling rate, app, build và phần cứng.

## 8. Debugger: phép đo sai khi có breakpoint

Giả sử WorkManager timeout ở 4 giây. Developer đặt breakpoint trong repository rồi dừng 15 giây để xem biến.

```text
T0: SyncWorker bắt đầu request R1.
T1: Debugger dừng main/worker thread ở breakpoint.
T2: Đồng hồ mạng/server/OS tiếp tục chạy theo điều kiện thực.
T3: Developer resume sau 15 giây.
T4: App gặp timeout, WorkManager retry.
```

Kết luận **sai:** “Sync trong release thường bị timeout hơn 15 giây”.

Kết luận đúng: “Debugger làm thay đổi lịch chạy. Cần tái hiện timeout trên build không dừng thread rồi so log backend/WorkManager.”

Điểm khác: debugger breakpoint có thể **che một race** vì thread bị chặn; cũng có thể **tạo race mới** khi callback tới trong lúc UI tạm dừng. Debugger phù hợp để xem trạng thái, **không** phù hợp làm đồng hồ đo latency.

## 9. Sampling profiler và method tracing khác nhau thế nào?

**CPU sampling** lấy mẫu stack theo chu kỳ để ước lượng thời gian CPU ở các call stacks. Nó thích hợp khi câu hỏi là: “CPU đang tiêu tốn ở đâu?” và có thể dùng như bước chẩn đoán ít xâm lấn hơn method tracing.

**Method tracing dạng instrumentation** ghi entry/exit nhiều method, hữu ích khi cần call order/chuyển tầng, nhưng số lần hook tăng theo số method calls.

Ví dụ một đường cuộn Compose gọi hàng chục nghìn hàm nhỏ: thêm vài thao tác tại mỗi method có thể làm tổng thời gian tăng nhiều và thay GC. Call tree thu được có thể hữu ích để **tìm nguyên nhân** nhưng thời gian tuyệt đối **không đại diện** bản release không instrument.

Quy trình:

1. Xác nhận vấn đề trên build release-like **không profiler**.
2. Chọn sampling/system trace phù hợp để khoanh phạm vi.
3. Chỉ bật method tracing khi cần call detail và giới hạn thời gian/điểm ghi.
4. Tắt tracing và đo lại cùng workload để xác nhận tối ưu hóa có hiệu lực.

## 10. Layout Inspector và Compose inspection

Jetpack Compose có nhiều nguồn làm layout/recomposition thay đổi:

- `collectAsStateWithLifecycle`/StateFlow và dữ liệu Room phát cập nhật.
- Keys trong `LazyColumn`, state holder, việc tạo object trong composition.
- UI animation, image decode, text layout, font loading.
- Tooling như Layout Inspector có thể quan sát composition/hierarchy và recomposition counts tùy phiên bản công cụ.

**Không lấy kết quả cuộn khi đang Live Edit/Inspect Compose làm số đo cuối.** Việc mở inspector, highlight nodes hoặc quan sát state có thể làm profile khác.

Dùng inspector để **tìm mẫu recomposition thừa**; sau khi sửa:

1. Chạy lại kịch bản không inspector.
2. Đo frame timing bằng Macrobenchmark/Perfetto ở release-like.
3. Kiểm tính đúng của UI sau recomposition (không đổi nội dung, không double enqueue).
4. Nếu chỉ số inspector giảm nhưng p95 scroll không đổi, **đừng tuyên bố tăng hiệu năng người dùng** chỉ dựa trên counter.

## 11. Logcat có thể là chính nguyên nhân gây jank

Code dễ gây vấn đề:

```kotlin
@Composable
fun NoteRow(note: NoteSummary) {
    // SAI: mỗi lần recomposition lại format và ghi log.
    Log.d("Notes", "Rendering note: " + note.toString())
    Text(note.title)
}
```

Nếu có 1.000 notes, mỗi lần UI invalidation có thể làm lượng log lớn. `note.toString()` còn có thể chứa nội dung nhạy cảm.

Thay bằng structured event **tại biên nghiệp vụ**:

```kotlin
interface NotesEventLogger {
    fun record(event: String, count: Int, durationMs: Long?)
}

fun onNotesLoaded(
    noteCount: Int,
    durationMs: Long,
    logger: NotesEventLogger
) {
    logger.record(
        event = "notes.list.loaded",
        count = noteCount,
        durationMs = durationMs
    )
}
```

Dù có guard mức log như `Log.isLoggable(...)`, không nên để phép tính lớn/serializer chạy trước guard. Một logger phải có schema allowlist, sampling và giới hạn volume; không in note title/body/token.

**Đo lại khi logging bật và tắt trên cùng artifact** nếu đang nghi overhead từ logger.

## 12. StrictMode: bộ phát hiện vi phạm, không phải benchmark

`StrictMode` giúp phát hiện thao tác disk/network nhầm thread hoặc một số vi phạm tài nguyên. Ví dụ cấu hình debug:

```kotlin
import android.os.StrictMode

fun enableStrictModeForDebug() {
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectDiskReads()
            .detectDiskWrites()
            .detectNetwork()
            .penaltyLog()
            .build()
    )
}
```

Đây là ví dụ, chỉ bật trong môi trường đã cho phép; không gọi tự động trên mọi build release. `penaltyLog()` có chi phí ghi log; `penaltyDeath()` có thể làm crash phục vụ debug.

Cách dùng đúng:

- Bật StrictMode để phát hiện call stack có I/O trên main thread.
- Sửa bằng repository/DAO/scheduler đúng, không chỉ tắt cảnh báo.
- Xác nhận lại frame/ANR/startup trên release-like **không bị tác động bởi StrictMode**.
- Không nghĩ “tắt StrictMode thì lỗi blocking đã được chữa” — chỉ mất tín hiệu phát hiện.

## 13. LeakCanary và heap dump: tìm leak không phải đo memory bình thường

Một memory leak từ ViewModel/Activity có thể làm app tăng RAM sau nhiều lần mở màn. LeakCanary hoặc heap dump giúp tìm retained references.

Nhưng khi Heap Dump được tạo:

- Ứng dụng có thể pause, chịu GC/CPU/I/O bổ sung.
- Thời gian dump không phải latency của thao tác Lưu khi không debug.
- Peak memory khi capture có thể khác trạng thái người dùng.
- Heap có thể chứa dữ liệu nhạy cảm; không chia sẻ raw dump tùy tiện.

Thực hành: đo **xu hướng memory và GC** trên release-like khi không chụp dump liên tục, dùng debug heap inspection để tìm root, sửa, rồi chạy lại stress cùng workload trên bản release-like.

Đừng lấy số heap từ một lần inspector rồi tuyên bố “bản production dùng đúng 200 MB” mà không kiểm memory profiler đã bật, thiết bị, lộ trình cấp phát và GC.

## 14. Perfetto/system tracing: nhìn scheduling chứ không chỉ code của app

Perfetto có thể thể hiện:

- Main thread đang thực thi công việc nào, khi nào bị block.
- RenderThread, binder, CPU scheduler và I/O.
- Các trace sections do app ghi.
- Frame timeline trên hệ thống hỗ trợ.
- Tác vụ khác cạnh tranh CPU và ảnh hưởng thermal/OS.

Khi ghi trace, chọn **thời lượng và categories đủ dùng**, không thu mọi category khối lượng lớn rồi dùng một capture không kiểm soát làm số đo chính thức. Nếu trace quá nặng, nó có thể thay đổi hành vi.

Ví dụ: nhận thấy main thread chờ Room query không có nghĩa Room “chậm vì SQL” — có thể là thread contention, cursor materialization hoặc mapping dữ liệu lên UI. Cần kết hợp query metrics, Flow, frame timing và trace context.

Nguồn học: [System tracing](https://developer.android.com/topic/performance/tracing), [Perfetto](https://perfetto.dev/docs/).

## 15. Không đồng nhất CPU time, wall time và frame deadline

| Chỉ số | Trả lời gì? | Một lỗi suy luận |
|---|---|---|
| **CPU time** | Thread tiêu tốn bao nhiêu CPU khi thực sự chạy. | Cho rằng CPU time = thời gian người dùng chờ. |
| **Wall elapsed time** | Bao lâu từ bắt đầu đến kết thúc thao tác. | Bỏ qua thời gian chờ lock/network/scheduler. |
| **Frame duration** | Thời gian xử lý các phần của một frame. | Đánh đồng mọi frame vượt 16,7 ms là người dùng thấy giật trên mọi màn. |
| **Frame deadline/overrun** | Frame có kịp deadline của hệ thống ở refresh rate cụ thể không. | Không xét RenderThread/GPU và pipeline. |
| **Startup TTID/TTFD** | First frame / fully usable theo contract. | Coi first frame placeholder là app dùng được ngay. |
| **Memory footprint/allocations** | Sức ép tài nguyên/GC. | Chỉ nhìn heap dump đang chụp rồi suy RAM bình thường. |

Ở màn 60 Hz, **khoảng thời gian giữa hai lần refresh ~16,67 ms**, ở 120 Hz ~8,33 ms. Đây là trực giác về frame budget, **không** đồng nghĩa “mọi hàm trong app phải chạy dưới đúng con số đó”, vì pipeline frame, scheduling, RenderThread/GPU và deadline được tính theo hệ thống.

## 16. Macrobenchmark, Microbenchmark và Android vitals

| Công cụ | Dùng khi | Phạm vi |
|---|---|---|
| **Jetpack Macrobenchmark** | Đo startup, cuộn, điều hướng, animation như người dùng. | Tương tác app từ process test bên ngoài, build mục tiêu release-like. |
| **Jetpack Microbenchmark** | So sánh một hàm nhỏ: parsing, mapping, thuật toán hot path. | Code path hẹp trong môi trường benchmark, không đại diện mọi UI/Room workflow. |
| **Perfetto/System Trace** | Tìm chỗ chờ/lock/callback/thread và frame. | Chẩn đoán timeline, overhead tùy cấu hình capture. |
| **JankStats** | Thu thông tin jank trong quá trình sử dụng. | Theo dõi frame signal, có thể gắn UI state metadata an toàn. |
| **Android vitals** | Quan sát crash/ANR và chất lượng ứng dụng đã phân phối qua Play. | Real-world telemetry tổng hợp, không thay thế case có thể tái hiện bằng lab. |

Khi câu hỏi là “Cuộn 1.000 notes có mượt trong build release không?”, **Macrobenchmark trên thiết bị thật** là lựa chọn hữu ích hơn chạy một hàm mapper 1.000 lần trong Microbenchmark rồi suy ra UX.

Khi câu hỏi là “Mapping một row Room thành UI model có cấp phát dư không?”, Microbenchmark có thể giúp khoanh tác động, nhưng sau tối ưu vẫn cần đo luồng danh sách thật.

## 17. “Release-like” không đồng nghĩa AAB đang chạy trên máy người dùng

Một bản thử build từ source có thể khác bản Play vì:

- Signing/packaging hoặc ABI splits.
- R8/resource shrink/feature flags khác.
- Cách cài qua ADB khác quá trình cài/optimize qua Play.
- Baseline Profile có/không được đóng gói hoặc cài/áp dụng như kỳ vọng.
- Tệp dữ liệu và trạng thái ART compilation khác.
- Backend/staging vs production, tải mạng khác.

Bởi vậy có **hai tầng xác nhận**:

1. **Benchmark control**: release-like/profileable, đủ công cụ và môi trường để lặp phép đo.
2. **Release validation**: cùng artifact/commit/config gần nhất với AAB sẽ phát, cài từ kênh thử nghiệm hợp lệ và kiểm smoke/perf đại diện; sau phát hành theo dõi telemetry thực.

Không ghi “Đã chứng minh AAB production đạt p95 800 ms” nếu số đo chỉ chạy trên debug APK và emulator.

## 18. Startup: cold, warm, hot phải được nói rõ

- **Cold start:** process app chưa tồn tại, hệ thống cần tạo process và Activity rồi hiển thị lần đầu.
- **Warm start:** process có thể còn, nhưng Activity cần khởi tạo lại theo trạng thái cụ thể.
- **Hot start:** process và Activity còn trong bộ nhớ, app quay về foreground.

Ba chế độ chịu ảnh hưởng khác nhau từ initialization, Room, Hilt/DI, UI Compose, cache và ART. **Không gom** dữ liệu cold, warm, hot vào một biểu đồ rồi báo trung bình “thời gian mở app”.

Với màn danh sách ghi chú, phải xác định **điều gì là “app đã sẵn sàng”**:

- TTID: first frame đã vẽ.
- TTFD: app đã gọi cơ chế `reportFullyDrawn` tại mốc nội dung quan trọng thực sự sẵn sàng.
- Nếu chỉ render splash/loading rồi gọi fully drawn, chỉ số TTFD đẹp nhưng **không phản ánh khi người dùng đọc được note**.
- Với offline-first, có thể coi danh sách local Room dùng được là fully drawn, **không bắt buộc chờ server sync** nếu UX contract như vậy.

## 19. Cuộn Compose: kiểm toàn bộ đường render

Một đường gây jank:

```text
Finger scroll
  -> LazyColumn layout/composition
  -> collect StateFlow / mapping Room rows
  -> text layout / image decode
  -> main thread + RenderThread + GPU
  -> frame deadline
```

Không kết luận “LazyColumn chậm” chỉ vì Layout Inspector báo nhiều recompositions. Cần:

1. Cùng dataset 1.000 notes, cùng độ dài title/body và trạng thái image.
2. Có `key` ổn định và không dựng model quá nặng trong composition.
3. Kiểm `Flow` emissions không bất ngờ sau mỗi frame.
4. Đo FrameTiming/Jank qua Macrobenchmark trên release-like.
5. Khi thấy jank, capture Perfetto có giới hạn và xem main thread, RenderThread, binder/I/O.
6. Sửa rồi đo lại **không inspector**, cùng workload và build identity.

Nếu scroll mượt khi Room không sync nhưng giật khi WorkManager chạy, cần kiểm CPU/DB locks/flow invalidation/cạnh tranh tài nguyên, không chỉ đổ lỗi UI.

## 20. Room/WorkManager và background load có thể làm kết quả thay đổi

Ứng dụng sổ tay có một outbox có 100 command pending. Khi mạng trở lại, Worker gửi batch, Room thay đổi trạng thái liên tục và UI có thể thu lại Flow.

Đo riêng:

- **Foreground idle**: Room đã seed, Worker không chạy.
- **Foreground + background sync**: Worker chạy có kiểm soát, data/command count cố định.
- **Offline pending**: Worker chờ network constraint, UI vẫn dùng local notes.
- **Reconnect + retry**: một attempt timeout rồi server ACK, test deterministic.

**Không so số đo khác nhau chỉ vì một lần có Worker hoạt động còn lần kia không.** Nếu mục tiêu là trải nghiệm thực khi sync nền, đo **cả hai điều kiện**, nhưng ghi rõ workload và đừng loại bỏ điều kiện xấu chỉ để kết quả đẹp.

Các WorkManager constraints không cam kết chạy “ngay trong N mili giây”, nên không dùng thời gian chờ scheduler không kiểm soát làm phép đo latency riêng của một hàm SQL.

## 21. Baseline Profiles và trạng thái ART compilation

Android Runtime có thể chạy mã với các mức độ biên dịch/tối ưu khác nhau. Khi đo startup hoặc scroll, **trạng thái biên dịch là một biến kiểm soát**, không phải chi tiết phụ.

Một số điểm cần ghi:

- **Baseline Profile** mô tả các code paths quan trọng để ART có thể ưu tiên biên dịch phù hợp khi cài/chạy app. Nó có thể giúp startup và jank nhưng **không cam kết** một hệ số tăng tốc cố định.
- **Startup Profile** hỗ trợ tối ưu bố trí mã trong quá trình build, có mục đích khác Baseline Profile; phụ thuộc công cụ/plugin và phiên bản.
- Một bản cài mới, một bản đã dùng nhiều ngày và một bản được benchmark sau khi biên dịch đầy đủ có thể khác nhau.
- Trong Macrobenchmark, `CompilationMode` và trạng thái profile phải được **khai báo trong test**; đo với full compilation rồi tuyên bố đó là cold-install của mọi user là không đúng.
- Nếu so build cũ/mới, bảo đảm cùng profile generation/version, ART mode tương đương hoặc nêu rõ đây là một yếu tố chủ ý đang đo.

Ví dụ hai giả thuyết khác nhau:

**Giả thuyết A:** app chậm vì không có Baseline Profile hiệu quả → so cùng build/điều kiện với compilation/profile modes kiểm soát, sau đó xác nhận đường cài thực.

**Giả thuyết B:** app chậm vì Room query nằm trên main thread → bật Perfetto/StrictMode để phát hiện; Baseline Profile không thay thế việc sửa kiến trúc blocking I/O.

Nguồn: [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview), [Macrobenchmark compilation modes](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).

## 22. Thermal throttling, pin và tải nền làm số liệu trôi

Một điện thoại sau 15 phút benchmark liên tục có thể nóng và giảm xung CPU/GPU. Khi đó những lần chạy cuối **có thể chậm hơn không vì code thay đổi**.

Biện pháp:

1. Ghi model/SoC, Android build/API, refresh rate, battery/charging state và thermal state nếu có dữ liệu đáng tin.
2. Dùng cùng thiết bị và phiên bản OS cho phép đo so sánh chính.
3. Cho máy nghỉ/ổn định giữa các chuỗi đo khi nhiệt thay đổi; không ép máy quá tải để lấy số đo.
4. Tránh chạy download, backup, Play update hoặc background workload ngoài kịch bản.
5. Luân phiên thứ tự cấu hình A/B theo kế hoạch để hiệu ứng nóng máy không luôn bất lợi cho B.
6. Với phép đo pin/năng lượng, chính công cụ đo và chế độ nguồn có thể ảnh hưởng; phải thiết kế quy trình riêng, không suy năng lượng từ một chỉ số CPU đơn lẻ.
7. Không thay đổi refresh rate, brightness, power saver hoặc tốc độ mạng giữa các phép đo trừ khi đó là biến cần nghiên cứu.

**Emulator hữu ích cho kiểm chức năng, không phải đại diện bắt buộc cho hiệu năng thiết bị thật**. CPU/GPU của máy host, virtualized I/O và load máy tính có thể quyết định độ trễ của emulator.

## 23. Định nghĩa workload đo được cho ứng dụng Sổ Tay

Một kịch bản mẫu, không dùng dữ liệu người dùng thật:

```text
Workload: OpenNotesList1000
Account: synthetic A
Room seed: 1.000 notes
Titles: dài 20–100 ký tự; tiếng Việt có dấu
Bodies: 0–4 KB; tỷ lệ rỗng cố định
Outbox: 0 command khi đo scroll idle
Images: không có, hoặc có một tỷ lệ cố định đã seed
Network: offline trong kịch bản scroll idle
App state: force-stop/clear app process theo startup test,
           nhưng KHÔNG clear dữ liệu Room nếu phép đo cần seed
Action: mở danh sách, scroll 5 lần theo cùng quãng đường/tốc độ
Measure: startup TTID hoặc frame timing trong khoảng đã xác định
```

Cần tách ít nhất ba workload:

| Workload | Tình huống | Nên đo |
|---|---|---|
| **W1 – Cold start** | App chưa có process, Room seed sẵn. | TTID, TTFD theo định nghĩa UI ready. |
| **W2 – Scroll idle** | Danh sách đã load, không có Worker đang sync. | Frame timing/jank, p95/p99 frame overrun. |
| **W3 – Scroll while syncing** | WorkManager/Room outbox có 100 commands, fake server trả có kiểm soát. | Frame timing + sync latency, contention, GC. |

Không dùng số đo W2 làm bảo đảm UX cho W3. Cũng không trộn W1 cold start với hot start sau khi toàn bộ note đã có trong memory cache.

## 24. Thiết kế thí nghiệm: đổi một yếu tố trong mỗi phép so cặp

Muốn biết **công cụ đo có làm chậm không**, hãy giữ **cùng artifact** rồi đo:

```text
A = release-like profileable, cùng seed/cùng thiết bị, NO capture
B = release-like profileable, cùng seed/cùng thiết bị, WITH capture

Overhead gần đúng theo metric đã chọn:
  (B - A) / A × 100%
```

Muốn biết **debug build khác release-like ra sao**, đo:

```text
C = debug build, không profiler
D = release-like build, không profiler

D vs C đo tổng khác biệt build/runtime/features.
Không thể suy toàn bộ chênh lệch là chi phí debugger.
```

Muốn biết **tác động của profiler trong debug**, đo riêng:

```text
E = debug build, no profiler
F = cùng debug artifact, sampling profiler enabled

F vs E: ước lượng perturbation do profiler trong điều kiện đó.
```

Các so sánh có ý nghĩa nhất nằm **trong cùng cặp**. Một bảng lấy debug+profiler ở điện thoại cũ so release trên điện thoại mới sẽ có quá nhiều biến gây nhiễu.

## 25. Thiết kế đối chứng ABBA hoặc luân phiên ngẫu nhiên

Nếu chạy 30 lượt A rồi 30 lượt B, B có thể luôn bị nóng máy hơn. Một kế hoạch tốt hơn:

```text
Block 1: A A B B
Block 2: B B A A
Block 3: A B B A
...
Mỗi lượt:
  reset workload đúng mức
  ghi thermal, compilation state, build hash
  đo cùng thao tác
```

Điều kiện:

- Với startup `COLD`, process app phải ở trạng thái đúng trước mỗi lượt; không xóa database seed vô tình.
- Với cuộn UI, phải trở lại cùng vị trí/dữ liệu trước khi bắt đầu.
- Nếu bật/tắt profiler làm thay đổi process hoặc device state, ghi lại và xử lý washout/khởi tạo lại hợp lý.
- Không thay đổi cấu hình không liên quan giữa A và B.
- Nếu test run phát sinh thermal throttling/call/notification, đánh dấu outlier theo **quy tắc loại mẫu được định trước**, không xóa kết quả chậm tùy tiện.

Với thiết bị rất biến thiên, nhiều nhóm chạy **nhiều đợt/thiết bị** rồi báo rõ từng nhóm; không chỉ trung bình tất cả.

## 26. Bảng dữ liệu minh họa: chi phí profiler vs chênh lệch build

Giả sử trên **cùng thiết bị thật** và dataset 1.000 notes, mỗi cấu hình đo **30 cold starts**. Số liệu dưới đây **hoàn toàn giả định để học cách suy luận**, không phải benchmark Android thực.

| Cấu hình | Build | Công cụ | Median TTID | p95 TTID |
|---|---|---|---:|---:|
| **A** | Debug | Không profiler | 1.550 ms | 1.760 ms |
| **B** | **Chính debug artifact A** | Sampling profiler | 1.930 ms | 2.140 ms |
| **C** | Release-like, profileable | Không capture | 790 ms | 870 ms |
| **D** | **Chính release-like artifact C** | Sampling/capture tương thích | 875 ms | 970 ms |

**Tính trên median:**

```text
Chi phí công cụ ở debug, B so A:
  (1.930 - 1.550) / 1.550 × 100%
  = 24,52%

Chi phí công cụ ở release-like, D so C:
  (875 - 790) / 790 × 100%
  = 10,76%

Khác biệt debug-no-tool so release-like-no-tool, C so A:
  (790 - 1.550) / 1.550 × 100%
  = -49,03%
```

**Diễn giải đúng:**

- Trong cấu hình và phép đo giả định này, profiler **có thể** làm tăng median của debug khoảng 24,5%.
- Trên release-like, profiler/capture có thể làm tăng median khoảng 10,8%.
- Release-like không profiler thấp hơn debug không profiler khoảng 49,0%; **không có cơ sở nói 49,0% đó là “chi phí Android Studio profiler”** vì cả hai cấu hình đều không profiler.
- Hai con số overhead **không phải hằng số áp cho ứng dụng khác**; mode profiler, debuggable/profileable, build và workloads đều ảnh hưởng.

**Không suy “tăng 24,52% có ý nghĩa thống kê”** chỉ từ hai số median. Phải xem phân phối mẫu, độ biến thiên, cặp đo và khoảng tin cậy/kiểm định phù hợp.

## 27. Chọn p50, p95, p99 và hiểu giới hạn mẫu

Giả sử có 30 thời gian cold start đã sắp tăng dần:

```text
x1 ≤ x2 ≤ ... ≤ x30
```

Theo một phương pháp **nearest-rank** minh họa:

```text
p50: vị trí ceil(0,50 × 30) = 15
p95: vị trí ceil(0,95 × 30) = 29
p99: vị trí ceil(0,99 × 30) = 30
```

Các công cụ thống kê có thể dùng **định nghĩa phân vị/nội suy khác**; đừng so p95 của hai tool như thể cùng công thức khi chưa kiểm.

Với 30 lượt, **p99 thực chất sát giá trị tối đa của mẫu**, không ổn định để nói chắc về tail latency người dùng. Muốn đánh giá tail ở production phải có số lượt và tệp người dùng lớn hơn, kèm phân vùng thiết bị/phiên bản phù hợp.

**Một phép thử không đủ** để xác nhận regression có ý nghĩa. Median giúp giảm tác động outlier nhưng không loại bỏ nhu cầu kiểm nhiệt, compilation mode và biến thiên thiết bị.

## 28. Metric cần đo và mục đích riêng

| Metric | Ý nghĩa | Điều kiện ghi rõ |
|---|---|---|
| `timeToInitialDisplayMs` | Từ launch đến first frame theo hệ thống/benchmark. | Cold/warm/hot, build, OS. |
| `timeToFullDisplayMs` | Từ launch đến app báo fully drawn. | Chính sách lúc note list usable, cách gọi reportFullyDrawn. |
| `frameDurationCpuMs` | CPU thời gian cho công việc frame theo metric/tool. | Refresh rate và platform support. |
| `frameOverrunMs` | Phần vượt deadline theo frame timing khi có metric tương ứng. | Có thể âm nếu kịp sớm; không tương đương duration CPU. |
| `jankCount` hoặc tỷ lệ | Frame không đạt tiêu chí deadline. | Cách detector định nghĩa jank và sampling. |
| `roomQueryDurationMs` | Thời gian thực thi truy vấn/đọc dữ liệu theo bối cảnh. | Query, row count, cache, dispatcher. |
| `gcPauseMs` / allocation rate | Sức ép cấp phát/GC. | Cách công cụ ghi, instrumentation overhead. |
| `syncCommandLatencyMs` | Từ nhận command đến ACK theo ranh giới đã định. | Có gồm scheduler wait/backoff/network không? |
| `ANR/crash rate` | Sự cố thực khi vận hành. | Số người dùng, thiết bị, thời gian quan sát. |

**Định nghĩa mốc rất quan trọng.** “Sync 500 ms” có thể là HTTP roundtrip, một Worker execution hoặc tổng thời gian chờ offline 30 phút. Ba giá trị không thể đặt chung một cột không chú thích.

## 29. Macrobenchmark: ví dụ đo cold startup

Một instrumentation test nằm trong **benchmark module riêng**, đo ứng dụng mục tiêu đã được cài với variant phù hợp:

```kotlin
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesStartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStart() = benchmarkRule.measureRepeated(
        packageName = "com.example.notes",
        metrics = listOf(StartupTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.COLD,
        setupBlock = {
            pressHome()
        },
        measureBlock = {
            startActivityAndWait()
        }
    )
}
```

Cần chuẩn bị đúng `androidx.benchmark:benchmark-macro-junit4`, runner, benchmark build variant, `profileable`/non-debuggable target và cách cài app dưới phiên bản thư viện tương ứng. `com.example.notes` chỉ là package minh họa; không phải một app có thật.

**Hạn chế:**

- 10 iterations chỉ để minh họa API; số lượt có thể cần nhiều hơn để đánh giá tail latency.
- `StartupTimingMetric` và khả năng nhận TTFD phụ thuộc app/platform/instrumentation; kiểm output thực.
- Dùng `StartupMode.COLD` không bảo đảm data/cache/ART compilation đều “mới cài” — đó là các biến khác.
- Macrobenchmark chỉ tự động hóa phép đo; **không biến bản debug thành release-like**.

## 30. Macrobenchmark: đo frame khi cuộn danh sách

Ví dụ thứ hai dùng `FrameTimingMetric`. Swipe dựa trên kích thước màn chỉ để minh họa; trong thực tế nên định vị danh sách qua UiAutomator và chờ state ổn định trước khi đo.

```kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotesScrollBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun scrollNotes() = benchmarkRule.measureRepeated(
        packageName = "com.example.notes",
        metrics = listOf(FrameTimingMetric()),
        iterations = 10,
        setupBlock = {
            startActivityAndWait()
            // Ở test thật cần chờ Room list 1.000 rows ready,
            // về top và đảm bảo Worker ở đúng trạng thái.
        },
        measureBlock = {
            val width = device.displayWidth
            val height = device.displayHeight
            device.swipe(
                width / 2,
                height * 3 / 4,
                width / 2,
                height / 4,
                25
            )
        }
    )
}
```

**Hạn chế của ví dụ:** swipe theo tọa độ có thể đụng keyboard/nút khác trên màn nhỏ; làm test flake. App thật nên có điểm neo UIAutomation ổn định, seed được, screenshot kiểm vị trí và chế độ scroll xác định.

Đừng trộn trạng thái cuộn từ top với giữa danh sách. Nếu màn có animation/skeleton, test phải kiểm readiness trước khi bắt đầu đo.

## 31. Dùng trace section để biết đang chờ ở đâu

Đối với **đoạn mã đồng bộ ngắn**:

```kotlin
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Trace

fun decodeThumbnail(bytes: ByteArray): Bitmap? {
    Trace.beginSection("notes_thumbnail_decode")
    return try {
        BitmapFactory.decodeByteArray(
            bytes, 0, bytes.size
        )
    } finally {
        Trace.endSection()
    }
}
```

Điều quan trọng:

- Đặt tên section ổn định, ngắn, **không chứa note title/account/token**.
- `beginSection`/`endSection` phải được đóng/mở đúng, bảo đảm cùng ngữ nghĩa thread mà API yêu cầu.
- **Không bọc một hàm `suspend` có thể resume ở thread khác** bằng trace section đồng bộ như trên; dùng async trace/span API phù hợp với task/operation.
- Không tạo trace section cho từng recomposition/item nếu volume quá cao.
- Trace giúp khoanh bottleneck; **đo final lại không tracing** để tách chi phí instrumentation.

Nếu cần trace toàn bộ từ ViewModel đến Worker/backend, dùng correlation ID/command ID để liên kết, không mở một synchronous section xuyên thời gian offline.

## 32. Baseline Profiles nên được báo riêng trong bảng benchmark

Một bảng đo tốt có cột:

```text
buildSha
artifactSha256
deviceModel
apiLevel
screenRefreshHz
startupMode
compilationMode
baselineProfilePresent
profileAppliedState (nếu biết)
toolCaptureMode
workloadId
datasetSeed
workerState
durationMs
runIndex
thermalState
```

Khi so “có profile” và “không profile”, ghi đây là **một thí nghiệm tối ưu hóa ART**, không gọi nó là chi phí debugger. Khi so công cụ on/off, giữ trạng thái profile giống nhau.

Nếu một đợt đo A được cài sạch, đợt B đã được ART optimize sau nhiều lượt sử dụng, số B tốt hơn có thể do compilation state, không phải do bản code mới.

## 33. Phân tích Trace không được thay thế kiểm trạng thái thực

Một trace có thể cho thấy:

```text
UI thread: 18 ms xử lý layout
RenderThread: 4 ms
DB thread: 35 ms query
HTTP: 150 ms
```

**Không cộng máy móc 18+4+35+150 = 207 ms latency cuộn**: nhiều bước có thể chạy **song song** hoặc thuộc các sự kiện khác; HTTP có thể không nằm trên critical path của frame.

Cần truy **dependency chain**:

1. Event người dùng nào bắt đầu phép đo?
2. Span nào nằm trên đường bắt buộc trước khi render?
3. Main thread có chờ DB hay chỉ nhận StateFlow sau đó?
4. RenderThread/GPU có chậm dù main thread đã kết thúc?
5. GC/thermal/scheduling có xảy ra trong đoạn quan tâm?
6. Giao diện đã thực sự hiển thị content hay vẫn là placeholder?

Chẩn đoán tốt theo **critical path**, không chỉ bảng tổng thời gian method.

## 34. Vì sao heap dump không cho biết memory “bình thường”?

Giả sử developer bật allocation recording trong 20 phút, sau đó chụp heap dump và thấy 300 MB. Không thể khẳng định bản release chạy thường xuyên luôn dùng 300 MB, vì:

- Instrumentation/capture có thể làm tăng overhead và giữ metadata.
- Heap dump xảy ra ở trạng thái cụ thể, GC timing khác.
- Bộ nhớ hệ thống cho app còn gồm native/GPU/other allocations, không chỉ Java heap.
- Room caches, Compose state, image caches và OS memory pressure khác nhau.
- Leak root có thể thật, nhưng cần tái hiện với cách đo ít xâm lấn hơn.

Để phân tích leak: dùng debug tool để tìm object bị giữ sau Activity destroy, sửa references, rồi stress test lifecycle trên release-like với lượng thao tác xác định và theo dõi memory/GC/OOM.

## 35. Đo hiệu năng network khác với đo thời gian WorkManager chờ

Một command R1 có thể:

```text
12:00:00 Room commit R1.
12:08:00 Thiết bị online.
12:09:10 WorkManager bắt đầu chạy.
12:09:10 HTTP gửi R1.
12:09:11 Backend ACK R1.
```

Từ Room commit tới ACK: **9 phút 11 giây**.
HTTP roundtrip: khoảng **1 giây**.
Worker scheduling wait sau khi online: khoảng **70 giây**.

Cả ba là metric hợp lệ, nhưng mô tả **khác nhau**.

Nếu muốn đo “HTTP performance của backend”, không đổ 9 phút offline vào latency server. Nếu muốn đo **time-to-sync từ góc nhìn người dùng**, cần tính cả offline/scheduler, đồng thời tách các nguyên nhân để không tối ưu nhầm.

Khi gắn debugger, Worker có thể bị ngừng/chạy lệch; không dùng một lần debug WorkManager làm đo SLA background production.

## 36. Kiểm chứng rằng công cụ có tạo observer effect

Một protocol để ước lượng:

1. Dùng **cùng release-like profileable APK**, version/build hash không đổi.
2. Seed cùng 1.000 ghi chú, Worker state giống nhau.
3. Đo 20–30 lượt **không capture**, ghi raw metrics.
4. Đo 20–30 lượt **có Perfetto/sampling capture**, ghi metrics và capture settings.
5. Xen kẽ thứ tự khi có thể, kiểm nhiệt, reset state.
6. Tính median/p95 và chênh lệch tương đối theo cặp.
7. Nếu khác biệt lớn hơn noise, ghi **ước lượng overhead riêng cho tool/capture config này**.
8. Tắt capture và đo lại một lượt xác nhận vấn đề trên bản gần release.

**Đừng dùng một con số overhead từ máy cao cấp để “trừ” trực tiếp khỏi số người dùng có máy thấp.** Overhead có thể không tuyến tính và tương tác với CPU/GC/scheduling.

## 37. Thứ tự ưu tiên khi thấy perf regression

Một lộ trình chẩn đoán:

```mermaid
flowchart TD
    A["Báo cáo app chậm"] --> B{"Có đo release-like không công cụ?"}
    B -->|Chưa| C["Chạy Macrobenchmark cùng workload"]
    B -->|Có| D{"Regression so baseline có lặp được?"}
    C --> D
    D -->|Không| E["Kiểm môi trường, thermal, profiles, sample"]
    D -->|Có| F["Chọn trace/profiler phù hợp"]
    F --> G["Tìm critical path hoặc resource contention"]
    G --> H["Sửa tối thiểu, bổ sung regression test"]
    H --> I["Đo lại cùng release-like không công cụ"]
    I --> J{"Đạt ngưỡng đã duyệt?"}
    J -->|Không| F
    J -->|Có| K["Smoke AAB test track + theo dõi beta"]
```

Cách này tránh tối ưu một stack chỉ chậm trong debugger nhưng không có ảnh hưởng đáng kể ở release.

## 38. Kịch bản debug-only slowdown: xử lý thế nào?

Ví dụ debug + Layout Inspector scroll giật, release-like không inspector đạt ngưỡng:

- **Không chặn phát hành** chỉ dựa trên số debug nếu không có bằng chứng release bị ảnh hưởng.
- Ghi “triệu chứng chỉ thấy khi instrumented” và phạm vi kiểm thử.
- Nếu developer productivity bị giảm, có thể tối ưu/debug tooling riêng, nhưng không gắn nhãn production regression.
- Tiếp tục chạy smoke trên thiết bị và monitor sau beta; không tuyên bố tuyệt đối không có vấn đề trên thiết bị khác.

Ngược lại, nếu debug bị chậm và release-like cũng bị jank, tracing là công cụ giúp tìm nguyên nhân, nhưng phép đo final vẫn phải không instrument.

## 39. Kịch bản release-only slowdown: đừng đổ lỗi cho công cụ

Một số lỗi chỉ xảy ra trên release:

- R8 giữ/loại mã sai dẫn đến fallback path hoặc crash.
- Profile/artifacts không đóng gói/áp dụng đúng.
- SDK chỉ được khởi tạo khi release feature flag bật.
- Logging/error reporting production thêm tải.
- Obfuscation hoặc reflection path khác, cache bị invalidation.
- Remote config/backend production gây request khác.

Nếu release-like chậm nhưng debug nhanh, **cần test variant difference**, không chỉ gỡ profiler.

Test phải ghi build flags, artifact hash và environment. Với lỗi R8, thêm rules **có mục đích** và regression test bản minified; không tắt tối ưu hóa toàn bộ dự án một cách mù quáng.

## 40. Kịch bản có race/ANR chỉ xuất hiện khi profiler bật

Giả sử hai coroutine cập nhật trạng thái “Đã lưu” và “Đã đồng bộ”. Khi bật method tracing:

- Main thread đi chậm, một response từ Worker có thể đến vào thời điểm khác.
- Timeout có thể thay đổi.
- Flow emission có thể bị conflation khác thứ tự quan sát.
- Một race có thể **ẩn** hoặc **dễ tái hiện hơn**.

Quy tắc:

1. Không dùng sự hiện diện của profiler làm bằng chứng cuối về tần suất race trong release.
2. Dù race chỉ xảy ra khi profiling, **vẫn điều tra nếu nó phá bất biến** (mất dữ liệu, rò tài khoản, ghi sai owner). Chậm do tooling không miễn trừ bug về an toàn dữ liệu.
3. Viết deterministic test có barrier/test dispatcher/Room transaction assertions.
4. Tách kiểm đúng dữ liệu khỏi performance benchmark; **correctness phải đúng dù scheduling khác nhau**.
5. Không thêm `Thread.sleep` hoặc “đợi 200ms” để che race.

Đây là điểm quan trọng: công cụ debug làm thay đổi tốc độ chạy, nhưng **các bất biến về dữ liệu và tài khoản phải luôn đúng**.

## 41. Sau khi phát hành: số liệu người dùng thực bổ sung điều gì?

Lab benchmark trả lời: “Trên thiết bị M, workload W, artifact X, kết quả thế nào khi điều kiện được kiểm soát?”. Sau beta/Play rollout, dữ liệu vận hành trả lời thêm: “Tệp người dùng thực trên các thiết bị/Android khác nhau trải nghiệm ra sao?”.

Các kênh thường dùng:

- **Android vitals:** crash, ANR, startup/rendering và các chỉ số có sẵn theo hỗ trợ của nền tảng và Play Console; tham khảo phiên bản Play hiện hành khi phân tích.
- **In-app telemetry được cho phép:** thời gian mở màn/danh sách usable, sync backlog, pending age, lỗi theo feature/OS/bucket thiết bị.
- **QA/tester reports:** màn nào giật, thao tác nào bị block, thiết bị/phiên bản, kịch bản tái hiện.
- **Backend metrics:** response time, server error rates, tốc độ xử lý outbox và idempotency retries.

**Không dùng raw note content, token hay email thật làm dimension** để truy vết hiệu năng. Với dữ liệu người dùng, áp dụng chính sách bảo vệ dữ liệu, quyền truy cập, retention và cấu hình SDK phù hợp.

**Không suy “lab PASS nghĩa production chắc chắn PASS”**. Lab kiểm nghiệm có kiểm soát và bắt regression sớm; beta/vitals cung cấp độ phủ các thiết bị và hành vi thật, nhưng thường là dữ liệu tổng hợp, không thay thế khả năng tái hiện deterministic.

## 42. Chốt ngưỡng hiệu năng nội bộ, không bịa tiêu chuẩn Google Play

Một release gate **ví dụ do nhóm tự đặt** cho Sổ Tay Beta 0.9.0:

| Hạng mục | Phạm vi đo đã định | Ngưỡng minh họa cần được phê duyệt |
|---|---|---|
| Cold TTID | Device M, release-like no capture, 1.000 notes, ≥30 lượt. | p95 ≤ **950 ms**. |
| Scroll idle | Device M, W2, 60 Hz, FrameTimingMetric. | p95 frame overrun không vượt ngưỡng nhóm đã đo baseline; không có jank/block lặp gây mất tương tác. |
| Scroll while sync | Device M, W3, 100 outbox commands. | p95 không thoái lui quá **10% so baseline đã duyệt** trong điều kiện tương đương. |
| Room save | 10 KB note, SQLite/Room test + device timing. | p95 commit ≤ **300 ms** trong điều kiện chuẩn. |
| Crash/ANR | Smoke + stress trên device matrix. | Không có crash/ANR tái hiện trên luồng cốt lõi. |
| Privacy | Log/trace capture success/error. | Không có note text, token hoặc account ID thật trong telemetry. |

**Tất cả các số 950 ms, 10%, 300 ms đều chỉ để minh họa**, không phải điều kiện bắt buộc của Google Play/Android. Nhóm phải xác nhận baseline, tệp người dùng, thiết bị, metric definition và số mẫu rồi mới biến thành gate.

Từ bảng giả định mục 26:

- C: release-like không capture có p95 TTID **870 ms** → đạt ngưỡng ví dụ 950 ms.
- D: cùng artifact nhưng đang capture có p95 **970 ms** → **không** dùng giá trị này để tuyên bố bản phát hành không đạt gate không-instrumented. Đây là tín hiệu cần kiểm observer effect.
- A/B debug không dùng để đánh giá gate release.
- Khi chạy bản AAB cuối, phải xác minh đủ tính đại diện của biến thể/cách cài và ghi chênh lệch có thể có.

## 43. Một lần regression investigation đầy đủ

Giả sử nhóm thay hàm mapping Room rows trong repository và p95 scroll tăng so baseline.

**Bước 1 — Tái hiện đúng phạm vi.** Chạy Macrobenchmark W2 trên release-like không capture, same device/artifact conditions; ghi lại p95/frameCount/sample.

**Bước 2 — Chặn kết luận sớm.** Kiểm lại Room seed, count, ART mode, sync worker state, nhiệt, refresh rate, animations, test gestures.

**Bước 3 — So với baseline hợp lệ.** Baseline phải là cùng workload/device/compilation profile. Một baseline debug tuần trước không so trực tiếp với release-like hôm nay.

**Bước 4 — Dùng Perfetto/CPU sampling khoanh nguyên nhân.** Nếu main thread busy khi mapping, tìm code path. Nếu RenderThread/GPU bottleneck, hướng sửa khác.

**Bước 5 — Sửa và bổ sung regression test.** Ví dụ bỏ transform nặng khỏi composition, dùng `distinctUntilChanged` phù hợp hoặc giảm emissions từ Room. Không thay kiến trúc chỉ vì một con số.

**Bước 6 — Tắt công cụ và đo lại.** Cùng seed, build/conditions, lặp đủ lượt; xác nhận p95 cải thiện.

**Bước 7 — Smoke release artifact.** Test kênh Play/thiết bị đại diện, không đưa debug inspector vào số cuối.

**Bước 8 — Theo dõi beta.** Nếu chỉ thiết bị RAM thấp có regression, chia device class thay vì trung bình tất cả user.

Kết luận nên ghi “p95 W2 trên device M giảm từ X xuống Y, N lượt, điều kiện Z” thay vì “ứng dụng nhanh hơn 50% cho mọi người dùng”.

## 44. Mẫu báo cáo phép đo có khả năng tái lập

```yaml
measurement:
  id: "PERF-SOTAY-W2-021"
  scenario: "OpenNotesList1000 / scroll idle"
  releaseCandidate: "Beta 0.9.0"  # Tên ví dụ
  packageName: "com.example.notes"
  commitSha: "<sha>"
  artifactSha256: "<artifact-sha256>"
  buildVariant: "releaseLikeProfileable"
  debuggable: false
  minifyEnabled: true
  profiler: "OFF"
  tracing: "OFF"
  baselineProfileState: "<recorded-state>"
  compilationMode: "<benchmark-mode>"
  device: "<model-and-software-build>"
  apiLevel: "<api>"
  refreshRateHz: 60
  thermalPolicy: "stable-before-run"
  network: "offline"
  outboxCommands: 0
  noteCount: 1000
  iterations: 30
  metric: "TTID p95 ms"
  percentileDefinition: "nearest-rank"
  value: 870   # Chỉ số giả định từ mục 26
  budget: 950  # Ngưỡng nội bộ giả định
  evidence: "<benchmark-output-id>"
  decision: "PASS_IN_THIS_CONTROLLED_SCENARIO"
```

Đây là **mẫu record minh họa trong bài học**, không phải YAML cần tạo thêm trong workspace. `value=870` chỉ lấy từ ví dụ giả định, **không phải kết quả đo thực tế của ứng dụng người dùng**.

Với một phép so tool overhead, ghi cả **cặp A/B**, thứ tự chạy, capture settings và confidence/variance thay vì chỉ một hàng số.

## 45. Ma trận kiểm thử: tách tool overhead khỏi hiệu năng release

| ID | Tình huống | Kỳ vọng kiểm chứng |
|---|---|---|
| **P01** | Debug không profiler | Có baseline debug rõ workload/build. |
| **P02** | **Cùng debug artifact** với CPU sampling | Đo chênh tool B–A, không gán cho release. |
| **P03** | Release-like không capture | Tạo baseline chính của người dùng. |
| **P04** | **Cùng release-like artifact** có capture | Ước lượng observer effect riêng cho tool. |
| **P05** | Debug có breakpoint dừng 15 giây | Không dùng thời gian này làm latency production. |
| **P06** | Method tracing hot path | Ghi mức perturbation và kiểm lại không tracing. |
| **P07** | Heap dump trong lúc mở màn | Không dùng pause/peak này làm startup benchmark. |
| **P08** | Layout Inspector bật khi cuộn | Dùng để tìm recomposition, sau đó đo lại không inspector. |
| **P09** | Log mỗi item Compose | Đo logging overhead và sửa rò data. |
| **P10** | StrictMode phát hiện disk read main thread | Sửa call path rồi benchmark lại release-like. |
| **P11** | LeakCanary tìm retained Activity | Test leak riêng, không coi dump time là p95 UX. |
| **P12** | Cold vs warm vs hot | Báo riêng mode, không trộn. |
| **P13** | Baseline Profile có/không | Kiểm compilation state, không lẫn tool overhead. |
| **P14** | ART fully compiled vs partial | Ghi mode và tránh claim giống fresh install. |
| **P15** | Thiết bị nóng giữa run | Phát hiện drift/thermal throttling; áp quy tắc retry đã định. |
| **P16** | Emulator vs máy thật | Không suy tốc độ user từ host PC. |
| **P17** | 60 Hz vs 120 Hz | Đọc frame deadline theo refresh rate. |
| **P18** | Room 100 notes vs 1.000 notes | Xác nhận seed/tải tương đương trước khi so build. |
| **P19** | W2 idle vs W3 WorkManager sync | Tách workload, đo tác động contention nền. |
| **P20** | Network offline vs online | Không nhầm scheduler/network latency với CPU query. |
| **P21** | HTTP timeout sau server commit | Không coi debugger-induced timeout là server regression; kiểm correctness. |
| **P22** | A→B→A khi profiler thay scheduling | Invariant owner/generation luôn đúng, không chỉ đo tốc độ. |
| **P23** | R8/minify thay đổi | So đúng build config, chạy lại release-specific tests. |
| **P24** | Thay library debug-only | Không coi số debug là release regression nếu artifact release không bị ảnh hưởng. |
| **P25** | Bản cài ADB vs Play test track | Ghi cách cài/profile state và smoke release thật. |
| **P26** | Lấy một lần nhanh nhất để báo cáo | FAIL phương pháp; cần phân phối/iterations. |
| **P27** | p99 lấy từ N=10 | Nhận biết tail chưa ổn định; không claim production p99. |
| **P28** | Trace với capture categories quá nhiều | Phát hiện tool overhead, thu trace nhẹ/cục bộ hơn. |
| **P29** | Telemetry gửi raw note title | FAIL privacy dù metric thu được. |
| **P30** | Thay artifact sau benchmark | Không tái sử dụng PASS cũ cho bản khác không revalidate. |
| **P31** | Optimized trace tốt hơn, untraced không đổi | Không claim cải thiện UX; kết quả tool có thể gây nhiễu. |
| **P32** | Release-like nhanh nhưng production AAB chậm | Kiểm Play install, flags, profile packaging, backend. |

Các ca P01–P04 và P12–P15 là **lõi phép đo có đối chứng**; các ca còn lại đảm bảo kết luận không bị méo bởi công cụ, môi trường hay chính sách phát hành.

## 46. Những anti-pattern phổ biến

| Anti-pattern | Vì sao sai | Phương án phù hợp |
|---|---|---|
| “Profiler báo 2 giây = user mất 2 giây.” | Profiler có overhead. | Đo no-capture release-like để xác nhận. |
| “Release nhanh hơn debug nên profiler chiếm 100% chênh lệch.” | Hai build khác nhau dù đều không profiler. | Đo cặp on/off cùng artifact, so build riêng. |
| “Mở Layout Inspector để đo jank.” | Inspection làm thay đổi environment. | Inspector để debug; Macrobenchmark/Perfetto release-like để xác nhận. |
| “Càng nhiều log càng chính xác.” | Log gây overhead, rò dữ liệu, nhiễu. | Structured metadata, sampling. |
| “Một screenshot Android Studio đủ báo p95.” | Không đủ sample/metadata. | Iterations + raw results + metric definition. |
| “Debug emulator ổn nên Play production ổn.” | Khác device/build/distribution. | Test real device/release artifact. |
| “Tắt StrictMode làm app nhanh, vậy đã fix.” | Chỉ tắt detector, blocking vẫn có thể tồn tại. | Sửa I/O thread rồi benchmark. |
| “Heap dump 300 MB là RAM production.” | Instrumentation + snapshot moment. | So memory trend/GC trên release-like. |
| “Benchmark sau 50 lần warm-up đại diện install lần đầu.” | ART/cache khác. | Định nghĩa startup/compilation mode theo UX. |
| “Gặp timeout khi pause debugger chứng minh WorkManager chậm.” | Breakpoint thay scheduling. | Tái hiện không dừng process, dùng fake network deterministic. |
| “Không có jank trong trace là không có bug.” | Trace/sampling/condition có thể bỏ sót. | Đo nhiều lần, tệp thiết bị, vitals. |
| “Bật full method tracing để benchmark.” | Instrumentation thay đổi hot path. | Sampling để tìm nguyên nhân, đo kết quả final không trace. |
| “Đổi R8 rule rồi giữ nguyên số PASS cũ.” | Artifact thay đổi và release-only bug có thể xuất hiện. | Tạo RC mới, chạy regression phù hợp. |
| “p95 870 ms là giới hạn Google.” | Đây là ngưỡng minh họa nội bộ. | Ghi nguồn/người phê duyệt và deadline policy hiện hành. |

## 47. Bài tập thực hành

### Bài 1 — Đọc đúng phép so sánh

Có bốn cấu hình A/B/C/D như mục 26. Hãy tính phần trăm chênh median giữa B/A và D/C. Hai phần trăm đó có thể áp cho mọi điện thoại không?

### Bài 2 — Gán nhầm chi phí profiler

A debug no profiler median 1.550 ms; C release-like no capture median 790 ms. Một developer nói “profiler làm chậm 760 ms”. Hãy phản biện và nêu phép đo đúng cần làm.

### Bài 3 — Debug breakpoint

Bạn đặt breakpoint 15 giây trong ViewModel khi WorkManager đang upload. Sau đó thấy timeout. Đây có phải bằng chứng backend chậm trong release không?

### Bài 4 — Kết quả release gate

Ngưỡng ví dụ cold TTID p95 ≤950 ms. C release-like no capture p95=870 ms, D release-like có capture p95=970 ms. Nên đánh giá gate theo số nào? Vì sao?

### Bài 5 — Method tracing

Method tracing cho thấy hàm mapper tốn 130 ms, nhưng cùng hàm không tracing chỉ mất 25 ms. Có thể kết luận hàm “thực tế tốn 130 ms” không? Nên làm gì tiếp?

### Bài 6 — Compose Layout Inspector

Layout Inspector báo số recompositions giảm 40% sau fix. Trong khi đó Macrobenchmark p95 scroll không đổi. Bạn có được tuyên bố scroll nhanh hơn 40% không?

### Bài 7 — StrictMode

StrictMode báo disk read trên main thread khi mở danh sách, nhưng tắt StrictMode thì startup đẹp hơn. Lỗi đã được sửa chưa? Nêu hướng xử lý.

### Bài 8 — LeakCanary

Heap dump khiến app tạm dừng và RAM báo cao. Có thể dùng đó làm số production memory không? Hãy nêu một protocol điều tra leak đúng.

### Bài 9 — Cold/warm/hot

Một nhóm lấy 10 cold, 10 warm, 10 hot starts rồi tính một p95 chung để so release. Kết luận có gì thiếu? Hãy thiết kế lại.

### Bài 10 — Baseline Profiles

Bản A được cài sạch chưa có profile áp dụng như kỳ vọng; bản B đã qua warm-up/biên dịch. Có thể kết luận code B tối ưu hơn A không?

### Bài 11 — Thermal throttling

30 lượt chạy đầu của A trên máy mát, 30 lượt B cuối khi máy nóng. Bạn sẽ đổi kế hoạch đo thế nào để giảm bias?

### Bài 12 — Phân vị mẫu nhỏ

Với N=30 và nearest-rank, p95 ở vị trí nào? p99 ở vị trí nào? Điều gì bất ổn khi suy tail latency user?

### Bài 13 — Frame deadline

Một điện thoại 120 Hz có khoảng thời gian refresh 8,33 ms. Vì sao không thể tuyên bố mọi frame có CPU duration >8,33 ms đều chắc chắn người dùng thấy jank?

### Bài 14 — Room vs WorkManager

Người dùng thấy note mất 9 phút mới sync, trong khi HTTP roundtrip 1 giây. Nêu ít nhất ba thành phần thời gian cần đo tách.

### Bài 15 — Benchmark artifact khác release AAB

Macrobenchmark chạy variant profileable có p95 đẹp. Sau upload beta từ Play, người dùng phản ánh lag. Liệt kê điều kiện cần đối chiếu trước khi kết luận benchmark sai.

### Bài 16 — Trace synchronous và coroutine

Một developer bọc `Trace.beginSection` trước một `suspend fun` rồi `endSection` sau suspend có thể resume trên thread khác. Tại sao đây là cách đo không phù hợp? Nên dùng gì?

### Bài 17 — Logging và riêng tư

Log trong body `@Composable` in nguyên `note.toString()`. Hãy chỉ ra một lỗi hiệu năng và một lỗi quyền riêng tư; đề xuất thay thế.

### Bài 18 — Correctness race khi profiler bật

A/N01 và B/N01 có cùng noteId, lỗi ghi nhầm account chỉ xảy ra khi method tracing bật. Có được bỏ qua vì “chỉ xảy ra khi debug” không?

### Bài 19 — CI gate

Hãy viết ít nhất 6 metadata field cần gắn vào một kết quả Macrobenchmark để QA có thể tái hiện; nêu lúc nào phải chạy lại sau khi thay RC.

### Bài 20 — Chọn công cụ theo mục tiêu

Với bốn câu hỏi: (a) startup p95 trên release-like, (b) tìm main-thread blocking, (c) tìm retained Activity sau logout, (d) kiểm server callback retry sau timeout — hãy chọn công cụ/test phù hợp và nêu công cụ nào **không** nên dùng làm kết luận performance cuối.

## 48. Lời giải gợi ý và tự đối chiếu

**Bài 1.** B/A=(1930−1550)/1550≈**24,52%**; D/C=(875−790)/790≈**10,76%**. Đây chỉ là overhead của cấu hình, thiết bị, workload và capture được giả định trong bài; không là hằng số cho mọi máy.

**Bài 2.** A và C đều **không có profiler**, nên 760 ms là chênh do **toàn bộ build/runtime/config** không phải profiler. Đo A/B cùng debug artifact để ước lượng profiler debug, C/D cùng release-like để ước lượng profiler ở release-like.

**Bài 3.** Không. Breakpoint thay lịch chạy, đồng hồ network/OS/server có thể tiếp tục. Tái hiện không debugger; dùng fake transport/barrier khi kiểm race, và đo latency bằng benchmark/trace phù hợp.

**Bài 4.** Dùng **C=870 ms** để so ngưỡng của phép đo no-capture; đây là một PASS **trong kịch bản đã đo**, với giả định số mẫu/điều kiện hợp lệ. D=970 ms là dữ liệu đo khi capture, không tự làm gate production FAIL.

**Bài 5.** Không. Instrumented tracing có thể làm phình thời gian method. Dùng sampling/Perfetto khoanh nguyên nhân và đo lại đường chạy thực trên release-like không capture; nếu cần Microbenchmark cho hàm thuần, ghi rõ phạm vi.

**Bài 6.** Không. Recomposition count không tương đương frame latency. Có thể nói giảm recompositions trong điều kiện inspector; chưa đủ bằng chứng scroll UX được cải thiện.

**Bài 7.** Chưa. Tắt StrictMode chỉ tắt detector và overhead. Sửa disk read blocking/dispatcher/caching ở đúng tầng rồi benchmark lại release-like.

**Bài 8.** Không. Heap dump làm thay đổi trạng thái. Dùng LeakCanary/debug heap để tìm retained references, sau đó đo memory/GC/lifecycle stress trên release-like không dump liên tục.

**Bài 9.** P95 chung pha trộn ba phân phối khác nhau. Báo cold, warm, hot riêng với định nghĩa/reset state/số mẫu tương ứng, không trộn thời gian.

**Bài 10.** Không. ART compilation/profile state không tương đương. So cùng mode/profile hoặc chủ động thiết kế thí nghiệm đo **tác động profile**, ghi rõ khi nào profile được áp dụng.

**Bài 11.** Luân phiên A/B theo block hoặc random, ổn định thermal giữa lượt, ghi device state và điều kiện reset; không chạy A trước/B sau cố định khi máy nóng dần.

**Bài 12.** p95 vị trí `ceil(0.95×30)=29`, p99 vị trí `ceil(0.99×30)=30` theo nearest-rank. p99 gần maximum với ít mẫu; không suy được tail distribution production tin cậy.

**Bài 13.** Frame processing là pipeline CPU/RenderThread/GPU; metric deadline/overrun, scheduling và refresh mode quyết định jank. Một giá trị CPU duration không tự chứng minh frame đã missed deadline.

**Bài 14.** Tách offline wait (8 phút), scheduling delay (khoảng 70 giây), HTTP/backend ACK (khoảng 1 giây) theo ví dụ mục 35. Người dùng quan tâm tổng time-to-sync; backend performance cần metric riêng.

**Bài 15.** Kiểm cùng commit/artifact/config, R8, minify, profileable, Baseline Profile/ART, signing/Play install, feature flags, data seed, device, thermal, backend load/network và workload. Một benchmark lab không bao phủ tất cả production.

**Bài 16.** Synchronous section phải giữ semantics begin/end phù hợp thread; coroutine có thể resume ở thread khác. Dùng async trace API/span phù hợp coroutine, hoặc chỉ trace đoạn đồng bộ ngắn không suspend.

**Bài 17.** Log mỗi recomposition có thể gây I/O/formatting jank; `note.toString()` có thể lộ tiêu đề/nội dung. Chuyển sang event metadata allowlist ở ViewModel/repository và sampling, không in private text.

**Bài 18.** Không. Method tracing có thể làm race dễ xảy ra, nhưng ghi sai owner là lỗi correctness bảo mật/dữ liệu cần sửa. Tạo deterministic test barrier/DB assertions, sau đó đo perf riêng không profiler.

**Bài 19.** Ví dụ: build SHA, artifact hash, variant/debuggable/profileable, device/API, refresh rate, dataset/workload ID, compilation/Baseline Profile state, capture mode, iterations/metric definition, thermal/network, date/evidence. RC đổi code liên quan startup/Room/R8/Compose hoặc flags phải đo/regression lại phù hợp; không copy PASS cũ mù quáng.

**Bài 20.** (a) Macrobenchmark no-capture release-like + beta telemetry; (b) Perfetto/system trace và StrictMode để chẩn đoán; (c) LeakCanary/debug heap, xác nhận memory trend không dump; (d) fake HTTP barrier + backend/Room integration idempotency. Debugger/method tracing/heap dump không là số đo cuối cho latency bản phát hành.

## 49. Checklist trước khi kết luận về hiệu năng

- [ ] Xác định câu hỏi: **user-facing performance**, **tool overhead** hay **nguyên nhân chậm**.
- [ ] Ghi đúng build variant, commit SHA, artifact hash và `debuggable/profileable`.
- [ ] Benchmark chính dùng **release-like non-debuggable** phù hợp công cụ/phiên bản.
- [ ] Có phép đo no-capture làm baseline, không đo final khi debugger dừng thread.
- [ ] Bật/tắt profiler trên **cùng artifact** khi muốn ước lượng observer effect.
- [ ] So debug/release riêng, không gán chênh build cho profiler.
- [ ] Ghi loại profiler và capture mode (sampling, method tracing, system tracing, heap dump).
- [ ] Không lấy method trace/heap dump timing làm latency production.
- [ ] Layout Inspector dùng để tìm recomposition; đo lại frame không inspector.
- [ ] Không log mỗi frame/item, không format object chứa private data.
- [ ] StrictMode/LeakCanary là detector, không thay performance benchmark.
- [ ] Kịch bản cold/warm/hot và TTID/TTFD được định nghĩa rõ.
- [ ] Seed Room/dataset 1.000 notes, UI state và Worker workload được cố định.
- [ ] W2 idle và W3 sync nền được đo riêng, không gom.
- [ ] Ghi compilation mode, Baseline Profile và ART warm-up state.
- [ ] Dùng thiết bị thật phù hợp, kiểm nhiệt/pin/OS/refresh rate.
- [ ] A/B được luân phiên hoặc random hóa, hạn chế thermal drift.
- [ ] Nhiều lượt đo, định nghĩa p50/p95/p99 và báo biến thiên/mẫu.
- [ ] Phân biệt CPU duration, elapsed latency, frame overrun và server/network wait.
- [ ] Dùng Macrobenchmark/FrameTiming/JankStats/Perfetto đúng câu hỏi.
- [ ] Không đưa trace names/log metrics chứa email, token hay note body.
- [ ] Có các ca xử lý process death/WorkManager/ABA nếu công cụ làm đổi scheduling.
- [ ] Threshold là **ngưỡng nội bộ đã duyệt**, không tự gán là quy định Google.
- [ ] Có evidence và quyết định PASS/FAIL gắn đúng build/workload/device.
- [ ] Sau fix, tắt công cụ và đo lại; sau thay artifact có rủi ro, chạy regression.
- [ ] Smoke AAB từ Play test track khi thích hợp, theo dõi Android vitals/beta metrics.
- [ ] Kết luận chỉ áp dụng cho tệp thiết bị/điều kiện có bằng chứng, không phóng đại.

## 50. Tài liệu chính thức và nguồn tham khảo

Kiểm lại API/khả năng thiết bị và phiên bản thư viện trong dự án trước khi triển khai benchmark thực:

1. [Android Developers — Benchmark your app](https://developer.android.com/topic/performance/benchmarking/overview) — phân biệt benchmark và lựa chọn công cụ.
2. [Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview) — startup, scroll, build mục tiêu và compilation modes.
3. [Macrobenchmark setup](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-instrumentation) — cấu hình instrumentation/variant.
4. [Microbenchmark overview](https://developer.android.com/topic/performance/benchmarking/microbenchmark-overview) — code path nhỏ và hạn chế suy ra UX.
5. [Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview) — profile-guided ART optimization.
6. [Profileable applications](https://developer.android.com/studio/profile/profileable) — profiling non-debuggable trên platform hỗ trợ.
7. [System tracing](https://developer.android.com/topic/performance/tracing) — trace events/Perfetto.
8. [Perfetto documentation](https://perfetto.dev/docs/) — capture/analysis của system trace.
9. [JankStats](https://developer.android.com/topic/performance/jankstats) — frame/jank reporting.
10. [Android vitals](https://developer.android.com/topic/performance/vitals) — chỉ số vận hành sau phân phối.
11. [StrictMode](https://developer.android.com/reference/android/os/StrictMode) — phát hiện vi phạm thread/disk/network policy.
12. [Logcat](https://developer.android.com/studio/debug/logcat) — debug logging và lọc process.
13. [Android App Bundle](https://developer.android.com/guide/app-bundle) — artifact phát hành.
14. [Google Play — Testing tracks](https://support.google.com/googleplay/android-developer/answer/9845334) — phân phối bản thử và xác minh cài đặt.

**Không suy rằng các snippet trong bài là một project sẵn build:** cần Gradle dependencies, build variants, test runner, UIAutomator readiness, signing, data seeding và API versions phù hợp. Theo quy trình STEP 4, nội dung được biên soạn và kiểm file kỹ thuật; **chưa chạy vòng Content QA chuyên môn hoặc Gradle benchmark**.

## 51. Tổng kết

**Phân biệt chi phí công cụ debug với hiệu năng của bản phát hành** đòi hỏi hiểu rằng **chính phép đo có thể làm thay đổi app**, trong khi debug và release còn khác nhau ở build/runtime và cấu hình tối ưu. Debugger, Layout Inspector, method tracing, StrictMode, LeakCanary và logging rất hữu ích để **tìm nguyên nhân**, nhưng kết quả thời gian khi chúng đang tác động không thể được coi trực tiếp là latency mà người dùng Play sẽ gặp.

Phương pháp đúng là **định nghĩa workload và metric**, ghi **build/ART/profile/thiết bị/mạng/thermal**, đo **release-like không capture** làm baseline, rồi **bật/tắt từng công cụ trên cùng artifact** để ước lượng overhead; chạy nhiều lượt và đánh giá phân phối p50/p95 với điều kiện đã kiểm soát. Sau khi sửa, **đo lại không công cụ**, đối chiếu bản AAB phát hành thử và telemetry thực. Với ứng dụng Kotlin/Compose dùng Room và WorkManager, phải đo cả startup, frame, local commit và sync đúng ranh giới, đồng thời giữ các bất biến dữ liệu/account đúng trong mọi lịch chạy. Chỉ khi đó nhóm mới kết luận được **“bản phát hành thực sự chậm”** hay **“công cụ debug đang làm phép đo chậm đi”** mà không đánh đổi độ tin cậy hoặc quyền riêng tư.



