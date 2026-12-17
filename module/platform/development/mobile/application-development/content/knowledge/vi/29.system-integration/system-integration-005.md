# Shortcuts, quick actions và điểm vào tác vụ thường dùng

## 1. Từ thao tác thường dùng đến điểm vào do hệ điều hành cung cấp

Người dùng có thể muốn **quét chứng từ**, **xem việc cần giao** hoặc **tiếp tục một tác vụ** mà không cần mở ứng dụng, đi qua màn tổng quan, rồi tìm nút. Android và iOS cung cấp nhiều **điểm vào bên ngoài màn hình hiện tại** như biểu tượng shortcut trên launcher, menu nhấn giữ biểu tượng ứng dụng, lệnh trong ứng dụng Shortcuts, Siri, widget hoặc liên kết hệ thống.

Điểm vào ngắn không có nghĩa **bỏ qua vòng đời ứng dụng**. Khi người dùng chạm vào một shortcut, ứng dụng có thể đang đóng hoàn toàn, tiến trình được tạo lại, cơ sở dữ liệu chưa mở, phiên đăng nhập đã hết hạn, quyền camera chưa được cấp, hoặc tài khoản khác đang hoạt động. Vì vậy shortcut chỉ nên **nêu ý định** rồi chuyển đến cùng luồng điều hướng/ủy quyền mà UI bình thường sử dụng.

**Ví dụ học tập (Delivery):** ứng dụng giao nhận thuộc module **MOBILE_APPLICATION_DEVELOPMENT** phục vụ nhân viên **A** của `org-1` được phép thao tác đơn **73**. Nhân viên **B** chỉ có quyền đơn **91** và dùng chung thiết bị sau khi A đăng xuất. Hai hành động hay dùng là **“Quét chứng từ”** và **“Công việc của tôi”**; hành động thứ ba **“Tiếp tục đơn”** chỉ hiện khi có ngữ cảnh được phép. Nếu B chạm một shortcut từng được tạo khi A đăng nhập, **B không được nhìn thấy đơn 73 hoặc tài liệu của A**. Nếu chưa cấp camera, shortcut phải dẫn tới luồng xin quyền có giải thích, không khởi động chụp lén.

Bài **“Shortcuts, quick actions và điểm vào tác vụ thường dùng”**, trong chương **“Tích hợp hệ điều hành”**, tập trung thiết kế và kiểm thử Android/iOS bằng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và khả năng chia sẻ chiến lược giữa hai nền tảng. Không đồng nhất shortcut với deep link, widget, push notification hoặc một job được phép chạy vô thời hạn; **mục tiêu là giúp người dùng mở đúng nhiệm vụ, đúng quyền và đúng trạng thái**.

Dữ kiện `A`, `B`, `org-1`, đơn 73/91, `install-01`, `proof-73`, `entry-42`, thời gian và các ngưỡng trong bài là **fixture giả định**, không phải tài khoản, đơn hàng hoặc SLA thật.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt Android **static, dynamic, pinned app shortcuts** và iOS **static/dynamic Home Screen quick actions**, **App Intents / App Shortcuts**.
2. Chọn điểm vào thích hợp cho hành động **ổn định** so với ngữ cảnh **phụ thuộc tài khoản**, giới hạn số mục và cách launcher hiển thị.
3. Khai báo Android `android.app.shortcuts` và tạo/cập nhật dynamic shortcuts bằng `ShortcutManagerCompat`; chỉ yêu cầu pin khi có tương tác của người dùng.
4. Khai báo iOS `UIApplicationShortcutItems`, cập nhật `UIApplication.shared.shortcutItems`, xử lý `UIScene.ConnectionOptions.shortcutItem` và callback khi app đã chạy.
5. Mô hình hóa một **EntryCommand** độc lập platform, validate input, trì hoãn route đến khi app/auth/DB sẵn sàng.
6. Không nhầm shortcut intent với **quyền truy cập backend**, quyền camera, quyền location hoặc thao tác gửi dữ liệu.
7. Xử lý **cold start, warm start, resume, process death, multiple scenes, notification/deep-link overlap** và idempotency.
8. Tránh rò rỉ dữ liệu khi pinned shortcut của A còn nằm trên Home Screen của thiết bị đang dùng B.
9. Test pure router/unit, Android instrumentation, iOS scene lifecycle và các hành vi khác nhau theo launcher/OS.
10. Thiết kế khả năng tiếp cận, cập nhật/ẩn shortcut, telemetry tối thiểu và bài thực hành xử lý các ca biên.

## 2. Từ vựng: “shortcut” có thể chỉ nhiều bề mặt khác nhau

| Bề mặt | Nền tảng | Nơi người dùng thấy | Cơ chế chính | Không phải |
| --- | --- | --- | --- | --- |
| **Static app shortcut** | Android 7.1+ (API 25+) | Menu nhấn giữ icon app trên launcher hỗ trợ | Manifest metadata và `res/xml/shortcuts.xml` | Lệnh được tạo tự động từ user session |
| **Dynamic app shortcut** | Android | Menu launcher, surfaces hỗ trợ | `ShortcutManager`/`ShortcutManagerCompat` | Dữ liệu riêng tư không thể lộ |
| **Pinned shortcut** | Android, launcher hỗ trợ | Icon riêng trên màn chính | User xác nhận pin hoặc tự kéo shortcut | Bản sao luôn biến mất khi logout |
| **Home Screen quick action static** | iOS/iPadOS | Menu nhấn giữ icon ứng dụng | `Info.plist: UIApplicationShortcutItems` | App Intent của Shortcuts app |
| **Home Screen quick action dynamic** | iOS/iPadOS | Cùng menu, theo trạng thái gần đây | `UIApplication.shared.shortcutItems` | Shortcut ghim vĩnh viễn như Android pinned |
| **App Shortcut / App Intent** | iOS/iPadOS, theo availability | Shortcuts app, Siri, Spotlight và các bề mặt hệ thống hỗ trợ | `AppIntent`/`AppShortcutsProvider` | UIKit `UIApplicationShortcutItem` |
| **Widget action** | Android/iOS | Widget trên Home Screen/Lock Screen khi hỗ trợ | App Widget/WidgetKit và intents/deep links | Đương nhiên có quyền chạy tác vụ nền |
| **Verified App Link / Universal Link** | Android/iOS | Liên kết trong ứng dụng khác/trình duyệt | URL/deep-link association và router | Shortcut đã xác thực danh tính người dùng |
| **Notification action** | Android/iOS | Thông báo OS | `PendingIntent`/`UNNotificationAction` | Cùng lifecycle và policy như launcher shortcut |

**Điểm tương đồng:** các bề mặt đều có thể mang ý định “mở danh sách công việc”. **Khác biệt quan trọng:** mỗi bề mặt có API đăng ký, trigger, availability, callback và chính sách hệ điều hành riêng. Không thể dùng cùng một đoạn code quản lý shortcut Android để hiển thị App Shortcut iOS, nhưng có thể dùng **cùng mô hình ý định và kiểm tra quyền**.

### 2.1. Một shortcut thường mở giao diện, không tự làm việc nghiệp vụ

Shortcut **“Quét chứng từ”** nên dẫn vào màn chuẩn bị camera, kiểm tra quyền và đợi người dùng chụp. Nó **không nên** chỉ vì user bấm icon mà lập tức gửi ảnh hoặc đánh dấu đơn 73 hoàn tất. Tương tự, App Intent có thể được hệ thống thực thi theo khả năng được khai báo, nhưng các thao tác nhạy cảm vẫn cần auth/confirm và tuân thủ thực thi nền của OS.

## 3. Phân loại điểm vào theo độ ổn định và độ nhạy cảm

| Action | Stable hay contextual? | Có nên đặt ngoài app? | Ràng buộc an toàn |
| --- | --- | --- | --- |
| `open_tasks` — Công việc của tôi | Stable | Có, static | Nếu chưa login → login; không nhúng ID đơn |
| `scan_proof` — Quét chứng từ | Stable | Có, static | Auth, camera permission, user chụp/xác nhận |
| `open_offline_queue` — Việc chờ đồng bộ | Stable | Có nếu người dùng thật cần | Account-scoped data, không tự gửi |
| `resume_order` — Tiếp tục đơn | Contextual | Chỉ cân nhắc dynamic | Định danh opaque, không lộ khách/địa chỉ; kiểm tra quyền |
| `call_customer` — Gọi khách | Contextual/nhạy | Tránh tự động thực thi từ shortcut | Phải kiểm tra quyền và có user confirmation |
| `delete_proof` — Xóa ảnh | Destructive | Thường không | Không chạy chỉ nhờ shortcut, bắt buộc xác nhận |
| `send_proof` — Gửi chứng từ | Business side effect | Chỉ mở màn review/gửi | File/owner/permission/backend idempotency |
| `toggle_background_location` | Permission-sensitive | Không tự bật quyền | OS permission và UX minh bạch |
| `show_help` — Trợ giúp | Stable | Có nếu phù hợp | Có thể mở khi chưa login |
| `open_order_73` | Contextual/PII risk | Không nên dùng tên/ID đơn lộ ra | Không phát tán data A sau logout |

**Quy tắc mặc định:** các shortcut trên launcher là **điểm vào UI**, không phải authorization hoặc lệnh gửi HTTP ngay khi app vừa mở. Giữ nội dung shortcut **ngắn, định danh ổn định, có thể hiểu không cần nhìn màn hình**. Hành động nhạy cảm cần một lớp xác nhận sau khi người dùng đã thấy trạng thái hiện tại.

### 3.1. Thực hiện user story trước khi cài SDK

Dùng ba command trong bài:

~~~text
EntryCommand:
  OpenTasks
  ScanProof
  ResumeOrder(orderRef: opaque reference)

Source:
  AndroidStatic | AndroidDynamic | AndroidPinned
  IOSQuickActionStatic | IOSQuickActionDynamic
  IOSAppIntent | NotificationTap | VerifiedLink

Session:
  account: A or B or anonymous
  tenant: org-1 when authenticated
  epoch: 7 while A, 8 after B login

State:
  Pending -> WaitingForInitialization -> WaitingForAuth
          -> WaitingForPermission -> ReadyToNavigate
          -> Consumed/Cancelled/Expired
~~~

`orderRef` chỉ là **tham chiếu để server kiểm tra lại**, không phải token hay quyền xem. Tên command không chứa khách hàng, ảnh hoặc tọa độ. Mọi case ở đây là thiết kế dữ liệu **giả định**, không phải enum OS có sẵn.

## 4. Kiến trúc: nhiều entry points, một router nghiệp vụ

~~~mermaid
flowchart TD
    A["Android launcher shortcuts"]
    B["iOS Home Screen quick actions"]
    C["iOS App Intents / Shortcuts"]
    D["Widgets, links, notification taps"]
    A --> E["OS adapter: decode intent/item"]
    B --> E
    C --> E
    D --> E
    E --> F["EntryCommand allowlist + input checks"]
    F --> G["App initialization / DB migration / session restore"]
    G --> H{"Authenticated & permitted?"}
    H -->|No session| I["Login / account selection"]
    H -->|No permission| J["Explain and request OS permission"]
    H -->|Yes| K["Route to target screen"]
    I --> H
    J --> H
    K --> L["Fetch current authorized data"]
    L --> M["User reviews and confirms actual business action"]
~~~

**Các bước có thể xảy ra bất đồng bộ:** DB unlock hoặc migration, Firebase/auth session refresh, tài khoản B thay A, camera permission, deep link đến trước root navigation, app bị OS kill trong khi đang chờ. Router phải giữ **một pending command có hạn**, xử lý sau khi app sẵn sàng, rồi tiêu thụ đúng một lần — không giữ lệnh vô hạn qua các tài khoản.

### 4.1. Phân vai theo trách nhiệm

- **OS Adapter:** nhận `Intent`/`UIApplicationShortcutItem`/`AppIntent`, chỉ decode nguồn vào.
- **Entry Parser:** allowlist action/type/schema; từ chối unknown/oversized/malformed.
- **Entry Coordinator:** chống duplicate events, theo dõi pending, auth readiness, session epoch, deadline.
- **Permission Gate:** yêu cầu camera/location theo thời điểm người dùng hiểu và thực sự cần.
- **Navigation Router:** mở đúng screen/restore back stack phù hợp, không tự commit nghiệp vụ.
- **Repository/Backend:** lấy đơn/công việc theo **principal hiện hành**, kiểm tra tenant/role/owner.
- **Publisher:** quyết định static/dynamic/pinned shortcuts nào được hiển thị; xử lý logout/revocation.
- **Telemetry:** lưu loại entry, outcome, latency không chứa token/địa chỉ/ID nhạy cảm.

## 5. Android: ba loại launcher shortcut và vòng đời

Android hỗ trợ ba nhóm **app shortcuts** (không đồng nhất với Home Screen widget hoặc notification action):

1. **Static:** hệ thống đọc XML đóng gói trong APK, thường là tác vụ ổn định, sẵn sau cài app; app không thay danh sách tùy theo session đang chạy.
2. **Dynamic:** app tạo/cập nhật runtime qua `ShortcutManager` hoặc `ShortcutManagerCompat`, phù hợp thao tác được gợi ý theo ngữ cảnh; launcher và các bề mặt hỗ trợ có quyền quyết định hiển thị.
3. **Pinned:** người dùng đưa shortcut ra Home Screen trên launcher hỗ trợ; icon có thể **tồn tại sau khi dynamic shortcut tương ứng bị remove hoặc account đã logout**.

Tài liệu Android hiện hành phân biệt “remove dynamic” với “disable pinned”: khi cần chặn một pinned shortcut không còn hợp lệ, app có thể dùng `disableShortcuts` theo API và đặc tính shortcut, nhưng **không được giả đã xóa icon do người dùng ghim**. Static shortcut từ XML là dạng manifest/immutable; chính sách thay đổi/disable phải đối chiếu AndroidX/OS và không thay thế auth gate.

### 5.1. Tính tương thích

- Android 7.1 (API 25)+ đưa vào platform app shortcuts; launcher không hỗ trợ sẽ không có cùng UI.
- Pinned request API chuẩn từ Android 8.0 (API 26)+; `ShortcutManagerCompat` có hành vi tương thích khác trên Android cũ nhưng không bảo đảm launcher nào cũng hỗ trợ pin.
- Có giới hạn **số lượng hiển thị, số dynamic shortcuts, rate limits**, chính sách launcher/OEM khác nhau; hỏi API và kiểm tra kết quả, không hard-code “luôn có đúng bốn shortcut”.
- Shortcut launcher có thể vẫn hiển thị icon/text **trước khi user login**, nên dynamic shortcut không được phơi lộ PII.
- Shortcuts có thể được backup/restore hoặc tồn tại ở trạng thái stale sau cập nhật, reinstall hoặc thay đổi tài khoản: luôn xử lý ID đã lỗi thời.

## 6. Android static shortcuts: AndroidManifest.xml và res/xml

Static shortcuts phù hợp **“Quét chứng từ”** và **“Công việc của tôi”** vì tên và mục tiêu không phụ thuộc A/B. Gắn metadata **vào LAUNCHER Activity**; nếu dùng `activity-alias`, metadata cần đặt đúng alias theo tài liệu Android.

### 6.1. AndroidManifest.xml (minh họa)

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application>
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
            <meta-data
                android:name="android.app.shortcuts"
                android:resource="@xml/shortcuts" />
        </activity>
    </application>
</manifest>
~~~

**`android:exported="true"` ở launcher activity** là cần cho entry hợp lệ từ launcher và quy định manifest tương ứng; **không có nghĩa external Intent đáng tin hoặc được bỏ kiểm tra quyền**. Một external app có thể cố gọi exported activity, nên mọi action/URI đều phải được xem là untrusted input.

### 6.2. res/xml/shortcuts.xml

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<shortcuts xmlns:android="http://schemas.android.com/apk/res/android">
    <shortcut
        android:shortcutId="scan-proof-v1"
        android:enabled="true"
        android:icon="@drawable/ic_shortcut_scan"
        android:shortcutShortLabel="@string/shortcut_scan_short"
        android:shortcutLongLabel="@string/shortcut_scan_long">
        <intent
            android:action="android.intent.action.VIEW"
            android:targetPackage="com.example.delivery"
            android:targetClass="com.example.delivery.MainActivity"
            android:data="delivery://entry/scan-proof" />
    </shortcut>

    <shortcut
        android:shortcutId="open-tasks-v1"
        android:enabled="true"
        android:icon="@drawable/ic_shortcut_tasks"
        android:shortcutShortLabel="@string/shortcut_tasks_short"
        android:shortcutLongLabel="@string/shortcut_tasks_long">
        <intent
            android:action="android.intent.action.VIEW"
            android:targetPackage="com.example.delivery"
            android:targetClass="com.example.delivery.MainActivity"
            android:data="delivery://entry/open-tasks" />
    </shortcut>
</shortcuts>
~~~

Tài nguyên `R.drawable.ic_shortcut_scan`/`ic_shortcut_tasks` và `R.string.shortcut_*` là **file mẫu do dự án phải tự tạo**; manifest/app package name `com.example.delivery` cũng chỉ là minh họa. Cần chọn icon sắc nét, labels ngắn, khả năng nội địa hóa và không chứa thông tin nhạy cảm. XML thật phải tuân thủ cấu trúc/giới hạn Android build tools đang dùng.

**Không thêm intent-filter công khai cho URI `delivery://` chỉ để launcher shortcut chạy:** intent trong XML đã chỉ rõ target package/class. Nếu sau này app muốn nhận external deep links, cấu hình `intent-filter` riêng và **cùng route validation**; private app URI không tự biến thành cơ chế bảo mật.

### 6.3. Static có ích trước khi app từng chạy

Người dùng có thể thấy static shortcut **ngay sau cài đặt**, khi chưa mở Delivery để login hoặc thiết lập Room/Keychain. Vì vậy đích `scan_proof` phải chấp nhận **cold start chưa có auth/permission**, hiển thị đăng nhập hoặc phần giải thích thay vì crash. Đừng gắn static shortcut vào một màn chỉ có sau khi A login.

## 7. Android Kotlin: decode Intent và điều hướng qua router dùng chung

Một intent từ launcher là **dữ liệu đầu vào**, không phải lệnh “bắt đầu camera và upload”. Để có nguồn duy nhất, mọi màn/adapter parse thành command có allowlist trước khi chuyển vào coordinator.

~~~kotlin
import android.content.Intent
import android.net.Uri

sealed interface EntryCommand {
    data object OpenTasks : EntryCommand
    data object ScanProof : EntryCommand
    data class ResumeOrder(val orderRef: String) : EntryCommand
}

fun parseAndroidEntry(intent: Intent?): EntryCommand? {
    if (intent?.action != Intent.ACTION_VIEW) return null
    val uri: Uri = intent.data ?: return null

    if (uri.scheme != "delivery" || uri.host != "entry") {
        return null
    }
    if (uri.queryParameterNames.size > 1) return null

    return when (uri.path) {
        "/open-tasks" -> {
            if (uri.queryParameterNames.isEmpty())
                EntryCommand.OpenTasks else null
        }
        "/scan-proof" -> {
            if (uri.queryParameterNames.isEmpty())
                EntryCommand.ScanProof else null
        }
        "/resume-order" -> {
            if (uri.queryParameterNames != setOf("ref")) {
                null
            } else {
                val ref = uri.getQueryParameter("ref")
                if (ref != null &&
                    ref.length in 8..80 &&
                    ref.all { it.isLetterOrDigit() || it == '-' || it == '_' }
                ) EntryCommand.ResumeOrder(ref)
                else null
            }
        }
        else -> null
    }
}
~~~

**Giới hạn:** đây là parser ví dụ cho URI app nội bộ, không phải verified Android App Links hay OAuth scheme. `orderRef` là **opaque ID không cấp quyền**, phải lấy dữ liệu có auth qua backend. Trong production, cần xử lý cả trùng query params, path encoding/unicode, maximum Intent size, nguồn đến từ route/filter khác và anti-spoofing nếu chức năng nhạy. Không dùng `intent.getStringExtra("accountId")` như bằng chứng người gọi thuộc tài khoản A.

### 7.1. MainActivity xử lý cả onCreate và onNewIntent

~~~kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        acceptLauncherEntry(intent)
        // App còn phải setContent() và khởi tạo Navigation host,
        // registration/auth/DB readiness.
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptLauncherEntry(intent)
    }

    private fun acceptLauncherEntry(intent: Intent?) {
        val command = parseAndroidEntry(intent) ?: return

        // PSEUDOCODE integration boundary:
        // entryCoordinator.offer(command, source="android_launcher")
        // Coordinator đợi app init, auth và permission rồi route.
        // Không gọi HTTP/CameraX trực tiếp trong callback.
    }
}
~~~

**Mã là khung lifecycle**, chưa chứa `setContent` hoặc coordinator thật. Việc có gọi `onNewIntent` hay tạo một Activity instance mới phụ thuộc launch mode/flags/back stack; **luôn test cả cold và warm paths**, không thiết kế chỉ một callback. `setIntent(intent)` giúp Activity giữ intent hiện hành, nhưng **không tự chống xử lý lặp lại** sau recreation; idempotency thuộc coordinator.

## 8. Android dynamic shortcuts: hiển thị tác vụ thường dùng theo ngữ cảnh

Dùng `ShortcutInfoCompat` và `ShortcutManagerCompat` từ AndroidX Core để cập nhật những mục như “Hàng chờ đồng bộ”, “Tiếp tục nhiệm vụ gần đây” sau khi user login và repository đủ dữ liệu. Dynamic shortcut có thể xuất hiện trên launcher và các bề mặt được hỗ trợ theo chính sách OS/launcher; không hứa chắc luôn hiển thị đúng vị trí.

### 8.1. Kotlin: publish dynamic shortcut không chứa PII

~~~kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.core.content.pm.ShortcutInfoCompat
import androidx.core.content.pm.ShortcutManagerCompat
import androidx.core.graphics.drawable.IconCompat

fun publishOfflineQueueShortcut(context: Context): Boolean {
    val intent = Intent(
        Intent.ACTION_VIEW,
        Uri.parse("delivery://entry/open-tasks"),
        context,
        MainActivity::class.java
    )

    val info = ShortcutInfoCompat.Builder(
        context,
        "open-offline-queue-v1"
    )
        .setShortLabel("Việc của tôi")
        .setLongLabel("Mở công việc và mục chờ đồng bộ")
        .setIcon(
            IconCompat.createWithResource(
                context, R.drawable.ic_shortcut_tasks
            )
        )
        .setIntent(intent)
        .build()

    return ShortcutManagerCompat.pushDynamicShortcut(
        context, info
    )
}
~~~

**Lưu ý:** `pushDynamicShortcut` cập nhật/push shortcut được hệ thống và launcher quản lý; tùy AndroidX version API trả Boolean và có rate limiting. Nên dùng tài nguyên string đã dịch thay vì label hardcode như minh họa, kiểm tra trường hợp request không thành công, khả năng launcher thiếu hỗ trợ và **không liên tục publish mỗi lần Compose recomposition**.

### 8.2. Dynamic “Tiếp tục đơn” là ca có rủi ro

Giả sử app muốn tạo shortcut tới `orderRef=ref-73-abcd` của A. Cần:
- **Không** đặt label “Giao hàng cho Nguyễn Văn…” hoặc địa chỉ khách.
- **Không** embed access token, account secret, ảnh hay PII vào URI/extras.
- Có kế hoạch update/remove/disable khi logout, account switch hoặc đơn bị đóng.
- Nếu pinned copy còn tồn tại trên màn chính khi B active, route vẫn **kiểm tra server authorization** và không hiển thị cache A.
- Đừng giả `removeDynamicShortcuts` xóa pinned icon do user ghim.
- Nếu sản phẩm dùng nhiều account, ID của contextual shortcut không được gây va chạm ý nghĩa giữa A/B: có thể tránh tạo contextual launcher shortcut hoàn toàn.

**Mặc định an toàn cho thiết bị dùng chung:** ưu tiên static/generic actions, chỉ publish contextual action khi thực sự có nhu cầu và đã được product/security review.

## 9. Android pinned shortcuts: người dùng quyết định có đặt icon hay không

Trên Android 8.0+ với launcher hỗ trợ, ứng dụng có thể **đề nghị** pin shortcut. User được hỏi/launcher quyết định; không thể bảo đảm icon đã được đặt chỉ vì app gọi API.

~~~kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.core.content.pm.ShortcutInfoCompat
import androidx.core.content.pm.ShortcutManagerCompat

fun requestPinnedScanShortcut(context: Context): Boolean {
    if (!ShortcutManagerCompat
            .isRequestPinShortcutSupported(context)) {
        return false
    }

    val info = ShortcutInfoCompat.Builder(
        context, "scan-proof-pinned-v1"
    )
        .setShortLabel("Quét chứng từ")
        .setIntent(
            Intent(
                Intent.ACTION_VIEW,
                Uri.parse("delivery://entry/scan-proof"),
                context,
                MainActivity::class.java
            )
        )
        .build()

    // Tham số thứ ba là IntentSender callback (nullable).
    // null: ví dụ không lắng nghe confirmation callback.
    return ShortcutManagerCompat.requestPinShortcut(
        context, info, null
    )
}
~~~

`R.drawable` không bắt buộc trong snippet nếu API/launcher chấp nhận shortcut với label/intent; production nên đặt icon theo brand. **Boolean trả về cho biết request được xử lý/gửi phù hợp, không là bằng chứng user đã chấp nhận pin.** Nếu muốn theo dõi pin success, thiết lập `IntentSender` callback do app kiểm soát và ghi telemetry an toàn, không spam đề nghị pin khi user từ chối.

### 9.1. Đề nghị pin ở thời điểm nào?

- Chỉ khi user đã dùng tính năng nhiều lần hoặc **chủ động chọn “Thêm vào màn hình chính”**.
- Không đề nghị ngay sau cài đặt hoặc sau khi user vừa từ chối.
- Nói rõ shortcut làm gì và có mở app/đòi đăng nhập hay không.
- Không tạo nhiều pinned icon để tự tăng “engagement”.
- Tôn trọng launcher không hỗ trợ, user decline, quản lý công việc và bảo mật màn hình khóa.

## 10. Android cập nhật, remove và disable: pinned copy có thể sống lâu hơn phiên A

Khi user A logout, dynamic shortcut contextual của A **không còn phù hợp**. Android có nhiều thao tác khác nhau:

| API/động tác | Ý nghĩa | Không nên suy ra |
| --- | --- | --- |
| `removeDynamicShortcuts(ids)` | Bỏ ID khỏi danh sách dynamic hiện hành | Mọi pinned copies cũng biến mất |
| `removeAllDynamicShortcuts()` | Bỏ danh sách dynamic | Những icon user đã pin đều bị xóa |
| `disableShortcuts(ids, message)` | Vô hiệu các shortcut phù hợp, gồm pinned copies theo API support | Có thể disable mọi immutable static item mà không gặp lỗi |
| `updateShortcuts(list)` | Cập nhật shortcut mutable có ID tương ứng | Có quyền thay mọi pinned immutable item |
| `pushDynamicShortcut(info)` | Đẩy/cập nhật dynamic, có thể cập nhật pinned mutable cùng ID | Luôn hiển thị hay không bị rate limit |
| `setDynamicShortcuts(list)` | Thay danh sách dynamic | Hợp lệ bất kể vượt quota/launcher state |

**Đặc biệt:** pinned shortcut có thể còn **icon và label** sau khi A logout. Disable hoặc remove dynamic **không thể thu hồi thông tin đã lộ trong nhãn/ảnh**. Do đó **không publish PII vào shortcut ngay từ đầu** và không chỉ dựa vào cleanup để bảo vệ dữ liệu.

### 10.1. Kotlin: cleanup khi tài khoản đổi

~~~kotlin
import android.content.Context
import androidx.core.content.pm.ShortcutManagerCompat

fun onAccountChanged(context: Context) {
    // Chỉ xóa các dynamic shortcuts có ngữ cảnh account.
    ShortcutManagerCompat.removeDynamicShortcuts(
        context,
        listOf("resume-order-account-scoped-v1")
    )

    // Nếu ID từng có pinned copies mutable, xem xét:
    // ShortcutManagerCompat.disableShortcuts(
    //     context, listOf("resume-order-account-scoped-v1"),
    //     "Đăng nhập lại để tiếp tục"
    // )
    //
    // Không disable static/immutable shortcut bừa bãi.
    // Quan trọng nhất: mọi entry vẫn qua auth/owner gate.
}
~~~

Không khẳng định `onAccountChanged` luôn chạy (force-stop, mất mạng, crash). Trạng thái đúng phải được thiết kế tại **route-time** và backend. Khi B login, icon generic như “Công việc của tôi” có thể tiếp tục hoạt động, nhưng nó phải lấy **danh sách của B**, không A.

## 11. Android giới hạn launcher, rate limit và thứ hạng đề xuất

| Giới hạn | Vì sao tồn tại? | Cách xử lý |
| --- | --- | --- |
| Số shortcut launcher hiển thị | Không gian menu nhỏ/khác OEM | Chọn vài tác vụ nổi bật, không nhồi hàng chục |
| `getMaxShortcutCountPerActivity`/AndroidX policies | OS định số shortcuts phù hợp | Query API và fallback |
| Rate limit khi gọi `set/add/updateDynamicShortcuts` | Giảm spam từ app background | Batching, chỉ update khi nội dung thay đổi |
| Launcher không hỗ trợ shortcut/pinning | Tùy thiết bị, launcher | App vẫn có lối vào menu/in-app |
| Shortcut ID tồn tại từ app version cũ | Upgrade/restore | Version routing, alias hoặc màn fallback |
| Shortcut bị disable/immutable | Do app/OS policy | Không re-enable bừa; handle errors |
| Launcher chọn rank/hiển thị | Hệ thống/user quyết định | Không xem “publish success” là impression |
| User ghim shortcut | OS có thể giữ qua nhiều phiên | Nhãn không PII, route checks |
| App chạy khi thiết bị chưa unlock | Credential-encrypted shortcut data/OS lifecycle | Graceful app unlock/login path |

Theo tài liệu Android, các thao tác `ShortcutManagerCompat` có giới hạn khác nhau theo API/version; **đừng hardcode “mọi launcher nhận bốn mục và push API luôn thành công”**. Với shortcut dynamic được hiển thị trên Assistant hoặc surfaces khác, cần tích hợp chính sách tương ứng chứ không suy mọi launcher shortcut sẽ được Google Assistant tự chạy.

### 11.1. Không publish trên từng render

Trong Jetpack Compose, một `@Composable` có thể recomposition nhiều lần. Không gọi `pushDynamicShortcut()` trực tiếp bên trong body chỉ để “đảm bảo shortcut mới nhất”. Publisher nên chạy từ **lifecycle/coordinator/repository event** có dedup và debounce; test rate limiting và account switch. Việc cập nhật shortcut là một **side effect hệ thống**, không phải hàm dựng UI thuần.

## 12. Android App Actions, Widgets và links không phải launcher shortcut cùng loại

Android có nhiều cách mở một tác vụ:

- **Launcher shortcuts:** static/dynamic/pinned với `ShortcutManager`.
- **Google Assistant App Actions/shortcuts integration:** có thể đưa các intent được hỗ trợ lên bề mặt Assistant; availability, khai báo capability và tích hợp thư viện riêng theo chính sách hiện hành.
- **Android App Links:** URL HTTPS được verify domain, người dùng bấm từ web/app khác; có thể mở cùng `EntryCommand` sau khi parse.
- **Home Screen widget:** bề mặt thông tin hoặc action trên màn chính, có lifecycle widget riêng; action có thể đi qua `PendingIntent`/Navigation, không tự biến thành FGS.
- **Notification action:** do hệ thống thông báo đưa vào app, có thể đi qua Activity/receiver/service tùy loại action, phải kiểm tra auth/side effect.

**Chỉ chia sẻ domain route**, không dùng Google Assistant App Actions để “thay shortcut launcher” hoặc tạo external link công khai chỉ vì cần một pinned icon. Với dữ liệu nhạy cảm, không cho phép Assistant/widget lệnh “Giao xong đơn 73” chạy ngay mà không auth/confirmation phù hợp.

## 13. Android security: Intent export không bao giờ là authorization

Một launcher Activity là exported để OS có thể mở; do đó **một ứng dụng khác có thể thử gửi Intent tương tự**. Uri `delivery://entry/resume-order?ref=...`, action string và extras đều là **untrusted**:

- Chỉ parse scheme/host/path có allowlist; giới hạn kích thước/định dạng `ref`.
- Không nhận URL chứa token/credential, đường file `file://` hoặc serialized user profile.
- Kiểm tra account session, tenant, quyền mở đơn từ backend; route không mang entitlement.
- Nếu cần camera/location, xin runtime permission trong foreground UX tại thời điểm dùng.
- Với lệnh có side effect (gửi chứng từ, đặt lịch, xóa), yêu cầu review/confirm và idempotency của backend.
- Không tự động chạy HTTP upload trong `onCreate` chỉ vì external intent có action.
- Không mở cache của A khi B active, kể cả `orderRef` có cú pháp hợp lệ.
- Khi app cold start, nếu thiếu mạng chỉ cho xem dữ liệu offline **đúng tài khoản** và đủ quyền lưu cục bộ; không giả có quyền server mới.

**Khác biệt cần nhớ:** `android:exported="false"` cho Activity nội bộ có thể giảm bề mặt external call, nhưng launcher/main entry thường phải exported. Vì vậy app nên có **exported, kiểm tra ingress** ở cổng vào và giữ những màn nội bộ không cần public ở trạng thái non-exported. Không dùng exported filter làm giả cơ chế xác thực.

## 14. Android cold/warm start, back stack và Navigation Compose

Một shortcut mở app từ Home Screen có thể đến khi:

1. **Cold start:** process chưa tồn tại; `MainActivity.onCreate` nhận Intent; UI/navigation chưa sẵn.
2. **Warm start:** Activity ở đỉnh task và phù hợp launch flags; `onNewIntent` có thể nhận Intent.
3. **Existing task, Activity không ở đỉnh:** system có thể tạo instance khác/khôi phục task; phải xử lý đúng back stack.
4. **Process death/restoration:** saved state/old Intent có thể được restore; đừng tự thực thi action hai lần.
5. **App ở một account khác:** route phải chờ auth gate hoặc từ chối, không tự mở cached content.
6. **Nhiều entry cùng lúc:** user chạm notification rồi shortcut hoặc chạm shortcut hai lần; cần điều phối chính sách queue/last-wins.

### 14.1. Điều hướng đúng khác chạy tác vụ hai lần

Với `scan_proof`, nếu user bấm hai lần trong một khoảng ngắn, product có thể chọn **một màn scanner** và focus màn hiện tại, không tạo hai camera sessions. Với `open_tasks`, mở tab “Công việc” idempotent. Với `resume_order`, điều hướng tới màn chi tiết chỉ sau khi backend xác nhận quyền B/A.

**Không dùng dedup cố định 5 phút cho mọi thao tác:** người dùng có thể chủ ý bấm cùng một shortcut lần nữa sau khi đóng màn. Dedup phải dựa trên event envelope/route hiện hành, **không xóa mọi lệnh có cùng action type**.

### 14.2. Back navigation cần hợp lý

- Shortcut mở màn sâu từ cold start phải có “quay về” hợp lý tới root app; không để người dùng trong stack bất khả thi.
- Với Compose Navigation, dùng NavController ở app root để navigate sau khi sẵn sàng; với Views/Fragments dùng Navigation Component hoặc coordinator.
- Không gọi `navController.navigate` khi NavHost chưa được tạo rồi mất lệnh.
- Nếu user bấm Back ở login, không tự quay về nội dung A đã cache.
- Với pinned shortcut cũ sau upgrade, mở màn fallback có lựa chọn “Công việc của tôi” thay vì crash.

## 15. Permission gate: shortcut không tự cấp camera, location hay quyền nền

Hành động `scan_proof` dùng camera (CameraX/Camera2 trên Android, AVFoundation trên iOS) chỉ sau khi user thấy màn/quy trình giải thích và OS permission được cấp.

| Tình huống | Hành vi đúng |
| --- | --- |
| Chưa cấp camera | Điều hướng tới màn xin quyền theo nền tảng |
| User từ chối camera | Cho đóng/quay lại/nhập ảnh từ picker khi phù hợp |
| Permission bị thu hồi trong Settings | Recheck trước camera session, không tin Boolean cũ |
| User chỉ có quyền xem đơn | Không bật scanner cho đơn mà họ không được sửa |
| B mở pinned shortcut “Tiếp tục đơn” của A | Không xem/camera cho đơn 73, cần auth/owner check |
| App chuyển background trước khi mở camera | Tôn trọng lifecycle/while-in-use, không start camera ngầm |
| Shortcut liên quan vị trí chính xác | Không dùng click shortcut để tự xin location Always |
| Shortcut “Gửi chứng từ” | Chỉ vào màn review, không tự tạo server commit |
| Thư viện ảnh/file picker | User chọn file qua scoped/PhotosPicker permission đúng API |
| Permission không available vì parental/device policy | Graceful fallback, không ép crash |

**Permission OS ≠ business authorization**: user B có camera permission trên thiết bị vẫn không được thao tác đơn 73 nếu backend không cấp quyền. Ngược lại, A có quyền đơn 73 không đương nhiên có camera permission; cả hai lớp đều phải đạt.
## 16. iOS: Home Screen quick actions static trong Info.plist

Trên iPhone/iPadOS được hỗ trợ, người dùng nhấn giữ biểu tượng ứng dụng trên Home Screen để thấy **Home Screen quick actions**. UIKit cho phép khai báo **static** trong `Info.plist` và **dynamic** qua `UIApplication.shared.shortcutItems`. Đây là một tính năng **khác App Intents/App Shortcuts trong ứng dụng Shortcuts**.

Static quick actions có thể xuất hiện **trước lần chạy đầu tiên**, nên giống Android static shortcuts, chỉ nên chứa action phổ quát không phụ thuộc dữ liệu của A hoặc B. Apple ưu tiên static items trong danh sách khi số lượng hiển thị bị giới hạn, rồi mới đến dynamic; số mục thực tế tùy OS/device.

### 16.1. Info.plist (hai tác vụ ổn định)

~~~xml
<key>UIApplicationShortcutItems</key>
<array>
    <dict>
        <key>UIApplicationShortcutItemType</key>
        <string>com.example.delivery.scan-proof</string>
        <key>UIApplicationShortcutItemTitle</key>
        <string>Quét chứng từ</string>
        <key>UIApplicationShortcutItemIconType</key>
        <string>UIApplicationShortcutIconTypeCapturePhoto</string>
    </dict>
    <dict>
        <key>UIApplicationShortcutItemType</key>
        <string>com.example.delivery.open-tasks</string>
        <key>UIApplicationShortcutItemTitle</key>
        <string>Công việc của tôi</string>
        <key>UIApplicationShortcutItemIconType</key>
        <string>UIApplicationShortcutIconTypeTask</string>
    </dict>
</array>
~~~

Đoạn trên chỉ là **phần chèn trong `Info.plist`**, không phải file XML property list hoàn chỉnh. `UIApplicationShortcutItemType` là **ID do app đặt** và phải ổn định qua các bản cập nhật hoặc có migration/fallback. Dịch title/subtitle bằng cơ chế localization của project (`InfoPlist.strings`/resources khi phù hợp); không hardcode nhãn tiếng Việt nếu app hỗ trợ nhiều ngôn ngữ. Các enum icon có giới hạn, và icon custom nếu có cần tài nguyên đúng kích thước.

### 16.2. Tại sao không nhúng đơn 73 vào static item?

Static items nằm trong bản build, không biết A/B sẽ login. Một shortcut static có tiêu đề **“Mở đơn 73 của A”** sẽ hiện cả với B hoặc lúc app chưa login, gây lộ thông tin và UX sai. Đừng thêm số đơn/khách/địa chỉ vào `Info.plist` chỉ để người dùng tiết kiệm một lần chạm. Hành động thích hợp là “Công việc của tôi”, rồi **repository lấy dữ liệu đúng account** sau auth.

## 17. iOS dynamic Home Screen quick actions: cập nhật theo trạng thái nhưng không phơi PII

Dynamic quick actions được tạo từ `UIApplicationShortcutItem` và gán vào `UIApplication.shared.shortcutItems`. Các object item là immutable; để đổi thì tạo array mới và gán lại. Apple hướng dẫn có thể cập nhật khi app sắp rời foreground (ví dụ `sceneWillResignActive`), để menu mới sẵn lúc user trở về Home Screen.

~~~swift
import UIKit

@MainActor
func publishDeliveryQuickActions() {
    let scan = UIApplicationShortcutItem(
        type: "com.example.delivery.scan-proof",
        localizedTitle: "Quét chứng từ",
        localizedSubtitle: "Mở màn chuẩn bị quét",
        icon: UIApplicationShortcutIcon(type: .capturePhoto),
        userInfo: nil
    )

    let tasks = UIApplicationShortcutItem(
        type: "com.example.delivery.open-tasks",
        localizedTitle: "Công việc của tôi",
        localizedSubtitle: nil,
        icon: UIApplicationShortcutIcon(type: .task),
        userInfo: nil
    )

    UIApplication.shared.shortcutItems = [scan, tasks]
}
~~~

Nếu project **đã khai hai static items giống hệt**, Apple ưu tiên static và dynamic này có thể bị ẩn vì giới hạn slot: **không nên đăng ký bản sao của static** trong production. Ví dụ cố ý minh họa cách tạo/gán, còn một danh sách thực tế sẽ chọn **static cho action chung** và dynamic cho item thật sự có ngữ cảnh, nhãn an toàn.

### 17.1. Dynamic contextual shortcut trên iOS

Có thể tạo `UIApplicationShortcutItem(type: "com.example.delivery.resume-order", ..., userInfo: ["ref": ref as NSString])`. Tham số `userInfo` phải phù hợp `NSSecureCoding` và được xem như **untrusted routing hint**, không phải quyền truy cập. Tên shortcut tuyệt đối tránh tên khách/địa chỉ. Nếu A logout, đặt lại `shortcutItems` để loại item của A; **dù vậy một item cũ hoặc một lần gọi callback đến muộn vẫn phải bị auth gate chặn**.

### 17.2. Không có “pinned quick action” y hệt Android

Home Screen quick action iOS là **mục trong menu icon**; nó không tương đương request pin một icon Android bằng `requestPinShortcut`. iOS có thể tạo shortcut trong **Shortcuts app**, widget và các bề mặt riêng, nhưng lifecycle/user control khác. Khi thiết kế đa nền tảng, định nghĩa UX theo **ý định mở tác vụ** chứ không cố làm hai API hiển thị/ghim giống nhau từng chi tiết.

## 18. iOS UIScene: cold launch và warm action có đường callback khác nhau

Với UIKit sử dụng **scene lifecycle**, Apple chỉ rõ hai đường:

- **App/scene chưa tồn tại:** `scene(_:willConnectTo:options:)` nhận `connectionOptions.shortcutItem`. Lúc này root UI/session có thể chưa sẵn.
- **Scene đã được load:** `windowScene(_:performActionFor:completionHandler:)` nhận quick action; phải gọi `completionHandler` với kết quả đã **chấp nhận/định tuyến** phù hợp.
- `UIApplicationDelegate.application(_:performActionFor:completionHandler:)` là đường **cũ/không dành cho scene-based apps**; Apple đánh dấu deprecated và hướng dẫn dùng `UIWindowSceneDelegate`.
- Nếu app có **nhiều scenes/windows**, cần quyết định scene nào chịu route và state nào được giữ riêng.

### 18.1. Swift: giữ pending action cho đến khi coordinator sẵn sàng

~~~swift
import UIKit

enum DeliveryQuickAction: String {
    case scanProof = "com.example.delivery.scan-proof"
    case openTasks = "com.example.delivery.open-tasks"
}

@MainActor
final class DeliverySceneDelegate:
    UIResponder, UIWindowSceneDelegate {

    var window: UIWindow?

    // Một pending command cho mỗi scene; business router
    // phải tiếp tục kiểm tra auth/session/permission.
    private var pending: DeliveryQuickAction?

    // Được app root gắn sau khi coordinator/UI đã sẵn.
    // Trả true nếu coordinator đã NHẬN/QUEUE intent.
    var acceptIntoApp: ((DeliveryQuickAction) -> Bool)? {
        didSet { drainIfReady() }
    }

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        if let item = connectionOptions.shortcutItem {
            _ = stage(item)
        }
        // TODO: cấu hình UIWindow/root UI của app tại đây.
        // Khi auth/router sẵn, gán acceptIntoApp từ app root.
    }

    func windowScene(
        _ windowScene: UIWindowScene,
        performActionFor shortcutItem: UIApplicationShortcutItem,
        completionHandler: @escaping (Bool) -> Void
    ) {
        let accepted = stage(shortcutItem)
        completionHandler(accepted)
    }

    private func stage(_ item: UIApplicationShortcutItem) -> Bool {
        guard let decoded = DeliveryQuickAction(rawValue: item.type)
        else { return false }
        pending = decoded
        drainIfReady()
        return true
    }

    private func drainIfReady() {
        guard let command = pending,
              let deliver = acceptIntoApp else { return }
        if deliver(command) {
            pending = nil
        }
    }
}
~~~

**Giới hạn có chủ ý:** `acceptIntoApp`, `window/root UI` và business coordinator phải do project tích hợp; snippet chưa thực sự điều hướng. `completionHandler(true)` ở đây chỉ nghĩa **action ID hợp lệ đã được stage**, không nghĩa user đã login, màn camera đã mở hoặc đơn 73 được gửi. Nếu sản phẩm cần completion phản ánh kết quả xử lý asynchronous của UIKit, thay bằng contract phù hợp và gọi callback đúng một lần; không giữ callback vô hạn trong khi chờ login.

**Chính sách “last action wins” trong snippet**: `pending` chỉ có một command, nên shortcut đến sau thay command trước nếu coordinator chưa sẵn. Điều này hợp lý cho **navigation** nhưng không tự thích hợp với các **business operations** cần queue/idempotency. Khi có nhiều scenes, đừng dùng một mutable global `currentScene` làm lối tắt không xác định; cần route tới scene đích hoặc hiện scene mới đúng lifecycle.

### 18.2. Không xử lý một cold shortcut hai lần

Một bug hay gặp là xử lý `connectionOptions.shortcutItem` ngay khi `willConnectTo`, rồi callback khác/lifecycle recovery lại gọi route lần nữa. Cần **stage** tại thời điểm nhận, **drain khi UI và auth sẵn**, đánh dấu đã nhận ở coordinator. Không tự tạo hai màn camera hoặc gửi hai HTTP requests vì hai callback mang cùng “ScanProof”.

## 19. SwiftUI app lifecycle, UIKit bridge và nhiều scene

Ứng dụng viết bằng SwiftUI `@main struct DeliveryApp: App` vẫn có thể cần bridge UIKit/scene để nhận Home Screen quick actions, tùy kiến trúc và phiên bản iOS. Một số điểm:

- `@UIApplicationDelegateAdaptor` kết nối `UIApplicationDelegate`, nhưng **không tự biến deprecated AppDelegate shortcut callback thành UIScene callback**.
- Với scene-based app, thiết lập `UIWindowSceneDelegate`/Scene configuration phù hợp, hoặc một cơ chế App/Scene hiện hành được SDK hỗ trợ; **đừng cài hai đường handler cùng phát một command**.
- SwiftUI `NavigationStack` chỉ nên nhận command khi root view và state đã sẵn; chuyển actor đúng khi cập nhật navigation state.
- Một App Intent có thể mở app bằng `openAppWhenRun`, nhưng việc **mở đúng màn** vẫn cần liên kết intent→coordinator.
- Khi iPad mở hai cửa sổ Delivery, scene A đang hiện account A và scene B account B có thể đòi policy khác; tốt nhất auth session được quản lý rõ theo account/scene thay vì singleton mutable thiếu isolation.
- Một scene có thể bị hủy khi command đang chờ, cần fallback/re-deliver hoặc báo không thể mở; đừng giữ camera/network trên scene không còn hoạt động.
- Nếu app sử dụng UIKit navigation, không cần sao chép toàn bộ router trong SwiftUI; chia sẻ domain command và đưa UI adapter native tới target screen.

### 19.1. Mô hình giao nhận command giữa scene và root UI

~~~text
External quick action:
  SceneDelegate.stage(.scanProof)
       ↓
  App/Scene root creates NavigationCoordinator
       ↓
  SceneDelegate.acceptIntoApp = { command in
      coordinator.enqueue(command, source: .homeQuickAction)
  }
       ↓
  Coordinator waits for:
    DB ready + session known + permission eligibility
       ↓
  NavigationStack path = [.proofScannerPreparation]
       ↓
  User chooses capture / grants CAMERA permission
~~~

Đây là **sơ đồ kiến trúc**, không phải code Apple cung cấp. Nếu route đến trước đăng nhập, tránh persist raw account A trong `UserDefaults` chỉ vì muốn restore. Một command có TTL và account guard là đủ; nếu hết hạn, cho người dùng chủ động bấm lại.

## 20. iOS App Intents/App Shortcuts: một kênh khác với Home Screen quick actions

**App Intents** giúp đưa chức năng ra ứng dụng **Shortcuts**, Siri, Spotlight và một số bề mặt hệ thống tương ứng (Availability phụ thuộc phiên bản iOS và capabilities). Với **App Shortcut**, ứng dụng cung cấp `AppShortcut` qua `AppShortcutsProvider` cùng câu gợi ý và icon SF Symbols. Đây **không phải** `UIApplicationShortcutItem` xuất hiện trong menu nhấn giữ icon.

### 20.1. Swift: intent mở danh sách công việc, chưa có side effect

~~~swift
import AppIntents

struct OpenDeliveryTasksIntent: AppIntent {
    static let title: LocalizedStringResource =
        "Mở công việc của tôi"

    static let description =
        IntentDescription("Mở danh sách công việc trong Delivery.")

    static let openAppWhenRun: Bool = true

    @MainActor
    func perform() async throws -> some IntentResult {
        // PSEUDOCODE integration boundary:
        // AppEntryCoordinator.shared.enqueue(.openTasks)
        // Intent chỉ nêu ý định. UI sẽ auth và fetch dữ liệu.
        return .result()
    }
}

struct DeliveryAppShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(
            intent: OpenDeliveryTasksIntent(),
            phrases: [
                "Mở công việc trong \(.applicationName)",
                "Xem công việc với \(.applicationName)"
            ],
            shortTitle: "Công việc",
            systemImageName: "checklist"
        )
    }
}
~~~

**Mã tạo App Intent + App Shortcut nhưng chưa đưa command vào router thật.** `openAppWhenRun=true` yêu cầu mở app khi chạy intent, **không tự điều hướng** tới danh sách công việc nếu `perform()` chưa nối `AppEntryCoordinator`. Khi app đã có coordinator/DI, cần đưa `openTasks` vào đúng luồng, không dùng một singleton chỉ tồn tại trong app process nếu intent chạy ở extension/process riêng; cân nhắc App Group/IPC/API thích hợp và auth scope. Nếu intent phải thực hiện tác vụ nhạy cảm, dùng cơ chế yêu cầu xác thực/confirmation theo App Intents thay vì tự động chạy HTTP.

### 20.2. Một số quy tắc App Shortcuts

- Mỗi phrase phải bao gồm placeholder `\(.applicationName)` theo hướng dẫn App Shortcuts; bản dịch/localization cần được kiểm tra qua Xcode preview trên ngôn ngữ hỗ trợ.
- Chỉ có một số lượng App Shortcuts giới hạn tùy version/framework; ưu tiên **tác vụ thực sự hay dùng**.
- Với parameter tùy user/entity, dùng `AppEntity`/`EntityQuery`/availability đúng SDK, **không để Siri tự tiết lộ tên khách/đơn của A trên thiết bị B**.
- Khi danh sách tham số/suggested entities thay đổi, `AppShortcutsProvider.updateAppShortcutParameters()` có thể cần được gọi theo API.
- `AppIntent.perform()` có thể chạy ở queue khác; nếu thao tác với UI/navigation model, dùng `@MainActor` đúng phạm vi.
- Không coi Siri/Shortcuts app đã hiện action nghĩa user đã có quyền đơn 73 hoặc đã cấp camera permission.
- Một số shortcut có thể được người dùng đưa vào automation; phải xử lý **idempotency, confirmation và giới hạn background execution**, không tự nâng quyền vì gọi từ automation.

## 21. Điểm vào liên quan: widgets, Spotlight, links và notification

| Entry point | Mục đích thường gặp | Khi nào dùng | Cần kiểm tra |
| --- | --- | --- | --- |
| Android/iOS launcher icon | Mở app root | Luôn | Session restore, current account |
| Android static/dynamic/pinned shortcut | Vào action phổ biến | Nhanh, tường minh | URI, auth/permission, pinned stale |
| iOS Home Screen quick action | Vào action bằng nhấn giữ icon | Tương tự launcher shortcuts | Scene cold/warm, item type, userInfo |
| iOS App Shortcut/Intent | Siri, Shortcuts, Spotlight, automation | Lệnh có nghĩa rõ ràng | AppIntent availability, auth, confirmation |
| iOS Spotlight searchable content | Tìm nội dung/điểm vào | Khi dữ liệu có thể index hợp lệ | Privacy, account removal, stale index |
| Android App Links/iOS Universal Links | Mở từ URL đã xác minh | Email, web, share | Host allowlist, auth, route ref untrusted |
| Widget | Hiển thị trạng thái/action tiện lợi | Xem nhanh nhiều lần | Widget cache, unlock, access control |
| Notification action | Phản hồi một event | Sau khi nhận push/local alert | Event ownership, deep link auth, old message |

**Không thay đổi lớp kiểm tra quyền theo nguồn vào.** Một URL đã verify domain chỉ chứng minh domain liên kết ứng dụng đúng, **không chứng minh người đang mở link có quyền đơn 73**. Tương tự, shortcut được Siri gọi không phải bearer token. Dùng parser/command phù hợp từng nguồn, rồi đưa tới cùng auth/permission/router.

### 21.1. Hai cách trình bày khác nhau, một dữ liệu nguồn

Ví dụ “Công việc của tôi” có thể nằm trong:
- Android launcher static shortcut.
- iOS Home Screen static quick action.
- iOS App Shortcut “Mở công việc trong Delivery”.
- Widget “3 công việc đến hạn”.
- Notification “Có thay đổi công việc”.

Dù bề mặt khác, dữ liệu hiển thị **sau khi mở app** phải đến từ repository/backend của tài khoản hiện hành và có xử lý offline hợp lệ. Widget/shortcut có thể hiển thị dữ liệu cũ trên màn hình chính, nên **không đưa tên khách/địa chỉ/ảnh riêng tư** vào title/icon/cache mà không có threat model rõ.

## 22. Một hợp đồng EntryCommand cho Android, iOS và mọi callback

Lớp router có thể dùng một schema không phụ thuộc OS:

~~~text
EntryRequest:
  requestId = "entry-42"         # opaque instance event ID
  source = "android_static"      # hoặc ios_quick_action...
  command = "scan_proof"         # allowlisted
  schemaVersion = 1
  receivedAt = T0
  expiresAt = T0 + 5 minutes    # ví dụ product policy, không là OS rule
  accountHint = null            # không dùng để authorize
  sessionEpochAtReceive = 7     # cục bộ, chống stale response
  args = {}                     # không token/PII

EntryResult:
  AcceptedToQueue
  WaitingForAppReady
  WaitingForLogin
  WaitingForPermission
  Navigated
  RejectedUnauthorized
  RejectedUnsupported
  Expired
  Cancelled
~~~

**`requestId=entry-42` và TTL 5 phút chỉ là quy ước ví dụ.** Android static shortcut/ iOS Home Screen quick action **không tự phát event ID bảo đảm unique**, nên coordinator tạo ID nội bộ khi **nhận một event mới**; đừng tạo lại ID khi khôi phục chính event đó nếu muốn chống replay. `schemaVersion` giúp route các shortcut đã tạo từ app version cũ; không hard-code URL kiểu `/activity/old-screen-id` qua nhiều năm.

### 22.1. State machine trước khi điều hướng

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Parsed: Known action/type
    Received --> Rejected: Invalid or unknown
    Parsed --> WaitingForAppReady: DB/UI not ready
    Parsed --> WaitingForSession: Session unresolved
    WaitingForAppReady --> WaitingForSession: Init complete
    WaitingForSession --> WaitingForPermission: Auth valid
    WaitingForSession --> Rejected: Owner mismatch
    WaitingForPermission --> Navigable: Permission OK or not required
    WaitingForPermission --> Cancelled: User denied/stopped
    Navigable --> Navigated: Router accepts
    Navigated --> Consumed: One-shot handoff
    Received --> Expired: TTL exceeded
    WaitingForAppReady --> Expired: TTL exceeded
    WaitingForSession --> Expired: TTL exceeded
    Navigable --> Expired: TTL exceeded
    Consumed --> [*]
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
~~~

**Đây là domain state**, không phải enum `ShortcutManager` hoặc `UIApplicationShortcutItem`. Tùy command, permission có thể được yêu cầu sau khi màn chuẩn bị đã mở (thay vì ngay tại ingress), nhưng vẫn không được bắt đầu camera/location trước khi OS cho phép.

### 22.2. Command “mở màn” khác command “thực hiện”

| Loại | Hậu quả | Cần gì để idempotent? |
| --- | --- | --- |
| OpenTasks | UI navigation | Nếu màn đã mở → focus thay vì push thêm stack |
| ScanProof | UI preparation, sau đó user capture | Một camera session hiện hành; không tự chụp |
| ResumeOrder | GET data và màn chi tiết | Account + permission + server authorization |
| SendProof | Upload/commit server | User confirmation + immutable operationId + backend idempotency |
| DeleteProof | Hủy/xóa dữ liệu | Reauth/confirm + record ownership + audit/recovery |
| ToggleSetting | Cài đặt trong app/OS | Không bypass OS permission, state check |

Trong bài ưu tiên **ba command chỉ mở UI**. Các action tác động server chỉ được đưa ra để minh họa vì sao **không tự động chạy side effect chỉ từ một launcher click**.

## 23. Ngăn rò rỉ tài khoản A/B khi bề mặt hệ thống còn dữ liệu cũ

### 23.1. Timeline chuyển tài khoản

| Thời điểm giả định | Hành động | Kết quả cần |
| --- | --- | --- |
| **T0** | A login `org-1`, `sessionEpoch=7`, được quyền đơn 73 | Có thể xem đơn 73 trong app |
| **T1** | A được gợi ý “Tiếp tục đơn” với `ref-73-abcd` | Shortcut không chứa PII, vẫn phải check quyền khi dùng |
| **T2** | A logout, B login, `sessionEpoch=8` | Dynamic shortcut A được cleanup nếu callback chạy |
| **T3** | Pinned Android shortcut của A vẫn nằm trên Home Screen | Icon có thể còn; nội dung A không được hiển thị |
| **T4** | B chạm pinned shortcut có `ref-73-abcd` | Router từ chối/màn không có quyền; không fetch bằng token A |
| **T5** | Callback route từ epoch 7 quay lại muộn | Bỏ response cũ, không điều hướng B sang đơn 73 |
| **T6** | B bấm static “Công việc của tôi” | Query/hiển thị công việc của B, chỉ quyền đơn 91 |

**Không giả T1–T6 là SLA thời gian thật**, chỉ là timeline mô phỏng race. Bởi launcher không phải credential vault, shortcut **không được lưu auth token, refresh token hay dữ liệu khách hàng**. Khi B chạm vào một route chứa opaque `ref`, backend vẫn xác thực B và không cấp đơn 73.

### 23.2. Hai cấp quyền phải cùng đúng

1. **OS permission:** camera, location hoặc notification khi tác vụ cần.
2. **Business authorization:** account hiện hành có được xem/sửa đơn hoặc chứng từ cụ thể không.

Một user có camera permission nhưng không có quyền đơn 73 **không được thao tác đơn đó**. Một user có quyền đơn 73 nhưng chưa cấp camera permission **không được app dùng camera ngầm**. Hai điều kiện không thay thế nhau.

### 23.3. Cleanup chỉ là lớp phụ

- Android: remove/disable contextual dynamic shortcut phù hợp, nhưng pinned icon có thể còn.
- iOS: cập nhật dynamic `shortcutItems` không chứa A sau logout, nhưng static vẫn hiển thị.
- App Intents/Spotlight: cập nhật searchable entities khi account đổi nếu đã public trước đó, theo SDK; tránh index PII không cần.
- Widgets: clear account-scoped snapshots/obfuscate khi logout, thực hiện refresh phù hợp.
- Notification: một message đã được OS đưa vào queue có thể còn, nên payload tối thiểu.
- Cả hai platform: **auth gate ở thời điểm sử dụng** mới là rào chắn cuối, không chỉ “cleanup đã chạy”.

## 24. Khởi chạy lạnh, restore và sự kiện đến nhiều lần

Một điểm vào hệ thống là **sự kiện có thể đến trước khi ứng dụng hoàn tất khởi tạo**, không phải một navigation event đã được tiêu thụ. Cần định nghĩa hợp đồng để không bỏ mất route hoặc tạo tác vụ trùng.

### 24.1. Mười trạng thái phải thử

| Trạng thái app | Ví dụ | Xử lý |
| --- | --- | --- |
| Chưa có process | User nhấn static shortcut sau cài | Cold-start, stage command |
| DB migration đang chạy | Room/SwiftData chưa đọc được | Chờ appReady, không crash |
| Session chưa xác định | Token/Keychain chưa restore | Chờ auth bootstrap |
| Chưa đăng nhập | User bấm OpenTasks | Mở login rồi tiếp tục generic command nếu còn hạn |
| Session A logout/B login | Pending `resume_order` của A | Từ chối/clear, không dùng token B |
| Camera denied | User bấm ScanProof | Xin quyền theo UX/OS, không tự bật camera |
| Có hai nguồn vào | Notification và shortcut | Điều phối queue/last-wins theo loại command |
| Activity/Scene recreation | Restore saved state | Không tự thực hiện cùng request hai lần |
| Shortcut pin đã cũ | ID/URI từ app version cũ | Parse version/fallback và auth |
| App offline | User mở công việc | Nếu cache đúng account còn hợp lệ, hiện offline; không tự gửi |

### 24.2. Đặt mốc tiêu thụ ở đâu?

**Không tiêu thụ khi chỉ parse xong** nếu UI chưa có root view và lệnh có thể bị mất. Cũng **không đợi cho tới khi mạng/HTTP hoàn tất** nếu lệnh chỉ cần mở màn: có thể biến một click thành hàng chờ vô hạn.

Một contract có thể là:

~~~text
Received:
  decode and validate
  assign local requestId
  store in app-level pending queue with deadline

Coordinator ready:
  verify not expired, not consumed
  verify account/permission context
  handoff to NavigationRouter

Navigation accepted:
  mark requestId consumed
  expose target UI

Actual operation (if any):
  user explicitly confirms
  use separate operationId and backend idempotency
~~~

**Đừng tự tạo requestId mới khi restore cùng một pending event** rồi coi đó là click mới. Khi user chủ động click **lần hai**, đó là event mới và có ID mới; application policy có thể focus màn đang mở thay vì stack thêm, nhưng không nên cấm mọi click có cùng command 5 phút. Với crash sau handoff trước khi đánh dấu consumed, cần route idempotent và checkpoint đủ để khôi phục an toàn.

### 24.3. TTL không phải security boundary duy nhất

Ví dụ `entry-42` được nhận ở `t=0`, deadline `t=300.000 ms` (5 phút **giả định**). Ở `t=299.999 ms` có thể còn hiệu lực nếu auth/permission đạt; ở `t=300.000 ms` đã hết hạn theo quy tắc `now >= expiresAt`. Nhưng một lệnh chưa hết hạn vẫn phải bị từ chối nếu account đổi. TTL chỉ hạn chế ý định bị treo lâu, **không tự cấp quyền**.

## 25. Offline-first và side effects: mở màn khác ghi nghiệp vụ

Đôi khi người dùng dùng shortcut khi ngoại tuyến, nhất là ứng dụng giao nhận trong hầm, thang máy hoặc vùng sóng yếu. Thiết kế tốt là mở đúng màn, thông báo trạng thái hiện tại và bảo vệ dữ liệu đã stage.

### 25.1. Ba mức tác vụ

| Mức | Ví dụ | Khi offline | Quy tắc |
| --- | --- | --- | --- |
| **Navigation-only** | OpenTasks | Mở danh sách cache đúng account hoặc empty/offline state | Không gửi network giả |
| **Local preparation** | ScanProof | Mở camera nếu permission; stage file vào app storage | Tách camera/storage khỏi server commit |
| **Server side effect** | SendProof / CompleteOrder | Lưu outbox nếu user xác nhận và policy cho phép | Stable operationId, auth, retry/idempotency và ACK |

**Shortcut “Quét chứng từ” không được tự đánh dấu đơn hoàn tất.** Sau khi user chụp:
1. Stage file app-private, hash/size/metadata.
2. Xác minh owner account/tenant/order và permission.
3. Đợi user review/confirm nếu cần.
4. Commit local DB/outbox theo business policy.
5. Đặt công việc upload qua WorkManager/JobScheduler/URLSession tương ứng.
6. Chỉ nói “Đã gửi/Hoàn tất” sau backend receipt hợp lệ.

Shortcut chỉ giúp **đến bước đầu nhanh hơn**, không thay API lưu trữ ngoại tuyến, background tasks hoặc backend authorization.

### 25.2. Không tạo file ảnh A trong phiên B

Giả sử A bấm ScanProof, camera chuẩn bị mở, sau đó A logout và B login trước khi shutter được dùng. Coordinator phải **hủy/rebind flow capture theo account hiện hành**, không gắn file mới vào order 73 với token B hay để UI B thấy preview A. Nếu người dùng bắt đầu một draft hợp lệ ở A rồi tạm rời app, draft thuộc A và được bảo vệ bởi storage/DB ownership; B không thấy trong thư viện ảnh/tài liệu của Delivery trừ khi có quyền riêng.

### 25.3. Shortcut không là giấy phép chạy background

Một click “Đồng bộ ngay” không tự cấp quyền khởi chạy Android foreground service lúc app đang background, không làm iOS cho Swift thread chạy mãi. Nếu cần chuyển file lớn user-initiated, cân nhắc Android UIDT/FGS hợp lệ, iOS background URLSession; nếu sync deferrable, WorkManager/BGTaskScheduler theo điều kiện. Bài này chỉ thiết kế **điểm vào hành động**, không đào sâu chi tiết execution scheduler.

## 26. UX, accessibility, localization và telemetry

### 26.1. Tiêu chí UX

- **Nhãn ngắn và mô tả bằng động từ:** “Quét chứng từ”, “Công việc của tôi”, “Xem chờ gửi”.
- **Icon phù hợp nhiệm vụ:** camera cho quét, checklist cho công việc; không dùng icon “đã gửi” khi chưa backend ACK.
- **Không tiết lộ PII:** không tên khách, địa chỉ, dữ liệu thanh toán, tọa độ, token hoặc ảnh nhạy trong label/icon/URI.
- **Không lạm dụng static:** chỉ vài tác vụ phổ quát, dynamic cho ngữ cảnh có giá trị thật.
- **Không spam pin/prompts:** user quyết định, có đường in-app tương đương khi launcher không hỗ trợ.
- **Feedback đúng:** nếu shortcut bị từ chối vì account hoặc permission, hiển thị lý do thực tế và hành động khắc phục phù hợp.
- **Back stack nhất quán:** từ màn sâu về trang chính; không mắc kẹt ở một màn không còn phiên.
- **Localization:** dùng resources/String Catalog/InfoPlist strings; thử nhãn dài, tiếng Việt dấu, ngôn ngữ khác.
- **Accessibility:** TalkBack/VoiceOver đọc được tên action; icon không là tín hiệu duy nhất; có thao tác tương đương trong app.
- **OS settings:** tôn trọng parental/device policy, App Intents availability, launcher không hỗ trợ, không cố ép user bật permission rộng.

### 26.2. Những chỉ số có ý nghĩa

| Metric | Định nghĩa nên đo | Không được suy |
| --- | --- | --- |
| `shortcut_published` | App đã gửi request publish thành công | Người dùng chắc chắn đã thấy icon |
| `pin_requested` | User khởi xướng/ứng dụng gửi pin request | User đã chấp nhận pin |
| `shortcut_invoked` | Adapter nhận một entry event | Tác vụ nghiệp vụ đã hoàn tất |
| `entry_accepted` | Coordinator nhận vào queue | User đã đăng nhập và có quyền |
| `navigation_completed` | Router mở được target screen | File đã gửi hoặc đơn hoàn tất |
| `permission_denied` | OS/user từ chối quyền cần thiết | User từ chối toàn bộ ứng dụng |
| `unauthorized_route` | Backend/auth guard chặn route | Shortcut bị lỗi hệ điều hành |
| `entry_expired` | Pending request hết TTL | User không còn quan tâm ứng dụng |
| `duplicate_event_ignored` | Cùng requestId được delivery lần nữa | Mọi shortcut cùng action nên bị block |
| `task_confirmed` | Backend nhận và commit operation có receipt | FGS/shortcut đã chạy đúng giờ |

Chỉ log **action type/source/result, latency tổng hợp và app/OS version**; không log raw `orderRef`, tài khoản thật, token, URL chứa secret hoặc screenshot có dữ liệu khách. Nếu cần correlate request, dùng opaque ephemeral ID ngắn hạn với retention giới hạn.

### 26.3. Điểm vào thay thế quan trọng với Accessibility

Một người không thể nhấn giữ icon hoặc dùng Siri vẫn phải mở scanner/công việc qua **nút rõ trong app**. Tương tự, người đang bật Reduce Motion/VoiceOver không nên phụ thuộc animation để biết shortcut đã vào đúng màn. Đo UX bằng **thời gian từ yêu cầu tới màn dùng được**, không chỉ số lượt kích hoạt shortcut; một bước xác thực cần thiết không phải “chậm vô ích”.

## 27. Kotlin: reducer thuần cho EntryCommand và unit tests

Trước khi viết instrumentation tests với launcher thật, tách một hàm thuần: cho một request và ảnh chụp session/permission/current readiness, trả **quyết định**. Không gọi CameraX, NavController hoặc backend trực tiếp trong hàm.

### 27.1. Kotlin policy: explicit clock và account scope

~~~kotlin
sealed interface EntryAction {
    data object OpenTasks : EntryAction
    data object ScanProof : EntryAction
    data class ResumeOrder(val orderRef: String) : EntryAction
}

data class EntryRequest(
    val requestId: String,
    val action: EntryAction,
    val expiresAtMs: Long,
    // null: generic shortcut, không ràng buộc account tại lúc nhận.
    val accountAtReceive: String?,
    val sessionEpochAtReceive: Long?
)

data class EntryEnvironment(
    val appReady: Boolean,
    val account: String?,
    val sessionEpoch: Long,
    val cameraPermissionGranted: Boolean,
    val canViewRequestedOrder: Boolean,
    val consumedRequestIds: Set<String>
)

sealed interface EntryDecision {
    data object Expired : EntryDecision
    data object AlreadyHandled : EntryDecision
    data object Unauthorized : EntryDecision
    data object WaitForApp : EntryDecision
    data object NeedLogin : EntryDecision
    data object ExplainCameraPermission : EntryDecision
    data object OpenTasks : EntryDecision
    data object OpenScanner : EntryDecision
    data class OpenOrder(val ref: String) : EntryDecision
}

fun decideEntry(
    request: EntryRequest,
    environment: EntryEnvironment,
    nowMs: Long
): EntryDecision {
    if (nowMs >= request.expiresAtMs) {
        return EntryDecision.Expired
    }
    if (request.requestId in environment.consumedRequestIds) {
        return EntryDecision.AlreadyHandled
    }

    if (request.accountAtReceive != null) {
        if (request.accountAtReceive != environment.account ||
            request.sessionEpochAtReceive != environment.sessionEpoch
        ) {
            return EntryDecision.Unauthorized
        }
    }

    if (!environment.appReady) return EntryDecision.WaitForApp
    if (environment.account == null) return EntryDecision.NeedLogin

    return when (val action = request.action) {
        EntryAction.OpenTasks -> EntryDecision.OpenTasks
        EntryAction.ScanProof -> {
            if (environment.cameraPermissionGranted)
                EntryDecision.OpenScanner
            else
                EntryDecision.ExplainCameraPermission
        }
        is EntryAction.ResumeOrder -> {
            // Đây là kết quả giả của auth/permission check;
            // production cần kiểm tra backend thật.
            if (environment.canViewRequestedOrder)
                EntryDecision.OpenOrder(action.orderRef)
            else
                EntryDecision.Unauthorized
        }
    }
}
~~~

**Đọc đúng giới hạn:** `canViewRequestedOrder` chỉ là **fake đã được cấp từ policy** để test, không thể là Boolean do client tự tin để bỏ qua backend. `consumedRequestIds` phải được coordinator quản lý theo vòng đời; hàm không tự mark consumed. Command generic (không có accountAtReceive) có thể đi qua login và mở tác vụ cho account mới **nếu policy cho phép**, nhưng contextual command của A phải bị từ chối sau switch. Ví dụ dùng Kotlin `data object` (Kotlin 1.9+); phiên bản thấp hơn cần đổi cách khai báo phù hợp.

### 27.2. JUnit: test thời hạn, ranh giới account, permission và duplicate

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EntryDecisionPolicyTest {
    private val base = EntryEnvironment(
        appReady = true,
        account = "A",
        sessionEpoch = 7,
        cameraPermissionGranted = true,
        canViewRequestedOrder = true,
        consumedRequestIds = emptySet()
    )

    private fun req(
        id: String,
        action: EntryAction,
        account: String? = null,
        epoch: Long? = null
    ) = EntryRequest(
        requestId = id,
        action = action,
        expiresAtMs = 300_000L,
        accountAtReceive = account,
        sessionEpochAtReceive = epoch
    )

    @Test
    fun genericScanCanWaitForLogin() {
        val result = decideEntry(
            req("entry-1", EntryAction.ScanProof),
            base.copy(account = null),
            nowMs = 10L
        )
        assertEquals(EntryDecision.NeedLogin, result)
    }

    @Test
    fun missingCameraPermissionOpensExplanation() {
        val result = decideEntry(
            req("entry-2", EntryAction.ScanProof),
            base.copy(cameraPermissionGranted = false),
            nowMs = 10L
        )
        assertEquals(
            EntryDecision.ExplainCameraPermission, result
        )
    }

    @Test
    fun coldStartMustWaitForAppReady() {
        val result = decideEntry(
            req("entry-3", EntryAction.OpenTasks),
            base.copy(appReady = false),
            nowMs = 10L
        )
        assertEquals(EntryDecision.WaitForApp, result)
    }

    @Test
    fun oldAShortcutIsRejectedWithBSession() {
        val result = decideEntry(
            req(
                "entry-42",
                EntryAction.ResumeOrder("ref-73-abcd"),
                account = "A",
                epoch = 7
            ),
            base.copy(
                account = "B",
                sessionEpoch = 8,
                canViewRequestedOrder = false
            ),
            nowMs = 10L
        )
        assertEquals(EntryDecision.Unauthorized, result)
    }

    @Test
    fun backendPermissionCanBlockEvenWhenAActive() {
        val result = decideEntry(
            req(
                "entry-4",
                EntryAction.ResumeOrder("ref-73-abcd"),
                account = "A", epoch = 7
            ),
            base.copy(canViewRequestedOrder = false),
            nowMs = 10L
        )
        assertEquals(EntryDecision.Unauthorized, result)
    }

    @Test
    fun deadlineIsExclusive() {
        val request = req("entry-5", EntryAction.OpenTasks)
        assertEquals(
            EntryDecision.OpenTasks,
            decideEntry(request, base, nowMs = 299_999L)
        )
        assertEquals(
            EntryDecision.Expired,
            decideEntry(request, base, nowMs = 300_000L)
        )
    }

    @Test
    fun sameRequestIdAlreadyHandledIsNotReplayed() {
        val request = req("entry-6", EntryAction.OpenTasks)
        assertEquals(
            EntryDecision.AlreadyHandled,
            decideEntry(
                request,
                base.copy(consumedRequestIds = setOf("entry-6")),
                nowMs = 100L
            )
        )
    }

    @Test
    fun authorizedOrderOpensOnlyAfterChecks() {
        val request = req(
            "entry-7",
            EntryAction.ResumeOrder("ref-73-abcd"),
            account = "A", epoch = 7
        )
        assertEquals(
            EntryDecision.OpenOrder("ref-73-abcd"),
            decideEntry(request, base, nowMs = 100L)
        )
    }
}
~~~

**Không coi 8 test này là bằng chứng launcher/Android SDK hoạt động hoàn chỉnh.** Chúng chỉ kiểm tra domain decision. Còn phải test `onCreate/onNewIntent`, actual `ShortcutManagerCompat` update/disable/pin, back stack, runtime camera permission, external Intents, account DB/backend integration và các launcher khác nhau.

### 27.3. Một lỗi test dễ mắc: ép mọi click cùng action thành duplicate

`requestId` phân biệt **delivery của một entry event**, không phải chính tên `ScanProof`. Nếu user đã mở scanner, đóng màn, rồi chủ động nhấn shortcut lần nữa, coordinator có thể cho mở lại. Nếu test cho rằng “`ScanProof` đã chạy một lần ⇒ mọi lần sau đều duplicate” thì UX sai. Với server side effects, dùng **operationId nghiệp vụ khác requestId điều hướng**, không dùng một key chung để tránh lẫn tính chất.

## 28. Swift: policy tương tự và XCTest cho cảnh lạnh/ấm, tài khoản A/B

UIKit quick actions/App Intents đều có thể chuyển thành một enum có cùng ý nghĩa với Android; Swift model giữ `Date`/clock fake và account identity rõ ràng.

### 28.1. Swift model thuần

~~~swift
import Foundation

enum DeliveryEntry: Equatable {
    case openTasks
    case scanProof
    case resumeOrder(ref: String)
}

struct DeliveryEntryRequest {
    let requestId: String
    let action: DeliveryEntry
    let expiresAt: Date
    let accountAtReceive: String?
    let epochAtReceive: Int?
}

struct DeliveryEntryEnvironment {
    let appReady: Bool
    let account: String?
    let sessionEpoch: Int
    let cameraPermissionGranted: Bool
    let canViewRequestedOrder: Bool
    let consumedIds: Set<String>
}

enum DeliveryEntryDecision: Equatable {
    case expired
    case alreadyHandled
    case unauthorized
    case waitForApp
    case needLogin
    case explainCameraPermission
    case openTasks
    case openScanner
    case openOrder(ref: String)
}

func decideDeliveryEntry(
    _ request: DeliveryEntryRequest,
    environment: DeliveryEntryEnvironment,
    now: Date
) -> DeliveryEntryDecision {
    if now >= request.expiresAt { return .expired }
    if environment.consumedIds.contains(request.requestId) {
        return .alreadyHandled
    }

    if let capturedAccount = request.accountAtReceive {
        guard capturedAccount == environment.account,
              request.epochAtReceive == environment.sessionEpoch
        else { return .unauthorized }
    }

    guard environment.appReady else { return .waitForApp }
    guard environment.account != nil else { return .needLogin }

    switch request.action {
    case .openTasks:
        return .openTasks
    case .scanProof:
        return environment.cameraPermissionGranted
            ? .openScanner : .explainCameraPermission
    case .resumeOrder(let ref):
        return environment.canViewRequestedOrder
            ? .openOrder(ref: ref) : .unauthorized
    }
}
~~~

**Mã là policy học tập**, không dùng Boolean giả `canViewRequestedOrder` thay backend. Với App Intents chạy ngoài app process/extension, account/repository và navigation bridge cần cơ chế IPC/shared storage phù hợp, không tin singletons trong RAM sẽ luôn tồn tại. SwiftUI state/UI mutations phải chạy trên MainActor; hàm thuần trên không phụ thuộc UI actor.

### 28.2. XCTest cho deadline, B không xem đơn A, quyền camera

~~~swift
import XCTest

final class DeliveryEntryPolicyTests: XCTestCase {
    private let t0 = Date(timeIntervalSince1970: 1_000)
    private var deadline: Date {
        t0.addingTimeInterval(300)
    }

    private func request(
        _ action: DeliveryEntry,
        id: String = "entry-42",
        account: String? = nil,
        epoch: Int? = nil
    ) -> DeliveryEntryRequest {
        DeliveryEntryRequest(
            requestId: id,
            action: action,
            expiresAt: deadline,
            accountAtReceive: account,
            epochAtReceive: epoch
        )
    }

    private var readyA: DeliveryEntryEnvironment {
        DeliveryEntryEnvironment(
            appReady: true,
            account: "A",
            sessionEpoch: 7,
            cameraPermissionGranted: true,
            canViewRequestedOrder: true,
            consumedIds: []
        )
    }

    func testAnonymousGenericShortcutWaitsForLogin() {
        var env = readyA
        env = DeliveryEntryEnvironment(
            appReady: env.appReady,
            account: nil,
            sessionEpoch: env.sessionEpoch,
            cameraPermissionGranted: env.cameraPermissionGranted,
            canViewRequestedOrder: false,
            consumedIds: env.consumedIds
        )
        XCTAssertEqual(
            decideDeliveryEntry(
                request(.openTasks),
                environment: env, now: t0
            ),
            .needLogin
        )
    }

    func testColdStartKeepsPendingAction() {
        let env = DeliveryEntryEnvironment(
            appReady: false,
            account: "A",
            sessionEpoch: 7,
            cameraPermissionGranted: true,
            canViewRequestedOrder: true,
            consumedIds: []
        )
        XCTAssertEqual(
            decideDeliveryEntry(
                request(.openTasks),
                environment: env, now: t0
            ),
            .waitForApp
        )
    }

    func testStaleAShortcutDeniedForB() {
        let b = DeliveryEntryEnvironment(
            appReady: true,
            account: "B",
            sessionEpoch: 8,
            cameraPermissionGranted: true,
            canViewRequestedOrder: false,
            consumedIds: []
        )
        XCTAssertEqual(
            decideDeliveryEntry(
                request(
                    .resumeOrder(ref: "ref-73-abcd"),
                    account: "A", epoch: 7
                ),
                environment: b, now: t0
            ),
            .unauthorized
        )
    }

    func testCameraPermissionRequired() {
        let env = DeliveryEntryEnvironment(
            appReady: true,
            account: "A",
            sessionEpoch: 7,
            cameraPermissionGranted: false,
            canViewRequestedOrder: true,
            consumedIds: []
        )
        XCTAssertEqual(
            decideDeliveryEntry(
                request(.scanProof),
                environment: env, now: t0
            ),
            .explainCameraPermission
        )
    }

    func testExpirationBoundary() {
        let entry = request(.openTasks)
        XCTAssertEqual(
            decideDeliveryEntry(
                entry, environment: readyA,
                now: deadline.addingTimeInterval(-0.001)
            ),
            .openTasks
        )
        XCTAssertEqual(
            decideDeliveryEntry(
                entry, environment: readyA,
                now: deadline
            ),
            .expired
        )
    }

    func testDuplicateIsNotNavigatedTwice() {
        let env = DeliveryEntryEnvironment(
            appReady: true,
            account: "A",
            sessionEpoch: 7,
            cameraPermissionGranted: true,
            canViewRequestedOrder: true,
            consumedIds: ["entry-42"]
        )
        XCTAssertEqual(
            decideDeliveryEntry(
                request(.openTasks),
                environment: env, now: t0
            ),
            .alreadyHandled
        )
    }

    func testAuthorizedResumeHasOnlyOpaqueReference() {
        XCTAssertEqual(
            decideDeliveryEntry(
                request(
                    .resumeOrder(ref: "ref-73-abcd"),
                    account: "A", epoch: 7
                ),
                environment: readyA, now: t0
            ),
            .openOrder(ref: "ref-73-abcd")
        )
    }
}
~~~

**XCTest trên kiểm tra logic, không giả bộ đã test hệ điều hành.** Cần chạy iOS device tests cho `Info.plist`, quick action long-press, scene cold/warm, dynamic updates, App Shortcuts/Siri/Spotlight availability, permission camera và multi-window. Các fixture A/B/epoch ở đây là **dữ liệu giả**; backend vẫn phải từ chối B khi yêu cầu chi tiết đơn 73.

### 28.3. Những kiểm thử tích hợp không thể thay bằng unit

- iOS `connectionOptions.shortcutItem` khi app chưa chạy, rồi `windowScene(_:performActionFor:)` lúc app đang active.
- SwiftUI App bridge không phát hai entry cho một shortcut.
- `completionHandler` của UIKit luôn được gọi đúng một lần.
- Dynamic quick action từ phiên A được cập nhật khi logout, nhưng callback cũ vẫn an toàn.
- App Shortcut voice phrase/Spotlight hiện đúng ngôn ngữ và `perform()` chuyển intent tới router thực.
- Multi-scene: entry đưa đúng scene/window và account; không mở preview A trong window B.
- OS camera permission denied/revoked khi user bấm ScanProof.
- Accessibility: VoiceOver đọc labels đúng, có đường trong app tương đương.

## 29. Ma trận 40 ca kiểm thử system integration shortcuts và entry routing

Các ca **độc lập** trừ khi ghi timeline. Fixture: `install-01`, Delivery app `com.example.delivery`; A/`org-1` được phép đơn 73, B chỉ được phép đơn 91; `sessionEpoch A=7, B=8`, route opaque `ref-73-abcd`, một event `entry-42` với deadline **300.000 ms** (giả định). Không lấy accountId/permission từ shortcut làm quyền thật.

| ID | Thiết lập/tình huống | Kỳ vọng |
| --- | --- | --- |
| SI-01 | Android static shortcut sau cài trước login | Có thể mở app, auth gate dẫn tới login |
| SI-02 | Android manifest thiếu metadata `android.app.shortcuts` | Static shortcuts không được publish đúng |
| SI-03 | XML static có intent tới Activity không tồn tại | Test build/launcher route phát hiện lỗi |
| SI-04 | Launcher hỗ trợ app shortcuts, user nhấn giữ icon | Menu hiển thị tác vụ được OS chọn |
| SI-05 | Launcher không hỗ trợ shortcuts | App vẫn có nút ScanProof/OpenTasks trong UI |
| SI-06 | Android dynamic shortcut publish thành công | Không suy user chắc đã nhìn thấy icon |
| SI-07 | Android dynamic publish rate-limited | Log category/fallback, không loop trong Compose |
| SI-08 | Android user từ chối pin | Không khẳng định đã ghim icon |
| SI-09 | Android pinned shortcut còn khi dynamic bị remove | Chạm icon cũ vẫn qua auth/permission gate |
| SI-10 | Android pinned contextual A, B login | B không thấy dữ liệu đơn 73 |
| SI-11 | Android shortcut ID cũ sau app update | Migration/fallback, không crash |
| SI-12 | Android external Intent tự giả `delivery://entry/scan-proof` | Parser xem untrusted, không cấp quyền |
| SI-13 | URI unknown path/query quá dài | Parser từ chối an toàn |
| SI-14 | Android onCreate cold start trước NavHost | Stage command, chờ appReady rồi route |
| SI-15 | Android onNewIntent warm start | Route mới nhưng không tạo hai camera sessions |
| SI-16 | Process death / Activity recreation replay old Intent | Không lặp nghiệp vụ, dedup request hợp lý |
| SI-17 | Android back stack sau shortcut mở màn sâu | Back/up về root hợp lý, không lộ cache A |
| SI-18 | Android dynamic shortcut gọi từ launcher khi no network | Mở offline state đúng account, không crash |
| SI-19 | Android camera denied khi ScanProof | Màn giải thích/fallback; không mở camera trái quyền |
| SI-20 | Android camera permission revoked trong Settings | Recheck trước camera, graceful UX |
| SI-21 | iOS static quick action trong Info.plist | Có thể xuất hiện trước lần đầu app chạy |
| SI-22 | iOS dynamic quick action runtime | `UIApplication.shared.shortcutItems` cập nhật đúng |
| SI-23 | iOS static chiếm slot menu | Dynamic có thể không hiển thị; không hứa số lượng |
| SI-24 | iOS cold start từ Home Screen quick action | Nhận `connectionOptions.shortcutItem` và stage |
| SI-25 | iOS scene đang chạy, user chọn quick action | `windowScene(_:performActionFor:)` và completion |
| SI-26 | iOS AppDelegate deprecated callback với Scene lifecycle | Không dựa vào đường cũ để nhận quick action |
| SI-27 | iOS dynamic item từ A còn sau logout offline | Nội dung không PII, route kiểm tra quyền |
| SI-28 | iPadOS có hai scenes, một scene sẵn, một đang restore | Command đi đúng scene, không dùng global UI sai |
| SI-29 | iOS App Intent được Siri/Shortcuts gọi | `openAppWhenRun` + routing bridge, không auto commit |
| SI-30 | App Shortcut phrase thiếu `applicationName`/localization | App Shortcuts validation/preview phát hiện |
| SI-31 | Android/iOS widget action mở cùng màn tasks | Cùng router/auth, không bypass session |
| SI-32 | Universal Link/App Link có verified domain | Domain association không thay user authorization |
| SI-33 | Notification tap route đơn A khi B active | Backend 403, không mở đơn 73 cho B |
| SI-34 | Account A logout epoch7, B login epoch8 | Pending contextual command A bị loại |
| SI-35 | Event `entry-42` t=299.999 ms | Còn hạn nếu các kiểm tra khác đều đạt |
| SI-36 | Event `entry-42` t=300.000 ms | Expired đúng ranh giới |
| SI-37 | Cùng requestId đã consumed được dispatch lại | Không navigate/commit lần nữa |
| SI-38 | User đóng scanner rồi bấm ScanProof event mới | Có thể mở lại; không chặn chỉ vì cùng action |
| SI-39 | Shortcut đề nghị SendProof khi chưa review | Chỉ mở màn chuẩn bị/xác nhận, chưa upload/commit |
| SI-40 | TalkBack/VoiceOver, nhãn dài, user không nhấn giữ icon | Label dễ hiểu và có lối vào in-app tương đương |

### 29.1. Các tầng kiểm thử và bằng chứng

| Tầng | Ca phù hợp | Bằng chứng |
| --- | --- | --- |
| Pure unit Kotlin/Swift | SI-13, SI-34–SI-38 | Tests theo explicit clock/session/consumedIds |
| Android instrumentation | SI-01–SI-20 | API level, targetSdk, launcher, Intent, NavController, permissions |
| Android cross-launcher | SI-04–SI-11 | Launcher hỗ trợ pin/long-press, rate limit, stale pinned |
| iOS device/XCTest UI | SI-21–SI-28 | iOS/iPadOS/scene lifecycle, Home Screen menu, app restore |
| App Intents integration | SI-29–SI-30 | App Shortcut Preview, Siri/Spotlight availability, localization |
| Backend authorization | SI-10, SI-32–SI-34 | A/B identity, status 200/403, tenant isolation |
| Offline/process tests | SI-14, SI-16, SI-18 | DB/Keychain restore, pending command expiry, no extra side effect |
| Privacy/accessibility | SI-10, SI-27, SI-33, SI-40 | Launcher/lock screen screenshots đã redact, TalkBack/VoiceOver |

**Không báo PASS vì “đã tạo được ShortcutInfoCompat object”**: cần kiểm tra native launcher/UIScene/App Intents và đường điều hướng thực. Nếu thiết bị/launcher không hỗ trợ, ghi **NOT_APPLICABLE** hoặc **BLOCKED** có căn cứ, không biến case thành PASS giả. Không cần chạy STEP 6 QA học thuật ở bước viết nội dung này.

## 30. Bài thực hành, checklist phát hành và tài liệu tham khảo

### 30.1. Đề bài tự chứa: Delivery shortcuts trên thiết bị dùng chung

**Ngữ cảnh (giả định):**

- App `com.example.delivery` trên Android/iOS, installation `install-01`.
- Nhân viên **A** thuộc `org-1` được phép xem/sửa đơn **73**. Nhân viên **B** chỉ có quyền đơn **91**, cùng dùng thiết bị sau A.
- `sessionEpoch` khi A login là **7**; khi B login là **8**.
- Hai action luôn có: `scan_proof` (“Quét chứng từ”) và `open_tasks` (“Công việc của tôi”).
- Một action contextual `resume_order(ref-73-abcd)` được đề nghị khi A đang dùng app, **không chứa tên khách, địa chỉ, token hoặc file ảnh**.
- Với một event giả `entry-42` nhận tại `t=0`, TTL là **300.000 ms**; hết hạn khi `now >= 300.000`. Đây **không phải TTL của OS**, chỉ là quy tắc app để học cách xử lý pending command.
- Permission camera lúc đầu **chưa được cấp**; khi user mở scanner, app cần xin quyền trong foreground và chờ user thực sự chụp.
- Backend vẫn kiểm tra quyền đơn 73/91 trên mỗi GET/POST. Shortcut và ref opaque **không cấp quyền**.
- Android có thể giữ pinned shortcut của A qua logout; iOS dynamic quick actions được app cập nhật nhưng callbacks cũ vẫn có thể đến.
- Một chứng từ chụp được từ scanner sẽ lưu offline trước; upload/ACK thuộc workflow khác, **không tự chạy chỉ vì shortcut được mở**.

### 30.2. Mười sáu nhiệm vụ người học

1. Lập bảng phân loại: Android static/dynamic/pinned, iOS Home Screen static/dynamic, iOS App Shortcut, widget, verified link và notification action. Mỗi loại ghi nơi hiển thị, API và lifecycle.
2. Chọn hai stable commands phù hợp để xuất bản static cho cả Android và iOS; giải thích vì sao không đưa `resume_order` của A vào static.
3. Viết `AndroidManifest.xml` metadata và `res/xml/shortcuts.xml` có hai action với label được localize.
4. Viết Kotlin `ShortcutInfoCompat`/`ShortcutManagerCompat` publish dynamic và xử lý fallback khi rate limit/launcher không hỗ trợ.
5. Thiết kế nút user-initiated “Ghim Quét chứng từ”, gọi pin request chỉ trên launcher hỗ trợ; phân biệt request success với user pin success.
6. Nêu chiến lược khi A logout nhưng Android pinned contextual icon vẫn tồn tại; giải thích vì sao removeDynamic không đủ.
7. Viết `parseAndroidEntry` với allowlist scheme/host/path, opaque ref, giới hạn kích thước; thử một URI độc hại.
8. Nối parser vào `onCreate`/`onNewIntent` mà không gọi camera/HTTP trước app auth/DB ready.
9. Viết `Info.plist` khai báo Home Screen static quick actions iOS với title, type và icon đúng.
10. Tạo một dynamic quick action bằng `UIApplicationShortcutItem`; đảm bảo không trùng static items ngoài chủ đích.
11. Xử lý iOS `connectionOptions.shortcutItem` và `windowScene(_:performActionFor:completionHandler:)` theo một pending coordinator; ghi rõ khi gọi completion.
12. Định nghĩa `AppIntent`/`AppShortcutsProvider` cho “Công việc của tôi”; giải thích vì sao `openAppWhenRun` chưa tự điều hướng.
13. Thiết kế `EntryRequest` có requestId, schemaVersion, deadline, sessionEpoch và quy tắc one-shot/hết hạn.
14. Với `t=299.999`/`t=300.000`, tính event còn hạn hay đã hết; thử cùng requestId đã consumed và một lần click mới cùng action.
15. Viết test A→B: user B chạm pinned `ref-73-abcd`/notification từ A; server 403 và không mở cached data của A.
16. Chọn **ít nhất 20 ca SI-01…SI-40** để làm test plan, ghi Android/iOS/launcher/OS, setup, expected, evidence, PASS/FAIL/BLOCKED và privacy check.

### 30.3. Các nhánh độc lập và tự đối chiếu

**Các nhánh bên dưới là độc lập** trừ khi nêu rõ cùng timeline; không cộng tất cả thành một quy trình đã xảy ra.

| Nhánh | Dữ kiện/điều kiện | Kết quả tự đối chiếu |
| --- | --- | --- |
| P1 — Android static | User cài xong bấm ScanProof chưa login | Mở app/login; không camera ngầm |
| P2 — Android dynamic | Publisher push shortcut nhưng launcher không hiện | Không coi là lỗi nghiệp vụ, fallback trong app |
| P3 — Android pinned | User từ chối pin | Không hứa icon đã tạo |
| P4 — Android logout | Shortcut contextual A được remove dynamic nhưng pinned còn | Pinned vẫn có thể tồn tại; auth gate bảo vệ |
| P5 — Android cold | Intent đến khi DB/NavHost chưa ready | Stage pending, route sau init |
| P6 — Android warm | User bấm shortcut khi Activity đang chạy | onNewIntent hoặc đường task tương đương; không double camera |
| P7 — Android permission | Camera bị denied | Giải thích và fallback, không capture |
| P8 — iOS static | Shortcut được khai trong Info.plist trước first launch | Có thể hiện trong Home Screen menu |
| P9 — iOS dynamic | Hai static chiếm slots, dynamic không xuất hiện | OS/giới hạn menu, không hứa số lượng |
| P10 — iOS cold | Scene mới tạo từ quick action | Lấy connectionOptions.shortcutItem và stage |
| P11 — iOS warm | Scene đang active nhận quick action | windowScene callback + completion đúng |
| P12 — App Intent | Siri chạy “Mở công việc…” | AppIntent route/permission; không tự gửi chứng từ |
| P13 — A/B | A epoch7→B epoch8, B mở ref đơn A | Deny, không leak cache A |
| P14 — TTL | entry-42 t=299.999 ms | Còn hạn **nếu** auth/permission cũng đạt |
| P15 — TTL | entry-42 t=300.000 ms | Hết hạn vì `now >= expiresAt` |
| P16 — Duplicate | Cùng entry-42 đã consumed được phát lại | Không route/commit lần hai |
| P17 — User click lại | User tạo một event mới cho ScanProof | Có thể mở lại nếu policy/permission cho phép |
| P18 — Offline | User bấm OpenTasks khi offline | Data cache đúng owner hoặc offline/empty UI |
| P19 — Authorization | B có camera permission nhưng không có quyền đơn 73 | Không sửa/chụp tài liệu cho đơn 73 |
| P20 — Side effect | User chỉ bấm ScanProof, chưa chụp/confirm | Không tạo upload, không đánh dấu đơn xong |

**Tiêu chí đạt:** người học chọn đúng API native cho từng bề mặt, không lộ dữ liệu qua launcher/shortcuts, hiểu cold/warm routing, phân biệt OS permission với business authorization và chứng minh callback/pinned stale không thể vượt account A/B.

### 30.4. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi Android pinned giống iOS dynamic Home Screen quick action | Sai UI và lifecycle | Phân biệt bề mặt |
| Xuất bản mọi order thành static shortcut | Bị stale/PII lộ | Static chỉ stable actions |
| Dynamic shortcut có tên khách/địa chỉ | Pinned/launcher leak dù logout | Generic label, opaque ref |
| `removeDynamicShortcuts` nghĩa pinned icon biến mất | B vẫn có thể chạm icon | Auth guard + disable khi hợp lệ |
| Tự pin icon mà không hỏi user | OS không cho/UX ép buộc | requestPin + launcher/user consent |
| Boolean publish true = user thấy và pin | Metrics sai | Phân biệt requested/published/visible |
| Publish shortcut trong mỗi Compose recomposition | Rate limit/spam | Coordinator/dedup/batch |
| Exported Activity tin Intent extras | IDOR, side effect | Allowlist parser + server auth |
| URI/ref mang accountId nên được quyền | B có thể mở đơn A | Server check principal/tenant |
| Chỉ xử lý Android `onCreate` | Mất warm navigation | Test onNewIntent/task behavior |
| Chỉ xử lý Android `onNewIntent` | Cold start không mở đích | Stage từ onCreate |
| Navigate trước NavHost/DB ready | Mất command/crash | Pending coordinator |
| Back stack từ shortcut sai | User bị kẹt ở màn sâu | Navigation graph/up behavior |
| Rehydrate old Intent như click mới | Lặp mở camera/HTTP | Stable event ID và consumed state |
| Dedup mọi ScanProof trong 5 phút | Không cho user mở lại hợp lệ | Dedup cùng event, không cùng action |
| iOS dùng AppDelegate deprecated trong scene app | Không nhận callback | UIScene lifecycle |
| Cold iOS quick action xử lý trước khi root UI tạo | Route mất | Stage connectionOptions, drain |
| `completionHandler` không được gọi | Contract OS sai | Callback đúng một lần |
| `UIApplication.shortcutItems` là AppShortcutProvider | Không xuất hiện trên Siri/Shortcuts như mong | Dùng App Intents riêng |
| `openAppWhenRun=true` tự mở đúng màn | Mở app nhưng không route | Nối AppIntent → coordinator |
| Dùng một singleton scene global trên iPad | Điều hướng sai cửa sổ | Per-scene routing/target |
| Shortcut click tự cấp quyền camera | Vi phạm OS permission | Ask in foreground |
| Shortcut ScanProof tự upload | Side effect ngoài ý muốn | Review/outbox/idempotency |
| A logout rồi B thấy cached order 73 | Rò dữ liệu | Clear account scope/auth gate |
| Dynamic cleanup luôn chạy kể cả force-stop | Không đúng lifecycle | Route-time permission check |
| Chỉ test trên một Android launcher/iOS simulator | Thiếu platform quirks | Device/launcher matrix |
| Shortcut duy nhất để truy cập scanner | Không accessible/fallback | Có nút trong app |
| Log raw orderRef/PII để đo shortcut usage | Lộ dữ liệu | Opaque/aggregate telemetry |

### 30.5. Checklist phát hành

- [ ] Các action được chọn theo tần suất thực tế và giá trị người dùng, không phải vì OS có API.
- [ ] Android static shortcuts khai đúng metadata ở LAUNCHER Activity và XML/tài nguyên hợp lệ.
- [ ] Android dynamic shortcuts dùng `ShortcutManagerCompat` với IDs ổn định và xử lý false/rate limit.
- [ ] Android pinned request chỉ từ user action, không khẳng định user chấp nhận pin.
- [ ] Không có PII/token/địa chỉ/ảnh khách trong title, icon, URI, Intent extras hoặc Spotlight index.
- [ ] Logout/account switch cleanup dynamic đúng và pinned stale vẫn không vượt được auth gate.
- [ ] `disableShortcuts` chỉ dùng khi API/shortcut type cho phép; không giả có quyền xóa icon user ghim.
- [ ] Intent parser allowlist scheme/host/path, giới hạn args và version compatibility.
- [ ] Android cold/warm/task recreation/back stack được kiểm tra với Activity/Compose Navigation thực.
- [ ] iOS static `UIApplicationShortcutItems` tồn tại và labels/localization/icon đúng.
- [ ] iOS dynamic `UIApplication.shared.shortcutItems` cập nhật có chủ đích, không duplicating static nếu không cần.
- [ ] iOS `UIScene.ConnectionOptions.shortcutItem` và `windowScene(_:performActionFor:)` xử lý đủ; completion đúng một lần.
- [ ] SwiftUI/UIKit app coordinator không làm rơi pending command khi root chưa sẵn.
- [ ] App Intents/App Shortcuts có implementation routing/availability/localization, không coi `openAppWhenRun` đủ.
- [ ] Tương tác Widget, App/Universal Link và notification đều qua auth/permission router phù hợp.
- [ ] Account A/B, tenant và role được kiểm tra ở backend trên mỗi dữ liệu nhạy cảm.
- [ ] Camera/location/file permission được hỏi đúng lúc trong foreground, không suy từ shortcut.
- [ ] Pending entry có requestId/TTL, tránh replay/duplicate và không mất route sau process death.
- [ ] Side effect đòi user confirmation, DB/outbox và backend idempotency; shortcut không tự hoàn thành đơn.
- [ ] Có fallback UI khi launcher không hỗ trợ shortcut hoặc iOS App Intents không available.
- [ ] Labels/VoiceOver/TalkBack/long text/Reduce Motion và các ngôn ngữ đã được thử.
- [ ] Test trên launcher Android khác nhau và iPhone/iPadOS scenes, cold/warm/background/force-stop.
- [ ] Telemetry không log secret/PII; phân biệt published, invoked, navigated và confirmed.
- [ ] Các test SDK/device thực được ghi riêng, không thay bằng việc mã Kotlin/Swift mẫu đã đọc được.
- [ ] Không thực hiện vòng Content QA học thuật STEP 6, phát hành store hoặc build Gradle/Xcode trong bước viết lesson này.

### 30.6. Câu hỏi tự đánh giá

1. Android static, dynamic và pinned shortcut khác nhau thế nào?
2. Tại sao một pinned shortcut của A có thể vẫn còn khi B login?
3. `removeDynamicShortcuts` và `disableShortcuts` có cùng mục đích không?
4. `requestPinShortcut` trả về true có chứng minh user đã ghim không?
5. URI shortcut trỏ đúng package có được tin là yêu cầu đã authenticated không?
6. Vì sao phải xử lý cả `onCreate` và `onNewIntent` trên Android?
7. iOS static `UIApplicationShortcutItems` và dynamic `shortcutItems` được đăng ký ở đâu?
8. Khi app dùng UIScene, cold quick action và warm quick action đến từ callback nào?
9. `UIApplicationDelegate.application(_:performActionFor:)` còn là lựa chọn ưu tiên cho scene app không?
10. App Intents/App Shortcuts khác menu Home Screen quick actions ở điểm nào?
11. `openAppWhenRun=true` có đồng nghĩa đã mở đúng scanner screen không?
12. Vì sao phải kiểm tra camera permission và quyền đơn hàng **riêng**?
13. Event cùng `requestId` khác thế nào với user bấm cùng action lần nữa?
14. Pending entry có TTL còn hạn thì đã chắc được phép mở dữ liệu chưa?
15. Khi A logout offline mà B vào app, cách bảo vệ pinned shortcut/Spotlight cache là gì?

**Gợi ý trả lời:** (1) XML/Runtime/User pinned; (2) launcher giữ bản user ghim; (3) không, remove dynamic ≠ disable pinned; (4) không; (5) không, exported Intent untrusted; (6) cold/warm khác lifecycle; (7) Info.plist và UIApplication.shared; (8) `connectionOptions.shortcutItem`/`windowScene performActionFor`; (9) không, dùng UIScene; (10) framework/bề mặt khác; (11) không, cần router; (12) OS permission khác business authorization; (13) cùng event bị replay, click mới là event mới; (14) không, còn auth/owner; (15) generic labels, cleanup best-effort, route-time auth, cache scope.

### 30.7. Tài liệu chính thức cần đối chiếu theo SDK/OS

- Android — [Create shortcuts](https://developer.android.com/develop/ui/compose/system/shortcuts/creating-shortcuts): static XML, dynamic `ShortcutManagerCompat` và pinned shortcuts.
- Android — [Manage shortcuts](https://developer.android.com/develop/ui/compose/system/shortcuts/managing-shortcuts): update/remove/disable, pinned copies, limits và rate limiting.
- Android — [ShortcutManagerCompat API](https://developer.android.com/reference/androidx/core/content/pm/ShortcutManagerCompat): `pushDynamicShortcut`, `setDynamicShortcuts`, `requestPinShortcut`, `disableShortcuts`.
- Android — [ShortcutInfoCompat](https://developer.android.com/reference/androidx/core/content/pm/ShortcutInfoCompat): builder, labels, intent và icons.
- Android — [ShortcutManager](https://developer.android.com/reference/android/content/pm/ShortcutManager): platform semantics, immutability và lifecycle.
- Android — [Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): single navigation host, intents và back stack.
- Android — [App Links](https://developer.android.com/training/app-links): verified links là nguồn khác với launcher shortcuts.
- Android — [Request runtime permissions](https://developer.android.com/training/permissions/requesting): camera/location permissions trong foreground.
- Android — [Google Assistant/App Actions](https://developer.android.com/develop/devices/assistant/overview): capabilities/Assistant surfaces khác launcher shortcut.
- Apple — [Add Home Screen quick actions](https://developer.apple.com/documentation/uikit/add-home-screen-quick-actions): static Info.plist, dynamic quick actions và scene cold/warm callbacks.
- Apple — [UIApplicationShortcutItem](https://developer.apple.com/documentation/uikit/uiapplicationshortcutitem): type, labels, icon, userInfo và limits.
- Apple — [UIScene.ConnectionOptions.shortcutItem](https://developer.apple.com/documentation/uikit/uiscene/connectionoptions/shortcutitem): cold-launch scene entry.
- Apple — [UIApplication.shortcutItems](https://developer.apple.com/documentation/uikit/uiapplication/shortcutitems): dynamic Home Screen quick actions.
- Apple — [UIApplicationDelegate shortcut handler (deprecated)](https://developer.apple.com/documentation/uikit/uiapplicationdelegate/application%28_%3Aperformactionfor%3Acompletionhandler%3A%29): scene lifecycle thay callback cũ.
- Apple — [AppShortcutsProvider](https://developer.apple.com/documentation/appintents/appshortcutsprovider): đăng ký App Shortcuts cho Shortcuts/Siri/Spotlight.
- Apple — [Creating your first app intent](https://developer.apple.com/documentation/appintents/creating-your-first-app-intent): `AppIntent`, metadata, perform và verification.
- Apple — [Accelerating app interactions with App Intents](https://developer.apple.com/documentation/appintents/acceleratingappinteractionswithappintents): mẫu `openAppWhenRun`, App Shortcuts phrases và Navigation model.
- Apple — [Supporting Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app): external URL routing.
- Apple — [NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): SwiftUI navigation state/route.
- Apple — [XCTest](https://developer.apple.com/documentation/xctest): unit và UI tests cho Swift code.

**Kết luận:** Shortcuts và quick actions là **cửa vào tác vụ**, không phải quyền truy cập hoặc sự bảo đảm app luôn đang chạy. Android static/dynamic/pinned shortcuts và iOS Home Screen quick actions/App Intents khác nhau ở cách đăng ký và lifecycle, nhưng đều cần một **EntryCommand rõ ràng, parser theo allowlist, đợi app/auth/DB sẵn sàng, kiểm tra permission và quyền backend trước khi điều hướng**. Đặc biệt với thiết bị dùng chung, **pinned shortcut cũ của A không bao giờ được giúp B xem đơn 73**; việc khôi phục trạng thái, chống duplicate và nội dung không nhạy ngay trên launcher là nền tảng để điểm vào nhanh mà vẫn an toàn.

