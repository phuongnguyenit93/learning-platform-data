# Xử lý thông báo khi ứng dụng đang mở, chạy nền hoặc chưa khởi chạy

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **thông báo hiển thị cho người dùng**, **dữ liệu sự kiện từ push**, **local notification**, **callback nhận thông điệp**, **callback khi người dùng tương tác** và **tình trạng tiến trình ứng dụng**.
2. Giải thích hành vi Android và iOS khi ứng dụng **đang mở (foreground)**, **đang chạy nền/suspended**, **chưa có process**, **được khởi chạy từ thao tác nhấn** hoặc **bị người dùng force-stop/force-quit**; không hứa callback nền được gọi trong mọi trạng thái.
3. Chọn cách trình bày nội dung tại foreground: cập nhật giao diện, hiển thị in-app banner hoặc system notification theo mức ưu tiên và ngữ cảnh; tránh thông báo trùng với màn hình đang mở.
4. Thiết kế **notification tap → intent/response → pending navigation → xác thực tài khoản → truy vấn dữ liệu thật → mở đúng màn hình** trên cả warm start và cold start, kể cả khi người dùng phải đăng nhập trước.
5. Tích hợp Android **FCM**, `FirebaseMessagingService`, `NotificationChannel`, quyền `POST_NOTIFICATIONS`, `PendingIntent`, `onCreate/onNewIntent` và giới hạn chạy nền phù hợp.
6. Tích hợp iOS **APNs**, `UNUserNotificationCenterDelegate.willPresent`, `didReceive`, `UIApplicationDelegate`, scene/SwiftUI routing, notification authorization và quy tắc **silent/background push**.
7. Thiết kế payload tối thiểu gồm `eventId`, `entityId`, `tenantId`, `type`, `revision` thay vì nhúng toàn bộ dữ liệu nhạy cảm; kiểm server authorization khi user mở nội dung.
8. Xử lý trùng thông điệp, đến sai thứ tự, push đến muộn, collapse/TTL, token thay đổi, notification bị chặn bởi quyền/Focus, nhiều tài khoản và nhiều scene.
9. Phân biệt **push không phải nguồn dữ liệu đáng tin để bảo đảm xử lý nghiệp vụ**: ứng dụng đồng bộ từ backend và lưu trạng thái bền; silent push là tín hiệu gợi ý, không phải cơ chế job bắt buộc chạy đúng giờ.
10. Lập ma trận kiểm thử **Android × iOS × payload × app state × user action × auth state**, kiểm cả tính đúng của navigation lẫn quyền riêng tư và khả năng phục hồi khi không có callback.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ta phát triển, kiểm thử và phát hành ứng dụng native Android/iOS, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, kết nối SDK và tác vụ nền. Bài thuộc chương **Thông báo**, tập trung vào **sự khác nhau giữa thời điểm hệ điều hành hiển thị thông báo và thời điểm app thực sự có thể xử lý thông báo đó**.

**Nguyên tắc xuyên suốt:** *Push notification là tín hiệu từ server đến hệ điều hành và đôi khi đến ứng dụng; nó không phải lệnh chắc chắn thức dậy, không phải nguồn sự thật của dữ liệu nghiệp vụ, và một lần “đã gửi push” không tương đương người dùng đã đọc.* Khi người dùng nhấn thông báo, ứng dụng phải khôi phục điều hướng dựa trên **trạng thái hiện tại và quyền hợp lệ**, không chỉ dựa trên một object navigation nằm trong RAM.

## 1. Bài toán: thông báo đơn hàng đến ở ba trạng thái ứng dụng

Ứng dụng giao nhận **Phiếu giao hàng** cho nhân viên kho nhận sự kiện **“Đơn DH-2048 cần xác nhận”**. Server gửi một push qua FCM (Android) hoặc APNs (iOS) có nội dung hiển thị và khóa tra cứu đơn hàng.

Ba tình huống xảy ra:

1. **Foreground:** nhân viên đang xem danh sách đơn trên app; push đến. Nếu app vừa cập nhật danh sách vừa tự hiện banner hệ thống và thêm một modal, user có thể thấy **ba lần nhắc** cho một sự kiện.
2. **Background:** user đã chuyển sang app khác; hệ điều hành có thể đưa alert vào notification shade/Notification Center. App **không nhất thiết** được phép chạy code tùy ý khi notification xuất hiện. Khi user nhấn, app mới phải điều hướng.
3. **Chưa khởi chạy:** process app không tồn tại; OS có thể hiển thị notification nếu được phép. Nhấn vào mở app từ đầu: database, session, navigation graph và repository có thể **chưa sẵn sàng**. Nếu code gọi `navController.navigate(...)` ngay từ callback quá sớm sẽ dễ mất intent hoặc mở sai màn hình.

### 1.1. Dữ kiện giả định cho tình huống xuyên suốt

| Dữ kiện | Giá trị minh họa |
| --- | --- |
| Tenant nhận đơn | `WAREHOUSE-A`. |
| Đơn hàng | `DH-2048`, thuộc WAREHOUSE-A. |
| Sự kiện thông báo | `EVT-2048-5`, revision 5. |
| Màn hình đích | `order_detail` với `orderId=DH-2048`. |
| User A | Có quyền xem đơn ở thời điểm gửi; có thể logout sau đó. |
| User B | Không được giả có quyền xem đơn chỉ vì cầm điện thoại lúc nhấn. |
| Push TTL | Do sản phẩm quyết định, có thể hết hạn trước khi user mở app. |
| Hành vi khi payload không đủ | Mở inbox hoặc trang thông báo an toàn, không tự đoán order ID. |

Đây là ví dụ học tập, không phải API đặc tả cho FCM/APNs. **Tên field, routing type, notification ID và retention window** cần được client/backend thống nhất trong một notification contract.

### 1.2. Hai đường đi không được nhập nhằng

```mermaid
flowchart TB
    A["Backend event EVT-2048-5"] --> B["Push provider: FCM/APNs"]
    B --> C{"Nền tảng và app state"}
    C --> D["OS trình bày notification nếu được phép"]
    C --> E["App nhận callback nếu đường delivery cho phép"]
    D --> F["User nhấn notification/action"]
    F --> G["App được khởi chạy/foreground"]
    E --> H["Gợi ý refresh/in-app UI khi thích hợp"]
    G --> I["Pending route + session readiness"]
    I --> J["Kiểm tenant/auth + fetch canonical order"]
    J --> K["Mở order_detail hoặc fallback an toàn"]
    H --> J
```

**Hiển thị** và **xử lý** là hai luồng khác nhau. App có thể không nhận callback khi OS đang hiển thị notification nền; ngược lại app có thể nhận data push nhưng không được phép/không có lý do để hiển thị banner.

## 2. Từ vựng cơ bản: local, remote, alert, data và interaction

| Khái niệm | Định nghĩa làm việc | Ví dụ |
| --- | --- | --- |
| **Remote push** | Server/provider chuyển payload đến thiết bị qua FCM/APNs. | “Đơn mới cần xác nhận”. |
| **Local notification** | Ứng dụng đăng ký một thông báo tại hệ điều hành trên thiết bị. | “Nhắc kiểm hàng lúc 17:00” theo scheduling hợp lệ. |
| **Visible/alert notification** | Thông báo có nội dung/banner/list/sound tùy quyền và chính sách OS. | Tiêu đề, body và hành động “Mở đơn”. |
| **Data-only/background message** | Thông điệp chủ yếu để báo app cập nhật dữ liệu khi có cơ hội. | “Danh sách đơn có revision mới”. |
| **Foreground presentation** | Cách hiển thị khi app đang mở và người dùng tương tác. | Inline chip hoặc một in-app banner. |
| **Notification response/tap** | User nhấn nội dung hoặc action; app cần xử lý yêu cầu này. | Điều hướng đến order detail. |
| **Delivery receipt/provider acceptance** | Provider nhận yêu cầu gửi hoặc có số liệu thiết bị theo khả năng. | Không đồng nghĩa user đọc/đã ACK nghiệp vụ. |
| **Business read/ack** | Server lưu user đã xem hoặc xác nhận theo chính sách. | Đơn được nhân viên xác nhận có auth. |

### 2.1. Gửi push ≠ hiển thị ≠ được xem ≠ xác nhận

Một event có thể đi qua các trạng thái:

```text
SERVER_EVENT_CREATED
  -> PUSH_PROVIDER_ACCEPTED
  -> DEVICE_PRESENTATION_POSSIBLE
  -> USER_TAPPED (optional)
  -> CLIENT_FETCHED_ENTITY
  -> USER_READ (only when product records a real read)
  -> BUSINESS_ACKNOWLEDGED (separate authorized action)
```

Không cập nhật `isRead=true` trên server chỉ vì FCM gửi thành công; cũng không tự xác nhận đơn khi user nhấn thông báo, trừ khi đó là **explicit authorized notification action** được thiết kế.

### 2.2. Payload quyết định đường callback

Trên Android dùng FCM, **notification payload** và **data payload** có behavior khác nhau giữa foreground/background; thông điệp kết hợp có quy tắc riêng. Trên iOS, APNs **alert** và **background update/silent** khác nhau về `aps`, header, quyền hiển thị và khả năng app được đánh thức.

Vì vậy không thể trả lời “push lúc app đóng sẽ gọi callback X” chỉ bằng từ **push**. Cần biết:

- OS và API/SDK version.
- Loại payload và header/priority.
- App state; notification permission, channel, Focus và battery settings.
- Người dùng có nhấn/action hay không.
- Process bị hệ thống dừng bình thường hay bị người dùng **force-stop/force-quit**.

### 2.3. Không đồng nhất “app chưa chạy” và “bị người dùng buộc dừng”

**Chưa có process** có thể chỉ là Android/iOS đã thu hồi app khỏi RAM; hệ điều hành vẫn có thể hiển thị alert push và khởi chạy app khi user nhấn. **Force-stop Android** và **force-quit iOS** là hành động của người dùng có các hạn chế khác: không được thiết kế như thể push chắc chắn khởi động code nền trong trạng thái này. Với Apple, user force-quit có thể chặn cơ hội relaunch app nền cho remote notifications; alert có thể vẫn được hệ thống trình bày theo điều kiện. Với Android, trạng thái force-stop thường ngăn app nhận FCM cho tới khi user chủ động mở lại; phải test chính xác theo thiết bị/OS/provider, không dùng “swipe app khỏi recent” làm phép thử tương đương.

## 3. Ma trận vòng đời: foreground, background, not running và tap

### 3.1. Hành vi thường gặp khi có alert/notification message

| Trạng thái | Android FCM alert/notification | iOS APNs alert | Ứng dụng nên làm |
| --- | --- | --- | --- |
| **Foreground** | Thông điệp đến `onMessageReceived` trong trường hợp FCM hỗ trợ; FCM SDK **không tự trình bày notification** như đường background. | `UNUserNotificationCenterDelegate.willPresent` khi notification được giao lúc app foreground; mặc định alert có thể không hiện nếu app không chọn presentation options. | Cập nhật dữ liệu và quyết định in-app/system presentation, tránh trùng. |
| **Background, process còn hoặc bị suspend** | Với **notification message**, FCM thường đưa notification vào system tray; `onMessageReceived` **không là callback mặc định** cho phần alert này. | OS có thể trình bày alert nếu quyền/chính sách cho phép, không có bảo đảm chạy code của app chỉ để render. | Chờ interaction, có dữ liệu bền và đồng bộ lại khi app mở. |
| **Not running, không force-stop** | OS/FCM có thể trình bày notification; tap mở launcher/intent và app cold start. | OS có thể trình bày alert; tap mở app/scene, response được chuyển qua delegate/lifecycle theo cấu hình. | Lưu pending navigation và đợi session + root UI sẵn sàng. |
| **Người dùng nhấn notification** | Activity nhận launch `Intent`/`onNewIntent` hoặc deep link/PendingIntent theo cách tạo. | `didReceive response` của `UNUserNotificationCenterDelegate` theo notification action; kết hợp scene lifecycle nếu cần. | Dedupe tap, kiểm auth, fetch server entity, route đúng một lần. |
| **Force-stop/force-quit** | FCM/background delivery không phải cơ chế đáng tin để khởi động app; trạng thái OS có thể chặn tới khi mở lại. | Silent/background wake thường không được thực thi như bình thường; presentation/tap phụ thuộc OS và quyền. | Không cam kết background callback hay xử lý nghiệp vụ. |

Đây là **ma trận nhận thức**, không phải bảng bảo đảm tuyệt đối trên mọi bản Android/iOS. Notification visibility còn chịu permission/channel/user settings, Focus/summary, delivery priority, TTL, trạng thái mạng và chính sách hệ điều hành.

### 3.2. Data-only và silent push khác alert

| Đường dữ liệu | Android | iOS | Giới hạn chung |
| --- | --- | --- | --- |
| **FCM data message** | Có thể vào `FirebaseMessagingService.onMessageReceived` khi được giao; việc chạy nền bị ràng buộc thời gian/ưu tiên/Doze. | Nếu gửi qua FCM tới iOS thì vẫn đi qua APNs, cần cấu hình Apple payload/header thích hợp. | Không dùng làm hàng đợi công việc nghiệp vụ bảo đảm delivery. |
| **APNs background update** | Không áp dụng trực tiếp. | `aps.content-available=1`, push type và priority thích hợp; iOS **có thể** đánh thức app trong một khoảng ngắn. | Có thể bị coalesce/throttle/không giao khi force-quit, pin hạn chế, background refresh bị tắt. |
| **Visible alert + data** | Với Android background, phần data của message kết hợp thường được chuyển qua launch Intent khi user tap, không qua foreground handler trong lúc OS hiển thị. | Notification response có userInfo khi user tương tác; silent callback không phải đường đi mặc định cho mọi alert. | Phân biệt thời điểm nhận alert với thời điểm tap. |

**Không triển khai lệnh bắt buộc như thu tiền, ghi xác nhận giao hàng, xóa record hoặc thay đổi giá** chỉ dựa trên data-only/silent push đến đủ mọi thiết bị. Backend phải sở hữu deadline và kết quả nghiệp vụ; client dùng push như tín hiệu gợi ý để fetch state khi có thể.

### 3.3. Các trạng thái tiến trình Android cần phân biệt

- **Activity resumed/visible:** user đang tương tác, thích hợp cập nhật in-app.
- **Activity stopped nhưng process còn:** có thể nhận event tùy kiểu push; không giữ Activity reference để route.
- **Process không còn do hệ thống:** FCM/OS có thể khởi chạy thành phần phù hợp khi được phép, nhưng không có bảo đảm luôn gọi callback cho mọi message.
- **Force-stop:** app bị hệ thống coi là stopped; không hứa FCM sẽ đánh thức cho tới khi user mở lại.
- **Tap từ notification:** tạo hoặc đưa task/Activity ra foreground; phải xử lý cả `onCreate` và `onNewIntent` tùy launch mode/back stack.

### 3.4. Các trạng thái iOS cần phân biệt

- **Active foreground scene:** foreground notification delegate có thể quyết định trình bày.
- **Inactive/background hoặc app suspended:** OS có thể trình bày alert độc lập app; silent/background execution chỉ được cấp có điều kiện.
- **Not running:** alert vẫn có thể được hệ thống trình bày; tap khởi chạy app, điều hướng phải đợi scene/SwiftUI.
- **Force-quit:** background launch bị hạn chế; không hứa silent push khởi chạy lại; có thể có alert được OS hiển thị.
- **Multi-scene/iPad:** một app có thể có hơn một scene, mỗi scene có lifecycle riêng; chọn đúng scene/route mà không lấy một global navigation controller bất kỳ.

## 4. Kiến trúc: push là tín hiệu, backend/DB là nguồn sự thật

### 4.1. Các thành phần

```mermaid
flowchart TD
    A["Backend: order event, authorization, read/ack"] --> B["Push gateway"]
    B --> C["FCM/APNs"]
    C --> D["OS notification system"]
    C --> E["App callback when eligible"]
    D --> F["Tap/action response"]
    E --> G["Notification event intake"]
    F --> H["Pending route inbox"]
    G --> I["Data refresh hint / in-app presentation"]
    H --> J["Session & navigation readiness gate"]
    I --> K["Repository/API sync canonical entity"]
    J --> K
    K --> L["Local DB state / UI"]
    L --> M["Detail route, inbox fallback, authorized action"]
```

Thành phần nào làm gì:

- **Backend:** tạo sự kiện, kiểm quyền, trả entity hiện tại và trạng thái đã đọc/xác nhận.
- **Push gateway:** format payload/header theo nền tảng, quản TTL/collapse và token routing; không lấy provider accepted làm user read.
- **OS:** xử lý permission, channel/category, Focus, banner/list, tap và lịch hoạt động.
- **App intake:** nhận payload nếu callback có cơ hội, xác minh kiểu/schema, đưa event id vào lớp xử lý.
- **Repository:** đối chiếu revision, fetch server canonical state, giữ local cache/offline policy.
- **Navigation coordinator:** giữ pending intent bền đủ qua cold-start UI readiness, route chỉ khi auth/tenant hợp lệ.

### 4.2. Một push tối thiểu nên chứa gì?

Payload minh họa:

```json
{
  "eventId": "EVT-2048-5",
  "type": "ORDER_REQUIRES_CONFIRMATION",
  "tenantId": "WAREHOUSE-A",
  "entityType": "order",
  "entityId": "DH-2048",
  "revision": "5",
  "route": "order_detail"
}
```

Các khóa ở đây là **contract của ứng dụng**, không phải một FCM/APNs payload hoàn chỉnh. Ở Android FCM data messages, values trong `data` thường là strings; ở iOS payload nằm trong `aps` và các custom fields ngoài `aps` theo format APNs. Đừng tự gửi object JSON thô nói trên vào APNs mà bỏ `aps` và headers cần thiết.

Không nhúng danh sách hàng hóa, địa chỉ khách, tọa độ hay secret vào custom payload chỉ để app không phải fetch. Payload có thể lộ qua lock screen, logs, analytics, backup/debug và chỉ là **hint**; user đã logout/thu hồi quyền trước khi nhấn vẫn phải bị backend từ chối đúng.

### 4.3. Push và database refresh không được vòng lặp vô hạn

```text
Push EVT-2048-5 arrives
    -> inbox records eventId/revision
    -> repository refreshes order if permitted
    -> DB updates revision 5
    -> UI observes DB change

User presses notification
    -> pending route {type=order_detail, id=DH-2048}
    -> await auth/navigation readiness
    -> repository gets order/current permission
    -> open detail, not raw payload snapshot
```

Nếu cùng event gửi ba lần, cập nhật revision và event dedupe không nên làm ba API refresh không cần thiết. Nếu event revision 4 đến sau revision 5, đừng overwrite dữ liệu mới bằng snapshot cũ. **Không** mở route ngay từ callback SDK trên background thread.

## 5. Quyền, kênh và tùy chọn người dùng quyết định việc hiển thị

### 5.1. Android 13+: POST_NOTIFICATIONS

Từ Android 13 (API 33), phần lớn **non-exempt notifications** cần runtime permission `android.permission.POST_NOTIFICATIONS` theo cấu hình/target SDK và trạng thái cấp quyền. App không nên mặc định được phép hiện banner chỉ vì token FCM có hiệu lực. Một số ngoại lệ và quy tắc riêng áp dụng cho foreground service notifications và các loại thông báo đặc biệt; **permission notifications** và **quyền chạy foreground service** không phải cùng một thứ.

```xml
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
```

Trong ứng dụng thực, request permission tại thời điểm user hiểu giá trị của thông báo, dùng Activity Result APIs hoặc phương án chuẩn SDK; có UI fallback khi user từ chối, không nhắc xin quyền mỗi lần nhận push.

### 5.2. Android 8+: NotificationChannel

Từ Android 8 (API 26), notifications cần được gắn với **channel ID** thích hợp. Channel có importance, sound/vibration/badges theo cấu hình được OS/user điều khiển. Sau khi tạo, app **không thể kỳ vọng mọi thuộc tính channel có thể thay đổi tùy ý bằng code**; user có thể chỉnh channel settings. Thiết kế một vài channel **có ý nghĩa nghiệp vụ**, không tạo một channel mới cho mỗi đơn hàng.

Ví dụ:

- `orders`: đơn mới cần xử lý.
- `sync_status`: trạng thái đồng bộ, ưu tiên thấp.
- `security`: cảnh báo bảo mật quan trọng theo policy.

Không dùng importance cao cho mọi thông báo marketing để cố vượt user preferences; người dùng có thể tắt toàn bộ channel.

### 5.3. iOS authorization và Focus

iOS dùng `UNUserNotificationCenter.requestAuthorization(options:)` cho alert/sound/badge; có những trạng thái như authorized, denied, provisional, ephemeral tùy ngữ cảnh/capability. **Provisional authorization** có thể cho thông báo trình bày ít gây gián đoạn hơn; không giả định banner nổi lên như authorized đầy đủ. User còn có thể bật **Focus, Scheduled Summary, tắt alert/sound, chặn app hoặc cấu hình theo notification type**.

Với iOS, **alert notification được hệ thống phân phối** và **background content update** là hai mục đích khác nhau; silent push không “xin quyền alert” để được chạy code nền vô hạn.

### 5.4. Permission được cấp không bằng bảo đảm sẽ hiện

| Điều kiện | Thông báo có thể không nổi banner? | App xử lý |
| --- | --- | --- |
| Android permission bị từ chối. | Có. | Giữ thông tin trong in-app inbox, hướng người dùng tới Settings khi hợp lý. |
| Android channel disabled/importance thấp. | Có. | Không cố tạo channel khác để lách lựa chọn. |
| iOS notifications denied/Focus/Summary. | Có. | Không coi việc không xuất hiện banner là backend không có event. |
| User tắt âm thanh, DND hoặc OS nhóm thông báo. | Có. | Không hứa âm thanh/heads-up chắc chắn. |
| Payload TTL hết hoặc token invalid. | Có. | Backend state/in-app refresh là nguồn sự thật. |
| App foreground và không trình bày system notification. | Có chủ ý. | Dùng in-app UI khi phù hợp. |

**Đánh giá “đã nhận thông báo” bằng một banner nhìn thấy trên thiết bị duy nhất** là chưa đủ. Test cả quyền bị từ chối và màn hình inbox vẫn truy cập được nội dung cần xử lý.

## 6. Android: nhận FCM và quyết định foreground presentation

### 6.1. Khai báo MessagingService

Firebase Cloud Messaging dùng `FirebaseMessagingService` cho các callback theo loại message và điều kiện delivery mà SDK hỗ trợ. Cấu hình Firebase/Google Services plugin, credentials và `google-services.json` phải đúng dự án/môi trường phát hành; ví dụ manifest:

```xml
<application ...>
    <service
        android:name=".push.AppMessagingService"
        android:exported="false">
        <intent-filter>
            <action android:name="com.google.firebase.MESSAGING_EVENT" />
        </intent-filter>
    </service>
</application>
```

`FirebaseMessagingService` là thành phần dịch vụ, **không phải Activity** và không được giữ `NavController`/`Activity` để điều hướng. Khi ứng dụng foreground, callback nhận FCM có thể quyết định UI updates hoặc tự tạo system notification. Khi ứng dụng background, hành vi còn phụ thuộc message có `notification` hay `data`.

### 6.2. Kotlin: intake dữ liệu nhỏ, không làm network lâu trong callback

Ví dụ **mô hình nhận event**:

```kotlin
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

class AppMessagingService : FirebaseMessagingService() {

    override fun onMessageReceived(message: RemoteMessage) {
        val eventId = message.data["eventId"]
            ?.takeIf { it.isNotBlank() }
            ?: return
        val eventType = message.data["type"]
            ?.takeIf { it.isNotBlank() }
            ?: return
        val entityId = message.data["entityId"]
            ?.takeIf { it.isNotBlank() }
            ?: return
        val tenantId = message.data["tenantId"]
            ?.takeIf { it.isNotBlank() }
            ?: return

        // App-scoped inbox/store/scheduler, KHÔNG tham chiếu Activity.
        val intake = (application as PushServices).pushIntake
        intake.acceptHint(
            eventId = eventId,
            type = eventType,
            entityId = entityId,
            tenantId = tenantId,
            revision = message.data["revision"]
        )
    }

    override fun onNewToken(token: String) {
        // Bảo quản/cập nhật token qua repository có auth & retry.
        // Không log token ra console/analytics.
        (application as PushServices).tokenRepository
            .onTokenChanged(token)
    }
}

interface PushServices {
    val pushIntake: PushIntake
    val tokenRepository: PushTokenRepository
}

interface PushIntake {
    fun acceptHint(
        eventId: String,
        type: String,
        entityId: String,
        tenantId: String,
        revision: String?
    )
}

interface PushTokenRepository {
    fun onTokenChanged(token: String)
}
```

**Giới hạn ví dụ:** đây là skeleton với interfaces; `Application` thật phải cung cấp services tương ứng và hàm `acceptHint` phải hoàn thành rất nhanh (ví dụ ghi một signal/id nhỏ hoặc yêu cầu refresh bền) chứ **không upload hàng trăm ảnh, gọi API lâu hoặc giữ main thread**. `onNewToken` không nên trực tiếp gọi network blocking; lên lịch cập nhật token với repository, kiểm đúng account/installation. Bất kỳ bảo đảm xử lý lâu dài nào phải đến từ **local DB + WorkManager/workflow phù hợp**, không từ việc callback sống mãi.

### 6.3. Giới hạn thời gian của onMessageReceived

FCM cấp một **khoảng thực thi ngắn** cho callback; không được coi nó là foreground service hay một background job dài. Nên:

1. Parse input an toàn, kiểm size/schema/type và ngữ cảnh app.
2. Ghi một hint nhỏ vào storage nếu sản phẩm cần theo dõi.
3. Nếu cần fetch dữ liệu dài hoặc nhiều bước, **lên lịch** qua WorkManager phù hợp với network/priority, có idempotency.
4. Chỉ hiện notification nếu user permission/channel và chính sách UX cho phép.
5. Kết thúc callback sớm; không giả còn chạy sau khi return.

FCM **high priority** có thể cấp cơ hội xử lý khác normal priority và các trường hợp đủ điều kiện có khả năng schedule expedited work thuận lợi hơn, nhưng vẫn có **quota, Doze, delivery/notification policy**. Không dùng high priority cho mọi sự kiện chỉ để vượt tiết kiệm pin. Với **normal priority**, dữ liệu có thể bị trì hoãn trong Doze; không dùng push làm đồng hồ/cron.

### 6.4. Foreground: không cần tạo system notification cho mọi event

Ví dụ người dùng đang mở màn hình `order_detail(DH-2048)`:

- Nếu revision mới là một update nhỏ của chính đơn đang xem: cập nhật UI từ repository và hiển thị in-app status nhẹ, **không rung/banner hệ thống** thêm lần nữa.
- Nếu event liên quan đơn khác và quan trọng: app có thể hiện **in-app banner** dẫn tới đơn đó.
- Nếu app foreground nhưng event là cảnh báo an toàn phải nổi bật: cân nhắc **system notification** theo quyền/channel và yêu cầu accessibility.
- Nếu event chỉ báo có dữ liệu mới: fetch delta, update badge/inbox; không có nghĩa cần chặn user bằng modal.

Một event có thể được xử lý ở nhiều nơi (socket + push + refresh onResume). **Dedupe bằng event ID/revision và UI state**, không dựa vào giả định “foreground chỉ nhận từ một kênh”.

### 6.5. Tạo NotificationChannel một lần, chọn importance có chủ đích

```kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun ensureOrderChannel(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return

    val channel = NotificationChannel(
        "orders",
        "Đơn cần xử lý",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        description = "Thông tin thay đổi trạng thái và đơn cần xác nhận"
    }
    val manager = context.getSystemService(
        NotificationManager::class.java
    )
    manager.createNotificationChannel(channel)
}
```

Channel ID phải ổn định qua các bản phát hành. User có thể tắt sound/notification của channel; `createNotificationChannel` gọi lại với cùng ID không cho phép app cưỡng ép khôi phục tùy chọn người dùng. Nếu app có kênh marketing và kênh cảnh báo vận hành, nên tách đúng **ý nghĩa** và cho user điều chỉnh.

### 6.6. Kotlin: hiển thị notification do app chủ động quyết định

Một lớp riêng có thể tạo `PendingIntent` an toàn trỏ về `MainActivity`. Payload chỉ chứa **event ID/route hint**, không phải order content nhạy cảm.

```kotlin
import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun showOrderHint(
    context: Context,
    eventId: String,
    tenantId: String
) {
    ensureOrderChannel(context)

    if (Build.VERSION.SDK_INT >= 33 &&
        ContextCompat.checkSelfPermission(
            context, Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
    ) return

    val manager = NotificationManagerCompat.from(context)
    if (!manager.areNotificationsEnabled()) return

    val open = Intent(context, MainActivity::class.java).apply {
        action = "com.example.app.OPEN_NOTIFICATION"
        // Intent identity gồm data, tránh reuse extras sai
        // cho hai pending intents khác sự kiện.
        data = Uri.parse(
            "app-notify://event/" + Uri.encode(eventId)
        )
        putExtra("event_id", eventId)
        putExtra("tenant_id", tenantId)
        flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    }

    val pending = PendingIntent.getActivity(
        context,
        0,
        open,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )

    val notification = NotificationCompat.Builder(
        context, "orders"
    )
        .setSmallIcon(R.drawable.ic_notification)
        .setContentTitle("Có cập nhật đơn hàng")
        .setContentText("Nhấn để xem thông tin mới")
        .setAutoCancel(true)
        .setContentIntent(pending)
        .build()

    // Dùng stable id nếu muốn replace cùng event; với nhiều
    // events, cần phân biệt id để không vô tình ghi đè.
    manager.notify(eventId.hashCode(), notification)
}
```

**Đoạn code là minh họa:** cần có `MainActivity` và icon tài nguyên thật, thêm notification channel setup, runtime permission UX, Android manifest và tests. `eventId.hashCode()` có thể collision nên production nên có chiến lược notification ID ổn định/tách namespace. Scheme `app-notify://event/...` là URI nội bộ trong **explicit Intent**; không tự biến dữ liệu URI thành quyền truy cập entity. `FLAG_IMMUTABLE` thích hợp cho PendingIntent không cần hệ thống thay đổi extras; use case đặc biệt như inline reply có thể cần `FLAG_MUTABLE` đúng chính sách và phải hạn chế phạm vi.

Nếu Android 13+ đã từ chối notification permission, **không được coi việc không gọi `notify` là mất đơn hàng**. Repository vẫn phải fetch/sync từ server, còn inbox trong app vẫn xem được dữ liệu được phép.

## 7. Android background: notification payload, data payload và trường hợp kết hợp

### 7.1. Bảng phân biệt khi FCM thực sự được giao

| Loại FCM message | Foreground | Background / app không hiển thị | Cần xử lý |
| --- | --- | --- | --- |
| **Notification** | `onMessageReceived` có cơ hội xử lý/presentation theo FCM SDK. | FCM SDK/OS thường hiển thị trong system tray nếu notification permission/channel cho phép. | Không trông chờ `onMessageReceived` để chạy logic mỗi khi alert được OS render. |
| **Data-only** | `onMessageReceived` khi được giao. | Có thể được chuyển cho MessagingService khi OS/provider cho phép; normal priority có thể bị trì hoãn. | Short processing + WorkManager nếu cần; không đảm bảo khi force-stop. |
| **Notification + data** | Callback nhận cả phần liên quan khi app foreground. | System notification được trình bày; data thường được chuyển qua launcher Intent **khi user tap**. | Đường tap nhận data khác đường background processing. |

**Lưu ý:** các hành vi là mô tả thường gặp của **FCM Android SDK**. Nếu app tự hiển thị một notification từ data-only message, app chịu trách nhiệm channel/permission/PendingIntent. Nếu backend gửi cả notification payload để FCM tự hiển thị **và** app tạo một bản mới từ data ở background theo đường khác, có thể gây thông báo trùng.

### 7.2. Payload FCM minh họa (không phải APNs payload)

Ví dụ request JSON ở mức cấu trúc HTTP v1 FCM đã **lược bỏ credential/server endpoint**:

```json
{
  "message": {
    "token": "<DEVICE_REGISTRATION_TOKEN>",
    "notification": {
      "title": "Đơn hàng cần xử lý",
      "body": "Mở ứng dụng để xem chi tiết"
    },
    "data": {
      "eventId": "EVT-2048-5",
      "type": "ORDER_REQUIRES_CONFIRMATION",
      "entityId": "DH-2048",
      "tenantId": "WAREHOUSE-A",
      "revision": "5"
    },
    "android": {
      "notification": {
        "channel_id": "orders"
      },
      "ttl": "3600s"
    }
  }
}
```

**Giá trị TTL 3600 giây là ví dụ**, cần chọn theo loại event; nếu đơn đã bị hủy sau 10 phút, push quá cũ không nên tự mở một nội dung stale. Một số cấu hình HTTP v1 khác như `collapse_key`, priority và notification metadata phải được review theo nhu cầu giao tin. **Không coi một key tenantId trong data là chứng thực** — client vẫn fetch qua backend và backend kiểm quyền.

### 7.3. Không dùng data-only push để giữ socket/kết nối vô hạn

Ví dụ sai:

```text
onMessageReceived():
  while (true):
    poll /orders every second
    uploadAllPendingImages()
    keep Bluetooth session alive
```

Callback FCM **không phải một cơ chế cấp quyền chạy nền vô hạn**. Với công việc có thể trì hoãn cần bền, dùng WorkManager và DB outbox; với kết nối thực sự liên tục hoặc foreground services, áp chính sách/permission chuyên biệt và thiết kế có user value rõ.

### 7.4. Foreground service không phải notification thông thường

Một foreground service notification thể hiện một tác vụ đang chạy với ràng buộc lifecycle riêng. Có những ngoại lệ liên quan việc hiển thị khi permission bị từ chối, nhưng **không** đồng nghĩa FCM push có thể tự mở foreground service bất cứ lúc nào. Android hiện đại có **background FGS start restrictions, service types và permissions**, và FCM high-priority không là giấy phép vượt mọi hạn chế. Khi cần upload dài, đánh giá API transfer/job chuyên biệt phù hợp target SDK.

### 7.5. Android notification trampoline

Trên Android hiện đại, không nên tạo một notification tap trỏ tới BroadcastReceiver/Service chỉ để **khởi chạy Activity gián tiếp**, vì **notification trampolines** chịu hạn chế (đặc biệt Android 12+). Với thông báo mở màn hình, thường dùng `PendingIntent.getActivity` trực tiếp tới Activity/deep link có kiểm soát; xử lý dữ liệu trước/sau navigation trong repository/coordinator theo lifecycle, không chèn một service làm “cầu nhảy” để vượt background-start policy.

## 8. Android: nhấn thông báo khi Activity đang có hoặc cold start

### 8.1. Vì sao phải xử lý cả onCreate và onNewIntent?

`PendingIntent.getActivity` có thể:

- Tạo mới `MainActivity` khi app chưa chạy.
- Đưa Activity đã tồn tại lên foreground theo flags/launch mode.
- Gọi `onNewIntent` trên instance phù hợp thay vì `onCreate`, tùy task stack và cách tạo Intent.

Nếu chỉ đọc extras trong `onCreate`, tap khi app vẫn còn sẽ có thể bị bỏ qua. Nếu chỉ xử lý `onNewIntent`, tap mở app từ đầu sẽ không có route. **Không suy luận ngẫu nhiên từ “đang chạy nền” để biết callback nào chắc chắn được gọi**; test đúng launch mode và task stack.

### 8.2. Kotlin: trích event hint và giao cho pending router

```kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        receiveNotificationIntent(intent)
        // Sau đây tạo Compose root/nav graph; route được
        // giữ cho tới khi session + navigator ready.
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        receiveNotificationIntent(intent)
    }

    private fun receiveNotificationIntent(intent: Intent?) {
        if (intent?.action !=
            "com.example.app.OPEN_NOTIFICATION") return

        val eventId = intent.getStringExtra("event_id")
            ?.takeIf { it.length in 1..128 }
            ?: return
        val tenantId = intent.getStringExtra("tenant_id")
            ?.takeIf { it.length in 1..128 }
            ?: return

        // Chỉ ghi nhận ý định. KHÔNG gọi navController
        // khi app chưa biết user nào đang đăng nhập.
        (application as NotificationRouteServices)
            .pendingRouteInbox
            .recordTap(eventId, tenantId)
    }
}

interface NotificationRouteServices {
    val pendingRouteInbox: PendingRouteInbox
}

interface PendingRouteInbox {
    fun recordTap(eventId: String, tenantId: String)
}
```

Hàm `recordTap` cần có **đường lưu phù hợp với cold start/auth gate**. Có thể lưu event id trong một store tạm bền có TTL để vượt quá trình startup/login/process recreation, nhưng không cần lưu vô hạn hoặc lưu toàn payload nhạy cảm. Code ở trên là skeleton; trong sản phẩm thật phải xử lý **initial intent replay** nếu Activity recreate do cấu hình và **không điều hướng lần hai sau rotation**.

### 8.3. Deep link phải đi qua navigation gate

```mermaid
flowchart TD
    A["Tap PendingIntent"] --> B["Activity onCreate/onNewIntent"]
    B --> C["record pending route eventId"]
    C --> D{"App initialized?"}
    D -->|Không| E["Giữ pending route, init DB/session/NavHost"]
    E --> D
    D -->|Có| F{"Đúng tenant và auth?"}
    F -->|Chưa login| G["Login hoặc inbox an toàn; giữ pending TTL"]
    F -->|Sai tenant/quyền| H["Không mở entity; fallback an toàn"]
    F -->|Đúng| I["Repository fetch event/entity"]
    I --> J{"Entity còn tồn tại và user được xem?"}
    J -->|Có| K["Navigate một lần đến order_detail"]
    J -->|Không| H
```

Không dùng `intent.getStringExtra("orderId")` rồi lập tức render nội dung đã đính kèm trong push như dữ liệu thật. ID là **untrusted routing hint**, user có thể đã mất quyền; fetch phải đi qua auth API/tenant scope và lỗi 404/403/expired entity có đường fallback.

### 8.4. Back stack và nút Back

Nếu app cold start từ đơn hàng, back stack hợp lý có thể là:

```text
Home / Orders List -> Order Detail DH-2048
```

thay vì một Activity chi tiết trơ trọi không có nút quay lại hoặc nhảy ra khỏi app khi bấm Back. Với Navigation Component/Compose Navigation, dùng graph/deep-link APIs và tạo start destination/parent stack phù hợp. Với Activity riêng, cân nhắc `TaskStackBuilder` theo kiến trúc; không tự tạo nhiều instances của MainActivity từ một tap.

### 8.5. PendingIntent, extras và route deduplication

Hai `PendingIntent` có thể được Android xem là cùng intent identity **mặc dù extras khác nhau** nếu action/data/requestCode trùng. Vì vậy notification order A và B có thể bị “mở nhầm order cuối” nếu dùng một PendingIntent với cùng identity và update extras. Có thể dùng `data` chứa opaque event ID hoặc requestCode unique được cấp ổn định. Luôn thiết lập **FLAG_IMMUTABLE** khi phù hợp và chỉ dùng mutable cho use case được phép, tránh Intent hijacking/extra injection.

Khi user tap hai lần liên tiếp hoặc callback được giao lại khi Activity recreate:

- Dedupe theo **`(eventId, actionId, sessionGeneration)`** trong khoảng thích hợp.
- Không chặn một tap mới có ý định hợp lệ chỉ vì cùng entity ID nhiều giờ sau.
- Nếu app chưa khởi tạo, queue lại một pending route duy nhất cho cùng action; nếu có nhiều taps vào các đơn khác nhau, định nghĩa policy **latest tap wins** hoặc inbox queue.
- Khi đã navigate thành công, đánh dấu route intent đã xử lý; không tự phát lại mỗi lần màn hình xoay.

### 8.6. Notification action buttons

Khi có action “Xác nhận đơn” hoặc “Đánh dấu đã xem”:

- **Mở đơn:** navigation action, không tự thay đổi trạng thái business.
- **Đánh dấu đã xem:** cần idempotent API/local outbox và user scope; có thể xử lý theo UI hoặc action receiver theo chính sách OS.
- **Xác nhận giao hàng:** là thao tác quan trọng, nên yêu cầu xác thực/điều kiện nghiệp vụ, không tự gửi một request không có bảo đảm từ một extras key.
- **Dismiss:** bỏ notification khỏi màn hình không đồng nghĩa user đã xem đơn.

Không dùng một `BroadcastReceiver` nhận implicit intent từ ứng dụng bất kỳ để thực hiện thao tác nhạy cảm. Dùng explicit PendingIntent, kiểm action schema, hạn chế exported components và backend authorization.

## 9. Android: process không còn, force-stop, Doze và đồng bộ khi mở lại

### 9.1. Khi người dùng chỉ swipe app khỏi Recents

Thao tác vuốt một Activity/task khỏi màn hình **Recent apps** không nhất thiết giống `Force stop` trong Settings. Hệ điều hành/OEM có thể xử lý task/process khác nhau. Không viết logic:

```text
if appIsNotInRecents:
    assume FCM message is never displayed
```

hoặc ngược lại:

```text
if processIsDead:
    assume FirebaseMessagingService will always wake up
```

Trường hợp đúng phải được kiểm bằng payload thật, app state thật và Android OS/OEM mà sản phẩm hỗ trợ. **Không có bảo đảm app có thể chạy code nền bất cứ lúc nào chỉ từ việc server gửi push.**

### 9.2. Force-stop khác crash/OS memory eviction

Nếu người dùng vào Settings → Force stop, Android có thể đặt package ở trạng thái stopped, hạn chế khởi chạy tự động và phân phối push cho app. Không thiết kế một tác vụ đồng bộ quan trọng chỉ dựa vào khả năng FCM callback chạy trong trạng thái này. Khi người dùng **mở app lại**, nên:

1. Đọc session và local pending notifications/outbox.
2. Đồng bộ `/notifications?since=...` hoặc delta của domain từ backend.
3. Làm mới badge/inbox từ dữ liệu canonical.
4. Không tự phát các alert cũ vô hạn; áp TTL/collapse/read-state.
5. Giải quyết pending route từ notification tap nếu OS giao intent hợp lệ.

### 9.3. Doze, app standby, high priority

Trong Doze, app/network scheduling bị hạn chế; FCM **normal priority** có thể bị trì hoãn. **High priority** có cơ hội xử lý nhanh hơn cho những sự kiện thực sự cần người dùng chú ý, nhưng vẫn chịu policy/quota và có thể bị điều chỉnh nếu ứng dụng lạm dụng thông báo không hiển thị. Android có thể cho expedited WorkManager work được schedule từ high priority FCM trong điều kiện phù hợp; đây không phải bảo đảm cho mọi điện thoại.

Đừng dùng high priority để thực hiện một cron 1 phút hoặc gửi dữ liệu âm thầm liên tục. Với dữ liệu kinh doanh quan trọng, backend phải giữ event/ACK và app **reconcile khi có cơ hội**.

### 9.4. Khởi chạy UI từ background có hạn chế

Android hạn chế background Activity starts. Một data-only push **không nên tự bật màn hình chi tiết bất ngờ** khi user đang dùng ứng dụng khác. Hành vi chuẩn thường là:

- Nếu có quyền và giá trị rõ, hiển thị notification có PendingIntent.
- Khi user **nhấn**, Android khởi chạy hoặc đưa Activity vào foreground.
- App đi qua auth/route gate, không nhảy thẳng tới UI không được phép.

Không cố dùng một service, receiver hoặc notification trampoline làm đường vòng để tự mở Activity từ background. Cảnh báo toàn màn hình (**full-screen intent**) chỉ dành cho trường hợp và quyền/chính sách rất hạn chế như cuộc gọi/báo thức thực sự; không dùng cho thông báo đơn hàng thông thường.

### 9.5. Khi notification bị xóa khỏi shade

User có thể dismiss một notification mà không mở app, OS có thể nhóm hoặc dọn notification. Điều này **không phải bằng chứng đơn hàng được xác nhận/đã đọc**. Nếu muốn ghi dismiss analytics, dùng cơ chế được phép, không đẩy toàn bộ nghiệp vụ lên notification lifecycle callbacks. Server inbox vẫn cho user tra cứu các sự kiện chưa xử lý.

## 10. iOS: đăng ký delegate, permission và foreground presentation

### 10.1. APNs và UserNotifications đảm nhận vai trò khác nhau

- **APNs:** vận chuyển remote notifications tới thiết bị Apple qua provider/Apple Push Notification service.
- **UserNotifications framework:** cấp API xin quyền, category/action, local/remote notification presentation và response callback.
- **UIApplicationDelegate/scene/SwiftUI:** quản app launch và UI lifecycle khi user nhấn.
- **BackgroundTasks/URLSession:** xử lý một số công việc trì hoãn/transfer, **không là phần thay thế APNs callback** và không bảo đảm thức dậy đúng giờ.

Nếu dự án dùng Firebase Messaging ở iOS, FCM vẫn chuyển remote messages qua APNs; app phải cấu hình APNs token/FCM token, method swizzling hoặc delegate forwarding theo Firebase SDK và kiến trúc hiện hành. **Đừng tự đăng ký hai handler cạnh tranh khiến event được xử lý hai lần**.

### 10.2. Cấu hình authorization theo trải nghiệm

Chỉ nên xin quyền sau khi user hiểu giá trị của thông báo. Swift minh họa:

```swift
import UserNotifications
import UIKit

@MainActor
func askForOrderNotificationPermission() async -> Bool {
    let center = UNUserNotificationCenter.current()
    do {
        let granted = try await center.requestAuthorization(
            options: [.alert, .badge, .sound]
        )
        if granted {
            UIApplication.shared.registerForRemoteNotifications()
        }
        return granted
    } catch {
        return false
    }
}
```

Đây là luồng **xin quyền alert/sound/badge**, không phải mọi use case đều bắt buộc request ngay khi app launch. App có thể cần đăng ký APNs và xử lý background pushes theo một policy khác; xem SDK/capabilities/OS target. Nếu user từ chối, UI nên có **notification inbox** hoặc hỗ trợ Settings thay vì ép xin quyền lại liên tục.

### 10.3. Thiết lập UNUserNotificationCenterDelegate sớm

Khi app muốn nhận foreground presentation/tap callbacks, đặt `UNUserNotificationCenter.current().delegate` sớm trong vòng đời app (ví dụ `application(_:didFinishLaunchingWithOptions:)`), trước khi các notification response quan trọng được giao. Trong ứng dụng SwiftUI, có thể nối UIApplicationDelegate bằng `@UIApplicationDelegateAdaptor`.

```swift
import UIKit
import UserNotifications
import SwiftUI

final class AppNotificationDelegate: NSObject,
    UIApplicationDelegate, UNUserNotificationCenterDelegate {

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]?
    ) -> Bool {
        UNUserNotificationCenter.current().delegate = self
        return true
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler:
            @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        // Minh họa: product policy cho alert banner/list ở foreground.
        // Nếu đang ở đúng màn hình: có thể chọn [] và update UI.
        completionHandler([.banner, .list])
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler:
            @escaping () -> Void
    ) {
        let actionId = response.actionIdentifier
        let userInfo =
            response.notification.request.content.userInfo

        // Dismiss không có nghĩa user muốn mở entity.
        guard actionId != UNNotificationDismissActionIdentifier,
              let eventId = userInfo["eventId"] as? String,
              let tenantId = userInfo["tenantId"] as? String else {
            completionHandler()
            return
        }

        Task { @MainActor in
            PendingNotificationInbox.shared.receiveTap(
                eventId: eventId,
                tenantId: tenantId,
                actionId: actionId
            )
        }
        completionHandler()
    }
}

@main
struct WarehouseApp: App {
    @UIApplicationDelegateAdaptor(AppNotificationDelegate.self)
    private var appDelegate

    var body: some Scene {
        WindowGroup {
            RootView()  // Root consumes pending routes after session ready.
        }
    }
}
```

**Cần bổ sung trong dự án thật:** `PendingNotificationInbox` và `RootView` là các lớp của ứng dụng chưa được định nghĩa ở snippet. `receiveTap` phải **lưu intent bền/đủ tuổi thọ để đi qua cold-start**, dedupe action, không điều hướng trực tiếp trước khi login/navigation sẵn sàng. Khi dùng Swift strict concurrency mới, kiểm actor isolation/callback threading theo SDK; nếu có API bất đồng bộ trong response handler, vẫn phải gọi `completionHandler` trong giới hạn callback và tránh gọi hai lần. Đoạn này chọn **báo hoàn thành tiếp nhận tap sớm**, không coi việc đã route UI là điều kiện để gọi completion.

### 10.4. willPresent chỉ quyết định presentation, không là business ACK

`willPresent` cho phép app foreground chọn các option như `.banner`, `.list`, `.sound`, `.badge` theo quyền/SDK. Callback này **không phải** bằng chứng user đã đọc nội dung. Nếu product policy không muốn hiển thị system notification khi đang xem đúng order, có thể trả `[]` và cập nhật in-app UI theo repository.

Không tự âm thầm đánh dấu `readAt` chỉ vì delegate foreground nhận payload, vì user có thể đang xem một màn hình khác hoặc Focus/notification summary không hiển thị. Hãy định nghĩa business read event riêng.

### 10.5. Remote notification authorization không thay APNs setup

Một app cần:

- Push Notifications capability và entitlements/provisioning đúng môi trường.
- APNs registration và xử lý device token/FCM token nếu dùng Firebase.
- Server push credentials key/certificate, topic/bundle ID và sandbox/production routing phù hợp.
- Đúng header/payload cho alert so với background push.
- User permission/Focus/category settings cho presentation.

Một app nhận được APNs token nhưng không hiện notification **chưa đủ** để kết luận backend sai; kiểm entitlement, environment, permission, Focus, payload, expiration và app state riêng.

## 11. iOS: nhấn thông báo và khôi phục cold-start navigation

### 11.1. didReceive response là đường user interaction

Một notification có thể có:

- **Default tap** (user chạm phần nội dung notification).
- **Custom action identifier** được định nghĩa bởi `UNNotificationCategory`.
- **Dismiss action** nếu category options cho phép và hệ thống chuyển callback.

`response.notification.request.content.userInfo` mang payload hints, không phải dữ liệu order đáng tin. Route phải đi qua session/tenant gate và repository fetch. Không tự xác nhận đơn chỉ vì `UNNotificationDefaultActionIdentifier`.

### 11.2. Cold start có nhiều bước không đồng bộ

```mermaid
flowchart TD
    A["User tap APNs alert"] --> B["OS launches app/process/scene"]
    B --> C["UNUserNotificationCenterDelegate.didReceive"]
    C --> D["Record eventId/actionId as pending route"]
    B --> E["Root app initializes storage/session/navigation"]
    D --> F{"Auth and scene ready?"}
    E --> F
    F -->|Chưa| G["Show safe startup/login; preserve pending route TTL"]
    G --> F
    F -->|Có| H["Fetch canonical notification/entity"]
    H --> I{"Tenant/permission/entity valid?"}
    I -->|Có| J["Navigate once to order detail"]
    I -->|Không| K["Safe inbox, expired or no-access message"]
```

Đừng giả callback `didReceive` luôn đến **sau** khi một `NavigationStack` đã gắn vào root scene. Thứ tự initial launch, scene setup, authentication restoration và notification response có thể xen kẽ; dùng một **pending route coordinator** làm điểm nối.

### 11.3. SwiftUI: ý tưởng pending-route coordinator

Một lớp state có thể giữ **mã sự kiện và action**, không giữ cả object `UNNotificationResponse` nếu app có thể recreate scene:

```swift
import Foundation
import Combine

struct NotificationTapHint: Equatable, Codable {
    let eventId: String
    let tenantId: String
    let actionId: String
    let receivedAt: Date
}

@MainActor
final class PendingNotificationInbox: ObservableObject {
    static let shared = PendingNotificationInbox()

    @Published private(set) var latestTap:
        NotificationTapHint?

    func receiveTap(
        eventId: String,
        tenantId: String,
        actionId: String
    ) {
        guard !eventId.isEmpty, !tenantId.isEmpty else { return }
        latestTap = NotificationTapHint(
            eventId: eventId,
            tenantId: tenantId,
            actionId: actionId,
            receivedAt: Date()
        )
        // Production: persist short-lived pending intent or
        // coordinate a durable inbox for cold-start/login.
    }
}
```

**Chỉ là coordinator skeleton:** `@Published` state trong RAM **không tự sống qua process death**. Với yêu cầu resume qua login/restart, lưu pending route tối thiểu trong app-owned storage/DB kèm TTL và consumption state, không lưu token/PII. RootView quan sát khi **session và scene navigator sẵn sàng**, fetch order qua backend rồi clear route sau khi xử lý; không clear quá sớm khiến người dùng login xong mất mục tiêu.

### 11.4. Scene lifecycle và nhiều cửa sổ

Khi ứng dụng hỗ trợ nhiều scene (iPadOS, multi-window), callback notification thuộc app có thể xuất hiện gần thời điểm một scene được tạo/active. Với UIKit scene lifecycle, `UIScene.ConnectionOptions` có thể chứa notification response liên quan việc kết nối scene, cần được đối chiếu với delegate route để **không xử lý trùng**. Với SwiftUI WindowGroup, giữ routing state có ownership rõ rồi chọn đúng scene hoặc mở một scene phù hợp theo policy.

Không dùng global `UIApplication.shared.windows.first` để tìm tùy tiện một window rồi push controller; thứ tự windows/scenes có thể khác. Đừng biến nhận notification thành một cuộc “đua” giữa `didFinishLaunching`, `scene(_:willConnectTo:options:)` và `didReceive`.

### 11.5. Notification categories và action identifiers

Ví dụ đăng ký category “Mở đơn” và “Đánh dấu đã xem”:

```swift
import UserNotifications

func registerOrderCategory() {
    let open = UNNotificationAction(
        identifier: "OPEN_ORDER",
        title: "Mở đơn",
        options: [.foreground]
    )
    let markRead = UNNotificationAction(
        identifier: "MARK_READ",
        title: "Đánh dấu đã xem",
        options: []
    )
    let category = UNNotificationCategory(
        identifier: "ORDER_UPDATE",
        actions: [open, markRead],
        intentIdentifiers: [],
        options: []
    )
    UNUserNotificationCenter.current()
        .setNotificationCategories([category])
}
```

Server phải gửi `aps.category="ORDER_UPDATE"` (nếu đây là category đã đăng ký) để user thấy actions tương ứng theo OS. `MARK_READ` cần repository/outbox/permission và idempotency; không làm thay đổi đơn hàng chỉ dựa vào actionId có thể được giao lại. Nếu action có quyền hoặc hậu quả đáng kể, chọn `.foreground` để app đưa user vào flow kiểm tra hơn là cố thực hiện lệnh không xác thực trong nền.

### 11.6. App badge, sound và trạng thái đã đọc

Badge count trong payload hoặc do app cập nhật có thể **lệch** với inbox vì thông báo bị nhóm, bị chặn, thiết bị offline hoặc tài khoản đã đổi. Tránh dùng “số notification được OS đưa ra màn hình” làm nguồn sự thật của số đơn chưa xử lý. Khi app foreground hoặc sau login, fetch count từ backend/repository và đồng bộ badge theo khả năng/permission. Sound và banner phụ thuộc user settings, Focus, Scheduled Summary và chính sách hệ điều hành, không phải “luôn kêu ngay”.

## 12. iOS silent/background push: một cơ hội cập nhật, không phải job bảo đảm

### 12.1. Payload background push có cấu hình riêng

APNs background update thường dùng custom payload với:

```json
{
  "aps": {
    "content-available": 1
  },
  "eventId": "EVT-2048-5",
  "tenantId": "WAREHOUSE-A",
  "type": "ORDER_CHANGED"
}
```

Với APNs trực tiếp, backend cần thiết lập **`apns-push-type: background`**, **`apns-priority: 5`**, và `apns-topic` phù hợp, cùng capability **Remote notifications** trong Background Modes khi app xử lý background updates. Background push không nên mang alert/sound/badge để giả làm alert ưu tiên cao; các loại push có contract/header khác.

Nếu dùng FCM HTTP v1 cho iOS, định dạng Apple nằm trong `apns` headers/payload và dữ liệu FCM tương ứng; không copy nguyên cấu trúc FCM Android sang APNs. Mục tiêu ở đây là hiểu **behavior**, không cố xây một HTTP push provider đầy đủ từ vài dòng JSON.

### 12.2. Callback background có thể được cấp thời gian ngắn

Khi iOS quyết định giao một background update, ứng dụng có thể nhận:

`application(_:didReceiveRemoteNotification:fetchCompletionHandler:)`

và có thời gian xử lý có giới hạn. Nhưng iOS có thể **throttle/coalesce** background updates, trì hoãn hoặc không khởi chạy app tùy điều kiện (pin, Background App Refresh, app state, user force-quit, quota). Không dùng silent push để chạy task đúng mỗi phút hoặc xem nó là một hàng đợi 100% reliable.

### 12.3. Swift: đường callback đơn giản, xử lý ngắn

```swift
import UIKit

extension AppNotificationDelegate {
    func application(
        _ application: UIApplication,
        didReceiveRemoteNotification userInfo:
            [AnyHashable: Any],
        fetchCompletionHandler completionHandler:
            @escaping (UIBackgroundFetchResult) -> Void
    ) {
        guard let eventId = userInfo["eventId"] as? String,
              let tenantId = userInfo["tenantId"] as? String
        else {
            completionHandler(.noData)
            return
        }

        // Production: hand to a short bounded coordinator.
        // No long blocking network on main; report completion
        // in time and preserve durable state if more work remains.
        BackgroundNotificationBridge.shared.processHint(
            eventId: eventId,
            tenantId: tenantId,
            completion: completionHandler
        )
    }
}
```

`BackgroundNotificationBridge` là abstraction chưa định nghĩa, có trách nhiệm **gọi completion handler đúng một lần và kịp thời** (ví dụ `.newData`, `.noData`, `.failed`), cân nhắc cancellation/expiration và chỉ làm việc trong execution window. Không đợi một upload dài hàng giờ trong callback; nếu cần công việc bền thì ghi state/outbox và dùng **BGTaskScheduler/background URLSession** theo cơ chế được hệ điều hành cho phép.

### 12.4. Silent push không nhất thiết nhận được khi app bị force-quit

Người dùng swipe force-quit app trên iOS có thể ngăn app được tự động relaunch để chạy các background updates; alert push vẫn có thể được hệ thống xử lý theo quyền/chính sách. Không xây một tính năng:

```text
Every 60 seconds:
  silent push -> wake app -> exact location sync
```

để thay thế cơ chế định vị nền đúng policy hoặc cron server-side. **Ngay cả khi test chạy nhiều lần trên thiết bị ở một điều kiện**, behavior đó không phải SLA được OS cam kết.

### 12.5. Foreground, notification service extension, background task là ba thứ khác nhau

| Cơ chế iOS | Dùng cho | Không dùng cho |
| --- | --- | --- |
| `willPresent` | App đang foreground và cần quyết định cách hiển thị notification. | Bảo đảm background wakeup. |
| `UNNotificationServiceExtension` | Biến đổi nội dung **alert notification** theo extension budget/entitlement, ví dụ tải attachment nhỏ/giải mã nội dung theo thiết kế. | Chạy nghiệp vụ nền vô hạn, tự thay thế outbox sync. |
| `UNNotificationContentExtension` | Cung cấp UI nội dung mở rộng cho notification category. | Thay thế toàn bộ ứng dụng điều hướng/auth. |
| `BGTaskScheduler` | Cơ hội xử lý trì hoãn khi OS cho phép. | Hẹn giờ chính xác hoặc lách force-quit. |
| Background `URLSession` | Chuyển tệp từ file bền theo các quy tắc URLSession. | Tự chứng minh server effect exactly-once. |

Notification service extension có giới hạn tài nguyên/thời gian và không luôn được chạy; nếu extension không kịp hoàn thành, hệ thống có thể hiển thị nội dung gốc. Với nội dung mã hóa/nhạy cảm, thiết kế fallback không lộ dữ liệu và kiểm quyền phù hợp, không kỳ vọng extension giải quyết mọi push trong background.

## 13. Thiết kế payload: alert, data, TTL, collapse và tính thứ tự

### 13.1. Phân tách envelope và thông tin nghiệp vụ

Một thông điệp nên có hai lớp:

1. **Presentation envelope:** title/body, channel/category, sound, badge, priority, TTL, collapse/grouping metadata; được provider/OS hiểu theo nền tảng.
2. **Routing hint:** event ID, tenant ID, entity type/ID, revision, action/type; chỉ đủ để app truy xuất dữ liệu canonical và quyết định navigation.

Không đặt **toàn bộ đơn hàng** (giá tiền, tên khách, địa chỉ, số điện thoại, GPS, chữ ký) vào notification body hoặc custom fields khi không cần. Lock screen notification có thể hiển thị cho người không phải chủ tài khoản đang cầm máy; metadata push có thể đi qua nhiều hệ thống logs và hỗ trợ debugging. Dùng nội dung khái quát **“Có đơn hàng cần xử lý”** khi privacy policy đòi hỏi.

### 13.2. APNs alert payload minh họa

```json
{
  "aps": {
    "alert": {
      "title": "Có đơn cần xác nhận",
      "body": "Nhấn để xem chi tiết trong ứng dụng"
    },
    "sound": "default",
    "category": "ORDER_UPDATE",
    "thread-id": "orders"
  },
  "eventId": "EVT-2048-5",
  "type": "ORDER_REQUIRES_CONFIRMATION",
  "tenantId": "WAREHOUSE-A",
  "entityId": "DH-2048",
  "revision": "5"
}
```

Với APNs alert, server phải cấu hình header **`apns-push-type: alert`** và topic/môi trường/priority phù hợp; không lấy payload background `content-available=1` làm mẫu thay thế. Payload size có giới hạn do APNs/provider áp dụng, nên **đừng nhúng hàng trăm dòng JSON** vào push. Các field tùy chỉnh chỉ là hints, không chứng minh user/tenant authorization.

### 13.3. TTL: sự kiện cũ có còn hữu ích?

| Loại thông báo | Hành vi TTL nên cân nhắc | Khi user nhấn trễ |
| --- | --- | --- |
| Đơn mới chưa xác nhận | TTL theo nhu cầu nghiệp vụ; tránh đẩy notification hết hiệu lực. | Fetch order mới nhất; nếu đã hủy/chuyển ca, hiển thị trạng thái hiện tại. |
| Tin nhắn thông thường | TTL hợp lý để user còn thấy lịch sử. | Mở conversation/message nếu còn quyền. |
| OTP/one-time action | TTL ngắn, backend enforce expiry. | Không dùng OTP cũ vì notification còn nằm trên lock screen. |
| Cập nhật catalog không cần hiển thị | Có thể collapse/coalesce tín hiệu refresh. | Fetch delta khi app hoạt động, không xử lý từng push đã qua. |
| Cảnh báo bảo mật quan trọng | Retention/audit riêng; priority hợp lệ. | Xác minh trạng thái server, không tin nội dung stale. |

TTL của FCM/APNs mô tả **khả năng giữ/phát một thông điệp trước khi giao**, không đồng nghĩa một notification đã hiển thị sẽ tự biến mất khỏi notification center đúng TTL theo cùng một quy tắc trên mọi OS. Khi user nhấn notification cũ, **ứng dụng luôn fetch lại dữ liệu và kiểm quyền**.

### 13.4. Collapse và thread/group khác nhau

- **Collapse key/identifier:** provider có thể thay thế những thông điệp chưa giao bằng một bản mới hơn theo nhóm phù hợp; cần xem semantics của FCM/APNs.
- **Android group/channel/tag:** tổ chức notifications trong shade, có thể gom thông báo theo chủ đề.
- **iOS thread-id:** nhóm notification liên quan trong giao diện; không là idempotency key.
- **Event ID:** định danh sự kiện để dedupe/analytics/route.
- **Entity ID:** định danh đối tượng nghiệp vụ, nhiều events có thể cùng một entity.

**Không dùng cùng một collapse ID cho các đơn độc lập** nếu làm vậy sẽ mất cơ hội user thấy thông tin quan trọng; phù hợp hơn là collapse các tín hiệu refresh về **cùng một tập dữ liệu** khi chỉ trạng thái mới nhất quan trọng.

### 13.5. Đến trùng và sai thứ tự

Ví dụ server tạo:

```text
EVT-2048-5: order DH-2048 revision 5, "Needs confirmation"
EVT-2048-6: order DH-2048 revision 6, "Confirmed"

Device arrival:
  second arrives first -> revision 6 cached
  first arrives later  -> revision 5 notification/hint
```

Ứng dụng **không** nên hạ trạng thái đơn từ revision 6 về revision 5 bằng payload cũ. Thiết kế:

1. So sánh revision/event ID theo hợp đồng nếu có monotonic revision.
2. Nếu event mới hơn, fetch canonical entity hoặc delta từ server.
3. Nếu event cũ, có thể bỏ sync không cần thiết nhưng vẫn xử lý tap bằng cách fetch trạng thái hiện tại.
4. Hiển thị nội dung **đúng thời điểm**; không nhắc user xác nhận đơn đã hoàn tất.
5. Khi nhiều events trùng một order, xác định notification ID/grouping update policy rõ.

Không giả timestamp trên thiết bị là **thứ tự nghiệp vụ đáng tin**. Revision/cursor do server quản có thể đáng tin hơn; nếu không có, fetch canonical state là lựa chọn an toàn.

### 13.6. Idempotent event processing khác idempotent business action

- **Event hint dedupe:** không fetch lại cùng `eventId` năm lần vô ích.
- **Tap dedupe:** không navigate lặp vì cùng interaction callback được phát lại.
- **Business action idempotency:** nếu action “Đánh dấu đã đọc” hay “Xác nhận đơn” tạo remote side effect, phải có **operation ID/idempotency phía backend** độc lập với delivery count.

Không lấy `FCM messageId` hoặc APNs provider identifier làm khóa duy nhất cho mọi nghiệp vụ; chúng có semantics khác nhau và có thể thay theo từng lần gửi/định tuyến. Dùng **eventId do hệ thống nghiệp vụ tạo** theo contract.

## 14. Router thống nhất: notification tap, deep link và auth gate

### 14.1. Một hệ thống route tiếp nhận nhiều nguồn

Ngoài notification tap, app còn có:

- App Links/Universal Links từ email/web.
- Internal navigation từ danh sách đơn.
- Shortcut/widget.
- Notification action button.
- Restore saved screen state sau process death.

Nếu mỗi nguồn gọi thẳng `navController.navigate`/`NavigationStack.path.append`, có thể xảy ra race và điều hướng lặp. Nên có một **route intent** chung với chính sách validate/auth/resolve:

```text
RouteIntent {
  source: NOTIFICATION_TAP | UNIVERSAL_LINK | IN_APP | SHORTCUT
  eventId?: opaque
  entityType: "order"
  entityId: "DH-2048"
  requestedTenantId: "WAREHOUSE-A"
  actionId: "OPEN_ORDER"
  receivedAt: timestamp for TTL/UX
  intentNonce: unique local identity
}

Coordinator:
  accept and dedupe route intent
  wait until storage + auth + navigator ready
  ensure account scope matches or prompt safe selection
  fetch canonical entity and authorization
  navigate once
  mark intent consumed / expire according to policy
```

Nếu pending route được lưu bền, **không lưu vô hạn** danh sách ID nhạy cảm; giới hạn TTL, mã hóa/bảo vệ phù hợp, clear khi logout/account removal theo policy và không điều hướng sang tenant đã hết quyền.

### 14.2. Quy tắc chọn route khi app chưa đăng nhập

| Tình huống | Hành vi an toàn |
| --- | --- |
| A đã đăng nhập, push thuộc A, entity còn quyền. | Fetch current order rồi mở detail. |
| Chưa đăng nhập, push thuộc A. | Hiện login; sau login A mới xử lý pending route còn hạn. |
| User đang đăng nhập B, push thuộc A. | Không tự hiển thị dữ liệu A; hỏi chuyển tài khoản hoặc mở inbox an toàn. |
| A đăng nhập nhưng đã mất quyền đơn. | Trả no-access/expired, không render dữ liệu cũ từ payload. |
| Order đã bị xóa/chuyển trạng thái. | Mở inbox/đơn ở trạng thái mới hoặc thông báo không còn khả dụng. |
| Push tap lặp vì Activity/scene recreate. | Dedupe cùng interaction, chỉ điều hướng một lần. |
| Hai taps khác order trong cold start. | Định nghĩa latest-wins hoặc hàng đợi, có thể cho user tìm lại ở inbox. |

### 14.3. Pending route không phải quyền truy cập dữ liệu

Một người có thể craft `Intent`/deep link, hoặc payload được sửa đổi ở nơi không được bảo vệ. **Dữ liệu từ notification chỉ là input không đáng tin**. Server endpoint đọc order phải yêu cầu auth, kiểm quyền tenant/record, audit theo policy; UI không được lấy một `tenantId` gửi trong URL và giả user đã được cấp quyền.

Nếu app có offline cache cho A và hiện B đang đăng nhập, cần **tách partition dữ liệu local**, tránh một route A làm Compose/SwiftUI render dữ liệu cache A dù server request mới bị 403. Logout phải khóa hoặc ẩn dữ liệu account A theo policy.

### 14.4. Dedupe: không nên chỉ theo entityId

Nếu cùng order DH-2048 có hai events **“đã giao”** và **“bị hoàn trả”**, đều dùng entity ID giống nhau nhưng là hai sự kiện khác. Dedupe theo:

```text
notification event dedupe:
  (tenantId, eventId)

tap/action dedupe:
  (tenantId, eventId, actionId, local interaction nonce)

business action idempotency:
  (tenantId, operationId, immutable payload fingerprint)
```

Không coi `entityId` đủ để bỏ mọi thông báo tiếp theo. Đồng thời, một event được push qua FCM, WebSocket và refresh đều phải **không tạo ba bản ghi thông báo** trong inbox cùng server event ID.

### 14.5. Đường fallback rất quan trọng

Khi auth expired, entity 404/403 hoặc notification schema version không hỗ trợ, UX có thể:

1. Mở Notification Inbox, không mở detail sai.
2. Hiện thông điệp ngắn: **“Nội dung không còn khả dụng hoặc bạn không có quyền truy cập.”**
3. Cho user chọn account hợp lệ hoặc refresh, không để màn hình trắng/crash.
4. Ghi diagnostic không lộ order details/token.
5. Không tự điều hướng vòng lặp giữa Login → Main → Login.

## 15. Foreground UX: đưa dữ liệu đến người dùng mà không làm phiền trùng

### 15.1. Quyết định theo màn hình và mức khẩn cấp

| User context | Event | Presentation đề xuất |
| --- | --- | --- |
| Đang xem đúng đơn DH-2048. | Revision mới của chính đơn. | Refresh nội dung + inline status; tránh system banner lặp. |
| Đang ở danh sách đơn, có đơn mới. | Một order khác được giao. | In-app banner hoặc badge + danh sách cập nhật. |
| Đang nhập form dài/chụp ảnh. | Event không khẩn cấp. | Badge/inbox, không giật focus hoặc đóng form. |
| Đang xử lý sự cố an toàn cần chú ý. | Alert có nghiệp vụ quan trọng. | Theo channel/category/permission, có action và accessibility rõ. |
| App background. | Visible alert hợp lệ. | Để OS quyết định banner/list theo quyền; app xử lý tap khi user yêu cầu. |
| User đã tắt alerts. | Event vẫn tồn tại backend. | In-app inbox và sync khi user vào app; không tạo kênh mới để vượt cài đặt. |

Từ phía app, không biết chắc user “đã nhìn thấy” notification chỉ vì app gọi `notify` hoặc APNs được chấp nhận. Với foreground, **system banner + in-app banner + modal** là phản mẫu cần UX review.

### 15.2. Một bảng quyết định đơn giản

```text
if currentScreen == targetOrderDetail:
    update repository/state only
else if appForeground and event.isImportant:
    show one accessible in-app banner
else if appForeground:
    update inbox/badge
else:
    OS handles allowed remote visible notification
    (or app explicitly posts a local notification where appropriate)
```

Đoạn trên là policy minh họa. Không có cách chung biết **app foreground** bằng một boolean không đồng bộ trên mọi process/scene; Android dùng process/activity lifecycle phù hợp, iOS dùng scene/app activation state. **Do not** lưu một biến `isAppForeground` cập nhật từ một Activity duy nhất nếu app có multi-window hoặc các lifecycle callbacks cạnh tranh.

### 15.3. Accessibility và thao tác

- In-app banner có accessibility label, action rõ và không tự biến mất quá nhanh khiến người dùng screen reader không kịp đọc.
- Không tự chuyển focus khỏi biểu mẫu đang nhập khi event không khẩn cấp.
- Badge không phải cách duy nhất truyền tải thông tin; có text/trạng thái trong inbox.
- Haptic/sound không thay nội dung text; tôn trọng giảm chuyển động và chính sách OS.
- Notification actions có nhãn dễ hiểu, không tạo một nút “Xác nhận” mà user không biết hậu quả.

### 15.4. Grouping và chống notification flood

Nếu 50 đơn được giao trong 2 phút:

- Có thể hiển thị một notification nhóm **“Có 50 đơn mới”** và mở inbox thay vì spam 50 alerts.
- Dữ liệu thật vẫn là 50 server events/records, không “mất” nghiệp vụ vì collapse UI.
- Áp rate limit ở backend push gateway theo policy.
- Với Android, dùng group key/summary hoặc update notification ID theo event/thread hợp lý.
- Với iOS, dùng `thread-id` và các tính năng presentation được hệ điều hành hỗ trợ; không giả group luôn trông giống nhau trên mọi phiên bản.

Không dùng collapse/group để “giấu” đơn bắt buộc xử lý riêng mà user không thể truy cập lại trong app.

## 16. Token, môi trường và lifecycle đăng ký push

### 16.1. FCM/APNs token là địa chỉ giao tin, không là account identity

Token có thể đổi khi app được cài lại, khôi phục, SDK refresh hoặc môi trường thay đổi. **Không giả token tồn tại vĩnh viễn**, và không dùng token làm khóa chính user. Thiết kế backend mapping:

```text
Installation:
  installationId: random app-instance identifier
  platform: ANDROID | IOS
  environment: DEBUG | STAGING | PRODUCTION
  provider: FCM | APNS (contract)
  pushToken: sensitive delivery address
  tokenUpdatedAtUtc: timestamp
  appVersion, OSVersion: optional technical metadata

AuthorizedSubscriptions:
  installationId -> accountId/tenantIds (scoped)
  permission/user-preference state where applicable
  lastAuthenticatedAt, lastRefreshAt
```

Không liên kết một push token mãi mãi với tài khoản A nếu user đã logout và B login. Server phải cập nhật subscriptions/scope có auth; thiết bị có thể dùng một token cho nhiều account theo thiết kế và cần tránh gửi nhầm nội dung cho account đã logout.

### 16.2. Android token callback

`FirebaseMessagingService.onNewToken` có thể được gọi khi FCM tạo/đổi token. App cũng có thể chủ động lấy token qua API Firebase Messaging khi cần bootstrap, và gửi **token + installation/account scope** lên backend sau auth. Nếu lúc callback user chưa login, lưu token bằng phương án bảo vệ phù hợp và đồng bộ đăng ký **khi login hợp lệ**, không tạo subscription cho account tùy tiện.

### 16.3. iOS APNs token callback

Sau `registerForRemoteNotifications()`, iOS có thể gọi:

```swift
import UIKit

extension AppNotificationDelegate {
    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken
            deviceToken: Data
    ) {
        // Hand token to installation registration service.
        // If Firebase Messaging is used, follow FCM/APNs
        // token mapping instructions for that SDK configuration.
    }

    func application(
        _ application: UIApplication,
        didFailToRegisterForRemoteNotificationsWithError
            error: Error
    ) {
        // Record redacted diagnostics and retry policy.
        // Do not block access to app inbox.
    }
}
```

APNs token từ Apple và FCM registration token từ Firebase **không phải cùng chuỗi**, nếu dùng cả hai phải map theo hướng dẫn Firebase SDK. Debug/sandbox và production topics/credentials cũng khác nhau; server không gửi token môi trường này bằng endpoint/credentials môi trường khác rồi kỳ vọng delivery.

### 16.4. Logout, account switch và token revoke

Quy trình minh họa:

1. User A logout; app thông báo backend **gỡ subscription A khỏi installation** theo một request có auth và chính sách offline phù hợp.
2. App khóa dữ liệu cache A và pending route thuộc A.
3. User B login; backend xác thực B rồi tạo subscriptions B theo các tenant B được xem.
4. Nếu token đã đổi, cập nhật registration; không gửi push chứa dữ liệu A sau khi đăng xuất.
5. Nếu request deregister thất bại do offline, không thể hứa server ngay lập tức ngừng gửi. **Tối thiểu push presentation không lộ nội dung nhạy cảm**, và lúc tap luôn kiểm auth.

**Không dựa hoàn toàn vào logout để “xóa sạch những notification A đang nằm trên màn hình khóa”.** Với dữ liệu nhạy cảm, nên dùng text generic ngay từ đầu, clear app-owned notifications khi thích hợp, và backend subscription design hỗ trợ account switch.

### 16.5. Token invalid và delivery feedback

Backend nên xử lý provider responses về invalid/unregistered token, rate limits, transient errors theo đúng tài liệu FCM/APNs; không retry vĩnh viễn một token đã invalid. Không suy ra user **đã uninstall** chỉ từ một tín hiệu riêng lẻ mà bỏ qua các nguyên nhân khác và semantics provider. Với subscription theo tenant, cần cleanup mapping để tránh gửi nhầm dữ liệu sau khi quyền bị thu hồi.

## 17. Bảo mật: thông báo hiển thị trên lock screen và route không đáng tin

### 17.1. Threat model tối thiểu

Kẻ có thể nhìn thấy màn hình khóa hoặc có quyền đọc logs không nhất thiết là người đang đăng nhập ứng dụng. Một push có thể đi qua:

- Backend push gateway/logging.
- FCM/APNs delivery infrastructure.
- OS notification center, lock screen, notification history theo nền tảng.
- Device backup/diagnostic logs nếu ứng dụng cố ghi payload.
- Deep link/Intent được phân phối tới Activity, custom action receiver.

Không đặt **access token, password, OTP secret lâu dài, địa chỉ chính xác, số điện thoại khách, ảnh chứng cứ, thông tin sức khỏe** trực tiếp vào title/body/custom fields trừ khi sản phẩm có thiết kế đồng ý/bảo vệ phù hợp. **Push payload không phải một kênh bí mật được tự động ẩn khỏi lock screen.**

### 17.2. Generic content có lúc là lựa chọn an toàn hơn

Thay vì:

```text
"Anh Nguyễn Văn A ở 12 Example Street đã nợ 4.500.000 đồng."
```

đối với app vận hành có thể dùng:

```text
"Có cập nhật mới cần bạn kiểm tra."
```

Đến khi user unlock/login, app fetch và render chi tiết qua API kiểm quyền. Nếu sản phẩm yêu cầu rich notification, cần đánh giá riêng lock-screen visibility, notification previews, data classification, encryption và hiệu năng service extension trên iOS.

### 17.3. Intent/deep link injection và action spoofing

- Android `PendingIntent.FLAG_IMMUTABLE` cho PendingIntent không cần mutable.
- Dùng **explicit component** nếu route về Activity nội bộ; exported intent filters chỉ công khai đường được phép.
- Không tin extras hay URI parameters mà bỏ API authorization.
- iOS `userInfo` và action ID là input hint; mỗi thao tác nhạy cảm vẫn cần current auth/session/ownership.
- Nếu có notification reply/actions cập nhật server, dùng operation IDs và idempotency để tránh double-submit.
- Không thực hiện thao tác xóa/duyệt chỉ vì một payload chứa `action="confirm"`.

### 17.4. Quyền notifications khác quyền truy cập dữ liệu

`POST_NOTIFICATIONS` trên Android và alert authorization trên iOS điều khiển **khả năng trình bày**, không cấp quyền xem tenant A hoặc mở camera/location. Ngược lại, người dùng từ chối notifications **không làm mất quyền truy cập đơn trong app** nếu đã có quyền nghiệp vụ.

### 17.5. Remote alert có thể bị đọc khi app đã logout

Giả sử server gửi notification cho A, sau đó A logout, B login, rồi một alert A được OS hiển thị. App **không kiểm soát tuyệt đối** một thông báo đã nằm trong OS queue/tray, nhất là khi offline. Bảo vệ cần nhiều tầng:

1. Gửi nội dung generic nếu dữ liệu nhạy cảm.
2. Subscription mapping đúng; giảm thông báo A mới sau logout.
3. App clear notifications đã phát hành khi thích hợp và có thể kiểm soát.
4. Tap A khi B active bị auth gate chặn, không render cache A.
5. Có TTL/revision để event cũ không tự thực hiện hành động.

### 17.6. Không để push trở thành remote code execution

Một custom field `route="order_detail"` chỉ nên được so với **allowlist route types**, không đưa nguyên text thành class name/URL tùy ý hay chạy JS/eval. Nếu payload có URL:

- Chỉ chấp nhận scheme/host allowlist.
- Chặn `file://`, `javascript:` và tùy ý mở external intent khi chưa kiểm.
- Không chuyển token/tenant context vào URL third-party.
- Kiểm redirect và authentication khi dùng in-app web content.

## 18. Tính bền, analytics và quan sát thực tế

### 18.1. Push không là hàng đợi nghiệp vụ bảo đảm

Nếu backend cần “mọi yêu cầu giao nhận cuối cùng đều được nhân viên thấy”, phải có **server-side notification inbox/event log** và client query theo cursor hoặc revision. Push chỉ là cơ hội nhắc user/sync nhanh hơn:

```mermaid
flowchart TD
    A["Backend changes order state"] --> B["Persist event + canonical order"]
    B --> C["Attempt push delivery"]
    C --> D["May be delayed/dropped/hidden"]
    B --> E["GET notifications since cursor / delta API"]
    E --> F["Local cache/inbox + revision merge"]
    D --> G["Optional quick refresh hint"]
    G --> E
    F --> H["UI/notification read state"]
```

Nếu FCM/APNs không giao push, app vẫn fetch khi **foreground/onResume/pull-to-refresh/periodic opportunity** tùy sản phẩm. Không hứa mọi app được OS đánh thức lúc sự kiện xảy ra; backend cần theo dõi SLA quan trọng bằng cơ chế server-side/out-of-band nếu có.

### 18.2. Cursor đồng bộ và khoảng trống sự kiện

Ví dụ app cache tới cursor 120, server có events 121–128 nhưng push chỉ đến event 128. Khi user mở app, gọi API **fetch delta since cursor=120** để lấy đủ events/đơn. Đừng chỉ fetch **event 128** rồi giả 121–127 đã được xử lý. Cursor/ACK của server phải có semantics rõ về thứ tự và khả năng tombstone/delete.

Nếu events có dependency hoặc user chuyển tenant, cursor cần được quản **theo tenant/account scope**. Không dùng cùng cursor toàn app để bỏ sót dữ liệu của B khi A đã đồng bộ trước.

### 18.3. Token telemetry khác delivery/read analytics

| Chỉ số | Ý nghĩa | Không được diễn giải là |
| --- | --- | --- |
| Token registration succeeded. | Backend có một địa chỉ giao push tại thời điểm đó. | User đã cấp quyền alert hoặc app đang mở. |
| Provider accepted send request. | FCM/APNs chấp nhận yêu cầu theo API. | Notification đã được user nhìn thấy. |
| FCM/APNs error/invalid token. | Có vấn đề delivery/registration cụ thể. | Chắc chắn user đã gỡ app. |
| `onMessageReceived`/`willPresent` callback logged. | App có cơ hội xử lý event ở một state. | User đã đọc/đã bấm. |
| Notification tap/action event. | User có interaction được app ghi nhận. | Business order đã được xác nhận hợp lệ. |
| Repository fetch 200 and route shown. | User có thể nhìn detail nếu UI thực sự render. | Đã xử lý nghiệp vụ cần explicit confirm. |
| Server business ACK. | Tác vụ nghiệp vụ đã được commit theo hợp đồng. | Push được delivered đến mọi thiết bị. |

Không thu thông tin cá nhân vào push metrics khi không cần. Một `eventId` có thể liên kết hành vi người dùng, nên áp chính sách truy cập/retention và chỉ log kỹ thuật đã giảm thiểu dữ liệu.

### 18.4. Logging đủ để chẩn đoán, không đủ để lộ payload

Ví dụ an toàn hơn:

```text
notificationTrace:
  platform=ANDROID
  appState=BACKGROUND
  eventType=ORDER_REQUIRES_CONFIRMATION
  eventIdHash=opaque/correlation
  channel=orders
  permissionAllowed=false
  handler=OS_PRESENTATION_PATH
  tapReceived=true
  authGateResult=TENANT_MISMATCH
  navigationResult=FALLBACK_INBOX
```

Không log raw `token`, tên/địa chỉ khách, OTP, payload đầy đủ, URL có credentials hoặc toàn bộ notification `userInfo` không được review. Cũng không ghi “Delivered: true” chỉ từ provider response; đặt nhãn đúng tầng đo.

### 18.5. Phục hồi khi callback không đến

Khi app foreground sau một khoảng dài:

1. Kiểm auth/scope hiện hành và refresh token registration nếu cần.
2. Query backend delta/inbox theo cursor đã persist.
3. Hợp nhất dữ liệu với DB cache theo revision, không ghi đè bản mới bằng event cũ.
4. Cập nhật unread count/badge/in-app cards theo server truth.
5. Xử lý pending route hợp lệ nếu user đã tap và chờ login.
6. Không tự phát lại 100 banner cũ; chọn UX tóm tắt.
7. Không dùng app launch như tín hiệu user xác nhận tất cả events.

Đường khôi phục này có giá trị cả khi user **không cấp quyền notifications**, OS chặn push, mạng mất, token stale hoặc thiết bị bị force-stop/force-quit.

## 19. Kiểm thử: trạng thái ứng dụng × loại push × tương tác người dùng

### 19.1. Tách ba tầng kiểm thử

| Tầng | Nội dung kiểm | Giới hạn |
| --- | --- | --- |
| **Unit/domain** | Parse/validate payload, revision merge, event/tap dedupe, TTL/route policy, auth gate và fallback. | Không chứng minh OS sẽ deliver push thật. |
| **Integration** | FirebaseMessagingService, Activity intent, PendingIntent identity, UNUserNotificationCenterDelegate, scene readiness, backend fake. | Simulator/emulator có thể khác thiết bị thật về delivery/background policy. |
| **Device/end-to-end** | Notification permission/channel/Focus, lock screen, force-stop/force-quit, Doze, APNs/FCM token, tap cold start. | Phải kiểm trên OS/target SDK thực và môi trường push đúng. |

Mỗi test nên ghi rõ **notification hay data payload**, app state, cách chuyển trạng thái (Home/force-stop/OS kill), quyền và user action. Một kết quả “notification có hiện” không chứng minh **callback đúng**; một log callback cũng không chứng minh **user đã xem**.

### 19.2. Unit Kotlin: phân loại navigation hint

```kotlin
sealed interface NotificationRouteDecision {
    data class OpenOrder(val id: String):
        NotificationRouteDecision
    data object RequireLogin: NotificationRouteDecision
    data object TenantMismatch: NotificationRouteDecision
    data object Invalid: NotificationRouteDecision
}

data class TapRouteInput(
    val eventId: String,
    val tenantId: String,
    val entityType: String,
    val entityId: String
)

fun decideOrderRoute(
    input: TapRouteInput,
    signedInTenantId: String?
): NotificationRouteDecision {
    if (input.eventId.isBlank() ||
        input.eventId.length > 128 ||
        input.tenantId.isBlank() ||
        input.entityType != "order" ||
        input.entityId.isBlank()
    ) return NotificationRouteDecision.Invalid

    if (signedInTenantId == null) {
        return NotificationRouteDecision.RequireLogin
    }
    if (signedInTenantId != input.tenantId) {
        return NotificationRouteDecision.TenantMismatch
    }
    return NotificationRouteDecision.OpenOrder(input.entityId)
}
```

**Giới hạn bắt buộc:** kết quả `OpenOrder` **chỉ cho phép bắt đầu fetch**; nó **không chứng minh entity có thể xem**. Repository/backend vẫn kiểm auth/tenant/record permission, revision và tồn tại trước khi render. Trong Kotlin dự án dùng phiên bản chưa hỗ trợ `data object`, có thể thay bằng `object` hoặc sealed class tương ứng; logic bảo mật không đổi.

### 19.3. Unit test cho trường hợp tài khoản đổi

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationRouteTests {
    private val hint = TapRouteInput(
        eventId = "EVT-2048-5",
        tenantId = "WAREHOUSE-A",
        entityType = "order",
        entityId = "DH-2048"
    )

    @Test
    fun coldStartWithoutSessionMustWait() {
        assertEquals(
            NotificationRouteDecision.RequireLogin,
            decideOrderRoute(hint, null)
        )
    }

    @Test
    fun accountBMustNotOpenAccountAOrder() {
        assertEquals(
            NotificationRouteDecision.TenantMismatch,
            decideOrderRoute(hint, "WAREHOUSE-B")
        )
    }

    @Test
    fun accountAOnlyAllowsFetchNotAutomaticBusinessAck() {
        assertEquals(
            NotificationRouteDecision.OpenOrder("DH-2048"),
            decideOrderRoute(hint, "WAREHOUSE-A")
        )
    }

    @Test
    fun unknownEntityTypeFailsClosed() {
        assertEquals(
            NotificationRouteDecision.Invalid,
            decideOrderRoute(
                hint.copy(entityType = "javascript:"),
                "WAREHOUSE-A"
            )
        )
    }
}
```

### 19.4. Ma trận 56 ca kiểm thử

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| NOTIF-01 | Android foreground, FCM notification message đến. | Handler có cơ hội xử lý; app không tự tạo hai alerts, UI đúng policy. | Android/device. |
| NOTIF-02 | Android foreground, data-only event. | Intake hint, fetch/cập nhật UI, không tự coi data là system alert. | Android/integration. |
| NOTIF-03 | Android background, FCM notification. | OS/system tray presentation theo quyền/channel; không dựa vào onMessageReceived để ACK. | Android/device. |
| NOTIF-04 | Android background, FCM notification+data. | User tap mở app nhận extras/route hint, không tự giả background handler đã chạy. | Android/device. |
| NOTIF-05 | Android background, FCM data-only. | Khi được giao, xử lý ngắn/hẹn công việc thích hợp; không hứa delivery trong Doze. | Android/device. |
| NOTIF-06 | Android process chết do hệ thống. | Tap alert cold-start không mất route sau init. | Android/lifecycle. |
| NOTIF-07 | Android user force-stop trong Settings. | Không hứa callback push tự chạy; refresh inbox khi mở app lại. | Android/device. |
| NOTIF-08 | User swipe app khỏi Recent apps. | Test riêng, không đồng nhất force-stop trên mọi OEM. | Android/device. |
| NOTIF-09 | Android API 33+ từ chối POST_NOTIFICATIONS. | Không ép hiện alert; in-app inbox vẫn hoạt động. | Android/permission. |
| NOTIF-10 | Android notification channel “orders” bị tắt. | App không tạo channel mới để lách user choice. | Android/settings. |
| NOTIF-11 | Android channel importance LOW. | Không hứa heads-up/sound, UI không coi là mất đơn. | Android/UI. |
| NOTIF-12 | Android Activity đang mở, tap notification khác. | onNewIntent hoặc route phù hợp, không mở Activity trùng. | Android/navigation. |
| NOTIF-13 | Android Activity chưa tồn tại, tap từ shade. | onCreate nhận intent, route chờ NavHost/auth readiness. | Android/cold start. |
| NOTIF-14 | Activity recreate sau rotation khi pending route đã nhận. | Không navigate trùng do initial intent replay. | Android/lifecycle. |
| NOTIF-15 | Hai PendingIntents khác event nhưng cùng extras identity. | Stable unique data/request code ngăn mở nhầm order. | Android/security. |
| NOTIF-16 | Android PendingIntent dùng mutable không cần thiết. | Security review phát hiện; dùng immutable khi phù hợp. | Android/security. |
| NOTIF-17 | Notification trampoline service cố mở Activity. | Không dùng đường bị hạn chế; PendingIntent trực tiếp Activity. | Android/platform. |
| NOTIF-18 | FCM onMessageReceived cố upload 100 ảnh. | Bị design review chặn; WorkManager + durable outbox. | Android/architecture. |
| NOTIF-19 | Android Doze trì hoãn normal data message. | App không đánh dấu dữ liệu đã sync; reconcile khi mở. | Android/background. |
| NOTIF-20 | High-priority push bị quota hạn chế. | Không có cam kết wakeup luôn; fallback fetch/inbox. | Android/background. |
| NOTIF-21 | iOS foreground APNs alert đến. | willPresent áp presentation policy, tránh system+in-app double. | iOS/device. |
| NOTIF-22 | iOS foreground chọn presentation options rỗng. | UI cập nhật inline; không tự suy ra push delivery bị lỗi. | iOS/UX. |
| NOTIF-23 | iOS app background, APNs alert đến. | OS có thể hiển thị theo quyền/Focus; không giả app chạy callback fetch. | iOS/device. |
| NOTIF-24 | iOS process chưa chạy, user tap alert. | didReceive/scene route đưa vào pending intent; navigation sau readiness. | iOS/cold start. |
| NOTIF-25 | iOS force-quit rồi server gửi silent push. | Không hứa app nền tự khởi chạy; canonical refresh sau launch. | iOS/background. |
| NOTIF-26 | iOS Focus/Scheduled Summary bật. | Banner/sound có thể bị hoãn/ẩn; inbox chính xác. | iOS/settings. |
| NOTIF-27 | iOS authorization denied. | Notification inbox vẫn được xem, không request permission loop. | iOS/permission. |
| NOTIF-28 | iOS provisional authorization. | Không giả banner hiện như full authorized. | iOS/permission. |
| NOTIF-29 | iOS custom OPEN_ORDER action. | App mở route qua auth gate, không tự xác nhận order. | iOS/action. |
| NOTIF-30 | iOS MARK_READ action đến hai lần. | Read operation idempotent, không double side effect. | iOS/action. |
| NOTIF-31 | User dismiss notification. | Không tự coi là “đã đọc/đã xác nhận”. | Both/domain. |
| NOTIF-32 | iOS BG push content-available=1, đúng headers. | Có thể xử lý ngắn khi được OS cấp cơ hội, completion được gọi. | iOS/background. |
| NOTIF-33 | iOS silent push bị coalesce/throttle. | Không mất canonical events vì có cursor sync. | iOS/background. |
| NOTIF-34 | iOS background handler không gọi completion. | Test phát hiện để sửa, không giữ execution vô hạn. | iOS/integration. |
| NOTIF-35 | iOS service extension timeout. | Fallback alert an toàn, không lộ plaintext nhạy cảm. | iOS/extension. |
| NOTIF-36 | iPad có hai scenes đang mở. | Tap được route tới scene phù hợp, không mở hai chi tiết trùng. | iOS/multi-scene. |
| NOTIF-37 | APNs sandbox token gửi vào production. | Backend phát hiện sai môi trường/config, ghi diagnostics. | iOS/release. |
| NOTIF-38 | FCM token rotates. | Token repository cập nhật registration đúng account/installation. | Both/token. |
| NOTIF-39 | APNs token rotates hoặc FCM mapping khác. | Không coi APNs/FCM là một token, subscription được cập nhật. | iOS/token. |
| NOTIF-40 | User A logout, B login; push A tới muộn. | Không render entity A, auth gate/fallback an toàn. | Both/security. |
| NOTIF-41 | Server thu hồi quyền A trước lúc tap. | Backend trả 403, không hiển thị cached A content. | Both/security. |
| NOTIF-42 | Push có eventId trùng được gửi 3 lần. | Một inbox event/read state, UI không có ba banners không cần thiết. | Domain/dedupe. |
| NOTIF-43 | Revision 6 đến trước revision 5. | Không overwrite order mới bằng snapshot cũ. | Domain/ordering. |
| NOTIF-44 | Event cũ TTL expired được user tap. | Fetch current entity hoặc fallback, không làm action expired. | Domain/TTL. |
| NOTIF-45 | Collapse key quá rộng làm mất alert đơn khác. | Review collapse grouping theo nghiệp vụ và có server inbox. | Backend/push. |
| NOTIF-46 | Hai đơn dùng cùng PendingIntent identity. | Tap mỗi notification mở đúng entity, không reuse extras sai. | Android/navigation. |
| NOTIF-47 | Tap event khi chưa login rồi login đúng A. | Pending route sống qua login, chỉ consume một lần. | Both/auth. |
| NOTIF-48 | Tap event khi B login nhưng event A. | Không tự chuyển scope/đưa dữ liệu A; cho fallback/chọn account. | Both/auth. |
| NOTIF-49 | Order đã bị xóa hoặc 404. | Trang inbox/expired fallback, không crash/trắng màn hình. | Both/navigation. |
| NOTIF-50 | Notification payload chứa crafted route URL. | Allowlist route/scheme/host, không mở javascript/file URL. | Both/security. |
| NOTIF-51 | Push body chứa địa chỉ khách trên lock screen. | Privacy review chặn hoặc thay generic content theo policy. | Both/privacy. |
| NOTIF-52 | Provider accepted nhưng user không nhấn. | Không tự ghi isRead=true; analytics phân biệt trạng thái. | Backend/metrics. |
| NOTIF-53 | Server có events 121–128, device chỉ nhận push 128. | Delta sync từ cursor 120 nhận đủ/cập nhật canonical state. | Domain/sync. |
| NOTIF-54 | User từ chối notifications rồi mở app sau nhiều ngày. | Inbox/delta sync hiện đủ events hợp lệ, không cần push. | Both/offline. |
| NOTIF-55 | App có local reminder cùng remote alert cho một việc. | Coalesce UX theo event/reason, tránh hai notification gây nhiễu. | Both/UX. |
| NOTIF-56 | Bản Release trên OS/target và provider thật. | Quyền, delivery, tap, auth, privacy, token & inbox recovery được xác minh. | Release/E2E. |

### 19.5. Đừng kiểm “app killed” bằng một kịch bản mơ hồ

Cần tách các thiết lập thử:

```text
Android:
  1) Activity foreground, process alive
  2) Home -> background, process alive
  3) OS kills process / low-memory
  4) swipe task from Recents
  5) Settings -> Force stop
  6) Doze / battery restriction, network switching

iOS:
  1) active foreground scene
  2) Home -> background/suspended
  3) system termination
  4) user swipe force-quit
  5) Focus / Summary / notification permission states
  6) device lock, multiple scenes, network restrictions
```

**Các trạng thái 3, 4, 5 trên Android hoặc iOS không hoán đổi được.** Ghi rõ thao tác/OS từng test, đừng chỉ ghi “killed=true”. Nếu background push không được giao sau force-quit, đó không phải bằng chứng SDK bỗng dưng sai cấu hình.

### 19.6. Kiểm backend bằng fake và thiết bị thật

Một fake backend nên tạo:

```text
Event EVT-2048-5 -> pushed to account A
Then:
  A logs out, B logs in
  order permission for A is revoked
  revision 6 is created
  push rev 5 arrives late

Client tap:
  -> should not render A's cached order under B
  -> if A logs back in, fetch latest order state
  -> no automatic "confirm order" side effect
  -> event can appear in inbox with correct status
```

Unit tests xác nhận router/domain logic; trên thiết bị thật kiểm notification permission/channel/Focus, tap delivery, startup ordering, token mapping. Không test production push bằng token/credential thật đưa vào repo hoặc logs.

### 19.7. Đo kết quả theo đúng tầng

Một báo cáo QA có thể gồm:

```text
Device/OS, targetSdk, push SDK version, app build
Push provider/environment, payload type, priority, TTL
App state and transition used, permission/channel/Focus
Provider accepted at, observed notification at (if any)
SDK callback invoked? Tap intent/response invoked?
Pending route recorded? Auth/tenant gate result?
Canonical entity fetched? UI route shown?
Business read/ack operation? Server receipt?
Recovery via cursor sync when callback absent?
```

Không lấy duy nhất **tỉ lệ mở notification** làm kết luận về thông báo được giao đúng: Focus, permission, user behavior và nội dung đều ảnh hưởng. Đặc biệt **push delivery phải có dữ liệu dựa trên cơ chế provider/OS thực sự hỗ trợ**, không tự suy đoán từ một event local.

## 20. Tình huống tích hợp: cùng đơn hàng qua foreground, background và cold start

### 20.1. Quy mô và dữ kiện học tập

Ứng dụng giao nhận được triển khai trên Android 11–15 và iOS 16+; có **in-app inbox** cùng với hệ thống push FCM/APNs. Một nhân viên A ở tenant `WAREHOUSE-A` nhận yêu cầu xác nhận đơn `DH-2048`; sau đó có thể logout và nhân viên B cầm cùng thiết bị.

**Các dữ kiện giả định để luyện thiết kế:**

| Thành phần | Giá trị |
| --- | --- |
| Đơn hàng | `DH-2048` thuộc `WAREHOUSE-A`. |
| Event 1 | `EVT-2048-5`: revision 5, cần xác nhận. |
| Event 2 | `EVT-2048-6`: revision 6, đã được xử lý bằng kênh khác. |
| Màn hình | `order_detail` hoặc notification inbox. |
| Routing hint | `eventId, tenantId, entityType=order, entityId, revision`. |
| Push presentation | Tiêu đề generic, không chứa địa chỉ/tên khách trên lock screen. |
| Nhận sự kiện | FCM cho Android, APNs cho iOS; callback phụ thuộc payload/app state. |
| Sync | Canonical entity/inbox lấy từ backend theo cursor/revision. |
| Người dùng B | Không có quyền với order của A. |

Lịch dưới đây chỉ là **một diễn biến kiểm thử**: giờ được dùng để thể hiện trình tự, **không phải lời hứa FCM/APNs sẽ giao đúng phút**.

### 20.2. Dòng thời gian

| Thời điểm | Sự kiện | Hành vi đúng |
| --- | --- | --- |
| **10:15** | A đang xem `order_detail(DH-2048)`, backend phát event revision 5. | App foreground refresh order; không vừa system banner vừa in-app banner trùng. |
| **10:18** | A chuyển app sang nền, backend có cập nhật liên quan. | OS có thể trình bày alert theo permission; không tự gọi business ACK chỉ vì notification xuất hiện. |
| **10:20** | Thiết bị mất mạng, app process có thể bị hệ thống dừng. | Backend giữ canonical event, app không dựa vào RAM callback để biết trạng thái. |
| **10:25** | Server chuyển order sang revision 6, event 6 được tạo. | Revision mới là sự thật server; notification cũ vẫn có thể còn trong shade. |
| **10:40** | Mạng trở lại, notification revision 5 được user nhấn. | App cold start, queue route, init session/navigation rồi fetch **current revision**. |
| **10:41** | A đã logout và B đang đăng nhập trên thiết bị. | Router phát hiện mismatch, không render order A từ cache hay payload. |
| **10:50** | A đăng nhập lại, chọn thông báo còn hiệu lực. | Fetch DH-2048, hiện trạng thái revision 6 (không đòi xác nhận revision 5 nữa). |
| **11:00** | UI inbox đồng bộ sau app mở lại, dù một số push có thể không tới. | Cursor sync lấy các events bị bỏ lỡ, unread/read đúng server state. |

### 20.3. Hệ điều hành và route không đi cùng một thời điểm

```mermaid
sequenceDiagram
    participant S as Backend
    participant P as FCM/APNs
    participant OS as Android/iOS
    participant UI as Mobile app
    participant DB as Repository/Inbox
    S->>S: Commit EVT-2048-5 / order rev 5
    S->>P: Send push hint
    P->>OS: Deliver when possible
    alt App foreground
        OS->>UI: FCM callback / iOS willPresent
        UI->>DB: Refresh order (authorized)
        DB-->>UI: Render rev 5 without duplicate alert
    else App background / not running
        OS->>OS: Display alert when allowed
        Note over UI,OS: App code may not run
    end
    S->>S: Commit order rev 6
    OS->>UI: User taps old EVT-2048-5 alert
    UI->>UI: Start process/scene; pending route
    UI->>DB: Check current auth tenant
    alt Current user B
        DB-->>UI: Tenant mismatch
        UI-->>OS: Safe inbox/login/account switch
    else User A authenticated
        DB->>S: GET current DH-2048
        S-->>DB: Current order rev 6
        DB-->>UI: Navigate detail rev 6
    end
```

**Quan trọng:** trong đường foreground, tên callback của Android và iOS khác nhau nhưng cùng nguyên tắc: callback báo có tín hiệu, **không tự chứa toàn bộ state đáng tin**. Trong đường background, **OS presentation có thể xảy ra mà app không có callback để tự chạy business logic**.

### 20.4. Quy tắc hiển thị cho cùng một event

| Điều kiện | Chọn trình bày |
| --- | --- |
| A đang xem đúng DH-2048. | In-app update; không show alert trùng. |
| A đang xem danh sách khác, app foreground. | Một in-app banner hoặc unread badge phù hợp. |
| App background và user cho phép thông báo. | OS có thể trình bày remote visible alert theo channel/category. |
| App background nhưng permission/channel/Focus chặn. | Không cố bypass; in-app inbox vẫn giữ event. |
| Process chưa có và user nhấn alert. | Cold-start navigation gate → auth → canonical fetch. |
| B đang active, event của A. | Fallback/account selection; không render order A. |

### 20.5. Khi server phát hai events khác revision

Giả sử provider giao **revision 6 trước revision 5**. Repository sẽ:

1. Nhận event 6, fetch canonical order và cache revision 6.
2. Sau đó nhận event 5, thấy revision cũ hơn, **không ghi đè snapshot revision 6**.
3. Nếu user nhấn alert revision 5, fetch current entity; không tự phát lại trạng thái “Cần xác nhận” đã hết hiệu lực.
4. Nếu backend đã xóa order, trả fallback đúng thay vì crash khi detail không tìm thấy.
5. Cập nhật badge/unread theo **server inbox state**, không theo số push callbacks.

Nếu có trạng thái **đã đọc** hoặc **đã xử lý**, client không gán ACK chỉ vì notification được provider gửi/OS hiển thị. Cần một business action thực sự với xác thực đúng user/tenant.

### 20.6. Local notification có thể cùng xuất hiện không?

Giả sử app có **local reminder** “Kiểm tra đơn trước giờ bàn giao” trong khi backend cũng phát **remote alert** cho chính đơn đó:

- Local notification được hệ điều hành lên lịch theo loại trigger và điều kiện nền tảng, không thay nhiệm vụ backend.
- App cần định nghĩa **logical notification purpose/event family**, không để cả hai liên tục rung vì một việc.
- Khi order đã hoàn tất ở server, app có thể dọn/cancel **local pending notification** khi có cơ hội; nhưng nếu app không được chạy, notification cũ vẫn có thể xuất hiện. Khi nhấn phải fetch current state.
- Không coi local notification scheduling bảo đảm user được thông báo đúng một giây trong mọi điều kiện; exact alarm/time-sensitive/critical alert permissions có policy riêng.

### 20.7. Chẩn đoán bốn triệu chứng thường gặp

1. **Android foreground có callback nhưng không thấy banner:** FCM foreground không mặc định trình bày alert theo cùng đường background; app phải quyết định system notification hoặc in-app UI. Kiểm permission/channel trước khi kết luận lỗi.

2. **iOS foreground nhận APNs nhưng không hiện:** kiểm `UNUserNotificationCenterDelegate`, `willPresent` options, Focus/authorization, app state. Không sửa bằng cách gửi hai push cho cùng event.

3. **Nhấn notification chỉ mở Home, không tới order:** có thể router chỉ xử lý onNewIntent mà không có onCreate, hoặc scene/nav/auth chưa ready. Cần pending route inbox có TTL, chính sách dedupe và hậu xác thực.

4. **Nhấn notification mở order của tài khoản cũ:** đây là lỗi **cross-account authorization**, không chỉ bug navigation. Kiểm auth gate, cache partition, subscription unregister, server authorization và nội dung lock screen.

### 20.8. Nghiệm thu tích hợp

| Mã | Tiêu chí nghiệm thu | Bằng chứng |
| --- | --- | --- |
| PUSH-01 | Android foreground xử lý event 5 không tạo double alert. | UI/device test khi đang mở đúng order. |
| PUSH-02 | iOS foreground willPresent theo policy, không tự mark read. | Delegate/device test. |
| PUSH-03 | Android background FCM notification được OS trình bày khi có quyền. | Device test với notification+data. |
| PUSH-04 | iOS background alert được OS xử lý theo quyền/Focus. | Device test, không yêu cầu callback chạy business logic. |
| PUSH-05 | Cold start từ tap không mất event route. | Kill process theo OS, tap, kiểm pending route. |
| PUSH-06 | Tap khi B login không render DH-2048. | Security test tenant mismatch. |
| PUSH-07 | Login lại A xử lý route còn hạn đúng một lần. | Auth/cold-start test. |
| PUSH-08 | Revision 6 đến trước 5 không ghi đè state mới. | Revision merge unit/integration. |
| PUSH-09 | Tap notification cũ hiện current revision 6. | Server fake + route fetch. |
| PUSH-10 | Permission denied/channel off vẫn thấy event trong inbox. | Android/iOS settings tests. |
| PUSH-11 | Silent push không được giao vẫn không mất backend events. | Cursor delta sync after app launch. |
| PUSH-12 | Duplicate push cùng event ID không tạo ba inbox entries. | Dedupe test. |
| PUSH-13 | PendingIntent identity tách event A/B. | Android notification taps test. |
| PUSH-14 | Dismiss không tự tạo business ACK. | Backend audit assertions. |
| PUSH-15 | Token rotate/logout mapping không gửi nội dung riêng tư sai tenant. | Backend subscription tests. |
| PUSH-16 | Release trên thiết bị Android/iOS và production-like APNs/FCM. | Compatibility, privacy, cold-start, delivery tests. |

**Kết luận tình huống:** ứng dụng hoàn thành yêu cầu khi **người dùng thấy thông tin đúng lúc OS cho phép, nhấn được tới đúng dữ liệu và không bao giờ bỏ qua quyền truy cập**. Không yêu cầu FCM/APNs phải đánh thức code nền cho mỗi sự kiện hoặc coi alert đã được OS trình bày là **business ACK**.

## 21. Bài tập thực hành và câu hỏi tự kiểm tra

### 21.1. Bài tập độc lập: thông báo phiếu hỗ trợ kỹ thuật

Thiết kế chức năng **“Thông báo yêu cầu hỗ trợ”** cho một ứng dụng vận hành trên Android 10–15 và iOS 16+. Đây là tình huống độc lập, không cộng dồn số liệu với đơn hàng DH-2048 ở mục 20.

**Dữ kiện đề bài:**

- Một nhân viên C thuộc tenant `SUPPORT-EAST`; nhân viên D có quyền tenant `SUPPORT-WEST` nhưng **không có quyền** xem phiếu của C.
- Phiếu hỗ trợ `TICKET-900` phát sinh `EVENT-900-R3`, server revision **3**, yêu cầu user mở để xem.
- Backend có notification inbox API với cursor; thiết bị C đã đồng bộ tới cursor **210**, server hiện có events **211–215**.
- Chỉ có push của event **215** được thiết bị nhận sau khi mạng hoạt động trở lại.
- App có thể ở foreground, background, process không tồn tại hoặc bị force-stop/force-quit.
- Android dùng FCM notification+data cho alert; data-only chỉ được dùng như **hint refresh không có SLA delivery**.
- iOS dùng APNs alert cho notification người dùng và background push **chỉ khi thật sự cần**.
- User có thể tắt Android channel hoặc iOS alert authorization; in-app inbox vẫn phải hoạt động.
- C logout, D login trước khi một notification cũ của C được user nhấn.
- Phiếu có thể đã chuyển sang revision **4** và đã được đóng trước khi user nhấn event revision 3.
- Backend đánh dấu **đã đọc** chỉ khi có action được xác thực hoặc chính sách hiển thị đã được xác định rõ; không đánh dấu đã xử lý từ push delivery.

### 21.2. Nhiệm vụ

1. Lập ma trận **Android × iOS × foreground/background/not-running/force-stop × alert/data-only × tap/no-tap** theo mức độ bảo đảm, không chỉ dùng từ “ứng dụng đóng”.
2. Vẽ sơ đồ **server event → push provider → OS presentation → tap handler → auth gate → repository fetch → navigation**.
3. Tạo payload mẫu Android FCM HTTP v1 có `notification` và `data`; chỉ chứa ID/route hint, không chứa tên/địa chỉ khách.
4. Tạo APNs alert payload với `aps.alert`, `category` và custom `eventId/tenantId/entityId/revision`; nêu header APNs phù hợp.
5. Tạo APNs background push minh họa với `aps.content-available=1`, chỉ ra **vì sao không được hứa callback** trong mọi trạng thái.
6. Thiết kế Android channels cho **ticket alerts** và **sync status**, kèm runtime `POST_NOTIFICATIONS` trên Android 13+ và hành vi khi từ chối quyền.
7. Viết Kotlin `FirebaseMessagingService` parse nhỏ và chuyển event hint vào repository; không thực hiện network kéo dài trong `onMessageReceived`.
8. Tạo `PendingIntent.getActivity` mở phiếu theo opaque event ID, có `FLAG_IMMUTABLE` và ID khác nhau không bị lẫn extras.
9. Viết Android `MainActivity.onCreate/onNewIntent` đưa event vào pending route coordinator thay vì gọi navigation khi chưa init.
10. Viết iOS `UNUserNotificationCenterDelegate.willPresent` để chọn in-app/system presentation theo màn hình đang mở.
11. Viết `didReceive response` phân biệt default tap, custom action và dismiss; chỉ đánh dấu **read/ack** thông qua authorized use case.
12. Thiết kế pending route store có TTL, dedupe và consumption state qua cold start/login/recreate scene.
13. Mô tả hành vi khi notification C được nhấn trong lúc **D đang login**; tuyệt đối không dùng token D xem phiếu C.
14. Thiết kế delta-sync từ cursor **210** để fetch đủ events **211–215**, dù device chỉ nhận push 215.
15. Mô phỏng event R4 đến trước R3; kiểm cache và màn hình không bị lùi trạng thái.
16. Thiết kế test cho Focus, iOS provisional authorization, Android channel off, Android force-stop, iOS force-quit, app relaunch, token rotate.
17. Lập ít nhất **20 test cases**, bắt buộc có: cold start tap, account switch, tap duplicate, data-only delayed, provider accepted nhưng no read, notification expired.
18. Tạo **ADR ngắn** so sánh dùng alert push, silent push, in-app inbox và BGTask/WorkManager cho các use case; chỉ ra điều gì được OS bảo đảm và điều gì không.
19. Định nghĩa telemetry không có raw token/PII để phân biệt provider accepted, callback, tap, route, read và business ACK.
20. Tạo màn hình lỗi/fallback khi ticket bị xóa, hết quyền, route unsupported hoặc user chưa login.

### 21.3. Bảng diễn biến để tự giải

| Thời điểm giả định | Sự kiện | Hãy quyết định |
| --- | --- | --- |
| **14:00** | C đang xem TICKET-900; R3 đến. | Có nên hiện system banner và in-app modal cùng lúc? |
| **14:10** | C chuyển background; user tắt notifications channel/permission. | Backend event có bị xóa khỏi inbox không? |
| **14:20** | Server tạo R4, đóng phiếu. | Nếu R3 đến sau, cache có được về R3 không? |
| **14:30** | C logout, D login; push cũ của C nằm trên notification tray. | Nhấn có được mở chi tiết TICKET-900 không? |
| **15:00** | D thoát, C login lại; app lấy được cursor 211–215. | Cần fetch đầy đủ những event nào, nếu chỉ push 215 tới máy? |
| **15:10** | User nhấn R3 đã cũ. | Nên hiển thị yêu cầu mở/đóng theo nội dung push hay query trạng thái mới? |

### 21.4. Gợi ý tự đối chiếu

- Ở **14:00**, nếu C đang xem đúng ticket, ưu tiên **refresh dữ liệu + inline status**, không ép thêm system banner và modal cho cùng event.
- Ở **14:10**, việc không được phép trình bày notification **không xóa backend event**; app có thể fetch và xem inbox khi mở lại.
- Ở **14:20**, revision **4** mới hơn revision **3**; payload đến muộn không được ghi đè state mới.
- Ở **14:30**, D không có quyền xem ticket của C; app cần **chặn route, không render cached C data**, có thể gợi ý đổi tài khoản hoặc mở inbox phù hợp.
- Ở **15:00**, delta sync lấy đủ **5 events 211–215**, không chỉ event 215 đã được push.
- Ở **15:10**, tap R3 phải fetch **current ticket**; nếu ticket đã đóng thì hiển thị trạng thái đóng, không mở màn hình “Cần xử lý” stale.
- Android foreground notification có thể vào FCM handler; với notification payload background thường OS/system tray xử lý. Không áp logic một callback cho mọi trạng thái.
- iOS alert foreground dùng `willPresent` quyết định hiển thị; tap dùng `didReceive response`, không tự coi một lần callback là business ACK.
- APNs silent/background push là **cơ hội** xử lý, có thể không được giao, nhất là khi force-quit/background hạn chế; backend cursor sync là đường phục hồi.
- Notification token không là user ID; phải quản scope subscriptions và xử lý rotation/logout.
- `eventId` để dedupe tín hiệu, `entityId` để fetch, `operationId` để bảo vệ side effect của action; không dùng một khóa thay mọi chức năng.

### 21.5. Câu hỏi tự kiểm tra

1. Nếu Android FCM notification được OS hiển thị khi app background, `onMessageReceived` có chắc chắn được gọi ngay cho notification payload đó không?
2. iOS `willPresent` và `didReceive` khác nhau về **tình huống được gọi** và ý nghĩa thế nào?
3. “App không chạy vì OS kill process” khác “user force-stop app” như thế nào?
4. Vì sao một notification có banner trên lock screen nhưng callback app không chạy vẫn có thể là behavior hợp lệ?
5. Vì sao `FCM data-only` hoặc `APNs content-available=1` không thể thay cơ chế backend xử lý deadline/ACK?
6. Android `POST_NOTIFICATIONS` và `NotificationChannel` giải quyết hai lớp kiểm soát nào?
7. Android `PendingIntent` có thể mở sai entity nếu extras khác nhưng identity trùng không? Sửa thế nào?
8. Khi Android process được khởi tạo từ notification, tại sao không gọi navigation trước khi NavHost/session sẵn sàng?
9. Tại sao user logout A rồi login B có thể biến một notification cũ thành rủi ro bảo mật?
10. Làm sao tránh ghi đè revision 6 bằng push revision 5 đến muộn?
11. Vì sao `provider accepted` không chứng minh notification đã hiển thị hoặc user đã đọc?
12. Collapse key, `thread-id`, `eventId` và `entityId` có thay thế nhau được không?
13. Khi user tắt notifications, backend vẫn cần duy trì dữ liệu gì để app có thể xem sau?
14. iOS Notification Service Extension có thể chạy một đồng bộ 30 phút không? Vì sao?
15. Khi user chọn “Đánh dấu đã xem” từ notification action, nghiệp vụ cần điều kiện idempotency/auth gì?
16. Vì sao việc đăng ký FCM/APNs token không tự có nghĩa tài khoản hiện tại được phép xem mọi event gửi tới installation đó?

## 22. Checklist triển khai, phát hành và tài liệu đối chiếu

### 22.1. Chọn đúng mô hình thông báo

- [ ] Phân biệt **remote push, local notification, notification alert, data-only/background push, SDK callback, notification tap/action và business ACK**.
- [ ] Có ma trận **foreground/background/not running/force-stop hoặc force-quit** riêng cho Android/iOS và từng payload type.
- [ ] Không hứa mọi push sẽ đến ngay, mọi banner sẽ xuất hiện hoặc callback nền sẽ luôn được thực thi.
- [ ] Không dùng data-only/silent push làm nền tảng duy nhất cho nghiệp vụ bắt buộc, deadline hoặc cron định kỳ.
- [ ] Backend có nguồn sự thật cho notification/event, có khả năng **cursor/delta sync** nếu thiết bị bỏ lỡ push.
- [ ] Có TTL/collapse/group policy riêng cho từng loại event, không gộp nhầm thông báo cần xử lý độc lập.
- [ ] Phân biệt trạng thái provider accepted, OS presentation, tap, read và business ACK trong domain/analytics.
- [ ] Có policy foreground update UI và system notification, tránh hiện trùng.

### 22.2. Android SDK/FCM

- [ ] Firebase project/app ID, Gradle dependencies và Google Services configuration đúng app/flavor/môi trường.
- [ ] Khai `FirebaseMessagingService` đúng manifest và không giữ Activity/ViewModel trong service.
- [ ] Hiểu notification-only, data-only, notification+data và đường callback **theo app state**.
- [ ] `onMessageReceived` parse/ghi hint nhỏ, không chạy network dài hoặc tạo vòng poll vô hạn.
- [ ] Data cần xử lý bền được đưa vào local DB/WorkManager phù hợp, không giả FCM callback luôn sống.
- [ ] Android 13+ kiểm `POST_NOTIFICATIONS`; có UX khi user từ chối.
- [ ] Android 8+ có `NotificationChannel` ID cố định, importance đúng và tôn trọng user channel settings.
- [ ] App không tạo thêm channel để vượt lựa chọn tắt notification của user.
- [ ] Khi app foreground, chọn một chính sách in-app/system presentation theo nội dung và màn hình.
- [ ] `NotificationCompat` có small icon, text, channel và action/pending intent phù hợp.
- [ ] Notification IDs và `PendingIntent` identities không làm sự kiện A mở nhầm B.
- [ ] `PendingIntent.FLAG_IMMUTABLE` được dùng khi không cần mutable, các action có quyền được giới hạn.
- [ ] Notification tap trỏ trực tiếp tới Activity khi cần mở UI, không dùng notification trampoline trái hạn chế Android.
- [ ] `onCreate` và `onNewIntent` đều đi qua pending router; cold start không mất intent.
- [ ] Back stack/Navigation Component/Compose NavHost có điểm khởi đầu và Back đúng UX.
- [ ] Có test Android Doze/App Standby, OEM/background restrictions, OS process kill và Settings force-stop riêng biệt.
- [ ] FCM high priority được dùng đúng mục đích, không lạm dụng để bắt app polling liên tục.
- [ ] Background Activity start/FGS permission/service type được kiểm theo target SDK nếu có use case liên quan.

### 22.3. iOS APNs/UserNotifications

- [ ] Push Notifications capability, APNs credentials/topic, bundle ID và provisioning đúng sandbox/production.
- [ ] Nếu dùng FCM iOS, đã kiểm APNs token/FCM token mapping và delegate forwarding theo SDK.
- [ ] `UNUserNotificationCenter` authorization được request đúng thời điểm, có fallback khi denied/provisional.
- [ ] `UNUserNotificationCenter.delegate` được thiết lập sớm khi app launch.
- [ ] Foreground `willPresent` chọn banner/list/sound/badge theo user permission và product policy.
- [ ] User tap/action `didReceive response` ghi pending route; không điều hướng trước auth/scene readiness.
- [ ] App/scene cold start, multi-window/iPad và lifecycle callbacks có dedupe, không route hai lần.
- [ ] Notification categories/actions được đăng ký và custom `aps.category` khớp.
- [ ] `UNNotificationDismissActionIdentifier` không tự được tính là read/business confirm.
- [ ] APNs alert có `aps.alert` và push type/topic/header phù hợp; không copy nguyên FCM Android payload.
- [ ] Background push có `content-available=1`, headers priority/push type và background modes khi cần.
- [ ] `application(_:didReceiveRemoteNotification:fetchCompletionHandler:)` hoàn tất sớm, completion gọi đúng một lần và có kết quả phù hợp.
- [ ] Silent/background push có đường fallback vì iOS có thể throttle/coalesce/không launch app, đặc biệt sau force-quit.
- [ ] Notification Service Extension/Content Extension chỉ dùng cho use case đúng, có fallback khi extension timeout.
- [ ] Badge, Focus, Scheduled Summary, notification preview/lock screen được kiểm trên thiết bị thật.
- [ ] BGTaskScheduler/background URLSession chỉ dùng khi cần tác vụ trì hoãn/transfer được OS hỗ trợ, không hứa exact timing.

### 22.4. Backend và contract payload

- [ ] Push payload chỉ mang **metadata tối thiểu**: event ID, type, tenant, entity ID, revision, route hint.
- [ ] Title/body không chứa thông tin nhạy cảm trên lock screen ngoài policy đã cho phép.
- [ ] Server dùng notification/event log và API fetch theo cursor/revision để bù push bị mất.
- [ ] Backend không coi provider success là user read hoặc business ACK.
- [ ] TTL/priority/collapse được chọn theo loại sự kiện, không làm mất thông báo quan trọng cho entity khác.
- [ ] Server có event ID bất biến và idempotent read/action operations nếu tương tác notification gây side effect.
- [ ] Backend không tin entity ID/tenant ID tự khai trong push/route để bỏ qua authorization.
- [ ] Push tokens được quản theo installation, platform, environment, account/tenant scope, có rotation và cleanup invalid registrations.
- [ ] Logout/account switch cập nhật subscriptions theo quyền, có phương án khi offline deregistration thất bại.
- [ ] Không giả APNs device token và FCM registration token là một chuỗi giống nhau.
- [ ] Server xử lý stale revision/entity deleted/permission revoked và không đẩy client vào route hỏng.
- [ ] Notification read/ack semantics được định nghĩa rõ: **delivered, presented, tapped, viewed, confirmed** là các trạng thái khác.

### 22.5. Navigation, tài khoản và bảo mật

- [ ] Mọi notification tap chuyển thành **pending route intent** có TTL và consumption state.
- [ ] Intent được giữ đủ qua startup/login/scene restore, không chỉ trong một biến callback tạm.
- [ ] Android/iOS cùng dùng một route contract; platform adapter không tự mở trực tiếp entity trước khi auth.
- [ ] Khi user chưa login, route chờ đúng account; không tự chuyển sang một account khác.
- [ ] Khi user B nhấn notification của A, **không render cache A** và không dùng token B truy vấn A.
- [ ] Route types, URI schemes/hosts, entity IDs và action IDs được validate/allowlist.
- [ ] Entity được fetch canonical theo quyền hiện hành; payload cũ không ghi đè revision mới.
- [ ] Có fallback khi notification expired, order deleted, unauthorized, unknown schema hoặc thiếu payload.
- [ ] Tap duplicate/dismiss/action được phân loại riêng, không tạo side effect lặp.
- [ ] Business actions có server auth và idempotency; notification ID không là security credential.
- [ ] Không có raw push token, OTP, địa chỉ khách, tọa độ, ảnh chứng cứ, auth header trong notification logs/analytics.
- [ ] Có privacy review cho lock-screen previews và nội dung rich notifications.
- [ ] Có accessibility labels/focus và cách xem thông tin dù user không thể nhìn banner/badge.

### 22.6. Kiểm thử, giám sát và phát hành

- [ ] Unit tests cho payload validation, route decision, event/tap dedupe, version ordering, TTL và tenant mismatch.
- [ ] Android integration tests cho FCM receive handler, channel, permission, PendingIntent identity và `onCreate/onNewIntent`.
- [ ] iOS integration tests cho authorization, delegate `willPresent/didReceive`, BG callback completion và notification categories.
- [ ] Device tests phân biệt foreground, background, process death, swipe task, force-stop/force-quit, Doze/Focus.
- [ ] Có test cold start route sau logout/login, Activity recreation và multi-scene.
- [ ] Có test pending route tồn tại qua init/restart theo policy, nhưng không replay vô hạn sau khi đã xử lý.
- [ ] Có test APNs sandbox/production, FCM token rotation, topic/channel settings và invalid token handling.
- [ ] Có fake backend tạo event rev 6 trước rev 5, 403/404, event duplicate và cursor gap.
- [ ] Có test user từ chối quyền notifications nhưng app inbox vẫn hiển thị dữ liệu đúng.
- [ ] Có test provider accepted nhưng user không tap, hệ thống **không tạo read/business ACK**.
- [ ] Có ma trận thiết bị Android/iOS, app build/target SDK, SDK push version, token environment, network và settings.
- [ ] Có telemetry phân biệt provider acceptance, callback, tap, auth gate, fetch, route, read và server business ACK.
- [ ] Có thông báo lỗi/fallback khi app không thể mở nội dung; không để màn hình trắng/vòng login lặp.
- [ ] Các số liệu delivery và background execution không được mô tả vượt bảo đảm từ OS/provider.

### 22.7. Tài liệu chính thức nên đối chiếu theo SDK/OS khi phát hành

Hành vi FCM/APNs, quyền notifications, notification channels, Focus và background execution có thể thay đổi theo version/target SDK. Kiểm lại tài liệu chính thức **đúng bản SDK/OS mà dự án hỗ trợ** và xác minh trên thiết bị:

- [Firebase — Receive messages in Android apps](https://firebase.google.com/docs/cloud-messaging/android/receive)
- [Firebase — About FCM messages/message types](https://firebase.google.com/docs/cloud-messaging/customize-messages/set-message-type)
- [Firebase — Android message priority](https://firebase.google.com/docs/cloud-messaging/android/message-priority)
- [Firebase — Manage FCM registration tokens](https://firebase.google.com/docs/cloud-messaging/manage-tokens)
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)
- [Android Developers — Create notification channels](https://developer.android.com/develop/ui/views/notifications/channels)
- [Android Developers — Start an Activity from a notification](https://developer.android.com/develop/ui/views/notifications/navigation)
- [Android Developers — Background work overview](https://developer.android.com/develop/background-work/background-tasks)
- [Android Developers — Android 12 notification trampolines](https://developer.android.com/about/versions/12/behavior-changes-12#notification-trampolines)
- [Apple Developer — UserNotifications](https://developer.apple.com/documentation/usernotifications)
- [Apple Developer — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate)
- [Apple Developer — Handling notifications and notification-related actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions)
- [Apple Developer — Pushing background updates to your app](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app)
- [Apple Developer — Generating a remote notification](https://developer.apple.com/documentation/usernotifications/generating-a-remote-notification)
- [Apple Developer — UIScene lifecycle](https://developer.apple.com/documentation/uikit/uiscenedelegate)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)

**Ghi nhớ:** Khi ứng dụng **đang mở**, app quyết định cập nhật UI hay trình bày thông báo để tránh làm phiền trùng. Khi app **chạy nền hoặc chưa có process**, hệ điều hành có thể trình bày alert mà **không cho app chạy business callback**; silent/data-only push không được bảo đảm giao/đánh thức. Khi **người dùng nhấn**, hãy lưu một pending route, đợi app/session/scene/navigation sẵn sàng, **kiểm account/tenant và fetch dữ liệu hiện tại** rồi mới mở đúng màn hình. Server inbox/cursor sync là đường khôi phục khi push bị trễ/mất; push token và provider success **không phải quyền truy cập hay chứng cứ đã đọc**. Thiết kế đạt yêu cầu khi người dùng có thể **xem thông tin đúng, không bị thông báo trùng, không lộ dữ liệu tài khoản khác và không mất sự kiện chỉ vì app chưa được khởi chạy**.







