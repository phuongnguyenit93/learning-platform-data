# Theo dõi request, payload và lỗi kết nối trong môi trường debug

Ứng dụng di động có thể hiện “Không thể đồng bộ” nhưng nguyên nhân thực lại nằm ở nhiều chỗ: nút Lưu chưa tạo request; URL trỏ nhầm máy chủ; thiết bị không phân giải được DNS; TLS từ chối chứng chỉ; server trả HTTP 503; JSON có cấu trúc khác DTO; hoặc server đã xác nhận nhưng SQLite chưa commit trạng thái. Nếu chỉ nhìn một dòng `IOException` hay `Failed to fetch` trong giao diện, chúng ta dễ sửa nhầm tầng và làm lỗi khó tái hiện hơn.

Bài **“Theo dõi request, payload và lỗi kết nối trong môi trường debug”** thuộc chương **Gỡ lỗi và chẩn đoán** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi là phát triển, kiểm thử và phát hành ứng dụng Android/iOS native, bao gồm SDK mạng, vòng đời ứng dụng, lưu trữ offline, công việc nền, quyền truy cập và các trường hợp đánh giá giải pháp đa nền tảng. Trọng tâm: **thu thập dấu vết đủ để kết luận request được gửi tới đâu, payload có đúng hợp đồng không, lỗi xảy ra trước hay sau HTTP response, và UI/local store có xử lý nhất quán không**. Mọi hoạt động quan sát phải được giới hạn trong môi trường debug/test có quyền và bảo vệ dữ liệu nhạy cảm.

> **Nguyên tắc chẩn đoán:** phân biệt **sự kiện được quan sát**, **giả thuyết** và **kết luận đã được kiểm chứng**. “Timeout” không chứng minh server chưa commit. HTTP 200 không chứng minh đã parse và lưu local thành công. Proxy nhìn thấy request không chứng minh backend đã xử lý đúng nghiệp vụ. Không bật ghi toàn bộ token/body chỉ để tìm lỗi nhanh.

## 1. Mục tiêu học tập và chuẩn đầu ra

Sau bài này, người học có thể:

1. Vẽ đường đi từ thao tác UI qua repository, HTTP client, DNS/TCP/TLS, máy chủ, parser, database tới trạng thái UI.
2. Phân biệt `request ID`, `operation ID`, `trace ID`, `attempt ID` và session/account scope khi liên kết nhiều logs.
3. Theo dõi HTTP method, route template, status, retry, thời lượng, request/response size và kết quả mà **không ghi dữ liệu nhạy cảm**.
4. Kiểm payload contract: JSON schema, content type, charset, compression, multipart boundary, file upload, Unicode và idempotency headers.
5. Phân loại lỗi **trước HTTP**, **HTTP status**, **parse/validation**, **local commit** và **UI state**, thay vì gộp tất cả thành “mất mạng”.
6. Dùng Android Logcat/Android Studio Network Inspector, OkHttp/Retrofit interceptors và EventListener đúng giới hạn.
7. Dùng Xcode/Console, URLSessionTaskMetrics, URLProtocol test fixtures và hệ thống logging iOS để truy dấu mà không lộ token/body.
8. Chẩn đoán DNS, TCP, TLS trust, redirect, proxy, certificate pinning, ATS/Android network security config và mạng đổi trạng thái.
9. Tái hiện timeout, HTTP 503, HTTP 401/409/429, response malformed, connection drop và trường hợp **server commit nhưng client không nhận ACK**.
10. Viết test plan, biểu mẫu chẩn đoán và checklist để phân biệt lỗi client, server, thiết bị, cấu hình và dữ liệu offline.

## 2. Tình huống xuyên suốt: báo cáo hiện trường `NOTE-508`

Ta dùng ứng dụng giả định **Nhật ký hiện trường**. Kỹ thuật viên có thể tạo báo cáo offline, rồi đồng bộ lên API debug để nhận mã trên server. Tất cả URL, tài khoản và nội dung bên dưới là **fixture của bài học**, không dùng tài khoản hay máy chủ sản xuất.

### 2.1. Dữ liệu cố định

| Thành phần | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Account đang đăng nhập | `test-A` | Scope của note, queue và request |
| Account khác dùng test rò dữ liệu | `test-B` | Không được xem/gửi note A |
| Local note ID | `NOTE-508` | Bản ghi tạo trên thiết bị |
| Nội dung | `Kiểm tra bơm cấp nước số 2` | Unicode để kiểm encode |
| Trạng thái local lúc offline | `READY` | Bản nháp + outbox đã commit |
| Operation ID | `op-508` | Sinh một lần cho thao tác Save, giữ qua retries |
| Attempt 1 | `attempt-01` | Một lần gửi qua mạng |
| Attempt 2 | `attempt-02` | Retry sau lỗi có thể xảy ra |
| API test base URL | `https://api-debug.example.test` | Domain tài liệu, **không giả là endpoint có thể truy cập** |
| Route | `POST /v1/notes` | Upload note |
| Header tương quan | `X-Client-Request-Id: req-508-01` | Một network attempt |
| Trace | `trace-508` (nhãn tài liệu) | Dùng minh họa ý tưởng, **không phải trace-id W3C hợp lệ** |
| Deadline request | 8 giây theo fixture | Timeout policy của app, không phải mặc định OS |
| Body size | 128 byte giả định riêng ở bảng timeline | Ví dụ, không dùng làm byte thực của JSON trong bài |
| Kết quả accepted giả định | HTTP 201, server note `srv-508`, revision 1 | ACK nếu đúng response contract |

**Lưu ý:** giá trị hostname `example.test` là tên dành cho ví dụ, không nên dùng để thực hiện test DNS/TLS kết nối Internet thật. Với integration tests, dùng local mock server hoặc một staging host được đội phát triển cấp quyền và cấu hình riêng.

### 2.2. Ba loại định danh cần phân biệt

```text
User taps Save once:
  accountScope    = test-A
  localNoteId     = NOTE-508
  operationId     = op-508          # stable across retries

Network attempt 1:
  requestId       = req-508-01      # new per attempt
  attemptId       = attempt-01
  operationId     = op-508

Network attempt 2:
  requestId       = req-508-02      # different request
  attemptId       = attempt-02
  operationId     = op-508          # unchanged operation
```

**Operation ID** xác định ý định nghiệp vụ để backend deduplicate; **request/attempt ID** xác định từng lần gọi HTTP. Một **trace ID** hợp chuẩn dùng để nối span giữa client, gateway, backend và DB khi hạ tầng quan sát hỗ trợ; không nên đưa nội dung form/email/token vào các ID. Với W3C Trace Context, `traceparent` phải có định dạng và entropy đúng chuẩn, không truyền literal `trace-508` như header thật.

### 2.3. Các nhánh chẩn đoán độc lập

| Nhánh | Input điều khiển | Câu hỏi chính |
|---|---|---|
| **A — Thành công** | Local Save → POST → 201 + receipt → DB commit | Đã đi đủ các tầng và ACK chưa? |
| **B — HTTP 503** | POST nhận response 503 | Đây có phải lỗi kết nối không? Có retry không? |
| **C — DNS lỗi** | Tên host không phân giải được | Request có đến TCP/TLS/server chưa? |
| **D — TLS lỗi** | Chứng chỉ không được tin cậy/pin mismatch | Có HTTP status không? Cấu hình trust nào sai? |
| **E — ACK mất** | Backend commit nhưng response bị drop | Timeout có đồng nghĩa chưa lưu không? |
| **F — Payload lỗi** | JSON thiếu field hoặc content type sai | Server 400/415 hay parser local lỗi? |
| **G — Phiên cũ** | A logout, B login, response A về muộn | Có ghi lẫn dữ liệu/token không? |

Các nhánh là **kịch bản riêng biệt**, không được cộng “HTTP 503 + DNS lỗi + TLS lỗi” vào cùng một attempt rồi khẳng định tất cả đã xảy ra; nếu DNS fail thì chưa thể có response HTTP của request đó. Một HTTP 503 có nghĩa có **HTTP response** được nhận từ một HTTP-speaking hop (server/proxy/gateway), nhưng chưa tự xác định hop nào phát status.

## 3. Bản đồ request: biết lỗi nằm ở đoạn nào

```mermaid
flowchart TD
    A["UI Save / Sync button"] --> B["Use case validates + persists outbox"]
    B --> C["Worker / repository builds HTTP request"]
    C --> D["DNS lookup or cached name"]
    D --> E["Connection: TCP or QUIC depending on protocol"]
    E --> F["TLS handshake / trust / proxy tunnel"]
    F --> G["Request headers + body sent"]
    G --> H["Gateway / load balancer / API server"]
    H --> I["HTTP status + body + receipt"]
    I --> J["Decode / schema validation"]
    J --> K["Local DB transaction / outbox ACK"]
    K --> L["UI state observed"]
    D --> X["DNS error: no HTTP status"]
    E --> Y["Connect/route error: no HTTP status"]
    F --> Z["TLS/trust error: no HTTP status"]
    I --> R["4xx/5xx response: HTTP-level failure"]
    J --> S["Parse failure after HTTP response"]
    K --> T["DB commit failure after remote success"]
```

### 3.1. HTTP response, transport failure và nghiệp vụ

| Quan sát | Đã biết | Chưa thể suy |
|---|---|---|
| Không có request trong app log | Có thể chưa trigger/observer sai | Server chắc chắn không nhận (thiếu chứng cứ) |
| DNS lookup fail | Không resolve host trên đường đi đó | Máy chủ API đang chết |
| Connect timeout/refused | Không thiết lập connection theo thử nghiệm đó | Chứng chỉ hoặc JSON sai |
| TLS trust error | Kênh HTTPS không hoàn tất xác minh trust | Endpoint trả HTTP 401/503 |
| HTTP 401 | Một HTTP endpoint từ chối auth | “Mất mạng” hoặc mật khẩu chắc chắn sai |
| HTTP 403 | Response từ chối quyền theo contract | User cần retry 100 lần |
| HTTP 409/412 | Có xung đột/precondition failure | Payload phải ghi đè để thành công |
| HTTP 429 | Server/gateway yêu cầu rate limiting | Client cần gửi ngay request mới |
| HTTP 503 | Một hop HTTP tạm thời không phục vụ | Backend chắc chắn chưa commit nghiệp vụ |
| HTTP 201 + body malformed | Network/HTTP đã trả status | App đã parse/commit local thành công |
| HTTP 201 + DB write fail | Remote có thể đã commit | Local outbox đã SYNCED |
| Request timeout sau POST | Client không nhận response đúng hạn | Server chưa từng nhận hoặc đã rollback |

### 3.2. Bốn trạng thái không được gộp làm một

```text
SENDING_REQUEST:
  request đang diễn ra, chưa có response outcome

HTTP_ACCEPTED:
  server/gateway trả HTTP 2xx và receipt hợp lệ theo API

LOCALLY_CONFIRMED:
  receipt + state được commit bền vào local DB

VISIBLE_SYNCED:
  UI đã quan sát local state được confirm;
  không chỉ thấy callback network thành công
```

Nếu app trả “Đã đồng bộ” ngay khi `enqueueWork()` xong, lỗi nằm ở **logic trạng thái**, không phải TLS. Nếu OkHttp/URLSession báo HTTP 201 nhưng local transaction fail, phải giữ outbox và cho reconcile lại; không xóa note vì “server đã có rồi”.

### 3.3. Chẩn đoán theo câu hỏi, không theo cảm giác

Trước khi mở proxy hoặc thêm println:

1. **Vừa thực hiện hành động gì?** Màn hình nào, account scope nào, có pending worker hay không?
2. **Request được tạo chưa?** App event, operation ID, request ID, attempt number.
3. **Đường đi network tới đâu?** DNS/connect/TLS/headers/body/response theo dấu vết có sẵn.
4. **Có HTTP status không?** Nếu có, status, route, response class, `Retry-After`.
5. **Payload nào được xây?** Schema và metadata an toàn: field names, types, lengths, attachment MIME/size; không raw secrets.
6. **Response đã parse chưa?** JSON/schema validation/cancellation.
7. **Local state đã commit chưa?** Database revision/outbox status.
8. **UI hiển thị gì?** UI có thể stale, loading hoặc map sai error.
9. **Có retry/redirect nào khác?** Những attempts có request IDs và operation ID liên hệ ra sao?

### 3.4. Quan sát từ ba phía

- **Client:** action event, network call lifecycle, local DB/outbox, error mapping, UI state.
- **Gateway/server:** access logs, trace/span, authentication decision, request validation, idempotency ledger, response status.
- **Môi trường mạng:** Wi-Fi/cellular, DNS resolver, proxy/VPN/captive portal, TLS trust, firewall, IPv4/IPv6.

Một dòng server access log không có request có thể do nhìn **nhầm môi trường/cluster**, proxy chặn trước app server, trace sampling hoặc clock lệch; kiểm base URL/environment/account/trace correlation trước khi kết luận client không gửi.

## 4. Thiết kế dấu vết an toàn trước khi chọn công cụ

### 4.1. Sơ đồ một sự kiện network log

```json
{
  "event": "network_attempt_finished",
  "environment": "debug",
  "requestId": "req-508-01",
  "operationId": "op-508",
  "attempt": 1,
  "accountScope": "test-A",
  "method": "POST",
  "routeTemplate": "/v1/notes",
  "status": 503,
  "elapsedMs": 392,
  "requestBodyBytes": 128,
  "responseClass": "temporary_http_error",
  "retryScheduled": true
}
```

Từng field phải được xét quyền riêng tư. `test-A` và `op-508` chỉ là **opaque test IDs**; trong hệ thống thực, không log raw user/email/phone/report text hoặc operation ID nếu nó có chứa dữ liệu nhạy cảm. `routeTemplate` là `/v1/notes/{id}`, không ghi raw URL có ID cá nhân, access token, search query hoặc signed URL.

### 4.2. Dữ liệu nên ghi, chỉ khi có lý do

| Có thể hữu ích | Cách ghi an toàn | Không nên ghi |
|---|---|---|
| Method/route | `POST /v1/notes` theo template allowlist | URL có token/query/PII |
| HTTP status | Integer/code class `4xx/5xx` | Full response body mặc định |
| Duration | Monotonic duration, đơn vị rõ | Timestamps tùy ý không timezone |
| Request size | Byte count nếu biết, `unknown` nếu không | Base64 file/body raw |
| Content type | Media type, không log boundary có secret | Raw multipart filename/location |
| JSON schema | Field names/types theo allowlist | Password, refresh token, session cookie |
| Correlation | Random opaque ID, scoped | Email/phone/device ID làm trace ID |
| Failure kind | Safe enum DNS/TLS/TIMEOUT/HTTP/PARSE | Full stack trace với URL/token trong message |
| Network context | Wi-Fi/cellular, VPN/proxy flag nếu cho phép | SSID, BSSID, IP chính xác người dùng không cần thiết |
| Retry | Attempt ordinal, dueAt policy | Raw authorization header |

**Không coi hash là ẩn danh mặc định**: email/phone có không gian giá trị đoán được và SHA-256 trực tiếp vẫn có thể bị dò. Muốn join events dùng ngẫu nhiên opaque identifiers, pseudonymization có khóa/quyền quản lý riêng hoặc test-only IDs; tối giản theo mục đích.

### 4.3. Bộ quy tắc redaction

1. Chỉ cho phép **allowlist** các thuộc tính đã duyệt; an toàn hơn blacklist từng tên secret.
2. Không đọc body đầy đủ để log nếu không thật cần; có thể gây tiêu hao RAM, làm hỏng stream/one-shot body và lộ dữ liệu.
3. Không log `Authorization`, `Cookie`, `Set-Cookie`, API key, refresh token, signed URL, OTP, mật khẩu, ảnh/EXIF hoặc text tự do.
4. Nếu cần so schema, log loại dữ liệu/độ dài/field presence với **fixture giả**; kiểm body bytes trong test môi trường khép kín.
5. Bật chi tiết chỉ với **debug/test build** và feature flag bị vô hiệu ở release; không giả logging framework sẽ tự redact mọi thứ.
6. Retention ngắn, quyền xem logs giới hạn, xóa logs/artifacts khi không cần.
7. Báo cáo sự cố/chia sẻ screenshot phải che cả URL, request headers, response body, tên tệp và thông tin tài khoản.

### 4.4. Log correlation không được phá privacy

Mỗi HTTP attempt nên nhận request ID mới. Nếu backend hỗ trợ distributed tracing, client có thể tạo `traceparent` hợp chuẩn, propagate qua gateway/trusted services và log trace ID ở dạng opaque. Với cross-origin redirects, third-party SDK hoặc WebView, cần chính sách không gửi internal headers/token sang host lạ. Một trace hoàn chỉnh chỉ xuất hiện nếu **các tầng đều instrument**, có thể bị sampling hoặc thiếu spans; “không thấy trace” chưa đồng nghĩa không có request.

## 5. Android: Logcat, Network Inspector, OkHttp và Retrofit

### 5.1. Bắt đầu từ đúng môi trường debug

Trong một app Android native dùng Kotlin/Compose/View, request thường đi theo luồng:

```text
Compose/View action
  -> ViewModel/use case
  -> Repository
  -> Retrofit interface / OkHttp Request
  -> OkHttp interceptors and EventListener
  -> socket/TLS/HTTP
  -> Retrofit converter/parser
  -> Room transaction
  -> StateFlow/LiveData -> UI
```

Trước khi chụp traffic:

1. Xác nhận **build variant** và package/application ID đang chạy là debug/staging, không phải bản release.
2. Xác nhận **base URL** được lấy từ cấu hình variant đúng; log environment name, không log cả URL chứa query token.
3. Ghi lại Android API level, thiết bị/emulator, network path, app version, timezone test và test account scope (opaque).
4. Lọc Logcat theo **package/process** và structured tag cho đúng lần tái hiện; kiểm request ID/operation ID.
5. Xem request đã ra khỏi app chưa bằng Android Studio Network Inspector/OkHttp instrumentation khi công cụ và giao thức được hỗ trợ.
6. Đối chiếu với server-side test logs theo correlation ID/operation ID, không chỉ nhìn một screenshot.

**Cảnh báo độ bao phủ:** Android Studio Network Inspector có thể không thấy toàn bộ traffic (tùy network library, API/runtime/protocol, caching, process và phiên bản công cụ). Nếu Inspector trống, cần so với OkHttp events/adapter và server traces thay vì khẳng định app không gửi.

### 5.2. Logcat là tín hiệu, không phải kho chứa body

Một log dòng ngắn hữu ích:

```text
NetworkDebug: request_finished request=req-508-01
  operation=op-508 route=POST /v1/notes
  http=503 headersElapsedMs=392 outcome=HTTP_TEMPORARY
```

Logcat trên thiết bị debug có thể bị mất dòng do buffer, bị lọc theo process, hoặc không giữ nguyên thứ tự sự kiện từ nhiều threads. Đừng dùng thứ tự console logs làm bằng chứng thứ tự transaction nếu không có timestamp/sequence/correlation. Không ghi raw `Authorization`, cookie, password, request body, signed file URL hoặc full exception message chưa được sanitize.

### 5.3. Đừng bật `BODY` logging làm mặc định

OkHttp có `HttpLoggingInterceptor` với các mức log thường gặp như `NONE`, `BASIC`, `HEADERS`, `BODY` tùy version. Các cấp cao có nguy cơ ghi headers và body rất nhạy cảm; ngay cả **BASIC** có thể đưa **raw URL với query/ID** vào logs. Nếu dùng thư viện đó trong debug:

- Chỉ dùng cho request/fixture nhân tạo đã được duyệt và không chứa PII.
- Cấu hình redaction headers nhạy cảm khi library/version hỗ trợ nhưng **đừng cho rằng redact header là đủ**: query/path/body vẫn có thể lộ.
- Bảo vệ, giới hạn retention và dọn logs.
- Ưu tiên một **custom allowlisted interceptor** ghi method + route template + status + duration, **không đọc body**.
- Không cài interceptor chi tiết vào release variants.

### 5.4. Kotlin: các loại sự kiện được phép ghi

```kotlin
data class SafeNetworkEvent(
    val requestId: String,
    val method: String,
    val routeTemplate: String,
    val statusCode: Int?,
    val elapsedToHeadersMs: Long,
    val failureClass: String?
)

fun routeTemplate(path: String): String = when {
    path == "/v1/notes" -> "/v1/notes"
    Regex("^/v1/notes/[^/]+$").matches(path) ->
        "/v1/notes/{id}"
    else -> "unclassified"
}
```

Không đưa raw path vào `routeTemplate` khi unknown. Regex không phải validator authorization hay router: chỉ là hàm **rút gọn để log**. Nếu path chứa signed token/PII trong segment, log template vẫn an toàn hơn raw URL; thêm route rules mới phải được review. Event cũng không có headers/body.

### 5.5. Kotlin: interceptor ghi metadata an toàn

```kotlin
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException
import java.util.concurrent.TimeUnit

class SafeDebugMetadataInterceptor(
    private val emit: (SafeNetworkEvent) -> Unit
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val startedNs = System.nanoTime()

        // Request-ID must be opaque and generated by our own app.
        val headerId = request.header("X-Client-Request-Id")
        val id = headerId?.takeIf {
            Regex("[A-Za-z0-9-]{1,64}").matches(it)
        } ?: "not-available"
        val route = routeTemplate(request.url.encodedPath)
        val method = request.method

        fun elapsedMs(): Long =
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startedNs
            )

        try {
            val response = chain.proceed(request)
            emit(
                SafeNetworkEvent(
                    requestId = id,
                    method = method,
                    routeTemplate = route,
                    statusCode = response.code,
                    elapsedToHeadersMs = elapsedMs(),
                    failureClass = null
                )
            )
            return response
        } catch (error: IOException) {
            val failure = when (error) {
                is UnknownHostException -> "DNS_OR_NAME_RESOLUTION"
                is SocketTimeoutException -> "NETWORK_TIMEOUT"
                is ConnectException -> "CONNECT_FAILURE"
                is SSLException -> "TLS_OR_SSL_FAILURE"
                else -> "IO_TRANSPORT_FAILURE"
            }
            emit(
                SafeNetworkEvent(
                    requestId = id,
                    method = method,
                    routeTemplate = route,
                    statusCode = null,
                    elapsedToHeadersMs = elapsedMs(),
                    failureClass = failure
                )
            )
            throw error
        }
    }
}
```

**Đây là ví dụ minh họa; cần kiểm phiên bản OkHttp/Android/Kotlin của dự án.** Nó không gọi `request.body.writeTo`, không đọc `response.body.string()` nên không tiêu thụ stream hay log payload. `elapsedToHeadersMs` là **thời gian tới lúc interceptor nhận response headers** hoặc lỗi, **không phải toàn bộ thời gian đọc/parse body hoặc commit Room**. Bản production cần xử lý việc `emit` có thể throw/chặn thread: logging phải best-effort và không làm network request fail. Không dùng regex/route template này để suy backend route authorization.

Một limitation: `UnknownHostException` có thể phản ánh DNS, host config hoặc môi trường phân giải tên; không đủ để chỉ kết luận “DNS provider lỗi”. `SSLException` bao trùm nhiều lỗi TLS; cần xem certificate/path/trust **trong môi trường được phép** mà không log raw secrets hoặc cố bỏ xác minh TLS.

### 5.6. Cài interceptor qua dependency injection, chỉ trong debug

```kotlin
import okhttp3.OkHttpClient

fun debugHttpClient(
    log: (SafeNetworkEvent) -> Unit
): OkHttpClient =
    OkHttpClient.Builder()
        .addInterceptor(SafeDebugMetadataInterceptor(log))
        .build()
```

Đoạn này **không chứa authentication, cache, timeout, certificate pinning hoặc production interceptors**; nó chỉ minh họa cách cài metadata logger. Dự án thực nên xây trên client config thống nhất rồi điều kiện hóa qua build type/DI; nếu tạo một client mới thiếu cấu hình auth/TLS chỉ để debug, có thể tạo ra lỗi không tồn tại ở production. Test xác nhận logger **không được đưa vào release graph**.

### 5.7. Interceptor ở tầng application hay network?

OkHttp có **application interceptors** và **network interceptors** với semantics khác nhau:

| Vị trí | Gần cách nhìn nào? | Điểm cần nhớ |
|---|---|---|
| Application interceptor | Lệnh logical call của app | Có thể thấy response từ cache, không luôn tương ứng từng exchange vật lý |
| Network interceptor | Các network exchanges | Redirect/retry có thể tạo nhiều exchanges; không dùng cho response cache-only |
| EventListener | Call lifecycle và các giai đoạn connect/DNS/TLS | Có thể không thấy DNS/TLS khi connection reuse, còn thiếu parse/DB |
| Retrofit converter/call adapter | DTO/serialization/error mapping | HTTP status 200 chưa chứng minh JSON decode hợp lệ |
| Repository/use case | Operation ID, local state/receipt | Không tự đo chính xác TCP/TLS phase |

Không lấy số lần application interceptor được gọi để kết luận đúng số packets/sockets. OkHttp tự có thể follow redirects, retry một số kết nối theo policy và reuse pooled connections. Nếu retry do repository/WorkManager, request ID và attempt count phải được ghi rõ ở tầng domain.

### 5.8. EventListener cho dấu mốc transport

```kotlin
import okhttp3.Call
import okhttp3.EventListener
import okhttp3.Response
import java.io.IOException
import java.net.InetSocketAddress
import java.net.Proxy

class SafeConnectionEventListener(
    private val record: (String) -> Unit
) : EventListener() {
    override fun callStart(call: Call) {
        record("call_start")
    }

    override fun dnsStart(call: Call, domainName: String) {
        // Do not emit raw domain: it may contain private host names.
        record("dns_start")
    }

    override fun connectStart(
        call: Call,
        inetSocketAddress: InetSocketAddress,
        proxy: Proxy
    ) {
        record("connect_start")
    }

    override fun secureConnectStart(call: Call) {
        record("tls_start")
    }

    override fun responseHeadersEnd(
        call: Call,
        response: Response
    ) {
        record("response_headers_end")
    }

    override fun callFailed(call: Call, ioe: IOException) {
        record("call_failed")
    }

    override fun callEnd(call: Call) {
        record("call_end")
    }
}
```

Các event strings này không đủ để correlate nhiều calls; production debug factory nên bind **one opaque call/attempt ID** vào listener. `EventListener.Factory` có thể tạo listener per call. Không log `domainName`, `inetSocketAddress` hoặc `proxy.address()` nếu chúng chứa thông tin nội bộ/cá nhân. Các callback có thể lặp và thứ tự thay đổi do redirect/retry, connection reuse, HTTP/2 multiplexing; **không giả mỗi request có đúng một DNS, một TCP connect, một TLS handshake**.

### 5.9. Kiểm đoạn nào chưa được đo

EventListener có thể giúp phân biệt “chưa connect” với “đã có response headers”, nhưng **không giải thích** vì sao:

- API trả 200 nhưng converter không parse được JSON.
- Room migration fail sau khi response đã parse.
- ViewModel nhận error nhưng UI không hiển thị.
- WorkManager retry dùng account khác.
- HTTP 201 nhưng ACK mất do app bị kill trước local commit.

Vì vậy ngoài network log, thêm **structured domain events**: `save_local_committed`, `upload_attempt_started`, `receipt_validated`, `outbox_commit_succeeded/failed` và `ui_sync_state_changed`. Tên và field phải allowlisted, không chứa raw nội dung người dùng.

## 6. iOS: URLSession, URLSessionTaskMetrics, Xcode và hệ thống logging

### 6.1. Đường đi tương ứng trên Swift/iOS

```text
SwiftUI/UIKit action
  -> ViewModel / coordinator
  -> Repository
  -> URLSession / URLRequest
  -> URLSessionTask metrics & delegate
  -> DNS / connection / TLS / HTTP
  -> Data and HTTPURLResponse
  -> JSONDecoder / DTO validation
  -> SwiftData/Core Data/SQLite transaction
  -> Observable state -> UI
```

Trong Xcode, dùng debugger, Console/OSLog và công cụ Instruments/Network phù hợp phiên bản hệ điều hành và Xcode của dự án. Mọi thứ “không thấy trong Instruments” phải được phân biệt giữa **không có traffic** và **traffic không được công cụ thu thập/hiển thị** (background tasks, network daemon, caching, protocol/OS support hoặc sai process).

### 6.2. `URLSession.data(for:)` không tự coi HTTP 5xx là exception

Một nguyên nhân phổ biến là code:

```swift
let (data, _) = try await URLSession.shared.data(for: request)
// WRONG inference: "no throw" means HTTP success.
```

Đối với HTTP 401/403/409/429/500/503, hệ thống có thể trả về **Data + HTTPURLResponse** bình thường. App phải kiểm `statusCode` và parse error body **theo schema riêng**. `throws` của `URLSession` thường liên quan transport, cancellation hoặc lỗi khác, không đại diện mọi HTTP failure.

### 6.3. Swift: typed event chỉ chứa metadata

```swift
import Foundation

struct SafeRequestEvent: Sendable {
    let requestId: String
    let routeTemplate: String
    let method: String
    let httpStatus: Int?
    let elapsedToBodyMs: Int
    let receivedBytes: Int?
    let failureClass: String?
}

protocol SafeNetworkEventSink: Sendable {
    func record(_ event: SafeRequestEvent)
}

struct NoopEventSink: SafeNetworkEventSink {
    func record(_ event: SafeRequestEvent) {}
}
```

Không có body, full URL, Authorization hay response text trong event. `requestId` phải là opaque ID do client tạo/kiểm soát và được validate trước khi đưa vào log. Với production, sink mặc định có thể là no-op hoặc telemetry đã giới hạn privacy; một sink debug chi tiết không được bật ngầm trong release.

### 6.4. Swift: instrument một POST bằng URLSession

```swift
import Foundation

struct NoteUploadReceipt: Decodable {
    let serverNoteId: String
    let revision: Int64
}

enum NoteUploadFailure: Error {
    case nonHTTPResponse
    case httpStatus(Int)
    case invalidReceipt
}

struct InstrumentedNoteUploader {
    let session: URLSession
    let sink: any SafeNetworkEventSink

    func upload(
        request: URLRequest,
        requestId: String
    ) async throws -> NoteUploadReceipt {
        let start = ProcessInfo.processInfo.systemUptime

        func millisecondsSinceStart() -> Int {
            let elapsed = ProcessInfo.processInfo.systemUptime - start
            return Int(max(0, elapsed * 1_000))
        }

        do {
            let (data, response) = try await session.data(for: request)
            let status = (response as? HTTPURLResponse)?.statusCode
            sink.record(
                SafeRequestEvent(
                    requestId: requestId,
                    routeTemplate: "/v1/notes",
                    method: "POST",
                    httpStatus: status,
                    elapsedToBodyMs: millisecondsSinceStart(),
                    receivedBytes: data.count,
                    failureClass: nil
                )
            )

            guard let http = response as? HTTPURLResponse else {
                throw NoteUploadFailure.nonHTTPResponse
            }
            guard (200...299).contains(http.statusCode) else {
                throw NoteUploadFailure.httpStatus(http.statusCode)
            }

            let receipt = try JSONDecoder().decode(
                NoteUploadReceipt.self, from: data
            )
            guard !receipt.serverNoteId.isEmpty,
                  receipt.revision >= 0 else {
                throw NoteUploadFailure.invalidReceipt
            }
            return receipt
        } catch {
            // A higher layer classifies the error, preserving cancellation.
            throw error
        }
    }
}
```

**Phạm vi:** mã minh họa nhận `URLRequest` đã dựng/authenticate từ một request builder khác; không hiển thị hay log token. `elapsedToBodyMs` đo đến lúc `data(for:)` hoàn tất nhận body, **không gồm thời gian JSONDecoder và local DB commit**. `SafeRequestEvent` phát trước khi decode, vì vậy HTTP 201 có thể có **event transport success nhưng parse failure** ngay sau đó. Production nên ghi thêm `decode_succeeded/failed` và `local_commit_succeeded/failed` bằng các event riêng. `receivedBytes` là kích thước `Data` mà URLSession trả cho app; không nhất thiết bằng compressed wire bytes, Content-Length hay tổng bytes gói tin.

Code `catch { throw error }` cố ý không đổi cancellation thành 503 hoặc “network offline”; trong dự án thật có thể bỏ catch nếu không thêm xử lý. Không dùng `try?` nuốt hết lỗi rồi trả danh sách rỗng/receipt giả.

### 6.5. Swift: phân loại lỗi `URLError`

```swift
import Foundation

enum TransportFailureKind: String {
    case offline
    case timeout
    case nameResolution
    case cannotConnect
    case tlsTrust
    case cancelled
    case otherTransport
}

func classifyTransport(_ error: URLError)
    -> TransportFailureKind {
    switch error.code {
    case .notConnectedToInternet:
        return .offline
    case .timedOut:
        return .timeout
    case .cannotFindHost, .dnsLookupFailed:
        return .nameResolution
    case .cannotConnectToHost, .networkConnectionLost:
        return .cannotConnect
    case .secureConnectionFailed,
         .serverCertificateUntrusted,
         .serverCertificateHasBadDate,
         .serverCertificateHasUnknownRoot:
        return .tlsTrust
    case .cancelled:
        return .cancelled
    default:
        return .otherTransport
    }
}
```

Một error code là **tín hiệu** chứ không là kết luận nguyên nhân duy nhất. `networkConnectionLost` có thể xảy ra sau khi request đã gửi một phần, thậm chí sau khi server xử lý; không suy “server chưa nhận”. Với `.cancelled`, test phải biết cancellation do user rời màn hình, session invalidation, timeout policy hay OS task expiration. Mọi case phải giữ error semantics, không gộp thành `HTTP 503` khi **chưa có HTTP response**.

### 6.6. URLSessionTaskMetrics: đo giai đoạn với điều kiện

```swift
import Foundation
import os

final class SafeMetricsDelegate: NSObject, URLSessionTaskDelegate {
    private let logger = Logger(
        subsystem: "com.example.worklog.debug",
        category: "network-metrics"
    )

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didFinishCollecting metrics: URLSessionTaskMetrics
    ) {
        // Do not log URL, headers, body, IP or raw task description.
        let transactions = metrics.transactionMetrics.count
        let durationMs = Int(
            metrics.taskInterval.duration * 1_000
        )
        logger.debug(
            "http_task transactions=\(transactions, privacy: .public) totalMs=\(durationMs, privacy: .public)"
        )
    }
}
```

Trong khối mã, `\(...)` là **cú pháp Swift string interpolation**; `privacy: .public` ở đây chỉ áp dụng cho hai con số thống kê không nhạy cảm, không phải giấy phép dùng mức public cho account, token hoặc URL. Không log `task.originalRequest`/raw URL hoặc certificate data. Delegate cần được giữ sống cùng session; nếu session bị invalidate/test không thu metrics, cần kiểm lifecycle.

Với `URLSessionTaskMetrics`, từng `URLSessionTaskTransactionMetrics` có thể chứa các mốc như fetch, DNS, connect, secure connection, request/response. **Một số mốc là `nil`** khi sử dụng cached response, connection reuse, proxy, protocol khác hoặc OS không cung cấp. Thời gian của toàn task và một transaction không phải lúc nào cũng bằng nhau do redirect/retry. Không lấy `nil` làm độ trễ bằng 0 hoặc kết luận chưa đi qua TLS.

### 6.7. Privacy trong Swift logging

Hệ thống logging Apple hỗ trợ đánh dấu privacy của interpolated values tùy API; với debug metrics dạng số không nhạy cảm vẫn cần xem xét mục đích và retention. Với dữ liệu có khả năng xác định người dùng, ưu tiên **không đưa vào log**; nếu không thể tránh, cần kiểm đúng privacy semantics và quyền đọc theo cấu hình đã chọn. **Không interpolation trực tiếp email/authorization/token để “dễ tìm request”**.

### 6.8. Xcode Console và OSLog

- Chọn đúng app/process/subsystem/category để không bị mất events giữa logs hệ thống.
- Gắn opaque correlation IDs vào event metadata nếu cần nối với repository/domain.
- Mặc định **tránh** full URL/raw body và mọi secrets; API logging có thể redact dữ liệu private nhưng không bảo đảm ảnh chụp/debug dumps khác cũng an toàn.
- Khi Xcode debugger gắn vào app, timing và lifecycle có thể khác với chạy nền thật; không lấy một run gắn debugger làm bằng chứng BGTask/URLSession daemon luôn hoạt động giống vậy.
- Khi test request từ app extension hoặc background URLSession, kiểm **process/daemon** đang xử lý request; app foreground Console trống không đủ để nói request không xảy ra.

### 6.9. Instruments và URLSession metrics là bằng chứng hỗ trợ

Instruments/Network và `URLSessionTaskMetrics` hữu ích để đo connection/retry/response trên thiết bị hỗ trợ. Hãy so sánh với:

1. App event `operation_started`.
2. `URLSessionTask` attempt IDs và metrics.
3. HTTP response/status và payload parse.
4. Server access log/trace.
5. Local persistence ACK và UI observable state.

Nếu Instruments đo 300 ms nhưng UI loading thêm 800 ms, có thể thời gian còn lại nằm ở decode, database, main-actor state update, animation hoặc job queue. **Đừng tối ưu DNS/TLS chỉ vì tổng UI latency lớn.**

### 6.10. Background upload và một lưu ý về bytes

Với `URLSessionConfiguration.background`, việc tải file lên thường cần file-based task phù hợp; OS daemon có thể tiếp tục xử lý ngoài lifecycle của app. Các callback, metrics và thời điểm hoàn tất có thể khác foreground `data(for:)`. Test giả với một async `URLSession.data(for:)` **không chứng minh** background transfer survives suspension/termination. Nếu upload file lớn, theo dõi file ID/operation ID, file retention cho tới server ACK, retry policy và task restoration, không đọc toàn file chỉ để ghi debug body.

## 7. Kiểm payload: đủ thông tin để tìm lỗi, không mở bí mật

### 7.1. Năm lớp của một payload HTTP

Khi người dùng báo “server không nhận đúng dữ liệu”, tách:

1. **Domain command:** user muốn tạo note nào, owner scope nào, operation ID nào?
2. **DTO/schema:** keys, types, required/optional fields, validation và version.
3. **Serialization:** JSON UTF-8, number/date formatting, null/omitted, Unicode, escaping.
4. **HTTP framing:** Content-Type, Content-Length/Transfer-Encoding, Content-Encoding, multipart boundary, method/path.
5. **Server interpretation:** endpoint/version/schema/rules, auth, idempotency và ACK.

Một domain model đúng **không đảm bảo JSON encoder xuất đúng tên field**, cũng không đảm bảo HTTP `Content-Type` phù hợp. Ngược lại, JSON valid **không** chứng minh business owner hợp lệ.

### 7.2. Ví dụ HTTP request với dữ liệu thử nghiệm

```http
POST /v1/notes HTTP/1.1
Host: api-debug.example.test
Content-Type: application/json; charset=utf-8
Accept: application/json
Authorization: Bearer [REDACTED]
Idempotency-Key: op-508
X-Client-Request-Id: req-508-01

{
  "clientNoteId": "NOTE-508",
  "text": "Kiểm tra bơm cấp nước số 2",
  "baseRevision": null
}
```

Đây là **mẫu minh họa đã che Authorization**. Độ dài thực ở UTF-8 **không thể suy từ số ký tự hiển thị**; ví dụ timeline 128 byte phía sau là fixture giả độc lập, không phải kết quả đếm từ JSON này. Trong production nên không xuất nguyên body vào log, nhất là nội dung tự do của báo cáo.

### 7.3. DTO contract checklist

| Thuộc tính | Câu hỏi kiểm | Ví dụ lỗi |
|---|---|---|
| Tên field | Client và backend thống nhất camelCase/snake_case? | `client_note_id` vs `clientNoteId` |
| Field required | Thiếu khác `null` hay không? | Server 400 do missing `text` |
| Data type | Number/string/boolean đúng? | Revision `"1"` thay số `1` |
| Unicode | UTF-8, normalization, escaping đúng? | Mất dấu tiếng Việt |
| Date/time | ISO-8601/epoch, timezone UTC, precision? | Local time không timezone |
| Object identity | Note ID/owner scope không bị trộn | B gửi ID của A |
| Decimal/money | Precision/rounding theo schema | Double làm sai đơn vị |
| Enum/version | Unknown values có fallback rõ? | App cũ crash khi server thêm enum |
| Optional fields | Omitted vs explicit null theo API | Tự xóa value do null |
| Arrays | Empty vs missing vs partial page | Xóa cả cache vì một page rỗng |
| File metadata | MIME/length/checksum đúng? | Server trả 415/413 |
| Idempotency | Cùng operation retry có cùng key? | Tạo duplicate server records |

### 7.4. Debug theo schema, không theo body nguyên vẹn

Một event an toàn có thể ghi:

```json
{
  "event": "payload_contract_checked",
  "routeTemplate": "/v1/notes",
  "operationId": "op-508",
  "contentType": "application/json",
  "hasClientNoteId": true,
  "hasTextField": true,
  "textGraphemeCountBucket": "20-50",
  "baseRevisionPresent": false,
  "validationResult": "SCHEMA_OK",
  "bodyBytes": "unknown"
}
```

Thông tin `textGraphemeCountBucket` chỉ nên dùng nếu mục đích chẩn đoán thực sự cần và đã được phê duyệt; độ dài văn bản cũng có thể nhạy cảm. Trong các test giả như `NOTE-508`, có thể so payload đầy đủ **trong memory của test runner**, nhưng **không chép raw request body vào logs được thu thập rộng rãi**.

### 7.5. Cảnh báo khi đọc body trên interceptor

Các thao tác kiểu `response.body.string()` trong OkHttp **consume response stream**; nếu không phục hồi đúng, parser Retrofit phía sau có thể nhận body rỗng. Việc gọi `request.body.writeTo(Buffer)` để log có thể đọc toàn file vào RAM, tái diễn side effect với streaming/one-shot body hoặc rò dữ liệu. Một số tiện ích như peek-body giới hạn số byte nhưng vẫn có thể lộ secrets trong phần được peek và không đại diện toàn body.

**Khuyến nghị:** đo bytes qua counting wrapper **được thiết kế cho network I/O**, parse/schema events ở tầng serialization, contract tests với fake payload và không bật raw body logging trong app chạy cùng tài khoản người dùng. Nếu thực sự cần dump một payload, chỉ dùng **dữ liệu synthetic** và môi trường kiểm soát có quyền truy cập/retention rõ.

### 7.6. Content-Length không phải mọi lúc đều có nghĩa như nhau

- `Content-Length` có thể thiếu hoặc không bằng kích thước object sau decompress.
- HTTP/2 và HTTP/3 dùng framing riêng, không suy số packets từ header kiểu HTTP/1.1.
- Gzip/brotli và auto-decompression của HTTP client có thể khiến `Data.count`/DTO length khác bytes trên wire.
- Chunked/streaming request có thể không biết size trước khi gửi.
- Redirect/retry có thể gửi body lại; một request logical không đồng nghĩa một lần upload bytes.
- Multipart body chứa headers/boundaries, nên file size không bằng HTTP body size.

Khi so request/response size, luôn ghi **định nghĩa đo**: app-serialized bytes, compressed HTTP entity bytes, transport bytes hay file size. Nếu không đo được an toàn, ghi `unknown` thay vì ước lượng rồi khẳng định.

### 7.7. JSON parsing failure sau HTTP 200

```json
{
  "serverNoteId": "srv-508",
  "revision": "one"
}
```

Nếu schema yêu cầu `revision` là số nguyên, response trên có thể là lỗi decode. Chẩn đoán chính xác:

```text
http_response_status = 200
payload_decode = FAILURE
error_kind = WRONG_JSON_TYPE
local_commit = NOT_STARTED
ui_state = ERROR_RETRY_OR_SUPPORT
```

**Không gọi đây là lỗi kết nối** và không gán `SYNCED` do response status 2xx. Test nên assert decoder từ chối payload không hợp lệ, local outbox vẫn recoverable, và log chỉ có field/class đã allowlist. Nếu server trả HTML từ captive portal/proxy thay JSON, kiểm Content-Type và network context, không cố parse rồi crash.

### 7.8. Unicode: bytes khác ký tự

Chuỗi `Kiểm tra bơm cấp nước số 2` chứa chữ có dấu: UTF-8 byte count, UTF-16 code unit count và số grapheme có thể khác. Nếu backend áp giới hạn theo bytes nhưng client kiểm `String.length` (Kotlin/UTF-16) hoặc `String.count` (Swift/graphemes), sẽ có lỗi boundary. Test:

1. Text ASCII.
2. Tiếng Việt dựng sẵn và chuỗi dấu tổ hợp.
3. Emoji gồm nhiều code points/zero-width joiners.
4. Chuỗi dài đúng/qua boundary theo **đơn vị hợp đồng**.
5. CR/LF, dấu nháy, backslash, ký tự điều khiển.
6. JSON UTF-8 encode/decode round-trip với fixture synthetic.

Không sửa lỗi encode bằng cách strip mọi dấu tiếng Việt. Nếu cần normalization, quy định rõ NFC/NFD và test cả client/server.

### 7.9. HTTP 400/415/413: tìm đúng loại lỗi

| Status | Gợi ý | Điều cần xác minh |
|---|---|---|
| 400 Bad Request | JSON/schema/validation | Field names/types, error body contract |
| 401 Unauthorized | Token/auth, session expiry | Session generation, token freshness; không log token |
| 403 Forbidden | Quyền owner/role | Không biến thành retry vô hạn |
| 404 Not Found | Route/resource/scope | Base URL/path, ID, API version, auth obfuscation |
| 409 Conflict | Revision/business concurrency | If-Match/base revision, conflict UI |
| 412 Precondition Failed | ETag/If-Match không còn hợp lệ | Re-fetch/rebase theo policy |
| 413 Content Too Large | Request vượt giới hạn server/proxy | File/body byte definition, configured max |
| 415 Unsupported Media Type | Content-Type/media handling | JSON vs form vs multipart MIME |
| 422 Unprocessable Content | Server validation theo API contract | Field errors, không retry y hệt |
| 429 Too Many Requests | Throttling | Retry-After, rate limit, tránh storm |
| 500/502/503/504 | Server/gateway/upstream tạm thời | Retry/backoff, idempotency, scope của error hop |

HTTP status codes cung cấp ngữ nghĩa chuẩn, nhưng **cách dùng cụ thể** của backend có thể khác; kiểm API contract/response body đã duyệt trước khi kết luận một status có nghĩa gì trong sản phẩm.

### 7.10. Multipart ảnh/video: lỗi thường gặp

Trong ứng dụng mobile, một note có thể kèm ảnh từ camera/photo picker hoặc tệp sandbox:

```text
POST /v1/attachments
Content-Type: multipart/form-data; boundary=<generated-by-client>

part "metadata": application/json
part "image": image/jpeg, streaming file bytes
```

Ví dụ là **sơ đồ**, không phải một multipart HTTP body hợp lệ để copy. Khi dùng OkHttp MultipartBody/URLSession upload, để library xây boundary theo body thật; **đừng tự ghi Content-Type multipart thiếu boundary**. Chẩn đoán:

- MIME từ content sniff/validator phù hợp, không chỉ dựa filename extension.
- File URI Android `content://` có quyền đọc hợp lệ tại thời điểm worker chạy; iOS file URL/security-scoped access đúng lifetime.
- File size, upload task bytes, checksum/receipt nếu có, không log ảnh hoặc EXIF.
- Cancellation/background task có giữ source file cho retry không?
- 413/415, truncated stream, network drop và duplicate upload phân biệt.
- Nếu multipart có dữ liệu cá nhân/EXIF GPS, privacy minimization theo mục đích và consent.

### 7.11. Có response 201 nhưng UI vẫn lỗi?

Đi theo các checkpoints:

```text
HTTP 201 + Content-Type?
  -> response body received completely?
  -> decode receipt valid?
  -> owner/account and operationId match?
  -> local DB markSynced commit successful?
  -> state stream emits updated note?
  -> UI observes new state in active session?
```

Nếu `markSynced` fail do SQLite exception/quota/claim mismatch, **không đánh dấu local SYNCED**. Nếu UI không render, kiểm lifecycle/collector/session state. Phân biệt lỗi network với lỗi DB sau response giúp tránh “sửa TLS” khi thực ra data layer bị lỗi.

## 8. Phân loại lỗi kết nối: DNS, connect, TLS, proxy, timeout

### 8.1. Ma trận “có HTTP response hay chưa?”

| Pha | Dấu hiệu thường gặp | Có HTTP status? | Bước kiểm |
|---|---|---|---|
| Chưa gọi HTTP | Button disabled, ViewModel không chạy, worker chưa tới lịch | Không | UI event, coroutine/job state, operation ID |
| URL/build config | Host/scheme/port sai, môi trường prod/staging nhầm | Có thể không | Debug variant config, route template và allowlisted host class |
| DNS | `UnknownHostException`/name resolution failure | Không cho attempt này | DNS/network path, host config, resolver |
| Connect | Refused/unreachable/connect timeout | Không cho attempt này | Port, firewall, proxy, server listener, IPv4/IPv6 |
| TLS | Trust/handshake/protocol/pin mismatch | Thường không có HTTP status | Chain, hostname, expiration, CA, pinning, client date |
| Request upload | Broken pipe/connection reset/stream interruption | Có thể chưa có | Body streaming, server receipt/trace |
| HTTP response | 401/403/408/429/500/503/504 | Có | Headers/status/body contract, server/gateway logs |
| Response read | Socket read timeout/connection lost | Có thể có headers rồi | Bytes read, retry safety, server idempotency |
| Decode | JSON schema/charset/parser exception | Đã có HTTP response | DTO, content type, body validation |
| Local persistence | SQLite/Room/SwiftData/Core Data commit fail | Đã có HTTP response | Transaction/outbox, disk/storage |
| UI presentation | Loading không dừng, wrong session/state | Có thể HTTP thành công | StateFlow/SwiftUI binding, lifecycle |

**“Network error” là nhóm lỗi**, không phải root cause. Cùng thông báo “Không thể kết nối”, Android và iOS có thể mang mã lỗi khác nhau, và callback có thể đến sau khi người dùng chuyển màn hình.

### 8.2. DNS: lookup không hoàn tất

Các câu hỏi:

1. App dùng đúng **scheme + host + port** của debug environment không?
2. Host có phải tên ví dụ như `api-debug.example.test` không tồn tại ngoài tài liệu?
3. Có VPN, split DNS, proxy, captive portal, Private DNS hay mạng công ty không?
4. DNS query chạy trên Wi-Fi hay cellular? DNS answer A/AAAA có khác?
5. App có dùng cache DNS/connection pool? Một call có thể **không tạo DNS event mới**.
6. Có thiết bị/OS hạn chế truy cập hostname nội bộ từ emulator/simulator không?

**Tái hiện kiểm soát:** dùng fake DNS resolver trong test client hoặc mock network layer trả `UnknownHostException`/URLError tương đương; ghi `failureKind=NAME_RESOLUTION` và assert **không có HTTP status**, local outbox còn. Test với resolver thật hoặc thiết bị ở mạng nội bộ cần host được cấp quyền và cấu hình đúng; không dùng mạng không thuộc quyền kiểm soát.

### 8.3. TCP connect/refused/unreachable

Tên host phân giải được chưa đủ để API reachable. Firewall, service chưa listen trên port, reverse proxy sai route, IPv4/IPv6 mismatch hoặc VPN policy có thể khiến connection refused/timeout. Dấu hiệu:

```text
call_start
dns_start
dns_end
connect_start
connect_failed
call_failed

No HTTP status for this connection attempt.
```

**Không luôn có chuỗi đó** vì OkHttp/URLSession reuse connections, redirect, proxy, hoặc giao thức khác TCP; đây chỉ là ví dụ một attempt mới. Nếu server có nhiều địa chỉ IP, client có thể thử thêm address/fallback; một connect failure không đồng nghĩa toàn call đã fail. Quan sát sự kiện cuối cùng và HTTP result.

### 8.4. TLS: chứng chỉ, trust chain, hostname và pinning

Các nguyên nhân thường gặp:

- Chứng chỉ hết hạn/chưa có hiệu lực theo thời gian thiết bị.
- Trust chain thiếu intermediate CA hoặc root không được tin cậy.
- SAN/hostname không khớp với host URL.
- Cấu hình TLS version/cipher/protocol giữa client/server không tương thích.
- Proxy debug MITM certificate chưa được tin cậy trong **debug app/test device**.
- Certificate/public-key pinning của app từ chối một chain dù OS tin cậy.
- Mạng captive portal/proxy chặn hoặc thay thế luồng TLS.

| Lỗi | Cần quan sát | Tuyệt đối không làm |
|---|---|---|
| Cert expired/not yet valid | Thời hạn certificate, clock thiết bị, test endpoint | Chỉnh giờ/tắt validation trong release |
| Hostname mismatch | Requested hostname và SAN certificate | Accept all hostnames |
| Unknown CA | Trust chain/cấu hình debug CA | Trust-all SSL socket factory |
| Pin mismatch | Expected pin set/rotation và actual validated key theo policy | Gỡ pinning toàn cục để build chạy |
| TLS protocol failure | OS/client capability, server config, proxy | Hạ TLS protection đại trà |

**Tránh các đoạn mã “trust all certificates”, `HostnameVerifier { _, _ -> true }` hoặc disable ATS cho mọi domain.** Chúng làm mất bảo vệ khỏi MITM và che lỗi production. Khi cần proxy HTTPS cho traffic synthetic, cấu hình **chỉ debug/test app**, cấp quyền, giới hạn host và dọn trust anchor sau test.

### 8.5. Android `networkSecurityConfig` dành cho debug CA

Nếu tổ chức được phép intercept traffic của **test account trên thiết bị test**, Android cung cấp khả năng cấu hình trust anchors theo app/build. Ví dụ phần tử mô tả:

```xml
<network-security-config>
    <debug-overrides>
        <trust-anchors>
            <certificates src="user" />
        </trust-anchors>
    </debug-overrides>
</network-security-config>
```

**Điều kiện bắt buộc:** `debug-overrides` chỉ có hiệu lực với app marked debuggable; liên kết resource qua `android:networkSecurityConfig` trong AndroidManifest của **debug source set/variant** phù hợp và xác minh release không có cấu hình nới trust không mong muốn. Ví dụ tin cậy **user CAs** phục vụ môi trường kiểm soát; nếu thiết bị chứa CA người dùng độc hại, nó tăng bề mặt MITM với debug app. Nếu có pinning, behavior với debug trust anchors có semantics riêng tùy platform/implementation; không tự giả pinning nào cũng được bỏ qua. Không dùng cách này để theo dõi traffic người khác hay ứng dụng không thuộc quyền quản lý.

### 8.6. iOS App Transport Security và proxy debug

iOS App Transport Security (ATS) áp chính sách cho các kết nối app sử dụng networking APIs liên quan. Nếu app gọi HTTP plaintext hoặc TLS endpoint không đáp ứng policy, ATS có thể chặn trước khi lấy response. Debug đúng cách:

- Đọc error domain/code và OS logs theo quyền sở hữu app.
- Kiểm URL scheme, certificate chain, hostname, deployment target và ATS config.
- Nếu cần ngoại lệ trong môi trường test, giới hạn theo domain/case và build test; **không bật `NSAllowsArbitraryLoads=true` làm cách sửa mặc định**.
- Proxy HTTPS chỉ dùng trên test devices có quyền, trust CA phù hợp và biết rằng app pinning có thể chặn interception.
- Sau test, bỏ trust/CA proxy không còn cần và xác minh release ATS/TLS settings.

Không dùng HTTPS 200 trả về từ một proxy debug làm bằng chứng app production sẽ tin một certificate chain khác trên thiết bị khách hàng.

### 8.7. Wi-Fi, cellular, VPN và chuyển mạng

Một request đang gửi có thể mất connection khi điện thoại:

```text
Wi-Fi A -> no Internet -> cellular
Wi-Fi -> captive portal requires login
Cellular -> airplane mode
VPN reconnects while HTTPS upload in progress
Screen locks and background execution is restricted
```

Trạng thái network có path **không đồng nghĩa backend reachable**. Android `ConnectivityManager` hoặc iOS `NWPathMonitor` có thể giúp biết network path nhưng vẫn cần xử lý DNS/TLS/HTTP errors của request thực. Đối với upload lớn, cần policy retry/resume, file retention, background scheduling; không cố giữ một process/task sống vô hạn chỉ vì user mất mạng.

### 8.8. Android Emulator, iOS Simulator và localhost

Điểm rất dễ gây nhầm:

- `localhost` trong **Android emulator** thường tham chiếu tới chính môi trường emulator, không phải web server trên máy dev. Một số cấu hình Android Emulator dùng địa chỉ đặc biệt `10.0.2.2` để tới host loopback, nhưng cần kiểm thiết bị/emulator/network mode thực tế; trên **máy Android thật** không có mặc định tương tự.
- iOS Simulator có thể truy cập service trên máy Mac theo các điều kiện mạng tương ứng, nhưng địa chỉ/permission/ATS có thể khác thiết bị thật; đừng suy “Simulator hoạt động ⇒ iPhone thật hoạt động”.
- Host bind `127.0.0.1`, `0.0.0.0`, firewall và certificate SAN tác động cách truy cập từ thiết bị khác nhau.
- Dùng HTTPS debug endpoint có certificate hợp lệ cho hostname được cấp quyền. Tránh chuyển sang HTTP để lờ đi TLS khi sản phẩm yêu cầu HTTPS.
- Trong tài liệu này, `api-debug.example.test` là hostname giả; phải thay bằng local/staging endpoint được cấp quyền trong môi trường kiểm thử thực.

### 8.9. CORS thường không phải nguyên nhân của native HTTP request

CORS là cơ chế trình duyệt/WebView theo security model của web. Native OkHttp/URLSession requests thường **không chịu cơ chế CORS của browser giống một trang web**. Nếu WebView/SPA được nhúng gặp preflight/CORS, kiểm nó ở **web context** riêng; không kết luận mọi lỗi native HTTP 403/timeout là do CORS. Framework đa nền tảng có thể dùng network stack khác khi build Web, cần xác định platform và client cụ thể.

### 8.10. Proxy, VPN và công cụ bắt gói

Khi dùng HTTP proxy có quyền (ví dụ Charles/mitmproxy hoặc công cụ tương tự) trong debug:

1. Chỉ bắt traffic của app/test account/host thuộc quyền kiểm soát.
2. Xác minh proxy cấu hình cho **đúng thiết bị**, mạng, certificate và app debug; nhiều app không tự dùng proxy hệ thống trong mọi cấu hình.
3. Dùng fake/synthetic requests trước khi mở capture.
4. Giới hạn capture filters, không bật full packet dump/SSL interception trên account người dùng thật.
5. Redact/không xuất raw payload/authorization vào ticket hoặc chat.
6. Đối chiếu request từ app và server; proxy có thể không thấy HTTP/3, pinned TLS hoặc background task không đi qua nó.
7. Dọn CA/proxy capture và rollback config sau khi kết thúc.

**Một proxy trống không chứng minh request chưa được gửi:** có thể app dùng VPN khác, TLS pinning, QUIC/protocol hỗ trợ khác, cached response, bypass proxy hoặc request xử lý bởi daemon. Ghi lại rõ điểm quan sát.

### 8.11. Timeout: connection, read, write và toàn request

| Loại deadline | Áp dụng | Điều không thể suy |
|---|---|---|
| Connect timeout | Thời gian thiết lập connection | Server chưa từng nhận request khác/retry |
| Read timeout | Chờ bytes ở một giai đoạn đọc | Server chưa commit |
| Write timeout | Thời gian gửi bytes bị block | Không có phần body nào được gửi |
| Call/overall timeout | Tổng thời lượng call theo policy | Endpoint chắc chắn đã không xử lý |
| App/business timeout | SLA UI/operation do product đặt | Socket đóng ngay hay background task cũng bị hủy |
| OS background expiration | OS không còn cấp execution window | Server rollback hay local draft mất |

Đừng chọn timeout ngẫu nhiên 500 ms chỉ để test chạy nhanh. Test code dùng fake response gate/virtual time để kiểm policy; integration cần đo trên thiết bị và mạng được kiểm soát. Request timeout có thể xảy ra **sau khi server xử lý**, đặc biệt với POST/PUT; cần backend idempotency.

### 8.12. 503 và 504 không đồng nghĩa một loại mạng hỏng

HTTP 503 là một HTTP response có thể do ứng dụng, gateway hoặc upstream tạm thời quá tải/bảo trì; 504 thường do gateway chờ upstream quá hạn. Khi thấy:

```text
HTTP 503
Retry-After: 2
X-Client-Request-Id: req-508-01
```

Repository có thể lên lịch retry sau policy và header khi phù hợp, **không lập tức retry vòng vô hạn**. Nếu request mutation, không tạo operation ID mới. Backend/gateway nên có logs xác minh request đã đi tới đâu; một 503 có thể xảy ra sau khi partial business work đã commit, nên không kết luận “không có effect” chỉ từ status.

## 9. Tự dựng timeline: từ lần nhấn tới ACK/DB

### 9.1. Phân biệt con số đo được và ví dụ tổng hợp

Dùng **timeline giả định** của nhánh A: request `req-508-01` tại 10:00:00.000, kết nối mới, không dùng proxy, chỉ một network exchange. Các thời lượng là **fixture số học** để luyện đọc log, **không phải latency thực đo** của Android/iOS:

| Giai đoạn | Khoảng thời gian tương đối | Duration |
|---|---|---:|
| DNS | 0–20 ms | 20 ms |
| TCP connect | 20–50 ms | 30 ms |
| TLS handshake | 50–130 ms | 80 ms |
| Send request headers/body | 130–170 ms | 40 ms |
| Server/gateway processing (giả định đã tách đúng) | 170–290 ms | 120 ms |
| Receive complete response body | 290–320 ms | 30 ms |
| Decode/validate receipt | 320–330 ms | 10 ms |
| Commit local receipt/outbox | 330–345 ms | 15 ms |

Tổng:

\[
20+30+80+40+120+30+10+15=345\text{ ms}.
\]

Thời điểm màn hình có thể phát “Đã đồng bộ” theo fixture là **không sớm hơn 10:00:00.345**, và UI render/frame có thể làm trễ thêm. Nếu UI loading 800 ms, không suy 455 ms còn lại là DNS; cần đo phần từ local commit tới render. **Các giai đoạn thật có thể overlap**, HTTP/2/connection reuse làm DNS/TCP/TLS trống hoặc không tuần tự kiểu này; bảng chỉ dùng để giải một bài toán một kết nối mới.

### 9.2. Cần phân biệt wall time với monotonic duration

- Wall-clock UTC hữu ích để nối client/backend logs, nhưng điện thoại có thể chỉnh giờ; timestamp cần timezone và hiểu sai số đồng bộ clock.
- Monotonic duration từ `System.nanoTime`/`SystemClock.elapsedRealtime` trên Android hoặc `ProcessInfo.systemUptime`/Clock phù hợp trên Swift dùng đo elapsed trong cùng process/boot; không dùng làm deadline bền qua reboot.
- Chênh lệch client 10:00:00 và server 09:59:58 **không chứng minh server xử lý trước client gửi**; có thể clocks lệch 2 giây.
- Đo network `headers elapsed` khác `body complete` và khác `local DB commit`. Nêu tên metric chính xác.

### 9.3. Timeline hoàn chỉnh gồm domain events

```text
[09:59:59.980] ui_save_pressed            note=NOTE-508
[09:59:59.990] local_save_committed       op=op-508
[10:00:00.000] upload_attempt_started    req=req-508-01
[10:00:00.020] dns_resolved               req=req-508-01
[10:00:00.050] connect_succeeded          req=req-508-01
[10:00:00.130] tls_handshake_succeeded    req=req-508-01
[10:00:00.170] request_upload_completed   req=req-508-01
[10:00:00.290] http_response_headers     status=201
[10:00:00.320] response_body_completed    req=req-508-01
[10:00:00.330] receipt_validated         serverNote=srv-508
[10:00:00.345] outbox_mark_synced        op=op-508
[10:00:00.365] ui_sync_state_rendered     state=SYNCED
```

Hai mốc Save ở 09:59:59.980/990 xảy ra **trước** network attempt 10:00:00.000; các mốc DNS/TCP/TLS/HTTP/decode/DB sau đó khớp phép tính 345 ms ở bảng 9.1. UI render ở 365 ms là **20 ms sau DB commit** theo fixture. Duration tổng từ user tap 09:59:59.980 đến UI render 10:00:00.365 là **385 ms**, không phải 345 ms: 20 ms trước attempt + 345 ms network/parse/DB + 20 ms render. Đây vẫn chỉ là một timeline tổng hợp, không phải benchmark hay SLA đo trên Android/iOS.

## 10. Retry, idempotency và lỗi ACK bị mất

### 10.1. Một operation có thể có nhiều network attempts

```mermaid
sequenceDiagram
    participant UI as App UI
    participant DB as Local Outbox
    participant C as HTTP Client
    participant S as API Server
    UI->>DB: Save NOTE-508, op-508 (READY)
    DB-->>UI: Saved locally
    C->>DB: Claim op-508
    C->>S: POST req-508-01, Idempotency-Key op-508
    S-->>C: HTTP 503
    C->>DB: Persist RETRY_DUE
    Note over C,DB: Retry only when policy permits
    C->>S: POST req-508-02, Idempotency-Key op-508
    S-->>C: HTTP 201, srv-508
    C->>DB: Mark delivered under owner + claim
    DB-->>UI: SYNCED after commit
```

Đây là nhánh **503 rồi 201** của một operation. Cùng `op-508` dùng qua nhiều requests; `req-508-01` và `req-508-02` khác nhau. HTTP 503 là một response đã nhận, không được gộp với nhánh TLS fail hoặc DNS fail của cùng request.

### 10.2. Bảng chứng cứ cần ghi ở mỗi attempt

| Field | Attempt 1 | Attempt 2 |
|---|---|---|
| Operation ID | `op-508` | `op-508` |
| Request ID | `req-508-01` | `req-508-02` |
| HTTP result | `503` | `201` |
| Body status | Không cần đọc raw error payload | Receipt `srv-508` validated |
| Outbox sau attempt | `RETRY_DUE` | `SYNCED` **sau DB commit** |
| Retry decision | Delayed per policy/Retry-After | No retry required |

Nếu network retry library hoặc interceptor **tự retry bên trong** và repository cũng retry, số attempts thực có thể lớn hơn số domain attempts. Cần log cả hai tầng, không suy số HTTP requests chỉ từ số lần WorkManager worker chạy.

### 10.3. `Retry-After` và backoff

Giả sử response đầu có:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
```

Header này có thể cho biết khoảng chờ theo số giây hoặc HTTP-date theo chuẩn. Policy ví dụ chọn **không retry trước 2 giây**, nhưng scheduler hệ điều hành có thể khởi chạy muộn hơn. Trong unit test giả, nếu attempt 1 thất bại tại t = 0 ms, nextDueAt tối thiểu = 2.000 ms; nếu run at t = 1.999 ms thì **không gọi HTTP lần 2**, t = 2.000 ms có thể eligible. Không kết luận WorkManager/BGTaskScheduler sẽ thực chạy đúng t = 2.000 ms trên thiết bị thật.

Đối với 429/503 có Retry-After, cân nhắc policy server và exponential backoff/jitter. Đối với 401, cần auth refresh/relogin; 409/412 cần resolve conflict; 400/415/413 cần sửa payload/cấu hình, **không retry cùng request vô hạn**.

### 10.4. Timeout sau server commit: lỗi phổ biến nhất khi chẩn đoán

Ở một **nhánh độc lập**:

```text
Client sends POST op-508, req-508-01.
Server receives request and commits NOTE-508 -> srv-508.
Network breaks before HTTP receipt reaches client.
Client records timeout / connection lost, NOT HTTP 201.
Local outbox remains READY/RETRY_DUE.
On retry: POST op-508, req-508-02.
Backend dedupes by authorized operation ID.
Server returns original receipt or consistent result.
Client validates receipt, commits local SYNCED.
```

**Không dùng một `SocketTimeoutException` để khẳng định server rollback.** Client không biết server có commit hay chưa nếu ACK mất. Backend phải giữ idempotency ledger/unique key theo tenant/owner/operation contract. Nếu không có server idempotency, chẩn đoán phải báo **nguy cơ duplicate mutation**, không chỉ tăng retry.

### 10.5. Ba mốc ACK khác nhau

```text
HTTP_RESPONSE_RECEIVED:
  transport returned status + bytes

SERVER_RECEIPT_VALIDATED:
  receipt content/operation/owner/revision is acceptable

LOCAL_ACK_COMMITTED:
  DB transaction changes matching outbox row
  from IN_FLIGHT/RETRY_DUE to SYNCED
```

Giả sử UI đã có text “Đã đồng bộ” trong khi `LOCAL_ACK_COMMITTED` chưa xảy ra, đó là false success. Với Android Room hoặc iOS SQLite/Core Data, transaction có thể fail do low storage, lease mismatch, stale session, schema migration hoặc process death. Chẩn đoán cần một event cho **local commit result**, không chỉ HTTP status.

### 10.6. SQL query chỉ dùng cho test DB có quyền

```sql
-- Read-only diagnostic query against a test database.
SELECT
    owner_account,
    operation_id,
    state,
    attempt_count,
    next_due_at_ms,
    server_revision
FROM outbox
WHERE owner_account = :owner
  AND operation_id = :operationId;
```

Khi thực hiện trên SQLite test fixture, bind `:owner` và `:operationId`, không copy query từ log với raw user data. Production schema có thể khác hoàn toàn, không dùng ví dụ này để tự đoán table của hệ thống. Quan sát DB phải có phạm vi/ủy quyền; không dump toàn outbox của người dùng thật vào ticket.

### 10.7. Kiểm owner/session khi response về muộn

```text
T0: account A generation=17, POST op-508 starts.
T1: user logs out A, logs in B generation=18.
T2: response for A arrives with accepted receipt.
Expected:
  no note A appears in B UI/cache.
  no retry of A payload with B token.
  local commit of A receipt only if authorized owner policy permits;
  otherwise preserve A partition/recover when A reauthenticates.
```

**Request ID không đủ để bảo vệ account.** Authenticated owner and session generation phải được kiểm ở boundary commit, cả trong repository lẫn local adapter. HTTP client logs có thể cho thấy call A hoàn tất, nhưng UI cần bỏ qua event stale cho B. Đây vừa là lỗi race vừa là lỗi riêng tư.

### 10.8. Cancellation có thể không đảo ngược server mutation

User rời màn hình, logout hoặc OS dừng task khi upload đang chạy:

- Coroutine/Swift Task cancellation nên được propagate; không nuốt rồi trả success.
- Request có thể đã ra khỏi thiết bị, server có thể đã commit.
- Local outbox phải còn để reconcile nếu không có ACK bền.
- Không tự tạo operation ID mới khi process restart.
- Cần test API/server idempotency; một fake client đơn giản không chứng minh server uniqueness.

Không gộp `CancellationException`/`URLError.cancelled` vào “HTTP 503” để hiển thị sai nguyên nhân. Tách **user-requested cancellation**, **timeout**, **session invalidation** và **OS background expiration**.

## 11. Tái hiện lỗi bằng test double và mock HTTP server

### 11.1. Mục tiêu của test harness

Một môi trường debug tốt tái hiện được:

- Response theo script: 201, 400, 401, 409, 429, 503, malformed 200.
- Connect/DNS/TLS failure giả ở **transport adapter** để kiểm error mapping.
- Request/response latency và out-of-order completion bằng controlled gates.
- Network loss sau server commit, server idempotency ledger.
- Cùng operation nhiều requests với request ID mới.
- Lỗi local DB commit **sau** HTTP success.
- Account switch A→B trước response/commit.
- UI events/loading/error và khả năng restore local draft.

Test doubles nên có **hợp đồng**: fake hết responses phải fail rõ; không tự trả 200 mặc định vì như vậy lỗi gọi HTTP thừa bị che.

### 11.2. Android: MockWebServer với OkHttp

Một smoke test thực sự có thể dựng local test server để xác minh HTTP request/response **không cần Internet**:

```kotlin
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Test
import java.util.concurrent.TimeUnit

class NotesHttpWireTest {
    @Test
    fun postCarriesStableOperationIdAndReads503() {
        MockWebServer().use { server ->
            server.enqueue(
                MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "2")
            )
            server.start()

            val body =
                """{"clientNoteId":"NOTE-508","text":"Kiểm tra bơm cấp nước số 2"}"""
            val request = Request.Builder()
                .url(server.url("/v1/notes"))
                .header("Idempotency-Key", "op-508")
                .header("X-Client-Request-Id", "req-508-01")
                .post(
                    body.toRequestBody("application/json".toMediaType())
                )
                .build()

            OkHttpClient().newCall(request).execute().use { response ->
                assertEquals(503, response.code)
                assertEquals("2", response.header("Retry-After"))
            }
            val sent = requireNotNull(
                server.takeRequest(2, TimeUnit.SECONDS)
            ) { "Expected one HTTP request" }
            assertEquals("POST", sent.method)
            assertEquals("/v1/notes", sent.path)
            assertEquals("op-508", sent.getHeader("Idempotency-Key"))
        }
    }
}
```

**Đây là smoke test trực tiếp của OkHttp**, chưa phải contract test của `Retrofit/NotesRemoteAdapter` trong ứng dụng vì test tự dựng Request. Để kiểm adapter thật, inject `server.url("/")` vào Retrofit/OkHttp client **dùng trong dự án**, gọi đúng phương thức domain và assert thêm typed result `RetryableHttp(status=503, retryAfter=2s)`. API imports/version có thể khác với MockWebServer3; điều chỉnh theo dependency thực, không chạy test này trên production endpoint.

### 11.3. Từ skeleton tới hợp đồng có ý nghĩa

```text
Given local MockWebServer queued HTTP 503, Retry-After: 2.
When actual Retrofit/OkHttp adapter sends NOTE-508 op-508.
Then:
  RecordedRequest method = POST
  request path = /v1/notes
  idempotency key = op-508
  Content-Type is application/json
  adapter returns RetryableHttp(status=503, retryAfter=2s)
  local outbox remains pending
  no production server or credentials used
```

Một unit test riêng của retry policy xác minh nextDueAt (không sleep); một integration test của WorkManager xác minh enqueue/constraints; chúng là tầng khác với HTTP adapter contract test.

### 11.4. iOS: URLProtocol test fixture

Một `URLProtocol` subclass có thể intercept requests của `URLSessionConfiguration.ephemeral` test session:

```swift
import Foundation

final class StubHTTPProtocol: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool {
        // Scope to test-session requests only.
        return true
    }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest {
        request
    }

    override func startLoading() {
        // In a complete test fixture:
        // 1. Consult a thread-safe per-test response script.
        // 2. Build HTTPURLResponse with selected status.
        // 3. Call client?.urlProtocol(...didReceive:cacheStoragePolicy:).
        // 4. Call client?.urlProtocol(...didLoad:) then
        //    client?.urlProtocolDidFinishLoading(self).
        // 5. Or call didFailWithError on scripted transport failure.
    }

    override func stopLoading() {
        // Cancel outstanding test callback/gate if one exists.
    }
}
```

**Đoạn trên là skeleton, chưa gửi callback**, nên **không được dùng trực tiếp** làm stub response hoàn chỉnh; một request bị giữ vô hạn sẽ làm test timeout. Thực thi test cần session config:

```swift
let config = URLSessionConfiguration.ephemeral
config.protocolClasses = [StubHTTPProtocol.self]
let session = URLSession(configuration: config)
// Inject session into your URLSession-backed adapter.
```

Với Swift strict concurrency, một static mutable response script trên `URLProtocol` có thể gây data race giữa tests. Dùng lock/actor hoặc isolated per-test provider và teardown chắc chắn. Không cài URLProtocol stub toàn cục trong production app. `URLProtocol` adapter test giúp kiểm HTTP status/DTO parsing nhưng **không chứng minh TLS trust hay background URLSession daemon trên thiết bị thật**.

### 11.5. Controlled response gates thay real sleep

```text
fakeNetwork.fetch:
  signal "request started"
  suspend until test releases response

Test steps:
  start request
  await "started" checkpoint
  assert UI loading and outbox in-flight
  switch account / kill view / edit local state
  release response with 201/503
  assert no invalid commit or false success
```

Kotlin có thể dùng `CompletableDeferred`/test dispatcher, Swift dùng actor/checked continuation/test Clock. Có timeout ở test harness để tránh treo; không dùng `Thread.sleep(200)` và đoán callback sẽ đến đúng thứ tự. Nếu fake shared giữa parallel tests, lock và per-test ownership để tránh flaky do chính test.

### 11.6. Fault injection phải đúng tầng

| Muốn kiểm lỗi | Tiêm ở đâu | Không nên giả bằng |
|---|---|---|
| UI chưa gọi repository | UI/view model action spy | Fake server 503 |
| DNS fail | HTTP client resolver/transport adapter | HTTP 404 |
| TLS trust fail | TLS test endpoint/client trust adapter | HTTP 401 |
| Connect timeout | Controllable connect/transport failure | JSON validation error |
| HTTP 503 | Mock HTTP response status 503 | IOException không status |
| HTTP 200 malformed JSON | Local server trả response body invalid | Network timeout |
| 401/session expired | Auth adapter/backend test | Form required error |
| Retry-After | HTTP 429/503 response header | Fake clock nhảy nhưng không có response |
| Backend ACK lost | Commit server-side rồi drop response | Pre-send connect failure |
| DB write failed | Test SQLite/Room/SwiftData commit failure | HTTP 500 |
| UI stale session A→B | Gate response, switch session, release | Thay email trong UI khi request đã xong |

Chọn sai tầng tiêm lỗi tạo test “PASS” giả: HTTP 503 khác DNS exception về khả năng có server response; DB exception khác parse error về recovery; ACK loss khác pre-send connection failure về idempotency.

## 12. Quy trình gỡ lỗi thực tế trong Android Studio và Xcode

### 12.1. Bước 1 — Khoanh phạm vi lỗi bằng một lần tái hiện

Ghi tối thiểu:

```text
Environment: debug / authorized staging
Platform: Android emulator/device OR iOS simulator/device
App build / OS version: <actual values>
Account scope: opaque test-A
Operation ID: op-508
Action: Save NOTE-508 then request sync
Network state: Wi-Fi / cellular / offline / proxy test
Observed UI: "Chưa đồng bộ"
Expected: HTTP receipt -> local SYNCED after commit
Start and end times: UTC with source/clock accuracy
```

Không hỏi người dùng cung cấp nguyên mật khẩu, token, private note body hoặc dump toàn bộ thiết bị. Một reproduction có account giả và dữ liệu giả thường đủ để khoanh lỗi contract/transport. Nếu lỗi chỉ xảy ra với dữ liệu cụ thể, thu thập thông tin đã được **tối thiểu hóa/ẩn danh hóa** và được cấp quyền theo quy trình bảo mật.

### 12.2. Bước 2 — Chọn điểm quan sát nhỏ nhất

| Nghi vấn | Điểm quan sát hiệu quả | Bằng chứng cần thu |
|---|---|---|
| Tap không làm gì | ViewModel event/use case entry | operation created? |
| Request chưa đi | HTTP interceptor + repository | requestId, route template, method |
| DNS/TLS | OkHttp EventListener/URLSession metrics/URLError | phase started/failed, safe category |
| HTTP error | Adapter status/header/class | 401/429/503, Retry-After |
| Payload field sai | DTO contract test/mock server | keys/types/content type synthetic |
| Response parse lỗi | JSONDecoder/Retrofit converter test | typed decode error, no local commit |
| Local save/ACK lỗi | Room/SQLite/Core Data test log | transaction result, state transitions |
| UI không cập nhật | Flow/SwiftUI observable state | collector active, state owner generation |
| Retry trùng | Outbox + backend idempotency ledger | stable operationId, attempt IDs |

Chỉ khi điểm quan sát nhỏ không đủ mới mở rộng sang capture proxy/TLS. Giảm thời gian thu, bề mặt dữ liệu và nguy cơ leak.

### 12.3. Bước 3 — Android: Logcat

Trong Android Studio Logcat chọn đúng process, filter theo tag structured logging mà ứng dụng đã định nghĩa và theo một request ID. Một lệnh CLI gợi ý trên **thiết bị phát triển có quyền**:

```bash
adb devices
adb logcat -v threadtime -s NetworkDebug:D AndroidRuntime:E '*:S'
```

Tag `NetworkDebug` chỉ là ví dụ; app cần dùng cùng tag hoặc structured event sink. Shell quoting và cú pháp filter có thể khác giữa môi trường; Android logcat cũng có giới hạn buffer/filter/permission theo API và OEM. Đầu ra có thể chứa dữ liệu nhạy cảm từ **các tags khác**, nên không upload nguyên log lên nơi công khai. Nếu cần chia sẻ, extract events allowlist, review nội dung và bỏ identifiers nhạy cảm.

### 12.4. Bước 4 — Android Studio Network Inspector

Nếu công cụ hỗ trợ network library/protocol của app:

1. Chạy đúng debug process và chọn phiên cần đo.
2. Tái hiện một request synthetic.
3. Tìm method/route/status/latency; đối chiếu `req-508-01` qua app structured logs nếu công cụ không hiển thị header riêng.
4. Đối chiếu thời điểm request và response với repository parse/DB commits.
5. Nếu traffic không xuất hiện, kiểm interceptor/EventListener và proxy/server; không kết luận không có call chỉ dựa Inspector.
6. Không dùng built-in body view với user data thật trong ảnh/ticket.

Debug Inspector có thể tác động hiệu năng hoặc thu loại dữ liệu giới hạn. Không dùng timing khi debugger/inspector đang thu làm p95 production latency; chỉ dùng để tìm điểm lỗi.

### 12.5. Bước 5 — Xcode Network/Console/LLDB

Tại iOS debug:

- Chọn đúng scheme, app target, process, device/simulator.
- Xem Console/OSLog theo subsystem/category và operation/request ID đã được cho phép ghi.
- Khi nghi ngờ transport, dùng `URLSessionTaskMetrics` và Instruments phù hợp, kiểm mốc nil/connection reuse.
- Với HTTP status lỗi, log type/status; kiểm JSON schema bằng URLProtocol test, không in raw body.
- Dùng debugger/LLDB xem biến **trong phiên test synthetic**; tránh copy raw token/Keychain data vào ticket/ảnh chia sẻ.
- Khi app chạy nền, xác minh callback thuộc app/session/background daemon thực chứ không chỉ chờ một view model foreground.

Ví dụ khác biệt quan trọng: HTTP 503 có thể được nhận qua `URLSession.data(for:)` mà không throw; nếu app chỉ catch `URLError`, UI có thể parse body error thành receipt và crash. Có thể thêm breakpoint tại HTTP response mapper thay vì điều tra “mạng yếu”.

### 12.6. Bước 6 — Server/gateway correlation

Nếu backend hỗ trợ:

1. Dùng opaque request ID, trace ID hợp chuẩn hoặc operation ID tương ứng.
2. So sánh method/route/status của gateway và application server.
3. Kiểm **đúng environment/region/tenant**, retry/redirect attempts và sampling.
4. Xác định validation/auth/idempotency/DB commit result của backend, không chỉ access log.
5. Ghi rõ server nhận lúc nào theo server clock, sai số với client clock.
6. Đọc log chỉ trong phạm vi được cấp quyền; không truy xuất dữ liệu tài khoản khác.

Nếu gateway trả 503 nhưng app server không có access log, có thể 503 được tạo ở gateway **trước** ứng dụng; cần xem gateway/upstream metrics. Nếu app server commit note nhưng client timeout, idempotency ledger là bằng chứng quan trọng hơn một dòng UI exception.

### 12.7. Bước 7 — Đối chiếu local Room/SwiftData state

```text
Before:
  NOTE-508 account=test-A state=READY
  outbox op-508 attemptCount=0

During:
  attempt 1 -> HTTP 503
  outbox op-508 state=RETRY_DUE

After retry (independent HTTP 201):
  server receipt srv-508 validated
  DB markSynced transaction committed
  outbox op-508 state=SYNCED
  UI emits "Đã đồng bộ"
```

Nếu một event không xuất hiện, bước đó cần điều tra; không suy “chắc nó đã chạy” chỉ vì một bước sau có log. DB browser trong môi trường debug có thể giúp quan sát dữ liệu local, nhưng việc mở DB thật trên thiết bị người dùng yêu cầu quyền và bảo vệ riêng tư. Luôn dùng test database với fixture giả khi có thể.

### 12.8. Bước 8 — Thu hẹp giả thuyết rồi kiểm lại

Viết thành một câu có thể kiểm:

> “Với account test-A, POST op-508 trả HTTP 503 từ gateway. Retry policy lưu nextDueAt và không đổi operationId. Khi server sau đó trả 201, local transaction commit SYNCED; nếu DB fail, UI vẫn báo pending.”

Sau đó viết unit/adapter/DB test đúng claim thay vì kéo dài log capture vô thời hạn. Khi fix thành công, **gỡ debug interception không cần thiết**, kiểm build release guard và regression matrix.

## 13. Lỗi hay bị chẩn đoán sai

### 13.1. Không có Logcat event ⇒ “client chưa gửi”

Có thể debug event sink chưa được inject, tag/process/filter sai, buffer đã ghi đè, request từ background worker/process khác, hoặc interceptor không bao phủ network stack (WebView/third-party SDK). Kiểm app construction, worker initialization và server logs. Không lắp HTTP logger vào UI rồi giả nó cũng thấy URLSession/OkHttp ở service/process khác.

### 13.2. HTTP 200 ⇒ “đồng bộ thành công”

Cần validate body, owner, operation, revision và commit local. HTTP 200 chứa login HTML do captive portal hoặc body JSON malformed là failure ở app contract. Gọi status success nhưng parse error là hai events khác nhau; đồng bộ chỉ hoàn tất khi state machine đúng.

### 13.3. `response.body.string()` thấy body rồi app parser rỗng

Đọc stream để log có thể **tiêu thụ body**; chính instrumentation đã tạo bug. Tắt logging body/đặt adapter đọc body một lần, dùng contract fixture. Nếu bắt buộc inspect một phần trong debug, kiểm semantics wrapper và privacy, không tạo body double-read trong app thật.

### 13.4. `localhost` hoạt động trên máy dev nhưng thất bại trên điện thoại

Máy thật không dùng chung localhost với máy phát triển. Debug endpoint phải có hostname/IP reachable theo mạng, firewall, TLS certificate SAN, port và quyền ứng dụng phù hợp. Không dùng HTTP plaintext chỉ để trốn lỗi certificate nếu sản phẩm yêu cầu HTTPS.

### 13.5. “Có mạng” nhưng HTTP request timeout

Connectivity path tồn tại không đồng nghĩa DNS/server/authorization hoạt động. Tách route/host, DNS phase, connect, TLS, write/read, gateway/server. Một test chỉ bật airplane mode không tái hiện được gateway 503 hoặc malformed response.

### 13.6. iOS App Transport Security bị hiểu nhầm là JSON lỗi

ATS có thể từ chối network connection trước HTTP. Một HTTP 400/415 chỉ xảy ra khi có response từ một endpoint/gateway, không phải do chính ATS tạo response. Kiểm URLError/OS logs và cấu hình bảo mật; không bật ngoại lệ toàn miền một cách mặc định.

### 13.7. HTTP 503 sau POST ⇒ “server chắc chưa lưu”

Có thể gateway đã trả 503 sau side effect hoặc ACK bị mất ở một tầng khác; cần idempotency. Đừng tự tạo operation ID mới cho retry. Kiểm backend ledger và local outbox. Nếu user thao tác độc lập lần hai, lúc đó mới có operation ID mới.

### 13.8. CORS bị quy cho OkHttp/URLSession

Native clients không áp browser CORS policy giống web page. Nếu lỗi chỉ xuất hiện trong WebView/browser, chẩn đoán Web origin/preflight riêng. Nếu HTTP 403 từ backend, không gọi đó là CORS khi không có bằng chứng.

### 13.9. Android/iOS simulator PASS ⇒ thiết bị thật luôn PASS

Emulator/simulator có khác biệt DNS, local network, trust store, VPN, IPv6, background execution và hardware. Ghi rõ tầng và môi trường; cần device tests cho các claim dựa OS/connection real. Không coi một test connected qua proxy là bằng chứng certificate pinning production sẽ hoạt động.

### 13.10. “Tăng timeout là hết lỗi”

Tăng timeout có thể che server latency, connection pooling lỗi, retry storm, deadlock hoặc payload quá lớn. Đầu tiên đo giai đoạn: DNS/TLS, server processing, response read, parser, DB commit. Thay đổi timeout cần SLO/user experience và test cho cancellation/resource lifetime.

### 13.11. Timestamp client/server khác ⇒ server xử lý nghịch thời gian

Các thiết bị có clock skew, timezone khác hoặc người dùng chỉnh giờ. Khi tính duration dùng monotonic time trong cùng host; khi join logs qua hệ thống cần trace/correlation và clock quality. Không lấy phép trừ wall timestamps hai máy như latency tuyệt đối nếu chưa đồng bộ clock.

### 13.12. Debug logging “chỉ bật trong debug nên không có rủi ro”

Debug builds có thể chạy với tài khoản thật nếu quy trình không kiểm soát; logs/captures có thể lưu trong IDE, proxy, CI, crash reports hoặc ticket. Áp data minimization ngay cả trong debug, test-only accounts, release guard và retention. Một token leak từ debug app vẫn là leak.

## 14. Ma trận kiểm thử chẩn đoán request, payload và lỗi kết nối

Các mã **DGN-01…DGN-80** dưới đây là **test plan đề xuất, chưa thực thi**. Mỗi case phải được đánh giá ở đúng tầng: **PASS** khi đã chạy và có bằng chứng phù hợp; **FAIL** khi vi phạm expected; **BLOCKED** khi chưa đủ môi trường/thiết bị/fixture; **N/A** khi không áp dụng và có giải thích. **Không dùng một kết quả unit fake để tuyên bố TLS trên thiết bị thật đã PASS**, và không dùng một test client 200 để chứng minh backend idempotency.

### 14.1. Logging, correlation, privacy và debug/release boundary

| Mã | Tình huống / thao tác | Expected | Tầng |
|---|---|---|---|
| **DGN-01** | User nhấn Save NOTE-508 một lần | Tạo đúng operation `op-508` và event local save | Domain/unit |
| **DGN-02** | Hai HTTP attempts cho cùng operation | Hai request IDs khác nhau, operation ID giữ nguyên | Unit/network |
| **DGN-03** | Network event ghi route chứa dynamic ID | Chỉ route template, không raw ID/token/query | Logging unit |
| **DGN-04** | Request header có Authorization/Cookie | Không có secret trong structured log | Security/unit |
| **DGN-05** | Raw request body chứa text/ảnh | Logger không đọc/lưu body | Security/unit |
| **DGN-06** | Unknown path có PII | Log “unclassified” hoặc allowlisted template | Logging unit |
| **DGN-07** | Request/operation ID giả không hợp lệ/quá dài | Reject/sanitize trước khi log | Logging unit |
| **DGN-08** | Đo elapsed time | Monotonic duration, không bị wall-clock rollback | Time/unit |
| **DGN-09** | Log sink throw hoặc block | Không làm hỏng request; instrumentation best-effort | Fault injection |
| **DGN-10** | Redirect sang host không tin cậy | Không gửi internal trace/auth headers sang host lạ | HTTP/security |
| **DGN-11** | CI artifacts chứa logs | Không có token/password/note text/OTP | Security scan |
| **DGN-12** | Release build dependency graph | Không bật raw-body/debug proxy interception | Release config |
| **DGN-13** | Debug build dùng test accounts | Không chạm production credentials/server | Environment review |
| **DGN-14** | Logs nhiều threads/processes | Correlation theo ID thay vì giả thứ tự console | Diagnostics |
| **DGN-15** | Trace sampling thiếu span | Không kết luận “request không tồn tại” chỉ do thiếu trace | Observability |
| **DGN-16** | Dùng hash email để nối events | Privacy review bác bỏ pseudonymization thiếu safeguards | Security review |

### 14.2. Android và iOS network instrumentation

| Mã | Tình huống / thao tác | Expected | Tầng |
|---|---|---|---|
| **DGN-17** | Android app dùng đúng debug variant | Log base environment label, không raw URL nhạy cảm | Android config |
| **DGN-18** | OkHttp application interceptor gặp HTTP 503 | Ghi status 503, không đọc body | Kotlin integration |
| **DGN-19** | OkHttp `IOException` trước HTTP | Ghi failure kind và status=null, propagate exception | Kotlin integration |
| **DGN-20** | Client dùng cached response/pooled connection | Không giả mỗi call có DNS/TLS event mới | OkHttp EventListener |
| **DGN-21** | Redirect/retry tạo nhiều exchanges | Chẩn đoán phân biệt call và exchange/attempt | OkHttp integration |
| **DGN-22** | Android Network Inspector không hiển thị request | Kiểm secondary evidence, không claim absent | Android diagnostics |
| **DGN-23** | Room commit fail sau OkHttp 201 | Event HTTP success tách event DB failure | Android DB |
| **DGN-24** | Android app chạy background worker | Correlate đúng process/worker/owner | Android lifecycle |
| **DGN-25** | URLSession trả HTTP 503 mà không throw | Mapper phát HTTP error, không gọi accepted | Swift integration |
| **DGN-26** | URLSession trả HTTP 201 + malformed JSON | Decode failure, local state vẫn pending | Swift adapter |
| **DGN-27** | Swift `URLError.timedOut` | Transport timeout class, status=null khi chưa có HTTP | iOS unit |
| **DGN-28** | Swift `URLError.cancelled` | Cancellation không map thành HTTP 503 | iOS unit |
| **DGN-29** | URLSessionTaskMetrics missing DNS/TLS dates | Ghi unavailable, không mặc định zero | iOS metrics |
| **DGN-30** | URLSession reused connection/multiple transactions | Diễn giải metrics theo scope/task/transaction | iOS integration |
| **DGN-31** | Xcode/Console debug log của note synthetic | Không log raw URL/PII/token | Privacy review |
| **DGN-32** | Background URLSession transfer | Correlate task/file/outbox và callback đúng lifecycle | iOS device |

### 14.3. DNS, connect, TLS, proxy, mạng và thời gian

| Mã | Tình huống / thao tác | Expected | Tầng |
|---|---|---|---|
| **DGN-33** | Hostname không thể resolve | Name resolution failure, chưa có HTTP status | Transport |
| **DGN-34** | URL host/port sai | Phát hiện config; không tự đổi sang production | Config |
| **DGN-35** | DNS trả nhiều địa chỉ, first connect fail | Theo dõi fallback/overall call, không kết luận sớm | Device/network |
| **DGN-36** | TCP connect refused | Connect failure, status null, local outbox không mất | Transport |
| **DGN-37** | Connect timeout | Không gọi nhầm HTTP 503, cancellation/retry đúng | Transport |
| **DGN-38** | Server cert hết hạn | TLS trust failure, không disable verification | TLS/device |
| **DGN-39** | Hostname không khớp certificate SAN | TLS rejected, không accept-all hostnames | TLS/device |
| **DGN-40** | Unknown CA chain | Debug test host/trust chain, không trust all | TLS |
| **DGN-41** | Pin mismatch | Debug pin/rotation/host theo policy, không gỡ pin toàn release | Security |
| **DGN-42** | Android user CA proxy debug | Chỉ hoạt động đúng debug trust policy, release không nới trust | Android config |
| **DGN-43** | iOS ATS chặn plain HTTP | Lỗi ATS/transport rõ, không báo HTTP 400 | iOS config |
| **DGN-44** | Proxy HTTPS synthetic request | Capture có quyền, không xuất raw secret; dọn CA | Debug security |
| **DGN-45** | Captive portal trả HTML thay JSON | Content type/parse error rõ; không mark SYNCED | Network/adapter |
| **DGN-46** | Wi-Fi mất giữa upload, chuyển cellular | Connection error/retry đúng, không xóa source file | Device |
| **DGN-47** | Android emulator localhost không tới host server | Phân biệt emulator/host address và port | Emulator integration |
| **DGN-48** | Client/server clocks lệch 2 giây | Correlate IDs; không tính network latency bằng wall timestamps thô | Time/observability |

### 14.4. Payload contract, HTTP response và parsing

| Mã | Tình huống / thao tác | Expected | Tầng |
|---|---|---|---|
| **DGN-49** | POST JSON NOTE-508 đúng schema | Method/path/content type/idempotency được map đúng | HTTP contract |
| **DGN-50** | JSON thiếu required `text` | 400/validation outcome, không success giả | Adapter/backend |
| **DGN-51** | Revision string thay số trong response 200 | Decoder reject, không mark local SYNCED | Parser |
| **DGN-52** | Unicode tiếng Việt và emoji | UTF-8 round-trip, đúng field/length policy | Serialization |
| **DGN-53** | Null vs missing optional field | DTO/schema mapping đúng, không tự xóa dữ liệu | Parser |
| **DGN-54** | Multipart thiếu boundary/MIME sai | 415 hoặc validation error theo contract | Upload adapter |
| **DGN-55** | Payload vượt server max | 413, giữ local draft, không retry y hệt nóng | API contract |
| **DGN-56** | Content-Length absent/compressed | Logger ghi unknown/method đúng, không đoán wire bytes | Instrumentation |
| **DGN-57** | Response 304/cache hit | Không parse body thành empty list hoặc giả DNS event | HTTP/cache |
| **DGN-58** | HTTP 401 với expired session | Auth flow/relogin, không retry bằng account khác | Auth |
| **DGN-59** | HTTP 403 owner B không được phép | UI denied, không ghi note A vào cache B | Security/API |
| **DGN-60** | HTTP 409/412 revision conflict | Conflict workflow, không coi temporary connection error | Domain |
| **DGN-61** | HTTP 429 + Retry-After | Rate limit theo policy, không retry storm | Adapter/time |
| **DGN-62** | HTTP 503 từ gateway | Status 503, phân biệt gateway và app server qua traces | HTTP/server |
| **DGN-63** | HTTP 201 + invalid/missing receipt | Local outbox không SYNCED; parse/contract error | Parser/domain |
| **DGN-64** | HTTP 201 + valid receipt nhưng DB commit fail | Error được ghi đúng tầng, vẫn recoverable | DB/integration |

### 14.5. Retry, outbox, idempotency, lifecycle và chứng cứ

| Mã | Tình huống / thao tác | Expected | Tầng |
|---|---|---|---|
| **DGN-65** | POST op-508 lần 1 trả 503 | RETRY_DUE, operation ID giữ nguyên | Repository |
| **DGN-66** | Retry attempt 2 trả 201 | req-ID mới, op-ID cũ, DB commit rồi SYNCED | Repository |
| **DGN-67** | Retry-After 2 giây, now=1.999 giây | Không gửi HTTP attempt 2 | Virtual time |
| **DGN-68** | Retry-After 2 giây, now=2 giây | Có thể eligible theo policy; không hứa OS chạy ngay | Unit scheduler |
| **DGN-69** | Server commit nhưng client mất ACK | Retry same op-ID; backend một effect | Backend integration |
| **DGN-70** | Client mất HTTP response sau gửi body | Không tuyên bố “server chắc rollback” | Diagnosis |
| **DGN-71** | Hai workers claim cùng outbox | Atomic claim, tránh duplicate local ownership | DB concurrency |
| **DGN-72** | ACK của worker cũ đến sau lease đổi | CAS từ chối stale claim, không mark nhầm | DB concurrency |
| **DGN-73** | A logout/B login khi response A đến | Không commit/cache A vào B, không dùng B token gửi A | Session race |
| **DGN-74** | User cancel upload giữa request | Cancellation truyền đúng, pending payload recoverable | Async |
| **DGN-75** | App kill sau DB Save trước enqueue worker | Startup/foreground recovery thấy outbox | Device/DB |
| **DGN-76** | OS trì hoãn WorkManager/BGTask | UI pending trung thực; không hứa exact dueAt | Device |
| **DGN-77** | HTTP logging làm tiêu thụ response stream | Contract test phát hiện; fix logger không đọc raw body | Adapter regression |
| **DGN-78** | Test fake transport PASS, TLS thật chưa chạy | Ghi TLS DEVICE BLOCKED/NOT_RUN | QA evidence |
| **DGN-79** | CI chạy parallel nhiều test accounts | Không share global tokens/response scripts/log state | CI isolation |
| **DGN-80** | NOTE-508 nhánh 201/503/DNS/TLS/ACK loss được chạy **riêng** | Mỗi branch đúng scope/bằng chứng, không cộng dồn lỗi | E2E test plan |

### 14.6. Ưu tiên theo mức độ rủi ro

Nên ưu tiên **privacy/security** trước: `DGN-03…13`, `DGN-38…44`, `DGN-58…60`, `DGN-73`. Tiếp theo là **mất dữ liệu/duplicate mutation**: `DGN-63…77`. Sau đó **trải nghiệm lỗi mạng**: `DGN-17…37`, `DGN-45…57` và **độ tin cậy phép đo**: `DGN-08`, `DGN-14…16`, `DGN-29…30`, `DGN-48`, `DGN-78…80`. Nếu app có thanh toán hoặc dữ liệu nhạy cảm, cần security review/kiểm thử chuyên biệt ngoài bảng này.

Không cần chạy mọi case trên device nếu thuộc pure unit, nhưng không được bỏ các kiểm tra chỉ có thiết bị/hệ thống thật mới chứng minh được. Báo cáo phải cho thấy **test nào đã thực sự chạy**, không dùng tên test để ngầm nhận đã PASS.

## 15. Bài thực hành: truy vết một lần Save từ UI tới server

### 15.1. Bài toán

Bạn nhận một bug report: **“Tôi đã lưu NOTE-508 khi mất mạng. Có mạng lại nhưng ứng dụng cứ báo Chưa đồng bộ.”** Môi trường là ứng dụng native Android hoặc iOS ở **debug build**, account test `test-A`, local note `NOTE-508`, operation `op-508` đã tồn tại trong outbox. API giả định `POST /v1/notes` ở test endpoint được cấp quyền. Không có PRACTICE_CONTEXT ngoài các fixture do bài này đưa ra.

**Yêu cầu:** xác định mỗi kịch bản cần dấu vết ở tầng nào, error kind nào, có HTTP status hay không, local outbox/UI cần xử lý thế nào, và nên viết test nào để tái hiện. **Không được giải quyết bằng cách log nguyên payload/tokens hoặc tắt TLS.**

### 15.2. Nhiệm vụ triển khai

1. Thiết kế một event schema có `requestId`, `operationId`, `attempt`, `method`, `routeTemplate`, status/kind, elapsed time, không ghi raw secret/body.
2. Gắn network event sink debug ở OkHttp hoặc URLSession adapter, bảo đảm release không có debug interception.
3. Bổ sung `domain events` cho Save local, HTTP attempt, receipt validated, DB ACK và UI state.
4. Dựng mock HTTP adapter để trả 201, 503, 400 và JSON malformed theo từng test độc lập.
5. Tạo transport fake báo DNS/connect/TLS/timeout theo các error kinds **không có status**.
6. Dùng controlled gate để giữ response A, đổi session A→B, rồi release.
7. Viết một DB test ACK commit fail sau HTTP 201.
8. Viết một backend idempotency test server commit rồi drop response.
9. Tái dựng timeline từ các mốc và tính duration đúng đơn vị.
10. Báo cáo theo tầng `UNIT`/`HTTP_ADAPTER`/`DB`/`BACKEND`/`ANDROID_DEVICE`/`IOS_DEVICE`.

### 15.3. Nhánh A — thành công: từ 10:00:00 đến SYNCED

Fixture cùng bảng 9.1:

```text
09:59:59.980 UI Save pressed.
09:59:59.990 Local Note + Outbox(op-508) committed.
10:00:00.000 HTTP attempt req-508-01 starts.
10:00:00.020 DNS resolved.
10:00:00.050 TCP connection established.
10:00:00.130 TLS handshake complete.
10:00:00.170 Request body sent.
10:00:00.290 HTTP 201 response headers received.
10:00:00.320 Response body received.
10:00:00.330 Receipt srv-508 / revision 1 validated.
10:00:00.345 Local outbox marked SYNCED and committed.
10:00:00.365 UI rendered SYNCED.
```

Tự tính:

\[
\begin{aligned}
T_{\mathrm{network+parse+DB}}
&=20+30+80+40+120+30+10+15\\
&=\boxed{345\ \text{ms}},\\[4pt]
T_{\mathrm{tap\to visible}}
&=20+345+20\\
&=\boxed{385\ \text{ms}}.
\end{aligned}
\]

**Tất cả là số liệu synthetic.** Không có quyền khẳng định latency trên thiết bị thật là 345/385 ms. Trong production, connection reuse có thể làm DNS/TCP/TLS không được đo ở mỗi request; server compute/transfer phases có thể overlap. Chỉ cộng các khoảng không overlap theo mốc của một fixture đã xác định.

### 15.4. Nhánh B — HTTP 503 có `Retry-After: 2`

Đây là một lượt kiểm thử **khác** với nhánh A:

```text
POST req-508-01, operationId=op-508.
HTTP response: status=503, Retry-After=2 seconds.
No accepted receipt is returned.
Local Outbox: RETRY_DUE, due not before t=2000ms.

At fake t=1999ms:
  no second HTTP request.

At fake t=2000ms:
  eligible for retry by policy.
  new requestId=req-508-02, same operationId=op-508.

If later HTTP 201 with valid receipt:
  commit local SYNCED; do not generate a new operationId.
```

**Đáp án:** đây là **HTTP-level temporary error**, không phải DNS/TLS failure. Ghi status=503 và retry policy, không log response body nếu chứa thông tin nội bộ. Test fake clock chứng minh threshold 2 giây, **không** chứng minh OS worker thực sẽ chạy đúng mốc.

### 15.5. Nhánh C — DNS không phân giải được

```text
Request built for configured host.
Transport returns UnknownHost/nameResolution failure.
No TCP/TLS completed, no HTTP response code.
Local Outbox remains READY/RETRY_DUE per policy.
UI: "Chưa kết nối được. Sẽ thử lại" (example UX).
```

**Đáp án:** status phải là `null`/unavailable, failure kind `NAME_RESOLUTION`. Kiểm configured host/debug DNS/network path; `api-debug.example.test` là host ví dụ không dùng cho actual DNS test. Không giả lỗi này bằng HTTP 404, vì 404 chứng minh HTTP-speaking endpoint đã trả response.

### 15.6. Nhánh D — TLS certificate trust fail

```text
DNS/connect succeed on authorized test endpoint.
TLS handshake/certificate validation fails.
No application HTTP status for that attempt.
App surfaces a safe connection-security message.
Outbox retains pending operation; do not bypass TLS.
```

**Đáp án:** phân loại `TLS_OR_SSL_FAILURE` hoặc mã URLError phù hợp; kiểm hostname/SAN, chain/expiration, trusted CA/debug proxy/pinning và clock. Không sử dụng trust-all/disable ATS trong release. Nếu môi trường không có test endpoint TLS kiểm soát, ghi **BLOCKED** cho integration, unit vẫn có thể kiểm error mapping.

### 15.7. Nhánh E — backend commit nhưng ACK bị mất

```text
Client POST req-508-01, op-508.
Server commits exactly one record srv-508, revision 1.
Response is dropped after commit.
Client reports transport timeout/connection lost.
Local outbox remains pending (no verified ACK).

Client retries req-508-02, op-508.
Backend idempotency ledger returns existing result.
Client commits local SYNCED after valid receipt.
```

**Đáp án:** không có HTTP status 201 được nhận ở attempt 1 dù backend đã commit. Test backend ledger đếm **một effect**, request logs có thể thấy hai attempts. Không tạo `op-509` cho retry nếu user không thực hiện mutation mới. Nếu backend không có idempotency, ghi rõ rủi ro duplicate và yêu cầu thiết kế server hỗ trợ.

### 15.8. Nhánh F — payload bị từ chối

Trong một test, client bỏ quên `text` trong JSON:

```json
{
  "clientNoteId": "NOTE-508",
  "baseRevision": null
}
```

Server test trả HTTP 400 với typed validation error:

```json
{
  "code": "VALIDATION_ERROR",
  "field": "text"
}
```

**Đáp án:** HTTP 400 là **response**, chẩn đoán DTO mapping/validation, không thử network retry nóng. Form nên giữ draft và hiển thị validation phù hợp. Một test **riêng** trả HTTP 200 nhưng `revision="one"` phải được xử lý là **decode/schema failure sau HTTP 200**, không được mark SYNCED.

### 15.9. Nhánh G — A logout, B login giữa request

```text
T0 request req-508-01 belongs to account A, generation=17.
T1 user logs out A; B logs in, generation=18.
T2 response/receipt for A arrives.
Expected:
  no A note or sync state appears in B UI.
  no use of B auth to upload A payload.
  commit only into A partition if current policy permits.
  otherwise preserve A outbox for safe reconciliation.
```

**Đáp án:** kiểm owner/session generation tại **commit**, không chỉ lúc request bắt đầu. Dùng fake gate để lặp lại thứ tự chính xác. Network log có thể ghi A request finished nhưng UI B không được render kết quả A.

### 15.10. Bảng tự đối chiếu nhanh

| Nhánh | Có HTTP status? | Điều kiện local SYNCED | Trọng tâm |
|---|---|---|---|
| A — 201 + receipt | Có, 201 | Receipt valid **và** DB ACK commit | End-to-end timeline |
| B — 503 | Có, 503 | Chưa, trừ khi retry riêng được ACK | Backoff/idempotency |
| C — DNS failure | Không | Không | Host/DNS/config |
| D — TLS failure | Không | Không | Trust/hostname/pinning |
| E — ACK lost | Client không nhận status | Chưa, cho đến reconcile ACK | Server idempotency |
| F — 400/malformed 200 | Có (400 hoặc 200 ở hai tests riêng) | Không nếu contract không valid | Schema/serialization |
| G — late A response | Có thể có 2xx | Chỉ dưới owner/session policy hợp lệ | Account isolation |

Không trộn nhánh: **một attempt không thể đồng thời “DNS không resolve” và “nhận HTTP 503”**. Nếu log có cả hai, khả năng đây là hai attempts/hosts khác nhau, hoặc gateway/proxy/redirect có nhiều network exchanges; cần correlation để xác nhận.

### 15.11. Phiếu bài thực hành

```text
LAB: NOTE-508 NETWORK DIAGNOSTICS
Case: DGN-__
Run ID: DIAG-NOTE-508-<synthetic-run>
Platform: ANDROID | IOS
Build/OS/device: <actual values, no device secrets>
Environment: DEBUG/STAGING AUTHORIZED
Account scope: test-A
Operation ID: op-508
Request attempt ID: req-508-01 or req-508-02
Route: POST /v1/notes

Given:
  local note/outbox state: [...]
  connectivity/test fault: [...]
  server response script: [201/503/400/none]

Observed:
  UI action -> repository event: [...]
  DNS/connect/TLS evidence: [...]
  HTTP status / response class: [...]
  safe payload schema/bytes: [...]
  decoder result: [...]
  local DB ACK result: [...]
  final UI sync state: [...]

Expected:
  no secret/raw body logged
  correct failure classification
  stable operation ID across retries
  no false success, no data loss/cross-account commit

Result by layer:
  UNIT: PASS / FAIL / BLOCKED / N/A
  HTTP_ADAPTER: PASS / FAIL / BLOCKED / N/A
  DATABASE: PASS / FAIL / BLOCKED / N/A
  BACKEND: PASS / FAIL / BLOCKED / N/A
  DEVICE: PASS / FAIL / BLOCKED / N/A
Evidence: sanitized event IDs, test report, DB snapshot,
          authorized server idempotency ledger
Limitations: [...]
```

### 15.12. Mục tiêu nâng cao

Thử thêm ba đường đi:

1. **HTTP/2 reused TLS connection:** không có DNS/TLS phase mới nhưng request vẫn thành công; metrics `nil` ở một số field không phải lỗi.
2. **Multipart upload streaming:** file 8 MiB synthetic, network drop giữa stream; không đọc cả file vào RAM để log; giữ file cho retry/resume và kiểm server effect.
3. **Session A→B khi request POST đã tới server:** backend xác thực A độc lập; app không render kết quả A trong B; nếu B thử GET NOTE-508, backend từ chối khi không có quyền.

Mỗi đường đi có fixtures và kết quả riêng. Không dùng data người dùng thật hoặc xuất traffic thô vào tài liệu. Nhận định “đã ổn trên iPhone thật” cần một lượt test thiết bị thật và evidence, không thể lấy từ URLProtocol fake.

## 16. Runbook ra quyết định khi nhận bug “không kết nối được”

### 16.1. Cây quyết định theo bằng chứng

```mermaid
flowchart TD
    A["Có UI action / operation event?"] -->|Không| B["Kiểm UI, ViewModel, lifecycle, queued work"]
    A -->|Có| C["HTTP client đã nhận request?"]
    C -->|Không| D["Kiểm repository, auth guard, scheduler và local outbox"]
    C -->|Có| E["Có HTTP status?"]
    E -->|Không| F{"Lỗi nào trước response?"}
    F -->|"DNS"| G["Host, resolver, Wi-Fi/VPN, environment"]
    F -->|"CONNECT"| H["Port, firewall, reachability, proxy"]
    F -->|"TLS"| I["Certificate, hostname, CA, ATS/pinning"]
    F -->|"TIMEOUT / RESET"| J["Phases, server trace, possible ACK loss"]
    E -->|Có| K{"HTTP status class?"}
    K -->|"2xx"| L["Validate body, schema, receipt, local DB"]
    K -->|"4xx"| M["Auth, permission, payload, conflict, rate limit"]
    K -->|"5xx"| N["Gateway/server/upstream, retry & idempotency"]
    L --> O["UI state matches persisted outcome?"]
    M --> O
    N --> O
```

Không mặc định mọi `IOException` đi qua đúng một nhánh; nếu URLSession/OkHttp follow redirects, proxy hoặc tự retry, một logical call có thể trải qua nhiều exchanges. Dùng request/attempt IDs để xác định **network exchange nào** tạo dấu vết.

### 16.2. Xử lý khi server không có request log

Kiểm theo thứ tự:

1. App URL/environment/host/port của lần thực thi có đúng staging cluster không?
2. Request được trigger hay outbox vẫn `READY` vì WorkManager/BGTask chưa được OS cấp lượt?
3. Android/iOS HTTP client có event `callStart` hoặc tương đương?
4. Có DNS/connect/TLS failure không?
5. Có proxy/gateway/WAF chặn trước application server không?
6. Hạ tầng log có sampling, delay hoặc index khác region/tenant không?
7. Clock của client và server có lệch? Search theo opaque correlation ID thay thời gian thô.

Nếu **không có network call** vì app offline, hành vi đúng của offline-first có thể là giữ outbox pending và sync sau; không phải bug “API không chạy”. Nếu server trả 503 từ gateway nhưng application server không có log, kiểm gateway traces mới đúng tầng.

### 16.3. Xử lý khi client có HTTP 201 nhưng UI chưa SYNCED

| Điểm kiểm | Nếu FAIL |
|---|---|
| Body response decode | Kiểm schema/type/content type; không mark SYNCED |
| Receipt có ID/revision/operation match | Reject invalid/stale receipt |
| Local DB transaction chạy | Kiểm SQLite/Room/Core Data/SwiftData exception |
| ClaimId/owner/session fence còn hợp lệ | Reject stale claim, không commit sang account khác |
| Outbox row update affected đúng 1 | Không báo ACK local khi 0 rows |
| UI quan sát local state | Kiểm Flow/SwiftUI subscription/lifecycle |
| UI wording | Phân biệt locally saved, pending và synced |

Đừng thêm một Boolean `isUploaded=true` trong ViewModel như cách chữa tức thời; nó có thể tạo false state qua process death hoặc account switch.

### 16.4. Xử lý khi client báo 503 liên tục

1. Xác minh đây thực sự là HTTP 503, không phải `URLError.timedOut` bị map nhầm.
2. Ghi `Retry-After`/rate-limit policy (không raw body).
3. Kiểm đúng gateway/server/environment, deploy status, upstream capacity và API response trace.
4. Kiểm app có retry storm do cả HTTP client và repository/worker cùng retry không.
5. Xác nhận `op-508` ổn định qua attempts để tránh duplicate.
6. Quan sát nextDueAt và OS background constraints; UI có pending explanation.
7. Khi 201, kiểm receipt + DB commit trước khi thông báo success.

Một 503 từ gateway không nhất thiết do API instance; phân biệt upstream 502/504, maintenance và proxy-generated responses dựa trên server logs/headers tin cậy, không dựa vào suy đoán.

### 16.5. Xử lý khi lỗi chỉ xuất hiện với ảnh/video

- So sánh request path/method/mime/schema với text-only POST.
- Kiểm kích thước file/HTTP entity, 413/415, file URI permission/lifetime.
- Kiểm TLS/read/write timeout theo upload duration và network switching.
- Kiểm background task được OS cấp thời gian/phương thức upload phù hợp.
- Kiểm multipart boundary do library tạo và đã gắn vào Content-Type đúng.
- Kiểm server có nhận hết file và xác nhận checksum/receipt hay không.
- Không dump binary, EXIF GPS hoặc tên file cá nhân để chia sẻ.
- Khi retry, kiểm file còn bền trong sandbox và opId không đổi.

### 16.6. Xử lý khi chỉ một thiết bị thất bại

So sánh:

| Thành phần | Vì sao có thể khác |
|---|---|
| Android API/iOS version | Trust store, TLS, networking stack, OS restrictions |
| OEM/device vendor | Power/background, proxy, CA behavior, network hardware |
| IPv4/IPv6 | Resolver/address preference, route/firewall khác |
| Wi-Fi/cellular/VPN | DNS, firewall, captive portal, private relay/proxy |
| Device clock/timezone | Certificate validity, signed timestamp, log alignment |
| Locale/input | UTF-8, IME, Unicode, payload validation |
| App installation state | Cached tokens/DB migration, stale config |
| Background/foreground | Worker/BGTask restrictions vs interactive request |

Không đề xuất reset toàn bộ máy/loại bỏ app data của người dùng thật khi chưa có phương án sao lưu/đồng ý. Test trên thiết bị thuộc quyền kiểm soát, dùng account synthetic và bảo vệ dữ liệu quan sát.

### 16.7. Xử lý khi debug proxy không thấy traffic

Trước khi đổi trust settings:

1. App có thực sự dùng HTTP stack mà proxy hỗ trợ không?
2. Proxy có được cấu hình trên **đúng device/emulator, network interface, app** không?
3. App có certificate pinning hoặc VPN bypass proxy không?
4. Request là WebView, OkHttp, URLSession background hay library riêng?
5. Connection có dùng QUIC/HTTP3 hoặc một protocol không được proxy thu không?
6. Request có thể lấy từ cache không cần network exchange mới không?
7. Server logs có cùng operation ID không?

Đừng tắt certificate verification/pinning trên release build chỉ vì proxy trống. Khi cần test với proxy, dùng một **debug-only profile được cấp quyền**, kiểm rollback và ghi rõ coverage limit.

## 17. Checklist an toàn trước khi merge hoặc phát hành

### 17.1. Debug instrumentation

- [ ] Chỉ instrument app/build/test account thuộc quyền kiểm soát; không tự động bật raw traffic capture.
- [ ] Logs có opaque request ID, operation ID, attempt number và route template.
- [ ] Không có raw Authorization/Cookie, email, OTP, mật khẩu, signed URL, report text, ảnh/EXIF trong logs.
- [ ] Unknown route không làm lộ raw dynamic path/query.
- [ ] Error class và HTTP status được ghi **tách biệt**.
- [ ] Metric duration nêu rõ `headers`, `body complete` hay `DB commit`.
- [ ] Logging không consume body stream, không gây exception/block request.
- [ ] EventListener/URLSession metrics được diễn giải đúng khi cache/connection reuse.
- [ ] Traceparent nếu sử dụng tuân chuẩn, không chứa user info, không propagate sang untrusted origins.
- [ ] Có quyền/retention cho logs, CI artifacts và proxy captures.

### 17.2. Cấu hình Android/iOS

- [ ] Android build variant debug/staging/release sử dụng base URL đúng, có test config review.
- [ ] Android `INTERNET` permission/manifest và HTTPS policy được cấu hình phù hợp.
- [ ] Android debug trust anchor nếu có chỉ theo policy và không mở trust-all.
- [ ] OkHttp/Retrofit interceptors/timeout/retry được inject mà không làm mất production auth/TLS config.
- [ ] Không nhầm HTTP 503 với exception DNS/connect/TLS.
- [ ] URLSession status được kiểm bằng `HTTPURLResponse.statusCode`, không chỉ `try await`.
- [ ] iOS ATS exceptions nếu có phải tối thiểu và không vô hiệu hóa TLS cho mọi host.
- [ ] URLSessionTaskMetrics fields `nil` được đánh unavailable thay 0.
- [ ] Background URLSession/WorkManager/BGTask được test theo OS scheduling, không hứa ETA tuyệt đối.
- [ ] Certificate pinning/hostname validation không bị gỡ trên release build để “dễ debug”.

### 17.3. Payload và response

- [ ] HTTP method, route, content type, charset và schema version đúng.
- [ ] JSON field names/types/required/null semantics được contract-tested.
- [ ] UTF-8 tiếng Việt/Unicode/emoji và escaped characters có round-trip tests.
- [ ] Content-Length/wire bytes/compressed bytes được phân biệt.
- [ ] Multipart boundary/MIME/file URI/file retention được kiểm với synthetic attachments.
- [ ] 400/401/403/404/409/412/413/415/422/429/5xx map thành typed outcomes.
- [ ] HTTP 304 không bị parse thành body rỗng/xóa cache.
- [ ] HTTP 201 chỉ là accepted khi receipt hợp lệ đúng owner/operation.
- [ ] Response parse failure không nâng `lastSuccess`/`SYNCED`.
- [ ] Server input validation/authorization không dựa vào client UI validation/log status.

### 17.4. Offline, retry và concurrency

- [ ] Local Save + outbox persist trong transaction hoặc có recovery journal.
- [ ] Stable operation ID được sinh một lần; request ID mới mỗi attempt.
- [ ] HTTP 503/429 xử lý Retry-After/backoff, tránh retry storm.
- [ ] DNS/TLS errors không tạo fake HTTP status.
- [ ] Timeout sau send được xem là outcome bất định về server commit.
- [ ] Backend idempotency ngăn duplicate effect khi mất ACK.
- [ ] Local markSynced kiểm claim/owner/session/revision và commit atomically.
- [ ] DB commit fail sau HTTP success có đường reconcile, không xóa draft.
- [ ] A logout/B login không trộn token, cache, UI/outbox của hai accounts.
- [ ] OS cancellation/background expiration giữ operation recoverable nếu chưa ACK.

### 17.5. Bằng chứng kiểm thử

- [ ] Unit tests dùng fake network/time, không chạm Internet thật.
- [ ] Android MockWebServer/Retrofit contract kiểm request và typed status.
- [ ] Swift URLProtocol/URLSession adapter test kiểm status, parser, cancellation.
- [ ] TLS/DNS/connect device integration có môi trường endpoint và quyền hợp lệ.
- [ ] Backend test có idempotency ledger/owner security và ACK-loss scenario.
- [ ] Database integration test có commit-fail/restart/stale-claim scenario.
- [ ] Có đúng phạm vi kết quả cho `DGN-01…DGN-80`, không đánh PASS test chưa chạy.
- [ ] Logs/ticket đã sanitize; chỉ lưu ảnh/debug data trong thời hạn cần thiết.
- [ ] Release build được review không chứa debug-only trust/HTTP body logging/auth bypass.
- [ ] Sau fix có regression test cho root cause thực, không chỉ thay timeout/ẩn lỗi UI.

## 18. Câu hỏi tự kiểm tra

1. Vì sao thông báo “Không thể đồng bộ” trên UI không đủ để kết luận lỗi nằm ở network?
2. Một thao tác Save tạo mấy operation ID, và retry có được sinh operation ID mới không?
3. Request ID khác operation ID ở điểm nào khi cùng một mutation có hai HTTP attempts?
4. Trace ID theo W3C Trace Context có được phép lấy từ email/phone hoặc literal `trace-508` không?
5. Vì sao nên log route template thay vì raw URL path/query?
6. Một hash không khóa của email đã đủ an toàn để đưa vào telemetry chưa?
7. Vì sao không nên bật `HttpLoggingInterceptor.Level.BODY` làm mặc định ngay cả trong debug?
8. Việc dùng `response.body.string()` trong một interceptor có thể phá request/response parsing ra sao?
9. Một event ghi `elapsedToHeadersMs` có đo được thời gian JSON decode/Room commit không?
10. OkHttp application interceptor và network interceptor có cùng phạm vi quan sát không?
11. `EventListener` thiếu DNS/TLS callbacks có chứng minh call không dùng DNS/TLS không?
12. Vì sao có thể không thấy request trong Android Studio Network Inspector dù server đã nhận?
13. Trong URLSession, HTTP 503 có tự động throw `URLError` không?
14. Một `URLError.timedOut` có đồng nghĩa với HTTP 504 không?
15. `URLSessionTaskMetrics` có thể có trường DNS/TLS `nil` vì những lý do nào?
16. Khi `URLSession.data(for:)` trả 201 nhưng JSON `revision="one"`, đây là lỗi tầng nào?
17. Vì sao `receivedBytes=Data.count` không nhất thiết bằng bytes trên wire?
18. Một request JSON có thể sai Content-Type mà JSON text vẫn đúng cú pháp không?
19. Khi gửi multipart ảnh, boundary nên do đâu tạo và vì sao file size không bằng HTTP body size?
20. Thế nào là khác biệt giữa JSON field missing và explicit `null`?
21. Tại sao không nên dùng Kotlin UTF-16 length như số byte UTF-8 cho tiếng Việt?
22. HTTP 400, 409, 429 và 503 nên khác nhau về retry policy ra sao?
23. HTTP 304 có nghĩa là client phải xóa local cache vì body rỗng không?
24. Một lỗi DNS/SSL có HTTP status tương ứng trực tiếp không?
25. TLS hostname/SAN mismatch có nên sửa bằng cách accept-all hostnames không?
26. Android debug trust anchors và iOS ATS exceptions phải được giới hạn thế nào?
27. Vì sao `localhost` trên Android emulator khác localhost trên máy phát triển?
28. Native OkHttp/URLSession có chịu CORS giống một trang browser không?
29. Khi thiết bị chuyển Wi-Fi sang cellular giữa upload, điều gì chưa biết về server commit?
30. Vì sao một HTTP 503 do gateway phát không chứng minh app server đã thấy request?
31. Nếu server commit rồi ACK mất, client có thể biết chắc chưa lưu chỉ từ timeout không?
32. Backend idempotency khác local outbox claim lease ở điểm nào?
33. HTTP 201 + receipt valid đã đủ để UI hiển thị SYNCED khi local DB write fail chưa?
34. Tại sao một reply của A đến sau khi B login cần được kiểm owner/session ở thời điểm commit?
35. Làm thế nào dùng controlled gate tái hiện lỗi A→B mà không `sleep()`?
36. Với Retry-After 2 giây, tại t=1.999 giây và t=2 giây expected khác thế nào?
37. Trong timeline synthetic, vì sao tổng network/parse/DB là 345 ms còn tap→UI render 385 ms?
38. Nếu clock client và server lệch 2 giây, nên dùng gì để correlate và đo duration?
39. Một test MockWebServer/URLProtocol PASS có chứng minh TLS pinning/OS background trên thiết bị thật đã PASS không?
40. Một ticket chẩn đoán cần ghi những evidence/limitations gì để đội Android, iOS và backend cùng tái hiện mà không lộ dữ liệu người dùng?

## 19. Tóm tắt thực hành và nguyên tắc mang sang dự án thật

Một quy trình chẩn đoán request tốt không bắt đầu bằng việc “in hết JSON”, mà bằng **định danh operation, xác định checkpoint và ghi metadata an toàn**. Với Android, kết hợp UI/repository events, OkHttp interceptors/EventListener, Logcat, Network Inspector, Room state và server trace. Với iOS, kết hợp SwiftUI/UIKit state, URLSession/URLError/URLSessionTaskMetrics, Console/Instruments, SwiftData/Core Data/SQLite và backend logs. Khi debug một ứng dụng đa nền tảng, những nguyên tắc network/payload/privacy giống nhau nhưng **SDK instrumentation, OS trust/lifecycle và background delivery** cần được kiểm riêng cho Android và iOS.

Hãy giữ trong đầu chuỗi phân biệt:

```text
UI action
  -> local operation persisted
  -> request constructed
  -> DNS/connect/TLS/transport
  -> HTTP status and response body
  -> payload decode/validation
  -> local receipt transaction
  -> active-session UI state
```

**Không có HTTP status** có thể do lỗi ở DNS/connect/TLS/response transport; **có HTTP 503** nghĩa là có một response từ HTTP hop, nhưng chưa chứng minh server mutation không xảy ra; **có HTTP 201** chưa đảm bảo JSON receipt hợp lệ hay database đã commit. Đối với `NOTE-508`, operation `op-508` phải ổn định qua retries, request IDs thay theo attempts và tài khoản A không được chảy vào phiên B. Trong timeline synthetic thành công, 345 ms là từ request start tới local commit; 385 ms là từ thao tác UI tới khi trạng thái SYNCED được render. Những con số đó là bài tập, không phải cam kết hiệu năng.

**Kết luận:** theo dõi request, payload và lỗi kết nối trong môi trường debug là kỹ năng **thu hẹp nguyên nhân một cách có thể kiểm chứng**, không phải mở rộng lượng dữ liệu được thu thập. Tách transport, HTTP, serialization, backend và local/UI state; dựng synthetic fixtures để tái hiện; bảo vệ token/PII ngay cả trong debug; sửa đúng tầng và bổ sung regression test có bằng chứng. Đó là nền tảng để ứng dụng Android/iOS xử lý mạng chập chờn, đồng bộ offline và lỗi server một cách đáng tin cậy mà không đánh đổi quyền riêng tư của người dùng.











