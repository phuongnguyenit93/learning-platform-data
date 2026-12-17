# Phân tích main thread bị chặn, frame chậm và cuộn giật

## 1. Vì sao giao diện giật dù ứng dụng không crash?

Người dùng mở màn danh sách đơn hàng, kéo nhanh qua nhiều ảnh chứng từ, rồi bấm “Gửi”. Màn hình đôi khi khựng một nhịp, button phản hồi muộn, hoặc cuộn cứ giật mỗi vài dòng. Logcat/Xcode không ghi exception và backend vẫn trả HTTP 200. Những triệu chứng ấy thuộc **hiệu năng và tính phản hồi (responsiveness)**, không nhất thiết là lỗi crash. Muốn sửa đúng, phải biết **main thread bận làm gì, frame nào bỏ lỡ deadline và toàn bộ pipeline render đang chậm ở giai đoạn nào**.

Bài **“Phân tích main thread bị chặn, frame chậm và cuộn giật”** thuộc chương **“Hiệu năng và tài nguyên”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Ở đây người học kết hợp **đo thực tế, đọc trace, truy nguyên nhân và kiểm chứng trước/sau tối ưu**, thay vì khuyên chung chung “chuyển mọi thứ sang background”.

### 1.1. Tình huống xuyên suốt — Delivery (fixture học tập)

Ứng dụng Delivery trên Android/iOS hỗ trợ hai nhân viên dùng chung máy:

- **A** thuộc tenant `org-1`, có quyền đơn **73** và chứng từ `proof-73` dung lượng **18 MiB = 18.874.368 byte**, được lưu offline cùng operation `op-73`.
- **B** thuộc `org-2`, chỉ có quyền đơn **91**. Sau logout A và login B, không được render bất kỳ ảnh/cache/payload A nào, kể cả callback đến trễ.
- Danh sách gồm **300 đơn synthetic** với các ảnh thumbnail, placeholder, trạng thái đồng bộ; sản phẩm phải hỗ trợ cuộn, lọc và mở chi tiết.
- Màn hình thử nghiệm **D60** dùng thiết bị 60 Hz, **D90** dùng thiết bị 90 Hz, **D120** dùng thiết bị 120 Hz. Đây là nhãn thiết bị giả định; tốc độ thực có thể đổi theo OS, tiết kiệm pin và khả năng panel.
- Một trace ví dụ cho thấy main thread mất **42 ms** giải mã/resize ảnh ngay trong callback bind; lần khác bị **chờ lock 190 ms** trong lúc SQLite transaction chạy, và khi chuyển màn có một frame **820 ms**.
- Với mô hình học, các frame durations, mốc SLA và tỷ lệ được **ghi là số đo tổng hợp synthetic**, không phải số liệu production hoặc chính sách do Android/Apple bắt buộc.

**Các nhánh thực hành là độc lập** trừ khi có timeline rõ. Không được cộng 42 ms decode ở nhánh A với 190 ms lock ở nhánh B rồi coi là thời gian một frame thực. Mỗi trace cần có app build, thiết bị, OS và điều kiện đo xác định.

### 1.2. Kết quả cần đạt

Học viên có thể:

1. Giải thích **event loop/run loop**, main thread, thread/queue nền và **đường đi app → render → GPU → display**.
2. Tính khoảng làm tươi **60/90/120 Hz** và xác định frame có nguy cơ trễ, phân biệt frame duration với deadline overrun.
3. Phân biệt **main thread CPU-busy**, **main thread blocked**, GPU/render bottleneck, garbage collection và OS contention.
4. Tách **slow frame**, **frozen frame**, **Android ANR** và **iOS hang/hitch**; không gán mọi lần giật là ANR.
5. Dùng Android **Perfetto/FrameTimeline**, System Trace, CPU Profiler, **JankStats**, **Macrobenchmark FrameTimingMetric**.
6. Phân tích **Compose recomposition/LazyColumn** và **Views/RecyclerView** để giảm chi phí mỗi frame, tránh ảnh decode/layout nặng.
7. Dùng iOS **Instruments Time Profiler, Hangs, Animation Hitches**, hiểu commit hitch/render hitch, SwiftUI/UIKit main actor.
8. Thiết lập thí nghiệm có **warmup, cùng bản build, device/OS, refresh mode, dataset, nhiệt, trạng thái mạng**.
9. Đặt và kiểm **performance budget, P50/P90/P95/P99, hitch rate, input latency**, không dùng một số FPS chung chung.
10. Tối ưu mà không làm hỏng **quyền dữ liệu A/B, cache, cancel, retry, background tasks**; ghi báo cáo trước/sau có bằng chứng.

## 2. Cùng một màn giật có thể là bốn lớp nguyên nhân

| Triệu chứng | Đường nghi vấn | Dấu hiệu cần tìm |
| --- | --- | --- |
| Bấm mở màn rồi chờ 300 ms | Main thread không phục vụ event hoặc view update | Thread busy/blocked, long tasks, signpost |
| Vuốt list thấy một frame nhảy | App commit trễ, render thread/GPU trễ hoặc deadline bị lỡ | FrameTimeline/Animation Hitches |
| Cuộn vẫn mượt nhưng ảnh vào chậm | Network, disk, image pipeline/cache miss | Loading placeholder, async I/O, request timeline |
| Screen đông ảnh tăng nhiệt và giật về sau | Decode/thrash, allocation/GC, GPU textures, thermal throttling | Memory profiler, allocations, thermal/CPU clocks |
| App báo “Không phản hồi” | Android ANR theo điều kiện OS | ANR reason + main thread traces |
| iPhone khựng khi tap nhưng không crash | Main run loop hang | Instruments Hangs, Thread Performance Checker |
| Màn giật dù main thread không bận | Render server/GPU, overdraw, shader, SurfaceFlinger | GPU/render thread/system trace |
| Scroll chỉ giật sau A logout→B login | Cache invalidation/work callback/UI state | Session epoch, ownership, state writes, async timeline |

**Main thread bị chặn** và **frame bị trễ** có thể liên quan, nhưng không đồng nhất. Nếu main thread đang rỗi trong khi GPU render texture khổng lồ, “đưa thêm code ra background” có thể không cải thiện. Ngược lại, nếu main thread chạy đồng bộ 190 ms khi người dùng vuốt, render pipeline có thể không nhận commit kịp.

### 2.1. Sự kiện, frame và tài nguyên phải được gắn cùng một timeline

~~~mermaid
flowchart LR
    U["User touch / scroll"]
    M["UI main thread: event + state + layout"]
    R["Android RenderThread / iOS render server"]
    G["GPU compose / rasterize"]
    D["Display vsync / present"]
    C["Disk / network / image cache"]
    U --> M --> R --> G --> D
    M --> C
    C --> M
~~~

Sơ đồ **khái quát**; Compose/Views, SwiftUI/UIKit và compositor có nhiều chi tiết khác nhau, các giai đoạn có thể **pipeline chồng lấp**. Đừng cộng đơn giản toàn bộ “main + GPU + vsync” thành một hạn ngạch duy nhất của UI thread. Cần tìm **giai đoạn trễ so với deadline thực tế**, không chỉ thời gian CPU của một hàm.

## 3. Frame budget 60/90/120 Hz và nhầm lẫn “16 ms cho mọi màn”

Một thiết bị có tần số làm tươi \(f\) Hz có khoảng thời gian lý tưởng giữa hai lần làm tươi:

\[
T_{\text{refresh}} = \frac{1000 \text{ ms}}{f}
\]

| Tần số hiển thị | Chu kỳ làm tươi gần đúng | Điều quan trọng |
| ---: | ---: | --- |
| **60 Hz** | **16,67 ms** | Mốc xấp xỉ thường được nhắc tới cho frame 60 fps |
| **90 Hz** | **11,11 ms** | Budget ngắn hơn; tối ưu theo “16 ms” có thể không đủ |
| **120 Hz** | **8,33 ms** | Các animation/scroll liên tục dễ lộ hitches |
| **30 Hz** (chế độ cụ thể) | **33,33 ms** | FPS thấp không mặc định là lỗi nếu mode/contract chủ động |

**Không khẳng định mọi ứng dụng bắt buộc đạt 120 fps** chỉ vì panel hỗ trợ 120 Hz. Android/iOS có thể chọn dynamic refresh rate theo ứng dụng, trạng thái pin, nhiệt, nội dung, OS policy; một app có thể render ở cadence thấp hơn có chủ đích. Khi phân tích trace, cần biết **refresh mode đang được dùng**, not simply advertised panel maximum.

### 3.1. CPU frame duration khác frame presentation

Một frame có 12 ms công việc trên CPU **không đảm bảo hiển thị đúng** trên 60 Hz nếu GPU/render bị trễ, scheduler missed deadline hoặc bị block ở commit. Ngược lại, một số metric CPU tính tổng giai đoạn app/render thread và có thể lớn hơn một deadline trên hệ thống pipeline. Vì thế:
- **Wall time của một hàm**: hữu ích để biết nơi CPU đốt thời gian.
- **Frame duration CPU**: thời gian frame sản xuất trên CPU theo định nghĩa từng công cụ.
- **Frame deadline overrun**: khoảng vượt hạn, có thể **âm** khi còn dư (Macrobenchmark Android API31+).
- **Actual presentation interval**: khoảng người dùng nhìn thấy giữa các frames hiển thị.
- **Hitch duration/rate**: mức gián đoạn chuyển động theo định nghĩa tool iOS.

Không lấy số `frameDurationCpuMs = 18` rồi tự suy chắc `frameOverrunMs = 1,33` nếu không đo pipeline/deadline của subsystem. Không dùng `fps = 1000 / một frame duration` để đại diện toàn phiên.

## 4. Android: slow frame, frozen frame và ANR không phải một thang đo duy nhất

Trong hướng dẫn Android về slow rendering, **frame chậm** thường được mô tả khi thời gian render dài hơn mức khoảng **16 ms** và **frozen frame** khi một frame vượt **700 ms**. Đây là phân loại gắn với Android rendering/vitals theo định nghĩa hệ thống và đặc biệt **không thay việc đánh giá refresh mode hiện tại 90/120 Hz**. Android coi frozen frame là biểu hiện cực đoan của giao diện đứng lại; đừng chờ tới 700 ms mới gọi một lần cuộn giật là có vấn đề.

**ANR** là cơ chế **ứng dụng không phản hồi đủ lâu trong một loại sự kiện OS giám sát**, ví dụ input dispatch timeout phổ biến khoảng 5 giây; có các loại ANR với ngưỡng và điều kiện khác (broadcast, service...). Không được phát biểu “mọi frame dài hơn 5 giây chắc chắn là ANR” hay “không có ANR nghĩa là scroll mượt”. Xem [Android: Slow rendering](https://developer.android.com/topic/performance/issues/render).

| Sự kiện | Đặc trưng | Cần dữ liệu gì? |
| --- | --- | --- |
| 18 ms trên panel 60 Hz | Có nguy cơ bỏ lỡ 16,67 ms | FrameTimeline và actual deadline |
| 14 ms trên panel 120 Hz | Có nguy cơ hitches ở 8,33 ms | Current refresh mode, overrun/presentation |
| 820 ms frame khi mở danh sách | **Frozen frame** theo ngưỡng Android 700 ms | Trace app/main/render/GPU và memory |
| 190 ms main thread đang chờ lock | UI có thể khựng rõ ràng | Main/owner threads, lock graph |
| `Input dispatching timed out` | ANR nếu OS kết luận input chờ quá lâu | ANR reason/thread dump/OS time window |
| Cú scroll jitter nhưng không ANR | Vẫn là performance regression | P95/P99, janky frames/hitch rate |
| Network fetch 2s nhưng loading vẫn mượt | Không nhất thiết frame jank | UX loading correctness + async I/O |

### 4.1. Android Vitals không bao trùm mọi loại renderer

Một số thống kê slow/frozen frame trong Android Vitals dùng mô hình **Views/Canvas/View hierarchy**; ứng dụng dựa hoàn toàn vào game engine/OpenGL/Vulkan có thể **không được đo cùng cách**. Với Compose, cần xác nhận metric/trace thực do phiên bản/renderer cung cấp; với game/SurfaceView cần frame pacing/GPU-specific tools. Không trộn P95 từ hai cơ chế đo khác nhau mà không ghi instrument.

## 5. iOS: hang và hitch, commit versus render

Apple phân biệt hai cảm nhận:

- **Hang:** main run loop không thể xử lý một **tương tác rời rạc** kịp, ví dụ user tap nhưng UI không phản hồi. Main thread có thể **busy chạy CPU** hoặc **blocked chờ lock/I/O**.
- **Hitch:** một frame trong **chuyển động liên tục** (cuộn/animation/drag) cập nhật trễ so với lịch hiển thị, khiến chuyển động khựng; main thread chậm có thể gây **commit hitch**, nhưng render server/GPU chậm có thể tạo **render hitch**.
- Một hang có thể đồng thời kéo theo hitches, song không phải mọi hitch đều có main-thread hang.
- Hệ thống đo iOS và công cụ Instruments có định nghĩa riêng theo version, không đem ngưỡng Android “700 ms frozen” áp trực tiếp cho iOS.

Apple mô tả hitches theo **lượng thời gian chuyển động bị chậm**, Xcode Organizer có metric **hitch rate ms/s**. Theo hướng dẫn hiện hành, mức **≤10 ms/s** là tốt, **≤25 ms/s** là cảnh báo, **≤50 ms/s** là nghiêm trọng và cao hơn nữa cần ưu tiên xử lý; đây là **hướng dẫn đánh giá metric này**, không thay mọi ngưỡng SLA của sản phẩm. Xem [Apple: Understanding hitches](https://developer.apple.com/documentation/xcode/understanding-hitches-in-your-app).

### 5.1. Hitch rate không tương đương “% frames chậm”

Nếu màn có 400 ms tổng hitch trong **40 giây animation theo định nghĩa instrument**, hitch rate là \(400 / 40 = 10 \text{ ms/s}\). Đó **không phải** 10% frames chậm, cũng không là 10 fps. Với `MetricKit`, các API có thể thay theo SDK; Apple đã đánh dấu `MXAnimationMetric` deprecated và tài liệu mới hướng sang `MetricResult.hitchTime` / `HitchTimeMetric`. Khi triển khai, phải xem deployment target/SDK có cung cấp đường API phù hợp; không copy ví dụ metric đã cũ mà không kiểm. Xem [Apple: HitchTimeMetric](https://developer.apple.com/documentation/metrickit/hitchtimemetric).

## 6. Main thread busy, blocked, idle: đọc theo trạng thái, không suy từ CPU % đơn lẻ

Main thread có thể bận theo ba dạng:

| Dạng | Hành vi | Dấu hiệu trace | Root cause khả dĩ |
| --- | --- | --- | --- |
| **CPU busy** | Main thực thi compute/layout liên tục | Sample stacks trong app math/format/decode | Sort 300 đơn, bitmap scale, JSON parse, expensive view body |
| **Blocked** | Main không chạy, đợi thread/resource | Lock wait, semaphore, sync I/O, `Future.get()` | SQLite lock, main sync IPC/network, priority inversion |
| **Runnable nhưng bị chậm scheduling** | Main sẵn chạy mà bị OS delay | Thread sched slices/gaps, CPU contention | Background heavy workers, thermal throttling |
| **Idle hợp lệ** | Main đang đợi input/frame vì không có việc | Run loop sleeping chờ event | Không phải bug; GPU có thể vẫn lag |
| **Stall từ GC** | Main/thread ứng dụng pause | GC/system trace/allocations | Allocation churn khi scroll |
| **Render/GPU bottleneck** | Main có thể commit đúng nhưng frame present trễ | RenderThread/GPU, GPU completion late | Overdraw, blur/shader, huge textures |

**CPU của cả process 100% không chứng minh main thread bận.** Ngược lại main thread **BLOCKED 190 ms** có thể khiến UI đơ dù CPU usage thấp. Cần xem main thread state cùng **thread đang giữ lock**, OS scheduling, I/O và frame deadline trên **cùng trace time window**.

### 6.1. Vì sao “đổi sang background” chưa đủ?

- Di chuyển **DB query** ra background nhưng main vẫn gọi `future.get()` để chờ → main vẫn block.
- Decode ảnh trên worker nhưng callback cập nhật **300 row states cùng lúc** → main vẫn có spike.
- Bắt đầu 16 decode jobs song song → tranh CPU/memory/GPU, làm scrolling tệ hơn.
- Làm layout/UIView mutation trên worker → vi phạm thread confinement, crash/data race.
- Dùng actor background nhưng `await` ở main theo cách **không block thread** thì main có thể trả về run loop; tuy nhiên state/render commit sau đó vẫn tốn thời gian.
- Gộp mọi response vào một reducer transaction main quá lớn → one long task thay vì một chuỗi updates cân bằng.

Quy tắc: **đưa CPU/I/O nặng khỏi critical path của một frame**, giữ UI mutations ở main đúng runtime, và đặt concurrency limits/cancellation/priority phù hợp.

## 7. Xây bộ dữ liệu đo công bằng trước khi mở profiler

Để có so sánh hợp lệ, mỗi lần đo cần giữ cố định:
- **App build/variant:** signed release hoặc profileable release, R8/minification/Baseline Profiles như cấu hình production; không so debug hot reload với release.
- **Device:** cùng model/SoC/RAM, OS build, battery/thermal/refresh mode, trạng thái tiết kiệm pin.
- **Dữ liệu:** 300 order synthetic, số thumbnail/size, cache cold/warm, cùng account/tenant.
- **Hành động:** cùng journey (mở list, scroll 10 lần qua đoạn cố định, tap proof), cùng gestures/duration.
- **Network:** offline/fake/local/staging, độ trễ, radio và download policy được ghi; **tách network wait khỏi frame timing**.
- **Đo lường:** tool/metric, phiên bản IDE/OS, frame count, UI state, warmup và number of iterations.
- **Background pressure:** upload `op-73` có chạy cùng lúc hay không? Cần tách nhánh để so nguyên nhân.
- **Render scale:** resolution/font size/locale, accessibility settings, dynamic refresh, animation mode.
- **Riêng tư:** log chỉ `screen=list, accountScope=A/B` và opaque IDs, không capture ảnh chứng từ thật.

### 7.1. Tránh 5 bias thường gặp

1. **First-run cold/JIT** so với warm cache: kết quả không cùng điều kiện.
2. **Chạy profiler làm CPU chậm**: instrumentation overhead; luôn có run đo tối thiểu và run tracing điều tra riêng.
3. **Thermal drift**: run sau nóng hơn nên thay code tốt mà P99 xấu; interleave baseline/candidate, log thermal.
4. **Khác refresh Hz**: so P99 60 vs 120 mà không ghi mode và deadline.
5. **Chỉ nhìn average**: 19 frames mượt + 1 frame 820 ms có thể avg không phản ánh trải nghiệm; xem tail/P95/P99 và worst events.

### 7.2. Định nghĩa outcome cần đo trước khi profiling

Không viết “scroll mượt hơn” làm tiêu chí duy nhất. Ví dụ policy **giả định Delivery**:
- Không có main-thread task đọc 18 MiB file ảnh đồng bộ trong scroll path.
- P95 frame overrun ≤0 ms trên các frame được công cụ đo khi chạy **D60** (mục tiêu mục tiêu minh họa, cần xem phương pháp loại trừ startup và số mẫu).
- P99 **không xấu hơn baseline** hơn 10% trong cùng profile (ví dụ minh họa, không chuẩn ngành).
- Không có frozen frames >700 ms trên Android trong journey, **zero ANR** ở mẫu test đã chạy (không phải bảo đảm production zero).
- iOS measured hitch rate nên mục tiêu **≤10 ms/s** với cùng scope animation/OS, khi metric khả dụng.
- Đúng quyền A/B, cùng receipt count, file checksum; **đổi trải nghiệm không được làm hỏng correctness**.

**Một goal một con số phải ghi rõ điều kiện, sample size và công cụ**. P95 overrun trên API31+ không thể dùng trực tiếp trên một API26 vì trường `frameOverrunMs` được Macrobenchmark hỗ trợ từ API31; cần alternative metric và ghi khác.

## 8. Dựng timeline chính xác khi main thread có đoạn 190 ms

Ví dụ trace synthetic trên Android trong lúc mở danh sách:

~~~text
t=0000ms touch scroll START
t=0002ms UI thread starts ListViewModel.onScroll()
t=0005ms UI thread enters SQLite guarded query
t=0005ms UI thread BLOCKED waiting for dbLock
t=0195ms Worker-2 releases dbLock (190ms wait)
t=0197ms UI thread returns to event loop
t=0200ms next UI frame commit
t=0205ms renderer presents frame after missed vsyncs
~~~

**Đường suy luận:**
1. User gesture xảy ra ở `t0`, nhưng main chờ lock từ `t5` tới `t195`.
2. **CPU usage thấp trong 190 ms chờ** không phải bằng chứng main rỗi; thread state **BLOCKED**.
3. Phải điều tra **Worker-2 đã giữ lock làm gì**: DB migration, JSON parse trong transaction, network gọi khi giữ mutex, fsync? Có owner và thời điểm release.
4. Đưa query ra worker mà main tiếp tục `join` sẽ vẫn block. Cần kiến trúc async snapshot + UI state.
5. Sau khi sửa, test ở trạng thái offline/online và A→B account switch để không làm sai kết quả/cross-tenant cache.

**Không** suy đơn giản “frame = 205 ms”: ở ví dụ phải kiểm frame begin/commit/presentation từ tool. Timeline cho thấy delay tới presentation, nhưng frame boundaries còn phụ thuộc vsync/scheduling.

## 9. Công cụ và câu hỏi điều tra tương ứng

| Nền tảng | Công cụ | Trả lời được câu hỏi |
| --- | --- | --- |
| Android | **Android Studio System Trace/Perfetto** | Main chặn do CPU/scheduler/lock, FrameTimeline miss ở đâu? |
| Android | **CPU Profiler/sampling** | Hot path ở app/SDK nào, call stacks, chi phí CPU? |
| Android | **JankStats** | Frame janky theo screen/state nào trong ứng dụng? |
| Android | **Macrobenchmark FrameTimingMetric** | P50/P90/P95/P99 CPU frame/overrun qua journey lặp? |
| Android | **Android Vitals** | Thực địa OS/device cohorts nào bị slow/frozen/ANR? |
| Android | **Layout Inspector/Compose recomposition metrics** | Cấu trúc list và state invalidation có bất thường? |
| iOS | **Instruments Time Profiler/CPU Profiler** | Main CPU busy hay blocked? Function nào tốn CPU? |
| iOS | **Instruments Hangs** | Khi nào main run loop không đáp ứng? Thread/backtrace nào? |
| iOS | **Instruments Animation Hitches** | Commit hitch hay render hitch; frame lifetime/vsync? |
| iOS | **Thread Performance Checker** | Có priority inversion hoặc blocking patterns? |
| iOS | **Xcode Organizer/MetricKit** | Hang/hitch ngoài thực địa theo build/device nào, khi data có sẵn? |
| Cả hai | **Memory/allocations/GPU tools** | Decode, allocations, texture upload, GC/pressure có gây spike? |

**Mỗi công cụ có điểm mù**. CPU Profiler hot path không chứng minh GPU frame đúng deadline; JankStats không chỉ rõ call stack tại mỗi bad frame; một ảnh screenshot/đo bằng mắt không chỉ rõ lock owner. Muốn truy nguyên, **đặt các metrics trên cùng hành trình và cùng khoảng trace**.

## 10. Android Perfetto/FrameTimeline: đọc frame chậm từ deadline ngược về nguyên nhân

Perfetto/System Trace cung cấp **timeline theo thread/process**, các lát CPU scheduling và những thông tin frame-related tùy Android/API/toolchain. Với Android 12 (API31) trở lên, **FrameTimeline** làm nổi bật các frame được dự kiến/hiển thị và các mốc miss deadline theo thông tin hệ thống. Nên dùng nó để xác định **frame cụ thể bị jank**, rồi quay lại vùng thời gian đó xem main/RenderThread/GPU đang làm gì, thay vì mở CPU flamegraph trước và đoán. [Android UI jank detection](https://developer.android.com/studio/profile/jank-detection).

### 10.1. Quy trình 8 bước đọc trace Android

1. **Giữ profile**: D60 hoặc D120, signed release/profileable variant, phiên bản OS, 300 items, dữ liệu synthetic và cùng gestures.
2. **Bắt đầu capture** trước khi scroll, kết thúc sau khi interaction hoàn tất; không record hàng chục phút rồi khó tìm sự kiện.
3. Tìm track **FrameTimeline/SurfaceFlinger/app frames** và lọc đúng package/window, đặc biệt khi có màn hệ thống phủ (permissions/system picker).
4. Chọn **một frame late**, ghi intended present time, actual present time, deadline status; xác nhận frame nào thực sự có vấn đề.
5. Đặt cursor/timestamp lên track **main thread**: có long app slice, binder transaction, lock contention, GC pause hay scheduler gap?
6. Kiểm track **RenderThread/GPU**: nếu main hoàn tất commit đúng lúc mà display vẫn late, nghi render/GPU, không đổ cho recomposition ngay.
7. Thêm trace sections có tên **ít dữ liệu** cho code app (ví dụ `Delivery/BindOrderRow`) để nối frame với hành động.
8. Xây giả thuyết, sửa, đo lại **cùng profile/journey**, kèm bằng chứng before/after.

Không phải tất cả thiết bị đều cung cấp cùng tracks/độ chi tiết, đặc biệt trên Android API26 hoặc emulator. Khi thiếu FrameTimeline, dùng Android Studio profiler, `gfxinfo`, JankStats/FrameMetrics và system traces khả dụng; **ghi rõ metric thay thế**, không bịa FrameTimeline columns.

### 10.2. Ví dụ đọc một frame bị quá hạn

~~~text
FrameTimeline: frame #4502, D120, vsync mode ~8.33 ms
Expected present:  t=1025.000 ms
Actual present:    t=1050.000 ms
Synthetic delay:   25.000 ms (three refresh intervals)

Main thread:
 t=1018.0  scroll event / list state update
 t=1018.5  Delivery/BindOrderRow
 t=1020.0  DecodeThumbSynchronously
 t=1042.0  DecodeThumb completes
 t=1043.0  main commit work ends

RenderThread / GPU:
 t=1043.5  render work begins
 t=1048.0  frame ready
~~~

Đây là **timeline synthetic** để luyện liên hệ vùng thời gian, không phải định dạng xuất trực tiếp của Perfetto. Mức trễ **25 ms** tương ứng ba chu kỳ 120 Hz ở mô hình, nhưng việc FrameTimeline label “late” hay tính **overrun** cụ thể phụ thuộc metric/expected vs actual deadline và buffering; không gọi 25 ms là `frameOverrunMs` nếu chưa dùng metric Macrobenchmark. **Nghi vấn chính** là decode thumbnail 22 ms trên main trong critical path, cần kiểm stack/slices và so với case ảnh đã cache.

### 10.3. Chú ý scheduler delay không phải “CPU hàm chậm”

Nếu trace chỉ cho thấy main thread **Runnable** nhưng không được schedule khoảng 18 ms trong lúc nhiều worker đang chiếm CPU, gốc có thể là **CPU contention / scheduling priority / thermal**, không phải một `OrderRow.render()` làm 18 ms compute. Lấy thread state cùng CPU core/clock và priority/QoS; đừng chỉ cộng wall time từ hàm rồi gắn nhãn CPU bound.

## 11. Macrobenchmark: đo P50/P90/P95/P99 bằng cùng hành trình cuộn

AndroidX Benchmark có **Macrobenchmark** để đo app từ bên ngoài qua UI journeys trên thiết bị. `FrameTimingMetric` báo các phân phối như `frameDurationCpuMs` và (trên **API31+**) `frameOverrunMs`. Theo tài liệu Android, **giá trị overrun dương** biểu thị bỏ lỡ deadline, **âm** biểu thị còn budget; cần kiểm sự phân bố P95/P99 thay vì chỉ P50. [Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics).

### 11.1. Ví dụ skeleton Kotlin Macrobenchmark

~~~kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.filters.LargeTest
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@LargeTest
@RunWith(AndroidJUnit4::class)
class DeliveryScrollBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun scrollOrders() = benchmarkRule.measureRepeated(
        packageName = "example.delivery",
        metrics = listOf(FrameTimingMetric()),
        startupMode = StartupMode.WARM,
        iterations = 7,
        setupBlock = {
            // Test app must create fixture A, 300 orders,
            // warmed image cache and a known starting position.
            startActivityAndWait()
        }
    ) {
        val list = device.findObject(
            By.res("example.delivery:id/orders_list")
        )
        checkNotNull(list) { "orders_list not found" }
        list.fling(Direction.DOWN)
        list.fling(Direction.UP)
    }
}
~~~

**Đây là template cần ghép dự án**, không phải benchmark đã chạy. Cần module `macrobenchmark` riêng, `androidx.benchmark.macro`/UI Automator, app target **profileable và không debuggable** theo cấu hình benchmarking, stable resource/view semantics và script tạo fixture. `By.res` chỉ hoạt động nếu danh sách có resource-id tương ứng (với Compose có thể cần semantics/testTagsAsResourceId hoặc phương án UI Automator khác), và `fling` tùy version API UI Automator. Đừng để benchmark **login/network request** chi phối phần measurement nếu mục tiêu chỉ đo scrolling; setup màn và dataset trước, tách cold cache/signed release scenario có chủ đích.

### 11.2. Đọc metric đúng định nghĩa

~~~text
Macrobenchmark: FrameTimingMetric (synthetic example)
Device: A-36P, Android API36, current display mode 120Hz
frameDurationCpuMs:
  P50 = 5.8, P90 = 7.6, P95 = 10.8, P99 = 31.2
frameOverrunMs:
  P50 = -3.1, P90 = -0.8, P95 = +2.7, P99 = +22.4
~~~

Ở đây **P95/P99 overrun dương** chỉ nguy cơ thực tế có deadline misses trong mẫu, dù P50 còn dư budget. Đó là **hai phân phối metric khác nhau**, không dùng `31.2 - 8.33 = 22.87` để tự tính overrun khi tool đã báo `22.4`. Nếu chỉ có `frameDurationCpuMs` ở API26, ghi rõ “không có `frameOverrunMs`” và xem các công cụ/timing thay thế, không tự báo overrun=0.

### 11.3. Bảo vệ tính tin cậy của đo lường

- Chạy cùng **target build** với R8/profiles; debug rendering khác rõ.
- Warmup/iterations phù hợp; benchmark lặp đủ nhưng tránh thermal bias bằng profile thiết bị chuẩn.
- So baseline/candidate **cùng device, OS, display refresh mode, item count và gesture duration**.
- Lưu raw metric distributions, median/P95/P99 và **traces**; không chỉ chụp một screenshot P50.
- Nếu frame count rất ít, P99 bằng worst frame và biến động lớn; cần ghi sample count.
- Khi fail do lab/app install, ghi **INCONCLUSIVE**, không đưa vào hiệu năng.
- Nếu code đổi semantics UI, giữ expected state/owner/scroll position, không tối ưu bằng cách không render dữ liệu.
- Kết hợp traces CPU/GPU để xác định *tại sao* P99 lớn; metric tự nó không chứng minh root cause.

## 12. JankStats: biết cuộn ở màn nào giật nhưng không biến callback thành nút thắt

`JankStats` là thư viện AndroidX giúp theo dõi frame timing và **UI state** theo từng `Window`, cung cấp `FrameData` có cờ `isJank`, durations và state attributes. Mục đích là biết **jank liên quan màn/động tác nào**, không thay CPU/Perfetto để biết hàm source gây lỗi.

### 12.1. Định hướng tích hợp JankStats

~~~kotlin
import androidx.metrics.performance.JankStats
import androidx.metrics.performance.FrameData
import android.view.Window

class DeliveryJankObserver(
    window: Window,
    private val record: (Boolean, Long) -> Unit
) {
    private val stats = JankStats.createAndTrack(window) { frame ->
        // OnFrameListener must return FAST.
        // Do not allocate JSON, write disk, send network here.
        record(frame.isJank, frame.frameDurationUiNanos)
    }

    fun setEnabled(enabled: Boolean) {
        stats.isTrackingEnabled = enabled
    }
}
~~~

**Mẫu code phụ thuộc phiên bản JankStats;** verify signature `createAndTrack`/`FrameData` và lifecycle Window trong project. Callback xử lý quá lâu có thể **gây chính jank đang đo**. Nên đưa thông tin vào một buffer giới hạn/atomic aggregate nhẹ, **sao chép giá trị cần dùng**, xử lý batch phía sau; tài liệu JankStats cảnh báo object `FrameData` có thể **được tái sử dụng sau callback**. Không giữ reference tới `FrameData` để dùng bất đồng bộ. [Android JankStats](https://developer.android.com/topic/performance/jankstats).

### 12.2. Gắn state có ích, không gắn PII

~~~text
UI performance state:
  screen = orders_list
  action = fling
  layout = compact
  cache = warmed
  account_scope = A (synthetic diagnostic category only)
  item_count_bucket = 201-500

Do NOT attach:
  accessToken, orderId=73 from real users,
  raw URI, thumbnail file path, delivery address.
~~~

Với production, even `account_scope=A` cũng chỉ là fixture; dùng **category `signed_in`/`account_switch`** hoặc opaque sanitized grouping thay vì lưu định danh người thật. JankStats per-window data cần gắn đúng screen/route và event. App đa cửa sổ/multi-scene cần phân biệt từng Window; bỏ tracking khi không cần để giảm overhead/battery.

## 13. Android CPU Profiler, StrictMode và dấu vết truy CPU/I/O chính xác

Khi Perfetto cho thấy main có 42 ms busy trong một `BindRow` section:
- **Sampling CPU profiler**: xem call tree/flame chart, functions tốn mẫu; không dùng sample count như wall-time tuyệt đối nếu sampling bias.
- **Instrumented method tracing**: nhiều chi tiết hơn nhưng overhead cao; so với baseline/profiler-off để không tạo false regression.
- **StrictMode (debug)**: phát hiện disk reads/writes/network trên main thread (tùy policy); log vi phạm **không tự đo một frame trễ**.
- **System Trace**: chỉ main thread và worker thực thi ra sao, GC, binder/locks/scheduling gaps.
- **Memory profiler**: allocations/GC pause và bitmap retention.
- **GPU rendering tools/FrameTimeline**: nếu CPU path không giải thích present delay.

### 13.1. StrictMode cho build phát triển, không bật penaltyDeath tùy tiện

~~~kotlin
import android.os.StrictMode

fun enableDebugMainThreadPolicy() {
    val oldPolicy = StrictMode.getThreadPolicy()

    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder(oldPolicy)
            .detectDiskReads()
            .detectDiskWrites()
            .detectNetwork()
            .penaltyLog()
            .build()
    )

    // In a controlled test, restore oldPolicy in teardown.
    // Do not globally use this on users' release builds
    // without an explicit observability/product policy.
}
~~~

Nếu code này được gọi trên background thread, nó thiết lập thread policy **của background thread** chứ không tự giám sát main. Đặt đúng main trong debug/diagnostic startup. `StrictMode` không cho bạn biết lock owner của mutex tùy ý; cần trace stacks và synchronization logs. Đừng “tắt StrictMode cho xanh” rồi coi UI đã hết frame jank.

### 13.2. Thêm trace section ngắn và kín dữ liệu

~~~kotlin
import android.os.Trace

fun <T> tracedSection(
    name: String,
    block: () -> T
): T {
    Trace.beginSection(name)
    return try {
        block()
    } finally {
        Trace.endSection()
    }
}

// In app:
// tracedSection("Delivery/BindOrderRow") {
//     bindPreformattedOrderRow(row)
// }
~~~

**Không** đưa customer name, raw order ID, file path vào `name`; trace sections có thể xuất hiện trong bugreports chia sẻ. Bọc đúng đoạn cần đo, tránh tự xây hàng ngàn dynamic section names. Có overhead, nên xác định cấu hình capture. `Trace.endSection()` trong finally bảo vệ trace scope khi throw; async operation cần API/trace correlation riêng, không giả một section sync chứa cả network wait sau khi block trả về.

## 14. Compose: nhận biết recomposition vô ích và công việc nặng trong `LazyColumn`

Trên Jetpack Compose, thay đổi state có thể kích hoạt **recomposition**, measurement/layout/draw. Recomposition là hoạt động **bình thường**, không phải mọi lần recomposition đều là bug. Vấn đề nằm ở **state được đọc quá rộng**, item identity không ổn định, expensive work trong composition, layout lồng nhiều tầng hoặc decode bitmap/format trong scroll.

### 14.1. Anti-pattern thường thấy

~~~kotlin
@Composable
fun OrdersScreenBad(orders: List<Order>) {
    val sorted = orders.sortedByDescending {
        expensiveParseTimestamp(it.timestampText)
    }

    LazyColumn {
        items(sorted) { order ->
            // Wrong: data decode/format can be expensive here.
            val thumb = decodeFullImage(order.proofFilePath)
            OrderRow(
                order = order,
                thumbnail = thumb
            )
        }
    }
}
~~~

Đoạn minh họa **không định nghĩa `Order`/`OrderRow`**, không dùng làm mã có thể copy nguyên vào project. Lỗi thiết kế:
- sort/parse mỗi lần composable bị gọi;
- không có stable `key` và `contentType`, item identity dễ bị đánh tráo;
- decode full image lúc bind, có thể block main hoặc tốn memory;
- nếu `OrderRow` nhìn toàn bộ state/global clock, thay đổi nhỏ cũng khiến nhiều rows recomposition;
- không cancel image load khi row rời viewport/account switch.

### 14.2. Mẫu có đường dữ liệu rõ

~~~kotlin
@Composable
fun OrdersScreen(
    rows: List<OrderRowUi>,
    onOpen: (Long) -> Unit
) {
    // rows: pre-sorted, preformatted immutable UI models
    // produced by ViewModel/repository off the frame path.
    LazyColumn {
        items(
            items = rows,
            key = { it.id },
            contentType = { "delivery-order" }
        ) { row ->
            OrderRow(
                title = row.title,
                thumbnailState = row.thumbnailState,
                onClick = { onOpen(row.id) }
            )
        }
    }
}
~~~

Mã minh họa cần import `androidx.compose.foundation.lazy.items` và các types định nghĩa trong dự án. **Stable keys phải unique trong list**, đặc biệt khi đổi account: nếu A/B có `id=73` trong hai tenant khác nhau, key nên gắn **tenant/owner namespace** hoặc reset list state theo session epoch. Không dùng dữ liệu A làm placeholder tạm cho B chỉ để tránh flash trắng. `contentType` giúp reuse những item có structure tương tự nhưng không thần kỳ khắc phục decode/network.

### 14.3. Đúng nơi dùng `derivedStateOf`

~~~kotlin
@Composable
fun ScrollToTopIndicator() {
    val listState = rememberLazyListState()
    val showButton by remember {
        derivedStateOf {
            listState.firstVisibleItemIndex > 0
        }
    }
    // Use same listState with LazyColumn(state = listState).
    // UI only needs to update when boolean changes.
    if (showButton) {
        ScrollToTopButton()
    }
}
~~~

**Đây là mẫu sử dụng state**, không phải màn hoàn chỉnh: phải nối `listState` vào LazyColumn thật. Tài liệu Compose mới có `computedStateOf` cho một số use case ở phiên bản runtime mới; không gọi nó nếu project chưa hỗ trợ. `derivedStateOf` hữu ích khi **input scroll thay đổi nhanh nhưng output boolean ít đổi**, song caching không tự miễn phí; đừng quấn mọi getters đơn giản trong derived state nếu không cần. [Compose performance](https://developer.android.com/develop/ui/compose/performance).

### 14.4. Tách ba pha tối ưu

1. **Data:** sort/format/sanitize trước khi render, memoize theo input/locale và cancellation; không copy 300 files vào UI.
2. **Composition:** stable keys/immutable state, item contentTypes, tránh đọc pixel offset ở root composition.
3. **Measure/draw:** không đo layout đi đo lại vô ích, tối ưu modifier/graphics; đo đúng phase thay vì đổ mọi jank cho recomposition.

**Mọi tối ưu cache có khóa account/tenant/session epoch.** Nếu chỉ cache thumbnail theo `orderId` mà B có ID trùng A, có thể gây **privacy leak**. Không đổi tính đúng đắn để lấy P95 nhỏ hơn.

## 15. RecyclerView và Android Views: binding, layout và recycling

Views có những điểm nghẽn tương đương nhưng cơ chế khác Compose:

| Điểm nóng | Biểu hiện trace | Hướng tối ưu có kiểm soát |
| --- | --- | --- |
| `onBindViewHolder` parse JSON/Date | CPU main per row tăng theo số item | Precompute display models, async parse |
| Decode bitmap full size | Allocations/GC và main busy | Downsample theo view bounds, cache & async decode |
| `notifyDataSetChanged()` lặp | Rebind/layout toàn list | DiffUtil/ListAdapter và granular updates |
| Layout nesting sâu | Measure/layout dài | Giảm nested containers, kiểm overdraw |
| Scroll listener gọi DB | I/O/lock main | DB worker, stream state, không sync join |
| Mỗi row thêm listener không reset | Sai handler/recycled state | Bind toàn bộ observable state theo ID/owner |
| Image request sống sau recycled row | Hiển thị ảnh nhầm item | Cancel/check stable item key khi completion |
| Animations/ItemAnimator dày | CPU/render GPU spikes | Giảm transitions khi không cần, tôn trọng reduce motion |

### 15.1. Một lỗi tối ưu có thể thành lỗi dữ liệu

Nếu ViewHolder của A giữ `proof-73`, rồi B login và list mới bind lại nhưng image request callback của A đến sau, ảnh A có thể **render vào row B**. Không giải quyết bằng cách “tắt animation” mà bỏ callback validation:
- request key gồm account/tenant + item identity;
- cancel outstanding image request khi recycle/session switch;
- trước khi set image, so current binding token/session epoch;
- revoke/clear account-scoped memory/disk cache theo policy;
- backend vẫn phải kiểm authorization cho request của B.

Performance và privacy phải được test **đồng thời** trên user journey A→B.

## 16. Image pipeline cho 18 MiB proof: decode, downsample, cache, disk

**18 MiB kích thước file** không đồng nghĩa RAM bitmap là 18 MiB. Nếu ảnh nén 4000×3000 và decode sang RGBA 4 byte/pixel, vùng pixel chưa tính overhead có thể là:

\[
4000 \times 3000 \times 4 = 48\,000\,000 \text{ byte}
\approx 45{,}78 \text{ MiB}.
\]

Chưa kể bộ đệm decode, texture GPU, các bản resize và cache; nhiều row cùng decode sẽ tăng áp lực memory/GC. Nếu chỉ hiện thumbnail 120×120 px, giải mã full-size mỗi frame là lãng phí.

### 16.1. Biện pháp đúng boundary

- **Thumbnail:** chỉ load kích thước hiển thị cần, downsample/scale ở image pipeline; async decode **không chạy trong bind/body**.
- **Full proof:** chỉ mở phiên xem chi tiết khi user yêu cầu và có quyền, stream/limit MIME+bytes, kiểm corrupt/permission revoked.
- **Cache keys:** gắn account/tenant, media revision, requested size; không reuse A image vào B.
- **Memory budget:** giới hạn cache, cancel requests khi row offscreen, kiểm GC/allocation peaks.
- **Disk:** staged proof và thumbnails có policies/lifecycle khác; đừng xóa file offline gốc chỉ để giảm memory.
- **OS media API:** system Photo Picker/ContentResolver grant có lifetime; nếu nghiệp vụ cần offline lâu dài, app cần owned copy với kiểm tra quyền/kích thước.
- **Low storage:** atomic file/metadata update; không tạo empty proof hoặc báo upload thành công khi file thiếu.
- **Background:** WorkManager/iOS background transfers không upload thumbnail duplicate 300 lần và không giữ CPU lock không cần thiết.

### 16.2. Đo đạc cần trả lời

1. CPU thời gian decode/resize là bao nhiêu? Đo ở trace section **ngoài main**.
2. Một frame janky có trùng lúc GC pause/bitmap allocation không?
3. Memory peak do nhiều full bitmaps có giảm sau xuống thumbnail không?
4. Có texture upload GPU hay overdraw làm frame vẫn late sau khi chuyển decode background?
5. File checksum của `proof-73` có không đổi; bản gốc có bền qua process death?
6. Account B có bao giờ thấy thumbnail A sau cache reuse hoặc async callback không?

**Không “tối ưu” bằng giảm chất lượng proof nghiệp vụ hoặc xóa ảnh trước khi upload thành công.**

## 17. Android scheduling: WorkManager, IO pool và ưu tiên tương tác

Một số jank xuất hiện khi app đồng thời:
- cuộn 300 item;
- import proof/parse JSON;
- WorkManager upload `op-73` sau khi hồi mạng;
- giải mã ảnh/ghi thumbnail cache;
- viết SQLite transaction;
- xử lý account switch/logout.

**WorkManager** phù hợp tác vụ bền theo constraints và chính sách OS, **không hứa chạy đúng giây**. Nhưng khi nó chạy, code worker có thể chiếm CPU/IO/lock; cần giới hạn concurrency/chia batch/yield và tránh giữ transaction/lock khi làm network. Nếu UI chờ worker trong main qua `runBlocking`/`Future.get()`, chính client app đang block UI, không thể đổ cho WorkManager.

### 17.1. Kotlin: chuyển sắp xếp nặng khỏi main theo dispatcher được inject

~~~kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext

data class OrderSummary(
    val id: Long,
    val accountScope: String,
    val timestampMillis: Long
)

class OrderListPreparer(
    private val cpuDispatcher: CoroutineDispatcher
) {
    suspend fun prepare(
        orders: List<OrderSummary>,
        activeScope: String
    ): List<OrderSummary> {
        // Snapshot immutable input supplied by repository.
        return withContext(cpuDispatcher) {
            orders.asSequence()
                .filter { it.accountScope == activeScope }
                .sortedWith(
                    compareByDescending<OrderSummary> {
                        it.timestampMillis
                    }.thenBy { it.id }
                ).toList()
        }
    }
}
~~~

Ví dụ `withContext` đưa CPU transform ra dispatcher injected (production có thể `Dispatchers.Default`), test dùng `TestDispatcher`; không tự cấp quyền account từ filter này — **backend authorization và storage isolation vẫn bắt buộc**. Tránh khởi chạy 300 coroutines cho 300 rows nếu một task batch được tối ưu tốt hơn; đo CPU/memory thực. Trong UI, cập nhật state trên đúng main thread khi kết quả hợp lệ với current session epoch. Một `withContext` chỉ giải quyết CPU transform, không tự xử lý stale callback.

### 17.2. Main thread không được “busy wait” đợi async

~~~kotlin
// BAD in UI lifecycle/callback:
runBlocking {
    val rows = repository.loadOrders()
    render(rows)
}

// BETTER skeleton in a lifecycle-aware UI model:
viewModelScope.launch {
    val rows = repository.loadOrders()
    // suspend without blocking Main; verify current session
    // before updating state.
    uiState.value = stateFor(rows)
}
~~~

**Lưu ý:** `repository.loadOrders()` phải tự thực hiện blocking Room/network/file operations ngoài main hoặc sử dụng asynchronous APIs đúng; chỉ có `launch` không tự chuyển code CPU/blocking ra background. `viewModelScope` cancellation quan trọng khi ViewModel clear; với account switch, thêm epoch/owner guard để ngăn callback A hiển thị vào B.

## 18. iOS Instruments: Time Profiler, Hangs và Animation Hitches

Trên iOS, Xcode Instruments giúp phân biệt **main thread không phục vụ event** và **frame của animation/scroll không đạt giờ hiển thị**. Apple mô tả hai hướng phân tích: **hang** khi main run loop có chu kỳ bận/quá lâu và **hitch** khi commit/render không kịp lịch chuyển động. [Apple: Improving app responsiveness](https://developer.apple.com/documentation/xcode/improving-app-responsiveness).

### 18.1. Quy trình đo trên iPhone/iPad

1. **Chọn đúng build**: release/profile build của Delivery với archive/dSYM phù hợp, không chỉ SwiftUI previews/debug simulator.
2. **Chọn device/OS**: iPhone physical D60 hoặc D120 theo display mode thực; ghi iOS build, thermal, Low Power Mode.
3. **Chuẩn hóa journey**: 300 đơn synthetic, cache cold/warm phân thành nhánh riêng, vuốt danh sách 10 lượt theo script.
4. Mở **Instruments → Time Profiler hoặc Animation Hitches**; trên phiên bản phù hợp có track **Hangs** cùng CPU profiling.
5. Trigger đúng interaction và đánh dấu **User Event** (tap/scroll), xem main run loop busy period/hang timestamps.
6. Với Animation Hitches, mở các tracks **Commits, Renders, GPU, Frame Lifetimes** để phân biệt nơi bị trễ.
7. Với Time Profiler, mở call tree của **main thread** tại khoảng đó; nếu main không bận CPU nhưng bị block, xem synchronization/thread wait (không suy từ toàn CPU %).
8. Thêm signposts app có tên ít dữ liệu, so với frame/actor task; không bật logging nặng trên critical path.
9. Đo lại **trên cùng device/build condition** trước và sau fix; lưu raw trace, P95/hitch rate và trạng thái correctness.

Công cụ Hangs có thể báo các **khoảng không phản hồi** theo ngưỡng mà tool dùng; tài liệu Apple nêu một số cơ chế bắt đầu cảnh báo ở khoảng **250 ms**, không đồng nghĩa “dưới 250 ms chắc chắn mượt” — scroll hitches có thể nhận thấy sau **một refresh interval 8–16 ms**. [Apple: Understanding hangs](https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app).

### 18.2. Diễn giải busy vs blocked trong Time Profiler

| Quan sát trên main | Kết luận bước đầu | Bằng chứng tiếp cần |
| --- | --- | --- |
| Call stacks đầy `OrderFormatter.sort`/`JSONDecoder` | CPU busy trên main | Sample count/time, input size, move compute |
| Main chờ `dispatch_semaphore_wait` | Blocked chờ resource | Thread owner, network/database đang giữ gì |
| Main chờ lock actor/NSLock | Priority inversion hoặc scope lock quá rộng | QoS/owner thread, lock graph |
| Main idle/sleep, hitch trên render | GPU/render-bound hoặc display pacing | Animation Hitches render/GPU tracks |
| Main busy 60ms do 300 state changes | Commit hitch | Check diff updates, view body/layout |
| CPU process cao do background uploads | Contention/thermal, chưa chắc main busy | Main sched slices vs worker usage |
| Memory burst lúc ảnh full-res | Allocations/pressure | Allocations, VM Tracker, ImageIO decode |
| Jank chỉ sau tab switching | Layout reinit/scene state | Hangs/commit timeline, state lifecycle |

**Không** ép mọi trường hợp vào “CPU slow”. Apple nêu main có thể không phản hồi vì **bận chạy code** hoặc **bị chặn chờ một tài nguyên/system call**. Ưu tiên xác định đúng nhóm rồi mới thiết kế sửa.

## 19. iOS hitch: tìm giai đoạn commit hay render

Theo Apple, pipeline có thể được nhìn ở ba mốc: app cần hoàn tất **commit** để render server có đủ dữ liệu; render server chuẩn bị và GPU render; sau đó frame phải sẵn trước **presentation time**. Nếu app commit trễ, đó là **commit hitch**; nếu render server/GPU trễ, đó là **render hitch**. [Apple: Understanding hitches](https://developer.apple.com/documentation/xcode/understanding-hitches-in-your-app).

### 19.1. Hai synthetic timelines không được cộng gộp

~~~text
CASE C — COMMIT HITCH, iPhone display 120Hz
t=100.0ms gesture update
t=100.8ms SwiftUI body computes row formats (main)
t=112.0ms body/layout ends
t=113.0ms app commit completes — late for its deadline
t=115.0ms render work can begin
Expected frame missed; scroll hitches

CASE R — RENDER HITCH, separate run (not continuation)
t=200.0ms gesture update
t=202.0ms app commit completes on time
t=202.5ms GPU blur/shader and texture upload begins
t=220.0ms render work completes too late
Expected frame missed despite responsive main
~~~

Mốc thời gian đều **giả định**; một trace Instruments thực cần xác nhận commit deadline và present time, không chỉ nhìn số `t` và tự phán đoán late. **Case C và Case R độc lập**: không cộng main 12 ms trong C với GPU 17,5 ms trong R để tính một frame 29,5 ms.

### 19.2. Sửa đúng từng dạng

**Commit hitch**:
- Giảm synchronous work trong `body`/`layoutSubviews`/cell configuration; precompute/sort ngoài MainActor.
- Tránh publish quá nhiều independent state updates; coalesce/batch khi contract cho phép.
- Dùng lazy views/cells và stable identity; giảm view invalidation và costly size measurement.
- Đưa decode/disk/JSON/format nặng khỏi main; cập nhật kết quả có account/epoch guard.

**Render hitch**:
- Kiểm overdraw, blend/blur, shadows, masks, layer compositing, image sizes/textures.
- Downsample proof/thumbnails, tránh upload full-resolution textures 300 row cùng lúc.
- Profile GPU/render server trong Instruments; không tự giả GPU bottleneck là do `Task.sleep`.
- Giảm hiệu ứng không cần, vẫn tôn trọng accessibility **Reduce Motion** mà không xóa nội dung.

Cả hai trường hợp đều phải test **đúng UI/ảnh, đúng account, checksum/authorization**. Không “fix” bằng cách bỏ hàng dữ liệu, giảm số row còn 20 khi requirement là 300.

## 20. SwiftUI: một `body` nhẹ và state update có phạm vi

Một SwiftUI `body` có thể được đánh giá lại nhiều lần. Việc tính toán trong `body` nên **nhanh và không có side effects**; đừng đọc 18 MiB từ disk, decode full-res hoặc sort 300 item ở đó.

### 20.1. Anti-pattern: đọc file và sort trong View

~~~swift
import SwiftUI
import Foundation

// ANTI-PATTERN — minh họa, không dùng trong production.
struct OrdersScreenBad: View {
    let orders: [OrderDTO]

    var body: some View {
        let sorted = orders.sorted {
            expensiveParse($0.timestampText) >
            expensiveParse($1.timestampText)
        }

        return List(sorted, id: \.id) { order in
            let bytes = try? Data(
                contentsOf: order.fullProofURL
            )
            Text("\(order.title): \(bytes?.count ?? 0)")
        }
    }
}
~~~

**Vấn đề:** sort/parse có thể lặp mỗi lần state invalidation; `Data(contentsOf:)` là I/O đồng bộ và có thể đọc cả file 18 MiB trên main trong lúc người dùng scroll; danh sách bị gắn vào các file có thể bị revoke/đổi account; không có downsampling, không có cache/cancellation. Với Swift Strict Concurrency, các SDK có thêm yêu cầu isolation; không copy toàn bộ anti-pattern vào project.

### 20.2. Model UI đã chuẩn bị, list lazy theo identity

~~~swift
import SwiftUI

struct OrderRowUI: Identifiable, Sendable {
    let id: String // e.g. "tenantA/order73/revision8"
    let title: String
    let timestampText: String
    let thumbState: ThumbnailState
}

enum ThumbnailState: Sendable {
    case placeholder
    case ready
    case unavailable
}

struct OrdersScreen: View {
    let rows: [OrderRowUI]
    let onOpen: (String) -> Void

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 8) {
                ForEach(rows) { row in
                    Button {
                        onOpen(row.id)
                    } label: {
                        HStack {
                            ThumbnailPlaceholder(
                                state: row.thumbState
                            )
                            VStack(alignment: .leading) {
                                Text(row.title)
                                Text(row.timestampText)
                            }
                        }
                    }
                }
            }
        }
    }
}
~~~

**Template này chưa định nghĩa `ThumbnailPlaceholder` hoặc image pipeline**, nên không phải app build độc lập. `OrderRowUI.id` phải **unique và stable đúng account/tenant**, không phải raw order number nếu có nguy cơ ID trùng giữa hai accounts. `LazyVStack` giúp chỉ tạo views khi gần viewport nhưng không khắc phục mọi cost; phải đo số state changes, body/layout time và async thumbnail pipeline.

### 20.3. Không suy `@MainActor` nghĩa là một task “luôn nhẹ”

Trong Swift Concurrency, `@MainActor` giúp serialize quyền truy cập state/UI trên main actor, **không có nghĩa mọi closure trên MainActor chạy nhanh**. Ví dụ sau vẫn block main nếu file lớn:

~~~swift
@MainActor
func loadProofBad(url: URL) {
    // Synchronous disk I/O on MainActor — bad for frame budget.
    let bytes = try? Data(contentsOf: url)
    updateUI(bytes)
}
~~~

Một `Task { }` được khởi tạo trong context MainActor có thể **kế thừa actor context**; đặt CPU decode sync vào Task như vậy có thể vẫn chặn main. Cần service non-MainActor/actor riêng, API async thực sự (hoặc executor phù hợp), sau đó **cập nhật state trên main** và kiểm owner/session epoch. Không dùng `Task.detached` tràn lan để né actor isolation: detached task mất structured cancellation/priorities và dễ sống quá account session.

## 21. Swift actor: chuẩn bị dữ liệu list ngoài MainActor với session fence

Mẫu sau tách **pure CPU transform** khỏi MainActor, giữ data dạng `Sendable` và chỉ publish nếu session epoch vẫn hợp lệ.

~~~swift
import Foundation
import Combine

struct OrderDTO: Sendable {
    let id: String
    let ownerAccount: String
    let epochSeconds: Int64
    let title: String
}

struct PreparedOrderRow: Identifiable, Sendable {
    let id: String
    let title: String
    let timestamp: Int64
}

actor OrderRowBuilder {
    func prepare(
        _ orders: [OrderDTO],
        for account: String
    ) -> [PreparedOrderRow] {
        orders
            .filter { $0.ownerAccount == account }
            .sorted {
                if $0.epochSeconds == $1.epochSeconds {
                    return $0.id < $1.id
                }
                return $0.epochSeconds > $1.epochSeconds
            }
            .map {
                PreparedOrderRow(
                    id: $0.id,
                    title: $0.title,
                    timestamp: $0.epochSeconds
                )
            }
    }
}

@MainActor
final class OrdersViewModel: ObservableObject {
    @Published private(set) var rows: [PreparedOrderRow] = []

    private let builder = OrderRowBuilder()
    private(set) var currentAccount = ""
    private(set) var sessionEpoch = 0

    func activate(account: String) {
        sessionEpoch += 1
        currentAccount = account
        rows = [] // never show stale A rows to B
    }

    func refresh(from orders: [OrderDTO]) {
        let requestEpoch = sessionEpoch
        let account = currentAccount

        Task { // inherits MainActor; suspends at actor call
            let prepared = await builder.prepare(
                orders, for: account
            )
            guard requestEpoch == sessionEpoch,
                  account == currentAccount else {
                return // old completion after account switch
            }
            rows = prepared
        }
    }
}
~~~

**Đây là model minh họa**, chưa có cancellation handle/DB/service IO/image pipeline hay auth server. Gọi `await builder.prepare` là **nonblocking actor hop** khi công việc được thực thi ở actor builder riêng (không MainActor); còn nếu thực hiện sort trước `await` ngay trong `refresh`, nó vẫn chặn main. Cần giới hạn refresh jobs, cancel stale tasks và cân nhắc actor backlog nếu 300 updates liên tục; đo Instruments trước/sau. Sửa performance **không được làm mất session fencing**.

### 21.1. Bài test logic độc lập frame profiler

~~~swift
import XCTest

final class OrderRowBuilderTests: XCTestCase {
    func testOnlyActiveAccountRowsArePrepared() async {
        let builder = OrderRowBuilder()
        let input = [
            OrderDTO(id: "A/73", ownerAccount: "A",
                     epochSeconds: 200, title: "73"),
            OrderDTO(id: "B/91", ownerAccount: "B",
                     epochSeconds: 300, title: "91")
        ]

        let rows = await builder.prepare(input, for: "B")
        XCTAssertEqual(rows.map(\.id), ["B/91"])
    }

    func testStableSortByTimestampThenId() async {
        let builder = OrderRowBuilder()
        let input = [
            OrderDTO(id: "A/74", ownerAccount: "A",
                     epochSeconds: 200, title: "74"),
            OrderDTO(id: "A/73", ownerAccount: "A",
                     epochSeconds: 200, title: "73")
        ]

        let rows = await builder.prepare(input, for: "A")
        XCTAssertEqual(rows.map(\.id), ["A/73", "A/74"])
    }
}
~~~

Hai tests xác nhận **functional correctness**, không chứng minh frames đã mượt. Phải thêm Instruments/Macrobenchmark tests riêng, vì test actor trên simulator không đo GPU render. Các IDs là dữ liệu synthetic, không chứa PII.

## 22. UIKit: cell reuse và image requests không để callback cập nhật sai row

Với `UITableView`/`UICollectionView`, các nguồn giật thường thấy:
- `cellForRowAt` / `cellForItemAt` làm formatting, JSON decode, Core Data fetch, disk read.
- `layoutSubviews` hoặc Auto Layout constraints thay liên tục khiến layout passes kéo dài.
- Gọi `reloadData` toàn bảng cho mỗi token upload progress thay vì update cell cần thiết.
- Tạo/giải phóng ảnh lớn liên tiếp khi scroll, thiếu reuse caching.
- Prefetch không có cancellation khi rời viewport; image callback tới sau khi cell đã reused.
- Dùng diffable data source snapshot sai identity, gây nhiều animations/invalidations.

### 22.1. Mẫu UIKit quy ước binding token (pseudocode)

~~~swift
// Pseudocode: no real library is implied.
func bind(cell: OrderCell, model: OrderRowUI,
          owner: String, epoch: Int) {
    cell.cancelImageRequest()
    cell.bindingKey = "\(owner)/\(epoch)/\(model.id)"
    cell.showPlaceholder()

    imageLoader.fetchThumbnail(
        key: cell.bindingKey,
        targetSize: cell.thumbnailSize
    ) { [weak cell] result in
        Task { @MainActor in
            guard let cell,
                  cell.bindingKey ==
                    "\(owner)/\(epoch)/\(model.id)" else {
                return
            }
            cell.applyImage(result)
        }
    }
}
~~~

Đoạn này **là pseudocode**, không có class `OrderCell`/`imageLoader`; khi triển khai:
- container ownership của cell và request token cần kiểm toàn vòng đời;
- không để callback A chạm UI B sau session switch;
- image loader phải xác thực cache/tenant key và API server auth;
- muốn test frame time, không dừng ở test token correctness; cần Instruments Animation Hitches trên physical;
- chỉ thực hiện UI mutation trên main; heavy decode phải xong trước đó.

Nếu benchmark giảm jank sau khi tắt validation account, **đó là sửa sai**. Dùng precomputed token/epoch check nhẹ trên main thay vì loại bỏ validation.

## 23. iOS ImageIO/Core Graphics, memory, GPU và downsampling

Trên iOS cũng như Android, kích thước file ảnh nén và kích thước bitmap trong RAM **khác nhau**. 4000×3000 RGBA 32-bit cần khoảng **48.000.000 byte ≈45,78 MiB** cho pixel buffer, chưa tính intermediates và GPU textures. Khi 10 cells cùng decode bản full-size, RAM/thermal và render/scroll sẽ xấu dù mạng nhanh.

### 23.1. ImageIO thumbnail với kích thước đích, chạy ngoài main

~~~swift
import Foundation
import ImageIO
import CoreGraphics

enum ThumbnailError: Error {
    case invalidSource
    case couldNotDecode
}

func decodeThumbnail(
    fileURL: URL,
    maxPixel: Int
) throws -> CGImage {
    guard maxPixel > 0 else {
        throw ThumbnailError.invalidSource
    }
    guard let source = CGImageSourceCreateWithURL(
        fileURL as CFURL,
        nil
    ) else {
        throw ThumbnailError.invalidSource
    }

    let opts: [CFString: Any] = [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: maxPixel,
        kCGImageSourceShouldCacheImmediately: true
    ]
    guard let image = CGImageSourceCreateThumbnailAtIndex(
        source, 0, opts as CFDictionary
    ) else {
        throw ThumbnailError.couldNotDecode
    }
    return image
}
~~~

**Quan trọng:** hàm đồng bộ này **vẫn tốn I/O/CPU**; phải gọi từ **worker actor/executor thích hợp**, không trực tiếp trong SwiftUI `body` hoặc UIKit `cellForRowAt` trên main. Ứng dụng production cần kích thước pixel theo display scale, policy MIME/size, bảo vệ file URL security scope, owner/tenant access, cancellation và memory cache. Với Swift concurrency strict, kiểu `CGImage` không mặc định được gửi qua mọi actor tùy SDK; cần thiết kế transfer object/actor-safe wrapper theo compiler warnings và gắn UI update đúng MainActor. Không khẳng định ví dụ này tự tạo một pipeline async hoàn chỉnh.

### 23.2. Các nguyên nhân render-bound dù decode đã nằm ngoài main

- Texture upload GPU của ảnh mới vẫn tốn thời gian ngay trước presentation.
- Blur/shadow/mask trong hàng trăm cells gây compositing/offscreen rendering.
- Layer transformations/geometry changes quá dày làm render server xử lý nặng.
- Main commit event đến kịp nhưng render thread/GPU không kịp -> **render hitch**.
- Memory pressure có thể dẫn tới jetsam (iOS) hoặc GC/OOM (Android); không có một trace CPU duy nhất đủ.
- Thermal throttling sau nhiều vòng scroll thay CPU/GPU clocks; cần cùng thermal condition khi so before/after.

## 24. Hangs vì lock, priority inversion và blocking APIs trên iOS

Apple có **Thread Performance Checker** để phát hiện một số vấn đề về **priority inversion** khi luồng ưu tiên cao đợi luồng ưu tiên thấp giữ resource. Một số API `dispatch_semaphore_wait`/`dispatch_group_wait` hoặc locks gọi trên main khiến UI không phản hồi; nếu worker bị delay thêm bởi QoS, main hang càng rõ. [Apple: Diagnosing performance issues early](https://developer.apple.com/documentation/xcode/diagnosing-performance-issues-early).

### 24.1. Anti-pattern và nguyên tắc xử lý

~~~swift
// BAD: synchronous wait blocks main run loop.
@MainActor
func waitForReceiptBad(group: DispatchGroup) {
    group.wait()
    updateReceiptBadge()
}
~~~

~~~swift
// BETTER design sketch: async API that suspends, not blocks.
// This is pseudocode; repository must truly be asynchronous.
@MainActor
func refreshReceiptBadge() async throws {
    let receipt = try await repository.fetchReceipt()
    guard receipt.sessionEpoch == currentSessionEpoch else {
        return
    }
    updateReceiptBadge(receipt)
}
~~~

Một `await` **không tự động khiến phần trước/sau nó rẻ**. `repository.fetchReceipt()` nếu tự gọi `Data(contentsOf:)` hoặc sync network trên MainActor vẫn gây hang. Đừng sửa bằng tăng watchdog timeout (OS không cho tùy ý). Hãy kiểm main thread state trong Time Profiler/Hangs cùng worker QoS và lock ownership, giảm lock scope, không giữ mutex qua network, chuyển sang structured async completion đúng.

## 25. Thời điểm người dùng nhìn thấy jank: input latency khác animation hitch

Trong bài, Delivery có hai journey:

1. **Tap “Gửi”** và thấy nút chuyển sang “Đang gửi”: đây là **tương tác rời rạc**, phù hợp đo **input-to-visible-feedback latency**, main-thread hang, error UX.
2. **Kéo danh sách đơn 300 item**: đây là **chuyển động liên tục**, phù hợp đo **frame pacing, missed deadlines, hitch rate, P95/P99**.

Nếu HTTP upload 2 giây nhưng ngay khi tap UI chuyển trạng thái nhanh và scrolling vẫn mượt, đó **không tự là main hang**. Nếu app khóa main 200 ms trước khi hiện “Đang gửi”, user cảm nhận chậm dù backend xử lý nhanh. Nếu animation đi qua nhiều frame missed deadlines nhưng phản hồi tap đầu nhanh, đó là jank/hitch cần tối ưu riêng.

### 25.1. Không tối ưu responsiveness bằng cách gian lận UX

- Không lập tức hiển thị “Đã gửi thành công” trước khi backend commit `BB-73`; hãy dùng “Đang gửi/Chờ đồng bộ” đúng state.
- Không xóa nhãn offline/stale chỉ để màn đơn giản hơn; privacy và error handling vẫn đúng.
- Không bỏ accessibility semantics hoặc Dynamic Type để giảm layout.
- Không hiển thị ảnh A trong UI B từ cache trong lúc thumbnail B đang tải.
- Không suppress frame measurements ở thời điểm nặng rồi báo không jank; mục tiêu phải có coverage journey thật.
- Không ép màn 120Hz xuống 30Hz chỉ để giảm “missed frames” mà không xét UX/product policy.
- Không tắt logging/error reporting cần thiết chỉ để tăng benchmark score; tối ưu instrumentation overhead hợp lý.

Một fix được chấp nhận khi **frame metrics tốt hơn và invariant dữ liệu/quyền vẫn đạt**. Mỗi thay đổi về caching, prefetch, async reload hoặc threading có thể tạo race mới, cần regression test song hành.

## 26. Định lượng: phân vị, tỷ lệ frame vượt budget và hitch ms/s

**Không đo lường bằng mắt rồi gắn nhãn “đã tối ưu”.** Performance review cần cả phân phối, tail latency, môi trường và đúng đơn vị. Ví dụ **20 frame CPU durations giả định** (ms), đã sắp tăng dần:

~~~text
S = [7, 8, 8, 9, 9, 10, 10, 11, 11, 12,
     12, 13, 14, 15, 16, 17, 20, 22, 34, 45]
n = 20
~~~

Dùng **nearest-rank percentile** cho bài này: \(P_q = S_{\lceil qn\rceil}\), vị trí đánh số từ 1. Các công cụ benchmark có thể dùng cách ước lượng/interpolation khác; khi so report phải **ghi method của tool**, không dùng công thức minh họa rồi cáo buộc số công cụ sai.

| Đại lượng | Cách tính nearest rank | Kết quả |
| --- | --- | ---: |
| **P50** | Phần tử thứ ceil(0,5×20)=10 | **12 ms** |
| **P90** | Phần tử thứ ceil(0,9×20)=18 | **22 ms** |
| **P95** | Phần tử thứ ceil(0,95×20)=19 | **34 ms** |
| **P99** | Phần tử thứ ceil(0,99×20)=20 | **45 ms** |
| **Số mẫu CPU > budget 60 Hz** | `S_i > 16,67 ms` | **5/20 = 25%** |
| **Số mẫu CPU > budget 90 Hz** | `S_i > 11,11 ms` | **11/20 = 55%** |
| **Số mẫu CPU > budget 120 Hz** | `S_i > 8,33 ms` | **17/20 = 85%** |

**CẢNH BÁO CỐT LÕI:** dòng 25%/55%/85% ở đây là **tỷ lệ mẫu CPU duration vượt một budget đơn giản hóa**, **không phải measured jank rate, dropped frames hoặc FrameTimeline overrun**. Thời gian sản xuất CPU và GPU có thể pipeline/chồng lấp; deadline của framework cũng không nhất thiết bằng toàn refresh interval; muốn biết frame **thực sự trễ hiển thị**, phải đo `frameOverrunMs`/FrameTimeline hoặc presentation timestamps và định nghĩa instrument. Bài dùng bảng này để luyện **đơn vị và phép tính**, không mô tả một máy thật.

### 26.1. Mốc cải tiến và ý nghĩa của % change

Giả sử trên cùng journey/device/metric, sau fix đo **P95=19 ms** (trước 34 ms) và **P99=24 ms** (trước 45 ms). Mức giảm tương đối:

\[
\Delta P95 = \frac{34 - 19}{34}\times100\%\approx44{,}12\%
\]

\[
\Delta P99 = \frac{45 - 24}{45}\times100\%\approx46{,}67\%
\]

Đây là **chênh lệch phân vị tính trên hai mẫu synthetic**, không tự chứng minh cải tiến có ý nghĩa thống kê. Muốn báo “cải tiến thực tế” cần đủ repetitions, raw distributions, warmup, thermal control, confidence/variance và cùng metric. **Không cộng 44,12% + 46,67% thành 90,79% cải tiến tổng thể**.

### 26.2. Hitch rate trên iOS theo đơn vị Apple

Giả định trong một run Xcode Organizer/trace có tổng thời gian hitch **400 ms** trên **40 s animation**: \(400/40 = 10\ \mathrm{ms/s}\). Run khác (**độc lập**) có 900 ms tổng hitch trên 30 s animation: \(900/30 = 30\ \mathrm{ms/s}\). Theo mốc hướng dẫn Xcode Organizer hiện hành, 10 ms/s nằm vùng tốt, 30 ms/s nằm vùng nghiêm trọng. **Không** ghép hai runs thành “1.300 ms / 70 s” để báo performance của một release nếu khác device/build/animation scope.

### 26.3. Kotlin/JUnit thuần để kiểm logic tính nearest-rank

~~~kotlin
import kotlin.math.ceil
import org.junit.Assert.assertEquals
import org.junit.Test

fun nearestRank(
    samples: List<Double>,
    percentile: Double
): Double {
    require(samples.isNotEmpty())
    require(percentile > 0.0 && percentile <= 100.0)
    require(samples.all { it.isFinite() && it >= 0.0 })

    val sorted = samples.sorted()
    val index = ceil(
        percentile / 100.0 * sorted.size
    ).toInt() - 1
    return sorted[index.coerceIn(sorted.indices)]
}

fun countOverBudget(
    samples: List<Double>,
    refreshHz: Double
): Int {
    require(refreshHz > 0.0 && refreshHz.isFinite())
    val budgetMs = 1000.0 / refreshHz
    return samples.count { it > budgetMs }
}
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class FrameMathTest {
    private val durations = listOf(
        7, 8, 8, 9, 9, 10, 10, 11, 11, 12,
        12, 13, 14, 15, 16, 17, 20, 22, 34, 45
    ).map { it.toDouble() }

    @Test fun percentilesUseNearestRankPolicy() {
        assertEquals(12.0, nearestRank(durations, 50.0), 0.0)
        assertEquals(22.0, nearestRank(durations, 90.0), 0.0)
        assertEquals(34.0, nearestRank(durations, 95.0), 0.0)
        assertEquals(45.0, nearestRank(durations, 99.0), 0.0)
    }

    @Test fun budgetCountsAreOnlyHeuristics() {
        assertEquals(5, countOverBudget(durations, 60.0))
        assertEquals(11, countOverBudget(durations, 90.0))
        assertEquals(17, countOverBudget(durations, 120.0))
    }
}
~~~

Đây là **unit test cho phép tính và định nghĩa giảng dạy**, không phải test trên Android OS hay bằng chứng rằng 85% frames rớt ở D120. Một `FrameTimingMetric`/MetricKit trace sẽ có sample type, percentile calculation và deadline riêng; khi tích hợp vào CI, dùng output công cụ làm evidence chính.

## 27. Ma trận 48 tình huống phân tích main thread, frames và cuộn giật

Mỗi case dưới đây là **đầu vào và hướng kiểm mong đợi**, chưa có attempt thực thi. Nếu không nêu timeline, các ca **độc lập**; account A/tenant `org-1` có quyền đơn 73, B/`org-2` chỉ đơn 91, proof `proof-73` 18 MiB và operation `op-73`; 300 rows synthetic. Kết luận cần ghi **metric, profile, evidence, confidence, action**, không chỉ “jank/fix”.

| ID | Tình huống | Điều cần chứng minh / phân loại |
| --- | --- | --- |
| **PF-01** | D60 refresh 60Hz | Budget ideal **16,67 ms** |
| **PF-02** | D90 refresh 90Hz | Budget ideal **11,11 ms** |
| **PF-03** | D120 refresh 120Hz | Budget ideal **8,33 ms** |
| **PF-04** | D120 app thực đang ở mode 60Hz | Tính theo **current mode**, không panel maximum |
| **PF-05** | Android frame render **820 ms** | Frozen frame theo mốc >700ms, trace root |
| **PF-06** | Android scroll 18ms trên D60 | Có nguy cơ quá budget; xem deadline actual |
| **PF-07** | Android scroll 14ms trên D120 | Có nguy cơ hitch; không dùng chuẩn 16ms |
| **PF-08** | API36 `frameOverrunMs=+3` | Miss deadline theo metric; cần correlate frame |
| **PF-09** | API36 `frameOverrunMs=-2` | Headroom ~2ms theo metric; không tự là FPS |
| **PF-10** | API26 Macrobenchmark thiếu frameOverrunMs | Không tự tính zero; ghi unavailable/alternative |
| **PF-11** | Android main thread `BLOCKED` 190ms | Tìm lock owner, worker/DB transaction |
| **PF-12** | Android main thread CPU busy 42ms decode | Move/downsample, kiểm CPU vs GPU after fix |
| **PF-13** | Android main RUNNABLE nhưng không được schedule | CPU contention/thermal/scheduling trace |
| **PF-14** | Android main idle, RenderThread/GPU late | Điều tra GPU/render, không tự trách main |
| **PF-15** | Android input dispatch timeout/ANR | ANR reason/thread dump, khác slow frame |
| **PF-16** | Android StrictMode main disk warning | Đọc I/O path; không coi mọi warning là ANR |
| **PF-17** | Perfetto FrameTimeline chọn frame late | So intended/actual present/deadline với app slices |
| **PF-18** | Perfetto không có FrameTimeline trên API cũ | Ghi metric/tool thay thế, không bịa track |
| **PF-19** | JankStats callback gửi HTTP mỗi frame | Measurement gây jank; buffer nhẹ và batch |
| **PF-20** | JankStats giữ FrameData object sau callback | Sai lifetime, copy primitive values ngay |
| **PF-21** | Macrobenchmark debug vs release có chênh | Không so trực tiếp; benchmark profileable target |
| **PF-22** | P95 overrun dương, P50 âm | Tail jank; không chỉ báo median |
| **PF-23** | Compose `LazyColumn` item không stable key | Identity/bind/recomposition; thêm owner-aware key |
| **PF-24** | Compose sort 300 orders ở mỗi recomposition | Precompute UI models ngoài frame path |
| **PF-25** | Compose decode full image trong item content | Async thumbnail/downsample/cancel |
| **PF-26** | Compose scroll state đọc ở root rất thường xuyên | Derived state/defer reads khi phù hợp phiên bản |
| **PF-27** | RecyclerView `notifyDataSetChanged` mỗi progress | Diff/granular updates và measure before/after |
| **PF-28** | Recycled ViewHolder nhận callback ảnh A khi B active | Reject stale callback; privacy không được hy sinh |
| **PF-29** | DB query off main nhưng main `join` worker | Main vẫn blocked; async suspension đúng |
| **PF-30** | WorkManager upload background chiếm CPU khi scroll | Throttle/concurrency, không đòi OS dispatch đúng giây |
| **PF-31** | Proof nén 18 MiB, ảnh 4000×3000 RGBA | Pixel buffer ~45,78 MiB, đo RAM/GC |
| **PF-32** | Android bitmap decode off main nhưng GPU texture upload late | Điều tra render/GPU, không chỉ CPU |
| **PF-33** | iOS tap delay 300ms, main CPU busy | Hangs/Time Profiler, input latency |
| **PF-34** | iOS main chờ `dispatch_semaphore_wait` | Blocked hang, kiểm QoS/priority inversion |
| **PF-35** | iOS SwiftUI `body` đọc full file 18 MiB | Move IO/thumbnail outside MainActor |
| **PF-36** | iOS `Task { }` trong @MainActor tính heavy sort | Task có thể kế thừa actor, không tự background |
| **PF-37** | iOS main commit late, GPU idle | Commit hitch, kiểm layout/state/body |
| **PF-38** | iOS main commit đúng, GPU blur/texture late | Render hitch, kiểm render/compositing |
| **PF-39** | iOS Instruments báo hang nhưng không crash | Không đồng nhất hang với exception/crash |
| **PF-40** | Hitch 400ms trên 40s animation | **10 ms/s**, không phải 10% slow frames |
| **PF-41** | Hitch 900ms trên 30s animation | **30 ms/s**, cần ưu tiên theo metric guidelines |
| **PF-42** | Swift actor builder trả kết quả A sau B login | Guard epoch/account, không publish rows A |
| **PF-43** | D60 mẫu 20 CPU frames tại mục 26 | Nearest rank P50=12, P95=34, P99=45ms |
| **PF-44** | Cùng mẫu ở D60/D90/D120 | CPU>budget: 5/20, 11/20, 17/20; **không là measured jank** |
| **PF-45** | P95 34→19ms trong cùng metric/condition | Giảm ~44,12%, kiểm variance trước kết luận |
| **PF-46** | Signed RC bỏ ảnh A khỏi UI B để “mượt hơn” bằng cách skip auth | Không chấp nhận; P0 privacy gate vẫn bắt buộc |
| **PF-47** | Chỉ có Simulator FPS đẹp, physical D120 không chạy | Required physical evidence BLOCKED |
| **PF-48** | Fix trên rc3, kết quả benchmark của rc2 xanh | Không dùng rc2 kết luận rc3; chạy đúng build/release |

### 27.1. Nhóm test theo tầng chứng cứ

| Tầng | Ca tiêu biểu | Bằng chứng cần có |
| --- | --- | --- |
| Pure math/JUnit | PF-01–04, PF-43–45 | Clock/budget/nearest-rank sample, không claim actual jank |
| Android Perfetto/FrameTimeline | PF-05–18, PF-29–32 | OS version, CPU/scheduler/GPU tracks, frame IDs |
| Android JankStats/Macrobenchmark | PF-19–28, PF-43–45 | Real frame distributions, state tags, correct target build |
| iOS Instruments | PF-33–41 | Physical iPhone, app build, Hangs/Animation Hitches trace |
| Correctness unit/integration | PF-28/42/46 | Owner/epoch, backend 403, UI never leaks proof |
| Release engineering | PF-21/47/48 | Matching signed RC, physical obligations, evidence |
| Resource/thermal | PF-13/31/32/38 | Memory/allocations/thermal/GPU metrics |

Không được dùng một unit test tính budget làm bằng chứng **đã thực hiện performance profiling**. Ngược lại, chỉ có benchmark frame time xanh không chứng minh A/B isolation, idempotency hoặc file staging bền.

## 28. Bài thực hành: tìm nguyên nhân list Delivery cuộn giật và phản hồi chậm

### 28.1. Bộ dữ liệu độc lập, đủ để tự làm

Delivery chuẩn bị release `rc2`, hỗ trợ Android `minSdk26/targetSdk36` và iOS deployment target `17` trong **fixture giả định**. A/`org-1` có quyền order73/proof-73; B/`org-2` chỉ order91. Proof-73 là file **18 MiB = 18.874.368 byte**. Backend có idempotency key `op-73` và đúng **một** `BB-73`. Màn danh sách có 300 order synthetic, hình thu nhỏ, progress upload và filter.

Các profile:
- `D60-A`: Android 16/API36 trên thiết bị physical 60 Hz.
- `D120-A`: Android 16/API36 trên thiết bị physical panel 120 Hz, test xác nhận **mode thực 120 Hz**.
- `D120-I`: iPhone physical hỗ trợ 120 Hz, iOS26 và mode thực được ghi.
- `D60-I`: iPhone physical 60 Hz, iOS26.
- `D90-A`: Android device physical ở mode thực 90 Hz.

**Mỗi nhánh Pxx hoặc dataset Mxx là độc lập**, trừ khi nhánh có timeline rõ. Kết quả là **thông số synthetic** để tập phân tích, không được gọi là đã đo từ máy thật.

### 28.2. Bộ dữ liệu số cần tính

**M1 — lý thuyết panel:** D60-A, D90-A, D120-A có refresh rate lần lượt 60/90/120 Hz. Tính khoảng thời gian mỗi lần làm tươi và giải thích tại sao 16 ms không đủ mô tả mọi thiết bị.

**M2 — phân phối CPU frames giả định:** 20 giá trị:
`[7,8,8,9,9,10,10,11,11,12,12,13,14,15,16,17,20,22,34,45]` ms. Dùng **nearest-rank** và giả định các mẫu thuộc cùng một run/metric (không gộp API hay build). Tính P50/P90/P95/P99 và tỷ lệ CPU duration > chu kỳ D60/D90/D120. **Ghi đúng nhãn “CPU over-budget heuristic”**, không gọi là số frame trễ thực tế.

**M3 — cải tiến giả định:** trên cùng device/metric/journey, baseline P95=34 ms và P99=45 ms; candidate P95=19 ms, P99=24 ms. Tính phần trăm giảm của từng phân vị, giải thích vì sao chưa được tuyên bố chắc chắn tốt hơn nếu thiếu repetitions/variance.

**M4 — hitch time:** trên iOS run X có 400 ms hitch trên 40 s animation; run Y **độc lập** có 900 ms hitch trên 30 s animation. Tính ms/s từng run, áp mức hướng dẫn Apple cho Xcode Organizer và tránh cộng hai runs.

**M5 — memory:** ảnh chứng từ nén giả định có dung lượng 18 MiB, kích thước giải mã **4000×3000 px**, 4 byte/pixel. Tính tối thiểu byte và MiB cho raw pixel buffer; nêu vì sao file 18 MiB không đồng nghĩa RAM 18 MiB.

**M6 — tách ba trace giả định:**
- **Trace A (Android/D60):** main CPU decode/bind 42 ms từ t0 đến t42; không có bằng chứng GPU.
- **Trace B (Android/D60, independent):** main chờ SQLite lock **190 ms** trong khi Worker-2 giữ lock; process CPU thấp.
- **Trace C (iOS/D120, independent):** main commit đúng deadline, render server/GPU tốn lâu khiến actual frame present trễ.
Học viên phải phân loại **busy/blocked/render** riêng, không cộng 42+190+GPU thành một frame.

### 28.3. Hai mươi nhánh quyết định có điều kiện độc lập

| Nhánh | Tình huống | Học viên cần trả lời |
| --- | --- | --- |
| **P01 — M1** | D60/90/120 | Các khoảng refresh chính xác gần đúng? |
| **P02 — M2** | 20 CPU frame samples | P50/P90/P95/P99 nearest-rank? |
| **P03 — M2 D60** | CPU >16,67ms | Đếm mẫu và tỷ lệ, ghi đơn vị/giới hạn? |
| **P04 — M2 D90** | CPU >11,11ms | Đếm mẫu và tỷ lệ? |
| **P05 — M2 D120** | CPU >8,33ms | Đếm mẫu và tỷ lệ? |
| **P06 — M3 P95** | 34→19ms | % giảm? |
| **P07 — M3 P99** | 45→24ms | % giảm? |
| **P08 — M4 X** | Hitch 400ms/40s | ms/s và vùng đánh giá? |
| **P09 — M4 Y** | Hitch 900ms/30s | ms/s và vùng đánh giá? |
| **P10 — M5** | 4000×3000×4 B/px | Byte/MiB và ảnh hưởng memory? |
| **P11 — M6 Trace A** | Main CPU decode 42ms | Chọn CPU-busy hay blocked, sửa ở boundary nào? |
| **P12 — M6 Trace B** | Main chờ lock 190ms, CPU thấp | Tìm owner/lock/query path ra sao? |
| **P13 — M6 Trace C** | Main commit on-time, render late | Chọn commit hay render hitch? |
| **P14 — Android Macrobenchmark** | API36 `frameOverrunMs P95=+2.7ms` | P95 đại diện điều gì, có thể bỏ qua không? |
| **P15 — Android JankStats** | Callback log JSON/HTTP trên mỗi frame | Có thể gây nhiễu ra sao, sửa thế nào? |
| **P16 — Compose/Views** | Bind list decode 18 MiB full proof ở row | Thiết kế thumbnail/cache/cancel như thế nào? |
| **P17 — SwiftUI** | `body` gọi `Data(contentsOf:)` và sort 300 rows | Vì sao block main? Kế hoạch actor/service? |
| **P18 — A→B** | Callback ảnh A đến sau B login, row B đã reuse | Tăng tốc thế nào mà không lộ ảnh A? |
| **P19 — release gate** | D120 physical chưa chạy, chỉ simulator xanh | Có báo GO khi P0 phải qua physical không? |
| **P20 — post-fix** | Benchmark candidate tốt hơn, nhưng screenshot A hiện trong B | Đánh giá release/correctness thế nào? |

### 28.4. Nhiệm vụ cần nộp

1. Phác sơ đồ Android UI main → RenderThread/GPU → SurfaceFlinger → display; iOS main commit → render server/GPU → display.
2. Chọn một trace A, B hoặc C, mô tả **frame/interaction event**, thread state, đoạn nghi root và **ít nhất hai giả thuyết cạnh tranh**.
3. Đề xuất công cụ phù hợp cho từng nghi vấn: Perfetto, CPU Profiler, Memory Profiler, Instruments Time Profiler/Hangs/Animation Hitches.
4. Viết benchmark scroll 300 order có các tham số device/OS/build/refresh, warm/cold cache và gestures cố định; không đo login chung nếu chỉ quan tâm scroll.
5. Viết một đơn vị đo có thể replay: `FrameTimingMetric` từ Macrobenchmark Android, `Hitches ms/s` trong Xcode Organizer hoặc traces Instruments.
6. Hoàn thành mọi phép tính M1–M5 và ghi **giới hạn diễn giải** (CPU duration không bằng dropped frames, percentile estimator).
7. Thiết kế asynchronous thumbnail pipeline với keys gồm tenant/account+item revision+size, UI token/epoch guard và cancellation khi recycle/logout.
8. Đưa JSON/SQLite transform khỏi main nhưng **không dùng sync join** để chờ từ UI.
9. Viết một test JUnit/Swift XCTest cho **B không thấy A**, kèm backend 403 contract; không thay bằng FPS-only benchmark.
10. Đề xuất hai phép thử **permission revoked/offline + process death** để bảo đảm tối ưu ảnh không làm mất chứng từ gốc.
11. Lập before/after report trên **cùng physical device, mode Hz và signed RC**, ít nhất 7 iterations mỗi bản (số mẫu thực tế tùy variance).
12. Chỉ ra cách đo GPU-bound nếu main thread của trace rỗi; không tự đề xuất coroutine làm giải pháp.
13. Thiết kế phương án **tách upload background và scrolling** thành hai nhánh để đo resource contention.
14. Chọn ít nhất **24 ca PF-01…PF-48** ghi profile, expected, actual evidence, status `NOT_RUN` trước khi chạy.
15. Viết GO/NO_GO dựa trên performance **và** correctness, không gian lận bằng drop rows/ảnh/quyền.
16. Đề xuất redaction/retention cho trace/profiler screenshots từ thiết bị thật.
17. Chọn một lỗi giả “làm UI mượt nhưng data sai” và tạo failure test bảo vệ invariant đó.
18. Với iOS, phân biệt `MetricKit` data trên production và Instruments trace trong dev, không dùng chúng làm cùng denominator nếu scope khác.
19. Giải thích vì sao người dùng thấy tap “Gửi” chậm có thể là **hang/input latency** dù scroll P95 đẹp.
20. Viết kế hoạch kiểm nghiệm sau fix theo tần suất, device matrix, gating và trường hợp không đủ thiết bị.

### 28.5. Đáp án định hướng — không phải kết quả đã chạy

| Nhánh | Hướng đáp án |
| --- | --- |
| **P01** | 60→16,67ms; 90→11,11ms; 120→8,33ms, tính từ 1000/f |
| **P02** | Nearest rank: P50=12ms, P90=22ms, P95=34ms, P99=45ms |
| **P03** | 5/20 = **25%** CPU samples vượt ideal 60Hz budget; **không là measured jank** |
| **P04** | 11/20 = **55%** CPU samples vượt ideal 90Hz budget; không là dropped frame rate |
| **P05** | 17/20 = **85%** CPU samples vượt ideal 120Hz budget; không là display evidence |
| **P06** | (34−19)/34×100 ≈ **44,12%** |
| **P07** | (45−24)/45×100 ≈ **46,67%** |
| **P08** | 400/40=**10 ms/s**, vùng tốt theo hướng dẫn Xcode Organizer |
| **P09** | 900/30=**30 ms/s**, vùng nghiêm trọng; không gộp với X |
| **P10** | 48.000.000 byte ≈ **45,78 MiB** chỉ raw pixel buffer; có thêm intermediates/GPU |
| **P11** | **CPU-busy** trên main; async downsample/cache/worker, kiểm GPU và checksum |
| **P12** | **Blocked** trên lock; tìm owner/thread/DB transaction, không suy từ process CPU thấp là main rỗi |
| **P13** | **Render hitch** do server/GPU, xem Instruments render/GPU tracks |
| **P14** | 95th percentile overrun dương cho thấy tail frames lỡ deadline theo metric; trace nguyên nhân |
| **P15** | Listener làm việc nặng có thể tự gây jank; copy primitive data, bounded buffer, batch off critical thread |
| **P16** | Decode thumb size nhỏ ngoài main, key account/owner+revision, cancel stale requests |
| **P17** | Sync disk/format trong SwiftUI body làm main commit trễ; model actor/background preparation, MainActor publish |
| **P18** | Binding token/epoch guard trước set image, cache segregated, backend auth; không đưa A ảnh cho B |
| **P19** | **BLOCKED/NO_GO** nếu chính sách yêu cầu physical P0; simulator không đủ |
| **P20** | **NO_GO P0 privacy** dù P95/P99 cải thiện; sửa và test A/B trước phát hành |

**Rubric học tập:**
- **Đúng định lượng (30%)**: phép tính, đơn vị, percentile method và cảnh báo không nhầm CPU >budget với measured jank.
- **Đúng kỹ thuật (30%)**: phân biệt main CPU busy/blocked/GPU, chọn instrument, mô tả hypothesis/counter-hypothesis.
- **Đúng tính tái hiện (20%)**: same build/device/mode Hz/data/warmup/iterations, raw trace và sample count.
- **Đúng correctness/privacy (20%)**: chứng từ bền, account A/B isolation, backend idempotency, không trade P0 lấy FPS.

**Hồ sơ đạt** phải có ít nhất một thay đổi tối ưu với bằng chứng before/after và các invariants được kiểm; trong phạm vi bài viết, chỉ có **đề và lời giải**, chưa có execution evidence.

## 29. Runbook triage, lỗi tối ưu thường gặp và checklist phát hành

### 29.1. Runbook 12 bước từ báo cáo “cuộn giật” đến fix có bằng chứng

1. **Ghi triệu chứng người dùng**: action cụ thể, screen, offline/online, main input delay hay continuous scroll, có ANR/crash không?
2. **Khóa môi trường**: app SHA/variant, Android API hoặc iOS version, device/model, current refresh mode, dữ liệu synthetic, network và thermal.
3. **Tạo baseline**: iterations, warmup, same journey, P50/P95/P99 hoặc hitches ms/s đúng công cụ; lưu raw traces.
4. **Chọn một bad frame/hang event**: không phỏng đoán từ average FPS; đánh dấu timestamp, window/scene và input event.
5. **Phân loại nút thắt**: main CPU busy, main blocked, scheduler wait, GC, RenderThread/GPU hay pipeline I/O.
6. **Tìm nguồn điều khiển**: decode/DB/format/state updates/lock/graphics, đối chiếu call stacks với event timeline.
7. **Đặt ít nhất hai giả thuyết**: ví dụ decode full image main vs GPU texture upload; dùng trace để phân biệt.
8. **Thay một yếu tố**: giảm kích thước thumbnail nhưng giữ 300 rows và owner; hoặc remove sync await nhưng giữ database correctness.
9. **Đo lại trong cùng điều kiện**: xem tail P95/P99, frame overrun/hitch rate và memory/thermal, không chỉ nhìn screenshot.
10. **Kiểm correctness**: A/B isolation, order 73/91, proof file checksum, backend một receipt, process death/background/permission.
11. **Chạy release profile**: minified Android hoặc signed iOS archive/physical khi yêu cầu; không so debug với release.
12. **Ghi decision GO/NO_GO**: có số liệu thực, effect size/uncertainty, blockers, owner và rollback plan.

### 29.2. Một số anti-pattern có vẻ giúp benchmark nhưng sai về kỹ thuật

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ đo một lần sau build | JIT/cold cache/thermal bias | Warmup và lặp, giữ nguyên setup |
| Dùng chỉ số **average FPS** | Che P95/P99/worst events | Xem full distribution và bad frames |
| Dùng `frameDurationCpuMs` làm `frameOverrunMs` | Đánh đồng CPU và deadline | Lấy metric đúng công cụ/API |
| 16 ms là budget mọi panel | Bỏ qua 90/120 Hz | Ghi current mode |
| “CPU process thấp ⇒ main rỗi” | Miss blocked main | Thread states/lock owner |
| “Main idle ⇒ không phải app jank” | Miss render/GPU bottleneck | FrameTimeline/Hitches render track |
| Tăng timeout ANR | Không sửa main blocking | Trace lock/IO và async API |
| Đưa DB query ra worker nhưng `join` trên main | Vẫn block main | Suspend không blocking, state async |
| Dùng `Task { }` trên MainActor để sort | Heavy CPU có thể vẫn trên main | Actor/executor phù hợp |
| Decode full proof 18 MiB ở row | RAM/GC/scroll spike | Thumb downsample và cancel |
| Tắt authorization guard để bớt compute | Rò dữ liệu A/B | Immutable owner/epoch check nhẹ |
| Dùng chung cache key theo raw order ID | Ảnh A xuất hiện ở row B | Tenant+revision+size scoped key |
| Chỉ clear memory cache khi logout | Callback cũ vẫn có thể set image | Cancel và verify binding token |
| Gọi network trong JankStats listener | Instrumentation tự gây jank | Copy fields và bounded buffer |
| Giữ `FrameData` object qua callback | Dữ liệu reused/stale | Copy primitives |
| Dùng Debug UI test để chứng minh release P99 | R8/optimizer khác | Profileable release target |
| Macrobenchmark đo luôn login/network bất ổn | Không cô lập scroll | Setup data/login trước measure |
| Màn 120Hz giả định luôn chạy 120Hz | Sai budget và sample grouping | Record display mode mỗi run |
| Giảm item count 300→20 để báo “mượt” | Benchmark không tương đương | Giữ dataset/UX contract |
| Disable animations toàn bộ không có lý do | Có thể che UX requirement | Tối ưu có đo và a11y policy |
| Chỉ đo main CPU, không GPU | Miss render hitch | System FrameTimeline/Instruments |
| Một sample frame 820ms được loại khỏi P99 im lặng | Che frozen frame | Ghi outliers và nguyên tắc loại trừ trước |
| MetricKit và Instruments có denominator khác bị gộp | Sai hitch rate | Mỗi metric scope riêng |
| Đo synthetic UI 300 rows nhưng ảnh load từ internet thật bất ổn | Network confounding | Fix image/cache environment |
| Benchmark chạy dần nóng hơn | Candidate xấu giả | Monitor/interleave thermal |
| Coi 0 ANR trong một test run là “production 0% ANR” | Overclaim | Nêu sample và field telemetry |
| Profile trace bật 100% logging | Observer overhead | Profiling và low-overhead measurement riêng |
| Tăng workers vô hạn khi upload | CPU/IO contention | Bounded concurrency/priorities |
| Offload UI mutation sang thread khác | Threading bug/crash | Main/MainActor UI mutations |
| Bỏ loading state cho benchmark nhanh | UX sai khi offline/network | Hiển thị đúng progress/stale |
| Chỉ test Android mà claim iOS hitches tốt | Thiếu platform evidence | Physical iOS Instruments |
| Đổi app version giữa baseline/candidate mà không ghi | Không so sánh được | SHA/build profile |
| Quên test account switch sau caching change | P0 privacy regression | A→B integration và backend auth |

### 29.3. Checklist tổ chức đo

- [ ] Đã ghi **app/test SHA, signed/profileable variant, OS/device/build và current Hz**.
- [ ] Dataset 300 rows và account/tenant fixtures được kiểm soát; không dùng PII thật.
- [ ] Journey scroll/tap/animation có thao tác, duration và viewport giống nhau.
- [ ] Có **warmup**, iterations, frame/sample count và thermal/power mode.
- [ ] Mỗi metric ghi **đơn vị và định nghĩa**: CPU ms, overrun ms, hitch ms/s, latency ms.
- [ ] Tách cold cache/warm cache và offline/online thành **nhánh riêng**.
- [ ] Không gọi cpu-over-budget heuristic là actual dropped-frame rate.
- [ ] Android Perfetto/FrameTimeline đã chỉ rõ bad frames và frame deadlines nếu API hỗ trợ.
- [ ] Android JankStats listener không block/alloc nhiều và copy fields.
- [ ] Android Macrobenchmark đo đúng target release, P95/P99 và hỗ trợ API field.
- [ ] Android Compose/RecyclerView work được xác định ở phase composition/bind/layout/draw.
- [ ] iOS Instruments có Hangs/Time Profiler và Animation Hitches nếu cần.
- [ ] iOS phân biệt **commit hitch và render hitch**, không suy toàn bộ do main.
- [ ] iOS MetricKit/HitchTimeMetric được dùng theo SDK availability, không dùng API deprecated khi có đường mới phù hợp.
- [ ] Khi main blocked, đã tìm **lock owner/IO waiting thread**, không nhìn mỗi process CPU%.
- [ ] Khi main idle nhưng frame late, đã kiểm GPU/render server/texture/overdraw.
- [ ] Hệ thống image có thumbnail downsample, bounded cache, cancellation và proper owner key.
- [ ] Không giữ 18 MiB file/48 MB raw bitmap trên UI main vì convenience.
- [ ] Không mất staged proof/file checksum, không cấp quyền hoặc ảnh A sang B.
- [ ] Backend vẫn đảm bảo idempotent op-73 và B→order73 bị từ chối.
- [ ] Khi upload background chạy cùng scroll, đã so nhánh có/không workload để tách contention.
- [ ] Tất cả attempts, fail/noisy measurements và setup thay đổi được giữ trong report.
- [ ] Mọi benchmark chưa chạy được ghi **NOT_RUN/BLOCKED**, không “PASS theo đáp án”.
- [ ] Sau fix, có before/after trên đúng profile + functional regressions và owner sign-off.
- [ ] Các traces/logs đã redact URI, token, raw ảnh, customer IDs; retention/access rõ.
- [ ] Nếu physical device bắt buộc thiếu, release obligation vẫn BLOCKED theo policy.
- [ ] Không chạy STEP6 Content QA/refactor học thuật trong bước viết Markdown này.

### 29.4. Mẫu báo cáo before/after dùng được trong code review

~~~json
{
  "experimentId": "PERF-003-delivery-rc2",
  "status": "NOT_RUN",
  "platform": "android",
  "deviceProfile": "D120-A",
  "osApi": 36,
  "displayModeHz": 120,
  "dataset": {
    "orders": 300,
    "account": "A synthetic",
    "cacheState": "warm",
    "backgroundUpload": false
  },
  "journey": "orders-list-scroll-10-flings",
  "measurement": {
    "tool": "Macrobenchmark FrameTimingMetric",
    "metric": "frameOverrunMs",
    "iterationsPlanned": 7,
    "appBuildSha": "PENDING",
    "testBuildSha": "PENDING",
    "beforeP95Ms": null,
    "afterP95Ms": null,
    "beforeP99Ms": null,
    "afterP99Ms": null,
    "frameCount": null,
    "rawTraceRef": null
  },
  "correctness": {
    "A_B_isolation": "NOT_RUN",
    "oneReceiptPerOperation": "NOT_RUN",
    "proofDurability": "NOT_RUN"
  },
  "decision": "NO_GO_UNTIL_MANDATORY_EVIDENCE"
}
~~~

**Mẫu JSON chỉ mô tả metadata để đo**, không phải benchmark đã chạy. `null` và `NOT_RUN` được giữ nguyên cho tới khi có execution evidence. Nếu chuyển sang iOS, thay metric bằng Instruments hitches ms/s và lưu denominator animation duration, không đổi tên một metric rồi dùng cùng số ms.

## 30. Tài liệu chính thức, tự đánh giá và kết luận

### 30.1. Android — Rendering, tracing, benchmarks và Compose

- Android — [Slow rendering, slow and frozen frames](https://developer.android.com/topic/performance/issues/render): ngưỡng frozen 700 ms, slow rendering và mối quan hệ với ANR.
- Android — [UI jank detection](https://developer.android.com/studio/profile/jank-detection): System Trace/FrameTimeline và cách truy CPU/GPU bottleneck.
- Android — [JankStats Library](https://developer.android.com/topic/performance/jankstats): per-frame state/`FrameData` và listener overhead.
- Android — [Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics): `FrameTimingMetric`, P50/P90/P95/P99 và `frameOverrunMs` API31+.
- Android — [Inspect performance with Macrobenchmark](https://developer.android.com/codelabs/android-macrobenchmark-inspect): trace/scroll journey and baselines.
- Android — [Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance): release/R8, profiling, optimization.
- Android — [Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices): keys/contentType/state/recomposition best practices.
- Android — [Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr): input/broadcast timeout và main thread traces.
- Android — [Performance issue overview](https://developer.android.com/topic/performance/issues): app startup/frames/jank/ANR/OS tooling.
- Android — [StrictMode](https://developer.android.com/reference/android/os/StrictMode): main-thread disk/network access checks.
- Android — [Performance profiling with Android Studio](https://developer.android.com/studio/profile): CPU, memory và system traces.

### 30.2. Apple — Hangs, hitches, Instruments và MetricKit

- Apple — [Improving app responsiveness](https://developer.apple.com/documentation/xcode/improving-app-responsiveness): main thread busy/blocked, Hangs và Animation Hitches trong Instruments.
- Apple — [Understanding user interface responsiveness](https://developer.apple.com/documentation/xcode/understanding-user-interface-responsiveness): khác nhau giữa discrete hang và continuous hitch.
- Apple — [Understanding hangs in your app](https://developer.apple.com/documentation/xcode/understanding-hangs-in-your-app): main run loop unresponsive và chẩn đoán hang.
- Apple — [Understanding hitches in your app](https://developer.apple.com/documentation/xcode/understanding-hitches-in-your-app): frame lifetimes, commit/render hitches, hitch ms/s.
- Apple — [Diagnosing performance issues early](https://developer.apple.com/documentation/xcode/diagnosing-performance-issues-early): Thread Performance Checker, priority inversion.
- Apple — [Analyzing responsiveness in a shipping app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-shipping-app): app/device cohort và hang backtraces ngoài thực địa.
- Apple — [HitchTimeMetric](https://developer.apple.com/documentation/metrickit/hitchtimemetric): `MetricResult.hitchTime` và dữ liệu normalized.
- Apple — [MXAnimationMetric](https://developer.apple.com/documentation/metrickit/mxanimationmetric): **deprecated**, dùng để hiểu nguồn code cũ và hướng migration.
- Apple — [Instruments](https://developer.apple.com/documentation/xcode/instruments): profiling CPU, memory, animation.
- Apple — [XCTest](https://developer.apple.com/documentation/xctest): regression unit/integration UI assertions.
- Apple — [Image I/O](https://developer.apple.com/documentation/imageio): thumbnail generation/downsampling.

**Cảnh báo phiên bản:** MetricKit/AndroidX/Compose APIs và các tên menu Instruments có thể đổi theo SDK/IDE; trước khi copy mẫu cần xác nhận dependencies, deployment target, phần cứng và release configuration. Những mốc P95/P99, test profile `D60/D90/D120`, kích thước fixture và P0 release gate trong bài là **chính sách/đầu vào luyện tập**, không phải tất cả là chuẩn ngành.

### 30.3. Câu hỏi ôn tập

1. Vì sao một ứng dụng không crash vẫn có thể bị người dùng đánh giá là “lag”?
2. Main thread **CPU-busy** khác **blocked** thế nào khi nhìn CPU usage?
3. D60/D90/D120 có ideal frame intervals xấp xỉ bao nhiêu?
4. Một CPU frame 14 ms trên panel D120 có chắc đã miss presentation deadline không?
5. Android **frozen frame** được hướng dẫn định nghĩa theo ngưỡng nào?
6. Một frame 820 ms có tự đồng nghĩa ANR không?
7. `frameDurationCpuMs` khác `frameOverrunMs` ở điểm nào?
8. Vì sao Macrobenchmark phải đo release/profileable target?
9. Trong JankStats listener, vì sao không được giữ reference tới `FrameData`?
10. Perfetto frame late nhưng main idle: nên điều tra thành phần nào?
11. Vì sao sort 300 rows trong Compose composition gây nguy cơ jank?
12. Stable `key` cần những trường gì khi hai account có cùng order ID?
13. Một file nén 18 MiB có thể dùng bao nhiêu RAM khi decode ảnh 4000×3000 RGBA?
14. Tại sao main vẫn blocked dù Room query đã chạy trên worker?
15. Trên iOS, **hang** và **hitch** khác nhau về loại interaction nào?
16. `@MainActor`/`Task { }` có bảo đảm công việc CPU không chặn UI không?
17. SwiftUI/UIKit cần thực thi UI mutation trên thread/actor nào?
18. iOS 400ms hitch trong 40s animation tương ứng bao nhiêu ms/s?
19. Nếu P95 cải thiện nhưng B thấy ảnh A khi login, release có đạt không?
20. Khi candidate run trên máy lạnh và baseline trên máy nóng, có đủ căn cứ kết luận cải thiện không?

**Tự đối chiếu:** (1) main/frame/UI latency; (2) busy dùng CPU, blocked chờ; (3) 16,67/11,11/8,33ms; (4) không, cần actual frame deadline/render pipeline; (5) >700ms theo Android rendering guideline; (6) không; (7) CPU production vs deadline overrun; (8) debug khác optimization; (9) reused object/measurement overhead; (10) RenderThread/GPU/presentation; (11) repeated CPU computation; (12) owner/tenant+item revision/identity; (13) 48.000.000 B≈45,78 MiB chưa tính overhead; (14) synchronous join/wait; (15) discrete responsiveness vs continuous motion; (16) không; (17) main/MainActor; (18) 10ms/s; (19) không, P0 privacy NO_GO; (20) không, thermal bias.

**Kết luận:** phân tích main thread bị chặn, frame chậm và cuộn giật là bài toán **xác định đúng nút thắt bằng trace và metric đúng định nghĩa**. Trên Android, xem FrameTimeline/Perfetto cùng thread states, JankStats và Macrobenchmark; trên iOS, tách Hangs/Time Profiler với Animation Hitches và MetricKit. Đo trên **đúng build, device, current refresh mode, dữ liệu, cache và thermal conditions**; đọc P95/P99 thay vì tin vào một average FPS. Tối ưu compute/I/O/list/thumbnail/GPU theo **bằng chứng trước/sau**, không chuyển bừa sang background, không lạm dụng callbacks và nhất là **không đánh đổi tính đúng đắn**: chứng từ offline vẫn bền, backend không nhân biên nhận và tài khoản B không bao giờ nhìn thấy dữ liệu A. Kết quả kỹ thuật của bài chỉ là tài liệu và phép tính/fixture — **chưa phải benchmark thực nghiệm trên thiết bị thật**.

