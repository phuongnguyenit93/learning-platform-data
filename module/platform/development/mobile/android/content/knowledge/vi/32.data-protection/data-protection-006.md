# Che nội dung nhạy cảm khỏi log, báo lỗi và bản sao lưu

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại **nội dung ghi chú, thông tin định danh, thông tin phiên, tệp đính kèm, dữ liệu outbox và chẩn đoán vận hành** theo mức độ nhạy cảm thay vì coi mọi chuỗi là an toàn để ghi log.
2. Thiết kế logging theo **danh sách trường được phép (allowlist)**: ghi mã sự kiện, loại lỗi và trạng thái kỹ thuật cần thiết nhưng không ghi token, mật khẩu, nội dung ghi chú, URI nhạy cảm hoặc payload HTTP.
3. Phân biệt **logcat, HTTP interceptor, Crashlytics/crash reporter, analytics, thông báo lỗi UI, WorkManager và SavedState**; hiểu vì sao một dữ liệu có thể rò rỉ qua nhiều đường ngoài Room.
4. Hiển thị lỗi mạng/đăng nhập/đồng bộ bằng **thông điệp người dùng được kiểm soát**, không gắn thẳng `exception.message`, `response.errorBody()` hay stack trace lên Compose.
5. Xác định dữ liệu nào có thể được hệ thống Android **sao lưu hoặc chuyển sang thiết bị mới**; cấu hình `fullBackupContent`, `dataExtractionRules`, `allowBackup` và vùng `noBackupFilesDir` theo mục tiêu bảo vệ thực tế.
6. Nhận ra đánh đổi giữa **không sao lưu** và **mất ghi chú/bản nháp/outbox chưa đồng bộ** khi thiết bị hỏng; thiết kế chiến lược khôi phục có xác thực, mã hóa và minh bạch.
7. Bảo vệ dữ liệu theo **tài khoản A/B** khi đăng xuất, chuyển tài khoản, đổi phiên, WorkManager retry và khôi phục bản sao lưu.
8. Viết unit test và checklist phát hành để phát hiện việc rò rỉ credential, request body, địa chỉ, tên tệp, nội dung N01 hoặc lỗi thô vào diagnostic events.

## 1. Bối cảnh: ứng dụng sổ tay ngoại tuyến nhưng nhật ký có thể tiết lộ nội dung

Bạn phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**. Ghi chú lưu trong **Room** để đọc/sửa khi offline; **ViewModel** phát `StateFlow`; **WorkManager** xử lý hàng đợi đồng bộ, còn backend xác thực người dùng trước khi chấp nhận request.

Giả sử tài khoản **A** có ghi chú **N01**:

| Dữ liệu | Giá trị minh họa | Rủi ro nếu xuất hiện sai nơi |
| --- | --- | --- |
| Tiêu đề | “Kế hoạch điều trị cá nhân” | Có thể tiết lộ chủ đề rất riêng tư |
| Body | “Lịch hẹn và ghi chú của tôi…” | Lộ nội dung người dùng kỳ vọng giữ kín |
| `accountId` | `A` | Có thể liên kết sự kiện để theo dõi người dùng |
| `accessToken` | Chuỗi bí mật do backend cấp | Có thể bị dùng để truy cập API nếu chưa hết hạn |
| `refreshToken` | Chuỗi bí mật dùng đổi access token | Có thể tạo rủi ro kéo dài nếu bị lộ |
| `attachmentUri` | `content://provider/...` | Có thể tiết lộ tên tài liệu, cấu trúc nguồn hoặc thông tin riêng |
| `outbox.payloadJson` | JSON chứa thao tác sửa ghi chú | Chính là bản sao nội dung chưa đồng bộ |
| `commandId` | UUID định danh thao tác | Có thể liên kết các sự kiện, nên không gửi tùy tiện |
| `HTTP status` | 412, 429, 503 | Thường có thể dùng cho thống kê ở dạng được kiểm soát |

Một bug đồng bộ xảy ra: backend trả **503**, ứng dụng ghi:

```kotlin
Log.e(
    "Sync",
    "Không gửi được N01: $requestBody, " +
        "token=$accessToken, response=$rawErrorBody"
)
```

Dù người lập trình chỉ muốn debug, dòng đó có thể đưa **nội dung note, credential và phản hồi máy chủ** vào logcat. Nếu tích hợp crash/analytics SDK, dữ liệu còn có thể được gửi tới dịch vụ thứ ba tùy cấu hình.

**Nguyên tắc trung tâm:** ứng dụng phải **lưu đúng dữ liệu để phục vụ người dùng**, nhưng chỉ **xuất chẩn đoán tối thiểu** đủ giải thích sự cố mà không lộ nội dung. Không thể bảo vệ bằng cách đơn giản “không lưu ghi chú vào Room” — người dùng còn cần đọc/sửa offline.

## 2. Ba bề mặt thất thoát cần kiểm soát

Bài tập tập trung vào ba nhóm chính:

**A. Log và telemetry:** `Log.d()`/`Log.e()`, HTTP logging interceptors, breadcrumbs, custom keys, crash report, analytics events, traces, các SDK được tích hợp.

**B. Báo lỗi:** thông điệp UI, Snackbar, Dialog, notification, email hỗ trợ, ticket hỗ trợ, ảnh chụp màn hình và trường “Gửi phản hồi” có thể đính kèm log.

**C. Bản sao lưu/di chuyển:** Android Auto Backup, transfer giữa thiết bị, file do người dùng xuất, cơ sở dữ liệu Room, DataStore, token trong lưu trữ cục bộ, bản nháp và file đính kèm.

Ba nhóm **không thay thế nhau**. Ví dụ, đặt `android:allowBackup="false"` không tự ngăn `Log.e()` ghi token; tắt HTTP BODY logging không ngăn người dùng chia sẻ screenshot có nội dung nhạy cảm.

### Mô hình luồng dữ liệu

```mermaid
flowchart TD
    USER["Người dùng nhập N01"] --> UI["Compose / ViewModel"]
    UI --> DB[("Room: notes + outbox")]
    DB --> WORK["WorkManager"]
    WORK --> API["HTTPS backend"]

    UI -. "Lỗi UI" .-> ERR["Snackbar/Dialog"]
    WORK -. "Sự kiện" .-> LOG["Logcat / Diagnostics"]
    API -. "Response/Error" .-> LOG
    UI -. "Báo lỗi / crash" .-> REPORT["Crash SDK / Analytics"]
    DB -. "Quy tắc sao lưu" .-> BACKUP["Cloud backup / D2D transfer"]
    DB -. "Khôi phục server" .-> API

    LOG --> POLICY["Allowlist + loại bỏ bí mật"]
    ERR --> POLICY
    REPORT --> POLICY
    BACKUP --> RULES["Backup policy + encryption + kiểm thử"]
```

Đường nét đứt trong sơ đồ biểu diễn **đường dữ liệu có khả năng bị xuất ra ngoài** cần đánh giá; không có nghĩa Android luôn tự gửi toàn bộ các dữ liệu đó.

## 3. Phân loại dữ liệu trước khi quyết định ghi log hay sao lưu

Một bảng phân loại phù hợp cho ứng dụng sổ tay:

| Nhóm | Ví dụ | Log/telemetry | Bản sao lưu |
| --- | --- | --- | --- |
| **Bí mật xác thực** | Password, refresh/access token, API key riêng, OTP, passkey assertion | **Không ghi** | Tránh backup bản plaintext; quản lý vòng đời khóa/phiên |
| **Nội dung riêng tư** | Title/body N01, draft, attachment bytes, outbox payload | **Không ghi nội dung thô** | Cần chính sách rõ về mã hóa, đồng bộ và khôi phục |
| **Thông tin định danh** | Email, số điện thoại, accountId, Google `sub` | Hạn chế tối đa; dùng ID không liên kết được khi cần | Chỉ lưu/restore khi thực sự cần và có bảo vệ |
| **Tham chiếu nhạy cảm** | `content://` URI, tên file, đường dẫn private, deep link chứa mã | Không xuất nguyên văn | Kiểm khả năng hợp lệ và quyền khi restore |
| **Dữ liệu hoạt động** | HTTP status bucket, loại sự kiện, boolean retryable, phiên bản schema | Có thể ghi theo **allowlist** | Thường không cần backup |
| **Dữ liệu chẩn đoán cấp thấp** | Raw request/response, SQL bind values, stack trace chứa arguments | Mặc định không thu; chỉ dùng cơ chế debug được kiểm soát nếu có lý do | Không tự sao lưu thành lịch sử dài hạn |

### Account ID không phải luôn vô hại

`accountId="A"` có thể là ID giả trong bài học. Ở production, một ID ổn định dùng qua nhiều hệ thống có thể trở thành dữ liệu liên kết người dùng. Ngay cả khi không có tên/email, việc gửi ID ổn định lên telemetry vẫn phải được đánh giá như một định danh.

Khi cần biết tỷ lệ lỗi theo tài khoản, hãy xem liệu **đếm lỗi theo nhóm**, số lượng thao tác và một mã chẩn đoán ngắn hạn có đủ hay không, thay vì đưa accountId thật vào mọi event.

### “Đã băm SHA-256” không tự động có nghĩa vô danh

Hash email hoặc số điện thoại **không mặc nhiên ẩn danh** vì tập giá trị đoán được có thể bị dò. Hash nội dung ghi chú cũng có thể là dấu vết liên kết, nhất là với các câu ngắn. Nếu sản phẩm cần thống kê theo nhóm người dùng, hãy thiết kế định danh ngẫu nhiên/luân phiên cùng chính sách lưu giữ thay vì coi một `SHA-256(email)` là đã loại bỏ rủi ro.

## 4. Threat model đơn giản nhưng thực tế

Cần giả định có những đối tượng có thể nhìn thấy dữ liệu ngoài luồng UI:

- Người có quyền truy cập **logcat/debug build** trên thiết bị được cho phép debug.
- Người hoặc dịch vụ có quyền đọc **crash report/analytics dashboard**.
- Nhân viên hỗ trợ nhận **ảnh chụp màn hình, log export hoặc ticket**.
- Một thiết bị mới được khôi phục từ **backup/cloud hoặc device transfer**.
- Thư viện SDK bên thứ ba thu được context từ request hoặc lỗi.
- Ứng dụng khác được chia sẻ URI/file qua Intent do app cấu hình sai.
- Người dùng B truy cập điện thoại từng đăng nhập A, hoặc app giữ state A sau switch.

**Giới hạn bảo vệ:** Android sandbox, HTTPS và app-private storage đều là lớp phòng vệ quan trọng, nhưng không biến nội dung thành “không bao giờ có thể trích xuất”. Thiết bị đã root/bị chiếm quyền, sao lưu không an toàn, screenshot hợp pháp hoặc lỗi server có threat model riêng.

### Đặt mục tiêu có thể kiểm chứng

Thay vì “không bao giờ có dữ liệu nhạy cảm ở bất cứ đâu”, đặt quy tắc cụ thể:

1. App không tự ghi **password, token, note title/body hoặc outbox payload** vào logcat.
2. App không gửi các trường đó vào crash reporter/analytics qua code do nhóm kiểm soát.
3. UI không hiển thị raw HTTP error hoặc `Throwable.message`.
4. File lưu phiên và nội dung chưa đồng bộ không vô tình nằm trong backup/transfer trái chính sách.
5. Sau restore/switch account, token phải được xác minh lại, dữ liệu Room không tự mở cho tài khoản sai.
6. Có test tĩnh/động cho từng ranh giới xuất dữ liệu.

## 5. Nguyên tắc chẩn đoán: allowlist tốt hơn redact chuỗi bất kỳ

Hai cách tiếp cận:

**Denylist/redaction:** nhận nguyên request/exception rồi tìm các chuỗi như `token=`, `password=` để thay bằng `[REDACTED]`.

**Allowlist:** tạo một object chẩn đoán **chỉ chứa trường an toàn**, không nhận raw request, title, body, URI, token hoặc Throwable.

Ví dụ:

```text
Log không an toàn:
"POST /notes/N01 failed: bearer eyJ..., payload={\"body\":\"...\"}"

Log an toàn hơn:
"event=SYNC_REQUEST_FAILED failure=SERVER_UNAVAILABLE httpBucket=5XX retryable=true"
```

**Ưu tiên allowlist.** Một bộ lọc regex khó nhận diện được mọi biến thể token, JSON lồng nhau, URL-encoded secret, exception message và tên trường từ SDK mới.

### Vì sao không log exception nguyên văn?

Câu lệnh:

```kotlin
Log.e("Sync", "Upload failed", exception)
```

có thể đưa **exception message, cause chain và stack trace** vào log. Stack trace đôi khi có đường dẫn/tên class hữu ích, nhưng message của HTTP/SDK cũng có thể kèm URL có query bí mật hoặc phản hồi server. Với lỗi dự kiến như 401, 412, timeout, hãy ghi **loại lỗi đã ánh xạ**; với crash bất ngờ, dùng quy trình crash-reporting đã được kiểm tra dữ liệu thu thập thay vì tự động gửi mọi Throwable.

## 6. SafeDiagnostic: một hợp đồng chỉ cho phép dữ liệu không nhạy cảm

Ví dụ Kotlin thiết kế theo enum và kiểu cố định, không có field “message tùy ý”:

```kotlin
enum class DiagnosticEvent {
    NOTE_LOCAL_SAVE_FAILED,
    OUTBOX_SEND_FAILED,
    OUTBOX_CONFLICT_DETECTED,
    AUTH_REFRESH_FAILED,
    BACKUP_POLICY_CHECK
}

enum class FailureCategory {
    NONE,
    NETWORK_TIMEOUT,
    NETWORK_DISCONNECTED,
    SERVER_UNAVAILABLE,
    RATE_LIMITED,
    AUTH_REQUIRED,
    PERMISSION_DENIED,
    CONFLICT,
    LOCAL_STORAGE,
    UNKNOWN
}

enum class HttpStatusGroup {
    NONE, SUCCESS_2XX, CLIENT_4XX, SERVER_5XX, OTHER
}

data class SafeDiagnostic(
    val event: DiagnosticEvent,
    val failure: FailureCategory,
    val httpGroup: HttpStatusGroup,
    val canRetry: Boolean
)

fun classifyHttpStatus(code: Int?): HttpStatusGroup = when (code) {
    null -> HttpStatusGroup.NONE
    in 200..299 -> HttpStatusGroup.SUCCESS_2XX
    in 400..499 -> HttpStatusGroup.CLIENT_4XX
    in 500..599 -> HttpStatusGroup.SERVER_5XX
    else -> HttpStatusGroup.OTHER
}
```

Tại sao có ích?

- Không có `String message` tự do để người gọi nhét cả `requestBody`.
- Diagnostic chỉ có **tập giá trị hữu hạn**, dễ unit test và audit.
- Đủ phân tích tỷ lệ timeout/4xx/5xx mà không cần nội dung từng ghi chú.
- Khi cần thêm trường, phải xem xét quyền riêng tư trước khi mở rộng.

### Android logger chỉ nhận SafeDiagnostic

```kotlin
import android.util.Log

interface SafeDiagnosticSink {
    fun record(value: SafeDiagnostic)
}

class LogcatDiagnosticSink : SafeDiagnosticSink {
    override fun record(value: SafeDiagnostic) {
        Log.w(
            "NotebookDiag",
            "event=" + value.event.name +
                " failure=" + value.failure.name +
                " httpGroup=" + value.httpGroup.name +
                " retryable=" + value.canRetry
        )
    }
}
```

**Chú ý:** bản thân logger ở đây không được tự do thêm `Throwable`, `noteId`, `accountId` hay `rawPayload` vào message. Trong production, cân nhắc vô hiệu hóa logcat chẩn đoán không cần thiết; mục tiêu bài học là **định nghĩa một biên dữ liệu an toàn**.

### Diagnostic và audit nghiệp vụ là hai hệ thống khác nhau

Ứng dụng có thể cần chứng minh một thao tác cập nhật đã gửi, được ACK hoặc có conflict. **Audit log nghiệp vụ** có yêu cầu bảo vệ, lưu giữ và phân quyền riêng; không dùng một event `SafeDiagnostic` ít dữ liệu để thay thế outbox Room, cũng không đổ toàn bộ outbox vào crash SDK.

## 7. Phân loại lỗi mạng mà không in request hoặc exception.message

Tầng network cần ánh xạ status và loại ngoại lệ sang mã an toàn. Ví dụ dùng Retrofit:

```kotlin
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException
import java.io.IOException
import java.net.SocketTimeoutException

fun classifySyncFailure(error: Exception): FailureCategory =
    when (error) {
        is SocketTimeoutException ->
            FailureCategory.NETWORK_TIMEOUT

        is HttpException -> when (error.code()) {
            401 -> FailureCategory.AUTH_REQUIRED
            403 -> FailureCategory.PERMISSION_DENIED
            409, 412 -> FailureCategory.CONFLICT
            429 -> FailureCategory.RATE_LIMITED
            in 500..599 -> FailureCategory.SERVER_UNAVAILABLE
            else -> FailureCategory.UNKNOWN
        }

        is IOException ->
            FailureCategory.NETWORK_DISCONNECTED

        else -> FailureCategory.UNKNOWN
    }

suspend fun executeSyncWithSafeDiagnostics(
    sink: SafeDiagnosticSink,
    operation: suspend () -> Unit
): Boolean {
    return try {
        operation()
        true
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (error: Exception) {
        val category = classifySyncFailure(error)

        val httpCode = (error as? HttpException)?.code()
        sink.record(
            SafeDiagnostic(
                event = DiagnosticEvent.OUTBOX_SEND_FAILED,
                failure = category,
                httpGroup = classifyHttpStatus(httpCode),
                canRetry = when (category) {
                    FailureCategory.NETWORK_TIMEOUT,
                    FailureCategory.NETWORK_DISCONNECTED,
                    FailureCategory.SERVER_UNAVAILABLE,
                    FailureCategory.RATE_LIMITED -> true
                    else -> false
                }
            )
        )
        false
    }
}
```

**Giới hạn nghiệp vụ:** hàm minh họa chỉ kiểm đường chẩn đoán và trả `Boolean`; **không phải OutboxProcessor hoàn chỉnh**. Với timeout, server có thể đã xử lý request. Mã sync thật còn phải giữ `commandId`, trạng thái Room, idempotency key, phân biệt `RECONCILE` và chỉ đánh dấu `DONE` sau ACK. `false` không được tự động biến note thành `SYNCED` hoặc xóa hàng đợi.

### Không ghi HTTP response body từ lỗi

Sai:

```kotlin
val rawError = response.errorBody()?.string()
Log.e("API", rawError ?: "unknown")
```

Response lỗi có thể chứa thông tin người dùng, token từ proxy hoặc payload phản chiếu. Khi xử lý API error, chỉ parse **các mã lỗi được allowlist và validate** để chọn UI/logic. Không in body thô, kể cả khi server trả 500 hay 422.

### Không nuốt cancellation

Nếu coroutine bị hủy do ViewModel rời màn hoặc WorkManager dừng, ném lại `CancellationException`. Không coi cancellation là network error rồi enqueue retry lặp lại không giới hạn.

## 8. HTTP interceptors: HEADERS và BODY đều có nguy cơ

OkHttp `HttpLoggingInterceptor` rất hữu ích khi phát triển, nhưng các mức logging có ý nghĩa:

| Mức | Có thể ghi | Rủi ro |
| --- | --- | --- |
| `NONE` | Không ghi HTTP request/response qua interceptor này | Phù hợp mặc định |
| `BASIC` | Method, URL, status, thời gian | URL path/query có thể chứa ID/token |
| `HEADERS` | Header request/response | Authorization, Cookie, Set-Cookie, header tùy chỉnh |
| `BODY` | Header và payload | Ghi thẳng title/body N01, outbox JSON và response nhạy cảm |

### Cấu hình mặc định an toàn

```kotlin
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor

fun buildNotebookHttpClient(): OkHttpClient {
    val httpLogger = HttpLoggingInterceptor()

    // Mặc định không cho raw HTTP vào Logcat.
    httpLogger.level = HttpLoggingInterceptor.Level.NONE

    return OkHttpClient.Builder()
        .addInterceptor(httpLogger)
        .build()
}
```

**Nếu không cần thư viện logging, có thể không cài interceptor.** Đoạn code dùng `okhttp3:logging-interceptor` theo version dự án; không đồng nghĩa OkHttp mặc định log BODY.

### Vì sao `redactHeader("Authorization")` chưa đủ?

Nếu bật BODY, credential có thể nằm trong JSON body, query, redirect URL, `Cookie` hoặc custom header không được liệt kê. Một header được che không giải quyết toàn bộ bề mặt rò rỉ.

### Có được bật BODY khi `BuildConfig.DEBUG`?

Debug build không mặc nhiên chỉ có dữ liệu giả. Nhân viên có thể đăng nhập tài khoản thật trên bản debug, hoặc CI thu log tự động. Với dữ liệu người dùng, **tránh BODY logging cả trong debug**; nếu thực sự cần phân tích raw traffic, dùng môi trường test với dữ liệu tổng hợp, quyền truy cập giới hạn và thời gian lưu rõ.

**Đặc biệt:** không in `request.url` đầy đủ khi URL chứa `access_token`, mã khôi phục, email hoặc nội dung tìm kiếm trong query. Log method + tên endpoint **cố định từ enum** và nhóm status sẽ ít rủi ro hơn.

## 9. Lỗi cho người dùng: thông báo an toàn và có hành động

UI nên nói **điều gì xảy ra và người dùng có thể làm gì**, không phơi thông tin hệ thống.

| Lỗi thực | Thông điệp an toàn | Hành động phù hợp |
| --- | --- | --- |
| Timeout/không có mạng | “Đã lưu trên thiết bị. Sẽ thử đồng bộ khi có kết nối.” | Giữ bản sửa, retry theo policy |
| 401 phiên hết hạn | “Phiên đăng nhập cần được xác thực lại.” | Mở luồng đăng nhập |
| 403 không có quyền | “Tài khoản này không có quyền thực hiện thao tác.” | Chọn tài khoản đúng/liên hệ hỗ trợ |
| 409/412 conflict | “Ghi chú có thay đổi từ nơi khác. Hãy đối chiếu.” | Mở màn giải quyết xung đột |
| 429 | “Máy chủ đang giới hạn yêu cầu. Sẽ thử lại sau.” | Backoff, không spam |
| 503 | “Máy chủ tạm thời không khả dụng.” | Giữ dữ liệu local |
| Room ghi thất bại | “Không lưu được trên thiết bị. Hãy giữ nội dung và thử lại.” | Giữ form/draft, kiểm dung lượng |
| Tệp đính kèm mất quyền URI | “Không thể truy cập tệp. Vui lòng chọn lại.” | Mở SAF/Photo Picker qua hành động |
| Lỗi bất ngờ | “Có sự cố. Vui lòng thử lại.” | Retry an toàn và mã hỗ trợ không nhạy cảm |

**Không hiển thị:** database path, API host nội bộ, raw stack trace, JWT, request body, SQL query kèm bind values hay `error.message` từ server chưa được kiểm duyệt.

### Mô hình lỗi dành riêng cho UI

```kotlin
sealed interface NoteUiError {
    data object OfflineQueued : NoteUiError
    data object ReauthenticationRequired : NoteUiError
    data object ConflictNeedsReview : NoteUiError
    data object StorageWriteFailed : NoteUiError
    data object Unexpected : NoteUiError
}

fun mapToUiError(category: FailureCategory): NoteUiError =
    when (category) {
        FailureCategory.NETWORK_TIMEOUT,
        FailureCategory.NETWORK_DISCONNECTED,
        FailureCategory.SERVER_UNAVAILABLE,
        FailureCategory.RATE_LIMITED -> NoteUiError.OfflineQueued

        FailureCategory.AUTH_REQUIRED ->
            NoteUiError.ReauthenticationRequired

        FailureCategory.CONFLICT ->
            NoteUiError.ConflictNeedsReview

        FailureCategory.LOCAL_STORAGE ->
            NoteUiError.StorageWriteFailed

        else -> NoteUiError.Unexpected
    }
```

Ở ứng dụng thật, `FailureCategory.PERMISSION_DENIED` cần nhánh thông báo quyền riêng; việc gộp vào `Unexpected` ở mapper tối giản **chỉ** có mục đích minh họa biên an toàn, không phải UX hoàn chỉnh. Mã lỗi hoặc thông điệp không được tự do lấy từ API response.

## 10. Compose hiển thị lỗi từ loại đã kiểm soát

```kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NoteSyncErrorMessage(
    error: NoteUiError,
    onSignIn: () -> Unit,
    onResolveConflict: () -> Unit
) {
    when (error) {
        NoteUiError.OfflineQueued ->
            Text("Đã lưu trên thiết bị. Đang chờ đồng bộ.")

        NoteUiError.ReauthenticationRequired -> {
            Text("Phiên đăng nhập cần xác thực lại.")
            Button(onClick = onSignIn) {
                Text("Đăng nhập")
            }
        }

        NoteUiError.ConflictNeedsReview -> {
            Text("Ghi chú có thay đổi từ nơi khác.")
            Button(onClick = onResolveConflict) {
                Text("Đối chiếu")
            }
        }

        NoteUiError.StorageWriteFailed ->
            Text("Không lưu được trên thiết bị. Hãy thử lại.")

        NoteUiError.Unexpected ->
            Text("Đã xảy ra sự cố. Vui lòng thử lại.")
    }
}
```

**Lưu ý triển khai:**

- Các chuỗi hiển thị là mẫu; bản phát hành dùng `stringResource()` và resource phù hợp localization/accessibility.
- Không in `exception.message` vào `Text()`, `Snackbar` hay `AlertDialog`.
- Các nút là callback có hành động thật từ ViewModel/Nav, không phải decor.
- Việc UI hiện `OfflineQueued` không có nghĩa Room đã commit nếu lỗi xảy ra trước local save. Repository phải cung cấp kết quả **đã lưu local** riêng với **lỗi đồng bộ server** để không thông báo sai.
- Nếu cần mã hỗ trợ, dùng **mã lỗi nội bộ ngắn được tạo kiểm soát**, có thời hạn/giá trị tra cứu phù hợp, không đưa token hoặc chuỗi raw từ server.

## 11. Crash reporter và analytics: phát hiện sự cố không cần nội dung N01

Crash SDK có thể thu stack trace, breadcrumbs, custom keys và thông tin thiết bị theo cấu hình. Tầng ứng dụng cần phân biệt:

- **Lỗi dự kiến:** HTTP 401/412, mất mạng, provider không mở URI. Thường chỉ cần event/status an toàn, **không gửi exception thô**.
- **Crash bất ngờ:** có thể cần stack trace phục vụ sửa bug, nhưng cần audit SDK, cấu hình privacy, collection, quyền truy cập dashboard, retention và các trường trong message.
- **Analytics hành vi:** nên ghi event **tổng hợp** như người dùng đã thử save/sync, không ghi title/body, email hoặc account ID bền nếu không cần.

### Một event analytics có schema giới hạn

```kotlin
enum class NotebookMetric {
    NOTE_SAVED_LOCALLY,
    SYNC_ATTEMPTED,
    SYNC_CONFLICT,
    SYNC_RETRY_SCHEDULED,
    SIGN_IN_REQUIRED
}

interface NotebookAnalytics {
    fun count(event: NotebookMetric)
}

fun recordSafeSyncMetric(
    analytics: NotebookAnalytics,
    category: FailureCategory
) {
    val metric = when (category) {
        FailureCategory.CONFLICT ->
            NotebookMetric.SYNC_CONFLICT
        FailureCategory.AUTH_REQUIRED ->
            NotebookMetric.SIGN_IN_REQUIRED
        else -> NotebookMetric.SYNC_RETRY_SCHEDULED
    }
    analytics.count(metric)
}
```

Ví dụ không có `setUserId(email)`, `setCustomKey("noteTitle", note.title)`, `logEvent("search", query=...)` hay `recordException(IOException(rawResponse))`.

**Cần lưu ý:** event không chứa PII trong code của bạn vẫn có thể đi kèm device identifiers/IP do SDK hoặc nhà cung cấp xử lý. Phải đọc chính sách SDK, cấu hình thu thập/consent, kiểm retention và quyền truy cập; không tuyên bố một enum event khiến toàn bộ telemetry trở thành vô danh.

### Khi user chủ động gửi báo lỗi

Nếu có nút “Gửi báo cáo sự cố”, cho người dùng biết **loại dữ liệu sẽ được gửi**, có lựa chọn xem/xóa thông tin nhạy cảm và không tự động đính kèm Room DB, outbox JSON, file đính kèm hoặc bản log chưa được rà soát. Khi sao chép log vào clipboard hoặc email, dữ liệu có thể rời khỏi vùng app riêng tư.

## 12. WorkManager: InputData, progress và output cũng là dữ liệu cần bảo vệ

WorkManager được dùng để gửi outbox khi mất mạng rồi kết nối lại. **Dữ liệu của WorkManager được lưu trong storage nội bộ của chính WorkManager**, không phải một nơi có thể tùy tiện gửi bí mật vào đó.

### Sai: đưa raw payload hoặc token qua WorkData

```kotlin
import androidx.work.workDataOf

val unsafeInput = workDataOf(
    "accessToken" to token,
    "noteBody" to note.body,
    "outboxJson" to command.payloadJson
)
```

Rủi ro:

- Thông tin bí mật/riêng tư xuất hiện trong **một bản sao bổ sung** ngoài Room đã được thiết kế để quản lý.
- Debug tools, diagnostics hoặc bản sao lưu có thể xử lý database WorkManager theo các cơ chế riêng.
- Worker input có giới hạn kích thước, không dành cho note body hay tệp đính kèm.
- Token được truyền vào lúc enqueue có thể **hết hạn hoặc thuộc account đã đăng xuất** khi Worker thực sự chạy.

### Đúng: chỉ truyền định danh công việc cần thiết

```kotlin
import androidx.work.Data
import androidx.work.workDataOf

fun syncInputData(queueOwnerKey: String): Data =
    workDataOf(
        "queueOwnerKey" to queueOwnerKey
    )
```

`queueOwnerKey` ở đây là một khóa tra cứu có phạm vi và độ nhạy đã được đánh giá, **không phải access token**. Trong hệ thống thật, dùng một `workId` hoặc ID queue ngẫu nhiên không tiết lộ danh tính nếu có thể, rồi Repository xác định account được phép từ Room.

Worker khi chạy:

1. Tra metadata Room bằng ID công việc.
2. Xác định owner thật của command.
3. Lấy phiên/token hợp lệ cho **đúng owner** từ SessionRepository.
4. Kiểm quyền/trạng thái dữ liệu, đọc payload từ Room.
5. Gửi request với idempotency key ổn định.
6. Ghi kết quả dưới dạng **mã trạng thái có kiểm soát**; không trả raw response trong `Result.failure(Data)` hoặc `setProgress(Data)`.

**Lưu ý:** ID ổn định vẫn có thể là dữ liệu liên kết người dùng. Nếu không cần identifier trong telemetry, đừng đưa nó vào logger chỉ vì Worker cần dùng nội bộ.

### Worker tags và unique work names

Không đặt tên work như:

```text
upload-john@example.com-private-note-title
```

Có thể dùng một tên kỹ thuật không chứa email/title, ví dụ `outbox-sync-` kèm một ID ngẫu nhiên ổn định để phân tách queue. Work names/tags là metadata hữu ích cho debug, nhưng **không phải nơi cất thông tin người dùng**.

## 13. Room và DataStore: giữ thông tin đúng chỗ, không log query bind values

Room là nơi hợp lý để lưu ghi chú ngoại tuyến, bản nháp, metadata và outbox. **Đã nằm trong Room không có nghĩa dữ liệu có thể ghi ra log**.

### Tránh các cách debug nguy hiểm

```kotlin
// Sai: biến toàn bộ nội dung người dùng thành một log.
Log.d("Notes", "Saving entity: " + note.toString())

// Sai: in nguyên command có thể chứa body N01.
Log.d("Outbox", "Sending: " + command.payloadJson)

// Sai: exception SQL có thể đưa giá trị bind hoặc dữ liệu
// input vào log tùy tầng xử lý.
Log.e("Room", "Query failed: " + error.message)
```

Đặc biệt kiểm tra:

- `RoomDatabase.QueryCallback` nếu app bật ghi query và tham số bind.
- SQLite/Room tracing, ORM logging hoặc thư viện debug database.
- Unit tests dùng `println(note)` để debug; CI logs vẫn là nơi có thể bị lưu/chia sẻ.
- `toString()` tự sinh của Kotlin `data class` có thể in toàn bộ `title/body`.
- Các SDK “debug support” tự động chụp state hoặc dump SQLite.

### Ghi metadata trạng thái lỗi, không lưu raw error vào Room

Hàng outbox cần trạng thái bền như `PENDING`, `SENDING`, `RECONCILE`, `CONFLICT`; khi lỗi cần ghi mã an toàn:

```kotlin
enum class OutboxErrorCode {
    NONE,
    AUTH_REQUIRED,
    SERVER_UNAVAILABLE,
    VERSION_CONFLICT,
    RATE_LIMITED,
    UNKNOWN
}

data class OutboxErrorInfo(
    val code: OutboxErrorCode,
    val retryable: Boolean,
    val attemptCount: Int
)
```

**Không ghi** `lastError = exception.toString()` hoặc `lastError = response.errorBody().string()` thành một cột persisted vô hạn. Cột `lastErrorCode` có controlled vocabulary sẽ dễ sửa UI, truy vấn và audit hơn.

### DataStore không phải công cụ mã hóa mặc định

Preferences/Proto DataStore giúp lưu cấu hình bền vững, **không tự động mã hóa dữ liệu**. Nó phù hợp với tùy chọn không nhạy cảm như `syncOnUnmeteredOnly`, không phù hợp để nhét raw refresh token rồi coi là bảo mật.

Nếu session phải được giữ qua process death, dùng cơ chế lưu trữ **đã được thiết kế mã hóa và quản lý khóa** theo threat model, hoặc mô hình session/cookie an toàn tương ứng. Việc lựa chọn không thể chỉ dựa trên “file nằm trong sandbox”.

## 14. Token, credential và khóa: đừng xem mã hóa là thay thế cho giới hạn thu thập

Nguyên tắc lưu session:

- Password/passkey private key: để credential provider quản lý; ứng dụng không tự ghi chúng vào Room/DataStore/log.
- Access token: ưu tiên vòng đời ngắn, chỉ trong RAM nếu đủ nhu cầu; nếu persist, bảo vệ và quản lý expiry.
- Refresh token: nếu cần persist, lưu trong khu vực có **mã hóa đáng tin** và quy tắc revoke/rotation, không plaintext.
- Chìa khóa mã hóa: dùng khả năng bảo vệ khóa của Android như **Android Keystore** khi thích hợp; không hardcode key trong APK.
- Không gửi key/token trong intent extras, deep link, WorkData, crash report, analytics hoặc `SavedStateHandle`.
- Sau logout, vô hiệu hóa phiên cục bộ; nếu sản phẩm yêu cầu thu hồi server, thực hiện theo hợp đồng và ghi nhận trường hợp offline chưa revoke được.

### Tại sao mã hóa local có thể gây vấn đề khi restore?

Android Keystore keys thường gắn với thiết bị/môi trường bảo mật; không thể coi key đó sẽ được chuyển qua cloud backup cùng ciphertext.

Nếu bản sao lưu chứa file **đã mã hóa bằng key chỉ có trên thiết bị cũ** nhưng thiết bị mới không có key, restore có thể tạo file **không giải mã được**. Đây là rủi ro vừa bảo mật vừa toàn vẹn dữ liệu.

Do đó **không** thiết kế “backup ciphertext + tự dùng Keystore key cũ trên máy mới” nếu không có cơ chế khôi phục khóa được kiểm chứng. Với local session/token, thường tốt hơn **không backup**, rồi yêu cầu người dùng đăng nhập lại. Với note quan trọng cần backup, cần thiết kế đồng bộ server hoặc mã hóa dữ liệu với **key recovery model riêng**, có auth, policy và kiểm thử.

### Đừng invent encryption scheme

Tự thiết kế `AES(password)` từ một mật khẩu ngắn rồi coi như an toàn là lỗi phổ biến. Nếu cần mã hóa nội dung, sử dụng thư viện/kiến trúc được kiểm chứng, thuật toán AEAD với nonce/key management hợp lệ và kế hoạch khôi phục/mất khóa. Một bài về logging không thể thay thế security review cho toàn bộ encryption architecture.

## 15. Tệp đính kèm, URI, tên file và thumbnail cũng là dữ liệu riêng tư

Một file đính kèm có thể chứa nội dung nhạy cảm ngay cả khi tên được đổi thành UUID. Metadata cũng có thể tiết lộ thông tin:

- `DISPLAY_NAME` của provider: `hospital_visit.pdf`.
- URI tài liệu: `content://.../document/...`.
- EXIF hoặc metadata ảnh: vị trí, thời điểm, thông tin thiết bị.
- Thumbnail cache: một bản ảnh nhỏ có thể vẫn thấy nội dung, dù file gốc không còn.
- File tạm `.part` trong quá trình upload/import.
- Exception path hoặc lỗi decode có kèm tên file.

### Các nguyên tắc thực hành

1. Dùng **app-private storage** cho file cần tồn tại offline, hoặc một `content://` URI với quyền phù hợp nếu cố ý giữ liên kết ngoài.
2. Đừng ghi nguyên URI, file path, `DISPLAY_NAME` hay EXIF vào telemetry.
3. Chỉ tạo tên file do app sinh; không dùng tên từ provider trực tiếp làm đường dẫn filesystem.
4. Đặt chính sách riêng cho cache, file tạm, file đã upload và orphan file sau crash.
5. Không coi cacheDir là nơi lưu duy nhất cho tệp chưa đồng bộ.
6. Khi chia sẻ tệp, dùng `FileProvider` và grant hẹp; không dùng Intent chứa token hoặc để lộ đường dẫn private.
7. Chỉ xóa bản local khi nghiệp vụ cho phép, không tự xóa vì upload timeout hoặc mất quyền URI.
8. Xem lại ảnh preview, notification và màn Recents để tránh hiển thị thumbnail nhạy cảm ngoài ý định.

**Không đưa attachment bytes vào WorkManager input, báo lỗi hoặc form hỗ trợ theo mặc định.** Khi người dùng chủ động gửi file cho hỗ trợ, phải là một luồng xuất dữ liệu có cảnh báo/phạm vi rõ.

## 16. Android backup có thể lấy những gì?

Khi backup được bật theo cấu hình và điều kiện nền tảng, hệ thống Android có thể sao lưu một số dữ liệu **app-private** để giúp người dùng chuyển thiết bị hoặc khôi phục app. Các cơ chế khác nhau theo **phiên bản Android, target SDK, loại backup, OEM và chính sách thiết bị**.

Những nơi cần đánh giá:

| Vị trí dữ liệu | Ví dụ trong ứng dụng | Cần kiểm chính sách backup? |
| --- | --- | --- |
| `databases/` | `notebook.db`, các file phụ `-wal`, `-shm` | **Có** |
| `files/` | Tệp đính kèm, export, file DataStore | **Có** |
| `shared_prefs/` | Cài đặt và phiên legacy | **Có** |
| `cacheDir` | Cache ảnh/thumbnails | Không dùng làm storage bền; vẫn kiểm bản sao phát sinh khác |
| `noBackupFilesDir` | Dữ liệu app không muốn Auto Backup thông thường lấy | Dùng đúng ngữ nghĩa và vẫn kiểm đường export khác |
| WorkManager internal database | Work requests/input/output/progress | Không cho rằng không có metadata nhạy cảm chỉ vì thuộc thư viện |
| Server | Đồng bộ ghi chú trên backend | **Không phải** Android Auto Backup; chính sách server riêng |

### Tại sao “tệp nằm trong sandbox” chưa đủ?

Android sandbox hạn chế các ứng dụng khác truy cập trực tiếp dữ liệu app thông thường. **Backup/transfer là một luồng có quyền cao hơn**, do hệ thống thực hiện theo policy. Vì vậy một file private có thể được sao lưu nếu cấu hình cho phép.

### Những file thường không nằm trong Auto Backup mặc định

Những vùng dành cho cache và `noBackupFilesDir` được thiết kế để không tham gia Auto Backup thông thường. Tuy nhiên không nên dựa vào một câu tổng quát để khẳng định **mọi cơ chế chuyển thiết bị/OEM/ứng dụng bên ngoài** đều bỏ qua file đó. Cần kiểm cấu hình và thiết bị mục tiêu.

### Backup không đồng nghĩa đồng bộ

Một file Room được backup có thể chứa:

- Note đã SYNCED.
- Draft chưa lưu thành note chính.
- Outbox PENDING.
- Command SENDING/RECONCILE chưa rõ server đã xử lý.
- Session đã hết hạn.
- URI chỉ hợp lệ với quyền của thiết bị cũ.

Sau restore, **không được tự đánh dấu mọi lệnh DONE hay mọi token hợp lệ**. Quy trình khôi phục phải xử lý trạng thái nghiệp vụ, auth và quyền URI.

## 17. Quyết định chính sách backup trước khi cấu hình XML

Có hai chiến lược lớn; chúng giải quyết các mục tiêu khác nhau.

### Phương án A — không đưa dữ liệu nhạy cảm vào backup hệ thống

Phù hợp khi backend đã là nơi lưu trữ được xác nhận cho phần lớn ghi chú và chính sách bảo mật cần tránh chuyển database/token qua cơ chế backup.

**Ưu điểm:** giảm việc sao chép dữ liệu nhạy cảm vào một luồng phụ.

**Nhược điểm quan trọng:** **bản nháp và lệnh ngoại tuyến chưa đồng bộ có thể mất** nếu thiết bị hỏng/mất hoặc người dùng gỡ app trước khi dữ liệu đến server. UI phải nói rõ giới hạn, không hứa dữ liệu được bảo toàn ngoài thiết bị.

### Phương án B — backup có chọn lọc và được bảo vệ

Phù hợp khi sản phẩm cần khôi phục cả bản nháp/ghi chú chưa đồng bộ.

Các điều kiện tối thiểu:

- Xác định **dữ liệu nào** được phép backup, dữ liệu nào luôn loại trừ.
- Có cơ chế mã hóa và khôi phục khóa phù hợp với thiết bị mới.
- Không backup token như một phiên chắc chắn còn hợp lệ.
- Có kiểm tra owner/account sau restore.
- Có cơ chế idempotency/đối soát outbox, tránh gửi trùng.
- Có hướng dẫn/đồng thuận và retention theo chính sách sản phẩm.
- Có test đường backup và restore thật.

**Không chọn phương án “backup toàn bộ rồi xóa token sau restore” một cách hời hợt**, vì dữ liệu đã nằm trong bản backup trước khi app có cơ hội xóa và có thể không được xử lý đúng nếu app crash.

### Bảng quyết định ví dụ

| Dữ liệu | Mặc định gợi ý cho sổ tay có server sync | Lý do |
| --- | --- | --- |
| Access/refresh token | **Không backup** | Phiên/khóa bảo vệ thường không nên chuyển giữa thiết bị |
| Password hoặc passkey private key tự lưu | **Không bao giờ tạo bản sao app** | Thuộc credential provider |
| Room note cache đã sync | Cân nhắc **loại trừ**, tải lại sau auth | Giảm bản sao không cần thiết |
| Room draft chưa sync | Cần **quyết định sản phẩm** | Loại trừ có thể làm mất bản duy nhất |
| Room outbox chưa ACK | Cần **quyết định sản phẩm** | Khôi phục phải xử lý retry/idempotency |
| Ảnh đã upload server | Có thể tải lại sau auth | Không cần copy trùng mặc định |
| Ảnh chỉ còn local, chưa upload | Cần backup bảo vệ hoặc cảnh báo rủi ro | Có thể là dữ liệu duy nhất |
| Tùy chọn giao diện không nhạy cảm | Có thể backup | Rủi ro thấp hơn, vẫn xem SDK/settings |

## 18. Manifest: kết nối quy tắc backup của Android

Ví dụ ứng dụng **cho phép backup có chọn lọc**:

```xml
<application
    android:name=".NotebookApplication"
    android:allowBackup="true"
    android:fullBackupContent="@xml/backup_rules"
    android:dataExtractionRules="@xml/data_extraction_rules"
    android:label="@string/app_name">
    <!-- Activity, provider và thành phần khác của ứng dụng -->
</application>
```

Các attribute trong ví dụ được khai báo ở AndroidManifest với namespace `xmlns:android="http://schemas.android.com/apk/res/android"` trong phần tử gốc `manifest`. Tên `@xml/...` phải tồn tại đúng trong dự án.

**Đây là ví dụ cấu hình**, không phải chỉ dẫn luôn bật backup. Khi yêu cầu là không backup bất kỳ dữ liệu app nào qua cơ chế hỗ trợ, có thể cân nhắc `android:allowBackup="false"` cùng cấu hình/thử nghiệm chuyển thiết bị phù hợp. **Trên một số thiết bị và phiên bản Android, việc tắt cloud backup bằng `allowBackup=false` có thể không tự loại trừ mọi đường device-to-device transfer**; đừng dùng một flag làm lời cam kết bảo mật tuyệt đối nếu chưa kiểm chứng.

### Cần hai tài nguyên XML khác nhau

- `android:fullBackupContent` trỏ tới **`res/xml/backup_rules.xml`**, dùng cho quy tắc full backup ở các phiên bản Android cũ hơn trong phạm vi áp dụng.
- `android:dataExtractionRules` trỏ tới **`res/xml/data_extraction_rules.xml`**, dùng cho cơ chế cloud backup/device transfer trên Android 12+ theo target SDK và chính sách nền tảng.

**Không chỉ cấu hình một file rồi suy ra nó áp dụng đồng nhất trên mọi Android API.** Hãy kiểm phạm vi phiên bản/target và behavior thiết bị khi phát hành.

## 19. Full backup rules cho thiết bị cũ hơn: loại trừ dữ liệu thật

Ví dụ cấu hình `res/xml/backup_rules.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <exclude domain="database" path="notebook.db" />
    <exclude domain="database" path="notebook.db-wal" />
    <exclude domain="database" path="notebook.db-shm" />

    <exclude
        domain="sharedpref"
        path="legacy_auth_session.xml" />

    <exclude
        domain="file"
        path="datastore/session.preferences_pb" />

    <exclude
        domain="file"
        path="attachments/" />
</full-backup-content>
```

### Ý nghĩa

- `domain="database"` áp dụng đường dẫn tương đối trong thư mục database của app.
- `domain="sharedpref"` áp dụng trong thư mục SharedPreferences.
- `domain="file"` áp dụng trong vùng file app tương ứng.
- `path="attachments/"` minh họa loại trừ thư mục chứa bản sao nội dung đính kèm.
- `datastore/session.preferences_pb` giả định tên file DataStore của app ở `files/datastore/`. Phải kiểm đường dẫn thực của DataStore/Proto và mã hóa session đang dùng.
- Các file `-wal`/`-shm` được liệt kê để nhắc xem cả dữ liệu SQLite phụ; quy tắc cụ thể cần được kiểm với cơ chế backup/SQLite và tên database thực tế.

**Điểm nguy hiểm:** các luật trên **loại trừ toàn bộ notebook.db** — tức cả draft/outbox chưa đồng bộ. Điều này giảm rò rỉ qua backup nhưng **không bảo vệ dữ liệu chưa gửi nếu thiết bị mất**. Nếu sản phẩm phải khôi phục draft offline, không được chép nguyên XML này rồi quảng cáo “không mất dữ liệu”; hãy xây một phương án backup được bảo vệ riêng.

### Không coi file XML ví dụ là allowlist đầy đủ

Khi `allowBackup=true`, các file khác không bị exclude có thể vẫn nằm trong phạm vi sao lưu tùy luật và nền tảng. Với mục tiêu backup **chỉ một vài cài đặt an toàn**, cần cấu hình rõ tập được include hoặc thiết kế backup exporter có kiểm soát, không dựa vào việc nhớ hết tên file có thể xuất hiện sau khi cập nhật thư viện.

## 20. Data extraction rules trên Android 12+: cloud và device transfer

Ví dụ `res/xml/data_extraction_rules.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <exclude domain="database" path="notebook.db" />
        <exclude domain="database" path="notebook.db-wal" />
        <exclude domain="database" path="notebook.db-shm" />
        <exclude
            domain="sharedpref"
            path="legacy_auth_session.xml" />
        <exclude
            domain="file"
            path="datastore/session.preferences_pb" />
        <exclude domain="file" path="attachments/" />
    </cloud-backup>

    <device-transfer>
        <exclude domain="database" path="notebook.db" />
        <exclude domain="database" path="notebook.db-wal" />
        <exclude domain="database" path="notebook.db-shm" />
        <exclude
            domain="sharedpref"
            path="legacy_auth_session.xml" />
        <exclude
            domain="file"
            path="datastore/session.preferences_pb" />
        <exclude domain="file" path="attachments/" />
    </device-transfer>
</data-extraction-rules>
```

### Tại sao có hai nhánh?

**Cloud backup:** dữ liệu đi qua hệ thống sao lưu cloud của nền tảng theo điều kiện/cấu hình.

**Device transfer:** dữ liệu được chuyển giữa thiết bị theo cơ chế hỗ trợ. Một chính sách có thể cho phép transfer một loại dữ liệu nhưng không cho cloud backup, hoặc ngược lại.

Đối với dữ liệu sổ tay nhạy cảm, **đánh giá cả hai đường**. Nếu một nhánh không được khai báo đúng, không nên suy diễn rằng luật từ nhánh còn lại sẽ tự áp dụng.

### Cần xem lại khi đổi target SDK hoặc thư viện

Một app ban đầu dùng SharedPreferences rồi chuyển sang DataStore có thể để lại file auth legacy. Nếu XML chỉ exclude file mới, file cũ chứa token vẫn có thể nằm trong backup. Khi nâng app:

- Kiểm file legacy và migration.
- Kiểm tên Room DB và sidecar.
- Kiểm DataStore files trong `files/datastore/`.
- Kiểm thư viện mới tạo dữ liệu persisted nào.
- Kiểm cả cloud-backup và device-transfer.
- Kiểm chính sách khóa mã hóa và restore sau đổi thiết bị.

### Có nên dùng allowBackup=false và bỏ dataExtractionRules?

Phải quyết định theo mục tiêu. Một số đường chuyển thiết bị có hành vi tùy nền tảng/OEM. Nếu sản phẩm có yêu cầu bảo mật cao, nên cấu hình **loại trừ dữ liệu cụ thể** trong data extraction rules theo cách hỗ trợ, rồi xác minh trên các phiên bản/thiết bị đích — không chỉ dựa vào flag đơn lẻ.

## 21. noBackupFilesDir: nơi phù hợp cho dữ liệu không được tự sao lưu

Android cung cấp `Context.noBackupFilesDir` để đặt dữ liệu không thuộc Auto Backup thông thường, ví dụ file phiên/cache mã hóa đặc thù thiết bị theo thiết kế.

```kotlin
import android.content.Context
import java.io.File

fun sessionDataFile(context: Context): File {
    val folder = File(
        context.noBackupFilesDir,
        "session"
    )

    if (!folder.exists()) {
        check(folder.mkdirs()) {
            "Không tạo được thư mục phiên."
        }
    }

    return File(folder, "session.enc")
}
```

**Đây là ví dụ chọn đường dẫn**, không phải mã hóa. File có đuôi `.enc` **không tự trở thành encrypted**: lớp SessionStore phải thật sự mã hóa nội dung và xử lý khóa/biến cố lỗi. Không lưu refresh token plaintext rồi chỉ đổi tên file thành `session.enc`.

### Khi nào cần dùng noBackupFilesDir?

- Dữ liệu ràng buộc với khóa chỉ tồn tại trên thiết bị hiện tại.
- Phiên cần đăng nhập lại khi chuyển máy.
- Token/metadata không có ý nghĩa an toàn khi restore.
- Một cache nhạy cảm không cần khôi phục.

**Không đưa toàn bộ ghi chú chưa sync vào noBackupFilesDir như một giải pháp bảo mật không có đánh đổi.** Nó có thể khiến dữ liệu ngoại tuyến mất khi chuyển/mất thiết bị. Thay vào đó, xác định rõ chính sách bảo vệ và khôi phục dữ liệu người dùng.

### Tránh lưu một bản thừa

Nếu SessionStore đã ghi token tại một vị trí an toàn, kiểm xem có bản sao trong:

- DataStore legacy.
- SharedPreferences legacy.
- Room hoặc WorkManager Data.
- Crash custom key.
- Logcat.
- Backup từ phiên bản cũ.
- HTTP debug capture.

Dọn dữ liệu cũ cần migration rõ ràng và kiểm không xóa một bản người dùng cần phục hồi trước khi thành công.

## 22. Sau restore: xác thực lại trước khi mở dữ liệu riêng tư

Khôi phục tệp của ứng dụng **không đồng nghĩa khôi phục quyền đăng nhập**.

### Một quy trình mở ứng dụng sau khôi phục

```mermaid
flowchart TD
    RESTORE["Ứng dụng được cài/khôi phục trên thiết bị"] --> SESSION{"Có phiên hợp lệ<br/>và đọc được an toàn?"}
    SESSION -->|"Không"| LOGIN["Yêu cầu đăng nhập backend"]
    SESSION -->|"Có, theo policy"| CHECK["Xác minh account scope và version dữ liệu"]
    LOGIN --> CHECK
    CHECK --> DATA{"Local Room đã được restore?"}
    DATA -->|"Không"| DOWNLOAD["Tải dữ liệu server đã xác nhận"]
    DATA -->|"Có"| OWNER["Đối chiếu owner của notes/drafts/outbox"]
    OWNER --> QUEUE{"Có command chưa được ACK?"}
    QUEUE -->|"Có"| RECON["Reconcile status/commandId trước khi gửi lại"]
    QUEUE -->|"Không"| HOME["Hiển thị sổ tay đúng account"]
    DOWNLOAD --> HOME
    RECON --> HOME
```

### Các trường hợp cần phân biệt

**1. Room không được backup:** sau khi đăng nhập A, tải lại những ghi chú **đã thực sự nằm trên server**. Nếu có bản nháp chỉ tồn tại ở thiết bị cũ, không hứa tải lại được.

**2. Room được backup có bảo vệ:** trước khi hiển thị N01, xác minh tài khoản hiện hành, owner của bản ghi, khóa giải mã và chính sách. Không tự mở ghi chú A cho B chỉ vì file database được khôi phục.

**3. Token hết hạn hoặc key Keystore không còn:** không tìm cách bỏ qua xác thực bằng cách đọc plaintext từ file backup. Cần reauthentication hoặc quy trình khôi phục khóa được thiết kế trước.

**4. Outbox được khôi phục:** command có thể đang `SENDING` lúc backup chụp. Server có thể đã nhận thao tác sau thời điểm đó. Không tự đổi tất cả sang PENDING rồi gửi với commandId mới; phải dùng idempotency key cũ hoặc đối soát `RECONCILE` theo hợp đồng.

**5. `content://` URI được khôi phục:** bản thân URI string không đảm bảo quyền SAF/Photo Picker tồn tại trên thiết bị mới. Thử mở stream với quyền thực tế; nếu thất bại, có đường **Chọn lại tệp** hoặc tải bản server đã xác nhận.

### Migration phiên bản trước và sau restore

Giả sử backup chứa database Room schema v2 nhưng app đang chạy v4. Cần đường migration `v2 → v4` giữ drafts, outbox và metadata quyền sở hữu, không dùng destructive fallback chỉ để app mở nhanh. Nếu dữ liệu bị mã hóa bằng key không có trên thiết bị mới, migration không tự giải quyết được bài toán giải mã.

## 23. Khôi phục dữ liệu chưa đồng bộ: câu chuyện quyền riêng tư và tính bền vững

Có một mâu thuẫn thật:

- **Không backup nội dung riêng tư:** giảm khả năng dữ liệu xuất hiện ở hệ thống lưu trữ ngoài thiết bị.
- **Không mất bản sửa offline:** cần ít nhất một bản sao đáng tin ngoài thiết bị nếu thiết bị hỏng/mất trước khi sync.

Không thể hứa đồng thời **“chưa gửi lên bất cứ nơi nào”** và **“thiết bị mất vẫn chắc chắn khôi phục được”** nếu không có phương tiện lưu trữ khác.

### Ba mô hình sản phẩm

| Mô hình | Quyền riêng tư | Khả năng khôi phục |
| --- | --- | --- |
| **Local-only, không backup** | Dữ liệu không tự rời thiết bị theo cơ chế ứng dụng | Có nguy cơ mất khi thiết bị không thể truy cập |
| **Server sync có auth** | Dữ liệu gửi đến backend theo hợp đồng và chính sách | Khôi phục những phần đã được server ACK; bản chưa gửi vẫn rủi ro |
| **Backup được mã hóa với key recovery** | Cần quản lý khóa/trust model và consent chặt | Có thể khôi phục dữ liệu được backup, bao gồm một số bản chưa sync |

**Bản mã hóa phía client gửi server không tự đồng nghĩa end-to-end encryption** nếu backend có key hoặc có đường đọc plaintext. Khi mô tả bảo mật cho người dùng, phải nói chính xác ai có thể giải mã và key được khôi phục ra sao.

### Người dùng cần thấy trạng thái nào?

- “Đã lưu trên thiết bị” — Room commit thành công.
- “Chờ đồng bộ” — outbox chưa được server ACK.
- “Đã đồng bộ” — backend xác nhận.
- “Đã sao lưu” — chỉ khi một **cơ chế backup riêng** thật sự xác nhận có bản backup hợp lệ, không suy ra từ `SYNCED` hoặc từ việc Android bật Auto Backup.
- “Bản nháp chỉ có trên thiết bị” — nếu chưa có bản sao khác.

Không dùng một biểu tượng check duy nhất để đại diện tất cả các mốc.

## 24. Hiển thị và chia sẻ có thể trở thành đường rò rỉ

Bài tập chủ yếu về log, lỗi và backup, nhưng UI cũng dễ vô tình lộ nội dung khi tương tác với Android:

### Notification

Sai:

```text
"Đồng bộ lỗi với ghi chú: Kế hoạch điều trị cá nhân - nội dung..."
```

An toàn hơn:

```text
"Một ghi chú chưa được đồng bộ. Mở ứng dụng để xem chi tiết."
```

Tùy mức nhạy cảm, dùng `NotificationCompat.VISIBILITY_PRIVATE` hoặc `VISIBILITY_SECRET` theo policy và kiểm các thiết bị/phiên bản. Android có thể hiển thị notification trên lock screen theo cài đặt người dùng; tránh đưa dữ liệu riêng tư vào cả title và nội dung.

### Màn hình Recents và screenshot

Với màn chứa nội dung đặc biệt nhạy cảm, có thể cân nhắc `WindowManager.LayoutParams.FLAG_SECURE` theo chính sách để hạn chế screenshot và hiển thị trong một số bề mặt không an toàn. Nhưng có đánh đổi UX/accessibility và **không phải biện pháp chống mọi kiểu chụp ảnh bằng thiết bị khác**.

Không bật `FLAG_SECURE` như lời giải duy nhất cho log/backup: nó không ngăn request body đi vào HTTP interceptor hoặc Room bị backup.

### Clipboard và share intent

Người dùng copy một đoạn ghi chú hoặc chia sẻ file là **hành động xuất dữ liệu có chủ đích**. Nhưng app không nên tự động đặt token, payload hay raw exception vào clipboard để debug. Cần hiển thị rõ nội dung sẽ chia sẻ và chỉ grant URI đúng phạm vi, không đính kèm database/raw logs ngoài ý định.

### Accessibility

Accessibility services có thể quan sát nội dung UI theo quyền người dùng. Đừng nhét credential nhạy cảm vào `contentDescription` hoặc accessibility label của nút chỉ để debug. Với password, dùng các component có semantics bảo vệ phù hợp.

## 25. Kiểm tra SDK, thư viện và pipeline bên ngoài ứng dụng

Một app có thể có nhiều nơi thu thập:

- Analytics SDK.
- Crash reporter.
- Performance monitoring.
- Session replay/heatmap.
- Logging/tracing interceptor.
- Thư viện network/DI/database debug.
- Công cụ customer support.
- CI logs và logcat khi chạy instrumentation test.

### Checklist audit SDK

**Thu thập:** SDK thu event nào, có tự chụp màn hình, tap, text field, URL, header, device identifier không?

**Chuyển dữ liệu:** dữ liệu gửi đến domain nào, có region/retention cần đáp ứng không?

**Quyền truy cập:** ai trong nhóm và nhà cung cấp có thể xem crash report hay log?

**Tắt/giới hạn:** có cách tắt collection, che trường nhạy cảm, ẩn màn hình ghi chú, bỏ session replay không?

**Consent:** người dùng được thông tin và có quyền lựa chọn phù hợp với sản phẩm/pháp luật áp dụng không?

**Xóa:** có cơ chế retention/deletion, và backup cũ chứa dữ liệu đã xóa sẽ xử lý thế nào?

### Chú ý HTTP debug giữa client và proxy

Một HTTPS debugging proxy được developer chủ động cấu hình trong môi trường test có thể giải mã request. Không chạy với token/ghi chú production nếu không có quy trình và sự cho phép tương ứng. Pinning/chứng chỉ, network security config và release config cần được review riêng; không tự cho rằng HTTPS làm mọi thiết bị debug/test hoàn toàn không thể xem dữ liệu.

### Chặn dữ liệu nhạy cảm từ đầu

Tốt hơn cố gắng scrub 1.000 sự kiện sau khi đã gửi, hãy **không cung cấp dữ liệu nhạy cảm cho SDK ngay từ đầu**. Ví dụ, thay `analytics.logEvent("note_saved", note.toBundle())` bằng một event enum không mang nội dung.

## 26. Unit test: bảo đảm đường chẩn đoán không chứa nội dung riêng tư

Bằng cách thiết kế logger chỉ nhận `SafeDiagnostic`, test có thể chứng minh đường do ứng dụng kiểm soát **không chuyển raw exception message** thành event.

### Fake sink

```kotlin
class CollectingDiagnosticSink : SafeDiagnosticSink {
    val events = mutableListOf<SafeDiagnostic>()

    override fun record(value: SafeDiagnostic) {
        events += value
    }
}
```

### Test khi lỗi timeout có message chứa dữ liệu giả

```kotlin
import java.net.SocketTimeoutException
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SafeDiagnosticTest {

    @Test
    fun timeoutDoesNotLeakExceptionMessage() = runBlocking {
        val fakeSecret = "test-only-secret-token"
        val fakeNote = "test-only-private-note-body"

        val sink = CollectingDiagnosticSink()
        val success = executeSyncWithSafeDiagnostics(sink) {
            throw SocketTimeoutException(
                "endpoint failed token=" + fakeSecret +
                    " body=" + fakeNote
            )
        }

        assertFalse(success)
        assertEquals(1, sink.events.size)
        assertEquals(
            FailureCategory.NETWORK_TIMEOUT,
            sink.events.single().failure
        )

        // Kiểm serialization được phép từ chính event model.
        val diagnosticText = sink.events.single().toString()
        assertFalse(diagnosticText.contains(fakeSecret))
        assertFalse(diagnosticText.contains(fakeNote))
        assertTrue(
            diagnosticText.contains("NETWORK_TIMEOUT")
        )
    }

    @Test
    fun httpStatusIsBucketedWithoutRequestBody() {
        assertEquals(
            HttpStatusGroup.CLIENT_4XX,
            classifyHttpStatus(412)
        )
        assertEquals(
            HttpStatusGroup.SERVER_5XX,
            classifyHttpStatus(503)
        )
        assertEquals(
            HttpStatusGroup.NONE,
            classifyHttpStatus(null)
        )
    }
}
```

**Phạm vi của test:** test xác minh object `SafeDiagnostic` và đường sink do chúng ta thiết kế. Nó **không tự chứng minh** rằng mọi SDK, exception handler, system log hoặc crash reporter khác đều không thu dữ liệu. Cần thêm kiểm thử tích hợp/đánh giá SDK.

### Một kiểm thử có giá trị: thất bại không đổi SYNCED

Ngoài việc redaction, khi `executeSyncWithSafeDiagnostics()` trả `false`, Repository/OutboxProcessor phải giữ command chưa ACK trong Room. Một hàm chỉ báo lỗi an toàn mà lại xóa outbox vẫn không đáp ứng mục tiêu ứng dụng offline.

## 27. Kiểm thử UI, WorkManager và lưu trữ bằng dữ liệu giả

### UI error test

Có thể kiểm `NoteSyncErrorMessage` với Compose UI test:

- Khi `FailureCategory.CONFLICT` được map, UI hiển thị nút **Đối chiếu**.
- Khi timeout, UI không in raw exception message.
- Khi 401, UI mở luồng xác thực lại; không hiển thị access token.
- Khi local write failed, UI không báo “Đã lưu trên thiết bị”.
- Khi source URI lỗi, thông báo không chứa URI đầy đủ.

**Test phải dùng dữ liệu tổng hợp**, không đưa nội dung người dùng thật vào golden screenshots hoặc test logs.

### WorkManager test

Với WorkManager testing và fake SessionRepository:

1. Enqueue work input chỉ chứa ID cần thiết.
2. Kiểm WorkData **không chứa** `accessToken`, `refreshToken` hoặc `payloadJson`.
3. Khi owner A nhưng session B đang active, Worker không được dùng token B.
4. Khi upload lỗi 503, metadata Room vẫn giữ bản sửa/payload theo cơ chế storage.
5. Kiểm output/progress Data không chứa raw HTTP error.
6. Khi một lượt Worker bị hủy, không tự log stack/request body để “giúp debug”.

### Kiểm Room/SQL debug

- Tìm các nơi gọi `setQueryCallback()`, SQL tracing hoặc custom DAO logging.
- Kiểm `data class.toString()` trên NoteEntity/OutboxCommandEntity không được đưa vào log.
- Kiểm crash metadata/custom keys không chứa SQL bind args.
- Kiểm câu lệnh xóa tài khoản không log body ghi chú hoặc hash của body.

### Kiểm ở tầng build

Một bước audit code (thực hiện bởi người phát triển hoặc CI theo quyền của dự án) có thể rà các mẫu đáng ngờ:

```text
Log.d(... note.toString())
Log.e(... exception.message)
println(... token)
HttpLoggingInterceptor.Level.BODY
crashReporter.setCustomKey("note_body", ...)
analytics.setUserId(email)
workDataOf("accessToken" to ...)
```

Đây là **mẫu gợi ý để rà soát**, không phải danh sách regex hoàn chỉnh hoặc bằng chứng mọi lỗi sẽ được phát hiện. Kết quả tìm kiếm cần được review thủ công, vì một số occurrence chỉ nằm trong test dùng dữ liệu giả hoặc tài liệu cảnh báo.

## 28. Kiểm thử backup/restore thật: không chỉ đọc XML

Cấu hình `res/xml` đúng cú pháp **chưa chứng minh** backup/transfer có behavior đúng trên mọi thiết bị.

### Ma trận cần kiểm

| Tình huống | Mục tiêu kiểm chứng |
| --- | --- |
| Thiết bị Android cũ thuộc phạm vi `fullBackupContent` | Rules loại trừ các file đã định |
| Android 12+ theo target hỗ trợ `dataExtractionRules` | Cloud và device-transfer áp dụng nhánh đúng |
| Bản debug và bản release | Tên file/package/signing/config không làm sai rule |
| Room `notebook.db` | Có/không được restore theo **quyết định sản phẩm** |
| SQLite WAL/SHM | Không tạo bản backup nhạy cảm ngoài dự kiến |
| DataStore file cũ và mới | Token legacy không xuất hiện trong restore trái policy |
| `noBackupFilesDir` | File trong đó không vô tình đến thiết bị mới qua đường backup đã kiểm |
| File đính kèm chỉ local | Quy tắc backup minh bạch, không hứa có bản copy nếu thực tế bị loại |
| Session từ thiết bị cũ | Không tự SignedIn nếu token/key không hợp lệ |
| Room được restore khi app đã nâng version | Migration thành công, không mất bản chưa đồng bộ |
| Outbox có SENDING/RECONCILE | Không gửi trùng thiếu idempotency |
| URI SAF/Photo Picker từ thiết bị cũ | Không giả định grant còn; yêu cầu chọn lại/tải lại hợp lệ |
| User A → B sau restore | Không hiển thị dữ liệu A cho B |

### Phương pháp kiểm thử

- Dùng **tài khoản và ghi chú thử**, không dùng note riêng tư của người thật.
- Cấu hình backup test ở môi trường phù hợp; thử một vòng sao lưu/khôi phục hoặc chuyển thiết bị theo quy trình hệ thống.
- Dùng công cụ Android/debug phù hợp để xác nhận **sự tồn tại và cách phục hồi** của các loại dữ liệu được phép kiểm. Không tự chia sẻ bản backup có plaintext nhạy cảm ra nơi công cộng.
- Ghi lại phiên bản Android, target SDK, kiểu backup/transfer, trạng thái đăng nhập và các file dự kiến có/không.
- Trên từng thiết bị mục tiêu, kiểm cả **kết quả cuối** và **trạng thái sau restore** của app. Không chỉ nhìn “backup succeeded” rồi suy ra thông tin đã được bảo vệ.
- Nếu behavior OEM khác tài liệu mong đợi, chọn cấu hình/giải pháp phù hợp threat model thay vì đưa ra cam kết không thể chứng minh.

### Nếu sử dụng adb/bmgr để test

Các công cụ `adb`/`bmgr` có thể hỗ trợ kiểm môi trường trên một số thiết bị, nhưng lệnh/transport/phương thức có thể khác theo OS và tình trạng thiết bị. Không coi một lệnh debug duy nhất là thử nghiệm thay thế cho **cloud restore** và **device-to-device transfer** thật. Với dữ liệu có bí mật, chỉ thao tác trong môi trường test được phép và kiểm cách công cụ tạo/giữ backup.

## 29. Xử lý sự cố khi phát hiện dữ liệu nhạy cảm đã vào log hoặc backup

Nếu phát hiện một phiên bản ứng dụng đã ghi token/ghi chú vào diagnostics, chỉ thêm `[REDACTED]` trong bản code tiếp theo **không xóa những bản đã gửi trước đó**.

Quy trình phản ứng nên gồm:

1. **Xác định nguồn:** logcat, HTTP interceptor, crash SDK, analytics, file export hay backup.
2. **Ngăn thu thập thêm:** tắt trường/SDK/gỡ code logging trong bản phát hành sửa, xử lý cấu hình từ xa nếu được hỗ trợ và an toàn.
3. **Đánh giá dữ liệu đã lộ:** loại dữ liệu, thời gian, số bản, ai có quyền truy cập, thời gian lưu.
4. **Với credential:** revoke/rotate token bị ảnh hưởng theo khả năng; không coi việc ẩn log mới giải quyết được token cũ đã lộ.
5. **Với note/draft:** ưu tiên bảo vệ quyền riêng tư của người dùng, kiểm các kênh export/analytics; không tự làm mất bản note chính khi dọn log.
6. **Dọn dữ liệu ở nơi đã thu:** áp dụng chức năng xóa/retention của công cụ và quy trình tổ chức theo pháp luật/chính sách áp dụng; lưu bằng chứng sự cố có kiểm soát.
7. **Khắc phục và kiểm thử:** thêm test ngăn regression vào CI, kiểm release build và chính sách backup.
8. **Thông tin cho bên liên quan/người dùng** khi nghĩa vụ sản phẩm/pháp lý đòi hỏi, bằng thông tin chính xác đã xác minh.

**Không gửi lại nguyên token/nội dung ghi chú trong ticket phân tích sự cố** để “chứng minh” rò rỉ. Dùng mẫu dữ liệu tổng hợp hoặc chỉ báo có kiểm soát.

## 30. Bài thực hành: kiểm soát dữ liệu N01 khi lỗi đồng bộ và khôi phục

### Dữ kiện bài toán

Ứng dụng sổ tay Android có hai tài khoản:

| Dữ kiện | Tài khoản A | Tài khoản B |
| --- | --- | --- |
| Note local | **N01:** “Kế hoạch điều trị cá nhân” | **N01:** “Lịch mua sắm” |
| Nội dung body | “Lịch hẹn và ghi chú của tôi…” | “Mua giấy, bút” |
| Outbox | 2 command chưa ACK | Không có |
| Session hiện tại | Token A hợp lệ ở đầu tình huống | Chưa đăng nhập |
| Attachment | Một PDF chỉ có trên thiết bị A | Không có |

Giả định:

- Room lưu note/draft/outbox trong `notebook.db`.
- File đính kèm local nằm trong `files/attachments/`.
- `SessionStore` lưu refresh token trong file **đã được mã hóa thật** dưới `noBackupFilesDir`; key gắn với thiết bị.
- Backup rules minh họa ở mục 19–20 **loại trừ Room và attachments**.
- Backend **chỉ** có những thao tác đã nhận ACK; 2 command A và PDF **chưa** được đồng bộ.
- Mọi tình huống **A–L độc lập**, không cộng dồn trạng thái giữa các câu trừ khi câu tự mô tả thêm.

### Câu A — HTTP 503 với request body chứa N01

Worker gửi nội dung N01 và nhận lỗi 503. Bạn có nên in `requestBody` để tìm nguyên nhân? Nên ghi diagnostic gì, và UI báo điều gì?

### Câu B — exception chứa token

`SocketTimeoutException.message` vô tình chứa access token. Có an toàn khi dùng `Log.e("Sync", exception.message)` hoặc gửi exception thô tới crash SDK không? Thay thế thế nào?

### Câu C — HTTP logging ở BODY

Một developer bật `HttpLoggingInterceptor.Level.BODY` trong build debug nhưng đăng nhập tài khoản thật. Rủi ro là gì? `redactHeader("Authorization")` đã đủ chưa?

### Câu D — báo lỗi UI

Backend trả JSON chứa `{"error":"Failed for <note-title>","debug":"..." }`. Có nên đưa `errorBody().string()` vào Snackbar không?

### Câu E — WorkManager InputData

Developer muốn truyền access token, `accountId` và `payloadJson` để Worker khỏi truy vấn Room. Những trường nào không nên truyền? Worker nên lấy token ở đâu và dựa trên owner nào?

### Câu F — backup bị loại trừ

User A mất điện thoại trước khi 2 outbox command và PDF được sync. Bản backup theo XML mục 19–20 có giúp lấy lại hai command và PDF không? App có nên tuyên bố “Tất cả dữ liệu đã sao lưu” không?

### Câu G — token sau chuyển thiết bị

Backup không có `noBackupFilesDir/session/session.enc`. App trên máy mới có được tự coi session A hợp lệ không? Cần làm gì?

### Câu H — Room backup nếu chính sách được đổi

Sản phẩm quyết định sao lưu Room để tránh mất draft. Nếu bản backup chứa lệnh `SENDING` và được restore trên máy mới, có được gửi lại ngay với commandId **mới** không?

### Câu I — DataStore

Một lựa chọn `syncOnUnmeteredOnly=true` và một `refreshToken` đều là String/Boolean có thể ghi Preferences DataStore. Có nên coi cả hai là dữ liệu bình thường và backup cùng nhau không?

### Câu J — URI sau restore

N01 có một `content://` URI nguồn được lưu trong Room. Khi chuyển thiết bị, app không còn quyền mở URI. Có thể coi file chắc chắn còn không? Nên xử lý thế nào?

### Câu K — đăng nhập B trên thiết bị cũ của A

Sau khi user A logout và B login, màn hình vẫn giữ ViewModel A trong back stack. Có thể cho B nhìn N01 của A chỉ vì Room vẫn có dữ liệu không?

### Câu L — người dùng gửi ticket hỗ trợ

User bấm “Báo lỗi”. App muốn tự động đính kèm database Room, logcat và một screenshot chứa body N01. Cách thiết kế nào phù hợp hơn?

### Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Không in body.** Ghi `OUTBOX_SEND_FAILED`, `SERVER_UNAVAILABLE`, `SERVER_5XX`, `canRetry=true`. UI giữ nội dung Room, thông báo server tạm lỗi/chờ đồng bộ. |
| **B** | **Không an toàn.** Exception message/stack có thể lộ bí mật. Ánh xạ timeout sang enum và dùng SafeDiagnostic không chứa raw Throwable. |
| **C** | Có thể log title/body/token/response của người dùng thật. Redact một header **không đủ**: body/query/custom header vẫn có thể rò rỉ. Giữ NONE hoặc chỉ dùng dữ liệu thử tổng hợp với kiểm soát chặt. |
| **D** | Không. Chỉ parse/ánh xạ mã lỗi được allowlist, UI hiện thông điệp cố định phù hợp và hành động phục hồi. |
| **E** | Không truyền token hay `payloadJson`; accountId nếu cần cũng phải được đánh giá. Worker tra Room bằng work/queue ID, lấy token hợp lệ cho **owner command**, không lấy B nếu command thuộc A. |
| **F** | **Không.** Rules đã loại trừ Room và attachments, nên bản offline chưa ACK/PDF chưa có server copy không được khôi phục bằng backup đó. Phải thông báo đánh đổi rõ. |
| **G** | **Không.** File phiên không được chuyển, và key device-bound không có trên máy mới. Yêu cầu xác thực lại theo backend. |
| **H** | **Không.** Server có thể đã xử lý. Giữ commandId/idempotency key cũ và đối soát trạng thái SENDING/RECONCILE theo contract. |
| **I** | Preference mạng thường có thể backup tùy policy. Refresh token là bí mật; không đặt plaintext DataStore hoặc backup cùng config chỉ vì API cho phép. |
| **J** | Không. URI string không bảo đảm persisted grant/provider tồn tại trên thiết bị mới. Thử đọc hợp lệ; khi lỗi, chọn lại file hoặc tải bản server được xác nhận. |
| **K** | **Không.** Dữ liệu Room của A phải được cách ly trong session A; đổi Nav/Flow/owner theo B và khóa màn cũ của A. |
| **L** | Không tự đính kèm raw DB/log/screenshot. Gửi thông tin tối thiểu, cho xem/xóa dữ liệu sẽ chia sẻ và chỉ xuất khi user chủ động chấp nhận. |

### Bài tập coding mở rộng

1. Thay một logger nhận `(String message, Throwable)` bằng `SafeDiagnosticSink` nhận dữ liệu allowlist.
2. Viết unit test với exception message chứa chuỗi thử `"test-only-private-note-body"` và chứng minh không xuất vào diagnostic serialization.
3. Ánh xạ 401/403/409/412/429/503 và `IOException` sang mã lỗi đúng, không lấy error body làm UI text.
4. Rà WorkData/progress/output và loại token/payload.
5. Tạo `backup_rules.xml` cùng `data_extraction_rules.xml` theo một chính sách được giải thích rõ; kiểm file names/domain thực tế.
6. Viết test restore khi token không còn nhưng Room có dữ liệu: không tự hiển thị note trước khi session/account được xác minh.
7. Test user A → B khi WorkManager A đang chạy: B không thấy note A và token B không gửi command A.
8. Thêm bước kiểm release build không bật BODY HTTP logging hoặc tự gắn note title vào crash report.

**Tiêu chí đạt:** dữ liệu người dùng vẫn được giữ đúng nguồn theo nghiệp vụ, nhưng **không xuất nhầm vào log/UI/crash/report/backup**, và hạn chế backup không làm sản phẩm nói sai về khả năng khôi phục.

## 31. Những lỗi thường gặp

| Sai lầm | Tác hại | Cách khắc phục |
| --- | --- | --- |
| Log cả NoteEntity bằng `toString()` | Lộ title/body, account/metadata | Event allowlist, không log entity |
| `Log.e(..., exception)` cho lỗi dự kiến | Message/stack có thể chứa URL/token | Map lỗi thành enum và bucket |
| Bật HTTP `BODY` trên build có dữ liệu thật | Xuất payload và response | Mặc định NONE; test với dữ liệu tổng hợp |
| Redact mỗi Authorization rồi coi an toàn | Bỏ lọt cookie/query/body | Không ghi raw HTTP, allowlist |
| Gửi `errorBody()` lên Snackbar | Lộ debug response/raw data | UI errors có kiểu và string resources |
| Crash SDK custom key `note.title` | Nội dung riêng tư vào dashboard | Chỉ metadata thấp rủi ro |
| Analytics gửi email/hash email cố định | Có thể nhận dạng/liên kết người dùng | Đánh giá privacy; dùng tổng hợp/phân nhóm |
| Lưu error message thô trong Room | Persist bí mật vào database mới | Lưu `lastErrorCode` enum |
| Đưa token và payload vào WorkData | Tạo bản persisted không kiểm soát | Work input là ID; tra Room/session |
| Work unique name chứa email | Lộ qua metadata nội bộ/debug | Tên ngẫu nhiên hoặc kỹ thuật |
| Lưu password trong DataStore plaintext | Rủi ro lộ credential | Credential provider + session storage phù hợp |
| Đặt file `.enc` nhưng không mã hóa | Bảo mật giả | Triển khai crypto được kiểm chứng |
| Backup ciphertext mà không có key recovery | Thiết bị mới không giải mã được | Không backup token; thiết kế khôi phục khóa cho note |
| Tắt `allowBackup` rồi coi mọi transfer đều bị chặn | Có thể còn đường transfer tùy nền tảng | Kiểm dataExtractionRules và thiết bị |
| Chỉ viết `backup_rules.xml` | Có thể không áp dụng đúng trên Android 12+ | Cấu hình data extraction rules khi cần |
| Chỉ loại file token hiện tại, quên legacy | Bản cũ có thể còn trong backup | Audit migration và đường file cũ |
| Loại toàn bộ Room khỏi backup mà không cảnh báo | Mất draft/outbox chỉ có ở local | Minh bạch hoặc backup bảo vệ riêng |
| Khôi phục token đã hết hạn rồi tự SignedIn | Sai vòng đời phiên | Kiểm auth/refresh, reauthenticate |
| Restore URI rồi tin còn grant | Không đọc được file | Probe và chọn lại/tải lại |
| Restore SENDING rồi gửi command mới | Có thể tạo thao tác server trùng | Idempotency và reconcile |
| Session B hiển thị cache A | Rò rỉ nội dung giữa người dùng | Scope account/Nav/Flow/Worker |
| Gửi log thô cho bộ phận hỗ trợ | Chuyển dữ liệu ngoài dự kiến | Preview và redact/consent |
| Không test đường backup D2D | Không thấy khác biệt cloud vs transfer | Kiểm cả hai |
| Đổi SDK mà không audit telemetry | Thêm trường thu thập âm thầm | Quy trình review SDK và release gate |

## 32. Checklist trước khi phát hành

- [ ] Có bảng phân loại bí mật, note/draft/outbox, URI và dữ liệu chẩn đoán.
- [ ] Không ghi token, password, passkey assertion, title/body, payload hay URI thô vào Logcat.
- [ ] Logger ứng dụng nhận dữ liệu theo allowlist và có unit test cho dữ liệu giả chứa secret.
- [ ] HTTP logging `BODY` không bật trên môi trường có dữ liệu thật.
- [ ] Không log header, URL query và response body có thể chứa credential.
- [ ] Lỗi dự kiến không gửi Throwable nguyên văn tới crash SDK.
- [ ] Crash/analytics SDK đã được audit về fields, identifiers, retention, consent, dashboard access.
- [ ] UI/notification không hiển thị `exception.message` hay raw error body.
- [ ] UI phân biệt lỗi lưu Room với lỗi sync server; không báo “Đã lưu” sai.
- [ ] Room/SQL debug không ghi bind args hoặc entity.toString() chứa private data.
- [ ] WorkManager input/progress/output/tags không chứa token, payload hoặc tên ghi chú.
- [ ] Token/refresh token có storage và lifecycle phù hợp; không tự lưu passkey private key.
- [ ] Preferences DataStore không bị dùng như nơi mã hóa tự động.
- [ ] Có chính sách loại trừ/khôi phục khóa cho file mã hóa thiết bị.
- [ ] Backup policy được quyết định rõ cho notes đã sync và drafts/outbox chưa ACK.
- [ ] Manifest có `allowBackup` và rules phù hợp với yêu cầu sản phẩm.
- [ ] `fullBackupContent` được kiểm trong phạm vi phiên bản áp dụng.
- [ ] `dataExtractionRules` kiểm cả `cloud-backup` và `device-transfer`.
- [ ] Các domain/path trỏ đúng files/databases/shared_prefs thực tế.
- [ ] File legacy token và SQLite sidecar được xem xét khi migration.
- [ ] `noBackupFilesDir` chỉ được dùng cho dữ liệu thực sự không muốn Auto Backup thông thường lấy.
- [ ] Có UX minh bạch về nguy cơ mất dữ liệu chỉ local nếu không backup.
- [ ] Restore không tạo session giả hoặc mở cache của tài khoản khác.
- [ ] Restore outbox SENDING/RECONCILE không gửi lại thiếu idempotency.
- [ ] URI được restore không tự giả định quyền còn hợp lệ.
- [ ] Test trên Android API/target SDK, cloud restore và D2D transfer mục tiêu.
- [ ] Có cách user gửi báo lỗi có kiểm soát dữ liệu, không tự gửi toàn DB/log.
- [ ] Có playbook thu hồi/rotate token và xóa dữ liệu đã lộ nếu xảy ra sự cố.
- [ ] Các kiểm thử dùng dữ liệu tổng hợp; CI logs không chứa bí mật thật.
- [ ] Không tuyên bố “đã sao lưu”, “đã đồng bộ” hoặc “đã mã hóa” khi thực tế chưa có bằng chứng.

## 33. Ghi nhớ

- **Bảo vệ dữ liệu không chỉ là mã hóa Room**. Logcat, HTTP interceptors, Crashlytics, UI error, WorkManager Data, backups và export đều là bề mặt cần kiểm soát.
- **Allowlist chẩn đoán tốt hơn cố redact mọi chuỗi thô**. Mã sự kiện/loại lỗi/nhóm HTTP thường đủ cho điều tra ban đầu mà không phải thu note body hay token.
- **Không đưa exception.message hoặc raw response lên UI**; dùng typed error, thông điệp có kiểm soát và thao tác phục hồi.
- **Credential là bí mật**, không nên nằm trong Room plaintext, Preferences DataStore, log, WorkData hay backup vô tình.
- **Auto Backup và device transfer là hai đường cần đánh giá**; `fullBackupContent` và `dataExtractionRules` có phạm vi áp dụng khác nhau.
- **Không backup Room nhạy cảm giảm rò rỉ nhưng có thể mất draft/outbox chưa ACK**. Cần quyết định sản phẩm, giải pháp backup bảo vệ hoặc thông báo rõ rủi ro.
- **Khôi phục file không đồng nghĩa khôi phục phiên đăng nhập**. Owner, token, key, URI grant và command idempotency cần được kiểm lại.
- **Một ID tài khoản không cấp quyền truy cập**. UI, Repository và Worker phải giữ đúng scope A/B trong suốt lifecycle.
- **Kiểm thử có dữ liệu giả** ở tầng logger, UI, Room/WorkManager và backup thực tế trước khi phát hành.
- Hoàn thành bài Markdown ở STEP 4 là hoàn thành nội dung được giao; chưa thay thế vòng QA chuyên môn STEP 6 hay kiểm thử phát hành của sản phẩm.

### Tài liệu tham khảo

- [Android Developers — Back up user data](https://developer.android.com/identity/data/backup): Android Auto Backup và lựa chọn backup dữ liệu ứng dụng.
- [Android Developers — Define backup rules](https://developer.android.com/identity/data/autobackup): cấu hình `fullBackupContent` và data extraction rules theo phiên bản.
- [Android Developers — Data backup overview](https://developer.android.com/guide/topics/data/backup): phạm vi, cơ chế và giới hạn backup.
- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore): quản lý khóa gắn với thiết bị và lưu trữ an toàn.
- [Android Developers — Save files on device storage](https://developer.android.com/training/data-storage): app-specific files, cache và no-backup storage.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu bền vững, DAO và migration.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): cơ chế lưu preferences và data model.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-tips): giảm rủi ro xử lý dữ liệu/credential.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): work input/output, constraints và retry.
- [Android Developers — Notifications on lock screen](https://developer.android.com/develop/ui/views/notifications): quyền riêng tư thông báo.
- [OkHttp — Logging Interceptor](https://square.github.io/okhttp/features/interceptors/): mức logging và HTTP interceptor.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): chính sách thu thập, sử dụng và công bố dữ liệu người dùng.
