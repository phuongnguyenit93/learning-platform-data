# Kiểm soát component export, URL scheme và cơ chế chia sẻ dữ liệu

## Bối cảnh và mục tiêu học tập

Ứng dụng **Kho Di Động** cho phép nhân viên đăng nhập, quản lý phiếu nhập hàng ngoại tuyến, quét mã vạch, chụp chứng từ và chia sẻ báo cáo PDF. Bộ phận vận hành muốn mở một phiếu bằng liên kết được gửi qua email. Một ứng dụng kế toán khác cần nhập một PDF vào Kho Di Động. Trên Android, nhóm dự kiến dùng **Activity nhận deep link**, **ContentProvider/FileProvider** và **share Intent**; trên iOS dùng **Universal Links**, **URL scheme**, **Share Extension** và **document picker**.

Đây cũng là những đường mà dữ liệu và lệnh từ **bên ngoài tiến trình ứng dụng** đi vào. Nếu cấu hình sai, một app bất kỳ có thể:

- Gọi Activity hoặc Service nội bộ vốn không dành cho bên ngoài.
- Đưa URI hoặc extras giả để mở phiếu của **tài khoản khác**, chuyển đến một màn nguy hiểm hoặc kích hoạt hành động không có sự đồng ý.
- Nhận được URI trỏ tới tệp riêng tư, hoặc giữ quyền đọc lâu hơn dự kiến.
- Giả mạo URL scheme không có cơ chế xác minh quyền sở hữu domain.
- Lừa Share Extension nhận một tệp quá lớn, sai định dạng hoặc có nội dung không đáng tin, rồi tiêu thụ quá nhiều bộ nhớ.
- Dùng một đường dẫn đã được lưu trước khi đăng xuất để truy xuất dữ liệu sau khi tài khoản thay đổi.

Bài thuộc chương **Bảo mật ứng dụng** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử, phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời có cơ sở đánh giá giải pháp đa nền tảng. Trọng tâm trực tiếp là **“Kiểm soát component export, URL scheme và cơ chế chia sẻ dữ liệu”**. Không có ghi chú đặc biệt bổ sung. Tên ứng dụng, domain, package, Team ID và ID phiếu ở đây là **dữ liệu giả** để minh họa; không phải một hệ thống đang vận hành.

Sau bài học, bạn có thể:

1. Lập **bản đồ trust boundary** của Activity, Service, BroadcastReceiver, ContentProvider, deep link, iOS URL handler, Share Extension và document provider.
2. Cấu hình **`android:exported`, permission, intent-filter, URI grants, FileProvider, immutable PendingIntent** để giảm bề mặt tấn công Android.
3. Phân biệt **custom URL scheme** với **Android App Links / iOS Universal Links**, biết các điều kiện xác minh domain và giới hạn bảo đảm của chúng.
4. Nhận dữ liệu và URL từ bên ngoài bằng **allowlist cú pháp, xác thực người dùng, phân quyền đối tượng, scope tài khoản, giới hạn kích thước và kiểm tra lại sau bất đồng bộ**.
5. Chia sẻ file qua **`content://` + quyền tạm thời**, hoặc iOS **UIActivityViewController, NSItemProvider, UIDocumentPicker, security-scoped URL, App Groups** khi phù hợp.
6. Thiết kế **regression tests** chống truy cập trái phép, Intent spoofing, link hijacking, confused deputy, path traversal, stale session callback và lộ chứng từ.
7. Kiểm định manifest, Associated Domains/entitlements, cấu hình phát hành và chính sách privacy trước khi phân phối lên store.

**Nguyên tắc trung tâm:** **một URL, Intent hay tệp được ứng dụng khác gửi đến là dữ liệu không đáng tin**. Dù URI đã được hệ điều hành chuyển đúng ứng dụng, việc người dùng **được phép xem hoặc sửa bản ghi nào** vẫn phải do cơ chế xác thực/phân quyền của ứng dụng và backend quyết định.

## 1. Mô hình đe dọa: cửa vào không tự là quyền truy cập

### 1.1. Các chủ thể và tài sản cần bảo vệ

| Chủ thể | Có thể làm gì? | Không được giả định |
|---|---|---|
| **Người dùng đăng nhập A** | Mở phiếu thuộc tài khoản A theo quyền được cấp | Không mặc nhiên có quyền với phiếu của B |
| **Ứng dụng bên thứ ba** | Gửi Intent, mở URL, chia sẻ file trong khả năng OS | Không phải là khách hàng tin cậy chỉ vì được cài trên thiết bị |
| **Trình duyệt/email/chat** | Kích hoạt Universal/App Link hoặc custom scheme | URL không chứng minh người mở là chủ bản ghi |
| **Hệ điều hành** | Phân giải component/link, quản lý grants và sandbox | Không thay backend authorization cho dữ liệu nghiệp vụ |
| **Share Extension / app extension** | Nhận nội dung share theo extension point và entitlements | Không có mọi quyền và trạng thái của host app |
| **Backend** | Xác thực token và kiểm quyền theo đối tượng | Không tin ID/tài khoản gửi từ client nếu thiếu kiểm quyền |

**Tài sản:** token phiên, phiếu nhập/ảnh chứng từ, tệp PDF, dữ liệu cache offline theo tài khoản, pending outbox, thông tin tài khoản, quyền camera/location và lịch sử sự kiện bảo mật. Rò rỉ qua tệp chia sẻ có thể nghiêm trọng như rò qua API.

### 1.2. Các ranh giới tin cậy

```mermaid
flowchart LR
    X["Ứng dụng khác / trình duyệt / file provider"] --> L["URL / Intent / NSItemProvider"]
    L --> ENTRY["Android exported component / iOS URL handler / Share Extension"]
    ENTRY --> VAL["Parse + allowlist + resource limits"]
    VAL --> AUTH["Session + account scope + object authorization"]
    AUTH --> DOMAIN["Domain operation / safe import"]
    DOMAIN --> DB["Local account-scoped storage / outbox"]
    DOMAIN --> API["Backend: recheck authorization"]
    DB --> OUT["Chia sẻ qua scoped temporary grant"]
    OUT --> EXT["Ứng dụng người nhận được người dùng chọn"]
```

Không được bỏ qua `VAL` hay `AUTH` chỉ vì Android App Link/iOS Universal Link đã được xác minh domain: domain association trả lời **liên kết thuộc site nào**, không trả lời **người dùng có quyền xem phiếu này hay không**.

### 1.3. Ba nguyên tắc ít đặc quyền

1. **Chỉ export điều thực sự cần:** màn nội bộ không cần người ngoài gọi trực tiếp; provider quản lý dữ liệu riêng tư không được mở toàn bộ.
2. **Chỉ chấp nhận hành động đã định nghĩa:** URI/path/action/MIME/extras phải được xác thực; không truyền tuỳ ý đến Intent/URL handler khác.
3. **Chỉ chia sẻ dữ liệu tối thiểu và trong thời gian cần:** file tổng hợp đã lọc, URI grant cho app nhận; không copy toàn bộ database hay cấp file-system permission rộng.

### 1.4. Đầu vào, quyền và kết quả là ba lớp riêng

| Lớp | Câu hỏi phải trả lời | Ví dụ sai |
|---|---|---|
| **Cú pháp/định dạng** | URL này đúng scheme/host/path? MIME và size đúng? | Cho phép `https://example.com.evil.test` như `example.com` |
| **Authentication/authorization** | Session đang hợp lệ? A có quyền với phiếu F-019? | Mở phiếu từ link mà không kiểm chủ sở hữu |
| **Operation safety** | Đây là xem hay thay đổi dữ liệu? Có cần xác nhận? Idempotent? | `warehouse://delete/42` xóa phiếu ngay khi URL được mở |

Một parser đúng không thay authorization. Một token hợp lệ không thay kiểm tra **resource scope**. Một quyền đọc tệp không cho phép ứng dụng chạy mọi câu lệnh được mô tả trong tệp đó.

### 1.5. Case xuyên hai tài khoản

```text
T0: User A logged in, receives link to receipt F-019.
T1: App is backgrounded; deep-link callback begins async lookup.
T2: User A logs out; user B logs in.
T3: Async lookup for A/F-019 completes.
T4: UI attempts to show F-019 while B is active.
```

Nếu chỉ kiểm “đã đăng nhập” tại T0, dữ liệu có thể bị lộ tại T4. Cần **session generation/account context** đi kèm operation; trước khi render hoặc lưu cache, kiểm operation vẫn thuộc **session hiện tại**, và backend luôn xác minh tài khoản thực được ủy quyền.

### 1.6. Threat table

| Đe dọa | Đường vào | Hậu quả | Kiểm soát chính |
|---|---|---|---|
| Component invocation | Exported Activity/Service/Receiver | Bypass màn kiểm quyền, DoS | Không export nội bộ, explicit permission, revalidate |
| Deep-link spoofing | Intent/URL gửi bằng app khác | Điều hướng hoặc hành động trái phép | Strict parser + auth + harmless navigation |
| Scheme collision | Custom URL scheme | Ứng dụng khác có thể đăng ký cùng scheme | Domain-verified links cho luồng quan trọng |
| URI grant quá rộng | Share Intent/FileProvider | Đọc tài liệu ngoài mục tiêu | Grant theo URI/tác vụ, TTL/cleanup |
| Confused deputy | App có quyền làm thay lệnh bên ngoài | Truy cập tài liệu của B qua app A | Server/object authorization + scope |
| Path traversal | File name/URL path do người ngoài cung cấp | Đọc/ghi file ngoài thư mục cho phép | Không nối path tùy ý; canonical/scoped APIs |
| Malicious file import | Share extension/picker | Parse crash, zip bomb, OOM, malware | Limit bytes/type/parse sandbox |
| Stale session | Async deep link/import | Cross-account leak | Session epoch, cancel/revalidate |
| Token leak | URL/query/log/share payload | Chiếm quyền phiên | Không đặt secret trong URL, redacted logs |
| Replay | Link kích hoạt side effect | Nhân đôi upload/chấp nhận giao dịch | Confirmation/idempotency/backend checks |

### 1.7. Bảo vệ theo tầng

**Manifest/entitlements** giảm bề mặt mà OS cho bên ngoài gọi. **Validation** loại cú pháp ngoài dự kiến. **Authentication** bảo đảm có phiên hợp lệ. **Authorization** bảo vệ từng đối tượng. **Storage/privacy** quản lý file, key và logs. **Tests/monitoring** xác minh các tầng hoạt động thực tế. Không một tầng đơn lẻ đủ thay tất cả tầng còn lại.

## 2. Android: component export và Intent filter

### 2.1. Bốn component chính

| Component | Có thể được gọi như thế nào? | Quyết định export |
|---|---|---|
| **Activity** | Explicit/implicit Intent, launcher, deep links | Public entry cần `exported=true`; internal screen `false` |
| **Service** | Start/bind trong các điều kiện OS cho phép | Thường `false`, export cần protocol/permission thực sự |
| **BroadcastReceiver** | System/app broadcasts, explicit/implicit, dynamic registration | Chỉ export khi cần nhận từ ngoài |
| **ContentProvider** | Content URI + CRUD/IPC | Ưu tiên không export dữ liệu riêng; cấp URI grant chọn lọc |

Một component `exported=true` **không đồng nghĩa mọi Intent sẽ match intent-filter**: app bên ngoài có thể gửi **explicit Intent** trực tiếp đến component xuất. Vì vậy không xem filter là access-control boundary.

### 2.2. `android:exported` khi target Android 12+

Với ứng dụng target Android 12 (API 31) trở lên, các Activity, Service và BroadcastReceiver khai báo **intent-filter** cần giá trị `android:exported` tường minh theo yêu cầu manifest tương ứng; khai báo thiếu có thể làm install/build thất bại. Để dễ audit, chủ động đặt export flag cho tất cả component liên quan, kể cả provider.

**Không suy `exported=false` có nghĩa OS không thể khởi chạy launcher Activity**: launcher Activity cần public entry `true` khi dùng filter `MAIN/LAUNCHER`. Rủi ro được quản lý bằng **giới hạn chức năng được chạy khi public entry được gọi** và luôn kiểm session.

### 2.3. Manifest ví dụ: một cửa vào công khai, hai màn nội bộ

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="Kho Di Động">

        <!-- Launcher: OS/launcher cần khởi động được. -->
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>

        <!-- Màn nghiệp vụ nội bộ, không cho app khác gọi trực tiếp. -->
        <activity
            android:name=".InternalReceiptEditorActivity"
            android:exported="false" />

        <!-- Cửa vào xem phiếu qua HTTPS App Link. -->
        <activity
            android:name=".ReceiptLinkActivity"
            android:exported="true">
            <intent-filter android:autoVerify="true">
                <action android:name="android.intent.action.VIEW" />
                <category android:name="android.intent.category.DEFAULT" />
                <category android:name="android.intent.category.BROWSABLE" />
                <data
                    android:scheme="https"
                    android:host="links.example.com"
                    android:pathPrefix="/receipts/" />
            </intent-filter>
        </activity>

        <service
            android:name=".InternalSyncService"
            android:exported="false" />
    </application>
</manifest>
```

Đây là **manifest minh họa**, không thể copy nguyên package/domain. Một app có thể dùng single-Activity architecture và xử lý links trong MainActivity; dù kiến trúc nào, **public entry** phải đi qua parser/authorization giống nhau. `android:pathPrefix` chỉ giới hạn ứng viên hệ điều hành chuyển đến; **không thay strict application-level validation**, và một Activity public vẫn có thể nhận explicit Intents không khớp filter.

### 2.4. `exported=false` giải quyết được gì?

Nó ngăn app bên ngoài gọi trực tiếp component theo cơ chế bình thường, giảm API surface. Nó **không** bảo vệ khỏi:

- Vulnerability trong **exported activity** trung gian có thể gọi internal activity.
- File chia sẻ qua ContentProvider grant sai.
- WebView/external link handler nhận tham số nguy hiểm.
- Rooted/compromised device hoặc code chạy **trong cùng process/app UID**.
- Backend API cho phép đọc phiếu không có authorization.

Vì vậy audit phải đi theo **luồng dữ liệu từ entry public đến operation nhạy cảm**, không chỉ tìm bao nhiêu component có `exported=true`.

### 2.5. Intent filter không cấp quyền

Một filter như `ACTION_VIEW` + `BROWSABLE` + `https://links.example.com/receipts/...` nói với hệ thống “ứng dụng có thể xử lý dạng liên kết này”. Nó không bảo đảm:

- URL thật sự được backend phát hành.
- Người mở link đang đăng nhập.
- Người dùng có quyền với ID trong path.
- Thao tác được phép thay đổi dữ liệu.
- Link không bị sửa, replay hoặc đến từ một ứng dụng giả.

Thực hiện validation và authorization **ngay cả khi Android App Links verification thành công**.

## 3. Android deep link: parser và authorization

### 3.1. Một URL hợp lệ phải có cấu trúc xác định

Trong ứng dụng mẫu, chỉ chấp nhận một định dạng đọc dữ liệu:

```text
https://links.example.com/receipts/550e8400-e29b-41d4-a716-446655440000

Scheme: HTTPS
Host: links.example.com (exact)
Path: /receipts/{UUID}
Query/fragment: none in this exercise
Action: navigate to receipt details (read only)
```

Không chấp nhận:

```text
http://links.example.com/receipts/...
https://links.example.com.evil.invalid/receipts/...
https://evil.invalid/?next=https://links.example.com/receipts/...
https://links.example.com/delete/...
https://links.example.com/receipts/../../private
https://links.example.com/receipts/id?token=abc
```

Trong sản phẩm thật, có thể cần query parameters dùng cho **nonsecret navigation state**; nếu có, định nghĩa **allowlist keys + validation semantics** và không bao giờ để access/refresh token trong URL. Ví dụ bài học cố ý từ chối mọi query/fragment để policy dễ kiểm chứng.

### 3.2. Kotlin parser độc lập với Activity

```kotlin
import android.net.Uri
import java.util.Locale
import java.util.UUID

sealed interface ExternalRoute {
    data class ReceiptDetails(val receiptId: UUID) : ExternalRoute
    data object Unsupported : ExternalRoute
}

private val CANONICAL_UUID = Regex(
    "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-" +
    "[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)

fun parseReceiptLink(uri: Uri?): ExternalRoute {
    if (uri == null) return ExternalRoute.Unsupported
    if (!uri.scheme.equals("https", ignoreCase = true))
        return ExternalRoute.Unsupported

    val host = uri.host?.lowercase(Locale.ROOT)
    if (host != "links.example.com")
        return ExternalRoute.Unsupported

    if (uri.port != -1 || uri.userInfo != null)
        return ExternalRoute.Unsupported
    if (uri.encodedQuery != null || uri.encodedFragment != null)
        return ExternalRoute.Unsupported

    val parts = uri.pathSegments
    if (parts.size != 2 || parts[0] != "receipts")
        return ExternalRoute.Unsupported

    val rawId = parts[1]
    if (!CANONICAL_UUID.matches(rawId))
        return ExternalRoute.Unsupported

    return ExternalRoute.ReceiptDetails(UUID.fromString(rawId))
}
```

Ví dụ tập trung **URL parsing**, không xử lý mọi trường hợp URI canonicalization, percent-encoding, Unicode/IDN hoặc path normalization của một hệ thống routing phức tạp. Khi tăng độ phức tạp, cần test **double encoding, encoded separators, dot segments, uppercase host, invalid ports, overlong URLs**; chính sách phải nhất quán với backend. Nếu muốn strict hơn về encoded path, hãy kiểm dạng encoded/canonical trước khi đọc `pathSegments` đã decode.

Đặc biệt, `uri.host == "links.example.com"` khác kiểm `uri.toString().contains("links.example.com")`. Kiểm substring của URL **cực kỳ nguy hiểm** vì host giả dạng có thể chứa chuỗi domain tin cậy.

### 3.3. Activity nhận dữ liệu, không tự ra quyết định quyền

```kotlin
import android.content.Intent
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity

class ReceiptLinkActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        handleExternalIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleExternalIntent(intent)
    }

    private fun handleExternalIntent(incoming: Intent?) {
        if (incoming?.action != Intent.ACTION_VIEW) {
            finish()
            return
        }
        val route = parseReceiptLink(incoming.data)
        when (route) {
            is ExternalRoute.ReceiptDetails -> {
                // Chuyển route đến một coordinator thực hiện:
                // 1. kiểm authenticated session/account scope;
                // 2. lấy phiếu theo session đang hoạt động;
                // 3. kiểm lại sau mọi điểm suspend;
                // 4. chỉ render nếu backend/DB authorization pass.
            }
            ExternalRoute.Unsupported -> finish()
        }
    }
}
```

Đây là **skeleton**, không phải bản triển khai auth hoàn chỉnh. Nếu ứng dụng dùng Compose Navigation/single Activity, logic kiểm đầu vào nằm ở entry coordinator thay vì mỗi screen; nếu cấu hình `launchMode` để reuse Activity, nhớ kiểm `onNewIntent`/routing khi có Intent mới. **Đừng dùng một Intent cũ để mở dữ liệu khi user đã đổi tài khoản**.

### 3.4. Route chỉ được phép yêu cầu hiển thị

Một URL `/receipts/{id}` nên diễn giải là **yêu cầu xem chi tiết phiếu**, không tự:

- Duyệt phiếu, xóa phiếu, chuyển tiền hoặc cấp quyền camera.
- Đính kèm tài liệu vào tài khoản hiện tại.
- Chấp nhận lời mời nhạy cảm mà không có confirmation/challenge.
- Lấy dữ liệu server bằng account ID nằm trong URL mà không kiểm access token/claims.

Thao tác thay đổi trạng thái cần **authenticated, authorized action**, xác nhận của người dùng khi thích hợp, CSRF/replay/idempotency design và backend enforcement. **Không dùng deep link GET-like navigation làm hidden write command.**

### 3.5. Session-gated navigation: mô hình state machine

```mermaid
stateDiagram-v2
    [*] --> ExternalLinkReceived
    ExternalLinkReceived --> Rejected: Invalid URL
    ExternalLinkReceived --> NeedsLogin: Valid route, no session
    ExternalLinkReceived --> Loading: Valid route, active session
    NeedsLogin --> Loading: Login completed, revalidate route
    Loading --> Rejected: Unauthorized/not found/stale generation
    Loading --> Details: Object authorized under current session
    Details --> [*]
    Rejected --> [*]
```

Nếu phải **lưu pending link trong quá trình login**, lưu thông tin navigation **không nhạy cảm**, giới hạn TTL/kích thước, không lưu bearer token hoặc private data. Sau login, **parse và kiểm quyền lại** theo identity vừa đăng nhập; không tự kế thừa quyền của người gửi link.

### 3.6. Kotlin: chống dữ liệu cũ sau đổi tài khoản

```kotlin
data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

interface AccountSession {
    fun current(): SessionSnapshot?
}

interface ReceiptAccess {
    suspend fun getAuthorizedReceipt(
        accountId: String,
        receiptId: UUID
    ): ReceiptSummary?
}

data class ReceiptSummary(
    val id: UUID,
    val accountId: String,
    val displayTitle: String
)

suspend fun resolveAuthorizedExternalRoute(
    route: ExternalRoute.ReceiptDetails,
    session: AccountSession,
    access: ReceiptAccess
): ReceiptSummary? {
    val initial = session.current() ?: return null
    val receipt = access.getAuthorizedReceipt(
        initial.accountId,
        route.receiptId
    ) ?: return null

    val now = session.current()
    if (now != initial || receipt.accountId != initial.accountId)
        return null
    return receipt
}
```

Đây là **defense in depth tại client**; backend phải xác thực token và kiểm quyền phiếu theo từng request. Trong hệ thống thật, `accountId` client truyền chỉ là scope cục bộ, **không phải nguồn xác thực của backend**. Nếu UI có thêm một điểm `await` sau khi resolve rồi mới render, cần kiểm lại session generation tại **điểm sử dụng** hoặc giữ một actor/coordinator bảo đảm ownership.

### 3.7. Liên kết hợp lệ nhưng phiên đã hết hạn

Khi phiên hết hạn, UX nên:

1. Giữ route không nhạy cảm trong pending state nếu policy cho phép.
2. Đưa người dùng qua login hợp lệ; không đưa token trong query.
3. Kiểm lại account/tenant và resource authorization sau login.
4. Nếu tài khoản mới không có quyền, hiển thị “Không tìm thấy hoặc không được phép”, không làm lộ nội dung/tên phiếu.
5. Xóa pending route nếu user hủy login, switch account hoặc quá TTL.

Không cố mở màn detail với cached data của account A chỉ vì dữ liệu từng hiện trên thiết bị.

## 4. Android App Links và custom URI scheme

### 4.1. Custom scheme dễ dùng nhưng có giới hạn tin cậy

Ví dụ:

```text
warehouse-demo://receipts/550e8400-e29b-41d4-a716-446655440000
```

Một app khác **có thể đăng ký cùng custom scheme**; resolution/chooser behavior phụ thuộc OS/defaults/user choice. Custom scheme không chứng minh quyền sở hữu domain và **không nên dùng làm nơi nhận một bearer token**, secret hay nội dung yêu cầu riêng tư.

Custom scheme phù hợp hơn cho điều hướng hoặc callback có cơ chế xác thực khác, nhưng phải cân nhắc **interception/hijacking**, nhất là trong luồng OAuth. Với native OAuth, ưu tiên **system browser**, PKCE, state/nonce và redirect URI đã đăng ký/được phép; dùng **claimed HTTPS redirects** khi nhà cung cấp/OS hỗ trợ và thiết kế bảo đảm, thay vì tin scheme là bí mật.

### 4.2. Verified Android App Links

**Android App Links** liên kết một HTTPS domain với Android app khi quá trình xác minh domain phù hợp. Các thành phần điển hình:

1. Android Manifest có `ACTION_VIEW`, `BROWSABLE`, HTTPS host và `android:autoVerify="true"`.
2. Site phục vụ **Digital Asset Links** tại đường dẫn chuẩn HTTPS:

   `https://links.example.com/.well-known/assetlinks.json`
3. JSON mô tả package và **SHA-256 signing certificate fingerprint**.
4. Người dùng/OS/browser và app defaults vẫn có thể ảnh hưởng link routing; cần kiểm behavior trên thiết bị/OS target.

Ví dụ JSON minh họa cho web server domain giả:

```json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.warehouse",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99"
      ]
    }
  }
]
```

Fingerprint ở đây là **giá trị giả**, không phải chứng chỉ thật. Trong sản phẩm cần dùng fingerprint của **chứng chỉ ký bản app mà người dùng cài**; với Play App Signing, cần phân biệt upload key và app signing key. Mỗi build flavor/package/signing identity có thể có cấu hình riêng. Site phải phục vụ nội dung HTTPS có cấu hình hợp lệ để OS xác minh; **không chỉ thêm `autoVerify` là đủ**.

### 4.3. Link routing và authorization là hai lớp

```text
Verified App Link:
    Does the OS recognize the app as associated with this domain?

Application authorization:
    Does the current authenticated subject have permission
    to access this exact receipt ID at this moment?

These are separate YES/NO decisions.
```

Ví dụ một URL link được phát hành bởi server cho phiếu của tài khoản A nhưng được forward cho B. OS vẫn có thể mở ứng dụng chính xác, còn backend phải trả **403/404-style authorized response** tùy policy. Không phát hành hoặc log URL có token dài hạn vì một link có thể bị forward/screenshot/history capture.

### 4.4. Không dùng wildcard host quá rộng

Đường dẫn `https://links.example.com` nên được định nghĩa rõ: scheme HTTPS, host exact, path allowlist. Không đặt filter hoặc parser cho **mọi host** chỉ để dễ xử lý, vì có thể làm app nhận URL không tin cậy và gây phishing/misrouting. Nếu có nhiều subdomain, mỗi host cần **ownership, assetlinks, routing và quyền truy cập** được review riêng.

### 4.5. Test xác minh App Links theo phiên bản

Khi thực thi trên thiết bị Android đã cài app build đúng:

```bash
# Ví dụ Android Debug Bridge - kiểm trạng thái domain verification
# trên phiên bản OS có hỗ trợ command tương ứng:
adb shell pm get-app-links com.example.warehouse

# Gửi link trên thiết bị test. App vẫn phải tự validate/authorize.
adb shell am start -a android.intent.action.VIEW \
  -d "https://links.example.com/receipts/550e8400-e29b-41d4-a716-446655440000"
```

Đây là **cú pháp minh họa**, không phải lệnh được thực thi trong bài. Các lệnh `pm get-app-links`/verification và output có thể khác Android version. Kiểm thêm behavior trong browser/email app, trạng thái default links/user overrides và kết quả với domain chưa verified. **Một cú pháp ADB launch thành công không chứng minh authentication/authorization pass.**

## 5. Android Service, BroadcastReceiver và PendingIntent

### 5.1. Export Service là mở một API IPC

Một `Service` không có giao diện vẫn có thể là cửa vào quyền lực: app khác có thể gửi lệnh bắt đầu hoặc bind khi export được cho phép. Ví dụ nguy hiểm là public Service nhận extra `"delete-all-offline-drafts"` hoặc `"upload-as-current-user"` mà không kiểm danh tính và quyền gọi.

Thiết kế mặc định:

```xml
<service
    android:name=".InternalReceiptSyncService"
    android:exported="false" />
```

Nếu cần IPC giữa **các ứng dụng cùng signer** do tổ chức kiểm soát, cân nhắc permission loại **signature**:

```xml
<permission
    android:name="com.example.warehouse.permission.PRIVATE_IPC"
    android:protectionLevel="signature" />

<application>
    <service
        android:name=".PartnerSyncService"
        android:exported="true"
        android:permission="com.example.warehouse.permission.PRIVATE_IPC" />
</application>
```

Đây là **mẫu minh họa**; còn phải kiểm protocol, caller identity/UID khi thích hợp, dữ liệu và operations. Signature permission **không phù hợp cho ứng dụng bên thứ ba không cùng chữ ký**; khi cần tích hợp rộng hơn, thiết kế authenticated API và user-consented scopes riêng.

### 5.2. BroadcastReceiver: ai được quyền gửi?

Receiver xử lý thông báo nội bộ về sync hoàn tất **không cần** ứng dụng ngoài gọi:

```xml
<receiver
    android:name=".SyncFinishedReceiver"
    android:exported="false" />
```

Không gửi token/PII qua broadcasts; với giao tiếp trong cùng app, ưu tiên state flow/repository observation khi không có nhu cầu IPC. Khi đăng ký receiver **động**, API Android/AndroidX hiện đại cung cấp các flags như `RECEIVER_EXPORTED`/`RECEIVER_NOT_EXPORTED`:

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.IntentFilter
import androidx.core.content.ContextCompat

fun registerInternalReceiver(
    context: Context,
    receiver: BroadcastReceiver
) {
    ContextCompat.registerReceiver(
        context,
        receiver,
        IntentFilter("com.example.warehouse.SYNC_FINISHED"),
        ContextCompat.RECEIVER_NOT_EXPORTED
    )
}
```

Phải unregister đúng lifecycle. Một số system/privileged broadcasts có yêu cầu export khác; **đừng dùng NOT_EXPORTED cho mọi loại broadcast mà không kiểm tài liệu**. Nếu receiver công khai, bảo vệ bằng permission, validate input và không tin vào tên action do app khác tự gửi.

### 5.3. Không tin extra `callerPackage`

```text
Intent extra:
    callerPackage = "com.example.trusted"
```

Đây chỉ là **chuỗi do sender tự điền**, không chứng minh nguồn. Với Binder IPC, Activity result hoặc broadcast, các API cung cấp danh tính người gọi có **semantics khác nhau**; cần sử dụng OS-provided caller identity/permission checks đúng loại component, không dùng một extra làm chứng cứ.

### 5.4. Immutable PendingIntent là mặc định

`PendingIntent` là một **capability** cho phép bên nhận kích hoạt hành động theo danh tính/quyền của app tạo. Một PendingIntent không cần recipient điền dữ liệu nên ưu tiên `FLAG_IMMUTABLE`, nhất là với Android 12+ có yêu cầu thể hiện mutability trong nhiều trường hợp.

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

fun receiptNotificationIntent(
    context: Context,
    receiptId: String
): PendingIntent {
    val deepLink = Uri.Builder()
        .scheme("https")
        .authority("links.example.com")
        .appendPath("receipts")
        .appendPath(receiptId)
        .build()

    val explicit = Intent(context, ReceiptLinkActivity::class.java).apply {
        action = Intent.ACTION_VIEW
        data = deepLink
        flags = Intent.FLAG_ACTIVITY_CLEAR_TOP or
            Intent.FLAG_ACTIVITY_SINGLE_TOP
    }

    return PendingIntent.getActivity(
        context,
        receiptId.hashCode(),
        explicit,
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )
}
```

Code giả định ID đầu vào do app kiểm soát; với production, chọn requestCode ổn định nhưng tránh collision theo account/operation, không đưa secrets vào extras. Khi người dùng bấm notification sau logout, entry Activity vẫn phải **kiểm lại session và resource authorization**.

### 5.5. Khi cần mutable PendingIntent

Một số cơ chế hệ thống như inline reply cần recipient điền dữ liệu. Chỉ dùng `FLAG_MUTABLE` khi API thực sự yêu cầu:

- Intent target/action rõ ràng; tránh **implicit mutable PendingIntent** cho operation nhạy cảm.
- Parse/validate mọi fill-in data, giới hạn kích thước và hành động.
- Không cho recipient đổi đích sang internal privileged component.
- Không coi việc user bấm notification là quyền mở bản ghi của tài khoản đã logout.
- Kiểm chi tiết target SDK/Android version khi cập nhật.

### 5.6. Intent redirection là nguy cơ confused deputy

Mẫu **không được sử dụng**:

```kotlin
// Sai: nested Intent có thể do app ngoài cung cấp.
val nestedIntent = intent.getParcelableExtra<Intent>("next")
startActivity(nestedIntent)
```

Một public Activity chuyển tiếp Intent untrusted có thể bị lợi dụng để mở non-exported component hoặc chuyển tiếp quyền URI. Không forward nguyên nested Intent; **map dữ liệu đã validate thành route và action nội bộ tường minh**, qua authorization.

### 5.7. Giới hạn extras và IPC payload

Intent extras có thể chứa Parcelables, mảng rất lớn hoặc đối tượng khó parse; Binder có giới hạn transaction nhưng ứng dụng vẫn cần **input size limits và exception handling**. Với ảnh/PDF, dùng URI và stream thay vì nhét bytes vào Intent. Không tin MIME/extras khi chưa kiểm nội dung.

## 6. Android ContentProvider và FileProvider: chia sẻ có giới hạn

### 6.1. ContentProvider là một bề mặt dữ liệu

`ContentProvider` cho các ứng dụng khác truy cập dữ liệu qua content URI nếu được xuất/cấp phép. Một provider có query/update/delete rộng có thể trở thành API đọc/sửa dữ liệu riêng tư. Với provider nội bộ:

```xml
<provider
    android:name=".PrivateReceiptProvider"
    android:authorities="com.example.warehouse.private"
    android:exported="false" />
```

Phải kiểm **default export semantics theo target API** nếu bảo trì ứng dụng cũ; cách an toàn là khai báo tường minh. Ngay cả với provider không export, kiểm permission grants và code path truy cập nội bộ; mọi query vẫn cần account scoping.

### 6.2. FileProvider cho phép xuất đúng file

Ví dụ manifest khi ứng dụng dùng AndroidX FileProvider:

```xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.warehouse.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_provider_paths" />
</provider>
```

Ví dụ nội dung resource app **`res/xml/file_provider_paths.xml`**:

```xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path name="shared_reports" path="outbound/" />
</paths>
```

Ví dụ chỉ map **`filesDir/outbound/`** thành URI; nhóm phải chủ động tạo folder và file export. Tránh `<root-path path="/" />`, hay cho phép một path chứa cả database, KeyStore data, token hoặc ảnh nhạy cảm. Path mapping là **allowlist file**, không phải thao tác grant quyền cho mọi app ngoài.

### 6.3. Luồng xuất file an toàn

1. **Authorize người dùng và bản ghi** trước khi tạo file.
2. Lọc các trường người dùng thực sự định gửi, tạo bản **export snapshot riêng**.
3. Ghi vào outbound folder allowlisted, tên không chứa PII; bảo vệ file theo chính sách on-device.
4. Dùng FileProvider tạo URI dạng `content://`, không lộ `file://` path tuyệt đối.
5. Mở Android Sharesheet/chooser, cấp **read grant tạm thời cho selected receiver**.
6. Dọn file export theo lifecycle/retention policy, quản lý grant nếu có cấp thủ công.

Không chia sẻ raw database, encrypted key material, refresh token, outbox toàn tài khoản hay cache ảnh chưa được user duyệt. **File đã gửi có thể bị recipient sao chép**, nên xóa file gốc không thu hồi được bản sao đã nhận.

### 6.4. Kotlin: tạo Intent chia sẻ PDF có URI grant

```kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun buildPdfShareChooser(
    context: Context,
    authorizedPdf: File
): Intent {
    // Preconditions do caller bảo đảm:
    // - file là snapshot đúng quyền của account hiện tại;
    // - file nằm trong filesDir/outbound/;
    // - user đã xác nhận chia sẻ.
    val uri = FileProvider.getUriForFile(
        context,
        "com.example.warehouse.fileprovider",
        authorizedPdf
    )

    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            context.contentResolver,
            "Warehouse report",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    return Intent.createChooser(send, "Chia sẻ báo cáo").apply {
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
}
```

Hàm trên **chỉ tạo chooser Intent**, không thực hiện authentication, grant cleanup hay `startActivity`. Android `ClipData` và `FLAG_GRANT_READ_URI_PERMISSION` cho cơ chế chia sẻ quyền đọc URI; kiểm hành vi trên OS/target apps. Nếu file chỉ cần đọc, **không cấp write grant**. Dùng chính xác authority/resource của app đã build.

### 6.5. Vòng đời URI grant và cleanup

URI grant có lifetime theo **cơ chế Android task/operation, recipient và loại grant**, không phải một TTL cố định mà mọi app đều nhận như nhau. Các kiểm soát bổ sung:

- Cấp quyền cho URI cụ thể và tác vụ người dùng, không cấp cho mọi file trong provider.
- Nếu dùng manual `grantUriPermission`, cân nhắc `revokeUriPermission` theo version/use case.
- Xóa file ở outbound khi không còn cần, với chính sách **không phá thao tác share đang dùng**.
- Không đặt raw user ID, secret hoặc full document name nhạy cảm vào tên tệp/URI.
- Hiểu recipient có thể đã giữ **bản sao riêng**; không quảng cáo “thu hồi file sau khi gửi”.

### 6.6. Content URI grant không cấp quyền backend

Khi người dùng chọn app kế toán X nhận PDF từ Kho Di Động, X được phép đọc **snapshot cụ thể** theo OS grant; nó không được quyền gọi backend lấy mọi phiếu của tài khoản. Nếu muốn tích hợp API dữ liệu rộng hơn, thiết kế **OAuth/scoped delegation/tenant authorization** riêng, không suy quyền từ possession of `content://`.

### 6.7. Đừng dùng file name của app ngoài làm đường dẫn local

Mẫu nguy hiểm:

```kotlin
// SAI: không dùng raw filename từ untrusted Intent để truy file riêng.
val requested = File(
    context.filesDir,
    intent.getStringExtra("fileName") ?: ""
)
```

Tên có thể chứa `../`, path separators, percent encoding hoặc Unicode variants. Dùng **internal authorized object ID → file mapping**, allowlisted parent/canonical path và tên file do ứng dụng tạo. MIME header `application/pdf` không chứng minh nội dung thật sự là PDF.

## 7. Android nhận file chia sẻ: ACTION_SEND và URI từ bên ngoài

### 7.1. Receiving Activity có thể export nhưng không tin sender

Nếu sản phẩm muốn nhận file PDF do người dùng chọn trong app khác, có thể khai báo:

```xml
<activity
    android:name=".ImportReceiptActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.SEND" />
        <category android:name="android.intent.category.DEFAULT" />
        <data android:mimeType="application/pdf" />
    </intent-filter>
</activity>
```

Một app có thể gửi **explicit Intent** bỏ qua filter, hoặc khai MIME giả. Vì vậy Activity phải kiểm `action`, `type`, URI scheme, size và nội dung **trong code**; parser cần xử lý IO lỗi, provider bị đóng, stream trả dữ liệu bất thường và trường hợp người dùng không đăng nhập.

### 7.2. Các URI thường gặp

| Scheme | Cách xử lý |
|---|---|
| `content://` | Ưu tiên dùng `ContentResolver.openInputStream`; quyền đọc do grant/document provider |
| `file://` | Không tùy tiện đọc arbitrary file path do app ngoài cung cấp; reject hoặc thiết kế migration an toàn |
| `https://` | Là URL mạng, không phải `ContentResolver` file; nếu app hỗ trợ tải, có allowlist/network policy riêng |
| `javascript:`/custom | Không bao giờ dùng như local file import |

Không cho app ngoài truyền một URI rồi giao ngay cho WebView/video/SQL parser mà chưa kiểm kiểu và kích thước. Khi xử lý nội dung khách hàng, cân nhắc malware/content scanning theo server/app security policy.

### 7.3. Kotlin: đọc tối đa 10 MiB theo stream

```kotlin
import android.content.Context
import android.net.Uri
import java.io.ByteArrayOutputStream
import java.io.IOException

private const val MAX_IMPORT_BYTES = 10L * 1024L * 1024L

@Throws(IOException::class)
fun readSmallPdfWithLimit(
    context: Context,
    uri: Uri
): ByteArray {
    require(uri.scheme == "content") { "Unsupported URI scheme" }
    val input = context.contentResolver.openInputStream(uri)
        ?: throw IOException("Content provider returned no stream")

    return input.use { stream ->
        val out = ByteArrayOutputStream()
        val buffer = ByteArray(8192)
        var total = 0L
        while (true) {
            val count = stream.read(buffer)
            if (count < 0) break
            total += count
            if (total > MAX_IMPORT_BYTES)
                throw IOException("File exceeds import limit")
            out.write(buffer, 0, count)
        }
        val bytes = out.toByteArray()
        val header = "%PDF-".toByteArray(Charsets.US_ASCII)
        if (bytes.size < header.size ||
            !bytes.copyOfRange(0, header.size).contentEquals(header)
        ) throw IOException("Not recognized as a PDF")
        bytes
    }
}
```

**Hàm này là mẫu giới hạn đọc cho file nhỏ, không phải PDF security scanner.** Nó cấp phát tối đa khoảng 10 MiB cộng overhead, nên chỉ chạy trên **IO dispatcher/background task** và có cancellation/timeout/cleanup thích hợp. Với file lớn, **stream vào file tạm có quota**, không luôn đọc cả file vào RAM. Header `%PDF-` chỉ là kiểm tra sơ bộ; PDF vẫn có thể bị hỏng, chứa nội dung nguy hiểm hoặc khai báo sai. Không parse bằng thư viện native thiếu cập nhật; cần test crash/zip-bomb/DoS và file permissions.

### 7.4. Nhận URI và quản lý phiên

Khi app nhận ACTION_SEND:

1. Xác nhận action/type/URI presence, kiểm `content://` và grant.
2. Nếu chưa login, chỉ giữ **metadata/route an toàn**, không tự import vào một “account mặc định”.
3. Khi đã login, hiển thị preview (sau khi parse/scan có giới hạn) và hỏi **nhập vào tài khoản/kho nào**.
4. Khi lưu, kiểm session generation/account một lần nữa.
5. Ghi file + metadata/outbox **atomic** theo chính sách offline-first.
6. Nếu người dùng hủy hoặc lỗi, xóa tệp tạm và không tạo orphan records.

URI từ ACTION_SEND thường có **quyền cấp tạm thời** và không tự đủ điều kiện gọi `takePersistableUriPermission`. **Persistable grant** thuộc flow như ACTION_OPEN_DOCUMENT với flags phù hợp; nếu cần dùng lâu dài, hãy **copy bytes an toàn vào private sandbox** trong khi quyền còn hiệu lực, rồi quản lý lifecycle riêng.

### 7.5. ACTION_SEND_MULTIPLE và nhiều file

Nếu app hỗ trợ nhiều file, bắt buộc giới hạn **số lượng, tổng bytes, mỗi file, dạng MIME và thời gian xử lý**. Không chỉ đặt mỗi file ≤10 MiB rồi chấp nhận 5.000 file; một đợt chia sẻ có thể gây DoS. UI nên báo import partial/fail rõ ràng và tránh tạo một số phiếu thành công không thể reconcile khi tài khoản thay đổi.

## 8. iOS: URL schemes và Universal Links

### 8.1. iOS có những cửa vào liên kết nào?

| Cơ chế | Khái niệm | Bảo đảm/giới hạn |
|---|---|---|
| **Custom URL scheme** | Một app đăng ký `warehouse-demo://...` qua Info.plist | Có thể trùng scheme với app khác; không xác minh ownership domain |
| **Universal Links** | HTTPS domain được associate với app qua entitlement + AASA | Domain association hỗ trợ link routing đáng tin cậy hơn; không cấp quyền xem bản ghi |
| **App/Scene delegate URL callback** | UIKit lifecycle nhận URL mở app | Đầu vào vẫn untrusted, kiểm login/route |
| **SwiftUI `onOpenURL`** | Closure nhận URLs trong app cấu hình phù hợp | Phải kiểm exact scheme/host/path và session |
| **Document picker / Share Extension** | Nhận file/content, không phải URL navigation thuần | Quyền file/metadata theo provider/extension, cần validate |

**Đừng lẫn một URL `https` được mở trong Safari với Universal Link thực sự chuyển vào ứng dụng**: behavior phụ thuộc association status, thao tác người dùng, browser/source app và các lựa chọn OS. Test trên thiết bị và các trạng thái app chưa/đã cài, đăng nhập/đăng xuất.

### 8.2. Đăng ký custom URL scheme trong Info.plist

Ví dụ trong app target **Info.plist**:

```xml
<key>CFBundleURLTypes</key>
<array>
    <dict>
        <key>CFBundleURLName</key>
        <string>com.example.warehouse.links</string>
        <key>CFBundleURLSchemes</key>
        <array>
            <string>warehouse-demo</string>
        </array>
    </dict>
</array>
```

Scheme này chỉ là **registration**. Không có cơ chế cryptographic proof rằng chỉ Kho Di Động mới được đăng ký `warehouse-demo`. Không đưa access token, session secret hoặc dữ liệu phiếu vào URL như cách chuyển dữ liệu an toàn.

### 8.3. Universal Links: Associated Domains entitlement

Để iOS associate ứng dụng với HTTPS domain, app cần **Associated Domains entitlement** phù hợp, ví dụ:

```text
com.apple.developer.associated-domains:
    applinks:links.example.com
```

Domain `links.example.com` cần cung cấp **apple-app-site-association (AASA)** ở vị trí HTTPS mà Apple hỗ trợ, thường:

```text
https://links.example.com/.well-known/apple-app-site-association
```

Ví dụ AASA với một đường dẫn phiếu:

```json
{
  "applinks": {
    "details": [
      {
        "appID": "TEAMID1234.com.example.warehouse",
        "paths": ["/receipts/*"]
      }
    ]
  }
}
```

**TEAMID1234 là placeholder**, còn AASA schema có nhiều cách khai báo tùy OS/feature (ví dụ `components` trong các cấu hình hiện đại). Phải kiểm **Team ID, Bundle ID, HTTPS certificate, content type, redirects/caching behavior, server response và OS association status** với tài liệu phiên bản đang dùng. Một AASA có cú pháp hợp lệ nhưng sai Team ID/Bundle ID vẫn không giúp app sở hữu links.

### 8.4. So Android App Links với iOS Universal Links

| Thuộc tính | Android App Links | iOS Universal Links |
|---|---|---|
| Cơ chế association | Digital Asset Links `assetlinks.json` | `apple-app-site-association` |
| Danh tính ứng dụng | Android package + signing cert SHA-256 | Apple Team ID + bundle identifier |
| Khai báo phía app | Intent filter HTTPS + verification | Associated Domains entitlement |
| Quyết định routing | OS/user defaults/browser behavior | OS/user choice/source app behavior |
| Có tự auth user? | **Không** | **Không** |
| Được dùng làm bí mật? | **Không** | **Không** |
| Cần test phiên bản device/OS? | **Có** | **Có** |

Một ứng dụng đa nền tảng có thể dùng **cùng HTTPS canonical link** và một **business route contract**, nhưng vẫn phải cấu hình association riêng, test native dispatch riêng và không giả hai OS có behavior identically.

### 8.5. Swift: parser rõ ràng cho HTTPS và custom scheme

Một parser chỉ nhận **xem chi tiết phiếu** từ:

```text
https://links.example.com/receipts/<UUID>
warehouse-demo://receipts/<UUID>
```

Code Swift dùng `URLComponents` và chỉ trả về domain route:

```swift
import Foundation

enum IncomingRoute: Equatable {
    case receiptDetails(UUID)
}

struct ExternalURLParser {
    func parse(_ url: URL) -> IncomingRoute? {
        guard let parts = URLComponents(
            url: url,
            resolvingAgainstBaseURL: false
        ) else { return nil }

        guard parts.user == nil,
              parts.password == nil,
              parts.port == nil,
              parts.query == nil,
              parts.fragment == nil else {
            return nil
        }

        let scheme = parts.scheme?.lowercased()
        let host = parts.host?.lowercased()
        let isVerifiedHttpsCandidate =
            scheme == "https" && host == "links.example.com"
        let isCustomSchemeCandidate =
            scheme == "warehouse-demo" && host == "receipts"

        guard isVerifiedHttpsCandidate || isCustomSchemeCandidate
        else { return nil }

        let segments = parts.path
            .split(separator: "/", omittingEmptySubsequences: true)
            .map(String.init)

        let idText: String
        if isVerifiedHttpsCandidate {
            guard segments.count == 2,
                  segments[0] == "receipts" else { return nil }
            idText = segments[1]
        } else {
            guard segments.count == 1 else { return nil }
            idText = segments[0]
        }

        guard let id = UUID(uuidString: idText) else { return nil }
        return .receiptDetails(id)
    }
}
```

Đây là **minimal routing parser**. Production cần thêm strict percent-encoding/canonical path validation, encoded slash/dot-segment/overlong URL checks, scheme case handling và tests cho Unicode/IDN theo contract server. `URLComponents` không thay kiểm quyền. Từ `URLComponents.path` có thể có decoding/normalization; nếu URL input có thể chứa encoded separators, nên validate **percentEncodedPath theo grammar chặt** hoặc dùng parser được kiểm chứng trước khi trích ID.

### 8.6. SwiftUI entry qua `onOpenURL`

```swift
import SwiftUI

struct WarehouseRootView: View {
    let routeHandler: (IncomingRoute) -> Void
    private let parser = ExternalURLParser()

    var body: some View {
        Text("Kho Di Động")
            .onOpenURL { url in
                guard let route = parser.parse(url) else { return }
                routeHandler(route)
                // routeHandler phải kiểm session/account/authorization
                // trước khi hiển thị bất kỳ dữ liệu riêng tư nào.
            }
    }
}
```

`onOpenURL` là hook navigation ở mức SwiftUI khi app/scene được cấu hình phù hợp, không được dùng như chứng minh universal link đã verified. Với UIKit scene lifecycle, có thể nhận URLs qua **`scene(_:openURLContexts:)`**, `application(_:open:options:)` hoặc continuation từ `NSUserActivity` cho Universal Links tùy cấu trúc/phiên bản app. **Không mặc định cả AppDelegate và SceneDelegate đều luôn được gọi trong mọi cấu hình**.

### 8.7. Cơ chế auth cho URL iOS

Luồng nên:

1. Parse thành *nonsecret route request*, không chạy side effect.
2. Nếu không có session, yêu cầu login và lưu pending route có TTL ngắn khi cần.
3. Khi đã login, fetch qua repository **account-scoped** và backend authorized endpoint.
4. Sau mỗi điểm `await`, kiểm **session generation và account identity** trước khi render.
5. Nếu 403/404/expired, hiển thị UX không rò bản ghi.
6. Nếu link vốn liên quan giao dịch, dùng riêng flow có confirmation/state/nonce/idempotency.

Một Universal Link được forward từ A cho B vẫn có thể mở đúng app, nhưng B **không được xem** phiếu riêng tư của A nếu chưa được backend ủy quyền.

### 8.8. Swift: session generation sau `await`

```swift
import Foundation

struct AuthorizedReceipt: Sendable {
    let id: UUID
    let accountID: String
    let title: String
}

struct AuthSession: Equatable, Sendable {
    let accountID: String
    let generation: Int
}

@MainActor
final class ExternalNavigationCoordinator {
    var session: AuthSession?

    func loadReceipt(
        _ id: UUID,
        fetch: @Sendable (String, UUID) async throws -> AuthorizedReceipt?
    ) async -> AuthorizedReceipt? {
        guard let initial = session else { return nil }
        do {
            guard let receipt = try await fetch(initial.accountID, id)
            else { return nil }
            guard session == initial,
                  receipt.accountID == initial.accountID else {
                return nil
            }
            return receipt
        } catch {
            return nil  // Production: report sanitized error category.
        }
    }
}
```

Đây là **client-side safeguard**; backend phải xác thực token thực và authorize resource. Caller có thể `await` lần nữa sau khi `loadReceipt` trả về, nên giữ gate tại **điểm render/use**. Không log id tài khoản/chứng từ thật vào crash report hoặc URL analytics. Việc `catch` và trả nil trong ví dụ giúp đơn giản hóa interface; production nên phân biệt cancellation, network fail, denied và not found theo UX/security policy.

### 8.9. `canOpenURL` và `LSApplicationQueriesSchemes`

Một app iOS có thể gọi `UIApplication.canOpenURL` để hỏi **thiết bị có ứng dụng xử lý một scheme không**, với các yêu cầu khai báo `LSApplicationQueriesSchemes`/giới hạn riêng tư tùy OS. Điều này:

- **Không chứng minh** ứng dụng sẽ nhận callback thuộc về đúng đối tác tin cậy.
- **Không xác thực** người dùng hay quyền đối tượng.
- Không nên dùng để dò hàng loạt ứng dụng đã cài (privacy concern).
- Không thay cơ chế app-to-app authentication hoặc Universal Links.

Nếu cần mở app khác, dùng đường dẫn/URL được xác định rõ theo feature và kiểm return/error/UX fallback; không đưa bí mật vào custom URI scheme.

## 9. iOS Share Sheet, document picker và file permissions

### 9.1. Chia sẻ ra ngoài bằng UIActivityViewController

Khi người dùng muốn gửi báo cáo:

1. Kiểm session và quyền với bản ghi, tạo **file export tạm** chứa tối thiểu dữ liệu.
2. Trình bày hành động và nội dung chia sẻ cho user.
3. Mở system **UIActivityViewController** với file URL hoặc item provider phù hợp.
4. Xử lý completion/cancel/error theo lifecycle; dọn file tạm khi an toàn.
5. Không gửi token, raw database hoặc ảnh riêng tư không được chọn.

### 9.2. Swift UIKit: tạo Share Sheet

```swift
import UIKit

@MainActor
func makeReportShareSheet(authorizedPdfURL: URL) -> UIActivityViewController {
    // authorizedPdfURL phải trỏ đến file export được phép share,
    // đã sàng lọc nội dung và được bảo vệ bởi sandbox.
    UIActivityViewController(
        activityItems: [authorizedPdfURL],
        applicationActivities: nil
    )
}
```

Để present trên iPad, một số presentation styles cần cấu hình **popover anchor/source view** hợp lệ; không đưa người dùng tới crash vì thiếu anchor. Hàm không tự chứng minh user có quyền với file: controller trình bày sau **authorization + user intent**, và recipient có thể lưu lại bản sao.

### 9.3. UIDocumentPicker và quyền đọc tệp do người dùng chọn

iOS document picker cho phép user chọn tài liệu ngoài sandbox của app. Có hai nhu cầu:

- **Import bản copy vào sandbox**: sao chép file theo scope đã được phép, scan/validate, lưu ở khu vực import riêng; quản lý file đó như dữ liệu app.
- **Open-in-place**: truy cập file ở vị trí provider cung cấp, có thể yêu cầu **security-scoped resource access** và file coordination theo contract OS.

Swift ví dụ kiểm tra việc truy cập security-scoped URL (cho flow được cấp phạm vi này):

```swift
import Foundation

func readSecurityScopedDocument(
    url: URL,
    maximumBytes: Int
) throws -> Data {
    guard maximumBytes > 0 else { throw ImportError.invalidLimit }
    let started = url.startAccessingSecurityScopedResource()
    defer {
        if started { url.stopAccessingSecurityScopedResource() }
    }
    // Thực tế cần stream/coordinate file và giới hạn bytes trước
    // khi cấp phát toàn bộ Data; đoạn này không làm đủ việc đó.
    let attributes = try FileManager.default.attributesOfItem(
        atPath: url.path
    )
    let size = (attributes[.size] as? NSNumber)?.intValue ?? -1
    guard size >= 0 && size <= maximumBytes else {
        throw ImportError.fileTooLarge
    }
    let data = try Data(contentsOf: url)
    guard data.count <= maximumBytes else {
        throw ImportError.fileTooLarge
    }
    return data
}

enum ImportError: Error {
    case invalidLimit
    case fileTooLarge
}
```

**Giới hạn bảo mật của ví dụ:** file provider có thể thay đổi file giữa lần đọc metadata và đọc dữ liệu, hoặc báo size không phản ánh streaming thực; `Data(contentsOf:)` vẫn tạo allocation và không phù hợp file lớn/untrusted. Trong production cần **bounded streaming, coordinated read và cleanup**, kiểm file type/nội dung ở parser an toàn. `startAccessingSecurityScopedResource()` trả false không nhất thiết nghĩa mọi local URL đều không đọc được; xử lý quyền tùy loại URL/picker contract, không bỏ qua lỗi đọc.

### 9.4. Document picker import không tự là trusted content

Một file được user chọn có thể:

- Giả extension `.pdf` hoặc Uniform Type Identifier.
- Có cấu trúc PDF malformed làm parser crash.
- Có dữ liệu nhúng rất lớn làm memory/CPU exhaustion.
- Là tệp ngoài sở hữu một File Provider thay đổi nội dung giữa các thao tác.
- Chứa metadata GPS/PII không nên upload tự động.

Kiểm **MIME/UTType + header + bounded parse + format-specific validation**, và chỉ lưu nếu user xác nhận account/kho đích. Nếu app hỗ trợ tài liệu Office/ZIP, cần chống **decompression bomb**, path traversal khi giải nén và macro/content nguy hiểm theo policy.

### 9.5. UX chia sẻ không phải authorization

Một người dùng nhìn thấy system Share Sheet **không bảo đảm họ được quyền xuất mọi record trong repository**. Trước khi tạo bản export, phải xác thực session/tenant và quyền với từng đối tượng. Nếu phiếu đang ở trạng thái DRAFT/PENDING, UI ghi rõ **“bản cục bộ chưa đồng bộ”** và tránh làm người nhận tưởng đây là chứng từ được backend xác nhận.

## 10. iOS Share Extension, NSItemProvider và App Groups

### 10.1. Share Extension là một thành phần độc lập

Khi người dùng chọn **Kho Di Động** từ Share Sheet của một app khác, iOS chạy một **Share Extension** (khi được cấu hình). Extension có lifecycle, sandbox/entitlements và giới hạn tài nguyên riêng, không phải một view tùy ý có thể truy cập toàn bộ bộ nhớ hoặc session sống của host app.

Những điều phải nhớ:

- Extension **nhận** items qua `NSExtensionContext`/`NSExtensionItem` và attachments dạng `NSItemProvider`.
- Data item/type do bên ngoài cung cấp là **untrusted**.
- Extension có thể bị kết thúc; không giả định có thời gian chạy background vô hạn.
- Muốn chuyển file giữa extension và host app, dùng **App Groups container** hoặc cơ chế OS được phép, không tự xuyên sandbox.
- Nếu cần import vào DB/account của host, nên **stage → host mở → user xác nhận → validate/authorize → commit**.
- Không để extension tự cấp quyền backend bằng một token được copy bừa qua shared UserDefaults.

### 10.2. Share Extension activation rule

Trong cấu hình extension, **`NSExtensionActivationRule`** có thể giới hạn loại và số lượng items mà hệ thống hiển thị extension là lựa chọn phù hợp. Đây là **giới hạn UX/khả năng kích hoạt**, không phải security boundary duy nhất. Trong callback thực tế vẫn phải check **type, size, provider failures và malformed content**, bởi activation rule không thay runtime validation.

### 10.3. Ưu tiên NSItemProvider file representation với dữ liệu lớn

Với một file PDF do ứng dụng khác chia sẻ, thay vì yêu cầu provider load toàn bộ dữ liệu vào `Data`, có thể dùng **`loadFileRepresentation(forTypeIdentifier:completionHandler:)`** để lấy temporary file URL trong callback. Hệ điều hành/provider có thể chỉ giữ temporary file **trong khoảng đời của completion handler**. Nếu cần dùng sau đó, phải **copy vào staging sandbox hợp lệ trước khi handler return**.

Mẫu Swift cho file nhỏ, kiểm size **trước và sau khi copy**:

```swift
import Foundation
import UniformTypeIdentifiers

enum SharedImportFailure: Error {
    case unsupportedType
    case missingFile
    case tooLarge
}

func stageSharedPDF(
    provider: NSItemProvider,
    stagingDirectory: URL,
    maxBytes: Int64,
    completion: @escaping (Result<URL, Error>) -> Void
) {
    guard maxBytes > 0,
          provider.hasItemConformingToTypeIdentifier(
              UTType.pdf.identifier
          ) else {
        completion(.failure(SharedImportFailure.unsupportedType))
        return
    }

    provider.loadFileRepresentation(
        forTypeIdentifier: UTType.pdf.identifier
    ) { temporaryURL, error in
        do {
            if let error { throw error }
            guard let temporaryURL else {
                throw SharedImportFailure.missingFile
            }

            let fm = FileManager.default
            try fm.createDirectory(
                at: stagingDirectory,
                withIntermediateDirectories: true
            )

            let attributes = try fm.attributesOfItem(
                atPath: temporaryURL.path
            )
            let reportedBytes =
                (attributes[.size] as? NSNumber)?.int64Value ?? -1
            guard reportedBytes >= 0,
                  reportedBytes <= maxBytes else {
                throw SharedImportFailure.tooLarge
            }

            let destination = stagingDirectory.appendingPathComponent(
                UUID().uuidString + ".pdf"
            )
            try fm.copyItem(at: temporaryURL, to: destination)

            let copiedAttributes = try fm.attributesOfItem(
                atPath: destination.path
            )
            let copiedBytes =
                (copiedAttributes[.size] as? NSNumber)?.int64Value ?? -1
            guard copiedBytes >= 0,
                  copiedBytes <= maxBytes else {
                try? fm.removeItem(at: destination)
                throw SharedImportFailure.tooLarge
            }
            completion(.success(destination))
        } catch {
            completion(.failure(error))
        }
    }
}
```

**Giới hạn của mẫu:** kiểm file size rồi copy **không chống hoàn toàn TOCTOU** (file có thể thay đổi giữa kiểm và copy), có thể tạo temporary storage spike và còn thiếu file coordination/quota/cleanup của nhiều tệp. Với production, áp dụng **bounded stream copy** hoặc cơ chế coordinated read, giới hạn tổng bytes/count, xóa file staging lỗi và validate PDF structure bằng parser đáng tin. Code không tự cho biết người dùng định nhập vào account nào. Kết quả chỉ là **untrusted staging file**.

### 10.4. App Groups là phương tiện chia sẻ có entitlements

Ví dụ conceptual group:

```text
App Group identifier: group.com.example.warehouse
Host app bundle:      com.example.warehouse
Share extension:      com.example.warehouse.ShareExtension

Shared container:
    incoming/
      temporary-uuid.pdf
    metadata/
      import-manifest.json (minimal metadata, no secrets)
```

Host và extension phải được cấu hình **App Groups entitlement phù hợp**. Việc truy cập bằng:

```swift
import Foundation

func sharedImportFolder() -> URL? {
    FileManager.default.containerURL(
        forSecurityApplicationGroupIdentifier:
            "group.com.example.warehouse"
    )?.appendingPathComponent(
        "incoming",
        isDirectory: true
    )
}
```

Nếu entitlement/group không đúng, URL có thể nil; không chuyển sang **một thư mục tùy ý không được phép**. Dữ liệu trong App Group phải theo chính sách data protection/backup/retention phù hợp; nó được chia sẻ cho **các targets được cấp entitlement**, vì thế không nên mặc định là nơi lưu long-lived access tokens.

### 10.5. Shared UserDefaults và Keychain khác nhau

| Phương án | Dùng cho | Không dùng cho |
|---|---|---|
| **App Group UserDefaults** | Preference/flag không nhạy cảm cần chia sẻ giữa host và extension | Refresh token, raw secret, tài liệu nhạy cảm |
| **App Group container files** | Staging file có hạn mức và data protection | Cấp quyền tự động cho mọi tài khoản |
| **Keychain** | Lưu credential/secret theo access-control/accessibility policy | Tự động cấp mọi app extension access |
| **Keychain Access Group** | Chia sẻ Keychain items giữa các targets có entitlements thích hợp | Bỏ authentication/backend auth |
| **Host private sandbox** | Cache/DB của ứng dụng chính theo account | Extension tự truy cập nếu không có entitlement |

Không coi **Keychain Access Group** như một lời khuyên mặc định phải chia sẻ session token cho Share Extension. Nếu không thật sự cần extension gọi API có credential, giữ token ở host; extension chỉ staging data và host thực hiện import sau khi user xác nhận. Nếu có chia sẻ credential, đánh giá threat model, access group entitlements, data protection, token scope và logout revocation cẩn thận.

### 10.6. Không import trực tiếp khi extension hoàn tất

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant Source as Ứng dụng nguồn
    participant Ext as iOS Share Extension
    participant Group as App Group staging
    participant Host as Kho Di Động host
    participant DB as Account-scoped DB
    U->>Source: Chọn Share PDF
    Source->>Ext: NSItemProvider / attachment
    Ext->>Ext: Check type / bytes / errors
    Ext->>Group: Stage temporary file
    Ext-->>U: Báo đã nhận staging / kết thúc extension
    U->>Host: Mở ứng dụng, đăng nhập
    Host->>Group: Lấy file staging untrusted
    Host->>Host: Scan / preview / confirm account
    Host->>DB: Atomic import + account scope
    Host->>Group: Cleanup staged file
```

Một extension có thể cho người dùng chọn nơi nhập trong UI riêng nếu được thiết kế đủ an toàn, nhưng **không nên gắn một tài khoản đang hoạt động trong host với extension khi chưa kiểm lại**. Đặc biệt sau logout A/login B, import staging của A không được tự động đi vào B. Gắn metadata về account scope chỉ khi có identity evidence đáng tin; tốt hơn **cho người dùng chọn/đăng nhập và server reauthorize tại thời điểm import**.

### 10.7. Lỗi crash/DoS khi nhận tài liệu

Một app ngoài có thể chia sẻ:

- MIME giả, UTI/type claims sai hoặc file extension lừa.
- PDF hàng trăm MiB, page tree vô hạn bất thường, image decode cực lớn.
- Provider trả lỗi/URL nil hoặc permission hết hạn giữa chừng.
- Hai items có tên trùng hoặc symlink/path lạ.
- File có metadata cá nhân hoặc script/content nguy hiểm theo parser.

Thiết kế **bounded IO, quotas, type verification, safe parser, cancellation, error UI và cleanup**. Không dùng nội dung file làm câu lệnh shell, SQL trực tiếp hoặc tên destination. Nếu app cần đọc file trong mở-vị-trí, phối hợp **security-scoped URLs và NSFileCoordinator** theo loại document provider.

## 11. Quy tắc chung cho việc chia sẻ dữ liệu nhạy cảm

### 11.1. Không để deep link chứa bearer token

URL có thể bị:

- Lưu trong browser history.
- Hiển thị trong notification/chat preview.
- Được chụp màn hình hoặc forward.
- Ghi vào analytics/reverse proxy logs.
- Bị app khác nhận khi custom scheme collision.

Vì vậy không truyền **access token, refresh token, purchase token, mã OTP** hay bí mật dài hạn trong URL. Nếu một use case cần link một lần có quyền, dùng **short-lived single-use capability** được backend kiểm và ràng buộc audience/expiry/replay policy; cân nhắc rủi ro lộ link và không coi link thay mọi bước xác nhận.

### 11.2. Hiển thị preview trước khi chia sẻ

Với báo cáo phiếu:

1. Người dùng chọn **phiếu cần xuất**.
2. UI cho biết các trường/số ảnh/đối tượng được đưa vào file.
3. Nếu nội dung nhạy cảm, cung cấp confirmation và cảnh báo recipient có thể giữ bản sao.
4. Xuất file ở **thư mục share riêng**, không gửi raw cache/DB.
5. Sau khi chia sẻ, cleanup bản tạm theo retention.

Với chứng từ của một tài khoản doanh nghiệp, chính sách có thể yêu cầu **audit action** hoặc hạn chế export theo vai trò; đó là quyết định nghiệp vụ phải được áp ở domain/backend, không chỉ dựa vào UI ẩn nút Share.

### 11.3. Bảo vệ bản nháp ngoại tuyến

Nhập một file hoặc mở deep link khi app offline không làm mất các invariant:

- Local drafts/outbox vẫn gắn **đúng account/tenant**.
- Không cho “import vào account bất kỳ” khi session unknown.
- Pending import có state `STAGED` riêng, chưa là business record.
- Khi server không có mạng, vẫn có thể lưu bản nháp theo policy nhưng **không gắn trạng thái SYNCED**.
- Nếu user đổi tài khoản, pending tasks cũ phải cancel/gate, không đẩy data sang session mới.
- Idempotency key phải ổn định để retry không tạo hai phiếu khi ACK mất.

### 11.4. Tách share export và import receipt

| Hành động | Tài liệu đi hướng nào | Cần quyền gì? |
|---|---|---|
| Export/share PDF | App → app nhận | Quyền đọc phiếu + user consent + URI/item grant |
| Import PDF | App ngoài → app | Quyền nhận file, format/size validation, chọn account |
| Open deep link | URL → app | Validate route + authentication + object authorization |
| Sync imported file | Local staging/outbox → backend | Account-scoped token + server authorization + idempotency |

Một quyền ở **một cột** không tự cấp quyền ở **cột khác**. Ví dụ file picker cho quyền đọc file, không có nghĩa app được tự động upload tài liệu lên server mà người dùng chưa đồng ý theo policy.

### 11.5. Privacy và logs

Đừng log:

```text
OPEN_URL https://links.example.com/receipt?access_token=...
SHARE_RECEIPT userEmail=... documentBody={...}
IMPORT_PDF fullPath=/private/.../john-doe-medical.pdf
```

Thay bằng event có cấu trúc:

```json
{
  "event": "external_link_rejected",
  "routeCategory": "receipt",
  "reason": "invalid_host",
  "platform": "android",
  "appBuild": "5011",
  "traceId": "safe-nonsecret-id",
  "rawUrlCaptured": false
}
```

Mọi diagnostic event phải có **rate limit, retention, privacy policy và access controls**. Nếu cần điều tra một lỗi parsing, dùng **synthetic input/minimized reproduction**, không upload URL chứa token của người dùng lên public issue.

## 12. Kiểm thử bảo mật cho entry points và đường truyền dữ liệu

### 12.1. Ba nhóm test phải kết hợp

| Nhóm | Kiểm gì? | Công cụ/kỹ thuật thường gặp |
|---|---|---|
| **Static/build audit** | Exported components, merged manifest, intent filters, URI authorities, AASA/assetlinks, entitlements | Manifest merger output, Android lint, build artifact review, Xcode signing settings |
| **Unit/component** | URL/Intent parser, allowlist, input size, session epoch, account scoping, error handling | JUnit/instrumented/Robolectric, XCTest, fake repository/gated continuation |
| **Integration/device/E2E** | Deep link thật, quyền URI, sharesheet, app switch, logout race, OS link association | ADB/device lab, Simulator/real iPhone, test app nhận/gửi, backend unauthorized test |

**Không chỉ kiểm parser**: parser có thể đúng nhưng manifest lại export màn debug; hoặc FileProvider có URI grant sai. **Không chỉ kiểm manifest**: public deep-link Activity vẫn cần backend authorization và chống session race.

### 12.2. Audit **merged manifest**, không chỉ source manifest

Trên Android, library/SDK có thể thêm component qua manifest merging. Một tính năng trước đây nội bộ có thể trở thành exported vì dependency/variant. Trước phát hành:

1. Kiểm **merged manifest của release variant thực sự phân phối**, không chỉ `src/main/AndroidManifest.xml`.
2. Liệt kê Activities, Services, Receivers, Providers và export flags.
3. Kiểm mọi `intent-filter`, `grantUriPermissions`, authorities, permission names và schemes.
4. Kiểm debug-only component/test providers **không nằm trong release**.
5. Đối chiếu chứng chỉ ký với Digital Asset Links và package name.
6. Chỉ cho phép exported entry đã có **owner, documented API contract và security tests**.

Một component public có thể hợp lệ (launcher, App Link, PDF share receiver), nhưng mọi exception phải được giải thích. Đừng tìm cách đặt tất cả thành `exported=false` nếu làm hỏng nhu cầu nhập/chia sẻ thực tế.

### 12.3. Kotlin test strict URL parser

Đây là **minh họa chạy trong Android instrumented test hoặc môi trường Robolectric thích hợp**, vì `android.net.Uri` không hoạt động như JVM pure type nếu thiếu Android runtime:

```kotlin
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ExternalRouteParserTest {
    private val id = "550e8400-e29b-41d4-a716-446655440000"

    @Test
    fun acceptsExactHttpsReceiptRoute() {
        val actual = parseReceiptLink(
            Uri.parse("https://links.example.com/receipts/$id")
        )
        assertTrue(actual is ExternalRoute.ReceiptDetails)
    }

    @Test
    fun rejectsHostSuffixSpoof() {
        val actual = parseReceiptLink(
            Uri.parse(
                "https://links.example.com.evil.invalid/receipts/$id"
            )
        )
        assertEquals(ExternalRoute.Unsupported, actual)
    }

    @Test
    fun rejectsSecretInQuery() {
        val actual = parseReceiptLink(
            Uri.parse(
                "https://links.example.com/receipts/$id?token=secret"
            )
        )
        assertEquals(ExternalRoute.Unsupported, actual)
    }
}
```

Thêm fuzz/property-based tests cho URI percent encoding, double encoding, mixed-case host, port, long paths, duplicate query keys và encoded separators. Tests phải xác nhận **không throw/crash** với malformed URI. Một test xanh trên parser **không thay E2E authorization**.

### 12.4. Swift XCTest test URL routing

```swift
import XCTest

final class ExternalURLParserTests: XCTestCase {
    private let parser = ExternalURLParser()
    private let id = "550e8400-e29b-41d4-a716-446655440000"

    func testTrustedHttpsReceiptRoute() {
        let url = URL(
            string: "https://links.example.com/receipts/\(id)"
        )!
        XCTAssertNotNil(parser.parse(url))
    }

    func testHostSpoofRejected() {
        let url = URL(
            string:
                "https://links.example.com.evil.invalid/receipts/\(id)"
        )!
        XCTAssertNil(parser.parse(url))
    }

    func testCustomSchemeIsOnlyNavigationCandidate() {
        let url = URL(
            string: "warehouse-demo://receipts/\(id)"
        )!
        XCTAssertNotNil(parser.parse(url))
        // Kiểm authentication/authorization ở test khác.
    }
}
```

Những URL trong test là **synthetic**. Lưu ý code parser Swift tối giản ở mục 8 chưa enforce mọi canonical encoding semantics; nếu policy yêu cầu strict encodedPath, bổ sung implementation và test trước phát hành.

### 12.5. Test cross-account phải cưỡng bức thứ tự callback

Không dùng `sleep(100ms)` và hy vọng race xảy ra. Dùng **gated fake**:

```text
Start session A (generation 11).
Trigger receipt F-019 lookup and HOLD response.
Logout A; create session B (generation 12).
Release response for A.

Expected:
    No navigation/render into B using A's result.
    No insertion into B's local cache.
    Backend returns denied if B requests A-only F-019.
    Pending route is rejected/revalidated.
```

Chạy lại khi app background/foreground, process death, deep link đến hai lần và notification tap sau logout. Cần kiểm cả **cache DB query theo account**, không chỉ UI route guard.

### 12.6. Test FileProvider grant với recipient thật

Trên Android test device có **ứng dụng nhận file do nhóm kiểm soát**:

1. Chỉ chia sẻ file PDF synthetic được phép.
2. Recipient dùng `ContentResolver.openInputStream` đọc được URI khi grant hợp lệ.
3. Recipient không mở được **URI khác** trong private provider không được grant.
4. Không thể ghi khi chỉ có read grant.
5. Khi user hủy/cancel và dọn file theo lifecycle, không để export tạm tồn tại vô hạn.
6. Kiểm với Android versions/target apps theo hỗ trợ; URI grant lifetime không được suy là một TTL cố định.

Đừng test bằng cách copy một private file sang external public directory: cách đó bỏ qua **chính cơ chế cấp URI permission** mà bài cần kiểm.

### 12.7. Test nhận tệp không đáng tin

Tạo fixtures:

- MIME `application/pdf` nhưng content không phải PDF.
- PDF vượt per-file limit, PDF nhiều trang/ảnh quá khổ.
- Provider báo filesize không đúng bytes thực đọc.
- Provider trả `openInputStream=null`, throw giữa chừng hoặc URI grant hết hạn.
- Đợt ACTION_SEND_MULTIPLE vượt **max count + max total bytes**.
- File cùng tên nhưng nội dung khác, filename có `../`.
- App chưa login, đang import thì logout/switch account.

Expected: **reject an toàn**, báo lỗi rõ, không crash/OOM, không ghi partial sensitive record, không chuyển dữ liệu A sang B, xóa staging lỗi. Nếu hỗ trợ parser ngoài/native, test robustness và sandbox appropriately.

### 12.8. iOS Universal Link/Share Extension tests

1. Test **correct AASA + entitlement + TeamID/BundleID** trên real device và OS được hỗ trợ.
2. Test không có Universal Link association/thiết lập người dùng đổi default: web fallback an toàn.
3. Test custom scheme collision/handler behavior trong môi trường thử nghiệm; không gắn bí mật vào URL.
4. Test SwiftUI/SceneDelegate receives links ở cold launch và app đang mở.
5. Test Share Extension nhận `NSItemProvider` loại đúng/sai và temporary file lifetime.
6. Test group container entitlement có/không, staging cleanup và host import.
7. Test UIDocumentPicker copied vs security-scoped open-in-place.
8. Test iOS target/device resource quotas với tệp lớn; user hủy giữa callback.

Các tình huống app-extension có thể phụ thuộc entitlement, provisioning/signing và device runtime. Đừng kết luận một unit test parser xanh là Universal Links đã xác minh trên App Store build.

### 12.9. Security regression gate khi release

Đặt **hard gate** cho các trường hợp: unauthorized resource access, token leak, exported debug/privileged component, share provider cho toàn DB, cross-account cache contamination, untrusted file import gây crash hoặc backend cho phép hidden write. Các khác biệt hiển thị/UX có thể có mức ưu tiên khác, nhưng security bypass không được chấp nhận chỉ vì ít người dùng gặp.

### 12.10. Security test phải hợp lệ và không làm hỏng dữ liệu

Chỉ fuzz hoặc gửi Intent độc hại trên **test devices, test accounts và môi trường được phép**, không thực hiện request phá dữ liệu người dùng. Các tool ADB/xcrun simctl chỉ nên chạy khi có quyền trên môi trường thử nghiệm của nhóm. Khi dùng third-party penetration tools, phải có scope/phê duyệt và không thu thập dữ liệu ngoài phạm vi.

## 13. Ma trận 100 tình huống kiểm thử bảo mật entry/share

Các mã `SEC-001` đến `SEC-100` là **mục tiêu kiểm tra**, không mặc định là 100 E2E test methods. Một số là **static config audit, unit parser, fuzz, backend authorization, device integration hoặc privacy/release review**. Với mỗi mã được áp dụng phải ghi **fixture, app build/OS, trust boundary, oracle, dữ liệu synthetic, test owner và evidence**.

### 13.1. Threat model và asset boundaries

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-001 | Xem phiếu chỉ bằng link ngoài | Session + resource authorization bắt buộc |
| SEC-002 | App ngoài giả là “đối tác tin cậy” qua extra | Không tin callerPackage string |
| SEC-003 | Deep link từ email của người lạ | Không tự thực thi hành động write |
| SEC-004 | App có nhiều accounts trên cùng device | Không dùng cache sai tenant |
| SEC-005 | Link đến phiếu đã xóa | NotFound/denied, không crash |
| SEC-006 | Account A logout trong async lookup | Session generation gate kết quả |
| SEC-007 | Link chứa access token | Reject/redact, không log token |
| SEC-008 | Share export chứa trường bí mật không chọn | Export allowlist từ domain |
| SEC-009 | Tệp nguồn sai/giả MIME | Kiểm contents, không tin metadata |
| SEC-010 | Người nhận giữ file sau chia sẻ | UX và retention policy không hứa thu hồi tuyệt đối |

### 13.2. Android merged manifest và export

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-011 | Launcher Activity có MAIN/LAUNCHER | Export phù hợp, không bypass login |
| SEC-012 | Internal receipt editor | `exported=false` |
| SEC-013 | Internal sync Service | `exported=false` |
| SEC-014 | Public partner Service | Explicit permission + protocol checks |
| SEC-015 | BroadcastReceiver nhận lệnh private | Not exported hoặc OS permission guard |
| SEC-016 | Dynamically registered internal receiver | `RECEIVER_NOT_EXPORTED` khi phù hợp |
| SEC-017 | ContentProvider private DB | `exported=false`, account queries scoped |
| SEC-018 | Third-party SDK thêm component | Merged release manifest được audit |
| SEC-019 | Debug-only Activity trong release | Removed/disabled/non-exported |
| SEC-020 | Target Android 12+ component có filter | Explicit exported required |

### 13.3. Intent/IPC/PendingIntent

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-021 | Explicit Intent gọi public Activity | Entry kiểm action/route/session |
| SEC-022 | Untrusted nested Intent `"next"` | Không forward nguyên Intent |
| SEC-023 | Intent extra URI có javascript/file scheme | Reject nếu không thuộc contract |
| SEC-024 | Quá nhiều Intent extras | Size/count limits và error safety |
| SEC-025 | CallerPackage giả | OS-provided identity/permission checks |
| SEC-026 | Notification PendingIntent thông thường | `FLAG_IMMUTABLE`, explicit target |
| SEC-027 | Mutable PendingIntent không cần thiết | Thay immutable |
| SEC-028 | Mutable PendingIntent inline reply | Validate fill-in, target explicit |
| SEC-029 | PendingIntent mở phiếu sau logout | Reauthorize at use |
| SEC-030 | IPC xử lý delete/sync command | Không side effect nếu thiếu quyền |

### 13.4. Android links và parser

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-031 | HTTPS đúng host/path/UUID | Parse thành read-only route |
| SEC-032 | HTTP thay HTTPS | Reject theo policy |
| SEC-033 | Host `links.example.com.evil.invalid` | Reject exact-host mismatch |
| SEC-034 | Query `token=...` | Reject/không log raw URL |
| SEC-035 | Encoded slash/dot segments | Canonical grammar test, reject ambiguous |
| SEC-036 | Invalid UUID/overlong path | Safe reject, không crash |
| SEC-037 | `autoVerify` nhưng assetlinks thiếu | OS verification failure được xử lý |
| SEC-038 | Signing fingerprint mismatch | Không coi App Link verified |
| SEC-039 | Play Signing key vs upload key | Đúng cert fingerprint khi phân phối |
| SEC-040 | App Link được mở nhưng user không có quyền phiếu | Backend denies, UI không lộ |

### 13.5. Android FileProvider và export

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-041 | Exported FileProvider không cần thiết | `exported=false` với temporary grants |
| SEC-042 | FileProvider path chứa toàn root | Reject broad mapping |
| SEC-043 | URI ngoài `filesDir/outbound` | Không cấp link đến file private |
| SEC-044 | Share PDF cần đọc | `FLAG_GRANT_READ_URI_PERMISSION` |
| SEC-045 | Recipient thử ghi file chỉ read grant | Không được cấp write |
| SEC-046 | Recipient đọc URI không được chia sẻ | Access denied |
| SEC-047 | File export còn vô hạn sau hủy share | Cleanup/retention policy |
| SEC-048 | Share file full DB/token | Reject sensitive export |
| SEC-049 | Tên file từ untrusted `../` | Không path traversal |
| SEC-050 | App nhận đã copy tài liệu | UX không hứa revoke bản sao |

### 13.6. Android inbound share và dữ liệu lớn

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-051 | ACTION_SEND PDF hợp lệ | Stage/import với user consent |
| SEC-052 | Explicit Intent bỏ qua MIME filter | Validate action/type/content |
| SEC-053 | MIME PDF nhưng header khác | Reject |
| SEC-054 | File vượt 10 MiB | Reject trước khi commit |
| SEC-055 | Provider trả null stream | Safe error và cleanup |
| SEC-056 | Provider ngắt stream giữa đọc | Không partial import |
| SEC-057 | ACTION_SEND_MULTIPLE vượt count/total size | Reject theo quota |
| SEC-058 | Import đang chạy thì logout | Cancel/gate account/transaction |
| SEC-059 | Dùng takePersistableUriPermission cho ACTION_SEND | Không giả grant persistable |
| SEC-060 | Filename trùng hoặc symlink/path lạ | App-generated staging name/scoped IO |

### 13.7. iOS URL scheme, Universal Links

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-061 | Custom scheme collision | Không chuyển secret qua scheme |
| SEC-062 | Universal Link correct TeamID/bundle | Domain association verified |
| SEC-063 | AASA sai host/path | Web fallback và không trust URL |
| SEC-064 | Associated Domains entitlement thiếu | Release configuration gate |
| SEC-065 | HTTPS host spoof | Swift parser rejects |
| SEC-066 | Custom scheme route không phải receipt | Reject unknown action |
| SEC-067 | URL query có bearer token | Reject, no raw logging |
| SEC-068 | Cold launch và scene URL callback | Auth gate luôn hoạt động |
| SEC-069 | `canOpenURL` trả true | Không coi là recipient identity proof |
| SEC-070 | Universal Link A của user B | Server object authorization denies |

### 13.8. iOS share sheet, extension và picker

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-071 | UIActivityViewController xuất PDF | Chỉ bản export được user chọn |
| SEC-072 | iPad share sheet thiếu popover anchor | Presentation an toàn, không crash |
| SEC-073 | NSItemProvider fileURL chỉ tồn tại trong callback | Copy vào staging trước khi return |
| SEC-074 | Extension received file > quota | Reject, không resource exhaustion |
| SEC-075 | UTI đúng nhưng nội dung PDF sai | Deep format validation |
| SEC-076 | App Group entitlement mismatch | Fail safely, không fallback arbitrary path |
| SEC-077 | Extension ghi metadata account A rồi B import | Host reauthenticate/revalidate |
| SEC-078 | App Group UserDefaults chứa refresh token | Reject; sensitive secret policy |
| SEC-079 | UIDocumentPicker open-in-place | Security scope/file coordination correct |
| SEC-080 | Extension bị OS kill giữa copy | Staging reconciliation/cleanup |

### 13.9. Cross-account, backend, privacy

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-081 | Client gửi accountId B với token A | Backend refuses mismatched access |
| SEC-082 | A request hoàn tất trong session B | No B UI/cache contamination |
| SEC-083 | Local offline outbox replay sau login switch | Operation scoped to original account |
| SEC-084 | Deep link tác động write không confirmation | No hidden side effect |
| SEC-085 | Share file chứa GPS/EXIF metadata | Sanitize theo policy |
| SEC-086 | Error page tiết lộ tên phiếu bị cấm | Generic denied/not found |
| SEC-087 | Analytics ghi toàn URL gồm token | Redaction gate |
| SEC-088 | Crash report chứa file path có PII | Sanitize diagnostics |
| SEC-089 | Replay import operation after lost ACK | Idempotent backend commit |
| SEC-090 | Dừng share rồi file temp vẫn sống | Retention/cleanup measured |

### 13.10. CI, release và vận hành

| ID | Tình huống | Oracle cần đạt |
|---|---|---|
| SEC-091 | Signing certificate/key rotation | Assetlinks/AASA/app identity plan |
| SEC-092 | Build flavor package/bundle khác | Association config đúng từng flavor |
| SEC-093 | Android target SDK tăng | Merged manifest/receiver/PendingIntent re-audit |
| SEC-094 | iOS entitlements/provisioning thay | Universal Links/Group retest |
| SEC-095 | OS device không hỗ trợ/không mở app | Safe web/fallback behavior |
| SEC-096 | Security unit xanh nhưng device share fail | Integration test blocks release |
| SEC-097 | Public exported component không có owner | Release audit failure |
| SEC-098 | PDF fuzz gây OOM/crash | Fix parser/resource bound before rollout |
| SEC-099 | Synthetic test fixture lộ production PII | Security/privacy release blocker |
| SEC-100 | Incident postmortem cho link/file leak | Root cause, tests, mitigation, owner recorded |

### 13.11. Chọn tests theo rủi ro

Một ứng dụng chỉ có một deep-link route nhưng chứa thông tin nhạy cảm có thể cần **nhiều trường hợp authorization/account-switch tests** hơn hàng chục screenshots. Ngược lại một app import hàng nghìn file cần stress/file quota/fuzz tương xứng. Không chạy đủ 100 mã “cho đẹp”; chọn:

- **PR:** parser/manifest gate, unit auth/epoch, malicious URI/size guards.
- **Merge:** provider URI grant integration, receiver/IPC permission tests, import DB transaction.
- **Nightly:** Android link verification trên device, iOS AASA/extension/picker, larger file fuzz/stress trên môi trường cô lập.
- **Pre-release:** signing/entitlements audit, cross-account E2E, privacy artifact review, real-device share flows.
- **Production:** sanitized security telemetry, unexpected exported entry usage, denied-by-policy rates và incident response.

## 14. Bài thực hành: sáu nhánh bảo vệ entry points

### 14.1. Quy ước của bài

Các nhánh **A–F độc lập hoàn toàn**, dùng ứng dụng Kho Di Động và **dữ liệu synthetic**. Không cộng số file, events, account generations hay exported components giữa các nhánh. Nếu câu hỏi đề cập quyền backend, giả định backend có cơ chế authenticate/authorize theo bản ghi; nhiệm vụ của học viên là chỉ ra **khi nào và ở lớp nào kiểm lại**.

**Chỉ một thao tác có chủ ý của người dùng** mới được phép dẫn đến export/import nhạy cảm; một URL nhận được không tự là quyền xem dữ liệu. Mọi con số và policies trong bài (10 MiB, 20 logs/phút...) là **giả định của nhóm học**, không phải chuẩn Android hoặc Apple.

### 14.2. Nhánh A — Audit 12 Android components

Một release variant Android chứa đúng **12 components** sau; mỗi dòng là **một component khác nhau**:

| ID | Component | Nhu cầu thực |
|---|---|---|
| A1 | MainActivity | Launcher cần mở từ OS |
| A2 | ReceiptLinkActivity | Nhận HTTPS App Links |
| A3 | PdfImportActivity | Nhận ACTION_SEND PDF từ app khác |
| A4 | InternalReceiptEditorActivity | Chỉ app tự mở sau khi auth |
| A5 | PrivateSettingsActivity | Chỉ app tự mở |
| A6 | InternalSyncService | Chỉ app schedule nội bộ |
| A7 | InternalSyncReceiver | Chỉ app gửi |
| A8 | SignedPartnerReceiver | Nhận IPC chỉ từ app cùng signer |
| A9 | ReportFileProvider | FileProvider, URI grant chọn lọc |
| A10 | PrivateDatabaseProvider | Chỉ đọc/ghi nội bộ |
| A11 | SignedPartnerService | IPC cho app cùng signer |
| A12 | DebugDiagnosticsActivity | Chỉ nội bộ, vẫn vô tình tồn tại trong release |

Giả định **A8 và A11 có custom signature permission hợp lệ**, các public entries A1–A3 cần export, FileProvider không export và dùng explicit URI grants. A12 phải được loại khỏi release trong phiên bản hoàn chỉnh, nhưng **khi audit snapshot hiện tại**, nó vẫn tồn tại và được đặt `exported=false`.

Câu hỏi:

1. Liệt kê chính xác các components nên `exported=true` và `false` trong snapshot.
2. Có bao nhiêu exported và non-exported? Tỷ lệ exported trên tổng là bao nhiêu %?
3. Trong exported group, bao nhiêu components phải bảo vệ bằng **signature permission** theo giả định?
4. Tại sao không thể đặt A1/A2/A3 thành `exported=false` mà vẫn kỳ vọng cùng UX?
5. Vì sao A9 vẫn có thể chia sẻ đúng một PDF dù `exported=false`?
6. Điều gì phải được sửa ở release trước phát hành liên quan A12?
7. Tỷ lệ exported thấp hơn có tự chứng minh app an toàn hơn không?

### 14.3. Nhánh B — Phân loại 10 URL

Định dạng cho phép:

```text
Android: HTTPS link only
    https://links.example.com/receipts/<canonical-UUID>

iOS: same HTTPS link OR custom scheme
    warehouse-demo://receipts/<canonical-UUID>

No port, userinfo, query, fragment, encoded slash/dot
segments or unknown actions. Both parsers accept a case-insensitive
HTTPS scheme and host, and require strict canonical UUID grammar.
```

Đặt `ID=550e8400-e29b-41d4-a716-446655440000`. Mười URLs độc lập:

| Mã | URL |
|---|---|
| B1 | `https://links.example.com/receipts/ID` |
| B2 | `https://links.example.com.evil.invalid/receipts/ID` |
| B3 | `http://links.example.com/receipts/ID` |
| B4 | `https://links.example.com@evil.invalid/receipts/ID` |
| B5 | `https://links.example.com/receipts/ID?token=secret` |
| B6 | `https://links.example.com/receipts/not-a-uuid` |
| B7 | `https://links.example.com/receipts/%2FID` |
| B8 | `warehouse-demo://receipts/ID` |
| B9 | `https://links.example.com/receipts/ID#approve` |
| B10 | `HTTPS://LINKS.EXAMPLE.COM/receipts/ID` |

Trong bảng, **thay chuỗi `ID` bằng giá trị UUID đầy đủ** đã định nghĩa trước khi parse. Câu hỏi:

1. Các URL nào pass **Android parser policy**?
2. Các URL nào pass **iOS parser policy**?
3. Vì sao B2/B4 đều không hợp lệ dù chứa chuỗi `links.example.com`?
4. Vì sao B8 không được xem là proof of domain ownership?
5. Đếm số links hợp lệ trên Android và iOS.
6. Khi B1 pass syntax nhưng B đang đăng nhập và không có quyền với ID này, kết quả UI/Backend phải ra sao?
7. Nếu implement parser tối giản vô tình pass B7, sửa ở tầng nào?

### 14.4. Nhánh C — Kiểm quota đợt nhập PDF Android

Giả định import policy của app:

```text
Maximum bytes per file: 10 MiB
Maximum number of files per batch: 2
Maximum total bytes per batch: 16 MiB
1 MiB = 1,048,576 bytes

Only files that pass format validation may be committed.
Every batch requires explicit authorized account confirmation.
```

Các file độc lập:

| File | Kích thước | Nội dung |
|---|---:|---|
| C1 | 6 MiB | PDF hợp lệ theo parser kiểm định của bài |
| C2 | 11 MiB | PDF hợp lệ nhưng quá lớn |
| C3 | 9 MiB | PDF hợp lệ theo parser kiểm định |
| C4 | 2 MiB | MIME tự khai PDF nhưng **header/content sai** |

Câu hỏi:

1. File nào pass **individual file checks**, file nào fail và vì sao?
2. Batch [C1, C3] có pass cả ba quota và format không? Tổng bytes là bao nhiêu?
3. Batch [C1, C2] có pass không?
4. Batch [C1, C3, C4] vi phạm các điều kiện nào?
5. Một provider báo C1 6 MiB nhưng trong khi stream lại trả 18 MiB: có được tin metadata và commit không?
6. Có nên import file pass **ngay vào tài khoản B** khi app đang logout hoặc vừa switch từ A sang B?
7. Thời điểm nào ghi DB/outbox và dọn staging?

### 14.5. Nhánh D — Race giữa deep link và đổi tài khoản

Không có dữ liệu trùng với nhánh B. Các sự kiện:

```text
T0: Session A, generation 21, owns receipt R-7.
T1: Deep link to R-7 arrives; async repository fetch begins.
T2: A logs out; session generation 22 (no account).
T3: B logs in; session generation 23.
T4: Pending fetch of A/R-7 returns successfully.
T5: UI coordinator attempts to display received receipt.

Backend:
    A can read R-7.
    B cannot read R-7.
```

Câu hỏi:

1. Điều gì cần xảy ra ở T5?
2. Chỉ kiểm authenticated tại T1 có đủ không?
3. Những tầng nào phải kiểm scope: UI, local DB/cache, backend?
4. Nếu một `await` khác xảy ra giữa kết quả fetch và render, phải làm gì?
5. Có nên dùng A's cached receipt để tránh một request khác cho B không?
6. Nếu app cần điều hướng sau login, pending route nên chứa gì và bao lâu?
7. Test interleaving nào tái hiện deterministic mà không dùng sleep?

### 14.6. Nhánh E — Share Extension nhận file khi host không mở

iOS extension của Kho Di Động nhận một `NSItemProvider` tuyên bố UTType PDF. Extension được cấp **App Group `group.com.example.warehouse`**, host app đang không chạy. Provider trả một temporary file URL hợp lệ trong callback.

Giả định:

- File 7 MiB; extension policy cho phép tối đa 8 MiB.
- Người dùng chưa chọn account/kho nhập.
- Callback temporary file không được giữ làm URL vĩnh viễn.
- App Group chỉ dùng staging, không lưu refresh token.
- Sau khi host mở lại, người dùng có thể login A hoặc B.

Câu hỏi:

1. Extension cần làm gì **trước khi callback return** nếu host phải xử lý sau?
2. Có được commit vào DB của A chỉ vì A là account cuối host từng dùng không?
3. Có nên lưu bearer token trong App Group UserDefaults để extension tự upload không?
4. Nếu staging copy bị ngắt giữa chừng, host phải diễn giải file đó thế nào?
5. Sau khi host đăng nhập B, cần kiểm những gì trước khi import?
6. `NSItemProvider` báo UTType PDF có đủ chứng minh format an toàn không?
7. App Group entitlement và Keychain Access Group khác nhau thế nào?

### 14.7. Nhánh F — Telemetry trước luồng deep-link input bất thường

Trong **10 phút độc lập**, app nhận đúng **1.000 URL không hợp lệ**, đều được phân phối đều **100 URLs/phút**. Policy của hệ thống ghi tối đa **20 security diagnostic log events/phút** cho loại lỗi này; các sự kiện dư chỉ được **tăng bộ đếm aggregate an toàn**, không lưu raw URLs.

Một parser cũ dùng trung bình **7 ms CPU mỗi URL** trong scenario synthetic; parser mới dùng **1 ms CPU mỗi URL**, cùng semantics/rejection correctness. Giả định 1.000 URLs đều đi qua parser và không có parallel CPU work tính vào phép đo. Đây là **CPU workload tổng cộng**, không phải một request latency hoặc số phút pin.

Câu hỏi:

1. Có tối đa bao nhiêu events được lưu ở dạng log chi tiết trong 10 phút?
2. Có bao nhiêu events phải được đếm aggregate thay vì log chi tiết?
3. Tổng CPU time của parser cũ và parser mới, tính bằng ms và giây?
4. Parser mới tiết kiệm bao nhiêu ms và bao nhiêu % CPU time theo giả định?
5. Có nên log raw URL để dễ điều tra các sự kiện bị từ chối không?
6. Rate-limit **logging** có đủ ngăn DoS nếu mọi URL vẫn bị parse rất tốn CPU không?
7. Nếu parser mới nhanh hơn nhưng chấp nhận URL B2 host giả, có được phát hành không?

### 14.8. Bài nộp thực hành

Học viên nộp:

1. **Threat model** với bốn ranh giới Android/iOS và sơ đồ nhập/chia sẻ.
2. Merged-manifest audit chọn một release variant, đề xuất export flags/permissions theo A.
3. Bảng URL accept/reject theo B, giải thích host checks và case scheme collision.
4. Một Android FileProvider share policy + bounded import validator cho C.
5. Một test session-generation/account guard với **gated fake** theo D.
6. Một flow iOS Share Extension staging/App Groups/UIDocumentPicker theo E.
7. Telemetry schema/privacy/rate-limit và các phép tính theo F.
8. Ít nhất **4 unit/parser tests, 3 integration tests, 4 device/platform tests và 2 backend auth tests** chọn từ `SEC-001`..`SEC-100`.

## 15. Đáp án và cách tự đối chiếu

### 15.1. Nhánh A — 5 exported, 7 non-exported

| Component | Cấu hình đúng trong snapshot | Lý do |
|---|---|---|
| A1 MainActivity | **true** | Launcher entry |
| A2 ReceiptLinkActivity | **true** | HTTPS App Link public entry |
| A3 PdfImportActivity | **true** | ACTION_SEND từ app khác |
| A4 InternalReceiptEditorActivity | **false** | Màn nội bộ |
| A5 PrivateSettingsActivity | **false** | Màn nội bộ |
| A6 InternalSyncService | **false** | Tác vụ app-only |
| A7 InternalSyncReceiver | **false** | Chỉ app gửi |
| A8 SignedPartnerReceiver | **true + signature permission** | Đối tác cùng signer được phép gọi |
| A9 ReportFileProvider | **false + grantUriPermissions** | Chỉ chia sẻ file theo URI grant |
| A10 PrivateDatabaseProvider | **false** | DB private |
| A11 SignedPartnerService | **true + signature permission** | Protocol được bảo vệ |
| A12 DebugDiagnosticsActivity | **false**, rồi **loại khỏi release** | Không dành cho người dùng |

```text
Exported: A1, A2, A3, A8, A11 = 5
Non-exported: A4, A5, A6, A7, A9, A10, A12 = 7
Total = 12
Exported fraction = 5 / 12 = 0.416666...
Exported percentage ≈ 41.67%
Signature-protected exported components: A8, A11 = 2
```

A1–A3 cần app ngoài/OS khởi chạy để phục vụ launcher, link và import; `exported=false` sẽ ngăn đường tích hợp đó trong cấu hình bài. A9 có thể `exported=false` vì FileProvider dùng **temporary URI permissions**, khác với cho cả provider công khai. A12 **không chỉ cần false**, mà còn phải được loại khỏi release variant hoặc bảo đảm không có debug capability nguy hiểm.

**Tỷ lệ 41,67% không phải risk score:** một public Activity không kiểm quyền có thể nghiêm trọng hơn năm components được bảo vệ bởi signature permissions. Audit theo **chức năng, permissions, data flows và số người gọi**, không tối ưu số lượng export cho đẹp.

### 15.2. Nhánh B — Android chấp nhận 2, iOS chấp nhận 3

| Mã | Android policy | iOS policy | Vì sao |
|---|---|---|---|
| B1 | **ACCEPT** | **ACCEPT** | HTTPS + host + UUID đúng |
| B2 | REJECT | REJECT | Host thật là `links.example.com.evil.invalid` |
| B3 | REJECT | REJECT | HTTP, không phải HTTPS |
| B4 | REJECT | REJECT | Userinfo gây nhầm, host thật là `evil.invalid` |
| B5 | REJECT | REJECT | Query token không cho phép |
| B6 | REJECT | REJECT | ID sai grammar |
| B7 | REJECT | REJECT | Encoded slash ngoài strict path grammar |
| B8 | REJECT | **ACCEPT** | Custom scheme chỉ iOS policy cho phép |
| B9 | REJECT | REJECT | Fragment không cho phép |
| B10 | **ACCEPT** | **ACCEPT** | HTTPS scheme/host case-insensitive |

Tổng: **Android 2/10**, **iOS 3/10** theo policy đề bài. Đây là kết quả **syntactic route acceptance**, không chứng minh App Links/Universal Links đã verified ở OS và không chứng minh backend cho phép xem ID.

B2 và B4 chứng minh tại sao **tìm chuỗi con trong URL** không đủ. B8 có thể bị một app khác đăng ký cùng scheme; nếu phải dùng, không truyền secret và không coi scheme là ownership proof. Khi B1 được gửi tới user B nhưng B không có quyền ID, app phải **không hiển thị dữ liệu**, backend từ chối theo authorization policy; có thể dùng thông báo “Không tìm thấy hoặc không có quyền” để giảm enumeration.

Nếu parser tối giản tình cờ chấp nhận B7, phải sửa **application-layer URL parser/canonicalization policy** và thêm regression test, không chỉ sửa `assetlinks.json`/AASA vì association không phải validator.

### 15.3. Nhánh C — Batch [C1, C3] hợp lệ 15 MiB

Kiểm individual files:

- **C1 = 6 MiB:** dưới 10 MiB, format đúng → **PASS**.
- **C2 = 11 MiB:** vượt 10 MiB → **FAIL** dù PDF hợp lệ.
- **C3 = 9 MiB:** dưới 10 MiB, format đúng → **PASS**.
- **C4 = 2 MiB:** size pass nhưng content không phải PDF → **FAIL**.

```text
C1 = 6 × 1,048,576 = 6,291,456 bytes
C3 = 9 × 1,048,576 = 9,437,184 bytes

C1 + C3 = 15 MiB
        = 15 × 1,048,576
        = 15,728,640 bytes

Total quota = 16 MiB
            = 16,777,216 bytes
Remaining quota = 1,048,576 bytes = 1 MiB.

Count [C1,C3] = 2 (within maximum count).
Each file <= 10 MiB.
Both pass format validation.
=> Batch [C1,C3] is admissible before account authorization.
```

[C1, C2] **FAIL** do C2 vượt per-file quota, dù tổng cũng vượt 16 MiB. [C1, C3, C4] có **3 files** (vượt max 2), tổng **6 + 9 + 2 = 17 MiB** (vượt max 16) và **C4 sai nội dung PDF**; ít nhất ba lý do độc lập để reject.

Nếu provider báo C1 6 MiB nhưng thực tế stream đến 18 MiB, phải **chặn theo bytes đọc thật**, không chỉ tin metadata. Không commit vào DB của một account chưa được xác nhận; import phải có **current authorized account + confirmation**, transaction atomic khi dữ liệu sạch, và cleanup staging sau commit/fail theo policy. Kích thước 10 MiB là **quy ước đề**, không phải giới hạn chuẩn của Android.

### 15.4. Nhánh D — Không được để A/R-7 hiện trên B

Ở T5, kết quả của **session A generation 21** phải bị **bỏ qua/từ chối** vì current session là **B generation 23**. Chỉ kiểm A có đăng nhập tại T1 không đủ. Các lớp cần phối hợp:

1. **UI coordinator/ViewModel:** generation fence trước render, clear A state khi logout và hủy requests khi hợp lý.
2. **Repository/local cache:** mọi records/queries scoped theo account; không cache A result dưới B namespace.
3. **Backend:** xác thực token thật và kiểm quyền resource R-7; B không được đọc.
4. **Async boundaries:** sau mọi `await` có thể làm session thay đổi, phải kiểm tại **điểm sử dụng** hoặc đảm bảo owner/actor transaction nhất quán.
5. **Pending route:** chỉ giữ ID/route không nhạy cảm với TTL, không giữ A data/secret; login xong phải authorize lại.

Test tốt dùng **gated fake response**: giữ A fetch ở T1, đổi sang B, release A response, assert B UI/cache không nhận. Không dùng sleep ngẫu nhiên để hy vọng test gặp race.

### 15.5. Nhánh E — Staging, không tự upload bằng token chia sẻ

File 7 MiB dưới max 8 MiB có thể được **nhận staging** nếu format/content checks phù hợp. Extension cần:

- **Copy file representation trong khi provider temporary URL còn hợp lệ**, vào App Group staging đã được entitlement cho phép.
- Giữ metadata tối thiểu (type, size, staging ID, trạng thái) và cleanup nếu copy/validation fail.
- Không commit vào DB account A/B khi user chưa chọn account.
- Không đặt refresh token trong App Group UserDefaults; Keychain Access Group là giải pháp entitlement và security policy **riêng**, không mặc nhiên cần dùng cho Share Extension.
- Khi host mở và login B, **kiểm lại nội dung, quota, quyền tạo phiếu cho account B, user consent và atomic commit**.
- Không tin UTType PDF là đủ: cần parser an toàn; input vẫn untrusted.
- Nếu copy bị ngắt, host phải nhận biết **incomplete staging** và xóa/quarantine, không đọc file nửa chừng thành PDF thành công.

App Group container chia sẻ **files/preferences giữa targets được cấp entitlement**; Keychain Access Group chia sẻ **Keychain items** trong phạm vi được phép, với access/security policy khác. Không có cơ chế nào tự cấp backend authorization.

### 15.6. Nhánh F — Giới hạn logs và CPU time của parser

```text
Time windows = 10 minutes
Incoming invalid URLs = 1000
Arrivals = 100 per minute
Detail log cap = 20 per minute

Maximum detailed logs = 20 × 10 = 200 events.
Aggregated-only / suppressed detail = 1000 − 200 = 800 events.

Old parser CPU = 1000 × 7 ms = 7000 ms = 7 seconds.
New parser CPU = 1000 × 1 ms = 1000 ms = 1 second.
CPU time saved = 6000 ms = 6 seconds.
Relative reduction = 6000 / 7000 × 100 ≈ 85.71%.
```

**Tối ưu log không thay xử lý URL:** 800 events không được log chi tiết vẫn phải được tính aggregate/anomaly metrics phù hợp. Không ghi raw URLs vì có thể chứa secret, PII và log-injection content. Rate-limiting **logging** chỉ giảm chi phí log/telemetry; nếu mỗi URI vẫn bị parse tốn CPU, cần thêm **input length/complexity limits, cheap pre-validation, scheduling/rate controls và DoS protections** theo trust boundary.

Nếu parser nhanh hơn nhưng **chấp nhận B2 host giả**, đây là **security regression**, tuyệt đối không phát hành chỉ vì CPU giảm 85,71%. Một speedup chỉ hợp lệ khi **behavioral/security oracle không đổi hoặc được siết chặt**.

### 15.7. Tự kiểm mười nhận định

1. “`android:exported=true` đồng nghĩa có intent-filter bảo vệ.” — **Sai**.
2. “Verified App Link/Universal Link xác thực người có quyền với phiếu.” — **Sai**.
3. “Custom URI scheme là bí mật chỉ một app đăng ký được.” — **Sai**.
4. “Internal screen nên non-exported nếu không cần bên ngoài gọi.” — **Đúng**.
5. “FileProvider exported=false không thể chia sẻ file.” — **Sai**; có URI grants được cấp đúng.
6. “URI read grant được dùng để cấp quyền gọi API backend.” — **Sai**.
7. “MIME PDF do sender khai đủ chứng minh PDF hợp lệ.” — **Sai**.
8. “Share Extension có quyền tự dùng mọi memory/session của host app.” — **Sai**.
9. “Một callback fetch sau logout phải kiểm session trước render.” — **Đúng**.
10. “Token nên đặt vào URL để deep link tiện sử dụng.” — **Sai**.

## 16. Anti-patterns: những lỗi làm lộ dữ liệu qua component và share

| Anti-pattern | Hậu quả | Hướng đúng |
|---|---|---|
| Để mọi Activity `exported=true` cho “dễ debug” | Bề mặt public quá rộng | Chỉ export entry cần |
| Để màn sửa phiếu nội bộ exported | App khác có thể cố gọi trực tiếp | Internal Activity non-exported |
| Tập trung kiểm source manifest, bỏ merged manifest | Library có thể export component | Audit release merged manifest |
| Để debug diagnostics Activity trong release | Lộ thao tác/quyền debug | Remove debug-only component |
| Service exported cho sync không có permission | Untrusted app kích hoạt privileged work | Non-export hoặc protected protocol |
| Export receiver rồi coi action name là secret | App khác có thể gửi cùng action | Permission/caller check |
| Tin extra `callerPackage` | Caller impersonation | OS identity/permission check |
| Gửi dữ liệu nhạy cảm qua broadcast rộng | Eavesdrop/spoof risk | App-internal state flow/protected IPC |
| `PendingIntent` mutable dù không cần | Fill-in modification/hijack | Immutable explicit target |
| Mutable PendingIntent implicit cho action đặc quyền | Intent redirection/hijack | Explicit target, narrow capabilities |
| Chuyển tiếp nested Intent từ app khác | Confused deputy | Strict mapping to internal route |
| Dùng URL `contains("trusted.com")` | Host suffix/userinfo spoof | Parse exact scheme/host |
| Tin intent-filter là validator | Explicit Intent vẫn vào public component | Validate in handler |
| Chỉ kiểm parser, bỏ backend authorization | IDOR/cross-account access | Object-level authorization |
| Dùng URL navigation để xoá/duyệt bản ghi | Unwanted side effects/replay | Authenticated confirmed action |
| Cho token vào query deep link | Browser/chat/log leaks | Không đưa secret vào URLs |
| Custom scheme được coi là sở hữu domain | Scheme collision/hijacking | Verified HTTPS links |
| `autoVerify=true` nhưng không có assetlinks | App Links không verified | Site JSON + correct cert |
| Lấy Play upload key fingerprint thay app signing key | Domain verification fail | Exact distributed app signing cert |
| AASA có đúng path nhưng sai Team ID | Universal Link association fail | Verify app ID/entitlements |
| Dùng `canOpenURL` để tin recipient identity | Scheme presence không phải auth | Scoped protocol, explicit auth |
| URL parser chấp nhận encoded slash/dot không kiểm | Route ambiguity/path traversal | Strict canonical grammar |
| App đang logout nhưng giữ callback A để render B | Cross-account data leak | Session generation gate |
| Chỉ check session trước `await` | Session có thể đổi trong lúc chờ | Recheck at point of use |
| Query local cache không có tenant key | Lộ phiếu offline giữa accounts | Account-scoped DB/cache |
| Backend tin accountId do client gửi | IDOR/broken access control | Authenticate subject + resource authorization |
| FileProvider `exported=true` khi không cần | Provider attack surface | Export false + URI grants |
| FileProvider `root-path "/"` cho cả sandbox | Có thể lộ nhiều file | Narrow paths |
| Chia sẻ URI của file DB/KeyStore | Lộ dữ liệu và secrets | Minimal export snapshot |
| Dùng `file://` trực tiếp với bên nhận | Lộ path và thiếu proper grants | Content URI |
| Read grant cộng thêm write grant không cần | Recipient có thể sửa file | Least-privilege read-only |
| Nghĩ URI grant tự hết sau đúng một TTL cố định | Sai cơ chế OS | Understand grant lifecycle/cleanup |
| Nghĩ xóa file sau share thu hồi được recipient copy | Tuyên bố quyền riêng tư sai | User preview, consent, retention |
| Mượn file name untrusted nối vào private path | Path traversal | Internal object map + canonical allowlist |
| Tin MIME/extension là file type thật | Parser confusion | Signature/content validation |
| Đọc PDF 1 GB thành ByteArray/Data | OOM/DoS | Bounded stream/quota |
| Chỉ kiểm size metadata trước khi stream | Provider có thể trả bytes khác | Enforce actual byte budget |
| ACTION_SEND_MULTIPLE không giới hạn count | Nhiều file nhỏ cũng DoS | Batch count + total size caps |
| Tự cấp persistable URI grant từ mọi ACTION_SEND | Permission semantics sai | Copy while granted / SAF contract |
| Import vào account cuối dùng mà không xác thực | Stale account leak | Confirm current identity |
| Share Extension cố đọc app's process memory | Sandbox/lifecycle không cho | App Group entitlement/staging |
| Extension giữ temporary NSItemProvider URL sau callback | File có thể biến mất | Copy inside callback |
| App Group UserDefaults chứa refresh token | Bí mật lộ rộng hơn cần | Host Keychain/token scope policy |
| Chia sẻ Keychain Access Group cho mọi target “cho tiện” | Capability creep | Minimal entitlements |
| Import từ extension ngay khi host đang không chạy | Không có auth/consent context | Stage → host revalidate |
| Bỏ qua cleanup partial staging | Orphan files, unsafe reimport | Atomic staging/recovery |
| Upload PDF khi chưa xem/scan/đồng ý | Privacy và parser risk | Safe preview/validation |
| Error message nêu tên phiếu không được phép | Information disclosure | Generic denied/not found |
| Log nguyên URL có query/PII | Token/secret leak | Sanitized structured events |
| Không rate limit repeated invalid links | Log storm/storage/CPU | Bounded telemetry + input limits |
| Tăng tốc parser bằng bỏ validation | Security regression | Performance must preserve policy |
| Test unit parser xanh nên bỏ device tests | OS linking/grants vẫn có thể sai | Integration/real-device verification |
| Dùng production tài liệu để fuzz PDF | Rò dữ liệu, destructive effects | Synthetic fixtures + authorized scope |
| Update target SDK/OS nhưng không re-audit | Export/permission semantics đổi | Version-aware release checks |

### 16.1. Ba kiểu sai lầm cần phân biệt

**Sai cấu hình OS:** exported component ngoài dự kiến, permission sai, AASA/assetlinks mismatch, FileProvider path quá rộng. Cách xử lý là **audit build artifact/entitlements và device tests**.

**Sai logic ứng dụng:** parser chứa substring host, lấy dữ liệu A cho B, thực hiện write theo URL, không giới hạn tệp. Cách xử lý là **unit/integration tests, object authorization và session-gated state machine**.

**Sai quy trình/vận hành:** log secret, token trong URL, export cache không kiểm PII, thiếu cleanup, không giám sát unexpected entry usage. Cần **security review, telemetry policy, incident response và user transparency**.

Sửa một nhóm không có nghĩa hai nhóm còn lại đã an toàn.

### 16.2. Vì sao “chỉ có người dùng bấm link” không đủ?

Một người dùng có thể bấm link trong email lừa đảo hoặc một app khác có thể phát Intent trực tiếp. OS cho phép mở component là một quyết định **routing**, không phải **sự đồng ý cho thao tác nghiệp vụ**. Đường mở phiếu nên read-only, còn cập nhật dữ liệu cần authenticated action và backend authorization. Nút “Đã mở app từ link” không có ý nghĩa bảo mật nếu phía sau tự xóa phiếu.

### 16.3. Khi nào không nên dùng deep link?

Không dùng link để chuyển **secret không được phép lộ** hoặc thao tác có side effect nguy hiểm mà không có bước xác nhận. Với chuyển dữ liệu giữa hai app do cùng tổ chức quản lý, có thể dùng **protected IPC/API**, system sharesheet/document provider hoặc backend delegation phù hợp. Đối với OAuth trên native app, dùng **system browser, PKCE, state/nonce, redirect URI đã đăng ký/được bảo vệ**, không tự thiết kế custom URL callback “có gì cũng chấp nhận”.

### 16.4. Khi nào sharesheet không đủ?

Sharesheet phù hợp khi **người dùng chủ động chia sẻ một file/nội dung cụ thể**. Nếu ứng dụng kế toán cần **đồng bộ hai chiều liên tục**, cần authentication, scoped authorization, idempotency, audit và API contract; đưa toàn bộ database qua share intent không phải giải pháp tích hợp dài hạn.

## 17. Runbook xử lý ba sự cố thực tế

### 17.1. Sự cố A: App B mở được phiếu riêng của A

```text
Incident: MOB-SEC-42
Symptom: after switching A -> B, external receipt link shows A data.

Evidence to preserve safely:
  app build, route category, session generation transitions,
  backend authorization result, non-PII correlation IDs,
  source commit and affected device/OS cohort.

Hypotheses:
  - route stored object rather than nonsecret ID
  - async fetch result applied after logout
  - local cache query not keyed by account
  - backend trusts accountId from client

Immediate mitigation:
  disable unsafe route/render path if possible,
  avoid deleting offline drafts,
  revoke compromised session capabilities as appropriate.

Fix:
  generation checks at use, account-scoped cache,
  backend object authorization, safe denied state.

Regression:
  deterministic A fetch held -> B login -> A reply released;
  no A UI/DB data visible to B.
```

Đây là **sự cố bảo mật** chứ không chỉ bug navigation. Xác minh tác động/khả năng lộ dữ liệu theo chính sách tổ chức; không publish raw logs/PII và không tự kết luận “đã fix” khi chỉ thêm check ở UI mà backend vẫn cho phép đọc trái quyền.

### 17.2. Sự cố B: Provider chia sẻ cả thư mục tài liệu

```text
Observation:
  Release manifest enables a broad FileProvider path.
  Public import/share flows do not require such access.

Contain:
  stop or disable broad export flow where safe,
  do not assume previously shared copies can be recalled.

Root cause investigation:
  inspect merged manifest + file_provider_paths
  inspect every generated content URI/grant and recipient scope
  check if raw DB, images, logs or tokens were reachable

Fix:
  narrow path to temporary outbound reports,
  create minimal authorized snapshots,
  read grants only, safe cleanup.

Regression:
  recipient reads expected PDF but cannot read other private URI;
  no write permission; no stale export leak.
```

Nếu đã thực sự phát hành URI chứa tài liệu nhạy cảm cho app ngoài, đánh giá incident theo privacy/security procedure; thay `exported=false` sau đó không làm bản sao đã nhận biến mất.

### 17.3. Sự cố C: Share Extension crash trên PDF quá lớn

```text
Symptom:
  iOS Share Extension crashes or is killed on 250 MiB provider item.

Evidence:
  extension build/OS, memory history, NSItemProvider type,
  safe synthetic reproduction, exception/jetsam diagnostics.

Root-cause hypotheses:
  loadDataRepresentation reads all bytes into RAM;
  no size/format quota;
  PDF parser decompresses massive objects;
  staging copy has no cleanup on failure.

Fix:
  bounded streaming and quota,
  type/content validation,
  isolated staging in App Group,
  host import after auth, atomic final commit.

Regression:
  valid small PDF accepted;
  oversized and malformed content safely rejected;
  no incomplete business record or stale staging.
```

Việc Share Extension bị OS kill không cho phép app **tự tạo phiếu thành công** từ file chưa đầy đủ. Phải phục hồi/quarantine theo trạng thái staging và chỉ hiển thị “Đã nhập” sau transaction hợp lệ.

### 17.4. Kiểm tra hiệu quả bản sửa

1. Reproduce issue trên **test data/build/device** với trước-sửa.
2. Chạy **unit/parser, backend auth và device grant/link tests** sau sửa.
3. Kiểm nếu code mới có ảnh hưởng **offline outbox, account switching, share UX và background task**.
4. Duyệt manifest/entitlements của **release build thực**, không chỉ debug.
5. Đo unauthorized attempts/denials bằng **privacy-safe aggregated telemetry**.
6. Phát hành theo mức rủi ro/rollout policy và có phương án chặn entry nguy hiểm.
7. Lưu postmortem: root cause, affected surface, tests và owner.

Không dùng việc **không còn crash** làm bằng chứng đường link/file đã an toàn: security bypass có thể không tạo crash nào.

## 18. Chọn cơ chế tích hợp theo yêu cầu sản phẩm

### 18.1. Bảng quyết định

| Mục tiêu | Android phù hợp | iOS phù hợp | Kiểm soát bắt buộc |
|---|---|---|---|
| Mở phiếu từ website/email | **Verified HTTPS App Links** | **Universal Links** | Strict route parsing + auth/object permission |
| Mở app từ một custom callback | Custom scheme nếu cần theo protocol | Custom URL scheme nếu cần | Không coi scheme là secret/ownership; anti-replay |
| Người dùng chia sẻ một báo cáo | `ACTION_SEND` + FileProvider URI grant | `UIActivityViewController` | Authorized minimal export + user consent |
| Nhận PDF từ app khác | Exported ACTION_SEND Activity | Share Extension/Document Picker | Type/size checks + staging + account confirmation |
| Hai app cùng signer giao tiếp nội bộ | Protected Service/IPC, signature permission | App Groups/Keychain groups khi có entitlement đúng | Scoped capabilities + storage/privacy review |
| Đồng bộ dữ liệu lâu dài với đối tác | Backend API/verified OAuth scopes | Backend API/verified OAuth scopes | Auth, idempotency, tenant isolation, audit |
| Chia sẻ private file temporary | FileProvider `content://` + grant | Sandboxed file URL/NSItemProvider/security scope | Least-privilege access and retention |

Một ứng dụng có thể dùng **nhiều cơ chế song song**, nhưng mỗi cơ chế cần contract và test riêng. Ví dụ một HTTPS link tốt cho **điều hướng**, FileProvider tốt cho **đọc một file**, còn OAuth/back-end delegation tốt cho **tích hợp API dài hạn**. Không biến một cơ chế thành “万能 API” cho mọi nhu cầu.

### 18.2. Khi ứng dụng dùng Flutter, React Native hoặc giải pháp đa nền tảng

Framework đa nền tảng có thể giúp chia sẻ code giao diện và parser domain, nhưng **không loại bỏ trust boundary native**:

- Android Manifest, `android:exported`, FileProvider, PendingIntent, App Links và URI grants vẫn do Android quản lý.
- iOS Associated Domains/AASA, URL handlers, Share Extensions, App Groups, Keychain entitlements và document provider semantics vẫn do iOS quản lý.
- Một plugin deep link/share có thể **thêm exported components hoặc entitlements** qua config/build; cần audit bản release.
- Nếu framework handler nhận URL rồi đẩy vào Dart/JavaScript, **URL vẫn untrusted** và backend authorization vẫn cần.
- Nếu app nhận file qua platform channel, phải giữ **stream limits, secure staging và account-scoped commit** xuyên ranh giới ngôn ngữ/FFI.

Chọn giải pháp đa nền tảng khi đội ngũ có thể **duy trì kiểm tra native config trên cả hai OS**; không chọn chỉ vì một plugin giúp mở URL nhanh hơn trong demo. Khi tích hợp camera, NFC, share extensions hoặc advanced file providers, một số flow cần native module riêng và kiểm thử thiết bị thật.

### 18.3. Mục tiêu đúng là giảm quyền ngoài dự kiến, không bỏ chức năng

Đặt mọi component non-exported có thể phá launcher, App Links và inbound share. Đặt mọi component exported có thể tạo lỗ hổng. Phương án hợp lý là **rất ít entry public, contract rõ, validation/authorization mạnh, output/file grants có phạm vi**, cùng monitoring và security review.

## 19. Checklist phát hành: cấu hình, code, file và quyền

### 19.1. Threat model và yêu cầu

1. [ ] Đã liệt kê tài sản: token, phiếu/ảnh, cache offline, outbox, thông tin tài khoản.
2. [ ] Đã xác định tất cả điểm vào từ ứng dụng/trình duyệt/file provider bên ngoài.
3. [ ] Có trust-boundary diagram và bên gửi nào được coi là untrusted.
4. [ ] Public entry chỉ yêu cầu **đọc/điều hướng** khi không có xác nhận.
5. [ ] Các side-effect operations có auth, authorization và confirmation policy.
6. [ ] Backend kiểm quyền theo **resource ID và authenticated subject**, không tin client accountId.
7. [ ] Mọi response bất đồng bộ có session generation/account isolation.
8. [ ] Không log hoặc chứa token trong URL/navigation payload.
9. [ ] Có owner cho exported component, share flow và extension.
10. [ ] Có incident/rollback plan nếu phát hiện dữ liệu nhạy cảm bị chia sẻ trái phép.

### 19.2. Android manifest và IPC

11. [ ] Đã audit **merged release manifest**, kể cả manifest do dependencies thêm.
12. [ ] Mỗi Activity/Service/Receiver/Provider có exported semantics tường minh.
13. [ ] Launcher entry đủ export để OS khởi chạy.
14. [ ] Internal screens không export.
15. [ ] Internal sync Service/Receiver không export khi không cần.
16. [ ] Public IPC có permission và protocol validation phù hợp.
17. [ ] Không tin callerPackage hay bất cứ caller ID do Intent extra tự khai.
18. [ ] Registered receiver export flags và unregister lifecycle đúng.
19. [ ] PendingIntent immutable khi không cần fill-in.
20. [ ] Mutable PendingIntent có explicit target và input limits.
21. [ ] Không forward untrusted nested Intent, action và data.
22. [ ] Không còn debug-only privileged components trong release.
23. [ ] Đã retest behavior khi targetSdk/Android version đổi.
24. [ ] Extra/Parcelable/binder payload có giới hạn size/count.

### 19.3. Android links và URI sharing

25. [ ] App Link manifest khai HTTPS, exact hosts, paths phù hợp.
26. [ ] `assetlinks.json` phục vụ đúng HTTPS domain.
27. [ ] Package name và distributed app signing fingerprint khớp.
28. [ ] Link handler tự validate scheme/host/path/UUID/query/fragment.
29. [ ] Host spoof, userinfo, encoded slash và malformed URL đều được test.
30. [ ] Link đến phiếu không có quyền không lộ thông tin.
31. [ ] Login return/pending route có TTL và auth recheck.
32. [ ] FileProvider `exported=false`, `grantUriPermissions=true` khi phù hợp.
33. [ ] Provider paths chỉ chứa thư mục export tối thiểu.
34. [ ] Không share trực tiếp DB, token, private cache hoặc toàn sandbox.
35. [ ] Share chooser cấp read grant cho URI đúng, không write nếu không cần.
36. [ ] Recipient tests xác nhận không truy cập URI khác.
37. [ ] File export được dọn theo retention, không cắt ngang recipient operation.
38. [ ] Không hứa có thể thu hồi mọi bản sao từ recipient.

### 19.4. Android inbound import

39. [ ] ACTION_SEND receiver chỉ export khi sản phẩm cần nhận từ ngoài.
40. [ ] Parser kiểm action/type/URI scheme bất chấp intent filter.
41. [ ] Import stream có max per-file bytes và total bytes.
42. [ ] Batch nhiều file có max count và quota.
43. [ ] Provider reported size không được tin hơn actual bytes.
44. [ ] File contents được kiểm bằng parser phù hợp, không chỉ MIME/extension.
45. [ ] Error/malformed/provider disconnect không crash hoặc partial business commit.
46. [ ] Import chỉ commit sau session/account confirmation.
47. [ ] Staged files có cleanup, duplicate/partial recovery policy.
48. [ ] Không dùng ACTION_SEND temporary grant như persistent SAF grant.

### 19.5. iOS links và Share Extensions

49. [ ] Custom schemes không được dùng làm proof of trust/secret channel.
50. [ ] Associated Domains entitlement đúng domain/bundle/team.
51. [ ] AASA có schema/Team ID/Bundle ID/path/HTTPS hợp lệ.
52. [ ] Universal Links được test trên thiết bị thật và phiên bản iOS hỗ trợ.
53. [ ] URL handler parse strict và reauthorize sau login/account changes.
54. [ ] SwiftUI/SceneDelegate/AppDelegate callback paths theo app architecture đều được test.
55. [ ] Không coi `canOpenURL` là authentication với app khác.
56. [ ] UIActivityViewController chỉ nhận authorized minimal export.
57. [ ] iPad presentation/popover anchor phù hợp, không crash.
58. [ ] UIDocumentPicker copied/open-in-place và security scope xử lý đúng.
59. [ ] NSItemProvider temporary file được copy khi callback còn hợp lệ.
60. [ ] Share Extension import có type, size, count và IO quota.
61. [ ] App Group entitlement và staging path đúng, không fallback private path.
62. [ ] App Group container không giữ raw long-lived bearer tokens.
63. [ ] Keychain Access Group chỉ dùng khi có threat model và entitlements phù hợp.
64. [ ] Host kiểm lại account/consent trước commit staged file.
65. [ ] Extension crash/cancel/OS kill không tạo partial imported record.
66. [ ] Host cleanup/quarantine incomplete staging khi relaunch.

### 19.6. Chất lượng bảo mật, privacy, release

67. [ ] Unit tests cover malformed, spoofed, encoded URLs và unknown actions.
68. [ ] Integration tests cover backend object-level authorization.
69. [ ] Deterministic test ép callback của account A đến sau B login.
70. [ ] Device tests cover Android URI grant/file sharing.
71. [ ] iOS device tests cover Universal Links/AASA và Share Extension.
72. [ ] Synthetic import fixtures cover malformed, too-large, wrong MIME, provider errors.
73. [ ] Logs/analytics/crash reports không chứa raw URLs, PII, tokens hoặc user files.
74. [ ] Security telemetry có bounded rate và aggregate denials.
75. [ ] Signing/build flavor/config changes trigger re-audit of link association.
76. [ ] Release blockers gồm unauthorized access, file disclosure và cross-account leak.
77. [ ] Monitoring phát hiện bất thường trong link/import/share flows mà không thu thập payloads.
78. [ ] Security incident có mitigation, evidence/privacy policy, test và owner rõ.
79. [ ] Không dựa duy nhất vào parser test; kiểm kết quả trên OS native build.
80. [ ] Không coi QA kỹ thuật hoàn thành là chứng nhận đã an toàn tuyệt đối.

## 20. Tài liệu kỹ thuật tham khảo

Các tài liệu dưới đây hướng dẫn kiểm API và cấu hình. **Các đường dẫn, signing requirements, scheme/entitlement behavior và Android/iOS security defaults có thể thay đổi theo phiên bản OS/SDK**. Khi triển khai thực tế, kiểm phiên bản toolchain/target SDK, đọc tài liệu chính thức và xác minh trên build thật.

| Chủ đề | Tài liệu |
|---|---|
| Android manifest activities | [Android Developers — Activity element](https://developer.android.com/guide/topics/manifest/activity-element) |
| Android service manifest | [Android Developers — Service element](https://developer.android.com/guide/topics/manifest/service-element) |
| Android receiver manifest | [Android Developers — Receiver element](https://developer.android.com/guide/topics/manifest/receiver-element) |
| Android provider manifest | [Android Developers — Provider element](https://developer.android.com/guide/topics/manifest/provider-element) |
| Android intents and filters | [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters) |
| Android App Links | [Android Developers — Android App Links](https://developer.android.com/training/app-links) |
| Digital Asset Links | [Google — Digital Asset Links](https://developers.google.com/digital-asset-links/v1/getting-started) |
| Android secure file sharing | [Android Developers — Sharing files](https://developer.android.com/training/secure-file-sharing) |
| AndroidX FileProvider | [AndroidX — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider) |
| Android PendingIntent | [Android API — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent) |
| Android dynamic receiver | [Android Developers — Broadcasts](https://developer.android.com/develop/background-work/background-tasks/broadcasts) |
| Android Intent redirection risk | [Android Developers — Intent redirection](https://developer.android.com/privacy-and-security/risks/intent-redirection) |
| Apple Universal Links | [Apple — Supporting Universal Links in your app](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app) |
| Apple Associated Domains | [Apple — Associated Domains](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.associated-domains) |
| Apple URL open / lifecycle | [Apple — UIApplicationDelegate](https://developer.apple.com/documentation/uikit/uiapplicationdelegate) |
| SwiftUI onOpenURL | [Apple — onOpenURL](https://developer.apple.com/documentation/swiftui/view/onopenurl(perform:)) |
| iOS Share Sheet | [Apple — UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller) |
| iOS document picker | [Apple — UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller) |
| iOS item providers | [Apple — NSItemProvider](https://developer.apple.com/documentation/foundation/nsitemprovider) |
| iOS extensions | [Apple — App Extension Programming Guide](https://developer.apple.com/library/archive/documentation/General/Conceptual/ExtensibilityPG/) |
| iOS App Groups | [Apple — App Groups](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.application-groups) |
| iOS document types | [Apple — Uniform Type Identifiers](https://developer.apple.com/documentation/uniformtypeidentifiers) |
| Mobile application security model | [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/) |

Đây là **điểm bắt đầu để tra cứu**, không bảo đảm rằng tất cả code sample biên dịch nguyên xi trên mọi project. Ví dụ có package names/domain/UUID giả và thiếu phần kết nối app dependency/auth persistence theo chủ đích. **Android 12+ exported rules, Android runtime receiver flags, PendingIntent mutability, iOS Universal Link/AASA và security-scoped resource access** cần được đối chiếu với phiên bản thực tế.

## 21. Tổng kết

**Kiểm soát component export, URL scheme và cơ chế chia sẻ dữ liệu** là việc quản lý **lối vào và lối ra** của ứng dụng di động. Android cung cấp Activity/Service/Receiver/Provider, Manifest export flags, Intent filters, App Links, PendingIntent và URI permission grants; iOS cung cấp custom schemes, Universal Links, App/Scene URL callbacks, Share Sheet, document picker, NSItemProvider, Share Extensions và App Groups. Những API này giúp tích hợp với OS và ứng dụng khác, nhưng **không tự xác thực tài khoản hoặc cấp quyền đối tượng nghiệp vụ**.

Thiết kế an toàn có **ít public entry points**, **strict URI/file parsing**, **object-level authorization**, **session generation checks sau async boundaries**, **minimal scoped file export**, **bounded/untrusted import staging**, **privacy-safe diagnostics** và **native build/device tests**. Khi phân phối đa nền tảng, cùng một business route và chính sách quyền có thể được chia sẻ, nhưng **manifest, entitlements và file grant behavior vẫn phải được kiểm riêng trên Android/iOS**. Mọi tối ưu hoặc tiện ích share/import đều phải giữ nguyên các bất biến về offline data, account isolation, consent và idempotency.

**Điểm cần nhớ:** **OS có thể cho ứng dụng của bạn nhận một URL/Intent/tệp; điều đó không có nghĩa nội dung bên trong đáng tin hoặc người gửi/người đang đăng nhập có quyền với dữ liệu được yêu cầu.** Hãy giới hạn export theo nhu cầu, cấp quyền chia sẻ đúng một đối tượng, kiểm lại quyền ở thời điểm sử dụng và kiểm thử các trường hợp bị từ chối nghiêm ngặt như các trường hợp thành công.











