# Điều hướng đến nội dung và kiểm tra lại quyền truy cập

> **Chương:** Thông báo  
> **Phạm vi học:** Ứng dụng Android/iOS nhận thông báo đẩy (push) hoặc thông báo cục bộ (local), đưa người dùng đến nội dung liên quan và **kiểm tra lại xác thực, tài khoản, phạm vi tenant và quyền đối tượng tại thời điểm mở**. Các ví dụ dùng Android Kotlin/Jetpack Compose, PendingIntent, Firebase Cloud Messaging (FCM), iOS Swift/SwiftUI, UserNotifications và repository/backend.  
> **Quy ước dữ liệu:** Mã báo cáo, tài khoản, thời điểm và payload trong bài là **tình huống giả định phục vụ học tập**, không phải thông tin của người dùng thật; các đoạn mã là minh họa kiến trúc và phải kiểm chứng với phiên bản SDK/OS đang dùng.

Một nhân viên nhận thông báo: **“Biên bản R-101 vừa được phê duyệt.”** Người đó chạm vào thông báo và kỳ vọng ứng dụng mở đúng biên bản. Nhưng giữa thời điểm server gửi thông báo và thời điểm người dùng chạm, nhiều điều có thể thay đổi: tài khoản đã đăng xuất; quyền xem R-101 bị thu hồi; R-101 đã bị xóa; thiết bị đang đăng nhập tài khoản khác; token đăng nhập vừa hết hạn; mạng không sẵn; hoặc thông báo được gửi trùng.

Điều hướng một cách máy móc từ `payload.reportId` đến màn hình `ReportDetail(reportId)` là **không đủ và có thể làm lộ dữ liệu**. Một push payload là một **gợi ý về ý định điều hướng**, không phải bằng chứng rằng người cầm thiết bị đang được phép xem tài nguyên. Chính xác hơn, hệ thống cần giải quyết hai câu hỏi độc lập:

1. **Nội dung nào người dùng muốn mở?** Đó là bài toán chuyển payload sang một route hợp lệ, xác định nguồn sự kiện, phiên xử lý và nơi đặt navigation.
2. **Người dùng hiện tại có được xem nội dung đó không?** Đó là bài toán xác thực, định danh account/tenant và **ủy quyền đối với từng tài nguyên**, thường cần server xác nhận tại thời điểm truy cập.

Thiết kế tốt sẽ giữ ý định trong khi ứng dụng khởi động hoặc người dùng đăng nhập, **nhưng không mở nội dung nhạy cảm trước khi quyền được xác minh**; đồng thời có đường xử lý rõ khi quyền không còn, tài nguyên không tồn tại, không có mạng hay thông báo đã lỗi thời.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **thông báo được nhận, thông báo được hiển thị, người dùng chạm thông báo, deep link được phân tích và nội dung được phép hiển thị**.
2. Thiết kế payload chỉ mang **định danh và metadata cần thiết**; tránh gửi dữ liệu nhạy cảm, token đăng nhập hoặc nguyên đối tượng nghiệp vụ.
3. Xây pipeline **Notification Tap → Validate → Pending Navigation Intent → Authentication → Account/Tenant Match → Backend Authorization → Content Load → Navigate**.
4. Đánh giá các tình huống app **foreground, background, cold start/process death, logout, đổi tài khoản, nhiều cửa sổ** mà không để sự kiện mở nhầm đối tượng.
5. Sử dụng Android **PendingIntent**, Activity launch intents, Navigation/Compose và FCM đúng giới hạn OS, kể cả `FLAG_IMMUTABLE`, identity/update flags và notification trampolines.
6. Sử dụng iOS **UNUserNotificationCenterDelegate**, `UNNotificationResponse` và coordinator SwiftUI để xử lý tap khi app đang chạy hoặc được khởi động lại.
7. Tách **authentication** (người dùng là ai) khỏi **authorization** (người đó có quyền xem R-101 không), **notification permission** và **backend object-level ACL**.
8. Phân loại **401, 403, 404/410, nội dung offline, lỗi 5xx, route không hợp lệ** thành những trạng thái và UI riêng, không để lộ dữ liệu cấm.
9. Thiết kế **dedup, latest/explicit-intent policy, pending route TTL, idempotent navigation, deep-link validation và security scope**.
10. Kiểm thử các ca thông báo trùng/lỗi thời, cold start, sau logout, quyền bị thu hồi, tài khoản sai, tenant khác và dữ liệu đã xóa trên Android/iOS.

## 1. Đường đi của một thông báo đến nội dung

### 1.1. “Đã gửi” không đồng nghĩa “đã mở”

Một thông báo có ít nhất các giai đoạn sau:

~~~text
Business event xảy ra trên server
    |
    v
Server quyết định đối tượng nhận + loại sự kiện
    |
    v
Push provider nhận yêu cầu gửi (APNs/FCM)
    |
    v
Thiết bị có thể nhận / OS có thể hiển thị
    |
    v
Người dùng chạm notification hoặc action button
    |
    v
OS chuyển tap response/Intent tới app
    |
    v
App giải mã target thành PendingNavigationIntent
    |
    v
Xác thực + xác định account/tenant + kiểm tra quyền
    |
    v
Tải dữ liệu mới từ repository/backend
    |
    v
Hiển thị nội dung hoặc fallback an toàn
~~~

Push provider xác nhận đã nhận request không phải bằng chứng người dùng đã nhìn thông báo; OS hiển thị không phải bằng chứng người dùng đã chạm; tap thành công không phải bằng chứng người dùng có quyền xem. Cần phân biệt **delivery**, **presentation**, **interaction**, **navigation** và **content access** trong code, logging và analytics.

### 1.2. Phân biệt các loại notification

| Loại | Nguồn kích hoạt | Ví dụ | Quy tắc điều hướng |
| --- | --- | --- | --- |
| **Push notification** | Backend gửi qua APNs/FCM | “Biên bản R-101 đã được phê duyệt.” | Route từ payload là gợi ý; recheck session và ACL. |
| **Local notification** | App hoặc OS lập lịch/hiển thị tại thiết bị | “Đừng quên hoàn tất bản nháp.” | Cũng phải xác minh dữ liệu còn tồn tại và owner phù hợp. |
| **Notification action** | User bấm nút như “Xem” hoặc “Đánh dấu đã đọc” | Hành động nhanh | Mỗi action có hợp đồng quyền và side effect riêng. |
| **Silent/data message** | Tín hiệu nền cập nhật dữ liệu | “Có dữ liệu mới” | Không tự mở màn hình; OS có thể trì hoãn/không chuyển. |
| **In-app banner** | App render khi foreground | “Có cập nhật” | Vẫn cần check quyền khi user chạm. |
| **Deep link ngoài app** | URL/app link từ email/web | Link tới R-101 | Cùng trust boundary, nhưng có thể bị nguồn ngoài giả mạo. |

Hệ thống **không được coi notification local là đáng tin tuyệt đối** chỉ vì do app tạo ở thời điểm trước: sau khi lên lịch, tài khoản hoặc quyền truy cập vẫn có thể thay đổi.

### 1.3. Hai ranh giới tin cậy

**Ranh giới 1 — Push payload/Intent/URL → route nội bộ.** Payload và Intents có thể thiếu trường, sai định dạng, cũ, trùng hoặc bị kích hoạt qua một entry point do bên ngoài có thể gọi. Cần **allowlist loại route, validate định danh/giới hạn kích thước, không mở URL tùy ý**.

**Ranh giới 2 — Route nội bộ → dữ liệu có bảo vệ.** Một route hợp lệ về cú pháp (ví dụ `report/R-101`) vẫn có thể dẫn đến tài nguyên thuộc tenant khác. Cần **xác thực và server-side authorization theo object**, không chỉ che màn hình bằng cờ `isLoggedIn`.

~~~mermaid
flowchart TD
    P["Notification tap / Intent / URL"] --> V{"Payload/schema hợp lệ?"}
    V -->|Không| S["Bỏ route, thông báo trung tính"]
    V -->|Có| I["PendingNavigationIntent (ID-only)"]
    I --> A{"Đã xác thực?"}
    A -->|Chưa| L["Login / chọn tài khoản hợp lệ"]
    L --> A
    A -->|Có| T{"Account/tenant phù hợp?"}
    T -->|Không| C["Chọn đúng tài khoản hoặc bỏ intent"]
    T -->|Có| R["Repository fetch + server object ACL"]
    R --> D{"Kết quả?"}
    D -->|200 authorized| N["Navigate/Render nội dung"]
    D -->|403| F["Không có quyền (không lộ chi tiết)"]
    D -->|404/410| M["Nội dung không khả dụng"]
    D -->|401| L
    D -->|Offline/5xx| O["Thử lại / nội dung đã cache nếu được phép"]
~~~

### 1.4. Quyền notification khác quyền xem nội dung

Android 13+ có `POST_NOTIFICATIONS` cho thông báo không được miễn trừ theo chính sách OS. iOS dùng cơ chế `UNUserNotificationCenter.requestAuthorization` cho notification presentation. **Hai loại quyền này không cấp quyền truy cập biên bản**. Người dùng đã cho phép hiển thị push chưa chắc được xem bất kỳ `reportId` nào; backend cần kiểm tra quyền xem trong mỗi request.

Ngược lại, khi user đã tắt notification permission, họ vẫn có thể xem R-101 bằng navigation bình thường **nếu tài khoản có quyền**. Không biến quyền hiển thị notification thành điều kiện bắt buộc để đọc nội dung.

### 1.5. Những trường hợp race thông thường

~~~text
T0: Server tạo event “R-101 được duyệt” cho account A.
T1: Thiết bị nhận notification N-101.
T2: A bị thu hồi quyền xem R-101.
T3: B đăng nhập trên cùng thiết bị.
T4: B nhấn notification N-101 vẫn còn ở notification tray.
~~~

Nếu app mở trực tiếp local cache R-101 mà không kiểm tra, B có thể nhìn thấy dữ liệu A. Đường xử lý đúng là **không tự mở dữ liệu A trong session B**, yêu cầu account phù hợp nếu product hỗ trợ chuyển tài khoản **do user chủ động**, rồi vẫn phải kiểm tra ACL; quyền đã bị thu hồi tại T2 thì trả `ACCESS_DENIED`.

### 1.6. Bộ bất biến để review

- **N1:** Notification chứa **route hint**, không chứa authorization.
- **N2:** Không có quyền theo từng tài nguyên thì không render dữ liệu nhạy cảm, kể cả trong cache.
- **N3:** Payload có thể bị giao lại/lặp; navigation không tạo duplicate side effect.
- **N4:** Route được kiểm tra **trước** khi tạo destination.
- **N5:** Login thành công không bảo đảm đúng tenant/tài khoản của notification.
- **N6:** Dữ liệu cũ có thể đã bị xóa/thay đổi; repository/server là nguồn truth theo policy.
- **N7:** Callback cũ không được điều hướng vào scene/account mới.
- **N8:** Lỗi offline không tự được gán là “không có quyền”.
- **N9:** Không đưa full content/token/địa chỉ riêng tư vào notification tray hay log.
- **N10:** Luồng bình thường trong app và luồng từ notification phải dùng **cùng service kiểm tra quyền**.

## 2. Thiết kế payload tối thiểu và an toàn

### 2.1. Payload mô tả ý định, không mô tả cả hồ sơ

Một payload logic phù hợp:

~~~json
{
  "schemaVersion": 1,
  "notificationId": "N-101",
  "eventType": "REPORT_APPROVED",
  "targetType": "REPORT",
  "targetId": "R-101",
  "accountHint": "A",
  "issuedAt": "2026-01-15T08:30:00Z"
}
~~~

**Đây là dữ liệu giả lập**, không phải payload FCM/APNs đúng cấu trúc gửi trực tiếp. Khi dùng FCM `data`, các giá trị thường phải serialize theo dạng string phù hợp SDK; khi dùng APNs, có container `aps` cùng custom keys. Adapter platform **map vào domain model trên**, không parse cả hai giao thức như thể có cùng JSON root.

`accountHint` chỉ gợi ý account cần được chọn; **không phải bằng chứng người dùng đã đăng nhập A**. `issuedAt` có thể giúp phân loại thông báo cũ nhưng **không thay server ACL**. `notificationId` không được dùng làm token bí mật; nó chỉ giúp telemetry/dedup khi được tạo ổn định.

### 2.2. Tối thiểu hóa nội dung ngoài màn hình khóa

Không gửi cả đối tượng:

~~~json
{
  "patientName": "Tên người thật",
  "fullReport": "Nội dung nhạy cảm...",
  "accessToken": "Bearer secret",
  "privateAddress": "Số nhà riêng tư...",
  "route": "https://untrusted.example/redirect?token=..."
}
~~~

Thông báo có thể xuất hiện trên **lock screen, wearable, notification history, hệ thống hỗ trợ accessibility, bản sao thiết bị và screenshot**. Mức độ hiển thị phụ thuộc quyền OS/cài đặt người dùng; app vẫn phải **giảm tối đa dữ liệu được đưa vào notification**. Một tiêu đề chung như **“Có cập nhật mới trong biên bản”** đôi khi phù hợp hơn tên/địa chỉ/nhận xét đầy đủ.

### 2.3. Định danh ổn định, không chuyển object qua navigation

Sử dụng `targetType + targetId` (và account/tenant hint khi cần) để mở lại bằng repository. Không đưa nguyên `Report`, `Parcelable` quá lớn, JSON nhạy cảm hay access token vào `Intent`, route arguments hoặc URL. Những đối tượng đó có thể **stale qua process death**, vượt giới hạn IPC hoặc lộ thông tin khi log/deep link.

### 2.4. Version và allowlist route types

Một parser chấp nhận:

~~~text
schemaVersion = 1
targetType = REPORT | TASK | INBOX
targetId   = stable opaque ID (định dạng phù hợp backend)
eventType  = allowlisted event
~~~

Những giá trị chưa hỗ trợ cần trả `UnsupportedPayload`, không tự ghép thành đường dẫn không giới hạn. Để app cũ xử lý push mới, có thể thiết kế **fallback mở hộp thư/thông báo chung**, không mở một màn hình được đoán từ chuỗi tùy ý.

### 2.5. TTL của notification và quyền truy cập

Có thể dùng `issuedAt/expiresAt` để:

- Không chuyển vào một lời nhắc quá cũ khi feature yêu cầu giới hạn thời gian.
- Ưu tiên notification mới hoặc dọn pending intents lỗi thời.
- Chống user experience ngớ ngẩn khi event đã được xử lý.

Nhưng **TTL client không phải cơ chế authorization**: người dùng vẫn cần ACL ở server. Đồng hồ thiết bị có thể sai, payload timestamp có thể bị giả ở entry point ngoài; không xác minh quyền bằng một so sánh thời gian trong app.

### 2.6. Phân biệt eventId và targetId

~~~text
notificationId = N-101 (một thông báo)
eventId = E-9001 (một sự kiện nghiệp vụ, nếu có)
targetId = R-101 (tài nguyên muốn mở)
tapActionId = V-1 (lượt thao tác UI, nếu cần)
~~~

Nhiều notification có thể trỏ tới cùng R-101; một event có thể gửi nhiều thiết bị. **Không dùng notificationId thay cho quyền hoặc khóa bản ghi**. Nếu đánh dấu “đã đọc” thì `notificationId` có thể là identity của inbox item; nếu lưu sửa report thì cần `reportId` và version/authorization riêng.

### 2.7. Không dựa vào title/body để suy route

Sai:

~~~text
if notification.title contains "R-101":
  navigate("report/R-101")
~~~

Ngôn ngữ, bản địa hóa, định dạng, tóm tắt và nội dung do người dùng nhập có thể đổi; title/body không phải cú pháp route. Route phải đến từ **metadata được parse/validate**, và đích vẫn phải qua ACL.

## 3. State machine cho ý định điều hướng được trì hoãn

### 3.1. Các trạng thái đủ để không mở sớm

Một mô hình miền:

~~~text
RECEIVED
  -> VALIDATED
  -> WAITING_FOR_APP_READY
  -> WAITING_FOR_AUTH
  -> WAITING_FOR_ACCOUNT
  -> CHECKING_ACCESS
  -> LOADING_CONTENT
  -> READY_TO_NAVIGATE
  -> CONSUMED

Failure/exit states:
  INVALID_PAYLOAD
  UNSUPPORTED_TARGET
  ACCESS_DENIED
  CONTENT_GONE
  NETWORK_UNAVAILABLE
  CANCELLED_BY_USER
  SUPERSEDED
~~~

`RECEIVED` có thể là lúc app nhận tap response chứ **không nhất thiết** là lúc push được giao tới thiết bị; đừng nhầm “delivered” với “user tapped”. Tại mỗi bước, cần xác định **định danh pending intent, scene, active account, navigation host**.

### 3.2. Bốn lần kiểm tra khác nhau

| Kiểm tra | Câu hỏi | Nguồn phù hợp |
| --- | --- | --- |
| **Payload validity** | Có route type/ID hợp lệ không? | Local parser với allowlist. |
| **Authentication** | Session/token hiện tại là của ai, còn hiệu lực không? | Auth/session service và server. |
| **Account/tenant selection** | Account đang dùng có đúng phạm vi của target không? | Local account context + backend verified membership. |
| **Object authorization** | User này có quyền `READ R-101` ngay bây giờ? | Backend policy/ACL khi fetch/authorize resource. |

**Đừng gộp “đã login” thành “được xem”**. Một nhân viên có thể đăng nhập hợp lệ nhưng không được mở biên bản khác workspace.

### 3.3. PendingNavigationIntent là dữ liệu nhỏ

Ví dụ:

~~~text
PendingNavigationIntent:
  route: ReportDetail(reportId = "R-101")
  source: NOTIFICATION_TAP
  notificationId: "N-101"
  accountHint: "A"
  createdAt: timestamp
  attemptGeneration: 42
  consumed: false
~~~

`PendingNavigationIntent` **không mang dữ liệu full report**. Nếu app cần giữ qua một lần đăng nhập lại hoặc process recreation, chỉ persist **định danh và mục đích tối thiểu** vào storage thích hợp với TTL/owner. Dữ liệu này cũng có thể nhạy cảm; không mặc định để trong `SavedStateHandle`, plain global singleton hay URL public vô hạn.

### 3.4. Chờ màn hình điều hướng sẵn sàng

Đặc biệt khi **cold start**, callback notification có thể đến trước:

- Dependency injection/container khởi tạo xong.
- Secure session store được mở.
- Database migration hoàn tất.
- Root navigator/NavHost/SwiftUI scene được gắn.
- Người dùng chọn account.

Do đó callback nên **ghi/đẩy một pending intent vào coordinator**, không gọi `navController.navigate()` trên một controller chưa có graph hoặc vào scene chưa tồn tại.

### 3.5. Consume một lần cho một tap, nhưng không nhầm với backend effect

Một tap event có thể bị chuyển đến `onCreate` và `onNewIntent` tùy launch mode/lifecycle; trong iOS có thể được xử lý qua delegate/scene coordination. Coordinator cần **không điều hướng hai lần do cùng một event**, nhưng nếu người dùng chủ động chạm lại cùng một thông báo trong tương lai, có thể muốn mở lại trang.

**Dedup một `tapEventId` của lần callback**, không cấm người dùng bao giờ mở R-101 lần hai chỉ vì `targetId` cũ đã xuất hiện. `CONSUMED` ở tầng navigation không có nghĩa “đã đọc” được commit trên server nếu chưa thực hiện operation được xác nhận.

### 3.6. Người dùng thay đổi ý định khi đang chờ login

Nếu app đang giữ route tới R-101 nhưng người dùng chọn vào một trang khác hoặc nhấn **Hủy**, thiết kế phải quyết định có:

- **Bỏ pending intent** sau explicit user cancellation.
- Giữ trong inbox để mở lại sau, thay vì tự pop màn hình cũ.
- Thay bằng tap mới, nếu chính sách ưu tiên sự kiện mới.

Không tự kéo user khỏi màn hình họ đang thao tác khi một callback/refresh cũ hoàn tất. **User intent hiện tại** là yếu tố đầu tiên của navigation UX.

### 3.7. State machine minh họa

~~~mermaid
stateDiagram-v2
    [*] --> Parsed
    Parsed --> Invalid: Payload invalid
    Parsed --> WaitingForApp: Valid route
    WaitingForApp --> WaitingForAuth: App ready but session absent
    WaitingForApp --> CheckingAccess: Session + account OK
    WaitingForAuth --> CheckingAccess: Login to appropriate account
    CheckingAccess --> Loaded: Authorized + content loaded
    CheckingAccess --> AccessDenied: Forbidden / tenant mismatch
    CheckingAccess --> Gone: Deleted / unavailable
    CheckingAccess --> Retryable: Offline / transient failure
    Loaded --> Consumed: Navigation host ready + user intent still active
    Retryable --> CheckingAccess: Explicit retry / safe recheck
    Invalid --> [*]
    AccessDenied --> [*]
    Gone --> [*]
    Consumed --> [*]
~~~

## 4. Xác thực và kiểm tra lại quyền truy cập tại thời điểm mở

### 4.1. Định nghĩa quyền nào phải được kiểm tra lại

Một màn hình chi tiết báo cáo R-101 có thể đòi:

~~~text
User authenticated?
Session token valid?
User belongs to workspace W-1?
User has READ_REPORT on R-101 right now?
R-101 is visible (not deleted/archived under policy)?
Any field-level redactions or role restrictions?
~~~

Các quyền này **có thể thay đổi sau khi server tạo notification**. Vì vậy server gửi push cho A lúc T0 không bảo đảm A hoặc thiết bị đó còn được phép đọc lúc T1. Notification service thường được thiết kế để đưa tin nhanh, không làm thay đổi kết quả chính thức của **resource authorization**.

### 4.2. Authentication không thay Authorization

**Authentication (AuthN):** xác định session/actor: A đang đăng nhập và token có thể được backend chấp nhận.

**Authorization (AuthZ):** backend kiểm tra A có quyền **READ báo cáo R-101** thuộc workspace W-1 không. Quyền này có thể dựa trên membership, role, record-level ACL, trạng thái report hoặc field-level policy.

Ví dụ:

~~~text
GET /reports/R-101
Authorization: Bearer <current-user-token>

Server:
  authenticate actor A
  load report owner scope
  check object-level READ permission
  return authorized representation (or 403/404)
~~~

**Không gửi token trong payload notification**. Client lấy credential từ session store được bảo vệ sau khi app đã mở; backend phải thực hiện kiểm tra quyền **trước khi trả dữ liệu nhạy cảm**. Một client bỏ nút đi hoặc chặn navigation bằng boolean không thể thay backend enforcement.

### 4.3. Kiểm tra server và tránh TOCTOU

Một cách rủi ro:

~~~text
GET /permissions?reportId=R-101 -> allowed=true
... time passes, access revoked ...
GET /reports/R-101 -> backend returns full content WITHOUT checking ACL
~~~

Đây là **time-of-check/time-of-use (TOCTOU)**. Kiểm tra quyền ở một endpoint rồi để endpoint lấy dữ liệu không kiểm tra nữa là sai. Nếu có preflight permission check để UX, **API trả nội dung vẫn phải tự kiểm tra ACL tại lúc đọc**. Đối với các action viết như approve/delete, mỗi POST/PATCH cũng phải kiểm tra authorization và version.

### 4.4. Token refresh không làm quyền cũ sống lại

Khi access token hết hạn:

1. Có thể refresh theo chính sách auth/session hiện hành.
2. Nếu refresh thất bại, đưa người dùng tới login phù hợp.
3. Sau login hoặc refresh, **kiểm tra lại user/account hiện tại** so với route.
4. **Fetch lại tài nguyên qua backend có ACL**, không mở dữ liệu cache cũ rồi chờ kiểm tra sau.
5. Nếu account bị thu hồi membership, `401` được giải quyết chưa chắc loại bỏ `403`.

Không tự lấy token của B để thử R-101 thuộc A. Nếu app hỗ trợ nhiều account, chỉ user mới được chủ động chọn/chuyển tài khoản, và backend vẫn phải kiểm tra phạm vi.

### 4.5. Server nên trả gì khi không có quyền?

Tùy threat model, backend có thể dùng:

- **401 Unauthorized:** thiếu/không hợp lệ thông tin xác thực.
- **403 Forbidden:** đã xác thực nhưng không được phép thao tác.
- **404 Not Found:** không tồn tại **hoặc** backend cố tình không xác nhận sự tồn tại của tài nguyên cấm.
- **410 Gone:** tài nguyên đã bị loại bỏ theo contract (không phải mọi API có).

UI không nên phân biệt chi tiết “R-101 tồn tại nhưng thuộc tài khoản khác” nếu điều đó tiết lộ sự tồn tại của dữ liệu. Một thông điệp trung tính:

> “Bạn không thể mở nội dung này bằng tài khoản hiện tại. Nội dung có thể không còn khả dụng hoặc bạn không có quyền truy cập.”

Nếu app biết chắc 404 là tài nguyên của chính user đã xóa và chính sách cho phép, có thể dùng thông điệp cụ thể hơn; nhưng **đừng cố suy ra tình trạng đối tượng từ push ID**.

### 4.6. Cache có thể vượt quyền nếu không kiểm soát

Giả sử A từng mở R-101, app cache toàn bộ nội dung, rồi A bị thu hồi quyền. B mở app và chạm notification:

~~~text
BAD:
  cache.get("R-101") -> render full report
  background GET /reports/R-101 -> 403
  close report later
~~~

**Dữ liệu đã lộ trước khi 403 đến**. Cách tốt hơn với nội dung nhạy cảm:

- Cache phân vùng theo account/tenant.
- Xóa/khóa truy cập cache khi logout/revoke theo policy.
- Trước khi hiển thị nội dung nhạy cảm từ notification, xác minh session/owner và freshness của authorization theo yêu cầu.
- Nếu không có mạng và **không thể xác minh quyền hiện tại**, nêu trạng thái **“Chưa thể kiểm tra quyền”** và **không tự render dữ liệu bảo vệ** trừ khi sản phẩm có một chính sách offline access đã thiết kế, được đánh giá và ràng buộc rõ.

**Offline-first không đồng nghĩa bypass ACL.** Có use case hợp lệ cho phép A mở dữ liệu cache trong một khoảng thời gian được cấp offline entitlement; nếu vậy phải có policy/expiry/account scope/cryptographic controls và test, không mặc định dùng bất kỳ dữ liệu cũ nào.

### 4.7. Quyền xem và quyền hành động là hai kiểm tra

Một notification action:

> **[Xem]** — chỉ tải/report.  
> **[Phê duyệt]** — thay đổi trạng thái report.

Quyền `READ_REPORT` không mặc nhiên cho phép `APPROVE_REPORT`. Với nút phê duyệt:

1. Nhận event/action từ OS.
2. Xác thực actor hiện tại đúng phạm vi.
3. Xác minh quyền `APPROVE_REPORT` ở backend.
4. Kiểm tra report version/state và yêu cầu confirmation nếu có tác động quan trọng.
5. Gửi mutation idempotent với operation ID; xử lý retry/replay.
6. Không tin metadata `canApprove:true` trong push như một quyền.

Với hành động quan trọng hoặc nhạy cảm, **mở màn hình xác nhận sau login** thường an toàn hơn thực hiện một thay đổi không thể đảo ngược ngay khi người dùng chạm action ở lock screen.

### 4.8. Field-level redaction

Người dùng có thể được xem báo cáo nhưng không được xem thông tin cá nhân, attachment hoặc vị trí chính xác. Server nên trả **representation đã lọc theo role/scope**; client không nên tải mọi field rồi che bằng CSS/Compose `if(role)`. Notification body cũng phải phù hợp với mức disclosure cho người nhận trước khi server biết người nào đang cầm thiết bị.

### 4.9. ACL thay đổi trong khi màn hình đang mở

Một lần kiểm tra lúc tap **không cấp quyền vĩnh viễn**. Nếu server có push sự kiện revoke, ứng dụng có thể chủ động đóng/redact nội dung khi nhận được. Nhưng vì push không bảo đảm delivery, các API fetch/update, websocket events và vòng đời foreground vẫn cần kiểm tra quyền thích hợp. Đối với dữ liệu cực nhạy cảm, đặt chính sách không dùng cache/stale data quá mức và bảo vệ screenshot/notifications khi phù hợp.

### 4.10. Không coi link có chữ ký là quyền nếu backend không xác minh

Một số sản phẩm dùng signed/deep links có token tạm. Nếu dùng, **backend phải xác minh chữ ký, audience, scope, expiry, single-use/revocation khi cần**. Không chỉ giải mã JWT hoặc thấy có trường `signed=true` ở client rồi trả toàn bộ dữ liệu. Đừng đưa bearer access token thông thường trong URL, nơi nó dễ lọt vào lịch sử, clipboard, logs hoặc screenshot.

## 5. Vòng đời ứng dụng: foreground, background, cold start và đổi tài khoản

### 5.1. Foreground — người dùng đang ở trong app

Khi app mở màn hình R-202 và nhận một notification cho R-101:

- Có thể hiển thị **in-app banner** hoặc OS notification tùy chính sách foreground.
- **Không tự động chuyển màn hình** chỉ vì một push đến; user chưa chạm.
- Nếu user chạm banner, tạo một route intent có ID/generation rõ.
- Nếu đang có form chưa lưu, tôn trọng unsaved changes/navigate policy.
- Kiểm tra access tại thời điểm user đồng ý mở.

Với iOS, `willPresent` là callback quyết định presentation trong foreground; nó **không phải** callback user chạm. Với Android, FCM `onMessageReceived` là nhận message khi SDK giao, không phải sự kiện người dùng chạm một notification đã hiển thị.

### 5.2. Background — app còn process nhưng UI chưa foreground

User chạm notification khi app đang ở nền:

~~~text
Tap -> OS delivers Activity Intent / UNNotificationResponse
     -> app activation / scene
     -> coordinator accepts validated pending route
     -> user session/account check
     -> repository authorization + content fetch
     -> navigate when root UI ready
~~~

Không giả background callback và UI callback chạy trên cùng thread, hoặc toàn bộ UI tree còn giữ đúng trạng thái cũ. **Recheck current session** sau khi app vào foreground là quan trọng, vì người dùng có thể đổi tài khoản trước đó.

### 5.3. Cold start — tap khi app chưa có tiến trình

Thứ tự có thể là:

~~~mermaid
sequenceDiagram
    actor U as User
    participant OS as Android/iOS
    participant Entry as Activity/UNUserNotificationCenter
    participant Auth as Session Store
    participant Nav as Navigation Coordinator
    participant API as Backend
    U->>OS: Tap notification N-101
    OS->>Entry: Deliver Intent / notification response
    Entry->>Nav: Submit validated target R-101
    Nav->>Nav: Wait for app root + database
    Nav->>Auth: Resolve active account/session
    alt Session absent
        Nav-->>U: Login / chọn tài khoản
        U->>Auth: Login to intended account
    end
    Nav->>API: GET R-101 with current session
    API-->>Nav: 200 authorized / 401 / 403 / 404 / failure
    Nav-->>U: Content OR safe error/fallback
~~~

**Không gọi `navigate()` ngay trong một callback lúc NavHost chưa initialized**. Với app đa cửa sổ, route phải gắn scene/host mà user thực sự tương tác, hoặc có chính sách chọn scene rõ ràng.

### 5.4. Sau process death, pending route không tự sống

Nếu event chỉ giữ trong singleton object, OS giết process giữa login và access check thì event mất. Có hai chiến lược:

1. **Không persist pending route:** sau restart user về inbox, notification vẫn có thể được chạm lại nếu còn; phù hợp một số use case rủi ro thấp.
2. **Persist pending route tối thiểu:** chỉ lưu `notificationId, targetType/ID, accountHint, expiry, generation` và có cleanup theo owner, sau restart re-validate **toàn bộ session/ACL**.

Không persist full report/secret vào state restore. **Tính bền của pending intent là yêu cầu UX**, không phải bằng chứng quyền được kế thừa qua restart.

### 5.5. Hai notification đến liên tiếp

User chạm N-101 cho R-101 rồi N-102 cho R-202 trong lúc N-101 đang tải:

~~~text
T0: Intent N-101 generation=7 -> checking ACL
T1: Intent N-102 generation=8 -> user explicitly wants R-202
T2: N-102 loads quickly -> ready, navigate R-202
T3: N-101 callback returns later
Expected: N-101 must not steal navigation from R-202
~~~

Một chính sách thường hợp lý với **tap liên tiếp trên một navigation host** là **latest explicit tap wins**. Trong sản phẩm hỗ trợ nhiều intents cùng lúc hoặc nhiều scene, chính sách có thể là queue, nhưng phải rõ **thứ tự, consumption, cancellation và owner**.

### 5.6. Account switch ngay giữa request

~~~text
T0: account A, sessionGeneration=15
T1: tap notification N-101 targeting R-101/A
T2: GET R-101 in flight using token A
T3: user logs out A, logs in B -> generation=16
T4: HTTP response to request under A arrives
Expected:
  discard/redact before UI B can render;
  do not attach R-101 to B navigation stack;
  do not cache A content in B partition.
~~~

**Request cancellation là tối ưu**, nhưng **session/account generation validation** là hàng rào correctness vì callback vẫn có thể về sau hủy. Cache owner và repository authorization phải bảo vệ ở cả data layer, không chỉ UI.

### 5.7. Thiết bị đã đăng xuất nhưng notification cũ còn trong khay

Sau logout, app có thể chủ động **hủy notification local/clear sensitive notifications** trong phạm vi OS hỗ trợ. Nhưng đã giao notification cho hệ điều hành có thể còn thấy một thời gian, và không bảo đảm mọi bản sao trên đồng hồ/lock screen được xóa ngay. **Vì vậy nội dung push cần tối thiểu ngay từ ban đầu**, và tap cũ phải an toàn ngay cả khi hủy không kịp.

### 5.8. Multi-window/multi-scene

Trên Android có multi-window/task stacks; iPadOS có nhiều scenes, có thể mở hai cửa sổ cùng lúc. Một singleton `navController` hoặc `selectedScene` toàn cục dễ đưa notification vào cửa sổ khác:

- Xác định scene/task chủ nhận OS interaction.
- Gửi route intent tới **navigation host** được chọn, không trực tiếp thay state của mọi scene.
- Tránh giữ `UIViewController`/`Activity` đã bị destroy trong singleton router.
- Với report chứa dữ liệu nhạy cảm, mỗi scene phải check **session generation/account scope** trước render.
- Nếu scene đích không sẵn, pending intent phải có policy fallback và không mất owner.

### 5.9. Không chồng vô hạn các màn hình chi tiết

Repeated taps tới R-101 không nên tạo back stack `Home → R-101 → R-101 → R-101` không có chủ ý. Sử dụng navigation semantics phù hợp (`launchSingleTop`, `popUpTo`, `singleTop`, replace, explicit stack) **sau khi route được xác minh**, và giữ khả năng back về màn hình hợp lý.

### 5.10. Notification không “mở app khi đến” theo mặc định

Push nhận được không phải lệnh tự đánh thức UI hoặc ép người dùng rời tác vụ hiện tại. Trên nhiều OS, silent/data push có thể bị delay, throttled hoặc không được giao; **không dùng push delivery làm nguồn sự thật duy nhất cho workflow quan trọng**. Khi app foreground/resume, đồng bộ trạng thái từ backend được phép, thay vì dựa việc đã nhận đủ mọi notification.

## 6. Android: PendingIntent và điểm vào Activity khi chạm thông báo

### 6.1. PendingIntent làm gì?

**PendingIntent** cho phép hệ thống hoặc app khác thực hiện một hành động đã được ứng dụng định nghĩa — ví dụ khởi chạy Activity khi người dùng chạm notification. Vì PendingIntent có thể tồn tại sau khi process tạo nó bị kết thúc, **không phụ thuộc vào một biến singleton RAM** để biết route.

Một notification content intent thường hướng tới **Activity** phù hợp; route ID được đưa vào Intent extras ở mức tối thiểu rồi được parse và authorize lại.

### 6.2. Minh họa tạo PendingIntent Android

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent

private const val EXTRA_TARGET_TYPE = "target_type"
private const val EXTRA_TARGET_ID = "target_id"
private const val EXTRA_NOTIFICATION_ID = "notification_id"

fun reportOpenPendingIntent(
    context: Context,
    notificationId: String,
    reportId: String,
    requestCode: Int
): PendingIntent {
    val intent = Intent(context, MainActivity::class.java).apply {
        action = "com.example.fieldnotes.OPEN_REPORT"
        putExtra(EXTRA_TARGET_TYPE, "REPORT")
        putExtra(EXTRA_TARGET_ID, reportId)
        putExtra(EXTRA_NOTIFICATION_ID, notificationId)
        flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    }
    return PendingIntent.getActivity(
        context,
        requestCode,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
~~~

`MainActivity` là Activity minh họa của app, chưa được định nghĩa trong snippet. **`requestCode` phải được tạo theo identity của notification một cách ổn định và có kế hoạch tránh collision**. Không dựa vào khác biệt của Intent extras để làm hai PendingIntent chắc chắn khác nhau: **PendingIntent matching dựa trên các thành phần của Intent qua `filterEquals` và requestCode/flags, không coi extras là identity**. Nếu hai notification dùng requestCode/action/data giống nhau và `FLAG_UPDATE_CURRENT`, một notification có thể mở sai `reportId` do extras bị thay.

### 6.3. FLAG_IMMUTABLE và FLAG_UPDATE_CURRENT không mâu thuẫn

- **`FLAG_IMMUTABLE`** hạn chế bên **gửi** PendingIntent sửa Intent khi thực hiện, là mặc định an toàn cho content navigation khi không cần mutable fill-in. Trên Android hiện đại cần chỉ định mutability theo quy định API.
- **`FLAG_UPDATE_CURRENT`** cho phép **app tạo PendingIntent** cập nhật extras của một PendingIntent tương ứng đang tồn tại. Nó không cho bên ngoài tự sửa tùy ý.
- **`FLAG_MUTABLE`** chỉ dùng khi chức năng thật sự cần, chẳng hạn một số inline-reply/RemoteInput patterns; chọn đúng phạm vi, component và test theo target SDK.

**Đừng lấy `FLAG_MUTABLE` để “sửa” lỗi notification mở sai target ID** nếu nguyên nhân là identity requestCode/extras. Phải sửa cách định danh PendingIntent.

### 6.4. Cẩn trọng unique identity của PendingIntent

Ví dụ bug:

~~~text
Notification N-101 -> report R-101, requestCode=0
Notification N-102 -> report R-202, requestCode=0
Both use same action/component and no distinct data URI
FLAG_UPDATE_CURRENT updates same PendingIntent
User taps N-101 -> may open R-202
~~~

Giải pháp:

- Dùng **requestCode** ổn định, không collision cho notification riêng.
- Hoặc dùng **data URI nội bộ khác nhau** và validate route khi nhận.
- Khi notification được cập nhật/đè lên cùng identity có chủ ý, dùng semantics replace một cách minh bạch.
- Nếu notificationId từ server dài/không nằm trong khoảng Int, không chỉ gọi `hashCode()` rồi giả không collision; có thể quản lý mapping requestCode trong local repository.

**Identity collision là lỗi định tuyến**, không phải lỗi permission; nhưng nó có thể trở thành rủi ro riêng tư nếu mở tài nguyên sai rồi render trước ACL.

### 6.5. Đưa user tới back stack hợp lý

Với Activity hierarchy truyền thống, `TaskStackBuilder` có thể xây **synthetic back stack** cho detail Activity khi phù hợp. Với một `MainActivity` chứa **Compose NavHost**, thường dùng một entry Activity rồi route qua NavController sau khi auth/ACL pass.

Tránh:

- Tạo một Activity task mới bất ngờ mỗi lần user chạm.
- Quay về màn hình login khi user ấn Back dù đã login hợp lệ.
- Đẩy detail trước splash/session restore.
- Bỏ qua unsaved changes từ Activity đã foreground.

Back stack là yêu cầu UX khác với **quyền xem dữ liệu**; cả hai phải được test.

### 6.6. Không dùng notification trampoline trên Android hiện đại

Android 12+ hạn chế **notification trampolines**: không nên dùng BroadcastReceiver/Service trung gian nhận tap rồi khởi chạy Activity như một cách vòng vo. Với content tap, **PendingIntent trực tiếp tới Activity** phù hợp, và Activity chuyển Intent sang route coordinator để kiểm tra quyền. Nếu notification có action chạy nền, có thể dùng Receiver/Service đúng loại action, nhưng **không lách hạn chế để ép launch Activity từ background**.

### 6.7. PendingIntent không phải access token

Ngay cả PendingIntent được hệ điều hành giữ lại cũng không cho người dùng **quyền backend**. Nó là khả năng khởi chạy một Intent theo hợp đồng OS, không phải chữ ký xác nhận actor được đọc R-101. Activity vẫn phải:

1. Validate extras/schema/target type.
2. Khởi tạo pending route.
3. Đọc session hiện tại.
4. Kiểm tra account/tenant.
5. Fetch report qua backend ACL.
6. Chỉ render khi authorized.

### 6.8. Android exported components và intent spoofing

Với notification PendingIntent explicit tới Activity nội bộ, cấu hình `android:exported` phù hợp app/launcher và entry points. Nếu một Activity được export cho App Links/deep links, **bất kỳ app/bên ngoài có thể kích hoạt entry point theo điều kiện platform**, nên:

- Parser không tin `Intent.data` hoặc extras.
- Không cho URL/route tùy ý điều hướng tới internal admin screens.
- Không thực hiện thao tác nhạy cảm chỉ vì Intent có `isTrusted=true`.
- Không đưa auth token vào extras hoặc URI.
- Server xác minh ACL trước khi trả dữ liệu.

Với external deep-link Activity, dùng intent filters/app link verification phù hợp, nhưng **verified host không thay object-level authorization**.

## 7. Android Kotlin: phân tích Intent thành route hợp lệ

### 7.1. Không điều hướng ngay trong onCreate hoặc onNewIntent

Activity có thể nhận Intent ở nhiều điểm:

~~~text
Cold start:
  OS -> MainActivity.onCreate(intent)

Existing Activity, supported launch mode:
  OS -> MainActivity.onNewIntent(intent)

Then:
  parse -> NotificationNavigationCoordinator.submit(...)
  await auth + navigation host readiness
~~~

`onNewIntent` phụ thuộc **launch mode và flags**; không giả mọi tap đều gọi nó. Đối với Activity đã tồn tại, nếu muốn `getIntent()/intent` phản ánh Intent mới, có thể gọi `setIntent(intent)` theo contract lifecycle. Nhưng **đừng replay cùng Intent trong mọi `onResume`** để khỏi mở report nhiều lần.

### 7.2. Parser Kotlin hạn chế target types

~~~kotlin
import android.content.Intent

sealed interface NotificationTarget {
    data class Report(val reportId: String) : NotificationTarget
    data class Task(val taskId: String) : NotificationTarget
    data object Inbox : NotificationTarget
}

data class ParsedNotificationTap(
    val notificationId: String,
    val target: NotificationTarget
)

fun parseNotificationTap(intent: Intent?): ParsedNotificationTap? {
    if (intent?.action != "com.example.fieldnotes.OPEN_REPORT") {
        return null
    }
    val notificationId = intent.getStringExtra("notification_id")
        ?.trim() ?: return null
    if (!notificationId.matches(Regex("[A-Za-z0-9_-]{1,80}"))) {
        return null
    }
    val rawId = intent.getStringExtra("target_id")
        ?.trim() ?: return null
    if (!rawId.matches(Regex("[A-Za-z0-9_-]{1,80}"))) {
        return null
    }
    val target = when (intent.getStringExtra("target_type")) {
        "REPORT" -> NotificationTarget.Report(rawId)
        "TASK" -> NotificationTarget.Task(rawId)
        else -> return null
    }
    return ParsedNotificationTap(notificationId, target)
}
~~~

**Đây là một định dạng ID giả để minh họa**, không phải định nghĩa chung của UUID, ULID, numeric ID hay ID thực của mọi backend. Trong sản phẩm thật, parser phải hỗ trợ đúng **định dạng server contract**; nếu muốn route `INBOX` không có target ID, thêm một nhánh schema riêng. `OPEN_REPORT` là action name ví dụ; hệ thống sử dụng nhiều target nên đặt tên trung tính và nhất quán.

**Parser chỉ bảo đảm cú pháp, không xác minh quyền hoặc tính tồn tại.** ID hợp lệ `R-101` vẫn có thể chỉ đến tài nguyên đã xóa hoặc của account khác.

### 7.3. Tích hợp vào Activity

~~~kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {
    // Trong app thật: inject coordinator có owner phù hợp.
    private val routeCoordinator: NotificationRouteCoordinator
        get() = (application as FieldNotesApp).routeCoordinator

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        acceptNotificationIntent(intent)
        // setContent { AppRoot(...) } hoặc init UI phù hợp.
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptNotificationIntent(intent)
    }

    private fun acceptNotificationIntent(intent: Intent?) {
        val parsed = parseNotificationTap(intent) ?: return
        routeCoordinator.submit(parsed)
    }
}
~~~

`FieldNotesApp` và `NotificationRouteCoordinator` là các thành phần **giả định được định nghĩa ở tầng kiến trúc**, snippet chưa phải dự án biên dịch độc lập. Coordinator chỉ **nhận target hợp lệ**, không điều hướng trong `onCreate`; UI host sẽ observe pending route sau khi ready. **Không lưu raw `Activity` trong singleton `routeCoordinator`**, để tránh memory leak và route tới Activity đã bị destroy.

### 7.4. Khi intent vừa là launcher vừa là notification

Đừng parse mọi Intent như notification. App có thể được mở từ:

- Launcher (`ACTION_MAIN`/`CATEGORY_LAUNCHER`).
- Một App Link/VIEW Intent.
- Notification content PendingIntent.
- Một shortcut hoặc external share target.

Từng entry point phải có **parser/allowlist** phù hợp và cuối cùng chuẩn hóa sang **một loại NavigationIntent domain**. Nếu Action không phải loại được hỗ trợ, bỏ qua hoặc mở trang mặc định. Không tự lấy `intent.data?.lastPathSegment` rồi coi mọi đường link là report ID.

### 7.5. Task stack và Intent extras có thể cũ

Nếu Activity được tái sử dụng và nhận một Intent mới khi đang mở R-101, `intent` cũ có thể vẫn còn trong state nếu app không cập nhật. Nhưng không nên **xóa mọi saved state** chỉ để xử lý notification: một form chưa lưu có thể bị mất. Cần xác định chính sách rõ cho pending route khi đang có unsaved changes, hỏi người dùng nếu cần.

### 7.6. Không điều hướng khi account chưa phù hợp

Một route `NotificationTarget.Report("R-101")` không có `accountHint` thì có thể:

- Dùng active account nếu sản phẩm chỉ có một account, rồi fetch server.
- Hỏi user chọn account nếu app hỗ trợ nhiều account và không thể xác định phạm vi.
- Trả lỗi an toàn nếu quyền không thể xác minh.

Nếu payload có `accountHint=A`, **không tự chuyển sang A bằng token đã lưu khi B đang dùng** mà không có chính sách và user action phù hợp. Mọi thử truy cập đều qua backend ACL.

### 7.7. Route idempotency khác backend idempotency

Nhận hai lần `onNewIntent` cho cùng tap có thể gây hai lần `navigate`; coordinator nên có **tap event ID/generation** để bỏ callback trùng và xử lý back stack. Đây là **idempotency ở UI**. Nếu tap action có side effect `markRead`, `approve`, `archive`, cần thêm **operation ID và server idempotency/authorization**; không gộp cả hai vào `reportId`.

## 8. Android Compose Navigation: kiểm tra quyền trước khi render

### 8.1. Ba lớp rõ trách nhiệm

~~~text
MainActivity / Intent Parser
    -> NotificationRouteCoordinator
        -> SessionRepository
        -> AccountContext
        -> ReportRepository (fetch with backend ACL)
            -> Domain outcome (AUTHORIZED / DENIED / GONE / NETWORK...)
    -> Compose NavHost / Screen state
~~~

**NavHost** quyết định destination/back stack; **ReportRepository** quyết định dữ liệu nào caller được nhận từ backend có authorization; **SessionRepository** xác định actor. Không để NavHost tự suy quyền qua `if (route != null)`.

### 8.2. Một mô hình kết quả domain cho Android

~~~kotlin
sealed interface OpenReportResult {
    data class Ready(val report: AuthorizedReport) : OpenReportResult
    data object LoginRequired : OpenReportResult
    data object AccountMismatch : OpenReportResult
    data object AccessDenied : OpenReportResult
    data object ContentUnavailable : OpenReportResult
    data object Offline : OpenReportResult
    data class TemporaryFailure(val safeCode: String) : OpenReportResult
}

data class AuthorizedReport(
    val id: String,
    val title: String,
    val version: String
)
~~~

Đây là **kiểu dữ liệu rút gọn**, không khẳng định `AuthorizedReport` được phép hiển thị mãi mãi sau khi nhận. Khi account/session đổi, phải **redact/clear** và đánh giá lại. Backend có thể chỉ trả phần dữ liệu user được phép xem.

### 8.3. Repository phải gắn quyền ở request lấy nội dung

~~~kotlin
interface AuthenticatedReportApi {
    // Backend tự authenticate actor và authorize READ on id.
    suspend fun loadReport(
        reportId: String,
        expectedAccount: String
    ): ApiReportResult
}

sealed interface ApiReportResult {
    data class Ok(val report: AuthorizedReport) : ApiReportResult
    data object Unauthorized : ApiReportResult
    data object Forbidden : ApiReportResult
    data object NotFound : ApiReportResult
    data object Offline : ApiReportResult
    data object Unavailable : ApiReportResult
}
~~~

**`expectedAccount` không phải userId mà client tự chọn để backend tin**. API client phải dùng session credential của account tương ứng; backend phải xác thực actor từ token/session và xác minh quyền object. Tham số ở đây giúp client **chặn request nhầm scope**; nó không thay server ACL.

### 8.4. Kotlin coordinator có session-generation guard

~~~kotlin
data class SessionSnapshot(
    val accountId: String?,
    val generation: Long
)

sealed interface RouteResolution {
    data class OpenReport(val id: String) : RouteResolution
    data object NeedLogin : RouteResolution
    data object WrongAccount : RouteResolution
    data object NoAccess : RouteResolution
    data object Missing : RouteResolution
    data object RetryLater : RouteResolution
    data object Stale : RouteResolution
}

suspend fun resolveReportTap(
    reportId: String,
    targetAccountHint: String?,
    sessionAtStart: SessionSnapshot,
    currentSession: () -> SessionSnapshot,
    api: AuthenticatedReportApi
): RouteResolution {
    val account = sessionAtStart.accountId
        ?: return RouteResolution.NeedLogin
    if (targetAccountHint != null && targetAccountHint != account) {
        return RouteResolution.WrongAccount
    }
    val result = api.loadReport(reportId, account)
    val now = currentSession()
    if (now.generation != sessionAtStart.generation ||
        now.accountId != account) {
        return RouteResolution.Stale
    }
    return when (result) {
        is ApiReportResult.Ok ->
            RouteResolution.OpenReport(result.report.id)
        ApiReportResult.Unauthorized -> RouteResolution.NeedLogin
        ApiReportResult.Forbidden -> RouteResolution.NoAccess
        ApiReportResult.NotFound -> RouteResolution.Missing
        ApiReportResult.Offline,
        ApiReportResult.Unavailable -> RouteResolution.RetryLater
    }
}
~~~

**Đây là logic minh họa trước navigation**, chưa có `tapGeneration`, `navigationHost` và storage của nội dung. Trong production, còn phải so sánh **event ID/generation của pending tap** (N-102 thay N-101), xác minh ID trong response khớp requested ID, và bảo đảm `AuthorizedReport` chỉ được lưu trong cache đúng account. **Đừng thực thi `navigate` với `Stale`**, kể cả khi HTTP response trả 200 trước đó.

### 8.5. Điều hướng tới route ID-only

Với Compose Navigation, một hướng:

~~~kotlin
// Chỉ minh họa phía UI sau khi RouteResolution.OpenReport được cấp.
fun navigateToAuthorizedReport(
    navController: androidx.navigation.NavHostController,
    reportId: String
) {
    val safeId = android.net.Uri.encode(reportId)
    navController.navigate("report/$safeId") {
        launchSingleTop = true
    }
}
~~~

**Encoding URL segment không phải authorization**. Màn hình `report/{reportId}` vẫn phải **load/observe dữ liệu bằng repository** và kiểm soát account, vì nó có thể được mở từ **navigation nội bộ, restore process state, App Links hoặc route khác**, không chỉ từ callback đã kiểm tra. Việc fetch preflight trước navigate có thể làm trùng request; thiết kế có thể dùng **route tới một guarded loading screen**, nơi guard/fetch diễn ra trước render. Invariant vẫn là **không hiển thị content nhạy cảm trước khi check**.

### 8.6. Đề xuất destination guard thay vì bypass từ notification

~~~text
Notification tap
    -> parse R-101
    -> GuardedReportEntry(route=R-101)
         loading ...
         -> check session/account/ACL using ReportRepository
         -> 200: render ReportDetail(R-101)
         -> 401: login return-to-intent
         -> 403: generic access denied
         -> 404/410: content not available
         -> offline: retry/manual inbox
~~~

Nếu app đã có một route guard chung, notification chỉ cần **đẩy intention** vào nó, không tự dựng một màn hình detail khác bỏ qua ACL. **Không để Splash/Onboarding truyền thẳng raw `intent.data` vào NavController**.

### 8.7. LaunchedEffect và recomposition

Anti-pattern:

~~~kotlin
@Composable
fun NotificationEntry(rawId: String, nav: NavHostController) {
    // SAI: thực hiện side effect trong composition body.
    nav.navigate("report/$rawId")
}
~~~

Composition có thể chạy nhiều lần; nếu side effect không được ràng buộc event/consumption state, sẽ tạo duplicate navigation. Có thể dùng `LaunchedEffect(pendingEventId)` để xử lý effect theo key và `collect` event từ ViewModel, **nhưng vẫn phải đánh dấu event đã consume đúng lúc** và kiểm tra nav host/session. **`LaunchedEffect` không thay permission check**.

### 8.8. ViewModel state không tự an toàn qua account switch

Khi logout/login, ViewModel có thể tồn tại qua một số navigation/lifecycle scope hoặc repository cache chưa bị clear. Cần reset dữ liệu nhạy cảm theo **session generation** và owner:

~~~text
onLogout:
  invalidate pending notification routes for A
  cancel/ignore in-flight reads started for A
  clear protected UI models / A-specific cache as policy requires
  navigate to neutral account-entry state
~~~

Nếu sản phẩm hỗ trợ account switch nhanh, có thể giữ dữ liệu A mã hóa phân vùng cho lần đăng nhập sau, nhưng **không render trong session B**.

### 8.9. Đa phiên bản Navigation Compose

Các API `NavHost`, `navigation-compose` và **type-safe routes** thay đổi theo phiên bản. Ví dụ `"report/$safeId"` mô tả cơ chế route string; dự án mới có thể dùng typed destination. Dù dùng API nào, **định danh phải validate, guard theo quyền và không truyền nguyên đối tượng nhạy cảm**.

## 9. FCM, notification channels và action taps trên Android

### 9.1. FCM notification message và data message có khác biệt hành vi

Tùy payload và trạng thái app:

- **Notification payload** có thể được SDK/hệ thống tự hiển thị khi app background, với click behavior được cấu hình thích hợp; callback nhận trong app có thể khác foreground.
- **Data payload** thường được chuyển cho app theo giới hạn FCM/OS, nhưng thời điểm/delivery không được bảo đảm trong mọi trạng thái.
- **Mixed notification + data** có thể khiến phần data đến với tap Intent ở một số nhánh background thay vì `onMessageReceived` như lúc foreground; cần test đúng message type/OS.

**Không viết một flow chỉ hoạt động khi `FirebaseMessagingService.onMessageReceived` luôn được gọi cho mọi message**. Nếu app tự xây notification từ data message, phải tạo PendingIntent đúng identity và xử lý tap ở Activity. Nếu hệ thống tự hiển thị notification, cần map các extras/click action theo contract FCM và app.

### 9.2. Chỉ parse dữ liệu được contract công bố

Ví dụ message data:

~~~json
{
  "notification_id": "N-101",
  "target_type": "REPORT",
  "target_id": "R-101",
  "schema_version": "1"
}
~~~

App không tin mọi key lạ/chuỗi trống hoặc `target_id` chứa đường dẫn. Nếu dữ liệu cần tin cậy nguồn gửi cho quyết định nghiệp vụ, backend xác thực truy cập tài nguyên vẫn là rào chắn cuối. **FCM message được giao tới thiết bị không phải bằng chứng backend đã grant ACL cho user hiện tại**.

### 9.3. Notification channel không phải đích điều hướng

Android 8+ dùng **notification channels** cho các loại thông báo (ví dụ `report_updates`, `reminders`). Channel quản lý hành vi trình bày/importance theo OS/user setting; **không mang quyền xem R-101**. Không chuyển quyền truy cập báo cáo dựa trên việc user bật/tắt một channel.

Khi một channel bị tắt, app không nên cố đăng channel mới mỗi lần để vượt sở thích người dùng. Màn hình inbox nội bộ vẫn có thể hiển thị cập nhật được phép.

### 9.4. POST_NOTIFICATIONS và hành vi khi từ chối

Trên Android 13+ và những trường hợp áp dụng permission:

- Xin `POST_NOTIFICATIONS` vào thời điểm phù hợp với giá trị người dùng.
- Nếu bị từ chối, app vẫn hoạt động qua inbox/foreground UI theo chức năng.
- Không tự động chuyển thẳng vào R-101 khi push đến để “bù” cho việc không được hiển thị notification.
- Không nhầm denial với backend 403.

Lưu ý một số notification/role có thể có exemption hoặc chính sách riêng theo OS; kiểm tra target SDK và tài liệu Android hiện hành.

### 9.5. Action buttons khác content tap

~~~text
Tap body -> OPEN_REPORT
Tap "Đã đọc" -> MARK_NOTIFICATION_READ
Tap "Xóa" -> DELETE_NOTIFICATION_FROM_INBOX
Tap "Phê duyệt" -> REQUEST_APPROVAL
~~~

Mỗi action phải được **allowlisted và xử lý theo user intent cụ thể**, không coi mọi tap đều là `OPEN_REPORT`. Với action có side effect, cần:

- Check account/session/ACL/role hiện tại.
- Xác định identity của action và chống replay.
- Có confirm/biện pháp an toàn cho tác động nhạy cảm.
- Không chỉ tin `intent.getBooleanExtra("authorized", true)`.
- Cân nhắc OS restriction khi chạy action receiver/service và notification trampoline.

### 9.6. Ví dụ xây notification với content intent

~~~kotlin
import android.app.NotificationManager
import android.content.Context
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

fun showReportUpdateNotification(
    context: Context,
    notificationId: String,
    reportId: String,
    requestCode: Int,
    systemNotificationId: Int
) {
    val tap = reportOpenPendingIntent(
        context, notificationId, reportId, requestCode
    )
    val notification = NotificationCompat.Builder(
        context, "report_updates"
    )
        .setSmallIcon(android.R.drawable.ic_dialog_info)
        .setContentTitle("Có cập nhật mới")
        .setContentText("Mở ứng dụng để xem nội dung được phép.")
        .setContentIntent(tap)
        .setAutoCancel(true)
        .build()

    val service = context.getSystemService(
        Context.NOTIFICATION_SERVICE
    ) as NotificationManager
    // Production: check channel and notification permission/
    // NotificationManagerCompat.areNotificationsEnabled().
    service.notify(systemNotificationId, notification)
}
~~~

**Đoạn code chỉ minh họa PendingIntent → notification.** Android 8+ cần tạo channel ID **`report_updates`** trước khi gửi, Android 13+ cần xử lý quyền notification khi áp dụng; `NotificationManager.notify` có thể bị hệ điều hành chặn nếu thiếu điều kiện. `systemNotificationId` cũng cần mapping không collision nếu muốn nhiều notification cùng tồn tại. Không chạy mã này như thể đã hoàn thiện permission/channel/error handling.

### 9.7. Notification auto-cancel không xóa data business

`setAutoCancel(true)` làm notification có thể biến mất khỏi khay sau khi user chạm, nhưng **không đánh dấu server event “đã đọc”**, không đồng bộ inbox và không cấp quyền xem report. Nếu muốn server `markRead`, cần mutation riêng với authentication/authorization, idempotency và trạng thái lỗi hợp lý.

### 9.8. FCM token không phải user identity vĩnh viễn

Token thiết bị/FCM registration có thể đổi, thuộc một app instance và có thể gắn với một hoặc nhiều lần đăng nhập theo mô hình server. Khi logout:

- Gỡ/đổi liên kết token với account theo backend policy.
- Không gửi notification nhạy cảm cho chủ tài khoản trước nếu thiết bị đã đổi owner.
- Xử lý duplicate/late notifications còn nằm trong khay.
- Không coi token push là bearer token để mở nội dung.
- Với token refresh, server registration phải được cập nhật qua authenticated API thích hợp.

**Xóa token khỏi server không bảo đảm thu hồi mọi notification đã hiển thị trước đó**, nên thiết kế tap guard vẫn bắt buộc.

## 10. iOS: UNUserNotificationCenterDelegate và sự kiện chạm thông báo

### 10.1. Phân biệt nhận, hiển thị và tương tác

Trong hệ sinh thái Apple, các API thường gặp:

| API/callback | Vai trò | Không tự có nghĩa |
| --- | --- | --- |
| `UNUserNotificationCenter.requestAuthorization` | Xin quyền hiển thị notification theo lựa chọn OS. | Người dùng được phép đọc nội dung nghiệp vụ. |
| `UNUserNotificationCenterDelegate.willPresent` | App đang foreground; quyết định presentation được phép. | User đã chạm notification. |
| `UNUserNotificationCenterDelegate.didReceive response` | Nhận một **user interaction response**, gồm chạm body/action. | Backend đã cho xem target. |
| `UNNotificationResponse.actionIdentifier` | Phân biệt default tap, dismiss/action tùy category. | Mọi action đều là mở detail. |
| `UNNotificationRequest.content.userInfo` | Mang custom metadata được gửi/đặt lịch. | Metadata là dữ liệu trusted/đã validate. |
| `UIApplicationDelegate` hoặc scene lifecycle | Kết nối entry/cold start/foreground với app. | Navigator/scene đã sẵn sàng ngay lúc callback. |

**Không tự điều hướng trong `willPresent`**. App có thể chỉ nhận notification ở foreground mà user không muốn mở. Navigation bắt đầu khi người dùng chạm notification hoặc action có ý nghĩa phù hợp.

### 10.2. Một payload APNs logic

Ví dụ JSON minh họa từ backend:

~~~json
{
  "aps": {
    "alert": {
      "title": "Có cập nhật mới",
      "body": "Mở ứng dụng để xem nội dung."
    },
    "sound": "default"
  },
  "schemaVersion": 1,
  "notificationId": "N-101",
  "targetType": "REPORT",
  "targetId": "R-101",
  "accountHint": "A"
}
~~~

Đây là **ví dụ payload**, không có chứng nhận đã gửi thành công qua APNs và phải đối chiếu giới hạn payload/APNs headers/cấu hình phát hành thực. Tất cả custom fields cần parse an toàn. **Đừng đưa access token, số căn cước, nội dung hồ sơ hoặc địa chỉ nhạy cảm vào `aps.alert`**: nội dung có thể hiện trên lock screen trước khi ứng dụng xác minh session.

### 10.3. Nhận body tap và action button

Trong `UNNotificationResponse`, `actionIdentifier` giúp phân biệt:

~~~text
UNNotificationDefaultActionIdentifier
  -> user tapped notification body
  -> open content intent after guard

UNNotificationDismissActionIdentifier
  -> notification dismissed (nếu category/handler áp dụng)
  -> không tự mở report

Custom "OPEN_REPORT"
  -> user explicitly chose view

Custom "APPROVE_REPORT"
  -> authorization + confirmation + versioned mutation
~~~

**Không mở R-101 cho mọi response**. Một custom action như “Phê duyệt” có tác động nghiệp vụ khác “Xem”; handler phải xác thực/kiểm tra `APPROVE_REPORT` ở server và chống replay. Tránh thực hiện action nhạy cảm qua một callback không có UI khi màn hình khóa/thiết bị đang trong trạng thái không phù hợp.

### 10.4. Swift: parser trả mục tiêu kiểu domain

~~~swift
import Foundation
import UserNotifications

enum NotificationDestination: Equatable {
    case report(id: String)
    case task(id: String)
    case inbox
}

struct NotificationTap: Equatable {
    let notificationId: String
    let destination: NotificationDestination
    let accountHint: String?
}

func parseNotificationResponse(
    _ response: UNNotificationResponse
) -> NotificationTap? {
    let action = response.actionIdentifier
    guard action == UNNotificationDefaultActionIdentifier ||
          action == "OPEN_REPORT" else {
        return nil
    }
    let info = response.notification.request.content.userInfo
    guard let version = info["schemaVersion"] as? Int,
          version == 1,
          let notificationId = info["notificationId"] as? String,
          let targetType = info["targetType"] as? String,
          let targetId = info["targetId"] as? String else {
        return nil
    }
    let allowed = "^[A-Za-z0-9_-]{1,80}$"
    guard notificationId.range(
              of: allowed, options: .regularExpression
          ) != nil,
          targetId.range(
              of: allowed, options: .regularExpression
          ) != nil else {
        return nil
    }
    let destination: NotificationDestination
    switch targetType {
    case "REPORT":
        destination = .report(id: targetId)
    case "TASK":
        destination = .task(id: targetId)
    default:
        return nil
    }
    return NotificationTap(
        notificationId: notificationId,
        destination: destination,
        accountHint: info["accountHint"] as? String
    )
}
~~~

**Code này chỉ là parser**, chưa kiểm tra identity/tài khoản hoặc tải dữ liệu. Dữ liệu `schemaVersion` có thể được serialize thành **Int/String** khác nhau giữa provider/integration; production cần **schema contract rõ** và parser chỉ chấp nhận biểu diễn đã phê duyệt. Biểu thức ID là fixture, phải điều chỉnh nếu backend dùng UUID có định dạng khác; parser `inbox` riêng có thể không cần targetId.

### 10.5. Swift: giao sự kiện cho coordinator thay vì mở UI ngay

~~~swift
import UIKit
import UserNotifications

final class AppDelegate: NSObject,
    UIApplicationDelegate, UNUserNotificationCenterDelegate {

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        UNUserNotificationCenter.current().delegate = self
        // Configure other app services and scene routing as needed.
        return true
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler:
            @escaping () -> Void
    ) {
        let tap = parseNotificationResponse(response)
        Task { @MainActor in
            if let tap {
                NotificationEntryStore.shared.submit(tap)
            }
            // Complete OS callback promptly after safely handing off
            // the event; do not await backend network here.
            completionHandler()
        }
    }
}
~~~

`NotificationEntryStore` là component minh họa ở mục sau; code cần được nối với lifecycle của app và phiên bản Swift Concurrency/actor rules cụ thể. **Completion handler của OS không nên đợi gọi backend**, vì có thể chậm/timeout. Nếu sản phẩm yêu cầu khôi phục pending tap sau process death, sự kiện phải được lưu tối thiểu **bền vững và đúng privacy scope** trước khi coi là đã handoff, thay vì chỉ đặt trong một singleton RAM.

### 10.6. Chọn delegate owner đủ sớm

Với SwiftUI `App`, có thể tích hợp `UIApplicationDelegateAdaptor` nếu app target/architecture phù hợp:

~~~swift
import SwiftUI

@main
struct FieldNotesApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self)
    private var appDelegate

    var body: some Scene {
        WindowGroup {
            RootView()
        }
    }
}
~~~

`RootView` là placeholder minh họa. Trong ứng dụng thật, kết nối NotificationEntryStore/scene coordinator qua dependency injection hoặc environment. AppDelegate cần được tạo/đăng ký **đủ sớm** để nhận notification response khi cold start. **Không** đăng ký delegate chỉ lúc một màn hình detail xuất hiện, vì tap có thể đến khi màn hình đó chưa tồn tại.

### 10.7. NotificationEntryStore cần clear sau consumption

Một phiên bản đơn giản, **chỉ minh họa ứng dụng một cửa sổ**:

~~~swift
import Combine
import Foundation

@MainActor
final class NotificationEntryStore: ObservableObject {
    static let shared = NotificationEntryStore()

    @Published private(set) var pendingTap: NotificationTap?
    private var generation: UInt64 = 0

    func submit(_ tap: NotificationTap) {
        generation &+= 1
        pendingTap = tap
    }

    func consume(_ tap: NotificationTap) {
        if pendingTap == tap {
            pendingTap = nil
        }
    }
}
~~~

**Giới hạn cố ý:** store này không persist qua process death, không phân biệt hai lần tap cùng nội dung và không có owner/scene generation. `generation` ở trên chưa được đưa vào token callback. Đây không phải router sản xuất hoàn chỉnh; với app đa scene hoặc cần restore qua login, dùng **event ID theo tap**, pending queue có TTL, owner/scene state, session generation và durable persistence được bảo vệ khi cần. **Một singleton không được giữ full report hoặc quyền truy cập giả**.

### 10.8. Đưa tap vào root UI khi sẵn sàng

Một coordinator phù hợp nên:

~~~text
UNNotificationResponse
  -> Parser -> PendingNavigationIntent
  -> Root/scene ready?
  -> SessionRepository resolves account
  -> Account match?
  -> ReportRepository GET R-101 (backend ACL)
  -> 200: render authorized data / navigation
  -> 401: login
  -> 403/404: safe fallback
  -> offline: retry UI, no stale protected content
~~~

**Không chỉ gán `NavigationPath.append("R-101")` trong `AppDelegate`** khi path/scene chưa có, và không assume `onAppear` chỉ chạy một lần. Lúc app cold start hoặc có scene khác, callback cần đứng trong pending state tới khi navigation host thực sự sẵn sàng.

### 10.9. Foreground presentation trong iOS

~~~swift
func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    willPresent notification: UNNotification,
    withCompletionHandler completionHandler:
        @escaping (UNNotificationPresentationOptions) -> Void
) {
    // Chọn presentation policy rõ khi app foreground.
    completionHandler([.banner, .sound])
}
~~~

**Ví dụ này thuộc implementation UNUserNotificationCenterDelegate**, chỉ mô tả presentation policy. Không được auto-navigate chỉ vì callback chạy. Với các phiên bản iOS/deployment target, những presentation options khả dụng có thể khác; kiểm tra SDK, settings và tránh làm phiền khi người dùng đang xem đúng nội dung.

### 10.10. iOS local notification cũng có route rủi ro

Một local notification được lên lịch hôm qua có thể mang `userInfo["targetId"]="R-101"`. Hôm nay account A logout, B login, hoặc R-101 đã bị xóa. Tap local notification vẫn phải:

- Parse `userInfo` theo schema.
- Kiểm tra account/session hiện tại.
- Fetch/authorize tài nguyên nếu cần.
- Không render local cache A trong account B.
- Có fallback cho nội dung không còn khả dụng.

“Local” chỉ nói **nguồn tạo notification**, không là dấu bảo đảm quyền truy cập hôm nay.

## 11. iOS SwiftUI, scene lifecycle và guarded navigation

### 11.1. Các lớp owner cần tách

~~~text
AppDelegate / NotificationCenter delegate
     -> App-level pending intent coordinator
          -> choose scene owner
               -> Scene-level NavigationStore / NavigationPath
                    -> AuthSession
                    -> AccountContext
                    -> ReportRepository/Backend ACL
                    -> authorized detail or fallback
~~~

Không giữ `NavigationPath` của một scene **toàn cục** rồi dùng chung giữa hai cửa sổ iPad. App-level queue chỉ quyết định **sự kiện nào cần xử lý**; scene-level navigation được thực hiện trên đúng cửa sổ. Nếu app chỉ có một scene, mô hình có thể giản lược, nhưng việc hỗ trợ multi-scene cần ownership policy riêng.

### 11.2. SwiftUI root nhận pending event

Pseudocode:

~~~swift
struct RootView: View {
    @StateObject private var entry = NotificationEntryStore.shared

    var body: some View {
        MainAppShell()
            .onReceive(entry.$pendingTap) { tap in
                guard let tap else { return }
                // Submit tap to a separate async coordinator:
                // session -> account -> backend ACL -> navigation.
                // Do not directly render target content here.
            }
    }
}
~~~

`MainAppShell` chưa được định nghĩa và `NotificationEntryStore` còn thiếu multi-scene support; snippet chỉ cho thấy **nơi UI quan sát intent**. Production phải cài đặt **async task cancellation, generation check, consume đúng event sau xử lý, account-scoped routing**. Nếu dùng SwiftUI `Observation` thay Combine hoặc iOS phiên bản khác, thay cách observe cho phù hợp.

### 11.3. Async resolution với session generation

~~~swift
struct SessionSnapshot: Equatable {
    let accountID: String?
    let generation: Int
}

enum ReportOpenOutcome {
    case authorized(ReportSummary)
    case loginRequired
    case accountMismatch
    case accessDenied
    case unavailable
    case retryLater
    case stale
}

struct ReportSummary {
    let id: String
    let title: String
}

protocol ReportAccessGateway {
    func fetch(
        reportID: String,
        accountID: String
    ) async -> ReportOpenOutcome
}

func resolveNotificationReport(
    reportID: String,
    accountHint: String?,
    original: SessionSnapshot,
    currentSession: () async -> SessionSnapshot,
    gateway: ReportAccessGateway
) async -> ReportOpenOutcome {
    guard let account = original.accountID else {
        return .loginRequired
    }
    if let hint = accountHint, hint != account {
        return .accountMismatch
    }
    let outcome = await gateway.fetch(
        reportID: reportID,
        accountID: account
    )
    guard await currentSession() == original else {
        return .stale
    }
    return outcome
}
~~~

**Backend phải tự xác thực actor từ credential và authorize `READ reportID`**; `accountID` gửi từ client không được dùng làm quyền. Ví dụ chưa kiểm tra `tapGeneration` hoặc UI scene owner, và `ReportSummary` phải được phân vùng theo account. **Không cập nhật NavigationPath khi `.stale`**, kể cả gateway đã trả authorized tại thời điểm request trước đó.

### 11.4. Khi user đăng nhập lại

Đối với một pending report route:

~~~text
Tap N-101 (report R-101, account A)
  -> no active session
  -> login screen with neutral explanation
  -> user logs in account B
  -> account mismatch: do NOT open R-101
  -> offer account selection if supported
  -> user selects A, auth succeeds
  -> backend checks READ R-101
  -> authorized -> render; denied -> fallback
~~~

**Login và account selection không được tự đồng nhất**. Nếu user cố ý đăng nhập B, app không được dùng secret/session cũ của A chỉ để “hoàn thành navigation”.

### 11.5. Khi iOS mở app vào nhiều scenes

Trên iPadOS, một cửa sổ có thể đang ở R-202 trong khi tap notification nhắm R-101:

- Xác định scene OS đã kích hoạt hoặc một scene do app chọn theo policy.
- Chuyển pending route tới scene đó.
- Kiểm tra scene còn sống trước khi commit NavigationPath.
- Không tự đồng bộ các NavigationPath của toàn bộ scenes.
- Với mỗi scene, vẫn kiểm tra active account/session và callback generation.

Nếu UI không thể xác định scene đích một cách an toàn, có thể mở một **trang thông báo/inbox trung tính** cho người dùng chọn lại, thay vì ép mở content vào scene tùy ý.

### 11.6. Hành động từ notification khi app chưa mở khóa

iOS notification actions có thể được thực hiện theo loại action và trạng thái thiết bị; có những action có option yêu cầu authentication/foreground. Với nội dung nhạy cảm:

- Chọn category/action flags phù hợp để yêu cầu mở app hoặc xác thực khi cần.
- Không xử lý approve/delete nhạy cảm bằng **một callback chạy nền** nếu actor chưa được xác minh.
- Không đưa full report vào notification response.
- Kiểm tra quyền server và version ngay lúc thực hiện mutation.
- Cung cấp UI thông báo hành động thất bại thay vì giả đã thành công khi user chỉ chạm.

### 11.7. SwiftUI và dữ liệu được khôi phục từ state cũ

Nếu `NavigationPath` hoặc `SceneStorage` khôi phục một route detail sau process restart, entry đó **cũng không được bypass access guard**. Màn hình detail cần lấy dữ liệu từ repository theo active session và backend ACL; không coi việc route tồn tại trong state restore là bằng chứng quyền từng được cấp sẽ còn mãi.

### 11.8. Content unavailable không nên bật vòng lặp login

Nếu backend trả 404 hoặc content bị xóa, **đăng nhập lại không chắc sửa được**. UI nên cung cấp **“Về danh sách / Mở hộp thư”**, không liên tục đưa người dùng từ login sang route rồi quay lại login. Tương tự với 403 đúng nghĩa: nếu quyền bị thu hồi, retry nhanh hoặc đổi token liên tục không làm được phép truy cập.

### 11.9. Vòng đời notification response và OS callback

Không đợi một lời gọi network dài trong `didReceive response` rồi mới gọi `completionHandler`. Handoff một intent nhỏ, có thể persist nếu yêu cầu sản phẩm, rồi hoàn tất callback theo contract. Nếu xử lý network tiếp tục sau đó, dùng **foreground/async lifecycle** và state phù hợp; iOS không hứa task sống vô hạn sau khi người dùng rời app hoặc process bị kill. **Các callback và actor execution constraints cần được kiểm chứng với deployment target/Swift version**.

## 12. iOS APNs, FCM bridge và thông báo có dữ liệu nhạy cảm

### 12.1. APNs là hệ thống giao nhận, không phải kiểm tra ACL

APNs chuyển payload tới thiết bị theo khả năng và chính sách hệ thống. Backend phát push phải xác định người nhận ở thời điểm gửi, nhưng quyền có thể thay đổi **sau gửi**. Hệ thống vẫn cần **authorize at open time**; không coi một APNs token hay device token là chứng minh actor hiện tại được phép đọc report.

### 12.2. FCM trên iOS vẫn dùng các cơ chế Apple để hiển thị

Nếu ứng dụng dùng Firebase Cloud Messaging trên iOS, FCM làm cầu nối/điều phối push đến APNs theo cấu hình sản phẩm; **tap UI và authorization vẫn cần xử lý đúng theo các callback notification của nền tảng hoặc tích hợp SDK thực tế**. Không copy nguyên flow Android `FirebaseMessagingService.onMessageReceived` sang iOS rồi giả nó hoạt động giống nhau.

### 12.3. Silent push có thể bị trì hoãn và không mở màn hình

Một `content-available`/silent push có thể dùng để báo app có dữ liệu mới, nhưng iOS quản lý delivery/background execution; nó có thể bị trì hoãn hoặc không giao tùy điều kiện. Không dựa vào silent push làm cách bắt buộc cập nhật quyền ngay mọi lúc. Khi user thực sự chạm alert hoặc mở app, **reconcile session/content state** qua backend phù hợp.

### 12.4. Notification Service Extension không phải chỗ bỏ qua AuthZ

iOS có **Notification Service Extension** cho một số thông báo để sửa nội dung trước khi hiển thị, nhưng nó có thời gian/quyền/đời process riêng. Extension không phải màn hình đăng nhập, không nên tự fetch toàn bộ hồ sơ nhạy cảm chỉ để dựng body notification, hoặc dùng storage/shared credentials vượt privacy boundary. **Quyền xem nội dung vẫn được kiểm tra khi app mở**.

### 12.5. Push token rotation và logout

Khi account đổi:

1. Backend cập nhật mapping device/APNs/FCM token với account hợp lệ.
2. Thu hồi registration thuộc account cũ theo policy.
3. Giảm payload nhạy cảm do notification cũ vẫn có thể còn được OS hiển thị.
4. Tap cũ không thể dùng session B để đọc dữ liệu A.
5. Khi token rotate, app re-register qua authenticated API và không coi token push là access token.

### 12.6. Notification permission và Focus/Summary

Người dùng có thể bật Focus, Scheduled Summary, Notification Settings hoặc tắt quyền hiển thị; **độ trễ/thời điểm hiển thị không nằm hoàn toàn trong quyền kiểm soát ứng dụng**. Một notification có thể được chạm **rất lâu sau event phát sinh**, nên `issuedAt` chỉ hỗ trợ UX aging, còn ACL và trạng thái tài nguyên phải đọc lại.

### 12.7. Deep-link routing phải thống nhất giữa Apple và Android

Một payload domain chung như `targetType=REPORT,targetId=R-101` nên dẫn vào cùng **domain guard** trên Android và iOS:

~~~text
Platform adapter
  Android Intent/FCM
  iOS UNNotificationResponse/APNs
      -> parse canonical target
      -> account/session/object permission check
      -> guarded screen or safe fallback
~~~

**Chia sẻ domain logic không xóa khác biệt lifecycle SDK**. Một Flutter/React Native/Kotlin Multiplatform bridge vẫn phải quản lý Android PendingIntent identity, iOS scene/delegate response và permission semantics riêng.

## 13. Deep links, App Links và Universal Links

### 13.1. Notification tap và link ngoài có cùng bước guard

Một ứng dụng có thể mở R-101 từ:

~~~text
Notification N-101
Email with https://example.org/reports/R-101
Web page sharing a link to R-101
Android App Link
iOS Universal Link
Internal button in Inbox
~~~

Các entry points khác nhau về cơ chế OS và độ tin cậy của nguồn, nhưng cuối cùng đều nên tạo **NavigateToReport(reportId)** và chạy cùng **authentication/account/ACL check**. Không có “đường tắt được tin” chỉ vì sự kiện đến từ inbox của app hoặc một host đã được xác minh.

### 13.2. Allowlist URL và từ chối open redirect

Anti-pattern:

~~~text
push.data.url = "https://arbitrary.example/next?token=..."
app opens push.data.url blindly
~~~

Nếu app hỗ trợ external URLs, cần:

- Dùng **allowlist schemes/hosts/routes** hoặc map target ID vào route nội bộ.
- Từ chối `javascript:`, `file:`, `content:` hoặc deep link tới internal admin/unsafe targets nếu không có use case.
- Kiểm tra URL encoding, phần path, query, kích thước và định danh.
- Không chuyển token/session/PII qua URL hoặc referrer.
- Không cho thông báo chỉ định `webviewUrl` tùy ý rồi hiển thị trong WebView có JS bridge quyền cao.

Một **Verified App Link/Universal Link** giúp hệ điều hành liên kết domain với app, **không biến query/path parameter thành dữ liệu trusted** và không cấp quyền backend.

### 13.3. Android App Links và exported Activities

Với Android, App Links có thể dùng `https` Intent filters và domain verification (Digital Asset Links) để hệ thống định tuyến domain được kiểm chứng tới app. Khi Activity nhận `ACTION_VIEW`:

1. Parse scheme/host/path theo allowlist.
2. Validate ID/route type và required fields.
3. Tạo pending domain intent.
4. Resolve auth + owner + ACL.
5. Điều hướng qua guarded destination.

Không lấy `intent.data?.pathSegments?.last()` và mở dữ liệu ngay, vì host, path hoặc segment có thể không nằm trong contract, và Activity export có thể nhận input do bên ngoài chủ động gửi.

### 13.4. iOS Universal Links và scene routing

iOS Universal Links yêu cầu domain association/capabilities phù hợp. App có thể nhận user activity/link từ lifecycle theo UIKit/SwiftUI/scene khác nhau. Đây là **đường input thứ hai** bên cạnh `UNNotificationResponse`:

~~~text
UNNotificationResponse -> NotificationAdapter -> Domain intent
NSUserActivity / onOpenURL -> URLAdapter -> Domain intent
                                           |
                                           v
                          Shared authorization + navigation guard
~~~

Với nhiều scenes, tránh gọi một global NavigationPath cho mọi cửa sổ. **Không tự mở cùng route hai lần** nếu một tương tác OS có cả link callback và notification callback; dedup theo event source/ID, đồng thời không cấm user mở lại khi chủ động chạm một lần khác.

### 13.5. Server redirects và final URL

Nếu một push chứa URL từ hệ thống đối tác, app có thể gặp HTTP redirects. **Không tự follow redirect tới arbitrary domain trong một WebView có session token**, hoặc bỏ kiểm tra host sau redirect. Khi payload chỉ cần mở báo cáo nội bộ, tốt nhất dùng **targetType + targetId**, repository fetch dữ liệu theo API; không cần trỏ browser tới raw URL.

### 13.6. Route versioning khi app/backend nâng cấp

Ví dụ app cũ nhận `targetType=INSPECTION` chưa được hỗ trợ:

- Parser trả `UnsupportedTarget`.
- UI có thể mở inbox và nói “Cập nhật ứng dụng để xem nội dung này” nếu có căn cứ.
- Không đoán INSPECTION là REPORT bằng tên giống nhau.
- Server có thể phát payload schema tương thích theo app version khi product cần.

**Schema upgrade không được làm mất khả năng từ chối input lạ một cách an toàn**.

### 13.7. Không có deep link hợp lệ vẫn có thể có inbox

Một notification “Có thông báo mới” không nhất thiết phải có target report cụ thể. Nó có thể mở **Inbox** qua route `INBOX`, nơi danh sách thông báo được backend lọc theo user hiện tại. Nếu một notification ID đã hết hạn, không tự đưa user tới một report đoán từ title; có thể hiển thị inbox hoặc giải thích nội dung không còn khả dụng.

### 13.8. Liên kết được chia sẻ không cấp quyền

User A copy một URL đến R-101 rồi gửi B. Nếu B không có quyền, backend phải từ chối. App không được suy `linkWasShared=true` đồng nghĩa quyền được cấp. Nếu sản phẩm có **invitation/share link có quyền tạm**, backend cần tokenized sharing protocol riêng (audience, expiry, revocation, scope, replay control); không dùng notification target ID đơn giản như bearer access key.

## 14. Xử lý nội dung đã bị xóa, hết quyền, không có mạng và version cũ

### 14.1. Phân loại response, đừng gộp tất cả thành “Không tìm thấy”

| Tình trạng lúc tap | Tầng quan sát | Hành vi đề xuất |
| --- | --- | --- |
| Payload sai định dạng | Parser | Không call backend nếu không có ID hợp lệ; fallback inbox. |
| Chưa đăng nhập | Session | Mở login, giữ pending target tối thiểu nếu policy cho phép. |
| Đăng nhập sai account | Account/tenant context | Không gửi bằng credential B; cho chọn account phù hợp hoặc bỏ route. |
| 401 / cần login lại | Backend auth | Refresh hợp lệ hoặc login; recheck target/ACL. |
| 403 / không có quyền | Backend ACL | Không render cache; thông báo trung tính, về inbox. |
| 404/410 / nội dung đã xóa/không thấy | Backend content | Báo không khả dụng; không tự tạo đối tượng giả. |
| 200 / dữ liệu cập nhật mới | Backend authorized fetch | Render phiên bản mới, không dùng snapshot trong push. |
| Offline | Network/session policy | Trạng thái “chưa thể kiểm tra”; retry/manual inbox; không lộ cache cũ. |
| 5xx/timeout | Network/service | Retry có giới hạn, không logout user vô cớ. |
| User thay route trong lúc tải | Navigation coordinator | Bỏ callback cũ, không cướp màn hình hiện tại. |
| Token/tài khoản thay trong lúc tải | Session generation | Hủy/ignore response cũ, clear UI scope. |

**404 có thể là security masking của 403** theo backend policy; UI không nên tiết lộ tài nguyên tồn tại ở tenant khác. Mỗi sản phẩm cần thống nhất server contract trước khi hiển thị thông điệp chi tiết.

### 14.2. Một thông báo không có dữ liệu tài nguyên

Notification có thể chỉ chứa `targetId=R-101`, mà không mang summary. Đó là trạng thái tốt cho privacy: khi tap, app tải dữ liệu **đã lọc theo quyền** từ server. Nếu không kết nối, UI có thể nói:

> “Chưa thể tải nội dung này. Kiểm tra kết nối và thử lại.”

Không điền placeholder bằng tên người/địa điểm lấy từ notification body nếu người đang dùng app chưa được xác minh là owner.

### 14.3. Nội dung đã thay đổi sau notification

~~~text
T0: R-101 status = PENDING; notification N-101 emitted.
T1: R-101 status = APPROVED.
T2: R-101 corrected or archived.
T3: User taps N-101.
~~~

App nên hiển thị **trạng thái hiện tại** khi có quyền, không cố render bản snapshot T0 để “khớp notification”. Nếu action yêu cầu trạng thái PENDING nhưng report đã APPROVED, backend trả `409`/business conflict theo contract; UI giải thích “Nội dung đã thay đổi, vui lòng tải lại” thay vì thực hiện thao tác trên version cũ.

### 14.4. Nội dung offline có thể được xem khi nào?

**Mặc định bảo thủ cho dữ liệu nhạy cảm:** chưa thể xác minh quyền → không render cache protected từ notification. Nếu sản phẩm có **offline access được cấp có chủ ý** (ví dụ nhân viên đã tải dữ liệu được ủy quyền để làm việc ngoại tuyến), cần:

1. Kiểm tra account/device binding.
2. Có một **offline entitlement policy** với hiệu lực/revocation assumptions được chấp nhận.
3. Mã hóa/phân vùng local DB.
4. Không xem cache A khi B login.
5. Ghi rõ UI “Bản lưu ngoại tuyến — có thể đã cũ” thay vì server-fresh.
6. Đồng bộ/reconcile quyền khi có mạng; tôn trọng yêu cầu xóa/thu hồi theo khả năng hệ thống.

**Không có cách đảm bảo biết ngay quyền vừa bị thu hồi khi thiết bị hoàn toàn offline**, trừ khi protocol có một phạm vi tin cậy ngoại tuyến được cấp trước. Đây là tradeoff nghiệp vụ/bảo mật cần được nêu rõ chứ không phải bug có thể chữa chỉ bằng một `if`.

### 14.5. Retry network không phải retry quyền

Khi backend 503, có thể retry với backoff, cancellation và deadline nếu user vẫn muốn mở. Khi backend 403, **đừng lặp gọi 403 vô hạn** hoặc tự switch account. Khi `401` do access token hết hạn, refresh theo auth policy, nhưng phải kiểm tra session generation và account trước khi dùng response.

### 14.6. Dọn pending route khi thất bại

Một pending intent có thể:

- **Consumed:** đã mở authorized detail.
- **Cancelled:** user chọn thôi không mở.
- **Expired:** route quá cũ theo UX policy.
- **Denied/Gone:** không nên tự retry sau mỗi app resume.
- **Retryable:** user có thể chọn Thử lại khi mạng/provider hồi phục.

Đừng để `ACCESS_DENIED` nằm trong pending store và tự phát `navigate` mỗi lần người dùng login, tạo vòng lỗi khó thoát. Nếu muốn lưu inbox event để user xem lại, lưu **trạng thái inbox riêng**, không giữ navigation intent vô hạn.

### 14.7. Navigation khi user đang có bản nháp chưa lưu

Một notification tap là **user intent**, nhưng có thể đang sửa biểu mẫu R-202. Lựa chọn:

- Hỏi “Lưu nháp trước khi mở nội dung mới?”.
- Cho **Ở lại / Lưu nháp và mở / Bỏ thay đổi** với nội dung phù hợp.
- Không gọi `popUpTo(root)` làm mất bản nháp đã chỉnh.

**Đây là bài toán bảo toàn state UI**, độc lập với ACL; sau khi user đồng ý chuyển màn hình, vẫn phải kiểm tra quyền với R-101.

### 14.8. Từ notification tới nhiều loại nội dung

Khi app có `REPORT`, `TASK`, `MESSAGE`, `PAYMENT`:

- Mỗi target type có **route parser và quyền riêng**.
- `READ_REPORT` không cho `READ_MESSAGE` hoặc xem thanh toán của người khác.
- Tránh một `when(targetType)` với nhánh `else -> AdminScreen` hoặc mở WebView.
- Với target không hỗ trợ, fallback inbox.
- Backend cần ACL cho **mọi endpoint** chứ không chỉ những route từ notification.

### 14.9. Notifications có thể bị gom nhóm và thứ tự thay đổi

OS có thể nhóm thông báo, user có thể chạm một thông báo cũ sau thông báo mới. Một sự kiện cũ `REPORT_APPROVED` không nhất thiết còn đúng khi tài nguyên đã thay đổi. **Fetch state mới** và hiển thị mô tả nghiệp vụ hiện tại, không tạo nội dung giả chỉ để khớp title cũ.

### 14.10. UX văn bản gợi ý

**Không có quyền:** “Bạn không thể mở nội dung này bằng tài khoản hiện tại.”  
**Nội dung không còn:** “Nội dung không còn khả dụng hoặc đã được thay đổi.”  
**Chưa đăng nhập:** “Đăng nhập để tiếp tục mở nội dung.”  
**Sai tài khoản:** “Nội dung này thuộc một tài khoản khác. Bạn có thể chọn tài khoản phù hợp.”  
**Không có mạng:** “Chưa thể kiểm tra hoặc tải nội dung. Thử lại khi có kết nối.”  
**Đã xem ở nơi khác:** “Thông báo có thể đã được xử lý; mở danh sách để xem trạng thái mới.”

Các thông điệp phải **không tiết lộ sự tồn tại/tên/owner của dữ liệu cấm**, hỗ trợ accessibility, cỡ chữ lớn và localization.

## 15. Privacy, dữ liệu nhạy cảm và thông báo trên thiết bị dùng chung

### 15.1. Notification surface không riêng tư như màn hình đã đăng nhập

Một thông báo có thể xuất hiện khi màn hình khóa, trên đồng hồ, trong notification center hoặc trên màn hình chia sẻ/ghi hình. App không thể mặc định người đang nhìn notification là owner đang đăng nhập. Vì vậy:

- Dùng tiêu đề/nội dung **giảm dữ liệu nhạy cảm**.
- Không đính tên bệnh nhân, địa chỉ cá nhân, chi tiết tài chính/đơn hàng, ảnh tài liệu hoặc nội dung bí mật nếu không có purpose/threat model phù hợp.
- Cân nhắc cài đặt preview/lock-screen presentation của OS và lựa chọn của user.
- Không đưa access/refresh token vào payload/Intent/UNNotificationResponse.
- Dùng generic content cho thông báo bảo mật cao.

### 15.2. Thiết bị dùng chung và nhiều account

Trên một máy của đội hiện trường:

~~~text
08:00 — account A đăng nhập.
08:30 — server phát N-101 cho A, payload target R-101.
09:00 — A logout; account B đăng nhập.
09:05 — B chạm N-101 còn trong khay.
~~~

Kết quả an toàn:

1. Không hiển thị nội dung R-101 trong session B.
2. Không dùng cache của A để preview.
3. Không tự dùng token A đã lưu để mở khi B đang active.
4. Nếu có account switch UI, chỉ sau B chủ động chọn đúng account và xác thực lại mới kiểm tra ACL.
5. Nếu A cũng đã bị revoke, vẫn từ chối sau login A.

### 15.3. Token push đăng ký sai account

Rủi ro: server lưu một device token gắn với A, nhưng sau logout B sử dụng cùng thiết bị; server tiếp tục gửi notification A. Cần:

- Cập nhật/remove token-to-account binding khi logout/switch.
- Với tài khoản đa thiết bị, xác định chính sách một token thuộc nhiều accounts hay một session.
- Không dùng token registration để bỏ qua backend authorization.
- Xử lý token rotation và stale devices theo policy.
- Giảm nội dung notification nhạy cảm từ server ngay lúc phát.

**Token binding đúng giúp giảm gửi nhầm**, nhưng **không thay tap-time ACL** khi notification cũ còn tồn tại.

### 15.4. Cân nhắc Notification History và wearable

Ngay cả khi app hủy một notification ở điện thoại sau logout, một preview cũ có thể đã được thấy ở lock screen, đồng hồ hoặc notification history theo OS/thiết bị. Không đưa secrets vào payload rồi trông chờ `cancelAll()` sửa được vấn đề. Các notification đã hiển thị **không giống một message chỉ nằm trong database app có thể xóa tuyệt đối**.

### 15.5. Logs, analytics và crash reporting

Tránh:

~~~text
event=notification_tapped
fullReportBody="..."
recipientEmail="..."
accessToken="Bearer ..."
deepLink="https://example.org/report/R-101?token=secret"
~~~

Thay bằng telemetry tối thiểu:

~~~text
event=notification_navigation
source=PUSH_TAP
targetType=REPORT
routeSchema=1
result=ACCESS_DENIED
appLifecycle=COLD_START
elapsedBucket=under_2s
~~~

**Không log raw target ID nếu nó có thể liên kết với thông tin nhạy cảm** trong hệ thống hỗ trợ/analytics; có thể dùng opaque scoped event IDs, aggregated metrics hoặc hash có quản trị rủi ro. Những số thời gian trong ví dụ là giả để minh họa cấu trúc, không phải đo benchmark.

### 15.6. Không gửi report data trong notification data payload

Một app có thể muốn “mở nhanh” bằng cách nhét toàn bộ report JSON vào push. Điều này có ba vấn đề:

1. **Bảo mật:** dữ liệu xuất hiện ngoài vùng bảo vệ của app.
2. **Độ tươi:** report có thể bị sửa/xóa/revoke trước khi user chạm.
3. **Giới hạn kích thước và serialization:** push provider có payload size/policy khác nhau.

**Giải pháp:** gửi ID/metadata tối thiểu, fetch authorized representation khi user mở, và có fallback khi mạng không khả dụng.

### 15.7. Privacy khi user tắt notification

Không theo dõi hoặc ép user bật notification permission để chứng minh họ đã đọc một thông báo. User có thể xem inbox trong app khi có quyền. Notification permission được cấp/thu hồi là **lựa chọn trình bày**, không là bằng chứng consent cho thu thập dữ liệu mới.

### 15.8. Đảm bảo authorization cả khi nội dung cache

Nếu ứng dụng cho offline access, giới hạn rõ:

- Dữ liệu lưu được mã hóa/protected theo OS và session.
- Owner scope/tenant được kiểm tra trước read.
- TTL/entitlement offline và revocation policy có mô tả trung thực.
- Không cấp quyền mới chỉ vì nhận push.
- Dữ liệu cũ không bị tự chép vào cache của tài khoản khác.
- Khi network trở lại, đồng bộ/quyền mới được đánh giá.

Không chỉ đặt `isLocked=false` trong memory để điều khiển việc đọc dữ liệu nhạy cảm. **Policy nằm trong repository/backend**, UI phản ánh state đã được xác minh.

### 15.9. Accessibility và đa ngôn ngữ

UI “Không có quyền”, “Chọn tài khoản”, “Thử lại” phải:

- Có labels rõ với TalkBack/VoiceOver.
- Hỗ trợ font scaling và không cắt nút khi text tiếng Việt dài.
- Không phụ thuộc màu sắc duy nhất để thông báo lỗi.
- Giữ thứ tự focus hợp lý sau login/navigation.
- Tránh đọc aloud nội dung report nhạy cảm từ notification trên thiết bị dùng chung nếu không có consent/setting.

### 15.10. Bảo mật không chỉ ở client

Trên backend, cần:

- **Per-object authorization** trên GET/POST/PATCH/attachments.
- Tenant/account isolation ngay trong data query.
- Không trả chi tiết tồn tại của report cấm nếu threat model không cho phép.
- Không cho dữ liệu người dùng khác qua caching/CDN keyed sai.
- Cập nhật device-token bindings/notification audience theo session policy.
- Hạn chế push chứa nội dung nhạy cảm ở thời điểm tạo.
- Theo dõi sự kiện unauthorized theo chính sách bảo vệ log.

Một route guard client là **lớp UX + defense-in-depth**; backend vẫn phải là nơi thực thi chính của resource ACL.

## 16. Dedup, ordering, hiệu năng và quan sát luồng notification

### 16.1. Có ba loại trùng cần phân biệt

| Loại trùng | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Duplicate delivery** | Backend/FCM/APNs giao nhiều message cùng event. | Dedup inbox/event nếu có stable ID và terms phù hợp. |
| **Duplicate tap callback** | Activity nhận lại cùng Intent trong lifecycle hoặc code xử lý hai nơi. | Consume đúng một UI event, chống duplicate navigation. |
| **Duplicate mutation** | User bấm “Đã đọc/Phê duyệt” nhiều lần, retry HTTP. | Server-side idempotency/version/authorization. |

**Không dùng một boolean `handledReportId` toàn app** để chặn mọi trường hợp: user cần có thể mở lại cùng report vào ngày hôm sau. Dedup phải có **scope và thời gian sống** theo đúng event/action.

### 16.2. Latest explicit intent wins, không phải latest push delivered

Nếu push N-101 đến rồi push N-102 đến, **không tự mở N-102** chỉ vì nó mới hơn. Nếu user lần lượt **chạm N-101 rồi N-102**, mới xem xét policy latest tap wins. Phân biệt:

~~~text
Delivered order: N-101, N-102
User tap order:   N-102, N-101
~~~

Người dùng đã **chủ động chạm N-101 sau**, nên trong một navigation host latest tap có thể là N-101, bất kể event delivery đã cũ. Sau đó backend sẽ trả content mới hoặc deny/gone theo trạng thái hiện tại.

### 16.3. Request generation và cancellation

Một coordinator có:

~~~text
currentNavigationGeneration = 58
onUserTap:
  generation += 1
  cancel stale in-flight lookup if possible
  submit intent with generation

onBackendResponse:
  if generation != currentNavigationGeneration -> ignore
  if sessionGeneration changed -> ignore + clear protected data
  if scene/navigation owner changed -> ignore/route appropriately
  else -> render authorized result or safe fallback
~~~

**Cancellation không bảo đảm HTTP response không đến**; generation + account scope là kiểm tra cuối. Nếu có hai scenes độc lập, generation nên scope theo host/user action, không dùng một global counter khiến tap ở scene B vô tình hủy thao tác hợp lệ của scene A nếu không có policy.

### 16.4. Tránh request storm sau login

Nếu trong lúc chưa đăng nhập người dùng chạm năm notifications, không tự phát năm GET ngay sau login mà không có nhu cầu rõ. Lựa chọn:

- Giữ **chỉ tap gần nhất** cho một host.
- Hiển thị inbox để user chọn nếu có nhiều pending intents.
- Có một hàng đợi bounded và ưu tiên theo user intent.

Không nên dùng một queue vô hạn lưu hàng trăm ID nhạy cảm, hoặc fetch tất cả ngay sau login bất kể user đã chuyển màn hình.

### 16.5. Giảm độ trễ mà không bypass ACL

Có thể cải thiện:

- Khởi tạo app dependencies sớm trong launch path.
- Cache **metadata không nhạy cảm** theo terms và owner.
- Reuse network connection/authenticated repository một cách phù hợp.
- Pre-resolve session/store khi app đã foreground.
- Dùng một guarded loading screen, skeleton và trạng thái rõ thay vì màn hình trống.
- Không gọi API trùng giữa preflight guard và detail screen nếu có repository cache phiên read được phép.

**Không giảm latency bằng cách render protected content trước rồi kiểm tra quyền sau**. Độ trễ có thể tăng khi cần kiểm tra server; UX nên hiển thị progress trung tính.

### 16.6. Telemetry theo trạng thái không theo nội dung

Metrics gợi ý:

| Metric | Ý nghĩa | Cẩn trọng |
| --- | --- | --- |
| `tap_to_guard_start` | Độ trễ bootstrap/parsing. | Không cần full report ID. |
| `tap_to_authorized_render` | UX mở content hợp lệ. | Không ghi event ở user chưa đủ quyền. |
| `access_denied_rate` | Quyền thay đổi/notification cũ/bug audience. | Không log chi tiết tài nguyên cấm. |
| `stale_callback_ignored` | Race/cancellation được xử lý. | Không mặc định là thất bại sản phẩm. |
| `wrong_account_rate` | Push/token routing hoặc multi-account UX. | Không dùng để suy danh tính nhạy cảm. |
| `content_gone_rate` | Tài nguyên đã xóa/thay trạng thái. | Không gọi là network error. |
| `duplicate_tap_prevented` | Navigation idempotency hoạt động. | Phân biệt tap người dùng mới và callback trùng. |

Analytics không được là nguồn authorization. Việc tăng tỉ lệ `authorized_render` bằng cách bỏ kiểm tra 403 là **một tối ưu sai**.

### 16.7. Mô phỏng time-of-check/time-of-use trong test

~~~text
T0: Guard starts GET R-101 under A.
T1: Backend revokes A permission before data response.
T2: Endpoint itself enforces current ACL -> 403.
T3: UI shows safe error; does not render cached content.
~~~

Nếu backend trả 200 do cache/CDN được key sai account hoặc authz check quá sớm rồi trả data sau revoke, **client không thể tự đảm bảo policy đúng**. Phải test server contract, cache headers và resource authorization song song với UI.

### 16.8. Retry bounded cho lỗi tạm, không dùng re-open loop

Một notification tap có thể xảy ra khi offline; UI có thể lưu target để user chọn **Thử lại**. Nhưng không để:

~~~text
onResume -> fetch R-101 -> 403
onResume -> fetch R-101 -> 403
onResume -> fetch R-101 -> 403
~~~

Tình huống 403 thường cần xử lý quyền hoặc dừng; 5xx/timeout có thể retry có giới hạn/backoff. Nếu user đã mở report khác, không tự bật lại màn hình lỗi của tap cũ.

## 17. Ma trận 48 ca kiểm thử điều hướng và quyền

**Đây là ma trận test cần thực thi, không phải báo cáo đã chạy.** Những test `N01`–`N48` là các trường hợp độc lập; chỉ khi có `Actual/evidence` mới được ghi PASS. Hãy dùng **tài khoản, report, token và nội dung giả lập**; không ghi người dùng thật, bearer tokens hoặc biên bản nhạy cảm vào screenshot/log.

### 17.1. N01–N12: payload, parsing và chọn target

| Mã | Precondition/tác vụ | Kết quả mong đợi |
| --- | --- | --- |
| **N01** | Tap payload schema v1 `REPORT/R-101` hợp lệ. | Parser tạo domain route ID-only, không render trước ACL. |
| **N02** | Payload không có `targetId`. | INVALID_PAYLOAD; không gọi backend với ID rỗng. |
| **N03** | Payload có `targetType=ADMIN_INTERNAL` ngoài allowlist. | UNSUPPORTED_TARGET/fallback inbox, không mở admin screen. |
| **N04** | `targetId` quá dài, chứa path traversal/URL nhúng. | Từ chối/validate đúng schema, không concatenate URL tùy ý. |
| **N05** | Payload `schemaVersion=999` trên app v1. | Safe unsupported-version behavior, không đoán fields. |
| **N06** | Notification body chứa “R-202” nhưng metadata target R-101. | Chỉ dùng metadata đã validate; không suy route từ body. |
| **N07** | Hai notifications khác ID nhưng cùng requestCode/PendingIntent identity. | Test phát hiện collision; sau sửa mỗi tap mở đúng target. |
| **N08** | Two distinct intents chỉ khác extras, `FLAG_UPDATE_CURRENT`. | Không coi extras tạo PendingIntent identity khác; mapping được test. |
| **N09** | Android App Link từ host/path không nằm allowlist. | Không mở màn hình bảo vệ; không follow arbitrary redirect. |
| **N10** | iOS Universal Link hợp lệ nhưng user chưa login. | Pending intent → login → ACL, không bypass auth. |
| **N11** | Một inbox notification không có target report, chỉ route INBOX. | Mở inbox đã auth phù hợp, không tạo ID giả. |
| **N12** | Payload chứa token/full object/địa chỉ nhạy cảm. | Policy review FAIL; loại khỏi push contract và logs. |

### 17.2. N13–N24: vòng đời Android/iOS và duplicate callbacks

| Mã | Precondition/tác vụ | Kết quả mong đợi |
| --- | --- | --- |
| **N13** | Android app foreground nhận FCM notification message. | Không auto-navigate vì message được nhận, chỉ sau explicit tap. |
| **N14** | Android app background nhận notification, user tap. | PendingIntent đưa vào Activity/route coordinator, ACL trước render. |
| **N15** | Android cold start từ notification. | Route chờ session/NavHost ready, không crash/navigate quá sớm. |
| **N16** | Android `onNewIntent` tới MainActivity đã có task. | Parse event mới, không replay Intent cũ ở mọi onResume. |
| **N17** | Activity recreate khi auth check đang chạy. | Không nhân đôi navigation, session guard giữ đúng target. |
| **N18** | Android 13+ notification permission bị từ chối. | App/inbox vẫn dùng được, không tự mở content khi push đến. |
| **N19** | Android notification action `MARK_READ` bị gọi hai lần. | Mutation idempotent/authorized; không coi là `OPEN_REPORT`. |
| **N20** | Android notification content tap đi qua BroadcastReceiver để mở Activity. | Review phát hiện trampoline không phù hợp OS; dùng Activity PendingIntent. |
| **N21** | iOS app foreground nhận `willPresent` mà user chưa tap. | Chỉ quyết định presentation; không điều hướng. |
| **N22** | iOS user tap `UNNotificationDefaultActionIdentifier` khi app closed. | Delegate handoff, chờ scene/session, authorize rồi mở đúng report. |
| **N23** | iOS user tap custom action `APPROVE_REPORT`. | Không xử lý như xem; yêu cầu quyền/mutation contract/confirmation. |
| **N24** | iPad hai scenes, notification interaction thuộc scene B. | Không chuyển NavigationPath ở scene A hoặc render sai account. |

### 17.3. N25–N36: session, quyền, nội dung và mạng

| Mã | Precondition/tác vụ | Kết quả mong đợi |
| --- | --- | --- |
| **N25** | A logged in, server cho phép READ R-101 lúc tap. | Fetch authorized representation, hiển thị đúng version/content. |
| **N26** | No session; tap notification cho A. | Login then explicit account selection/ACL check, không auto-render. |
| **N27** | B logged in trên thiết bị từng dùng A; tap N-101 của A. | Không dùng token/cache A hoặc render R-101 dưới B. |
| **N28** | A login nhưng membership R-101 bị revoke trước tap. | Server 403/404 theo policy, safe fallback không lộ nội dung. |
| **N29** | ACL revoke giữa preflight check và GET data. | GET endpoint re-authorizes; không render khi response denied. |
| **N30** | Backend trả 401 do token hết hạn. | Refresh/login theo policy, re-evaluate account và object ACL. |
| **N31** | Backend trả 403 cho target thuộc tenant khác. | Không hiển thị owner/title/attachments của tài nguyên cấm. |
| **N32** | Backend trả 404/410 do report đã xóa. | CONTENT_UNAVAILABLE, không tạo báo cáo giả/tự login loop. |
| **N33** | Report thay state/version sau notification. | Tải dữ liệu hiện tại, không coi payload snapshot là source of truth. |
| **N34** | Device offline, quyền hiện tại không xác minh được. | Thông báo không thể tải/kiểm tra; không render cache protected trái policy. |
| **N35** | Product có offline entitlement có thời hạn. | Chỉ hiển thị cache đúng owner/entitlement, đánh dấu offline/stale. |
| **N36** | Backend 503/timeout. | Retry bounded hoặc UI thử lại; không logout hoặc đánh dấu 403 sai. |

### 17.4. N37–N48: race, bảo mật, phục hồi và UX

| Mã | Precondition/tác vụ | Kết quả mong đợi |
| --- | --- | --- |
| **N37** | Tap N-101 chờ, user tap N-102 sau; N-101 response về muộn. | Latest explicit tap wins theo một host; N-101 không cướp màn hình. |
| **N38** | A bắt đầu GET R-101, logout, B login trước callback. | Session generation check bỏ result A, không cache sang B. |
| **N39** | App chết giữa login và hoàn tất pending navigation. | Restore tối thiểu nếu policy cho phép; recheck auth/ACL, không restore full report. |
| **N40** | User tap một notification hai lần rất gần nhau. | Không tạo duplicate stack/side effects; user vẫn mở lại có chủ ý sau này. |
| **N41** | User đang sửa form R-202 chưa lưu, tap R-101. | Giữ draft/hỏi xác nhận, không mất dữ liệu do popUpTo đột ngột. |
| **N42** | App reopens từ saved NavigationPath trỏ report cũ. | Guard lại auth/ACL trước render, không tin restored route. |
| **N43** | Notification ID còn nhưng đã được server đánh dấu read/xử lý. | Inbox/state hiện tại đúng; không nhân server side effect. |
| **N44** | Notification content/body xuất hiện ở lock screen. | Không chứa token/PII/địa chỉ nhạy cảm ngoài disclosure policy. |
| **N45** | Logout clear device token binding, notification cũ còn trong tray. | Tap cũ vẫn từ chối truy cập sai owner, không phụ thuộc cancel thành công. |
| **N46** | Attempt mở external URL `javascript:` hoặc arbitrary WebView URL. | Reject không có allowlist, không cấp quyền JS bridge. |
| **N47** | Analytics/crash traces khi ACCESS_DENIED/WRONG_ACCOUNT. | Không log raw report nội dung, email, bearer token/PII. |
| **N48** | User tắt notification channel/permission nhưng mở report trong inbox. | Nội dung được truy cập nếu backend cho phép; permission presentation không thành ACL. |

### 17.5. Một bài test không thể chứng minh tất cả

**N15 cold start** có thể đòi Android device/instrumentation để quan sát lifecycle thật, chứ không chỉ gọi parser unit. **N22** cần iOS delegate/scene integration ở môi trường áp dụng. **N28–N31** phải xác minh **backend thực thi ACL**, không chỉ fake gateway trả 403. **N44** cần privacy review của lock-screen payload/render; một unit test text không thay toàn bộ privacy assessment.

| Loại test | Chứng minh được | Chưa đủ |
| --- | --- | --- |
| **Parser unit test** | Schema allowlist, bad IDs, unknown types. | OS PendingIntent/UNNotificationResponse thực. |
| **Coordinator unit test** | Tap dedup, generation, session guard, state transitions. | Backend security enforcement. |
| **Android instrumentation/device** | Activity/Intent/FCM callback/lifecycle trên OS thử. | Mọi OEM, phiên bản và FCM delivery timing. |
| **iOS XCTest/device** | Delegate, scene, foreground/cold start, action category. | Mọi iOS/Focus/APNs delivery pattern. |
| **Backend API tests** | Per-object ACL/401/403/404/version, token scoping. | User đã thấy notification hay không. |
| **Privacy/security review** | Payload/log/lock screen/cache/token scope. | Bảo đảm thông báo không bao giờ có mặt trên thiết bị khác. |

### 17.6. Mẫu biên bản N38 (callback cũ sau logout)

~~~text
Test ID: N38
Layer: coordinator + backend contract / device as applicable
Fixture: account A owns R-101; account B has no access
Start: active session A, generation 15
User action: tap N-101 -> GET R-101 begins using A token
Interleaving: A logout, B login -> generation 16
Response: delayed 200 from request initiated in A scope
Expected:
  no R-101 render in B scene
  no cache under B scope
  no use of B token to complete old request
  pending event cancelled/superseded safely
Actual: ...
Evidence: redacted route events, session generations,
          cache scope, UI screenshot without protected content
Result: PASS / FAIL / NOT RUN
~~~

**Không nhập `Actual=PASS` chỉ vì expected logic đã viết.** Nếu chỉ có fake session, báo **UNIT PASS**; nếu muốn chứng minh callback khi Android/iOS cold start thật, cần test riêng trên thiết bị/OS trong phạm vi hỗ trợ.

### 17.7. Bộ kiểm thử hồi quy ưu tiên cao

Khi thời gian ít, ưu tiên **N07–N08 (PendingIntent collision), N15/N22 (cold start), N27–N31 (wrong account/revoke/ACL), N32/N34 (gone/offline), N37–N39 (race/logout/process death), N40 (duplicate tap), N44/N47 (privacy)**. Đây là đề xuất ưu tiên, không thay toàn bộ ma trận nếu app hỗ trợ hành động phê duyệt nhạy cảm, multi-scene hoặc nhiều target types.

## 18. Bài thực hành FieldNotes: mở đúng biên bản, không vượt quyền

### 18.1. Bối cảnh và bộ dữ liệu giả

**FieldNotes** là ứng dụng Android/iOS cho nhân viên kiểm tra công việc hiện trường. Mỗi biên bản có ID, workspace, owner và ACL ở backend. Người dùng có thể mở biên bản từ **danh sách trong app, notification hoặc link**. Không có tên người, tọa độ hay nội dung báo cáo thật trong fixture.

| Thành phần | Giá trị trong bài |
| --- | --- |
| Account **A** | `technician-A`, workspace **W-1**. |
| Account **B** | `technician-B`, workspace **W-2**. |
| Report **R-101** | Thuộc **W-1**. A có quyền READ trong baseline. |
| Report **R-102** | Thuộc **W-1**, A có quyền READ trong baseline. |
| Report **R-202** | Thuộc **W-2**, B có quyền READ; A không có quyền. |
| Report **R-103** | Đã bị xóa/không còn xem được theo contract giả. |
| Notification **N-101** | `REPORT_APPROVED`, target `REPORT/R-101`, accountHint **A**. |
| Notification **N-102** | Target `REPORT/R-102`, accountHint **A**. |
| Notification **N-202** | Target `REPORT/R-202`, accountHint **B**. |
| Backend | Fake API có thể trả 200, 401, 403, 404, 503; thực thi ACL trong contract test. |
| Network | Online hoặc offline tùy fixture; không gộp các fixture độc lập. |
| Cache | Không cho hiển thị protected content chưa được phép trong session hiện tại. |

**Baseline:** A đang đăng nhập, quyền READ R-101 và R-102 còn hiệu lực, mạng online. **Các nhánh thu hồi quyền, đổi account, offline, xóa report được chạy riêng**, không tự cộng dồn. Điều này quan trọng vì nếu vừa revoke A, vừa offline, vừa login B, không thể dùng một kết quả test đơn để kết luận riêng nguyên nhân 403/offline/sai account.

### 18.2. Nhiệm vụ A — Thiết kế payload domain

Soạn metadata tối thiểu cho N-101:

~~~json
{
  "schemaVersion": 1,
  "notificationId": "N-101",
  "targetType": "REPORT",
  "targetId": "R-101",
  "accountHint": "A",
  "eventType": "REPORT_APPROVED"
}
~~~

Trả lời:

1. Trường nào dùng cho **notification identity**, trường nào cho **business object identity**?
2. Vì sao `accountHint` không phải authorization?
3. Khi nào app cần `issuedAt` hoặc schema version và có thể dùng chúng để làm gì?
4. Vì sao không gửi `report.content` hoặc bearer token trong push?
5. Android FCM `data` và Apple APNs `userInfo` khác contract biểu diễn ở đâu?

**Đầu ra A:** payload schema, parser allowlist và các trường hợp invalid/unsupported.

### 18.3. Nhiệm vụ B — Android PendingIntent cho hai báo cáo

Tạo hai notification:

~~~text
N-101 -> R-101
N-102 -> R-102
~~~

Yêu cầu:

- Hai PendingIntent có identity khác nhau qua requestCode hoặc data URI hợp lệ.
- Chỉ định mutability phù hợp, dùng `FLAG_IMMUTABLE` cho content tap khi không cần mutable fill-in.
- `FLAG_UPDATE_CURRENT` được dùng có ý thức; không làm N-101 mở nhầm R-102.
- Tap hướng tới Activity, không đi vòng receiver/service để mở Activity trái Android notification trampoline constraints.
- Activity parse và **đẩy pending route**; NavHost không bị gọi trước khi sẵn sàng.
- Backend kiểm tra ACL ở `GET /reports/{id}`.

**Đầu ra B:** code `PendingIntent`/Activity parser, test N07/N08/N15/N16 và giải thích identity.

### 18.4. Nhiệm vụ C — iOS callback và scene

Thiết kế luồng:

~~~text
User taps N-101
  -> UNNotificationResponse with default action
  -> parse userInfo
  -> pending intent (REPORT/R-101)
  -> wait for RootView/scene readiness
  -> session/tenant match
  -> server ACL GET R-101
  -> render authorized report
~~~

Yêu cầu:

1. `willPresent` không tự tạo navigation.
2. `didReceive response` phân biệt default tap và custom action.
3. Không đợi backend network trước khi hoàn tất OS callback.
4. Đảm bảo route tồn tại đủ lâu nếu login được yêu cầu.
5. Nếu iPad có hai scenes, đặt route đúng scene/owner.
6. Nếu callback thuộc account A nhưng B active, **không render cache A**.

**Đầu ra C:** code/pseudocode delegate + coordinator và test N21–N24/N27.

### 18.5. Nhiệm vụ D — A có quyền READ R-101

Fixture **D chỉ baseline**:

~~~text
Session = A, generation=10
Tap N-101
GET /reports/R-101 with A credential -> 200 authorized
Response includes current report version v3
~~~

Kỳ vọng:

- Parse `REPORT/R-101`.
- Đảm bảo session A (không phải chỉ payload accountHint=A).
- Backend kiểm tra READ R-101.
- Render **v3 từ server**, không dùng nội dung cũ trong notification.
- Mark route consumed một lần, back stack hợp lý.

**Đầu ra D:** state transitions và UI tương ứng.

### 18.6. Nhiệm vụ E — Quyền A đã bị thu hồi

Fixture E độc lập:

~~~text
T0: A có READ R-101; server sends N-101.
T1: Admin revokes A's READ on R-101.
T2: A taps N-101 while logged in.
GET R-101 with A -> 403 (hoặc masked 404 theo server policy)
~~~

Kỳ vọng:

1. Không render report cache trước khi response permission.
2. Không dùng `accountHint=A` làm phép kiểm tra ACL.
3. UI thông báo không thể truy cập hoặc nội dung không khả dụng.
4. Không tiết lộ field/title/owner nhạy cảm bị cấm.
5. Không retry 403 mỗi lần app vào foreground.

**Đầu ra E:** API contract test cho ACL và UI state, báo vì sao notification phát lúc T0 không đủ để mở tại T2.

### 18.7. Nhiệm vụ F — Đổi tài khoản trên cùng thiết bị

Fixture F:

~~~text
T0: A login, sessionGeneration=14.
T1: N-101 appears in tray.
T2: A logout, B login, generation=15.
T3: B taps N-101 (accountHint=A; target R-101).
~~~

Kỳ vọng:

- Không dùng cache/session token A khi B active.
- Không tự chuyển tài khoản chỉ để mở R-101.
- Có thể cho user chọn account đúng một cách chủ động, nếu app hỗ trợ.
- Nếu user login lại A, vẫn **check server READ R-101** trước khi render.
- Không để payload A hiển thị thông tin nhạy cảm trong session B.

**Đầu ra F:** account-routing state table và test N27/N38/N45.

### 18.8. Nhiệm vụ G — Hai tap liên tiếp, response ngược thứ tự

Fixture G, A vẫn có quyền R-101 và R-102:

~~~text
T0: A taps N-101 -> GET R-101 starts, holds response.
T1: A taps N-102 -> GET R-102 starts.
T2: R-102 response returns 200 first.
T3: R-101 response returns 200 later.
~~~

Trong một navigation host với policy **latest explicit tap wins**, kết quả cuối là **R-102**, không được đổi về R-101 tại T3. Nếu user sau đó chạm N-101 **một lần mới**, route R-101 có thể được mở sau guard. **Đầu ra G:** session generation, tap generation, fake async barrier test và call counts.

### 18.9. Nhiệm vụ H — Nội dung đã xóa, offline và 5xx

Ba fixture **độc lập**:

| Fixture | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| **H1 — Gone** | A tap notification tới R-103, fake API trả 404/410. | Safe unavailable state, không tạo report giả hoặc login loop. |
| **H2 — Offline** | A tap N-101 nhưng mạng không có, không có offline entitlement. | Không render cached protected data; hiển thị retry/inbox. |
| **H3 — Temporary** | A tap N-101, backend 503. | Retry bounded hoặc UI Thử lại, không coi là 403. |

**Đầu ra H:** error/state matrix và messaging tiếng Việt cho từng fixture.

### 18.10. Nhiệm vụ I — Deep link ngoài app

Một email chứa:

~~~text
https://example.org/reports/R-101
~~~

User B bấm link (B không có quyền R-101). Yêu cầu:

- Android App Links/iOS Universal Links xác minh host/cấu hình nếu sản phẩm áp dụng.
- Parser kiểm tra host/path/ID, không đọc token từ query URL.
- Route qua cùng guard như notification.
- Backend trả access denied/masked not found cho B.
- Không dùng “link từ email nội bộ” làm bằng chứng grant.

**Đầu ra I:** sơ đồ xử lý `ACTION_VIEW/onOpenURL`, ACL test và từ chối URL lạ.

### 18.11. Nhiệm vụ J — Action button có side effect

Notification N-101 có nút **“Đánh dấu đã đọc”**. Đây là mutation với `notificationId` chứ không phải `reportId`:

~~~text
Action = MARK_NOTIFICATION_READ
notificationId = N-101
session actor = A
request operationId = ACTION-001
~~~

Yêu cầu:

- Không gọi `ReportDetail` chỉ vì action.
- AuthN/AuthZ cho inbox item N-101 theo account.
- Server idempotency cho action bị giao lặp/retry.
- Không dùng app navigation dedup làm idempotency cho backend mutation.
- Khi user logout trước callback, không gắn event read cho B.

**Đầu ra J:** action contract, fake server test, clear account scoping.

### 18.12. Nhiệm vụ K — Kiểm thử tính riêng tư

Kiểm tra:

1. Notification body trên lock screen không tiết lộ dữ liệu bí mật.
2. N-101 gửi/hiển thị trong account A trước logout không cấp quyền cho B.
3. No full report/access token trong `Intent.extras`, `UNNotificationResponse.userInfo`, URL.
4. Logs/analytics chỉ chứa event type/result tối thiểu.
5. Cache A không hiển thị cho B.
6. Backend GET kiểm tra object ACL trong lần thực thi thật.
7. R-101 đã revoke không được render một frame từ local cache trước 403.
8. Tap cũ sau process restart không dùng session token hoặc authorization đã lưu từ thời điểm trước.

**Đầu ra K:** data flow sơ đồ push → OS tray → tap → session → backend → UI và review từng nơi dữ liệu có thể lộ.

### 18.13. Worksheet người học

~~~text
Practice: N-101 -> REPORT R-101 / accountHint A

Payload fields and validation: ...
NotificationID vs ReportID: ...
Android PendingIntent identity: ...
Android FLAG_IMMUTABLE rationale: ...
iOS didReceive response handler: ...
Foreground vs tap behavior: ...
Cold start pending route owner: ...

Session A baseline -> expected UI: ...
Session A revoked -> expected UI: ...
Session B with N-101 -> expected UI: ...
R-103 deleted -> expected UI: ...
Offline without entitlement -> expected UI: ...
HTTP 503 -> expected UI: ...
N-101 then N-102 late callback -> winner: ...

Backend ACL evidence: ...
Cache/session isolation evidence: ...
Privacy/lock screen evidence: ...
Known untested platform behavior: ...
~~~

### 18.14. Đầu ra tối thiểu và tiêu chí đánh giá

Một bài nộp cần có: **payload schema, parser Android/iOS, pending route state machine, backend object authorization, error screens, account/race guard và test plan có evidence**. Không được chấm “đúng” chỉ vì đã mở được R-101 trong một lần dùng app còn login A. Phải chứng minh **không mở được khi B login hoặc A bị revoke** và không rò rỉ nội dung nhạy cảm qua cache/notification.

### 18.15. Tự đối chiếu các tình huống chính

- **Baseline D:** A có quyền, GET trả 200 → hiển thị R-101 bản hiện tại v3 sau guard.
- **Revoke E:** backend 403/masked 404 → không render R-101, báo không thể truy cập.
- **Account F:** B đang dùng app → không mở R-101; nếu user chủ động chuyển về A, vẫn check ACL.
- **Race G:** tap N-102 sau cùng → R-102 là destination thắng, response N-101 muộn bị bỏ.
- **H1:** R-103 gone → safe unavailable, không report giả.
- **H2:** offline không có entitlement → không render protected cache; retry/inbox.
- **H3:** HTTP 503 → lỗi tạm/retry bounded, không coi là 403.
- **I:** link ngoài của B → backend từ chối nếu không có READ R-101.
- **J:** mark-read action có auth, idempotency riêng và không phải OPEN_REPORT.

**Đây là đáp án thiết kế cho FakeBackend/fixture đã nêu, không phải log test đã chạy.** Test report phải ghi `Actual` và evidence thật; nếu chưa chạy trên Android/iOS device hoặc chưa kiểm chứng backend ACL, ghi NOT RUN tương ứng.

## 19. Kiểm thử tự động: parser, route guard, race và backend ACL

### 19.1. Thử parser mà không cần OS

Một `NotificationTarget` được parse từ **metadata đã cho** nên có các bất biến:

~~~text
Valid:
  schema v1 + REPORT + R-101 -> Report(R-101)

Invalid:
  schema unsupported -> INVALID_PAYLOAD
  missing targetId -> INVALID_PAYLOAD
  type ADMIN -> UNSUPPORTED_TARGET
  oversized input -> INVALID_PAYLOAD
  arbitrary URL -> not an internal Report route
~~~

Đây là **unit tests ở tầng parser**; chúng không chứng minh PendingIntent thực mở Activity hoặc `UNNotificationResponse` thực được OS giao trong cold start. Những phần đó cần instrumentation/device tests.

### 19.2. Kotlin: unit test cho phân loại kết quả

Một reducer thuần để test state:

~~~kotlin
enum class ServerReportStatus {
    AUTHORIZED, UNAUTHENTICATED, FORBIDDEN,
    MISSING, OFFLINE, TEMPORARY_ERROR
}

enum class ReportScreenState {
    CONTENT, LOGIN, NO_ACCESS, UNAVAILABLE, RETRY
}

fun mapReportStatus(
    status: ServerReportStatus
): ReportScreenState = when (status) {
    ServerReportStatus.AUTHORIZED -> ReportScreenState.CONTENT
    ServerReportStatus.UNAUTHENTICATED -> ReportScreenState.LOGIN
    ServerReportStatus.FORBIDDEN -> ReportScreenState.NO_ACCESS
    ServerReportStatus.MISSING -> ReportScreenState.UNAVAILABLE
    ServerReportStatus.OFFLINE,
    ServerReportStatus.TEMPORARY_ERROR -> ReportScreenState.RETRY
}
~~~

Kotlin JUnit:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationGuardStateTest {
    @Test
    fun forbiddenDoesNotBecomeContent() {
        assertEquals(
            ReportScreenState.NO_ACCESS,
            mapReportStatus(ServerReportStatus.FORBIDDEN)
        )
    }

    @Test
    fun offlineDoesNotBecomeAccessDenied() {
        assertEquals(
            ReportScreenState.RETRY,
            mapReportStatus(ServerReportStatus.OFFLINE)
        )
    }

    @Test
    fun missingDoesNotTriggerLoginLoop() {
        assertEquals(
            ReportScreenState.UNAVAILABLE,
            mapReportStatus(ServerReportStatus.MISSING)
        )
    }
}
~~~

Các tests này xác nhận **mapping domain → UI state**, chưa kiểm tra dữ liệu có bị render **trước** guard hay không. Cần thêm fake repository và UI integration test để assert `protectedContentVisible=false` trong `CHECKING_ACCESS`, `FORBIDDEN` và `WRONG_ACCOUNT`.

### 19.3. Test account generation khi callback muộn

Pseudo-test cho N38:

~~~text
Given session A generation=15, report R-101
When tap N-101 starts backend GET under A
And fake backend pauses completion
And user logs out A and logs in B (generation=16)
And fake backend releases a successful A response
Then navigation result is STALE
And active B UI does NOT show R-101
And B cache has no R-101 copied from A
And no second GET is attempted with B credential
~~~

Dùng `CompletableDeferred`/TestDispatcher trên Kotlin hoặc **continuation/fake async barrier** bên Swift. Tránh `Thread.sleep` để “hy vọng” response về đúng thứ tự; test race phải điều khiển được các điểm dừng/phát callback.

### 19.4. Kotlin: fake async gateway và generation

Một snippet test nguyên tắc `resolveReportTap` ở mục 8:

~~~kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.async
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationSessionRaceTest {
    @Test
    fun oldAccountResponseIsIgnored() = runBlocking {
        var active = SessionSnapshot("A", 15)
        val pending = CompletableDeferred<ApiReportResult>()
        val api = object : AuthenticatedReportApi {
            override suspend fun loadReport(
                reportId: String,
                expectedAccount: String
            ): ApiReportResult = pending.await()
        }
        val task = async {
            resolveReportTap(
                reportId = "R-101",
                targetAccountHint = "A",
                sessionAtStart = SessionSnapshot("A", 15),
                currentSession = { active },
                api = api
            )
        }
        // Test uses a controlled completion; production tests
        // should also assert request-start via fake barrier.
        active = SessionSnapshot("B", 16)
        pending.complete(
            ApiReportResult.Ok(
                AuthorizedReport("R-101", "Fake", "v3")
            )
        )
        assertEquals(RouteResolution.Stale, task.await())
    }
}
~~~

**Lưu ý về deterministic scheduling:** `async` có thể chưa bắt đầu trước khi `active` đổi, nhưng `sessionAtStart` là snapshot A nên logic guard vẫn cho kết quả stale trong ví dụ. Nếu cần chứng minh **request đã thực sự tới fake gateway dưới A trước logout**, thêm một `requestStarted` barrier và `await` barrier trước khi đổi active. Test này chỉ xác nhận **logic bỏ response khi generation đổi**, không mô phỏng OS thật.

### 19.5. Test latest explicit tap

~~~text
N-101 tap generation=7, GET R-101 held
N-102 tap generation=8, GET R-102 returns 200
UI renders R-102 after guard
Release N-101 response
assert currentNavigation == R-102
assert no R-101 frame was rendered
assert no duplicate navigation stack entry for N-102
~~~

Trong bài toán multi-scene, thêm `sceneId`: một callback của scene A không được dùng để thay NavigationPath scene B trừ khi app đã có policy điều phối cụ thể.

### 19.6. XCTest: phân loại status không bỏ qua quyền

~~~swift
import XCTest

enum OpenStatus {
    case authorized
    case unauthenticated
    case forbidden
    case missing
    case offline
}

enum OpenUI: Equatable {
    case detail
    case login
    case noAccess
    case unavailable
    case retry
}

func chooseUI(_ status: OpenStatus) -> OpenUI {
    switch status {
    case .authorized: return .detail
    case .unauthenticated: return .login
    case .forbidden: return .noAccess
    case .missing: return .unavailable
    case .offline: return .retry
    }
}

final class NotificationNavigationTests: XCTestCase {
    func testForbiddenCannotOpenDetail() {
        XCTAssertEqual(chooseUI(.forbidden), .noAccess)
    }

    func testOfflineIsNotForbidden() {
        XCTAssertEqual(chooseUI(.offline), .retry)
    }

    func testAuthorizedCanOpenDetailAfterGuard() {
        XCTAssertEqual(chooseUI(.authorized), .detail)
    }
}
~~~

`OpenStatus.authorized` phải được tạo **bởi layer đã kiểm tra server response + đúng session/owner**, không được khởi tạo từ `userInfo["authorized"]=true`. Unit test của hàm `chooseUI` không chứng minh server đã check ACL.

### 19.7. API contract test cho object-level authorization

Backend cần kiểm thử tối thiểu:

~~~text
GET /reports/R-101 with actor A, ACL READ allowed -> 200
GET /reports/R-101 with actor B, unrelated tenant -> 403 or masked 404
Revoke A READ R-101
GET /reports/R-101 with A again -> 403 or masked 404
GET /reports/R-103 deleted -> 404/410 by contract
GET /reports/R-101 without credential -> 401
~~~

**Không chỉ mock client trả 403** rồi kết luận backend bảo mật; phải có test against authenticated API/server policy ở môi trường kiểm thử. Xác minh không lộ `title`, attachment, comments hay user fields trong error response.

### 19.8. Test notification action có mutation

Giả sử action `MARK_NOTIFICATION_READ` có operation ID `ACTION-001`:

~~~text
POST /notifications/N-101/read
actor = A
operationId = ACTION-001

First request: server marks read and stores receipt.
Retry same operationId: idempotent success/no duplicate event.
Actor B: forbidden for N-101 if not member/recipient.
~~~

**Không coi `setAutoCancel(true)` hay `UNNotificationResponse.actionIdentifier` là server ack**. Nếu backend chưa có idempotency support, thiết kế conditional update/unique key/receipt phù hợp.

### 19.9. Test PendingIntent identity trên Android thực

Một instrumentation test:

1. Tạo N-101 → R-101 với requestCode/Intent identity A.
2. Tạo N-102 → R-102 với identity B.
3. Xác minh mỗi thông báo hiển thị đúng payload riêng (qua user interaction/test harness).
4. Tap N-101; Activity nhận `targetId=R-101`, không phải R-102.
5. Tap N-102; nhận `targetId=R-102`.
6. Nếu có process death trước tap, PendingIntent vẫn được OS xử lý theo contract; app rechecks auth.

**Không chỉ assert hai `Intent` Java/Kotlin objects khác nhau** rồi coi PendingIntent identity khác: `extras` không tham gia matching theo cách nhiều người tưởng.

### 19.10. Test iOS delegate và scene

Một XCUITest/device integration:

1. Tạo/test-deliver một notification hợp lệ trong môi trường OS được hỗ trợ.
2. Đưa app về background hoặc terminate theo cách phù hợp test.
3. Tap notification.
4. Xác nhận `didReceive response` và handoff route.
5. Nếu cần login, không render detail trước.
6. Đăng nhập A, backend trả authorized → render R-101.
7. Chạy lại với B hoặc ACL revoked → không render.
8. Với iPad multi-scene, xác minh đúng cửa sổ nhận navigation.

**Simulator injection, unit invoking delegate, và APNs delivery production là ba phạm vi khác nhau**. Report cần nêu loại thiết bị/OS, cách notification được tạo và điều nào được đo trực tiếp.

### 19.11. Test app/process restore không khôi phục ACL

~~~text
Session A opens R-101 legitimately.
App stores NavigationPath containing R-101.
Backend revokes A permission while app closed.
App resumes/restores route.
Expected: guarded screen checks server ACL again.
No protected content from persisted UI state renders before denial.
~~~

Điều này đặc biệt quan trọng nếu app persist **full UI view models** hoặc serialized detail data: restore phải phân biệt **routing state** với **data authorization**.

### 19.12. Giới hạn kết luận test

Unit parser và fake gateway có thể xác nhận logic; chúng không tự chứng minh:

- Android 12+ notification trampoline restrictions trên mọi thiết bị.
- Android 13+ permission/notification UI thực.
- iOS APNs delivery khi Focus/Summary hoặc app force-quit.
- Mọi race scene lifecycle trên iPad.
- Backend production đã kiểm tra tenant ACL đúng.
- Lock-screen preview không lộ PII trên mọi kiểu thiết bị.

Với các phạm vi chưa thử, ghi **NOT RUN** hoặc **REVIEW REQUIRED**, không tự điền `Actual` theo kết quả mong đợi.

## 20. Checklist phát hành và vận hành luồng notification → nội dung

### 20.1. Contract push và các loại intent

- [ ] Notification payload mang **schema version, target type, target ID và notification identity** cần thiết.
- [ ] Không gửi full report, token hoặc dữ liệu nhạy cảm vào title/body/metadata khi không được phép.
- [ ] Có allowlist route types, ID validation, giới hạn kích thước và fallback cho unsupported schema.
- [ ] Không suy report ID từ title/body hoặc route tùy ý.
- [ ] `accountHint` là gợi ý, không là quyền truy cập.
- [ ] Thông báo push, local notification, in-app banner và external link đều đi qua **cùng guard**.
- [ ] Notification **received** không tự dẫn tới **navigate** nếu người dùng chưa tương tác.
- [ ] Mỗi action `OPEN`, `MARK_READ`, `APPROVE`, `DISMISS` có hợp đồng riêng.
- [ ] Deep links/app links chỉ nhận scheme/host/path được phép.
- [ ] Verified App Link/Universal Link không được dùng thay object ACL.
- [ ] Có fallback Inbox khi target không tồn tại/không hỗ trợ.

### 20.2. Xác thực và phân quyền

- [ ] Khi tap, app kiểm tra session hiện tại và identity user, không tin permission từ payload.
- [ ] App so khớp active account/tenant với target context; **không tự dùng token account khác**.
- [ ] Backend GET report kiểm tra `READ_REPORT` theo object-level ACL.
- [ ] Backend action POST/PATCH kiểm tra đúng quyền mutation/version riêng.
- [ ] 401, 403, 404/410, 409, offline/5xx được phân biệt trong domain/UI.
- [ ] Token refresh/login không bỏ bước recheck account và ACL.
- [ ] Server trả authorized representation/field-level filtering đúng role.
- [ ] Không render cached protected content trước access check khi không có offline entitlement đã phê duyệt.
- [ ] Sau logout, cache và UI A không xuất hiện trong session B.
- [ ] Nếu offline access được hỗ trợ, có TTL/entitlement/owner scoping/retention policy và UX “offline”.
- [ ] Không dùng `allowed=true` từ preflight API để bỏ qua ACL ở GET thực (TOCTOU).
- [ ] Không tiết lộ report tồn tại ở tenant khác qua error messages.
- [ ] Revoke ACL khi màn hình đang mở có chính sách refresh/redact phù hợp, không chỉ dựa push.

### 20.3. Android

- [ ] Content tap dùng **PendingIntent tới Activity** phù hợp, không notification trampoline trái OS.
- [ ] PendingIntent identity khác nhau cho các notification không được phép đè lẫn.
- [ ] `FLAG_IMMUTABLE` được ưu tiên khi không cần mutable fill-in; mutability khai báo phù hợp target SDK.
- [ ] `FLAG_UPDATE_CURRENT` được hiểu là cập nhật PendingIntent cùng identity, không giải quyết collision extras.
- [ ] `MainActivity.onCreate` và `onNewIntent` parse đúng event theo lifecycle.
- [ ] Không replay Intent cũ mỗi lần `onResume`.
- [ ] UI/NavHost chỉ nhận route sau khi lifecycle/root/app dependencies ready.
- [ ] Compose không gọi `navigate()` trong composition body.
- [ ] Có `launchSingleTop`/back stack policy thích hợp, không nhân detail vì duplicate callback.
- [ ] FCM notification/data/mixed delivery được test ở foreground/background/cold start.
- [ ] Android notification channels được tạo/configured đúng; không bypass lựa chọn người dùng.
- [ ] Android 13+ `POST_NOTIFICATIONS` được xử lý theo target/OS và không biến thành ACL.
- [ ] Exported Activities/App Links validate Intent/URL, không tin extras do bên ngoài gửi.
- [ ] Action buttons có permission/confirmation/server idempotency phù hợp.

### 20.4. iOS/iPadOS

- [ ] `UNUserNotificationCenter.delegate` được đặt đủ sớm trong app lifecycle.
- [ ] `willPresent` chỉ xử lý presentation; không auto-navigate.
- [ ] `didReceive response` parse `actionIdentifier` đúng, phân biệt body/action/dismiss.
- [ ] Callback chuyển route intent nhỏ cho coordinator, không đợi backend lâu trong OS completion.
- [ ] SwiftUI root/NavigationPath sẵn sàng trước khi route được consume.
- [ ] Cold-start tap có đường login → account → ACL → render.
- [ ] Pending route qua process death (nếu sản phẩm yêu cầu) được persist tối thiểu và revalidated.
- [ ] `NotificationEntryStore` không giữ full report hoặc authorization boolean vĩnh viễn.
- [ ] iPad multi-scene có owner/scene routing và session generation; không mở sai cửa sổ.
- [ ] Universal Links/URL entry đi qua parser và guarded route như notification.
- [ ] Custom notification actions có authentication/authorization đúng và không tự commit mutation nhạy cảm khi chưa xác minh actor.
- [ ] APNs/FCM token mapping được cập nhật khi login/logout và token rotation.
- [ ] Silent push không được xem là guaranteed synchronization hay guaranteed UI navigation.
- [ ] Push preview/notification service extensions không đưa dữ liệu nhạy cảm quá purpose vào OS surfaces.

### 20.5. Trạng thái, race và UX

- [ ] Pending navigation state tách **received, validated, checking access, ready, consumed, denied, gone, retryable**.
- [ ] Từng tap có event identity/generation; callback trùng không tạo double navigation.
- [ ] Hai tap liên tiếp có policy latest explicit tap wins hoặc queue bounded rõ ràng.
- [ ] Callback cũ không điều hướng sau account switch/logout/scene destruction.
- [ ] User bấm Hủy hoặc mở một trang khác thì pending route cũ không cướp focus.
- [ ] Không có `403` retry loop hay login loop cho content deleted.
- [ ] Offline/5xx có thông điệp/retry phù hợp và không gán thành “không có quyền”.
- [ ] Unsaved form state được bảo toàn khi tap notification muốn đổi màn hình.
- [ ] Route không hỗ trợ có fallback Inbox/neutral screen.
- [ ] Back stack sau tap hợp lý khi user nhấn Back.
- [ ] Accessibility labels, focus order, cỡ chữ lớn và localization cho màn hình login/error.
- [ ] Khi nội dung đã thay đổi sau push, hiển thị **server-current state**, không giữ snapshot cũ.

### 20.6. Cache, privacy và vận hành

- [ ] Device token gắn account đúng policy, cleanup khi logout/switch.
- [ ] Notification body/lock screen không chứa thông tin cá nhân vượt disclosure.
- [ ] Không log access token, raw full report, private address hoặc URL mang secret.
- [ ] Cache/data layer phân vùng account/tenant và xóa/khóa khi logout theo retention.
- [ ] Backend áp per-object ACL trong response data và mutation, không chỉ tại entry screen.
- [ ] Có telemetry tách `ACCESS_DENIED`, `WRONG_ACCOUNT`, `CONTENT_GONE`, `OFFLINE`, `STALE`.
- [ ] Metrics/analytics không biến notificationId/reportId thành một tracking identifier không cần thiết.
- [ ] Dữ liệu notification history/lock screen có rủi ro còn tồn tại dù app cancel; payload được giảm thiểu từ đầu.
- [ ] Security review bao gồm external deep-link spoofing, PendingIntent identity/collision và backend object enumeration.
- [ ] Runbook khi notification gửi nhầm account yêu cầu **ngừng phát, sửa token binding, giảm payload, kiểm tra hậu quả và ACL**, không chỉ xóa notification local.

### 20.7. Chứng cứ kiểm thử

- [ ] Có parser unit tests cho schema/ID/type/URL bất hợp lệ.
- [ ] Có test N07/N08 thực hoặc contract cho PendingIntent identity.
- [ ] Có test foreground nhận push **không tự navigate**.
- [ ] Có Android cold start/Activity newIntent lifecycle test.
- [ ] Có iOS notification response/delegate/scene lifecycle test.
- [ ] Có server API test A allowed, B forbidden, A revoked, R-103 gone.
- [ ] Có test cache A không render trong session B, kể cả trong một frame.
- [ ] Có test logout trước callback và latest tap wins bằng fake async barrier.
- [ ] Có test offline/5xx và pending route cleanup.
- [ ] Có test notification action mutation idempotent và đúng role nếu feature dùng.
- [ ] Có privacy review lock-screen notification, logs, OS extensions, token binding.
- [ ] Report ghi chính xác `UNIT`, `INTEGRATION`, `DEVICE`, `BACKEND CONTRACT`, `PRIVACY REVIEW`; chưa chạy thì ghi NOT RUN.

### 20.8. Runbook: người dùng báo mở nhầm nội dung từ thông báo

~~~text
Incident: tap N-101 opens R-202 or unexpected screen
1. Verify app build/OS and payload schema (redacted, no secrets).
2. Check PendingIntent identity/requestCode/action/data URI collisions.
3. Check Activity onCreate/onNewIntent duplicate routing.
4. Check session/account generation at tap and response time.
5. Check whether backend verified object READ permission.
6. Ensure no unauthorized data was rendered/cached/logged.
7. Apply safe mitigation (disable affected action/route) if needed.
8. Fix stable identity, guard and add lifecycle regression tests.
~~~

**Không sao chép log chứa đầy đủ report hoặc user token vào ticket**. Nếu nghi có lộ dữ liệu, theo quy trình security incident của tổ chức thay vì chỉ sửa một bug navigation UI.

### 20.9. Runbook: thông báo cũ của tài khoản trước còn trên thiết bị

~~~text
Incident: B sees notification generated when A used the device
1. Determine whether message payload exposed sensitive information.
2. Review device-token/account binding and logout cleanup.
3. Stop sending future A notifications to mismatched devices.
4. Ensure tap-time account/ACL guard blocks B from opening A data.
5. Inspect protected cache partition and session generation.
6. Test logout->login B->tap stale notification.
7. Record privacy remediation and residual OS notification exposure.
~~~

**Không hứa `cancelAllNotifications()` xóa mọi bản sao lịch sử/đồng hồ đã nhận**. Hạn chế nhạy cảm cần bắt đầu từ nội dung server gửi và quyền backend tại lúc mở.

### 20.10. Câu hỏi chặn phát hành

1. Nếu account B chạm thông báo dành cho A, có **bất kỳ frame nào** hiển thị dữ liệu A không?
2. Nếu A bị thu hồi quyền ngay trước tap, backend GET có từ chối không?
3. Nếu report đã xóa, app có mắc login/403/404 loop không?
4. Nếu hai notification có cùng PendingIntent identity, chúng có mở nhầm target không?
5. Nếu tap lúc cold start, app có chờ session/NavHost trước khi navigate không?
6. Nếu người dùng đang sửa bản nháp chưa lưu, tap có làm mất thay đổi không?
7. Nếu A logout khi HTTP response đang chờ, callback có bị bỏ theo session generation không?
8. Nếu người dùng tắt notification permission, họ còn mở inbox và report được phép không?
9. Nếu report được phê duyệt từ action button, backend có kiểm tra quyền và idempotency không?
10. Nếu thiết bị không có mạng, có ứng dụng nào lén mở protected cache trước khi biết quyền không?
11. Nếu report URL ngoài app được sửa host/path, parser có chặn trước khi chạm dữ liệu không?
12. Test report có bằng chứng riêng từ **backend ACL** và **device cold start** chưa?

Nếu chưa trả lời được những câu hỏi về **cross-account, per-object ACL, cache và callback đến muộn**, không thể tuyên bố “thông báo mở đúng và an toàn” chỉ vì demo một lần với session còn hợp lệ.

## 21. Tài liệu tham khảo, câu hỏi củng cố và tổng kết

### 21.1. Android: notifications, PendingIntent và Navigation

- [Android Developers — Create a notification](https://developer.android.com/develop/ui/views/notifications/build-notification): xây notification, content intent, channel và các hành vi hiển thị.
- [Android Developers — Start an Activity from a notification](https://developer.android.com/develop/ui/views/notifications/navigation): cách tạo PendingIntent và back stack hợp lý khi người dùng chạm.
- [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent): identity, `FLAG_UPDATE_CURRENT`, immutability/mutability và matching semantics.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): `POST_NOTIFICATIONS` trên Android được áp dụng và các trường hợp quyền.
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels): quản lý loại notification và user choices.
- [Android Developers — Notification trampolines](https://developer.android.com/about/versions/12/behavior-changes-12#notification-trampolines): hành vi và hạn chế khi dùng receiver/service để launch Activity từ notification.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): NavHost, destinations, back stack và truyền định danh tối thiểu.
- [Android Developers — App Links](https://developer.android.com/training/app-links): domain verification, deep-link routing và lifecycle.
- [Android Developers — Tasks and back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack): launch modes, `onNewIntent`, task behavior.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): ViewModel, state, repository và phân chia UI/data layers.

### 21.2. Firebase Cloud Messaging

- [Firebase — Android message handling](https://firebase.google.com/docs/cloud-messaging/android/receive): cách FCM xử lý notification/data messages ở foreground/background.
- [Firebase — Message types](https://firebase.google.com/docs/cloud-messaging/customize-messages/set-message-type): notification messages, data messages và các khác biệt.
- [Firebase — FCM message handling on iOS](https://firebase.google.com/docs/cloud-messaging/ios/receive): tích hợp FCM/APNs theo iOS lifecycle.
- [Firebase — Manage registration tokens](https://firebase.google.com/docs/cloud-messaging/manage-tokens): vòng đời registration token và cập nhật mapping thiết bị.

**FCM không cấp quyền đọc tài nguyên**. Các tài liệu trên mô tả giao nhận và callback theo nền tảng; phải bổ sung server authorization ở product backend.

### 21.3. Apple: UserNotifications, Scene và Universal Links

- [Apple Developer — UserNotifications](https://developer.apple.com/documentation/usernotifications): hệ thống notifications và notification actions.
- [Apple Developer — UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter): authorization, request/delegate và quản lý notifications.
- [Apple Developer — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate): callback presentation và user interaction.
- [Apple Developer — UNNotificationResponse](https://developer.apple.com/documentation/usernotifications/unnotificationresponse): action identifier và notification request khi người dùng tương tác.
- [Apple Developer — UNNotificationCategory](https://developer.apple.com/documentation/usernotifications/unnotificationcategory): custom actions cho notification.
- [Apple Developer — APNs](https://developer.apple.com/documentation/usernotifications/setting_up_a_remote_notification_server): payload và triển khai push server theo APNs.
- [Apple Developer — SwiftUI NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): điều hướng, NavigationPath và trạng thái UI.
- [Apple Developer — SwiftUI Scene](https://developer.apple.com/documentation/swiftui/scene): scene lifecycle và quản lý nhiều cửa sổ.
- [Apple Developer — Supporting Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app): thiết lập Universal Links và domain association.
- [Apple Developer — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/): cách cung cấp thông tin về dữ liệu ứng dụng thu thập/sử dụng.

### 21.4. Security và backend access control

- [OWASP API Security Top 10](https://owasp.org/API-Security/): các rủi ro API gồm Broken Object Level Authorization.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, object-level checks, permission review và verification.
- [OWASP Deep Link Validation](https://mas.owasp.org/MASTG/): tham khảo mobile security tests liên quan entry points, platform IPC và data exposure.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle, login/logout và token handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh dữ liệu nhạy cảm trong logs/telemetry.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP 401, 403, 404/410, caching và conditional responses.

### 21.5. Lưu ý về SDK, OS và phạm vi bằng chứng

Các API, giới hạn notification, PendingIntent mutability, Android target SDK requirements, FCM delivery behavior, iOS background presentation/scene lifecycle và cách triển khai Navigation có thể thay đổi theo **OS, targetSdk, phiên bản Jetpack/FCM, Swift/iOS deployment target và chính sách cửa hàng ứng dụng**. Ví dụ trong bài là **khung kiến trúc và code học tập**, không phải một project đã build, chạy thử APNs/FCM hoặc chứng minh tất cả devices có cùng hành vi.

Để triển khai thật, đội phát triển cần xác nhận:

1. Định dạng metadata/push payload do backend và SDK đang dùng.
2. API/version của Navigation Compose, Android notification permission và PendingIntent.
3. APNs/FCM message type, iOS notification categories/delegate và scene owner.
4. Contract `GET /reports/{id}` kiểm tra object ACL và trả lỗi nhất quán.
5. Cách session/token/tenant binding được lưu, refresh, logout và cache.
6. Privacy rules/retention cho nội dung hiển thị trên lock screen.
7. Bằng chứng từ device tests và backend contract tests đối với những nhánh bảo mật.

**Không suy quota/delivery guarantees, chính sách permission mới nhất hoặc lời hứa bảo mật production chỉ từ một đoạn code minh họa.** Đọc tài liệu SDK thực tế và test các nền tảng/phiên bản trong ma trận phát hành.

### 21.6. Mười câu hỏi củng cố

1. **Notification permission có đồng nghĩa có quyền xem report không?**  
   Không. Nó điều khiển notification presentation; backend ACL quyết định quyền tài nguyên.

2. **Vì sao nên gửi `targetId` thay vì full report?**  
   Để giảm dữ liệu nhạy cảm trong OS notification surfaces, tránh snapshot cũ và tải nội dung đã authorized.

3. **Khi tap N-101 mà user B đang login, có thể mở R-101 không?**  
   Không tự động. Phải có account đúng và server READ permission; B không có quyền thì fallback.

4. **`FLAG_IMMUTABLE` và `FLAG_UPDATE_CURRENT` có mâu thuẫn không?**  
   Không. App creator có thể update PendingIntent identity hiện có; sender không được tự sửa fill-in khi immutable.

5. **Vì sao extras không đủ phân biệt hai PendingIntent?**  
   Matching không coi extras là identity; phải dùng requestCode/action/data identity được thiết kế rõ.

6. **`willPresent` trên iOS có nghĩa user đã chạm notification?**  
   Không. Nó xử lý foreground presentation; `didReceive response` xử lý interaction.

7. **Nếu A có quyền lúc push gửi nhưng bị revoke trước tap, điều gì xảy ra?**  
   Backend GET hiện tại phải từ chối và UI không render cache protected.

8. **Nếu báo cáo bị xóa, có nên yêu cầu login lại vô hạn?**  
   Không. Xử lý `CONTENT_UNAVAILABLE`/404 hoặc masked error theo contract.

9. **Nếu N-101 response trả sau tap N-102, route nào thắng?**  
   Theo policy latest explicit tap của một host, N-102; N-101 callback phải bị bỏ qua.

10. **Nếu app ngoại tuyến, có thể mở cache nhạy cảm từ push không?**  
    Không mặc định; chỉ khi sản phẩm có offline entitlement/owner policy có căn cứ và đã được đánh giá. Nếu chưa thể xác minh, hiển thị fallback an toàn.

### 21.7. Những lỗi điển hình cần tránh

~~~text
ANTI-PATTERN 1:
  notification.targetId -> navigate detail -> render local cache
  then check ACL in background
  => có thể lộ dữ liệu trước 403.

ANTI-PATTERN 2:
  if userIsLoggedIn -> open any targetId
  => không kiểm tra object/tenant authorization.

ANTI-PATTERN 3:
  same PendingIntent requestCode for all notifications;
  FLAG_UPDATE_CURRENT replaces extras
  => tap cũ mở nhầm target mới.

ANTI-PATTERN 4:
  user B logged in -> old response A rendered later
  => cross-account leakage.

ANTI-PATTERN 5:
  notification received in foreground -> automatically navigate
  => không tôn trọng explicit user intent.

ANTI-PATTERN 6:
  403/404 -> automatically retry on every onResume
  => navigation/login loops.

ANTI-PATTERN 7:
  push body contains full report, secret or personal address
  => dữ liệu có thể lộ trước khi mở app.
~~~

### 21.8. Kết luận

**Chạm thông báo là một đề nghị điều hướng, không phải một chứng chỉ truy cập.** Ứng dụng phải chuyển payload thành một route có cấu trúc, đợi navigation host và session sẵn sàng, xác minh tài khoản/tenant rồi **kiểm tra lại quyền xem tài nguyên bằng backend tại thời điểm mở**. Nội dung đã đổi, đã xóa hoặc bị thu hồi quyền cần được xử lý bằng trạng thái an toàn, không lấy bản sao trong push/cache để mở vượt quyền.

Trên Android, `PendingIntent`, Activity `onCreate/onNewIntent`, FCM và Compose Navigation phối hợp để nhận tap, nhưng yêu cầu riêng về **identity PendingIntent, mutability, task stack và notification trampolines** phải được đáp ứng. Trên iOS, `UNUserNotificationCenterDelegate` nhận sự kiện tương tác, còn SwiftUI/scene coordinator chờ đúng lifecycle; **`willPresent` không phải một lần tap**. Cả hai nền tảng cần phân biệt sự kiện được giao với sự kiện người dùng chọn mở nội dung.

Một luồng đáng tin là **notification tap → parser allowlist → pending intent → auth/account → server object ACL → authorized content → navigation**, với đường riêng cho **LOGIN_REQUIRED, WRONG_ACCOUNT, ACCESS_DENIED, CONTENT_GONE, OFFLINE và STALE_CALLBACK**. Khi app đổi tài khoản, báo cáo bị thu hồi, mạng mất hoặc callback về muộn, hệ thống **không mở nhầm, không lộ dữ liệu, không bỏ qua quyền và không làm mất công việc đang sửa**. Đó là tiêu chuẩn để liên kết thông báo với nội dung một cách hữu ích, an toàn và có thể kiểm chứng trên Android/iOS.
