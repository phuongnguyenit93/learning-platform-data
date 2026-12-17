# Kiểm tra điều hướng sau process death hoặc khởi chạy lạnh

## 1. Vấn đề cần giải quyết: đúng màn hình, đúng dữ liệu, đúng lịch sử

Ứng dụng di động có thể bị hệ điều hành kết thúc tiến trình khi ở nền. Lần người dùng quay lại từ màn hình Recent Apps, app phải dựng lại giao diện từ trạng thái có thể khôi phục và dữ liệu đã lưu. Trong một tình huống khác, app chưa chạy và người dùng nhấn liên kết từ email: ứng dụng phải khởi chạy lạnh (*cold start*) rồi mở đúng màn hình được yêu cầu. Hai tình huống đều có thể xuất hiện splash/loading, nhưng **ý nghĩa điều hướng khác nhau**.

Giả sử nhân viên giao nhận đang xem chi tiết đơn `73`, nhập ghi chú và đã lưu một biên bản offline. Sau đó Android kết thúc process. Khi quay lại app, người dùng kỳ vọng nhìn đúng đơn cùng trạng thái **“Đã lưu trên thiết bị, chờ đồng bộ”**, không phải biểu mẫu trắng hoặc “Đã gửi” giả. Nếu lúc đó họ nhấn một deep link đến đơn `91` thì yêu cầu mới cần được xử lý có chủ đích, không bị state cũ của đơn 73 ghi đè.

Trong chương **Điều hướng và trạng thái** thuộc module **MOBILE_APPLICATION_DEVELOPMENT**, bài này tập trung vào **kiểm tra điều hướng sau process death hoặc khởi chạy lạnh** trên Android; đồng thời đặt bài toán trong toàn bộ quy trình thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền truy cập, offline storage, background task và lựa chọn framework đa nền tảng. Ví dụ chính dùng Kotlin, Jetpack Navigation/Compose và Android SDK. Một phần cuối đối chiếu iOS SwiftUI/UIKit để tránh áp dụng nhầm cơ chế của Android lên hệ điều hành khác.

**Sau bài học, người học có thể:**

1. Phân biệt cold start, khôi phục sau process death, Activity recreation, warm start và force-stop.
2. Kiểm tra đúng **route, arguments, Back/Up, phiên đăng nhập và quyền truy cập** khi app dựng lại.
3. Chọn đúng dữ liệu đặt trong saved state, ViewModel và repository/database thay vì tin vào RAM.
4. Xác định ưu tiên giữa **điều hướng được phục hồi** và **Intent mới từ deep link/notification**.
5. Thiết lập quy trình test thực địa bằng ADB, Navigation UI test, fake repository và quan sát dữ liệu bền vững.
6. Ngăn điều hướng/gửi dữ liệu trùng khi lifecycle callback hoặc event được phát lại.

## 2. Từ điển các kiểu khởi chạy và khôi phục

Không dùng chung thuật ngữ “app được mở lại” cho mọi tình huống. Phương pháp test phải xác định **người dùng làm gì, process còn hay không và Android có saved state hay không**.

| Tình huống | Process / Activity | Đầu vào chính | Kỳ vọng điều hướng |
| --- | --- | --- | --- |
| **Cold start từ launcher** | Process chưa chạy; Activity chính được tạo | Launcher Intent | Về root hoặc khôi phục đích theo hợp đồng sản phẩm và khả năng saved state |
| **Cold start từ deep link** | Process chưa chạy | Intent VIEW chứa URI | Xử lý route mới, xác minh quyền và mở destination phù hợp |
| **Warm start** | Process còn; task có thể đang tồn tại | Launcher, link, notification hoặc Recents | Giữ history hoặc xử lý Intent mới theo task/launch mode |
| **Activity recreation** | Activity bị tạo lại khi đổi cấu hình | Saved instance state có thể có | Khôi phục UI/nav state nhỏ, không submit lại |
| **OS process death ở nền** | Process mất; task có thể được hệ thống khôi phục | Saved state nếu Android đã lưu; dữ liệu persisted | Dựng lại đúng đích và dữ liệu, không tin object RAM |
| **Force-stop** | App được đặt trong trạng thái stopped | Người dùng chủ động mở lại về sau | Không suy diễn giống low-memory kill; tác vụ nền có điều kiện riêng |
| **Gỡ/cài lại hoặc xóa dữ liệu** | Container app có thể bị xóa | Bản cài mới | Không dựa vào DB/outbox cũ nếu không có chính sách server/backup |
| **Đổi tài khoản** | Có thể không đổi process | Login mới | Đích đã lưu phải kiểm tra lại quyền, không lộ cache của account cũ |

**Điều cần ghi khi báo lỗi:** một app bị OS kill khi nền **khác** việc bấm “Force stop” trong Settings. `ActivityScenario.recreate()` **khác** hai trường hợp trên. Bài test chỉ dùng một trong ba không được tuyên bố đã kiểm tra hết.

### 2.1. Khởi chạy lạnh không luôn đồng nghĩa bắt đầu từ Home

Từ góc độ hiệu năng, cold start là quá trình hệ thống khởi tạo process/app/Activity. Từ góc độ trải nghiệm, đích hiển thị phụ thuộc nguồn Intent và quy tắc khôi phục: mở từ launcher có thể bắt đầu ở Home; mở từ verified link có thể đi thẳng đến OrderDetail; quay lại task được hệ thống phục hồi sau process death có thể cần dựng lại màn hình trước. **Không gộp “process mới” với “navigation history mới”.**

### 2.2. Đừng hứa hệ thống luôn khôi phục history

Android cung cấp cơ chế lưu/khôi phục Activity state khi hoàn cảnh cho phép, nhưng **không có bảo đảm** mọi trường hợp kill, force-stop, crash, gỡ ứng dụng hoặc mất dữ liệu đều nhận được một Bundle đủ để khôi phục y nguyên back stack. Vì vậy, kiến trúc phải có **fallback an toàn** khi saved state thiếu hoặc không hợp lệ.

## 3. Mô hình bốn lớp state cần kiểm tra độc lập

Trong app dùng một Activity với NavController, “đang ở đơn 73” có thể xuất hiện ở nhiều nơi. Mỗi nơi chỉ nên giữ phần trách nhiệm của nó.

| Lớp | Ví dụ | Khả năng sống qua process death |
| --- | --- | --- |
| **Navigation state** | Destination `orders/73`, back stack, arguments | Có thể được Navigation/Android khôi phục nếu có saved state thích hợp |
| **UI state nhỏ** | Tab “Lịch sử”, ô tìm kiếm, ID đang chọn, scroll | `SavedStateHandle`, `rememberSaveable` hoặc saved instance state theo điều kiện |
| **Runtime state** | ViewModel instance, coroutine, in-memory cache, animation progress | Không; process mới tạo lại object |
| **Domain/persisted state** | Đơn hàng offline, biên bản, file ảnh, outbox, operation ID, ACK | Cần lưu trong Room/SQLite, file app-private hoặc backend phù hợp |

~~~mermaid
flowchart TD
    R["Launcher / Recents / VIEW Intent"] --> A["Activity + entry router"]
    A --> N["NavController: destination và back stack"]
    N --> VM["ViewModel theo màn hình"]
    VM --> DB["Repository: DB / files / account scope"]
    DB --> VM
    VM --> UI["UI state render"]
    DB --> OUT["Outbox / WorkManager"]
    OUT --> API["Backend"]
    API --> DB
    K["OS kết thúc process"] --> X["Khởi tạo process mới"]
    X --> A
    SAVE["Saved state nếu có"] --> N
    SAVE --> VM
~~~

**Tình huống kiểm tra:** nếu người dùng đã lưu biên bản `proof-73`, thông tin này phải có trong kho bền vững. Một Bundle chứa `orderId=73` không chứng minh file ảnh và bản ghi đã được commit. Ngược lại, DB còn biên bản không có nghĩa hệ thống bắt buộc khôi phục đúng animation, scroll hoặc stack mà người dùng đang nhìn.

### 3.1. Đâu là nguồn sự thật?

Đích đến `orders/73` có thể là state điều hướng; **nội dung của đơn** phải được tải qua repository theo ID và quyền tài khoản hiện hành. Nếu session hết hạn trong lúc app chết, khi khởi động lại app không được hiển thị dữ liệu nhạy cảm của màn hình chi tiết chỉ vì NavController khôi phục route cũ.

## 4. Định nghĩa hợp đồng route trước khi viết test

Một route đáng kiểm thử cần có **định dạng, ý nghĩa, phạm vi quyền và đích dự phòng**.

Ví dụ sản phẩm Delivery:

| Route | Tham số | Yêu cầu quyền | Fallback |
| --- | --- | --- | --- |
| `home` | Không | Có thể cần login tùy sản phẩm | Màn hình đăng nhập hoặc Home |
| `orders` | Bộ lọc tùy chọn | Tài khoản hợp lệ | Login / thông báo lỗi |
| `orders/{orderId}` | ID đơn dương | Chỉ account được quyền xem đơn | Không có quyền/không tìm thấy |
| `proof/{proofId}` | ID biên bản nội bộ | Quyền đối với đơn/biên bản | Hướng quay về danh sách an toàn |
| `login` | Pending destination **đã được kiểm soát** | Chưa đăng nhập | Home sau login nếu đích cũ không hợp lệ |

Không lưu nguyên một URL từ nguồn ngoài với token nhạy cảm vào saved state rồi mở tùy ý sau login. Có thể lưu **route được parse/validate**, nhưng vẫn **authorize lại** khi login thành công và mỗi lần account/permission thay đổi.

### 4.1. Parser phải từ chối đầu vào không hợp lệ

Ví dụ Kotlin cho một web route minh họa:

~~~kotlin
import android.net.Uri

sealed interface RouteRequest {
    data class Order(val orderId: Long) : RouteRequest
    data object Unsupported : RouteRequest
}

fun parseOrderLink(uri: Uri?): RouteRequest {
    if (uri == null ||
        uri.scheme != "https" ||
        uri.host != "mobile.example.com"
    ) return RouteRequest.Unsupported

    val parts = uri.pathSegments
    if (parts.size != 2 || parts[0] != "orders") {
        return RouteRequest.Unsupported
    }
    val id = parts[1].toLongOrNull()
        ?: return RouteRequest.Unsupported

    return if (id > 0) RouteRequest.Order(id)
           else RouteRequest.Unsupported
}
~~~

Đây chỉ là **phân tích route**, không phải quyền xem đơn. Host `mobile.example.com` là dữ liệu giả định; cần dùng domain thật và xử lý App Links/domain verification theo yêu cầu phát hành. Tham số `orderId` không thể được dùng làm bằng chứng người dùng có quyền với đơn đó. Không tin query `admin=true` hoặc `accountId=...` từ nguồn ngoài.

Nếu app hỗ trợ custom scheme hay nhiều domain, mở rộng allowlist có chủ đích, không nhận mọi scheme/host chỉ để bài test “dễ pass”.

## 5. Quyết định ưu tiên: saved destination hay Intent mới?

Một lỗi thường gặp: app có saved state “đang ở đơn 73” nhưng người dùng từ email mở link tới đơn 91. Activity khôi phục stack 73, trong khi handler Intent mới cố mở 91. Nếu hai lớp tự chạy song song, người dùng có thể nhìn 73 chớp qua rồi 91, hai bản ghi request cùng tải, hoặc sau Back lại rơi vào màn hình sai.

**Quy tắc phải do sản phẩm định nghĩa**, nhưng một chính sách hữu ích là:

1. Khi có **yêu cầu điều hướng bên ngoài mới, hợp lệ** (deep link/notification): xử lý yêu cầu mới và kiểm tra quyền. Không dùng saved destination cũ để ghi đè yêu cầu đó.
2. Khi **đang khôi phục task** nhưng không có yêu cầu ngoài mới: cố khôi phục destination hợp lệ từ saved navigation state.
3. Khi saved state thiếu hoặc destination không còn hợp lệ: về root/login/fallback có ý nghĩa, không crash.
4. Khi route yêu cầu đăng nhập: hiển thị login và chỉ điều hướng tiếp sau khi phiên mới được xác thực và đối tượng vẫn được phép truy cập.
5. Khi nhận **cùng một Intent hai lần**: routing có cơ chế tránh duplicate stack theo quy tắc; thao tác nghiệp vụ không bao giờ được submit lại chỉ vì Intent được xử lý lại.

~~~mermaid
flowchart TD
    START["Activity/process khởi tạo"] --> NEW{"Có external Intent mới?"}
    NEW -->|Có| PARSE{"Route hợp lệ?"}
    PARSE -->|Không| ERROR["Unsupported / fallback an toàn"]
    PARSE -->|Có| AUTH["Kiểm tra login + quyền"]
    NEW -->|Không| SAVED{"Có saved destination hợp lệ?"}
    SAVED -->|Có| AUTH
    SAVED -->|Không| ROOT["Root / Login phù hợp"]
    AUTH -->|Có quyền| NAV["Điều hướng / phục hồi stack"]
    AUTH -->|Chưa login| LOGIN["Login, giữ pending target an toàn"]
    AUTH -->|Không có quyền| DENY["Denied/Not found, không lộ dữ liệu"]
    LOGIN --> CHECK["Đối chiếu quyền sau login"]
    CHECK --> AUTH
~~~

Sơ đồ cố ý tách **nhận Intent mới** khỏi **có Intent gốc của Activity**. Khi Activity được recreate, `getIntent()` có thể vẫn trỏ tới Intent cũ; điều đó không có nghĩa user vừa bấm link một lần nữa.

### 5.1. Hàm quyết định thuần để unit test

Có thể làm rõ ý định điều hướng bằng một lớp thuần, không phụ thuộc Android API:

~~~kotlin
sealed interface ScreenTarget {
    data object Home : ScreenTarget
    data class Order(val id: Long) : ScreenTarget
    data object Unsupported : ScreenTarget
}

enum class EntryKind {
    NEW_EXTERNAL, RESTORED_TASK, FRESH_LAUNCHER
}

data class EntryInput(
    val kind: EntryKind,
    val incoming: ScreenTarget?,
    val restored: ScreenTarget?
)

fun chooseInitialTarget(input: EntryInput): ScreenTarget {
    return when (input.kind) {
        EntryKind.NEW_EXTERNAL ->
            input.incoming ?: ScreenTarget.Unsupported

        EntryKind.RESTORED_TASK ->
            input.restored ?: ScreenTarget.Home

        EntryKind.FRESH_LAUNCHER ->
            ScreenTarget.Home
    }
}
~~~

Đây là **quy tắc minh họa**: app có thể muốn đưa launcher về last visited tab nếu đã lưu hợp lệ. Điều quan trọng là **viết rõ** thay vì dựa vào callback chạy trước/sau một cách ngẫu nhiên. Hàm còn cần lớp `RoutePolicy` để kiểm tra quyền và xử lý trường hợp đã đăng xuất; không được gọi `navigate` trực tiếp từ đây.

Một app thật phải xác định `EntryKind` từ vòng đời, nguồn Intent và restoration contract; **không** suy rằng `intent.action == VIEW` luôn đồng nghĩa external Intent mới, vì Intent ban đầu có thể xuất hiện lại khi recreation.

## 6. Lifecycle Activity và các điểm nhận Intent

### 6.1. onCreate và onNewIntent khác nhau

- `onCreate(savedInstanceState)` được gọi khi Activity mới được tạo, kể cả cold start hoặc recreation.
- `onNewIntent(intent)` có thể được gọi khi một Activity instance đang tồn tại được tái sử dụng theo **launch mode / Intent flags / task**.
- Khi warm start, hệ thống **không bảo đảm** luôn gọi `onNewIntent`: có thể tạo một Activity mới, đưa task ra trước hoặc xử lý theo cấu hình khác.
- Khi dùng `setIntent(intent)` trong `onNewIntent`, bạn cập nhật Intent mà Activity trả về từ `intent`; thao tác đó **không tự làm NavController điều hướng**.

Sơ đồ vòng đời rút gọn:

~~~mermaid
flowchart LR
    I["Intent mở Activity mới"] --> C["onCreate"]
    C --> GRAPH["Tạo/restore navigation graph"]
    GRAPH --> SCREEN["Render destination"]
    NEW["Intent gửi tới Activity đang được reuse"] --> NI["onNewIntent"]
    NI --> ROUTE["Router xử lý Intent mới"]
    ROUTE --> SCREEN
    REC["Recreate / process restore"] --> C
~~~

**Lỗi quan trọng:** gọi `navController.handleDeepLink(intent)` rồi tiếp tục tự parse và `navigate("orders/73")` trên chính Intent ấy. Hai handler có thể cùng thêm destination. Chọn **một chủ sở hữu điều hướng**; nếu dùng Navigation deep-link handling tự động, cần nghiên cứu quy tắc built-in và tránh tự xử lý lại một lệnh tương đương.

### 6.2. Khác biệt giữa đưa Activity ra trước và tạo instance mới

`FLAG_ACTIVITY_NEW_TASK`, `CLEAR_TOP`, `SINGLE_TOP`, launch mode của Activity và cấu trúc task có thể làm thay đổi lịch sử. Không dùng `CLEAR_TASK` như cách “sửa” Back sai mà chưa test: nó có thể xóa màn hình mà người dùng mong muốn quay lại. Đối với ứng dụng một Activity dùng Compose Navigation, cần hiểu cả **Activity task stack** lẫn **NavController destination stack**.

### 6.3. Không gây side effect trong lifecycle callback

Các callback như `onCreate`, `onResume` hoặc SwiftUI `onAppear` có thể chạy lại. Chúng có thể kích hoạt **tải lại dữ liệu theo chính sách**, nhưng không được tự gửi lại biên bản/đặt hàng/thanh toán chỉ vì màn hình được dựng lại. Thao tác ghi cần bắt đầu từ user event được kiểm soát và có operation ID/idempotency.

## 7. Navigation back stack và hành vi Back/Up sau phục hồi

Khi khởi chạy app vào `OrderDetail(73)`, kết quả hiển thị đúng ID vẫn **chưa đủ**. Cần kiểm tra người dùng bấm Back sẽ đi đâu.

| Nguồn mở/khôi phục | Kỳ vọng system Back thường cần xem xét | Toolbar Up |
| --- | --- | --- |
| Trong app `Home → Orders → Detail` | Trở về Orders theo history đã tạo | Trở về Orders |
| Deep link từ browser tới Detail | Tùy stack/task: có thể về browser hoặc parent do app xây | Thường về màn cha hợp lý trong app |
| Khôi phục task sau OS kill | Trở về destination trước đó **nếu stack được phục hồi** | Theo cây điều hướng hiện hành |
| Cold start từ launcher vào Home | Không tạo vòng lặp Home → Home | Không nhất thiết có Up |
| Hộp thoại trên Detail | Đóng dialog trước khi pop Detail | Hành vi toolbar theo UI |
| Bản nháp chưa lưu | Cảnh báo/giữ nháp theo nghiệp vụ | Không xóa dữ liệu ngoài ý định |

**Back** phản ánh lịch sử/ngữ cảnh điều hướng; **Up** phản ánh cấu trúc phân cấp. Trong deep link, chúng có thể khác nhau. Đừng giả định một màn `orders/73` chắc chắn có màn `orders` bên dưới trong back stack sau mọi cold start.

### 7.1. Trạng thái được phục hồi nhưng stack không còn hợp lệ

Ví dụ bản cập nhật mới xóa route cũ hoặc người dùng không còn quyền mở đơn. Khi khôi phục, app phải có đường **migration/fallback**: hiển thị “Không thể mở đơn” và nút về danh sách, hoặc về Home/login an toàn. Không cố pop tới một destination đã bị loại bỏ khỏi graph.

### 7.2. Deep link lặp và launchSingleTop

Các cấu hình như `launchSingleTop` có thể giúp tránh thêm lặp một destination ở top theo hành vi của Navigation, nhưng **không thay thế** guard sự kiện nghiệp vụ. Nếu server đã nhận biên bản, việc mở cùng deep link lần hai phải hiển thị `Confirmed` từ repository, không sinh request Submit mới.

## 8. SavedInstanceState, rememberSaveable và SavedStateHandle

### 8.1. Nơi lưu dữ liệu nhỏ

- `onSaveInstanceState`/saved-state registry có thể giữ **UI state nhỏ** theo điều kiện hệ thống, như ID hiện hành, tab, bộ lọc.
- Compose `rememberSaveable` có thể giúp giữ state composable đủ nhỏ/khả tuần tự hóa qua sự kiện khôi phục được hỗ trợ.
- `SavedStateHandle` trong ViewModel thích hợp cho trạng thái UI nhỏ và arguments cần phục hồi.
- ViewModel sống qua nhiều **configuration changes** theo scope nhưng **không** sống qua process death.
- Room/SQLite và file app-private lưu biên bản, ảnh, outbox và metadata nghiệp vụ; backend là thẩm quyền cho quyền và ACK.

**Đừng lưu cả danh sách lớn, bitmap hoặc transaction vào Bundle**. State hệ thống có giới hạn kích thước và không thay thế lưu trữ bền vững. Điều hướng được phục hồi có thể chỉ biết `orderId`, rồi repository cần nạp lại dữ liệu.

### 8.2. ViewModel với SavedStateHandle

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class OrderDetailViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {
    val activeTab: StateFlow<String> =
        savedStateHandle.getStateFlow("activeTab", "details")

    fun selectTab(tab: String) {
        savedStateHandle["activeTab"] = tab
    }
}
~~~

Mã minh họa chỉ giữ tab UI nhỏ; không ghi biên bản, mật khẩu hay ảnh. Nếu `orderId` được nhận từ Navigation, cần lấy đúng kiểu khai báo của arguments (ví dụ `Long`) và validate quyền. Không mặc định mọi route argument là `String`.

### 8.3. Phân biệt draft UI và bản nháp đã lưu

Người dùng gõ 20 ký tự nhưng **chưa bấm Lưu**: app có thể dùng saved state cho nháp UI rất nhỏ nếu trải nghiệm cần giữ khi recreate. Khi người dùng đã bấm Lưu và app báo “Đã lưu trên thiết bị”, nội dung phải **thực sự được commit vào repository**. Không dựa vào `rememberSaveable` hoặc ViewModel như bằng chứng giao dịch.

### 8.4. Route key phải bền hơn absolute path

Nếu đơn 73 có ảnh trong app-specific storage, DB nên lưu relative ID/path theo chính sách và lấy lại thư mục bằng API hệ thống, không lưu absolute path chứa định danh container thay đổi qua cài lại/restore. Khi route khôi phục, repository phải kiểm tra file tồn tại và xử lý lỗi I/O, không crash vì URL cũ.

## 9. Khôi phục giao diện khi đăng nhập và quyền đã thay đổi

Tình huống nguy hiểm nhất không phải mất animation mà là **hiển thị nhầm dữ liệu nhạy cảm** sau khi app khôi phục. Ví dụ:

1. Nhân viên A xem đơn 73 rồi app vào nền.
2. A đăng xuất hoặc phiên token hết hạn ở backend; tài khoản B đăng nhập trên cùng thiết bị.
3. Android khôi phục route `orders/73` hoặc code mở lại dữ liệu cache của A.
4. Nếu UI chỉ dựa vào saved destination, B có thể thấy đơn A trái quyền.

Luồng đúng:

~~~mermaid
flowchart TD
    DEST["Restored / Incoming destination"] --> AUTH{"Phiên đăng nhập còn hợp lệ?"}
    AUTH -->|Không| LOGIN["Login / Re-authentication"]
    AUTH -->|Có| PERM{"Có quyền đối tượng hiện tại?"}
    LOGIN --> PERM
    PERM -->|Có| FETCH["Tải từ repository đúng account"]
    PERM -->|Không| NO["Không có quyền / Not Found"]
    FETCH --> UI["Render Loading/Content/Error"]
~~~

Cần tách **có route hợp lệ** với **có authorization hợp lệ**. Nếu không có mạng, cache chỉ được dùng theo account/quy tắc đã xác minh; app phải nêu rõ dữ liệu chưa cập nhật, không tự suy ra quyền server hiện tại từ cache vô thời hạn.

Khi login thành công, pending destination nên được xử lý **một lần**, sau đó xóa hoặc đánh dấu tiêu thụ theo chính sách. Nếu người dùng từ chối login hoặc đổi tài khoản, không giữ vô hạn một deep link nhạy cảm.

## 10. Notification PendingIntent và deep link sau process death

Thông báo đẩy có thể được nhấn khi app đã bị hệ thống kill. Một `PendingIntent` mang thông tin mở màn hình, nhưng thiết kế cần phân biệt:

- Thông báo nào hướng đến **đơn 73** và thông báo nào hướng đến **đơn 91**?
- Khi hai notification dùng cùng `requestCode` và Intent có các thuộc tính tương đương theo quy tắc matching của Android, liệu extras mới có làm thông tin của notification cũ bị thay?
- Khi user nhấn thông báo từ màn hình khóa, login/permission có còn hợp lệ không?
- Back từ màn được mở bởi notification về đâu? Task stack đã được dựng thế nào?
- Khi Activity đã tồn tại, Intent mới có đi qua `onNewIntent` hay tạo instance mới?

**Đừng dùng extras riêng như ID đơn làm cơ sở duy nhất để phân biệt PendingIntent**, vì cơ chế so khớp PendingIntent không coi mọi extra là định danh. Thiết kế `requestCode` hoặc Intent data/action phù hợp và chọn flags `FLAG_UPDATE_CURRENT`/`FLAG_IMMUTABLE` theo trường hợp. Kèm kiểm tra quyền khi nhận, không tin dữ liệu đẩy từ bên ngoài.

Một notification dùng để **mở chi tiết** không được trực tiếp phát `SubmitProof`. Nếu người dùng mở thông báo nhiều lần, UI có thể điều hướng nhiều lần theo policy, nhưng không tự làm phát sinh hai biên bản.

## 11. Offline/outbox: giao diện khôi phục không có nghĩa tác vụ đã hoàn tất

Giả sử biên bản của đơn 73 có operation ID `op-73`. Khi mạng chập chờn, người dùng nhấn Gửi; app phải ghi bền vững trạng thái trước khi rời màn hình.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> SavingLocal: UserSave
    SavingLocal --> PendingSync: LocalCommitOK
    SavingLocal --> LocalError: LocalCommitFailed
    LocalError --> SavingLocal: RetrySave
    PendingSync --> Syncing: WorkerStarted
    Syncing --> PendingSync: NetworkTimeout
    Syncing --> Confirmed: ServerACK
    PendingSync --> SyncError: PermanentFailure
    SyncError --> PendingSync: RetryAllowed
    Confirmed --> [*]
~~~

| Mốc | Được phép hiển thị | Bằng chứng cần có |
| --- | --- | --- |
| Form đang nhập | “Chưa lưu” hoặc trạng thái draft | Chưa có commit |
| Đang ghi local | “Đang lưu” | Repository đang thao tác |
| Local commit xong | “Đã lưu trên thiết bị, chờ đồng bộ” | DB/file/outbox hợp lệ |
| Scheduler nhận công việc | Vẫn pending | WorkManager nhận yêu cầu, chưa có ACK |
| Worker gửi | “Đang thử đồng bộ” nếu state thực | Trạng thái worker/repository |
| Server xác nhận | “Đã gửi” + mã biên nhận | ACK được đối chiếu/lưu bền vững |
| Timeout chưa rõ server nhận | “Chưa thể xác nhận; sẽ thử lại” | Không tự giả định thành công/thất bại cuối |

WorkManager xử lý nhiều dạng công việc nền có thể hoãn theo điều kiện, nhưng **không bảo đảm chạy đúng ngay thời điểm**. Worker có thể bị dừng/hẹn lại; sau restart app đọc outbox, không dựa vào coroutine trong Activity.

### 11.1. Chống gửi trùng khi khôi phục route

Khi onCreate được gọi lại hoặc deep link được nhấn hai lần, **không chạy lại thao tác ghi** chỉ vì destination xuất hiện. Submit phải gắn user event và có operation ID ổn định, ví dụ `op-73`; nếu backend đã xử lý nhưng response timeout, thử lại bằng **cùng ID** hoặc truy vấn đối chiếu. Không biến lần dựng lại view thành một yêu cầu gửi mới.

### 11.2. Transaction chỉ bảo vệ đúng nơi

Room transaction có thể chứa metadata + bản ghi outbox trong **cùng database**. Nếu ảnh biên bản được ghi riêng vào file, transaction DB **không tự bao phủ** file đó. Cần staged write, xác minh file đã hoàn tất, commit dữ liệu tham chiếu, rồi phục hồi/xóa file mồ côi khi lỗi hoặc process bị kết thúc. Không báo “Đã lưu” trước mốc bền vững mà sản phẩm định nghĩa.

## 12. Thiết kế các ca kiểm thử có điều kiện khởi tạo rõ

Một test khôi phục cần mô tả **trạng thái trước**, **tác động vào lifecycle**, **nguồn mở lại** và **assert sau**. Thiếu bất kỳ thành phần nào có thể khiến test pass nhưng không phát hiện lỗi.

### 12.1. Mẫu test card

| Trường | Ví dụ |
| --- | --- |
| Mục tiêu | Đơn 73 vẫn là đích khi phục hồi task |
| Trạng thái trước | Đã login A, mở Orders → Detail(73), DB có draft đã commit |
| Điểm cắt | Home → OS kill process nền (xác nhận PID biến mất) |
| Nguồn mở lại | Recents/task hoặc đường truy cập có thể phục hồi tương đương, **không** chủ động bắn link mới |
| Kỳ vọng route | Detail(73) nếu Android có saved state; nếu không, fallback theo hợp đồng |
| Kỳ vọng domain | DB còn draft; UI không gửi lại |
| Kỳ vọng Back | History phục hồi nếu có, không loop |
| Bằng chứng | Route ID, màn hình, DB, operation ID, network request count |

Nếu không thể bảo đảm OS lưu state trong môi trường test, **phải ghi rõ nhánh fallback kỳ vọng**, thay vì ép một route phải hiện trong mọi trường hợp.

### 12.2. Các tiêu chí cần assert

- Destination hiện tại, `orderId`, arguments, quyền tài khoản.
- Có bao nhiêu màn cùng route trong back stack; Back và Up dẫn đi đâu.
- UI state có đúng Loading/Content/Error/Denied/PendingSync.
- Bản nháp đã commit còn trong DB/file; bản nháp chỉ trong RAM không bị hiểu nhầm là đã lưu.
- Sau khi phục hồi, số request **ghi** (Submit) có tăng không; cùng operation ID có bị gửi thành giao dịch mới không.
- Không lộ thông tin từ account cũ trong thời gian chờ load hoặc giữa hai lần chuyển màn hình.

## 13. Kế hoạch thử cold start trên ADB

Các lệnh sau giả định app test có ID `com.example.delivery` và Activity `.MainActivity`. Phải thay cho cấu hình dự án thực; chỉ dùng trên thiết bị/emulator kiểm thử. App Links qua domain phải được test riêng với chứng chỉ ký/assetlinks đúng.

### 13.1. Cold start từ launcher

~~~bash
# Dừng ứng dụng để kiểm thử một khởi chạy mới có kiểm soát.
adb shell am force-stop com.example.delivery

# Mở Activity launcher theo component minh họa.
adb shell am start -W \
  -a android.intent.action.MAIN \
  -c android.intent.category.LAUNCHER \
  -n com.example.delivery/.MainActivity
~~~

**Diễn giải đúng:** dùng `force-stop` trước cold start tạo tình huống khởi động có process mới, nhưng **không phải** mô phỏng OS kill do thiếu bộ nhớ. Bước này phù hợp để kiểm tra **startup từ trạng thái stopped/launcher**, không thể suy ra WorkManager sẽ chạy bình thường khi app chưa được người dùng mở lại.

**Assert:** app dựng root/login theo trạng thái session và hợp đồng sản phẩm, không phụ thuộc ViewModel trước đó; UI không thực hiện lệnh Submit.

### 13.2. Cold start từ deep link

~~~bash
adb shell am force-stop com.example.delivery

# Thử URL implicit; có thể mở browser nếu domain chưa verified.
adb shell am start -W \
  -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://mobile.example.com/orders/73"
~~~

Nếu lệnh trên mở browser, đó là kết quả resolver cần ghi nhận, **không** được tuyên bố đã kiểm tra màn hình deep link của app. Để kiểm tra handler riêng, có thể dùng lệnh ép package:

~~~bash
adb shell am start -W \
  -a android.intent.action.VIEW \
  -d "https://mobile.example.com/orders/73" \
  -p com.example.delivery
~~~

**Ép package chỉ thử handler**, không chứng minh verified Android App Links. Với domain thật, việc xác minh còn cần Digital Asset Links tại `/.well-known/assetlinks.json`, package name và fingerprint của chứng chỉ ký ứng dụng phù hợp.

### 13.3. Cold start đến route yêu cầu đăng nhập

- Chuẩn bị fixture chưa login.
- Bắn deep link đơn 73.
- Assert Login xuất hiện, **không render nội dung đơn**.
- Đăng nhập account có quyền, assert Detail(73) mở **một lần**.
- Đăng nhập account không có quyền, assert Denied; không lộ cache/ảnh.
- Back từ đích sau login không về một form Login đã hoàn tất mà chính sách đã loại khỏi history.

## 14. Kế hoạch thử OS process death có quan sát thực

Một phép thử ít gây nhầm lẫn nên tách thành **hai pha**: thiết lập state trong app và thử khôi phục sau khi process mất.

### 14.1. Pha A: thiết lập state

1. Mở app bằng launcher; login account A đã định nghĩa.
2. Điều hướng `Home → Orders → Detail(73)`.
3. Mở tab “Lịch sử”; nhập một ghi chú UI nhỏ và một **bản nháp đã commit vào DB**.
4. Ghi nhận route hiện tại, history, ID bản nháp, operation ID của outbox.
5. Nhấn Home để app vào nền; xác nhận app không còn foreground.

### 14.2. Pha B: yêu cầu kill và khôi phục

~~~bash
# Đưa app vào nền qua UI trước rồi thử yêu cầu kết thúc process nền.
adb shell input keyevent KEYCODE_HOME
adb shell am kill com.example.delivery

# Quan sát PID: rỗng nếu tiến trình không còn; kết quả phụ thuộc OS.
adb shell pidof com.example.delivery
~~~

`am kill` là **yêu cầu** kill process nền; không phải lúc nào cũng thực hiện. Nếu PID vẫn còn, test **chưa có bằng chứng process death**. Cần đổi điều kiện hoặc dùng quy trình kiểm thử tương thích OS/device; không đánh dấu PASS bằng cách giả định process đã bị kill.

Sau đó **mở lại task theo con đường test đã định nghĩa**, thường bằng Recents hoặc cơ chế khôi phục task được tự động hóa phù hợp. **Không bắn một deep link mới** nếu mục tiêu đang test là khôi phục destination cũ; link mới sẽ thay đổi đầu vào và không còn là cùng phép thử.

**Assert:**

- Nếu saved state hợp lệ được Android phục hồi, route hiện tại là Detail(73), tab nhỏ được khôi phục khi cơ chế hỗ trợ.
- Nếu saved state không có, app vào fallback có nghĩa, không crash/không hiện dữ liệu sai account.
- Bản nháp đã commit và outbox còn; số lệnh Submit không tăng do khởi tạo lại.
- Back/Up sau phục hồi hợp lý, không lặp màn hình hoặc pop hai lần.
- Worker có thể tiếp tục theo điều kiện OS sau khi app hoạt động; không giả định lúc process chết đã tự gửi thành công.

### 14.3. Vì sao không chỉ dùng ActivityScenario.recreate?

`ActivityScenario.recreate()` mô phỏng **Activity recreation**; nó không chứng minh process bị hủy, cũng không tự chứng minh in-memory singleton/ViewModel đã mất. `FragmentScenario.recreate()` có giới hạn tương tự. Dùng test recreation để kiểm tra view lifecycle/state restoration riêng, rồi bổ sung kiểm thử **process thật** theo công cụ phù hợp.

Tùy cơ sở hạ tầng, việc kill ứng dụng có thể cũng kill instrumentation process/test runner. Vì vậy, quy trình end-to-end sau OS kill thường được điều phối **từ bên ngoài app hoặc chia thành hai lượt chạy**; không viết một test giả định instrumentation vẫn sống để assert ngay sau khi chính tiến trình test bị kết thúc.

### 14.4. Vì sao không dùng “Don't keep activities” như process death?

Tùy chọn nhà phát triển **Don't keep activities** khiến Activity bị hủy sớm theo chính sách debug khi rời màn hình, nhưng **không tương đương** việc toàn bộ process/RAM bị kết thúc. Nó có giá trị thử Activity recreation/view lifecycle, không chứng minh outbox và app startup sau OS kill.

## 15. Kiểm thử Navigation và lifecycle tự động

### 15.1. Unit test decision logic

Các hàm thuần `chooseInitialTarget`, `RoutePolicy` và reducer nên có test rõ, không phụ thuộc thiết bị:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EntryDecisionTest {
    @Test
    fun newLinkOverridesRestoredDestination() {
        val target = chooseInitialTarget(
            EntryInput(
                kind = EntryKind.NEW_EXTERNAL,
                incoming = ScreenTarget.Order(91),
                restored = ScreenTarget.Order(73)
            )
        )
        assertEquals(ScreenTarget.Order(91), target)
    }

    @Test
    fun restoredTaskUsesSavedTargetWhenAvailable() {
        val target = chooseInitialTarget(
            EntryInput(
                kind = EntryKind.RESTORED_TASK,
                incoming = null,
                restored = ScreenTarget.Order(73)
            )
        )
        assertEquals(ScreenTarget.Order(73), target)
    }

    @Test
    fun restoredTaskWithoutStateHasSafeFallback() {
        val target = chooseInitialTarget(
            EntryInput(
                kind = EntryKind.RESTORED_TASK,
                incoming = null,
                restored = null
            )
        )
        assertEquals(ScreenTarget.Home, target)
    }
}
~~~

Test này chứng minh policy **được định nghĩa nhất quán**, không chứng minh Android tự phát hiện `EntryKind` đúng. Cần integration test wiring từ Activity/Intent/saved state đến policy.

### 15.2. Navigation integration test

Với Jetpack Navigation, có thể dùng **TestNavHostController** hoặc cách test graph phù hợp phiên bản thư viện, assert current destination, arguments và Back stack. Nếu dùng Compose, kết hợp Compose UI Test rule và navigation test setup để bấm vào UI thật.

Những assertions cần có:

- Khi user chọn đơn 73, màn hình và route argument là 73.
- Khi mở liên kết mới 91, giao diện chuyển sang 91 và không chạy cả hai handler điều hướng.
- Back từ chi tiết theo history đã thiết kế, Up theo phân cấp nếu có.
- Sau khi login, route đang chờ được tiêu thụ **một lần**.
- Khi session bị thu hồi, không render UI cached của account trước, kể cả trong một frame trung gian.
- Khi Activity recreate, điều hướng không tự tạo thêm một entry trùng ở top.

### 15.3. Fake repository và fake backend

Một bài test navigation sau process death có thể pass về route nhưng vẫn sai nghiệp vụ nếu Submit được lặp. Dùng fake backend đếm số operation ID/server receipts, fake repository có thể trả Loading, Pending, Confirmed, Denied theo ID/tài khoản.

Không phụ thuộc mạng production hoặc server thật. Fake nên mô phỏng tình huống **server đã nhận `op-73` nhưng response bị mất**, để test retry idempotent; route restored không được tạo operation `op-74` ngoài ý muốn.

### 15.4. UI idling và thời gian

Tránh `Thread.sleep(500)` cố định trong instrumentation vì cold start và thiết bị khác nhau có độ trễ khác. Dùng idling/resource, test dispatcher hoặc điều kiện UI/DB có thể quan sát. Một test animation hoặc Compose UI test clock không tự điều khiển WorkManager/network; cần đồng bộ riêng cho nguồn bất đồng bộ.

## 16. Ma trận kiểm thử thực hành

Bảng sau là các ca độc lập của app Delivery giả định. Tránh gom toàn bộ thành một test duy nhất vì khi fail sẽ khó biết sai khởi chạy, quyền, state hay worker.

| ID | Trạng thái trước | Tác động / nguồn mở | Kỳ vọng chính |
| --- | --- | --- | --- |
| CS-01 | Chưa cài phiên trước / app mới | Launcher cold start | Root/login an toàn, không destination rác |
| CS-02 | App đã login, process không chạy | Launcher | Root hoặc last route theo đặc tả, không submit |
| CS-03 | Process không chạy, link đơn 73 verified | Browser/implicit Intent | Vào đúng 73 sau kiểm tra quyền |
| CS-04 | Process không chạy, link sai host/path | Intent ngoài | Unsupported/fallback, không crash |
| CS-05 | Process không chạy, chưa login | Link đơn 73 rồi login | Pending route tiêu thụ một lần, Back đúng |
| CS-06 | Tài khoản B không có quyền đơn 73 | Link đơn 73 | Không hiển thị dữ liệu cache của A |
| CS-07 | Hai notification đơn 73/91 cùng tồn tại | Nhấn lần lượt | Mở đúng ID từng notification, không dùng extras sai |
| CS-08 | App đang mở đơn 73 | Link mới đơn 91 | Đích 91 ưu tiên, không bị state 73 ghi đè |
| RS-01 | Detail(73), tab History mở | Rotate / recreate | Route và UI state nhỏ hợp lệ |
| RS-02 | Detail(73), app ở nền, PID mất | Quay lại Recents/task | 73 nếu saved state có, hoặc fallback đúng |
| RS-03 | Outbox `op-73` đã commit | OS kill rồi mở lại | Pending vẫn còn, không gửi trùng |
| RS-04 | Chỉ có text chưa lưu trong RAM | OS kill không saved state | Không hứa còn bản nháp; chính sách UX rõ |
| RS-05 | Backend đã ACK `op-73` | OS kill rồi mở link đơn 73 | UI Confirmed từ DB/server |
| RS-06 | Server nhận `op-73` nhưng client timeout | Restart rồi retry | Cùng ID, không tạo receipt kép |
| RS-07 | App force-stop có outbox pending | Launcher mở lại | Phục hồi theo quy tắc stopped, không tin job chạy lúc force-stop |
| RS-08 | Saved route đơn 73 nhưng session hết hạn | OS restore | Login/Denied; không lộ cache trước xác thực |
| RS-09 | Đã logout A, B login | Restore route A | Không truy cập dữ liệu A |
| RS-10 | Route cũ bị xóa ở bản cập nhật | App update + restore | Fallback/migration, không crash |
| NV-01 | Stack Home → Orders → Detail | OS kill/restore khi có saved state | Back đúng Orders, không nhân đôi stack |
| NV-02 | Detail mở từ browser | Cold start rồi Back/Up riêng | History đúng theo đặc tả từng nguồn |
| NV-03 | Dialog bản nháp chưa lưu | Back sau recreation | Dialog/nháp theo chính sách, không pop nhầm |
| NV-04 | Nhấn link 73 hai lần nhanh | Cold/warm | Không duplicate destination không mong muốn |
| NV-05 | Đang ở đơn 91, request 73 trả muộn | Warm route switch | Không ghi đè data của 91 |
| NV-06 | Màn hình lỗi do mất file ảnh | Restart | Lỗi phục hồi rõ, không giả local commit thành công |
| NV-07 | Thay font, locale, Dark Mode | Activity recreate | Route và state chính xác, không lặp command |

**Thông tin cần ghi kèm mỗi test:** Android/API level, targetSdk, model/OEM, build variant/signing, app link verification, account, trạng thái mạng, nguồn launch, tình trạng saved state và cách xác nhận PID mất. Nếu không có bằng chứng process death, ghi là **chưa xác minh**, không chấm PASS.

## 17. Bài tập thực hành: phục hồi đơn 73 sau khi process chết

### 17.1. Dữ kiện giả định

Ứng dụng **Delivery** sử dụng Kotlin, một Activity và Navigation Compose. Các màn hình chính là `home`, `orders`, `orders/{orderId}` và `login`. Người dùng có thể nhấn URL `https://mobile.example.com/orders/73` từ email hoặc một notification được tạo cho đúng đơn.

Dữ liệu bài toán:

- Nhân viên A có quyền xem cả đơn **73** và **91**; nhân viên B không có quyền xem đơn 73.
- Nhân viên A mở `Home → Orders → OrderDetail(73)`, chuyển tab sang “Lịch sử”.
- Một biên bản `proof-73` đã được **commit local** cùng outbox operation ID **`op-73`**; server **chưa ACK** khi app mất mạng.
- Khi server xử lý thành công `op-73`, backend trả biên nhận **`BB-73`**. Backend hỗ trợ chống xử lý trùng theo operation ID.
- Có thể xảy ra **hai ca độc lập**: (A) Android kill process khi app ở nền, user quay lại task; (B) app cold start bởi deep link mới đến đơn **91**.
- Đăng xuất/đổi tài khoản hoặc mất quyền là tình huống kiểm thử **độc lập**, không mặc định xảy ra đồng thời với A/B.

### 17.2. Nhiệm vụ

1. Vẽ mô hình phân tầng navigation state, UI state, runtime state và persisted state cho màn Detail.
2. Mô tả chính sách khi **A** quay lại từ Recents: khi saved state có và khi không có. Tại sao không được giả định luôn trở lại Detail(73)?
3. Mô tả chính sách khi **B** nhận Intent link mới đơn 91: nếu còn saved destination đơn 73, đích nào được ưu tiên và xử lý history ra sao?
4. Viết parser URI cho đường `/orders/{id}`, phân biệt parser với kiểm tra quyền; thêm test cho host sai và ID âm.
5. Thiết kế lưu tab “Lịch sử” bằng SavedStateHandle và biên bản/outbox bằng Room/file riêng; phân biệt bản nháp chưa commit.
6. Giải thích hành vi khi người dùng Back ở màn Detail được khôi phục so với mở từ browser; tách toolbar Up.
7. Thiết kế UI cho `PendingSync` và `Confirmed(BB-73)`. Nếu server nhận `op-73` rồi client timeout, retry thế nào?
8. Lập **ít nhất 12 test** từ ma trận CS/RS/NV; nêu rõ ca nào dùng unit, UI integration, ADB/thiết bị và fake backend.
9. Đề xuất cách xác minh process thật sự mất thay vì chỉ gọi `am kill` rồi cho rằng đã thành công.
10. Kiểm tra điều gì xảy ra nếu nhân viên B mở lại route đơn 73 sau khi đổi tài khoản: có lộ cached data không?

### 17.3. Gợi ý tự đối chiếu

| Điểm cần kiểm tra | Một hướng giải đạt |
| --- | --- |
| OS process death | Cố phục hồi navigation khi có saved state; luôn có fallback an toàn |
| External link mới đơn 91 | Ưu tiên theo policy cho yêu cầu mới, không bị 73 cũ overwrite |
| Authorization | Kiểm tra session + quyền với 73/91 sau login và restore |
| SavedStateHandle | Tab/ID UI nhỏ; không lưu ảnh hoặc outbox |
| Room/file private | Biên bản đã commit và trạng thái `op-73` bền vững |
| Back/Up | Back theo task history được khôi phục; Up theo phân cấp app |
| Chờ đồng bộ | Chỉ sau local commit, UI nói PendingSync |
| Đã gửi | Chỉ sau server ACK `BB-73`, không theo animation |
| Timeout | Retry/đối chiếu cùng `op-73` để tránh biên bản trùng |
| Test OS kill | Đưa app nền, yêu cầu kill, **xác nhận PID biến mất** trước khi mở lại |
| Đổi tài khoản | Route cũ không cho B xem dữ liệu của A |
| Cold start từ URL | Thử implicit App Link và handler riêng, không đồng nhất hai kết quả |

Bài tập phân biệt **hai ca A và B độc lập**, không cộng dồn số lần gửi hoặc coi link 91 là một bước diễn ra tự động sau khi trở lại task 73. Mọi số ID và mã biên nhận ở đây đều là dữ liệu giả định của bài học.

## 18. Đối chiếu iOS và lựa chọn công nghệ đa nền tảng

Dù ví dụ kiểm thử của bài này dùng Android, các ứng dụng iOS cũng có bài toán **cold launch, scene restoration, điều hướng từ universal link và dữ liệu sau process termination**.

| Mục tiêu | Android | iOS |
| --- | --- | --- |
| Mở route bên ngoài | Intent, App Links, Navigation | Universal Links, scene/app URL handling, NavigationStack/UIKit |
| Route/history | Activity task + NavController | Scene, UINavigationController hoặc NavigationStack path |
| UI state nhỏ | SavedStateHandle, rememberSaveable | @SceneStorage hoặc cơ chế scene restoration phù hợp |
| Dữ liệu cần tồn tại | Room/SQLite, app-private files | Application Support/Documents, database, files |
| Công việc nền | WorkManager tùy loại công việc | BGTaskScheduler/background URLSession tùy loại |
| Thông tin xác thực | Auth repository và cơ chế lưu an toàn | Keychain/session repository |
| Khôi phục sau process termination | Saved state có điều kiện + repository | Scene restoration có điều kiện + repository |

Với Flutter, React Native hoặc Kotlin Multiplatform, có thể chia sẻ **route schema, domain state, event, validation và thuật toán idempotency**, nhưng không được giả định Android task stack và iOS scene stack tương đương. Deep link adapter, OS permissions, background scheduler và state restoration vẫn cần kiểm thử native theo thiết bị/OS.

**Mức độ hoàn thành khi phát hành:** một ứng dụng mở đúng route trên emulator Android không có nghĩa iOS Universal Links, scene restoration hoặc background upload hoạt động đúng. Lập ma trận test riêng cho từng nền tảng với dữ liệu nghiệp vụ giống nhau và kết quả kỳ vọng tương thích.

## 19. Những lỗi phổ biến khiến test phục hồi “xanh giả”

| Lỗi | Vì sao kết quả sai | Cách sửa |
| --- | --- | --- |
| Coi `ActivityScenario.recreate()` là process death | Process/RAM có thể vẫn còn | Kiểm thử OS kill thực và xác nhận PID |
| Coi `force-stop` giống low-memory kill | Package stopped ảnh hưởng khởi chạy nền | Tách test startup từ stopped và process death |
| Bắn deep link mới khi muốn test Recents restore | Đổi input làm route khác | Quay lại task **không** có Intent mới |
| Chỉ assert screen có chữ “Đơn hàng” | Có thể đang ở sai ID | Assert route ID, data ID và account |
| Giữ toàn bộ bản nháp trong Bundle | Không bền vững, có giới hạn kích thước | Commit vào repository nếu phải giữ |
| Tin ViewModel singleton sống qua process death | Mất object và callback | Tạo lại, đọc repository |
| Vừa tự navigate vừa `handleDeepLink` | Tạo stack trùng | Một navigation owner |
| Dùng `onCreate` để Submit | Submit chạy lại khi recreate | Event nghiệp vụ có idempotency |
| Tin token cũ trong RAM | Hết hạn/thu hồi quyền | Re-auth và authorize trước render |
| Chỉ kiểm tra App Link bằng `-p package` | Không kiểm tra resolver thực | Implicit Intent + domain verification |
| Không kiểm tra PendingIntent uniqueness | Notification đơn A mở nhầm B | Thiết kế identity/flags có test |
| Bỏ qua callback trả muộn | Đơn 73 ghi đè UI của 91 | Đối chiếu request ID/active route |
| Coi WorkManager enqueue là server ACK | Hiển thị gửi thành công giả | Chờ ACK lưu vào repository |
| Hard-code sleep để đợi app mở | Flaky theo CPU/mạng | Idling, fake, điều kiện state rõ |
| Tin sandbox tách dữ liệu theo account | Người khác trong cùng app xem cache sai | Scope theo account, authorization |

## 20. Checklist nghiệm thu và câu hỏi tự kiểm tra

### Checklist trước khi phát hành

- [ ] Đã định nghĩa chính sách root/cold launcher, external link mới và restored task.
- [ ] Đã phân biệt rõ Activity recreate, OS process death, force-stop, crash và xóa dữ liệu.
- [ ] Không suy ra external Intent mới từ việc Activity còn giữ Intent gốc khi recreate.
- [ ] Saved destination chỉ được khôi phục khi hợp lệ và phù hợp account hiện hành.
- [ ] Route, argument, quyền, dữ liệu, Back/Up và pending destination có test.
- [ ] Parser URI có allowlist; App Links được kiểm chứng bằng implicit Intent trên bản ký đúng.
- [ ] Không có hai handler cùng navigate hoặc Submit cho một sự kiện.
- [ ] State UI nhỏ có save/restore phù hợp; domain state được lưu trong DB/file/backend.
- [ ] Local commit/outbox và ACK server là các mốc riêng; WorkManager không được coi là ACK.
- [ ] Retry giữ operation ID để tránh xử lý trùng sau timeout, recreation hoặc process death.
- [ ] Test OS kill thực có bằng chứng PID đã mất, không dùng force-stop thay thế.
- [ ] Có fallback khi saved state không có, graph thay đổi hoặc dữ liệu bị xóa/không còn quyền.
- [ ] Không lộ cache của account cũ trong một frame khi phục hồi màn hình.
- [ ] Đã test notification identity, deep link lặp và kết quả request đến muộn.
- [ ] Ma trận ghi thiết bị/API/targetSdk/signing, mạng, nguồn mở và trạng thái session.
- [ ] Nếu xây iOS/đa nền tảng, có test tương ứng cho URL/scene restoration và background của từng OS.

### Tự kiểm tra

1. Cold start từ launcher có bắt buộc hiển thị Home trong mọi tình huống không?
2. Vì sao Activity được recreate có thể chứa Intent cũ mà không phải user vừa mở link mới?
3. `ActivityScenario.recreate()` có chứng minh process death không?
4. `force-stop` có thể thay cho mô phỏng OS kill do thiếu RAM không?
5. Khi có link mới đơn 91 nhưng saved route cũ đơn 73, chính sách nên xử lý thế nào?
6. Vì sao `SavedStateHandle` không thể dùng làm kho outbox đáng tin cậy?
7. Nếu server đã nhận `op-73` nhưng response timeout, thử lại có nên tạo ID mới không?
8. Đúng route đơn 73 nhưng user B không có quyền: màn hình nên phản ứng thế nào?
9. Vì sao bắn URL với tham số `-p com.example.delivery` không chứng minh App Links verified?
10. Khi OS kill process, Back history có luôn được khôi phục đầy đủ không?

**Đáp án định hướng:** (1) Không, nguồn Intent và hợp đồng restoration quyết định; (2) recreate có thể dùng Intent đã lưu, không phải event mới; (3) không; (4) không, stopped state khác; (5) nhận link mới theo policy và authorize, không bị state cũ overwrite; (6) saved state có giới hạn/điều kiện, outbox phải persist; (7) không, giữ ID và đối chiếu server; (8) chặn, không lộ cache; (9) vì ép handler không thử resolver/domain verification; (10) không bảo đảm, phải có fallback.

**Kết luận:** kiểm tra điều hướng sau **process death hoặc khởi chạy lạnh** không phải chỉ nhìn xem app có mở được một màn hình. Một phép thử có giá trị phải chứng minh **đúng nguồn mở, đúng route và history, đúng phiên/quyền, đúng dữ liệu được lưu và không phát lại side effect nghiệp vụ**. Khi có một route policy rõ, SavedStateHandle chỉ giữ state nhỏ, repository/outbox làm nguồn sự thật và quy trình test phân biệt OS kill với force-stop, ứng dụng Android có thể phục hồi an toàn sau gián đoạn mà không mất hoặc nhân đôi công việc.

