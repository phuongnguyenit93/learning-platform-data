# Nhóm thông báo, cập nhật thông báo và tránh gửi trùng

## Bối cảnh bài học và kết quả cần đạt

Ứng dụng **Kiểm Kê Nhanh** có bản Android và iOS. Một nhân viên có thể nhận nhiều thông báo: phiếu đã được duyệt, đồng bộ ảnh đang hoàn tất, lời nhắn từ điều phối viên, hoặc một thao tác cần xác nhận. Khi 12 phiếu đồng bộ gần như cùng lúc, nếu ứng dụng phát 12 âm báo và hiển thị 12 mục lặp, trải nghiệm trở nên nhiễu. Nhưng nếu gộp nhầm **12 lời nhắn khác nhau** thành một thông báo duy nhất, nhân viên lại có thể bỏ sót nội dung quan trọng. Khi server retry một event do mất ACK, thiết bị cũng không được báo hai lần cùng một thay đổi.

Bài thuộc chương **Thông báo** trong module **MOBILE_APPLICATION_DEVELOPMENT**: phát triển, kiểm thử và phát hành ứng dụng trên Android/iOS bằng SDK gốc, có quan tâm vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Chủ đề trực tiếp là **nhóm thông báo, cập nhật thông báo và tránh gửi trùng**. Không có ghi chú học thuật bổ sung từ đầu vào; các số liệu và trường hợp dùng trong bài là ví dụ minh họa, không phải mặc định của hệ điều hành.

Sau bài học, bạn có thể:

1. Phân biệt **nhóm hiển thị**, **kênh thông báo (channel)**, **category/action**, **thread**, **notification ID**, **collapse key**, **deduplication key** và **idempotency key**.
2. Nhóm thông báo trên Android bằng `NotificationCompat.setGroup`, group summary và quản lý channel; cập nhật/cancel bằng ID bền vững thay vì liên tục tạo notification mới.
3. Dùng iOS `UNUserNotificationCenter`, `UNNotificationRequest.identifier`, `threadIdentifier`, `summaryArgument` và thao tác với pending/delivered notifications theo giới hạn của OS.
4. Hiểu **APNs `apns-collapse-id`**, FCM collapse semantics và lý do **push transport có thể retry/duplicate/delay/reorder**; không coi chúng là cơ chế bảo đảm một business event chỉ xử lý một lần.
5. Thiết kế server event ID, account scope, revision, trạng thái inbox và notification presentation mapping để **không gửi/hiển thị lặp** dù app mở/đóng, mất mạng hay đổi account.
6. Cập nhật notification khi tiến độ, số lượng chưa đọc hoặc trạng thái phiếu đổi; tránh stale notification, alert spam và dữ liệu nhạy cảm trên màn khóa.
7. Kiểm thử thông báo riêng biệt, grouped summary, update, cancel, collapse, user dismiss, Android runtime permission và iOS authorization/Focus.

## 1. Thông báo là một ảnh chiếu của trạng thái, không phải nguồn sự thật

Một thông báo có thể xuất hiện qua **push từ server**, do **app tự tạo local notification**, hoặc là một **bản cập nhật của thông báo đã có**. Trạng thái bền vững cần nằm ở backend/database/in-app inbox, không phụ thuộc notification drawer còn hiển thị gì.

### 1.1. Luồng thông báo nhiều lớp

```mermaid
flowchart TD
    EVT["Domain event: form approved"] --> OUT["Server event/outbox"]
    OUT --> DEDUP["Business idempotency + routing policy"]
    DEDUP --> PUSH["APNs / FCM delivery request"]
    PUSH --> OS["OS receives / may suppress / group"]
    OS --> INBOX["App reads canonical inbox state"]
    INBOX --> PRESENT["Local presentation key mapping"]
    PRESENT -->|"New"| POST["Show a notification"]
    PRESENT -->|"Same identity, newer state"| UPDATE["Update or replace representation"]
    PRESENT -->|"No longer relevant"| CANCEL["Remove / expire presentation"]
    POST --> OPEN["User taps deep link"]
    UPDATE --> OPEN
    OPEN --> CHECK["Fetch / authorize current resource"]
```

Những bước có thể có thứ tự khác nhau theo foreground/background và cách SDK xử lý payload; **không giả app code luôn chạy trước khi OS hiển thị push**. Nếu payload được OS tự hiển thị khi app ở nền, client có thể **không có cơ hội chạy reducer/dedup trước khi banner xuất hiện**. Chính vì vậy dedup ở backend và cấu hình push/notification identity quan trọng.

### 1.2. Bốn loại “trùng” khác nhau

| Loại trùng | Ví dụ | Chỗ xử lý chính |
|---|---|---|
| **Business duplicate** | Server phát hai event “Phiếu F đã duyệt lần 7” cho cùng một transition | Event ID/idempotency, server outbox |
| **Transport duplicate** | APNs/FCM retry hoặc hai pipeline cùng gửi cùng event | Server send ledger, client event ID |
| **Presentation duplicate** | Một event tạo hai mục trong notification drawer | Stable notification identity + update/cancel |
| **User-facing noise** | 40 event hợp lệ phát 40 âm báo dù cùng nhóm tiến độ | Aggregation, group policy, alerts/rate limits |

Không có một API đơn lẻ giải quyết cả bốn. Dùng chung `setGroup("forms")` chỉ thay cách **hiển thị**, không xóa business duplicate; còn backend idempotency không tự quyết định người dùng nên nghe 40 lần âm báo hay chỉ một bản tổng hợp.

### 1.3. Những thành phần định danh

| Thành phần | Android | iOS | Dùng cho |
|---|---|---|---|
| **Business event ID** | Trường trong data payload/DB | Trường trong custom payload/DB | Dedup đúng sự kiện |
| **Resource ID + revision** | Ví dụ form F-19 rev 8 | Tương tự | Chống trạng thái cũ ghi đè mới |
| **Presentation key** | `notificationId`, optional `tag` | `UNNotificationRequest.identifier` | Cập nhật/loại bỏ một mục hiển thị |
| **Visual group/thread** | `setGroup(groupKey)` | `threadIdentifier` | Nhóm các notification liên quan |
| **Notification channel** | `NotificationChannel`, channel group | Không tương đương trực tiếp | User controls và mức quan trọng Android |
| **APNs/FCM collapse key** | FCM/Android collapse semantics | `apns-collapse-id` | Thay thế *pending push* theo phạm vi/điều kiện vận chuyển |
| **Operation idempotency** | Server enqueue/send key | Server enqueue/send key | Không tạo side effect trùng |

**Nhóm hiển thị không phải channel.** Trên Android, `NotificationChannelGroup` nhóm **các kênh trong Settings** để người dùng quản lý; `NotificationCompat.setGroup` nhóm **các notification đang hiển thị**. Cùng có chữ “group” nhưng mục đích khác hẳn.

### 1.4. Quy tắc nhanh theo kiểu sự kiện

| Dữ liệu | Chiến lược hợp lý | Điều không nên làm |
|---|---|---|
| Trạng thái đồng bộ một phiếu | **Update** một notification có identity cố định | Tạo notification mới ở mỗi 10% |
| 12 phiếu đã đồng bộ | Một summary nhóm + child items nếu cần | 12 âm báo liên tiếp không kiểm soát |
| Tin nhắn mới 1, 2, 3 trong cuộc hội thoại | Từng message ID trong inbox, presentation thread/summary | Collapse làm mất hoàn toàn message 1 và 2 nếu cần đọc từng tin |
| Một phiếu duyệt được retry gửi 3 lần | Dedup theo event ID/revision | Dựa vào push token để đo “khác nhau” |
| Phiếu đã duyệt rồi bị thu hồi duyệt | New business event, **update/cancel** UI hiện hành nếu policy | Dedup vì resourceID giống nhau rồi bỏ sự kiện thu hồi |
| Hạn chót 10 phút còn lại | Dùng cùng reminder ID/state, hạn chế alert spam | Phát mới mỗi phút vì đồng hồ nhảy |

## 2. Nhóm thông báo: ý nghĩa của một nhóm cần nhất quán

### 2.1. Chọn group key theo hành động người dùng

Một nhóm tốt phản ánh **ngữ cảnh người dùng sẽ xử lý**, chẳng hạn `inventory:approvals`, `inventory:sync`, `conversation:conv-21`. Nhóm quá rộng sẽ trộn cảnh báo an toàn với tiến độ ảnh; nhóm quá hẹp (mỗi event tạo một group) không giảm nhiễu.

```text
Thông báo
├── Phiếu cần duyệt
│   ├── F-19 chờ kiểm tra số lượng
│   └── F-22 chờ xác nhận
├── Đồng bộ và sao lưu
│   └── 12/15 phiếu đã đồng bộ
└── Tin nhắn điều phối
    ├── Cuộc hội thoại C-7: 3 tin chưa đọc
    └── Cuộc hội thoại C-9: 1 tin chưa đọc
```

**Group key thuộc presentation scope**, không tự là tiêu chí authorization. Nếu account A và B cùng dùng thiết bị, không để notification của A và B trộn chung group/kết quả deep link; account/user/tenant phải được kiểm tra bằng dữ liệu hiện hành. Tránh để raw email, tên khách hàng hoặc mã định danh bí mật trong group key dễ bị logging.

### 2.2. Summary và child

- **Child notification** đại diện cho một event/entity hoặc item có thể mở chi tiết.
- **Group summary** đại diện cho tập child, ví dụ “3 phiếu cần xử lý”.
- Một **summary tự tạo** cần cập nhật số lượng khi child bị xóa/đọc/expired. OS cũng có hành vi tự nhóm tùy phiên bản/cấu hình, không khẳng định mọi thiết bị sẽ render group giống nhau.
- **Không cộng số child chỉ từ những notification hiện đang nhìn thấy**: user có thể dismiss một child dù backend vẫn còn việc cần làm. Với số lượng unread/actionable, nguồn sự thật là inbox/query nghiệp vụ theo policy.

### 2.3. Cập nhật notification không giống phát sự kiện mới

Khi tiến độ đồng bộ từ 20% lên 40%, app nên **cập nhật cùng logical notification**, không tạo âm báo mới. Khi một tin nhắn thực sự mới đến cùng cuộc hội thoại, app cần ghi nhận **event mới**, dù cuối cùng UI chỉ hiển thị một summary cho cả thread.

```text
Event identity = điều gì đã xảy ra trong nghiệp vụ?
Presentation identity = ô nào trên UI được thay bằng trạng thái mới?

Không bắt hai identity phải giống nhau.
```

Ví dụ một summary notification của cuộc hội thoại C-7 có ID cố định `conversation:C-7`, nhưng 10 tin nhắn có **10 message IDs** riêng trong inbox. Nếu chỉ dùng summary ID để dedup incoming messages, bạn sẽ **mất dữ liệu**.

### 2.4. Nhóm thông báo khi đã có inbox

Khi người dùng đã đọc hai trong ba phiếu cần duyệt:

1. Backend/inbox cập nhật trạng thái read/handled.
2. Query hoặc local projection còn **1 phiếu cần xử lý**.
3. Cập nhật summary “1 phiếu cần xử lý”, hoặc bỏ summary nếu UI chỉ còn một child theo policy.
4. Xóa/đổi child đã hoàn tất nếu không còn actionable.
5. Không gửi lại một banner “3 phiếu” từ push cũ có revision thấp hơn.

**In-app inbox bền vững** giúp người dùng tìm lại thông tin dù OS đã xóa banner, bật Focus/Do Not Disturb hoặc ứng dụng chưa có quyền hiển thị notifications.

## 3. Mô hình dữ liệu để chống trùng và hỗ trợ cập nhật

### 3.1. Sự kiện, đối tượng hiển thị và trạng thái đã đọc

```text
BusinessEvent:
    eventID                // unique per logical domain transition
    tenantKey
    accountKey
    resourceType
    resourceID
    resourceRevision
    eventType              // FORM_APPROVED, COMMENT_ADDED, SYNC_CHANGED ...
    occurredAtUTC
    canonicalPayloadHash

InboxEntry:
    inboxID                // stable across push retries
    eventID
    accountKey
    resourceID
    readAtUTC?
    handledAtUTC?
    status                 // ACTIVE, ARCHIVED, EXPIRED ...

NotificationProjection:
    accountKey
    presentationKey        // e.g. form:F-19:sync
    visualGroupKey
    latestRevision
    titleAndBodyPolicy
    badgeContribution
    lastShownEventID?
    lastAlertedAt?
    displayState           // QUEUED, PRESENTED, REMOVED, SUPPRESSED
    androidTagAndID? / iosRequestID?

PushDeliveryAttempt:
    eventID
    installationID
    tokenVersion
    deliveryAttemptID
    providerMessageID?
    acceptedByProviderAt?
    retryState
```

Không dùng **push token** làm business event ID hoặc account ID: token có thể thay đổi, bị rotate và một user có nhiều thiết bị. `providerMessageID` là chứng cứ provider **nhận yêu cầu gửi**, không chứng minh user đã nhìn thấy hoặc đọc.

### 3.2. Tính idempotency phải gắn đúng phạm vi

Ví dụ backend có event:

```text
account=A
resource=FORM:F-19
revision=8
eventType=APPROVED
eventID=EV-801

Server sends same event 3 times due to uncertain ACK:
    Attempt 1 -> EV-801
    Attempt 2 -> EV-801
    Attempt 3 -> EV-801

Result:
    inbox row for EV-801: exactly one logical item
    visual notification: at most one current presentation
    transport attempts: may be 3
```

Không chỉ dùng khóa `resourceID=F-19` để dedup mọi sự kiện: F-19 có thể được duyệt, bị thu hồi rồi duyệt lại trong các revision khác nhau. Cần event ID hoặc tuple business có semantics tương đương: `(account, resource, revision, eventType, transitionID)`.

### 3.3. Hai lớp khóa riêng

```text
Dedup business key:
    A / EV-801

Presentation key:
    A / form:F-19:approval-status

Visual group:
    A / approvals
```

Khi EV-802 là “thu hồi duyệt” của F-19 rev 9, **business event khác EV-801**, nhưng có thể **cập nhật presentation key cũ** để hiển thị trạng thái mới. Nếu client chỉ có `notificationId=1` cho toàn app, một phiếu khác có thể ghi đè UI của F-19; ID phải được quản lý và scope đúng.

### 3.4. Sự kiện đến sai thứ tự

```text
T0: EV-801 -> F-19 rev8 APPROVED
T1: EV-802 -> F-19 rev9 REVOKED

Network delivery:
    EV-802 tới trước -> UI: REVOKED
    EV-801 tới sau  -> phải bị coi là stale, không đổi UI về APPROVED.
```

**Event mới ở mức business** và **presentation revision hiện tại** khác nhau. Khi nhận event cũ, có thể lưu audit/inbox nếu policy, nhưng không cho nó ghi đè projection của revision mới. Nếu revision chỉ tăng **trong từng resource**, không dùng chúng để so sánh hai resource khác nhau.

## 4. Android: channel, channel group và visual group

### 4.1. Android có hai kiểu nhóm khác nhau

Trên Android 8.0 (API 26)+, **notification channel** là đơn vị user điều chỉnh âm thanh, mức quan trọng và hành vi theo hệ thống. `NotificationChannelGroup` gom **những channel** trong màn Settings. Nó không tự gộp các notification của cùng nhóm trong notification shade.

```text
NotificationChannelGroup: "inventory"
    ├── Channel: "approvals_v1"  -> có thể alert
    └── Channel: "sync_v1"       -> thường ít làm phiền

Visual groups (NotificationCompat.setGroup):
    ├── "approvals:account-A" -> F-19, F-22, summary
    └── "sync:account-A"      -> một progress/summary
```

Channel cần ổn định qua các lần chạy app để user settings không bị reset vô cớ. Sau khi channel được tạo, **app không thể tùy ý nâng importance/âm thanh nếu user đã cấu hình**; thay behavior quan trọng phải có phiên bản/channel migration cùng giải thích người dùng, không tạo hàng loạt channel để né user preference.

### 4.2. Khởi tạo channel có scope rõ

```kotlin
import android.app.NotificationChannel
import android.app.NotificationChannelGroup
import android.app.NotificationManager
import android.content.Context
import android.os.Build

object NotifyChannels {
    const val GROUP = "inventory_operations"
    const val APPROVALS = "inventory_approvals_v1"
    const val SYNC = "inventory_sync_v1"
}

fun configureNotificationChannels(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return

    val manager = context.getSystemService(
        Context.NOTIFICATION_SERVICE
    ) as NotificationManager

    manager.createNotificationChannelGroup(
        NotificationChannelGroup(
            NotifyChannels.GROUP,
            "Hoạt động kiểm kê"
        )
    )

    val approvals = NotificationChannel(
        NotifyChannels.APPROVALS,
        "Phiếu cần xử lý",
        NotificationManager.IMPORTANCE_DEFAULT
    ).apply {
        group = NotifyChannels.GROUP
        description = "Thông báo phiếu cần duyệt hoặc cần chú ý"
    }

    val sync = NotificationChannel(
        NotifyChannels.SYNC,
        "Đồng bộ dữ liệu",
        NotificationManager.IMPORTANCE_LOW
    ).apply {
        group = NotifyChannels.GROUP
        description = "Tiến độ và trạng thái đồng bộ"
        setShowBadge(false)
    }

    manager.createNotificationChannels(listOf(approvals, sync))
}
```

Phải tạo channel **trước khi post notification** vào channel trên API 26+. Những kênh cũ khi gọi lại `createNotificationChannel(s)` thường được hệ thống giữ thuộc tính hiện hành theo hợp đồng Android; đừng coi gọi hàm này mỗi lần có thể ghi đè lựa chọn importance của user. Có thể điều chỉnh tên/mô tả để bản địa hóa phù hợp, nhưng không xóa/tạo channel mỗi lần login/logout.

### 4.3. Khai báo POST_NOTIFICATIONS trên Android 13+

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />
    <application>
        <!-- Các thành phần ứng dụng -->
    </application>
</manifest>
```

Với app target phù hợp trên Android 13 (API 33)+, phần lớn thông báo **không thuộc diện miễn trừ** cần runtime permission. Foreground services và một số loại notification có quy tắc/ngoại lệ riêng; không thiết kế bằng cách cố gắn một thông báo thông thường thành foreground service để né permission.

```kotlin
import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat
import androidx.core.app.NotificationManagerCompat

fun canPresentOrdinaryNotifications(activity: Activity): Boolean {
    val osPermissionOk =
        Build.VERSION.SDK_INT < 33 ||
        ContextCompat.checkSelfPermission(
            activity,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    return osPermissionOk &&
        NotificationManagerCompat.from(activity)
            .areNotificationsEnabled()
}
```

Điều kiện này là **gate sơ bộ**; channel cụ thể còn có thể bị user tắt/giảm importance hoặc OS hạn chế bằng các chính sách khác. Không dùng `canPresentOrdinaryNotifications` làm bảo đảm một banner sẽ xuất hiện hay user sẽ nhìn thấy. Khi bị từ chối, **in-app inbox vẫn lưu sự kiện**; không đẩy prompt quyền mỗi lần server retry.

### 4.4. Xin quyền từ hành động có ý nghĩa

```kotlin
import android.Manifest
import android.os.Build
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class NotificationPermissionActivity : ComponentActivity() {
    private val permissionLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            // Refresh preference/in-app state.
            // granted KHÔNG phải bảo đảm channel có bật alert.
        }

    fun askAfterUserEnablesNotifications() {
        if (Build.VERSION.SDK_INT >= 33) {
            permissionLauncher.launch(
                Manifest.permission.POST_NOTIFICATIONS
            )
        }
    }
}
```

Đây là ví dụ độc lập về đăng ký ActivityResult trong lifecycle Activity. Trong app thật, nên kiểm tra quyền trước khi launch và giải thích giá trị của thông báo trước khi xin. **Không tự tạo Activity phụ** chỉ để hỏi quyền nếu app đã có Activity chính; chuyển logic vào owner phù hợp. Khi user từ chối hoặc OS giới hạn, tiếp tục chức năng nghiệp vụ, không hứa gửi push thành công sẽ luôn hiển thị.

## 5. Android: nhóm child notifications và summary

### 5.1. Chọn một cặp `tag, id` cho mỗi presentation

Android xác định một notification để update/cancel bằng **integer ID** và có thể thêm **string tag**. Gọi `NotificationManagerCompat.notify(tag, id, notification)` lần nữa với **cùng cặp** sẽ thay bản trình bày hiện có của cặp đó, thay vì tạo item độc lập.

Nếu có nhiều account/resource, một chiến lược thực tế:

```text
Child key:
    tag = "acct-opaque-A:approval:F-19"
    id  = 100

Other form:
    tag = "acct-opaque-A:approval:F-22"
    id  = 100

Summary:
    tag = "acct-opaque-A:approval:summary"
    id  = 101
```

Mỗi **cặp (tag,id)** khác nhau nên không đè lẫn. Không dùng `resourceId.hashCode()` làm integer ID một cách mù quáng nếu có thể va chạm hoặc thay đổi mapping sau process restart; cặp tag/id ổn định và **persisted mapping** giúp cancel đúng mục sau relaunch. Trong hệ thống nhiều tenant, account key nên là **opaque**, không chứa PII.

### 5.2. Kotlin: tạo child notification

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

private const val APPROVAL_GROUP = "inventory:approvals"

fun postApprovalChild(
    context: Context,
    accountKey: String,
    formId: String,
    title: String,
    description: String,
    stableRequestCode: Int
) {
    if (!NotificationManagerCompat.from(context)
            .areNotificationsEnabled()) return

    val intent = Intent(context, MainActivity::class.java).apply {
        action = "open_inventory_approval"
        putExtra("form_id", formId)
        putExtra("account_key", accountKey)
    }
    val pendingIntent = PendingIntent.getActivity(
        context,
        stableRequestCode,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )

    val notification = NotificationCompat.Builder(
        context,
        NotifyChannels.APPROVALS
    )
        .setSmallIcon(R.drawable.ic_stat_inventory)
        .setContentTitle(title)
        .setContentText(description)
        .setStyle(
            NotificationCompat.BigTextStyle()
                .bigText(description)
        )
        .setGroup(APPROVAL_GROUP + ":" + accountKey)
        .setContentIntent(pendingIntent)
        .setAutoCancel(true)
        .build()

    NotificationManagerCompat.from(context).notify(
        "approval:" + accountKey + ":" + formId,
        100,
        notification
    )
}
```

**Điều kiện sử dụng:** `MainActivity`, `R.drawable.ic_stat_inventory` và `stableRequestCode` là thành phần ứng dụng cần định nghĩa. Icon nhỏ phải là resource hợp lệ theo Android; không dùng ảnh lớn làm small icon. Caller phải kiểm runtime `POST_NOTIFICATIONS` khi cần và channel đã tạo trước. Snippet đơn giản dùng `areNotificationsEnabled()` cho toàn app, **chưa** kiểm channel importance; trong production, presentation policy/permission adapter xử lý đầy đủ.

**Ràng buộc PendingIntent:** Android so sánh PendingIntent theo các thuộc tính của Intent; **extras không phải lúc nào cũng tham gia vào identity matching**. Nếu cùng requestCode/action/component cho nhiều form, chúng có thể cùng PendingIntent và `FLAG_UPDATE_CURRENT` làm tất cả item mở **form cuối cùng**. Dùng requestCode được lưu ổn định cho presentation riêng, hoặc URI/data/action duy nhất trong Intent và kiểm quyền khi mở.

### 5.3. Kotlin: tạo group summary

```kotlin
import android.content.Context
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

fun updateApprovalGroupSummary(
    context: Context,
    accountKey: String,
    actionableCount: Int
) {
    val manager = NotificationManagerCompat.from(context)
    val tag = "approval:" + accountKey + ":summary"
    if (actionableCount <= 0) {
        manager.cancel(tag, 101)
        return
    }

    val summary = NotificationCompat.Builder(
        context,
        NotifyChannels.APPROVALS
    )
        .setSmallIcon(R.drawable.ic_stat_inventory)
        .setContentTitle("Phiếu cần xử lý")
        .setContentText("$actionableCount phiếu đang chờ")
        .setGroup(APPROVAL_GROUP + ":" + accountKey)
        .setGroupSummary(true)
        .setGroupAlertBehavior(
            NotificationCompat.GROUP_ALERT_SUMMARY
        )
        .setOnlyAlertOnce(true)
        .build()

    manager.notify(tag, 101, summary)
}
```

**Lưu ý:** `GROUP_ALERT_SUMMARY` yêu cầu group alert behavior phù hợp với phiên bản Android/AndroidX; nó hướng hành vi báo hiệu về summary thay vì từng child trong các tình huống được hỗ trợ, **không bảo đảm OS sẽ render/alert hoàn toàn giống nhau trên mọi máy**. Với nhu cầu “quiet progress”, còn phải đặt channel importance/silent policy đúng; `setOnlyAlertOnce(true)` giảm alert khi update cùng notification, không chặn một event logic trùng nếu app tạo item với ID khác.

`actionableCount` phải lấy từ **inbox/query trạng thái hiện tại**, không chỉ số callback vừa nhận. Nếu có 3 phiếu cần xử lý nhưng user swipe dismiss 1 child, summary có thể vẫn là 3 theo business state; sản phẩm phải quyết định hành vi theo read/dismiss semantics, không tự coi swipe là đã hoàn thành phiếu.

### 5.4. Tạo summary không biến child thành một event duy nhất

Ví dụ user có 3 phiếu F-19/F-22/F-31 cần duyệt:

```text
notification shade:
    group inventory:approvals:A
        summary: 3 phiếu cần xử lý
        child F-19: Chờ duyệt
        child F-22: Chờ duyệt
        child F-31: Chờ duyệt

in-app inbox:
    event EV-801 for F-19
    event EV-802 for F-22
    event EV-803 for F-31
```

Nếu chỉ render summary mà không có child, có thể phù hợp với cập nhật đồng bộ không cần từng mục; nhưng nếu người dùng cần mở từng phiếu trực tiếp, thiết kế summary + child hoặc một màn danh sách sâu. Quyết định dựa trên **hành động người dùng**, không vì group API có sẵn.

### 5.5. Cleanup child/summary có chủ đích

Khi một phiếu không còn cần duyệt:

```kotlin
import android.content.Context
import androidx.core.app.NotificationManagerCompat

fun removeApprovalForForm(
    context: Context,
    accountKey: String,
    formId: String
) {
    NotificationManagerCompat.from(context).cancel(
        "approval:" + accountKey + ":" + formId,
        100
    )
    // Sau đó cập nhật summary từ authoritative inbox.
}
```

Không gọi `cancelAll()` cho một phiếu vì nó xóa cả notifications không liên quan. Khi logout A, cần **danh sách các presentation keys của A được lưu trong DB** để hủy từng child/summary của A, không xóa các thông báo công khai hoặc thuộc B được phép còn lại.

## 6. Android: cập nhật tiến độ, số lượng và trạng thái

### 6.1. Khi nào update cùng notification?

Thích hợp khi event chỉ là **trạng thái mới hơn của cùng một công việc**, ví dụ:

```text
Job SYNC-42:
    0%  -> Preparing
    20% -> Uploading
    65% -> Uploading
    100% -> Completed

Presentation key:
    (tag="sync:account-A:SYNC-42", id=200)

Không:
    Mỗi lần progress tăng tạo một notificationId mới.
```

Nếu hai jobs khác nhau có cùng progress 65%, không được dùng chung một ID chỉ vì phần trăm giống nhau. Với progress rất thường xuyên, cần **throttle/coalesce UI updates** (ví dụ chỉ khi bước thay đổi đáng kể hoặc đủ thời gian) để giảm Binder/UI work, pin và rung/âm báo. Các khoảng thời gian nên được đo theo đặc tính sản phẩm, không có ngưỡng cố định do mọi OS bảo đảm.

### 6.2. Kotlin: cập nhật cùng cặp tag/id

```kotlin
import android.content.Context
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

fun renderSyncProgress(
    context: Context,
    accountKey: String,
    jobId: String,
    progressPercent: Int,
    completed: Boolean
) {
    val progress = progressPercent.coerceIn(0, 100)
    val tag = "sync:" + accountKey + ":" + jobId

    val builder = NotificationCompat.Builder(
        context,
        NotifyChannels.SYNC
    )
        .setSmallIcon(R.drawable.ic_stat_inventory)
        .setContentTitle(
            if (completed) "Đã đồng bộ xong"
            else "Đang đồng bộ dữ liệu"
        )
        .setContentText(
            if (completed) "Các thay đổi đã được gửi"
            else "Tiến độ $progress%"
        )
        .setGroup("inventory:sync:" + accountKey)
        .setOnlyAlertOnce(true)
        .setOngoing(!completed)

    if (completed) {
        builder.setProgress(0, 0, false)
    } else {
        builder.setProgress(100, progress, false)
    }

    NotificationManagerCompat.from(context).notify(
        tag,
        200,
        builder.build()
    )
}
```

**Đây là notification mô tả tiến độ nghiệp vụ**, không tự là notification của foreground service. Nếu thực thi công việc dài hạn đòi foreground service, phải tuân thủ các loại FGS, timeout/lifecycle, notification và Android permission/OS policies riêng. Không dùng `setOngoing(true)` để ngăn người dùng thoát một nghiệp vụ hay giả rằng worker luôn được phép chạy nền.

`completed=true` chỉ hợp lệ nếu **server ACK/DB commit đã được xác minh** tương ứng với job/revision; không lấy số bytes gửi = 100% làm bằng chứng server đã lưu. Khi một job bị lỗi, notification nên cập nhật thành **“Chưa đồng bộ được — thử lại”** thay vì tiếp tục 99% vô thời hạn.

### 6.3. Đừng tạo cảnh báo mới mỗi lần update

`setOnlyAlertOnce(true)` được dùng để giảm alert của các lần update cùng notification identity. Nhưng cần hiểu:

- **Channel importance/sound** do user và hệ thống kiểm soát trên Android 8+.
- **Cùng ID** giúp thay presentation; đổi ID có thể tạo alert như notification mới.
- **Group alert behavior** điều chỉnh nơi âm/rung phát trong các nhóm được hỗ trợ; phải test theo OS.
- Notification do push **tự động hiển thị** từ FCM có thể không đi qua hàm `renderSyncProgress` của app trong cùng thời điểm.
- Một event logic nhận qua hai nguồn (push và local worker) cần **presentation ownership policy**, nếu không cả hai có thể tạo hai item khác nhau.

### 6.4. Cập nhật thông báo khi một event mới đến

Ví dụ một phiếu đã duyệt rev 8 rồi bị thu hồi ở rev 9:

```text
EV-801 (rev8 APPROVED)
  -> render notification approval:F-19
     "Phiếu F-19 đã được duyệt"

EV-802 (rev9 APPROVAL_REVOKED)
  -> cùng presentation key approval:F-19
     "Phiếu F-19 cần kiểm tra lại"

EV-801 retry đến sau EV-802
  -> inbox dedup/stale revision gate
     KHÔNG đổi lại presentation về APPROVED
```

Nếu event đã được xử lý ngoài app, notification đang hiển thị vẫn có thể stale. Khi người dùng nhấn notification, app phải **fetch và authorize trạng thái mới nhất** hoặc mở cached detail với nhãn rõ khi offline; không áp dụng một thao tác nguy hiểm chỉ dựa trên body của banner.

### 6.5. User dismiss không nhất thiết là “đã đọc”

Trên Android người dùng có thể **swipe** thông báo đi; điều này thường chỉ làm mất presentation. Sản phẩm cần quyết định:

- Dismiss chỉ ẩn UI, inbox vẫn unread.
- Tap vào nội dung mở resource, có thể đánh dấu read theo contract.
- Nút “Đã xử lý” là business action, yêu cầu authorization/server hoặc outbox operation.

Không mặc định **dismiss = complete business task**. Một summary được cập nhật từ inbox có thể xuất hiện lại nếu event vẫn actionable, nhưng tránh **repost/alert ngay lập tức** sau khi user dismiss mà không có event mới. Có thể lưu dismiss/snooze policy riêng.

### 6.6. Android channel bị tắt hoặc user không cấp quyền

Một server event vẫn được lưu vào inbox, nhưng client có thể:

1. Không post nếu runtime permission bị từ chối hoặc app notifications disabled.
2. Không ép bật channel đã bị user tắt.
3. Khi user tự bật quyền sau này, cập nhật màn inbox; **không spam lại toàn bộ lịch sử** như notification mới.
4. Chỉ phát local summary nếu có user intent/notification policy phù hợp, có cutoff/rate limits.

**Push accepted** bởi FCM không chứng minh Android hiển thị banner. Kênh có thể ở importance thấp, Focus/DND/OS có thể hạn chế, thiết bị offline hoặc user đã tắt thông báo.

### 6.7. PendingIntent phải trỏ đúng resource và tài khoản

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

fun approvalOpenIntent(
    context: Context,
    requestCode: Int,
    accountKey: String,
    formId: String
): PendingIntent {
    val intent = Intent(context, MainActivity::class.java).apply {
        action = "inventory.open.approval"
        data = Uri.Builder()
            .scheme("inventory")
            .authority("open")
            .appendPath("form")
            .appendPath(formId)
            .build()
        putExtra("account_key", accountKey)
    }
    return PendingIntent.getActivity(
        context,
        requestCode,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

`requestCode` phải được gán bền vững theo presentation/đối tượng hoặc URI/action phải đủ phân biệt, vì PendingIntent matching không dựa duy nhất vào extras. Nếu form IDs có thể giống nhau giữa accounts, URI/data cũng cần account-scoped uniqueness **mà không lộ dữ liệu nhạy cảm**. Bên trong Activity, sau khi mở từ notification phải **kiểm session và quyền xem form trên backend/local DB**, không coi extra `account_key` là giấy phép truy cập.

Trên Android 12+ có các quy tắc notification trampoline/deep link và `PendingIntent` mutability. Dùng **explicit destination** và `FLAG_IMMUTABLE` khi không cần chỉnh sửa extras từ phía hệ thống; chỉ dùng mutable nếu API/chức năng thật sự bắt buộc và giới hạn chặt nơi nhận. Remote input actions có yêu cầu riêng cần đối chiếu phiên bản SDK.

## 7. Android: nguồn thông báo từ FCM và local worker

### 7.1. Tránh hai nơi cùng “sở hữu” một presentation

Một event `EV-801` có thể:

```text
Server -> FCM notification payload
            -> OS tự hiển thị một notification khi app background

App sync worker -> phát hiện EV-801 trong API/inbox
                -> NotificationCompat.notify(...) tạo một notification nữa
```

Kết quả có thể là **hai mục hiển thị** nếu OS tự hiển thị push bằng identity khác và app lại tự post local. Cần chọn một **presentation ownership strategy**:

- **OS-display strategy:** server cấu hình payload notification theo policy, app không tự tạo duplicate local khi cùng event đã được OS hiển thị; vẫn đồng bộ inbox từ backend.
- **App-render strategy:** dùng data message cho các loại event cần render/identity tùy biến, app tự quyết định presentation khi được OS cho thực thi; **không bảo đảm code sẽ chạy ngay trong mọi trạng thái background/terminated**.
- **Hybrid có kiểm soát:** mỗi event type có quy tắc duy nhất về owner, reconciliation với notification ID của OS khi có thể, không để cả hai nhánh luôn post.

Không thể hứa App-render strategy luôn có local alert khi OS không chạy callback background. Sự kiện quan trọng cần **inbox bền vững và UX cập nhật khi app mở lại**, push chỉ là tín hiệu đánh thức/nhắc.

### 7.2. FCM: notification và data message không có cùng behavior

| Dạng | Điểm mạnh | Điều cần lưu ý |
|---|---|---|
| **Notification payload** | Hệ thống/SDK có thể tự hiển thị theo trạng thái app | App không kiểm soát mọi lần trước khi display; cần tránh dual posting |
| **Data payload** | App có thể đọc event ID và render tùy biến khi callback được chạy | OS/background restrictions có thể trì hoãn hoặc không thực thi ngay |
| **Notification + data** | Kết hợp banner và metadata để mở đúng màn | Tương tác foreground/background khác nhau, dễ duplicate nếu app cũng post |

FCM **accepts message** không đồng nghĩa hệ điều hành đã hiển thị hoặc người dùng đã đọc. Đừng đặt business logic “đã gửi đúng một lần” lên số lần `FirebaseMessagingService.onMessageReceived` gọi, vì OS, app lifecycle và SDK có thể khiến client không nhận hoặc xử lý lại ngoài dự đoán.

### 7.3. FCM collapse là giới hạn transport, không phải inbox dedup

Một số FCM messages có semantics **collapsible**: khi có nhiều tin nhắn chưa được giao và cùng collapse key/nhóm theo hợp đồng platform, dịch vụ có thể giữ **thông điệp mới nhất** thay cho các thông điệp chưa giao cũ. Nhưng:

1. Nó không bảo đảm **thu hồi** banner đã xuất hiện.
2. Nó không giải quyết business events ghi hai lần trên backend.
3. Nó không bảo đảm mọi notification/data message có cùng collapse semantics.
4. Nó không phải lý do **mất các tin nhắn/chat events** cần được lưu đủ.
5. Giới hạn số collapse keys/behavior tùy FCM platform và SDK; không đặt vô hạn khóa khác nhau mỗi event.

**Có thể collapse một trạng thái được thay thế**, ví dụ “đồng bộ F-19 đã 20%” rồi “F-19 đã 50%” khi chỉ trạng thái cuối có ích. **Không collapse tùy tiện** “Có 3 đơn hàng khẩn cấp khác nhau” thành một và xóa các business events.

### 7.4. FCM TTL và độ cũ của thông báo

Một push về “Phiếu cần xác nhận trong 5 phút” có thể được giao sau khi phiếu đã được xử lý hoặc hết hạn. Server nên:

- Đặt TTL phù hợp loại event theo khả năng provider.
- Đính resource ID/revision/event time, không chỉ string body.
- Tránh alert lại nếu trạng thái hiện tại mới hơn.
- Cho client fetch canonical state khi người dùng tap.

**TTL là kiểm soát vận chuyển**, không sửa một notification đã hiển thị và không thay thế cập nhật inbox. Dù event được gửi đúng lúc, app có thể offline/Focus/DND làm việc hiển thị khác kỳ vọng.

## 8. iOS: permission, categories và thread identifier

Trên iOS, `UNUserNotificationCenter` quản lý yêu cầu thông báo local, thông báo đã giao và các thao tác với hệ thống notification. **`threadIdentifier`** được dùng để nhóm các thông báo liên quan trong UI do OS điều khiển. **`categoryIdentifier`** dùng để khai báo hành động/kiểu notification, **không thay thế thread/group identity**.

### 8.1. Các trường định danh trên iOS

| Thuộc tính | Công dụng | Không phải |
|---|---|---|
| `UNNotificationRequest.identifier` | ID của local notification request để tìm/hủy/thay pending request | Business event ID bắt buộc |
| `UNMutableNotificationContent.threadIdentifier` | Gom notification theo thread/conversation/ngữ cảnh | Dedup hoặc bảo đảm có một banner |
| `categoryIdentifier` | Gắn các actions và behavior được đăng ký | Visual group |
| `summaryArgument` / `summaryArgumentCount` | Metadata cho cách OS tổng hợp notification summary trên phiên bản hỗ trợ | Số unread authoritative của backend |
| `badge` | Giá trị badge đề nghị trên icon app | Số thông báo OS đã hiển thị hay đã đọc |
| `interruptionLevel` | Mức độ gián đoạn trên iOS 15+ theo chính sách | Cách vượt Focus/DND tùy ý |
| APNs `apns-collapse-id` | Thay thế/collapse push đang chờ giao theo phạm vi APNs | Cập nhật notification đã mở hoặc event dedup |

Một thread “Phiếu cần duyệt” có nhiều requests khác nhau, mỗi request có ID. Trường `threadIdentifier` giống group presentation, còn `identifier` là identity cho thao tác với **yêu cầu**.

### 8.2. Authorization và Notification Settings

```swift
import Foundation
import UserNotifications

final class NotificationAuthorization {
    private let center = UNUserNotificationCenter.current()

    func requestAfterUserChoice() async throws -> Bool {
        try await center.requestAuthorization(
            options: [.alert, .sound, .badge]
        )
    }

    func readSettings(
        completion: @escaping (UNNotificationSettings) -> Void
    ) {
        center.getNotificationSettings { settings in
            DispatchQueue.main.async {
                completion(settings)
            }
        }
    }
}
```

Đây là luồng **user-initiated**, không nên xin quyền trong mỗi lần SwiftUI `body` được dựng lại. `authorized`, `denied`, `notDetermined`, `provisional` và trạng thái khả dụng theo loại ứng dụng/OS cần được xử lý; **provisional** có thể không phát banner/âm thanh như full authorization. Ngay cả `authorized` cũng không bảo đảm alert khi Focus hoặc Scheduled Summary can thiệp.

App vẫn cần **in-app inbox** và đường xem thông tin khi user không cho thông báo. Khi user đổi Settings, refresh lúc scene active/foreground, không giả app được tự sửa notification preferences của OS.

### 8.3. Tạo local notification với thread và request ID riêng

```swift
import Foundation
import UserNotifications

struct IOSPresentationKey {
    let accountKey: String
    let formID: String

    var identifier: String {
        "approval:" + accountKey + ":" + formID
    }

    var thread: String {
        "inventory-approvals-" + accountKey
    }
}

func presentApprovalOnIOS(
    key: IOSPresentationKey,
    title: String,
    detail: String,
    completion: @escaping (Error?) -> Void
) {
    let content = UNMutableNotificationContent()
    content.title = title
    content.body = detail
    content.threadIdentifier = key.thread
    content.categoryIdentifier = "INVENTORY_APPROVAL"
    content.userInfo = [
        "formID": key.formID,
        "accountKey": key.accountKey
    ]

    let request = UNNotificationRequest(
        identifier: key.identifier,
        content: content,
        trigger: nil // Yêu cầu local presentation ngay.
    )

    UNUserNotificationCenter.current().add(
        request,
        withCompletionHandler: completion
    )
}
```

`accountKey` trong ví dụ là **opaque ID**, không chứa email/tên người dùng. Sử dụng `trigger:nil` để yêu cầu hiển thị ngay khi được xử lý; **không hứa banner luôn xuất hiện** trong Focus, notification settings hoặc foreground. App phải đăng ký category trước khi tạo notification có actions, nếu muốn các actions hoạt động.

**Đặc biệt quan trọng:** cùng `UNNotificationRequest.identifier` có thể giúp thay **pending local request** theo hợp đồng của UNUserNotificationCenter. Nhưng đừng suy việc `add` lại cùng ID sẽ **cập nhật mọi delivered notification một cách im lặng, không re-alert** trên mọi iOS. Với notification đã delivered, cần xem xét `getDeliveredNotifications`, `removeDeliveredNotifications` và re-present theo UX policy, biết rằng remove/add **không atomic** và có thể tạo alert mới. Đối với dữ liệu cần cập nhật liên tục, in-app inbox/live activity (khi phù hợp) có thể là bề mặt tốt hơn.

### 8.4. Một thread với nhiều phiếu

```text
Request identifier:
    approval:A:F-19
    approval:A:F-22
    approval:A:F-31

Thread:
    inventory-approvals-A

OS may visually group these notifications.
App inbox still has 3 independent business events.
```

OS quyết định cách hiển thị dựa vào iOS version, settings, Focus, Notification Summary và cách người dùng tương tác. Không thiết kế UI cần **đúng chính xác** ba child card theo một thứ tự cố định trong Notification Center; màn inbox là nơi hiển thị danh sách đầy đủ/ổn định.

### 8.5. Summary metadata không phải phép đếm tin chưa đọc

```swift
import UserNotifications

func makeConversationSummaryContent(
    conversationName: String,
    unreadCount: Int,
    threadID: String
) -> UNMutableNotificationContent {
    let content = UNMutableNotificationContent()
    content.title = conversationName
    content.body = "Bạn có tin nhắn cần xem."
    content.threadIdentifier = threadID
    content.summaryArgument = conversationName
    content.summaryArgumentCount = max(1, unreadCount)
    return content
}
```

`summaryArgument` và `summaryArgumentCount` cung cấp metadata cho hệ thống hỗ trợ cách tóm tắt, **không phải API yêu cầu OS hiển thị nguyên văn “N tin mới”**. Giá trị `unreadCount` phải lấy từ model/inbox và được kiểm tra phù hợp iOS behavior, không tự cộng thêm 1 mỗi lần callback vì push có thể trùng hoặc đến sai thứ tự.

### 8.6. Khai báo category và action

```swift
import UserNotifications

func registerNotificationCategories() {
    let open = UNNotificationAction(
        identifier: "OPEN_FORM",
        title: "Mở phiếu",
        options: [.foreground]
    )
    let category = UNNotificationCategory(
        identifier: "INVENTORY_APPROVAL",
        actions: [open],
        intentIdentifiers: [],
        options: []
    )
    UNUserNotificationCenter.current()
        .setNotificationCategories([category])
}
```

Khi user chọn action, delegate nhận `UNNotificationResponse`. Phải **đối chiếu account hiện tại, fetch canonical resource và kiểm quyền** trước khi mở hoặc thực thi business action. Không coi `userInfo["accountKey"]` tự nó là chứng nhận authorization.

### 8.7. Foreground presentation policy

Trên iOS, ứng dụng đang foreground có thể nhận delegate callback và quyết định việc hiển thị notification trong khi UI có thể đã cho người dùng thấy cùng nội dung. Ví dụ:

```swift
import UserNotifications

final class AppNotificationDelegate:
    NSObject, UNUserNotificationCenterDelegate {

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler:
            @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        // Ví dụ policy: khi người dùng đã ở màn Inbox,
        // không bật thêm banner/sound trùng nội dung.
        // Trong app thật, query coordinator/current screen state.
        completionHandler([])
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler: @escaping () -> Void
    ) {
        defer { completionHandler() }
        let metadata = response.notification.request.content.userInfo
        // Forward metadata to router; không xử lý nghiệp vụ
        // nguy hiểm chỉ từ payload không được xác minh.
        _ = metadata
    }
}
```

Trong ví dụ, `completionHandler([])` là policy **không hiển thị alert foreground**; không dùng y nguyên cho mọi loại thông báo quan trọng. `UNUserNotificationCenter.current().delegate` phải được đặt ở lifecycle phù hợp trước khi cần nhận callback; kết quả của delegate cần được chuyển vào UI/business coordinator có ownership rõ. **Chỉ gọi completion một lần** và không chặn callback bởi network request dài; các tác vụ xử lý sau tap có thể async theo kiến trúc riêng.

Foreground suppression không xóa business event khỏi inbox. Một thông báo server gửi khi app foreground có thể được xử lý bằng cập nhật nội dung màn đang xem, thay vì một banner lặp không cần thiết.

## 9. iOS: pending, delivered, cập nhật và dọn thông báo

### 9.1. Pending và delivered khác nhau

| Trạng thái | Đặc điểm | API có liên quan |
|---|---|---|
| **Pending local request** | Đang chờ thời điểm/điều kiện trigger | `getPendingNotificationRequests`, `removePendingNotificationRequests` |
| **Delivered notification** | OS đã ghi vào danh sách delivered mà API có thể truy vấn | `getDeliveredNotifications`, `removeDeliveredNotifications` |
| **In-app inbox entry** | Dữ liệu nghiệp vụ do backend/app lưu bền vững | Database/repository của ứng dụng |
| **Server push queued** | APNs/FCM có thể đang giữ chờ giao | Provider, TTL/collapse semantics |

`removePendingNotificationRequests` không mặc định xóa mọi delivered item cùng event, và `removeDeliveredNotifications` **không thay đổi trạng thái inbox trên server**. Tình trạng delivered còn bị ảnh hưởng bởi user dismiss, Focus và OS; **không dùng kết quả `getDeliveredNotifications` làm bằng chứng mọi push từng được hiển thị**.

### 9.2. Tìm pending/delivered theo prefix đã lưu

```swift
import Foundation
import UserNotifications

func inspectApprovalNotifications(
    accountKey: String,
    completion: @escaping (_ pendingIDs: [String],
                           _ deliveredIDs: [String]) -> Void
) {
    let center = UNUserNotificationCenter.current()
    let prefix = "approval:" + accountKey + ":"

    center.getPendingNotificationRequests { pending in
        center.getDeliveredNotifications { delivered in
            let pendingIDs = pending.map(\.identifier)
                .filter { $0.hasPrefix(prefix) }
            let deliveredIDs = delivered
                .map { $0.request.identifier }
                .filter { $0.hasPrefix(prefix) }
            DispatchQueue.main.async {
                completion(pendingIDs, deliveredIDs)
            }
        }
    }
}
```

Trong thực tế, **persist presentation mapping** trong DB để có thể cancel sau relaunch/logout; việc quét hệ thống chỉ là **đối soát phụ trợ**, không phải nguồn duy nhất. Nếu event/projection không còn trong hệ thống notification vì user đã dismiss, app không tự suy nghiệp vụ đã xử lý. Prefixed IDs có thể chứa account key chỉ khi key là opaque, không lộ email/user secrets.

### 9.3. Xóa pending và delivered của một projection

```swift
import UserNotifications

func removeApprovalPresentation(_ requestID: String) {
    let center = UNUserNotificationCenter.current()
    center.removePendingNotificationRequests(
        withIdentifiers: [requestID]
    )
    center.removeDeliveredNotifications(
        withIdentifiers: [requestID]
    )
}
```

Hành động này có ích khi phiếu đã được xử lý hoặc user logout mà policy yêu cầu ẩn dữ liệu account. **Không coi nó là xóa event khỏi backend**, hay bảo đảm “không có banner nào có thể tới sau” nếu server vẫn gửi remote push cũ. Cần server-side routing/account invalidation và push TTL.

### 9.4. “Update” một delivered notification không phải atomic replace

Một ứng dụng có thể muốn sửa body “Đang đồng bộ 40%” thành “Đồng bộ hoàn tất”. Cần chọn bề mặt phù hợp:

1. **In-app progress**: UI/repository cập nhật trực tiếp khi app mở; không cần hệ thống phát alert.
2. **Local pending request**: cùng identifier được dùng để điều chỉnh request chưa giao trong API theo hợp đồng.
3. **Delivered notification**: remove delivered rồi add request mới khi thật sự cần; có khoảng trống hiển thị và có nguy cơ alert lại.
4. **Remote push mới**: không bảo đảm OS thay in-place item đã delivered; cấu hình thread/collapse có thể hỗ trợ grouping/transport nhưng không phải local UI transaction.
5. **Live Activities** (khi phù hợp, có entitlement/capability và policy): tối ưu cho trạng thái thay đổi theo thời gian với vòng đời riêng, **không thay thế inbox hay business event dedup**.

**Không hứa một API iOS tương đương tuyệt đối với Android `notify(sameTag,sameId)` để update một delivered item mà không phát alert mới.** Hành vi của iOS Notification Center được OS quản lý. Nếu thông tin biến động nhanh, cân nhắc chỉ alert tại **sự kiện quan trọng** và hiển thị các bước trung gian trong app.

### 9.5. Badge không là bộ đếm mỗi lần push

Giả sử server có 5 phiếu chưa xử lý và gửi lại một push ba lần. Cách sai:

```text
badge = previousBadge + 1 for each received push
=> 5 -> 6 -> 7 -> 8 dù số phiếu thực vẫn là 5.
```

Cách đúng là tính **số lượng authoritative** theo phạm vi tài khoản và định nghĩa badge. Nếu app chỉ hỗ trợ một account active thì badge có thể dựa vào inbox của account đó; nếu hỗ trợ nhiều account thật, phải có policy rõ liệu badge tổng hợp hay chỉ active account. Khi logout A, không để badge A tiếp tục lộ trên màn khóa của B.

```swift
import UserNotifications

func setBadgeFromAuthoritativeUnreadCount(
    _ unreadCount: Int,
    completion: @escaping (Error?) -> Void
) {
    let count = max(0, unreadCount)
    if #available(iOS 16.0, *) {
        UNUserNotificationCenter.current().setBadgeCount(
            count,
            withCompletionHandler: completion
        )
    } else {
        // Triển khai API badge phù hợp deployment target cũ
        // và chính sách permission; không increment từ push.
        completion(nil)
    }
}
```

**Không dùng `completion(nil)` ở nhánh iOS cũ như bằng chứng đã cập nhật badge**; ví dụ cố ý chỉ minh họa API hiện đại và yêu cầu adapter cho deployment target thấp hơn. Nếu permission badge bị hạn chế, callback không có lỗi ở ứng dụng cũng không chứng minh icon sẽ hiển thị con số theo ý muốn.

## 10. APNs và FCM: collapse ID khác thread và event ID

### 10.1. Trên APNs, có hai khóa phục vụ hai giai đoạn

| Trường | Nằm ở đâu | Vai trò |
|---|---|---|
| `apns-collapse-id` | Header của APNs request | Cho provider thay thế nhiều notification **đang chờ giao** có cùng collapse ID trong phạm vi hỗ trợ |
| `thread-id` | Dữ liệu trong `aps` payload | Gợi ý OS nhóm **các notifications hiển thị** theo thread |
| `event_id` | Payload nghiệp vụ riêng của app | Client/backend dedup logical event |
| `notification request ID` | Local UNNotificationRequest | Quản lý local pending/delivered presentation |

Ví dụ, ba trạng thái tiến độ của **một form** có thể dùng collapse ID chung `form-sync-F19`. Nhưng **ba tin nhắn riêng** trong một hội thoại cần 3 event IDs; dùng cùng thread để nhóm UI, không mặc định collapse để mất hai messages chưa giao.

### 10.2. Ví dụ thông báo APNs cho một phiếu

Headers (khái niệm):

```text
apns-push-type: alert
apns-topic: com.example.inventory
apns-collapse-id: form-F19-state
```

Payload JSON:

```json
{
  "aps": {
    "alert": {
      "title": "Phiếu F-19 đã cập nhật",
      "body": "Trạng thái mới đang chờ bạn xem."
    },
    "thread-id": "inventory-approvals-A",
    "badge": 3
  },
  "event_id": "EV-802",
  "resource_id": "F-19",
  "resource_revision": "9",
  "account_key": "opaque-A"
}
```

Các trường `event_id`/`account_key` minh họa custom payload, không phải trường chuẩn APNs. Trong sản phẩm thật, **không gửi nội dung bí mật của phiếu, mã truy cập hay PII** trong payload có thể hiển thị trên màn khóa hoặc bị lưu debug. Cần áp dụng quy định kích thước payload/header và `apns-collapse-id` theo tài liệu APNs của phiên bản hiện tại.

`apns-collapse-id` không có nghĩa tất cả pushes cùng ID được user nhìn thấy đúng một lần, không thu hồi banner đã hiển thị và không làm notification trong app inbox biến mất. Để thay trạng thái UI hiện hành sau khi app mở, cần đọc resource revision mới nhất.

### 10.3. FCM HTTP v1 minh họa Android collapse và APNs header

```json
{
  "message": {
    "token": "device-installation-token",
    "data": {
      "event_id": "EV-802",
      "account_key": "opaque-A",
      "resource_id": "F-19",
      "resource_revision": "9"
    },
    "android": {
      "collapse_key": "form-F19-state",
      "ttl": "60s"
    },
    "apns": {
      "headers": {
        "apns-push-type": "alert",
        "apns-collapse-id": "form-F19-state"
      },
      "payload": {
        "aps": {
          "alert": {
            "title": "Phiếu F-19 đã cập nhật",
            "body": "Mở ứng dụng để xem."
          },
          "thread-id": "inventory-approvals-A"
        }
      }
    }
  }
}
```

Đây là **minh họa định dạng FCM HTTP v1**, không phải request có thể gửi trực tiếp vào APNs. Trong production, thường build payload theo **token/platform đúng**, không dựa vào một config hỗn hợp cho mọi OS; kiểm tra version FCM Admin SDK/HTTP v1 schema, TTL, APNs headers và app foreground/background behavior. Nếu Android data message không có notification payload, OS không nhất thiết tự hiện banner; client cần quyết định render khi được chạy.

**Cảnh báo an toàn:** Token trong ví dụ chỉ là placeholder, không chứa token thật. FCM collapse có giới hạn và ngoại lệ theo loại thông điệp/platform; không dùng `collapse_key` như store giữ toàn bộ lịch sử của account.

### 10.4. Collapse có thể làm mất *trạng thái trung gian* — đôi khi đúng, đôi khi sai

```text
State updates for same sync job:
    P1=10%, P2=40%, P3=90%, P4=COMPLETED
    -> nếu client offline, chỉ trạng thái mới nhất có ích.

Distinct chat messages:
    M1="Hàng tới cổng", M2="Thiếu 2 kiện", M3="Đổi ca"
    -> ba message IDs phải còn đủ trong inbox.
       UI có thể nhóm lại nhưng không bỏ M1/M2.
```

Không dùng cùng `collapse ID` cho toàn bộ “phiếu cần xử lý” nếu mỗi event yêu cầu một hành động độc lập. Collapse key thường gắn **resource state snapshot hoặc loại tín hiệu có thể thay thế**, trong khi business dedup key gắn **đúng event identity**.

### 10.5. Token, topic và nhiều thiết bị

- Push token là **địa chỉ của app installation** tại một thời điểm, không phải bản sắc user bất biến.
- Cần xử lý **token rotation, invalid/expired tokens và đăng xuất/đổi account**; server không giữ routing sai sau khi B login.
- Topic broadcast dùng khi phù hợp chính sách, không gửi thông tin account cá nhân qua topic chung mà nhiều người có thể subscribe.
- User A có thể có hai thiết bị; **hai thiết bị nhận cùng event không phải business duplicate**, và user có thể nhìn thấy trên cả hai theo chính sách.
- Mỗi thiết bị có thể có một ledger `(eventID, installationID)` cho presentation; dedup global không được xóa notification hợp lệ của thiết bị thứ hai.

### 10.6. Server ACK từ APNs/FCM không là read receipt

```text
Provider accepted message
    != device delivered
    != notification displayed
    != user tapped
    != user read
    != business action completed
```

Mỗi mốc cần nguồn bằng chứng và quyền riêng. Nếu ứng dụng muốn biết “đã đọc”, hãy có **read action** trong inbox/API theo người dùng và account; không suy từ việc provider trả message ID. Nếu muốn biết delivery telemetry, tuân thủ khả năng SDK và chính sách bảo mật, không giả provider cung cấp chứng nhận người dùng đã thấy.

## 11. Chống trùng từ backend: event outbox và send ledger

### 11.1. Bắt đầu ở transaction nghiệp vụ, không ở notification screen

Một server xử lý duyệt phiếu nên:

```text
Transaction:
    UPDATE form F-19 to revision 8 APPROVED
    INSERT business event EV-801 (unique event ID)
    INSERT notification outbox record for EV-801
COMMIT

Outside transaction:
    dispatcher reads outbox and routes to installations
    delivery retries use same EV-801 identity
```

Nếu business update đã commit mà event notification chưa được ghi bền vững, có thể **mất thông báo** sau crash. Nếu event được gửi trực tiếp **trước** business commit mà transaction rollback, client có thể nhận “đã duyệt” dù thực tế chưa duyệt. **Transactional outbox** giúp giữ business state và yêu cầu phát event nhất quán trong một hệ quản trị hỗ trợ transaction. Việc gửi tới APNs/FCM vẫn diễn ra **sau commit**, có thể retry nên cần idempotency.

### 11.2. Database uniqueness phù hợp

```sql
-- Lược đồ khái niệm, điều chỉnh theo PostgreSQL/DB đang dùng.
CREATE TABLE notification_events (
    account_key TEXT NOT NULL,
    event_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    resource_revision BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    PRIMARY KEY (account_key, event_id)
);

CREATE TABLE notification_deliveries (
    account_key TEXT NOT NULL,
    event_id TEXT NOT NULL,
    installation_id TEXT NOT NULL,
    state TEXT NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    provider_message_id TEXT,
    PRIMARY KEY (account_key, event_id, installation_id)
);
```

Một row cho `(accountKey,eventID,installationID)` không có nghĩa chỉ gửi **một network request**: có thể có nhiều delivery attempts khi không biết provider ACK. Dùng `attempt_count` và operation state để retry, nhưng vẫn giữ **một logical delivery**. Có thể cần thêm khóa theo notification type, channel, locale, target device và policy version nếu một event có nhiều presentation khác nhau.

### 11.3. Event ID và provider message ID là hai trục

```text
Logical event EV-801
    -> APNs/FCM attempt T1, providerMessageID=P-11
    -> timeout before ACK
    -> retry attempt T2, providerMessageID=P-12

Logical event count: 1
Provider attempts: 2
Potential device deliveries: 0, 1, or 2
```

Không dùng `providerMessageID=P-11` để suy event P-12 là mới, vì hai attempts có thể cùng `eventID`. Client phải dedup **EV-801**, trong khi phía server quản lý retry/backoff mà không tạo logical notification event mới.

### 11.4. Tránh phát lại sự kiện cũ khi user vừa đăng nhập

Một inbox event tồn tại từ ngày trước có thể vẫn unread, nhưng không nên tự phát 50 banners khi app được cài lại hoặc user login:

- **Inbox refresh**: tải canonical unread list, cập nhật badge và UI, không tự alert mọi item cũ.
- **Push alert**: áp dụng thời hạn, event novelty và presentation/alert ledger phù hợp.
- **Reconciliation**: ghi event ID/revision đã thấy để không render duplicate khi app mở lại.
- **Login B trên thiết bị A**: gỡ routing/notifications liên quan A theo policy, không hiện lại chúng khi B xem inbox.

Nếu backend dùng cursor theo user/account, hãy phân biệt **cursor đã tải dữ liệu** với **read cursor của người dùng**. Downloaded không tự nghĩa read; các thiết bị có thể tiến hành tải vào lúc khác nhau.

### 11.5. Trạng thái thông báo bền vững

```text
NotificationDelivery:
    NEW -> QUEUED -> PROVIDER_ACCEPTED
             |             |
             v             v
          RETRYABLE      EXPIRED

InboxEntry:
    UNREAD -> READ -> ARCHIVED
                  -> HANDLED

Presentation:
    NOT_PRESENTED -> PRESENTED -> UPDATED -> REMOVED
                         |          |
                         +-> DISMISSED
```

Đây là ba state machines **không đồng bộ tuyệt đối**. ProviderAccepted không dẫn thẳng tới InboxRead; user dismiss notification không tự set InboxHandled; local update có thể xảy ra khi hệ thống không hiển thị vì Focus/DND.

### 11.6. Tại sao không chỉ tin APNs/FCM collapse?

Giả sử server đã tạo **hai business events giống nhau do retry transaction lỗi**:

```text
EV-801 FORM_APPROVED(F-19, rev8)
EV-801-DUP FORM_APPROVED(F-19, rev8) // duplicated domain effect
```

Dù cả hai cùng collapse ID, có thể chỉ một push chờ được gửi, nhưng **inbox đã có hai rows** và người dùng có thể đọc hai lần. Ngược lại, nếu hai distinct chat messages có cùng collapse key, provider có thể bỏ các message chưa giao, làm thiếu nội dung notification. Server phải **đảm bảo event creation idempotent theo domain transition**, còn collapse chỉ là chính sách vận chuyển cho update có thể thay thế.

## 12. Client: event reducer chống trùng và revision rollback

### 12.1. Xử lý sự kiện theo account/event ID trong transaction

Khi client nhận payload từ FCM, APNs, deep link hoặc inbox refresh, hãy đưa về cùng **use case/repository**:

```mermaid
sequenceDiagram
    participant PUSH as Push callback
    participant API as Backend Inbox API
    participant REPO as Notification Repository
    participant DB as Local DB
    participant UI as OS Notification / In-app UI
    PUSH->>REPO: EV-801 A F-19 rev8
    REPO->>DB: INSERT event IF NOT EXISTS, unique A+EV-801
    DB-->>REPO: Inserted
    REPO->>DB: Update projection if rev8 >= current
    REPO->>UI: Post/update presentation
    API->>REPO: EV-801 A F-19 rev8 (duplicate)
    REPO->>DB: INSERT event IF NOT EXISTS
    DB-->>REPO: Already exists
    REPO->>UI: No duplicate alert
    API->>REPO: EV-802 A F-19 rev9
    REPO->>DB: Insert event, advance projection to rev9
    REPO->>UI: Update presentation for F-19
```

**Không phải lúc nào dùng `>=` cũng đúng.** Nếu hai events cùng revision nhưng khác business transitions/priority, cần tie-breaker/version contract. Ví dụ ở đây giả định **một trạng thái có thứ tự duy nhất trên mỗi revision**, event EV-801 retry hoàn toàn giống payload; business rules tổng quát cần event sequence hoặc server-authored projection version.

### 12.2. Kotlin: reducer thuần cho state notification

```kotlin
data class NotificationEvent(
    val accountKey: String,
    val eventId: String,
    val resourceId: String,
    val resourceRevision: Long,
    val state: String
)

data class ProjectionSnapshot(
    val accountKey: String,
    val resourceId: String,
    val latestRevision: Long,
    val latestState: String
)

sealed interface ProjectionDecision {
    data object WrongAccount : ProjectionDecision
    data object StaleRevision : ProjectionDecision
    data object SameRevision : ProjectionDecision
    data class Apply(
        val revision: Long,
        val state: String
    ) : ProjectionDecision
}

fun decideProjection(
    incoming: NotificationEvent,
    current: ProjectionSnapshot?
): ProjectionDecision {
    if (current == null) {
        return ProjectionDecision.Apply(
            incoming.resourceRevision, incoming.state
        )
    }
    if (incoming.accountKey != current.accountKey ||
        incoming.resourceId != current.resourceId
    ) return ProjectionDecision.WrongAccount

    return when {
        incoming.resourceRevision < current.latestRevision ->
            ProjectionDecision.StaleRevision
        incoming.resourceRevision == current.latestRevision ->
            ProjectionDecision.SameRevision
        else -> ProjectionDecision.Apply(
            incoming.resourceRevision, incoming.state
        )
    }
}
```

**Lưu ý:** reducer này chỉ chọn **projection mới hơn của một resource**, không là bộ dedup đầy đủ. Repository còn phải kiểm **event ID đã lưu chưa** bằng unique constraint, account/session authorization và payload consistency. `SameRevision` có thể đòi đối soát nếu backend cho nhiều event types cùng resource revision; không dùng code này nguyên xi nếu domain contract không quy định tính duy nhất của revision.

### 12.3. Transaction của repository

```text
Input: event with account A, ID EV-802, form F-19, revision 9.

DB transaction:
    current account scope accepted?
    insert (A, EV-802) only if absent
    validate payload/schema/signature from trusted source
    read projection for (A, F-19, approval-state)
    compare revision/sequence
    update projection if newer
    persist presentation key + desired visual group
    update authoritative unread count if business rule says so
COMMIT

Outside transaction:
    render OS notification if eligible and novel
    if process crashes, reconcile desired UI on next launch
```

Không nên hiển thị banner **trước DB commit rồi mới phát hiện event duplicate**. Dù vậy, khi OS tự hiển thị remote notification ở background, app không kiểm soát hoàn toàn trình tự; vì thế cần server push policy và tránh app tự post lại.

### 12.4. Swift: lựa chọn update/no-op theo revision

```swift
import Foundation

struct NotificationRevision: Equatable {
    let account: String
    let resourceID: String
    let revision: Int
    let title: String
}

enum NotificationChange: Equatable {
    case ignoreWrongScope
    case ignoreStale
    case noStateChange
    case update(NotificationRevision)
}

func decideChange(
    incoming: NotificationRevision,
    current: NotificationRevision?
) -> NotificationChange {
    guard let current else { return .update(incoming) }
    guard incoming.account == current.account,
          incoming.resourceID == current.resourceID else {
        return .ignoreWrongScope
    }
    if incoming.revision < current.revision {
        return .ignoreStale
    }
    if incoming.revision == current.revision {
        return .noStateChange
    }
    return .update(incoming)
}
```

Ví dụ giống Kotlin về thứ tự version, không thay backend account authorization, event ID dedup hay local transaction. Trên iOS, sau khi projection đổi, presenter quyết định có **remove/update/repost pending/delivered** hay chỉ cập nhật UI nội bộ, tùy Focus/notification authorization và loại nội dung.

### 12.5. Mỗi lần vào màn chính không được repost toàn bộ

Một nguồn duplicate phổ biến:

```text
onResume():
    fetchUnreadNotifications()
    for (item in unread):
        showSystemNotification(item)

User mở app 5 lần -> 5 lượt alert cho cùng inbox.
```

Giải pháp:

- Đồng bộ inbox và trạng thái unread không đồng nghĩa alert.
- Alert chỉ cho **event mới đủ điều kiện** chưa được alert/presented theo policy.
- Persist `lastShownEventID` / `notificationPresentationRevision` và tính đến reset do logout/cài lại.
- Nếu app được cài lại, không cố phát mọi lịch sử chưa đọc như events mới; có một **initial sync cutoff** và user-facing policy.
- OS có thể dismiss hoặc block; **local presented flag không chứng minh user đã nhìn thấy**.

## 13. Chính sách tránh gây phiền: gộp, làm im lặng và giới hạn tần suất

### 13.1. Tầm quan trọng nghiệp vụ khác urgency của banner

Một event có thể rất quan trọng để đọc trong **inbox**, nhưng không nhất thiết phải lập tức rung/đánh thức thiết bị:

| Loại | Inbox | OS notification | Gợi ý làm phiền |
|---|---|---|---|
| Ảnh đã đồng bộ 10%, 40%, 70% | Có thể lưu trạng thái hiện hành | Update progress khi cần | **Không báo mỗi bước** |
| 12 phiếu đồng bộ thành công | Có record kết quả | Một summary hoặc trạng thái cuối | Ít làm phiền |
| Một phiếu cần duyệt trong ca làm | Có event/actionable | Có thể child + group summary | Theo preference/urgency |
| Tin nhắn mới từ điều phối viên | Lưu từng message | Thread summary/child | Chỉ alert theo chính sách chat |
| Cảnh báo an toàn cần hành động tức thì | Có audit/actionable | Alert phù hợp quyền/OS | Có thể ưu tiên hơn, nhưng tuân OS entitlement |
| Nhiệm vụ đã hoàn tất trong khi user đang xem màn đó | Update UI và inbox | Có thể suppress banner foreground | Tránh lặp nội dung đang nhìn |

**Không dùng high priority/critical/time-sensitive cho mọi event** để vượt Focus hoặc user preference. Trên iOS các mức interruption có ý nghĩa và chính sách riêng; Critical Alerts có yêu cầu đặc biệt. Android channel importance cũng không phải cách hợp lệ để ép user luôn phải thấy quảng cáo/notification không quan trọng.

### 13.2. Rate limiting theo mục đích, không chỉ “tối đa N mỗi giờ”

Ví dụ với đồng bộ, một chính sách:

```text
Per job:
    progress update to existing notification
    only when percentage changes >= 10 points
    or elapsed from last render >= 5 seconds
    final state always render once

Per account:
    one summary for completed batch
    suppress alert when user already viewing sync screen
```

Các số 10%/5 giây là **tham số minh họa**, cần điều chỉnh theo sản phẩm, tải SDK và thiết bị. Không áp dụng rate limiting thô để **làm mất các business events**; có thể giới hạn **âm báo/banner**, trong khi inbox vẫn ghi đủ event.

### 13.3. Batch window và grouping

Nếu server phát 12 events trong 500 ms, client/dispatcher có thể đợi một **cửa sổ gom** ngắn trước khi phát summary. Nhưng:

- Có deadline: đừng chờ vô hạn để đủ 10 phiếu.
- Không trì hoãn event khẩn cấp cùng batch thông thường.
- Khi app background/OS tự hiển thị push, client không thể luôn gom trước banner; nên **server aggregation policy** cho batch.
- Cửa sổ thời gian không thay thế idempotency; cùng event retry sau 5 phút vẫn phải dedup.
- Nếu 12 events thuộc 3 accounts trên thiết bị dùng chung, **không batch chung nội dung riêng tư**.

### 13.4. Quy tắc “alert một lần” có điều kiện

Một event cần biết **lần đầu hợp lệ** hay **chỉ là update/trùng**. Ví dụ:

```text
EV-801 first accepted for account A:
    mayAlert = true, if preference and OS allow

EV-801 retry:
    mayAlert = false, no new inbox item

EV-802 new revision for same form:
    mayAlert = policy(meaning/urgency/time)
    update same presentation identity

User dismissed EV-801:
    do not auto re-alert just because inbox refresh saw it.
```

Quan trọng: **user đã dismiss không đồng nghĩa user đã đọc**. Để ngăn repost vô tận, presentation state/dismiss policy nên được lưu riêng khỏi business unread. Không dùng `setOnlyAlertOnce` một mình để giải quyết duplicate khi event liên tiếp tạo IDs khác.

## 14. Vòng đời, offline và các cuộc đua cần kiểm soát

### 14.1. Sự kiện đến khi ứng dụng ở nền hoặc đã bị OS kết thúc

```text
App foreground:
    app may process push callback + update UI/inbox.

App background:
    OS/FCM/APNs may display notification payload.
    app code may not run before display.

App terminated / force-quit:
    background execution is restricted by platform/policy.
    OS delivery/presentation may differ.

App opens later:
    fetch canonical inbox, dedup events, update badge/projection.
```

Không dùng `WorkManager` hay `BGTaskScheduler` để hứa **mọi push đều được app xử lý đúng giây**; hai hệ điều hành giới hạn thực thi nền khác nhau. Nếu loại event bắt buộc có lịch sử chính xác, **backend/inbox** giữ nguồn sự thật, push chỉ là nhắc nhở có thể đến muộn/mất.

### 14.2. Một notification bị user tap sau khi resource đã thay đổi

Ví dụ banner “Phiếu F-19 cần duyệt” xuất hiện 08:00 nhưng 08:05 đồng nghiệp đã duyệt xong. User tap lúc 08:10:

1. Router xác định `accountKey` và `formId` từ metadata, **không tin nội dung body là state hiện hành**.
2. Nếu account hiện tại không có quyền, hiển thị login/không có quyền; không mở phiếu của người khác.
3. Fetch canonical resource hoặc dùng local cache **có nhãn offline/stale**.
4. Nếu phiếu đã duyệt, hiển thị “Phiếu đã được xử lý”, không tự gửi một lệnh approve từ notification cũ.
5. Cập nhật/cancel presentation và inbox theo semantics read/handled đã thỏa thuận.

**Deep link là yêu cầu điều hướng, không phải giấy phép hành động.** Không thực hiện xóa/duyệt chỉ vì người dùng tap một notification cũ mà không xác minh authorization và revision.

### 14.3. Logout A → login B trên cùng thiết bị

```mermaid
sequenceDiagram
    actor U as User
    participant AUTH as Session coordinator
    participant LOCAL as Local inbox/presentation DB
    participant OS as OS Notifications
    participant SERVER as Server push registry
    U->>AUTH: Logout A
    AUTH->>LOCAL: Fence A session, stop new A presentation
    AUTH->>SERVER: Unregister/unlink A installation routing
    AUTH->>OS: Cancel A known presentation IDs best effort
    AUTH->>LOCAL: Retain/purge A inbox by policy
    U->>AUTH: Login B
    AUTH->>SERVER: Register token/install for B
    SERVER-->>OS: A push already in flight may arrive late
    OS-->>AUTH: User taps stale A notification
    AUTH->>AUTH: Reject A resource routing under B session
```

**Không thể bảo đảm rút lại mọi push của A đã được APNs/FCM gửi trước logout.** Vì vậy cần phòng thủ cả ở server routing, OS presentation cleanup khi được phép và app deep-link authorization. Nhận notification mới khi B đang active cũng không tự cho phép hiển thị dữ liệu A nếu app còn có cơ hội xử lý trước presentation; với OS auto-display push, giảm dữ liệu nhạy cảm trong payload và đặt TTL/policy phù hợp.

### 14.4. Hai thiết bị cùng một tài khoản

Một event `EV-801` có thể được gửi cho installation I1 và I2 của A. Cả hai nhận là hợp lệ nếu product policy muốn báo trên mỗi thiết bị. Khi I1 đọc:

- Backend cập nhật `readAt` của inbox entry A.
- I2 fetch canonical unread state, badge có thể giảm khi đồng bộ.
- Không giả có “push cancel across devices” tự động cho notifications đã delivered.
- Có thể gửi **state update/collapse** để I2 điều chỉnh summary khi được giao, nhưng user I2 vẫn có thể thấy notification cũ tạm thời.

**Một logical event** không đồng nghĩa **một notification trên toàn bộ thiết bị**. Idempotency thường có scope từng event/account và per-install delivery/presentation.

### 14.5. Offline và inbox replay

Khi offline, app có thể hiển thị một local event về “Đã lưu trên thiết bị — Chờ đồng bộ”. Sau khi mạng về, server gửi “Đã đồng bộ”. Đây **không nhất thiết là duplicate**: đó là hai **business states** khác nhau. Nên:

- Dùng cùng presentation key `sync:job-42` để update từ Pending sang Synced nếu OS hỗ trợ.
- Lưu hai transitions/audit events khi nghiệp vụ cần, không dùng duy nhất job ID làm event dedup.
- Không đánh dấu Synced vì upload đạt 100% bytes; đợi ACK/DB commit.
- Nếu server phát lại `Synced` do retry, dedup theo event ID và revision.
- Nếu user logout trước ACK, không hiện thông báo account A trên B theo policy.

### 14.6. Sự kiện đến sai thứ tự: không rollback UI

```text
Current projection:
    account=A, form=F-19, rev9, status=NEEDS_REVIEW

Incoming push:
    account=A, form=F-19, rev8, status=APPROVED

Decision:
    event is old; may keep for audit if not already stored
    do not post/update to APPROVED
    no re-alert old state
```

Với push không có revision/sequence đáng tin, client nên **fetch canonical state** thay vì so timestamp từ thiết bị. Không dùng `occurredAtUTC` của client như một thứ tự tuyệt đối giữa các nguồn có clock skew.

### 14.7. Process death giữa DB commit và post notification

```text
T0: local DB commits event EV-801 + desired projection.
T1: process dies before NotificationManager.notify / UN add.
T2: app restarts later.

Correct:
    pending presentation may be reconciled according to
    freshness and alert policy.
    do not blindly re-alert all historical events.
```

Không có **transaction atomic** chung giữa SQLite/Room/Core Data và notification subsystem. Cần desired-state projection, idempotent mapping và reconciliation theo UX policy. Nếu user đã dismiss một item, không nên sinh lại alert trùng chỉ vì DB vẫn unread, trừ khi có quy tắc reminder riêng và được người dùng hiểu.

## 15. Bảo mật và riêng tư khi nhóm hoặc cập nhật thông báo

### 15.1. Thông báo xuất hiện trên màn khóa

Một notification có thể được nhìn thấy trước khi user unlock. Tránh đưa:

- Tên khách hàng, địa chỉ giao hàng, số điện thoại, ảnh bằng chứng nhạy cảm.
- Access token, bearer credentials, internal debugging paths.
- Nội dung chat chi tiết nếu user muốn preview kín.
- Dữ liệu account A còn trong notification summary khi account B đăng nhập trên thiết bị dùng chung.

Chính sách có thể dùng title chung **“Có cập nhật về phiếu kiểm kê”** và yêu cầu mở app sau khi xác thực để xem nội dung chi tiết. OS có tùy chọn ẩn preview riêng, nhưng **privacy by default của payload** vẫn cần được thiết kế.

### 15.2. Event payload là dữ liệu không đáng tin nếu chưa xác minh

Đừng dùng custom push payload để bỏ qua authorization. Một payload có `resourceID=F-19` và `status=APPROVED` chưa đủ để tự động cập nhật DB nghiệp vụ hoặc thực hiện hành động nhạy cảm. Có thể:

1. Kiểm schema/type, account/session scope và revision.
2. Dedupe event ID trong inbox projection.
3. Fetch authoritative state khi có thể.
4. Với offline, lưu snapshot có nhãn, không khẳng định server đã xác thực nếu chưa có bằng chứng.
5. User tap → kiểm quyền một lần nữa trước khi mở/duyệt/xóa.

Nếu có push token rotation hoặc device reassignment, backend phải ngừng gửi nội dung tài khoản cũ tới token cũ. Một push đã in flight vẫn có thể đến, nên **không gửi PII trong payload** là lớp phòng vệ quan trọng.

### 15.3. Không gắn read receipt với delivery telemetry

Phân biệt:

```text
provider_accepted_at
device_callback_at?
system_presented_at? (có thể không biết)
notification_tapped_at?
inbox_read_at?
business_handled_at?
```

Không có API đáng tin đa nền tảng cho mọi bước; trường không xác minh được nên **để unknown**, không tự điền `now` để trông đủ. Nếu hệ thống dùng các timestamps để đánh giá trách nhiệm nhân viên, cần quy trình nghiệp vụ rõ và không giả notification đã hiển thị là người dùng đã đọc.

### 15.4. Dọn dữ liệu khi đăng xuất

Một account A có thể có 3 child notifications + 1 summary, badge count và local inbox:

- Hủy đúng **4 presentation IDs** của A theo mapping nếu cần, không hủy notification của B/public.
- Cập nhật badge theo chính sách active account; không giữ số unread A trên icon nếu B không được phép biết.
- Purge/retain inbox A theo retention/encryption/account isolation policy.
- Server unlink/reassign installation token routing và không tin callback đăng ký cũ sau logout.
- Nếu push của A đến muộn, app deep-link router từ chối thao tác tài khoản A dưới session B.
- Không tự xem `cancelAll` hoặc `removeAllDeliveredNotifications` là biện pháp xóa dữ liệu khỏi server.

## 16. Ma trận kiểm thử nhóm, cập nhật và chống trùng thông báo

Một test chỉ xác nhận `notify()` hoặc `UNUserNotificationCenter.add()` không báo lỗi sẽ không phát hiện **banner bị nhân đôi**, **tin nhắn bị collapse mất**, **badge đếm sai**, **callback cũ ghi đè revision mới** hoặc **thông báo A xuất hiện dưới account B**. Cần test domain event/inbox, presentation, OS permission/settings và server routing riêng.

### 16.1. Khóa định danh và sự kiện nghiệp vụ

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-001 | Backend tạo EV-801 cho một transition | Một logical inbox event cho A+EV-801 |
| NOTIF-002 | EV-801 được gửi lại 3 lần | Không tạo 3 inbox rows/3 alerts |
| NOTIF-003 | Hai events khác nhau cùng resource F-19 | Không dedup nhầm vì resourceID giống |
| NOTIF-004 | EV rev9 tới trước EV rev8 | UI không rollback từ rev9 về rev8 |
| NOTIF-005 | Hai messages M1/M2 cùng conversation | Inbox giữ cả hai, thread có thể nhóm |
| NOTIF-006 | Token push rotate giữa retries | Event ID không đổi theo token |
| NOTIF-007 | Một event tới hai installations của A | Mỗi thiết bị có thể trình bày theo policy |
| NOTIF-008 | Provider trả hai message IDs cho cùng EV-801 | Không coi là hai business events |
| NOTIF-009 | Event ID trùng nhưng payload hash khác | Phát hiện inconsistency, không âm thầm overwrite |
| NOTIF-010 | Cùng revision nhưng hai event types hợp lệ | Domain tie-breaker/sequence chứ không bỏ tùy tiện |

### 16.2. Android channel, channel group và quyền

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-011 | Android API 26+, post trước tạo channel | Test phát hiện cấu hình sai |
| NOTIF-012 | App restart, tạo lại channel | Không reset importance do user đã chọn |
| NOTIF-013 | ChannelGroup chứa approvals/sync | Settings nhóm channel, không tự nhóm shade items |
| NOTIF-014 | `setGroup` 3 children | Visual grouping theo OS; inbox giữ 3 events |
| NOTIF-015 | Android 13+ chưa cấp POST_NOTIFICATIONS | Không spam prompt hoặc báo chắc đã hiển thị |
| NOTIF-016 | User từ chối runtime permission | Inbox vẫn lưu sự kiện nếu được quyền truy cập |
| NOTIF-017 | App notifications enabled, channel sync blocked | Không tự ép bật channel |
| NOTIF-018 | User chuyển importance/alert channel | App tôn trọng cài đặt, không tái tạo channel để né |
| NOTIF-019 | API dưới 26 | Code không gọi API channel không hỗ trợ |
| NOTIF-020 | Android bị Focus/DND/policy suppress | Provider accepted không bị coi là displayed |

### 16.3. Android notification identity, group summary và PendingIntent

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-021 | F-19 và F-22 dùng cùng integer ID nhưng khác tag | Hai presentations không đè nhau |
| NOTIF-022 | F-19 gọi notify hai lần cùng tag/id | Update item, không tạo hai distinct slots |
| NOTIF-023 | Summary đếm từ inbox actionable=3 | Hiển thị số 3 theo policy, không theo callback count |
| NOTIF-024 | Một child dismiss nhưng chưa handled | Không tự giảm business actionable count |
| NOTIF-025 | Form F-19 đã handled | Cancel child đúng tag/id, update summary |
| NOTIF-026 | App `cancelAll()` để bỏ một child | Test bắt xóa sai các notifications khác |
| NOTIF-027 | PendingIntent nhiều form cùng extras, cùng requestCode | Test phát hiện tất cả mở nhầm form cuối |
| NOTIF-028 | Stable requestCode/data URI theo form | Tap mở đúng resource, vẫn kiểm auth |
| NOTIF-029 | PendingIntent mutable không cần thiết | Test/security review yêu cầu immutable |
| NOTIF-030 | User B tap notification A còn sót | Router không cấp quyền truy cập A |

### 16.4. Android progress updates và alert spam

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-031 | Job S-1 progress 10%,20%,70% | Cùng tag/id, không tạo ba items |
| NOTIF-032 | Progress tăng mỗi 100 ms | Throttle/coalesce theo policy, không spam UI |
| NOTIF-033 | Bytes uploaded 100% nhưng chưa server ACK | Chưa báo đã đồng bộ thành công |
| NOTIF-034 | Server ACK xác thực tới | Update final state, bỏ progress bar |
| NOTIF-035 | HTTP 503 khi progress 90% | Hiển thị retry/needs attention, không 100% giả |
| NOTIF-036 | `setOnlyAlertOnce(true)` rồi đổi notification ID | Test bắt duplicate alert do identity đổi |
| NOTIF-037 | 12 tasks hoàn tất trong một batch | Summary phù hợp, tránh 12 âm báo dồn dập |
| NOTIF-038 | User đang xem màn Sync | Foreground policy không bật banner lặp |
| NOTIF-039 | FCM auto-display + app manual notify EV-801 | Test phát hiện hai presenters cùng post |
| NOTIF-040 | Progress update sau logout | Không hiển thị private A progress dưới B |

### 16.5. iOS request ID, thread và category

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-041 | 3 request IDs cùng `threadIdentifier` | OS có thể nhóm, inbox giữ đủ 3 |
| NOTIF-042 | Hai pending requests cùng identifier | Kiểm semantics replacement pending, không nhân đôi |
| NOTIF-043 | Delivered notification có cùng identifier được re-add | Không giả silent atomic update; kiểm UX |
| NOTIF-044 | Remove pending theo identifier | Không tự xóa delivered/inbox |
| NOTIF-045 | Remove delivered theo identifier | Không tự đánh dấu read/handled |
| NOTIF-046 | Category `INVENTORY_APPROVAL` có OPEN_FORM | Action router kiểm quyền thực |
| NOTIF-047 | `summaryArgumentCount` bằng unreadCount | Không giả OS bắt buộc hiển thị nguyên văn |
| NOTIF-048 | User denial/provisional authorization | App không giả banner/sound luôn xuất hiện |
| NOTIF-049 | Foreground delegate returns [] | UI/inbox vẫn cập nhật; không alert |
| NOTIF-050 | iOS Focus/Scheduled Summary | Delivery/presentation không suy thành read |

### 16.6. APNs/FCM collapse, TTL và push routing

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-051 | Hai pending state updates cùng APNs collapse ID | Không dựa vào việc cả hai đều đến; latest state từ backend |
| NOTIF-052 | APNs collapse ID dùng cho ba distinct messages | Test phát hiện nguy cơ làm mất message |
| NOTIF-053 | `thread-id` giống nhưng collapse ID khác | Visual group không tự loại business events |
| NOTIF-054 | FCM collapsible states đang chờ giao | Client biết chỉ state cuối có thể được giao |
| NOTIF-055 | FCM notification auto-display background | App không tạo local duplicate |
| NOTIF-056 | FCM data callback không chạy khi bị OS hạn chế | Inbox refresh vẫn phục hồi dữ liệu |
| NOTIF-057 | Push TTL hết hạn trước delivery | Không giả backend resource biến mất |
| NOTIF-058 | Push cũ của form rev7 đến sau rev8 | Không post banner stale khi app xử lý được |
| NOTIF-059 | Installation token thuộc A sau logout bị unlink | Server không tiếp tục routing A có chủ đích |
| NOTIF-060 | Push A đã in flight trước logout | Deep link/privacy policy vẫn bảo vệ B |

### 16.7. Server event outbox và idempotency

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-061 | Business commit và event outbox cùng transaction | Không có event giả hoặc mất row sau rollback |
| NOTIF-062 | Provider ACK timeout, server retry same event | eventID không đổi, send ledger ghi attempt mới |
| NOTIF-063 | Backend tạo hai event IDs cho một transition retry | Test phát hiện duplicate domain event |
| NOTIF-064 | `(account,eventID,installationID)` unique | Một logical delivery row, có thể nhiều attempts |
| NOTIF-065 | Provider accepted message | Không đánh dấu inbox read |
| NOTIF-066 | FCM returns message ID | Không coi là user đã thấy |
| NOTIF-067 | Same operation ID với payload mới | Reject mismatch/needs investigation |
| NOTIF-068 | Account B dùng A installation token sai | Backend authorization/routing cô lập |
| NOTIF-069 | User A có hai installations | Không xóa second-device delivery vì global dedup quá rộng |
| NOTIF-070 | Token revoked/invalid | Cleanup routing, không xóa business inbox |

### 16.8. Client DB, offline, version và lifecycle

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-071 | Push callback và API inbox cùng EV-801 | Unique insert, một event |
| NOTIF-072 | Client process kill sau DB commit trước notify | Reconcile desired state, không spam lịch sử |
| NOTIF-073 | App mở lại 5 lần, inbox chưa đọc | Không alert lại 5 lần cùng item |
| NOTIF-074 | EV rev9 đến rồi EV rev8 đến | UI giữ rev9 |
| NOTIF-075 | User dismiss OS banner | Inbox vẫn unread trừ khi policy khác |
| NOTIF-076 | User tap stale banner sau resource handled | Fetch canonical state; không action sai |
| NOTIF-077 | Đồng bộ local pending → server synced | Update một presentation/job, event transitions tách biệt |
| NOTIF-078 | Offline 3 ngày rồi login | Không phát hàng trăm banners cũ |
| NOTIF-079 | Badge từ 5 unread, push retry ba lần | Vẫn là 5, không 8 |
| NOTIF-080 | App reinstall làm mất client presentation mapping | Reconcile theo server state, không giả reset read |

### 16.9. Account privacy, actions và accessibility

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-081 | Logout A có 3 children + summary | Hủy đúng A, không hủy B/public |
| NOTIF-082 | Login B khi A có delayed push | Không lộ nội dung private A |
| NOTIF-083 | Lock-screen preview đang bật | Payload tối thiểu, không chứa token/PII |
| NOTIF-084 | Notification action “Duyệt” bị bấm sau khi quyền đổi | Backend/auth/revision checks từ chối nếu không hợp lệ |
| NOTIF-085 | User thu hồi quyền notifications | Inbox vẫn truy cập trong app |
| NOTIF-086 | TalkBack đọc group summary | Có title/count hữu ích, không chỉ màu |
| NOTIF-087 | VoiceOver đọc thread summary | Label/thời điểm rõ, không lặp spam |
| NOTIF-088 | Font rất lớn | Notification body rút gọn nhưng không mất CTA quan trọng |
| NOTIF-089 | Deep link metadata có account_key khác session | Không mở resource trái quyền |
| NOTIF-090 | Analytics logs push event | Không log raw token/khách hàng/body nhạy cảm |

### 16.10. Stress, độ trễ và UX

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| NOTIF-091 | 100 tiến độ callbacks trong 10 giây | Không tạo 100 banners/DB rows |
| NOTIF-092 | 20 events burst cùng nhóm | Batch/summary phù hợp, không bỏ business events |
| NOTIF-093 | Summary count giảm từ 5 xuống 0 | Cancel summary và cập nhật badge/inbox theo policy |
| NOTIF-094 | 50 messages distinct trong một thread | Inbox đủ 50, group UI có thể cô đọng |
| NOTIF-095 | FCM/data messages tới không theo thứ tự | Presentation không rollback revision |
| NOTIF-096 | User tắt sound channel nhưng còn permission | Không cố phát âm khác để né settings |
| NOTIF-097 | iOS remove/add delivered sau state update | Kiểm lại khả năng alert mới, không hứa atomic |
| NOTIF-098 | Nhiều account dùng chung thiết bị | Group/summary/IDs/account routing không trộn |
| NOTIF-099 | Notification opened sau TTL hết | Resource fetch kiểm trạng thái, không thực hiện hành động stale |
| NOTIF-100 | App background/relaunch/mạng yếu | Inbox state và notification projection có thể phục hồi |

## 17. Mã kiểm thử: dedup và update không cần phụ thuộc OS

### 17.1. Kotlin unit tests cho reducer trạng thái

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationProjectionTests {
    private val current = ProjectionSnapshot(
        accountKey = "A",
        resourceId = "F-19",
        latestRevision = 9,
        latestState = "NEEDS_REVIEW"
    )

    @Test
    fun oldRevisionNeverOverridesNewProjection() {
        val old = NotificationEvent(
            accountKey = "A",
            eventId = "EV-801",
            resourceId = "F-19",
            resourceRevision = 8,
            state = "APPROVED"
        )
        assertEquals(
            ProjectionDecision.StaleRevision,
            decideProjection(old, current)
        )
    }

    @Test
    fun newRevisionCanUpdateCurrentPresentation() {
        val newer = NotificationEvent(
            accountKey = "A",
            eventId = "EV-803",
            resourceId = "F-19",
            resourceRevision = 10,
            state = "APPROVED"
        )
        assertEquals(
            ProjectionDecision.Apply(10, "APPROVED"),
            decideProjection(newer, current)
        )
    }

    @Test
    fun wrongAccountIsRejected() {
        val incoming = NotificationEvent(
            accountKey = "B",
            eventId = "EV-801",
            resourceId = "F-19",
            resourceRevision = 10,
            state = "APPROVED"
        )
        assertEquals(
            ProjectionDecision.WrongAccount,
            decideProjection(incoming, current)
        )
    }
}
```

Các tests này chạy trên phần **pure Kotlin**; chúng không chứng minh FCM callback, NotificationManager hoặc Android 13 permission hoạt động. Trong production, event dedup còn phải được kiểm tại **DB unique constraint**, vì hai callbacks có thể đua nhau đọc `eventID chưa tồn tại` rồi cùng post. Không dùng `ConcurrentHashMap` chỉ sống trong RAM làm bảo đảm sau process death.

### 17.2. Swift XCTest cho projection

```swift
import Foundation
import XCTest

final class NotificationReducerTests: XCTestCase {
    private let current = NotificationRevision(
        account: "A",
        resourceID: "F-19",
        revision: 9,
        title: "Cần kiểm tra lại"
    )

    func testOutdatedPushIsIgnored() {
        let old = NotificationRevision(
            account: "A",
            resourceID: "F-19",
            revision: 8,
            title: "Đã duyệt"
        )
        XCTAssertEqual(
            decideChange(incoming: old, current: current),
            .ignoreStale
        )
    }

    func testNewVersionUpdatesProjection() {
        let next = NotificationRevision(
            account: "A",
            resourceID: "F-19",
            revision: 10,
            title: "Đã xử lý"
        )
        XCTAssertEqual(
            decideChange(incoming: next, current: current),
            .update(next)
        )
    }

    func testWrongAccountCannotReusePresentation() {
        let fromB = NotificationRevision(
            account: "B",
            resourceID: "F-19",
            revision: 11,
            title: "Nội dung B"
        )
        XCTAssertEqual(
            decideChange(incoming: fromB, current: current),
            .ignoreWrongScope
        )
    }
}
```

Giống ví dụ Kotlin, Swift pure tests chỉ xác nhận **thuật toán phiên bản**, không bảo đảm các notification do hệ thống hiển thị là một. Cần thêm unit tests cho event ID uniqueness, app account scope, notification permission policy và UX presentation mapping.

### 17.3. Integration test chống trùng từ hai nguồn

```text
Arrange:
    Active account=A.
    Server inbox EV-801/F-19/rev8.
    Android/iOS presenter owns key approval:A:F-19.
    DB uniqueness on (account,eventID).

Act concurrently:
    Push callback delivers EV-801.
    Inbox refresh fetches EV-801.

Assert:
    One logical inbox row EV-801.
    One current desired presentation identity.
    At most one eligible alert decision within app-controlled flow.
    No duplicate badge increment.

Then:
    EV-802/F-19/rev9 arrives.
    EV-801 retry arrives after.

Assert:
    Projection remains rev9.
    EV-801 retry never re-alerts rev8.
```

Nếu OS tự động hiển thị notification payload trước khi app callback được chạy, test **phải có nhánh riêng** đánh giá dual-presenter risk; không tuyên bố app-controlled integration test đã bảo đảm điều kiện at-most-one OS banner trong mọi trạng thái.

### 17.4. Integration test group summary và user dismiss

```text
Arrange:
    A has 3 actionable inbox entries:
        F-19, F-22, F-31
    App renders 3 children and one summary.

Act:
    User dismisses one Android child F-19.

Assert:
    Business actionableCount is still 3
    unless product explicit read/dismiss contract changes it.
    UI does not instantly re-alert F-19 on next refresh.

Then:
    F-22 is actually handled on backend.

Assert:
    Business actionableCount=2.
    Summary updates according to policy.
    F-22 child canceled/updated appropriately.
```

### 17.5. Device/OS tests không thể thay bằng reducer

- Android 8+, Android 13+ permission/channels, nhiều phiên bản OEM, shade grouping và group alert behavior.
- Android PendingIntent identity khi hai form khác IDs nhưng extras giống action, kiểm deep link và account authorization.
- Android foreground/background FCM notification/data behavior, trường hợp app vừa fetch inbox vừa nhận push.
- iOS permission/provisional/Focus/Scheduled Summary, delivered-vs-pending behavior và `threadIdentifier`.
- iOS remove/add delivered cùng identifier có thể re-alert; cần kiểm thiết bị với chính policy UX.
- APNs/FCM collapse/TTL khi thiết bị offline, đo outcomes thực nhưng không áp đặt bảo đảm về thứ tự hoặc số message được giao.
- Logout/login nhiều account và token rotation; test thông báo đã in-flight trước sign-out.
- Accessibility: VoiceOver/TalkBack, font lớn, Focus mode và màn khóa chỉ lộ nội dung cho phép.

## 18. Bài thực hành: trung tâm thông báo cho nhân viên kho

### 18.1. Bối cảnh và quy tắc chung

Ứng dụng **Kiểm Kê Nhanh** hỗ trợ Android và iOS. Người dùng A nhận notifications khi có phiếu cần xử lý, ảnh đồng bộ xong, hoặc điều phối viên gửi tin nhắn. Nền tảng hỗ trợ offline local inbox, backend event outbox, FCM/APNs và deep links. Trong bài thực hành, thiết kế phải tuân theo các quy tắc:

1. **Logical business event** nhận diện bằng `(accountKey,eventID)`. Retry cùng eventID/payload không tạo inbox item mới.
2. **Projection hiển thị** của một form-state nhận diện bằng `(accountKey,formID,kind)`, cập nhật theo revision mới hơn. Các chat messages vẫn có message IDs độc lập.
3. Android dùng cặp `(tag,id)` ổn định; nhóm visual dùng `setGroup` và summary riêng. Channel và channel group thuộc OS Settings, **không phải** business dedup.
4. iOS dùng `UNNotificationRequest.identifier` để quản lý local requests và `threadIdentifier` để nhóm; OS quyết định giao diện và không hứa cập nhật delivered notification im lặng.
5. Provider collapse chỉ được dùng với **pending state updates có thể thay thế**, không dùng để xóa lịch sử chat quan trọng. APNs/FCM không đảm bảo người dùng đã xem push.
6. **In-app inbox là nguồn dữ liệu lâu dài**; notification drawer chỉ là một ảnh chiếu. Server giữ event ID/revision và account ownership.
7. Khi logout A, app không được đưa dữ liệu private A vào giao diện hoặc resource của B. Đường mở notification kiểm current session/authorization.
8. Mọi số liệu trong từng nhánh là **dữ kiện độc lập**. Không cộng kết quả giữa nhánh A, B, C, D, E hoặc F.

### 18.2. Nhánh A — Bảy lần nhận push, ba sự kiện thực, hai form

Một thiết bị của account A nhận **7 callbacks**, tương ứng với ba business events:

| Business event | Tài nguyên và trạng thái | Số callback cùng eventID |
|---|---|---:|
| EV-801 | F-19 rev8 `APPROVED` | 3 |
| EV-802 | F-22 rev4 `NEEDS_REVIEW` | 2 |
| EV-803 | F-19 rev9 `APPROVAL_REVOKED` (cần xem lại) | 2 |

Backend xác nhận ba events hợp lệ nhưng các lần lặp là **retries có cùng event ID/payload**. Theo chính sách ví dụ, chỉ **F-19 rev9 và F-22 rev4** còn actionable tại thời điểm kết thúc. Client render **một child cho mỗi form actionable** và **một group summary** cho account A.

Trong một lượt test đến sai thứ tự, EV-803 được nhận trước EV-801, và EV-801 đến sau.

Câu hỏi:

1. Có bao nhiêu **logical events** được lưu vào inbox? Có bao nhiêu **transport callbacks bị dedup**?
2. Có bao nhiêu **resource projections hiện hành**? Trạng thái F-19 cuối cùng là gì?
3. Với policy một child cho mỗi form actionable + một summary, có tối đa bao nhiêu **mục presentation** do app tạo?
4. Summary nên nói bao nhiêu phiếu cần xem và vì sao không phải 7?
5. Client phải làm gì khi EV-801 rev8 đến sau EV-803 rev9?
6. Nếu A chỉ được cấp runtime permission nhưng Android channel bị tắt, số inbox events có đổi không?

### 18.3. Nhánh B — 14 jobs, mỗi job cập nhật 6 lần

Một Android tablet có **14 job đồng bộ**. Trong giai đoạn đang chạy, mỗi job tạo đúng **6 progress callbacks**; giả định không có callback trùng nào trong các dữ kiện này. Policy UI:

- App tạo **một child notification cố định cho mỗi job** khi job active.
- App tạo **một summary cố định** cho cả nhóm đồng bộ.
- Các callbacks của cùng job update bằng **cùng cặp `tag,id`**.
- Đến mốc quan sát cuối, **11 jobs đã có ACK từ server**, còn **3 jobs chưa hoàn tất**.
- Sau khi ACK, app **hủy child của job đã hoàn tất**, giữ child cho ba jobs chưa xong và cập nhật một summary của batch.

Câu hỏi:

1. Có bao nhiêu progress callbacks tổng cộng?
2. Nếu naive code tạo một notification ID mới cho mỗi callback, nó có thể tạo bao nhiêu **progress items** riêng trước khi cleanup?
3. Với stable identity, có tối đa bao nhiêu **child slots** cho 14 jobs trong thời gian toàn bộ jobs active?
4. Tính cả group summary, số presentation slots tối đa khi cả 14 jobs active là bao nhiêu?
5. Ở cuối bài, sau khi hủy 11 children đã ACK, còn bao nhiêu OS notification slots theo policy?
6. Summary nên nói số hoàn tất/chưa xong là bao nhiêu? Một job báo upload bytes 100% nhưng **chưa có server ACK** được cộng vào “đã hoàn tất” không?
7. Vì sao một progress callback không nhất thiết là một business event mới cần tạo inbox row?

### 18.4. Nhánh C — 24 business events và 33 lần gửi

Backend có **24 logical events khác nhau** cho account A. Chúng liên quan đúng **20 resources**:

- **4 resources** mỗi resource phát **hai revisions khác nhau** (8 events).
- **16 resources** mỗi resource phát **một revision** (16 events).
- Tổng: **24 events**, mỗi resource có một projection hiện hành dựa trên revision cao nhất.

Khi gửi đến **một installation I1** của A:

- **9 event IDs** được transport thử gửi **hai lần** mỗi event vì trạng thái provider ACK chưa chắc chắn.
- **15 event IDs** còn lại được gửi **một lần** mỗi event.
- Giả định backend giữ một logical delivery row cho `(accountKey,eventID,installationID)`.

Câu hỏi:

1. Có bao nhiêu transport attempts tới I1?
2. Backend cần bao nhiêu **logical delivery records** cho I1?
3. Inbox account A cần bao nhiêu **business event rows**?
4. Nếu mỗi resource chỉ có một presentation key trạng thái hiện hành, tối đa bao nhiêu **current projection slots**?
5. Có bao nhiêu attempts vượt quá số logical events?
6. Nếu client dùng provider message ID thay event ID làm khóa, chuyện gì xảy ra?
7. Nếu một resource có rev9 rồi rev8 được giao muộn, revision nào được hiển thị?

### 18.5. Nhánh D — iOS pending request IDs và một visual thread

Trong một lượt test độc lập, iOS app tạo **sáu local notification requests** bằng `UNUserNotificationCenter.add`, trong đó:

- **Năm distinct request identifiers**: `approval:A:F-19`, `approval:A:F-22`, `approval:A:F-31`, `approval:A:F-40` và `approval:A:F-55`.
- Request của **F-19 được submit hai lần với cùng identifier** khi còn pending; giả định chưa request nào được giao trước bước kiểm tra pending.
- Cả năm identifiers dùng cùng `threadIdentifier = inventory-approvals-A`.
- Ngoài các pending requests đó, còn **hai delivered notifications D1 và D2** khác identifiers, đã được OS ghi nhận.

Câu hỏi:

1. Sau sáu lần `add` có năm distinct identifiers, tối đa còn bao nhiêu **distinct pending request IDs** theo replacement semantics của pending local requests?
2. Có bao nhiêu visual thread keys trong năm pending items? OS có buộc hiển thị đúng năm expanded cards không?
3. App gọi `removePendingNotificationRequests(withIdentifiers: ["approval:A:F-19"])`: còn bao nhiêu distinct pending IDs?
4. Thao tác đó có tự xóa hai delivered notifications D1/D2 không?
5. App tiếp tục `removeDeliveredNotifications(withIdentifiers: ["D1"])`: còn bao nhiêu delivered IDs trong dữ kiện ban đầu?
6. Các thao tác remove trên có xóa business inbox rows không?
7. Nếu F-19 đã delivered trước khi app add lại cùng ID, có được hứa đây là một update im lặng, atomic không?

### 18.6. Nhánh E — Bốn trạng thái có thể collapse, ba tin nhắn không thể mất

Server tạo **bảy business transitions**:

| Loại | Dữ liệu | Số logical transitions |
|---|---|---:|
| Trạng thái một job S-42 | 10%, 30%, 60%, 100% | 4 |
| Tin nhắn riêng biệt trong C-7 | M1, M2, M3 | 3 |

Server lưu đủ bảy transitions trong audit/event store theo giả định của nhánh. Mục tiêu push transport:

- Bốn state updates của S-42 **có thể thay thế** khi *chưa giao*, dùng một collapse ID chung.
- Ba tin nhắn M1/M2/M3 là nội dung **khác nhau cần giữ đủ**; không dùng một collapse ID để làm mất tin nhắn đang chờ.
- Giả định riêng cho câu hỏi tính số: **tất cả bảy messages còn đang chờ tại provider trước khi áp dụng coalescing**, và provider thực hiện replacement state update như hợp đồng cho phép; không có message nào đã hiển thị.

Câu hỏi:

1. Trong backend audit/inbox theo dữ kiện, có bao nhiêu business transitions?
2. Trong kịch bản provider replacement giả định, còn tối đa bao nhiêu **pending logical pushes** quan trọng sau collapse?
3. Vì sao không thể kết luận hệ thống thực tế sẽ giao đúng số đó trong mọi thời điểm/OS?
4. Tin nhắn M1/M2/M3 có thể dùng cùng `threadIdentifier` không? Có nên vì vậy dùng chung collapse ID không?
5. Một push S-42 30% đến sau khi client đã biết 100% phải xử lý ra sao?
6. Nếu progress 100% nghĩa bytes đã tải hết nhưng backend chưa ACK, UI có được ghi “đồng bộ thành công” không?

### 18.7. Nhánh F — Logout account A, giữ notifications của B và public

Một thiết bị Android có:

| Presentation hiện hữu | Số lượng |
|---|---:|
| A: children của các phiếu | 3 |
| A: approvals summary | 1 |
| B: children của các phiếu | 2 |
| B: approvals summary | 1 |
| Public notice không thuộc account riêng | 1 |

Ứng dụng có persisted mapping đầy đủ cho mỗi cặp `(tag,id)`. A logout và B login; một push private A đã được gửi từ server **trước logout**, nhưng có thể đến sau login B. Backend có cơ chế unlink token/installation routing và chính sách không đưa PII vào push payload.

Câu hỏi:

1. Có bao nhiêu presentation slots hiện hữu trước logout?
2. Cần **target cancel** bao nhiêu slots của A?
3. Theo policy giữ B/public, còn bao nhiêu slots **không là mục tiêu hủy**?
4. Có nên gọi `NotificationManager.cancelAll()` để logout A không?
5. Nếu delayed push A vẫn được OS hiển thị, app còn cần bảo vệ gì khi user B tap?
6. Badge/icon summary phải đọc unread của account nào nếu policy chỉ hiển thị active account?
7. Nếu user B có đủ OS notification permission, có được suy B có quyền xem phiếu A không?

### 18.8. Sản phẩm nhóm cần nộp

Người học xây một thiết kế và bộ test ngắn, gồm:

1. **Sơ đồ nhận business event → inbox unique insert → projection update → OS presentation**.
2. Mapping hai khóa riêng: **event ID** và **presentation key**, cùng revision/sequence chống rollback.
3. Android `NotificationChannel`, `NotificationChannelGroup`, `setGroup`/summary và stable `(tag,id)`.
4. iOS `UNNotificationRequest.identifier`, `threadIdentifier`, pending/delivered lifecycle.
5. Hợp đồng APNs/FCM **collapse/TTL khác business dedup** và trường hợp chat không thể mất event.
6. Chính sách tránh alert spam, in-app inbox, badge chính xác và dữ liệu màn khóa.
7. Quy trình logout A/login B, token routing, cleanup notifications và kiểm quyền deep link.
8. Lời giải có phép tính cho nhánh A–F, giải thích vì sao tổng callbacks không phải tổng events.
9. **Ba unit tests, ba integration tests, tám device/OS tests**, bao gồm sự kiện đến sai thứ tự, Android PendingIntent identity, iOS delivered-vs-pending và FCM/OS auto-display.

## 19. Đáp án và hướng tự đối chiếu bài thực hành

### 19.1. Nhánh A — 7 callbacks không phải 7 events

```text
EV-801 callbacks = 3
EV-802 callbacks = 2
EV-803 callbacks = 2
Total callbacks  = 3 + 2 + 2 = 7

Distinct business event IDs = 3
Duplicate callback occurrences = 7 - 3 = 4

Distinct form resources:
    F-19 latest revision = 9 (APPROVAL_REVOKED)
    F-22 latest revision = 4 (NEEDS_REVIEW)
    => 2 current form projections.

Presentations by requested UI policy:
    child F-19 = 1
    child F-22 = 1
    summary = 1
    total = 3 visual slots.

Actionable count = 2 forms, not 7 callbacks.
```

Khi EV-803 rev9 được nhận trước EV-801 rev8, reducer phải **giữ rev9**. EV-801 vẫn có thể là một audit event nếu trước đó chưa được lưu, nhưng không được rollback presentation hoặc alert lại trạng thái đã bị thu hồi. Nếu Android channel bị user tắt, **logical inbox vẫn có 3 events**; quyền/channels chỉ ảnh hưởng OS presentation.

**Điểm tự kiểm:** Event ID dùng để dedup `EV-801` lặp ba lần; presentation key `form:F-19:approval` có thể được update từ rev8 sang rev9. Chúng **không phải cùng một khóa**.

### 19.2. Nhánh B — 84 progress callbacks, không có 84 presentation slots

```text
Active jobs = 14
Progress callbacks/job = 6
Total progress callbacks = 14 * 6 = 84

Naive implementation:
    new notification ID for each callback
    -> up to 84 separate progress slots before cleanup

Stable IDs:
    up to 14 child slots when 14 jobs active
    + 1 summary slot
    = 15 maximum slots under the requested policy

End state:
    11 server-ACKed jobs -> 11 children canceled
    3 incomplete jobs -> 3 children remain
    1 summary remains
    = 4 slots
```

Summary nên nói **“11/14 công việc đã đồng bộ, 3 còn chờ”** hoặc tương đương. Một job đạt 100% **bytes uploaded** nhưng chưa có ACK **không được cộng vào 11 hoàn tất** nếu “hoàn tất” trong chính sách đồng nghĩa server đã commit.

Các progress callbacks có thể chỉ cập nhật **một state row của job**; không nhất thiết tạo 84 business inbox events. Nếu nghiệp vụ yêu cầu audit từng giai đoạn thì có thể lưu transitions riêng, nhưng vẫn không phát 84 banners.

### 19.3. Nhánh C — 24 logical deliveries nhưng 33 attempts

```text
9 event IDs are attempted twice  ->  9 * 2 = 18 attempts
15 event IDs attempted once      -> 15 * 1 = 15 attempts

Total attempts to installation I1 = 18 + 15 = 33
Distinct business event IDs        = 9 + 15 = 24
Logical delivery rows for I1       = 24
Distinct current resource slots    = 20
Duplicate transport attempts       = 33 - 24 = 9

Resource revision distribution:
    4 resources * 2 events = 8 events
    16 resources * 1 event = 16 events
    total = 24
    current resource projections = 4 + 16 = 20
```

Provider message ID có thể khác giữa hai attempts của **cùng một event**. Nếu dùng provider message ID làm khóa inbox, có thể tạo **33 rows thay vì 24**, tăng badge/alert sai. Event dedup dùng `(accountKey,eventID)`, còn projection update dùng resource revision. Nếu rev9 đã được chấp nhận và rev8 tới sau, **giữ rev9**.

### 19.4. Nhánh D — Pending ID, thread và delivered tách biệt

Theo giả định tất cả request còn pending:

```text
Calls to UNUserNotificationCenter.add  = 6
Distinct pending request identifiers   = 5
F-19 was resubmitted with same pending ID
Visual thread identifiers             = 1

After removing pending F-19:
    pending distinct IDs = 5 - 1 = 4

Delivered notifications initially:
    D1, D2 = 2

removePending(F-19):
    D1 and D2 unaffected -> delivered still 2

removeDelivered(D1):
    remaining delivered IDs = 2 - 1 = 1
```

`threadIdentifier` là gợi ý **nhóm UI**, không có nghĩa một thread chỉ có một request hoặc OS luôn hiển thị năm expanded cards. Các thao tác remove pending/delivered **không xóa inbox business rows**.

Nếu F-19 **đã delivered** trước khi add lại, không được hứa hành vi same-identifier `add` là **silent atomic replacement**. Cần product-specific strategy: cập nhật trong app, remove/repost có kiểm soát, hoặc dùng giao diện trạng thái liên tục phù hợp; kiểm tra OS behavior thực.

### 19.5. Nhánh E — Collapse trạng thái, không làm mất messages

Theo dữ kiện, backend có:

```text
S-42 state transitions = 4
Chat messages          = 3
Total business transitions/audit events = 7

All pending at provider; hypothetical state coalescing:
    S-42: keep latest 100% state -> 1 pending push
    Chat M1/M2/M3 distinct      -> 3 pending pushes
    total possible retained pending logical pushes = 4
```

**Số 4 chỉ là kết quả của giả định tất cả đều còn chờ và provider thực hiện coalescing như yêu cầu.** Thực tế có thể state 10% đã được giao trước khi 100% tới; device offline/TTL/OS cũng có thể làm kết quả khác. Không suy provider luôn giao đúng bốn lần hay hiển thị đúng bốn banners.

Ba tin M1/M2/M3 có thể cùng một **threadIdentifier** để UI nhóm conversation, nhưng nên có **event/message IDs riêng**, không dùng collapse để bỏ nội dung mỗi tin. Nếu state 30% tới sau state 100%, projection phải giữ **100% hoặc trạng thái mới nhất theo version**, không rollback. Và **100% bytes** chưa phải Synced nếu server chưa ACK/DB commit.

### 19.6. Nhánh F — Chỉ hủy presentation của A

```text
Account A:
    child = 3, summary = 1, total = 4

Account B:
    child = 2, summary = 1, total = 3

Public notice:
    total = 1

All presentation slots = 4 + 3 + 1 = 8
Target cancel on A logout = 4
Not targeted = 3 + 1 = 4
```

Không dùng `cancelAll()` cho logout A nếu B/public vẫn hợp lệ. Hãy hủy **đúng bốn cặp tag/id của A** từ persisted mapping, cập nhật badge theo **inbox B** nếu policy chỉ hiển thị tài khoản đang active, và unlink server push routing cho A.

Delayed push A đã in-flight **có thể vẫn được OS hiển thị**. Để giảm rủi ro, không chứa nội dung phiếu nhạy cảm trong payload/banner, dùng TTL phù hợp, và khi user B tap, **router xác thực account/resource authorization** rồi từ chối mở phiếu A. OS notification permission của B **không cấp quyền nghiệp vụ** xem tài liệu A.

### 19.7. Bài kiểm tra lập luận nhanh

Bạn có thể tự đánh dấu câu trả lời đã hiểu khi giải thích được:

1. Vì sao `(eventID)` và `(tag,id)` phải là hai khóa khác nhau.
2. Vì sao `setGroup`/`threadIdentifier` không làm giảm số business events.
3. Vì sao same-ID Android update có thể khác same-ID iOS pending/local/delivered behavior.
4. Vì sao collapse key chỉ phù hợp với trạng thái **có thể thay thế khi pending**, không xóa chat messages.
5. Vì sao badge được tính từ inbox/unread state, không cộng mỗi lần nhận push.
6. Vì sao logout A phải có **backend routing unlink + local cleanup + deep link authorization**.
7. Vì sao “provider accepted” không phải “user đã đọc”.
8. Vì sao revision giúp ngăn push cũ rollback presentation và idempotency ngăn event tạo hai lần.

### 19.8. Bộ kiểm thử mẫu cho sản phẩm nộp

**Unit tests:**

1. Dedup `EV-801` được nhận 3 lần → một inbox row và một alert eligibility decision.
2. EV rev9 trước EV rev8 → current projection rev9 không rollback.
3. Stable presentation key của F-19 giống nhau qua hai status transitions nhưng event IDs khác.

**Integration tests:**

1. Transaction backend cập nhật phiếu + tạo event outbox, provider timeout rồi retry không tạo event thứ hai.
2. Client nhận cùng event từ push callback và inbox API đồng thời; DB uniqueness + presentation mapping ngăn double post.
3. Logout A/Login B cùng thiết bị, delayed callback/push A không cho phép mở B/A nhầm tài khoản.

**Device/OS tests:**

1. Android 13 permission denied rồi user tự cấp lại; inbox không thay, không spam backlog.
2. Android channel approvals tắt riêng, channel sync bật; app tôn trọng cả hai.
3. Android notification group 3 children + summary; cùng tag/id update và cancel đúng.
4. Android PendingIntent hai form khác nhau; tap mở đúng form, không share extras sai.
5. FCM notification payload khi Android app background; không có hai presenters cùng alert EV-801.
6. iOS `threadIdentifier` grouping, pending same-ID replacement và delivered removal.
7. iOS Focus/provisional, foreground delegate suppression, badge update từ unread.
8. APNs/FCM pending collapse có thiết bị offline và token rotation; inbox phục hồi sau relaunch.

## 20. Anti-patterns: những cách gây trùng, mất thông báo hoặc rò dữ liệu

| Anti-pattern | Hậu quả | Cách thay thế |
|---|---|---|
| Dùng push token làm `eventID` | Token rotate làm biến một event thành event khác | Event ID từ domain/server |
| Dùng provider message ID làm business dedup key | Retry khác message ID gây inbox duplicate | Dedup `(account,eventID)` |
| Dùng chỉ `resourceID` để dedup | Bỏ mất các transitions mới của cùng resource | Event ID và resource revision |
| Dùng `Date.now()` lúc callback để xác định event mới | Delay/clock skew làm stale thành fresh | Server-authored revision/sequence |
| Không có unique constraint trên inbox | Hai callback đồng thời insert hai rows | DB unique + transaction |
| Chỉ dedup bằng in-memory Set | App restart nhận lại event tạo trùng | Persisted event IDs |
| Backend gửi push trước business commit | Client thấy event chưa thật sự xảy ra | Transactional event/outbox |
| Backend retry tạo event ID mới | Hai business rows cho một transition | Stable domain event identity |
| Một notification ID cho toàn ứng dụng | Form F-22 ghi đè F-19 | Stable tag/id hoặc per-resource mapping |
| `hashCode()` tùy ý làm integer ID | Va chạm/khó cancel sau relaunch | Persist stable mapping/tag |
| Android visual group key = channel group key rồi giả một API | Không nhóm đúng hoặc không tôn trọng Settings | Phân biệt `NotificationChannelGroup` và `setGroup` |
| Xóa/tạo channel mỗi lần login | Mất/hỏng user preferences | Stable channel IDs, migration có chủ đích |
| Cố nâng importance sau user đã tắt channel | Trái kỳ vọng user/OS | Tôn trọng cài đặt |
| Runtime permission denied rồi app tiếp tục prompt mỗi lần mở | Quấy rầy, app khó dùng | In-app inbox, CTA trong Settings |
| Gửi progress mỗi 100 ms thành notification mới | Hàng trăm banners, hao pin | Cùng tag/id, throttle |
| 100% bytes được gọi là server synced | Báo thành công sai | ACK + DB commit |
| `setOnlyAlertOnce(true)` nhưng mỗi lần đổi ID | Vẫn có nhiều item/alert | Identity ổn định |
| Dismiss child là business handled | Bỏ sót phiếu cần làm | Read/dismiss/handled tách biệt |
| Summary count chỉ đếm items còn trong OS shade | Sai khi user dismiss hoặc OS suppress | Canonical inbox count |
| PendingIntent dùng chung requestCode/extras cho mọi form | Tap F-19 lại mở F-22 | Stable requestCode/unique URI + auth |
| PendingIntent mutable không cần thiết | Tăng nguy cơ sai/không an toàn | Immutable khi phù hợp |
| Cùng event từ FCM auto-display và app local notify | Hai notifications | Một presentation owner/event type |
| Mong FCM data callback luôn chạy trước push OS | Missed/delayed local alerts | Backend inbox, platform-aware policy |
| Dùng FCM collapse key làm dedup business | Mất events/historical messages | Provider collapse chỉ cho replaceable pending states |
| Dùng một collapse key cho mọi conversation messages | Một số tin chưa giao có thể bị thay thế | Preserve distinct message IDs |
| Dùng APNs `thread-id` như `apns-collapse-id` | Nhầm UI grouping với transport coalescing | Hai khóa khác nhau |
| Coi `apns-collapse-id` xóa banner đã delivered | Stale OS presentation vẫn có | Revision+canonical fetch/cleanup |
| iOS re-add same request ID rồi hứa silent delivered update | Có thể alert lại/không atomic | Kiểm pending/delivered, UX strategy |
| iOS `summaryArgumentCount` được coi là unread source | Badge/summary lệch | Tính unread từ DB/server |
| Tăng badge mỗi callback push | Duplicate callback → badge inflated | Đặt absolute badge từ canonical count |
| Phát lại mọi unread khi app resume | User nhận spam mỗi lần mở | Novelty/alert ledger |
| Dùng notification drawer làm in-app inbox duy nhất | Mất lịch sử khi dismiss/deny | Persisted inbox |
| “Provider accepted” đồng nghĩa “user read” | Báo cáo sai hành vi nhân viên | Read/handled events riêng |
| Tap notification cũ là tự động duyệt form | Vượt quyền/ghi dữ liệu stale | Fetch current resource/auth/revision |
| Logout A gọi Android `cancelAll()` | Xóa B/public notifications | Account-scoped presentation mapping |
| Logout A quên unlink server token routing | Delayed future private A pushes | Token/account registry + auth |
| Đưa tên khách hàng/số điện thoại vào lock-screen push | Rò thông tin khi máy khóa | Tối thiểu hóa payload/preview policy |
| Lưu token thô trong telemetry | Rò địa chỉ installation | Redact/secure token storage |
| Coi OS Focus/DND là lỗi gửi server | Retry gây duplicate/spam | Separate acceptance/presentation states |
| Một global debounce bỏ cả critical event | Mất thông báo quan trọng | Policy theo loại/urgency |
| Nối event của A và B vì cùng formID | Cross-account leak | Account+resource scope |
| Không version-check khi nhận push sai thứ tự | Projection rollback | Resource revision/event sequence |
| Không test multi-device | Badge/read state không nhất quán | Device-specific ledger và inbox sync |

### 20.1. Bốn nhầm lẫn gây lỗi nhiều nhất

**Nhầm 1: “Thông báo bị group thì không còn trùng.”** Group chỉ là cách OS hiển thị; inbox vẫn có thể lưu hai logical events giống nhau và badge vẫn tăng sai.

**Nhầm 2: “Cùng ID trên Android và iOS đều cập nhật im lặng.”** Android `NotificationManager.notify(sameTag,sameId)` thay notification slot; iOS pending/delivered semantics khác và re-present có thể alert lại. Cần adapter platform-specific.

**Nhầm 3: “APNs/FCM collapse là exactly once.”** Nó không bảo đảm backend tạo một event, không thu hồi banners đã delivered, không xóa retry/duplicate ở app DB và không phải giải pháp cho chat message history.

**Nhầm 4: “Gửi push thành công nghĩa đã thông báo cho người dùng.”** Provider acceptance không xác nhận hiển thị, người dùng có thể tắt quyền, tắt channel, bật Focus hoặc không mở ứng dụng. Business-critical workflows cần inbox/ACK/read/handled riêng nếu thực sự cần.

## 21. Checklist triển khai và phát hành

1. **Định nghĩa event ID ở domain**, có tính duy nhất và idempotency contract.
2. **Tách event ID, presentation key, visual group key, channel/category và collapse key**.
3. **Server business update + notification event outbox** ghi nhất quán trong transaction hỗ trợ.
4. **Send ledger có per-installation scope**; provider attempt khác logical delivery.
5. **Dedupe trong DB** với unique constraint; không dựa hoàn toàn vào RAM.
6. **Kiểm account/tenant ownership** khi nhận event, render và user tap.
7. **Dùng resource revision/sequence** ngăn push stale rollback projection.
8. **Có chính sách update vs new event** cho form state, progress và chat.
9. **Android channel ổn định**: có channels hợp lý và tôn trọng user settings.
10. **Android channel group không nhầm với visual group**.
11. **Android 13+ POST_NOTIFICATIONS** được xử lý tại user action, có fallback inbox.
12. **Android child/summary có tag/id ổn định**, cancel/update đúng account/resource.
13. **Group summary count lấy từ authoritative inbox**, không chỉ active OS notifications.
14. **PendingIntent unique/immutable khi phù hợp**, deep link kiểm quyền sau tap.
15. **Progress được throttle/coalesce**, không alert mỗi lần tăng phần trăm.
16. **Upload 100% bytes khác Synced**, đợi server ACK/DB state.
17. **Chỉ một owner hiển thị cho mỗi event type**, tránh FCM auto-display và local post cùng lúc.
18. **FCM notification/data foreground/background behavior** được kiểm thử trên thiết bị thật.
19. **iOS UN notification request ID và threadIdentifier được quản lý riêng**.
20. **iOS pending/delivered cleanup có policy**, không giả remove = read hoặc silent update.
21. **iOS categories/actions và delegate** có handler xác thực resource, completion đúng.
22. **iOS provisional/Focus/Scheduled Summary** được xem là OS presentation policy, không phải event loss.
23. **APNs collapse ID chỉ cho pending replaceable state updates**, không bỏ các messages độc lập.
24. **FCM collapse/TTL được kiểm theo payload type/platform/SDK**, không coi là dedup end-to-end.
25. **Badge tính theo canonical unread/actionable count**, không cộng mỗi lần callback.
26. **In-app inbox lưu đầy đủ thông tin cần thiết**, kể cả khi user dismiss/deny OS notifications.
27. **Read, dismiss, handled, provider accepted** là bốn mốc khác nhau.
28. **Logout A hủy đúng presentation A**, không xóa B/public.
29. **Server token routing cập nhật khi account switch**, giảm private push đến nhầm installation.
30. **Lock-screen payload không lộ dữ liệu nhạy cảm** và tuân preview preference.
31. **Notification taps fetch current resource/auth/revision**, không thực thi action từ body cũ.
32. **App relaunch/offline inbox reconciliation** không repost toàn bộ lịch sử.
33. **Backoff/rate limit/aggregation** tránh noisy bursts mà không xóa logical events.
34. **Có unit tests cho dedup/revision**, integration tests cho concurrency/server outbox.
35. **Có device tests trên Android/iOS** cho group, updates, permissions, Focus, collapse và multiaccount.
36. **Kiểm accessibility**: nhãn summary, badge, action phù hợp TalkBack/VoiceOver.
37. **Không log raw push token, private notification body hoặc account secrets**.
38. **Đối chiếu API và store policies với min/target/deployment SDK hiện tại** trước phát hành.

### 21.1. Tài liệu chính thức cần đối chiếu khi triển khai

| Chủ đề | API/tài liệu cần tra |
|---|---|
| Android notifications | Android Developers — `NotificationManager`, `NotificationCompat`, `notify(tag,id,notification)` |
| Android channels/visual grouping | Android Developers — `NotificationChannel`, `NotificationChannelGroup`, `NotificationCompat.setGroup`, `setGroupSummary` |
| Android runtime permission | Android Developers — `POST_NOTIFICATIONS` (Android 13+) và notification settings |
| Android PendingIntent | Android Developers — `PendingIntent` identity, mutability, deep links và notification trampolines |
| FCM delivery/aggregation | Firebase documentation — notification/data message, collapse key, TTL, priority, token lifecycle |
| iOS user notifications | Apple Developer — `UNUserNotificationCenter`, `UNNotificationRequest`, `UNMutableNotificationContent` |
| iOS group/category | Apple Developer — `threadIdentifier`, `summaryArgument`, `categoryIdentifier`, notification actions |
| iOS pending/delivered | Apple Developer — `getPendingNotificationRequests`, `getDeliveredNotifications`, remove requests |
| iOS notification settings | Apple Developer — authorization, Focus, interruption levels, notification summaries |
| APNs headers/payload | Apple Developer — `apns-collapse-id`, `thread-id`, push types, expiration, payload limits |
| Backend events | Kiến trúc server — transactional outbox, idempotency keys, account/installation routing, delivery ledger |
| Privacy | Google Play/Apple App Review Guidelines và chính sách hiển thị nội dung màn khóa/notification consent |

Các tên lớp/API trong bài là **đầu mối triển khai**, không bảo đảm mọi hành vi identical trên mọi Android OEM/iOS release hoặc mọi phiên bản Firebase/AndroidX. Cần xác định **minSdk/targetSdk, AndroidX Core/FCM SDK, iOS deployment target và push provider settings**, kiểm tra tài liệu mới nhất khi viết ứng dụng thật. Mã Kotlin/Swift minh họa cần nối với AppDatabase, resource IDs, permissions và dependency setup của dự án.

## 22. Kết luận

**Nhóm thông báo**, **cập nhật thông báo** và **tránh gửi trùng** là ba vấn đề liên quan nhưng độc lập. Android có channel/notification channel group để người dùng quản lý Settings, `setGroup`/summary để nhóm các item hiển thị và cặp `(tag,id)` để cập nhật/cancel. iOS dùng `UNNotificationRequest.identifier` cho local request, `threadIdentifier` để nhóm theo ngữ cảnh và các API riêng cho pending/delivered notifications. APNs `apns-collapse-id` và FCM collapse key hỗ trợ thay **một số push đang chờ** trong giới hạn provider, không đảm bảo cập nhật banner đã delivered hay backend exactly-once events.

Trong một ứng dụng offline-first có nhiều tài khoản, dữ liệu đáng tin phải là **business event ID, canonical inbox, resource revision, account scope và persisted presentation mapping**. Backend outbox/idempotency ngăn event được tạo/gửi logic trùng; reducer giữ trạng thái mới nhất; native presenters quản lý UI theo quy tắc OS. Khi user dismiss, tắt quyền, bật Focus, mất mạng hoặc đăng xuất, **business event không được biến mất hay rò sang tài khoản khác** chỉ vì notification drawer đổi.

**Điểm cần nhớ:** **Một event có thể được thử gửi nhiều lần nhưng chỉ là một sự kiện nghiệp vụ; một sự kiện có thể xuất hiện trên nhiều thiết bị hợp lệ; và một notification đã được provider nhận chưa chắc đã được người dùng nhìn thấy.** Chọn đúng khóa và nguồn dữ liệu cho từng lớp, rồi kiểm thử cả duplicate, stale update, permissions, lifecycle và quyền riêng tư.











