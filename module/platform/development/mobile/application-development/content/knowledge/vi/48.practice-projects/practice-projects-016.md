# Bảo vệ lựa chọn native hay đa nền tảng bằng kết quả đo và phản hồi khi đánh giá dự án

## 1. Bối cảnh: chọn kiến trúc là một quyết định phải kiểm chứng

Một nhóm làm ứng dụng Android và iOS dễ gặp hai lập luận đối nghịch: **“native luôn nhanh, tích hợp hệ điều hành tốt hơn”** và **“đa nền tảng luôn rẻ, viết một lần chạy mọi nơi”**. Cả hai đều quá khái quát. Người dùng quan tâm hơn đến việc **mở ứng dụng đủ nhanh, hoàn thành tác vụ không lỗi, dùng được trên thiết bị hỗ trợ, không mất dữ liệu**; doanh nghiệp còn cần phát hành đúng hạn, bảo trì và tuân thủ App Store/Google Play. Một giải pháp có nhiều dòng code dùng chung vẫn có thể tốn thời gian viết native bridge; hai app native có thể chia sẻ giao thức/API và test fixtures dù không chia UI code.

Vì vậy, nhiệm vụ ở chương **Dự án thực hành** là **bảo vệ lựa chọn native hay đa nền tảng bằng kết quả đo và phản hồi khi đánh giá dự án**, không phải chọn framework yêu thích. Bài thuộc học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, background jobs và cân nhắc đa nền tảng. **SPECIAL_NOTE do Prime giao rỗng; không có PRACTICE_CONTEXT riêng**. Mọi số liệu về FieldNotes, benchmark, người dùng, effort và chi phí dưới đây là **fixture tổng hợp để học phương pháp**, không phải kết quả đo trên máy thật hay thành tích bảo đảm của bất cứ framework nào.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Nêu các **ràng buộc sản phẩm, tiêu chí chấp nhận và hard gates** trước khi xây PoC.
2. Phân biệt **native UI + native logic**, **Flutter**, **React Native**, **Kotlin Multiplatform (KMP)** và **Compose Multiplatform**, không gom chúng thành một công nghệ.
3. Tạo **hai prototype tương đương** về tính năng, dữ liệu, backend, OS, device, build mode và mức tối ưu.
4. Đo **startup, frame rendering/jank, thao tác, RAM, dung lượng, energy, network và độ đúng của offline sync** với công cụ thích hợp.
5. Phân biệt **median, tail latency, paired difference, noise, sample size, confidence, practical significance** và hạn chế của so sánh khác nền tảng.
6. Thu **phản hồi có cấu trúc**, định lượng completion/time-on-task và phân loại insight định tính, tránh selection/learning bias.
7. Ước tính **implementation, native integrations, QA, build/release, six-month maintenance và risk reserve** trong cùng đơn vị.
8. Tạo **weighted scorecard và sensitivity analysis**, nhưng không dùng điểm tổng để hợp thức hóa lỗi bảo mật hay mất dữ liệu.
9. Viết **Architecture Decision Record (ADR)/báo cáo bảo vệ**, nêu dữ liệu, giả định, phản biện, trade-off và điều kiện đảo quyết định.
10. Thiết kế **test cases, Gherkin, bài thực hành, release gate và follow-up measurement plan** có thể kiểm lại độc lập.

## 2. Vấn đề cần giải quyết, không phải cuộc thi framework

Nhóm giả định phát triển **FieldNotes**, ứng dụng ghi chú offline-first dành cho Android và iOS. Nhóm phải đưa một phiên bản khả dụng cho người thử, có thể chọn **Kotlin + Jetpack Compose/Swift + SwiftUI** hoặc **Flutter (Dart) với native adapters khi cần**. Mục tiêu là minh họa một phép so sánh hai phương án, không tuyên bố Flutter đại diện mọi giải pháp cross-platform.

### 2.1. Chín yêu cầu có thể quan sát

| Mã | Yêu cầu sản phẩm | Oracle chấp nhận |
|---|---|---|
| **R01** | Đăng nhập và chuyển tài khoản | Dữ liệu USER-A không xuất hiện với USER-B, kể cả callback trễ. |
| **R02** | Ghi chú offline, đóng/mở app | Không mất note/draft khi process death hoặc reconnect. |
| **R03** | Sync khi có mạng, retry sau mất ACK | Một logical operation → tối đa một server effect, không tạo note trùng. |
| **R04** | Chọn một ảnh | Android Photo Picker, iOS PhotosPicker/system picker; chỉ dùng ảnh được chọn. |
| **R05** | Nhắc việc/notification | Permission denied/revoked không làm app crash; deep link đúng owner/state. |
| **R06** | Import từ ứng dụng ngoài | Android Sharesheet/Intent và iOS Share Extension theo hệ điều hành. |
| **R07** | Tác vụ nền | Tuân WorkManager/BackgroundTasks và OS quotas, không hứa chạy chính xác mỗi phút. |
| **R08** | Accessibility và navigation | VoiceOver/TalkBack, Dynamic Type/font scale và back semantics khả dụng. |
| **R09** | Phát hành bản test an toàn | Android AAB/iOS TestFlight build đúng signing, privacy, staging và crash symbols. |

### 2.2. Ràng buộc cố định

Người dùng cần **Android và iOS**, làm việc trên **thiết bị cũ và mới**, có mạng chập chờn, đôi khi thay đổi tài khoản. **Offline durability và owner isolation không được đánh đổi** để đổi lấy tốc độ development. Thời gian/chi phí là mục tiêu tối ưu **sau khi** hard gates về dữ liệu và khả năng hoàn thành tác vụ đạt yêu cầu.

### 2.3. Không mở rộng scope làm méo kết quả

Nếu bản Native có offline sync + Share Extension đầy đủ, bản Flutter chỉ vẽ list notes từ JSON tĩnh thì benchmark UI của Flutter **không đủ để so toàn ứng dụng**. Ngược lại, nếu một prototype bị yêu cầu thêm animation nặng ngoài scope, kết quả đó cũng không công bằng. Cần **feature contract, seed data, backend/API, số item, error states và instrument hooks tương đương**.

## 3. Các phương án kỹ thuật thật sự khác nhau ở đâu?

| Phương án | UI Android | UI iOS | Business logic | Tích hợp native |
|---|---|---|---|---|
| **N — Native** | Kotlin + Jetpack Compose / Views | SwiftUI + UIKit khi cần | Hai codebases, hợp đồng API/domain chung | Trực tiếp với SDK/platform; vẫn cần adapter/permission. |
| **F — Flutter** | Flutter widget/rendering engine | Flutter widget/rendering engine | Phần lớn Dart dùng chung | Platform channel/plugin và native hosts/extension khi cần. |
| **RN — React Native** | React Native UI/native components | React Native UI/native components | JavaScript/TypeScript logic phần lớn dùng chung | Native modules/JSI/TurboModules/Fabric tùy library/version. |
| **K — KMP logic, native UI** | Jetpack Compose/native views | SwiftUI/UIKit | Kotlin Multiplatform shared domain/network/storage | Platform-specific implementations qua expect/actual/interop. |
| **KMPC — KMP + Compose Multiplatform** | Compose Multiplatform | Compose Multiplatform | Shared Kotlin logic/UI | Platform APIs/plugin layers khi cần. |

### 3.1. “Cross-platform” không chỉ có một nghĩa

**KMP** có thể chia **chỉ domain logic** mà giữ UI nguyên bản, hoặc dùng thêm **Compose Multiplatform** để chia UI. Đây là hai hướng khác nhau về release surface, UI behavior, API interop và tổ chức code. [Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html) mô tả cơ chế chia sẻ tùy chọn đó.

### 3.2. Flutter không cấm dùng native API

Flutter có **platform channels/plugins** để gọi Kotlin/Swift, cho phép tích hợp API/OS behavior. Điểm cần đánh giá là **tổng effort, lifecycle, thread boundaries, testing, plugin maintenance**, không thể nói “Flutter không thể làm notification/share extension” chỉ từ việc UI chạy Dart.

### 3.3. React Native không còn chỉ là mô hình bridge cũ

React Native có **New Architecture** (Fabric/TurboModules/JSI) và Hermes; kết luận dựa trên “bridge lúc nào cũng chậm” là quá đơn giản. Tài liệu chính thức lưu ý **enable New Architecture không tự bảo đảm performance cải thiện** và cần kiểm library/app setup thực tế. Xem [React Native New Architecture](https://reactnative.dev/architecture/landing-page).

### 3.4. Không lấy kết quả của F suy cho RN/K

Trong bài, **chỉ hai prototype N và F được đưa vào fixture đo**. RN và K/KMPC là **alternatives cần PoC và benchmark riêng** nếu được đề xuất. Không ghi “cross-platform 1.18 giây” như thể toàn bộ công nghệ đa nền tảng có cùng startup.

## 4. Quy trình đánh giá trước khi chọn

~~~mermaid
flowchart TD
    GOAL["User journeys, device cohorts, constraints"] --> MUST["Define hard gates and metrics"]
    MUST --> OPTIONS["Select architecture candidates"]
    OPTIONS --> CONTRACT["Build equal feature/API/data contract"]
    CONTRACT --> PREP["Control release config, OS, devices, backend, test seeds"]
    PREP --> MEASURE["Run paired quantitative benchmarks"]
    PREP --> USABILITY["Counterbalanced tester study + qualitative feedback"]
    MEASURE --> VERIFY["Analyze distributions, variance, regression and uncertainty"]
    USABILITY --> VERIFY
    VERIFY --> GATE{"All critical requirements PASS?"}
    GATE -- "No" --> FIX["Fix PoC or rule out candidate for this release"]
    FIX --> PREP
    GATE -- "Yes" --> ECON["Compare effort, platform risk, maintenance"]
    ECON --> DECISION["Scorecard + sensitivity + ADR"]
    DECISION --> FOLLOWUP["Document risks, revisit triggers, post-release metrics"]
~~~

### 4.1. Thứ tự là chủ ý

**Đo đúng và kiểm dữ liệu trước, chấm điểm chi phí sau**. Một phương án thấp chi phí hơn 5 ngày công không thể tự vượt yêu cầu **không lộ ghi chú giữa tài khoản**. Hard gates cần được định nghĩa **trước khi biết framework nào tốt hơn**, tránh chọn tiêu chí có lợi cho phương án yêu thích.

### 4.2. Bằng chứng cho mỗi nhận định

| Nhận định | Nguồn bằng chứng phù hợp |
|---|---|
| “Khởi động nhanh hơn” | Cold/warm launch traces trên cùng device/OS/build mode, cùng mốc ready. |
| “Cuộn mượt hơn” | Frame timing/hitch distributions cùng refresh rate và danh sách data. |
| “Ít hao pin hơn” | Controlled energy test với điều kiện power/brightness/network tương đương. |
| “An toàn dữ liệu hơn” | Owner/isolation/offline/idempotency integration tests và review model. |
| “Dễ phát hành hơn” | Signing/permission/App Store/Play evidence, extension/plugin support. |
| “Dùng chung nhiều code nên rẻ hơn” | Actual task time, bridge effort, QA matrix, maintenance và ranges. |
| “Người dùng thích hơn” | Paired usability task completion, SUS/feedback quotes được đồng ý, bias notes. |

## 5. Hai prototype cần tương đương như thế nào?

### 5.1. Functional contract

Một hợp đồng API/domain gồm **Note(id, ownerId, body, attachmentUri?, updatedAt, serverRevision, syncState)**, **Operation(idempotencyKey, owner, type, payloadHash)**, states **LOCAL_PENDING/SYNCING/ACKED/CONFLICT**, và security **currentAccountId/sessionGeneration**. Cả N và F dùng **cùng API schema, test backend và quy tắc xung đột**.

### 5.2. UI và dataset

Hai prototype dùng **cùng số note** (ví dụ 1.000 note nhỏ, 50 note có ảnh thumbnail, 1.000 UI list items), same localization, font scale, network shape và assets. Visual design có thể theo guideline OS nhưng **task semantics/interaction count** phải tương đương để so task completion. Không buộc cả hai có pixel-perfect UI nếu phương án hướng đến native conventions; đo **khả dụng và effort** thay vì chỉ số điểm trùng pixels.

### 5.3. Native integration

N dùng SDK native trực tiếp; F dùng plugin/platform channel và **iOS Share Extension native host** nếu cần. Effort dành cho adapter, App Groups, notification permissions và background constraints **được tính vào phương án F**, không đẩy sang “ngoài phạm vi Flutter” rồi báo chi phí rẻ.

### 5.4. Functional completeness bắt buộc trước perf benchmark

Trước khi so startup, phải kiểm hai prototype có **cùng behavior** với offline database và fake staging, navigation, auth flow, lifecycle interruptions. Nếu F còn mock data còn N dùng real DB thì **benchmark không so cùng workload**. Đánh dấu **INCOMPARABLE**, sửa PoC/định nghĩa lại scope, rồi đo lại.

## 6. Thiết kế đo công bằng và có thể tái lập

### 6.1. Ma trận tối thiểu

| Device fixture | OS fixture | Lý do chọn | Measure candidates |
|---|---|---|---|
| **A-low** | Android 14/API34, 60Hz locked | Android tài nguyên thấp trong audience | N và F trên **cùng thiết bị**. |
| **A-mid** | Android 16/API36, 60Hz locked | Android trung bình và OS mới | N và F trên **cùng thiết bị**. |
| **I-old** | iPhone-class/iOS18, 60Hz locked | User base iOS cũ trong phạm vi | N và F trên **cùng thiết bị**. |
| **I-new** | iPhone-class/iOS26, 60Hz locked | iOS mới, kiểm extension/SwiftUI | N và F trên **cùng thiết bị**. |

Đây là **mã thiết bị tổng hợp**, không phải tên điện thoại hoặc kết quả đo đã xảy ra. Nếu thiết bị hỗ trợ ProMotion 120Hz, phải **ghi refresh rate thực và frame budget tương ứng**; khóa 60Hz trong fixture để so cùng khung thời gian ~16,67 ms/frame.

### 6.2. Biến cần cố định

**Build mode release/profile tương đương**, same optimizations, assets, locale, data seed, cache warm/cold policy, connectivity, background process state, battery charging/thermal, device brightness, OS update state, animations và backend latency. Không so **Flutter debug build** với **native Release**; [Flutter profiling](https://docs.flutter.dev/perf/ui-performance) và [React Native performance](https://reactnative.dev/docs/performance) đều khuyên đo ở profile/release tương ứng.

### 6.3. Randomize/counterbalance thứ tự

Chạy N rồi F liên tục có thể làm **thiết bị nóng lên** và candidate sau chịu bất lợi; chạy F trước luôn có cache/warmup bias. Dùng thứ tự **N–F / F–N luân phiên hoặc randomized pairs**, nghỉ/cooldown theo policy, log nhiệt độ hoặc thermal state. Không thay đổi OS/device giữa hai lượt trong một cặp.

### 6.4. Chốt điều kiện sample và số vòng từ trước

Định trước **n, exclusions, startup mode, quantile method, outlier policy**. Nếu sample nhỏ, báo **thử nghiệm thăm dò**, không gán p-value chắc chắn hay chọn lọc 3 lần nhanh nhất. Các trace/CSV có artifact ID phải được lưu khi thực thi thật.

## 7. Phân biệt metric được đo và điều người dùng cảm nhận

| Metric | Định nghĩa đo | Công cụ chính | Bẫy |
|---|---|---|---|
| **Cold startup to usable screen** | Process cold → list notes ready/responds theo marker chung | Macrobenchmark + custom trace Android; XCTest/signpost iOS | TTID không đồng nghĩa dữ liệu đã ready. |
| **Warm startup** | App/process còn điều kiện warm xác định | Android StartupMode.WARM, XCTest/automation riêng | Không gộp cold+warm thành một median. |
| **TTID vs TTFD** | First frame vs app usable/fully drawn | Android startup traces/reportFullyDrawn | Framework khác có thể mark ready khác nhau. |
| **Scroll frame timing** | % frames vượt budget ở cùng refresh | Macrobenchmark FrameTimingMetric, Flutter DevTools, iOS Instruments | 60Hz 16,67ms khác 120Hz 8,33ms. |
| **Interaction latency** | User taps Save → local confirmation committed | Signpost/custom trace, OS profiling | UI toast trước DB commit làm metric sai. |
| **Memory footprint** | PSS/RSS/physical footprint theo OS tool | Android Profiler, iOS Instruments/XCTest | Android PSS không trực tiếp so iOS footprint. |
| **Energy/battery** | Năng lượng tiêu thụ cho workload xác định | Android power tools, iOS Energy Log/MetricKit | Pin % thay đổi không chính xác bằng đồng hồ đo năng lượng. |
| **App size** | Download/install size cho cùng ABI/platform | Play device-targeted APK; App Store size/thinning | Không so AAB raw bytes với IPA raw bytes. |
| **Correctness** | Số tests đúng owner, sync, offline, permission | Deterministic integration tests, device traces | Nhiều unit tests pass vẫn có thể sai lifecycle. |
| **User feedback** | Task completion, errors, comments, preferences | Crossover usability study | “10 người thích hơn” không chứng minh toàn bộ dân số. |

### 7.1. “Nhanh” là một bộ metrics

Một prototype có **cold startup nhanh** nhưng save note bị block UI 2 giây hoặc mất draft sau kill là trải nghiệm kém. Đừng chỉ trình bày một screenshot FPS để tuyên bố framework “nhanh nhất”. Kiểm cả **tail latency, blocking/hangs, successful task outcome và user perception**.

### 7.2. Không so đơn vị và phép đo không tương đương

Android **PSS** và iOS **physical footprint** dùng cách quy chiếu khác nhau. Có thể so **N vs F trong Android** và **N vs F trong iOS**, nhưng không trực tiếp lấy 150 MB Android trừ 120 MB iOS để kết luận iOS framework tiết kiệm 30 MB.

### 7.3. Không coi giới hạn frame là tiêu chuẩn mọi app

Ở **60 Hz**, khoảng thời gian lý tưởng cho một frame là **1000/60 ≈16,67ms**; đây là budget hình ảnh, không phải một chứng nhận rằng mọi frame >16,67ms đều user nhìn thấy như nhau. Dùng **frame timeline/actual missed deadlines** và workload tương đồng; ở 120 Hz budget là **≈8,33ms**.

## 8. Đo trên Android bằng Macrobenchmark và Perfetto

Theo [Android Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview), công cụ có **StartupTimingMetric, FrameTimingMetric, TraceSectionMetric**, các kiểu startup **COLD/WARM/HOT**, và compilation modes. Một benchmark đáng tin cần ghi **compilation mode/Baseline Profile**, vì ART/JIT/AOT khác nhau có thể ảnh hưởng startup.

### 8.1. Kotlin skeleton để đo cold startup

~~~kotlin
// Minh họa API pattern: cần dependencies androidx.benchmark và
// benchmark module chuẩn trong Android project; chưa được chạy.
@RunWith(AndroidJUnit4::class)
class ColdStartBenchmark {
    @get:Rule val rule = MacrobenchmarkRule()

    @Test fun coldStart() = rule.measureRepeated(
        packageName = "com.example.fieldnotes",
        metrics = listOf(StartupTimingMetric()),
        compilationMode = CompilationMode.Partial(),
        startupMode = StartupMode.COLD,
        iterations = 12
    ) {
        pressHome()
        startActivityAndWait()
    }
}
~~~

**Lưu ý:** code là outline, chưa có dependencies/imports/benchmark module/manifest cụ thể và **không được thực thi** trong nhiệm vụ viết bài này. Chọn **CompilationMode.Partial/Full/None** theo mục tiêu và ghi rõ để lần lặp sau không so hai ART configurations khác nhau. Macrobenchmark mặc định có thể cài Baseline Profile nếu có.

### 8.2. TTID và TTFD không cùng một mốc

Android đo **Time to Initial Display (TTID)** cho frame đầu, còn **Time to Full Display (TTFD)** nếu app gọi **reportFullyDrawn** đúng khi UI thực sự có dữ liệu/tương tác sẵn sàng. Nếu N gọi reportFullyDrawn sau load 1.000 notes còn F gọi ngay khi splash biến mất, so TTFD vô nghĩa. Xem [Android App startup time](https://developer.android.com/topic/performance/issues/launch-time).

### 8.3. FrameTimingMetric và trace

Với cùng list 1.000 items và cùng scripted swipe, đo **frame time distribution, frame misses, CPU main thread và GC**. Khi thấy jank, dùng **Perfetto/System Trace** xác định đó là **decode ảnh, DB query, rebuild widget/recomposition, raster/GPU hoặc I/O**, không quy lỗi trực tiếp cho ngôn ngữ/framework.

### 8.4. Startup cold/warm/hot phải tách báo cáo

Cold start có process creation và nhiều initialization; warm/hot giảm một phần chi phí. Một app Flutter có warm startup tốt nhưng cold slower vẫn có thể hợp mục tiêu nếu user hiếm khi cold-launch; tuy nhiên phải đo theo **real session distribution**, không chọn loại startup dễ thắng.

### 8.5. Profile optimization là phần giải pháp

Android **Baseline Profiles**, R8/resources shrink, image caching và lazy initialization có thể thay đổi kết quả. Thử nghiệm nên có **baseline parity** và **tuning budget cố định**, tránh optimize một prototype 2 tuần còn prototype kia mới compile.

### 8.6. Android quyền và background behavior vẫn là gate

Phiên bản app target Android 16 hay Android14 có **notifications/media/foreground-service rules** khác nhau. Flutter plugin và Kotlin native đều phải tuân **OS permission lifecycle, WorkManager constraints, foreground service restrictions**. Benchmark không tự chứng minh service được phép chạy background theo policy.

## 9. Đo trên iOS bằng XCTest, Instruments và MetricKit

Apple cung cấp [XCTest performance tests](https://developer.apple.com/documentation/xctest/performance-tests) với **XCTApplicationLaunchMetric, XCTHitchMetric, XCTMemoryMetric, XCTCPUMetric, XCTOSSignpostMetric**. **Instruments** giúp điều tra memory/CPU/time/energy; **MetricKit** có aggregated real-world metrics/diagnostics theo cơ chế OS và có độ trễ, không phải bộ benchmark lab đồng thời.

### 9.1. Swift XCTest launch measurement

~~~swift
import XCTest

final class FieldNotesLaunchTests: XCTestCase {
    func testLaunchDuration() {
        let app = XCUIApplication()
        measure(metrics: [XCTApplicationLaunchMetric()]) {
            app.launch()
        }
    }
}
~~~

Đây là **skeleton để minh họa XCTest**. Metric launch đo theo định nghĩa Apple (first frame/extended launch hoặc responsive tùy initializer), không nhất thiết là **notes list fully usable** của product. Để so user-visible ready, dùng **app signposts/explicit test hooks** tương đương giữa N và F, đối chiếu launch metric nguyên bản riêng.

### 9.2. XCTest launch metric và TTFD Android không nên trộn bảng

Apple **XCTApplicationLaunchMetric** và Android **TTFD** có semantics/timing model khác. Có thể trình bày **N/F trong từng OS**; nếu báo “Flutter trung bình chậm 20% trên cả Android và iOS”, phải kiểm cùng product endpoint/semantics cùng quantile và cách aggregate weights, không cộng tùy tiện số ms hai hệ thống.

### 9.3. Instruments: điều tra vì sao chậm

Sử dụng **Time Profiler** cho CPU, **Allocations/Leaks** cho memory, **Energy Log** cho usage, **Points of Interest**/signpost cho thao tác. Khi crash/hang đến từ **native Share Extension** trong prototype F, instrument extension process riêng; không đưa mọi lỗi vào Flutter UI thread.

### 9.4. MetricKit là số liệu ngoài thực địa, không phải lab benchmark

[MetricKit](https://developer.apple.com/documentation/MetricKit) gửi metric reports theo OS schedule, không bảo đảm có sample ngay sau test; reports có thể thể hiện người dùng đã cho phép sharing diagnostics ở mức phù hợp. Khi app mới release/beta có ít users, **Xcode Organizer có thể báo insufficient data**. Không bịa p95 memory/battery của iOS từ dashboard trống.

### 9.5. Share Extension và App Group là bài toán riêng

Trên iOS, app chính và **Share Extension** có executable/entitlements/lifecycle khác nhau. F cần **native Share Extension target** và interface tới container/logic; N cũng phải kiểm signed App Groups, owner isolation và extension lifecycle. Đừng coi việc Flutter plugin hỗ trợ share intent Android có nghĩa Share Extension iOS tự được hoàn tất.

## 10. Flutter/React Native profiling: cùng mục đích nhưng khác toolchain

### 10.1. Flutter DevTools

Chạy Flutter bằng **profile mode** trên thiết bị (khi đo instrumented frames) và so **release-like build** cho user experience. **DevTools Performance view** hỗ trợ timeline, UI/raster threads và frame rendering. Nếu Flutter N/F khác nhau về image resizing, scroll composition, plugin initialization, trace thường sẽ chỉ ra nguồn gây bottleneck.

~~~bash
# Ví dụ cho dự án Flutter độc lập, chưa được chạy trong bài.
flutter run --profile -d <device-id>
flutter build apk --release
flutter build ios --release
~~~

Các lệnh phụ thuộc Xcode/macOS provisioning, Gradle settings, connected devices và flavor. Không dùng profile mode của F so với debug N rồi kết luận sản phẩm. Profile instrumentation có overhead, nên cần **release verification** với chính build tester sẽ cài.

### 10.2. React Native profiling cần nhìn cả JS và UI thread

Trong React Native, đo **release build**, kiểm JS thread/render loop, native main/UI thread, Hermes memory/GC, navigation và bridges/native modules. **New Architecture** cải thiện một số capability nhưng không tự sửa business logic bị block hay network congestion. Đây là **checklist cho phương án RN nếu mở rộng nghiên cứu**, chưa có RN measurements trong fixture.

### 10.3. KMP logic + native UI không phải F thứ hai

KMP có thể chia **repository/domain/networking** và giữ Android Compose, iOS SwiftUI. Phương án này có thể giải bài toán khác: **tránh duplicated business logic** mà vẫn giữ UI native. Muốn đề xuất KMP thay vì N/F phải làm **third PoC, iOS interoperability/build pipeline tests và cost model riêng**, không lấy benchmark Flutter làm bằng chứng cho KMP.

## 11. Đo độ đúng offline và session: tính năng không được đổi lấy milliseconds

FieldNotes có thể lưu note **N01** offline và retry upload khi mạng trở lại. Hai app có startup khác nhau 100ms nhưng nếu một app tạo duplicate trên server hoặc làm lộ data của USER-A cho USER-B, **sự khác biệt quan trọng nhất không phải startup**.

### 11.1. Idempotency ledger

Một operation cần có **stable idempotencyKey** và **owner/session binding**. Backend có thể dùng unique constraint trên **(ownerId, operationId)**, xác minh payload hash khi cùng key được retry; retry thành công phải trả **cùng logical result** hoặc conflict phù hợp. Đây là design minh họa, cần triển khai atomic transaction thật.

~~~sql
-- Sơ đồ minh họa, không phải migration đã chạy.
CREATE TABLE operation_receipts (
    owner_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    result_note_id TEXT NOT NULL,
    PRIMARY KEY (owner_id, operation_id)
);
~~~

### 11.2. Một test bắt buộc trên cả N và F

1. USER-A tạo **N01** khi offline.
2. App đã commit local N01; test harness tắt process/relaunch.
3. Bật mạng, backend nhận **op-001**, hoàn thành commit nhưng client bị mất ACK.
4. Client retry **op-001**.
5. Kiểm **một note N01** trong backend và UI, không mất draft; state ACKED sau reconcile.

Hai HTTP requests có thể là bình thường; **một logical business effect** mới là oracle. Nếu một prototype fail, chưa đủ điều kiện đưa vào so chi phí/UX cho release.

### 11.3. Account switch race

USER-A logout khi sync còn chạy, USER-B login, callback của A tới muộn. Repo/state reducer phải kiểm **ownerId + sessionGeneration**, không ghi N01 vào cache/DB/UI của B. Đây là **security invariant**, không được miễn trừ vì tester nói “UI mượt hơn”.

### 11.4. Background execution không do framework quyết định một mình

Android WorkManager/JobScheduler và iOS BackgroundTasks/OS scheduler đều chịu constraints. Nếu PoC N chạy sync khi mở app còn F yêu cầu periodic background sync, đó **không phải feature parity**. Mô tả rõ expected eventual sync và **conditions**, không hứa iOS cho chạy background mỗi 15 phút.

## 12. Tích hợp native, permissions và release là chi phí thực

| Hạng mục | Bản Native N | Flutter F | Cách kiểm sự thật |
|---|---|---|---|
| Android Photo Picker | Kotlin/AndroidX | Flutter plugin + Android host/API nếu cần | URI grant/cancel/denied behavior. |
| iOS PhotosPicker | SwiftUI/PhotosUI | Plugin/native API | App permission/data scope, selected photo only. |
| Android push/deep links | FCM/platform APIs + Android activities | Plugin + native intent handling | Signed app, token, background/killed app paths. |
| iOS push/deep links | APNs + UNUserNotificationCenterDelegate | Plugin + AppDelegate/scene integration | Production vs development APNs, owner gating. |
| Android share-in | Activity/Intent/ContentProvider | Plugin/platform channel | URI permissions/process death. |
| iOS Share Extension | Separate Swift/Obj-C target + App Groups | Vẫn cần native extension/bridge/host | Signed entitlements & extension lifecycle. |
| Local storage/offline | Room, SwiftData/Core Data/SQLite | SQLite/plugin/data layer | Atomic commits, migrations, owner isolation. |
| Background sync | WorkManager, BGTaskScheduler | Plugins + platform scheduling | Deferred execution, quotas, cold restart. |
| Accessibility | Semantics Compose/SwiftUI | Flutter Semantics + native accessibility integration | TalkBack/VoiceOver real device. |
| Release | Gradle/Xcode signing, Play/ASC | Flutter tooling + Gradle/Xcode signing | AAB/IPA/entitlements/privacy forms. |

### 12.1. Không phải cross-platform có nghĩa một binary

Flutter vẫn cần **Android AAB và iOS app build**, signing keys, provisioning profiles, privacy declarations, QA cho từng OS. Một shared Dart module không làm hai store trở thành một.

### 12.2. Native cũng có integration cost

N phải duy trì hai implementations của cùng note repository, owner/session logic và migrations. Để giảm drift có thể chia **API schemas, contract tests, fixtures và backend invariants**, nhưng không tự gán “native không có chi phí tích hợp”.

### 12.3. Third-party plugin risk

Một Flutter/React Native plugin cho background work, Share Extension hoặc permissions có thể chậm hỗ trợ OS release, gây build-break khi SDK nâng, hoặc thu dữ liệu mới. Cần ghi **maintainer, release cadence, native code, transitive SDKs, security posture và fallback plan**.

## 13. So sánh chi phí bằng cùng đơn vị công việc

Đừng so **“Flutter app xong trong 30 ngày”** với **“Native làm 90 ngày”** nếu bản Flutter chưa có security, tests hoặc iOS extension. Dùng **person-days** được định nghĩa: 1 person-day = một người làm một ngày công theo chuẩn team, bao gồm code review/rework quy định. **Không tự suy thành calendar duration** nếu chưa có resource allocation, parallelism và dependency graph.

### 13.1. Một khung estimate đầy đủ

| Nhóm chi phí | Câu hỏi |
|---|---|
| **Feature development** | UI, repository, domain, navigation, validation cho cả hai OS? |
| **Native integration/bridges** | Share Extension, App Groups, push, sensors, background job, permission APIs? |
| **QA & accessibility** | Test matrix, real devices, Automation, VoiceOver/TalkBack, performance tuning? |
| **Build/release engineering** | CI, Gradle/Xcode, signing, store policies, native symbol upload? |
| **Six-month maintenance** | OS upgrades, SDK/plugin vulnerabilities, crashes, user feedback iteration? |
| **Learning & hiring** | Đội đang biết Swift/Kotlin/Dart/TS ở mức nào? |
| **Risk reserve** | Plugin bỏ hỗ trợ, data migration, major framework updates? |

### 13.2. Tách initial cost và total cost

Một phương án ít UI code có thể giảm **initial effort**, nhưng tăng native bridge và QA. Nếu đang có đội Kotlin/Swift kinh nghiệm, tốc độ N có thể tốt hơn dự đoán; nếu có đội Flutter lâu năm, F có thể giảm chi phí nhiều hơn. **Số liệu của một team không phải benchmark chi phí ngành**.

### 13.3. Có uncertainty, không có phép tính thần kỳ

Estimate 96 vs101 person-days chênh **5 person-days** có thể nhỏ hơn sai số ±20%. Không bảo vệ quyết định chỉ bằng chênh lệch nhỏ không chắc chắn; cần **scenario analysis** nếu thay platform integration complexity hoặc skill mix.

## 14. Đo usability bằng crossover và feedback định tính

### 14.1. Cùng người thử hai prototype, đảo thứ tự

Giả định **24 người được tuyển, 20 hoàn thành cả N và F**, 4 bỏ giữa chừng; trong 20 hoàn thành, **10 người thử N→F**, 10 người thử **F→N**. Đổi UI/brand giữa hai phiên bản một cách minh bạch, reset **test account/seed notes** giữa lượt, giữ cùng device/OS. Cách này giảm learning/order bias nhưng không loại hoàn toàn **carryover, fatigue hay expectation bias**.

### 14.2. Nêu tác vụ, không nêu framework khi khảo sát

Cho tester thực hiện **T01: tạo note offline, T02: reconnect/sync, T03: đổi account, T04: chia sẻ ảnh vào app, T05: đọc nút Save bằng screen reader**. Đo **completion, errors, time-on-task, confidence (thang mô tả trước), feedback tự do**; không hỏi “bạn thích UI native xịn hơn hay Flutter?” làm nhiễm câu trả lời.

### 14.3. Phân biệt yêu thích và khả năng hoàn thành

Một tester có thể nói F nhìn đẹp hơn nhưng vẫn **không nhập được note qua Share Extension** trên iOS. Team cần báo **preference, accessibility/task completion và severity** riêng. Không chuyển “11/20 thích N” thành “55% toàn bộ thị trường thích native”.

### 14.4. Ý kiến định tính phải có provenance và privacy

Lưu **feedback ID, anonymized cohort, task, version, severity, representative quote đã được phép dùng**. Không ghi email/PII raw trong slide bảo vệ. Câu “màn hình hơi chậm” là **hypothesis** để đo, không tự là 600ms latency.

## 15. Thống kê đúng khi prototype và sample đều nhỏ

### 15.1. Median và paired difference

**Median** giảm ảnh hưởng của các outliers và dễ diễn giải cho startup. Với **paired study**, tính **difference từng cặp trên cùng device/condition** rồi báo median/mean của differences. Trung bình hai nhóm đo ở những ngày/thiết bị khác nhau không mặc nhiên suy causal framework effect.

### 15.2. Tại sao chỉ báo trung bình thường chưa đủ?

Nếu 29/30 startup là 500ms nhưng một lần 3.000ms do GC/cold SDK, **mean** có thể bị kéo lên; user vẫn có thể cảm nhận lần tệ. Báo **median, p90/p95 với sample phù hợp, spread, max/min và trace anomalies**. Với n=12, p95 rất không ổn định nên tránh kết luận mạnh từ tail.

### 15.3. Practical significance khác statistical significance

Chênh **25ms** có thể measurable nhưng không ảnh hưởng task outcome; chênh **200ms** trên thiết bị thấp có thể vượt threshold. Hãy xác định **minimum meaningful difference** và **hard threshold** trước khi xem dữ liệu; không săn p-value chỉ để “thắng tranh luận”.

### 15.4. Outlier policy phải được pre-register

Nếu thiết bị update OS giữa benchmark hoặc app tải dataset sai → đánh dấu **invalid run và lý do**, đo lại cả hai candidates. Không xóa 3 lần Flutter chậm nhất nhưng giữ 3 lần Native chậm nhất, hoặc ngược lại. **Thermal throttling** có thể là thuộc tính thực tế cần giữ trong stress test riêng.

### 15.5. Confidence interval và power

Khi có raw paired observations, có thể dùng **paired bootstrap CI** hoặc phương pháp thống kê phù hợp và công bố assumptions. 12 cặp và 20 testers là **pilot**, không đủ cho khẳng định phổ quát. Nếu CI của cost saving/performance delta chứa nhiều giá trị có ý nghĩa vận hành khác nhau, quyết định nên được **conditional** và yêu cầu vòng đo thứ hai.

## 16. Mô hình nghiên cứu FieldNotes và quy ước dữ liệu

Các mục **16–28** dùng **một fixture thăm dò**; chỉ mục nào ghi **“nhánh độc lập”** mới được thay dữ kiện. Không có người dùng, Xcode/Android devices hoặc app binaries nào thật đã tham gia bài này.

### 16.1. Hai phương án được so

| Candidate | Kiến trúc | Bằng chứng cần có |
|---|---|---|
| **N** | Kotlin/Jetpack Compose (Android) + Swift/SwiftUI (iOS); hai UIs và business implementations, cùng API contract | Android/iOS release build, OS-native API/accessibility tests. |
| **F** | Flutter/Dart share UI/domain, plugins và Kotlin/Swift native hosts cho critical APIs/iOS Share Extension | Android/iOS release-like build, đúng plugin versions, native bridge instrumentation. |

**RN/KMP không có kết quả đo trong fixture** và không được ghi “thua N”. Muốn đưa vào bảng, phải tạo PoC và thu dữ liệu tương đương.

### 16.2. Functional parity check trước test

Hai nhóm implement **R01–R09** với cùng backend staging S1, cùng note/test accounts, attachment sizes, image thumbnails, auth/session generation và server-side idempotency. Nếu một candidate có behavior chưa complete, cần đánh dấu **functional FAIL/NOT_COMPARABLE** thay vì làm giả rằng mọi metrics công bằng. Trong fixture, **đủ UI/API path để chạy thăm dò**, nhưng bản F vẫn có một **iOS Share Extension acceptance FAIL** và một accessibility test chưa chạy.

### 16.3. Pilot performance protocol

- 4 nhóm device như mục 6, **60 Hz** cố định trong fixture.
- Cold startup đến **note list usable** (không chỉ splash/first frame).
- A-mid **12 paired repetitions** được cung cấp raw ở mục 18. Các device khác chỉ có **aggregated synthetic medians**, cần raw evidence khi áp dụng thật.
- Warm/cold không gộp. Thermal/network/cache controls đồng nhất; launch order counterbalanced.
- Frame misses đo trên **1.000 frame observations/device/candidate** với cùng scroll script.
- App size là **device-targeted distribution size** theo platform, không phải file AAB/IPA upload raw.
- Feedback **20 người hoàn thành cả hai variants**, đảo thứ tự N–F và F–N.
- Effort dùng **person-days ước tính**, không phải timesheet thật.

### 16.4. Nhãn bằng chứng

| Nhãn | Định nghĩa |
|---|---|
| **FIXTURE_RAW_SYNTHETIC** | Các giá trị raw tự chứa trong bài cho người học tính. |
| **FIXTURE_AGGREGATE_SYNTHETIC** | Số tổng hợp minh họa, không có raw traces để đối chiếu độc lập. |
| **EXPECTED_TEST** | Oracle kiểm thử, chưa có actual run. |
| **HYPOTHETICAL_RESULT** | Kết quả giả định cho bài ra quyết định. |
| **REAL_EVIDENCE_REQUIRED** | Bản đời thực cần tool result, artifact hash/OS/device/tester consent. |

## 17. Hard gates và mục tiêu đặt trước khi xem số đo

**Tiêu chí dự án FieldNotes tổng hợp**:

| Gate | Scope | Điều kiện đạt |
|---|---|---|
| **G01: owner isolation** | Mọi Android/iOS build | Không có leak USER-A→USER-B, kể cả callback trễ. |
| **G02: offline/idempotency** | Mọi build | Note bền sau process death; retry một logical operation không tạo duplicate. |
| **G03: iOS Share Extension** | iOS thuộc release scope | Import từ app ngoài đúng owner, không crash/data loss. |
| **G04: accessibility core** | TalkBack/VoiceOver trên device matrix | Save/navigation hoàn thành bằng accessibility tools; không có critical blocker. |
| **G05: A-low startup** | Android A-low 60Hz | Median cold-to-usable **≤1.100ms**. |
| **G06: A-low scroll** | Android A-low 60Hz | **≤25 missed frames/1.000 frames** với cố định script/dataset. |
| **G07: coverage functional** | 20 mandatory acceptance tests/candidate | **≥95% executed** và **≥95% PASS among executed**, không P0 FAIL. |
| **G08: reproducibility** | Cả hai candidates | Release config/seed/metrics artifact, reviewer biết phương pháp và uncertainty. |

**G05/G06 là budget giả định của sản phẩm**, không phải giới hạn do Apple/Google tuyên bố cho mọi app; nếu app thực thay yêu cầu, phải có **product owner approval trước khi xem kết quả**, không hạ threshold sau khi F vượt quá để thiên vị. **G07** không thay P0 correctness security gates.

### 17.1. Hard gate khác mục tiêu tối ưu

Điểm **“ít effort hơn”** và **“người dùng thích hơn”** dùng để phân loại giữa **các candidates đã đạt minimum requirements**. Candidate fail G01/G02/G03 không thể GO chỉ bằng việc thắng weighted total score.

### 17.2. Giới hạn sample

Với chỉ 12 paired launch trials, kết quả G05/G06 chỉ có giá trị **thăm dò/định hướng**. Trong triển khai thực tế cần **nhiều thiết bị/repetitions, trace-based retest, CI/field validation** trước khi gắn nhãn đủ điều kiện production. Fixture được dùng để **học đọc bảng và đưa quyết định tạm thời**, không chứng nhận framework.

## 18. Dữ liệu startup thô A-mid: 12 cặp đo

**Mỗi hàng** là một cặp lượt chạy cùng device **A-mid**, cùng dataset, cache policy và cold-start protocol. Giá trị là **ms từ cold process start đến note list usable**. Thứ tự N/F được luân phiên trong thí nghiệm giả định để giảm order bias. Đây là **raw synthetic values**, không phải output Macrobenchmark thật.

| Cặp | Native N (ms) | Flutter F (ms) | F − N (ms) |
|---|---:|---:|---:|
| **01** | 610 | 680 | 70 |
| **02** | 630 | 710 | 80 |
| **03** | 620 | 695 | 75 |
| **04** | 640 | 715 | 75 |
| **05** | 615 | 685 | 70 |
| **06** | 625 | 705 | 80 |
| **07** | 635 | 715 | 80 |
| **08** | 645 | 730 | 85 |
| **09** | 620 | 690 | 70 |
| **10** | 650 | 740 | 90 |
| **11** | 630 | 700 | 70 |
| **12** | 640 | 720 | 80 |

### 18.1. Tính median

N sorted = **610, 615, 620, 620, 625, 630, 630, 635, 640, 640, 645, 650** ⇒ median N = **(630+630)/2 =630ms**.

F sorted = **680, 685, 690, 695, 700, 705, 710, 715, 715, 720, 730, 740** ⇒ median F = **(705+710)/2 =707,5ms**.

**Chênh lệch medians =77,5ms**, tương ứng \((707{,}5-630)/630 \times100\%=12{,}30\%\). Hãy nói **“trong fixture A-mid, F có median startup cao hơn N khoảng 12,30%”**, không nói “Flutter chậm hơn native 12,30% trên mọi thiết bị”.

### 18.2. Paired differences

Các hiệu từng cặp sorted = **70, 70, 70, 70, 75, 75, 80, 80, 80, 80, 85, 90**; median difference = **(75+80)/2 =77,5ms**. Tổng differences **925ms**, mean paired difference **925/12 ≈77,08ms**.

### 18.3. Median difference và difference of medians không luôn bằng nhau

Trong **bộ dữ liệu này tình cờ bằng 77,5ms**, nhưng nói chung **median(F−N) không bắt buộc bằng median(F)−median(N)**. Với paired study, nên báo **phân phối paired differences** để giữ thông tin từng điều kiện, không ghép hai medians tùy tiện rồi coi như hiệu ứng theo cặp.

### 18.4. 12 cặp không chứng minh p95

Với n=12, ước lượng **p95 tail latency** rất nhạy với một observation. Không báo “p95 N=...” như thể đó là production SLO. Nếu có raw real traces lớn, công bố **quantile definition, confidence intervals và device mix**.

## 19. Bảng startup tóm tắt theo từng device

**Các medians tổng hợp dưới đây là fixture**, ở A-mid đến từ bảng raw 12 cặp; A-low/I-old/I-new là synthetic aggregate (raw traces không cung cấp). **Không cộng ms chéo Android/iOS để tuyên bố công nghệ có chung startup metric**.

| Device | N median cold-to-usable (ms) | F median (ms) | F − N | F so với N |
|---|---:|---:|---:|---:|
| **A-low** | **980** | **1.180** | **+200ms** | **+20,41%** |
| **A-mid** | **630** | **707,5** | **+77,5ms** | **+12,30%** |
| **I-old** | **690** | **730** | **+40ms** | **+5,80%** |
| **I-new** | **490** | **530** | **+40ms** | **+8,16%** |

### 19.1. Kết luận đúng G05

Với **G05 A-low ≤1.100ms** đã chốt: **N=980ms → đạt**, **F=1.180ms → không đạt** trong fixture. Tính margin: N còn **120ms** dưới budget; F vượt **80ms**, cần điều tra startup/plugin initialization và đo lại sau tối ưu nếu muốn giữ F.

### 19.2. Không lấy trung bình phần trăm bốn device

Tính \((20,41+12,30+5,80+8,16)/4\) cho ra một số, nhưng mỗi device **khác adoption, startup distribution, OS measurement**; không có weights và compatibility evidence nên đó không phải một **product-wide speed regression** đáng tin. Bảo vệ quyết định bằng **per-device/OS constraints**.

### 19.3. Chênh 40ms có thể không đáng kể với người dùng

Trên I-old/I-new, cùng task outcome và no jank, **40ms median difference** có thể chưa tạo ảnh hưởng thực tế. Cần **user sensitivity, response time distribution và strict latency budget** trước khi biến nó thành quyết định kiến trúc.

### 19.4. Nguyên nhân phải điều tra, không quy mọi chênh lệch cho framework

F có thể init plugin thêm 200ms trên A-low; N cũng có thể init DB/sync chậm khi dataset lớn. Cần **trace startup phase**, so warm/cold, code-shrinking, cache và release flags; sau tối ưu có thể đổi kết luận.

## 20. Frame rendering và dung lượng trong fixture

### 20.1. Missed frame observations

Script **cuộn 1.000 note rows và thumbnail**, mỗi candidate/device có **1.000 frame observations** ở **60Hz locked**, tính một frame bị miss khi measured deadline vượt budget theo cùng trace rule.

| Device | N missed/1.000 | F missed/1.000 | N tỷ lệ | F tỷ lệ |
|---|---:|---:|---:|---:|
| **A-low** | **20** | **32** | **2,00%** | **3,20%** |
| **A-mid** | **12** | **20** | **1,20%** | **2,00%** |
| **I-old** | **14** | **16** | **1,40%** | **1,60%** |
| **I-new** | **8** | **10** | **0,80%** | **1,00%** |

**G06 ≤25 missed/1.000 trên A-low:** **N=20 đạt**, **F=32 không đạt**, vượt budget **7 frames/1.000**. Đây không phải chứng minh mọi Flutter UI janky; chỉ là scripted candidate/fixture.

### 20.2. Tại sao 32/1.000 khác 32%?

**32 /1.000 =0,032 =3,20%**, không phải 32%. Trình bày **frames missed per 1.000** cùng phần trăm và OS/device; nếu refresh rate khác, budget đổi theo.

### 20.3. Memory footprint chỉ so trong một OS

| Scope/công cụ tương ứng | N peak illustrative | F peak illustrative | Nhận xét |
|---|---:|---:|---|
| A-low Android PSS | **122MB** | **155MB** | F +33MB trong Android fixture. |
| A-mid Android PSS | **142MB** | **173MB** | F +31MB trong Android fixture. |
| I-old iOS physical footprint | **128MB** | **154MB** | F +26MB trong iOS fixture. |
| I-new iOS physical footprint | **135MB** | **159MB** | F +24MB trong iOS fixture. |

Không cộng 122MB Android PSS với 128MB iOS footprint để tạo một “average memory/app”. Những peak values còn phụ thuộc **cache policy/GC/OS**; với app thật hãy ghi process/processes và sample phase.

### 20.4. Device-targeted download sizes

| Platform distribution assumption | N | F | Delta |
|---|---:|---:|---:|
| Android device-targeted download APK-set size | **13,2MB** | **18,5MB** | F +5,3MB. |
| iOS per-device app download size | **24,0MB** | **29,5MB** | F +5,5MB. |

Không đối chiếu **upload AAB bytes** với **App Store IPA archive bytes**; chúng được Play/App Store **split/thin/repackage** theo devices. Dung lượng là một dimension của người dùng nhưng chưa phải business hard gate nếu sản phẩm không có constraint.

### 20.5. Energy measurement là chỗ dễ bị lạm dụng

Trong một **30 phút scripted session** trên A-low, fixture ghi pin giảm N **7,1 điểm phần trăm** và F **7,4 điểm phần trăm**. Sai khác **0,3 điểm phần trăm** không phải bằng chứng F tốn năng lượng hơn có ý nghĩa, vì battery gauge/brightness/temperature/network noise. Nếu muốn quyết định theo battery, dùng **power instrumentation và repeat trials**; không biến sample này thành một kết luận framework.

## 21. Kết quả chức năng giả định: candidate có cần dừng không?

**Một bộ 20 mandatory acceptance cases/candidate**, độc lập với **60 test designs E01–E60** ở phần sau. Trong fixture, N và F đã được mô phỏng như sau:

| Candidate | Planned | PASS | FAIL | BLOCKED | NOT_RUN | Executed |
|---|---:|---:|---:|---:|---:|---:|
| **N (Native)** | **20** | **20** | **0** | **0** | **0** | **20** |
| **F (Flutter)** | **20** | **18** | **1** | **1** | **0** | **19** |

### 21.1. Những case khác thường ở F

- **F-P0-07 FAIL:** iOS Share Extension import một note từ ứng dụng Photos nhưng **không thấy record đúng trong App Group** sau khi mở app chính. Chưa xác định root cause: plugin/bridge, signed group, owner repository hoặc race.
- **F-A11Y-12 BLOCKED:** kiểm VoiceOver với Dynamic Type rất lớn trên iPad test **chưa chạy** vì lab chưa có thiết bị/phân quyền. Không được gán PASS hay FAIL theo dự đoán.

**Cả hai là dữ kiện giả định** chứ không chứng minh Flutter không thể thực hiện iOS Share Extension. Kết quả chỉ cho biết **prototype F hiện tại** cần sửa và xác minh.

### 21.2. Gate execution coverage

N: **20/20=100% executed; 20/20=100% pass among executed**.

F: **19/20=95% executed; 18/19=94,74% pass among executed** và **18/20=90% pass among planned**. G07 yêu cầu **≥95% của cả hai metrics**, nên F **không đạt pass among executed**, chưa kể **G03 iOS Share Extension FAIL** và **G04 blocked**.

### 21.3. Kết quả không biện hộ thiếu QA

Team không được sửa **blocked→not-applicable** khi F cần VoiceOver iPad trong release scope. Cần mở rộng lab hoặc có xác minh thay thế được owner phê duyệt; nếu scope thật loại iPad, định nghĩa target devices phải được **chốt trước** theo sản phẩm và chính sách.

### 21.4. Đừng đếm 20 acceptance checks thành 20 user reports

Functional test case là **scenario/assertion**, một tester có thể chạy nhiều; một pass không tương đương một người dùng hài lòng. Usability feedback ở mục 22 là **tập bằng chứng khác**.

## 22. Phản hồi người thử và task completion

Trong fixture, **24 người tuyển** nhưng chỉ **20 hoàn thành đủ cả N và F**. **10 người thử N→F, 10 người thử F→N**; 10 tester chính dùng Android và 10 dùng iOS. Đây là **pilot convenience sample**, không đại diện toàn bộ thị trường; 4 người bỏ giữa chừng phải được báo là **attrition**, không âm thầm xóa khỏi recruitment funnel.

### 22.1. Các task completion

| Task | N completed / eligible | F completed / eligible | Điều rút ra có giới hạn |
|---|---:|---:|---|
| **T01: lưu note offline** | **20/20** | **20/20** | Không thấy khác biệt trong sample này. |
| **T02: reconnect & xác minh một note** | **19/20** | **18/20** | Khác biệt 1 người; xem lỗi/timing cụ thể. |
| **T03: account switch/UI ownership** | **20/20** | **20/20** | Không chứng minh tuyệt đối no security bug. |
| **T04: nhập một note qua Share Sheet** | **18/20** | **15/20** | F có thêm 3 task failures trong sample; điều tra iOS bridge. |
| **T05: screen-reader Save** | **5/6** | **4/6** | Chỉ 6 testers thuộc accessibility subset, không gộp vào /20. |

### 22.2. Preference sau khi thử cả hai

**11/20** nói thích N hơn, **7/20** thích F hơn, **2/20** không có preference. **11+7+2=20**, nhưng **11/20=55%** là sample preference, **không chứng minh 55% toàn bộ user market thích native**. Tỷ lệ hoàn thành task và mức độ nghiêm trọng của lỗi quan trọng hơn một lựa chọn thẩm mỹ.

### 22.3. Nội dung định tính minh họa

| Quote minh họa | Hypothesis cần xác minh |
|---|---|
| “F mở lần đầu hơi chậm trên máy cũ.” | Cold-to-usable trên A-low; trace init plugin/app data. |
| “Tôi không tìm thấy note đã share từ Photos.” | iOS Share Extension/App Group/backend ownership. |
| “N dễ dùng nút quay lại hơn trên Android.” | System Back behavior và task navigation. |
| “Hai bản đều lưu offline ổn với tôi.” | User satisfaction, nhưng vẫn cần process-death/idempotency tests. |
| “Ở iPad chữ to, nút Save khó đọc.” | Dynamic Type/VoiceOver accessibility; lab test thiếu. |

Đây là **câu nói tổng hợp, không phải trích dẫn của người thật**. Trong dự án thật, trích dẫn chỉ dùng khi **tester consent/retention policy** cho phép, ẩn các dấu định danh.

### 22.4. Report counts không bằng unique bugs

Giả định N nhận **8 feedback submissions**, F nhận **12 submissions** trong cùng cửa sổ; không suy F có 12 distinct bugs. Một root cause có thể sinh nhiều reports, một feedback có thể là feature request. Dùng **triage clusters, severity và verified reproduction**.

### 22.5. Tại sao chưa có “winner UX” chắc chắn?

Chỉ 20 người, crossover effects, một số task chưa giải quyết và device mix không hoàn toàn đại diện. Kết luận hợp lệ: **trong pilot, N có 3 task completions Share Sheet nhiều hơn F, 11 người ưu tiên N**, nhưng chưa đủ để suy tốt hơn cho thị trường. Đề xuất **retest F sau fix native bridge** với một sample đại diện hơn.

## 23. Chi phí dự kiến: “viết một codebase” không giảm mọi hạng mục

### 23.1. Một bảng effort cùng phạm vi sáu tháng

**Tất cả person-days sau là estimate tổng hợp**, chưa phải actual timesheets. Một person-day bao gồm một ngày công theo chuẩn đội. Native N có **hai UIs**; Flutter F có **shared UI/logic** nhưng vẫn cần Android/iOS native bridge, extension và QA platform-specific.

| Work package | N (person-days) | F (person-days) | Ghi chú |
|---|---:|---:|---|
| **Feature implementation** | **56** | **38** | F chia phần lớn UI/domain. |
| **Native integrations/bridges** | **9** | **18** | F thêm plugin/native extension/interop work. |
| **QA, accessibility, release regression** | **16** | **22** | Fixture F cần kiểm plugin/OS behavior và bridge. |
| **Six-month maintenance reserve** | **20** | **18** | Android/iOS OS update, SDK bugs, crash triage. |
| **Tổng effort** | **101** | **96** | Cùng phạm vi, cùng đơn vị, gồm 6 tháng. |

### 23.2. Phân biệt hai câu nói “F rẻ hơn”

**Feature implementation riêng:** \(56-38=18\) person-days, tiết kiệm **18/56≈32,14%** so với N trong hạng mục feature.

**Toàn bộ sáu tháng:** \(101-96=5\) person-days, tiết kiệm **5/101≈4,95%** so với N. Nếu trích “Flutter rẻ hơn 32%” mà không nói chỉ đo **feature implementation**, đó là một diễn giải không trung thực về total cost.

### 23.3. Initial work trước maintenance

N initial = **56+9+16=81** person-days; F initial = **38+18+22=78** person-days; F tiết kiệm **3/81≈3,70%** ở phạm vi initial build+integrations+QA. Không cộng maintenance 20/18 một lần nữa khi đã dùng 101/96.

### 23.4. Ước lượng sai số

Nếu estimate mỗi tổng có uncertainty **±20%**, N xấp xỉ **[80,8;121,2] person-days**, F xấp xỉ **[76,8;115,2] person-days**. Hai khoảng **chồng lấn rất nhiều**; không tuyên bố F chắc chắn ít effort hơn chỉ từ chênh **5 person-days**. Đây là **scenario range**, không phải statistical 95% CI của actual work.

### 23.5. Calendar delivery không bằng tổng effort

N 101 person-days có thể hoàn thành trong lịch ngắn hơn F 96 person-days nếu có hai teams song song, hoặc chậm hơn do duplicated reviews. Muốn dự báo ngày phát hành, cần **critical path, developer skills, task dependencies, release windows, vacations và QA capacity**; không chia tùy tiện cho “hai người” khi công việc không song song được.

## 24. Risk register: ghi mức độ và chủ sở hữu

| Risk ID | Kịch bản | Candidate ảnh hưởng | Likelihood/impact mô tả | Guard / owner |
|---|---|---|---|---|
| **RK01** | Share Extension không import đúng App Group | F trong fixture (cũng cần test N) | **High / Critical nếu mất note** | Swift/Flutter bridge owner, device regression. |
| **RK02** | Plugin Photo Picker/permissions chậm cập nhật khi OS mới | F | **Medium / High** | Vendor monitoring, native fallback plan. |
| **RK03** | Hai native repos drift về domain/session invariants | N | **Medium / High** | Contract tests, shared backend protocol, code review. |
| **RK04** | Startup vượt budget trên A-low | F trong fixture | **High / Medium UX** | Startup traces, optimize initialization, remeasure. |
| **RK05** | App update/cached notes bị mất sau migration | Cả hai | **Low? / Critical** (unknown probability) | Atomic migration tests and backup plan. |
| **RK06** | Team không có chuyên gia iOS extension/Kotlin/Flutter | Phụ thuộc team | **Variable** | Skills matrix, hiring/training estimate. |
| **RK07** | Accessibility regression trên iPad Dynamic Type | F đang BLOCKED; N cần coverage thật | **Unknown / High** | VoiceOver real-device test owner. |
| **RK08** | App Store/Play cập nhật API/SDK/privacy rules | Cả hai | **Ongoing / High** | Dependency policy monitor + annual maintenance. |
| **RK09** | Debug vs Release config làm performance compare sai | Cả hai | **High bias / Medium** | Artifact manifest and independent reviewer. |
| **RK10** | User testing carryover hoặc sample không đại diện | Cả hai | **High bias / Medium** | Randomize order, recruit coverage, anonymize results. |

### 24.1. Không biến đánh giá định tính thành xác suất cụ thể

“Medium likelihood” không đồng nghĩa một xác suất đã tính từ thống kê. Nếu muốn expected monetary risk, cần **probability distributions, blast radius, costs và dữ liệu lịch sử**; với fixture không có, nêu mức uncertainty và remediation owner là đủ.

### 24.2. Risk F-P0-07 là failure hiện tại, không chỉ risk tương lai

iOS Share Extension **đang FAIL trong fixture acceptance**; không hạ nó thành “Medium risk có thể xử lý sau” khi R06 thuộc mandatory scope. Cần **fix/retest**, hoặc thay kiến trúc/scope bằng change control được product owner phê duyệt trước khi GO.

### 24.3. Risk N cũng cần nhìn thẳng

Native N có **2 codebases và duplicated feature logic**, có nguy cơ khác biệt validation/state handling giữa Android và iOS. **N=20/20 synthetic PASS** không chứng minh toàn bộ tương lai không có drift; cần contract tests, code ownership và release parity reviews.

## 25. Ma trận điểm trọng số: công cụ hỗ trợ, không phải máy quyết định

Định nghĩa điểm **1–5** (1=không đáp ứng/thấp; 3=chấp nhận được nhưng rủi ro; 5=rất tốt theo evidence). **Weights do hội đồng giả định chốt trước khi xem prototype**, tổng **100%**. Scores là **judgment có giải trình**, không phải số đo khoa học trực tiếp; hard gates ở mục 17 vẫn ưu tiên.

| Tiêu chí | Trọng số | N score/5 | F score/5 | Vì sao trong fixture |
|---|---:|---:|---:|---|
| **Data correctness & security** | **30%** | **5** | **4** | N 20/20; F còn iOS import fail, cần sửa. |
| **Startup/frame performance** | **20%** | **4** | **3** | F vượt A-low budgets; các device khác ít chênh. |
| **Usability/accessibility** | **15%** | **4** | **4** | Tương đối gần; accessibility subset nhỏ. |
| **OS/native integrations** | **15%** | **5** | **3** | F cần native bridge và có một failure hiện tại. |
| **Delivery & six-month effort** | **15%** | **3** | **4** | F estimate 96 vs N101 person-days; uncertainty lớn. |
| **Team maintenance/skill fit** | **5%** | **3** | **4** | Giả định team quen Dart, chưa có skill audit thật. |
| **Tổng** | **100%** | | | |

### 25.1. Công thức điểm

\[
\mathrm{WeightedScore} = \sum_i \left(\frac{w_i \cdot s_i}{5}\right),
\]

trong đó \(w_i\) là trọng số tính bằng **điểm phần trăm**, \(s_i \in [1,5]\). Vì tổng weights=100, điểm tối đa là **100/100**.

### 25.2. Tính N

N = \(30·5/5 +20·4/5 +15·4/5 +15·5/5 +15·3/5 +5·3/5\)
= **30+16+12+15+9+3 =85/100**.

### 25.3. Tính F

F = \(30·4/5 +20·3/5 +15·4/5 +15·3/5 +15·4/5 +5·4/5\)
= **24+12+12+9+12+4 =73/100**.

**Scorecard N 85 vs F 73** trong fixture phù hợp với lựa chọn N ở giai đoạn hiện tại. Nhưng ngay cả nếu F được 90 điểm, nó vẫn **NO-GO** khi **G03 Share Extension FAIL** hoặc **G05/G06 A-low không đạt**. Điểm tổng không được “mua” việc vi phạm hard requirements.

### 25.4. Tránh double-counting

**Startup performance** và **user complaint “launch chậm”** liên quan; nếu cộng cả hai ở hai tiêu chí mà không phân định (performance objective vs UX task completion), có thể **đếm hai lần một vấn đề**. Tương tự native bridge cost nằm trong effort, native integration score phản ánh capability/risk chứ không phạt cùng khoản tiền hai lần mà không giải thích.

## 26. Sensitivity analysis: nếu ưu tiên đổi thì điều gì thay đổi?

Giả định nhóm định làm **một phiên bản ghi chú rất đơn giản**, không cần iOS Share Extension/background sync và chủ sở hữu coi **tổng effort** quan trọng hơn startup. Đây là **scenario khác, chưa phải thay scope FieldNotes hiện tại**. Dùng **cùng scores chỉ để cho thấy độ nhạy trọng số**, trước khi cần đo lại với scope mới.

### 26.1. Trọng số thay đổi

| Tiêu chí | Trọng số gốc | Trọng số scenario effort-first |
|---|---:|---:|
| Correctness & security | 30% | **20%** |
| Performance | 20% | **10%** |
| Usability/accessibility | 15% | **10%** |
| Native integration | 15% | **10%** |
| Delivery effort | 15% | **40%** |
| Team skills/maintenance | 5% | **10%** |
| **Tổng** | **100%** | **100%** |

### 26.2. Tính lại

N effort-first = **20+8+8+10+24+6=76/100**.

F effort-first = **16+6+8+6+32+8=76/100**.

Chỉ đổi weights (giữ scores) làm **từ N dẫn 12 điểm xuống hòa 76–76**. Không được nói “F thắng vì cost” từ bảng này. Hơn nữa **hard gates và scope hiện tại không đổi**, F vẫn cần sửa Share Extension/kiểm accessibility và vượt A-low budgets trước khi GO.

### 26.3. Khi scope thật sự thay đổi

Nếu sản phẩm **bỏ Share Extension hoặc thay supported device baseline**, cần **ký duyệt scope, update feature contracts, re-estimate native integrations, re-run tests, re-score cả hai candidates**. Không dùng bảng weight scenario thay cho thực nghiệm mới.

### 26.4. Khi effort estimate đổi

Nếu Flutter native bridge từ **18 lên 28 person-days**, tổng F thành **106** thay vì **96**, vượt N101 thêm **5 person-days** (giữ hạng mục khác). Nếu plugin phát triển được và bridge xuống **10 person-days**, F thành **88**, ít hơn N101 **13 person-days**; vẫn phải kiểm behavioral parity. Một estimate biến động 8–10 days có thể đổi thứ tự chi phí mạnh hơn chênh 5 days ban đầu.

## 27. ADR: quyết định khuyến nghị có điều kiện cho FieldNotes

### 27.1. Phát biểu có thể bảo vệ

> **Trong fixture FieldNotes ở scope hiện tại, đề xuất N (Kotlin/Compose và SwiftUI) cho mốc phát hành đang xét.** Bằng chứng thăm dò: N đạt G01–G07 theo kết quả giả định, F hiện FAIL iOS Share Extension và các A-low budgets, một accessibility case chưa chạy; N có median cold startup A-mid thấp hơn 77,5ms; N được score 85/100 so với F73/100. **Đây không phải kết luận native luôn tốt hơn đa nền tảng.** Chi phí F ước tính ít hơn 5 person-days trong 6 tháng, nhưng chênh lệch nằm trong uncertainty; F có thể được xem xét lại sau sửa bridge, performance tuning, bổ sung device tests và review ROI.

### 27.2. Evidence yêu cầu trước khi dùng ADR trong dự án thật

1. **Verified release artifacts** của N và F, hashes/SDK/plugin versions và setup description.
2. **Benchmark raw traces** trên A-low/A-mid/I-old/I-new với đủ repetitions/thermal control, summary và uncertainty.
3. **Execution logs P0**: offline persistence, one logical sync effect, account isolation, Share Extension, permissions/accessibility.
4. **Usability study** đã consent, device/task mix, attrition và counterbalanced order.
5. **Person-day timesheets hoặc calibrated estimates** từ team, native bridge work và maintenance forecast.
6. **Security/privacy/release compliance** cho mỗi store và SDK dependencies.
7. **Decision log/owner approval** ghi tiêu chí hard và risk acceptance.

### 27.3. Điều kiện đảo hoặc xem lại quyết định

Xem lại nếu **F pass iOS extension + VoiceOver**, **A-low ≤1.100ms và ≤25 missed/1.000**, startup/size/energy đạt user requirements, effort/cost advantage lớn hơn uncertainty, hoặc team/OS/platform scope thay đổi. Khi đó có thể đưa **F hoặc KMP** vào vòng thẩm định tiếp.

### 27.4. Lựa chọn kiến trúc không phải tín ngưỡng

Đề xuất phải có **revisit date và trigger**. Nếu data thay đổi, nên thay kết luận; không chọn metric/feedback chỉ nhằm bảo vệ công nghệ đã triển khai. **Native ở lần này** có thể là quyết định đúng, **cross-platform ở dự án khác** cũng có thể đúng.

## 28. Lỗi lập luận thường làm buổi bảo vệ thất bại

| Phát biểu yếu | Vì sao yếu | Phát biểu kiểm chứng được |
|---|---|---|
| “Native chắc chắn nhanh nhất.” | Mỗi workload/OS/framework khác nhau. | N nhanh hơn F trên A-mid 77,5ms median trong fixture 12 pairs. |
| “Flutter chia 90% code nên tiết kiệm 50% budget.” | Code share ≠ total effort; bridges/QA/release. | F feature effort thấp hơn 18 days nhưng six-month total thấp hơn 5 days. |
| “iOS latency thấp hơn Android nên iOS stack tốt hơn.” | Khác device, OS metrics/time origin. | So N vs F **trong từng iOS device**. |
| “p95 từ 12 mẫu rất ổn.” | Tail quantile gần extreme, variance lớn. | Cần thêm repetitions/CI và report outlier policy. |
| “Một screenshot FPS chứng minh mượt.” | Không có frame distribution/script. | 1.000 frame observations cùng 60Hz/script/seed. |
| “Energy +0,3% nên Flutter hao pin.” | Battery gauge noise/thermal. | Giữ inconclusive đến khi controlled power measurement. |
| “20/20 functional PASS nghĩa không bao giờ lỗi.” | Sample test paths giới hạn. | N không có fail trên 20 synthetic mandatory tests; post-release monitor. |
| “18/20 PASS bằng 90% nên tạm phát.” | Có P0 fail, G07 không đủ. | F 18/19=94,74% among executed, G03 FAIL → NO-GO. |
| “11/20 thích N nên 55% users sẽ thích.” | Convenience sample nhỏ/carryover. | 11/20 trial testers ưu tiên N, chưa tổng quát. |
| “Một người gửi ba complaints = ba users.” | Feedback submissions ≠ unique people/issues. | Deduplicate reporters and clusters per consent policy. |
| “Nhiều lines shared là ít maintenance.” | Dependency churn/bridges/cross-platform regressions. | Đo tickets/effort trên lifecycle thật. |
| “N được 85 điểm nên được bỏ qua bảo mật.” | Weighted score không thay hard gates. | Mọi phương án phải pass owner/security invariants trước. |
| “F fail vì Flutter không làm được Share Extension.” | Có thể là integration bug của PoC. | F-P0-07 cần trace/bridge fix rồi retest. |
| “KMP chắc chắn thắng vì chia logic.” | Chưa có KMP PoC/cost/QA. | Nêu KMP là option chưa đo, lập experiment riêng. |
| “Chạy một thiết bị flagship là đủ.” | Audience thiết bị yếu/accessibility bị bỏ sót. | Có A-low, A-mid, I-old, I-new và device-mix rationale. |
| “Bỏ 1 test blocked để tăng pass rate.” | Thay mẫu số sau kết quả, che risk. | Report Planned20/Executed19/Blocked1 và mandatory status. |
| “Debug Flutter chậm nên loại.” | Debug mode có overhead. | Profile/release-like build và same device conditions. |
| “CI xanh nghĩa app offline đúng.” | Có thể chưa test crash/replay/account switch. | Fault-injection integration tests và durable-state oracle. |

### 28.1. Thứ tự bảo vệ đề xuất

Một bài trình bày hiệu quả nên theo: **(1) user outcomes/ràng buộc → (2) phương án và parity → (3) test plan → (4) số đo raw + không chắc chắn → (5) feedback → (6) costs → (7) hard gates → (8) score/sensitivity → (9) ADR + điều kiện đảo quyết định**. Không mở đầu bằng “team rất thích SwiftUI/Flutter” rồi tìm chứng cứ hỗ trợ sau.

## 29. Ma trận 60 ca nghiệm thu phương pháp đánh giá (E01–E60)

**Đây là test designs/checks**, không phải **60 lần đo hoặc 60 bài test đã chạy**. Phân biệt với **20 acceptance-test outcomes giả định/candidate** ở mục 21. Khi dùng thật, mỗi case phải ghi **candidate, platform/device/OS, commit/build artifact hash, dataset, method/version, expected, actual, outcome và owner**. Với test bị BLOCKED/NOT_RUN, không gán PASS hoặc xóa khỏi denominator sau khi đã đăng ký.

| ID | Điều kiện/test được kiểm | Oracle, kết luận cần ghi |
|---|---|---|
| **E01** | Đề bài có functional contract N/F tương đương | Chỉ so hiệu năng khi parity được kiểm. |
| **E02** | Native và Flutter dùng cùng 1.000 note seeds | Dataset hashes/cardinality khớp. |
| **E03** | Một candidate dùng mock storage, một dùng SQLite | Mark INCOMPARABLE hoặc sửa workload. |
| **E04** | N/F cùng staging backend/schema/latency controls | Không để backend khác tạo lợi thế giả. |
| **E05** | N Android Release, F Android Debug | Test không công bằng, chạy lại F profile/release. |
| **E06** | N/F cùng A-low device/OS | Paired device comparison hợp lệ. |
| **E07** | So iPhone vs Pixel startup trực tiếp | Không dùng để suy winner framework. |
| **E08** | Thermal/brightness thay giữa lượt | Record invalid/stratify, test lại theo protocol. |
| **E09** | N luôn test trước F trong mọi cặp | Cần randomization/counterbalance order. |
| **E10** | F có plugin init thêm 200ms | Trace plugin/host; không quy lỗi mọi Flutter app. |
| **E11** | Android TTID được trình bày như data-ready TTFD | Phân biệt TTID vs reportFullyDrawn. |
| **E12** | iOS XCTApplicationLaunchMetric vs Android TTFD | Không tự xem hai timing boundaries đồng nhất. |
| **E13** | Macrobenchmark StartupTimingMetric trên Android | Ghi StartupMode/CompilationMode/iterations. |
| **E14** | Flutter DevTools frame trace | Dùng profile mode, không so debug vs Release. |
| **E15** | React Native chưa được build/test | Không gán RN performance từ F numbers. |
| **E16** | KMP native UI nhưng chưa có PoC | Không gán KMP cost/perf từ N/F. |
| **E17** | A-mid paired sample count | Có **12 cặp** trong fixture, n nhỏ. |
| **E18** | A-mid N median từ raw | **630ms**. |
| **E19** | A-mid F median từ raw | **707,5ms**. |
| **E20** | A-mid median(F−N) | **77,5ms** trong data này. |
| **E21** | A-mid mean paired difference | **925/12≈77,08ms**. |
| **E22** | A-mid F/N median delta percent | **(77,5/630)×100≈12,30%**. |
| **E23** | p95 từ 12 paired samples | Không chứng minh tail SLO; cần tăng n/CI. |
| **E24** | A-low N median 980 vs budget1.100 | **PASS** G05 trong fixture. |
| **E25** | A-low F median1.180 vs budget1.100 | **FAIL** G05, vượt **80ms**. |
| **E26** | I-old N690 vs F730 | F +40ms, không tổng quát Android/iOS. |
| **E27** | I-new N490 vs F530 | F +40ms, cần user-relevance threshold. |
| **E28** | 60Hz frame budget | ≈**16,67ms**; 120Hz ≈8,33ms. |
| **E29** | A-low N missed20/1.000 frames | **2,00%**, PASS G06 ≤25. |
| **E30** | A-low F missed32/1.000 frames | **3,20%**, FAIL G06. |
| **E31** | A-mid frames missed12 vs20 per1.000 | N1,20%, F2,00% trong fixture. |
| **E32** | Android PSS vs iOS physical footprint | Không lấy chênh số MB giữa OS như cùng metric. |
| **E33** | N A-low PSS122MB, F155MB | F +33MB trong Android fixture. |
| **E34** | Device-targeted Android download size | N13,2MB; F18,5MB; F+5,3MB. |
| **E35** | iOS per-device app download size | N24MB; F29,5MB; F+5,5MB. |
| **E36** | A-low 30-min battery gauge N7,1 vs F7,4 percentage points | Không kết luận energy winner từ 0,3pp/noise. |
| **E37** | Offline N01 sau process death | Bản ghi persisted, không mất draft. |
| **E38** | Retry op-001 sau lost ACK | Một logical server effect, no duplicates. |
| **E39** | USER-A callback về sau khi USER-B login | Không hiện note A trong B/UI/cache. |
| **E40** | iOS Share Extension F-P0-07 | **FAIL ở prototype F**, cần bridge/owner fix. |
| **E41** | F-A11Y-12 chưa chạy trên iPad | **BLOCKED**, không PASS. |
| **E42** | Functional gate N planned20/pass20 | Executed100%, pass100% trong fixture. |
| **E43** | F planned20/pass18/fail1/blocked1 | Executed19/20=95%, pass18/19=94,74%. |
| **E44** | User study invited24/completed20 | **Attrition4**, không báo 24 completed. |
| **E45** | Crossover order N→F/F→N | **10/10** trong 20 completed, giữ seed resets. |
| **E46** | Share task completions N18/F15 out of20 | Chênh3 trong pilot, chưa market proof. |
| **E47** | Screen-reader subset N5/F4 out of6 | Denominator **6**, không /20. |
| **E48** | Preference N11/F7/tie2 | Tổng20, 55% pilot thích N không là market share. |
| **E49** | N feedback8, F feedback12 | Số submissions ≠ unique bugs/users. |
| **E50** | N feature56 vs F38 person-days | F ít hơn **18/56=32,14%** ở feature slice. |
| **E51** | N initial81 vs F78 | F tiết kiệm **3/81=3,70%** initial. |
| **E52** | N six-month total101 vs F96 | F ít hơn **5/101≈4,95%** total. |
| **E53** | Estimate uncertainty ±20% | Intervals overlap, chưa chứng minh chắc cost winner. |
| **E54** | Native integrations F từ18 lên28 days | F total **106**, vượt N101. |
| **E55** | Weighted scores N85/F73 | Có weights và evidence explanation; không thay hard gates. |
| **E56** | Effort-first weights cho cả hai | N76/F76, sensitivity làm hai options hòa điểm. |
| **E57** | Candidate fail owner isolation nhưng score90 | **NO-GO**, security invariant có trước score. |
| **E58** | Candidate F fix extension và tối ưu A-low | Re-run same protocol before reconsidering. |
| **E59** | React Native/KMP chưa đo, team đòi chọn thắng | **INSUFFICIENT_EVIDENCE**, cần PoC riêng. |
| **E60** | RC-02 fix lỗi RC-01 | New run/artifact ID; giữ lịch sử fail ban đầu. |

### 29.1. Nhóm kiểm thử

**E01–E16** kiểm experimental design/tooling, **E17–E36** kiểm số đo/thống kê, **E37–E43** kiểm correctness/release gate, **E44–E49** kiểm feedback, **E50–E60** kiểm cost/decision/review. Đừng nhầm 60 acceptance-design items với 60 users hoặc 60 benchmark repeats.

### 29.2. Expected rejection và test PASS

**E05** expected phát hiện phép so không công bằng; nếu evaluator từ chối so N Release với F Debug, **methodology negative test PASS**, nhưng **performance comparison vẫn BLOCKED** tới khi đo công bằng. Một test PASS không cho phép product decision GO tự động.

### 29.3. Những ca cần dữ liệu thật trong dự án

E13 yêu cầu **actual Macrobenchmark traces**, E39 cần **account switching integration logs synthetic**, E46 cần **tester study consented**, E52 cần **calibrated effort logs**. Trong bài, dữ kiện fixture chỉ giúp học cách diễn giải; không suy đã có CI, iPhone/Android measurements hoặc QA acceptance thật.

### 29.4. Không gắn “native wins” vào test expected

Nếu F sau tối ưu đạt G05/G06 và G03/G04, oracle phải đánh **PASS theo định nghĩa chốt trước**, không sửa thresholds hay cho FAIL vì người đánh giá thích native. Mọi candidate được phép vượt bằng cùng chuẩn.

## 30. Hai mươi kịch bản Gherkin kiểm cách bảo vệ quyết định

Đây là **scenario specifications**, không có step definitions hoặc device executions đã chạy. **Given** giả định dữ liệu/thiết lập, **Then** định nghĩa expected; mọi bước thật cần project source, test infrastructure và cùng build identities. Không có “Flutter fail” là expected chung cho mọi dự án.

~~~gherkin
Feature: Evidence-based architecture choice for Android and iOS FieldNotes

  Scenario: Equivalent functionality precedes performance comparison
    Given N persists notes with SQLite and F displays mock static notes
    When the reviewer receives a startup benchmark comparison
    Then the comparison is marked INCOMPARABLE
    And both candidates must implement the same feature and data contract

  Scenario: Benchmark release-like builds rather than development builds
    Given candidate N is an Android release build
    And candidate F is a Flutter debug build
    When a reviewer compares startup times
    Then the benchmark is rejected as biased
    And F is rerun with an appropriate profile or release configuration

  Scenario: Paired tests control device and operating system
    Given A-mid has the same Android version and data seed for N and F
    When one paired startup trial is collected
    Then both measured values share the same device and workload
    And run order and thermal conditions are recorded

  Scenario: Startup marker means a usable notes screen
    Given an app draws a splash screen before loading notes
    When the team measures startup to usable
    Then the marker fires after notes list becomes responsive
    And first frame is reported separately from fully usable content

  Scenario: Android macrobenchmark records compilation conditions
    Given an Android startup benchmark is used
    When StartupTimingMetric is collected
    Then StartupMode and CompilationMode and iterations are recorded
    And profile installation differences are not ignored

  Scenario: The A-mid native median is computed from raw samples
    Given the twelve N startup samples in the FieldNotes fixture
    When the samples are sorted and the median calculated
    Then the median is 630 milliseconds
    And no external device measurement is implied

  Scenario: Paired performance delta uses comparable observations
    Given twelve pairs of N and F startup samples
    When the median of F minus N pair differences is calculated
    Then the result is 77.5 milliseconds
    And the difference is not generalized to all apps

  Scenario: Small samples cannot prove production p95
    Given only twelve startup trials are available
    When the team tries to claim a stable p95 threshold
    Then the claim remains exploratory or insufficiently supported
    And additional traces and uncertainty analysis are requested

  Scenario: A-low startup hard gate rejects the current Flutter prototype
    Given the A-low budget is 1100 milliseconds
    And F median is 1180 milliseconds
    When gate G05 is evaluated
    Then this F candidate fails by 80 milliseconds
    And a performance optimization and retest may be proposed

  Scenario: Frame misses use the correct denominator
    Given F misses 32 frames among 1000 observations at 60 Hz
    When the rate is calculated
    Then the missed-frame fraction is 3.20 percent
    And it fails the 25 per 1000 G06 budget

  Scenario: Battery-gauge differences remain inconclusive
    Given N drops 7.1 and F drops 7.4 battery percentage points
    When a team claims F definitely uses more energy
    Then the claim is rejected without calibrated repeatable measurements
    And the outcome is recorded as INCONCLUSIVE

  Scenario: Offline sync has one logical effect despite retry
    Given USER-A saves N01 offline under operation op-001
    When the backend commits but the acknowledgement is lost and client retries
    Then exactly one logical N01 exists on backend and client
    And the operation receipt is reconciled by its stable key

  Scenario: Delayed callbacks must respect account generation
    Given USER-A started synchronization before logout
    When USER-B logs in and USER-A response arrives late
    Then USER-A data is not inserted into USER-B local or UI state
    And any violation blocks either architecture from release

  Scenario: Flutter native Share Extension regression must be verified
    Given the F iOS prototype fails a Share Extension import
    When a bridge implementation is updated
    Then the failure does not become PASS merely from a merged change
    And a device integration retest with the same owner assertions is required

  Scenario: Blocked accessibility test is not executed
    Given the iPad VoiceOver fixture test cannot run for candidate F
    When the evaluator calculates execution coverage
    Then the test remains BLOCKED and not executed
    And mandatory accessibility coverage remains unresolved

  Scenario: User study counterbalances prototype order
    Given twenty testers complete both candidates
    When ten use N before F and ten use F before N
    Then the counterbalanced order is recorded
    And carryover and attrition limitations are reported

  Scenario: Preference is not extrapolated to market share
    Given eleven of twenty pilot testers prefer N
    When stakeholders claim all users prefer native
    Then the claim is rejected as unsupported
    And only the pilot preference with sampling limitations is reported

  Scenario: Feature effort is not total six-month cost
    Given N implementation is 56 days and F implementation is 38 days
    And the six-month totals are 101 and 96 days
    When costs are presented
    Then feature savings and total savings are separated
    And the cost uncertainty is disclosed

  Scenario: Weight changes do not override data correctness
    Given effort-first weights yield a 76 to 76 score tie
    And F still fails the iOS extension acceptance gate
    When a release decision is made
    Then F is not approved based on score alone
    And the failed mandatory behavior must be fixed and retested

  Scenario: A new measurement run does not rewrite history
    Given F initial prototype has failed metrics and a logged issue
    And an optimized F revision has a new commit and benchmark result
    When the decision is revisited
    Then the new result uses a distinct run and artifact identity
    And the original failed report remains immutable
~~~

### 30.1. Gherkin là design, không phải chứng nhận kết quả

Khi chưa có Android Macrobenchmark/iOS XCTest traces, logs, test binaries và tester consent, tất cả scenarios ở đây là **DESIGNED/NOT_RUN**. Nói “Then median là 630ms” mô tả kết quả từ fixture đã cho, không phải kết quả một điện thoại đã đo.

### 30.2. Các test thuộc các tầng bằng chứng khác nhau

Scenario về **paired median** có thể kiểm bằng unit test thuần toán, nhưng **cold-to-usable** cần instrumented device và **screen reader** cần accessibility device test. Backend idempotency cần integration test/cố tình mất ACK. Đừng dùng một báo cáo unit tests PASS để tuyên bố mọi phát hành Android/iOS và native bridge đều đạt.

### 30.3. “Then failed” có thể là methodology PASS

Kịch bản “reject debug-vs-release comparison” được tính PASS nếu reviewer **từ chối kết quả thiên lệch đúng như oracle**, nhưng không thể ghi **performance F=PASS** từ đó. Tách trạng thái **đã kiểm quy trình** khỏi **kết luận sản phẩm**.

## 31. Đề thực hành P1–P9: tự bảo vệ lựa chọn công nghệ

### 31.1. Quy ước

Mọi bài P1–P9 **độc lập** trừ khi đề nói lấy dữ liệu từ một bảng trong chính bài. **Không cộng số người, số frame, lỗi hay person-days giữa các nhánh độc lập**. Dữ liệu là synthetic; nếu cần số đo thật mới kết luận, đáp án đúng là **INSUFFICIENT_EVIDENCE** hoặc đề xuất experiment. **Giải đề trước, xem đáp án mục 32 sau**. Trong buổi bảo vệ, người học phải nói **mức độ chắc chắn và rủi ro**.

### 31.2. P1 — Thẩm định feature parity và thiết kế thí nghiệm

**Tình huống độc lập:** Team trình bày N viết note offline bằng SQLite thật, dùng SwiftUI/Compose và API staging. F sử dụng Flutter Demo app chứa 200 note giả trong memory, chưa có Share Extension iOS nhưng chạy animation rất mượt. Trên một iPhone mới, F được chạy **Flutter profile**, N là **Xcode Release**; trên Android A-low, F chạy **debug**, N là **release**. Leader kết luận F thắng vì iPhone 120Hz và ít dòng code hơn.

**Yêu cầu:**

1. Liệt kê tối thiểu **sáu lý do** so sánh này không công bằng.
2. Mô tả **functional contract, seed data, backend, build/OS/device, startup ready marker và order randomization** cần chốt.
3. Phân biệt đúng **N vs F** với KMP native UI, React Native/Compose Multiplatform.
4. Nêu những **hard gates** về offline, owner isolation, Share Extension và accessibility cần trước performance win.
5. Phản hồi leader bằng một kết luận **tạm thời có thể kiểm chứng**, không chọn ngay framework.

### 31.3. P2 — Tính startup từ raw paired data

Dùng **12 cặp N/F A-mid** tại mục 18, với cùng device, workload và 60Hz. Không dùng các medians của A-low/iOS để cộng vào A-mid.

**Yêu cầu:**

1. Sắp xếp 12 samples N/F, tính **median N, median F**.
2. Tính **median paired difference và mean paired difference**, giải thích vì sao paired difference quan trọng.
3. Tính **% F cao hơn N** theo medians, mẫu số là N.
4. Có thể tuyên bố **p95 startup trong production** từ 12 mẫu này không? Vì sao?
5. Nếu group F nói “chênh 77,5ms nghĩa người dùng luôn thấy trễ đúng 77,5ms”, sai ở đâu?

### 31.4. P3 — Đánh giá performance hard gates

Dùng số liệu **A-low N980ms/F1.180ms**, startup budget **≤1.100ms**, frame misses N20/F32 trên **1.000 frames** cùng 60Hz, budget **≤25/1.000**. Một developer nhận thấy màn hình Native có **13,2MB download** còn Flutter có **18,5MB**, pin 30 phút 7,1% vs7,4% (battery gauge, chưa calibrate).

**Yêu cầu:**

1. Kiểm G05/G06 từng candidate, tính **margin và số lần vượt**.
2. Tính tỷ lệ missed frames phần trăm và delta percentage points.
3. Tính chênh lệch Android device-targeted size, xác định metric nào chưa là hard gate.
4. Có thể tuyên bố F luôn tốn pin hơn N từ 0,3 điểm phần trăm không?
5. Đề xuất **3 phép đo/trace** để tìm nguyên nhân F startup/jank cao, trước khi bỏ F.

### 31.5. P4 — Data integrity vượt điểm số

**Ba nhánh độc lập**:

- **A:** N và F đều gửi hai HTTP requests sau mất ACK; backend dùng owner-scoped idempotencyKey **op-001** và chỉ tạo một note N01.
- **B:** USER-A logout, USER-B login, callback của USER-A trả muộn khiến F hiển thị N01 của A trong B.
- **C:** F iOS Share Extension chưa nhập được note qua App Group, nhưng UI Flutter vẫn đạt 60fps.

**Yêu cầu:** xác định PASS/FAIL và lý do cho A/B/C; hướng khắc phục, ownership/security invariant, cần evidence gì khi sửa. Giải thích tại sao **tốc độ/chi phí/score** không đổi được hard-gate verdict.

### 31.6. P5 — Đọc phản hồi người dùng không thổi phồng

Dữ kiện mục 22: **24 người tuyển, 20 hoàn thành cả N/F, 10 N→F, 10 F→N**; preference **N11, F7, Tie2**; task Share Sheet **N18/20, F15/20**; screen-reader subset **N5/6, F4/6**. Giả định một tester có thể gửi nhiều comments.

**Yêu cầu:**

1. Tính **attrition** dạng số người và % so với recruited.
2. Tính preference shares trong **20 completed**, không suy market share.
3. Tính Share Sheet completion % N/F và delta **percentage points**.
4. Tính screen-reader subset completion % dùng mẫu số 6, không phải 20.
5. Nêu tối thiểu bốn nguồn bias và cách cải thiện study.
6. Nếu F có 12 feedback submissions và N 8, có thể nói “F có 4 unique bugs hơn N” không?

### 31.7. P6 — Tách implementation effort khỏi total cost

Dùng fixture mục 23:

| Component | N (person-days) | F (person-days) |
|---|---:|---:|
| Feature | 56 | 38 |
| Platform integration | 9 | 18 |
| QA | 16 | 22 |
| 6-month maintenance | 20 | 18 |

**Yêu cầu:**

1. Tính **initial person-days** trước maintenance và **six-month total**.
2. Tính % F tiết kiệm ở **feature-only, initial và total**, dùng N là baseline.
3. Với uncertainty ±20%, tính **ranges** của hai total estimates, có kết luận F rẻ hơn chắc chắn không?
4. Nếu F native bridges cần **28 thay vì18 person-days**, tính total F mới và so N.
5. Giải thích **person-days khác calendar days** và cách team skills/parallelism ảnh hưởng deadline.

### 31.8. P7 — Chấm điểm và phân tích độ nhạy

Dùng **six categories và scores** tại mục 25:

| Tiêu chí | N score | F score |
|---|---:|---:|
| Data correctness/security | 5 | 4 |
| Performance | 4 | 3 |
| Usability | 4 | 4 |
| Native integration | 5 | 3 |
| Delivery effort | 3 | 4 |
| Team fit | 3 | 4 |

**Base weights:** **30,20,15,15,15,5** (%); **effort-first weights:** **20,10,10,10,40,10** (%), theo cùng thứ tự. Score = Σ(weight×score/5).

**Yêu cầu:**

1. Kiểm tổng weights=100%, tính score N/F ở mỗi bộ.
2. Tính điểm cách biệt base, nêu điều gì xảy ra ở effort-first.
3. Giải thích **hard gate** có bị score hòa hoặc thắng che đi không.
4. Nêu một cách tránh **double-count** performance và UX complaints.
5. Kể **hai tình huống** làm lựa chọn cần xem lại, mà không khẳng định chắc F sẽ thắng.

### 31.9. P8 — Tính release gate độc lập với 20 outcomes

Dùng chính **20 acceptance-case fixture mục 21**, **độc lập với 60 test designs** ở mục 29:

- N: **20 planned, 20 PASS, 0 FAIL, 0 BLOCKED, 0 NOT_RUN**.
- F: **20 planned, 18 PASS, 1 FAIL (iOS Share Extension), 1 BLOCKED (iPad VoiceOver), 0 NOT_RUN**.

**G07:** execution coverage **≥95%**, pass among executed **≥95%**, và **G01–G04 critical behaviors** không còn FAIL/BLOCKED trong phạm vi release.

**Yêu cầu:**

1. Tính executed, coverage, pass among executed và pass among all planned cho N/F.
2. Nếu có người sai lầm tính BLOCKED là executed ở F, báo coverage sẽ sai thành bao nhiêu?
3. Candidate nào đạt G07? Candidate nào đủ G01–G04 theo thông tin đề?
4. Khi F đã merge fix Share Extension nhưng **chưa chạy device test**, có được đổi FAIL thành PASS không?
5. Nếu **F-RC02 độc lập** đã chạy **20/20 PASS**, iOS extension/VoiceOver confirmed, và after optimization A-low startup=**1.050ms**, missed frames=**22/1.000** với cùng method, có đủ điều kiện **đề xuất xem xét F** không? Có thể xóa lịch sử F-RC01 không?

### 31.10. P9 — Soạn bảo vệ kiến trúc có phản biện

**Tình huống độc lập:** Hội đồng hỏi “Vì sao không chọn Flutter cho nhanh?” và “Vì sao không chọn KMP để chia business logic?”. Product scope vẫn có **Android+iOS, offline idempotency, account isolation, iOS Share Extension, accessibility**, và thời hạn phát hành không cho phép bỏ yêu cầu P0. Candidate N/F đang có đúng số liệu fixture mục 16–27; **KMP chưa có prototype benchmark**.

**Yêu cầu:**

1. Viết một **ADR một trang** với Context, Decision, Rationale (≥3 measurements/feedback facts), Alternatives, Risks, Revisit Triggers, Evidence Gaps.
2. Đáp câu hỏi **“F có ít implementation days hơn sao vẫn không chọn?”** bằng số tổng và uncertainty, không chê Flutter.
3. Đáp câu **“KMP thì sao?”** mà không bịa benchmark.
4. Đề xuất một **6-week validation roadmap** (mốc do đề tự thiết kế, không phải kế hoạch thật đã phê duyệt) để chứng minh/đảo quyết định.
5. Nêu điều kiện về **reviewer conflict-of-interest, data privacy và reproducible evidence** để bảo vệ trước phản biện.

### 31.11. Yêu cầu nộp bài

Bộ hồ sơ gồm **Feature Contract R01–R09, Experiment Protocol, Device Matrix, Synthetic Data Interpretation, Benchmark Analysis, Offline/Session Correctness Tests, Usability Feedback Summary, Effort Table, Weighted Scorecard, ADR và Follow-up Plan**. Trong report dùng nhãn **SYNTHETIC/NOT_RUN** ở nơi chưa thực thi, không sửa source data để hỗ trợ lựa chọn. Nếu dùng dự án thật, thay bằng **trace IDs, source commits, anonymized tester evidence và owner approvals**.

## 32. Đáp án tự đối chiếu P1–P9

### 32.1. P1 — Đánh giá công bằng trước

**Ít nhất sáu vấn đề:** (1) N dùng DB thật còn F dùng memory mock; (2) dataset 1.000 vs200; (3) F chưa có iOS Share Extension trong scope; (4) Android F Debug vs N Release; (5) iPhone 120Hz không đồng nhất Android/iPhone test conditions; (6) chênh backend/no real offline sync; (7) không có sample/control/thermal/order protocol; (8) UI animation mượt không chứng minh no data loss; (9) lines of code không phải total cost.

Phải xây **cùng R01–R09 functional contract, same backend/API/seed, image assets, build optimization, 60Hz/refresh budget, OS/device pairs, startup-to-usable marker, counterbalanced launch order và run artifacts**. N=Kotlin/Swift native, F=Flutter/Dart+bridges; KMP có thể chỉ chia domain logic với native UI, RN có New Architecture và cần PoC riêng. **G01–G04** owner/data integrity/share/accessibility phải đáp ứng trước. Kết luận: **INCOMPARABLE ngay lúc này**, sửa PoC rồi đo, chưa có bằng chứng F hay N thắng.

### 32.2. P2 — Median và paired differences

N sorted **610,615,620,620,625,630,630,635,640,640,645,650** ⇒ **median N630ms**.

F sorted **680,685,690,695,700,705,710,715,715,720,730,740** ⇒ **median F707,5ms**.

Differences sorted **70,70,70,70,75,75,80,80,80,80,85,90** ⇒ **median paired diff77,5ms**; tổng **925ms**, mean **925/12≈77,08ms**. Percentage F higher = **77,5/630×100≈12,30%**.

Đây là **12 paired synthetic observations**, nên không có cơ sở khẳng định một **p95 ổn định cho production**. **77,5ms** là summary của phân phối, **không có nghĩa mỗi lần launch** hay mỗi người luôn cảm nhận trễ đúng 77,5ms. Cặp chênh thấp nhất **70ms**, cao nhất **90ms** trong fixture.

### 32.3. P3 — Performance và kích thước

| Metric | N | F | Gate |
|---|---|---|---|
| **A-low startup** | **980ms**, margin **120ms dưới** | **1.180ms**, **80ms vượt** | N PASS / F FAIL G05. |
| **A-low missed frames** | **20/1.000=2,00%**, margin5 frames | **32/1.000=3,20%**, vượt7 frames | N PASS / F FAIL G06. |
| **Download size** | **13,2MB** | **18,5MB**, hơn **5,3MB** | Chưa có product hard threshold. |
| **Battery gauge** | **7,1pp/30 phút** | **7,4pp/30 phút** | Chênh **0,3pp**, INCONCLUSIVE. |

Missed-frame rate delta **3,20−2,00=1,20 percentage points**, không nói tăng **1,20% relative**. F so với N relative frame-miss rate là **(3,2−2,0)/2,0=60%**, nhưng **absolute user impact** phải xem trace/cadence; không biến 60% thành tỷ lệ users mất trải nghiệm.

Ba bước đo tiếp: **(1) Macrobenchmark/Flutter DevTools startup trace chi tiết plugin/DB initialization**, **(2) frame timing + UI/raster traces cùng 1.000 items**, **(3) kiểm release flags/Baseline Profiles/cache/thermal rồi benchmark lại sau tối ưu**. Pin cần controlled repeat trials nếu làm tiêu chí.

### 32.4. P4 — An toàn dữ liệu vượt chi phí

- **A:** **PASS** business invariant nếu backend đã xác minh hai attempts cùng owner+op-001 chỉ tạo **một logical effect**. Hai network requests không phải hai notes; cần server receipt/DB evidence.
- **B:** **FAIL Critical G01** vì lộ USER-A note sang USER-B. Fix owner/sessionGeneration guarded reducer, cancel stale work, segregate caches và backend authorization, retest account switch/late callback.
- **C:** **FAIL G03**: iOS Share Extension không hoàn thành core task. Trace signed App Group/extension native bridge, observe process restart, owner-scoped import và test real device; 60fps không thay chức năng.

Nếu chưa có actual verification, trạng thái là **FIX_READY_FOR_VERIFY**, không được đổi thành PASS chỉ khi PR merged. Hard gates **không quy đổi thành điểm performance/effort**.

### 32.5. P5 — Người dùng trong pilot

Recruitment **24**, completed both **20**, attrition **4/24≈16,67%**. Trong 20 completed: preference **N11/20=55%, F7/20=35%, tie2/20=10%**.

Share task: **N18/20=90%**, **F15/20=75%**, delta **15 percentage points**. Screen-reader subset: **N5/6≈83,33%**, **F4/6≈66,67%**, delta **≈16,67pp**, **không chia cho 20**.

Bias có thể gồm **volunteer/convenience sampling, carryover learning, order effects, fatigue, tester knowledge of framework, device/OS imbalance, dropout bias và backend variance**. Cải thiện bằng **counterbalanced sequence, randomized allocation, blinded branding, fixed data, representative devices, preregistered tasks, more participants và stratified reporting**. **12 vs8 submissions không nghĩa F có 4 unique bugs hơn N**; khử trùng lặp root cause và affected testers.

### 32.6. P6 — Person-days và uncertainty

| Phạm vi | N | F | Tiết kiệm F so với N |
|---|---:|---:|---:|
| **Feature-only** | **56** | **38** | **18/56≈32,14%** |
| **Initial incl. integration+QA** | **81** | **78** | **3/81≈3,70%** |
| **6-month total incl. maintenance** | **101** | **96** | **5/101≈4,95%** |

Uncertainty giả định **±20%**: N **[80,8;121,2]**, F **[76,8;115,2]** person-days, overlap mạnh nên chưa thể nói F rẻ chắc. Nếu F integration tăng **18→28**, F total tăng **10** lên **106**, nhiều hơn N101 **5 person-days**. **Person-days đo effort**, không tự là calendar days vì people allocation, skill/parallelism/critical path khác.

### 32.7. P7 — Weighted scores và sensitivity

Base weights **30+20+15+15+15+5=100%**. N **30+16+12+15+9+3=85/100**; F **24+12+12+9+12+4=73/100**; cách biệt **12 điểm** N trước.

Effort-first weights **20+10+10+10+40+10=100%**. N **20+8+8+10+24+6=76/100**; F **16+6+8+6+32+8=76/100**; hòa. **F vẫn FAIL hard gates trong fixture**, nên hòa score không tạo quyền release.

Để tránh double-count, dùng **objective frame timing** ở Performance, còn UX score chỉ đánh **task completion/navigation/accessibility**; không phạt “startup chậm” hai lần nếu cùng metric. Có thể revisit khi **F native bridge fixed + A-low budgets pass**, hoặc **scope bỏ Share Extension/team skills/cost assumptions đổi**. Đó là điều kiện **cần đo lại**, không lời hứa F sẽ thắng.

### 32.8. P8 — Functional release gate

| Candidate | Executed | Coverage | PASS among executed | PASS among planned |
|---|---|---|---|---|
| **N** | **20** | **20/20=100%** | **20/20=100%** | **100%** |
| **F** | **19** | **19/20=95%** | **18/19≈94,74%** | **18/20=90%** |

N đạt G07 theo fixture; F **không đạt G07 pass-rate ≥95%**; G03 Share Extension **FAIL**, G04 accessibility **BLOCKED**. Coi blocked executed làm F **20/20=100% coverage sai**, trong khi pass rate không thể bị tính như không có thiếu coverage. F không được sửa **FAIL thành PASS** sau merge mà chưa có test.

Trong **F-RC02 độc lập giả định**, 20/20 actual PASS, A-low **1.050ms ≤1.100ms** (margin50ms) và **22/1.000 ≤25** (margin3 frames), iOS Share Extension/VoiceOver được verify đúng scope → **có thể đưa F trở lại vòng lựa chọn**, so total effort, maintenance, usability và device evidence. Không tự kết luận F đã phát hành hoặc chắc chắn thắng, và **không xóa F-RC01 FAIL history**.

### 32.9. P9 — ADR mẫu để bảo vệ trước hội đồng

**Context:** FieldNotes cần Android/iOS, offline-first, owner-safe sync, Share Extension, accessibility, release trong scope đã xác nhận. **Alternatives:** N Kotlin/Compose+SwiftUI, F Flutter+native bridges, KMP shared logic+native UIs chưa có PoC.

**Decision (tạm thời):** Chọn **N cho release scope hiện tại**, yêu cầu thu actual evidence trong project thật. **Rationale:** (1) A-low N980ms/F1180ms, F vượt startup budget80ms; (2) N20/20 mandatory PASS, F18PASS/1FAIL/1BLOCKED; (3) pilot Share task N18/20 vs F15/20; (4) cost total N101/F96 person-days chênh 5 days nằm trong uncertainty; (5) weighted base N85/F73, sensitivity có thể hòa.

**Risks:** N duy trì duplicated logic/2 release pipelines, cần contract tests và parity reviews; F nếu chọn sau này có plugin/bridge/tail-latency risks. **KMP:** Đề xuất thẩm định riêng vì có thể chia domain và giữ native UI; **chưa đo nên không xếp hạng**. **Revisit:** khi F đạt G03/G04/G05/G06 với artifact và traces thật; hoặc task scope, team skills, six-month TCO thay đổi.

**Roadmap sáu tuần minh họa, không phải lịch đã cam kết:** tuần 1 chốt API/data/device/test gates; tuần 2 hoàn thiện PoC parity; tuần 3 chạy release-like benchmarks/trace; tuần 4 user crossover/accessibility; tuần 5 fix native bridge và regression/fault tests; tuần 6 review costs, security, ADR và approve decision. Nếu device/tester thiếu, ghi **BLOCKED** và cập nhật timeline, không giả đã xong.

**Bảo vệ sự độc lập:** Định nghĩa criteria trước kết quả, giao người **không trực tiếp chọn framework** review test protocol/weights, lưu raw artifacts, ẩn tester PII, công bố mọi negative results và giữ immutable run history. Câu trả lời “Flutter 38 thay vì 56 person-days làm features” phải đi kèm **total 96 vs101, uncertainty ±20%, native integration 18 vs9 và QA22 vs16**; không bịa benchmark KMP.

### 32.10. Rubric tự chấm

| Trọng số | Tiêu chí |
|---:|---|
| **15%** | Feature parity/device/setup/release build methodology. |
| **20%** | Startup/frame/energy/size calculations, correct units. |
| **15%** | Offline/security/platform integration hard gates. |
| **15%** | Usability paired study, attrition, accessible feedback. |
| **15%** | Effort/TCO ranges và sensitivity. |
| **10%** | ADR có điều kiện, phản biện có căn cứ và không bịa kết quả KMP/RN. |
| **10%** | Reproducible evidence, tester privacy và clear unknowns. |

Tổng **100%**. Rubric là công cụ học, **không chứng nhận dự án thật đã đạt release gate**.

## 33. Hồ sơ bằng chứng cần nộp khi đánh giá dự án

Một hồ sơ có thể kiểm chứng phải nối **source commit → build configuration → measurement run → results → feedback → decision**. Không dùng ảnh chụp một biểu đồ đẹp mà thiếu device/OS/build hay dữ liệu nguồn.

### 33.1. Evidence manifest YAML minh họa

~~~yaml
isSynthetic: true
project: FieldNotes
serviceName: MOBILE_APPLICATION_DEVELOPMENT
evaluationId: EVAL-FIELDNOTES-001
date: "2026-12-15"
question: "Native N or Flutter F for Android+iOS release?"
candidates:
  native:
    code: N
    stack: "Kotlin/Jetpack Compose + SwiftUI"
    commit: TO_BE_CAPTURED
    androidAabSha256: TO_BE_CALCULATED
    iosArchiveSha256: TO_BE_CALCULATED
  flutter:
    code: F
    stack: "Flutter/Dart + Kotlin/Swift native integrations"
    commit: TO_BE_CAPTURED
    flutterVersion: TO_BE_CAPTURED
    androidAabSha256: TO_BE_CALCULATED
    iosArchiveSha256: TO_BE_CALCULATED
protocol:
  parityContract: "R01-R09"
  deviceMatrix: [A-low, A-mid, I-old, I-new]
  startupSemantics: "cold process to usable note list"
  pairedA-midTrials: 12
  frameSample: "1000 observations per candidate and device"
  androidBenchmarkMode: TO_BE_CAPTURED
  iosXctestConfiguration: TO_BE_CAPTURED
  thermalAndOrderLogs: TO_BE_ATTACHED
data:
  seedNotes: 1000
  thumbnails: 50
  backend: STAGING_S1_PLACEHOLDER
  ownerIds: [USER-A, USER-B]
results:
  launchRawCsv: SYNTHETIC_IN_LESSON
  frameTraceRefs: NOT_AVAILABLE
  crashAndOwnerTests: HYPOTHETICAL_FIXTURE
  userStudy: "20 completed of 24 invited, synthetic"
  effortEstimate: "N101 and F96 person-days, +/-20% assumption"
decision:
  status: PROVISIONAL_NATIVE_IN_FIXTURE
  hardGateViolations: [F-G03, F-G05, F-G06, F-G07]
  blockedItems: [F-G04]
  approvedForRealRelease: false
  revisitTriggers: "F fixes and comparable retest"
review:
  productOwner: NOT_ASSIGNED
  performanceReviewer: NOT_ASSIGNED
  privacyReviewer: NOT_ASSIGNED
actualToolExecution: NOT_RUN
~~~

Đây là **manifest minh họa**, không có build/hash thật, không phải benchmark archive. Trong dự án thật không để **TO_BE_...** rồi tuyên bố evidence PASS; cần link đến **raw measurements, scripts, artifact hashes và approval** được lưu trong hệ thống có quyền.

### 33.2. Thực thi một lần đo có run ID

| Trường | Ý nghĩa |
|---|---|
| **Run ID** | Phân biệt BENCH-001 và BENCH-002 sau tối ưu. |
| **Candidate/version** | N/F, exact dependency/Flutter/SDK versions, feature flags. |
| **Device/OS** | Model/device ID đã ẩn danh, OS build, refresh rate. |
| **Scenario/data** | Seed hash, cold/warm protocol, note count, backend load. |
| **Instrumentation** | Macrobenchmark/XCTest/Instruments/DevTools version, marker definition. |
| **Start/end/timezone** | Thời điểm, thermal/network condition, cooldown và failures. |
| **Raw results** | CSV/traces, không chỉ rounded average. |
| **Exclusions** | Lý do invalid samples chốt trước, ai phê duyệt. |
| **Outcome** | PASS/FAIL/BLOCKED/INCONCLUSIVE theo threshold và uncertainty. |

### 33.3. Testers không phải chỉ là điểm số

Feedback cần có **consent, purpose, task completion records, anonymous IDs, preference/quotes theo phạm vi được phép, retention/deletion rules**. Không gửi **Apple ID, email, screenshot chứa note riêng tư** vào slide public. Nếu người dùng muốn xóa dữ liệu feedback theo policy applicable, phải có đầu mối xử lý.

### 33.4. Bằng chứng tính đúng data integrity

Một account-switch test phải có **before/after snapshots của USER-A và USER-B synthetic, local DB owner scopes, backend receipt IDs, session generation, event timestamps**. Có thể chứng minh invariant mà không log raw access tokens, note body thật hoặc account emails. Nếu server ACK mất, vẫn phải xác minh **logical outcome**, không chỉ số request.

## 34. Mẫu báo cáo bảo vệ kiến trúc một trang

Phần này là **mẫu cấu trúc có thể copy vào slide/ADR**, không phải báo cáo một dự án đã triển khai. Điền đúng artifact IDs và test outcomes khi có dữ liệu thật.

### 34.1. Executive question

**“Giữa N và F, phương án nào đáp ứng R01–R09 trên thiết bị mục tiêu với rủi ro dữ liệu nhỏ nhất và tổng effort hợp lý cho sáu tháng đầu?”** Tránh câu hỏi không đo được như **“Framework nào tối ưu nhất thế giới?”**.

### 34.2. Prototype validity

Ghi **parity gaps** và kết luận. Nếu cùng chức năng/seed chưa hoàn tất thì báo **comparison invalid** và nêu plan. Nếu có parity nhưng candidate fail acceptance, để lỗi đó trong **hard-gate section**, không giấu dưới appendix.

### 34.3. Bảng ba nhóm chứng cứ trọng yếu

| Khía cạnh | N trong fixture | F trong fixture | Ý nghĩa với quyết định |
|---|---|---|---|
| **A-low cold startup** | **980ms** | **1.180ms** | F vượt G05 80ms. |
| **A-low frame misses** | **20/1.000** | **32/1.000** | F vượt G06 7 frames/1.000. |
| **Mandatory acceptance** | **20 PASS /20 planned** | **18 PASS,1 FAIL,1 BLOCKED /20** | F còn P0 extension/accessibility gap. |
| **Share Sheet task completion** | **18/20** | **15/20** | N tốt hơn trong pilot, sample nhỏ. |
| **Six-month effort** | **101 person-days** | **96 person-days** | F advantage 5 days, uncertainty ±20%. |
| **Weighted scorecard** | **85/100** | **73/100** | Hỗ trợ N, không thay hard gates. |

### 34.4. Khẳng định và phản biện đặt cạnh nhau

| Claim | Counterpoint phải tự trình bày |
|---|---|
| “N đạt hết các P0 checks được mô phỏng.” | 20 cases không bao phủ mọi lỗi phát hành; cần CI/device retests thật. |
| “F chưa đạt current release gates.” | Đây là một PoC implementation, không phải giới hạn bất biến của Flutter. |
| “F ít effort hơn.” | Total saving 5/101≈4,95%; effort uncertainty lớn. |
| “11/20 thích N.” | Convenience sample không suy market preference. |
| “KMP chưa được chọn.” | KMP chưa được thử, cần riêng cost/interop/performance study. |

### 34.5. Decision và confidence

**Provisional decision:** chọn N cho scope hiện tại; **confidence thấp–vừa** vì synthetic/pilot và sample nhỏ. **Không có approval phát hành thật**; muốn tăng confidence cần benchmark theo protocol trên hardware thật, owner/session tests, real iOS share/accessibility và team estimates hiệu chỉnh.

### 34.6. Các câu hội đồng thường hỏi

1. **“Chênh 77,5ms có thật đáng kể?”** — Chỉ trên A-mid synthetic; A-low hard budget +200ms mới là cảnh báo rõ theo scope.
2. **“F có ít code hơn sao lại nhiều QA hơn?”** — Plugin/native bridge và hai OS vẫn cần full test matrix; estimate phải minh bạch.
3. **“Test người dùng có bias không?”** — Có thể; 20 người, counterbalanced thứ tự nhưng vẫn sample nhỏ và attrition4.
4. **“Giả sử F fix extension trong hai ngày?”** — Rerun tests/perf/effort rồi đánh giá lại, không giữ kết luận vì tự ái.
5. **“Tại sao không KMP?”** — Chưa đo; KMP logic shared+native UI là third option hợp lý cần PoC, không được tự điền số.
6. **“Nếu N fail security trong production?”** — Hard gate áp như nhau; có bug phải xử lý, không viện cớ “native”.
7. **“Nắm chắc startup là framework cost?”** — Chưa; cần trace chia init, DB, SDK, image decode.
8. **“Có thể chọn F nếu đổi scope?”** — Có thể sau formal scope approval/rebenchmark, không tự hạ requirement.

## 35. Checklist trước khi bảo vệ một dự án thật

### 35.1. Requirements và prototype parity

- [ ] Cùng **functional contract, test backend, storage model, data seed, auth/session/security invariants**.
- [ ] Hai prototypes có **same product workflow/error states/permission expectations**, không một bên mock thiếu features.
- [ ] Ghi rõ các khác biệt UI được phép theo **native platform guidelines**.
- [ ] **No data loss/owner leak/idempotent retry** đã test bằng fault injection và actual evidence.
- [ ] iOS Share Extension/Android Sharesheet và background constraints được kiểm trên device.
- [ ] Native, Flutter, React Native, KMP được **định danh đúng kiến trúc**.

### 35.2. Benchmark

- [ ] Release/profile builds phù hợp, versioned/dependency-locked, no Debug-vs-Release comparison.
- [ ] Cùng thiết bị/OS/refresh rate/wifi/battery/thermal/locale/dataset.
- [ ] Chốt cold/warm/usable marker, **Android TTID/TTFD khác iOS launch**.
- [ ] Randomized or counterbalanced order, fixed repetitions và exclusions trước khi test.
- [ ] Lưu traces/raw samples và report **median, spread, tail uncertainty, practical impact**.
- [ ] Không cộng/so đơn vị **Android PSS vs iOS footprint** như thể cùng metric.
- [ ] Không lấy một battery percentage point delta làm chứng cứ power ưu thế.
- [ ] Có test scroll, interaction latency, memory, size, network, energy và offline durability.
- [ ] Không tuyên bố p95 production từ n=12.

### 35.3. User study và feedback

- [ ] Có participant recruitment/consent/anonymous IDs, rõ attrition.
- [ ] Counterbalance N/F order, cùng tasks/seed/data trên mỗi device.
- [ ] Báo **task completion/errors/time-on-task** và preference tách biệt.
- [ ] Accessibility có **real screen reader/device** trong phạm vi.
- [ ] Feedback được cluster theo issue/affected users; không coi số comment là bugs.
- [ ] Screenshot/quotes/telemetry có redaction và retention.
- [ ] Nêu confidence/sampling bias, không ngoại suy vô căn cứ.

### 35.4. Cost, risk và decision

- [ ] Cost model dùng cùng **person-days**, gồm integration, QA, release, maintenance.
- [ ] Có **ranges/sensitivity** và nguồn estimate/timesheet.
- [ ] Chốt weights/scoring **trước khi xem kết quả**, owner/reviewer độc lập khi khả thi.
- [ ] Hard gates **được áp trước weighted score**.
- [ ] Không thay đổi failure counts/blocked scope hoặc loại thiết bị bất lợi sau khi đo.
- [ ] ADR có **Context, Decision, Alternatives, Evidence, Risks, Unknowns, Revisit Triggers**.
- [ ] Mọi kết quả ghi build/run/OS/device/commit và phương pháp.
- [ ] No actual source = **SYNTHETIC/NOT_RUN**, không trình bày như đã đo.
- [ ] Có post-release telemetry/rollback/profiling plan cho kiến trúc được chọn.

## 36. Runbook khi đánh giá phát hiện một kết quả không hợp lệ

Một benchmark hay feedback result có thể **không sử dụng được** nếu thiết lập không công bằng, sample không tương đồng hoặc evidence bị thiếu. Không vá bảng số theo ý muốn; cần **đặt lại trạng thái đánh giá và đo lại đúng scope**.

### 36.1. Lỗi Debug vs Release

**Phát hiện:** Flutter Debug chậm hơn N Release. **Hành động:** đánh dấu **INCOMPARABLE**, build Flutter profile/release-like và native Release với instrumentation tương đương, log optimization flags, chạy lại paired trials. Giữ phiên đo lỗi làm lịch sử với note **invalid configuration**, không xóa để đạt đẹp.

### 36.2. Lỗi sample/device

**Phát hiện:** một candidate chạy trên điện thoại sạc ở phòng mát, candidate khác chạy với thermal throttle. **Hành động:** log thermal/network state, invalidating reason, fix apparatus, repeat both under matched conditions; thử thêm **thermal-stress test riêng** nếu đó là real user scenario.

### 36.3. Lỗi security

**Phát hiện:** USER-A note lộ trong USER-B sau account switch. **Hành động:** **NO-GO ngay cho candidate bị lỗi**; preserve synthetic logs, review session/owner controls ở client và server, fix, run fault injection, test local DB and UI. Không đưa screenshot note thật vào bản trình bày công khai.

### 36.4. Lỗi tích hợp native bridge

**Phát hiện:** F không import Share Extension. **Hành động:** inspect **signed App Groups entitlements, extension target, native bridge/plugin, shared container, owner writes, process restarts**; tạo test tái hiện sau khi đổi code. Không kết luận Flutter không thể hỗ trợ một tính năng mà chưa xác định nguyên nhân.

### 36.5. Lỗi thống kê

**Phát hiện:** báo “F nhanh hơn 20%” từ mean đã gỡ toàn outliers của F nhưng giữ N. **Hành động:** audit exclusions và raw traces, áp cùng pre-registered policy, phân tích sensitivity with/without invalidated runs, tăng sample, công bố uncertainty. Không sửa bài đánh giá để biện hộ kết luận cũ.

### 36.6. Lỗi diễn giải feedback

**Phát hiện:** một người gửi nhiều comments bị đếm là nhiều unique testers, hoặc 4 dropouts bị loại khỏi funnel. **Hành động:** phân biệt **recruited, completed both, submissions, unique reporter, issues**, kiểm consent/privacy và báo dropout bias.

### 36.7. Sau khi sửa phải tạo run mới

**BENCH-001 FAIL/INCOMPARABLE** có thể được thay bởi **BENCH-002 PASS** nếu source/conditions được cập nhật. Không ghi đè BENCH-001; report phải nêu **revision, why changed, new evidence, reviewer approval**. Một fix được merge mà chưa benchmark lại là **FIX_READY_FOR_VERIFY**, không PASS.

## 37. Tài liệu chính thức để mở rộng và kiểm chứng

**Ngày đối chiếu: 15/12/2026.** Developer docs và APIs cập nhật thường xuyên; khi chạy thí nghiệm thật hãy **pin versions của Gradle/AndroidX/Xcode/Flutter/Dart/React Native/Kotlin và tài liệu tương ứng**, không tự tin rằng mọi code snippet cũ compile nguyên vẹn trên các bản phát hành sau. Các tài liệu dưới đây giúp xác định phương pháp và giới hạn tool, **không chứa số liệu benchmark FieldNotes ở fixture**.

### 37.1. Android: đo và giải thích kết quả

- [Android — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): StartupTimingMetric, FrameTimingMetric, CompilationMode, StartupMode và iterations.
- [Android — App startup time](https://developer.android.com/topic/performance/issues/launch-time): TTID, TTFD, reportFullyDrawn, cold/warm/hot startup semantics.
- [Android — Benchmark your app](https://developer.android.com/topic/performance/benchmarking/overview): giới thiệu benchmarking/tooling cho Android.
- [Android — System tracing with Perfetto](https://developer.android.com/topic/performance/tracing): phân tích CPU scheduling, main thread/graphics/IO.
- [Android — Baseline Profiles](https://developer.android.com/topic/performance/baselineprofiles/overview): ảnh hưởng của precompilation/profile với runtime startup.
- [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc trì hoãn, constraints và retry, khác background always-on.
- [Android — Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing): accessibility service checks/real device context.

### 37.2. Apple: XCTest, Instruments và lifecycle

- [Apple — XCTest Performance Tests](https://developer.apple.com/documentation/xctest/performance-tests): XCTApplicationLaunchMetric, XCTHitchMetric, CPU, memory và signpost metrics.
- [Apple — XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric): launch timing options, first frame vs responsive semantics.
- [Apple — Testing and performance](https://developer.apple.com/documentation/technologyoverviews/testing-and-performance): Xcode, Instruments và workflow đo nhiều devices.
- [Apple — MetricKit](https://developer.apple.com/documentation/metrickit): aggregated field performance/diagnostics, không bảo đảm report tức thì.
- [Apple — Analyzing the performance of your shipping app](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app): launch, hitches, memory, battery data từ shipped app.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): iOS background scheduling, không bảo đảm periodic exact timing.
- [Apple — App Groups entitlement](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.application-groups): phạm vi chia container giữa app/extension.
- [Apple — Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/): iOS UI conventions/interaction, không quy định mọi app phải pixel-identical.

### 37.3. Flutter, React Native và KMP không đồng nhất

- [Flutter — Performance profiling](https://docs.flutter.dev/perf/ui-performance): DevTools Timeline, UI/raster rendering threads, profile mode và frame analysis.
- [Flutter — Profiling performance](https://docs.flutter.dev/perf): khái niệm performance/release-like benchmarks.
- [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels): gọi native API và triển khai plugin integrations.
- [Flutter — Accessibility](https://docs.flutter.dev/ui/accessibility-and-internationalization/accessibility): semantics, screen readers và layout scaling.
- [React Native — Performance](https://reactnative.dev/docs/performance): JS/UI threads, debug overhead và release performance profiling.
- [React Native — New Architecture](https://reactnative.dev/architecture/landing-page): Fabric/JSI/TurboModules và những cải tiến có điều kiện.
- [Kotlin Multiplatform — Overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html): lựa chọn chia business logic, native UI hoặc Compose Multiplatform UI.
- [KMP — Native UI + shared logic sample](https://kotlinlang.org/docs/multiplatform/multiplatform-upgrade-app.html): một ví dụ logic chia sẻ và UI native.
- [KMP — Share code across platforms](https://kotlinlang.org/docs/multiplatform/multiplatform-share-on-platforms.html): shared common source sets, expect/actual for platform API.

### 37.4. Không dùng bài benchmark bên ngoài thay phép đo app mình

Benchmarks trên GitHub/blog có thể khác **device, compiler, engine version, app complexity, sample, team skill, backend và optimization budget**. Dùng chúng để **đề xuất hypothesis** và kỹ thuật test; chỉ dùng **artifact/measurement của FieldNotes thật** để ra quyết định sản phẩm khi triển khai thực tế.

## 38. Mười lăm câu hỏi tự kiểm trước buổi bảo vệ

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** Có thể benchmark Native DB thật với Flutter mock memory không? | **Không**, thiếu functional parity. |
| **2.** Flutter Debug vs Native Release là công bằng? | **Không**, cần release/profile-like setup. |
| **3.** KMP bắt buộc chia UI Android+iOS không? | **Không**, có thể chia logic, giữ UI native. |
| **4.** n=12 startup trials đủ khẳng định p95 production? | **Không**, tail uncertainty cao. |
| **5.** A-mid median N/F trong fixture? | **630ms và 707,5ms**. |
| **6.** A-mid F median cao hơn N bao nhiêu? | **77,5ms ≈12,30% so N**. |
| **7.** A-low G05 startup threshold? | **≤1.100ms**, N980 PASS, F1180 FAIL. |
| **8.** A-low G06 frame misses? | **≤25/1.000**, N20 PASS, F32 FAIL. |
| **9.** Android PSS và iOS footprint có thể so MB trực tiếp? | **Không**, khác measurement semantics. |
| **10.** Two requests sau ACK lost nhất thiết tạo two notes? | **Không**, idempotency cho một logical effect. |
| **11.** F 18 PASS,1 FAIL,1 BLOCKED → executed? | **19/20=95%**, pass **18/19≈94,74%**. |
| **12.** Pilot recruited/completed? | **24 recruited,20 completed; attrition4**. |
| **13.** Effort F savings feature-only vs total? | **32,14% feature, khoảng4,95% total six months**. |
| **14.** Base weighted scores và effort-first? | **N85/F73**, effort-first **76/76**. |
| **15.** Khi F sửa P0 và đạt budgets, có phải giữ quyết định N mãi? | **Không**, rerun/review ADR với evidence mới. |

### 38.1. Tiêu chí một bài trình bày đạt chuẩn

Người đánh giá có thể **tái lập từng phép tính từ bảng**, hiểu tester count/sample và uncertainty, truy được **measurement artifact đúng device/build**, biết một vấn đề data integrity có ảnh hưởng quyết định hơn score trung bình, và đọc rõ **khi nào phải đảo lựa chọn**. Nếu thiếu những điều đó, chưa nên coi buổi bảo vệ là hoàn tất, dù slide được thiết kế đẹp.

## 39. Kết luận

**Bảo vệ kiến trúc native hay đa nền tảng không phải chứng minh một công nghệ luôn tốt hơn.** Đó là quá trình chứng minh **phương án được chọn phục vụ người dùng và ràng buộc dự án tốt hơn các phương án đang so**, dựa trên **functional parity, phép đo có kiểm soát, user feedback có cấu trúc, effort và risk**. Cần phân biệt Flutter, React Native, KMP shared logic và Compose Multiplatform, không gom mọi framework vào cùng một số hiệu năng.

Với FieldNotes tổng hợp, **N** đạt ngân sách A-low startup và frame timing, còn **F hiện vượt các ngân sách đó**; F cũng có một iOS Share Extension failure và một accessibility case blocked. Dù F có **feature implementation estimate 38 thay vì56 person-days**, lợi thế chi phí ở **six-month total chỉ 96 thay vì101** và estimate uncertainty lớn. User pilot cho tín hiệu N tốt hơn ở task Share Sheet (**18/20 so với15/20**) nhưng **20 người không cho phép khẳng định về toàn bộ thị trường**.

Do đó kết luận **tạm thời chọn Native N trong fixture hiện tại** là hợp lý theo hard gates và scorecard, **không phải khuyến nghị universal**. Nếu F giải quyết native bridge, đạt A-low budgets, VoiceOver/owner-state tests và có cost advantage rõ hơn, hội đồng có thể xem lại. **KMP hoặc React Native** chỉ được xếp hạng sau khi có PoC và phép đo tương đương.

Bài học quan trọng nhất là **không đổi dữ liệu hay threshold để bảo vệ lựa chọn cũ**. Hãy chốt bài toán trước, đo cùng điều kiện, công khai giới hạn mẫu, tách hard gates khỏi điểm tổng, giữ lịch sử FAIL/BLOCKED và viết ADR có điều kiện đảo quyết định. **Khi bằng chứng mới xuất hiện, kiến trúc được phép thay đổi — tính đúng của dữ liệu và sự tin cậy của người dùng thì không.**





