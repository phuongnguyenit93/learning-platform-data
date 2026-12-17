# Kiểm thử deep link, back navigation và khôi phục tác vụ

## 1. Bối cảnh và mục tiêu học tập

Một ứng dụng Android có thể được mở qua launcher, trình duyệt, email, thông báo đẩy hoặc một mã QR. Tại lúc nhận URL, app có thể chưa chạy, đang nằm ở nền, đang ở màn hình khác hoặc vừa được hệ điều hành phục hồi sau khi tiến trình bị kết thúc. Sau khi xem nội dung, người dùng cần Back về đúng nơi; nếu đang gửi dữ liệu offline, ứng dụng không được mất hoặc gửi trùng thao tác chỉ vì màn hình được tạo lại.

Trong chương **Vòng đời Android** của module **MOBILE_APPLICATION_DEVELOPMENT**, bài này kết hợp **SDK gốc, lifecycle, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và kiểm thử phát hành**. Trọng tâm là Kotlin và Android Jetpack; với ứng dụng song song iOS hay giải pháp đa nền tảng, logic nghiệp vụ có thể dùng chung nhưng cơ chế App Links, task/back stack và background của mỗi hệ điều hành cần được kiểm chứng riêng.

Sau bài học, người học có thể:

- Kiểm tra **deep link, Android App Links**, trạng thái xác minh website và tính an toàn của dữ liệu Intent.
- Phân tích **cold start, warm start, onCreate, onNewIntent, process death** và tránh điều hướng hai lần.
- Thiết kế và test **Back**, **toolbar Up**, predictive gesture, dialog và nhiều dạng navigation history.
- Phân biệt dữ liệu giữ trong **ViewModel, SavedStateHandle, Room, file riêng và WorkManager**.
- Lập ma trận kiểm thử có thể lặp lại trên thiết bị thật, bao gồm mất mạng, khôi phục và retry idempotent.

## 2. Mô hình Activity, task, back stack và process

| Khái niệm | Vai trò | Điều dễ nhầm |
| --- | --- | --- |
| **Activity** | Điểm vào giao diện được Android quản lý qua callback vòng đời | Activity bị tạo lại không có nghĩa có thao tác nghiệp vụ mới |
| **Task** | Tập Activity người dùng thấy như một công việc trong hệ thống | Khác với danh sách destination trong NavController |
| **Activity back stack** | Lịch sử các Activity trong task | Back có thể quay về trình duyệt/task khác |
| **Navigation back stack** | Lịch sử destination Compose/Fragment của NavController | Một Activity có thể chứa Home → Orders → Detail |
| **Process** | Tiến trình, ViewModel, coroutine, object trong RAM | Có thể bị OS kết thúc mà không có callback dọn dẹp hoàn chỉnh |
| **Repository/database** | Dữ liệu có thể đọc lại theo ID/tài khoản | Nguồn sự thật sau restart và process death |
| **WorkManager** | Đề nghị công việc nền có thể hoãn theo điều kiện | Không bảo đảm gửi ngay hoặc gửi thành công |

Giả sử app dùng một Activity chứa `Home → Orders → Detail(42)`. Khi mở Detail từ Orders, Back thường trở về Orders. Nhưng nếu người dùng mở thẳng Detail từ trình duyệt, Activity stack và Navigation stack có thể được khởi tạo khác. Đây là lý do **Back của hệ thống** và **Up trong toolbar** cần được test riêng.

~~~mermaid
flowchart TD
    SRC["Launcher / Browser / Notification"] --> IN["Intent"]
    IN --> ROUTER["DeepLinkParser và RoutePolicy"]
    ROUTER --> NAV["Activity / NavController"]
    NAV --> UI["Chi tiết đơn hàng"]
    UI --> REPO["Repository"]
    REPO --> UI
    REPO --> OUT["Outbox / WorkManager"]
    OUT --> API["Backend"]
    API --> REPO
    OS["Process bị OS kết thúc"] --> NEW["Activity tạo lại"]
    NEW --> REPO
    NEW --> SAVED["Saved state nếu còn"]
~~~

**Đừng coi ID từ URL là bằng chứng quyền xem đơn.** URL chỉ chọn đối tượng cần tìm; repository/backend phải kiểm tra session, owner và quyền, kể cả khi dữ liệu đã có trong cache offline.

## 3. Deep link, web link và verified Android App Links

### 3.1. Ba kiểu liên kết

- **Custom scheme** như `delivery://orders/42` mở ứng dụng có intent filter tương ứng, nhưng không có cơ chế sở hữu domain web; app khác có thể đăng ký cùng scheme.
- **Web deep link** như `https://mobile.example.com/orders/42` có thể được trình duyệt hoặc ứng dụng xử lý theo resolver/lựa chọn người dùng.
- **Verified Android App Links** là HTTP(S) link được xác minh thông qua **Digital Asset Links**. Intent filter chỉ tuyên bố app muốn nhận link; việc domain được Android xác nhận cần cấu hình web đúng.

Website thường cung cấp metadata ở `https://mobile.example.com/.well-known/assetlinks.json`, liên kết domain với package name và **SHA-256 signing certificate fingerprint**. Bản debug/staging/production có thể dùng package và chứng chỉ khác nhau; kiểm thử phải ghi lại bản nào đã cài và domain nào đã verified.

### 3.2. Intent filter ví dụ

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="mobile.example.com"
            android:pathPrefix="/orders/" />
    </intent-filter>
</activity>
~~~

Đây chỉ là mẫu; App Links có hoạt động hay không còn cần website association, signing và xác minh trên thiết bị. `android:exported="true"` cho nguồn ngoài gọi Activity nhưng cũng tạo điểm nhận dữ liệu chưa tin cậy. `pathPrefix` có thể khớp đường dẫn rộng hơn yêu cầu; phải có parser kiểm tra lại.

### 3.3. ADB: implicit khác explicit

~~~bash
# Không ép package: kiểm tra resolver, browser và App Links thực tế.
adb shell am start -W \
  -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://mobile.example.com/orders/42"

# Ép package để thử handler, KHÔNG chứng minh verified link.
adb shell am start -W \
  -a android.intent.action.VIEW \
  -d "https://mobile.example.com/orders/42" \
  -p com.example.delivery

# Xem trạng thái domain verification trên API level hỗ trợ.
adb shell pm get-app-links com.example.delivery
~~~

Không suy luận rằng một URL mở app khi **ép package** nghĩa là sẽ được chọn khi người dùng nhấn link thật. Hành vi mặc định và lệnh quản lý verification có thể khác theo phiên bản Android; ghi rõ OS, package, chứng chỉ và trạng thái cài đặt app. Đừng dùng trạng thái xác minh bị ép trong test làm bằng chứng production đã cấu hình đúng.

## 4. Validate URI và quyền trước khi điều hướng

URL do trình duyệt/email/app khác phát là **input không đáng tin**. Một bộ nhận link cần:

1. Allowlist scheme/host và kiểm tra chính xác các thành phần path.
2. Trích xuất ID có giới hạn, kiểm tra kiểu, độ dài, format; xử lý ID thiếu hoặc rác.
3. Không dùng tham số `isAdmin=true` hoặc `ownerId=...` làm quyền truy cập.
4. Nếu user chưa login, lưu đích an toàn rồi kiểm tra lại sau đăng nhập.
5. Kiểm tra quyền ở repository/backend; nếu không có quyền không được hiển thị cache của account khác.
6. Không để một link tự động phát lệnh **gửi, trả tiền, xác nhận giao** nếu chưa có user event/kiểm tra nghiệp vụ tương ứng.

Kotlin minh họa parser chỉ nhận `/orders/{id}` với ID dương:

~~~kotlin
import android.net.Uri

sealed interface DeepLinkRoute {
    data class Order(val id: Long) : DeepLinkRoute
    data object Unsupported : DeepLinkRoute
}

fun parseDeepLink(uri: Uri?): DeepLinkRoute {
    if (uri == null || uri.scheme != "https" ||
        uri.host != "mobile.example.com"
    ) return DeepLinkRoute.Unsupported

    val parts = uri.pathSegments
    if (parts.size != 2 || parts[0] != "orders") {
        return DeepLinkRoute.Unsupported
    }
    val id = parts[1].toLongOrNull()
        ?: return DeepLinkRoute.Unsupported

    return if (id > 0) DeepLinkRoute.Order(id)
           else DeepLinkRoute.Unsupported
}
~~~

Parser chỉ tạo **đích**, không xác nhận dữ liệu tồn tại hoặc tài khoản có quyền. Tránh ghi toàn bộ URL vào log khi query chứa dữ liệu cá nhân/token. Phần so khớp host trong ví dụ là quy tắc của một domain giả định; dự án cần dùng domain thật thuộc allowlist đã được kiểm soát.

| Trạng thái sau khi mở link | Phản hồi UI hợp lý |
| --- | --- |
| Đã login, được quyền | Tải đúng đơn và xử lý loading/success/error |
| Chưa login | Hiển thị login; giữ đích an toàn và đi tới đúng một lần |
| Không có quyền | Không tiết lộ nội dung, báo không thể truy cập |
| Đơn không tồn tại | Không tìm thấy, có đường về danh sách |
| Sai host/path/ID | Không điều hướng vào dữ liệu nhạy cảm |
| Offline và cache hợp lệ | Hiển thị dữ liệu cũ kèm nhãn chưa cập nhật |
| Offline và không có cache | Lỗi tải, cho người dùng thử lại |

## 5. Cold start, warm start và Intent bị xử lý lặp

| Tình huống | Có thể xảy ra | Điều cần test |
| --- | --- | --- |
| **Cold start** | App/process chưa chạy, Activity được tạo và `onCreate` nhận Intent | Tạo graph, chọn route đúng |
| **Warm start** | App đã mở, Android có thể gọi `onNewIntent` hoặc tạo Activity khác | Chỉ xử lý link mới một lần, không duplicate |
| **Config change** | Activity được tạo lại nhưng ViewModel scope có thể giữ | Route/nháp nhỏ còn, không submit lại |
| **Process death** | Toàn bộ RAM mất, Android có thể khôi phục saved state khi phù hợp | Dùng dữ liệu bền vững, không tin cờ loading |
| **Resume từ nền** | Có thể chỉ `onStart/onResume` trên Activity cũ | Không tự phát lại thao tác thay đổi dữ liệu |

`onNewIntent` **không được bảo đảm** chỉ vì ứng dụng có tiến trình đang chạy. Hành vi phụ thuộc launch mode, flags và task. Nếu dùng Activity instance có sẵn, gọi `setIntent(intent)` khi cần phản ánh Intent mới, nhưng thao tác này **chưa gọi NavController.navigate**. Việc điều hướng phải có bộ xử lý thống nhất.

Nếu code vừa gọi `NavController.handleDeepLink(intent)` vừa tự `navigate(...)` với cùng URI, stack có thể bị nhân đôi. Hãy có **một chủ sở hữu routing**, xác định xử lý Intent mới, khôi phục destination cũ và phân biệt dữ liệu bên ngoài với trạng thái đã lưu.

Các flags `NEW_TASK`, `CLEAR_TOP`, `SINGLE_TOP` hoặc launch mode có thể đổi lịch sử task. Không tự thêm `CLEAR_TASK` để sửa Back vì có thể xóa lịch sử người dùng cần giữ; trước khi đổi flags phải lập test cho nguồn mở link và trạng thái task.

### 5.1. Link dẫn tới màn hình cần đăng nhập

Khi link đơn 42 đến trước login, có thể lưu `PendingDestination.Order(42)` trong một state có thời hạn/vòng đời rõ. Sau khi login, **đối chiếu quyền và dữ liệu lại** trước khi mở chi tiết. Không giữ lâu một URL chứa token trong Bundle; khi đổi tài khoản, bỏ pending destination không còn phù hợp.

## 6. System Back và toolbar Up khác nhau thế nào?

**Back** thường đi theo ngữ cảnh trước trong task/back stack; **Up** đi đến trang cha theo hệ thống phân cấp ứng dụng. Trong luồng nội bộ `Home → Orders → Detail`, hai hành vi có thể cùng về Orders. Với deep link mở Detail từ browser, Back có thể về browser trong khi Up về Orders của ứng dụng.

| Tình huống | Back hệ thống | Up trong toolbar |
| --- | --- | --- |
| Mở Detail từ Orders | Về Orders | Về Orders |
| Mở Detail trực tiếp từ trình duyệt | Theo stack/task thực tế | Theo trang cha app |
| Đang có dialog/sheet | Đóng lớp phủ trước | Theo hợp đồng toolbar |
| Bản nháp chưa lưu | Hỏi giữ/bỏ/ở lại | Không tự xóa nháp |
| Có outbox đã commit | Rời màn hình không hủy giao dịch | Về danh sách để xem tiến độ |

`NavController.navigateUp()` và Back/pop back stack có thể khác khi destination được tạo từ link. Quy tắc phải được test ở hai nguồn mở: **từ bên trong app** và **từ bên ngoài**. Khi root destination không còn phần tử phía sau, đừng tạo vòng lặp `Home → Home`.

### 6.1. Chặn Back có điều kiện trong Compose

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable

@Composable
fun UnsavedDraftGuard(
    hasUnsavedChanges: Boolean,
    onAskSaveDiscardOrStay: () -> Unit
) {
    BackHandler(enabled = hasUnsavedChanges) {
        onAskSaveDiscardOrStay()
    }
}
~~~

Chỉ chặn khi có thay đổi chưa lưu; còn lại để Navigation/OS xử lý mặc định. Chặn mọi Back khiến người dùng mắc kẹt. Trên các Android hỗ trợ **predictive back**, cần thử cử chỉ thật và animation với phiên bản Jetpack Navigation của dự án, vì một handler callback đơn giản chưa chứng minh toàn bộ trải nghiệm gesture đúng.

## 7. Kiểm thử deep link ở nhiều tầng

Không đủ nếu parser trả về ID 42; người dùng phải đến **đúng màn hình, đúng dữ liệu, đúng quyền và quay lại đúng nơi**.

| Loại test | Mục đích | Giới hạn |
| --- | --- | --- |
| **Unit test** | Parser URI, điều kiện route, login/permission policy | Không kiểm tra domain verification |
| **Navigation test** | Destination, arguments, Back, Up, lịch sử | Không kiểm tra Intent resolver thật |
| **UI/instrumentation** | Intent khởi chạy Activity, dialog, navigation | Chưa bao phủ toàn bộ OEM/lifecycle |
| **Thiết bị thật** | App Links, predictive gesture, background, OS behavior | Không thay unit tests |

Ví dụ các test parser (dùng instrumentation hoặc môi trường JVM mô phỏng API Android phù hợp):

~~~kotlin
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Test

class DeepLinkParserTest {
    @Test fun acceptsValidOrder() {
        assertEquals(
            DeepLinkRoute.Order(42),
            parseDeepLink(Uri.parse("https://mobile.example.com/orders/42"))
        )
    }

    @Test fun rejectsOtherHost() {
        assertEquals(
            DeepLinkRoute.Unsupported,
            parseDeepLink(Uri.parse("https://bad.example.com/orders/42"))
        )
    }

    @Test fun rejectsInvalidId() {
        assertEquals(
            DeepLinkRoute.Unsupported,
            parseDeepLink(Uri.parse("https://mobile.example.com/orders/abc"))
        )
    }
}
~~~

`android.net.Uri` có thể không có implementation trong local JVM test thuần; dùng Android instrumentation hoặc cấu hình mock/Robolectric thích hợp, hoặc tách parser thuần để không phụ thuộc SDK. Unit test thành công **không chứng minh** App Links verified: phải mở URL bằng Intent implicit trên thiết bị thực.

### 7.1. Chuỗi thao tác nên test

1. Home → Orders → Detail(42) → Back → Orders.
2. Từ browser mở Detail(42) khi app chưa chạy → thử Back và toolbar Up **riêng**.
3. Khi đang ở Detail(21), mở link tới Detail(42) → xem Back stack.
4. Mở cùng link hai lần → không tạo vô hạn destination hoặc lệnh gửi.
5. Chưa login → link → login → chi tiết một lần, không quay về Login đã hoàn tất.
6. Link sai host/ID hoặc đơn không có quyền → không lộ dữ liệu.
7. Đang có sheet/dialog hoặc nháp chưa lưu → Back xử lý lớp phủ/bản nháp trước.

## 8. ViewModel, SavedStateHandle và dữ liệu bền vững

| Loại state | Nơi giữ thường phù hợp | Giới hạn |
| --- | --- | --- |
| Tab, filter, ID hiện tại, ghi chú UI nhỏ | Navigation state, `SavedStateHandle`, `rememberSaveable` | Có điều kiện khôi phục state do OS quản lý |
| State đang quan sát, coroutine UI | ViewModel | Thường sống qua config change, **không qua process death** |
| Biên bản offline, file ảnh chưa gửi | Room/SQLite và app-private files | Persist và quản lý khôi phục |
| Outbox, operation ID, ACK | DB/repository | Tồn tại sau restart, giúp chống trùng |
| Token/account session | Kho bảo mật và auth repository | Xem xét logout, hết hạn, đổi tài khoản |

**SavedStateHandle không phải database**: Bundle có giới hạn kích thước và không bảo đảm tồn tại sau mọi cách app bị kill/gỡ cài đặt. Không đưa ảnh lớn hoặc toàn bộ đơn hàng vào saved state.

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class OrderDetailViewModel(
    private val state: SavedStateHandle
) : ViewModel() {
    val note: StateFlow<String> =
        state.getStateFlow("draftNote", "")

    fun changeNote(value: String) {
        state["draftNote"] = value
    }
}
~~~

Ví dụ giữ ghi chú nhỏ thuộc UI. Nếu cần không mất bản nháp khi OS kill bất kỳ, hãy ghi dữ liệu nghiệp vụ vào repository; không chỉ giữ trong ViewModel hoặc SavedStateHandle. Type của `orderId` phải khớp khai báo Navigation arguments, không mặc định luôn `String`.

## 9. Khôi phục công việc offline bằng outbox và WorkManager

Giả sử nhân viên nhận link đơn 42, ghi biên bản và nhấn Gửi khi mất mạng. Người dùng có thể Back hoặc hệ điều hành kết thúc tiến trình. Quy trình tin cậy:

1. Tạo **operation ID ổn định**, ví dụ `op-17`, cho một thao tác gửi.
2. Lưu biên bản và outbox trong transaction DB; file ảnh cần quy trình staged write và cleanup nếu DB/ghi file thất bại.
3. Chỉ sau local commit, UI báo **“Đã lưu trên thiết bị, chờ đồng bộ”**.
4. Yêu cầu worker gửi khi có mạng; không phụ thuộc Activity còn sống.
5. Worker đọc outbox, gọi backend với idempotency key, ghi ACK/lỗi vào DB.
6. Nếu timeout nhưng server có thể đã xử lý, tra cứu hoặc retry với **cùng op-17**.
7. App mở lại từ link → đọc DB/server, **không gửi lại chỉ vì onCreate chạy**.

~~~mermaid
flowchart TD
    U["Nhấn Gửi"] --> DB["DB: biên bản + outbox op-17"]
    DB --> P["UI: Chờ đồng bộ"]
    DB --> WORK["Đề nghị WorkManager"]
    WORK --> API["Backend + idempotency key"]
    API -->|ACK| CONF["DB: Confirmed"]
    API -->|Timeout/offline| RET["DB: Pending/Retry"]
    RET --> WORK
    CONF --> UI["UI quan sát repository"]
    K["Back / OS kill / mở lại link"] --> UI
~~~

### 9.1. Lập lịch không đồng nghĩa đã đồng bộ

~~~kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun requestOutboxSync(manager: WorkManager) {
    val job = OneTimeWorkRequestBuilder<OutboxWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    manager.enqueueUniqueWork(
        "outbox-sync",
        ExistingWorkPolicy.KEEP,
        job
    )
}
~~~

`OutboxWorker` là lớp nhóm phát triển phải tự triển khai. `KEEP` giảm tạo lịch trùng khi unique work đang tồn tại, nhưng không tự bảo đảm một item mới thêm ngay trước khi worker hoàn tất được gửi; thiết kế phải drain queue và lên lịch lại nếu còn pending. WorkManager có thể bị OS hoãn/dừng theo điều kiện. **Không báo “Đã gửi” từ kết quả enqueue; chỉ dựa vào ACK lưu trong repository.**

Một lệnh Back không được hiểu là “hủy biên bản đã commit”. Nếu chức năng hủy được yêu cầu, phải có quy tắc nghiệp vụ/đối chiếu server riêng.

## 10. Activity recreate khác OS kill và force-stop

| Tình huống | Điều thực sự xảy ra | Kiểm thử gì |
| --- | --- | --- |
| Rotate/config change | Activity tạo lại; ViewModel scope có thể còn | UI state, route và không phát submit lại |
| OS kill process nền | RAM mất; app phải khởi tạo lại | Room/outbox vẫn có dữ liệu, UI xây từ persisted state |
| Force-stop | Package vào stopped state; ảnh hưởng job/receiver | Kiểm tra khôi phục sau mở lại, không giả định job chạy trong lúc stopped |
| Mất mạng giữa upload | Lỗi hoặc kết quả server chưa rõ | Pending/retry, không tự chuyển confirmed |
| Server nhận rồi client timeout | Client thiếu ACK | Tra cứu/retry với ID cũ, server không tạo trùng |

`ActivityScenario.recreate()` giúp test Activity recreation nhưng **không tương đương OS kill**:

~~~kotlin
// Phác thảo mã instrumentation test:
val scenario = ActivityScenario.launch(MainActivity::class.java)
scenario.recreate()
// Assert đúng route, ghi chú nhỏ và số lệnh submit không tăng.
// Với bản ghi đã commit: assert repository giữ nguyên operation ID.
scenario.close()
~~~

ADB trên thiết bị test:

~~~bash
adb shell input keyevent KEYCODE_HOME
adb shell am kill com.example.delivery
adb shell am force-stop com.example.delivery
~~~

`am kill` chỉ yêu cầu kill process nền khi đủ điều kiện; phải kiểm tra process đã chết chưa. **Force-stop khác OS thu hồi bộ nhớ** và có thể thay đổi hành vi background cho tới khi app được mở lại. Không dùng force-stop làm bằng chứng duy nhất cho khả năng tiếp tục job sau low-memory kill.

## 11. Ma trận kiểm thử tổng hợp

Giả sử app có Home, Orders, Detail, Login và outbox offline. Các mã ca là dữ liệu minh họa.

| ID | Bối cảnh/động tác | Kỳ vọng |
| --- | --- | --- |
| DL-01 | App chưa chạy, login, mở App Link đơn 42 | Vào đúng Detail(42), không tạo màn hình trùng |
| DL-02 | App đang Home, mở link đơn 42 | Điều hướng một lần, Back đúng history |
| DL-03 | Đang xem đơn 21, mở link 42 | Không lẫn state đơn 21/42 |
| DL-04 | Chưa login, mở link 42 rồi login | Vào đơn 42 một lần, không giữ Login sai trong stack |
| DL-05 | Không có quyền xem đơn 42 | Không rò rỉ cache/dữ liệu |
| DL-06 | Domain chưa verified, Intent implicit | Ghi nhận resolver/browser thật |
| DL-07 | URL sai host/path/ID | Không crash, router từ chối an toàn |
| DL-08 | Bản nháp chưa lưu, nhấn Back | Dialog lưu/bỏ/ở lại đúng |
| DL-09 | Đang mở sheet, nhấn Back | Đóng lớp phủ trước |
| DL-10 | Mở Detail từ browser, thử Back và Up riêng | Hành vi theo đặc tả của mỗi nguồn |
| RC-01 | Ghi chú chưa submit, rotate/recreate | State nhỏ khôi phục, không phát command submit |
| RC-02 | Outbox có op-17, process bị OS kill | DB còn pending, UI không hiện success |
| RC-03 | Server nhận op-17 nhưng client timeout | Retry giữ op-17, không tạo trùng |
| RC-04 | Server đã ACK op-17, mở lại link | Confirmed lấy từ repository |
| RC-05 | Đổi account rồi mở link tài khoản cũ | Không được hiển thị dữ liệu trái quyền |
| RC-06 | Force-stop khi có outbox pending | Khôi phục sau mở lại theo quy tắc stopped |
| RC-07 | Offline, có cache đúng tài khoản | Hiển thị dữ liệu cũ và nhãn chưa cập nhật |

Mỗi test cần lưu **Android/API level, targetSdk, thiết bị/OEM, app signing, trạng thái App Links, nguồn link, login và điều kiện mạng**. Với predictive Back, thử cử chỉ thực tế trên thiết bị hỗ trợ.

## 12. Ranh giới trách nhiệm giúp dễ kiểm thử

| Lớp | Trách nhiệm chính | Test |
| --- | --- | --- |
| `DeepLinkParser` | Xác thực URI và trích ID | Unit |
| `RoutePolicy` | Login, quyền, route không hợp lệ | Unit với fake auth |
| `NavigationCoordinator` | Route và back stack | Navigation/UI |
| `ViewModel` | Render state theo repository | Unit/lifecycle |
| `Repository` | Bản ghi, account boundary, outbox | DB/integration |
| `OutboxWorker` | Retry, ACK, idempotency | Fake backend/device |

Không gọi API ghi trong hàm render, `onCreate` hoặc `onResume` vô điều kiện: callback có thể chạy lại. Side effect đọc có thể thử lại theo chính sách, nhưng side effect ghi phải gắn **user event và operation ID**. Callback đến trễ chỉ cập nhật đúng bản ghi/tác vụ, không ghi đè màn hình đã đổi đơn.

## 13. Thực hành: mở đơn 42 từ email rồi gửi biên bản offline

### Dữ kiện

Ứng dụng **Delivery** được viết bằng Kotlin và Navigation Compose. Nhân viên nhận URL `https://mobile.example.com/orders/42`. Nếu chưa login phải xác thực. Khi mất mạng, họ có thể xem cache hợp lệ, tạo biên bản và bấm Gửi. App dùng operation ID `op-17` và backend hỗ trợ idempotency, trả biên nhận `BB-204` sau khi xử lý. Đóng màn hình hoặc OS kill không được làm mất outbox. Link đơn chỉ **mở chi tiết**, không phải thao tác gửi.

### Yêu cầu bài làm

1. Viết intent filter và parser chỉ nhận host/ID hợp lệ. Phân biệt test App Links implicit với test handler ép package.
2. Vẽ luồng cold start/warm start, login redirect, link lặp và xử lý onNewIntent.
3. Quy định system Back và toolbar Up khi mở từ Orders và browser; có xử lý bản nháp chưa lưu.
4. Lựa chọn nơi giữ route, ghi chú UI nhỏ, biên bản, ảnh và outbox sau khi process chết.
5. Vẽ chuỗi local commit → outbox op-17 → worker → ACK BB-204, và xử lý timeout đúng ID.
6. Lập ít nhất **10 test**: link sai/không có quyền, cold/warm, Back/Up, rotate, OS kill, force-stop, offline, retry.

### Hướng tự đối chiếu

**Manifest** cùng **Digital Asset Links** là hai phần thiết yếu. Router chỉ chọn đích; repository/backend quyết định quyền. Back theo history còn Up theo phân cấp app, có thể khác khi vào từ browser. ViewModel/SavedStateHandle giữ state UI nhỏ; dữ liệu quan trọng phải persist. Sau local commit chỉ báo **chờ đồng bộ**; phải có ACK **BB-204** mới báo đã gửi. Retry dùng lại **op-17**, không phát Submit từ onCreate. OS kill và force-stop là hai phép thử độc lập.

## 14. Các lỗi thường gặp

| Lỗi | Rủi ro | Cách sửa |
| --- | --- | --- |
| Chỉ thử link với `-p package` | Tưởng App Links verified | Dùng Intent implicit và kiểm tra verification |
| Router chỉ so path prefix | Nhận ID/URL ngoài ý định | Validate scheme, host, segments, ID |
| Tin query `role=admin` | Rò dữ liệu | Kiểm tra quyền trong backend |
| Một Intent qua hai handler | Navigation hoặc submit bị lặp | Một chủ sở hữu routing |
| Dùng `CLEAR_TASK` để sửa Back | Xóa history | Thiết kế task stack có test |
| Chặn Back vô điều kiện | Người dùng không rời được app | Chặn theo nháp/lớp phủ và có lựa chọn |
| Tin ViewModel sống qua process death | Mất dữ liệu | Persist vào DB/files |
| Dùng SavedStateHandle như database | Dữ liệu lớn/mất khi không có saved state | Chỉ giữ state UI nhỏ |
| Submit lại trong `onResume` | Giao dịch trùng | Outbox, idempotency |
| Coi WorkManager enqueue là ACK | Báo thành công sai | Chờ ACK server |
| Dùng force-stop thay OS kill | Kiểm thử background sai | Tách các tình huống |

## 15. Checklist và tự kiểm tra

- [ ] App Links có đúng intent filter, website association, package/chứng chỉ ký và được thử bằng URL implicit.
- [ ] Parser/route policy kiểm tra host/path/ID, login và quyền; không tin dữ liệu Intent.
- [ ] Cold/warm, onNewIntent và deep link lặp không tạo duplicate stack.
- [ ] Back, Up, dialog, root và predictive gesture được kiểm thử trên thiết bị phù hợp.
- [ ] UI state nhỏ có thể khôi phục; biên bản/outbox tồn tại sau process death.
- [ ] Phân biệt recreate, OS kill và force-stop trong báo cáo test.
- [ ] Worker không được coi là chạy đúng giờ; retry idempotent và chỉ báo success sau ACK.
- [ ] Thay tài khoản không làm lộ cache và log không chứa URL nhạy cảm.
- [ ] Có test parser, Navigation/UI, thiết bị, offline và phục hồi.

**Câu hỏi tự kiểm tra:** (1) Ép package có chứng minh App Links verified? (2) Back/Up có luôn trùng nhau khi vào từ browser? (3) Khi app warm start, onNewIntent có luôn chạy? (4) ViewModel có sống qua process death? (5) SavedStateHandle có thể thay DB? (6) Force-stop có giống OS kill? (7) Enqueue WorkManager có phải server ACK? (8) Sau timeout nên retry với ID nào?

**Đáp án định hướng:** (1) Không, phải thử resolver; (2) không, Back theo history, Up theo cha; (3) không, tùy task/flags; (4) không; (5) không, chỉ cho UI state nhỏ; (6) không, stopped state ảnh hưởng background; (7) chưa; (8) cùng operation ID cũ và đối chiếu server.

**Kết luận:** kiểm thử deep link cần chứng minh **URL đúng được phân giải, dữ liệu có quyền và lịch sử Back đúng**, còn kiểm thử khôi phục cần chứng minh **dữ liệu tồn tại ngoài tiến trình và tác vụ được thử lại an toàn**. Sự phân chia rõ giữa Activity/Navigation, SavedStateHandle, repository và WorkManager giúp ứng dụng Android hoạt động nhất quán khi mở link nhiều lần, mất mạng hoặc bị hệ điều hành gián đoạn.
