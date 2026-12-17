# Phân biệt thông báo cục bộ và push notification

Thông báo là một cách giúp người dùng biết sự kiện liên quan đến họ khi không nhìn trực tiếp vào ứng dụng. Nhưng **“thông báo cục bộ” (local notification)** và **“push notification” (thông báo từ xa)** khác nhau từ *nguồn kích hoạt, đường đi qua hệ thống, dữ liệu cần có, tình huống không có mạng và cách đo thành công*. Một app có thể hiển thị thông báo “Nhắc kiểm tra thiết bị lúc 15:00” do dữ liệu đã lưu trên máy, trong khi một cảnh báo “Báo cáo của bạn vừa được người quản lý duyệt” phụ thuộc trạng thái máy chủ. Hai mẫu thông báo có thể trông giống nhau trên màn hình khóa nhưng không có cùng kiến trúc.

Bài thuộc chương **Thông báo** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, về thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS; sử dụng SDK nền tảng, quyền truy cập, vòng đời, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá lúc nào nên chọn giải pháp đa nền tảng. Chủ đề là **phân biệt local và push**, qua đó chọn đúng cách gửi, quyền, lịch chạy, xử lý tương tác và độ tin cậy cho từng nghiệp vụ.

**Điểm cốt lõi:** một notification là **một tín hiệu giao diện**, không phải nơi chứa nguồn dữ liệu sự thật. Nó có thể bị người dùng tắt, bị OS trì hoãn, gộp, ẩn hoặc không hiển thị. Một thông báo xuất hiện cũng **không** chứng minh tác vụ nghiệp vụ được đồng bộ hay người dùng đã đọc nội dung.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa local notification, remote/push notification, foreground in-app message và silent/data push; không nhầm chúng với nhau.
2. Vẽ đường đi của local notification trên Android/iOS và đường push qua backend → FCM/APNs → OS → thiết bị.
3. Chọn local cho lời nhắc dựa trên dữ liệu/thời gian có ngay trên thiết bị, và push cho sự kiện được xác định tại server hoặc hệ thống bên ngoài.
4. Hiểu ranh giới **lên lịch/được dịch vụ push chấp nhận/được OS phân phối/được hiển thị/được người dùng mở**; không coi các mốc đó là một.
5. Thiết kế permission, Android notification channel, iOS authorization, opt-in/opt-out, quiet hours và thông điệp thay thế khi user từ chối.
6. Viết mã Kotlin cho local notification và mã Swift cho `UNUserNotificationCenter`; mô tả rõ việc tích hợp push qua FCM/APNs/token và delegate.
7. Xử lý timezone, daylight saving, chỉnh giờ, reboot, offline, OS background restrictions, app foreground/background và app bị kết thúc.
8. Bảo vệ payload/notification preview/deep link, cách ly tài khoản và chống việc notification cũ dẫn vào dữ liệu của người dùng khác.
9. Thiết kế idempotency, event IDs, cancel/update và test matrix để phân biệt chức năng thông báo với đồng bộ nghiệp vụ.

## 2. Bối cảnh thực hành: Nhật ký hiện trường có nhắc việc và kết quả duyệt

Ứng dụng **Nhật ký hiện trường** cho người dùng tạo báo cáo công việc. Một bản nháp có mã `CV-071` và một nhiệm vụ kiểm tra thiết bị `TASK-071`. Người dùng muốn hai hành vi:

- **Nhắc công việc trên thiết bị:** người dùng đặt 15:00 cho `TASK-071`, ứng dụng nên nhắc tại thời điểm phù hợp, ngay cả khi chưa có mạng. Đây là ứng viên **local notification**.
- **Báo kết quả duyệt từ server:** người quản lý thay trạng thái `CV-071` thành **APPROVED** trên backend. Thiết bị đang khóa màn hình và app không mở; muốn người dùng biết sớm. Đây là ứng viên **push notification**, vì thiết bị không tự biết sự kiện server nếu không liên lạc.

Một nhánh thứ ba: app vừa đồng bộ local outbox thành công và đang mở foreground; UI có thể cập nhật chip **“Đã đồng bộ”** trong màn hình thay vì luôn phát system notification. Không nên tạo thông báo chỉ vì app có khả năng gửi được.

### 2.1. Dữ kiện minh họa cho bài

| Trường | Giá trị giả định | Ý nghĩa |
|---|---|---|
| Tài khoản | `accountScope = test-A` | Mọi reminder/event/route phải thuộc đúng chủ |
| Task | `TASK-071` | Có dueAt local và trạng thái open/done |
| Báo cáo | `CV-071` | Backend là nguồn sự thật cho duyệt |
| Local reminder | 15:00 giờ địa phương của lịch công việc | Cần định nghĩa timezone/chuyển vùng |
| Server event | `eventId = EV-APPROVED-071` | ID ổn định để chống trùng/đối soát |
| Local request ID | `reminder-task-071` | ID để thay đổi hoặc hủy reminder |
| Push delivery token | Opaque device/app installation token | Có thể thay đổi; không phải user ID |
| Thiết bị | Android và iOS thực được hỗ trợ | OS có quyền hiển thị/trì hoãn/chặn |

**Không mặc định:** 15:00 là lúc OS chắc chắn đánh thức app hoặc notification được người dùng nhìn thấy; event từ backend cũng không có cam kết mọi thiết bị nhận trong vài giây. Các nhánh sau là **ca học tập độc lập**, không cộng lại thành một lần thực thi duy nhất.

### 2.2. Bốn tình huống để chọn cơ chế

| Tình huống | Cơ chế phù hợp | Lý do |
|---|---|---|
| User đặt nhắc 15:00 cho TASK-071, dữ liệu đã lưu local | **Local notification** | Thiết bị có thể đăng ký reminder trước; không cần server phát sự kiện |
| Server duyệt CV-071 lúc người dùng không mở app | **Push notification** | Máy chủ mới biết sự kiện, cần gửi qua dịch vụ push |
| User đang nhìn màn chi tiết và app nhận status từ API | **In-app state update**, cân nhắc không hiện banner | Người dùng đang có ngữ cảnh, tránh ồn |
| Cần cập nhật dữ liệu nền không hiển thị nội dung | **Background/silent push** khi nền tảng và policy cho phép, hoặc scheduled sync | Đây là gợi ý cơ hội, **không là lời hứa** OS sẽ mở app |

Nếu người dùng đã tắt mọi notification, **ghi chú, nhắc việc trong màn hình và trạng thái duyệt vẫn phải tồn tại** trong local DB/server. Notification không được là cách duy nhất để lưu sự kiện.

## 3. Khái niệm chính: local, push, in-app và silent

### 3.1. Local notification là gì?

**Local notification** là notification do **chính ứng dụng trên thiết bị** tạo hoặc yêu cầu OS lên lịch, thường dựa trên dữ liệu có sẵn local hoặc một sự kiện mà app đang biết. Ứng dụng có thể lên lịch trước khi vào background; hệ thống quyết định hiển thị theo quyền, chế độ tập trung, lịch, pin, chính sách OS và cấu hình.

Ví dụ:

- Nhắc tới giờ thực hiện TASK-071.
- Nhắc người dùng hoàn tất bản nháp đang làm dở, nếu đã consent và không spam.
- Báo một tác vụ user-initiated hoàn tất trên thiết bị khi trường hợp UI cần notification.
- Báo tải một file local đã xong theo workflow và OS rules.

**Không phải local notification nào cũng hoàn toàn offline**: nội dung có thể được tạo từ dữ liệu vừa tải, nhưng việc *phát thông báo* là quyết định/app-side trên thiết bị, không phải một message được push service chuyển tới. Ngược lại, một sự kiện backend không thể trở thành “thông báo local đáng tin” chỉ bằng việc đặt worker kiểm tra server mỗi phút.

### 3.2. Push notification là gì?

**Push notification** là message được **server/hệ thống bên ngoài** gửi đến thiết bị qua dịch vụ push của nền tảng, ví dụ **Firebase Cloud Messaging (FCM)** cho Android và **Apple Push Notification service (APNs)** cho iOS. Với iOS, app/server gửi qua APNs (có thể dùng FCM làm lớp trung gian nếu lựa chọn), không bỏ qua APNs để tự đánh thức iPhone bằng socket tự quản.

Ví dụ:

- Server đổi trạng thái CV-071 thành APPROVED.
- Có bình luận mới trên báo cáo từ đồng nghiệp.
- Một lịch nhóm được cập nhật trên backend, cần thông báo thiết bị liên quan.
- Cảnh báo vận hành có nguồn sự thật ở máy chủ.

**Push không phải “HTTP trực tiếp tới app luôn chạy nền”.** FCM/APNs quản lý định tuyến, lưu/loại message theo policy, ưu tiên và điều kiện mạng. App có thể không được OS khởi chạy, không được cấp quyền hiển thị banner hoặc có message đã hết TTL.

### 3.3. In-app message không phải system notification

Một toast/snackbar/banner khi người dùng đang nhìn màn hình thường là **in-app message**. Nó có thể hợp lý hơn system notification khi không cần thu hút user từ ngoài app. Không nên gửi một local notification chỉ vì một hàm xử lý kết thúc, khiến cùng lúc xuất hiện cả banner hệ thống và snackbar trùng nội dung.

### 3.4. Silent/data push không phải scheduled background job

Push có thể mang **payload dạng dữ liệu** hoặc tín hiệu background update; khi OS cho phép, app có thể được cấp cơ hội xử lý. Tuy nhiên:

- iOS có chính sách `content-available`, background modes, APNs headers/priority và throttling; **silent push không được bảo đảm phân phối hoặc thực thi mỗi lần**.
- Android FCM data messages có thể chịu ảnh hưởng Doze/App Standby, process state, message priority, quota và permission; callback không có nghĩa app được chạy bao lâu tùy ý.
- Không dùng silent push làm **cron chính xác**, bắt app poll backend 24/7 hoặc thay cho dữ liệu outbox bền vững.
- Khi cần dữ liệu mới, app phải **fetch/reconcile với backend** khi có cơ hội, không suy trạng thái cuối chỉ từ một thông điệp có thể cũ.

### 3.5. Notification khác đồng bộ dữ liệu

Ví dụ backend gửi `EV-APPROVED-071` nhưng điện thoại không có mạng:

- Server **vẫn đã phê duyệt** báo cáo.
- Push có thể chờ, bị drop hoặc hết hạn.
- App local vẫn thấy trạng thái cũ cho tới khi nhận/sync lại.
- Khi user mở app, app fetch trạng thái theo auth/version từ backend.
- Nếu push tới muộn sau khi app đã sync trạng thái mới hơn, notification handler không được ghi đè local state bằng event cũ.

**Nguồn sự thật** là backend cho duyệt và local DB cho công việc chưa đồng bộ, không phải banner trên màn hình khóa.

## 4. So sánh local và push theo cùng các tiêu chí

| Tiêu chí | Local notification | Push notification |
|---|---|---|
| Nguồn sự kiện | App/device biết nội dung/sự kiện | Server/hệ thống ngoài biết sự kiện |
| Ai yêu cầu giao message? | App đăng ký trực tiếp với API hệ điều hành | Backend qua FCM/APNs tới OS thiết bị |
| Có thể chuẩn bị khi offline? | **Có** nếu app đã có dữ liệu và API/permission phù hợp | Server gửi được khi server online; thiết bị nhận cần điều kiện nền tảng/mạng |
| Cần device push token? | **Không** | **Có cơ chế định tuyến/token** cho từng installation/target |
| Cần backend? | Không bắt buộc cho nhắc local | Cần server hoặc push provider gửi |
| Phụ thuộc OS notification permission? | Có, theo loại và phiên bản | Có khi muốn **hiển thị**, theo OS và loại notification |
| Lịch chính xác? | Không tự bảo đảm; Android exact alarm và iOS scheduling có chính sách riêng | Không; delivery chịu mạng/FCM/APNs/OS |
| Cập nhật/hủy | Dùng local request ID, notification ID | Không thu hồi chắc chắn message đã hiển thị chỉ bằng server “cancel” |
| Khi app bị kill | Request đã đăng ký có thể tồn tại tùy OS/state; data app có thể mất nếu clear/uninstall | Push có thể được OS quản lý, nhưng delivery/launch handler không được bảo đảm |
| Khi chuyển tài khoản | Hủy/scoping local reminders của A, không mở data A cho B | Token mapping A/B phải update/revoke, route luôn auth |
| Khi user không cấp quyền | App vẫn lưu task; không hứa banner hiện | App vẫn fetch dữ liệu khi mở; không hứa banner hiện |
| Payload nhạy cảm | Không nên ghi chi tiết bí mật trong title/body | Tương tự, thêm rủi ro đi qua push provider |
| Dedupe | Local ID và repository state | Event ID, collapse key khi phù hợp, idempotency trên client/server |
| Nguồn đo thành công | OS registration/status và quan sát notification/UI | Server acceptance, transport evidence và device observation tách biệt |
| Dùng tốt cho | Lời nhắc cá nhân, việc đã biết local | Phê duyệt, bình luận, sự kiện từ server |

**Quy tắc chọn nhanh:** hãy hỏi **“Ai biết sự kiện này đầu tiên và khi nào?”** Nếu người dùng tạo lịch nhắc local, chưa cần server; nếu chỉ backend biết báo cáo vừa được duyệt, một notification đã lên lịch từ trước không thể mang đúng trạng thái mới trừ khi có cơ chế cập nhật/reconcile.

## 5. Sơ đồ đường đi của hai loại notification

### 5.1. Local

```mermaid
flowchart TD
    U["User đặt nhắc TASK-071"] --> DB["Local database: dueAt + owner + reminderId"]
    DB --> APP["App request local schedule"]
    APP --> OS["Android Alarm/Notification APIs hoặc iOS UNUserNotificationCenter"]
    OS --> Q{"Permission, focus, device state, OS policy"}
    Q -->|"Cho hiển thị"| N["Notification trong shade/lock screen"]
    Q -->|"Bị chặn/trì hoãn"| H["Không thể cam kết banner đúng giờ"]
    N --> TAP["User tap → validate account + deep link"]
    TAP --> TASK["Load TASK-071 từ repository"]
```

Ở Android, `NotificationManager.notify()` là cách **đăng ngay** khi app đang có cơ hội chạy; để thông báo vào thời điểm tương lai cần một cơ chế thời gian/OS scheduling phù hợp, **không có** API `notifyAt(...)` phổ quát trên NotificationManager. iOS `UNUserNotificationCenter.add(request)` có trigger cho lịch tương lai; vẫn chịu authorization/focus/policy.

### 5.2. Push

```mermaid
flowchart TD
    ADMIN["Manager duyệt CV-071"] --> API["Backend commit APPROVED"]
    API --> EVT["Persist domain event EV-APPROVED-071"]
    EVT --> DISP["Push dispatcher tìm installation subscriptions"]
    DISP --> PNS["FCM / APNs"]
    PNS --> OS["OS quản lý delivery/display"]
    OS -->|shown| N["Notification nếu được phép"]
    OS -->|delayed/dropped| NO["Không có banner bảo đảm"]
    N --> TAP["User tap → app/auth/deep link"]
    TAP --> GET["API fetch CV-071 và kiểm tra owner/version"]
    GET --> UI["UI hiển thị trạng thái xác thực"]
```

Một notification bị drop **không được làm mất sự kiện APPROVED** vì event đã được persist backend trước push. Nếu UI sau khi mở app không thấy APPROVED, phải kiểm tra fetch/version/data flow, không chỉ “có nhận push không?”.

## 6. Mốc thành công của notification cần tách riêng

### 6.1. Local lifecycle

```text
Local task saved
  -> OS scheduling request submitted
  -> OS accepted / pending request exists
  -> Trigger conditions/time reached
  -> OS may present / suppress / delay
  -> User may see
  -> User may tap
  -> App authorizes and opens current task
```

Chỉ có bằng chứng “pending request exists” **không chứng minh** banner xuất hiện, và một notification có banner **không chứng minh** user bấm vào. Nếu user đã hoàn thành TASK-071 trước dueAt, app nên hủy nhắc và thông báo đã hiện theo chính sách, nhưng vẫn phải xử lý trường hợp lệnh hủy và trigger xảy ra gần đồng thời.

### 6.2. Push lifecycle

```text
Server transaction committed
  -> Push event queued
  -> Provider (FCM/APNs) accepted request
  -> Provider/OS attempt delivery
  -> Notification may be delivered/presented or suppressed
  -> User may see/tap
  -> App fetches authenticated current data
```

**FCM message ID/APNs HTTP 200 không phải bằng chứng người dùng đã nhìn thấy notification.** Provider acceptance, thiết bị nhận, OS display, tap và business read receipts là những lớp metric khác nhau. Analytics của push delivery/open có thể thiếu dữ liệu do consent, platform, trạng thái offline và privacy settings.

## 7. Android: nền tảng của local notification

Android có các khái niệm cần tách:

- **NotificationManager/NotificationCompat:** xây và đăng notification **khi app đang thực thi**.
- **Notification channel** (Android 8.0/API 26+): phân loại độ quan trọng, âm thanh, hành vi theo kênh; người dùng có quyền thay đổi thiết lập kênh.
- **POST_NOTIFICATIONS** (Android 13/API 33+ với target phù hợp): runtime permission cho phần lớn notification không thuộc ngoại lệ được OS quy định. Trạng thái cấp phép của app không thay thế quyền tắt từng channel.
- **AlarmManager:** một trong các cách nhờ OS đánh dấu thời điểm tương lai; **inexact** và **exact alarms** khác điều kiện/policy.
- **WorkManager/JobScheduler:** cơ chế tác vụ nền có thể trì hoãn; **không phải** đồng hồ thông báo chính xác cho mọi mốc phút.
- **PendingIntent:** cho OS biết thao tác sẽ thực hiện khi alarm/tap; cần flag/mutability phù hợp và kiểm soát extras, tránh deep-link injection.

### 7.1. Tạo channel có ý nghĩa

Ví dụ ứng dụng tách **Nhắc việc** khỏi **Cập nhật báo cáo**:

| Channel ID | Loại nội dung | Mục đích |
|---|---|---|
| `task_reminders` | Local reminder cho việc người dùng chủ động đặt | Người dùng có thể điều chỉnh hoặc tắt loại nhắc |
| `report_updates` | Thông báo phê duyệt/bình luận được push hoặc hiển thị local | Người dùng có thể chọn loại cập nhật muốn nhận |
| `ongoing_uploads` | Trạng thái upload cần user-visible khi OS/workflow yêu cầu | Không dùng làm kênh marketing, tuân thủ rules riêng |

**Channel ID là định danh ổn định**: sau khi tạo, một số thuộc tính hành vi như importance thường do user/OS kiểm soát; app không nên tạo một ID mới để âm thầm vượt thiết lập tắt thông báo. Hãy xác định channel policy từ thiết kế sản phẩm.

```kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

object NoteNotificationChannels {
    const val REMINDERS = "task_reminders"
    const val REPORTS = "report_updates"
}

fun createNoteChannels(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
    val manager = context.getSystemService(
        NotificationManager::class.java
    )
    val reminders = NotificationChannel(
        NoteNotificationChannels.REMINDERS,
        "Nhắc công việc",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        description = "Nhắc theo thời điểm bạn đã chọn."
    }
    val reports = NotificationChannel(
        NoteNotificationChannels.REPORTS,
        "Cập nhật báo cáo",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        description = "Tin về kết quả duyệt và bình luận."
    }
    manager.createNotificationChannels(listOf(reminders, reports))
}
```

Trên Android 8+, **mỗi notification phải chỉ định channel hợp lệ** nếu thuộc kênh thông thường; nếu không sẽ không được trình bày như kỳ vọng. Với API cũ, channel không tồn tại, việc builder/importance có semantics khác theo OS. Code cần có small icon resource hợp lệ và versioned dependencies thực tế; ví dụ ở đây chỉ tạo channel.

### 7.2. Quyền POST_NOTIFICATIONS: hỏi đúng lúc và xử lý từ chối

Trên các phiên bản Android yêu cầu runtime notification permission, kiểm tra ở thời điểm phù hợp và **giải thích lợi ích** khi người dùng bật nhắc hoặc cập nhật; không buộc cấp quyền mới cho lưu ghi chú. Một UI Activity/Fragment có thể dùng Activity Result API:

```kotlin
import android.Manifest
import android.os.Build
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class NotificationPermissionActivity : ComponentActivity() {
    private val requestPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        // Update UI preference; do NOT treat false as Save failure.
        // User can still edit task and see due date inside app.
        showNotificationPreferenceResult(granted)
    }

    private fun showNotificationPreferenceResult(granted: Boolean) {
        // App-specific UI implementation.
    }

    fun askForReminderPermissionAfterUserOptIn() {
        if (Build.VERSION.SDK_INT >= 33) {
            requestPermission.launch(
                Manifest.permission.POST_NOTIFICATIONS
            )
        } else {
            showNotificationPreferenceResult(true)
        }
    }
}
```

**Mã minh họa không đồng nghĩa việc chạy Android dưới API 33 chắc chắn mọi thông báo sẽ hiển thị.** User có thể tắt app/channel, bật DND, device policy hạn chế hoặc notification bị OS điều phối. Đoạn code cũng **chưa** khai báo permission trong Manifest, chưa kiểm tra shouldShowRequestPermissionRationale/Settings, chưa xử lý Android 13 upgrade/target nuances; chúng thuộc implementation thực theo SDK phiên bản hỗ trợ. Không spam prompt khi user đã từ chối; app vẫn lưu `TASK-071` dù không có banner.

### 7.3. Đăng một local notification ngay khi cần

Giả sử app đã biết TASK-071 tới hạn và đang có cơ hội chạy:

```kotlin
import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun showTaskDueNotification(
    context: Context,
    taskId: String,
    notificationId: Int,
    requestCode: Int
) {
    val intent = Intent(context, TaskDetailActivity::class.java)
        .putExtra("taskId", taskId)
        .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP)
    val action = PendingIntent.getActivity(
        context,
        requestCode,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )

    val notification = NotificationCompat.Builder(
        context,
        NoteNotificationChannels.REMINDERS
    )
        .setSmallIcon(R.drawable.ic_notification_note)
        .setContentTitle("Đến giờ kiểm tra công việc")
        .setContentText("Mở Nhật ký để xem nội dung.")
        .setContentIntent(action)
        .setAutoCancel(true)
        .setPriority(NotificationCompat.PRIORITY_DEFAULT)
        .build()

    val canNotify = Build.VERSION.SDK_INT < 33 ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    if (canNotify &&
        NotificationManagerCompat.from(context)
            .areNotificationsEnabled()) {
        NotificationManagerCompat.from(context)
            .notify(notificationId, notification)
    }
}
```

**Cần bổ sung trước khi compile:** định nghĩa `TaskDetailActivity` và icon `R.drawable.ic_notification_note`, khai báo channel/permission/Manifest, import dependencies. `taskId` là opaque ID của bản ghi, **không tự là bằng chứng user có quyền đọc**. Activity khi được mở phải xác nhận **phiên tài khoản và quyền truy cập hiện tại** trước khi fetch hoặc hiển thị Task.

`setAutoCancel(true)` chỉ yêu cầu OS xóa notification khi user chọn vào, không tự đánh dấu công việc đã hoàn thành. Với local reminder ở 15:00, nội dung notification cũng không nên tự tiết lộ địa điểm/khách hàng trên màn hình khóa nếu policy không cho.

### 7.4. Tại sao NotificationManager.notify không lập lịch cho tương lai?

Hàm `notify()` cố đăng notification tại thời điểm mã được gọi. Nếu user lập nhắc 15:00 lúc 10:00 rồi app đóng:

- Một coroutine `delay(5.hours)` trong Activity **không bền** qua process death/background restrictions.
- Một `WorkManager.setInitialDelay(5.hours)` không có nghĩa OS chắc chắn gọi worker đúng 15:00.
- Nếu reminder là lịch người dùng có yêu cầu thời điểm, cần đánh giá AlarmManager exact/inexact, quyền/policy tương ứng, đồng thời mô tả hạn chế.
- Dùng Android platform APIs và quyền/notification settings, không chọn cách vòng lặp đánh thức app mỗi phút.

### 7.5. Ví dụ AlarmManager inexact cho lời nhắc cho phép trễ

Một lời nhắc không cần độ chính xác tuyệt đối có thể dùng inexact alarm khi chính sách sản phẩm cho phép:

```kotlin
import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent

fun scheduleInexactTaskReminder(
    context: Context,
    taskId: String,
    triggerAtEpochMillis: Long,
    requestCode: Int
) {
    val alarm = context.getSystemService(
        Context.ALARM_SERVICE
    ) as AlarmManager
    val intent = Intent(context, DueTaskReceiver::class.java)
        .putExtra("taskId", taskId)
    val pending = PendingIntent.getBroadcast(
        context,
        requestCode,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
    alarm.set(
        AlarmManager.RTC_WAKEUP,
        triggerAtEpochMillis,
        pending
    )
}
```

Với `set()`, **không có cam kết chạy chính xác thời điểm** trên Android hiện đại; hệ điều hành có thể batch/defer, đặc biệt trong Doze. Một `RTC_WAKEUP` vẫn là yêu cầu bị OS/power policy điều tiết, không phải quyền thực thi code vô hạn. Nếu sản phẩm thật sự đòi exact alarms, phải kiểm tra sự phù hợp, yêu cầu access như `SCHEDULE_EXACT_ALARM` theo version/target, API availability và chính sách phân phối app; không tự xin exact alarm privilege cho mọi loại thông báo.

**Receiver chưa được viết/đăng ký trong ví dụ.** Khi alarm đến, nó cần load TASK-071 từ repository, kiểm tra state/dueAt/account và quyền notification, rồi gọi `showTaskDueNotification()`. Không tin hoàn toàn extras vì một lịch nhắc có thể đã bị user sửa, hoàn tất hoặc chuyển account trước thời điểm trigger.

### 7.6. Lịch nhắc có thể thay đổi hoặc hủy

Khi user đổi từ 15:00 sang 16:00:

1. Lưu dueAt mới và revision cho task trong local DB.
2. Hủy/ghi đè PendingIntent dựa trên **stable task reminder key/requestCode** theo policy.
3. Đăng lịch mới qua OS API.
4. Khi receiver được gọi, load revision/dueAt hiện hành và bỏ alarm cũ nếu không còn hợp lệ.
5. Hủy notification đã hiển thị nếu người dùng hoàn thành/hủy task, tùy UX policy.

**PendingIntent identity** không dựa vào mọi giá trị extra; dùng requestCode/Intent identity ổn định với cách quản lý ID tránh va chạm giữa các task và tài khoản. Với user A logout/B login, phải cancel các reminder A theo chính sách hoặc bảo đảm receiver/router không hiển thị nội dung A dưới tài khoản B.

### 7.7. Reboot, force-stop, app update

AlarmManager alarms thông thường không được bảo đảm sống qua **reboot**; nếu sản phẩm muốn có nhắc sau khởi động, thiết kế cơ chế đăng ký lại dựa trên DB trong phạm vi OS cho phép (ví dụ boot receiver với permission/case thích hợp). User force-stop/clear data/uninstall và OS restrictions có semantics khác; **không hứa** reminder tiếp tục qua mọi tình huống. Cần test theo Android API/target và OEM.

Một ứng dụng không được dùng boot receiver để chạy logic/đánh thức tùy tiện ngoài mục đích. Nếu có nhiều task, re-register cần batching và kiểm tra hạn quá khứ; không gửi hàng loạt 100 lời nhắc cũ ngay khi máy bật nếu chính sách không cho.

## 8. iOS: UNUserNotificationCenter cho local notification

iOS có `UserNotifications` framework. App dùng `UNUserNotificationCenter` để yêu cầu quyền, tạo content, trigger, lấy pending/delivered requests và hủy. **UNUserNotificationCenter cũng được dùng để xử lý tương tác với remote notifications đã được OS phân phối**, nhưng **nguồn tạo** local request và APNs push vẫn khác nhau.

### 8.1. Xin quyền thông báo theo mục đích

App cần xin authorization cho các dạng presentation phù hợp như alert, sound và badge. Các trạng thái có thể bao gồm notDetermined, denied, authorized, provisional, ephemeral trong trường hợp hỗ trợ.

```swift
import Foundation
import UserNotifications

func requestReminderAuthorization() async -> Bool {
    let center = UNUserNotificationCenter.current()
    do {
        return try await center.requestAuthorization(
            options: [.alert, .sound, .badge]
        )
    } catch {
        // UI can still save the task without notification rights.
        return false
    }
}

func currentNotificationSettings() async -> UNNotificationSettings {
    await UNUserNotificationCenter.current().notificationSettings()
}
```

**Không gọi hàm request permission một cách vô điều kiện mỗi lần app launch.** User có thể muốn tạo task mà không muốn nhận nhắc; giải thích tác dụng trước và xin quyền khi họ chọn tính năng. Việc hàm trả false không được làm fail lưu ghi chú. Ngay cả khi authorization là authorized, Focus, Scheduled Summary, app settings, loại notification và policy OS có thể làm nội dung không được hiển thị như người lập trình hình dung.

### 8.2. Tạo một local notification sau 60 giây để kiểm tra trong lab

```swift
import Foundation
import UserNotifications

enum ReminderScheduleError: Error {
    case invalidInterval
}

func scheduleDemoLocalReminder(
    taskId: String,
    after seconds: TimeInterval
) async throws {
    guard seconds >= 1, seconds.isFinite else {
        throw ReminderScheduleError.invalidInterval
    }

    let content = UNMutableNotificationContent()
    content.title = "Nhắc công việc"
    content.body = "Mở Nhật ký để xem nội dung."
    content.sound = .default
    content.userInfo = [
        "kind": "task_reminder",
        "taskId": taskId
    ]

    let trigger = UNTimeIntervalNotificationTrigger(
        timeInterval: seconds,
        repeats: false
    )
    let request = UNNotificationRequest(
        identifier: "reminder-" + taskId,
        content: content,
        trigger: trigger
    )
    try await UNUserNotificationCenter.current().add(request)
}
```

**Các giới hạn cần nhớ:** ví dụ là một reminder thử nghiệm với interval tương đối. Nó chưa kiểm authorization/settings, timezone, owner/account generation, lịch công việc lâu dài hoặc lifecycle backup. `add(request)` thành công nghĩa request được hệ thống nhận theo API, **không bảo đảm** notification đã xuất hiện, user đã thấy, hay app được chạy lại lúc trigger. Tránh đặt secret hoặc mô tả khách hàng vào `userInfo`/title/body.

### 8.3. Lên lịch theo giờ/ngày lịch

Một reminder “15:00 ngày 20 tháng 12” cần định nghĩa **timezone** và loại thời gian mong muốn. Có thể dùng `UNCalendarNotificationTrigger` với `DateComponents`:

```swift
import Foundation
import UserNotifications

func scheduleOneTimeCalendarReminder(
    identifier: String,
    taskId: String,
    year: Int,
    month: Int,
    day: Int,
    hour: Int,
    minute: Int,
    timeZone: TimeZone
) async throws {
    var components = DateComponents()
    components.calendar = Calendar(identifier: .gregorian)
    components.timeZone = timeZone
    components.year = year
    components.month = month
    components.day = day
    components.hour = hour
    components.minute = minute

    let trigger = UNCalendarNotificationTrigger(
        dateMatching: components,
        repeats: false
    )
    let content = UNMutableNotificationContent()
    content.title = "Đến giờ làm công việc"
    content.body = "Nhấn để xem kế hoạch trong ứng dụng."
    content.userInfo = [
        "kind": "task_reminder",
        "taskId": taskId
    ]
    let request = UNNotificationRequest(
        identifier: identifier,
        content: content,
        trigger: trigger
    )
    try await UNUserNotificationCenter.current().add(request)
}
```

**Lưu ý DST/timezone:** ví dụ xây request từ calendar components được cho là một ngày/giờ hợp lệ. Trong một số múi giờ có daylight saving, giờ cục bộ như 02:30 **có thể không tồn tại** hoặc **xuất hiện hai lần**; cần chọn policy cho gap/overlap và validate trước khi đăng lịch. Một lịch “15:00 theo nơi làm việc” khác với “15:00 theo múi giờ hiện tại của điện thoại khi user đi công tác”. OS có thể điều phối delivery theo policy, nên cả khi thời gian calendar đúng vẫn không hứa banner xuất hiện ngay ở phút đó.

### 8.4. Lấy và hủy các request liên quan

```swift
import UserNotifications

func pendingNotificationIdentifiers() async -> [String] {
    let requests = await UNUserNotificationCenter.current()
        .pendingNotificationRequests()
    return requests.map(\.identifier)
}

func cancelTaskReminder(taskId: String) {
    let id = "reminder-" + taskId
    let center = UNUserNotificationCenter.current()
    center.removePendingNotificationRequests(
        withIdentifiers: [id]
    )
    center.removeDeliveredNotifications(
        withIdentifiers: [id]
    )
}
```

Với update reminder, dùng stable identifier và xóa/thay request theo policy, nhưng **đừng dựa chỉ trên pending requests để biết task đã được lưu**: nguồn sự thật vẫn là repository. Hệ thống có thể đã giao notification và request không còn pending; nếu task được hoàn tất, app cần cập nhật repository và dọn delivered notification phù hợp.

### 8.5. UNUserNotificationCenterDelegate khi app đang mở

Khi app đang foreground, mặc định việc hiển thị remote/local notification có semantics khác background. Một delegate có thể chọn present banner/sound/list theo UX policy, hoặc cập nhật màn hình hiện tại thay vì làm phiền:

```swift
import Foundation
import UserNotifications

final class NoteNotificationDelegate:
    NSObject, UNUserNotificationCenterDelegate {

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification
    ) async -> UNNotificationPresentationOptions {
        // Policy example: no system banner while viewing task details.
        // Real app checks safe current route/state and user preference.
        return []
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse
    ) async {
        let payload = response.notification.request.content.userInfo
        // Hand over only opaque identifiers to a validated router.
        // Do not display private content directly from userInfo.
        guard let taskId = payload["taskId"] as? String else { return }
        await routeToTaskAfterAuth(taskId: taskId)
    }

    private func routeToTaskAfterAuth(
        taskId: String
    ) async {
        // Implement in application coordinator:
        // validate account, query repository, select safe UI route.
    }
}
```

Ứng dụng thực cần giữ delegate sống đủ lâu và gắn vào `UNUserNotificationCenter.current().delegate` theo lifecycle trước khi xử lý tương tác; đoạn code chỉ là khung. Không giả định mọi notification có field `taskId`: push duyệt CV-071 có thể mang `reportId` và route khác. Với Swift compiler concurrency mới, kiểm tra annotation/actor isolation theo deployment SDK; mã mẫu chưa phải build hoàn chỉnh.

### 8.6. Critical alerts, time-sensitive và summary không phải công cụ vượt quyền

Apple hỗ trợ những mức/cơ chế presentation đặc thù (như provisional authorization, time-sensitive hoặc critical alerts trong điều kiện được phép). **Không dùng sai loại ưu tiên** để bỏ qua Focus và ép hiện quảng cáo/nhắc thông thường. Critical alerts có điều kiện entitlement/review theo platform, không phải cờ tự bật cho mọi ứng dụng. Một công việc bảo trì thông thường không được mặc định mang tính khẩn cấp an toàn chỉ để hiển thị banner.

## 9. Android và iOS: so sánh khi app ở các trạng thái vòng đời

| Trạng thái ứng dụng | Android local | Android push qua FCM | iOS local | iOS remote qua APNs |
|---|---|---|---|---|
| Foreground | App có thể `notify()`; UI có thể chọn in-app | Message callback/display phụ thuộc loại payload/config | UNCenter delegate quyết định foreground presentation theo policy | UNCenter delegate có thể điều phối foreground UI |
| Background | Alarm/scheduler có thể đưa local notification theo quyền/policy | OS/FCM có thể trình bày hoặc callback được cấp tùy message type | Request đã đăng ký có thể được OS xử lý | APNs/OS có thể present nếu có quyền và hợp lệ |
| Process không tồn tại | Local request vẫn phụ thuộc OS và loại đăng ký; không có coroutine sống | Một số notification messages có thể được OS xử lý; không bảo đảm app code chạy | Request đã đăng ký với OS không phụ thuộc việc Swift View đang sống | OS tiếp nhận remote notification theo chính sách, không bắt buộc mở app |
| User force-stop/force-quit | Android có giới hạn mạnh về launch/delivery cho app bị force-stop | Không hứa FCM đánh thức app đang force-stopped | iOS vẫn có semantics presentation tùy loại request, không hứa background app execution | Không hứa silent push khởi chạy app sau user force-quit |
| Không có network | Đã đặt request local có thể còn cơ hội hiển thị | Không bảo đảm nhận push mới | Đã đặt local request có thể hiển thị theo OS | Không bảo đảm nhận remote mới |
| User tắt notifications | Core task vẫn lưu; banner có thể bị chặn | Data sync có đường khác; không hứa display | Local task vẫn lưu | Remote event còn trên server; không hứa display |

**Bảng mô tả giới hạn**, không phải danh sách đảm bảo trên mọi Android OEM/iOS version. Kiểm thử bằng **thiết bị thật** trên OS/target được hỗ trợ; emulator/simulator hữu ích cho reducer, route, UI nhưng không đại diện toàn bộ notification scheduling/push delivery trong điều kiện thực tế.

## 10. Timezone, daylight saving và lịch nhắc

### 10.1. Hai cách hiểu của “15:00”

Người dùng đặt nhắc TASK-071 vào **15:00** có thể có hai yêu cầu khác:

- **Thời điểm tuyệt đối:** 15:00 ngày cụ thể ở timezone của công việc/địa điểm, lưu thành UTC instant và timezone gốc để hiển thị. Khi đi sang quốc gia khác, trigger vẫn gắn cùng instant.
- **Giờ cục bộ lặp:** “mỗi ngày lúc 15:00 ở bất cứ nơi nào tôi đang ở” — chuyển timezone có thể đổi absolute instant mỗi ngày.

Nếu không ghi yêu cầu này, app có thể bắn lời nhắc khi user bay qua múi giờ khác, hoặc bỏ lỡ một ngày DST. **Không chỉ lưu chuỗi “15:00” rồi suy từ đồng hồ máy hiện tại** nếu deadline có nghĩa theo văn phòng/địa điểm cụ thể.

### 10.2. Một mô hình dữ liệu cho reminder

```text
Reminder {
  reminderId: "reminder-task-071"
  accountScope: "test-A"
  taskId: "TASK-071"
  scheduleKind: ONE_SHOT_INSTANT | REPEATING_LOCAL_TIME
  dueInstantUtc: optional UTC timestamp for one-shot
  localTime: optional "15:00"
  calendar/timeZoneId: optional IANA or platform-compatible zone
  lastKnownTaskRevision: opaque
  notificationTitleTemplate: non-sensitive
  state: ACTIVE | CANCELLED | COMPLETED
}
```

Với repeating reminder, cần định nghĩa DST gap/overlap, ngày nghỉ và khi user đổi timezone. Với one-shot, cần kiểm clock thay đổi, app restarts và OS restrictions. Khi user hoàn tất TASK-071 trước hạn, repository ghi `COMPLETED` và lệnh hủy chỉ là **phản ánh** trạng thái; nếu một alarm cũ vẫn đến, handler phải load task state và bỏ qua.

### 10.3. Không biến local alarm thành “scheduling backend”

Một số thiết bị/hệ điều hành có khả năng hiển thị notification đã đăng ký mà app không chạy ngay lúc đó; tuy nhiên điều này không đồng nghĩa có thể chạy thuật toán truy vấn server trong callback chính xác 15:00. Nếu cần backend thực hiện một hành động theo hạn chót (phê duyệt/quy đổi đơn hàng), hãy đưa logic đó vào **backend scheduler** khi dữ liệu đã có trên server. Local reminder chỉ là phương tiện báo người dùng.

### 10.4. Test chỉnh giờ và đổi timezone

Ít nhất chạy:

1. Đặt nhắc one-shot, thoát app, đổi timezone thiết bị; kiểm việc hiển thị theo instant hay giờ local đúng hợp đồng.
2. Đặt lặp mỗi ngày, di chuyển timezone; không tạo hai request trùng hoặc bỏ nhắc không giải thích.
3. Giả lập DST forward/backward với calendar test fixture; quyết định rõ đối với giờ không tồn tại/lặp.
4. Đổi dueAt trước giờ trigger; alarm/notification cũ phải không mở dữ liệu obsolete.
5. User hoàn thành task lúc 14:59, alarm gần 15:00: không gửi lời nhắc làm việc đã xong nếu handler có thể xác minh.
6. User tắt quyền notification hoặc channel giữa đăng ký và trigger; app giữ task và phản ánh trạng thái permission khi mở lại.

Không cần đặt thời gian thật của máy cá nhân vào quá khứ/tiến tương lai một cách nguy hiểm nếu có thể dùng fake clock ở unit test; device test cần ghi rõ setup và phục hồi lại cấu hình.

## 11. Push notification: đường đi qua backend, FCM và APNs

Push có ba hệ thống riêng cần phối hợp:

1. **Backend nghiệp vụ**: xác nhận sự kiện, tìm những tài khoản/installation được phép biết, tạo event ID và nội dung thông báo tối thiểu.
2. **Dịch vụ push**: FCM/APNs nhận request, định tuyến theo registration token/APNs device token, áp TTL/priority/quota và policy.
3. **Thiết bị/OS + ứng dụng**: quyết định delivery/presentation/callback, người dùng có thể mở/tắt, app fetch lại dữ liệu từ backend khi có quyền.

Không gửi FCM/APNs message trực tiếp bằng secret từ ứng dụng di động. **Server credentials/APNs signing keys/FCM service-account credentials thuộc backend được bảo vệ**, không nhúng trong APK/IPA. Token đích dùng định tuyến push **không phải mật khẩu của người dùng** nhưng vẫn cần bảo vệ và kiểm soát vì có thể liên kết installation với account.

### 11.1. Chuỗi sự kiện duyệt báo cáo

```text
Manager confirms approval of CV-071
  -> backend transaction:
       CV-071.status = APPROVED, revision = 14
       Event EV-APPROVED-071 persisted in server outbox
  -> push dispatcher selects authorized account A installations
  -> send to FCM (Android) or APNs (iOS)
  -> provider may accept request and return message identifier
  -> OS may deliver/present according to permissions/settings/policy
  -> user taps notification (optional)
  -> app checks current account + fetches CV-071 latest revision
  -> UI shows APPROVED from backend, not trusted push body
```

Backend transaction nên ghi **domain change và push intent** có cơ chế đáng tin như transactional outbox. Nếu backend commit APPROVED rồi chết trước khi gửi push, sự kiện vẫn nằm trong outbox cho dispatcher retry; nhưng **không nên rollback approval** chỉ vì push provider đang lỗi. Độ tin cậy của **nghiệp vụ** và **đường báo tin** là hai bài toán riêng.

### 11.2. Chọn FCM hay APNs theo nền tảng

| Phần | Android | iOS |
|---|---|---|
| Dịch vụ nền tảng | FCM là lựa chọn phổ biến trên thiết bị dùng Google Play services, theo môi trường phân phối | APNs là dịch vụ Apple cho remote notifications |
| Client registration | FirebaseMessaging SDK có registration token, callback cập nhật | UIApplication/APNs registration trả device token; nếu dùng FCM SDK trên iOS còn có FCM token mapping |
| Server send | FCM HTTP v1/Admin SDK qua credentials server | APNs HTTP/2 provider API + token-based/certificate auth; hoặc FCM làm gateway tùy kiến trúc |
| Khi không có dịch vụ cần thiết | Cần có fallback/giới hạn sản phẩm cụ thể, không giả định mọi Android đều có GMS | Không tự thiết kế socket thay APNs để “push tức thời” trong nền |
| Message với content hiển thị | Notification payload/Android notification configuration | APNs `aps.alert` và headers hợp lệ |
| Data/background message | Data payload và ưu tiên phù hợp, callback subject to OS | Content-available với headers/entitlements/policy phù hợp; không bảo đảm background execution |

**FCM trên iOS không loại bỏ APNs**. Khi app dùng Firebase Messaging, APNs vẫn là nền tảng vận chuyển notification tới thiết bị Apple; FCM cung cấp registration/routing layer và cấu hình cần liên kết APNs token. Trong dự án thật, quyết định dùng một provider thống nhất hay gửi APNs trực tiếp phụ thuộc năng lực backend, bảo mật và vận hành.

### 11.3. Provider accepted không là delivered

| Mốc | Ai biết? | Không được suy |
|---|---|---|
| Server event committed | Backend nghiệp vụ | Thiết bị đã biết |
| FCM/APNs send accepted | Provider/backend gửi | OS đã hiển thị banner |
| Transport delivery metric (nếu có) | Provider/SDK/telemetry phù hợp | Người dùng đã nhìn thấy nội dung |
| OS presentation | Thiết bị, tùy API/diagnostic | User đã mở/đã đọc |
| Notification tap | App xử lý response/intent khi được mở | Người dùng đã hiểu/hoàn tất việc |
| API state fetched | App/backend | Notification phải được hiển thị mới cập nhật được |
| Business read acknowledgment | Hệ thống nghiệp vụ nếu có action thật | Tương đương push delivery receipt |

Nếu application muốn KPI “bao nhiêu người đã đọc thông báo”, phải định nghĩa **đọc** như một hành động có consent/logic rõ, không coi số FCM requests là lượt đọc. Người dùng có thể mở app trực tiếp thay vì nhấn notification; notification có thể nằm trong scheduled summary lâu sau khi event xảy ra.

## 12. Thiết bị, installation và token quản lý đúng owner

### 12.1. Push token có thể đổi

Token định tuyến không phải định danh cố định vĩnh viễn:

- Firebase registration token có thể được tạo mới/đổi vì reinstall, restore, SDK/installation lifecycle hoặc các điều kiện khác.
- APNs device token có thể thay đổi; app nên gửi bản cập nhật lên backend theo các callback registration.
- Một tài khoản có thể dùng **nhiều thiết bị**, mỗi installation có token khác nhau.
- Một thiết bị có thể đổi **A → B** qua logout/login; token vẫn thuộc app installation, không tự bảo đảm liên kết tới A.
- Token cũ có thể bị push provider báo invalid/unregistered; backend cần xóa/vô hiệu hóa mapping qua error handling.
- Một installation có thể bật/tắt loại notification hoặc revoke permission; lựa chọn trong app và OS cần được phản ánh, nhưng server không được suy permission local luôn biết chính xác.

### 12.2. Một registry cho backend

```text
DeviceInstallation {
  installationId: opaque UUID
  accountScope: account/tenant currently subscribed
  platform: ANDROID | IOS
  provider: FCM | APNS
  providerTokenEncryptedOrProtected: opaque
  appBuild, osVersion: optional and minimized
  notificationPreferences: types opted in
  tokenUpdatedAt: server timestamp
  active: true/false
  lastProviderError: sanitized enum
}
```

Đây là schema **minh họa**, không phải hợp đồng bắt buộc. Giữ token trong storage server được kiểm soát; không in token vào analytics, logs, crash reports hoặc URL query. Cần **đăng ký/hủy đăng ký có auth đúng account**, backend kiểm tra người gọi sở hữu installation identity theo cơ chế an toàn. Không chấp nhận request tùy ý “gắn token của B vào account A” chỉ từ client-provided user ID.

### 12.3. Logout và đổi tài khoản

Tình huống: A đã login, installation token có thể nhận sự kiện duyệt của A. A logout và B login:

1. App invalidate/rebind subscription của installation trên backend theo policy, không tự coi token đã đổi.
2. App hủy local reminder của A hoặc giữ riêng nhưng **không tiết lộ nội dung A** trong phiên B.
3. Server không gửi event nhạy cảm của A tới mapping hiện đang dành cho B.
4. Push A đã nằm trong queue/OS có thể tới muộn; OS notification preview nên **không chứa PII**. App router xác minh auth/account khi user tap.
5. B không được đọc CV-071/A chỉ vì `reportId` xuất hiện trong payload của một notification cũ.
6. Khi B login, token mapping/subscribe được cập nhật theo account B, có audit/rotation phù hợp.

**Không có cách “thu hồi chắc chắn” mọi push đã được OS/provider xếp hàng hoặc đã hiển thị** chỉ bằng một request backend. Vì vậy cần nội dung hiển thị tối thiểu, expiry/TTL phù hợp, logic authorization tại tap và cơ chế dọn notification local khi logout.

### 12.4. Token không dùng làm authentication

Khi app nhận push có `reportId=CV-071`, token chỉ giúp gửi message đến installation. **Không** cho phép mở báo cáo mà không cần phiên hợp lệ, không tin payload `accountId` là quyền truy cập. Backend vẫn kiểm tra auth token hợp lệ, role/tenant/note owner/version khi API fetch dữ liệu.

## 13. Android: nhận remote notifications qua Firebase Messaging

### 13.1. Khác biệt notification và data message

Trong FCM, behavior phụ thuộc **message shape**, app state, OS version, Android notification channel và SDK:

- **Notification message** có title/body để hệ thống/SDK trình bày theo ngữ cảnh, đặc biệt khi app background; không luôn đi qua callback `onMessageReceived` như foreground.
- **Data message** cung cấp key/value để app xử lý khi callback được OS/FCM cấp; **không bảo đảm callback được gọi ngay** ở mọi trạng thái nền.
- **Mixed notification + data** có thể mang payload hỗn hợp; dữ liệu tap có thể được đưa qua launcher intent theo đường SDK/platform, phải test đúng background/foreground.
- Message priority/TTL/collapse không biến callback nền thành guaranteed worker và có quota/điều kiện.

Vì vậy **không viết app mà mọi business state phụ thuộc callback push được gọi đúng một lần**. Business state phải được fetch từ backend/repository khi có cơ hội và khi người dùng mở app.

### 13.2. Kotlin FirebaseMessagingService: handler mỏng và token refresh

```kotlin
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

class NoteMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        super.onNewToken(token)
        // Request safe registration via an authenticated repository,
        // after account/session checks. Do not log raw token.
        NotificationTokenRegistry.enqueueRegistration(
            applicationContext,
            token
        )
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)
        val kind = message.data["kind"] ?: return
        val eventId = message.data["eventId"] ?: return

        when (kind) {
            "report_approved" -> {
                val reportId = message.data["reportId"] ?: return
                // Fast and bounded. Persist a hint; do not trust event
                // body as a full authorization/DB state transition.
                IncomingPushRouter.acceptHint(
                    context = applicationContext,
                    eventId = eventId,
                    reportId = reportId
                )
            }
            else -> return
        }
    }
}
```

**`NotificationTokenRegistry` và `IncomingPushRouter` là giao diện do app phải tự triển khai**; đây là một skeleton, chưa gồm Firebase configuration/dependencies, Manifest service entry, auth, background test hoặc notification channel. Handler không nên chạy network kéo dài, giải mã media, ghi file lớn hay tự bật service không phù hợp trong callback; khi cần xử lý thêm, lưu hint và đặt deferred work theo OS policy, đồng thời bảo đảm có reconciliation khi callback không đến.

**Đặc biệt:** nhận `report_approved` không đồng nghĩa trạng thái của CV-071 trong DB đã có revision mới hợp lệ; app dùng event ID để dedupe **hint** và fetch server state khi có auth/mạng. Nếu message chứa PII/title bí mật, log crash hoặc OS preview có thể tiết lộ; hãy thiết kế payload nhỏ.

### 13.3. Notification được FCM/OS hiển thị có thể không gọi callback

Không dùng mô hình:

```text
Push arrives -> onMessageReceived always runs
    -> I always call notify()
    -> I always get a single visible banner
```

Với một số notification payload khi app background, SDK/OS có thể xử lý UI presentation mà không đi qua code như mong đợi; app tự gọi notify có thể gây **double banner** khi mixed handling không đúng. Test **notification-only, data-only, mixed** trên ít nhất các trạng thái foreground, background, process not running và notification permission denied theo platform/SDK.

### 13.4. Android notification click phải kiểm tra intent

Nếu từ push user nhấn vào một notification báo CV-071:

- Intent chỉ mang opaque `eventId/reportId`, không đặt content/role giả.
- Activity/router mở an toàn theo auth session hiện tại.
- Nếu user chưa đăng nhập, hiển thị login rồi **re-resolve** tài nguyên theo token/account mới; không chuyển thẳng tới nội dung nhạy cảm từ extras.
- Nếu báo cáo bị xóa hoặc người dùng không còn quyền, hiện “Nội dung không còn khả dụng” và không crash.
- Nếu push tới sau khi trạng thái đã chuyển APPROVED → REVOKED, API fetch current revision; không ép UI về APPROVED từ body cũ.
- Khi Back navigation, trở lại đúng màn hình có thể truy cập thay vì mở nhiều Activity trùng.

Không tin một `PendingIntent` từ notification là bằng chứng authorization, và không gắn mọi tap vào một global singleton giữ tài khoản cũ.

## 14. iOS: APNs registration và xử lý remote notifications

### 14.1. Xin quyền hiển thị và đăng ký APNs là hai việc tách biệt

Để triển khai remote notifications trên iOS, app phải có cấu hình push notification capability/entitlements phù hợp, provisioning, APNs environment và server authentication. Ở phía client:

1. Nếu cần **hiển thị alert**, hỏi `UNUserNotificationCenter` authorization theo mục đích.
2. Gọi `UIApplication.registerForRemoteNotifications()` trong lifecycle thích hợp để đăng ký với APNs.
3. Nhận **device token** qua callback hoặc lỗi registration.
4. Đăng ký/cập nhật token với backend đã có auth + installation scope, không in ra log.
5. Gắn delegate để xử lý notification foreground/tap; background delivery có API và restrictions riêng.

**Không đánh đồng** APNs registration với quyền hiển thị notification banner. App có thể nhận/đăng ký token và dùng các hình thức remote notification được OS hỗ trợ trong những điều kiện khác, nhưng việc user từ chối alerts có nghĩa app **không được hứa hiển thị alerts**; background execution vẫn có hạn chế riêng. Để bảo đảm trạng thái CV-071, app phải fetch backend khi foreground.

### 14.2. Swift AppDelegate skeleton

```swift
import UIKit
import UserNotifications

final class PushAppDelegate: NSObject, UIApplicationDelegate {
    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions:
            [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        // Attach UNUserNotificationCenterDelegate and other services
        // according to the app's scene/lifecycle design.
        return true
    }

    func registerForPushRouting() {
        // Call on the main thread after configuring push capability
        // and the app's permission/purpose flow as appropriate.
        UIApplication.shared.registerForRemoteNotifications()
    }

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken
            deviceToken: Data
    ) {
        // Convert/token-map only within protected application code.
        // If using FCM SDK, follow its APNs token mapping workflow.
        PushRegistrationRepository.acceptAPNsDeviceToken(
            deviceToken
        )
    }

    func application(
        _ application: UIApplication,
        didFailToRegisterForRemoteNotificationsWithError
            error: Error
    ) {
        // Keep the app functional; record only sanitized failure.
        PushRegistrationRepository.noteRegistrationFailure()
    }
}
```

**`PushRegistrationRepository` là ứng dụng tự xây**, không phải Apple API có sẵn. App SwiftUI có thể dùng `@UIApplicationDelegateAdaptor` cho delegate thích hợp. Đoạn mã chưa thiết lập APNs entitlement, provisioning, user auth, UN delegate hay server registration. Khi dùng FCM trên iOS, cần cấu hình Firebase Messaging theo SDK và APNs token/Firebase token mapping; không gửi raw APNs token tới endpoint FCM token nếu backend không có contract đó.

### 14.3. Remote notification payload không phải nguồn trạng thái hiện hành

APNs alert payload có cấu trúc `aps`; dữ liệu ứng dụng có thể ở field riêng. Minh họa dữ liệu **không chứa bí mật**:

```json
{
  "aps": {
    "alert": {
      "title": "Báo cáo đã có cập nhật",
      "body": "Mở Nhật ký để xem."
    },
    "sound": "default"
  },
  "kind": "report_status_changed",
  "eventId": "EV-APPROVED-071",
  "reportId": "CV-071",
  "revision": "14"
}
```

APNs request còn có **HTTP headers** như `apns-topic` (bundle/topic), `apns-push-type`, `apns-priority`, expiration/collapse fields theo loại push; backend cần set hợp lệ theo Apple rules. Đừng đặt một payload silent/background với push type/priority dành cho alert rồi dự đoán iOS sẽ chạy trong nền. **APNs trả accepted không đồng nghĩa notification đã hiển thị hoặc app code đã chạy**.

Nếu nội dung “Đã duyệt báo cáo CV-071” có thể tiết lộ khách hàng/dự án trong màn hình khóa, hãy giữ title/body trung tính như ví dụ. Khi user tap, app tải trạng thái hiện hành với auth; nếu payload revision 14 nhưng server revision 15 đã bị thu hồi, UI dùng revision 15.

### 14.4. Background/silent push trên iOS

Một payload chỉ nhằm gợi ý làm mới dữ liệu có thể dùng `content-available: 1` cùng APNs push type background và headers phù hợp. Tuy vậy, OS có thể không chuyển callback xử lý nền do quota, điều kiện pin, Background App Refresh setting, force-quit, app state hoặc policy. Ngay cả khi callback tới, thời gian chạy bị giới hạn.

Không coi:

```json
{
  "aps": {
    "content-available": 1
  },
  "kind": "refresh_reports",
  "cursorHint": "rev-14"
}
```

...là “lệnh chạy fetch chắc chắn trong vòng 5 giây”. Nó chỉ là một **hint**; backend và repository phải tự reconcile khi app mở lại. Không gửi hàng chục silent pushes/phút để “buộc app thức dậy”; có thể bị throttle và làm hao pin.

### 14.5. Foreground, background và tap

Với iOS, `UNUserNotificationCenterDelegate` có thể nhận foreground presentation/tap như ở mục 8.5. Các callback background remote notification (nếu app được cấu hình đủ điều kiện) có contract riêng trong UIApplicationDelegate/SDK:

- Một notification có banner hiển thị không mặc nhiên cấp thời gian chạy background fetch không giới hạn.
- App bị suspend hoặc user force-quit không phải những trạng thái giống foreground.
- Khi tap, phải xác minh session hiện tại, fetch report theo backend và điều hướng theo source of truth.
- Nếu account A logout trước khi người dùng tap notification A, không hiển thị nội dung A cho B.
- Khi user đã tắt alerts nhưng app được phép fetch theo một cơ hội khác, phải tôn trọng lựa chọn tắt alerts.

**Push notification service extension** (nếu dùng để xử lý nội dung hoặc tải attachment) có giới hạn resource/time và entitlement/cấu hình riêng; không dùng extension như một background worker vô hạn hoặc chỗ tải dữ liệu nhạy cảm không cần thiết.

## 15. FCM HTTP v1, APNs provider và payload tối thiểu

### 15.1. Ví dụ hình dạng FCM HTTP v1 request

Từ **backend**, một FCM message nhắm tới installation có token do registry bảo vệ có thể có hình dạng sau:

```json
{
  "message": {
    "token": "REDACTED_TEST_DEVICE_TOKEN",
    "notification": {
      "title": "Báo cáo có cập nhật",
      "body": "Mở Nhật ký để xem."
    },
    "data": {
      "kind": "report_status_changed",
      "eventId": "EV-APPROVED-071",
      "reportId": "CV-071",
      "revision": "14"
    },
    "android": {
      "ttl": "3600s",
      "notification": {
        "channel_id": "report_updates"
      }
    }
  }
}
```

**Không phải request sẵn sàng gửi thật**: token là placeholder, server cần xác thực qua FCM HTTP v1 OAuth2/service account với quyền phù hợp, project endpoint, APNs cấu hình riêng nếu gửi iOS qua FCM và error handling. Các field `data` của FCM là **string**; JSON body khác notification body. `ttl=3600s` là ví dụ **1 giờ**, không tạo bảo đảm message được giữ chính xác 1 giờ trong mọi điều kiện hoặc user nhận trước hết hạn.

### 15.2. TTL và collapse nhằm giảm notification cũ/trùng

| Khái niệm | Cách hiểu | Lỗi thường gặp |
|---|---|---|
| Time to live (TTL) | Khoảng thời gian provider có thể giữ message khi chưa giao, theo contract | Đặt TTL rất dài khiến “đã duyệt” cũ đến sau trạng thái bị thu hồi |
| Collapse key / APNs collapse ID | Cho provider gộp/ghi đè một số message pending cùng nhóm khi phù hợp | Gộp các sự kiện quan trọng khác nhau, làm mất signal cần hiển thị |
| Priority | Gợi ý mức cấp thiết theo quy tắc loại message | Dùng high priority cho mọi tin quảng cáo rồi tin rằng push bảo đảm tức thì |
| Topic/subscription | Gửi tới một tập installation | Dùng topic không có authorization/opt-in để gửi thông tin cá nhân |
| Event ID | ID nghiệp vụ để dedupe và đối soát | Dùng provider message ID thay domain event ID mọi trường hợp |
| Revision/cursor | Giúp client biết cần fetch state mới hơn | Áp payload cũ lên DB mà không kiểm server version |

Một push duyệt báo cáo có thể chỉ cần **một notification “Báo cáo có cập nhật”** nếu nhiều thay đổi cùng đến; user sẽ tải state mới nhất khi mở. Nhưng nếu chính sách nghiệp vụ yêu cầu người dùng nhận từng lời cảnh báo độc lập, không dùng collapse gây mất sự kiện cần audit. **Collapse là transport optimization, không xóa server event log.**

### 15.3. Thiết kế payload theo nguyên tắc tối thiểu

**Nên có:** `kind`, opaque entity ID, stable event ID, revision hoặc server cursor, route hint whitelist và loại notification.

**Không nên có:** access token, full báo cáo, email, khách hàng, GPS, nội dung bình luận nhạy cảm, signed download URL dài hạn hoặc tài liệu được serialize đầy đủ.

Nếu thông tin đủ để hiển thị trên lock screen là nhạy cảm, chỉ gửi thông điệp chung “Có cập nhật mới”; khi mở app, fetch detail qua authorization. Mã hóa transport bởi FCM/APNs **không thay** application-level privacy policy và access control của backend.

### 15.4. Server-side dispatch không được mở đường gửi tùy ý

Chỉ backend/service có quyền thích hợp được gửi message. Endpoint nội bộ nhận yêu cầu notification phải kiểm:

- Người gửi có quyền phát sự kiện cho tenant/account đó không?
- EventId có thật và liên kết với entity đã commit không?
- Các installation đích còn active và được phép nhận loại thông báo?
- Token có thuộc account subscription hợp lệ và còn cập nhật?
- Rate limit/notification abuse/spam, quiet hours/opt-out có được áp?
- Payload có chứa dữ liệu nhạy cảm quá mức không?
- Có chặn gửi lặp cùng event/install nếu dispatcher retry không?

**Không cho mobile client tự gọi backend “send push to arbitrary token/user”** chỉ vì app biết registration token của mình; điều đó có thể tạo notification spam, giả mạo hoặc lộ mối quan hệ tài khoản.

## 16. Server event outbox và trạng thái đáng tin

### 16.1. Transactional outbox giải quyết khoảng chết giữa commit và push

Giả sử manager duyệt CV-071:

```text
Server transaction:
  update Report CV-071 status APPROVED revision 14
  insert DomainEvent EV-APPROVED-071, pending dispatch
COMMIT

Async push dispatcher:
  claim pending event + authorized targets
  send with stable event/install delivery key
  record provider result and errors
  retry/backoff within policy for transient failures
```

Nếu push provider lỗi, backend vẫn có báo cáo APPROVED. Nếu dispatcher bị kill sau FCM accepted nhưng trước khi ghi receipt, retry có thể tạo **notification trùng**, vì push transport không cam kết exactly-once presentation; client cần dedupe event khi tự xử lý và có thể dùng collapse khi thích hợp. **Không coi dispatcher retry giống server transaction idempotency hoàn hảo ở OS UI**.

### 16.2. Outbox events và push deliveries là các bảng khác nhau

```text
DomainEvent:
  eventId: EV-APPROVED-071
  tenant / report / revision
  kind: REPORT_STATUS_CHANGED
  createdAt / retention

PushDeliveryAttempt:
  eventId
  installationId
  provider: FCM or APNS
  attemptId
  providerRequestId/messageId (if returned)
  result: ACCEPTED | RETRYABLE | INVALID_TOKEN | PERMANENT
  lastAttemptAt
```

Một event được gửi tới hai thiết bị của cùng account có thể có **hai push delivery attempts độc lập**. Không dùng số accepted push messages để suy số báo cáo mới; các attempt có thể retry và installation có thể nhiều. Khi notification permission bị tắt, domain event vẫn giữ và app sẽ fetch khi có cơ hội.

### 16.3. Provider errors và token cleanup

Một số lỗi cần phân loại:

- Token không hợp lệ/không đăng ký → đánh dấu installation token invalid theo provider error hợp lệ, yêu cầu client re-register khi có cơ hội.
- Credentials/APNs topic/project environment sai → lỗi cấu hình server, không spam retry như mạng tạm.
- Quota/rate limit → backoff theo policy/provider, không retry nóng.
- Message size/headers/payload invalid → sửa logic phát, không gửi nguyên payload sai vô hạn.
- Lỗi tạm network/provider → retry có giới hạn, giữ stable event ID và audit.
- User xóa app/đăng xuất → mapping phải được vô hiệu hóa khi có bằng chứng, nhưng không thể đảm bảo server biết lập tức.

**Một token invalid không có nghĩa account bị xóa.** Chỉ xóa registration/mapping liên quan, không xóa DomainEvent hoặc nội dung CV-071.

## 17. Tương tác với push: routing, dedupe và current state

### 17.1. Các loại sự kiện cần một whitelist route

```text
type=task_reminder
  -> check account + load TASK-071
  -> if active/show; if completed, show current status or ignore

type=report_status_changed
  -> check account + fetch CV-071/current revision
  -> if authorized, open report; else safe fallback

type=unknown
  -> ignore payload; optionally open safe app home
```

Không cho payload tự cung cấp một URL bất kỳ như `https://attacker.example` rồi app tự mở hoặc gửi token theo redirect. Deep link từ notification phải qua route whitelist, validation ID, permission và normal navigation stack.

### 17.2. EventId chống trùng, nhưng không thay fetch

Hai FCM messages cùng `EV-APPROVED-071` có thể tới vì provider retry, backend retry hoặc cài nhiều path gửi. Client có thể persist một small recent-events set theo account/installation để tránh tạo hai banner tùy ý. Nhưng **không dùng dedupe set để từ chối fetch trạng thái mới** khi user mở app, vì event có thể đến sau một trạng thái backend revision mới hơn. Dedupe notification presentation và **state synchronization** là hai cơ chế khác.

### 17.3. Push tới sai thứ tự

Backend có thể phát:

```text
EV-071-R14: APPROVED
EV-071-R15: REVOKED

Device sees R15 first, then delayed R14.
```

**Sai:** nhận R14 muộn rồi ghi đè UI thành APPROVED.

**Đúng:** dùng revision/cursor để biết payload có thể cũ, fetch backend current state, hiển thị REVOKED nếu server đã xác nhận R15, và không mở dữ liệu qua push nếu quyền đã đổi. Với hệ thống không có revision, vẫn phải fetch current authoritative state khi tap/foreground.

### 17.4. App đang mở: có nên cho banner không?

Trong màn hình CV-071, nếu user vừa bấm refresh và thấy APPROVED, một push đến sau có thể chỉ cần cập nhật UI hoặc không làm gì. Nếu app mở ở màn khác, có thể hiển thị banner in-app nhẹ theo preference. Tránh cùng một sự kiện tạo **OS banner + snackbar + email + badge** mà không có notification policy/quiet hours.

Một notification là UX choice, không phải nghĩa vụ phải hiển thị mỗi event.

## 18. Quyền riêng tư, bảo mật và kiểm soát nội dung trên màn hình khóa

### 18.1. Notification là một bề mặt tiết lộ dữ liệu

Một banner có thể xuất hiện khi:

- Điện thoại khóa nhưng người khác nhìn thấy màn hình.
- Thiết bị được chia sẻ, người dùng vừa đổi tài khoản.
- Đồng hồ thông minh hoặc thiết bị ngoại vi hiển thị bản sao.
- OS thông báo trên màn hình máy tính/notification mirroring.
- Tin bị giữ trong notification history/summary và đến muộn.
- Máy đang trình chiếu hoặc được quản trị bởi tổ chức.

Vì vậy, **không đặt nội dung báo cáo, số điện thoại, tên khách hàng, tình trạng sức khỏe, tọa độ hay access token trong title/body mặc định** chỉ để “tiện đọc”. Push payload càng cần hạn chế vì có thêm đường đi qua server/push provider; local notification vẫn có rủi ro preview.

### 18.2. Ví dụ title/body theo mức riêng tư

| Loại | Nội dung nên cân nhắc | Nội dung rủi ro |
|---|---|---|
| Nhắc TASK-071 | “Đến giờ kiểm tra một công việc” | “Kiểm tra kho hàng bí mật tại địa chỉ X, 15:00” |
| Duyệt CV-071 | “Báo cáo có cập nhật — mở app để xem” | “Dự án khách hàng Y đã bị từ chối vì sự cố bảo mật” |
| Chat/bình luận | “Bạn có một bình luận mới” | Trích đầy đủ nội dung bình luận riêng tư |
| Bảo trì thiết bị | “Có việc cần xem lại” | Serial/địa chỉ hoặc sự kiện an toàn chưa xác minh |

Một số ứng dụng có lựa chọn **ẩn preview trên lock screen** hoặc chỉ hiển thị người gửi sau khi mở khóa; hãy tôn trọng user/OS settings và làm rõ cơ chế, không tự override chính sách thiết bị.

### 18.3. Không dùng notification làm proof of authorization

App nhận payload:

```json
{
  "kind": "report_status_changed",
  "reportId": "CV-071",
  "eventId": "EV-APPROVED-071"
}
```

Khi tap, **không lấy reportId rồi đọc local database thuộc account gần nhất**. Xác định account hiện tại, kiểm session, fetch theo backend role/tenant; nếu khác owner hoặc đã logout thì đưa tới màn hình an toàn hoặc yêu cầu đăng nhập. Một notification cũ có thể vẫn ở shade sau khi chủ sở hữu đã đổi.

### 18.4. Không lưu token/payload nhạy cảm trong logs

| Cho phép khi thật sự cần và đã giảm nhạy cảm | Không nên log |
|---|---|
| Event kind và opaque event ID ngắn hạn | Raw FCM/APNs token |
| Provider result class ACCEPTED/INVALID_TOKEN | Access token/service account key/APNs signing key |
| Notification permission/channel state | Nội dung note, tin nhắn riêng tư, vị trí |
| Queue/dedupe counts đã tổng hợp | Full remote payload chứa PII |
| Authenticated route result code | Signed link tải file, full owner identity |
| Timing latency metrics với retention phù hợp | Identifier ổn định dùng tracking không cần thiết |

Nếu analytics theo dõi notification opens/conversions, cần thông báo và cấu hình theo quyền riêng tư, tránh kết hợp data từ nhiều thiết bị thành profile vượt mục đích. **Không tự gọi “anonymous”** một event log có installation ID ổn định và thời gian chi tiết.

### 18.5. Notification action cũng cần kiểm chứng

Android `PendingIntent` hoặc iOS `UNNotificationAction` có thể hỗ trợ thao tác **Hoàn tất**, **Trì hoãn** ngay từ notification. Nhưng action là **yêu cầu**:

1. Xác định action thuộc stable reminder/event, không tin user input tùy ý.
2. Kiểm owner/account/current task state và auth thích hợp.
3. Commit local action (hoặc gửi server operation) theo policy.
4. Nếu offline, lưu pending mutation; **không báo server đã cập nhật**.
5. Dùng idempotency để xử lý tap nhiều lần.
6. Update/cancel notification sau khi state được ghi đúng; không xóa task chỉ vì notification bị dismiss.

**Không dùng một PendingIntent mutable/implicit vô tội vạ** để nhận data từ nguồn không tin cậy. Android cần flags mutability phù hợp API, component export rules và tránh notification action giả bị app khác gửi; iOS cần category/action identifiers đã đăng ký và action handler theo lifecycle, không dùng userInfo là quyền.

### 18.6. Consent, marketing và preference

Một người dùng có thể muốn:

- Nhắc những việc **tự họ đặt**.
- Nhận cập nhật **báo cáo đã duyệt**.
- Tắt bình luận không quan trọng.
- Tắt marketing hoàn toàn.
- Dùng quiet hours, DND hoặc Focus của OS.

**OS permission là một tầng**, còn **product preference là tầng khác**. User bật notification toàn app không mặc định đồng ý nhận mọi loại push; user tắt một loại trong app cần được server/dispatcher tuân thủ. Không đăng ký người dùng vào topic marketing khi họ chỉ bật reminder local.

## 19. Trạng thái, độ tin cậy và sự cố thường gặp

### 19.1. Tình huống mạng mất

| Tình trạng | Local reminder | Push report APPROVED |
|---|---|---|
| App đã lên lịch khi có mạng, sau đó offline | Có thể được OS hiển thị theo lịch/policy mà không cần network mới | Provider không bảo đảm phân phối mới tới thiết bị offline |
| App chưa có dữ liệu local | Không thể tự biết lịch reminder chưa lưu | Server event vẫn tồn tại; app fetch sau |
| User mở app offline | Xem được local task/dueAt và các reminder đã lưu | Chỉ thấy last synced report status, đánh dấu stale |
| Network trở lại | Không cần đợi backend để hiểu nhắc local | Push có thể tới nếu còn hợp lệ; app reconcile khi có cơ hội |
| Push bị drop/hết TTL | Không liên quan | Backend status vẫn APPROVED; user mở app fetch |

**Không lập lịch một local reminder cho một approval server chưa xảy ra** rồi hy vọng nó phản ánh chính xác. Đó là hai nguồn sự kiện khác nhau.

### 19.2. Người dùng từ chối notification permission

- Lưu task, due date, trạng thái và preference **vẫn hoạt động**.
- UI nói “Lời nhắc bằng thông báo hiện đang tắt”; có nút hoặc hướng dẫn tới notification settings phù hợp, không ép user cấp.
- Khi xem TASK-071 trong app, vẫn hiển thị deadline/đánh dấu overdue.
- Push report APPROVED vẫn là domain event trên backend; app có thể fetch vào foreground.
- Không spam hộp thoại quyền hoặc tạo fake modal bắt buộc mỗi lần mở app.
- Không coi permission denied là network error hoặc backend failure.

### 19.3. Màn hình khóa, Focus, DND và notification summary

Một push đã được provider chấp nhận nhưng user không thấy banner có thể do:

- OS Focus/DND hoặc cấu hình app/channel.
- iOS Scheduled Summary hoặc delivery policy.
- Device đang sử dụng foreground và app tự chọn in-app presentation.
- Notification bị hệ thống group/collapse hoặc thuộc nhóm có ưu tiên thấp.
- Quyền bị từ chối/tắt gần thời điểm gửi.
- Message TTL hết, token cũ hoặc OS không còn hỗ trợ đường push mong muốn.
- App đã hủy notification hoặc user đã dismiss.

Phải **phân biệt lỗi deliver transport** với **OS presentation policy**. Nếu không có logging/observability từ thiết bị, ghi giới hạn thay vì khẳng định “FCM lỗi”.

### 19.4. Nút badge có thể không đồng bộ với số push đã nhận

Badge count là một **trạng thái sản phẩm** (ví dụ số báo cáo chưa xem), không nên tăng +1 mỗi khi callback FCM/APNs đến, vì message có thể trùng, bị collapse hoặc đến sai thứ tự. Badge nên được tính từ server/local authoritative unread state có revision; lúc user đọc báo cáo, cập nhật badge theo state mới. iOS có badge authorization/settings và Android launcher badges phụ thuộc launcher/OS/channels.

### 19.5. Push không bảo đảm thông báo có âm thanh

Ngay cả khi payload có `sound=default` hoặc channel importance cao, người dùng có thể tắt âm, bật DND/Focus, thiết bị im lặng hoặc quyền/channel policy khác. Không xây hệ thống báo nguy tính mạng chỉ dựa trên push notification thông thường; nếu đây là use case safety-critical, cần thiết kế nhiều kênh, escalation, reliability assessment và yêu cầu pháp lý/OS phù hợp, không đưa ra cam kết giả.

### 19.6. Hủy notification không thu hồi domain event

Nếu người dùng dismiss notification “Báo cáo đã có cập nhật”, server CV-071 **vẫn APPROVED**. Nếu user hủy local reminder TASK-071, task **có thể vẫn OPEN**; việc “Xóa thông báo” khác “Hoàn thành việc”. Trong data model, tách:

```text
BusinessState: task OPEN / DONE, report APPROVED / ...
NotificationState: PENDING / PRESENTED / DISMISSED / CANCELLED
UserPreference: ENABLED / DISABLED for each category
BackendSyncState: PENDING / ACKED / STALE
```

Không chồng các enum này vào một biến Boolean `isNotificationSent` duy nhất.

### 19.7. Notification có thể đến hai lần vì hai nguồn

Một app có thể vừa đăng local notification “Báo cáo đã duyệt” sau khi sync, vừa nhận push về cùng sự kiện. Hệ quả là double alert. Giải pháp:

- Xác định **một authoritative notification policy** cho event type, theo app foreground/background.
- Dùng event ID/semantic dedupe trên client cho những đường app tự render.
- Không tạo local notification mới nếu OS/SDK đã auto-present notification payload và không có lý do cần.
- Với Android mixed FCM notification/data, test từng trạng thái; với iOS foreground delegate, quyết định hiển thị theo route hiện tại.
- Không dùng dedupe UI để cấm data sync; khi mở app vẫn fetch current state.

## 20. Hiệu năng, pin và quản lý tần suất

### 20.1. Notification nhiều không đồng nghĩa trải nghiệm tốt

Một app gửi push cho mỗi lần sửa từng trường báo cáo có thể tạo:

- Người dùng tắt hoàn toàn notification.
- FCM/APNs provider quotas/priority throttling.
- Radio/CPU wakeups và network fetch không cần.
- Dedupe/notification history tràn.
- Server bill và chi phí vận hành tăng.
- Rò thông tin lịch hoạt động khi ghi event đầy đủ.

Nên chọn **sự kiện có ý nghĩa**: báo cáo được duyệt, cần hành động thực, bình luận quan trọng; gom cập nhật nếu phù hợp. Khi product cần cập nhật realtime cho người đang mở app, có thể dùng channel realtime foreground/websocket có lifecycle hợp lệ, không cố gửi hàng chục push trong cùng một màn hình.

### 20.2. Push priority không phải một switch đảm bảo delivery

Với FCM/APNs, priority có ý nghĩa về delivery policy nhưng không loại bỏ:

- Network outages, TTL.
- App Standby/Doze, iOS background restrictions.
- Notification permission/Focus.
- Vendor/service availability.
- User force-stop/force-quit semantics.
- Quota và quy tắc của push platform.

Đặt mọi message là high priority để “không bị trễ” có thể phản tác dụng và vi phạm policy. Nếu yêu cầu deadline cứng, cần thiết kế **server-side durable event + kênh xác nhận** khác, không chỉ tăng priority.

### 20.3. Lập lịch local hàng loạt

Nếu user có 1.000 nhiệm vụ, app không nên giả rằng OS giữ vô hạn local notification requests không giới hạn và hiện chính xác 1.000 thông báo theo phút. Các platform có giới hạn/phương thức quản lý pending requests, đặc biệt iOS giới hạn số pending local notifications; các giới hạn thực cần kiểm theo phiên bản. Một thiết kế thực tế có thể duy trì **cửa sổ N reminders gần nhất**, reschedule khi có cơ hội foreground và giữ tất cả due dates trong DB; **không phụ thuộc vào việc app chắc chắn được OS mở vào mỗi ngày**. Định nghĩa fallback nếu còn nhiều hơn số requests được đăng.

### 20.4. Local notification không yêu cầu backend gọi liên tục

Nếu task đã có lịch trên thiết bị, không cần HTTP polling mỗi phút để hỏi “đã 15:00 chưa”. OS scheduling nếu phù hợp giúp giảm polling, nhưng vẫn cần kiểm tra power policy và quyền. Một app nhắc việc không nên yêu cầu foreground service chạy mãi chỉ để so thời gian và gọi notify.

### 20.5. Tần suất push và giới hạn notification fatigue

Thiết kế một bảng preference:

| Event | Mức gợi ý | Quiet hours | Dedupe |
|---|---|---|---|
| User-created task reminder | Theo lựa chọn user | Theo reminder policy | Reminder ID + task revision |
| Report approved/rejected | Ý nghĩa cao với user | Theo mức ưu tiên của sản phẩm | Event ID/report revision |
| Bình luận mới | Có thể gom theo thread | Thường tôn trọng quiet hours | Thread/event window |
| Marketing | Chỉ khi có permission/opt-in phù hợp | Tôn trọng quiet hours | Campaign caps |

Không gọi mọi sự kiện là “critical” chỉ để vượt chế độ im lặng. Nếu user tắt kênh nào, app phải tôn trọng; UI vẫn cung cấp inbox/history để tra cứu khi cần.

## 21. Kiến trúc thống nhất trong app: NotificationCoordinator

Một thiết kế có thể có các thành phần:

```text
TaskRepository
  -> ReminderPolicy (need, dueAt, local/zone)
  -> PlatformLocalScheduler (Android Alarm / iOS UNCenter)

ReportRepository + BackendEventService
  -> PushDispatcher (server-side)
  -> FCM/APNs -> PlatformPushReceiver
  -> IncomingEventHintStore

AppNotificationCoordinator
  -> Permission/PreferenceState
  -> EventId/ReminderId dedupe
  -> Current account/session guard
  -> Safe deep-link router
  -> App UI/in-app notification state
  -> Reconciliation against Task/Report repositories
```

### 21.1. Bốn interface, một hợp đồng nghiệp vụ

| Interface | Trách nhiệm | Không làm |
|---|---|---|
| `LocalReminderScheduler` | Schedule/cancel/update nhắc đã biết local | Tự duyệt báo cáo server |
| `PushRegistrationRepository` | Đăng/hủy token/installation theo account và provider | Dùng token như thông tin đăng nhập |
| `IncomingNotificationRouter` | Parse whitelist, authorize current session và điều hướng | Tin mọi field trong payload là dữ liệu thật |
| `NotificationPreferences` | OS permission/channel và user choice per category | Quyết định thay OS sẽ hiển thị chắc chắn |

App native Android/iOS dùng adapter khác, nhưng **domain event names, notification IDs, quyền owner và mô hình test** có thể dùng chung. Nếu sử dụng một framework cross-platform, vẫn cần plugin/native layer cho notification channel, APNs token, foreground delegate, background restrictions và test trên OS thật.

### 21.2. Không để push nhận được là điều kiện duy nhất để cập nhật domain

Nếu app không chạy trong vài ngày và missed nhiều pushes, khi foreground:

1. Xác minh account/auth.
2. Fetch latest reports/tasks theo server cursor/revision.
3. Merge vào local repository theo conflict policy.
4. Update unread counts/UI.
5. Reconcile notification inbox/seen events nếu sản phẩm có inbox.
6. Không phát lại hàng chục banner cũ chỉ vì sync tìm ra 50 events chưa từng thấy.

Backend có thể có durable in-app inbox nếu nghiệp vụ cần lịch sử cập nhật; **push chỉ là tín hiệu**, inbox mới là nguồn sự thật của lịch sử những thông tin cần đọc.

## 22. Kiểm thử quyết định local hay push bằng hàm thuần

Trước khi nối Android/iOS notification APIs, tách **chính sách chọn cơ chế** thành hàm thuần. Nó quyết định **yêu cầu nào được đưa tới nền tảng**, không giả lập rằng OS đã hiển thị.

### 22.1. Các đầu vào chính sách

```text
NotificationDecisionInput {
  eventSource: LOCAL_TASK_DUE | SERVER_REPORT_CHANGED
  relevantEntityExistsAndActive: true/false
  userOptedInForCategory: true/false
  targetScreenAlreadyVisible: true/false
  ownerMatchesCurrentSubscription: true/false
}

Decision:
  NONE
  IN_APP_UPDATE
  SCHEDULE_LOCAL
  DISPATCH_REMOTE_PUSH
```

Nếu user opted out, **NONE** có nghĩa **không phát system notification trong bước đang xét**, không có nghĩa xóa task hoặc server event. Còn **IN_APP_UPDATE** là thay đổi UI khi app đang mở; không tự hiện một banner hệ thống mới.

### 22.2. Kotlin: domain policy

```kotlin
enum class EventSource {
    LOCAL_TASK_DUE,
    SERVER_REPORT_CHANGED
}

enum class NotificationDecision {
    NONE,
    IN_APP_UPDATE,
    SCHEDULE_LOCAL,
    DISPATCH_REMOTE_PUSH
}

data class NotificationDecisionInput(
    val source: EventSource,
    val entityIsActiveAndAuthorized: Boolean,
    val userOptedIn: Boolean,
    val targetScreenVisible: Boolean,
    val ownerMatches: Boolean
)

fun selectNotificationMechanism(
    input: NotificationDecisionInput
): NotificationDecision {
    if (!input.entityIsActiveAndAuthorized ||
        !input.ownerMatches) return NotificationDecision.NONE
    if (input.targetScreenVisible) {
        return NotificationDecision.IN_APP_UPDATE
    }
    if (!input.userOptedIn) return NotificationDecision.NONE
    return when (input.source) {
        EventSource.LOCAL_TASK_DUE ->
            NotificationDecision.SCHEDULE_LOCAL
        EventSource.SERVER_REPORT_CHANGED ->
            NotificationDecision.DISPATCH_REMOTE_PUSH
    }
}
```

**Giới hạn:** đây là bài kiểm tra **policy ở mức khái niệm**, không phải thuật toán hoàn chỉnh để phía client ra quyết định gửi push. Với server event, quyết định `DISPATCH_REMOTE_PUSH` phải thực hiện ở backend đã xác nhận owner/subscription/consent, không để app tự gửi tới arbitrary tokens. Notification settings của OS vẫn có thể chặn display ngay cả khi policy trả local/push; trong UI, trạng thái target screen visible có thể khác nhau giữa các installation, nên backend phải ra quyết định theo thông tin nó thật sự biết.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationMechanismTest {
    @Test
    fun locallyKnownDueTaskUsesLocalNotification() {
        assertEquals(
            NotificationDecision.SCHEDULE_LOCAL,
            selectNotificationMechanism(
                NotificationDecisionInput(
                    EventSource.LOCAL_TASK_DUE,
                    entityIsActiveAndAuthorized = true,
                    userOptedIn = true,
                    targetScreenVisible = false,
                    ownerMatches = true
                )
            )
        )
    }

    @Test
    fun reportApprovedOnServerNeedsRemotePushPath() {
        assertEquals(
            NotificationDecision.DISPATCH_REMOTE_PUSH,
            selectNotificationMechanism(
                NotificationDecisionInput(
                    EventSource.SERVER_REPORT_CHANGED,
                    true, true, false, true
                )
            )
        )
    }

    @Test
    fun existingVisibleScreenDoesNotNeedSystemBanner() {
        assertEquals(
            NotificationDecision.IN_APP_UPDATE,
            selectNotificationMechanism(
                NotificationDecisionInput(
                    EventSource.LOCAL_TASK_DUE,
                    true, true, true, true
                )
            )
        )
    }

    @Test
    fun optedOutSuppressesSystemNotification() {
        assertEquals(
            NotificationDecision.NONE,
            selectNotificationMechanism(
                NotificationDecisionInput(
                    EventSource.SERVER_REPORT_CHANGED,
                    true, false, false, true
                )
            )
        )
    }

    @Test
    fun wrongOwnerCannotTriggerNotification() {
        assertEquals(
            NotificationDecision.NONE,
            selectNotificationMechanism(
                NotificationDecisionInput(
                    EventSource.LOCAL_TASK_DUE,
                    true, true, false, false
                )
            )
        )
    }
}
```

Các test này chưa được chạy trong bài; chúng **không** đo quyền OS, APNs/FCM delivery hay tính chính xác AlarmManager. Mục đích là chặn lỗi chọn sai nguồn sự kiện hoặc gửi nhắc không thuộc owner.

### 22.3. Swift: policy tương đương

```swift
enum NotificationOrigin {
    case localTaskDue
    case serverReportChanged
}

enum NotificationAction: Equatable {
    case none
    case updateInApp
    case scheduleLocal
    case dispatchRemotePush
}

struct NotificationInputs {
    let source: NotificationOrigin
    let entityActiveAndAuthorized: Bool
    let categoryOptIn: Bool
    let targetScreenVisible: Bool
    let ownerMatches: Bool
}

func chooseNotificationAction(
    _ input: NotificationInputs
) -> NotificationAction {
    guard input.entityActiveAndAuthorized,
          input.ownerMatches else { return .none }
    if input.targetScreenVisible { return .updateInApp }
    guard input.categoryOptIn else { return .none }
    switch input.source {
    case .localTaskDue:
        return .scheduleLocal
    case .serverReportChanged:
        return .dispatchRemotePush
    }
}
```

```swift
import XCTest

final class NotificationActionTests: XCTestCase {
    func testLocalDueTaskSchedulesDeviceReminder() {
        let result = chooseNotificationAction(
            NotificationInputs(
                source: .localTaskDue,
                entityActiveAndAuthorized: true,
                categoryOptIn: true,
                targetScreenVisible: false,
                ownerMatches: true
            )
        )
        XCTAssertEqual(result, .scheduleLocal)
    }

    func testServerApprovalChoosesPushPath() {
        let result = chooseNotificationAction(
            NotificationInputs(
                source: .serverReportChanged,
                entityActiveAndAuthorized: true,
                categoryOptIn: true,
                targetScreenVisible: false,
                ownerMatches: true
            )
        )
        XCTAssertEqual(result, .dispatchRemotePush)
    }

    func testOtherAccountCannotShowTask() {
        let result = chooseNotificationAction(
            NotificationInputs(
                source: .localTaskDue,
                entityActiveAndAuthorized: true,
                categoryOptIn: true,
                targetScreenVisible: false,
                ownerMatches: false
            )
        )
        XCTAssertEqual(result, .none)
    }
}
```

Lưu ý: Android/iOS **không phải đồng nhất** về permission, channel, scheduling và foreground delivery. Dùng chung policy ở tầng domain không có nghĩa dùng chung implementation native; đặc biệt `dispatchRemotePush` là **hướng kiến trúc server-side**, không phải gọi APNs từ iPhone.

### 22.4. Hàm thuần kiểm tra push cũ theo revision

Một bộ lọc bảo vệ khỏi **áp event cũ lên local state** có thể được test độc lập:

```kotlin
data class ReportVersion(
    val reportId: String,
    val serverRevision: Long
)

fun shouldRefreshFromPushHint(
    current: ReportVersion,
    hintedReportId: String,
    hintedRevision: Long
): Boolean {
    if (hintedReportId != current.reportId) return false
    return hintedRevision > current.serverRevision
}
```

Ví dụ local đã ở revision 15 và nhận push R14: hàm trả false cho nhu cầu fetch **do riêng hint cũ đó**. Khi app foreground có lịch reconcile khác, **vẫn fetch theo freshness policy**, không mặc định local R15 luôn là trạng thái mới nhất vĩnh viễn. Nếu event không có revision hoặc client không tin metadata, có thể fetch current state theo một chiến lược chống request storm.

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PushRevisionPolicyTest {
    @Test
    fun oldApprovalDoesNotOverrideRevokedState() {
        assertFalse(
            shouldRefreshFromPushHint(
                ReportVersion("CV-071", 15),
                "CV-071",
                14
            )
        )
    }

    @Test
    fun newerRevisionCanSuggestReconciliation() {
        assertTrue(
            shouldRefreshFromPushHint(
                ReportVersion("CV-071", 13),
                "CV-071",
                14
            )
        )
    }
}
```

**Quan trọng:** `hintedRevision` có thể do payload không tin cậy mang tới, nên không tự set server revision chỉ vì hàm trả true. Kết quả true chỉ cho phép **gợi ý fetch từ API authenticated**. Parser phải giới hạn kích thước/format/revision range; không lấy giá trị âm/vượt quá ngưỡng hoặc một report ID bất kỳ làm cơ sở cấp quyền.

## 23. Kiểm thử thực tế: phân biệt năm loại bằng chứng

| Loại bằng chứng | Local | Push |
|---|---|---|
| Policy decision | `SCHEDULE_LOCAL` đúng với TASK-071 | Backend chọn gửi EV-APPROVED-071 đúng account |
| OS/provider registration | UNCenter request pending hoặc Android alarm đăng ký được | FCM/APNs request accepted theo response |
| Presentation trên thiết bị | Banner/notification entry xuất hiện khi phù hợp | Banner/notification entry xuất hiện khi phù hợp |
| User interaction | Tap mở đúng task và auth | Tap mở đúng report revision/account |
| Business state | Task vẫn OPEN/DONE theo DB bất kể banner | Report backend vẫn APPROVED bất kể provider delivery |

Để kiểm chứng notification **thật sự hiển thị**, cần quan sát thiết bị thật (screenshots/test automation và OS settings với quyền được phép), không chỉ nhìn server logs. Để kiểm chứng **đúng nội dung**, cần auth/DB/API assertions, không chỉ nhìn ảnh chụp màn hình khóa.

### 23.1. Thiết bị/OS coverage

| Mã thiết bị thử | Phạm vi | Kiểm tra trọng tâm |
|---|---|---|
| **NDEV-A1** | Android API thấp nhất được hỗ trợ | Channel behavior theo version, PendingIntent/cancel, không permission prompt ở OS cũ |
| **NDEV-A2** | Android 13+ thuộc target hỗ trợ | POST_NOTIFICATIONS, channel enabled/disabled, FCM behavior |
| **NDEV-A3** | Android OEM khác + Battery Saver/Doze | Alarm inexact delays, push arrival và restrictions |
| **NDEV-I1** | iPhone iOS thấp nhất còn hỗ trợ | UNUserNotificationCenter, APNs token/push, tap route |
| **NDEV-I2** | iPhone iOS mới với Focus/Summary | Presentation, quiet hours và background behavior |
| **NDEV-I3** | iPad nếu được sản phẩm hỗ trợ | Multitasking, auth/tap/notification presentation |
| **NDEV-SIM** | Android emulator/iOS Simulator | Unit/UI/permission navigation; không kết luận push/OS production delivery |

Các mã là **lớp máy cần chọn**, không phải thiết bị đã được đo. Khi test thật, ghi model, OS build, target SDK/deployment, Google Play services availability (Android), APNs environment (iOS), app build, trạng thái mạng, quyền OS/channel/Focus và thời điểm.

### 23.2. Các chế độ app cần test

| App state | Local task reminder | Remote push | Điều cần theo dõi |
|---|---|---|---|
| Foreground, đang ở TASK-071 | Có thể in-app update thay banner | Report khác có thể in-app prompt | Dedupe và UX |
| Foreground, màn khác | Có thể banner nhẹ nếu policy | Foreground handler/presentation policy | Trùng local + push |
| Background bình thường | OS scheduling với policy | OS/push delivery theo type | Permission/Focus |
| Process không tồn tại | Alarm/local request đã đăng ký nếu OS còn giữ | Provider/OS có thể present mà không app callback | Không dựa worker alive |
| Mất mạng | Local reminder dựa dữ liệu đã có | Không hứa remote arrival | Domain state vẫn bền |
| User force-stop/force-quit | Giới hạn tùy OS | Silent background path đặc biệt hạn chế | Không hứa delivery |
| User đổi account | Hủy/hàng rào A | A token subscription hết hiệu lực theo policy | Không rò nội dung |
| OS permission denied | Local task vẫn dùng | Server event vẫn có thể fetch khi mở app | Không chặn core feature |

## 24. Ma trận kiểm thử local notification và push notification

**Đây là danh sách test plan chưa chạy**, không phải bằng chứng hệ điều hành đã cấp quyền/hiển thị. Dùng `PASS` khi có expected và evidence thực; `FAIL` khi chạy mà vi phạm yêu cầu; `BLOCKED` khi thiếu fixture, token, thiết bị hay quyền; `N/A` khi API/feature không áp dụng và đã ghi lý do. Các ca thiết bị cần ghi model, OS, app build, auth/session, permission và cấu hình Focus/channel.

### 24.1. Phân loại, local reminder và lịch

| Mã | Tình huống | Kết quả mong đợi | Lớp |
|---|---|---|---|
| **NTF-01** | User đặt TASK-071 lúc 15:00 từ dữ liệu local | Chọn local notification, không cần backend push | Domain |
| **NTF-02** | Server duyệt CV-071 trong khi client không biết | Chọn backend push path, không giả local event | Domain |
| **NTF-03** | User đang xem đúng TASK-071 | Có thể cập nhật in-app, tránh system banner trùng | UX policy |
| **NTF-04** | User chưa opt-in nhắc TASK-071 | Không tự lên lịch system reminder; task vẫn lưu | Preference |
| **NTF-05** | User đã lưu task nhưng tắt notification OS | Core task/overdue UI vẫn có, không báo đã hiện banner | Permissions |
| **NTF-06** | Android channel `task_reminders` tạo hợp lệ | App dùng đúng stable channel ID | Android |
| **NTF-07** | User tắt channel `task_reminders` | App không tạo channel mới để bypass | Android settings |
| **NTF-08** | Android 13+ POST_NOTIFICATIONS chưa cấp | Giải thích theo intent, denied không làm hỏng Save | Android |
| **NTF-09** | Android `notify()` tại thời điểm đang chạy | Đây là immediate post, không được diễn giải như scheduled reminder | Android API |
| **NTF-10** | Android AlarmManager inexact đặt thời gian tương lai | Có thể đến muộn; app không hứa đúng từng giây | Android alarm |
| **NTF-11** | Android không đủ exact alarm privilege | Không cố gọi exact trái policy; fallback/UX rõ | Android restrictions |
| **NTF-12** | Android reboot sau khi đăng alarm | Reconcile/reschedule khi OS cho phép; task DB không mất | Android recovery |
| **NTF-13** | User sửa giờ từ 15:00 sang 16:00 | Reminder ID ổn định, không có hai lời nhắc cũ/mới sai | Update |
| **NTF-14** | User hoàn thành task 14:59, alarm đến gần 15:00 | Handler kiểm DB state/revision, không nhắc task đã DONE | Race |
| **NTF-15** | iOS `UNTimeIntervalNotificationTrigger` với interval hợp lệ | Pending request được hệ thống nhận khi quyền/điều kiện phù hợp | iOS local |
| **NTF-16** | iOS `UNCalendarNotificationTrigger` cho 15:00 | Calendar/timezone được diễn giải đúng contract | iOS calendar |
| **NTF-17** | iOS hủy reminder khi task hoàn tất | Xóa pending/delivered ID liên quan theo policy | iOS cancel |
| **NTF-18** | 15:00 cố định của nơi làm việc, user đổi timezone | Instant/công việc không tự đổi sai theo máy | Timezone |
| **NTF-19** | Repeating 02:30 gặp DST gap/overlap | Có policy rõ, không tạo nhắc kép/nhắc sai âm thầm | Timezone/DST |
| **NTF-20** | Một người dùng có nhiều task due trong ngày | Đăng lịch có giới hạn và dedupe, không assume OS vô hạn slots | Scalability |

### 24.2. Push path, provider, payload và device token

| Mã | Tình huống | Kết quả mong đợi | Lớp |
|---|---|---|---|
| **NTF-21** | Backend duyệt CV-071 revision 14 | Domain event + push intent persist trước khi dispatch | Server transaction |
| **NTF-22** | Backend chết sau commit nhưng trước gửi push | Event còn trong outbox; duyệt không bị rollback | Reliability |
| **NTF-23** | FCM HTTP v1 nhận request và trả message ID | Mark ACCEPTED_PROVIDER, không nói user đã thấy | Provider |
| **NTF-24** | APNs nhận request và trả accepted | Mark ACCEPTED_PROVIDER, không nói app callback đã chạy | Provider |
| **NTF-25** | Android app foreground nhận data-only hint | Handler bounded, verify ID và fetch khi phù hợp | Android FCM |
| **NTF-26** | Android background nhận notification payload | Tránh tự tạo notify trùng nếu OS/SDK đã present | Android FCM |
| **NTF-27** | FCM mixed data+notification | Tap route/handler được test theo state, không giả callback luôn chạy | Android FCM |
| **NTF-28** | Android không có service FCM theo phân phối app | Giới hạn/fallback rõ, không giả mọi Android nhận push | Capability |
| **NTF-29** | iOS APNs device token được cấp mới | Gửi bản cập nhật qua authenticated registry, không log raw | iOS APNs |
| **NTF-30** | iOS dùng FCM SDK làm gateway | APNs token/FCM mapping đúng SDK; không nhầm hai token | iOS integration |
| **NTF-31** | FCM/APNs token thay đổi sau reinstall/restore | Registry upsert/rotate, không dùng token cũ vĩnh viễn | Token lifecycle |
| **NTF-32** | User có hai installation hợp lệ | Event có thể gửi từng installation với preferences/owner riêng | Multi-device |
| **NTF-33** | Provider trả invalid/unregistered token | Chỉ vô hiệu mapping đó; không xóa report/domain event | Token cleanup |
| **NTF-34** | FCM trả transient 503 hoặc quota limit | Dispatcher retry/backoff có giới hạn, không spam | Server retries |
| **NTF-35** | APNs topic/environment/token mismatch | Xếp lỗi cấu hình, không retry nóng vô hạn | APNs config |
| **NTF-36** | Push TTL hết trước khi máy online | Không có banner có thể hợp lệ; server report vẫn APPROVED | Delivery |
| **NTF-37** | Push event có collapse ID và nhiều updates | Chỉ collapse theo contract; không xóa event log cần giữ | Collapse |
| **NTF-38** | Payload có token/signed URL/PII | Reject/redact, không đưa vào notification body | Security |
| **NTF-39** | Server nhận yêu cầu gửi tới arbitrary token từ client | Authorization/abuse checks ngăn gửi trái quyền | Backend |
| **NTF-40** | Backend đã accepted, thiết bị không báo banner | Phân loại OS permission/Focus/network/token trước khi kết luận lỗi | Diagnostics |

### 24.3. Vòng đời ứng dụng và quyền hiển thị

| Mã | Tình huống | Kết quả mong đợi | Lớp |
|---|---|---|---|
| **NTF-41** | Android app foreground, remote message tới | UI theo policy, không hệ thống+in-app double banner | Foreground |
| **NTF-42** | Android app background, notification permission denied | Không hứa alert; report vẫn sync khi foreground | Permission |
| **NTF-43** | Android process bị hệ thống kill | Không phụ thuộc singleton handler để giữ domain state | Lifecycle |
| **NTF-44** | Android user force-stop rồi backend gửi push | Không tuyên bố chắc được OS khởi chạy trong force-stop | Force-stop |
| **NTF-45** | Android Doze/Battery Saver | Delay/priority/quota có thể đổi, không coi là hard SLA | Power |
| **NTF-46** | iOS app foreground, UNCenter delegate willPresent | Có thể trả presentation options theo current UX policy | iOS foreground |
| **NTF-47** | iOS app background, nhận APNs alert | OS có thể present theo permission/Focus; app code không chắc chạy | iOS lifecycle |
| **NTF-48** | iOS app user force-quit, silent push gửi tới | Không hứa background handler sẽ chạy | iOS force-quit |
| **NTF-49** | iOS Low Power Mode/Background App Refresh off | Silent fetch có thể bị hạn chế; domain fetch khi mở | iOS power |
| **NTF-50** | iOS Focus/DND/Scheduled Summary bật | Không lấy absence banner làm server event failure | Presentation |
| **NTF-51** | User chuyển notification channel/alert settings sau schedule | App tôn trọng OS state mới, không ép banner | OS preference |
| **NTF-52** | User mở app trực tiếp không qua push tap | App fetch CV-071 current revision, không lệ thuộc click | Reconciliation |
| **NTF-53** | Local reminder đã được tạo khi offline | Có thể chạy theo OS policy; không cần network mới cho nội dung đã biết | Offline local |
| **NTF-54** | Server APPROVED khi thiết bị offline nhiều giờ | Domain state giữ trên server; push có thể drop/late | Offline push |
| **NTF-55** | User tắt notifications nhưng mở task lúc quá hạn | UI vẫn hiển thị overdue đúng DB, không chặn core | Graceful fallback |
| **NTF-56** | Alarm/trigger callback tới khi user đã xóa task | Không crash hay hiển thị dữ liệu đã xóa | Lifecycle/data |

### 24.4. Dedupe, bảo mật, dữ liệu cũ và tương tác

| Mã | Tình huống | Kết quả mong đợi | Lớp |
|---|---|---|---|
| **NTF-57** | Hai push cùng `EV-APPROVED-071` | Không tạo hai local banners theo policy; current state vẫn fetch được | Dedupe |
| **NTF-58** | Revoked revision 15 tới trước Approved revision 14 | Không ghi đè R15 bằng R14 | Ordering |
| **NTF-59** | App đã sync R15, push R14 đến muộn | Treat as stale hint, không hạ local revision | Versioning |
| **NTF-60** | A logout, B login, push A tới muộn | B không xem CV-071 của A; lock-screen content đã giảm nhạy cảm | Session fencing |
| **NTF-61** | A đặt reminder nhưng B đang login khi alarm nổ | Không hiển thị thông tin A dưới tài khoản B | Owner isolation |
| **NTF-62** | Token mapping A còn sau logout không hợp lệ | Rebind/deactivate subscription theo policy | Backend subscription |
| **NTF-63** | Notification deep link chứa arbitrary URL | Route whitelist reject, không mở URL không tin | Deep link |
| **NTF-64** | Tapping notification cho report đã bị xóa | Safe fallback, không crash/rò report cũ | Router |
| **NTF-65** | Tapping notification khi chưa login | Login rồi revalidate account/entity, không tin payload là permission | Auth |
| **NTF-66** | Notification action “Hoàn tất” tap hai lần | Idempotent mutation, không tạo operation trùng | Action |
| **NTF-67** | Tắt nhắc local qua preference nhưng backend event vẫn tồn tại | Không nhầm preference với delete domain state | Product policy |
| **NTF-68** | User dismiss notification | Không tự mark task DONE hoặc report READ theo phỏng đoán | State separation |
| **NTF-69** | Push payload có EXIF/GPS, tên khách hàng/nhạy cảm | Không hiển thị payload đó trên lock screen/log | Privacy |
| **NTF-70** | Telemetry chứa raw FCM/APNs token | Test phát hiện và loại, dùng sanitized diagnostics | Security audit |

### 24.5. Trải nghiệm, độ tin cậy và phát hành

| Mã | Tình huống | Kết quả mong đợi | Lớp |
|---|---|---|---|
| **NTF-71** | Hai người dùng dùng cùng thiết bị lần lượt | Cache/inbox/reminder/route owner-scoped, không lộ dữ liệu | Multi-account |
| **NTF-72** | User tắt marketing nhưng bật nhắc việc | Không gửi marketing, local reminder vẫn dùng được | Preferences |
| **NTF-73** | 1.000 reminders trong repository, OS pending giới hạn | Có cửa sổ ưu tiên/reconcile và UI không nói đã đăng tất cả | Scalability |
| **NTF-74** | Badge count từ server là 2, push trùng 3 lần | Badge vẫn dựa authoritative unread count, không tự +3 | Badge |
| **NTF-75** | Push accepted nhưng không có observed display metric | Báo provider accepted, không khai “delivered/read” giả | Observability |
| **NTF-76** | Device đang locked, preview privacy setting chặt | Notification không làm lộ nội dung task/report | Lock screen |
| **NTF-77** | TalkBack/VoiceOver/Dynamic Type/large text | Notification actions/router/in-app status dùng được | Accessibility |
| **NTF-78** | Cập nhật app/OS/target SDK | Chạy lại permissions, channel, token, background/tap matrix | Regression |
| **NTF-79** | Simulator/mock provider PASS, thiết bị thật FAIL | Tách test layer, không báo push device test PASS từ mock | Evidence |
| **NTF-80** | Tổng kết CV-071 APPROVED sau mất push | Foreground fetch cập nhật đúng; domain state không phụ thuộc push | End-to-end |

### 24.6. Phân loại ưu tiên

- **Chức năng lõi và chọn cơ chế:** `NTF-01..05, NTF-11..19, NTF-21..24`.
- **Android/iOS thực:** `NTF-06..10, NTF-25..32, NTF-41..56`.
- **Bảo mật và dữ liệu:** `NTF-33..40, NTF-57..70`.
- **Release/UX:** `NTF-71..80`.

Không phải mọi ca đều chạy trên mọi máy: `POST_NOTIFICATIONS` runtime test yêu cầu Android version/target phù hợp; UNCenter delegate test chạy trên iOS; FCM delivery trên Android chỉ có ý nghĩa khi thiết bị/distribution hỗ trợ service. Với ca không áp dụng, ghi `N/A` và lý do; với ca thiếu credentials, thiết bị thật hoặc push test backend, ghi `BLOCKED` thay vì tự PASS.

### 24.7. Mẫu biên bản kiểm thử local reminder

```text
Test case: NTF-13
Feature: TASK-071 reminder
Device/OS/build: [model, Android/iOS version, app build]
Account: test-A
Reminder ID: reminder-task-071
Initial dueAt: 15:00 in specified timezone
Edited dueAt: 16:00 in same timezone
Initial/revised task revision: [version]
OS permission/channel/Focus: [observed settings]

Expected:
  DB stores revised dueAt; one current reminder representation;
  obsolete callback cannot display old task state;
  no duplicate visible notifications from old/new schedule.

Observed:
  scheduled/pending IDs: [sanitized]
  actual presentation time if observed: [with timezone]
  UI/task state at tap: [authorized repository result]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [sanitized OS state, DB snapshot, screen capture]
```

### 24.8. Mẫu biên bản kiểm thử push duyệt báo cáo

```text
Test case: NTF-23 + NTF-80 (report separately per layer)
Account/installation: test-A / test-installation-01
Report: CV-071
Domain event: EV-APPROVED-071
Backend state: APPROVED, revision=14
Device/OS/app build: [actual]
Provider: FCM / APNS
Token status: [valid/invalid; never write raw token]
Notification permission/settings: [actual]

Server:
  domain commit: [verified]
  push dispatch result: [ACCEPTED/ERROR + sanitized ID]

Device:
  network/app state: [online/offline, foreground/background]
  notification actually shown? [YES/NO/NOT_OBSERVED]
  user tapped? [YES/NO/NOT_OBSERVED]
  app fetched authorized report state? [YES/NO]

Expected:
  domain approval persists independently of delivery;
  provider accepted is not user seen;
  tap/fetch uses current auth and latest revision.

Result: PASS / FAIL / BLOCKED / N/A
Evidence: [server event log, provider result, device test video/log]
```

**Không ghi hoàn thành end-to-end nếu chỉ có HTTP 200 từ FCM/APNs.** Khi thiếu device observation, báo rõ tầng server pass và tầng device blocked/not observed; phần lớn lỗi notification khó chẩn đoán xuất phát từ việc trộn các tầng này.

## 25. Bài thực hành tổng hợp: nhắc việc local và duyệt báo cáo từ server

### 25.1. Đề bài và điều kiện

Bài sử dụng ứng dụng **Nhật ký hiện trường** với cùng tài khoản thử `test-A`, nhưng chia hai **kịch bản độc lập**:

**Kịch bản L — Local reminder**

- Task `TASK-071` được lưu local, trạng thái `OPEN`.
- Người dùng đặt reminder 15:00 theo timezone của lịch công việc trong một ngày thử nghiệm.
- App đã gửi một local scheduling request cho OS với ID `reminder-task-071`.
- Trong một lượt giả định, OS hiển thị notification lúc **15:07** thay vì 15:00 do điều kiện thiết bị/policy; đây chỉ là **dữ kiện để tính**, không phải hành vi được cam kết.
- Trong lượt độc lập khác, user hoàn thành task lúc **14:59** rồi một callback alarm cũ vẫn đến gần 15:00; handler phải kiểm state trước khi hiển thị.
- Trong lượt độc lập khác, user đổi reminder từ 15:00 sang 16:00, không được hiển thị cả hai như hai tasks.

**Kịch bản P — Server push**

- Backend commit báo cáo `CV-071` thành `APPROVED` revision 14 lúc **16:00:00**.
- Backend tạo `EV-APPROVED-071` và FCM/APNs chấp nhận một message lúc **16:00:03**.
- Thiết bị offline tới **16:08:00**; một lượt giả định OS hiển thị notification vào **16:09:20**.
- User tap lúc **16:15:00**, nhưng trước đó backend đã chuyển báo cáo sang `REVOKED` revision 15 lúc **16:07:00**.
- App phải fetch backend current state và hiển thị revision 15, không dùng nội dung push R14 làm state.
- Token installation của A có thể được cập nhật/thu hồi qua logout; một lượt độc lập test A logout/B login trước khi push đến.

**Quan trọng:** đây là **fixture giả định để học cách suy luận/kiểm thử**, không phải dữ liệu thời gian thực từ một thiết bị. Không cộng số phút delay của L với P như một phép đo chung; không suy từ các số này rằng Android hoặc iOS luôn chạy trễ 7 phút hay FCM luôn deliver trong 9 phút.

### 25.2. Bài 1 — Lựa chọn cơ chế và thiết kế dữ liệu

Hãy tự trả lời:

1. TASK-071 local reminder nên dùng local hay push? Vì sao?
2. CV-071 APPROVED từ server dùng local hay remote push? Nếu thiết bị offline thì gì vẫn tồn tại?
3. Nếu notification permission denied, hai dữ liệu nghiệp vụ có mất không?
4. Định danh nào cần lưu cho local cancellation/update, định danh nào cần cho push dedupe?
5. Vì sao token APNs/FCM không đủ để mở nội dung báo cáo khi user nhấn notification?
6. Nếu user bật nhắc việc nhưng tắt marketing, backend và thiết bị cần giữ preference nào?
7. Khi app foreground đang ở màn CV-071, nên có một hệ thống notification hay chỉ update in-app?

**Tự đối chiếu:**

- TASK-071 do thiết bị có đủ dữ liệu → local reminder, lưu dueAt/timezone, owner, stable reminder ID.
- CV-071 approval do backend biết trước → server event + push via provider, local app fetch authoritative revision sau.
- Permission denied chỉ ảnh hưởng khả năng **hiển thị notification** (theo OS/mục đích), không được làm mất task/report.
- `reminder-task-071` cho cancel/update; `EV-APPROVED-071` cho dedupe/domain event; mỗi installation có token riêng theo mapping.
- Tap cần auth/account/tenant check, không tin payload hoặc token là bằng chứng cấp quyền.
- Category preference và quiet hours độc lập với OS notification permission.
- Nếu target screen đang mở, in-app update có thể tốt hơn một banner trùng; chính sách phải nhất quán.

### 25.3. Bài 2 — Đo trễ local đúng cách

Kịch bản L có:

\[
t_{\mathrm{requested}}=15{:}00,\qquad
t_{\mathrm{observed\ presentation}}=15{:}07.
\]

Độ lệch quan sát:

\[
\Delta t_L = \boxed{7\ \text{phút}}.
\]

Ý nghĩa: **trong một lượt thử giả định**, notification được quan sát hiện **sau thời điểm mong muốn 7 phút**. Điều này không chứng minh local reminders luôn trễ 7 phút hoặc dùng một API cụ thể luôn gây trễ. Nếu không có device observation, không được tự điền `observedPresentationAt=15:07` chỉ vì app request xong.

Nếu app dùng inexact AlarmManager, khả năng trễ là một điều phải mô tả; nếu user thật sự yêu cầu exact-time reminder, cần đánh giá cơ chế exact alarm hợp lệ và các hạn chế. Với iOS calendar trigger, cũng kiểm authorization/focus/policy; không chuyển “OS nhận request” thành “banner đúng phút”.

### 25.4. Bài 3 — Tính bốn mốc push riêng biệt

Kịch bản P:

| Mốc | Giờ giả định | Điều được chứng minh |
|---|---|---|
| Backend commit R14 | 16:00:00 | Report đã APPROVED ở revision 14 |
| Provider accepted | 16:00:03 | Server push request được FCM/APNs chấp nhận |
| Mạng thiết bị trở lại | 16:08:00 | Điều kiện mạng có thể đủ, không bảo đảm OS present |
| OS presentation được quan sát | 16:09:20 | Banner được ghi nhận trong lượt giả định |
| User tap | 16:15:00 | Có tương tác tap, chưa chứng minh đã đọc/hoàn tất |
| Backend đã commit R15 | 16:07:00 | Report hiện REVOKED từ trước khi banner R14 hiện |

Từ những con số này:

\[
\Delta t_{\mathrm{commit\rightarrow accepted}}
=\boxed{3\ \text{giây}}.
\]

\[
\Delta t_{\mathrm{accepted\rightarrow presented}}
=\boxed{9\ \text{phút}\ 17\ \text{giây}}.
\]

\[
\Delta t_{\mathrm{commit\rightarrow presented}}
=\boxed{9\ \text{phút}\ 20\ \text{giây}}.
\]

\[
\Delta t_{\mathrm{network\rightarrow presented}}
=\boxed{1\ \text{phút}\ 20\ \text{giây}}.
\]

Các kết quả **không thể quy nguyên nhân toàn bộ vào FCM/APNs**: thiết bị offline 8 phút, OS policy, Focus, presentation state và app settings có thể tham gia. Nếu không có transport-delivered timestamp thực, không được đặt một mốc “device delivered” tưởng tượng vào giữa accepted và presented.

### 25.5. Bài 4 — Push R14 đến sau khi backend đã R15

Thứ tự nghiệp vụ:

```text
16:00:00 backend R14 APPROVED
16:00:03 provider accepted event about R14
16:07:00 backend R15 REVOKED
16:09:20 device presents old R14 notification
16:15:00 user taps R14 notification
16:15:xx app performs authorized fetch → current R15
```

Kết quả đúng:

- Tap xác minh user/owner/accountScope và report ID.
- App không thực hiện mutation “set approved” dựa trên push payload R14.
- App fetch current state từ backend (nếu mạng/authorization hợp lệ) và hiển thị **REVOKED revision 15**.
- Nếu mạng lại mất khi tap, app hiển thị local cached state với nhãn stale/không xác minh, **không** dùng message R14 làm truth.
- Backend push outbox có thể gửi một notification mới về R15 theo policy; không phụ thuộc điều này để source of truth đúng.

**Một sự kiện push có thể chính xác tại lúc phát nhưng cũ lúc người dùng mở**. Đây là lý do phải dùng revision/cursor, authorization và refresh.

### 25.6. Bài 5 — Login A/B và quyền riêng tư

Giả sử A logout, B login lúc 16:05 trong lượt test độc lập:

- Server cập nhật/thu hồi mapping installation subscription của A theo auth/sequence phù hợp.
- Push đã gửi trước 16:05 có thể còn ở provider/OS. Payload title/body phải ít nhạy cảm.
- Notification tap lúc B login **không mở CV-071/A** hoặc fetch bằng token B.
- Local reminders của A phải được cancel/partition theo policy; callback cũ không hiển thị tên khách hàng của A.
- Nếu B muốn xem báo cáo đã được chia sẻ hợp lệ, quyền do backend quyết định, không dựa vào việc A từng login trên máy.
- Không log raw device token để chứng minh đổi tài khoản.

### 25.7. Nhiệm vụ lập trình

1. Tạo `TaskRepository` lưu local `TASK-071` với dueAt UTC/timezone, state, revision và owner.
2. Tạo `LocalReminderScheduler` với Android NotificationManager/channel/AlarmManager hoặc iOS UNCenter tương ứng, dùng stable reminder ID và cancel/update.
3. Tạo preference UI cho nhắc việc và cập nhật báo cáo; denied permission **không chặn Save**.
4. Tạo `ReportEventRepository` ở backend và transactional outbox cho `EV-APPROVED-071`, có revision và account recipients.
5. Thực hiện server-side send tới FCM/APNs với credentials ở backend, payload ít nhạy cảm và event ID.
6. Đăng ký/rotate device token đúng account/installation, xử lý logout và provider invalid token.
7. Xây router nhận tap chỉ dùng opaque ID, kiểm auth và fetch current report/task state.
8. Dedupe UI notifications theo event ID khi app tự present, nhưng không bỏ qua authoritative refresh.
9. Chạy test local schedule hủy/đổi giờ, timezone, offline và permission denied.
10. Chạy test push accepted, missing delivery, Focus, notification-only/data-only/mixed payload (Android), APNs background/alert với cấu hình hợp lệ (iOS).
11. Chạy lượt server commit R14 → R15, push R14 đến muộn; UI phải hiển thị state mới nhất.
12. Chạy account A/B trên test device, kiểm cả lock screen content và deep link route.
13. Ghi metrics riêng commit, provider accepted, OS presented nếu quan sát được và tap/authenticated fetch.
14. Đánh dấu BLOCKED/N/A cho platform/hardware/credentials không có, không gán PASS theo suy đoán.

### 25.8. Acceptance criteria

| Hạng mục | Đạt khi |
|---|---|
| Chọn cơ chế | TASK-071 local, CV-071 server event push |
| Dữ liệu cốt lõi | Task và report tồn tại khi notification denied/not delivered |
| Local schedule | Update/cancel theo ID; receiver/route check task state |
| Push event | Domain commit tách khỏi provider send; event ID ổn định |
| Token | Đăng ký/rotate/cleanup theo installation/owner, không dùng như auth |
| Presentation | Không hứa exact timing/delivery; privacy preview an toàn |
| Routing | Tap re-auth và fetch latest revision, không tin body |
| Ordering | R14 đến sau R15 không làm UI quay lại APPROVED |
| Logout | B không thấy dữ liệu A qua push/nhắc/deep link |
| Observability | Server accepted khác device shown khác user tap |
| Test evidence | Android/iOS device tests và unit tests có phạm vi tách biệt |

## 26. Kiểm tra trước khi phát hành

### 26.1. Android checklist

- [ ] Đã tạo notification channels theo loại và dùng ID ổn định.
- [ ] POST_NOTIFICATIONS được khai báo/xin đúng version và user intent, nếu áp dụng.
- [ ] User denied, channel disabled, DND không gây lỗi lưu task/report.
- [ ] Local “notify now” được phân biệt với schedule future qua AlarmManager hoặc cơ chế phù hợp.
- [ ] Exact alarm chỉ được xét khi use case/pháp quyền OS thực sự cần/cho phép.
- [ ] Alarm receiver kiểm task ID, account, revision, dueAt hiện hành.
- [ ] PendingIntent dùng flag immutable/mutable theo nhu cầu và safe routing.
- [ ] Reboot/force-stop và OEM restrictions được kiểm thử theo build/OS mục tiêu.
- [ ] Firebase registration token refresh/invalid token được xử lý, không log token.
- [ ] FCM notification-only/data-only/mixed được test ở foreground/background/process not running.
- [ ] Không nhân đôi system notification khi SDK/OS đã auto-present.
- [ ] Deep link fetch theo auth, không tin extras có quyền.

### 26.2. iOS checklist

- [ ] `UNUserNotificationCenter` authorization được hỏi có ngữ cảnh và có fallback.
- [ ] `UNTimeIntervalNotificationTrigger`/`UNCalendarNotificationTrigger` dùng đúng loại reminder.
- [ ] Có stable identifiers để hủy/update pending/delivered local notifications.
- [ ] App đã cấu hình push notification capability/entitlements/APNs environment nếu dùng remote.
- [ ] APNs token/FCM token mapping đúng SDK, update lên backend auth.
- [ ] APNs headers/push type/priority/expiration/collapse hợp lệ theo loại message.
- [ ] UNUserNotificationCenterDelegate foreground/tap được gắn theo lifecycle.
- [ ] Silent/background push không được dùng làm lịch chạy cam kết.
- [ ] Focus/Scheduled Summary/notification disabled được phân biệt với server errors.
- [ ] iOS/SwiftUI foreground route và logout account fencing được kiểm tra trên iPhone thật.

### 26.3. Checklist backend, dữ liệu và trải nghiệm

- [ ] Domain event và push intent được persist theo transaction/outbox phù hợp.
- [ ] Provider accepted/transport/display/tap/business read không bị gộp thành một metric.
- [ ] Push credentials ở backend, không trong APK/IPA.
- [ ] Device token được bảo vệ, đăng ký/hủy theo account/installation.
- [ ] Push payload không chứa secret, private content, signed URL, GPS ngoài mục đích.
- [ ] Notification type preferences, opt-out/quiet hours và OS settings được tôn trọng.
- [ ] Dedupe event ID, ordering revision và collapse/TTL có contract rõ.
- [ ] User mở app trực tiếp vẫn fetch được báo cáo dù push chưa tới.
- [ ] Badge dựa unread state thực, không cộng một cho mỗi callback.
- [ ] Không dùng silent push, high priority, exact alarm để vượt restrictions.
- [ ] Deep link được validate, không cho route URL arbitrary hoặc xem dữ liệu account khác.
- [ ] Có test timezone/DST, app killed, permission denied, offline, token rotation, invalid token.
- [ ] Có test local update/cancel, remote stale push, tap trước/sau logout và foreground duplicate.
- [ ] Screenshot/log/test artifacts chỉ dùng nội dung tổng hợp, không chứa PII/token.
- [ ] Ca `NTF-01..NTF-80` có PASS/FAIL/BLOCKED/N/A theo bằng chứng phù hợp.

## 27. Những lỗi hiểu sai thường gặp

| Nhận định | Sai ở đâu | Cách sửa |
|---|---|---|
| “Local notification cần FCM token” | Local request không đi qua push provider | Dùng Android/iOS local scheduling API |
| “Push là HTTP server gọi trực tiếp app” | App có thể không chạy, APNs/FCM/OS quản lý delivery | Gửi qua provider và thiết kế state reconciliation |
| “Đặt notification lúc 15:00 chắc sẽ hiện đúng 15:00” | OS/permission/timezone/power policy hạn chế | Test real device, nói rõ guarantees |
| “WorkManager chạy định kỳ là cách đặt đồng hồ nhắc chính xác” | Deferred scheduler không cron | Dùng API thời gian hợp lệ hoặc đổi yêu cầu |
| “FCM HTTP 200 = user nhận và đọc” | Chỉ provider accepted | Phân biệt 5 mốc và metrics |
| “Silent push luôn chạy code trong iOS background” | iOS throttle/quota/force-quit/focus/background rules | Treat as hint, sync khi có cơ hội |
| “Không có banner = backend không duyệt” | Domain event độc lập transport/presentation | Fetch server current state |
| “FCM trên iOS không liên quan APNs” | APNs vẫn vận chuyển tới iOS | Cấu hình token mapping và entitlement |
| “Push token là user ID/password” | Token định tuyến installation, có thể rotate/share device | Registry auth, account scope và secret hygiene |
| “User logout làm mọi push cũ tự biến mất” | Message có thể đã queue/hiển thị | Payload ít nhạy cảm, unregister, auth tại tap |
| “Payload ghi APPROVED nên UI set APPROVED ngay” | Push có thể cũ/sai thứ tự | Fetch latest authenticated revision |
| “Tắt notification là xóa task” | Preference/presentation khác domain state | Giữ task/report, chỉ đổi behavior thông báo |
| “Mọi event phải phát banner” | Có thể gây double notifications và fatigue | Chọn in-app vs system theo ngữ cảnh |
| “Chỉ cần bật high priority là thông báo đảm bảo nhanh” | Quota/OS/network/permission vẫn giới hạn | Chọn priority đúng policy, thiết kế fallback |
| “Badge +1 mỗi khi callback chạy” | Callback có thể trùng/mất/sai thứ tự | Derive unread count từ nguồn sự thật |
| “Đã dismiss nghĩa là user hoàn thành” | Dismiss là tương tác UI, không là business action | Tách business state và notification state |
| “Dùng collapse để xóa event cũ trên server” | Collapse chỉ tối ưu message transport | Domain event/history vẫn bền |
| “Đặt full content vào push để khỏi gọi API” | Lộ dữ liệu qua lock screen/provider và có thể stale | Gửi opaque IDs + fetch có auth |
| “Simulator PASS nghĩa APNs production chắc chạy” | Môi trường và policy thật khác | Device validation tách biệt |

## 28. Câu hỏi tự kiểm tra

1. Điểm khác biệt cốt lõi về **nguồn kích hoạt** giữa local notification và push notification là gì?
2. Vì sao lời nhắc 15:00 cho TASK-071 phù hợp với local notification?
3. Vì sao trạng thái CV-071 vừa được duyệt trên backend phù hợp với push notification?
4. Push có cần thiết nếu user đang xem đúng màn báo cáo và app vừa fetch trạng thái không?
5. Có phải mọi notification đều cần kết nối mạng tại thời điểm hiển thị không?
6. Một local notification được đăng ký thành công có chứng minh người dùng đã thấy banner không?
7. FCM/APNs accepted khác với device presentation, notification tap và business read thế nào?
8. Vì sao NotificationManager.notify trên Android không thể tự lên lịch nhiều giờ trong tương lai?
9. Android notification channel dùng để làm gì và vì sao không nên tạo ID mới để bypass channel bị tắt?
10. POST_NOTIFICATIONS áp dụng trong những trường hợp Android nào và denied ảnh hưởng gì tới core feature?
11. Inexact AlarmManager và exact alarm khác nhau về kỳ vọng thời điểm và chính sách ra sao?
12. Vì sao một coroutine delay trong Activity không thay được local OS scheduling bền vững?
13. UNTimeIntervalNotificationTrigger khác UNCalendarNotificationTrigger ở mục đích nào?
14. iOS authorization authorized có chứng minh banner luôn xuất hiện bất chấp Focus không?
15. Một reminder 15:00 theo timezone địa điểm khác gì reminder 15:00 theo local timezone hiện tại?
16. DST có thể tạo những trường hợp nào cho lịch lặp 02:30?
17. Khi user đổi giờ nhắc hoặc hoàn thành task, vì sao handler cần kiểm revision/task state?
18. Khi app đã bị force-stop/force-quit, có nên cam kết OS vẫn gọi callback như foreground không?
19. Vì sao FCM trên iOS vẫn cần APNs?
20. Push token có thể đổi vì lý do nào và vì sao không được coi là user ID?
21. Một account có nhiều điện thoại, backend cần lưu token/subscription thế nào để không gửi sai người?
22. FCM data-only và notification message có cùng callback behavior ở background không?
23. Một silent/background push có thể dùng thay BGTaskScheduler làm cron chính xác không?
24. TTL và collapse key giúp gì và có thể gây mất tín hiệu nào nếu dùng sai?
25. Vì sao push payload nên mang eventId/reportId/revision thay vì full private note text?
26. Nếu backend APPROVED R14 rồi REVOKED R15, push R14 đến muộn thì UI phải xử lý thế nào?
27. Vì sao user tap một notification cũ sau logout không được mở dữ liệu account trước?
28. Một notification đã bị dismiss có nghĩa task đã DONE hay report đã READ không?
29. Tại sao badge count không nên tăng theo từng FCM callback?
30. Nếu user tắt marketing nhưng bật nhắc việc, ứng dụng cần giữ những lựa chọn nào?
31. Khi push provider báo invalid token, backend có được xóa domain event/report không?
32. Làm sao test rằng server commit đã đúng khi push bị drop vì thiết bị offline?
33. Trong fixture local 15:00 → 15:07, phép đo nào là 7 phút và vì sao không là SLA?
34. Trong fixture push 16:00:03 accepted → 16:09:20 presented, độ trễ là bao nhiêu?
35. Vì sao độ trễ 9 phút 17 giây không thể quy hết nguyên nhân vào FCM/APNs?
36. Một end-to-end notification test cần những bằng chứng nào ngoài provider HTTP 200?
37. Nếu permission bị denied, app vẫn có thể giúp người dùng làm gì trong màn hình?
38. Trường hợp nào nên ưu tiên in-app UI hơn một system banner?
39. Tại sao không thể kết luận “đã đọc” chỉ từ notification tap?
40. Nếu bài mới chỉ có unit tests mà chưa thử trên thiết bị thật, nên ghi trạng thái validation thế nào?

**Kết luận:** local notification và push notification có thể trông giống nhau với người dùng, nhưng **local bắt đầu từ dữ liệu và yêu cầu của ứng dụng trên thiết bị**, còn **push bắt đầu từ sự kiện và cơ chế gửi qua backend/FCM/APNs**. Cả hai phụ thuộc quyền, cài đặt và chính sách hệ điều hành; không bảo đảm hiển thị đúng phút, không thay thế local database/backend source of truth và không tự chứng minh người dùng đã đọc. Với Nhật ký hiện trường, hãy dùng **local** cho TASK-071 khi người dùng tự đặt giờ nhắc, dùng **push** cho sự kiện duyệt CV-071 từ server, giữ payload tối thiểu, kiểm tra owner và revision khi mở, đồng thời thiết kế offline/permission-denied fallback. **Tính đúng của nghiệp vụ phải tồn tại ngay cả khi không có notification nào xuất hiện.**








