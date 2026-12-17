# Giảm flaky test bằng đồng bộ trạng thái thay cho thời gian chờ cố định

> **Chương:** Kiểm thử giao diện  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng.  
> **Trọng tâm:** Kiểm thử giao diện ổn định với tín hiệu trạng thái có nghĩa, `IdlingResource`, Compose test clock, XCTest/XCUITest expectations, fake backend có kiểm soát và bằng chứng nghiệp vụ. Các tên ứng dụng, mã phiên, thời gian, số liệu và ngưỡng trong bài đều là **giả định đào tạo**, không phải kết quả thực thi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao một bài UI test lúc PASS lúc FAIL dù source code không đổi và phân biệt flaky test với bug sản phẩm thật.
2. Chứng minh `Thread.sleep(3000)`, `delay(3000)` hay `sleep(3)` không xác nhận điều kiện cần cho bước test tiếp theo.
3. Viết điều kiện **ready** dựa trên trạng thái UI/domain/transaction có thể quan sát: loading → data/error/empty, enabled, route đúng, result id/receipt đúng.
4. Sử dụng đồng bộ mặc định của **Jetpack Compose Test**, `waitForIdle`, `waitUntil`, `waitUntilAtLeastOneExists` và test clock mà không làm treo main thread.
5. Tích hợp **Espresso `CountingIdlingResource`/`IdlingRegistry`** đúng thời điểm, bảo đảm counter cân bằng và không chờ background jobs vô hạn.
6. Áp dụng `runTest`, `StandardTestDispatcher`, `advanceUntilIdle`, fake clock và controlled repository để kiểm debounce, retry, timeout và cancellation.
7. Sử dụng **XCUITest** `waitForExistence(timeout:)`, `waitForNonExistence(timeout:)`, predicate expectation/`XCTWaiter` để chờ điều kiện thật.
8. Tách **XCTest unit async** (`async/await`, `XCTestExpectation`) khỏi XCUITest điều khiển một tiến trình app khác.
9. Thiết kế deterministic test seams cho network response, permission, push/deep link, navigation, lifecycle, process death và offline sync.
10. Phân biệt **UI framework idle** với **tác vụ network đã hoàn tất** và **backend business operation đã commit**.
11. Đặt locator bền vững qua `testTag`, `resourceId`, `accessibilityIdentifier` và semantic label, không dựa vào tọa độ/chuỗi dịch vụ không ổn định.
12. Chẩn đoán flaky test qua trace, UI hierarchy, network timestamps, screenshots có redaction, seed, thiết bị và CI scheduling.
13. Thiết kế timeout/budget có giới hạn, phân biệt **timeout test đúng** với polling vô hạn và chờ thừa.
14. Lập ma trận kiểm thử nhiều thiết bị/điều kiện mạng, tính flaky rate theo số lần chạy và biết khi nào phải chặn phát hành.
15. Giải bài thực hành với hai nền tảng và hai loại tín hiệu, tính độ trễ, requests, waits thực sự cần và quyết định test nào đúng.

## 1. Tình huống: cùng test, ba lần chạy ba kết quả

Ứng dụng **Phiếu hiện trường** hiển thị danh sách phiếu từ API. Một bài UI test được viết vội:

~~~kotlin
@Test
fun openTicketAfterLogin_flaky() {
    onView(withId(R.id.login_button)).perform(click())
    Thread.sleep(3_000)
    onView(withText("Phiếu #42")).perform(click())
    Thread.sleep(2_000)
    onView(withText("Chi tiết phiếu")).check(
        matches(isDisplayed())
    )
}
~~~

Ở máy developer, API thường trả trong 0,5 giây nên test PASS. Trên CI giả lập tải nặng, API trả sau 3,4 giây: test FAIL vì bấm vào phiếu khi danh sách chưa xuất hiện. Nếu tăng `sleep(3_000)` thành `sleep(10_000)`, test có thể qua lần này nhưng vẫn lỗi khi mạng mất, quyền bị từ chối hoặc API trả dữ liệu sai.

**Lỗi thiết kế:** test chờ **thời gian trôi qua**, không chờ **điều kiện để có thể thực hiện bước tiếp theo**. Ngược lại, `sleep` quá lớn làm 100 test cases chạy chậm và che khả năng phát hiện hang.

### Kết quả mong muốn

~~~text
Tap Đăng nhập
→ chờ màn hình đã điều hướng đến đúng account
→ chờ dữ liệu phiếu #42 được hiển thị hoặc lỗi rõ ràng
→ tap đúng row #42 khi có thể tương tác
→ chờ heading detail của ticket #42
→ kiểm domain evidence nếu case nói "server đã lưu"
~~~

Không có con số 3 giây cố định giữa các bước. Test có **deadline tối đa** để thất bại có chẩn đoán nếu trạng thái không bao giờ đạt.

## 2. Flaky test là gì, và vì sao không được tự coi mọi FAIL là test sai?

**Flaky test:** cùng code, cùng mục tiêu/kỳ vọng và môi trường được cho là tương đương nhưng test cho kết quả không ổn định do timing, bất định hoặc state chưa được kiểm soát.

Có ít nhất ba nguyên nhân cần tách:

| Loại | Ví dụ | Cách xác minh |
|---|---|---|
| **Test synchronization race** | Test tap trước khi UI render | Chờ semantics/ready state, đo trace |
| **Environment nondeterminism** | Network trả chậm, thiết bị nóng, test chạy song song | Fake server, resource isolation, device logs |
| **Product race/bug thật** | Request trả muộn sau logout nhưng UI vẫn hiển thị dữ liệu A | Domain/UI assertion; **không** chỉ thêm wait |

Một test fail **đúng lúc** do app thực sự bị race là bằng chứng có ích, không phải thứ cần xóa bằng retry hoặc `sleep`. Nhãn “flaky” chỉ là giả thuyết điều tra, không phải lý do bỏ qua lỗi bảo mật, mất dữ liệu hoặc crash.

## 3. Vì sao fixed sleep không thể đảm bảo ready?

Giả sử mỗi lần tải danh sách hoàn tất tại thời điểm ngẫu nhiên \(T\) sau khi tap. `sleep(S)` chỉ ngăn test đi tiếp trước \(S\) giây; test vẫn fail khi \(T>S\), đồng thời lãng phí \(S-T\) khi \(T<S\).

| API mất bao lâu | `sleep(3s)` | Trạng thái thật |
|---|---|---|
| 0,15 s | Chờ thừa 2,85 s | UI có thể đã sẵn sàng |
| 1,80 s | Chờ thừa 1,20 s | UI có thể đã sẵn sàng |
| 3,40 s | Test đi tiếp quá sớm 0,40 s | Danh sách chưa ready |
| 6,00 s | Test đi tiếp quá sớm 3,00 s | Bị race |
| API trả 401 | Chờ xong nhưng không có phiếu | Điều kiện success không bao giờ đạt |
| API treo | Chờ xong rồi assertion fail mơ hồ | Thiếu timeout chẩn đoán có nghĩa |

**Công thức đơn giản** nếu \(T\) là biến ngẫu nhiên: `false timing failures` có thể tăng theo \(P(T>S)\). Không có `S` hữu hạn nào thay thế việc xác minh `state == READY`, và việc cố tăng `S` theo P99 chỉ làm suite chậm.

### Không nhầm timeout với sleep

- `sleep(5000)`: **bắt buộc chờ đủ 5 giây**, dù ready ở 100 ms.
- `waitUntil(condition, timeout=5000)`: **chờ tối đa 5 giây**, dừng sớm khi condition thật.
- `waitForIdle()`: đồng bộ theo khái niệm idle của framework và idling resources; **không** đồng nghĩa mọi business task đã xong.
- `await fakeCompletion`: chờ một **sự kiện cụ thể**, điều khiển được trong test.

## 4. Ba loại “đã sẵn sàng” phải tách biệt

~~~mermaid
flowchart TD
    A["Tác vụ bất đồng bộ"] --> B["Framework UI idle"]
    A --> C["Domain state READY / ERROR / EMPTY"]
    A --> D["Backend đã commit + receipt"]
    B --> E{"Bài test cần chứng minh gì?"}
    C --> E
    D --> E
    E --> F["Chọn đúng tín hiệu và assertion"]
~~~

| Tín hiệu | Nó chứng minh | Nó **không** chứng minh |
|---|---|---|
| **Compose/Espresso idle** | Framework không còn việc UI đã theo dõi tại thời điểm đồng bộ | API riêng chưa đăng ký, scheduled work dài hạn hoặc server commit |
| **Row #42 visible** | UI đang render row #42 | Row thuộc đúng account nếu cache sai; API lưu thành công |
| **Nút Submit enabled** | UI cho phép tương tác theo state | Request đã commit |
| **Snackbar “Đã gửi”** | UI hiển thị thông điệp | Backend thật đã ghi nếu app có bug optimistic success |
| **Outbox op ACKED + server receipt** | Client đã xác nhận một business operation | Không bảo đảm mọi thiết bị đã nhận delta ngay |
| **Activity/scene resumed** | Vòng đời foreground theo OS | Tất cả dữ liệu đã hydrate |

**Chọn tín hiệu theo assertion.** UI test cho navigation chỉ cần kiểm route/heading; integration E2E nói “lưu phiếu thành công” phải kiểm server/domain receipt.

## 5. Viết contract của điều kiện chờ

Một điều kiện tốt phải trả lời:

1. **Event nào khởi phát?** Nhấn nút, đổi route, nhận notification, resume app.
2. **Ai phát trạng thái?** UI semantics, `StateFlow`, repository, server test endpoint, XCUIElement.
3. **Giá trị chờ?** `ticket_loaded_42`, `canSubmit==true`, `sync_receipt(opId)==ACKED`.
4. **Giới hạn?** Timeout 5 giây cho render, 30 giây cho E2E API (ví dụ), mỗi loại có lý do.
5. **Khi lỗi?** `ERROR`, `EMPTY`, `UNAUTHORIZED` nên làm test fail rõ hoặc được assert riêng, không polling đến timeout vô nghĩa.
6. **Có race nào trước khi subscribe?** Đăng ký observer trước kích hoạt, hoặc đọc snapshot lặp lại theo trạng thái có thể quan sát.
7. **Dọn dẹp?** Unregister idler, cancel Task, close fake server và reset fixtures.

Ví dụ:

~~~text
WAIT: ticket-42-ready
Trigger: click login / navigate ticket list
Observe: UI semantics tag "ticket_row_42"
Until: row exists AND isDisplayed AND belongs to current test account
Timeout: 5 s (test environment bounded)
On timeout: collect redacted UI tree, request count,
            screen state, account scope, platform/build
No assumption: fixed 3 s network completion
~~~

**Timeout dùng làm ranh giới chẩn đoán, không phải cơ chế tạo dữ liệu.** Nếu tăng timeout, phải giải thích nguyên nhân hiệu năng/mạng hoặc trường hợp dùng thiết bị thực chậm; không lặng lẽ đổi để “xanh CI”.

## 6. Chuỗi trạng thái giao diện phải được thiết kế để test

Một màn hình tải danh sách nên có mô hình trạng thái rõ:

~~~kotlin
sealed interface TicketListState {
    data object Loading : TicketListState
    data class Ready(val ticketIds: List<String>) :
        TicketListState
    data object Empty : TicketListState
    data class Error(val code: String) : TicketListState
    data object Unauthorized : TicketListState
}
~~~

~~~mermaid
stateDiagram-v2
    [*] --> Loading
    Loading --> Ready: API success + items
    Loading --> Empty: API success + zero items
    Loading --> Error: timeout/5xx
    Loading --> Unauthorized: 401/403
    Ready --> Loading: explicit refresh
    Error --> Loading: user retry
    Unauthorized --> Loading: new authorized session
~~~

**Không viết `Loading -> Ready` cho mọi HTTP completion.** Response 401 hoặc empty phải dẫn đến trạng thái riêng, tránh UI test đợi mãi “row #42” trong một trường hợp thực chất là lỗi xác thực.

### Test oracle theo state

- `Loading`: có progress indicator không chặn thao tác cần thiết; không hiện row giả của account khác.
- `Ready`: đúng danh sách và IDs, không duplicate rows.
- `Empty`: empty state có nghĩa, không gán “test pass vì không thấy row”.
- `Error`: có thông báo và retry action.
- `Unauthorized`: dẫn đến login/auth recovery, không render cached private ticket.

## 7. Dùng semantics/test IDs thay thời điểm xuất hiện trên màn hình

**Locator ổn định** cho phép một assertion định lượng sự sẵn sàng của UI, không phụ thuộc bản dịch hoặc tọa độ.

| UI element | Android Compose | Android Views/Espresso | iOS XCUITest |
|---|---|---|---|
| Ticket row #42 | `Modifier.testTag("ticket_row_42")` | `R.id.ticket_row_42` hoặc view matcher | `accessibilityIdentifier="ticket_row_42"` |
| Loading | `testTag("ticket_loading")` | `R.id.ticket_loading` | `accessibilityIdentifier="ticket_loading"` |
| Error/retry | `ticket_error`, `retry_action` | Resource IDs | Accessibility IDs |
| Detail title | `ticket_detail_42` | View matcher | `ticket_detail_42` |
| Submit disabled | Node `assertIsNotEnabled()` | `matches(not(isEnabled()))` | `isEnabled == false` |

IDs phải **ổn định theo ý nghĩa**, không ngẫu nhiên theo index hay text localization. Cũng không tạo `testTag` để giấu label đọc bởi TalkBack/VoiceOver: **test IDs và accessibility labels phục vụ hai mục tiêu bổ sung**.

## 8. Đồng bộ UI mặc định khác đồng bộ external work

Một test framework thường đợi rendering/animation/looper trong phạm vi nó kiểm soát. Nhưng nhiều công việc không được track tự động:

- `CoroutineScope(Dispatchers.IO)` không gắn test scheduler.
- Custom `Executor`, native callback, SDK camera/location/analytics.
- HTTP request qua thư viện không có idler.
- WorkManager/BGTaskScheduler chạy muộn hoặc không được gọi.
- Callback từ hệ điều hành như quyền truy cập, APNs/FCM.
- Server event stream, WebSocket hoặc polling vô hạn.
- Animation tùy biến bên ngoài Compose test clock.

**Không có một lệnh `waitForIdle()` thần kỳ đợi hết mọi thứ**, và nếu idler đánh dấu toàn bộ long-running service là busy, test có thể **không bao giờ idle**. Chỉ track tác vụ hữu hạn mà hành vi UI thật sự phụ thuộc.

## 9. Chọn công cụ đồng bộ theo nguồn bất định

| Nguồn chờ | Đường ưu tiên | Tránh |
|---|---|---|
| Compose recomposition/animation | `ComposeTestRule` auto sync, `mainClock` | `Thread.sleep()` |
| Compose chờ data ngoài test clock | `waitUntil`/`waitUntilAtLeastOneExists`, test seam | `waitForIdle` rồi giả API xong |
| Android View network | Espresso `IdlingResource` theo tác vụ hữu hạn | Sleep trước `onView` |
| Kotlin coroutine unit | `runTest` + `TestDispatcher` + virtual scheduler | Real `delay`/`sleep` |
| WorkManager constraint | WorkManager test driver/worker tests + domain event | Nghĩ OS sẽ chạy sau N giây |
| iOS UI element | `XCUIElement.waitForExistence`, predicate | `sleep(5)` |
| iOS async unit service | `async/await`, `XCTestExpectation`/`fulfillment` | Busy loop chặn main |
| iOS loading→ready | Predicate trên accessibility state hoặc app launch fixture | Chỉ đợi spinner biến mất |
| Network E2E commit | Test backend receipt / idempotency lookup | Chỉ đợi toast “Thành công” |
| Process death/relaunch | Persisted state + re-open UI + match IDs | Giữ in-memory state cũ |

Nếu phải polling, mỗi lần **đọc trạng thái** (không mutate), có timeout hợp lý, không chiếm main thread, có fail diagnostic.

## 10. Test isolation đi trước synchronization

Một test hoàn hảo về wait vẫn flaky nếu phụ thuộc dữ liệu còn từ test khác:

- Test A logout, test B giả app vẫn login.
- Test trước tạo phiếu #42, test sau không reset DB rồi tạo lại.
- CI shard 1 và shard 2 cùng thao tác tài khoản/ID test.
- Backend staging shared thay đổi revision giữa các cases.
- IdlingResource còn đăng ký từ một case, counter không reset.
- Quá nhiều simulators làm process bị kill do RAM, không phải network race.
- Remote config/locale/timezone ở máy test không được pin.

**Mỗi case cần preconditions có thể tái tạo**, fixture account/record riêng, clock/OS settings rõ và cleanup có bảo vệ dữ liệu. Không dùng `@Before { sleep(...) }` như “reset môi trường”.

## 11. Ba đồng hồ thường xuất hiện trong UI tests

1. **Wall clock:** thời gian máy host/device, bị ảnh hưởng NTP, timezone và CI load; dùng cho deadline/metrics với đồng hồ monotonic khi có.
2. **Compose frame/test clock:** chạy recomposition/animations và có thể `autoAdvance`; không tự điều khiển mọi Android framework draw hoặc socket.
3. **Coroutine virtual time:** `TestCoroutineScheduler` trong `runTest`, cho phép `advanceTimeBy`/`advanceUntilIdle`; chỉ quản lý coroutine sử dụng dispatcher/scheduler test.

Một test vừa dùng Compose UI rule vừa dùng coroutine `runTest` phải **hiểu hai scheduler có liên kết hay không** theo version/setup. Không giả `advanceUntilIdle()` của `runTest` tự chuyển tất cả Compose animations, hoặc `composeRule.waitForIdle()` tự flush một scope `Dispatchers.IO` thật.

## 12. “Đợi xong” không đồng nghĩa “đúng dữ liệu”

~~~text
Test chỉ đợi:
  loading spinner không còn
→ PASS nếu error screen hiện mà spinner biến mất!

Test đúng:
  Ready(ticket=42, account=A)
  row hiển thị và có thể click
  / hoặc nếu mục tiêu là error:
  Error(code=TIMEOUT) hiển thị + retry enabled.

Khi Submit:
  UI báo "Đang gửi"
  → backend receipt đúng opId/owner/revision
  → UI "Đã đồng bộ"
~~~

**Negative assertions** quan trọng: không lộ dữ liệu account A sau switch sang B, không có duplicate submit, không ACK khi mạng mất, không xóa local draft khi backend trả 409. Chờ sai điều kiện có thể làm test xanh giả còn nguy hiểm hơn flaky fail.

## 13. Android Jetpack Compose Test: đồng bộ mặc định đã làm gì?

`ComposeTestRule` thông thường đồng bộ trước mỗi thao tác và assertion với **Compose UI tree**. Trong đa số trường hợp, chỉ cần:

~~~kotlin
composeTestRule.onNodeWithTag("login_button")
    .performClick()

composeTestRule.onNodeWithTag("login_error")
    .assertIsDisplayed()
~~~

Nếu `login_error` được render ngay trong trạng thái Compose mà test rule đang điều khiển, các API test thường chờ recomposition/frame liên quan. Nhưng nếu error chỉ xuất hiện sau một HTTP request trên executor/dispatcher **ngoài** đồng bộ mặc định, assertion có thể đến quá sớm.

Nguồn: [Android Developers — Synchronize your tests](https://developer.android.com/develop/ui/compose/testing/synchronization).

### Khi nào không cần wait bổ sung?

- Mutable Compose state thay đổi đồng bộ sau click.
- Animation/recomposition dùng test clock được framework quản lý.
- Các thao tác UI trong cùng test rule đã được đồng bộ mặc định.

### Khi nào cần?

- Repository trả response từ external worker/API chưa được đăng ký idler.
- Android View interoperability hay custom drawing ngoài Compose clock.
- UI chỉ cập nhật sau hệ điều hành cấp quyền hoặc Activity result.
- WorkManager/backend events không do Compose test clock điều khiển.

**Không thêm `waitForIdle()` vào mọi dòng test** một cách máy móc; nó có thể thừa, và nếu nguồn bất định nằm ngoài Compose thì vẫn không giải quyết gốc.

## 14. `waitForIdle()` và `runOnIdle()` của Compose

~~~kotlin
// Dùng khi cần đảm bảo Compose đã ổn định
// trước khi đọc state do chính Compose quản lý.
composeTestRule.waitForIdle()

composeTestRule.runOnIdle {
    // Chỉ đọc/assert state ổn định ở đây.
    // Không chờ network trên UI thread.
}
~~~

`mainClock.autoAdvance = true` là mặc định: test clock có thể chạy qua các frames phục vụ Compose animation/recomposition để đạt idle. Khi `autoAdvance = false`, `waitForIdle()` **không tự chạy Compose clock** và chủ yếu chờ idling resources, draw/layout work; phải dùng test clock để bước qua frames theo mục tiêu. Định nghĩa chi tiết phụ thuộc phiên bản Compose UI Test đang dùng.

**Tránh nested waits trên UI thread** nếu bộ thư viện của dự án chưa hỗ trợ. Tài liệu Compose đã bổ sung hỗ trợ main-thread synchronization trong một số phiên bản alpha mới; production test cần xem đúng version trước khi sử dụng trong `runOnUiThread`.

### Quy tắc sử dụng

1. Để assertions/actions thường chạy theo đường tự đồng bộ của Compose Test.
2. Dùng `runOnIdle` khi muốn **đọc state** sau khi Compose thật sự idle.
3. Dùng `waitUntil` khi điều kiện phụ thuộc tác vụ ngoài clock.
4. Dùng test clock riêng khi kiểm **giữa các frames** chứ không muốn tua qua animation.

## 15. Compose: test chờ một node xuất hiện thay `Thread.sleep`

Màn hình giả lập state với tag bền vững:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

@Composable
fun TicketListPreviewState(state: TicketListState) {
    Column {
        when (state) {
            TicketListState.Loading ->
                CircularProgressIndicator(
                    modifier = Modifier.testTag("ticket_loading")
                )

            is TicketListState.Ready ->
                state.ticketIds.forEach { id ->
                    Text(
                        text = "Phiếu #$id",
                        modifier = Modifier.testTag("ticket_row_$id")
                    )
                }

            TicketListState.Empty ->
                Text(
                    "Không có phiếu",
                    modifier = Modifier.testTag("ticket_empty")
                )

            is TicketListState.Error ->
                Text(
                    "Không tải được phiếu",
                    modifier = Modifier.testTag("ticket_error")
                )

            TicketListState.Unauthorized ->
                Text(
                    "Cần đăng nhập lại",
                    modifier = Modifier.testTag("ticket_unauthorized")
                )
        }
    }
}
~~~

Bài kiểm trên UI state do test kiểm soát:

~~~kotlin
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.waitUntilAtLeastOneExists
import org.junit.Rule
import org.junit.Test

class TicketLoadingComposeTest {
    @get:Rule val rule = createComposeRule()

    @Test
    fun readyRowIsObservedWithoutFixedSleep() {
        val state = mutableStateOf<TicketListState>(
            TicketListState.Loading
        )

        rule.setContent {
            TicketListPreviewState(state.value)
        }

        rule.onNodeWithTag("ticket_loading")
            .assertIsDisplayed()

        // Test điều khiển thay đổi trạng thái.
        rule.runOnIdle {
            state.value = TicketListState.Ready(listOf("42"))
        }

        // Trả về ngay khi tag tồn tại, hoặc fail ở deadline.
        rule.waitUntilAtLeastOneExists(
            hasTestTag("ticket_row_42"),
            timeoutMillis = 5_000
        )

        rule.onNodeWithTag("ticket_row_42")
            .assertIsDisplayed()
    }
}
~~~

**Giới hạn:** test này chứng minh UI render đúng khi state thay đổi, chưa kiểm repository/network, và chưa chắc có thể bấm nếu chỉ dùng `Text` không clickable. Khi thực tế row là `Button` hoặc item clickable, kiểm thêm `assertIsEnabled()`/`performClick()` và destination ID.

## 16. Compose với API bất đồng bộ: fake completion có kiểm soát

Để mô phỏng kết quả trả về khi nào tùy test:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

interface TicketSource {
    suspend fun getIds(): List<String>
}

class ControlledTicketSource : TicketSource {
    private val result =
        CompletableDeferred<List<String>>()

    override suspend fun getIds(): List<String> =
        result.await()

    fun release(ids: List<String>) {
        check(result.complete(ids)) {
            "Response đã được release một lần"
        }
    }
}
~~~

Một Composable phụ thuộc source:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CancellationException

@Composable
fun TicketListFromSource(source: TicketSource) {
    var state by remember(source) {
        mutableStateOf<TicketListState>(
            TicketListState.Loading
        )
    }

    LaunchedEffect(source) {
        state = try {
            val ids = source.getIds()
            if (ids.isEmpty()) TicketListState.Empty
            else TicketListState.Ready(ids)
        } catch (cancelled: CancellationException) {
            // Hủy LaunchedEffect khi chuyển màn hình không phải lỗi API.
            throw cancelled
        } catch (e: Exception) {
            TicketListState.Error("LOAD_FAILED")
        }
    }

    TicketListPreviewState(state)
}
~~~

Test:

~~~kotlin
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.waitUntilAtLeastOneExists
import org.junit.Rule
import org.junit.Test

class TicketSourceComposeTest {
    @get:Rule val rule = createComposeRule()

    @Test
    fun waitsForSpecificTicketFromControlledSource() {
        val source = ControlledTicketSource()

        rule.setContent {
            TicketListFromSource(source)
        }

        rule.onNodeWithTag("ticket_row_42")
            .assertDoesNotExist()

        // Không chờ N giây; test quyết định lúc trả lời.
        source.release(listOf("42"))

        rule.waitUntilAtLeastOneExists(
            hasTestTag("ticket_row_42"),
            timeoutMillis = 5_000
        )
        rule.onNodeWithTag("ticket_row_42")
            .assertIsDisplayed()
    }
}
~~~

**Cần phân biệt:** `CompletableDeferred` là fake completion signal, không chứng minh network production đúng; test source thật qua repository contract/instrumented integration riêng. Không gọi `release()` hai lần. Để test error path, fake nên có `completeExceptionally` hoặc sealed response outcome. Các lớp ở mục 6 và 15–16 cần được đặt trong test source set/project phù hợp, không copy rời một code block rồi coi là file build đầy đủ.

## 17. `waitUntil`, `waitUntilAtLeastOneExists` và các biến thể

API Compose test phù hợp:

~~~kotlin
// Ví dụ phù hợp khi condition nằm ngoài Compose test clock.
composeTestRule.waitUntil(timeoutMillis = 5_000) {
    // Chỉ đọc snapshot/condition, không mutate UI.
    fakeRepository.requestCount == 1
}

// Chờ semantics node xuất hiện.
composeTestRule.waitUntilAtLeastOneExists(
    hasTestTag("ticket_row_42"),
    timeoutMillis = 5_000
)

// Chờ loading biến mất.
composeTestRule.waitUntilDoesNotExist(
    hasTestTag("ticket_loading"),
    timeoutMillis = 5_000
)
~~~

**Cảnh báo:** “Loading biến mất” chỉ là điều kiện trung gian, không đủ cho success. Sau đó assert **đúng** `ticket_row_42` hoặc `ticket_error` tùy kịch bản. `waitUntil` thường dùng real elapsed time để chờ công việc ngoài Compose clock; nó có thể chạy chậm hơn test clock, nhưng vẫn chờ tới **trạng thái**, không buộc sleep cố định.

### Polling điều kiện phải an toàn

- Predicate nhanh, side-effect free.
- Biến đọc có visibility/thread-safety nếu thay đổi ở thread khác (`AtomicInteger`, synchronized state, immutable snapshot).
- Không dùng một `MutableList` không thread-safe vừa ghi/đọc từ threads khác trong `waitUntil`.
- Timeout log trạng thái cuối, số requests và UI tree, không chỉ “condition timed out”.
- Không polling bằng `while(true)` làm bận CPU hoặc block main.

## 18. Compose animations: dùng test clock, không sleep thực

Khi test **kết quả sau animation**, để auto-advance làm việc; khi cần kiểm **trạng thái giữa animation**, tắt autoAdvance và chủ động tiến clock:

~~~kotlin
composeTestRule.mainClock.autoAdvance = false

// Trigger animation qua action phù hợp.
// Sau đó chuyển một frame ở test clock:
composeTestRule.mainClock.advanceTimeByFrame()

// Hoặc bước thời gian mô phỏng:
composeTestRule.mainClock.advanceTimeBy(120L)

// Đọc semantics/bounds theo phiên bản API test hỗ trợ.
// Bật lại autoAdvance trong finally/teardown khi thích hợp.
composeTestRule.mainClock.autoAdvance = true
~~~

`mainClock` điều khiển **Compose recomposition/animations/gestures**, không tự điều khiển Android measure/draw hoàn toàn hoặc một network socket. Đừng dùng `waitForIdle()` khi `autoAdvance=false` rồi hy vọng Compose animation tự kết thúc. Với các test frames phức tạp, dùng APIs và ví dụ đúng phiên bản Compose; các API mới như `runWithoutImplicitWait` chỉ có từ những phiên bản thư viện hỗ trợ.

### Khi animation là tính năng chứ không là vấn đề đồng bộ

Không nên luôn tắt animations để test trông ổn. Có hai loại test:

- **Business/navigation test:** có thể tắt animation không quan trọng theo fixture, tập trung tín hiệu ready.
- **Animation/accessibility test:** cố ý kiểm Reduce Motion, frame ordering, gesture completion; dùng virtual clock/frame asserts.

## 19. Espresso: tại sao IdlingResource quan trọng với Android Views?

Espresso có cơ chế đợi main UI thread/looper idle, nhưng một repository tự tạo thread/HTTP request có thể chưa xong. `IdlingResource` báo với Espresso khi công việc hữu hạn bắt đầu/kết thúc.

`CountingIdlingResource` duy trì số nhiệm vụ đang thực thi:

~~~text
Trước request: increment()  → BUSY (count=1)
Trong request: count=1      → Espresso chưa hành động tiếp
Completion + UI update: decrement() → IDLE (count=0)
~~~

**Phải đăng ký resource trước khi test tạo tác vụ cần quan sát.** Thêm idler sau khi request bắt đầu có thể bỏ sót thời điểm busy; tài liệu Android nêu đăng ký trước và gỡ sau test.

Nguồn: [Android Developers — Espresso Idling Resources](https://developer.android.com/training/testing/espresso/idling-resource).

## 20. Espresso: ví dụ CountingIdlingResource quanh request hữu hạn

Ứng dụng có repository sử dụng `Executor` và cập nhật UI ở main:

~~~kotlin
import android.os.Handler
import android.os.Looper
import androidx.test.espresso.idling.CountingIdlingResource
import java.util.concurrent.Executor

data class TicketSummary(
    val id: String,
    val title: String
)

interface TicketApi {
    fun getTicketsBlocking(): List<TicketSummary>
}

class TrackedTicketLoader(
    private val api: TicketApi,
    private val ioExecutor: Executor,
    private val uiHandler: Handler =
        Handler(Looper.getMainLooper())
) {
    // Test configuration có thể lấy reference này.
    val idler = CountingIdlingResource("ticket-list-load")

    fun load(
        onResult: (Result<List<TicketSummary>>) -> Unit
    ) {
        // Count trước khi enqueue, tránh Espresso quan sát idle giả.
        idler.increment()
        try {
            ioExecutor.execute {
                val outcome = runCatching {
                    api.getTicketsBlocking()
                }

                val posted = uiHandler.post {
                    try {
                        // Callback phải cập nhật state/UI tương ứng.
                        onResult(outcome)
                    } finally {
                        idler.decrement()
                    }
                }
                if (!posted) {
                    // Main looper không nhận post: fail rõ và
                    // cân bằng counter; production cần báo lỗi.
                    idler.decrement()
                }
            }
        } catch (e: RuntimeException) {
            idler.decrement()
            throw e
        }
    }
}
~~~

**Giới hạn:** minh họa tracking một request hữu hạn; `CountingIdlingResource` thuộc thư viện Espresso Idling Resource và cần dependency tương ứng. Một task bất ngờ bị hủy trước khi `uiHandler.post` hoặc `Executor` bị thay bằng API có contract khác cần đường cleanup tương ứng. Trong production có thể bọc operation bằng test-only tracer/semaphore với semantics được kiểm review, tránh để idler phụ thuộc lifecycle vô hạn.

### Gắn vào test

~~~kotlin
import androidx.test.espresso.IdlingRegistry
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.espresso.matcher.ViewMatchers.withText
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class TicketViewEspressoTest {
    private val idler get() = TestDependencies.ticketLoader.idler

    @Before
    fun registerBeforeActivityAction() {
        // TestDependencies là DI seam của ví dụ.
        // Activity phải sử dụng chính ticketLoader này.
        IdlingRegistry.getInstance().register(idler)
    }

    @After
    fun tearDown() {
        IdlingRegistry.getInstance().unregister(idler)
    }

    @Test
    fun listAppearsAfterTrackedLoad() {
        // Launch test Activity bằng ActivityScenario
        // sau khi inject fake API/loader phù hợp.
        onView(withId(R.id.reload_button))
            .perform(click())

        onView(withText("Phiếu #42"))
            .check(matches(isDisplayed()))
    }
}
~~~

Đây là **skeleton phụ thuộc project**: `TestDependencies`, `R.id.reload_button`, Activity launch, DI và manifest cần thực thi thật. Nếu thiếu Activity test launch thì case không được gọi PASS. `IdlingRegistry` có thể dùng trong `@Before/@After`, nhưng phải đặt **trước tác vụ** và cleanup ngay cả khi test fail.

## 21. Espresso idler có thể làm test *treo* nếu thiết kế sai

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| `increment()` nhưng không `decrement()` khi exception | Espresso không bao giờ idle | `finally`, cancellation paths, unit test counter |
| Decrement **trước** UI callback | Espresso tiếp tục khi UI chưa render | Decrement sau khi cập nhật state |
| Idler dùng cho WebSocket sống mãi | Không bao giờ đạt idle | Track hữu hạn request/mốc trạng thái |
| Đăng ký sau khi request đã chạy | Bỏ sót busy transition | Register trước trigger |
| Reuse idler của case khác | Leaked counter làm fail ngẫu nhiên | Isolation/unregister/reset đúng |
| Dùng `isIdleNow()` gọi network blocking | Deadlock/UI hang | Method chỉ đọc trạng thái, trả ngay |
| `decrement()` dưới 0 | Lỗi counter | Mọi increment có đúng một decrement |
| Idler đại diện “đã sync toàn hệ thống” | WorkManager/eventual sync có thể không hoàn tất | Domain receipt/observability riêng |

**Espresso idleness là tín hiệu đồng bộ test**, không phải thông tin production business. Một task bị lỗi phải dẫn UI đến Error/Unauthorized thay vì giấu lỗi để idler “rảnh”.

## 22. Coroutine unit tests: dùng virtual time cho debounce/retry

Một debounce trong UI chỉ gửi query sau khi người dùng ngừng gõ. Dùng `delay` thật làm test chậm và race.

~~~kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class TicketSearchController(
    private val scope: CoroutineScope,
    private val debounceMs: Long = 300L,
    private val search: (String) -> Unit
) {
    private var pending: Job? = null

    fun onTextChanged(query: String) {
        pending?.cancel()
        pending = scope.launch {
            delay(debounceMs)
            search(query)
        }
    }
}
~~~

Unit test với `runTest`:

~~~kotlin
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class TicketSearchControllerTest {
    @Test
    fun onlyLatestSearchAfterDebounce() = runTest {
        val searches = mutableListOf<String>()
        val model = TicketSearchController(
            scope = backgroundScope,
            debounceMs = 300L
        ) { searches += it }

        model.onTextChanged("p")
        runCurrent() // Cho coroutine bắt đầu chờ virtual delay.

        advanceTimeBy(200L)
        model.onTextChanged("ph")
        runCurrent() // Bắt đầu timer mới tại t=200.

        advanceTimeBy(299L)
        runCurrent()
        assertEquals(emptyList<String>(), searches)

        advanceTimeBy(1L)
        runCurrent()
        assertEquals(listOf("ph"), searches)
    }
}
~~~

**Không mất 500 ms thực**: test scheduler tiến virtual time. Với test `Dispatchers.Main`, dùng `MainDispatcherRule` hoặc injection dispatcher cùng scheduler. Nếu code launch trên một `Dispatchers.IO` thật hoặc dùng `System.currentTimeMillis`, `advanceTimeBy` sẽ không tự điều khiển nguồn đó.

### Không nhầm `advanceUntilIdle()` với “mọi app đã xong”

`advanceUntilIdle()` chạy các coroutine trên scheduler test tới lúc hàng đợi hết việc có thể chạy; không đợi HTTP callback/SDK native/truy cập DB đang ở dispatcher thật. Nếu hệ thống có vòng polling vô hạn, `advanceUntilIdle()` còn có thể chạy quá nhiều bước; thay bằng tín hiệu domain cụ thể và giới hạn.

## 23. WorkManager và scheduler: đừng dùng “sau 5 giây” làm giao kèo

Android có thể trì hoãn background sync vì Doze, App Standby, battery optimizations, network constraints, OEM hoặc process state.

Test hai tầng:

1. **Worker logic:** dùng WorkManager test APIs/DI để đưa scheduler vào điều kiện, kiểm `Result.retry/success/failure` theo fake repository.
2. **UI:** kiểm local outbox status “Đang chờ đồng bộ” rồi chờ **receipt opId** khi controlled test backend phát ACK; không đòi WorkManager thật chạy sau `sleep(5s)`.

~~~text
Sai:
  offline → online → sleep(5s) → assert Đã đồng bộ.

Đúng:
  offline → outbox(op42)=PENDING và UI "Chờ mạng"
  online + worker được trigger theo test driver/fixture
  controlled backend ACK op42
  local outbox(op42)=ACKED
  UI "Đã đồng bộ" với op42
~~~

**Không test được timing guarantee mà OS không hứa.** Khi cần test process death, kiểm persisted local queue và opportunistic rescheduling trên real device; force-stop khác OS kill.

## 24. Click chính xác một lần và trạng thái pending

Flaky test đôi khi gây side effect thật: nếu test timeout rồi tap lại Submit, server nhận hai requests.

### Thiết kế an toàn

- Khi request đang chạy, nút Submit disabled hoặc idempotency key ổn định.
- Nếu HTTP timeout sau backend commit, UI chuyển `UNKNOWN_OUTCOME`, không tự tạo transaction mới.
- UI test chờ `submit_enabled == false` ngay sau tap; sau ACK hoặc error, kiểm trạng thái tiếp theo.
- Backend integration kiểm **một effect** cho một logical operation, dù network attempts >1.
- Test chờ business receipt, không chờ “spinner hết” để mặc định bấm lại.

Một test UI được sửa đúng có thể phát hiện cả lỗi UI và **double-submit business race** chứ không chỉ giảm noise trong CI.

## 25. XCUITest tự đồng bộ gì và không đồng bộ gì?

XCUITest tương tác với app như một người dùng: launch, tap, swipe, type và query accessibility/UI hierarchy. Hệ thống UI automation có các cơ chế đợi nội bộ để app có thể tương tác, nhưng điều đó **không bảo đảm một API chưa hoàn tất hay dữ liệu server đã đúng**.

~~~swift
let app = XCUIApplication()
app.launch()
app.buttons["login_button"].tap()

// Sai: cho rằng login/API chắc xong sau 3 giây.
sleep(3)

app.buttons["ticket_row_42"].tap()
~~~

Vấn đề không phải Swift `sleep` không hoạt động; nó luôn chờ đúng số giây. Vấn đề là **không chứng minh ticket row #42 đã xuất hiện và thuộc account đúng**.

### Một XCUITest có các ranh giới

- **Test runner process:** mã XCTest nhận/sử dụng `XCUIElement`.
- **App under test process:** SwiftUI/UIKit state, repository, network, DB.
- **System UI:** permission prompts, notification dialogs, keyboard.
- **Backend:** response và transaction commit ngoài UI automation.

Không tùy tiện đọc trực tiếp `@State` của app từ XCUITest như trong unit test; hai tiến trình có boundary riêng. Dùng UI accessibility state hoặc test backend/launch fixture được thiết kế có kiểm soát.

## 26. Swift XCUITest: `waitForExistence(timeout:)`

Đường sửa đơn giản cho ví dụ đăng nhập và mở phiếu:

~~~swift
import XCTest

final class TicketNavigationUITests: XCTestCase {
    func testLoginThenOpenTicket() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-fixture", "ticket42"
        ]
        app.launch()

        let login = app.buttons["login_button"]
        XCTAssertTrue(
            login.waitForExistence(timeout: 5),
            "Không thấy nút đăng nhập"
        )
        login.tap()

        let ticket = app.buttons["ticket_row_42"]
        XCTAssertTrue(
            ticket.waitForExistence(timeout: 10),
            "Phiếu #42 không xuất hiện sau login"
        )
        XCTAssertTrue(
            ticket.isHittable,
            "Phiếu tồn tại nhưng không tương tác được"
        )
        ticket.tap()

        let heading = app.staticTexts["ticket_detail_42"]
        XCTAssertTrue(
            heading.waitForExistence(timeout: 5),
            "Không mở đúng màn hình phiếu #42"
        )
    }
}
~~~

**Điều kiện của skeleton:** App phải có `accessibilityIdentifier` tương ứng, fixture tài khoản test riêng và route được chặn ở cấu hình test. `waitForExistence` trả `true` khi element **tồn tại**, **không** mặc nhiên thấy được/click được. `isHittable` có thể thay đổi khi đang animate/scroll; với bước tương tác cần chờ trạng thái phù hợp, không chụp snapshot ngay và giả nó ổn định.

Nguồn: [Apple — XCUIElement](https://developer.apple.com/documentation/xcuiautomation/xcuielement).

## 27. Chờ `label`/`isEnabled` thay vì chỉ chờ element tồn tại

Một label sync status đã xuất hiện từ khi màn hình load, nhưng đổi từ `"Đang gửi"` sang `"Đã đồng bộ"` sau khi server ACK. `waitForExistence` trên label này **trả ngay** dù nội dung còn “Đang gửi”.

Dùng predicate expectation:

~~~swift
import XCTest

final class SyncStatusUITests: XCTestCase {
    func testSubmitDisplaysAcknowledgedState() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-fixture", "sync_ack"
        ]
        app.launch()

        let submit = app.buttons["submit_ticket_42"]
        XCTAssertTrue(
            submit.waitForExistence(timeout: 5)
        )
        submit.tap()

        let status = app.staticTexts["ticket_sync_status"]
        XCTAssertTrue(
            status.waitForExistence(timeout: 5)
        )

        let isAcknowledged = NSPredicate(
            format: "label == %@",
            "Đã đồng bộ"
        )
        let expectation = XCTNSPredicateExpectation(
            predicate: isAcknowledged,
            object: status
        )

        let result = XCTWaiter.wait(
            for: [expectation],
            timeout: 10
        )
        XCTAssertEqual(
            result,
            .completed,
            "UI không chuyển sang trạng thái đã ACK"
        )
    }
}
~~~

**Tại sao tốt hơn `sleep(10)`?** Nếu server trả kết quả sau 200 ms, predicate có thể hoàn tất sớm; nếu không ACK, test fail có deadline rõ. Đây vẫn là **assertion UI**; nếu fixture app hiển thị “Đã đồng bộ” khi backend chưa commit, test E2E phải có thêm backend receipt assertion.

Nguồn: [Apple — XCTNSPredicateExpectation](https://developer.apple.com/documentation/xctest/xctnspredicateexpectation), [XCTWaiter](https://developer.apple.com/documentation/xctest/xctwaiter).

## 28. XCUITest: chờ spinner biến mất phải đi kèm outcome

~~~swift
let app = XCUIApplication()
let loading = app.otherElements["ticket_loading"]

// API hỗ trợ ở phiên bản XCUITest đang dùng:
XCTAssertTrue(
    loading.waitForNonExistence(timeout: 10)
)

// Sau đó vẫn phải kiểm đúng nhánh success/error.
XCTAssertTrue(
    app.buttons["ticket_row_42"]
        .waitForExistence(timeout: 5)
)
~~~

Nếu target toolchain không hỗ trợ `waitForNonExistence(timeout:)`, dùng `XCTNSPredicateExpectation` với `exists == false`, sau đó assert success node. **Đừng coi “loading biến mất” là “dữ liệu thành công”.** Nó cũng biến mất khi error, cancel, 403 hoặc app điều hướng sang trang khác.

### Đợi một nút `isEnabled == true`

~~~swift
let submit = app.buttons["submit_ticket_42"]

let enabled = XCTNSPredicateExpectation(
    predicate: NSPredicate(
        format: "enabled == true"
    ),
    object: submit
)
XCTAssertEqual(
    XCTWaiter.wait(for: [enabled], timeout: 5),
    .completed
)
~~~

Có thể dùng API mới `wait(for:toEqual:timeout:)` trên `XCUIElement` khi Xcode/iOS test toolchain hỗ trợ; ví dụ predicate này dễ tương thích với nhiều bộ test.

## 29. XCTest `async/await` khác XCUITest polling

**Unit/integration test** đang chạy trong test target có thể gọi Swift async service trực tiếp:

~~~swift
import XCTest

struct Ticket: Equatable, Sendable {
    let id: String
}

protocol TicketFetching: Sendable {
    func fetch() async throws -> [Ticket]
}

final class TicketRepositoryTests: XCTestCase {
    func testControlledFetchReturnsRightId() async throws {
        let fake = ImmediateTicketFetcher(
            result: [Ticket(id: "42")]
        )

        let tickets = try await fake.fetch()
        XCTAssertEqual(tickets.map(\.id), ["42"])
    }
}

struct ImmediateTicketFetcher: TicketFetching {
    let result: [Ticket]
    func fetch() async throws -> [Ticket] {
        result
    }
}
~~~

`async` test chờ giá trị từ method async thay vì dùng `Thread.sleep`. Tuy nhiên fake trả ngay nên chưa thử luồng `Loading` trung gian; phần dưới dùng fake có **sự kiện hoàn tất do test phát**.

### Callback cũ dùng expectations

~~~swift
func testLegacyCallbackCompletes() {
    let done = expectation(
        description: "Ticket API callback"
    )

    fakeLegacyClient.fetchTickets { result in
        XCTAssertEqual(result.map(\.id), ["42"])
        done.fulfill()
    }

    wait(for: [done], timeout: 5)
}
~~~

`fakeLegacyClient` là seam giả định của project. `XCTestExpectation` là một **signal cụ thể**, không thay thế việc assert dữ liệu đúng. Với `async` tests nên dùng `await fulfillment(of:timeout:)` thay cho block main actor bằng synchronous wait khi phù hợp.

## 30. Swift actor fake có điều khiển response

Để test một request hoàn tất chính xác tại bước do test quyết định, có thể dùng actor giữ continuation:

~~~swift
import Foundation

actor ControlledTicketFetcher: TicketFetching {
    private var pending: CheckedContinuation<[Ticket], Error>?
    private var queued: [Ticket]?

    func fetch() async throws -> [Ticket] {
        if let queued {
            self.queued = nil
            return queued
        }
        return try await withCheckedThrowingContinuation {
            continuation in
            precondition(
                pending == nil,
                "Fake chỉ hỗ trợ một request đang chờ"
            )
            pending = continuation
        }
    }

    func release(_ tickets: [Ticket]) {
        if let pending {
            self.pending = nil
            pending.resume(returning: tickets)
        } else {
            queued = tickets
        }
    }
}
~~~

Đoạn fake trên có contract **một outstanding fetch**, không phải production networking code. **CheckedContinuation phải được resume chính xác một lần**; nếu test không gọi `release`, task có thể treo, vì vậy test cần bounded expectation/teardown hoặc thêm cancellation handler vào fake. Actor ở đây bảo vệ shared test state, nhưng các phương thức async có thể reentrant qua `await`; không tự coi actor giải quyết mọi race của coordinator.

### Kiểm trong XCTest

~~~swift
final class ControlledFetcherTests: XCTestCase {
    func testFetchFinishesAfterRelease() async throws {
        let fake = ControlledTicketFetcher()

        let task = Task {
            try await fake.fetch()
        }

        // release có thể đến trước hoặc sau fetch đăng ký
        // continuation; fake lưu queued result để không mất event.
        await fake.release([Ticket(id: "42")])

        let tickets = try await task.value
        XCTAssertEqual(tickets.map(\.id), ["42"])
    }
}
~~~

Test kiểm không mất kết quả khi release sớm; muốn chứng minh **chưa hoàn tất trước release**, thêm trạng thái `started`/`completed` và một event barrier độc lập. Test này **không** chứng minh app process XCUITest đang nhận server response; cần UI test seam ở phần sau.

## 31. Đưa deterministic fixture vào app iOS một cách an toàn

Một UI test không nên sửa trực tiếp `AppStore`/`UserDefaults` của người dùng thật. Dùng một **test-only composition root**:

~~~text
Test runner:
  launchArguments = ["-uiTesting", "-scenario=ticket42_slow"]

App under test, test/debug build only:
  parse scenario
  inject FakeTicketRepository / test server endpoint
  initial UI state = Loading
  controlled response = Ready(ticketId=42)
  accessibilityIdentifier = ticket_row_42

XCUITest:
  waitForExistence(ticket_row_42)
  assert đúng route/labels/account scope
~~~

### Quy tắc bảo mật

- `-uiTesting`/fixture chỉ được bật trong **test build** có signature/environment phù hợp; không tạo lỗ hổng bypass auth trên production app.
- Nếu dùng staging backend, seed test accounts/records và reset sau case, không dùng dữ liệu thật.
- Nếu test runner cần “release response” từ ngoài app, thiết kế **test server control API** có xác thực và chỉ mở trong test network; không giả XCUITest có thể gọi `source.release()` trong bộ nhớ của process app.
- App khởi động từ launch arguments có thể test startup race, nhưng fixture phải không tự cho test qua bằng cách bỏ kiểm domain thật nếu mục tiêu là E2E.

Một test seam tốt cho phép giữ API response **đến khi UI đang ở Loading**, sau đó phát Ready/Error, làm race có thể tái hiện thay vì “chỉ fail khi CI chậm”.

## 32. SwiftUI animations, Combine và debounce

Một view có animation/Combine publisher có thể chậm hoặc emit lại:

- **Đơn vị logic:** inject `Clock`/scheduler dùng test clock, kiểm debounce mà không chờ real 300 ms.
- **UI automation:** chờ accessibility value/identifier xuất hiện hoặc `isEnabled` thay đổi.
- **Animation:** với mục tiêu nội dung, chờ trạng thái kết thúc; với animation test, đo/kiểm frames trên toolchain phù hợp.
- **Publisher vô hạn:** không bao giờ “toàn bộ app idle” theo nghĩa mọi stream kết thúc; chờ **mốc dữ liệu cần thiết**.

Ví dụ anti-pattern:

~~~swift
searchField.typeText("pin")
sleep(1)
XCTAssertTrue(resultsLabel.exists)
~~~

Đường đúng: đợi `search_results_for_pin` xuất hiện với deadline, kiểm item IDs, trường hợp empty/error riêng. Debounce test unit dùng test scheduler riêng; XCUITest không nên phụ thuộc đúng một số ms của gesture/keyboard.

## 33. Permission dialogs: có thể là app UI hoặc system UI

Android và iOS system permission prompts **không đồng nhất** theo OS, cấp quyền trước đó, limited access, chọn “Allow Once” hoặc policy thiết bị.

Test cần chia:

1. **Business screen trước permission:** app giải thích mục đích có ngữ cảnh.
2. **System prompt:** chủ động chọn grant/deny bằng test harness nếu hỗ trợ và quyền phù hợp.
3. **App fallback:** denial không crash, có lựa chọn khác.
4. **Later re-entry:** khi đã cấp quyền, prompt có thể không hiện lại.
5. **Revocation:** quyền bị rút khi app background, foreground cần recheck.

### Đừng chờ dialog 3 giây rồi bấm tọa độ

- Trên Android dùng UIAutomator/permission test rules/`pm grant` trong môi trường test thích hợp, tùy API/version.
- Trên iOS dùng XCUITest UI interruption monitor hoặc precondition/reset authorization theo test environment, đối chiếu OS version.
- Không sử dụng lệnh điều khiển quyền thực trên máy của người dùng hoặc trong production.
- **Nếu test case cần denied path**, “không hiện prompt” có thể do quyền đã được cấp từ lần trước — đó là **fixture error**, không phải PASS.

Test cần assert **trạng thái permission thực** và màn hình fallback, không chỉ screenshot của một prompt.

## 34. Push, deep links và lifecycle không có lịch cố định

Một push request được backend chấp nhận **không** bảo đảm OS sẽ giao banner ngay; một BGTask được schedule không hứa chạy đúng giờ. UI test nên dùng:

- **Deep link trực tiếp** trong harness để kiểm routing/auth cold start; push integration test riêng nếu cần APNs/FCM thật.
- **Push payload giả** được inject qua test-only notification handler để thử logic định tuyến, không coi tương đương delivery end-to-end.
- **App foreground/background** do test harness điều khiển, chờ lifecycle observable state khi trở lại.
- **Process death** bằng kịch bản riêng, reload persisted state, không dựa trên singleton còn trong RAM.
- **Offline→online:** fake network controlled state và outbox/receipt signal; không `sleep(10)` chờ OS scheduler.

Đặc biệt, case “notification mở ticket #42” phải kiểm user session đúng account. Một deeplink hiển thị sai tài khoản là lỗi bảo mật, không nên quarantine với nhãn flaky.

## 35. Accessibility và localization cũng ảnh hưởng đồng bộ

Một locator dùng text “Đăng nhập” có thể fail khi locale English. Một locator dùng index `buttons.element(boundBy: 2)` có thể đổi khi Dynamic Type hoặc VoiceOver layout thay đổi.

**Cách bền hơn:**

- Android `Modifier.testTag("login_submit")`, View ID đúng, semantics mô tả role/disabled.
- iOS `accessibilityIdentifier="login_submit"` ổn định, `accessibilityLabel` địa phương hóa cho người dùng.
- Chờ identifier và trạng thái `isEnabled`/`isHittable` đúng; không chờ “tên nút” tiếng Việt nếu test chạy nhiều locale.
- Với TalkBack/VoiceOver, test tiếp cận nội dung thật, không tạo test tag làm mất semantic label.
- Màn hình error/toast transient cần `announcement`/persistent status cho người dùng cần assistive tech, và test đọc được trạng thái.

**Một test ít flaky nhưng phá accessibility vẫn không đạt chất lượng.** Cả hai phải được kiểm.

## 36. Chờ thành công cũng phải kiểm **đúng đối tượng**

Ví dụ hai phiếu #42 và #43 cùng xuất hiện sau API. Test chỉ chờ `ticket_row` bất kỳ rồi tap row đầu tiên có thể PASS nhầm #43.

~~~text
Sai:
  waitUntil at least one item exists
  tap first item
  assert "Chi tiết" heading exists

Đúng:
  waitUntil ticket_row_42 exists
  assert row's ticket identity and current account
  tap ticket_row_42
  waitUntil detail_ticket_42 exists
  assert route/resource ID #42, không chỉ heading chung
~~~

**Phân biệt positive/negative assertions:**

- `ticket_row_42` phải xuất hiện.
- Không xuất hiện item thuộc account B khi đang login A.
- Không có duplicate `ticket_row_42` nếu backend gửi cùng page hai lần.
- Lỗi 401 phải dẫn `unauthorized`, không render cached private detail.

### Tránh “test tự làm bug biến mất”

Đừng tự động reset mock server/refetch vô hạn đến khi nhìn thấy đúng UI; test phải kiểm **lần gọi hợp lệ** và event history. Mỗi retry trong test harness cần được phân biệt với retry hợp lệ của ứng dụng.

## 37. Timeouts: ngân sách hữu hạn nhưng không ngủ hết ngân sách

Một test suite cần **đồng hồ đo đúng loại**:

| Điều kiện | Timeout minh họa | Khi timeout |
|---|---:|---|
| Compose local recomposition | Framework auto sync | UI tree diagnostic, check endless animation |
| UI node xuất hiện sau fake response | 5 s | Fail với trạng thái Ready/Error/Loading |
| XCUITest navigation trên simulator | 5–10 s | Screenshot + hierarchy + route |
| Staging login API có độ trễ kiểm soát | 10 s | Lỗi network/fixture hoặc regression |
| Backend receipt sau thử submit | 15 s | UNKNOWN/failed, không mặc nhiên resend mới |
| External push delivery | Theo test integration riêng | Không suy OS luôn giao đúng hạn |
| WorkManager/BGTask hoàn tất | Không có SLA đúng phút | Test recovery eventual theo policy |

**Các con số trên chỉ là ví dụ**, không phải mặc định Google/Apple. Chọn từ SLA/CI hardware, timeout của test backend và error budget; phải có **upper bound** để CI không treo vô hạn.

### Phân biệt hai nhóm timeout

- **Action readiness timeout:** UI chưa ở điều kiện cần thiết → fail trước khi click.
- **Outcome timeout:** action đã xảy ra nhưng kết quả chưa xác định → giữ bằng chứng để tìm product bug, tránh tạo request thứ hai ngoài ý muốn.

Đặt một timeout duy nhất 120 giây cho mọi assertion khiến bug bị phát hiện rất chậm và che nguồn lỗi.

## 38. Polling hữu hạn có diagnostic tốt hơn retry vô hạn

Một wait helper cần:

1. Chấp nhận **condition** theo domain/UI cụ thể.
2. Có **deadline monotonic**, không dùng đồng hồ wall time có thể bị đổi.
3. Poll interval hợp lý hoặc event-driven theo framework API.
4. Dừng ngay khi condition đúng.
5. Không mutate app khi đang polling.
6. Trả thông báo khi timeout: last observed state, expected state, build/OS, source trace.
7. Tôn trọng cancellation và teardown; không để background poller chạy sang case sau.

**Tuyệt đối không** tự viết busy loop `while (!node.exists) { }` trên main/UI thread. Các API sẵn có của Compose Test và XCUITest phù hợp hơn vì chúng phối hợp với hệ thống test/automation.

### Tình huống một event đi qua quá nhanh

Giả sử error banner xuất hiện 80 ms rồi biến mất; polling mỗi 500 ms có thể bỏ lỡ. Đó không chỉ là flaky test: một thông báo quan trọng quá ngắn có thể là lỗi UX/accessibility. Nếu muốn test **event đã xảy ra**, dùng event recorder/StateFlow test observer; nếu muốn test **người dùng thấy được lỗi**, thiết kế persistent actionable status thay vì transient toast quá ngắn.

## 39. UI hierarchy và screenshot là chứng cứ, không chỉ để trang trí

Khi wait thất bại, báo cáo có ích cần chứa:

- Test ID, scenario ID, app build/commit, device/OS, locale, clock/timeout.
- Expected node/identifier/predicate và observed state cuối.
- UI hierarchy/screenshot đã khử dữ liệu riêng tư.
- App state `Loading/Ready/Error/Unauthorized`, account scope giả.
- Network request/response mock IDs, latency và backend receipts.
- Espresso idling counters, Compose test clock/dispatcher state hoặc XCTest waiter outcome.
- Số lần retry, navigation destinations, lifecycle events.
- Seed và shard/test order của CI, để tái hiện.

**Không ghi raw auth tokens, email người dùng thật, ảnh nhạy cảm hoặc nội dung phiếu** vào screenshots/logs. Nếu cần attachment chứng cứ, dùng test account/test data đã redacted và quyền truy cập phù hợp.

### `XCUIElement.debugDescription` không phải API assertion

Có thể lưu bản mô tả UI tree để chẩn đoán, nhưng Apple không hứa cấu trúc chuỗi này ổn định. **Đừng parse `debugDescription` thành locator**. Dùng accessibility identifiers/properties chính thức cho assertions.

## 40. Triage flaky test theo biểu hiện

| Biểu hiện | Nghi ngờ | Điều nên kiểm trước |
|---|---|---|
| Fail chỉ ở CI tải cao | Chờ theo wall clock, resource contention | Event timeline, row ready time |
| Fail khi chạy toàn suite, pass riêng | Shared fixture/idler/DB/account | Test order/shard isolation |
| Fail sau locale đổi | Locator dựa text | Stable IDs, locale pin |
| Fail khi animation bật | Query khi đang transition | Compose test clock/XCUI predicate |
| Fail khi network có jitter | Không có test seam, sleeps | Controlled response |
| Fail khi Android API nâng | Permission/OS lifecycle khác | Manifest/state & device logs |
| Fail khi app background | Scheduler bị OS trì hoãn | Persisted state/retry policy |
| Fail đúng một OEM | Rendering/keyboard/permission | Real-device reproduction |
| Fail sau user switch A→B | Late callback, data leak | Security bug, không quarantine |
| Fail lâu bất thường rồi timeout | Idler counter leak/stream never idle | Register/decrement/lifecycle |
| Fail khi chạy song song | Staging account/record collisions | Per-shard fixture keys |
| Fail khi 401/409 | Test chỉ chờ success, không phân nhánh | Domain state and error UI |

**Triage bắt đầu từ phân loại nguyên nhân**, không bắt đầu bằng tăng timeout gấp đôi hay retry test 3 lần để che lỗi.

## 41. Flaky metrics: tính đúng theo số lần chạy

Một chỉ số đơn giản trong môi trường **controlled fixture**:

~~~text
Failure rate per identical test:
  failed runs / total runs

Pass rate:
  passed runs / total runs

Flaky evidence:
  same code, controlled equivalent fixture
  → both PASS and FAIL observed
  → investigate state/timing/environment.
~~~

Ví dụ 30 lần chạy, 3 lần fail:

\[
\text{failure rate}=\frac{3}{30}\times 100\%=10\%.
\]

Không thể tuyên 3 lần FAIL đều là “flaky” nếu có một regression thật xuất hiện ở bản build mới. Cần so **build, seed, device, account, backend version và testcase definition**.

### Đừng ngộ nhận retry-all giúp chất lượng

Nếu một test có xác suất fail 10% độc lập mỗi lần và tự retry tối đa 3 lần cho tới khi PASS, xác suất **vẫn đỏ sau 3 lần** lý tưởng là:

\[
0.1^3 = 0.001=0.1\%.
\]

Điều đó **không sửa race**, chỉ làm dashboard có vẻ đẹp. Giả thiết độc lập thường không đúng với product bug/dữ liệu test hỏng; một lỗi nghiêm trọng có thể fail mọi lần, hoặc vô tình pass khi retry làm app đổi state.

**Ghi first-attempt result** và retry outcomes để triage; không chỉ lưu kết quả cuối sau auto-retry.

## 42. Parallel CI, device farms và test order

Khi chạy nhiều shards Android/iOS:

- Mỗi shard có unique test account/ticket IDs, không dùng một tài khoản staging chung.
- Pin app build, backend contract, locale/timezone, device OS class.
- Không dùng cùng server idempotency key giữa hai test độc lập.
- Tắt hoặc cố định feature flags theo scenario.
- Reset app local DB/Keychain/SharedPreferences và permissions theo policy, không vô ý phá dữ liệu người thật.
- Giới hạn số emulators/simulators theo RAM/CPU của host.
- Log app cold/warm startup và network fixture latency.
- Đối chiếu test “chạy riêng” với “chạy sau case X” để tìm leaked global state.
- Đảm bảo các scripts reset phần cứng không chạy song song trên một device.
- Test teardown luôn unregister idlers, close sessions, cancel fake tasks.

**Một framework sync tốt vẫn thất bại nếu test dùng chung database bị sửa bởi shard khác.** Isolation và đồng bộ là hai điều kiện cần độc lập.

## 43. Fault injection để biến race ngẫu nhiên thành deterministic regression

Thay vì hy vọng CI chậm đủ để tái hiện, inject delay/lỗi **ở đúng ranh giới**:

| Cut point | Inject | Assertion |
|---|---|---|
| C0: trước tap | UI Loading | Nút phù hợp enabled/disabled |
| C1: sau tap, trước API send | Hold controlled executor | UI Loading, không `Ready` giả |
| C2: API request gửi, response chưa đến | Controlled fake promise | Không tap row chưa tồn tại |
| C3: response xong, trước UI state update | Hold state publish | UI vẫn Loading |
| C4: state Ready, trước frame render | Compose clock paused / UIKit transition | Wait theo semantics |
| C5: row visible nhưng bị overlay che | Modal/keyboard | `isHittable`/clickability |
| C6: backend commit, response mất | Drop ACK | UNKNOWN, không double submit |
| C7: logout A rồi late callback A | Release fake response | Không rò dữ liệu A sang B |
| C8: API trả 401/403 | Controlled error | Error/auth UI đúng, no fake success |
| C9: API trả empty list | Empty outcome | Test không đợi row vô hạn |
| C10: permission denied | OS/test fixture | Fallback hiển thị |
| C11: process death trước render | Kill/relaunch | Persisted state đúng |
| C12: idling resource callback không trả | Leak simulation | Timeout chẩn đoán, không im lặng |

Mỗi cut point có thể được kích hoạt với fake clock/latch ở **test harness**, không phải sleep trong app. Cần tách kiểm thử network response lost (server đã commit) khỏi socket error trước khi server thấy request.

## 44. Root-cause workflow: từ CI fail đến sửa gốc

~~~mermaid
flowchart TD
  A["CI: test FAIL không ổn định"] --> B["Kiểm build/fixture/seed/test order"]
  B --> C{"Đây là product bug hay test synchronization?"}
  C -->|"Bug sản phẩm"| D["Tạo issue P0-P3, thêm negative oracle"]
  C -->|"Sync/fixture"| E["Xác định event chưa được chờ"]
  E --> F["Chọn UI semantics / idler / fake completion"]
  F --> G["Inject lỗi ở cut point"]
  G --> H["Chạy nhiều lần trên các môi trường"]
  H --> I{"Tỷ lệ fail + invariants đã ổn?"}
  I -->|"Không"| B
  I -->|"Có"| J["Bảo lưu seed/evidence, bỏ fixed sleep"]
  D --> K["Fix production logic + regression"]
  K --> H
~~~

**Một PR “sửa flaky” phải mô tả nguyên nhân và bằng chứng**: trước khi sửa fail ở event nào; sau sửa chờ signal nào; không che timeout thành skip; performance suite thay đổi ra sao.

### Quarantine có kiểm soát

Chỉ quarantine test nếu:

- Đã phân loại không phải P0/P1 data/privacy/auth risk.
- Có bug ID, owner, phạm vi, ngày hết hạn và một test/evidence thay thế nếu critical path.
- Giữ metric first-attempt fail, không tự bỏ test khỏi release suite vĩnh viễn.
- Không đổi assertion đúng thành kiểm “any screen exists”.

## 45. Release gate cho UI test reliability

Một bộ gate **ví dụ nội bộ** trước phát hành:

| Gate | Điều kiện PASS | Không đạt |
|---|---|---|
| `F-CRIT` | 100% các critical user journeys chạy đúng build, PASS trên OS tương ứng | BLOCK |
| `F-SYNC` | Không có fixed-sleep làm điều kiện thành công; wait có signal/deadline | BLOCK nếu critical |
| `F-STATE` | Loading/Ready/Empty/Error/Unauthorized đều có oracle rõ | BLOCK khi thiếu đường quan trọng |
| `F-IDLE` | Idlers đăng ký/dọn đúng; không leak busy state | BLOCK hoặc fix |
| `F-DATA` | Submit/restore chỉ báo success sau receipt đúng | BLOCK |
| `F-SEC` | Không cross-account leak, không bypass permission/authorization | BLOCK |
| `F-RETRY` | Timeout, retry, cancellation không gây duplicate side effects | BLOCK |
| `F-CI` | Test chạy lặp trên device/OS matrix có first-attempt metrics | INSUFFICIENT nếu thiếu |
| `F-A11Y` | Stable accessibility semantics và critical paths cho screen reader | BLOCK nếu P0/P1 |
| `F-OPS` | CI traces/screenshots redacted, owner triage, rollback/test quarantine policy | INSUFFICIENT nếu thiếu |

**Các threshold là ví dụ để học**, không phải tiêu chí chung bắt buộc của Apple/Google. Một UI suite 99,9% pass vẫn **NO-GO** nếu test bỏ lọt việc user B nhìn thấy dữ liệu A. Flakiness là vấn đề độ tin cậy của evidence; security/data correctness là vấn đề sản phẩm.

### Phân biệt ba trạng thái quyết định

- `PASS`: test đã chạy đúng artifact, đủ cases, assertion đúng.
- `BLOCK`: test fail hoặc invariant/security vi phạm.
- `INSUFFICIENT_EVIDENCE`: test not run, telemetry thiếu, build/fixture không khớp.

Không được gọi một ca `NOT RUN` là PASS chỉ vì đồng bộ đã tốt trên máy khác.

## 46. Ma trận 80 ca kiểm thử nhằm giảm flaky test

Đây là **test plan**, không phải kết quả đã chạy. Mọi ca có mặc định **NOT RUN** cho tới khi được thực thi trên đúng build/OS/fixture và có evidence. Test IDs dùng tiền tố `UF` (*UI Flakiness*), không ám chỉ mọi lỗi là lỗi của test: một số ca cố tình kiểm **product bug thật**.

| ID | Kịch bản | Oracle mong đợi |
|---|---|---|
| UF-01 | API ready sau 0,2 s | Wait theo trạng thái trả sớm, không sleep 3 s |
| UF-02 | API ready sau 3,4 s | Deadline 5 s PASS; sleep 3 s quá sớm |
| UF-03 | API ready sau 4,8 s | Deadline 5 s PASS |
| UF-04 | API chỉ ready sau 5,5 s với deadline 5 s | FAIL đúng timeout, không tự sửa gate |
| UF-05 | API 401 | Auth UI, không đợi success row vô hạn |
| UF-06 | API 403 | Access-denied UI, không lộ cached data |
| UF-07 | API 500 | Error state, retry action |
| UF-08 | API 200 nhưng zero results | Empty state, không false success |
| UF-09 | Spinner biến mất vì error | Success assertion không PASS |
| UF-10 | Node tồn tại nhưng overlay che | Không tap nếu chưa hittable |
| UF-11 | Node row #43 xuất hiện trước #42 | Chờ đúng identifier #42 |
| UF-12 | Hai row trùng #42 | Test phát hiện duplicate |
| UF-13 | Account A logout, B login | Không hiện row/cached detail A |
| UF-14 | Late response A vào session B | Generation/scope guard |
| UF-15 | Login token expired | Wait nhánh reauth, không retry vô hạn |
| UF-16 | App cold start từ deeplink | Đúng route sau login |
| UF-17 | Animation Compose chưa kết thúc | Virtual clock/semantics đúng |
| UF-18 | Compose `autoAdvance=false` | Test bước frames chủ động |
| UF-19 | Compose external request không tracked | `waitUntil`/fake completion |
| UF-20 | Compose node idle nhưng server chưa ACK | Không báo domain success |
| UF-21 | Compose `waitUntilAtLeastOneExists` | Chờ đúng tag, đúng timeout |
| UF-22 | Compose `waitUntilDoesNotExist` | Sau spinner vẫn assert outcome |
| UF-23 | Compose `runOnIdle` | Đọc state sau idle, không block network |
| UF-24 | Compose state từ background thread | Thread-safety/snapshot visibility |
| UF-25 | Compose tag trôi theo list index | Test dùng stable ID thay index |
| UF-26 | Compose loading/error/empty/ready | Tất cả branch có expected semantics |
| UF-27 | Espresso đăng ký idler trước request | Không bỏ busy transition |
| UF-28 | Espresso đăng ký idler sau request | Test phát hiện thiếu coverage |
| UF-29 | CountingIdlingResource increment/decrement | Balanced counter |
| UF-30 | Exception giữa request | Counter decrement trong finally |
| UF-31 | Executor reject task | Idler không kẹt BUSY |
| UF-32 | Main callback posted nhưng chưa render | Idler không idle quá sớm |
| UF-33 | WebSocket connection lâu dài | Không track như finite request |
| UF-34 | Idler leaked giữa test cases | Teardown/unregister/reset đúng |
| UF-35 | Idler `isIdleNow` block main thread | Test phát hiện deadlock/hang |
| UF-36 | Espresso `onView` bấm trước data ready | Idler/ready assertion ngăn race |
| UF-37 | Coroutine debounce 300 ms | Virtual time chọn latest query |
| UF-38 | Coroutine retry backoff | Fake clock kiểm interval |
| UF-39 | `Dispatchers.IO` thật trong unit test | Test phát hiện virtual-clock escape |
| UF-40 | `advanceUntilIdle()` gặp polling vô hạn | Test không treo, wait bounded |
| UF-41 | WorkManager delayed vì network constraint | Queue vẫn pending và được phục hồi |
| UF-42 | WorkManager chạy 2 workers cùng op | Một business effect |
| UF-43 | Android Activity recreation | Dữ liệu và UI ready đúng |
| UF-44 | Android process death sau local save | DB/outbox bền vững |
| UF-45 | Android permission denied | Fallback, không sleep chờ dialog |
| UF-46 | Android TalkBack label/role | Accessibility semantics đúng |
| UF-47 | XCUITest element chưa tồn tại | `waitForExistence` returns before deadline nếu ready |
| UF-48 | XCUITest element tồn tại nhưng offscreen | Không kết luận hittable |
| UF-49 | XCUITest label đổi từ Sending→ACK | Predicate chờ label đúng |
| UF-50 | XCUITest element mất khi loading kết thúc | Chờ absence + outcome |
| UF-51 | XCTest async service completion | Await signal, không sleep |
| UF-52 | XCTest callback completion | Expectation fulfills một lần |
| UF-53 | Swift controlled fake release trước fetch | Không mất response |
| UF-54 | Swift controlled fake không release | Bounded timeout + cleanup |
| UF-55 | Swift actor method reentrant khi await | Không duplicate operation |
| UF-56 | iOS test runner khác app process | Dùng test seam, không share RAM giả |
| UF-57 | iOS launch fixture chỉ trong test build | Không bypass production auth |
| UF-58 | iOS camera permission prompt đã được cấp từ trước | Test setup reset đúng |
| UF-59 | iOS camera denied | Fallback, không crash |
| UF-60 | iOS VoiceOver/Dynamic Type | Stable identifiers + accessible label |
| UF-61 | iOS background/foreground lifecycle | Restore state, không chờ N giây |
| UF-62 | APNs/FCM accepted nhưng OS chưa deliver | Không suy banner đã hiện |
| UF-63 | Notification route từ cold start | Account/route đúng |
| UF-64 | Offline submit chờ WorkManager | UI chỉ báo Pending đến receipt |
| UF-65 | Server commit nhưng ACK bị drop | Same opId retry, một effect |
| UF-66 | Retry click Submit lần hai | Không tạo business operation mới |
| UF-67 | Backend 409 conflict | Conflict UI, không success giả |
| UF-68 | Remote config/locale đổi giữa test | Fixture pinned, locator stable |
| UF-69 | Hai CI shards dùng cùng ticket ID | Isolation, không race |
| UF-70 | Test khác để lại login/account/cache | Clear/reset setup chính xác |
| UF-71 | Test fail chỉ trên low-RAM device | Triage process/resource/product race |
| UF-72 | Device farm throttled CPU | Timeout/ready semantics chứ không sleep lớn |
| UF-73 | Screenshot có token/PII | Redaction/security gate |
| UF-74 | UI debugDescription bị parse làm locator | Không dùng unsupported tree format |
| UF-75 | 30 runs có 3 lần fail | Tính 10% first-attempt failure |
| UF-76 | Auto-retry che fail lần đầu | Lưu first-attempt và retry outcomes |
| UF-77 | Test bị quarantine dù có leak account | BLOCK, không quarantine P0/P1 |
| UF-78 | Critical case NOT RUN | INSUFFICIENT_EVIDENCE |
| UF-79 | Fixture của RC trước dùng cho build mới | Evidence không cùng artifact |
| UF-80 | Không chạy device/backend UI tests thật | Ghi NOT RUN, không báo PASS |

### Thực hiện theo tầng

- **Unit:** fake clock, reducer, coroutine debounce, retry, account generation.
- **Component UI:** Compose controlled state/idler, XCUITest/XCTest fake fixture.
- **Integration:** app build ↔ staging backend, idempotency receipt, error/empty/auth.
- **Device:** Android low-RAM/OEM/OS; iPhone/iPad hỗ trợ, permission, background/foreground.
- **CI repeated runs:** để đo first-attempt reliability, seed, test order, shard.
- **Security:** account leak, token logging, fixture bypass trong release.

Không bắt người học thực thi 80 ca trên mỗi thiết bị nếu case **không áp dụng**; cần đánh `NOT APPLICABLE` với lý do và chỉ gọi PASS khi thực chạy kèm bằng chứng.

## 47. Bài thực hành: đo flaky và kiểm đúng trạng thái

### 47.1. Bối cảnh và dữ liệu cố định

Đây là **một fixture đào tạo tự chứa**, không phải dữ liệu user thật hoặc kết quả CI đã chạy. Mọi thời điểm xảy ra ngày **15/12/2026**, theo **Asia/Ho_Chi_Minh (UTC+7)**.

**Ứng dụng:** Phiếu hiện trường 2.9.0 (RC-02). Android buildCode `2907`, iOS buildNumber `509`, backend test contract `tickets-v4`. Hai thiết bị:

- **Android D:** Android test build có Compose, fake-controlled list source, idempotent submit API và outbox; user **A** ban đầu.
- **iPhone I:** iOS test build có XCUITest fixture/test backend; user **A** ban đầu.
- **User B:** account riêng, **không** có quyền đọc phiếu #42.
- Backend ban đầu: ticket **#42 revision 8**, note “Kiểm tra”; chỉ A được đọc/sửa.
- Backend idempotency ledger giữ mỗi `opId + body` và receipt; retry cùng key không tạo effect thứ hai.
- Mỗi lần có server commit trong timeline làm ticket #42 tăng revision **một lần**.
- Các query login/danh sách, filtered search, 401/403, permission dialog và screen transitions **không tăng revision**.
- Tác vụ background được test driver/fixture kích hoạt ở mốc chỉ định; không giả WorkManager/BGTask có SLA chạy đúng giây.
- UI dùng `ticket_row_42`, `ticket_detail_42`, `ticket_loading`, `ticket_error`, `ticket_unauthorized`, `ticket_access_denied`, `ticket_sync_status` và các CTA IDs tương ứng.
- Test backend có thể kiểm và phát **response/ACK có chủ đích**. UI/transport đang Loading không tự có kết quả nếu chưa release.
- `wait(5s)` trong đề là **timeout tối đa**, không phải mỗi test đều tốn 5 giây; tính thời gian kết thúc theo lúc **điều kiện thật xảy ra**, bỏ qua overhead polling nhỏ.
- Một số vòng đọc danh sách lặp với fixture reset; **không cộng các vòng đó thành server mutations**.
- Các ca login chậm được chạy với **hai bản test song song độc lập cùng controlled input** để so `sleep(3s)` và `waitUntil(Ready, timeout=5s)`; không giả hai test chạm chung database hoặc tạo phiếu mới.
- **Không có request hay server mutation ẩn** ngoài những gì ghi ở timeline.

### 47.2. Ba lần tải danh sách độc lập (Android)

| Trial | Thời điểm trigger | Thời điểm row #42 Ready | Độ trễ | `sleep(3s)` | `waitUntil(Ready, 5s)` |
|---|---|---|---:|---|---|
| A1 | 08:00:00.000 | 08:00:00.200 | 0,2 s | PASS nhưng chờ thừa | PASS |
| A2 | 08:01:00.000 | 08:01:03.400 | 3,4 s | FAIL quá sớm tại 03.000 | PASS |
| A3 | 08:02:00.000 | 08:02:04.800 | 4,8 s | FAIL quá sớm tại 03.000 | PASS |

**Đây là ba lần chạy có reset fixture**, cùng test logic và cùng account; network response được điều khiển để có đúng ba độ trễ. `sleep` không có race với dữ liệu khác; lỗi chỉ phát sinh do lựa chọn thời điểm assertion.

### 47.3. Quy tắc “đạt” của bài thực hành

- **Danh sách:** chỉ PASS nếu thấy `ticket_row_42` từ đúng account A và có thể tương tác, trước timeout.
- **iOS:** dùng `XCUIElement.waitForExistence(timeout:5)` cho row; nếu một label tồn tại từ đầu, dùng predicate chờ giá trị mới.
- **Submit:** UI chỉ báo “Đã đồng bộ” sau ACK đúng opId; backend effect count phải là một cho mỗi logical operation.
- **401/403:** phải hiện đúng error/auth/access-denied; chờ `Ready` không phải expected outcome.
- **Session A→B:** không hiển thị dữ liệu A trong B dù callback A đến muộn.
- **Offline:** local outbox ở `PENDING` có nghĩa đã lưu trên thiết bị, chưa là server ACK.
- **Delay > timeout:** nếu data chỉ ready sau deadline, test **FAIL đúng**, không tự coi flaky.
- **Không có test nào được chạy thực tế trong bài**; kết quả bên dưới là lời giải trên fixture.

## 48. Timeline T0–T21: một kịch bản liên tục

| Mốc | Thời gian | Sự kiện và bằng chứng |
|---|---|---|
| T0 | 08:00:00 | Khởi tạo backend ticket #42 rev8; D/I login A trong fixtures của bài. |
| T1 | 08:00:00.000–08:00:00.200 | Android A1 bắt đầu Loading, controlled source release Ready row #42 sau **0,2 s**. |
| T2 | 08:00:03.000 | Bản so sánh `sleep(3s)` của A1 PASS tại giây 3, nhưng lãng phí **2,8 s** sau khi UI đã ready. |
| T3 | 08:01:00.000–08:01:03.400 | Android A2 ready sau **3,4 s**. `sleep(3s)` đã FAIL lúc 08:01:03.000, trong khi `waitUntil(5s)` PASS lúc ready. |
| T4 | 08:02:00.000–08:02:04.800 | Android A3 ready sau **4,8 s**. `sleep(3s)` FAIL lúc 08:02:03.000; `waitUntil(5s)` PASS lúc ready. |
| T5 | 08:05:00.000 | iPhone I thử login A trên fixture, chờ `ticket_row_42` bằng `waitForExistence(timeout:5)`. |
| T6 | 08:05:00.600 | I có row #42/đúng account, wait kết thúc sau khoảng **0,6 s**; phương án `sleep(5s)` giả định sẽ chờ thừa **4,4 s**. |
| T7 | 08:10:00.000 | Android D, session A, tap “Hoàn tất phiếu” tạo **`op-D-42-1`** expectedRev8; UI `Sending`, nút Submit tạm disabled. |
| T8 | 08:10:00.250 | Backend xác minh quyền A và commit `op-D-42-1` → #42 **rev9**, nhưng response/ACK **bị mất**. Client chỉ có `UNKNOWN_OUTCOME`. |
| T9 | 08:10:00.500 | UI framework có thể idle vì attempt đã kết thúc bằng timeout; **không** được hiện “Đã đồng bộ” khi chưa có receipt. |
| T10 | 08:10:01.000–08:10:01.100 | D retry **cùng opId và body**; server trả lại receipt rev9. UI `ticket_sync_status` đổi từ “Đang xác minh” sang **“Đã đồng bộ”** khi ACK được áp. Có **hai mutating HTTP attempts, một effect**. |
| T11 | 08:12:00.000–08:12:00.100 | I gọi danh sách khi session A đã hết hạn; server trả **401**, UI Loading biến mất và hiển thị `ticket_unauthorized`, không hiện `ticket_row_42`. |
| T12 | 08:13:00.000–08:13:00.150 | I reauth A rồi áp bộ lọc “Phiếu hôm nay” do fixture trả **danh sách rỗng**. UI `ticket_empty`, không phải lỗi mạng; backend ticket #42 vẫn tồn tại ở tập dữ liệu tổng. |
| T13 | 08:15:00.000 | D logout A, login B. Cache và mọi trạng thái thuộc A phải được cô lập. |
| T14 | 08:15:00.300 | Một callback load phiếu thuộc session A đến muộn; app B **không** render row #42 hoặc note của A. |
| T15 | 08:16:00.000–08:16:00.120 | B mở direct link ticket #42; backend trả **403**, UI `ticket_access_denied`, không có cached detail A. |
| T16 | 08:18:00 | I/A yêu cầu camera, user từ chối quyền; app hiển thị fallback **“Chọn ảnh có sẵn”**. Không dựa vào số giây prompt hiện. |
| T17 | 08:20:00 | D login lại A, **offline**, sửa ghi chú #42 và tạo **`op-D-42-2`** expectedRev9 trong persisted outbox PENDING. UI “Đã lưu trên thiết bị”. |
| T18 | 08:20:02 | Network khả dụng trở lại, nhưng test **chưa** cho WorkManager gửi; UI vẫn PENDING, không tự kết luận server đã ACK. |
| T19 | 08:20:06.000–08:20:06.400 | Test driver cho worker gửi `op-D-42-2` một lần; backend commit #42 **rev10** và trả receipt lúc 06.400. D chuyển outbox ACKED/UI “Đã đồng bộ”. |
| T20 | 08:23:00.000–08:23:01.200 | I/A mở một modal chuyển cảnh: nút `continue_action` **exists** ngay nhưng bị overlay che, `isHittable=false` đến khi animation kết thúc sau **1,2 s**; test chờ khả năng tương tác. |
| T21 | 08:30:00 | Chốt fixture: backend #42 rev10, **hai logical mutating operations**, **ba HTTP mutating attempts**, **hai server effects**, một response lost/retry; D/A đồng bộ, B không có quyền; các trial A1–A3 và iOS login chỉ là reads. |

### Ranh giới giúp không tính sai

- A1–A3 là **các trial độc lập có reset**; không cộng ba phiên thành ba thay đổi server.
- `sleep(3s)` chỉ **PASS 1/3** trong fixture và fail 2/3 do assertion quá sớm; các `waitUntil(5s)` đều PASS vì độ trễ ≤5 s.
- T8 đã commit nên T10 retry không tăng rev từ 9 lên 10; rev10 chỉ xảy ra sau **op mới tại T19**.
- T9 idle của UI không chứng minh ACK; `UNKNOWN_OUTCOME` cần receipt/reconcile.
- T11 401 và T15 403 là **read/auth errors**, không tính mutating attempts.
- T12 Empty do bộ lọc không xóa ticket #42 khỏi backend.
- T17 offline local save không tăng server rev đến khi T19.
- T18 network trở lại không hứa worker chạy ngay; T19 có **test-driver trigger**.
- T20 `exists` không đồng nghĩa `isHittable`.
- **Không có** một mutation thứ ba hoặc người dùng B được cấp quyền trong dữ kiện.

## 49. Câu hỏi thực hành: phân tích flaky test và trạng thái

Giải bằng dữ kiện **mục 47–48**; không giả thêm request, giờ hay thiết bị. Đừng xem câu hỏi là kết quả QA đã thực thi.

### A. Nhận biết tín hiệu đồng bộ

1. Flaky test khác product bug thật như thế nào? Vì sao lỗi render nhầm account không nên bị gọi là flaky để bỏ qua?
2. Ở A1, UI ready lúc nào? `sleep(3s)` assertion vào lúc nào?
3. Ở A2, tại thời điểm `sleep` kết thúc, UI đã ready chưa? Khoảng chậm hơn là bao nhiêu?
4. Ở A3, tại thời điểm `sleep` kết thúc, UI đã ready chưa?
5. `waitUntil(Ready, 5s)` cho A1/A2/A3 nên PASS/FAIL ra sao? Có nghĩa UI chắc chắn ready trên mọi máy ngoài fixture không?
6. Tại sao `waitForIdle()` Compose/Espresso không tự đồng nghĩa “API load xong”?
7. Nêu hai điều kiện cần kiểm sau khi `ticket_row_42` xuất hiện trước khi tap.
8. Nêu khác nhau giữa Compose `waitUntilAtLeastOneExists`, `waitUntilDoesNotExist`, `runOnIdle` và `mainClock.advanceTimeBy`.
9. Khi test Compose `mainClock.autoAdvance=false`, `waitForIdle()` có bảo đảm animation kết thúc không?
10. `CountingIdlingResource` cần đăng ký trước hay sau request và vì sao phải decrement sau callback cập nhật UI?
11. Khi request trả 401, vì sao đợi row #42 đến timeout không phải thiết kế test tốt?
12. T12 Empty trong màn hình “Phiếu hôm nay” có nghĩa backend đã xóa ticket #42 không?
13. iOS dùng `waitForExistence(timeout:5)` trả kết quả sau khoảng bao lâu ở T5–T6?
14. T20, vì sao `exists=true` vẫn có thể tap thất bại? Cần chờ gì?
15. Khi `ticket_sync_status` đã tồn tại với label “Đang gửi”, dùng `waitForExistence` có đủ để xác nhận ACK không?
16. Phân biệt XCTest async unit fake và XCUITest run ở tiến trình app khác.
17. Có thể gọi `source.release()` trực tiếp trên đối tượng fake trong app process từ XCUITest process không nếu không có test seam/IPC?
18. T16 permission denied có nên được xem là thất bại của ứng dụng nếu fallback hợp lệ xuất hiện?

### B. Phép tính từ fixture

19. Tính số lần PASS/FAIL của `sleep(3s)` trong A1–A3 và tỷ lệ fail trên tổng runs.
20. Tính số lần PASS/FAIL của `waitUntil(Ready, timeout=5s)` và tỷ lệ PASS.
21. A1 fixed wait chờ thừa bao nhiêu giây? iOS fixed wait 5 giây ở T6 sẽ chờ thừa bao nhiêu?
22. Tính tổng độ trễ API của ba trial A1–A3; có nên so trực tiếp với thời gian một test suite khác không?
23. Nếu thêm A4 ready sau 5,5 giây nhưng deadline vẫn 5 giây, `waitUntil` nên làm gì? Có phải flaky không khi fail đúng điều kiện?
24. Từ T7 08:10:00 tới T10 ACK lúc 08:10:01.100 là bao lâu?
25. Từ T17 local submit 08:20:00 tới T19 ACK 08:20:06.400 là bao lâu?
26. Từ mạng trở lại T18 08:20:02 đến khi worker bắt đầu T19 08:20:06 là bao lâu? Đâu là network request time ở T19?
27. Đếm mutating HTTP attempts, unique logical operations và business effects ở T0–T21.
28. T8 response lost có tạo một business effect thứ hai khi T10 retry không? Revision cuối backend là bao nhiêu?
29. Có bao nhiêu request/read bị từ chối với 401 và 403? Có tính là mutating HTTP attempts không?
30. Nếu CI chạy 30 lần một test y hệt và 3 lần fail, first-attempt failure rate là bao nhiêu?

### C. Thiết kế và chặn phát hành

31. Viết **test oracle** cho T7–T10 gồm UI before/after ACK, idempotency ledger và server revision.
32. Viết **test oracle** cho T13–T15 đảm bảo không lộ account A sang B.
33. Vì sao “spinner biến mất” không đủ khi server có thể trả 401, 403, empty hoặc 500?
34. Đề xuất test API/fixture để chủ động kiểm `Loading → Ready` và `Loading → Error` mà không ngủ cố định.
35. Chọn tối thiểu **15** ca UF-xx: phải có Compose, Espresso, coroutine clock, XCUITest, predicate, WorkManager, account isolation và CI.
36. Nêu ba loại bằng chứng cần thu khi một test fail chỉ trên CI tải cao.
37. Nếu `IdlingResource` bị kẹt counter 1 sau exception, test có nên chờ lâu hơn 120 giây không? Cách sửa?
38. Nếu một test từ 30 lần có 3 lần fail và auto-retry cho tới PASS, có được nói "test 100% ổn định" không?
39. Khi nào cần giữ `sleep`/trôi thời gian có chủ đích trong test? Vì sao điều đó khác chờ ready?
40. Một RC có 100% các UI tests PASS nhưng có một bug confirmed B nhìn thấy dữ liệu A sau logout. `F-SEC` và verdict release là gì?

### Bài cần nộp

1. Bảng A1–A3 gồm trigger, `ReadyAt`, `sleep AssertionAt`, kết quả hai chiến lược và tính thời gian thừa/race.
2. Bảng T0–T21 gồm event, UI state, tín hiệu chờ chính xác, server revision, account scope.
3. Bảng mutating operations `op-D-42-1/op-D-42-2` với số HTTP attempts, effects, receipt và final UI.
4. Đề xuất sửa hai mẫu Kotlin/Swift xóa `sleep`, có timeout, semantic locator và negative assertions.
5. Ma trận tối thiểu 15 ca UF-xx, có **NOT RUN** nếu chưa thực thi trên build/thiết bị thật.
6. Kết luận release gate: phân biệt flaky metric với security/data bug.

## 50. Đáp án tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự giải các trạng thái, phép đếm và chọn test oracle</summary>

### 50.1. Đồng bộ theo trạng thái

**1.** Flaky là cùng điều kiện/phiên bản nhưng kết quả không ổn định do timing/fixture; bug hiển thị dữ liệu account A khi B đang login là vi phạm privacy/authorization thật, phải sửa và regression-test, không quarantine.

**2.** A1 ready lúc **08:00:00.200**, fixed assertion lúc **08:00:03.000**.

**3.** A2 chưa ready ở **08:01:03.000**; còn **0,4 giây** mới tới **08:01:03.400**. Test fixed fail do race.

**4.** A3 chưa ready ở **08:02:03.000**; còn **1,8 giây** mới tới **08:02:04.800**.

**5.** Cả ba PASS vì 0,2/3,4/4,8 đều nhỏ hơn 5 giây. Điều này chỉ nói về fixture đã nêu, không hứa mọi server/device sẽ <5 giây.

**6.** Framework idle chỉ nghĩa là hết những UI tasks/idling resources mà framework đang theo dõi; API trên external executor hoặc server commit có thể chưa diễn ra.

**7.** Assert row đúng **identifier/account** và `isDisplayed`/`isHittable` hoặc enabled/clickable đúng theo framework. `exists` đơn độc chưa đủ.

**8.** `waitUntilAtLeastOneExists`: chờ một node matching xuất hiện; `waitUntilDoesNotExist`: chờ node biến mất; `runOnIdle`: đọc/assert sau khi Compose idle; `mainClock.advanceTimeBy`: tiến **virtual Compose time**, không tự hoàn tất socket.

**9.** Không. Khi autoAdvance=false, phải chủ động advance virtual frames/time cho Compose animation; `waitForIdle()` không tự chạy đồng hồ đó đến kết thúc.

**10.** Register trước khi request bắt đầu; increment trước enqueue và decrement sau completion/UI callback, đối ứng mọi error/cancel paths. Nếu decrement sớm, Espresso có thể tiếp tục trước khi UI render.

**11.** Case 401 mong `ticket_unauthorized` và recovery; đợi row #42 mãi chỉ tạo timeout mơ hồ và che nguyên nhân auth.

**12.** Không. T12 là **bộ lọc riêng** trả Empty; ticket #42 vẫn tồn tại ở backend. Empty là một state hợp lệ cần assert riêng.

**13.** Khoảng **0,6 giây**, không phải 5 giây; `waitForExistence(timeout:5)` hoàn tất sớm khi row xuất hiện.

**14.** Element có thể offscreen/bị overlay che; chờ trạng thái `isHittable` hoặc accessibility-enabled/hittable phù hợp, không tap ngay khi `exists=true`.

**15.** Không. Node tồn tại từ đầu; dùng `XCTNSPredicateExpectation`/`XCTWaiter` đợi `label=="Đã đồng bộ"` và với E2E phải kiểm receipt thật.

**16.** XCTest async unit test gọi fake `fetch()` cùng test process/actor và await; XCUITest điều khiển app qua UI automation/process boundary, dùng accessibility tree/test server bridge.

**17.** Không. Hai process không share cùng object trong RAM; cần test-only injection/IPC hoặc test backend control channel. Không mở cửa hậu trên production.

**18.** Không, nếu denial được kiểm và app hiển thị fallback “Chọn ảnh có sẵn” đúng. Test phải assert fallback thay vì đợi system prompt có thời gian cố định.

### 50.2. Phép tính

| Câu | Phép tính | Kết quả |
|---|---|---|
| 19 PASS sleep | A1 PASS, A2/A3 FAIL | **1 PASS, 2 FAIL** |
| 19 failure rate | 2/3 × 100 | **66,67%** |
| 20 state-wait PASS | A1/A2/A3 đều Ready ≤5s | **3 PASS, 0 FAIL**, 100% |
| 21 A1 wait thừa | 3,0 - 0,2 | **2,8 giây** |
| 21 iOS giả định sleep thừa | 5,0 - 0,6 | **4,4 giây** |
| 22 tổng API latencies | 0,2 + 3,4 + 4,8 | **8,4 giây** |
| 23 A4 | 5,5 > 5,0 | **FAIL đúng deadline** |
| 24 Submit-to-ACK | 08:10:01.100 - 08:10:00.000 | **1,1 giây** |
| 25 Offline-to-ACK | 08:20:06.400 - 08:20:00.000 | **6,4 giây** |
| 26 Network-to-worker | 08:20:06.000 - 08:20:02.000 | **4 giây** |
| 26 Worker-to-ACK | 08:20:06.400 - 08:20:06.000 | **0,4 giây** |
| 27 Mutating HTTP | op1: 2, op2: 1 | **3 attempts** |
| 27 Logical operations | op-D-42-1, op-D-42-2 | **2 operations** |
| 27 Business effects | T8 rev9, T19 rev10 | **2 effects** |
| 28 Backend final revision | 8 → 9 → 10 | **rev10** |
| 29 Rejected reads | 401 (T11), 403 (T15) | **2 reads**, 0 mutations |
| 30 CI first-attempt fails | 3/30 × 100 | **10%** |

**22.** Tổng 8,4 giây chỉ là **tổng độ trễ API ba trial độc lập**, không là wall time một suite chạy song song. Không so với suite khác nếu test order/shards/hardware khác.

**23.** A4 5,5 giây vượt deadline 5 giây → test fail đúng policy, không tự xem đây là flaky; điều tra có phải hiệu năng sản phẩm vượt SLO/fixture quá chậm.

**28.** ACK mất không biến HTTP retry thành mutation mới: idempotency ledger trả kết quả rev9, còn rev10 chỉ từ op-D-42-2 ở T19.

### 50.3. Test oracles và triage

**31. T7–T10:** Trước ACK UI `Sending/UNKNOWN`, không có “Đã đồng bộ”; server commit đúng **1 effect** với op-D-42-1 và rev9; lần gửi thứ hai same ID+payload trả receipt rev9; sau receipt UI `Đã đồng bộ`; không có duplicate backend event. Test phải assert request count 2, effect count 1 và status đúng thời điểm.

**32. T13–T15:** Sau logout A/login B, query `ticket_row_42`/detail A không xuất hiện; callback A bị generation guard ngăn render; direct link B→#42 trả 403, UI `ticket_access_denied`; backend không thay authorization và không tiết lộ note A.

**33.** Spinner biến mất ở mọi terminal state. Phải assert `Ready(ticket42)`, `Empty`, `Error`, `Unauthorized` hoặc `AccessDenied` đúng case.

**34.** Android `ControlledTicketSource` với `CompletableDeferred` cho test phát Ready/Error; iOS controlled actor/service hoặc test backend control API cho test release response. Cả hai theo **fixture boundary** và deadline, không sleep.

**35.** Tập 15 ca gợi ý: UF-01, UF-02, UF-03, UF-07, UF-13, UF-19, UF-21, UF-27, UF-29, UF-37, UF-41, UF-47, UF-49, UF-65, UF-69, UF-75, UF-77, UF-78. Đây là **18 ca gợi ý**, chưa chạy; bắt buộc chọn/đánh status thực.

**36.** Lưu (i) UI tree/screenshot redacted, (ii) network/mock response times/semantic state, (iii) build/device/CI shard/seed/idler counter. Nên bổ sung process logs, screenshots khi case fail và first-attempt result.

**37.** Không. Sửa path exception đảm bảo `decrement()` đối ứng `increment`, register trước trigger/unregister sau; xử lý executor/Looper cancellation. Chờ lâu hơn chỉ giấu leaked busy counter.

**38.** Không. Phải báo first-attempt failure rate **10%** và retry outcomes; retry-all che race chứ không sửa underlying test/product logic.

**39.** Chỉ dùng trôi thời gian có chủ đích khi **bản thân thời gian là đầu vào cần test**: animation frame, debounce 300 ms, timeout/retry backoff (ưu tiên virtual clock), hoặc đo hiệu năng thật theo protocol. Nó khác sleep như một phương pháp giả “đến giờ chắc API xong”.

**40.** `F-SEC=BLOCK`, verdict **NO-GO** vì cross-account leak, dù UI suite 100% pass. Cần sửa sản phẩm, test negative auth/accessibility paths và điều tra tác động dữ liệu.

### 50.4. Bảng so sánh kết quả chốt fixture

| Nhóm | Fixed sleep | State-aware synchronization |
|---|---|---|
| Android A1 0,2s | PASS nhưng chờ thừa 2,8s | PASS sau ~0,2s |
| Android A2 3,4s | FAIL quá sớm 0,4s | PASS sau ~3,4s |
| Android A3 4,8s | FAIL quá sớm 1,8s | PASS sau ~4,8s |
| iOS load 0,6s | Giả định chờ thừa 4,4s nếu sleep5 | PASS sau ~0,6s |
| ACK lost, UI idle | Có thể báo success giả | Chờ receipt đúng opId |
| 401/403 | Timeout chờ row không xuất hiện | Chờ error/denied branch |
| User B nhận late callback A | Có thể render leak | Guard scope + negative assertion |
| Worker trì hoãn 4s | Sleep 5 có thể vẫn race | Wait ACK khi test trigger và receipt |
| Overlay 1,2s | `exists` trả sớm và tap fail | Chờ hittable/enabled |

**Các kết quả trên chỉ đúng cho dữ kiện bài tập**, không phải khẳng định SDK/test runner luôn phản hồi chính xác tới từng phần nghìn giây ngoài thiết bị thật.

</details>

## 51. Bổ sung test regression: sai nhánh không được giả thành thành công

### Kotlin: state reducer phân biệt success và error

~~~kotlin
sealed interface TicketLoadResult {
    data class Success(val ids: List<String>) :
        TicketLoadResult
    data class HttpError(val statusCode: Int) :
        TicketLoadResult
    data object NetworkError : TicketLoadResult
}

fun mapTicketLoad(
    result: TicketLoadResult
): TicketListState = when (result) {
    is TicketLoadResult.Success ->
        if (result.ids.isEmpty()) TicketListState.Empty
        else TicketListState.Ready(result.ids)

    is TicketLoadResult.HttpError ->
        if (result.statusCode == 401) {
            TicketListState.Unauthorized
        } else {
            TicketListState.Error(
                "HTTP_${result.statusCode}"
            )
        }

    TicketLoadResult.NetworkError ->
        TicketListState.Error("NETWORK")
}
~~~

JUnit test:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TicketStateReducerTest {
    @Test
    fun unauthorizedCannotBecomeReady() {
        val state = mapTicketLoad(
            TicketLoadResult.HttpError(401)
        )
        assertEquals(
            TicketListState.Unauthorized,
            state
        )
    }

    @Test
    fun emptyResponseIsEmptyNotLoading() {
        val state = mapTicketLoad(
            TicketLoadResult.Success(emptyList())
        )
        assertEquals(
            TicketListState.Empty,
            state
        )
    }

    @Test
    fun correctItemIdIsRetained() {
        val state = mapTicketLoad(
            TicketLoadResult.Success(
                listOf("42", "90")
            )
        )
        assertTrue(
            state is TicketListState.Ready &&
                "42" in state.ticketIds
        )
    }
}
~~~

**Vì sao thêm reducer test?** Nó xác minh business/UI-state mapping **độc lập với việc đợi**, tránh tình trạng sửa sync làm test xanh nhưng app thực chuyển sai `401 -> Ready`. UI test còn phải kiểm semantics hiển thị đúng từ state này.

### Kotlin: một deadline thật cho condition là input, không phải cố sleep

Một helper cho *unit tests* có fake source có thể dùng `withTimeout` và `Flow.first`:

~~~kotlin
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeout

suspend fun awaitTicketReady(
    state: StateFlow<TicketListState>,
    ticketId: String,
    timeoutMs: Long
): TicketListState.Ready =
    withTimeout(timeoutMs) {
        state.first { candidate ->
            candidate is TicketListState.Ready &&
                ticketId in candidate.ticketIds
        } as TicketListState.Ready
    }
~~~

**Giới hạn:** `Flow.first` sẽ tiếp tục chờ khi state là Error/Unauthorized, cuối cùng timeout chung chung. Để tốt hơn, phát hiện các trạng thái lỗi và ném một exception có nguyên nhân, còn trạng thái Loading mới được tiếp tục chờ. `withTimeout` trong `runTest` có thể theo virtual time nếu coroutine dùng đúng test scheduler; trong app thật timeouts theo scheduler thực. Không tự chuyển helper này thành XCUITest polling vì XCUITest đang ở process khác.

### Swift: expectation cho một outcome lỗi

~~~swift
import XCTest

final class TicketResultPredicateUITests: XCTestCase {
    func testUnauthorizedIsNotAReadyList() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-scenario", "unauthorized_401"
        ]
        app.launch()

        let denied = app.staticTexts["ticket_unauthorized"]
        XCTAssertTrue(
            denied.waitForExistence(timeout: 5)
        )
        XCTAssertFalse(
            app.buttons["ticket_row_42"].exists
        )
    }
}
~~~

Test này khẳng định **đúng error branch** thay vì chỉ nói “loading đã biến mất”. Cần test-only fixture hợp lệ, không bật đường bypass authorization trong production. Những code examples ở đây **chưa chạy Xcode/JUnit**; thêm chúng vào test target thực, đối chiếu dependencies và lưu report trước khi gọi PASS.

## 52. Phản mẫu dễ tạo flaky test hoặc xanh giả

| Phản mẫu | Hậu quả | Hướng sửa |
|---|---|---|
| `Thread.sleep(3000)` sau login | Thừa thời gian hoặc race | Wait row/route READY |
| Tăng sleep lên 30 giây mọi case | Suite chậm, vẫn sai điều kiện | Signal có deadline |
| Dùng `delay()` thật trong unit debounce | Test chậm/flaky | Virtual scheduler |
| `while (!exists) {}` trên main | Block UI/test runner | Framework wait APIs |
| `waitForIdle()` rồi mặc định network xong | UI idle không đồng nghĩa external task | Idler/fake response/domain wait |
| `waitForIdle()` với clock paused, hy vọng animation kết thúc | Không auto-advance | Controlled frame clock |
| Đợi spinner biến mất rồi PASS | Error cũng làm spinner biến mất | Assert exact Ready/Error/Empty |
| Tap item `element(boundBy:0)` | Index thay khi list reorder | Stable ID |
| Text locator theo tiếng Việt cứng | Fail ở locale English | Resource/testTag/accessibilityIdentifier |
| `waitForExistence` rồi tap luôn | Node tồn tại nhưng không hittable | Chờ trạng thái tương tác |
| XCUITest kiểm label chỉ bằng `exists` | Label chưa đổi sang success | NSPredicate expectation |
| UI toast “Đã lưu” = backend commit | Có thể optimistic bug | Receipt/domain assertion |
| Idler register sau khi bắt đầu request | Bỏ sót busy state | Register trước trigger |
| Idler decrement trước callback | Race UI render | Decrement sau state publish |
| Idler dùng cho WebSocket vĩnh viễn | Espresso không idle | Track finite operations |
| Quên unregister idler sau test | Leak sang test tiếp | `@After`/teardown |
| Swallow exception trước `decrement()` | Counter kẹt | `try/finally` |
| Tắt mọi animations kể cả animation test | Không kiểm behavior thật | Split test purpose |
| Tự retry tap Submit khi timeout | Hai business mutations | Same opId/reconcile |
| Unit fake PASS = backend thực PASS | Thiếu server contract evidence | Staging idempotency test |
| Shared test account giữa shards | Các case sửa dữ liệu lẫn nhau | Per-case fixture isolation |
| Cache A còn sau login B | Rò dữ liệu/privacy | Auth scope + generation guard |
| Quarantine lỗi A→B leak vì lúc pass lúc fail | Che P0/P1 | Security hard block |
| Thay `XCTWaiter` bằng random `sleep` | Không biết predicate đã đúng | Bounded condition |
| Dùng `XCUIElement.debugDescription` làm locator | Chuỗi không ổn định | Official accessibility properties |
| Hardcode permission dialog coordinate | OS/locale change | Permission test harness |
| Force-stop được coi như OS kill bình thường | Scheduler semantics khác | Tách kịch bản |
| Đợi APNs push đúng 2 giây | OS không cam kết timing | Routing fake + delivery integration |
| Flaky retry-all rồi chỉ báo final PASS | Ẩn first-attempt failure | Lưu cả fail/retry outcomes |
| Không có screenshot/trace khi timeout | Khó tái hiện | Redacted evidence |
| Thay deadline sau khi thấy test đỏ | Hợp thức hóa regression | Freeze gate trước RC |
| Cần `NOT RUN` nhưng báo PASS | Evidence giả | Giữ INSUFFICIENT_EVIDENCE |
| XCUITest fake bypass auth trong production | Lỗ hổng bảo mật | Compile test-only, review release |
| Test clock khác dispatcher app | Tưởng đã advance nhưng task chưa chạy | Explicit dispatcher injection |
| Polling biến điều kiện thành side effect | Test can thiệp app | Read-only predicate |

**Sửa flaky test không phải làm điều kiện kiểm tra “dễ qua hơn”, mà làm nó chính xác hơn và tái hiện được rủi ro.**

## 53. Checklist trước khi hợp nhất test và phát hành

### Chọn đúng sự kiện/chờ

- [ ] Mỗi UI test ghi rõ trạng thái phải đạt và tín hiệu quan sát được.
- [ ] Không có `sleep`/`Thread.sleep` dùng như bằng chứng mạng/route đã ready.
- [ ] Wait có deadline, dừng sớm và chẩn đoán khi timeout.
- [ ] Loading/Ready/Empty/Error/Unauthorized có test oracles riêng.
- [ ] Chờ đúng item/account/route ID, không chỉ `any item exists`.
- [ ] Assertion không đồng nhất UI idle, HTTP success và business commit.
- [ ] Có negative assertions cho duplicate submit và cross-account leak.

### Android Compose/Espresso/coroutines

- [ ] Compose actions/assertions dùng auto sync đúng phiên bản.
- [ ] `waitForIdle` chỉ dùng cho work được Compose/idler theo dõi.
- [ ] `waitUntil` chờ external condition và predicate thread-safe.
- [ ] `mainClock` autoAdvance được reset sau test animation có điều khiển.
- [ ] Espresso idler register **trước** request, unregister trong teardown.
- [ ] Every increment có exactly-one decrement qua success/error/cancel.
- [ ] Idler không gắn vòng đời WebSocket/work nền vô hạn.
- [ ] `runTest`/fake dispatcher điều khiển debounce/retry virtual time.
- [ ] WorkManager test driver không được dùng để giả OS SLA.
- [ ] Android device/OS/locale/low-RAM/permission paths được thực thi theo risk.

### iOS XCTest/XCUITest

- [ ] Stable `accessibilityIdentifier` không phá label/VoiceOver.
- [ ] `waitForExistence` dùng đúng cho element mới xuất hiện, không đồng nhất hittable.
- [ ] Label/value thay đổi được đợi bằng predicate/property expectation.
- [ ] `waitForNonExistence` được theo sau bởi success/error branch assert.
- [ ] XCTest async service tests dùng `await` hoặc explicit expectations.
- [ ] Controlled fake không để continuation không bao giờ resume.
- [ ] UI test runner ↔ app process có test seam rõ, không giả share RAM.
- [ ] Test-only launch arguments không có đường bypass auth trong production.
- [ ] Permission, notification, lifecycle/scene/animation có test phù hợp.
- [ ] XCUITest không parse debugDescription như API ổn định.

### CI/release/security

- [ ] Backend fixture account/ticket riêng cho mỗi shard/test run.
- [ ] Không có P0/P1 product issues bị gắn nhãn flaky để quarantine.
- [ ] First-attempt failure rate và retry outcomes được lưu riêng.
- [ ] Test reports có build, OS, device, locale, seed, timeout/condition.
- [ ] Screenshot/trace/HTTP logs được redact token/PII.
- [ ] Đã inject controlled delays/failures/late callbacks/409/401.
- [ ] `NOT RUN` không được đánh PASS; critical gates có đủ evidence.
- [ ] Có người sở hữu flaky issue, root cause và regression test.
- [ ] Không tăng sleep/timeout để che performance regression.
- [ ] Domain receipt và idempotency được kiểm ở tầng integration phù hợp.
- [ ] Test releases và app production binaries dùng configurations tương thích.
- [ ] Mọi test seam có ranh giới bảo mật và được loại/vô hiệu hóa trong build phát hành.

## 54. Nguồn tài liệu chính thức và lưu ý phiên bản

**Đối chiếu ngày 15/12/2026.** API Compose Testing, Espresso, Kotlin Coroutines, XCTest/XCUITest thay đổi theo phiên bản và deployment target. Đoạn mã trong bài là **mẫu giảng dạy chưa build/chạy** trong repository được giao. Trước khi tích hợp, kiểm compiler/Gradle/Xcode versions và test target dependencies.

### Android, Compose, Espresso

- [Android Developers — Synchronize your tests (Jetpack Compose)](https://developer.android.com/develop/ui/compose/testing/synchronization): tự đồng bộ UI, `waitForIdle`, idling resources, `waitUntil`, `mainClock.autoAdvance`.
- [Android Developers — Test Jetpack Compose UI](https://developer.android.com/develop/ui/compose/testing): rules, semantics, actions và assertions.
- [Android Developers — Configure test environment with v2 APIs](https://developer.android.com/develop/ui/compose/testing/migrate-v2): test scheduler/clock và các API tùy phiên bản.
- [Android Developers — Espresso Idling Resources](https://developer.android.com/training/testing/espresso/idling-resource): quản lý busy/idle, đăng ký resource, lifecycle.
- [Android — CountingIdlingResource reference](https://developer.android.com/reference/androidx/test/espresso/idling/CountingIdlingResource): increment/decrement, underflow, callback.
- [Android — IdlingRegistry reference](https://developer.android.com/reference/androidx/test/espresso/IdlingRegistry): đăng ký/hủy idlers.
- [Android — Espresso basics](https://developer.android.com/training/testing/espresso/basics): interactions trên Views và test framework synchronization.
- [Android — Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, `StandardTestDispatcher`, `advanceUntilIdle`, `runCurrent`.
- [Kotlin — kotlinx.coroutines.test](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): virtual time, test dispatchers.
- [Android — Test WorkManager workers](https://developer.android.com/develop/background-work/background-tasks/testing/persistent): test driver, worker builder và scheduling constraints.
- [Android — Test your app](https://developer.android.com/training/testing): unit/UI/instrumentation APIs.
- [Android — Test accessibility](https://developer.android.com/guide/topics/ui/accessibility/testing): semantics, TalkBack, automated/manual checks.

### Apple, XCTest/XCUITest

- [Apple — XCUIElement](https://developer.apple.com/documentation/xcuiautomation/xcuielement): waitForExistence, waitForNonExistence, isHittable, properties.
- [Apple — waitForExistence(timeout:)](https://developer.apple.com/documentation/xcuiautomation/xcuielement/waitforexistence%28timeout%3A%29): chờ một element xuất hiện.
- [Apple — waitForNonExistence(timeout:)](https://developer.apple.com/documentation/xcuiautomation/xcuielement/waitfornonexistence%28timeout%3A%29): chờ một element biến mất.
- [Apple — XCTNSPredicateExpectation](https://developer.apple.com/documentation/xctest/xctnspredicateexpectation): chờ predicate trên state/properties.
- [Apple — XCTWaiter](https://developer.apple.com/documentation/xctest/xctwaiter): chờ expectations với timeout và result.
- [Apple — Asynchronous Tests and Expectations](https://developer.apple.com/documentation/xctest/asynchronous-tests-and-expectations): Swift `async` tests, `XCTestExpectation`.
- [Apple — XCUIElement.exists](https://developer.apple.com/documentation/xcuiautomation/xcuielement/exists): sự tồn tại không đồng nghĩa hittable.
- [Apple — XCUIElement.debugDescription](https://developer.apple.com/documentation/xcuiautomation/xcuielement/debugdescription): dùng diagnostic, không parse chuỗi làm locator.
- [Apple — XCUITest](https://developer.apple.com/documentation/xcuiautomation): automation, accessibility identifiers và UI queries.
- [Apple — Accessibility](https://developer.apple.com/accessibility/): VoiceOver, Dynamic Type, Reduce Motion.

### Phương pháp kiểm thử và bảo mật

- [OWASP MASVS](https://mas.owasp.org/MASVS/): authorization, secure storage, privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile app testing methods và security regressions.
- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): phân nhóm/canary và tín hiệu dữ liệu khi phát hành.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): metric source, alert và debugging.

### Kiểm lại khi đem vào project thật

1. Đúng Compose Test UI phiên bản nào và thread-synchronization behavior tương ứng.
2. Espresso IdlingResource có được bật/inject vào biến thể test đúng không, và counter đã cleanup.
3. Android coroutine dispatchers/Compose clock có cùng scheduler hoặc cần đồng bộ riêng không.
4. Xcode/XCTest APIs có sẵn với deployment/test target không, UI test fixture có bypass production auth không.
5. Backend test endpoint có hỗ trợ controlled failures và xác minh business effects mà không đụng dữ liệu người dùng không.
6. RC/CI có đủ sample/test cases và log redaction trước khi nói một flaky regression đã được sửa.

## 55. Kết luận

**Giảm flaky test không có nghĩa là chờ lâu hơn.** Nó có nghĩa là **chờ đúng sự kiện**, quan sát đúng trạng thái và thất bại rõ ràng khi trạng thái đó không xảy ra trong giới hạn cho phép. `sleep(3s)` không thể biết API đã hoàn tất, route đã đúng, quyền đã được cấp hay dữ liệu đã được server commit.

Mười nguyên tắc:

1. **Thay fixed waits bằng condition-based waits** có deadline và diagnostic.
2. **Tách UI idle, domain Ready và backend ACK**, chọn mức chứng minh đúng yêu cầu.
3. **Compose auto sync** hữu ích với recomposition/animation; external work cần `waitUntil` hoặc idling/test seam.
4. **Espresso IdlingResource** phải đăng ký sớm, counter cân bằng và không theo dõi task vô hạn.
5. **Coroutine tests dùng virtual time** cho debounce/retry, không dựa vào real clock khi có thể kiểm soát.
6. **XCUITest `waitForExistence` và predicates** chờ element/state có nghĩa; `exists` khác `isHittable`.
7. **XCTest async** dùng `await`/expectations; XCUITest phải tôn trọng test runner/app process boundary.
8. **Lỗi/empty/permission/auth cần nhánh riêng**, không coi spinner biến mất là thành công.
9. **Triage flaky dựa trên evidence**, giữ first-attempt failures; không quarantine rò dữ liệu, mất dữ liệu hay bypass auth.
10. **Test đã ổn định phải còn kiểm đúng sản phẩm**, kể cả retry, backend receipts, account isolation và accessibility.

Trong bài thực hành, cả ba lần chờ trạng thái với deadline 5 giây đều PASS, còn sleep cố định 3 giây fail hai lần dù cùng fixture đã chuẩn bị đầy đủ. Khi backend đã commit nhưng ACK thất lạc, chỉ có đợi receipt đúng `opId` mới cho phép UI báo “Đã đồng bộ”. Đó là khác biệt giữa một test chạy xanh **do may mắn về thời gian** và một test **đủ đáng tin để bảo vệ chất lượng phát hành**.

Một chiến lược tốt cho Android và iOS không tìm cách xóa mọi WAIT; nó **biến WAIT thành điều kiện có thể kiểm chứng**, giúp CI nhanh hơn khi mọi thứ ổn, báo lỗi chính xác khi có vấn đề, và tránh che những bug ứng dụng thực sự ảnh hưởng người dùng.
