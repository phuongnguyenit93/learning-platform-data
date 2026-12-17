# Xin quyền thông báo và xử lý trạng thái người dùng từ chối

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao quyền hiển thị thông báo là **lựa chọn của người dùng**, không phải điều kiện bắt buộc để ứng dụng di động hoạt động.
2. Phân biệt yêu cầu quyền hệ điều hành, trạng thái được phép hiển thị, kênh/danh mục thông báo, đăng ký push token và tùy chọn thông báo trong ứng dụng.
3. Chọn thời điểm xin quyền phù hợp với tác vụ mà người dùng vừa chủ động thực hiện, không làm phiền ngay khi mở ứng dụng.
4. Triển khai Android 13+ với **POST_NOTIFICATIONS**, NotificationManagerCompat, notification channels và Activity Result API; xử lý khác biệt Android 12 trở xuống và targetSdk.
5. Triển khai iOS với **UNUserNotificationCenter**, các trạng thái notDetermined, denied, authorized, provisional và ephemeral; phân biệt xin quyền với đăng ký APNs.
6. Giải thích vì sao từ chối quyền không được dẫn đến vòng lặp xin lại, ép người dùng mở Settings hoặc âm thầm bật thông báo khác.
7. Thiết kế trải nghiệm thay thế bằng hộp thư trong ứng dụng, danh sách sự kiện, đồng bộ khi foreground và kiểm soát ưu tiên thông báo.
8. Kiểm tra lại trạng thái sau khi người dùng thay đổi cài đặt ngoài ứng dụng; không coi trạng thái trong DB là nguồn sự thật của quyền OS.
9. Bảo vệ nội dung nhạy cảm trên lock screen, tài khoản/tenant và push tokens khi logout, đổi tài khoản hoặc đổi thiết bị.
10. Xây dựng ma trận thử nghiệm, tiêu chí nghiệm thu, bài thực hành và checklist phát hành trên Android/iOS.

**Bối cảnh:** Bài thuộc chương **Thông báo** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, với phạm vi thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS; dùng SDK gốc, vòng đời, quyền truy cập, lưu ngoại tuyến và tác vụ nền, đồng thời đánh giá khi nào nên dùng giải pháp đa nền tảng. Không có SPECIAL_NOTE bổ sung.

**Tình huống xuyên suốt — FieldReports:** Nhân viên An dùng điện thoại để theo dõi báo cáo hiện trường R-104 thuộc tài khoản A, tổ chức X. Ứng dụng muốn báo khi báo cáo được duyệt, có bình luận mới hoặc đồng bộ hoàn tất. An có thể bấm **Không cho phép**, tắt riêng một loại thông báo, bật Focus/Do Not Disturb, khóa máy hoặc đổi sang tài khoản Bình (B/Y). Dữ liệu nghiệp vụ phải xem được trong ứng dụng ngay cả khi không có quyền hiển thị notification.

**Nguyên tắc:** **Quyền được hỏi, không được đòi; từ chối là trạng thái hợp lệ của sản phẩm.** Một màn hình hoạt động tốt không được phụ thuộc vào việc banner push đã được hiển thị.

## 1. Mở đầu: thông báo từ chối không phải lỗi ứng dụng

Khi mới cài FieldReports, ứng dụng lập tức hiện hộp thoại “Cho phép thông báo?” dù An chưa biết những thông báo sẽ mang lại lợi ích gì. An từ chối. Từ đó màn hình “Báo cáo đã duyệt” bị ẩn, nút “Tiếp tục” liên tục mở Settings, còn backend vẫn gửi nội dung khách hàng vào push payload.

Thiết kế này sai ở nhiều tầng:

- Người dùng chưa được giải thích ngữ cảnh trước khi hệ thống hỏi.
- Quyền bị từ chối nhưng ứng dụng xem đó là lỗi cần ép khắc phục.
- Tính năng nghiệp vụ bị khóa vì một quyền **không thiết yếu**.
- App không phân biệt OS permission với preference người dùng.
- Nội dung push có thể lộ trên lock screen nếu user bật lại.
- Hệ thống báo cáo thiếu đồng bộ vì chỉ đếm số push hiển thị, không đọc server state.

**Yêu cầu đúng:** An vẫn mở được tab Thông báo trong ứng dụng, xem báo cáo đang chờ, refresh khi foreground, chỉnh preference và chỉ mở Settings nếu **An chủ động muốn thay đổi quyền**.

## 2. Bốn cổng độc lập của hệ thống thông báo

Một notification xuất hiện trên thiết bị phụ thuộc nhiều điều kiện, không chỉ một Boolean.

| Lớp | Ví dụ Android/iOS | Ý nghĩa |
| --- | --- | --- |
| Nghiệp vụ | R-104 đã được duyệt; tenant X có sự kiện | Server có event thật |
| Định tuyến | FCM registration token; APNs device token; topic/subscription | Backend biết nên gửi tới thiết bị nào |
| Quyền và cài đặt OS | POST_NOTIFICATIONS; UNAuthorizationStatus; app/channel settings | OS có thể cho phép trình bày alert không |
| Chế độ hiển thị | Focus, Notification Summary, channel importance, lock screen policy | Banner/sound/lock screen có thể bị hạn chế |
| Tùy chọn sản phẩm | Nhận duyệt, bình luận, đồng bộ; quiet hours | User chọn loại sự kiện nào hữu ích |
| App state | Foreground, background, killed; notification delegate | Cách app nhận/xử lý khi event đến |

**Có push token không đồng nghĩa OS cho hiển thị.** Ngược lại, app được phép thông báo cũng không có nghĩa token đã đăng ký, backend đã gửi, hoặc thiết bị chắc chắn nhận push.

### 2.1. Quyền hiển thị khác khả năng đồng bộ

Nếu An tắt notifications:

- Server vẫn có thể lưu event vào bảng activity của R-104.
- Ứng dụng vẫn có thể lấy sự kiện từ API khi người dùng mở màn hình.
- Background data notifications là một cơ chế khác, có giới hạn và không đáng tin để bảo đảm transaction.
- Hộp thư/thông báo trong app không nên bị xóa chỉ vì user tắt banner.

### 2.2. Không dùng push làm nguồn sự thật

APNs/FCM có thể delay, collapse, throttle hoặc không giao một số messages. Một push là **tín hiệu có thay đổi**; server record và cursor/version mới quyết định event nào thực sự tồn tại. Không xây logic “một push = một transaction duy nhất đã hoàn tất”.

## 3. Máy trạng thái quyền và chính sách trải nghiệm

Khái niệm permission không thể biểu diễn bằng một biến global isSubscribed.

~~~mermaid
stateDiagram-v2
    [*] --> UNKNOWN
    UNKNOWN --> NOT_DETERMINED: First inspection
    NOT_DETERMINED --> EDUCATED: User reaches relevant feature
    EDUCATED --> REQUESTING: User opts in to system prompt
    EDUCATED --> LATER: User chooses not now
    REQUESTING --> ALLOWED: OS grants authorization
    REQUESTING --> DENIED: OS denies authorization
    ALLOWED --> DISABLED_IN_SETTINGS: User changes OS settings
    DENIED --> SETTINGS_FLOW: User explicitly chooses Settings
    DISABLED_IN_SETTINGS --> SETTINGS_FLOW: User explicitly chooses Settings
    SETTINGS_FLOW --> ALLOWED: User enables in Settings
    SETTINGS_FLOW --> DENIED: User leaves disabled
    LATER --> EDUCATED: Later relevant action
    ALLOWED --> ALLOWED: Recheck on foreground
    DENIED --> DENIED: Keep in-app alternative
~~~

**Lưu ý:** Đây là **state machine sản phẩm**, không phải enum đồng nhất của cả Android và iOS. iOS có provisional, ephemeral và settings capabilities; Android có global enable/disable, permission và từng notification channel.

### 3.1. Những invariants

1. Hỏi permission không phải bước bắt buộc để đăng nhập hoặc xem báo cáo.
2. Nếu OS đã từ chối, không tự mở liên tiếp hộp thoại hệ thống.
3. Không suy “từ chối” từ việc không thấy banner.
4. Nếu người dùng chọn “Để sau”, ghi **lựa chọn onboarding** chứ không đánh dấu OS denied.
5. Mọi sự kiện quan trọng đều có thể tra cứu qua ứng dụng/API.
6. Trạng thái OS phải được đọc lại khi foreground trở lại sau Settings.
7. Backend không dùng một device token thuộc account A để gửi chi tiết tài khoản B.
8. Quiet preferences và OS permission được lưu/đọc từ các nguồn riêng.

## 4. Chọn thời điểm xin quyền: theo ngữ cảnh, không theo install

Một thời điểm xin quyền tốt xảy ra khi người dùng vừa thấy **giá trị cụ thể**:

- An bật “Theo dõi khi R-104 được phê duyệt”.
- An chọn nhận cảnh báo khi có bình luận mới.
- An bật “Nhắc lịch kiểm tra thiết bị”.
- An chọn nhận kết quả export hoặc upload khi không còn ở màn hình.

Lúc đó ứng dụng giải thích loại notification và quyền có thể thay đổi.

**Thời điểm kém:**

- Launch đầu tiên, trước khi An thấy tính năng;
- Ngay sau đăng nhập, nối tiếp vài hộp thoại camera/location/contacts;
- Mỗi lần vào Home hoặc màn hình Reports;
- Khi người dùng đang thực hiện một tác vụ quan trọng không thể trì hoãn;
- Ngay sau khi An đã bấm “Không cho phép”.

### 4.1. Công thức kiểm tra quyết định

~~~text
Has user just requested a notification-dependent benefit?
    ├── Không → Không hỏi quyền.
    └── Có:
         ├── OS already allows display → Apply product preference.
         ├── OS not determined → Explain + offer explicit request.
         └── OS denied/disabled → Explain in-app fallback,
                                   offer optional Settings action.
~~~

**Không giả định quyền phải được cấp** để một tính năng được coi là hoàn thành. Ví dụ R-104 được phê duyệt ở server ngay cả khi banner không xuất hiện.

## 5. Màn hình giải thích trước khi xin quyền

Một prompt nội bộ có thể nói:

> “Nhận thông báo khi báo cáo bạn theo dõi được duyệt hoặc có phản hồi. Nếu không bật, bạn vẫn xem đầy đủ cập nhật trong tab Hoạt động. Bạn có thể thay đổi lựa chọn sau.”

Hai hành động hợp lý:

- **Bật thông báo**: thực hiện system permission request nếu trạng thái cho phép.
- **Để sau**: đóng prompt và tiếp tục thao tác bình thường.

**Không dùng mẫu ép buộc:** che nút “Để sau”, tô đỏ “Không cho phép”, giả nút hệ thống, làm nổi bật nỗi sợ mất dữ liệu, hoặc yêu cầu người dùng bật quyền để upload offline thành công. Upload phải dựa trên nền tảng và outbox, không dựa trên banner.

### 5.1. Prompt nội bộ không được tuyên bố là hộp thoại OS

Người dùng cần phân biệt thông điệp giải thích của app với hộp thoại quyền của Android/iOS. Không sao chép kiểu dáng OS để đánh lừa. Đặt lời giải thích ngắn, đúng sự thật và không mập mờ về loại dữ liệu sẽ xuất hiện trên lock screen.

### 5.2. “Để sau” và “Không cho phép” khác nhau

“Để sau” là lựa chọn UX của ứng dụng: OS có thể vẫn chưa hỏi. “Không cho phép” là hành động trên permission dialog do hệ điều hành cung cấp: trạng thái OS khác. Lưu những khái niệm này riêng để tránh tự báo “quyền bị từ chối” khi thực tế app chưa request.

## 6. Android: các lớp permission theo API level

| Thiết bị/target | Mô hình cần biết |
| --- | --- |
| Android 8–12 (API 26–32) | Không có runtime permission POST_NOTIFICATIONS; vẫn có app-level notification controls và notification channels từ Android 8 |
| Android 13+ (API 33+) với targetSdk 33+ | Runtime permission POST_NOTIFICATIONS cho **non-exempt notifications**; app kiểm soát lúc xin phù hợp |
| Android 13+ nhưng app targetSdk 32 trở xuống | Thời điểm permission dialog bị OS gắn với tạo channel/Activity; app ít quyền kiểm soát hơn và có chính sách xin lại sau denial |
| Thiết bị nâng cấp lên Android 13 | Một số app đủ điều kiện được pre-grant nếu thông báo trước đó được bật; app đã bị user tắt thường không tự được bật lại |
| User tắt riêng channel | App-level permission có thể vẫn được cấp, nhưng channel đó bị chặn hoặc giảm importance |
| User bật DND/Focus-like policy | Notification có thể không hiện/sound như dự đoán dù app enabled |

**Điểm quan trọng:** Trên Android 13+, permission POST_NOTIFICATIONS cho hầu hết notification alerts, nhưng một số trường hợp đặc thù có miễn trừ hiển thị như media session hoặc self-managed phone call theo tài liệu Android. Không dùng ngoại lệ để lách quyền chung.

### 6.1. Android 13+ với targetSdk mới

Khai báo POST_NOTIFICATIONS trong manifest nhưng **không tự hỏi ngay sau install**. App nên hỏi theo context, dùng Activity Result API và xử lý granted/denied như một state transition, không phải lỗi cài đặt.

### 6.2. Android 13+ với targetSdk cũ

Khi targetSdk 32 trở xuống, iOS-like logic tự kiểm soát thời điểm dialog không áp dụng đầy đủ. OS có thể hỏi khi Activity chạy sau khi app tạo notification channel. Nếu user bấm “Don't allow”, system có thể không prompt lại cho đến khi app reinstall hoặc targetSdk được nâng lên 33+, trừ các điều kiện OS khác. Vì vậy cập nhật targetSdk, channel-creation timing và test upgrade là nhiệm vụ migration thực sự.

### 6.3. Android 12 trở xuống

Không gọi runtime permission request POST_NOTIFICATIONS trên API dưới 33. User vẫn có thể chặn app notifications/channel qua Settings. Dùng NotificationManagerCompat.areNotificationsEnabled và channel settings để phản ánh khả năng hiển thị.

## 7. Android manifest và notification channel

Một manifest có thể gồm:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />

    <application android:label="FieldReports">
        <!-- Activity và services của dự án -->
    </application>
</manifest>
~~~

**Không dùng permission này để suy có quyền truy cập ảnh, GPS hoặc chạy foreground service.** Các quyền đó có mục đích và restrictions khác.

### 7.1. Tạo notification channels từ Android 8+

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

object ReportChannels {
    const val APPROVAL = "report_approval_v1"
    const val COMMENTS = "report_comments_v1"
    const val SYNC = "report_sync_v1"

    fun ensureCreated(context: Context) {
        if (Build.VERSION.SDK_INT <
            Build.VERSION_CODES.O
        ) return

        val manager = context.getSystemService(
            NotificationManager::class.java
        )

        val channels = listOf(
            NotificationChannel(
                APPROVAL,
                "Phê duyệt báo cáo",
                NotificationManager.IMPORTANCE_DEFAULT
            ),
            NotificationChannel(
                COMMENTS,
                "Bình luận",
                NotificationManager.IMPORTANCE_DEFAULT
            ),
            NotificationChannel(
                SYNC,
                "Trạng thái đồng bộ",
                NotificationManager.IMPORTANCE_LOW
            )
        )

        channels.forEach(manager::createNotificationChannel)
    }
}
~~~

**Thiết kế channel IDs ổn định:** Không tạo channel mới mỗi lần người dùng tắt một channel cũ. Từ Android 8, người dùng có thể thay đổi importance của channel; app không được âm thầm khôi phục mức high importance bằng cách đổi ID để vượt lựa chọn của người dùng.

### 7.2. Channel importance và loại sự kiện

- APPROVAL: kết quả phê duyệt cần biết, không nhất thiết phải có âm thanh ồn ào.
- COMMENTS: tương tác với báo cáo đang theo dõi, có thể gộp/batching.
- SYNC: tiến độ thường ít khẩn cấp; nếu cần user-visible foreground service, follow đúng FGS requirements chứ không coi permission là cách giữ service chạy.
- Marketing/engagement nếu có cần opt-in product preference riêng, không nhập nhằng với cảnh báo nghiệp vụ.

**Kênh thông báo không bảo đảm notification được hiển thị** nếu global permission/app settings đang chặn, OS/DND đang giảm hiển thị hoặc app chưa thực sự post thông báo.

## 8. Android: kiểm tra trạng thái hiển thị

Hệ thống Android có nhiều cấp chặn:

1. Android 13+ runtime permission có thể denied.
2. App notifications có thể disabled ở Settings.
3. Channel cụ thể có thể IMPORTANCE_NONE.
4. Notification có thể bị giảm sound/heads-up do DND hoặc policy.
5. Thời điểm post, background restrictions và notification payload có thể ảnh hưởng.

Ví dụ hàm kiểm tra best-effort:

~~~kotlin
import android.Manifest
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

data class AndroidNotificationGate(
    val appEnabled: Boolean,
    val runtimeGranted: Boolean,
    val channelEnabled: Boolean
)

fun inspectNotificationGate(
    context: Context,
    channelId: String
): AndroidNotificationGate {
    val runtimeGranted =
        Build.VERSION.SDK_INT <
            Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    val manager =
        NotificationManagerCompat.from(context)
    val appEnabled = manager.areNotificationsEnabled()

    val channelEnabled =
        if (Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.O
        ) {
            val nativeManager =
                context.getSystemService(
                    NotificationManager::class.java
                )
            val channel =
                nativeManager.getNotificationChannel(
                    channelId
                )
            channel != null &&
                channel.importance !=
                NotificationManager.IMPORTANCE_NONE
        } else true

    return AndroidNotificationGate(
        appEnabled,
        runtimeGranted,
        channelEnabled
    )
}
~~~

**Diễn giải:** Nếu channel chưa được tạo, channelEnabled trả false; tạo channel trước khi kiểm tra trong flow hợp lý. Cả ba cờ true **không** bảo đảm banner sẽ xuất hiện: DND, user settings, OS scheduling, foreground state và notification manager còn ảnh hưởng.

### 8.1. Android permission denial không suy ra từ một callback duy nhất

Kết quả false từ permission launcher cho biết lúc này không được cấp, không tự giải thích **vì sao** (từ chối, chính sách quản trị, từ chối vĩnh viễn, hay thay đổi trạng thái). API shouldShowRequestPermissionRationale chỉ là một tín hiệu UX phụ thuộc lịch sử/OS; false **không** phân biệt chắc “chưa hỏi” với “không hỏi lại được”. Khi cần biết đã hỏi hay chưa, lưu app-owned requestedOnce flag, nhưng **nguồn sự thật cho granted** vẫn là OS.

## 9. Android Kotlin: xin quyền đúng lúc người dùng bấm Bật

Ví dụ dùng ComponentActivity với Activity Result API:

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

class ReportSettingsActivity : ComponentActivity() {

    private val permissionLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            renderPermissionState(
                granted = granted,
                reason = if (granted) {
                    "OS_AUTHORIZED"
                } else {
                    "OS_NOT_AUTHORIZED"
                }
            )
            // Không tự mở lại dialog nếu false.
        }

    override fun onCreate(
        savedInstanceState: Bundle?
    ) {
        super.onCreate(savedInstanceState)
        ReportChannels.ensureCreated(this)
        // UI gọi onUserWantsNotifications() khi
        // người dùng tự bấm nút "Bật thông báo".
    }

    private fun onUserWantsNotifications() {
        if (Build.VERSION.SDK_INT >=
            Build.VERSION_CODES.TIRAMISU
        ) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED

            if (granted) {
                renderPermissionState(true, "ALREADY_GRANTED")
            } else {
                permissionLauncher.launch(
                    Manifest.permission.POST_NOTIFICATIONS
                )
            }
        } else {
            val enabled = NotificationManagerCompat
                .from(this)
                .areNotificationsEnabled()
            renderPermissionState(
                enabled,
                "LEGACY_APP_SETTINGS"
            )
            // Nếu disabled: hiện hành động mở Settings
            // cho người dùng chọn, không gọi permission.
        }
    }

    private fun renderPermissionState(
        granted: Boolean,
        reason: String
    ) {
        // Cập nhật state/UI từ repository;
        // không chứa logic tự request lại.
    }
}
~~~

**Giới hạn rõ ràng:** Đây là skeleton Activity; cần layout/nút được nối vào onUserWantsNotifications, state holder và lifecycle phù hợp. Callback có thể trả false; không dùng sự kiện này để tự mở permission dialog liên tiếp. Trên Android 13+ còn phải kiểm tra **channel settings** để biết loại thông báo mong muốn có thực sự được phép.

### 9.1. Dùng Compose thế nào?

Jetpack Compose có thể dùng rememberLauncherForActivityResult(RequestPermission()), với callback lưu state và render UI. Launcher là một phần lifecycle, không được tạo lại vô hạn hoặc launch từ mỗi lần recomposition. Luôn khởi phát request từ user action hoặc business flow có ý nghĩa, không từ composable body.

## 10. Khi Android đã denied: giải thích và cho người dùng lựa chọn

Trong màn hình tùy chọn notification, nếu app không có permission:

- Hiển thị **“Thông báo trên thiết bị đang tắt”** thay vì “Ứng dụng lỗi”.
- Đề xuất xem cập nhật ở tab Hoạt động.
- Nếu user tự bấm “Mở cài đặt”, chuyển sang app notification settings.
- Không tự mở Settings khi app onResume.
- Khi quay về, đọc lại quyền và channel state.
- Nếu user vẫn disabled, tôn trọng lựa chọn.

### 10.1. Kotlin: mở cài đặt thông báo ứng dụng

~~~kotlin
import android.content.Context
import android.content.Intent
import android.provider.Settings

fun openAppNotificationSettings(
    context: Context
) {
    val intent = Intent(
        Settings.ACTION_APP_NOTIFICATION_SETTINGS
    ).apply {
        putExtra(
            Settings.EXTRA_APP_PACKAGE,
            context.packageName
        )
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }

    val canOpen =
        intent.resolveActivity(context.packageManager)
            != null

    if (canOpen) {
        context.startActivity(intent)
    } else {
        // Có thể fallback mở trang chi tiết ứng dụng
        // theo OS/API/device, không giả định luôn có.
    }
}
~~~

Trên thiết bị/OEM, đường dẫn Settings và UI có thể khác. Đây là điều hướng đến **cài đặt do người dùng kiểm soát**, không là API bật quyền tự động. Kiểm tra kết quả ở onResume; không kết luận thành công chỉ vì startActivity không ném lỗi.

### 10.2. Kiểm tra channel riêng khi app global enabled

Nếu user chỉ tắt COMMENTS, bật lại app global notifications sẽ không nhất thiết bật COMMENTS. Trong màn hình cài đặt, chỉ rõ “Thông báo bình luận đang tắt ở hệ thống”. Không âm thầm tạo channel comments_v2 để lách sự từ chối.

## 11. Android foreground service và ngoại lệ notification

Với Android 13+, permission POST_NOTIFICATIONS là runtime permission cho **non-exempt notifications**. Tuy nhiên:

- Foreground service vẫn phải cung cấp notification theo contract của FGS, kể cả trường hợp người dùng denied POST_NOTIFICATIONS.
- Một số FGS notification có thể không xuất hiện trong notification drawer nhưng thông tin vẫn có thể hiện trong Task Manager, theo chính sách OS.
- Media sessions và self-managed calls có những trường hợp miễn trừ đặc thù.
- Permission denied không có nghĩa FGS có thể hoạt động “bí mật”; vẫn chịu notification/service type/OS policy.
- Không biến mọi reminder thành FGS để cố vượt sự từ chối của user.
- Không gắn logic quan trọng của WorkManager/UIDT với việc banner có xuất hiện hay không.

Nếu app cần gửi thông báo về upload thành công, khi permission bị denied hãy dùng **in-app status/outbox**. Việc upload đã thực sự thành công trên server không phụ thuộc vào Android notification shade.

## 12. Android: migration, backup, channel và nâng cấp OS

Khi nâng Android 12 lên Android 13, OS có chính sách tự pre-grant cho những app **đủ điều kiện**: app đã có notification channel và người dùng chưa tắt thông báo, tùy các điều kiện platform. Nếu user đã tắt từ trước, thường không được tự bật lại.

### 12.1. Test đường nâng cấp chứ không chỉ cài mới

- Clean install Android 13+ targetSdk 33+.
- Android 12 app notifications enabled → OS upgrade Android 13.
- Android 12 app notifications disabled → upgrade.
- Restore từ backup sang Android 13 device.
- App targetSdk 32 → 33 khi permission đã từng denied.
- User chỉnh channel importance/disable trước và sau upgrade.
- OEM Settings khác nhau.

**Không suy** mọi người dùng sau upgrade đều xuất hiện cùng một permission dialog. Dùng OS APIs đo trạng thái thực.

### 12.2. Tạo channel trước khi post

Android 8+ yêu cầu notification channel cho nhiều notifications. Nếu channel ID sai/chưa tạo, post notification có thể không có kết quả mong muốn. Đừng gộp lỗi “channel missing” thành “user denied permission”.

## 13. iOS: mô hình UNUserNotificationCenter

Trên iOS, app dùng **UNUserNotificationCenter** để hỏi và kiểm tra quyền hiển thị alerts, badges, sounds. Những trạng thái thường gặp:

| UNAuthorizationStatus | Ý nghĩa và UX |
| --- | --- |
| notDetermined | User chưa quyết định đối với authorization request thông thường; có thể hỏi khi có ngữ cảnh phù hợp |
| denied | User đã từ chối; gọi requestAuthorization lại không tái hiện prompt như lần đầu, cần user tự thay đổi trong Settings |
| authorized | Được cấp authorization; chưa có nghĩa banner/sound luôn hiển thị |
| provisional | Được cấp **quiet delivery** theo cơ chế provisional, thường không có interruptive alert/sound như fully authorized |
| ephemeral | Quyền có thời hạn/hoàn cảnh đặc thù, liên quan App Clips, không phải trạng thái granted vĩnh viễn |

**Không gộp provisional và authorized thành “đều chắc chắn có banner”.** Cũng không gộp denied và notDetermined vì chiến lược xin quyền khác nhau.

### 13.1. Các settings có thể thay đổi độc lập

UNNotificationSettings còn có alertSetting, soundSetting, badgeSetting, lockScreenSetting, notificationCenterSetting, showPreviewsSetting và các settings khác tùy iOS version. Ngay cả khi authorizationStatus authorized, người dùng có thể tắt âm thanh, ẩn bản xem trước hoặc bật Focus.

### 13.2. Quyền hiển thị khác APNs registration

- requestAuthorization là xin phép **hiển thị** notifications.
- UIApplication.registerForRemoteNotifications đăng ký nhận remote notifications và lấy APNs device token theo callback.
- Việc nhận token **không thay thế** user alert authorization.
- Việc user denied alerts không nhất thiết làm mất khả năng đăng ký nhận remote notifications; xử lý background pushes có policy/độ tin cậy riêng.
- APNs token không phải access token, cũng không chứng minh account nào đang đăng nhập.

## 14. Swift: đọc trạng thái trước khi xin quyền

Ví dụ service độc lập với UI:

~~~swift
import Foundation
import UserNotifications

enum NotificationPermissionState {
    case notAsked
    case denied
    case fullAuthorization
    case quietAuthorization
    case temporaryAuthorization
    case unknown
}

struct NotificationPermissionService {
    func current() async
        -> NotificationPermissionState {
        let settings = await UNUserNotificationCenter
            .current()
            .notificationSettings()

        switch settings.authorizationStatus {
        case .notDetermined:
            return .notAsked
        case .denied:
            return .denied
        case .authorized:
            return .fullAuthorization
        case .provisional:
            return .quietAuthorization
        case .ephemeral:
            return .temporaryAuthorization
        @unknown default:
            return .unknown
        }
    }
}
~~~

**Ý nghĩa:** Nếu status là denied, hiển thị trạng thái và lựa chọn mở Settings; không gọi requestAuthorization vào mỗi lần user quay về từ background. Nếu là provisional, giải thích thông báo đang phát theo kiểu ít gây gián đoạn và cho người dùng quyết định có muốn fully authorize hay không.

### 14.1. Đọc trạng thái theo thời điểm

Thông tin có thể thay đổi ngoài app qua Settings. Khi UIApplication/scene trở lại active, lấy lại UNNotificationSettings. Không sử dụng một cached Boolean từ lần đăng nhập trước làm nguồn sự thật suốt nhiều ngày.

### 14.2. Tính tương thích API

Code async/await yêu cầu phiên bản iOS/Swift phù hợp với deployment target. Nếu dự án hỗ trợ phiên bản cũ, dùng callback-based getNotificationSettings và requestAuthorization hoặc availability wrapper tương ứng. Test warning/strict concurrency với Xcode SDK thực tế.

## 15. Swift: chỉ xin quyền khi user chủ động chọn bật

Một service điều phối cần tách **kiểm tra** và **yêu cầu**:

~~~swift
import UIKit
import UserNotifications

@MainActor
final class NotificationPermissionCoordinator {

    private let service = NotificationPermissionService()

    func userTappedEnableAlerts() async {
        let state = await service.current()

        switch state {
        case .notAsked:
            do {
                let granted = try await
                    UNUserNotificationCenter.current()
                        .requestAuthorization(
                            options: [.alert, .badge, .sound]
                        )
                // Query settings lại thay vì suy từ
                // granted rằng mọi banner/sound được bật.
                let updated = await service.current()
                render(updated, requestResult: granted)
            } catch {
                // Không gọi request lại vô hạn.
                renderError("PERMISSION_REQUEST_ERROR")
            }

        case .denied:
            showOptionalSettingsExplanation()

        case .fullAuthorization:
            showAuthorizedPreferences()

        case .quietAuthorization:
            explainQuietDeliveryAndOptions()

        case .temporaryAuthorization:
            explainTemporaryAuthorization()

        case .unknown:
            showSafeFallback()
        }
    }

    private func render(
        _ state: NotificationPermissionState,
        requestResult: Bool
    ) {
        // Repository/UI thực sự do app triển khai.
    }

    private func renderError(_ code: String) { }
    private func showOptionalSettingsExplanation() { }
    private func showAuthorizedPreferences() { }
    private func explainQuietDeliveryAndOptions() { }
    private func explainTemporaryAuthorization() { }
    private func showSafeFallback() { }
}
~~~

**Lưu ý:**

- Đây là ví dụ về control flow; ứng dụng phải thực sự nối nút UI vào userTappedEnableAlerts.
- requestAuthorization trả kết quả xin quyền, nhưng vẫn nên kiểm tra lại UNNotificationSettings để thấy provisional/alert/sound khác nhau.
- Không gọi requestAuthorization khi View được tạo/refresh hoặc mỗi lần app foreground.
- Khi error, không kết luận chắc user denied; hiển thị fallback, log mã lỗi an toàn và kiểm tra lại settings.
- Với Swift strict concurrency, tích hợp MainActor/state holder phù hợp SDK; không giữ UIWindow/UIViewController không còn tồn tại.

### 15.1. Quyền từ chối trên iOS không có “force ask again”

Khi status .denied, một lời gọi requestAuthorization nữa thường **không hiện hộp thoại cấp quyền ban đầu**. Người dùng thay đổi qua Settings. Hãy đưa ra đường dẫn tùy chọn, không đặt một màn hình chặn để bắt họ bật.

### 15.2. Dù granted = true vẫn không hứa popup tức thì

User có thể đã bật Focus, Scheduled Summary, ẩn preview, tắt sound/badges hoặc app đang foreground. Quá trình gửi push cũng có thể gặp network/APNs delay. Đừng chuyển UI thành “Thông báo chắc chắn xuất hiện ngay”.

## 16. iOS provisional authorization và chiến lược quiet-first

Trên phiên bản iOS hỗ trợ, ứng dụng có thể xin **provisional authorization** cho quiet notifications trong tình huống phù hợp, không đưa ra hộp thoại interruptive authorization thông thường ngay từ đầu.

~~~swift
import UserNotifications

func requestQuietDeliveryIfAppropriate() async
    throws -> Bool {
    try await UNUserNotificationCenter.current()
        .requestAuthorization(
            options: [.provisional, .alert, .badge, .sound]
        )
}
~~~

**Không coi provisional là mẹo né quyền.** Chỉ dùng nếu tính năng thực sự cần một trải nghiệm thử thông báo ít gây gián đoạn, có cơ sở rõ ràng về lợi ích, và người dùng có thể kiểm soát. Khi ứng dụng muốn chuyển sang thông báo nổi bật:

- Giải thích giá trị của alerts trong bối cảnh có ý nghĩa.
- Đọc lại authorizationStatus; nếu provisional, tôn trọng quiet delivery hiện tại.
- Cho người dùng chủ động mở Notification Settings hoặc flow chính thức phù hợp.
- Không hứa lời gọi API sẽ luôn bật banner hoặc luôn xuất hiện một permission prompt mới.
- Đo tác động đến sự hài lòng và opt-out chứ không chỉ tỉ lệ người dùng nhấn Allow.

### 16.1. Provisional không đồng nghĩa denied

Nếu provisional, hệ thống có thể giao notification vào Notification Center một cách ít gây gián đoạn. App nên mô tả **“đang nhận thông báo theo cách yên lặng”** thay vì “đang tắt hoàn toàn”.

### 16.2. Ephemeral trong App Clips

Authorization .ephemeral có ngữ nghĩa đặc thù cho App Clips và thời hạn của hệ thống. Không dùng nó làm một quyền lâu dài của ứng dụng đầy đủ. Khi một App Clip chuyển sang app hoàn chỉnh, đọc lại trạng thái mới theo OS và thiết kế onboarding phù hợp.

## 17. iOS: critical alerts, time-sensitive và Focus

Không phải mọi notification đều có cùng mức khẩn cấp:

| Mức độ | Use case và policy |
| --- | --- |
| Passive | Thay đổi ít khẩn cấp, không nên gây gián đoạn |
| Active | Sự kiện người dùng muốn được biết thông thường |
| Time-sensitive | Sự kiện thật sự cần phản ứng kịp thời; chịu cài đặt/user controls, không phải marketing |
| Critical | Chỉ với entitlement/capability đặc biệt được Apple cấp và quyền liên quan; không tự ý coi là có sẵn |

**Không đặt mọi thông báo “Báo cáo đã duyệt” thành critical hoặc time-sensitive** chỉ để vượt Focus. Người dùng có quyền sắp xếp mức độ ưu tiên; lựa chọn kỹ thuật phải phản ánh mức độ khẩn cấp thực tế.

### 17.1. Focus, Scheduled Summary và sound

Với authorizationStatus .authorized, notification vẫn có thể bị:

- Focus/Do Not Disturb giảm gián đoạn;
- Scheduled Summary gom hiển thị theo thời điểm;
- User tắt sound hoặc badge;
- Lock screen previews bị ẩn;
- Apple Intelligence/thiết bị tùy chọn chế độ tóm tắt, ưu tiên hoặc lọc;
- App đang foreground và delegate quyết định cách trình bày.

**Không có API phổ thông để ép user bỏ Focus nhằm đảm bảo banner.** Đường thay thế phải là in-app activity list.

### 17.2. Không xin Critical Alerts entitlement chỉ để tăng tỷ lệ mở

Critical Alerts là trường hợp được cấp riêng theo mục đích. Cần đánh giá nhu cầu, điều kiện entitlement, giải thích quyền và kiểm thử. Hầu hết cập nhật nghiệp vụ thông thường không phù hợp.

## 18. iOS: mở Settings khi người dùng yêu cầu

~~~swift
import UIKit

@MainActor
func openMyAppSettings() {
    guard let url = URL(
        string: UIApplication.openSettingsURLString
    ) else {
        return
    }

    UIApplication.shared.open(
        url,
        options: [:],
        completionHandler: nil
    )
}
~~~

Mã chuyển tới **trang Settings của ứng dụng**, không tự bật quyền. Để đảm bảo UX tốt:

1. Trước khi mở Settings, nói rõ người dùng có thể bật thông báo ở đó.
2. Có nút Hủy/Để sau hoạt động bình thường.
3. Không mở Settings ngay sau khi người dùng bấm Deny.
4. Khi user trở lại, đọc lại UNNotificationSettings.
5. Nếu status vẫn denied, không lặp lại pop-up yêu cầu mở Settings.
6. Nếu app hỗ trợ API Settings chuyên biệt ở OS mới, kiểm tra availability và fallback; không hardcode deep link nội bộ không công khai.

### 18.1. Không nhận completion của open() làm bằng chứng cấp quyền

Completion của UIApplication.open chỉ cho biết hệ thống đã xử lý lời yêu cầu mở URL, không nói user có bật notification hay không. Đọc permission settings lại sau khi app active.

## 19. iOS foreground notification và UNUserNotificationCenterDelegate

Một notification có thể đến khi app đang mở. Ứng dụng có thể cần quyết định hiển thị banner, sound hoặc chỉ cập nhật danh sách.

~~~swift
import Foundation
import UserNotifications

final class ReportNotificationDelegate:
    NSObject, UNUserNotificationCenterDelegate {

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler:
            @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        // Nếu màn hình đang hiển thị chính R-104,
        // có thể cập nhật UI thay vì banner trùng.
        // Một lựa chọn product-specific ví dụ:
        if #available(iOS 14.0, *) {
            completionHandler([.list, .banner])
        } else {
            completionHandler([.alert])
        }
    }

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse,
        withCompletionHandler completionHandler:
            @escaping () -> Void
    ) {
        // Parse route/opaque IDs, đưa vào app router.
        // AuthN/AuthZ phải được kiểm tra tại API.
        // Không tin raw payload là authority.
        completionHandler()
    }
}
~~~

**Giới hạn:** Ví dụ giữ UI đơn giản, chưa có router hoặc product preference. Với code thực tế cần theo dõi scene/foreground state, account và loại event. Delegate phải được gán vào UNUserNotificationCenter đúng giai đoạn khởi tạo app theo tài liệu Apple, không tạo một delegate local rồi bị ARC giải phóng.

### 19.1. Tapping một notification không cấp quyền truy cập report

Nếu payload chứa reportId R-104 nhưng Bình đang đăng nhập B/Y, tap không được mở dữ liệu của An. App router phải kiểm tra account, tenant, session generation và gọi API kiểm tra quyền trước khi hiển thị dữ liệu nhạy cảm.

### 19.2. Completion handlers cần được gọi đúng contract

Không giữ completion vô thời hạn khi đang đợi network; có thể xử lý route theo bounded flow, ghi intent an toàn và hoàn tất callback khi thích hợp. Không gọi completion hai lần.

## 20. FCM/APNs token và quyền thông báo là hai luồng riêng

**Android:** Firebase Cloud Messaging (FCM) registration token dùng để định tuyến messages. Khi dùng FCM, notification payload và data payload có đường xử lý khác nhau tùy app state; Android runtime permission quyết định khả năng hiển thị non-exempt notifications. Một FCM token hợp lệ **không có nghĩa app được post banner**.

**iOS:** Đăng ký remote notifications nhận APNs device token qua UIApplicationDelegate callbacks. Xin alert authorization từ UNUserNotificationCenter là một bước khác; token không đại diện cho permission status hoặc user identity.

### 20.1. Sơ đồ tách đăng ký và hiển thị

~~~mermaid
flowchart LR
    DEVICE["Thiết bị, app instance"] --> TOKEN["FCM/APNs registration token"]
    TOKEN --> BIND["Backend device/account binding"]
    EVENT["Server event"] --> POLICY["Subscription + privacy policy"]
    POLICY --> SEND["Provider delivery request"]
    BIND --> SEND
    SEND --> OS["Android/iOS notification subsystem"]
    OS --> GATE["OS authorization + channels/settings + Focus"]
    GATE --> DISPLAY["Possible notification presentation"]
    EVENT --> API["Canonical activity/inbox API"]
    API --> SCREEN["In-app activity screen"]
~~~

**Hai đường song song:** Push là cơ hội hiển thị nhanh; API hộp thư là nguồn sự thật cho user.

### 20.2. Backend cần gắn token với trạng thái nào?

Không cần lưu nguyên trạng thái OS denied trong cơ sở dữ liệu server để **bảo đảm** có thể gửi alert, vì user có thể thay đổi nó ngoài app và backend không được một xác nhận bảo đảm hiển thị. Có thể báo telemetry consent state/coarse settings phù hợp privacy policy để điều chỉnh gửi thông báo không cần thiết; cốt lõi là **subscriptions + account/device binding + canonical data**.

### 20.3. Token rotation

FCM/APNs tokens có thể thay đổi khi cài lại, restore, nâng cấp, đổi device hoặc theo quản lý provider. Backend phải cập nhật binding khi nhận token mới và xóa/revoke token không còn hợp lệ. Không dùng token cũ như mật khẩu hoặc một ID người dùng vĩnh viễn.

## 21. FCM notification payload khác data payload

Đối với Android, việc gửi message từ backend không mặc định cho app quyền được hiển thị:

| Kiểu gửi | Lưu ý |
| --- | --- |
| Notification message | SDK/OS có thể tự xử lý hiển thị trong một số trạng thái app; vẫn tuân OS permission/channels |
| Data message | App nhận data khi hệ thống giao message, cần tự quyết định xử lý/hiển thị; vẫn chịu hạn chế background và delivery không chắc |
| Mixed notification + data | Cách data đến app phụ thuộc foreground/background/click flow; kiểm thử kịch bản |
| High-priority FCM | Dành cho use case user-visible thật, không hứa vượt quota/Doze hoặc permission |
| Local notification | App tự đăng notification qua NotificationManager; vẫn cần OS permission trên Android 13+ |

**Không dùng data-only push như mẹo vượt lựa chọn từ chối của người dùng:** Nếu user không muốn nhận thông báo, đừng chuyển sang cách hiển thị khác trái ý họ. Data-only push cũng không là phương án transaction/realtime delivery chắc chắn.

### 21.1. Các lỗi dễ nhầm

- FCM console báo gửi thành công ≠ thiết bị đã hiển thị banner.
- FCM token được lưu ≠ user đã bật notifications.
- App nhận data message ≠ notification đã hiển thị.
- Không có popup ≠ permission chắc chắn denied.
- Một notification được mở ≠ người dùng đã đọc đầy đủ nội dung sự kiện.
- Android channel importance thấp ≠ toàn bộ app global disabled.

## 22. APNs và iOS background notifications không thay thế quyền hiển thị

iOS hỗ trợ background notification như một tín hiệu có thể đánh thức app theo điều kiện, ví dụ payload có content-available và headers đúng loại.

~~~json
{
  "aps": {
    "content-available": 1
  },
  "event": "activity-index-changed",
  "version": "v45"
}
~~~

Mẫu payload là ví dụ, không chứa nội dung khách hàng, token hoặc ảnh. Background pushes có thể bị throttle/delay/drop, chịu hệ thống và user/device conditions; không đảm bảo được xử lý mỗi lần gửi.

**Không suy** rằng denied alert permission có nghĩa app không thể có network data hoặc background event nào; nhưng cũng không được bảo đảm background push luôn đến. Foreground inbox reconciliation vẫn phải hoạt động.

### 22.1. Notification Service Extension và privacy

Notification Service Extension có thể sửa nội dung push cho một số use cases được hỗ trợ, nhưng không phải công cụ vượt user permission hoặc thay nền tảng lưu trữ bền vững. Tránh giải mã/ghi log nội dung nhạy cảm không cần thiết trong extension; extension có thời gian/tài nguyên hạn chế.

### 22.2. Rich content và lock screen

Đừng gửi full report body, tên khách hàng nhạy cảm, GPS, file URL có chữ ký hoặc ảnh chứng cứ trong push payload. Khi cần hiển thị chi tiết, dùng opaque reportId và fetch sau khi user đã mở app, xác thực và được cấp quyền.

## 23. User preference bên trong app khác OS permission

Một người dùng có thể muốn:

- Nhận thông báo duyệt báo cáo: **Có**.
- Nhận thông báo bình luận: **Không**.
- Nhận thông báo đồng bộ hoàn tất: **Chỉ trong ứng dụng**.
- Email summary: **Có**.
- Banner push OS: **Đang tắt**.

Đây không phải một Boolean. Một mô hình:

~~~text
NotificationPreferences(accountId, tenantId):
    approvalEvents: PUSH_AND_INBOX
    commentEvents: INBOX_ONLY
    syncEvents: INBOX_ONLY
    digestEmail: OPT_IN
    quietHours: optional
    version: 7

OSNotificationCapability(deviceInstance):
    androidAppEnabled
    androidRuntimeGranted
    androidChannels
    iosAuthorizationStatus
    iosAlertSetting
    iosSoundSetting
    refreshedAt
~~~

**Không lưu OS capability như một tùy chọn server có hiệu lực vĩnh viễn**. Device settings có thể đổi độc lập. Server preferences là các lựa chọn sản phẩm, còn OS API quyết định quyền hiển thị thực tế tại thiết bị.

### 23.1. Thứ tự ưu tiên chính sách

1. Server chỉ phát event user có quyền xem.
2. Respect unsubscribe/preferences của user.
3. Respect account/device binding của token.
4. Request OS presentation theo app-level permission/channel/category.
5. OS quyết định thực tế hiển thị theo Focus, summary, settings.
6. In-app inbox giữ canonical event state không phụ thuộc push.

### 23.2. Tính năng không phụ thuộc vào alert

Ví dụ: khi An đã bật theo dõi R-104 nhưng OS notification bị denied, vẫn lưu subscription trên server. App có thể hiển thị “Bạn đang theo dõi báo cáo; cảnh báo ngoài ứng dụng đang tắt” và cung cấp cài đặt riêng. Không tự gỡ subscription chỉ vì OS permission denied, trừ khi người dùng thực sự bỏ theo dõi.

## 24. Tab Hoạt động là đường thay thế bắt buộc

Trong FieldReports, tab **Hoạt động** phải hoạt động khi:

- User denied OS notifications;
- App bị force quit hoặc mất mạng;
- FCM/APNs message không được giao;
- Push bị gộp/throttle;
- User bật Focus/Notification Summary;
- User đã thay điện thoại;
- Notification bị người dùng dismiss;
- Notification payload bị hệ thống/SDK xử lý khác mong đợi.

### 24.1. Kiến trúc canonical activity feed

~~~mermaid
sequenceDiagram
    participant S as Backend event store
    participant PUSH as APNs/FCM
    participant OS as Mobile OS
    participant APP as FieldReports
    participant DB as Local activity cache
    S->>S: Store event E-104, version V45
    S->>PUSH: Send optional opaque hint
    PUSH-->>OS: Delivery best effort
    Note over OS: Có thể không hiển thị/không giao
    APP->>S: GET activities after cursor V44
    S-->>APP: Events + canonical cursor V45
    APP->>DB: Commit idempotently
    APP-->>APP: Render Activity tab
~~~

**Bất biến:** Nếu notification E-104 không được gửi hoặc không đến, R-104 vẫn có trạng thái đúng trên server và được client đọc lại khi người dùng mở app.

### 24.2. Đã đọc/Chưa đọc khác banner seen

Một người dùng đã nhận banner không đồng nghĩa đã đọc và hiểu event. Hộp thư có read marker nghiệp vụ độc lập, không đồng bộ read=true chỉ vì OS báo push delivery accepted.

### 24.3. In-app inbox cần hỗ trợ offline

Khi đang offline, hiển thị cache đã có cùng thời điểm đồng bộ cuối, không dựng event mới giả. Khi có mạng, reconcile theo cursor/version và xử lý duplicates bằng event ID.

## 25. Thiết kế UI khi permission denied hoặc bị tắt

Không nên làm permission trở thành lỗi chặn.

| Bối cảnh | Thông điệp và hành động đúng |
| --- | --- |
| Chưa từng hỏi | “Bật để nhận cập nhật báo cáo ngoài ứng dụng” + Bật/Để sau |
| Android/iOS đã từ chối | “Thông báo trên thiết bị đang tắt; cập nhật vẫn có trong Hoạt động” + Mở Cài đặt tùy chọn |
| Android tắt channel COMMENTS | “Bình luận đang tắt ở cài đặt kênh” + Mở cài đặt kênh |
| iOS provisional | “Thông báo hiện đang gửi một cách yên lặng” + Giải thích lựa chọn |
| Đã authorized, không thấy banner | Kiểm tra Focus, sound, channel, provider state; không gán lỗi cho permission một cách vội vàng |
| User chọn không nhận marketing | Tôn trọng tùy chọn, không mở OS permission để ép |
| User quay lại từ Settings | Đọc lại OS state, cập nhật UI, không tự khởi chạy dialog |
| App offline | Hiện local cache, pending state và Retry khi có mạng |

**Không nói** “Nếu không bật thông báo, bạn sẽ mất báo cáo” trong khi backend vẫn giữ báo cáo. Chỉ nêu hạn chế thực tế: user có thể không được nhắc kịp thời ngoài ứng dụng.

## 26. Cập nhật permission state khi app foreground trở lại

User có thể rời FieldReports, vào Settings và tắt toàn bộ notifications, tắt channel riêng, hoặc chuyển từ provisional sang authorized. Cache trong ViewModel sẽ cũ.

### 26.1. Android lifecycle

Trong Activity.onResume hoặc app process lifecycle observer, đọc lại:

- NotificationManagerCompat.areNotificationsEnabled().
- Android 13+ POST_NOTIFICATIONS runtime grant.
- NotificationChannel importance với channels đang sử dụng.
- User preferences trong domain repository.

Không tự gọi permissionLauncher.launch từ onResume: vòng lặp Settings → app → dialog sẽ gây phiền và có thể bị coi như ép quyền.

### 26.2. iOS SwiftUI: scenePhase

~~~swift
import SwiftUI

struct NotificationSettingsView: View {
    @Environment(\.scenePhase)
    private var scenePhase

    @State private var permissionLabel =
        "Đang kiểm tra quyền"

    private let permissions =
        NotificationPermissionService()

    var body: some View {
        VStack {
            Text(permissionLabel)
            Text(
                "Các cập nhật vẫn có trong tab Hoạt động."
            )
        }
        .task {
            await reload()
        }
        .onChange(of: scenePhase) { phase in
            if phase == .active {
                Task {
                    await reload()
                }
            }
        }
    }

    @MainActor
    private func reload() async {
        let status = await permissions.current()

        switch status {
        case .notAsked:
            permissionLabel = "Chưa yêu cầu"
        case .denied:
            permissionLabel = "Thông báo đang tắt"
        case .fullAuthorization:
            permissionLabel = "Đã cho phép"
        case .quietAuthorization:
            permissionLabel = "Đang nhận yên lặng"
        case .temporaryAuthorization:
            permissionLabel = "Quyền tạm thời"
        case .unknown:
            permissionLabel = "Chưa xác định"
        }
    }
}
~~~

**Giới hạn:** Đây là skeleton SwiftUI; API onChange(of:perform:) có thay đổi signature/overloads theo phiên bản iOS. Khi dùng iOS 17+ overload mới hoặc hỗ trợ deployment cũ, điều chỉnh code theo SDK. View có thể task hủy khi biến mất; quyền vẫn phải đọc lại tại màn hình thực tế. Nếu nhiều scene, app-level observer có thể phù hợp hơn.

### 26.3. Race condition khi quay lại từ Settings

Nếu user bật quyền nhưng callback network tải preferences chưa xong, UI có thể nhấp nháy từ “Đã cho phép” sang “Đã tắt” do stale state. Tách OS permission snapshot khỏi server preference, gắn generation hoặc latest-request guard khi cập nhật UI.

## 27. Đổi tài khoản và đăng ký token an toàn

An (A/X) logout, Bình (B/Y) login trên cùng máy. Device push token có thể không thay đổi, nhưng **token-to-account binding** trên server phải thay đổi đúng quyền.

Quy trình đề xuất:

1. Khi đăng nhập A, app nhận/đọc device token, gửi tới backend qua authenticated endpoint với device instance ID theo policy.
2. Server gắn token với A/X, loại sự kiện được phép và metadata an toàn.
3. Khi A logout, app gọi unbind/revoke binding A nếu có mạng; nếu offline, lưu durable pending unbind và áp chính sách bảo vệ.
4. Trước khi bind B/Y, backend bảo đảm token không còn gắn với A/X theo thiết kế sản phẩm; không chỉ thêm B rồi tiếp tục gửi sự kiện A.
5. Khi token rotation, cập nhật binding và retire stale token.
6. Khi nhận notification tap, app xác thực principal hiện hành và fetch resource theo quyền, không tin payload đã qua APNs/FCM là authorization.
7. Nếu event A đến khi đang ở B, không hiển thị nội dung A. Có thể bỏ qua hoặc yêu cầu chuyển đúng tài khoản qua UI an toàn, không tự chuyển session.

### 27.1. Offline logout là trường hợp cần thiết kế riêng

Khi An logout offline, app không thể ngay lập tức nói server đã xóa token binding A. Cần:

- Xóa/khóa local user data A theo retention chính sách;
- Đánh dấu unbind pending và retry có kiểm soát khi online;
- Tránh trình bày push payload A trên account B nếu app có quyền can thiệp vào local handling;
- Thiết kế server payload **privacy-minimized** ngay từ đầu, vì OS có thể hiển thị remote alert trước khi app can thiệp;
- Không tuyên bố unbind thành công khi chưa có server ACK.

**Lý do push payload phải tối thiểu:** Khi thiết bị có thể nhận alert A sau logout offline, code app không kiểm soát được mọi thời điểm OS trình bày notification.

### 27.2. Backend AuthZ và tenant scope

Backend chỉ gửi event cho những principal có quyền nhận nó tại thời điểm gửi. Đừng chỉ lấy device token cũ của một report subscriber mà không kiểm tra việc report đã chuyển tenant, user bị remove khỏi project hoặc tài khoản đã bị vô hiệu hóa.

## 28. Deep link từ notification: điều hướng không phải phân quyền

Một notification action có thể yêu cầu mở report R-104. Dữ liệu payload là đầu vào từ bên ngoài, kể cả khi transport APNs/FCM hợp lệ.

~~~text
Notification tap
→ Parse eventId/reportId as untrusted input
→ Check active account and tenant
→ If login required, save safe pending route intent
→ Server GET report with current credential
→ Verify authorization and latest state
→ Navigate only if access permitted
→ Else show generic unavailable/permission message
~~~

**Không đưa toàn bộ nội dung report vào deep link query**, không log token, không để route bypass authorization. Mã sự kiện/ID có thể được dùng để fetch, không làm căn cứ tự cấp quyền.

### 28.1. Một notification có thể đã cũ

Người dùng tap notification “R-104 đã được duyệt” sau một tháng, nhưng report đã bị thu hồi/xóa. Màn hình phải lấy state hiện tại, không hiển thị trạng thái cũ như sự thật hiện hành.

### 28.2. Nhiều điểm vào

Thông báo có thể được mở khi process chưa chạy, có sẵn UI hoặc sau account switch. Coordinator phải xử lý at-most-once navigation per intent/generation, không tạo hai màn hình giống nhau vì cả launch intent và callback cùng xử lý một event.

## 29. Tần suất, mức độ ưu tiên và chống spam thông báo

Ngay cả khi được phép, app vẫn có thể khiến user tắt tất cả notifications vì gửi quá nhiều thông tin không thiết yếu. FieldReports có thể nhận 15 bình luận liên tiếp trên R-104; gửi 15 alert trong hai phút có thể là trải nghiệm kém.

### 29.1. Phân loại theo giá trị

| Loại | Ví dụ | Cách trình bày khuyến nghị |
| --- | --- | --- |
| Action required | Báo cáo bị từ chối, cần bổ sung trước hạn | Alert có liên quan, không lạm dụng urgency |
| Informational | Báo cáo được duyệt | Alert nếu user subscribe; luôn có inbox |
| Activity feed | Các bình luận nối tiếp | Group/coalesce, inbox cập nhật |
| Transfer progress | Upload 20%, 30%, 40% | In-app progress; OS notifications khi framework yêu cầu |
| Transfer complete | Gói offline sẵn sàng | Có thể alert một lần; inbox chứa trạng thái |
| Marketing | Feature mới/khuyến mãi | Consent preference riêng, dễ tắt |
| Security | Đăng nhập bất thường | Xem xét phương tiện bảo mật phù hợp, không chứa secret |
| Background diagnostic | Retry chunk lần thứ 3 | Không gửi push gây phiền, chỉ log mã/telemetry |

**Quy tắc:** Nội dung quan trọng phải nằm trong canonical event store, notification là một kênh trình bày có thể bị hạn chế.

### 29.2. Batching, grouping và collapse

- Android: NotificationCompat.Builder có groupKey khi nhóm các thông báo liên quan; channel dùng theo chủ đề ổn định. Nhớ tạo summary notification khi group behavior yêu cầu và kiểm tra trên OEM.
- iOS: UNNotificationContent.threadIdentifier cho phép nhóm thông báo liên quan; categoryIdentifier định nghĩa actions theo product.
- APNs/FCM collapse IDs có thể dùng để thay thế một tín hiệu **trạng thái mới nhất**, nhưng không được làm mất nghiệp vụ khi từng event cần ghi nhận.
- DND/Focus/quiet hours phải là preference không bị lách bằng cách thay channel/category ID.

### 29.3. Đo chất lượng thay vì chỉ tỉ lệ Allow

Quan sát số user tắt channel sau một tuần, số thông báo bị người dùng bỏ qua và tỉ lệ xem nội dung trong app. Không tối ưu tỷ lệ Allow bằng dark patterns hoặc gửi nội dung không liên quan chỉ để tăng engagement.

## 30. Analytics quyền thông báo: định nghĩa sự kiện đúng

Một hệ thống analytics nghiêm túc phải phân biệt:

| Event | Ý nghĩa |
| --- | --- |
| notification_education_viewed | User đã thấy lời giải thích của app |
| notification_education_later | User chọn để sau |
| notification_system_request_started | App đã yêu cầu system permission |
| notification_system_request_result | OS báo granted/denied hoặc error |
| notification_settings_opened | User chủ động mở OS settings |
| notification_capability_refreshed | App đã đọc lại state OS |
| notification_pref_changed | Preference loại thông báo thay đổi |
| notification_push_accepted_by_provider | APNs/FCM nhận gửi, chưa chứng minh device display |
| notification_in_app_item_read | User đã đọc event trong inbox |
| notification_open_action | App nhận tap/action; chưa chứng minh server AuthZ |
| notification_delivery_issue | Có chênh lệch ở phần có thể quan sát, không quy toàn bộ cho OS denied |

**Không có event chung “delivered” đủ tin cậy cho mọi nền tảng/trạng thái.** Tùy provider/OS có một số metrics, nhưng không đồng nhất với việc người dùng thực sự nhìn thấy hoặc đọc.

### 30.1. Privacy của analytics

Chỉ ghi mã event, trạng thái coarse-grained, OS/API version, latency và kết quả; không ghi raw APNs token/FCM token, tên khách hàng, report body, EXIF GPS, signed URL hay nội dung notification riêng tư. Nếu cần correlation, dùng opaque ID và chính sách retention hợp lý.

### 30.2. Không tạo kho lưu lựa chọn quyền vô thời hạn

Nếu user từng denied, app không nên vĩnh viễn gắn nhãn “chống thông báo” hay tự đồng bộ điều đó sang thiết bị khác. Trạng thái OS **theo thiết bị**, preferences **có thể theo account**; phải tách và đặt thời hạn dữ liệu theo nhu cầu sản phẩm.

## 31. Accessibility, ngôn ngữ và trải nghiệm cho nhiều người dùng

Quy trình xin quyền phải dễ hiểu với người dùng dùng VoiceOver, TalkBack, kích thước chữ lớn, switch control và giảm chuyển động.

- Nút chính có nhãn hành động rõ: **“Bật thông báo”**.
- Nút phụ **“Để sau”** có vai trò tương đương, dễ focus bằng screen reader.
- Không chỉ dùng màu xanh/đỏ để diễn đạt được cấp hoặc bị từ chối.
- Thông điệp thay thế phải nói rõ rằng tab Hoạt động vẫn xem được nội dung.
- Không khóa màn hình hoặc ẩn hành động Tiếp tục khi denied.
- Tên category/channel và preference không dùng thuật ngữ kỹ thuật khó hiểu như APNs token, background push.
- Khi trở về từ Settings, công bố thay đổi bằng thông báo accessibility phù hợp, không spam mỗi lần refresh.
- Trong hệ thống notification, tránh âm thanh/attention không cần thiết nếu user muốn ít bị gián đoạn.
- Dùng localization cho title/body; backend không lưu mã nội dung được ghép từ PII vào push payload.
- Hỗ trợ ngôn ngữ của tài khoản/thiết bị và fallback khi thiếu bản dịch; không hiển thị một chuỗi debug nhạy cảm.

### 31.1. Notification không phải cách duy nhất đáp ứng accessibility

Nếu người dùng có khó khăn khi nhìn banner hoặc bật Focus, ứng dụng vẫn phải có màn hình activity feed, unread counts, biểu tượng và cách đọc trạng thái. Một badge count cũng có thể bị tắt, nên không dựa hoàn toàn vào số badge.

### 31.2. Nội dung hành động trên lock screen

“Báo cáo của khách hàng ABC bị từ chối vì hồ sơ bệnh án thiếu...” có thể lộ dữ liệu nhạy cảm. Ưu tiên notification chung như “Có cập nhật mới cho báo cáo bạn đang theo dõi”; khi tap, yêu cầu xác thực và kiểm tra quyền trên server trước khi hiện chi tiết.

## 32. Kịch bản chức năng: từ notDetermined tới denied rồi bật qua Settings

### 32.1. Android 13+ targetSdk 33+

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as FieldReports
    participant OS as Android OS
    participant API as Backend
    U->>UI: Mở báo cáo R-104
    UI->>API: Load canonical activity
    API-->>UI: Current report/events
    U->>UI: Chọn Theo dõi phê duyệt
    UI-->>U: Giải thích quyền + Để sau
    U->>UI: Bấm Bật thông báo
    UI->>OS: Request POST_NOTIFICATIONS
    OS-->>U: Allow / Don't allow
    U->>OS: Don't allow
    OS-->>UI: Permission denied
    UI-->>U: Vẫn theo dõi; xem Hoạt động
    Note over UI: Không tự xin lại liên tục
    U->>UI: Sau đó chọn Mở cài đặt
    UI->>OS: ACTION_APP_NOTIFICATION_SETTINGS
    U->>OS: Bật app notifications
    OS-->>UI: User returns to app
    UI->>OS: Recheck runtime/app/channel
    UI-->>U: Đã bật nếu tất cả gates phù hợp
~~~

**Chú ý:** Android permission launcher false có thể có nhiều nguyên nhân; app dùng state hiện tại và quy tắc UX, không tự suy vĩnh viễn “never ask again”. Kịch bản quay lại Settings phải kiểm tra cả channel COMMENTS/APPROVAL.

### 32.2. iOS

~~~mermaid
sequenceDiagram
    actor U as An
    participant UI as FieldReports
    participant NC as UNUserNotificationCenter
    participant Settings as iOS Settings
    U->>UI: Bấm Theo dõi báo cáo
    UI->>NC: notificationSettings()
    NC-->>UI: notDetermined
    UI-->>U: Giải thích lợi ích, Để sau
    U->>UI: Bật thông báo
    UI->>NC: requestAuthorization(alert,badge,sound)
    NC-->>U: System permission prompt
    U->>NC: Don't Allow
    NC-->>UI: denied
    UI-->>U: Hoạt động vẫn có đầy đủ cập nhật
    Note over UI: Không gọi request lại để ép prompt
    U->>UI: Chọn Mở cài đặt
    UI->>Settings: openSettingsURLString
    U->>Settings: Bật notification cho app
    Settings-->>UI: Trở lại
    UI->>NC: notificationSettings()
    NC-->>UI: authorized / other settings
    UI-->>U: Cập nhật nhãn quyền và loại thông báo
~~~

**Tính đúng:** OS Settings có thể trả authorized nhưng sound/banners bị tắt, hoặc Focus đang bật. UX không khẳng định user chắc nhận được alert.

## 33. FieldReports: từ chối quyền nhưng không mất công việc

### 33.1. Dữ kiện

An đăng nhập account A, tenant X và tạo báo cáo R-104. Người dùng có thể theo dõi ba loại sự kiện:

- **APPROVAL:** R-104 được duyệt hoặc bị yêu cầu sửa.
- **COMMENT:** Đồng nghiệp có bình luận mới.
- **SYNC:** Attachment upload/server ACK hoàn tất.

An từ chối thông báo lần đầu trên Android 13 hoặc iOS. Sau đó An bật theo dõi phê duyệt nhưng để bình luận ở INBOX_ONLY. Một lúc sau server duyệt R-104 khi điện thoại offline. Ngày hôm sau An mở app, bật notification trong Settings. Cuối cùng An logout, Bình login B/Y; còn một push cũ cho A đang pending.

### 33.2. Kiến trúc đề xuất

~~~mermaid
flowchart TD
    ACTION["User subscribes to report R-104"] --> PREF["Per-account notification preferences"]
    SERVER["Canonical server events"] --> STORE["Activity store with event IDs/version"]
    STORE --> API["Get activity by cursor"]
    STORE --> PUSH["Optional APNs/FCM hint"]
    PREF --> PUSH
    PUSH --> OS["OS permission and presentation policy"]
    OS --> MAYBE["Possible banner/sound/badge"]
    API --> LOCAL["Account-scoped local activity cache"]
    LOCAL --> VIEW["Activity feed, always available"]
    USER["User permission decision"] --> OS
    USER --> PREF
~~~

### 33.3. Trạng thái dự kiến

| Bước | Permission/setting | Backend và UI |
| --- | --- | --- |
| 1. An chọn Không cho phép | OS denied | Subscription/report không bị hủy; inbox hoạt động |
| 2. An chọn APPROVAL follow | OS vẫn denied | Lưu preference, giải thích không có alert |
| 3. Server duyệt lúc offline | OS không hiện banner | Canonical event đã ở server; client fetch khi online |
| 4. An mở lại app | OS denied | Fetch cursor, cập nhật R-104 trong Hoạt động |
| 5. An mở Settings và bật | OS có thể authorized | Recheck OS/channel/alert settings; không giả banner đã được gửi |
| 6. An tắt COMMENTS | Product INBOX_ONLY | Không gửi push bình luận nhưng vẫn có inbox |
| 7. An logout offline | Server unbind có thể pending | Giảm payload nhạy cảm; queue unbind/reconcile |
| 8. Bình login | Account B/Y | Không nhận/open content A trong B dù token device còn |
| 9. Bình tap push cũ A | Payload chứa opaque ID | AuthZ deny/route an toàn, không mở R-104 |

### 33.4. Các luồng sai phải chặn

**Sai A — hệ thống hỏi quyền ngay khi app mở:** An chưa biết lợi ích, denial cao. Phải chờ opt-in theo ngữ cảnh.

**Sai B — denied đồng nghĩa cấm xem activity:** App khóa tính năng quan trọng. Phải cho xem canonical events trong app.

**Sai C — notification token tức quyền hiển thị:** Backend gửi dữ liệu nhạy cảm và dashboard nói delivered. Token và permission khác nhau.

**Sai D — dùng channel ID mới để vượt Settings:** User tắt COMMENTS, app tạo comments_urgent_2 rồi gửi tiếp. Đây là hành vi không tôn trọng lựa chọn.

**Sai E — account switch không unbind:** Bình nhìn thấy tên khách hàng của An trên lock screen. Backend phải có device binding lifecycle và payload tối thiểu.

## 34. Ma trận 64 ca kiểm thử xin quyền và từ chối

| Mã | Setup/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **NOT01** | Cài mới, chưa vào tính năng cần notification | Không hiện permission dialog khi launch |
| **NOT02** | User bấm Theo dõi R-104 | Có lời giải thích ngắn và lựa chọn Để sau |
| **NOT03** | User bấm Để sau | Không request OS, tính năng tiếp tục hoạt động |
| **NOT04** | User bấm Bật trên Android 13+ target 33+ | Launcher request POST_NOTIFICATIONS đúng lúc |
| **NOT05** | Android 13 user bấm Allow | Runtime grant được recheck và UI cập nhật |
| **NOT06** | Android 13 user bấm Don't allow | Không auto xin lại, inbox vẫn hoạt động |
| **NOT07** | Android 13 launcher callback false | Không suy nguyên nhân chắc chắn từ Boolean |
| **NOT08** | Android 13 shouldShowRationale false lần đầu | Không suy “vĩnh viễn từ chối” chỉ từ false |
| **NOT09** | Android 13 app target 32 | OS-controlled permission timing được test |
| **NOT10** | Android 12 trở xuống | Không gọi runtime POST_NOTIFICATIONS request |
| **NOT11** | Android 12 user tắt notifications trong Settings | areNotificationsEnabled false, fallback hoạt động |
| **NOT12** | Android 13+ app notification enabled nhưng channel COMMENTS tắt | Chỉ comments channel bị chặn; app báo đúng |
| **NOT13** | Channel chưa được tạo | Không nhầm với user denied |
| **NOT14** | Channel importance bị user giảm | Không tự tạo channel mới để vượt user |
| **NOT15** | Android 8+ post tới channel sai | Test phát hiện thiếu/sai channel |
| **NOT16** | Android nâng cấp 12→13, trước đó notifications bật | Pre-grant eligibility được test, không hardcode |
| **NOT17** | Android 12 notifications đã tắt → nâng 13 | Không tự cho rằng đã bật |
| **NOT18** | Android restore từ backup sang 13 | OS actual status là nguồn sự thật |
| **NOT19** | Android targetSdk 32→33 sau denial | Permission migration behavior được kiểm thử |
| **NOT20** | Android có DND, app permission granted | Không hứa banner/sound sẽ hiện |
| **NOT21** | Android user tắt app notification rồi bật trong Settings | onResume đọc lại app/runtime/channel |
| **NOT22** | Android Settings không resolve theo OEM | Có fallback, không crash |
| **NOT23** | Android FGS sau POST_NOTIFICATIONS denial | FGS đúng contract; không dùng như bypass |
| **NOT24** | Android media session exemption | Không áp miễn trừ cho báo cáo thường |
| **NOT25** | Android FCM token tồn tại nhưng permission denied | Không báo token = permission granted |
| **NOT26** | Android FCM notification message khi foreground | Kiểm tra app handler/presentation |
| **NOT27** | Android FCM notification message khi background | Kiểm tra OS/SDK + permission/channels |
| **NOT28** | Android FCM data-only message | Không dùng để bypass denial |
| **NOT29** | Android Compose recomposition | Không launch request nhiều lần |
| **NOT30** | Android app quay lại sau Settings | Không tự prompt lại |
| **NOT31** | iOS status notDetermined, user chọn Để sau | Không requestAuthorization |
| **NOT32** | iOS user opt-in, chọn Don't Allow | status denied; inbox tiếp tục |
| **NOT33** | iOS denied, app gọi requestAuthorization liên tục | Test phát hiện UX sai |
| **NOT34** | iOS denied, user mở Settings có chủ đích | openSettingsURLString, không tự đổi quyền |
| **NOT35** | iOS trở lại từ Settings và vẫn denied | UI giữ fallback, không lặp pop-up |
| **NOT36** | iOS trở lại với authorized | Recheck authorization + alert/sound/badge |
| **NOT37** | iOS provisional authorization | UI ghi quiet delivery, không coi là denied |
| **NOT38** | iOS user muốn alert sau provisional | Có lựa chọn rõ, không hứa prompt bắt buộc |
| **NOT39** | iOS App Clip ephemeral | Trạng thái tạm thời không gán như permanent |
| **NOT40** | iOS Focus/Notification Summary bật | Authorized không được coi là guaranteed presentation |
| **NOT41** | iOS soundSetting off | Không nói đã bật âm thanh dù authorized |
| **NOT42** | iOS lock screen previews hidden | Push không ép hiển thị nội dung nhạy cảm |
| **NOT43** | iOS critical alert không có entitlement | Không bật chế độ tùy tiện |
| **NOT44** | iOS foreground willPresent delegate | Hoàn thành handler và có policy chống banner trùng |
| **NOT45** | iOS tap action khi user logout | Router kiểm tra account/AuthZ |
| **NOT46** | iOS APNs token có khi alert permission denied | Không suy đã được phép hiển thị |
| **NOT47** | iOS token rotation sau reinstall | Backend cập nhật binding, retire token cũ |
| **NOT48** | iOS silent push bị throttle/bỏ | Foreground API reconciliation vẫn đúng |
| **NOT49** | Server có event nhưng chưa gửi push | In-app feed vẫn hiển thị khi fetch |
| **NOT50** | Push được gửi nhưng không tới thiết bị | App không mất canonical business event |
| **NOT51** | Push được mở nhưng người dùng chưa xem đầy đủ | Read marker không tự động giả |
| **NOT52** | Server gửi 20 comment pushes liên tiếp | Group/coalesce phù hợp, không spam |
| **NOT53** | User tắt COMMENTS preference | Không gửi comment push; inbox vẫn giữ event |
| **NOT54** | User tắt app notifications nhưng bật APPROVAL pref | Hiển thị sự khác nhau, không xóa subscription |
| **NOT55** | User chuyển sang ngôn ngữ khác | Nội dung permission/inbox localize đúng |
| **NOT56** | TalkBack/VoiceOver đọc prompt | Nút Bật/Để sau rõ và có thể focus |
| **NOT57** | Dynamic Type lớn hoặc giao diện thu phóng | Không cắt nút Để sau |
| **NOT58** | An logout offline, backend token unbind chưa ACK | Có retry/policy và payload riêng tư |
| **NOT59** | Bình B/Y login sau An A/X | Device binding không leak sự kiện A |
| **NOT60** | Bình tap push A cũ | Server AuthZ chặn R-104 |
| **NOT61** | Deep link report đã xóa/thu hồi quyền | Hiển thị unavailable an toàn |
| **NOT62** | App bị kill, notification tap launch intent hai callback | Không navigate trùng |
| **NOT63** | Notification chứa tên khách hàng/ảnh trên lock screen | Privacy review fail, thay opaque content |
| **NOT64** | Quyền OS denied, báo cáo đã duyệt hoàn tất | Không false business failure; inbox cho thấy kết quả |

### 34.1. Chiến lược kiểm thử

**Unit tests:** mapping OS status → UX state, event preference, ID routing, account guard, telemetry semantics.

**Integration tests:** Android ActivityResult/NotificationManager/channel; iOS UNUserNotificationCenter mock adapter; backend token binding và inbox cursor.

**Device tests:** Android 8, 12, 13, 14/15 và nhiều OEM/targetSdk; iOS denied/provisional/authorized, App Clips khi sản phẩm dùng, Focus, lock screen và OS Settings.

**Fault injection:** Provider token invalid, push delayed, user logout offline, 403 trên notification tap, deep-link duplicate và offline cache version stale.

**Accessibility/privacy tests:** TalkBack, VoiceOver, font lớn, ngôn ngữ địa phương, lock screen privacy và không log push token/nội dung báo cáo.

**Quan trọng:** Không được đánh dấu FAIL cho nghiệp vụ chỉ vì một banner không xuất hiện khi user đã disabled hoặc OS quyết định hạn chế trình bày. Hãy kiểm tra canonical event và fallback UX.

### 34.2. Bảng theo dõi

~~~text
Case ID: NOTxx
Platform/OS/target: ...
App permission: ...
Channel/category/Focus: ...
User action: ...
Expected OS gate: ...
Expected in-app behavior: ...
Observed status: ...
Server event and account: ...
Verdict: PASS / FAIL
~~~

Không ghi device token, report body, tên khách hàng hoặc raw APNs/FCM payload nhạy cảm trong báo cáo kiểm thử.

## 35. Bảng quyết định triển khai theo trạng thái thực tế

Bảng này giúp đội Android/iOS đưa ra cùng một trải nghiệm người dùng dù API khác nhau.

| Điều kiện tại thời điểm user chọn theo dõi | Android | iOS | UI và backend |
| --- | --- | --- | --- |
| Chưa yêu cầu quyền | API 33+ có thể request POST_NOTIFICATIONS theo ngữ cảnh; API cũ kiểm tra Settings | notDetermined có thể requestAuthorization | Cho Bật/Để sau; không cản việc theo dõi |
| Quyền được cấp | Kiểm tra app-level và channel | authorized; kiểm tra alert/sound/badge | Áp preferences; không đảm bảo banner được phát |
| Được phép nhưng quiet | Channel importance thấp hoặc user settings | provisional hoặc Focus/summary | Mô tả “có thể hiển thị yên lặng” |
| User đã từ chối | Đọc runtime/app settings, xem rationale và lịch sử khi cần | denied | In-app feed còn; tùy chọn mở Settings |
| User tắt một category | Chỉ channel đó disabled | App preferences / iOS presentation settings | Không tự bypass hoặc re-create channel |
| User quay lại từ Settings | onResume đọc lại app/runtime/channel | app active/scenePhase đọc UNNotificationSettings | Cập nhật UI theo OS, không tự prompt |
| Token đã có nhưng OS denied | FCM token không phải quyền hiển thị | APNs token không phải quyền hiển thị | Provider request ≠ presentation |
| User đổi account | Rebind/remove FCM token theo server policy | Rebind/remove APNs token theo server policy | Không lộ push data của account cũ |
| Notification bị mất | Fetch activity feed theo cursor | Fetch activity feed theo cursor | Canonical business events vẫn xem được |
| Notification tap | Intent/deep link + auth check | UNNotificationResponse + auth check | Không bypass resource authorization |

### 35.1. Tài liệu thiết kế tối thiểu cần có

Một feature notification đáng phát hành phải có:

1. **Business value:** loại event nào, ai được nhận.
2. **Opt-in moment:** user action nào mở lời giải thích.
3. **OS mapping:** API/OS/targetSdk, provisional và channel rules.
4. **Denied UX:** thông báo trong ứng dụng hoạt động ra sao.
5. **Preference model:** chủ đề, quiet hours, channel/category policy.
6. **Delivery model:** canonical events, APNs/FCM token binding, retry/TTL.
7. **Privacy:** payload, lock screen, account switch.
8. **Deep-link security:** AuthN/AuthZ trên target resource.
9. **Metrics:** permission requested/granted, user opt-out, inbox use.
10. **Tests:** gồm permission denied, device settings, Focus, token stale và upgrade.

## 36. Bài tập thực hành: quyền thông báo không chặn quy trình báo cáo

### 36.1. Đề bài

Bạn là người phụ trách Settings và Hoạt động của FieldReports. Người dùng An dùng account A/tenant X, đang theo dõi báo cáo R-104. Backend lưu các sự kiện phê duyệt, bình luận và đồng bộ thành công; ứng dụng muốn gửi alert trên Android/iOS khi được phép. An có thể từ chối quyền, sau đó đổi ý trong Settings hoặc đăng nhập tài khoản khác trên cùng thiết bị. Hệ thống vẫn phải cho người dùng đọc mọi sự kiện có quyền truy cập từ tab Hoạt động.

Thiết kế cũ:

~~~text
onFirstLaunch:
    requestNotificationPermission()

onDenied:
    showBlockingDialog("Cần bật thông báo để dùng app")
    openSystemSettings()
    onResume: requestNotificationPermission()

onFCMToken:
    saveTokenToCurrentUserForever()

onReportApproved:
    sendPushWithFullCustomerNameAndSensitiveDescription()
    assumeProviderAcceptedMeansDeviceDisplayed()
    markEventRead()

onNotificationTap:
    openReportByIdWithoutServerAuthorization()

onAccountSwitch:
    keepOldDeviceBindingsAndAllCachedPayloads()
~~~

### 36.2. Nhiệm vụ dành cho người học

1. Giải thích ít nhất **12 lỗi** thiết kế cũ về quyền, UX, bảo mật, phân quyền và metrics.
2. Vẽ state machine riêng cho onboarding choice và OS permission.
3. Viết bảng trạng thái Android API 26–32 và 33+ cùng khác biệt targetSdk 32/33+.
4. Tạo manifest POST_NOTIFICATIONS và ba channels APPROVAL/COMMENTS/SYNC.
5. Viết Kotlin xin quyền qua ActivityResultContracts.RequestPermission theo user action.
6. Viết hàm kiểm tra app-level, runtime và channel enabled theo OS version.
7. Thiết kế luồng Settings Android khi user denied mà không tự mở vòng lặp.
8. Viết Swift đọc UNAuthorizationStatus, phân biệt notDetermined, denied, authorized, provisional, ephemeral.
9. Viết Swift xin quyền khi user chọn Bật; khi denied chỉ hiện lựa chọn Settings.
10. Giải thích vì sao iOS provisional không giống fully authorized và Focus không thể bị ép bỏ.
11. Nêu sự khác nhau giữa FCM/APNs token, OS authorization và business subscription.
12. Thiết kế push payload chỉ có opaque event/report ID, không chứa tên khách hàng.
13. Thiết kế canonical in-app feed với cursor/version và trạng thái read độc lập.
14. Đề xuất server rules cho account A/X logout offline, Bình B/Y login.
15. Thiết kế router notification tap có auth check; xử lý deep link đến report đã bị thu hồi.
16. Chọn ít nhất **30 ca trong NOT01–NOT64** phủ Android old/new/upgrade, iOS denied/provisional, Settings, Focus, token, account switch và offline.
17. Tạo tiêu chí chặn phát hành khi có dark pattern, dữ liệu nhạy cảm trên lock screen, false business failure hoặc truy cập trái quyền.
18. Nêu phương án đo opt-in **không** tối ưu bằng cách ép người dùng đồng ý.

### 36.3. Mẫu bài nộp

~~~text
A. Permission and UX
   platform, OS, targetSdk, OS status,
   user intent, system request, fallback UI

B. Notification architecture
   canonical server events
   → preference/device binding
   → APNs/FCM delivery opportunity
   → OS presentation gate
   + in-app activity feed

C. Security and account
   token binding/unbinding
   payload minimization
   report AuthZ on tap
   offline logout and stale callback guard

D. Test matrix
   NOTxx, device/OS, permission/channel/Focus,
   user action, expected UX, observed result, verdict

E. Release gates
   no blocking denied UX
   no cross-account leakage
   no false delivery/ack claim
   accessibility and fallback coverage
~~~

### 36.4. Tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự hoàn thành bài tập</summary>

**Đúng lúc xin quyền:** Khi An chủ động bật theo dõi hoặc cảnh báo có giá trị. Trình bày Bật/Để sau, không xin ở launch và không chặn việc xem R-104.

**Android:** Trên API 33+ khai báo POST_NOTIFICATIONS, xin bằng Activity Result API khi user action. Trên API dưới 33 kiểm tra notification settings thay vì runtime request. Android 8+ phải có channel. Android 13 targetSdk cũ có timing dialog và denial policy khác app target 33+. App/channel/permission phải được kiểm tra độc lập.

**iOS:** notDetermined có thể request; denied đưa user tới Settings **nếu họ muốn**; authorized không đảm bảo banner; provisional là quiet delivery; ephemeral cho App Clips và không là quyền dài hạn.

**Kiến trúc:** FCM/APNs token khác OS permission và account preference. Server event store + cursor tạo source of truth; push chỉ là best effort hint. Không coi provider accepted là user viewed.

**Bảo mật:** Payload tối thiểu, token binding theo account, unbind khi logout, tap qua AuthN/AuthZ. User B không được thấy dữ liệu A.

**Nghiệm thu:** Denied user vẫn hoàn thành toàn bộ nghiệp vụ; app không gây prompt loop; OS Settings change được refresh; no cross-tenant access.

</details>

## 37. Các lỗi thường gặp và cách chẩn đoán

### 37.1. “Request đã trả true nhưng không thấy banner”

Kiểm tra loại event đã được post hay chưa; Android channel existence/importance, app notification Settings, DND; iOS alertSetting, Focus, Notification Summary và foreground willPresent delegate. Kiểm tra provider delivery/payload riêng với permission. Đừng tự kết luận API permission bị lỗi.

### 37.2. “Không thấy hộp thoại hỏi quyền lần hai trên iOS”

Nếu status denied, không có cơ chế hợp lệ để bắt hệ thống hiện lại prompt cấp quyền ban đầu theo ý app. Chỉ người dùng có thể thay đổi trong Settings. Thiết kế denied UX không phụ thuộc vào request lại.

### 37.3. “Android API 32 máy Android 13 hiện dialog không đúng lúc”

Khi app target 32 trở xuống, OS kiểm soát timing gắn với Activity và channel creation. Nâng targetSdk/điều chỉnh flow theo Android 13; đừng kỳ vọng Activity Result launcher luôn có quyền kiểm soát như target 33+.

### 37.4. “Người dùng bật app notifications nhưng bình luận vẫn không hiện”

Kiểm tra channel COMMENTS có bị user tắt (IMPORTANCE_NONE) hoặc có ID đổi không. App-level enable không đồng nghĩa bật từng channel; tuyệt đối không tạo ID mới nhằm vượt lựa chọn cũ.

### 37.5. “FCM trả token nên backend nói user đã bật thông báo”

Token định tuyến không phải authorization. Backend cần tránh dùng số token như tỉ lệ consent hoặc số user nhìn thấy alert.

### 37.6. “User denied làm mất dữ liệu phê duyệt”

Nếu nghiệp vụ chỉ cập nhật trạng thái khi push đến, kiến trúc đang sai. Server giữ canonical event, app phải refresh theo cursor lúc foreground, độc lập notification permission.

### 37.7. “An logout nhưng Bình vẫn thấy push An”

Token có thể là device-scoped và chưa được unbind ở server, đặc biệt khi logout offline. Cần binding policy, privacy-minimized payload và xác minh lại quyền khi tap; không hiển thị chi tiết A trong session B.

### 37.8. “Khách hàng yêu cầu bật critical alerts cho mọi cập nhật”

Critical Alerts phải đáp ứng entitlement và điều kiện use case, không là cách tăng marketing delivery. Mỗi mức interruption có mục đích và người dùng có quyền kiểm soát.

### 37.9. “Analytics nói thông báo đã đọc ngay khi server gửi”

Provider accepted, device notification shown, notification tapped và business event read là những sự kiện khác nhau. Không gộp chúng vào một biến delivered=true.

### 37.10. “Permission dialog gây khó khăn cho người dùng đọc màn hình”

Kiểm thử TalkBack/VoiceOver, dynamic type, button labels, focus order và trạng thái không dùng màu đơn thuần. Đảm bảo người dùng có thể chọn Để sau và tiếp tục.

## 38. Checklist trước khi phát hành

### 38.1. Ngữ cảnh xin quyền

- [ ] App chỉ xin quyền khi user vừa yêu cầu giá trị notification cụ thể.
- [ ] Không request ngay lần đầu mở app chỉ vì user cài đặt.
- [ ] Có lời giải thích ngắn, đúng lợi ích và nội dung gửi.
- [ ] Có lựa chọn Để sau không bị che khuất hoặc làm khó.
- [ ] Chọn Để sau không bị ghi nhầm thành OS denied.
- [ ] Nếu denied, không mở permission/Settings liên tục.
- [ ] Không khóa đăng nhập, xem report hoặc đồng bộ vì OS notification bị tắt.
- [ ] Không dùng lời đe dọa mất dữ liệu để tăng opt-in.
- [ ] User có thể đổi preferences bất cứ lúc nào.
- [ ] Tần suất và mức độ ưu tiên notifications phản ánh giá trị thực.

### 38.2. Android

- [ ] Manifest khai báo POST_NOTIFICATIONS khi cần trên Android 13+.
- [ ] Có kiểm tra Build.VERSION trước runtime permission request.
- [ ] API 26+ có channel IDs ổn định và names có ý nghĩa.
- [ ] Channel importance phù hợp, không dùng max cho mọi event.
- [ ] Không đổi channel ID để vượt user channel denial.
- [ ] Android 13 targetSdk 33+ dùng Activity Result API đúng lifecycle.
- [ ] Android 13 targetSdk 32 trở xuống có migration/test timing.
- [ ] Android 12 trở xuống không request POST_NOTIFICATIONS runtime.
- [ ] Có kiểm tra NotificationManagerCompat.areNotificationsEnabled().
- [ ] Có kiểm tra runtime permission khi Android API 33+.
- [ ] Có kiểm tra channel importance theo loại sự kiện.
- [ ] Không suy shouldShowRequestPermissionRationale false là vĩnh viễn denied.
- [ ] Permission callback false không tự request lại ngay.
- [ ] Settings intent được mở chỉ theo user action.
- [ ] Khi Activity onResume, đọc lại permission/channel status.
- [ ] Có test OS upgrade, restore và nhiều OEM.
- [ ] Không lạm dụng FGS/media/call exemptions để lách quyền.
- [ ] FCM notification và data payload flow được test khi foreground/background.

### 38.3. iOS

- [ ] Dùng UNUserNotificationCenter để đọc authorization state.
- [ ] Xử lý đủ notDetermined, denied, authorized, provisional, ephemeral.
- [ ] Chỉ requestAuthorization khi có ngữ cảnh và user action phù hợp.
- [ ] Khi denied, không hứa hệ thống sẽ prompt lại.
- [ ] Settings được mở theo lựa chọn user, không có vòng lặp.
- [ ] Khi scene active, đọc lại UNNotificationSettings.
- [ ] Authorized không được xem như banner/sound guaranteed.
- [ ] Provisional được mô tả là quiet, không coi là full alert.
- [ ] App Clips ephemeral không được giả định tồn tại dài hạn.
- [ ] Focus, Notification Summary và previews được xét trong test.
- [ ] Critical Alerts/time-sensitive chỉ dùng với mục đích và entitlement thích hợp.
- [ ] UNUserNotificationCenterDelegate được giữ đúng lifecycle.
- [ ] Foreground presentation policy không tự tạo banner trùng.
- [ ] Delegate completion được gọi đúng một lần.
- [ ] APNs registration/token khác authorization của notifications.
- [ ] Token rotation/re-install/device switch có binding reconciliation.

### 38.4. Backend và riêng tư

- [ ] Có canonical event/activity store, cursor/version và dedup ID.
- [ ] In-app Hoạt động vẫn hoạt động khi denied hoặc push không đến.
- [ ] Read marker không bị đánh đồng với provider accepted.
- [ ] Preference loại notification được lưu riêng với OS permission.
- [ ] Device token binding được scope đúng account/tenant.
- [ ] Logout hoặc đổi account có unbind/rebinding policy, kể cả offline.
- [ ] Backend kiểm tra quyền report trước khi gửi event.
- [ ] Notification tap luôn qua session/AuthZ checks.
- [ ] Deep link IDs được coi là input không tin cậy.
- [ ] Push payload không chứa nội dung khách hàng, GPS hoặc credentials.
- [ ] Khóa màn hình không lộ dữ liệu nhạy cảm do notification.
- [ ] Không dùng data-only push để lách user denial.
- [ ] APNs/FCM không được xem như guaranteed-delivery transaction queue.
- [ ] Có grouping/coalescing chống spam, không làm mất canonical events.
- [ ] Logs/telemetry không chứa raw tokens, push body hoặc PII.
- [ ] Có chính sách retention và loại bỏ device tokens cũ.

### 38.5. Kiểm thử và UX

- [ ] Có test clean install, denied, granted và đổi Settings.
- [ ] Có test app permission granted nhưng channel/category bị tắt.
- [ ] Có test DND/Focus/summary và foreground notification.
- [ ] Có test denied mà nghiệp vụ vẫn hoàn thành.
- [ ] Có test push mất/delay và in-app reconciliation.
- [ ] Có test notification tap sau logout và account switch.
- [ ] Có test deep link report bị thu hồi quyền.
- [ ] Có test OS/targetSdk upgrade Android.
- [ ] Có test iOS provisional và App Clips nếu có use case.
- [ ] Có test callback/route trùng sau process restart.
- [ ] TalkBack/VoiceOver đọc nút Bật/Để sau rõ ràng.
- [ ] Dynamic Type/phóng chữ không làm mất hành động tiếp tục.
- [ ] Có localization và text dễ hiểu, không chỉ dùng màu thể hiện status.
- [ ] Release gate chặn dark patterns, false delivered và cross-account leakage.

## 39. Tài liệu tham khảo

Các quy định permission, notification UI, Focus và background delivery có thể thay đổi theo phiên bản Android/iOS, targetSdk, thiết bị và chính sách phát hành. Khi triển khai thực tế, kiểm tra lại tài liệu chính thức và thử trên thiết bị mục tiêu.

### 39.1. Android

1. [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission).
2. [Android Developers — Create and manage notification channels](https://developer.android.com/develop/ui/views/notifications/channels).
3. [Android Developers — Create a notification](https://developer.android.com/develop/ui/views/notifications/build-notification).
4. [Android Developers — Notification overview](https://developer.android.com/develop/ui/views/notifications).
5. [Android Developers — Activity result APIs](https://developer.android.com/training/basics/intents/result).
6. [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
7. [Android Developers — NotificationManager](https://developer.android.com/reference/android/app/NotificationManager).
8. [Android Developers — NotificationChannel](https://developer.android.com/reference/android/app/NotificationChannel).
9. [Android Developers — NotificationManagerCompat](https://developer.android.com/reference/androidx/core/app/NotificationManagerCompat).
10. [Android Developers — Settings actions](https://developer.android.com/reference/android/provider/Settings).
11. [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs).
12. [Android Developers — Notification permission behavior changes](https://developer.android.com/about/versions/13/behavior-changes-13#notification-permission).
13. [Android Developers — Device compatibility and testing](https://developer.android.com/training/testing).
14. [Firebase — Receive messages on Android](https://firebase.google.com/docs/cloud-messaging/android/receive).
15. [Firebase — Android client setup](https://firebase.google.com/docs/cloud-messaging/android/client).
16. [Firebase — Message types](https://firebase.google.com/docs/cloud-messaging/customize-messages/set-message-type).
17. [Firebase — Manage FCM tokens](https://firebase.google.com/docs/cloud-messaging/manage-tokens).
18. [Firebase — Message priority](https://firebase.google.com/docs/cloud-messaging/android/message-priority).

### 39.2. iOS

19. [Apple — Asking permission to use notifications](https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications).
20. [Apple — UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter).
21. [Apple — UNAuthorizationStatus](https://developer.apple.com/documentation/usernotifications/unauthorizationstatus).
22. [Apple — UNNotificationSettings](https://developer.apple.com/documentation/usernotifications/unnotificationsettings).
23. [Apple — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate).
24. [Apple — Handling notifications and actions](https://developer.apple.com/documentation/usernotifications/handling-notifications-and-notification-related-actions).
25. [Apple — Generating a remote notification](https://developer.apple.com/documentation/usernotifications/generating-a-remote-notification).
26. [Apple — Registering your app with APNs](https://developer.apple.com/documentation/usernotifications/registering-your-app-with-apns).
27. [Apple — Pushing background updates to your app](https://developer.apple.com/documentation/usernotifications/pushing-background-updates-to-your-app).
28. [Apple — Scheduling local notifications](https://developer.apple.com/documentation/usernotifications/scheduling-a-notification-locally-from-your-app).
29. [Apple — UNNotificationInterruptionLevel](https://developer.apple.com/documentation/usernotifications/unnotificationinterruptionlevel).
30. [Apple — Requesting critical alerts](https://developer.apple.com/documentation/usernotifications/unauthorizationoptions/criticalalert).
31. [Apple — UIApplication.openSettingsURLString](https://developer.apple.com/documentation/uikit/uiapplication/opensettingsurlstring).
32. [Apple — UIApplicationDelegate](https://developer.apple.com/documentation/uikit/uiapplicationdelegate).
33. [Apple — Focus and notifications design guidance](https://developer.apple.com/design/human-interface-guidelines/notifications).
34. [Apple — App Clips](https://developer.apple.com/documentation/appclip).
35. [Apple — UNNotificationContent](https://developer.apple.com/documentation/usernotifications/unnotificationcontent).
36. [Apple — UNNotificationCategory](https://developer.apple.com/documentation/usernotifications/unnotificationcategory).

### 39.3. Thiết kế, bảo mật và accessibility

37. [Apple — Human Interface Guidelines: Permissions](https://developer.apple.com/design/human-interface-guidelines/privacy).
38. [Android Developers — Permissions best practices](https://developer.android.com/training/permissions/usage-notes).
39. [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility).
40. [Apple — Accessibility](https://developer.apple.com/accessibility/).
41. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
42. [OWASP MASVS — Privacy](https://mas.owasp.org/MASVS/08-MASVS-PRIVACY/).
43. [OWASP MASTG — Mobile security testing](https://mas.owasp.org/MASTG/).
44. [Firebase — Cloud Messaging](https://firebase.google.com/docs/cloud-messaging).
45. [Apple — APNs provider API](https://developer.apple.com/documentation/usernotifications/setting-up-a-remote-notification-server).

## 40. Mười bất biến và kết luận

**I1 — Respect:** Denied là lựa chọn hợp lệ; app không được khóa nghiệp vụ hoặc ép mở Settings.

**I2 — Context:** Xin quyền khi user hiểu lợi ích, không hỏi vô cớ ở first launch.

**I3 — Independent gates:** OS permission, channel/category, push token và product preferences là các trạng thái khác nhau.

**I4 — Fresh observation:** Đọc quyền từ OS sau khi trở lại foreground; không tin cache permission từ hôm qua.

**I5 — Quiet semantics:** iOS provisional/Focus, Android channel importance và sound settings có thể giảm hiển thị dù app được phép.

**I6 — Canonical source:** Backend activity feed và cursor là nguồn sự thật; push chỉ là đường hiển thị best effort.

**I7 — Privacy:** Push payload tối thiểu; lock screen không chứa nội dung nhạy cảm; không log tokens hoặc report bodies.

**I8 — Account isolation:** Token binding, local notification cache và tap router không được trộn account A/X với B/Y.

**I9 — Secure routing:** Notification tap không tự cấp quyền; resource được server AuthN/AuthZ xác minh.

**I10 — Honest metrics:** Provider accepted, OS presented, user tapped và inbox read không phải một sự kiện.

**Tổng kết:** Trên Android, hãy dùng POST_NOTIFICATIONS đúng API 33+, quản lý notification channels và đọc lại trạng thái theo OS. Trên iOS, hãy phân biệt notDetermined, denied, authorized, provisional và ephemeral; khi từ chối, chỉ hướng dẫn mở Settings nếu user muốn. Trên cả hai nền tảng, **không biến notification permission thành điều kiện bắt buộc để sử dụng tính năng chính**. Xây một activity feed bền vững, dùng APNs/FCM như tín hiệu có thể không đến, bảo vệ dữ liệu riêng tư và kiểm tra quyền mỗi lần người dùng mở thông báo.
