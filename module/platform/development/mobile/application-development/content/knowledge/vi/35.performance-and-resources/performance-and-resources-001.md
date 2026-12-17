# Thiết lập ngân sách cho startup, tương tác, mạng và bộ nhớ

> **Chương:** Hiệu năng và tài nguyên  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc; quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng khi phù hợp.  
> **Phạm vi:** Định nghĩa, đo, kiểm chứng và duy trì **ngân sách hiệu năng (performance budget)** cho thời gian khởi động, phản hồi tương tác, mạng và bộ nhớ ở từng hệ điều hành và nhóm thiết bị. Các con số, build, ticket và ngưỡng trong tình huống học tập là **giả định nội bộ**, không phải quy định bắt buộc của Google/Apple hay kết quả chạy trên thiết bị thật.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **performance budget**, **SLI**, **SLO**, **release gate**, **regression threshold** và **operational alert**; không dùng các khái niệm này thay thế cho nhau.
2. Định nghĩa **cold/warm/hot startup**, thời gian hiện frame đầu, thời gian nội dung chính có thể sử dụng và trải nghiệm “ấn biểu tượng đến thao tác được”.
3. Đọc đúng **TTID/TTFD** trên Android; phân biệt số liệu đó với launch/first draw/extended launch và responsiveness trong công cụ iOS.
4. Thiết lập budget cho **tap-to-feedback**, **tap-to-result**, frame time, dropped/missed frames, scroll jank và các giao dịch đặc biệt như mở camera/map.
5. Tách **HTTP latency**, thời gian người dùng chờ có dữ liệu, bytes transferred, số requests, timeout, retry/backoff và cache hit; thiết kế ngân sách theo mạng Wi-Fi/cellular/offline.
6. Phân biệt **Java/Kotlin heap, native allocations, bitmap/GPU, PSS/RSS** trên Android và **physical memory footprint, resident memory, allocations/jetsam** trên iOS.
7. Chọn đơn vị và thống kê phù hợp: ms, fps, KiB/MiB, P50/P95/P99, sample count, warmups, percent regression, percentile có mẫu số rõ.
8. Viết **budget contract** có kịch bản, thiết bị/OS, trạng thái đăng nhập, backend, nguồn đo, baseline, ngưỡng và phản ứng khi vượt.
9. Dùng **Macrobenchmark, Perfetto, Android Studio Profiler, Android vitals, Baseline Profiles** cho Android theo đúng phạm vi; dùng **XCTest performance, Instruments, os_signpost, Xcode Organizer/MetricKit** cho iOS.
10. Xác định nguyên nhân startup chậm, dropped frames, request waterfall, cache quá lớn, bộ nhớ tăng sau navigation và lỗi do network variability.
11. Phân biệt **bằng chứng phòng thí nghiệm** với **telemetry production** và tránh so trực tiếp metrics khác định nghĩa giữa hai nền tảng.
12. Lập quy trình kiểm tra tự động trong CI và giám sát khi rollout: điều kiện **PASS/BLOCK/INSUFFICIENT_EVIDENCE**, vùng cảnh báo, người chịu trách nhiệm.
13. Thực hành tính budget headroom, mức vượt ngưỡng, mức thoái lui so baseline và đưa quyết định Android/iOS riêng theo một fixture nhất quán.
14. Bảo vệ tính đúng đắn, riêng tư và accessibility khi tối ưu; một ứng dụng nhanh nhưng rò dữ liệu hoặc mất draft vẫn là lỗi nghiêm trọng.

## 1. Bài toán: “app chạy mượt” chưa đủ để quyết định phát hành

Nhóm **Phiếu hiện trường** sắp phát hành bản `3.2.0`. Developer chạy trên điện thoại cao cấp: splash nhanh, danh sách phiếu tải xong, cuộn tương đối trơn. Tuy nhiên QA báo bốn vấn đề:

- Trên Android cấu hình trung bình, khởi động hiện giao diện sớm nhưng màn hình cần rất lâu mới **có dữ liệu sử dụng được**.
- Người dùng bấm “Mở phiếu”, nút đã nhận touch nhưng mất thêm vài trăm mili giây mới sang màn hình mới; đôi khi bị giật vì decode ảnh lớn.
- Mỗi lần mở danh sách, client gọi 5 requests thay vì 3 và tải payload lớn, khiến người dùng cellular phải chờ.
- Sau khi xem 100 ảnh rồi quay lại danh sách, lượng memory giữ lại tăng; app có thể bị Android low-memory killer hoặc iOS jetsam trên thiết bị cũ.

Một benchmark trên flagship không trả lời được liệu sản phẩm đạt chất lượng trên tập người dùng mục tiêu. Cũng không thể gắn nhãn “tốt” chỉ bằng average startup 1,3 giây nếu **5% chậm nhất mất 7 giây**.

Câu hỏi cốt lõi của bài: **“Nhóm chấp nhận chi phí thời gian, số byte và bộ nhớ tối đa nào cho mỗi thao tác quan trọng, đo ở đâu, cho ai và phải làm gì nếu vượt?”**

## 2. Ngân sách hiệu năng là hợp đồng định lượng

**Performance budget** là giới hạn được phê duyệt cho một hành trình hoặc thành phần. Nó có thể là:

- **Budget tuyệt đối:** cold-start P95 phải không quá 2.000 ms trên nhóm thiết bị tham chiếu.
- **Budget tương đối:** không tăng hơn 10% so với bản đang phát hành khi đo cùng protocol.
- **Budget theo tài nguyên:** peak memory trong kịch bản xem ảnh không quá giới hạn xác định.
- **Budget theo mạng:** request count không quá 3 lần cho một lần tải danh sách; P95 bytes từ mạng không quá 200 KiB.
- **Budget tính sẵn sàng:** tap-to-visible-feedback P95 dưới 100 ms; tap-to-actionable-content P95 dưới 500 ms trong môi trường kiểm soát.

Các con số ở đây **chỉ minh họa**; phải lấy từ rủi ro sản phẩm, thiết bị người dùng và baseline đã đo, không coi là tiêu chuẩn của Android/iOS.

### Một budget contract đầy đủ

~~~yaml
id: PERF-START-ANDROID-MID-COLD
metric: cold_start_to_actionable_content
unit: ms
statistic: p95
target: 2700
baseline: 2300
regressionLimit: 0.10
minimumSamples: 120
platform: android
deviceTier: mid
scenario: "đã đăng nhập, cold start, load danh sách cached+API"
build: "3.2.0-rc02"
network: "Wi-Fi điều tiết theo lab protocol"
environment: "preprod API tickets-v4"
source: "Macrobenchmark + in-app state trace"
owner: "Android Lead"
onFailure: "BLOCK release Android, profile và retest"
~~~

Đây là **YAML giả định minh họa**, không phải file cấu hình phải tạo trong workspace. Không đưa credentials, token hay phiếu thật vào evidence.

**Kết luận đúng phụ thuộc cả hai điều kiện:** đạt mức tuyệt đối **và** không vượt giới hạn regression nếu policy đã đặt cả hai. Ví dụ P95 2.600 ms ≤2.700 ms nhưng tăng 13% so baseline 2.300 ms thì vẫn có thể **BLOCK** vì regression >10%.

## 3. Performance budget khác các khái niệm liên quan

| Khái niệm | Nghĩa | Ví dụ |
|---|---|---|
| **SLI** | Chỉ số dịch vụ/người dùng được đo | P95 thời gian màn hình phiếu actionable |
| **SLO** | Mục tiêu chất lượng qua một cửa sổ | 95% phiếu tải ≤2 giây trong 28 ngày, cohort đủ mẫu |
| **Release budget/gate** | Chuẩn của một RC trước phân phối | Startup P95 trên máy tham chiếu ≤2,7 giây |
| **Regression guard** | Ngăn bản mới giảm hiệu năng đáng kể | P95 không tăng >10% so bản cũ |
| **Alert threshold** | Kích hoạt quan sát/ứng cứu khi vận hành | API latency tăng trên cohort Android bản mới |
| **Baseline** | Số đo đã thống nhất để so | Build 3.1.9, cùng protocol |
| **Headroom** | Khoảng cách tới mức cho phép | 2.700 − 2.400 = 300 ms |
| **Budget owner** | Nhóm phụ trách khi vượt | Mobile Lead / Backend Lead |

Một SLO production có thể bị ảnh hưởng bởi mạng di động, thiết bị và backend; một CI benchmark có môi trường chặt hơn. **Không đặt chung vào một phép tính nếu khác phân phối/cohort**, và không kết luận production tốt chỉ từ preprod PASS.

## 4. Bốn chiều cốt lõi và cách chúng tương tác

~~~mermaid
flowchart TD
    A["Startup: người dùng mở app"] --> B["Tương tác: tap và scroll"]
    B --> C["Mạng: API, cache, tải ảnh"]
    C --> D["Bộ nhớ: heap, bitmap, cache"]
    D --> B
    C --> A
    D --> A
    B --> E["Trải nghiệm và dữ liệu đúng"]
    A --> E
~~~

| Chiều | Người dùng nhận thấy | Tài nguyên thường liên quan | Không được suy |
|---|---|---|---|
| **Startup** | Thời gian từ mở app đến màn hình sử dụng được | Main thread, I/O, DI, DB, network | Frame đầu = dữ liệu đã xong |
| **Tương tác** | Touch có phản hồi, chuyển màn hình, scroll mượt | Render thread, GPU, CPU, layout | 60 fps trung bình = không jank |
| **Mạng** | Dữ liệu mới xuất hiện, sync có xác nhận | RTT, DNS/TLS, payload, cache | HTTP 200 = UI actionable |
| **Bộ nhớ** | App không bị kill, ảnh/list không chậm dần | Heap, native bitmap, graphics, retained references | GC sau mỗi screen = không leak |

**Tối ưu một chiều có thể làm chiều khác xấu đi**: cache nhiều ảnh để scroll mượt có thể vượt memory budget; preload network để giảm tap-to-content có thể tăng startup bytes/energy. Vì vậy budget cần mô tả **trade-off được chấp nhận**, không chỉ một KPI tối ưu riêng rẽ.

## 5. Chọn critical user journeys trước khi chọn ngưỡng

Với ứng dụng kỹ thuật viên, nên phân tích theo **hành trình thực tế**:

1. **Cài mới → onboarding → đăng nhập** (first install startup, quyền truy cập).
2. **Đang đăng nhập → cold launch → danh sách phiếu actionable**.
3. **Quay lại app sau thời gian background** (warm/hot/resume, refresh auth).
4. **Bấm mở phiếu → thấy tiêu đề và trường có thể sửa**.
5. **Cuộn 200 phiếu với ảnh thumbnail**.
6. **Chụp/đính kèm 5 ảnh, rời màn hình, quay lại nhiều lần**.
7. **Mất mạng → sửa phiếu offline → online và sync**.
8. **Đăng xuất A, đăng nhập B** (không để cache A làm vẻ ngoài nhanh nhưng lộ dữ liệu).
9. **Mở từ push/deep link khi process chết**.
10. **Nâng cấp DB với pending outbox** mà không gây startup lâu/mất dữ liệu.

**Không đo một màn hình trống** rồi dùng kết quả đó để chứng minh màn hình danh sách 200 bản ghi. Các khoản budget gắn với công việc mà người dùng cần thực hiện.

## 6. Một trang budget scorecard mẫu

| ID | Kịch bản | Metric và đơn vị | Phân khúc | Target giả định |
|---|---|---|---|---|
| ST-A | Android cold launch | P95 time to first frame | Mid Android | ≤1.800 ms |
| ST-B | Android cold launch | P95 time to actionable | Mid Android | ≤2.700 ms |
| ST-I | iOS cold launch | P95 first-draw duration | iPhone đời cũ hỗ trợ | ≤1.500 ms |
| ST-J | iOS cold launch | P95 time to actionable (app-defined) | iPhone đời cũ | ≤2.500 ms |
| IN-A | Mở chi tiết | P95 tap-to-feedback | Android/iOS đo riêng | ≤100 ms |
| IN-B | Mở chi tiết | P95 tap-to-actionable | Android/iOS đo riêng | ≤400 ms |
| IN-C | Cuộn 200 phiếu | Frame-time/jank regression | Device/display cohort | Không vượt baseline guard |
| NW-A | Tải danh sách | P95 client observed API latency | Network profile chuẩn | ≤900 ms |
| NW-B | Tải danh sách | P95 downloaded body bytes | Network profile chuẩn | ≤220 KiB |
| NW-C | Tải danh sách | Requests/one logical refresh | Network profile chuẩn | ≤3 requests |
| ME-A | Xem ảnh 100 lượt | Peak memory theo công cụ Android | Android mid | ≤200 MiB |
| ME-I | Xem ảnh 100 lượt | Peak physical footprint theo công cụ iOS | iPhone đời cũ | ≤180 MiB |
| RE-A | Tất cả | Không phát sinh OOM/jetsam/corrupt draft P0/P1 | Thiết bị trong scope | 0 issue chưa giải quyết |

**Chú ý:** `Android memory peak` và `iOS physical footprint` là **hai phương pháp đo khác nhau**, không đem giá trị 200 MiB và 180 MiB so trực tiếp như cùng một đại lượng. Các thresholds chỉ minh họa, phải xác minh phù hợp product.

## 7. Một metric phải nêu đầy đủ mẫu số, cách đo và giới hạn

Một định nghĩa yếu: “khởi động dưới 2 giây”.

Một định nghĩa có thể thực thi:

~~~text
Metric: Android cold start TTID
Start: OS launch intent đến khi first frame vẽ
End: Android framework TTID first draw
Unit: ms
Sample: 120 independent launch attempts
Cohort: Android mid-tier model X, API level Y
Build: release-like RC-02, same baseline compilation mode
State: authenticated, local DB seeded fixture v3
Network: Wi-Fi profile 50 ms RTT / fixed backend dataset
Stat: nearest-rank P95 per device/config
Threshold: 1800 ms; no >10% regression vs same-device baseline
Evidence: Macrobenchmark run + Perfetto trace/sample IDs
Owner: Android performance lead
~~~

Không có mẫu số/OS/network, con số 1.800 ms có thể chỉ là một lần đo máy mới mở, không so sánh được.

### Ba lỗi đọc số liệu thường gặp

- Lấy **average** để tuyên P95 PASS.
- Gộp cold/warm/hot startup, Wi-Fi/cellular, iPhone đời cũ/mới thành một tập và lấy P95 không nói cohort.
- Đếm frame drops của thiết bị 120 Hz với ngưỡng 16,7 ms cho 60 Hz mà không xét refresh rate/phase.

## 8. Android: cold, warm, hot là ba tình huống khác nhau

Theo Android Developers:

- **Cold start:** hệ thống phải tạo process ứng dụng; tốn nhiều nhất cho class loading, DI, Activity và first render.
- **Warm start:** process còn sống nhưng activity có thể phải tạo lại/khôi phục.
- **Hot start:** app/activity đã tồn tại trong memory, cần bring to foreground; khác so với cold.
- **First install/first run** còn khác cold start ổn định vì shader/data initialization, migrations, prompts và user state.

Phương pháp đo phải chỉ rõ `StartupMode.COLD/WARM/HOT` khi dùng Macrobenchmark. **Không trộn hot-start vào cold-start percentile** rồi tuyên app startup nhanh.

### Rủi ro mobile đặc thù

- Process death do memory pressure có thể làm lần mở sau là cold.
- Deeplink có thể mở màn hình khác so với launcher và cần auth hydrate.
- Remote Config/API có thể bị tải trong startup critical path.
- Room/Core Data migrations là trường hợp upgrade riêng, không được che bởi clean install numbers.
- Foreground Activity đã render nhưng người dùng chưa sửa được phiếu là **startup chưa usable** theo ngân sách product.

## 9. Android TTID và TTFD: frame đầu và fully usable

**TTID (Time to Initial Display)** là thời gian đến frame UI đầu tiên; hệ thống Android đo được thời điểm này. **TTFD (Time to Full Display)** là lúc nội dung chính được coi sẵn sàng để người dùng tương tác, và cần ứng dụng **báo fully drawn** thông qua API phù hợp.

~~~mermaid
flowchart LR
    A["OS launch intent t0"] --> B["Process + Activity init"]
    B --> C["First frame t1 = TTID"]
    C --> D["Load primary data / DB / auth"]
    D --> E["Main content actionable t2"]
    E --> F["reportFullyDrawn, TTFD"]
~~~

Ví dụ T0 đến t1 1.100 ms, t0 đến t2 2.600 ms. **TTID=1.100 ms không có nghĩa TTFD=1.100 ms**. Nếu app gọi `reportFullyDrawn()` quá sớm khi chỉ có skeleton/loading spinner, TTFD sẽ đẹp giả; nếu không gọi, thiếu dữ liệu TTFD và không được coi là 0.

Nguồn chính thức: [App startup time](https://developer.android.com/topic/performance/issues/launch-time).

## 10. iOS: không ép launch metric thành TTID/TTFD của Android

Apple cung cấp:

- `XCTApplicationLaunchMetric` cho launch duration theo định nghĩa của XCTest, bao gồm lựa chọn wait-until-responsive.
- **Instruments** để xem Time Profiler, launch, memory allocations và main-thread/hitches.
- **MetricKit / Xcode Organizer** để quan sát các phân phối từ bản đã chạy thực, như first draw, resume/extended launch và responsiveness.
- **App-defined actionable marker:** ứng dụng tự định nghĩa “dữ liệu phiếu có thể dùng” bằng signpost/event được kiểm soát và so với UX requirement.

Các MetricKit API/struct có thể thay đổi hoặc deprecate theo SDK. Ví dụ tài liệu Apple hiện nêu **những metric mới như `TimeToFirstDrawMetric`, `ExtendedLaunchMetric`, `HangTimeMetric`, `HitchTimeMetric`**, trong khi `MXAppLaunchMetric` cũ đã bị đánh dấu deprecated ở một số SDK. Đối chiếu **deployment/Xcode/SDK version** thay vì copy code cũ.

**Không ghi “TTFD iOS” như thể đó là cùng Android `reportFullyDrawn()`**; nếu team tạo marker iOS riêng, gọi là `time_to_actionable`/`meaningful_content_ready` và công bố start/end.

## 11. Tốc độ khởi động phải có hai mục tiêu riêng

Một màn hình có skeleton đẹp xuất hiện sớm có thể làm TTID tốt nhưng vẫn khiến người dùng đợi dữ liệu quá lâu. Nên định nghĩa:

1. **First meaningful feedback:** trong khoảng ngắn, app render loading hoặc shell UI hợp lệ.
2. **Actionable content:** phiếu/dữ liệu quan trọng và thao tác cần thiết sẵn sàng; hoặc một **error/empty state hợp lệ có thể thao tác**, không đứng loading mãi.

Ví dụ budget giả định:

| Tình huống | First feedback P95 | Actionable P95 |
|---|---:|---:|
| Android mid cold, authenticated | 1.800 ms | 2.700 ms |
| iPhone hỗ trợ đời cũ, cold | 1.500 ms | 2.500 ms |
| Android warm (cùng dataset) | 900 ms | 1.500 ms |
| iOS resume (cùng dataset) | 700 ms | 1.300 ms |

**Không so thiết bị hay OS bằng cách nhìn con số trong hai hàng này rồi kết luận nền tảng nào nhanh hơn**: protocol, metric instrument và cohort khác nhau.

## 12. Tương tác: “tap có phản hồi” và “tác vụ đã xong” là hai budget

Với nút “Mở phiếu”:

- `tap-to-feedback`: độ trễ từ khi event được app nhận tới khi UI thể hiện có phản hồi (pressed, spinner, disabled). Đặt mục tiêu tránh cảm giác app bỏ qua thao tác.
- `tap-to-actionable`: từ tap tới khi màn hình chi tiết có trường có thể đọc/chỉnh sửa đúng.
- `frame time`: thời gian pipeline tạo frame, thường cần đo theo device refresh rate và định nghĩa metric.
- `jank/hitch`: frame không đạt deadline tương ứng làm animation/scroll không mượt.

~~~text
Tap at 0 ms
Pressed feedback at 80 ms
Loading spinner at 110 ms
Detail content ready at 380 ms
Backend data request completes at 340 ms

tap-to-feedback = 80 ms
tap-to-actionable = 380 ms
~~~

Nếu ứng dụng có thể hiển thị data cached ngay, vẫn phải chỉ rõ data **stale/fresh**. **Nhanh nhưng hiển thị phiếu của account cũ** không phải tối ưu thành công.

## 13. Refresh rate ảnh hưởng frame budget

Một frame ở mức refresh cố định có chu kỳ lý tưởng:

\[
T_{\text{frame}} = \frac{1000\ \text{ms}}{\text{refresh rate (Hz)}}.
\]

Ví dụ:

| Refresh rate | Thời gian một chu kỳ |
|---:|---:|
| 60 Hz | 16,67 ms |
| 90 Hz | 11,11 ms |
| 120 Hz | 8,33 ms |

**Không đơn giản kết luận mỗi frame quá 16,67 ms là “Android vitals slow frame”**: cách chấm jank, lịch vsync, pipeline/rendering và metric definition tùy OS/tool và refresh rate. Ngân sách nội bộ cần chọn measurement method rõ (FrameTimingMetric, Perfetto/FrameTimeline, XCTHitchMetric/Instruments), đánh giá **missed deadlines** trên device cụ thể.

Một app có FPS trung bình 60 có thể vẫn bị **đứng 150 ms** rồi render bù. Phân phối frame time/tỷ lệ hitch/jank và P95/P99 tương tác phản ánh trải nghiệm tốt hơn một FPS trung bình.

## 14. Jank budget không chỉ là số khung hình mỗi giây

Một hành trình scroll có thể đo:

- **Tỷ lệ frame được coi là jank** theo FrameTimingMetric/JankStats và refresh-rate policy.
- **P95/P99 frame duration** (theo tool cung cấp, không trộn CPU vs total duration).
- **Số lần đứng hình dài** (ví dụ frames/hitches gây gián đoạn rõ, ngưỡng phải định nghĩa riêng).
- **Interaction completion**: từ swipe/tap đến đích ổn định, không nhầm với raw gesture duration.
- **Ảnh hưởng thermal**: 5 phút đầu khác khi máy nóng sau 20 phút.

Ví dụ 1.000 frames, 40 frames bị phân loại jank theo cùng tool/cohort:

\[
\text{Jank rate} = \frac{40}{1000} \times 100\% = 4\%.
\]

Nhưng **40 frames** có thể xảy ra tập trung ở lúc mở màn hình, thay vì rải đều. Do đó cần trace có **interaction context** (`list_scroll`, `map_pan`, `photo_open`) để tìm nguyên nhân.

### Những tác vụ hay chiếm main thread

| Công việc | Cơ chế làm chậm | Kiểm chứng |
|---|---|---|
| Parse JSON lớn ngay trên UI | Chặn input/render | Thread trace, profiler |
| Query DB và mapping hàng nghìn rows | CPU + allocations | Trace/Room, Core Data fetch profiles |
| Bitmap decode ảnh nguyên độ phân giải | CPU, RAM, GPU upload | Memory/graphics trace |
| Compose recomposition rộng | Tốn compose/layout/draw | Compose tracing |
| SwiftUI body updates quá thường | Tốn layout/diff/render | Instruments SwiftUI |
| Rebuild/lọc danh sách khi mỗi ký tự nhập | CPU, GC | Debounce/state profiler |
| Đọc file/Keychain/Keystore đồng bộ | Main-thread I/O | Thread checker/trace |

Không tối ưu bằng cách tạo một thread mới cho mọi thao tác: concurrency thừa có thể tăng memory, race và battery drain. Đặt công việc đúng dispatcher/queue, batching và cancellation.

## 15. Mạng: một request nhanh chưa chắc trải nghiệm nhanh

Độ trễ một API client-observed có thể phân tách:

~~~text
Client begins request
  DNS / connection acquisition
  TLS handshake (nếu cần)
  request send
  server queue + processing
  first response byte
  response body transfer
  parse/decompress
  domain mapping + DB transaction
  UI render -> actionable
~~~

**Endpoint latency** trên server chỉ đo phần server, không bao gồm mạng, parse, lưu DB hoặc render. **Client network latency** đo từ request start đến response body hoàn tất; **time-to-actionable** còn dài hơn.

Ví dụ:

| Công đoạn | Thời gian giả định |
|---|---:|
| DNS/connect/TLS | 150 ms |
| Server processing | 200 ms |
| Response transfer | 250 ms |
| Parse + DB transaction | 120 ms |
| Recompose/layout | 80 ms |
| **Tổng từ request start đến ready** | **800 ms** |

Một dashboard server p95=200 ms **không** chứng minh user thấy dữ liệu trong 200 ms. Nếu request trả 200 nhưng response body 2 MiB trên mạng yếu, quá trình transfer có thể chiếm lớn nhất.

## 16. Budget mạng phải gồm latency, bytes, requests và correctness

Một ngân sách tốt có nhiều cổng:

| Cổng | Định nghĩa | Điều kiện ví dụ |
|---|---|---|
| **NW-L** | P95 client HTTP response latency cho GET danh sách | ≤900 ms |
| **NW-B** | P95 body bytes thực download, đã chọn cách đếm encoded/decoded | ≤220 KiB |
| **NW-Q** | Tổng số requests cho **một logical refresh** | ≤3 |
| **NW-H** | Cache hit ratio theo scope/TTL | Có target riêng |
| **NW-R** | Retry/backoff khi 429/503/socket timeout | Không retry storm |
| **NW-C** | Ứng dụng hoạt động đúng khi offline | Không mất draft hoặc báo success giả |

**Đừng đặt chỉ một ngưỡng cho tất cả request:** thumbnails, upload ảnh và đồng bộ JSON khác kích thước/hành vi. Tách luồng list/small POST/photo upload và kết nối Wi-Fi/cellular/poor network.

### Định nghĩa byte cực kỳ quan trọng

- `Content-Length` không luôn hiện diện và có thể là kích thước **nén**.
- Body bytes đọc ở application layer sau decompress khác bytes trên dây TCP/TLS.
- Một response 304 Not Modified có bytes nhỏ nhưng chỉ có ý nghĩa khi cache đúng.
- Nếu tính upload+download, hãy ghi rõ; gzip, HTTP/2 multiplexing, TLS overhead ảnh hưởng.
- **KiB = 1.024 bytes**, **MiB = 1.048.576 bytes**; khác KB/MB thập phân.

Không được công bố “giảm data 50%” mà không nói **loại bytes và nguồn đo**.

## 17. Cache và offline-first làm budget trở nên có điều kiện

App có cache còn hạn có thể hiển thị danh sách rất nhanh nhưng background refresh dữ liệu mới sau vài giây. Vì vậy:

- **Time-to-cached-content**: lúc dữ liệu local có thể nhìn/sửa theo policy.
- **Time-to-fresh-content**: lúc dữ liệu từ backend được xác nhận theo `ETag`/version.
- **Staleness age**: dữ liệu mới nhất đã biết cách hiện tại bao lâu.
- **Sync acknowledgement latency**: thao tác offline được server xác nhận khi có mạng.
- **Retry bytes**: tổng traffic do attempts lặp, tránh biến một logical operation thành N operations khác nhau.

**Không đổi dữ liệu đúng thành dữ liệu sai chỉ để lấy perf tốt**. Ví dụ dùng cached ticket account A khi đang login B là lỗi bảo mật, không phải cải tiến startup.

### Ngân sách cho màn hình offline

~~~text
Nếu network unavailable:
  first local useful content <= budget của local DB
  local save + outbox transaction <= local interaction budget
  UI badge: "Đã lưu trên thiết bị, chưa đồng bộ"
  server sync latency: NOT EVALUATED until eligible network window
~~~

“Không đo network success khi offline” khác “network đạt 0 ms”. Các thao tác phải có eligibility/window riêng.

## 18. Mạng bất định: viết protocol điều tiết trước benchmark

Một bộ profile thí nghiệm **giả định**:

| Profile | RTT | Bandwidth down/up | Packet loss | Mục đích |
|---|---:|---|---:|---|
| `LAB_WIFI` | 40 ms | 30/10 Mbps | 0% | CI/staging stable baseline |
| `LAB_CELLULAR` | 100 ms | 5/1 Mbps | 0,5% | Hành vi mạng di động |
| `LAB_POOR` | 250 ms | 0,5/0,2 Mbps | 2% | Timeout/backoff và cache |
| `OFFLINE` | Không kết nối | 0 | — | Durable local behavior |

Các con số này **không đại diện mọi mạng thật**. Công cụ throttling phải áp dụng đúng cả traffic của app, DNS/TLS và API paths; nếu thiết bị dùng VPN/proxy/captive portal, ghi nhận riêng.

### Không so P95 giữa các profile

`P95 NW-L=780ms` trên `LAB_WIFI` không chứng minh sẽ ≤900ms ở `LAB_POOR`. Có thể đặt **mục tiêu khác nhau** hoặc dùng performance budget cho độ trễ **tăng thêm do client** thay vì ép network vật lý phải nhanh.

Nếu server staging đang chậm bất thường, phải chẩn đoán tách client overhead với backend latency. **Không cho qua client regression bằng cách lặng lẽ đổi server fixture sang bản nhanh hơn.**

## 19. Budget cho requests: chặn request waterfall và N+1

Một lần mở list thường cần:

~~~text
GET /tickets?page=1           1 request
GET /permissions              1 request
GET /config                   1 request
---------------------------------------
Budget ≤3 logical refresh requests.
~~~

Nếu UI lại gọi `GET /tickets` hai lần do observer bị subscribe trùng, tổng thành 4/5 requests. Payload bytes và battery cũng tăng, nhưng test “list đã hiện” vẫn PASS.

Test cần:

1. Reset fake backend/trace và request counter theo một logical refresh.
2. Launch/trigger refresh đúng một lần.
3. Chờ list `Ready`, sau đó đóng **cửa sổ quan sát** để phát hiện calls muộn.
4. Assert call count với contract; phân loại 304, retry hợp lệ và prefetch nếu policy cho phép.
5. Kiểm auth/account; không đo traffic analytics/OS chung như toàn bộ app API nếu budget chỉ nói network list.

Một request “N+1” lấy ảnh metadata từng item có thể biến 200 rows thành 201 requests. Giảm bằng batching, pagination, caching và API field selection, không cố che trong network profiler.

## 20. Retry, timeout và tính đúng đắn khi tối ưu mạng

Một retry policy giảm lỗi nhưng có thể tăng bytes/CPU/latency. Kiểm riêng:

- `429` tôn trọng `Retry-After`.
- `5xx` có exponential backoff/jitter, không tight loop.
- Timeout sau server commit giữ **cùng idempotency key**; không POST hai lần với logical intents khác.
- `401` refresh token có giới hạn, không retry bằng tài khoản khác.
- `409/412` conflict không retry stale write vô hạn.
- Network switch/foreground event không tự spawn nhiều GET/POST trùng nhau.
- Cancelled request không có nghĩa backend transaction đã rollback.

**Không “cải thiện latency” bằng cách trả success từ client trước khi server receipt có hiệu lực** nếu nghiệp vụ đòi xác nhận. Phải phân biệt `local saved` và `server acknowledged`.

## 21. Bộ nhớ: các đơn vị và hiện tượng cần phân biệt

**Bộ nhớ là tài nguyên hữu hạn** chia sẻ với OS và các ứng dụng khác. Cùng một app có thể sống tốt trên flagship nhưng bị kill trên RAM tier thấp.

### Android

| Thành phần | Nội dung | Rủi ro |
|---|---|---|
| Java/Kotlin managed heap | Objects, collections, ViewModels | GC pressure, leaks |
| Native heap | C/C++ libs, codecs | OOM ngoài managed heap |
| Bitmap/graphics memory | Decoded images, textures | Memory spikes, GPU-related |
| Shared mappings | Libraries, code, mmap | PSS/RSS khác nhau |
| PSS | Proportional Set Size chia sẻ theo tỷ lệ | Không đồng nghĩa Java heap |
| RSS | Resident Set Size | Chia sẻ pages có thể bị đếm toàn bộ |
| Low-memory kill | OS thu hồi process | Không nhất thiết tạo Java OOM exception |

### iOS

| Thành phần | Nội dung | Rủi ro |
|---|---|---|
| Swift/Obj-C objects | ARC-retained references | Retain cycles |
| Allocations | Heap/temporary buffers | Peaks/fragmentation |
| Images/Metal/graphics | Decoded images, textures | High footprint |
| Physical footprint | Bộ nhớ vật lý tính cho process theo cơ chế OS | Jetsam risk |
| Jetsam | OS terminate khi memory pressure | Có thể không có crash exception thông thường |
| Memory warnings/diagnostics | Dấu hiệu OS ghi nhận memory pressure | Cần xem báo cáo đúng loại |

**Không tự đặt `Android PSS=150 MiB` ngang bằng `iOS physical footprint=150 MiB`**. Có thể có hai budget khác nhau cùng dùng đơn vị MiB, nhưng khác metric definition, tool và OS semantics.

## 22. Peak, steady state, retained memory và leak khác nhau

Một workflow xem ảnh:

~~~text
Launch app:             92 MiB
Mở danh sách:          116 MiB
Mở ảnh #1:             150 MiB
Mở ảnh #50:            182 MiB
Mở ảnh #100:           204 MiB  ← peak
Quay lại danh sách:    146 MiB
Sau GC / idle:         138 MiB
~~~

- **Peak:** cao nhất trong workload, có thể vượt budget trong thời gian ngắn nhưng vẫn rủi ro.
- **Steady state:** mức thường giữ khi idle và màn hình ổn định.
- **Retained after navigation:** bộ nhớ còn giữ khi rời màn hình; không nhất thiết là leak do cache hợp lệ.
- **Leak:** tham chiếu không cần thiết vẫn giữ khi vòng đời đã kết thúc, hoặc memory tích lũy qua vòng lặp dù cache đã đạt giới hạn.
- **OOM/jetsam:** lỗi hệ quả nghiêm trọng; phải kiểm riêng trên thiết bị thật.

**Một lần `System.gc()` không chứng minh leak đã hết**. ARC iOS cũng không bảo đảm hệ thống giải phóng mọi cache ngay khi view biến mất. Quan sát nhiều vòng lặp, object graph, allocations và thiết bị dưới memory pressure.

## 23. Ngân sách bộ nhớ phải nói rõ workload và thời điểm đo

Ví dụ một budget:

~~~text
Metric ID: ME-ANDROID-IMAGE-100
Device: Android mid-tier 6 GiB RAM, API 35, release-like
Scenario:
  cold launch -> list 200 rows
  scroll through list
  open/close 100 thumbnails one by one
  return to list, idle 10 seconds
Measurement:
  peak app PSS (tool version pinned)
  retained memory after idle
Target:
  peak <= 200 MiB
  no monotonic growth > 25 MiB across repeated passes
Sample:
  10 full scenario passes; trace per pass
Evidence:
  Android Studio Profiler + heap dump redacted
~~~

Ngưỡng **200 MiB/25 MiB** và 10 passes là ví dụ nội bộ; không có “giới hạn an toàn chung” cho mọi thiết bị. App camera/map/game có profile khác ứng dụng bảng biểu.

Không đưa điều kiện GC/memory pressure tùy ý vào một run rồi so với run khác. Nếu có warm-up cache cần khai báo; so peak của app Android trên một build/debug heap profiler với peak iOS Instruments là vô nghĩa.

## 24. Cache policy phải giới hạn RAM mà vẫn giữ UX

Một ảnh chụp độ phân giải cao khi decode thành bitmap RGBA có thể tiêu tốn:

\[
\text{decoded bytes} \approx \text{width} \times \text{height} \times 4.
\]

Ví dụ 4.000 × 3.000 × 4 = **48.000.000 bytes ≈45,78 MiB** cho **một** ảnh RGBA, chưa kể bộ đệm codec/GPU/copies. File JPEG 2 MiB không có nghĩa bitmap chiếm 2 MiB RAM.

Biện pháp:

- Downsample theo kích thước hiển thị; dùng lazy image loader/cache có budget.
- Không preload cả thư viện ảnh 100 mục dưới dạng bitmap full size.
- Giới hạn LRU cache theo bytes, không chỉ số ảnh.
- Giải phóng observer/listener/thumbnails khi screen thực sự không còn cần; không giữ Activity/ViewController trong singleton.
- Không làm cache quá nhỏ gây network download lặp, lag và tăng pin.
- Thiết kế API trả thumbnail URL/size riêng, tránh buộc tải ảnh gốc.

**Không xóa draft ngoại tuyến để tiết kiệm RAM/disk**. Durable user data có ưu tiên khác cache có thể tái tạo.

## 25. Memory leaks, allocations và dấu hiệu nhận biết

| Dấu hiệu | Không thể kết luận vội | Kiểm thêm |
|---|---|---|
| Sau mở 50 ảnh RAM tăng | Chưa chắc leak; có thể cache warm | Sau idle/lặp workload |
| Memory liên tục tăng mỗi lần back/forward | Có thể retention leak | Heap snapshot/object references |
| Nhiều GC và frame jank | Có thể allocation churn | Allocations trace, sample profiler |
| iOS bị jetsam | Không nhất thiết app throw exception | Jetsam/termination reports, footprint |
| Android bị OS kill khi background | Có thể memory pressure bình thường | State restoration, low-memory tests |
| Memory spike khi decode video | Có thể full-frame buffers | Codec/graphics trace |
| Memory giảm sau clear cache | Chưa chắc giải quyết root cause | Giới hạn cache và UX regressions |

Tối ưu memory **không chỉ để “đẹp số RAM”**, mà để giảm user-visible crash/termination, warm-resume penalty, scrolling hitches và peak trên thiết bị trong support matrix.

## 26. CPU, pin, nhiệt và I/O: các ngân sách liên đới

Dù đề bài tập trung bốn chiều, phải kiểm các tài nguyên liên quan:

- Giảm TTFD bằng CPU precomputation có thể tăng pin và nhiệt.
- Cache network trên disk giảm bytes nhưng tăng disk I/O và storage footprint.
- Prefetch ảnh giảm jank nhưng tăng RAM và số requests.
- Chạy network polling dày để cảm giác “real-time” có thể vi phạm battery budget.
- Background sync WorkManager/BGTask có giới hạn OS, không hứa chạy tức thì.
- Thermal throttling có thể khiến P95 tương tác xấu đi sau 10–20 phút.

**Chọn mục tiêu theo người dùng:** thao tác nhanh, dữ liệu đúng, pin không cạn nhanh và app không bị kill. Một microbenchmark thuật toán nhanh hơn không đủ nếu hệ thống nóng, memory tăng và backend bị spam.

## 27. Quy trình đo: độ chính xác bắt đầu từ điều kiện thử

Trước khi xem dashboard, phải cố định **protocol**:

| Nhóm | Thông số cần ghi | Vì sao cần |
|---|---|---|
| App | Version/build/commit, release/debug, compiler optimization | Build debug khác release |
| Tool | Macrobenchmark/XCTest/Instruments version, metric definition | API và thống kê có thể đổi |
| Thiết bị | Model, OS/API, refresh rate, RAM tier | Hiệu năng khác nhau |
| Trạng thái | Cold/warm, first install/upgrade, account, DB fixture | Startup path khác nhau |
| Mạng | Wi-Fi/cellular/throttle profile, RTT, backend version | Network tail latency |
| Tải | Số rows, ảnh kích thước, cache warm/cold, pending outbox | Workload ảnh hưởng CPU/RAM |
| Vận hành | Battery, charging, thermal, brightness, background load | Throttling và pin |
| Thống kê | n, warm-ups, repetitions, P95 method, exclusions | Không so mẫu lệch |
| Bằng chứng | Run ID, raw samples, trace/perf report, owner | Kiểm toán/regression |

**Tuyệt đối không thay đổi protocol giữa baseline và RC** rồi kết luận chênh lệch do source code. Ví dụ baseline debug trên emulator nhưng RC release trên iPhone là không so sánh được.

### Một chu trình chuẩn

~~~mermaid
flowchart TD
    A["Chốt budget & workload"] --> B["Chuẩn hóa thiết bị/build/mạng"]
    B --> C["Warm-up có ghi nhận"]
    C --> D["Lặp benchmark + lưu samples"]
    D --> E["Đối chiếu P50/P95/P99 và baseline"]
    E --> F{"Đạt ngưỡng và đủ dữ liệu?"}
    F -->|Không| G["Profile Perfetto/Instruments + tìm root cause"]
    G --> H["Sửa có kiểm soát; retest cùng protocol"]
    H --> D
    F -->|Có| I["Duyệt gate + theo dõi rollout"]
~~~

“Đã đo một lần thấy 1,2 giây” là thông tin khởi đầu, **không đủ** cho release budget P95. Biến động CPU, background apps, thermal và network làm một lần đo thiếu đại diện.

## 28. Percentile: P95 không phải 95% của trung bình

Cho n phép đo đã sắp xếp tăng, một định nghĩa phổ biến là **nearest-rank percentile**:

\[
P_{95}=x_{\lceil 0.95n\rceil}.
\]

Với n=20, phần tử thứ 19 (đếm từ 1) là P95. Với n=120, phần tử thứ **114** là P95. Có nhiều quy tắc nội suy percentile khác nhau; **phải thống nhất một phương pháp** khi so baseline và RC.

Ví dụ 20 thời gian startup (ms), đã sắp xếp:

~~~text
900, 920, 940, 960, 970,
980, 1000, 1020, 1040, 1070,
1100, 1120, 1140, 1160, 1180,
1230, 1280, 1370, 1750, 3400
~~~

Nearest-rank P95 là **1.750 ms**, không phải 3.400 ms (P100), và trung bình vẫn có thể bị một điểm 3.400 ms kéo lên. Đây là **bộ dữ liệu nhỏ minh họa thuật toán**, **không** tự đủ sample cho budget n≥120.

### Sample count không đồng nghĩa confidence

Ngay cả 120 lần đo trên **một điện thoại** có thể tương quan do cùng thermal/cache/OS. Nếu muốn quyết định cho hàng triệu users, cần kết hợp distribution theo nhiều thiết bị, OS, network, sampling consent và production telemetry. Trong CI, repeated benchmark giúp bắt regression **trong lab cohort**, không suy ra mọi máy người dùng.

## 29. Budget headroom, mức vượt và regression

Với metric “càng thấp càng tốt”:

\[
\text{headroom}=B-M,
\quad
\text{overrun\%}=\frac{M-B}{B}\times100\%\ (M>B).
\]

Trong đó \(B\) là budget, \(M\) là measured. Regression so baseline \(M_0\):

\[
\text{regression\%}=\frac{M-M_0}{M_0}\times100\%.
\]

Ví dụ budget P95=400 ms, measured=420 ms:

- Headroom = 400−420 = **−20 ms**.
- Overrun = 20/400×100% = **5%**.
- Nếu baseline=350 ms, regression=70/350×100% = **20%**.

Nếu budget tuyệt đối PASS nhưng regression guard fail, **không tự chấp thuận**. Cũng cần loại trừ biến động ngẫu nhiên bằng baseline run cùng device/protocol và độ tin cậy thống kê phù hợp.

**Khi metric “càng cao càng tốt”** (cache hit %, success rate), điều kiện/định nghĩa headroom phải đảo dấu; không dùng nguyên hàm so `measured <= target`.

## 30. Android Macrobenchmark: đo cold startup đúng điều kiện

Dùng Jetpack Benchmark Macrobenchmark trong **module test riêng**, targeting app non-debuggable/profileable phù hợp, trên thiết bị thực khi có thể. Đoạn dưới là skeleton, không tự thiết lập Gradle/test APK:

~~~kotlin
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.StartupTimingMetric
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ColdStartupBenchmark {
    @get:Rule
    val benchmark = MacrobenchmarkRule()

    @Test
    fun coldLaunch() {
        benchmark.measureRepeated(
            packageName = "com.example.fieldtickets",
            metrics = listOf(StartupTimingMetric()),
            iterations = 10,
            startupMode = StartupMode.COLD,
            setupBlock = {
                pressHome()
            }
        ) {
            startActivityAndWait()
        }
    }
}
~~~

**`iterations=10` chỉ minh họa API**, không đủ thay yêu cầu n≥120 của fixture trong bài. Cần nhiều lần/runs theo protocol, giữ release variant, device state, compilation mode/Baseline Profile và loại bỏ measurement run không hợp lệ theo chính sách đã xác định.

Nguồn: [Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).

### Giới hạn

- `StartupMode.COLD` do benchmark framework quản lý process; không tự gọi `force-stop` sau mỗi vòng vì force-stop có hệ quả riêng với worker.
- Không đo debug build rồi dùng số đó làm release gate.
- Có thể đo thêm warm/hot, nhưng ghi **các phân phối riêng**.
- `StartupTimingMetric` không tự biến first frame thành nội dung thực sự usable nếu app chỉ render skeleton.
- Nếu Baseline Profile/compilation mode thay đổi, so baseline phải cùng điều kiện hoặc báo thay đổi rõ.

## 31. Android Compose: báo fully drawn đúng lúc

Với Jetpack Compose tích hợp AndroidX Activity tương ứng, có thể báo khi màn hình đã có trạng thái có thể sử dụng:

~~~kotlin
import androidx.activity.compose.ReportDrawnWhen
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

sealed interface TicketHomeState {
    data object Loading : TicketHomeState
    data class Ready(val count: Int) : TicketHomeState
    data object Empty : TicketHomeState
    data object Error : TicketHomeState
}

@Composable
fun TicketHome(
    state: TicketHomeState,
    onRetry: () -> Unit
) {
    val actionable = when (state) {
        TicketHomeState.Loading -> false
        is TicketHomeState.Ready -> true
        TicketHomeState.Empty -> true
        TicketHomeState.Error -> true // Có retry/fallback thật.
    }

    ReportDrawnWhen { actionable }

    when (state) {
        TicketHomeState.Loading ->
            CircularProgressIndicator()
        is TicketHomeState.Ready ->
            Text("Có ${state.count} phiếu")
        TicketHomeState.Empty ->
            Text("Không có phiếu")
        TicketHomeState.Error ->
            Button(onClick = onRetry) {
                Text("Có lỗi tải dữ liệu — Thử lại")
            }
    }
}
~~~

**Điểm thiết kế:** `ReportDrawnWhen` chỉ mang ý nghĩa đúng nếu `Ready/Empty/Error` thực sự cung cấp **nội dung/CTA có thể dùng**. Ví dụ `Error` chỉ là dòng text không có retry/screen xử lý thì không nên gọi là hoàn toàn actionable. Khi xây sản phẩm, cần gắn view-state và scope của *first activity* với semantics fully drawn; không gọi mỗi lần refresh là một app launch mới.

Tài liệu: [Android App startup time — ReportDrawnWhen](https://developer.android.com/topic/performance/issues/launch-time).

## 32. Android: FrameTimingMetric và thao tác cuộn

Đo scroll riêng với startup:

~~~kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkRule
import androidx.benchmark.macro.StartupMode
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import androidx.test.uiautomator.Direction
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class TicketScrollBenchmark {
    @get:Rule val benchmark = MacrobenchmarkRule()

    @Test
    fun scrollTwoHundredTickets() {
        benchmark.measureRepeated(
            packageName = "com.example.fieldtickets",
            metrics = listOf(FrameTimingMetric()),
            startupMode = StartupMode.WARM,
            iterations = 5,
            setupBlock = {
                pressHome()
            }
        ) {
            startActivityAndWait()

            val list = device.findObject(
                By.res("ticket_list")
            )
            requireNotNull(list) {
                "Không tìm thấy danh sách benchmark"
            }
            list.setGestureMargin(device.displayWidth / 5)
            list.fling(Direction.DOWN)
        }
    }
}
~~~

**Điều kiện:** UI Automator phải nhìn được `ticket_list`. Với Compose có thể bật `testTagsAsResourceId` ở semantics tree theo API đúng phiên bản, hoặc dùng locator thực. Test fixture cần **200 phiếu và ảnh seed giống nhau** ở baseline/RC. Các import/library version cần được cấu hình trong module benchmark.

Đừng chỉ đo “fling một lần” rồi kết luận mọi cuộn đều đạt; cần đo chiều ngược, cache cold/warm, người dùng cuộn nhanh/nhẹ, low/mid devices và kiểm lifecycle.

## 33. Android đo sâu: Perfetto, Android Studio Profiler, JankStats

| Công cụ | Công việc | Bằng chứng |
|---|---|---|
| **Perfetto/System Trace** | Main/render threads, binder, frame timeline, scheduling | Slices/traces gắn build |
| **Android Studio Profiler** | CPU, allocations, memory, network | Heap sample/CPU/network view |
| **Macrobenchmark** | App startup/scroll scenarios lặp lại | `StartupTimingMetric`, `FrameTimingMetric` |
| **JankStats** | Per-frame jank trong app với state context | Frame events theo screen/state |
| **Android vitals** | Production startup, slow/frozen frames, stability theo định nghĩa Play | Cohort theo version/device |
| **Baseline Profiles** | Cải thiện path code thường dùng lúc startup | So same compilation mode/profile |

**Không dùng bản đồ nhiệt CPU/GC để tự suy phỏng đoán không có test oracle.** Cần liên kết spike với thời điểm user bị chậm, stack trace/slices và thao tác cụ thể. Vitals production có thời gian trễ và chỉ bao phủ người dùng/thiết bị báo dữ liệu; dashboard trống ≠ 0 lỗi.

### Profile trước khi sửa

1. Tái hiện thao tác trên một device/protocol ổn định.
2. Thu trace baseline.
3. Xác định vùng thời gian tốn lớn nhất, thread đang chạy/đợi gì.
4. Sửa **một nguyên nhân có chứng cứ** (ví dụ decode bitmap full-size trên main).
5. Chạy lại cùng benchmark và kiểm memory/network không regress.
6. Không tuyên “sửa xong” chỉ từ một trace sau sửa nhanh hơn.

## 34. Android: đo network bằng monotonic clock và EventListener

Với OkHttp, **EventListener** quan sát các giai đoạn request, giúp tách connection/DNS/TLS/request/response. Ví dụ ghi duration tổng call được theo dõi:

~~~kotlin
import android.os.SystemClock
import okhttp3.Call
import okhttp3.EventListener
import java.io.IOException

class TimedCallListener(
    private val record: (Long, Boolean) -> Unit
) : EventListener() {
    private val startNs =
        SystemClock.elapsedRealtimeNanos()

    override fun callEnd(call: Call) {
        val durationMs =
            (SystemClock.elapsedRealtimeNanos() - startNs) /
                1_000_000L
        record(durationMs, true)
    }

    override fun callFailed(
        call: Call,
        ioe: IOException
    ) {
        val durationMs =
            (SystemClock.elapsedRealtimeNanos() - startNs) /
                1_000_000L
        record(durationMs, false)
    }
}
~~~

Đây là **instrumentation skeleton**, cần gắn bằng `EventListener.Factory` trên OkHttpClient đúng build và scope. Khi ghi metric thực, còn cần `endpointCategory`, request ID (pseudonymous), network profile, bytes/response status/cache source; không log raw token, URL có query nhạy cảm hay payload phiếu.

**`callFailed` không chứng minh server chưa commit**. Timeout/reset có thể xảy ra sau POST thành công; logic retry phải idempotent. `callEnd` chỉ nói HTTP call hoàn tất trong phạm vi client, không có nghĩa UI đã render nội dung.

## 35. iOS: đo launch với XCTest performance metrics

XCUITest performance test cho launch:

~~~swift
import XCTest

final class FieldAppLaunchMetricsTests: XCTestCase {
    func testLaunchDuration() {
        measure(
            metrics: [
                XCTApplicationLaunchMetric()
            ]
        ) {
            XCUIApplication().launch()
        }
    }
}
~~~

Apple cũng cung cấp `XCTApplicationLaunchMetric(waitUntilResponsive:)` với semantics cụ thể về first frame/responsive/extended launch. **Đọc đúng tài liệu phiên bản XCTest đang dùng**, không gọi mọi measurement này là TTID/TTFD Android.

### Tách thời gian màn hình có thể thao tác

Một UI test khác có thể chờ:

~~~swift
import XCTest

final class TicketReadyUITests: XCTestCase {
    func testActionableTicketList() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-fixture", "tickets_200"
        ]
        app.launch()

        let row = app.buttons["ticket_row_42"]
        XCTAssertTrue(
            row.waitForExistence(timeout: 10),
            "Không thấy danh sách phiếu có thể thao tác"
        )
        XCTAssertTrue(row.isHittable)
    }
}
~~~

**`waitForExistence` không tự cho số đo launch duration chính xác**, vì UI automation có polling/overhead. Để đo budget `time_to_actionable`, cần **custom signpost/app instrumentation** hoặc test harness đo event timestamps đã chuẩn hóa, rồi kiểm UI assertion đúng; không lấy thẳng `waitForExistence` elapsed time làm performance benchmark P95.

Nguồn: [Apple XCTest Performance Tests](https://developer.apple.com/documentation/xctest/performance-tests), [XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric).

## 36. iOS os_signpost/Instruments: đo đúng khoảng việc

Trong app iOS được hỗ trợ, có thể đặt signpost quanh tải phiếu để profile bằng Instruments:

~~~swift
import Foundation
import os

final class TicketLoader {
    private let signposter = OSSignposter(
        subsystem: "com.example.fieldtickets",
        category: "Performance"
    )

    func load(
        fetch: () async throws -> [String]
    ) async throws -> [String] {
        let interval =
            signposter.beginInterval("LoadTickets")
        defer {
            signposter.endInterval(
                "LoadTickets",
                interval
            )
        }

        return try await fetch()
    }
}
~~~

**Khoảng signpost `LoadTickets` bắt đầu/kết thúc đúng hàm `fetch`**; nếu hàm này chỉ trả JSON và UI mất thêm 200 ms render, signpost **không** bao gồm render. Muốn đo `tap_to_actionable`, đặt mốc end khi UI đạt trạng thái có thể tương tác, không ở `URLSession` callback.

Khi tối ưu, nên có signposts riêng cho `AuthHydrate`, `DBRead`, `NetworkFetch`, `DecodeImage`, `RenderReady` để thấy critical path. Đừng ghi email/nội dung ticket vào signpost payload, chỉ dùng mã trace không nhạy cảm.

## 37. iOS network: URLSessionTaskMetrics và transaction scope

`URLSessionTaskMetrics` có dữ liệu giao dịch như timing fetch/response, DNS/connect/TLS khi có, số bytes theo trường metric được hỗ trợ và redirect/cache. Có thể quan sát qua `URLSessionTaskDelegate`:

~~~swift
import Foundation

final class NetworkMetricsRecorder:
    NSObject, URLSessionTaskDelegate {

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didFinishCollecting metrics: URLSessionTaskMetrics
    ) {
        for item in metrics.transactionMetrics {
            guard
                let begin = item.fetchStartDate,
                let end = item.responseEndDate
            else {
                continue
            }

            let milliseconds =
                end.timeIntervalSince(begin) * 1_000
            // Gửi aggregate số đo đã phân loại endpoint.
            // Không log request URL/token/response body.
            _ = milliseconds
        }
    }
}
~~~

**Đây là skeleton**, cần tạo `URLSession` với delegate thật, xử lý delegate queue/thread-safety và classify redirect/cache. `transactionMetrics` không luôn tương ứng đúng **một** logical API operation; có thể có redirect/multiple transactions. Client elapsed latency cần định nghĩa start/end khác với server processing và user-visible data ready.

### Backend time vẫn cần telemetry riêng

- Correlate request với **server trace ID** không chứa PII.
- Backend service time, DB time, queue time giúp tìm bottleneck.
- Một API mất 1,2 giây có thể gồm 950 ms server hoặc 50 ms server + 1.150 ms network; remediation khác nhau.
- Không log raw URLs nếu chứa access token/query nhạy cảm.
- Account-level analytics phải tuân theo consent/policy.

## 38. iOS memory/responsiveness: Instruments, XCTest và Organizer

| Công cụ | Có thể dùng cho | Giới hạn cần nói |
|---|---|---|
| Instruments **Allocations/Leaks** | Retained objects, Swift/Obj-C allocations | Allocation không bằng toàn footprint |
| Instruments **Time Profiler** | CPU call stacks/hot path | Sample-based, không xác nhận UX một mình |
| Instruments **Core Animation/SwiftUI** | Hitches, layout/render hotspots | Cần device/OS và workload phù hợp |
| Xcode **Memory Graph Debugger** | Cycles/retained view controllers | Debugger overhead, không là production percentile |
| XCTest `XCTMemoryMetric` | Memory performance của code/process test đo được | Không tự đồng nhất với memory peak app UI process |
| XCTest `XCTHitchMetric` | Hitches trong performance scenario | Phụ thuộc phiên bản/tool coverage |
| **Xcode Organizer** | Phân phối launch, memory, responsiveness, battery của app phân phối | Có thể “Insufficient usage data available” |
| **MetricKit** | System-collected app metrics/diagnostics theo API | Không đảm bảo realtime/đủ mỗi thiết bị |

Apple có thay đổi lớp MetricKit trong SDK mới: ưu tiên xem API `MetricResult`/metrics hiện hành khi được cung cấp; tránh sao chép code dùng các lớp `MX...Metric` cũ mà không kiểm deprecation.

Nguồn: [Analyzing performance of shipping apps](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app), [MetricKit](https://developer.apple.com/documentation/metrickit), [Reducing your app’s memory use](https://developer.apple.com/documentation/xcode/reducing-your-app-s-memory-use).

## 39. CI performance gates cần thông minh với biến động số đo

Một pipeline nên có:

~~~mermaid
flowchart TD
    A["RC artifact + bench config"] --> B["Chạy trên device tier cố định"]
    B --> C["Thu raw samples + traces"]
    C --> D["Kiểm đủ n, build, environment"]
    D --> E{"Data hợp lệ?"}
    E -->|Không| F["INSUFFICIENT_EVIDENCE"]
    E -->|Có| G["Tính P95, bytes, requests, memory"]
    G --> H{"Vượt hard budget / regression?"}
    H -->|Có| I["BLOCK, profile, tạo issue"]
    H -->|Không| J["PASS, canary theo dõi"]
~~~

**Hãy tránh hai thái cực:** mỗi commit chạy 120 lần benchmark trên mọi device (quá đắt, chậm), hoặc chỉ benchmark thủ công một lần trước release (bỏ sót regression sớm). Phân tầng: microbench/unit trên PR, macrobench hàng ngày, full device matrix cho RC và production telemetry khi rollout.

### Chẩn đoán không làm mất tính nghiêm

- Có thể chạy lại cùng test để tìm environment noise, nhưng lưu **first-run result**.
- Không đổi threshold sau khi đã thấy RC fail.
- Không bỏ sample chậm chỉ vì “nó làm P95 xấu”; quy tắc outlier phải đặt trước.
- Nếu device nóng/battery yếu không đúng protocol, ghi `INVALID_RUN` với bằng chứng rồi đo lại, không mặc định PASS.
- Một P0/P1 OOM/jetsam/data loss có thể chặn phát hành bất kể metric P95 khác đẹp.

## 40. Từ performance issue đến fix và verify

| Dấu hiệu | Nguyên nhân giả định | Thử nghiệm khẳng định | Fix có thể |
|---|---|---|---|
| TTID Android cao | DI/sync disk init trên main | Startup trace stack/slice | Deferred/noncritical init |
| TTID tốt, TTFD chậm | Data fetch/DB hydrate/network | TTFD reporter + trace | Cache/parallel safe reads |
| iOS first draw chậm | Heavy App/Scene init, eager SDK | Launch Time Profiler | Lazy setup, shrink critical path |
| Tap feedback chậm | Synchronous validation/DB trên main | Input-to-frame trace | Move I/O off UI thread |
| Scroll jank với ảnh | Bitmap decode/layout churn | Frame trace+allocations | Downsample, reuse/lazy loading |
| API p95 chậm | Server wait hoặc connection churn | Client+server spans | Keepalive, backend query/index |
| 5 requests thay vì 3 | Duplicate observers/prefetch | Network trace, call count | Deduplicate/cancel or batch |
| Memory tăng sau xem ảnh | Oversized cache/retained Activity/VC | Heap snapshot, repeated passes | Bound cache, fix references |
| App bị iOS jetsam | Memory footprint pressure | Organizer/termination reports | Reduce peak image/video allocations |
| CPU/pin tăng khi sync | Retry storm/polling | Battery/profiler/network timeline | Backoff, WorkManager/BGTask policy |

**Sửa và kiểm hồi quy cả bốn chiều.** Một fix giảm startup 300 ms nhưng tăng memory 90 MiB trên thiết bị ít RAM có thể làm app bị kill khi background, khiến startup thực tế tệ hơn.

### Performance budget là một chu trình

1. **Define:** người dùng cần gì, KPI nào đại diện, giới hạn nào hợp lý.
2. **Measure:** đúng build/device/network/workload, đủ raw samples.
3. **Diagnose:** trace nguyên nhân chứ không suy từ mỗi con số P95.
4. **Change:** sửa bottleneck có kiểm soát và test tính đúng đắn.
5. **Verify:** so baseline, memory/network regressions và security/a11y.
6. **Operate:** canary/production metrics, guardrails, tiếp tục cải thiện.

## 41. Ma trận 80 ca đo và kiểm ngân sách hiệu năng

Đây là **kế hoạch kiểm thử** chứ không phải 80 ca đã chạy. Mỗi ca mặc định **NOT RUN** cho đến khi có run ID/raw samples và bằng chứng trên đúng platform/build. `PF` là mã kiểm thử *Performance*; các threshold phải đến từ policy được phê duyệt trước khi đo.

| ID | Kịch bản / biên kiểm tra | Oracle cần có |
|---|---|---|
| PF-01 | Android cold launch từ process chưa chạy | TTID đúng định nghĩa; không trộn warm |
| PF-02 | Android warm start còn process | Tách cohort warm |
| PF-03 | Android hot start từ background | Tách hot/resume |
| PF-04 | Android TTID < budget nhưng TTFD chậm | Hai budget đánh độc lập |
| PF-05 | Android `reportFullyDrawn` gọi khi chỉ có splash | Phát hiện fully-drawn marker giả |
| PF-06 | Android startup screen có lỗi network | Đến actionable error/retry, không endless loading |
| PF-07 | Android cold start lần đầu cài | Không lấy thay ổn định cold launch |
| PF-08 | Android upgrade DB với pending draft | Không mất dữ liệu, đo upgrade riêng |
| PF-09 | Android Macrobenchmark debug vs release | Chỉ đúng release-like artifact |
| PF-10 | Android Baseline Profile thay đổi | So compilation mode có ghi nhận |
| PF-11 | Android app process kill rồi mở lại | Startup type và state restored đúng |
| PF-12 | Android startup từ deeplink/push | Đúng route/auth và marker |
| PF-13 | iOS first draw qua XCTApplicationLaunchMetric | Dùng đúng semantics/tool |
| PF-14 | iOS actionable state có custom marker | Không coi first draw là ready |
| PF-15 | iOS app prewarming/optimized launch | Tách phân phối với cold không prewarm |
| PF-16 | iOS resume sau suspended | Không gộp cold launch |
| PF-17 | iOS DB upgrade/cache hydration | Đo riêng migration path |
| PF-18 | iOS launch trên iPhone đời cũ hỗ trợ | Có device cohort đại diện |
| PF-19 | iOS Xcode Organizer insufficient data | Không tuyên 0 lỗi/0 ms |
| PF-20 | iOS startup có auth expired | Actionable error/re-auth đúng |
| PF-21 | Tap-to-feedback Android | Timestamp đúng event và UI response |
| PF-22 | Tap-to-actionable Android | Màn hình mới thật sự sử dụng được |
| PF-23 | Tap-to-feedback iOS | Tách feedback khỏi business completion |
| PF-24 | Tap-to-actionable iOS | Custom signpost/semantics hợp lệ |
| PF-25 | UI spinner biến mất vì API 500 | Không đánh READY giả |
| PF-26 | UI dùng cache thuộc account cũ | Security hard blocker |
| PF-27 | Android FrameTimingMetric list 200 rows | Jank metric theo refresh rate |
| PF-28 | iOS XCTest/Instruments hitch list 200 | Đúng UI scenario và tool |
| PF-29 | Màn 60 Hz | Chu kỳ lý tưởng ~16,67 ms |
| PF-30 | Màn 120 Hz | Chu kỳ lý tưởng ~8,33 ms |
| PF-31 | Scroll có một frame frozen dài | Không bị average FPS che |
| PF-32 | Decode bitmap full-size trên main | Trace tìm CPU/memory spike |
| PF-33 | Compose recomposition tăng khi filter | Check layout/draw slices |
| PF-34 | SwiftUI frequent view updates | Instruments tìm nguyên nhân |
| PF-35 | Keyboard/IME overlay khi tap | Interaction sample hợp lệ |
| PF-36 | Reduce Motion/Dynamic Type | Không phá accessibility để tối ưu |
| PF-37 | Client API latency gồm DNS/TLS/transfer | Không chỉ dùng server latency |
| PF-38 | API redirect/multi-transaction | Request count/metrics scope rõ |
| PF-39 | HTTP 304 cache hit | Traffic/latency tính đúng contract |
| PF-40 | Payload encoded vs decoded bytes | Đúng byte definition |
| PF-41 | 1 KiB so 1 KB | Không sai 1024 vs1000 |
| PF-42 | Android duplicate GET do observer | Số requests vượt budget |
| PF-43 | iOS pagination / batch fetch | Không phát sinh N+1 |
| PF-44 | API response 200 nhưng UI parse chậm | Tách network và actionable |
| PF-45 | `LAB_CELLULAR` vs `LAB_WIFI` | Không gộp cùng P95 |
| PF-46 | Offline cache còn giá trị | Hiển thị stale/fresh đúng |
| PF-47 | Offline local save pending | Không gọi là server acknowledged |
| PF-48 | Server commit rồi response mất | Retry same idempotency key |
| PF-49 | 429 retry-after/backoff | Không spam backend |
| PF-50 | 401 session refresh | Không retry bằng account khác |
| PF-51 | 409/412 conflict | Không optimize bằng stale overwrite |
| PF-52 | Network switch Wi-Fi/cellular | Không duplicate requests vô cớ |
| PF-53 | Android peak app PSS khi xem 100 ảnh | Đúng metric/công cụ, peak ≤budget |
| PF-54 | Android Java heap vs native allocations | Không coi Java heap = total |
| PF-55 | Android bitmap texture/cache spike | Downsample/cache bounded |
| PF-56 | Android process kill do low memory | State restoration, no data loss |
| PF-57 | Android memory leak sau 10 lần navigation | Retained graph/plateau |
| PF-58 | iOS physical footprint khi xem 100 ảnh | Không so trực tiếp với Android PSS |
| PF-59 | iOS jetsam/EXC_RESOURCE | Có diagnostic và recovery |
| PF-60 | iOS retain cycle ViewController/SwiftUI | Instruments allocations/leaks |
| PF-61 | Memory cache giữ sau screen | So policy/steady state, không suy leak ngay |
| PF-62 | GC/ARC/heap dump làm thay số | Giữ protocol nhất quán |
| PF-63 | Đo peak khi battery thấp/thermal nóng | INVALID nếu khác protocol, ghi lý do |
| PF-64 | Android/iOS thiết bị RAM tier thấp | Không lấy flagship thay evidence |
| PF-65 | Ảnh 4.000×3.000 RGBA | Tính ~45,78 MiB decoded bytes |
| PF-66 | Large dataset 200→2.000 rows | Kiểm scaling và pagination |
| PF-67 | Startup regression dù dưới absolute budget | Regression guard BLOCK nếu vượt |
| PF-68 | Budget pass nhưng một crash P1 | Release hard blocker |
| PF-69 | Nearest-rank percentile n=20 | Chọn rank 19; không tuyên đủ n120 |
| PF-70 | Nhiều samples cùng một device | Không coi là mọi user production |
| PF-71 | Baseline và RC khác network profile | Không so trực tiếp |
| PF-72 | Baseline debug, RC release | INSUFFICIENT_EVIDENCE |
| PF-73 | Device model bị thay trong RC | Kiểm cohort matching |
| PF-74 | Warmup không đồng đều | Đánh run invalid theo policy trước |
| PF-75 | CI nhiều shards/thermal contention | Controlled runner và logs |
| PF-76 | First-attempt benchmark fail rồi auto-retry | Lưu đầy đủ outcome |
| PF-77 | User B thấy ticket A vì cached fast path | Security BLOCK |
| PF-78 | RC chưa có enough samples | INSUFFICIENT_EVIDENCE |
| PF-79 | iOS/Android network budgets gộp sai metric | Platform-specific verdict |
| PF-80 | Staged rollout error/latency tăng | Halt/pause/flag/hotfix có owner |

### Sử dụng ma trận

- Chọn tập **required tests** theo critical journeys và platform: không đánh `PF-58` PASS bằng kết quả Android.
- `NOT APPLICABLE` phải có lý do; không đếm N/A như PASS.
- Một ca fail cần giữ **raw metric/tool trace và lỗi nghiệp vụ** (nếu có), không chỉ screenshot dashboard đỏ.
- **Phân biệt test plan và test report**: các mã PF-01..PF-80 ở đây chưa có status PASS thật.
- Dùng **đúng metric definitions** khi so dữ liệu giữa Android/iOS hoặc giữa bản đang chạy và RC.

## 42. Fixture thực hành: performance review bản 3.2.0 RC-02

### 42.1. Tình huống và phạm vi

Ứng dụng **Phiếu hiện trường** bản `3.2.0-rc02` chuẩn bị phát hành. QA đo hai bản build độc lập trên Android/iOS, với **cùng logic nghiệp vụ nhưng budget đo riêng**:

- **Android D**: `versionCode=3207`, thiết bị tham chiếu Android API 35 thuộc nhóm **mid**, màn 60 Hz, release-like benchmark target, app account A.
- **iPhone I**: `buildNumber=512`, một iPhone đời cũ còn hỗ trợ, iOS 18, màn 60 Hz, iOS performance/test build phù hợp, app account A.
- **Backend:** API `tickets-v4`, fixture 200 phiếu và 100 ảnh thumbnail, cùng nội dung trước mỗi benchmark; không truy cập phiếu thật.
- **Mạng:** `LAB_WIFI` RTT 40 ms, 30 Mbps down / 10 Mbps up, loss 0%, backend staging cố định. Network profiler đo client-observed latency của GET list và response body bytes theo cùng loại payload.
- **Tài khoản:** A có quyền xem/sửa; B không có quyền; mọi cache riêng account. Mọi test account-switch và auth isolation trong required suite đã PASS; không có P0/P1 open issues theo dữ liệu đề.
- **Đơn vị:** ms; KiB với 1 KiB=1024 bytes; MiB với 1 MiB=1.048.576 bytes; jank rate tính trên tool definition cố định trong cùng thiết bị.
- **Mẫu:** mỗi metric P95 startup/tap/network/body bytes có **120 lần đo hợp lệ/nền tảng**; jank lấy **1.000 frames/nền tảng**; peak memory lấy **10 lượt workload/nền tảng**. Cấu hình baseline và RC là giống nhau. Các số P95/peak là **kết quả tổng hợp giả định đã cung cấp**, không có raw 120 số; người học không được bịa bộ dữ liệu gốc.
- **Budget policy:** tất cả gates trong mục 42.2 là **HARD**. Đối với P95 latencies, P95 network bytes, peak memory **và jank rate**, phải đạt **ngưỡng tuyệt đối** *và* **không tăng quá 10% tương đối so baseline**. Request count phải ≤3, **không** áp regression guard 10% cho count. Safety không có P0/P1 mở; data integrity/security vẫn là hard gate độc lập.
- **Minimum samples:** ≥120 cho các P95; ≥1.000 frames cho jank; ≥10 passes cho memory. Không đủ mẫu → `INSUFFICIENT_EVIDENCE`, không mặc định PASS.
- **Mọi ngưỡng của fixture là giả định nội bộ**, không phải Android/Apple store rule hay kết quả thực của người dùng.

### 42.2. Thresholds per platform

| ID/gate | Android D budget | iPhone I budget | Điều kiện |
|---|---:|---:|---|
| `ST-1` First frame/draw P95 | ≤1.800 ms | ≤1.500 ms | Startup riêng theo platform |
| `ST-2` Actionable content P95 | ≤2.700 ms | ≤2.500 ms | Android TTFD/reportFullyDrawn; iOS marker riêng |
| `IN-1` Tap-to-feedback P95 | ≤100 ms | ≤100 ms | Tap mở chi tiết |
| `IN-2` Tap-to-actionable P95 | ≤400 ms | ≤400 ms | Đúng phiếu, có thể thao tác |
| `IN-3` Jank rate scroll | ≤3,0% | ≤3,0% | 1.000 frames theo tool/platform |
| `NW-1` GET list client latency P95 | ≤900 ms | ≤900 ms | LAB_WIFI |
| `NW-2` Body bytes GET list P95 | ≤220 KiB | ≤220 KiB | Encoded response body, cùng convention |
| `NW-3` Requests mỗi logical list refresh | ≤3 | ≤3 | Một lần refresh |
| `ME-1` Peak app memory workload | ≤200 MiB | ≤180 MiB | Android PSS; iOS physical footprint |
| `SAFE` | 0 P0/P1; không mất draft/lộ account | 0 P0/P1; không mất draft/lộ account | Hard gate độc lập |

**Lưu ý:** `ST-1` Android TTID và `ST-1` iOS first-draw metric **không có nghĩa đo chính xác như nhau**; chỉ xét từng budget của từng nền tảng. `ME-1` Android PSS và iOS physical footprint **không là cùng metric**.

### 42.3. Baseline hợp lệ trước RC

Các kết quả của build **3.1.9** đã đo lại bằng cùng protocol ngay trước RC-02:

| Metric | Android baseline | iOS baseline |
|---|---:|---:|
| ST-1 first draw P95 | 1.600 ms | 1.380 ms |
| ST-2 actionable P95 | 2.300 ms | 2.420 ms |
| IN-1 feedback P95 | 80 ms | 90 ms |
| IN-2 actionable P95 | 360 ms | 360 ms |
| IN-3 jank rate | 30/1.000 = 3,0% | 24/1.000 = 2,4% |
| NW-1 API latency P95 | 790 ms | 880 ms |
| NW-2 body bytes P95 | 200 KiB | 200 KiB |
| NW-3 requests/refresh | 3 | 3 |
| ME-1 peak memory | 185 MiB | 165 MiB |
| SAFE | PASS | PASS |

**Baseline không phải giá trị target tự động**; nó giúp tính regression. Ví dụ baseline Android jank ở đúng ngưỡng 3% nên một bản mới 3,1% có thể đã vượt absolute budget dù chỉ tăng ít về mặt tương đối.

### 42.4. Dữ liệu RC-02 đã tổng hợp

| Metric | Android RC-02 | iPhone RC-02 |
|---|---:|---:|
| ST-1 first draw P95 | 1.710 ms | 1.460 ms |
| ST-2 actionable P95 | 2.600 ms | 2.630 ms |
| IN-1 feedback P95 | 86 ms | 93 ms |
| IN-2 actionable P95 | 430 ms | 380 ms |
| IN-3 jank | 50/1.000 = 5,0% | 25/1.000 = 2,5% |
| NW-1 API latency P95 | 850 ms | 960 ms |
| NW-2 encoded body P95 | 235 KiB | 205 KiB |
| NW-3 requests/refresh | **5** | **3** |
| ME-1 peak memory | 214 MiB | 174 MiB |
| SAFE | 0 P0/P1, all required data/security tests PASS | 0 P0/P1, all required tests PASS |

**Các giả định về source measurement đã đáp ứng đủ mẫu và không có telemetry bị mất trong fixture.** Khi làm thực tế, một số đo không có denominator/OS/build sẽ là `INSUFFICIENT_EVIDENCE`.

### 42.5. Các dấu hiệu để điều tra, chưa phải nguyên nhân đã xác nhận

- Android `IN-2`/`IN-3` chậm, `ME-1` vượt ngưỡng → **giả thuyết** decode ảnh lớn trên main thread/bitmap cache quá mức. Chưa có trace xác nhận, không tuyên đã tìm ra root cause.
- Android `NW-3=5` thay vì 3 → **giả thuyết** observer subscribe trùng hoặc extra prefetch. Cần request trace để phân loại chính xác.
- iOS `ST-2`/`NW-1` không đạt → **giả thuyết** auth hydrate và network waterfalls. Cần Xcode Instruments signposts + URLSessionTaskMetrics/backend traces.
- Mọi tối ưu cần retest same build protocol và tính đúng security/offline; không vô hiệu auth checks để giảm startup.

## 43. Timeline T0–T19: một đợt đánh giá trước phát hành

Các mốc dưới đây dùng **ngày 15/12/2026, giờ Việt Nam (UTC+7)**. Mỗi lần benchmark trong bảng là một **lô đo lặp trên fixture reset**, không phải một người dùng mở app 120 lần liên tục trong một session.

| Mốc | Giờ | Sự kiện/bằng chứng |
|---|---|---|
| T0 | 08:00 | QA, Android/iOS leads ký các thresholds ở mục 42.2 **trước** khi xem RC-02. |
| T1 | 08:05 | Freeze `3.2.0-rc02` Android 3207/iOS 512, API tickets-v4, user A, 200 tickets, LAB_WIFI và device cohorts. |
| T2 | 08:15 | Baseline 3.1.9 được đối chiếu cùng thiết bị/protocol; bảng mục 42.3 là số đo tham chiếu. |
| T3 | 08:30 | Chốt 120 cold startup samples Android: first-draw P95 1.710 ms, actionable P95 2.600 ms. |
| T4 | 08:35 | Chốt 120 cold startup samples iOS: first-draw P95 1.460 ms, actionable P95 2.630 ms. |
| T5 | 08:45 | 120 tap samples Android: feedback P95 86 ms; detail actionable P95 430 ms. |
| T6 | 08:50 | 120 tap samples iOS: feedback P95 93 ms; detail actionable P95 380 ms. |
| T7 | 09:00 | Scroll 200 tickets, 1.000 frames mỗi OS: Android 50 jank frames; iOS 25. |
| T8 | 09:10 | 120 GET list samples mỗi OS: Android latency P95 850 ms; iOS P95 960 ms. |
| T9 | 09:15 | Encoded response bytes P95: Android 235 KiB; iOS 205 KiB; same payload convention. |
| T10 | 09:20 | Kiểm request traces: Android **5** requests/refresh, iOS **3**; có 120 logical refreshes mỗi OS. |
| T11 | 09:30 | 10 lượt xem 100 ảnh: peak Android PSS 214 MiB; iOS physical footprint 174 MiB. |
| T12 | 09:35 | Required data/security tests không có open P0/P1, không có OOM/jetsam confirmed trong test scope. |
| T13 | 09:40 | QA xác minh sample sizes/protocol hợp lệ; không loại bỏ outliers theo cảm tính. |
| T14 | 09:45 | Android `ST-2`: 2.600 ms dưới absolute 2.700 nhưng tăng >10% so baseline 2.300 → regression blocker. |
| T15 | 09:50 | iOS `ST-2`: 2.630 ms vượt absolute 2.500 → blocker, dù regression từ 2.420 chỉ <10%. |
| T16 | 10:00 | Android Lead lên kế hoạch Perfetto/frame/heap/network traces cho IN-2/IN-3/NW-2/NW-3/ME-1. |
| T17 | 10:10 | iOS Lead lên kế hoạch Instruments/URLSessionTaskMetrics cho ST-2/NW-1. |
| T18 | 10:20 | QA và Release Manager **NO-GO cả hai nền tảng** theo policy all-hard-gates. Không có phép bù trừ. |
| T19 | 10:30 | Tạo issue theo gate, chuẩn bị RC-03 và retest; **chưa có thao tác phát hành production** trong dữ kiện. |

### Điều không được tự suy từ timeline

- `T3/T4` công bố **P95** nhưng không có raw 120 samples → **không** được tự tính P99 hoặc confidence interval chính xác.
- `T10` có 120 refreshes mỗi OS, vì vậy Android có **600 requests** và iOS có **360** nếu mỗi refresh có đúng số requests ghi nhận. Đây là requests **đọc**, không phải server mutations.
- `T11` peak memory 214/174 là cực đại của 10 passes theo metric riêng, không phải P95 memory.
- Không được lấy P95 encoded body 235 KiB ×120 rồi gọi là tổng bytes thực: percentile **không** phải mean.
- `T12` không thấy OOM/jetsam trong phạm vi test **không** chứng minh production sẽ không bao giờ bị memory termination.
- T18 NO-GO là kết luận **trên dữ liệu fixture**, không phải đã thực sự bấm chặn release trên store.

## 44. Câu hỏi thực hành: từ budget đến quyết định phát hành

Hãy trả lời dựa trên **duy nhất** mục 42–43. Các ngưỡng và số đo đều đã được đóng băng trước khi học viên tính. Không tự thay đổi P95, baseline, device hay mục tiêu để có kết quả PASS.

### A. Khái niệm và cách đo

1. Performance budget khác SLO production và một lần benchmark thủ công như thế nào?
2. Android TTID và TTFD khác nhau ra sao; vì sao `reportFullyDrawn` sớm có thể làm số đẹp giả?
3. Vì sao không lấy iOS first-draw metric rồi gọi là TTID Android hoặc lấy iOS physical footprint so trực tiếp với Android PSS?
4. `tap-to-feedback` và `tap-to-actionable` khác nhau thế nào khi người dùng mở phiếu #42?
5. Tính thời gian một chu kỳ frame ở 60 Hz và 120 Hz. Vì sao không dùng cùng ngưỡng frame-time thô cho mọi màn hình?
6. Giải thích vì sao API server xử lý 200 ms không đồng nghĩa danh sách actionable sau 200 ms.
7. `HTTP body KiB`, số requests và time-to-ready cần những mẫu số nào khác nhau?
8. P95 nearest-rank của 20 mẫu ở mục 28 là số nào? Bộ 20 mẫu có đạt yêu cầu n≥120 của fixture không?
9. Với 120 samples, nearest-rank P95 là phần tử thứ mấy sau khi sắp xếp?
10. Có thể tự tính P99 hoặc tổng payload bytes của 120 refreshes chỉ từ bảng P95 không? Vì sao?

### B. Phép tính tuyệt đối và regression

11. Android `ST-1`: tính headroom so target và regression % so baseline. PASS/BLOCK?
12. Android `ST-2`: tính headroom và regression %. Vì sao có thể **BLOCK dù 2.600 ms ≤2.700 ms**?
13. iOS `ST-1`: headroom, regression % và verdict?
14. iOS `ST-2`: vượt absolute bao nhiêu ms, bao nhiêu % của target và regression bao nhiêu %?
15. Android `IN-1`: headroom và regression %?
16. iOS `IN-1`: headroom và regression %?
17. Android `IN-2`: vượt absolute bao nhiêu ms, bao nhiêu %; regression so 360 ms bao nhiêu %?
18. iOS `IN-2`: headroom, regression % và verdict?
19. Android `IN-3`: jank rate, mức vượt absolute theo **điểm phần trăm**, regression tương đối so baseline?
20. iOS `IN-3`: jank rate, headroom theo điểm phần trăm và regression tương đối?
21. Android `NW-1`: headroom, regression % và verdict?
22. iOS `NW-1`: vượt absolute bao nhiêu ms, bao nhiêu %, regression so baseline bao nhiêu %?
23. Android `NW-2`: vượt bao nhiêu KiB, phần trăm target và regression so baseline?
24. iOS `NW-2`: headroom, regression % và verdict?
25. `NW-3`: mỗi lần Android vượt bao nhiêu requests? Với 120 logical refreshes, Android/iOS có tổng requests bao nhiêu và Android vượt ngân sách tổng bao nhiêu?
26. `ME-1`: Android và iOS headroom; Android overrun/regression % và iOS regression %?
27. Tính memory của một bitmap RGBA 4.000×3.000×4 dưới dạng bytes và MiB. Vì sao JPEG file nhỏ không chứng minh peak RAM nhỏ?
28. Nếu 120 startup samples được lấy trên một model duy nhất, chúng có chứng minh mọi máy người dùng đều đạt budget không?
29. Tại sao không gộp iPhone I và Android D thành một P95 startup tổng?
30. Nếu một gate có measured P95 đạt target nhưng chỉ có 20 samples, status nào là đúng?

### C. Tìm nguyên nhân và quyết định

31. Liệt kê **chính xác tất cả** hard gates Android RC-02 không đạt theo policy đã đóng băng.
32. Liệt kê **chính xác tất cả** hard gates iOS RC-02 không đạt.
33. Verdict release cho từng nền tảng tại T18 là gì? Có thể phát hành riêng Android vì iOS fail không?
34. Nếu `SAFE` có một lỗi cross-account leak nhưng mọi performance metric PASS, quyết định nào ưu tiên?
35. Vì sao “chưa thấy OOM/jetsam trong 10 lần” không chứng minh ứng dụng không bao giờ bị memory kill?
36. Đề xuất các traces và thí nghiệm có thể xác nhận/loại trừ giả thuyết Android IN-2/IN-3/ME-1.
37. Đề xuất cách chẩn đoán iOS ST-2/NW-1 và phân biệt client, server, network.
38. Một phương án cache ảnh cải thiện scroll nhưng tăng peak memory 40 MiB: cần đánh giá thế nào trước khi chấp thuận?
39. Viết tối thiểu **12 ca PF-xx** nên chạy khi RC-03 đã sửa lỗi, bao phủ startup, interaction, bytes/requests, memory, correctness và production telemetry.
40. Viết **release decision memo 6–10 dòng**, nêu Android/iOS blockers, bằng chứng, owner, retest và tình trạng phát hành thực tế.

### Kết quả cần nộp

- Bảng `metric`, `platform`, `baseline`, `target`, `actual`, `headroom`, `regression%`, `sample`, `status`.
- Danh sách `PASS/BLOCK/INSUFFICIENT_EVIDENCE` theo platform, **không** tính `SAFE` bù trừ cho metric đỏ.
- Phép tính tổng requests Android/iOS và phân biệt với tổng bytes **không được suy từ P95**.
- Mỗi giả thuyết root cause đi cùng **công cụ và trace cần thu**, không coi giả thuyết là kết luận.
- Một release memo có owner và điều kiện retest trên **RC-03 cùng protocol**.
- Danh sách PF-xx được chọn; nếu chưa có kết quả run thật, để **NOT RUN**.

## 45. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự tính ngân sách, regression và quyết định Go/No-Go</summary>

### 45.1. Khái niệm và cách đo

**1.** Budget là ranh giới có định nghĩa/threshold cho kịch bản trên build/cohort cụ thể; SLO production mô tả mục tiêu chất lượng qua cửa sổ vận hành; một lần benchmark không đủ chứng minh phân phối P95 hoặc SLO.

**2.** TTID đến frame đầu, TTFD đến main content usable theo marker app; gọi `reportFullyDrawn` quá sớm lúc chỉ render skeleton sẽ làm TTFD không phản ánh thời gian user có thể sử dụng.

**3.** Apple/Android có metric sources và OS definitions khác nhau; PSS và physical footprint dù cùng MiB cũng không phải cùng cách tính. Đặt budget và đánh giá **riêng** nền tảng.

**4.** `tap-to-feedback` kết thúc khi UI phản hồi với touch, ví dụ pressed/spinner; `tap-to-actionable` kết thúc khi chi tiết #42 thực sự dùng được. Một button sáng lên không chứng minh data đã load.

**5.** 60 Hz: 1000/60≈**16,67 ms**; 120 Hz: 1000/120≈**8,33 ms**. Jank/hitch phụ thuộc display deadlines và tool/OS definitions, không chỉ “frame >16,67ms”.

**6.** Client còn DNS/TLS, gửi và nhận body, parse/decompress, DB transaction, recompose/layout; server time chỉ là một phần.

**7.** KiB là encoded body bytes trên một HTTP response theo convention đã nêu; số requests là HTTP calls trên **mỗi logical refresh**, time-to-ready là ms trên **mỗi hành trình**. Cần ghi riêng sample counts, cached/not cached và network profile.

**8.** Nearest-rank P95 của 20 giá trị là phần tử thứ **19 = 1.750 ms**; 20 ít hơn 120 nên **INSUFFICIENT_EVIDENCE** cho budget fixture.

**9.** Với n=120, `ceil(0,95×120)=114`, tức phần tử thứ **114** (1-based).

**10.** Không. P95 không cho biết P99 hay tổng/mean; cần raw samples và cách đo bytes/aggregation. `235 KiB ×120` không phải tổng traffic thực.

### 45.2. Bảng tính toàn bộ hard gates

Mọi giá trị regression dưới đây lấy \(100 \times (actual-baseline)/baseline\), làm tròn hai chữ số. Headroom = target − actual; âm là vượt budget. Với `IN-3`, đơn vị headroom là **điểm phần trăm (pp)**.

| Platform/gate | Baseline | Target | Actual | Headroom | Regression | Verdict |
|---|---:|---:|---:|---:|---:|---|
| Android `ST-1` | 1.600 ms | 1.800 ms | 1.710 ms | +90 ms | +6,88% | PASS |
| Android `ST-2` | 2.300 ms | 2.700 ms | 2.600 ms | +100 ms | **+13,04%** | **BLOCK** regression |
| Android `IN-1` | 80 ms | 100 ms | 86 ms | +14 ms | +7,50% | PASS |
| Android `IN-2` | 360 ms | 400 ms | 430 ms | **−30 ms** | **+19,44%** | **BLOCK** |
| Android `IN-3` | 3,0% | 3,0% | 5,0% | **−2,0 pp** | **+66,67%** | **BLOCK** |
| Android `NW-1` | 790 ms | 900 ms | 850 ms | +50 ms | +7,59% | PASS |
| Android `NW-2` | 200 KiB | 220 KiB | 235 KiB | **−15 KiB** | **+17,50%** | **BLOCK** |
| Android `NW-3` | 3 calls | 3 calls | 5 calls | **−2 calls** | N/A | **BLOCK** |
| Android `ME-1` | 185 MiB | 200 MiB | 214 MiB | **−14 MiB** | **+15,68%** | **BLOCK** |
| Android `SAFE` | PASS | 0 P0/P1 | PASS | N/A | N/A | PASS |
| iOS `ST-1` | 1.380 ms | 1.500 ms | 1.460 ms | +40 ms | +5,80% | PASS |
| iOS `ST-2` | 2.420 ms | 2.500 ms | 2.630 ms | **−130 ms** | +8,68% | **BLOCK** absolute |
| iOS `IN-1` | 90 ms | 100 ms | 93 ms | +7 ms | +3,33% | PASS |
| iOS `IN-2` | 360 ms | 400 ms | 380 ms | +20 ms | +5,56% | PASS |
| iOS `IN-3` | 2,4% | 3,0% | 2,5% | +0,5 pp | +4,17% | PASS |
| iOS `NW-1` | 880 ms | 900 ms | 960 ms | **−60 ms** | +9,09% | **BLOCK** absolute |
| iOS `NW-2` | 200 KiB | 220 KiB | 205 KiB | +15 KiB | +2,50% | PASS |
| iOS `NW-3` | 3 calls | 3 calls | 3 calls | 0 calls | N/A | PASS |
| iOS `ME-1` | 165 MiB | 180 MiB | 174 MiB | +6 MiB | +5,45% | PASS |
| iOS `SAFE` | PASS | 0 P0/P1 | PASS | N/A | N/A | PASS |

**11–12.** Android ST-1 1.710≤1.800 và +6,88%≤10%, PASS. ST-2 2.600≤2.700 nhưng tăng (2600−2300)/2300≈**13,04%**>10%, BLOCK theo guard đã ký.

**13–14.** iOS ST-1 headroom 40 ms, +5,80%, PASS. ST-2 vượt 130 ms/2.500≈**5,20% absolute overrun**; regression (2630−2420)/2420≈**8,68%**, vẫn BLOCK do absolute.

**15–18.** Android feedback 86≤100, tăng 7,50% PASS. iOS 93≤100, tăng 3,33% PASS. Android detail 430−400=30 ms vượt **7,50% target**, regression 19,44% BLOCK. iOS detail 380≤400, tăng 5,56%, PASS.

**19–20.** Android 50/1.000=**5,0% jank**, cao hơn target 3,0% **2,0 pp**, regression (5−3)/3=66,67% BLOCK. iOS 25/1.000=**2,5%**, thấp hơn 3,0% **0,5 pp**, regression (2,5−2,4)/2,4≈4,17% PASS.

**21–24.** Android API 850≤900, regression 7,59% PASS; iOS 960 vượt 60/900=**6,67% target**, regression 9,09% nhưng BLOCK absolute. Android body 235 vượt target 15/220≈**6,82%**, regression 17,50% BLOCK. iOS body 205≤220, tăng 2,50%, PASS.

**25.** Android vượt 5−3=**2 requests cho mỗi refresh**. Với 120 refreshes: Android 5×120=**600 requests** vs allowance 3×120=**360**, dư **240**. iOS 3×120=**360**, trong ngân sách. Đây là **read/API calls**, không tính như server updates.

**26.** Android memory vượt 214−200=**14 MiB**, overrun 14/200=**7%**, regression (214−185)/185≈**15,68%**, BLOCK. iOS headroom 180−174=**6 MiB**, regression (174−165)/165≈**5,45%**, PASS.

**27.** 4.000×3.000×4=**48.000.000 bytes**, tương đương 48.000.000/1.048.576≈**45,78 MiB**; compressed JPEG file 2 MiB có thể giải mã thành bitmap lớn hơn nhiều, cộng buffers/GPU copies.

**28.** Không. 120 lặp trên một model giúp so CI cohort đó, nhưng chưa đại diện toàn bộ OS/thiết bị/network/thermal của users.

**29.** iOS/Android có metric definitions, startup paths và device cohorts khác nhau; gộp một P95 làm mất khả năng tìm regression theo platform.

**30.** `INSUFFICIENT_EVIDENCE` nếu chỉ có 20 samples so yêu cầu n≥120, dù measured P95 thấp hơn target.

### 45.3. Kết luận release và điều tra

**31. Android có sáu hard gates BLOCK:** `ST-2` (regression), `IN-2`, `IN-3`, `NW-2`, `NW-3`, `ME-1`. `ST-1`, `IN-1`, `NW-1`, `SAFE` PASS.

**32. iOS có hai hard gates BLOCK:** `ST-2` (absolute), `NW-1` (absolute). Các gate còn lại PASS trên fixture.

**33.** **Android NO-GO, iOS NO-GO** tại T18. Dù có thể phát hành riêng platform nếu policy cho phép, **cả hai đều có hard gates fail**, không nền tảng nào đủ điều kiện GO.

**34.** Leak account A→B là blocker bảo mật/data integrity, phải **NO-GO** dù performance budget hoàn toàn PASS. Không trade correctness lấy tốc độ.

**35.** 10 lượt test không bao phủ mọi memory pressure/OS/thiết bị và jetsam/OOM có thể xảy ra sau nhiều phiên; phải tiếp tục device matrix và telemetry production.

**36.** Android thu Perfetto trace tương quan tap→frame/layout, Compose recomposition, decode bitmap stack, heap/graphics allocations, FrameTimingMetric và request trace. So sau khi downsample/cache bounded hoặc fix duplicated observers, kiểm không gây regression mạng.

**37.** iOS thu Instruments launch/Time Profiler và signposts `AuthHydrate/DBRead/NetworkFetch/RenderReady`; URLSessionTaskMetrics + server traces cho latency. Phân biệt chậm server, DNS/TLS, transfer, parse, UI render; không tự kết luận chỉ từ NW-1 P95.

**38.** Nếu scroll tốt hơn nhưng peak memory tăng 40 MiB, phải đo lại `ME-1`, retained memory và OOM/jetsam trên RAM tier thấp, bytes/calls và power. Không chấp nhận fix nếu hard memory gate bị vượt; cân bằng thumbnail/LRU/downsample.

**39.** Tập 12+ ca gợi ý: `PF-01`, `PF-04`, `PF-05`, `PF-13`, `PF-14`, `PF-21`, `PF-22`, `PF-27`, `PF-28`, `PF-37`, `PF-40`, `PF-42`, `PF-53`, `PF-58`, `PF-67`, `PF-68`, `PF-77`, `PF-80`. Đây là **18 ca đề xuất**, không được đánh PASS nếu chưa chạy.

**40. Memo mẫu:**

> RC-02 `3.2.0` chưa đạt release performance policy đã duyệt ngày 15/12/2026 trên cả hai nền tảng. Android (3207) BLOCK ở ST-2 do regression >10% và ở IN-2, IN-3, NW-2, NW-3, ME-1 do vượt budget; Android Lead chịu trách nhiệm profile Perfetto/Macrobenchmark/heap/network và sửa nguyên nhân được xác nhận. iOS (512) BLOCK ở ST-2 và NW-1 do vượt ngưỡng tuyệt đối; iOS Lead thu Instruments/URLSessionTaskMetrics và đối chiếu server traces.
>
> Các test bảo mật/data integrity trong fixture PASS, nhưng không bù trừ được performance hard gates. QA Lead giữ raw samples và benchmark protocol, yêu cầu RC-03 retest trên cùng thiết bị/network/profile. Release Manager quyết định **NO-GO cả Android và iOS**; chưa có hoạt động phân phối production trong timeline này. Khi tất cả hard gates PASS, mới được đánh giá staged rollout và monitoring theo cohort.

### Bảng tóm tắt dễ nhớ

| Nền tảng | Hard gates đạt | Hard gates chặn | Verdict |
|---|---:|---:|---|
| Android RC-02 | 4 | **6** | **NO-GO** |
| iOS RC-02 | 8 | **2** | **NO-GO** |

**Lưu ý:** 10 gates/platform gồm ST-1, ST-2, IN-1, IN-2, IN-3, NW-1, NW-2, NW-3, ME-1, SAFE. Đây chỉ là **tính trên fixture đào tạo**, không phải đã chạy benchmark/QA trong repository được giao.

</details>

## 46. Kotlin: unit test hàm đánh giá performance budget

Một evaluator nên **không** cho PASS khi thiếu dữ liệu, sai đơn vị hoặc baseline không hợp lệ. Ví dụ pure Kotlin sau chỉ xử lý metric **càng thấp càng tốt**, với threshold tuyệt đối và regression guard:

~~~kotlin
enum class BudgetVerdict {
    PASS,
    BLOCK,
    INSUFFICIENT_EVIDENCE
}

data class LowerIsBetterBudget(
    val actual: Double?,
    val baseline: Double?,
    val absoluteLimit: Double,
    val sampleCount: Int,
    val minimumSamples: Int,
    val allowedRegressionFraction: Double = 0.10
)

fun evaluateBudget(
    budget: LowerIsBetterBudget
): BudgetVerdict {
    val actual = budget.actual
        ?: return BudgetVerdict.INSUFFICIENT_EVIDENCE
    val baseline = budget.baseline
        ?: return BudgetVerdict.INSUFFICIENT_EVIDENCE

    if (budget.sampleCount < budget.minimumSamples ||
        budget.minimumSamples <= 0 ||
        !actual.isFinite() ||
        !baseline.isFinite() ||
        !budget.absoluteLimit.isFinite() ||
        baseline <= 0 ||
        actual < 0 ||
        budget.absoluteLimit < 0 ||
        budget.allowedRegressionFraction < 0 ||
        !budget.allowedRegressionFraction.isFinite()
    ) {
        return BudgetVerdict.INSUFFICIENT_EVIDENCE
    }

    val absolutePass =
        actual <= budget.absoluteLimit
    val regression =
        (actual - baseline) / baseline
    val regressionPass =
        regression <= budget.allowedRegressionFraction

    return if (absolutePass && regressionPass) {
        BudgetVerdict.PASS
    } else {
        BudgetVerdict.BLOCK
    }
}
~~~

**Giới hạn:** hàm này **không biết metric gì và unit nào**, cũng không xác minh event source/build/OS/cohort. Trong hệ thống thực cần schema nêu `metricId`, unit, target direction, sampling source, timestamp, platform và chính sách confidence/noise. Request count của fixture **không** dùng regression guard; cần evaluator `count <= 3` riêng. Những metric càng cao càng tốt (success rate, cache hit rate) cần comparator khác.

### JUnit: tuyệt đối PASS nhưng regression BLOCK

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class PerformanceBudgetEvaluatorTest {
    @Test
    fun androidStartupStillBlocksOnRegression() {
        val result = evaluateBudget(
            LowerIsBetterBudget(
                actual = 2600.0,
                baseline = 2300.0,
                absoluteLimit = 2700.0,
                sampleCount = 120,
                minimumSamples = 120
            )
        )
        assertEquals(BudgetVerdict.BLOCK, result)
    }

    @Test
    fun iosStartupBlocksOnAbsoluteLimit() {
        val result = evaluateBudget(
            LowerIsBetterBudget(
                actual = 2630.0,
                baseline = 2420.0,
                absoluteLimit = 2500.0,
                sampleCount = 120,
                minimumSamples = 120
            )
        )
        assertEquals(BudgetVerdict.BLOCK, result)
    }

    @Test
    fun androidFirstFramePasses() {
        assertEquals(
            BudgetVerdict.PASS,
            evaluateBudget(
                LowerIsBetterBudget(
                    actual = 1710.0,
                    baseline = 1600.0,
                    absoluteLimit = 1800.0,
                    sampleCount = 120,
                    minimumSamples = 120
                )
            )
        )
    }

    @Test
    fun tooFewSamplesNeverPass() {
        assertEquals(
            BudgetVerdict.INSUFFICIENT_EVIDENCE,
            evaluateBudget(
                LowerIsBetterBudget(
                    actual = 100.0,
                    baseline = 200.0,
                    absoluteLimit = 500.0,
                    sampleCount = 20,
                    minimumSamples = 120
                )
            )
        )
    }

    @Test
    fun missingBaselineDoesNotPass() {
        assertEquals(
            BudgetVerdict.INSUFFICIENT_EVIDENCE,
            evaluateBudget(
                LowerIsBetterBudget(
                    actual = 120.0,
                    baseline = null,
                    absoluteLimit = 180.0,
                    sampleCount = 120,
                    minimumSamples = 120
                )
            )
        )
    }
}
~~~

**Đây là test logic ví dụ, chưa chạy Gradle/JUnit**. Phép so `Double` có thể cần policy làm tròn/tolerance tại đúng ranh giới 10% trong production; không thay đổi threshold sau khi nhìn test.

## 47. Swift: cùng budget rule và XCTest

Giữ phiên bản iOS độc lập nhưng cùng tiêu chí nghiệp vụ. Hàm không thể tự thay thế app-launch measurement:

~~~swift
import Foundation

enum GateDecision: Equatable {
    case pass
    case block
    case insufficientEvidence
}

func evaluateLowerIsBetter(
    actual: Double?,
    baseline: Double?,
    limit: Double,
    samples: Int,
    minimum: Int,
    maxRegressionFraction: Double = 0.10
) -> GateDecision {
    guard
        let actual,
        let baseline,
        actual.isFinite,
        baseline.isFinite,
        limit.isFinite,
        maxRegressionFraction.isFinite,
        actual >= 0,
        baseline > 0,
        limit >= 0,
        minimum > 0,
        samples >= minimum,
        maxRegressionFraction >= 0
    else {
        return .insufficientEvidence
    }

    let regression = (actual - baseline) / baseline

    return actual <= limit &&
        regression <= maxRegressionFraction
        ? .pass : .block
}
~~~

XCTest:

~~~swift
import XCTest

final class PerformanceGateTests: XCTestCase {
    func testIOSActionableStartupBlocks() {
        XCTAssertEqual(
            evaluateLowerIsBetter(
                actual: 2630,
                baseline: 2420,
                limit: 2500,
                samples: 120,
                minimum: 120
            ),
            .block
        )
    }

    func testIOSNetworkLatencyBlocks() {
        XCTAssertEqual(
            evaluateLowerIsBetter(
                actual: 960,
                baseline: 880,
                limit: 900,
                samples: 120,
                minimum: 120
            ),
            .block
        )
    }

    func testMissingSamplesAreNotSuccess() {
        XCTAssertEqual(
            evaluateLowerIsBetter(
                actual: 1250,
                baseline: 1300,
                limit: 1500,
                samples: 12,
                minimum: 120
            ),
            .insufficientEvidence
        )
    }
}
~~~

**Lưu ý:** đây là hàm quyết định trên **số đo đã được xác minh**, không phải phép benchmark. Đừng cho service production lấy `actual` từ untrusted client event và tự tuyên đã đủ sample. Release automation phải kết nối raw evidence được versioned và ký duyệt.

### Tính P95 trong unit test

~~~kotlin
import kotlin.math.ceil

fun nearestRankP95(sortedOrUnsorted: List<Long>): Long {
    require(sortedOrUnsorted.isNotEmpty())
    val samples = sortedOrUnsorted.sorted()
    val index = ceil(0.95 * samples.size)
        .toInt()
        .coerceIn(1, samples.size) - 1
    return samples[index]
}
~~~

Hàm dùng nearest-rank từ **một tập metric cùng unit/cohort**. Đừng đưa 120 Android first draws +120 iOS first draws vào cùng list, hoặc cho 5 giá trị đo thất bại/missing thành 0 để “đủ 125 samples”.

## 48. Ngân sách trong CI và production là hai nguồn bằng chứng bổ sung

| Tầng | Cái đo chính | Quyết định phù hợp | Giới hạn |
|---|---|---|---|
| Unit/microbenchmark | Hàm parse/merge/image resize | PR regression nhanh | Không thể hiện OS/network toàn bộ |
| Macrobenchmark/XCTest | Startup/frame/interaction trên thiết bị tham chiếu | Release RC gate | Lab không là toàn production |
| API contract/transport tests | Request count/bytes/idempotency | Client/server regression | Không có radio conditions thật |
| Manual profiling | Trace CPU/memory/network | Tìm bottleneck | Không tạo P95 nếu chỉ một run |
| Android vitals | Metrics từ người dùng Play theo định nghĩa tool | Rollout/device-specific monitor | Trễ/độ phủ dữ liệu |
| Xcode Organizer/MetricKit | App Store launch/memory/hangs/hitches | Production monitor iOS | Có thể insufficient data |
| Product telemetry | Tap-to-actionable, sync latency, account scope | UX SLO/alerts | Consent/sampling/PII constraints |

**Cách kiểm release:** Lab preflight PASS mới đủ điều kiện xin Go; sau rollout tiếp tục guard bằng production telemetry đã đủ mẫu. Nếu production chưa có dữ liệu, **giữ phân phối** cho tới khi có evidence; không nâng 100% chỉ vì dashboard “không báo đỏ”.

### Theo dõi thực tế có thể khác lab

- Android low-RAM model chiếm ít users nhưng memory kill cao.
- iPhone còn hỗ trợ nhưng startup chậm do DB lâu năm.
- Cellular poor network gây latency cao mà backend dashboard không thấy.
- Chế độ Battery Saver/Thermal làm frame time xấu đi.
- Những user dùng font lớn hoặc VoiceOver có layout workload khác.

Do đó phân tích theo **build, OS, model/tier, network, user journey**, không chỉ số bình quân chung.

## 49. Performance không được làm mất tính đúng đắn và quyền riêng tư

Những tối ưu **không được chấp nhận**, dù metric đẹp:

- Bỏ kiểm backend authorization để API nhanh hơn.
- Hiển thị cached ticket A dưới account B để giảm load time.
- Xóa outbox/draft local khi memory/storage pressure.
- Nói “Đã đồng bộ” trước khi server receipt.
- Giảm accessibility labels/hints vì “đỡ recomposition”.
- Tắt TLS validation hoặc log raw token để lấy network timings.
- Dùng remote flag cho production truy cập fake test backend không có auth.
- Cache location/camera/media vĩnh viễn khi người dùng chỉ cho phép dùng một lần.
- Tắt logging/security alerts cần thiết chỉ để giảm CPU mà không có thay thế.

**Correctness/privacy là hard gate độc lập**. Một release có P95 1 giây nhưng rò dữ liệu người dùng phải **NO-GO**, không được bù trừ bằng performance score.

### Telemetry tối thiểu và quyền riêng tư

~~~json
{
  "event": "ticket_list_actionable",
  "platform": "android",
  "build": "3.2.0-rc02",
  "deviceTier": "mid",
  "networkProfile": "LAB_WIFI",
  "durationMs": 2600,
  "scenario": "authenticated_cold",
  "sampled": true,
  "testRunId": "lab-20261215-rc02-a",
  "source": "app_trace"
}
~~~

Không chứa ticket content, ảnh, email, access token hay vị trí cụ thể. `durationMs=2600` trong event minh họa là **một phép đo**, không được gọi là P95 chỉ vì tình cờ trùng số trong bảng tổng. Metric P95 phải tính từ **n samples**, theo sample filter và percentile method rõ.

## 50. Checklist Android trước release

### Khởi động và tương tác

- [ ] Cold/warm/hot/startup-from-deeplink tách kịch bản; đúng non-debuggable release-like build.
- [ ] TTID/TTFD marker đúng; không gọi `reportFullyDrawn()` chỉ vì splash/loading render.
- [ ] Room migration / pending outbox và auth refresh không bị bỏ khỏi critical startup path.
- [ ] Macrobenchmark có cùng compilation mode/Baseline Profile giữa baseline/RC.
- [ ] Có đủ samples, raw results, build/OS/device/network state và run ID.
- [ ] FrameTimingMetric đo với 200 rows, ảnh thật trong fixture, màn 60/90/120 Hz khi cần.
- [ ] Perfetto/JankStats/Compose tracing có context cho dropped/missed frames.
- [ ] Không chặn main thread bằng JSON parse/DB/read bitmap full size.
- [ ] TalkBack, font scale lớn, back stack/rotation không trở nên chậm/khó dùng.

### Mạng và bộ nhớ

- [ ] OkHttp/Retrofit instrumentation dùng monotonic clock, không ghi PII.
- [ ] Request count theo một logical refresh, phát hiện duplicate observers.
- [ ] Response bytes có convention encoded/decoded, cache source và network profile.
- [ ] Retry/backoff/idempotency vẫn đúng khi tối ưu latency.
- [ ] Android heap/native/graphics/PSS metrics được ghi với tool/OS rõ.
- [ ] Memory benchmark có 100-image passes và peak/steady state, không chỉ Java heap.
- [ ] Downsample ảnh, bound caches và kiểm không làm download lặp.
- [ ] Process death do memory pressure không làm mất local draft.
- [ ] Battery/thermal/network throttling được kiểm theo rủi ro.
- [ ] Không có unresolved OOM/ANR/data leak P0/P1 trong device matrix được hỗ trợ.

## 51. Checklist iOS trước release

### Startup, interaction và profiling

- [ ] Xcode/XCTest launch metric đo đúng bản build và source semantics.
- [ ] iOS first draw không bị gán nhãn là Android TTID/TTFD.
- [ ] `time_to_actionable` có custom marker rõ và đúng nội dung dùng được.
- [ ] Cold/prewarmed/resume/iOS scenes tách kịch bản khi đo.
- [ ] Instruments Time Profiler/SwiftUI/animation hitches được đối chiếu user flow.
- [ ] XCUITest UI assertions đúng account và accessibility identifiers; không lấy thời gian polling UI làm perf metric thô.
- [ ] Signposts `AuthHydrate`, `NetworkFetch`, `RenderReady` có khoảng begin/end đúng.
- [ ] XCTest performance samples đủ/baseline có cùng toolchain/device.
- [ ] VoiceOver, Dynamic Type và Reduce Motion vẫn dùng được.

### Mạng và memory

- [ ] URLSessionTaskMetrics phân biệt redirect/cache/transactions; không gộp nhầm logical request.
- [ ] Backend/transport/parse/render time phân tách, không quy mọi latency cho server.
- [ ] Background URLSession/BGTaskScheduler không bị ép chạy tức thì vì deadline thiếu căn cứ.
- [ ] App account/token isolation được giữ trong cache/network optimization.
- [ ] Instruments allocations/leaks/physical footprint đúng workload/OS.
- [ ] Jetsam/termination diagnostic và memory graph được xem khi gặp áp lực RAM.
- [ ] Bounded thumbnail caches, retain cycles và image decode được xử lý có bằng chứng.
- [ ] Xcode Organizer không có dữ liệu thì ghi `INSUFFICIENT_EVIDENCE`, không 0 ms.
- [ ] MetricKit API version/deprecation đã được kiểm trước khi tích hợp.
- [ ] App Store privacy declarations/SDK data collection không sai sau tối ưu analytics.

## 52. Checklist mạng, bộ nhớ và release cross-platform

- [ ] Budget đã được ký trước khi xem RC; không di chuyển threshold để “pass”.
- [ ] Số đo có **metric ID**, start/end, unit, P95 method, minimum samples.
- [ ] Các cohorts Android/iOS/device tier không bị trộn lẫn.
- [ ] Baseline và RC có cùng network, backend, payload, cache state, thermal policy.
- [ ] Time-to-feedback và time-to-actionable được đo riêng.
- [ ] Frame jank dùng đúng device refresh rate và instrument definition.
- [ ] Request count, payload bytes, HTTP latency và time-to-content là bốn đại lượng khác.
- [ ] Peak RAM không phải P95 memory; retained cache không tự là leak.
- [ ] Tránh tổng hợp tổng traffic từ P95×số lượt.
- [ ] Offline không tính thành network 0 ms hoặc sync success 100%.
- [ ] P95 pass nhưng regression >10% thì đánh BLOCK nếu guard yêu cầu.
- [ ] Đủ mẫu nhưng P0/P1 privacy/data bug còn mở thì release BLOCK.
- [ ] Traces, log và screenshots đã redacted, không chứa tokens/PII.
- [ ] Root cause phải được chứng minh bằng profile, không từ phỏng đoán.
- [ ] RC sau fix chạy lại các hard gates bị ảnh hưởng và regression suites.
- [ ] Có monitoring, on-call, staged rollout halt/pause/flag/hotfix plan.
- [ ] NO-GO ở lab không được ghi thành “đã halt” trong store khi chưa phát hành.
- [ ] No-data/invalid device run là INSUFFICIENT_EVIDENCE, không PASS.

## 53. Các phản mẫu khi thiết lập performance budget

| Phản mẫu | Vì sao sai | Cách thay |
|---|---|---|
| “App mượt” | Không có unit/cohort | SLI + budget contract |
| Lấy average thay P95 | Che tail latency | Percentile + n |
| 10 lần đo tự nhận P95 production | Sample/cohort yếu | Minimum sample, production monitor |
| TTID = user có thể thao tác | Có thể chỉ splash | TTFD/app-defined actionable |
| iOS first draw = Android TTID | Khác metric definition | Platform-specific budget |
| Trộn cold/warm/hot | Làm P95 giả | Startup modes riêng |
| Benchmark debug build | Overhead khác production | Release-like target |
| Đổi device giữa baseline/RC | Confounding | Matched protocol |
| Không ghi compilation/Baseline Profile | Không tái lập | Pin compilation mode |
| Sửa threshold sau khi fail | Không còn gate khách quan | Freeze before measure |
| Absolute PASS, bỏ qua regression | Chậm đi dù chưa vượt hard limit | Both absolute and regression |
| Percentile bytes × n = total | P95 không phải mean | Dùng raw bytes sum |
| Server API 200 ms = user ready 200 ms | Thiếu network/UI | End-to-end trace |
| HTTP status 200 = business success | Có thể chưa commit | Domain receipt |
| Requests count theo app lifetime | Không đúng logical refresh | Scope per journey |
| Chỉ đo Wi-Fi tốt | Không phản ánh cellular | Separate network profiles |
| Ping thấp = API nhanh | Server/transfer/parse khác | URLSessionTaskMetrics/OkHttp traces |
| Một ảnh JPEG 2 MiB = dùng 2 MiB RAM | Decode RGBA lớn | Bitmap footprint/downsample |
| Android PSS so bằng iOS footprint | Khác OS/tool definition | Separate budgets |
| GC khiến memory giảm = không leak | Có thể còn retained refs | Repeated workload/object graph |
| Một lần không jetsam = luôn an toàn | Sample nhỏ/OS pressure khác | Device matrix/Organizer |
| Cache mọi ảnh để giảm latency | Memory/energy tăng | Bounded cache/prefetch |
| Giảm perf bằng bỏ authorization | Rò dữ liệu | Security hard gate |
| Bỏ accessibility để giảm render | Loại trừ người dùng | A11y regression tests |
| “Không thấy metric” = 0 ms | Telemetry missing | INSUFFICIENT_EVIDENCE |
| Retry flaky benchmark đến khi xanh | Che instability | First-run log + root cause |
| Chỉ dùng screenshots đẹp | Không thấy CPU/memory cost | Instrument/trace |
| Bug performance P1 nhưng vẫn release | Dùng score bù trừ | Hard gate NO-GO |
| Rollout pause = user tự downgrade | Store không xóa bản đã cài | Flag/hotfix/compatibility |

**Budget tốt không bắt mọi con số nhỏ nhất có thể; nó bảo đảm chi phí chấp nhận được, có bằng chứng và không đánh đổi tính đúng đắn.**

## 54. Tài liệu chính thức và nguồn tham khảo

**Lưu ý phiên bản (15/12/2026):** Android/Apple đổi SDK, measurement APIs, thresholds và deprecations qua các phiên bản. Mọi code/fixture ở đây là ví dụ học tập **chưa build/chạy** trong repository được giao. Trước khi phát hành thật, kiểm docs hiện hành, Gradle/AndroidX/Xcode versions và dữ liệu người dùng được phép đo.

### Android

- [Android Developers — App startup time](https://developer.android.com/topic/performance/issues/launch-time): cold/warm/hot, TTID, TTFD, `reportFullyDrawn`, `ReportDrawnWhen`.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): `StartupTimingMetric`, `FrameTimingMetric`, compilation mode, startup mode.
- [Android Developers — Benchmark app performance](https://developer.android.com/topic/performance/benchmarking/benchmarking-overview): micro/macrobenchmark.
- [Android Developers — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): startup, compilation/profile behavior.
- [Android Developers — App performance](https://developer.android.com/topic/performance): app optimization topics.
- [Android Developers — Inspect CPU activity with Profiler](https://developer.android.com/studio/profile/cpu-profiler): main thread/time profiler.
- [Android Developers — Memory Profiler](https://developer.android.com/studio/profile/memory-profiler): heap/allocations.
- [Android Developers — Perfetto](https://perfetto.dev/docs/): tracing and analysis.
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats): frame jank per app state.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): real-world quality/stability/performance metric definitions.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work and constraints.

### Apple

- [Apple Developer — XCTest Performance Tests](https://developer.apple.com/documentation/xctest/performance-tests): performance measurement and baselines.
- [Apple Developer — XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric): launch measurement semantics.
- [Apple Developer — XCTMemoryMetric](https://developer.apple.com/documentation/xctest/xctmemorymetric): memory use during performance tests.
- [Apple Developer — XCTHitchMetric](https://developer.apple.com/documentation/xctest/xcthitchmetric): UI hitch metric.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): Time Profiler, allocations, leaks and rendering.
- [Apple Developer — Performance and metrics](https://developer.apple.com/documentation/xcode/performance-and-metrics): overall measurement practices.
- [Apple Developer — Analyzing performance of shipping apps](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app): Organizer, anonymized real-world metrics, insufficient usage data.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): new metric result types and diagnostics, SDK deprecations.
- [Apple Developer — Reducing your app's memory use](https://developer.apple.com/documentation/xcode/reducing-your-app-s-memory-use): footprint, pressure, memory limits.
- [Apple Developer — URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics): network transaction timing.
- [Apple Developer — OSSignposter](https://developer.apple.com/documentation/os/ossignposter): signpost intervals and Instruments.
- [Apple Developer — Optimizing your app's launch time](https://developer.apple.com/documentation/xcode/reducing-your-app-s-launch-time): investigate startup.

### Nguyên tắc đo và kiểm chứng

- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLI/SLO/error budget.
- [Google SRE Workbook — Monitoring](https://sre.google/workbook/monitoring/): instrumented monitoring and alerts.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security/privacy baselines.
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility principles.

Trước khi áp dụng, đối chiếu: **metric definition**, **supported API**, **đơn vị**, **nơi lấy mẫu**, **sample coverage**, **mức rủi ro sản phẩm** và **số liệu baseline thật**. Không lấy bất kỳ ngưỡng giả định nào của bài làm chuẩn chung cho Google Play/App Store.

## 55. Kết luận

**Thiết lập ngân sách cho startup, tương tác, mạng và bộ nhớ là cách chuyển “ứng dụng có vẻ nhanh” thành một hợp đồng chất lượng có thể đo, kiểm và duy trì** trên Android lẫn iOS.

Mười nguyên tắc cần nhớ:

1. **Đặt budget theo user journey, OS, device tier và workload**, không dùng một số chung cho mọi máy.
2. **Phân biệt first frame và actionable content**; Android TTID/TTFD và iOS launch/marker có cách đo khác nhau.
3. **Đo tap-to-feedback và tap-to-actionable riêng**; người dùng cần thấy thao tác có hiệu lực và nhận đúng kết quả.
4. **Frame jank cần context và refresh rate**, không chỉ một FPS trung bình.
5. **Mạng có bốn chi phí khác nhau:** latency, bytes, số requests, thời gian tới nội dung/receipt; cache/offline làm chúng phụ thuộc ngữ cảnh.
6. **Bộ nhớ phải đo đúng metric theo OS**, gồm peak, retained allocations và khả năng bị OOM/jetsam; đừng nhầm compressed file size với decoded RAM.
7. **P95 cần mẫu và protocol có thể tái tạo**; không dùng một lần đo hay số không có telemetry làm bằng chứng.
8. **Budget tuyệt đối và regression guard đều có giá trị**; vẫn dưới giới hạn nhưng chậm hơn bản trước quá mức có thể chặn release.
9. **Tối ưu phải qua profiling và retest liên chiều**; giảm startup không được phá memory, network, correctness hay accessibility.
10. **Release có bằng chứng và trách nhiệm:** một hard gate BLOCK hoặc thiếu evidence không thể được bù bằng KPI khác xanh.

Trong tình huống RC-02, Android đạt ngưỡng startup actionable tuyệt đối nhưng thất bại regression guard, đồng thời chưa đạt các budget interaction/network/memory; iOS không đạt startup actionable và API latency. Vì vậy, theo policy giả định đã phê duyệt, **cả Android và iOS đều NO-GO** cho tới khi tìm nguyên nhân, sửa và đo lại trên RC mới.

Ngân sách hiệu năng không phải một bảng số liệu chỉ để ký duyệt; nó là **cơ chế bảo vệ trải nghiệm người dùng và độ tin cậy của ứng dụng**, từ lúc mở app, bấm thao tác, nhận dữ liệu đến khi hệ điều hành quản lý bộ nhớ trong suốt vòng đời.
