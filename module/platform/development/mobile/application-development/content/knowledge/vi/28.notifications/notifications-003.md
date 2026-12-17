# Tích hợp kênh push phù hợp Android và Apple Push Notification service

Một người dùng ứng dụng **FieldNotes** vừa lưu phiếu kiểm tra thiết bị **N-102** khi điện thoại mất mạng. Sau đó, server xác nhận phiếu đã đồng bộ và nhóm phụ trách muốn gửi lời nhắc “Có nhận xét mới cho phiếu” tới điện thoại Android hoặc iPhone của người dùng. Nếu backend chỉ gọi API push rồi đánh dấu “đã đọc”, hoặc đưa toàn bộ nội dung khách hàng lên màn hình khóa, hoặc gửi lại thông báo cho người đã đăng xuất, hệ thống thông báo vừa sai nghiệp vụ vừa có rủi ro riêng tư.

**Push notification** là cơ chế gửi *tín hiệu hoặc nội dung hiển thị* tới một **app instance trên thiết bị**, không phải đường vận chuyển đáng tin cậy tuyệt đối cho database, cũng không phải lời xác nhận người dùng đã nhìn thấy hoặc thực hiện hành động. Trên nhiều thiết bị Android có Google Play services, ứng dụng có thể dùng **Firebase Cloud Messaging (FCM)**; trên iOS/iPadOS, hệ thống thông báo từ xa đi qua **Apple Push Notification service (APNs)**. Nếu ứng dụng iOS dùng Firebase Messaging, FCM thường đóng vai trò **gateway đến APNs**, không thay thế APNs ở tầng hệ điều hành.

Bài thuộc chương **Thông báo** trong module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK native, vòng đời ứng dụng, quyền, lưu trữ offline và tác vụ nền, đồng thời đánh giá khi nào chọn giải pháp đa nền tảng. Nội dung tập trung vào **tích hợp kênh push phù hợp Android và Apple Push Notification service**, gồm client, server, message types, permissions, credentials, token lifecycle, delivery semantics, privacy, phân phối offline-first và kiểm thử thực địa.

Các API và chính sách thay đổi theo SDK/OS. Tính đến lúc biên soạn, Firebase có **luồng FCM legacy AndroidConfig (v1) đang được hỗ trợ** và một đường **AndroidConfigV2 ở giai đoạn Early Access Preview (EAP)**; hai đường có semantics/callback khác nhau. Mọi mẫu mã cần đối chiếu với dependencies và tài liệu chính thức của **bản build hiện tại**. Đừng copy API EAP vào bản release như thể đã có trên tất cả SDK.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **FCM**, **APNs**, **local notification**, **push provider**, **notification permission**, **device token** và **business event**.
2. Vẽ sơ đồ server → provider → app/device và giải thích tại sao **provider accepted** không đồng nghĩa **delivered/displayed/opened/read**.
3. Thiết lập Android FCM bằng Firebase project, app registration, Gradle dependency, **FirebaseMessagingService** và quyền hệ điều hành.
4. Tạo **notification channels** Android 8+ với importance đúng, tôn trọng user overrides và khai báo **POST_NOTIFICATIONS** Android 13+.
5. Phân biệt Android **notification/data/mixed payload** và routing **foreground/background** của FCM legacy, cùng điểm khác của AndroidConfigV2 EAP.
6. Đăng ký/đổi/thu hồi **FCM registration token** theo vòng đời app, app installation và user/account/session.
7. Cấu hình iOS **Push Notifications capability**, provisioning, **aps-environment**, quyền UNUserNotificationCenter và đăng ký APNs device token.
8. Dùng **UNUserNotificationCenterDelegate** để xử lý thông báo khi foreground và hành động mở/deep link.
9. Gửi push APNs qua HTTP/2 và **provider JWT ES256** với topic, push type, priority, expiration, collapse ID phù hợp.
10. Gửi alert/background push theo đúng cấu trúc payload, và hiểu **silent/background push không phải lịch chạy job đáng tin**.
11. Thiết kế backend token registry, fan-out theo thiết bị, user preferences, opt-out, retry/backoff và cleanup token invalid.
12. Dùng **inbox/DB sync** làm nguồn sự thật cho dữ liệu quan trọng; push chỉ là tín hiệu để mở app hoặc đồng bộ.
13. Bảo vệ PII, app account isolation, màn hình khóa, deep links, OAuth/service credentials và notification analytics.
14. Kiểm thử đa thiết bị Android/iOS, permission denied, network offline, process killed, force quit, token rotated, Doze/Focus/DND, duplicate và out-of-order.
15. Hoàn thành bài tập FieldNotes có dữ kiện và đáp án độc lập, xác định số người nhận hợp lệ, collapse, TTL và điều kiện hiển thị đúng.

## 2. Từ business event đến notification: năm lớp cần tách

| Lớp | Ví dụ trong FieldNotes | Làm nhiệm vụ gì? |
|---|---|---|
| **Domain event** | COMMENT_CREATED(N-102, revision=7) | Điều đã commit trên server theo quy tắc nghiệp vụ |
| **Notification intent** | “Thông báo có nhận xét mới” cho người phụ trách | Quyết định user nào được nhận, độ ưu tiên và thời hạn |
| **Endpoint/token** | FCM token Android; APNs token hoặc FCM token iOS | Xác định app instance/kênh gửi; có thể thay đổi |
| **Transport/provider** | FCM hoặc APNs | Nhận yêu cầu và cố gắng vận chuyển theo OS policy |
| **Presentation/action** | System tray, Notification Center, user tap, inbox screen | Hiển thị, mở đúng phiếu, đánh dấu đã đọc nếu user thao tác |

Một phiếu N-102 có thể được server cập nhật dù mọi thiết bị đều offline; trạng thái phiếu phải được trả qua **API/DB sync**, không được tái tạo chỉ từ danh sách pushes đã đến.

### 2.1. Sơ đồ hệ thống

~~~mermaid
flowchart LR
    S["FieldNotes API / DB"] --> E["Transactional outbox: domain event"]
    E --> P["Push decision worker"]
    P --> R["Recipients + token registry"]
    R --> F["FCM HTTP v1 / Admin SDK"]
    R --> A["APNs HTTP/2 provider"]
    F --> D["Android app instance"]
    F --> I["iOS app via APNs"]
    A --> I
    D --> U["OS notification / user tap"]
    I --> U
    U --> Q["Authenticated GET latest state"]
    Q --> S
~~~

**Luồng push không phải giao dịch thay đổi phiếu.** Server nên commit domain event/outbox trước, gửi push sau. Client khi mở thông báo phải **đăng nhập/xác thực và tải dữ liệu hiện tại**, không lấy text trong payload làm quyết định nghiệp vụ có hiệu lực.

### 2.2. Các thời điểm khác nhau

~~~text
T0 Server commit comment revision 7.
T1 Outbox worker tạo push intent.
T2 Server nhận FCM message ID hoặc APNs HTTP 200.
T3 OS có thể chuyển notification đến app/device.
T4 OS có thể hiển thị theo permission/channel/Focus/settings.
T5 User có thể bấm vào notification.
T6 App xác thực, GET N-102 revision hiện tại.
T7 User mở nội dung và tự xác nhận đã đọc.

T2 không chứng minh T3.
T3 không chứng minh T4.
T4 không chứng minh T5.
T5 không tự chứng minh T7.
~~~

Nếu server báo “đã đọc” ngay khi provider HTTP 200, đó là lỗi dữ liệu. Nếu người dùng đã mở phiếu trước khi push tới, client phải kiểm revision/unread state rồi có thể bỏ qua lời nhắc cũ.

## 3. Chọn cơ chế theo mục đích: local, remote, visible, silent

| Nhu cầu | Phương án ưu tiên | Vì sao? |
|---|---|---|
| Nhắc hoàn thiện phiếu ở giờ user đã chọn | Local scheduled notification hoặc remote nếu lịch server quyết định | Không cần lời nhắc nào cũng đi qua mạng |
| Có nhận xét mới được server commit | Remote visible push + inbox/server state | Có thay đổi từ hệ thống khác |
| Sync offline khi mạng trở lại | WorkManager/BGTaskScheduler, app lifecycle, outbox | **Không dựa vào silent push để bảo đảm sync** |
| Có dữ liệu mới khi app không mở | Silent push best-effort, hoặc visible notification nếu user cần biết | Không hứa wake mỗi lần |
| Upload media đang chạy | In-app progress, OS background work/FGS nếu phù hợp | Push không đại diện tiến trình nội bộ |
| Cảnh báo an toàn cần được nhận chắc chắn | Cơ chế cảnh báo chuyên biệt, nhiều kênh và xác nhận | Push có thể bị trễ/chặn/mất |
| Trạng thái “đã đồng bộ” một lần trong UI | Local state từ server ACK/DB | Không cần push để lặp điều UI đã biết |

### 3.1. Notification message và data message

- **Visible notification:** nội dung dự định hiển thị qua OS; trên Android FCM legacy có đường tự render khi background, trên Apple thường là **aps.alert** với push type **alert**.
- **Data message:** tín hiệu máy cho app xử lý; không bảo đảm app được thức dậy, không gửi dữ liệu nhạy cảm hoặc lệnh bắt buộc hoàn thành ngay.
- **Mixed message:** có cả title/body và data để mở màn hình. Trên Android FCM legacy, background khác foreground; không giả mọi payload đều đi qua **onMessageReceived**.
- **Silent/background push Apple:** **aps.content-available: 1**, **apns-push-type: background**, priority **5**, không có alert/sound/badge trong aps; OS có thể throttle/không giao.
- **Local notification:** do app đặt lịch hoặc post qua OS trong điều kiện phù hợp; **không** cần FCM/APNs để sinh nội dung.

### 3.2. Push là hint, không là message queue bền vững

FCM/APNs có TTL/expiration, quotas, collapse semantics và OS background restrictions. Thiết bị có thể mất mạng, bị force-stop, user tắt notifications hoặc uninstall app. Đừng dùng chuỗi data pushes làm **sổ cái** thay đổi bắt buộc. Server nên cung cấp **sync cursor/version** để client tải bù khi mở/online.

### 3.3. Không lạm dụng silent push

Silent push gợi ý refresh, không là keep-alive hay scheduler chính thức. Apple có thể throttle/coalesce background notifications khi quá nhiều; Android Doze/App Standby/FCM priority cũng giới hạn. App lưu phiếu offline dùng **outbox + OS background APIs**, không cố gửi push mỗi 15 giây để đánh thức sync.

## 4. Quyết định sản phẩm cho FieldNotes

Giả sử FieldNotes có các event:

| Event server | Người nhận | Hiển thị? | Payload tối thiểu | Nguồn dữ liệu thật |
|---|---|---|---|---|
| COMMENT_CREATED | Người được giao xem N-102 | Visible nếu opt-in | type, noteId, revision, eventId | API đọc N-102 |
| ASSIGNMENT_CHANGED | Người mới nhận phiếu | Visible nếu phù hợp | assignmentId, eventId | API assignments |
| SYNC_ACK | Thiết bị upload | Thường **không cần push** | operationId nếu có lý do cross-device | Local outbox/HTTP response |
| POLICY_UPDATED | App instances được phép | Background hint nếu có | policyVersion | API policy |
| NOTE_DELETED | Các phiên được ủy quyền | Invalidate cache, có thể không visible | noteId, revision, eventId | API/tombstone DB |
| DAILY_SUMMARY | Người bật summary | Digest có TTL phù hợp | summaryId, eventId | API summary |
| SECURITY_REVOKED | Account/session bị thu hồi | Invalidate qua server state | Chỉ hint không chứa secret | Backend authorization |

**Không gửi toàn bộ phiếu, ảnh camera, vị trí chính xác hoặc token truy cập** trong notification body/data. Một điện thoại có thể hiện thông báo trên màn hình khóa, đồng hồ ghép đôi hoặc thiết bị khác.

### 4.1. Người nhận được quyết định ở server

App không được chọn recipients bằng userId do client tự gửi rồi để backend push tùy tiện. Backend kiểm **quyền xem phiếu, tenant, người được giao, user preferences và device records** khi xếp hàng và trước send để tránh gửi tới người đã bị thu hồi quyền.

### 4.2. Thiết bị và người dùng không giống nhau

Một user có thể dùng Android + iPhone + iPad; điện thoại có thể đăng xuất A rồi đăng nhập B; app instance có thể rotate FCM/APNs token. Device registry cần **account binding và session/installation identity**, không xem token là danh tính user vĩnh viễn.

## 5. Bảng thuật ngữ hai nền tảng

| Thuật ngữ | Ý nghĩa | Lỗi nhầm |
|---|---|---|
| **FCM registration token** | Địa chỉ app instance qua FCM | Không là JWT login, không vĩnh viễn |
| **APNs device token** | Địa chỉ app/device/environment trong APNs | Không dùng thay FCM token |
| **Firebase Installation ID (FID)** | Identity Firebase installation | Không đồng nghĩa user ID, có thể reset |
| **APNs provider auth token** | JWT ES256 do backend ký để gửi tới APNs | **Không phải** APNs device token |
| **APNs Auth Key (.p8)** | Khóa riêng do provider giữ cùng Key ID, Team ID | **Không** đưa vào app bundle |
| **Firebase service account** | Danh tính server gửi FCM HTTP v1 | **Không** nhúng private key JSON trong app |
| **Android notification channel** | Nhóm notification behavior do OS/user quản lý | Không phải FCM topic |
| **FCM topic** | Fan-out tới các app instances subscribe | Không là Android display channel |
| **APNs topic** | Bundle ID/identifier trong HTTP request | Không là Firebase topic |
| **APNs push type** | Loại alert, background, voip, liveactivity... | Không đổi background thành alert để lách priority |
| **Collapse ID/key** | Coalesce thông báo mới thay thế cũ | Không là business event ID |
| **TTL/expiration** | Hạn giữ/thử giao message | Không cam kết delivery trong hạn |
| **Deep link** | Mở màn hình sau user tap | Không được bỏ qua authorization |

## 6. Android: cấu hình FCM và xây dựng client push

Đường triển khai thông dụng trên Android có **Google Play services** là Firebase Cloud Messaging. Server gửi qua **FCM HTTP v1** hoặc **Firebase Admin SDK**, app dùng **Firebase Messaging SDK**; thiết bị sẽ nhận khi transport/OS cho phép. Trên AOSP hoặc thiết bị thiếu Google Play services, phải xem khả năng hỗ trợ và chiến lược riêng; **không gọi FCM là API bắt buộc tồn tại trên mọi Android**.

### 6.1. Chuỗi thiết lập

1. Tạo/chọn Firebase project đúng môi trường tổ chức.
2. Đăng ký Android app bằng **applicationId/package name** của release variant; kiểm staging và production nếu khác ID.
3. Tích hợp **Google services Gradle plugin** và file cấu hình client **google-services.json** thuộc đúng Firebase project/flavor.
4. Thêm Firebase Messaging SDK bằng Firebase BoM/dependency được hỗ trợ; áp minSdk, targetSdk và plugin versions chính xác.
5. Khai báo **FirebaseMessagingService** để xử lý token/data/foreground callbacks khi cần.
6. Tạo notification channels trước khi nhận thông báo đầu tiên nếu app dùng các kênh tùy chỉnh.
7. Xin quyền hiển thị thông báo tại thời điểm có ý nghĩa cho user trên Android 13+.
8. Gửi **registration token** lên backend qua authenticated API, gắn đúng installation/user.
9. Test trên thiết bị có Play services, không chỉ emulator không có Google APIs.
10. Không để **Firebase service-account private key** hoặc credentials gửi server trong app.

### 6.2. Gradle phụ thuộc minh họa

~~~kotlin
// app/build.gradle.kts — đoạn minh họa, không phải file hoàn chỉnh.
// Google services plugin và versions được quản lý ở cấu hình dự án.

plugins {
    id("com.android.application")
    id("com.google.gms.google-services")
}

dependencies {
    implementation(platform("com.google.firebase:firebase-bom:VERSION_FROM_CURRENT_DOCS"))
    implementation("com.google.firebase:firebase-messaging")
}
~~~

**VERSION_FROM_CURRENT_DOCS** là placeholder, **không phải version build chạy được**. Dùng version hiện hành tương thích dự án và kiểm xem AndroidConfigV2 EAP có dependency riêng hay chưa. Không tự đưa một EAP SDK vào release khi chỉ muốn legacy FCM messages. Một app dùng Play services còn cần kiểm hoạt động trên thiết bị/Android profile hiện có, không dựa duy nhất cấu hình Gradle.

### 6.3. Manifest service

~~~xml
<application>
    <service
        android:name=".notifications.FieldMessagingService"
        android:exported="false">
        <intent-filter>
            <action android:name="com.google.firebase.MESSAGING_EVENT" />
        </intent-filter>
    </service>
</application>
~~~

Manifest chỉ là **đoạn nằm trong application**, không chứa mọi permission và metadata của app. Khi dùng notification icon/color mặc định, xem cấu hình resource phù hợp. Đừng export FirebaseMessagingService ra ngoài chỉ vì muốn debug; FCM runtime tự có đường gọi component.

### 6.4. Firebase config không phải server credential

**google-services.json** chứa cấu hình app và định danh Firebase project, không phải private service-account key dùng để gửi FCM API. Dù vậy phải bảo vệ project khỏi abuse bằng cấu hình Firebase/backend/security rules thích hợp. **FCM HTTP v1 OAuth token/service account JSON** chỉ thuộc backend hoặc secrets manager, không bao giờ nhúng vào app.

### 6.5. Push transport vẫn hoạt động khi không có màn hình UI

FirebaseMessagingService có thể được khởi tạo trong tiến trình app khi message được giao; **không được giữ Activity/ViewModel reference** trong service. Phần xử lý data phải ngắn, có bounds; những thay đổi state bền vững dùng repository/WorkManager và authentication logic, không lệ thuộc Composable nào đang trên màn hình.

## 7. Android notification channels: kênh hiển thị không phải FCM topic

Android 8/API 26 trở lên yêu cầu **notification channel** để hiển thị các notifications thông thường. Channel thể hiện mục đích/importance/sound/vibration theo OS, sau khi tạo **người dùng có thể sửa hoặc tắt channel**. App không được “cưỡng ép” bật lại bằng code sau khi user đã quyết định.

### 7.1. Chọn channels theo ý nghĩa sản phẩm

| Channel ID ổn định | Tên UI | Importance đề xuất | Dùng cho |
|---|---|---|---|
| **field_updates** | Cập nhật phiếu | Default khi hợp lý | Nhận xét mới, phân công |
| **reminders** | Nhắc việc | Default/Low tùy UX | Nhắc hoàn thiện phiếu |
| **sync_status** | Đồng bộ | Low hoặc chỉ in-app | Trạng thái nền không khẩn |
| **security** | Bảo mật tài khoản | Theo mức nghiêm trọng và policy thực | Thông báo bảo mật đã được server xác thực |

**Không tự thêm một channel “critical” để bypass DND**. Importance mặc định là quyết định UX; có thể cần theo dõi phản hồi người dùng. Một số notifications bảo mật có thể cần nhiều kênh, nhưng không được dùng notification làm bảo đảm duy nhất user được cảnh báo.

### 7.2. Tạo channel trong Application startup

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun createFieldNotesChannels(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
        return
    }

    val manager = context.getSystemService(
        NotificationManager::class.java
    ) ?: return

    val updates = NotificationChannel(
        "field_updates",
        "Cập nhật phiếu",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        description = "Nhận xét và thay đổi phân công phiếu"
    }

    val reminders = NotificationChannel(
        "reminders",
        "Nhắc hoàn thiện phiếu",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        description = "Lời nhắc theo lựa chọn của bạn"
    }

    manager.createNotificationChannels(
        listOf(updates, reminders)
    )
}
~~~

Hàm idempotent theo **channel IDs**: gọi lại với cùng ID không ghi đè được mọi hành vi mà user đã sửa. Không tạo channel ID mới mỗi lần app update chỉ để bật lại âm/rung của người dùng. Nếu cần thay đổi chiến lược kênh, phải có migration giải thích rõ, không phá preferences cũ ngoài ý user.

### 7.3. Mapping server → Android channel

FCM legacy notification có thể dùng Android-specific **channel_id** với channel đã tạo. Nếu backend gửi một channel ID mà app chưa tạo trên Android 8+, OS/FCM có thể fallback/default hoặc không có hành vi như dự kiến tùy cấu hình. Cần **server-client contract** cho channel IDs; không cho backend đặt tùy tiện tên channel theo nội dung user nhập.

### 7.4. Notification group khác channel

- **Channel:** người dùng quản lý kiểu notification.
- **Notification group/bundle:** gom các thông báo liên quan trên UI.
- **FCM topic:** fan-out network tới nhiều app instances.
- **APNs topic:** bundle identifier/provider routing.
- **Business recipient list:** user IDs/roles có quyền được thông báo.

Không dùng tên channel làm căn cứ phân quyền hoặc gửi FCM cho nhiều người.

## 8. Android 13+: POST_NOTIFICATIONS và lựa chọn của người dùng

Từ Android 13/API 33, phần lớn app notifications cần quyền runtime **POST_NOTIFICATIONS** trên thiết bị phù hợp. **Quyền hiển thị không đồng nghĩa quyền kết nối FCM**: app có thể có registration token, dữ liệu có thể sync khi app foreground, nhưng notification không hiện vì user từ chối.

### 8.1. Manifest permission

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Đây là quyền **normal?** Không: từ Android 13 đây là **runtime permission** cần request trong điều kiện áp dụng. Có các **miễn trừ cụ thể** với một số loại notification như media-session/call self-managed theo policy, không dùng ngoại lệ để gửi lời nhắc nghiệp vụ.

### 8.2. Chỉ xin khi user hiểu giá trị

~~~text
User xem một phiếu và mở cài đặt "Nhắc việc"
  -> Giải thích thông báo phục vụ điều gì
  -> User chọn "Bật thông báo"
  -> App request POST_NOTIFICATIONS trên API >=33
  -> Granted: vẫn kiểm channel settings
  -> Denied: giữ tính năng offline/inbox/manual, không loop prompt
~~~

Không xin permission tại splash chỉ để tăng token registration. Khi user tắt riêng channel “Nhắc việc”, app vẫn có thể hiển thị “Bạn có lời nhắc” trong app khi foreground, nhưng **không tạo một channel mới để lách**.

### 8.3. Kotlin kiểm quyền và request

~~~kotlin
import android.Manifest
import android.os.Build
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun canPostNotifications(context: Context): Boolean {
    val permissionOk =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    return permissionOk &&
        androidx.core.app.NotificationManagerCompat
            .from(context)
            .areNotificationsEnabled()
}
~~~

Đây là **precondition tổng quát**, chưa kiểm importance của từng channel. Trong Activity/Compose, dùng Activity Result API để request permission từ **user action** và hiển thị lý do; không tự request trong FirebaseMessagingService.

### 8.4. Android 13 với targetSdk cũ

Trên Android 13, app target API 32 trở xuống có thể bị OS tự quản lý **thời điểm permission prompt** quanh lần tạo channel. Nếu channel đầu tiên chỉ được tạo khi notification tới trong background, user có thể không thấy prompt và thông báo bị mất. Do đó tạo channels **khi app foreground/đã có ngữ cảnh phù hợp**, và nâng targetSdk hợp lý để kiểm soát UX theo quy định hệ điều hành.

### 8.5. Notification permission denied không đồng nghĩa “không được có inbox”

Remote push là phương tiện UX. Các phiếu/nhận xét vẫn đến server và phải sync khi app mở. Không xóa inbox, chặn đăng nhập hoặc coi user đã bỏ lỡ công việc vì họ tắt system notifications.

## 9. Android: lấy FCM token và đăng ký lên server

FCM **registration token có thể thay đổi** do cài lại app, xóa dữ liệu, khôi phục, security rotation hoặc cập nhật FCM services. Một lần lấy token ở màn hình login **không đủ**. App cần nhận **onNewToken** và đồng bộ endpoint với backend sau khi user/session được xác thực.

### 9.1. Lấy token hiện tại

~~~kotlin
import com.google.firebase.messaging.FirebaseMessaging

fun refreshFcmEndpoint(
    onToken: (String) -> Unit,
    onError: (Exception) -> Unit
) {
    FirebaseMessaging.getInstance().token
        .addOnSuccessListener { token ->
            onToken(token)
        }
        .addOnFailureListener { error ->
            onError(error)
        }
}
~~~

Token là **địa chỉ push**, không là bearer access token được dùng để đăng nhập. Không log token thô, không gửi qua analytics hoặc dán vào error reports. Hàm minh họa callback; production phải gắn authentication/account/installation và retry phù hợp nếu network lỗi.

### 9.2. onNewToken và user/account scope

~~~kotlin
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

class FieldMessagingService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        super.onNewToken(token)

        // Enqueue authenticated endpoint sync theo account hiện tại.
        // Nếu chưa login: lưu token an toàn ở mức installation,
        // không tự bind vào user cũ hoặc upload vô danh tùy tiện.
        PushEndpointSync.schedule(applicationContext)
    }

    override fun onMessageReceived(message: RemoteMessage) {
        super.onMessageReceived(message)

        // Nhận FCM legacy messages khi SDK gọi callback này.
        PushMessageRouter.handle(
            applicationContext,
            message.data
        )
    }

    override fun onDeletedMessages() {
        super.onDeletedMessages()
        FullContentSync.schedule(applicationContext)
    }
}
~~~

**PushEndpointSync, PushMessageRouter, FullContentSync** là interfaces/ứng dụng giả định, **chưa được định nghĩa** trong snippet. Code nhằm chỉ rõ **điểm gắn callbacks**, không phải bản APK tự chạy được. Không làm HTTP network dài trên main thread hoặc trong callback đang bị OS giới hạn; có thể schedule WorkManager khi phù hợp.

### 9.3. Backend đăng ký endpoint

~~~text
POST /me/push-endpoints
Authorization: Bearer <USER_ACCESS_TOKEN>
Body (minh họa):
  installationId  : app-scoped opaque ID
  provider        : fcm
  platform        : android
  token           : <FCM_REGISTRATION_TOKEN>
  appId           : com.example.fieldnotes
  tokenObservedAt : ISO timestamp
  notificationsOptIn : true/false
~~~

Backend xác thực user, **không tin userId từ body**; upsert theo installation/provider/token, chống bind cùng token cho tài khoản cũ khi user đổi account. Cần giới hạn tokens theo device và retention policy; các device records không hoạt động nên được cleanup dần, không giữ vô thời hạn.

### 9.4. Logout và token rotation

- **Logout:** hủy binding token ↔ user ở backend qua authenticated request; bỏ cached secret và invalid queued actions; nếu offline, đánh dấu pending unbind và chặn hiển thị dữ liệu account cũ tại client. Server cũng cần session revocation, không chỉ tin unbind hoàn tất.
- **Token rotated:** gửi token mới, deprecate token cũ theo installation/session; không tạo hai recipients cho cùng app instance.
- **App reinstall:** có thể là installation mới, cần re-register khi user đăng nhập.
- **FCM unregistered/invalid:** server xóa hoặc disable endpoint **chỉ khi lỗi xác định token invalid**, không xóa từ timeout/transient network.
- **Push disable:** tôn trọng user preferences/OS permission, không nhất thiết phải delete FCM token; tùy privacy strategy, giữ endpoint chỉ cho những loại message đúng policy.

## 10. Android: phân luồng FCM legacy theo app state

**FCM legacy AndroidConfig (v1)** hiện có semantics khác nhau theo **notification/data/mixed** và app đang foreground/background. Đây là điểm gây lỗi “onMessageReceived không chạy” phổ biến nhất. Bảng sau áp dụng **legacy AndroidConfig**, không tự sao chép cho AndroidConfigV2.

| Legacy payload | App foreground | App background | Khi user tap |
|---|---|---|---|
| **notification** | **onMessageReceived** (app có thể quyết định UI) | FCM/OS thường hiển thị lên system tray | Mở launcher hoặc intent định nghĩa |
| **data** | **onMessageReceived** | **onMessageReceived** khi được OS giao và app có cơ hội xử lý | App tự định nghĩa hành vi/notification nếu muốn |
| **notification + data** | **onMessageReceived** | Notification đi system tray; data nằm trong extras của launch Activity intent | Client đọc dữ liệu từ intent khi mở |
| **no message** | Không có callback | Không có callback | Không có tap |

**Điều kiện:** callback không được bảo đảm nếu app bị force-stop, thiết bị thiếu dịch vụ, OS giới hạn, message expired/collapsed, hoặc provider không giao. Trong foreground, SDK không tự hiện một visible notification cho mọi luồng legacy; app có thể render banner riêng hoặc post OS notification theo user preferences.

### 10.1. Ví dụ legacy visible + data payload

~~~json
{
  "message": {
    "token": "FCM_REGISTRATION_TOKEN_PLACEHOLDER",
    "notification": {
      "title": "Có cập nhật phiếu",
      "body": "Mở FieldNotes để xem chi tiết"
    },
    "data": {
      "type": "COMMENT_CREATED",
      "noteId": "N-102",
      "revision": "7",
      "eventId": "EV-102-7"
    },
    "android": {
      "notification": {
        "channel_id": "field_updates",
        "tag": "note-N-102"
      },
      "ttl": "3600s",
      "priority": "NORMAL"
    }
  }
}
~~~

**Tất cả giá trị là minh họa**. Trên FCM HTTP v1, **data map gồm các giá trị string**; không đưa nested PII/raw JWT vào data. **Tag** có thể giúp replace notification cùng note trên thiết bị, nhưng không thay dedupe backend. **TTL một giờ** chỉ là thời hạn vận chuyển, không có nghĩa notification sẽ hiện trong một giờ. Firebase project/SDK phải hỗ trợ field đúng version.

### 10.2. Trong foreground

App nhận RemoteMessage, kiểm:
1. payload type/action nằm trong **allowlist**;
2. user/session hiện hành vẫn có quyền xem note;
3. note đang mở có cần system notification hay chỉ in-app chip;
4. revision so với local DB để tránh “có cập nhật mới” khi user đã đọc bản mới hơn;
5. channel & POST_NOTIFICATIONS user settings nếu muốn post OS notification;
6. không tự đánh dấu read hoặc giao dịch SavedLocally chỉ từ payload.

### 10.3. Trong background với notification+data

FCM legacy có thể tự đưa notification vào tray, không gọi **onMessageReceived** để app tự xử lý. Khi người dùng tap, launcher Activity hoặc PendingIntent sẽ có data extras theo contract; app cần đọc **onCreate/onNewIntent** phù hợp và chuyển tới **authenticated deep-link router**. Không chờ onMessageReceived để mở N-102 trong kịch bản này.

### 10.4. Trong background với data-only

FCM legacy gọi onMessageReceived trong điều kiện OS cho phép, nhưng **không bảo đảm callback tức thì hoặc chắc chắn**. Tác vụ dài như tải ảnh/kéo dữ liệu phải chuyển sang WorkManager. Nếu business cần user thấy thông tin, hãy dùng **visible notification message** thay vì cố dùng high-priority data để tự làm UI push ở mọi hoàn cảnh.

### 10.5. onDeletedMessages là tín hiệu cần full sync

Firebase có thể gọi **onDeletedMessages** khi nhiều messages đang chờ bị mất/queue tràn hoặc app đã offline lâu trong những điều kiện mô tả. Cơ chế này **không phải mỗi lần message bị drop đều có callback**. Khi nhận, schedule **full state synchronization** từ server theo cursor/ETag, không cố tái tạo events từ payload mất. Đây là lý do push không được làm event log bền vững.

## 11. AndroidConfigV2: đường Firebase mới ở giai đoạn EAP

Tài liệu Firebase hiện hành mô tả **AndroidConfigV2** với **RemoteNotification** và **BackgroundSync**. Mục tiêu là điều phối visible notifications tốt hơn khi app background và cho phép xử lý tùy chỉnh bằng callback rõ ràng. Tuy nhiên hướng dẫn Firebase hiện cho thấy **EAP SDK/distribution**, nên code bên dưới chỉ bàn về **kiến trúc và migration**, không sử dụng class EAP trong mẫu APK nền tảng đang ổn định.

### 11.1. Điểm khác với legacy

| AndroidConfig legacy (v1) | AndroidConfigV2 (EAP) |
|---|---|
| Body request có **android** config | Body có **android_v2** config |
| notification/data/mixed, routing phụ thuộc foreground/background | Dùng loại **remote_notification** hoặc **background_sync** |
| Visible notification background thường OS xử lý, callback không giống foreground | **RemoteNotification** được thiết kế để hiển thị tự động cả foreground/background theo chính sách mới |
| **onMessageReceived** cho đa số data/foreground legacy | **onNotificationReceived / onBackgroundSyncReceived** trên SDK EAP |
| Data-only có thể dùng làm sync hint | BackgroundSync có semantics chuyên dụng cho refresh nền, không post visible notification |
| App tự post bằng NotificationManager khi cần | V2 callback tùy biến có **NotificationResponse / FcmNotificationManager**, fallback và timeout theo SDK EAP |

### 11.2. Không trộn payload/callback theo nửa vời

Trong thử nghiệm migration:

1. Đọc đúng **Firebase SDK EAP release notes** và hướng dẫn server **android_v2**.
2. Nâng phiên bản Android client trong một branch riêng, không thay service đang chạy production một cách mù.
3. Dùng V2 **remote_notification** cho sự kiện hiển thị; không giả background_sync sẽ chạy ngay.
4. Implement **onNotificationReceived** và **onBackgroundSyncReceived** theo signatures của SDK thực tế; callback v1 có thể là fallback trên thiết bị cũ.
5. Giữ **message eventId, note revision, account isolation** giống domain model cũ, không giao business correctness cho transport.
6. Test foreground, background, app force-stop, Android permissions, user channel overrides, Doze, provider failures.
7. Chỉ migrate dần khi release SDK/SDK contract đã được kiểm và phù hợp product rollout.

### 11.3. Đừng hardcode các ngưỡng EAP thành SLA sản phẩm

Tài liệu EAP có thể mô tả **processing timeout** và **notification suppression limits** cho remote_notification tùy biến. Chính Firebase lưu ý những thông số này **có thể thay đổi trước General Availability**; đừng xây SLA hay security control chỉ dựa vào các số EAP. Trên V2, việc chọn “silence” khi user đã đọc note phải theo đúng SDK/OS, nhưng data/event logic vẫn cần chắc chắn khi fallback notification được post.

### 11.4. Khi nào chưa nên chuyển?

Nếu app đã triển khai legacy FCM đúng, đang release ổn định và chưa kiểm được SDK EAP trên các thiết bị mục tiêu, **tiếp tục giữ legacy path đã kiểm chứng** và lên kế hoạch migration rõ. Không gán “obsolete” cho legacy khi tài liệu Firebase nói đang hỗ trợ, không vô tình deploy hai notification renderers cho một message.

## 12. Android: xây notification đúng UX và bảo vệ deep link

Một notification đúng có title/body ngắn, channel hợp lý, icon hợp lệ, notification ID/tag ổn định nếu muốn update, group khi có nhiều messages, và **PendingIntent** để mở app khi user tap. Nên có lời nhắc rõ **chưa đọc**, không hiển thị dữ liệu nhạy cảm không cần thiết.

### 12.1. Xây NotificationCompat cho data/foreground tự xử lý

~~~kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

fun buildNoteUpdateNotification(
    context: Context,
    noteId: String,
    eventId: String,
    displayTitle: String,
): android.app.Notification {
    val intent = Intent(
        context,
        MainActivity::class.java
    ).apply {
        action = "com.example.fieldnotes.OPEN_NOTE"
        putExtra("noteId", noteId)
        putExtra("eventId", eventId)
        flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or
            Intent.FLAG_ACTIVITY_CLEAR_TOP
    }

    val flags = PendingIntent.FLAG_UPDATE_CURRENT or
        if (Build.VERSION.SDK_INT >= 23) {
            PendingIntent.FLAG_IMMUTABLE
        } else {
            0
        }

    val pending = PendingIntent.getActivity(
        context,
        /* requestCode = */ eventId.hashCode(),
        intent,
        flags
    )

    return NotificationCompat.Builder(
        context,
        "field_updates"
    )
        // Tạo app_icon_notification dạng small monochrome hợp lệ.
        .setSmallIcon(R.drawable.app_icon_notification)
        .setContentTitle(displayTitle)
        .setContentText("Mở ứng dụng để xem chi tiết")
        .setContentIntent(pending)
        .setAutoCancel(true)
        .setCategory(NotificationCompat.CATEGORY_MESSAGE)
        .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
        .build()
}
~~~

**Lưu ý:** **MainActivity**, **R.drawable.app_icon_notification** là ký hiệu dự án giả định; cần tạo resources/class thật. **requestCode hashCode** chỉ để minh họa sự phân biệt giữa PendingIntents, không đảm bảo duy nhất không va chạm; ứng dụng sản xuất nên có ID/mapping ổn định hoặc data URI riêng trong Intent, và quản lý update/remove theo notificationID. Không post notification nếu permission/channel policy không cho phép. Trên Android 12+, dùng **immutable PendingIntent** khi app không cần OS điền extras; đây khác trường hợp **FCM/Geofencing mutable** đặc biệt.

### 12.2. Không mở màn hình nhạy cảm chỉ từ noteId

~~~text
Notification tap -> Activity intent noteId=N-102
  -> Resolve current authenticated session
  -> Verify note belongs to user's tenant
  -> Fetch latest note via authorized repository
  -> If deleted/forbidden: show safe unavailable state
  -> If allowed: show note and unread state
~~~

App không được coi noteId trong Intent là quyền được đọc note; Android Intent có thể được gửi từ nhiều entry points. Khi logout hoặc đổi tenant, một pending tap cũ phải **không render cache của account trước**. Universal/deep links trên iOS cũng tuân thủ nguyên tắc này.

### 12.3. Android notification trampolines

Trên Android 12/API 31+, hệ điều hành hạn chế kiểu **notification trampoline** nơi user tap vào notification nhưng PendingIntent chạy qua BroadcastReceiver/service rồi mới tự start Activity. Ưu tiên **PendingIntent.getActivity** mở Activity hợp lệ, rồi xử lý auth/routing. Không làm notification tap chạy network kéo dài trong BroadcastReceiver.

### 12.4. Back stack, đa phiên và tap lặp

- Intent từ notification có thể đến **onCreate** hoặc **onNewIntent** khi Activity đang có instance.
- Tránh mở hai bản N-102 do user tap hai lần/OS recreate.
- Nếu user đã login tài khoản khác, **không khôi phục** màn hình thông báo cũ với cached sensitive data.
- Dùng app navigation state/back stack đúng Android TaskStackBuilder/Navigation semantics khi cần.
- Thông báo được xóa khỏi shade không có nghĩa user đã đọc nội dung.
- Khi notification đã cũ so với server revision, UI tải latest state; có thể không còn lời nhắc nào cần hiển thị.

## 13. Android data-only push, Doze và công việc nền

### 13.1. Tại sao onMessageReceived phải ngắn?

FCM callback có thời gian xử lý **hạn chế**; app process có thể bị OS dừng khi background, và một số priority chỉ cho thêm thời gian ngắn. Không fetch video/ảnh lớn, không chạy DB migration dài và không dựa vào coroutine GlobalScope để hoàn thành tác vụ sau callback.

~~~text
Data push received:
  Validate type, version, session/account.
  Enqueue content refresh with WorkManager.
  Return promptly.

WorkManager when OS schedules:
  Authenticate.
  Fetch server sync cursor.
  Apply DB transaction idempotently.
  Update inbox/unread state.

UI when foreground:
  Observe DB and render latest content.
~~~

### 13.2. WorkManager không có deadline đúng thời điểm

WorkManager là cách schedule công việc **bền hơn một callback RAM**, không bảo đảm luôn chạy ngay. OS có thể trì hoãn do Doze, pin, mạng hoặc background restrictions. Vì vậy **business correctness** phụ thuộc việc đồng bộ khi có mạng/foreground và server giữ state, không dựa vào một push wake kịp thời.

### 13.3. High priority không được dùng để “giữ app sống”

FCM **HIGH** dành cho thông báo **cần hiển thị cho người dùng đúng lúc** theo guideline, không dành để gọi server mỗi vài giây. Lạm dụng high priority data messages mà không tạo user-visible notifications có thể bị FCM deprioritize hoặc thay xử lý theo behavior provider. Chọn **NORMAL** cho đồng bộ nền không khẩn, có WorkManager/backoff.

### 13.4. Những tình huống callback không xảy ra

- App force-stopped bởi user/OS; Android có hạn chế nhận message cho tới khi mở lại.
- Thiết bị offline lâu, message hết TTL/collapsed.
- User tắt thông báo: transport có thể vẫn tồn tại, nhưng system UI không hiện.
- App instance bị uninstall hoặc token invalid.
- OS/Play services thay đổi đường delivery, cần fallback logic.
- App process chưa kịp giữ thời gian xử lý hoặc bị kill.
- AndroidConfigV2 EAP và legacy behavior bị nhầm khi upgrade.

Không dùng **absence of callback** để kết luận người dùng không được phân công, chưa tới công trường hoặc không có nhận xét mới. Server API vẫn là nguồn sự thật.

## 14. Priority, TTL, collapse và topic: chọn theo thông tin

### 14.1. Chiến lược cho các loại push

| Loại | Priority | TTL/expiration minh họa | Collapse | Lý do |
|---|---|---|---|---|
| COMMENT_CREATED | Normal/visible khi phù hợp | 1–24 giờ tùy UX | Theo note nếu chỉ cần latest | Không làm “đã đọc” từ send |
| ASSIGNMENT_CHANGED | Visible, cần thời gian hợp lý | Theo deadline business | Theo assignment nếu latest replaces old | Không gửi khi quyền bị thu hồi |
| DAILY_SUMMARY | Normal | Trước digest tiếp theo | Per-user digest day | Chỉ một summary có giá trị |
| POLICY_UPDATED | Background hint thấp | Ngắn, cập nhật lại lúc app mở | Một key policy-version | Không bắt buộc wake |
| SECURITY_REVOKED | Server-side auth enforcement; push chỉ hint | Ngắn nếu có push | Theo session | Không coi push là revoke mechanism |
| LOCATION_REMINDER | Local/geo channel nếu được OS giao | Theo ca làm việc | Per site | Không lặp nếu user disabled |

Các TTL là **giả định UX**, không phải thông số hệ thống bắt buộc. Nếu đã hết hạn nhận xét cần user đọc, **server inbox vẫn giữ sự kiện** ngay cả khi notification hết TTL.

### 14.2. Collapse key không phải event store

Nếu backend gửi COMMENT_CREATED cho N-102 revision 7, 8, 9 trong vài giây:
- một **collapse tag/key theo note** có thể giúp hiển thị lời nhắc mới nhất thay cho hàng loạt pushes;
- nhưng app không được xem message revision 9 là đã nhận đủ 7 và 8;
- khi mở app, GET server state revision mới nhất (và danh sách unread nếu cần);
- event IDs vẫn được lưu trên server theo nghiệp vụ.

Android notification **tag**, FCM **collapse_key** và APNs **apns-collapse-id** có vùng ý nghĩa chồng lấn nhưng không phải cùng một cơ chế, không đảm bảo thứ tự/vận chuyển chính xác.

### 14.3. FCM topics: không dùng để phân quyền nội dung bí mật

Topics hữu ích cho thông báo **công khai/phạm vi rộng** có thể cho phép fan-out, ví dụ cập nhật tính năng không nhạy cảm. Với phiếu/nhận xét riêng của công ty, **không** publish nội dung bí mật tới một topic có thể subscribe bởi client ngoài ACL. Backend nên tra **user recipients + device tokens được ràng buộc đúng** và kiểm quyền ở thời điểm gửi.

### 14.4. Thời hạn chính xác khác lịch chạy nền

TTL/expiration quyết định provider cố giữ notification bao lâu khi chưa giao được, **không là deadline** OS phải hiển thị. Android FCM TTL tính theo server API, APNs **apns-expiration** thường là Unix timestamp giây; đừng nhầm seconds duration với absolute epoch.

### 14.5. Notification dedupe riêng với data/event dedupe

Một user có thể có ba thiết bị: có ba notification entries là điều được thiết kế, không nhất thiết là duplicate. Tuy nhiên cùng một thiết bị có thể nhận callback lặp hoặc backend retry send:
- store **business eventId** để tránh xử lý domain action hai lần;
- dùng **notification ID/tag** để update UI thay vì post trùng khi cần;
- **server send attempts** có idempotency trong outbox;
- click tracking có **action ID** riêng, không suy một tap duy nhất hay số lần user đọc từ send API.

## 15. iOS: APNs, entitlement và provision đúng environment

Mọi remote notification được hệ điều hành iOS xử lý thông qua **APNs**, dù backend gửi trực tiếp đến Apple hay gửi qua **FCM trên iOS**. App cần được phép nhận remote notifications trong App ID/provisioning và đăng ký thiết bị qua OS; server cần credential APNs hợp lệ và **device token thuộc đúng bundle/environment**.

### 15.1. Ba bên với ba loại danh tính

~~~text
iPhone / FieldNotes iOS:
  Bundle ID: com.example.fieldnotes
  aps-environment: development hoặc production
  APNs device token: token của app/device/environment

Backend provider:
  Apple Team ID
  APNs Auth Key ID
  APNs Auth Key private .p8 (server secret)
  APNs provider JWT (short-lived)

APNs:
  Development: api.sandbox.push.apple.com
  Production : api.push.apple.com
  Validates topic, auth, environment, token, push type
~~~

**APNs device token** là địa chỉ đích, **không phải** JWT gửi server. Key **.p8** chỉ dùng ở provider server/secrets manager, không đi trong app IPA/Info.plist.

### 15.2. Cấu hình Xcode và Apple Developer

1. Bật **Push Notifications capability** cho đúng App ID trong Apple Developer portal.
2. Bật **Push Notifications** trong Signing & Capabilities của app target (iOS).
3. Kiểm **aps-environment entitlement** có giá trị đúng development/production trong ứng dụng đã ký.
4. Nếu dùng **background push**, bổ sung Background Modes → **Remote notifications** cho target phù hợp; không bật mọi background modes dự phòng.
5. Cấu hình backend **APNs Auth Key (.p8), Key ID, Team ID**, Bundle ID và environment tương ứng.
6. Với Notification Service Extension hoặc Live Activity, cấu hình targets/entitlements riêng đúng yêu cầu API.
7. Test **development build và release/TestFlight** theo environment thật, không hoán đổi device tokens giữa sandbox/production.

### 15.3. Build configuration ảnh hưởng delivery

Một app đã có code đăng ký token nhưng ký sai provisioning/capability vẫn có thể báo **didFailToRegisterForRemoteNotificationsWithError**. Trên iOS thực, **aps-environment** được xác lập bởi quá trình signing; không phải chuỗi tùy chọn trong runtime settings. TestFlight và App Store distributions dùng **production APNs** theo cấu hình phù hợp, không suy APNs sandbox chỉ vì build đang trong giai đoạn thử nghiệm.

### 15.4. APNs topic không phải nhãn nhóm nội dung

APNs header **apns-topic** của push alert/background thông thường là **app Bundle ID**, ví dụ com.example.fieldnotes. Một số push types chuyên biệt có topic suffix/entitlement riêng. Không dùng tên nhóm người nhận hay tên Android channel làm apns-topic.

### 15.5. Apple device token có thể thay đổi

APNs registration token có thể đổi sau restore, reinstall, thay đổi system configuration hoặc vì lý do khác. Apple khuyến nghị app **đăng ký với APNs khi khởi chạy** và cập nhật provider server theo callback, thay vì gán token của lần cài trước vào user mãi mãi. Không hardcode token trong backend migrations.

## 16. iOS: xin quyền thông báo và kiểm cài đặt thực

**UNUserNotificationCenter** điều khiển quyền hiển thị **alert, sound, badge**, categories và delivery settings. **Quyền hiển thị** khác với **registerForRemoteNotifications** để lấy APNs token. Một app có thể đăng ký remote notifications ngay cả khi người dùng không cho phép alert/badge/sound, nhưng phải xử lý sự khác nhau và tôn trọng UX.

### 16.1. Quy trình đề xuất

~~~text
User mở cài đặt "Nhận cập nhật phiếu"
  -> Giải thích lợi ích và loại thông báo.
  -> Kiểm notificationSettings hiện có.
  -> Nếu notDetermined: requestAuthorization.
  -> Nếu granted/authorized: cho user chọn loại update.
  -> Nếu denied: không lặp prompt liên tục;
     hiển thị cách bật Settings khi user chủ động muốn.
  -> Bất kể permission: dữ liệu phiếu/inbox vẫn sync khi app mở.
~~~

Không xin quyền ngay khi splash chỉ để tăng opt-in; user cần hiểu app sẽ gửi loại thông báo nào. Một app có thể vẫn cần register APNs token vì silent background remote hints, nhưng **không dùng đăng ký token như sự đồng ý nhận marketing**.

### 16.2. Swift requestAuthorization

~~~swift
import UserNotifications
import UIKit

func requestVisibleNotificationPermission() {
    let center = UNUserNotificationCenter.current()

    center.requestAuthorization(
        options: [.alert, .sound, .badge]
    ) { granted, error in
        if let error {
            // UI/report: không thể hoàn tất permission request.
            // Không log token hay thông tin nhạy cảm.
            return
        }

        DispatchQueue.main.async {
            // Cập nhật UI/settings từ granted.
            // Đăng ký APNs token nếu product/session cần và
            // quyền/capability cho phép.
            _ = granted
        }
    }
}
~~~

Không chèn toàn bộ network token registration vào callback này rồi mặc định user đã login; tách **permission state** khỏi **token lifecycle**, account/session auth và network retry.

### 16.3. Các trạng thái authorization

| Trạng thái Apple | Ý nghĩa | App behavior |
|---|---|---|
| **notDetermined** | User chưa quyết định | Có thể giải thích và request theo ngữ cảnh |
| **denied** | User không cho hiển thị | Không spam prompt; inbox vẫn dùng |
| **authorized** | Được phép theo loại và settings | Kiểm cụ thể alert/sound/badge/Focus |
| **provisional** | Delivery ít gây chú ý khi dùng provisional auth hợp lệ | Không tự giả người dùng đã bật prominent alerts |
| **ephemeral** | Dành cho trải nghiệm App Clip phù hợp | Không coi là full long-term authorization |

**Time Sensitive notifications** và **Critical Alerts** có quy định/entitlements và mức độ phù hợp riêng. Đừng phân loại mọi lời nhắc công việc là Critical Alert hoặc tìm cách bypass Focus. Một số loại cần entitlement do Apple phê duyệt; app FieldNotes thông thường không nên giả có.

### 16.4. Đọc lại settings sau khi user quay về từ Settings

~~~swift
import UserNotifications

func refreshNotificationSettings(
    onSettings: @escaping (UNNotificationSettings) -> Void
) {
    UNUserNotificationCenter.current()
        .getNotificationSettings { settings in
            DispatchQueue.main.async {
                onSettings(settings)
            }
        }
}
~~~

Authorization có thể còn enabled nhưng alert sound/badge hoặc **Notification Summary/Focus** thay đổi, dẫn đến cách trình bày khác. App nên báo đúng “Quyền thông báo đã bật, có thể bị Focus/trạng thái thiết bị trì hoãn” khi phù hợp, thay vì hứa đã gửi là sẽ phát chuông.

### 16.5. Notification categories/actions khác topic

UNNotificationCategory có các action như “Mở phiếu” hoặc “Đánh dấu đã đọc”; categories là **ngữ nghĩa hành động trên thiết bị**, không là APNs topic/fan-out. Hành động nguy hiểm phải xác thực và kiểm latest server state; không làm “duyệt phiếu” chỉ từ action identifier không cần backend authorization.

## 17. iOS: đăng ký APNs device token theo app lifecycle

Sau khi cấu hình capability, app gọi **UIApplication.shared.registerForRemoteNotifications()** để nhận một APNs device token. Callback đến AppDelegate với success/failure. Đó là **token của app instance**, không nói user đã bật visible alerts.

### 17.1. AppDelegate mẫu

~~~swift
import UIKit
import UserNotifications

final class FieldNotesAppDelegate: NSObject, UIApplicationDelegate {

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions options:
            [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        UNUserNotificationCenter.current().delegate =
            NotificationPresentationDelegate.shared

        // Chỉ gọi khi đã cấu hình Push Notifications.
        // Việc hiển thị alert vẫn tuân thủ user authorization.
        application.registerForRemoteNotifications()
        return true
    }

    func application(
        _ application: UIApplication,
        didRegisterForRemoteNotificationsWithDeviceToken token: Data
    ) {
        let hex = token
            .map { String(format: "%02x", $0) }
            .joined()

        // Lưu/gửi token với endpoint type=apns và environment
        // đã xác định từ provisioning/build.
        // Chỉ bind user sau authenticated session.
        PushEndpointCoordinator.shared.receivedApnsToken(hex)
    }

    func application(
        _ application: UIApplication,
        didFailToRegisterForRemoteNotificationsWithError error: Error
    ) {
        PushEndpointCoordinator.shared.registrationFailed(error)
    }
}
~~~

**NotificationPresentationDelegate, PushEndpointCoordinator** là các type ứng dụng giả định chưa được định nghĩa. Ví dụ thể hiện **callbacks và trách nhiệm**, không phải một app SwiftUI/UIKit hoàn chỉnh. Nếu dùng SwiftUI App lifecycle, nối AppDelegate bằng **UIApplicationDelegateAdaptor** theo đúng actor isolation/toolchain.

### 17.2. Hex encoding token đúng

APNs device token là **Data bytes**; khi gửi server trực tiếp, encode sang chuỗi hex ổn định theo yêu cầu API của backend. **Không** dùng description của Data hoặc sao chép token từ log bị cắt; không coi token dài cố định trên mọi OS.

### 17.3. Token registration và account state

~~~text
App starts, APNs callback returns token T-apns-7.
  User chưa login -> chưa bind vào tài khoản.

User login A.
  Authenticated POST /me/push-endpoints, provider=apns.

User logout A.
  Backend unbind token khỏi A; app clears session cache.
  Token có thể vẫn còn ở OS/app installation.

User login B trên cùng thiết bị.
  Backend bind token vào B, không gửi nội dung A cho B.

APNs token changes to T-apns-8.
  Replace endpoint safely, revoke stale token mapping.
~~~

Nếu offline vào lúc logout, app phải có **local privacy guard** không hiển thị payload nhạy cảm và server phải dựa vào **session revocation/ACL**, không chỉ unbind request từ app đã offline.

### 17.4. Sandbox và production không giao hoán

APNs token lấy từ development entitlement phải được gửi tới **sandbox endpoint**, token production tới **production endpoint**. Provider nên lưu environment cho endpoint; một token không dùng chung across bundle IDs hoặc environments. Khi backend dùng FCM cho iOS, Firebase/APNs configuration phải được khớp môi trường để FCM chuyển tới Apple đúng đường.

## 18. iOS: foreground presentation và notification tap

Khi iOS app đang foreground, OS **không mặc định trình bày alert như khi background** trừ khi app delegate quyết định. Với **UNUserNotificationCenterDelegate**, app có thể chọn presentation options và xử lý tap/action.

### 18.1. Delegate minh họa

~~~swift
import Foundation
import UserNotifications

final class NotificationPresentationDelegate:
    NSObject, UNUserNotificationCenterDelegate {

    static let shared = NotificationPresentationDelegate()

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler:
            @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        // Khi app đang mở phiếu, tránh hiện banner trùng.
        // Bản sản phẩm thật cần đồng bộ thread/actor với UI state.
        let shouldShow = ForegroundNotificationPolicy.shared
            .shouldPresent(
                notification.request.content.userInfo
            )

        completionHandler(
            shouldShow ? [.banner, .sound] : []
        )
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler:
            @escaping () -> Void
    ) {
        let data = response.notification.request.content.userInfo

        // Enqueue intent, kiểm auth/user/tenant trên app coordinator.
        DeepLinkCoordinator.shared.offer(data)
        completionHandler()
    }
}
~~~

**ForegroundNotificationPolicy và DeepLinkCoordinator** là các abstraction giả định chưa định nghĩa. Code dùng **.banner** theo OS hỗ trợ; kiểm phiên bản/iOS target và options phù hợp nếu hỗ trợ phiên bản cũ. Delegate nên được set sớm trong app lifecycle trước khi notification đến. Mỗi đường callback phải **gọi completionHandler đúng contract**, không giữ vô thời hạn để fetch video/network.

### 18.2. iOS notification userInfo không đáng tin về quyền truy cập

Payload có thể chứa **noteId, revision, eventId**, nhưng userInfo **không phải access token** và không cấp quyền xem nội dung. DeepLinkCoordinator cần:
- kiểm user đang authenticated;
- nếu app khóa/switch account, chờ login và bỏ old-account intent;
- xác thực note thuộc đúng tenant/role;
- GET current note state khi mở;
- xử lý note deleted, permission revoked, ID malformed;
- không đánh dấu read cho đến khi user thực sự xem theo business rule.

### 18.3. User tap khác background delivery

- iOS app có thể được mở bởi tap notification từ trạng thái chưa chạy; app phải phục hồi navigation sau khi auth sẵn.
- Khi đang chạy, **didReceive response** có thể tới delegate; tránh route trùng từ launch state và handler khác.
- User xóa notification khỏi Notification Center không có nghĩa họ đã đọc.
- Notification có thể còn trên màn hình khóa sau logout; không dựa notification text cũ để hiển thị nội dung tài khoản trước.
- Notification badges nên dựa **server unread count/DB state**, không chỉ mỗi push làm tăng +1; pushes có thể mất hoặc collapsed.

## 19. iOS silent/background push: tín hiệu làm mới không bảo đảm chạy

Một **background notification** của APNs có **aps.content-available = 1** và không chứa keys kích hoạt alert/sound/badge trong aps. Server gửi **apns-push-type: background** và **apns-priority: 5**. App cần bật **Background Modes → Remote notifications** và xử lý callback theo OS.

### 19.1. APNs background payload

~~~json
{
  "aps": {
    "content-available": 1
  },
  "type": "POLICY_UPDATED",
  "policyVersion": "12"
}
~~~

Headers tương ứng:

~~~http
POST /3/device/APNS_DEVICE_TOKEN HTTP/2
authorization: bearer PROVIDER_JWT_PLACEHOLDER
apns-topic: com.example.fieldnotes
apns-push-type: background
apns-priority: 5
apns-expiration: 0
content-type: application/json
~~~

**Không dùng priority 10** cho pure background push; APNs có thể từ chối. **apns-expiration: 0** yêu cầu không giữ khi không giao ngay theo policy, nhưng không bảo đảm instant delivery nếu mạng/OS trì hoãn. Không dùng silent push làm việc user-visible khẩn cấp.

### 19.2. AppDelegate callback fetchCompletionHandler

~~~swift
import UIKit

extension FieldNotesAppDelegate {
    func application(
        _ application: UIApplication,
        didReceiveRemoteNotification userInfo:
            [AnyHashable: Any],
        fetchCompletionHandler completionHandler:
            @escaping (UIBackgroundFetchResult) -> Void
    ) {
        // Xác minh event type, user session và data freshness.
        // Đồng bộ nhỏ có kiểm soát; không fetch media quá lớn.
        BackgroundRefreshCoordinator.shared.refresh(
            userInfo: userInfo
        ) { refreshed, error in
            if error != nil {
                completionHandler(.failed)
            } else {
                completionHandler(
                    refreshed ? .newData : .noData
                )
            }
        }
    }
}
~~~

**BackgroundRefreshCoordinator** chưa được định nghĩa. Đây là skeleton callback; production phải có **completion deadline**, xử lý lỗi/cancellation và không gọi completionHandler hai lần. Apple có thể cấp khoảng xử lý ngắn khi thức app (tài liệu mô tả **tối đa khoảng 30 giây** cho đường background push phù hợp); không cố download database lớn hoặc upload video dài trong callback.

### 19.3. Vì sao không thể dựa vào silent push?

Apple nêu **background notifications là low priority, không đảm bảo giao** và có thể throttle/coalesce khi quá dày. App bị force-quit, Background App Refresh bị giới hạn, pin thấp hoặc OS chọn không launch đều có thể làm callback không đến. Việc đăng ký remote notifications và đã có APNs token **không bảo đảm mỗi silent push chạy hàm didReceive**.

### 19.4. Correctness khi silent push bị mất

~~~text
Server policyVersion=12.
APNs background push đã gửi nhưng iPhone offline.
iPhone mở lại app vài giờ sau.

ĐÚNG:
  GET /policy with current version/cursor.
  Apply version 12.
  UI show latest policy.

SAI:
  Đợi một silent push từng bị mất để apply version 12.
~~~

Đối với dữ liệu cần sync, có thể dùng BGTaskScheduler/OS background APIs theo nhiệm vụ phù hợp, nhưng chúng cũng **best effort**. Bắt buộc có **foreground re-sync** và server version/inbox durable.

### 19.5. Không trộn alert và background bừa bãi

Một push có **aps.alert** là thông báo hiển thị, phải khai **apns-push-type: alert**; pure background update dùng **background**. Nếu cố dùng content-available cùng alert để mong một thông báo vừa hiển thị vừa đảm bảo background code chạy, đó là kỳ vọng không được OS bảo đảm. Tách UX alert khỏi yêu cầu sync bền vững.

## 20. APNs provider: ký JWT và gửi HTTP/2 từ backend

Không gửi trực tiếp APNs từ mobile app bằng private key. Backend đáng tin cậy hoặc một provider service có **Apple Team ID, APNs Key ID và khóa ký riêng .p8** để tạo provider authentication JWT. Có thể dùng certificate-based APNs authentication trong những trường hợp hỗ trợ, nhưng **token-based authentication** với key management đúng giúp nhiều hệ thống vận hành linh hoạt.

### 20.1. JWT provider là gì?

JWT dùng **ES256**, không phải HMAC HS256 và không ký bằng APNs device token.

~~~json
{
  "header": {
    "alg": "ES256",
    "kid": "APNS_KEY_ID_PLACEHOLDER"
  },
  "claims": {
    "iss": "APPLE_TEAM_ID_PLACEHOLDER",
    "iat": 1797330000
  }
}
~~~

**Đây là mô hình cấu trúc claims**, không phải JWT JSON gửi nguyên sang APNs. Backend dùng thư viện JWT ký ES256 bằng **khóa .p8** để tạo chuỗi compact JWS, rồi gửi trong Authorization header **bearer**. **iat** là Unix timestamp giây lúc token được tạo; số mẫu là placeholder học tập, không nhất thiết là thời gian hiện tại.

- **Team ID:** issuer.
- **Key ID:** JWT header kid.
- **Private key:** chỉ ở secrets manager/backend; rotation/revocation có quy trình.
- **JWT cache/lifetime:** tạo token theo hạn do Apple quy định, làm mới trước khi hết hạn; không tạo token mới cho từng notification một cách vô tội vạ.
- **Clock sync:** server lệch giờ có thể bị APNs từ chối token.
- **Audit:** chỉ log Key ID, request ID/status và fingerprint phù hợp, không log .p8 hoặc compact JWT.

### 20.2. APNs endpoints

~~~text
Development:
  https://api.sandbox.push.apple.com:443

Production:
  https://api.push.apple.com:443

HTTP/2 POST path:
  /3/device/<APNS_DEVICE_TOKEN>

Transport:
  TLS + HTTP/2, connection pooling/backoff/correct environment.

Headers thường:
  authorization: bearer <PROVIDER_JWT>
  apns-topic: com.example.fieldnotes
  apns-push-type: alert
  apns-priority: 10
  apns-expiration: 0 hoặc Unix epoch seconds
  apns-collapse-id: optional semantic group
  apns-id: optional UUID correlation
  content-type: application/json
~~~

Provider nên quản lý HTTP/2 connections, server TLS validation, concurrency limits và GOAWAY/connection reset đúng cách. Dùng **một APNs credential sai environment** có thể khiến mọi push production fail dù app vẫn nhận token bình thường.

### 20.3. Một alert push request minh họa

~~~http
POST /3/device/APNS_DEVICE_TOKEN_PLACEHOLDER HTTP/2
host: api.push.apple.com
authorization: bearer PROVIDER_JWT_PLACEHOLDER
apns-topic: com.example.fieldnotes
apns-push-type: alert
apns-priority: 10
apns-expiration: 0
apns-collapse-id: note-N-102
content-type: application/json

{
  "aps": {
    "alert": {
      "title": "Có cập nhật phiếu",
      "body": "Mở FieldNotes để xem nội dung mới"
    },
    "thread-id": "notes"
  },
  "type": "COMMENT_CREATED",
  "noteId": "N-102",
  "revision": "7",
  "eventId": "EV-102-7"
}
~~~

**Giới hạn ví dụ:** request dùng token/key placeholders, không phải command thực thi và không chứa credential thật. **apns-priority: 10** hợp với visible alert cần giao nhanh; với một digest không khẩn có thể dùng **5** theo user experience. **apns-expiration: 0** yêu cầu không lưu nếu chưa giao, nên với thông báo có giá trị sau khi thiết bị online lại, chọn expiration phù hợp thay vì luôn 0.

### 20.4. APNs 200 là đã nhận yêu cầu, không phải user đã đọc

APNs xác thực request/credential/topic/device token và **cố gửi** tới device khi điều kiện cho phép. HTTP **200** cho biết provider chấp nhận request, có **apns-id** để correlation, **không** xác nhận alert đã lên màn hình, phát âm, user tap hoặc app nhận background callback.

### 20.5. Payload phải giới hạn theo push type

Apple có giới hạn payload bytes tùy push type/API; thường notification payload phổ thông chỉ vài KB. Không upload file media, JSON phiếu dài, base64 ảnh hoặc token JWT user trong payload. Một payload tốt chứa **eventId + objectId + revision + text ngắn không nhạy cảm**, client tải data qua authenticated API.

## 21. APNs headers, push types và semantics quan trọng

### 21.1. Header mapping

| APNs header | Giá trị/ý nghĩa | Lỗi thường gặp |
|---|---|---|
| **apns-topic** | Bundle ID hoặc topic có suffix theo push type | Sai bundle ID, wrong environment |
| **apns-push-type** | alert, background, voip, liveactivity, complication... theo feature | Header không khớp payload |
| **apns-priority** | Alert thường 10 hoặc 5; **background phải 5** | Dùng 10 cho silent background |
| **apns-expiration** | 0 hoặc Unix epoch **giây** | Gửi TTL duration dạng epoch |
| **apns-collapse-id** | Nhóm notifications có thể thay thế, tối đa 64 bytes | Nhầm là idempotency key của DB |
| **apns-id** | Request correlation UUID | Dùng ID này làm xác nhận đã delivered |
| **authorization** | bearer JWT ký ES256 với .p8 | Nhúng key trong client, token hết hạn |
| **content-type** | application/json | JSON sai encoding/schema |

Apple có thêm **priority 1** trong một số loại/use case hiện hành, ưu tiên tiết kiệm pin hơn. Với FieldNotes, quyết định cơ bản là **10/5 đúng loại**; đừng tự dùng một mức chưa hiểu chỉ vì muốn tăng tỉ lệ gửi. Kiểm current APNs API docs khi tích hợp push types mới.

### 21.2. Alert push vs background push

| Thuộc tính | Alert | Background |
|---|---|---|
| apns-push-type | **alert** | **background** |
| aps | Có **alert**, có thể sound/badge theo quyền | Chỉ **content-available: 1** cho pure silent |
| apns-priority | 10 cho user-visible cần nhanh; 5 cho có thể hoãn | **5** |
| UI | OS có thể hiển thị theo settings/Focus | **Không** tự hiển thị |
| Background callback | Không dùng như bảo đảm refresh | Best-effort callback |
| Mục tiêu | Báo người dùng có chuyện cần chú ý | Gợi ý app tải mới khi được phép |

### 21.3. Collapse ID vs notification thread ID

- **apns-collapse-id:** có thể làm thông báo thay thế lẫn nhau trong quá trình giao; hữu ích cho latest status.
- **aps.thread-id:** OS có thể gom thông báo cùng cuộc hội thoại/chủ đề khi hiển thị.
- **FCM collapse_key:** semantics coalescing theo Android/FCM transport.
- **Android notification tag/group:** xác định/update/group entries ở local UI.

Không xem bất kỳ trường nào ở trên là **exactly-once domain guarantee**. Nếu COMMENT_CREATED revision 7/8 được coalesce, inbox/server API vẫn phải có trạng thái/read model chính xác.

### 21.4. Expiration và thông báo quá hạn

Ví dụ nhắc mở phiếu ở ca 08:00–12:00:
- Nếu thiết bị online lúc 16:00, alert “Bắt đầu ca 08:00” có thể đã vô nghĩa.
- Provider đặt expiration trước khi ca hết, client khi tap **lấy lịch hiện tại** và không mở hành động đã hết hạn.
- Không sửa server task state chỉ vì notification bị drop.
- Với bản ghi bảo mật, không để nội dung nhạy cảm tồn lâu hơn cần thiết trên Notification Center.

### 21.5. Push types đặc thù không phải đường ưu tiên chung

**voip** dành cho các cuộc gọi thật theo **PushKit/CallKit** và policy Apple; không dùng VoIP pushes để làm ứng dụng ghi chú sống mãi trong nền. **liveactivity** gắn với ActivityKit/Live Activities, có topic/identifiers và payload khác; không phải visible reminder mặc định. **complication, location, widgets, accessory** có platform/entitlement/contract riêng. Tránh chọn sai push type chỉ để tăng độ ưu tiên.

## 22. APNs errors, cleanup và backoff

APNs có thể trả **4xx** cho request không hợp lệ, auth/token sai, **429** vì quá nhiều requests và **5xx/connection errors** khi dịch vụ tạm lỗi. Server phải **phân loại có thể retry hay cần sửa cấu hình/endpoint**, không retry 400 vô hạn.

### 22.1. Bảng xử lý lỗi

| Nhóm | Ví dụ | Ứng xử backend |
|---|---|---|
| **200 OK** | Provider đã nhận | Ghi accepted + apns-id; không đánh dấu delivered |
| **400 BadDeviceToken** | Token sai environment/format | Kiểm environment/topic và token; disable nếu thực sự invalid |
| **400 DeviceTokenNotForTopic / BadTopic** | Bundle/topic sai | Sửa cấu hình, không retry cùng payload |
| **400 BadPriority / BadPushType** | Header sai loại push | Sửa request schema |
| **403 InvalidProviderToken / ExpiredProviderToken** | JWT sai/đã hết hạn | Sửa credentials/time/refresh, không xóa device token |
| **410 Unregistered** | Token không còn hợp lệ ở APNs | Xử lý token lifecycle; dùng timestamp invalidation khi được trả |
| **429 TooManyRequests** | Provider rate limit | Backoff/jitter, không flood |
| **500/503/connection reset** | Lỗi tạm thời | Retry có giới hạn, backoff và same semantic intent |
| **PayloadTooLarge** | Payload vượt limit | Giảm dữ liệu, không gửi attachment trong push |

**Không gỡ tất cả user devices** khi chỉ một APNs credential lỗi khiến 403. **Không xóa APNs token vì timeout/503**, vì đó không chứng minh device unregistered. Khi nhận 410 với invalidation timestamp, kiểm token record được cập nhật gần thời điểm đó hay chưa, tránh xóa token mới từ một response cũ.

### 22.2. Retry phải không làm notification spam

~~~text
NotificationIntent: NI-102-7
  -> Attempt 1: APNs 503
  -> Backoff + jitter
  -> Attempt 2: APNs 200, apns-id assigned
  -> Stop sending this intent.

Không:
  Tạo NI-102-7-retry2 như một business event mới.
  Không cộng unread count hai lần.
  Không tạo deep-link action khác cho một comment.
~~~

Nếu transport response timeout sau khi server gửi nhưng trước khi nhận 200, trạng thái **unknown**: retry có thể tạo duplicate notification. Dùng **collapse tags/IDs**, idempotent local handling và dedupe backend như best effort; **APNs/FCM không cung cấp một global transaction atomic với DB**.

### 22.3. Server diagnostics

Log tối thiểu:
- notification intent ID và provider type;
- project ID/topic/environment/endpoint ID đã hash;
- APNs apns-id hoặc FCM provider message name;
- send attempt, HTTP status/error reason, retry count;
- channel/category/push type, TTL bucket, delivery policy;
- latency, opt-out/invalid token counters.

**Không log:** private .p8, Firebase service account JSON, OAuth bearer tokens, full APNs/FCM device tokens, nội dung phiếu, raw vị trí hoặc dữ liệu sức khỏe nếu không có lý do và kiểm soát rõ.

## 23. FCM trên iOS: một cổng gửi, nhưng APNs vẫn là hệ thống đích

Một backend đa nền tảng có thể dùng **FCM HTTP v1 cho Android và iOS**: Android đi tới Google Play services, còn iOS FCM định tuyến qua APNs. Đổi lại, iOS client cần **Firebase Messaging SDK + APNs capability** và cấu hình Firebase/APNs credentials chính xác.

### 23.1. Cách nối Firebase với Apple

1. Đăng ký iOS app trong Firebase project với **Bundle ID** thực.
2. Tích hợp Firebase iOS SDK, Firebase Messaging module và **GoogleService-Info.plist** đúng target/environment.
3. Trong Firebase console, cấu hình **APNs authentication key (.p8) và Apple Key ID/Team ID** theo hướng dẫn.
4. Bật Push Notifications capability/aps-environment trong app target; đăng ký APNs token.
5. Cho Firebase Messaging **map APNs token ↔ FCM registration token** theo mode SDK.
6. Khi nhận FCM token, backend đăng ký **provider=fcm**, platform=ios, đúng account/installation.
7. Backend gửi FCM HTTP v1 tới **FCM token iOS**, không gửi APNs device token vào trường token của FCM request.
8. Kiểm delivery ở cả APNs sandbox/production và notification permission/user settings.

### 23.2. Swizzling mặc định và cấu hình manual

Firebase Messaging trên iOS có cơ chế **AppDelegate method swizzling** theo cấu hình mặc định để liên kết APNs device token với FCM và một số metrics. Nếu tắt proxy qua **FirebaseAppDelegateProxyEnabled**, app phải tự truyền APNs token cho Firebase Messaging và đảm nhiệm callbacks/analytics tương ứng. **Không vừa bật swizzling vừa duplicate manual registration/metrics** mà không hiểu SDK version.

### 23.3. Ví dụ ý tưởng liên kết APNs token khi manual

~~~swift
import FirebaseMessaging
import UIKit

// Trong AppDelegate, nếu đã chọn đường manual APNs token mapping:
func application(
    _ application: UIApplication,
    didRegisterForRemoteNotificationsWithDeviceToken token: Data
) {
    Messaging.messaging().apnsToken = token

    // FCM registration token là giá trị KHÁC token APNs.
    // Backend nhận FCM token từ Messaging SDK theo callback,
    // gắn đúng user/session/installation.
}
~~~

**Đây là snippet riêng cho cấu hình Firebase manual**, không được copy thêm vào class AppDelegate đã có một override cùng signature mà không gộp logic. Trong code thực, cần bảo vệ import/toolchain, token refresh và lifecycle login. Nếu app dùng APNs trực tiếp không qua FCM, không cần cài Firebase Messaging chỉ để nhận APNs token.

### 23.4. FCM HTTP v1 payload kèm APNs overrides

~~~json
{
  "message": {
    "token": "FCM_TOKEN_FOR_IOS_PLACEHOLDER",
    "notification": {
      "title": "Có cập nhật phiếu",
      "body": "Mở FieldNotes để xem chi tiết"
    },
    "data": {
      "type": "COMMENT_CREATED",
      "noteId": "N-102",
      "eventId": "EV-102-7"
    },
    "apns": {
      "headers": {
        "apns-push-type": "alert",
        "apns-priority": "10",
        "apns-collapse-id": "note-N-102"
      },
      "payload": {
        "aps": {
          "thread-id": "notes"
        }
      }
    }
  }
}
~~~

**Firebase phải hợp nhất notification và apns payload theo contract của version đang dùng**; kiểm request schema/FCM iOS delivery trong SDK thực. Data map values là strings; không đưa private key, user JWT hoặc nội dung nhạy cảm. Đừng gửi cùng một user iOS device qua **FCM token và APNs token trực tiếp cùng lúc** nếu không có routing/dedupe rõ, vì có thể thành hai visible notifications.

### 23.5. Khi nào chọn gửi APNs trực tiếp?

| Yếu tố | APNs trực tiếp trên iOS | FCM gateway tới APNs |
|---|---|---|
| Provider integrations | Hai đường Android FCM + iOS APNs | Có thể dùng một FCM send entrypoint |
| APNs header/type control | Trực tiếp, phù hợp use case Apple chuyên biệt | Qua APNs config/overrides được Firebase hỗ trợ |
| Credentials | Apple .p8/Team/Key ID ở backend | APNs key lưu ở Firebase và cấu hình console |
| Device token registry | APNs token vs FCM Android token | FCM registration token cho cả hai |
| Tooling/metrics | APNs logs/Apple tooling, hệ thống riêng | Firebase tooling/metrics và giới hạn mapping |
| Vendor/architecture | Kiểm soát provider Apple trực tiếp | Phụ thuộc Firebase layer |
| Correctness | Vẫn best-effort | Vẫn best-effort, APNs không bị loại bỏ |

**Chọn theo đội ngũ, SDK đã tích hợp, loại push chuyên biệt, yêu cầu bảo mật và khả năng vận hành**, không coi FCM là bắt buộc cho iOS hoặc APNs là thứ có thể bypass trên iPhone.

## 24. Các loại thông báo nâng cao: chỉ dùng đúng use case

### 24.1. Notification Service Extension trên iOS

**UNNotificationServiceExtension** có thể xử lý/chỉnh sửa một alert push (ví dụ thêm attachment, decrypt nội dung được phép) khi payload có **mutable-content: 1** và đúng loại notification. Extension chạy trong **giới hạn thời gian/tài nguyên**, không dùng như background data sync engine. Nội dung fail phải có fallback an toàn; không download video lớn hoặc giữ secrets trong payload.

### 24.2. Notification Content Extension và Android custom layouts

Một notification có thể có UI mở rộng, nhưng thiết kế phải tương thích font size, screen reader, user settings, OS limits. Không hiển thị dữ liệu nhạy cảm trên lock screen chỉ để “ấn tượng”, không tự vẽ thành một full-screen notification nếu không có loại use case được OS cho phép.

### 24.3. Live Activities, VoIP và location push

- **Live Activities/ActivityKit:** cập nhật activity theo APNs push type **liveactivity**, topic suffix và ActivityKit token/entitlement riêng.
- **VoIP/PushKit:** dành cho ứng dụng cuộc gọi thật theo CallKit/OS requirements, không phải đường keep-alive cho phiếu công trường.
- **Location push service extension:** dùng push type/entitlement của cơ chế Apple đặc thù, không phải quyền lấy location tùy tiện.
- **Critical Alerts:** yêu cầu chính sách/entitlement chuyên biệt, không phải nhãn nâng cấp cho mọi lời nhắc công việc.
- **Notification actions:** user action phải thực thi theo authorization và current resource state, không tin một payload cũ có quyền làm thay đổi server.

### 24.4. Vì sao không đưa mọi tính năng vào bản đầu tiên?

Mỗi extension, channel, action, badge, Live Activity và silent sync path thêm **permission, provisioning, privacy, lifecycle và test obligations**. Bản FieldNotes đầu có thể chỉ cần:
- kênh **Cập nhật phiếu** trên Android;
- Apple visible alert có mở đúng phiếu;
- token registration có account guard;
- backend outbox và inbox đồng bộ bền vững.

Chỉ mở thêm tính năng nâng cao sau khi có giá trị UX thực và ma trận kiểm thử/điều kiện OS rõ.

## 25. Backend push registry: token là endpoint, không phải user ID

Backend cần biết một user hợp lệ đang sử dụng **những app installations nào**, thiết bị nào có thể nhận push qua provider nào, quyền/preferences hiện tại ra sao, và token nào đã trở nên không hợp lệ.

### 25.1. Schema minh họa

~~~text
push_endpoints
  endpoint_id        UUID nội bộ
  installation_id    app-scoped opaque ID
  account_id         user/account scope, nullable trước login
  tenant_id          phạm vi tổ chức nếu áp dụng
  platform           android | ios
  provider           fcm | apns
  app_id             package ID hoặc bundle ID
  environment        sandbox | production | n/a
  token_ciphertext   encrypted registration/device token
  token_fingerprint  keyed hash để unique/tra cứu mà không log raw
  enabled_by_user    bool
  last_seen_at       server timestamp
  token_updated_at   server timestamp
  revoked_at         nullable
  created_at         server timestamp

notification_preferences
  account_id
  event_type
  enabled
  quiet_hours_policy
  digest_mode
  updated_at

notification_intents
  intent_id
  event_id
  recipient_account_id
  message_type
  object_id
  object_revision
  expires_at
  status

push_send_attempts
  attempt_id
  intent_id
  endpoint_id
  provider
  provider_request_id
  attempt_number
  status
  error_category
  retry_after
~~~

Đây là **mô hình đề xuất**, không là schema bắt buộc của Firebase hay Apple. Nếu backend hỗ trợ nhiều tenants, account/tenant IDs phải được kiểm từ phiên authenticated server chứ không tin body người dùng gửi. **Không log raw token**, dùng encryption at rest, role-based access, retention và hash/fingerprint phù hợp cho lookup.

### 25.2. Endpoint registration API an toàn

~~~text
POST /me/push-endpoints
Authorization: Bearer userAccessToken

Body:
  installationId
  platform, provider
  appId, environment
  token
  currentPreferenceHints

Server:
  Authenticate caller.
  Validate app/provider/environment shape.
  Apply rate limits and tenant isolation.
  Upsert token/installation mapping.
  Revoke previous binding when account changed.
  Store server timestamps and audit minimal metadata.
~~~

**Không nhận accountId từ body để tùy ý bind token**; lấy account từ auth. Cũng không xem installationId/Firebase Installation ID là một danh tính bảo mật thay authentication. Một kẻ biết device token không được phép đăng ký nó cho user khác nhằm nhận dữ liệu riêng tư.

### 25.3. Vì sao token rotation cần idempotent upsert?

- App gọi đăng ký lại khi user đăng nhập, khi FCM onNewToken và khi APNs didRegister.
- Network có thể timeout sau khi backend đã ghi mapping, rồi client retry.
- Token có thể đổi trước khi request cũ kết thúc.
- User có thể dùng nhiều devices, nhiều installations hoặc reinstall.
- Một device có thể thay đổi account hợp lệ.

Backend dùng endpoint identity và **token observation version/timestamp** để tránh overwrite token mới bằng request cũ. Nếu hai tokens khác nhau được gửi cùng một installation, xử lý replace/retire chính xác; không coi hai tokens là hai người nhận vĩnh viễn.

### 25.4. Token invalid có nghĩa gì?

**FCM UNREGISTERED** hoặc **APNs Unregistered 410** là tín hiệu endpoint cụ thể cần disable/cleanup khi xác nhận và không đụng token mới. **FCM transient UNAVAILABLE**, **APNs 503** hoặc network timeout **không** có nghĩa token đã bị revoke. Tránh xóa mọi endpoints khi có lỗi credentials/SDK/project ảnh hưởng hệ thống.

### 25.5. App logout offline

Nếu user A logout khi offline:
- app xóa account-bound local cache/notification previews theo policy;
- đánh dấu **pending token unbind** và cố gửi khi có mạng;
- khi user B login, account binding phải được backend cập nhật an toàn và không cho B đọc payload cũ;
- server vẫn phải kiểm **current user/tenant ACL** tại lúc push send, không dựa rằng mobile unbind kịp thời;
- không gửi nội dung nhạy cảm trong push payload, vì notification có thể còn visible trên thiết bị sau logout.

## 26. Gửi FCM HTTP v1 từ server, không từ app

**FCM HTTP v1** chấp nhận request gửi tới registration token/topic/condition theo support đang hiện hành. Các lời gọi phải có **OAuth 2.0 access token** của service account với scope Firebase Messaging, hoặc dùng **Firebase Admin SDK** được cấp IAM đúng. Client mobile **không** giữ credentials này.

### 26.1. Endpoint/server request

~~~http
POST /v1/projects/PROJECT_ID_PLACEHOLDER/messages:send HTTP/1.1
host: fcm.googleapis.com
authorization: Bearer OAUTH2_ACCESS_TOKEN_PLACEHOLDER
content-type: application/json

{
  "message": {
    "token": "FCM_ENDPOINT_TOKEN_PLACEHOLDER",
    "notification": {
      "title": "Cập nhật phiếu",
      "body": "Mở FieldNotes để xem nội dung mới"
    },
    "data": {
      "type": "COMMENT_CREATED",
      "noteId": "N-102",
      "eventId": "EV-102-7"
    }
  }
}
~~~

**Đây là mẫu HTTP** không có credentials thật. Trên server, dùng **Application Default Credentials (ADC)** hoặc Admin SDK khi có thể, service account IAM scope tối thiểu, secrets manager, audit key rotation. **google-services.json/GoogleService-Info.plist ở app không phải authorization** cho gửi messages từ server.

### 26.2. Provider accepted response

FCM HTTP v1 success trả tên resource của message, ví dụ một **projects/.../messages/...** identifier. Điều đó **chỉ nói FCM đã nhận request**, không chứng minh thiết bị đã nhận, OS đã đăng hay user đã tap. Lưu **provider_message_id** cùng intent/endpoint ID, không tự sửa field **readAt** trong notification inbox.

### 26.3. Error classification FCM

| Nhóm lỗi | Khi gặp | Xử lý |
|---|---|---|
| **UNREGISTERED / invalid token** | Token uninstall/rotate hoặc không còn hợp lệ | Disable endpoint cụ thể sau xác minh |
| **INVALID_ARGUMENT** | Payload sai, field/size invalid hoặc token invalid trong một số trường hợp | Phân tích chi tiết, không tự xóa mọi token |
| **SENDER_ID_MISMATCH** | Token thuộc Firebase project khác | Sửa project/SDK credentials/mapping |
| **THIRD_PARTY_AUTH_ERROR** | iOS APNs credential chưa đúng khi FCM chuyển qua Apple | Sửa APNs configuration, không xóa user data |
| **QUOTA_EXCEEDED / 429** | Provider giới hạn | Backoff có jitter, tránh đẩy thêm |
| **UNAVAILABLE / INTERNAL / 5xx** | Lỗi tạm thời | Retry có giới hạn, dùng Retry-After khi có |
| **UNAUTHENTICATED / PERMISSION_DENIED** | Server OAuth/IAM sai | Sửa credentials/roles, không spam requests |
| **SUCCESS** | FCM accepted | Không đồng nghĩa display/open |

### 26.4. Sender fan-out và throttling

Một COMMENT_CREATED có thể nhắm tới một user có ba devices:
1. resolve authorized account recipients;
2. lấy endpoints **active và đúng provider/app/environment**;
3. áp user preferences/quiet hours/TTL;
4. phát một **notification intent per recipient event** và attempts per endpoint;
5. retry lỗi transient; disable endpoints invalid;
6. giữ message content tối thiểu; không tạo business events mới khi retry;
7. không gọi Firebase topic cho dữ liệu phiếu riêng tư chỉ để tiết kiệm loop.

### 26.5. Đừng gửi push cho user đã bị thu hồi quyền

Một worker có thể chạy vài phút sau commit. Nếu người nhận đã bị gỡ khỏi phiếu hoặc account bị revoke trong khoảng đó, **phải kiểm ACL trước send** hoặc có chính sách kiểm quyền phiên hiện hành. Notification lock screen có thể tiết lộ người được giao một dự án dù body không chứa chi tiết. Với dữ liệu nhạy cảm, có thể dùng nội dung rất trung tính hoặc suppress push.

## 27. Transactional outbox và phân tách sự kiện nghiệp vụ

Một backend dùng DB transaction cho nội dung và outbox giúp không rơi vào tình trạng comment đã lưu nhưng không có ý định gửi push, hoặc push đã gửi trong khi comment transaction rollback.

### 27.1. Chuỗi commit/send

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as FieldNotes API
    participant DB as Database
    participant W as Push Worker
    participant P as FCM or APNs
    participant D as Device B
    U->>API: Post comment N-102
    API->>DB: Commit comment revision 7 + outbox EV-102-7
    DB-->>API: Committed
    API-->>U: 201 Created
    W->>DB: Claim pending push intent
    W->>DB: Check recipients/permissions/prefs
    W->>P: Send to valid device endpoint
    P-->>W: Accepted or error
    W->>DB: Record provider attempt status
    P-->>D: Best effort notification
    D->>API: Authenticated fetch latest N-102 on tap
~~~

Không gửi push **trước DB commit** chỉ để giảm latency, vì nếu transaction rollback, user thấy lời nhắc cho một comment không tồn tại. Outbox worker có thể retry, nên delivery/notification state machine cần idempotent attempts.

### 27.2. Một notification intent có thể sinh nhiều endpoint attempts

~~~text
EV-102-7: COMMENT_CREATED once.
Recipient: user U-2.
Active devices:
  Android D-A -> FCM token.
  iPhone  D-B -> APNs token.
  iPad    D-C -> APNs token.

Business event count: 1.
Recipient intent count: 1.
Potential provider send attempts: 3 initially.
User read state: not inferred from attempts.
~~~

Với fan-out đa thiết bị, **ba push không phải ba nhận xét**. Nếu user đọc trên iPhone, backend unread count thay đổi và Android khi mở phải fetch latest, không tăng rồi giảm unread count bằng từng notification.

### 27.3. Dedupe theo cấp

| Cấp | Key đề xuất | Mục tiêu |
|---|---|---|
| Domain commit | commentId/revision | Không tạo hai comment khi HTTP retry |
| Notification intent | eventId + recipientId + type | Không tạo hai intents cho một event |
| Provider attempt | intentId + endpointId + attempt number | Theo dõi retry, không nhầm accepted |
| Visible notification | noteId hoặc group + presentation revision | Replace thông báo cũ theo UX |
| Navigation action | app session + eventId + action type | Không mở lặp màn hình |
| Read state | server account + note + actual read action | Không suy từ delivery |

### 27.4. Push bị mất và sync cursor

~~~text
T0 Server revision 7, push EV-102-7.
T1 iPhone offline, APNs không giao hoặc coalesces.
T2 Server revision 8, push EV-102-8.
T3 User mở app.
T4 App GET changes since cursor=6.
T5 App nhận revisions 7 và 8.
T6 Local DB áp đúng thứ tự/transaction; UI hiện latest.

ĐÚNG: dữ liệu đầy đủ dù 2 pushes có thể mất.
SAI: app chỉ có revision 8 và coi revision 7 chưa từng có.
~~~

Nếu API server cung cấp latest snapshot thay vì event log, cần có read model/versions đủ để phản ánh current state và unread. Push không thay đổi semantics server.

### 27.5. Notification intent thay vì database mutation

Với user đang nhìn N-102, khi nhận push mới, app có thể:
- fetch updated comment revision;
- hiển thị inline banner hoặc unread indicator;
- không post OS notification trùng nếu user đang xem cuộc hội thoại;
- không tự “approve” một phiếu bằng data message;
- không đánh dấu đã đọc tới server nếu user chưa thực sự quan sát nội dung theo product rule.

## 28. Bảo mật: push payload không phải một kênh private

FCM/APNs truyền dữ liệu qua hệ thống của Google/Apple và thiết bị, có thể hiện trên màn hình khóa, watch/desktop bridges và notification history. Dù truyền tải bằng TLS, payload không mặc định là **end-to-end encrypted chỉ người nhận đọc được**. Cần dữ liệu tối thiểu và authorization khi mở.

### 28.1. Threat model ngắn

| Nguy cơ | Thiết kế phòng ngừa |
|---|---|
| **Private keys lộ trong mobile binary** | .p8, Firebase service account, server OAuth chỉ ở trusted backend |
| **Server gửi sai account** | ACL/tenant check, endpoint binding và token rotations |
| **Token A còn trên máy B sau logout** | Unbind/rebind, session revoke, no sensitive payload |
| **Notification hiển thị PII trên lock screen** | Title/body trung tính, VISIBILITY_PRIVATE, iOS previews theo settings |
| **Deep link mở note không đúng quyền** | Authenticated GET và object authorization |
| **Replay/duplicate event** | eventId/revision, idempotent intents, client dedupe |
| **Untrusted data payload** | Allowlist type, parse/validate, no remote command execution |
| **Topic subscribe ngoài ACL** | Không gửi private object data qua public client topic |
| **SMS/push giả mạo phishing** | Không nhúng login links bất thường; app xác thực trên domain chuẩn |
| **Analytics leaking tokens** | Hashed endpoint ID, redaction, limited retention |
| **Malicious user spamming others** | Per-event business authorization + server rate limit |

### 28.2. Payload tối thiểu

~~~json
{
  "type": "COMMENT_CREATED",
  "noteId": "N-102",
  "revision": "7",
  "eventId": "EV-102-7"
}
~~~

Đây là **hint**, không chứa body comment, ảnh hay khách hàng. Khi user tap, app xác thực và tải nội dung. Nếu noteId cũng nhạy cảm (ví dụ mã khách hàng lộ trong URL), dùng opaque ID không chứa thông tin nhận dạng, hoặc chỉ mở inbox.

### 28.3. Encryption thêm nếu yêu cầu

Với dữ liệu có mức bảo mật cao, có thể xem **end-to-end encryption ở cấp ứng dụng** cho nội dung không thể tránh gửi, nhưng cần quản lý khóa, payload size, extension access, key rotation, multi-device và fallback khi push bị mất. Hầu hết trường hợp FieldNotes nên **không gửi sensitive content trong push** và để authenticated API trả dữ liệu mới.

### 28.4. User opt-out và marketing

Thông báo tác vụ được phân công có thể có mục đích khác thông báo marketing. Không tự gộp consent cho tất cả loại dưới một toggle mơ hồ. Cho user tùy chọn channels/categories, quiet hours và unsubscribe tương ứng; nếu luật/quy định tổ chức yêu cầu, có opt-in/consent riêng. OS permission không thay consent mục đích xử lý dữ liệu.

### 28.5. Account switch và stale notification

~~~text
T0 App login user A; notification for N-102 is posted.
T1 A logout, B login.
T2 B taps stale notification N-102.
T3 Deep-link router validates current user B.
T4 Server denies B for N-102.
T5 App shows safe "Nội dung không khả dụng"
   and never renders cached content of A.
~~~

Dù backend unbind token ở T1, **notification cũ đã hiện vẫn có thể tồn tại trên thiết bị**. Client cần privacy guard ngay cả khi provider không gửi thêm thông báo.

## 29. Vận hành và quan sát: send, deliver, display, open

### 29.1. Các status nên được đặt tên rõ

| Status | Nguồn | Có nghĩa |
|---|---|---|
| **DomainCommitted** | App/backend DB | Nghiệp vụ đã tồn tại |
| **PushIntentQueued** | Outbox | Server muốn gửi |
| **ProviderAccepted** | FCM HTTP response/APNs 200 | Provider nhận request |
| **ProviderRejected** | API error | Lỗi gửi cần phân loại |
| **DeviceReceived** | App callback khi có | Ứng dụng được gọi, không bao phủ mọi auto display |
| **Presented** | OS/provider telemetry khi có | Thông báo có thể được trình bày, không bảo đảm user đọc |
| **Opened** | User tap/action signal | User mở entry point, có thể không xem nội dung |
| **ReadAcknowledged** | Business action/server API | Nội dung được user xem/đánh dấu theo rule |

Không giả lập mọi status bằng một trường **sent=true**. Một số status **không thể đo chính xác** trên mọi OS, ví dụ user thực sự nhìn banner hay không. Cập nhật metrics từ provider reports (khi có), không tự suy từ callback.

### 29.2. Metrics có ích

- Provider acceptance rate theo FCM/APNs, Android/iOS, app version.
- Error rate theo invalid token/auth/quota/transient, không chứa raw token.
- Retry attempts, DLQ/dropped-after-expiration và latency queue→provider.
- User notification opt-in, channel disable hoặc iOS authorization buckets.
- Open-through rate theo loại notification, tách khỏi read state.
- Duplicate visible notifications per event/device.
- Stale deep-link navigation, deleted/not-authorized note occurrences.
- Delivery telemetry theo công cụ Firebase/APNs nếu có, ghi rõ phạm vi và sampling.
- User complaint rate về nhắc quá nhiều/không kịp/không liên quan.
- Time-to-sync dữ liệu sau khi app foreground/offline, độc lập push delivery.

### 29.3. Cảnh báo vận hành

~~~text
Alert:
  APNs ProviderRejected 403 tăng đột biến
  -> kiểm JWT clock/key/Team ID/credentials.

Alert:
  FCM SENDER_ID_MISMATCH tăng sau deploy
  -> kiểm Firebase project/applicationId/flavor.

Alert:
  iOS token invalid 410 tăng sau release
  -> kiểm entitlement/environment và token updates.

Alert:
  Queue latency > UX threshold
  -> kiểm outbox worker capacity, rate limits.

Alert:
  Notifications for revoked accounts
  -> security incident, pause sending và audit endpoint binding.
~~~

Không định nghĩa alert “notification delivery = 100%” vì provider/OS best-effort. Đặt **threshold theo product evidence**, có runbook và backup user access qua inbox/foreground sync.

### 29.4. Test trên thiết bị thật

Simulator/emulator giúp kiểm payload parsing, permission UI, navigation/fake delegate, nhưng APNs/FCM delivery thật có thể phụ thuộc provisioning/Play services, radio, Doze và OS. Apple có công cụ Push Notifications Console cho test APNs; Firebase console/test sends hỗ trợ diagnostics. **Không dùng một lần emulator “thấy notification” để chứng minh production end-to-end**.

### 29.5. Privacy cho notification analytics

Một eventId/noteId có thể kết nối tới một người thật. Analytics cần **mục đích và retention rõ**, không gửi nội dung phiếu, raw FCM/APNs tokens hoặc thiết bị cá nhân không cần thiết. Nếu export provider metrics/BigQuery, kiểm access permissions, data sharing và điều khoản tổ chức.

## 30. Ma trận kiểm thử push: Android, Apple và backend

Các bảng dưới đây là **test plan**, không phải kết quả đã chạy. Mỗi kịch bản cần **build/targetSdk/iOS/dependency version, device/account, permission/settings, exact payload, expected, observed và evidence**. Không đánh dấu “PASS” nếu chỉ thấy HTTP 200 mà chưa kiểm điều cần đo. Các dòng V2 chỉ chạy khi team có EAP SDK/config hợp lệ; không xem bản EAP là API đã triển khai rộng.

### 30.1. Android — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **A01** | App Firebase config khớp package/project | Lấy được FCM token, endpoint register đúng |
| **A02** | App flavor dùng sai google-services.json | Phát hiện project mismatch, không gửi tới sai tenant |
| **A03** | FCM onNewToken khi user chưa login | Không bind token vào user cũ, lưu/sync theo policy |
| **A04** | User logout/login B trên cùng Android device | Backend endpoint mapping không còn thuộc A |
| **A05** | Android 13+, POST_NOTIFICATIONS denied | Không hiện alert; inbox/data vẫn dùng |
| **A06** | Android 8+ thiếu channel field_updates | Artifact/test phát hiện, sửa trước release |
| **A07** | User tắt channel reminders | App không tạo channel ID mới để bật lại âm |
| **A08** | FCM legacy notification-only khi foreground | onMessageReceived xử lý, không tự show duplicate |
| **A09** | Legacy notification-only khi background | OS tray theo permission; không giả onMessageReceived phải chạy |
| **A10** | Legacy data-only khi background | Callback nếu OS giao, work ngắn; không SLA |
| **A11** | Legacy mixed khi background | Notification tray; data có trong launch extras sau tap |
| **A12** | User tap notification nhưng auth đã hết hạn | Login/reauthorize rồi fetch; không render cache riêng tư |
| **A13** | onDeletedMessages callback | Schedule full sync, không suy đã nhận mọi events |
| **A14** | Doze/Battery Saver, NORMAL data push | Chấp nhận delay, sync foreground fallback |
| **A15** | HIGH data spam không tạo visible alert | Policy review/deprioritization, không abuse |
| **A16** | AndroidConfigV2 EAP remote_notification | Test riêng SDK EAP và onNotificationReceived semantics |
| **A17** | AndroidConfigV2 EAP background_sync | Không post visible alert từ background-sync path |
| **A18** | User tap pending notification hai lần | Route idempotent, không mở hai screens |
| **A19** | Android 12+ notification trampoline | PendingIntent mở Activity đúng, không service/receiver tự start |
| **A20** | Force-stop/FCM token invalid | Không hứa delivery, token cleanup/re-register đúng |

### 30.2. iOS/APNs — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | IPA không có aps-environment đúng | Registration fail được xử lý, block release config |
| **I02** | App development token gửi production endpoint | APNs reject; không gửi nhầm môi trường |
| **I03** | App production token gửi sandbox endpoint | APNs reject; sửa env mapping |
| **I04** | didRegisterForRemoteNotifications nhận token mới | Backend update đúng installation/account |
| **I05** | didFailToRegisterForRemoteNotifications | UI/inbox vẫn dùng, retry theo điều kiện |
| **I06** | UN authorization denied | Không có visible alert, không spam request |
| **I07** | Provisional/summary/Focus | Không suy alert chắc chắn hiện nổi bật |
| **I08** | App foreground nhận alert | Delegate willPresent quyết định presentation một lần |
| **I09** | App background user tap alert | didReceive response, auth/deeplink đúng |
| **I10** | User logout A/login B rồi tap stale A notification | Không lộ dữ liệu A, safe unavailable state |
| **I11** | APNs alert priority 10, đúng topic/type | Provider accepted khi credentials/tokens hợp lệ |
| **I12** | Background push dùng priority 10 sai | Provider reject hoặc test phát hiện header sai |
| **I13** | Background push type background + priority 5 | Best-effort refresh, không hứa callback |
| **I14** | App bị force quit và silent push | Không phụ thuộc delivery; foreground sync phục hồi |
| **I15** | App delegate fetchCompletionHandler | Gọi đúng một lần, không xử lý dài quá hạn |
| **I16** | APNs provider JWT expired/clock skew | 403, refresh credentials, không xóa device token |
| **I17** | APNs 410 Unregistered | Disable token cũ, không xóa token mới vừa rotate |
| **I18** | APNs 503/429 | Backoff/jitter, không duplicate domain event |
| **I19** | Notification Service Extension timeout | Fallback visible content an toàn, không lộ secret |
| **I20** | APNs 200 khi thiết bị offline | Chỉ accepted, không tự đánh dấu seen/read |

### 30.3. Server, sản phẩm và đa nền tảng — 20 ca

| ID | Tình huống | Expected |
|---|---|---|
| **B01** | Comment DB commit thất bại | Không tạo push intent hiển thị comment không tồn tại |
| **B02** | DB commit + outbox nhưng provider offline | Outbox retry, data server vẫn đúng |
| **B03** | Một user có 3 endpoint, một opt-out | Chỉ những endpoints eligible nhận visible pushes |
| **B04** | Cùng event gửi 2 attempts do timeout | Provider duplicate có thể; app/backend xử lý idempotent |
| **B05** | Revisions 7/8/9 collapsed | Fetch current state/inbox đầy đủ khi mở |
| **B06** | Token cũ invalid, token mới active | Không xóa nhầm active token bởi response cũ |
| **B07** | Account A logout, B login cùng device | Endpoint không được gửi private content của A sang B |
| **B08** | Recipient bị revoke khỏi N-102 trước send | Không gửi payload/notification cho người không có quyền |
| **B09** | User opt-out daily summary | Không gửi digest dù APNs/FCM token active |
| **B10** | User tắt Android channel nhưng app pref vẫn on | Tôn trọng OS, in-app inbox vẫn dùng |
| **B11** | Server gửi private note qua FCM topic public | Security test phải ngăn, block release |
| **B12** | App client chứa APNs .p8/service-account JSON | Secret scan block release |
| **B13** | FCM UNREGISTERED | Disable endpoint đó, không xóa các devices khác |
| **B14** | FCM UNAVAILABLE/429 | Retry bounded, không unbind token |
| **B15** | APNs invalid topic | Fix bundle/topic/credential, không retry vô hạn |
| **B16** | Provider accepted nhưng user chưa mở app | readAt vẫn null |
| **B17** | User tap stale deep link/phiếu đã xóa | Không crash/không hiển thị dữ liệu cũ |
| **B18** | Android + iOS push cùng event | One business event, nhiều endpoint attempts đúng |
| **B19** | User tắt notifications, mobile offline 3 ngày | Foreground API sync trả latest data, không mất phiếu |
| **B20** | Logging/analytics ghi raw token/note body | Redaction/privacy review block release |

**Tổng 60 ca**: A01–A20, I01–I20, B01–B20. Không trộn dữ kiện hệ điều hành giữa Android và iOS: **APNs background push không tự có Android behavior**, **FCM legacy mixed routing không tự là quy tắc của AndroidConfigV2**, và **FCM on iOS vẫn phải đi qua APNs**.

### 30.4. Hồ sơ test có bằng chứng

~~~text
TEST_ID          : PUSH-B07
APP_BUILD        : [build Android/iOS, package/bundle ID]
DEVICE           : [model, OS, app version]
INSTALLATION_ID  : [opaque/redacted]
INITIAL_ACCOUNT  : A
CURRENT_ACCOUNT  : B
TOKEN_PROVIDER   : fcm hoặc apns
USER_PREFS       : [cài đặt đã chọn]
OS_PERMISSION    : [POST_NOTIFICATIONS / UN authorization]
ACTION           : Logout A -> Login B -> deliver/tap old A event
EXPECTED_BACKEND : Endpoint no longer bound to A
EXPECTED_APP     : No A content rendered to B
OBSERVED         : [điền sau chạy]
EVIDENCE         : redacted endpoint binding, auth trace, UI
STATUS           : NOT_RUN
~~~

**Không đưa raw APNs/FCM tokens, JWT, ghi chú hoặc tên khách hàng** vào test log. Nếu data dùng trong bài là giả, ghi rõ; không đánh tráo fixture với production secrets.

### 30.5. Phân biệt các test layers

- **Unit:** notification intent filters, eventId dedupe, ACL decision input, TTL/collapse policy, route router.
- **Integration backend:** transactional outbox, token registry, OAuth/APNs auth handling, retry classification, invalidation races.
- **Android instrumentation:** channel, POST_NOTIFICATIONS, service, PendingIntent, foreground/background path theo SDK.
- **iOS integration/UI tests:** entitlements, APNs token callbacks, UNUserNotificationCenterDelegate, deep link và Focus/privacy behavior.
- **Hardware delivery:** điện thoại/tai nghe/OS thực, mạng chập chờn, Doze, background, force-stop, notification disabled.
- **Security:** secrets scan, backend ACL, multi-tenant, stale notifications, topic misuse, privacy analytics.

Không kết luận tính năng đáng tin 100% chỉ từ test fake SDK; kết quả thực địa và provider delivery có thể khác do OS/thiết bị.

## 31. Bài tập thực hành FieldNotes: push đa thiết bị và đúng quyền

### 31.1. Dữ kiện chung

Bài dùng **FieldNotes giả định**, không gửi token thật hoặc dữ liệu cá nhân. Có một phiếu **N-102** và một loại event **COMMENT_CREATED**; thông báo chỉ hiển thị text trung tính “Có cập nhật phiếu”. Server là nguồn sự thật; người dùng phải được cấp quyền đọc phiếu và chủ động chọn nhận loại cập nhật. Token IDs và timestamps chỉ là fixtures để tính toán.

**Quy tắc bắt buộc trong bài:**
- Mỗi COMMENT_CREATED chỉ tồn tại khi **DB commit thành công**.
- Worker gửi visible push nếu **người nhận được quyền đọc, user preference on, token active và đúng provider/environment**.
- Một user có nhiều thiết bị: mỗi eligible device có **một send attempt ban đầu**.
- FCM HTTP 200 hoặc APNs HTTP 200 = **provider accepted**, không suy delivered/opened/read.
- Notification click cần **authenticated fetch latest state**; readAt chỉ thay khi business action đã hoàn tất.
- **Ba ca A/B/C độc lập**; không mang số thiết bị hay revision của ca trước sang ca sau.
- Silent push Apple luôn **background type, priority 5, content-available 1**, không đảm bảo giao.
- Data phiếu không được nhúng nguyên văn vào push, chỉ IDs và hint.

### 31.2. Ca A — một người nhận, ba thiết bị

Server commit **COMMENT_CREATED(N-102, revision=7, eventId=EV-102-7)**, người nhận hợp lệ là **U-02**. Tại thời điểm gửi, registry có:

| Device | Nền tảng | Provider token | User preference nhận updates | OS permission/channel | Trạng thái endpoint |
|---|---|---|---|---|---|
| **D-A** | Android | FCM-A | **On** | POST_NOTIFICATIONS granted; field_updates enabled | Active |
| **D-B** | iPhone | APNS-B | **On** | UN authorization allowed | Active |
| **D-C** | iPad | APNS-C | **Off** | UN authorization allowed | Active |

Tài khoản **U-02 còn quyền đọc N-102** ở thời điểm xử lý. Không có device nào khác. Worker gửi một send attempt ban đầu cho **mỗi eligible endpoint**; provider của những requests được gửi **đều trả success** trong giả định. Sau đó, người dùng **chỉ bấm notification trên D-B** và mở phiếu qua authenticated API; ở phút tiếp theo, server ghi **readAt** khi user thật sự xem comment. D-A không có callback open nào được đề cho.

**Câu hỏi A:**
1. Có bao nhiêu **business event**?
2. Có bao nhiêu **recipient notification intents** nếu mỗi event-recipient là một intent?
3. Có bao nhiêu **eligible initial send attempts** và gửi qua provider nào?
4. D-C có được gửi visible push không dù OS permission allowed?
5. Có thể tuyên bố có bao nhiêu thiết bị đã **hiển thị** push chỉ từ provider success?
6. Có thể ghi readAt ngay khi APNs/FCM success không?
7. Sau khi user đọc trên D-B, UI D-A nên làm gì nếu user mở lại app?
8. Làm thế nào để deep-link D-C nếu còn notification cũ của một tài khoản khác không làm lộ dữ liệu?

### 31.3. Ca B — nhiều revisions, offline và message expiration

Đây là ca **độc lập** với A. User **U-03** có **một iPhone** active, được quyền đọc phiếu, bật nhận thông báo. Server commit ba comments hợp lệ:

~~~text
08:00  revision 7, event EV-7, push submitted.
08:01  revision 8, event EV-8, push submitted.
08:02  revision 9, event EV-9, push submitted.

Các thông báo có cùng apns-collapse-id: note-N-102.
Mỗi thông báo có apns-expiration = 09:00
theo timestamp tuyệt đối đã được server đặt.

Thiết bị offline từ trước 08:00.
10:30 thiết bị online và người dùng mở app.
~~~

Giả định **không có server push mới sau 08:02**, và **quy tắc ngày/giờ của đề cùng một ngày, cùng timezone**. Server giữ **cả ba comments** trong database và endpoint/client có cơ chế GET latest state. Không giả APNs giữ tất cả notification trước khi coalesce.

**Câu hỏi B:**
1. Có mấy comments được commit?
2. Collapse ID có buộc iPhone nhận đủ ba visible notifications không?
3. Đến 10:30, các thông báo có expiration 09:00 còn được kỳ vọng tới không?
4. App phải fetch revision nào để hiển thị current note?
5. Nếu inbox có yêu cầu lịch sử, app phải lấy dữ liệu ở đâu?
6. Provider accepted khi gửi có thể thay được server sync cursor không?
7. Vì sao không nên gửi một data push riêng cho mỗi revision rồi coi đó là transaction log bền vững?
8. Nếu user đã đọc revision 9 từ iPad khác, app có được tự cộng badge 3 vì ba messages đã submit không?

### 31.4. Ca C — đổi tài khoản và background push sai header

Đây là ca **độc lập**. Trên cùng một iPhone, token APNS-X đang gắn account **A**. Các sự kiện:

~~~text
11:00 User A logout khỏi FieldNotes.
11:01 App chưa có mạng để hoàn tất request unbind.
11:02 User B login; app thiết lập session B.
11:03 Worker chuẩn bị gửi một event riêng tư của A
      tới APNS-X vì token registry chưa kịp cập nhật.

11:04 Backend cũng muốn gửi background hint
      POLICY_UPDATED(version=12) tới B.
      Bản request đầu sai:
        apns-push-type = background
        apns-priority  = 10
        aps.content-available = 1

11:05 B chạm một notification cũ của A còn trên máy.
11:06 B mở FieldNotes bình thường, có mạng.
~~~

Trong ca này, user B **không có quyền đọc phiếu của A**. Nội dung push A là nhạy cảm, và backend có thể kiểm current session/ACL của cả A/B trước send. OS permission của B cho alert không mặc nhiên là consent đọc dữ liệu A.

**Câu hỏi C:**
1. Backend có nên gửi push riêng tư của A lúc 11:03 chỉ vì token còn mapping A cũ không?
2. Client phải làm gì với notification cũ của A được B chạm lúc 11:05?
3. Request background hint ở 11:04 sai ở đâu?
4. Header/payload đúng cho pure background APNs là gì?
5. Nếu silent push không đến, app B lấy policyVersion=12 bằng cách nào?
6. Nếu APNs trả 403 vì provider JWT hết hạn, có được xóa APNS-X như một token invalid không?
7. Khi unbind logout còn pending, xử lý endpoint/account/session để không rò dữ liệu như thế nào?
8. Một B session đăng nhập có được tự “đọc” comment A chỉ vì user đã chạm notification không?

### 31.5. Yêu cầu lập trình và kiểm thử

Ngoài các câu hỏi trên, hãy nộp:

1. Sơ đồ FCM Android, APNs iOS trực tiếp và FCM→APNs gateway.
2. Tài liệu mapping Android channel **field_updates** và iOS alert/thread ID **notes**.
3. Android manifest FirebaseMessagingService và POST_NOTIFICATIONS theo API.
4. Kotlin onNewToken + FCM token registration authenticated; không log raw token.
5. Bảng legacy notification/data/mixed routing foreground/background.
6. Một đoạn giải thích AndroidConfigV2 EAP và điều kiện migration.
7. iOS Push Notifications capability, aps-environment, APNs token callback.
8. Swift UNUserNotificationCenterDelegate willPresent/didReceive và auth routing.
9. Server APNs request alert và background với headers đúng.
10. FCM HTTP v1 request bằng service-account OAuth 2.0, không ở mobile client.
11. Backend push_endpoints registry schema có app instance/account/provider/env.
12. Design transactional outbox và dedupe cho retry send unknown status.
13. Policy xử lý FCM UNREGISTERED và APNs 410 so với 429/503.
14. Chọn ít nhất 12 test cases mục 30 có Expected/Observed.
15. Thiết kế khi OS notification disabled/Focus/DND nhưng inbox vẫn có dữ liệu.
16. Quy trình hết quyền user hoặc đổi tenant sau khi push queued.
17. Quy tắc privacy cho lock screen, APNs token, FCM topic, service-account key.
18. Quyết định khi nào dùng direct APNs và khi nào dùng FCM gateway cho iOS.
19. Báo cáo tình trạng send/accepted/open/read bằng trạng thái đúng.
20. Viết release gates cho lỗi gửi sai account, nhầm sandbox/production và APNs silent header.

### 31.6. Điều kiện chấm rõ ràng

Không cộng các ca độc lập. Ca A có ba devices nhưng **không phải cả ba eligible**. Ca B có ba comments nhưng **không có ba guaranteed notifications**. Ca C cố ý mô tả một registry chưa cập nhật sau logout; **đường xử lý đúng phải bảo vệ account ở backend và client**, không dùng sự trì hoãn unbind làm lý do gửi dữ liệu A cho B.

## 32. Đáp án tự đối chiếu bài FieldNotes

### 32.1. Ca A: đếm event và endpoints

| Đối tượng | Giá trị đúng | Căn cứ |
|---|---:|---|
| **Business comments/events** | **1** | EV-102-7 được commit một lần |
| **Recipient intent** | **1** | U-02 là một người nhận |
| **Eligible devices** | **2** | D-A và D-B On/active/permission cho phép |
| **Initial provider send attempts** | **2** | FCM cho D-A, APNs cho D-B |
| **Visible sends tới D-C** | **0** | User preference Off dù OS permission allowed |
| **Confirmed provider accepted** | **2** | Đề giả định cả hai request success |
| **Confirmed physical/displayed notifications** | **Không xác định** | Provider accepted không là device display evidence |
| **Confirmed open/read từ dữ kiện** | **1 read action** | D-B mở và server ghi readAt |

Không lấy tổng **2 provider accepted** để suy **2 người đọc**. Nếu D-A user mở app sau khi U-02 đã đọc trên D-B, app fetch latest server unread state, không cộng badge/unread từ một notification cũ. D-C không được nhận visible push; quyền OS allowed không ghi đè preference Off.

### 32.2. Ca B: expiration và collapse

- **Số comments server:** **3** (revisions 7, 8, 9).
- **Collapse ID:** Có thể coalesce pending notifications; **không buộc iPhone nhận đủ ba alert** hoặc cùng thứ tự.
- **Expiration:** Cả ba có expiry **09:00**; iPhone trở lại **10:30**, sau expiration **1 giờ 30 phút**. Vì vậy **không kỳ vọng provider giữ/giao những pending notifications sau deadline**; chính sách lưu/giao là best-effort và không tạo quyền đòi provider phát.
- **Current note:** App cần GET và hiển thị **revision 9** (và unread/comments theo API).
- **History:** Nếu cần lịch sử revisions/comments 7–9, fetch từ **database/API có sync cursor**, không khôi phục từ APNs messages.
- **Badge:** Không tự cộng +3 chỉ vì đã gửi ba notifications. Badge/unread phải dựa server unread count và trạng thái đọc cross-device.
- **FCM/APNs accepted:** Không có nghĩa app đã nhận hoặc đã apply revision.

**Phép tính:** 10:30 − 09:00 = **1 giờ 30 phút sau thời hạn gửi giữ**, không phải “delivery latency đúng 1h30”. Thời hạn server đặt chỉ điều khiển thông báo, **không xóa comments server**.

### 32.3. Ca C: không gửi sai user và sửa silent push

**Push của A lúc 11:03:** backend phải **kiểm lại account/ACL và current endpoint binding** rồi **không gửi nội dung riêng tư của A** đến APNS-X trong tình huống B đã login, cho dù request unbind trước đó bị hoãn. Có thể neutralize/suppress push cho endpoint chưa đồng bộ session. Không gửi payload chứa note body để “thử xem còn đúng token không”.

**Notification cũ của A tại 11:05:** app B xác thực B, kiểm quyền truy cập phiếu A, nhận denied và hiển thị trạng thái an toàn; **không đọc cached data A**. Khi B đổi account, nên clear local sensitive cache và in-app notifications của A theo policy; không giả OS Notification Center sẽ tự xóa tất cả entries cũ.

**Background hint sai:** dùng **apns-push-type: background** với **apns-priority: 10** là sai. Sửa thành:

~~~http
apns-topic: com.example.fieldnotes
apns-push-type: background
apns-priority: 5
~~~

Payload:

~~~json
{
  "aps": {
    "content-available": 1
  },
  "type": "POLICY_UPDATED",
  "policyVersion": "12"
}
~~~

Không có **aps.alert/sound/badge** trong một pure silent push. Nếu OS không giao, user B mở app ở 11:06 vẫn **GET policy theo server version/cursor**. Không dựa background push để bảo đảm policy bảo mật áp dụng: server phải thực thi authorization/current policy cho mọi protected requests.

**Provider JWT hết hạn (403):** refresh/sửa APNs provider credential/time; **không xóa APNS-X** vì lỗi nằm ở server auth chứ không chứng minh device token invalid.

**Unbind pending:** bảo vệ ở ba lớp: app client **không render A data**, server **session/account binding/ACL không cho gửi private content sai user**, và endpoint registration **rebind sau login B** khi mạng có; invalidate old association đúng thứ tự. Với trường hợp không chắc endpoint đang gắn ai, **suppress private visible pushes** tới khi registry được đối soát.

### 32.4. Bộ kết luận định lượng

~~~text
Ca A:
  1 business event, 1 recipient intent,
  2 eligible endpoint send attempts,
  2 provider accepted theo giả định,
  0 visible sends cho D-C,
  1 read action từ D-B (không suy display ở D-A).

Ca B:
  3 comments trên server.
  Latest revision = 9.
  Expiration = 09:00.
  Offline tới 10:30 => 90 phút sau expiration.
  Không kỳ vọng nhận các pending pushes đã quá hạn.
  App GET server state, không dựa transport log.

Ca C:
  0 push riêng tư của A nên gửi tới B.
  APNs background priority đúng = 5, không phải 10.
  Pure background aps = content-available 1.
  403 JWT auth không làm APNs device token invalid.
  App B fetch policy mới khi mở ngay cả khi silent push mất.
~~~

### 32.5. Thang đánh giá

| Nhóm | Trọng số | Đạt khi |
|---|---:|---|
| **Push architecture và provider** | 20% | FCM/APNs/gateway và credentials khác nhau |
| **Android channels/permissions** | 15% | Legacy/V2 phân biệt, Android 13, channel controls |
| **iOS entitlement/notifications** | 15% | APNs token vs JWT, alert/background header chuẩn |
| **Backend identity & idempotency** | 20% | Dedupe, 2 eligible sends, auth/account guard |
| **Tính toán và bài tập** | 15% | Revision 9, TTL 09:00/10:30, sửa priority 5 |
| **Security, privacy, offline & test** | 15% | Không lộ account, inbox bền vững, evidence rõ |

Tổng **100%**. Nếu một bài chỉ biết gửi FCM/APNs nhưng cho rằng **200 OK = user đã đọc** hoặc gửi body phiếu cho tài khoản vừa đăng xuất, vẫn **không đạt** yêu cầu trọng tâm.

## 33. Anti-patterns cần tránh

1. **Gọi FCM/APNs rồi đánh dấu message Delivered/Read** dù chỉ có provider accepted.
2. **Đưa APNs .p8 key hoặc Firebase service-account JSON vào app bundle.**
3. **Dùng FCM registration token hoặc APNs device token làm user identity bảo mật.**
4. **Coi FCM token và APNs token là cùng một chuỗi có thể hoán đổi.**
5. **Gửi iOS FCM token trực tiếp vào APNs provider path** hoặc APNs token vào FCM v1 field token.
6. **Cấu hình sai APNs sandbox/production rồi xóa sạch device tokens** khi bị BadDeviceToken.
7. **Đăng ký push endpoint cho user từ userId do client tự gửi**, không xác thực tài khoản.
8. **Không unbind/rebind token khi logout, switch account**, làm lộ thông báo A cho B.
9. **Hiển thị full note body, ảnh, địa chỉ khách hàng trên lock screen** mà không có lý do.
10. **Tin noteId trong notification là quyền truy cập dữ liệu**, bỏ authenticated GET/ACL.
11. **Dùng FCM topic public gửi private comments/assignments** có thể bị client tự subscribe.
12. **Chỉ gọi FirebaseMessaging.getToken một lần khi cài app**, bỏ onNewToken/reinstall.
13. **Log raw push token, provider JWT, OAuth bearer token hoặc private key** trong telemetry.
14. **Xem Google Firebase config file trong app là credential server để gửi push.**
15. **Tạo notification channel Android mỗi lần push với ID ngẫu nhiên** khiến Settings rối.
16. **Đổi channel ID để bật lại sound/importance** user đã tắt.
17. **Tạo channel muộn khi Android 13 app target cũ đang background**, khiến permission prompt chưa hiển thị và push mất.
18. **Không xin POST_NOTIFICATIONS khi cần trên Android 13+**, rồi coi lỗi server.
19. **Xin notification permission ở splash bất chấp user context**.
20. **Xem Android channel giống FCM topic hoặc APNs topic**, nhầm vận chuyển với presentation.
21. **Giả mọi legacy notification background đều gọi onMessageReceived**.
22. **Coi data-only push luôn được xử lý tức thì trong Doze/force-stop**.
23. **Chạy download video lớn trong FirebaseMessagingService callback**, không có công việc bền vững.
24. **Lạm dụng FCM high priority để polling sync**, có thể bị provider hạn chế.
25. **Trộn AndroidConfigV2 EAP và legacy callbacks** mà không kiểm dependency/migration.
26. **Coi AndroidConfigV2 đã GA trên mọi thiết bị**, triển khai EAP SDK vào production vô kiểm soát.
27. **App foreground và OS tự hiển thị cùng một sự kiện hai lần** do double rendering.
28. **Dùng mutable PendingIntent không cần thiết cho notification tap Android** thay vì immutable.
29. **Dùng notification trampoline từ receiver/service** để tự start Activity trên Android mới.
30. **Không xử lý Activity onNewIntent**, khiến tap notification đang chạy không mở đúng phiếu.
31. **Không đặt UNUserNotificationCenterDelegate sớm** rồi mất foreground/tap handler.
32. **Không gọi completionHandler trong iOS delegate/background callback** đúng hợp đồng.
33. **Coi APNs registration token thành công là user cho phép alerts**, bỏ UN authorization.
34. **Dùng APNs background type với priority 10**, tạo request sai.
35. **Dùng aps.alert cho pure silent push** rồi mong không có user-visible effects.
36. **Lặp silent push quá thường xuyên để giữ iOS app chạy**, bất chấp throttle/power.
37. **Dùng PushKit/VoIP cho nhắc hoàn thiện phiếu**, vi phạm mục đích hệ điều hành.
38. **Dùng Critical Alerts để vượt Focus** mà không có entitlement/use case đặc biệt.
39. **Coi aps.thread-id giống apns-collapse-id** hoặc như message transaction ID.
40. **Dùng TTL một giờ rồi hứa push sẽ đến trước một giờ** dù thiết bị offline.
41. **Coi collapse message là đã áp đủ các server revisions**, mất dữ liệu khi offline.
42. **Gửi visible push sau mỗi WorkManager retry**, tạo spam từ một business event.
43. **Xóa token khi APNs 503/FCM UNAVAILABLE**, nhầm lỗi tạm với uninstall.
44. **Retry APNs 400 BadTopic/BadPriority vô hạn** thay vì sửa request.
45. **Không áp user opt-out/digest/quiet hours**, dù token đang active.
46. **Để một notification cũ mở cache của user A khi B login**, bỏ quyền theo session.
47. **Tăng unread badge bằng mỗi push đã gửi**, dù provider drop/coalesce.
48. **Đánh dấu phiếu synced từ push SYNC_ACK** khi outbox/server ACK chưa commit.
49. **Chỉ test Firebase console test sends**, không kiểm API service account/APNs sandbox→production.
50. **Không phân biệt fake callback/unit test với thiết bị thật và OS permission state**.
51. **Coi push là kênh duy nhất cho thông báo khẩn cấp/an toàn**, không có cơ chế xác nhận.
52. **Ghi PASS tất cả ca kiểm thử trước khi có Expected/Observed/evidence thực**.

## 34. Checklist trước khi phát hành

### 34.1. Thiết kế sản phẩm và semantics

- [ ] Push chỉ gửi khi business event hợp lệ đã commit.
- [ ] Có server inbox/sync cursor để khôi phục khi push mất hoặc collapsed.
- [ ] Provider accepted tách khỏi device received, displayed, opened và read.
- [ ] User có thể hoàn thành công việc khi không có notification permission.
- [ ] Event types phân loại rõ visible vs background hint vs local reminder.
- [ ] Với mỗi loại thông báo có recipient ACL, user preference và TTL/collapse policy.
- [ ] Không dùng data-only push để điều khiển tác vụ bền vững cần hoàn tất ngay.
- [ ] Không dùng push duy nhất cho cảnh báo an toàn cần bảo đảm nhận.
- [ ] Quản lý multi-device fan-out, không nhân bản business event theo số thiết bị.
- [ ] App foreground có quy tắc tránh duplicate banners.

### 34.2. Android setup và quyền

- [ ] Firebase project/applicationId/flavor/Play services khớp environment.
- [ ] Google services plugin, BoM và Firebase Messaging versions được kiểm.
- [ ] FirebaseMessagingService manifest không export ngoài ý muốn.
- [ ] onNewToken/GetToken có authenticated backend upsert và error handling.
- [ ] Android 8+ có channels đúng IDs/importance/user text.
- [ ] App không đổi channel ID để lách user overrides.
- [ ] Android 13+ POST_NOTIFICATIONS được request có ngữ cảnh.
- [ ] Android 13 targetSdk cũ có first-channel prompt path được kiểm.
- [ ] Notification permission/channel blocked vẫn cho inbox/foreground sync.
- [ ] Legacy notification/data/mixed foreground/background routing được kiểm.
- [ ] onDeletedMessages có full sync fallback.
- [ ] AndroidConfigV2 chỉ dùng theo SDK EAP/GA thực và migration test riêng.
- [ ] Doze/low battery/app force-stop không được giả delivery guaranteed.
- [ ] Data handling ngắn, long work dùng WorkManager hợp lệ.
- [ ] Notification tap PendingIntent immutable/direct Activity khi áp dụng.
- [ ] onCreate/onNewIntent auth/deep-link routing và back stack đúng.
- [ ] Notification icon, visibility, group/tag và resource build variant hợp lệ.

### 34.3. iOS/APNs setup và quyền

- [ ] Apple Developer App ID có Push Notifications enable.
- [ ] Signing/Provisioning có aps-environment đúng.
- [ ] Dev/sandbox vs production/TestFlight tokens và endpoints được kiểm.
- [ ] UserNotifications authorization/notification settings được đọc đúng.
- [ ] Provisional/Focus/DND/sound/badge được tôn trọng.
- [ ] registerForRemoteNotifications và AppDelegate token/failure callbacks hoạt động.
- [ ] APNs token rotation/reinstall/account binding được đồng bộ.
- [ ] UNUserNotificationCenterDelegate set sớm và completion handlers được gọi.
- [ ] Foreground present policy và tap deep-link không hiển thị nội dung sai quyền.
- [ ] Background Modes Remote notifications chỉ khi silent push feature thật cần.
- [ ] Pure background payload có content-available=1, push-type=background, priority=5.
- [ ] Không kỳ vọng silent push luôn đến/launch app, có foreground sync.
- [ ] Notification Service Extension chỉ khi thật cần, có fallback/time limit.
- [ ] Không lạm dụng VoIP/Live Activities/Critical Alerts vào thông báo thường.

### 34.4. Provider server và credentials

- [ ] APNs .p8/Key ID/Team ID được giữ trong secrets manager.
- [ ] Provider JWT ES256/clock/refresh policy đúng Apple contract.
- [ ] HTTP/2 endpoint, apns-topic, push-type, priority và environment khớp.
- [ ] APNs expiration epoch giây, collapse ID không thay event ledger.
- [ ] FCM HTTP v1 dùng Admin SDK/ADC/OAuth 2.0 service credentials backend.
- [ ] Service account IAM scope tối thiểu, audit/rotation và không client exposure.
- [ ] Token registry có account/installation/provider/appId/environment.
- [ ] Device endpoints được mã hóa hoặc bảo vệ at rest, không log raw tokens.
- [ ] Logout/rebind/rotate có account guard, invalidation race được test.
- [ ] FCM/APNs 4xx configuration vs invalid token vs transient được phân biệt.
- [ ] Retry/backoff/jitter/Retry-After và queue capacity có giới hạn.
- [ ] Outbox eventId/intentId/endpoint attempts hỗ trợ idempotency.
- [ ] Server kiểm ACL/preferences lại trước send khi dữ liệu nhạy cảm.
- [ ] Không gửi nội dung private object lên FCM topics public.
- [ ] Không dùng server accepted response làm read receipt.

### 34.5. Bảo mật, accessibility và offline

- [ ] Lock screen payload trung tính, không full note body/customer data.
- [ ] Deep links luôn kiểm current authentication/tenant/object authorization.
- [ ] Notification stale sau logout không render cached account cũ.
- [ ] User tắt channel/category hoặc preference app không bị override.
- [ ] Text/contrast/large fonts/screen readers đọc được nội dung notification.
- [ ] Không buộc người dùng bật push mới sử dụng chức năng chính.
- [ ] Server inbox/cursor còn đủ dữ liệu cho thiết bị offline lâu.
- [ ] Unread badge dựa data source thật, không increment theo push attempts.
- [ ] Data deletion/retention/SDK analytics được review theo privacy policy.
- [ ] Tokens/secrets được redacted khỏi logs, screenshots và support tickets.

### 34.6. Release gates

- [ ] Có test report với build, targetSdk, iOS, device, permissions, expected, observed, evidence.
- [ ] Test Android legacy routing và V2 EAP chỉ khi có SDK/tooling phù hợp.
- [ ] Test iOS entitlement, sandbox/prod, provider JWT và APNs error classifications.
- [ ] Test token rotation, logout/login, multi-device và permission denied.
- [ ] Test Background App Refresh/Doze/Focus/silent push absence.
- [ ] Test network offline, expiry/collapse, full sync cursor và server read state.
- [ ] Test provider accepted không tự đánh dấu read.
- [ ] Test FCM/API service credentials không lộ qua mobile build/repository công khai.
- [ ] **Chặn release** nếu gửi private push tới account/tenant sai.
- [ ] **Chặn release** nếu notification tap mở cached sensitive data không còn quyền.
- [ ] **Chặn release** nếu server credential .p8/service-account JSON nằm trong app.
- [ ] **Chặn release** nếu APNs sandbox/production hoặc topic/priority sai trên build release.
- [ ] **Chặn release** nếu một callback duplicate tạo hai business transactions.
- [ ] **Chặn release** nếu không có inbox/foreground sync cho dữ liệu có thể mất push.
- [ ] **Chặn release** nếu analytics/notification payload tiết lộ dữ liệu nhạy cảm trái chính sách.
- [ ] **Chặn release** nếu hệ thống giả push delivery hoặc read state trong nghiệp vụ.

## 35. Nguồn chính thức, cập nhật API và kết luận

Các liên kết dưới đây là **tài liệu nền tảng**, không chứng minh build FieldNotes đã tích hợp thành công. Khi nâng Firebase SDK, targetSdk hay iOS/Xcode, đọc **phiên bản hướng dẫn phù hợp** trước khi dùng mã hoặc dữ liệu EAP. Firebase/Apple có thể điều chỉnh behavior theo platform version, quyền và chính sách.

### 35.1. Android/Firebase

- [Get started with FCM Android apps](https://firebase.google.com/docs/cloud-messaging/android/get-started)
- [Receive messages in Android apps — legacy routing và callback](https://firebase.google.com/docs/cloud-messaging/android/receive-messages)
- [FCM notification and data message types](https://firebase.google.com/docs/cloud-messaging/customize-messages/set-message-type)
- [Migrate from AndroidConfig to AndroidConfigV2 — EAP](https://firebase.google.com/docs/cloud-messaging/send/v2-api)
- [Send messages using FCM HTTP v1](https://firebase.google.com/docs/cloud-messaging/send/v1-api)
- [FCM message priority Android](https://firebase.google.com/docs/cloud-messaging/android/message-priority)
- [FCM lifetime of a message](https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-lifespan)
- [FCM token management best practices](https://firebase.google.com/docs/cloud-messaging/manage-tokens)
- [FCM troubleshooting and FAQ](https://firebase.google.com/docs/cloud-messaging/troubleshooting)
- [Android notification channels](https://developer.android.com/develop/ui/views/notifications/channels)
- [Android notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)
- [Android notifications overview](https://developer.android.com/develop/ui/views/notifications)
- [Android background work and WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent)

### 35.2. Apple/APNs

- [Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns)
- [Sending notification requests to APNs](https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns)
- [Setting up a remote notification server](https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server)
- [Pushing background updates to your app](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app)
- [Handling notifications and related actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions)
- [UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter)
- [UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate)
- [Generating a remote notification](https://developer.apple.com/documentation/usernotifications/generating-a-remote-notification)
- [Modifying content in newly delivered notifications](https://developer.apple.com/documentation/usernotifications/modifying-content-in-newly-delivered-notifications)
- [APNs metrics and status](https://developer.apple.com/documentation/usernotifications/viewing-the-status-of-push-notifications-using-metrics-and-apns)
- [Configuring background execution modes](https://developer.apple.com/documentation/xcode/configuring-background-execution-modes)

### 35.3. Checklist cập nhật khi thay SDK

1. Xác nhận Firebase AndroidConfig legacy/V2 **EAP hay GA** theo release notes thật; nếu chưa GA, đánh dấu thử nghiệm.
2. Kiểm Android notification channels và POST_NOTIFICATIONS theo targetSdk/OS.
3. Kiểm Firebase Messaging token lifecycle, HTTP v1 schema, OAuth 2.0/roles và invalid token handling.
4. Kiểm APNs provider JWT, push-type, priority, topic, expiry và token environments theo Apple docs.
5. Rà iOS entitlements, UNUserNotificationCenter permissions, foreground/background behaviors, Focus và privacy.
6. Kiểm server outbox/ACL/account binding sau đăng nhập, logout và token rotation.
7. Chạy lại unit/integration/hardware tests, tách **provider accepted** khỏi **device received/read**.
8. Kiểm user preferences/notification lock-screen content và SDK analytics/credential exposure.
9. Ghi release evidence và known OS limitations trước khi phát hành Android/iOS.
10. Đảm bảo màn hình inbox/foreground sync khôi phục dữ liệu dù mọi pushes đều không đến.

**Kết luận:** Tích hợp push đúng không chỉ là gửi một HTTP request đến Firebase hoặc Apple rồi thấy trả success. Trên Android, cần chọn **FCM message type, kênh thông báo, POST_NOTIFICATIONS, token lifecycle và đúng callback foreground/background theo SDK**. Trên iOS, cần **APNs entitlement, app/device token, UN authorization, provider JWT và payload/header đúng push type**, kể cả khi FCM làm gateway tới APNs. Ở cả hai nền tảng, push là **best-effort notification channel**, không phải database, không bảo đảm đúng thời điểm và không xác nhận người dùng đã đọc. Một thiết kế FieldNotes đáng tin phải **giữ server inbox/outbox làm nguồn sự thật, kiểm quyền khi gửi và khi mở, xử lý token thay đổi và lỗi provider, bảo vệ dữ liệu riêng tư, đồng bộ được khi offline và tôn trọng lựa chọn tắt thông báo**. Đó mới là điều kiện cốt lõi trước khi phát hành.
