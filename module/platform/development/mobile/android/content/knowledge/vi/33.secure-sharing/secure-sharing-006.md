# Xác minh dữ liệu intent trước khi dùng để mở hoặc sửa ghi chú trên Android

## Mục tiêu học tập

Một ứng dụng **Android bằng Kotlin và Jetpack Compose** cho phép tạo, chỉnh sửa, lưu ghi chú trong **Room**, đồng bộ khi mất mạng bằng **WorkManager** và mở ghi chú từ thông báo, liên kết web hoặc nội dung được ứng dụng khác chia sẻ. Tính năng này tiện lợi nhưng tạo ra một **ranh giới tin cậy**: ứng dụng bên ngoài có thể chủ động gửi **Intent** với dữ liệu sai định dạng, ID của người khác, URI trỏ vào nội dung không được phép, hoặc một yêu cầu sửa/xóa mà người dùng chưa hề xác nhận.

Bài học thuộc chương **Chia sẻ an toàn**, với đề bài trực tiếp **“Xác minh dữ liệu intent trước khi dùng để mở hoặc sửa ghi chú”**. Mục tiêu không chỉ là tránh crash khi data null, mà là **không biến đầu vào của một ứng dụng khác thành quyền truy cập hoặc thao tác ghi dữ liệu**.

Sau bài, bạn có thể:

1. Phân biệt **Intent từ ngoài**, **deep link**, **Android App Link**, **Intent explicit nội bộ**, **ACTION_SEND** và **URI permission grant**.
2. Xác định vì sao **action, data, extras, MIME type, flags và nested Intent** là đầu vào không đáng tin ở một component exported.
3. Thiết kế **URL contract** tối thiểu và parser Kotlin kiểm **scheme, host, port, path segments, ID, query/fragment** trước khi điều hướng.
4. Hiểu rằng **App Links verification** xác minh mối liên hệ tên miền–ứng dụng, **không** xác nhận người gửi là chủ ghi chú và **không** thay thế backend authorization.
5. Giới hạn quyền mở ghi chú bằng **session + account/workspace scope + repository + kiểm tra server**.
6. Đảm bảo một Intent không tự ý **sửa, xóa, đánh dấu đã đọc, đồng bộ hoặc ghi đè** bản nháp.
7. Nhận nội dung **ACTION_SEND** và **content URI** bằng kiểm tra MIME, quyền đọc, dung lượng và thao tác người dùng xác nhận.
8. Phòng lỗi **intent redirection**, **exported components**, **PendingIntent** và **untrusted extras**.
9. Xử lý **onCreate/onNewIntent**, đăng nhập, đổi tài khoản, xoay màn hình, process death và điều hướng trùng lặp.
10. Tạo các test URL/Intent sai, sửa trái quyền, offline/Room, upload muộn và kiểm thử end-to-end bằng emulator/ADB.

> **Ví dụ xuyên suốt:** ứng dụng ghi chú có tên giả **Notes**, App Link **https://notes.example.com/notes/note-42**, các tài khoản user-A và user-B cùng workspace khác nhau. Tên miền, API, dữ liệu và các class repository là minh họa; hãy thay bằng giá trị do sản phẩm sở hữu. Mẫu Kotlin/XML tập trung vào ranh giới kiểm tra; cần bổ sung imports, dependencies, DI, app navigation và kiểm thử khi tích hợp dự án thật.

## 1. Vấn đề: Intent là thông điệp, không phải bằng chứng về quyền

Người dùng nhấn vào liên kết nhận từ ứng dụng nhắn tin:

~~~text
https://notes.example.com/notes/note-42
~~~

Android chuyển một **ACTION_VIEW Intent** vào một Activity đã khai báo phù hợp. Một cách xử lý quá tin tưởng:

~~~kotlin
// Anti-pattern: chỉ có ID là mở dữ liệu.
val noteId = intent.data
    ?.lastPathSegment
    .orEmpty()

val note = dao.findById(noteId)
showNote(note)
~~~

Lỗi của đoạn trên:

- **lastPathSegment** không xác nhận URL có đúng scheme/host/route hay không.
- Không loại bỏ ký tự lạ, đường dẫn lồng nhau, query parameter và định dạng ID sai.
- **findById** không có điều kiện **accountId/workspaceId**, có thể đọc cache người khác.
- Không kiểm tra user hiện tại có quyền xem note hay không.
- Nếu đường dẫn giả định “edit=true” rồi UI tự sửa, thao tác ghi còn nguy hiểm hơn việc chỉ đọc.
- Một link hợp lệ về cú pháp có thể chỉ đến note đã xóa, bị revoke quyền hoặc chưa có trong local Room.

**Nguyên tắc:** Intent chỉ là **yêu cầu mở một tài nguyên dự kiến**, chưa phải **phê duyệt** và cũng chưa phải **quyền được cấp**.

~~~mermaid
flowchart TD
    SENDER["App khác / Browser / Notification"] --> INTENT["Intent: action, data, extras, flags"]
    INTENT --> PARSER["Kiểm action + URI contract + ID"]
    PARSER -->|Không hợp lệ| REJECT["Từ chối an toàn, không truy vấn/ghi"]
    PARSER -->|Hợp lệ| SESSION["Xác định session hiện tại"]
    SESSION -->|Chưa login| LOGIN["Đăng nhập rồi xét lại yêu cầu"]
    SESSION -->|Có login| AUTH["Repository + account/workspace + backend authz"]
    AUTH -->|Không có quyền| DENY["Không mở, không tiết lộ nội dung"]
    AUTH -->|Có quyền đọc| VIEW["Điều hướng tới màn hình xem"]
    VIEW --> EDIT["Yêu cầu sửa riêng + quyền WRITE + user action"]
~~~

## 2. Những điểm nhập dữ liệu vào ứng dụng

| Nguồn | Android API/thành phần | Dữ liệu bên ngoài có thể điều khiển |
|---|---|---|
| Người dùng nhấn link | **ACTION_VIEW / Intent.data** | Scheme, host, path, ID, query, fragment |
| Ứng dụng khác chia sẻ văn bản | **ACTION_SEND / EXTRA_TEXT** | Văn bản, link, MIME khai báo |
| Ứng dụng khác chia sẻ file | **ACTION_SEND / EXTRA_STREAM**, ClipData | Content URI, MIME, grant flags |
| Chia sẻ nhiều file | **ACTION_SEND_MULTIPLE** | Danh sách URI, số lượng tệp, loại dữ liệu |
| Notification action | **PendingIntent** | Extras, data, flags theo cấu hình sender |
| Deep link vào Navigation | **NavController / NavDeepLinkRequest** | Route arguments từ URI |
| External Activity/Service | **android:exported=true** | Mọi trường Intent và một số dữ liệu Parcelable |
| Exported ContentProvider | **content:// URI** | Authority/path/query/selection, grant |
| Công việc nền | **WorkManager inputData** | Giá trị do app ghi nhưng có thể xuất phát từ Intent bên ngoài |

**Không phải Intent nào cũng được gửi bởi kẻ tấn công**. Tuy nhiên với một exported Activity, phải **thiết kế như thể một app khác có thể gửi trực tiếp một Intent bất kỳ** mà không đi qua nút UI thông thường.

### Explicit Intent có luôn đáng tin không?

**Explicit Intent** chỉ định một component, không bảo đảm nó được tạo bởi code tin cậy nếu component đích exported. Một app khác có thể gửi Intent explicit đến một component exported mà nó biết tên.

Một Activity **android:exported=false** không thể bị app thông thường khác khởi chạy trực tiếp như exported Activity; dù vậy dữ liệu đã đi vào ứng dụng từ deep link, file share hoặc callback vẫn nên tiếp tục được chuẩn hóa và kiểm quyền trước hành động nghiệp vụ.

### Intent fields không phải cùng loại dữ liệu

- **action** cho biết loại yêu cầu, không bảo đảm người gửi có quyền.
- **data** là URI; không nhất thiết thuộc website/tài nguyên được app hỗ trợ.
- **extras** là dữ liệu tùy biến, có thể chứa kiểu sai hoặc payload lớn.
- **type** là MIME người gửi khai báo, không chứng minh bytes thực.
- **flags** có thể chứa quyền grant URI hoặc điều khiển điều hướng; không nên chuyển tiếp nguyên si sang Intent mới.
- **ClipData** có thể chứa nhiều URI, không mặc nhiên có cùng độ tin cậy với một tệp do user chọn trong app.

## 3. Trust boundary và các bất biến bảo mật

Thay vì chỉ hỏi “parse có thành công không?”, định nghĩa những **bất biến** không được vi phạm.

| Bất biến | Hành vi bắt buộc |
|---|---|
| **Đầu vào đúng contract** | Chỉ nhận action/scheme/host/path/ID được hỗ trợ |
| **Không tự nâng quyền** | Intent không tự cấp quyền đọc/sửa/xóa note |
| **Không vượt account** | Repository/DAO lọc scope; backend quyết định quyền cuối |
| **Không ghi khi chỉ yêu cầu VIEW** | Link xem không được tự cập nhật body/deleted/flags |
| **Không nhập dữ liệu im lặng** | Văn bản/tệp share vào editor ở dạng bản nháp cần xác nhận |
| **Không mở URI ngoài ý định** | File/Content URI phải được kiểm grant, MIME, size, nguồn |
| **Không redirect nested Intent** | Không tự startActivity/Service bằng Intent do sender nhét trong extras |
| **Không rò dữ liệu qua lỗi** | Thông điệp 403/404 phù hợp, không đọc/log nội dung note |
| **Không commit muộn sang sai user** | Session đổi thì response cũ không được ghi vào B |
| **Không xử lý một event nhiều lần ngoài ý định** | Có cơ chế ownership/idempotency cho dispatch/navigation |

### Input validation không phải authorization

Giả sử noteId **note-42** hoàn toàn hợp lệ:

~~~text
https://notes.example.com/notes/note-42
~~~

Một người dùng không có quyền vẫn có thể biết hoặc đoán noteId này. **Regex ID đúng không làm họ thành chủ note**. Backend cần kiểm principal thuộc account/workspace có quyền đọc; Room chỉ phát dữ liệu thuộc session hiện hành.

Ngược lại, account user-A có quyền READ note-42 vẫn **chưa chắc có quyền WRITE/DELETE**. Đọc, sửa, xóa và chia sẻ là các quyền nghiệp vụ khác nhau.

## 4. Thiết kế contract cho URL dùng để mở ghi chú

Định nghĩa URL chấp nhận ở biên:

~~~text
Scheme: https
Host: notes.example.com
Port: chỉ mặc định, không có port khai báo
Path: /notes/{noteId}
noteId: 1–64 ký tự ASCII [A-Za-z0-9_-]
Query: không chấp nhận trong phiên bản contract này
Fragment: không chấp nhận
Action: android.intent.action.VIEW
~~~

Ví dụ:

| URL | Đánh giá tại parser | Lý do |
|---|---|---|
| https://notes.example.com/notes/note-42 | **Cho qua parsing** | Đúng contract; còn cần auth |
| http://notes.example.com/notes/note-42 | Từ chối | Không phải HTTPS |
| https://evil.example/notes/note-42 | Từ chối | Sai host |
| https://notes.example.com/notes/ | Từ chối | Thiếu ID |
| https://notes.example.com/notes/note-42/extra | Từ chối | Dư path |
| https://notes.example.com/notes/note%2F42 | Từ chối | ID sau decode chứa slash |
| https://notes.example.com:8443/notes/note-42 | Từ chối | Port tùy ý |
| https://user@notes.example.com/notes/note-42 | Từ chối | User-info bất thường |
| https://notes.example.com/notes/note-42?edit=true | Từ chối | Query không được hỗ trợ |
| https://notes.example.com/notes/note-42#secret | Từ chối | Fragment ngoài contract |

**Quy tắc này là lựa chọn của ứng dụng minh họa**, không phải chuẩn bắt buộc cho mọi App Link. Nếu sản phẩm cần **utm_source** hoặc deep link có workspace slug, hãy **mở rộng contract bằng allowlist** có test. Không thêm “accept all query parameters rồi bỏ qua những thứ nguy hiểm” một cách mơ hồ.

**Không đặt access token hoặc bí mật vào query của một deep link chia sẻ rộng**, vì URL có thể nằm trong lịch sử trình duyệt, chat, analytics và log.

## 5. Manifest Android App Links: lớp định tuyến, không phải auth

Khai báo một Activity có khả năng nhận **App Links** trên domain do sản phẩm quản lý:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="notes.example.com"
            android:pathPrefix="/notes/" />
    </intent-filter>
</activity>
~~~

**Activity exported=true** ở đây là cần thiết để hệ thống/các app khác có thể mở link. Đặt filter **hẹp** với domain/path thuộc sản phẩm; tuy nhiên manifest không thay **parser runtime** vì pathPrefix có thể khớp nhiều chuỗi hơn một ID hợp lệ.

Để liên kết được xác minh, website cần công bố **Digital Asset Links** tại:

~~~text
https://notes.example.com/.well-known/assetlinks.json
~~~

File website phải mô tả liên kết với package name và certificate SHA-256 fingerprint của bản app tương ứng. **Việc tạo/chỉnh assetlinks.json trên server không nằm trong phạm vi chỉnh sửa tệp của bài học này**.

### Verified App Link bảo đảm gì?

Android App Links xác minh mối liên hệ giữa **domain của website** và **ứng dụng ký bởi chứng chỉ tương ứng**, giúp điều hướng URL web tới app phù hợp. **Nó không chứng minh người gửi link là chủ note**, không bảo đảm token vẫn còn hiệu lực và không tự cấp quyền WRITE/DELETE.

**Khác biệt phiên bản:** Android 15+ hỗ trợ **Dynamic App Links** trong những điều kiện nền tảng/thiết bị tương ứng. Một số quy tắc path nâng cao không hoạt động giống nhau trên Android 14 trở xuống. Dù dùng Dynamic App Links, **vẫn phải validate URI trong ứng dụng** với contract rõ ràng.

### Vì sao không chỉ kiểm host bằng contains?

Không viết:

~~~kotlin
// Anti-pattern, không an toàn.
if (url.contains("notes.example.com")) {
    openNote(url.substringAfterLast("/"))
}
~~~

Chuỗi sau cũng chứa phần chữ cần tìm:

~~~text
https://notes.example.com.evil.example/notes/note-42
https://evil.example/?next=https://notes.example.com/notes/note-42
~~~

Phải **parse URI bằng API** rồi so sánh **scheme/host** chính xác, không dùng substring hoặc endsWith thiếu ranh giới domain.

## 6. Parser Kotlin: chỉ xuất dữ liệu đã kiểm tra

Một model **đầu ra đã được xác minh cú pháp**:

~~~kotlin
data class OpenNoteRequest(
    val noteId: String
)

object ExternalNoteIntentParser {
    private const val ALLOWED_SCHEME = "https"
    private const val ALLOWED_HOST = "notes.example.com"

    private val noteIdPattern =
        Regex("[A-Za-z0-9_-]{1,64}")

    fun parse(intent: Intent?): OpenNoteRequest? {
        if (intent?.action != Intent.ACTION_VIEW) {
            return null
        }

        val uri = intent.data ?: return null

        if (!uri.isHierarchical) return null

        if (
            !uri.scheme.equals(
                ALLOWED_SCHEME,
                ignoreCase = true
            )
        ) return null

        if (
            !uri.host.equals(
                ALLOWED_HOST,
                ignoreCase = true
            )
        ) return null

        // Kiểm nguyên authority để loại cả
        // cổng không hợp lệ và cách viết lạ.
        if (
            !uri.encodedAuthority.equals(
                ALLOWED_HOST,
                ignoreCase = true
            )
        ) return null

        // Không nhận cổng custom, userinfo,
        // query hoặc fragment ở contract này.
        if (uri.port != -1) return null
        if (uri.userInfo != null) return null
        if (uri.encodedQuery != null) return null
        if (uri.encodedFragment != null) return null

        val segments = uri.pathSegments
        if (segments.size != 2) return null
        if (segments[0] != "notes") return null

        val id = segments[1]
        if (!noteIdPattern.matches(id)) {
            return null
        }

        // Canonical path: không nhận trailing slash,
        // encoding khác contract hoặc route thừa.
        val canonicalPath = "/notes/" + Uri.encode(id)
        if (uri.encodedPath != canonicalPath) {
            return null
        }

        return OpenNoteRequest(noteId = id)
    }
}
~~~

**Import chủ yếu:** **android.content.Intent**, **android.net.Uri** (qua intent.data), Kotlin Regex. Android Uri **pathSegments** trả các đoạn path đã decode; ví dụ encoded slash trở thành dấu **/** bên trong một segment và bị regex loại bỏ. Không **decode thêm lần hai** rồi dùng chuỗi đã thay đổi vào query/path.

**Parser không trả về NoteEntity, quyền WRITE hay trạng thái được phép sửa.** Nó chỉ biến Intent thành **OpenNoteRequest(noteId)** có cấu trúc đúng. Bước kế tiếp phải truy vấn repository theo session và kiểm quyền.

### Vì sao không chấp nhận mọi URL parse được?

Parser của Android xử lý nhiều cú pháp URI hợp lệ tổng quát: user-info, port, percent encoding, dấu chấm, query, fragment. Chúng có thể hợp lệ theo chuẩn URI nhưng **không thuộc URL contract của ứng dụng ghi chú**. Hạn chế contract làm giảm bề mặt xử lý không cần thiết và giúp test xác định rõ hành vi.

### Từ chối an toàn thay vì crash

Parser trả null khi không hợp lệ. UI có thể hiển thị **“Liên kết không hợp lệ hoặc không được hỗ trợ”** và vẫn cho người dùng mở app bình thường. Không gọi **requireNotNull** trực tiếp trên URI từ Intent rồi để app crash. Không log toàn bộ URI vì link có thể chứa dữ liệu riêng tư.

## 7. Đừng coi noteId là một đường dẫn file hoặc một lệnh SQL

Nếu noteId được truyền vào repository, dùng **Room bind arguments**:

~~~kotlin
@Dao
interface ScopedNoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND workspaceId = :workspaceId
          AND noteId = :noteId
          AND deleted = 0
        LIMIT 1
        """
    )
    suspend fun findVisible(
        accountId: String,
        workspaceId: String,
        noteId: String
    ): NoteEntity?
}
~~~

**Không nối noteId vào câu SQL**:

~~~kotlin
// Anti-pattern: nội suy input vào SQL động.
val sql =
    "SELECT * FROM notes WHERE noteId = '" +
        externalNoteId + "'"
~~~

Room Query với bind arguments xử lý đúng giá trị và tránh nguy cơ SQL injection từ chuỗi lạ. Nhưng **SQL parameterization không thay thế authorization**: dù query không bị injection, note-42 cũng không được mở cho người dùng không có quyền.

### ID không dùng để tạo file path trực tiếp

Không dùng input:

~~~kotlin
// Anti-pattern.
val file = File(context.filesDir, noteId)
~~~

Nếu noteId có nội dung lạ, path có thể không đúng mong đợi. Ngay cả khi đã kiểm regex, **tên file và storage scope** vẫn nên được repository ánh xạ bằng opaque ID và namespace account/workspace, không để Intent tự chọn file tùy ý.

## 8. Hai bước kiểm tra: cú pháp trước, quyền sau

~~~text
Intent ACTION_VIEW
  |
  v
Parser:
  scheme/host/path/noteId đúng?
  |
  v
Session:
  Có người dùng đăng nhập không?
  |
  v
Repository:
  noteId thuộc workspace/account hợp lệ?
  |
  v
Backend:
  token hiện hành có quyền READ note này?
  |
  v
Mở màn hình detail READ-only
~~~

**Authorization tại server** là ranh giới tin cậy cuối của dữ liệu remote. **Room** là local source of truth và giúp UI hoạt động offline, nhưng cache của Room thường nằm trong sandbox của **cùng một ứng dụng** nên không tự phân quyền giữa user-A và user-B.

### Không để Intent tự khai báo accountId đáng tin

Một URL có thể chứa **accountId=user-B** hoặc extras có **isAdmin=true**; không lấy những giá trị ấy làm bằng chứng. Nếu cần workspace trong route, chỉ coi đó là **đối tượng được yêu cầu**; repository và backend xác minh session có quyền vào workspace ấy.

### Quyền READ khác quyền WRITE

Tài khoản có quyền đọc note-42 không mặc nhiên được sửa. Một Intent **ACTION_VIEW** hợp lệ không phải lệnh **“mở editor và lưu thay đổi”**. Phần edit/authorization sẽ được thiết kế riêng ở các mục sau.

## 9. Repository chỉ mở ghi chú khi session và quyền hợp lệ

Parser ở mục 6 chỉ trả ID có cấu trúc đúng. Repository mới quyết định **có thể đọc dữ liệu note ấy hay không**. Trong app đa tài khoản, phải lấy scope từ **session của ứng dụng**, không từ extras do app khác gửi.

Ví dụ model và contract:

~~~kotlin
data class SessionScope(
    val accountId: String,
    val workspaceId: String,
    val generation: Long
)

interface SessionReader {
    suspend fun currentScope(): SessionScope?
}

interface NoteAccessGateway {
    // Trả true chỉ nếu server xác thực principal
    // hiện hành có quyền READ note trong workspace.
    suspend fun canRead(
        scope: SessionScope,
        noteId: String
    ): Boolean
}

sealed interface OpenNoteResult {
    data class Ready(
        val note: NoteEntity
    ) : OpenNoteResult

    data object SignInRequired : OpenNoteResult
    data object NotAvailable : OpenNoteResult
    data object SessionChanged : OpenNoteResult
}
~~~

Repository:

~~~kotlin
class AuthorizedNoteOpener(
    private val session: SessionReader,
    private val access: NoteAccessGateway,
    private val notes: ScopedNoteDao
) {
    suspend fun open(
        request: OpenNoteRequest
    ): OpenNoteResult {
        val scope = session.currentScope()
            ?: return OpenNoteResult.SignInRequired

        val allowed = access.canRead(
            scope = scope,
            noteId = request.noteId
        )

        if (!allowed) {
            return OpenNoteResult.NotAvailable
        }

        val note = notes.findVisible(
            accountId = scope.accountId,
            workspaceId = scope.workspaceId,
            noteId = request.noteId
        ) ?: return OpenNoteResult.NotAvailable

        // Chặn việc trả dữ liệu của một session cũ
        // nếu user đổi account lúc đang await.
        val latest = session.currentScope()
        if (latest != scope) {
            return OpenNoteResult.SessionChanged
        }

        return OpenNoteResult.Ready(note)
    }
}
~~~

**Đây là skeleton nghiệp vụ**, cần định nghĩa NoteEntity, SessionReader, NoteAccessGateway và DAO theo dự án. **canRead** ở ví dụ giả định mạng sẵn có và server đã xác minh quyền; trong app thực tế nó còn có thể trả lỗi mạng/401 thay vì Boolean. Không nên diễn giải IOException thành “không có note”; cho UI trạng thái tạm thời không truy cập được.

**Cân nhắc TOCTOU:** sau khi mở, quyền có thể bị thu hồi. Không coi **Ready** là token cấp quyền vĩnh viễn; trước **sửa/xóa/export/chia sẻ** cần kiểm tra quyền tại thời điểm thao tác và backend phải kiểm tra lại trên mỗi request.

### Nếu người dùng mở App Link khi chưa đăng nhập

Lưu một **yêu cầu điều hướng nhỏ đã parse** (ví dụ noteId hợp lệ), chuyển tới đăng nhập, rồi sau khi login:

1. Đọc session **mới**.
2. Kiểm tra quyền **READ** cho noteId lần nữa.
3. Chỉ mở note nếu repo/backend cho phép.
4. Nếu user đăng nhập sai tài khoản, hiện “Không có quyền hoặc ghi chú không còn tồn tại”, không hiển thị dữ liệu từ cache của tài khoản khác.

Không lưu raw access token, Intent nguyên bản hay toàn bộ extras trong SavedStateHandle. **Một yêu cầu mở bị hoãn không phải authorization** và cần hết hạn/được thay thế khi người dùng thay đổi ý định.

### Nếu đang offline

Nếu ứng dụng hỗ trợ đọc note offline từ Room, phải có **chính sách cho cache quyền được xác nhận gần nhất**, gắn với account/session và hiệu lực phù hợp. Không tự coi “Room có hàng chứa noteId” là quyền đọc không thời hạn. Với tài liệu nhạy cảm hoặc quyền có thể bị thu hồi, nên **fail closed** khi không thể xác minh quyền hiện hành, hoặc chỉ cho đọc những cache offline đã được cấp quyền theo contract rõ.

Khi có mạng trở lại, repository đồng bộ/kiểm quyền và ẩn dữ liệu đã bị revoke. Quyết định offline phải được định nghĩa theo yêu cầu nghiệp vụ và rủi ro, không giải quyết bằng một Boolean isLoggedIn đơn giản.

## 10. Kết nối Activity lifecycle với ViewModel và Navigation

Một App Link có thể vào Activity qua:

- **onCreate** khi ứng dụng chưa có Activity tương ứng.
- **onNewIntent** khi Activity hiện hữu nhận một Intent mới theo launch mode/flags.
- Trường hợp Activity được phục hồi sau xoay màn hình/process death.

Không gọi xử lý link chỉ trong **onCreate** rồi bỏ qua onNewIntent. Cũng không tự điều hướng hai lần chỉ vì Activity re-created với Intent cũ.

### Mẫu chuyển Intent thành sự kiện có kiểu

~~~kotlin
class MainActivity : ComponentActivity() {

    private val incomingLinks:
        IncomingLinksViewModel by viewModels()

    override fun onCreate(
        savedInstanceState: Bundle?
    ) {
        super.onCreate(savedInstanceState)

        // Mẫu này giữ navigation state khi recreate.
        // Với cold-start, dispatch Intent ban đầu.
        if (savedInstanceState == null) {
            dispatchIncomingIntent(intent)
        }

        setContent {
            NotesApp(
                incomingLinks = incomingLinks
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        dispatchIncomingIntent(intent)
    }

    private fun dispatchIncomingIntent(
        intent: Intent?
    ) {
        val parsed =
            ExternalNoteIntentParser.parse(intent)

        if (parsed != null) {
            incomingLinks.acceptOpenRequest(parsed)
        } else if (
            intent?.action == Intent.ACTION_VIEW
        ) {
            incomingLinks.rejectMalformedLink()
        }
    }
}
~~~

**IncomingLinksViewModel, NotesApp và các method của nó là API do ứng dụng tự định nghĩa**, cần cài như state/event holder có lifecycle. Các import gồm ComponentActivity, Bundle, Intent, viewModels, setContent.

**Đây là chính sách dispatch minh họa**: cold start xử lý một lần, recreate dùng navigation state đã lưu, onNewIntent nhận link mới. Dự án có **singleTop/singleTask, Navigation Compose deep links hoặc multiple back stacks** phải kiểm thử tình huống Android thật: nếu Navigation tự xử lý Intent ngoài và Activity cũng tự navigate, có thể dẫn đến hai lần mở. Chọn **một entry point điều hướng có trách nhiệm rõ**.

### Không đưa Intent thô sâu vào UI tree

Không truyền cả **Activity.intent** xuống mọi composable rồi để từng màn hình tự đọc extras. Biến Intent thành **OpenNoteRequest** tại entry boundary, sau đó repository xác thực và ViewModel phát state thích hợp.

### Điều hướng sau khi repo chấp thuận

~~~kotlin
sealed interface LinkHandlingState {
    data object Idle : LinkHandlingState
    data object Checking : LinkHandlingState

    data class AllowedToView(
        val noteId: String
    ) : LinkHandlingState

    data object SignInRequired : LinkHandlingState
    data object NotAvailable : LinkHandlingState
    data object InvalidLink : LinkHandlingState
}
~~~

ViewModel xử lý suspend và chỉ cho navigation khi **OpenNoteResult.Ready**. Nếu sử dụng Navigation Compose và route string, encode hoặc typed route cho tham số được chuẩn hóa; không xây route bằng cách nối **uri.toString()** nguyên gốc với các ký tự như slash/query/fragment.

**Tốt nhất màn hình detail vẫn tự lấy dữ liệu từ repository theo ID/session**, không truyền cả NoteEntity hoặc nội dung nhạy cảm qua deep-link route/back stack. Điều này giúp revalidate khi account đổi và tránh lưu nhiều payload trong navigation state.

## 11. Yêu cầu mở, vào editor và lưu là ba hành động khác nhau

Một lỗi nghiêm trọng là biến:

~~~text
ACTION_VIEW:
https://notes.example.com/notes/note-42?mode=edit
~~~

thành:

~~~text
Vào editor → gọi save tự động → ghi đè body
~~~

Ngay cả khi URL có tham số “edit”, **sender không có quyền yêu cầu app thực hiện mutation thay người dùng**. Trong contract của bài, toàn bộ query đã bị parser từ chối; nếu sản phẩm muốn hỗ trợ **editor deep link**, hãy định nghĩa một route riêng có kiểm tra:

1. URL hợp lệ và thuộc domain/route allowlist.
2. User đã đăng nhập.
3. User có quyền **READ** để xem note.
4. User có quyền **WRITE** để mở editor.
5. User chủ động nhập/sửa rồi nhấn **Lưu**.
6. Backend kiểm quyền WRITE và **revision/If-Match** khi nhận mutation.
7. Khi offline, Room lưu draft/outbox bền vững, không tự gửi theo thông số của link.

### Khi link chỉ để xem

Mở màn hình read-only là hành động hợp lý sau xác minh READ. Nếu cần edit, có nút **Sửa** trong UI, kiểm tra quyền WRITE mới mở editor. Nếu server xác minh user có thể đọc nhưng không được sửa, nút Sửa nên ẩn hoặc disabled kèm UX rõ; **backend vẫn phải từ chối PATCH/DELETE** vì ẩn nút UI không phải authorization.

### Khi link có “preset text”

Một sản phẩm có thể muốn nhận mẫu text từ link, nhưng không nên coi preset là nội dung ghi đè của note đang có. Hãy đưa nó vào vùng draft **người dùng nhìn thấy được**, giới hạn độ dài, rõ nguồn và đợi xác nhận. Với link từ nguồn ngoài, không tự thực thi lệnh Markdown/HTML/JS hoặc trigger các file/network actions đi kèm.

## 12. UPDATE/DELETE: dùng quyền WRITE và revision tại thời điểm ghi

Ngay cả khi Intent đã dẫn người dùng đến màn hình editor hợp lệ, **ghi dữ liệu lên server** vẫn phải kiểm quyền và tránh ghi đè một phiên bản khác vừa thay đổi.

Ví dụ hợp đồng API:

~~~http
PATCH /v1/notes/note-42
Authorization: Bearer <access-token>
If-Match: "note-42-r7"
Content-Type: application/json

{
  "title": "Kế hoạch Android",
  "body": "Nội dung do người dùng tự chỉnh"
}
~~~

Server:

- Xác định principal từ token, **không tin accountId** gửi trong Intent.
- Kiểm user còn quyền **WRITE** đối với note/workspace.
- Kiểm **If-Match/revision** theo atomic compare-and-set.
- Nếu quyền bị thu hồi, trả lỗi authz phù hợp, không commit.
- Nếu version cũ, trả conflict/precondition failure và cho client giải quyết bản nháp.
- Chỉ commit thao tác có chủ đích từ UI/repository, không phải link raw.

### Khi đang offline

Nếu user mở một note từ App Link rồi nhấn Lưu offline:

~~~text
User tự sửa và bấm Lưu
→ Room transaction lưu draft + outbox operation
→ UI báo Đã lưu trên thiết bị, chờ đồng bộ
→ WorkManager upload khi có mạng
→ Server kiểm lại quyền + revision
→ Room nhận ACK hoặc conflict
~~~

**Intent chỉ khởi tạo hành trình xem ghi chú**. Nó không biến outbox operation thành một lệnh có quyền vượt phiên đăng nhập hoặc bỏ qua server validation.

### Cấm “delete ngay khi nhận Intent”

~~~kotlin
// Anti-pattern nguy hiểm.
if (intent.getBooleanExtra("delete", false)) {
    notesDao.delete(intent.getStringExtra("noteId")!!)
}
~~~

Người gửi có thể kiểm soát extras, gây mất dữ liệu nếu Activity exported. Nếu app muốn hỗ trợ “mở hộp thoại xác nhận xóa” từ link, đó vẫn là **hiển thị UI yêu cầu user quyết định**, không phải xóa.

## 13. ACTION_SEND văn bản: coi như bản nháp chưa được tin cậy

App Notes có thể hỗ trợ menu **Chia sẻ → Notes** từ trình duyệt hoặc app khác. Khi nhận **ACTION_SEND**, sender kiểm soát **EXTRA_TEXT**, **type** và một số extras khác. Không lấy toàn bộ text rồi tự chèn vào note hiện hành.

### Manifest cho Activity nhận văn bản

~~~xml
<activity
    android:name=".sharing.TextShareActivity"
    android:exported="true">

    <intent-filter>
        <action android:name="android.intent.action.SEND" />
        <category android:name="android.intent.category.DEFAULT" />
        <data android:mimeType="text/plain" />
    </intent-filter>
</activity>
~~~

**TextShareActivity** phải là entry point có kiểm tra dữ liệu. Nếu app không hỗ trợ share vào, không khai báo filter exported này. Sau khi nhận, có thể mở một màn hình **ImportDraft** rõ nguồn và đợi người dùng chọn note đích.

### Parser text có giới hạn

~~~kotlin
data class SharedTextDraft(
    val text: String
)

fun parseSharedText(
    intent: Intent?
): SharedTextDraft? {
    if (intent?.action != Intent.ACTION_SEND) {
        return null
    }

    if (intent.type != "text/plain") {
        return null
    }

    val text = try {
        intent.getStringExtra(Intent.EXTRA_TEXT)
    } catch (error: RuntimeException) {
        // Invalid/broken extras: fail closed.
        return null
    } ?: return null

    if (text.isBlank()) return null
    if (text.length > 10_000) return null

    return SharedTextDraft(text = text)
}
~~~

**Độ dài 10.000 ký tự là quota ví dụ**. Nếu dùng Markdown rich text, HTML hoặc liên kết, cần xác định cách hiển thị/chuyển đổi an toàn; không coi HTML từ EXTRA_HTML_TEXT là nội dung đáng tin. Nếu chứa URL, user có thể chọn xem nhưng URL ấy **phải được parse lại** theo contract tương ứng, không tự mở.

**Từ chối invalid extras không nên làm Activity crash**. Chỉ bắt lỗi tại boundary; không dùng catch-all để nuốt lỗi lập trình ở mọi tầng.

### Khi người dùng chọn đích

~~~text
App khác chia sẻ text
→ TextShareActivity xác minh action/type/length
→ Hiện preview "Nội dung được chia sẻ từ ứng dụng khác"
→ User chọn Tạo note mới hoặc Chèn vào note của mình
→ Repository kiểm account/workspace + quyền WRITE
→ User xác nhận Lưu
→ Room draft/outbox transaction
~~~

Một share Intent **không tự cho phép gửi dữ liệu của sender vào server** nếu user chưa chọn nơi lưu hoặc không có quyền tại workspace.

## 14. ACTION_SEND tệp: URI và MIME là đầu vào không đáng tin

Khi app khác chia sẻ ảnh/PDF, nó có thể đưa **content URI** trong **EXTRA_STREAM** hoặc **ClipData**, kèm MIME type. Kiểm **ít nhất**:

1. **action** đúng ACTION_SEND hoặc loại share được hỗ trợ.
2. **type** thuộc MIME allowlist sản phẩm; không tin hoàn toàn vào MIME do sender khai báo.
3. **URI scheme** được cho phép, thường là content.
4. **Quyền đọc URI** thực sự còn khi mở ContentResolver; xử lý SecurityException.
5. **Dung lượng** có giới hạn cả theo metadata lẫn bytes thực.
6. **Số lượng URI** được giới hạn nếu hỗ trợ ACTION_SEND_MULTIPLE.
7. **Tên file** không được dùng để tạo đường dẫn không kiểm soát.
8. **Nội dung** được nhận vào vùng staging/private, không lập tức ghi đè attachment hiện có.
9. **Quyền account/note** được xác minh trước khi gắn vào dữ liệu thật.

### Lấy một URI với API theo phiên bản

~~~kotlin
fun readSharedStreamUri(
    intent: Intent
): Uri? {
    if (intent.action != Intent.ACTION_SEND) {
        return null
    }

    val uri = if (
        Build.VERSION.SDK_INT >= 33
    ) {
        intent.getParcelableExtra(
            Intent.EXTRA_STREAM,
            Uri::class.java
        )
    } else {
        @Suppress("DEPRECATION")
        intent.getParcelableExtra<Uri>(
            Intent.EXTRA_STREAM
        )
    }

    if (uri?.scheme != "content") return null
    return uri
}
~~~

**Đây là parser tối thiểu cho EXTRA_STREAM của ACTION_SEND**, chưa có catch nếu Parcelable bị hỏng, chưa xét ClipData/multiple share và chưa kiểm permission/MIME/size. Ở một boundary thật, nên bọc thao tác đọc extras thành xử lý lỗi có kiểm soát, chuẩn hóa mọi URI được nhận, không lấy cả file path tùy ý từ sender.

**Intent.FLAG_GRANT_READ_URI_PERMISSION là dấu hiệu cơ chế cấp URI grant**, nhưng không phải “phiếu bảo đảm” rằng provider luôn có thể mở; việc gọi **ContentResolver.openInputStream** vẫn có thể fail nếu quyền bị rút, provider từ chối hoặc file biến mất.

### Copy stream có hạn mức bytes và cleanup

Ví dụ hàm chạy ở I/O dispatcher, nhận file đích staging do repository đã tạo bằng opaque ID:

~~~kotlin
private const val MAX_SHARED_BYTES =
    10L * 1024L * 1024L

suspend fun copySharedUriToStaging(
    context: Context,
    uri: Uri,
    stagingFile: File
): Long = withContext(Dispatchers.IO) {
    require(uri.scheme == "content")

    var copied = 0L

    try {
        val input =
            context.contentResolver.openInputStream(uri)
                ?: throw IOException("Không mở được URI")

        input.use { source ->
            stagingFile.outputStream().use { target ->
                val buffer = ByteArray(8192)

                while (true) {
                    val n = source.read(buffer)
                    if (n < 0) break
                    copied += n

                    if (copied > MAX_SHARED_BYTES) {
                        throw IOException(
                            "File vượt giới hạn"
                        )
                    }

                    target.write(buffer, 0, n)
                }
            }
        }

        copied
    } catch (error: Exception) {
        stagingFile.delete()
        throw error
    }
}
~~~

**Đây là mẫu có hạn mức**, chưa kiểm header file, decoding, virus/content policy hoặc commit metadata. Với bản production: dùng staging path chỉ app kiểm soát, xác thực type phù hợp, quản lý quota toàn app, atomic rename/transaction metadata, xử lý cancellation và cleanup bền vững. **Không mở một URI lớn không rõ nguồn mà tin hoàn toàn vào OpenableColumns.SIZE**; metadata có thể thiếu hoặc không chính xác.

**Worker upload không nên giữ URI tạm của share Intent làm nguồn duy nhất**: grant có thể hết sau vòng đời nhận dữ liệu. Nếu cần upload offline về sau, lưu **bản sao private đã được user đồng ý** và liên kết với note/account scope.

## 15. Không forward nested Intent từ extras

Một kiểu tấn công **intent redirection** xảy ra khi một exported Activity nhận **Intent lồng bên trong extras** rồi tự gọi startActivity/startService bằng nội dung ấy.

~~~kotlin
// Anti-pattern: KHÔNG triển khai.
val next: Intent? =
    intent.getParcelableExtra("next_intent")

if (next != null) {
    startActivity(next)
}
~~~

Sender có thể kiểm soát component, action, flags, ClipData hoặc data của nested Intent, và lợi dụng ứng dụng như một cầu nối truy cập component/private provider khác.

**Cách an toàn hơn:**

- **Không hỗ trợ chuyển tiếp Intent lồng** nếu tính năng không cần.
- Chuyển một lệnh mở note thành **data class OpenNoteRequest(noteId)** đã validate, thay vì truyền cả Intent.
- Nếu bắt buộc phải dùng nested Intent, dùng allowlist **component, action, data, type, categories, flags** theo contract và cân nhắc **AndroidX IntentSanitizer**; mặc định loại grant flags không cần.
- Không sao chép nguyên flags như **FLAG_GRANT_READ_URI_PERMISSION, FLAG_GRANT_WRITE_URI_PERMISSION, FLAG_GRANT_PREFIX_URI_PERMISSION** từ nguồn không tin cậy sang một Intent nội bộ.
- Không tin getCallingActivity hoặc tên package sender như một authentication factor duy nhất.

Android 16 có thêm bảo vệ mặc định giảm một số exploit **intent redirection**. **Đây là phòng vệ bổ sung, không thay thế parser/allowlist và không phải lý do tắt lớp bảo vệ khi phát triển ứng dụng mới**. Cần test các đường chuyển tiếp trên phiên bản Android hỗ trợ.

### Khi cần mở một màn hình nội bộ

Từ một yêu cầu đã kiểm tra, ứng dụng tự tạo một **explicit Intent mới** chỉ chứa dữ liệu tối thiểu:

~~~kotlin
fun openInternalNote(
    context: Context,
    noteId: String
) {
    val safe = Intent(
        context,
        InternalNoteActivity::class.java
    ).apply {
        putExtra("note_id", noteId)
    }

    context.startActivity(safe)
}
~~~

**InternalNoteActivity** phải **android:exported=false** nếu chỉ app dùng; Activity vẫn cần revalidate session/note access trong repository khi đọc dữ liệu. Đoạn ví dụ giả định **noteId đã qua parser**; nếu method có thể bị gọi từ nơi khác, nên kiểm lại định dạng tại boundary của use case. Không pass nested Intent hoặc raw URI của sender vào Intent nội bộ mới.

## 16. Notification và PendingIntent: tránh trao quyền sửa ngoài ý định

Một notification “Có ghi chú mới” có thể có action **Mở ghi chú**. **PendingIntent** cho phép hệ thống hoặc app nhận thực thi hành động sau đó trong ngữ cảnh đã được app tạo PendingIntent cấp, vì vậy cần giới hạn nội dung và trạng thái mutable.

Một mẫu tạo **explicit PendingIntent** chỉ chứa ID:

~~~kotlin
fun notePendingIntent(
    context: Context,
    noteId: String
): PendingIntent {
    val target = Intent(
        context,
        InternalNoteActivity::class.java
    ).apply {
        action = "com.example.notes.OPEN_NOTE"
        data = Uri.parse(
            "notes-internal://note/" +
                Uri.encode(noteId)
        )
        flags = Intent.FLAG_ACTIVITY_SINGLE_TOP
    }

    return PendingIntent.getActivity(
        context,
        noteId.hashCode(),
        target,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
~~~

**Đây là ví dụ PendingIntent nội bộ**, **không** đi vào parser external ACTION_VIEW ở mục 6. InternalNoteActivity cần được khai báo trong Manifest là **android:exported=false**; nó vẫn phải validate ID và đọc lại session/authorization trước khi hiển thị. URL scheme **notes-internal** chỉ là dữ liệu của một PendingIntent explicit, không phải một scheme mở public qua intent-filter.

**FLAG_IMMUTABLE** thích hợp khi không muốn bên nhận sửa Intent. **FLAG_UPDATE_CURRENT** cho phép app tạo PendingIntent cập nhật dữ liệu nếu key trùng; tùy use case, cần kiểm requestCode/data để tránh nhầm note giữa các notification. Hash của noteId minh họa cách tách requestCode nhưng có thể va chạm; dùng request key/session được quản lý rõ nếu yêu cầu tránh trùng tuyệt đối.

### Không nhét nội dung nhạy cảm vào PendingIntent

Không nên đưa **note body, access token, quyền role, workspace secret** vào extras của notification. Khi người dùng chạm vào action, Activity lấy dữ liệu từ repository đúng account. Nếu user đã logout từ lúc notification được tạo, handler phải chuyển tới login hoặc từ chối, **không mở cache cũ**.

### Nội bộ không đồng nghĩa khỏi cần revalidate

Ngay cả khi app tạo PendingIntent từ code tin cậy, quyền có thể đổi sau vài giờ; một notification cũ vẫn còn hiển thị. Phải check account, workspace, note deleted status và quyền **tại thời điểm nhấn**.

## 17. Navigation Compose không mở rộng ranh giới tin cậy

Một kiến trúc Navigation Compose thường có:

~~~text
MainActivity nhận ACTION_VIEW
  ↓
ExternalNoteIntentParser.parse(intent)
  ↓
IncomingLinksViewModel kiểm quyền
  ↓
NavController.navigate(note detail route)
  ↓
NoteDetailViewModel đọc repository theo currentSession
  ↓
Compose render Loading / Content / Denied / NotFound
~~~

### Dùng route argument nhỏ

~~~kotlin
fun navigateToNote(
    navController: NavHostController,
    noteId: String
) {
    val checked = requireNotNull(
        noteId.takeIf {
            Regex("[A-Za-z0-9_-]{1,64}").matches(it)
        }
    )

    navController.navigate(
        "notes/" + Uri.encode(checked)
    )
}
~~~

**Đây là route string minh họa**; phải khai báo destination trong NavHost và parse destination argument theo contract nội bộ, hoặc dùng **type-safe Navigation Compose routes** theo phiên bản thư viện dự án. Đừng chuyển toàn bộ URI ngoài vào route rồi tin NavController sẽ xác minh quyền.

Màn hình detail dùng ID để truy vấn:

~~~kotlin
sealed interface NoteDetailState {
    data object Loading : NoteDetailState

    data class Content(
        val title: String,
        val body: String,
        val canEdit: Boolean
    ) : NoteDetailState

    data object SignInRequired : NoteDetailState
    data object NotAvailable : NoteDetailState
}
~~~

**Không truyền NoteEntity hoặc token trong URL, saved state hay deep link extras.** Trong ViewModel detail, canEdit phải tính từ quyền hiện hành, không phải extras **canEdit=true** do sender tự khai báo.

### Tránh điều hướng trùng khi Activity nhận link nhiều lần

Hai Intent giống nhau có thể đến gần nhau vì người dùng nhấn hai lần hoặc do restore/process recreation. Cần một số cơ chế phù hợp:

- **Single navigation owner:** Activity chuyển event tới ViewModel, ViewModel điều phối; NavController không tự xử lý cùng link lần hai.
- **Dedupe trong cửa sổ ngắn** cho event trùng thực sự khi UX yêu cầu; đừng làm mất hành động user cố ý mở lại.
- **launchSingleTop/popUpTo/restoreState** đúng thiết kế back stack; đừng xóa lịch sử tùy tiện chỉ để chống duplicate.
- **SavedStateHandle** lưu một pending request nhỏ đã parse nếu cần, không lưu Intent thô; request đã được lưu cũng không phải quyền.

**Navigation không phải lớp security boundary**: dù route chỉ định ID hợp lệ, repository/backend vẫn kiểm READ/WRITE.

## 18. Đổi tài khoản, workspace hoặc mất quyền

Tình huống:

~~~text
T0: user-A có quyền đọc note-42
T1: App nhận link, bắt đầu HTTP
T2: user-A logout; user-B login
T3: HTTP response cho A hoàn tất
T4: UI của B không được hiển thị note A
~~~

Tối thiểu:

1. **Session** có version/generation đủ để nhận ra thay đổi.
2. ViewModel dùng **flatMapLatest theo session scope** để dừng collection cũ khi account đổi.
3. Repository kiểm scope **trước và sau** I/O dài; response ghi Room theo account gốc, không dựa vào biến mutable currentAccount của session mới.
4. Bảng Room có **accountId/workspaceId** trong khóa/truy vấn; attachment private có namespace/owner tương ứng.
5. Cache mất quyền được ẩn/dọn theo chính sách khi nhận revoke.
6. Deep link đang chờ login phải được kiểm quyền lại với session mới, không tự phát lại như đã được cấp quyền.
7. Backend xác minh resource access từng request; client không tự nhận quyền bằng tham số userId.

### Khi user chỉ có READ

Có thể mở note nếu policy cho phép, nhưng:

- Nút Sửa phải yêu cầu quyền WRITE hiện hành.
- Share/export nội dung nhạy cảm có thể cần quyền riêng, không tự suy ra từ READ.
- DELETE luôn cần quyền DELETE và xác nhận.
- Backend vẫn phải từ chối PATCH/DELETE trái quyền kể cả UI ẩn các nút.

### WorkManager và các tác vụ đã xếp hàng

Nếu một share intent tạo draft và user nhấn Lưu, outbox operation có thể chạy sau khi có mạng. Worker phải:

- Lấy session/credential hợp lệ theo account owner, không lấy token từ raw Intent.
- Kiểm account/workspace và quyền WRITE trước upload.
- Xác nhận scope khi HTTP trả về trước commit ACK.
- Không sửa note khác vì ID trùng.
- Với 401/403 hoặc revision conflict, lưu pending/conflict và UX phù hợp, không retry vô hạn.
- Không dựa vào URI tạm nhận từ app khác sau khi grant hết hiệu lực; cần bản sao private đã được người dùng cho phép.

## 19. Giảm dữ liệu lưu và thông tin rò qua lỗi

Một Intent có thể chứa dữ liệu nhạy cảm trong data/extras/ClipData. Không ghi nguyên payload vào crash reports hoặc analytics để debug lỗi parsing.

Có thể lưu mã thống kê **không chứa dữ liệu riêng tư**:

~~~text
intent_rejected_reason = "INVALID_HOST"
intent_rejected_reason = "INVALID_PATH"
intent_rejected_reason = "ID_FORMAT"
intent_rejected_reason = "NO_AUTH"
intent_rejected_reason = "URI_UNREADABLE"
intent_rejected_reason = "FILE_TOO_LARGE"
~~~

**Không log:**

- Raw URL chứa token hoặc nội dung note trong query.
- Nội dung EXTRA_TEXT hoặc bytes EXTRA_STREAM.
- Bearer token, session cookie, secret trong extras.
- URI riêng tư có thể liên kết tài liệu người dùng.
- Toàn bộ NoteEntity hay danh sách người được chia sẻ.

Khi cần phân tích số link lỗi, có thể dùng mã lỗi và API level tổng hợp. Nếu phải log ID, cần policy hạn chế quyền, lưu ngắn và pseudonymization phù hợp.

### Hiển thị lỗi cũng có thể làm lộ dữ liệu

Nếu user-B không có quyền note-42, trả lời “Ghi chú Kế hoạch nhân sự tồn tại nhưng bạn không có quyền” có thể tiết lộ nội dung. Một UX phổ biến là **“Không tìm thấy ghi chú hoặc bạn không có quyền xem”**; backend có thể dùng 404 thay vì 403 theo contract để giảm khả năng liệt kê tồn tại tài nguyên.

**Không che mọi lỗi như nhau trong logs nội bộ**, nhưng cũng không hiện raw server exception hoặc metadata tài khoản khác cho người dùng.

## 20. Kiểm thử parser trước khi kiểm thử UI

Parser ở mục 6 là hàm tương đối thuần nhưng sử dụng Android Intent/Uri, nên kiểm bằng **Android instrumentation test hoặc Robolectric** trong JVM test khi có dependency phù hợp. Nếu muốn test Android-independent, có thể trích quy tắc contract thành một lớp nhận model URL đã parse.

### Ma trận URL cho ACTION_VIEW

| Mã | Intent / URI | Kỳ vọng parse |
|---|---|---|
| U01 | ACTION_VIEW HTTPS đúng host/path/note-42 | **Nhận OpenNoteRequest** |
| U02 | Intent null | Từ chối |
| U03 | ACTION_SEND chứa URL đúng trong EXTRA_TEXT | Từ chối ở parser ACTION_VIEW |
| U04 | ACTION_VIEW không có data | Từ chối |
| U05 | HTTP thay HTTPS | Từ chối |
| U06 | Host notes.example.com.evil.example | Từ chối |
| U07 | Host evil.example, query chứa URL hợp lệ | Từ chối |
| U08 | Port 8443 | Từ chối |
| U09 | URL có user-info | Từ chối |
| U10 | Path /notes/ không ID | Từ chối |
| U11 | Path /notes/note-42/extra | Từ chối |
| U12 | Path /note/note-42 | Từ chối |
| U13 | ID chứa encoded slash %2F | Từ chối |
| U14 | ID có dấu chấm đôi | Từ chối |
| U15 | ID dài 65 ký tự | Từ chối |
| U16 | ID có dấu cách/Unicode ngoài contract | Từ chối |
| U17 | Query ?edit=true | Từ chối |
| U18 | Fragment #anything | Từ chối |
| U19 | Scheme/host chữ hoa, path đúng | Chấp nhận theo ignoreCase |
| U20 | URI opaque/thiếu host | Từ chối |

**“Chấp nhận” ở đây chỉ nghĩa cú pháp đúng**, không chứng minh người dùng có quyền READ. U01 vẫn phải bị từ chối tại repository khi note của user khác.

### Test Kotlin cụ thể

~~~kotlin
class ExternalNoteIntentParserTest {

    @Test
    fun validUrlProducesOnlyNoteId() {
        val input = Intent(
            Intent.ACTION_VIEW,
            Uri.parse(
                "https://notes.example.com/notes/note-42"
            )
        )

        assertEquals(
            OpenNoteRequest("note-42"),
            ExternalNoteIntentParser.parse(input)
        )
    }

    @Test
    fun evilDomainIsRejected() {
        val input = Intent(
            Intent.ACTION_VIEW,
            Uri.parse(
                "https://notes.example.com.evil.example/" +
                    "notes/note-42"
            )
        )

        assertNull(
            ExternalNoteIntentParser.parse(input)
        )
    }

    @Test
    fun editQueryIsNotAllowed() {
        val input = Intent(
            Intent.ACTION_VIEW,
            Uri.parse(
                "https://notes.example.com/notes/" +
                    "note-42?edit=true"
            )
        )

        assertNull(
            ExternalNoteIntentParser.parse(input)
        )
    }

    @Test
    fun encodedSlashIsRejected() {
        val input = Intent(
            Intent.ACTION_VIEW,
            Uri.parse(
                "https://notes.example.com/notes/" +
                    "note%2F42"
            )
        )

        assertNull(
            ExternalNoteIntentParser.parse(input)
        )
    }
}
~~~

**Cần import:** JUnit @Test/assertEquals/assertNull, Android Intent/Uri. Test chạy bằng instrumentation hoặc Robolectric. Với URI Android, kiểm tra behavior decode/normalize theo API version test; không suy luận rằng percent encoding luôn giữ nguyên từ URL sang ID.

### Authorization test riêng parser test

Một URL đúng cú pháp nhưng user-A không có quyền note user-B phải qua parser và **bị từ chối tại repo/backend**. Nếu chỉ có U01, hệ thống vẫn có thể bị lỗi BOLA/IDOR vì DAO truy vấn mọi tài khoản.

## 21. Kiểm thử exported Activity, App Links và nhận chia sẻ

### Dùng ADB tạo một deep link

Trong môi trường test đã cài ứng dụng:

~~~bash
adb shell am start \
  -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://notes.example.com/notes/note-42"
~~~

Muốn chọn chính xác package app test, bổ sung package/component bằng các tùy chọn adb shell am start phù hợp build variant. **Một Intent tự gửi bằng ADB vào Activity exported vẫn phải qua parser và authorization**; verified App Links không ngăn mọi Intent giả tự nhắm vào component.

### Các tầng kiểm thử

| Tầng | Test | Bất biến |
|---|---|---|
| **Manifest** | Kiểm exported, filter/host trong Merged Manifest | Chỉ public entry cần thiết |
| **App Links** | Kiểm assetlinks.json, package, cert fingerprint | Routing đúng, không nhầm với quyền |
| **Activity** | Cold start và onNewIntent | Không bỏ sót hoặc double navigation |
| **Parser** | Null, action/host/path/ID, query/fragment | Fail closed |
| **Repository** | Cache B khi session A | Không trả data B |
| **Backend** | GET/PATCH/DELETE khi thiếu quyền | Server từ chối độc lập UI |
| **Compose** | Loading/SignInRequired/NotAvailable/Ready | Không lộ note khi chưa được phép |
| **ACTION_SEND** | Text rỗng/quá dài/MIME sai | Không ghi đè/không crash |
| **Content URI** | Grant hết hạn, provider lỗi, file quá lớn | Staging cleanup, import fail |
| **Intent redirection** | Nested intent tới private component | Không chuyển tiếp |
| **Offline** | Cache có note nhưng không có quyền còn hiệu lực | Theo policy fail closed/recheck |
| **Session** | Logout A → login B khi response A về | Không render/commit data A sang B |

### Test Android App Links thực tế

Trên Android 12+ có thể kiểm tra trạng thái domain verification bằng các lệnh **pm get-app-links / verify-app-links** phù hợp API và package. Hành vi/đầu ra cụ thể có thể khác theo phiên bản/OEM, cần kiểm trên nhóm thiết bị mục tiêu.

Khi link chưa được verify, Android có thể mở browser hoặc chooser tùy phiên bản và lựa chọn người dùng. **Verification thành công không thay parser security test**.

### Test file share độc hại

- Sender khai MIME **image/jpeg** nhưng bytes không phải JPEG.
- URI metadata SIZE nhỏ nhưng stream lớn hơn quota.
- URI hết grant ngay trước lúc Worker đọc.
- ACTION_SEND_MULTIPLE chứa quá nhiều URI.
- Tên file chứa path separators hoặc dài bất thường.
- Provider ném SecurityException hoặc IOException giữa quá trình copy.
- User hủy màn preview trước khi chọn note đích.

Các ca phải chứng minh **không ghi sai note**, **không giữ staging file thừa**, **không leak token/URI** và **không tự xin quyền storage rộng hơn** vì một import bị lỗi.

## 22. Ma trận 32 tình huống bảo mật độc lập

| Mã | Dữ liệu và tình huống đầu vào | Kết quả mong đợi |
|---|---|---|
| S01 | ACTION_VIEW đúng URL và tài khoản có READ | Mở note read-only |
| S02 | ACTION_VIEW đúng URL, chưa login | Chuyển login, kiểm lại quyền sau login |
| S03 | URL đúng, login tài khoản khác | Không mở cache của account cũ |
| S04 | URL có host giả dạng | Parser từ chối, không gọi DAO |
| S05 | URL đúng host, path thừa /edit | Parser từ chối theo contract |
| S06 | URL ?edit=true | Không tự mở editor/không write |
| S07 | Intent có extra delete=true | Không xóa note |
| S08 | Intent action ACTION_SEND mang URL | Không được parser ACTION_VIEW chấp nhận |
| S09 | URI percent-encoded slash trong noteId | Từ chối theo regex ID |
| S10 | Null Intent/data | Không crash, UI lỗi link an toàn |
| S11 | URL đúng nhưng note deleted | NotAvailable, không tự restore |
| S12 | URL đúng, note thuộc workspace khác | Không đọc nếu session thiếu scope |
| S13 | User chỉ có READ nhưng link yêu cầu edit | Không WRITE, backend chặn PATCH |
| S14 | User có WRITE và tự bấm Sửa/Lưu | Lưu có kiểm revision/version |
| S15 | Remote revision đổi trước khi save | Conflict, không overwrite mù |
| S16 | User logout khi request READ đang bay | Response cũ không render sang account mới |
| S17 | User bị revoke quyền trong lúc mở detail | UI ẩn data/cache theo policy |
| S18 | Activity nhận link mới qua onNewIntent | Xử lý link mới một lần theo ownership |
| S19 | Activity recreate từ saved state | Không double navigation vô cớ |
| S20 | ACTION_SEND text/plain hợp lệ | Preview draft, đợi user chọn nơi lưu |
| S21 | ACTION_SEND text quá 10.000 ký tự | Từ chối theo quota |
| S22 | ACTION_SEND MIME bất ngờ | Không tự parse như text/plain |
| S23 | EXTRA_STREAM chứa URI không thể mở | Import fail và cleanup |
| S24 | URI có stream vượt 10 MiB | Ngừng copy, dọn staging |
| S25 | Grant URI hết hiệu lực trước WorkManager | Không dựa vào URI tạm cho upload |
| S26 | Sender gửi nested Intent trỏ private Activity | Không gọi startActivity(nested) |
| S27 | Nested Intent kèm WRITE grant flags | Không forward quyền tùy tiện |
| S28 | PendingIntent từ notification A sau logout A | Không xem note A trong session B |
| S29 | Đổi workspace lúc đang load | Không đưa nội dung workspace cũ vào UI mới |
| S30 | Server trả 403 dù UI có nút Sửa | Không commit, hiển thị quyền không đủ |
| S31 | App Links domain verification thành công | Vẫn bắt buộc parser + auth |
| S32 | External text có token hoặc PII | Không log nội dung raw trong analytics |

**Mỗi hàng là một ca độc lập**, với cache, session, work, quyền và thiết bị ban đầu đã xác định. S16 và S29 có chuyển trạng thái **trong chính ca đó**; không tự lấy kết quả S01 làm dữ kiện cho S02 hoặc cộng dồn các lần login ngoài kịch bản.

### Mục đích của ma trận

- **S01–S10:** lọc cú pháp và kiểu Intent tại entry boundary.
- **S11–S17:** phân quyền, version và ngăn mất bản nháp.
- **S18–S19:** vòng đời Activity/navigation.
- **S20–S25:** share text/file và URI grant.
- **S26–S28:** intent redirection và PendingIntent.
- **S29–S32:** account scope, backend authorization và privacy logging.

Không chỉ test các link sai định dạng. Trường hợp dễ bị bỏ sót nhất là **URL hợp lệ, ID hợp lệ nhưng người nhận không có quyền**, hoặc **quyền bị thay đổi sau khi bắt đầu xử lý**.

## 23. Bài thực hành: mở ghi chú từ link và từ ứng dụng chia sẻ

### Dữ kiện chung cho các tình huống

Ứng dụng có **ba tài khoản và hai workspace**:

| Tài khoản | workspace-1 | workspace-2 |
|---|---|---|
| **user-A** | READ, WRITE, DELETE | Không có quyền |
| **user-B** | Không có quyền | READ, WRITE |
| **user-C** | Chỉ READ | Không có quyền |

Dữ liệu server:

| Note | Workspace | Phiên bản | Trạng thái |
|---|---|---|---|
| note-42 | workspace-1 | r7 | Active, “Kế hoạch Android” |
| note-99 | workspace-1 | r4 | Deleted |
| note-78 | workspace-2 | r3 | Active, “Nhật ký học tập” |

Định nghĩa **URL contract** vẫn như mục 4: HTTPS, đúng **notes.example.com**, path **/notes/{noteId}**, ID gồm ASCII chữ/số/gạch dưới/gạch nối dài tối đa 64 ký tự, không query, không fragment và không explicit port. Parser chỉ chấp nhận **ACTION_VIEW**.

Định nghĩa thao tác:

- **Mở link** chỉ yêu cầu READ; không tự làm WRITE.
- **Sửa** cần WRITE và người dùng chủ động bấm Lưu.
- **Lưu lên server** dùng version precondition; nếu bản gốc r7 đã thay đổi, không ghi đè im lặng.
- **Nhận EXTRA_TEXT** chỉ tạo bản nháp preview, không tự upload.
- **Nhận file qua URI** dùng hạn mức 10 MiB, content URI và quyền đọc còn hợp lệ.
- Nếu tài khoản đổi, mọi request/response phải được gắn scope đúng.

### Ca A — Link hợp lệ và tài khoản có quyền

**Tình huống A là độc lập:** user-A đang đăng nhập, workspace hiện hành là workspace-1. Browser gửi:

~~~text
ACTION_VIEW
data = https://notes.example.com/notes/note-42
~~~

Yêu cầu:

1. Parser trả về object nào?
2. Repository cần kiểm tra những thông tin nào trước khi mở?
3. Màn hình ban đầu nên là read-only hay tự vào editor?
4. Nếu user-A nhấn Sửa rồi thay body và bấm Lưu, bước nào kiểm quyền WRITE?
5. Nếu server đã cập nhật note-42 từ r7 lên r8 trước khi request PATCH của A đến, điều gì phải xảy ra?

### Ca B — Link đúng cú pháp nhưng người nhận không có quyền

**Tình huống B độc lập:** user-B đang đăng nhập, workspace hiện hành workspace-2. Chat gửi cùng URL note-42.

Yêu cầu:

6. Parser có nên từ chối URL note-42 chỉ vì user-B không có quyền không?
7. Phần nào từ chối truy cập?
8. Có được lấy note-42 từ Room cache của user-A rồi hiển thị tạm khi chưa xác minh không?
9. Nếu user-B thử gọi GET/DELETE trực tiếp bằng token B, backend phải làm gì?
10. Nếu lỗi từ backend nói “note-42 tồn tại trong workspace-1”, UI có nên hiện đầy đủ metadata không?

### Ca C — Tài khoản chỉ đọc và link có ý đồ sửa

**Tình huống C độc lập:** user-C có quyền READ workspace-1 nhưng không có WRITE. Một ứng dụng khác gửi:

~~~text
ACTION_VIEW
data = https://notes.example.com/notes/note-42?edit=true
extra["delete"] = true
~~~

Yêu cầu:

11. Parser trong bài cho qua hay từ chối? Vì sao?
12. Dù user-C có READ, có được tự xóa note-42 theo extra không?
13. Nếu sản phẩm có route editor deep link hợp lệ riêng, user-C được mở editor có quyền lưu không?
14. Cần xác minh điều gì khi user-C thay đổi tài khoản trong lúc đang chờ quyền?

### Ca D — App khác chia sẻ một nội dung mới

**Tình huống D độc lập:** user-A đã login, ứng dụng khác gửi một trong hai Intent sau:

~~~text
D1:
  ACTION_SEND
  type = text/plain
  EXTRA_TEXT = "Tóm tắt bài học Compose"

D2:
  ACTION_SEND
  type = application/pdf
  EXTRA_STREAM = content://provider.example/item/123
  dữ liệu thực khi stream = 12 MiB
  quota ứng dụng = 10 MiB
~~~

Yêu cầu:

15. D1 có được parser ACTION_VIEW của bài chấp nhận không?
16. Luồng nhập D1 nên hiển thị gì trước khi lưu?
17. D2 có được copy toàn bộ PDF vào note không?
18. Vì sao không dùng URI path làm file local hoặc tin MIME/SIZE hoàn toàn?
19. Nếu user-A logout trước khi WorkManager upload draft đã nhập, Worker cần làm gì?
20. Nếu sender nhét một nested Intent trỏ tới private Activity, app có nên gọi startActivity bằng Intent ấy không?

### Tự đối chiếu — kết quả theo từng ca

| Ca | Parser / quyền | Hành vi đúng |
|---|---|---|
| **A** | URL đúng; user-A có READ | OpenNoteRequest("note-42"), repo kiểm session/scope/auth rồi mở read-only |
| **A khi sửa** | User-A có WRITE | Chỉ mutation sau thao tác Save, backend check WRITE + If-Match |
| **A khi server r8** | Client còn base r7 | 412/conflict theo API, không overwrite bản mới |
| **B** | URL hợp lệ nhưng B không có READ workspace-1 | Parser qua, repo/backend từ chối; không hiển thị cache A |
| **C** | URL có query edit=true | Parser từ chối theo contract; extra delete=true không bao giờ cho phép xóa |
| **C nếu route editor khác hợp lệ** | C chỉ READ | Có thể xem note khi hợp lệ, không thể WRITE/DELETE |
| **D1** | ACTION_SEND text/plain | Không vào parser ACTION_VIEW; preview draft, user chọn nơi lưu rồi xác nhận |
| **D2** | URI share PDF 12 MiB | Vượt quota 10 MiB, hủy import, cleanup staging |
| **D sau logout** | Session A không còn | Không upload/commit sai vào account B, tuân thủ policy pending |
| **Nested Intent** | Input tùy ý từ sender | Không forward; dùng allowlist và Intent nội bộ mới nếu thật sự cần |

**Không cộng dồn các tình huống A/B/C/D.** A đang login user-A, B user-B, C user-C và D trở về user-A. Chuyển tài khoản trong một câu hỏi là **sự kiện riêng của ca ấy**, không làm thay đổi quyền nền của các ca khác.

### Đáp án chi tiết cho các câu dễ nhầm

**Câu 6–7:** Parser chỉ xác minh URI; note-42 có cú pháp hợp lệ. **AuthorizedNoteOpener/backend** mới biết user-B thiếu quyền workspace-1, vì quyền thay đổi theo session và server state. Đưa quyền vào regex sẽ khiến parser khó kiểm thử và vẫn không giải quyết các phiên đăng nhập khác nhau.

**Câu 11–13:** Link có query không hợp contract nên bị từ chối ngay. Nếu mở rộng contract editor, deep link chỉ **đề xuất giao diện**, vẫn phải kiểm WRITE và đợi user chủ động Lưu; user-C chỉ READ nên không được mutation.

**Câu 17–18:** MIME khai báo và SIZE metadata không đủ chứng minh dữ liệu an toàn; kiểm stream bytes thực với quota và cleanup khi vượt. ContentResolver dùng content URI, không suy ra File(uri.path). Nếu cần dùng offline, một bản sao private hợp lệ có thể được tạo khi người dùng đã xác nhận nhập.

**Câu 19–20:** WorkManager chạy muộn không được “thừa kế” quyền session đã logout. Một nested Intent từ sender không được launch với quyền của app; phải tạo hành động nội bộ có kiểm tra riêng nếu có use case thực sự.

### Tự kiểm sau thực hành

1. App Links verification bảo đảm điều gì, và không bảo đảm điều gì?
2. Vì sao action và extras chưa thể coi là authorization?
3. Khi nào URI “đúng cú pháp” vẫn không được phép đọc?
4. Vì sao không nên truyền NoteEntity qua Navigation route?
5. Khi process death rồi restore, một pending noteId có tự còn quyền READ không?
6. Server có cần kiểm WRITE nếu Compose đã ẩn nút Sửa không?
7. Điều gì thay đổi khi file share có grant tạm và app muốn upload bằng Worker sau vài giờ?
8. Nếu app nhận ACTION_SEND_MULTIPLE, cần giới hạn những gì?
9. Khi Activity exported có nested Intent, lỗi redirection có thể tác động tới component nào?
10. Kết quả của một yêu cầu “Mở note” nên khác “Sửa note” và “Xóa note” ở đâu?

## 24. Những sai lầm bảo mật thường gặp

| Sai lầm | Tác động | Cách sửa |
|---|---|---|
| Lấy lastPathSegment rồi mở DAO không auth | Truy cập ghi chú người khác | Parser + repository scope + backend |
| Dùng contains("notes.example.com") | Host giả mạo được chấp nhận | Parse Uri và so host chính xác |
| Dùng raw URL làm route Navigation | Route injection/điều hướng sai | Chỉ truyền ID đã chuẩn hóa |
| Coi verified App Link là bằng chứng user sở hữu note | BOLA/IDOR | Backend kiểm principal/resource |
| Tin Intent extras isAdmin/canEdit | Nâng quyền trái phép | Quyền từ session/backend |
| Coi ACTION_VIEW có quyền sửa | Ghi đè dữ liệu ngoài ý định | View-only, edit bằng thao tác riêng |
| Tự xóa khi extra delete=true | Mất dữ liệu do sender giả | Chỉ DELETE sau UI + backend authz |
| Không kiểm action hoặc data null | Crash hoặc nhánh không mong đợi | Fail closed parser |
| Không giới hạn URI query/fragment/ID | Nhận dữ liệu ngoài contract | Allowlist rõ, test từng trường |
| Decode/encode nhiều lần không thống nhất | ID đổi nghĩa, path traversal | Chuẩn hóa một lần, regex sau decode |
| Coi Room cache là quyền READ vĩnh viễn | Lộ dữ liệu sau revoke/logout | Session scope, offline authorization policy |
| DAO không lọc account/workspace | Lẫn dữ liệu đa tài khoản | Bind account/workspace tại DAO |
| UI ẩn Sửa nhưng backend PATCH không auth | Client giả sửa vẫn thành công | Backend kiểm WRITE mọi lần |
| Không dùng version khi lưu từ editor mở bằng link | Ghi đè bản vừa sửa ở thiết bị khác | If-Match/revision + conflict |
| onCreate có dispatch, onNewIntent không xử lý | Bỏ mất link mới | Một entry handler cho cả hai |
| Activity và NavController cùng xử lý link | Mở màn hình trùng | Một navigation owner |
| Nhét toàn bộ NoteEntity/token vào extras | Rò payload và vượt giới hạn | Truyền ID tối thiểu |
| ACTION_SEND text tự append vào note | Ghi dữ liệu người khác ngoài ý user | Preview draft, user xác nhận |
| Tin MIME sender khai báo là đúng bytes | Nhập file sai/độc hại | MIME+signature+policy checks |
| Content URI coi như file path | IOException/sai quyền/path | ContentResolver |
| Tin Uri grant là vĩnh viễn | Worker mất quyền đọc sau vài giờ | Copy private hoặc persist grant hợp lệ |
| Không giới hạn stream bytes | OOM/disk exhaustion | Quota, streaming, cleanup |
| Forward nested Intent | Intent redirection và quyền grant ngoài ý định | Không redirect; allowlist/sanitizer |
| Chuyển nguyên Intent flags ra ngoài | Mở rộng quyền URI vô cớ | Tạo Intent mới chỉ cờ cần thiết |
| Activity export rộng dù chỉ nội bộ | Bề mặt Intent spoofing tăng | exported=false với component nội bộ |
| PendingIntent mutable không cần thiết | Sender có thể sửa hành động | FLAG_IMMUTABLE khi phù hợp |
| Notification giữ link account cũ | User mới thấy dữ liệu cũ | Revalidate khi người dùng nhấn |
| HTTP response A về sau login B được commit vào B | Rò/corrupt dữ liệu đa tài khoản | Session generation + scoped transaction |
| Log raw URI/EXTRA_TEXT/note body | Rò dữ liệu qua logs/analytics | Log reason code tối thiểu |
| Chỉ test link hợp lệ | Không thấy link độc hại/race | Parser + authz + lifecycle + file tests |

## 25. Checklist nghiệm thu

### Entry boundary và parser

- [ ] Mỗi exported Activity chỉ nhận những actions/filters thực sự cần.
- [ ] App Links domain/assetlinks.json/manifest phù hợp build variant và certificate.
- [ ] Parser kiểm action trước khi đọc dữ liệu.
- [ ] Scheme và host so chính xác; không dùng contains/substring mơ hồ.
- [ ] Kiểm URI hierarchical, user-info, port, path segments và noteId format.
- [ ] Query/fragment có allowlist rõ hoặc bị từ chối theo contract.
- [ ] ID được chuẩn hóa một lần; encoded slash/dot và path phụ bị loại.
- [ ] Null/malformed Intent trả trạng thái lỗi, không làm crash.
- [ ] Intent extras/flags/MIME/ClipData được xem là untrusted khi đi vào exported component.
- [ ] Không forward nested Intent; nếu cần, dùng allowlist hoặc IntentSanitizer.
- [ ] Không chuyển URI grant flags rộng vào Intent mới không cần thiết.

### Authorization và thao tác ghi

- [ ] Parser chỉ tạo OpenNoteRequest, không trả quyền READ/WRITE.
- [ ] Session/account/workspace được lấy từ state đã xác thực, không tin extras.
- [ ] DAO/Repository giới hạn dữ liệu theo owner và workspace.
- [ ] Backend kiểm quyền READ cho GET và WRITE/DELETE cho mutation.
- [ ] Verified App Link không được coi là bằng chứng người gửi có quyền.
- [ ] Link xem không tự ghi dữ liệu, không tự xóa hoặc mở side effect.
- [ ] User phải tự quyết định edit/save/delete, không làm theo tham số lạ.
- [ ] PATCH/DELETE dùng revision/If-Match theo contract để tránh overwrite.
- [ ] Nếu server trả 401/403/409/412, xử lý quyền/conflict đúng, không retry mù.
- [ ] Offline cache có authorization/retention policy rõ; mất quyền thì fail closed khi cần.
- [ ] Khi user logout/chuyển account, response cũ không render/commit sai scope.

### Share tệp, PendingIntent và vòng đời

- [ ] ACTION_SEND text được kiểm MIME/length, hiển thị preview draft trước khi ghi.
- [ ] ACTION_SEND file dùng content URI, grant thực tế và ContentResolver.
- [ ] Validate MIME/bytes/quota/số lượng URI, dọn staging khi lỗi.
- [ ] Không dùng URI grant tạm làm nguồn duy nhất cho Worker upload muộn.
- [ ] PendingIntent trỏ explicit component, FLAG_IMMUTABLE khi phù hợp.
- [ ] Không đưa token/note body/raw payload nhạy cảm vào extras.
- [ ] onCreate/onNewIntent/process recreation có một navigation owner.
- [ ] Note detail ViewModel vẫn kiểm lại session/authorization sau điều hướng.
- [ ] Error state không tiết lộ title hoặc metadata tài khoản khác.
- [ ] Không log raw Intent, PII, token và URI private.

### Kiểm thử

- [ ] Có parser tests cho URI đúng, sai host, encoded slash, port, user-info, query và fragment.
- [ ] Có test URL hợp lệ nhưng account không có quyền.
- [ ] Có test READ-only user không thể PATCH/DELETE.
- [ ] Có test ACTION_SEND text/file malformed, quá size, grant bị thu hồi.
- [ ] Có test nested Intent redirection và exported components.
- [ ] Có test cold start/onNewIntent/back stack và tránh điều hướng trùng.
- [ ] Có test logout/login hoặc đổi workspace khi HTTP đang chờ.
- [ ] Có test PendingIntent từ notification cũ sau logout.
- [ ] Có test backend authz và version conflict độc lập với UI.
- [ ] Có test App Links verification theo nhóm Android API/target quan trọng.
- [ ] Có kiểm tra accessibility/localization cho màn lỗi/link từ chối.
- [ ] Có test WorkManager không upload hoặc commit sai account khi session đổi.

## 26. Tổng kết

**Xác minh dữ liệu Intent trước khi dùng để mở hoặc sửa ghi chú** là quá trình gồm nhiều lớp, không phải một phép kiểm null. **ACTION_VIEW/App Link** phải được parse theo contract rõ ràng để rút ra ID; **ACTION_SEND** là một luồng nhận dữ liệu khác và cần kiểm MIME/bytes/quyền URI; **nested Intent** không được forward trực tiếp. Mọi exported component là một entry boundary với input có thể bị điều khiển từ bên ngoài.

Sau parsing, **ViewModel và repository** dùng session account/workspace cùng quyền hiện hành để quyết định có mở note hay không; **backend** phải kiểm authorization cho từng request. Một link có URL hợp lệ và ID đúng không cho người nhận quyền READ, và càng không cho quyền WRITE/DELETE. Màn hình xem và editor phải được tách thành các hành động khác nhau; server mutation cần kiểm quyền, user action và version precondition.

Trong ứng dụng Android offline-first, **Room** chỉ trả dữ liệu đúng account; **WorkManager** upload bản nháp đã được người dùng xác nhận và kiểm lại scope khi chạy; **Compose** render trạng thái Loading, SignInRequired, NotAvailable hoặc Content mà không tự xử lý Intent thô. Khi user đổi tài khoản, quyền bị thu hồi, file URI hết grant hoặc request HTTP cũ trả về muộn, ứng dụng vẫn phải **fail closed, bảo toàn bản nháp hợp lệ và không để dữ liệu của một tài khoản xuất hiện ở tài khoản khác**.

### Tài liệu tham khảo

- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters)
- [Android Developers — Common intents](https://developer.android.com/guide/components/intents-common)
- [Android Developers — About Android App Links](https://developer.android.com/training/app-links/about)
- [Android Developers — Add intent filters for App Links](https://developer.android.com/training/app-links/add-applinks)
- [Android Developers — Verify App Links](https://developer.android.com/training/app-links/verify-applinks)
- [Android Developers — Android App Links testing](https://developer.android.com/training/app-links/verify-applinks)
- [Android Developers — Intent redirection security](https://developer.android.com/privacy-and-security/risks/intent-redirection)
- [Android Developers — Intent spoofing security](https://developer.android.com/privacy-and-security/risks/intent-spoofing)
- [Android Developers — AndroidX IntentSanitizer reference](https://developer.android.com/reference/androidx/core/content/IntentSanitizer)
- [Android Developers — PendingIntent](https://developer.android.com/reference/android/app/PendingIntent)
- [Android Developers — Android component export security](https://developer.android.com/privacy-and-security/security-tips)
- [Android Developers — Receive simple data from other apps](https://developer.android.com/training/sharing/receive)
- [Android Developers — Secure file sharing](https://developer.android.com/training/secure-file-sharing)
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Navigation Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Android app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [OWASP Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/)






