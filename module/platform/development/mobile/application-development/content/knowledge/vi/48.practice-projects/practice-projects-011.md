# Đo và cải thiện startup, bộ nhớ, pin và độ mượt giao diện

Một ứng dụng mở ra nhanh nhưng đứng hình khi người dùng cuộn vẫn gây khó chịu.
Một bản sửa giảm bộ nhớ bằng cách giải mã lại ảnh liên tục có thể làm pin hao hơn.
Dự án này đặt bốn mặt đó vào cùng một vòng làm việc: đo hành trình thật, tìm nguyên nhân trong trace, thay đổi có mục tiêu rồi xác nhận cả hiệu năng lẫn tính đúng.

Bài thuộc chương **Dự án thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**.
Phạm vi là thiết kế, kiểm thử và phát hành ứng dụng di động trên Android và iOS, với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền.
Người học làm việc trên một ứng dụng đã có chức năng, không xây bảng xếp hạng framework.
Nếu ứng dụng dùng đa nền tảng, vẫn phải nhìn tới thread, tài nguyên và công cụ gốc của từng hệ điều hành.

Tất cả thiết bị mã hóa, số đo, ngân sách và log thực nghiệm bên dưới là **dữ liệu học tập tổng hợp**.
Chúng không phải kết quả chạy trong repository, không phải cam kết của Android hay Apple.
Các đoạn Kotlin, Swift và cấu hình là khung tích hợp; cần điều chỉnh theo SDK, thư viện và deployment target đã chốt.
Không có ghi chú đặc biệt bổ sung cho đề bài này.

## 1. Kết quả cần tạo ra

Khi hoàn tất dự án, nhóm phải trình bày được một chuỗi bằng chứng:

1. Người dùng gặp chậm ở hành trình nào.
2. Điều kiện đo và điểm kết thúc hành trình là gì.
3. Baseline có phân bố ra sao, trên thiết bị nào.
4. Trace cho thấy thread hoặc tài nguyên nào chặn tiến độ.
5. Giả thuyết nào đã được kiểm bằng một thay đổi cụ thể.
6. Thay đổi đem lại lợi ích bao nhiêu, với giới hạn mẫu nào.
7. Chức năng offline, phiên đăng nhập và dữ liệu đã lưu có còn đúng.
8. Bản phát hành sau sẽ phát hiện hồi quy bằng cách nào.

Một screenshot có con số thấp hơn chưa đủ cho chuỗi bằng chứng này.
Bản nộp cần giữ cả lần thử thất bại, quyết định bỏ phương án và dữ liệu thô phù hợp.

### 1.1. Điều kiện đầu vào

Ứng dụng mẫu tên **TrailShelf**, quản lý phiếu kiểm tra và ảnh tại hiện trường.
Android dùng Kotlin với Compose; iOS dùng Swift với SwiftUI.
Hai bản có cùng hành trình nghiệp vụ nhưng không cần chia sẻ lớp UI.
Backend thử nghiệm cung cấp dữ liệu cố định và một chế độ lỗi có thể điều khiển.

Ứng dụng đã có:

- Danh sách phiếu đọc từ local storage.
- Chi tiết phiếu và thư viện ảnh.
- Tạo bản nháp khi mất mạng.
- Hàng đợi đồng bộ có khả năng tiếp tục sau khi ứng dụng mở lại.
- Tìm kiếm và lọc trạng thái.
- Tài khoản thử A và B có dữ liệu tách biệt.

Dự án không yêu cầu thiết kế lại schema hay viết migration nhiều phiên bản.
Local database ở đây là một nguồn tải thực tế cần đo.
Việc thay schema, nếu phát sinh từ một tối ưu query, phải đi theo quy trình dữ liệu của sản phẩm.

### 1.2. Những gì phải được giữ đúng

| Mã | Bất biến nghiệp vụ |
|---|---|
| C1 | Phiếu đã báo lưu thành công vẫn còn sau process death |
| C2 | Tài khoản B không nhìn thấy cache hoặc ảnh riêng của A |
| C3 | Mở offline hiển thị local content cùng trạng thái cũ rõ ràng |
| C4 | Tối ưu thumbnail không ghi đè file ảnh gốc |
| C5 | Retry đồng bộ không tạo thêm một phiếu logic |
| C6 | Hủy màn hình không hủy nhầm upload đã nhận trách nhiệm bền vững |
| C7 | Trợ năng, cỡ chữ lớn và thao tác chính vẫn sử dụng được |
| C8 | Hoãn khởi tạo không làm mất lỗi, consent hoặc quyền truy cập bắt buộc |

Các bất biến là điều kiện dừng phát hành.
Giảm thời gian mở ứng dụng không bù được việc làm mất một bản nháp offline.

## 2. Fixture và hành trình phải đo

### 2.1. Bộ dữ liệu cố định

| Fixture | Phiếu | Ảnh gốc | Mục đích |
|---|---:|---:|---|
| D0 | 0 | 0 | Empty state, tài khoản mới |
| D1 | 200 | 600 | Phiên làm việc thông thường |
| D2 | 12.000 | 18.000 | Local dataset lớn, phân trang |
| D3 | 12.000 | 18.000 | Như D2, thêm 120 mutation chờ gửi |
| D4 | 200 | 600 | Có 12 file ảnh thiếu và 3 file hỏng |

Dữ liệu được tạo tổng hợp trước vùng đo.
Không seed 18.000 ảnh trong cửa sổ đang tính thời gian startup.
Mỗi fixture có revision và checksum; tên D2 không đủ nếu nội dung đã thay đổi.
Tệp ảnh gốc có nhiều kích thước, gồm ảnh 4.032 × 3.024 pixel.
Thumbnail trong danh sách chỉ cần kích thước phù hợp ô hiển thị.

### 2.2. Hành trình J1–J6

| Mã | Bắt đầu | Kết thúc quan sát được | Tải chính |
|---|---|---|---|
| J1 | Yêu cầu mở ứng dụng | Danh sách local đầu tiên dùng được | Startup |
| J2 | Cuộn theo script 30 giây | Script dừng tại hàng đã định | Rendering, ảnh |
| J3 | Mở rồi đóng chi tiết 20 lần | Trở lại list, chờ ổn định 30 giây | Ownership, cache |
| J4 | Tạo 10 phiếu offline | 10 phiếu đã commit local | CPU, storage |
| J5 | Cho phép đồng bộ D3 | 120 mutation đã được xác nhận hoặc có lỗi rõ | Network, nền |
| J6 | Đưa app về nền 10 phút | Mở lại và kiểm trạng thái | Lifecycle, pin |

J1 có hai nhánh độc lập: tài khoản đã đăng nhập offline và tài khoản cần xác thực lại.
Không trộn thời gian chờ người dùng nhập mật khẩu vào startup local.
J5 có nhánh thành công, mạng chập chờn và server giới hạn tốc độ.
Kết thúc của nhánh lỗi là trạng thái chờ retry đúng, không phải ép mọi request thành công.

### 2.3. Định nghĩa “dùng được” của J1

Trong fixture D2, điều kiện ready gồm:

- Account scope đã xác định.
- Trang đầu có 30 phiếu hoặc empty/error state hợp lệ.
- Hàng đầu và nút tạo phiếu đã xuất hiện trên màn hình.
- Thao tác mở chi tiết hoặc tạo phiếu có thể nhận input.
- Trạng thái offline được thể hiện khi mạng tắt.

Không đợi tải toàn bộ 12.000 phiếu.
Không đợi đồng bộ tất cả ảnh.
Không báo ready ngay khi splash screen biến mất.
Nếu trang đầu thất bại, một error state có thể phản hồi là kết quả riêng, không được gộp thành startup thành công.

## 3. Ngân sách hiệu năng của dự án

Các ngưỡng sau do nhóm sản phẩm giả định đặt cho bài tập.
Chúng cần được thay bằng yêu cầu thật khi triển khai dự án khác.
Đơn vị MiB dùng 1.048.576 byte; ms là millisecond; J là joule.

### 3.1. Thiết bị mục tiêu

| Mã | Vai trò | Màn hình trong lane chính | Ghi chú |
|---|---|---|---|
| A-L | Android cấu hình thấp được hỗ trợ | 60 Hz | Thiết bị vật lý, D2 |
| A-M | Android trung cấp | 60 Hz | Lane lặp thường xuyên |
| A-H | Android có ODPM phù hợp | Ghi giá trị thực | Lane năng lượng riêng |
| I-L | iPhone đời thấp nhất nhóm hỗ trợ | Ghi giá trị thực | D2, bản OS đã pin |
| I-H | iPhone hỗ trợ refresh cao | Ghi giá trị thực | Kiểm hitch dưới tải |

Hồ sơ chạy thật phải ghi model, SoC, RAM, OS build và dung lượng trống.
Mã A-L chỉ là vai trò, không thay được model thiết bị.
Không lấy simulator làm bằng chứng pin hay bộ nhớ đại diện cho iPhone.

### 3.2. Gate theo lane

| Gate | Hành trình | Ngân sách học tập |
|---|---|---|
| S1 | J1, A-L, cold process, D2 offline | Median ready ≤ 1.200 ms |
| S2 | J1, I-L, terminated app, D2 offline | Median ready ≤ 1.100 ms |
| S3 | J1 ở mỗi lane | Không lùi median quá 5% so baseline được duyệt |
| M1 | J3, A-L | Peak PSS ≤ 230 MiB trong fixture này |
| M2 | J3, I-L | Peak physical footprint ≤ 210 MiB trong fixture này |
| M3 | J3, từng platform | Không có tăng trưởng owner bị giữ qua mỗi vòng |
| F1 | J2, A-L 60 Hz | Deadline misses ≤ 20 trên 1.000 frame được xét |
| F2 | J2, I-H | Hitch time ratio ≤ 5 ms/s theo metric đã chọn |
| E1 | Workload W20 trên A-H | Năng lượng device đã hiệu chỉnh idle ≤ 150 J |
| E2 | Workload W20 trên I-H | Power impact cùng model không tăng quá 5% |
| C0 | J1–J6 | C1–C8 đều đạt |

M1 và M2 là hai gate riêng vì PSS và physical footprint có semantics khác.
Không kết luận Android tốn hơn iOS chỉ bằng cách so 230 với 210.
F1 và F2 cũng không thể quy đổi trực tiếp thành một điểm “mượt” chung.
E2 dùng đúng metric được công cụ hỗ trợ, không giả nó là số joule của E1.

### 3.3. Median và tail có vai trò khác nhau

Median mô tả trung tâm của các lần chạy hợp lệ.
Một người dùng bị chậm thường xuyên ở tail vẫn có trải nghiệm kém dù median đẹp.
Lane học tập dùng 20 lần startup hợp lệ cho mỗi revision và thiết bị.
Mẫu này phù hợp tìm thay đổi lớn và đọc trace; chưa đủ khẳng định p95 production ổn định.
Báo thêm min, max, các lần vượt ngân sách và toàn bộ raw values.
Khi quyết định liên quan tail, tăng mẫu, giữ điều kiện và nêu cách tính quantile.

## 4. Hợp đồng phép đo

### 4.1. Manifest cho một run

```yaml
run_id: TS-A-L-J1-R0-B03
app_revision: R0
source_commit: recorded-by-learner
platform: Android
os_build: recorded-by-learner
device_model: recorded-by-learner
journey: J1
fixture: D2-r1
fixture_checksum: recorded-by-learner
network: offline
process_state: cold
storage_cache_policy: preserve-between-iterations
compilation_mode: fixed-and-recorded
build_variant: benchmark-release-like
refresh_rate_hz: 60
brightness_policy: fixed-manual
battery_state: recorded-by-learner
thermal_state_before: recorded-by-learner
instrumentation: macrobenchmark-system-trace
validity: pending
```

Đây là schema báo cáo, không phải kết quả đã chạy.
Run ID phải dẫn tới kết quả, trace và lý do loại nếu run không hợp lệ.
Không dùng một JSON của R0 kèm trace của R1 vì tên file trông giống nhau.

### 4.2. Những biến cần kiểm soát

- Cùng binary và cùng release configuration trong một revision.
- Cùng fixture, account và trạng thái hàng đợi.
- Cùng trạng thái mạng hoặc cùng mạng giả lập.
- Cùng chính sách disk cache và image cache đã công bố.
- Cùng compilation mode cho Android trong phép so chính.
- Cùng refresh policy; ghi refresh thực tế nếu hệ thống thay đổi.
- Cùng độ sáng thủ công trong lane năng lượng.
- Không có cuộc gọi, update OS hay tải lớn ngoài dự án.
- Thiết bị quay về dải nhiệt đã đăng ký trước block tiếp theo.
- Dung lượng trống đủ và tương đương giữa hai revision.

Không thể kiểm soát hoàn toàn scheduler của hệ điều hành.
Vì vậy cần lặp nhiều block, đổi thứ tự R0/R1 và giữ trace khi có nhiễu.
Nếu chỉ chạy R0 khi máy mát rồi R1 khi máy nóng, kết luận dễ bị đảo.

### 4.3. Ba loại “cold” cần tách

**Cold process** nghĩa là process ứng dụng chưa tồn tại khi bắt đầu.
Điều đó không bảo đảm page cache của OS hoặc cache trên storage đều trống.
**Fresh install** thêm chi phí tạo dữ liệu ban đầu, permission hoặc onboarding.
**Cold image cache** là chính sách riêng về thumbnail đã có trên disk hoặc RAM.

Trong bài này, J1 chính dùng cold process với D2 đã seed và disk cache được giữ theo policy.
Fresh install và lần chạy sau update được ghi thành scenario khác.
Không uninstall mỗi iteration rồi gọi đó là cùng bài đo với người dùng quay lại app.

### 4.4. Chính sách run lỗi

Run bị cuộc gọi chen vào được gắn INVALID_INTERRUPTED nếu có evidence.
Run crash do chính ứng dụng là một thất bại sản phẩm, không bị xóa khỏi báo cáo.
Run chậm nhưng không có lỗi điều kiện vẫn là dữ liệu hợp lệ.
Chính sách loại được viết trước khi nhìn kết quả R1.
Nếu cần đổi policy, tính lại cả R0 lẫn R1 và lưu báo cáo trước đó.

## 5. Bản đồ công cụ và giới hạn

| Câu hỏi | Android | iOS |
|---|---|---|
| Startup và hành trình lặp | Macrobenchmark, UI Automator | XCTest UI performance |
| Thread nào cản tiến độ | System trace, Perfetto, CPU profiler | Instruments Time Profiler, signpost |
| Object nào bị giữ | Heap dump, allocation recording | Memory Graph, Allocations, Leaks |
| Frame nào trễ | FrameTimingMetric, frame timeline | Animation Hitches, SwiftUI instrument |
| Tải năng lượng nằm đâu | ODPM khi thiết bị hỗ trợ | Power Profiler khi OS hỗ trợ |
| Bản phát hành ngoài lab | Android vitals, telemetry đã thiết kế | Organizer, MetricKit |

Macrobenchmark đo use case lớn, cung cấp kết quả và trace; target nên gần bản release, không debuggable, có cấu hình profileable thích hợp.
Tách lane timing khỏi lane debug heap để tránh đem overhead chẩn đoán sang kết luận phát hành. [Android — Write a Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview).

System trace giúp nhìn scheduling, thread và hoạt động hệ thống theo thời gian.
Khi cần hàm nào tiêu CPU, kết hợp CPU profiler phù hợp; một dải thread “đang chạy” chưa tự cho biết thuật toán bên trong. [Android — Overview of system tracing](https://developer.android.com/topic/performance/tracing).

### 5.1. Mức độ instrumentation

Dùng ba lane riêng:

1. **Timing:** release-like, marker nhẹ, chạy lặp để so số liệu.
2. **Diagnosis:** trace chi tiết, allocation hoặc heap, chấp nhận overhead đã ghi.
3. **Correctness:** failure injection, offline, process death và assertions.

Một lần heap dump có thể làm trạng thái process thay đổi.
Không đặt dump giữa J2 rồi dùng chính run đó để tuyên bố FPS release.
Ngược lại, timing ít overhead không thay thế được đường giữ object trong heap graph.

### 5.2. Nếu công cụ không có dữ liệu

Ghi UNSUPPORTED cùng model, OS, tool version và metric bị thiếu.
Chuyển sang lane thay thế có semantics công bố rõ.
Không điền 0 vào cột năng lượng khi thiết bị không có power rails.
Không tự suy memory peak từ chênh lệch trước/sau nếu công cụ chỉ báo delta.
Một limitation minh bạch tốt hơn một số đo giả chính xác.

## 6. Startup: đo từ yêu cầu mở đến thao tác đầu tiên

### 6.1. Tách các điểm thời gian

```text
t0  hệ thống nhận yêu cầu mở
t1  process và runtime sẵn sàng chạy mã app
t2  cửa sổ đầu tiên được vẽ
t3  trang dữ liệu local đầu tiên sẵn sàng
t4  UI đã hiển thị trang đó và nhận thao tác chính
```

Khoảng t0→t2 và t0→t4 trả lời hai câu hỏi khác nhau.
Đẩy một phần việc từ trước t2 sang sau t2 có thể giảm thời gian nhìn thấy màn hình đầu nhưng không giảm thời gian dùng được.
Cần đọc cả hai, đồng thời giữ định nghĩa ready ở mục 2.3.

Android phân biệt TTID cho frame đầu và TTFD cho trạng thái dùng được do ứng dụng báo qua cơ chế fully drawn.
Gắn mốc báo vào nội dung cần thiết của hành trình, tránh báo khi chỉ có placeholder. [Android — App startup time](https://developer.android.com/topic/performance/issues/launch-time).

### 6.2. Readiness là state, không phải timeout

```kotlin
sealed interface InitialPage {
    data object Loading : InitialPage
    data class Content(val rows: List<RowUi>) : InitialPage
    data object Empty : InitialPage
    data class Error(val code: String) : InitialPage
}

data class LaunchUiState(
    val accountResolved: Boolean,
    val page: InitialPage,
    val primaryActionEnabled: Boolean
) {
    val successfulReady: Boolean
        get() = accountResolved &&
            primaryActionEnabled &&
            (page is InitialPage.Content ||
             page is InitialPage.Empty)
}
```

Không dùng delay 500 ms rồi báo ready.
Máy nhanh sẽ bị chờ thừa; máy chậm có thể báo quá sớm.
Trạng thái Error được theo dõi riêng để tỷ lệ launch lỗi không biến mất khỏi báo cáo.
State phải đến từ repository đã áp account scope, không lấy danh sách cache của phiên trước để làm đẹp chỉ số.

### 6.3. Gắn fully drawn trong Compose

Khung minh họa sử dụng integration của Activity Compose:

```kotlin
@Composable
fun InitialRoute(state: LaunchUiState) {
    ReportDrawnWhen {
        state.successfulReady
    }

    when (val page = state.page) {
        InitialPage.Loading -> LoadingScreen()
        InitialPage.Empty -> EmptyScreen()
        is InitialPage.Content -> TicketList(page.rows)
        is InitialPage.Error -> ErrorScreen(page.code)
    }
}
```

Repository sẵn sàng chưa chắc UI đã sẵn sàng.
Kiểm marker trên trace cùng screenshot hoặc assertion của UI harness.
Nếu trang đầu chứa hình ảnh bắt buộc để sử dụng, readiness phải phản ánh cả điều kiện đó.
Trong TrailShelf, ảnh trong list là bổ sung nên placeholder có kích thước ổn định được chấp nhận.
Điều kiện này là quyết định sản phẩm, phải ghi trước thí nghiệm.

### 6.4. Macrobenchmark cho J1

Ví dụ rút gọn, bỏ imports và cấu hình module:

```kotlin
@RunWith(AndroidJUnit4::class)
class LaunchBenchmark {
    @get:Rule
    val benchmark = MacrobenchmarkRule()

    @Test
    fun localListColdProcess() {
        benchmark.measureRepeated(
            packageName = "com.example.trailshelf",
            metrics = listOf(StartupTimingMetric()),
            compilationMode = CompilationMode.Partial(),
            startupMode = StartupMode.COLD,
            iterations = 20,
            setupBlock = {
                pressHome()
            }
        ) {
            startActivityAndWait()
            val ready = device.wait(
                Until.hasObject(
                    By.res("com.example.trailshelf", "initial_ready")
                ),
                10_000
            )
            check(ready) { "J1 did not reach ready state" }
        }
    }
}
```

`initial_ready` là node semantic/test hook mà dự án phải cung cấp đúng cách cho UI Automator.
Test hook không được bỏ qua đường mở database hoặc dùng data mock khác bản release.
Timeout 10 giây là giới hạn harness để phát hiện lỗi, không phải ngưỡng startup đạt.
Không bỏ cảnh báo cấu hình của benchmark để tiếp tục lấy con số.
Pin AndroidX Benchmark và ghi rõ hiệu lực Baseline Profile trong mode đã chọn.

Macrobenchmark có StartupTimingMetric, FrameTimingMetric và các metric khác với output phụ thuộc platform, API và cấu hình.
Đọc tên trường cùng đơn vị trong JSON thật thay vì giả mọi thiết bị đều xuất cùng bộ cột. [Android — Capture Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics).

### 6.5. XCTest cho launch và ready

Launch metric gốc và hành trình local ready nên được báo thành hai phép đo.
Khung UI test sau đo hành trình tới ready bằng clock của XCTest:

```swift
final class TrailShelfStartupTests: XCTestCase {
    func testLocalReadyJourney() {
        let app = XCUIApplication()
        app.launchArguments = [
            "--fixture", "D2-r1",
            "--network", "offline"
        ]
        let options = XCTMeasureOptions()
        options.iterationCount = 20

        measure(
            metrics: [XCTClockMetric()],
            options: options
        ) {
            app.terminate()
            app.launch()
            let ready = app.otherElements["initial_ready"]
            XCTAssertTrue(
                ready.waitForExistence(timeout: 10)
            )
        }
    }
}
```

Đoạn trên bao gồm thao tác terminate trong block; vì vậy không được đổi tên kết quả thành launch-only.
Nếu cần start/stop measurement thủ công, áp dụng API measurement của XCTest phiên bản đang pin và ghi boundary đã dùng.
Một test riêng có thể đo `XCTApplicationLaunchMetric(waitUntilResponsive: true)`.
Metric này có semantics first frame, extended launch tasks hoặc responsive theo initializer; không đồng nhất tự động với ready nghiệp vụ của TrailShelf. [Apple — XCTApplicationLaunchMetric](https://developer.apple.com/documentation/xctest/xctapplicationlaunchmetric).

### 6.6. Marker dùng để nối bằng chứng

```text
TS.Launch.AccountResolved
TS.Launch.OpenLocalStore
TS.Launch.FetchFirstPage
TS.Launch.MapRows
TS.Launch.FirstPageCommitted
TS.Launch.ReadyVisible
```

Tên marker ổn định giữa R0 và R1.
Không nhúng title phiếu, email hay file path vào marker.
Đối với việc bất đồng bộ, dùng interval ID phù hợp hoặc async tracing API; không mở một synchronous section trên thread này rồi đóng trên thread khác.
Chỉ giữ marker đủ để giải thích câu hỏi, tránh log từng item trong list 12.000 hàng.

## 7. Đọc trace startup và tạo giả thuyết

### 7.1. Trace tổng hợp R0

Bảng dưới là timeline đơn giản hóa của một lần J1 trên A-L.
Khoảng thời gian là wall time tính từ t0, không phải tổng CPU của mọi thread.

| Khoảng ms | Hoạt động quan sát | Thread | Nhận định ban đầu |
|---|---|---|---|
| 0–150 | Process/runtime/framework | Hệ thống | Phần nền của launch |
| 150–350 | Tạo dependency graph, SDK không cần cho list | Main | Có thể giảm critical path |
| 350–630 | Đọc và map toàn bộ phiếu | Main | Nghi query phạm vi quá rộng |
| 630–830 | Giải mã ảnh gốc cho thumbnail | Main | Nghi decode sai kích thước |
| 830–1.010 | Composition/layout/frame đầu | Main/render | Cần tách tải UI và decode |
| 1.010–1.410 | Filter lại, thay state, dựng list | Main | Ready muộn hơn first frame |

Không cộng các duration từ thread khác nếu chúng chạy đồng thời.
Một trace cần xem cả những khoảng main thread không chạy: bị block, chờ I/O hay chỉ chưa được scheduler cấp CPU.
Nhìn slice dài chỉ cho vị trí vấn đề, chưa chứng minh nguyên nhân.

### 7.2. Phiếu giả thuyết H-S1

```text
Observation:
  FetchFirstPage trả 12.000 row trước khi dựng trang đầu.
Hypothesis:
  Query và mapping toàn bộ dataset kéo dài critical path.
Change:
  Chỉ fetch 30 row đầu và các field cần cho list.
Predicted effect:
  FetchFirstPage và MapRows ngắn hơn trên D2.
Expected non-effect:
  D0 gần như không đổi; process initialization không đổi.
Correctness guard:
  Sort/order/filter và mở detail vẫn đúng.
Disproof:
  Nếu query nhỏ hơn nhưng ready không giảm,
  tìm dependency khác đang chặn t4.
```

Phần “dự đoán không đổi” giúp chống câu chuyện giải thích mọi kết quả sau khi đã đo.
Nếu R1 giảm cả một đoạn hệ thống không liên quan một cách bất thường, cần kiểm tra điều kiện đo.

### 7.3. Thay đổi S1: trang dữ liệu đầu

Mẫu query minh họa:

```sql
SELECT id, title, status, updated_at, thumbnail_key
FROM tickets
WHERE account_id = :account
  AND deleted_at IS NULL
ORDER BY updated_at DESC, id DESC
LIMIT :page_size;
```

Tie-breaker `id` giữ thứ tự xác định khi nhiều phiếu có cùng timestamp.
Kiểm query plan trên fixture D2 và đo thời gian query thực tế.
Không thêm index theo cảm giác mà chưa kiểm chi phí write và storage.
Không đưa full body, metadata JSON lớn hoặc ảnh binary vào projection của list khi UI không sử dụng.
Cơ chế phân trang phải giữ filter và account scope qua các page.

### 7.4. Thay đổi S2: dependency đúng thời điểm

Phân loại mỗi initializer:

| Nhóm | Ví dụ ở TrailShelf | Thời điểm hợp lý |
|---|---|---|
| Bắt buộc trước đọc dữ liệu | Account scope, key cần mở store | Trước query đầu |
| Bắt buộc trước chức năng riêng | Camera adapter, export engine | Khi vào chức năng |
| Có thể hoãn | Bộ phân tích không cần cho trang đầu | Sau ready hoặc theo lifecycle |
| Cần policy riêng | Consent, cấu hình an toàn | Theo hợp đồng sản phẩm |

Không đưa mọi initializer vào background cùng lúc.
Một pool bị bão hòa CPU hoặc storage vẫn có thể làm main thread chậm hơn.
Hoãn SDK cần có owner, trạng thái lỗi và thứ tự dependency rõ.
Nếu tính năng mở ngay sau startup cần SDK, đo cả lần chạm đầu tiên sau khi hoãn.

### 7.5. Giới hạn song song

```kotlin
class StartupRepository(
    private val store: TicketStore,
    private val mapper: RowMapper,
    private val io: CoroutineDispatcher,
    private val cpu: CoroutineDispatcher
) {
    suspend fun loadFirstPage(account: AccountId): List<RowUi> {
        val rows = withContext(io) {
            store.firstPage(account, pageSize = 30)
        }
        return withContext(cpu) {
            rows.map(mapper::toRow)
        }
    }
}
```

Dispatcher được inject để kiểm thử và kiểm soát policy trong app thật.
Mã trên không làm I/O trở nên miễn phí; nó giải phóng main thread khỏi công việc blocking.
Đo xem bottleneck còn là storage, mapping hay render.
Không dùng một coroutine cho mỗi row trong 12.000 row để tạo cảm giác “song song hơn”.

### 7.6. Baseline Profile là thí nghiệm riêng

Sau khi giảm công việc không cần thiết, có thể tạo profile cho đường startup và hành trình trọng yếu.
So R1 không profile với R1 có profile trong lane riêng, giữ source và fixture như nhau.
Không gộp cải tiến thuật toán, thay compiler, thay profile rồi quy mọi lợi ích cho một nguyên nhân.
Baseline Profiles giúp ART tối ưu các đường code được mô tả; chúng không sửa query sai phạm vi hoặc ảnh decode quá lớn. [Android — Baseline Profiles overview](https://developer.android.com/topic/performance/baselineprofiles/overview).

### 7.7. iOS: không chuyển việc sang MainActor bằng thói quen

Giữ cập nhật UI trên actor thích hợp và đưa parsing/processing nặng tới lớp có isolation được thiết kế rõ.
Một hàm `async` vẫn có thể làm CPU work trên executor hiện tại; chỉ thêm từ khóa đó không chứng minh đã rời main thread.
Dùng Instruments kiểm tra stack của đoạn xử lý thay vì suy từ tên hàm.
Trong Swift phiên bản đang pin, kiểm actor annotations, concurrency mode và warnings của code tích hợp.

### 7.8. Khi startup nhanh hơn nhưng thao tác đầu chậm hơn

Giả sử S2 giảm ready 180 ms nhưng lần mở camera đầu tiên chậm thêm 900 ms.
Đó là chi phí đã chuyển sang J-camera, cần được báo.
Có thể prewarm có giới hạn sau ready khi người dùng đang đọc list, nếu trace cho thấy không ảnh hưởng cuộn và năng lượng.
Không prewarm liên tục mọi feature để lấy lại đúng tải ban đầu.
Chọn chính sách dựa trên tần suất sử dụng và ngân sách của hành trình mới.

## 8. Bộ nhớ: đo đường đi, đỉnh và phần còn bị giữ

### 8.1. Ba câu hỏi khác nhau

**Baseline** là mức tại một trạng thái ổn định đã định, ví dụ list D2 sau 30 giây không tương tác.
**Peak** là mức cao nhất quan sát trong cửa sổ hành trình, bị giới hạn bởi tần suất lấy mẫu.
**Post-journey plateau** là mức sau khi trở về cùng màn hình và chờ cùng khoảng ổn định.

Đỉnh cao có thể gây kết thúc process dù plateau thấp.
Plateau tăng theo mỗi lần mở màn hình có thể báo owner không được giải phóng.
Allocation rate cao có thể tạo tải GC hoặc allocator dù tổng bộ nhớ cuối cùng không đổi nhiều.
Báo cả hình dạng timeline, không chỉ một con số cuối.

### 8.2. Đơn vị và phạm vi

| Đại lượng | Câu hỏi có thể trả lời | Giới hạn |
|---|---|---|
| Java/Kotlin heap | Managed object nào đang sống | Không gồm toàn bộ native/graphics |
| Native allocations | Buffer hoặc thư viện native dùng gì | Cần công cụ và symbol phù hợp |
| Android PSS | Phân bổ RAM vật lý có chia sẻ của process | Không bằng heap size |
| iOS physical footprint | Gánh bộ nhớ theo accounting của iOS | Không đổi trực tiếp sang PSS |
| Texture/graphics resource | Hình ảnh đang giữ gì phía render | Có thể không hiện như object heap lớn |
| Allocation count/rate | Có đang tạo object quá thường xuyên | Không tự chứng minh leak |

Mọi biểu đồ phải có tên metric, đơn vị, sampling và tool.
“Memory = 180” không đủ để đối chiếu.
Khi chuyển từ profiler này sang profiler khác, mở series mới thay vì nối hai đoạn như cùng nguồn.

### 8.3. Kịch bản J3 chuẩn

```text
1. Khôi phục fixture D2-r1 và vào list.
2. Chờ 30 giây, ghi baseline B0.
3. Mở ticket-042, đợi ảnh detail hiển thị.
4. Cuộn gallery tới ảnh thứ 12.
5. Quay về list.
6. Lặp bước 3–5 đủ 20 vòng.
7. Chờ 30 giây, ghi plateau B20.
8. Ghi peak của toàn cửa sổ và số owner còn sống.
9. Trong lane chẩn đoán riêng, lấy heap/graph cần thiết.
```

Không đổi sang 20 phiếu khác nhau giữa R0 và R1 nếu mục tiêu là đo vòng đời cùng một màn hình.
Một scenario bổ sung có thể mở 20 phiếu khác nhau để đánh giá cache key và eviction.
Hai scenario có kỳ vọng cache khác nhau, cần hai tên run khác nhau.

### 8.4. Fixture timeline về memory

Các số là MiB trong cùng metric trên A-L, không dùng cho iOS.

| Điểm | R0 PSS | R1 PSS | Ghi chú |
|---|---:|---:|---|
| B0 | 92 | 90 | List đã ổn định |
| Sau vòng 1 | 116 | 112 | Cache đầu tiên đã tạo |
| Sau vòng 5 | 160 | 115 | R1 gần plateau |
| Sau vòng 10 | 215 | 114 | R0 tiếp tục tăng |
| Sau vòng 20 và chờ | 325 | 116 | Cùng màn hình list |
| Peak trong J3 | 402 | 198 | Bao gồm lúc xem ảnh |

R0 tăng 233 MiB từ B0 tới B20; R1 tăng 26 MiB.
Chênh lệch cuối không tự chứng minh R1 hoàn toàn hết leak.
Cần xem cache có giới hạn, owner màn detail còn bị giữ hay không và kết quả sau nhiều block mới.
Peak 198 MiB của R1 đạt M1 trong fixture này; R0 402 MiB không đạt.

### 8.5. Heap dump để tìm đường giữ

Trong lane Android chẩn đoán, chụp tại cùng checkpoint và tìm:

- Số instance màn hình đã đóng.
- Callback/listener giữ Activity hoặc context không còn dùng.
- Job hoặc collector có scope sống lâu hơn owner.
- Cache giữ bitmap không có giới hạn.
- Buffer trung gian của decode hoặc upload.

Heap dump có overhead và có thể làm Java memory tạm tăng trong lúc thu thập.
Giữ bản dump phục vụ phân tích object, đồng thời dùng run timing riêng cho kết luận tốc độ. [Android — Capture a heap dump](https://developer.android.com/studio/profile/capture-heap-dump).

Một đường giữ tổng hợp của R0:

```text
Application singleton
  → ImageEventBus
    → listeners[detail-17]
      → DetailController
        → GalleryState
          → decodedOriginals[12]
```

Câu hỏi sửa là: listener nào đáng lẽ phải được gỡ, khi nào, ai sở hữu token đăng ký?
Chỉ gọi GC không xóa được một chuỗi reference còn hợp lệ theo runtime.
Thay singleton bằng weak reference khắp nơi cũng có thể làm callback mất bất ngờ.
Sửa ownership tại điểm đăng ký và giải phóng đúng lifecycle.

## 9. Ảnh: dung lượng file khác dung lượng đã giải mã

### 9.1. Ước lượng trước khi mở profiler

Với một buffer RGBA 8 bit mỗi kênh và chưa tính overhead:

```text
4.032 × 3.024 × 4 = 48.771.072 byte
48.771.072 / 1.048.576 ≈ 46,51 MiB
12 buffer như vậy ≈ 558,14 MiB
```

Đây là mô hình buffer đơn giản, không phải số RAM thực mà mọi decoder luôn dùng.
Pixel format, stride, bitmap storage, bản sao trung gian và texture có thể làm kết quả khác.
Nhưng ước lượng cho thấy file JPEG vài MiB không có nghĩa decode chỉ tốn vài MiB.
Trước khi cache 12 ảnh gốc để vẽ ô nhỏ, phải hiểu số pixel thật cần hiển thị.

### 9.2. Pipeline ảnh mục tiêu

```mermaid
flowchart LR
  S[Asset gốc bất biến] --> K[Key có account và revision]
  K --> D[Decode theo kích thước yêu cầu]
  D --> C[Cache RAM có giới hạn byte]
  D --> T[Thumbnail disk có policy]
  C --> V[Ô ảnh đang hiển thị]
  T --> D
  V --> X[Hủy request khi owner kết thúc]
```

Không tạo thumbnail mới vào cùng đường dẫn file gốc.
Không xóa asset còn được upload chỉ vì cache pressure.
File gốc thuộc storage nghiệp vụ; thumbnail thuộc tài nguyên có thể tái tạo.
Hai loại có retention và quy trình cleanup khác nhau.

### 9.3. Kích thước yêu cầu có đủ ngữ cảnh

```text
ThumbnailRequest
  asset_id: opaque ID
  asset_revision: immutable revision
  account_scope: current owner
  width_px: target pixel width
  height_px: target pixel height
  crop_mode: fit or fill
  color_policy: recorded choice
```

Kích thước pixel khác dp trên Android và point trên iOS.
Dùng scale của màn hình và giới hạn hợp lý cho ô hiển thị.
Không cache chỉ theo URL nếu cùng URL có thể thuộc phiên khác hoặc nội dung đã đổi.
Không tạo key ngẫu nhiên mỗi lần render vì sẽ phá cache.

### 9.4. Giới hạn đồng thời

Một gallery có thể phát ra hàng chục yêu cầu cùng lúc.
Giới hạn số decode đồng thời và ưu tiên ô đang nhìn thấy.
Hủy yêu cầu đã ra khỏi màn hình nếu không còn consumer.
Đừng hủy download bền vững đã thuộc queue nghiệp vụ chỉ vì cell tái sử dụng.
Đo cả scroll quay ngược vì cache quá nhỏ có thể gây decode lặp.

### 9.5. Cache có ngân sách theo byte

```kotlin
class BitmapCache(maxBytes: Int) : LruCache<String, Bitmap>(maxBytes) {
    override fun sizeOf(key: String, value: Bitmap): Int {
        return value.allocationByteCount
    }
}
```

Đây chỉ là một mảnh adapter minh họa.
App thật cần đồng bộ truy cập theo API, xử lý ownership của bitmap và không recycle tài nguyên còn được UI sử dụng.
Không dùng `maxBytes = 100` rồi tưởng đó là 100 MiB.
Giá trị budget nên được suy từ thiết bị hỗ trợ và phép đo J2/J3, không hard-code một tỷ lệ RAM tùy tiện cho mọi máy.

### 9.6. iOS: dùng công cụ để tách cache và object không còn cần

Trong Instruments Allocations, đánh dấu generation trước và sau một nhóm mở/đóng detail.
Kết hợp Memory Graph để tìm reference và retain cycle; dùng Leaks theo khả năng phát hiện của nó.
Bộ nhớ bị giữ bởi một container vẫn có thể không còn hữu ích dù không được phân loại là leak.
Giữ thông tin owner nghiệp vụ để quyết định tài nguyên nào cần tồn tại. [Apple — Gathering information about memory use](https://developer.apple.com/documentation/xcode/gathering-information-about-memory-use).

## 10. Vòng đời, hủy tác vụ và ownership

### 10.1. Bảng chủ sở hữu

| Tài nguyên | Owner | Khi owner kết thúc |
|---|---|---|
| Decode cho cell | Consumer/cell request | Hủy nếu không còn consumer |
| Stream cập nhật detail | Màn hình hoặc view model phù hợp | Kết thúc collection |
| Draft đã commit | Local repository | Giữ qua process death |
| Upload đã enqueue | Durable sync queue | Tiếp tục theo policy nền |
| Observer hệ thống | Đối tượng đăng ký | Gỡ token/cancel |
| Cache thumbnail | Cache service có account scope | Evict theo budget và logout policy |

Không dùng một scope duy nhất cho cả sáu loại.
“Không leak” không có nghĩa hủy hết mọi thứ khi app vào nền.
C1 yêu cầu draft bền vững; C6 yêu cầu phân biệt request UI với công việc đã bàn giao.

### 10.2. Android: collection theo lifecycle

```kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.rows.collect { rows ->
            render(rows)
        }
    }
}
```

Khung này minh họa một consumer UI có vòng đời rõ.
Nếu dùng Compose, chọn integration lifecycle phù hợp cho state collection của phiên bản thư viện đang pin.
Không lồng thêm một collector mới mỗi lần recomposition mà không gỡ collector cũ.
Repository vẫn phải có policy của nó cho công việc được chia sẻ và công việc bền vững.

### 10.3. Swift: token đăng ký phải có điểm gỡ

```swift
final class DetailObserver {
    private var token: NSObjectProtocol?

    func start(center: NotificationCenter) {
        stop(center: center)
        token = center.addObserver(
            forName: .ticketChanged,
            object: nil,
            queue: .main
        ) { [weak self] notification in
            self?.handle(notification)
        }
    }

    func stop(center: NotificationCenter) {
        if let token {
            center.removeObserver(token)
        }
        token = nil
    }

    private func handle(_ notification: Notification) {
        // Map an event to state; do not decode full images here.
    }
}
```

`ticketChanged` là event do dự án định nghĩa.
Ví dụ cần lưu cùng NotificationCenter nếu app không dùng singleton mặc định.
Lifecycle owner phải gọi stop; chỉ weak capture không thay thế toàn bộ quản lý subscription.
Với Task, Combine hoặc async sequence, áp cùng câu hỏi: ai giữ handle, ai cancel, completion cập nhật UI nào.

### 10.4. Kết quả đến muộn

Người dùng mở phiếu X rồi chuyển sang Y trước khi ảnh X hoàn tất.
Callback phải kiểm request identity hoặc state owner trước khi gán kết quả.
Chỉ kiểm `self != nil` không đủ: cùng object có thể đang hiển thị Y.
Không để kết quả của A cập nhật UI sau khi đã logout sang B.
Đây vừa là kiểm tính đúng vừa ngăn giữ tài nguyên không còn cần.

### 10.5. Memory pressure

Phản ứng với cảnh báo và lifecycle theo SDK đang hỗ trợ.
Có thể bỏ cache tái tạo được, giảm prefetch và đóng tài nguyên tạm thời.
Không xóa dữ liệu offline chưa sync hoặc ảnh gốc để hạ biểu đồ RAM.
Ngưỡng kết thúc process phụ thuộc thiết bị và điều kiện hệ thống; không tồn tại một số MiB an toàn chung cho mọi iPhone. [Apple — Reducing your app’s memory use](https://developer.apple.com/documentation/xcode/reducing-your-app-s-memory-use).

### 10.6. Điều kiện kết luận của nhánh bộ nhớ

Bản sửa đạt khi:

- Peak và plateau nằm trong budget của đúng lane.
- Không còn owner detail tích lũy trong graph của scenario.
- Cache có giới hạn và account policy được kiểm.
- Ảnh gốc và draft không bị mất.
- Scroll quay ngược không phát sinh hồi quy quá ngân sách.
- Một block chạy dài hơn không cho thấy xu hướng tăng mới.

Không tuyên bố “không bao giờ leak” từ một trace 20 vòng.
Báo phạm vi đã kiểm và tiếp tục theo dõi ở bản phát hành.

## 11. Độ mượt: đo frame đúng deadline của thiết bị

### 11.1. Vì sao FPS trung bình che vấn đề

Một hành trình có thể xen kẽ đoạn mượt với một lần đứng hình rõ rệt.
FPS trung bình trong 30 giây khó chỉ ra vị trí người dùng bị ngắt nhịp.
Giữ phân bố thời gian frame, số deadline miss và đoạn trace quanh các frame xấu.
Đối chiếu marker thao tác để biết lỗi xảy ra lúc thêm page, nhận ảnh hay đổi filter.

Khoảng refresh lý tưởng là 1.000/Hz millisecond:

```text
60 Hz  → khoảng 16,67 ms giữa các refresh
90 Hz  → khoảng 11,11 ms giữa các refresh
120 Hz → khoảng 8,33 ms giữa các refresh
```

Đây là khoảng refresh, không phải toàn bộ thời gian CPU mà app được phép tiêu.
Pipeline, scheduling, render và chế độ màn hình ảnh hưởng deadline thực tế.
Trên màn hình thay đổi refresh, dùng dữ liệu deadline/hitch của công cụ và ghi trạng thái thực.
Không đánh mọi frame trên 16,67 ms là lỗi theo một quy tắc chung cho mọi thiết bị.

### 11.2. Hợp đồng J2

Script cuộn có điểm đầu, khoảng cách, số gesture và thời gian nghỉ xác định.
Không cuộn bằng tay R0 thật nhanh rồi R1 chậm hơn.
Đặt vị trí list về đầu trước mỗi iteration, với cùng cache policy.
Tách hai nhánh **cold thumbnail cache** và **warm thumbnail cache**.
Không bỏ frame loading khỏi R0 nhưng giữ khỏi R1 chỉ vì muốn báo kết quả đẹp.

```text
J2-COLD
  fixture: D2-r1
  first page: loaded before measured scroll
  memory thumbnail cache: empty by declared setup
  disk thumbnail cache: empty by declared setup
  scroll segment: rows 1 → 240
  duration: 30 seconds
  gesture schedule: fixed script revision g3
```

Nếu app đã dùng thumbnail disk cache trong đời thực, thêm J2-WARM để biết tác động phổ biến.
Không suy rằng một nhánh đủ đại diện cho mọi người dùng.

### 11.3. FrameTimingMetric cho Android

```kotlin
@Test
fun scrollLocalList() {
    benchmark.measureRepeated(
        packageName = "com.example.trailshelf",
        metrics = listOf(FrameTimingMetric()),
        compilationMode = CompilationMode.Partial(),
        iterations = 10,
        setupBlock = {
            startActivityAndWait()
            waitForInitialPage()
            restoreScrollAnchor("top")
        }
    ) {
        repeat(6) {
            performFixedScrollGesture()
        }
    }
}
```

Ba hàm helper là hợp đồng của harness, chưa được triển khai trong snippet.
Thời gian chờ ready không thuộc vùng scroll, nhưng phải thành công trước khi bắt đầu.
Ghi tổng frame được xét; số miss đơn lẻ không có denominator là báo cáo thiếu.
Khi dùng `frameOverrunMs`, đọc semantics và hỗ trợ của phiên bản thư viện/API đã pin.
Không nhầm frame CPU duration với thời gian hoàn tất toàn pipeline.

## 12. Phân loại frame chậm trước khi sửa

### 12.1. Bốn dấu hiệu trace

| Dấu hiệu | Giả thuyết | Bằng chứng cần bổ sung |
|---|---|---|
| Main thread chạy CPU dài | Mapping, format, recomposition nặng | Stack và vùng code theo marker |
| Main thread chờ lock/I/O | Đồng bộ tài nguyên hoặc đọc disk | Owner lock, thread khác, I/O track |
| Main xong nhưng render/GPU kéo dài | Texture, blend, hiệu ứng hoặc quá nhiều draw | Render/GPU track thích hợp |
| Allocation burst và GC quanh miss | Tạo object/buffer liên tục | Allocation recording lane riêng |

Không chuyển toàn bộ code UI sang worker khi chưa biết loại vấn đề.
Không giảm chất lượng ảnh nếu bottleneck thật là query chạy trên main.
Một frame có nhiều nguyên nhân; thử thay đổi nhỏ đủ để phân biệt chúng.

### 12.2. Trace tổng hợp của một lần thêm page

```text
Relative time    Main thread                  Worker/render
0–4 ms           nhận state list mới           query page đã xong
4–19 ms          sort toàn bộ 2.400 row         không còn việc bắt buộc
19–29 ms         format ngày cho mọi row       decode 6 ảnh gốc
29–36 ms         tính layout và phát lệnh      upload texture lớn
36–48 ms         chờ frame kế tiếp             render hoàn tất muộn
```

Giả thuyết H-F1: sort và format lặp trên main kéo dài vùng chuẩn bị frame.
Giả thuyết H-F2: decode ảnh gốc tạo cạnh tranh CPU và texture upload.
Thử F1 riêng trước; sau đó F2 riêng; cuối cùng đo tổ hợp.
Nếu chỉ đo tổ hợp, có thể biết sản phẩm nhanh hơn nhưng khó biết phần nào gây lợi ích hoặc hồi quy.

### 12.3. Tránh công việc lặp trong render

Thay vì mỗi lần dựng row lại parse timestamp và tạo formatter, chuẩn bị model phù hợp.
Không đóng băng chuỗi thời gian nếu sản phẩm yêu cầu cập nhật locale hoặc timezone ngay.
Cache computation cần key bao gồm các đầu vào có ảnh hưởng.
Một tối ưu sai key thường cho biểu đồ đẹp và nội dung sai.

```kotlin
data class TicketRowUi(
    val id: String,
    val title: String,
    val statusLabel: String,
    val updatedLabel: String,
    val thumbnailKey: String?
)

fun buildRows(
    records: List<TicketSummary>,
    presentation: PresentationContext
): List<TicketRowUi> {
    return records.map { record ->
        mapToRow(record, presentation)
    }
}
```

Đoạn này mô tả boundary, không yêu cầu giữ toàn bộ 12.000 row trong RAM.
PresentationContext có thể gồm locale, timezone và quy tắc hiển thị.
Khi đầu vào thay đổi, invalidate đúng phần cache.

### 12.4. Stable identity trong Compose

```kotlin
@Composable
fun TicketList(rows: List<TicketRowUi>) {
    LazyColumn {
        items(
            items = rows,
            key = { row -> row.id }
        ) { row ->
            TicketRow(row)
        }
    }
}
```

Key cần ổn định và duy nhất trong list, không lấy vị trí nếu item có thể di chuyển.
Đừng thêm annotation stability chỉ để làm compiler im lặng khi model thật sự mutable không đúng hợp đồng.
Sau thay đổi, kiểm selection, scroll anchor và nội dung khi insert/delete.
Stable key là một công cụ giảm công việc UI không cần thiết, không thay thế phép đo. [Android — Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices).

### 12.5. State có phạm vi cập nhật vừa đủ

Một progress byte upload không cần làm tính lại toàn danh sách phiếu mỗi 20 ms.
Tách state của progress khỏi state của list nếu UI cho phép.
Có thể giới hạn nhịp cập nhật hiển thị nhưng vẫn giữ tiến độ và kết quả cuối chính xác.
Không debounce sự kiện lưu thành công theo cách khiến UI báo một giá trị cũ vô hạn.
Đếm số update và nối chúng với frame miss trên trace.

### 12.6. SwiftUI: body nhanh và dependency rõ

Giữ body mô tả UI; đưa parsing, query và xử lý ảnh tới lớp phù hợp.
Tránh phát một object thay đổi rộng khiến nhiều view body tính lại khi dữ liệu của chúng không đổi.
Dùng Instruments xem view nào cập nhật lâu hoặc quá thường xuyên, rồi khoanh state dependency tương ứng. [Apple — Understanding and improving SwiftUI performance](https://developer.apple.com/documentation/xcode/understanding-and-improving-swiftui-performance).

```swift
struct TicketRow: View {
    let model: TicketRowModel

    var body: some View {
        HStack {
            ThumbnailView(key: model.thumbnailKey)
            VStack(alignment: .leading) {
                Text(model.title)
                Text(model.updatedLabel)
                    .font(.caption)
            }
        }
    }
}
```

Model trong ví dụ đã có label phù hợp context trình bày.
Identity của row được định nghĩa tại container list bằng ID nghiệp vụ ổn định.
Không gọi hàm mở database hay giải mã ảnh đồng bộ từ body.
Đừng suy view body gọi lại luôn tương đương một frame bị trễ; cần nhìn duration và deadline.

### 12.7. Tải render và hiệu ứng

Nếu trace chỉ ra render/GPU là bottleneck, tạo thí nghiệm giảm một hiệu ứng cụ thể.
Ví dụ tắt blur ở card, giảm layer trung gian hoặc hạn chế texture lớn ngoài vùng nhìn thấy.
Giữ screenshot và kiểm trợ năng để bảo đảm thiết kế vẫn đúng.
Nếu không có cải thiện, bỏ thay đổi thay vì tích lũy một sự đơn giản hóa không cần thiết.
Không tắt animation của toàn OS trong R1 khi R0 còn animation rồi kết luận app mượt hơn.

## 13. Tính kết quả frame và diễn giải

### 13.1. Android fixture

Hai block có cùng 1.000 frame được công cụ xét:

```text
R0: 64 deadline misses / 1.000 frame
R1: 14 deadline misses / 1.000 frame
Rate R0 = 6,4%
Rate R1 = 1,4%
Absolute reduction = 5,0 percentage points
Relative reduction = (64 - 14) / 64 = 78,125%
```

R1 đạt F1 vì 14 ≤ 20 trong block này.
Không viết “UI nhanh hơn 78,125%”: số đó là giảm tỷ lệ miss theo định nghĩa đã chọn.
Tổng thời gian thao tác, input latency và độ ổn định còn là những câu hỏi khác.
Báo các block lặp, không chỉ block tốt nhất.

### 13.2. iOS fixture

Giả sử lane Animation Hitches báo tổng hitch duration 720 ms trong đoạn quan sát 30 giây của R0 và 120 ms trong đoạn tương ứng của R1.
Tỷ lệ được bài tập định nghĩa là tổng hitch time chia duration:

```text
R0 = 720 / 30 = 24 ms/s
R1 = 120 / 30 = 4 ms/s
Reduction = (24 - 4) / 24 ≈ 83,33%
```

Dùng định nghĩa xuất từ tool thật khi triển khai; không đổi công thức của metric tool bằng cách đoán.
R1 đạt F2 trong fixture có ratio 4 ms/s.
Không gộp 14 miss của Android và 4 ms/s của iOS thành trung bình số học.
Lưu trace để người đánh giá xem hitch còn lại xảy ra ở đâu.

### 13.3. Khi một ngưỡng đạt nhưng trải nghiệm vẫn xấu

Có thể 14 miss tập trung vào một lần freeze dài.
Có thể cuộn mượt nhưng lần chạm mở detail phải đợi I/O.
Thêm hành trình phản hồi input hoặc sửa gate dựa trên vấn đề người dùng thật, với revision rõ.
Không đổi gate sau khi thấy R1 fail mà không cập nhật lại toàn báo cáo.
Budget là hợp đồng sản phẩm có thể tiến hóa, không phải mục tiêu để tìm cách lách.

## 14. Pin và năng lượng: giữ cùng lượng công việc hữu ích

### 14.1. Ba đại lượng dễ nhầm

**Công suất** là tốc độ tiêu thụ năng lượng, thường biểu diễn bằng W khi nguồn đo có đơn vị đó.
**Năng lượng** trong một cửa sổ là tích phân công suất theo thời gian, có thể biểu diễn bằng J.
**Phần trăm pin** là một ước lượng trạng thái dung lượng còn lại, không phải đồng hồ năng lượng chính xác cho một hàm.

Một bản sửa làm việc nhanh hơn nhưng dùng công suất cao hơn trong thời gian ngắn vẫn có thể giảm tổng năng lượng.
Một bản sửa giảm công suất bằng cách không đồng bộ đủ dữ liệu chưa hoàn thành cùng workload.
Phải báo cả lượng việc hoàn tất, duration và nguồn metric.

### 14.2. Workload W20

W20 dài 20 phút với D3 đã seed, độ sáng và mạng cố định:

| Phút | Hoạt động | Sản lượng cần kiểm |
|---|---|---|
| 0–2 | Mở list và đọc | Ready đúng, không poll vô ích |
| 2–5 | Cuộn và mở 6 detail | Cùng 6 phiếu, cùng ảnh |
| 5–8 | Tạo 10 phiếu offline | 10 commit local |
| 8–10 | Mở mạng, bắt đầu sync | Hàng đợi được xử lý theo policy |
| 10–15 | App ở nền | Không vòng lặp busy, có checkpoint |
| 15–18 | Trở lại app, đọc kết quả | Trạng thái 120 mutation được đối chiếu |
| 18–20 | Không tương tác | Không tải lặp không cần thiết |

Cả R0 và R1 phải thực hiện cùng mutation, cùng payload và cùng kết quả nghiệp vụ.
Nếu OS chưa cho chạy một công việc nền trong block, ghi thời điểm và backlog còn lại.
Không gọi W20 hoàn tất tương đương khi R1 mới gửi 60 trong 120 mutation.

### 14.3. Android ODPM

Khi thiết bị và OS hỗ trợ, Power Profiler hiển thị các power rail để nối tải năng lượng với hoạt động trên trace.
ODPM đo ở mức thiết bị, vì vậy phải kiểm nhiễu từ process khác và không gán mọi năng lượng rail cho riêng app.
Rail có sẵn tùy model; ghi rõ scope được cộng và nguồn dữ liệu thực tế. [Android — Power Profiler](https://developer.android.com/studio/profile/power-profiler).

Nếu không có ODPM, có thể nghiên cứu CPU, request count, thời gian wake hoặc dữ liệu pin mà thiết bị cung cấp như các tín hiệu bổ sung.
Không đổi nhãn một CPU duration thành joule.
Chỉ báo kết quả E1 khi đã có nguồn đo và quy trình tích phân/hiệu chỉnh đủ để thực hiện gate đó.
Nếu chưa đủ, trạng thái E1 là BLOCKED_MEASUREMENT hoặc UNSUPPORTED, kèm kế hoạch kiểm trên lane phù hợp.

### 14.4. iOS Power Profiler

Power Profiler trong Instruments có trên iPhone/iPad với iOS/iPadOS 26 trở lên theo tài liệu đối chiếu.
Power impact của process giúp so các lần ghi trên cùng model; không so trực tiếp giá trị giữa hai model khác nhau.
Khi thiết bị đang sạc, overall system power có thể được báo là 0 theo cơ chế của tool; phải ghi trạng thái sạc và chọn chế độ thu phù hợp. [Apple — Measuring your app’s power use with Power Profiler](https://developer.apple.com/documentation/xcode/measuring-your-app-s-power-use-with-power-profiler).

Trên deployment target cũ hơn, dùng các công cụ được Xcode/OS tương ứng hỗ trợ và báo giới hạn.
CPU metric có ích để giữ hồi quy cho một nhánh tốn CPU, nhưng không bao quát GPU, radio và display.
Báo battery metric ngoài lab theo đúng semantics của Organizer hoặc MetricKit, không trộn nó vào series J của lab. [Apple — Analyzing your app’s battery use](https://developer.apple.com/documentation/xcode/analyzing-your-app-s-battery-use).

### 14.5. Đo idle đối chứng

Một block idle có cùng màn hình, độ sáng, mạng và duration nhưng không chạy workload chủ động.
Không bật màn hình trắng ở workload rồi tắt màn hình trong idle.
Đo idle gần block workload để giảm drift, đồng thời giữ cả gross energy lẫn giá trị sau hiệu chỉnh.
Hiệu chỉnh giúp phân tích incremental cost nhưng không xóa được mọi nhiễu và tương tác hệ thống.

```text
E_incremental = E_workload_device - E_idle_device
P_average    = E / duration_seconds
```

Nếu chỉ cộng một tập rail, đặt tên `selected_rails_energy`, không gọi là toàn thiết bị.
Nếu nguồn có sampling không đều, tích phân theo timestamp thật.
Không cộng lại rail tổng với rail con đã nằm trong tổng đó.

## 15. Chẩn đoán nguồn hao pin trong TrailShelf

### 15.1. Observation trước thay đổi

Trace R0 tổng hợp có ba dấu hiệu:

- Khi list đứng yên, timer vẫn poll sync status mỗi giây.
- Mỗi file nhỏ mở một lượt request riêng rồi đợi ngắn, lặp lại nhiều lần.
- Sau khi app vào nền, decoder tiếp tục prefetch ảnh không còn consumer.

Ba dấu hiệu dẫn tới ba giả thuyết riêng.
Không kết luận “network là thủ phạm” chỉ vì UI có chức năng sync.
Kiểm duration CPU, số lần request, byte hữu ích và trạng thái foreground/background.

### 15.2. Thay polling bằng thông báo trạng thái phù hợp

Repository có thể phát thay đổi trạng thái khi queue tiến triển.
UI quan sát trong lifecycle của nó và dừng cập nhật khi không hiển thị.
Nếu backend bắt buộc polling, đặt nhịp theo yêu cầu freshness và ngừng khi không còn điều kiện.
Không xóa mọi cập nhật để tiết kiệm pin rồi khiến người dùng không biết dữ liệu còn đang chờ.

### 15.3. Gom công việc có giới hạn

Có thể gom mutation hoặc tái sử dụng kết nối theo API backend hỗ trợ.
Batch phải có giới hạn byte và số item, không tạo một payload khổng lồ gây peak RAM.
Kết quả partial success phải giữ mapping từng operation.
Khi timeout sau server commit, retry vẫn phải có idempotency semantics đúng.

| Thay đổi | Lợi ích kỳ vọng | Rủi ro cần kiểm |
|---|---|---|
| Batch nhỏ có giới hạn | Giảm overhead request | Partial success, payload lớn |
| Giảm prefetch ngoài viewport | Bớt decode và bytes | Scroll ngược có thể chậm |
| Giảm poll khi idle | Bớt wake và CPU | State hiển thị stale |
| Backoff khi lỗi | Tránh retry storm | Thời gian phục hồi dài hơn |
| Chỉ xử lý thay đổi | Bớt full refresh | Cursor và invalidation sai |

### 15.4. Retry là trạng thái bền vững

Không dùng vòng `while(true)` gọi server liên tục khi mất mạng.
Không đặt timer một giây để đánh thức app chỉ nhằm hỏi queue có việc hay không.
Tách lỗi tạm thời, rate limit, lỗi xác thực và lỗi nghiệp vụ không thể retry.
Lưu attempt và thời điểm đủ điều kiện tiếp theo theo policy, không giữ tất cả chỉ trong RAM.

WorkManager phù hợp với công việc cần được lập lịch bền vững trên Android.
Constraints, backoff và lifecycle worker cần được thiết kế cùng queue nghiệp vụ. [Android — Task scheduling](https://developer.android.com/develop/background-work/background-tasks/persistent).

### 15.5. Khung enqueue trên Android

```kotlin
val request = OneTimeWorkRequestBuilder<SyncWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30,
        TimeUnit.SECONDS
    )
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "sync-$accountScopeKey",
    ExistingWorkPolicy.KEEP,
    request
)
```

`accountScopeKey` là khóa opaque, không dùng email trong tên work.
Unique work giảm việc enqueue trùng theo policy đã chọn, không tự biến API server thành idempotent.
Worker phải xử lý trường hợp có mutation mới đến lúc work đang kết thúc.
Cần reconciliation hoặc trigger tiếp để queue không bị bỏ quên sau một race.
Backoff scheduling không phải lịch thời gian chính xác. [Android — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).

### 15.6. Worker bị dừng

Khi hệ thống hoặc constraints yêu cầu dừng, giải phóng handle và kết thúc công việc theo cơ chế hợp tác.
Giữ checkpoint sao cho một phần đã commit không bị gửi lại với operation identity mới.
Không coi callback dừng là cơ hội làm thêm cả một batch dài.
Kiểm trường hợp network mất giữa upload và xác nhận local. [Android — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).

### 15.7. iOS nền: theo chiến lược được hệ thống hỗ trợ

Chọn API nền theo loại việc: hoàn tất một đoạn đang chạy, chuyển file hoặc xử lý có thể hoãn.
Thiết kế expiration, cancellation và checkpoint ngay khi chọn chiến lược.
Không giữ app chạy mãi bằng timer để bắt chước một daemon. [Apple — Choosing Background Strategies for Your App](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app).

Với request xử lý nền trì hoãn, `earliestBeginDate` không hứa hệ thống sẽ chạy đúng thời điểm đó.
Do vậy không đặt acceptance “đồng bộ mỗi 60 giây kể cả khi app bị suspend” cho cơ chế này. [Apple — BGTaskRequest earliestBeginDate](https://developer.apple.com/documentation/backgroundtasks/bgtaskrequest/earliestbegindate).

### 15.8. Kiểm tính đúng sau tối ưu năng lượng

Mỗi block phải trả lời:

1. Bao nhiêu operation đã được server chấp nhận.
2. Bao nhiêu operation còn chờ và lý do.
3. Tổng byte payload hữu ích có tương đương không.
4. Có operation bị duplicate hoặc mất không.
5. UI có báo đúng trạng thái khi mở lại không.
6. Account switch có hủy hoặc cô lập đúng queue không.

Một mức năng lượng thấp bất thường thường là lý do kiểm tra workload đã chạy đủ.
Đừng coi nó là chiến thắng trước khi kiểm output.

## 16. Phép tính năng lượng với fixture tổng hợp

### 16.1. Một cặp block minh họa

Giả định nguồn đo đã cung cấp gross energy device hợp lệ bằng J trong 1.200 giây.

| Revision | Workload gross | Idle tương ứng | Incremental |
|---|---:|---:|---:|
| R0 | 2.140 J | 1.968 J | 172 J |
| R1 | 2.110 J | 1.972 J | 138 J |

```text
R0 incremental = 2.140 - 1.968 = 172 J
R1 incremental = 2.110 - 1.972 = 138 J
Absolute change = 138 - 172 = -34 J
Relative reduction = 34 / 172 ≈ 19,77%
R1 incremental average = 138 / 1.200 = 0,115 W
```

0,115 W là công suất trung bình incremental trong mô hình hiệu chỉnh, không phải toàn bộ công suất thiết bị.
Gross trung bình R1 là 2.110/1.200 ≈ 1,758 W.
Vì lấy hiệu hai số lớn, sai số của gross và idle có thể ảnh hưởng đáng kể tới incremental.
Báo độ biến thiên qua nhiều block và không giữ quá nhiều chữ số thập phân trong kết luận sản phẩm.

### 16.2. Năm block độc lập ở cùng lane

```text
R0 incremental J: 168, 176, 171, 173, 172
R1 incremental J: 136, 141, 138, 140, 137
Sorted R0:       168, 171, 172, 173, 176
Sorted R1:       136, 137, 138, 140, 141
Median R0:       172 J
Median R1:       138 J
```

Trong fixture này, median R1 đạt E1 vì 138 ≤ 150 J.
Năm block không chứng minh cùng mức giảm trên mạng di động, pin lão hóa hay thiết bị khác.
Các block được đổi thứ tự và có idle tương ứng; không gọi chúng là năm mẫu độc lập nếu thực tế chỉ cắt một trace thành năm đoạn phụ thuộc.
Giữ báo cáo completion của 120 mutation để đối chiếu lượng công việc.

### 16.3. Phần trăm pin chỉ là tín hiệu thô

Nếu sau 20 phút R0 giảm 3 điểm phần trăm còn R1 giảm 2, chưa đủ suy ra giảm chính xác một phần ba năng lượng.
Battery gauge có độ phân giải, smoothing và ảnh hưởng nhiệt, trạng thái sạc, tuổi pin.
Dùng workload dài hơn hoặc công cụ phù hợp khi cần kết luận định lượng.
Vẫn có thể ghi gauge như quan sát phụ, với đúng đơn vị **điểm phần trăm**, không gọi là mức tiết kiệm joule.

## 17. Từ số đo tới kết luận có thể kiểm lại

### 17.1. Raw startup fixture

Hai cột là các lần chạy cùng điều kiện theo block được ghép trước.
Thứ tự thực tế trong block luân phiên R0→R1 và R1→R0; bảng được sắp theo ID để đọc.
Đơn vị là ms tới successful ready của J1 trên A-L.

| Pair | R0 | R1 | R0 − R1 |
|---|---:|---:|---:|
| 01 | 1.360 | 1.010 | 350 |
| 02 | 1.410 | 1.050 | 360 |
| 03 | 1.390 | 1.050 | 340 |
| 04 | 1.450 | 1.080 | 370 |
| 05 | 1.380 | 1.050 | 330 |
| 06 | 1.420 | 1.070 | 350 |
| 07 | 1.400 | 1.040 | 360 |
| 08 | 1.440 | 1.100 | 340 |
| 09 | 1.370 | 1.020 | 350 |
| 10 | 1.430 | 1.060 | 370 |
| 11 | 1.460 | 1.100 | 360 |
| 12 | 1.400 | 1.050 | 350 |
| 13 | 1.390 | 1.060 | 330 |
| 14 | 1.470 | 1.090 | 380 |
| 15 | 1.410 | 1.070 | 340 |
| 16 | 1.380 | 1.030 | 350 |
| 17 | 1.420 | 1.060 | 360 |
| 18 | 1.440 | 1.090 | 350 |
| 19 | 1.400 | 1.060 | 340 |
| 20 | 1.430 | 1.070 | 360 |

Median R0 là 1.410 ms; median R1 là 1.060 ms.
Chênh lệch hai median là 350 ms, tương đương khoảng 24,82% so với R0.
Median của các chênh lệch ghép cũng là 350 ms trong fixture này, nhưng hai phép tính không luôn cho cùng kết quả ở dữ liệu khác.
R1 đạt S1 ở thiết bị và fixture này.
Không suy trực tiếp S2 của iPhone từ bảng Android.

### 17.2. Không để “trước/sau” che nhiều thay đổi

Giữ các revision thí nghiệm:

```text
R0   baseline chưa sửa
RS   chỉ sửa startup query/initialization
RM   chỉ sửa image ownership và decode
RF   chỉ sửa state/render hot path
RE   chỉ sửa polling/batching/background policy
R1   tổ hợp các thay đổi được giữ
```

Mỗi nhánh được đo với R0 hoặc base tương ứng đã ghi rõ.
R1 cần đo lại đầy đủ vì tác động không cộng tuyến tính.
RM có thể làm RF bớt việc; RE có thể giảm cạnh tranh CPU trong startup.
Không cộng các phần trăm cải thiện riêng rồi tuyên bố tổng sản phẩm nhanh hơn bằng tổng đó.

### 17.3. Mẫu experiment log

```text
EXPERIMENT ID: TS-EXP-07
BASE REVISION: R0
CANDIDATE REVISION: RM
QUESTION: Peak gallery cao do decode original hay owner leak?
CHANGED:
  - Decode theo target size.
UNCHANGED BY DESIGN:
  - Listener lifecycle giữ nguyên trong thí nghiệm này.
PREDICTION:
  - Peak giảm, số owner detail còn sống không giảm.
RUNS:
  - A-L / J3 / D2-r1 / blocks 01–05
OBSERVATION:
  - Learner fills actual metrics and trace IDs.
DECISION:
  - KEEP / REVERT / INCONCLUSIVE
LIMITATION:
  - Chưa thay thế thí nghiệm gỡ listener.
```

Log này giúp phân biệt hai vấn đề cùng gây tăng memory.
Nếu peak giảm nhưng plateau vẫn tăng, không ghi “memory fixed”.
Một kết quả đúng với dự đoán chỉ tăng sức nặng của giả thuyết; vẫn cần kiểm replication và chức năng.

### 17.4. Không loại “outlier” chỉ vì nó xấu

Giả sử một run R1 mất 3.800 ms và trace cho thấy query lock do worker của chính app.
Đó là hành vi cần xử lý, không phải nhiễu bên ngoài mặc định.
Nếu run mất 3.800 ms vì cuộc gọi hệ thống được ghi nhận, áp policy invalid đã đăng ký.
Báo số valid, invalid, crash và timeout riêng, không chỉ valid median.
Tỷ lệ timeout tăng trong khi median valid giảm là một hồi quy có thể bị dashboard che mất.

### 17.5. Khi dữ liệu chưa đủ kết luận

Dùng INCONCLUSIVE khi biến thiên lớn hơn hiệu ứng hoặc điều kiện chưa so được.
Nêu bước tiếp theo có thể giải quyết bất định: thêm block, kiểm nhiệt, pin compiler hoặc tách cache state.
Không dùng thêm chữ số thập phân để tạo cảm giác chắc chắn.
Nếu cần khoảng tin cậy, chọn phương pháp phù hợp đơn vị mẫu và cấu trúc ghép; công bố script/phương pháp trong dự án thực tế.
Không coi hàng nghìn frame trong cùng một run là hàng nghìn người dùng độc lập.

## 18. Kiểm hồi quy hiệu năng cùng tính đúng

Các ca dưới đây là thiết kế kiểm thử, trạng thái ban đầu **NOT_RUN**.
Mỗi ca cần evidence của đúng platform, revision, fixture và thiết bị.

| Mã | Tình huống | Kỳ vọng và phép đo liên quan |
|---|---|---|
| P01 | J1 D0 offline | Empty state dùng được, ready không đợi network |
| P02 | J1 D2 offline | Trang 30 row đúng thứ tự, S1/S2 theo lane |
| P03 | J1 token hết hạn | Không hiển thị cache sai account, lỗi auth riêng |
| P04 | Mở app sau process death | Draft đã commit còn nguyên, startup đo riêng |
| P05 | First run sau update | Tải nâng cấp được ghi riêng với returning launch |
| P06 | J2 cold thumbnails | Cùng gesture, deadline/hitch và bytes được ghi |
| P07 | J2 warm thumbnails | Cache hit đúng revision, không decode lặp vô ích |
| P08 | Cuộn ngược | Không trade bộ nhớ lấy frame regression vượt budget |
| P09 | Insert item ở đầu list | Identity, selection và anchor không đổi sai |
| P10 | Đổi locale/timezone | Label được invalidate, không giữ chuỗi stale |
| P11 | Cỡ chữ lớn, screen reader | Thao tác chính dùng được, layout không che nút |
| P12 | J3 20 vòng cùng detail | Không tích lũy owner đã đóng, đo peak/plateau |
| P13 | J3 20 detail khác nhau | Cache eviction đúng, không tăng không giới hạn |
| P14 | Ảnh thiếu/hỏng D4 | Placeholder/lỗi rõ, không crash hoặc retry liên tục |
| P15 | Memory pressure | Bỏ cache tái tạo, giữ original và draft |
| P16 | Mở X rồi Y rất nhanh | Kết quả ảnh X không ghi đè UI của Y |
| P17 | Logout A, login B | Cache, queue và callback không lộ dữ liệu A |
| P18 | Đóng màn hình khi decode | Không giữ consumer vô ích, không hủy durable upload |
| P19 | J4 offline rồi kill | 10 phiếu còn nguyên sau mở lại |
| P20 | ACK sync bị mất | Retry không tạo operation identity mới |
| P21 | Server rate limit | Backoff đúng, không retry storm và busy loop |
| P22 | Network mất giữa batch | Partial result/checkpoint nhất quán |
| P23 | Worker bị dừng | Resource được giải phóng, queue tiếp tục an toàn |
| P24 | iOS task hết thời gian | Hủy/checkpoint đúng, không giả lịch chạy chính xác |
| P25 | W20 thành công | Cùng sản lượng, energy scope và idle đúng |
| P26 | W20 lỗi mạng | Năng lượng gắn với retry policy và backlog |
| P27 | App idle foreground | Không polling/animation vô ích ngoài yêu cầu |
| P28 | App background 10 phút | Không giữ decode không consumer, state đúng khi trở lại |
| P29 | Thiết bị nóng | Ghi thermal, áp policy run, không che hành vi thật |
| P30 | Thiết bị không hỗ trợ metric | UNSUPPORTED rõ, không điền số 0 |
| P31 | R1 tổ hợp | S/M/F/E và C0 được đo lại trên đúng matrix |
| P32 | Release candidate | Binary và cấu hình phát hành truy được tới evidence |

### 18.1. Phiếu kết quả một ca

```text
TEST: Pxx
PLATFORM / DEVICE / OS:
BUILD / COMMIT:
FIXTURE / CHECKSUM:
CONDITION / CACHE / NETWORK:
EXPECTED:
OBSERVED:
PERFORMANCE VALUES AND UNITS:
CORRECTNESS ASSERTIONS:
RESULT: PASS / FAIL / NOT_RUN / BLOCKED / UNSUPPORTED
ARTIFACTS:
LIMITATIONS:
```

FAIL do dữ liệu mất cần owner xử lý trước khi thử tối ưu tiếp.
BLOCKED do không có thiết bị không được đổi thành PASS bằng emulator nếu metric phụ thuộc phần cứng.
Một ca có thể đạt correctness nhưng fail performance; ghi cả hai để không mất thông tin.

## 19. Tám bài tập để tự thực hiện

Các bài tập độc lập trừ khi đề nói rõ dùng cùng fixture.
Hãy ghi đáp án trước khi đọc mục tự đối chiếu.

### Bài A — Ready sai thời điểm

App báo fully drawn khi spinner xuất hiện ở 420 ms.
Trang đầu chỉ nhận thao tác được ở 1.380 ms.
R1 đổi màu spinner và đạt “startup 390 ms”, nhưng trang đầu vẫn là 1.380 ms.
Hãy xác định chỉ số nào đang bị đo sai và thiết kế lại assertion của J1.

### Bài B — Tính startup

Dùng bảng 20 pair ở mục 17.1.
Tính median từng revision, mức giảm tuyệt đối và mức giảm tương đối theo median R0.
Kết luận gate S1 và cho biết có thể kết luận gì về S2.

### Bài C — Hai nguyên nhân memory

Sau downsample, peak từ 402 xuống 220 MiB nhưng số DetailController còn sống sau 20 vòng vẫn là 20.
Plateau tăng đều 4 MiB mỗi vòng.
Hãy nêu điều gì đã cải thiện, điều gì chưa được sửa và evidence tiếp theo cần thu.

### Bài D — Buffer ảnh

Một ô cần ảnh khoảng 400 × 300 pixel trong mô hình RGBA 4 byte/pixel.
So buffer đơn giản đó với ảnh gốc 4.032 × 3.024 ở mục 9.1.
Nêu vì sao không được dùng phép tính làm số RAM cuối cùng của app.

### Bài E — Số frame không cùng denominator

R0 có 64 miss trong 1.000 frame, R1 có 30 miss trong 3.000 frame.
Một báo cáo nói R1 giảm miss chỉ khoảng 53% vì so 64 với 30.
Hãy tính lại rate và giải thích điều kiện cần trước khi nhận kết quả R1.

### Bài F — Năng lượng thấp vì thiếu việc

R0 dùng 172 J incremental và hoàn tất 120 mutation.
R1 dùng 100 J incremental nhưng chỉ hoàn tất 60, còn 60 bị rơi khỏi queue.
Có được kết luận R1 tiết kiệm 41,86% năng lượng cho cùng chức năng không?
Nêu gate và phép kiểm phải ưu tiên.

### Bài G — Kết quả đến sau logout

A mở detail, decode đang chạy; A logout, B login, callback trả về.
Callback có weak self nhưng vẫn gán ảnh vào cùng view model đã được tái sử dụng.
Hãy xác định vì sao weak capture chưa đủ và đề xuất điều kiện nhận kết quả.

### Bài H — Chọn thí nghiệm kế tiếp

R1 giảm median J1 25%, memory peak 35% nhưng W20 tăng 12% energy.
Trace cho thấy prewarm 200 thumbnail sau ready trong lúc list đang đứng yên.
Hãy đề xuất một thay đổi có thể kiểm được và các metric cần đo lại.

## 20. Tự đối chiếu có giải thích

### Đáp án A

420 ms là lúc UI loading xuất hiện, chưa phải ready nghiệp vụ.
Giữ metric first frame riêng, gắn ready với state và UI đã hiển thị trang đầu, nút chính nhận thao tác.
Assertion phải kiểm dữ liệu hoặc empty state hợp lệ, không chỉ spinner biến mất.
Ở dữ kiện đã cho, chưa có cải thiện thời gian dùng được: cả hai vẫn 1.380 ms.

### Đáp án B

Median là 1.410 ms cho R0 và 1.060 ms cho R1.
Giảm 350 ms, tương đương 350/1.410 × 100 ≈ 24,82%.
R1 đạt S1 vì 1.060 ≤ 1.200; R0 không đạt.
S2 chưa có dữ liệu iPhone nên NOT_RUN, không suy từ Android.

### Đáp án C

Downsample đã giảm peak của buffer ảnh, nhưng ownership vẫn sai.
20 controller còn sống và plateau tăng là lý do tìm đường giữ qua listener, task hoặc cache.
Lấy graph ở checkpoint cùng điều kiện, xác định root và sửa điểm đăng ký/giải phóng.
Sau đó đo lại peak, plateau, số owner và correctness của callback.

### Đáp án D

```text
400 × 300 × 4 = 480.000 byte ≈ 0,458 MiB
48.771.072 / 480.000 ≈ 101,61 lần
```

Buffer mục tiêu nhỏ hơn khoảng 101,61 lần theo mô hình pixel đơn giản.
RAM thực còn chịu ảnh hưởng decoder, bản sao, stride, format, cache và texture.
Đó là ước lượng để lập giả thuyết, cần profiler xác nhận.

### Đáp án E

```text
R0 rate = 64 / 1.000 = 6,4%
R1 rate = 30 / 3.000 = 1,0%
Absolute reduction = 5,4 percentage points
Relative reduction = (6,4 - 1,0) / 6,4 = 84,375%
```

Cần kiểm cùng hành trình, refresh, cache, frame eligibility và duration hợp lệ.
Nếu 3.000 frame có nhiều thời gian idle không thuộc cùng workload, phép so rate vẫn có thể không công bằng.
Không nhận kết luận chỉ vì denominator đã được chia đúng.

### Đáp án F

Không, R1 làm mất một nửa công việc và fail C0.
Sửa queue và kiểm 120 operation identity cùng server result trước.
Có thể tính J/mutation như tín hiệu chẩn đoán, nhưng không dùng nó hợp thức hóa mất dữ liệu.
Sau khi R1 hoàn tất cùng workload mới đo lại E1.

### Đáp án G

Weak capture chỉ liên quan lifetime của object, không xác nhận object vẫn thuộc phiên A hoặc request cũ.
Kết quả cần khớp account/session generation, ticket ID và request identity đang được chấp nhận.
Hủy consumer cũ và cô lập cache theo account/revision; giữ durable work theo policy riêng.
Ca P17 và P16 phải bao gồm callback đến muộn, không chỉ kiểm logout khi mọi task đã xong.

### Đáp án H

Thử giới hạn prewarm vào ảnh thật sự sắp nhìn thấy hoặc bỏ prewarm khi chưa có nhu cầu.
Dự đoán energy idle giảm, peak không tăng, nhưng cuộn đầu tiên có thể chậm hơn.
Đo W20, J2 cold/warm, J1 và lần mở detail đầu; giữ output/correctness như cũ.
Giữ thay đổi nếu trade-off đạt các budget đã chốt, không chỉ vì một metric giảm.

## 21. Tổ chức dự án theo mốc bàn giao

### 21.1. Milestone 0 — Chốt hợp đồng

Bàn giao journey J1–J6, W20, fixture revision, device matrix và budget.
Một người khác phải hiểu ready nghĩa là gì mà không cần hỏi tác giả.
Chốt policy cold process, cache, nhiệt và run invalid trước khi tối ưu.
Exit criteria: có thể thực hiện cùng một kịch bản hai lần với output tương đương.

### 21.2. Milestone 1 — Baseline tái lập được

Thu R0 với raw values, valid count, invalid reasons và trace tiêu biểu.
Giữ trace của cả lần thường và lần chậm hợp lệ.
Kiểm marker không báo sớm và harness không bỏ qua chức năng thật.
Exit criteria: reviewer truy được từng dòng kết quả tới đúng binary và điều kiện.

### 21.3. Milestone 2 — Chẩn đoán từng tài nguyên

Chọn tối thiểu một bottleneck startup, một vấn đề memory và một frame hotspot.
Nêu observation, hypothesis, prediction và thay đổi phân biệt nguyên nhân.
Đối với năng lượng, xác định nguồn metric và output workload trước khi báo phần trăm giảm.
Exit criteria: mỗi thay đổi có một lý do dựa trên trace, không chỉ là một mẹo phổ biến.

### 21.4. Milestone 3 — Thực nghiệm có đối chứng

Chạy các nhánh RS/RM/RF/RE cần thiết, giữ log cả KEEP và REVERT.
Không bắt buộc mọi giả thuyết đều đúng.
Một thí nghiệm bác bỏ nguyên nhân ban đầu có giá trị nếu giúp chọn bước tiếp theo.
Exit criteria: kết luận diễn giải đúng mẫu và không gộp các metric khác semantics.

### 21.5. Milestone 4 — Tích hợp và hồi quy

Đo lại R1 tổ hợp trên matrix đã chốt.
Chạy correctness quanh account, offline, ảnh gốc, process death và queue.
Kiểm tình huống tải đã chuyển sang thao tác đầu sau startup.
Exit criteria: không hard gate lỗi; những lane chưa đo có trạng thái và owner rõ.

### 21.6. Milestone 5 — Chuẩn bị phát hành và theo dõi

Gắn evidence tới release candidate và cấu hình có hiệu lực.
Đặt cảnh báo cho metric sản phẩm, theo nhóm thiết bị và phiên bản.
Viết điều kiện dừng rollout và phương án giảm tác động có thể thực hiện được.
Exit criteria: có người chịu trách nhiệm đọc dữ liệu sau phát hành và xử lý hồi quy.

## 22. Đưa hiệu năng vào kiểm tra thường xuyên

### 22.1. Lane cần chạy ở đâu

| Lane | Tần suất gợi ý cho dự án | Giá trị |
|---|---|---|
| Logic/correctness nhanh | Mỗi thay đổi liên quan | Chặn mất dữ liệu, sai state |
| Startup/scroll release-like | Theo nhánh quan trọng hoặc lịch cố định | Phát hiện thay đổi lớn |
| Heap/allocation diagnosis | Khi có triệu chứng hoặc đổi ownership | Giải thích nguyên nhân |
| Physical-device energy | Theo candidate và thay đổi nền/network | Kiểm workload tương đương |
| Matrix đầy đủ | Trước candidate phát hành | Xác nhận thiết bị hỗ trợ |

Đây là cách phân bổ tài nguyên lab, không phải yêu cầu mọi commit phải chạy mọi profiler.
Máy CI dùng chung cần kiểm trạng thái thiết bị, nhiệt và tiến trình ngoài trước block.
Một job FAIL do thiết bị offline khác một job FAIL vì ứng dụng vượt budget.
Giữ lý do để người phụ trách không quen bấm rerun đến khi tình cờ PASS.

### 22.2. Absolute budget và regression budget

Absolute budget bảo vệ mức chấp nhận được của sản phẩm.
Regression budget bảo vệ tiến bộ đã đạt, ví dụ không lùi median quá 5%.
R0 đã rất chậm không làm R1 “đạt” chỉ vì lùi ít hơn 5%.
R1 nhanh hơn R0 cũng chưa đủ nếu vẫn vượt absolute budget.
Quyết định cần cả hai và correctness gate.

### 22.3. Ngưỡng cảnh báo và xác nhận lại

Một run vượt ngưỡng có thể kích hoạt block xác nhận theo policy đã chốt.
Không thay thế số lần fail bằng lần rerun tốt nhất.
Giữ kết quả đầu, điều kiện, mọi lần xác nhận và quyết định cuối.
Nếu nhiều run liên tiếp đều chậm, ưu tiên trace và so binary/config trước khi tăng sample vô hạn.

### 22.4. Telemetry sau phát hành

Thiết kế event gọn, phục vụ câu hỏi đã chốt:

```text
journey_name
journey_outcome
app_version
platform_and_os_bucket
device_capability_bucket
fixture_or_real_usage_flag
startup_state_when_known
duration_bucket
queue_completion_counts
experiment_revision
```

Không gửi nội dung phiếu, đường dẫn ảnh, token hay account email trong performance event.
Sampling và retention cần theo chính sách dữ liệu của sản phẩm.
Không dùng một session ID ổn định vô hạn chỉ để nối startup với scroll.
Telemetry có thể thiếu hoặc đến muộn; báo độ bao phủ khi đọc dashboard.

MetricKit cung cấp dữ liệu hiệu năng từ thiết bị thật theo mô hình report của framework.
Dữ liệu tổng hợp ngoài lab bổ sung cho benchmark, không bảo đảm mỗi lần mở app có ngay một report riêng để so A/B từng iteration. [Apple — Monitoring app performance with MetricKit](https://developer.apple.com/documentation/metrickit/monitoring-app-performance-with-metrickit).

### 22.5. Phân đoạn trước khi kết luận

Nhìn theo app version, OS và nhóm thiết bị thay vì một median gộp tất cả.
Một rollout tới nhiều máy mạnh hơn có thể làm median chung giảm dù từng nhóm đều chậm hơn.
Kiểm thay đổi mạng, hành trình và lượng dữ liệu cùng lúc.
Nếu không có số lượng mẫu và coverage, một đường biểu đồ đẹp có thể gây hiểu nhầm.

### 22.6. Dừng rollout và quay lui

Điều kiện dừng gồm startup failure tăng, process termination tăng, data integrity fail hoặc các budget sản phẩm bị vượt theo policy.
Có thể tắt prefetch hoặc giảm concurrency bằng cấu hình đã được thiết kế và kiểm thử.
Không giả việc rollback binary sẽ hoàn tác mọi thay đổi dữ liệu đã được phát hành.
Feature flag cũng cần giá trị an toàn và khả năng hoạt động khi cấu hình mạng chưa tải được.

## 23. Mẫu bản nộp và tiêu chí đánh giá

### 23.1. Report ngắn nhưng truy được bằng chứng

```text
PROJECT: TrailShelf Performance
SCOPE: Android and iOS / selected journeys
BASE / CANDIDATE:
DEVICE MATRIX AND TOOLCHAIN:
FIXTURE REVISIONS:
READY AND WORKLOAD DEFINITIONS:
VALID / INVALID / CRASH / TIMEOUT COUNTS:
STARTUP:
  metric, unit, raw data, median, limits
MEMORY:
  metric, baseline, peak, plateau, retained owners
FRAMES:
  eligibility, denominator, misses or hitch semantics
ENERGY:
  source, scope, duration, output, idle policy, variation
CHANGES KEPT AND REVERTED:
CORRECTNESS RESULTS:
HARD GATES:
UNMEASURED LANES AND OWNERS:
RELEASE CANDIDATE LINKAGE:
ROLLBACK AND FOLLOW-UP:
```

Không điền PASS cho các fixture tổng hợp được đọc trong bài.
Bản nộp thật phải chứa kết quả chạy của người học.
Số liệu mẫu chỉ dùng để học cách tính và cách diễn giải.

### 23.2. Rubric

| Tiêu chí | Trọng số | Dấu hiệu đạt |
|---|---:|---|
| Hợp đồng và tái lập | 20% | Journey, fixture, build, device và policy rõ |
| Trace và giả thuyết | 25% | Sửa đúng bottleneck, có dự đoán kiểm được |
| Chất lượng thực nghiệm | 20% | Raw data, đối chứng, uncertainty, không chọn lọc |
| Correctness và lifecycle | 20% | Offline, account, queue, ownership giữ đúng |
| Hồi quy và bàn giao | 15% | R1 tổ hợp, release linkage, theo dõi và owner |

Điểm số không bù C0 thất bại hoặc một lane bắt buộc chưa có bằng chứng.
Bản báo cáo biết nói INCONCLUSIVE khi chưa đủ dữ liệu được đánh giá tốt hơn kết luận chắc chắn dựa trên run không so được.

## 24. Những quyết định cần bảo vệ trong buổi trình bày

Người đánh giá có thể yêu cầu mở một trace, chọn một frame trễ và nối nó với code đã đổi.
Có thể yêu cầu chạy lại J1 offline để kiểm ready không phụ thuộc server.
Có thể chọn một controller đã đóng để hỏi tại sao nó còn sống trong graph.
Có thể yêu cầu đối chiếu 120 mutation khi energy của R1 thấp hơn.
Hãy chuẩn bị bằng chứng để trả lời các câu hỏi đó, thay vì chỉ trình bày bốn phần trăm cải thiện.

Các tài liệu chính thức được đối chiếu ngày **15/12/2026**.
Khi triển khai, pin Android Studio, AndroidX, Kotlin, Xcode, Swift, OS và SDK phù hợp; API và khả năng profiler có thể thay đổi.
Mọi code trong bài là khung học tập chưa được build hay chạy trên thiết bị tại đây.
Các ca P01–P32 và những gate nêu trong bài là kế hoạch thực nghiệm, không phải chứng nhận đã phát hành.

Dự án hoàn thành khi nhóm giải thích được vì sao ứng dụng cải thiện, chi phí nào đã chuyển sang nơi khác và bằng chứng nào bảo vệ dữ liệu người dùng.
Mỗi lần tối ưu tiếp theo lại bắt đầu từ cùng vòng làm việc: định nghĩa hành trình, đo có điều kiện, đọc trace, thử giả thuyết và xác nhận kết quả.
