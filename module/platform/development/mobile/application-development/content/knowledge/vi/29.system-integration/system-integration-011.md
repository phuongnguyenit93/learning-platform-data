# Kiểm thử các điểm vào ngoài luồng điều hướng thông thường

> **Chương:** Tích hợp hệ điều hành  
> **Phạm vi:** Phát triển và kiểm thử ứng dụng Android/iOS có tương tác với hệ điều hành, ứng dụng khác, trình duyệt, thông báo, tệp, chia sẻ nội dung và dịch vụ bên ngoài. Trọng tâm không chỉ là gọi được một màn hình, mà là **kiểm thử xem mọi điểm vào không đi qua luồng navigation thông thường có duy trì đúng xác thực, ủy quyền, dữ liệu, vòng đời và ý định người dùng hay không**.  
> **Ghi chú thực hành:** Các tài khoản, URL, tệp, sự kiện, số liệu và API giả trong bài là fixture học tập. Ví dụ Kotlin/Swift mô tả kiến trúc và cách test, **chưa được build hoặc xác minh trên thiết bị thực**.

Một ứng dụng hiện trường tên **FieldNotes** có màn hình danh sách biên bản. Trong luồng bình thường, kỹ thuật viên đăng nhập, chọn workspace, mở danh sách rồi chạm một biên bản. Nhưng ứng dụng còn có những đường vào khác: người dùng chạm một **Android App Link** từ trình duyệt; mở **Universal Link** trên iOS; chia sẻ ảnh từ ứng dụng thư viện; chọn tài liệu từ hệ thống; chạm widget/shortcut; nhận phản hồi từ trình duyệt OAuth; mở một biên bản qua thông báo; hoặc khởi chạy tác vụ qua Siri/App Intents.

Những đường vào này có thể xảy ra khi app đã mở, đang ở nền, bị hệ điều hành kết thúc tiến trình, chưa có phiên đăng nhập, đang ở workspace khác hoặc có nhiều cửa sổ. Đặc biệt, **dữ liệu từ bên ngoài không đồng nghĩa với quyền truy cập**. Một URL có mã biên bản trông hợp lệ không cấp quyền xem biên bản; một URI ảnh được chia sẻ không phải đường dẫn tệp đáng tin; một OAuth callback có `code` không có nghĩa phiên đăng nhập đã hoàn thành; một thông báo được chạm không làm backend bỏ qua ACL.

Vì vậy, kiểm thử một điểm vào ngoài luồng cần chứng minh đồng thời:

1. **Hệ điều hành giao sự kiện đến đúng thành phần** theo cấu hình và trạng thái ứng dụng.
2. **Adapter phân tích nguồn vào một cách chặt chẽ**, từ chối dữ liệu bất thường và chỉ chấp nhận hành động được hỗ trợ.
3. **Coordinator không chạy sớm hơn lifecycle**, không điều hướng lặp hoặc mở nhầm cửa sổ sau cold start.
4. **Xác thực, tenant và quyền tài nguyên được kiểm tra tại thời điểm thực hiện**, kể cả với deep link, file share hoặc callback cũ.
5. **Dữ liệu và side effect có kết quả đúng** khi user hủy, OS thu hồi URI grant, thay account, mất mạng hoặc event được giao lại.

## Mục tiêu học tập

Sau khi học, người học có thể:

- Lập danh sách điểm vào từ **Android Intent filters, App Links, notification PendingIntent, share sheet, Storage Access Framework, widgets/shortcuts và OAuth callback**.
- Lập danh sách điểm vào từ **iOS Universal Links, URL schemes, SceneDelegate/SwiftUI lifecycle, share extension, document picker, widgets/App Intents, notifications và background handoff**.
- Phân biệt **external event**, **user action**, **route intent**, **business command** và **authorized content**; không coi một URL, Intent hay `userInfo` là quyền truy cập.
- Thiết kế **entry-point adapter → typed intent → lifecycle-aware coordinator → session/account guard → domain handler → UI hoặc kết quả an toàn**.
- Kiểm thử đúng **cold start, warm start, foreground/background, process death, multi-window/multi-scene, reentrant callback và nguồn không tin cậy**.
- Xử lý đúng **content URI, scoped file URLs, thời hạn quyền đọc, tệp không hợp lệ, MIME giả, đường dẫn độc hại, payload quá lớn và privacy**.
- Xác minh **OAuth redirect state/PKCE/nonce, URI ownership và không tái sử dụng callback cũ**, đồng thời không làm lộ code/token.
- Dùng **test doubles, OS integration tests, backend contract tests và thiết bị thật** với mức kết luận phù hợp.
- Xây ma trận test có **precondition, action, expected, actual, evidence**, bao gồm ca lỗi chứ không chỉ “tap mở được màn hình”.
- Thiết kế bài thực hành có khả năng chứng minh **đúng target, đúng user, không mở sai dữ liệu và không thực hiện side effect hai lần**.

## 1. Điểm vào ngoài luồng điều hướng thông thường là gì?

### 1.1. Luồng chuẩn và luồng ngoài

Luồng chuẩn của một app có thể là:

~~~text
App launcher -> Login -> Workspace -> List -> Detail
~~~

Một luồng ngoài có thể bắt đầu ở giữa:

~~~text
Browser link ---------\
Notification tap ------\
Share sheet ------------> OS adapter -> Entry coordinator
Document picker -------/                    |
Widget/shortcut -------/                     v
OAuth redirect --------/             Session + Account + ACL
                                             |
                                             v
                                       Safe destination
~~~

Điểm vào ngoài không nhất thiết là **Intent từ một app khác**. Một **notification được OS lưu**, **file picker callback**, **widget action** hoặc **kết quả trình duyệt OAuth** cũng có thể được giao vào lúc app không ở đúng màn hình mong đợi. Điểm chung: **đường vào không bắt đầu từ một nút navigation đã được người dùng xử lý đầy đủ trong UI hiện tại**.

### 1.2. Ma trận loại điểm vào Android/iOS

| Nguồn hoặc hành động | Android | iOS/iPadOS | Rủi ro chính cần test |
| --- | --- | --- | --- |
| Link HTTP từ web/email | `ACTION_VIEW`, verified App Links | Universal Links / `NSUserActivity` / `onContinueUserActivity` | URL bị sửa, host sai, quyền resource thay đổi. |
| Custom URL scheme | Intent filter với scheme riêng | `onOpenURL`, `openURLContexts` | Scheme collision, callback giả, input không tin cậy. |
| Thông báo | Activity `PendingIntent`, `onCreate/onNewIntent` | `UNUserNotificationCenterDelegate.didReceive` | Target cũ, tap lặp, account khác, app cold start. |
| Share từ ứng dụng khác | `ACTION_SEND` / `ACTION_SEND_MULTIPLE`, `EXTRA_STREAM` | Share Extension, extension context, App Group khi dùng | URI/file không đáng tin, dữ liệu lớn, scope khác process. |
| Chọn file | `ACTION_OPEN_DOCUMENT`, `ACTION_GET_CONTENT`, Activity Result API | `UIDocumentPickerViewController`, SwiftUI `fileImporter` | Temporary grants, MIME thật khác khai báo, user cancel. |
| Open In / mở tệp | `ACTION_VIEW content://...` khi có filter phù hợp | Document/open-in workflows, document types | Tệp ngoài, sandbox, encoding, ownership. |
| Shortcut/widget | Android shortcuts/Widgets + Intent/PendingIntent | WidgetKit, App Intents, URL/deep link | Invocation từ background, user/target stale, action replay. |
| Assistant/voice | App Actions/Intents nếu tích hợp | Siri/App Intents | Không có UI foreground, action cần xác thực, lời gọi lặp. |
| OAuth/browser auth | Browser/custom tabs → redirect URI | ASWebAuthenticationSession/browser → callback | CSRF, redirect hijack, code reuse, state/PKCE. |
| Background handoff | Worker/service/receiver theo API OS | BGTask, background URLSession events | Không có active UI, process khác/lượt chạy khác, idempotency. |
| Camera/scanner/NFC | Activity Result, camera intent hoặc NFC dispatch | Camera/scan API, Core NFC/user activity khi hỗ trợ | Dữ liệu/định danh từ thiết bị không cấp ACL. |

**Không phải mọi app cần hỗ trợ toàn bộ các mục trong bảng.** Chỉ cấu hình/export/deploy các entry points sản phẩm thật sự dùng; kiểm thử phải xuất phát từ **contract đã công bố**, không từ một giả định “OS luôn gọi callback X”.

### 1.3. Điểm vào và kết quả trả về là hai chiều

Ví dụ:

~~~text
App -> system document picker -> user selects file -> callback returns URI
Other app -> ACTION_SEND -> app receives URI directly
~~~

Cả hai đều đưa nội dung từ ngoài vào app nhưng khác **thời điểm cấp URI permission, API contract, vòng đời và quyền persist**. Không lấy code `takePersistableUriPermission` của `ACTION_OPEN_DOCUMENT` rồi áp máy móc cho `ACTION_SEND`; không coi `fileImporter` là một Share Extension.

### 1.4. Nguồn sự kiện không bằng độ tin cậy

Các giả định **không đúng**:

- “App Link đã verify nên tất cả URL parameters đều an toàn.”
- “Đã nhận từ notification PendingIntent nên người dùng được đọc đối tượng.”
- “Android `content://` chắc chắn là một file ảnh lành tính.”
- “URL từ iOS Share Extension chắc chắn nằm trong sandbox chính.”
- “Có OAuth authorization code nên có thể bỏ qua `state`.”
- “Một app đã mở lần trước nên root navigator vẫn tồn tại khi callback mới đến.”

Các đầu vào này đều cần **validation và trust-boundary checks** riêng.

### 1.5. Bảy thuộc tính một entry point nên có

Một event chuẩn hóa có thể mang:

~~~text
entryId             // identity riêng cho lượt sự kiện, nếu cần
source              // APP_LINK | NOTIFICATION | SHARE | PICKER | ...
intentType          // OPEN_REPORT | IMPORT_FILE | AUTH_CALLBACK | ...
targetId?           // ID nghiệp vụ, nếu có
opaqueContentRef?   // URI/temporary reference, không phải full content
receivedAt          // dùng cho TTL/observability, không phải quyền
sessionGeneration?  // scope để phát hiện account switch
~~~

Đối với URL/tệp nguy hiểm, **chưa được phép parse thành domain command tự động**. `opaqueContentRef` chỉ là tay nắm tham chiếu; phải kiểm tra quyền OS, loại dữ liệu và mục đích trước khi đọc.

### 1.6. Ba mức thành công khác nhau

| Mức | Điều đã quan sát | Chưa chứng minh |
| --- | --- | --- |
| **OS dispatch PASS** | Android/iOS giao sự kiện đúng Activity/scene/delegate. | Payload hợp lệ, user có quyền. |
| **Route resolution PASS** | Adapter/coordinator tạo đúng intent, không race. | Backend cho phép đọc/sửa resource. |
| **Business action PASS** | Resource được phép đã tải hoặc command được xác nhận. | Các nhánh lỗi, app kill và thiết bị khác đều an toàn. |

Một screenshot màn hình R-101 **không chứng minh mọi điểm vào an toàn**. Cần test **negative cases, cross-account, revocation, invalid file, malformed URL và replay**.

## 2. Mô hình đe dọa và các bất biến kiểm thử

### 2.1. Ranh giới tin cậy

~~~mermaid
flowchart LR
    EXT["Ứng dụng khác / Browser / OS"] --> ADAPTER["Platform entry adapter"]
    ADAPTER --> PARSE{"Validate + allowlist"}
    PARSE -->|"Invalid"| SAFE["Safe reject / Inbox"]
    PARSE -->|"Valid"| INTENT["Typed pending intent"]
    INTENT --> READY{"App / scene ready?"}
    READY -->|"Not yet"| WAIT["Bounded pending state"]
    WAIT --> READY
    READY -->|"Yes"| ACCOUNT["Session / account / tenant"]
    ACCOUNT --> ACL["Backend resource ACL / action permission"]
    ACL -->|"Authorized"| DATA["Fetch / import / command"]
    ACL -->|"Denied"| SAFE
    DATA --> UI["Navigate / confirm / show result"]
~~~

Đây là sơ đồ **quyết định ở mức domain**, không khẳng định mọi loại event đều cần network (ví dụ user chọn file có thể chỉ đọc và lưu nháp cục bộ). Nhưng nếu event đòi xem tài nguyên được bảo vệ hoặc thay đổi server, **ACL tại backend** vẫn phải được thực thi cho operation đó.

### 2.2. Checklist bất biến I01–I12

**I01 — Không mở nội dung nhạy cảm từ ID/URL trước xác thực/ACL.** Route hợp lệ về cú pháp vẫn có thể thuộc account khác.

**I02 — Mọi payload và URI từ ngoài đều untrusted.** Validate schema, type, size, scheme/host và file content.

**I03 — Quyền truy cập hệ điều hành khác với quyền nghiệp vụ.** URI grant cho đọc bytes không cấp quyền đăng nội dung vào report của người khác.

**I04 — Cold start không dùng navigator chưa sẵn sàng.** Callback nên handoff cho coordinator và chờ root scene.

**I05 — Một event có thể được giao lại.** Không tạo navigation/side effect trùng khi `onNewIntent`, delegate hoặc callback chạy lại.

**I06 — Không dùng token của account B để hoàn tất công việc của A** hoặc tự coi callback A là thuộc B.

**I07 — User hủy là trạng thái hợp lệ.** Picker cancel không phải file rỗng; OAuth cancel không phải login thành công.

**I08 — Phân biệt 401/403/404/410/offline/timeout và invalid input.** Không retry vô hạn hoặc bịa data.

**I09 — Không mở arbitrary URL/file trong thành phần quyền cao.** Avoid webview JS bridges, path traversal, unsafe intents.

**I10 — File handle/grant có thời hạn và scope.** Không dựa permission cache/đường dẫn vừa lấy được mãi mãi.

**I11 — Không ghi secrets/full payload vào notifications, logs, route arguments hay analytics.**

**I12 — Business side effect cần authorization + idempotency**, không được kích hoạt chỉ vì OS gọi handler.

### 2.3. Vì sao kiểm tra client không đủ?

Một app export Activity nhận `reportId=R-101`. Client có thể kiểm tra regex và `isLoggedIn=true`, nhưng user B vẫn không được đọc R-101 của tenant A. Phải:

~~~text
GET /reports/R-101
Authorization: session token for active user B
Server: authenticate B -> check object-level READ -> deny
~~~

**Không đưa `requestedUserId=A` trong query rồi để backend tin đó là actor**. Backend quyết định actor từ credential được xác minh và kiểm tra quyền tới resource. Với file import, backend cũng phải authorize đích lưu `reportId` khi nhận upload.

### 2.4. Cấu hình không được làm tăng bề mặt tấn công không cần thiết

Android `android:exported` trên Activity/Receiver/Service được đặt đúng intent filter/OS requirements. Chỉ export component cần nhận input bên ngoài; internal Activity có thể giữ non-exported. iOS custom schemes/Associated Domains/extension points cũng chỉ khai báo các loại thực sử dụng.

**Đăng ký nhiều URL schemes và intent filters “cho tiện” có thể tạo thêm điểm bị gọi từ app khác**, ảnh hưởng bảo mật và testing cost. Với điểm vào đã public, không có cách “tin rằng chỉ app bạn gọi” nếu OS cho phép nguồn ngoài kích hoạt.

### 2.5. Các mục không phải lệnh tự mở màn hình

Không auto-navigate khi:

- Nhận push trong foreground nhưng user chưa tap.
- Nhận file share trước khi user chọn report đích.
- Có NFC/QR data chưa được parse/confirm.
- Background URLSession hoàn tất upload.
- App được hệ thống launch chỉ để xử lý background tasks.

Một background event có thể cập nhật inbox/repository, nhưng **không được tự phá UI task của người dùng**. Xác định rõ loại input nào là **explicit user navigation intent**.

## 3. Kiến trúc điều phối và chiến lược kiểm thử theo tầng

### 3.1. Đường xử lý chung

~~~text
OS callback / Activity Intent / Extension / UserActivity
    -> PlatformAdapter (extract, validate raw fields)
    -> CanonicalEntryEvent (typed, minimal)
    -> EntryCoordinator (bounded queue/TTL/session generation)
    -> DomainGuard (auth, owner, permissions, state)
    -> FeatureHandler (read/import/action)
    -> NavigationHost / Domain outcome
~~~

Adapter nền tảng chỉ xử lý **cách nhận event**. Business guard ở repository/service được dùng chung cho luồng chuẩn và luồng ngoài. Nếu một màn hình có hai cách vào, **không viết một màn hình “được mở từ notification” bỏ qua kiểm tra dữ liệu**.

### 3.2. Kiểu domain cho các điểm vào

Ví dụ đơn giản:

~~~kotlin
sealed interface ExternalEntry {
    data class OpenReport(
        val reportId: String,
        val ownerHint: String?
    ) : ExternalEntry

    data class ImportFile(
        val opaqueContentUri: String,
        val claimedMime: String?
    ) : ExternalEntry

    data class CompleteAuth(
        val correlationId: String
    ) : ExternalEntry

    data object OpenInbox : ExternalEntry
}
~~~

**Không đính raw OAuth code, access token hoặc toàn bộ file bytes vào navigation state**. `correlationId` tham chiếu một pending auth transaction do app tạo trước đó, đã được lưu/bảo vệ theo contract. URI cũng không đồng nghĩa được phép mở hay an toàn; tầng file adapter giữ trách nhiệm kiểm tra grant và content.

### 3.3. Pending route không được tồn tại vô hạn

Một event lưu trong queue có thể có:

~~~text
eventId: opaque-event-id
source: APP_LINK
target: REPORT/R-101
requiredAccount: A (hint, not authorization)
receivedAt: T0
expiresAt: T1
status: WAITING_FOR_SESSION
ownerScene: scene-A (if applicable)
generation: 8
~~~

Nếu user chọn hủy, login B, report bị xóa, navigation host bị destroy hoặc deadline trôi qua, cần xử lý **cancel/expire/supersede**. Một callback cũ không được cướp màn hình sau khi user chuyển sang tác vụ khác.

### 3.4. Đơn vị kiểm thử và bằng chứng tương ứng

| Tầng | Test double / môi trường | Kết quả có thể chứng minh |
| --- | --- | --- |
| **Parser unit** | Raw Intents/URLs/userInfo giả | Validate, allowlist, decoding, boundaries. |
| **Coordinator unit** | Fake navigator/session/clock | Queue, duplicate event, account switch, late response. |
| **Content adapter unit** | Fake URI provider/file URL | MIME/size/permission errors và lifecycle abstraction. |
| **Android instrumentation** | ActivityScenario, Espresso/UIAutomator, test Intents | Component launch, Intent flags, back stack, URI grants trong môi trường thử. |
| **iOS integration/UI** | XCTest/XCUITest, test URLs/scene/extension | Callback handoff, UI lifecycle, document picker behavior khi có automation. |
| **Backend contract** | Authenticated fake/staging API | ACL per-object, 401/403/404, idempotent commands. |
| **Real-device/platform** | Device/OS variants | Verified App Links/Universal Links, picker, share, OAuth browser, shortcuts theo các điều kiện cụ thể. |
| **Security/privacy review** | Threat model + log/payload inspection | Exposed components, injected input, token leakage, shared storage/retention. |

**Một unit test gọi trực tiếp `parseUrl()` không chứng minh Android App Link đã được OS verify hoặc iOS Universal Link đã mở app.** Ngược lại, tap link mở app không chứng minh backend có object-level ACL.

### 3.5. Tái hiện bốn trạng thái ứng dụng

| Trạng thái | Cách nghĩ khi test | Rủi ro |
| --- | --- | --- |
| Foreground, root đã sẵn sàng | Event đến trong lúc user đang làm việc | Gây mất draft, unsolicited navigation. |
| Warm/background, process sống | OS kích hoạt lại Activity/scene | Callback mới/old stack, stale session. |
| Cold start, không có process | App được tạo từ điểm vào | Navigator chưa có, migrate DB/auth chưa xong. |
| Sau process death/restore | Chỉ dữ liệu đã persist còn tồn tại | Pending intent mất hoặc stale; cached content vượt quyền. |

**Force-stop/force-quit không giống process death do OS quản lý**. Không hứa mọi external trigger có thể đánh thức app khi user đã chủ động chấm dứt, và không dùng `force-stop` test như bằng chứng đầy đủ cho mọi chế độ dispatch.

### 3.6. Một test spec phải ghi nguồn kích hoạt thực

Mẫu:

~~~text
Test ID:
Platform / OS / target / build:
Entry source: APP_LINK | SHARE | FILE_PICKER | ...
App state: FOREGROUND | BACKGROUND | COLD_START | RESTORED
Active account / tenant:
Payload / URI contract: synthetic fixture
Expected callback/target:
Expected authorization/business result:
Expected navigation/back stack:
Actual + evidence:
Result: PASS / FAIL / NOT RUN
Unverified limits:
~~~

Tránh ghi “Deep links PASS” khi chỉ gọi một deep link parser trong unit test. **Evidence cần ghi đúng tầng đã chạy**, đặc biệt với OS dispatch, file grants và security-sensitive routes.

## 4. Android App Links, URI schemes và exported Activity

### 4.1. Một link có ít nhất ba quyết định

Ví dụ người dùng mở:

~~~text
https://fieldnotes.example/reports/R-101
~~~

Hệ thống phải xác định:

1. **OS dispatch:** App nào được hệ điều hành chọn mở link? Domain verification/manifest/user preferences có ảnh hưởng.
2. **Route parsing:** `/reports/R-101` có thuộc allowlist của app và ID đúng định dạng?
3. **Authorization:** Actor hiện tại có quyền đọc R-101 không?

**Domain verified chỉ hỗ trợ quyết định (1)**. Link đã verify không bảo đảm quyết định (2), (3).

### 4.2. Manifest minh họa App Link

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="fieldnotes.example"
            android:pathPrefix="/reports/" />
    </intent-filter>
</activity>
~~~

`fieldnotes.example` chỉ là domain giả. Với sản phẩm thật, domain cần cấu hình **Digital Asset Links** tại website đã kiểm soát, certificate fingerprints đúng build/signing configuration và thử trạng thái verification trên target OS. Một manifest hợp lệ **không chứng minh server association file đã cấu hình thành công**.

### 4.3. Parser Kotlin cho route báo cáo

~~~kotlin
import android.content.Intent
import android.net.Uri

sealed interface EntryParseResult {
    data class OpenReport(val id: String) : EntryParseResult
    data object Unsupported : EntryParseResult
}

fun parseReportAppLink(intent: Intent?): EntryParseResult {
    if (intent?.action != Intent.ACTION_VIEW) {
        return EntryParseResult.Unsupported
    }
    val uri: Uri = intent.data
        ?: return EntryParseResult.Unsupported
    if (uri.scheme != "https" ||
        uri.host != "fieldnotes.example" ||
        uri.userInfo != null ||
        uri.port != -1) {
        return EntryParseResult.Unsupported
    }
    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "reports") {
        return EntryParseResult.Unsupported
    }
    val id = segments[1]
    if (!id.matches(Regex("[A-Za-z0-9_-]{1,80}"))) {
        return EntryParseResult.Unsupported
    }
    if (uri.fragment != null || uri.query != null) {
        return EntryParseResult.Unsupported
    }
    return EntryParseResult.OpenReport(id)
}
~~~

Ví dụ từ chối query/fragment để làm rõ contract **ID-only**; một API thật có thể cho phép query tham số được allowlist, nhưng **không tự nhận token/redirect URL** mà không có đặc tả. `Uri.pathSegments` trả các segment đã decode; test kỹ encoded slash, dot segments, Unicode, path quá dài và duplicate parameters theo parser/version đang dùng.

**`EntryParseResult.OpenReport` mới chỉ là intent đã parse**. Không trả `AuthorizedReport` hoặc navigate thẳng; tầng repository cần kiểm tra session, tenant, backend `READ_REPORT`.

### 4.4. Custom schemes: không coi scheme là bí mật

~~~text
fieldnotes://report/R-101
~~~

Custom URL schemes có thể được nhiều app đăng ký trong một số hệ điều hành hoặc có quy tắc resolution khác nhau; **không được xem scheme là một chứng chỉ nguồn gửi**. Nếu nhận OAuth redirect qua custom scheme, phải dùng `state/PKCE` và transaction ownership; nếu dùng để mở report, vẫn phải check ACL. Ưu tiên verified HTTPS links khi use case/platform hỗ trợ nhưng không loại bỏ validation.

### 4.5. Activity entry points khi cold/warm start

~~~kotlin
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        acceptEntry(intent)
        // Install Compose root/NavigationHost separately.
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptEntry(intent)
    }

    private fun acceptEntry(intent: Intent?) {
        when (val parsed = parseReportAppLink(intent)) {
            is EntryParseResult.OpenReport ->
                entryCoordinator.submitOpenReport(parsed.id)
            EntryParseResult.Unsupported -> Unit
        }
    }
}
~~~

`entryCoordinator` là dependency **chưa khai báo trong snippet**, và code này chỉ trình bày vị trí handoff. `onNewIntent` có xảy ra không còn phụ thuộc flags/launch mode; **phải test cả hai đường**, không chỉ Activity được tạo lần đầu. Coordinator cần dedup theo identity của **lượt sự kiện**, không xóa khả năng user mở lại cùng ID ở lần chạm mới.

### 4.6. Tránh notification trampoline và back stack lạ

Nếu event là notification tap, content `PendingIntent` thường nên hướng tới Activity thích hợp, không qua một receiver/service mở Activity không đúng hạn chế Android 12+. Nếu app có một Activity với Compose NavHost, kiểm tra `launchSingleTop`, `popUpTo`, Back behavior. Nếu dùng nhiều Activities, kiểm tra `TaskStackBuilder` hoặc task affinities theo cấu trúc thực.

**Back stack đúng không có nghĩa quyền truy cập đã đúng.** Màn hình detail phải guard như nhau khi mở từ launcher, App Link, notification và restored navigation state.

### 4.7. Thử dispatch App Links trên Android

Một kiểm thử thủ công/thiết bị có thể sử dụng:

~~~sh
adb shell am start -W -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d 'https://fieldnotes.example/reports/R-101'
~~~

Lệnh là **ví dụ chạy trên môi trường Android có adb và app đã cài**; có thể xuất hiện chooser/browser tùy association/user preferences. Ghi `OS version`, package/build, verified state, callback nhận, ID parse, account, response ACL và UI. **Một `am start` ép dispatch thành công không tự chứng minh browser production luôn chọn app**, và có thể khác hành vi user click thực.

### 4.8. Các ca URL độc hại cần test

~~~text
https://fieldnotes.example/reports/R-101     -> allowed syntax
https://evil.example/reports/R-101           -> reject
http://fieldnotes.example/reports/R-101      -> reject if HTTPS-only
https://fieldnotes.example/reports/          -> reject missing ID
https://fieldnotes.example/admin/            -> reject
https://fieldnotes.example/reports/R-101?redirect=https://evil.example
                                              -> reject unsupported query
fieldnotes://report/R-101                     -> separate scheme/parser
~~~

Thử thêm **encoded traversal, percent decoding lỗi, Unicode normalization, embedded credentials, nhiều dấu slash, port lạ, cực dài và control characters**. Chỉ assert những URL nằm trong **contract parser cụ thể**; không ép một biểu thức regex phổ quát cho mọi ứng dụng.

### 4.9. Kiểm thử Activity exported

Nếu MainActivity có `android:exported=true` để nhận links hoặc launcher:

- Bảo đảm không expose internal administrative operations chỉ qua Intent extras.
- Có allowlist `ACTION_VIEW`/host/route và schema.
- Dùng explicit Intent cho internal navigation khi cần.
- Không tin `intent.getBooleanExtra("authorized", true)`.
- Với `content://` đầu vào, kiểm tra URI grants và không đọc arbitrary provider vượt nhu cầu.
- Với broadcast/services, chỉ export nếu use case cần, áp permission/restrictions nếu phù hợp.

Test **component được bên khác gọi trực tiếp**, không chỉ test browser UI. Một component export là một trust boundary dù người dùng thường không nhìn thấy nó.

## 5. Android ACTION_SEND, ACTION_VIEW và URI do ứng dụng khác cung cấp

### 5.1. Share sheet không đưa một file path đáng tin

Android share có thể gửi:

~~~text
ACTION_SEND:
  type = image/jpeg
  EXTRA_STREAM = content://provider/item/123
  FLAG_GRANT_READ_URI_PERMISSION

ACTION_SEND_MULTIPLE:
  multiple content URIs (EXTRA_STREAM / ClipData)

ACTION_SEND (text):
  EXTRA_TEXT = arbitrary text
~~~

**`content://` là định danh trong ContentProvider**, không tương đương đường dẫn Linux/Windows có thể tự đọc bằng `File(uri.path)`. App nhận phải dùng `ContentResolver`, quyền URI được cấp và protocol provider tương ứng; URI có thể hết hiệu lực sau lifecycle hoặc bị provider từ chối.

### 5.2. Manifest share-target có thể mở rộng bề mặt nhận dữ liệu

~~~xml
<intent-filter>
    <action android:name="android.intent.action.SEND" />
    <category android:name="android.intent.category.DEFAULT" />
    <data android:mimeType="image/*" />
</intent-filter>

<intent-filter>
    <action android:name="android.intent.action.SEND_MULTIPLE" />
    <category android:name="android.intent.category.DEFAULT" />
    <data android:mimeType="image/*" />
</intent-filter>
~~~

Đây là **fragment trong Activity** được export khi làm share target, không phải manifest hoàn chỉnh. Chỉ khai báo MIME mà feature hỗ trợ; `image/*` không đồng nghĩa mọi dạng ảnh có thể decode an toàn. Với file PDF/text/share URL, phải có contract và đường xử lý riêng.

### 5.3. Parse Intent nhưng không đọc file ngay khi nhận

~~~kotlin
import android.content.Intent
import android.net.Uri

sealed interface IncomingShare {
    data class SingleUri(val uri: Uri) : IncomingShare
    data class MultipleUris(val uris: List<Uri>) : IncomingShare
    data class PlainText(val text: String) : IncomingShare
    data object Invalid : IncomingShare
}

@Suppress("DEPRECATION")
fun parseShare(intent: Intent): IncomingShare {
    return when (intent.action) {
        Intent.ACTION_SEND -> {
            val uri = intent.getParcelableExtra<Uri>(
                Intent.EXTRA_STREAM
            )
            val text = intent.getStringExtra(Intent.EXTRA_TEXT)
            when {
                uri != null -> IncomingShare.SingleUri(uri)
                !text.isNullOrBlank() && text.length <= 4096 ->
                    IncomingShare.PlainText(text)
                else -> IncomingShare.Invalid
            }
        }
        Intent.ACTION_SEND_MULTIPLE -> {
            val list = intent.getParcelableArrayListExtra<Uri>(
                Intent.EXTRA_STREAM
            ) ?: return IncomingShare.Invalid
            if (list.isEmpty() || list.size > 10) {
                IncomingShare.Invalid
            } else {
                IncomingShare.MultipleUris(list.toList())
            }
        }
        else -> IncomingShare.Invalid
    }
}
~~~

**API note:** `getParcelableExtra(name)` và array-list overload trong snippet thuộc đường tương thích cũ; Android API 33+ có overload typed `getParcelableExtra(name, Uri::class.java)` và typed list API. Production cần **nhánh theo API level hoặc AndroidX compat**; không coi `@Suppress("DEPRECATION")` là lý do bỏ bảo trì. Một số nguồn dùng `ClipData` thay cho `EXTRA_STREAM`, vì vậy adapter thật phải hỗ trợ các hình thức provider/OS đã cam kết, với giới hạn số lượng.

### 5.4. Kiểm tra permission trước khi mở input stream

Một URI từ ứng dụng khác có thể:

- Được grant quyền đọc tạm theo `FLAG_GRANT_READ_URI_PERMISSION`.
- Bị thu hồi hoặc không hợp lệ khi app reopen sau process death.
- Trả lỗi `SecurityException`, `FileNotFoundException`, `IOException`.
- Trả metadata sai hoặc thiếu length/MIME.
- Cung cấp stream lớn hơn nhiều so với `OpenableColumns.SIZE`.

**Không gọi `takePersistableUriPermission` trên mọi share URI.** Persistable grants chỉ có khi provider/flow thực sự cho phép; `ACTION_SEND` không hứa như `ACTION_OPEN_DOCUMENT`. Với share ngắn hạn, nếu cần xử lý sau khi process chết, **copy bounded dữ liệu vào app-private staging** khi permission còn hợp lệ, xác thực định dạng và quản lý retention/cleanup.

### 5.5. Đọc giới hạn bytes, không dùng readBytes vô hạn

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.IOException
import java.io.OutputStream

fun copyBounded(
    resolver: ContentResolver,
    source: Uri,
    destination: OutputStream,
    limitBytes: Long
): Long {
    require(limitBytes > 0)
    val input = resolver.openInputStream(source)
        ?: throw IOException("NO_STREAM")
    return input.use { stream ->
        val buffer = ByteArray(8192)
        var total = 0L
        var consecutiveEmptyReads = 0
        while (true) {
            val count = stream.read(buffer)
            if (count < 0) break
            if (count == 0) {
                consecutiveEmptyReads++
                if (consecutiveEmptyReads >= 16) {
                    throw IOException("STREAM_STALLED")
                }
                continue
            }
            consecutiveEmptyReads = 0
            if (total > limitBytes - count) {
                throw IOException("FILE_TOO_LARGE")
            }
            destination.write(buffer, 0, count)
            total += count
        }
        total
    }
}
~~~

**Giới hạn của ví dụ:** function không tự đóng `destination`, không atomic-commit file hoặc validate file content; caller phải dùng **temporary file**, xóa phần copy dở khi error, đóng/flushing theo storage protocol, kiểm tra **MIME magic bytes/decoder** trong sandbox và chỉ ghi reference vào repository sau khi copy hoàn chỉnh. Ví dụ từ chối 16 lần đọc trả 0 liên tiếp để tránh busy loop, nhưng **không thay thế timeout/cancellation deadline** khi provider block ngay trong một lời gọi `read()`. Khi user hủy hoặc account đổi, không tiếp tục upload tệp đã nhận vào workspace khác.

### 5.6. MIME type là dữ liệu gợi ý, không phải đảm bảo

~~~text
Intent.type = "image/png"
ContentResolver.getType(uri) = "image/png"
Stream bytes = một file giả mạo / dữ liệu không phải PNG
~~~

Không tin extension `.png` hoặc declared MIME để gọi các bộ xử lý nguy hiểm. Cần **content sniffing an toàn, decoder được cập nhật, giới hạn kích thước/tài nguyên, chống zip bomb/decompression bomb** và policy đối với PDF/ZIP/Office documents nếu hỗ trợ. Nếu ứng dụng upload nguyên file lên backend, server cũng phải kiểm tra MIME/content/AV theo mức rủi ro.

### 5.7. Nhập vào một báo cáo đòi kiểm tra quyền sau khi đọc file

Một file URI chỉ nói hệ điều hành cho app đọc một số bytes. Nếu user chọn đính vào R-101, workflow phải:

~~~text
Incoming share (untrusted URI)
  -> validate type + bounded copy to private temp
  -> choose active account + report destination
  -> ensure user confirms report, avoid stale selection
  -> backend authorizes WRITE_ATTACHMENT on R-101
  -> upload with idempotency + size/content validation
  -> server ACK, update UI
~~~

**Không tự đính file vào “lastOpenedReportId” trong singleton** khi share từ app ngoài. Last report có thể thuộc account đã logout hoặc bị mất quyền. Khi pending share mất do process death, UI nên yêu cầu user chọn lại thay vì âm thầm upload sang nơi đoán được.

### 5.8. Mười kiểm tra cần có cho share-target

1. `ACTION_SEND` một ảnh hợp lệ.
2. `ACTION_SEND_MULTIPLE` nhiều ảnh nhưng số lượng trong hạn.
3. URI không có grant hoặc provider trả `SecurityException`.
4. URI tồn tại nhưng `openInputStream=null`.
5. Declared MIME khác magic bytes.
6. Metadata size báo 1 MB nhưng stream vượt giới hạn.
7. Provider chậm hoặc hủy stream giữa chừng.
8. User rời app trước khi chọn report đích.
9. Account A logout, account B login trước callback.
10. Process death sau khi copy temp nhưng trước commit metadata.

Đối với test permission, cần **provider/test app thực** khi muốn khẳng định OS grant/revoke behavior; fake stream chỉ chứng minh adapter đã phân loại `IOException/SecurityException` đúng.

## 6. Android document picker và Activity Result API

### 6.1. ACTION_OPEN_DOCUMENT khác ACTION_GET_CONTENT

| Flow | Mục tiêu thường gặp | Quyền/lifecycle |
| --- | --- | --- |
| `ACTION_GET_CONTENT` | Chọn nội dung để **nhập/copy** vào app. | Quyền đọc thường tạm, không hứa persistable grant. |
| `ACTION_OPEN_DOCUMENT` | Chọn tài liệu qua Storage Access Framework, có thể muốn **truy cập lâu dài**. | Persistable permission có thể được giữ theo contract/flags nếu flow cho phép. |
| `ACTION_CREATE_DOCUMENT` | User chọn nơi xuất/ghi tài liệu mới. | Có grant viết tới document do user chọn, không tùy tiện ghi nơi khác. |
| `ACTION_OPEN_DOCUMENT_TREE` | User chọn một thư mục qua SAF trong phạm vi OS cho phép. | Quyền tree có giới hạn và hạn chế OS/version; cần kiểm tra mục đích. |

Không dùng quyền đọc toàn bộ storage chỉ vì muốn chọn **một** ảnh/tài liệu. Với ảnh/video, cân nhắc **system Photo Picker** theo API/deployment targets để giảm quyền rộng; đừng giả Photo Picker grant giống hệt `ACTION_OPEN_DOCUMENT`.

### 6.2. Kotlin Activity Result: chọn file

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import android.net.Uri

@Composable
fun DocumentPickerEntry(
    onUriSelected: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) onUriSelected(uri)
        // null means user cancelled or no selection.
    }
    // UI button/onClick should call:
    // picker.launch(arrayOf("application/pdf"))
}
~~~

**Ví dụ trích về callback**, chưa có Button hoàn chỉnh. `onUriSelected` cần chuyển URI tới repository/content adapter, **không tự đọc bytes trong composable**, không giả URI hợp lệ mãi sau callback.

### 6.3. Persistable URI grant khi thật sự có

~~~kotlin
import android.content.ContentResolver
import android.content.Intent
import android.net.Uri

fun persistDocumentReadGrant(
    resolver: ContentResolver,
    uri: Uri
): Boolean = try {
    resolver.takePersistableUriPermission(
        uri, Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
    true
} catch (e: SecurityException) {
    false
}
~~~

Chỉ gọi với URI đến từ **flow được phép cấp persistable grant**, chẳng hạn SAF `ACTION_OPEN_DOCUMENT` theo hợp đồng của provider/OS, và chỉ dùng các mode được cấp. **Return false không có nghĩa file không tồn tại**, mà có thể chưa có grant hoặc flow không cho phép. `takePersistableUriPermission` không giữ được permission qua uninstall/clear data và có thể bị user/provider thu hồi; cần fallback để chọn lại.

### 6.4. Activity Result callback khi app recreation

Khi Activity bị recreate, contract/result callback cần được đăng ký **ổn định, vô điều kiện** theo lifecycle tương ứng; không tạo launcher vào một nhánh `if (isLoggedIn)` thay đổi thứ tự registration tùy account nếu nhiều launchers. Với Compose, dùng API `rememberLauncherForActivityResult` đúng composable lifecycle. Sau process death, **không mặc định internal upload state hoặc bytes đã đọc còn tồn tại**; nếu cần tiếp tục, lưu một **app-private staged copy** cùng job metadata bền theo policy.

### 6.5. User cancel và quyền đọc bị thu hồi

Picker cancel thường trả `null` hoặc callback cancellation theo API. UI nên quay lại màn hình hiện tại **không tạo tệp giả `empty.pdf`**, không reset bản nháp khác, không coi cancel là 403 backend. Nếu URI được lưu nhưng về sau không đọc được:

- Báo “Tệp đã không còn khả dụng, vui lòng chọn lại”.
- Không tự yêu cầu quyền storage rộng hoặc quét toàn bộ thiết bị.
- Không upload một tệp cache thuộc account cũ.
- Giữ thay đổi text/form chưa bị ảnh hưởng.

### 6.6. Chứng minh picker là nguồn tệp thật

Unit test một `Uri.parse("content://...")` không chứng minh user đã cấp quyền đọc. Để test SAF:

1. Dùng document provider/test fixture cho phép kiểm soát content/metadata.
2. Mở picker trên Android emulator/device theo OS targets.
3. Chọn file, assert callback URI và đọc stream được trong phạm vi grant.
4. Nếu persist permission theo policy, thử app process restart/reopen.
5. Thu hồi grant/provider xóa file, assert fallback chọn lại.
6. Chạy cancel, file lớn, MIME sai, stream ngắt và account switch.

**“File selected” không đồng nghĩa “file imported/validated”**. Domain result chỉ thành công khi dữ liệu đã được kiểm tra và lưu theo ranh giới transaction thích hợp.

## 7. Android notification, shortcut, widget và những Intents không xuất phát từ màn hình

### 7.1. Nhận notification khác với người dùng chạm

Một ứng dụng có thể nhận FCM data/notification messages khi foreground/background theo contract FCM/OS. **Nhận một push không phải user intent điều hướng**. Khi người dùng chạm một notification, hệ điều hành thực thi `PendingIntent` đã cấu hình, có thể khởi chạy Activity khi app cold start.

Thử riêng:

~~~text
Event A: message delivered while app foreground -> no auto navigation
Event B: user taps displayed notification -> target intended route
Event C: OS delivers same tap/new intent while existing Activity alive
Event D: user taps stale notification after logout/account switch
~~~

Lý do tách là **delivery, presentation, user interaction và authorization** có trạng thái khác nhau. Không kết luận “notifications integration PASS” chỉ vì `FirebaseMessagingService.onMessageReceived` được gọi.

### 7.2. PendingIntent identity và extras

~~~kotlin
val open = Intent(context, MainActivity::class.java).apply {
    action = "com.example.fieldnotes.OPEN_REPORT"
    putExtra("report_id", reportId)
    putExtra("notification_id", notificationId)
}
val pending = PendingIntent.getActivity(
    context,
    stableRequestCode,
    open,
    PendingIntent.FLAG_UPDATE_CURRENT or
        PendingIntent.FLAG_IMMUTABLE
)
~~~

`context`, `reportId`, `notificationId` và `stableRequestCode` là biến của ứng dụng; snippet cần imports/lifecycle hoàn chỉnh khi tích hợp. **`Intent` extras không phải thành phần đáng tin để phân biệt mọi PendingIntent khi Android matching**. Nếu hai notification có cùng component/action/data/type/requestCode, `FLAG_UPDATE_CURRENT` có thể thay extras của token cũ, khiến tap N-101 mở R-202. Kiểm thử phải tạo **hai notification cùng tồn tại và chạm từng cái**, không chỉ so hai Intent trong bộ nhớ.

### 7.3. FLAG_IMMUTABLE và các action

Với content tap không cần external fill-in, `FLAG_IMMUTABLE` là lựa chọn an toàn. `FLAG_MUTABLE` chỉ khi workflow thật cần, ví dụ một số remote input actions; khai báo đúng theo target API/SDK. `FLAG_UPDATE_CURRENT` cho phép **bên tạo** cập nhật một PendingIntent trùng identity, không có nghĩa bên gửi được sửa Intent khi immutable.

Một notification có action “Phê duyệt” hoặc “Xóa” phải được xem là **domain mutation**, không phải điều hướng:

~~~text
Tap body -> OPEN_REPORT (read, guarded)
Action MARK_READ -> authenticated/idempotent command
Action APPROVE -> authorization + version + confirmation
Action DISMISS -> presentation action, not necessarily server delete
~~~

Không thực thi mutation nhạy cảm chỉ vì Intent extras có `approved=true`; backend phải kiểm tra actor/ACL và version. **Một notification có thể được bấm nhiều lần hoặc callback bị retry**.

### 7.4. Shortcuts có thể giữ target cũ

Dynamic/pinned shortcuts có thể chứa một Intent mở R-101. Người dùng vẫn có thể bấm sau khi:

- R-101 đã xóa.
- Workspace thay đổi.
- Người dùng A logout và B login.
- API phiên bản mới đổi route.
- App được cập nhật/reinstalled với state khác.

Đừng đưa quyền vào shortcut label/Intent. Khi nhận, xử lý như **untrusted route hint** với parser/version, session/account và backend ACL. Label shortcut nên giảm dữ liệu nhạy cảm nếu có thể xuất hiện trên home screen.

### 7.5. App Widgets và pending interaction

Một widget trên Android có thể hiển thị số việc đang chờ và có nút mở inbox/report. Với tap:

- Dùng explicit/controlled `PendingIntent` theo API widget framework.
- Phân biệt nhiều widget instances/target identities, tránh collision.
- Không đặt full report data/token vào widget extras/RemoteViews.
- Nếu widget chạy khi app process không có, entry handler khôi phục session/coordinator như cold start.
- Backend vẫn check ACL.

Widget có thể hiển thị trên **home/lock surfaces** tùy OS; có thể nhìn thấy bởi người không phải user đang login. Chọn thông tin tóm tắt không nhạy cảm hoặc che theo policy. **Widget update không tự là user tap**; không tự kéo app lên foreground chỉ vì update data.

### 7.6. Voice assistant/App Actions, NFC và QR

Nếu app nhận một **assistant invocation** như “mở việc R-101”, hoặc dữ liệu từ NFC/QR, đó cũng là **input bên ngoài**:

- Validate action/parameter theo schema và kích thước.
- Không lấy tên nói tự do rồi mở một tài nguyên mơ hồ không xác nhận.
- Với QR, không tự follow arbitrary URL hoặc thực thi URI chứa `javascript:`/unsafe scheme.
- Với NFC, định dạng NDEF/tech dispatch có version/permission/OS behavior riêng.
- Nếu thao tác nguy hiểm, yêu cầu user confirmation hoặc authentication phù hợp.
- Backend thực thi resource ACL/command permission.

**Quy tắc “có ID hợp lệ = được phép” sai với mọi kênh**, không chỉ notifications.

### 7.7. Background receiver hoặc service không phải navigation host

Một receiver được kích hoạt từ OS có thể không có Activity/Compose host. Android hạn chế background Activity starts và notification trampolines theo phiên bản. Nếu event mang dữ liệu cập nhật:

~~~text
Receiver/service -> validate -> durable repository/work schedule
                                   |
                                   v
                            UI reads state later
~~~

Đừng cố gọi `startActivity` từ mọi background receiver để mở detail. Với work nền, dùng WorkManager/foreground service hoặc cơ chế được Android cho phép theo loại tác vụ/SDK thực, và tránh **bypass background restrictions**.

### 7.8. Thử nhiều nguồn trên cùng một target

Với R-101:

~~~text
App Link R-101
Notification R-101
Shortcut R-101
Widget tap R-101
Internal list row R-101
~~~

Đích UI có thể giống nhau nhưng mỗi source phải qua **cùng authorization guard**. Thử với actor A có quyền và actor B không có quyền; nếu một nguồn mở được R-101 dưới B, đó là **broken authorization path**, dù các nguồn khác an toàn.

## 8. Android lifecycle, task stack, URI grant và process death

### 8.1. Một external event có thể đến nhiều lần trong đời app

Trên Android, một Intent có thể:

- Tạo Activity qua `onCreate` khi cold start.
- Đi qua `onNewIntent` khi Activity hiện có được reuse theo flags/launch mode.
- Gây một Activity instance mới trong task stack.
- Được đọc lại từ `activity.intent` hoặc saved state sau recreation.

Do đó `onResume` không phải chỗ “xử lý lại mọi Intent chưa từng biết” mà không có event consumption. Cần **exactly-once navigation effect per one callback/event** trong điều kiện test, nhưng user vẫn được chủ động mở cùng report ở lần tap khác.

### 8.2. Đợi root navigation sẵn sàng

~~~text
OS dispatch -> MainActivity.onCreate
  -> parse untrusted intent
  -> submit PendingEntry
  -> initialize DB/migrations, session
  -> create Compose NavHost
  -> choose active account
  -> authorize target
  -> navigate/render
~~~

Nếu code gọi `navController.navigate("report/R-101")` trước khi graph được cài, có thể crash hoặc bỏ mất event. Tại production, **entry coordinator không giữ reference đến Activity/NavController cũ**; UI host đăng ký/nhận pending event khi ready.

### 8.3. Phân biệt route state và business state

Một pending route gồm `targetType, targetId, source, eventId, generation` có thể persist tối thiểu nếu cần qua process death. Nhưng:

- Không persist full report/credentials trong nav args.
- Không coi pending route đã từng authorized là còn quyền sau restart.
- Nếu document URI grant mất, route import phải yêu cầu user chọn lại.
- Nếu OAuth state/session bị mất, callback không được tự đăng nhập.

**Dữ liệu cần khôi phục khác nhau theo nguồn**. Một report ID có thể được re-fetch; một URI grant hoặc browser auth transaction cần contract quyền/thời gian riêng.

### 8.4. Tách ActivityResult khỏi Intent mở app

Picker/permission/camera có thể là **callback của activity result contract** sau khi app tự khởi chạy một external activity. App Links/Share Intents là **entry event từ ngoài app**. Cả hai có thể cùng đi vào repository nhưng không có cùng semantics:

| Câu hỏi | Incoming Intent | ActivityResult |
| --- | --- | --- |
| Ai khởi tạo giao dịch? | App khác/OS/user từ ngoài. | Chính app yêu cầu hệ thống hoặc app khác. |
| Có correlation/pending request ID? | Có thể chỉ có source metadata. | Thường gắn với launcher/contract đã đăng ký. |
| Có thể user cancel? | Có, nhưng signal khác theo source. | Callback null/canceled theo contract. |
| Có thể persist grant? | Tùy source/grant. | Tùy contract (ví dụ SAF), không tự suy. |
| Restore qua process death | Parse event khi OS giao và recheck. | Cần registration/lifecycle và data recovery đúng API. |

### 8.5. Kiểm thử task stack, Back và unsaved state

Một mẫu lỗi:

~~~text
Foreground: user đang sửa form R-202, chưa lưu.
App Link: mở R-101.
App calls popUpTo(root) immediately.
User loses draft changes.
~~~

Kiểm thử nên:

1. Mở form và sửa một trường chưa lưu.
2. Kích hoạt App Link/notification cho R-101.
3. Xác minh app hỏi giữ/lưu/hủy theo UX contract trước khi phá form state.
4. Sau khi user chọn mở, guard R-101 mới fetch/render.
5. Nhấn Back: quay lại màn hình hợp lý, không tạo chain detail trùng hoặc vòng login.

**Đúng destination nhưng mất dữ liệu người dùng vẫn là test FAIL**.

### 8.6. Simulate OS stop có kết luận giới hạn

Các cách test khác nhau:

- **Recreate Activity:** kiểm tra UI lifecycle, không là process death.
- **Kill process bằng công cụ test:** kiểm tra readback storage/OS restart trong môi trường đó.
- **Force-stop:** hành vi dispatch khác và có thể chặn triggers; không thay test OS-managed process death.
- **Reboot:** ảnh hưởng grants/scheduler/notification theo OS.
- **Background app:** process có thể vẫn sống, không chứng minh restore từ disk.

Không viết trong báo cáo “process death PASS” khi chỉ gọi `recreate()` trên ActivityScenario hoặc rotate máy. Khi test camera/picker result sau process death, phải ghi rõ OS/test harness có deliver callback lại hay không.

### 8.7. Storage và account guard qua configuration changes

Nếu coordinator dùng singleton process:

~~~text
Account A -> PendingEntry OPEN R-101
Activity recreated -> coordinator still has event
Account B selected -> stale event resumes unexpectedly
~~~

Cần session generation/owner checks và event consumed/expired state; nếu persisted pending entries, sau restore phải **re-check current session and backend ACL**. Không buộc người dùng chuyển account tự động chỉ vì một Intent chứa accountHint của A.

### 8.8. Đánh giá app hỏng nếu OS giao một callback bất thường

Thử:

- `intent == null`.
- `data == null`.
- `EXTRA_STREAM` kiểu khác `Uri`.
- URI `content://` đã hết quyền.
- Unexpected `ACTION_VIEW` trong Share Activity.
- Dữ liệu mới đến khi đang có pending OAuth.
- Callback tới sau khi Activity destroy.
- Hai Intents được gửi gần như đồng thời.

**Mục tiêu không phải app luôn mở được nội dung**, mà là **không crash, không lộ dữ liệu và có fallback hợp lệ**.

## 9. iOS Universal Links, URL schemes và nhiều Scene

### 9.1. Universal Link khác custom URL scheme

| Đặc điểm | Universal Links | Custom URL scheme |
| --- | --- | --- |
| URI | HTTPS domain đã liên kết | `fieldnotes://...` |
| Thiết lập | Associated Domains và `apple-app-site-association` theo Apple | URL Types / scheme registration |
| Nguồn điều hướng | Browser, email, ứng dụng khác, OS user activity | App/browser khác theo handler OS |
| Độ tin cậy | Domain association giúp OS xác định app, **không cấp ACL** | Scheme có thể va chạm; **không xác minh nguồn gửi** |
| Test cần | AASA, entitlement, OS/user preferences, scene | Scheme resolution, route parser, fake redirects |

Một Universal Link:

~~~text
https://fieldnotes.example/reports/R-101
~~~

**Domain association giúp hệ điều hành quyết định mở app hay web**; nó không ngăn một user B gửi đường dẫn R-101 cho user A, và cũng không xác minh quyền READ ở backend. Khi link tới tài nguyên đã bị xóa/revoke, UI cần xử lý 403/404/410 theo contract.

### 9.2. Có nhiều lifecycle callbacks

Tùy app dùng UIKit, SwiftUI và scene-based lifecycle, link có thể được nhận qua:

- `application(_:continue:restorationHandler:)` trong một số app delegate configurations.
- `scene(_:continue:)` khi app dùng scene lifecycle và nhận `NSUserActivity`.
- SwiftUI `onContinueUserActivity` với activity type thích hợp.
- `scene(_:openURLContexts:)` / `application(_:open:options:)` / SwiftUI `onOpenURL` cho URL mở theo custom scheme hoặc flow tương ứng.

**Không đảm bảo tất cả callbacks chạy cùng lúc hoặc cùng thứ tự trên mọi deployment target.** Chọn một integration architecture phù hợp và **test từng app state**: foreground, suspended, cold launch, multi-scene, restored. Nếu adapter đăng ký hai đường nhận cùng event, cần dedup ở coordinator.

### 9.3. SwiftUI nhận URL, nhưng không render ngay

~~~swift
import SwiftUI

struct RootView: View {
    let entryCoordinator: EntryCoordinator

    var body: some View {
        MainAppShell()
            .onOpenURL { url in
                entryCoordinator.receive(url: url, source: .urlOpen)
            }
            .onContinueUserActivity(
                NSUserActivityTypeBrowsingWeb
            ) { activity in
                guard let url = activity.webpageURL else { return }
                entryCoordinator.receive(
                    url: url,
                    source: .universalLink
                )
            }
    }
}
~~~

`EntryCoordinator`, `MainAppShell` và `.urlOpen/.universalLink` là thành phần minh họa chưa định nghĩa đầy đủ; code **không phải file Swift có thể build độc lập**. `receive` cần parse/validate input và lưu route nhỏ, **không tự thay NavigationPath trong callback** trước khi app xác thực/đã có scene. Với app có nhiều windows, đặt coordinator/owner theo scene hoặc điều phối có chính sách, không tự dùng một global path.

### 9.4. Parser URL trên Swift

~~~swift
import Foundation

enum ParsedRoute: Equatable {
    case report(id: String)
    case unsupported
}

func parseReportUniversalLink(_ url: URL) -> ParsedRoute {
    guard let c = URLComponents(
        url: url, resolvingAgainstBaseURL: false
    ),
        c.scheme?.lowercased() == "https",
        c.host?.lowercased() == "fieldnotes.example",
        c.port == nil,
        c.user == nil,
        c.password == nil,
        c.queryItems == nil,
        c.fragment == nil else {
        return .unsupported
    }
    let pieces = c.path.split(
        separator: "/", omittingEmptySubsequences: false
    )
    guard pieces.count == 3,
          pieces[0].isEmpty,
          pieces[1] == "reports" else {
        return .unsupported
    }
    let id = String(pieces[2])
    guard id.range(
        of: "^[A-Za-z0-9_-]{1,80}$",
        options: .regularExpression
    ) != nil else {
        return .unsupported
    }
    return .report(id: id)
}
~~~

Parser này cố ý dùng **contract HTTPS-only, không query/fragment**, và ID giả gồm chữ/số/gạch. Production cần kiểm tra **percent-encoded path, normalization, encoded separators, trailing slash, query keys được hỗ trợ** theo phiên bản Foundation/URL parsing. Nếu URL backend dùng UUID/ULID có định dạng khác, cập nhật allowlist chính thức, **không bỏ validate vì code không nhận một input**. Parser không tự xác minh user/account/ACL.

### 9.5. Multi-scene và route ownership

Ví dụ iPad có:

~~~text
Scene S1: user đang sửa form R-202.
Scene S2: user đang xem Inbox.
Universal Link R-101 được OS giao vào scene S2.
~~~

Nếu một singleton `navigationPath` toàn app được sửa trong callback, cả S1 và S2 có thể bị điều hướng hoặc người dùng mất bản nháp ở S1. Thiết kế:

1. Xác định **scene/session** nhận event theo lifecycle đang dùng.
2. Handoff một typed route tới **scene coordinator** thích hợp.
3. Đợi scene/window thực sự sẵn sàng.
4. Kiểm tra account/ACL và explicit user intent.
5. Giữ/reconfirm unsaved changes ở scene đang làm việc nếu thay màn hình.

**Scene không phải account.** Một scene ID đúng vẫn không chứng minh actor có quyền đọc tài nguyên.

### 9.6. Từ URL mở app đến authorized content

~~~mermaid
sequenceDiagram
    actor U as User
    participant OS as iOS
    participant Adapter as URL/Scene Adapter
    participant C as Coordinator
    participant Auth as Session
    participant API as Backend
    U->>OS: Open Universal Link R-101
    OS->>Adapter: NSUserActivity / SwiftUI callback
    Adapter->>C: Parsed OpenReport(R-101)
    C->>C: Wait scene ready; dedup event
    C->>Auth: Resolve active account
    alt Need login
        C-->>U: Neutral login/account selection
    end
    C->>API: GET R-101 under verified session
    API-->>C: 200 or 401/403/404
    C-->>U: Authorized detail or safe fallback
~~~

Không hiển thị nội dung nhạy cảm trong **screen snapshot/transition frame** trước khi response ACL. Nếu session đổi giữa request và render, so sánh `sessionGeneration` và `sceneGeneration` rồi bỏ kết quả cũ.

### 9.7. Universal Link test không chỉ là gọi parse function

Để kiểm chứng OS routing:

1. App có entitlement Associated Domains hợp lệ.
2. Domain thật đã đăng cấu hình AASA thích hợp.
3. Build được ký đúng team/capability.
4. Test trên iOS device/OS cụ thể khi user chạm link qua ứng dụng được hỗ trợ.
5. Xác minh app hay browser được chọn theo OS/user preference.
6. Xác minh route parser và backend ACL.
7. Test user B không có quyền, report deleted, app cold start.

**Một URL được gọi bằng `UIApplication.open` trong app test không chứng minh người dùng chạm Universal Link từ Safari/Mail sẽ có cùng dispatch**. Khi cần, dùng test harness phù hợp và ghi rõ phương thức kích hoạt.

### 9.8. iOS custom scheme OAuth callback

Một redirect:

~~~text
fieldnotes://auth/callback?code=...&state=...
~~~

không được xử lý như route `ReportDetail` tùy ý. Nó thuộc **AuthenticationCallback adapter** riêng, chỉ dùng khi có pending login transaction và **state/PKCE** hợp lệ. Không log URL có code/token, không mở report trước khi login được xác thực. Nếu app có nhiều scenes, auth transaction cần gắn đúng người khởi tạo và không trả callback về scene sai.

## 10. iOS Share Extension và document/file nhập từ bên ngoài

### 10.1. Share Extension chạy trong process khác

iOS Share Extension là một **extension target** được OS gọi khi user chọn app trong share sheet. Extension có:

- Lifecycle và giới hạn tài nguyên riêng.
- `NSExtensionContext` và `NSExtensionItem` chứa input từ app nguồn.
- `NSItemProvider` để tải dữ liệu theo type identifiers/UTType.
- Sandbox và entitlement riêng; có thể dùng **App Groups container** nếu hai target được cấu hình hợp lệ và use case cần handoff.

**Không gọi trực tiếp ViewModel/NavPath singleton của app chính từ Share Extension**: hai process không chia sẻ heap và app chính có thể không chạy. Handoff phải thông qua dữ liệu bền/kênh được OS cho phép, không dựa memory.

### 10.2. Share Extension workflow an toàn

~~~text
Source app shares photo/document
  -> iOS launches Share Extension
  -> extension reads NSItemProvider type metadata
  -> load data/file representation while grant is valid
  -> validate type/size and copy to authorized staging
  -> persist small import-intent metadata into App Group
  -> extension completeRequest/cancelRequest as appropriate
  -> main app resumes when user/OS opens it
  -> select account/report + backend WRITE_ATTACHMENT ACL
  -> import with idempotency and cleanup
~~~

**Không mặc định extension có thể ép app chính tự mở ngay bằng bất kỳ URL scheme nào**; cách launch phải tuân theo extension point, OS và policy áp dụng. Một handoff bền giúp app chính thấy dữ liệu khi được mở hợp lệ, không cần “đánh thức” bằng workaround không được phép.

### 10.3. NSItemProvider và lifetime của temporary file

Nếu extension dùng `NSItemProvider.loadFileRepresentation(forTypeIdentifier:completionHandler:)`, file URL tạm hệ thống trả có **thời hạn gắn với completion/extension lifecycle**; phải xử lý/copy sang container do app quản lý **khi quyền và URL còn hợp lệ**, không lưu string đường dẫn tạm rồi để app chính đọc ngày mai.

Với `loadDataRepresentation`, chú ý kích thước và memory usage. Với nhiều attachments, giới hạn số lượng/byte count/timeout và chọn type đã hỗ trợ. **UTType hoặc filename không bảo đảm bytes lành tính**; validate bằng parser/decoder phù hợp và size limit, không xử lý file archive độc hại trong môi trường có quyền rộng.

### 10.4. App Group không là phép thông hành qua ACL

App Group cho phép các targets đã được cấu hình truy cập dữ liệu chia sẻ trong phạm vi sandbox tương ứng. Nhưng:

- Shared file thuộc một pending import, **không tự thuộc account đang đăng nhập**.
- Nếu A chia sẻ ảnh nhưng B mở app sau đó, không tự upload ảnh vào B.
- Phải persist `ownerHint` nếu có, `importId`, checksum, type và trạng thái tạm theo policy.
- Main app xác minh **session/account/report destination** trước khi dùng dữ liệu.
- Có cleanup orphan pending imports khi user hủy/process chết.
- Không lưu bearer tokens/plain PII trong App Group nếu không có controls/need.

**Handoff từ extension sang app chính là một trust boundary** ngay cả khi cả hai target thuộc cùng nhà phát triển.

### 10.5. SwiftUI fileImporter

~~~swift
import SwiftUI
import UniformTypeIdentifiers

struct ImportDocumentView: View {
    @State private var showPicker = false
    let receive: (URL) -> Void

    var body: some View {
        Button("Chọn PDF") { showPicker = true }
            .fileImporter(
                isPresented: $showPicker,
                allowedContentTypes: [.pdf],
                allowsMultipleSelection: false
            ) { result in
                switch result {
                case .success(let urls):
                    guard let url = urls.first else { return }
                    receive(url)
                case .failure:
                    // User cancellation or picker error must be
                    // classified by the app, not treated as a file.
                    break
                }
            }
    }
}
~~~

**Đoạn này chuyển URL, chưa tự mở tệp**. Với overload `allowsMultipleSelection`, closure nhận `Result<[URL], Error>`. Với overload chỉ chọn một file, callback shape có thể khác; phải chọn API hợp deployment target. Handler nên chuyển tới **file coordinator/repository** phù hợp, không giữ URL làm dữ liệu bền vĩnh viễn.

### 10.6. Security-scoped URL và file access

Một file ngoài sandbox có thể cần:

~~~swift
func withScopedFile<T>(
    url: URL,
    body: () throws -> T
) throws -> T {
    let scoped = url.startAccessingSecurityScopedResource()
    defer {
        if scoped { url.stopAccessingSecurityScopedResource() }
    }
    return try body()
}
~~~

Đây là **mẫu quản lý lifetime**, không tự làm một URL trở nên hợp lệ. Cần xác minh URL từ picker/extension thật sự có grant, đọc trong window quyền thích hợp, và xử lý read failure. `startAccessingSecurityScopedResource()` có thể trả `false` với URL không cần security scope; **không coi mọi false là “bị từ chối quyền”**, cũng không mặc nhiên dùng URL ngoài sandbox khi provider từ chối. Với xử lý async, phải giữ scope hoạt động **suốt thời gian I/O**, không return khỏi `withScopedFile` trước khi task kết thúc.

### 10.7. Bookmark, iCloud và file coordination

Đối với tài liệu mở *in place* hoặc muốn mở lại sau app restart:

- Nếu cần giữ quyền lâu dài và platform hỗ trợ, dùng **security-scoped bookmarks** theo contract, xử lý bookmark stale/revoked và owner scope.
- Tài liệu iCloud có thể chưa tải về thiết bị; đọc có thể chờ/downloading/fail.
- Với document provider/ubiquitous files, cân nhắc **NSFileCoordinator** hoặc API file coordination phù hợp để tránh đọc tệp đang bị sửa/xóa.
- Nếu chỉ cần import một lần, **copy bounded file vào app-private storage** rồi xác nhận thành công; không giữ external URL không cần thiết.
- Với app update/uninstall, không hứa bookmarks/temporary grants còn mãi.

Không dùng file name hoặc `url.path` của tệp ngoài để tạo một đường dẫn sandbox có thể đọc tự do. **Test read permission, expiration, rename/move, offline iCloud và user revoke**.

### 10.8. Sai MIME/UTType, file lớn và extension bị kill

Một share payload có thể:

~~~text
Claimed UTType = public.jpeg
Filename = inspection.jpg
Actual content = maliciously constructed / oversized bytes
~~~

Extension/app nên kiểm tra loại thật, giải mã an toàn nếu cần preview, áp size/quantity caps, không trust filename hoặc metadata từ app khác. Nếu extension bị kill sau khi copy file nhưng trước khi ghi pending import receipt, app cần cleanup orphan; nếu receipt đã commit mà user hủy, xóa pending item theo retention. **Không ghi “share thành công” chỉ vì NSItemProvider load callback trả URL**.

### 10.9. Test các nhánh Share Extension

1. Một ảnh/tài liệu hợp lệ từ app nguồn trong môi trường test.
2. Nhiều attachments nhưng số lượng trong ngưỡng.
3. Item provider không hỗ trợ UTType khai báo.
4. `loadFileRepresentation` trả lỗi hoặc URL không đọc được.
5. Tệp tạm bị xóa sau khi extension hoàn tất.
6. Extension bị chấm dứt giữa copy và commit metadata.
7. Account A logout, B login trước khi app chính xử lý pending import.
8. User cancel share sheet/extension.
9. File vượt giới hạn bytes hoặc nội dung giả MIME.
10. App Group container chưa cấu hình hoặc dữ liệu bị orphan.

**Test fake item provider có thể chứng minh mapping lỗi**, nhưng muốn khẳng định OS Share Extension lifecycle cần chạy trên simulator/device hỗ trợ và ghi rõ kích hoạt từ app nguồn nào. Một extension manual test chưa chứng minh mọi host app đều gửi representation giống nhau.

## 11. iOS notifications, WidgetKit, App Intents và callback không có giao diện

### 11.1. UNNotificationResponse là tương tác, willPresent là trình bày

Trên iOS, `UNUserNotificationCenterDelegate` phân biệt:

~~~text
willPresent(notification)
  -> app foreground receives a notification
  -> choose presentation policy
  -> NOT a user-initiated navigation

didReceive(response)
  -> user interacted (tap or action)
  -> parse actionIdentifier / userInfo
  -> submit a typed pending entry
  -> validate session/account/ACL when applicable
~~~

Không assume notification **được giao luôn có callback**, đặc biệt với background delivery, Focus/Summary, app state hoặc OS policy. Mỗi notification có thể được chạm khi nội dung đã **lỗi thời, bị thu hồi hoặc người dùng đã đổi tài khoản**. `userInfo` mang route hint, **không cấp quyền**.

### 11.2. Một parser theo action identifier

~~~swift
import Foundation
import UserNotifications

enum NotificationEntry {
    case openReport(id: String)
    case markRead(notificationID: String)
    case unsupported
}

func parseNotificationAction(
    _ response: UNNotificationResponse
) -> NotificationEntry {
    let info = response.notification.request.content.userInfo
    if response.actionIdentifier ==
       UNNotificationDefaultActionIdentifier,
       let type = info["targetType"] as? String,
       type == "REPORT",
       let id = info["targetId"] as? String,
       id.range(
         of: "^[A-Za-z0-9_-]{1,80}$",
         options: .regularExpression
       ) != nil {
        return .openReport(id: id)
    }
    if response.actionIdentifier == "MARK_READ",
       let id = info["notificationId"] as? String,
       id.range(
         of: "^[A-Za-z0-9_-]{1,80}$",
         options: .regularExpression
       ) != nil {
        return .markRead(notificationID: id)
    }
    return .unsupported
}
~~~

Đây là parser **chỉ minh họa phân loại action**; production còn kiểm tra schemaVersion/accountHint/TTL, kích thước payload, action registration và error mapping. Với `markRead`, server phải kiểm tra quyền trên **inbox notification ID**, có idempotency cho mutation, không coi `response.actionIdentifier` là server acknowledgement. Với `openReport`, phải fetch từ backend và check `READ_REPORT`.

### 11.3. WidgetKit entry points

Một widget có thể hiển thị số thông báo chưa đọc hoặc công việc được phép tóm tắt; mở app qua widget URL hoặc App Intent; thực hiện interactive actions trong phạm vi WidgetKit/App Intents được platform cho phép. **Widget view không phải scene chính với session/service luôn sẵn**. Nếu user chạm widget R-101 khi app đóng, logic phải handoff route rồi check account/ACL như Universal Link. Nếu widget chỉ cập nhật timeline, **không auto-navigate**. Không đưa raw hồ sơ/PII lên home screen hoặc lock screen.

### 11.4. App Intents và Siri/Shortcuts

App Intents có thể được kích hoạt từ Siri, Shortcuts, Spotlight và những tích hợp/automation mà platform hỗ trợ. Một **AppIntent.perform()** có thể không có UI scene đầy đủ và không thể giả rằng người dùng đang đăng nhập như lần mở app trước. Với lệnh “Phê duyệt R-101”, cần:

1. Validate report ID/parameter type và xác định source.
2. Kiểm tra session/account đúng, không tin `accountHint`.
3. Yêu cầu foreground/authentication/confirmation cho hành động nhạy cảm theo API phù hợp.
4. Backend authorize `APPROVE_REPORT` và kiểm tra version.
5. Dùng idempotency key/receipt cho command khi event lặp hoặc bị retry.
6. Trả kết quả **success/needs user action/denied** trung thực.

Không gọi mutation thành công chỉ vì Siri hiểu lời nói hoặc OS invoke handler.

### 11.5. Một App Intent có thể chạy khi app không foreground

~~~text
Intent "Open report" -> navigation requires app/scene
Intent "Summarize allowed count" -> safe data after authorization
Intent "Approve report" -> sensitive mutation, ACL/confirmation
~~~

Không gắn mọi intent với `NavigationPath.append()`, vì có thể không có path sống tại thời điểm callback. Dùng domain handler theo contract, và khi cần UI thì yêu cầu mở app/continue in foreground bằng cơ chế được platform hỗ trợ.

### 11.6. Background URLSession completion không phải user tap

iOS background URLSession có thể giao events cho app sau upload/download. Mục tiêu là **đối chiếu transfer receipts và cập nhật durable state**, không phải tự mở report:

~~~text
background transfer event
  -> rehydrate URLSession/session delegate
  -> map OS task to outbox operationId
  -> validate HTTP response/ACK + account scope
  -> persist business status
  -> UI observes updated state on foreground
~~~

Nếu server commit nhưng app chết trước ACK, phải retry/reconcile cùng operation ID thay vì nhân đôi side effect. Không tự tạo deep link để ép hệ thống bật scene từ background event.

### 11.7. Background App Refresh/BGTask handoff

`BGTaskScheduler` được OS điều phối và có expiration; **không phải cron chính xác**, handler có thể chạy khi app không có foreground scene. Dữ liệu cần xử lý dùng **job ID, checkpoint bền và account scope**, không dùng biến `lastOpenedReport`. Thử OS expiration trước/sau local commit, user logout trước khi task chạy, data-protection restrictions khi khóa máy, process death và force-quit khác nhau. Không coi “BGTask fired” là chứng cứ đã nộp báo cáo hoặc điều hướng thành công.

### 11.8. Quyền notification không là quyền đối tượng

Người dùng có thể tắt notifications mà vẫn được đọc báo cáo; bật notification authorization không cấp quyền đọc mọi report. Tương tự, WidgetKit/App Intents được OS cho phép chạy **không thay backend business ACL**.

## 12. OAuth và browser callback: điểm vào có yêu cầu bảo mật riêng

### 12.1. Vì sao OAuth redirect nguy hiểm nếu xử lý như deep link thường?

Flow OAuth 2.0 authorization code với PKCE:

~~~text
App creates transaction:
  state = unguessable random
  codeVerifier = high entropy secret
  codeChallenge = derived using S256
  redirectUri = registered callback URI

App starts system browser / authenticated session
  -> authorization server
  -> user authenticates/consents
  -> browser redirects callback?code=C&state=S

App:
  verifies callback belongs to live transaction
  verifies state, redirect shape, expiry
  exchanges code with PKCE verifier
  verifies token issuer/audience/nonce as applicable
  establishes account/session
  THEN resumes pending route only after backend ACL
~~~

**Có `code` và `state` trong URL không tự chứng minh login thành công**. Cần xác thực transaction app **đã chủ động tạo trước đó** và thực hiện token exchange với authorization server đúng protocol.

### 12.2. OAuth redirect và route xem báo cáo là hai parser

~~~text
https://login.fieldnotes.example/oauth/callback?code=...&state=...
https://fieldnotes.example/reports/R-101
~~~

Hai URL có **host, path, query, security policy khác nhau**. OAuth adapter phải validate callback redirect URI theo **URI đã đăng ký và khởi tạo**, scheme/host/path/query policy; report adapter chỉ nhận `/reports/{id}`. Không biến `state` thành report ID hoặc dùng query `next=https://evil.example` làm open redirect.

### 12.3. State, PKCE, nonce và token có vai trò khác

| Cơ chế | Vai trò | Không được nhầm |
| --- | --- | --- |
| `state` | Ràng buộc callback với request app tạo, chống CSRF/mix-up theo protocol. | Không phải bearer token/permission report. |
| **PKCE** verifier/challenge | Ràng buộc authorization code với app request, giảm rủi ro interception. | Không thay state/account checks. |
| OIDC `nonce` | Liên kết ID token với authentication request khi áp dụng OIDC. | Không là quyền truy cập resource. |
| `redirect_uri` | Địa chỉ callback được đăng ký và so khớp request. | Không nhận arbitrary redirect từ payload. |
| Token `issuer/audience/expiry` | Các điều kiện xác minh token theo thư viện/protocol. | Không tin client tự sửa token claims. |
| Account session | Actor đã xác minh sau token exchange. | Không tự động là đúng owner của pending route. |

**Không dùng browser callback để tự nâng quyền đọc tài nguyên**. Khi login xong, nếu pending route là R-101, backend vẫn check `READ_REPORT`.

### 12.4. Android callback qua App Links/custom schemes

Trên Android, app có thể dùng verified HTTPS App Links hoặc custom scheme theo hướng dẫn native OAuth app, system browser/Custom Tabs và thư viện auth có kiểm chứng. Test: không có pending transaction nhưng callback đến; state mismatch; code lặp; sai host/path; process death khi browser mở; hai login attempts; user cancel; account B login nhưng pending report A. Custom scheme có thể bị app khác đăng ký; **PKCE/state giảm rủi ro** nhưng không loại bỏ mọi nguy cơ. Không nhúng confidential client secret vào APK.

### 12.5. iOS ASWebAuthenticationSession

Trên iOS, `ASWebAuthenticationSession` có lifecycle, callback và cancellation semantics riêng, khác với `onOpenURL` thông thường. App có thể nhận Universal Links/custom URLs cho chức năng khác; nên phân loại đường callback theo contract. Test user cancel, app background/scene switch, state mismatch, redirect không được phép, callback đến sau logout và browser session expired. Không tự mở profile nhạy cảm chỉ vì app foreground sau một phiên browser.

### 12.6. OAuth callback bị giao lại

~~~text
T0: App creates OAuth transaction TX-1, state S1.
T1: Browser sends callback code C1, state S1.
T2: App exchanges C1, validates token, marks TX-1 completed.
T3: Same callback URL is replayed from history/external app.
Expected: reject/no second login side effect.
~~~

Authorization code thường có hạn ngắn và single-use semantics theo provider; `state` cũng phải consume/expire. Không chỉ dựa token exchange thất bại lần hai: callback cũ không được ghi đè session mới hoặc điều hướng tới pending route cũ.

### 12.7. Không log code/token/callback URL

~~~text
Unsafe:
  Log.d("Auth", "callback=" + rawUrl)
  analytics["code"] = code
  navigationPath = "/home?access_token=..."

Safer:
  event=auth_callback
  result=STATE_MISMATCH | SUCCESS | CANCELLED | EXPIRED
  transactionToken=opaque-non-secret
~~~

Không ghi authorization code, access token, refresh token, PKCE verifier hoặc đầy đủ URL chứa secret vào log/clipboard/push.

### 12.8. Login thành công không hoàn thành business route

~~~text
User taps link to R-101, app asks login.
OAuth callback completes under account B.
R-101 belongs to account A / tenant W-1.
~~~

**LOGIN_SUCCESS dưới B không bằng OPEN_REPORT_SUCCESS**. Coordinator phải báo account mismatch; nếu user chủ động chọn A, backend vẫn kiểm tra READ R-101 lúc mở.

### 12.9. Không thể khôi phục OAuth transaction

Nếu process death làm mất `state/code_verifier` và không có transaction bền được bảo vệ, **không tự chấp nhận callback** vì không chứng minh thuộc request đã tạo. Báo “Phiên đăng nhập đã hết hạn, vui lòng thử lại”. Nếu persist giao dịch để khôi phục, dùng storage bảo mật, TTL ngắn, cleanup và account/scene correlation; không đặt verifier vào navigation arguments.

## 13. Session, tenant, ACL và dữ liệu lỗi thời trên mọi điểm vào

### 13.1. Hai câu hỏi kiểm tra riêng

**AuthN:** actor hiện tại là ai và credential có hợp lệ?  
**AuthZ:** actor được phép đọc/sửa đúng đối tượng nghiệp vụ không?

~~~text
Entry: OpenReport(R-101) from App Link
Session: account B, tenant W-2
R-101: tenant W-1, readable by account A only

Correct:
  app does NOT render protected cached R-101;
  backend GET with credential B denies (403/masked 404);
  UI offers safe fallback.
~~~

Không được dựa `targetId` đúng regex hoặc accountHint trong push để giả actor được phép. **Account hint do bên ngoài gửi không đáng tin**, còn membership thật có thể thay đổi sau khi event được tạo.

### 13.2. Object-level ACL phải nằm ở endpoint trả dữ liệu

Sai:

~~~text
GET /permission?report=R-101 -> allowed=true at T0
Privilege revoked at T1
GET /reports/R-101 -> returns full content without checking at T2
~~~

Đó là lỗi **TOCTOU**. `GET /reports/R-101` phải thực thi policy hiện hành theo actor/session. Với `POST /reports/R-101/attachments`, endpoint upload/commit cũng phải check **WRITE_ATTACHMENT** và report version; permission check client không bảo vệ backend.

### 13.3. Phân loại lỗi cụ thể

| Trạng thái | Ví dụ | Hành vi đúng |
| --- | --- | --- |
| `INVALID_ENTRY` | URL sai host/path, MIME bất hợp lệ | Reject, không call backend vô ích. |
| `LOGIN_REQUIRED` | Session không có/hết hạn | Đưa tới login, giữ pending event có TTL nếu cần. |
| `WRONG_ACCOUNT` | Target A, active B | Không dùng token B cho A; chọn account nếu user muốn. |
| `ACCESS_DENIED` | Backend 403/masked 404 | Không tiết lộ tên/owner; không retry như network. |
| `CONTENT_GONE` | Đối tượng đã xóa | Safe unavailable/inbox; không tạo report giả. |
| `NETWORK_UNAVAILABLE` | Offline/timeout | Retry bounded hoặc user action; giữ draft. |
| `CONFLICT` | File upload vào report version cũ | Reconcile; không silent overwrite. |
| `PICKER_CANCELLED` | User bỏ chọn file | Trả UI state trước, không tạo empty file. |
| `GRANT_EXPIRED` | Shared URI không đọc được | Yêu cầu chọn lại, không đoán file path. |
| `STALE_EVENT` | Callback cũ sau logout/route mới | Bỏ, không navigate/commit sai. |

**401/403/404 không đồng nghĩa**, và 404 có thể được server dùng để che tài nguyên cấm. Không dùng error screen tiết lộ report tồn tại/thuộc ai trong tenant khác.

### 13.4. Cache phải phân vùng theo user/tenant

~~~text
T0: Account A opens R-101; cache holds protected content.
T1: A logs out, B logs in.
T2: B taps shortcut to R-101.
T3: Server would deny B access.
~~~

Đường sai là render `cache["R-101"]` rồi đợi GET/403. **Dữ liệu đã lộ trước khi server trả denial**. Cần account-scoped cache/secure storage, clear/redact protected UI on logout và, nếu có offline access, policy/entitlement rõ. Khi process restart từ saved NavigationPath, route restored cũng phải **đi qua guard**.

### 13.5. Offline không cho biết quyền hiện tại

Khi không có mạng, app không thể chắc một quyền server vừa bị thu hồi chưa, trừ khi sản phẩm có **offline entitlement** được cấp trước với hiệu lực/owner scope rõ. Mặc định với sensitive reports:

- Không render dữ liệu bảo vệ chưa được phép bằng stale cache.
- Báo “Chưa thể kiểm tra quyền hoặc tải nội dung”.
- Cho retry hoặc trở về inbox.
- Giữ pending route tối thiểu nếu user muốn và TTL còn.
- Không biến offline thành “Bạn không có quyền”.

App offline-first có thể cho xem dữ liệu **theo một chính sách đã review** gồm mã hóa, scope, expiry và revocation tradeoff; không chỉ dựa `cached=true`.

### 13.6. Account selection là lựa chọn của người dùng

Nếu App Link/notification/shortcut trỏ R-101 của A nhưng B đang active:

1. Không lấy token cũ A chỉ vì URI có `owner=A`.
2. Có thể mời user chọn account phù hợp với thông điệp trung tính.
3. Nếu user chủ động login A, re-fetch/authorize nội dung.
4. Nếu user ở lại B, cancel/expire pending route.
5. Không attach shared file từ app khác vào report của B nếu user chưa chọn đích.

Backend xác minh actor từ session credential, không từ `accountHint` do client gửi.

### 13.7. READ và WRITE là hai quyền

Link “Xem R-101” cần `READ_REPORT`; import PDF vào R-101 cần `WRITE_ATTACHMENT`; “Phê duyệt” cần `APPROVE_REPORT`; mark-read notification cần quyền đối với notification ID. **Không suy mutation permission từ việc màn hình detail được mở**. Với mutation nhạy cảm, yêu cầu version/confirmation/idempotency theo contract.

### 13.8. Quyền có thể thay đổi trong lúc operation chạy

~~~text
T0: A begins attaching file to R-101.
T1: Admin revokes WRITE_ATTACHMENT on R-101.
T2: Upload request reaches server.
Expected: endpoint checks ACL/version at commit,
          not just T0's UI permission.
~~~

Với upload nhiều bước (create session → chunks → finalize), backend cần policy tại **điểm side effect quan trọng**, nhất là finalize/publish. UI không báo “đã gắn thành công” chỉ vì bytes được truyền đủ.

### 13.9. Session generation chặn callback cũ

~~~text
Request initiated:
  target R-101, account A, sessionGeneration 12
Current:
  account B, sessionGeneration 13
Old network response:
  HTTP 200 under A credential
Expected:
  discard old A response before updating UI/cache B
~~~

Nếu callback render vào UI B, đó là **cross-account leakage**. Cần compare active session/route generation ngay trước UI commit; hủy request nếu có thể nhưng không chỉ dựa cancellation vì callback có thể về trễ hoặc remote side effect đã xảy ra.

## 14. Kiểm tra bảo mật input: URL, URI, tệp, payload và side effect

### 14.1. Mỗi nguồn có nguy cơ khác nhau

| Input | Threats | Guard tại entry |
| --- | --- | --- |
| Deep link URL | Malformed encoding, host spoofing, open redirect, ID enumeration | Scheme/host/path/port/query allowlist, max length, backend ACL. |
| Android Intent extras | Parcelable class/type mismatch, unexpected action, huge extras | Typed extraction, size bounds, explicit component, reject unknown actions. |
| Android content URI | Provider malicious/stale grant, unbounded stream | Verify grant, ContentResolver I/O, byte cap, file type validation. |
| iOS NSItemProvider | Temporary URL, fake UTType, large data/extension kill | Load/copy within lifetime, size cap, validate bytes, durable receipt. |
| OAuth redirect | CSRF, replay, code interception, URL leakage | State/PKCE/redirect URI/nonce, session correlation, no raw logs. |
| Notification action | Stale account, action replay, lock-screen exposure | Re-auth/ACL/confirmation, server idempotency. |
| QR/NFC/voice | Arbitrary string, ambiguous target, fake command | Schema/allowlist/confirmation, never auto trust ID. |

### 14.2. Host spoofing và URL normalization

Các trường hợp cần có test:

~~~text
https://fieldnotes.example/reports/R-101
https://fieldnotes.example.evil.example/reports/R-101
https://evil.example@fieldnotes.example/reports/R-101
https://fieldnotes.example:8443/reports/R-101
https://fieldnotes.example/reports/%2e%2e/admin
https://fieldnotes.example/reports/R-101%2Fextra
https://fieldnotes.example/reports/R-101?next=https://evil.example
~~~

Không dùng `urlString.contains("fieldnotes.example")` để xác nhận host; parse URI/URL thành components. URL có `userInfo`, port, encoded separators hoặc trailing path phải được xử lý theo **contract parser**, không theo “có thể đọc được”. Nếu product dùng Unicode domain/IDNA, phải có normalization/punycode policy rõ và tests; không suy từ một regex ASCII đơn giản.

### 14.3. Đọc tệp an toàn là bounded streaming

Anti-pattern:

~~~kotlin
val bytes = resolver.openInputStream(uri)!!.readBytes()
decodeFile(bytes)
~~~

Với nguồn không tin cậy, `readBytes()` có thể ngốn RAM không giới hạn. Thay bằng:

- Kiểm tra permission/grant, metadata nếu có.
- Copy theo chunk vào staging, **chặn tổng số bytes thực sự đọc**.
- Không tin riêng `OpenableColumns.SIZE` hoặc declared MIME.
- Kiểm tra magic bytes/container format/decoder.
- Giới hạn pixel count, archive entries, decompressed size, nested depth nếu cần.
- Xử lý cancel giữa stream và xóa partial temporary file.
- Giữ staging trong protected app storage; không cho provider URI quyết định filesystem path đích.

Một archive/ảnh nhỏ về bytes nhưng lớn về resource khi giải mã vẫn có thể gây **resource exhaustion**; chỉ byte limit không đủ cho mọi file format.

### 14.4. Không rút file path từ content URI

Sai:

~~~text
File(uri.path)         // với content://provider/... thường sai
content://... -> ../../private/db.sqlite
~~~

URI được resolve bởi ContentProvider, không phải filesystem path của app. Trên iOS, file URL từ share extension hoặc picker cũng có sandbox/permission lifetime riêng; không dùng `lastPathComponent` như tên file đích mà chưa sanitize/unique-ify. **Path traversal, filename collision, symlink và overwrite** cần được xem xét khi lưu staging.

### 14.5. Dữ liệu được copy không có nghĩa đã nhập thành công

Một file cần các trạng thái:

~~~text
RECEIVED -> COPYING -> VALIDATING -> LOCAL_READY
    -> WAITING_FOR_DESTINATION -> UPLOADING
    -> ACKED

Error:
  CANCELLED / BAD_FORMAT / TOO_LARGE
  GRANT_EXPIRED / NOT_AUTHORIZED
  CONFLICT / NETWORK_RETRY / STORAGE_ERROR
~~~

**LOCAL_READY chỉ chứng minh đã có bản sao nội bộ hợp lệ theo validation**, không chứng minh backend cho phép gắn vào báo cáo. **UPLOADING bytes=100% không bằng ACKED**. Nếu process chết sau remote commit nhưng trước local ack, cần retry/reconcile cùng stable operation key, không tự gửi như một attachment mới.

### 14.6. Payload lớn và hành vi denial-of-service

Thử các giới hạn:

- URL với hàng chục nghìn ký tự.
- Intent có nhiều extras/lạ kiểu.
- `ACTION_SEND_MULTIPLE` với quá nhiều items.
- URI stream vô hạn/chậm hoặc thỉnh thoảng trả 0 bytes.
- PDF/ZIP có metadata khiến decoder cấp phát RAM quá lớn.
- File name trùng, Unicode combining marks hoặc kí tự điều khiển.
- Repeated login callbacks và notification action replay.

Parser/copy stage phải có **size, count, time, retry và cancellation budget**. **Không retry vĩnh viễn một input sai định dạng**, vì chỉ gây hao pin/quota.

### 14.7. Secrets trong external surfaces

Không đặt:

- Bearer/refresh token trong URL, Intent extras, push payload hoặc widget config.
- OAuth authorization code/PKCE verifier vào analytics/raw logs.
- Nội dung file cá nhân vào crash breadcrumbs.
- Account identifiers dễ truy ra người thật vào PendingIntent request keys/notification title nếu không cần.
- Full report body vào persisted NavigationPath.

Với secrets cần lưu bền, dùng **Android Keystore/Apple Keychain hoặc giải pháp tương đương theo threat model**. Với temporary files, retention/cleanup/backup policy phải rõ, đặc biệt khi Share Extension/App Group giữ dữ liệu sau app restart.

### 14.8. Có thể không xử lý được mọi event

Fallback đúng không phải luôn “làm cho thành công”:

~~~text
Unsupported URL -> open neutral home/inbox.
Grant expired -> ask user to select file again.
Wrong account -> ask account choice, do not switch secretly.
401 -> login, keep pending ID only if policy allows.
403 -> no access, no protected cache.
404/410 -> content unavailable.
OAuth state mismatch -> discard callback, restart auth.
Cancelled picker -> preserve current draft.
~~~

**An toàn khi từ chối là một kết quả thành công của kiểm thử**, không phải thất bại UX mặc định.

## 15. Race condition, event replay và điều hướng idempotent

### 15.1. Phân biệt sự kiện được giao với lần user thực sự hành động

Một notification có thể được giao hai lần, một Intent có thể được Activity xử lý lại sau recreation, một share extension có thể gửi lại receipt, và một URL có thể được user mở nhiều lần vào các ngày khác nhau. Không thể dùng:

~~~text
if reportId == lastHandledReportId:
  ignore forever
~~~

vì người dùng cần được **chủ động mở lại cùng R-101**. Dedup đúng phải đặt theo:

- **Entry event ID** của cùng một callback/response khi OS giao lại.
- **Pending route generation** khi hai explicit taps cạnh tranh trên một host.
- **Operation ID/idempotency key** cho mutation server.
- **Import ID/content identity** khi cùng file đã được staged và upload lại.

**Event dedup, navigation dedup và business side-effect dedup là ba bài toán khác nhau.**

### 15.2. Latest explicit user intent wins

~~~text
T0: User taps App Link R-101, entry generation 9.
T1: Request GET R-101 starts, fake backend holds response.
T2: User taps notification for R-202, generation 10.
T3: GET R-202 returns 200, UI navigates to R-202.
T4: GET R-101 finally returns 200.
Expected: old response ignored; R-101 does not steal focus.
~~~

Ở một navigation host, **latest explicit user action** thường được ưu tiên. Nhưng trong iPad nhiều scenes, nếu event thuộc scene S1 và S2 độc lập, không nên dùng một global counter khiến S2 hủy S1 mà không có UX policy. Kiểm thử **generation per scene/host** phù hợp.

### 15.3. Hủy network không đủ bảo vệ

~~~text
App calls cancel(request A).
Provider/backend may have completed request.
Late callback may still be delivered through SDK wrapper.
~~~

**Không chỉ dựa cancellation để ngăn cập nhật sai UI**. Khi callback về, so sánh:

1. Entry event/generation còn active?
2. Scene/Activity host còn tồn tại?
3. Session generation/account/tenant còn phù hợp?
4. Resource ID/version vẫn đúng intent đang xử lý?
5. Backend result còn đủ điều kiện để render/commit?

Với mutation, nếu side effect đã xảy ra, cần **remote receipt/reconciliation**, không giả hủy UI đã rollback backend.

### 15.4. Login rồi target đổi hoặc user hủy

~~~text
T0: External URL R-101 -> app requests login.
T1: User begins OAuth TX-1.
T2: User explicitly cancels opening R-101.
T3: OAuth callback eventually completes.
Expected: login may succeed if valid, but app does not
          auto-open cancelled R-101 route.
~~~

Authentication transaction và pending navigation là **hai trạng thái riêng**. Đừng ràng buộc mặc định “login thành công = phải điều hướng về target cũ” nếu người dùng đã đổi ý hoặc TTL đã hết.

### 15.5. Pending entry qua process death

Chọn một trong hai chính sách có cơ sở:

- **Ephemeral:** route chỉ sống khi app process còn; sau restart mở inbox/home trung tính.
- **Durable minimal:** persist typed event ID/route/account hint/expiry/status; sau restart recheck session/ACL và chỉ tiếp tục khi user intent còn hợp lệ.

Không persist raw OAuth code/secret, full report hoặc temporary share URI không còn grant. Một user-chosen file cần **durable staging copy** và cleanup protocol nếu muốn tiếp tục sau restart.

### 15.6. Share data có thể bị xử lý hai lần

~~~text
T0: User shares photo F-01 to app.
T1: Copy to staging succeeds, importId=I-1 persisted.
T2: Process dies before UI displays "Ready".
T3: OS/user triggers share callback again.
~~~

Nếu app tạo importId mới và upload hai lần không kiểm soát, R-101 có thể nhận hai attachments. Cần xác định **import operation identity** và server-side idempotency/unique constraints khi business yêu cầu; không tự loại mọi ảnh trùng hash vì người dùng có thể **cố ý** gắn một ảnh hai lần với ngữ cảnh khác. Dedup phải gắn **một user action/operation** cụ thể.

### 15.7. Checkpoint khác trạng thái callback

Với một import:

~~~text
RECEIVED -> STAGED -> VALIDATED -> WAITING_FOR_OWNER
  -> UPLOADING -> ACKED
~~~

Nếu process chết ở `STAGED`, app khôi phục metadata và file đã commit; nếu chết giữa upload/ACK, kiểm tra remote receipt cùng operation ID. **Một “file received callback” không phải kết quả import cuối**, cũng như notification tap không phải báo cáo đã mở thành công.

### 15.8. Các nguồn “không UI” không được cướp navigation

Nếu BGTask/URLSession/shortcut/widget/AppIntent chạy khi scene không có:

- Cập nhật durable state hoặc trả kết quả domain theo API.
- Chỉ điều hướng khi có **explicit navigation intent và OS cho phép foreground**.
- Không dùng timer/retry để kéo app lên foreground trái chính sách.
- Nếu cần user confirmation, giữ pending state có TTL và đợi foreground.
- Khi user mở app lại, **không replay vô hạn** những tác vụ đã DONE/CANCELLED.

### 15.9. Một state machine tổng hợp

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Rejected: Invalid input
    Received --> Pending: Parsed typed intent
    Pending --> Waiting: App/scene or session unavailable
    Waiting --> Pending: App ready/login completed
    Pending --> Authorized: Account + ACL success
    Pending --> Denied: 401/403/invalid grant
    Pending --> Gone: 404/410/TTL expired
    Pending --> Superseded: New explicit intent/cancel
    Authorized --> Working: Read/import/command
    Working --> Done: Commit + required ACK
    Working --> Retryable: Offline/5xx/transient
    Retryable --> Pending: User retry/backoff eligibility
    Rejected --> [*]
    Denied --> [*]
    Gone --> [*]
    Superseded --> [*]
    Done --> [*]
~~~

Flow này mô tả **nhiều loại tác vụ khác nhau ở mức khái niệm**. Một `OpenReport` có thể DONE sau authorized render; một `ImportAttachment` chỉ DONE sau local/server commit theo contract; một `OAuthCallback` chỉ hoàn tất authentication transaction, **không tự hoàn thành business route**.

## 16. Xây bộ kiểm thử thực thi được cho Android và iOS

### 16.1. Các lớp thử nghiệm và giới hạn

| Lớp | Ví dụ | Kết luận hợp lệ |
| --- | --- | --- |
| **Pure parser unit** | Swift `URLComponents`, domain status reducer | Input hợp lệ/bất hợp lệ phân loại đúng. |
| **Android SDK parser unit với Robolectric hoặc instrumentation** | Android `Uri`/`Intent` test | Parser dùng Android classes xử lý đúng input; chưa chứng minh OS dispatch thật. |
| **Coordinator deterministic test** | Fake session, network barrier, fake clock | Stale callbacks không cướp navigation/account. |
| **Content adapter unit** | Fake stream, size/type errors | Không đọc vô hạn, phân loại grant/stream lỗi. |
| **Android device/emulator UI** | App Link, ACTION_SEND, SAF, notification | OS callback/lifecycle trong môi trường cụ thể. |
| **iOS simulator/device UI** | Universal Link, document picker, Share Extension | Lifecycle/handoff trên môi trường được thử. |
| **Auth integration** | Browser OAuth/ASWebAuthenticationSession và test provider | State/PKCE/redirect/cancel đúng cấu hình được thử. |
| **Backend staging contract** | A/B tenant, ACL changes, version, receipts | Resource/command access đúng ở backend test. |

**Không đánh dấu mọi entry points đã kiểm thử chỉ vì unit parser chạy.** Với Apple/Android verified-link association, thiết bị thật và website cấu hình hợp lệ có thể cần thiết để khẳng định hành vi user click ngoài app.

### 16.2. Kotlin unit test parser qua Android API

Test dạng Android instrumentation hoặc Robolectric thích hợp:

~~~kotlin
import android.content.Intent
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Test

class ReportLinkParserTest {
    private fun view(url: String) =
        Intent(Intent.ACTION_VIEW, Uri.parse(url))

    @Test
    fun validReportPathCreatesTypedEntry() {
        assertEquals(
            EntryParseResult.OpenReport("R-101"),
            parseReportAppLink(
                view("https://fieldnotes.example/reports/R-101")
            )
        )
    }

    @Test
    fun evilHostCannotOpenReport() {
        assertEquals(
            EntryParseResult.Unsupported,
            parseReportAppLink(
                view("https://fieldnotes.example.evil.example/reports/R-101")
            )
        )
    }

    @Test
    fun unsupportedQueryIsRejected() {
        assertEquals(
            EntryParseResult.Unsupported,
            parseReportAppLink(
                view("https://fieldnotes.example/reports/R-101?next=evil")
            )
        )
    }
}
~~~

**Lưu ý:** đây không phải plain JVM test độc lập nếu chưa cấu hình Android SDK/Robolectric; `android.net.Uri` trên JVM stub của Android Gradle Plugin có thể không hoạt động như Android runtime. Test source phải đặt trong source set/môi trường phù hợp.

### 16.3. Swift XCTest cho Universal Link parser

~~~swift
import Foundation
import XCTest

final class UniversalLinkParserTests: XCTestCase {
    func testValidReport() {
        let url = URL(
            string: "https://fieldnotes.example/reports/R-101"
        )!
        XCTAssertEqual(
            parseReportUniversalLink(url),
            .report(id: "R-101")
        )
    }

    func testOtherHostRejected() {
        let url = URL(
            string: "https://evil.example/reports/R-101"
        )!
        XCTAssertEqual(
            parseReportUniversalLink(url),
            .unsupported
        )
    }

    func testNoOpenRedirectQuery() {
        let url = URL(
            string: "https://fieldnotes.example/reports/R-101?next=evil"
        )!
        XCTAssertEqual(
            parseReportUniversalLink(url),
            .unsupported
        )
    }
}
~~~

`URL(... )!` an toàn ở đây vì **fixture cố định trong test**, không phải giải mã input từ người dùng. Với URL từ bên ngoài, code phải xử lý optional/parse failure. XCTest này chứng minh parser thuần, **chưa chạy hệ điều hành giao Universal Link**.

### 16.4. Deterministic race test bằng fake barriers

~~~text
Arrange:
  Active account A, sessionGeneration 12, navigationGeneration 5.
  Trigger external link R-101, hold backend response.
  User switches account to B, generation becomes 13.
  Release old successful response for A.
Assert:
  No protected R-101 content rendered under B.
  No report from A stored in B cache.
  No navigation to R-101 from old event.
  Old callback classified STALE_EVENT.
~~~

Dùng `CompletableDeferred`, fake continuation, XCTest expectation hoặc test scheduler để điều khiển thứ tự. **Không dùng `Thread.sleep` để hy vọng race xảy ra**. Đối với server-side ACL, test riêng backend API với credential B, vì UI fake 403 không chứng minh server an toàn.

### 16.5. Test grant và file không đúng content

~~~text
Fixture F1: provider gives 2 MiB valid JPEG stream.
Fixture F2: MIME says image/jpeg but magic bytes invalid.
Fixture F3: metadata size 1 MiB, stream emits 8 MiB.
Fixture F4: openInputStream throws SecurityException.
Fixture F5: stream ends mid-file.
Fixture F6: user cancels picker.
Expected:
  F1 -> validated staging, not yet backend ACK.
  F2 -> reject BAD_FORMAT.
  F3 -> reject TOO_LARGE at configured byte cap.
  F4 -> GRANT_EXPIRED/NO_PERMISSION, no crash.
  F5 -> partial temporary file cleaned.
  F6 -> cancel, preserve existing draft.
~~~

**Kích thước 2 MiB/8 MiB là ví dụ fixture**, không là giới hạn universal của Android/iOS. Nếu bài tập quy định cap 5 MiB thì F3 quá cap; nếu sản phẩm khác, phải test đúng policy thực tế.

### 16.6. Test backend ACL như một lớp riêng

~~~text
GET /reports/R-101 as A with READ -> 200
GET /reports/R-101 as B without READ -> 403/masked 404
Revoke A READ -> next GET as A denied
POST attachment to R-101 as B -> forbidden
POST same operation K1 twice as A -> one authorized effect
~~~

**Không gửi `actorId=A` trong request rồi cho backend tin không kiểm tra**. Authenticated test phải dùng session/credential gắn actor thật trong test environment. Xem xét cả attachment endpoint, preview, thumbnail, CDN/file download, không chỉ GET report summary.

### 16.7. Test accessibility/unsaved form

Trước khi kích hoạt một external link:

1. Mở form nội bộ, sửa nội dung chưa lưu.
2. Kích hoạt link/share/notification từ OS.
3. Assert app không xóa form trước quyết định user.
4. Với màn hình login/error/choose account, kiểm tra VoiceOver/TalkBack, font scaling và focus.
5. Back navigation phải về destination hợp lý hoặc restore form đúng policy.
6. Nếu user chọn cancel external entry, form state còn nguyên.

Một test kiểm tra đúng report nhưng **làm mất draft của user** vẫn FAIL.

### 16.8. Thu thập evidence có phân loại nguồn

~~~text
Test: Xnn
OS and build:
Source app / browser / test harness:
Input contract (sanitized):
App state:
Account, tenant, backend fixture:
OS callback observed:
Parser/domain state:
Network/backend result:
Navigation/UI observed:
Persisted data / mutation count:
PASS / FAIL / NOT RUN:
Unverified assumptions:
~~~

Đối với URL chứa code OAuth, **không chụp hoặc log raw query**; dùng correlation token không nhạy cảm và các nhãn `STATE_MISMATCH`, `SUCCESS`. Với file ngoài, không đính tệp người dùng thật vào bug tracker nếu không có quy trình bảo mật rõ.

## 17. Ma trận 64 ca kiểm thử X01–X64

Đây là **kế hoạch kiểm thử**, không phải báo cáo các ca đã chạy. Các ca dùng **fixture/tài khoản/tệp giả**, được phân nhóm theo **điểm vào** và **kết quả có thể quan sát**. Mỗi ca cần có `Actual`, môi trường, evidence và `PASS/FAIL/NOT RUN`. **Không tự cộng dồn các ca độc lập**: ví dụ X03 đang sai URL và X60 đang sai account là hai fixture riêng, không được suy nguyên nhân từ một lần thất bại tổng hợp.

### 17.1. X01–X08: Android App Links và URI parsing

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X01** | Android `ACTION_VIEW` HTTPS `/reports/R-101` trên domain hợp lệ. | OS/Activity nhận theo cấu hình test; parser tạo OpenReport(R-101); ACL trước content. |
| **X02** | Link tới host `fieldnotes.example.evil.example`. | Reject host, không fetch report. |
| **X03** | Path thiếu ID hoặc `/admin` ngoài allowlist. | UnsupportedEntry, neutral fallback. |
| **X04** | URL có query `next=https://evil.example` ngoài contract. | Reject query, không open redirect. |
| **X05** | Encoded slash/dot traversal/port lạ/userinfo. | Strict parser reject theo contract, không crash. |
| **X06** | App Link manifest đúng nhưng Digital Asset Links/verification sai. | Report OS dispatch limitation; không gắn nhãn verified PASS. |
| **X07** | Android Activity exported nhận malicious Intent extras trực tiếp. | Validate action/route/ID; không tin `isAuthorized=true`. |
| **X08** | App đã mở, Intent mới qua `onNewIntent`. | Đúng event mới, không replay route cũ mỗi `onResume`. |

### 17.2. X09–X16: Android share, URI và picker

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X09** | `ACTION_SEND` một `content://` JPEG 2 MiB hợp lệ. | Stream copied bounded vào staging, chưa đánh dấu upload ACK. |
| **X10** | `ACTION_SEND_MULTIPLE` gửi nhiều hơn giới hạn 10 file (fixture policy). | Reject/bounded selection; không OOM. |
| **X11** | Metadata `image/jpeg` nhưng stream không phải JPEG. | BAD_FORMAT; không decode/upload bừa. |
| **X12** | URI metadata nhỏ nhưng stream vượt byte cap. | TOO_LARGE, xóa partial temp, không commit attachment. |
| **X13** | Provider trả `SecurityException`/grant bị thu hồi. | Safe NO_PERMISSION/RESELECT; không đoán file path. |
| **X14** | User cancel `ACTION_OPEN_DOCUMENT`. | Null/cancel state, giữ form và không tạo file rỗng. |
| **X15** | Persistable grant từ SAF được hỗ trợ, app reopen sau restart. | File đọc lại được nếu grant còn; không giả mọi share URI persistable. |
| **X16** | App chết sau temp copy nhưng trước DB receipt. | Cleanup/reconcile orphan; không tự upload nhầm account. |

### 17.3. X17–X24: Android notification, shortcut, widget, lifecycle

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X17** | FCM message đến trong foreground, user chưa tap. | Không tự navigate. |
| **X18** | Notification tap cold start. | Activity nhận PendingIntent, chờ root/auth/ACL, mở đúng target. |
| **X19** | N-101/N-102 chỉ khác extras nhưng cùng PendingIntent identity. | Test phát hiện collision; sau sửa hai tap mở đúng từng target. |
| **X20** | Dùng `FLAG_IMMUTABLE` + `FLAG_UPDATE_CURRENT` có chủ ý. | Sender không sửa fill-in; app creator cập nhật cùng identity đúng contract. |
| **X21** | Shortcut cũ trỏ R-101 sau logout A/login B. | Không mở protected data A dưới B. |
| **X22** | Widget tap trỏ report đã bị xóa. | Không tạo đối tượng giả; safe unavailable. |
| **X23** | Notification action APPROVE bị replay. | Auth+role+version+idempotency, không mutation hai lần. |
| **X24** | Activity rotation/process death so với force-stop. | Báo đúng dạng lifecycle test, khôi phục pending state theo policy, không claim OS guarantee quá mức. |

### 17.4. X25–X32: iOS Universal Links, URL và scene

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X25** | Universal Link `/reports/R-101` từ app ngoài tới iOS. | OS dispatch theo associated-domain config; guarded route. |
| **X26** | Universal Link host/path không đúng allowlist. | Reject, không mở detail. |
| **X27** | SwiftUI `onOpenURL` nhận custom scheme ngoài contract. | Unsupported entry; không xử lý như OAuth/Report tùy tiện. |
| **X28** | App cold start link tới report yêu cầu login. | Pending route tới scene ready, login rồi ACL, không render sớm. |
| **X29** | iPad có S1/S2; link do S2 nhận. | Không thay S1 NavigationPath hoặc mất draft của S1. |
| **X30** | Hai lifecycle adapters cùng nhận một event. | Dedup theo event, không push duplicate detail. |
| **X31** | Restore NavigationPath R-101 nhưng ACL bị revoke. | Guard lại, không render cached protected content. |
| **X32** | Associated Domains/AASA config thiếu hoặc user chọn browser. | Ghi OS dispatch đúng thực tế, không gắn parser PASS thành Universal Link PASS. |

### 17.5. X33–X40: iOS Share Extension, fileImporter, scoped file

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X33** | Share Extension nhận 1 ảnh hợp lệ từ app nguồn. | Validate/copy khi grant còn; lưu pending import ID đúng. |
| **X34** | `NSItemProvider` không hỗ trợ UTType requested. | Safe unsupported type; không crash. |
| **X35** | File representation URL tạm biến mất sau callback. | Không lưu path tạm để main app đọc về sau; dùng staging copy. |
| **X36** | Extension chết giữa copy và DB/App Group handoff. | Orphan cleanup/transaction recovery, không ghi success giả. |
| **X37** | B mở app sau khi A staged file từ extension. | Không upload vào B/report B khi chưa có lựa chọn/ACL đúng. |
| **X38** | SwiftUI `fileImporter` cancel. | Preserve draft, không tạo empty file. |
| **X39** | Security-scoped URL mất grant hoặc bookmark stale. | Re-select/permission state, không mở file không được phép. |
| **X40** | File iCloud không local, mất mạng, hoặc bị rename. | Safe file availability handling, không coi là report backend 403. |

### 17.6. X41–X48: OAuth, browser callback và App Intents

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X41** | OAuth callback không có pending transaction. | Reject, không tự login. |
| **X42** | Callback có state sai hoặc URL host/path khác registered redirect. | Reject CSRF/unsupported callback, không log code. |
| **X43** | Authorization code replay sau TX completed. | Không tạo session/side effect mới, state consumed. |
| **X44** | PKCE verifier mất sau process death. | Không exchange bằng state giả; restart auth với thông báo đúng. |
| **X45** | User hủy ASWebAuthenticationSession/browser. | CANCELLED, không báo login thành công. |
| **X46** | OAuth login thành công account B, pending report thuộc A. | LOGIN_SUCCESS riêng, report không mở trước account/ACL check. |
| **X47** | Siri/App Intent yêu cầu APPROVE trong trạng thái chưa auth. | Request user action/confirmation phù hợp, không commit. |
| **X48** | App Intent/Widget background update không có scene. | Cập nhật domain state phù hợp, không auto-navigate. |

### 17.7. X49–X56: quyền, session, race và trải nghiệm

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X49** | A có READ R-101 khi mở App Link. | Backend GET 200, render authorized current state. |
| **X50** | B không có READ R-101. | 403/masked 404; không lộ title/attachments/cache. |
| **X51** | A bị thu hồi quyền sau link phát sinh, trước GET. | GET re-authorizes và từ chối; không render stale cache. |
| **X52** | Account A logout/B login trong lúc callback A pending. | Session generation bỏ callback A, B UI/cache không bị nhiễm. |
| **X53** | User mở R-101 rồi R-202, response R-101 về sau. | Latest explicit tap wins theo host; R-101 không cướp màn hình. |
| **X54** | User sửa form chưa lưu, nhận external entry. | Prompt/preserve draft theo UX contract; không tự pop stack phá dữ liệu. |
| **X55** | Nội dung report đã bị xóa hoặc backend 410. | Safe unavailable, không login loop hoặc tạo report giả. |
| **X56** | Device offline, chưa có offline entitlement. | Chưa thể kiểm tra quyền; không render protected cache tùy tiện. |

### 17.8. X57–X64: mutation, privacy, recovery và báo cáo bằng chứng

| Mã | Tiền điều kiện/thao tác | Expected |
| --- | --- | --- |
| **X57** | A có READ nhưng không WRITE_ATTACHMENT, file hợp lệ. | Backend từ chối attachment; đọc được file không cấp business WRITE. |
| **X58** | Upload bytes hoàn tất nhưng backend trả 409 revision conflict. | Không ACKED, xử lý conflict/reconcile, không giả success. |
| **X59** | App chết sau server commit trước local upload ACK. | Retry/reconcile cùng operation ID, một business effect. |
| **X60** | Callback share/report R-101 bắt đầu dưới A, kết thúc sau B login. | Không commit file vào B/tenant W-2. |
| **X61** | URL có secrets, OAuth code hoặc file PII trong logs. | Privacy/security review phát hiện và loại bỏ raw secrets. |
| **X62** | Notification/Widget hiển thị trên lock screen thiết bị dùng chung. | Không lộ nội dung nhạy cảm vượt disclosure policy. |
| **X63** | External entry lỗi ngay sau app cold start hoặc DB migration. | Không crash, bounded pending state, neutral recovery. |
| **X64** | Tổng hợp unit PASS nhưng OS device/backend contract chưa chạy. | Report nêu đúng `UNIT PASS; DEVICE NOT RUN; BACKEND NOT RUN`, không tuyên bố release-ready. |

### 17.9. Liên kết test matrix với trách nhiệm kiểm chứng

| Nhóm | Test ưu tiên | Nguồn bằng chứng |
| --- | --- | --- |
| URL/route parser | X01–X08, X25–X32 | Parser unit + OS association/device. |
| Tệp và URI grants | X09–X16, X33–X40 | Fake stream + provider/picker/extension integration. |
| Callback/lifecycle | X17–X24, X28–X31, X48–X54 | Activity/scene/notification interaction tests. |
| OAuth/authentication | X41–X46 | Test provider/browser and state/PKCE transaction. |
| Backend authorization | X49–X51, X57–X59 | Authenticated API contract, server receipts. |
| Security/privacy | X02–X05, X37, X50, X60–X62 | Threat model, payload/log/cache inspection. |
| Recovery/release scope | X24, X36, X44, X63–X64 | Process death test, stored checkpoints, evidence audit. |

### 17.10. Test report mẫu cho X52 (late response sau logout)

~~~text
Test ID: X52
Layer: coordinator integration (+ backend/device separately)
Fixture: R-101 belongs to W-1, A can READ, B cannot
App state: warm foreground, account A, sessionGeneration=12
Action:
  A opens external link R-101; backend response held
  A logs out, B logs in; sessionGeneration=13
  release old HTTP 200 response under A
Expected:
  no protected content rendered under B
  no A data in B cache
  old callback classified STALE_EVENT
  B token not used to finish A request
Actual: ...
Evidence: fake barrier trace, DB/cache scope, UI screenshot
Result: PASS / FAIL / NOT RUN
~~~

Đây chỉ là **bản mẫu có Expected**, chưa có `Actual`. Một fake backend trả 200 có thể chứng minh coordinator bỏ callback cũ nhưng **không tự chứng minh production backend áp ACL**; cần test server A/B riêng.

## 18. Bài thực hành FieldNotes: ma trận điểm vào và hành động được phép

### 18.1. Bối cảnh bài tập độc lập

Ứng dụng giả định **FieldNotes** chạy trên Android và iOS. Người dùng có thể mở biên bản qua link/notification/widget, nhập ảnh từ app khác, chọn PDF bằng document picker và đăng nhập bằng trình duyệt OAuth. Cùng màn hình chi tiết report cũng có nút mở từ danh sách nội bộ.

**Tất cả dữ liệu sau là fixture**, không phải hệ thống, địa chỉ hay tệp thực:

| Thành phần | Dữ kiện giả định |
| --- | --- |
| Account **A** | `technician-A`, thuộc workspace **W-1**. |
| Account **B** | `technician-B`, thuộc workspace **W-2**. |
| Report **R-101** | Thuộc W-1. A có `READ_REPORT` và `WRITE_ATTACHMENT` ở baseline; B không có quyền. |
| Report **R-202** | Thuộc W-2. B có READ; A không có quyền. |
| Report **R-103** | Đã xóa, API trả 404/410 theo fixture. |
| HTTPS domain | `https://fieldnotes.example` (domain giả). |
| Link **L1** | `https://fieldnotes.example/reports/R-101`. |
| Link **L2** | `https://evil.example/reports/R-101` (host không được phép). |
| Notification **N-101** | Content tap mở `REPORT/R-101`; không chứa full report. |
| Image **IMG-01** | JPEG giả có nội dung hợp lệ, **2 MiB**. |
| Image **IMG-02** | Khai báo JPEG nhưng magic bytes sai. |
| Image **IMG-03** | Metadata báo 1 MiB nhưng stream thực tế **8 MiB**. |
| File cap | Giới hạn nhập một tệp **5 MiB** trong bài tập. |
| PDF **DOC-01** | PDF giả hợp lệ, dùng SAF/fileImporter, không có PII. |
| OAuth transaction | `TX-1`, app tạo `state=S1` và PKCE verifier riêng; callback giả `code=C1,state=S1`. |
| Mark-read | N-101 dùng operation ID `OP-READ-1`. |
| Attachment | Gắn IMG-01 vào R-101 dùng operation ID `OP-ATT-1`. |

**Baseline:** A đăng nhập, session generation 12, mạng online, READ/WRITE R-101 hợp lệ. **Các ca B login, revoke, offline, file lỗi và OAuth replay là nhánh độc lập.** Không cộng một file sai MIME vào danh sách đã import, không lấy response 403 trong fixture B để kết luận fixture A baseline cũng bị cấm.

### 18.2. Nhiệm vụ A — Kiểm kê điểm vào

Tạo bảng cho **ít nhất mười nguồn**:

~~~text
Android App Link
Android ACTION_SEND / ACTION_SEND_MULTIPLE
Android ACTION_OPEN_DOCUMENT
Android notification tap
Android widget / shortcut
iOS Universal Link
iOS Share Extension
iOS fileImporter
iOS UNNotificationResponse
OAuth browser callback

For each:
  OS callback / component
  Minimum payload or URI
  Required permission/grant
  Domain intent
  Validation/authorization
  Error/fallback
~~~

**Đầu ra A:** bảng đối chiếu hai nền tảng. Không gắn `READ_REPORT` vào `content://` grant hoặc coi document picker là upload success.

### 18.3. Nhiệm vụ B — Một route chung, nhiều nguồn

Thiết kế handler:

~~~text
openReport(source, targetId, accountHint?, eventId):
  validate source/target
  await app/scene ready
  inspect active account + session generation
  if wrong account -> ask user or cancel
  fetch via backend enforcing READ_REPORT
  if 200 and event/session current -> render
  if 401 -> login
  if 403/masked 404 -> safe unavailable
  if offline -> retry according to policy
~~~

Thử **L1 App Link**, **N-101 notification**, **widget R-101** và **internal list click** đều có authorized result dưới A, nhưng **không render dưới B**. Không viết bốn permission implementations khác nhau.

**Đầu ra B:** typed event/domain guard và bảng A/B/revoked resource.

### 18.4. Nhiệm vụ C — Android Intent parser

~~~text
Accepted: https://fieldnotes.example/reports/R-101
Rejected: https://evil.example/reports/R-101
Rejected: https://fieldnotes.example/admin
Rejected: https://fieldnotes.example/reports/R-101?next=evil
Rejected: missing/oversized target ID
~~~

Viết parser `ACTION_VIEW` và `/reports/{id}`, Activity nhận theo `onCreate/onNewIntent` tương ứng; **handoff vào coordinator trước navigation**.

**Đầu ra C:** code, năm assertions và kế hoạch device test OS dispatch.

### 18.5. Nhiệm vụ D — Android share tệp và permission

Chạy **ba fixture độc lập**:

**D1 — IMG-01:** A nhận `ACTION_SEND content://...` với JPEG 2 MiB. Copy bounded vào private staging (cap 5 MiB), validate format, **hỏi A chọn report R-101**, backend check WRITE_ATTACHMENT, upload operation `OP-ATT-1`, chỉ `ACKED` sau server receipt.

**D2 — IMG-02:** khai báo JPEG nhưng magic bytes sai → **BAD_FORMAT**, không tạo attachment.

**D3 — IMG-03:** metadata 1 MiB nhưng stream 8 MiB → **TOO_LARGE** khi vượt 5 MiB, xóa partial staging và không commit.

**Đầu ra D:** byte-count trace, error states, URI-grant tests và idempotency. Không suy D2/D3 từ metadata đơn thuần.

### 18.6. Nhiệm vụ E — Android SAF và iOS fileImporter

Với DOC-01:

~~~text
Android:
  ACTION_OPEN_DOCUMENT -> Uri
  SAF grants; persist permission only if supported
  ContentResolver bounded read / private copy

iOS:
  fileImporter -> URL
  security-scoped access when required
  bounded read/copy within scope
  validate PDF then commit staging
~~~

Thử picker cancel, grant revoked, moved file, iCloud unavailable và app process restart. **Không coi path string là quyền đọc vĩnh viễn**.

**Đầu ra E:** test flow và quyết định copy nội bộ hay giữ external bookmark/grant.

### 18.7. Nhiệm vụ F — iOS Share Extension và App Group

Nguồn ngoài share IMG-01 qua `NSItemProvider` vào extension:

1. Extension validate UTType, size cap và content.
2. Copy representation vào protected staging **khi quyền còn hiệu lực**.
3. Ghi `pendingImportId` vào App Group nếu cấu hình có hỗ trợ.
4. User mở app chính; account/tenant được kiểm tra lại.
5. Không upload nếu active account B hoặc chưa chọn report đích.
6. Cleanup orphan/expired pending imports.

**Đầu ra F:** sơ đồ hai process, lifetime chart và fake + device test plan.

### 18.8. Nhiệm vụ G — OAuth callback hợp lệ và callback giả

Hai fixture:

**G1 (happy path):**

~~~text
App creates TX-1, state S1, PKCE verifier.
Browser returns callback(code=C1, state=S1).
App verifies live TX-1, exchanges C1 with verifier.
Authorization server confirms account A.
Pending report R-101 remains active.
Backend GET R-101 with A -> 200.
~~~

**G2 (tampered/replayed):**

~~~text
Callback arrives with state=S2 (not S1), OR
TX-1 was already completed and callback repeated.
Expected: reject callback, no new login/route.
~~~

**G1 và G2 độc lập**. Không log C1/verifier thật trong evidence; chỉ dùng synthetic/test IDs. **Đầu ra G:** auth transaction state machine và tests state mismatch, no pending transaction, expired, cancel, code reuse.

### 18.9. Nhiệm vụ H — Đổi tài khoản khi callback đến muộn

~~~text
T0: A active, sessionGeneration=12; app opens L1/R-101.
T1: Backend GET starts under A, response held.
T2: A logs out; B logs in, generation=13.
T3: Delayed HTTP 200 from A arrives.
Expected:
  R-101 NOT rendered under B.
  A content not copied into B cache.
  No retry with B token to finish A's route.
  Old event classified STALE_EVENT.
~~~

**Đầu ra H:** fake barrier test và screenshot/trace được redacted. Chỉ test coordinator **không chứng minh backend production ACL**.

### 18.10. Nhiệm vụ I — Widget, notification và mutation

Tạo N-101 và widget target R-101:

1. Nhận push/refresh widget **không tự mở UI**.
2. User tap content → route, check READ.
3. User chọn action `MARK_READ` N-101 → authorize inbox item, mutation `OP-READ-1`.
4. Fake duplicate tap/retry **cùng operation ID**; server effect count **1** theo contract.
5. B active hoặc A bị revoke → không đọc/sửa nội dung cấm.
6. User tắt notification permission vẫn được mở report từ UI nếu có quyền.

**Đầu ra I:** phân biệt delivery, action và content tap, cùng idempotency test.

### 18.11. Nhiệm vụ J — Chứng cứ từng mức

~~~text
Module: MOBILE_APPLICATION_DEVELOPMENT
Lesson: External entry points
App build / OS:

UNIT:              PASS / FAIL / NOT RUN
ANDROID DEVICE:    PASS / FAIL / NOT RUN
IOS DEVICE:        PASS / FAIL / NOT RUN
AUTH FLOW:         PASS / FAIL / NOT RUN
BACKEND ACL:       PASS / FAIL / NOT RUN
PRIVACY REVIEW:    PASS / FAIL / NOT RUN

Test ID, input source:
Account / tenant:
OS callback observed:
Expected:
Actual:
Evidence:
Remaining risk:
~~~

**Đầu ra J:** evidence cho ít nhất 12 ca, gồm URL sai host, URI không có grant, OAuth state mismatch, đổi account, backend forbidden, double callback và file size cap. Chưa chạy thì ghi **NOT RUN**, không tự copy Expected sang Actual.

### 18.12. Worksheet người học

~~~text
FieldNotes fixture (independent scenarios):

L1 App Link + A -> ...
L1 App Link + B -> ...
L2 evil host -> ...
N-101 tapped after logout -> ...
IMG-01 (2 MiB, cap 5 MiB) -> local staging ... / backend ...
IMG-02 false JPEG -> ...
IMG-03 8 MiB stream, cap 5 MiB -> ...
DOC-01 picker cancelled -> ...
iOS extension temporary URL lifetime -> ...
OAuth S1 valid -> ...
OAuth S2 mismatched/replayed -> ...
Old callback under A after B login -> ...
Widget update without user tap -> ...
Mutation OP-READ-1 replay -> ...

Which backend operation needs ACL? ...
What persists across process death? ...
What must not be logged? ...
Which tests are NOT RUN? ...
~~~

### 18.13. Tự đối chiếu kết quả cốt lõi

- **L1/A:** route `OpenReport(R-101)` hợp lệ; backend kiểm tra READ và trả 200 theo baseline, sau đó hiển thị.
- **L1/B:** URL vẫn hợp lệ về cú pháp nhưng backend từ chối, **không render cache của A**.
- **L2:** host không nằm allowlist, reject tại parser trước backend.
- **N-101 sau logout:** pending route phải kiểm tra lại account/session/ACL, không tự dùng quyền A trước đó.
- **IMG-01:** 2 MiB nằm trong cap 5 MiB, nếu bytes hợp lệ thì **LOCAL_READY**, nhưng chưa thành `ACKED` tới khi backend WRITE và receipt thành công.
- **IMG-02:** `BAD_FORMAT`, không import.
- **IMG-03:** stream 8 MiB vượt cap 5 MiB, `TOO_LARGE`, xóa partial staging.
- **DOC-01 cancel:** cancel state, giữ nháp, không có file mới.
- **iOS extension URL:** copy khi còn hiệu lực, không chỉ giữ path temp.
- **OAuth S1:** cần live TX-1/state/PKCE verification và token exchange thật; sau login A vẫn cần ACL R-101.
- **OAuth S2/replay:** reject callback; không tạo session mới.
- **Late callback A sau B login:** `STALE_EVENT`, không render/cache sang B.
- **Widget update:** không auto-navigate.
- **`OP-READ-1` replay:** nếu backend có idempotency contract được thiết kế, một business mutation effect.

**Đây là đáp án cho fixture giả**, không phải kết quả đã chạy Android/iOS thật. Nếu backend không có idempotency support, không được tuyên bố `OP-READ-1` chắc chắn chỉ có một effect. Nếu chưa kiểm tra OS dispatch/ACL thực, ghi **NOT RUN** phù hợp.

## 19. Chẩn đoán lỗi và quan sát chất lượng điểm vào

### 19.1. Đừng sửa sai tầng

| Triệu chứng | Tầng có thể lỗi | Bằng chứng cần tìm | Không nên làm |
| --- | --- | --- | --- |
| App Link không mở ứng dụng | OS association/manifest/user preference | Domain verification, app build/signature, OS/browser | Xóa backend ACL để “sửa link”. |
| App mở nhưng vào Home thay vì detail | Parser/coordinator/scene readiness | Raw action đã redacted, parse outcome, queue/consumption | Gọi navigate vô điều kiện trong onResume. |
| Notification N-101 mở nhầm R-202 | PendingIntent identity collision hoặc stale route | requestCode/action/data, extras, event generation | Dùng `FLAG_MUTABLE` để che lỗi identity. |
| Share image thất bại trên một ứng dụng nguồn | URI grant/ClipData/MIME/provider | Intent flags, stream errors, provider behavior | Đòi quyền storage rộng hoặc tự biến URI thành File path. |
| Picker mở tệp rồi restart không đọc được | Temporary URI permission/expired bookmark | Picker contract, persisted grant, provider availability | Giả `content://` hoặc security-scoped URL vĩnh viễn. |
| iOS Share Extension thấy file nhưng main app không thấy | Process boundary/App Group/staging | Extension receipt, container entitlement, file lifetime | Truy cập singleton heap của app chính. |
| OAuth callback có code nhưng app vẫn không login | State/PKCE/redirect mismatch hoặc transaction expired | Auth transaction ID, validation class, test provider response | Bỏ state check và chấp nhận code. |
| User B nhìn thấy report A trong một frame | Cache/session generation/ACL | UI frame trace, cache partition, old request owner | Render cache trước 403 cho nhanh. |
| Widget bấm không chuyển màn hình | OS interaction/lifecycle/typed intent | Widget action type, app foreground state, host | Ép mọi background callback mở UI. |
| Upload file “100%” nhưng report không có attachment | Server validation/ACK hoặc conflict | HTTP receipt, outbox state, operation ID | Đánh dấu ACKED chỉ vì bytes=100%. |
| Link hoạt động trên simulator nhưng không trên thiết bị | Association/signing/OS preferences | AASA/Digital Asset Links, team ID, signing | Kết luận mọi device đã PASS. |
| Crash khi nhận deep link dài/lạ | Parser/URL decoding/size bounds | Sanitized payload shape, stack trace class | In đầy đủ URL chứa token vào logs. |

### 19.2. Một log trace không có secrets

~~~text
event=external_entry_received
source=ANDROID_APP_LINK
entryKind=OPEN_REPORT
schemaVersion=1
entryToken=opaque-non-secret
appState=COLD_START

event=external_entry_resolved
entryToken=opaque-non-secret
result=WRONG_ACCOUNT
elapsedBucket=under_1s
~~~

`entryToken` là opaque trace token giả, **không được chứa URL đầy đủ, OAuth code, raw report body, token, đường dẫn tệp riêng tư hay PII**. Nếu IDs có thể liên kết dữ liệu nhạy cảm, không đưa vào analytics không cần thiết; dùng aggregate/categorized outcomes hoặc scoped IDs theo privacy policy.

### 19.3. Các metric hữu ích nhưng không được dùng làm ACL

| Metric | Tác dụng | Cần diễn giải đúng |
| --- | --- | --- |
| Entry parse rejection rate theo source | Phát hiện payload/config mới hoặc abuse. | Rejection an toàn có thể là **kết quả đúng**, không tự giảm guard. |
| OS dispatch success theo device/build | Kiểm tra App Link/Universal Link/notification callback. | Chưa chứng minh quyền backend. |
| Tap-to-guard / tap-to-authorized-content latency | UX cold start/auth/network. | Tối ưu không được render trước ACL. |
| Share import validation failure | Theo dõi URI/MIME/size/provider issues. | Không log raw file names/content. |
| Wrong-account/stale-event count | Phát hiện token binding/lifecycle races. | Không gắn account cá nhân vào public telemetry. |
| Auth state mismatch/replay rejected | Quan sát callback bất thường. | Không log OAuth code/PKCE verifier. |
| Duplicate mutation prevented | Theo dõi server idempotency behavior. | Cần kết quả server, không chỉ UI button click count. |
| Unavailable/revoked resource rate | Phát hiện stale links và report thay đổi. | Không công bố tài nguyên tồn tại ở tenant khác. |

**“Tỷ lệ opened content cao hơn” không phải mục tiêu nếu đạt được bằng cách giảm bảo mật.** Một `ACCESS_DENIED` đúng là bảo vệ dữ liệu; phân loại đúng giúp tránh sửa sai.

### 19.4. Runbook khi App Link/Universal Link không mở app

~~~text
1. Capture OS/device/version, app bundle/package/signing/build.
2. Determine link source: browser, mail, chat, adb/test harness.
3. Verify scheme/host/path and expected link association.
4. Android: verify manifest + Digital Asset Links + user preferences.
5. iOS: verify Associated Domains + AASA + team/bundle IDs.
6. Observe whether OS dispatch reached the app/scene.
7. If reached, inspect parser outcome and pending-entry coordinator.
8. If parsed, test session/account/backend ACL separately.
9. Add regression test for the precise broken layer.
~~~

Không sửa lỗi association bằng cách **export mọi Activities** hoặc chấp nhận mọi URL schemes. Giữ đúng bề mặt entry point đã thiết kế.

### 19.5. Runbook khi share/tệp nhập bị hỏng

~~~text
1. Record source app, OS, declared MIME/UTType, URI scheme.
2. Verify grant/temporary URL lifetime; never log raw sensitive path.
3. Check actual stream byte length and format validation result.
4. Inspect size/time/decode budgets and partial-file cleanup.
5. Confirm user-selected destination and current account scope.
6. Check backend WRITE_ATTACHMENT and conflict responses.
7. Check operation receipt/idempotency if network had uncertain ACK.
8. Test a synthetic provider/file reproducing the exact error.
~~~

Khi `SecurityException` hoặc security-scoped URL failure xảy ra, **không kết luận backend 403**. Đó là hai permission systems khác nhau.

### 19.6. Runbook khi OAuth callback bị lỗi

~~~text
1. Identify callback source/redirect URI shape without secrets.
2. Check pending transaction existence/TTL and expected redirect URI.
3. Verify state correlation, PKCE verifier presence and OIDC nonce
   if protocol uses it.
4. Check browser/session cancel and multiple simultaneous attempts.
5. Check code reuse/replay and transaction consumed state.
6. Check account resulting from authentication before pending route.
7. Verify backend ACL on business target separately.
8. Add test for state mismatch and process death.
~~~

Không đưa full callback URL vào ticket/analytics. Một `STATE_MISMATCH` có thể chỉ là expired session hoặc race, cũng có thể chỉ ra input độc hại; phải điều tra theo evidence, không tự động mở route để giảm lỗi.

### 19.7. Báo cáo thay đổi hệ thống phải có phạm vi

Nếu app nâng target SDK, đổi provider OAuth, chuyển sang SwiftUI scenes hoặc đổi FCM/AndroidX version:

- Re-run **entry points thuộc vùng ảnh hưởng**, không chỉ unit parser.
- Kiểm tra Android PendingIntent mutability/exported requirements.
- Kiểm tra iOS Associated Domains/scene/Share Extension lifecycle.
- Kiểm tra dữ liệu pending đã lưu từ app version cũ, schema migration.
- Kiểm tra tập hợp accounts/tenants và quyền backend.
- Ghi kết quả theo **device/OS/build/provider** đã thực thử.

Không tuyên bố “tất cả external entries PASS” nếu mới chạy một emulator và một account A baseline.

## 20. Checklist trước phát hành tính năng điểm vào ngoài luồng

### 20.1. Bản đồ entry points

- [ ] Đã liệt kê **mọi Intent filter/URL scheme/App Link/Universal Link/extension/widget/action/notification/assistant/OAuth callback** mà app thực sự hỗ trợ.
- [ ] Đã phân biệt **user interaction** với background delivery/update.
- [ ] Có một typed entry/domain intent chung và allowlist route/action types.
- [ ] Chỉ export Android components cần nhận input ngoài, `android:exported` đúng API/manifest policy.
- [ ] iOS entitlements/Associated Domains/extension points được khai báo đúng nhu cầu.
- [ ] Mỗi route có schema version, constraints và explicit fallback.
- [ ] Không suy route từ notification title/body hoặc filename.
- [ ] Không đưa nguyên business objects/credentials vào route arguments.
- [ ] Có `entryId/source/generation` cần thiết để phát hiện callback trùng, nhưng không biến ID nhạy cảm thành public tracking token.
- [ ] Khi source không hỗ trợ, app không crash hoặc tự mở admin/debug screens.

### 20.2. Deep links và URL parsing

- [ ] App Link/Universal Link host, scheme, path, port và query được kiểm tra qua **URI components**, không qua `contains`.
- [ ] Có tests host spoofing, userinfo, path traversal, encoded slash, trailing slash, URL dài và Unicode.
- [ ] Verified HTTPS link association đã được thử bằng **OS dispatch thực** trên môi trường công bố.
- [ ] Custom URL schemes không được tin là nguồn xác thực.
- [ ] Link bên ngoài mở content phải qua session/account/backend ACL.
- [ ] Không mở redirect/arbitrary WebView URL từ push/link nếu không có policy/allowlist.
- [ ] Report đã xóa, đổi version hoặc mất quyền có trạng thái tương ứng.
- [ ] Có test mở cùng URL khi app foreground, background, cold start, restored state.
- [ ] Hạn chế clone app/task stack/back stack và không làm mất unsaved forms.

### 20.3. Android: Intents, shares và SAF

- [ ] `onCreate/onNewIntent` đều chuyển raw Intent qua parser, không auto navigate.
- [ ] Intent extras/Parcelable được kiểm tra kiểu, thiếu/size/unknown actions.
- [ ] Notification PendingIntent identity không collision khi có nhiều notification; extras không bị hiểu là key unique.
- [ ] `FLAG_IMMUTABLE/FLAG_MUTABLE/FLAG_UPDATE_CURRENT` được chọn theo contract và target SDK.
- [ ] Tránh notification trampolines/background Activity starts trái giới hạn OS.
- [ ] Notification received/FCM callback không tự mở UI khi user chưa tap.
- [ ] Widget/shortcut/assistant entry luôn qua guard, không giả user đang ở đúng account.
- [ ] `ACTION_SEND/MULTIPLE/VIEW` nhận đúng forms của URI/ClipData được feature hỗ trợ.
- [ ] Chỉ dùng ContentResolver cho `content://`; không convert trực tiếp sang File path.
- [ ] Không tự gọi `takePersistableUriPermission` với mọi share URI.
- [ ] SAF `OPEN_DOCUMENT/GET_CONTENT/CREATE_DOCUMENT` được phân biệt theo nhu cầu.
- [ ] Activity Result launchers đăng ký ổn định và user cancel được xử lý không gây mất draft.
- [ ] Có cap số files, bytes, decoding resources và timeout/cancellation.
- [ ] Content type được kiểm tra từ bytes/decoder, không tin riêng MIME/filename.
- [ ] File temp được dọn khi copy lỗi và có reconciliation sau process death.
- [ ] App không đòi storage permission rộng nếu system picker/SAF đủ.

### 20.4. iOS/iPadOS: scenes, extension và file access

- [ ] SwiftUI `onOpenURL/onContinueUserActivity` hoặc UIKit scene/app delegate callback được tích hợp theo lifecycle thực.
- [ ] Có scene owner/navigation coordinator; không sửa mọi `NavigationPath` từ singleton.
- [ ] Universal Links đã được thử với Associated Domains/AASA, đúng build/signing.
- [ ] Share Extension được xem là process/target riêng, không dựa ViewModel của app chính.
- [ ] App Group handoff (nếu dùng) có staged receipt/owner scope và cleanup.
- [ ] `NSItemProvider` temporary representation được copy **trong lifetime hợp lệ**.
- [ ] `fileImporter` user cancel, multiple selection và file availability được xử lý.
- [ ] Security-scoped resource được mở/đóng đúng phạm vi I/O; bookmarks stale/revoke có fallback.
- [ ] iCloud/file coordination/rename/network constraints được kiểm thử nếu tính năng hỗ trợ.
- [ ] Mã độc/file giả/size vượt giới hạn không làm extension crash hoặc lưu file bẩn.
- [ ] WidgetKit/App Intents/Siri không assume app scene hoặc authenticated session đang có.
- [ ] Background URLSession/BGTask completion không tự trở thành foreground navigation.
- [ ] UNNotificationCenter `willPresent` khác `didReceive response`, action identifiers được xử lý riêng.

### 20.5. OAuth, login và backend authorization

- [ ] OAuth redirect URI được so khớp với transaction đã tạo, không nhận arbitrary callback.
- [ ] `state` không bị bỏ qua, PKCE verifier/challenge được quản lý đúng và OIDC nonce khi áp dụng.
- [ ] Callback đã consume/expired/replayed không tạo session hoặc route mới.
- [ ] Cancel/no pending transaction/process death có error state trung thực.
- [ ] Không log authorization code, verifier, token hoặc raw callback URL.
- [ ] Login thành công dưới B **không** tự mở pending report của A.
- [ ] Backend GET report tự check per-object `READ_REPORT` tại thời điểm trả dữ liệu.
- [ ] Backend attachment upload/finalize tự check `WRITE_ATTACHMENT` và version.
- [ ] Mutation/notification actions cần ACL/idempotency, không tin flags trong Intent.
- [ ] 401, 403/masked 404, 410, 409, offline, 5xx được phân biệt rõ.
- [ ] Cache phân vùng theo account/tenant và không render protected data trước ACL theo policy.
- [ ] Offline entitlement nếu có được review về owner, expiry, encryption và revocation.
- [ ] Session generation chặn callback cũ sau logout/account switch.

### 20.6. Navigation, concurrency và restore

- [ ] Coordinator có pending/ready/consumed/cancelled/superseded/expired states và TTL.
- [ ] Không gọi `navigate()` trước khi root/scene/session ready.
- [ ] Multiple taps/callbacks có event identity và dedup phù hợp.
- [ ] Latest explicit tap wins trong một host hoặc queue bounded theo product policy.
- [ ] Response cũ không cướp màn hình sau user action mới.
- [ ] Multi-scene/multi-window giữ đúng owner và không làm mất draft của scene khác.
- [ ] Form chưa lưu được bảo toàn hoặc hỏi trước khi đổi destination.
- [ ] Pending route qua process death, nếu persist, chỉ mang dữ liệu nhỏ không nhạy cảm và **re-validate**.
- [ ] Grant tệp/OAuth state không được giả còn nguyên sau restart.
- [ ] Background callbacks không tự đẩy UI lên foreground trái OS policy.
- [ ] Remote side effects được đối chiếu bằng operation receipt, không dựa “bytes đã gửi”.

### 20.7. Privacy, logs và vận hành

- [ ] Không hiển thị full report/PII trên lock screen/widget/share preview khi không phù hợp disclosure.
- [ ] Push/device token binding với user được xử lý khi logout/rotation theo policy.
- [ ] Staged file/App Group/URI metadata có retention và secure cleanup.
- [ ] Logs chứa error class/trace token tối thiểu, không có secrets/raw file content.
- [ ] Có test account B không thấy một frame dữ liệu cache A.
- [ ] Có user-visible error/fallback cho invalid URL, expired grant, missing content, auth required, wrong account và offline.
- [ ] Có incident runbook cho association lỗi, share lỗi, OAuth mismatch và suspected data leakage.
- [ ] Accessibility: TalkBack/VoiceOver, text scaling, focus sau login/deep link và error screens.
- [ ] Không suy analytics/open rates như bằng chứng quyền hoặc hoàn tất business.

### 20.8. Kiểm thử và chứng cứ

- [ ] Parser unit tests phủ malicious URLs, ID/type, schema/version, payload limits.
- [ ] Android instrument/device tests phủ App Link, share, picker, notification, shortcut, process lifecycle.
- [ ] iOS device/UI tests phủ Universal Link, scenes, Share Extension, fileImporter, notification, App Intents nếu dùng.
- [ ] OAuth integration tests phủ state mismatch, PKCE, replay, cancel và callback after process death.
- [ ] Backend authenticated contract tests phủ A allowed/B denied, revoke, object ACL, mutation version/idempotency.
- [ ] Fake network barrier tests phủ late response/account switch/new user navigation.
- [ ] File provider/fake stream tests phủ huge stream, MIME mismatch, lost grant, partial copy và orphan cleanup.
- [ ] Force-stop/force-quit được báo là test khác OS-managed process death/recreation.
- [ ] Mỗi ca có `Actual`, build/OS/source app/provider, sanitized evidence và PASS/FAIL/NOT RUN.
- [ ] Không coi unit PASS đồng nghĩa device OS dispatch/backend production authorization PASS.

### 20.9. Mười hai câu hỏi chặn phát hành

1. Có điểm vào nào mở report **mà không qua backend object ACL** không?
2. Một external URL sai host/encoded path có thể chạy lệnh nội bộ không?
3. Account B có thể thấy một frame dữ liệu R-101 của A không?
4. Hai notification dùng chung PendingIntent identity có thể mở nhầm target không?
5. URI được share không có quyền đọc còn được dùng để import bằng cách đoán file path không?
6. File khai báo JPEG nhưng stream độc hại có bị chặn theo resource budget không?
7. Process death làm mất temporary URI/extension URL thì ứng dụng có fallback an toàn không?
8. OAuth callback `state` sai hoặc replay có tạo session mới không?
9. iPad hai scenes có thể bị điều hướng đồng thời khi chỉ một scene nhận link không?
10. Có đường nào đánh dấu attachment thành công trước server ACK không?
11. User đang sửa form có bị mất draft vì link/notification ngoài bất ngờ không?
12. Report test có bằng chứng **OS dispatch, backend ACL và privacy review** riêng chưa?

Nếu câu trả lời quan trọng còn thiếu, ghi **known limitation** và hướng phục hồi rõ thay vì tuyên bố “mọi điểm vào ngoài luồng đều an toàn” từ một demo.

## 21. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 21.1. Android — Intents, App Links, sharing và lifecycle

- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters): explicit/implicit Intents, component dispatch và intent-filter behavior.
- [Android Developers — Android App Links](https://developer.android.com/training/app-links): khai báo/verify HTTPS domains và cách test routing.
- [Android Developers — Receive simple data from other apps](https://developer.android.com/training/sharing/receive): `ACTION_SEND`, `ACTION_SEND_MULTIPLE`, share targets.
- [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider): `ACTION_OPEN_DOCUMENT`, document providers và URI permission.
- [Android Developers — Access documents and other files from shared storage](https://developer.android.com/training/data-storage/shared/documents-files): system picker, document URI và persistable permission.
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result): `ActivityResultContracts`, callbacks và lifecycle registration.
- [Android Developers — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver): làm việc với `content://` streams và provider metadata.
- [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent): mutability, token identity, update/cancel và lifecycle.
- [Android Developers — Notification navigation](https://developer.android.com/develop/ui/views/notifications/navigation): mở Activity/back stack từ notification.
- [Android Developers — Android 12 behavior changes](https://developer.android.com/about/versions/12/behavior-changes-12): hạn chế notification trampolines và các thay đổi OS liên quan.
- [Android Developers — App Shortcuts](https://developer.android.com/develop/ui/views/launch/shortcuts): shortcut routing và launcher integration.
- [Android Developers — App Widgets](https://developer.android.com/develop/ui/views/appwidgets/overview): tương tác với widget và các giới hạn UI.
- [Android Developers — Compose Navigation](https://developer.android.com/develop/ui/compose/navigation): điều hướng, route arguments, back stack.
- [Android Developers — Test apps](https://developer.android.com/training/testing): unit, instrumentation và device tests.

### 21.2. Apple — Universal Links, scenes, Share Extension và file APIs

- [Apple Developer — Supporting Universal Links in Your App](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app): Associated Domains, AASA và link-to-app.
- [Apple Developer — NSUserActivity](https://developer.apple.com/documentation/foundation/nsuseractivity): user activities, website browsing activities và handoff.
- [Apple Developer — SwiftUI Scene](https://developer.apple.com/documentation/swiftui/scene): scene lifecycle/multi-window behavior.
- [Apple Developer — SwiftUI NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack): navigation state và path.
- [Apple Developer — App Extensions](https://developer.apple.com/app-extensions/): tổng quan extension targets và host app.
- [Apple Developer — NSExtensionContext](https://developer.apple.com/documentation/foundation/nsextensioncontext): extension request/response context.
- [Apple Developer — NSItemProvider](https://developer.apple.com/documentation/foundation/nsitemprovider): data/file representations và item provider APIs.
- [Apple Developer — App Groups](https://developer.apple.com/documentation/xcode/configuring-app-groups): chia sẻ container giữa các targets được entitlement cho phép.
- [Apple Developer — UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller): lựa chọn và mở tài liệu.
- [Apple Developer — UniformTypeIdentifiers](https://developer.apple.com/documentation/uniformtypeidentifiers): loại dữ liệu UTType.
- [Apple Developer — FileProvider](https://developer.apple.com/documentation/fileprovider): document providers/file coordination context.
- [Apple Developer — UNUserNotificationCenterDelegate](https://developer.apple.com/documentation/usernotifications/unusernotificationcenterdelegate): willPresent và didReceive response.
- [Apple Developer — WidgetKit](https://developer.apple.com/documentation/widgetkit): widgets, timelines và interaction.
- [Apple Developer — App Intents](https://developer.apple.com/documentation/appintents): App Intents, shortcuts, Siri và system integration.
- [Apple Developer — ASWebAuthenticationSession](https://developer.apple.com/documentation/authenticationservices/aswebauthenticationsession): browser-based authentication callback/cancellation.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): OS-managed background processing và expiration.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking và background transfer APIs.

### 21.3. OAuth, security, privacy và giao thức web

- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): nguyên tắc OAuth native-app authorization, browser và redirect URIs.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE verifier/challenge và mục đích bảo vệ authorization code.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization code, redirect URI, state và role của các thành phần.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID token validation, nonce và identity layer khi ứng dụng dùng OIDC.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST, 401/403/404/410, caching và conditional requests.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile application security verification requirements.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): security testing for mobile apps, deep links và platform interactions.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): object-level authorization, excessive data exposure và resource consumption risks.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default và server-side authorization policy.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): hạn chế sensitive values trong logs/telemetry.

**Các liên kết dùng để đối chiếu hướng dẫn chính thức và chuẩn kỹ thuật**, không phải lời xác nhận mọi API/signature/behavior vừa được thử nghiệm trên môi trường hiện tại. Android target SDK, Jetpack Compose/Activity libraries, Apple scene/extension APIs, iOS deployment targets, OAuth provider profiles và Play/App Store policies có thể thay đổi. Trước triển khai thật, xác minh **versions, app signing, entitlements, provider contracts và test devices**. Những đoạn code trong bài là ví dụ học tập, **chưa build/run và chưa qua vòng QA học thuật STEP 6**.

### 21.4. Mười câu hỏi củng cố

1. **Vì sao một App Link đã verify vẫn phải kiểm tra ACL?**  
   OS verification xác định app sở hữu domain; không cấp quyền đọc đối tượng cho actor hiện tại.

2. **Tại sao Android `content://` không được chuyển thẳng thành `File(uri.path)`?**  
   Nó là ContentProvider URI với permission/stream contract, không nhất thiết là filesystem path.

3. **`ACTION_OPEN_DOCUMENT` khác `ACTION_SEND` về quyền persist thế nào?**  
   SAF OpenDocument có thể cấp persistable permission nếu contract hỗ trợ; share grant thông thường không hứa quyền đó.

4. **Tại sao Share Extension không đọc được ViewModel của app chính?**  
   Extension có process/sandbox/lifecycle riêng; handoff cần storage/kênh được OS cấp phép.

5. **Khi iOS nhận Universal Link lúc có hai scenes, nên điều hướng thế nào?**  
   Xác định scene owner, chờ host sẵn sàng, guard auth/ACL; không sửa global NavigationPath của mọi scene.

6. **`willPresent` của UNUserNotificationCenter có nghĩa user đã tap không?**  
   Không, đó là callback presentation trong foreground; user interaction là `didReceive response`.

7. **Vì sao OAuth callback có code mà `state` sai phải bị từ chối?**  
   Không chứng minh callback thuộc pending transaction của ứng dụng; không được thiết lập session/route từ input đó.

8. **Một file đã copy 2 MiB vào staging có thể được coi upload thành công chưa?**  
   Chưa; phải validate file, chọn account/report, backend authorize WRITE và nhận receipt theo contract.

9. **A logout, B login rồi response A về: có thể render R-101 từ response 200 cũ không?**  
   Không; session generation/account scope đã khác, phải bỏ callback để ngăn lộ dữ liệu.

10. **Khi parser unit test PASS, có thể báo cả App Link/Universal Link OS dispatch PASS không?**  
    Không; phải thử OS association/callback trên môi trường tương ứng và báo tầng test chính xác.

### 21.5. Decision tree nhanh

~~~text
External event received?
  NO -> check OS association/permission/lifecycle, not backend ACL.
  YES
    |
    Payload/URI valid?
      NO -> safe reject, no business side effect.
      YES
        |
        Requires file?
          YES -> check OS grant + bytes/type/size + staging.
          NO -> typed route.
        |
        Requires authentication/target permission?
          YES -> session/account and backend ACL/operation version.
          NO -> limited safe domain processing.
        |
        App/scene/navigation ready and same user intent?
          NO -> bounded pending state or safe cancel.
          YES -> perform allowed action.
        |
        Business commit/remote ACK verified?
          NO -> waiting/retry/reconciliation, not DONE.
          YES -> render/report success and consume event.
~~~

Từng quyết định có test riêng. Nếu event không được OS giao, sửa manifest/association không cần nới lỏng ACL. Nếu OS giao đúng nhưng backend 403, **đó có thể là bảo vệ quyền đúng**, không phải lỗi deep-link cần bypass.

### 21.6. Kết luận

**Điểm vào ngoài luồng điều hướng thông thường là ranh giới tích hợp giữa ứng dụng, hệ điều hành, ứng dụng khác và backend**, không chỉ là một cách mở màn hình. Android App Links, Intents, Share Targets, SAF, notification PendingIntents, widgets và Activity Results; cũng như iOS Universal Links, scenes, Share Extension, document picker, WidgetKit, App Intents và các browser callbacks đều có **hợp đồng giao sự kiện, quyền, vòng đời và dữ liệu riêng**.

Một luồng đáng tin đi qua **OS callback → validation → typed pending intent → lifecycle/session/account checks → backend authorization hoặc file validation → action hợp lệ → kết quả được xác nhận**. Nó không mở nội dung nhạy cảm chỉ vì một đường link có ID, không coi tệp được chia sẻ là đáng tin, không chấp nhận OAuth callback không có state/PKCE transaction, không dùng dữ liệu A trong phiên B, và không báo upload thành công khi chưa có server ACK.

Kiểm thử phải chủ động tìm những đường đi **không bắt đầu từ màn hình chính**: cold start, process death, account switch, multi-scene, URI grant bị thu hồi, URL giả, callback trùng, tệp quá lớn, OAuth replay và quyền backend đã đổi. **Từ chối an toàn, giữ dữ liệu người dùng và không tạo side effect ngoài ý muốn** là những kết quả đúng không kém việc mở thành công một màn hình. Bằng cách phân biệt bằng chứng từ parser unit, OS integration, device, backend ACL và privacy review, đội phát triển có thể phát hành tính năng tích hợp Android/iOS **dễ kiểm chứng, không vượt quyền và phục hồi có kiểm soát**.
