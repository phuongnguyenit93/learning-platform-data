# Xin quyền thông báo đúng lúc và xử lý khi bị từ chối

## Mục tiêu học tập

Trong chương **Thông báo và widget** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**, bài này tập trung vào việc xin quyền hiển thị thông báo **đúng ngữ cảnh** và xử lý **tôn trọng quyết định từ chối**. Ứng dụng Sổ tay học tập dùng **ViewModel**, **Room**, **WorkManager** và có thể hoạt động khi mất mạng; vì vậy việc không được phép hiển thị notification **không được làm mất nhắc học, bản nháp hay công việc đồng bộ**.

Sau bài học, bạn sẽ:

1. Hiểu khác nhau giữa **quyền runtime `POST_NOTIFICATIONS`** trên Android 13+, **bật/tắt thông báo toàn ứng dụng**, và **trạng thái từng NotificationChannel** từ Android 8.0.
2. Biết thời điểm xin quyền có ý nghĩa: người dùng vừa bật nhắc học hoặc đăng ký nhận thông báo, sau khi hiểu lợi ích cụ thể; **không tự bật hộ họ**.
3. Khai báo manifest, tạo channel và sử dụng `rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission())` trong Compose.
4. Hiểu `shouldShowRequestPermissionRationale()` và vì sao **giá trị false không đủ để khẳng định “bị từ chối vĩnh viễn”**.
5. Thiết kế giao diện khi người dùng **Đồng ý**, **Từ chối**, **vuốt bỏ hộp thoại**, vô hiệu hóa thông báo trong Settings hoặc tắt riêng channel.
6. Chỉ đăng thông báo khi app và channel đang cho phép; xử lý trạng thái thay đổi giữa lúc kiểm tra và gọi `notify()`.
7. Đưa người dùng tới **cài đặt thông báo của ứng dụng/kênh** bằng hành động rõ ràng, không cưỡng ép.
8. Giữ **ý định bật nhắc học** độc lập với **khả năng hệ thống cho phép đẩy thông báo**, lưu trong DataStore/Room để khôi phục màn hình.
9. Gắn thông báo với **WorkManager**, xử lý offline, process death, giới hạn lịch nền và giao diện dự phòng trong ứng dụng.
10. Kiểm thử trên Android 12L/13+, fresh install, upgrade, permission denied, channel blocked, đổi tài khoản và truy cập notification trên màn hình khóa.
11. Phân biệt notification và widget: widget có vòng đời/cơ chế riêng, **không cần `POST_NOTIFICATIONS` chỉ để hiển thị nội dung trên màn hình chính**.
12. Giải bài thực hành có dữ kiện cụ thể và tự đối chiếu đáp án.

**Tình huống xuyên suốt:** người học muốn Sổ tay nhắc họ ôn Kotlin vào lúc 20:00 mỗi ngày. Họ vào màn hình **Cài đặt → Nhắc học**, bật tính năng và chọn giờ. Ứng dụng chỉ có thể hiện notification nếu hệ thống cho phép, nhưng phải luôn lưu được lịch nhắc và tiếp tục hiển thị việc cần làm trong app khi notification bị tắt.

> **Phạm vi:** ví dụ minh họa chủ yếu cho ứng dụng **targetSdk 33 trở lên**, **compileSdk 33 trở lên**, dùng Jetpack Compose/AndroidX Activity APIs. Android có thể thay đổi quyền và các ngoại lệ tùy phiên bản/hình thức thông báo. Không áp dụng ngoại lệ dành cho media sessions hoặc self-managed calls để né quyền cho nhắc học thông thường.

---

## 1. Ba “công tắc” quyết định thông báo có hiện hay không

### 1.1. Mô hình tư duy

Đừng chỉ hỏi “đã cấp quyền chưa?” vì Android có nhiều tầng:

~~~mermaid
flowchart TD
    Trigger[Đến lúc nhắc học] --> Want{Người dùng muốn bật nhắc học?}
    Want -->|Không| Local[Chỉ ghi sự kiện theo policy]
    Want -->|Có| API{Android 13+?}
    API -->|Có| Perm{POST_NOTIFICATIONS được cấp?}
    API -->|Không| App{Thông báo app được bật?}
    Perm -->|Không| Fallback[Không post, hiển thị trong app]
    Perm -->|Có| App
    App -->|Không| Fallback
    App -->|Có| Channel{Channel reminders đã bật?}
    Channel -->|Không| Fallback
    Channel -->|Có| Notify[NotificationManager.notify]
    Notify --> Open[Chạm mở đúng ghi chú/lịch nhắc]
~~~

Trong ví dụ, điều kiện để thử phát thông báo là:

\[
\text{Có thể phát} =
\text{Người dùng muốn nhắc}
\land \text{Quyền runtime hợp lệ}
\land \text{Thông báo app bật}
\land \text{Kênh nhắc học bật}.
\]

Đây là **điều kiện phía app để quyết định có nên gọi `notify()`**. Ngay cả khi tất cả đều đúng, hệ thống vẫn có thể điều chỉnh cách hiển thị bởi Do Not Disturb, chế độ tiết kiệm pin, chế độ tập trung, lịch chạy nền, cài đặt OEM và các quy tắc chính sách. **Không hứa notification chắc chắn bật lên đúng giây mong muốn.**

### 1.2. Phân biệt từng tầng

| Tầng | Chủ thể quản lý | Kiểm tra/phản ứng |
|---|---|---|
| Người dùng bật tính năng trong Sổ tay | Cài đặt của app | DataStore/Room: `remindersWanted` |
| Runtime permission `POST_NOTIFICATIONS` | Android 13+ | `ContextCompat.checkSelfPermission` |
| App notifications enabled | Android/system settings | `NotificationManagerCompat.areNotificationsEnabled()` |
| Channel “Nhắc học” | Android 8.0+ | `NotificationChannel.importance != IMPORTANCE_NONE` |
| Lịch gửi reminder | WorkManager/Alarm scheduling | Work state, constraints, OS scheduling |
| Hiển thị banner/âm thanh/lock screen | Channel/DND/system/user choices | Tôn trọng channel, không cố override |

Một kênh có thể bật nhưng **không hiện heads-up banner** vì mức importance thấp, DND hoặc lựa chọn người dùng. Đừng coi việc không xuất hiện banner là chắc chắn chưa được cấp `POST_NOTIFICATIONS`.

### 1.3. Ma trận Android version

| Phiên bản | Đặc điểm thông báo |
|---|---|
| Android 7.1 (API 25) trở xuống | Không có NotificationChannel; không có `POST_NOTIFICATIONS` runtime như Android 13 |
| Android 8–12L (API 26–32) | NotificationChannel bắt buộc khi post trên API 26+; người dùng có thể tắt thông báo ở app/channel |
| Android 13+ (API 33+) | Có runtime permission `android.permission.POST_NOTIFICATIONS` cho phần lớn thông báo thông thường, ngoài cài đặt app/channel |
| Android 13+ với app targetSdk 33+ | App kiểm soát **khi nào** gọi request permission theo flow của mình |
| Android 13+ với app targetSdk ≤32 | Hệ thống có thể quyết định thời điểm nhắc quyền dựa trên Activity/channel; không có cùng mức kiểm soát trải nghiệm |

**Lưu ý Android 13:** với ứng dụng mới cài, notification thông thường mặc định **không được hiển thị** cho tới khi được người dùng cho phép. Khi **nâng cấp thiết bị lên Android 13**, có trường hợp app đủ điều kiện được **pre-grant**, và lựa chọn tắt thông báo trước đó được giữ. Đừng giả định mọi người dùng Android 13 đều thấy dialog lần đầu.

### 1.4. Foreground services có phải ngoại lệ?

Ứng dụng không cần `POST_NOTIFICATIONS` **chỉ để khởi chạy foreground service**, nhưng foreground service vẫn có những yêu cầu thông báo riêng. Khi người dùng từ chối quyền, một số thông tin foreground service có thể xuất hiện ở Task Manager của hệ thống nhưng không hiện như notification thường trong drawer. **Không dùng foreground service để lách quyết định từ chối thông báo nhắc học.** Những ngoại lệ giới hạn cho media sessions hoặc self-managed calls không áp dụng cho nhắc ôn Kotlin.

Widget là thành phần màn hình chính, **không tự động trở thành thông báo**. Một widget có thể vẫn hiển thị danh sách bài ôn ngay cả khi notification bị tắt; chỉ khi app muốn *đăng notification* từ widget action thì mới cần tuân thủ các quy tắc tương ứng.

---

## 2. “Đúng lúc” nghĩa là người học hiểu mình đang bật cái gì

### 2.1. Đừng xin ngay khi app khởi động

Flow kém:

~~~text
Lần đầu mở app
  → Chưa biết Sổ tay là gì
  → System dialog "Allow notifications?"
  → Người dùng nhấn Don't allow
  → Mất cơ hội giải thích tính năng
~~~

Flow phù hợp hơn:

~~~text
Người học mở Cài đặt → Nhắc học
  → Chọn "Nhắc tôi ôn tập lúc 20:00"
  → Ứng dụng giải thích: "Sổ tay sẽ gửi lời nhắc
     mỗi ngày để bạn quay lại các ghi chú chưa ôn"
  → Nút "Bật lời nhắc"
  → Kiểm tra quyền & channel
  → Chỉ khi cần và còn phù hợp: gọi system dialog
  → Theo kết quả: Enabled / In-app-only / Settings help
~~~

Tại sao tốt hơn? Người dùng hiểu **thông báo gì, tần suất nào, vì sao nhận**, thay vì một popup chung chung không có ngữ cảnh.

### 2.2. Nguyên tắc UX

1. Xin quyền gắn với **hành động chủ động** của người học.
2. Có lời giải thích cụ thể và ngắn: nhắc ôn lúc mấy giờ, loại notification nào.
3. Cho phép **Bỏ qua/Để sau**; chức năng xem/sửa ghi chú vẫn dùng được.
4. Không hiển thị dialog liên tục mỗi lần app mở, mỗi lần Compose recompose hoặc Worker chạy.
5. Không dùng nút/giọng điệu gây hiểu nhầm rằng phải cấp quyền mới được sử dụng Sổ tay.
6. Khi từ chối, nêu lựa chọn **xem nhắc trong ứng dụng** và đường dẫn cài đặt khi người dùng chủ động muốn bật lại.
7. Khi trạng thái thay đổi ở Settings, đọc lại quyền lúc quay về; **không mặc định người dùng vừa bật**.
8. Không gắn quyết định xin quyền với hành vi theo dõi/analytics không liên quan.

### 2.3. Mô hình dữ liệu nên tách ý định và khả năng gửi

~~~kotlin
data class ReminderPreferences(
    val remindersWanted: Boolean,
    val hour: Int,
    val minute: Int,
    val permissionRequestAttempted: Boolean
)

data class ReminderDeliveryStatus(
    val reminderConfigured: Boolean,
    val systemCanPost: Boolean,
    val explanation: String
)
~~~

- `remindersWanted`: người dùng muốn nhận nhắc ôn tập.
- `permissionRequestAttempted`: app đã **chủ động khởi tạo một lượt xin quyền**. Đây là **metadata UX**, không phải bằng chứng hệ thống đã hiện dialog hay người dùng bấm nút nào.
- `systemCanPost`: tính từ quyền hiện hành + app/channel settings, **không** lưu một boolean và tin mãi.
- `reminderConfigured` có thể vẫn đúng trong Room khi quyền bị tắt: lịch và bài ôn không được xóa.
- Khi bị từ chối, UI có thể nói **“Lịch nhắc đã lưu, thông báo đang tắt; xem trong ứng dụng”**.

### 2.4. Kịch bản đối lập

| Hành động | Có nên bật system permission dialog? |
|---|---|
| Mở app lần đầu, chưa dùng nhắc học | **Không**, chưa có ngữ cảnh |
| Mở danh sách ghi chú/đọc note | **Không** |
| Bật “Nhắc tôi lúc 20:00” | **Có thể**, nếu API 33+, quyền chưa cấp và điều kiện xin phù hợp |
| Notification đã được cấp & channel bật | **Không**, tiếp tục lưu cấu hình |
| Người dùng nhấn “Để sau” ở pre-prompt | **Không**, tôn trọng lựa chọn |
| Người dùng từ chối quyền trong dialog | **Không** tự hiện lại ngay |
| Người dùng tắt channel trong Settings | **Không** tự bật; đưa vào cài đặt channel khi họ chủ động |
| Worker chạy lúc 20:00 | **Không**; Worker không xin quyền runtime |
| Widget hiển thị danh sách bài học | **Không**, trừ hành động riêng cần notification |

---

## 3. Khai báo manifest và tạo NotificationChannel

### 3.1. Khai báo POST_NOTIFICATIONS

Trong `AndroidManifest.xml` của app dùng compileSdk 33+:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application
        ...>
        <!-- MainActivity và các thành phần khác -->
    </application>
</manifest>
~~~

**Khai báo permission không tự cấp quyền** trên Android 13+; vẫn phải đi qua quy trình xin quyền phù hợp. Ở Android 12L trở xuống, permission này không tạo dialog runtime `POST_NOTIFICATIONS` giống API 33+.

### 3.2. Tạo channel với ID ổn định

Ví dụ channel nhắc học:

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

object ReminderChannels {
    const val STUDY = "study_reminders"

    fun ensureCreated(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
            return
        }

        val manager = context.getSystemService(
            NotificationManager::class.java
        )

        val channel = NotificationChannel(
            STUDY,
            "Nhắc học",
            NotificationManager.IMPORTANCE_DEFAULT
        ).apply {
            description =
                "Lời nhắc ôn tập các ghi chú đã lên lịch"
        }

        manager.createNotificationChannel(channel)
    }
}
~~~

**Giải thích:**

- Channel có từ API 26. Với Android 8+, notification thiếu channel ID hợp lệ có thể không hiển thị.
- Gọi `createNotificationChannel` với ID đã tồn tại là thao tác có thể dùng để đảm bảo channel được tạo; **không** tự reset cài đặt mà người dùng đã thay đổi.
- Importance là quyết định ảnh hưởng mức độ gián đoạn. Nhắc học không nên chọn `IMPORTANCE_HIGH` chỉ để cưỡng ép banner.
- Sau khi tạo channel, ứng dụng **không thể tùy ý tăng importance** của channel mà người dùng đã cấu hình. Nếu họ tắt channel, phải tôn trọng lựa chọn.
- Dùng ID ổn định `study_reminders` qua các phiên bản; không tạo một channel mới ngẫu nhiên mỗi lần gửi để vượt thiết lập tắt.
- Nếu muốn hiển thị channel name/description theo ngôn ngữ, dùng `context.getString(R.string....)` trong app production, không hardcode như ví dụ giáo dục.

### 3.3. Tạo channel trước khi kiểm tra kênh

Trên API 26+, nếu `getNotificationChannel("study_reminders") == null`, chưa có channel. Luồng đúng:

~~~text
App startup / feature initialization:
    ReminderChannels.ensureCreated(context)

User opens Reminder settings:
    Read permission, app enabled, STUDY channel importance

User attempts "Enable":
    Request runtime permission if appropriate
    Then re-read current state
~~~

**Không** tạo channel với ID khác chỉ vì `study_reminders` đã bị người dùng đặt importance `NONE`.

---

## 4. Đọc trạng thái thực tế của quyền, ứng dụng và kênh

### 4.1. Một snapshot không chứa trạng thái kết luận giả

~~~kotlin
import android.Manifest
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

data class NotificationAccess(
    val runtimePermissionGranted: Boolean,
    val appNotificationsEnabled: Boolean,
    val reminderChannelExists: Boolean,
    val reminderChannelEnabled: Boolean
) {
    val canPostReminder: Boolean
        get() =
            runtimePermissionGranted &&
                appNotificationsEnabled &&
                reminderChannelExists &&
                reminderChannelEnabled
}

fun readNotificationAccess(
    context: Context
): NotificationAccess {
    val runtimeGranted =
        if (Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.TIRAMISU
        ) {
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
        } else {
            // Không có prompt runtime POST_NOTIFICATIONS.
            true
        }

    val globallyEnabled =
        NotificationManagerCompat.from(context)
            .areNotificationsEnabled()

    val (channelExists, channelEnabled) =
        if (Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.O
        ) {
            val manager = context.getSystemService(
                NotificationManager::class.java
            )
            val channel = manager.getNotificationChannel(
                ReminderChannels.STUDY
            )
            (channel != null) to
                (channel != null &&
                    channel.importance !=
                        NotificationManager.IMPORTANCE_NONE)
        } else {
            true to true
        }

    return NotificationAccess(
        runtimePermissionGranted = runtimeGranted,
        appNotificationsEnabled = globallyEnabled,
        reminderChannelExists = channelExists,
        reminderChannelEnabled = channelEnabled
    )
}
~~~

**Đọc mã:**

- API `< 33`: nhánh runtime permission coi là `true`, **không** có nghĩa app notifications chắc chắn đang bật; vẫn kiểm tra global state.
- API `>= 33`: `POST_NOTIFICATIONS` có thể được cấp/từ chối.
- `NotificationManagerCompat.areNotificationsEnabled()` phản ánh khả năng thông báo cấp ứng dụng, **không thay kiểm tra channel**.
- Nếu chưa tạo channel trên API 26+, `reminderChannelExists = false`, không tự kết luận “đã được phép đăng channel”.
- `IMPORTANCE_NONE` nghĩa người dùng đã tắt hoặc channel bị vô hiệu; không tự đổi bằng cách tạo lại channel.
- Snapshot chỉ đúng **tại thời điểm kiểm tra**; người dùng có thể đổi Settings ngay sau đó.

### 4.2. Phân loại lý do không thể đăng thông báo

| Trạng thái | Ví dụ | Trải nghiệm nên hiện |
|---|---|---|
| Runtime chưa cấp trên API 33+ | Fresh install | “Bật thông báo để nhận lời nhắc trên điện thoại” khi user chọn tính năng |
| App notifications bị tắt | User tắt ở Settings | “Thông báo của Sổ tay đang tắt trong hệ thống” + mở Settings |
| Channel không tồn tại | Bug/khởi tạo chưa xong | Đảm bảo tạo channel; không vội đổ lỗi cho user |
| Channel importance = NONE | User tắt riêng kênh Nhắc học | “Kênh Nhắc học đang tắt” + mở channel settings |
| Quyền + app + channel đều cho phép | Normal | Hiển thị “Thông báo đã bật” và kiểm tra lịch |
| Quyền có nhưng không thấy banner | Importance, DND, OEM, lịch nền | Không tự xin quyền lại; kiểm tra chính sách hiển thị/lịch |

### 4.3. Không dùng Permission check làm bảo đảm cuối cùng

Giữa hai lệnh:

~~~kotlin
val canPost = readNotificationAccess(context)
if (canPost.canPostReminder) {
    notificationManager.notify(id, notification)
}
~~~

người dùng có thể đã tắt thông báo trong Settings. Vì vậy cần xử lý trạng thái thay đổi, log an toàn nếu có lỗi bảo mật và **không xóa dữ liệu Reminder** chỉ vì việc hiển thị notification không thành công. Bài sẽ trình bày bộ gửi notification an toàn ở phần sau.

---

## 5. Xin quyền bằng Activity Result API trong Compose

### 5.1. Chỉ gọi launcher từ hành động người dùng

Trên Android 13+, dùng `ActivityResultContracts.RequestPermission()` thay cho lời gọi hệ thống cũ trong phần UI hiện đại. `rememberLauncherForActivityResult` quản lý kết quả theo vòng đời Activity/Compose, nhưng **không tự thay quyết định UX**.

~~~kotlin
import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable

@Composable
fun PermissionButtonExample(
    onPermissionResult: (Boolean) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission(),
        onResult = onPermissionResult
    )

    if (Build.VERSION.SDK_INT >=
        Build.VERSION_CODES.TIRAMISU
    ) {
        // Chỉ để minh họa một sự kiện click cụ thể.
        // Trong giao diện đầy đủ, đặt vào Button.onClick:
        // launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
    }
}
~~~

Không gọi:

~~~kotlin
// SAI: chạy ngay trong thân Composable.
// Mỗi recomposition có thể tạo hành vi xin quyền không mong muốn.
launcher.launch(Manifest.permission.POST_NOTIFICATIONS)
~~~

Cũng không gọi hệ thống xin quyền từ `CoroutineWorker`, `BroadcastReceiver` đang chạy nền, hoặc ngay khi repository phát hiện không được post notification. Quyền này gắn với Activity và **ngữ cảnh tương tác trực tiếp**.

### 5.2. Rationale là lời giải thích của app, không phải hộp thoại thay thế

`ActivityCompat.shouldShowRequestPermissionRationale(activity, permission)` có thể hỗ trợ quyết định nên giải thích vì sao tính năng cần quyền. Nhưng:

- `false` có thể là **chưa từng yêu cầu**, **trường hợp hệ thống không cho hiện lại dialog**, **chính sách quản trị thiết bị**, hoặc tình huống khác.
- Không suy ra `false == permanently denied`.
- `true` gợi ý nên giải thích trước khi request lại, **không ép user phải đồng ý**.
- Một biến `permissionRequestAttempted` lưu trong DataStore cho biết **app đã phát yêu cầu**, không cung cấp trạng thái quyền từ hệ thống.
- **Kết quả Boolean** từ Activity Result và **đọc lại permission** phải là nguồn thông tin khi cập nhật UI; dialog bị vuốt/đóng hoặc chính sách hệ thống có thể làm callback không tương ứng với một hành động “Từ chối” rõ ràng.

### 5.3. Lấy Activity từ Compose Context nếu muốn tính rationale

~~~kotlin
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import androidx.core.app.ActivityCompat
import android.Manifest

tailrec fun Context.findHostActivity(): Activity? =
    when (this) {
        is Activity -> this
        is ContextWrapper -> baseContext.findHostActivity()
        else -> null
    }

fun shouldExplainNotificationPermission(
    context: Context
): Boolean {
    val activity = context.findHostActivity()
        ?: return false

    return ActivityCompat.shouldShowRequestPermissionRationale(
        activity,
        Manifest.permission.POST_NOTIFICATIONS
    )
}
~~~

Hàm này chỉ nên được gọi cho luồng quyền runtime **API 33+** khi thực sự hữu ích. Nếu không tìm thấy Activity, đừng tự tạo Context/Activity giả; UI có thể dùng thông điệp giải thích chung và nút mở Settings.

### 5.4. Luồng trạng thái sau khi bấm “Bật lời nhắc”

~~~mermaid
stateDiagram-v2
    [*] --> ConfigOff: Chưa bật lịch nhắc
    ConfigOff --> WantReminder: User bấm Bật nhắc
    WantReminder --> Ready: Quyền/app/channel đều bật
    WantReminder --> Requestable: API 33+ chưa cấp
    WantReminder --> AppBlocked: App notifications tắt
    WantReminder --> ChannelBlocked: Channel bị tắt
    Requestable --> Requesting: User chọn Cho phép thông báo
    Requesting --> Ready: Cấp và recheck
    Requesting --> InAppOnly: Từ chối/không cấp
    InAppOnly --> Requestable: User chủ động thử lại
    InAppOnly --> SettingsHelp: User chủ động mở Settings
    AppBlocked --> SettingsHelp: Mở app Settings
    ChannelBlocked --> SettingsHelp: Mở channel Settings
    SettingsHelp --> Ready: Quay lại và state đã bật
    SettingsHelp --> InAppOnly: Quay lại vẫn tắt
    Ready --> InAppOnly: User đổi Settings sau đó
~~~

**Không nên tạo state `PERMANENTLY_DENIED` chỉ dựa trên `shouldShowRequestPermissionRationale()==false`.** Tốt hơn giữ state diễn đạt thực tế: `NotificationAccess` đang không cho post, đồng thời lưu số lần người dùng đã thử yêu cầu quyền để điều chỉnh thông điệp.

---

## 6. Giao diện Compose đầy đủ: giữ lịch ngay cả khi quyền không cấp

### 6.1. API giao diện

Màn hình sau nhận `remindersWanted` từ ViewModel và callback để lưu lựa chọn vào DataStore/Room. Tầng Compose **không** lưu token/ghi chú hay tự schedule WorkManager bên trong recomposition.

~~~kotlin
import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

@Composable
fun StudyReminderPermissionPanel(
    remindersWanted: Boolean,
    requestAttempted: Boolean,
    onSetRemindersWanted: (Boolean) -> Unit,
    onPermissionRequestStarted: () -> Unit,
    onPermissionResult: (Boolean) -> Unit
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current

    var access by remember(context) {
        mutableStateOf(readNotificationAccess(context))
    }

    // Người dùng có thể bật/tắt thông báo trong Settings,
    // rồi quay lại mà không tạo lại Compose screen.
    DisposableEffect(context, lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                ReminderChannels.ensureCreated(context)
                access = readNotificationAccess(context)
            }
        }

        lifecycleOwner.lifecycle.addObserver(observer)

        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
        }
    }

    val requestPermission =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            access = readNotificationAccess(context)
            onPermissionResult(granted)
        }

    val apiRequiresPermission =
        Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.TIRAMISU

    Column {
        Text("Nhắc tôi ôn tập lúc 20:00 mỗi ngày.")
        Spacer(modifier = Modifier.height(8.dp))

        if (!remindersWanted) {
            Button(
                onClick = { onSetRemindersWanted(true) }
            ) {
                Text("Bật lịch nhắc học")
            }
            Text(
                "Bạn có thể sử dụng lịch ôn tập trong " +
                    "Sổ tay ngay cả khi không bật thông báo."
            )
        } else {
            OutlinedButton(
                onClick = { onSetRemindersWanted(false) }
            ) {
                Text("Tắt lịch nhắc học")
            }

            if (access.canPostReminder) {
                Text("Thông báo nhắc học đang được cho phép.")
            } else {
                Text(
                    "Lịch ôn tập đã lưu trên thiết bị. " +
                        "Thông báo hệ thống hiện chưa bật."
                )

                when {
                    apiRequiresPermission &&
                        !access.runtimePermissionGranted -> {
                        if (
                            requestAttempted &&
                            shouldExplainNotificationPermission(
                                context
                            )
                        ) {
                            Text(
                                "Sổ tay chỉ cần quyền này để " +
                                    "nhắc bạn quay lại ôn tập."
                            )
                        }

                        Button(
                            onClick = {
                                // Ghi metadata UX: app đã phát
                                // một lượt yêu cầu, không giả
                                // định người dùng đã từ chối.
                                onPermissionRequestStarted()

                                requestPermission.launch(
                                    Manifest.permission
                                        .POST_NOTIFICATIONS
                                )
                            }
                        ) {
                            Text("Cho phép thông báo nhắc học")
                        }

                        if (requestAttempted) {
                            OutlinedButton(
                                onClick = {
                                    openAppNotificationSettings(
                                        context
                                    )
                                }
                            ) {
                                Text("Mở cài đặt thông báo")
                            }
                        }
                    }

                    !access.appNotificationsEnabled -> {
                        Text(
                            "Thông báo của ứng dụng đang tắt " +
                                "trong cài đặt thiết bị."
                        )
                        Button(
                            onClick = {
                                openAppNotificationSettings(
                                    context
                                )
                            }
                        ) {
                            Text("Mở cài đặt của Sổ tay")
                        }
                    }

                    !access.reminderChannelExists -> {
                        Text(
                            "Kênh Nhắc học chưa được tạo. " +
                                "Thử mở lại màn hình."
                        )
                    }

                    !access.reminderChannelEnabled -> {
                        Text(
                            "Kênh Nhắc học đã bị tắt trong " +
                                "cài đặt thông báo."
                        )
                        Button(
                            onClick = {
                                openStudyChannelSettings(context)
                            }
                        ) {
                            Text("Mở cài đặt kênh Nhắc học")
                        }
                    }
                }
            }
        }
    }
}
~~~

### 6.2. Những điều code đang đảm bảo

- **Không** xin quyền khi `StudyReminderPermissionPanel` xuất hiện lần đầu.
- Người dùng tự bấm **“Bật lịch nhắc học”** để lưu ý định trước.
- Nếu cần permission, có nút riêng **“Cho phép thông báo nhắc học”** sau lời giải thích.
- `rememberLauncherForActivityResult` chỉ `launch` từ một click rõ ràng.
- Sau callback, kiểm tra lại trạng thái hệ thống thay vì tin mỗi biến Boolean từ lần trước.
- Khi quay từ Settings qua `Lifecycle.Event.ON_RESUME`, kiểm tra lại app/channel permissions.
- Khi từ chối, `remindersWanted` không bị đặt về false một cách tùy tiện: lịch trong app vẫn có.
- Sau khi đã thử yêu cầu mà quyền vẫn chưa có, có tùy chọn **mở Settings**. Không khẳng định chắc chắn “đã từ chối vĩnh viễn”.
- Người dùng được phép tắt lịch, không phải chỉ bật thông báo.
- Nếu người dùng đã tắt channel, màn hình **không** tự tạo channel ID mới để обход qua Settings.

### 6.3. Ghi nhớ hai điểm cần hoàn thiện khi tích hợp

**Thứ nhất — state đầu vào**: `remindersWanted` và `requestAttempted` phải được ViewModel lấy từ repository và cập nhật khi callback lưu thay đổi thành công. Không giữ hai giá trị đó chỉ trong `remember` vì Activity/process có thể bị tái tạo. Nếu một người dùng đang ở trạng thái bật nhắc, màn hình có thể tải trước state từ storage rồi mới hiển thị; tránh nhấp nháy UI do default sai.

**Thứ hai — callback Activity Result**: khi dialog đóng, `granted=false` không phải một bằng chứng đầy đủ về **nguyên nhân**; có thể là người dùng từ chối, dismiss, hoặc chính sách hệ thống. Luồng phải đọc lại access, báo trạng thái “chưa được phép”, và không tự lặp dialog.

### 6.4. Nếu user bấm “Tắt lịch nhắc học”

`onSetRemindersWanted(false)` chỉ tắt **tính năng nhắc học của Sổ tay** theo thiết kế, không tự thu hồi `POST_NOTIFICATIONS` ở cấp hệ thống. App nên hủy/lập lịch lại WorkManager tương ứng và giữ danh sách bài cần ôn theo nhu cầu. Đừng mở Settings bắt người dùng phải thu hồi quyền chỉ để tắt lịch.

### 6.5. Đừng gọi xin quyền từ LaunchedEffect mặc định

Ngay cả khi code có `LaunchedEffect(Unit)`:

~~~kotlin
// KHÔNG NÊN: tự hiện dialog chỉ vì screen được tạo.
LaunchedEffect(Unit) {
    requestPermission.launch(
        Manifest.permission.POST_NOTIFICATIONS
    )
}
~~~

Lúc tái tạo màn hình hoặc đổi navigation state, effect có thể chạy lại. Chỉ gọi khi người dùng chủ động yêu cầu nhận thông báo và có ngữ cảnh rõ.

---

## 7. Mở Settings khi người dùng chủ động yêu cầu

### 7.1. Mở cài đặt thông báo toàn ứng dụng

~~~kotlin
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings

fun openAppNotificationSettings(context: Context) {
    val settings = if (
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
    ) {
        Intent(
            Settings.ACTION_APP_NOTIFICATION_SETTINGS
        ).apply {
            putExtra(
                Settings.EXTRA_APP_PACKAGE,
                context.packageName
            )
        }
    } else {
        Intent(
            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
            Uri.parse("package:${context.packageName}")
        )
    }

    settings.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    try {
        context.startActivity(settings)
    } catch (missing: ActivityNotFoundException) {
        val fallback = Intent(
            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
            Uri.parse("package:${context.packageName}")
        ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

        context.startActivity(fallback)
    }
}
~~~

Trong app production có thể kiểm tra khả năng mở Settings/fallback và bắt lỗi thiết bị có Activity Settings không chuẩn. **Không cố thay cài đặt thay người dùng**, vì phần quyền/importance do hệ thống và người dùng kiểm soát.

### 7.2. Mở đúng cài đặt channel Nhắc học

~~~kotlin
import android.content.Context
import android.content.Intent
import android.os.Build
import android.provider.Settings

fun openStudyChannelSettings(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
        openAppNotificationSettings(context)
        return
    }

    val intent = Intent(
        Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS
    ).apply {
        putExtra(
            Settings.EXTRA_APP_PACKAGE,
            context.packageName
        )
        putExtra(
            Settings.EXTRA_CHANNEL_ID,
            ReminderChannels.STUDY
        )
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    try {
        context.startActivity(intent)
    } catch (missing: ActivityNotFoundException) {
        openAppNotificationSettings(context)
    }
}
~~~

Đây là **hành động điều hướng người dùng**; không phải API để app sửa importance. Khi user quay lại, `ON_RESUME` sẽ recheck. Nếu kênh bị xóa/không tồn tại, khởi tạo đúng ID trước khi điều hướng để tránh Settings không tìm thấy channel.

### 7.3. Khi nào nên đưa đến Settings?

- Quyền chưa cấp và user **muốn bật** nhưng system dialog không xuất hiện hoặc họ muốn điều chỉnh bằng Settings.
- User tự tắt toàn bộ notification của ứng dụng.
- User tắt riêng channel Nhắc học.
- Có thiết lập OEM/chế độ thông báo đặc biệt không thể sửa bằng prompt runtime.

Đừng tự động mở Settings trong `onResume` hoặc sau mỗi response `granted=false`; chỉ khi user nhấn nút rõ ràng. **Cài đặt hệ thống là lựa chọn**, không phải “đường ép” khi họ từ chối.

---

## 8. Lưu sở thích người dùng bền vững bằng DataStore

### 8.1. Vì sao cần storage chứ không chỉ remember?

Sau khi người dùng chọn nhắc lúc 20:00, Activity có thể bị hủy khi xoay màn hình hoặc tiến trình bị hệ điều hành kết thúc. Nếu preference chỉ ở `remember { mutableStateOf(...) }`, app có thể quên lựa chọn và lại hiện dialog bất chấp nguyện vọng.

**Nguồn sự thật cho lựa chọn người dùng:** DataStore/Room, không phải trạng thái UI tạm.

### 8.2. Ví dụ Preferences DataStore

~~~kotlin
import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.reminderDataStore by
    preferencesDataStore(name = "reminder_settings")

private val KEY_WANTED =
    booleanPreferencesKey("reminders_wanted")
private val KEY_REQUEST_ATTEMPTED =
    booleanPreferencesKey("notification_request_attempted")
private val KEY_HOUR =
    intPreferencesKey("study_hour")
private val KEY_MINUTE =
    intPreferencesKey("study_minute")

class ReminderPreferencesRepository(
    private val appContext: Context
) {
    val preferences: Flow<ReminderPreferences> =
        appContext.reminderDataStore.data.map { values ->
            ReminderPreferences(
                remindersWanted = values[KEY_WANTED]
                    ?: false,
                hour = values[KEY_HOUR] ?: 20,
                minute = values[KEY_MINUTE] ?: 0,
                permissionRequestAttempted =
                    values[KEY_REQUEST_ATTEMPTED]
                        ?: false
            )
        }

    suspend fun setRemindersWanted(wanted: Boolean) {
        appContext.reminderDataStore.edit {
            it[KEY_WANTED] = wanted
        }
    }

    suspend fun markPermissionRequestAttempted() {
        appContext.reminderDataStore.edit {
            it[KEY_REQUEST_ATTEMPTED] = true
        }
    }

    suspend fun setTime(hour: Int, minute: Int) {
        require(hour in 0..23 && minute in 0..59)
        appContext.reminderDataStore.edit {
            it[KEY_HOUR] = hour
            it[KEY_MINUTE] = minute
        }
    }
}
~~~

**Quan trọng:**

- `Flow<ReminderPreferences>` cập nhật khi DataStore thay đổi; ViewModel có thể dùng `stateIn` và Compose `collectAsStateWithLifecycle()`.
- `KEY_REQUEST_ATTEMPTED` chỉ lưu lịch sử hành vi của app; hệ thống vẫn là nguồn sự thật quyền.
- Đây là **thiết lập ví dụ một người dùng trên thiết bị**. Nếu app cho nhiều tài khoản, phải tách preference theo account ID hoặc lưu Room theo khóa account; không để lịch 20:00 của A vô tình áp cho B.
- Cũng nên lưu zone/semantics lịch trong model nghiệp vụ; time-of-day phụ thuộc múi giờ và thay đổi DST khi đi du lịch.
- DataStore không tự cấp quyền notification và không lưu “permission granted” như một giá trị đáng tin mãi mãi.

### 8.3. ViewModel phát trạng thái cho UI

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class ReminderSettingsViewModel(
    private val repo: ReminderPreferencesRepository
) : ViewModel() {

    val preferences = repo.preferences.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = ReminderPreferences(
            remindersWanted = false,
            hour = 20,
            minute = 0,
            permissionRequestAttempted = false
        )
    )

    fun setWanted(wanted: Boolean) {
        viewModelScope.launch {
            repo.setRemindersWanted(wanted)
            // Nghiệp vụ lập/hủy lịch được giải quyết ở
            // coordinator ngoài Composable.
        }
    }

    fun onPermissionRequestStarted() {
        viewModelScope.launch {
            repo.markPermissionRequestAttempted()
        }
    }
}
~~~

Trong app thật, nên có state `Loading` khi preferences chưa được đọc từ storage, thay vì cho phép người dùng thao tác trên default giả trước khi state sẵn sàng. Ví dụ trên dùng default cố định để ngắn gọn.

Nếu session là account-scoped, tạo ViewModel/repository theo active account và dừng observer/worker thuộc account cũ khi account đổi.

---

## 9. Đăng notification an toàn sau khi được cho phép

### 9.1. Tách bộ đăng thông báo khỏi màn hình

Một kiến trúc phù hợp:

~~~mermaid
flowchart TD
    Pref[(DataStore/Room: lịch nhắc)] --> Scheduler[Reminder scheduler]
    Scheduler --> Worker[WorkManager]
    Worker --> Due[(Room: sự kiện đến hạn)]
    Worker --> Poster[Reminder notification poster]
    Poster --> Access[Đọc lại permission/app/channel]
    Access -->|Cho phép| Manager[NotificationManagerCompat.notify]
    Access -->|Không| Skip[Bỏ qua post]
    Due --> VM[ViewModel Flow]
    Skip --> VM
    VM --> UI[Compose: tab Ôn tập]
    Manager --> Tap[PendingIntent mở MainActivity]
    Tap --> Guard[Kiểm tra session và quyền ghi chú]
~~~

`ReminderPoster` nên nhận dữ liệu đã được repository xác minh và không giữ tham chiếu đến Activity/Composable. **Nó không được gọi xin quyền từ Worker**.

### 9.2. “Đã gọi notify” không chứng minh người dùng đã nhìn thấy

~~~kotlin
enum class ReminderPostResult {
    UserDisabledFeature,
    RuntimePermissionMissing,
    AppNotificationsDisabled,
    ChannelUnavailable,
    ChannelDisabled,
    SubmittedToSystem,
    RejectedBySystem
}
~~~

`SubmittedToSystem` chỉ nghĩa code đã gọi `notify()` mà không nhận exception. Nó không bảo đảm banner/âm thanh đã xuất hiện, người dùng đã đọc, hoặc hệ thống chạy đúng giờ.

### 9.3. Gửi notification với NotificationCompat

~~~kotlin
import android.annotation.SuppressLint
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat

class StudyReminderPoster(
    private val context: Context
) {
    @SuppressLint("MissingPermission")
    fun tryPost(
        reminderId: Long,
        accountId: String,
        remindersWanted: Boolean
    ): ReminderPostResult {
        if (!remindersWanted) {
            return ReminderPostResult.UserDisabledFeature
        }

        ReminderChannels.ensureCreated(context)
        val access = readNotificationAccess(context)

        if (!access.runtimePermissionGranted) {
            return ReminderPostResult.RuntimePermissionMissing
        }
        if (!access.appNotificationsEnabled) {
            return ReminderPostResult.AppNotificationsDisabled
        }
        if (!access.reminderChannelExists) {
            return ReminderPostResult.ChannelUnavailable
        }
        if (!access.reminderChannelEnabled) {
            return ReminderPostResult.ChannelDisabled
        }

        val tap = Intent(
            context,
            MainActivity::class.java
        ).apply {
            putExtra("reminder_id", reminderId)
            putExtra("account_id", accountId)
            flags =
                Intent.FLAG_ACTIVITY_CLEAR_TOP or
                    Intent.FLAG_ACTIVITY_SINGLE_TOP
        }

        // Dự án thật cần ID ổn định và không bị
        // trùng khi reminderId vượt miền Int.
        val notificationId = reminderId.toInt()

        val tapIntent = PendingIntent.getActivity(
            context,
            notificationId,
            tap,
            PendingIntent.FLAG_UPDATE_CURRENT or
                PendingIntent.FLAG_IMMUTABLE
        )

        val notification = NotificationCompat.Builder(
            context,
            ReminderChannels.STUDY
        )
            .setSmallIcon(R.drawable.ic_stat_study)
            .setContentTitle("Đến giờ ôn tập")
            .setContentText(
                "Mở Sổ tay để xem bài học cần ôn."
            )
            .setContentIntent(tapIntent)
            .setAutoCancel(true)
            .setCategory(NotificationCompat.CATEGORY_REMINDER)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .build()

        return try {
            NotificationManagerCompat.from(context)
                .notify(notificationId, notification)

            ReminderPostResult.SubmittedToSystem
        } catch (denied: SecurityException) {
            ReminderPostResult.RejectedBySystem
        }
    }
}
~~~

**Điều kiện sử dụng mã:**

- `MainActivity` phải tồn tại. Khi mở note từ `reminder_id`/`account_id`, app **xác minh phiên đang đăng nhập và quyền đọc ghi chú**, không coi extras là authentication.
- `R.drawable.ic_stat_study` là **small-icon resource cần thêm vào dự án thật**, thường ở dạng đơn sắc. Đây là tên minh họa, không phải icon có sẵn của Android.
- `notificationId = reminderId.toInt()` chỉ phù hợp khi ID nằm trong miền không trùng; ứng dụng nhiều reminder nên lưu ánh xạ notification ID ổn định, tránh collision.
- `PendingIntent.FLAG_IMMUTABLE` thích hợp khi ứng dụng ngoài không cần sửa PendingIntent; nếu hỗ trợ minSdk thấp hơn API 23, cần cấu hình flag tương thích.
- `FLAG_UPDATE_CURRENT` cho phép app cập nhật dữ liệu khi tạo lại PendingIntent cùng identity; đừng vô tình dùng cùng request code cho hai nội dung cần tách.
- Không nhúng body ghi chú riêng tư vào notification lockscreen. Tên notification dùng thông tin chung; `VISIBILITY_PRIVATE` giúp hạn chế nội dung nhạy cảm nhưng còn phụ thuộc lockscreen policy.
- `setPriority` chủ yếu dùng cho Android trước channel; từ API 26, **importance của channel và Settings** kiểm soát mức gián đoạn. Không dùng priority HIGH để né người dùng đã tắt.
- `@SuppressLint("MissingPermission")` chỉ giảm cảnh báo lint trong ví dụ có kiểm tra permission ngay trước `notify()`. Nó **không cấp quyền**.
- `SecurityException` có thể xảy ra nếu trạng thái thay đổi giữa check và notify. Đừng xóa lịch/Room vì exception đó. Lỗi resource/channel/configuration khác là bug cần sửa, không nên luôn gán là “permission denied”.

### 9.4. Cần kiểm tra lại ngay trước mỗi lần gửi

Không dùng một biến `permissionGranted` được lưu khi Activity mở lần đầu rồi cho Worker đọc sau vài ngày. Đến lúc WorkManager chạy, người dùng có thể đã tắt notification ở Settings. **Đọc lại** `readNotificationAccess(context)` trong Poster.

Nếu permission bị thu hồi:

~~~text
Worker đến hạn
  → reminder vẫn là một sự kiện trong Room
  → poster trả RuntimePermissionMissing / AppDisabled / ChannelDisabled
  → không post, không xin quyền trong nền
  → UI vẫn hiển thị việc đến hạn
~~~

### 9.5. Tôn trọng cài đặt riêng của kênh

Người dùng có thể để notification của ứng dụng ở trạng thái Enabled nhưng **tắt riêng kênh Nhắc học**. Không thử thay `NotificationChannels.STUDY` bằng ID mới như `study_v2` để thoát importance `NONE`.

Nếu app muốn thêm loại notification **khác về bản chất** (ví dụ “Đồng bộ hoàn tất” thay vì “Nhắc học”), có thể có channel riêng hợp lý, được giải thích rõ. Không tạo vô hạn kênh như một cách vượt quyết định của người dùng.

---

## 10. WorkManager và lịch nhắc: không lặp xin quyền trong nền

### 10.1. Không nhầm “20:00” với thời điểm Worker chắc chắn chạy

WorkManager phù hợp với việc nền **có thể trì hoãn**. Ngay cả khi `setInitialDelay` được tính để chạy quanh 20:00:

- Hệ điều hành có thể hoãn vì Doze, battery optimization, quota hoặc chính sách thiết bị.
- `PeriodicWorkRequest` có chu kỳ tối thiểu theo thư viện và **không bảo đảm chạy đúng phút**.
- Lặp mỗi 24 giờ không luôn tương đương 20:00 giờ địa phương sau khi thay timezone/DST.
- Nếu yêu cầu chính xác thời gian như báo thức, cần xem `AlarmManager`/exact alarm policy riêng; **quyền POST_NOTIFICATIONS không tạo bảo đảm exact scheduling**.
- Không tự xin exact alarm permission chỉ vì tính năng nhắc học thông thường.

### 10.2. Lên lịch một lần bằng WorkManager

~~~kotlin
import android.content.Context
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.time.Duration

private const val KEY_REMINDER_ID = "reminder_id"

class StudyReminderScheduler(
    private val context: Context
) {
    fun scheduleOnce(
        accountId: String,
        reminderId: Long,
        delay: Duration
    ) {
        require(!delay.isNegative)

        val work = OneTimeWorkRequestBuilder<StudyReminderWorker>()
            .setInputData(
                workDataOf(KEY_REMINDER_ID to reminderId)
            )
            .setInitialDelay(delay)
            .addTag("study-reminder")
            .build()

        WorkManager.getInstance(context)
            .enqueueUniqueWork(
                "study:$accountId:$reminderId",
                ExistingWorkPolicy.REPLACE,
                work
            )
    }

    fun cancel(
        accountId: String,
        reminderId: Long
    ) {
        WorkManager.getInstance(context)
            .cancelUniqueWork(
                "study:$accountId:$reminderId"
            )
    }
}
~~~

**Ghi chú:**

- `Data` chỉ có ID của reminder; không chứa nội dung ghi chú, token, email hoặc quyền hệ thống.
- `REPLACE` hữu ích khi người dùng đổi giờ, nhưng một Worker đã chạy có thể không ngừng tức thì; Worker cần đọc lại trạng thái reminder trong Room.
- Với nhiều tài khoản, tên work phải được tách theo account. Dùng account ID opaque thay vì email nếu có thể.
- Ví dụ chỉ lên lịch một occurrence. Nhắc **mỗi ngày** cần logic lên lịch lần tiếp theo và khôi phục lịch pending nếu process chết giữa Room commit và enqueue.
- `java.time.Duration` cần core library desugaring nếu minSdk cần chạy dưới API 26.
- `WorkManager` lập lịch **nền**; không có cơ chế hỏi runtime permission trong một `CoroutineWorker`.

### 10.3. Tính độ trễ tới 20:00 giờ địa phương

~~~kotlin
import java.time.Clock
import java.time.Duration
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

fun delayUntilNextReminder(
    hour: Int,
    minute: Int,
    zone: ZoneId,
    clock: Clock
): Duration {
    require(hour in 0..23 && minute in 0..59)

    val now = ZonedDateTime.now(
        clock.withZone(zone)
    )
    val time = LocalTime.of(hour, minute)

    var next = now.toLocalDate()
        .atTime(time)
        .atZone(zone)

    if (!next.isAfter(now)) {
        next = now.toLocalDate().plusDays(1)
            .atTime(time)
            .atZone(zone)
    }

    return Duration.between(now, next)
}
~~~

Mốc thời gian không tồn tại/trùng vì DST cần policy riêng. Đến giờ thì Worker **có thể chạy muộn**; bài toán lịch nhắc dữ liệu và hệ thống notification là hai vấn đề cần phân biệt.

### 10.4. Một Worker tạo due event và thử post

~~~kotlin
data class DueStudyReminder(
    val reminderId: Long,
    val accountId: String,
    val noteId: Long,
    val remindersWanted: Boolean
)

interface DueReminderRepository {
    // Room ghi nhận occurrence đến hạn; dùng unique key
    // theo reminder ID + ngày/occurrence để chống trùng.
    suspend fun recordDueOccurrence(
        reminderId: Long
    ): DueStudyReminder?
}

interface ActiveAccountRepository {
    suspend fun currentAccountId(): String?
}
~~~

Trong code minh họa, `recordDueOccurrence()` trả null khi không còn reminder hoặc occurrence đã được xử lý. Đó là nghiệp vụ riêng cần triển khai qua Room transaction.

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class StudyReminderWorker(
    appContext: Context,
    params: WorkerParameters,
    private val dueRepo: DueReminderRepository,
    private val accounts: ActiveAccountRepository,
    private val poster: StudyReminderPoster
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val id = inputData.getLong(KEY_REMINDER_ID, -1L)
        if (id < 0L) return Result.failure()

        val due = dueRepo.recordDueOccurrence(id)
            ?: return Result.success()

        val activeAccount = accounts.currentAccountId()
        if (activeAccount != due.accountId) {
            // Due event được giữ theo account trong Room.
            // Không gửi lời nhắc của A dưới phiên B.
            return Result.success()
        }

        val postOutcome = poster.tryPost(
            reminderId = due.reminderId,
            accountId = due.accountId,
            remindersWanted = due.remindersWanted
        )

        // Có thể ghi telemetry an toàn về postOutcome,
        // nhưng không retry liên tục chỉ vì thiếu quyền.
        return Result.success()
    }
}
~~~

Ví dụ yêu cầu `WorkerFactory` hoặc integration DI để cung cấp `dueRepo`, `accounts`, `poster`. WorkManager mặc định không tự truyền các constructor parameters tùy ý đó. Ứng dụng thật có thể dùng Hilt integration hoặc custom factory.

### 10.5. Không biến denial thành vòng lặp retry

~~~text
remindersWanted = true
Room: lịch 20:00 đã lưu
System POST_NOTIFICATIONS = denied

WorkManager chạy:
  → ghi due occurrence vào Room
  → poster kiểm tra permission, không post
  → Worker kết thúc lượt
  → tab Ôn tập vẫn hiện việc cần làm
~~~

`Result.retry()` có ích cho lỗi thực sự tạm thời như I/O hoặc công việc nền cần lặp theo policy. **Quyền đang bị từ chối không phải một lỗi mạng tạm thời**: retry liên tục vừa tốn pin vừa không thay đổi kết quả.

### 10.6. Không hứa “exactly once notification” khi process death

~~~text
T1 Room commit due occurrence.
T2 Android process bị hủy trước khi notify().
T3 Worker chạy lại.
T4 Room thấy occurrence đã có nên trả null.
~~~

Trong thiết kế đơn giản ưu tiên **tránh duplicate**, notification tại T2 có thể bị lỡ; UI vẫn có due event trong Room.

Nếu sản phẩm cần guarantee khác, có thể dùng `PENDING_POST` / `POST_ATTEMPTED`, stable notification IDs và chính sách retry sau restart. Nhưng Room transaction **không thể atomically commit cùng NotificationManager**. Vì vậy không hứa OS notification “hiển thị đúng một lần” hay đúng 20:00 với WorkManager.

### 10.7. Process death giữa lưu lịch và enqueue

~~~text
DataStore/Room ghi remindersWanted=true, lịch nhắc đã lưu
  ↓
Process bị hủy
  ↓
Chưa kịp enqueue WorkRequest
~~~

Phải có coordinator **re-arm** từ dữ liệu bền vững khi app/session được khởi tạo lại, soát lịch còn thiếu và enqueue lại. Không giữ mỗi lịch trong biến `ViewModel` hoặc WorkManager `Data`; nguồn sự thật là repository.

---

## 11. Xử lý khi bị từ chối: fallback trong Sổ tay

### 11.1. Tính năng học vẫn hoạt động

Khi người dùng từ chối:

- Room vẫn lưu giờ, ghi chú cần ôn và due occurrences.
- Compose tab **Ôn tập** hiển thị số bài đến hạn, không cần notification.
- Người học vẫn đọc/sửa note, đồng bộ offline-first khi có mạng.
- Worker không bật dialog từ nền hoặc mở Settings tự động.
- User có thể chủ động bật lại trong màn hình Cài đặt khi muốn.
- App có thể đưa một thông báo trong giao diện (in-app message), **không giả là system notification**.
- Người học có thể tắt tính năng nhắc hoàn toàn mà không phải thu hồi quyền hệ thống.

### 11.2. Giao diện phù hợp với từng tổ hợp

| Cấu hình người học | Hệ thống | Thông điệp |
|---|---|---|
| Chưa bật nhắc | Chưa cấp permission | “Bạn chưa bật lịch nhắc”; không tự hỏi quyền |
| Đã lưu lịch nhắc | Runtime denied | “Lịch đã lưu; thông báo hệ thống đang tắt” |
| Đã lưu lịch nhắc | App global off | “Thông báo Sổ tay đang tắt trong Settings” |
| Đã lưu lịch nhắc | Channel STUDY off | “Kênh Nhắc học đang tắt” |
| Đã lưu lịch nhắc | App/channel/runtime đều bật | “Thông báo được phép”; không hứa đúng giây |
| Đã lưu lịch nhắc | Do Not Disturb đang bật | Không tự xin lại permission; tôn trọng DND |
| Đã tắt lịch | Permission vẫn granted | Không gửi nhắc, dù app vẫn có quyền |

### 11.3. Không khóa toàn bộ ứng dụng vì denial

~~~kotlin
// SAI: notification permission không quyết định
// người học được phép xem hay lưu ghi chú.
if (!readNotificationAccess(context).canPostReminder) {
    clearAllNotes()
    stopSync()
    navigateToBlockingPermissionScreen()
}
~~~

Các nghiệp vụ Room, ViewModel, Paging, WorkManager dữ liệu nền và offline sync vận hành theo quyền/điều kiện riêng. Notification là **kênh thông tin tùy chọn**, không phải quyền truy cập dữ liệu.

### 11.4. Widget không phải notification

Widget lịch ôn trên màn hình chính có thể hiển thị “3 ghi chú đến hạn” mà **không cần runtime `POST_NOTIFICATIONS` chỉ để cập nhật widget**. Widget có giới hạn refresh riêng và cần bảo vệ quyền riêng tư của nội dung hiển thị. Nếu một nút widget kích hoạt thao tác **đăng notification**, thao tác đó vẫn tuân theo permission/app/channel và không được tự bật thông báo khi người dùng đã từ chối.

---

## 12. Kiểm thử quyết định xin quyền: tách logic khỏi UI

### 12.1. Viết một hàm thuần xác định hướng dẫn

Thay vì kiểm tra nhiều `if` lặp lại khắp UI, có thể dùng model:

~~~kotlin
enum class NotificationGuidance {
    Ready,
    RequestRuntimePermission,
    OpenAppSettings,
    CreateChannel,
    OpenChannelSettings
}

fun guidanceForReminder(
    sdkInt: Int,
    access: NotificationAccess
): NotificationGuidance = when {
    sdkInt >= 33 &&
        !access.runtimePermissionGranted ->
        NotificationGuidance.RequestRuntimePermission

    !access.appNotificationsEnabled ->
        NotificationGuidance.OpenAppSettings

    !access.reminderChannelExists ->
        NotificationGuidance.CreateChannel

    !access.reminderChannelEnabled ->
        NotificationGuidance.OpenChannelSettings

    else -> NotificationGuidance.Ready
}
~~~

Hàm không **tự thực hiện** hành động: `RequestRuntimePermission` là một gợi ý hiển thị nút cho người dùng, **không cho phép tự bật dialog**. Khi có nhiều tầng cùng bị tắt, thứ tự ưu tiên này chỉ giải thích tầng nào xử lý trước; sau mỗi thay đổi phải recheck toàn bộ.

### 12.2. Unit test Android 13 chưa cấp quyền

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NotificationGuidanceTest {
    @Test
    fun android13WithoutPermission_suggestsRequest() {
        val access = NotificationAccess(
            runtimePermissionGranted = false,
            appNotificationsEnabled = false,
            reminderChannelExists = true,
            reminderChannelEnabled = true
        )

        val guidance = guidanceForReminder(
            sdkInt = 33,
            access = access
        )

        assertEquals(
            NotificationGuidance.RequestRuntimePermission,
            guidance
        )
    }

    @Test
    fun android12WithAppNotificationsOff_opensSettings() {
        val access = NotificationAccess(
            runtimePermissionGranted = true,
            appNotificationsEnabled = false,
            reminderChannelExists = true,
            reminderChannelEnabled = true
        )

        assertEquals(
            NotificationGuidance.OpenAppSettings,
            guidanceForReminder(32, access)
        )
    }

    @Test
    fun grantedPermissionButChannelBlocked_opensChannel() {
        val access = NotificationAccess(
            runtimePermissionGranted = true,
            appNotificationsEnabled = true,
            reminderChannelExists = true,
            reminderChannelEnabled = false
        )

        assertEquals(
            NotificationGuidance.OpenChannelSettings,
            guidanceForReminder(35, access)
        )
    }

    @Test
    fun allRequirementsSatisfied_isReady() {
        val access = NotificationAccess(
            runtimePermissionGranted = true,
            appNotificationsEnabled = true,
            reminderChannelExists = true,
            reminderChannelEnabled = true
        )

        assertEquals(
            NotificationGuidance.Ready,
            guidanceForReminder(33, access)
        )
    }
}
~~~

Test này chỉ xác minh **logic hướng dẫn thuần**, chưa chứng minh Android thật trả permission/channels đúng hoặc hệ thống đã hiện dialog. Cần instrumented/emulator test các bước bên dưới.

### 12.3. Test “không hỏi khi mới vào app”

~~~text
Given:
  API 33, fresh install, POST_NOTIFICATIONS chưa cấp
  remindersWanted=false
When:
  Mở MainActivity → màn hình ghi chú → Cài đặt chung
Then:
  Không gọi ActivityResultLauncher.launch(...)
  Không hiện system permission dialog

When:
  User chọn Bật lịch nhắc
Then:
  Lịch/lựa chọn được lưu trước, UI giải thích mục đích
  Có nút "Cho phép thông báo" phù hợp

When:
  User chủ động nhấn "Cho phép thông báo"
Then:
  Gọi launcher một lần cho POST_NOTIFICATIONS
~~~

Để tự động hóa, có thể tách **quyết định request** qua một interface/viewmodel event được fake trong UI test. System permission dialog nên kiểm tra qua instrumented/manual test trên thiết bị/emulator; không suy kết quả từ một unit test hàm thuần.

### 12.4. Test Compose không launch lại khi recompose

1. Mở màn hình nhắc học.
2. Thay đổi state không liên quan (loading, theme, text field, font scale hoặc đổi tab rồi quay lại).
3. Xác minh launcher **không** được gọi chỉ vì composition chạy.
4. Chỉ khi user nhấn nút request, mới xuất hiện request event.
5. Khi callback về `granted=false`, app cập nhật thông điệp, **không tự gọi launch lần thứ hai**.

Nếu cài đặt có `LaunchedEffect(state.permissionDenied) { launcher.launch(...) }`, test có thể phát hiện vòng dialog không mong muốn.

---

## 13. Test quyền notification trên thiết bị và emulator

### 13.1. Khác nhau giữa fresh install và device upgrade

**Fresh install Android 13+, targetSdk 33+:**

- Mặc định chưa có quyền notification thông thường.
- User vào tính năng Nhắc học, app mới request.
- Khi cho phép, API đọc lại `POST_NOTIFICATIONS` và khả năng app/channel.

**Upgrade lên Android 13:**

- Một ứng dụng đã có channel và người dùng đã cho phép notification từ trước có thể đủ điều kiện được tự cấp quyền khi nâng cấp.
- Nếu người dùng đã tắt notification trước khi nâng cấp, trạng thái từ chối có thể được giữ.
- App không nên hiện onboarding dialog chỉ vì thấy OS version ≥33; **đọc trạng thái thật**.

**App targetSdk ≤32 trên Android 13:**

- Hệ thống có thể kiểm soát thời điểm permission prompt sau khi tạo channel/Activity theo quy tắc tương thích.
- Nếu muốn UX xin quyền đúng lúc do ứng dụng quyết định, nên thiết kế app targetSdk 33+ theo lộ trình nâng cấp phù hợp.
- Không dựa vào mẹo tạo channel sớm/muộn để thay user consent trong dài hạn.

### 13.2. Hướng dẫn giả lập trạng thái qua ADB (test environment)

Ví dụ package test `com.example.notebook`. Các lệnh này chỉ dùng trên **thiết bị/emulator do bạn kiểm thử** và với app phù hợp; thay package bằng tên thực.

~~~sh
# API 33+: đưa permission về trạng thái chưa được cấp.
adb shell pm revoke com.example.notebook android.permission.POST_NOTIFICATIONS

# Xóa các cờ test trước đó để mô phỏng khả năng hỏi lại.
adb shell pm clear-permission-flags com.example.notebook android.permission.POST_NOTIFICATIONS user-set
adb shell pm clear-permission-flags com.example.notebook android.permission.POST_NOTIFICATIONS user-fixed
~~~

Khi muốn test quyền được cấp:

~~~sh
adb shell pm grant com.example.notebook android.permission.POST_NOTIFICATIONS
~~~

Một số trạng thái do hệ điều hành/chính sách thiết bị quản lý không nhất thiết tái tạo chỉ bằng ba lệnh này. Kiểm tra trên emulator API 33+ và device thật; không dùng lệnh `pm grant` ngoài bối cảnh test. **Không chạy ADB trong quy trình soạn bài này.**

### 13.3. Test khi người dùng tắt channel

Các bước manual:

1. Mở app để tạo channel `study_reminders`.
2. Trên Android 8+, vào Settings → Apps → Sổ tay → Notifications → Nhắc học.
3. Tắt riêng channel Nhắc học.
4. Trở lại app, mở màn hình Nhắc học.
5. `readNotificationAccess` phải trả `reminderChannelEnabled=false`.
6. UI hiện **“Mở cài đặt kênh Nhắc học”**, không gọi runtime permission dialog thêm.
7. Một reminder đến hạn vẫn được lưu Room; Poster không gọi `notify()`.

Thử bật lại channel và quay về: `ON_RESUME` phải recheck. Không mặc định trạng thái bật chỉ vì người dùng đã mở Settings.

### 13.4. Test app notification toggle

Trên Android 12L trở xuống, không có runtime `POST_NOTIFICATIONS` nhưng người dùng vẫn có thể tắt toàn bộ thông báo. Khi đó:

~~~text
sdkInt = 32
runtimePermissionGranted (theo helper) = true
appNotificationsEnabled = false
reminderChannelEnabled = true
=> Không thể post
=> UI hướng dẫn mở app Settings
=> KHÔNG gọi RequestPermission(POST_NOTIFICATIONS)
~~~

Đây là một test quan trọng để tránh mã giả định **“API dưới 33 thì luôn được gửi thông báo”**.

### 13.5. Test user từ chối hoặc dismiss dialog

Thử các trường hợp riêng:

- Người dùng bấm **Không cho phép**: app giữ `remindersWanted=true` và hiển thị fallback.
- Người dùng **vuốt bỏ/đóng dialog** nếu hệ thống cho phép: app đọc lại permission, không giả định cấp; không tự loop.
- Người dùng đã nhiều lần từ chối: UI không tự động spam dialog; có thông điệp và tùy chọn chủ động mở Settings.
- User quay từ Settings mà **không thay đổi gì**: UI vẫn trạng thái chưa được phép.
- User bật quyền nhưng app/channel bị tắt: phải tiếp tục hướng dẫn tầng còn bị tắt.

### 13.6. Test trạng thái khi process chết hoặc Activity tái tạo

- Tạo channel trên API 26+, đặt reminder 20:00, xoay màn hình: không gọi request permission lần nữa.
- Process bị hệ thống hủy rồi mở lại: DataStore/Room vẫn giữ lịch, **không mặc định quyền vẫn granted**; đọc lại permission.
- User tắt notifications trong Settings lúc app background: khi quay lại recheck.
- WorkManager thực thi trong khi app đóng: không mở permission dialog hoặc Settings activity từ Worker.
- Nếu app bị force-stop, không hứa Worker chạy ngay trước khi người dùng mở lại.
- Notification ID/PendingIntent của A không được điều hướng tới ghi chú B sau account switch.

### 13.7. Test quyền riêng tư

- Khóa màn hình: notification chỉ hiện nội dung tổng quát, không phơi bày body note.
- Account A logout và B login: reminder A không post vào B; tap vào reminder cũ không mở note A dưới session B.
- Nếu người học tắt nhắc: không post notification mới mặc dù `POST_NOTIFICATIONS` vẫn granted.
- DND tắt âm thanh/banner: không tự request permission lại, vì đó không phải quyền bị từ chối.
- Nếu dùng widget, kiểm tra widget chỉ hiện dữ liệu phù hợp với session và không biến nó thành notification trái ý user.

---

## 14. Ma trận nghiệm thu

| Mã | Điều kiện/diễn biến | Kết quả bắt buộc |
|---|---|---|
| NW-01 | API 33+, mở app lần đầu | Không auto-request quyền |
| NW-02 | User bật lịch 20:00 | Lưu ý định, giải thích trước permission |
| NW-03 | User nhấn nút cho phép | Launcher nhận POST_NOTIFICATIONS |
| NW-04 | User cấp quyền | Recheck, không chỉ tin callback |
| NW-05 | User từ chối | Giữ lịch, không request lặp ngay |
| NW-06 | Dialog bị dismiss | Recheck, không suy đoán nguyên nhân |
| NW-07 | shouldShowRationale=false lần đầu | Không gán permanent denial |
| NW-08 | shouldShowRationale=true | Hiển thị lý do cụ thể, không ép |
| NW-09 | Không thấy dialog sau đã thử | Cung cấp lựa chọn Settings |
| NW-10 | API 32, app global off | Không xin POST_NOTIFICATIONS runtime |
| NW-11 | API 26+, channel chưa tạo | Tạo channel đúng ID |
| NW-12 | Channel importance NONE | Không post; mở channel Settings |
| NW-13 | Channel đã tắt, app global bật | Không lách bằng channel ID mới |
| NW-14 | Runtime granted, app global off | Không post; mở app Settings |
| NW-15 | User quay về từ Settings | Recheck trong ON_RESUME |
| NW-16 | User mở Settings rồi không đổi | UI vẫn phản ánh trạng thái tắt |
| NW-17 | App notification đã bật | Không hỏi permission thêm |
| NW-18 | User tắt remindersWanted | Không gửi dù quyền còn |
| NW-19 | NotificationManager.notify thành công | Chỉ coi là submitted, không confirmed seen |
| NW-20 | Permission đổi giữa check và notify | Xử lý SecurityException phù hợp |
| NW-21 | DND làm banner/âm im lặng | Không coi là permission denied |
| NW-22 | Fresh install API 33 | Tuân mặc định permission chưa cấp |
| NW-23 | Upgrade eligible pregrant | Không hỏi vô cớ nếu quyền đã cấp |
| NW-24 | App targetSdk <=32 trên API 33 | Hiểu system-controlled prompt timing |
| NW-25 | Reminder đến hạn nhưng permission denied | Ghi Room due event; không post |
| NW-26 | Worker chạy nền khi denied | Không gọi permission launcher |
| NW-27 | Worker không có quyền | Không retry vô hạn |
| NW-28 | WorkManager trễ giờ | Không hứa exact 20:00 |
| NW-29 | Người dùng đổi giờ | Update/cancel lịch phù hợp |
| NW-30 | Process chết giữa lưu lịch và enqueue | Startup re-arm từ Room |
| NW-31 | Process chết giữa due Room và notify | Có fallback in-app, không ACK sai |
| NW-32 | DataStore đã ghi preference | Activity recreation vẫn giữ |
| NW-33 | Account A/B khác nhau | Không post/đọc note sai account |
| NW-34 | Lock screen | Không lộ body ghi chú |
| NW-35 | Small icon resource chưa đúng | Phát hiện bug cấu hình, không đổ lỗi permission |
| NW-36 | Widget hiển thị lịch ôn | Không yêu cầu POST_NOTIFICATIONS chỉ để render |
| NW-37 | Widget action muốn post notification | Kiểm tra permission/app/channel |
| NW-38 | Hai lần Compose recomposition | Không duplicate permission request |
| NW-39 | User chủ động nhấn mở Settings | Điều hướng phù hợp, có fallback |
| NW-40 | Sync Room/WorkManager không liên quan | Không bị chặn vì denial |

**Bộ test tối thiểu:** unit test `guidanceForReminder`; Compose UI test đảm bảo không auto-launch; instrumented test runtime permission trên API 33+; manual Settings channel test; WorkManager/Room integration test; test account isolation và process restart.

---

## 15. Bài thực hành: xin quyền nhắc ôn lúc 20:00

### 15.1. Dữ kiện cố định

Đây là **một kịch bản giả định phục vụ học tập**, không phải bản ghi thực tế từ thiết bị.

Người học dùng **Sổ tay học tập**, tài khoản `A`, epoch `7`. Thiết bị chạy **Android 13, API 33**; ứng dụng build `targetSdk=33` và đã khai báo `POST_NOTIFICATIONS` trong manifest. Channel `study_reminders` đã được tạo, importance ban đầu là `IMPORTANCE_DEFAULT`.

- Ngày **15/12/2026**, lúc **19:40**: người học mở màn hình Cài đặt → Nhắc học. Đây là **fresh install**, runtime permission **chưa được cấp**; `remindersWanted=false`.
- **T1:** người học bấm **“Bật lịch nhắc học 20:00”**. App lưu `remindersWanted=true` và cho thấy lý do cần notification cùng nút xin quyền.
- **T2:** người học bấm **“Cho phép thông báo nhắc học”**. System dialog xuất hiện nhưng người học chọn **“Không cho phép”**.
- **T3:** app lập lịch nhắc 20:00; giả định trong kịch bản Worker thực sự chạy lúc **20:07** (trễ 7 phút). Lúc đó permission vẫn bị từ chối, global app notifications cũng không cho đăng thông báo.
- **T4:** ngày 16/12/2026 lúc 18:00, người học vào Settings và cho phép notification cấp ứng dụng. Giả định `POST_NOTIFICATIONS` đã **granted** và app notifications **enabled**, nhưng họ tắt **riêng channel Nhắc học** (`importance=NONE`).
- **T5:** lúc 19:00 ngày 16/12, người học chủ động bật lại channel Nhắc học. Giả định cả runtime permission, app toggle và channel đều cho phép. Họ vẫn muốn nhắc học lúc 20:00.
- **T6:** occurrence tiếp theo được scheduler kích hoạt trong lúc Do Not Disturb đang bật. Giả định Worker chạy, poster gọi `notify()` không ném exception nhưng hệ thống có thể không phát banner/âm.

Trước T1, app đã có 4 ghi chú Room được lưu offline. Người học có một widget hiển thị **“2 ghi chú đến hạn ôn”** trên màn hình chính.

### 15.2. Câu hỏi

1. Ngay lúc 19:40 khi người học chỉ **mở màn hình**, ứng dụng có được tự request permission hay không?
2. Trong T1, `remindersWanted` thành gì? Có phải hệ thống đã granted notification ngay không?
3. T2 nhận `granted=false`. App nên xóa lịch đã lưu, tự request lại hay giữ lịch và giải thích fallback?
4. Nếu `shouldShowRequestPermissionRationale()==false` ở T2, có được kết luận chắc chắn “từ chối vĩnh viễn” không?
5. T3 Worker trễ từ 20:00 đến 20:07; đây có thể xảy ra khi dùng WorkManager không?
6. T3 nên làm gì với occurrence trong Room và lời gọi `NotificationManager.notify()`?
7. Việc notification bị từ chối có lý do chính đáng để ngừng đồng bộ Room/outbox không?
8. T4 runtime permission đã granted và app toggle enabled, nhưng channel importance=NONE; `canPostReminder` là true hay false?
9. T4 nên mở lại system permission dialog hay đưa người học tới channel Settings?
10. T5 sau khi channel bật lại, có cần recheck khi trở về từ Settings không?
11. T6 `notify()` trả về không exception nhưng DND đang bật. App có được xác nhận “người học đã nhìn thấy thông báo” không?
12. Widget hiển thị “2 ghi chú đến hạn” có cần POST_NOTIFICATIONS không?
13. Đang ở tài khoản A/epoch7, nếu người học login B/epoch8 trước Worker A chạy, Worker có được gửi nhắc A bằng session B không?
14. Nếu Activity bị tái tạo sau khi xin quyền, có được tự launch permission lại trong `LaunchedEffect(Unit)` không?
15. Nêu năm test bắt buộc trước khi phát hành luồng này.

### 15.3. Bảng đáp án

| Mốc | Ý định nhắc học | Permission/app/channel | Hành động đúng |
|---|---|---|---|
| Ban đầu 19:40 | Off | Runtime chưa cấp | Không tự request |
| T1 | **On** | Runtime chưa cấp | Lưu lịch, giải thích và hiển thị nút xin quyền |
| T2 | **On** | Runtime denied | Giữ lịch, hiển thị in-app fallback; không spam dialog |
| T3 20:07 | **On** | Không được post | Ghi due event Room, **không gọi notify** |
| T4 | **On** | Runtime granted, app on, channel off | `canPostReminder=false`, gợi ý mở channel Settings |
| T5 | **On** | Cả ba tầng cho phép | Recheck khi resume, có thể đăng lượt nhắc tiếp theo |
| T6 | **On** | Có thể post, nhưng DND bật | Chỉ coi là `SubmittedToSystem`, không hứa người dùng thấy |

**Đáp án giải thích:**

1. **Không tự xin khi mở màn hình.** Hành động bật lời nhắc T1 và chọn cho phép T2 mới cung cấp ngữ cảnh rõ.
2. T1 lưu `remindersWanted=true`; đây là **ý định người dùng**, không phải quyền runtime.
3. Giữ lịch và due event, đưa lựa chọn theo dõi trong app; không xóa ghi chú, không gọi dialog lần nữa ngay.
4. `shouldShow...()==false` **không** đủ để kết luận permanent denial; nó cũng xuất hiện khi chưa từng request hoặc do chính sách hệ thống.
5. **Có.** WorkManager là cơ chế nền có thể bị trì hoãn; ví dụ minh họa Worker chạy trễ 7 phút.
6. Ghi due occurrence vào Room để tab Ôn tập hiển thị, bỏ qua notification; không retry vô hạn vì permission bị từ chối.
7. **Không.** Room/offline sync và notification permission là hai việc khác nhau.
8. **False:** kênh bị tắt dù quyền cấp ứng dụng được cho phép.
9. Mở **channel Settings** khi người học chủ động chọn; không xin lại runtime permission đã granted.
10. **Có.** `ON_RESUME` đọc trạng thái thực vì người dùng có thể đóng Settings mà không đổi gì.
11. **Không.** `notify()` không exception chỉ cho biết đã gửi lời gọi đến hệ thống.
12. **Không**, chỉ để hiện số bài ôn trên widget. Nếu widget muốn phát notification thì phải kiểm tra permission.
13. **Không.** Account/session epoch của Worker A phải khớp scope; không dùng credential B.
14. **Không.** Request từ click, không phải hiệu ứng chạy khi composable được tạo/recreated.
15. Năm test tối thiểu: không request lúc startup; deny vẫn giữ lịch; app/channel off không notify; thay Settings recheck; Worker vẫn ghi due event khi không được post.

### 15.4. Bài tính thời gian

Với dữ kiện trước T1:

~~~text
19:40 → 20:00 = 20 phút
20 phút = 20 × 60 = 1.200 giây
20 phút = 1.200.000 ms

Worker thực thi 20:07:
20:07 - 20:00 = trễ 7 phút
7 phút = 420 giây
~~~

**Câu hỏi:** `setInitialDelay(Duration.ofMinutes(20))` có bảo đảm Worker bắt đầu đúng 20:00 không?

**Đáp án:** **không**. Delay chỉ xác định thời gian tối thiểu dự kiến trước khi eligible; hệ thống lập lịch có thể trì hoãn. Worker cần đọc lại occurrence hiện hành, tài khoản và quyền tại lúc thực thi, không giả định thời gian nào cũng đúng mốc mong muốn.

### 15.5. Biến thể độc lập A: Android 12L, app notifications tắt

Giữ lịch nhắc 20:00 nhưng đổi thiết bị sang **API 32**. Không có luồng xin runtime `POST_NOTIFICATIONS` như API 33, nhưng `NotificationManagerCompat.areNotificationsEnabled() == false`.

**Đáp án:** không gọi `RequestPermission(POST_NOTIFICATIONS)`. Hướng dẫn người học **mở app notification settings** khi họ muốn bật lại, và giữ due event trong Room nếu vẫn tắt.

### 15.6. Biến thể độc lập B: Android 13 granted, channel disabled

Thiết bị API 33, runtime granted, app notifications enabled, `study_reminders` channel importance `NONE`.

**Đáp án:** **không post**, không tạo channel ID mới để lách; giải thích “Kênh Nhắc học đã tắt” và cung cấp nút **mở channel Settings**.

### 15.7. Biến thể độc lập C: Người dùng tắt nhắc nhưng permission vẫn granted

Người học bấm `Tắt lịch nhắc học` khi vẫn có POST_NOTIFICATIONS.

**Đáp án:** `remindersWanted=false`, cancel/reschedule work theo policy và ngừng gửi nhắc. Không tự thu hồi quyền của toàn ứng dụng trong Settings và không coi permission granted là lý do tiếp tục gửi.

### 15.8. Biến thể độc lập D: notification bị từ chối, WorkManager đồng bộ ghi chú vẫn chạy

Cùng lúc reminder bị từ chối, một `CoroutineWorker` đồng bộ bản nháp trong Room cần gửi tới server khi có mạng.

**Đáp án:** nếu công việc đồng bộ không cần đăng notification thông thường, nó vẫn xử lý theo mạng/auth/outbox policy. Không bắt người học cấp `POST_NOTIFICATIONS` để giữ note hoặc sync. Nếu công việc có notification riêng, khi đăng loại đó phải áp các điều kiện phù hợp; không trộn lỗi notification với lỗi đồng bộ dữ liệu.

---

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Sửa |
|---|---|---|
| App mở là bật permission dialog ngay | Người dùng chưa hiểu lợi ích | Xin sau hành động bật tính năng |
| Permission khai manifest nên tưởng đã cấp | API 33+ không được post | Runtime check + request khi phù hợp |
| API <33 mặc định luôn post được | Bỏ qua app/channel toggle | Kiểm tra global/channel |
| Chỉ check POST_NOTIFICATIONS | Không thấy channel bị tắt | Đọc `NotificationChannel.importance` |
| Chỉ check areNotificationsEnabled | Không phát hiện channel NONE | Check cả ba tầng |
| Tạo channel mới để bỏ qua channel tắt | Không tôn trọng user choice | ID channel ổn định |
| Tự tăng channel importance sau khi user tắt | Không có tác dụng / UX sai | Dẫn người dùng tới channel Settings |
| Hễ shouldShowRationale false là permanent denial | Kết luận sai | Xem là tín hiệu hạn chế, đọc actual state |
| Dialog denied → tự request lại ngay | Quấy rối người dùng | In-app fallback + CTA chủ động |
| Gọi launcher trong Composable body | Popup lặp khi recompose | Chỉ gọi ở onClick |
| Gọi launcher từ Worker | Không có UX/activity context phù hợp | Worker chỉ skip post |
| Không recheck sau Settings | UI hiển thị trạng thái cũ | Lifecycle ON_RESUME |
| Lưu permissionGranted trong DataStore như truth | Quyền có thể bị thay ngoài app | Chỉ lưu user preference và UX metadata |
| Tắt permission thì xóa Room notes | Mất dữ liệu vô lý | Dữ liệu luôn độc lập quyền thông báo |
| Permission denied thì Worker retry vô hạn | Hao pin, spam scheduler | Room due event + best effort |
| Đánh dấu user đã xem sau notify() | Sai trạng thái thực tế | Submitted không phải seen |
| Dùng WorkManager như exact alarm | Nhắc muộn | Nêu giới hạn scheduler |
| Nhúng nội dung nhạy cảm vào lock screen | Rò dữ liệu | Generic text + VISIBILITY_PRIVATE |
| Notification tap bỏ qua auth | Mở ghi chú sai account | Kiểm tra session/authorization |
| Dùng notificationId trùng | Thay thế notification khác | Ánh xạ ID ổn định |
| Thiếu small icon resource | Notification lỗi cấu hình | Tạo icon hợp lệ và test |
| Không tách reminderWanted khỏi canPost | User từ chối mất cả lịch | Tách user intent/system access |
| Tạo request mỗi lần recompose | Nhiều permission dialogs | Activity Result từ user click |
| Widget bị khóa vì permission denied | Sai phạm vi quyền | Widget độc lập với notification posting |
| Chỉ test trên Android 13 một lần | Bỏ sót API 32/upgrade/channel | Test ma trận phiên bản/trạng thái |

---

## 17. Checklist hoàn thành bài

- [ ] Manifest khai báo `android.permission.POST_NOTIFICATIONS` khi app cần đăng thông báo.
- [ ] App targetSdk/compileSdk phù hợp để chủ động quản lý thời điểm xin quyền trên API 33+.
- [ ] Tạo channel `study_reminders` ổn định trên API 26+, dùng importance không làm phiền quá mức.
- [ ] Không tự xin quyền chỉ vì app/Composable mở hoặc recompose.
- [ ] Người dùng chọn tính năng nhắc học trước khi thấy system permission request.
- [ ] Có giải thích cụ thể về thời điểm, nội dung và lợi ích của notification.
- [ ] Runtime permission được request bằng Activity Result API từ user action trên API 33+.
- [ ] Không coi `shouldShowRequestPermissionRationale()==false` là permanent denial chắc chắn.
- [ ] Lưu `remindersWanted` và metadata UX bền vững, không lưu trạng thái quyền hệ thống như truth.
- [ ] Sau callback xin quyền và khi quay từ Settings, đọc lại quyền/app/channel.
- [ ] Kiểm tra `NotificationManagerCompat.areNotificationsEnabled()`.
- [ ] Kiểm tra channel tồn tại và importance khác `NONE` trên API 26+.
- [ ] Đã từ chối vẫn xem/sửa ghi chú, lịch ôn và sync Room bình thường.
- [ ] Có UI in-app fallback, nút mở app/channel Settings **tự nguyện**.
- [ ] Không tự bật channel khác để lách lựa chọn tắt.
- [ ] Trước `notify()`, kiểm tra lại hệ thống và xử lý race permission.
- [ ] Notification dùng icon hợp lệ, nội dung không lộ dữ liệu nhạy cảm và PendingIntent an toàn.
- [ ] Notification tap kiểm tra auth/account/note access.
- [ ] Poster phân biệt `SubmittedToSystem` với “người dùng đã xem”.
- [ ] WorkManager không request notification permission từ nền.
- [ ] Worker khi denied ghi due event Room rồi kết thúc lượt, không retry vô hạn.
- [ ] Lịch WorkManager được mô tả là **best effort**, không hứa đúng phút/giây.
- [ ] Có cơ chế re-arm lịch từ storage khi crash trước enqueue.
- [ ] Có account/session scoped reminder, không thông báo ghi chú A dưới phiên B.
- [ ] Widget vẫn có thể hiển thị dữ liệu được phép dù notification denied.
- [ ] Đã test fresh install API 33, Android 12L global off, channel off, DND và Settings return.
- [ ] Đã test dialog deny/dismiss và UI không launch lặp khi tái tạo.
- [ ] Đã test process restart, WorkManager khi không có quyền và due event Room.
- [ ] Đã test lock screen privacy, người dùng tắt lịch, account switch và notification ID.

**Kết luận:** xin quyền thông báo tốt không chỉ là gọi `RequestPermission(POST_NOTIFICATIONS)`. Với Sổ tay Android, phải **xin đúng thời điểm** khi người học chủ động bật nhắc, giải thích rõ lợi ích, kiểm tra runtime permission cùng app/channel settings, **tôn trọng khi người dùng từ chối**, giữ lịch ôn trong Room và hiển thị dự phòng trong Compose. WorkManager đảm nhiệm công việc nền best-effort; notification chỉ là một cách trình bày thông tin, không phải nguồn sự thật của việc học hoặc đồng bộ.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission)
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels)
- [Android Developers — Create a notification](https://developer.android.com/develop/ui/views/notifications/build-notification)
- [Android Developers — Notification UX and behavior](https://developer.android.com/develop/ui/views/notifications)
- [Android Developers — NotificationManagerCompat](https://developer.android.com/reference/androidx/core/app/NotificationManagerCompat)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Permissions best practices](https://developer.android.com/training/permissions/usage-notes)
- [Android Developers — Background work with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent)
- [Android Developers — Scheduling periodic work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — UI state and ViewModel](https://developer.android.com/topic/architecture/ui-layer)
- [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Test Compose](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent)
- [Android Developers — Exact alarms](https://developer.android.com/develop/background-work/services/alarms/schedule)
- [Android Developers — App widgets](https://developer.android.com/develop/ui/views/appwidgets/overview)
