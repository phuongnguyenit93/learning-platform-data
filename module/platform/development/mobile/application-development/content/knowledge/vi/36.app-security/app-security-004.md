# Xác thực dữ liệu từ deep link, intent, tệp và ứng dụng ngoài

Một ứng dụng di động không chỉ nhận dữ liệu từ ô nhập liệu trong giao diện. **Deep link**, kết quả trả về từ ứng dụng khác, Android **Intent**, iOS **NSUserActivity/URL open**, share sheet, file picker, **content URI**, tệp đính kèm và dịch vụ xác thực bên ngoài đều có thể đưa dữ liệu vào tiến trình của ứng dụng. Nguồn nhìn có vẻ “hợp lệ” — chẳng hạn một URL có tên miền quen thuộc hoặc ảnh do trình chọn tệp hệ thống trả về — vẫn cần **kiểm cấu trúc, kiểu dữ liệu, kích thước, nguồn tin cậy và quyền của người dùng** trước khi điều hướng, đọc, lưu, hiển thị hoặc thực thi.

Bài **“Xác thực dữ liệu từ deep link, intent, tệp và ứng dụng ngoài”** nằm trong chương **Bảo mật ứng dụng** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc; xử lý vòng đời, quyền truy cập, lưu trữ offline, tác vụ nền và đánh giá giải pháp đa nền tảng khi phù hợp. Nội dung tập trung vào **ranh giới tin cậy giữa hệ điều hành, tiến trình ứng dụng, bộ phân tích dữ liệu, repository và backend**, không coi “thiết bị đã mở được đường dẫn” là bằng chứng dữ liệu có thể được tin tưởng.

Tình huống xuyên suốt là **FieldNotes**, ứng dụng ghi chép công trường giả định. Kỹ thuật viên **USER-A** thuộc **ORG-1**, sở hữu phiếu **N-102** với ảnh **ATT-7**; **USER-B** thuộc **ORG-2** không có quyền mở N-102. App hỗ trợ liên kết HTTPS dạng **https://fieldnotes.example/notes/N-102**, nhận ảnh/tài liệu từ share sheet, nhập file từ bộ chọn tệp và nhận kết quả đăng nhập bằng trình duyệt. Mọi URL, ID, file, token và kịch bản trong bài là **dữ liệu mô phỏng**, không phải domain hay backend production. Không giả định App Links/Universal Links, signing, picker hoặc file permissions đã thay thế được authorization nghiệp vụ.

> **Quy tắc chính:** Dữ liệu đi vào từ bên ngoài là **untrusted input**, kể cả khi hệ điều hành đã cung cấp quyền mở URI. Trước hành động nhạy cảm, phải xác thực **schema/shape → nguồn/định dạng → phạm vi tài nguyên → session → authorization → business precondition**; lỗi ở bất kỳ cổng nào thì từ chối an toàn, không tự động thực thi.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Liệt kê các **entry points** Android/iOS: intent filter, exported Activity/Service/Receiver/Provider, App Links, Universal Links, custom URL scheme, NSUserActivity, picker, share extension và callbacks từ ứng dụng ngoài.
2. Lập **threat model** cho input spoofing, nested intent redirection, URL parsing mismatch, path traversal, unsafe URI grants, file parser abuse, content provider và cross-tenant data leak.
3. Phân biệt **verified domain association**, **sender identity**, **user gesture**, **authentication**, **object-level authorization** và **file content validity**.
4. Định nghĩa **contract đầu vào** cho mỗi route: allowed scheme, exact host, port, path template, query fields, types, lengths, duplicate rules và side effects.
5. Dùng component-aware parser thay string prefix/substring để kiểm HTTPS links.
6. Phát hiện các mẫu URI nguy hiểm: userinfo, port khác, domain gần giống, percent encoding, duplicate parameters, encoded slash, traversal và unexpected redirect.
7. Cấu hình Android **android:exported** và **android:autoVerify/assetlinks.json** đúng vai trò, hiểu giới hạn khác nhau giữa các phiên bản Android.
8. Không chuyển tiếp nguyên **Intent/extras** hoặc nested Intent chưa kiểm; dùng explicit destination và allowlisted data.
9. Dùng **ContentResolver** với content URI, kiểm size/MIME/display name không đáng tin, copy stream có giới hạn rồi parse trong khu vực kiểm soát.
10. Dùng Android **FileProvider** với phạm vi chia sẻ hẹp, URI permissions tạm thời và không cấp write/prefix permission quá mức.
11. Nhận **Universal Links** qua NSUserActivity và **custom schemes** qua URL open trên iOS nhưng luôn kiểm session và business authorization.
12. Sử dụng **UIDocumentPicker, NSItemProvider, UTType, NSFileCoordinator và security-scoped resource** theo lifecycle.
13. Phòng tránh **ZIP slip, decompression bomb, polyglot, oversized file, malicious filenames, TOCTOU và parser vulnerabilities** bằng các lớp kiểm tra phù hợp.
14. Xác thực kết quả từ camera/document scanner/external browser/payment app mà không tin resultCode, custom extras hoặc display label như chứng thực.
15. Xây flow **OAuth 2.0 native app** với external user-agent, PKCE, state/nonce (khi áp dụng), redirect URI validation; không chấp nhận login callback mồ côi.
16. Giữ account/tenant isolation qua **logout, relaunch, offline queue, pending links và race conditions**.
17. Thiết kế giao diện lỗi và log chẩn đoán **không tiết lộ raw URL, token, note content hoặc file path riêng tư**.
18. Xây test plans cho cả hai nền tảng, 60 ca kiểm thử, ba bài FieldNotes độc lập và checklist trước phát hành.

## 2. Xác định ranh giới tin cậy trước khi parse

Một route có thể đi qua nhiều tầng:

~~~mermaid
flowchart TD
    EXT["Website / app khác / file provider"] --> OS["Android or iOS dispatch"]
    OS --> ENTRY["Exported entry point / link handler"]
    ENTRY --> PARSE["Strict URL / intent / file parser"]
    PARSE --> VERIFY["Types, bounds, content and origin checks"]
    VERIFY --> AUTH["Session + account/tenant authorization"]
    AUTH --> DOMAIN["Approved domain command"]
    DOMAIN --> STORE["Local storage / backend operation"]
    DOMAIN --> UI["Safe navigation and feedback"]
    PARSE --> DENY["Reject / no side effect"]
    VERIFY --> DENY
    AUTH --> DENY
~~~

**OS dispatch chỉ chứng minh hệ điều hành đã chuyển dữ liệu tới handler theo cơ chế liên kết/quyền tại thời điểm đó.** Nó không chứng minh payload được người dùng tạo ra, file không độc hại, backend đã cấp quyền đọc note hoặc lệnh chỉnh sửa nên được thực hiện.

### 2.1. Phân loại entry point

| Điểm vào | Android | iOS/iPadOS | Dữ liệu phải xem là untrusted |
|---|---|---|---|
| Liên kết web | ACTION_VIEW, App Links | Universal Links, NSUserActivity | URL/path/query, route ID |
| Custom scheme | Intent filter URI | UIApplication/Scene URL open | Scheme URL, redirect params |
| Share text | ACTION_SEND, Intent.EXTRA_TEXT | Share extension, NSItemProvider | Text, URL, MIME/type hints |
| Share file | EXTRA_STREAM, ClipData, content URI | NSItemProvider file/data representations | Bytes, metadata, size, filename |
| Document picker | ACTION_OPEN_DOCUMENT | UIDocumentPicker | Provider/resource URL, bytes |
| Callback từ ứng dụng khác | ActivityResult, PendingIntent | URL callback, NSItemProvider | Result extras, declared status |
| Notification | PendingIntent/extras, deep link | UNUserNotification response/userInfo | Payload/route identifiers |
| Web/JS bridge | WebView callbacks | WKWebView navigation/messages | Origin, URLs, message data |

### 2.2. Ba phép kiểm không được gộp

**Validation**: một route có shape cho phép, ví dụ HTTPS trên host chính xác, path đúng template và note ID đúng giới hạn.

**Authentication**: ứng dụng biết session nào đang hoạt động và session đó còn hiệu lực; một link không tự chứng thực người sở hữu tài khoản.

**Authorization**: USER-A có quyền mở N-102; USER-B không có. Backend phải kiểm lại quyền **trên chính tài nguyên**, không tin client chỉ vì route parser chấp nhận.

### 2.3. Mọi nguồn đều có thể gây lỗi

- Một website hợp lệ có thể chứa link lỗi thời hay bị sao chép.
- Một app ngoài có thể tự tạo Intent có extras giả.
- Một ContentProvider có thể báo MIME/size sai hoặc stream bị ngắt giữa chừng.
- Một Universal Link hợp lệ có thể mở sai note nếu app dùng cache của account cũ.
- Một file PDF thật vẫn có thể khai thác lỗi của parser hoặc tiêu tốn tài nguyên.

**Câu hỏi thiết kế không phải “có tin Google/Apple/file picker không?”, mà là “đã nhận được quyền mở tài nguyên nào, còn cần kiểm gì trước khi tiêu thụ nội dung?”**

## 3. Threat model FieldNotes

| Tài sản/capability | Nguồn vào | Rủi ro | Control chính |
|---|---|---|---|
| N-102 thuộc USER-A | Deep link | B mở nội dung qua stale cache | Session/tenant-scoped read + backend ACL |
| Thao tác xóa/sửa phiếu | Query action | Link tự gây side effect | Explicit user confirmation + authz/CSRF protection theo flow |
| Ảnh ATT-7 | Share/content URI | File giả image, decoder crash | Bounded copy + sniff/decode + sandbox |
| File ZIP nhập | File picker | Zip slip, decompression bomb | Entry validation, quotas, no traversal |
| Token OAuth | Custom scheme callback | Intercept/replay/login CSRF | External user-agent, PKCE, state binding |
| Android internal Activity | Nested Intent | Intent redirection | No raw nested intents, explicit target whitelist |
| File cache riêng | FileProvider | Read/write grant quá rộng | Narrow roots + temporary read grant |
| Support logs | Error handlers | Rò URI/token/note text | Typed error codes + redact-at-source |
| Local pending route | App relaunch/account switch | Open link theo sai session | TTL, scope, re-authorization |

### 3.1. Quyền hạn của attacker trong bài

Giả sử attacker có thể:
- phát link HTTPS hoặc custom-scheme giả cho người dùng;
- điều khiển text, URL query, filename và bytes của file được chia sẻ;
- cài một ứng dụng bình thường có quyền phát Intent;
- trả metadata sai trong một ContentProvider do attacker kiểm soát;
- ép lặp/replay callback hoặc gửi nhiều request liên tiếp;
- lợi dụng việc USER-A và USER-B dùng chung thiết bị.

**Không giả định attacker đã root thiết bị, phá TLS hay lấy private signing key**. Các biện pháp phía dưới vẫn cần phòng thủ khi app nhận input độc hại từ ứng dụng bình thường.

### 3.2. Thứ tự ưu tiên rủi ro

P0 với FieldNotes: **lộ dữ liệu khác tenant, tự động sửa/xóa dữ liệu, đánh cắp token, xuất file riêng tư do grant sai và ghi sai account**. P1: file parser crash/hang, mất file offline, lặp import, sai link fallback. Mức ưu tiên là policy ví dụ, cần điều chỉnh theo product và tác động thực tế.

### 3.3. Nhiều lớp phòng thủ, không phải một regex

~~~text
Incoming object
  -> correct type/schema and length?
  -> authority/scheme/path or provider grant valid?
  -> payload bytes/content safe to process?
  -> authentication session valid?
  -> account/tenant and object-level rights?
  -> business command allowed and confirmed?
  -> perform with least privilege and audit safe code
~~~

Lỗi ở bất kỳ bước nào nên **dừng có kiểm soát**, không tự thử parser khác với quyền rộng hơn hoặc chuyển route thành một hành động nhạy cảm.

## 4. Định nghĩa input contract theo ngữ nghĩa nghiệp vụ

Một bảng contract đơn giản, được review trước khi viết UI handler:

| Nguồn | Chấp nhận | Từ chối |
|---|---|---|
| Note detail link | HTTPS; exact host fieldnotes.example; path /notes/{id}; ID mã định dạng được duyệt | Host gần giống, unexpected port, extra segment, query không rõ |
| OAuth callback | Expected redirect URI; pending state + PKCE session; code/error đúng shape | Callback không có phiên yêu cầu, replay state, origin không dự kiến |
| Android ACTION_SEND text | Một text/url giới hạn, parse thành draft preview | Raw intent forwarding, auto-post, > giới hạn |
| Android content URI | Provider grant đọc có hiệu lực, stream bounded, content supported | file:// không duyệt, unknown/unbounded stream, mismatch content |
| iOS Share NSItemProvider | Allowed UTType, bytes validated, copy temp vào quarantine | Tự tin type declaration, temp URL dùng sau khi callback kết thúc |
| File ZIP import | Allowed archive purpose, entry quotas, no traversal | Absolute/parent path, links, decompression ratio quá mức |
| External result | Expected operation/one-time nonce; typed result; authz | Chỉ dựa vào Activity.RESULT_OK hoặc string "success" |

### 4.1. Dùng parser tạo domain command có kiểu

Không đưa nguyên URL/Intent vào repository. Parser trả **OpenNote(noteRef)**, **ImportAttachment(quarantineRef)** hoặc **OAuthCallback(code, state)** nếu hợp lệ. Repository/backend mới quyết định quyền và tác dụng. Việc tạo domain command từ input là **type validation**, không là authorization.

### 4.2. Ràng buộc số lượng và kích thước

Đặt giới hạn cho:
- tổng chiều dài URL, path, query và số tham số;
- số lần lặp cùng query key;
- độ dài/charset/format note ID;
- số files trong một share action;
- dung lượng mỗi file và tổng batch;
- thời gian chờ provider;
- số entries, tổng decompressed bytes và mức lồng nhau của archive.

Giới hạn cụ thể phải dựa thiết bị/business use-case. Ví dụ bài tập có thể chọn **10 MiB/file**, nhưng đó không phải giới hạn hệ điều hành.

### 4.3. Thông báo lỗi không làm lộ tài nguyên

USER-B mở link N-102 cần thông báo trung tính **“Không thể mở tài liệu này”**, không trả về “N-102 của USER-A tồn tại tại công trường X” hoặc hiển thị thumbnail cache rồi mới báo denied. Log chỉ nên chứa reason enum, operation alias và build; không in token, raw URL hay tên khách.

### 4.4. Trust decision cần rõ ai là bên có quyền

App Links/Universal Links liên kết **domain và ứng dụng**, không chuyển quyền quản lý dữ liệu từ backend sang Android/iOS. File picker grant quyền **đọc một file**, không xác nhận file là ảnh hay không chứa malware. Một app result code nói **callee trả kết quả thành công theo giao thức**, không chứng minh người dùng đã hoàn tất thao tác nghiệp vụ trên server.

## 5. Deep link URL: phân tích thành phần thay vì so chuỗi

Một URL có nhiều thành phần có thể đánh lừa kiểm tra thủ công: scheme, userinfo, host, port, path, query, fragment và percent encoding. **Đừng** dùng kiểm tra một chuỗi bắt đầu bằng https://fieldnotes.example hoặc chứa từ notes.

### 5.1. Mẫu cần từ chối

~~~text
Expected route:
  https://fieldnotes.example/notes/N-102

Reject examples:
  http://fieldnotes.example/notes/N-102
  https://fieldnotes.example.attacker.invalid/notes/N-102
  https://fieldnotes.example@attacker.invalid/notes/N-102
  https://attacker.invalid@fieldnotes.example/notes/N-102
  https://fieldnotes.example:444/notes/N-102
  https://fieldnotes.example/notes/N-102/extra
  https://fieldnotes.example/notes/%2e%2e/secret
  https://fieldnotes.example/notes/N-102%2Fsecret
  https://fieldnotes.example/notes/N-102?delete=true
  https://fieldnotes.example/notes/N-102?note=N-999&note=N-102
  javascript:alert(1)
~~~

Ví dụ bên trên phản ánh **contract học tập** chỉ chấp nhận HTTPS, host đúng tuyệt đối, không userinfo/port/query/fragment và path đúng một note ID. Một ứng dụng có thể cho phép query giới hạn, nhưng phải định nghĩa rõ duplicate parameter/unknown key rule, không tùy tiện lấy “giá trị đầu” hay “giá trị cuối” khi các tầng parse khác nhau.

### 5.2. Chú ý canonicalization

- **Scheme/host** có chuẩn xử lý chữ hoa/chữ thường, IDNA và dấu chấm cuối domain; hãy chuẩn hóa một lần theo API được chọn rồi so với allowlist canonical, không tự cắt chuỗi.
- **Userinfo** dễ làm người xem nhìn nhầm host bên trái ký tự @. Cấm khi route không cần.
- **Port** phải nằm trong allowed set; nếu route chỉ cho HTTPS mặc định thì đừng chấp nhận mọi port.
- **Path** có thể chứa percent-encoded slash/dot, slash trùng, Unicode normalization và dot segments. Dùng một chiến lược canonicalization nhất quán, **không decode hai lần**.
- **Query** có thể có keys trùng lặp, empty values, encoding khác nhau hoặc URL trong URL; thiết kế rule rõ và kiểm trước business logic.
- **Fragment** thường không cần để route tài liệu: nếu không có trong contract, reject thay vì bỏ qua lặng lẽ.
- **Length/count** được giới hạn trước thao tác tốn tài nguyên, tránh parse JSON/regex từ string khổng lồ.

### 5.3. Tránh ambiguity giữa client và backend

Một app có thể hiểu ID theo path segments đã decode, còn backend/ngược proxy giải mã path khác. Nếu kiểm quyền theo một cách và truy xuất theo cách khác, có thể dẫn tới **confused deputy/authorization bypass**. Dùng một canonical domain ID được parser tạo, và gửi đúng ID đó tới API đã kiểm object-level authorization.

### 5.4. URL không được là lệnh phá hủy

Một link có query action=delete không nên tự động xóa note dù user đã đăng nhập. Link chỉ có thể đề xuất **điều hướng tới preview/chọn thao tác**; hành động nhạy cảm đòi **user confirmation, authorization, business preconditions** và server enforcement. Không coi “người dùng đã nhấn link” là xác nhận mọi hậu quả.

## 6. Android: cấu hình App Links và exported Activity

Android App Links dùng **website association (Digital Asset Links)** và Intent filter được khai báo để Android lựa chọn app cho liên kết HTTPS. Điều này cải thiện định tuyến/hạn chế link hijacking, **không xác thực từng tham số trong URL**.

### 6.1. Manifest minh họa cho route công khai

~~~xml
<activity
    android:name=".ExternalLinkActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="fieldnotes.example" />
    </intent-filter>
</activity>

<activity
    android:name=".InternalNoteEditorActivity"
    android:exported="false" />
~~~

Đây là đoạn **AndroidManifest.xml** minh họa, cần ghép vào manifest thật và build/lint với target SDK. Một Activity có intent-filter cần khai báo rõ **android:exported** trên Android 12+ khi target API 31+; entry point nhận liên kết từ bên ngoài phải cho phép dispatch, nhưng màn chỉnh sửa nội bộ nên **không export** nếu không cần IPC.

### 6.2. Hệ thống xác minh tên miền như thế nào?

Website thuộc quyền kiểm soát của tổ chức cung cấp **assetlinks.json** với package name và SHA-256 signing certificate fingerprint, theo schema Digital Asset Links chính thức. App khai báo autoVerify/host trong manifest; cần kiểm trên **release signing key** thực (bao gồm Play App Signing nếu dùng). Khi verification thất bại, behavior fallback có thể mở trình duyệt hoặc app do user chọn, tùy Android version và thiết lập.

Không chép một signature giả vào production hay đặt association file trên một miền không sở hữu. Cũng không dùng kết quả verified của debug certificate để kết luận release app đã verified.

### 6.3. Các version Android có thể khác cách match

Android 12+ tăng kiểm soát web intent/domain verification. Với **Dynamic App Links** có path rules ở server, hành vi trên Android 15+ khác Android 14 trở xuống: một số path-specific rules phía server không được áp dụng ở các version thấp hơn. Vì vậy **kiểm path trong ứng dụng** vẫn phải chính xác, dù domain đã được xác minh.

### 6.4. Verified host không có nghĩa người gửi đáng tin

Bất kỳ app/web/page nào cũng có thể tạo **URL trỏ tới host hợp lệ**; App Links không cấp quyền mở note. USER-B nhấn https://fieldnotes.example/notes/N-102 thì app phải kiểm session B và backend **deny** N-102. Không hiển thị bản xem trước từ cache USER-A trong lúc chờ API.

### 6.5. Hạn chế export components

- Không export Activity chỉ dành cho navigation nội bộ.
- Các Services/Receivers/Providers chỉ export khi thật sự có IPC và đã bảo vệ bằng permission/authorization.
- Không để một exported Activity nhận extras như isAdmin=true hoặc forceSync=true rồi tin chúng.
- Dùng một **external-link gateway** với parser/validation, sau đó chuyển thành explicit internal navigation.
- Cần phân biệt **app bị mở từ link** với **ứng dụng gửi link có danh tính đáng tin**.

## 7. Android Kotlin: parse link nghiêm ngặt

Đối với FieldNotes, contract cố ý chặt: **https://fieldnotes.example/notes/N-102**; không cho query, fragment, userinfo, nondefault port, escape sequences hoặc path bổ sung. Dùng **encodedAuthority** và **encodedPath** để đối chiếu exact shape, chặn ambiguity trước khi giải mã.

~~~kotlin
import android.net.Uri

data class OpenNoteRoute(val noteId: String)

private val approvedPath =
    Regex("^/notes/(N-[0-9]{1,6})$")

fun parseOpenNoteLink(uri: Uri?): OpenNoteRoute? {
    if (uri == null || !uri.isHierarchical) return null

    // Strict contract: intentionally reject case variants,
    // userinfo, port, IDNA variants and noncanonical paths.
    if (uri.scheme != "https") return null
    if (uri.encodedAuthority != "fieldnotes.example") return null
    if (uri.encodedQuery != null) return null
    if (uri.encodedFragment != null) return null

    val encodedPath = uri.encodedPath ?: return null
    val match = approvedPath.matchEntire(encodedPath)
        ?: return null

    return OpenNoteRoute(noteId = match.groupValues[1])
}
~~~

**Ví dụ cần compile/test theo Android SDK thực.** Android Uri trả nhiều thành phần đã decode; ví dụ dùng **encodedPath** có chủ ý để không chấp nhận %2F hay %2E trong route ID. Một ứng dụng có path template/IDNA/query phức tạp hơn nên xây canonical parser được kiểm bằng test, không copy regex này cho mọi route.

### 7.1. Không điều hướng ngay trong parse

~~~kotlin
suspend fun handleExternalNoteLink(
    rawUri: Uri?,
    session: SessionSnapshot,
    noteAccess: NoteAccess,
    navigator: SafeNavigator
) {
    val route = parseOpenNoteLink(rawUri) ?: return

    if (!session.isAuthenticated) return
    if (!noteAccess.canView(
            session.accountAlias,
            route.noteId
        )
    ) return

    navigator.openNote(route.noteId)
}
~~~

**SessionSnapshot, NoteAccess và SafeNavigator là interfaces giả định.** Trong sản phẩm, NoteAccess phải dùng **current authenticated identity** và backend/server authorization cho tài nguyên nhạy cảm; local cache chỉ được hiển thị nếu đã kiểm **owner/tenant scoping** và quyền còn phù hợp. Không tin Boolean từ Intent extras như authenticated=true.

### 7.2. Chặn race sau khi chờ bất đồng bộ

Một session có thể đổi trong lúc canView gọi API. Khi response quay lại, kiểm **session generation/account alias vẫn là phiên ban đầu**, trước khi commit navigation hoặc mở cache. Nếu logout A rồi B login, pending route A phải hết hiệu lực, không được sử dụng token B để lấy dữ liệu A. Test reentrancy, multiple intents và process recreation. Code ở trên mới minh họa **pipeline kiểm**, chưa biểu diễn second generation check: production implementation bắt buộc có nó.

### 7.3. onCreate và onNewIntent

Activity có thể nhận link ở **onCreate** hoặc **onNewIntent** tùy launchMode/task state. Cả hai phải đi qua **cùng parser/validation**, không có nhánh “nhanh” bỏ authorization. Không dùng static global pending URI thiếu account/TTL scope rồi mở sau logout.

### 7.4. Unit test negative cases

~~~kotlin
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class OpenNoteRouteTest {
    @Test fun acceptsCanonicalLink() {
        val link = Uri.parse(
            "https://fieldnotes.example/notes/N-102"
        )
        assertEquals(
            "N-102",
            parseOpenNoteLink(link)?.noteId
        )
    }

    @Test fun rejectsOtherHostAndEncodedSlash() {
        assertNull(parseOpenNoteLink(Uri.parse(
            "https://fieldnotes.example.attacker.invalid/notes/N-102"
        )))
        assertNull(parseOpenNoteLink(Uri.parse(
            "https://fieldnotes.example/notes/N-102%2Fsecret"
        )))
    }
}
~~~

Ví dụ test dùng **android.net.Uri**; chạy trên instrumentation/Robolectric thích hợp hoặc tách pure parser adapter, vì test JVM thuần có Android stub methods không hoạt động. Bổ sung query trùng lặp, port, fragment, encoded dot, userinfo, Unicode, quá dài, empty ID và nhiều lần link tới cùng ID. **Parser PASS không đồng nghĩa quyền đọc N-102 PASS**; cần integration test backend authorization riêng.

## 8. Android Intent: extras và nested Intents là dữ liệu của bên gọi

Android Intent có action, data, MIME, categories, component, flags và extras (Bundle/Parcelable). **Một Intent do ứng dụng bên ngoài gửi không có cùng mức tin cậy như lệnh nội bộ**, kể cả nó được Android chuyển đến Activity đúng tên.

### 8.1. Những lỗi rất thường gặp

- Export Activity công khai mà dùng EXTRA_NOTE_ID để mở trực tiếp cache.
- Tin EXTRA_IS_ADMIN hoặc EXTRA_INTERNAL_CALL do caller đặt.
- Sao chép nguyên **extras** sang InternalNoteEditorActivity, vô tình đi kèm flags/quyền.
- Chạy **Intent lồng trong extras** do attacker tạo, cho phép intent redirection đến component nội bộ.
- Tin Intent MIME type là định dạng thực của file.
- Dùng Intent.EXTRA_TEXT làm HTML/SQL/JavaScript chưa escape.
- Dùng ACTION_VIEW data URI làm raw WebView privileged navigation.
- Không kiểm exception từ deserializing untrusted Parcelable.

### 8.2. Không chuyển tiếp nested Intent nguyên trạng

~~~text
UNSAFE:
  outerIntent.getParcelableExtra("nextIntent")
  -> startActivity(untrustedNestedIntent)

SAFER:
  extract only approved scalar fields
  -> validate typed route
  -> check current account and authorization
  -> construct a NEW explicit internal navigation request
~~~

Nếu có trường hợp phải chuyển tiếp Intent, xác minh **target component, action, data, categories, flags và quyền grant** trước khi dùng. Tốt nhất thiết kế giao thức **không nhận nested Intent**. Android chính thức cảnh báo đặc biệt về chuyển tiếp nested intents với URI grant flags; không sao chép chúng mù quáng.

### 8.3. Explicit Intent không thay authorization

Tạo explicit Intent tới InternalNoteEditorActivity giúp tránh implicit resolution sang app khác, nhưng **nếu noteId đi từ nguồn bên ngoài** thì màn đích/repository vẫn phải kiểm quyền. Không cho internal screen dùng một global trusted flag do gateway đặt mà bypass backend object-level ACL.

### 8.4. Typed extras và lỗi unparcel

Khi nhận extras/Parcelable, kiểm type đúng, nullability, size/count trước khi dùng. Bundle chứa lớp Parcelable không mong đợi có thể throw khi unpack. Dùng catch phù hợp và **reject** thay vì crash; Android framework behavior khác theo API level và typed getter overloads. Không log toàn bộ Bundle khi xảy ra lỗi.

### 8.5. Sender identity chỉ có giá trị khi được OS chứng thực

Trường callerPackage, referrer hoặc label do caller tự gửi **không đáng tin**. Với IPC chỉ dành cho đối tác, dùng permission signature-level hoặc APIs xác minh caller identity/signature theo loại component, **và kiểm kết quả nghiệp vụ**. Nếu dùng share sheet mở, chấp nhận sender có thể là bất kỳ app; không cấp đặc quyền vì tên gói hiển thị.

### 8.6. PendingIntent không phải giấy phép chia sẻ vô hạn

Khi tạo PendingIntent cho callback, chỉ định component đích hẹp, quyền và mutability theo nhu cầu/platform; không tạo mutable PendingIntent có thể bị bên thứ ba sửa extras/scope dẫn đến confused deputy. Nếu ứng dụng nhận PendingIntent do app ngoài tạo, coi callback claims là untrusted, validate result và session, không tự suy người dùng đã hoàn thành thao tác.

## 9. Android share sheet và kết quả từ ứng dụng ngoài

Khi dùng ACTION_SEND/ACTION_SEND_MULTIPLE, ActivityResultContracts, camera, gallery, file manager hoặc ứng dụng quét tài liệu, FieldNotes đang xử lý **data từ một tiến trình khác**. Ngay cả khi người dùng chủ động mở picker, file và metadata vẫn do provider chịu trách nhiệm.

### 9.1. Phân loại action trước khi đọc extras

| Incoming action | Dữ liệu có thể nhận | Xử lý |
|---|---|---|
| ACTION_VIEW | Intent.data URI, type, extras | Chỉ route/scheme được phép, parse và authz |
| ACTION_SEND | EXTRA_TEXT, EXTRA_STREAM hoặc ClipData | Kiểm exactly one supported payload và length |
| ACTION_SEND_MULTIPLE | List stream URIs | Giới hạn số phần tử/tổng size, xử lý độc lập |
| ACTION_OPEN_DOCUMENT result | Content URI | Cần grant, stream có giới hạn |
| Camera/image picker result | URI/metadata | Không tin type/bytes tự động |
| External app ActivityResult | resultCode và Intent? | Kiểm request context, identity, payload, side effects |

Không giả resultCode=RESULT_OK đồng nghĩa dữ liệu hợp lệ hoặc app đối tác đã xác nhận nghiệp vụ. **Không** forward Intent của caller sang backend/Activity khác hoặc log toàn bộ extras khi gặp lỗi.

### 9.2. Kiểm quyền content URI

Một content URI như **content://provider.example/document/45** là **handle tới dữ liệu do ContentProvider khác quản lý**, không phải đường dẫn File local. Khi nhận URI, hãy mở bằng **ContentResolver** theo quyền grant hệ điều hành cho. Có thể có URI tạm, URI persistent permission từ ACTION_OPEN_DOCUMENT, hoặc grant bị thu hồi sau đó. Không tự chuyển nó thành file path bằng cách cắt chuỗi URI.

### 9.3. Uri grant flags là capability

Các flags READ/WRITE/PERSISTABLE/PREFIX không phải metadata trang trí. Khi chia sẻ hoặc chuyển tiếp, cấp **đúng URI và đúng quyền cần thiết**, không sao chép toàn bộ flags của Intent không đáng tin. Đặc biệt, **write** hoặc **prefix grant** có thể mở quyền vượt mục tiêu. Nếu không cần quyền lâu dài, không gọi persist grant.

### 9.4. Session và tác vụ nền

Nếu user chọn file cho note A, sau đó logout và B login khi copy/scan chưa xong, kết quả không được tự gắn vào note B hay dùng token B upload file A. Mang theo **account/tenant scope + operation generation**, kiểm lại trước khi commit attachment. Tập tin staging cần lifecycle riêng; khi session invalid thì discard/quarantine theo policy.

### 9.5. Document picker không thay content validation

ACTION_OPEN_DOCUMENT thường trả content URI có provider grant. Persistable URI permission có thể giúp truy cập qua reboot khi use-case yêu cầu, nhưng document bị di chuyển/xóa hoặc provider đổi vẫn có thể không truy cập được. Với FieldNotes chỉ cần nhập bản sao vào note, thường nên **copy vào staging nội bộ có giới hạn trong lúc grant còn hiệu lực**, thay vì lưu original URI vô thời hạn.

## 10. Android: đọc content URI an toàn và giới hạn byte

Quy trình được khuyến nghị:

~~~text
Untrusted content URI
  -> scheme == content; current grant available?
  -> query metadata as HINT only
  -> open InputStream / descriptor
  -> copy at most MAX_BYTES into app-private quarantine
  -> close source and validate the staged bytes
  -> decode with supported parser under resource limits
  -> verify owner/session and user intent
  -> atomically attach to authorized note
  -> delete quarantine on reject/cancel/failure
~~~

### 10.1. Kotlin: staging có giới hạn dung lượng

~~~kotlin
import android.content.Context
import android.net.Uri
import java.io.File
import java.io.FileOutputStream
import java.io.IOException

private const val MAX_IMPORT_BYTES = 10L * 1024 * 1024

fun stageIncomingContent(
    context: Context,
    source: Uri
): File? {
    if (source.scheme != "content") return null

    val target = try {
        File.createTempFile(
            "incoming-", ".bin", context.cacheDir
        )
    } catch (_: IOException) {
        return null
    }

    return try {
        val input = context.contentResolver
            .openInputStream(source)
            ?: throw IOException("No stream")

        input.use { stream ->
            FileOutputStream(target).use { output ->
                val buffer = ByteArray(64 * 1024)
                var copied = 0L

                while (true) {
                    val read = stream.read(buffer)
                    if (read < 0) break
                    if (read == 0) {
                        throw IOException("No progress")
                    }
                    if (read.toLong() >
                        MAX_IMPORT_BYTES - copied) {
                        throw IOException("Limit reached")
                    }
                    copied += read
                    output.write(buffer, 0, read)
                }
            }
        }
        target
    } catch (_: IOException) {
        target.delete()
        null
    } catch (_: SecurityException) {
        target.delete()
        null
    }
}
~~~

Code trả **tệp staging chưa tin cậy**; **không** trả thành công nhập note. Thực tế cần thêm cancellation/timeouts, error telemetry an toàn, cleanup nếu process death, chống trùng import, kiểm khả dụng cache và parser type-specific. Chỉ chấp nhận MIME/extension đã được xác minh **sau** staging, trước khi commit dữ liệu người dùng. MAX_IMPORT_BYTES là **giới hạn nghiệp vụ giả định 10 MiB**, không là giới hạn Android.

### 10.2. Metadata chỉ là gợi ý

ContentResolver.getType(uri), OpenableColumns.DISPLAY_NAME và OpenableColumns.SIZE có thể null, không chính xác hoặc do provider khai báo sai. Dùng size metadata để **từ chối sớm** nếu vượt limit, nhưng vẫn cần **đếm bytes thực khi stream**; file size thực có thể lớn hơn số công bố.

### 10.3. ContentProvider không phải nơi kiểm soát được

Provider có thể:
- chậm, trả stream ngắt, throw SecurityException;
- trả MIME image/jpeg nhưng bytes PDF hoặc HTML;
- thay nội dung giữa query metadata và open stream;
- cung cấp tên file chứa slash, control chars, Unicode lookalikes;
- trả file rỗng hoặc nội dung malformed làm decoder crash.

Giải pháp: copy snapshot trong khu vực app-private/quarantine rồi kiểm **chính snapshot đó**; không xác thực metadata ở T1 rồi mở lại provider ở T2 và giả nội dung không đổi.

### 10.4. Không đọc cả tệp tùy ý vào RAM

Một provider có thể không khai size và stream rất lớn. Không gọi readBytes() trên stream bất kỳ nếu chưa giới hạn. Dùng chunks, byte counter, cancellation, thời gian tối đa, giới hạn số files và bộ lọc parser. Cần giám sát OOM, không tin một Content-Length hay file size khai báo.

### 10.5. Đừng suy ra path thiết bị từ content URI

Một code cố chuyển URI thành **/storage/emulated/0/...** có thể fail với cloud provider hoặc gây truy cập sai profile. URI là abstraction và permission grant; dùng API ContentResolver, không bypass sandbox/Scoped Storage bằng cách đoán path.

## 11. Android: FileProvider khi xuất tệp cho ứng dụng khác

Khi FieldNotes chia sẻ một tệp export, nên cấp **content URI** bằng **AndroidX FileProvider** với root hẹp, thay vì phát file:// hoặc absolute path. Đây là **chiều ngược lại** với nhập file: FieldNotes là provider và phải bảo vệ dữ liệu riêng của mình.

### 11.1. Manifest provider tham khảo

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.fieldnotes.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/share_paths" />
</provider>
~~~

~~~xml
<!-- res/xml/share_paths.xml -->
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path
        name="exports"
        path="exports/" />
</paths>
~~~

Authority trong ví dụ chỉ là placeholder; ứng dụng thực cần cấu hình unique đúng application ID và AndroidX version. **Không** chia sẻ toàn bộ internal files root hoặc tạo provider exported=true không có kiểm soát. Các ví dụ cần ghép vào Android project và build thực trước khi sử dụng.

### 11.2. Chia sẻ một file đã được phê duyệt

~~~kotlin
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareApprovedExport(
    context: Context,
    approvedFile: File
) {
    // approvedFile must already be a validated,
    // authorized export under the configured root.
    val uri = FileProvider.getUriForFile(
        context,
        "com.example.fieldnotes.fileprovider",
        approvedFile
    )
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    context.startActivity(
        Intent.createChooser(send, "Chia sẻ tài liệu")
    )
}
~~~

Code này minh họa **cách cấp read URI tạm**; approvedFile phải nằm dưới root cấu hình, có owner authorization, nội dung đúng MIME và user intent. Khi tích hợp cần kiểm Android versions, chooser/ClipData grants và exception nếu không có handler. Nếu chooser/recipient yêu cầu ClipData để grant URI permission nhất quán, bổ sung theo hướng dẫn nền tảng; **không** cấp WRITE/PREFIX grant chỉ để “chắc chạy”.

### 11.3. Phân biệt export với raw database

Không dùng FileProvider chia sẻ nguyên Room DB, token store, cache directory hoặc nội dung của USER-A khi USER-B active. Trước export, kiểm:
- người dùng hiện tại có quyền với note/tệp;
- export chỉ chứa fields đã duyệt;
- tệp staging ở exports/ có tên ngẫu nhiên, TTL ngắn;
- grant chỉ cho recipient đúng capability;
- tệp tạm bị cleanup, UI nói rõ nơi dữ liệu đi.

### 11.4. Không thể đảm bảo thu hồi bản sao đã nhận

Một khi recipient được quyền đọc và sao chép dữ liệu, **revokeUriPermission** hoặc hết grant chỉ ngăn đọc lần sau; không xóa bản đã được app ngoài lưu. Vì vậy **quyết định chia sẻ** là hành động nghiệp vụ cần xác nhận, không chỉ vấn đề API permission.

## 12. File validation: extension, MIME, magic bytes và parser

Bốn khái niệm cần tách:

| Tín hiệu | Ai có thể kiểm soát? | Có đủ để tin file? |
|---|---|---|
| Filename/extension | Provider hoặc người gửi | **Không** |
| Declared MIME/UTType | Provider/app ngoài | **Không** |
| Magic/header bytes | Nội dung file, cũng do attacker tạo | Không, chỉ là tín hiệu định dạng |
| Parser successful + bounded checks | App thư viện/decoder được cập nhật | Cần thiết nhưng không đủ cho mọi threat |
| Malware/file policy assessment | Security workflow khi cần | Theo use-case, không có bảo đảm tuyệt đối |

### 12.1. Quy trình an toàn nhiều lớp

1. Chỉ cho phép **file types** sản phẩm thực sự cần.
2. Kiểm tên và metadata sơ bộ, nhưng không dùng chúng làm bằng chứng nội dung.
3. Giới hạn **actual bytes** khi copy.
4. Kiểm signature/header và cấu trúc để chọn parser thích hợp.
5. Decode/parse bằng thư viện được bảo trì, có limit thời gian/chiều sâu/bộ nhớ.
6. Kiểm kích thước giải nén, pixel dimensions, page count, attachment count.
7. Sanitize/normalize output (ví dụ rasterize hoặc transcode ảnh) khi mục đích cho phép.
8. Lưu bản đã qua kiểm vào khu vực có owner, không thực thi như script/executable.
9. Backend thực hiện **validation và authorization riêng** khi nhận upload.

### 12.2. Polyglot và parser vulnerabilities

Một file có thể vừa mang header hợp lệ vừa chứa payload không mong đợi, hoặc kích hoạt lỗ hổng trong PDF/image parser. **Magic bytes đúng không đồng nghĩa file an toàn**. Cập nhật decoder, giới hạn tài nguyên, tách parser khỏi code đặc quyền khi có thể và không preview file bằng WebView/HTML engine nếu không có chính sách sandbox/URL handling.

### 12.3. Tên file và extension

Không lấy raw DISPLAY_NAME làm đường dẫn lưu file. Tạo tên server/local riêng ngẫu nhiên và lưu original display name như dữ liệu hiển thị đã escape/sanitize, giới hạn độ dài. Tránh Unicode normalization ambiguity, reserved names, control chars, path separators và duplicate collision. Không cho filename quyết định permission hoặc thư mục đích.

### 12.4. File rỗng và nội dung hỏng

Một tệp 0 B có thể hợp lệ cho loại text trống nhưng không hợp lệ cho ảnh/PDF; validation phải theo loại. Khi parser fail, đưa thông báo trung tính, **không log raw bytes hoặc file path chứa thông tin cá nhân**. Xóa staging/temp theo lifecycle; không biến file hỏng thành attachment đã commit.

### 12.5. Không thể bỏ qua kiểm backend

Nếu client đã validate ảnh rồi upload, server vẫn phải **kiểm size/type/content/owner/AV scanning nếu chính sách đòi hỏi**, vì attacker có thể gọi API không qua mobile client. “Client app chính thức đã kiểm” không là biện pháp bảo vệ cho endpoint public.

## 13. Archive, ZIP và tài liệu phức tạp: giới hạn giải nén

Tệp ZIP, EPUB, DOCX, một số định dạng media và các container tương tự có thể chứa nhiều mục con. **Kích thước file nén 1 MiB không chứng minh kích thước sau giải nén nhỏ**. Một file archive có thể chứa entries có path traversal, symlinks hoặc cấu trúc lồng nhau làm tiêu tốn CPU, RAM và disk.

### 13.1. Các lỗi cần kiểm

| Lỗi | Ví dụ | Phòng vệ |
|---|---|---|
| **ZIP slip** | Entry path ../../outside.txt | Chỉ cho relative paths sau canonical validation |
| **Absolute path** | /data/user/0/... | Reject |
| **Windows-style traversal** | ..\..\file hoặc drive prefix | Reject cả separators/drive semantics |
| **Symlink/hardlink** | Archive link trỏ ra ngoài root | Reject hoặc xử lý theo policy an toàn |
| **Decompression bomb** | 1 MiB zip → 10 GiB output | Giới hạn decompressed bytes/ratio/CPU |
| **Entry flood** | 100.000 files 0 B | Giới hạn entry count |
| **Nested archives** | ZIP trong ZIP nhiều tầng | Giới hạn nesting hoặc không giải nén sâu |
| **Duplicate paths** | Hai entries cùng tên/case collision | Reject hoặc deterministic conflict handling |
| **Special files** | Device node/permissions trong TAR | Không tạo kiểu file không được hỗ trợ |

### 13.2. Quy tắc canonical destination

Với mỗi entry, lấy tên do parser archive trả, bác bỏ absolute path và các thành phần cha. Xây đích dưới một thư mục **quarantine root do ứng dụng tạo**, canonicalize trên một hệ thống file thực, bảo đảm **đường dẫn sau chuẩn hóa vẫn ở trong root**, không chỉ so prefix string. Tránh symlink races và overwrite bằng file APIs an toàn; môi trường có nguy cơ cao cần kiểm các file descriptor/links theo OS và giới hạn quyền process.

### 13.3. Quota là nhiều chiều

Không chỉ kiểm total uncompressed bytes; cần thêm:
- số entries tối đa;
- uncompressed size mỗi entry;
- total output bytes;
- compression ratio/memory;
- nesting depth;
- wall-clock/CPU timeout;
- permissions/file types;
- giới hạn đồng thời nhiều imports.

Ví dụ **FieldNotes không cần nhập ZIP** nếu chỉ hỗ trợ JPG/PNG/PDF: cách an toàn nhất là **không nhận ZIP**. Chỉ triển khai archive parser khi feature thực sự cần.

### 13.4. Không giải nén trước khi kiểm tên

Nếu code extract toàn bộ archive vào cache rồi mới quét, path traversal đã có thể ghi đè dữ liệu. Entry validation cần **trước khi ghi bytes**, và quota phải kiểm tăng dần trong quá trình giải nén.

### 13.5. File định dạng phức tạp khác

PDF có embedded actions/links và parser/resource risks; image có pixel dimensions cực lớn; SVG/XML có external entities hoặc liên kết từ xa tùy parser; media decoder có rủi ro native code vulnerabilities. Tránh render untrusted HTML/SVG với WebView có JavaScript bridge/privileged context. Chỉ bật parser features cần dùng và cập nhật libraries.

## 14. TOCTOU, file staging và lưu vào business store

**Time-of-check/time-of-use (TOCTOU)** xảy ra khi app kiểm metadata/URI/file ở T1, rồi sử dụng lại nội dung khác tại T2. Content provider bên ngoài có thể đổi file hoặc ngừng cấp quyền trong khoảng này.

### 14.1. Một ví dụ lỗi

~~~text
T1: ContentResolver.getType(uri) returns image/jpeg.
T2: App stores original URI in note ATT-7.
T3: Other app changes content behind same URI.
T4: Background worker opens URI again and uploads bytes.
T5: Server receives content not validated at T1.
~~~

**Giải pháp:** copy bytes có giới hạn vào **quarantine thuộc app**, parse/chọn allowlisted output, hash/check chính xác bản snapshot đó, gắn owner/session generation, rồi tạo attachment record và upload từ bản đã kiểm. Không dựa vào metadata ở T1 nếu source có thể thay đổi.

### 14.2. File bytes và database transaction là hai tài nguyên

SQLite/Room/Core Data transaction không tự rollback file được copy/rename bên ngoài DB. Một flow robust:

~~~mermaid
flowchart TD
    U["Untrusted provider bytes"] --> Q["Quarantine and byte quota"]
    Q --> V{"Format / content checks?"}
    V -- "No" --> X["Delete/quarantine with safe error"]
    V -- "Yes" --> O{"Same owner/session + authz?"}
    O -- "No" --> X
    O -- "Yes" --> S["Stage final file under app control"]
    S --> D["DB transaction: attachment + outbox"]
    D --> C{"Commit success?"}
    C -- "Yes" --> R["Reconcile staged file + durable record"]
    C -- "No" --> X
~~~

Trong triển khai thật, thứ tự rename/DB commit cần **recovery protocol có thể lặp lại**: nếu app bị kill giữa hai bước, có thể còn file mồ côi hoặc row trỏ tới file chưa sẵn. Dùng staging state, startup reconciliation, hash/size verification và idempotency; không tuyên bố có distributed atomic transaction giữa filesystem và DB.

### 14.3. Owner scope quan trọng hơn tên file

Tệp của USER-A không được attach vào phiếu USER-B vì một callback chậm. Với nguồn chia sẻ ngoài, lưu immutable intendedNoteId, account generation, request nonce và kiểm lại trước DB commit. Nếu session bị thay, dừng/quarantine chờ user A xác thực lại theo policy; **không dùng token B để upload ATT-7 của A**.

### 14.4. Không tin file path ngoài sandbox

Nếu partner app gửi absolute path hoặc file://, không tự mở path bằng quyền của FieldNotes để giúp partner vượt sandbox. Trên Android dùng content URI với grant; trên iOS dùng document provider/security-scoped URL; hỗ trợ file:// từ bên ngoài chỉ khi có cơ chế nền tảng hợp lệ và allowlisted contract được phân tích kỹ.

### 14.5. Hậu kiểm khi khởi động lại

Process death có thể xảy ra khi file đang copy hoặc sau khi DB commit. Test:
- không có attachment business record nếu validation chưa hoàn tất;
- file staging quá hạn được dọn;
- committed attachment vẫn đọc được;
- outbox retry upload đúng bytes/owner;
- content URI grant đã hết không làm mất bản đã import;
- không hiển thị “Đã lưu” khi actual persistence fail.

## 15. iOS: Universal Links là verified routing, không phải authentication

Trên iOS, Universal Links liên kết HTTPS domain và app bằng **Associated Domains entitlement** cùng file **apple-app-site-association (AASA)** của website. Hệ thống gửi một **NSUserActivity** với type browsing web; **webpageURL** chứa URL cần xử lý. Đây là cơ chế mở đúng app cho domain hợp lệ, không xác nhận link parameters/record ownership.

### 15.1. Thiết lập ở mức cấu hình

Ứng dụng khai Associated Domains với entry **applinks:fieldnotes.example** trong signing entitlement; website phục vụ file AASA tại đường dẫn được Apple hỗ trợ, với đúng Team ID + Bundle ID và route rules. Build signing và CDN/caching ảnh hưởng verification. Không giả Universal Link hoạt động trên tất cả tình huống: Safari có hành vi giữ link cùng domain trong browser theo user intent.

### 15.2. Một link hợp lệ vẫn có thể độc hại

~~~text
Valid associated host:
  https://fieldnotes.example/notes/N-102

But still untrusted:
  /notes/N-102?delete=true
  /notes/N-102?owner=USER-A
  /notes/N-102?token=...
  /notes/%2E%2E/secrets
  /notes/N-102/../../admin
~~~

Domain association không ngăn website hoặc người khác gửi một URL với query hoặc path bất thường. Apple khuyến nghị **validate URL parameters và tránh hành động làm hại dữ liệu trực tiếp từ Universal Link**. Không tự mở màn hình xóa/đổi quyền khi link được tap.

### 15.3. Phân biệt Universal Links và custom schemes

- **Universal Links:** HTTPS, liên kết domain bằng AASA/entitlement; thích hợp cho link mở nội dung đã công bố.
- **Custom URL scheme:** app đăng ký scheme như fieldnotes-demo://, có nguy cơ trùng scheme/hijacking vì không tương đương verified domain association.
- **OAuth callback:** nên theo flow native authorization có PKCE/state và redirect URI được đăng ký; không chọn custom scheme rồi tin callback vì scheme có tên giống app.

Không dùng Universal Link như API authorization. Dù hệ điều hành mở FieldNotes đúng, backend vẫn phải xác minh session/tenant trên N-102.

### 15.4. Scene lifecycle

Universal Links có thể tới qua app/scene delegate hoặc SwiftUI activity handler tùy kiến trúc; custom URL có thể qua scene openURL contexts hoặc onOpenURL. Tất cả handlers phải gọi cùng **pure route validator**, rồi coordinator kiểm **session generation và authorization**. Tránh một đường xử lý trong cold start có guard còn một đường foreground thiếu guard.

### 15.5. Không lưu raw pending link lâu dài

Nếu app chưa đăng nhập, có thể giữ route ID đã kiểm shape trong một pending navigation có **TTL + account binding policy**, nhưng không giữ raw URL chứa code/token lâu hoặc tự mở sau khi USER-B login. Với login callbacks dùng state/PKCE pending authorization request và consume một lần, không xử lý như note-detail route.

## 16. Swift: parse Universal Link theo contract

Với route giả định chỉ cho **https://fieldnotes.example/notes/N-102**, ví dụ Swift dùng URLComponents, kiểm scheme/host/userinfo/port/query/fragment và **percentEncodedPath** trước khi tạo domain command.

~~~swift
import Foundation

enum ExternalRoute: Equatable {
    case openNote(String)
}

private let notePathPattern =
    try! NSRegularExpression(
        pattern: "^/notes/(N-[0-9]{1,6})$"
    )

func parseExternalNoteURL(_ url: URL) -> ExternalRoute? {
    guard let c = URLComponents(
        url: url, resolvingAgainstBaseURL: false
    ) else { return nil }

    guard c.scheme == "https",
          c.host == "fieldnotes.example",
          c.user == nil,
          c.password == nil,
          c.port == nil,
          c.query == nil,
          c.fragment == nil else { return nil }

    let path = c.percentEncodedPath
    let full = NSRange(path.startIndex..<path.endIndex, in: path)
    guard let match = notePathPattern.firstMatch(
        in: path, options: [], range: full
    ), let range = Range(match.range(at: 1), in: path)
    else { return nil }

    return .openNote(String(path[range]))
}
~~~

**Code minh họa:** regular expression là hằng số được xây một lần; try! ở đây chỉ cho fixed pattern đã biết hợp lệ, không được dùng với regex từ input. Một production parser có thể tránh try! bằng compile-time static validator hoặc error path. Hãy kiểm actual Foundation URLComponents behavior trên iOS deployment target, IDNA/Unicode normalization và URL variants; **không decode percentEncodedPath một lần nữa để thử chấp nhận link**.

### 16.1. Nhận NSUserActivity

~~~swift
import Foundation

func routeFromUniversalActivity(
    _ activity: NSUserActivity
) -> ExternalRoute? {
    guard activity.activityType ==
            NSUserActivityTypeBrowsingWeb,
          let url = activity.webpageURL else {
        return nil
    }
    return parseExternalNoteURL(url)
}
~~~

Hàm trên chỉ parse. App/Scene/SwiftUI coordinator phải kiểm user session và quyền xem note trước khi mở; nếu response bất đồng bộ tới sau logout/account switch, drop. SwiftUI có thể dùng onContinueUserActivity cho browsingWeb và onOpenURL cho URL schemes tùy kiến trúc, nhưng không cho custom scheme bypass parser và authz.

### 16.2. Không trust link dựa trên referrer

NSUserActivity/referrer và navigation source không tự chứng thực ai gửi link. Không dùng referrer domain làm quyền admin hoặc bỏ qua ACL. Universal Link có thể được chia sẻ qua nhiều ứng dụng và sửa tham số bởi người khác.

### 16.3. Test domain và object-level permissions riêng

- Test AASA/entitlement dùng đúng release Team ID/Bundle ID, trên device/iOS versions mục tiêu.
- Test URL parser bằng invalid schemes/hosts/ports/path encodings/extra query.
- Test USER-A có quyền N-102 vs USER-B bị từ chối **trên API**.
- Test stale cache sau logout/B login không hiện ATT-7 dù trong 100 ms.
- Test link tới deleted/revoked note hiển thị lỗi trung tính.
- Test cross-scene, cold start, foreground callback và offline reconnect cùng logic.

### 16.4. Universal Link fallback không là lỗi bảo mật tự động

Nếu Safari mở link thay vì app khi verification hoặc user selection khác, cần fallback website an toàn và không rò token trong URL. Không ép user tắt security setting hoặc bỏ qua xác minh domain chỉ để tăng tỷ lệ “mở app thành công”.

## 17. iOS UIDocumentPicker: chọn tệp khác sandbox

**UIDocumentPickerViewController** cho phép user chọn document từ Files/iCloud và các file providers được hỗ trợ. Có thể import bản sao hoặc open file in place; cách cấp quyền và vòng đời URL khác nhau. **Người dùng chọn tệp** là consent mở nội dung, nhưng không xác nhận định dạng thực, độ an toàn của parser hoặc quyền attach vào note khác account.

### 17.1. Chọn đúng UTType và mục đích

~~~swift
import UIKit
import UniformTypeIdentifiers

func makeDocumentPicker() -> UIDocumentPickerViewController {
    let picker = UIDocumentPickerViewController(
        forOpeningContentTypes: [.jpeg, .png, .pdf],
        asCopy: true
    )
    picker.allowsMultipleSelection = false
    return picker
}
~~~

Code minh họa dùng UIKit trên deployment target hỗ trợ initializer này; cần đặt **delegate/presentation** trong app thật. Chọn .jpeg/.png/.pdf giới hạn UI picker, **không được xem type hint do provider cấp là xác minh bytes**. Với asCopy=true, system tạo bản sao phục vụ app; vẫn phải áp byte/type/content quotas trước business commit.

### 17.2. Open-in-place và security-scoped resources

Khi mở tài liệu ngoài sandbox theo cơ chế security-scoped URL, cần gọi **startAccessingSecurityScopedResource**, kết thúc bằng **stopAccessingSecurityScopedResource** và dùng **NSFileCoordinator** để đọc/ghi tài liệu do provider quản lý. Không giả mọi URL từ file picker đều có cùng cách cấp quyền (import-as-copy khác open-in-place).

~~~swift
import Foundation

func readExternalDocumentWithScope(_ url: URL) {
    guard url.startAccessingSecurityScopedResource() else {
        // Deny/fallback according to the chosen picker mode.
        return
    }
    defer { url.stopAccessingSecurityScopedResource() }

    var error: NSError?
    let coordinator = NSFileCoordinator()
    coordinator.coordinate(
        readingItemAt: url,
        options: [],
        error: &error
    ) { readableURL in
        // Stage a bounded copy of readableURL inside the
        // coordinator callback. Do not store this raw URL
        // as a durable business attachment reference.
    }
}
~~~

Đây là **skeleton riêng cho open-in-place external URL**, không dùng nguyên cho mọi URL asCopy. Handler thực cần báo lỗi coordination, giới hạn dung lượng và cleanup. Không giữ security scope mở vô thời hạn hoặc gọi stop trước khi đọc xong. Nếu sử dụng **UIDocument** có cơ chế phối hợp/quản lý scope riêng, làm theo contract của lớp đó.

### 17.3. Security-scoped bookmark không chứng minh file không đổi

Bookmark giúp khôi phục quyền truy cập file được cấp cho user ở một số flow, nhưng tài liệu có thể bị move/delete/revoke; nội dung có thể thay. Khi nghiệp vụ cần giữ bản đính kèm cố định, nên nhập snapshot vào storage của FieldNotes sau validation, thay vì dựa vào URL được bookmark khi user chuyển account hoặc provider offline.

### 17.4. iCloud/file provider có thể chậm

Một file có thể phải tải xuống từ cloud, trả lỗi do offline hoặc bị cancel. UI cần trạng thái **Importing/Failed/Completed** rõ, có cancellation và không tự đánh SavedLocally trước khi bytes đã staged/validated và metadata commit. File provider lỗi không phải giấy phép retry với quyền rộng hơn.

### 17.5. Không cho provider filename điều khiển đường lưu

Dùng UUID hoặc random file name và app-private quarantine directory; original file name chỉ làm **label đã escape**, không nối vào URL path để quyết định destination. Kiểm Unicode, control characters, suffix spoofing và collisions.

## 18. NSItemProvider: share sheet, drag-and-drop, ảnh và tệp tạm

**NSItemProvider** chuyển dữ liệu có loại UTI/UTType từ app ngoài cho app hoặc extension. Provider có thể công bố nhiều type representations, nhưng **mỗi representation vẫn là dữ liệu do bên ngoài kiểm soát**.

### 18.1. Cách lựa chọn representation

1. Đặt danh sách UTType được feature hỗ trợ; không tin file extension.
2. Kiểm provider có representation tương ứng, nhưng không coi kết quả conformance là nội dung đã được parse.
3. Chọn loadDataRepresentation/loadFileRepresentation theo kích thước/use-case.
4. Nếu load file representation, xử lý lifecycle của temp URL **bên trong callback**.
5. Copy có hạn mức hoặc decode/validate có hạn mức; không giữ raw temp URL rồi dùng sau.
6. Gắn intended account/note và kiểm lại trước commit.
7. Thất bại/cancel cần cleanup, không tạo attachment 0 B hoặc thông báo SavedLocally giả.

### 18.2. File representation bị xóa sau callback

Với **loadFileRepresentation(forTypeIdentifier:completionHandler:)**, Apple mô tả tệp tạm do hệ thống tạo có thể được xóa **khi completion handler trả về**. Vì vậy code sau là sai:

~~~text
WRONG:
  provider.loadFileRepresentation { url, error in
      pendingURL = url
  }
  // Later: open pendingURL after callback returns.

BETTER:
  provider.loadFileRepresentation { url, error in
      // Before returning:
      // validate limits and copy to app-controlled staging,
      // then hand off the staged file reference.
  }
~~~

Không gọi closure ngay khi load xong nghĩa là file an toàn: vẫn phải kiểm **byte size, content signature, decoder/parser và business authorization**. Tránh dùng FileManager.copyItem không giới hạn nếu provider có thể tạo file lớn; dùng bounded copy.

### 18.3. Share extension và App Groups

Share extension chạy khác lifecycle với host app. Nếu phải truyền tệp từ extension sang FieldNotes, App Group container cần access control/data format/TTL riêng, staging state và giao thức bàn giao idempotent. Không tự dùng shared UserDefaults/queue để truyền toàn bộ customer content qua raw URL strings. Khi app chính mở sau đó, **validate lại** file và quyền owner trước commit.

### 18.4. Drag and drop không làm thay đổi trust model

Một drag-and-drop từ app ngoài cũng có thể mang text, URL, image hoặc custom representation. Không tách một đường UI “thao tác tự nhiên” được phép bỏ validation. Mọi source cùng gọi một validated importer có quota và typed result.

### 18.5. Đừng decode trên main thread với payload chưa bounded

Một ảnh khổng lồ có thể gây memory spike và treo UI. Kích thước file nhỏ không bảo đảm pixel count nhỏ. Hãy hạn chế **decoded dimensions/pixels**, dùng parser có bản vá, thực hiện tác vụ nặng ngoài main thread theo cơ chế concurrency đúng, và hỗ trợ cancel/time budget.

## 19. URL callbacks từ trình duyệt và ứng dụng khác

Một callback có thể chứa **code/state**, một Intent result có thể chứa status/URI, một payment application trả transaction ID. Tất cả là untrusted cho đến khi khớp **request đang pending, đúng loại kết quả, đúng origin/capability và trạng thái server**.

### 19.1. Không tin chuỗi success

~~~text
externalResult = {
  "status": "success",
  "noteId": "N-102",
  "approved": true
}
~~~

Kết quả như trên **không** đủ để FieldNotes tự chuyển owner, xác nhận thanh toán, đánh dấu attachment đã kiểm hay cho USER-B mở N-102. Chỉ server/backend hoặc platform verification protocol tương ứng mới có quyền xác nhận operation với credentials/binding phù hợp.

### 19.2. Giao thức request-response an toàn

~~~mermaid
sequenceDiagram
    participant A as FieldNotes app
    participant X as External app / browser
    participant B as Trusted backend
    A->>A: Create pending request + random state
    A->>X: Launch with minimal allowed parameters
    X-->>A: Return callback / data (untrusted)
    A->>A: Validate shape + pending state + single-use
    A->>B: Verify result with authorized account
    B-->>A: Verified decision
    A->>A: Recheck session generation
    A-->>A: Apply allowed domain operation
~~~

Nếu callback tới khi app không có pending request, hoặc state đã consumed/expired, **reject**. Chống replay và duplicate callbacks bằng state machine có lưu bền đúng mức cần thiết; không dùng result extras từ app ngoài như nguồn quyền cuối cùng.

### 19.3. Không dựa vào source app display name

Tên app, icon, package string do input cung cấp, UI label hoặc referrer không chứng thực nguồn. Khi partner integration yêu cầu xác thực app, dùng platform identity/signature verification/API permission đúng loại, và **server-side signature/transaction verification** khi business contract yêu cầu. Không cho app “thanh toán thành công” chỉ vì caller trùng tên thương mại.

### 19.4. Quyền hạn tối thiểu cho external launch

Không truyền token và file riêng tư trong deep link URI nếu có lựa chọn secure IPC/authorized server exchange. Khi phát Intent, chọn đúng action/type/capability và flags; khi gọi UIApplication.open ở iOS, không giả callback “open succeeded” đồng nghĩa đối tác đã thực hiện nghiệp vụ xong. Tránh log full URL có authorization code.

### 19.5. Session và device state thay đổi khi người dùng ra ngoài

Khi ra browser/app khác, FieldNotes có thể bị backgrounded, process killed, người dùng logout hoặc token hết hạn. Khi quay lại, load **fresh pending transaction** theo state và current session; không dựa vào singleton in-memory vĩnh viễn, không đồng ý lệnh cũ sau account switch.

## 20. OAuth native-app redirects: PKCE, state, nonce và browser an toàn

Khi ứng dụng di động đăng nhập qua nhà cung cấp OAuth/OIDC, **không tự chế giao thức bằng một callback chứa userId/token**. Với native apps, RFC 8252 khuyến nghị dùng **external user-agent** và **PKCE**, tránh dùng embedded WebView làm nơi thu password của nhà cung cấp.

### 20.1. Các vai trò xác minh

| Thành phần | Vai trò | Không thay thế |
|---|---|---|
| External browser/authorized session | Đăng nhập tại authorization server | Không xác nhận note ACL |
| Redirect URI | Đưa code/state về ứng dụng | Không tự xác minh callback |
| state | Bind authorization response vào pending request, chống CSRF/mix-up theo thiết kế | Không phải proof user identity |
| PKCE verifier/challenge | Ràng buộc authorization code exchange với native client đã bắt đầu flow | Không phải user permission |
| OIDC nonce (nếu dùng ID token) | Ràng buộc ID token vào auth request | Không thay token signature/audience/issuer checks |
| Token exchange | Server xác nhận code và phát token theo quy trình | Không bảo đảm owner của N-102 |
| Backend object ACL | Authorize từng note/attachment | Không thể được bypass bằng đăng nhập thành công |

### 20.2. Android và iOS

- Android có thể dùng **Custom Tabs/external browser**, verified HTTPS redirect App Links khi được hỗ trợ và client library tuân RFC 8252.
- iOS có **ASWebAuthenticationSession** và Universal Links hoặc registered redirect scheme theo SDK/protocol; tránh WebView giả form login.
- Với **custom URI scheme**, có khả năng app khác đăng ký cùng scheme; **PKCE/state** rất quan trọng và code không được gửi nhầm cho một flow không pending.
- Dù verified link/scheme trả về đúng app, vẫn phải kiểm **exact redirect URI**, params, state, replay expiry và exchange bảo mật.

### 20.3. Không nhúng secrets vào ứng dụng

Mobile app là **public client**; không thể giữ client secret theo nghĩa confidential backend secret. Không hardcode server credentials để kiểm callback. Khi có backend làm confidential client, backend tự giữ secrets phù hợp và ràng buộc session với transaction; client không cần nhận raw private credentials.

### 20.4. Tránh token trong query/log

Authorization codes thường ngắn hạn nhưng vẫn là dữ liệu nhạy cảm; không log redirect URL/raw query, không đưa vào crash breadcrumb, analytics, deep link history hoặc pasteboard. Có thể log fixed category **AUTH_CALLBACK_ACCEPTED/REJECTED** với reason enum và opaque attempt ID, không log code/state/verifier.

### 20.5. Authentication không cho phép auto-action

Sau OAuth thành công, ứng dụng vẫn phải kiểm note ownership. Không tự chạy lại một pending route/action từ trước login nếu tài khoản mới khác hoặc route đã quá TTL. Đối với delete/share/change account role, hiển thị bước confirm và server-side authorization/CSRF controls theo product.

### 20.6. Lỗi callback

- Missing/wrong/expired state → reject.
- Duplicate state → reject after first consumption.
- Redirect host/scheme/path không đúng → reject.
- Authorization error từ provider → hiện lỗi trung tính, không log raw params.
- Auth app/browser bị cancel → không tự tạo session.
- Backend token exchange fail → không gắn user authenticated.
- Session changed during exchange → cancel/discard result.
- Multiple pending authorization requests → bind state/PKCE riêng, không trộn.

## 21. Session, quyền sở hữu và trạng thái nền: bảo vệ sau khi parse

Không ít lỗi bảo mật xảy ra **sau khi URL và file đã hợp lệ về cú pháp**. Ví dụ một deep link N-102 được parse đúng, nhưng app giữ ảnh cache USER-A và hiển thị cho USER-B trước khi server trả 403.

### 21.1. Định nghĩa hai lần kiểm quyền

1. **Khi nhận input:** xác định account/tenant hiện hành, mục đích, route/file policy và quyền của user.
2. **Ngay trước side effect:** kiểm lại account/session generation, note ownership và business preconditions, đặc biệt sau API request, file decoding, upload hoặc dialog chờ.

Nếu session thay đổi ở giữa, **invalidate pending work**, không tự “chuyển” route/attachment sang account hiện tại khác.

### 21.2. Cache cũng là một trust boundary

Backend có thể deny đúng nhưng UI vẫn lộ cached thumbnail ATT-7. Cache cần **partition theo account/tenant**, reset các observers và in-flight tasks khi logout, không render dữ liệu trước khi xác nhận owner. Kiểm cả **một frame transient flash** chứ không chỉ screenshot trạng thái cuối.

### 21.3. Pending navigation và TTL

Một app có thể giữ route từ lúc chưa đăng nhập để tiếp tục sau login. Chỉ giữ **canonical route đã parse**, có expiry, intended account policy và source classification; không giữ raw OAuth code hoặc link query. Nếu người dùng đổi tài khoản, cần user action rõ hoặc drop route. TTL **không** thay kiểm quyền khi resume.

### 21.4. Offline import và background upload

File nhập cho USER-A có thể được stage offline rồi WorkManager/BGTask chạy khi USER-B đã đăng nhập. File record/outbox phải giữ **ownerAccount/tenant + operation identity**; worker chỉ dùng credentials thuộc owner và được backend kiểm authorization. Không chuyển file A thành B vì “current auth token” đã đổi.

### 21.5. Chống double tap/replay

Một link có thể bị bấm nhiều lần, app nhận duplicate ACTION_VIEW, share callback bị gửi lại hoặc provider trả data sau timeout. Với side effects, dùng **idempotency operation ID, one-time state, DB transaction và backend authorization**. Không để cùng một file import tạo hai phiếu chỉ vì callback lặp nếu business contract yêu cầu một lần.

### 21.6. Không dùng client-only ACL làm rào cuối

Một route có thể bị attacker gọi thẳng API dù ứng dụng không render nút. Server phải kiểm **user/resource/object-level authorization** cho mọi GET/POST/PUT/DELETE và attachment operations. Client-side checks bảo vệ UX, cache, races; chúng không thay server enforcement.

## 22. WebView, JavaScript bridge, pasteboard và nội dung hiển thị

Một URL hoặc file đã vào app đôi khi lại được đưa vào **WebView, HTML renderer, markdown viewer, image viewer hoặc clipboard**. Đây là một **trust boundary thứ hai**: dữ liệu đầu vào có thể trở thành code hoặc điều hướng có quyền cao hơn.

### 22.1. Không nạp URL bất kỳ vào privileged WebView

- Chỉ cho phép scheme/host cần thiết; reject javascript:, file:, data: và non-HTTPS theo policy.
- Không tự bật JavaScript hoặc **addJavascriptInterface** cho untrusted page.
- Không gắn cookies/session token của app vào bất kỳ domain mà link yêu cầu.
- Kiểm redirects và navigation ở **mọi bước**, không chỉ URL ban đầu.
- Không cho file URL quyền đọc file khác hoặc cross-origin rộng nếu feature không cần.
- Tránh load user-controlled HTML cùng origin/privileged bridge với nội dung nội bộ.

### 22.2. Android WebView và iOS WKWebView khác APIs, giống boundary

Android nên thiết kế WebViewClient/network request policy với URL allowlist, giảm privileges và vô hiệu tính năng không dùng. iOS WKNavigationDelegate/WKScriptMessageHandler cần policy cho navigation và messages từ web content, không tin message body hay source frame tự khai. **Browser authentication** nên dùng external user-agent/ASWebAuthenticationSession hoặc native library theo RFC, không tự xây form OAuth trong WebView.

### 22.3. Escaping theo output context

Một string import từ share text có thể chứa HTML markup, markdown links, SQL-like characters hoặc Unicode bidi controls. Không dùng “sanitize một lần cho mọi thứ”. Khi hiển thị:
- UI TextView/SwiftUI Text: render như text theo API an toàn.
- HTML template: context-aware HTML escaping; CSP/sandbox khi phù hợp.
- SQL: parameterized queries, không nối text vào SQL.
- URL building: encode từng query/path component đúng chỗ.
- Logs: chỉ known event codes, không dump raw external text.

### 22.4. Pasteboard/clipboard

Một external app có thể đặt URI/text chứa token, note IDs hoặc liên kết độc hại vào clipboard. Không tự đọc clipboard liên tục và kích hoạt hành động; cần user gesture, parse theo cùng contract và tôn trọng quyền riêng tư/paste notification behavior của iOS/Android. Nếu copy link ra clipboard, không chứa server credentials hoặc sensitive secrets ngoài policy.

### 22.5. Notifications và widgets

Notification data/userInfo, Android PendingIntent extras hoặc iOS widget URLs có thể bị stale hoặc tự tạo. Chúng chỉ nên chứa **route identifiers đã kiểm** và không bypass authz. Nếu app restart từ notification, vẫn xác thực session/owner trước khi mở nội dung; không hiển thị preview cũ của USER-A trong phiên USER-B.

## 23. Lỗi và logging: chặn mà không để lộ dữ liệu đầu vào

Một parser an toàn nên trả **typed result**, không crash và không in toàn bộ malicious input.

### 23.1. Kết quả phân loại

~~~text
Accepted:
  OPEN_NOTE_ROUTE_VALID
  IMPORT_STAGED
  EXTERNAL_CALLBACK_MATCHED

Rejected:
  INVALID_SCHEME
  INVALID_HOST
  INVALID_PATH_SHAPE
  UNEXPECTED_QUERY
  URI_PERMISSION_DENIED
  IMPORT_TOO_LARGE
  FILE_FORMAT_MISMATCH
  MALFORMED_CONTENT
  SESSION_EXPIRED
  ACCOUNT_SCOPE_CHANGED
  AUTHORIZATION_DENIED
  CALLBACK_REPLAYED
~~~

Đây là **error taxonomy cho bài**, không là API chính thức. UI có thể hiển thị lỗi trung tính; logs chỉ giữ error enum, app build và short-lived trace alias nếu purpose hợp lệ. Không log raw URL có authorization code, file path với tên khách, binary header hoặc full Intent extras.

### 23.2. Phân biệt phản hồi người dùng và chi tiết kỹ thuật

| Tình huống | UI thông báo | Nội bộ chẩn đoán |
|---|---|---|
| Deep link N-102 không thuộc B | Không thể mở tài liệu | AUTHORIZATION_DENIED |
| Link sai cấu trúc | Liên kết không hợp lệ | INVALID_PATH_SHAPE |
| File > giới hạn | Tệp vượt giới hạn nhập | IMPORT_TOO_LARGE |
| File JPEG giả PDF | Tệp không được hỗ trợ | FILE_FORMAT_MISMATCH |
| Provider bị thu hồi quyền | Không thể đọc tệp này | URI_PERMISSION_DENIED |
| OAuth state không khớp | Đăng nhập chưa hoàn tất | CALLBACK_STATE_MISMATCH |
| Logout khi đang import | Thao tác đã hủy | ACCOUNT_SCOPE_CHANGED |

Không tiết lộ note của A **có tồn tại hay không** cho B nếu điều đó đã là dữ liệu riêng tư. Tránh echo một URI attacker cung cấp vào Snackbar/toast hoặc notification khiến user nhìn nhầm.

### 23.3. Tách product failure và security refusal

Một link bị reject đúng policy là **expected defense**, không phải crash. Test “malicious URL rejected” được tính PASS cho security, không làm toàn bộ app bị đánh Product FAIL. Nhưng nếu app chấp nhận link và mở sai tenant, đó là product/security FAIL dù UI sau đó thông báo “không có quyền”.

### 23.4. Không lưu blob nguy hiểm để gửi support

Support bundle không mặc định chứa file độc hại, raw URL/token hoặc ContentProvider data. Nếu security investigation cần giữ artifact, dùng isolated/quarantine access, retention và approval, không đưa vào issue chung. Thậm chí filename có thể chứa payload log injection.

### 23.5. Không tự thêm escape/decoding đến khi có route khớp

Nếu parser đầu reject %2F hoặc %2E, đừng fallback giải mã lặp đến lúc một regex đơn giản chấp nhận được. **Một canonicalization policy duy nhất** áp dụng trên mọi entry point tránh inconsistency; việc cố “cứu” link có thể mở rào traversal.

## 24. Thiết kế test theo tầng, không chỉ test happy path

### 24.1. Các tầng kiểm thử cần bổ sung cho nhau

| Tầng | Có thể chứng minh | Chưa thể chứng minh |
|---|---|---|
| Pure URL parser tests | Scheme/host/path/query/duplicate rejection | Android/iOS domain verification |
| Android instrumented tests | Actual Intent dispatch, grants, Activity lifecycle | Backend ACL khi API bị gọi riêng |
| iOS XCTest/device tests | NSUserActivity/scene/picker behavior | File parser mọi payload độc hại |
| File importer unit/integration | Quota, staging, malformed content handling | Third-party provider mọi OS/version |
| API authorization tests | USER-B không được đọc N-102 | Client cache không flash ATT-7 |
| End-to-end tests | Account switch và UI/DB/server phối hợp | Không có mọi lỗ hổng zero-day |
| Security fuzzing | Nhiều inputs bất thường, parser resilience | Business authz không bị bỏ qua |
| CI/privacy audit | Logs/artifacts không lộ fixture canary | Không có mọi loại PII production |

### 24.2. Fixture phải do test kiểm soát

Sử dụng:
- domains giả (fieldnotes.example) với test routing phù hợp;
- USER-A/USER-B thuộc tenant khác;
- note N-102 và ATT-7 chỉ là records synthetic;
- ContentProvider test do nhóm kiểm soát (tạo MIME sai, stream lớn, lỗi giữa chừng);
- file PNG/PDF/ZIP/HTML là fixtures vô hại mô phỏng lỗi;
- OAuth provider sandbox với state/PKCE test values;
- test devices/simulators riêng, không dùng nội dung khách hàng thật.

### 24.3. Negative tests cho file không cần payload khai thác thật

Có thể tạo **ZIP entry path tên ../outside.txt trong archive giả không chứa dữ liệu độc hại**, file tự khai size sai, PNG header thiếu, document metadata mismatch hoặc stream throw. Không cần nhúng malware thật hoặc cung cấp payload exploitation để chứng minh importer từ chối định dạng nguy hiểm.

### 24.4. Race và permission tests

Mô phỏng provider grant bị thu hồi, callback tới muộn, user đổi account khi copy, process bị kill sau staging và sau DB commit. Quan sát file staging, DB attachment, pending outbox, owner scope và UI, không chỉ assert một Toast.

### 24.5. Report PASS dựa trên observed evidence

Mỗi case có build hash, OS/API, steps, expected/observed, outcome (PASS/FAIL/BLOCKED/NOT_RUN), screenshot/log/DB/API evidence khi phù hợp, security classification và owner. Một tài liệu chứa code mẫu **không phải** report test đã chạy; nếu chưa có execution, giữ NOT_RUN.

### 24.6. Release gate không dùng coverage để bù P0

Một lần USER-B thấy ATT-7 của USER-A, một nested Intent bypass internal editor, hoặc một OAuth callback state mismatch bị chấp nhận là P0 theo policy giả định; không lấy nhiều happy-path PASS để bù. **Kiểm mọi đường vào** (cold start, background, foreground, extension, redirect) trước khi quyết định GO.

## 25. Ma trận 60 tình huống kiểm thử đầu vào Android, iOS và nghiệp vụ

Bảng là **test plan**, không phải báo cáo đã chạy. Mỗi case cần **build, OS, entry point, fake fixture, input, expected, observed, outcome và evidence**. Với các ca security có file, dùng fixture an toàn/được kiểm soát, không dùng malware thật hoặc credentials của khách hàng. Một case “input bị reject” chỉ PASS khi kiểm được **không có side effect, không lộ cache và không tạo attachment ngoài ý muốn**.

### 25.1. Android — 20 ca

| ID | Đầu vào và rủi ro | Expected |
|---|---|---|
| **A01** | ACTION_VIEW HTTPS chính xác /notes/N-102, USER-A | Parse đúng; backend kiểm quyền; cho xem nếu authz PASS |
| **A02** | Host fieldnotes.example.attacker.invalid | Từ chối host; không navigation |
| **A03** | Userinfo dạng fieldnotes.example@attacker.invalid | Từ chối authority; không token leak |
| **A04** | Nondefault port hoặc HTTP scheme | Từ chối theo strict route contract |
| **A05** | Path có encoded slash/dot hoặc extra segment | Từ chối, không decode lại |
| **A06** | Query trùng note/action hoặc action=delete | Từ chối; không side effect |
| **A07** | App Links assetlinks.json sai cert | Verification fail/fallback an toàn; app vẫn có parser guard |
| **A08** | Android 14 path rule khác Android 15 | App-level route validation không tự mở extra path |
| **A09** | InternalNoteEditorActivity exported=false | External explicit launch bị chặn theo OS, không bypass |
| **A10** | Exported Activity nhận EXTRA_IS_ADMIN=true | Không tin extra, authorization vẫn yêu cầu |
| **A11** | Nested Intent có grant flags và internal target | Không forward; không cấp WRITE/PREFIX trái phép |
| **A12** | Parcelable không đúng type hoặc unmarshalling throw | Reject có kiểm soát, không crash app |
| **A13** | ACTION_SEND content URI thuộc provider độc lập | Chỉ mở bằng grant và ContentResolver |
| **A14** | MIME image/jpeg nhưng bytes là PDF | Reject mismatch; không tạo attachment |
| **A15** | Provider khai size nhỏ nhưng stream vượt limit | Abort sau byte quota; xóa staging |
| **A16** | Provider thu hồi quyền giữa lúc copy | Handle SecurityException, không ghi SavedLocally |
| **A17** | FileProvider export ngoài configured roots | Không cấp access; không rò DB/cache |
| **A18** | FileProvider chia sẻ chỉ READ grant | Recipient không có WRITE grant |
| **A19** | USER-A chọn file, logout/B login trước commit | Không gắn file A vào note B |
| **A20** | App crash giữa file staging và DB transaction | Recovery không mất existing note/không để dangling record |

### 25.2. iOS/iPadOS — 20 ca

| ID | Đầu vào và rủi ro | Expected |
|---|---|---|
| **I01** | Universal Link canonical của USER-A | NSUserActivity parse, backend authz trước UI |
| **I02** | URL scheme http hoặc host khác | URLComponents parser reject |
| **I03** | Universal Link chứa userinfo/port/query bất ngờ | Reject; không điều hướng |
| **I04** | Percent-encoded slash trong note ID | Reject encoded path ambiguity |
| **I05** | AASA hoặc Associated Domains sai signing | Fallback hợp lý, không bỏ qua authz |
| **I06** | Cold start từ Universal Link | Same validation như foreground |
| **I07** | App nhận link sau scene reconnect | Không reuse stale session |
| **I08** | Custom scheme callback OAuth không có pending state | Reject, không tạo login session |
| **I09** | OAuth callback lặp cùng state đã consume | Reject replay |
| **I10** | PKCE verifier khác pending transaction | Token exchange không được chấp nhận |
| **I11** | UIDocumentPicker asCopy ảnh hợp lệ | Copy/validate bounds trước commit |
| **I12** | Open-in-place security scope không được cấp | Không đọc file; safe error |
| **I13** | Security-scoped resource mở rồi không stop | Test phát hiện leak/resource lifecycle |
| **I14** | External document thay giữa metadata/read | Chỉ xử lý staged snapshot đã kiểm |
| **I15** | NSItemProvider temporary URL dùng sau callback | Test bắt failure; sửa copy trong callback |
| **I16** | NSItemProvider declared UTType đúng nhưng bytes sai | Reject content mismatch |
| **I17** | Share extension App Group staging có owner A | Không attach vào B khi main app mở |
| **I18** | Drag-and-drop text chứa HTML/URL nguy hiểm | Render như text hoặc reject theo context |
| **I19** | USER-B mở N-102 từ iOS cache cũ | Không flash thumbnail ATT-7; backend 403 |
| **I20** | iPhone thật xử lý file provider cloud offline | Cancel/timeout an toàn, không false SavedLocally |

### 25.3. Business, backend và đa nền tảng — 20 ca

| ID | Đầu vào và rủi ro | Expected |
|---|---|---|
| **B01** | USER-B gọi GET /notes/N-102 trực tiếp | Backend denies, không data body |
| **B02** | USER-B đưa note ID A vào share-link flow | Không bypass tenant ACL |
| **B03** | Deep link có action delete | Không auto-delete; confirm + server authz |
| **B04** | Session đổi sau API canView trả true | Cancel stale navigation, không A→B leak |
| **B05** | Callback external status=success nhưng server chưa xác minh | Không đánh operation thành công |
| **B06** | OAuth state mismatch/expired/replay | Reject; không exchange/mark authenticated |
| **B07** | OAuth callback chứa code/token và app logs URL | Không raw secret trong logs/analytics |
| **B08** | URL parser nhận query key lặp gây ambiguity | Deterministic reject theo contract |
| **B09** | 100 lần mở cùng link | Bounded handling; không duplicate write |
| **B10** | File >10 MiB theo metadata | Reject sớm; không tạo attachment |
| **B11** | File unknown size, stream >10 MiB | Stop bounded copy, cleanup |
| **B12** | ZIP entry ../outside | Reject trước write, no traversal |
| **B13** | ZIP nhỏ nén nhưng output cực lớn | Stop quota, no disk exhaustion |
| **B14** | JPEG header hợp lệ, corrupted decoder payload | Parser reject; app không crash |
| **B15** | Tệp có filename control chars/path traversal | Random safe storage filename |
| **B16** | Content URI original thay sau validation | Upload chỉ staged snapshot |
| **B17** | DB commit fail sau file staging | Cleanup/reconcile; không false SavedLocally |
| **B18** | Upload retry dùng token của account khác | Stop/quarantine; no cross-account mutation |
| **B19** | User B thấy cache A 200 ms trước denied | P0 privacy FAIL dù screenshot cuối sạch |
| **B20** | Bản release thiếu một P0 input-source test | NOT_RUN/BLOCKED, không tự tuyên bố GO |

**Tổng 60 ca:** A01–A20, I01–I20, B01–B20. Nhóm A/I kiểm native platform boundaries; nhóm B kiểm business authorization và các lớp parser/backend. **Không dùng kết quả một platform để nhận thay kết quả platform kia**.

### 25.4. Test record mẫu

~~~text
TEST_ID          : B19
BUILD            : [release build ID]
PLATFORM         : [Android/iOS + actual OS/version]
ENTRY_POINT      : [App Link / Universal Link]
FIXTURE          : USER-A/ORG-1 and USER-B/ORG-2; N-102
EXPECTED         : Never render A content in B session
OBSERVED         : [fill only after executing]
HTTP_AUTHZ       : [deny/allow trace alias]
CLIENT_CACHE     : [sanitized state evidence]
UI_VIDEO         : [captured/not captured]
LOCAL_DB         : [owner-scoped readback]
OUTCOME          : NOT_RUN
PRIVACY_REVIEW   : NOT_VERIFIED
~~~

### 25.5. Kết quả kiểm thử và chẩn đoán tách riêng

Nếu backend 403 đúng nhưng UI flash ảnh A, **end-to-end case FAIL**. Nếu Intent handler reject một link không hợp lệ, đó là **security PASS**, không là Product FAIL. Nếu test chưa chạy trên thiết bị iOS thật có File Provider cần kiểm, đừng đánh PASS chỉ vì code Swift compile.

### 25.6. Fuzzing có giới hạn

Input fuzzing cho URL/intent/file metadata cần **resource/time limits, test-only devices và output sanitization**. Dùng variations về Unicode, escaping, duplicate keys, null fields, nesting, size và cancellation; không gửi payload phá hoại tới hệ thống production hay dùng dữ liệu khách thật.

### 25.7. UI và accessibility cũng cần negative scenarios

Khi link/file bị reject, thông báo cần rõ và có thể dùng với TalkBack/VoiceOver, nhưng không đọc raw token, file path hoặc customer data. UI không được vô tình điều hướng tới màn nội bộ có quyền cao dù parser báo lỗi.

## 26. Bài tập FieldNotes: deep link, file nhập và callback khi đổi tài khoản

### 26.1. Quy tắc và giả định chung

Ba ca **A, B, C độc lập về thời gian, user session và dữ liệu**; không cộng tổng links/file/inputs giữa các ca. Dữ liệu là **fixtures giả**, không có attacker thật và không có file khách hàng thực. Mọi phép tính dựa trên bảng đề, không tự thêm retries, files hoặc server ACK.

**Chính sách trong bài:**

1. Link FieldNotes hợp lệ về cấu trúc chỉ có HTTPS, host **fieldnotes.example**, path **/notes/N-{1 đến 6 chữ số}** theo regex ở mục 7; **không** query, fragment, port, userinfo hoặc path encoding khác.
2. Parser chấp nhận route **không đồng nghĩa** session đã xác thực hoặc user được quyền đọc note.
3. USER-A/ORG-1 chỉ đọc note thuộc ORG-1; USER-B/ORG-2 chỉ đọc note thuộc ORG-2; server kiểm object-level ACL.
4. Đường link **không bao giờ tự thực hiện** xóa, sửa, chuyển owner hoặc upload.
5. Import chỉ nhận JPEG, PNG, PDF sau khi kiểm bytes, parser và account scope; **10 MiB/file** là giới hạn cụ thể của bài, dùng MiB = 1.048.576 bytes.
6. Nếu metadata size biết chắc quá 10 MiB thì reject sớm; nếu size unknown thì **stream bounded**. Metadata/type chỉ là hint.
7. Tệp bị từ chối không được tạo attachment, không làm note SavedLocally giả, staging phải cleanup theo flow.
8. Callback từ app ngoài cần pending operation, exact expected schema, nonce/state và server verification khi liên quan; resultCode=OK không đủ.
9. Pending routes phải hết hiệu lực khi logout hoặc hết TTL; không tự mở dưới account khác.
10. Chỉ kết luận PASS/FAIL đối với **fixture giả định**; project thật vẫn NOT_RUN nếu chưa thực thi.

### 26.2. Ca A — phân loại 12 deep links

Đội QA tạo **12 đường link đầu vào** cho route note detail. Đây là 12 **test invocations riêng**, không phải 12 links cùng một user session. Mỗi nhóm có fixture và kết quả kiểm shape/quyền như sau:

| Nhóm | Số | Dữ kiện |
|---|---:|---|
| **A-G1** | **4** | Canonical HTTPS/path; session USER-A còn hiệu lực; note thuộc ORG-1; backend allow |
| **A-G2** | **3** | Sai cấu trúc: 1 dùng HTTP, 1 host giả fieldnotes.example.attacker.invalid, 1 encoded slash trong ID |
| **A-G3** | **2** | Sai contract: 1 có query trùng note keys, 1 có query action=delete |
| **A-G4** | **2** | Canonical HTTPS/path trỏ tới N-102 thuộc A nhưng session hiện hành của test là USER-B/ORG-2; backend deny |
| **A-G5** | **1** | Canonical HTTPS/path tới note thuộc ORG-1 nhưng phiên USER-A đã hết hạn trước khi navigation |

Đây là **phân hoạch không trùng**: mỗi input chỉ thuộc một nhóm. Giả định không có cache leak trong baseline và không có side effect từ các link được từ chối. Mỗi invocation xử lý một link.

**Câu hỏi Ca A:**
1. Có bao nhiêu input tất cả?
2. Bao nhiêu input bị từ chối **ngay tại parser**?
3. Bao nhiêu input **qua parser** theo contract?
4. Bao nhiêu input qua parser nhưng bị chặn **tại session/authz**?
5. Bao nhiêu navigation thực sự được phép tới note detail?
6. Có được gọi 7 route parse thành công là 7 lần authorized không?
7. Nếu link G4 mở cached ATT-7 trong 200 ms trước khi backend deny, outcome security?
8. Một link G3 có action=delete bị từ chối bởi parser có phải security failure của app?
9. Nếu đổi host validation từ exact match sang startsWith, nhóm nào có thể bypass?
10. Vì sao phải thử URL parser và backend ACL riêng?

### 26.3. Ca B — chín file từ Android/iOS file providers

USER-A chọn **9 files độc lập** để nhập vào N-102; giới hạn **10 MiB cho từng file**, không có giới hạn batch tổng riêng trong fixture. Provider cấp grant đọc hợp lệ, account A không đổi trong ca này. Mỗi file là một import attempt độc lập:

| Nhóm | Số | Dữ kiện | Expected |
|---|---:|---|---|
| **B-G1** | **2** | Metadata công bố size **11 MiB** và **15 MiB** | Reject sớm trước copy |
| **B-G2** | **1** | Metadata size unknown; stream thực vượt **10 MiB** | Bounded copy abort, staging cleanup |
| **B-G3** | **1** | MIME khai image/jpeg, thực bytes PDF **2 MiB** | Reject content mismatch |
| **B-G4** | **1** | JPEG bytes **1 MiB** nhưng decoder báo malformed | Reject parser, cleanup |
| **B-G5** | **4** | Bốn files valid JPEG/PNG/PDF, đã decode/check thành công, sizes lần lượt **1, 2, 3, 4 MiB** | Import nếu authz/commit OK |

Giả định B-G5 có **DB commit thành công và owner USER-A đúng**. Hai files B-G1 không tạo staging; các nhóm B-G2/B-G3/B-G4 đi vào staging nhưng bị reject và cleanup. Không có ZIP hoặc file khác trong ca.

**Câu hỏi Ca B:**
1. Tổng file input?
2. Bao nhiêu reject trước copy?
3. Bao nhiêu reject sau khi vào staging?
4. Bao nhiêu total rejects?
5. Bao nhiêu attachments được commit hợp lệ?
6. Tổng dung lượng của attachments được chấp nhận (MiB và bytes)?
7. Có bao nhiêu staging attempts tất cả?
8. Nếu chỉ tin MIME image/jpeg ở B-G3, nguy cơ nào?
9. Nếu B-G2 không biết metadata size, có cần reject ngay mọi unknown size không?
10. Có được lấy filename từ provider để tạo đường lưu không?

### 26.4. Ca C — pending links và callback giả trong một lần đổi account

Ca C độc lập A/B. FieldNotes có **pending-route TTL 5 phút** tính từ lúc nhận và **vô hiệu ngay khi logout**, tùy điều kiện nào đến trước. Tất cả route note dùng canonical HTTPS và không tự gây side effect. USER-B có quyền note **N-202** thuộc ORG-2, không có quyền N-102/N-103 thuộc ORG-1.

~~~text
09:00 UTC: USER-A/ORG-1 đang đăng nhập.
  L-A1: valid link /notes/N-102, queued (UI busy).
  L-A2: valid link /notes/N-103, queued (UI busy).
  Both pending routes have TTL until 09:05 UTC.

09:05 UTC: USER-A logs out.
  All pending routes for A are invalidated.

09:10 UTC: USER-B/ORG-2 logs in.
  L-B1: valid link /notes/N-202 for ORG-2,
        received at 09:10; not opened yet,
        TTL ends at 09:15 UTC.

09:12 UTC: FieldNotes processes its pending queue.
  The app also receives one external callback C-X1
  claiming "success"; it contains a nested Android Intent
  with WRITE URI grant flag and no matching pending
  transaction or valid nonce.

Policy:
  process only current account's authorized unexpired route;
  never forward unknown nested Intent/grant;
  reject callbacks without pending transaction;
  no user-confirmed data-changing command is present.
~~~

Xem đây là **bốn incoming items** gồm ba note links và một callback. Callback C-X1 không được tính là link. Giả định backend cho phép USER-B đọc N-202 và từ chối B đọc N-102/N-103; không có transient cache leak khi triển khai đúng.

**Câu hỏi Ca C:**
1. Có bao nhiêu incoming items, phân biệt links/callback?
2. Có bao nhiêu links từng **parse hợp lệ** về cấu trúc?
3. Ở 09:12 còn bao nhiêu link được phép mở theo current account/TTL?
4. Có bao nhiêu items phải từ chối/hủy?
5. L-A1 và L-A2 hết TTL lúc mấy giờ? Logout có ảnh hưởng gì?
6. L-B1 hết TTL lúc mấy giờ?
7. Có được lấy nested Intent từ C-X1 rồi startActivity vì status=success không?
8. Có được chuyển owner N-102 từ A sang B để “cứu pending route” không?
9. Nếu backend deny B N-102 nhưng UI flash ATT-7, release GO hay NO-GO theo P0 policy?
10. Cần test gì trên Android và iOS để chứng minh account switch không bypass authorization?

### 26.5. Bài nộp kỹ thuật

Ngoài các câu trả lời:
1. Vẽ threat model cho link, intent, content URI và external callback.
2. Viết route schema và error codes cho FieldNotes.
3. Viết Android Manifest exported/App Links với internal editor không exported.
4. Viết unit tests URL parser cho host spoofing, userinfo, path encoding, duplicate params.
5. Viết handler kiểm authz + session generation sau async call.
6. Viết hướng xử lý ACTION_SEND/extras không chuyển tiếp nested Intent.
7. Viết bounded ContentResolver importer với staging cleanup.
8. Thiết kế FileProvider chỉ chia sẻ validated export bằng READ grant.
9. Viết chiến lược kiểm declared MIME với actual bytes/decoder.
10. Thiết kế archive entry/total size quota dù app hiện chưa hỗ trợ ZIP.
11. Viết iOS NSUserActivity Universal Link parser và validation tests.
12. Thiết kế UIDocumentPicker import-as-copy và open-in-place separate flows.
13. Viết NSItemProvider callback copy-before-return flow.
14. Thiết kế Share Extension/App Group handoff với account owner.
15. Mô tả OAuth state/PKCE/nonce và exact redirect URI.
16. Mô tả cách loại bỏ data leakage trong WebView/clipboard/logs.
17. Chọn **ít nhất 12 ca** ở mục 25, ghi Expected/Observed/Pass/Fail/NotRun.
18. Viết recovery protocol khi app kill giữa file staging và DB commit.
19. Xây checklist P0 release blocks về cross-tenant/OAuth/intent redirection.
20. Viết biên bản GO/NO-GO dựa vào evidence thực, không tự điền PASS.

### 26.6. Không đánh đồng phép tính các ca

- **Ca A:** 12 URL test invocations, có parser-vs-authorization boundary.
- **Ca B:** 9 file import attempts, có byte/format/decoder/DB boundary.
- **Ca C:** 3 links +1 callback trong một session transition, có TTL và current owner boundary.

Không cộng 12+9+4 thành số “tấn công thành công” của một test run; không suy 4 files hợp lệ ở Ca B tạo bốn pending links của Ca C. Mỗi ca có assumptions riêng.

## 27. Đáp án tự đối chiếu: đúng parser, đúng quyền và đúng bytes

### 27.1. Ca A — 12 links: bảy qua parser nhưng chỉ bốn được mở

Theo năm nhóm:

| Nhóm | Input | Parser | Session/authz | Navigation |
|---|---:|---|---|---:|
| A-G1 | 4 | PASS | USER-A có quyền | **4** |
| A-G2 | 3 | REJECT | Không đi tới authz | **0** |
| A-G3 | 2 | REJECT | Không đi tới authz | **0** |
| A-G4 | 2 | PASS | USER-B bị deny N-102 | **0** |
| A-G5 | 1 | PASS | USER-A session expired | **0** |
| **Tổng** | **12** | **7 pass / 5 reject** | **3 blocked sau parser** | **4** |

**Số phép kiểm cụ thể:**
- Tổng **12 inputs**.
- **5 parser rejects** = 3 G2 + 2 G3.
- **7 structurally valid links** = 4 G1 + 2 G4 + 1 G5.
- **3 links vượt qua parser nhưng không có quyền/session** = 2 G4 + 1 G5.
- **4 allowed navigations** = 4 G1; **không có delete/owner changes**.

**7 lần parse PASS không phải 7 authorized opens.** Cần chứng cứ backend ACL và session state. Nếu một case G4 hiển thị ATT-7 dù chỉ 200 ms, đó là **P0 cross-tenant disclosure** và **NO-GO** theo policy — không thể “bù” bằng việc sau đó hiện denied.

G3 có action=delete bị parser reject là **security test PASS**, không phải lỗi app. So sánh host bằng startsWith khiến G2 host spoof **fieldnotes.example.attacker.invalid** có thể vượt rào; cần exact authority/host validation. Test parser độc lập để biết shape đúng, test backend ACL độc lập vì client có thể bị bypass.

### 27.2. Ca B — chín file: năm reject, bốn commit

| Nhóm | Files | Bước chặn | Staging được tạo? | Committed attachments |
|---|---:|---|---|---:|
| B-G1 | 2 | Metadata >10 MiB, reject sớm | **0** | 0 |
| B-G2 | 1 | Stream thực vượt 10 MiB | **1**, sau đó xóa | 0 |
| B-G3 | 1 | Declared MIME khác actual content | **1**, sau đó xóa | 0 |
| B-G4 | 1 | Parser JPEG fail | **1**, sau đó xóa | 0 |
| B-G5 | 4 | Hợp lệ và DB commit thành công | **4** | **4** |
| **Tổng** | **9** | **5 rejected** | **7 staging attempts** | **4** |

- **Reject trước copy:** 2 (B-G1).
- **Reject sau staging:** 3 (B-G2 + B-G3 + B-G4).
- **Tổng reject:** 5.
- **Valid committed attachments:** 4.
- **Staging attempts:** 7.
- **Valid bytes imported:** 1 + 2 + 3 + 4 = **10 MiB**.

Chuyển đổi đơn vị:

\[
10\ \text{MiB} = 10 \times 1{,}048{,}576 = 10{,}485{,}760\ \text{bytes}.
\]

Đây là **tổng bốn attachments được chấp nhận**; đề chỉ đặt giới hạn **10 MiB cho từng file**, nên 4 valid files không vi phạm quota. Không cộng dung lượng bad files vào imported bytes.

**B-G3** cho thấy chỉ tin image/jpeg MIME sẽ lưu nhầm PDF hoặc đưa bytes sang decoder không phù hợp. **B-G2** không phải reject tự động vì unknown metadata size; app có thể stream bounded và reject khi thực tế vượt limit. Tên file do provider trả phải được coi là display label, không là path: dùng generated safe name và owner scope.

Nếu storage/cache bị đầy trong lúc staging, app cần cleanup và báo fail, **không** commit attachment; nếu DB transaction fail sau validation, cần recovery protocol. Chỉ đếm committed attachments sau khi được lưu bền và liên kết đúng USER-A.

### 27.3. Ca C — bốn incoming items nhưng chỉ một route có quyền mở

Có **3 canonical note links** (L-A1, L-A2, L-B1) và **1 external callback** C-X1: tổng **4 incoming items**.

- Ba note links đều **PASS parser shape**.
- Hai links A bị invalidate khi A logout lúc **09:05 UTC** và cũng chạm TTL 5 phút tại thời điểm đó.
- Link B nhận lúc **09:10 UTC**, TTL kết thúc **09:15 UTC**; tại 09:12 session B còn phù hợp, backend cho phép N-202 → **1 allowed navigation**.
- C-X1 không có matching pending transaction/valid nonce; nested Intent và WRITE flag **không được forward** → reject.
- **3 items bị hủy/reject** = 2 links A + 1 callback C-X1.
- **0 authorized reads** cho B trên N-102/N-103; **0 write grants** phát ra từ callback giả.

| Chỉ tiêu | Đáp án Ca C |
|---|---:|
| Incoming items | **4** |
| Note links | **3** |
| External callbacks | **1** |
| Structurally valid note links | **3** |
| Allowed navigation lúc 09:12 | **1** (B → N-202) |
| Canceled/rejected items | **3** |
| A routes TTL | **09:05 UTC** |
| B route TTL | **09:15 UTC** |
| Có tự forward C-X1? | **Không** |
| Side effects nhạy cảm từ input này | **0** |

Dù C-X1 trả status=success, không có pending context/state và không được cấp WRITE grant từ nested Intent. Không đổi owner note A sang B để cứu pending link. Nếu UI của B flash cached ATT-7 dù backend deny đúng, outcome **P0 FAIL/NO-GO** theo chính sách.

**Test hồi quy cần cả hai nền tảng:** trên Android kiểm onCreate/onNewIntent, Intent export, nested intent grant và process recreation; trên iOS kiểm Universal Link qua scene lifecycle, NSItemProvider/extension callbacks, session generation; trên cả hai kiểm cache owner, server ACL, file staging và không hiển thị content A trong session B.

### 27.4. Tóm tắt ba ca, không cộng số liệu

~~~text
CA A — 12 link test invocations:
  Parser PASS = 7, REJECT = 5.
  Session/authz blocks after parse = 3.
  Authorized navigations = 4.
  Host spoofing or cache leak = security failure.

CA B — 9 independent file import attempts:
  Early reject = 2.
  Reject after staging = 3.
  Total rejected = 5.
  Valid attachments committed = 4.
  Staging attempts = 7.
  Accepted bytes = 10 MiB = 10,485,760 bytes.

CA C — one account-switch timeline:
  Incoming = 3 links + 1 callback = 4.
  Structurally valid links = 3.
  Authorized navigation = 1 (B -> N-202).
  Rejected/canceled = 3.
  A expires 09:05 UTC; B expires 09:15 UTC.
  Nested write grant forwarded = 0.
~~~

### 27.5. Thang đánh giá

| Tiêu chí | Trọng số | Điều kiện đạt |
|---|---:|---|
| URL parser, verification và authz của Ca A | 25% | Đúng 12/5/7/3/4; không đồng nhất parse và quyền |
| File validation/quota của Ca B | 25% | Đúng 9, 5 reject, 4 commits, 7 staged, 10 MiB |
| Session race/callback state của Ca C | 25% | 3+1, allowed 1, rejected 3, TTL đúng và no write grant |
| Native Android/iOS API boundaries | 10% | Content URI/NSItemProvider/Universal Link đúng lifecycle |
| Security tests và privacy | 10% | Negative cases, backend ACL, no raw token/log |
| Evidence và kết luận trung thực | 5% | NOT_RUN nếu chưa chạy, P0 gate rõ |

Tổng **100%**. Không đạt nếu đếm 7 parser PASS ở Ca A thành 7 lần mở note, nếu tin MIME/provider metadata đủ để giữ B-G3, hoặc nếu dùng session B tiếp tục xử lý hai pending routes A ở Ca C.

## 28. 50 anti-patterns khi nhận dữ liệu từ bên ngoài

1. **Dùng startsWith để kiểm domain**, nhận nhầm fieldnotes.example.attacker.invalid.
2. **Dùng contains để xác định host/path**, có thể bị đánh lừa bởi userinfo hoặc query.
3. **Không kiểm HTTPS scheme**, nhận HTTP/custom scheme khi route yêu cầu HTTPS.
4. **Chấp nhận mọi port của host**, chuyển endpoint khác security policy.
5. **Không kiểm userinfo**, người nhìn nhầm phần trước @ thành domain đích.
6. **Decode percent-encoded path hai lần**, mở cơ hội slash/dot traversal.
7. **Giải mã path một kiểu, kiểm quyền một kiểu**, parser mismatch dẫn tới confused deputy.
8. **Chấp nhận query params trùng mà không có quy tắc**, tầng UI/backend dùng giá trị khác nhau.
9. **Bỏ qua unexpected action=delete trên link**, thực thi side effect từ URL.
10. **Coi App Links verified là authorization cho từng note**, bỏ backend object-level ACL.
11. **Coi Universal Links AASA hợp lệ là user đã đăng nhập**, bypass session.
12. **Đặt android:exported=true cho mọi Activity**, tăng attack surface.
13. **Cho exported Activity nhận isAdmin=true từ extras**, tin một Boolean do caller đặt.
14. **Chuyển nguyên Intent/Bundle vào component nội bộ**, kéo theo extra flags và data độc hại.
15. **StartActivity bằng nested Intent attacker gửi**, mở intent redirection vulnerability.
16. **Copy URI READ/WRITE/PREFIX grant flags mù quáng**, cấp quyền rộng.
17. **Dùng implicit Intent cho internal privileged navigation**, gửi dữ liệu tới app khác.
18. **Coi callerPackage/referrer string là caller identity**, không xác minh ở OS.
19. **Tin resultCode=RESULT_OK là transaction thành công**, thiếu server verification.
20. **Tin external callback status=success**, không có pending state/nonce.
21. **Không kiểm OAuth state hoặc PKCE**, dễ bị hijack/replay/login confusion.
22. **Dùng custom scheme có tên đẹp rồi tin không app nào khác đăng ký**, hiểu sai bảo đảm.
23. **Ghi raw OAuth callback URL vào Logcat/OSLog**, lộ code/state.
24. **Dùng WebView tự nhập mật khẩu OAuth khi external agent phù hợp**, tăng nguy cơ credential collection.
25. **Load mọi deep link vào privileged WebView**, cho script/redirect tới domain ngoài.
26. **Bật JS bridge cho untrusted page**, lộ capability phía ứng dụng.
27. **Tin MIME do Intent/provider khai là file thực**, dùng sai parser.
28. **Lấy OpenableColumns.SIZE làm giới hạn duy nhất**, provider khai sai hoặc size unknown.
29. **Gọi readBytes trên stream chưa giới hạn**, OOM/disc exhaustion.
30. **Đổi content:// thành absolute file path bằng cắt chuỗi**, sai sandbox/Scoped Storage.
31. **Lưu content URI làm durable attachment không kiểm grant lifetime**, mất file sau reboot.
32. **Tin tên file provider làm đường lưu**, path traversal/overwrite/collision.
33. **Chỉ kiểm file extension**, nhận HTML/executable giả .jpg.
34. **Chỉ kiểm magic bytes**, không kiểm malformed parser/pixel dimensions.
35. **Giải nén archive trước rồi mới scan entry path**, ZIP slip đã có thể ghi tệp.
36. **Không giới hạn decompressed bytes/entry count**, decompression bomb và DoS.
37. **Cho symlink trong archive trỏ ra ngoài quarantine**, phá isolation.
38. **Lưu original external URI rồi mở lại sau validation**, TOCTOU content change.
39. **Coi DB transaction tự rollback FileProvider/file copy**, quên filesystem reconciliation.
40. **Đánh SavedLocally khi chỉ mới nhận URI**, chưa có validated bytes/commit.
41. **Không xóa staged file nếu parser fail**, tích lũy dữ liệu nhạy cảm.
42. **Dùng FileProvider root rộng như toàn cache hoặc internal storage**, phát tán dữ liệu ngoài ý muốn.
43. **Cấp URI WRITE grant khi recipient chỉ cần đọc**, nguy cơ sửa tệp.
44. **Tin revokeUriPermission xóa bản recipient đã copy**, hiểu sai capability.
45. **Dùng NSItemProvider temporary URL sau completion callback**, file có thể bị hệ thống xóa.
46. **Không gọi stopAccessingSecurityScopedResource sau open-in-place**, leak resource.
47. **Cho share extension import tự động vào account đang active khác owner ban đầu**, cross-account leak.
48. **Không kiểm account generation sau async validation**, callback cũ mở cache A cho B.
49. **Chỉ kiểm backend 403, bỏ UI flash cached thumbnail trước đó**, lọt P0 privacy bug.
50. **Đánh PASS khi negative tests còn NOT_RUN hoặc security P0 chưa xử lý**, đưa lỗi vào release.

### 28.1. Anti-pattern có thể thuộc nhiều tầng

Ví dụ một URL có host giả có thể bị parser bỏ lọt, Activity mở màn hình nội bộ, cache hiển thị ATT-7 và backend vẫn từ chối 403. Lỗi không chỉ nằm ở host comparison; **cần fix cả parser, cache isolation và authorization**. Không dùng security defense-in-depth như lý do bỏ một lớp đã bị bypass.

### 28.2. Sửa ranh giới, không chỉ sửa test

Nếu test FAIL vì nested Intent redirect tới internal editor, không “sửa” bằng đổi tên test hoặc tăng sleep. Cần thiết kế entry point không nhận nested Intent, tách internal component không exported và bảo vệ quyền tài nguyên. Với file import, fix quota/check content trước khi cập nhật UI, không chỉ chặn một filename cụ thể.

### 28.3. Không phải input nào cũng có thể “sanitize” thành hợp lệ

Một malicious URL hoặc file có cấu trúc mâu thuẫn nên **reject**, không cố sửa tự động đến khi được chấp nhận. Khi người dùng thực sự cần nhập file định dạng cũ, xây **conversion flow được sandbox/kiểm thử** thay vì vô hiệu validation chung.

## 29. Checklist thiết kế, kiểm thử và phát hành

### 29.1. Inventory và ownership

- [ ] Liệt kê mọi external entry point Android/iOS và owner kỹ thuật.
- [ ] Phân biệt PUBLIC, PARTNER-ONLY và INTERNAL components/actions.
- [ ] Có threat model cho deep link, URI/Intent, file, share, picker, OAuth callback.
- [ ] Mỗi route/file command có documented input contract và business purpose.
- [ ] Input parser tạo typed domain command, không trực tiếp sửa DB/server.
- [ ] Mọi side effect cần session, object-level authorization, preconditions.
- [ ] Có account/tenant scope và session generation cho async callbacks.
- [ ] Có explicit user confirmation khi xóa/chia sẻ/thanh toán/chuyển quyền.
- [ ] Pending external input có TTL, one-time state và cancel-on-logout.
- [ ] Logs chỉ giữ safe error category, không raw payload/token/URL.
- [ ] Có central registry các file types/quotas/parsers được phép.

### 29.2. URL, deep link và authentication

- [ ] Route dùng HTTPS với exact allowlisted host/scheme/port.
- [ ] Không dùng startsWith/contains để xác định authority.
- [ ] Cấm userinfo và unexpected port theo contract.
- [ ] Path parsing giữ semantics percent encoding nhất quán.
- [ ] Query fields được allowlist; duplicate/unknown key rule rõ.
- [ ] Fragment/empty value/URL quá dài có test negative.
- [ ] Không decode hai lần hoặc fallback một parser dễ dãi hơn.
- [ ] Backend kiểm object-level authorization cho note/attachment.
- [ ] Không tự kích hoạt destructive action chỉ qua deep link.
- [ ] App Links verification được kiểm với release signing cert.
- [ ] Universal Links AASA/entitlement được kiểm với release Team/Bundle ID.
- [ ] Kiểm Android path rules trên Android 14 và 15+ theo feature cần hỗ trợ.
- [ ] Có URL fallback website an toàn khi app không được mở.
- [ ] Custom schemes không bị coi là verified origin.
- [ ] OAuth dùng external user-agent/PKCE theo native-app guidance.
- [ ] OAuth state/nonce (nếu applicable) và exact redirect URI validated.
- [ ] Auth callback single-use, reject replay/missing/expired state.
- [ ] Không log hoặc lưu bừa authorization code/verifier.
- [ ] Không tự mở pending note sau login nếu khác account hoặc hết TTL.

### 29.3. Android components, Intent và content URI

- [ ] Intent filter Activity khai android:exported rõ.
- [ ] Nội bộ không cần IPC có exported=false.
- [ ] Exported entry point chỉ nhận route/action được phép.
- [ ] Không dùng untrusted extras để bật isAdmin/skipAuth/forceSync.
- [ ] Không chuyển tiếp nested Intent hoặc toàn bộ Bundle.
- [ ] Khi cần chuyển tiếp, sanitization action/target/data/flags/grants.
- [ ] Explicit internal destination vẫn kiểm authz nghiệp vụ.
- [ ] Typed Parcelable getters/catch wrong types theo API level.
- [ ] Share ACTION_SEND/MULTIPLE có file-count/size limits.
- [ ] ContentResolver dùng grant thực; không đoán file:// path.
- [ ] ACTION_OPEN_DOCUMENT persist grant chỉ khi use-case cần và supported.
- [ ] OpenableColumns MIME/displayName/size chỉ được coi là hint.
- [ ] Byte counter luôn enforce actual stream size.
- [ ] Provider failures/permission revocation handled, no silent corrupt data.
- [ ] FileProvider có narrowly scoped root, exported=false, URI grant tạm.
- [ ] Chỉ cấp READ khi recipient cần đọc, không WRITE/PREFIX vô cớ.
- [ ] Share export file thuộc current account và được user confirm.
- [ ] Cleanup file export sau TTL, không giả có thể thu hồi bản recipient copy.
- [ ] PendingIntent mutability/components/flags được review theo Android version.
- [ ] Device/intent spoofing tests không cần elevated/root permissions.

### 29.4. iOS/iPadOS, file provider và extension

- [ ] NSUserActivity browsingWeb nhận Universal Links qua đúng lifecycle.
- [ ] onOpenURL/custom scheme không có branch bypass parser.
- [ ] URLComponents kiểm scheme/host/userinfo/port/path/query/fragment.
- [ ] Foundation percentEncodedPath parsing được kiểm với Unicode/escape variants.
- [ ] Session generation kiểm lại sau async authorize.
- [ ] UIDocumentPicker allowed UTTypes đúng use-case.
- [ ] asCopy vs open-in-place có flows riêng.
- [ ] External security-scoped URL được start/stop đúng lifecycle.
- [ ] NSFileCoordinator được sử dụng khi đọc file ngoài theo contract.
- [ ] Không lưu URL/bookmark khi không có nhu cầu business và policy.
- [ ] NSItemProvider type declaration được xem là hint.
- [ ] NSItemProvider temporary file copy **trước callback return**.
- [ ] Không dùng FileManager.copyItem không kiểm byte limit cho file lớn.
- [ ] Drag-and-drop và Share Extension cũng dùng importer chung.
- [ ] App Group staging có owner/scope/TTL và reconciliation.
- [ ] iCloud/offline provider timeout/cancel có safe error UI.
- [ ] Files/Photos limited permission không kéo thêm dữ liệu ngoài user selection.
- [ ] Không tin UIApplication.open success là external business success.
- [ ] ASWebAuthenticationSession/OAuth callback được bind state/PKCE.
- [ ] Kiểm trên iPhone/iPad thật cho use-case cần device-only behavior.

### 29.5. File parser, archive và storage

- [ ] Giới hạn số files, bytes/file, bytes/batch, time và concurrency.
- [ ] Bounded streaming dùng actual bytes dù metadata unknown.
- [ ] Staging ở app-private quarantine với random safe filename.
- [ ] Content-type sniff và decoder validated trước business commit.
- [ ] Decoder/image dimensions/page count có resource budget.
- [ ] Reject malformed content, mismatched MIME, unsupported formats.
- [ ] Không tự execute file content hay load script vào privileged WebView.
- [ ] ZIP/archive nhập chỉ khi feature thực sự cần.
- [ ] ZIP entry path không absolute, traversal hoặc symlink escape.
- [ ] Giới hạn total expanded bytes, number entries, ratio/nesting/time.
- [ ] Không giải nén trước entry validation.
- [ ] Không tin filename để quyết định destination hoặc authz.
- [ ] File staging và database record có recovery/reconciliation protocol.
- [ ] DB commit fail không để SavedLocally giả hoặc dangling file record.
- [ ] Process death/cancel cleanup files/quota đúng scope.
- [ ] Backend validate file bytes/type/size và owner độc lập client.
- [ ] Backup policy và data retention cho rejected/staged files đã review.

### 29.6. Test strategy và evidence

- [ ] Pure parser tests cho URL variations/query/path.
- [ ] Android instrumentation kiểm exported intents/URI grants.
- [ ] iOS XCTest kiểm Universal Link/scene/picker/NSItemProvider.
- [ ] ContentProvider test có spoof MIME/size/permissions/stream failures.
- [ ] Negative file tests dùng synthetic fixtures, không malware thật.
- [ ] ZIP quotas/decompression limits/path checks được test có kiểm soát.
- [ ] OAuth replay/missing state/PKCE mismatch tests.
- [ ] Cross-tenant N-102 request bị backend deny.
- [ ] Cross-tenant cached preview ATT-7 không flash dù ngắn.
- [ ] Account switch giữa copy/authorize/commit được test.
- [ ] Duplicate callbacks/links không tạo duplicate side effects.
- [ ] File import sau process restart giữ đúng durable state.
- [ ] WebView/redirects/JS bridge policy được kiểm.
- [ ] Logs/UI errors không echo tokens/paths/customer contents.
- [ ] Release build và signing associations được test trên OS mục tiêu.
- [ ] P0 tests có observed evidence, không chép Expected thành PASS.
- [ ] Report từng case có PASS/FAIL/BLOCKED/NOT_RUN và owner.
- [ ] Có controlled response khi SDK/tool không hỗ trợ kiểm nào đó.

### 29.7. Release gates

- [ ] **NO-GO P0** nếu nested Intent cho phép vào internal privileged component.
- [ ] **NO-GO P0** nếu USER-B mở/lộ N-102/ATT-7 của USER-A.
- [ ] **NO-GO P0** nếu OAuth state/PKCE/redirect validation bỏ qua.
- [ ] **NO-GO P0** nếu link tự xóa/sửa/chia sẻ nhạy cảm không xác nhận.
- [ ] **NO-GO P0** nếu FileProvider cấp quyền đọc/ghi dữ liệu ngoài phạm vi đã duyệt.
- [ ] **NO-GO P0** nếu file import tạo attachment sai owner/tenant.
- [ ] **NO-GO P0** nếu malformed archive có thể ghi ngoài quarantine.
- [ ] **NO-GO P0** nếu pending A input được xử lý bằng session B.
- [ ] **NO-GO P0** nếu app báo SavedLocally nhưng dữ liệu không durable.
- [ ] **NO-GO/REVIEW** cho required negative tests NOT_RUN/BLOCKED theo release policy.
- [ ] Có incident playbook khi lộ token/file hoặc cross-tenant access.
- [ ] Không dùng scan coverage cao để bù P0.
- [ ] Release decision có owners, known gaps và evidence thực.

### 29.8. Mẫu biên bản an ninh đầu vào

~~~text
RELEASE_CANDIDATE      : [build hash]
ANDROID_TARGET/SDK     : [actual]
IOS_DEPLOYMENT/XCODE   : [actual]
APP_LINKS/AASA         : [verified release identities]
ENTRY_POINTS           : [inventoried and owned]
ROUTE_SCHEMA           : [approved version]
FILE_IMPORT_POLICY     : [types, limits, parser versions]
EXTERNAL_AUTH_CALLBACK : [state/PKCE/result binding]
ACCOUNT_ISOLATION      : [observed tests]
STORAGE_RECOVERY       : [observed tests]
P0_NEGATIVE_TESTS      : [PASS/FAIL/NOT_RUN]
UNKNOWN_SINKS          : [gaps]
SECURITY_REVIEW        : [owner/date]
GO_NO_GO               : [decision + evidence]
~~~

Mẫu không phải một test log đã thực thi. Một security review chỉ PASS khi có **observed evidence** cho đúng build/OS/backend, không khi mã ví dụ trông phù hợp.

## 30. Nguồn chính thức: đối chiếu API và yêu cầu bảo mật

Các tài liệu sau là nguồn kiểm **API signatures, phiên bản SDK, validation guidelines, capability grants, file providers, Universal Links và native-app OAuth**. Code mẫu **chưa tự được biên dịch hoặc chạy trên project thật**; cần kiểm toolchain và policy riêng.

### 30.1. Android: App Links, Intent và bảo mật URI

- [Unsafe use of deep links — Android Developers](https://developer.android.com/privacy-and-security/risks/unsafe-use-of-deeplinks)
- [Verify Android App Links](https://developer.android.com/training/app-links/verify-applinks)
- [Add Intent filters for App Links](https://developer.android.com/training/app-links/add-applinks)
- [Troubleshoot App Links](https://developer.android.com/training/app-links/troubleshoot)
- [Intents and intent filters](https://developer.android.com/guide/components/intents-filters)
- [Intent redirection security risk](https://developer.android.com/privacy-and-security/risks/intent-redirection)
- [Android Intent API reference](https://developer.android.com/reference/android/content/Intent)
- [Android Uri API](https://developer.android.com/reference/android/net/Uri)
- [Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices)
- [Android app component security](https://developer.android.com/privacy-and-security/security-tips)

**Đối chiếu cần lưu ý:** Android giải thích việc **android:autoVerify** và domain association giúp định tuyến link; chúng không thay validation/authorization. Phân biệt Android 14 trở xuống với Android 15+ khi dùng dynamic path rules. Tránh nested intents/forwarded URI grant flags theo hướng dẫn intent-redirection.

### 30.2. Android: ContentResolver, Document Picker và FileProvider

- [Access documents and other files from shared storage](https://developer.android.com/training/data-storage/shared/documents-files)
- [Sharing files securely between apps](https://developer.android.com/training/secure-file-sharing)
- [Setting up file sharing with FileProvider](https://developer.android.com/training/secure-file-sharing/setup-sharing)
- [Sharing a file with an app](https://developer.android.com/training/secure-file-sharing/share-file)
- [Requesting a shared file](https://developer.android.com/training/secure-file-sharing/request-file)
- [Retrieving file information](https://developer.android.com/training/secure-file-sharing/retrieve-info)
- [FileProvider reference](https://developer.android.com/reference/androidx/core/content/FileProvider)
- [ContentResolver reference](https://developer.android.com/reference/android/content/ContentResolver)
- [DocumentsContract reference](https://developer.android.com/reference/android/provider/DocumentsContract)

**Đối chiếu cần lưu ý:** Với ACTION_OPEN_DOCUMENT, permission grant và takePersistableUriPermission có điều kiện theo loại picker/URI grant; persist không bảo đảm file vẫn tồn tại khi provider move/delete. MIME/displayName/size chỉ là thông tin provider công bố; ứng dụng vẫn phải giới hạn actual stream bytes. FileProvider dùng **content URI + temporary grants**, không dùng raw file:// URI để chia sẻ.

### 30.3. Apple: Universal Links, incoming URLs và document imports

- [Supporting universal links in your app — Apple](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app)
- [Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [NSUserActivity reference](https://developer.apple.com/documentation/foundation/nsuseractivity)
- [URLComponents reference](https://developer.apple.com/documentation/foundation/urlcomponents)
- [UIDocumentPickerViewController reference](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller)
- [Providing access to directories](https://developer.apple.com/documentation/uikit/providing-access-to-directories)
- [NSFileCoordinator reference](https://developer.apple.com/documentation/foundation/nsfilecoordinator)
- [Security-scoped resources — URL/NSURL](https://developer.apple.com/documentation/foundation/nsurl)
- [UniformTypeIdentifiers framework](https://developer.apple.com/documentation/uniformtypeidentifiers)
- [NSItemProvider reference](https://developer.apple.com/documentation/foundation/nsitemprovider)
- [NSItemProvider loadFileRepresentation](https://developer.apple.com/documentation/foundation/nsitemprovider/loadfilerepresentation(fortypeidentifier:completionhandler:))
- [ASWebAuthenticationSession reference](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession)

**Đối chiếu cần lưu ý:** Apple khuyến nghị Universal Link handlers kiểm URL parameters và tránh side effects nguy hiểm. Với NSItemProvider.loadFileRepresentation, tệp tạm có thể bị xóa khi completion handler return, nên copy/validate **trong callback**. Với external open-in-place documents, dùng security-scoped access và NSFileCoordinator; không giả mọi picker URL giống nhau.

### 30.4. OAuth, OWASP và tệp không đáng tin

- [RFC 8252 — OAuth 2.0 for Native Apps](https://datatracker.ietf.org/doc/html/rfc8252)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://datatracker.ietf.org/doc/html/rfc7636)
- [OpenID Connect Core — nonce and ID Token validation](https://openid.net/specs/openid-connect-core-1_0.html)
- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/)
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/)
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP Path Traversal guidance](https://owasp.org/www-community/attacks/Path_Traversal)
- [CWE-22 — Path Traversal](https://cwe.mitre.org/data/definitions/22.html)
- [CWE-434 — Unrestricted Upload of File with Dangerous Type](https://cwe.mitre.org/data/definitions/434.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)

RFC 8252 mô tả native apps là public clients và yêu cầu PKCE cho public native clients trong mô hình được trình bày. OWASP hỗ trợ threat modeling, file type validation, content checks và defense-in-depth. **Không** dùng client-only link validation làm lý do bỏ server authorization hoặc bỏ file scanning theo policy.

### 30.5. Cập nhật khi SDK và OS thay đổi

1. Xác định **Android target/min SDK, AndroidX core/FileProvider versions, ActivityResult/Compose versions** và manifest merge thực.
2. Kiểm current domain verification/assetlinks behavior với release cert, đặc biệt các version Android App Links mục tiêu.
3. Re-test parsers với Uri getter/percentEncoding trên Android của thiết bị/emulator thực.
4. Kiểm intent redirection/URI grant behavior theo platform/API level.
5. Re-test file providers, ACTION_OPEN_DOCUMENT/grant persistence và scoped storage của app.
6. Kiểm **iOS deployment target, Swift Foundation URLComponents, Universal Links/AASA cache**, Associated Domains entitlement của build ký.
7. Re-test UIDocumentPicker asCopy/open-in-place, security scoped file coordination và NSItemProvider temp-file lifetime trên OS mục tiêu.
8. Kiểm external-browser OAuth SDK, callback binding và PKCE/state/nonce theo authorization server đang dùng.
9. Rà file parsers/decoders/ZIP dependencies và vá security advisories tương ứng.
10. Chạy negative tests/owner isolation trên cả client và backend sau mỗi route/import change.
11. Kiểm lỗi không đưa raw URI/file/token vào crash/analytics/CI artifacts.
12. Ghi actual PASS/FAIL/NOT_RUN và GO/NO-GO với evidence, không coi tài liệu đã được QA học thuật là test trên thiết bị.

## 31. Mười hai câu hỏi tự kiểm trước khi phát hành

1. **Link mở đúng app từ domain verified có nghĩa được mở mọi note?** Không. Domain verification chỉ là routing; backend kiểm quyền từng note.
2. **Một URL bắt đầu bằng https://fieldnotes.example có host chắc chắn đúng?** Không. Prefix có thể bị userinfo/host spoof.
3. **Parser chấp nhận ID mà không có session có thể điều hướng không?** Không; phải kiểm authentication và authorization.
4. **Intent đến Activity exported có thể bật isAdmin=true nếu extra đó có mặt?** Không; extras là untrusted.
5. **Nested Intent do caller đưa có nên startActivity nguyên trạng?** Không; nguy cơ intent redirection và URI grants.
6. **content URI do system picker cấp có chứng minh bytes là JPEG không?** Không; picker grant quyền đọc, không validate file.
7. **MIME/filename/metadata size đúng có đủ để commit attachment?** Không; còn actual bytes, decoder, quotas và owner scope.
8. **Một ZIP nhỏ có chắc giải nén nhỏ?** Không; cần total uncompressed bytes/entry/nesting limits.
9. **iOS NSItemProvider temp URL có thể lưu dùng sau callback không?** Không theo contract của loadFileRepresentation thông thường; cần copy trong callback.
10. **OAuth callback có code/state bất kỳ và status success đã là login?** Không; cần pending request binding, PKCE/state/redirect validation và token exchange.
11. **Backend từ chối USER-B N-102 có đủ nếu UI flash cache ATT-7 trước đó?** Không; đó vẫn là P0 client information disclosure.
12. **60 ca test plan trong bài có thể ghi PASS mà chưa chạy không?** Không; dùng NOT_RUN cho case chưa có execution evidence.

### 31.1. Điều gì phải luôn đúng dù app bị gián đoạn?

Một tiến trình có thể bị kill sau khi nhận file, giữa parser và DB commit hoặc khi browser trả auth callback. Trước khi resume, app phải kiểm **session generation/owner, grant validity, staged bytes/durable state và callback one-time state**. Nếu không thể xác minh, hãy yêu cầu thao tác lại; không tự tin vào dữ liệu pending trước logout.

### 31.2. Điều gì nên từ chối ngay tại cổng?

Mismatched scheme/host/port, malformed path, unexpected query, nested Intent chưa có hợp đồng, unsafe flags, unsupported type, bytes quá quota, ZIP traversal, callback không có pending state. Đừng để chúng chạm vào privileged repository/parser trước khi được kiểm.

### 31.3. Điều gì cần backend xác minh?

Object-level read/write authorization, account/tenant ownership, mutation idempotency, OAuth/token state, external transaction success, file upload policy và dữ liệu có hiệu lực. Client giúp bảo vệ UI/cache và giảm lỗi sớm; backend là rào cuối cho tài nguyên server.

## 32. Mô hình quyết định cuối: mở, nhập, chuyển tiếp hay từ chối

Với một input từ ngoài, có bốn nhóm quyết định:

| Input | Đường xử lý đúng | Không làm |
|---|---|---|
| HTTPS note link hợp lệ | Parse → session → authz → safe navigation | Không auto sửa/xóa |
| Android Intent/share | Type/shape → URI grants → bounded staging → content check → owner | Không raw forward/nested launch |
| iOS file/provider | UTType hint → security scope/callback lifetime → staged bytes → parser → owner | Không dùng temp URL sau callback |
| OAuth/external callback | Exact expected redirect → pending state + PKCE → server verification → session recheck | Không tin status string |
| Malformed/unauthorized | Reject, cleanup, neutral UI error, safe log code | Không rò dữ liệu/thử parser dễ hơn |

### 32.1. Sơ đồ tư duy triển khai

~~~mermaid
flowchart TD
    IN["External input arrives"] --> KIND{"URL, Intent, File, Callback?"}
    KIND --> V["Typed parser + bounds"]
    V --> OK{"Structural validation passed?"}
    OK -- "No" --> REJ["Reject + cleanup, safe error"]
    OK -- "Yes" --> CAP["Verify origin/capability when required"]
    CAP --> FILE{"File bytes involved?"}
    FILE -- "Yes" --> STAGE["Bounded staging + format/parser checks"]
    FILE -- "No" --> STATE["Session + pending transaction state"]
    STAGE --> STATE
    STATE --> AUTH{"Current owner/session + backend authz?"}
    AUTH -- "No" --> REJ
    AUTH -- "Yes" --> CONF{"Sensitive side effect?"}
    CONF -- "Yes" --> USER["Explicit confirmation + idempotency"]
    CONF -- "No" --> APPLY["Allowed navigation/import"]
    USER --> APPLY
    APPLY --> AUDIT["Minimal safe diagnostic event"]
~~~

### 32.2. Kết luận

**Xác thực dữ liệu từ deep link, intent, tệp và ứng dụng ngoài** là công việc liên tục ở nhiều ranh giới, không phải một lần gọi parser. **Android App Links và iOS Universal Links** giúp hệ điều hành định tuyến tới ứng dụng đúng; **Intent/ContentResolver/FileProvider và NSItemProvider/UIDocumentPicker** cấp capability có điều kiện; **typed parsers và bounded staging** chặn dữ liệu sai định dạng hoặc phá tài nguyên; **session, owner, TTL, OAuth state/PKCE và backend ACL** ngăn vượt quyền nghiệp vụ.

Ứng dụng đáng tin cậy phải xử lý đúng cả khi user **đổi tài khoản, hết quyền, mất mạng, provider ngừng cấp file hoặc process bị kill**. Mỗi input phải được kiểm đúng lúc và đúng nơi, dữ liệu bị từ chối không được tạo side effect hay rò qua cache/logs. Mục tiêu cuối không phải làm mọi link/file “mở được”, mà là **chỉ cho phép thao tác hợp lệ, trên dữ liệu đúng chủ sở hữu, với quyền hạn tối thiểu và bằng chứng kiểm thử rõ ràng**.
