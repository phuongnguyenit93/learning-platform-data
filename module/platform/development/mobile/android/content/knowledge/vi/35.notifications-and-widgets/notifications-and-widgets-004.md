# Giữ dữ liệu nhạy cảm khỏi màn hình khóa

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **những bề mặt hiển thị khi thiết bị chưa được mở khóa**: thông báo, nội dung thay thế của notification, heads-up/preview, tiện ích (widget) do host hiển thị, màn hình Activity được mở từ `PendingIntent` và màn hình chia sẻ/ghi hình.
2. Phân loại **title/body ghi chú, tên người dùng, tiêu đề tệp, nội dung outbox, mã đăng nhập, dữ liệu tài khoản** để không vô tình đưa chúng lên màn hình khóa.
3. Phân biệt `NotificationCompat.VISIBILITY_PUBLIC`, `VISIBILITY_PRIVATE` và `VISIBILITY_SECRET`; chọn mức phù hợp và tạo **public version** không chứa dữ liệu nhạy cảm.
4. Hiểu các ràng buộc của **notification channel**, tùy chọn hiển thị thông báo của người dùng, `POST_NOTIFICATIONS` trên Android 13+ và biến thể thiết bị.
5. Tạo thông báo đồng bộ ghi chú bằng Kotlin không lộ title/body N01, kể cả khi WorkManager chạy khi app không foreground.
6. Thiết kế `PendingIntent`, deep link, thông báo hành động và đường mở Compose **có gate theo session + xác thực**, không coi một lần nhấn notification là chứng nhận quyền.
7. Giữ widget **Glance/AppWidget** ở trạng thái tối thiểu hoặc yêu cầu mở ứng dụng để xem, vì widget có thể hiện trên host ngoài ngữ cảnh bảo mật của Activity.
8. Xử lý đăng xuất, đổi tài khoản, thu hồi chia sẻ, lỗi mạng và dữ liệu cache từ Room mà không để nội dung cũ hiện trên notification/widget.
9. Kiểm thử ở cấp unit test, Android instrumentation và thiết bị thực với **màn hình đang khóa, màn hình chưa đặt khóa, notification settings khác nhau, đồng hồ/wearable và trình chiếu màn hình**.
10. Trình bày chính xác **giới hạn**: `VISIBILITY_PRIVATE` giảm lộ thông tin trên secure lockscreen theo cơ chế Android, nhưng không bảo đảm không có bản sao trong notification listener, wearable hoặc screenshot đã lưu.

## 1. Bối cảnh: ghi chú N01 đang chờ đồng bộ khi điện thoại khóa

Ứng dụng thuộc mô-đun **ANDROID_APPLICATION_DEVELOPMENT** là sổ tay viết bằng Kotlin và Jetpack Compose. Nó dùng ViewModel/StateFlow để điều khiển màn hình, Room để lưu ghi chú ngoại tuyến, WorkManager để gửi lệnh đồng bộ và backend xác thực để kiểm quyền.

Giả sử tài khoản **A** đang có:

| Dữ liệu | Giá trị minh họa | Mức nhạy cảm |
| --- | --- | --- |
| Ghi chú | `N01` | ID có thể liên kết tài nguyên |
| `title` | “Lịch hẹn khám cá nhân” | Nhạy cảm; có thể tiết lộ sự kiện sức khỏe |
| `body` | “Thời gian, địa điểm và ghi chú riêng…” | Nội dung riêng tư |
| `attachmentName` | “ket-qua-xet-nghiem.pdf” | Metadata nhạy cảm |
| `accountId` | `A` | Không dùng để công bố tài khoản trong notification |
| Trạng thái sync | `PENDING`, rồi `DONE` | Có thể thông báo ở mức tổng quát |
| Phiên đăng nhập | Token của A | Bí mật; tuyệt đối không đưa vào notification |
| Nơi lưu | Room notes, outbox | Nguồn dữ liệu cục bộ, không tự nhiên an toàn khi xuất ra ngoài |

Người dùng sửa N01 khi offline, khóa màn hình rồi bỏ điện thoại trên bàn. Mạng trở lại; WorkManager đồng bộ thành công. Nếu app tạo notification:

```text
Đã đồng bộ: Lịch hẹn khám cá nhân
Nội dung: Thời gian, địa điểm và ghi chú riêng...
```

thì một người khác đứng gần điện thoại có thể nhìn thấy thông tin trên màn hình khóa hoặc một bề mặt chia sẻ khác tùy thiết bị/cài đặt.

**Yêu cầu của bài:** vẫn có thể báo “Đồng bộ đã hoàn tất” nhưng không tiết lộ dữ liệu riêng tư khi thiết bị đang khóa.

### Ba kết quả cần phân biệt

- **Đúng:** người dùng có thể biết có hoạt động sổ tay mà không cần thấy tên/nội dung N01 trên màn hình khóa.
- **Sai:** app chỉ che body nhưng để title/ảnh/tên attachment/đường link riêng tư trong trường khác của notification.
- **Cũng sai:** không hiện body ở lockscreen nhưng nhấn notification có thể mở ngay màn N01 không qua kiểm tra phiên/quyền khi thiết bị còn khóa.

## 2. Màn hình khóa không phải một trạng thái Boolean đơn giản

Android có nhiều trạng thái và bề mặt hiển thị:

| Bề mặt / trạng thái | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| Secure lockscreen bằng PIN/password/pattern | Nội dung notification có thể được tóm tắt hoặc ẩn | Notification visibility + bản public thay thế |
| Thiết bị không đặt khóa an toàn | Không có rào chắn xác thực mạnh như secure lockscreen | Không đưa thông tin nhạy cảm vào thông báo theo mặc định |
| Màn hình bật, thiết bị vẫn khóa | Heads-up hoặc UI hệ thống có thể xuất hiện | Nội dung notification an toàn ngay từ nguồn |
| Notification shade sau khi đã mở khóa | Có thể hiển thị chi tiết bản private | Kiểm quyền/session và cân nhắc không nhúng bí mật vào notification |
| Thiết bị đeo hoặc companion | Thông báo có thể được mirror | Không dựa riêng vào che ở lockscreen điện thoại |
| Trình chiếu/ghi màn hình | Nội dung có thể đến người xem từ xa | Chính sách notification private/secret, cơ chế screen-share protection |
| App widget/Glance trên host | RemoteViews có thể được host hiển thị không theo Auth UI | Chỉ hiển thị dữ liệu trung tính; nhấn mở app để xem |
| Activity mở qua `PendingIntent` | Nếu tự mở nội dung trên keyguard sẽ lộ note | Màn gate xác thực và xử lý khi locked |
| Màn hình Recents | Thumbnail app có thể lưu nội dung Compose | `FLAG_SECURE` hoặc chế độ che preview theo threat model |

**Không diễn giải** `KeyguardManager.isDeviceLocked` hoặc `isKeyguardLocked` như một bảo đảm duy nhất rằng đang ở trong môi trường đáng tin. Chúng trả lời những câu hỏi trạng thái khác nhau và còn phụ thuộc hồ sơ người dùng, trust agents và thiết bị; một check tại thời điểm gửi notification có thể lỗi thời ngay sau đó.

### Nguyên tắc phòng thủ sâu

1. **Dữ liệu notification được giảm thiểu ngay khi tạo.**
2. **Mức visibility được đặt đúng**, dùng `setPublicVersion()` khi phù hợp.
3. **Mở app phải xác minh lại quyền**, không chuyển thẳng sang N01 vì `PendingIntent` có `noteId`.
4. **Widget và các bề mặt bên ngoài Activity** chỉ công bố nội dung có thể chấp nhận nếu host không được tin cậy.
5. **Kiểm thử trên thiết bị thật và cấu hình người dùng**, không chỉ một ảnh chụp emulator.

## 3. Phân loại dữ liệu trước khi dựng notification hoặc widget

| Loại dữ liệu | Ví dụ | Nên đưa lên lockscreen? |
| --- | --- | --- |
| Sự kiện tổng quát | “Có cập nhật trong sổ tay” | Thường có thể theo policy |
| Trạng thái sync mức tổng quát | “Đã hoàn tất một tác vụ đồng bộ” | Có thể, không có title/note ID |
| Số lượng ghi chú | “3 ghi chú cần xử lý” | Có thể nhạy cảm tùy sản phẩm |
| Tiêu đề ghi chú | “Lịch hẹn khám cá nhân” | **Không** mặc định |
| Body/snippet | Nội dung N01 | **Không** |
| Tên/tên đăng nhập người dùng | “Tài khoản A — email…” | **Không** mặc định |
| Tên PDF/ảnh đính kèm | “ket-qua-xet-nghiem.pdf” | **Không** |
| Tên người chia sẻ | “B đã chia sẻ tài liệu…” | Có thể nhạy cảm; cần policy |
| Deep link/URL có token | `https://.../token=...` | **Không** |
| Access/refresh token, OTP | Credential/session | **Không ở bất cứ trường notification nào** |

Chú ý **ngay cả một số lượng** cũng có thể mang ý nghĩa riêng tư trong vài sản phẩm. Khi chưa biết bối cảnh, dùng câu tổng quát “Có cập nhật trong sổ tay” hoặc không hiển thị notification.

### Tránh rò rỉ qua trường ít được để ý

Một notification có thể có nhiều trường ngoài `setContentText()`:

- `setContentTitle()`.
- `setSubText()`.
- `setStyle(BigTextStyle().bigText(...))`.
- Tên người gửi trong `MessagingStyle`.
- `setLargeIcon()` và bitmap preview.
- Dòng hành động và nhãn nút.
- `setTicker()` trên môi trường cũ.
- Notification group summary.
- Custom `RemoteViews`.
- `PendingIntent` extras/URI và reply input.
- Âm thanh đọc thông báo qua assistant/wearable theo cài đặt.

**Không chỉ che body mà quên title/largeIcon.** Càng nhạy cảm, càng nên dùng thông điệp không chứa nội dung ngay cả ở bản notification đầy đủ.

## 4. Ba mức Notification visibility

Android/AndroidX hỗ trợ ba mức:

| Giá trị | Hành vi khái quát trong secure lockscreen | Dùng cho sổ tay |
| --- | --- | --- |
| `VISIBILITY_PUBLIC` | Nội dung notification được phép hiển thị đầy đủ ở bối cảnh không tin cậy theo khả năng/cài đặt hệ thống | Chỉ khi **mọi trường** đều thật sự công khai |
| `VISIBILITY_PRIVATE` | Che nội dung riêng tư, có thể hiện thông tin cơ bản/icon hoặc một **public version** | Phù hợp notification thông thường có redaction |
| `VISIBILITY_SECRET` | Yêu cầu không hiển thị notification trên **secure lockscreen** | Phù hợp sự kiện đặc biệt nhạy cảm |

**Không có cấp “an toàn tuyệt đối” chỉ nhờ cờ visibility.** Tác dụng thực tế còn phụ thuộc secure lockscreen, phiên bản Android, cài đặt thông báo/người dùng, notification channel và bề mặt hiển thị. Người dùng luôn có quyền điều chỉnh việc hệ thống hiện thông báo, và một số môi trường không có khóa an toàn có hành vi khác.

### Chọn sai gây hậu quả gì?

Sai với N01:

```kotlin
NotificationCompat.Builder(context, "notes_sync")
    .setSmallIcon(R.drawable.ic_stat_note)
    .setContentTitle(note.title) // Nhạy cảm
    .setContentText(note.body)   // Nhạy cảm
    .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
```

**Mức PUBLIC cho phép công bố** cả title/body khi hệ thống hiển thị notification ở lockscreen hoặc bối cảnh không tin cậy. Không dùng nó chỉ vì muốn “thông báo luôn hiện”.

### Một thông điệp đầy đủ vẫn có thể không chứa note

```kotlin
NotificationCompat.Builder(context, "notes_sync")
    .setSmallIcon(R.drawable.ic_stat_note)
    .setContentTitle("Sổ tay")
    .setContentText("Đã hoàn tất đồng bộ.")
    .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
```

Khi cả title/body notification đều an toàn, **một bug cài đặt visibility** ít có khả năng làm rò rỉ ghi chú thật. Đó là phòng thủ sâu tốt hơn chỉ tin một flag.

## 5. VISIBILITY_PRIVATE và setPublicVersion: thiết kế hai lớp nội dung

`setPublicVersion()` cho phép chỉ định một notification thay thế **có nội dung bị che** để hệ thống dùng trong bối cảnh không tin cậy (như secure lockscreen).

Ví dụ hai lớp:

- **Full version sau mở khóa**: “Đã đồng bộ một ghi chú” — không cần lộ title N01.
- **Public version**: “Sổ tay có cập nhật” — không có note ID, tên người dùng, attachment.
- **Quyền truy cập vào ghi chú** vẫn được kiểm trong app sau khi chạm notification.

Một số app có thể muốn full version chứa tên N01 sau khi thiết bị mở khóa. Đây là một **quyết định sản phẩm có đánh đổi**: nội dung đầy đủ có thể xuất hiện ở shade, listener, companion và các đường đã được hệ thống cho phép. Bài này đề xuất **không đưa nội dung riêng tư vào bất kỳ bản notification nào** nếu không thật sự cần.

### Ma trận kiểm soát

| Tình huống | Full content | Public replacement |
| --- | --- | --- |
| Có một bản cập nhật được xử lý | “Sổ tay: Đồng bộ xong” | “Có cập nhật trong sổ tay” |
| Phát hiện xung đột | “Một ghi chú cần xem lại” | “Sổ tay cần bạn kiểm tra” |
| Cần xác thực lại | “Mở ứng dụng để đăng nhập lại” | “Mở sổ tay để tiếp tục” |
| Bản nháp chưa lưu | **Tránh** gửi notification nội dung draft | Không xuất nội dung |
| Một người khác chia sẻ N01 | “Có một lời mời chia sẻ” | “Sổ tay có cập nhật” |

**Không dùng `setPublicVersion()` như bộ lọc tự động**: chính lập trình viên phải xây bản thay thế an toàn. Nếu copy `note.title` vào public builder, hệ thống vẫn có thể hiện nó.

## 6. Notification channel, cài đặt người dùng và giới hạn quyền ứng dụng

Từ Android 8.0 (API 26), notification phải thuộc một **channel**. Người dùng có thể chỉnh channel: tắt, thay đổi mức quan trọng và cài đặt hiển thị.

Mức thông báo riêng tư nên được thiết kế **ở từng notification**, kèm mô tả channel dễ hiểu. API `NotificationChannel.setLockscreenVisibility()` tồn tại nhưng tài liệu platform hiện tại nêu quyền sửa thuộc **hệ thống/notification ranker** trong phạm vi được hỗ trợ. **Không nên giả định app có thể cưỡng ép** cách channel xuất hiện trên màn khóa từ một setter.

### Tạo channel thông báo đồng bộ

```kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

private const val SYNC_CHANNEL_ID = "notes_sync"

fun createSyncChannel(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return

    val manager = context.getSystemService(
        NotificationManager::class.java
    )

    val channel = NotificationChannel(
        SYNC_CHANNEL_ID,
        "Tình trạng đồng bộ sổ tay",
        NotificationManager.IMPORTANCE_LOW
    ).apply {
        description = "Thông báo trạng thái không chứa nội dung ghi chú"
    }

    manager.createNotificationChannel(channel)
}
```

**Giải thích:**

- `IMPORTANCE_LOW` phù hợp cho một cập nhật sync thông thường không cần gián đoạn mạnh. Không chọn `IMPORTANCE_HIGH` chỉ để notification dễ hiện trên lockscreen.
- Sau khi channel đã tạo, nhiều thuộc tính thuộc sự kiểm soát của người dùng/hệ thống; đừng xóa/tạo lại channel hàng loạt để reset lựa chọn riêng tư.
- Không đưa title N01 hoặc email tài khoản vào **tên channel** vì channel name hiển thị trong Settings.
- Dùng channel riêng theo loại nghiệp vụ nếu cần, nhưng không tạo channel theo từng note/title.
- Nếu dùng các loại thông báo đặc biệt như foreground service, alarm hay cuộc gọi, phải tuân thủ contract và permission tương ứng; không dùng cơ chế đó để vượt preference về lockscreen.

## 7. Quyền POST_NOTIFICATIONS trên Android 13+

Trên Android 13 (API 33) trở lên, đa số notification không thuộc ngoại lệ cần quyền runtime `POST_NOTIFICATIONS` tùy target SDK và trường hợp ứng dụng.

Manifest:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application
        android:theme="@style/Theme.Notebook">
        <!-- MainActivity, receivers và services -->
    </application>
</manifest>
```

**Đoạn XML chỉ minh họa vị trí permission**, không phải một manifest hoàn chỉnh (package, icon, exported/activity... phụ thuộc project).

### Kiểm quyền trước khi gửi

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

fun canPostOrdinaryNotification(context: Context): Boolean {
    if (!NotificationManagerCompat.from(context).areNotificationsEnabled()) {
        return false
    }

    return Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED
}
```

Hàm này chỉ giúp tránh gửi một notification thông thường khi app không có quyền trong kịch bản chính. Một số loại notification được miễn/giới hạn đặc biệt theo Android, và **notification channel có thể riêng lẻ bị tắt**. Không xem `true` ở đây là “notification chắc chắn hiện” hay “hiện an toàn”.

### Xin quyền theo bối cảnh Compose

```kotlin
import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun EnableSyncNotificationsButton() {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        // Cập nhật UI theo kết quả; không hứa notification chắc chắn hiện.
    }

    Button(
        onClick = {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
            } else {
                // Trên phiên bản cũ: điều hướng về tùy chọn thông báo.
            }
        }
    ) {
        Text("Cho phép thông báo trạng thái đồng bộ")
    }
}
```

**Không xin quyền ngay lúc khởi động chỉ vì có API**, nếu chưa giải thích giá trị đối với người dùng. Nếu họ từ chối, tính năng lưu vào Room và WorkManager **vẫn phải hoạt động**; chỉ đường gửi notification bị giới hạn.

## 8. Tạo notification riêng tư dùng NotificationCompat

Một implementation nên tạo notification từ **dữ liệu đã được phân loại an toàn** chứ không nhận `NoteEntity` làm parameter để tiện chép title/body.

```kotlin
enum class NotebookNotificationEvent {
    SYNC_FINISHED,
    SYNC_NEEDS_ATTENTION,
    SESSION_REQUIRES_SIGN_IN
}

data class SafeNotificationText(
    val title: String,
    val body: String
)

fun publicSafeText(event: NotebookNotificationEvent): SafeNotificationText =
    when (event) {
        NotebookNotificationEvent.SYNC_FINISHED ->
            SafeNotificationText(
                title = "Sổ tay",
                body = "Đã hoàn tất một tác vụ đồng bộ."
            )

        NotebookNotificationEvent.SYNC_NEEDS_ATTENTION ->
            SafeNotificationText(
                title = "Sổ tay",
                body = "Có mục cần bạn kiểm tra trong ứng dụng."
            )

        NotebookNotificationEvent.SESSION_REQUIRES_SIGN_IN ->
            SafeNotificationText(
                title = "Sổ tay",
                body = "Mở ứng dụng để tiếp tục."
            )
    }
```

Ở đây `SafeNotificationText` chỉ được tạo từ enum có controlled vocabulary. **Không mở constructor ra thành “nhận raw string tùy ý từ note” trong một đường không được kiểm duyệt**. Bản phát hành nên dùng `stringResource` / `context.getString()` để hỗ trợ ngôn ngữ và khả năng tiếp cận.

### Build notification đầy đủ + public version

```kotlin
import android.app.Notification
import android.content.Context
import androidx.core.app.NotificationCompat

fun buildSafeSyncNotification(
    context: Context,
    event: NotebookNotificationEvent,
    openIntent: android.app.PendingIntent
): Notification {
    val full = publicSafeText(event)

    val publicReplacement = NotificationCompat.Builder(
        context, SYNC_CHANNEL_ID
    )
        .setSmallIcon(R.drawable.ic_stat_note)
        .setContentTitle("Sổ tay")
        .setContentText("Có cập nhật trong ứng dụng.")
        .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
        .build()

    return NotificationCompat.Builder(context, SYNC_CHANNEL_ID)
        .setSmallIcon(R.drawable.ic_stat_note)
        .setContentTitle(full.title)
        .setContentText(full.body)
        .setStyle(
            NotificationCompat.BigTextStyle().bigText(full.body)
        )
        .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
        .setPublicVersion(publicReplacement)
        .setContentIntent(openIntent)
        .setAutoCancel(true)
        .setPriority(NotificationCompat.PRIORITY_LOW)
        .build()
}
```

**Lưu ý thực thi:** `R.drawable.ic_stat_note` là resource placeholder mà project phải tạo. Hàm dựa trên `SYNC_CHANNEL_ID` và enum đã khai báo. Không dùng ID ảnh cá nhân làm small/large icon.

### Tại sao vẫn đặt full text an toàn nếu đã có public version?

- User có thể thay đổi lockscreen settings và Android implementation khác nhau.
- Nội dung ở notification shade sau unlock vẫn có thể được đọc bởi người nhìn qua vai.
- Notification listener hoặc đồng hồ đồng bộ có đường hiển thị riêng.
- Khi developer quên/không attach public version ở một nhánh khác, full text vẫn không tiết lộ note.
- Nhóm, preview và ticker có thể hiển thị text ở nơi không phải secure lockscreen.

**Cách viết này chủ ý hy sinh một phần thông tin ở notification để giữ dữ liệu nhạy cảm trong ứng dụng được bảo vệ.**

## 9. VISIBILITY_SECRET cho thông báo cần che cả sự tồn tại

Một số tình huống chỉ việc **có thông báo** cũng nhạy cảm; ví dụ một sổ tay chuyên ghi sức khỏe hoặc tài khoản có tên dịch vụ nhạy cảm.

Khi đó có thể chọn:

```kotlin
import androidx.core.app.NotificationCompat

fun buildSecretNotification(
    context: Context,
    openIntent: android.app.PendingIntent
): android.app.Notification =
    NotificationCompat.Builder(context, SYNC_CHANNEL_ID)
        .setSmallIcon(R.drawable.ic_stat_note)
        .setContentTitle("Sổ tay")
        .setContentText("Mở ứng dụng để xem.")
        .setVisibility(NotificationCompat.VISIBILITY_SECRET)
        .setContentIntent(openIntent)
        .build()
```

**Hiểu đúng SECRET:** thông báo được yêu cầu không lộ trên **secure lockscreen**; điều này không bảo đảm ẩn khỏi mọi cơ chế như màn hình không có khóa an toàn, bản sao người dùng tự lưu, SDK, companion hay thông báo đã gửi trước đó. Vì thế nội dung thông báo vẫn nên được giảm thiểu.

### Không dùng SECRET để bỏ trách nhiệm xử lý nội dung

Cấu hình secret nhưng để `setContentText(note.body)` không phải lựa chọn tốt nếu không thật sự cần. Mục tiêu của bài là **không cho dữ liệu nhạy cảm đi vào bề mặt thông báo** ngay từ đầu.

## 10. Gửi notification từ Repository/Worker mà không mang NoteEntity

Một luồng phù hợp:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant DB as Room / Outbox
    participant W as WorkManager
    participant P as Notification Publisher
    participant SYS as Android SystemUI
    participant APP as Compose / Session Gate

    U->>DB: Lưu N01 khi offline
    DB->>DB: Commit note + outbox
    W->>DB: Đọc command đang chờ
    W->>W: Đồng bộ với backend, nhận ACK
    W->>DB: Commit trạng thái DONE
    W->>P: publish(SYNC_FINISHED) không có note text
    P->>SYS: Notification PRIVATE + public version
    SYS-->>U: Hiển thị sự kiện tổng quát
    U->>SYS: Nhấn mở sổ tay
    SYS->>APP: PendingIntent tới MainActivity
    APP->>APP: Kiểm SessionState + unlock/quyền
    APP-->>U: Chỉ hiển thị nội dung sau gate
```

### Interface không nhận raw nội dung ghi chú

```kotlin
interface NotebookNotifier {
    fun publish(event: NotebookNotificationEvent)
    fun cancelAllForSignedOutAccount()
}
```

Không thiết kế:

```kotlin
interface UnsafeNotebookNotifier {
    fun notifySyncFinished(note: NoteEntity, rawError: String?)
}
```

Vì `NoteEntity` và raw error có quá nhiều thông tin nhạy cảm. Một interface nhận enum làm ranh giới dữ liệu rõ ràng hơn.

### WorkManager result.success không đồng nghĩa đã đồng bộ

Trong luồng offline-first, WorkManager có thể kết thúc lượt chạy vì chờ đăng nhập lại hoặc xung đột cần người dùng giải quyết. Chỉ publish `SYNC_FINISHED` sau **ACK hợp lệ từ backend đã commit vào Room**, không phải ngay khi `doWork()` trả `Result.success()`.

Ví dụ: khi WorkManager gặp 412 và park command, nên dùng `SYNC_NEEDS_ATTENTION` chung chung nếu có chính sách gửi notification, không tiết lộ title hoặc diff của N01.

## 11. Notification ID và group summary cũng không được rò rỉ

Khi có nhiều thông báo cùng loại, `NotificationManagerCompat.notify(id, notification)` có thể cập nhật cùng một slot. Chọn ID số cố định theo loại sự kiện hoặc theo khóa kỹ thuật, không encode note title/email vào ID, tag hay tên group.

Ví dụ:

```kotlin
private const val NOTE_SYNC_NOTIFICATION_ID = 2100

fun postGenericSyncNotification(
    context: Context,
    notification: android.app.Notification
) {
    if (!canPostOrdinaryNotification(context)) return

    androidx.core.app.NotificationManagerCompat
        .from(context)
        .notify(NOTE_SYNC_NOTIFICATION_ID, notification)
}
```

### Group summary

Một nhóm notification có thể có summary:

```text
Không nên: 3 ghi chú: N01 "Lịch hẹn khám..." ...
Nên:     Sổ tay có một số cập nhật.
```

Group summary là **một notification khác** và cũng cần visibility/public version phù hợp. Không cho rằng chỉ che notification con là đủ.

### Đồng bộ nhiều lần

Nếu 20 command hoàn thành gần nhau, không cần phát 20 notification tiết lộ từng thao tác. Có thể gộp một notification tình trạng chung theo policy, tránh spam và giảm dữ liệu metadata hiện trên lockscreen. UI trong app vẫn đọc Room Flow để biết chi tiết khi người dùng đã xác thực.

## 12. Ranh giới quan trọng: notification tap không cấp quyền truy cập N01

Một `PendingIntent` được tạo bởi app có thể được SystemUI thực thi sau khi người dùng bấm vào notification. **Nhấn notification không chứng minh** người dùng đã vượt qua một bước xác thực cần thiết của chính ứng dụng.

Sai:

```text
Notification tap -> MainActivity -> navigate("note/N01")
                 -> render Room body ngay lập tức
```

Đúng:

```text
Notification tap -> MainActivity
                 -> SessionRepository kiểm phiên/account
                 -> nếu sản phẩm yêu cầu: xác thực/unlock
                 -> Repository kiểm owner và quyền
                 -> chỉ sau đó mới mở N01
```

**Không đưa access token, refresh token, note body hoặc raw deep link chứa bearer token trong PendingIntent extras.** Chỉ truyền một định danh đích tối thiểu nếu thật sự cần; với thông báo trạng thái sync tổng quát, chỉ cần mở trang chủ sổ tay.

## 13. PendingIntent chỉ mở ứng dụng, không chứa dữ liệu nhạy cảm

Notification của sổ tay nên mở `MainActivity` hoặc màn tổng quan **chưa hiển thị body ghi chú**, thay vì mang nguyên title/body hoặc token trong extras.

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent

private const val OPEN_NOTEBOOK_REQUEST_CODE = 301

fun openNotebookPendingIntent(context: Context): PendingIntent {
    val intent = Intent(context, MainActivity::class.java).apply {
        action = "com.example.notebook.OPEN_HOME"
        addFlags(
            Intent.FLAG_ACTIVITY_CLEAR_TOP or
                Intent.FLAG_ACTIVITY_SINGLE_TOP
        )
    }

    return PendingIntent.getActivity(
        context,
        OPEN_NOTEBOOK_REQUEST_CODE,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

`MainActivity` là class của project; cần tạo/import class tương ứng. `FLAG_IMMUTABLE` phù hợp một hành động **chỉ mở Activity**; không nên dùng PendingIntent mutable khi không cần. Không đặt `accessToken`, `note.body`, `note.title`, `attachmentUri` hoặc email vào extras, action, URI hay PendingIntent request code.

Nếu notification phải dẫn đến một note cụ thể, có thể truyền **ID đích tối thiểu** theo policy, nhưng MainActivity **bắt buộc xác minh session và quyền sở hữu** trước khi render. Một note ID được đoán đúng không phải giấy phép đọc. Khi A logout rồi B login, PendingIntent cũ không được mở N01 của A trên màn B.

### Bề mặt PendingIntent tồn tại lâu hơn dự kiến

Notification có thể tồn tại sau process death, màn đổi account hoặc khi người dùng không bấm ngay. Vì vậy mọi lần mở từ notification đều phải xử lý như một **entry point không tin cậy**: xác minh trạng thái phiên tại thời điểm thực hiện, không tin dữ liệu chụp lúc tạo Intent.

## 14. Gate session và quyền khi người dùng chạm thông báo

Một luồng đúng:

```mermaid
flowchart TD
    TAP["Nhấn thông báo"] --> HOME["MainActivity"]
    HOME --> S{"Session được xác minh?"}
    S -->|"Không"| LOGIN["Sign in hoặc re-auth"]
    S -->|"Có"| APP{"App lock theo policy?"}
    APP -->|"Có"| UNLOCK["Xác thực thiết bị/biometric"]
    APP -->|"Không"| AUTHZ["Repository kiểm quyền"]
    UNLOCK -->|"Thành công"| AUTHZ
    UNLOCK -->|"Hủy"| SAFE["Màn trung tính"]
    AUTHZ --> R{"Đúng account + note?"}
    R -->|"Có"| DETAIL["Compose hiển thị ghi chú"]
    R -->|"Không"| SAFE
```

Ví dụ state cho Root:

```kotlin
sealed interface SessionState {
    data object Loading : SessionState
    data object SignedOut : SessionState
    data class SignedIn(
        val accountId: String,
        val generation: Long
    ) : SessionState
    data class ReauthenticationRequired(
        val accountIdHint: String?
    ) : SessionState
}

sealed interface NotebookEntry {
    data object Loading : NotebookEntry
    data object RequiresAuthentication : NotebookEntry
    data class Ready(val accountId: String) : NotebookEntry
}

fun routeForSession(state: SessionState): NotebookEntry =
    when (state) {
        SessionState.Loading -> NotebookEntry.Loading
        SessionState.SignedOut,
        is SessionState.ReauthenticationRequired ->
            NotebookEntry.RequiresAuthentication
        is SessionState.SignedIn -> NotebookEntry.Ready(state.accountId)
    }
```

**Bản ví dụ chỉ chọn route**, không chứng minh user có quyền với một ghi chú bất kỳ. Note repository vẫn phải kiểm owner/recipient, grant cho shared note và session generation; khi state thay đổi trong lúc GET đang chạy, không render response đến muộn.

### Khóa điện thoại và khóa ứng dụng khác nhau

Android keyguard giúp bảo vệ thiết bị. App có thể thêm bước `BiometricPrompt` hoặc xác thực thiết bị theo policy để mở các ghi chú đặc biệt nhạy cảm. **BiometricPrompt không thay backend authorization**: sau khi dùng biometric thành công, B vẫn không được đọc N02 của A.

Đừng tự mở Activity nội dung trên keyguard hoặc sử dụng full-screen intent chỉ để hiển thị note. Những cơ chế đó dành cho trường hợp hợp lệ khác như cuộc gọi/báo thức và có ràng buộc riêng.

## 15. Nút hành động trên notification cần phân quyền từng thao tác

Ví dụ notification có các nút “Xem”, “Đánh dấu hoàn tất”, “Xóa” hoặc “Trả lời”. Một số nút có thể gọi PendingIntent/BroadcastReceiver trước khi người dùng vào app chính.

| Hành động | Rủi ro | Chính sách |
| --- | --- | --- |
| Mở trang chủ | Rủi ro thấp khi UI chưa lộ note | Cho phép, rồi kiểm session |
| Mở N01 | Có thể lộ body | Gate trước khi hiển thị |
| Đánh dấu hoàn tất | Thay đổi dữ liệu của account | Check session + owner + idempotency |
| Xóa ghi chú | Hành động phá hủy | Yêu cầu xác thực và xác nhận trong app |
| Mở attachment | Lộ tên, bytes hoặc URI | Kiểm quyền trước khi cấp URI |
| Accept share | Tác động quyền | Xác minh principal/grant trên backend |
| Trả lời nhanh | Có thể tạo outbox khi chưa xác thực | Hạn chế hoặc mở app để nhập |

**Không tin extras do notification action mang theo.** Nếu Receiver nhận `noteId=N01`, nó vẫn phải lấy account hiện hành từ SessionRepository và xác thực quyền thực hiện. Đừng dùng token B cho command của A nếu session đã đổi.

### RemoteInput/direct reply

`RemoteInput` có thể giúp nhập nội dung ngay trên notification. Với sổ tay chứa dữ liệu nhạy cảm, bài này **không khuyến nghị inline edit** trên lockscreen. Nếu sản phẩm buộc hỗ trợ, phải kiểm phiên, account, trạng thái khóa, đường ghi Room/outbox và lỗi backend; không ghi reply text vào log, notification extras hoặc analytics. Mutability của PendingIntent cần theo đúng contract RemoteInput/API đang dùng.

## 16. Logout/switch account phải hủy notification và loại trạng thái cũ

Giả sử notification N01 được tạo cho A, rồi A logout và B login trước khi người dùng bấm vào nó.

Quy trình đúng:

1. Invalidate session generation của A.
2. Root UI/Navigation/StateFlow ngừng hiện dữ liệu A.
3. Hủy các notification liên quan A; nếu sử dụng notification group, xử lý cả group summary.
4. Widget được refresh về trạng thái trung tính.
5. Worker đang chờ của A không được chạy bằng token B.
6. Một cú chạm vào PendingIntent cũ phải đến **session gate**, không mở note A.
7. Sau khi B đăng nhập, chỉ query Room theo account B; response của A đến muộn không được chèn vào UI B.

Hàm hủy notification tổng quát:

```kotlin
import android.content.Context
import androidx.core.app.NotificationManagerCompat

fun cancelSyncNotification(context: Context) {
    NotificationManagerCompat.from(context)
        .cancel(NOTE_SYNC_NOTIFICATION_ID)
}
```

Nếu app quản lý nhiều ID/tags, cần hủy đúng tập thông báo. `cancelAll()` có thể phù hợp với một chính sách xóa toàn bộ notification, nhưng không dùng bừa nếu app có loại sự kiện khác quan trọng.

**Không thể thu hồi ảnh chụp/notification đã mirror lên thiết bị khác bằng cách cancel**. Vì vậy nội dung phải an toàn ngay từ lúc gửi.

## 17. Room/outbox/WorkManager chỉ phát sự kiện tổng quát

Room vẫn cần giữ dữ liệu đầy đủ để người dùng đọc và sửa offline:

```kotlin
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val syncState: String
)

data class OutboxCommand(
    val commandId: String,
    val accountId: String,
    val noteId: String,
    val payloadJson: String
)
```

Nhưng API notifier không nên nhận nguyên những entity này. Sai:

```kotlin
// Sai: rất dễ lộ title/body ở SystemUI.
notifier.notify(
    title = note.title,
    message = command.payloadJson
)
```

Đúng hơn:

```kotlin
interface NotebookNotifier {
    fun publish(event: NotebookNotificationEvent)
    fun cancelSync()
}

fun onSyncAckCommitted(notifier: NotebookNotifier) {
    notifier.publish(NotebookNotificationEvent.SYNC_FINISHED)
}
```

Hàm cuối chỉ được gọi sau **backend ACK hợp lệ đã commit vào Room**, không phải khi `WorkManager.Result.success()` mà Worker chỉ park công việc vì 401/412. Khi có conflict, hiển thị `SYNC_NEEDS_ATTENTION` mà không đưa title/diff note vào notification.

**Nội dung được che không đồng nghĩa trạng thái được nói sai:** nếu Room ghi lỗi, không báo “Đã lưu trên thiết bị”; nếu server chưa ACK, không báo “Đã đồng bộ”.

## 18. Notification group, summary, icon và channel cũng có thể lộ metadata

Bên cạnh `setContentText()`, kiểm:

- `setContentTitle()`, `setSubText()` và `BigTextStyle`.
- Group summary và số lượng item.
- Tên notification channel hiển thị trong Android Settings.
- Custom `RemoteViews`, large icon/thumbnail và avatar người chia sẻ.
- `tickerText` trên thiết bị cũ.
- Action labels như “Xem kết quả xét nghiệm”, notification shortcuts/conversation metadata.
- URI/Intent extras, category, tag hoặc group key có tên ghi chú.

Một group “4 ghi chú mới: lịch khám, xét nghiệm…” đã rò rỉ dù mỗi notification con có `VISIBILITY_PRIVATE`. Group summary cũng cần chính sách riêng.

Không tạo channel với tên **email người dùng, note title hoặc attachment name**, vì người khác có thể nhìn thấy nó trong Settings. Không dùng icon hình tài liệu thật hay ảnh cá nhân.

## 19. Widget và notification là hai hệ thống hiển thị khác nhau

`AppWidget` được render bởi **launcher/widget host** qua RemoteViews hoặc Jetpack Glance. Visibility của notification **không áp dụng cho widget**.

- `NotificationCompat.VISIBILITY_PRIVATE` không che widget.
- `setPublicVersion()` không tạo “public widget”.
- Widget có thể có preview, bitmap và nội dung được host giữ sau khi ứng dụng thoát.
- Hỗ trợ widget trên lockscreen/keyguard khác nhau theo phiên bản Android, host/OEM và thay đổi theo thời gian; không mặc định rằng widget không thể xuất hiện ở màn hình khóa.
- Ngay cả widget trên home screen cũng có thể bị nhìn thấy lúc người dùng chưa muốn công bố dữ liệu.

**Chính sách an toàn mặc định:** widget chỉ hiển thị “Sổ tay — Mở ứng dụng để xem”, không chứa N01, account/email hoặc attachment.

### Mức dữ liệu nên cho widget

| Dữ liệu | Widget mặc định | Đánh giá |
| --- | --- | --- |
| Nút mở ứng dụng | Có | Rủi ro thấp nếu Activity có gate |
| “Có cập nhật trong sổ tay” | Có thể | Tùy độ nhạy domain |
| Số ghi chú chờ đồng bộ | Không mặc định | Có thể tiết lộ hoạt động |
| Tiêu đề N01 | Không | Metadata riêng tư |
| Body N01 | **Không** | Nội dung riêng tư |
| Attachment preview | **Không** | Có thể lộ tài liệu |
| Token/OTP | **Không bao giờ** | Credential bí mật |

## 20. Tạo Glance widget trung tính bằng Kotlin

Jetpack Glance dùng **bộ composable riêng** và xuất AppWidget qua RemoteViews, không phải một Compose màn hình Activity.

```kotlin
import android.content.Context
import androidx.compose.runtime.Composable
import androidx.glance.Button
import androidx.glance.GlanceId
import androidx.glance.appwidget.GlanceAppWidget
import androidx.glance.appwidget.GlanceAppWidgetReceiver
import androidx.glance.appwidget.action.actionStartActivity
import androidx.glance.appwidget.provideContent
import androidx.glance.layout.Column
import androidx.glance.text.Text

class NotebookStatusWidget : GlanceAppWidget() {
    override suspend fun provideGlance(
        context: Context,
        id: GlanceId
    ) {
        provideContent {
            NeutralContent()
        }
    }

    @Composable
    private fun NeutralContent() {
        Column {
            Text("Sổ tay")
            Text("Mở ứng dụng để xem ghi chú.")
            Button(
                text = "Mở sổ tay",
                onClick = actionStartActivity<MainActivity>()
            )
        }
    }
}

class NotebookStatusWidgetReceiver : GlanceAppWidgetReceiver() {
    override val glanceAppWidget: GlanceAppWidget =
        NotebookStatusWidget()
}
```

**Bảo mật của ví dụ:** không query Room để lấy title/body, không đọc session token, không truyền note ID vào widget action. Khi nhấn mở, `MainActivity` vẫn phải thực thi session gate. `MainActivity` và resources là phần project tích hợp.

### Khai báo receiver

```xml
<receiver
    android:name=".NotebookStatusWidgetReceiver"
    android:exported="true">
    <intent-filter>
        <action
            android:name="android.appwidget.action.APPWIDGET_UPDATE" />
    </intent-filter>
    <meta-data
        android:name="android.appwidget.provider"
        android:resource="@xml/notebook_widget_info" />
</receiver>
```

Ví dụ `res/xml/notebook_widget_info.xml` cho home screen:

```xml
<appwidget-provider
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:minWidth="180dp"
    android:minHeight="80dp"
    android:initialLayout="@layout/glance_default_loading_layout"
    android:resizeMode="horizontal|vertical"
    android:widgetCategory="home_screen" />
```

**Không coi `widgetCategory="home_screen"` là bảo đảm tuyệt đối về mọi bề mặt host**, và không tự bật `keyguard` trên thiết bị chưa xác minh tính năng. Widget preview (`previewImage`/`previewLayout` hoặc generated preview) cũng chỉ dùng dữ liệu tổng hợp, không screenshot N01 thật.

## 21. Widget lifecycle, snapshot cũ và đổi tài khoản

Widget có thể còn trên launcher khi người dùng A logout, B login, app bị kill hoặc thiết bị reboot. Nếu widget từng hiển thị title N01 của A, snapshot có thể tồn tại trước khi app refresh.

**Phòng vệ tốt nhất:** widget luôn trung tính ngay từ lần render đầu tiên. Nếu sản phẩm cho phép một chế độ hiển thị số liệu có chủ đích, phải có khả năng refresh/ẩn và test host caching.

### Refresh các widget khi phiên đổi

```kotlin
import android.content.Context
import androidx.glance.appwidget.GlanceAppWidgetManager
import androidx.glance.appwidget.update

suspend fun refreshNotebookWidgets(context: Context) {
    val widget = NotebookStatusWidget()
    val ids = GlanceAppWidgetManager(context)
        .getGlanceIds(NotebookStatusWidget::class.java)

    ids.forEach { glanceId ->
        widget.update(context, glanceId)
    }
}
```

Hàm `update()` yêu cầu host cập nhật, **không có quyền xóa ảnh screenshot hoặc bản cache lịch sử của mọi launcher**. Sau logout/đổi account, dữ liệu nguồn của widget phải được thay bằng neutral state trước khi yêu cầu update.

### Hành động widget là đường vào chưa xác thực

Glance `actionStartActivity` chỉ mở Activity. Không coi việc bấm widget là proof rằng người dùng đã unlock hoặc có quyền N01. Nếu thêm nút “Đồng bộ ngay”, callback/Worker phải lấy token đúng owner command, không dùng token của account hiện active cho lệnh A theo mặc định.

## 22. Activity, Recents và màn hình chia sẻ: phòng thủ bổ sung

Ngay cả khi notification/widget an toàn, Activity Compose có thể chứa body N01 và được chụp trong Recents, screenshot hoặc screen recording.

### FLAG_SECURE khi threat model yêu cầu

```kotlin
import android.app.Activity
import android.view.WindowManager

fun Activity.enableSensitiveWindowProtection() {
    window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
}

fun Activity.disableSensitiveWindowProtection() {
    window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
}
```

Phải quản lý flag theo màn/vòng đời để tránh frame nhạy cảm hiện lúc chuyển màn. `FLAG_SECURE` có đánh đổi UX/accessibility và **không ngăn chụp ảnh bằng thiết bị khác**; nó không tự bảo vệ notification hoặc dữ liệu đã gửi tới widget host.

### Android 15+ content sensitivity

Ở API 35+, `View.setContentSensitivity` có thể đánh dấu view nhạy cảm để hệ thống che trong một số phiên screen sharing:

```kotlin
import android.os.Build
import android.view.View

fun markViewSensitive(view: View) {
    if (Build.VERSION.SDK_INT >= 35) {
        view.setContentSensitivity(
            View.CONTENT_SENSITIVITY_SENSITIVE
        )
    }
}
```

Nếu dùng Compose, có thể dùng modifier tương ứng **khi phiên bản Compose hỗ trợ**; cần xem API/mức tương thích của dự án. **Không thay** notification redaction bằng screen-share protection vì chúng áp dụng các bề mặt khác nhau.

Android 15 có các bảo vệ OTP/notification trong screen share, nhưng **không bảo đảm hệ thống tự nhận diện mọi body ghi chú là bí mật**. Giảm thiểu nội dung ở nguồn vẫn là thiết kế đúng.

## 23. Điều chỉnh thông báo bằng Android Settings

Người dùng có thể tắt toàn bộ notification, tắt riêng channel, ẩn nội dung lockscreen hoặc cho phép hiển thị chi tiết theo lựa chọn của thiết bị.

App nên tôn trọng quyền kiểm soát này và có thể mở Android Settings:

```kotlin
import android.content.Context
import android.content.Intent
import android.provider.Settings

fun openNotebookNotificationSettings(context: Context) {
    val intent = Intent(
        Settings.ACTION_APP_NOTIFICATION_SETTINGS
    ).apply {
        putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
    context.startActivity(intent)
}
```

Trong production, bắt ngoại lệ và có fallback khi Activity Settings không tồn tại trên OEM cụ thể. **Mở màn Settings không đồng nghĩa user đã thay đổi cấu hình**.

Work profile hoặc thiết bị quản lý doanh nghiệp có thể áp policy mạnh hơn. Không dùng cách tạo channel mới hoặc `setLockscreenVisibility()` để cưỡng ép hiển thị dữ liệu riêng tư trái cài đặt/chính sách hệ thống.

## 24. Thiết bị đeo, notification listener và chia sẻ màn hình

Màn hình khóa của điện thoại **không phải nơi duy nhất notification có thể xuất hiện**:

- Đồng hồ/thiết bị đeo có thể mirror notification.
- Notification listener/assistant được người dùng cấp quyền có thể xử lý thông tin theo policy hệ thống.
- Người dùng có thể chụp màn hình hoặc ghi màn hình.
- Android 15+ có bảo vệ riêng cho OTP và screen-sharing trong những trường hợp được hỗ trợ.
- Launcher/widget host có thể giữ bitmap preview từ trước.

**Không dựa vào một flag để hứa tất cả các bề mặt ngoài app đều không xem được**. Khi không cần, không truyền title/body vào notification từ đầu. Nếu ứng dụng cung cấp tính năng đọc nội dung từ notification trên wearable, phải thiết kế policy riêng có consent, dữ liệu tối thiểu và test thật trên thiết bị đích.

## 25. UI/UX: giữ thông báo hữu ích mà không tiết lộ dữ liệu

Cấu trúc tốt có thể gồm:

| Sự kiện | Notification an toàn | Sau khi người dùng mở app và có quyền |
| --- | --- | --- |
| Sync thành công N01 | “Sổ tay: Đã hoàn tất đồng bộ” | Xem chi tiết trong Room |
| Sync conflict N01 | “Sổ tay: Có mục cần kiểm tra” | Màn đối chiếu base/local/server |
| Phiên A hết hạn | “Mở sổ tay để tiếp tục” | Đăng nhập lại A |
| Được chia sẻ N01 | “Sổ tay có lời mời mới” | Xác minh grant rồi hiển thị |
| Lỗi attachment | “Có mục cần xử lý” | Màn chọn lại tệp |
| Nhiều thao tác sync | “Sổ tay có cập nhật” | Danh sách trạng thái thực tế |

Đừng dùng preview notification để hiển thị ghi chú trước khi user cho phép, rồi hy vọng khóa màn hình che đúng. Càng nhạy cảm, càng nên **tách hoàn toàn thông điệp thông báo khỏi dữ liệu nghiệp vụ**. Người dùng vẫn có thể mở app để xem chi tiết khi đủ quyền.


## 26. Unit test: kiểm nội dung thông báo theo allowlist

Khi `publicSafeText()` chỉ nhận enum và tạo thông điệp cố định, có thể test đường format mà không phải gửi notification lên hệ điều hành:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SafeNotebookNotificationTest {
    private val sensitiveMarkers = listOf(
        "Lịch hẹn khám cá nhân",
        "Thời gian, địa điểm và ghi chú riêng",
        "ket-qua-xet-nghiem.pdf",
        "FAKE-ACCESS-TOKEN"
    )

    @Test
    fun allNotificationEventsExcludeSensitiveMarkers() {
        NotebookNotificationEvent.entries.forEach { event ->
            val text = publicSafeText(event)
            val combined = text.title + "\n" + text.body

            sensitiveMarkers.forEach { marker ->
                assertFalse(combined.contains(marker))
            }
            assertTrue(text.title.isNotBlank())
            assertTrue(text.body.isNotBlank())
        }
    }
}
```

Test này chỉ chứng minh **formatter cụ thể** không chứa các marker đã chọn; một developer vẫn có thể gọi NotificationCompat.Builder trực tiếp ở nhánh khác. Cần rà tất cả chỗ tạo notification và kiểm bản Notification thực tế.

### Fake notifier kiểm đúng mốc ACK

```kotlin
class RecordingNotifier : NotebookNotifier {
    val published = mutableListOf<NotebookNotificationEvent>()

    override fun publish(event: NotebookNotificationEvent) {
        published.add(event)
    }

    override fun cancelSync() {
        published.clear()
    }
}
```

Đặt các ca kiểm thử:

- Local save thành công, command PENDING → **không** phát SYNC_FINISHED.
- Worker nhận 503/timeout → không phát SYNC_FINISHED; dữ liệu vẫn ở Room.
- Server ACK hợp lệ được commit → có thể phát SYNC_FINISHED theo policy.
- 412 version conflict → chỉ phát SYNC_NEEDS_ATTENTION nếu người dùng cho phép.
- 401 phiên A hết hạn → không phát nội dung riêng tư của A cho màn B.
- Worker `Result.success()` vì đã park lệnh chờ auth → vẫn **không** báo sync thành công.

## 27. Instrumentation test: kiểm Notification đã build

Dùng Android instrumentation để kiểm `visibility`, `publicVersion` và các trường text. Ví dụ với API 26+:

```kotlin
import android.app.Notification
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookNotificationBuildTest {

    @Test
    fun privateEventHasRedactedPublicVersion() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        createSyncChannel(context)
        val pending = openNotebookPendingIntent(context)
        val notification = buildSafeSyncNotification(
            context,
            NotebookNotificationEvent.SYNC_NEEDS_ATTENTION,
            pending
        )

        assertEquals(
            Notification.VISIBILITY_PRIVATE,
            notification.visibility
        )

        val publicPart = notification.publicVersion
        assertNotNull(publicPart)

        val fullTitle = notification.extras
            .getCharSequence(Notification.EXTRA_TITLE)
            .orEmpty().toString()
        val fullText = notification.extras
            .getCharSequence(Notification.EXTRA_TEXT)
            .orEmpty().toString()
        val publicTitle = publicPart!!.extras
            .getCharSequence(Notification.EXTRA_TITLE)
            .orEmpty().toString()
        val publicText = publicPart.extras
            .getCharSequence(Notification.EXTRA_TEXT)
            .orEmpty().toString()

        val all = listOf(
            fullTitle, fullText, publicTitle, publicText
        ).joinToString(" ")

        assertFalse(all.contains("Lịch hẹn khám cá nhân"))
        assertFalse(all.contains("ket-qua-xet-nghiem.pdf"))
        assertFalse(all.contains("FAKE-ACCESS-TOKEN"))
    }
}
```

**Giới hạn:** kiểm `Notification` object **chưa** chứng minh lockscreen/SystemUI của mọi thiết bị render giống nhau. Bổ sung test bigText, subText, actions, group summary, custom RemoteViews, icon và behavior thật khi thiết bị khóa.

Trong project thật, `R.drawable.ic_stat_note`, `MainActivity` và các dependency AndroidX cần tồn tại; snippet chỉ là mã hướng dẫn, chưa được chạy Gradle trong STEP 4.

## 28. Ma trận kiểm thử màn hình khóa trên thiết bị

Dùng ghi chú **giả** N01 với marker dễ nhận:

```text
TITLE  = PRIVATE-LOCKSCREEN-TITLE-TEST
BODY   = PRIVATE-LOCKSCREEN-BODY-TEST
FILE   = PRIVATE-ATTACHMENT-TEST.pdf
TOKEN  = FAKE-TOKEN-DO-NOT-USE
```

| Cấu hình | Thử nghiệm | Kỳ vọng |
| --- | --- | --- |
| Secure lockscreen có PIN | Gửi PRIVATE + public version | Không thấy các marker nhạy cảm |
| Secure lockscreen có PIN | Gửi SECRET | Notification được ẩn theo quy tắc secure lockscreen |
| Không đặt khóa an toàn | Gửi notification | Nội dung app vốn đã trung tính, không có marker |
| User bật “Hiện nội dung” | Gửi notification và khóa máy | Full text vẫn trung tính, không có note title |
| User tắt channel | Gọi notify | Không cưỡng ép hiển thị; sync vẫn thành công |
| Android 13+ từ chối POST_NOTIFICATIONS | Đồng bộ xong | Không crash, Room/outbox vẫn đúng |
| Notification được nhóm | Có 3 sự kiện | Group summary không lộ title/body |
| User mở notification khi đang khóa | Chạm PendingIntent | Đi vào session/app-lock gate |
| A logout → B login | Chạm notification cũ | Không mở dữ liệu A ở phiên B |
| Worker còn pending vì 503 | Hoàn thành lượt work | Không thông báo “Đã đồng bộ” giả |
| Có wearable/companion | Mirror notification | Chỉ có thông điệp tổng quát |
| Đang screen sharing | Gửi notification | Kiểm public version và nội dung generic |
| Work profile có policy khóa | Gửi notification | Không vượt chính sách quản trị |

Một screenshot trên một emulator chỉ là bằng chứng cho **thiết bị/cấu hình đó**. Nên ghi Android version, target SDK, model/OEM, trạng thái khóa, quyền notification, channel settings và bước thực hiện để đối chiếu lần sau.

## 29. Ma trận kiểm thử Glance widget và account switch

Widget không có `VISIBILITY_PRIVATE`, vì vậy test dựa trên **nội dung thực được host render** và đường mở Activity.

| Tình huống | Kỳ vọng |
| --- | --- |
| App SignedOut, thêm widget | Chỉ thấy “Mở sổ tay” |
| A có N01 riêng tư trong Room | Widget không hiển thị title/body |
| A sửa N01 offline | Widget không tự copy nội dung vào RemoteViews |
| A logout | Widget vẫn trung tính |
| B login | Widget không hiện text/avatar của A |
| App bị kill hoặc reboot | Không khôi phục title N01 vào widget |
| Host có widget preview | Preview chỉ chứa text/image giả trung tính |
| Host đặt widget trên keyguard nếu có hỗ trợ | Không lộ N01 |
| Nhấn “Mở sổ tay” khi chưa đăng nhập | Hiện sign-in gate |
| Nhấn widget khi token hết hạn | Không mở Room body trước auth |
| Host chậm refresh | Snapshot cũ vẫn trung tính |
| Bị thu hồi share N01 | Widget tap không vượt backend/Repository gate |

Một fake widget state hoặc Compose Preview chưa chứng minh launcher thực không lưu bitmap cũ. Cần test trên host thực. Widget luôn trung tính từ đầu giúp giảm rủi ro dù cập nhật bị chậm.

## 30. Bài thực hành: bảo vệ N01 khi màn hình khóa

### Dữ kiện ban đầu

| Mục | Giá trị |
| --- | --- |
| Tài khoản | **A**, đã đăng nhập |
| Note | **N01** |
| Title | **“Lịch hẹn khám cá nhân”** |
| Body | **“Thời gian, địa điểm và ghi chú riêng…”** |
| Attachment | **“ket-qua-xet-nghiem.pdf”** |
| Room/outbox | Note lưu local, một lệnh **PENDING** |
| Backend | Có thể ACK khi có mạng |
| Notification channel | `notes_sync` |
| Widget | Glance widget “Mở sổ tay” |
| Privacy policy | Notification/widget không công bố title/body/attachment; mở note cần session và quyền |

**Các câu A–L độc lập**, mỗi câu bắt đầu từ dữ kiện này trừ khi câu mô tả trình tự riêng. Không cộng dồn logout, quyền hoặc ACK giữa các câu.

### Câu A — PUBLIC và thông tin riêng tư

Developer đặt notification title/body bằng đúng N01 và `VISIBILITY_PUBLIC`. Có đáp ứng yêu cầu không? Cách sửa?

### Câu B — PRIVATE nhưng title nhạy cảm

Developer đặt PRIVATE nhưng giữ title “Lịch hẹn khám cá nhân” trong `setContentTitle()`. Có bảo đảm title không xuất hiện trên mọi bề mặt không?

### Câu C — public version

Full notification ghi “Đồng bộ xong”; public replacement “Có cập nhật trong sổ tay”. Tại sao cần public version? Có được đặt body N01 trong public replacement không?

### Câu D — SECRET

Một notification cần ẩn cả sự hiện diện trên secure lockscreen. Giá trị nào phù hợp? Có được đưa token vào full notification nếu đã dùng SECRET không?

### Câu E — thiếu quyền POST_NOTIFICATIONS

Android 13+, người dùng từ chối quyền. Người dùng vẫn lưu N01 vào Room khi offline. App có được làm local save thất bại chỉ vì không gửi được notification không?

### Câu F — Worker gặp 503

Worker gửi N01 rồi nhận 503. Có được thông báo “N01: Lịch hẹn khám cá nhân lỗi…” kèm JSON payload không? Đã SYNCED chưa?

### Câu G — PendingIntent

Notification chứa ID N01, người dùng chạm khi chưa hoàn tất bước mở khóa ứng dụng. Có được mở thẳng body N01 không?

### Câu H — logout A, login B

Notification cũ của A còn tồn tại, B bấm mở. Cần kiểm gì để B không đọc nội dung A?

### Câu I — widget có body

Widget dùng `Text(note.body)` nhưng notification đã set PRIVATE. Widget có tự được che không?

### Câu J — widget snapshot

Widget từng có title N01. Sau A logout, app yêu cầu refresh nhưng launcher chưa cập nhật. Có bảo đảm nội dung cũ chưa từng lộ không? Giải pháp tốt hơn?

### Câu K — Recents và screenshot

Notification trung tính, nhưng Compose Activity hiển thị N01 và Recents có ảnh thu nhỏ. Cách giảm rủi ro? Có ngăn được mọi camera ngoài không?

### Câu L — kiểm thử

Unit test chỉ assert visibility == PRIVATE. Đã đủ bằng chứng chưa? Các tầng kiểm thử cần thêm?

## 31. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Không đạt**. PUBLIC cho phép công bố nội dung. Giảm text thành thông điệp chung, dùng PRIVATE + public version hoặc SECRET theo chính sách. |
| **B** | **Không bảo đảm**. Các bề mặt hiển thị và cài đặt có thể khác. Không nhúng title nhạy cảm vào notification theo policy bài học. |
| **C** | Bản public thay thế phần nội dung khi hệ thống cần che chi tiết; không bao giờ copy N01 body/tên attachment vào đó. |
| **D** | `VISIBILITY_SECRET` phù hợp để ẩn trên secure lockscreen theo hệ thống. Tuyệt đối không đưa token vào notification. |
| **E** | **Không.** Quyền notification độc lập giao dịch Room/outbox. Vẫn lưu và sync, chỉ không hiện thông báo. |
| **F** | Không đưa title/payload. Dùng “Sổ tay có mục cần xử lý”; command chưa ACK nên chưa SYNCED. |
| **G** | Không. `PendingIntent` không chứng minh session/unlock/quyền; phải qua gate. |
| **H** | Hủy notification A theo policy, invalidate session generation, kiểm account/owner tại điểm mở, không dùng token A/B sai cho note. |
| **I** | **Không.** Widget không kế thừa notification visibility, cần policy riêng. |
| **J** | **Không** xóa được ảnh đã hiện. Thiết kế widget luôn trung tính từ đầu, refresh chỉ bổ sung. |
| **K** | Cân nhắc `FLAG_SECURE` và API 35 content sensitivity cho màn nhạy cảm. Không ngăn camera bên ngoài chụp ảnh. |
| **L** | **Chưa đủ**. Test full/public fields, group, PendingIntent, widget, logout, permission, thiết bị khóa và screen sharing thật. |

### Bài tập lập trình

1. Định nghĩa enum sự kiện chẩn đoán thông báo không có field note title/body.
2. Dựng NotificationCompat PRIVATE + public replacement.
3. Test tất cả event không chứa marker N01 giả.
4. Test Notification object (visibility, publicVersion, extras).
5. Tạo channel trung tính và xử lý POST_NOTIFICATIONS Android 13+.
6. PendingIntent immutable mở MainActivity; không truyền token/body.
7. Gate theo session + unlock + quyền note; test A → B.
8. Glance widget trung tính với actionStartActivity.
9. Khi logout hủy/cập nhật notification/widget; chống response Worker A đến muộn.
10. Test trên thiết bị có khóa và cấu hình notification khác nhau.

**Tiêu chí đạt:** title, body, attachment, token N01 không hiện trên lockscreen/notification/widget hoặc trong màn chưa được xác thực, trong khi Room/WorkManager vẫn giữ đúng dữ liệu người dùng.

## 32. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Khắc phục |
| --- | --- | --- |
| PUBLIC để thông báo dễ thấy | Lộ nội dung | PRIVATE/SECRET phù hợp, thông điệp trung tính |
| PRIVATE nhưng title là note.title | Lộ metadata | Không lấy title từ ghi chú |
| Public version sao chép full content | Không hề redact | Xây bản thay thế riêng |
| Chỉ kiểm contentText | Lộ qua bigText, subText, icon, group | Audit mọi trường Notification |
| Gửi token/note trong extras | Bí mật tồn tại ngoài phạm vi | Chỉ đích tối thiểu, gate khi mở |
| FLAG_MUTABLE vô cớ | PendingIntent dễ bị điều chỉnh hơn | IMMUTABLE cho mở app đơn thuần |
| Notification action ghi Room khi chưa auth | Tác vụ sai người | Kiểm session/owner/role |
| Dùng notification permission làm điều kiện save | Offline-first bị phá | Room transaction độc lập notification |
| Worker success nghĩa là server ACK | Có thể chỉ park command | Xác minh ACK trước SYNC_FINISHED |
| Group summary chứa title N01 | Rò rỉ dù notification con private | Summary cũng generic |
| Channel đặt theo email | Lộ trong Settings | Channel name cố định |
| Widget dùng Text(note.body) | Launcher/host lộ nội dung | Widget trung tính |
| Tưởng widget kế thừa PRIVATE | Che sai bề mặt | Policy widget riêng |
| Refresh widget mới nghĩ đến privacy | Snapshot cũ đã lộ | Không render dữ liệu bí mật từ đầu |
| Tap widget mở thẳng note | Bypass gate | Mở Activity và xác thực |
| FLAG_SECURE xem là phép màu | Không bảo vệ mọi kênh | Phòng thủ nhiều lớp |
| Tin Android tự phát hiện note nhạy cảm | Có thể không redact | Giảm dữ liệu ngay tại nguồn |
| A logout vẫn giữ thông báo A | Dễ nhầm tài khoản | Cancel và session generation |
| Chỉ test emulator không khóa | Bỏ sót behavior secure lockscreen | Ma trận thiết bị thực |
| Log toàn Notification có raw data | Rò rỉ qua diagnostics | Event enum, không raw text |

## 33. Checklist nghiệm thu

- [ ] Phân loại riêng title/body/attachment/token/metadata.
- [ ] Không có dữ liệu N01 trong full hoặc public notification.
- [ ] PRIVATE + public replacement hoặc SECRET được chọn đúng policy.
- [ ] Kiểm các trường title, body, bigText, subText, icons, actions, group summary.
- [ ] Channel name và notification tags không chứa thông tin nhạy cảm.
- [ ] Tôn trọng tùy chọn hệ thống/người dùng, không reset channel.
- [ ] Android 13+ xử lý POST_NOTIFICATIONS đúng, không ảnh hưởng local save.
- [ ] WorkManager chỉ thông báo thành công sau ACK và Room commit.
- [ ] Notification action/Receiver không ghi dữ liệu khi chưa kiểm quyền.
- [ ] PendingIntent dùng explicit Activity, IMMUTABLE khi không cần mutable.
- [ ] Không có password/token/note body trong Intent extras.
- [ ] Session gate, app unlock và quyền note kiểm tại thời điểm mở.
- [ ] Khi A logout/B login, UI, notification và worker không lẫn dữ liệu.
- [ ] Widget Glance trung tính, không lấy note title/body từ Room.
- [ ] Widget preview không dùng screenshot dữ liệu thật.
- [ ] Widget tap dẫn tới Activity có gate.
- [ ] Widget update khi phiên đổi, nhưng không hứa xóa mọi snapshot cũ.
- [ ] Đánh giá FLAG_SECURE/API 35 content sensitivity cho màn đặc biệt nhạy cảm.
- [ ] Test secure lockscreen, không khóa, user cho phép hiện content, channel off.
- [ ] Test permission denied, WorkManager 503 và logout/account switch.
- [ ] Test widget host, wearable và screen sharing nếu ứng dụng hỗ trợ.
- [ ] Test bằng dữ liệu giả, không lưu token/nghiệp vụ thật trong CI.
- [ ] Chuỗi UI thông báo/widget dùng resources và có accessibility.
- [ ] Báo cáo kết quả theo Android version/OEM/cấu hình đã thử.
- [ ] Không hứa bảo vệ khỏi camera ngoài hoặc bản sao đã tải.

## 34. Ghi nhớ

- **Bảo vệ màn hình khóa bắt đầu bằng việc không đưa dữ liệu nhạy cảm vào notification/widget**; visibility chỉ là lớp thứ hai.
- **PUBLIC** có thể hiện đầy đủ; **PRIVATE** che nội dung trong bối cảnh hỗ trợ và dùng public replacement; **SECRET** yêu cầu ẩn trên secure lockscreen.
- **Title và attachment name cũng nhạy cảm**, không chỉ body.
- **Channel và cài đặt người dùng** ảnh hưởng hiển thị; app không nên cố cưỡng ép.
- **PendingIntent/Widget action không phải giấy phép đọc note**: cần session/unlock/owner/grant ở MainActivity/Repository.
- **Room và WorkManager lưu/sync dữ liệu thật**, còn notification chỉ phản ánh sự kiện tổng quát tại mốc đã được xác nhận.
- **Widget không kế thừa VISIBILITY_PRIVATE** và có thể được host cache, nên hiển thị trung tính ngay từ đầu.
- **Logout A → login B** phải vô hiệu hóa đường mở/hiển thị cũ, không dùng nhầm token hoặc state.
- **FLAG_SECURE và API 35 content sensitivity** là phòng vệ bổ sung, không xóa các bản sao đã bị ghi hoặc chụp.
- **Test trên màn hình khóa thật** cần thiết; kiểm một flag bằng unit test không đủ.

### Tài liệu tham khảo

- [Android Developers — Create a notification](https://developer.android.com/develop/ui/compose/notifications/create-notification): NotificationCompat, visibility và public version.
- [Android Developers — Notifications on lock screen](https://developer.android.com/design/ui/mobile/guides/home-screen/notifications): các mức nội dung nhạy cảm.
- [Android Developers — Notification API](https://developer.android.com/reference/android/app/Notification): ý nghĩa PUBLIC/PRIVATE/SECRET.
- [Android Developers — NotificationCompat.Builder](https://developer.android.com/reference/kotlin/androidx/core/app/NotificationCompat.Builder): setVisibility và setPublicVersion.
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels): tạo channel và cài đặt người dùng.
- [Android Developers — Runtime notification permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): POST_NOTIFICATIONS Android 13+.
- [Android Developers — Create a Glance app widget](https://developer.android.com/develop/ui/compose/glance/create-app-widget): widget receiver, layout/preview và provideGlance.
- [Android Developers — Glance user interaction](https://developer.android.com/develop/ui/compose/glance/user-interaction): actionStartActivity và widget actions.
- [Android Developers — Android 15 behavior changes](https://developer.android.com/about/versions/15/behavior-changes-all): screen share, OTP protections.
- [Android Developers — View content sensitivity](https://developer.android.com/reference/android/view/View): API 35 setContentSensitivity.
- [Android Developers — WindowManager.LayoutParams](https://developer.android.com/reference/android/view/WindowManager.LayoutParams): FLAG_SECURE.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background sync.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-tips): giảm rò rỉ dữ liệu từ ứng dụng.
