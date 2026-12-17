# Chạy unit, integration và UI test theo giai đoạn pipeline

Một pipeline di động có thể hiển thị **BUILD SUCCESSFUL** nhưng vẫn đưa lỗi nghiêm trọng vào bản phát hành: lưu phiếu offline mất dữ liệu, retry gửi hai lần, màn hình đăng nhập cho xem dữ liệu tài khoản cũ, hoặc bước kiểm thử giao diện chưa chạy vì không có emulator. Vấn đề không chỉ là **viết bao nhiêu bài test**, mà còn là **chạy lớp test nào, vào giai đoạn nào, với thiết bị/fixture nào và bằng chứng nào**. Nếu mọi test đều chạy tuần tự trước mỗi commit, nhóm phát triển chờ rất lâu; nếu chỉ chạy unit test, các lỗi Android/iOS framework, database thực, quyền thiết bị và điều hướng có thể không bị phát hiện.

Bài **“Chạy unit, integration và UI test theo giai đoạn pipeline”** thuộc chương **Build và CI/CD**, module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline, tác vụ nền và lựa chọn đa nền tảng khi thích hợp. Bài tập trung vào việc biến chiến lược test thành **pipeline CI/CD thực thi được, có kiểm soát rủi ro và lưu kết quả**, không chỉ phân loại định nghĩa.

Tình huống xuyên suốt là ứng dụng giả định **FieldNotes**: kỹ thuật viên tạo phiếu công trường, nhập ảnh/PDF, lưu offline trong cơ sở dữ liệu, WorkManager hoặc tác vụ nền iOS đồng bộ outbox, nhận server ACK, chuyển tài khoản và đọc lại dữ liệu. **USER-A/ORG-1** sở hữu phiếu **N-102**, **USER-B/ORG-2** không có quyền xem phiếu đó. Mọi ID, thời gian, số lượng, endpoint và build trong bài là **fixture học tập**, không là kết quả chạy tests trên một repository thật.

**Quy tắc cốt lõi:** Mỗi thay đổi phải được kiểm ở **tầng rẻ nhất có thể phát hiện lỗi** và ở **tầng thực tế đủ để xác minh ranh giới quan trọng**. Một unit test mock Room không chứng minh Room thật đã commit; một UI test bấm nút Save không chứng minh server đã ACK; và một bước test bị SKIPPED/NOT_RUN không được tính là PASS.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **unit test, integration test, UI/end-to-end test, contract test, smoke test, regression test** và tính chất **local JVM/device/simulator** độc lập với tên loại test.
2. Thiết kế test pyramid hoặc test portfolio dựa trên **rủi ro, tốc độ phản hồi và chi phí vận hành**, không áp một tỷ lệ cứng cho mọi dự án.
3. Chia pipeline thành **preflight → compile/static check → unit → integration → UI smoke → device matrix → release gate → publish** với điều kiện dừng rõ.
4. Chọn kiểm thử nào chạy ở **pre-commit, pull request, main, nightly, release candidate** và khi nào chạy song song.
5. Nêu đúng đầu vào/đầu ra mỗi stage: source SHA, toolchain, build variant, emulator image, test data, test result, logs và artifacts.
6. Chạy Android local unit tests bằng **Gradle variant tasks**, phân biệt thư mục **src/test** với **src/androidTest**.
7. Viết unit tests Kotlin có dependency injection, fake clock, fake repository, coroutine TestDispatcher và assertions có ý nghĩa nghiệp vụ.
8. Viết integration tests với **Room, network mock/contract, transaction/outbox, migration, WorkManager**, xác nhận dữ liệu thực thay vì chỉ kiểm mock.
9. Dùng **AndroidJUnitRunner, Espresso, Jetpack Compose UI tests, UI Automator** đúng phạm vi, hiểu Android Test Orchestrator và Gradle Managed Devices.
10. Chạy iOS unit/integration tests bằng **XCTest hoặc Swift Testing** theo Xcode version; dùng **XCUITest** cho luồng giao diện.
11. Dùng **xcodebuild test, build-for-testing, test-without-building, .xcresult, test plans** để tích hợp iOS vào CI riêng trên macOS.
12. Thiết kế fixtures có thể reset, backend giả/deterministic, database isolation, cấu hình offline, fake permissions và seed data không dùng dữ liệu khách hàng.
13. Lựa chọn thiết bị/OS/API matrix theo use case, tách **coverage của cấu hình** khỏi **số testcase**.
14. Chia shards và chạy parallel an toàn, không để tests dùng chung account/DB/port/file/device gây race.
15. Phát hiện **flaky tests**, kiểm retries, quarantine có TTL/owner và không dùng rerun PASS để che P0.
16. Dùng test reports **JUnit XML, Gradle HTML, Android instrumentation reports, .xcresult**; định nghĩa outcome PASS/FAIL/BLOCKED/NOT_RUN và lưu evidence.
17. Kiểm **code coverage, critical-path coverage, branch/condition coverage**, không xem một tỷ lệ line coverage là giấy chứng nhận an toàn.
18. Bảo vệ CI secrets, screenshot/video, logs, crash artifacts và dữ liệu thử nghiệm, đặc biệt khi chuyển tài khoản.
19. Thiết kế release gates cho dữ liệu offline, quyền truy cập, bảo mật, ký/phát hành và rollback.
20. Áp dụng ma trận 60 ca kiểm thử và ba bài FieldNotes độc lập có đáp án để tự đánh giá kế hoạch chạy test.

## 2. Phân loại theo *mục đích* khác phân loại theo *nơi chạy*

Một bài unit test có thể chạy trên JVM local, nhưng một integration test cũng có thể chạy trên JVM với in-memory implementation. Một UI test có thể chạy emulator hoặc simulator, nhưng **UI test không tự là end-to-end** nếu đã thay backend bằng fake.

| Lớp | Đối tượng kiểm | Môi trường thường dùng | Ưu điểm | Giới hạn |
|---|---|---|---|---|
| **Unit** | Hàm, policy, state reducer, use case | Android JVM, Swift Testing/XCTest | Nhanh, lỗi định vị tốt | Không chứng minh SDK/DB/network thực |
| **Component** | Presenter/ViewModel + collaborators/fakes | JVM hoặc test host | Kiểm logic của một thành phần | Có thể thiếu lỗi nối thật |
| **Integration** | Room DAO + migration, HTTP client + serialization, outbox + repository | JVM/Robolectric hoặc emulator/device; iOS XCTest host | Bắt lỗi ranh giới | Tốn fixture/setup |
| **Contract** | Client/server schema, request/response và phiên bản | Local mock, consumer/provider tests | Bắt API incompatibility | Không thay authz thực tại server |
| **UI** | Render, click, accessibility, navigation | Android instrumentation, iOS XCUITest | Bắt lỗi người dùng nhìn thấy | Chậm, nhạy lịch trình/thiết bị |
| **End-to-end** | App → backend test → storage test → response/ACK | Device/simulator + dedicated test backend | Xác minh một workflow thực | Đắt và khó cô lập hơn |
| **Performance/soak** | Launch, frame time, memory, battery, long-run | Thiết bị kiểm soát, tool chuyên biệt | Tìm regression phi chức năng | Không nên gộp vào mọi PR |

### 2.1. Không nhất thiết cần “UI test đủ mọi nút”

Logic tính trạng thái note, validation và retry nên có nhiều unit/component tests; Room transaction nên có integration tests; một vài UI critical paths như **login → lưu offline → thấy SavedLocally → reconnect → Synced** nên có smoke tests. Hãy tránh lặp lại cùng một logic ở 30 UI flows nếu một component/unit test đã kiểm tốt.

### 2.2. Phân biệt local và on-device trên Android

- **src/test/**: local JVM tests, không có runtime Android platform thực. Android API stubs có thể throw nếu gọi trực tiếp; dùng fake/Robolectric khi thật sự phù hợp.
- **src/androidTest/**: instrumented tests chạy emulator/device, có Android runtime, app/test APK, Instrumentation; thích hợp Room thật, permissions, lifecycle, Compose/Espresso.
- **Robolectric** có thể cho integration-style Android framework tests chạy trên JVM, nhưng không chứng minh behavior mọi Android OS/OEM.
- **Cloud physical device labs** tăng coverage thiết bị, nhưng cần chi phí, dữ liệu thử, quyền truy cập và báo cáo riêng.

### 2.3. Phân biệt iOS testing frameworks

- **Swift Testing** (Xcode 16+): hướng tới unit/integration tests bằng Swift hiện đại.
- **XCTest**: unit/integration/performance và hỗ trợ UI automation.
- **XCUITest / XCUIAutomation**: chạy luồng giao diện bằng XCTest UI testing framework.
- **Xcode test plans** chọn suites/configurations; **xcodebuild** thực thi trên macOS runner và xuất kết quả.
- Không dùng Gradle command để giả xcodebuild đã kiểm được Apple SDK, signing, iOS simulator hoặc xcresult.

## 3. Test pyramid theo rủi ro FieldNotes

~~~mermaid
flowchart BT
    U["Nhiều unit / component: state, validation, retry"]
    I["Ít hơn integration: Room, API client, outbox, migrations"]
    V["Một số UI smoke: save, restore, account switch"]
    E["Rất chọn lọc E2E/device/release: backend, permissions, lifecycle"]
    U --> I
    I --> V
    V --> E
~~~

Đây là **gợi ý phân bố**, không phải tỷ lệ bắt buộc 70/20/10. Chọn số lượng từ **risk register**: offline data loss, ghi sai account, thiếu server ACK, permission denial, process death, migration lỗi và màn hình không hỗ trợ accessibility.

### 3.1. Điểm kiểm trước UI

Nếu có function **NoteStatusReducer** thuần túy, hãy kiểm:
- Empty draft → Draft;
- DB commit thành công → SavedLocally;
- Outbox enqueue → PendingSync;
- HTTP timeout nhưng server chưa xác nhận → vẫn PendingSync;
- ACK đúng revision → Synced;
- ACK của revision cũ → không được đánh revision mới Synced;
- logout/account change → chặn cập nhật UI bằng session cũ.

Những transitions này là unit test tốt. Integration test xác nhận transaction **ghi note và outbox thực sự atomic**, UI test xác nhận **nhãn hiển thị và hành động**.

### 3.2. E2E tập trung ranh giới có hại

Thay vì kiểm mọi biểu tượng, ưu tiên workflows có hậu quả lớn: khôi phục phiếu sau process kill; USER-B không xem được ảnh USER-A; import file bị từ chối không tạo attachment; retry không nhân đôi mutation; trên máy thật app có thể yêu cầu camera/media permission đúng lúc.

### 3.3. Một checklist test case không là bằng chứng execution

**Planned ≠ discovered ≠ executed ≠ passed**. Nếu Gradle task trả UP-TO-DATE, cần phân tích tại sao; nếu test source set rỗng, task có thể SKIPPED. Một pipeline phải ghi **expected test count / discovered count / executed count / outcomes** và có gate cho required suites không chạy.

## 4. Kiến trúc testable cho FieldNotes

Một thiết kế dễ kiểm thử tách UI khỏi business rules và side effects:

~~~mermaid
flowchart TD
    UI["Compose / SwiftUI screen"] --> VM["ViewModel / state reducer"]
    VM --> UC["SaveNote use case"]
    UC --> REPO["NoteRepository interface"]
    REPO --> DB["Room / Core Data / SwiftData adapter"]
    REPO --> OUT["Outbox adapter"]
    OUT --> NET["HTTP client/backend"]
    VM --> CLOCK["Clock / coroutine scheduler"]
    TEST["Test fixtures + fakes"] --> UC
    TEST --> REPO
    TEST --> CLOCK
~~~

### 4.1. Fixture phải có quyền sở hữu rõ

- USER-A thuộc ORG-1, note N-102 revision 4.
- USER-B thuộc ORG-2, không được mở note N-102.
- Ảnh ATT-7 và PDF test là synthetic; không dùng ảnh khách thật.
- Fake backend trả deterministic 200/401/403/409/500/timeout, có thể điều khiển network offline/reconnect.
- Fake clock/scheduler cho phép đẩy thời gian mà không Thread.sleep.
- Mỗi test có namespace/database riêng; cleanup trong finally/tearDown.

### 4.2. Test doubles có vai trò khác nhau

| Loại | Mục đích | Cảnh báo |
|---|---|---|
| **Fake** | Implementation nhỏ có behavior hợp lý | Không chứng minh implementation thật |
| **Stub** | Trả dữ liệu cố định cho test | Dễ che side effects không được gọi |
| **Mock** | Verify expected calls/interactions | Quá nhiều interaction assertions làm brittle |
| **Spy** | Quan sát interactions với implementation thật | Có thể phụ thuộc timing |
| **Test container/backend** | Thử API/DB gần thực | Vẫn cần fixture/contract rõ |
| **Device emulator/simulator** | Chạy SDK/runtime | Vẫn khác hardware/OEM/network thực |

### 4.3. Không dùng production backend cho mọi PR

PR chạy từ contributors và CI logs có thể mở rộng quyền truy cập ngoài ý muốn. Dùng dedicated sandbox/ephemeral backend, test accounts, fixtures synthetic và credentials có scope thấp. Không dùng real bearer tokens hoặc customer notes để “cho giống thực tế”.

### 4.4. Phải định nghĩa oracle

Một test có kết quả **PASS** vì điều gì? Ví dụ “nhấn Save không crash” là oracle yếu; cần đọc lại database, kiểm outbox row, UI SavedLocally, và **không** có server ACK giả. Với import, oracle là file bytes validated và attachment owner đúng, không chỉ Snackbar xuất hiện.

## 5. Thiết kế các giai đoạn pipeline và điều kiện chuyển tiếp

Một pipeline nhiều stage giảm phản hồi chậm và giúp chỉ chạy tests đắt tiền sau khi đã qua kiểm tra giá rẻ. Tuy vậy, **stage gating** không có nghĩa mọi job nối hàng: unit suites, lint và static checks có thể chạy song song và tổng hợp qua quality gate.

~~~mermaid
flowchart TD
    S["Source commit / PR"] --> P["S0: Preflight + toolchain + secrets policy"]
    P --> B["S1: Compile / static analysis / test discovery"]
    B --> U["S2: Unit + component tests (parallel)"]
    U --> I["S3: Integration / contract tests"]
    I --> M["S4: UI smoke on emulator/simulator"]
    M --> N["S5: Device / OS matrix + critical E2E"]
    N --> G{"S6: Required gates + evidence complete?"}
    G -- "NO" --> BLOCK["Block merge / publish"]
    G -- "YES" --> REL["Protected signing + staged release"]
    REL --> OBS["Post-release monitoring + rollback"]
~~~

### 5.1. Stage matrix

| Stage | Thường chạy khi | Hoạt động/test | Khi fail |
|---|---|---|---|
| **S0 Preflight** | Mọi PR | Checkout SHA, wrapper, toolchain, dependency/secrets policy | Dừng downstream |
| **S1 Build/static** | Mọi PR | Compile, formatting/lint, type check, test discovery | Không chạy tests cần binary lỗi |
| **S2 Unit** | Mọi PR | Reducer, validation, mapping, coroutine decisions | Block merge |
| **S3 Integration** | PR trọng yếu và main | DB, API clients, offline/ACK, schema/contract | Block khi mandatory |
| **S4 UI smoke** | PR quan trọng/main | Launch, login, save offline, navigation | Block critical paths |
| **S5 Matrix/E2E** | Main, nightly, release | OS/API, devices, permissions, process death | Block candidate theo policy |
| **S6 Release** | Protected candidate | Tổng hợp gates, signing, artifact identity | Không publish nếu thiếu |
| **Post-release** | Canary rollout | Crash/ANR/backend error/rollback thresholds | Pause/rollback |

Đây là **lịch minh họa**. Thay đổi permission/authentication hoặc thanh toán có thể bắt buộc device tests ở mọi PR; performance soak có thể chạy nightly. Không hạ ngưỡng kiểm P0 chỉ vì runner không có emulator.

### 5.2. Song song nhưng có gate chung

~~~text
PR:
  static / lint ------------\
  unit :core:model ----------+--> merge-gate --> integration smoke
  unit :feature:notes -------/
  dependency/security scan -/

On main / release:
  Android device lab --\
  iOS simulator farm --+--> release-quality-gate
  Backend contract ----/
~~~

Một job bị hủy/timeout/không sinh report **không được tính PASS**. Tổng hợp theo **required check IDs**, không chỉ màu xanh từng job.

### 5.3. Fail fast vs collect-all

Nếu compile fail, UI tests không có binary hợp lệ để chạy. Nhưng khi nhiều unit suites chạy song song, thường nên thu đủ lỗi để điều tra. Chọn **fail fast** theo chi phí và sự phụ thuộc; chọn **collect-all** nếu muốn nhiều kết quả độc lập. Report phân biệt FAIL với BLOCKED/NOT_RUN do stage trước hỏng.

### 5.4. Build identity xuyên stage

Test PASS ở commit C không tự áp cho C+1. Tất cả reports cần **commit SHA, build ID, variant, runner OS, test framework, suite version**; không dùng report cũ từ branch khác để thay bằng chứng candidate.

### 5.5. Risk-based scheduling

PR đổi Room schema cần migration tests; PR đổi WorkManager cần offline integration; PR đổi camera permission cần OS device matrix; PR đổi localization cần accessibility/UI screenshot. Dùng mapping **feature → relevant suites** có kiểm soát; không chạy toàn bộ tùy hứng hoặc chỉ chạy tests cùng thư mục.

## 6. Android: source sets, test dependencies và Gradle tasks

Android Gradle Plugin tạo tasks theo variants; **unit** và **instrumented** tests tách theo source sets. Ví dụ giả định hai flavors **demo/production** và hai build types **debug/release**; phải xác minh tasks trên AGP/project thực.

### 6.1. Source sets

~~~text
app/src/main/kotlin/...           business code
app/src/test/kotlin/...           local JVM tests
app/src/androidTest/kotlin/...    instrumented tests
app/src/demo/...                  demo flavor data
app/src/production/...            production flavor
app/src/testDemo/...              optional flavor test sources
~~~

Local unit tests chạy JVM với framework stubs hoặc test doubles; instrumented tests chạy emulator/device có Android runtime, app/test APK và instrumentation runner. Các đường source sets biến thể còn tùy AGP version.

### 6.2. Gradle Kotlin DSL minh họa

~~~kotlin
// app/build.gradle.kts excerpt; aliases must exist in catalog.
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
    }
    testOptions {
        unitTests.isReturnDefaultValues = false
    }
}
dependencies {
    testImplementation(libs.junit4)
    testImplementation(libs.kotlinx.coroutines.test)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.rules)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
~~~

**Không phải build script hoàn chỉnh.** Alias phải định nghĩa trong libs.versions.toml, các dependencies phải tương thích AGP/Kotlin/Compose. Không bật Android stub default values để che tests gọi framework không có runtime.

### 6.3. Lệnh CI theo biến thể

~~~bash
# Run in a configured Android project; not executed here.
./gradlew :app:testDemoDebugUnitTest
./gradlew :app:testProductionDebugUnitTest
./gradlew :app:connectedDemoDebugAndroidTest
./gradlew :app:connectedProductionDebugAndroidTest
./gradlew :app:assembleDemoDebug :app:lintDemoDebug
~~~

connectedAndroidTest cần thiết bị/emulator đang kết nối. Task variants chỉ tồn tại khi plugin tạo. Có thể dùng **./gradlew tasks --all** trên project thật để kiểm tên, và nhớ testBuildType selection có thể ảnh hưởng variants instrumented.

### 6.4. Test discovery và zero tests

Source set sai hoặc filter rỗng khiến **NO-SOURCE/SKIPPED/0 executed** nhưng pipeline có thể vẫn thành công theo cấu hình. CI nên kiểm expected test IDs/count, fresh report timestamp/build ID, discovered/executed/skipped/failed và fail nếu required suite rỗng.

### 6.5. Filtering không thay full suite

~~~bash
./gradlew :app:testDemoDebugUnitTest --tests '*NoteStateReducerTest'
~~~

Filter hữu ích để tái hiện lỗi; không được dùng một test có filter rồi báo cả unit suite đã PASS. Instrumented test filtering dùng APIs/arguments khác, theo runner/AGP version.

## 7. Unit tests Kotlin: kiểm state nghiệp vụ không cần thiết bị

Một pure function nên có test xác nhận output/invariant thay vì chỉ mock verify function đã được gọi. Bắt đầu bằng trạng thái đồng bộ note, vốn dễ có bug user-visible khi offline.

### 7.1. Reducer thuần Kotlin

~~~kotlin
enum class SyncStatus {
    Draft, SavedLocally, PendingSync, Synced
}
sealed interface NoteEvent {
    data object LocalCommit : NoteEvent
    data object OutboxQueued : NoteEvent
    data class ServerAck(val revision: Int) : NoteEvent
}
data class NoteState(
    val revision: Int,
    val status: SyncStatus
)
fun reduceNoteState(
    state: NoteState,
    event: NoteEvent
): NoteState = when (event) {
    NoteEvent.LocalCommit ->
        state.copy(status = SyncStatus.SavedLocally)
    NoteEvent.OutboxQueued ->
        state.copy(status = SyncStatus.PendingSync)
    is NoteEvent.ServerAck ->
        if (event.revision == state.revision)
            state.copy(status = SyncStatus.Synced)
        else state
}
~~~

Đây là mô hình rút gọn, dùng Kotlin version hỗ trợ **sealed interface/data object**; chưa mô tả conflict/rollback. Bất biến: **ACK revision cũ không được đánh revision mới Synced**.

### 7.2. JUnit test

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteReducerTest {
    @Test
    fun staleAckDoesNotSyncCurrentRevision() {
        val before = NoteState(4, SyncStatus.PendingSync)
        val after = reduceNoteState(
            before, NoteEvent.ServerAck(3)
        )
        assertEquals(SyncStatus.PendingSync, after.status)
    }

    @Test
    fun matchingAckSyncsCurrentRevision() {
        val before = NoteState(4, SyncStatus.PendingSync)
        val after = reduceNoteState(
            before, NoteEvent.ServerAck(4)
        )
        assertEquals(SyncStatus.Synced, after.status)
    }
}
~~~

Hai tests chứng minh reducer chứ không chứng minh server đã commit hay Room đã lưu ACK; cần integration/contract tests.

### 7.3. Oracle yếu và mạnh

| Yếu | Mạnh hơn |
|---|---|
| Không crash khi gọi save | Result đúng và chưa Synced trước ACK |
| Mock upload được gọi một lần | Same operation ID, không duplicate business mutation |
| Snackbar xuất hiện | Durable DB note + outbox đã commit |
| HTTP giả trả 200 | Parsed ACK revision/account phù hợp |
| Button visible | User đúng quyền, action có kết quả và không leak |

### 7.4. Parameterized tests

Dùng table-driven tests kiểm nhiều cặp state/event, boundary values, stale revision, duplicate retries. Đặt names ổn định để CI không gộp nhầm; parameters trong reports phải là **synthetic data**, không note riêng tư.

### 7.5. Không over-mock integration boundary

Mock repository trả success ngay khi gọi save có thể che Room rollback. Tách unit (use case phản ứng đúng result), integration (DB thật commit/rollback) và UI (state/nhãn sau commit được hiển thị đúng).

## 8. Coroutines, fake clock và asynchronous tests

Async code có debounce, retry, lifecycle cancellation và network timeouts. **Thread.sleep(2000)** dễ flaky; dùng **kotlinx-coroutines-test** cùng **TestCoroutineScheduler/TestDispatcher** khi kiểm logic thuần.

### 8.1. Virtual time

~~~kotlin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class DebounceTest {
    @Test
    fun virtualTimeMakesDelayDeterministic() = runTest {
        val values = mutableListOf<Int>()
        val job = launch {
            delay(1_000)
            values.add(1)
        }

        testScheduler.advanceTimeBy(999)
        testScheduler.runCurrent()
        assertEquals(emptyList<Int>(), values)

        testScheduler.advanceTimeBy(1)
        testScheduler.runCurrent()
        assertEquals(listOf(1), values)
        job.join()
    }
}
~~~

Cần version kotlinx-coroutines-test tương thích. Virtual time chỉ điều khiển coroutines gắn **scheduler này**, không thay Android JobScheduler/WorkManager thật, network stack hay server clock. Với ViewModel dùng Dispatcher.Main, inject dispatcher hoặc dùng Main dispatcher test rule.

### 8.2. Cancellation và race

- ViewModel clear → không update UI cũ.
- A logout/B login trong lúc authorize N-102 → response A bị bỏ.
- Timeout/retry → cùng business operation ID, không suy số commit từ số attempts.
- Task bị cancel giữa DB transaction → database vẫn nhất quán.
- Double tap Save → quy tắc idempotency/duplicate prevention.
- Screen lifecycle thay đổi → đúng coroutine scope cleanup.

### 8.3. Test scheduler không thay device

Một unit test không thể mô phỏng OS battery saver, process death hay background constraints chỉ bằng advanceTimeBy. Các trường hợp đó thuộc device/integration tests; không bỏ lỗi device chỉ vì unit coroutines PASS.

### 8.4. Không chia sẻ mutable singleton trong parallel tests

Tạo fake clock/repository, temp directories và coroutine scopes per test. Tránh static state, shared file/port và preferences còn sót từ test trước. Cần test isolation trước khi nâng concurrency.

## 9. Integration tests: Room database, transaction và migration

Integration test kiểm **hai hay nhiều component thật nối với nhau**. Với FieldNotes, cần xác nhận **note + outbox ghi atomic**, foreign keys, migration schema, owner queries và đọc lại sau mở DB. Room integration tests phù hợp instrumentation; một số chạy JVM/Robolectric khi framework support được kiểm.

### 9.1. Room in-memory database cho DAO test

~~~kotlin
@RunWith(AndroidJUnit4::class)
class NoteDaoIntegrationTest {
    private lateinit var db: FieldNotesDatabase

    @Before
    fun setup() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            FieldNotesDatabase::class.java
        ).allowMainThreadQueries().build()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun noteQueryIsScopedToAccount() = runTest {
        // Insert synthetic notes into REAL DAO for ORG-1/ORG-2.
        // Query for USER-B; assert no ORG-1 N-102 rows.
        // Include actual assertions before adding CI gate.
    }
}
~~~

**Đây là skeleton, không phải test PASS nguyên trạng**: FieldNotesDatabase/DAO/entities và fixture assertions chưa định nghĩa. Chế độ allowMainThreadQueries chỉ dành cho isolated test, không dùng production. Không tính một test chỉ chứa comment mà không assert là validation đạt.

### 9.2. Transaction là điểm cần tích hợp

~~~text
Desired:
  BEGIN
  INSERT note N-102 revision 4 for ORG-1
  INSERT outbox UP-102-4 with matching owner/revision
  COMMIT both, or ROLLBACK both

Failure injection:
  after first write, throw
  -> reopen/query real DB
  -> no partial note and no orphan outbox entry
~~~

Phải đọc DB thật sau commit/rollback, kể cả constraint/cancellation. Mock repository save trả success không chứng minh atomic transaction.

### 9.3. Room migration tests

Tạo DB phiên bản cũ bằng tooling/schema export, migrate tới schema mới, đọc lại notes/outbox/attachments. Kiểm owner/revision/foreign keys/indexes/defaults và resume sync. **In-memory DB không thay on-disk migration/restart test**. Nếu người dùng có thể giữ app version cũ lâu, cần kiểm upgrade nhiều version, không chỉ n-1.

### 9.4. DB test isolation

Tên DB riêng per test, close handles trong teardown; persistence tests dùng on-disk DB, đóng rồi mở lại instance mới. Không chia sẻ DB/static Room singleton khi chạy parallel shards. Test reset không xóa dữ liệu ngoài scope của fixture.

### 9.5. Local cache và tenant scoping

Backend deny USER-B đọc N-102 đúng nhưng app vẫn có thể leak thumbnail ATT-7 từ cache A. Kiểm DAO owner query, cache partition/logout cleanup tại integration và UI no-flash test.

## 10. Integration tests: HTTP client, serialization và API contract

FieldNotes gọi API gửi note revisions, nhận server ACK. Test Retrofit/OkHttp hoặc URLSession cần kiểm **request method/path/body schema, response mapping, idempotency, retry và auth failure** mà không phụ thuộc production network.

### 10.1. Android MockWebServer skeleton

~~~kotlin
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Test

class UploadApiContractTest {
    @Test
    fun requestUsesStableOperationId() {
        MockWebServer().use { server ->
            server.enqueue(
                MockResponse()
                    .setResponseCode(200)
                    .setBody(
                        """{"operationId":"UP-102-4","revision":4}"""
                    )
            )
            server.start()

            // Construct REAL HTTP client with server.url("/")
            // Upload with a synthetic identity.
            // Assert recorded HTTP method, path, JSON, op ID.
            // Assert parsed ACK revision=4.
        }
    }
}
~~~

**Sơ đồ minh họa chưa có client/requests/assertions**, không phải test có thể PASS; API schema dự án không được cung cấp. Kiểm OkHttp/MockWebServer versions tương thích. Một fake HTTP 200 không chứng minh server thật hoạt động; thêm provider/consumer contract tests và dedicated test backend.

### 10.2. Response fixtures

| Fixture | Expected |
|---|---|
| 200/201 ACK rev 4 | Chấp nhận đúng schema và operation |
| 200 ACK rev 3 | Không đánh rev 4 Synced |
| 401 | Authentication error, không log token |
| 403 | Authorization denied, không leak content A |
| 409 | Conflict policy, không overwrite âm thầm |
| 500 | Retry theo budget, không tạo operation ID mới |
| Timeout sau server commit | Retry cùng ID, eventual ACK idempotent |
| Malformed JSON/oversized body | Typed error, không crash hoặc OOM |

### 10.3. Contract giữa các team

Client mock kiểm client theo giả định; server còn phải được kiểm bằng **contract tests** hoặc integration thật trên ephemeral backend. Khi contract thay, chạy backward-compatibility/schema version tests trước release. Server phải kiểm object-level authorization; client có thể bị bypass.

### 10.4. Offline không cần tắt Wi-Fi mỗi PR

Dùng network fake/interceptor hoặc MockWebServer disconnect/timeout behavior. Trên device matrix, thêm airplane mode và background restrictions nếu yêu cầu. **Never sent**, **sent but ACK lost**, **backend committed** là ba trạng thái khác nhau, cần oracles riêng.

### 10.5. Bảo vệ test artifacts

Recorded request, screenshots và CI logs có thể chứa tokens và attachments. Dùng synthetic data, redact logs, giới hạn retention. Một test PASS mà CI upload real customer data vẫn là security failure.

## 11. WorkManager và đồng bộ offline trong integration tests

FieldNotes dùng outbox lưu bền để upload lại sau mất mạng. Unit test có thể kiểm tính toán backoff; **integration test phải kiểm worker, DB và HTTP adapter kết hợp**, còn device test cần kiểm background restrictions theo Android OS.

### 11.1. Không coi worker SUCCESS là server ACK

Một Worker trả Result.success() có thể nghĩa tác vụ chạy xong, **không tự chứng minh backend đã commit đúng revision**. Chỉ chuyển note sang Synced khi có ACK đã xác thực và DB cập nhật bền vững. Worker retry theo constraints phải giữ **stable operation ID**, không tạo một mutation mới sau timeout.

### 11.2. WorkManager Test Library

AndroidX WorkManager có **TestListenableWorkerBuilder** và **WorkManagerTestInitHelper/TestDriver** cho những loại kiểm thử thích hợp. Dùng chúng để chạy worker với injected repository/network và điều khiển delay/constraints theo khả năng của test APIs, thay vì chờ scheduler nhiều phút.

~~~kotlin
// Illustrative test outline, not a runnable full test.
@Test
fun retryKeepsSameOutboxOperation() = runTest {
    // Seed durable outbox UP-102-4 for USER-A.
    // Inject synthetic HTTP client: timeout, then ACK.
    // Build/test the Worker using WorkManager testing APIs.
    // Assert requests use same UP-102-4.
    // Assert local note is PendingSync before matching ACK.
    // Assert DB records ACK and then status Synced.
}
~~~

Không để TODO-only test lên CI để tăng “test count”; đoạn trên là checklist chuyển thành code thật. Khi test Worker bằng test builder, vẫn phải có một vài instrumented tests của **WorkManager scheduling** trên Android runtime vì test helper không thay hoàn toàn JobScheduler/power/background limits.

### 11.3. Các tình huống quan trọng

| Fault | Expected |
|---|---|
| Không có network | Note đã commit local, outbox pending |
| HTTP 500 | Retry/backoff có limit, không mất outbox |
| Timeout sau commit server | Retry same operation ID, server dedupe |
| ACK revision cũ | Giữ revision mới PendingSync |
| Process killed giữa upload | Durable outbox được khôi phục |
| Account A logout/B login | Không upload dữ liệu A bằng B token |
| Device low storage | Không báo SavedLocally nếu transaction fail |
| Constraints bị thay | Worker không vi phạm network/battery policy |

### 11.4. Kiểm business outcome bên ngoài worker

Một integration test cần assert **database readback + HTTP request log synthetic + eventual server state**. Nếu chỉ assert worker.run() trả success thì thiếu cả owner scoping lẫn ACK semantics.

### 11.5. Đúng tầng kiểm thử tác vụ nền

- Unit: policy chọn Result.retry/Result.failure từ typed error.
- Integration: WorkManager/DB/client adapter với TestDriver.
- Device/system: process death, battery optimization, Doze/OS background behavior; chạy nightly/release.
- E2E: backend thực test và idempotent commit, owner authorization.

## 12. Android Instrumentation, runner, app state và isolation

**AndroidJUnitRunner** thực thi tests trong môi trường Android trên emulator/thiết bị. Nó thích hợp để kiểm Android framework lifecycle, permissions, Room hoặc UI. Đầu vào gồm **app APK, test APK, runner, device API level và test fixtures**.

### 12.1. Điều kiện trước khi bắt đầu

- Device/emulator online và đúng API/ABI, đủ disk/RAM.
- Test runner được khai đúng trong Gradle.
- App/test APKs tương ứng với cùng commit/variant.
- Hệ thống có quyền cài app/test package, cấp/reset permission theo script.
- Timezone/locale/animation settings theo test policy.
- User data trong emulator sạch hoặc được seed rõ.

Không có thiết bị thì instrumented suite **BLOCKED/NOT_RUN**, không thể coi từ unit test PASS là thay thế.

### 12.2. Android Test Orchestrator

Android Test Orchestrator có thể chạy mỗi test trong **một instrumentation invocation riêng**, giúp cách ly static state và crashes. Cấu hình **clearPackageData** xóa app data giữa tests khi bật. Điều này tốt cho unit-of-test isolation nhưng **không tương thích với test muốn giữ DB xuyên các test methods**; loại persistence test đó phải tự tổ chức toàn bộ sequence trong một test riêng.

~~~kotlin
// AGP-version-dependent excerpt; check official docs.
android {
    defaultConfig {
        testInstrumentationRunner =
            "androidx.test.runner.AndroidJUnitRunner"
        testInstrumentationRunnerArguments[
            "clearPackageData"
        ] = "true"
    }
    testOptions {
        execution = "ANDROIDX_TEST_ORCHESTRATOR"
    }
}
dependencies {
    androidTestUtil(libs.androidx.test.orchestrator)
}
~~~

Các API names/aliases có thể khác theo AGP version; copy vào dự án thật chỉ sau khi kiểm official compatibility và runner implementation. Orchestrator **không thay** việc tự cleanup external services, Firebase test backend hoặc SharedPreferences bên ngoài app.

### 12.3. Kết quả Android device tests

Thu instrumented test reports, app/device logs đã redacted, screenshots khi test fail và diagnostics có build/device metadata. Một crash của app có thể gây test failure; Orchestrator giúp các tests khác vẫn chạy, nhưng fail đó vẫn cần triage, không bị bỏ qua.

### 12.4. Quyền thiết bị thay đổi theo OS

Định nghĩa permission fixture với trạng thái **granted / denied / limited khi applicable / don't ask again / revoked**, dùng test APIs/phương pháp OS hỗ trợ. Không tự giả permission dialog của mọi Android API level giống nhau. Một test trên Android 13 không chứng minh behavior Android 15+ khi permission/notification rules đã thay.

### 12.5. Tái lập test environment

Emulator snapshots giúp bắt đầu nhanh nhưng không đảm bảo app data sạch trừ khi reset đúng. Có thể dùng fresh snapshots, Orchestrator, app data clearing hoặc emulator reset theo suite contract. State khác biệt cần là **explicit test input**, không phụ thuộc trước đó ai dùng máy.

## 13. Android UI test: Compose, Espresso và UI Automator

UI tests nên kiểm **hành vi người dùng và accessibility semantics**, không dựa vào pixel tọa độ dễ đổi khi màn hình/locale thay. Công cụ phù hợp phụ thuộc UI stack.

### 13.1. Chọn công cụ đúng phạm vi

| Công cụ | Thích hợp | Giới hạn |
|---|---|---|
| **Compose Testing APIs** | Semantics tree, click, state của Compose UI | Không tự giải quyết system permission dialog |
| **Espresso** | Android View widgets và một số hybrid flows | Không tự điều khiển app ngoài hệ thống |
| **UI Automator** | System UI, permission dialogs, multi-app flows | Test dễ bị ảnh hưởng OEM/OS |
| **Screenshot/snapshot** | Visual regression | Không chứng minh business side effects |
| **Accessibility tests** | Roles, labels, content descriptions, focus | Không thay kiểm bằng người dùng thực |

### 13.2. Compose test minh họa

~~~kotlin
@get:Rule
val composeRule = createAndroidComposeRule<MainActivity>()

@Test
fun savingOfflineShowsLocalState() {
    // Launch with deterministic fake backend reporting offline.
    composeRule.onNodeWithTag("note-editor-save")
        .performClick()
    composeRule.onNodeWithText("Đã lưu trên thiết bị")
        .assertIsDisplayed()
    // Also assert through repository/DB test hook
    // that note + outbox commit actually succeeded.
}
~~~

Đoạn code cần đúng imports, test rule và MainActivity/demo backend injection. **Test tag** nên là contract ổn định được review, không gắn tùy tiện vào dữ liệu khách. UI text có localization nên nhạy; khi cần dùng semantics/tag được thiết kế phù hợp, đồng thời vẫn kiểm accessibility labels thật.

### 13.3. Không test bằng sleep cố định

Compose có test clock/idling utilities; Espresso có synchronization/idling resources; XCUITest có expectation/waitForExistence. Dùng **chờ điều kiện**, không chờ 3 giây rồi hy vọng. Nếu backend fake không phát trạng thái ready, test phải fail với timeout rõ, không loop mãi.

### 13.4. Chọn E2E đường quan trọng

Một smoke workflow:
1. Đăng nhập USER-A sandbox.
2. Tạo note N-102, mất network.
3. Nhấn Save, thấy SavedLocally.
4. Kill/relaunch, note vẫn tồn tại từ DB.
5. Reconnect, đợi ACK rev 4.
6. Chuyển tài khoản B, không thấy nội dung A.

Không nên nhét cả sáu bước vào một UI test rất dài trên mọi PR nếu các phần đã được kiểm tốt ở integration; chạy critical scenario đầy đủ trong nightly/release để xác nhận phối hợp.

### 13.5. Device animation, font scale, orientation

UI tests cần có matrix thiết bị/locale/dark mode/font scale phù hợp. Tắt animations để giảm flakiness cho một số smoke tests, nhưng vẫn cần ít nhất một workflow thử animation/accessibility khi đó là risk. Test chỉ trên màn nhỏ/portrait không đảm bảo tablet/foldable landscape.

## 14. Gradle Managed Devices, Firebase Test Lab và test matrix

AGP hỗ trợ **Gradle Managed Devices** để quản lý emulator hoặc remote devices qua cấu hình build cho instrumented tests. Nó có thể provision/start/test/tear down thiết bị phù hợp, giúp CI không phụ thuộc một emulator đã tồn tại. Tùy AGP/plugin, hỗ trợ remote physical devices và API min có giới hạn riêng; kiểm docs version trước khi dùng.

### 14.1. Ví dụ DSL thiết bị ảo

~~~kotlin
// Illustrative AGP DSL excerpt; API and aliases depend on version.
android {
    testOptions {
        managedDevices {
            localDevices {
                create("pixelApi35") {
                    device = "Pixel 6"
                    apiLevel = 35
                    systemImageSource = "aosp"
                }
            }
        }
    }
}
~~~

Tên device và API image phải **có sẵn và được support trên CI**; không phải một cấu hình universal. AGP tasks có thể mang tên như **pixelApi35DebugAndroidTest** hoặc group task theo variant; chạy Gradle tasks list để xác nhận. Emulator CI yêu cầu hardware acceleration/virtualization resources; thiếu image hoặc hypervisor thì report **BLOCKED_INFRA**, không coi test PASS.

### 14.2. Phân lớp matrix

| Trục | Ví dụ | Vì sao |
|---|---|---|
| **OS/API** | min supported, common, latest supported | Permission/background behaviors |
| **CPU/ABI** | arm64/other supported | Native/library compatibility |
| **Device class** | phone, tablet, foldable | Adaptive UI |
| **Locale/font** | vi/en, normal/large | Accessibility/layout |
| **Network** | online/offline/slow | Outbox/retry |
| **App variant** | demoDebug, productionRelease-like | Config/shrinker differences |

Không lấy mọi tích Cartesian nếu chi phí quá lớn; chọn **pairwise/risk-weighted** coverage và ít nhất critical E2E trên những cấu hình rủi ro cao. Đừng đổi thiết bị giữa test rồi so screenshot pixel giống nhau khi DPI/font khác.

### 14.3. Emulator khác hardware

Emulator tests có độ ổn định và chi phí tốt hơn cho PR; physical device cần cho camera, Bluetooth, biometrics, thermal/battery và OEM differences. Dùng cloud lab hoặc device farm có version/policy rõ, test data isolation và cleanup.

### 14.4. Matrix completion

Nếu 5/6 device configurations chạy PASS và một config timeout trước test start, **matrix không 100% PASS**. Báo PASS=5, BLOCKED=1, expected configurations=6. Một key release có thể được phép exception theo governance, nhưng không đổi BLOCKED thành PASS.

## 15. Android test reports, JUnit XML và coverage

Gradle JVM Test tasks tạo kết quả XML/HTML; Android instrumentation tạo reports theo AGP/provider. Cần **collect sau mỗi job kể cả khi test fail**, nhưng report upload không làm mất exit code failure.

### 15.1. Phân biệt test count, test case và run attempts

Một test retry 3 lần không trở thành 3 test cases mới. Dashboard nên hiển thị:
- Unique discovered tests;
- Unique executed tests;
- Attempts (including retries);
- Passed on first attempt;
- Failed all attempts;
- Flaky passed on retry;
- Skipped/blocked/not run.

Không lấy tổng attempts làm denominator cho “coverage” rồi báo sai tỷ lệ.

### 15.2. JUnit XML có thể chứa logs

Gradle JUnit XML có thể chứa System.out/System.err theo cấu hình; đừng in token, email, note text hoặc private file paths. Khi cần giảm PII, dùng typed safe logs và cấu hình report phù hợp. **Tắt XML stdout không sửa việc secret vẫn nằm trong runner console/crash dumps**.

### 15.3. JaCoCo/coverage là tín hiệu bổ sung

Kiểm branch/line coverage cho core logic và trend theo module, đặt minimum hợp lý nếu policy cần. Một dòng được thực thi **không đảm bảo đã assert đúng**; code 100% line coverage vẫn có thể truy cập trái quyền hoặc mất outbox. Ưu tiên risk-based assertions và mutation/contract tests tại các boundary nhạy cảm.

### 15.4. Artifact directories không giống nhau cho mọi AGP

Phần lớn Gradle JVM XML nằm dưới **build/test-results/**, HTML dưới **build/reports/tests/**, instrumented/managed device reports ở vị trí do AGP/provider quyết định. Dùng Gradle task/report config hoặc CI discovery đã xác minh; không hardcode một glob rồi mặc định không thấy file nghĩa test PASS.

### 15.5. Trạng thái kết quả là product contract

Nếu một test FAIL, job phải có non-zero signal/gate tương ứng; report attachment vẫn được upload qua finally/always branch. Nếu compile fail trước khi tests khởi chạy, ghi **BLOCKED_BY_BUILD**. Nếu simulator không boot, ghi **BLOCKED_INFRA**. Không tô xanh vì “bước upload results chạy thành công”.

## 16. iOS: XCTest, Swift Testing và phân tầng trên Xcode

Android dùng Gradle/AGP, còn iOS cần **Xcode, Apple SDK, test targets/schemes, simulator/thiết bị và signing**. Taxonomy chia sẻ được, nhưng **command, runner và artifact format** không thể tráo đổi.

### 16.1. Chọn framework

| Loại | Apple framework/tool | Ví dụ |
|---|---|---|
| Unit | Swift Testing (Xcode 16+) hoặc XCTest | NoteStatusReducer, validation |
| Integration | Swift Testing/XCTest + DB/network | Core Data/SwiftData, URLSession |
| UI | XCTest + XCUIAutomation/XCUITest | Login, save, navigation |
| Performance | XCTest metrics, Instruments | Launch, CPU, memory |
| CI | xcodebuild + test plans + xcresult | macOS runner |

Swift Testing hỗ trợ unit/integration bằng Swift; XCTest vẫn là framework cốt lõi cho UI automation. Kiểm Xcode version và deployment target; không ép Swift Testing trên toolchain cũ.

### 16.2. Unit test Swift Testing

~~~swift
import Testing

enum SyncState: Equatable {
    case draft, savedLocally, pendingSync, synced
}

func applyServerAck(
    currentRevision: Int,
    ackRevision: Int,
    state: SyncState
) -> SyncState {
    ackRevision == currentRevision ? .synced : state
}

@Test
func staleAckDoesNotMarkRevisionSynced() {
    let result = applyServerAck(
        currentRevision: 4,
        ackRevision: 3,
        state: .pendingSync
    )
    #expect(result == .pendingSync)
}
~~~

Đây là pure reducer chưa có DB/backend. XCTestCase/XCTAssertEqual có thể kiểm tương đương; unit tests không tự chứng minh VoiceOver focus, iCloud provider hoặc background URLSession.

### 16.3. Dependency injection

Dùng protocols Clock, Gateway, LocalStore, Repository để tránh URLSession.shared/Date() trực tiếp trong use cases khi cần fake. Integration mới kiểm implementation thật, unit test chỉ kiểm business logic và typed errors.

### 16.4. Target discovery

Scheme có thể build app nhưng không chạy test target. CI phải kiểm test plan/suite IDs, discovered/executed counts, Xcode version, simulator destination và result bundle của current run.

## 17. iOS async tests: actors, cancellation và deterministic time

Swift concurrency có async/await, Tasks, actors và cancellation; test bị race khi dùng Task.sleep cố định hoặc callback muộn sau logout.

### 17.1. XCTest async example

~~~swift
import XCTest

final class NoteSyncTests: XCTestCase {
    func testStaleAckDoesNotSync() async throws {
        let output = applyServerAck(
            currentRevision: 4,
            ackRevision: 3,
            state: .pendingSync
        )
        XCTAssertEqual(output, .pendingSync)
    }
}
~~~

Test target phải nhìn thấy SyncState/applyServerAck. Chỉ có từ khóa async không đủ kiểm concurrency: phải schedule/cancel tasks và assert sau asynchronous boundaries.

### 17.2. Clock và timeout

Sử dụng injected clock/virtual delays khi có thể, thay Task.sleep hardcode. Nếu đợi fake backend, đặt bounded timeout và chẩn đoán missing response. Thư viện dùng real clock ngoài fake clock vẫn có thể gây flaky.

### 17.3. Actor isolation và lifecycle

SwiftUI state thường ở MainActor; test phải tôn trọng isolation. A logout/B login trong lúc fetch N-102 → response A không được mutate UI B. Test file import cancellation, background transitions và token expiry.

### 17.4. Không dùng sleep để chữa flake

Nếu test đôi khi fail trên macOS runner bận CPU, kiểm synchronization, predicates, actor scheduling và fixture isolation. Tăng timeout theo evidence khi cần, không dùng fixed sleeps vô cớ.

## 18. iOS integration: persistence, URLSession và backend contract

### 18.1. Persistence tests

Core Data/SwiftData: in-memory store cho query/owner logic; on-disk temporary store cho restart/migration. Tests parallel dùng store names/paths riêng, cleanup và không chia sẻ singleton.

### 18.2. URLProtocol stub cho URLSession

~~~swift
import Foundation

final class StubURLProtocol: URLProtocol {
    override class func canInit(
        with request: URLRequest
    ) -> Bool { true }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest { request }

    override func startLoading() {
        let data = Data(
            """
            {"operationId":"UP-102-4","revision":4}
            """.utf8
        )
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: 200,
            httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(
            self, didReceive: response,
            cacheStoragePolicy: .notAllowed
        )
        client?.urlProtocol(self, didLoad: data)
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}
~~~

Đây là **test fixture**, không phải production. Dùng URLSessionConfiguration.ephemeral với protocolClasses riêng; force unwrap chỉ phù hợp fixture đã kiểm, không dùng với URL người dùng. Stub response này chưa tự assert client đã gọi đúng request.

### 18.3. Assert đúng integration

- URLRequest method/path/headers/operation ID đúng.
- JSON parser trả typed revision và owner.
- ACK rev 3 không đánh rev 4 Synced.
- 401/403 không log secret và không render cache A cho B.
- Retry giữ idempotency ID.
- Malformed JSON trả error, không crash.
- Test artifacts không có raw user content/token.

### 18.4. File and iCloud providers

UIDocumentPicker, NSItemProvider/security-scoped URL, iCloud Drive có permissions/lifecycle/offline behavior riêng; cần device/simulator tests, không giả chúng đã được kiểm bởi Linux job.

### 18.5. Contract không tự đúng vì URLProtocol trả 200

Fake kiểm client theo fixture; backend thực phải có consumer/provider contract tests hoặc sandbox integration với synthetic accounts, ACL và idempotency logic. Không thay thế server authorization tests bằng URLProtocol stub.

## 19. XCUITest: kiểm luồng giao diện iPhone/iPad

XCUITest tương tác với accessibility tree. Ưu tiên **accessibility identifiers và trạng thái UI** thay cho tọa độ pixel dễ đổi khi thiết bị/locale/font size thay.

### 19.1. UI test skeleton

~~~swift
import XCTest

final class FieldNotesUITests: XCTestCase {
    func testOfflineSaveShowsLocalStatus() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-ui-testing",
            "-fake-backend-offline"
        ]
        app.launch()

        let save = app.buttons["note-save"]
        XCTAssertTrue(
            save.waitForExistence(timeout: 10)
        )
        save.tap()

        let status = app.staticTexts["note-status-local"]
        XCTAssertTrue(
            status.waitForExistence(timeout: 10)
        )
        // Verify durable database state separately.
    }
}
~~~

Các launch arguments, IDs và fake backend injection là **giả định test-only** của FieldNotes, không được thành backdoor bypass authorization trong production. Text visible không chứng minh note/outbox đã commit.

### 19.2. UI oracles quan trọng

- Form validation, focus order, accessibility labels đúng.
- Tạo note offline, thấy SavedLocally rồi restart còn dữ liệu thật.
- Reconnect, chỉ thấy Synced sau ACK đúng revision.
- USER-B không thấy N-102/ATT-7 của USER-A, kể cả 100 ms trước API 403.
- Picker cancel/permission deny không làm mất draft.

### 19.3. Chờ điều kiện

Dùng waitForExistence, NSPredicate expectations/framework waits, không Thread.sleep hoặc Task.sleep cố định. Timeout có thể do app bug, backend fake chưa ready hoặc simulator quá tải; cần triage trước khi tăng ngưỡng.

### 19.4. OS dialogs và device differences

Photos limited access, camera permission, push notification dialogs và biometric prompts thay đổi theo iOS version. Test OS-specific behavior qua APIs phù hợp; simulator không chứng minh mọi hardware/thermal/storage restrictions.

### 19.5. Accessibility và localization

Test Dynamic Type, VoiceOver labels/hints, vi/en, orientation/dark mode. Accessibility identifiers tốt cho automation nhưng không thay labels người dùng thực sự nhìn hoặc được screen reader đọc.

## 20. Xcodebuild, test plans và xcresult trong CI

iOS cần **macOS runner với Xcode và simulator runtime**. xcodebuild có actions **test, build-for-testing, test-without-building**. Mỗi report gắn scheme, destination, toolchain và source SHA.

### 20.1. Commands ví dụ

~~~bash
# Inspect schemes and available simulators on macOS.
xcodebuild -list -project FieldNotes.xcodeproj
xcrun simctl list devices available

# Replace SIMULATOR_UDID with an actual available ID.
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID' \
  -resultBundlePath './results/FieldNotes-PR.xcresult'
~~~

Project/scheme/UDID là placeholders. Đường dẫn xcresult phải là nơi ghi output mới theo run, parent dir chuẩn bị sẵn; không lấy result cũ. Runner Linux/Windows không có Apple SDK/Xcode.

### 20.2. Build-for-testing và test-without-building

~~~bash
xcodebuild build-for-testing \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID' \
  -derivedDataPath './DerivedData'

xcodebuild test-without-building \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID' \
  -derivedDataPath './DerivedData' \
  -resultBundlePath './results/FieldNotes-UI.xcresult'
~~~

DerivedData/test products phải cùng commit/toolchain/destination, không reuse từ branch khác. Khi sharding, test products phải được chuyển với identity/signing/version phù hợp. Xcode Cloud cũng tách build-for-testing và test-without-building.

### 20.3. Test Plans

~~~bash
xcodebuild -scheme FieldNotes -showTestPlans
xcodebuild test \
  -project FieldNotes.xcodeproj \
  -scheme FieldNotes \
  -testPlan Smoke \
  -destination 'platform=iOS Simulator,id=SIMULATOR_UDID' \
  -resultBundlePath './results/FieldNotes-Smoke.xcresult'
~~~

Test plan Smoke phải có thật; không tự fallback sang full suite. CI ghi plan/config, expected testcase counts và result identity.

### 20.4. Result bundle privacy

File .xcresult có logs/screenshots/attachments/video tùy config. Chỉ dùng fixtures synthetic và access control/retention/redaction. Result bundle tồn tại không đồng nghĩa tests PASS; cần parse summary qua Xcode/xcresulttool phù hợp.

### 20.5. Parallel và simulator clones

Xcode có parallel testing tùy macOS resources. Tách Keychain/app containers, backend namespaces, accounts và temp files per worker. Khi flaky, thử serial để tìm race, không tăng timeout để che vấn đề.

### 20.6. Test target/config mismatch

Một scheme build app nhưng thiếu UI target trong Test action vẫn có thể cho kết quả gây hiểu nhầm. CI phải kiểm expected target IDs. Test-without-building không thể chạy tests chưa được build-for-testing chuẩn bị; báo BLOCKED_BY_BUILD.

### 20.7. Không ép mọi artifact vào cùng định dạng

Gradle JVM XML, Android instrumented reports và Apple xcresult có schema khác. Có thể tổng hợp summary chung (suiteId, OS, outcome, attempts, build) nhưng giữ raw authoritative results; nếu converter sai, phải báo parser error chứ không tự PASS.

## 21. Gắn test suite với PR, main, nightly và release candidate

CI nên định nghĩa rõ **khi nào chạy một suite**, **suite đó chặn bước nào** và **khi nào kết quả đã quá cũ**.

### 21.1. Scheduling matrix minh họa

| Suite | Pre-commit | PR | Main | Nightly | Release |
|---|---|---|---|---|---|
| Formatting/static | Khuyến nghị | **Required** | Required | Required | Required |
| Unit Android/iOS | Nên chạy | **Required** | Required | Required | Required |
| DB/API integration | Chọn lọc | **Critical required** | Full | Full | Full |
| Android UI smoke | Tùy thay đổi | Critical/changed | **Required** | Full | Required |
| iOS UI smoke | Tùy thay đổi | Critical/changed | **Required** | Full | Required |
| OS/device matrix | Không | Risk-based | Selected | **Expanded** | **Approved matrix** |
| Process death/offline long-run | Không | Focused | Selected | Full | Required critical |
| Performance/battery soak | Không | Critical diffs | Selected | Nightly | Baseline gate |
| Security/privacy/ACL | Focused | **Required** | Required | Full | **P0 block** |
| Play/TestFlight release checks | Không | Không | Dry-run | Optional | **Required** |

**Bảng chỉ là đề xuất, không phải điều kiện bắt buộc toàn ngành.** Nếu CI có thời gian rất ngắn nhưng feature camera đổi permission, có thể chuyển permission UI/device tests lên required PR stage; nếu release phải hỗ trợ Android 12 và 16, matrix không thể chỉ test latest.

### 21.2. Một ví dụ pipeline-as-data

~~~yaml
# Pseudocode: a pipeline specification, not a drop-in CI config.
pipeline:
  source: exact_commit_sha
  jobs:
    - name: preflight
      requires: []
    - name: android_unit
      requires: [preflight]
      command: "./gradlew :app:testDemoDebugUnitTest"
    - name: ios_unit
      requires: [preflight]
      runner: macos_with_pinned_xcode
    - name: android_integration
      requires: [android_unit]
    - name: ios_integration
      requires: [ios_unit]
    - name: device_smoke
      requires: [android_integration, ios_integration]
    - name: release_gate
      requires: [device_smoke]
      fail_if_required_suite_missing: true
      fail_if_p0_security_or_data_loss: true
~~~

Tập này biểu đạt logic dependencies, không phải cú pháp GitHub Actions/Jenkins/GitLab hợp lệ. Một pipeline production phải pin runner/action/tool versions, branch protections, caches, artifacts, secrets và execution permissions theo hệ thống cụ thể.

### 21.3. Android và iOS có thể chạy song song

Android jobs trên Linux/macOS phù hợp, iOS jobs cần macOS/Xcode. Có thể chạy song song rồi một aggregator đợi **cả hai sets expected checks**. Không đánh release tổng thể PASS vì Android xanh khi iOS runner bị timeout.

### 21.4. Nightly không tự cứu PR thiếu kiểm

Nếu một PR thay quyền truy cập đã merge mà đợi nightly mới test, người dùng main branch có thể bị ảnh hưởng. Những rủi ro P0/P1 cao nên có **suites bắt buộc trước merge**, dù tăng thời gian feedback. Nightly mở rộng matrix và long-run, không thay critical gate.

### 21.5. Hết hạn kết quả

Khi source/dependency/toolchain/build variant/test data đổi, cần re-run required checks. Không reuse một xcresult hoặc JUnit XML từ commit khác để tăng tỷ lệ PASS. Với downstream jobs, truyền **artifact ID + source SHA** và verify trước khi chạy.

## 22. Parallelism, sharding và quản lý thiết bị thử nghiệm

Sharding chia **test suites/cases** thành nhiều nhóm chạy trên workers khác nhau để giảm wall-clock time. Nó không làm tổng công việc biến mất và có thể tăng overhead (boot emulator, install app, provision backend).

### 22.1. Không chia theo thứ tự file tùy ý mà bỏ ID

Mỗi test cần một **stable ID/suite ownership**, test runner phân bổ sao cho mọi expected test xuất hiện trong **đúng một shard** trừ khi intentionally repeated. Nếu một shard crash, phải report các tests dự kiến trong shard đó là NOT_RUN/BLOCKED, không rút denominator.

~~~text
120 expected UI tests:
  shard 1: IDs 001..030
  shard 2: IDs 031..060
  shard 3: IDs 061..090
  shard 4: IDs 091..120

Check:
  union of all shard IDs == full expected set
  intersection(shardA, shardB) == empty (unless planned repeats)
  every expected ID has an observed outcome
~~~

### 22.2. Duration-aware sharding

Nếu mỗi shard có 30 tests nhưng shard 1 có 20 tests rất chậm, wall-clock vẫn bị chặn bởi shard 1. Dùng lịch sử duration đã thu để cân bằng, nhưng không dùng dữ liệu cũ làm lý do **bỏ** tests mới/unknown durations. Rebalance sau khi suite thay đổi.

### 22.3. Shared fixtures gây flakiness

- Android emulator 1 bị hai jobs cài APK đồng thời.
- XCUITest workers dùng chung iOS Keychain/test account.
- Hai integration suites xóa chung backend database.
- MockWebServer dùng port cố định bị chiếm.
- Firebase/sandbox quotas bị cả shards dùng hết.
- Screenshot/output file trùng tên bị overwrite.

Khắc phục bằng **namespace per shard, port động, accounts riêng, temp paths riêng, stable cleanup và rate limiting**.

### 22.4. Mỗi shard cần status

Có thể có shard PASS, FAIL, TIMEOUT, INFRA_ERROR, CANCELED hoặc NOT_RUN. Không tính một shard thiếu report là 0 lỗi. Các test IDs chưa có observed result phải được đánh BLOCKED/NOT_RUN theo nguyên nhân.

### 22.5. Chi phí tài nguyên thực

Thêm 10 emulator jobs vào một CI host 4 core/8 GiB RAM có thể chậm hơn hoặc OOM. Đặt concurrency cap theo CPU/RAM/virtualization/iOS simulator availability; đo **queue time, startup cost, actual test time, retries** thay vì chỉ tổng số shards.

### 22.6. Chia tests không được chia quyền

Một test user A tạo note N-102 trên backend shared có thể ảnh hưởng test B nếu accounts/shared DB không tách. Dù từng test PASS khi chạy một mình, pipeline song song có thể để lộ data hoặc cross-tenant behavior. Gắn tenant namespaces vào fixtures và clean teardown.

## 23. Flaky tests, retry, quarantine và trách nhiệm sửa

**Flaky** là test thay đổi kết quả khi intent/build inputs tương đương, do race, clock, stale state, thiết bị, network hoặc môi trường. **Không mặc định** mọi lỗi lần đầu và pass lần hai đều là flake vô hại: có thể là production race bug.

### 23.1. Bốn phân loại

| Phân loại | Ví dụ | Xử lý |
|---|---|---|
| **Product defect** | Save mất outbox dưới race | Block, fix product |
| **Test defect** | Assert trước khi UI ready | Fix synchronization/test |
| **Infrastructure** | Emulator boot fail, runner disconnect | Re-run job trên healthy runner, ghi BLOCKED ban đầu |
| **Unclassified** | Fail 1/10, chưa tìm root cause | Giữ evidence, owner triage, không auto PASS |

### 23.2. Retry không đổi lịch sử

Nếu lần 1 FAIL, lần 2 PASS, report nên giữ **failed first attempt và passed after retry**, phân loại FLAKY_PASSED_ON_RETRY thay vì viết đè thành PASS sạch. Một policy có thể cho phép retry với infra-labeled failure, nhưng P0 business/security failure cần block hoặc review nghiêm ngặt.

### 23.3. Quarantine có điều kiện

Quarantine chỉ được dùng khi có owner, issue, thời hạn hết hiệu lực/TTL, mức độ rủi ro được duyệt và **alternative coverage** phù hợp. Không quarantine test cross-tenant access hoặc offline data loss rồi publish không kiểm. Quarantined suite vẫn phải chạy ngoài critical gate để đội theo dõi failure rate.

### 23.4. Fix flakiness tại nguồn

- Chờ state/expectation thay sleep.
- Tách backend namespaces, random ports có quản lý, DB/file lifecycle.
- Reset emulator/simulator state đúng.
- Đồng bộ dispatcher/actor/test clock.
- Không dựa vào test order hoặc shared static state.
- Pin OS image/framework versions.
- Review production concurrency khi test cho thấy race thật.

### 23.5. Đo flaky rate đúng denominator

Với **N independent runs** dưới conditions tương đương, flaky observation có thể định nghĩa theo tỷ lệ test runs fail và pass xen kẽ; nhưng không dùng một lần retry duy nhất để ước tính xác suất ổn định. Mỗi attempt phải gắn test ID, build, environment, start/end và failure category.

### 23.6. Test retry plugin và XML report

Gradle có các cơ chế/framework retry khác nhau; JUnit XML có thể merge reruns theo cấu hình. **mergeReruns trong JUnit XML không tự thực hiện retry** — nó thay cách biểu diễn kết quả. CI aggregator không được bỏ qua failed attempts nếu XML parser không hỗ trợ flakyFailure.

## 24. Coverage, contract, performance và test selection theo rủi ro

### 24.1. Coverage không phải release decision duy nhất

Line/branch coverage giúp phát hiện code chưa chạy, nhưng không bảo đảm assert đúng. Một test chạy tất cả lines trong authorizeNote() vẫn có thể bỏ kiểm tenant. Với FieldNotes, các invariants phải có assertions rõ:
- Note và outbox commit atomic.
- Không Synced trước ACK đúng revision.
- Retry same operation ID.
- USER-B không thấy N-102/ATT-7.
- Import file hỏng không commit attachment.
- Logout invalidates stale callbacks.

### 24.2. Mutation testing có mục tiêu

Mutation testing có thể đổi điều kiện kiểm owner hoặc revision để xem tests phát hiện được không. Dùng trên critical pure logic khi chi phí hợp lý, không bắt buộc mutation score 100% cho mọi UI screen. Một mutation không bị bắt tại authorization branch là tín hiệu thiếu test giá trị hơn vài điểm line coverage.

### 24.3. Contract coverage hai chiều

Client contract tests kiểm schema/serialization, backend tests kiểm provider implementation và ACL. Khi API version đổi, running old client tests against new server policy giúp phát hiện backward incompatibility. Đừng chỉ dùng client mock do cùng một team tạo mà giả server contract đã được chứng minh.

### 24.4. Performance tests tách khỏi flaky UI functional gate

Launch/scroll/jank/memory/battery tests cần controlled devices, baseline, warmup, thermal/network conditions và variance policy. Không đòi exact millisecond equality trên nhiều runner ngẫu nhiên. Nhưng severe ANR, app startup crash hoặc memory leak có thể là release-blocking theo ngưỡng đã duyệt.

### 24.5. Test selection theo diff

Chạy changed-module tests để phản hồi nhanh, **nhưng** luôn có core smoke/security suites chạy với mọi PR có rủi ro; release phải có full matrix theo policy. Nếu code trong shared core/network thay, phạm vi phụ thuộc rộng hơn module source.

### 24.6. Thiếu coverage của một đường P0 không được bù bằng 100 tests unit

Đừng lấy 95% line coverage hoặc hàng nghìn PASS unit để bù test cross-account UI chưa chạy. Release gates cần **required invariants theo risk** là phép AND, không weighted average duy nhất.

## 25. Test artifacts, bí mật và release gates

### 25.1. Báo cáo chuẩn hóa nhưng không xóa nguồn

Ghi cho mỗi case:
- unique test ID, suite, platform, variant và build/commit;
- OS/API simulator/device image và runner;
- expected/observed result, attempt count;
- final status PASS, FAIL, FLAKY, BLOCKED, NOT_RUN;
- duration, error category, linked issue/owner;
- redacted evidence path và retention.

Giữ JUnit XML/Gradle reports hoặc xcresult nguyên bản trong kho có quyền, cùng một summary có thể search; không tự overwrite historical failures.

### 25.2. Security of CI artifacts

**Screenshots, videos, screen hierarchy dumps, logcat/unified logs, crash reports và xcresult** có thể chứa note text, email, OTP, token hoặc ảnh thật. Dùng synthetic accounts/fixtures, redact-at-source và review những nguồn được SDK thu tự động. CI job PASS nhưng artifact chứa credential thật là security incident/release blocker.

### 25.3. Không cấp release secrets cho tests từ PR chưa tin

Protected release signing phải tách khỏi untrusted PR; không cấp keystore, app store credentials, production API tokens hoặc private CI artifact registry write access cho code từ forks. Test Android/iOS với sandbox credentials, permission scope thấp, token TTL ngắn và no secret echo.

### 25.4. Artifact retention và tiền kiểm publish

Sau khi gates PASS mới build/sign/publish candidate theo release architecture, gắn final artifact hash/provenance với results. Không rebuild từ commit khác sau approval mà tái sử dụng test PASS cũ. Nếu release signing chỉ chạy protected, kiểm app bundle/package identity/permissions và metadata trước upload.

### 25.5. Release gate theo phép AND

**NO-GO** với:
- test P0 về mất dữ liệu offline/tenant isolation/authentication FAIL hoặc NOT_RUN;
- bundle/app signing identity sai hoặc secret lộ;
- mismatch source SHA giữa tested và released binary;
- required integration/UI/device suite BLOCKED chưa được disposition;
- parser reports lỗi và không xác minh executed count;
- production variant nhầm demo/test backend hoặc disabled security.

### 25.6. Exception policy không phải tự PASS

Nếu một test bị BLOCKED_INFRA vì dịch vụ device farm mất, owner có thể quyết định **hoãn phát hành hoặc approved exception có compensating evidence** theo policy. Kết quả test vẫn phải ghi BLOCKED, không chuyển thành PASS. Đối với P0 security/data loss, default là NO-GO.

### 25.7. Sau khi phát hành vẫn phải giám sát

Canary/staged rollout cần crash/ANR/backend error/outbox retry metrics theo build/version, feedback và rollback thresholds. Tests trước release không chứng minh mọi OEM/network combination; post-release monitoring là lớp bảo vệ tiếp theo, không phải cớ bỏ kiểm bắt buộc.

## 26. Ma trận 60 ca kiểm thử unit, integration và pipeline/UI

Đây là **test plan**, không phải report đã chạy. Mỗi case cần commit SHA, suite/variant, expected/observed, environment, attempt count, evidence và status **PASS/FAIL/BLOCKED/NOT_RUN**. Stable IDs giúp CI biết ca nào phải chạy; retries không được làm tăng unique test count.

### 26.1. Unit/component — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **U01** | NoteStatusReducer LocalCommit | SavedLocally chỉ sau commit confirmed |
| **U02** | OutboxQueued sau commit | PendingSync có stable operation ID |
| **U03** | ACK rev 3, note rev 4 | Rev 4 vẫn PendingSync |
| **U04** | ACK rev 4 đúng owner | Rev 4 Synced |
| **U05** | Duplicate ACK cùng operation | Idempotent, không nhân đôi mutation |
| **U06** | HTTP 500 mapping | Retryable error đúng policy |
| **U07** | HTTP 401 mapping | Auth error, không retry mù |
| **U08** | HTTP 403 mapping | Denied, message trung tính |
| **U09** | Note title/ID quá dài | Reject trước DB/network |
| **U10** | Null/malformed note ID | Typed validation error |
| **U11** | USER-B mở N-102 của A | Policy không cho load |
| **U12** | A logout/B login khi callback pending | Stale A result bị bỏ |
| **U13** | Retry virtual clock | Backoff đúng, không real sleep |
| **U14** | Coroutine cancellation | Không update disposed state |
| **U15** | Double Save tap | Một operation theo idempotency rule |
| **U16** | File > import limit | Error, không enqueue upload |
| **U17** | MIME/header mismatch | Không tin declared MIME |
| **U18** | Permission denied policy | Graceful refusal/retry |
| **U19** | Status label mapping | Không Synced khi chỉ local |
| **U20** | Unit test filter rỗng | Gate báo ZERO_TESTS |

### 26.2. Integration/contract — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | Room note + outbox commit | Atomic, cùng owner/revision |
| **I02** | Room fail giữa inserts | Rollback, không orphan outbox |
| **I03** | Migration v2→v3 | Giữ note/owner/index |
| **I04** | DB close/reopen sau Save | Durable note |
| **I05** | USER-B query cache USER-A | Không trả N-102/ATT-7 |
| **I06** | HTTP ACK rev 4 | Parse/persist đúng operation |
| **I07** | HTTP ACK rev 3, current rev 4 | Không false Synced |
| **I08** | Timeout trước commit server | Retry same operation ID |
| **I09** | Timeout sau commit server | Dedupe, một business mutation |
| **I10** | HTTP 409 conflict | Conflict policy |
| **I11** | Backend 403 USER-B | Không dữ liệu A trong body |
| **I12** | Malformed/oversized response | Typed fail, không crash/OOM |
| **I13** | Test backend reset | Không leftover fixture |
| **I14** | WorkManager offline constraints | Pending outbox |
| **I15** | WorkManager reconnect | Matching ACK mới Synced |
| **I16** | Kill giữa DB/file commit | Reconciliation, không dangling |
| **I17** | Content provider/NSItemProvider abort | Cleanup, no attachment |
| **I18** | iOS URLProtocol contract | Request/op ID/parse đúng |
| **I19** | iOS Core Data/SwiftData migration | On-disk owner/data giữ |
| **I20** | Backend contract version đổi | Detect incompatible schema |

### 26.3. UI/pipeline/release — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **P01** | Android Compose offline Save | SavedLocally + DB note |
| **P02** | Espresso invalid form | Không tạo note |
| **P03** | UI Automator permission deny | Graceful fallback |
| **P04** | Android API permission matrix | Các required configs có outcome |
| **P05** | Orchestrator app-state isolation | Không lệ thuộc test order |
| **P06** | Managed Device boot fail | BLOCKED_INFRA, không PASS |
| **P07** | Android offline relaunch | UI load committed note |
| **P08** | Android account switch A→B | Không flash ATT-7 |
| **P09** | iOS XCUITest offline Save | UI + durable-state oracle |
| **P10** | iOS Universal Link sau B login | Deny N-102, không leak A |
| **P11** | Xcode test plan bỏ UI target | Detect missing suite |
| **P12** | Stale test-without-building products | Source SHA mismatch block |
| **P13** | UI test fail then pass retry | FLAKY record |
| **P14** | Shard chạy 0 test | Incomplete required set |
| **P15** | Shard canceled trước results | BLOCKED/NOT_RUN |
| **P16** | Parallel shards chung account | Detect race, isolate fixtures |
| **P17** | Screenshots/xcresult có fake canary | Privacy gate quarantine |
| **P18** | 5/6 device matrix PASS, 1 blocked | Matrix chưa 100% PASS |
| **P19** | Release khác tested source/variant | Block publish |
| **P20** | Required gates/evidence PASS, no P0 | GO sau authorization |

**Tổng 60 ca:** U01–U20, I01–I20, P01–P20. Mỗi nhóm có 20 IDs liên tiếp, không được đổi Expected sau khi FAIL để báo xanh.

### 26.4. Execution record mẫu

~~~text
TEST_ID               : I09
COMMIT_SHA            : [exact source commit]
SUITE                 : api-outbox-integration
PLATFORM              : Android/iOS + sandbox backend
VARIANT               : demoDebug or approved test build
FIXTURE               : ORG-1, USER-A, N-102 rev4, UP-102-4
STEPS                 : timeout after server commit, retry
EXPECTED              : one server mutation, same operation ID
OBSERVED              : [fill only after real execution]
SERVER_COMMIT_COUNT   : [test backend state]
CLIENT_DB_STATUS      : [real DB readback]
ATTEMPTS              : [actual executions]
OUTCOME               : NOT_RUN
EVIDENCE              : [redacted logs + DB/API result]
OWNER                 : [team]
~~~

### 26.5. Kế hoạch chưa là execution

Có 60 ca trong bài không có nghĩa đã **chạy 60 tests**. Một xanh dashboard không thay expected/discovered IDs hoặc reports. Nếu case chưa được viết, giữ NOT_IMPLEMENTED/NOT_RUN theo tracking; không xóa khỏi mandatory list chỉ để tăng pass rate.

### 26.6. Release blocks theo rủi ro

Cases về **cross-tenant read (U11, I05, I11, P08, P10)**, **offline data loss (I01–I04/I16)** và **artifact integrity (P19)** có thể là P0. Một failure không được bù bằng 59 PASS khác. Required case BLOCKED_INFRA phải có disposition của owner, không được tự PASS.

### 26.7. Hai nền tảng, một invariant

Android WorkManager PASS không chứng minh iOS background URLSession/BGTask đã được kiểm. Chia platform implementations nhưng giữ **business invariants chung** như durability/account isolation, thu kết quả riêng rồi tổng hợp.

### 26.8. Metrics ngoài pass rate

Thu total duration, queue time, retries, flaky rate, device coverage, unexecuted required cases, test age, blockers và privacy findings. Tối ưu pipeline bằng dữ liệu này chứ không bỏ tests để giảm thời gian.

## 27. Bài tập FieldNotes: 48 checks, 96 UI tests và 40 release gates

### 27.1. Quy tắc chung

Ba ca **A, B, C độc lập**, không cộng test IDs, reports, commits hoặc tỷ lệ giữa các ca. Số liệu là fixtures học tập, **không phải kết quả test thật**. Mỗi ca ghi rõ test universe và status; không tự thêm case hoặc mặc định một test chưa chạy sẽ PASS.

**Chính sách tính của bài:**

1. **Strict verified coverage** = số unique mandatory cases PASS ngay ở attempt hợp lệ đầu tiên sau lần test execution được chấp thuận / tổng số unique mandatory cases.
2. **FLAKY_PASSED_ON_RETRY** có lần đầu FAIL rồi retry PASS: **không tính PASS sạch** cho strict verified coverage cho đến khi root cause được sửa và case chạy sạch trên lần verify tiếp theo.
3. FAIL, NOT_RUN, BLOCKED và FLAKY đều **chưa verified** theo định nghĩa của bài.
4. **Một test có ba attempts vẫn là một unique test case**, không cộng attempts vào tổng unique.
5. BLOCKED là lỗi hạ tầng/prerequisite làm test không chạy; không tự suy product PASS hoặc FAIL.
6. Với P0 offline data loss/tenant leak, release **NO-GO** dù các test khác đạt.
7. Nếu release artifact được build từ commit khác với tested commit, test results **không đủ** để phê duyệt artifact đó.
8. Tests Android/iOS/backend có owner/environment riêng; không chuyển kết quả nền tảng này sang nền tảng khác.
9. Các lần “sửa” trong bài chỉ thay outcomes được nói rõ, các outcomes còn lại giữ nguyên.
10. Hãy điền Expected/Observed **chỉ sau execution thực**. Các số được cho là để tính toán giả định.

### 27.2. Ca A — 48 mandatory checks trước merge

PR giả định **PR-FN-17** có đúng **48 mandatory unique cases**: 30 unit, 12 integration, 6 UI. Tất cả được định danh trước khi CI chạy. Kết quả giả định:

| Stage | Tổng | PASS đầu tiên | FAIL | NOT_RUN | FLAKY_PASSED_ON_RETRY | BLOCKED |
|---|---:|---:|---:|---:|---:|---:|
| Unit | **30** | **29** | **1** | **0** | **0** | **0** |
| Integration | **12** | **10** | **1** | **1** | **0** | **0** |
| UI smoke | **6** | **4** | **0** | **0** | **1** | **1** |
| **Tổng** | **48** | **43** | **2** | **1** | **1** | **1** |

- Unit FAIL do stale ACK mapping.
- Integration FAIL do Room note/outbox transaction không atomic (P0 data loss theo policy bài).
- Integration NOT_RUN do sandbox backend fixture chưa được provision.
- UI flaky PASS ở retry #2 sau fail đầu tiên, chưa biết root cause.
- UI BLOCKED do Android emulator không boot.

**Lần sửa A1:** hai cases FAIL được fix và re-run PASS. Không sửa trạng thái NOT_RUN, FLAKY, BLOCKED.

**Lần sửa A2:** sau A1, backend fixture được provision và ca NOT_RUN chạy PASS; emulator được khôi phục và ca BLOCKED chạy PASS. Ca FLAKY vẫn chưa được sửa.

**Lần sửa A3:** sau A2, root cause flaky được khắc phục và case đó được verified PASS ở lần chạy sạch đầu tiên.

**Câu hỏi Ca A:**
1. Bao nhiêu unique mandatory cases?
2. PASS đầu tiên, FAIL, NOT_RUN, FLAKY và BLOCKED ban đầu?
3. Strict verified coverage ban đầu?
4. Bao nhiêu unique cases chưa verified ban đầu?
5. Tại baseline có được merge PR-FN-17 không?
6. Sau A1 có bao nhiêu PASS và coverage?
7. Sau A2 có bao nhiêu PASS và coverage?
8. Sau A3 có bao nhiêu PASS và coverage?
9. Có được gộp retry attempt thành unique test mới để tăng coverage không?
10. Để điều tra P0 Room integration FAIL, evidence nào ngoài UI screenshot là cần thiết?

### 27.3. Ca B — 96 UI tests chạy song song trên bốn shards

Ca B không liên quan PR-FN-17. Đội CI có **96 unique Android UI cases**, chia đúng bốn shards S1–S4, **24 unique cases/shard**, không có case trùng. Tất cả shards bắt đầu cùng thời điểm.

| Shard | Assigned | PASS đầu tiên | FAIL | FLAKY_PASSED_ON_RETRY | BLOCKED/NOT_RUN | Thời lượng quan sát |
|---|---:|---:|---:|---:|---:|---|
| **S1** | **24** | **24** | 0 | 0 | 0 | 8 phút |
| **S2** | **24** | **23** | 1 | 0 | 0 | 11 phút |
| **S3** | **24** | **0** | 0 | 0 | **24** | Boot fail sau 6 phút, không test nào chạy |
| **S4** | **24** | **21** | 0 | 3 | 0 | 13 phút |

S3 là **BLOCKED_INFRA** do emulator không khởi động, không được coi là 24 product failures. Một FAIL ở S2 là test account switch A→B phát hiện thumbnail ATT-7 bị lộ trong một khung hình (P0). Ba cases flaky S4 bị fail lần đầu và PASS ở retry thứ hai; mỗi case có đúng một retry.

**Lần sửa B1:** CI sửa device image/hypervisor cho S3, chạy 24 unique cases của S3 và cả 24 PASS. S2 vẫn FAIL, S4 vẫn flaky.

**Lần sửa B2:** sau B1, sửa P0 account leak của S2; ca đó re-run PASS. Đồng thời sửa ba flaky ở S4 và xác nhận mỗi ca PASS sạch lần đầu. Không có case mới.

**Câu hỏi Ca B:**
1. Tổng unique assigned UI cases?
2. Có bao nhiêu unique cases thực sự được chạy ít nhất một attempt ở baseline?
3. Bao nhiêu PASS đầu tiên baseline?
4. Bao nhiêu unique cases chưa verified?
5. Strict verified coverage baseline?
6. Có bao nhiêu **retry attempts** riêng (ngoài lần đầu)?
7. Các bốn shards chạy đồng thời, completion wall-clock trong fixture là bao lâu, nếu không tính queue/teardown bên ngoài?
8. Có thể gọi S3 PASS vì không thấy test failure không?
9. Sau B1 coverage bao nhiêu?
10. Sau B2 có được GO theo test coverage của riêng Ca B không, và cần điều kiện nào khác trước release?

### 27.4. Ca C — 40 release cases và bản build không khớp commit đã test

Ca C độc lập A/B. Release candidate giả định có **40 unique mandatory cases**, gồm 20 Android, 12 iOS và 8 backend contract:

| Scope | Total | PASS đầu tiên | FAIL | FLAKY | NOT_RUN | BLOCKED |
|---|---:|---:|---:|---:|---:|---:|
| **Android** | **20** | **18** | **1** | 0 | **1** | 0 |
| **iOS** | **12** | **10** | 0 | **1** | 0 | **1** |
| **Backend contract** | **8** | **8** | 0 | 0 | 0 | 0 |
| **Tổng** | **40** | **36** | **1** | **1** | **1** | **1** |

Android FAIL là **P0 cross-tenant**; Android NOT_RUN là process-death offline test; iOS FLAKY là XCUITest Save; iOS BLOCKED là simulator unavailable. 8 backend cases đều PASS, nhưng **backend PASS không phủ client UI leak**.

Kết quả thực thi tests trên **source commit C-7**.

**Lần sửa C1:** cả bốn cases chưa verified được khắc phục/điều tra/rerun PASS sạch trên source commit C-7; kết quả kỳ vọng 40/40 tại C-7. Tuy nhiên protected signing job chuẩn bị publish một AAB/IPA rebuilt từ **source commit C-8** (khác C-7), chưa có evidence tests cho C-8.

**Lần sửa C2:** release team checkout đúng C-8, thực hiện tất cả 40 mandatory cases trên **artifact/build inputs tương ứng C-8**, nhận toàn bộ PASS sạch và kiểm signing/artifact identity/provenance thành công. Giả định không phát sinh lỗi mới.

**Câu hỏi Ca C:**
1. Tổng mandatory cases và PASS đầu tiên baseline?
2. Strict verified coverage baseline?
3. Bao nhiêu cases chưa verified, theo từng loại?
4. Baseline release GO hay NO-GO? Nêu hai lý do riêng.
5. Backend có 8/8 PASS có chứng minh client đã an toàn không?
6. Sau C1 coverage của **C-7** là bao nhiêu?
7. Sau C1 có thể publish artifact **C-8** không? Vì sao?
8. Sau C2 coverage trên C-8 bằng bao nhiêu?
9. Khi mọi gates đúng và signing/provenance pass, release decision có thể là gì?
10. Vì sao không thể copy test report của C-7 sang C-8 chỉ vì versionName của app giống nhau?

### 27.5. Bài nộp thực hành

Ngoài 30 câu trả lời của ba ca, hãy nộp:
1. Risk register 10 product invariants của FieldNotes.
2. Test taxonomy map theo JVM/instrumented/XCTest/XCUITest.
3. Stage DAG preflight→unit→integration→UI→release.
4. Task Gradle unit và Android instrumentation chính xác theo variant.
5. Kotlin unit reducer tests với stale ACK/owner scoping.
6. Kotlin coroutine virtual-time test.
7. Room transaction/migration integration plan.
8. HTTP mock + backend provider contract plan.
9. WorkManager retry/constraints test với DB/API oracle.
10. Compose/Espresso test với stable semantic selectors.
11. Android device/API/permission matrix được chọn theo risk.
12. Swift Testing/XCTest reducer tests.
13. Swift URLProtocol/Core Data integration fixtures.
14. XCUITest smoke test với accessibility identifiers.
15. xcodebuild test plan và result bundle commands cho macOS.
16. Sharding manifest đảm bảo union đủ và không trùng.
17. Flaky retry/quarantine policy có owner/TTL.
18. Report schema cho PASS/FAIL/FLAKY/BLOCKED/NOT_RUN.
19. Chọn 12 cases ở mục 26, điền real evidence khi được phép chạy.
20. Biên bản GO/NO-GO có source SHA, tested binary/provenance và P0 gates.

### 27.6. Không cộng dữ liệu của các ca

- **Ca A:** 48 required checks trên PR-FN-17 và ba lần sửa A1–A3.
- **Ca B:** 96 UI tests ở bốn shards và hai lần sửa B1–B2.
- **Ca C:** 40 release checks ở commits C-7/C-8 và hai bước C1–C2.

Không cộng 48+96+40 thành một denominator chung hay lấy test pass ở Ca B bù P0 của Ca C. Đây là ba hệ thống fixtures riêng có mục tiêu giải khác nhau.

## 28. Đáp án FieldNotes và diễn giải đúng từng giai đoạn

### 28.1. Ca A — 48 checks: 89,58% rồi 93,75%, 97,92%, 100%

Có đúng **48 mandatory unique cases**. Baseline: **43 PASS đầu tiên, 2 FAIL, 1 NOT_RUN, 1 FLAKY, 1 BLOCKED**. Tổng chưa verified = **2+1+1+1=5**.

Strict verified coverage baseline:

\[
\frac{43}{48}\times100\% \approx 89{,}58\%.
\]

PR-FN-17 **không được merge** theo policy: ít nhất một FAIL là **P0 Room transaction/data loss**, còn một FAIL unit, một integration NOT_RUN, một UI flaky và một emulator BLOCKED. Một test pass retry không chữa P0.

**Sau A1:** hai FAIL được fix/re-run PASS, nên **45 PASS**, còn NOT_RUN+FLAKY+BLOCKED:

\[
\frac{45}{48}\times100\%=93{,}75\%.
\]

**Sau A2:** backend fixture được provision và emulator phục hồi, hai cases đó PASS → **47 PASS**, chỉ còn một FLAKY:

\[
\frac{47}{48}\times100\%\approx97{,}92\%.
\]

**Sau A3:** root cause flaky sửa, case PASS sạch → **48 PASS/48**:

\[
\frac{48}{48}\times100\%=100\%.
\]

| Mốc | PASS | FAIL | NOT_RUN | FLAKY | BLOCKED | Verified |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | **43** | **2** | **1** | **1** | **1** | **89,58%** |
| Sau A1 | **45** | 0 | 1 | 1 | 1 | **93,75%** |
| Sau A2 | **47** | 0 | 0 | 1 | 0 | **97,92%** |
| Sau A3 | **48** | 0 | 0 | 0 | 0 | **100%** |

Retries là **attempts**, không là unique case. Với P0 Room, bằng chứng cần **database actual transaction, rollback readback, outbox row count, error injection location và owner/revision**, không chỉ screenshot SavedLocally.

### 28.2. Ca B — 96 UI cases: một shard bị chặn không có nghĩa test PASS

- Total unique assigned = **4×24=96**.
- Unique executed baseline = **24+24+0+24=72**.
- PASS đầu tiên = **24+23+0+21=68**.
- FAIL = **1** (S2 P0 account leak).
- FLAKY = **3** (S4, mỗi case một retry).
- BLOCKED/NOT_RUN = **24** (S3 emulator boot fail).
- Chưa verified = **1+3+24=28**.

Strict verified coverage:

\[
\frac{68}{96}\times100\%\approx70{,}83\%.
\]

Ba cases flaky có **3 retry attempts bổ sung**, không tăng unique count lên 99. Nếu bốn shards thực sự bắt đầu đồng thời và không tính overhead ngoài bảng, wall-clock completion baseline theo bảng là **max(8,11,6,13)=13 phút**; đây là thời gian **của giai đoạn shard**, không phải tổng runner-minutes hay toàn pipeline. S3 không chạy testcase nào nên cả 24 cases ở shard đó vẫn BLOCKED.

**Sau B1:** S3 chạy 24/24 PASS → PASS đầu = 68+24 = **92**, còn S2 FAIL và 3 FLAKY:

\[
\frac{92}{96}\times100\%\approx95{,}83\%.
\]

**Sau B2:** S2 case FAIL được sửa và 3 flaky được xác minh PASS đầu tiên → **96/96=100%** cho riêng test scope B. Để phát hành vẫn cần các release gates khác như backend ACL, iOS nếu áp dụng, signing/provenance và đúng tested artifact.

| Chỉ tiêu | Baseline | Sau B1 | Sau B2 |
|---|---:|---:|---:|
| Unique assigned | 96 | 96 | 96 |
| Unique executed | **72** | **96** | **96** |
| First-attempt verified | **68** | **92** | **96** |
| Unverified | **28** | **4** | **0** |
| Coverage | **70,83%** | **95,83%** | **100%** |
| Retry attempts ở baseline | **3** | Không tự cộng | Không tự cộng |

Dù chỉ một frame hiển thị ATT-7 của A trong session B, đó là **P0 disclosure** theo policy. Không được nói 95,83% là “gần đủ” rồi chấp nhận leak.

### 28.3. Ca C — 40 release checks: tests C-7 không phê duyệt C-8

Baseline: **40 unique cases**, gồm 36 PASS (18 Android +10 iOS+8 backend), **1 FAIL P0 Android, 1 FLAKY iOS, 1 NOT_RUN Android và 1 BLOCKED iOS**. Tổng chưa verified là **4**.

\[
\text{Baseline verified}=
\frac{36}{40}\times100\%=90\%.
\]

**NO-GO baseline** vì P0 client cross-tenant failure và các required tests còn chưa verified. **8/8 backend PASS** không chứng minh client UI/cache đã bảo vệ tenant A.

**Sau C1:** đã fix và verified 40/40 PASS ở **commit C-7**. Nhưng artifact dự định publish đến từ **commit C-8**, khác source. Không thể dùng 100% tests C-7 để chấp nhận artifact C-8: build input identity đã thay; có thể có thay đổi source không được kiểm. Vì vậy artifact C-8 **vẫn NO-GO**.

**Sau C2:** team checkout C-8, thực thi lại **40/40 mandatory cases trên build C-8**, kiểm signing/artifact hash/source provenance đều PASS. Khi có approval/other release policy gates hợp lệ, candidate C-8 **có thể GO**. Không suy một versionName giống nhau là source SHA/binary giống nhau.

| Mốc | Tested commit | PASS/total | Releasable C-8? |
|---|---|---:|---|
| Baseline | C-7 | **36/40 (90%)** | **NO-GO** |
| Sau C1 | C-7 | **40/40 (100%)** | **NO-GO** |
| Sau C2 | C-8 | **40/40 (100%)** | **Có thể GO sau approvals** |

### 28.4. Tóm tắt ba ca độc lập

~~~text
CA A — PR-FN-17:
  Total=48; baseline PASS=43 FAIL=2 NOT_RUN=1
  FLAKY=1 BLOCKED=1; coverage=43/48=89.58%
  A1: 45/48=93.75%
  A2: 47/48=97.92%
  A3: 48/48=100%

CA B — Four UI shards:
  Assigned=96, executed=72 initially
  First-pass=68; FAIL=1, FLAKY=3, BLOCKED=24
  Baseline=68/96=70.83%; 3 extra retry attempts
  Concurrent shard completion=13 minutes in fixture
  B1: 92/96=95.83%
  B2: 96/96=100%

CA C — Release checks:
  40 total; baseline=36 PASS+1 FAIL+1 FLAKY
                         +1 NOT_RUN+1 BLOCKED
  Baseline=90%; NO-GO
  C1: 40/40 on commit C-7, but C-8 still untested
  C2: 40/40 on C-8 with provenance/signing -> can GO
~~~

### 28.5. Thang chấm thực hành

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| Ca A: mandatory gates và coverage | 25% | Đúng 43/48, 45/48, 47/48, 48/48 |
| Ca B: shards/retries/matrix | 25% | Đúng 72 executed, 68 PASS, 3 retries, 13 phút |
| Ca C: artifact identity/GO-NO-GO | 25% | C-7 không chứng thực C-8 dù 40/40 |
| Android/iOS native test tools | 10% | Đúng JVM/Device/XCTest/XCUITest/xcodebuild |
| Security/evidence/flaky governance | 10% | P0 blocks, không rewrite reports |
| Professional honesty | 5% | NOT_RUN được giữ nguyên nếu chưa chạy |

Tổng **100%**. Không đạt nếu tính PASS sau retry như first-attempt verified khi policy chưa cho, nếu bỏ 24 cases của S3 khỏi denominator Ca B, hoặc nếu dùng report của commit C-7 để publish C-8.

## 29. 50 anti-patterns trong pipeline kiểm thử ứng dụng di động

1. **Chỉ chạy unit tests rồi gọi release fully tested**, bỏ DB/device/UI boundaries.
2. **Đẩy mọi kiểm thử thành E2E dài**, làm phản hồi chậm, khó định vị bug.
3. **Chạy tất cả tests tuần tự** dù suites độc lập có thể parallel an toàn.
4. **Chỉ chạy smoke UI ở nightly cho thay đổi P0**, merge lỗi trước khi phát hiện.
5. **Gọi Gradle task test nhưng không kiểm số discovered tests**, che source set rỗng.
6. **Để required task NO-SOURCE/SKIPPED mà vẫn báo PASS**, tạo coverage giả.
7. **Dùng report cũ từ commit trước**, đánh xanh binary chưa kiểm.
8. **Coi BUILD SUCCESSFUL đồng nghĩa testcase PASSED**, không đọc XML/xcresult.
9. **Dùng filter một test làm full suite release gate**, thiếu phạm vi.
10. **Test local JVM Android stubs như thể là device behavior**, bỏ OS runtime.
11. **Coi Robolectric PASS là mọi OEM/API PASS**, thiếu hardware/permissions.
12. **Đặt instrumentation test vào src/test** rồi không chạy trên device.
13. **Đặt unit test vào androidTest mà không cần OS**, làm suite chậm vô ích.
14. **Gắn API test toàn bộ vào UI automation**, khiến backend fixture gây flaky.
15. **Mock DB commit success trong mọi test**, bỏ atomic transaction lỗi.
16. **Assert Snackbar SavedLocally thay DB persistence**, che data loss.
17. **Coi WorkManager Result.success là server ACK**, false Synced.
18. **Đổi operation ID mỗi HTTP retry**, gây duplicate business mutation.
19. **Nhận ACK rev cũ rồi đánh rev mới Synced**, sai version semantics.
20. **Không test cross-account cached content**, leak ATT-7 của A cho B.
21. **Dùng production data/accounts trong CI PR**, rủi ro privacy.
22. **In raw request bodies/tokens trong JUnit XML**, lộ secrets.
23. **Upload screenshot/video có thông tin khách mà không giới hạn access**, tạo bản sao ngoài phạm vi.
24. **Tin permissions dialogs giống trên mọi Android/iOS version**, test fail hoặc bỏ bug.
25. **Dùng CSS/XPath/tọa độ pixel cho UI mobile khi có semantics ID**, brittle khi layout đổi.
26. **Dùng Thread.sleep/Task.sleep cố định thay semantic waits**, flaky.
27. **Tăng timeout mỗi khi CI fail mà không điều tra**, che race.
28. **Cho parallel shards dùng chung DB/account/port**, tạo state collision.
29. **Chỉ phân shards theo số test, không xét thời gian**, một shard kéo dài cả stage.
30. **Chỉ lấy results từ shards hoàn tất, bỏ shard timeout khỏi denominator**, fake coverage.
31. **Tính retries thành testcase mới**, làm pass rate ảo.
32. **Đổi FAIL lần đầu thành PASS sạch khi retry lần hai**, xóa bằng chứng flaky.
33. **Quarantine P0 cross-tenant test để release**, vượt release gate.
34. **Quarantine không owner/TTL/issue**, test vĩnh viễn bị bỏ.
35. **Coi emulator boot failure là 0 test failures rồi PASS**, nhầm infra với QA.
36. **Không kiểm expected device API matrix**, test một emulator rồi tuyên bố full coverage.
37. **Chỉ test Android, suy iOS cũng đúng business behavior**, bỏ SDK/platform differences.
38. **Chạy iOS xcodebuild trên runner không có Xcode**, nhầm toolchain.
39. **Chạy XCUITest cũ với scheme thiếu UI target**, output xanh nhưng không thực thi.
40. **Dùng test-without-building với DerivedData từ commit cũ**, stale products.
41. **Coi xcresult tồn tại nghĩa mọi tests pass**, không đọc suite outcomes.
42. **Lấy line coverage 95% làm giấy phép bỏ permission/ACL tests**, nhầm metric.
43. **Gộp backend contract mock và server ACL tests**, bỏ server actual authz.
44. **Không làm migration test từ on-disk DB cũ**, dễ mất dữ liệu offline.
45. **Để test reset xóa nhầm data của shard khác**, non-isolated fixture.
46. **Không upload test reports khi job fail**, mất evidence triage.
47. **Cấp release signing keys cho untrusted PR**, supply-chain exposure.
48. **Tạo candidate từ commit khác nhưng reuse green test checks**, sai provenance.
49. **Bỏ P0 user-data leak vì 99% tests PASS**, release unsafe.
50. **Gọi test plan tài liệu là execution evidence**, báo cáo không trung thực.

### 29.1. Anti-pattern có mức độ khác nhau

Một UI test dùng selector brittle có thể là P2 kỹ thuật, nhưng cross-tenant screenshot leak hoặc private signing key lộ là P0 security. Mức độ phải theo **impact, exploitability, data sensitivity và policy**, không chỉ chức năng nào bị fail. Một flaky test có thể phơi lỗi race thật của production, không tự là lỗi test.

### 29.2. Sửa đúng tầng

- Test unit thiếu assertion → viết business oracle.
- DB migration fail → sửa schema/migration logic và test durable readback.
- UI flaky vì async → dùng synchronization/semantics.
- Device lab fail → sửa provisioning và re-run missing cases, không đổi FAIL thành PASS.
- API contract mismatch → chỉnh client/provider trong versioned compatibility plan.
- Artifact tested SHA khác candidate → re-run tests hoặc chọn đúng artifact đã được duyệt.

### 29.3. Test nhiều không tự cải thiện chất lượng

Một bộ 5.000 unit tests không kiểm tenant isolation vẫn có lỗ hổng. Một bộ 15 UI E2E tests chạy sạch trong 8 phút nhưng không có owner/rollback evidence vẫn thiếu assurance. Đo **khả năng bắt lỗi rủi ro, độ tin cậy của execution và thời gian feedback**, không tối ưu số test để báo cáo đẹp.

### 29.4. Không làm tổn hại dữ liệu khi thử lỗi

Dùng fake credentials/test tenants, ephemeral DB/backend và test device riêng. Khi cần kiểm P0 permission/cross-account failure, không thao tác trên production accounts hoặc dùng ảnh/tài liệu khách thật; tạo fixtures synthetic đủ tái hiện behavior.

## 30. Checklist triển khai pipeline unit–integration–UI có thể kiểm chứng

### 30.1. Thiết kế chiến lược test

- [ ] Định nghĩa business invariants và severity P0/P1/P2 rõ.
- [ ] Inventory modules, components, Android/iOS entry points, backend contracts.
- [ ] Gán mỗi invariant cho unit/component, integration, UI hoặc E2E suite phù hợp.
- [ ] Không có business-critical path chỉ được mock mà không kiểm implementation thật.
- [ ] Xác định stage nào chạy ở pre-commit, PR, main, nightly, release.
- [ ] Đặt required check IDs, expected test counts và owner.
- [ ] Có test impact map cho thay đổi Room/WorkManager/permissions/authentication.
- [ ] Định nghĩa time budgets, maximum run duration và timeout policy.
- [ ] Không cho test failures P0 bị bù bởi pass rate trung bình.
- [ ] Có release GO/NO-GO và exception policy trước khi pipeline fail.

### 30.2. Preflight và build/test discovery

- [ ] CI checkout exact source commit và ghi working tree/toolchain identity.
- [ ] Android Gradle Wrapper/AGP/Kotlin/JDK/SDK versions được quản trị.
- [ ] Xcode/macOS/iOS simulator runtime versions được ghim/ghi nhận.
- [ ] Test source sets/targets và schemes/plans tồn tại.
- [ ] Expected test suite manifest là nguồn phát hiện zero/partial execution.
- [ ] Tất cả runner artifacts/report paths gắn commit SHA và run ID.
- [ ] Build/test binary variants được ghim và kiểm trước execution.
- [ ] Dependency resolution/lock/verification không bị bỏ qua cho release.
- [ ] Không dùng cached test result từ commit khác.
- [ ] Compiler/build failure được phân loại BLOCKED_BY_BUILD cho suites chưa chạy.
- [ ] Không in environment variables, keystores hoặc CI tokens.
- [ ] Test jobs từ untrusted PR không có release signing/publishing secrets.

### 30.3. Android unit và component

- [ ] Core business logic có pure function tests.
- [ ] NoteStatusReducer kiểm ACK revision cũ/mới.
- [ ] Outbox ID/retry policy có unit assertions.
- [ ] Validation/title/file limit/case boundary tests đầy đủ.
- [ ] Authorization policy kiểm USER-B không được đọc N-102.
- [ ] Fake clock/coroutine scheduler được inject đúng.
- [ ] Cancellation và logout race có tests.
- [ ] Mutable static state không chia sẻ giữa parallel tests.
- [ ] JVM Android framework calls không bị stub mặc định che lỗi.
- [ ] JUnit XML/HTML reports được xuất với executed count thật.
- [ ] Unit tests không được tự báo verified cho Room/API/OS runtime.

### 30.4. Android integration

- [ ] Room note+outbox atomic commit và rollback được test bằng DB thật.
- [ ] Room on-disk migration/reopen có data durability assertions.
- [ ] Owner/account-scoped queries và cache partition có tests.
- [ ] Retrofit/OkHttp/MockWebServer contract kiểm request/response.
- [ ] Backend provider contract/schema compatibility có independent checks.
- [ ] HTTP 401/403/409/500/timeout có mapping/retry policy rõ.
- [ ] Timeout after server commit không tạo duplicate mutation.
- [ ] WorkManager TestDriver/worker tests kiểm constraints/retry/outbox.
- [ ] Một số real device scheduler/background tests bổ sung test helpers.
- [ ] File import, permission denial và cancel có cleanup assertions.
- [ ] Test backend sandbox reset giữa runs, dùng synthetic users.
- [ ] DB/HTTP mocks không được dùng làm evidence production success.

### 30.5. Android UI và device matrix

- [ ] AndroidJUnitRunner/Instrumentation đã được cấu hình theo AGP.
- [ ] Compose/Espresso dùng semantic selectors/test tags/ids ổn định.
- [ ] UI assert business states chứ không chỉ button visible.
- [ ] UI smoke kiểm offline save, reconnect/ACK và account switch.
- [ ] Android Test Orchestrator/clearPackageData được chọn theo test isolation cần.
- [ ] Managed devices/emulator images được provision và pin theo policy.
- [ ] Device matrix có API min, common, latest supported, form factors.
- [ ] Permission dialogs qua UI Automator khi cần, không tự suy API versions.
- [ ] Process death/cold start tests có durable DB oracle.
- [ ] Accessibility, font scale, locale và adaptive layouts có coverage.
- [ ] BLOCKED_INFRA được báo và re-run missing tests, không tự PASS.
- [ ] Physical devices được dùng khi hardware/OEM behavior thật sự cần.

### 30.6. iOS unit, integration và UI

- [ ] Xcode scheme/test target và Swift Testing/XCTest versions được xác minh.
- [ ] Unit tests kiểm state reducer, errors, stale ACK, authz logic.
- [ ] Actor isolation/async cancellation được kiểm đúng boundaries.
- [ ] URLProtocol stub gắn vào URLSession test instance, không global leak.
- [ ] Core Data/SwiftData on-disk migration và owner scoping có tests.
- [ ] iCloud/file-provider/permissions cần device test có plan riêng.
- [ ] XCUITest sử dụng accessibility identifiers và bounded waits.
- [ ] UI test-only launch arguments không biến thành production bypass.
- [ ] xcodebuild build-for-testing/test-without-building dùng đúng products.
- [ ] Source commit/toolchain/DerivedData/test plan/result bundle khớp nhau.
- [ ] .xcresult được đọc để xác định actual suite/outcomes.
- [ ] Simulator clones/workers có isolated files/accounts/Keychain.
- [ ] UI smoke có account switch no-leak và offline persistence oracle.
- [ ] Không nhận XCUITest PASS nếu target không được chọn trong scheme.

### 30.7. Parallelism, flaky và outcome policy

- [ ] Shard assignment có stable unique test IDs.
- [ ] Union tất cả shards bằng expected suite; không missing/duplicates.
- [ ] Duration-aware shard balancing được đo, không ước lượng mù.
- [ ] Mỗi worker có account/DB/port/temp directory riêng.
- [ ] Concurrency cap phù hợp CPU/RAM/emulator/simulator resources.
- [ ] Test attempt #1 và retry attempts được lưu riêng.
- [ ] FLAKY_PASSED_ON_RETRY không bị đổi thành clean PASS trái policy.
- [ ] Quarantine có owner, issue, reason, TTL và alternative coverage.
- [ ] Test P0 không bị quarantine để vượt release gate.
- [ ] Rerun policy tách infra issue và product defect.
- [ ] NOT_RUN/BLOCKED/CANCELED không bị rút khỏi denominator tự động.
- [ ] Có SLA xử lý flaky root cause và trend report.

### 30.8. Reports, bảo mật và release

- [ ] Gradle JUnit XML, Android instrumentation reports và xcresult được lưu.
- [ ] Reports gắn exact commit SHA, variant, runner, device, test plan.
- [ ] Expected/discovered/executed/attempts/final outcomes được tổng hợp đúng.
- [ ] Artifacts vẫn được upload khi test fail nhưng job vẫn báo fail.
- [ ] Screenshot/video/logcat/OSLog không chứa real secrets/customer data.
- [ ] Artifact registry có access control/TTL và redacted evidence.
- [ ] Test cases bị fail vì parse/report error không tự PASS.
- [ ] Unit coverage, branch/mutation/contract coverage được xem theo risk.
- [ ] Server ACL và cross-tenant UI no-flash có required evidence.
- [ ] Release candidate dùng cùng source/build artifact đã được test.
- [ ] Signing/upload keys chỉ cấp protected jobs đã được duyệt.
- [ ] Offline data loss, authz P0 hoặc artifact integrity FAIL là NO-GO.
- [ ] Mandatory tests NOT_RUN/BLOCKED được disposition theo governance.
- [ ] Staged rollout/monitoring/rollback thresholds được chuẩn bị.

### 30.9. Mẫu report cho release-quality gate

~~~text
SOURCE_COMMIT           : [exact commit SHA]
ANDROID_BUILD_VARIANT   : [demoDebug / productionRelease-like]
IOS_SCHEME_TEST_PLAN    : [scheme / plan / destination]
ANDROID_AGP_GRADLE_JDK  : [approved versions]
IOS_XCODE_SDK_SIMULATOR : [approved versions]
REQUIRED_TEST_IDS       : [manifest/version]
DISCOVERED_TEST_COUNT   : [measured]
UNIQUE_EXECUTED         : [measured]
PASS_FIRST_ATTEMPT      : [measured]
FAIL                    : [measured]
FLAKY_PASSED_ON_RETRY   : [measured]
BLOCKED                 : [measured]
NOT_RUN                 : [measured]
SHARD_COVERAGE          : [union/intersection verification]
UNIT_REPORTS            : [JUnit XML / HTML links]
DEVICE_REPORTS          : [instrumentation results]
IOS_RESULT_BUNDLES      : [xcresult links]
SECURITY_PRIVACY_GATE   : [observed status]
P0_DATA_LOSS_TENANT     : [observed status]
SIGNED_ARTIFACT_SHA256  : [if release candidate]
PROVENANCE              : [tested source/binary relation]
RELEASE_DECISION        : [GO/NO-GO + approver]
~~~

Đây là **template**, không phải kết quả thực thi FieldNotes. **STEP 4 chỉ tạo kiến thức**, không đồng nghĩa đội đã chạy unit/integration/UI tests hoặc đã xuất bản ứng dụng.

## 31. Tài liệu chính thức và cách duy trì pipeline theo SDK

Các nguồn sau giúp đối chiếu **API, runner, source sets, tasks, reports, concurrency và tooling compatibility**. Code minh họa trong bài chưa được compile/test trên repository FieldNotes thật; khi triển khai phải pin versions và chạy trên build mục tiêu.

### 31.1. Android: test types, runner và Gradle tasks

- [Test apps on Android — Android Developers](https://developer.android.com/training/testing)
- [Test in Android Studio](https://developer.android.com/studio/test/test-in-android-studio)
- [Test from the command line](https://developer.android.com/studio/test/command-line)
- [Build local unit tests](https://developer.android.com/studio/test/local-tests)
- [Build instrumented tests](https://developer.android.com/studio/test/instrumented-tests)
- [AndroidJUnitRunner](https://developer.android.com/training/testing/instrumented-tests/androidx-test-libraries/runner)
- [Android Test Orchestrator](https://developer.android.com/training/testing/instrumented-tests/androidx-test-libraries/runner)
- [Gradle Managed Devices](https://developer.android.com/studio/test/managed-devices)
- [Android testing fundamentals](https://developer.android.com/training/testing/fundamentals)

**Cần nhớ:** src/test chạy local JVM, src/androidTest chạy emulator/device. Android Test Orchestrator có thể chạy riêng instrumentation invocation cho từng test và xóa app data giữa tests nếu bật clearPackageData; đừng tạo chuỗi persistence trải trên nhiều methods rồi mong dữ liệu được giữ. Managed Devices giúp AGP quản lý một số devices nhưng không chứng minh behavior mọi OEM.

### 31.2. Android: Compose, Room, WorkManager, networking

- [Test Compose UI](https://developer.android.com/develop/ui/compose/testing)
- [Espresso](https://developer.android.com/training/testing/espresso)
- [UI Automator](https://developer.android.com/training/testing/other-components/ui-automator)
- [Test a Room database](https://developer.android.com/training/data-storage/room/testing-db)
- [Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions)
- [WorkManager testing](https://developer.android.com/develop/background-work/background-tasks/testing/persistent)
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Background work](https://developer.android.com/develop/background-work)

Compose/Espresso có synchronization/semantics APIs; Room migrations cần actual database/schema tests; WorkManager test helpers hỗ trợ test worker/scheduling nhưng không thay mọi OS background constraints. Kiểm AndroidX/AGP version và SDK release notes khi tích hợp.

### 31.3. Gradle: JVM Test reports và caching

- [Testing in Java and JVM Projects — Gradle](https://docs.gradle.org/current/userguide/java_testing.html)
- [Gradle Test task](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html)
- [Test Report Aggregation](https://docs.gradle.org/current/userguide/test_report_aggregation_plugin.html)
- [Gradle Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html)

Gradle JVM Test tasks có XML/HTML reports. Có thể cấu hình JUnit XML stdout/stderr/mergeReruns; **mergeReruns không tự retry**, chỉ thay cách biểu diễn kết quả. Khi test source set/filter rỗng, có thể có NO-SOURCE/SKIPPED; CI cần kiểm discovered/executed counts.

### 31.4. Apple: XCTest, Swift Testing và Xcode Cloud

- [Testing in Xcode — Apple Developer](https://developer.apple.com/documentation/xcode/testing)
- [Adding tests to Xcode projects](https://developer.apple.com/documentation/xcode/adding-tests-to-your-xcode-project)
- [XCTest](https://developer.apple.com/documentation/xctest)
- [Swift Testing](https://developer.apple.com/documentation/testing)
- [Organizing tests with test plans](https://developer.apple.com/documentation/xcode/organizing-tests-to-improve-feedback)
- [Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results)
- [View/share test results — Xcode Help](https://help.apple.com/xcode/mac/current/en.lproj/devc38fc7392.html)
- [Configuring Xcode Cloud test actions](https://developer.apple.com/documentation/xcode/configuring-your-xcode-cloud-workflow-s-actions)

Xcode 16+ cung cấp Swift Testing cho unit/integration; XCTest/XCUIAutomation dùng cho UI. Xcodebuild build-for-testing và test-without-building có thể tách build/test execution trên macOS, nhưng phải giữ đúng test products/source identity. Test plans quyết định suites/configs; resultBundlePath tạo file xcresult có thể chứa logs/attachments nhạy cảm.

### 31.5. Chu kỳ cập nhật sau upgrade

1. Đổi AGP/Gradle → kiểm names local/instrumented tasks và reports.
2. Đổi Android Test Runner/Orchestrator/Managed Devices → kiểm isolation/API support.
3. Đổi Kotlin/coroutines → rà runTest/scheduler/dispatchers.
4. Đổi Room/WorkManager → chạy migration, offline retry và durable DB tests.
5. Đổi Compose/Views → rà semantics selectors/accessibility.
6. Đổi Xcode/Swift Testing/XCTest → kiểm target/scheme/plans/result formats.
7. Đổi emulator/simulator image → ghi version, baseline timing và fixture reset.
8. Thêm shards → kiểm union/intersection test IDs và account isolation.
9. Đổi backend contract → chạy client/provider tests, không chỉ mock.
10. Đổi artifact retention → rà screenshots, videos, logs, crash data và secrets.
11. Đổi signing/provenance → kiểm tested source SHA và final release binary.
12. Publish → xác minh mandatory gates trên đúng candidate, không dùng report cũ.

Khi release toolchain thay, đối chiếu **official documentation tại thời điểm thực hiện**; không dùng code skeleton trong bài như chứng nhận tests đã PASS.

## 32. Kết luận: phản hồi nhanh, phạm vi đủ và quyết định phát hành có chứng cứ

Một pipeline di động mạnh không phải pipeline có nhiều ô màu xanh nhất. Nó phải chỉ rõ **tính chất nào đã được kiểm, trên thiết bị/OS nào, bởi suite nào, với phiên bản mã nguồn và dữ liệu nào**, cũng như điều **chưa thể xác nhận**.

### 32.1. Năm nguyên tắc mang về

1. **Unit tests** xác minh business rules nhanh: validation, state, ACK revisions, authorization policy, coroutine decisions.
2. **Integration tests** kiểm các ranh giới đắt giá: Room/Core Data, migration, HTTP contracts, outbox transaction, WorkManager/URLSession và backend ACL.
3. **UI tests** kiểm thứ người dùng thấy: Save offline, Synced sau ACK, navigation, permissions, accessibility và không lộ dữ liệu khi đổi tài khoản.
4. **CI stages** quyết định thời điểm chạy, OS/device coverage, shards, retries và required release gates; không tự báo PASS cho tests chưa chạy.
5. **Evidence** phải phản ánh unique test cases, attempt histories, outcomes và source/artifact identity. Cùng một tên versionName không đủ để nói binary đã được kiểm.

### 32.2. Cách kiểm một quyết định GO

~~~text
1. Does tested commit match candidate source?
2. Were all required suites discovered and actually executed?
3. Are Android and iOS requirements independently verified?
4. Are DB/offline/tenant/security invariants actually asserted?
5. Are flaky, blocked and not-run cases still visible?
6. Are reports, artifacts and signing provenance trustworthy?
7. Are privacy and P0 quality gates passed?
8. Is the release approved under the organization's policy?
If any mandatory answer is NO -> do not silently publish.
~~~

### 32.3. Kết luận nghiệp vụ

Với FieldNotes, một pipeline đáng tin phát hiện **UI hiển thị Synced trước ACK, note mất sau process death, duplicate outbox upload, file nhập sai owner hoặc USER-B nhìn thấy ảnh USER-A** trước khi phát hành. Những lỗi này không thể được bù bởi hàng nghìn unit tests chỉ kiểm helper functions. Giai đoạn hóa tests giúp **phản hồi nhanh ở PR**, **phủ đủ backend/SDK/OS ở main và nightly**, và **chặn phát hành khi P0 hoặc evidence bắt buộc còn thiếu**.

Mục tiêu cuối cùng của việc **chạy unit, integration và UI test theo giai đoạn pipeline** là kết hợp **tốc độ, tính độc lập, độ tin cậy, quyền riêng tư và khả năng kiểm toán**. Một test plan là kế hoạch; PASS đòi execution và assertions; test chưa chạy phải ghi rõ NOT_RUN/BLOCKED; và **một lỗi P0 về bảo mật hoặc mất dữ liệu chưa xử lý luôn phải được coi là NO-GO theo chính sách đã nêu**.
