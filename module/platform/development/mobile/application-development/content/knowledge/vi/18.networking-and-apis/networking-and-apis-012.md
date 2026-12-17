# Theo dõi request mà không để lộ token hoặc dữ liệu cá nhân

> **Chương:** API và kết nối mạng  
> **Phạm vi:** Thiết kế, triển khai, kiểm thử và vận hành khả năng quan sát (observability) của request HTTP/API trong ứng dụng di động Android và iOS. Bài tập trung vào phát hiện lỗi mạng, đo độ trễ, truy vết request và đồng bộ ngoại tuyến **mà không làm lộ token, cookie, thông tin định danh, dữ liệu cá nhân, ảnh, tọa độ hoặc nội dung nghiệp vụ**. Các ví dụ sử dụng Kotlin/OkHttp/Retrofit, Swift/URLSession, backend và liên hệ với ứng dụng đa nền tảng.

Ứng dụng di động thường gửi nhiều request: đăng nhập, đọc danh sách, tải ảnh, cập nhật biên bản, đăng ký thông báo và đồng bộ công việc ngoại tuyến. Khi một request thất bại, đội phát triển cần biết **lỗi xảy ra ở giai đoạn nào, request thuộc thao tác gì, mất bao lâu, có được thử lại hay không**. Nếu ghi toàn bộ HTTP request/response cho dễ debug, hệ thống log có thể vô tình lưu **Bearer token, refresh token, cookie, OTP, mật khẩu, thông tin khách hàng, ảnh minh chứng hoặc URL truy cập tệp có chữ ký**. Những bản sao dữ liệu nhạy cảm này thường tồn tại trong thiết bị, crash report, dashboard telemetry, hệ thống hỗ trợ khách hàng và bản xuất log lâu hơn vòng đời phiên người dùng.

Giải pháp không phải **tắt hoàn toàn khả năng quan sát**, cũng không phải **ghi hết rồi che một vài chuỗi có chữ “token”**. Thay vào đó, hãy thiết kế **hợp đồng sự kiện an toàn ngay từ nguồn**: mỗi thao tác có tên nghiệp vụ đã định nghĩa, request/attempt ID ngẫu nhiên, mốc thời gian và trạng thái kết quả được phân loại. Chỉ ghi những trường thực sự cần để chẩn đoán, dùng **allowlist**; tránh thu thập body/header/URL nguyên vẹn, và kiểm thử cả đường lỗi.

Trong ví dụ xuyên suốt, **FieldNotes** là ứng dụng giả định giúp kỹ thuật viên kiểm tra thiết bị, chụp ảnh và lưu biên bản trên Android/iOS. Khi không có mạng, biên bản được lưu cục bộ và đợi đồng bộ; sau đó worker có thể gửi lại request. Màn hình cần hiển thị chính xác **“Đã lưu trên thiết bị — Chờ đồng bộ”** hay **“Đã đồng bộ”** dựa trên kết quả thật. Đội phát triển cần theo dõi độ trễ và lỗi API mà **không** ghi vào log tên kỹ thuật viên, địa chỉ hiện trường, tọa độ GPS, văn bản ghi chú, ảnh, URL ký số hoặc thông tin đăng nhập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **log, metric và distributed trace**, cũng như request ID, trace ID, span ID, idempotency key và business entity ID.
2. Lập **bảng phân loại dữ liệu nhạy cảm** và quy tắc allowlist cho network telemetry trên Android, iOS, backend, gateway và crash/analytics SDK.
3. Triển khai **OkHttp Interceptor/EventListener** theo hướng ghi metadata an toàn, không vô tình đọc body, token hoặc URL chứa query.
4. Sử dụng **URLSessionTaskMetrics**, completion/URLSession delegate và **os.Logger** với chính sách riêng tư, tránh log các giá trị người dùng và thông tin xác thực.
5. Theo dõi **latency, transport error, HTTP status class, retry, timeout, cancellation, offline và background work** đúng ngữ nghĩa.
6. Thiết kế **correlation xuyên client–API gateway–server–worker**, giữ khả năng debug mà không biến ID thành thông tin định danh có thể bị theo dõi vô hạn.
7. Thử các đường rò rỉ phổ biến: exception, interceptor từ thư viện, signed URL, redirect, upload ảnh, crash reporting, network inspector và support bundle.
8. Xây ma trận kiểm thử và một quy trình xử lý sự cố có bằng chứng, bao gồm **giảm thiểu, xóa dữ liệu rò rỉ, xoay vòng token và kiểm tra hồi quy**.

## 1. Khả năng quan sát mạng: cần thông tin nào?

### 1.1. Log, metric, trace giải quyết các câu hỏi khác nhau

| Tín hiệu | Trả lời câu hỏi | Ví dụ an toàn |
| --- | --- | --- |
| **Structured log** | Request nào, thuộc thao tác gì, đã gặp loại lỗi nào? | operation=report_sync, attempt_id=ngẫu_nhiên, status=503. |
| **Metric** | Trong 5 phút, tỷ lệ lỗi/độ trễ của một nhóm thao tác là bao nhiêu? | p95 latency của report_sync, số timeout theo loại mạng. |
| **Distributed trace** | Request đi qua app → gateway → service → DB như thế nào? | Trace ID ngẫu nhiên, các spans có tên endpoint template đã chuẩn hóa. |
| **Business/audit event** | Ai đã thực hiện hành động được phép nào, khi nào và theo chính sách nào? | “Biên bản được xác nhận” tại audit store có truy cập hạn chế, tách khỏi log mạng thông thường. |

**Audit log không đồng nghĩa debug log.** Một hệ thống có yêu cầu kiểm toán có thể cần gắn hành động với danh tính người dùng; khi đó phải có **mục đích, quyền truy cập, bảo vệ và thời hạn lưu** riêng. Không vì mục đích audit mà chép nội dung request HTTP thô vào nền tảng telemetry chung.

### 1.2. Một request an toàn có thể được diễn tả ngắn gọn

Ví dụ một sự kiện tưởng tượng:

~~~text
event=network.request.finished
operation=report.sync
method=POST
endpoint_template=/api/reports/{reportId}/sync
attempt_id=72d8d1... (ID ngẫu nhiên ví dụ, không dùng ID người dùng)
http_status=503
duration_ms=812
network_class=wifi
retryable=true
app_version=1.8.0
~~~

**Không ghi**:

~~~text
Authorization: Bearer eyJ...
Cookie: session=...
POST /api/reports/customer-123/sync?access_token=...
{"customerName":"...","note":"...","latitude":...}
signedImageUrl=https://...?...signature=...
~~~

Ngay cả khi thông tin nhạy cảm có vẻ chỉ xuất hiện trên thiết bị cá nhân, nó vẫn có thể được gửi tới server log collector/analytics/crash SDK khi người dùng bật “gửi dữ liệu chẩn đoán”. **Dữ liệu không được thu thập thì không cần phải tìm cách xóa khỏi mọi bản sao sau này.**

### 1.3. Log phải trả lời được một câu hỏi vận hành

Một sự kiện hữu ích nên phục vụ mục đích cụ thể: “vì sao biên bản không đồng bộ?”, “DNS/TLS hay backend chậm?”, “request timeout có được retry cùng ý định không?”, “có một phiên bản cũ ghi đè phiên bản mới không?”.

Nếu không chỉ ra **ai dùng trường log này để ra quyết định nào**, không nên mặc định thu thập nó. Ví dụ để phân biệt lỗi mạng và lỗi server, **loại exception + status code + operation + duration** thường hữu ích hơn toàn bộ JSON body chứa ghi chú khách hàng.

### 1.4. Ba vòng đời tách biệt

~~~mermaid
flowchart LR
    UI["Screen / UI lifecycle"] --> REPO["Repository / request owner"]
    REPO --> NET["HTTP attempt"]
    REPO --> OUTBOX["Durable sync intent"]
    OUTBOX --> BG["Background worker"]
    BG --> NET
    NET --> API["Server"]
    NET --> TELE["Safe telemetry"]
    API --> TELE
    TELE --> OPS["Dashboard / incident analysis"]
~~~

Màn hình có thể bị đóng trong khi request còn tồn tại; worker có thể retry sau khi app khởi động lại; log có thể được lưu trên thiết bị trước khi được phép upload. Vì vậy, **telemetry không nên giữ tham chiếu Activity/ViewController**, không nên giữ body/ảnh để phát lại và không được trở thành **nguồn dữ liệu nghiệp vụ** thay cho repository.

## 2. Phân loại dữ liệu trước khi gắn logger

### 2.1. Dữ liệu tối thiểu, có điều kiện và không được thu thập

| Trường dữ liệu | Mức rủi ro | Chính sách cho debug telemetry thông thường |
| --- | --- | --- |
| Tên operation từ enum cố định | Thấp | Có thể ghi khi có mục đích rõ. |
| HTTP method và status code/class | Thường thấp | Có thể ghi; tránh đi kèm raw path/query. |
| Duration, attempt number, retry classification | Thường thấp | Có thể ghi, giới hạn độ chính xác khi cần. |
| Endpoint template như /reports/{id} | Thường thấp | Có thể ghi khi template do ứng dụng định nghĩa. |
| Request/trace ID ngẫu nhiên | Có thể liên kết nhiều sự kiện | Ghi có giới hạn thời gian, tránh dùng ID lâu dài theo người. |
| User ID, device ID, tenant ID, report ID | Có thể định danh/liên kết | Mặc định không ghi; dùng mã thay thế ngắn hạn khi có cơ sở và kiểm soát truy cập. |
| IP, vị trí, locale chi tiết, metadata thiết bị | Có thể là dữ liệu cá nhân/nhạy cảm | Chỉ thu theo mục đích, đánh giá tính cần thiết và chính sách. |
| Authorization, cookie, refresh token, OTP | **Bí mật** | **Không ghi** dưới mọi đường debug thông thường. |
| Query string, fragment, signed URL | Có thể chứa secret/PII | **Không ghi nguyên văn**; chỉ dùng endpoint template đã kiểm duyệt. |
| Request/response body | Có thể chứa toàn bộ dữ liệu nghiệp vụ | Mặc định **không ghi**; chỉ metadata allowlist đã đánh giá. |
| Form đăng nhập, ghi chú, tên khách hàng, email/số điện thoại | Dữ liệu cá nhân/định danh | Không ghi trong network telemetry; audit nghiệp vụ nếu bắt buộc phải tách kho. |
| Ảnh, file đính kèm, EXIF/GPS, âm thanh | Có thể rất nhạy cảm | Không ghi bytes, URL ký, thumbnail hoặc tệp vào log. |
| TLS session secrets, private keys, key material | Bí mật nghiêm trọng | Không thu vào log hoặc support bundle. |

**Lưu ý:** “ít rủi ro” không có nghĩa “không bao giờ là dữ liệu cá nhân”. Một trace ID có thể nối với bảng server chứa user ID; địa chỉ IP, thời gian và loại thao tác có thể làm lộ hoạt động cá nhân khi kết hợp. Phải kiểm soát khả năng **liên kết gián tiếp** giữa các kho dữ liệu.

### 2.2. Allowlist tốt hơn blacklist

**Blacklist:** “Ghi mọi header/body, trừ khi key có tên token, password, secret.” Cách này dễ bỏ sót:

- Header tùy biến chứa credential nhưng tên là **X-Session**.
- **Set-Cookie** chứa session từ response.
- Token nằm trong **query string, path, JSON nested field** hoặc exception message.
- Signed URL mà tham số ký không có tên “token”.
- **GraphQL variables** trong JSON body, log ở tầng network dưới tên **payload**.
- Crash/analytics SDK tự thu thập **breadcrumb URL** hay HTTP response body.

**Allowlist:** “Chỉ có operation, method, status, duration, failureCategory, attempt ID ngẫu nhiên, endpoint template được định nghĩa trước.” Không có đường nào để vô tình thêm một trường tùy tiện ngoài schema mà không được review.

### 2.3. Redaction không phải phép màu

Nếu buộc phải xử lý một giá trị nhạy cảm tại một ranh giới, có thể dùng **redaction** (loại bỏ/ẩn) hoặc **pseudonymization** (thay mã). Nhưng:

- **Masking một phần token** vẫn có thể lộ cấu trúc và ký tự hữu ích cho kẻ tấn công.
- **Hash email/số điện thoại không salt** có thể bị đoán qua dictionary, không trở thành ẩn danh tự động.
- **Salt cố định dùng toàn hệ thống** có thể biến ID đã hash thành tracking ID lâu dài.
- Một **UUID ngẫu nhiên** có thể vẫn là dữ liệu có thể liên kết nếu lưu cùng user/phiên.
- Cắt bớt một chuỗi JSON theo số ký tự đầu tiên vẫn có thể lộ mật khẩu nếu secret ở đầu.

Tốt nhất là **không thu thập field gốc**. Nếu audit cần một định danh có thể tương quan, thiết kế riêng cơ chế mã hóa/tokenization có scope, rotation, quyền truy cập và thời hạn rõ.

## 3. Thiết kế schema sự kiện mạng an toàn

### 3.1. Một kiểu sự kiện dùng chung cho Android/iOS

~~~text
NetworkAttemptEvent
  operation: enum             // REPORT_LIST, REPORT_SYNC, PHOTO_UPLOAD...
  method: enum                // GET, POST, PUT, PATCH, DELETE...
  endpointTemplate: enum      // route mẫu được khai báo trước
  attemptId: random opaque    // mới cho mỗi network attempt
  traceId: random opaque?     // nếu tracing được bật
  attemptNumber: integer      // ví dụ 1, 2, 3
  durationMs: integer         // đo bằng monotonic clock
  statusCode: integer?        // chỉ có khi nhận HTTP response
  errorCategory: enum?        // DNS, TLS, TIMEOUT, CANCELLED...
  retryDecision: enum?        // RETRY, FAIL_FINAL, NEED_AUTH...
  appBuild: bounded string    // không chứa user ID
~~~

**Không có các field** url, headers, body, email, latitude, password, accessToken, responseText, rawException, deviceFingerprint. Khi cần thêm trường mới, phải có review về quyền riêng tư và mục tiêu vận hành.

### 3.2. Request, attempt và nghiệp vụ là ba thứ khác nhau

Một biên bản được gửi có thể gồm:

| Định danh | Vòng đời | Nên đưa vào telemetry không? |
| --- | --- | --- |
| **reportId/localId** | Danh tính nghiệp vụ của một biên bản. | Mặc định không; có thể gắn mã ngẫu nhiên ngắn hạn trong hệ thống hỗ trợ có kiểm soát. |
| **idempotency key** | Một ý định ghi cần không bị thực hiện trùng khi retry. | Thường không log nguyên văn; server dùng để chống trùng, không thay thế attemptId. |
| **attemptId** | Một lần thử HTTP cụ thể. | Có thể ghi nếu sinh ngẫu nhiên và không mang PII. |
| **traceId** | Chuỗi spans cho một giao dịch phân tán. | Có thể ghi trong hệ thống tracing được kiểm soát; có hạn lưu và tránh liên kết lâu dài. |
| **session/token** | Quyền xác thực/ủy quyền. | **Không bao giờ ghi** trong network debug telemetry. |

**Attempt ID có thể thay đổi giữa các lần thử**, còn **idempotency key phải được giữ ổn định** khi retry cùng một thao tác ghi. Nếu tạo idempotency key mới sau timeout thì server có thể xử lý lại như một thao tác mới, kể cả khi log rất chi tiết.

### 3.3. Endpoint template thay vì URL thực

Không ghi:

~~~text
GET https://api.fieldnotes.example/v1/reports/R-101?user=mai@example.test&token=SECRET
~~~

Nên ghi:

~~~text
operation=REPORT_DETAIL
endpoint_template=/v1/reports/{reportId}
method=GET
status=403
~~~

**Template phải đến từ routing/config đã định nghĩa**, không phải một regex lỏng lẻo chạy trên URL chưa đáng tin rồi vô tình chừa nguyên mã người dùng. Khi request tới một endpoint không có trong danh sách được duyệt, chọn nhãn **UNKNOWN/UNCLASSIFIED** và **không ghi raw URL để bù**.

### 3.4. Latency dùng đồng hồ monotonic

Để đo một attempt, lấy thời điểm bắt đầu/kết thúc bằng **đồng hồ đơn điệu** (chẳng hạn Android SystemClock.elapsedRealtimeNanos hoặc Java System.nanoTime, Swift ContinuousClock/clock phù hợp). Không đo bằng cách lấy hai giá trị thời gian tường (wall clock) nếu người dùng có thể đổi giờ/múi giờ hoặc đồng hồ đồng bộ lại trong lúc request chạy.

**Wall-clock timestamp** có thể giúp ghép sự kiện, nhưng **duration** cần một đồng hồ không nhảy khi giờ hệ thống thay đổi. Khi phân tích trace xuyên thiết bị và server, đừng đơn giản trừ timestamp của hai máy khác nhau để kết luận latency một chiều nếu đồng hồ không được đồng bộ.

### 3.5. Cardinality của metric phải được giới hạn

Metric labels như **operation, status_class, network_class, app_version** có số lượng giá trị hữu hạn. Nếu đặt **userId, reportId, URL đầy đủ hoặc traceId** thành label của counter/histogram, số series có thể bùng nổ, tăng chi phí và tạo thêm kho liên kết hoạt động cá nhân.

| Nhãn | Có nên dùng cho metric? | Lý do |
| --- | --- | --- |
| operation=REPORT_SYNC | Có | Enum hữu hạn. |
| http_class=5xx | Có | Ít giá trị, hỗ trợ cảnh báo. |
| network_class=cellular/wifi/offline/unknown | Có thể | Cần kiểm tra quyền riêng tư/độ tin cậy của nguồn. |
| reportId=R-101 | Không | High-cardinality và có thể là dữ liệu nghiệp vụ. |
| userEmail=... | Không | PII và cardinality cao. |
| requestId/traceId làm metric label | Không | Mỗi request gần như tạo series riêng. |

**Trace ID có ích cho trace/log tương quan**, không phải nhãn của mọi metric.

## 4. Android: quan sát OkHttp/Retrofit mà không ghi dữ liệu gốc

Trên Android, **Retrofit** thường dùng **OkHttp** để thực hiện HTTP request. **Interceptor** thích hợp để gắn logic chung quanh request/response; **EventListener** phù hợp với những mốc vòng đời network như DNS/connect/TLS/request/response tùy API. Cả hai đều có thể làm lộ dữ liệu nếu ghi request/response nguyên văn.

### 4.1. Những cách log không an toàn

~~~kotlin
// PHẢN DIỆN — KHÔNG dùng trong sản phẩm:
Log.d("HTTP", request.toString())
Log.d("HTTP", "Authorization=" + request.header("Authorization"))
Log.d("HTTP", "URL=" + request.url.toString())
Log.d("HTTP", "Response=" + response.peekBody(Long.MAX_VALUE).string())
~~~

Các rủi ro:

- **request.toString()** và URL có thể bao gồm path/query chứa ID, email, signed query hoặc secret.
- Header Authorization/Cookie/Set-Cookie có thể cho phép chiếm phiên.
- Body có thể chứa văn bản ghi chú, địa chỉ, vị trí, ảnh hoặc response JSON nhạy cảm.
- **peekBody**/logging body lớn tăng RAM, CPU và độ trễ; có những response streaming không nên bị quan sát theo cách này.
- Logcat, crash SDK và công cụ gỡ lỗi có thể giữ dữ liệu lâu hơn dự kiến.

**Không mặc định “chỉ log khi BuildConfig.DEBUG” đã an toàn tuyệt đối.** Debug builds có thể được phát cho tester, gắn backend staging chứa dữ liệu thật, hoặc được thu thập bằng công cụ CI. Cần phân biệt **policy dữ liệu thử** với **quyền thu thập bí mật**.

### 4.2. Gắn operation từ enum thay vì đoán từ URL

~~~kotlin
enum class NetworkOperation {
    REPORT_LIST,
    REPORT_DETAIL,
    REPORT_SYNC,
    PHOTO_UPLOAD,
    SESSION_REFRESH,
    UNKNOWN
}

data class SafeAttemptEvent(
    val operation: NetworkOperation,
    val method: String,
    val attemptId: String,
    val durationMs: Long,
    val statusCode: Int?,
    val errorCategory: String?
)

fun interface SafeNetworkSink {
    fun emit(event: SafeAttemptEvent)
}
~~~

**Mọi trường của SafeAttemptEvent đều được chọn chủ động.** Không có body, headers, raw URL hoặc raw exception. Trong ứng dụng thật, **method và errorCategory** cũng nên giới hạn bằng enum/allowlist nếu nguồn có thể không đáng tin.

Gắn operation vào một OkHttp Request do repository tạo:

~~~kotlin
val request = Request.Builder()
    .url("https://api.fieldnotes.example/v1/reports")
    .tag(
        NetworkOperation::class.java,
        NetworkOperation.REPORT_LIST
    )
    .get()
    .build()
~~~

Địa chỉ trên là **endpoint minh họa**, không phải API thực. Với Retrofit tạo Request tự động, cần gắn metadata qua cơ chế thích hợp, chẳng hạn **@Tag** ở phiên bản Retrofit hỗ trợ hoặc một wrapper/use case truyền tag đúng. Không gắn tag bằng cách đưa reportId/username/signed URL vào một chuỗi operation động.

### 4.3. Safe OkHttp Interceptor

~~~kotlin
import android.os.SystemClock
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException
import java.util.UUID

class SafeTelemetryInterceptor(
    private val sink: SafeNetworkSink
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val operation =
            request.tag(NetworkOperation::class.java)
                ?: NetworkOperation.UNKNOWN

        val attemptId = UUID.randomUUID().toString()
        val started = SystemClock.elapsedRealtimeNanos()

        try {
            val response = chain.proceed(request)

            sink.emit(
                SafeAttemptEvent(
                    operation = operation,
                    method = safeMethod(request.method),
                    attemptId = attemptId,
                    durationMs = durationSince(started),
                    statusCode = response.code,
                    errorCategory = null
                )
            )
            return response
        } catch (error: IOException) {
            sink.emit(
                SafeAttemptEvent(
                    operation = operation,
                    method = safeMethod(request.method),
                    attemptId = attemptId,
                    durationMs = durationSince(started),
                    statusCode = null,
                    errorCategory = classifyNetworkError(error)
                )
            )
            throw error
        }
    }

    private fun durationSince(started: Long): Long =
        (SystemClock.elapsedRealtimeNanos() - started) / 1_000_000L

    private fun safeMethod(method: String): String =
        when (method) {
            "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD" -> method
            else -> "OTHER"
        }

    private fun classifyNetworkError(error: IOException): String =
        when (error) {
            is java.net.SocketTimeoutException -> "TIMEOUT"
            is java.net.UnknownHostException -> "DNS_OR_OFFLINE"
            is javax.net.ssl.SSLException -> "TLS"
            is java.net.ConnectException -> "CONNECT"
            else -> "IO_OTHER"
        }
}
~~~

**Đây là ví dụ Interceptor cho OkHttp**, giả định SafeNetworkSink và enum đã tồn tại. Nó **không đọc request/response body, URL, header hoặc exception.message**. Hàm **classifyNetworkError** chỉ phân nhóm sơ bộ: UnknownHostException không đủ chứng minh “đang offline”, vì DNS lỗi có thể xảy ra khi mạng vẫn kết nối; SocketTimeoutException có thể xảy ra trong các giai đoạn khác nhau. Để chẩn đoán chính xác hơn, kết hợp EventListener/NetworkCapabilities trong phạm vi được phép.

**Cẩn thận với interceptor invocation:** một application interceptor thường bao quanh một call của OkHttp, trong khi **network interceptor** hoặc retry/follow-up behavior có thể tạo nhiều network exchanges/redirects. Vì vậy **attemptId trong ví dụ là ID của lần thực thi Interceptor, không mặc định là duy nhất cho từng retry/redirect nội bộ**. Nếu cần đo từng HTTP exchange vật lý, dùng EventListener/metrics thích hợp và định nghĩa rõ semantics của **callId, exchangeId, business retryAttempt**.

**Một rủi ro khác:** sink.emit không được throw hoặc blocking lâu làm thay đổi kết quả network call. Trong production, sink nên **nhanh, không giữ body, có backpressure/buffer bounded**, tự xử lý lỗi telemetry và bảo vệ storage. Không để “log thất bại” biến một upload thực sự thành lỗi rồi bị retry.

### 4.4. Kết nối Interceptor với OkHttpClient

~~~kotlin
val client = OkHttpClient.Builder()
    .addInterceptor(SafeTelemetryInterceptor(safeSink))
    .build()

val retrofit = Retrofit.Builder()
    .baseUrl("https://api.fieldnotes.example/")
    .client(client)
    .addConverterFactory(/* converter phù hợp dự án */)
    .build()
~~~

**Đây là đoạn cấu hình minh họa, chưa biên dịch độc lập** do converter/safeSink chưa được định nghĩa. Tài liệu chính thức và phiên bản Retrofit/OkHttp thực tế quyết định API factory tương ứng. Cần tách **client gửi API nghiệp vụ** khỏi **client gửi telemetry** hoặc có cơ chế tránh telemetry của chính hệ thống telemetry bị interceptor log đệ quy.

**Không thêm HttpLoggingInterceptor ở Level.BODY vào cùng client production** rồi hy vọng SafeTelemetryInterceptor che được hết. Hai interceptor độc lập; một interceptor khác vẫn có thể thu raw URL/headers/body trước/sau bộ lọc.

### 4.5. OkHttp HttpLoggingInterceptor chỉ dùng theo policy phù hợp

OkHttp cung cấp **HttpLoggingInterceptor** có thể dùng khi debug, với nhiều mức:

| Mức | Ghi gì ở mức khái quát? | Đánh giá quyền riêng tư |
| --- | --- | --- |
| **NONE** | Không log. | Mặc định nên dùng production. |
| **BASIC** | Request/response line và metadata cơ bản. | Vẫn có nguy cơ **URL path/query** chứa PII/token. Không mặc định “an toàn”. |
| **HEADERS** | Header thêm vào log. | Có thể lộ Authorization, Cookie, Set-Cookie và header tự tạo. |
| **BODY** | Có thể log nội dung request/response. | Nguy cơ rất cao với login, biên bản, ảnh và signed URL. |

Các API **redactHeader** và **redactQueryParams** của một số phiên bản HttpLoggingInterceptor có thể hỗ trợ che dữ liệu **được biết trước**, nhưng không bảo đảm mọi path, body, exception, header tự tạo hoặc provider thứ ba đều được che. Với bài toán này, **an toàn hơn là không gắn raw logger vào client dùng dữ liệu thật**; dùng safe schema đã duyệt và proxy/lab cô lập cho payload giả.

### 4.6. OkHttp EventListener đo các giai đoạn kết nối

**EventListener** có thể quan sát lifecycle của call: **callStart, dnsStart/dnsEnd, connectStart/connectEnd, secureConnectStart/End, requestHeadersStart/End, responseHeadersStart/End, callEnd/callFailed** (tên callback/cách phát phụ thuộc phiên bản). Nó hữu ích để phân biệt:

- DNS lookup quá chậm.
- Connection/TLS handshake thất bại.
- Thời gian từ bắt đầu gọi tới response headers.
- Connection pool reuse so với tạo kết nối mới.
- HTTP call thất bại trước khi có status code.

Tuy nhiên, EventListener cũng nhìn thấy các đối tượng như **URL, address, handshake, request/response header**, nên **chỉ lấy duration/stage enum**. Không gọi **call.request().url.toString()** để “biết request nào”; gắn operation từ tag hoặc correlation context an toàn.

Một mẫu EventListener rút gọn:

~~~kotlin
class SafeTimingListener(
    private val sink: (String, Long) -> Unit
) : EventListener() {
    private var callStartedAt = 0L

    override fun callStart(call: Call) {
        callStartedAt = SystemClock.elapsedRealtimeNanos()
    }

    override fun callEnd(call: Call) {
        val duration =
            (SystemClock.elapsedRealtimeNanos() - callStartedAt) / 1_000_000L
        sink("OKHTTP_CALL_FINISHED", duration)
    }

    override fun callFailed(call: Call, ioe: IOException) {
        val duration =
            (SystemClock.elapsedRealtimeNanos() - callStartedAt) / 1_000_000L
        sink("OKHTTP_CALL_FAILED", duration)
    }
}
~~~

**Cần một EventListener instance riêng cho mỗi call thông qua EventListener.Factory** để không chia sẻ trường **callStartedAt** giữa các request chạy song song:

~~~kotlin
val client = OkHttpClient.Builder()
    .eventListenerFactory {
        SafeTimingListener { stage, durationMs ->
            safeTimingSink.emit(stage, durationMs)
        }
    }
    .build()
~~~

Mã giả định có các imports và **safeTimingSink** do project định nghĩa. Tên stage là allowlist; không truyền URL/header hoặc ioe.message vào sink. Tùy nhu cầu đo, có thể thu thêm **giai đoạn DNS/TLS** nhưng phải xử lý trường hợp một call có nhiều kết nối do retry/redirect.

## 5. Android: vòng đời, tools và quyền truy cập log

### 5.1. Android Studio Network Inspector

**Network Inspector** và các công cụ theo dõi mạng có thể cho thấy URL, headers, payload hoặc timeline tùy phiên bản công cụ và thư viện networking. Chúng rất hữu ích trong **môi trường test dữ liệu giả**, nhưng không phải lý do để chụp màn hình hoặc xuất trace có Authorization header từ tài khoản production.

Quy tắc thực hành:

1. Dùng **emulator/thiết bị test**, app build test, backend sandbox và credential thử.
2. Không gắn proxy debug vào thiết bị đang dùng tài khoản/khách hàng thật.
3. Khi chia sẻ HAR/trace, kiểm tra cả **path, query, cookies, response headers, bodies, signed URLs và binary metadata**.
4. Không chỉ tin tính năng “redact token” tự động; thử bằng secret giả có dấu hiệu nhận biết.
5. Xóa dữ liệu capture đúng chính sách sau khi kết thúc bài kiểm thử.

### 5.2. Logcat và logger từ thư viện phụ thuộc

Một **Log.d** an toàn trong code ứng dụng không bảo đảm toàn bộ hệ thống an toàn: thư viện HTTP, error handler, crash SDK, analytics SDK, SDK upload ảnh, logger SQL hoặc network plugin có thể tự ghi thêm thông tin. Rà soát:

- **OkHttp HttpLoggingInterceptor** ở mọi instance client.
- Retrofit converter/errors và cách exception được stringify.
- Logger của SDK đăng nhập, thanh toán, upload ảnh hoặc remote configuration.
- **Crash breadcrumbs** có chứa request URL, query hoặc user attributes.
- Callback ghi **Throwable.toString()** (message có thể chứa URL hoặc response snippet).
- Logs của **WebView/hybrid bridge** và developer tools.

Tất cả cần tuân theo **cùng một policy allowlist**, kể cả trong bản debug có thể phân phối cho QA.

### 5.3. Không ghi credentials vào URL hay loggable metadata

Không thiết kế API đăng nhập kiểu:

~~~text
GET /login?email=mai@example.test&password=SECRET
~~~

Sử dụng **HTTPS** và contract xác thực phù hợp. Khi Authorization nằm trong header, ứng dụng vẫn cần **không log header**. **TLS bảo vệ dữ liệu trên đường truyền theo mô hình tin cậy**, nhưng không ngăn code client/gateway/server vô tình ghi nội dung vào log.

### 5.4. Network Security Config và debug proxy

Android có **Network Security Configuration** để điều chỉnh chính sách trust/certificates của app trong những trường hợp được hỗ trợ. Nếu nhóm cần inspection qua proxy trong lab:

- Chỉ dùng **build/environment được tách riêng**, dữ liệu thử.
- Không để **user-installed CA trust hoặc certificate bypass** vô tình đi vào bản release.
- Không vô hiệu hóa TLS verification để “xem request dễ hơn”.
- Kiểm tra cấu hình release và signing; debug-overrides có điều kiện riêng.
- Không công khai file capture chứa credential thử có thể còn hiệu lực.

Một cấu hình **debug-overrides** đúng policy có thể hữu ích cho debug, nhưng không được dùng để tuyên bố hệ thống production có certificate pinning/transport security an toàn. Cần review **minSdk/targetSdk**, TLS config và việc redirect sang domain khác.

### 5.5. Dùng CoroutineWorker và repository, không log ảnh

Với sync nền, **CoroutineWorker** có thể chạy khi UI không còn. Worker cần đọc **outbox event** từ database, gắn operation=REPORT_SYNC/PHOTO_UPLOAD và tạo attempt metadata an toàn. Không gắn Logcat:

~~~kotlin
// PHẢN DIỆN
Log.d("Sync", "Uploading " + photo.absolutePath)
Log.d("Sync", "Body " + requestBodyAsText)
~~~

Đường dẫn ảnh có thể chứa tên khách hàng, mã thiết bị hoặc vị trí; body có thể là ảnh nhạy cảm. Thay bằng **operation, bounded bytes bucket, status, duration, retry category và attemptId ngẫu nhiên** nếu những field này thật sự cần chẩn đoán.

Đừng đặt **WorkManager input Data** chứa token/JSON biên bản/ảnh để dễ log; Data có giới hạn kích thước và có thể được lưu/quan sát qua công cụ hệ thống. Dùng ID của event đã lưu trong repository, rồi đọc dữ liệu theo quyền hiện hành.

## 6. Phân biệt lỗi mạng để không làm lộ thông tin

### 6.1. Các lớp lỗi thường gặp

| Trường hợp | Có HTTP response? | Nhãn telemetry gợi ý | Điều UI nên hiểu |
| --- | --- | --- | --- |
| **DNS lookup thất bại** | Thường không. | DNS_OR_OFFLINE | Không kết luận server đã từ chối; có thể thử lại khi mạng ổn. |
| **TLS/certificate error** | Thường chưa có HTTP response hợp lệ. | TLS | Có vấn đề trust/handshake; không tự bypass TLS. |
| **Connect timeout** | Thường không. | CONNECT_TIMEOUT/TIMEOUT | Không biết server có nhận request nếu đã qua giai đoạn gửi hay chưa. |
| **Read timeout sau upload** | Có thể chưa nhận HTTP status. | TIMEOUT | Server có thể đã commit: cần idempotency khi retry. |
| **HTTP 401** | Có. | HTTP_401 | Session/credential cần được xử lý theo policy. |
| **HTTP 403** | Có. | HTTP_403 | Không có quyền: không retry như lỗi mạng tạm thời. |
| **HTTP 404** | Có. | HTTP_404 | Có thể entity không tồn tại/không công khai; tránh rò rỉ tên/ID trong log. |
| **HTTP 409/412** | Có. | CONFLICT | Kiểm tra revision/ETag; không tự ghi đè. |
| **HTTP 429** | Có. | RATE_LIMIT | Tôn trọng Retry-After theo policy, tránh vòng retry nóng. |
| **HTTP 500–599** | Có. | HTTP_5XX | Lỗi server; retry có backoff và idempotency khi ghi. |
| **User cancellation** | Có thể không. | CANCELLED | Không tự phân loại là backend thất bại. |
| **JSON decoding error** | Thường đã nhận HTTP response. | DECODE_ERROR | API/schema không phù hợp; không log raw body. |

Các nhãn là **thiết kế minh họa**, không phải API tiêu chuẩn có sẵn ở OkHttp/URLSession. Một exception có thể gắn nhiều nguyên nhân; ví dụ UnknownHostException cũng xảy ra do hostname sai khi thiết bị vẫn online. **Mục tiêu là phân loại đủ hữu ích mà không cần thu thập raw exception message chứa URL.**

### 6.2. Không in toàn bộ Throwable/Exception theo mặc định

Một số lỗi thư viện có message:

~~~text
Unable to connect to https://api.example/reports/R-101?access_token=...
~~~

Vì vậy **Log.e(tag, "request failed", exception)** cũng có thể lưu **message/cause/stack context** chứa secret. Trong hệ thống telemetry thông thường, phát:

~~~text
operation=REPORT_DETAIL
error_category=CONNECT
status_code=null
duration_ms=1200
~~~

Khi cần stack trace để sửa crash, dùng **cơ chế crash diagnostics riêng**, có quyền truy cập và redaction/kiểm thử riêng; không giả định stack trace luôn vô hại. **Không gửi raw response body** vì server có thể trả thông tin cá nhân trong lỗi validation.

### 6.3. Retry cần có ngữ nghĩa nghiệp vụ

Không thể đưa mọi lỗi vào một hàm “nếu request fail thì thử lại 3 lần”. Với request ghi, điều quan trọng là **server có thể đã thực hiện**; retry phải mang **idempotency key ổn định** và logic kiểm tra phiên bản. Với GET idempotent theo contract, có thể retry theo loại lỗi mà vẫn chú ý đến cache, quyền và khả năng hủy.

Telemetry nên phân biệt:

~~~text
business_operation=REPORT_SYNC
network_attempt=2
retry_reason=TIMEOUT
retry_decision=BACKOFF
final_outcome=UNKNOWN_PENDING_CONFIRMATION
~~~

**UNKNOWN_PENDING_CONFIRMATION** khác với **FAILED_NOT_COMMITTED**. Khi timeout sau khi gửi dữ liệu, client chưa có bằng chứng request được hay chưa được commit. UI FieldNotes phải giữ **QUEUED/IN_FLIGHT/UNKNOWN** theo thiết kế thay vì thông báo “đã thất bại hoàn toàn” rồi tạo một report mới.

### 6.4. Mạng hiện tại không phải nguyên nhân chắc chắn

Android ConnectivityManager/NetworkCapabilities và iOS NWPathMonitor có thể cung cấp tín hiệu về đường mạng hiện tại. Chúng có ích để quyết định **khi nào nên thử lại**, nhưng không bảo đảm:

- DNS của domain cụ thể hoạt động.
- TLS được thiết lập thành công.
- Server cho phép tài khoản truy cập.
- Request đã commit hoặc response không bị mất.

Nếu ghi **network_class**, nên dùng enum ít giá trị và đánh giá quyền riêng tư; tránh thu tên Wi-Fi/SSID, địa chỉ IP, cell ID hoặc vị trí nếu mục tiêu chỉ là phân biệt offline với kết nối yếu.

## 7. iOS: URLSession và URLSessionTaskMetrics

**URLSession** cung cấp API networking của Apple, bao gồm async/await, completion handlers, delegates và background transfers trong những ngữ cảnh phù hợp. Để đo request, có thể dùng **URLSessionTaskMetrics**, không cần lấy request body hoặc dump toàn bộ **URLRequest**.

### 7.1. Những giá trị dễ làm lộ thông tin

Một URLRequest có thể mang:

- **url** với path chứa email/reportId và query chứa signed token.
- **allHTTPHeaderFields** gồm Authorization, Cookie và header tự tạo.
- **httpBody/httpBodyStream** là JSON, form credentials, ghi chú hoặc ảnh.
- **response headers** như Set-Cookie hoặc Location redirect chứa mã truy cập.
- **localizedDescription** của Error có thể kèm host/path, không được coi là an toàn tuyệt đối.

Vì vậy tránh:

~~~swift
// PHẢN DIỆN — không phát vào OSLog, analytics hay crash breadcrumb:
print(request)
print(request.allHTTPHeaderFields ?? [:])
print(String(data: responseBody, encoding: .utf8) ?? "")
print(error.localizedDescription)
~~~

Trong môi trường phát triển, bản thân debugger cũng có thể hiển thị những dữ liệu này. Chỉ inspect payload bằng tài khoản/dữ liệu giả trong môi trường cô lập, không chép từ phiên người dùng thật vào issue tracker.

### 7.2. Định nghĩa event an toàn bằng Swift

~~~swift
import Foundation

enum RequestOperation: String, Sendable {
    case reportList = "REPORT_LIST"
    case reportDetail = "REPORT_DETAIL"
    case reportSync = "REPORT_SYNC"
    case photoUpload = "PHOTO_UPLOAD"
    case sessionRefresh = "SESSION_REFRESH"
    case unknown = "UNKNOWN"
}

enum NetworkErrorCategory: String, Sendable {
    case timeout = "TIMEOUT"
    case connectivity = "CONNECTIVITY"
    case tls = "TLS"
    case cancelled = "CANCELLED"
    case decoding = "DECODING"
    case other = "OTHER"
}

struct NetworkAttemptEvent: Sendable {
    let operation: RequestOperation
    let method: String
    let attemptID: UUID
    let durationMs: Int
    let statusCode: Int?
    let errorCategory: NetworkErrorCategory?
}
~~~

Kiểu trên **không giữ URLRequest, Data, Header, Error hoặc response body**. Trong sản phẩm thật có thể dùng một **NetworkEventSink** riêng, chịu trách nhiệm sampling, lưu cục bộ và upload an toàn; event model không tự gửi request network.

### 7.3. Swift async/await: đo an toàn một HTTP attempt

~~~swift
import Foundation

protocol SafeNetworkEventSink: Sendable {
    func record(_ event: NetworkAttemptEvent) async
}

struct SafeURLSessionClient {
    let session: URLSession
    let sink: any SafeNetworkEventSink

    func data(
        for request: URLRequest,
        operation: RequestOperation
    ) async throws -> (Data, URLResponse) {
        let attemptID = UUID()
        let started = ContinuousClock.now

        do {
            let result = try await session.data(for: request)
            let elapsed = started.duration(to: .now)
            let milliseconds = Int(
                max(0, Double(elapsed.components.seconds) * 1_000
                    + Double(elapsed.components.attoseconds) / 1e15)
            )

            await sink.record(
                NetworkAttemptEvent(
                    operation: operation,
                    method: safeMethod(request.httpMethod),
                    attemptID: attemptID,
                    durationMs: milliseconds,
                    statusCode:
                        (result.1 as? HTTPURLResponse)?.statusCode,
                    errorCategory: nil
                )
            )
            return result
        } catch {
            let elapsed = started.duration(to: .now)
            let milliseconds = Int(
                max(0, Double(elapsed.components.seconds) * 1_000
                    + Double(elapsed.components.attoseconds) / 1e15)
            )

            await sink.record(
                NetworkAttemptEvent(
                    operation: operation,
                    method: safeMethod(request.httpMethod),
                    attemptID: attemptID,
                    durationMs: milliseconds,
                    statusCode: nil,
                    errorCategory: classify(error)
                )
            )
            throw error
        }
    }

    private func safeMethod(_ method: String?) -> String {
        switch method {
        case "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD":
            return method!
        default:
            return "OTHER"
        }
    }

    private func classify(_ error: Error) -> NetworkErrorCategory {
        if error is CancellationError {
            return .cancelled
        }
        guard let urlError = error as? URLError else {
            return .other
        }
        switch urlError.code {
        case .timedOut:
            return .timeout
        case .cancelled:
            return .cancelled
        case .secureConnectionFailed,
             .serverCertificateUntrusted,
             .clientCertificateRejected:
            return .tls
        case .notConnectedToInternet,
             .networkConnectionLost,
             .cannotFindHost,
             .cannotConnectToHost:
            return .connectivity
        default:
            return .other
        }
    }
}
~~~

**Đoạn mã dành cho môi trường Swift Concurrency hỗ trợ ContinuousClock**, cần kiểm tra compiler/target SDK và isolation của URLSession/client trong dự án thật. Ở đây **request có thể chứa token để thực hiện kết nối**, nhưng telemetry event **không giữ hoặc ghi** chúng. Phần đo duration được viết tường minh để minh họa đồng hồ monotonic; production có thể tách thành helper, đồng thời bảo vệ tính an toàn khi duration cực lớn và dữ liệu metric cần làm tròn.

**Một rủi ro thiết kế cần xét:** **await sink.record** trong đường trả kết quả có thể làm chậm request hoặc bị hủy cùng task. Sink production nên có API **nhanh, bounded và không ném lỗi**, tách riêng cơ chế upload telemetry để không khiến lỗi chẩn đoán biến thành lỗi nghiệp vụ. Nếu cần bảo đảm ghi một sự kiện tối thiểu, cân nhắc queue có quota/TTL; không có yêu cầu phải lưu mọi event bằng mọi giá.

**HTTP 4xx/5xx không mặc định throw** trong URLSession.data(for:): nếu đã có HTTPURLResponse, caller phải phân loại status theo use case. Đừng ghi mọi response thành “SUCCESS” chỉ vì URLSession không throw transport error.

### 7.4. URLSessionTaskMetrics cho DNS/TLS/transfer

URLSessionTaskDelegate có callback nhận metrics khi hệ thống thu thập được:

~~~swift
import Foundation
import OSLog

final class SafeMetricsDelegate: NSObject, URLSessionTaskDelegate {
    private let logger = Logger(
        subsystem: "com.example.fieldnotes",
        category: "network-metrics"
    )

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didFinishCollecting metrics: URLSessionTaskMetrics
    ) {
        let durationMs = Int(metrics.taskInterval.duration * 1_000)
        let httpStatus =
            (task.response as? HTTPURLResponse)?.statusCode ?? 0

        logger.info(
            "http_attempt duration_ms=\(durationMs) status=\(httpStatus)"
        )
    }
}
~~~

Đoạn ví dụ ghi **duration/status**, **không log request.originalRequest, task.currentRequest, URL hoặc headers**. Ở đây **status=0 nghĩa là chưa có HTTP status**, không phải một status code hợp lệ. Production nên biểu diễn “không có status” bằng field có kiểu rõ hơn; **os.Logger** có cơ chế kiểm soát privacy cho interpolation, nhưng vẫn phải dùng allowlist.

**URLSessionTaskMetrics** có thể chứa thông tin nhiều **transactionMetrics** cho các bước redirect/connection, với những mốc như fetchStartDate, domainLookupStart/End, connectStart/End, secureConnectionStart/End, requestStart/End, responseStart/End và thuộc tính network tùy phiên bản OS. Một mốc có thể là **nil** nếu giai đoạn không xảy ra hoặc không được đo; không trừ Date tùy tiện khi nil. Không ghi **resourceFetchType/remoteAddress** và các giá trị có thể liên kết người dùng nếu không có mục đích/đánh giá dữ liệu rõ.

**Delegate instance** có thể nhận nhiều task. Nếu cần gắn **operation** chính xác theo từng task, dùng một **registry thread-safe** ánh xạ taskIdentifier → operation enum/attemptID và dọn khi task hoàn tất; **không tra operation bằng cách log URL**. Các callback delegate có thứ tự và queue theo cấu hình URLSession; không giả định một dictionary mutable bình thường được truy cập an toàn từ mọi thread.

### 7.5. os.Logger: privacy annotations không thay thế tối thiểu hóa

~~~swift
import OSLog

let logger = Logger(
    subsystem: "com.example.fieldnotes",
    category: "network"
)

let operation = "REPORT_SYNC"
let statusCode = 503
let durationMs = 812

logger.info(
    "operation=\(operation, privacy: .public) status=\(statusCode) duration_ms=\(durationMs)"
)
~~~

Đây là **ví dụ chỉ dùng chuỗi operation do app chọn**, không nội suy URL hay token. Khi đưa một String bất kỳ vào logger với **privacy: .public**, nội dung có thể xuất hiện trong các bản ghi được chia sẻ. **Không gắn .public cho ID người dùng, path, query, session hoặc error.localizedDescription.** Ngay cả khi dùng **privacy: .private**, tốt nhất vẫn **không đưa secret vào thông điệp log**, vì dữ liệu riêng tư có chính sách thu thập/truy cập khác nhau theo môi trường.

Trong production, **operation** nên là một enum hoặc literal allowlist, không lấy từ server response thô rồi log public. OSLog có thể được thu thập và phân phối qua chẩn đoán thiết bị; cần biết ai có quyền xem/bản export chứa những trường nào.

### 7.6. Background URLSession và yêu cầu bền vững

Đối với upload ảnh lớn, iOS có thể dùng **background URLSession** trong phạm vi được OS hỗ trợ. Công việc có thể tiếp tục/hoàn tất khi giao diện không còn, và callback có thể đến lúc app được đánh thức.

Đừng nhét **signed upload URL**, tên ảnh chứa dữ liệu cá nhân hoặc toàn bộ request body vào local debug log để “ghi nhớ tác vụ”. Thay vào đó:

1. Repository lưu **outbox event/photoId/requestId** và trạng thái bền vững.
2. Background transfer được liên kết với **local event ID** qua metadata cục bộ được bảo vệ.
3. Khi nhận kết quả, ứng dụng chỉ phát **operation=PHOTO_UPLOAD, attempt status/duration, retry category**.
4. Tầng repository kiểm tra đúng **reportId, revision, account/session** trước khi đánh dấu ảnh đã đồng bộ.
5. Khi signed URL hết hạn, xin lại theo quyền hiện tại; không ghi URL cũ vào error log rồi gửi cho support.

**Không dùng Task.detached như bảo đảm background upload tiếp tục sau process termination.** Chọn URLSession background/BGTaskScheduler/cơ chế nền theo đúng loại công việc và giới hạn OS; telemetry cũng phải tuân theo những giới hạn đó.

## 8. Truy vết phân tán client–gateway–backend

Một request có thể đi qua nhiều thành phần:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as FieldNotes App
    participant API as API Gateway
    participant AUTH as Auth Service
    participant REPORT as Report Service
    participant DB as Database
    U->>APP: Nhấn đồng bộ R-101
    APP->>API: HTTPS POST + trace context ngẫu nhiên
    API->>AUTH: Xác thực token (không ghi token)
    AUTH-->>API: Account/permission result
    API->>REPORT: Request metadata + context
    REPORT->>DB: Commit với requestId nghiệp vụ
    DB-->>REPORT: Kết quả
    REPORT-->>API: HTTP status + response theo contract
    API-->>APP: HTTP status / ACK revision
    APP->>APP: Repository cập nhật trạng thái
    Note over APP,DB: Telemetry chỉ ghi operation, status, timing, trace ID; không ghi token/body
~~~

### 8.1. Correlation ID và W3C Trace Context

**Correlation ID** là mã ngẫu nhiên giúp ghép sự kiện thuộc cùng một request hoặc giao dịch. **W3C Trace Context** định nghĩa các header như **traceparent** và **tracestate** để truyền ngữ cảnh trace xuyên service; **OpenTelemetry** thường được dùng để tạo spans và xuất telemetry.

Ví dụ biểu diễn cấu trúc header:

~~~text
traceparent: 00-{trace-id-hex-32}-{span-id-hex-16}-01
~~~

Phần trong dấu ngoặc là **placeholder mô tả**, không phải header hợp lệ để copy nguyên vào request. **trace-id và span-id phải được sinh theo định dạng/độ ngẫu nhiên đúng chuẩn**, không nhét email, số điện thoại, reportId, access token hoặc JWT payload vào chúng. **tracestate/baggage** cũng có thể trở thành kênh lộ PII nếu ứng dụng đặt key tùy tiện: không đưa userId, địa chỉ, tên báo cáo hoặc token vào distributed baggage.

**Trace context được truyền qua HTTP header không phải dữ liệu xác thực.** Backend phải tự kiểm tra session/permission, không dựa vào trace ID để cấp quyền.

### 8.2. Không tin header correlation từ client như dữ liệu sạch

Nếu backend chấp nhận **X-Request-ID** hoặc **traceparent** từ một client bất kỳ:

- Kiểm tra **định dạng, kích thước, ký tự** và hạn mức.
- Không log nguyên văn chuỗi chứa **newline/control characters** gây log injection.
- Không cho phép giá trị quá dài hoặc malformed làm tăng chi phí telemetry.
- Nếu client không cung cấp hoặc giá trị không hợp lệ, sinh một ID mới ở boundary.
- Xác định rõ khi nào gateway **tiếp tục trace** và khi nào **tạo trace mới** theo trust boundary.

Không lấy **X-User-ID** hay **X-Tenant-ID** từ client không đáng tin để làm nhãn quyền truy cập; danh tính dùng cho authorization phải đến từ cơ chế xác thực/backend tương ứng.

### 8.3. Span names phải có cardinality thấp

Sai:

~~~text
span.name = "GET /reports/R-101?email=mai@example.test"
~~~

Tốt hơn:

~~~text
span.name = "HTTP GET /reports/{reportId}"
span.attribute["http.request.method"] = "GET"
span.attribute["http.response.status_code"] = 200
span.attribute["app.operation"] = "REPORT_DETAIL"
~~~

Tên/thuộc tính chính xác phải theo **semantic conventions của phiên bản OpenTelemetry** đang dùng. Không thêm **url.full, url.query, server.address, client.address, user.id** vào exporters mà chưa đánh giá dữ liệu; các instrumentation tự động có thể thu thêm thuộc tính ngoài dự kiến. Cần cấu hình **attribute allowlist/filter ở client, collector và backend**, không chỉ bên UI.

### 8.4. Sampling và liên kết log–trace

Không phải mọi request đều cần một trace đầy đủ:

- **Metrics** có thể tổng hợp từ nhiều request mà không lưu PII.
- **Sampling** theo tỷ lệ hoặc theo lỗi có thể giảm chi phí và lượng dữ liệu thu.
- Nếu dùng **tail-based sampling**, cần đánh giá collector sẽ tạm giữ dữ liệu gì trước khi quyết định.
- Một trace đã được sampling vẫn phải **an toàn về nội dung**, không cho phép “nếu hiếm thì được ghi body”.
- Không đưa request/trace IDs vào **metric labels**; chỉ dùng trong log/trace được kiểm soát.

Một **traceId ngẫu nhiên** có thể được gắn vào thông báo lỗi cho khách hàng dưới dạng **mã hỗ trợ giới hạn** nếu chính sách cho phép; không hiển thị token, query URL hoặc thông tin nội bộ. Mã hỗ trợ không được trở thành công cụ để bất kỳ ai tự tra cứu dữ liệu nhạy cảm mà không có kiểm tra quyền.

### 8.5. Xử lý redirects và dịch vụ bên thứ ba

Một request có thể redirect từ API sang CDN/upload endpoint. Khi đó:

- Không tùy tiện chuyển **Authorization/Cookie** sang host không được tin cậy.
- Không tự phát trace headers sang mọi host nếu có thể làm lộ khả năng liên kết các service.
- Không log **Location** header hoặc URL CDN có chữ ký.
- Cấu hình HTTP client/redirect policy theo bản SDK và trust boundary thực.
- Định nghĩa rõ span/operation nào được ghi và mối quan hệ call–redirect–attempt.

Nếu API trả **302** tới một URL có chữ ký một lần, việc xuất URL ấy vào hệ thống telemetry có thể biến log thành **kênh truy cập tệp**. Hãy log **REDIRECT_TO_UPLOAD_ENDPOINT** hoặc mã loại đích đã duyệt thay vì URL.

## 9. Backend, gateway, reverse proxy và telemetry collector

**Client không ghi secret** vẫn chưa đủ nếu gateway hoặc server tự động ghi full request line, query, body hoặc headers. Thiết kế phải nhất quán **end-to-end**.

### 9.1. Các vị trí có thể rò rỉ

~~~mermaid
flowchart LR
    APP["App logger"] --> SDK["Crash/Analytics SDK"]
    APP --> NET["HTTPS client"]
    NET --> LB["Load Balancer / CDN / Gateway"]
    LB --> API["API Service"]
    API --> DB["Database / Storage"]
    LB --> COL["Access Log / Collector"]
    API --> COL
    SDK --> COL
    COL --> DASH["Dashboard / Support Export"]
~~~

Ở mỗi ranh giới, đặt câu hỏi: **có tự thu raw URL/header/body không, dữ liệu được giữ ở đâu, ai có quyền đọc, bao lâu, xuất sang nhà cung cấp nào, có khả năng xóa khi sự cố không?**

### 9.2. Access logs thường chứa request target

Nhiều proxy/web server có access log mặc định gồm **request line** như **GET /api/reports/R-101?signature=... HTTP/1.1**, client address, user-agent và các trường khác. Dù ứng dụng Android/iOS chỉ ghi endpoint template, server vẫn có thể giữ raw query.

Để giảm rủi ro:

1. Không đặt secret hoặc PII trong query/path khi có thiết kế API an toàn hơn.
2. Cấu hình access log theo **allowlist**: method, route template, status, latency, correlation ID an toàn; tránh full query.
3. Rà soát **error logs** của framework, gateway/WAF, service mesh, load balancer và CDN.
4. Với upload/download signed URL, xem **chữ ký như credential**: không xuất nguyên văn.
5. Kiểm tra **tracing instrumentation tự động** có gắn full URL/error.stack không.

Một server error handler có thể vô tình trả về stack trace hay SQL query chứa dữ liệu: ngoài chặn log, API cần phản hồi lỗi **ngắn gọn, không lộ chi tiết nội bộ** cho client.

### 9.3. Telemetry processor không phải “lá chắn duy nhất”

Có thể dùng OpenTelemetry Collector hoặc một proxy kiểm soát để **lọc/xóa attributes** trước khi gửi vendor. Nhưng nếu dữ liệu thô **đã vào exporter queue, memory dump, tệp tạm hoặc collector log** trước khi được lọc, rủi ro vẫn tồn tại.

Áp dụng **phòng vệ nhiều lớp**:

- **Nguồn phát sinh:** schema allowlist, không đưa body/header/url.
- **SDK:** bộ lọc attributes/events và giới hạn kích thước.
- **Collector:** drop/redact thêm khi phát hiện khóa ngoài policy.
- **Backend/vendor:** RBAC, MFA, retention, encryption, export controls.
- **Kiểm thử định kỳ:** synthetic secrets/canary để phát hiện đường rò.

**Không để telemetry pipeline quyết định quyền đăng nhập hoặc trạng thái đồng bộ nghiệp vụ.** Nếu telemetry hỏng, network request hợp lệ và repository vẫn phải vận hành theo contract.

### 9.4. Tách dữ liệu vận hành với audit và nghiệp vụ

Ví dụ FieldNotes có hai loại sự kiện:

| Loại | Thông tin có thể cần | Quản lý |
| --- | --- | --- |
| **Network telemetry** | REPORT_SYNC mất 812ms, HTTP 503, attemptId ngẫu nhiên. | Retention ngắn, access theo vai trò vận hành, schema allowlist. |
| **Audit nghiệp vụ** | Tài khoản nào sửa biên bản nào và phiên bản nào, theo hợp đồng pháp lý/quy trình. | Nguồn audit riêng, quyền hạn chặt, chính sách lưu/xóa và mục đích rõ. |

Không sao chép audit event chứa định danh người dùng vào mọi trace/log rồi cho toàn đội kỹ thuật đọc. Nếu cần tương quan, dùng **khóa liên kết giới hạn scope và quyền truy cập**, không phải raw email hoặc số điện thoại.

### 9.5. Các trường lỗi từ server cũng cần kiểm duyệt

Ví dụ backend trả:

~~~json
{
  "code": "REPORT_CONFLICT",
  "message": "Version conflict for customer Mai, phone 09..."
}
~~~

Client **không được log nguyên message**; chỉ ghi **errorCode** từ allowlist, HTTP 409 và operation=REPORT_SYNC. UI có thể có cơ chế hiện thông báo phù hợp sau khi kiểm soát nội dung và localization; **hiển thị cho đúng người có quyền** là khác với **gửi vào telemetry cho mọi người quản trị**.

Nếu backend trả **request_id**, kiểm tra định dạng/kích thước trước khi đưa vào log; không dùng raw response message làm fallback operation name.

## 10. Trường hợp đặc biệt: ảnh, vị trí, GraphQL và signed URLs

Không ít ứng dụng chỉ quan tâm log JSON mà quên rằng **URL, metadata và tên tệp** cũng có thể chứa dữ liệu cá nhân. FieldNotes lưu ảnh minh chứng, tọa độ và ghi chú hiện trường; do đó rủi ro không chỉ nằm trong Authorization header.

### 10.1. Signed URL là một dạng credential có hạn dùng

Một upload/download URL có thể chứa query như **X-Amz-Signature, X-Goog-Signature, token, signature, policy hoặc expires** tùy dịch vụ. Người có URL đó có thể truy cập một đối tượng trong phạm vi mà chữ ký cho phép, cho tới khi hết hạn hoặc bị thu hồi theo cơ chế dịch vụ.

**Sai:**

~~~text
PHOTO_UPLOAD failed url=https://storage.example/objects/R-101/P-01?signature=SECRET&expires=...
~~~

**Đúng hướng:**

~~~text
operation=PHOTO_UPLOAD
storage_provider_class=OBJECT_STORE
upload_phase=PUT_OBJECT
status_class=5xx
attempt_id=random
duration_ms=1360
~~~

Không ghi **bucket/key/object path thô** nếu nó chứa ID khách hàng hoặc tên tệp có ý nghĩa riêng. Nếu cần tương quan lỗi tệp, dùng **photoId ngắn hạn đã được bảo vệ theo policy** trong một kho debug có quyền hạn chế, hoặc nhận diện bằng eventId nội bộ.

### 10.2. File name, MIME và EXIF

Tên ảnh có thể là **“Khách_hàng_A_địa_chỉ_X.jpg”**; EXIF có thể chứa **GPS hoặc thời điểm chụp**. Khi upload thất bại:

- Không ghi tên tệp, đường dẫn tuyệt đối, ảnh thumbnail hoặc EXIF ra telemetry.
- Có thể ghi **file type đã chuẩn hóa** (ví dụ JPEG/PNG/HEIC) nếu có mục đích; không tin MIME do client/user cung cấp nếu cần chính xác bảo mật.
- Có thể ghi **kích thước theo bucket** (như 0–1 MB, 1–5 MB, >5 MB) thay vì số byte chính xác, nếu chỉ cần đánh giá ảnh lớn.
- Nếu cần strip EXIF trước khi gửi ảnh để tuân thủ privacy policy, phải làm trong pipeline dữ liệu với chủ đích và kiểm thử; **strip EXIF không giải quyết ảnh chứa khuôn mặt/tài liệu nhạy cảm**.
- Với image processing failure, chỉ phát **error category** và attempt ID; không gửi bytes vào crash report.

Một tệp ảnh có thể hợp lệ để **được gửi tới backend nghiệp vụ có phân quyền**, nhưng không hợp lệ để **bị chép sang vendor telemetry**. Hai mục đích xử lý dữ liệu khác nhau.

### 10.3. Tọa độ, địa chỉ và thiết bị định danh

Các field như **latitude/longitude, SSID, BSSID, IP, advertising ID, installation ID, SIM/cell metadata** có thể làm người dùng hoặc địa điểm trở nên nhận diện được. Không ghi những field này chỉ vì chúng có sẵn trong request. Nếu sản phẩm cần chẩn đoán lỗi mạng theo khu vực, hãy chọn dữ liệu **ít chính xác hơn, được tổng hợp và tuân theo quyền/cơ sở xử lý**; không ghi GPS từng request vào dashboard.

Một **device installation ID ngẫu nhiên nhưng tồn tại hàng tháng** có thể theo dõi thiết bị lâu dài; không coi nó là “không có dữ liệu cá nhân” chỉ vì không có tên/email. Tương quan request nên dựa trên **attempt/trace IDs có vòng đời ngắn**, trừ khi sản phẩm có mục đích rõ ràng và policy đặc biệt.

### 10.4. GraphQL và endpoint dùng chung

GraphQL thường dùng một URL như **POST /graphql** cho nhiều nghiệp vụ. Ghi mỗi endpoint=/graphql không giúp phân biệt request, nhưng **log full query/variables** có thể làm lộ dữ liệu:

~~~graphql
mutation UpdateReport($reportId: ID!, $note: String!) {
  updateReport(id: $reportId, note: $note) {
    revision
  }
}
~~~

**Không log variables.reportId hoặc variables.note.** Có thể gắn **operationName đã được định nghĩa/allowlist**, ví dụ **UPDATE_REPORT**, và status/error category an toàn. Nếu operationName đến từ client không tin cậy, server cần kiểm tra độ dài, ký tự và map về danh sách được chấp nhận; không dùng một chuỗi query tùy ý làm metric label.

Đối với GraphQL response có **errors.path, extensions, message**, không chuyển nguyên object errors vào telemetry; có thể ghi **mã lỗi business từ allowlist**. GraphQL có thể trả HTTP 200 nhưng payload chứa application errors, nên **HTTP status một mình chưa đủ để kết luận nghiệp vụ thành công**.

### 10.5. File upload streaming và multipart

Với multipart/form-data, **Content-Disposition filename, form field names, boundary, file bytes** có thể chứa thông tin nhạy cảm. Một network logger đọc/serialize toàn body có thể:

- Làm cạn RAM khi tải tệp lớn.
- Thay đổi hành vi streaming hoặc one-shot body.
- Vô tình lưu ảnh của khách hàng vào tệp log.
- Kích hoạt upload trùng nếu logging layer gây lỗi và caller retry.

Để đo kích thước upload, có thể dùng **bucket hoặc số byte đếm tại tầng truyền dữ liệu được kiểm soát**, nhưng không giữ bản sao nội dung. **Không gọi RequestBody.writeTo(Buffer()) chỉ để debug**, đặc biệt với body một lần, streaming hoặc có side effects.

### 10.6. URL chứa tài khoản, path parameters và query tùy ý

Mặc dù token trong header an toàn hơn token trong URL xét nguy cơ log/proxy/history, **path parameters cũng có thể là dữ liệu cá nhân**. Đừng cho rằng chỉ cắt query là đủ. Một route như:

~~~text
/users/mai@example.test/reports/R-101
~~~

vẫn chứa email. Nên log:

~~~text
/users/{userId}/reports/{reportId}
~~~

Với URL không ánh xạ được vào route template an toàn, **chỉ ghi UNKNOWN_ROUTE** thay vì ghi “phần path còn lại”. Dù response 404, không nên tự thêm raw URL vào exception report để hỗ trợ khách hàng.

## 11. Telemetry trong ứng dụng offline-first và công việc nền

Trong ứng dụng di động, mạng có thể biến mất giữa request, app bị kill hoặc worker bị hệ thống dừng. Vì vậy cần tách **request attempt**, **ý định nghiệp vụ** và **trạng thái đồng bộ** để telemetry không dẫn tới kết luận sai.

### 11.1. State machine của đồng bộ

~~~mermaid
flowchart TD
    EDIT["Người dùng sửa biên bản"] --> TX["Transaction local + outbox event"]
    TX -->|Commit lỗi| SAVEERR["SAVE_FAILED_LOCAL"]
    TX -->|Commit OK| QUEUE["QUEUED"]
    QUEUE --> WORK["Worker được phép chạy"]
    WORK --> SEND["IN_FLIGHT: HTTP attempt"]
    SEND -->|ACK đúng revision| SYNC["SYNCED"]
    SEND -->|Timeout / 5xx| RETRY["RETRY_WAIT"]
    RETRY --> WORK
    SEND -->|401 cần đăng nhập| AUTH["AUTH_REQUIRED"]
    SEND -->|409/412| CONFLICT["CONFLICT"]
    SEND -->|403| DENIED["ACCESS_DENIED"]
~~~

**Network telemetry không được tự cập nhật syncState dựa trên “HTTP request đã được gửi”.** Repository phải hiểu ACK/version từ server theo hợp đồng và commit trạng thái. Ví dụ HTTP 200 có thể chứa một lỗi nghiệp vụ hoặc ACK cho revision cũ; cần parser/validation ở tầng dữ liệu.

### 11.2. Hai loại ID khi retry

Một ví dụ giả định:

~~~text
Biên bản: R-101, localRevision=5
Ý định gửi: outboxEvent=E-R101-v5
IdempotencyKey (ổn định): request-R101-v5

Attempt 1:
  attemptId=A-001
  errorCategory=TIMEOUT

Attempt 2:
  attemptId=A-002
  httpStatus=200
  ackRevision=5
~~~

**E-R101-v5/request-R101-v5 là tên minh họa**, không phải đề xuất đưa ID báo cáo vào key thực. Trong hệ thống thật, có thể dùng **ID ngẫu nhiên không mang nội dung nghiệp vụ** cho event/idempotency key. Idempotency key **không phải auth secret**, nhưng vẫn có thể là dữ liệu liên kết và cần bảo vệ, tránh log công khai.

Telemetry có thể ghi **attemptCount=1/2** và **operation=REPORT_SYNC**, trong khi repository biết **outboxEvent** nào được xác nhận. Nếu phải đối chiếu giữa backend và client, dùng trace/correlation ID an toàn cùng bảng ánh xạ nội bộ có quyền hạn chế.

### 11.3. Server đã commit nhưng response bị mất

~~~mermaid
sequenceDiagram
    participant APP as Mobile App
    participant WM as Background Worker
    participant API as API Server
    participant DB as Server Database
    APP->>WM: Queue event v5 (đã commit local)
    WM->>API: POST v5 + idempotencyKey K
    API->>DB: Commit v5
    DB-->>API: Thành công
    Note over API,WM: Response bị mất / timeout
    WM->>WM: Ghi TIMEOUT; vẫn QUEUED/UNKNOWN
    WM->>API: Retry POST v5 + cùng K
    API-->>WM: Kết quả đã xử lý trước đó
    WM->>APP: ACK v5 / repository cập nhật SYNCED
~~~

Vì request có thể **đã được xử lý** trước khi timeout, **Không ghi “server không nhận được biên bản”** khi chỉ có dấu hiệu timeout. Không tạo idempotency key mới trên retry cùng ý định.

### 11.4. Mã lỗi và trạng thái phải phản ánh từng giai đoạn

Một thiết kế telemetry tốt tách:

| Loại sự kiện | Phân biệt thế nào? |
| --- | --- |
| **LOCAL_COMMIT_OK** | Dữ liệu đã lưu trên thiết bị; chưa nói gì về server. |
| **NETWORK_ATTEMPT_STARTED** | Một HTTP call được bắt đầu; chưa có ACK. |
| **TRANSPORT_TIMEOUT** | Không có HTTP response xác nhận; outcome có thể chưa biết. |
| **SERVER_ACK_RECEIVED** | Nhận ACK từ server; repository cần xác minh revision/idempotency. |
| **REMOTE_SYNC_CONFIRMED** | Đã commit trạng thái SYNCED đúng revision. |
| **RETRY_SCHEDULED** | Worker sẽ thử lại khi điều kiện cho phép; không hứa giờ chính xác. |
| **AUTH_REQUIRED** | Cần phiên hợp lệ; không tự hiện credential UI trong background. |

**Chỉ báo đồng bộ** nên lấy từ **repository/outbox**, không lấy từ số lượng HTTP 2xx của hệ thống log. Một worker có thể gửi nhiều ảnh hoặc nhiều bản sửa trong một biên bản; “một request 200” không đồng nghĩa toàn bộ biên bản/ảnh đã đồng bộ.

### 11.5. Telemetry offline cũng có dữ liệu và quota

Khi thiết bị offline, SDK có thể lưu các sự kiện telemetry chờ gửi. Nếu lưu vô hạn, nó sẽ:

- Chiếm bộ nhớ/disk của người dùng.
- Tích lũy metadata về thói quen sử dụng trong nhiều ngày.
- Tạo tải mạng bất ngờ khi có kết nối.
- Trở thành một kho có thể bị đọc trong crash dump/backup hoặc điều tra thiết bị.

Nên áp dụng **bounded queue, TTL, sampling, batch compression phù hợp, mã hóa/bảo vệ nếu lưu dữ liệu có rủi ro, và xóa các event quá hạn**. Đừng giữ password/token dù chỉ “vài phút trong queue”. Khi người dùng logout hoặc xóa dữ liệu theo chính sách, xem xét tác động đối với event và dữ liệu liên kết còn nằm trên thiết bị.

### 11.6. Telemetry upload không được gây vòng lặp

Nếu mọi HTTP call đều log một event rồi event ấy lại tạo HTTP call tới telemetry collector, interceptor có thể tiếp tục ghi sự kiện cho chính collector:

~~~text
Telemetry event -> HTTP upload -> telemetry event -> HTTP upload -> ...
~~~

Hãy sử dụng **client riêng không cài interceptor nghiệp vụ**, hoặc đánh dấu allowlist rõ **DO_NOT_INSTRUMENT_TELEMETRY_TRANSPORT** tại tầng ứng dụng phù hợp. Các nền tảng observability thường có cơ chế loại trừ endpoint/exporter; kiểm tra cấu hình thực. Lỗi upload telemetry **không được rollback việc lưu biên bản**.

### 11.7. Trạng thái mạng và quyền truy cập sau đổi tài khoản

Tài khoản A có thể có worker đang gửi biên bản R-101, sau đó A logout và B login. Nếu callback của A đến muộn, không được:

- Đánh dấu biên bản của B là SYNCED chỉ vì cùng local index.
- Hiển thị ghi chú/ảnh của A trong màn hình B.
- Gửi outbox của A dưới token B.
- Đưa ID/tên người dùng A vào telemetry của phiên B.

Áp dụng **account/tenant scope + session generation + request/event IDs** ở repository và worker. Cần kiểm tra quyền ở server cho từng request, không dựa vào việc request có trace ID hợp lệ.

## 12. Quyền riêng tư, sự đồng ý và vòng đời dữ liệu chẩn đoán

Một network event không chứa mật khẩu vẫn có thể cho thấy **thời điểm, tần suất, địa điểm gần đúng hoặc hành vi sử dụng**. Thiết kế telemetry cần có quản trị dữ liệu, không chỉ hàm redaction.

### 12.1. Mục đích và phạm vi thu thập

Trước khi đưa một trường vào telemetry, trả lời:

1. **Mục đích cụ thể:** dùng để chẩn đoán crash, giảm lỗi sync hay đo hiệu năng?
2. **Tính cần thiết:** có cách tổng hợp/ít chính xác hơn mà vẫn đạt mục đích không?
3. **Nguồn dữ liệu:** từ UI, network response, sensor hay server?
4. **Người nhận:** đội vận hành, support, vendor observability hay đối tác?
5. **Thời hạn và quyền xóa:** giữ bao lâu, có hỗ trợ xóa theo yêu cầu/chính sách không?
6. **Quyền kiểm soát:** người dùng có cần thông báo, chọn tham gia/không tham gia hoặc thiết lập hệ thống nào theo khu vực/chính sách?
7. **Bảo vệ:** mã hóa khi truyền/lưu, RBAC, MFA, audit truy cập, chống xuất dữ liệu hàng loạt.

Quy định pháp lý khác nhau theo **quốc gia, loại dữ liệu, độ tuổi và mục đích**. Không áp một quy tắc consent cố định cho mọi app; đội sản phẩm phải đối chiếu quy định hiện hành và chính sách nội bộ. **Thỏa thuận xử lý dữ liệu với nhà cung cấp telemetry** cũng cần được xem xét, không chỉ cấu hình client SDK.

### 12.2. Xác định “diagnostic”, “analytics” và “tracking”

Một SDK có thể cung cấp cả crash diagnostics, product analytics và quảng cáo/tracking. Không trộn lẫn:

- **Diagnostics:** độ trễ, lỗi, tính ổn định theo phạm vi cần thiết.
- **Product analytics:** hành vi sử dụng tính năng, có nguy cơ liên kết sự kiện theo người.
- **Advertising/tracking:** chia sẻ/ghép thông tin giữa app/website theo định nghĩa chính sách nền tảng.

Nếu tích hợp SDK vào iOS, cần đánh giá các **privacy declarations, data collection disclosures và tracking requirements** theo bản SDK và App Store guidelines đang áp dụng; trên Android cần kiểm tra **Data safety form, permissions, Play policies** và hành vi SDK thực tế. **Không suy rằng mọi log kỹ thuật đều được miễn chính sách quyền riêng tư.**

### 12.3. Bảo vệ log local và remote

| Vị trí | Rủi ro | Kiểm soát |
| --- | --- | --- |
| **Android Logcat / iOS unified logging** | Bị xem khi debug, thu trong hệ thống chẩn đoán. | Chỉ metadata allowlist, không secret, không giữ logger thô trong release. |
| **SQLite/file telemetry queue** | Tồn tại lâu, backup hoặc lộ khi thiết bị bị xâm nhập. | TTL, bounded size, bảo vệ tệp, phân vùng scope và xóa theo policy. |
| **Crash report** | Tự thu breadcrumbs/URL/user attributes. | SDK scrubbers, allowlist, test với secret giả, quyền truy cập hạn chế. |
| **Collector/cloud backend** | Tập trung dữ liệu nhiều người dùng. | Encryption, RBAC, MFA, retention, export audit, region/vendor policy. |
| **Support bundle/HAR** | Dễ bị gửi qua email/chat/ticket. | Dùng bản đã làm sạch, expiry, quyền chỉ người xử lý cần. |
| **Ảnh/video màn hình debug** | Có thể lộ thông tin hiển thị, notification, mật khẩu. | Tài khoản thử, che nội dung, lưu/thu hồi theo quy trình. |

**Mã hóa log chỉ giảm nguy cơ truy cập trái phép**; nó không hợp pháp hóa việc thu thập secret không cần thiết. Nếu dashboard có quyền rộng, nội dung mã hóa trên disk vẫn bị lộ khi người được cấp quyền đọc.

### 12.4. Retention có thể khác giữa loại dữ liệu

Ví dụ chính sách **giả định**, không phải khuyến nghị pháp lý:

~~~text
Aggregate metrics: thời hạn theo nhu cầu vận hành đã phê duyệt.
Request traces: hạn ngắn hơn, sampling, không có PII.
Local diagnostic queue: quota + TTL + xóa khi lỗi kéo dài.
Security audit: kho riêng và thời hạn theo quy định hợp đồng.
Crash diagnostics: quyền truy cập hạn chế, kiểm tra thuộc tính SDK.
~~~

Không chọn mặc định **“lưu vô hạn vì giá cloud rẻ”**. Khi cần điều tra một sự cố hiếm, cân nhắc **tăng sampling trong một khoảng thời gian ngắn và giới hạn phạm vi**, thay vì bật log BODY cho toàn bộ người dùng.

### 12.5. Consent không thay thế bảo mật

Ngay cả khi người dùng chọn **“Chia sẻ dữ liệu chẩn đoán”**, ứng dụng vẫn không nên gửi password, token, ảnh cá nhân hoặc nội dung ghi chú vào vendor telemetry. Một cơ chế đồng ý chỉ có nghĩa trong phạm vi **thông tin được giải thích và quyền xử lý được phép**, không biến mọi nội dung có thể thu được thành an toàn.

### 12.6. Bật chẩn đoán nâng cao khi có hỗ trợ

Một số sản phẩm có luồng support cho phép người dùng **tự bật chế độ chẩn đoán ngắn hạn** khi gặp lỗi khó tái hiện. Cơ chế nên có:

- Phạm vi **operation hoặc screen** được xác định rõ.
- **Thời hạn tự tắt**, quota, sampling, không bao giờ bật BODY/secret logging.
- Mã hỗ trợ ngẫu nhiên, không gắn email công khai.
- Giao diện thông báo dữ liệu sẽ gửi, có quyền hủy theo chính sách.
- Kiểm soát người có thể bật từ xa, ký/cấu hình an toàn, không dùng remote flag thiếu xác thực.
- **Bằng chứng test** rằng chế độ chẩn đoán vẫn chỉ phát schema allowlist.

Chế độ “verbose” không có nghĩa cho phép bypass TLS, ghi OTP, dump SQLite, xuất ảnh hoặc thu token. Nếu đội hỗ trợ cần một ảnh cụ thể, đó phải là **quy trình nghiệp vụ/quyền riêng tư riêng**, không phải log mạng.

## 13. Threat model cho logging và quy trình xử lý sự cố rò rỉ

Việc theo dõi request là một **đường xử lý dữ liệu bổ sung**. Ngoài rủi ro mạng và API, cần đánh giá chính hệ thống chẩn đoán như một thành phần có thể bị lạm dụng.

### 13.1. Những mối đe dọa thực tế

| Mối đe dọa | Ví dụ | Hàng rào phòng vệ |
| --- | --- | --- |
| **Token exfiltration qua log** | Authorization được ghi trong HttpLoggingInterceptor Level.HEADERS. | Mặc định không log header, allowlist event, review dependencies. |
| **Signed URL leak** | URL ảnh có chữ ký được lưu trong gateway access log. | Không ghi raw URL/query, route template, TTL và quyền truy cập object phù hợp. |
| **PII qua exception** | Error.localizedDescription chứa email/URL; logger gửi crash. | Error enum/classification, không ghi raw Error/message; canary tests. |
| **Header/log injection** | Client gửi X-Request-ID chứa newline/JSON điều khiển. | Giới hạn định dạng và kích thước ID tại trust boundary, structured logging. |
| **High-cardinality / DoS telemetry** | UserId hoặc URL ngẫu nhiên thành metric label. | Enum labels, quota/rate limits, sampling và bounded queue. |
| **Cross-account disclosure** | Callback request A đến sau khi B đăng nhập, support trace nối lẫn. | Session generation/account scope, IDs ngắn hạn, phân vùng dữ liệu. |
| **Third-party SDK collection** | Analytics SDK tự thu path/query/body. | Inventory SDK, cấu hình scrub/opt-out, đánh giá vendor, tests. |
| **Support export leak** | Đính kèm HAR chứa cookie/password vào issue tracker công khai. | Tài khoản giả, công cụ làm sạch, kiểm tra thủ công trước chia sẻ. |
| **Debug TLS bypass shipped** | Release tin chứng chỉ tùy ý để proxy đọc traffic. | Tách build variants, kiểm tra network security config và ký phát hành. |
| **Overcollection theo thời gian** | Mọi request bị log liên tục cùng installation ID. | Mục đích rõ, retention, sampling, giới hạn quyền truy cập. |

### 13.2. Dữ liệu có thể rò qua thông báo hỗ trợ

Một người dùng gửi screenshot “Upload failed: https://...signed...” cho đội hỗ trợ. Nếu chính UI hiển thị raw exception message, request URL có chữ ký đã đi ra ngoài **trước khi logger chạy**. Cần phân tầng:

- **Thông điệp UI:** “Không thể tải ảnh lúc này. Hãy thử lại.”
- **Mã hỗ trợ:** chuỗi ngẫu nhiên/trace ID được cấp theo policy, không phải token.
- **Telemetry:** operation=PHOTO_DOWNLOAD, errorCategory=TIMEOUT, duration, status nếu có.
- **Server details:** kho chẩn đoán có quyền hạn chế, không bắt người dùng gửi ảnh/tệp/credential để sửa lỗi network.

Tạo UI error messages từ **mã lỗi được định nghĩa**, không hiển thị trực tiếp **response.error.message, exception.toString()** hoặc URL đang gọi.

### 13.3. Khi phát hiện token bị ghi vào log

Đây là **sự cố bảo mật thực sự**, không chỉ là bug formatting. Một quy trình xử lý theo mức độ ảnh hưởng:

1. **Ngăn thu tiếp:** tắt logger/raw interceptor/config gây rò trên các môi trường liên quan, triển khai fix có kiểm thử.
2. **Khoanh phạm vi:** xác định loại credential, môi trường, khoảng thời gian, các sink/collector/vendor/exports chịu ảnh hưởng và ai đã truy cập.
3. **Bảo vệ credential:** revoke/rotate **những token hoặc khóa có nguy cơ** theo loại, phạm vi và chính sách; nếu là token dài hạn, đánh giá ảnh hưởng rộng hơn. Không tự đăng token vào ticket để đối chiếu.
4. **Giữ bằng chứng an toàn:** thu metadata/chain of custody theo đội an ninh và yêu cầu pháp lý; không phát tán bản thô để nhiều người “cùng xem”.
5. **Xử lý bản sao:** làm việc với log collector, dashboard, crash vendor, backup/exports để hạn chế truy cập, xóa/giảm retention theo khả năng và quy định.
6. **Đánh giá thông báo:** phối hợp đội bảo mật/pháp lý sản phẩm về người bị ảnh hưởng, nghĩa vụ thông báo và mức độ sự cố.
7. **Ngăn tái diễn:** test synthetic secret trong các đường success/failure/redirect/background; review cấu hình release và quyền SDK.

**Xóa một dòng trong code không xóa các bản sao log đã gửi.** Tương tự, mã hóa disk chỉ giảm khả năng truy cập trái phép chứ không làm một token đã được người có quyền xem trở nên vô hại.

### 13.4. Không tự gửi dữ liệu nhạy cảm vào thiết bị của người dùng để debug

Một tính năng support kiểu “nhấn nút gửi toàn bộ cơ sở dữ liệu + tất cả request gần đây” có thể lộ biên bản, ảnh, credential, lịch sử vị trí và hàng đợi đồng bộ. Thay vào đó, sản phẩm nên tạo **diagnostics bundle đã giới hạn và được làm sạch ngay lúc sinh**, xem trước những nhóm dữ liệu sẽ chia sẻ và bảo vệ đường gửi.

Không cố thiết kế một hàm redact regex đơn giản chạy sau khi xuất **SQLite backup/HAR** rồi coi là đã an toàn: có thể còn bytes trong attachment, URL-encoded values, compressed payload, nested JSON hoặc metadata ảnh.

### 13.5. Tránh chạy lại request để tái hiện khi request có tác dụng ghi

Nếu support lấy request cũ từ log và bấm “replay” để thử, một POST/PATCH có thể **tạo thêm biên bản, thanh toán, gửi notification hoặc xóa dữ liệu**. Không xây công cụ replay trực tiếp từ production trace có raw auth và body. Sử dụng **backend sandbox/fake data**, requestId và isolation policy; nếu buộc phải tái hiện bằng production, cần thủ tục phê duyệt và bảo vệ riêng.

**Observability phải hỗ trợ điều tra mà không trở thành một đường thực hiện lại nghiệp vụ thiếu kiểm soát.**

## 14. Kiến trúc telemetry an toàn và khả năng mở rộng

### 14.1. Tách sink khỏi code networking

~~~mermaid
flowchart TD
    NET["OkHttp / URLSession"] --> MAP["Safe event mapper (allowlist)"]
    MAP --> SINK["SafeNetworkEventSink"]
    SINK --> LIMIT["Sampler / bounded queue"]
    LIMIT --> STORE["Optional protected local storage + TTL"]
    LIMIT --> LIVE["Aggregate metrics"]
    STORE --> EXPORT["Telemetry exporter có policy"]
    LIVE --> EXPORT
    EXPORT --> COL["Collector: filter + RBAC + retention"]
    COL --> DASH["Dashboard / alert"]
    NET -. "KHÔNG đưa sang sink" .-> SECRET["Raw URL / headers / body / credentials"]
~~~

**Điểm kiểm soát đầu tiên là safe event mapper**, không phải collector cuối chuỗi. Exporter không nên giữ nguyên request object trong một closure chờ phát lại; chỉ giữ bản sao immutable của các trường đã được cho phép.

### 14.2. Bounded queue và backpressure

Nếu thiết bị gặp lỗi mạng kéo dài, có thể phát hàng nghìn event trong mỗi phút. Một telemetry pipeline đáng tin cần:

- **Giới hạn số event và byte** trong memory/local storage.
- Chính sách **drop/sampling** khi quá tải, ưu tiên metrics tổng hợp hoặc error classes có giá trị.
- Không chặn **main thread**, HTTP interceptor hoặc repository transaction đợi telemetry upload.
- Không làm ảnh hưởng deadline của request nghiệp vụ khi collector lỗi.
- Ghi **telemetry_dropped_count** dạng metric tổng hợp nếu cần, không xuất event body để phân tích tại sao drop.
- Tránh vòng lặp exporter tự instrument chính request upload telemetry.

**Mất một số event chẩn đoán được kiểm soát tốt hơn là làm treo ứng dụng hoặc rò dữ liệu.** Tuy nhiên, audit bắt buộc có yêu cầu bền vững khác, phải được thiết kế như một kênh riêng, không dùng chung queue lossy này.

### 14.3. Sampling không làm lộ secret ít hơn nếu vẫn ghi payload

Nếu log nguyên URL có token cho 1% request, hệ thống vẫn có thể bị lộ token với xác suất đáng kể trong số lượng request lớn. **Sampling giảm lưu lượng, không thay thế data minimization.**

Mỗi event được sampling vẫn cần cùng **schema allowlist**. Một lỗi 500 hiếm nhưng có full body nhạy cảm vẫn không được phép tự động ghi body chỉ vì điều tra khó.

### 14.4. Alert dựa trên metric, điều tra bằng trace an toàn

Một dashboard ví dụ:

| Chỉ số | Ý nghĩa vận hành | Hành động khi bất thường |
| --- | --- | --- |
| Request success rate theo operation | Tỷ lệ thành công qua API và định nghĩa nghiệp vụ rõ. | Kiểm tra status class và lỗi decoder/authorization. |
| p50/p95/p99 duration | Phát hiện đuôi độ trễ tăng. | Mở trace ngẫu nhiên được sampling, xem network stage. |
| Timeout rate | Request chưa có response xác nhận. | Kiểm tra client network conditions, server latency, retries. |
| Retry attempts / final confirmation | Tìm retry storm và queue bị kẹt. | Kiểm tra backoff, outbox/ACK idempotency. |
| Auth required count | Phiên hết hạn hoặc lỗi refresh. | Kiểm tra session lifecycle, không ghi token. |
| Sync backlog age theo bucket | Biên bản đợi lâu dù có mạng. | Kiểm tra WorkManager/BGTask constraints và API. |

**Không coi số lượng HTTP 200 là success rate nghiệp vụ** nếu payload có lỗi hoặc server ACK không khớp revision. Metric “remote_sync_confirmed” nên phát từ repository sau khi xác minh ACK, trong khi “http_2xx_count” là chỉ số transport/protocol.

### 14.5. Không đưa email/ID cá nhân vào alert

Một alert nên có dạng:

~~~text
REPORT_SYNC p95 > ngưỡng vận hành đã định
Android release build, status class=5xx, sample trace=random-id
~~~

Không dùng:

~~~text
User mai@example.test tại tọa độ 10.x/106.x không upload được ảnh P-01
URL=https://storage...signature=...
~~~

Nếu đội hỗ trợ thực sự cần điều tra **một người dùng đã yêu cầu hỗ trợ**, hãy sử dụng **hồ sơ support có xác thực, quyền truy cập và mục đích rõ** để nối thông tin, không biến mọi alert thành lịch sử hành vi cá nhân.

## 15. Kiểm thử chính sách log bằng synthetic secrets

Một chính sách “không ghi token” chỉ đáng tin khi có test tự động và kiểm tra trên thiết bị. **Vì data leakage thường xảy ra ở đường lỗi**, cần thử success, HTTP error, timeout, redirect, JSON decode exception, background retry và crash.

### 15.1. Synthetic secrets là gì?

Trong môi trường test, cố ý gắn các chuỗi giả **dễ tìm**:

~~~text
CANARY_AUTH_DO_NOT_LOG_314159
CANARY_COOKIE_DO_NOT_LOG_271828
CANARY_SIGNED_URL_161803
CANARY_CUSTOMER_NAME_141421
CANARY_NOTE_TEXT_173205
CANARY_OTP_223606
~~~

Đây là **chuỗi giả do test tự tạo**, không phải mật khẩu hay token thật. Dùng chúng trong **Authorization/Cookie/query/body/response header/error message** rồi thu mọi output từ các logger/SDK cần kiểm tra. Yêu cầu là **không chuỗi canary nào xuất hiện trong telemetry output**. Đồng thời xác nhận metadata an toàn (status, operation, duration) vẫn hiện.

### 15.2. Kotlin: test interceptor với server giả

Ví dụ sử dụng **OkHttp MockWebServer**, JUnit và schema ở mục 4:

~~~kotlin
@Test
fun telemetryDoesNotContainCredentialsOrBody() {
    val events = mutableListOf<SafeAttemptEvent>()
    val sink = SafeNetworkSink { event -> events.add(event) }

    val server = MockWebServer()
    server.enqueue(MockResponse().setResponseCode(503))
    server.start()

    try {
        val client = OkHttpClient.Builder()
            .addInterceptor(SafeTelemetryInterceptor(sink))
            .build()

        val request = Request.Builder()
            .url(
                server.url(
                    "/v1/reports/R-101?token=CANARY_SIGNED_URL_161803"
                )
            )
            .header(
                "Authorization",
                "Bearer CANARY_AUTH_DO_NOT_LOG_314159"
            )
            .header(
                "Cookie",
                "session=CANARY_COOKIE_DO_NOT_LOG_271828"
            )
            .post(
                """{"note":"CANARY_NOTE_TEXT_173205"}"""
                    .toRequestBody("application/json".toMediaType())
            )
            .tag(
                NetworkOperation::class.java,
                NetworkOperation.REPORT_SYNC
            )
            .build()

        client.newCall(request).execute().use {
            assertEquals(503, it.code)
        }

        assertEquals(1, events.size)
        assertEquals(NetworkOperation.REPORT_SYNC, events[0].operation)
        assertEquals(503, events[0].statusCode)

        val output = events.joinToString("\n")
        for (secret in listOf(
            "CANARY_AUTH_DO_NOT_LOG_314159",
            "CANARY_COOKIE_DO_NOT_LOG_271828",
            "CANARY_SIGNED_URL_161803",
            "CANARY_NOTE_TEXT_173205",
            "R-101"
        )) {
            assertFalse(output.contains(secret))
        }
    } finally {
        server.shutdown()
    }
}
~~~

**Điều kiện:** cài dependency MockWebServer phù hợp phiên bản OkHttp, imports JUnit/OkHttp/RequestBody và dùng test runner đúng project. Đây là **test của SafeTelemetryInterceptor và sink in-memory**, không tự chứng minh những interceptor khác, gateway access logs, crash SDK hoặc OSLog cũng sạch. Cần test **toàn pipeline** ở các lớp tiếp theo.

**Quan trọng:** trong test này request vẫn chứa canary ở network input để kiểm tra chống rò, nhưng server giả xử lý cục bộ. **Không gửi canary hay secret thật đến domain công khai**. Nếu dùng test capture console, kiểm tra framework MockWebServer/test runner không vô tình in raw request khi một assertion fail.

### 15.3. Không dựa vào regex thay cho event schema

Một số đội tạo test như:

~~~text
assertFalse(log.contains("Authorization: Bearer "))
~~~

Chưa đủ vì token có thể nằm trong **query, Set-Cookie, JSON body, signed URL hoặc error.message**. Một bài test chất lượng:

1. Kiểm tra cấu trúc event chỉ chứa **các trường allowlist**.
2. Inject nhiều canary vào **mọi nguồn thông tin nhạy cảm**.
3. Thu mọi output thực của logging/exporter đã cấu hình.
4. Assert canary không xuất hiện trong **client logs, collector, support bundle** theo phạm vi test.
5. Kiểm tra **success/error/timeout/redirect/background retry** và không để logger tự throw.
6. Chạy trên **release-like configuration**, không chỉ debug unit test.

### 15.4. Swift: test sink và URLProtocol giả

Với URLSession trên iOS, có thể dùng một **URLProtocol subclass trong test** để mô phỏng HTTP responses, delay và error trong một **URLSessionConfiguration.ephemeral** tùy cấu hình; production client không cần thêm URLProtocol giả.

Ý tưởng một sink test:

~~~swift
actor CollectingSink: SafeNetworkEventSink {
    private var events: [NetworkAttemptEvent] = []

    func record(_ event: NetworkAttemptEvent) {
        events.append(event)
    }

    func snapshot() -> [NetworkAttemptEvent] {
        events
    }
}
~~~

Sau khi gửi một URLRequest giả chứa **Authorization = CANARY_AUTH...**, test có thể:

- Xác nhận response status/transport category.
- Đọc **await sink.snapshot()**.
- Biến events thành bản mô tả **chỉ gồm trường allowlist** rồi assert không có canary.
- Test một **URLSession timeout/cancellation** không đưa Error.localizedDescription vào event.
- Với **URLSessionTaskMetrics**, kiểm tra những mốc không có giá trị vẫn được xử lý an toàn.

**Không dùng một mock URLProtocol để kết luận URLSession background transfers, TLS thực và hệ thống os.Logger trên thiết bị cũng đã an toàn.** Cần kiểm tra riêng các lớp đó khi sản phẩm dùng chúng.

### 15.5. Test response error và lỗi decoder

Backend có thể trả một JSON lỗi chứa dữ liệu nhạy cảm:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Không hợp lệ cho CANARY_CUSTOMER_NAME_141421",
  "details": {
    "note": "CANARY_NOTE_TEXT_173205"
  }
}
~~~

Ứng dụng có thể parse **code=VALIDATION_ERROR** theo contract và hiển thị thông báo đã thiết kế, nhưng telemetry chỉ ghi **errorCategory=APPLICATION_VALIDATION** hoặc mã được duyệt. Không log toàn bộ body vì “đó là lỗi từ server” hoặc vì JSON decoder throw kèm snippet body.

### 15.6. Test header/path injection

Sử dụng dữ liệu giả:

~~~text
X-Request-ID: abc\r\nAuthorization: fake
Path: /reports/very-long-random-value...
Operation Name: REPORT_SYNC
~~~

Test boundary backend/gateway kiểm tra định dạng ID, chống log injection và metric cardinality. **Không đưa chuỗi chứa CR/LF trực tiếp vào một request HTTP thực tùy ý** nếu thư viện có thể từ chối hoặc gây ảnh hưởng không mong muốn; dùng unit/parser test và fake network phù hợp. Không dựa vào escape JSON đơn thuần để quyết định một header có được tin hay không.

### 15.7. Test telemetry không thay đổi nghiệp vụ

Một logger có thể phát sinh exception, chặn main thread, đầy queue hoặc không có kết nối tới collector. Hãy giả lập:

- Sink bị lỗi hoặc queue đầy.
- Collector HTTP 500/offline.
- App background/terminated.
- Ảnh lớn/response streaming.
- Nhiều request song song và retry.

**Kết quả mong đợi:** hành vi auth/network/repository vẫn đúng, không thêm retry nghiệp vụ chỉ vì lỗi logger, không tạo vòng lặp telemetry, không gây OOM. Event chẩn đoán có thể bị drop theo policy; dữ liệu nghiệp vụ đã commit không được mất vì telemetry unavailable.

## 16. Chẩn đoán một sự cố thực tế mà không cần đọc body

Một cách đánh giá hệ thống observability là thử giải quyết một sự cố chỉ bằng **dữ liệu đã được cho phép**, thay vì yêu cầu “bật full HTTP logging”.

### 16.1. Tình huống giả định

Trong FieldNotes, 25% thao tác **REPORT_SYNC** trên Android báo “Chưa đồng bộ” vào buổi sáng, trong khi iOS ít bị ảnh hưởng. Không thể xem nội dung biên bản hoặc token người dùng trong log. Đội vận hành có các metric và trace an toàn:

~~~text
Android release:
  operation=REPORT_SYNC
  http_status_class=5xx
  timeout_rate=12%
  p95_latency_ms=4800
  network_class=cellular

iOS release:
  operation=REPORT_SYNC
  http_status_class=2xx
  timeout_rate=1%
  p95_latency_ms=740
~~~

Đây là **số liệu giả** để minh họa quy trình, không phải thống kê thực tế. Những con số trên **chưa chứng minh Android client có lỗi**, vì nhóm người dùng, phiên bản app, endpoint, thiết bị hoặc đường mạng có thể khác nhau.

### 16.2. Quy trình điều tra theo tín hiệu

1. **Xác minh metric**: cùng operation, cùng cửa sổ thời gian, cùng định nghĩa success/timeout, cách sampling và số lượng mẫu đủ tin cậy?
2. **Kiểm tra phân phối theo app build/network class**, tránh metric chứa user ID/địa điểm chính xác.
3. **So trace timing**: DNS, connect, TLS, response headers, upload body hay backend service span nào chậm?
4. **So retry pattern**: số attempt và backoff; có client Android nào retry liên tục vì không nhận ACK?
5. **Xem backend health**: gateway 5xx, auth refresh failures, queue/DB contention, tốc độ xử lý file.
6. **Tái hiện trong lab** bằng MockWebServer/test server, mô phỏng timeout sau server commit.
7. **Kiểm tra dữ liệu nghiệp vụ** trong repository/outbox để phân biệt lỗi hiển thị với lỗi thực sự chưa xác nhận.
8. **Sửa nguyên nhân** rồi theo dõi tỷ lệ lỗi/p95 và test không rò dữ liệu sau khi triển khai.

Không cần hỏi người dùng gửi **Authorization header hoặc ảnh thật**; nếu cần mã để tra cứu, cung cấp **mã hỗ trợ ngẫu nhiên** và cơ chế tra cứu có quyền phù hợp.

### 16.3. Phân biệt DNS, TLS, backend và payload

| Bằng chứng an toàn | Khả năng | Bước tiếp theo |
| --- | --- | --- |
| DNS stage dài/UnknownHostException tăng | DNS/connectivity, domain config. | Kiểm tra resolver/đường mạng/host trong môi trường test. |
| TLS handshake errors tăng sau release | Trust store/certificate/cấu hình server. | Kiểm tra certificate chain, thời gian và môi trường; không bypass TLS. |
| Network connection tốt, response headers chậm | Backend/gateway processing hoặc đường uplink. | Xem spans gateway/service/DB; đối chiếu server metric. |
| HTTP 401 sau refresh | Session lifecycle/refresh race. | Kiểm tra token rotation/serialization của refresh, không log token. |
| HTTP 409 sau khi sync | Revision conflict. | Kiểm tra optimistic concurrency/ACK; không auto overwrite. |
| Upload timeout sau khi body đã gửi | Không biết commit đã xảy ra chưa. | Truy vấn trạng thái nghiệp vụ bằng ID được xác thực; retry idempotent. |
| Chỉ một build/OS bị lỗi | SDK/adapter thay đổi hoặc regression. | So cấu hình OkHttp/URLSession, dependency và release diffs. |
| Telemetry báo lỗi nhưng dữ liệu SYNCED | Logger phân loại sai hoặc sự kiện từ attempt cũ. | So attempt ID với repository ACK/version, không sửa DB dựa trên log. |

### 16.4. Debug theo từng tầng bằng cùng trace ID

Ví dụ trace tổng hợp an toàn:

~~~text
client:
  trace=TRACE-TEST-01
  operation=REPORT_SYNC
  attempt=2
  duration_ms=1800
  status=504

gateway:
  trace=TRACE-TEST-01
  route=/v1/reports/{reportId}/sync
  status=504
  duration_ms=1780

service:
  trace=TRACE-TEST-01
  stage=database_commit
  outcome=completed

repository:
  operation=REPORT_SYNC
  state=UNKNOWN_PENDING_CONFIRMATION
  retry_same_idempotency_key=true
~~~

**TRACE-TEST-01 là nhãn minh họa**, không phải traceparent đúng định dạng W3C. Việc service đã commit nhưng gateway trả 504 cho thấy client không được tự kết luận “server chưa xử lý”. Cần truy vấn/xác nhận qua API được bảo vệ, sau đó đồng bộ trạng thái đúng revision.

### 16.5. Khi telemetry không đủ: cải thiện instrumentation, không thêm secret

Nếu chỉ có status/duration vẫn chưa giải quyết được, hãy bổ sung **một field đã kiểm duyệt** như **stage=DNS/TLS/UPLOAD/WAIT_RESPONSE** hoặc **retryPolicy=EXPONENTIAL**, chứ không tự động ghi body. Thay đổi này nên có:

- Giả thuyết cụ thể cần kiểm tra.
- Hợp đồng dữ liệu và quyết định retention.
- Test synthetic secrets.
- Phạm vi build hoặc cohort rõ.
- Kế hoạch tắt/giảm sampling sau sự cố.

**Sự thiếu thông tin là tín hiệu để cải thiện thiết kế observability**, không phải lý do bỏ qua quyền riêng tư.

## 17. Ma trận kiểm thử từ client tới collector

Các ca kiểm thử cần có **môi trường thật hoặc fake đúng lớp**, và kết quả được đánh dấu **PASS/FAIL/NOT RUN**. Không tuyên bố đã kiểm tra một backend/vendor nếu chỉ test data class trên client.

| Mã | Kịch bản | Tiêu chí PASS và bằng chứng |
| --- | --- | --- |
| **N01** | OkHttp GET thành công với operation đã gắn tag. | Event chỉ có method, enum operation, 2xx, duration; không URL/header/body. |
| **N02** | Android POST chứa Authorization/Cookie/query/body canary. | Không canary trong sink/log output; request nghiệp vụ vẫn hoạt động. |
| **N03** | Android HTTP 401/403/409/500. | Status/class đúng, không log error response body hoặc exception message. |
| **N04** | DNS/TLS/timeout giả lập. | Phân loại phù hợp; không log host/path thô hoặc cause chứa secret. |
| **N05** | OkHttp redirect tới signed URL. | Không log Location, signed query hoặc chuyển auth sai host. |
| **N06** | Interceptor + HttpLoggingInterceptor từ thư viện khác. | Production không còn raw logger; review toàn bộ client instances. |
| **N07** | EventListener nhiều calls song song. | Timing không lẫn start time giữa requests; listener per call. |
| **N08** | Network Inspector/HAR trong lab. | File capture dùng dữ liệu giả; trước chia sẻ đã kiểm tra path/query/header/body. |
| **N09** | URLSession data task 2xx/5xx. | status/latency đúng; HTTP 5xx không bị coi là thành công nghiệp vụ. |
| **N10** | Swift URLError timeout/TLS/cancelled. | Chỉ enum lỗi, không localizedDescription/raw URL. |
| **N11** | URLSessionTaskMetrics thiếu một số timestamps. | Không crash, không ghi URL/remoteAddress ngoài policy. |
| **N12** | OSLog unified log/bản xuất diagnostics. | Không có canary token, signed URL, email, ảnh hoặc response body. |
| **N13** | iOS background upload hoàn tất sau app bị suspend. | Event gắn đúng local work, không log signed URL, ACK đúng revision. |
| **N14** | Ảnh JPEG/HEIC có EXIF GPS và tên chứa khách hàng. | Không log bytes/EXIF/path; nếu cần file size chỉ bucket đã duyệt. |
| **N15** | Multipart upload lớn. | Logger không đọc toàn body, không OOM hoặc thay đổi one-shot semantics. |
| **N16** | GraphQL query/variables chứa canary. | Chỉ operation enum/errorCode allowlist; không variables/body. |
| **N17** | Server validation error có tên/ghi chú. | Collector chỉ nhận error code/status, không raw message. |
| **N18** | Gateway access log có signed URL query. | Cấu hình đã bỏ query/PII; test file log của gateway. |
| **N19** | X-Request-ID bị gửi quá dài hoặc chứa control characters. | Boundary reject/regenerate, không log injection. |
| **N20** | Metric label nhận raw reportId/URL ngẫu nhiên. | Schema/collector loại bỏ field, không sinh cardinality cao. |
| **N21** | Traceparent/tracestate/baggage chứa dữ liệu không cho phép. | Propagation chỉ giữ context hợp lệ; baggage bị giới hạn/loại bỏ. |
| **N22** | Server commit, response timeout, client retry. | Giữ idempotency key, attempt IDs tách biệt, không duplicate effect. |
| **N23** | ACK revision 4 đến sau khi revision 5 được lưu. | UI/repository không đánh dấu revision 5 SYNCED. |
| **N24** | Token hết hạn giữa worker sync. | Queue giữ đúng scope, không log token, không gửi dưới tài khoản khác. |
| **N25** | Logout A, login B, callback A đến muộn. | Không log/hiển thị dữ liệu A trong phiên B trái quyền. |
| **N26** | Telemetry sink bị throw hoặc queue đầy. | Request nghiệp vụ không lỗi vì sink; drop theo policy, không vòng lặp. |
| **N27** | Thiết bị offline lâu, telemetry local queue phát triển. | Có giới hạn dung lượng/TTL/sampling, không giữ secret. |
| **N28** | Crash SDK có auto-breadcrumb HTTP. | Chỉ thông tin allowlist, không ghi full URL hoặc response/error text. |
| **N29** | Debug proxy CA chỉ có trong build thử. | Release không tin CA/bypass khác policy, dữ liệu test cô lập. |
| **N30** | Support export chứa request diagnostics. | Bundle chỉ có safe schema và được kiểm tra canary trước chia sẻ. |
| **N31** | Thay đổi cỡ chữ/rotation khi request pending. | Không phát log trùng do render hoặc mất state; operation counts phản ánh attempts thật. |
| **N32** | Nhà cung cấp telemetry/exporter không kết nối. | App tiếp tục hoạt động; queue bounded và không chặn UI. |

### 17.1. Thiết kế ma trận đại diện

Không cần chạy cả N01–N32 trong cùng một unit test. Phân bổ:

- **Unit tests:** schema allowlist, classifications, mapping error, report ID/template và synthetic secret assertions.
- **HTTP integration tests:** OkHttp MockWebServer/URLProtocol stub, redirect, exception, request body streaming.
- **Device/simulator tests:** Android Inspector/Logcat, iOS URLSessionTaskMetrics/os.Logger, background/suspend, privacy settings.
- **Backend/collector tests:** access logs, W3C Trace Context, OpenTelemetry filters, retention, vendor exporter.
- **Business end-to-end:** offline outbox, idempotency, revision ACK, session/account isolation.
- **Security tests:** malicious request ID, signed URL, support bundle, secret canary, roles/quyền truy cập.

Nếu một trường hợp chỉ thử với fake HTTP server, hãy nói rõ **không chứng minh mạng thật, TLS, proxy hay backend production**. Nếu chưa có quyền xem collector, ghi **NOT RUN/BLOCKED_BY_ACCESS**, không đoán kết quả từ giao diện client.

### 17.2. Kết quả test cần kèm gì?

~~~text
Test ID: N22
Platform: Android/iOS + OS/build + HTTP client version
Backend: Fake server with idempotency / staging / production-safe lab
Operation: REPORT_SYNC
Input: synthetic report / fake credential only
Interleaving:
  1. Send business request K; server commits
  2. Drop response; client observes TIMEOUT
  3. Retry with same K and new attempt ID
Expected:
  server_effect_count=1, repository state=SYNCED after valid ACK
  logs contain operation,status,latency; no token/body/URL
Actual: ...
Evidence: fake DB, collector event snapshot, test assertions
Status: PASS / FAIL / NOT RUN
~~~

Đối với các ca có secret, không đính kèm screenshot chứa credential còn hiệu lực. **Chỉ dùng chuỗi giả do test tạo**. Với end-to-end test trên thiết bị, ghi rõ phiên bản OS, build flavor, quyền/network conditions và chính sách dữ liệu đã dùng.

## 18. Bài thực hành: “Theo dõi được nhưng không làm lộ”

### 18.1. Dữ kiện học tập

Nhóm FieldNotes có hai ứng dụng native:

- **Android:** Kotlin, Retrofit/OkHttp, Room và WorkManager.
- **iOS:** SwiftUI/UIKit, URLSession, kho lưu local theo kiến trúc dự án và cơ chế background upload phù hợp.

Kỹ thuật viên thử nghiệm đăng nhập với một tài khoản giả rồi đồng bộ biên bản. Dữ liệu giả:

| Trường | Giá trị giả định |
| --- | --- |
| **Tài khoản thử** | tech.a@example.test |
| **Biên bản** | R-101, localId = local-R101, revision = 7 |
| **Ảnh** | P-01 có EXIF GPS giả và signed upload URL giả |
| **Nội dung ghi chú** | “Kiểm tra van tại vị trí nội bộ, cần thay phụ kiện.” |
| **Auth token** | CANARY_AUTH_DO_NOT_LOG_314159 (chuỗi giả) |
| **Cookie** | CANARY_COOKIE_DO_NOT_LOG_271828 (chuỗi giả) |
| **Signed URL marker** | CANARY_SIGNED_URL_161803 |
| **Server response** | 503 ở lần đầu, 200/ACK revision 7 sau retry |
| **Business request ID** | K7 (mã minh họa, được giữ cho cùng ý định) |
| **Network attempts** | A1 (HTTP 503), A2 (HTTP 200) |

**Tất cả là dữ liệu học tập**, không phải lệnh gọi API thật hoặc số liệu hiện trường. Không sử dụng mật khẩu/ảnh/tài khoản thật khi thực hành. Nếu triển khai, thay domain bằng local fake/staging được kiểm soát; không gửi canary lên một server công khai.

**Đề bài chính:** thiết kế và thử nghiệm khả năng quan sát cho hai lần gửi R-101, để nhóm kỹ thuật xác định nguyên nhân HTTP 503, lần retry và xác nhận server mà **không có credential, URL ký số, ghi chú hoặc ảnh** trong bất kỳ bản ghi chẩn đoán thông thường nào.

### 18.2. Nhiệm vụ A — Xây bảng dữ liệu cấm/cho phép

Từ bảng trên, hãy phân thành:

1. **Được ghi vào network telemetry:** operation, HTTP method/class, duration, attempt number, retry decision, route template, trace ID ngẫu nhiên.
2. **Chỉ xử lý ở repository/backend theo quyền:** reportId, note, photoId, user/account/tenant, revision, idempotency key.
3. **Không được đi vào debug telemetry:** Authorization, cookie, OTP, signed URL, ảnh/EXIF, request/response body và raw error messages chứa PII.

Với mỗi trường, nêu **mục đích, scope, thời hạn lưu và người có thể truy cập**. Giải thích tại sao một ID đã hash cố định vẫn có thể tạo lịch sử theo dõi cá nhân.

### 18.3. Nhiệm vụ B — Thiết kế event schema và API theo dõi

Tạo một event model Android hoặc iOS tương tự:

~~~text
operation: REPORT_SYNC
method: POST
endpointTemplate: /v1/reports/{reportId}/sync
attemptId: random
attemptNumber: 1
durationMs: measured
status: 503
errorCategory: HTTP_5XX
retryDecision: BACKOFF
~~~

Lưu ý **HTTP 503 là response, không phải transport exception**; có thể chứa status và errorCategory theo policy, nhưng không log body. Viết rõ **attemptId A1/A2 khác nhau** còn **business idempotency K7 giữ nguyên**.

Kiểm tra event không có field cho email, note, URL, headers, token hoặc full exception. Nếu cần gắn tracing, sinh trace ID theo định dạng và trust boundary phù hợp.

### 18.4. Nhiệm vụ C — Implement Android

Chọn Retrofit/OkHttp và hoàn thành:

1. Tạo enum **NetworkOperation**, kiểu **SafeAttemptEvent** và **SafeNetworkSink**.
2. Gắn operation tại nơi repository/use case tạo request bằng tag/metadata đáng tin.
3. Implement interceptor chỉ phát **method/status/duration/operation/attemptId**.
4. Nếu cần DNS/TLS phase, thêm EventListener per-call và đo thời điểm không chứa URL.
5. Không có HttpLoggingInterceptor Level.HEADERS/BODY trong production client.
6. Test với MockWebServer, canaries ở Authorization/Cookie/query/body và tình huống HTTP 503.
7. Cho sink giả bị lỗi; request nghiệp vụ vẫn không bị đổi kết quả chỉ vì telemetry.

Chỉ nhận PASS khi **kết quả test đã chạy** và không có canary trong output mà bài test thực sự quan sát.

### 18.5. Nhiệm vụ D — Implement iOS

Tạo **SafeURLSessionClient** hoặc wrapper tương đương:

1. Operation enum từ caller/use case, không suy đoán bằng log URL.
2. Đo duration bằng monotonic clock.
3. Phân nhóm URLError/cancellation và status code.
4. Ghi event qua sink/Logger không chứa URLRequest, Data hay raw Error.
5. Nếu cần task metrics, dùng URLSessionTaskMetrics với các mốc tùy chọn được kiểm tra nil.
6. Dùng URLProtocol fake test chứa synthetic credentials, rồi xác minh event không giữ secret.
7. Không tự bật network dump hoặc export sysdiagnose chứa tài khoản người thật.

Thử trên Simulator/thiết bị theo điều kiện iOS hỗ trợ, ghi rõ toolchain và API version; không coi một unit test là đã kiểm chứng background URLSession.

### 18.6. Nhiệm vụ E — Trace xuyên backend

Thiết kế đường:

~~~text
FieldNotes -> API Gateway -> Auth -> Report Service -> Database
~~~

Với mỗi tầng, xác định:

- Trace context nào được propagate và ở trust boundary nào phải kiểm tra.
- Span name/metric labels nào là **route template/enum**.
- Có access logger hoặc SDK tự ghi raw query/headers/body hay không.
- Collector nào lọc attributes ngoài schema.
- Ai có quyền xem traces và log, thời hạn lưu, quy trình support export.

**Không chèn token hoặc user ID vào traceparent/tracestate/baggage**. Nếu server đã có idempotency key, bảo vệ nó theo hợp đồng nghiệp vụ, không xem nó là trace ID tùy tiện.

### 18.7. Nhiệm vụ F — Retry offline và ảnh P-01

Giả sử lần gửi đầu trả 503, hệ thống đợi backoff rồi thử lại. Trước lần 2, mạng có thể thay đổi và người dùng có thể đóng app. Thiết kế:

1. Repository lưu **revision 7, ảnh P-01 và outbox K7** bền vững.
2. Worker dùng cùng **K7** cho retry của một ý định.
3. Network telemetry có **A1/A2** để phân biệt attempt nhưng không log **signed URL**.
4. Nếu request lần đầu đã được server commit nhưng response mất (trường hợp khó hơn 503), backend trả kết quả idempotent.
5. Chỉ chuyển **SYNCED** sau ACK hợp lệ cho revision 7 và các attachment bắt buộc.
6. Nếu A logout/B login trước retry, worker không gửi queue A bằng token B.

Hãy tạo một fake server mô phỏng **commit rồi timeout**, không chỉ mô phỏng lỗi trước khi gửi. Nếu chưa có backend idempotency, ghi rõ **không thể tuyên bố exactly-once effect** từ phía client.

### 18.8. Nhiệm vụ G — Kiểm tra canary end-to-end

Chọn ít nhất **10 ca** trong N01–N32, bắt buộc có:

- Android Authorization/Cookie/body canary.
- iOS URLRequest/URLSession error và privacy log.
- Gateway access log khi URL có signed query.
- GraphQL hoặc JSON validation error chứa PII giả.
- HTTP 503/timeout và retry với cùng idempotency key.
- Background upload/WorkManager hoặc iOS background URLSession.
- Telemetry collector không kết nối.
- Support export/crash breadcrumb.
- High-cardinality/malicious request ID.
- Đổi tài khoản hoặc thay đổi phiên.

Mỗi test phải ghi **môi trường, đầu vào, bước, expected, actual, evidence và PASS/FAIL/NOT RUN**. Nếu chỉ test in-memory sink Android, không được kết luận đã kiểm tra gateway, iOS hoặc vendor. Không tự kích hoạt thu log người thật để thu bằng chứng.

### 18.9. Nhiệm vụ H — Bàn giao runbook sự cố

Viết một runbook ngắn cho trường hợp **phát hiện Bearer token trong crash telemetry**. Tối thiểu gồm:

1. Tắt đường thu gây rò.
2. Khoanh môi trường/thời gian/loại token và các vendor bị ảnh hưởng.
3. Revoke/rotate theo phạm vi cần thiết.
4. Hạn chế quyền truy cập, xử lý bản sao và lưu bằng chứng an toàn.
5. Đánh giá thông báo, tuân thủ pháp lý/quy trình tổ chức.
6. Bổ sung regression test có synthetic secret và xác minh bản release.

Không yêu cầu người học đăng token hoặc nhật ký thô chứa token vào bài nộp.

### 18.10. Tự đối chiếu kết quả

Một lời giải có cơ sở:

- Từ **schema** đã loại bỏ nguồn dữ liệu nhạy cảm, không đợi regex lọc cuối pipeline.
- HTTP status, duration, operation, attempt ID đủ cho các bước điều tra chính.
- **Body, signed URL, Authorization, Cookie, OTP, ảnh, note, tọa độ** không xuất hiện trong log.
- API/client **không thất bại thêm** khi telemetry sink unavailable.
- Trace/correlation ID ngẫu nhiên, không trộn business reportId, userId hoặc auth token.
- Có kiểm tra **gateway/backend/vendor SDK** ngoài Android/iOS client.
- Offline retry giữ idempotency key và xác nhận revision trước khi báo synced.
- Có **test canary trên đường lỗi**, không chỉ success; môi trường chưa chạy được đánh dấu trung thực.

Một lời giải **không đạt**: bật OkHttp BODY/URLSession request dump trong release, che riêng Authorization header rồi kết luận đã an toàn, trong khi signed URL và ghi chú vẫn nằm trong raw URL/body.

## 19. Checklist trước khi phát hành tính năng theo dõi request

### 19.1. Schema, dữ liệu và mã nguồn

- [ ] Mỗi event chỉ có **trường allowlist**; không chứa raw URL, query, body, headers, cookies, token hoặc exception message.
- [ ] **Operation/endpoint template** được xác định từ router/enum đáng tin, không lấy từ chuỗi tùy ý.
- [ ] Attempt ID/trace ID là giá trị ngẫu nhiên, không chứa hoặc mã hóa userId/reportId.
- [ ] **Idempotency key** có mục đích nghiệp vụ riêng, không bị trộn với attempt ID hay ghi công khai.
- [ ] Metric labels có cardinality thấp; không dùng email, reportId, full URL, traceId.
- [ ] Logger không dùng **toString()** của Request/Response/Error để làm fallback.
- [ ] Không dùng blacklist regex như biện pháp bảo vệ duy nhất; event schema ngăn thêm field tùy tiện.
- [ ] Thông tin người dùng/biên bản, vị trí, ảnh/EXIF, tệp và signed URL không đi vào telemetry chung.
- [ ] Mọi thay đổi schema phải có review mục đích, quyền riêng tư, security và test tương ứng.

### 19.2. Android/iOS client

- [ ] Các OkHttp clients đã được kiểm kê; không có **HttpLoggingInterceptor HEADERS/BODY** ngoài môi trường test cô lập được kiểm soát.
- [ ] OkHttp Interceptor/EventListener không giữ bản sao body, response stream, Activity hoặc binding.
- [ ] EventListener per-call có trạng thái đo thời gian riêng và xử lý retry/redirect đúng ý nghĩa.
- [ ] URLSession wrapper/TaskMetrics không ghi URLRequest, URL, response Data hoặc raw Error.
- [ ] os.Logger dùng interpolation phù hợp và không đưa dữ liệu nhạy cảm vào thông điệp kể cả khi đánh dấu private.
- [ ] HTTP 4xx/5xx được phân loại riêng với transport failure; cancellation không bị gọi nhầm server error.
- [ ] Duration dùng monotonic clock; status null/không có response được thể hiện rõ.
- [ ] Logging không block UI/main thread/MainActor và không throw làm hỏng request nghiệp vụ.
- [ ] Crash/analytics/SDK bên thứ ba và WebView/hybrid bridges được rà soát cùng policy.
- [ ] Debug proxy, Network Security Config, user CA và certificate validation không bị bỏ sót trong cấu hình release.

### 19.3. API/backend và tracing

- [ ] Gateway/CDN/load balancer/access log đã được kiểm tra về **query, path, Cookie, Authorization, Location và signed URLs**.
- [ ] Backend không trả raw stack trace/SQL/message chứa PII cho client trong response lỗi thông thường.
- [ ] Traceparent/tracestate/baggage không chứa token/userId; đầu vào không đáng tin được validate.
- [ ] Spans dùng route template và semantic attributes đã kiểm duyệt, không mặc định gắn url.full.
- [ ] OpenTelemetry/collector/exporter filters được kiểm tra, không chỉ cấu hình trên giấy.
- [ ] HTTP request/response payload không bị tự động gửi sang vendor mà không có đánh giá dữ liệu.
- [ ] RBAC/MFA/retention/encryption/export audit áp dụng cho logs/traces và mọi support bundle.
- [ ] Có policy riêng cho **audit** cần định danh và **network telemetry** không cần định danh.
- [ ] Network errors và background retries không dùng log như nguồn sự thật của trạng thái nghiệp vụ.

### 19.4. Offline, đồng bộ và phiên

- [ ] Repository lưu biên bản/outbox bền vững; telemetry queue có vòng đời và quota riêng.
- [ ] **Saved locally** không bị nhầm với **server ACK/SYNCED**.
- [ ] Timeout không được coi là server chưa commit; retry ghi dùng idempotency đúng contract.
- [ ] ACK và revision được kiểm tra trước khi đánh dấu SYNCED; ảnh/attachment cũng có trạng thái phù hợp.
- [ ] Worker có backoff/constraints, không dùng telemetry HTTP failure để gây upload loop.
- [ ] Telemetry exporter không tự instrument request của chính nó gây đệ quy.
- [ ] Token hết hạn hoặc account đổi không làm lộ dữ liệu phiên cũ hoặc gửi dưới phiên mới.
- [ ] Không đưa token/ảnh/ghi chú vào WorkManager Data hoặc log của background task.
- [ ] Telemetry queue offline có **TTL, bounded size, policy drop** và xử lý logout/xóa dữ liệu thích hợp.

### 19.5. Kiểm thử, ứng phó sự cố và bàn giao

- [ ] Unit tests kiểm tra allowlist và synthetic secrets ở headers, URL, body, error message.
- [ ] Integration tests có HTTP 2xx/4xx/5xx, timeout, redirect, streaming, retry và cancellation.
- [ ] Android/iOS tests kiểm tra Logcat/OSLog/Network Inspector/TaskMetrics theo môi trường hỗ trợ.
- [ ] Có test gateway/collector/vender SDK, không tuyên bố end-to-end từ một in-memory sink.
- [ ] Có test server commit rồi timeout và idempotency khi retry.
- [ ] Có test metadata ảnh/EXIF, signed URL và GraphQL variables.
- [ ] Có test concurrency nhiều requests, account switch và Activity/scene recreation.
- [ ] Có test **telemetry sink unavailable** mà không làm app gián đoạn.
- [ ] Có test **release-like build** về logger phụ thuộc, trust config và privacy settings.
- [ ] Đã thiết lập thời hạn lưu, quyền truy cập, quy trình xóa và runbook khi token lọt vào log.
- [ ] Report ghi **PASS/FAIL/NOT RUN**, môi trường và bằng chứng cụ thể; không xem chưa chạy là thành công.

## 20. Tài liệu tham khảo

Các API networking/telemetry có thể khác theo phiên bản Android, OkHttp, Retrofit, Swift/iOS, OpenTelemetry và hệ thống collector. Khi triển khai, cần đọc tài liệu của **phiên bản đang dùng**, xác minh chính sách dữ liệu và thử bằng dữ liệu giả:

### 20.1. Android, OkHttp và Retrofit

- [OkHttp – Interceptors](https://square.github.io/okhttp/features/interceptors/) — phân biệt application/network interceptors, cơ chế retry/redirect.
- [OkHttp – Events](https://square.github.io/okhttp/features/events/) — EventListener, các giai đoạn kết nối và cách thu metric.
- [OkHttp – Recipes](https://square.github.io/okhttp/recipes/) — sử dụng OkHttpClient, timeout và request lifecycle.
- [Android Developers – Network Inspector](https://developer.android.com/studio/inspect/network-inspector) — công cụ theo dõi request trong môi trường Android Studio.
- [Android Developers – Network Security Configuration](https://developer.android.com/privacy-and-security/security-config) — trust anchors và chính sách bảo mật mạng theo cấu hình.
- [Android Developers – Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — bảo vệ dữ liệu và giảm rủi ro ứng dụng.
- [Android Developers – WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — durable/deferred work, constraints, retry và lifecycle.
- [Android Developers – App architecture](https://developer.android.com/topic/architecture) — UI, repository và source of truth.
- [Kotlin Coroutines – Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html) — xử lý hủy/timeout đúng ngữ nghĩa.

### 20.2. Apple, URLSession và diagnostics

- [Apple Developer – URLSession](https://developer.apple.com/documentation/foundation/urlsession) — request/response và background networking.
- [Apple Developer – URLSessionTaskMetrics](https://developer.apple.com/documentation/foundation/urlsessiontaskmetrics) — dữ liệu đo hiệu năng theo HTTP transaction.
- [Apple Developer – URLSessionTaskDelegate](https://developer.apple.com/documentation/foundation/urlsessiontaskdelegate) — các callbacks theo task/metrics và lifecycle.
- [Apple Developer – Logger](https://developer.apple.com/documentation/os/logger) — unified logging và kiểm soát quyền riêng tư của giá trị nội suy.
- [Apple Developer – URLProtocol](https://developer.apple.com/documentation/foundation/urlprotocol) — lớp tùy biến giao thức cho môi trường test khi thích hợp.
- [Apple Developer – NWPathMonitor](https://developer.apple.com/documentation/network/nwpathmonitor) — theo dõi trạng thái đường mạng, không phải bằng chứng server đã commit.
- [Apple Developer – BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — cơ hội công việc nền theo chính sách hệ thống.
- [Apple Developer – App privacy details](https://developer.apple.com/app-store/app-privacy-details/) — khai báo các loại dữ liệu app/SDK thu thập và sử dụng.

### 20.3. Tracing, logging và quyền riêng tư

- [W3C – Trace Context](https://www.w3.org/TR/trace-context/) — traceparent/tracestate và truyền ngữ cảnh tracing.
- [OpenTelemetry – Documentation](https://opentelemetry.io/docs/) — log, metric, trace, instrumentation, collector/exporters.
- [OpenTelemetry – Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — thuộc tính/naming theo phiên bản và lưu ý về cardinality.
- [OpenTelemetry – Security](https://opentelemetry.io/docs/security/) — bảo vệ telemetry pipeline và dữ liệu nhạy cảm theo các tài liệu hiện hành.
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — loại dữ liệu không nên log, chống injection, giám sát và bảo vệ log.
- [OWASP – REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — HTTP/API security, authorization và thông tin nhạy cảm.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — ý nghĩa HTTP methods/status codes và đặc tính của các request.
- [Google Play – Data safety requirements](https://support.google.com/googleplay/android-developer/answer/10787469) — khai báo dữ liệu thu thập/chia sẻ theo hướng dẫn nền tảng.
- [MDN – HTTP Authentication](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Authentication) — bối cảnh Authorization và cơ chế xác thực HTTP.

### 20.4. Nguyên tắc tự đánh giá

Trước khi thêm một dòng log, hãy hỏi:

1. **Nếu người lạ đọc được dòng này, họ có thể chiếm phiên, tải ảnh hoặc suy ra thông tin cá nhân không?**
2. **Có thể thay dữ liệu gốc bằng enum/route template/status/duration mà vẫn debug được không?**
3. **Một interceptor/SDK/gateway khác có thể ghi thêm thông tin ngoài schema không?**
4. **Nếu HTTP timeout, mình biết request đã commit hay chưa?**
5. **Nếu telemetry collector lỗi, app có còn lưu và đồng bộ dữ liệu đúng không?**
6. **Nếu user đổi tài khoản, event/callback cũ có bị lẫn sang phiên mới không?**
7. **Có bằng chứng synthetic secret tests và release-like configuration, hay chỉ có lời cam kết trong tài liệu?**

**Kết luận:** Theo dõi request an toàn là thiết kế **tín hiệu chẩn đoán có giới hạn**, không phải sao chép mọi thứ qua một logger. Trên Android, OkHttp Interceptor/EventListener có thể đo operation, status, duration và network stages; trên iOS, URLSessionTaskMetrics và os.Logger cung cấp công cụ tương tự. Trên toàn hệ thống, cần **allowlist ở nguồn, trace context không mang PII, kiểm soát gateway/collector/vendor, retention/quyền truy cập và kiểm thử canary**. Với ứng dụng ngoại tuyến, việc phân biệt attempt, idempotency, revision và server ACK còn giúp đội phát triển điều tra request thất bại mà không làm lộ token hay dữ liệu cá nhân — và không đánh đổi tính đúng đắn của dữ liệu chỉ để có thêm log.
