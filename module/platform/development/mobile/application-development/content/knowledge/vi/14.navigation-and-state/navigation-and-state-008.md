# Xử lý nhiều điểm vào từ thông báo, widget và liên kết ngoài

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **điểm vào ứng dụng** (*entry point*) với **màn hình đích** (*destination*) và với **sự kiện nghiệp vụ**; giải thích vì sao cùng một màn hình có thể được mở qua nhiều nguồn.
2. Thiết kế **bộ điều phối điều hướng** (*entry router*) tiếp nhận thông báo, widget, Android App Links, iOS Universal Links và custom URL schemes theo một hợp đồng chung.
3. Xử lý ứng dụng đang chạy, ở nền, **cold start**, được hệ điều hành tạo lại, đăng nhập chưa sẵn sàng và nhiều cửa sổ/scene mà không mất yêu cầu điều hướng.
4. Triển khai những đường vào điển hình bằng **Kotlin/Android** (Intent, PendingIntent, AppWidgetProvider, Navigation) và **Swift/iOS** (SwiftUI onOpenURL, UNUserNotificationCenterDelegate, WidgetKit).
5. Kiểm tra **scheme, host, path, ID, phiên, quyền dữ liệu và độ mới**; không coi payload của thông báo hay URL là nguồn cấp quyền.
6. Giữ **back stack, state của biểu mẫu, bản nháp ngoại tuyến và ý định chưa xử lý** nhất quán khi người dùng mở nội dung từ bên ngoài.
7. Chống xử lý trùng hoặc mất thao tác, phân biệt yêu cầu “mở màn hình” với lệnh ghi dữ liệu, và viết ma trận kiểm thử nhiều nguồn/many launch states.
8. Đánh giá những điểm cần xử lý riêng ở Android/iOS ngay cả khi ứng dụng dùng Flutter, React Native hoặc Kotlin Multiplatform.

**Bối cảnh module:** Ứng dụng di động phục vụ nhân viên hiện trường tên **FieldReports** có danh sách biên bản, biên bản chi tiết và tác vụ chờ đồng bộ. Người dùng có thể mở cùng biên bản **R-104** từ thông báo nhắc việc, widget màn hình chính hoặc đường dẫn HTTPS gửi qua tin nhắn. Khi đó, yêu cầu của sản phẩm không chỉ là “điều hướng tới R-104”, mà còn phải kiểm tra người dùng hiện tại có quyền xem R-104 không, bản nháp đang mở có thay đổi chưa lưu không, ứng dụng đang ở trạng thái nào và điều gì xảy ra khi không có mạng.

## 1. Một điểm đến, nhiều điểm vào

Giả sử màn hình chi tiết **ReportDetail(R-104)** có thể được mở bằng năm đường:

1. Người dùng mở ứng dụng từ launcher rồi chọn R-104 trong danh sách.
2. Người dùng chạm **push notification** có nội dung nhắc xem R-104.
3. Người dùng chạm **widget** hiển thị biên bản gần nhất.
4. Người dùng nhấn **https://reports.example.org/reports/R-104** từ email hoặc trình duyệt.
5. Người dùng quay về ứng dụng qua **Recents** trong khi trước đó đang xem R-104.

Cả năm đường không tạo ra cùng một callback hệ điều hành. Nhưng chúng cần đạt một **kết quả nghiệp vụ tương thích**: mở đúng biên bản cho đúng tài khoản, với trạng thái mới nhất có thể xác minh.

| Điểm vào | Android thường dùng | iOS thường dùng | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| Launcher | Launcher Intent/Activity/task | App/Scene lifecycle | Tiếp tục công việc cũ hay mở trang chủ? |
| Notification tap | PendingIntent → Activity/deep link | UNUserNotificationCenterDelegate → route | Notification có còn hợp lệ và được phép xem? |
| Widget tap | App Widget RemoteViews/Glance → PendingIntent | WidgetKit widgetURL hoặc Link | Widget hiển thị dữ liệu có thể cũ không? |
| HTTPS link | Verified Android App Link | Universal Link/Associated Domains | Host/path đã xác minh, route có hợp lệ? |
| Custom scheme | Intent filter scheme riêng | URL Types/Open URL | App khác có thể gửi payload giả không? |
| Share/Open with | ACTION_SEND/ACTION_VIEW, content URI | Share extension/document/URL entry | File/URI có quyền truy cập và loại dữ liệu đúng? |
| Recents/multi-window | Task/back stack, Activity lifecycle | Scene/window lifecycle | Có instance/màn hình đang sống cần giữ không? |

**Quy tắc:** Điểm vào chỉ cung cấp **ý định hoặc địa chỉ cần xem xét**. Nó không tự chứng minh đăng nhập thành công, quyền truy cập hợp lệ, dữ liệu đã tải xong hoặc thao tác nghiệp vụ đã được thực hiện.

### 1.1. Thông báo nội bộ và thông báo hệ thống

Đặc biệt trên iOS, cần phân biệt:

- **NotificationCenter của Foundation:** cơ chế broadcast event trong ứng dụng.
- **UNUserNotificationCenter:** cơ chế iOS quản lý local/remote notification và phản hồi của người dùng.

Trên Android, cũng cần phân biệt:

- Một sự kiện dữ liệu trong repository/Flow;
- Một **notification** được đăng vào hệ thống qua NotificationManager;
- Một **PendingIntent** được người dùng kích hoạt qua notification.

Không nên để một notification nội bộ có tên “openReport” thực hiện việc điều hướng toàn cục không kiểm soát.

## 2. Kiến trúc tổng quát: chuẩn hóa tất cả thành RouteRequest

Các đường vào platform-specific nên được xử lý ở một lớp **adapter** mỏng, sau đó chuyển thành một kiểu yêu cầu điều hướng có cấu trúc.

```mermaid
flowchart TD
    N["Notification tap"] --> A["Android/iOS entry adapters"]
    W["Widget tap"] --> A
    L["App Link / Universal Link"] --> A
    S["Share / shortcut / khác"] --> A
    A --> P["Parse + validate<br/>giảm dữ liệu về typed route"]
    P --> Q["Entry router / pending requests"]
    Q --> READY{"App, scene và session<br/>đã sẵn sàng?"}
    READY -- "Chưa" --> HOLD["Lưu ý định chờ theo scope<br/>không tự thao tác nghiệp vụ"]
    READY -- "Rồi" --> AUTH["Kiểm tra account + quyền<br/>và lấy state từ repository"]
    HOLD --> READY
    AUTH --> DRAFT{"Có thay đổi chưa lưu<br/>ở màn hình hiện tại?"}
    DRAFT -- "Có" --> PROMPT["Xin quyết định: lưu bản nháp,<br/>bỏ thay đổi hoặc ở lại"]
    DRAFT -- "Không" --> NAV["Navigation controller/stack"]
    PROMPT --> NAV
    NAV --> VIEW["Màn hình đích<br/>hiển thị dữ liệu thật"]
```

Một bộ điều phối tốt nên tách các nhiệm vụ:

1. **Ingress:** nhận dữ liệu từ OS/SDK.
2. **Parsing:** đọc loại route, ID và tham số tối thiểu.
3. **Validation:** kiểm tra host/scheme, schema route, danh tính, quyền, phiên.
4. **Readiness:** quyết định có thể điều hướng ngay không, hoặc phải đợi login/onboarding/repository.
5. **Navigation:** mở một destination theo đúng back stack và scene.
6. **Reconciliation:** kiểm tra nội dung đích còn tồn tại/được phép và đối chiếu trạng thái ngoại tuyến.
7. **Telemetry:** ghi nhận nguồn và kết quả bằng dữ liệu an toàn, không log token/payload.

**Không tạo một router làm hết mọi việc** như đọc Keychain, xác thực server, chụp ảnh, ghi database và hiển thị dialog. Router điều phối các service/use case có hợp đồng riêng.

## 3. Hợp đồng chung cho Route và EntryRequest

Hãy tách **route** khỏi **nguồn gọi**.

```text
AppRoute
  - Home
  - Inbox
  - ReportDetail(reportId)
  - ReportDraft(draftId)
  - Settings(section)

EntrySource
  - Launcher
  - Notification
  - Widget
  - VerifiedWebLink
  - CustomScheme
  - ShareExtension

EntryRequest
  route: AppRoute
  source: EntrySource
  eventId: optional identifier
  receivedAt: timestamp
  expectedAccountId: optional
  sceneHint: optional
```

**Route** cho biết cần mở nội dung nào. **EntrySource** cho biết dữ liệu đến từ đâu để áp dụng quy tắc nhận vào và thu thập telemetry an toàn. **eventId** có thể giúp chống xử lý trùng một lần giao sự kiện; nó không phải định danh bản ghi để kiểm tra quyền.

### 3.1. Route phải có dữ liệu vừa đủ

| Thuộc tính | Có nên truyền từ điểm vào? | Lý do |
| --- | --- | --- |
| `reportId` | Có, nếu chỉ là định danh và đã được đánh giá | Dùng để tải lại từ nguồn chân lý |
| `accountHint` | Có thể, dưới dạng hint không đáng tin | Giúp phát hiện phiên không khớp, không tự cấp quyền |
| `tab` hoặc bộ lọc màn hình | Có, khi nằm trong allowlist | Điều chỉnh UI mà không mang payload lớn |
| `accessToken`/refreshToken | **Không** | Không đặt secret trong URL, Intent extras hoặc widget data |
| Nội dung đầy đủ của biên bản | Thường **không** | Có thể cũ, nhạy cảm, kích thước lớn |
| Lệnh “xóa biên bản ngay” | **Không trực tiếp thực thi** | Hành động phá hủy phải qua xác thực, quyền và xác nhận |
| `eventId` | Có nếu hệ thống/ứng dụng sinh và kiểm soát | Giúp phân biệt callback lặp với tương tác mới |

**Ví dụ URL hợp lý:** `https://reports.example.org/reports/R-104`.

**Ví dụ URL cần tránh:** `https://reports.example.org/open?token=SECRET&report_json=...`.

### 3.2. Tách sự kiện mở khỏi side effect

Một yêu cầu mở màn hình có thể được nhận lại khi Activity/scene tạo lại. Điều hướng cần có cơ chế chống lặp, nhưng **không được** dùng cùng callback này để tự động:

- Tạo bản ghi mới;
- Chấp thuận một thanh toán;
- Xóa dữ liệu;
- Gửi bản nháp lên server;
- Đổi tài khoản;
- Đánh dấu đã đồng bộ.

Nếu widget có **nút hành động tương tác thật**, đó là một hợp đồng **action/command** riêng, cần xác thực, idempotency và quyền, không thể coi là route “mở màn hình”.

## 4. Trạng thái khởi chạy quyết định cách tiếp nhận

Cùng một notification tap có thể gặp những tình huống:

| App state | Vấn đề | Hành vi mong muốn |
| --- | --- | --- |
| **Foreground** | Đã có một màn hình hiển thị | Điều phối với navigation hiện tại, tránh duplicate destination |
| **Background, process còn sống** | App/scene resume, có navigation state | Giữ back stack hợp lý và sử dụng state hiện hành |
| **Cold start** | Router, session và database chưa sẵn sàng | Nhận intent sớm, giữ request chờ, khởi tạo rồi xử lý |
| **Process được tái tạo** | Mất biến RAM, có thể có saved state | Tái tạo UI từ storage, tránh xử lý Intent cũ như sự kiện mới |
| **Đang đăng nhập** | Chưa có session hợp lệ | Chờ sau login, xác minh lại quyền |
| **Đang mở bản nháp chưa lưu** | Navigation mới có thể làm mất form | Hỏi người dùng hoặc lưu nháp theo chính sách |
| **Offline** | Chưa truy cập backend được | Dùng local cache được phép hoặc hiển thị chưa thể tải |
| **Nhiều cửa sổ/scene** | Có thể có hơn một navigation stack | Chọn scene đích và tránh thao tác sai cửa sổ |
| **Tài khoản đã đổi** | URL/notification cũ có thể thuộc user A | Không cho B xem dữ liệu A |

Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: URL/payload không hợp lệ
    Received --> Waiting: Chưa sẵn sàng
    Received --> Checking: Sẵn sàng
    Waiting --> Checking: Khởi tạo/login hoàn tất
    Waiting --> Expired: Hết hiệu lực/hủy
    Checking --> Forbidden: Không có quyền
    Checking --> AwaitingChoice: Form chưa lưu
    Checking --> Navigating: Có quyền, không có chặn
    AwaitingChoice --> Navigating: Người dùng đồng ý
    AwaitingChoice --> Cancelled: Người dùng ở lại
    Navigating --> Handled: Đã mở đúng destination
    Handled --> [*]
    Rejected --> [*]
    Forbidden --> [*]
    Expired --> [*]
    Cancelled --> [*]
```

**Không xóa pending request ngay khi mới bắt đầu tải dữ liệu.** Nếu app chết giữa lúc login/khôi phục, yêu cầu có thể bị mất. Nhưng cũng không giữ token/URL nhạy cảm vô hạn. Chọn chính sách duy trì phù hợp với độ nhạy cảm và tính bền vững của từng loại yêu cầu.

## 5. Android: Intent là điểm tiếp nhận

Trên Android, nhiều điểm vào đến thông qua **Intent** gửi tới Activity. Đường callback phụ thuộc task, launch mode và flags:

- `onCreate(intent)` khi Android tạo Activity;
- `onNewIntent(intent)` khi một instance hiện có được giao Intent mới theo quy tắc phù hợp;
- `onStart/onResume` khi user trở lại task không nhất thiết mang Intent mới.

**Không** đặt toàn bộ xử lý link trong `onResume`: việc mở app từ Recents không có nghĩa có route mới.

### 5.1. Kotlin: Route type và parser an toàn

Ví dụ quy ước chỉ chấp nhận URL HTTPS của domain chính thức với path `/reports/{id}`.

```kotlin
import android.net.Uri

sealed interface AppRoute {
    data class ReportDetail(val reportId: String) : AppRoute
    object Inbox : AppRoute
}

fun parseReportLink(uri: Uri): AppRoute? {
    if (!uri.scheme.equals("https", ignoreCase = true)) {
        return null
    }
    if (!uri.host.equals("reports.example.org", ignoreCase = true)) {
        return null
    }
    if (uri.port != -1) {
        return null
    }

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "reports") {
        return null
    }

    val reportId = segments[1]
    if (!Regex("[A-Za-z0-9-]{1,64}").matches(reportId)) {
        return null
    }

    return AppRoute.ReportDetail(reportId)
}
```

**Các giới hạn cố ý:**

- Scheme và host được xác nhận, không chỉ tìm chuỗi `reports` ở bất cứ đâu trong URL.
- Path có đúng hai segment, ID có độ dài và ký tự cho phép.
- Query parameters không được dùng như nguồn quyền.
- Không mở file hệ thống hay thực thi lệnh từ URL.
- Sau parse **vẫn phải** kiểm tra session và quyền với repository/backend.

Đây là **parser mẫu**. Nếu hệ thống có ID dạng UUID, Unicode, nhiều phiên bản route hoặc query filters, cần thiết kế schema riêng và kiểm thử encoding, path traversal, URI normalization, URL quá dài.

### 5.2. Activity nhận ở onCreate và onNewIntent

```kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Khởi tạo UI, navigation và entry router.
        acceptIncomingIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptIncomingIntent(intent)
    }

    private fun acceptIncomingIntent(incoming: Intent?) {
        if (incoming?.action != Intent.ACTION_VIEW) return
        val url = incoming.data ?: return
        val route = parseReportLink(url) ?: return

        // Chuyển route tới entry router của ứng dụng.
        // Router kiểm tra initialization, session, quyền,
        // duplicate event, dirty draft và navigation stack.
        // Không gọi API ghi dữ liệu ngay tại đây.
    }
}
```

Đây là **sườn tích hợp**, chưa chứa NavController hay DI. Việc `onCreate` nhận lại Intent trong lúc Activity được tạo lại có thể làm route bị xử lý lần nữa. Cần một bộ điều phối biết phân biệt **pending request** và **navigation state đã khôi phục**, chứ không chỉ dùng onNewIntent để tránh lặp.

**setIntent(intent)** giúp các thành phần đọc `activity.intent` về sau thấy Intent mới nếu kiến trúc cần; nó không làm hệ thống tự xác thực URL hoặc tự navigate.

## 6. Android App Links: liên kết HTTPS đã xác minh

**Verified App Links** thêm một quan hệ xác minh giữa domain website và ứng dụng Android. Một web URL không tự trở thành App Link chỉ vì Manifest nhận ACTION_VIEW.

### 6.1. AndroidManifest.xml

Ví dụ khai báo đường dẫn thuộc domain ứng dụng kiểm soát:

```xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />

        <data
            android:scheme="https"
            android:host="reports.example.org"
            android:pathPrefix="/reports" />
    </intent-filter>
</activity>
```

**Ghi nhớ:**

- `android:exported="true"` cho phép Activity có intent filter này được gọi từ bên ngoài; cần coi dữ liệu Intent là **không đáng tin**.
- `android:autoVerify="true"` yêu cầu hệ thống thử xác minh liên kết website/app theo cơ chế được hỗ trợ.
- Domain phải xuất bản **Digital Asset Links** tại `https://reports.example.org/.well-known/assetlinks.json` với package name và dấu vân tay chứng chỉ ký app phù hợp.
- Nếu chưa có cấu hình website/tệp xác minh hợp lệ, link có thể mở trình duyệt hoặc được người dùng phân giải theo chính sách OS.
- Một intent filter pathPrefix chỉ giới hạn **tuyến nhận Intent**, không thay thế parser và phân quyền bên trong.

Chứng chỉ ký **debug** và **release** có thể khác nhau; tệp Digital Asset Links phải khớp môi trường cần kiểm thử. Cấu hình nhiều subdomain, redirects, dynamic link rules và chính sách Android theo phiên bản cần được đối chiếu với tài liệu hiện hành.

### 6.2. So sánh App Link và custom scheme

| Thuộc tính | Verified App Link | Custom scheme |
| --- | --- | --- |
| Dạng | `https://reports.example.org/reports/R-104` | `fieldreports://report/R-104` |
| Xác minh quyền sở hữu domain | Có, bằng website association | Không có xác minh domain tương đương |
| Không cài app | Có URL HTTPS dùng trên web | Thường không mở được nội dung qua browser |
| Khả năng app khác đăng ký cùng scheme | URL HTTPS có verification/OS rules | Scheme riêng có thể bị app khác tranh chấp |
| Nguồn tin cậy cho quyền dữ liệu | **Không**, vẫn cần auth | **Không**, vẫn cần auth |
| Thường ưu tiên cho link chia sẻ | Có | Chỉ khi SDK/tích hợp đòi hỏi |

Khi cần chia sẻ đường dẫn biên bản qua email/chat, **HTTPS App Link** thường thuận tiện hơn, có fallback về web. Custom scheme có thể hữu ích cho một số SDK OAuth/integration, nhưng phải kiểm chứng state/nonce/PKCE và không xem callback scheme là bằng chứng xác thực.

### 6.3. Kiểm tra App Links

Một số lệnh hữu ích trên thiết bị Android có ADB:

```bash
# Quan sát trạng thái domain verification.
adb shell pm get-app-links org.example.fieldreports

# Thử mở link bằng resolver của hệ thống.
adb shell am start -W -a android.intent.action.VIEW \
  -d "https://reports.example.org/reports/R-104"

# Lệnh thứ hai ép đích ứng dụng để thử parser/router
# nhưng không chứng minh domain verification đã thành công:
adb shell am start -W -a android.intent.action.VIEW \
  -d "https://reports.example.org/reports/R-104" \
  org.example.fieldreports
```

Đường thoát dòng `\` ở trên phù hợp shell POSIX; trên Windows CMD/PowerShell nên để lệnh một dòng hoặc dùng cú pháp nối dòng của shell tương ứng.

**Chỉ ra đúng điều kiện test:** Khi ép package name, bạn đang thử **ứng dụng xử lý Intent**, không phải OS tự chọn ứng dụng nhờ verification. Cần kiểm thử cả hai.

## 7. Android: notification tap và PendingIntent

Khi xây notification, ứng dụng thường đặt một **PendingIntent** làm nội dung hành động. Người dùng chạm notification, OS kích hoạt PendingIntent và mở Activity hoặc route được định nghĩa.

### 7.1. Ví dụ tạo PendingIntent mở báo cáo

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

fun reportPendingIntent(
    context: Context,
    reportId: String,
    requestCode: Int
): PendingIntent {
    val url = Uri.parse(
        "https://reports.example.org/reports/${Uri.encode(reportId)}"
    )

    val launch = Intent(context, MainActivity::class.java).apply {
        action = Intent.ACTION_VIEW
        data = url
    }

    return PendingIntent.getActivity(
        context,
        requestCode,
        launch,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

**Giới hạn:** `MainActivity` trong ví dụ là Activity thực tế của app; `requestCode` phải được quản lý sao cho các PendingIntent cần phân biệt không vô tình ghi đè nhau. Khi tạo notification, cần thiết lập channel và quyền `POST_NOTIFICATIONS` theo mức Android/target thích hợp.

### 7.2. Vì sao data URI quan trọng?

Đối với cơ chế so khớp identity của PendingIntent, **Intent extras không phải lúc nào cũng dùng để phân biệt các PendingIntent**. Hai PendingIntent có cùng action/data/component và request code có thể được coi là một identity, khiến notification cũ mở ID mới khi update.

Để giảm rủi ro:

- Dùng **data URI có route ID** khi hợp đồng cho phép;
- Chọn requestCode/identity hợp lý;
- Không nhét secret vào data URI hoặc extras;
- Dùng flags đúng mục đích (`FLAG_UPDATE_CURRENT`, `FLAG_IMMUTABLE` khi phù hợp);
- Kiểm thử nhiều notification còn tồn tại cùng lúc.

**Không nghĩ FLAG_IMMUTABLE nghĩa PendingIntent không thể được chính app cập nhật.** Flag này chủ yếu kiểm soát khả năng bên nhận sửa các trường của Intent theo cơ chế API; cách app tạo/cập nhật PendingIntent vẫn có hợp đồng riêng.

### 7.3. Tap và nhận push là hai sự kiện khác nhau

- **Nhận push/đăng notification:** app hoặc hệ thống xử lý payload và quyết định có hiển thị notification theo quyền/policy.
- **Người dùng chạm notification:** PendingIntent được kích hoạt, rồi yêu cầu điều hướng đi vào router.

Đừng tự mở màn hình vì app vừa nhận silent/data push trong background. Người dùng có thể không tương tác, và OS có thể trì hoãn việc xử lý nền.

### 7.4. Notification actions không luôn là navigation

Ví dụ thông báo có nút **“Đánh dấu đã xong”**. Nếu nút này thao tác dữ liệu trực tiếp qua BroadcastReceiver/Service, đó là **command**. Phải kiểm tra session, quyền, tính lặp và storage. Không chỉ dùng chuỗi action trong Intent để đánh dấu một việc đã hoàn thành.

### 7.5. Back stack của notification

Khi tap notification, hành vi Back phụ thuộc cách bạn tạo navigation task. Android có các cơ chế như **Navigation component deep links**, **NavDeepLinkBuilder**, **TaskStackBuilder** và Intent flags.

- Một deep link mở màn hình con nên cho người dùng đường quay về hợp lý.
- Không tự thêm `CLEAR_TASK` hoặc `NEW_TASK` bừa bãi cho mọi notification.
- Một app dùng **single-Activity + Navigation** có thể cần chiến lược khác với app nhiều Activity.
- Cần phân biệt **Back, Up, Home và Recents**.

Mục tiêu không chỉ là mở đúng R-104 mà còn giữ hoặc dựng back stack đúng ý nghĩa khi người dùng ấn Back.

## 8. Android App Widget: widget không phải một Activity thu nhỏ

**App Widget** thường hiển thị giao diện giới hạn do hệ thống launcher quản lý. Với RemoteViews, người dùng chạm một phần widget và hệ thống thực thi **PendingIntent**.

### 8.1. Ví dụ Kotlin cho widget RemoteViews

```kotlin
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.RemoteViews

fun updateReportWidget(
    context: Context,
    manager: AppWidgetManager,
    appWidgetId: Int,
    reportId: String
) {
    val url = Uri.parse(
        "https://reports.example.org/reports/${Uri.encode(reportId)}"
    )

    val intent = Intent(context, MainActivity::class.java).apply {
        action = Intent.ACTION_VIEW
        data = url
    }

    val pending = PendingIntent.getActivity(
        context,
        appWidgetId,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )

    val views = RemoteViews(
        context.packageName,
        R.layout.widget_recent_report
    )

    views.setOnClickPendingIntent(R.id.openReport, pending)
    manager.updateAppWidget(appWidgetId, views)
}
```

**Các giả định:** Layout widget có `R.id.openReport`; app cung cấp MainActivity, AppWidgetProvider và metadata widget đúng chuẩn; reportId đã được chọn từ nguồn có thẩm quyền khi dựng widget. Đoạn trên minh họa click routing, không phải widget hoàn chỉnh.

### 8.2. Collection widgets có cơ chế riêng

Với widget chứa các hàng kiểu collection (ví dụ ListView), `setOnClickPendingIntent` cho từng item **không phải** mô hình áp dụng giống button đơn. Android cung cấp **setPendingIntentTemplate** kết hợp **setOnClickFillInIntent** để các item có hành động khác nhau theo API RemoteViews.

Không xây một widget danh sách 100 biên bản bằng cách gắn cùng PendingIntent rồi chỉ thay extras mà không kiểm tra cơ chế nhận dạng. Cần đọc chính xác documentation của loại collection được dùng.

### 8.3. Jetpack Glance

**Jetpack Glance** cho phép viết widget Android theo API khai báo kiểu Compose nhưng vẫn tuân theo các giới hạn và lifecycle của **App Widgets**.

- Đường mở Activity có thể dùng Glance action APIs tương ứng như actionStartActivity.
- Không copy trực tiếp code Android View `setOnClickListener` vào Glance.
- Dữ liệu widget có thể được OS cập nhật theo lịch khác UI chính.
- Khi nhấn widget, ứng dụng phải tải lại dữ liệu và kiểm tra session, không tin snapshot widget là bản ghi mới nhất.

### 8.4. Widget có thể còn sau logout

Một widget có thể tồn tại trên home screen dù người dùng vừa đăng xuất. Vì vậy:

1. Không hiển thị dữ liệu nhạy cảm ở widget khi người dùng không còn quyền.
2. Khi logout, làm mới/ẩn dữ liệu widget theo policy.
3. Khi widget được chạm, router **bắt buộc** kiểm tra session hiện hành.
4. Nếu báo cáo không còn quyền, hiển thị màn hình login hoặc “Không thể truy cập”, không tự mở cache của user A cho B.

Đường dẫn hiển thị trên widget chỉ là **đề xuất điểm đến**; nội dung có thẩm quyền phải được lấy lại khi ứng dụng mở.

## 9. Android Navigation và Back stack

### 9.1. Navigation component và deep link

Ứng dụng dùng Navigation Component có thể định nghĩa **deep link destinations** và mở bằng PendingIntent/NavDeepLinkBuilder; framework cung cấp các quy tắc back stack theo loại link và cờ Intent.

Ví dụ ở mức ý tưởng:

```text
Một Activity:
  MainActivity
    NavHost
      Home
      ReportList
      ReportDetail(reportId)
      Settings
```

Khi nhận route `ReportDetail(R-104)`:

1. Router chờ NavHost được khởi tạo.
2. Xác thực và tải trạng thái cần thiết.
3. Nếu màn hình hiện tại đã đúng destination + reportId, có thể cập nhật thay vì push duplicate.
4. Nếu mở từ notification, áp dụng back stack theo UX của sản phẩm.
5. Nếu đang sửa một bản nháp chưa lưu, giải quyết lựa chọn người dùng trước khi rời màn hình.

### 9.2. launchSingleTop không phải phép chữa mọi duplicate event

Một tùy chọn như **launchSingleTop** của navigation có thể tránh thêm một đích trùng ở đỉnh stack trong điều kiện phù hợp, nhưng:

- Không tự kiểm tra dữ liệu từ Intent;
- Không ngăn một lệnh API ghi bị gọi lại;
- Không bảo đảm cùng route ở tầng sâu khác của stack được tái sử dụng;
- Không xử lý dirty draft hay account switching.

Dùng nó trong chiến lược điều hướng, không như thay thế bộ điều phối.

### 9.3. Tôn trọng Up và Back

| Đường vào | UX Back nên xem xét |
| --- | --- |
| Từ danh sách nội bộ | Back về danh sách |
| Từ notification cold start | Back về màn hình cha hợp lý hoặc task theo quy tắc app |
| Từ external link của app khác | Back theo hợp đồng task, có thể về app nguồn |
| Từ widget | Back về không gian ứng dụng phù hợp |
| Từ multi-window | Không vô tình đóng cửa sổ khác hoặc xóa task đang làm |

**Không có một quy tắc duy nhất** cho mọi app. Đội cần ghi rõ quyết định UX và test trên hệ điều hành/Navigation phiên bản mục tiêu. Các flag như `FLAG_ACTIVITY_NEW_TASK`, `FLAG_ACTIVITY_CLEAR_TOP`, `FLAG_ACTIVITY_CLEAR_TASK` và launchMode ảnh hưởng sâu tới back stack; chỉ dùng khi hiểu hệ quả.

## 10. Android: nhận yêu cầu khi login/navigation chưa sẵn sàng

Cold start có thể khiến Intent đến trước khi:

- Dependency injection hoàn tất;
- SessionStore đọc xong thông tin đăng nhập;
- Local database mở xong;
- NavController/graph dựng xong;
- Permission hoặc profile được xác minh.

**Không** dùng `Thread.sleep` để đợi UI hoặc cố navigate khi NavHost chưa tồn tại.

### 10.1. Pending route và trạng thái chờ

```text
Received(R-104, notification)
    ↓
Parsed and validated
    ↓
WaitingForInitialization
    ↓
WaitingForSession (nếu chưa có tài khoản)
    ↓
CheckingAuthorization
    ↓
CheckingDirtyDraft
    ↓
Navigating
    ↓
Handled
```

Một route pending có thể được giữ trong app-level router khi process còn sống và, nếu yêu cầu sản phẩm đòi phục hồi, lưu **metadata tối thiểu** bằng cơ chế phù hợp. Không lưu access token hoặc nội dung nhạy cảm vào SavedStateHandle/Intent để khôi phục.

### 10.2. Process death không đơn giản là app mất mọi dữ liệu

Nếu Android kết thúc process khi app ở nền:

- Task/back stack có thể còn được hệ thống ghi nhận.
- Activity/NavHost có thể được tái tạo.
- Data chỉ nằm trong singleton RAM có thể mất.
- `SavedStateHandle`/UI saved state có thể hỗ trợ phần trạng thái nhỏ, trong các điều kiện hệ thống cho phép.
- Database và kho tệp đã commit mới thích hợp cho dữ liệu nghiệp vụ bền vững.

Vì vậy khi tái tạo, router cần phân biệt **route mới do người dùng vừa mở** và **route đã từng mở nhưng được phục hồi**. Không để `onCreate` tự gửi lại lệnh ghi chỉ vì có URL trong Intent cũ.

## 11. iOS Universal Links: website và app được liên kết

**Universal Links** là URL HTTPS cho phép iOS mở ứng dụng đã liên kết domain, đồng thời vẫn có nội dung web khi ứng dụng chưa cài hoặc hệ thống quyết định mở web.

Khác với custom URL scheme, Universal Links đòi quan hệ **Associated Domains** giữa website và app.

### 11.1. Cấu hình cấp cao

Một cấu hình điển hình gồm:

1. Bật **Associated Domains** capability cho app target.
2. Khai báo entitlement như `applinks:reports.example.org`.
3. Website phục vụ tệp **apple-app-site-association** tại đường dẫn được Apple quy định, ví dụ `https://reports.example.org/.well-known/apple-app-site-association`.
4. Khai báo app ID và quy tắc đường dẫn hợp lệ trong association file.
5. Kiểm tra trên thiết bị thật và từ các ứng dụng nguồn hỗ trợ Universal Links.

Tệp `apple-app-site-association` **không có đuôi `.json`**, dù nội dung được biểu diễn dưới dạng JSON. Website cần HTTPS/cấu hình phục vụ đúng, không dùng redirect không được phép trong đường tải association.

Apple có cơ chế phân phối/cache association; vì vậy **sửa tệp trên server không có nghĩa thiết bị sẽ nhìn thấy cấu hình mới ngay lập tức**. Khi debug phải tách lỗi association với lỗi route parser của ứng dụng.

### 11.2. Universal Link không phải bằng chứng cấp quyền

Ngay cả khi iOS đã xác minh website/app:

- URL có thể được chia sẻ cho người dùng khác;
- ID có thể thuộc tài khoản cũ;
- Biên bản có thể bị xóa hoặc thu hồi quyền;
- Query parameter có thể bị sửa;
- App có thể chưa đăng nhập.

Universal Link chỉ giúp định tuyến. Sau đó **ứng dụng vẫn phải xác minh phiên và quyền đối tượng** như khi người dùng chọn từ danh sách nội bộ.

### 11.3. Custom URL scheme

Một ứng dụng có thể đăng ký scheme như `fieldreports://report/R-104`, nhưng **scheme riêng có thể bị ứng dụng khác đăng ký**, và các trường URL có thể được tạo tùy ý.

Dùng custom scheme khi tích hợp thực sự yêu cầu; không truyền secret qua URL. Với OAuth callback, tuân theo SDK/giao thức, kiểm tra **state, PKCE và redirect URI**; không dùng handler route báo cáo thông thường để tự coi OAuth đã thành công.

## 12. Swift: parse Universal Link thành route có kiểu

Ví dụ Swift chỉ chấp nhận `https://reports.example.org/reports/{id}`.

```swift
import Foundation

enum AppRoute: Hashable {
    case inbox
    case reportDetail(String)
}

func parseReportUniversalLink(_ url: URL) -> AppRoute? {
    guard let parts = URLComponents(
        url: url,
        resolvingAgainstBaseURL: false
    ) else {
        return nil
    }

    guard parts.scheme?.lowercased() == "https",
          parts.host?.lowercased() == "reports.example.org",
          parts.port == nil
    else {
        return nil
    }

    let segments = parts.path.split(separator: "/")
    guard segments.count == 2,
          segments[0] == "reports"
    else {
        return nil
    }

    let reportId = String(segments[1])
    guard reportId.range(
        of: "^[A-Za-z0-9-]{1,64}$",
        options: .regularExpression
    ) != nil else {
        return nil
    }

    return .reportDetail(reportId)
}
```

**Lưu ý:** Parser này cố ý nhỏ để minh họa. Route thật phải có quy tắc versioning, query parameter allowlist và kiểm thử URL encoding/Unicode nếu hệ thống cho phép. Không dùng query parameter `account` làm nguồn phân quyền; luôn tải dữ liệu từ repository/backend.

### 12.1. Chọn đường từ URL đến màn hình

```mermaid
flowchart TD
    URL["SwiftUI onOpenURL / UIKit openURL"] --> PARSE["parseReportUniversalLink"]
    PARSE --> ROUTER["App/Scene EntryRouter"]
    ROUTER --> SESSION{"Có session hợp lệ?"}
    SESSION -- "Không" --> LOGIN["Màn hình login + pending route"]
    SESSION -- "Có" --> PERM["Kiểm tra quyền report"]
    LOGIN --> PERM
    PERM --> NAV["NavigationStack hoặc UINavigationController"]
    NAV --> DETAIL["ReportDetailView/Controller"]
```

Cần quyết định **router thuộc scene nào**. Với iPad đa cửa sổ, không mặc định một singleton global có thể điều hướng mọi cửa sổ bằng cùng một navigation path.

## 13. SwiftUI: onOpenURL và NavigationStack

Trong SwiftUI App lifecycle, **onOpenURL** là một điểm tiếp nhận các URL mà hệ thống gửi tới scene phù hợp, bao gồm Universal Links và custom URLs theo cấu hình.

### 13.1. Ví dụ NavigationStack tối giản

```swift
import SwiftUI

struct RootScreen: View {
    @State private var path: [AppRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            Text("Trang chủ FieldReports")
                .navigationDestination(for: AppRoute.self) {
                    route in
                    switch route {
                    case .inbox:
                        Text("Hộp thư")
                    case .reportDetail(let reportID):
                        Text("Chi tiết biên bản \(reportID)")
                    }
                }
        }
        .onOpenURL { url in
            guard let route = parseReportUniversalLink(url) else {
                return
            }

            // Chỉ minh họa đường chuyển URL -> navigation.
            // Production phải đưa qua router có session,
            // authorization, dirty draft và deduplication.
            path.append(route)
        }
    }
}
```

Đây là **minh họa API SwiftUI**, chưa có repository hay auth. Đoạn `path.append` cố ý đơn giản để thấy đường truyền dữ liệu; **không nên dùng nguyên trạng để mở dữ liệu nhạy cảm** trong production.

### 13.2. onOpenURL so với onContinueUserActivity

- SwiftUI **onOpenURL** nhận URL vào scene theo API SwiftUI, bao gồm Universal Links.
- UIKit App/Scene lifecycle truyền Universal Links theo **NSUserActivity** có kiểu browsing web và các delegate method tương ứng.
- **onContinueUserActivity** thường dành cho những loại user activity khác như Handoff, theo hợp đồng SwiftUI.

**Không đăng ký cả hai chỉ để cố nhận lại cùng một Universal Link hai lần.** Nếu dự án kết hợp UIKit và SwiftUI, xác định nơi ingress chính rồi chuyển về cùng router, có cơ chế xử lý duplicate nếu thực sự có nhiều đường cùng hoạt động.

### 13.3. Path là state của scene

`NavigationStack(path:)` biểu diễn state điều hướng. Nếu app có nhiều scene, mỗi scene có thể có path riêng.

Khi user chạm link từ bên ngoài:

1. Hệ thống chọn/khởi tạo scene theo cấu hình và lifecycle.
2. Scene nhận URL.
3. Router/scene coordinator quyết định chuyển path nào.
4. Chỉ cập nhật path khi session/permission và lựa chọn form chưa lưu phù hợp.

Đừng cập nhật tất cả scene cùng lúc chỉ vì một singleton nhận event “open R-104”.

## 14. iOS: chạm notification với UNUserNotificationCenterDelegate

**UNUserNotificationCenterDelegate** nhận phản hồi người dùng đối với local/remote notification. Hai callback cần phân biệt:

| Callback | Vai trò |
| --- | --- |
| `willPresent` | Quyết định cách trình bày notification khi ứng dụng đang foreground |
| `didReceive response` | Xử lý người dùng chọn notification hoặc action của nó |

**Nhận notification** và **người dùng chạm** không phải cùng một sự kiện. Không tự điều hướng chỉ vì `willPresent` được gọi.

### 14.1. Delegate phải được gán sớm

Theo tài liệu Apple, ứng dụng nên gán `UNUserNotificationCenter.current().delegate` **trước khi hoàn tất launch**. Thuộc tính delegate của notification center là **weak**, nên ứng dụng phải có một owner giữ **strong reference** tới instance delegate.

```swift
import UIKit
import UserNotifications

final class NotificationEntryDelegate:
    NSObject, UNUserNotificationCenterDelegate {

    var onReportRequested: ((String) -> Void)?

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler:
            @escaping () -> Void
    ) {
        let info =
            response.notification.request.content.userInfo

        if response.actionIdentifier ==
            UNNotificationDefaultActionIdentifier,
           let reportId = info["reportId"] as? String {
            onReportRequested?(reportId)
        }

        // Chỉ xác nhận sau khi đã tiếp nhận yêu cầu
        // theo hợp đồng SDK; không đợi tải toàn bộ dữ liệu
        // hoặc giữ completion vô thời hạn.
        completionHandler()
    }
}
```

**Đây là ví dụ đường nhận phản hồi**, chưa cung cấp router/DI đầy đủ và chưa giải quyết actor isolation của mọi Swift/Xcode. Nếu callback đến ngoài main actor, chuyển **ID đã được kiểm tra** vào router @MainActor theo hợp đồng Swift Concurrency. Không cập nhật NavigationStack/UIKit trực tiếp trên thread không phù hợp.

### 14.2. Giữ delegate đủ lâu

```swift
import UIKit
import UserNotifications

final class AppDelegate: NSObject, UIApplicationDelegate {
    let notificationEntry = NotificationEntryDelegate()

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        UNUserNotificationCenter.current().delegate =
            notificationEntry

        // Kết nối callback tới entry router của app
        // qua DI/bridge phù hợp với SwiftUI hoặc UIKit.
        return true
    }
}
```

Trong SwiftUI App lifecycle, có thể tích hợp UIApplicationDelegate theo API thích hợp. Không tạo `NotificationEntryDelegate()` như biến cục bộ rồi chỉ gán vào weak delegate, vì nó có thể được giải phóng ngay.

### 14.3. Payload và quyền

Ví dụ notification mang:

```json
{
  "type": "report.reminder",
  "reportId": "R-104",
  "eventId": "evt-2048"
}
```

Payload trên chỉ là **dữ liệu điều hướng**. Nó không thể tự chứng minh user hiện tại có quyền R-104. Khi chạm:

1. Kiểm tra action identifier/category.
2. Parse ID trong allowlist.
3. Chuyển route tới router.
4. Nếu chưa đăng nhập, lưu route chờ rồi yêu cầu login.
5. Kiểm tra quyền khi session sẵn sàng.
6. Nếu report đã bị xóa/thu hồi quyền, hiển thị trạng thái an toàn.

Không đặt access token, nội dung báo cáo mật hoặc ảnh nhận dạng vào payload chỉ để giảm một lượt tải dữ liệu.

## 15. WidgetKit: dùng widgetURL và Link để mở đúng nội dung

WidgetKit hiển thị một snapshot/timeline do hệ thống quản lý. Khi chạm một phần hỗ trợ mở app, widget có thể truyền URL tới ứng dụng.

### 15.1. Ví dụ SwiftUI cho widget

```swift
import SwiftUI
import WidgetKit

struct RecentReportWidgetView: View {
    let reportId: String

    private var reportURL: URL? {
        var parts = URLComponents()
        parts.scheme = "https"
        parts.host = "reports.example.org"
        parts.path = "/reports/\(reportId)"
        return parts.url
    }

    var body: some View {
        VStack(alignment: .leading) {
            Text("Biên bản gần nhất")
                .font(.headline)

            Text(reportId)
                .font(.subheadline)
        }
        .widgetURL(reportURL)
    }
}
```

**Giới hạn:**

- Đây là **widget content view**, chưa bao gồm TimelineProvider/AppIntentTimelineProvider, WidgetConfiguration, entry, extension target hay dữ liệu từ App Group.
- `reportId` phải được validate/canonicalize trước khi đưa vào path.
- Không hiển thị nội dung nhạy cảm hoặc token trong widget khi policy không cho phép, đặc biệt với widget trên Lock Screen.
- `.widgetURL` đặt URL cho hành động mở app từ widget; app tiếp nhận bằng đường URL tương ứng, ví dụ SwiftUI `onOpenURL`.

### 15.2. Một widget, nhiều đích

Với kích thước widget hỗ trợ nhiều vùng tương tác, WidgetKit cung cấp **Link** tới các URL khác nhau. Một widget có thể dùng widgetURL làm đích mặc định và Link cho các vùng cụ thể; phải xem quy tắc của từng **widget family** và phiên bản iOS.

**Không gắn nhiều widgetURL trong cùng cây view một cách tùy tiện**. Tài liệu Apple nêu nhiều widgetURL có thể dẫn tới hành vi không xác định.

### 15.3. Interactive widgets không giống deep links

Các bản iOS hỗ trợ interactive widgets có thể chạy **AppIntent** từ Button/Toggle trong widget, không cần mở toàn bộ ứng dụng trong một số điều kiện.

Phân biệt:

- **Link/widgetURL:** yêu cầu mở nội dung trong app.
- **AppIntent action:** yêu cầu thay đổi trạng thái hoặc thực hiện lệnh theo API, cần permission, auth, idempotency, dữ liệu dùng chung và giới hạn thực thi phù hợp.

Không làm nút “Hoàn thành công việc” chỉ bằng cách truyền URL `?completed=true` rồi cho app tự ghi dữ liệu khi mở. Đó là lệnh nghiệp vụ cần API/contract riêng.

### 15.4. Dữ liệu widget có thể cũ

Widget có thể hiển thị R-104 dù:

- Report đã được đồng bộ hoặc đổi trạng thái;
- User đã đổi tài khoản;
- Quyền truy cập đã bị thu hồi;
- Report đã bị xóa.

Khi người dùng chạm, app phải **đọc state hiện tại**; widget không phải nguồn chân lý. Khi logout hoặc đổi account, cập nhật widget theo chính sách để giảm hiển thị thông tin cũ, nhưng **routing authorization vẫn bắt buộc**.

## 16. UIKit scenes và nhiều cửa sổ trên iPad

Ứng dụng UIKit có thể dùng **UIApplicationDelegate** và **UISceneDelegate** để nhận URL/user activities theo lifecycle tương ứng.

Các phương thức có thể liên quan:

- `scene(_:willConnectTo:options:)` khi scene được tạo với connection options.
- `scene(_:openURLContexts:)` khi scene đang hoạt động nhận URL theo cách được hỗ trợ.
- `scene(_:continue:)` cho user activity như Universal Link.
- Những phương thức tương ứng ở AppDelegate nếu ứng dụng dùng lifecycle/configuration đó.

**Không** giả định một phương thức được gọi cho cả cold start và warm start. Với app dùng scenes, một URL có thể nằm trong **connectionOptions** khi scene mới được tạo.

### 16.1. Mô hình scene-specific routing

```text
App-wide services:
  SessionStore
  ReportRepository
  AuthCoordinator

Scene A:
  UINavigationController / NavigationStack A
  EntryRouter A
  Draft state A

Scene B:
  UINavigationController / NavigationStack B
  EntryRouter B
  Draft state B
```

Nếu một Universal Link được hệ thống giao vào Scene B, router của Scene B nên xử lý theo cấu hình tương ứng, không ghi đè path của Scene A nếu không có chủ ý UX rõ.

### 16.2. Shared state và scene state

- **Shared application state:** session, repository, dữ liệu đã lưu, quyền nghiệp vụ.
- **Scene state:** navigation path, form đang mở, selected tab, trạng thái UI cục bộ.
- **Pending route:** cần xác định được gắn với scene cụ thể hay ứng dụng toàn cục; không truyền mơ hồ giữa nhiều cửa sổ.

Nếu hai scene cùng mở R-104, việc đồng bộ local state cần do repository cung cấp, không phải cứ có callback mở link là tự tạo hai bản ghi.

## 17. Bản nháp chưa lưu và điều hướng từ bên ngoài

Một tình huống dễ gây mất dữ liệu: người dùng đang sửa **R-102** (chưa lưu), rồi chạm notification mở **R-104**.

**Sai:** Router lập tức thay toàn bộ NavigationStack, form R-102 biến mất.

**Đúng hơn:** Router hỏi màn hình hiện tại hoặc state manager về **unsaved changes** và áp dụng chính sách sản phẩm.

### 17.1. Các lựa chọn UX

| Điều kiện | Lựa chọn có thể cung cấp |
| --- | --- |
| Form không thay đổi | Điều hướng ngay |
| Có thay đổi chưa lưu | **Lưu bản nháp**, **Bỏ thay đổi**, **Ở lại** |
| Đang lưu local | Hiển thị tiến độ/chờ kết quả có kiểm soát; không tuyên bố đã lưu |
| Lưu local thất bại | Giữ nội dung và cho sửa/thử lại |
| Report cần mở không có quyền | Hiển thị không có quyền, không bỏ mất form hiện tại |
| App offline nhưng có cache được phép | Mở cache, nêu rõ dữ liệu có thể cũ |
| App offline, không có cache | Hiển thị trạng thái chưa thể tải và đường thử lại |

### 17.2. Khi người dùng chọn “Ở lại”

Đừng đưa URL quay lại vào queue vô hạn để cứ hiện dialog mỗi lần app resume. Khi người dùng từ chối điều hướng, coi request đã **cancelled by user**. Nếu user muốn mở link lại, họ có thể chủ động chạm một lần mới.

Khi họ chọn **Lưu bản nháp**, phải chờ xác nhận local commit nếu UX yêu cầu “không mất nội dung”, rồi mới chuyển. Nếu I/O thất bại, không tự điều hướng đi và xóa form.

### 17.3. Kích thước hàng đợi pending

Nếu đang mở dialog mà người dùng tiếp tục chạm nhiều link/notification, cần chính sách:

- Chỉ giữ **yêu cầu mới nhất** cho cùng một scene, có thông báo rõ;
- Hoặc queue có **giới hạn, TTL và thứ tự ưu tiên**, không giữ vô hạn;
- Hoặc mở riêng một scene nếu nền tảng/UX thực sự hỗ trợ.

Không để 50 notification taps tạo 50 màn hình chi tiết chồng lên nhau.

## 18. Xác thực, quyền dữ liệu và ngoại tuyến

### 18.1. Quyền truy cập không đến từ route

Một URL chứa ID hợp lệ vẫn có thể chỉ đến dữ liệu:

- Thuộc người dùng khác;
- Đã bị thu hồi quyền;
- Đã xóa;
- Chưa được đồng bộ lên server;
- Chỉ tồn tại trong local store của một thiết bị khác.

Luồng bảo mật:

```mermaid
flowchart TD
    E["EntryRequest: ReportDetail(R-104)"] --> S{"Có session hợp lệ?"}
    S -- "Không" --> L["Login / re-auth<br/>giữ route chờ có giới hạn"]
    S -- "Có" --> A["Kiểm tra account + quyền<br/>từ nguồn có thẩm quyền"]
    L --> A
    A --> P{"Được xem?"}
    P -- "Không" --> DENY["Không có quyền / không tìm thấy"]
    P -- "Có" --> NET{"Có mạng?"}
    NET -- "Có" --> LOAD["Đọc repository/backend<br/>đối chiếu state"]
    NET -- "Không" --> CACHE{"Cache được phép<br/>và đúng account?"}
    CACHE -- "Có" --> OFF["Hiển thị offline có nhãn"]
    CACHE -- "Không" --> UN["Chưa thể tải; thử lại"]
    LOAD --> DETAIL["Hiển thị nội dung"]
    OFF --> DETAIL
```

Nếu quyền chỉ có thể được xác minh online mà app đang offline, chính sách cần quy định có cho xem **bản local đã từng được cấp quyền** hay không. Không tự suy rằng cache của người dùng A được phép hiển thị khi B đăng nhập.

### 18.2. Đăng nhập sau deep link

Một người dùng chưa đăng nhập chạm link R-104:

1. Nhận URL và parse thành **ReportDetail(R-104)**.
2. Đặt một pending route có phạm vi/TTL phù hợp.
3. Hiển thị login, không tải dữ liệu của R-104 bằng tài khoản không hợp lệ.
4. Login thành công → xác minh account, quyền và độ mới của request.
5. Nếu hợp lệ, mở R-104.
6. Nếu không hợp lệ, mở màn hình lỗi phù hợp và hủy pending route.

**Không** dùng query `?user=A` làm lời chỉ thị tự chuyển tài khoản; nó chỉ có thể là hint để giải thích vì sao nội dung không phù hợp với phiên hiện tại.

### 18.3. OAuth callback là một loại entry khác

Trong cùng app có cả route báo cáo và OAuth redirect:

- URL báo cáo đi qua **report router**.
- OAuth redirect đi qua **auth coordinator** kiểm tra state, PKCE, nonce/issuer theo giao thức/SDK.
- Chỉ sau khi xác thực thành công mới thay đổi SessionStore.
- Sau đó router có thể tiếp tục route đang chờ.

Đừng dùng một parser đơn giản chấp nhận mọi URL và tự cập nhật session từ query. Đường xác thực có yêu cầu bảo mật khác hẳn navigation.

### 18.4. Biên bản local chưa đồng bộ

Người dùng có thể mở report local từ widget khi mất mạng. Nếu widget chứa **local draft ID** chưa tồn tại trên backend:

- Kiểm tra ID thuộc tài khoản hiện hành trên thiết bị;
- Đọc từ local repository;
- Hiển thị trạng thái **SavedLocally / PendingSync**;
- Không báo “đã đồng bộ” vì route mở được;
- Nếu app trên thiết bị khác, không giả định local ID có dữ liệu tương ứng.

Đối với link chia sẻ cho người khác, thường cần ID server và quyền truy cập được kiểm chứng; không chia sẻ ID local chưa có đối tượng server tương ứng mà vẫn kỳ vọng người nhận xem được.

## 19. Chống duplicate, stale route và điều kiện tranh chấp

### 19.1. Hai lần cùng route chưa chắc là duplicate event

Một người dùng có thể chủ động chạm R-104 **hai lần** ở hai thời điểm khác nhau. Nếu chỉ dedup bằng `reportId` vĩnh viễn, lần thứ hai bị bỏ qua sai.

Để phân biệt:

- **Event identity:** một notification response hoặc một pending request có ID cụ thể.
- **Route identity:** màn hình đích `ReportDetail(R-104)`.
- **Business operation identity:** thao tác ghi có requestId/idempotency key.
- **Navigation state:** destination hiện tại và back stack.

Đây là **bốn loại identity khác nhau**. Không dùng một hash duy nhất thay cho tất cả.

### 19.2. Tiêu thụ pending request vào thời điểm hợp lý

Một cơ chế state có thể dùng:

```text
RECEIVED → VALIDATED → PENDING_AUTH
         → PENDING_USER_DECISION
         → READY → NAVIGATING → HANDLED

Bất kỳ bước nào:
         → REJECTED / EXPIRED / CANCELLED
```

Nếu app chết trước khi route được hoàn tất và sản phẩm yêu cầu tiếp tục, metadata pending phải có khả năng khôi phục theo cơ chế được thiết kế. Nhưng không lưu secret hoặc một event vô thời hạn; TTL và account scope cần được xác định.

### 19.3. Các race condition cần test

1. Người dùng chạm notification trước khi SessionStore khởi tạo.
2. Người dùng mở Universal Link khi app đang hiển thị dialog lưu bản nháp.
3. Hai callback khác nguồn mở cùng ID gần như đồng thời.
4. Một callback đến sau khi account đổi từ A sang B.
5. OS tạo lại Activity/scene và giao cùng URL lần nữa.
6. App offline khi mở link, mạng phục hồi sau khi người dùng đã chuyển màn hình.
7. Một route được queued nhưng biên bản bị xóa trước khi xử lý.
8. Widget chưa refresh, còn hiển thị dữ liệu của account đã đăng xuất.
9. Một lệnh nghiệp vụ từ interactive widget được retry sau timeout.
10. Người dùng chạm link ở cửa sổ iPad B trong khi cửa sổ A đang sửa form.

**Không giải quyết race chỉ bằng delay cố định**. Dùng state machine, idempotency, cancellation, authorization và kiểm thử có thứ tự sự kiện kiểm soát được.

## 20. So sánh Android, iOS và giải pháp đa nền tảng

| Chủ đề | Android | iOS | Khi dùng framework đa nền tảng |
| --- | --- | --- | --- |
| HTTPS link đã xác minh | App Links + Digital Asset Links | Universal Links + AASA/Associated Domains | Plugin nhận link phải map vào router chung |
| Notification tap | PendingIntent/Activity và OS navigation | UNUserNotificationCenterDelegate response | Native adapter vẫn phải thiết lập đúng launch |
| Widget tap | RemoteViews/Glance action | WidgetKit widgetURL/Link | Widget chủ yếu thuộc platform extension/provider |
| Cold start | Activity onCreate + Intent | App/Scene/SwiftUI openURL lifecycle | Khởi tạo runtime có thể đến sau native event |
| Warm start | onNewIntent tùy launch mode | onOpenURL/scene delegate tùy lifecycle | Không mất event trong bridge |
| Back/navigation | Task/back stack/NavController | NavigationStack/UINavigationController/scene | Router chung, navigation adapter riêng |
| Multiple windows | Android task/multi-window | iPad multi-scene/WindowGroup | Cần xác định window đích |
| State bền vững | SavedStateHandle + Room/outbox | State restoration + local store/outbox | Shared model không thay persistence platform |
| Security | Intent là input không đáng tin; exported components | URLs/user activities không đáng tin | Auth và quyền vẫn phải kiểm ở app/backend |

### 20.1. Flutter

- Sử dụng cơ chế routing của Flutter, nhưng Android App Links/Intent và iOS Universal Links/notification/widget vẫn cần cấu hình native hoặc plugin.
- Link được giao vào native trước khi Flutter engine/screen sẵn sàng có thể cần được **đệm** an toàn.
- Khi hot restart/recreation hoặc user mở nhiều link, route trong Dart không được tạo tác dụng phụ lặp.
- Plugin widget/notification có giới hạn riêng; phải test cold start trên cả hai OS.

### 20.2. React Native

- Cần kết nối URL ingress với Linking/navigation library; cấu hình native app links/universal links không tự biến mất.
- Push notification SDK có thể trả initial notification riêng với event trong lúc app sống; phải dedup theo contract, không tự xử lý cùng tap hai lần.
- JS runtime có thể khởi tạo sau lúc native nhận event; pending route cần có owner rõ.
- Không tin URL vì nó đi qua JS bridge; kiểm tra schema và quyền.

### 20.3. Kotlin Multiplatform

- Có thể chia sẻ **AppRoute model, parser/domain rules, account-scoped repository contract** nếu phù hợp.
- Android Activity/Intent/Navigation và iOS app/scene/WidgetKit/UNUserNotificationCenter vẫn phải triển khai trong platform adapters.
- Không ép hai OS có cùng back stack hoặc cùng trình tự callback lifecycle.

**Chia sẻ mã không đồng nghĩa chia sẻ mọi hành vi hệ điều hành.** Bảng kiểm thử nên giữ các ca native khác nhau nhưng thống nhất **kết quả nghiệp vụ**.

## 21. Ma trận kiểm thử đa điểm vào

### 21.1. Kiểm thử chức năng và bảo mật

| Mã | Nguồn | Trạng thái/điều kiện | Kết quả mong đợi |
| --- | --- | --- | --- |
| **ENT01** | Android App Link | App chưa chạy, login hợp lệ | R-104 mở đúng, Back hợp lý |
| **ENT02** | Android App Link | Host/path không hợp lệ | Từ chối an toàn, không mở dữ liệu |
| **ENT03** | Android App Link | Domain chưa verify | Kiểm tra fallback browser và OS chooser theo môi trường |
| **ENT04** | Android notification | App foreground | Không push hai màn hình trùng ngoài ý định |
| **ENT05** | Android notification | App cold start | Intent được nhận sau bootstrap, route không mất |
| **ENT06** | Android notification | Hai notification còn tồn tại | Mỗi cái mở đúng reportId, không bị PendingIntent overwrite |
| **ENT07** | Android widget | Chạm R-104 | Route đúng, data lấy lại từ repository |
| **ENT08** | Android collection widget | Chạm các hàng khác nhau | Hàng nào mở đúng ID hàng đó |
| **ENT09** | Android Recents | Chỉ quay lại task, không có link mới | Không tự điều hướng hoặc ghi lặp |
| **ENT10** | Android rotation/process death | Activity tái tạo | Không xử lý Intent cũ thành lệnh ghi mới |
| **ENT11** | iOS Universal Link | Cold start | URL qua đúng scene/router, mở hợp lệ |
| **ENT12** | iOS Universal Link | App đang có NavigationStack | Điều hướng theo policy, không reset toàn bộ path vô cớ |
| **ENT13** | iOS Universal Link | AASA/entitlement lỗi | Mở web hoặc không vào app theo OS, có cách chẩn đoán |
| **ENT14** | iOS notification | Người dùng chạm từ Lock Screen | Kiểm tra login/quyền, không lộ nội dung mật |
| **ENT15** | iOS notification | Delegate đăng ký muộn | Phát hiện lỗi cấu hình và khắc phục gán trước launch hoàn tất |
| **ENT16** | iOS widget | Tap widget URL | onOpenURL nhận route, app đọc state mới |
| **ENT17** | iPad hai scene | Link được giao tới một scene | Chỉ scene phù hợp điều hướng |
| **ENT18** | Cả hai OS | Chưa login | Pending route → login → xác minh → mở đúng |
| **ENT19** | Cả hai OS | Tài khoản B chạm link A | Không xem được dữ liệu A |
| **ENT20** | Cả hai OS | Form khác chưa lưu | Có quyết định lưu/bỏ/ở lại, không mất dữ liệu |
| **ENT21** | Cả hai OS | Offline có cache đúng user | Xem được state offline có nhãn |
| **ENT22** | Cả hai OS | Offline không cache | Thông báo chưa thể tải, không màn hình rỗng sai |
| **ENT23** | Cả hai OS | Biên bản đã xóa/thu hồi quyền | Lỗi an toàn, không hiển thị cache trái quyền |
| **ENT24** | Cả hai OS | Cùng event giao lặp | Không tạo side effect trùng |
| **ENT25** | Cả hai OS | User tap cùng report hai lần chủ động | Không chặn lần tap mới vô cớ |
| **ENT26** | Cả hai OS | Link chứa token, path lạ hoặc ID quá dài | Bị loại/không log secret |
| **ENT27** | Interactive widget | Lệnh cập nhật trạng thái bị retry | Dùng auth và idempotency, không ghi hai lần |
| **ENT28** | Release/update | App/website association thay đổi | Kiểm tra signing, domain association và versioning |

### 21.2. Kiểm thử tách OS routing và application routing

Cần phân biệt hai loại test:

**OS routing test:** Thiết bị có thực sự mở app từ URL/widget/notification không? Domain được verify không? Associated Domains/AASA có hiệu lực không? PendingIntent/UNUserNotificationCenterDelegate có được cấu hình đúng không?

**Application routing test:** Khi đã nhận đầu vào, parser/router có xác định đúng route, kiểm tra auth, quyền, dirty draft, dedup, offline và back stack không?

Một test gọi thẳng parser rồi nhận R-104 **không chứng minh** App Links/Universal Links hoạt động từ email hoặc launcher. Ngược lại, thấy ứng dụng được mở **không chứng minh** router phân quyền đúng.

### 21.3. Unit test parser

Một số đầu vào nên có expected outcome rõ:

```text
https://reports.example.org/reports/R-104
    → ReportDetail("R-104")

https://reports.example.org/reports/R-104?utm_source=email
    → Theo chính sách: có thể bỏ qua tracking query

https://attacker.example.org/reports/R-104
    → REJECTED

http://reports.example.org/reports/R-104
    → REJECTED nếu yêu cầu HTTPS

https://reports.example.org/reports/../../admin
    → REJECTED

https://reports.example.org/reports/
    → REJECTED

https://reports.example.org/reports/R-104?token=SECRET
    → Không bao giờ đọc token như credential; policy nên từ chối
       tham số không được cho phép, và tuyệt đối không log URL thô
```

Đầu vào có query chỉ để tracking cần được quy định rõ: parser ở ví dụ chỉ dựa vào path nhưng **production nên allowlist query** để giảm mơ hồ. Không tự dùng `redirect` query để điều hướng tới một URL khác vì có thể tạo **open redirect** hoặc hành vi không mong muốn.

### 21.4. Integration và UI tests

- **Fake session/repository:** thử chưa login, report bị thu hồi quyền, cache offline và lỗi I/O.
- **Router state test:** thử pending route, hai event gần đồng thời, login cancel, dirty draft.
- **Android instrumented test:** Intent, task/back stack, notification, App Widget, process recreation.
- **iOS UI/device test:** Universal Link/notification/widget, cold launch và scene.
- **Thiết bị thật:** kiểm thử đa cửa sổ, notification permission, Lock Screen, system chooser và association verification.

Không dùng một `sleep` ngẫu nhiên để “đợi routing hoàn tất”. Test nên có observable state/expectation và kiểm tra kết quả cuối cùng.

## 22. Chẩn đoán và quan sát trong production

### 22.1. Vì sao link không mở đúng màn hình?

| Triệu chứng | Giả thuyết cần kiểm tra |
| --- | --- |
| HTTPS link chỉ mở browser trên Android | assetlinks.json, chứng chỉ ký, intent filter, user preference hoặc OS resolver |
| HTTPS link chỉ mở Safari trên iOS | AASA/Associated Domains, cache association, source app/user choice |
| App mở nhưng hiện Home | Intent/URL không vào parser, router chưa sẵn sàng, route bị mất |
| App mở hai màn hình chi tiết | Hai ingress cùng xử lý, thiếu dedup/navigation policy |
| Back thoát bất ngờ | Task/back stack hoặc launch flags không phù hợp |
| Widget mở biên bản sai | PendingIntent identity/requestCode hoặc widget snapshot cũ |
| Notification của A mở dữ liệu khi B login | Thiếu account/authorization gating |
| App bị giật khi link đến | Router làm I/O nặng trên main thread |
| Form đang nhập mất sau link | Router bỏ qua dirty draft/state restoration |
| iPad điều hướng sai cửa sổ | Route toàn cục không tách scene |
| Sau app update link cũ không hoạt động | Route schema thay đổi nhưng thiếu compatibility |
| Link không mở khi offline | Không có state/fallback cho local cache và quyền |

### 22.2. Mẫu sự kiện telemetry an toàn

```text
entry_received
  source = notification | widget | app_link | universal_link
  route_type = report_detail
  request_id = correlation-id không tiết lộ dữ liệu
  app_state = cold | warm | foreground
  os_family = android | ios

entry_validation
  result = accepted | malformed | unsupported_host | expired

entry_resolution
  result = handled | needs_login | forbidden | offline_unavailable
           | cancelled_unsaved_changes | not_found | error

navigation_result
  destination_type = report_detail
  result = shown | failed
```

Không log URL thô nếu nó có thể chứa token/query riêng tư; không log nội dung notification, refresh token, email người dùng hoặc report payload. Có thể dùng định danh giả danh/hash phù hợp theo chính sách, nhưng ngay cả ID cũng cần đánh giá dữ liệu cá nhân.

### 22.3. Báo cáo lỗi tái hiện

```text
ENTRY-BUG-###
Build / OS / targetSdk hoặc iOS deployment target:
Thiết bị và loại cửa sổ:
Nguồn: notification / widget / external link:
Cold start hay warm start:
Đã đăng nhập? Account scope được kiểm chứng:
URL host/path (đã làm sạch secret):
Navigation stack trước khi mở:
Có form chưa lưu? Quyết định của user:
Có mạng / cache?
Kết quả mong đợi:
Kết quả thực tế:
Domain association status nếu có:
Callback/route correlation ID an toàn:
```

Điều quan trọng là **tách lỗi OS không giao link** khỏi **lỗi app nhận link nhưng không điều hướng đúng**.

## 23. Ca thực tế: notification, widget và link cùng mở một biên bản

### 23.1. Bối cảnh

Nhân viên A tạo biên bản **R-104** trên iPhone và Android công ty, đã đồng bộ một phần dữ liệu. Họ thấy R-104 qua:

- Push notification “Cần kiểm tra lại biên bản”;
- Widget “Biên bản gần đây”;
- HTTPS link do quản lý gửi trong nhóm chat.

Kịch bản khó:

1. Nhân viên đang nhập biên bản **R-105** với nội dung chưa lưu.
2. Họ chạm notification R-104.
3. App cần login lại do phiên hết hạn.
4. Trong lúc login, app có thể bị hệ điều hành kết thúc.
5. Sau login, mạng yếu; bản cache R-104 có thể cũ.
6. Notification R-104 có thể được chạm lại.
7. Tài khoản đang login có thể là B, không còn là A.

### 23.2. Giải pháp kiến trúc đề xuất

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant OS as Android/iOS entry
    participant Router as EntryRouter
    participant Session as SessionStore
    participant Draft as Draft coordinator
    participant Repo as ReportRepository
    participant Nav as Navigation stack

    U->>OS: Tap notification/widget/link R-104
    OS->>Router: EntryRequest(R-104, source, eventId)
    Router->>Router: Parse/validate route
    Router->>Session: Current session?
    alt Chưa login
        Session-->>Router: NeedsLogin
        Router-->>U: Hiển thị đăng nhập
        U->>Session: Login
    end
    Router->>Session: Account/authorization hợp lệ?
    alt Không có quyền
        Session-->>Router: Forbidden
        Router-->>U: Không thể truy cập
    else Có quyền
        Router->>Draft: R-105 có thay đổi chưa lưu?
        alt Có
            Draft-->>U: Lưu / Bỏ / Ở lại
            U->>Draft: Chọn phương án
        end
        Router->>Repo: Load R-104 (local/remote)
        Repo-->>Router: Authorized state / offline status
        Router->>Nav: Navigate R-104 theo stack policy
        Nav-->>U: Xem R-104 đúng account
    end
```

**Điểm cần giữ:**

- Nếu người dùng chọn **Ở lại R-105**, request mở R-104 được hủy, không hiện lại tự động vô hạn.
- Nếu chọn **Lưu bản nháp**, chỉ rời R-105 sau local commit theo chính sách.
- Nếu login dưới tài khoản B không có quyền R-104, **không** dùng cache A để hiển thị.
- Nếu event trùng được giao lại, không thực hiện side effect trùng; nhưng một tap mới về sau vẫn có thể hợp lệ.
- Nếu offline, UI giải thích rõ data có thể cũ và tình trạng đồng bộ.
- Router không tự gửi lại thao tác lưu hay đánh dấu biên bản hoàn thành.

### 23.3. Tiêu chí nghiệm thu

1. **Một route có kết quả nhất quán** dù mở từ notification, widget hay external link.
2. Cold/warm start đều không làm mất route hoặc tự tạo nhiều màn hình.
3. Không có quyền nghĩa là không hiển thị dữ liệu dù ID hợp lệ.
4. Form chưa lưu không bị đóng mà không có quyết định người dùng hoặc auto-save đã được cam kết.
5. Back stack hoạt động theo thiết kế từng platform.
6. Không ghi dữ liệu trùng khi event được giao lại.
7. Offline và sync state có nhãn chính xác.
8. Không log secret hoặc dữ liệu riêng tư trong URL/payload.
9. Những nguồn native vẫn hoạt động sau update, cài mới và đổi tài khoản.

## 24. Bài tập thực hành và tự đối chiếu

### 24.1. Đề bài

Bạn đang phát triển **FieldReports** cho Android và iOS. Ứng dụng có:

- `Home`, `ReportList`, `ReportDetail(id)`, `ReportDraft(id)`, `Login`.
- Push notification về báo cáo R-104.
- Android widget RemoteViews và iOS WidgetKit hiển thị báo cáo gần nhất.
- HTTPS URL `https://reports.example.org/reports/R-104`.
- Biên bản có thể lưu ngoại tuyến, với trạng thái `PENDING_SYNC`.
- Một người dùng có thể đăng nhập nhiều tổ chức/tài khoản theo chính sách.

Nhóm hiện định mở màn hình ngay tại mọi callback:

```text
Android onNewIntent     → navigate(reportId)
Android widget callback → navigate(reportId)
iOS onOpenURL           → path.append(reportId)
iOS notification tap    → pushReport(reportId)

Không kiểm tra session, không xử lý form chưa lưu,
không theo dõi callback trùng.
```

**Nhiệm vụ:**

1. Chỉ ra ít nhất **tám vấn đề** của thiết kế hiện tại.
2. Đề xuất cấu trúc `AppRoute`, `EntryRequest` và các trạng thái của EntryRouter.
3. Phân loại thông tin nào **được phép** nằm trong URL/PendingIntent/userInfo, thông tin nào không.
4. Giải thích khác biệt **App Links và Universal Links** ở bước xác minh website; nêu file association liên quan.
5. Viết một đoạn **parser** chỉ chấp nhận domain `reports.example.org` và route `/reports/{id}`.
6. Nêu cách Android nhận URL ở **onCreate và onNewIntent**; trình bày vì sao Recents không là một link mới.
7. Nêu hai cách mở app từ **Android App Widget** và **iOS WidgetKit**.
8. Thiết kế luồng người dùng chưa login chạm notification R-104, đăng nhập lại rồi tiếp tục.
9. Giải quyết tình huống đang sửa R-105 chưa lưu nhưng một link mới yêu cầu mở R-104.
10. Đề xuất chiến lược kiểm tra quyền của tài khoản B khi notification được tạo cho A.
11. Phân biệt event duplicate và hai lần người dùng thực sự chạm cùng route; không dedup vĩnh viễn theo reportId.
12. Viết **tối thiểu mười ca kiểm thử** gồm OS routing, app routing, multiwindow, offline, logout, widget stale, malformed link và Back.

### 24.2. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự hoàn thành bài tập</summary>

**Vấn đề:** Thiếu parse/validation; thiếu auth; không kiểm tra quyền backend; mở link sai lúc app chưa sẵn sàng; sai back stack; mất dirty draft; callback lặp tạo màn hình trùng; widget snapshot cũ; không xử lý offline; không tách scene; có thể log URL nhạy cảm.

**Kiến trúc:** Nguồn native → parser typed route → EntryRouter với trạng thái received/waiting/checking/awaiting user/navigating/handled → navigation adapter. SessionStore, Repository và DraftCoordinator là các dependency có hợp đồng rõ.

**Association:** Android dùng intent filter autoVerify và `.well-known/assetlinks.json` với signing certificate/package. iOS dùng Associated Domains entitlement và `.well-known/apple-app-site-association`. Cả hai chỉ giải quyết quan hệ app/website, không cấp quyền xem R-104.

**Android entry:** `onCreate` nhận Intent khi cold start, `onNewIntent` khi Activity được tái sử dụng đúng điều kiện. Widget có thể dùng RemoteViews + PendingIntent; Glance có action APIs riêng. Không tạo lệnh ghi dữ liệu từ việc Activity resume.

**iOS entry:** SwiftUI `onOpenURL` nhận URL vào scene; UNUserNotificationCenterDelegate nhận notification response; WidgetKit có widgetURL/Link. Nếu dùng UIKit scenes phải xét cả connection options khi cold start.

**Dirty draft:** Hiển thị Lưu/Bỏ/Ở lại. Nếu chọn Lưu, đợi commit local thành công. Nếu chọn Ở lại, hủy request hiện tại.

**An toàn dữ liệu:** URL và notification mang ID tối thiểu, không mang token. Nếu tài khoản B không có quyền R-104, từ chối; không mở cache A. Mọi lệnh ghi có request ID/idempotency riêng.

**Test:** Browser → App Link/Universal Link cold/warm, association lỗi, notification trước login, widget cũ, Android PendingIntent collision, iOS nhiều scene, offline cache, unsaved form, session A/B, malformed host/path, hai tap cùng route, app recreation và Back stack.

</details>

## 25. Checklist áp dụng trong dự án

- [ ] Đã liệt kê **mọi điểm vào**: launcher, notification, widget, HTTPS links, custom scheme, share, Recents, multi-window.
- [ ] Phân biệt **route mở màn hình** với **command ghi dữ liệu**.
- [ ] Có schema route có kiểu và parser/validator tập trung.
- [ ] Kiểm tra scheme, host, path, ID, chiều dài, encoding và query allowlist.
- [ ] Android App Links cấu hình đúng Manifest và **assetlinks.json**; kiểm thử domain verification.
- [ ] Android Intent được xử lý qua onCreate/onNewIntent đúng điều kiện, không tự route trong mọi onResume.
- [ ] Android PendingIntent không trộn ID khi nhiều notification/widget cùng tồn tại.
- [ ] Android App Widget dùng RemoteViews/Glance theo contract, không dùng snapshot như nguồn chân lý.
- [ ] Android Navigation/back stack được thiết kế cho notification và external links.
- [ ] iOS Universal Links có **Associated Domains + AASA**, kiểm thử từ app nguồn thật.
- [ ] iOS SwiftUI onOpenURL hoặc UIKit scene ingress được chọn rõ, tránh xử lý trùng.
- [ ] UNUserNotificationCenterDelegate gán trước launch hoàn tất và có owner giữ mạnh.
- [ ] iOS WidgetKit widgetURL/Link phù hợp widget family, không lộ thông tin nhạy cảm.
- [ ] Có pending route cho giai đoạn bootstrap/login với TTL và account scope.
- [ ] Mỗi route kiểm tra **session/authorization**; URL/payload không được coi là quyền.
- [ ] Không làm mất bản nháp chưa lưu vì link/notification bất ngờ.
- [ ] Offline có fallback nhất quán và state `PENDING_SYNC` rõ.
- [ ] Phân biệt event ID, route ID, business request ID và navigation state.
- [ ] Callback lặp không tạo side effect trùng; tap mới hợp lệ không bị chặn vĩnh viễn.
- [ ] Multi-scene/multi-window xử lý đúng navigation owner.
- [ ] Deep link không thực thi hành động phá hủy hoặc đổi session trực tiếp.
- [ ] Không có token, secret hay nội dung nhạy cảm trong URL, Intent, widget hoặc log.
- [ ] Có test OS routing **và** test application routing cho cả Android/iOS.
- [ ] Test cold/warm start, process recreation, login/logout, no permission, stale widget, dirty draft, offline và back stack.
- [ ] Có telemetry phân loại lý do route thành công/thất bại mà không lưu payload riêng tư.

## Tài liệu tham khảo chính thức

Các hướng dẫn liên quan có thể thay đổi theo Android API, iOS SDK, Navigation library và widget family. Khi đưa vào production, kiểm tra lại tài liệu phiên bản dự án sử dụng:

1. [Android Developers — About App Links](https://developer.android.com/training/app-links/about).
2. [Android Developers — Add Intent filters for App Links](https://developer.android.com/training/app-links/add-applinks).
3. [Android Developers — Verify Android App Links](https://developer.android.com/training/app-links/verify-applinks).
4. [Android Developers — Create a deep link for a destination](https://developer.android.com/guide/navigation/design/deep-link).
5. [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack).
6. [Android Developers — Create a notification](https://developer.android.com/develop/ui/views/notifications/build-notification).
7. [Android Developers — Start an Activity from a notification](https://developer.android.com/develop/ui/views/notifications/navigation).
8. [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent).
9. [Android Developers — App Widgets overview](https://developer.android.com/develop/ui/views/appwidgets/overview).
10. [Android Developers — RemoteViews.setOnClickPendingIntent](https://developer.android.com/reference/android/widget/RemoteViews).
11. [Android Developers — Jetpack Glance](https://developer.android.com/develop/ui/compose/glance).
12. [Apple Developer — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains).
13. [Apple Developer — Supporting universal links in your app](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
14. [Apple Developer — SwiftUI onOpenURL](https://developer.apple.com/documentation/swiftui/view/onopenurl%28perform%3A%29).
15. [Apple Developer — NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack).
16. [Apple Developer — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate).
17. [Apple Developer — UNUserNotificationCenter.delegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter/delegate).
18. [Apple Developer — WidgetKit](https://developer.apple.com/documentation/widgetkit).
19. [Apple Developer — Creating a widget extension](https://developer.apple.com/documentation/widgetkit/creating-a-widget-extension).
20. [Apple Developer — widgetURL(_:)](https://developer.apple.com/documentation/swiftui/view/widgeturl%28_%3A%29).
21. [Apple Developer — Linking to specific app scenes from your widget or Live Activity](https://developer.apple.com/documentation/widgetkit/linking-to-specific-app-scenes-from-your-widget-or-live-activity).
22. [Apple Developer — UISceneDelegate](https://developer.apple.com/documentation/uikit/uiscenedelegate).
23. [Apple Developer — App structure and scenes](https://developer.apple.com/documentation/swiftui/app-organization).
24. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).

**Ghi nhớ:** Khi một ứng dụng có **nhiều điểm vào từ thông báo, widget và liên kết ngoài**, mục tiêu không phải gọi `navigate()` ở mọi callback. Hãy **chuẩn hóa request, kiểm tra dữ liệu và quyền, chờ app/scene sẵn sàng, bảo vệ bản nháp và cập nhật navigation state có chủ đích**. Chỉ bằng cách đó, người dùng mới đến đúng nội dung, đúng tài khoản và đúng trạng thái dù ứng dụng được mở từ nguồn nào.
