# Kiểm thử điều hướng, biểu mẫu và luồng đăng nhập

Một ứng dụng có thể vượt qua unit test của từng ViewModel nhưng vẫn khiến người dùng mắc kẹt: chạm “Đăng nhập” hai lần tạo hai yêu cầu; mở deep link báo cáo khi chưa đăng nhập rồi bị chuyển về trang chủ thay vì quay lại báo cáo; nút Back đưa người dùng về màn hình nhập mật khẩu sau khi đã đăng nhập; bàn phím che nút Gửi; hoặc form báo “Đã lưu” khi API vừa trả lỗi. Đây là lỗi ở **tương tác giữa màn hình, trạng thái UI, điều hướng, bàn phím, xác thực và vòng đời hệ điều hành** — đúng phạm vi của UI testing.

Bài **“Kiểm thử điều hướng, biểu mẫu và luồng đăng nhập”** thuộc chương **Kiểm thử giao diện** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK native, hiểu lifecycle, quyền truy cập, offline/background và cách cân nhắc phương án đa nền tảng. Nội dung tập trung vào kiểm thử giao diện có thể tái hiện bằng **Android Jetpack Compose/Espresso** và **iOS SwiftUI/UIKit/XCTest/XCUITest**, có phân tầng unit → component → UI → integration/device. Các ví dụ API, tài khoản và thời điểm đều là **dữ liệu thử nghiệm giả định**, không phải kết quả đã chạy hoặc dịch vụ đăng nhập thật.

> **Nguyên tắc:** test giao diện phải mô tả **hành vi người dùng và kết quả hiển thị**, không chỉ kiểm “đã gọi callback”. Kiểm thử UI tốt xác nhận màn hình đúng, luồng Back đúng, form chỉ gửi dữ liệu hợp lệ, session thuộc đúng tài khoản và lỗi mạng/OS không làm lộ hoặc mất trạng thái. Test UI không thể thay kiểm tra authorization của backend.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Xác định **hợp đồng điều hướng**: màn hình bắt đầu, đích đến, back stack, deep link, nested graphs, tab, login-required destination và restoration.
2. Thiết kế **form test matrix** cho trường bắt buộc, format, độ dài, Unicode, IME, auto-fill, keyboard, trạng thái đang gửi và lỗi từ server.
3. Mô hình hóa **luồng đăng nhập** dưới dạng state machine với loading, success, invalid credentials, rate limit, network error, MFA/OTP, logout và session expiry.
4. Viết test Android Compose bằng semantics nodes, `testTag`/content description khi phù hợp, actions và assertions; biết khi nào dùng Espresso/ActivityScenario.
5. Viết iOS XCUITest với `XCUIApplication`, `accessibilityIdentifier`, query/hittability/wait, keyboard và navigation.
6. Inject auth/navigation/network fixtures để UI tests chạy được **không cần phụ thuộc Internet, OTP SMS, đồng hồ hay tài khoản production**.
7. Kiểm race: double-submit, response về ngược thứ tự, rotation/process recreation, logout khi request cũ còn đang bay.
8. Kiểm **deep link khi chưa đăng nhập** và sau đăng nhập, bảo toàn intent mà không gây open redirect/cross-account leakage.
9. Phân biệt kết quả component/UI test với những gì chỉ integration/device/server-security tests mới chứng minh.
10. Lập ma trận test, tiêu chí nghiệm thu, báo cáo evidence và lỗi thường gặp khi chạy CI/simulator/thiết bị thật.

## 2. Bối cảnh thực hành: ứng dụng Nhật ký công việc

Xét ứng dụng **Nhật ký công việc** có bốn vùng chính: màn hình Chào mừng, Đăng nhập, Trang chủ, Chi tiết báo cáo và Biểu mẫu tạo/sửa báo cáo. Người dùng có thể mở báo cáo từ danh sách hoặc một deep link được backend cấp; các trang báo cáo yêu cầu session hợp lệ.

### 2.1. Dữ liệu cố định của ví dụ

| Thành phần | Giá trị minh họa | Cách dùng |
|---|---|---|
| Account A | `user-a@example.test` | Tài khoản được cấp quyền đọc báo cáo mẫu |
| Account B | `user-b@example.test` | Dùng thử phân quyền/chuyển tài khoản |
| Mật khẩu test A | `ExamplePass!42` | Chỉ dùng fake/staging, **không hardcode trong app production** |
| User ID | `test-A` hoặc `test-B` | Opaque owner scope trong fake |
| Report ID | `REP-204` | Đích màn hình chi tiết |
| Tiêu đề báo cáo | `Kiểm tra trạm bơm số 2` | Form và detail view |
| Mô tả báo cáo | `Đã kiểm tra áp suất đầu vào` | Nội dung Unicode thử nghiệm |
| Deep link | `worklog.test://reports/REP-204` | URI minh họa; **không dùng làm domain/app-link thật** |
| Server-side auth response | A → authenticated; B → forbidden for REP-204 | Các nhánh kiểm độc lập |
| Lỗi đăng nhập | Invalid credentials hoặc HTTP 503 | Các nhánh khác nhau |
| Request đang gửi | Fake có gate để giữ/release | Kiểm double-submit, logout race |
| Người dùng thử OTP | OTP giả `123456` | Chỉ thuộc fake MFA flow, **không phải mã thật** |

**Không có PRACTICE_CONTEXT do Prime cung cấp.** Các giá trị trên là fixture *tự đặt để giảng dạy*, không có tính bắt buộc đối với dự án thật. Không dùng tài khoản thật, token production, mã OTP thực hoặc thông tin cá nhân trong log và screenshot CI.

### 2.2. Các màn hình và đường đi

```mermaid
flowchart TD
    L["Launch / restore session"] --> G{"Session usable?"}
    G -->|"No"| W["Welcome / Login"]
    G -->|"Yes"| H["Home"]
    W --> F["Login form"]
    F -->|"Success"| P{"Pending destination?"}
    P -->|"No"| H
    P -->|"Yes and authorized"| D["Report detail REP-204"]
    P -->|"Denied / invalid"| H
    H --> D
    H --> E["Create/edit report form"]
    D --> E
    H --> O["Log out"]
    O --> W
```

Điều quan trọng là **một đích truy cập có thể cần cả authentication lẫn authorization**: user A có session không đồng nghĩa A được đọc mọi report; user B đăng nhập thành công nhưng không có quyền với `REP-204` thì phải nhận màn hình “Không có quyền” hoặc fallback an toàn theo UX đã định.

### 2.3. Ba luồng cơ sở cần kiểm riêng

**Luồng NAV:** từ Home vào `REP-204` rồi Back về Home, không nhân nhiều bản Detail khi chạm hai lần.

**Luồng FORM:** nhập tiêu đề, mô tả; validator hoạt động; khi submit thành công mới chuyển sang màn Detail/hiện xác nhận; lỗi 503 giữ dữ liệu nhập, không giả “Đã gửi”.

**Luồng AUTH:** mở deep link khi chưa đăng nhập → Login → xác thực user A → kiểm quyền → vào `REP-204`. User B ở cùng deep link sau login **không** được xem dữ liệu A.

Những nhánh lỗi, logout và OTP là test cases **độc lập**. Không tự kết luận một yêu cầu vừa có HTTP 200 vừa có HTTP 503 hoặc một phiên vừa xác thực A vừa B.

### 2.4. Bất biến toàn bộ luồng

1. Không trình bày nội dung màn hình cần quyền trước khi auth/authorization được xác nhận.
2. Không để Back từ Home sau login dẫn trở lại Login như một trang có thể sử dụng lại bằng session cũ.
3. Không làm mất form input hợp lệ khi bàn phím ẩn, rotation hoặc lỗi mạng — trong giới hạn state persistence của sản phẩm.
4. Không gửi hai lần cùng form mutation chỉ vì chạm nút nhiều lần hay Activity được recreate.
5. Không coi click callback thành công là đồng nghĩa server mutation được commit.
6. Không đưa deep link/trang của A cho B sau logout/login hoặc bằng cách sửa ID trên URL.
7. Màn hình error/loading/empty/content phải có trạng thái truy cập được với TalkBack/VoiceOver.
8. UI test kết luận đúng phạm vi **UI behavior**; các quyết định bảo mật cuối cùng phải được backend kiểm riêng.

## 3. Phân tầng kiểm thử cho navigation, forms và authentication

| Tầng | Ví dụ | Kiểm tốt | Không chứng minh |
|---|---|---|---|
| **Pure unit** | Validator, reducer, route parser | Rules, normalizing, destination decisions | Native NavController/keyboard thực |
| **Component UI** | Compose rule, SwiftUI view host | Rendering, semantics, enabled/error states, tap callbacks | Full OS lifecycle/browser/real API |
| **Navigation integration** | Compose NavHost/Android Activity, SwiftUI NavigationStack | Route/back stack/redirect restoration | Backend authorization nếu bị fake |
| **HTTP/auth adapter** | MockWebServer, URLProtocol | Status/body/token/headers mapping | Production auth backend an toàn |
| **UI end-to-end** | Android instrumented/Espresso, iOS XCUITest | Người dùng đi qua màn hình/keyboard/deep link | Mọi thiết bị, mọi thời điểm/background |
| **Backend security** | Test server JWT/session/authorization | Access control, token revocation, rate limiting | UI accessibility/layout |
| **Device matrix** | API level, iOS version, screen, OEM | Orientation/IME/process/OS integration | Không thể suy mọi máy giống nhau |

Một số test nên xuất hiện ở **nhiều tầng**. Ví dụ `LOGIN_REQUIRED` có unit test cho route guard; UI test cho màn hình Login/redirect; backend test chứng minh report API thực từ chối request không được phép. Nếu chỉ fake backend luôn trả 200, không thể tuyên bố luồng đăng nhập đã an toàn.

## 4. Hợp đồng trạng thái UI: tách view khỏi side effects

### 4.1. Không để UI tự quyết định “đã đăng nhập” bằng một Boolean toàn cục

```text
AuthState:
  UNKNOWN / CHECKING_SESSION
  ANONYMOUS
  SUBMITTING
  AUTHENTICATED(accountScope, sessionGeneration)
  MFA_REQUIRED(challenge)
  LOCKED_OR_RATE_LIMITED(retryPolicy)
  SESSION_EXPIRED
  ERROR_RECOVERABLE
```

Một màn hình có thể quan sát auth state, nhưng token persistence, refresh và server authorization thuộc repository/backend. Trạng thái `CHECKING_SESSION` khi launch cần tránh flash Home/Detail chứa dữ liệu tài khoản cũ. Đồng thời không bắt user đăng nhập lại nếu phiên hợp lệ được khôi phục theo chính sách.

### 4.2. Form state không đồng nhất với API state

```text
ReportFormUiState:
  titleInput, descriptionInput
  validation: NOT_TOUCHED | VALID | FIELD_ERRORS
  submitting: false/true
  submitError: none | NETWORK | AUTH | SERVER_VALIDATION | CONFLICT
  pendingOperationId
```

Nếu người dùng chạm Save khi `titleInput=""`: validation hiển thị ngay, **không gọi remote**. Nếu title hợp lệ mà HTTP 503: giữ input, hiển thị lỗi có thể thử lại, không điều hướng sang Detail giả. Nếu backend đã commit nhưng ACK mất: retry dùng idempotency key hoặc reconcile, không gửi như operation mới vô hạn.

### 4.3. State transition phải có thể assert

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Invalid: Submit invalid fields
    Invalid --> Idle: Edit fields
    Idle --> Submitting: Submit valid fields
    Submitting --> Success: Confirmed response + local commit
    Submitting --> RetryableError: Timeout / HTTP 503
    Submitting --> AuthRequired: HTTP 401
    Submitting --> Conflict: HTTP 409 / 412
    RetryableError --> Submitting: User retry with same operation ID
    AuthRequired --> Idle: Login restored
    Conflict --> Idle: Resolve conflict
    Success --> [*]
```

Tình huống thực tế có thêm validation đang chờ server, upload ảnh, offline-local save và lifecycle state restoration. Tuy nhiên một sơ đồ đơn giản đã giúp xác định **trạng thái không được phép nhảy**: `Invalid → Success` khi chưa có submit hợp lệ, hoặc `Submitting → Success` chỉ vì HTTP request bắt đầu.

## 5. Kiểm thử điều hướng: không chỉ assert màn hình có tiêu đề

### 5.1. Route contract và lý do cần nhận diện màn hình ổn định

Một luồng điều hướng cần xác định:

- **Start destination** khi chưa có session, đang kiểm session và đã đăng nhập.
- **Authorized destination** khi user có quyền với report ID.
- **Đường Back** theo platform và thiết kế: Detail → Home, Edit → Detail, Login → Welcome hay thoát tùy entry point.
- **Tab/nested navigation**: quay lại một tab có giữ trạng thái lọc/cuộn không?
- **Deep link**: đích chưa đăng nhập, invalid ID, tài khoản không có quyền, link đến từ cold-start.
- **Process recreation**: navigation route và form state restore theo contract.
- **Idempotence**: chạm nhanh hai lần không tạo hai Detail ở stack hoặc hai form submissions.
- **Privacy**: logout và chuyển tài khoản không phục hồi route private cùng dữ liệu cũ.

Tên route là **chi tiết cấu trúc của app**, nhưng test có thể kiểm bằng màn hình/semantics ổn định thay vì phụ thuộc chuỗi đường dẫn nội bộ. Với test riêng `NavHost`, kiểm route cũng có giá trị để phát hiện graph configuration sai.

### 5.2. Bảng back-stack contract

| Entry point | Hành động | Expected destination / stack |
|---|---|---|
| Launch chưa login | App mở | Welcome/Login; không hiển thị Home private |
| Login thành công từ Welcome | Authenticate A | Home; Login bị loại khỏi đường Back theo policy |
| Home | Chạm báo cáo `REP-204` | Detail REP-204, một destination |
| Detail REP-204 | Back | Home với bộ lọc/cuộn đã được lưu nếu thiết kế yêu cầu |
| Detail REP-204 | Edit | Edit form có reportId đúng, Back không gửi dữ liệu |
| Edit form DIRTY | Back | Confirm discard/stay hoặc lưu draft theo policy; không tự mất dữ liệu |
| Deep link REP-204 chưa login | Link mở | Login và pending destination được lưu an toàn |
| Login A sau deep link | Verify auth + authorization | Detail REP-204, không nhân Detail/Home trong stack |
| Login B sau deep link | Authenticated nhưng unauthorized | Denied/fallback, không render nội dung A |
| Logout từ Detail | Revoke local session + clear private stack | Welcome, Back không hiện Detail private |

Một bảng contract nên tránh “Back luôn đưa về Home” nếu user mở từ notification/deep link: UX có thể thiết kế Back thoát app hoặc về danh sách, tùy nền tảng. **Test theo quyết định sản phẩm**, không theo một quy tắc giả định toàn cục. Ví dụ trên chọn Login → Detail sau deep link và Detail → Home cho luồng trong app.

### 5.3. Android system Back và navigation Up

Trên Android, **system Back** (cử chỉ/thiết bị) và nút **Up** trên app bar có thể có semantics khác nhau: Back trở về nơi user vừa đến, Up thường đi lên phân cấp nội dung. Compose Navigation/NavController quản lý back stack; test nên kiểm:

- Back từ Detail về Home theo entry point; route private không còn nếu logout.
- Back từ đang nhập form có xử lý unsaved changes.
- Tương tác với predictive back/animation không gây dispatch hai sự kiện.
- Activity recreation khôi phục destination nhưng không tự gửi form lần nữa.
- Deep link mở từ ngoài ứng dụng không tự tin có parent stack giống mở từ Home.

Không tạo test phụ thuộc số lần callback của animator; assert destination người dùng thấy và trạng thái dữ liệu.

### 5.4. iOS NavigationStack, sheet và swipe-to-go-back

iOS SwiftUI có `NavigationStack`/navigation path; UIKit có `UINavigationController`, modal/sheet. Cần kiểm:

- Tap row đưa đúng report ID vào Detail.
- Back button hoặc interactive swipe-back quay về đúng list.
- Form trình bày bằng sheet có Save/Cancel tương ứng; dismiss khi unsaved phải theo policy.
- Re-launch/session restore không tự áp path private của tài khoản A cho B.
- Navigation path chứa **định danh route**, không chứa raw token/PII hoặc full mutable object dễ stale.
- iPad split view/multiple windows và size class phù hợp có thể làm navigation presentation khác iPhone; test expected theo form factor.

### 5.5. Deep link là đầu vào không đáng tin

Ví dụ minh họa:

```text
worklog.test://reports/REP-204
```

URI này không phải Android App Links/iOS Universal Links thật. Trong production, cấu hình scheme/host/path, verified web association khi dùng HTTPS links, parser giới hạn độ dài và whitelist route. Không tin report ID, account ID hoặc URL được đưa từ ngoài; backend API phải xác minh quyền.

Khi user mở link:

1. Parse URI thành **typed navigation intent**: `ReportDetail("REP-204")`.
2. Validate scheme/host/path/ID; từ chối unknown/unsafe destination.
3. Nếu chưa login: lưu **pending intent không nhạy cảm** trong state bền hoặc scoped restore state.
4. Sau login: xác minh session và authorization cho report ID.
5. Navigate một lần tới Detail; clear consumed pending destination.
6. Nếu login B không có quyền: hiển thị denied/fallback, không gọi API bằng token A và không giữ redirect vô hạn.
7. Nếu logout/reset: xóa pending intent thuộc phiên cũ theo policy, không để redirect của A tái áp cho B.

### 5.6. Những lỗi deep link cần test

| Input | Expected | Tránh |
|---|---|---|
| `worklog.test://reports/REP-204` | Parse đúng typed route | Không mở link nếu chưa auth |
| `worklog.test://reports/` | Invalid ID/route | Crash ở substring/force unwrap |
| `worklog.test://settings/password` | Chỉ route nếu whitelist và auth phù hợp | Open redirect/route injection |
| URL có query bất ngờ | Bỏ qua/từ chối theo contract | Thực thi query như SQL/filter tùy tiện |
| URL quá dài | Reject an toàn, không treo parser | OOM/DoS từ dữ liệu không đáng tin |
| Duplicate link delivery | Một navigation effect khi consumed | Hai Detail trên stack |
| Deep link A đang pending, A logout/B login | Đòi kiểm quyền B hoặc xóa pending theo policy | Render A content trong B |

### 5.7. Pure navigation guard test trước khi dựng màn hình

```kotlin
sealed interface EntryIntent {
    data object Home : EntryIntent
    data class Report(val id: String) : EntryIntent
}

sealed interface EntryDecision {
    data class RequireLogin(val pending: EntryIntent) : EntryDecision
    data class AuthorizedRoute(val target: EntryIntent) : EntryDecision
    data object InvalidRoute : EntryDecision
}

fun chooseEntry(
    sessionAccount: String?,
    intent: EntryIntent,
    canAccessReport: Boolean
): EntryDecision {
    if (intent is EntryIntent.Report &&
        !Regex("REP-[0-9]{1,8}").matches(intent.id)
    ) return EntryDecision.InvalidRoute

    if (sessionAccount == null) {
        return EntryDecision.RequireLogin(intent)
    }
    if (intent is EntryIntent.Report && !canAccessReport) {
        return EntryDecision.InvalidRoute
    }
    return EntryDecision.AuthorizedRoute(intent)
}
```

**Đây là hàm quyết định UI giả lập**: `canAccessReport` là kết quả kiểm quyền **được backend xác nhận** chứ không phải Boolean từ request client tùy chọn. Nếu trạng thái quyền còn unknown, nên có trạng thái loading/denied tách biệt, không coi unknown là allow. Backend cũng phải enforce API trên mỗi request.

### 5.8. Kotlin JUnit cho route guard

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EntryGuardTest {
    @Test
    fun unauthenticatedDeepLinkGoesToLogin() {
        val target = EntryIntent.Report("REP-204")
        assertEquals(
            EntryDecision.RequireLogin(target),
            chooseEntry(null, target, canAccessReport = false)
        )
    }

    @Test
    fun authorizedAccountCanOpenReport() {
        val target = EntryIntent.Report("REP-204")
        assertEquals(
            EntryDecision.AuthorizedRoute(target),
            chooseEntry("test-A", target, canAccessReport = true)
        )
    }

    @Test
    fun anotherAccountCannotOpenReport() {
        assertEquals(
            EntryDecision.InvalidRoute,
            chooseEntry(
                "test-B",
                EntryIntent.Report("REP-204"),
                canAccessReport = false
            )
        )
    }

    @Test
    fun malformedRouteRejected() {
        assertEquals(
            EntryDecision.InvalidRoute,
            chooseEntry("test-A", EntryIntent.Report("../secret"), true)
        )
    }
}
```

Unit tests giúp kiểm redirect decision rất nhanh, nhưng **chưa chứng minh NavHost/NavigationStack được cấu hình đúng** hoặc backend thực đã phân quyền. Tầng UI test phải assert người dùng thật nhìn thấy màn hình nào và Back hoạt động ra sao.

## 6. Kiểm thử biểu mẫu: validation, input, IME và kết quả gửi

### 6.1. Hợp đồng của biểu mẫu báo cáo

Biểu mẫu `CreateReport` có trường **Tiêu đề** và **Mô tả**, nút **Lưu**. Để test có kết quả rõ ràng, giả định policy bài học:

- Tiêu đề sau **Unicode-aware trim** phải dài **1–80 grapheme clusters** (ký tự người dùng cảm nhận), không chỉ 80 UTF-16 code units; quy định độ dài sản phẩm phải được backend kiểm cùng semantics.
- Mô tả không bắt buộc, tối đa **2.000 grapheme clusters** trong ví dụ; không đồng nhất với số byte API/DB và giới hạn file attachment.
- Dữ liệu tiêu đề rỗng hoặc chỉ dấu cách không được submit.
- Các ký tự tiếng Việt có dấu, emoji, ký tự ghép dấu và xuống dòng trong mô tả phải được bảo toàn theo policy.
- User nhấn Lưu hợp lệ → trạng thái Submitting; trong khi request đang bay, không tạo mutation trùng.
- HTTP 201/200 cùng receipt hợp lệ → hiển thị thành công/sang Detail sau khi local state commit.
- HTTP 400 field errors → hiển thị lỗi ở đúng trường nhưng không xóa nội dung đã nhập.
- HTTP 503/timeout → thông báo tạm thời và cho retry theo policy, không báo đã lưu server.
- Nếu sản phẩm cho **lưu offline local**, label phải phân biệt “Đã lưu trên thiết bị” với “Đã đồng bộ lên server”.

Đây là policy **giả định phục vụ bài học**. Dự án thực có thể đếm byte, UTF-16, code point hoặc grapheme; nhất thiết đồng thuận giữa UI/backend và viết tests cho ranh giới đó.

### 6.2. Ma trận trường nhập

| Đầu vào tiêu đề | Expected | Bài học |
|---|---|---|
| `""` | Required error; không gửi request | Empty |
| `"   "` | Required error sau trim | Whitespace |
| `"K"` | Valid | Lower boundary |
| `"Kiểm tra trạm bơm số 2"` | Valid, giữ tiếng Việt | Unicode |
| 80 grapheme clusters | Valid nếu policy cho tới 80 | Upper boundary |
| 81 grapheme clusters | Length error | Off-by-one |
| Emoji/ký tự tổ hợp | Count theo grapheme, không cắt đôi surrogate | Unicode/IME |
| Dán văn bản dài 10.000 ký tự | Không crash; báo/truncate theo policy rõ | Paste |
| Toàn ký tự điều khiển không hợp lệ | Reject/normalize theo policy | Data safety |
| Chuỗi gồm RTL/LTR | Hiển thị/cursor/accessibility hợp lý | Internationalization |

Backend luôn validate độc lập. UI validation nhằm **phản hồi sớm**, không phải lớp bảo vệ duy nhất chống dữ liệu xấu hay request bị chỉnh sửa.

### 6.3. Đếm ký tự Unicode có thể sai ở đâu?

Ví dụ chữ “ế” có thể được biểu diễn dưới dạng một code point dựng sẵn hoặc một chuỗi có dấu kết hợp. Emoji gia đình có nhiều code points và zero-width joiners nhưng hiển thị một grapheme. Android Kotlin `String.length` đếm **UTF-16 code units**; Swift `String.count` đếm extended grapheme clusters (không tương đương byte count). Nếu hợp đồng yêu cầu grapheme count:

- Kotlin cần một grapheme boundary algorithm/API tương thích Unicode/SDK thực tế (ICU/BreakIterator theo version, test normalize).
- Swift có thể dùng `String.count` khi đúng quy tắc sản phẩm; vẫn test Unicode normalization/serialization.
- Backend cũng phải xác thực cùng rule, không chỉ tin client báo số ký tự.
- Tránh truncate bằng `substring(0,80)` trên UTF-16 code units làm đứt surrogate hoặc dấu.

Không nên biến unit tests validator thành test của keyboard. Unit kiểm đếm và error rule; UI test xác nhận bàn phím, focus, error label và autofill thực sự hoạt động trên platform.

### 6.4. Hàm validation Kotlin độc lập UI

```kotlin
data class ReportFormData(
    val title: String,
    val description: String
)

data class FieldErrors(
    val titleError: String? = null,
    val descriptionError: String? = null
) {
    val isValid: Boolean
        get() = titleError == null && descriptionError == null
}

interface GraphemeCounter {
    fun count(text: String): Int
}

class ReportFormValidator(
    private val graphemes: GraphemeCounter
) {
    fun validate(form: ReportFormData): FieldErrors {
        val title = form.title.trim()
        return FieldErrors(
            titleError = when {
                title.isEmpty() -> "REQUIRED"
                graphemes.count(title) > 80 -> "TOO_LONG"
                else -> null
            },
            descriptionError = when {
                graphemes.count(form.description) > 2000 -> "TOO_LONG"
                else -> null
            }
        )
    }
}
```

**Không coi đoạn này là grapheme implementation:** interface được inject để tránh tự dùng `String.length` sai semantics. Test validator dùng counter fake/scripted cho boundaries; một **contract test của counter thật** phải chạy với Unicode fixtures trên các phiên bản Android được hỗ trợ.

### 6.5. JUnit kiểm ranh giới

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FormValidatorTest {
    private val asciiOnlyCounter = object : GraphemeCounter {
        override fun count(text: String): Int = text.length
    }
    private val validator = ReportFormValidator(asciiOnlyCounter)

    @Test
    fun blankAndSpacesAreRequired() {
        assertEquals(
            "REQUIRED",
            validator.validate(ReportFormData("   ", "Mô tả"))
                .titleError
        )
    }

    @Test
    fun lengthBoundaryForAscii() {
        assertTrue(
            validator.validate(ReportFormData("A".repeat(80), ""))
                .isValid
        )
        assertEquals(
            "TOO_LONG",
            validator.validate(ReportFormData("A".repeat(81), ""))
                .titleError
        )
    }
}
```

**Cảnh báo phạm vi:** `asciiOnlyCounter` chỉ đúng với test ASCII của hai trường hợp này; **không dùng fake này để tuyên bố đã kiểm Unicode graphemes**. Những tests tiếp theo phải dùng ICU/grapheme counter thực với precomposed/decomposed Vietnamese, combining marks và emoji ZWJ.

### 6.6. Lỗi field-level so với global error

Một lỗi 400 có response:

```json
{
  "code": "VALIDATION_ERROR",
  "fieldErrors": {
    "title": "TITLE_TOO_LONG"
  }
}
```

Repository/view model map lỗi `title` tới label tương ứng, focus phù hợp và khả năng đọc bằng screen reader; **không tự xóa title**. Các lỗi 503/timeout/401 không gắn nhầm vào riêng title nếu do hệ thống hoặc auth. Nếu backend trả field name lạ, không crash; có fallback tổng quát.

### 6.7. IME, focus và keyboard

UI test tối thiểu cần kiểm:

1. Focus đặt vào trường đúng khi chạm hoặc khi form hiển thị theo UX.
2. Phím Next chuyển từ Tiêu đề sang Mô tả, Done/Submit có ý nghĩa rõ.
3. Khi keyboard mở, nút Lưu và error text vẫn tiếp cận được qua scroll/IME insets.
4. Enter/newline trong tiêu đề vs mô tả đúng policy; mô tả multiline không bị submit ngoài ý muốn.
5. Dán dữ liệu, autocorrect, phần văn bản composition của bộ gõ tiếng Việt không bị validator chặn bất thường khi đang nhập.
6. Keyboard dismiss không làm mất input.
7. Autofill/Password Manager điền trường đăng nhập đúng và không tự log secrets.
8. External keyboard/switch access/VoiceOver/TalkBack có thể điều hướng theo thứ tự hợp lý.

### 6.8. Accessibility thuộc hợp đồng kiểm thử form

- Trường có **label** và hint; không dùng placeholder là nhãn duy nhất nếu nó biến mất khi gõ.
- Error message được liên kết với field, dễ đọc ở text scale lớn và screen reader.
- Trạng thái loading/error/success được truyền đạt bằng text/semantics hoặc accessibility announcement hợp lý, không chỉ màu đỏ/xanh.
- Nút Submit khi disabled phải có lý do rõ; với nút “Đăng nhập” chờ mạng, có thông báo đang xử lý.
- Target touch đáp ứng chỉ dẫn accessibility phù hợp nền tảng, điều hướng thứ tự tự nhiên.
- Dữ liệu mật khẩu phải dùng secure entry; nút show/hide password rõ semantics và không đưa password vào accessibility label/screenshot nếu không cần.

### 6.9. Luồng lỗi form cần test theo hành vi

```text
Input:
  title="Kiểm tra trạm bơm số 2"
  description="Đã kiểm tra áp suất đầu vào"
When:
  click Save; fake backend holds response
Then:
  UI shows Submitting, duplicate Save disabled/ignored

When:
  fake releases HTTP 503
Then:
  title and description unchanged
  error visible and accessible
  no success route
  retry uses stable idempotency policy
```

Nếu người dùng sửa form trong lúc một request đang bay, policy phải quyết định có cho sửa, queue bản mới hay khóa editor. Một ACK cũ không được đánh dấu nội dung mới chưa gửi là đã đồng bộ. Đây là lỗi UI + repository rất dễ bỏ sót nếu chỉ assert một lần click.

## 7. Đăng nhập là một workflow trạng thái, không phải một nút chuyển màn

### 7.1. Những kết quả có thể xảy ra

| Đầu vào / điều kiện | Kết quả UI mong đợi | Trạng thái session |
|---|---|---|
| Email/password bỏ trống | Field errors, không gọi API | ANONYMOUS |
| Format email sai | Báo format theo policy, không submit | ANONYMOUS |
| Credentials A hợp lệ | Loading → authenticated → đích hợp lệ | AUTHENTICATED A |
| Password sai | Lỗi trung tính, giữ email, password theo security UX | ANONYMOUS |
| HTTP 503 / timeout | Thông báo tạm thời, retry có backoff | ANONYMOUS |
| HTTP 429 / account lock | Rate-limit message theo API, không spam | LOCKED/RATE_LIMITED |
| Cần OTP/MFA | Chuyển bước challenge, không cấp quyền đầy đủ trước verify | MFA_REQUIRED |
| OTP sai/hết hạn | Lỗi và khả năng nhập lại theo policy | MFA_REQUIRED |
| Session restored hợp lệ | Có thể đi Home hoặc pending destination | AUTHENTICATED |
| Session expired khi mở report | Chuyển login, giữ pending safe intent | SESSION_EXPIRED |
| Logout | Clear auth/private back stack; pending work fenced | ANONYMOUS |
| A logout/B login, response A về muộn | Không commit A session/dữ liệu vào B | AUTHENTICATED B |

Không cho UI chuyển thẳng từ “email/password nhập đủ” sang Home khi server chưa xác minh. Bảo mật không dựa vào client Boolean `isLoggedIn=true`; backend vẫn phải bảo vệ mỗi endpoint.

### 7.2. Auth state machine

```mermaid
stateDiagram-v2
    [*] --> CheckingSession
    CheckingSession --> Anonymous: No valid session
    CheckingSession --> Authenticated: Restored and validated
    Anonymous --> Submitting: Valid form and submit
    Submitting --> Anonymous: Invalid credentials / temporary error
    Submitting --> RateLimited: 429 or account lock
    Submitting --> MFARequired: Challenge issued
    Submitting --> Authenticated: Login verified and session stored
    MFARequired --> Authenticated: Challenge verified
    MFARequired --> MFARequired: Bad code / retry allowed
    RateLimited --> Anonymous: Retry allowed by policy
    Authenticated --> SessionExpired: Token expired / revoked
    SessionExpired --> Anonymous: Clear or reauthenticate
    Authenticated --> Anonymous: Logout
```

Đây là sơ đồ logic; các cạnh nhạy cảm cần **server-confirmed evidence** và transaction/session policy. Một auth UI test có thể dùng fake auth service để kích hoạt cạnh cụ thể, nhưng **không thể chứng minh refresh token, JWT/JWS validation, revocation hoặc MFA bảo mật bằng fake alone**.

### 7.3. Loading và chống gửi lặp

Giả sử user gõ `user-a@example.test`, mật khẩu test, nhấn Login hai lần khi network bị giữ ở gate. Expected:

- Một login request cho một submit attempt, hoặc backend có idempotent/serialize policy tương đương.
- Nút Login chuyển disabled/processing, hoặc action thứ hai bị bỏ qua an toàn.
- Không tạo hai navigation events đưa hai Home vào stack.
- Loading indicator/text có accessibility semantics.
- Nếu request cuối cùng lỗi 503, UI vẫn ở Login với input theo policy.
- Hủy màn hình/cancel task không được tự chuyển Home nhờ một response cũ.

**Không nhất thiết mọi endpoint authentication dùng idempotency key**; nhiều login APIs là verify credentials, không tạo mutation như tạo báo cáo. Tuy nhiên UI vẫn cần single-flight/dedupe hoặc sequence fencing để tránh race.

### 7.4. Auth outcomes typed

```kotlin
sealed interface LoginOutcome {
    data class Authenticated(
        val accountId: String,
        val sessionGeneration: Long
    ) : LoginOutcome
    data class MfaRequired(val challengeId: String) : LoginOutcome
    data object InvalidCredentials : LoginOutcome
    data class RateLimited(val retryAfterSeconds: Long?) : LoginOutcome
    data object TemporaryFailure : LoginOutcome
}

interface LoginGateway {
    suspend fun login(
        email: String,
        password: String
    ): LoginOutcome
}
```

Trong production, **password không được log/cache lâu dài**, token storage/renewal và account scope thuộc auth repository. Một outcome trả `Authenticated` phải là kết quả đã được backend xác minh, không do client tự bịa. Dùng fake trong UI test để tạo state, rồi có integration tests của adapter và backend.

### 7.5. Kotlin reducer cho UI login đơn giản

```kotlin
sealed interface LoginUiState {
    data object Editing : LoginUiState
    data object Submitting : LoginUiState
    data class Error(val code: String) : LoginUiState
    data class Authenticated(
        val account: String,
        val sessionGeneration: Long
    ) : LoginUiState
    data class Mfa(val challengeId: String) : LoginUiState
}

fun loginUiAfterResponse(outcome: LoginOutcome): LoginUiState =
    when (outcome) {
        is LoginOutcome.Authenticated -> LoginUiState.Authenticated(
            outcome.accountId, outcome.sessionGeneration
        )
        is LoginOutcome.MfaRequired -> LoginUiState.Mfa(
            outcome.challengeId
        )
        LoginOutcome.InvalidCredentials ->
            LoginUiState.Error("INVALID_CREDENTIALS")
        is LoginOutcome.RateLimited ->
            LoginUiState.Error("RATE_LIMITED")
        LoginOutcome.TemporaryFailure ->
            LoginUiState.Error("NETWORK_TEMPORARY")
    }
```

Reducer thuần giúp test mapping error/route, nhưng UI test còn phải chứng minh state được render đúng, nút có disable, keyboard hoạt động và một response muộn không được áp dưới session generation mới.

### 7.6. Email/password validation không được lẫn với xác thực

Form có thể kiểm email giống `user-a@example.test`, password không rỗng, nhưng **chỉ backend** quyết định tài khoản/mật khẩu có đúng. Các lỗi “email không tồn tại” hay “password sai” có thể gây user enumeration nếu tách quá cụ thể; UI hiển thị thông báo trung tính theo security policy, còn log chỉ lưu mã kỹ thuật đã giảm nhạy cảm. Test:

- Không show password trong message/screenshot/accessibility tree.
- Không gửi request khi form còn invalid.
- Không kiểm password bằng cách hardcode literal trong app.
- Không vô hiệu hóa rate limit hoặc certificate validation để test “nhanh hơn”.
- Autofill/credential manager có thể đưa input không đi qua chuỗi gõ từng ký tự; validator phải hoạt động.

### 7.7. MFA và OTP: state gắn với challenge

Một flow MFA có:

```text
Login A valid -> MFA_REQUIRED challenge C-204
User enters fake code "123456"
Server verifies challenge C-204 + session binding
Success -> authenticated A
```

Những test quan trọng:

- OTP quá ngắn/quá dài/ký tự không hợp lệ có field error; SMS autofill có thể điền đủ mã mà không gọi từng keystroke.
- OTP sai/hết hạn giữ user ở bước MFA với thông báo phù hợp.
- Request resend code chịu rate limit/timer policy, không dễ tạo spam.
- Logout hoặc login B vô hiệu hóa challenge C-204 của A trên UI.
- Rotation/background không tự mất challenge nếu policy cho restore, nhưng challenge ID/token không rò ra logs/screenshot.
- UI chỉ vào Home sau **MFA verified**, không sau bước login password đầu tiên.

Không gọi dịch vụ SMS/email thật trong unit/UI test; dùng fake challenge service và kiểm integration riêng trong môi trường kiểm soát.

### 7.8. Session expiry, refresh và logout

Khi API `GET /reports/REP-204` trả 401 trong khi user đang ở Detail:

1. Auth repository thử refresh token theo policy, **không để UI tự lưu token**.
2. Nếu refresh thành công, retry request đúng owner và giữ navigation intent.
3. Nếu thất bại/refresh token revoked, clear session và private caches phù hợp; đi Login.
4. Khi user đăng nhập lại, pending route được evaluate cùng **session generation mới** và re-check authorization.
5. Khi logout, chặn các requests đang bay của A ghi lại session/cache A vào UI B; không dùng token B để retry A work.

Test nên tách **access token expired nhưng refresh thành công**, **refresh bị revoked**, và **logout chủ động**; kết quả UI khác nhau theo policy. Không xóa local draft của user chỉ vì session expired nếu sản phẩm cho phép giữ dữ liệu offline theo account; cần retention/owner fencing.

### 7.9. Login redirect không được tự tạo open redirect

Pending destination là **internal typed intent** được parse/whitelist, không tự điều hướng tới URL bất kỳ được đưa qua query `next=https://...`. Nếu app có OAuth/OIDC login ở browser, authorization-code/PKCE, state, nonce và callback handling thuộc protocol security phải được kiểm đúng adapter/backend; **đừng viết UI test fake để kết luận OAuth secure**. UI tests chỉ xác nhận app quay lại state hợp lệ và không dùng stale callback.

### 7.10. Test một cặp tài khoản trên cùng thiết bị

| Bước | Expected |
|---|---|
| Login A | Home A; report `REP-204` được truy cập nếu backend cho phép |
| A đang ở Detail; logout | Xóa private back stack/cancel hoặc fence A effects |
| Login B | Home B, không thấy report A |
| B mở lại link `REP-204` | Denied/fallback; không hiển thị nội dung A |
| Response từ request A tới muộn | Không commit sang B hoặc tự điều hướng |
| B logout rồi A login | Tải/khôi phục A theo policy; không “mượn” token/cached B |

Test này có nguy cơ cao về quyền riêng tư. Thực hiện cả **UI assertion** (không thấy text/report A) và **backend authorization test** (B bị deny API), không chỉ chụp screenshot lúc đầu.

## 8. Android Jetpack Compose UI Test: semantics và thao tác người dùng

### 8.1. Hệ sinh thái và vị trí test

Với Jetpack Compose, các API thường dùng thuộc **Compose UI testing**: `createComposeRule()` cho component tests, `createAndroidComposeRule<Activity>()` khi cần Activity, `onNodeWithTag/onNodeWithText/onNodeWithContentDescription`, các thao tác `performClick/performTextInput/performImeAction` và assertions. Phiên bản dependency và Gradle config phải đồng bộ với Compose BOM, Kotlin, AndroidX Test của dự án.

Ví dụ thư mục phổ biến:

```text
app/src/test/...                -> JVM unit: validators/reducers/route guards
app/src/androidTest/...         -> instrumented Compose UI/Espresso tests
app/src/main/...                -> code production, DI composition root
```

Không cần chạy emulator cho pure Kotlin validator test, nhưng test phụ thuộc Android UI/IME/Activity cần môi trường instrumented hoặc công cụ tương đương được hỗ trợ. Nếu dự án dùng Robolectric Compose tương thích thì ghi rõ phạm vi; đừng coi đó là bằng chứng bàn phím và system Back của máy thật.

### 8.2. Mẫu màn hình Login có định danh ổn định

```kotlin
@Composable
fun LoginForm(
    isSubmitting: Boolean,
    error: String?,
    onSubmit: (String, String) -> Unit
) {
    var email by rememberSaveable { mutableStateOf("") }
    var password by rememberSaveable { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = email,
            onValueChange = { email = it },
            label = { Text("Email") },
            singleLine = true,
            modifier = Modifier.testTag("login.email")
        )
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            label = { Text("Mật khẩu") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            modifier = Modifier.testTag("login.password")
        )
        if (error != null) {
            Text(error, modifier = Modifier.testTag("login.error"))
        }
        Button(
            enabled = !isSubmitting,
            onClick = { onSubmit(email, password) },
            modifier = Modifier.testTag("login.submit")
        ) {
            Text(if (isSubmitting) "Đang đăng nhập" else "Đăng nhập")
        }
    }
}
```

**Mã minh họa một composable con**; cần import Compose Material3, foundation/runtime/saveable/testTag, layout và text visual transformation trong dự án thật. Các dự án production còn cần keyboardOptions/IME actions, validation/error semantics, secure content handling, accessibility, rate limit và auth callbacks. Không viết raw password vào logs.

### 8.3. Compose component test: click và validation

```kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class LoginFormUiTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun validFieldsCallSubmitOnceAndShowBusyState() {
        var calls = 0
        var submittedEmail = ""
        val busy = androidx.compose.runtime.mutableStateOf(false)

        rule.setContent {
            LoginForm(
                isSubmitting = busy.value,
                error = null
            ) { email, _ ->
                calls++
                submittedEmail = email
                busy.value = true
            }
        }
        rule.onNodeWithTag("login.email")
            .performTextInput("user-a@example.test")
        rule.onNodeWithTag("login.password")
            .performTextInput("ExamplePass!42")
        rule.onNodeWithTag("login.submit").performClick()
        rule.onNodeWithTag("login.submit").assertIsNotEnabled()

        rule.runOnIdle {
            assertEquals(1, calls)
            assertEquals("user-a@example.test", submittedEmail)
        }
    }

    @Test
    fun serverErrorIsVisibleWithoutLeavingLogin() {
        rule.setContent {
            LoginForm(
                isSubmitting = false,
                error = "Không thể kết nối. Vui lòng thử lại."
            ) { _, _ -> }
        }
        rule.onNodeWithTag("login.error").assertExists()
        rule.onNodeWithTag("login.submit").assertExists()
    }
}
```

**Đừng suy thêm từ test này:** `LoginForm` ví dụ **chưa tự validate blank fields**, vì vậy test trên chỉ kiểm callback và trạng thái busy do host cung cấp. Để kiểm invalid form **không gọi API**, đặt `ReportFormValidator`/login validation trong view model/use case rồi inject fake và assert request count = 0. Test “đã login” phải kiểm auth repository và navigation, không chỉ busy Button.

### 8.4. Khi nào dùng `testTag`, text hoặc content description?

| Selector | Khi hữu ích | Rủi ro |
|---|---|---|
| `onNodeWithText("Đăng nhập")` | Text là một phần hợp đồng UX | Localization làm test đổi theo ngôn ngữ |
| `onNodeWithTag("login.submit")` | Stable test identity trong codebase | Tag bị đổi/nhân hoặc đặt trên parent sai |
| `onNodeWithContentDescription(...)` | IconButton có accessibility label | Không dùng description chỉ để phục vụ test |
| Semantics role/state | Assert button enabled/disabled, error | Bị thiếu semantics khi custom composable |

Một testTag có thể phục vụ automation, nhưng **không thay accessibility label**. Với nút icon không có text, contentDescription phải có ý nghĩa cho TalkBack. Tránh select theo node index `onAllNodes()[3]` vì UI layout thay đổi dễ gây flaky.

### 8.5. Form test: text input và IME

```kotlin
// Sketch inside an Android instrumented Compose test:
rule.onNodeWithTag("report.title")
    .performTextInput("Kiểm tra trạm bơm số 2")
rule.onNodeWithTag("report.description")
    .performTextInput("Đã kiểm tra áp suất đầu vào")
rule.onNodeWithTag("report.save").performClick()
rule.onNodeWithTag("report.error").assertDoesNotExist()
```

Đây là **test sketch**, vì `ReportForm` chưa được định nghĩa trong ví dụ. Thực tế cần có test riêng cho blank, 80/81 graphemes, 400/503, rotation, keyboard hidden/visible, soft keyboard IME action và accessibility. Test nhập dữ liệu không chứng minh backend đã lưu; sau click, assert state/receipt/navigation phù hợp.

### 8.6. Compose navigation test với TestNavHostController

Một test graph tích hợp có thể tạo `TestNavHostController` và `ComposeNavigator`, đồng thời render một `NavHost` tối giản:

```kotlin
import androidx.activity.ComponentActivity
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.ComposeNavigator
import androidx.navigation.testing.TestNavHostController
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class ReportNavigationTest {
    @get:Rule
    val rule = createAndroidComposeRule<ComponentActivity>()

    private lateinit var nav: TestNavHostController

    @Test
    fun openReportThenNavigateUpToHome() {
        rule.setContent {
            nav = TestNavHostController(LocalContext.current).apply {
                navigatorProvider.addNavigator(ComposeNavigator())
            }
            NavHost(nav, startDestination = "home") {
                composable("home") {
                    Button(
                        onClick = { nav.navigate("report/REP-204") },
                        modifier = Modifier.testTag("home.openReport")
                    ) { Text("Mở báo cáo") }
                }
                composable("report/{id}") {
                    Button(
                        onClick = { nav.popBackStack() },
                        modifier = Modifier.testTag("report.up")
                    ) { Text("Quay lại") }
                }
            }
        }

        rule.onNodeWithTag("home.openReport").performClick()
        rule.runOnIdle {
            assertEquals(
                "REP-204",
                nav.currentBackStackEntry?.arguments?.getString("id")
            )
        }
        rule.onNodeWithTag("report.up").performClick()
        rule.onNodeWithTag("home.openReport").assertExists()
    }
}
```

**Giới hạn:** graph này là fixture nhỏ, không chứa auth; test chứng minh link/nút Up trong graph **được dựng**, không test system Back gesture hoặc security. Dự án thực cần AndroidX Navigation Testing/Compose dependencies tương thích, Activity test manifest, single controller stable across recomposition và test deep links qua Activity/intent riêng. Không khởi tạo controller mới trong production mỗi lần UI recomposes.

### 8.7. System Back phải có test riêng

Khi kiểm system Back, dùng Activity integration/instrumented UI test với `Espresso.pressBack()` hoặc API điều khiển Back hiện hành theo môi trường. Không thay thế hoàn toàn bằng `nav.popBackStack()` gọi trực tiếp, vì lời gọi đó bỏ qua OS dispatch, predictive-back integration, keyboard state và Activity lifecycle. Nếu keyboard đang mở, system Back **có thể đóng keyboard trước**, không pop destination ngay; test phải định nghĩa expected cho từng trạng thái.

### 8.8. Rotation, state restoration và Compose

`remember` thường không đủ để giữ form input qua Activity recreation; `rememberSaveable` có thể hỗ trợ trạng thái UI nhỏ, còn business draft cần SavedStateHandle/repository/DB theo yêu cầu bền. Test:

- Nhập title nhưng chưa submit; rotate Activity; title vẫn giữ hoặc draft được phục hồi theo contract.
- Nếu đang Submitting, recreate không tự gửi lại mutation mới.
- Restore navigation path không khôi phục Home/Detail private của user đã logout.
- Scroll/cursor/focus có thể restore hoặc reset theo UX, không hứa lưu mọi state tự động.
- Process death khác rotation: dùng instrumented process recreation/test harness tương ứng để chứng minh chứ không suy từ `rememberSaveable` alone.

### 8.9. Espresso/View-based Android

Dự án Android cũ dùng XML/View/Fragment có thể sử dụng Espresso:

```kotlin
import androidx.test.espresso.Espresso.onView
import androidx.test.espresso.action.ViewActions.click
import androidx.test.espresso.action.ViewActions.replaceText
import androidx.test.espresso.assertion.ViewAssertions.matches
import androidx.test.espresso.matcher.ViewMatchers.withId
import androidx.test.espresso.matcher.ViewMatchers.isDisplayed

// Sketch: actual R.id values exist only in the app project.
onView(withId(R.id.email))
    .perform(replaceText("user-a@example.test"))
onView(withId(R.id.password))
    .perform(replaceText("ExamplePass!42"))
onView(withId(R.id.loginButton)).perform(click())
onView(withId(R.id.homeRoot)).check(matches(isDisplayed()))
```

**Không thể paste sketch này vào một module thiếu R.id/login Activity rồi build được.** Nó minh họa matcher/action/assertion; cần ActivityScenario/DI stub auth, Espresso idling và test config thực. Trong app hybrid Compose + Views, có thể phải phối hợp Compose test rule với Espresso, tránh hai frameworks chờ nhau sai.

### 8.10. Idling và animation

Compose test rule có cơ chế đồng bộ với Compose frame/recomposition, nhưng **không tự biết** một coroutine trên Dispatchers.IO, OkHttp callback hoặc hệ thống push sẽ hoàn tất khi nào. Espresso có IdlingResource phù hợp; Compose có cơ chế đăng ký idling resource/test clock. Khuyến nghị:

1. Fake network có **controllable response gate** và state observable.
2. Test chờ một **điều kiện UI rõ** thay vì sleep thời gian đoán.
3. Với animation, dùng test clock/disable animation trong test môi trường phù hợp, không che lỗi lifecycle.
4. Timeouts chỉ là **guard chống treo**, không là cách tạo thứ tự.
5. Test fake không cần thực hiện server request thật để chứng minh screen state.

## 9. iOS XCUITest: thực hiện luồng đăng nhập và form như người dùng

### 9.1. Tách XCTest unit khỏi XCUITest

Trong dự án iOS:

```text
AppTests/
  LoginValidatorTests.swift       # Swift unit: pure policies
  RouteGuardTests.swift

AppUITests/
  LoginFlowUITests.swift          # XCUITest: launch and interact with app
  ReportFormUITests.swift
  ReportNavigationUITests.swift
```

**XCTest** có thể kiểm một reducer/validator Swift thuần không cần chạy toàn UI. **XCUITest** khởi chạy app đích rồi tìm accessibility elements, nhập input, nhấn nút, chờ màn hình. Để test ổn định, application build dành cho testing cần hỗ trợ **dependency injection/fixtures**, không trỏ vào production auth.

### 9.2. SwiftUI identifiers phải có nghĩa rõ

```swift
import SwiftUI

struct LoginView: View {
    @State private var email = ""
    @State private var password = ""
    let isSubmitting: Bool
    let errorMessage: String?
    let submit: (String, String) -> Void

    var body: some View {
        VStack {
            TextField("Email", text: $email)
                .textContentType(.username)
                .keyboardType(.emailAddress)
                .textInputAutocapitalization(.never)
                .accessibilityIdentifier("login.email")

            SecureField("Mật khẩu", text: $password)
                .textContentType(.password)
                .accessibilityIdentifier("login.password")

            if let errorMessage {
                Text(errorMessage)
                    .accessibilityIdentifier("login.error")
            }

            Button(isSubmitting ? "Đang đăng nhập" : "Đăng nhập") {
                submit(email, password)
            }
            .disabled(isSubmitting)
            .accessibilityIdentifier("login.submit")
        }
    }
}
```

Mã là **ví dụ giao diện nhỏ**, cần production view model, validation, localization, accessibility error announcement và bảo vệ credentials. Identifier là tên automation ổn định, **không thay label/hint/traits cho VoiceOver**. Trong SwiftUI, cách render `SecureField` và accessibility type có thể thay đổi theo iOS version; UI test query bằng accessibilityIdentifier và kiểm actual element tree khi cần.

### 9.3. XCUITest đăng nhập thành công

```swift
import XCTest

final class LoginFlowUITests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    func testValidAccountCanReachHome() {
        let app = XCUIApplication()
        app.launchArguments += [
            "-uiTesting",
            "-authFixture",
            "loginA_success"
        ]
        app.launch()

        let email = app.textFields["login.email"]
        XCTAssertTrue(email.waitForExistence(timeout: 5))
        email.tap()
        email.typeText("user-a@example.test")

        let password = app.secureTextFields["login.password"]
        password.tap()
        password.typeText("ExamplePass!42")

        app.buttons["login.submit"].tap()
        XCTAssertTrue(
            app.otherElements["screen.home"]
                .waitForExistence(timeout: 5)
        )
        XCTAssertFalse(app.staticTexts["login.error"].exists)
    }
}
```

**Quan trọng về fixtures:** đoạn test chỉ hoạt động khi **test build thực sự đọc launchArguments** và inject fake `AuthGateway` trả login A success, đồng thời gắn `screen.home` lên container có semantics/accessibility element phù hợp. Nếu không có test hook/identifier, việc test không tìm thấy node **không có nghĩa auth backend lỗi**. Không thêm bypass auth qua launch args trong release build; kiểm môi trường/build configuration để app production không cho phép giả user A từ command-line.

### 9.4. XCUITest lỗi 503 phải giữ input

```swift
func testTemporaryFailureKeepsUserOnLogin() {
    let app = XCUIApplication()
    app.launchArguments += [
        "-uiTesting", "-authFixture", "login503"
    ]
    app.launch()

    let email = app.textFields["login.email"]
    XCTAssertTrue(email.waitForExistence(timeout: 5))
    email.tap()
    email.typeText("user-a@example.test")

    let password = app.secureTextFields["login.password"]
    password.tap()
    password.typeText("ExamplePass!42")
    app.buttons["login.submit"].tap()

    XCTAssertTrue(
        app.staticTexts["login.error"]
            .waitForExistence(timeout: 5)
    )
    XCTAssertTrue(email.exists)
    XCTAssertFalse(app.otherElements["screen.home"].exists)
}
```

Đây là **một method đặt bên trong XCTestCase**. Lỗi 503 nên được mô phỏng ở fake network/auth adapter, không tắt Wi-Fi ngẫu nhiên vì sẽ phụ thuộc thiết bị/test runner. Để kiểm credentials không bị lộ, **không chụp UI screenshot password khi hiển thị ở dạng rõ**; dùng secureTextField và bảo vệ artifacts.

### 9.5. XCUITest form validation/keyboard

```swift
func testReportTitleRequiredBeforeSaving() {
    let app = XCUIApplication()
    app.launchArguments += [
        "-uiTesting", "-startScreen", "reportForm"
    ]
    app.launch()

    let title = app.textFields["report.title"]
    XCTAssertTrue(title.waitForExistence(timeout: 5))
    title.tap()
    title.typeText("   ")
    app.buttons["report.save"].tap()

    XCTAssertTrue(
        app.staticTexts["report.title.error"]
            .waitForExistence(timeout: 5)
    )
    XCTAssertFalse(app.otherElements["screen.reportDetail"].exists)
}
```

Để test này có giá trị, test build phải mount đúng report form test fixture và validation code thật. Test màn hình hiển thị error **chưa chứng minh không gọi network**; bổ sung spy onSubmit/request count ở component/integration tier, hoặc backend test log fake khi cần.

### 9.6. NavigationStack và modal trong XCUITest

Ví dụ test từ Home đến Report:

```swift
func testOpenReportAndNavigateBack() {
    let app = XCUIApplication()
    app.launchArguments += [
        "-uiTesting", "-authFixture", "alreadyLoggedInA"
    ]
    app.launch()

    XCTAssertTrue(
        app.otherElements["screen.home"]
            .waitForExistence(timeout: 5)
    )
    app.buttons["report.open.REP-204"].tap()
    XCTAssertTrue(
        app.otherElements["screen.reportDetail"]
            .waitForExistence(timeout: 5)
    )
    app.buttons["navigation.back"].tap()
    XCTAssertTrue(app.otherElements["screen.home"].exists)
}
```

Back button và swipe-to-go-back là **hai đường thao tác khác nhau**; test thêm swipe gesture nếu UX cho phép, đặc biệt khi form đang dirty/keyboard mở. Không giả mọi `NavigationStack` có một button mang identifier `navigation.back`: phải gắn identifier hoặc query theo navigation bar UX của app.

### 9.7. Chờ UI đúng cách

XCUITest có `waitForExistence(timeout:)`; dùng nó thay một chuỗi `sleep(2)`. Với button cần **hittable**, có thể chờ/scroll cho tới khi trong viewport theo test harness và UI contract. Một element `exists` nhưng bị keyboard che có thể **không tap được**. Test:

- Mở keyboard, scroll tới Save và kiểm nút có thể tương tác.
- Nhập multiline description, return key không tự submit.
- Chuyển focus email → password qua IME/keyboard.
- Quay lại màn form sau push/pop và kiểm giá trị được giữ theo policy.
- Dynamic Type lớn/VoiceOver có thể đổi kích thước và vị trí; không tap bằng tọa độ cố định.

Nếu một test “ổn” chỉ nhờ tăng sleep lên 20 giây, khả năng cao nó thiếu observable condition/idling hoặc dependency test không được kiểm soát.

### 9.8. Test double điều hướng khác kiểm OS Universal Links thật

Sử dụng `-startScreen reportDetail` hoặc `-incomingLink ...` trong **test-only composition root** rất hữu ích để dựng deep-link pending-state nhanh, nhưng **không chứng minh**:

- iOS đã cấu hình Associated Domains/Universal Links đúng.
- OS sẽ chuyển HTTPS link từ Safari/ứng dụng khác vào app.
- Callback URL mở từ cold start và khi app background hoạt động thật.
- App không nhận nhầm link của domain không xác minh.

Các mục này cần device/simulator integration test có cấu hình thật, test entitlement/associated domain và kiểm ủy quyền backend. Không “mở” private report chỉ vì URL đã được hệ điều hành chuyển vào app.

### 9.9. Đăng nhập qua hệ thống (Apple/Google/OAuth)

Nếu app dùng ASWebAuthenticationSession, Sign in with Apple, Credential Manager, browser, SSO:

- Unit/component test auth coordinator bằng typed callbacks/fake verified results.
- UI test app chuyển sang trạng thái chờ và trở về sau callback; không tự nhập mật khẩu production.
- Integration test OAuth/OIDC protocol với môi trường kiểm soát: `state`, nonce/PKCE, redirect URI, token validation và account binding.
- Kiểm user cancel, browser not returning, callback duplicate và callback từ phiên A tới sau logout/B login.
- Không lưu client secret vào mobile app hoặc bỏ qua TLS/certificate verification trong release build.

XCUITest/system browser automation có giới hạn platform và có thể cần người dùng can thiệp với sign-in real; **không ép một fake callback thành bằng chứng login provider thật đã hoạt động**.

### 9.10. UIKit và ứng dụng pha trộn

Với UIKit, gắn `accessibilityIdentifier` cho UITextField/UIButton/UIView container trong production code:

```swift
emailTextField.accessibilityIdentifier = "login.email"
passwordTextField.accessibilityIdentifier = "login.password"
submitButton.accessibilityIdentifier = "login.submit"
```

XCUITest không quan tâm view được tạo bằng UIKit hay SwiftUI nếu accessibility tree expose đúng. Một ứng dụng trộn UIKit/SwiftUI vẫn cần kiểm navigation stack, modal presentation, keyboard insets và session state tại ranh giới hai framework; không viết hai bộ test chỉ để test cùng một form validator thuần.

## 10. Làm UI test tất định: fake auth, controlled response và session store

### 10.1. Mỗi test cần một trạng thái bắt đầu rõ

Các nguồn flakiness phổ biến:

- Keychain/EncryptedSharedPreferences/Keystore còn session từ test trước.
- Database/cache còn report của account A.
- Network thật chạy chậm hoặc OTP service timeout.
- Keyboard từ test trước chưa dismiss, animation chưa settle.
- Deep link có pending route cũ.
- Test đổi locale/timezone nhưng không reset.
- Một global fake/singleton được chia sẻ giữa parallel runners.
- Server test account bị rate-limit do nhiều tests dùng chung credentials.

Một fixture tốt reset **auth/account state, local cache, pending intent, test clock, network responses và identifier generator** theo từng test. Không nên cố xóa toàn bộ Keychain/user data trên thiết bị cá nhân không thuộc test harness; chỉ dọn **app test sandbox** và IDs của test.

### 10.2. Composition root kiểm soát dependencies

```text
Production:
  AppStartup
    AuthRepository -> Secure token store + authenticated API
    ReportsRepository -> Room/Core Data + remote API
    NavigationCoordinator -> NavHost/NavigationStack
    Clock -> system clock

Instrumented UI tests:
  TestAppStartup (test build only)
    AuthRepository -> ScriptedAuthGateway + in-memory session
    ReportsRepository -> seeded test records
    NavigationCoordinator -> real graph + controlled initial intent
    Clock -> fixed/mutable test clock
```

Giữ **real UI/navigation implementation** trong UI test; fake chủ yếu phần mạng, token/session fixtures, thời gian và dữ liệu cần điều khiển. Nếu giả luôn nav graph bằng một màn hình viết riêng để test, test không còn phát hiện route wiring lỗi của production.

### 10.3. Test-only hook phải không tồn tại ở release

Ví dụ iOS `launchArguments=["-authFixture","alreadyLoggedInA"]` hoặc Android intent extra test mode chỉ được đọc trong **test-only DI composition root/configuration**. App phát hành không được cho bất kỳ user nào tự thêm argument/deep link để cấp quyền A. **Không bao giờ** có code dạng:

```kotlin
// INSECURE: never do this in a release build.
if (intent.getBooleanExtra("skipLogin", false)) {
    authState = Authenticated("test-A")
}
```

Test hook phải được ngăn bằng build variant/flavor/test target và QA xác nhận release binary không chứa bypass. Đối với integration cần backend thật, dùng sandbox/staging account/credentials đã được quản trị, không nhét production token vào test bundle.

### 10.4. Kotlin controllable fake để tạo race chính xác

```kotlin
import kotlinx.coroutines.CompletableDeferred

class HoldableLoginGateway : LoginGateway {
    val started = CompletableDeferred<Unit>()
    val response = CompletableDeferred<LoginOutcome>()
    var callCount = 0
        private set

    override suspend fun login(
        email: String,
        password: String
    ): LoginOutcome {
        callCount++
        started.complete(Unit)
        return response.await()
    }
}
```

Trong coroutine test:

```kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class LoginRaceFixtureTest {
    @Test
    fun oneHeldRequestIsControlledWithoutRealSleep() = runTest {
        val gateway = HoldableLoginGateway()
        val request = async {
            gateway.login("user-a@example.test", "ExamplePass!42")
        }

        gateway.started.await()
        assertEquals(1, gateway.callCount)
        gateway.response.complete(LoginOutcome.TemporaryFailure)
        assertEquals(LoginOutcome.TemporaryFailure, request.await())
    }
}
```

**Giới hạn:** fake này chỉ phục vụ **một request**; nếu test hai login concurrently, `CompletableDeferred` chung dễ đưa cả hai requests tới cùng outcome. Thiết kế per-request deferred/queue hoặc mutex/fake actor khi cần. Unit test vừa rồi không chứng minh UI disable double submit; nó chỉ minh họa cách **điều khiển thời điểm** không sleep. Để test A→B race, giữ response A, đổi session generation, release response, assert coordinator không commit auth A.

### 10.5. Controlled fake cho form submit

```text
Given form valid and network gate closed.
When click Save once.
Then:
  isSubmitting=true; duplicate request prevented.
When click Save again while gate closed.
Then:
  API call count remains one (or idempotent contract).
When gate returns 503.
Then:
  form input remains; error shown; no detail navigation.
When retry and gate returns accepted receipt.
Then:
  commit local state, navigate exactly once.
```

Không test bằng cách spam `performClick()` lúc nút đã disabled và suy “hai clicks thực sự đã đến ViewModel”: test riêng single-flight ở ViewModel/use case khi cần. Ở UI tier, kiểm nút disabled, thông báo loading và không tạo thêm server mutation.

### 10.6. Clock, OTP countdown và session expiry

OTP retry 30 giây, expiry 5 phút hay token expiry là **policy fixture**, không dựa `Date.now` của CI:

```text
Test clock T0=10:00:00
Resend disabled until T0+30s
Advance virtual clock to T0+29.999s -> still disabled
Advance to T0+30s -> enabled
Advance to T0+5m -> challenge expired
```

Đây là **unit/component time test**, không chứng minh Android WorkManager/iOS BGTask hay push được giao đúng giây. Production OTP/auth timeout phải dựa server/monotonic/time authority phù hợp, không để client chỉnh giờ gia hạn challenge.

### 10.7. Auto-reset và test isolation

Trong CI, mỗi test có:

1. Account/route/database fixture riêng và deterministic server state.
2. Không dùng shared mutable singleton auth giữa parallel tests.
3. Test setup xóa app-owned test data đúng sandbox, hoặc dùng per-test in-memory DB.
4. Test teardown hủy pending Tasks/coroutines, đóng DB/server, gỡ listener/idling.
5. Test runner ghi seed/fixture version/OS/build, không ghi password/OTP/token.
6. Test bị timeout phải ghi **FAIL/BLOCKED** rõ; không cho test runner bỏ qua silently.

Nếu một test chỉ PASS khi chạy đầu suite nhưng FAIL khi chạy sau logout test, đó là dấu hiệu **state leakage** của test harness hoặc app, không phải lý do để sắp xếp tests một cách giòn.

## 11. Kiểm thử vòng đời ứng dụng và quá trình khôi phục

### 11.1. Rotation và View recreation khác process death

| Sự kiện | Điều có thể tiếp tục tồn tại | Điều cần kiểm |
|---|---|---|
| Compose recomposition | Remember state/StateFlow theo owner | Không tự gọi login/submit lại |
| Activity rotation | SavedStateHandle/rememberSaveable và ViewModel tùy scope | Form draft, navigation, focus UX |
| Android process killed | Durable local DB + persisted small restore state | Không mất draft; không tự cấp session |
| SwiftUI view recreation | View model/repository tùy owner lifetime | Không nhân network Task/listener |
| iOS app background/foreground | Process có thể còn hoặc bị suspend/kill | Session refresh/pending route safe |
| Logout/account switch | Private state A phải bị fence/reset | Back và screenshot không hiện data A |

Đừng cho rằng “rotation PASS” đồng nghĩa “process death PASS”. Một in-memory StateFlow singleton có thể sống qua rotation nhưng biến mất khi process bị kill; local draft thực sự quan trọng phải có persistence theo policy.

### 11.2. Form đang nhập thì app chuyển nền

Fixture: user A nhập tiêu đề hợp lệ nhưng **chưa nhấn Lưu**; nhận cuộc gọi/chuyển app về nền. Khi quay lại:

- Nếu product policy có draft restore, input phải còn.
- Nếu app chỉ giữ session-level form, có thể reset sau process death nhưng phải thông báo rõ/không hứa dữ liệu bền.
- Mật khẩu có thể không restore sau process death vì bảo mật; đừng coi mất password là bug nếu policy intentionally clears.
- Nút Save không được tự chạy lại vì Activity/SwiftUI view constructed lần nữa.
- Nếu session expired, chuyển login nhưng bảo vệ draft theo owner phù hợp.

### 11.3. Đang submit thì hệ điều hành dừng app

Một POST đã được server xử lý nhưng client chưa nhận ACK có thể lặp sau restart. Form operation nên dùng **stable operation ID** và local outbox nếu cần offline/durable. UI test chỉ kiểm lúc resume/foreground không hiển thị false success; backend integration mới chứng minh idempotency.

Ví dụ:

```text
T0 user taps Save on REP-204 form
T1 client stores op-create-204 and request starts
T2 server commits mutation, ACK not received
T3 OS process killed
T4 app reopens, repository reconciles pending op
Expected:
  one server mutation
  UI shows pending until reconciled
  no duplicate report created
```

### 11.4. Logout khi màn hình Detail đang hiển thị

Test phải kiểm:

- Session state đổi và private navigation stack bị clear.
- API requests/lazy image loads thuộc A bị cancel/fence.
- Không render lại cached Detail A khi B login, kể cả response tới muộn.
- Recent-app snapshot/notification content/clipboard có privacy policy phù hợp.
- Dữ liệu cục bộ thuộc A được giữ/xóa theo chính sách logout rõ; không xóa nhầm dữ liệu B hoặc draft A chưa sync.

Không kiểm xóa session chỉ bằng “Login screen exists”; backend revocation/credential store/queued worker behavior là các tầng riêng phải có test.

### 11.5. Deep link cold start và warm start

Hai test khác nhau:

**Cold start:** process chưa tồn tại, OS mở link; app khởi tạo auth/session graph, parse pending intent và redirect nếu cần.

**Warm start:** app đang ở Home hoặc Login, nhận link thứ hai; tránh duplicate screens, không bỏ pending link mới theo policy, không redirect sai tài khoản.

Với Android, kiểm Intent/action/data/autoVerify/App Links config; với iOS, kiểm Universal Links/Associated Domains và callback từ scene/app lifecycle. Fake launch arg test có thể kiểm route handling, **không thay xác minh OS routing**.

### 11.6. Keyboard và Back sau vòng đời

Trên Android, system Back khi keyboard đang mở có thể đóng IME trước khi pop route; iOS swipe-back/keyboard dismiss có đường đi khác. Test cụ thể:

```text
Given Edit screen with keyboard open and unsaved title.
When first Back (Android policy): keyboard hides.
Then still on Edit, title preserved.
When next Back: unsaved changes confirmation appears.
When user chooses Stay: Edit remains with title.
```

Đây là **expected tùy thiết kế/UI-OS**, không áp vô điều kiện cho mọi app. Tại iOS, test tương đương cho navigation back/swipe + discard confirmation, kể cả khi keyboard che CTA.

## 12. Bảo mật và riêng tư trong kiểm thử UI

### 12.1. UI không phải security boundary duy nhất

- Ẩn nút “Xóa báo cáo” với user B không ngăn user B tự gọi API; server phải deny.
- Một deep link với report ID của A không trở thành được phép chỉ vì app đã parse.
- Test `Login successful` với fake không chứng minh password hashing, token storage, refresh, MFA, rate limiting.
- Test “password không hiển thị” không chứng minh password không bị log/network plaintext; cần code/security review và integration tests.
- Test `screen.home` sau login không chứng minh private data đã được owner scoped trong DB.

### 12.2. Sensitive UI artifacts

UI test runners thường tạo screenshot, video, logs, crash reports. Không dùng email/mật khẩu/tokens thật trong fixtures. Với test giả:

- Dùng `example.test` và opaque IDs.
- Không chụp raw token/OTP/recovery code hoặc thông tin cá nhân.
- Không đưa secrets vào testTag, contentDescription, deeplink query hay analytics metadata.
- Áp retention/permissions cho artifacts CI; dọn device test sandbox đúng phạm vi.
- Nếu cần screenshot trước và sau logout, dùng dữ liệu giả an toàn; xóa screenshot theo policy.

### 12.3. Quyền riêng tư khi dùng biometric/passkey

Nếu có biometric authentication/passkey:

- Test state UI khi prompt bị cancel, không khả dụng, lockout hoặc thành công **trong môi trường hỗ trợ**.
- Không giả một callback fake biometric là bằng chứng secure enclave/platform credential đã xác minh ngoài đời.
- Không yêu cầu UI test nhập passkey/tokens production.
- Với hệ điều hành khác nhau có thể có hạn chế mô phỏng biometric trong emulator/simulator; ghi BLOCKED/N/A trung thực.
- Accessibility alternative và fallback login phải được kiểm theo auth policy.

### 12.4. Localization và copy

Nếu app hỗ trợ tiếng Việt/English:

- Dùng định danh accessibility ổn định cho automation, nhưng kiểm **text UX** ở từng locale mục tiêu.
- Không so chuỗi tiếng Việt hardcoded ở mọi test nếu test đang chạy locale English; có resource/localization fixture rõ.
- Test long translated strings, Dynamic Type/font scale, RTL khi sản phẩm hỗ trợ.
- Error text nên đủ thông tin cho user nhưng không tiết lộ account enumeration/security details.
- Date/time trong OTP cooldown/expiry cần timezone/locale policy, không hardcode `dd/MM` nếu thiết kế đa vùng.

## 13. Ma trận kiểm thử điều hướng, biểu mẫu và luồng đăng nhập

Các ca **`UIT-01…UIT-80`** sau đây là **test plan đề xuất, chưa thực thi**. Quy ước báo cáo: **PASS** nếu chạy đúng tầng và có evidence; **FAIL** khi outcome sai; **BLOCKED** nếu thiếu môi trường/fixture/thiết bị; **N/A** nếu không áp dụng và có lý do. Đối với một case gồm nhiều tầng, ghi rõ từng kết quả: `UNIT=PASS, DEVICE=NOT_RUN` là trung thực hơn `PASS toàn bộ`.

### 13.1. Điều hướng, Back, deep link và redirect

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **UIT-01** | Launch khi session anonymous | Màn Welcome/Login; không nháy private Home | UI |
| **UIT-02** | Launch khi còn đang kiểm session | Loading/checking state; không render Detail A | UI |
| **UIT-03** | Session hợp lệ A được restore | Home A sau xác minh theo policy | UI + auth |
| **UIT-04** | Home A chọn REP-204 | Detail đúng report ID, một destination | Navigation |
| **UIT-05** | Detail REP-204 chọn Back | Về Home đúng stack theo entry point | Navigation |
| **UIT-06** | Detail chọn Edit rồi Back với form CLEAN | Về Detail, không submit | UI |
| **UIT-07** | Edit DIRTY rồi Back | Confirm discard/stay hoặc save draft theo policy | UI |
| **UIT-08** | Back sau login thành công | Không mở lại Login đang có credentials | Navigation |
| **UIT-09** | Double tap report row | Không nhân hai Detail cùng ID không chủ đích | Navigation |
| **UIT-10** | Deep link REP-204 lúc anonymous | Login và pending typed destination | Deep link |
| **UIT-11** | Login A sau deep link | Reauthorize rồi vào Detail REP-204 một lần | End-to-end UI |
| **UIT-12** | Login B không có quyền sau deep link | Denied/fallback, không render A report | UI + backend |
| **UIT-13** | Deep link invalid/malformed ID | Reject/NotFound, không crash | Parser/UI |
| **UIT-14** | Duplicate deep-link callback | Một navigation effect; không stack duplicate | Navigation |
| **UIT-15** | Cold-start vs warm-start deep link | Mỗi entry point đúng, pending route có owner fence | Device |
| **UIT-16** | Back khi IME mở trên Edit | Theo keyboard/Back policy, không mất draft | Device/UI |

### 13.2. Validation, Unicode, keyboard và biểu mẫu

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **UIT-17** | Submit title rỗng | Required error, không gọi remote | Validator + UI |
| **UIT-18** | Submit title chỉ dấu cách | Required error sau trim | Validator |
| **UIT-19** | Title một grapheme | Hợp lệ theo fixture | Validator |
| **UIT-20** | Title 80 grapheme | Hợp lệ theo upper bound giả định | Unicode unit |
| **UIT-21** | Title 81 grapheme | Too long, không gửi | Validator + UI |
| **UIT-22** | Tiếng Việt kết hợp/dựng sẵn | Count/normalize đúng policy, giữ nội dung | Unicode |
| **UIT-23** | Emoji ZWJ và surrogate pairs | Không cắt đôi glyph, length rule đúng | Unicode |
| **UIT-24** | Description 2.000/2.001 graphemes | Boundary đúng, không crash/truncate sai | Validator |
| **UIT-25** | Paste 10.000 ký tự | Có phản hồi an toàn, không ANR/crash | UI/device |
| **UIT-26** | IME Next/Done/Submit | Chuyển focus/submit đúng, không double submit | Device/UI |
| **UIT-27** | Keyboard mở, CTA Save dưới màn hình | Scroll/tap Save được, IME insets đúng | Device |
| **UIT-28** | Đóng keyboard/recreate screen | Input vẫn còn theo contract | UI/lifecycle |
| **UIT-29** | HTTP 400 fieldErrors title | Error đúng field, title không bị xóa | UI |
| **UIT-30** | Form hợp lệ nhưng HTTP 503 | Input giữ nguyên, lỗi hiển thị, không success route | UI+fake |
| **UIT-31** | Bấm Save hai lần khi request đang chờ | Một mutation intent/submit theo policy | UI + use case |
| **UIT-32** | Server ACK thành công sau local commit | Success UX và chuyển Detail một lần | UI + integration |

### 13.3. Luồng đăng nhập, MFA, lỗi mạng và session

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **UIT-33** | Email trống hoặc malformed | Field error; không gửi login | Unit + UI |
| **UIT-34** | Password trống | Required error, không gửi login | Unit + UI |
| **UIT-35** | A nhập đúng fake credentials | Loading → Authenticated A → Home/pending destination | UI |
| **UIT-36** | Password A sai | Lỗi trung tính; không cấp session | UI + auth adapter |
| **UIT-37** | Fake login API trả 503 | Giữ input theo policy, retry được, không Home | UI |
| **UIT-38** | Login API timeout | Không tạo success giả; UX chờ/thử lại rõ | UI + adapter |
| **UIT-39** | User double taps Login khi held response | Single-flight, không duplicate navigation | UI |
| **UIT-40** | HTTP 429 có Retry-After | Rate limit/cooldown theo policy, không spam | Auth + time |
| **UIT-41** | MFA challenge C-204 được yêu cầu | Hiển thị OTP, chưa cấp quyền hoàn chỉnh | UI auth |
| **UIT-42** | OTP giả 123456 verify thành công | Authenticated A, đúng pending route | UI |
| **UIT-43** | OTP sai/hết hạn | Lỗi, không vào Home, request count hợp lý | UI/auth |
| **UIT-44** | OTP resend chưa tới cooldown | Resend disabled, không gọi API | Unit + UI |
| **UIT-45** | OTP cooldown đúng thời điểm | Enabled theo server/clock policy | Time/UI |
| **UIT-46** | Access token expired, refresh thành công | Tiếp tục đúng user/route, không lộ login | Auth integration |
| **UIT-47** | Refresh token revoked | Clear session, đưa Login, giữ pending safe | Auth UI |
| **UIT-48** | Logout từ Detail REP-204 | Private stack clear, Back không xem lại Detail | Security UI |

### 13.4. Account isolation, concurrency, lifecycle và offline

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **UIT-49** | A logout rồi B login cùng device | B không thấy nội dung/cache A | UI + DB |
| **UIT-50** | B mở REP-204 thuộc A | API deny; UI denied/fallback | Backend + UI |
| **UIT-51** | Login A held request, B được login, response A về sau | Không commit A session vào B | Concurrency |
| **UIT-52** | Report fetch A về sau khi B login | Không render/cache A trong B | UI + repository |
| **UIT-53** | Auth callback của phiên cũ đến sau logout | Bỏ qua/fence theo generation | Coordinator |
| **UIT-54** | Login/navigation Activity rotation | State restore đúng, không submit lại | Android lifecycle |
| **UIT-55** | SwiftUI view recreated giữa login | Không nhân Task/request hoặc mất state ngoài policy | iOS lifecycle |
| **UIT-56** | App background với unsaved report form | Draft được giữ hoặc cảnh báo rõ theo policy | Lifecycle |
| **UIT-57** | Process killed sau form local-save | Restore durable draft/outbox | DB/device |
| **UIT-58** | Process killed sau server commit trước ACK | Retry same ID; một server effect | Backend E2E |
| **UIT-59** | App offline khi login | Network error, không tự auth bằng cache sai | UI/auth |
| **UIT-60** | Report form offline local-first Save | “Đã lưu trên thiết bị”, không “Đã đồng bộ” | UI |
| **UIT-61** | System Back với keyboard open | Thao tác keyboard/stack theo policy, input không mất | Device |
| **UIT-62** | Deep-link route pending rồi app process recreation | Intent scoped/validated/consumed đúng | Device |
| **UIT-63** | Report upload ACK cũ khi user vừa sửa tiếp | UI vẫn DIRTY cho edit mới, không false synced | Repository/UI |
| **UIT-64** | Hủy login Task/request | Không hiện Home từ response đã bị hủy | Async/UI |

### 13.5. Accessibility, integration, CI và phân biệt evidence

| Mã | Tình huống | Kết quả mong đợi | Tầng |
|---|---|---|---|
| **UIT-65** | TalkBack/VoiceOver đọc trường Login | Label/password semantics đúng | Accessibility device |
| **UIT-66** | Field error khi screen reader đang focus | Error được truy cập/announcement hợp lý | Accessibility |
| **UIT-67** | Dynamic Type/font scale lớn | Fields/CTA không bị cắt, scroll được | Device/UI |
| **UIT-68** | Dark mode/landscape/small screen | Nội dung và keyboard/CTA vẫn usable | Visual/device |
| **UIT-69** | Hardware keyboard/switch access | Focus/order/submit/cancel đúng | Device |
| **UIT-70** | Compose semantics/testTag selectors | Tìm đúng duy nhất node, không dựa tọa độ | Android UI |
| **UIT-71** | Espresso Views login form | Interaction/navigation đúng trong Activity | Android instrumented |
| **UIT-72** | XCUITest Login A fixture | Tìm accessibility IDs, vào Home đúng | iOS UI |
| **UIT-73** | XCUITest 503/validation | Giữ input và error, không Home/Detail giả | iOS UI |
| **UIT-74** | Android OS deep link và iOS Universal Link | Route được OS chuyển vào đúng app/entry point | Device link config |
| **UIT-75** | Auth adapter HTTP 401/429/503 | Typed result/error mapping đúng, không ảo tưởng fake | Contract |
| **UIT-76** | Backend authorization A/B cho REP-204 | B bị deny ở API, kể cả sửa URL | Backend security |
| **UIT-77** | Test-only auth bypass trong release build | Không tồn tại bypass; scan/config check | Release security |
| **UIT-78** | 20 lần chạy suite/parallel CI | Không phụ thuộc shared login/keychain/cache/sleep | CI stability |
| **UIT-79** | Unit fake PASS nhưng OS deep-link/device chưa chạy | Report DEVICE BLOCKED/NOT_RUN, không claim PASS | QA |
| **UIT-80** | Thực hành login + deep link REP-204 + form 503 + A→B (nhánh riêng) | Mỗi nhánh đúng contract, evidence tách tầng | E2E plan |

### 13.6. Cách ưu tiên kiểm thử

Nếu chưa đủ thiết bị/CI để chạy toàn ma trận, ưu tiên **quyền riêng tư và mất dữ liệu**: `UIT-10…16`, `UIT-30…32`, `UIT-47…58`, `UIT-63…64`, `UIT-76…77`. Sau đó kiểm boundaries form `UIT-17…29`, giao diện accessibility `UIT-65…69` và tích hợp OS `UIT-70…75`. Cần bổ sung test cho những màn hình có rủi ro riêng (thanh toán, camera, permissions, background work).

**Đừng đánh dấu toàn bộ 80 ca PASS chỉ vì chạy một lần login happy path.** Test notes phải có evidence và tầng, có thể có nhiều status cho cùng case: ví dụ `UIT-74` UI route-parser PASS nhưng iOS Universal Links device BLOCKED.

## 14. Biên bản kết quả và dữ liệu kiểm thử

### 14.1. Mẫu report unit/component

```text
Case ID: UIT-__
Build / git revision: [actual]
Platform: KOTLIN_UNIT | ANDROID_COMPOSE | SWIFT_UNIT | IOS_UI
Environment: fake auth/local test DB (no production account)
Fixture: test-A / REP-204 / title="Kiểm tra trạm bơm số 2"
Initial auth state: ANONYMOUS or AUTHENTICATED
Initial route: WELCOME / HOME / LOGIN / REPORT_DETAIL
Action: [user step in exact sequence]
Scripted response: [SUCCESS / INVALID / 503 / HELD]
Expected route and visible state: [...]
Observed route and visible state: [...]
Request count / operation ID (if relevant): [...]
Accessibility label/error/keyboard: [...]
Result: PASS | FAIL | BLOCKED | N/A
Evidence: sanitized view tree, assertion output, test logs
Limitations: fake backend / no real OS link verification
```

### 14.2. Mẫu report Android instrumented

```text
Case: UIT-16 / UIT-54 / UIT-70 / UIT-74
App build and target SDK: [actual]
Android API / device OEM / screen / locale: [actual]
Compose/Navigation/Espresso versions: [actual]
Network/auth fixture: [actual]
Start destination: [actual]
Keyboard/IME initially: [open/closed]
Action: system Back / rotate / open link / submit form
Observed UI: [nodes/semantics, screenshot if safe]
Observed navigation stack and owner: [sanitized]
Server/auth outcome if integration: [actual]
Result: PASS | FAIL | BLOCKED | N/A
Limitations: [emulator vs device, test-only fixture]
```

### 14.3. Mẫu report iOS XCUITest

```text
Case: UIT-72 / UIT-73 / UIT-74
iPhone/iPad model, iOS, app build: [actual]
Test target: AppUITests
Launch args / fake fixture: [test-only, sanitized]
Initial screen/account: [actual]
Actions: [tap/text input/keyboard/back/Universal Link]
Wait condition and timeout: [actual]
Observed accessibility elements: [IDs, no secrets]
Observed route and error text: [actual]
Device Universal Link validated?: YES / NO / NOT_RUN
Result: PASS | FAIL | BLOCKED | N/A
Limitations: [simulator/real device/OS constraints]
```

### 14.4. Không nhầm “thấy màn hình” với “hệ thống đã ghi dữ liệu”

Nếu XCUITest nhìn thấy “Đã lưu” nhưng backend không có report, đó là lỗi logic/contract. Khi test fake, text “Đã lưu” chỉ chứng minh UI phản ứng với fake success. Để xác minh một mutation thật, dùng backend test ledger/DB hoặc API receipt trong môi trường kiểm soát. Với offline save, cần local DB snapshot/outbox. **Mỗi tầng cung cấp một phần bằng chứng**, không bịa claim vượt tầng.

## 15. Bài thực hành tích hợp: đăng nhập từ deep link và tạo báo cáo

### 15.1. Đề bài

Người dùng chưa đăng nhập mở link `worklog.test://reports/REP-204`. Ứng dụng phải đưa tới Login, cho user A đăng nhập bằng tài khoản giả `user-a@example.test`, kiểm quyền rồi mở Detail đúng report. Từ Detail, A chọn **Tạo bản ghi tiếp theo** để mở form, nhập:

```text
Title:       Kiểm tra trạm bơm số 2
Description: Đã kiểm tra áp suất đầu vào
Account:     test-A
Report ref:  REP-204
```

Đây là **bộ dữ liệu minh họa**, không phải PRACTICE_CONTEXT được cung cấp. Giả định title hợp lệ, user A có quyền REP-204, user B không có quyền. Chọn **một nhánh thực thi cho mỗi lượt test**; một lượt riêng được cấu hình lỗi form HTTP 503, lượt khác cấu hình login success/submit 201.

Mục tiêu: thiết kế và viết test chứng minh **navigation, form validation, auth state và owner isolation**, không chỉ một screenshot happy path.

### 15.2. Bắt đầu bằng hợp đồng

Đối với nhánh A thành công:

```text
Given:
  active session = ANONYMOUS
  incoming intent = ReportDetail(REP-204)
  fake auth: A credentials -> Authenticated(A, generation=17)
  fake authorization: A can view REP-204
  fake report detail: REP-204 exists

When:
  open deep link
Then:
  login visible, private detail NOT visible
  pending route REP-204 stored as typed intent

When:
  type A credentials, tap Login
Then:
  loading, no duplicate login mutation
  authenticated A, pending route reauthorized
  Detail REP-204 visible, pending route consumed

When:
  choose Create Report, enter valid title/description
Then:
  form fields show correct Unicode input
  Save enabled, no errors
  submit with one operation intent

When:
  fake returns valid receipt and local commit completes
Then:
  success UI/destination shown exactly once
  Back route follows product-defined stack
```

### 15.3. Bộ kết quả theo từng bước

| Bước | Điều cần assert | Evidence |
|---|---|---|
| Deep link khi anonymous | Login exists, Detail absent, pending route typed | UI + route guard |
| Enter email/password | Fields có giá trị hợp lệ; secure password entry | UI semantics |
| Tap Login khi gate đóng | Loading, submit disabled/single-flight | UI + fake call count |
| Release Authenticated A | Session generation 17, Detail REP-204 | Auth fake + UI |
| Press Back | Home/entry point theo contract, không về Login cũ | Navigation test |
| Open/create report | Đúng form, fields accessible | UI |
| Title/description input | Unicode text giữ nguyên, validator valid | Unit + UI |
| Save request held | Loading, không gửi trùng | UI + fake network |
| Release accepted receipt | Local/remote success theo từng tầng | UI + DB/adapter |
| Logout | Không còn route private; Back không mở lại | UI/security |

### 15.4. Nhánh độc lập A — form thiếu tiêu đề

```text
Given: authenticated A, Create Report form open.
Input: title="   ", description="Đã kiểm tra áp suất đầu vào"
When: tap Save
Expected:
  title REQUIRED error visible
  API request count = 0
  no success destination
  text remains editable
```

Nếu UI có disabled Save trước khi invalid input được submit, test phải kiểm **disabled state và error semantics** theo UX đã định; đừng dùng một fixture vừa “nút disabled” vừa assert click thực sự gửi validation remote.

### 15.5. Nhánh độc lập B — HTTP 503 khi submit

```text
Given: authenticated A, form valid.
When: tap Save, fake holds request.
Then: loading shown, duplicate click ignored.
When: fake returns HTTP 503.
Then:
  no success navigation
  all input preserved
  error visible and accessible
  retry allowed according policy
  no "synced to server" claim
```

Nếu app có offline-first local Save, expected phải phân biệt “đã lưu local” với “upload chưa xong”, không buộc xóa local draft. Nếu app **chỉ** cho submit online, thông báo cần trung thực là chưa gửi thành công.

### 15.6. Nhánh độc lập C — đăng nhập B sau deep link của A

```text
Initial: anonymous, pending report REP-204.
Fake login: user-b@example.test -> Authenticated(B, gen=18).
Fake authorization: B cannot view REP-204.
Expected:
  B login succeeds, but report access denied.
  No A report text rendered/cached in B UI.
  Pending route is cleared/quarantined per policy.
  Back cannot reveal A detail.
```

UI fake authorization chỉ kiểm cách hiển thị. Cần server integration test rằng **B gửi GET /reports/REP-204 trực tiếp cũng bị deny**.

### 15.7. Nhánh độc lập D — A logout khi login/report request đang chờ

Một test concurrency tất định:

```text
T0 fake network holds response for A, generation=17.
T1 UI logs A out.
T2 B logs in, generation=18.
T3 fake network releases A response success.
Expected:
  active UI remains B.
  no A data/private route appears.
  no A token reused under B.
  A request result ignored or committed only to valid A partition.
```

Không chờ bằng `Thread.sleep(100)` rồi hy vọng thứ tự xảy ra; dùng controlled gate và xác nhận rõ checkpoint của từng bước.

### 15.8. Nhánh độc lập E — session hết hạn giữa form

```text
Given: A editing valid form, title/description present.
When: server returns AUTH_REQUIRED for Save.
Then:
  session transitions appropriately to re-authentication.
  no false Save success.
  draft retained under A scope when policy allows.
When: A logs back in:
  original safe form/pending operation restored if allowed.
```

Không giữ mật khẩu cũ trong screenshot/DB chỉ để phục hồi. Không dùng session B mới để submit A draft nếu không có owner/user action phù hợp.

### 15.9. Nhánh độc lập F — rotation/process death

**Rotation:** nhập title/mô tả rồi rotate Android Activity, hoặc recreate SwiftUI view; form state giữ theo contract, không tự submit lại. **Process death:** khi local draft đã commit, khởi động app trở lại và kiểm draft còn, route chỉ restore khi session hợp lệ; với draft chưa commit, expected do product policy quyết định.

Một fake test reset ViewModel không chứng minh file-backed DB tồn tại qua OS kill. Cần test persistence/ActivityScenario/device khác cho claim đó.

### 15.10. Bài tập bổ sung cho OTP

Trong một lượt riêng, auth của A trả `MFA_REQUIRED(C-204)`. Test:

1. Login form biến thành OTP form, không vào Home.
2. Nhập giả `12345` → length error theo policy 6 digits.
3. Nhập `123456` và fake verifies → Authenticated A, tiếp tục pending REP-204.
4. Resend bị khóa 30 giây theo fake/server time policy.
5. Thử sai hoặc hết challenge → không điều hướng private.
6. Logout/B login giữa OTP → challenge C-204 bị fence, không cấp session A.

Thời điểm 30 giây là **giả định minh họa**, không là yêu cầu mặc định của nhà cung cấp OTP hay hệ điều hành. Server phải kiểm expiry/rate limit độc lập.

### 15.11. Tiêu chí nghiệm thu thực hành

| Điều kiện | Đạt khi |
|---|---|
| Điều hướng | Đúng destination, Back/up, deep link pending/consume một lần |
| Form | Validation ranh giới, Unicode, IME, errors, input retention |
| Login | Single-flight, auth states/MFA/error, không false success |
| Authorization | B không xem report A ở UI **và** backend |
| Session | Logout/expiry/re-login không hồi sinh stack private |
| Async | Response cũ/cancel không commit vào phiên mới |
| Offline | Draft/outbox giữ theo policy, không báo đã server sync giả |
| Accessibility | Labels/error/keyboard/CTA truy cập được |
| Evidence | Unit/UI/adapter/backend/device ghi riêng, không đánh PASS bừa |

**Tự đối chiếu:** lời giải hoàn chỉnh không chỉ có 1 test đi tới Home. Nó phải gồm tests cho **lối vào/ra**, validation input, network error, auth/authorization, session fencing và state restoration; đồng thời chứng minh các kịch bản bằng đúng tầng.

## 16. Chẩn đoán UI test thất bại và giảm flaky tests

### 16.1. Triệu chứng: test đăng nhập đôi khi không thấy Home

| Nguyên nhân có thể | Bằng chứng | Cách xử lý |
|---|---|---|
| Fake auth chưa được inject thật | Request trỏ production/staging ngoài ý muốn | Kiểm test composition root/build variant |
| UI chờ async không được đồng bộ | Test tìm Home trước callback | Chờ observable state/semantics, controllable gate |
| Test account còn session từ lần trước | Login bị skip/route khác | Per-test reset sandbox session |
| Hai login requests về ngược thứ tự | Session generation bị overwrite | Single-flight + generation fencing |
| Field chưa nhập vì IME/focus | Accessibility tree/keyboard state | Query đúng field, wait/hittable/focus |
| Backend test 429/rate-limit | Network trace, response code | Fixture isolated/staged, không đổi test thành production |
| Nav graph cấu hình wrong start | Current route/back stack trace | Graph integration test |

Không khắc phục mặc định bằng `Thread.sleep(5000)`. Nếu có race, test phải điều khiển thứ tự và assert đúng state. Nếu backend có thật và quá tải, kết quả là integration failure cần theo dõi riêng; không xóa assertion.

### 16.2. Triệu chứng: test Back quay sai màn hình

- Kiểm trước đó **keyboard đang mở** hay không; system Back có thể dismiss IME.
- Kiểm nút app-bar Up có dùng cùng semantics với system Back theo UX không.
- Kiểm navigation graph có push duplicate Detail vì double taps.
- Kiểm login route có được pop khỏi private stack khi auth success/logout không.
- Kiểm Activity recreation/SavedStateHandle hoặc SwiftUI NavigationPath có restore stale route từ session A không.
- Kiểm test đang gọi `nav.popBackStack()` trực tiếp hay thật sự gửi OS Back.
- Kiểm link được mở từ Home hay external cold-start; stack expected khác có thể đúng.

### 16.3. Triệu chứng: keyboard che nút Lưu

Không chuyển sang tap theo tọa độ cố định: điều đó càng flaky trên thiết bị nhỏ, font lớn và locale khác. Kiểm IME insets, scroll container, safe-area/keyboard avoidance, focus order và button hittability. Test trên Android/iOS nhiều kích thước, keyboard layout và Dynamic Type/font scale. Nếu UI vẫn không tap được, đây là lỗi UX thực, không phải “test bị chậm”.

### 16.4. Triệu chứng: mật khẩu xuất hiện trong screenshot test

Kiểm field có thực sự dùng `PasswordVisualTransformation`/`SecureField` không. Khi user bật Show Password (nếu có), test artifacts phải được quản lý nghiêm; không chứa mật khẩu thật. Đối với screenshot regression, chọn fixtures giả; không đẩy ảnh production credentials lên CI artifact server. Cả contentDescription/accessibility tree và crash logs cũng cần kiểm không rò secret.

### 16.5. Triệu chứng: CI PASS trên simulator nhưng FAIL trên máy thật

Khác biệt có thể từ IME/keyboard, OEM layout, animation, hardware key, font scale, OS background handling, Associated Domains/Universal Links, biometric APIs, network restrictions. Giữ report theo từng **platform, OS, device, locale, app build, input fixture**. Không biến một thiết bị fail thành “N/A” tùy tiện; nếu phạm vi hỗ trợ bao gồm thiết bị đó, cần điều tra/điều chỉnh app hoặc test.

### 16.6. Triệu chứng: UI báo Save success sau HTTP 503

Kiểm state reducer có chuyển Submitting→Success dựa callback “request finished” thay vì **confirmed result + local commit** không. Kiểm URLSession adapter có xử lý HTTP 5xx (nó không throw chỉ vì status 503), Retrofit adapter có parse typed errors và UI event chỉ emit một lần. Khi dùng offline local Save, phải phân biệt label local persisted/remote synced.

### 16.7. Triệu chứng: account B thấy nội dung A sau login

Đây là vấn đề bảo mật có thể nghiêm trọng. Kiểm:

1. UI state store có reset khi session generation đổi.
2. Navigation path/back stack có chứa route hoặc content A.
3. Requests A còn đang chạy có được fence lúc commit.
4. Local DB/Room/Core Data queries dùng owner scope.
5. HTTP auth headers/Backend API có kiểm tenant và permission cho REP-204.
6. Image loaders/cache keys có partition theo account nếu chứa ảnh private.
7. Logout có cleanup/retention đúng policy mà không xóa nhầm draft khác.

Một UI test “không thấy A text” chưa đủ nếu backend vẫn trả dữ liệu A khi B gọi trực tiếp API. Chạy cả server authorization tests.

### 16.8. Khi nào dùng screenshot/golden tests?

Screenshot regression hữu ích để bắt layout bị che/cắt, Dark Mode, font scale và locale, nhưng có thể flake vì font rendering, OS version, animation và độ phân giải. Giữ **golden baseline theo cấu hình rõ**; kiểm behavior/semantics bằng assertions thay vì chỉ so pixel. Đặc biệt accessibility cần TalkBack/VoiceOver semantics và thao tác thật, không thể kết luận từ một ảnh.

## 17. Ghi chú cho dự án đa nền tảng

Một ứng dụng Flutter, React Native, Kotlin Multiplatform hoặc framework khác có thể chia sẻ phần **validation/auth state/navigation policy**, nhưng **UI automation của từng hệ sinh thái vẫn cần xem xét khả năng tích hợp OS native**. Quyết định kiến trúc:

| Khía cạnh | Native Android/iOS | Giải pháp đa nền tảng |
|---|---|---|
| Form/business policy | Kotlin/Swift unit tests | Có thể test shared logic bằng framework tương ứng |
| Navigation engine | NavHost/NavigationStack/UIKit | Navigator/router của framework; phải test back stack thực |
| Platform keyboard | Compose/View + Android IME, SwiftUI/UIKit + iOS keyboard | Vẫn chịu IME/keyboard Android và iOS thật |
| Login provider | Android Credential Manager/Browser, Apple/ASWebAuthenticationSession | Plugin native bridge phải có integration tests |
| Deep links | Android App Links, iOS Universal Links | Dù wrapper share code, OS configuration vẫn riêng |
| Accessibility | Compose semantics / UIKit-SwiftUI accessibility | Cần inspect platform accessibility tree |
| CI device matrix | Android/iOS instrumented/XCUITest | Không bỏ device matrix vì test shared code PASS |

Chọn đa nền tảng có thể giảm test code lặp ở domain logic, nhưng **không loại bỏ** các tests về Back gesture, keyboard, autofill, system login, deep-link routing, background lifecycle và khác biệt OS. Với đội phát triển, điều quan trọng là xác định tầng nào chia sẻ được và ai chịu trách nhiệm nghiệm thu trên thiết bị thật.

## 18. Checklist trước khi release

### 18.1. Navigation

- [ ] Có contract cho Welcome/Login/Home/Detail/Edit và deep-link pending intent.
- [ ] Start destination đúng cả anonymous, checking-session và authenticated.
- [ ] Back/up được kiểm theo entry point, không nhân destination khi double tap.
- [ ] Sau login, Back không mở lại Login cũ chứa credentials.
- [ ] Sau logout, private back stack đã bị clear/fence.
- [ ] Deep link invalid/duplicate được reject/consume an toàn, không crash.
- [ ] Deep link sau login bắt buộc re-check authorization đúng report/account.
- [ ] Android system Back/predictive back và iOS back/swipe path có test theo platform.
- [ ] Rotation/cold-start/warm-start restore không mở private route của owner cũ.
- [ ] Tab/nested graph/scroll/cursor state có expected restoration cụ thể.

### 18.2. Form và IME

- [ ] Required/trim/min/max được test đúng policy cùng backend.
- [ ] Unicode tiếng Việt, combining marks, emoji ZWJ, pasted long text có tests.
- [ ] Form error hiển thị đúng field và không xóa nội dung sau 400/503.
- [ ] Nút Save chỉ submit khi dữ liệu hợp lệ; loading/single-flight ngăn double-submit.
- [ ] IME Next/Done, external keyboard, multiline và focus order phù hợp.
- [ ] Keyboard không che CTA/errors trên màn hình nhỏ, landscape, font lớn.
- [ ] Secure password entry/autofill không rò raw secrets vào semantics/logs.
- [ ] Back với form dirty có discard/save-draft policy rõ, không tự mất dữ liệu.
- [ ] Offline save phân biệt “Đã lưu trên thiết bị” với server ACK.
- [ ] Submit success chỉ sau receipt/commit hợp lệ, không sau request-start.

### 18.3. Login và session

- [ ] Invalid email/password không bị gửi đi tùy tiện.
- [ ] Invalid credentials/503/429/MFA/session expired được map thành state khác nhau.
- [ ] Loading/error/OTP có semantics và cách thoát phù hợp.
- [ ] Double-submit login và callback out-of-order có guards.
- [ ] Rate limit/OTP cooldown/test clock được kiểm mà không sleep thật.
- [ ] Auth success cần verify response; UI test fake không được nhận là backend security PASS.
- [ ] Session generation và owner được kiểm tại commit, kể cả A→B race.
- [ ] Logout ngừng truy cập private route, xử lý pending drafts/jobs theo policy.
- [ ] Browser/SSO/OAuth callback từ session cũ không áp cho session mới.
- [ ] Token/Keychain/Keystore/credential manager có integration security tests phù hợp.

### 18.4. Android/iOS test automation

- [ ] Compose/Espresso selectors ổn định; không phụ thuộc tọa độ/index giòn.
- [ ] Semantics testTag không thay accessibility label/role.
- [ ] Compose `createAndroidComposeRule`/Navigation test controller gắn graph đúng scope.
- [ ] Espresso/Compose tests đồng bộ async bằng idling/observable condition.
- [ ] SwiftUI/UIKit gắn `accessibilityIdentifier` cho phần tử cần nhận diện.
- [ ] XCUITest có launch fixtures được inject, không gọi production auth.
- [ ] iOS keyboard/back/sheet/NavigationStack có device test khi cần.
- [ ] Android Activity recreation/process death và iOS view/background được phân biệt.
- [ ] OS App Links/Universal Links kiểm riêng, không chỉ test fake launch arguments.
- [ ] Tests được chạy trên cấu hình screen/locale/font scale/OS đã cam kết hỗ trợ.

### 18.5. CI, privacy và bằng chứng

- [ ] Mỗi test setup/teardown auth, cache, token fixture, pending intent và clock độc lập.
- [ ] Không dùng real sleep/Internet trong unit/component tests.
- [ ] Test race dùng controlled gates và có timeout/cleanup.
- [ ] Không có test bypass auth xuất hiện trong production build.
- [ ] Không dùng password/token/OTP production trong test bundles/artifacts/screenshots.
- [ ] Backend access control riêng chứng minh user B bị deny REP-204.
- [ ] Test reporter ghi OS/app build, expected/actual, tầng và limitations.
- [ ] Có evidence hoặc BLOCKED/N/A rõ cho `UIT-01…UIT-80`.
- [ ] Test flaky được phân tích nguyên nhân, không chỉ tăng sleep hoặc tắt test.
- [ ] Regression login/form/navigation trọng yếu được gate trước release phù hợp rủi ro.

## 19. Câu hỏi tự kiểm tra

1. Vì sao một unit test của ViewModel PASS vẫn có thể bỏ sót lỗi Back stack?
2. Hợp đồng navigation cần định nghĩa những gì ngoài tên route?
3. Android system Back và app-bar Up khác nhau thế nào?
4. Vì sao Back khi keyboard đang mở có thể có kết quả khác Back khi keyboard đóng?
5. Deep link đến report private phải kiểm authentication và authorization ở những đâu?
6. Tại sao pending deep-link destination nên là typed intent thay vì một URL tùy ý?
7. User B đăng nhập thành công có được tự động xem `REP-204` thuộc A không?
8. Vì sao không nên lưu token/PII hoặc toàn mutable report object trong navigation path?
9. Một duplicate deep-link callback có thể tạo lỗi stack nào?
10. Vì sao cần test cả cold-start và warm-start deep-link?
11. Khi nào test route guard thuần là đủ, khi nào cần NavHost/NavigationStack UI test?
12. `testTag`/`accessibilityIdentifier` khác accessibility label/content description như thế nào?
13. Một UI test dựa vào tọa độ cố định dễ thất bại trên loại màn hình nào?
14. Với fixture tiêu đề tối đa 80 graphemes, tại sao 80 hợp lệ còn 81 không?
15. Kotlin `String.length` và Swift `String.count` có cùng nghĩa với Unicode không?
16. Vì sao cần test tiếng Việt dấu tổ hợp và emoji ZWJ riêng?
17. Khi title chỉ chứa dấu cách, form có được submit không?
18. IME Next/Done và multiline description ảnh hưởng gì đến form submit?
19. Tại sao HTTP 503 không được làm mất text người dùng vừa nhập?
20. Trường hợp nào UI có thể hiện “Đã lưu trên thiết bị” nhưng chưa thể hiện “Đã đồng bộ”?
21. Double tap Login khi network response bị giữ nên tạo mấy login attempts theo chính sách single-flight?
22. Những auth states nào cần phân biệt ngoài success/failure?
23. MFA_REQUIRED có đồng nghĩa user đã được cấp quyền vào Home private không?
24. OTP countdown cần test clock như thế nào để tránh `sleep(30)` thật?
25. Vì sao login callback của phiên A đến sau khi B đăng nhập phải bị bỏ qua?
26. Test fake auth thành công chứng minh được phần nào, và không chứng minh được OAuth/server security gì?
27. 401 do token expired khác 403 do không có quyền với report như thế nào?
28. Sau logout, Back có được render lại nội dung Detail private không?
29. Vì sao rotation PASS không chứng minh process-death recovery PASS?
30. Một POST đã commit server trước khi app bị kill cần idempotency như thế nào?
31. Compose test rule có tự đồng bộ với mọi OkHttp/Dispatchers.IO callback không?
32. Controlled fake network gate hữu ích hơn `Thread.sleep(100)` ra sao?
33. XCUITest `waitForExistence` giải quyết loại chờ nào, và vì sao element exists chưa chắc hittable?
34. Một screenshot golden có đủ chứng minh accessibility TalkBack/VoiceOver không?
35. Vì sao test launchArgument auth fixture phải được loại khỏi production release binary?
36. Nếu Android App Links/iOS Universal Links chạy qua launch-arg fake, đã đủ chứng minh OS routing chưa?
37. Một test UI không hiện report A ở B có đủ chứng minh backend đã chặn API B không?
38. Vì sao test fixtures nên dùng tài khoản `example.test` thay vì tài khoản người dùng thật?
39. Khi dùng Flutter/React Native hay đa nền tảng, những UI/OS tests nào vẫn phải chạy trên Android và iOS?
40. Báo cáo kết quả kiểm thử cần ghi gì để không đánh đồng unit fake PASS với thiết bị/auth backend PASS?

## 20. Tóm tắt kiến thức và hướng thực hành

**Kiểm thử điều hướng** phải xác minh người dùng đi đến đúng màn hình, được quay lại đúng nơi, không bị redirect trùng, và một deep link private chỉ được mở sau khi login **và** có quyền. **Kiểm thử biểu mẫu** phải bảo vệ input qua các tình huống Unicode, bàn phím, lỗi field, double-submit, network timeout và thay đổi vòng đời; một label “Đã lưu” phải nói đúng local persistence hoặc server ACK. **Kiểm thử đăng nhập** cần state machine rõ cho anonymous/submitting/MFA/authenticated/expired/logout, chủ động tạo lỗi 401/429/503 và chặn response của tài khoản cũ.

Trên **Android**, sử dụng Compose semantics/test rules và Espresso/Activity/Navigation instrumented tests đúng phạm vi. Trên **iOS**, dùng Swift unit tests cho policy, XCUITest với accessibility identifiers cho hành vi giao diện, và integration tests cho URLSession/Keychain/OS link routing. Trong cả hai hệ sinh thái, **fake dependencies tạo sự tất định**, nhưng không thay các bài kiểm backend authorization, persistence, deep-link của hệ điều hành và thiết bị thật.

Với fixture **`REP-204`**, một kết quả đạt không đơn thuần là “Login A → Home” mà là: deep link chưa login không lộ Detail; login A và xác minh quyền mới mở đúng đích; form có validation/IME phù hợp; HTTP 503 không xóa input hoặc báo success giả; login B không xem dữ liệu A; Back/logout và process restoration không hồi sinh màn hình riêng tư. **UI testing đáng tin là kiểm đúng hành vi ở đúng tầng, với dữ liệu và trạng thái có thể điều khiển, bằng chứng minh bạch và không đánh đổi an toàn của người dùng để làm test PASS.**











