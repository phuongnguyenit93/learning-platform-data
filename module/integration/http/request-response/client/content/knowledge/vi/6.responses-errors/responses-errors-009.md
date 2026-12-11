# Giữ thông tin chẩn đoán có giới hạn khi ánh xạ ngoại lệ

## 1. Bài toán: ánh xạ lỗi mà vẫn điều tra được nguyên nhân

Một HTTP client tin cậy cần chuyển các lỗi từ tầng mạng, giao thức HTTP và hợp đồng nghiệp vụ thành kiểu lỗi mà ứng dụng gọi nó hiểu được. Tuy nhiên, nếu chỉ đổi tất cả thành `IntegrationException("Call failed")`, người vận hành sẽ không biết lỗi đến từ DNS, TLS, timeout, `429 Too Many Requests` hay body phản hồi không đúng định dạng.

Ở chiều ngược lại, việc giữ nguyên toàn bộ HTTP response, URL đầy đủ, access token, header xác thực, request/response body và exception message của thư viện có thể làm lộ dữ liệu cá nhân, chiếm quá nhiều bộ nhớ hoặc khiến log vượt giới hạn.

Trong chương **Phản hồi và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu của bài là xây dựng một cơ chế **ánh xạ ngoại lệ có thông tin chẩn đoán vừa đủ, có giới hạn và an toàn**. Cơ chế này áp dụng khi gọi dịch vụ bằng JDK `HttpClient`, Spring `RestClient` hoặc `WebClient`, đồng thời hỗ trợ timeout, retry, quản lý kết nối và quan sát khi mạng hoạt động bất thường.

Ví dụ ứng dụng gửi `POST /payments`:

| Tình huống | Ánh xạ quá đơn giản | Thông tin tối thiểu cần giữ |
| --- | --- | --- |
| DNS không phân giải tên miền | `ServiceUnavailable` | Nhóm lỗi `DNS/TRANSPORT`, dịch vụ đích, thao tác, attempt, thời gian |
| TLS certificate không tin cậy | `ServiceUnavailable` | Nhóm `TLS`, nguyên nhân gốc, không giữ/chụp private key |
| HTTP `429` | `RequestFailed` | Status `429`, `Retry-After` nếu hợp lệ, request ID, attempt |
| HTTP `422` với mã nghiệp vụ `LIMIT_EXCEEDED` | `RequestFailed` | Status `422`, mã lỗi nghiệp vụ đã xác thực, không sao chép toàn bộ mô tả chứa PII |
| HTTP `500` trả HTML dài nhiều MB | `RequestFailed` | Status `500`, content type, cờ body quá giới hạn; tránh giữ HTML đầy đủ |
| Timeout sau khi gửi `POST` | `RequestFailed` | Nhóm `TIMEOUT` và trạng thái xử lý từ xa **chưa xác định** |

**Nguyên tắc:** *giữ các sự kiện cần để quyết định và chẩn đoán, không giữ mọi dữ liệu mà thư viện tình cờ cung cấp*. Một exception được ánh xạ tốt phản ánh **loại lỗi**, **bằng chứng hiện có**, **mức độ chắc chắn** và **nguyên nhân gốc**.

## 2. Phân biệt tín hiệu tầng mạng, HTTP và nghiệp vụ

Một HTTP request đi từ URI qua DNS, kết nối TCP, TLS và quá trình gửi/nhận phản hồi. Lỗi ở các giai đoạn khác nhau cho phép kết luận khác nhau.

~~~mermaid
flowchart TD
    A["HTTP client gọi endpoint"] --> B{"Có HTTP response?"}
    B -- "Không" --> C["Lỗi DNS/TCP/TLS/timeout/I/O"]
    C --> D["Phân loại transport và giữ cause"]
    B -- "Có" --> E["Đọc status, header, body có giới hạn"]
    E --> F{"Status/hợp đồng?"}
    F -- "4xx/5xx" --> G["Lỗi HTTP hoặc từ chối theo hợp đồng"]
    F -- "2xx, dữ liệu sai" --> H["Lỗi hợp đồng phản hồi"]
    F -- "2xx, đang xử lý" --> I["Pending, chưa hoàn thành nghiệp vụ"]
    F -- "2xx, hợp lệ" --> J["Hoàn tất hoặc kết quả nghiệp vụ hợp lệ"]
    D --> K["Trả kết quả/exception chuẩn hóa"]
    G --> K
    H --> K
~~~

### 2.1. Không có HTTP response hoàn chỉnh

- `UnknownHostException`: có thể là tên miền sai hoặc lỗi DNS.
- `ConnectException`: kết nối bị từ chối hoặc có vấn đề ở tầng kết nối; không mặc nhiên là DNS.
- `SSLHandshakeException`: bắt tay TLS hoặc xác thực chứng chỉ thất bại.
- `HttpTimeoutException`: timeout trong quá trình thực hiện request; không khẳng định server chưa xử lý.
- `IOException` khi gửi/đọc dữ liệu: có thể là socket reset, proxy đóng kết nối hoặc lỗi đọc response.

Trong các trường hợp trên, **status HTTP có thể không tồn tại**. Tuyệt đối không tự gán status `500` cho lỗi mạng: `500` là một HTTP response do máy chủ hoặc thành phần HTTP trả về, không phải giá trị mặc định cho mọi sự cố tích hợp.

### 2.2. Đã có HTTP response

Nhận status `400`, `429` hay `503` là một tình huống khác với “không kết nối được”. Cần giữ nguyên mã status gốc để caller quyết định:

- `400/422`: thường cần sửa dữ liệu hoặc hợp đồng.
- `401/403`: xác thực hoặc phân quyền.
- `404`: tài nguyên không tồn tại, hoặc trạng thái nghiệp vụ tùy API.
- `409`: xung đột, có thể do thao tác lặp.
- `429`: rate limit; cân nhắc chính sách retry.
- `502/503/504`: lỗi gateway/upstream hoặc tạm thời không sẵn sàng; không suy đoán side effect chắc chắn chưa xảy ra.

Một số framework mặc định ném exception cho HTTP `4xx/5xx`. Đó vẫn là **lỗi có response HTTP**; không được ánh xạ chung thành lỗi mạng chỉ vì chương trình bắt được exception.

### 2.3. Phản hồi HTTP thành công nhưng sai hợp đồng

Với `HTTP 200` chứa JSON không parse được, hoặc thiếu trường `paymentId` bắt buộc, lỗi thích hợp là **response contract violation**. Nếu `HTTP 202 Accepted` và body có operation ID, caller thường phải theo dõi tác vụ; không chuyển ngay thành “hoàn tất”.

Một API có thể trả `200` cùng `{"success":false,"code":"LIMIT_EXCEEDED"}`. Nếu hợp đồng định nghĩa kết quả đó là từ chối nghiệp vụ, adapter phải ánh xạ thành loại nghiệp vụ phù hợp, nhưng vẫn lưu HTTP status `200` trong dữ liệu chẩn đoán.

## 3. Thiết kế một ngân sách thông tin chẩn đoán

“Có giới hạn” cần được cụ thể hóa bằng **giới hạn số byte/ký tự, số trường, nguồn dữ liệu và thời gian lưu**, không chỉ bằng việc “đừng log quá nhiều”.

### 3.1. Các trường được giữ có chủ đích

Bảng sau là **ngân sách minh họa**, không phải chuẩn bắt buộc cho mọi hệ thống. Thay đổi theo dữ liệu, logging policy và yêu cầu vận hành:

| Trường | Nguồn | Chính sách gợi ý |
| --- | --- | --- |
| `dependency` | Cấu hình client | Mã dịch vụ đã biết, ví dụ `payment-provider`; không lấy raw URL |
| `operation` | Code nghiệp vụ | Tên thao tác cố định, ví dụ `authorizePayment` |
| `method` | Request | Một trong các method được phép |
| `routeTemplate` | Cấu hình route | `/payments/{paymentId}`, không giữ ID cụ thể từ path |
| `phase` / `failureKind` | Bộ phân loại lỗi | Enum như `DNS`, `TLS`, `TIMEOUT`, `HTTP_STATUS`, `CONTRACT` |
| `httpStatus` | Response | Số nguyên `100–599` khi thật sự có status |
| `providerCode` | Trường lỗi có hợp đồng | Chỉ giữ mã trong allowlist, ví dụ chuỗi chữ hoa/số/gạch dưới tối đa 48 ký tự |
| `providerRequestId` | Header phản hồi đã chọn | Chỉ nhận dạng hợp lệ, tối đa khoảng 96 ký tự |
| `retryAfter` | Header phản hồi | Parse thành thời điểm/độ trễ có giới hạn, không log raw header dài |
| `attempt` | Chính sách retry | Số lần thử, dạng số nguyên, không âm |
| `elapsedMillis` | Đồng hồ đơn điệu | Độ trễ đo bằng `System.nanoTime()` |
| `bodyTruncated` | Bộ đọc body giới hạn | Boolean, cho biết mẫu body có vượt ngưỡng hay không |
| `traceId` | Context tracing tin cậy | Giữ ID đã xác thực/chuẩn hóa, không đưa dữ liệu cá nhân vào metric label |
| `cause` | Exception gốc | Giữ làm nguyên nhân nội bộ, kiểm soát cách log/serialize |

**Các trường tránh lưu thẳng:** Authorization, Cookie, Set-Cookie, API key, URI chứa token trong query, raw request/response body, thông tin thẻ, password, tên khách hàng, payload file, stack trace của dịch vụ bên ngoài hoặc toàn bộ header map.

### 3.2. Giới hạn theo tầng

Có ba ranh giới cần phân biệt:

1. **Giới hạn đọc/buffer:** ngăn body lỗi lớn đi vào RAM. Ví dụ chỉ đọc tối đa 4 KiB cộng một byte để phát hiện bị cắt.
2. **Giới hạn trích xuất:** chỉ chọn mã lỗi, request ID hoặc trường có cấu trúc; không đặt toàn bộ mẫu body đã đọc vào exception.
3. **Giới hạn ghi log và truyền exception:** chỉ ghi các field đã qua kiểm tra, hạn chế số lượng/độ dài và vòng đời lưu trữ.

Chỉ cắt chuỗi bằng `substring(0, 500)` **sau khi** thư viện đã buffer một body 100 MB không giải quyết được rủi ro tiêu thụ bộ nhớ. Giới hạn cần được áp dụng càng sớm càng tốt ở điểm đọc hoặc decode body.

### 3.3. Không nhầm giữa bytes và ký tự

Giới hạn 4 KiB có nghĩa là **4096 byte**, không đồng nghĩa 4096 ký tự Unicode. Cắt mảng byte UTF-8 giữa chừng có thể làm hỏng ký tự tiếng Việt. Nếu cần hiển thị một đoạn text an toàn, hãy decode bằng bộ giải mã có chính sách rõ ràng hoặc tốt hơn là parse schema lỗi đã biết và chỉ trích xuất field được phép.

Mẫu body bị cắt có thể là JSON không đầy đủ. Không tự parse nó thành đối tượng nghiệp vụ rồi kết luận API trả JSON sai; hãy lưu cờ `bodyTruncated=true` và coi mẫu đó chỉ là dữ liệu chẩn đoán, không phải toàn bộ response.

## 4. Chỉ giữ những gì giải thích được lỗi

### 4.1. Mã trạng thái, mã lỗi và Problem Details

Khi API trả cấu trúc lỗi theo hợp đồng, nên ưu tiên **mã lỗi ổn định** thay cho message tự do.

Ví dụ phản hồi dạng Problem Details:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req_8fa2

{
  "type": "https://api.example.com/problems/limit-exceeded",
  "title": "Limit exceeded",
  "status": 422,
  "detail": "Customer 958... exceeded a configured limit",
  "code": "LIMIT_EXCEEDED"
}
~~~

Có thể giữ `httpStatus=422`, `providerCode=LIMIT_EXCEEDED`, `providerRequestId=req_8fa2`. Trường `detail` chứa thông tin khách hàng nên **không được** log nguyên văn. Trường `title` hay `type` cũng phải được kiểm soát vì dữ liệu từ đối tác vẫn là dữ liệu không tin cậy.

Không phải mọi API đều dùng Problem Details và `code` không phải trường bắt buộc trong chuẩn đó. Hãy dựa vào **hợp đồng cụ thể** để ánh xạ field, đồng thời kiểm tra độ dài, kiểu và tập ký tự. Nếu schema không đáng tin cậy hoặc content type khác dự kiến, giữ status và cờ lỗi hợp đồng; không đoán một mã lỗi từ HTML.

### 4.2. Chỉ lấy header đã cho phép

Header `X-Request-ID` hoặc một correlation ID do đối tác cung cấp có thể giúp đối soát với họ. Tuy nhiên giá trị header do phía ngoài gửi đến vẫn phải được xem là không tin cậy: có thể rất dài hoặc chứa ký tự điều khiển.

Chỉ lấy những header có ý nghĩa trong quan sát hoặc retry, ví dụ `X-Request-ID`, `Retry-After` và `Content-Type` sau khi kiểm tra. Không copy toàn bộ headers vào exception hay log vì có thể gồm `Set-Cookie`, token hoặc dữ liệu nhạy cảm khác.

Với `Retry-After`, theo HTTP header có thể là **số giây** hoặc **HTTP-date**. Việc log nên lưu độ trễ đã parse và giới hạn phù hợp chính sách retry; một chuỗi dài hoặc không parse được không nên trở thành label/exception message.

### 4.3. URI và các giá trị nhận dạng

Nhiều endpoint chứa ID thực tế trong path, ví dụ `/customers/0123456789/documents`. Nếu log nguyên URI có thể làm lộ dữ liệu hoặc khiến metric cardinality tăng mạnh. Dùng **route template** như `/customers/{customerId}/documents`, chỉ giữ request/correlation ID đã được chuẩn hóa nếu cần truy vết.

Không log raw query string vì đôi khi chứa email, mã tìm kiếm, access token hay chữ ký URL. Một tên dependency và tên operation ổn định thường đủ để khoanh vùng sự cố.

## 5. Mô hình ngoại lệ có cấu trúc

Có thể dùng một kiểu exception chung cho ranh giới tích hợp, với thông tin chẩn đoán bất biến:

~~~mermaid
classDiagram
    class RemoteCallException {
        +FailureKind kind
        +CallDiagnostic diagnostic
        +Throwable cause
    }
    class CallDiagnostic {
        +String dependency
        +String operation
        +String method
        +String routeTemplate
        +Integer httpStatus
        +String providerRequestId
        +long elapsedMillis
        +int attempt
        +boolean bodyTruncated
    }
    class FailureKind {
        <<enumeration>>
        DNS
        CONNECT
        TLS
        TIMEOUT
        TRANSPORT
        HTTP_STATUS
        RESPONSE_BODY_IO
        CONTRACT
    }
    RemoteCallException --> FailureKind
    RemoteCallException --> CallDiagnostic
~~~

Một đối tượng exception nên bảo đảm:

- **Kind ổn định:** caller không phải parse text từ `getMessage()`.
- **Status chỉ khi có response:** `null` nếu chưa nhận được HTTP response đủ tin cậy.
- **Diagnostic có giới hạn:** không chứa raw body hoặc toàn bộ header.
- **Cause được bảo toàn:** chuỗi nguyên nhân từ thư viện được gắn qua `new RemoteCallException(..., cause)`, giúp điều tra trong vùng log được kiểm soát.
- **Message chung, an toàn:** ví dụ “Upstream request failed”; không ghép exception message gốc hoặc response body vào message trả ra ngoài.

Lưu ý: **giữ cause không có nghĩa luôn log toàn bộ cause**. Một số exception có message chứa URI, query hoặc dữ liệu từ remote. Logger có thể tự in message và stack trace khi truyền object exception. Vì vậy cần phân quyền log, chủ động quyết định nơi nào có thể in cause, có cơ chế khử nhạy cảm và không serialize toàn bộ Throwable trong API response gửi cho người dùng.

### 5.1. Khi nào cần các lớp exception riêng?

Có hai thiết kế thường gặp:

1. Một `RemoteCallException` với `kind` và `diagnostic` bất biến, thích hợp khi caller xử lý theo enum.
2. Các subclass như `RemoteTimeoutException`, `RemoteHttpException` và `RemoteContractException`, phù hợp nếu caller cần catch bằng loại.

Dù chọn cách nào, vẫn phải **tránh bọc exception nhiều tầng mà mất status/cause**. Mỗi lớp adapter chỉ nên dịch nghĩa ở một ranh giới được định nghĩa; nếu lỗi đã chuẩn hóa, thường nên truyền tiếp thay vì bọc lại không cần thiết.

## 6. Ví dụ hoàn chỉnh với JDK HttpClient

Ví dụ Java 17+ này minh họa thao tác DELETE mà hợp đồng quy định **thành công khi nhận `204 No Content`**. Các status khác được ánh xạ theo loại lỗi. Để chẩn đoán một response lỗi, client chỉ đọc tối đa **4097 byte**, qua đó xác định có vượt mức **4096 byte** hay không; bản thân nội dung body không được giữ vào exception.

Ví dụ cố ý không xây API request từ dữ liệu người dùng; caller phải tạo `HttpRequest` bằng URI đã kiểm tra và cung cấp `attempt` đã biết. Một client thực tế cần cấu hình authentication và retry riêng.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public final class SafeDeleteClient {
    private static final int MAX_ERROR_BYTES = 4096;
    private final HttpClient client;

    public SafeDeleteClient(HttpClient client) {
        this.client = client;
    }

    public enum FailureKind {
        TLS, TIMEOUT, TRANSPORT, HTTP_STATUS,
        RESPONSE_BODY_IO, CONTRACT, INTERRUPTED
    }

    public record CallDiagnostic(
            String dependency,
            String operation,
            String method,
            String routeTemplate,
            Integer httpStatus,
            String providerRequestId,
            long elapsedMillis,
            int attempt,
            boolean bodyTruncated) {}

    public static final class RemoteCallException
            extends RuntimeException {
        private final FailureKind kind;
        private final CallDiagnostic diagnostic;

        public RemoteCallException(
                FailureKind kind,
                CallDiagnostic diagnostic,
                Throwable cause) {
            // Không ghép message của cause hoặc raw body vào message.
            super("Upstream request failed: " + kind, cause);
            this.kind = kind;
            this.diagnostic = diagnostic;
        }

        public FailureKind kind() {
            return kind;
        }

        public CallDiagnostic diagnostic() {
            return diagnostic;
        }
    }

    private static String safeRequestId(HttpHeaders headers) {
        return headers.firstValue("X-Request-ID")
                .filter(v -> v.matches("[A-Za-z0-9._:-]{1,96}"))
                .orElse(null);
    }

    private static long elapsedMillis(long startedNanos) {
        return Duration.ofNanos(
                System.nanoTime() - startedNanos).toMillis();
    }

    private static RemoteCallException failure(
            FailureKind kind,
            Integer httpStatus,
            String requestId,
            long startedNanos,
            int attempt,
            boolean truncated,
            Throwable cause) {
        var diagnostic = new CallDiagnostic(
                "document-provider", "deleteDocument",
                "DELETE", "/documents/{documentId}",
                httpStatus, requestId, elapsedMillis(startedNanos),
                attempt, truncated);
        return new RemoteCallException(kind, diagnostic, cause);
    }

    public void deleteExpectingNoContent(
            HttpRequest request, int attempt) {
        long start = System.nanoTime();
        final HttpResponse<InputStream> response;

        try {
            response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw failure(FailureKind.INTERRUPTED, null, null,
                    start, attempt, false, e);
        } catch (HttpTimeoutException e) {
            throw failure(FailureKind.TIMEOUT, null, null,
                    start, attempt, false, e);
        } catch (SSLHandshakeException e) {
            throw failure(FailureKind.TLS, null, null,
                    start, attempt, false, e);
        } catch (IOException e) {
            throw failure(FailureKind.TRANSPORT, null, null,
                    start, attempt, false, e);
        }

        int status = response.statusCode();
        String requestId = safeRequestId(response.headers());

        // Thao tác này chỉ xem 204 là thành công theo contract.
        // Đóng stream ở mọi nhánh để tránh rò rỉ tài nguyên.
        try (InputStream in = response.body()) {
            if (status == 204) {
                return;
            }

            // Giới hạn số byte được đọc, không lưu nội dung vào
            // exception hoặc log. Đọc thêm một byte để phát hiện cắt.
            byte[] prefix = in.readNBytes(MAX_ERROR_BYTES + 1);
            boolean truncated = prefix.length > MAX_ERROR_BYTES;

            FailureKind kind = (status >= 400 && status <= 599)
                    ? FailureKind.HTTP_STATUS
                    : FailureKind.CONTRACT;

            throw failure(kind, status, requestId,
                    start, attempt, truncated, null);
        } catch (IOException e) {
            // Header/status đã có: giữ status dù lỗi đọc body.
            throw failure(FailureKind.RESPONSE_BODY_IO,
                    status, requestId, start, attempt, false, e);
        }
    }
}
~~~

Ví dụ dùng client đã tái sử dụng:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient shared = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

SafeDeleteClient adapter = new SafeDeleteClient(shared);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/documents/42"))
        .timeout(Duration.ofSeconds(8))
        .header("Accept", "application/json")
        .DELETE()
        .build();

try {
    adapter.deleteExpectingNoContent(request, 1);
} catch (SafeDeleteClient.RemoteCallException e) {
    var d = e.diagnostic();
    // Ghi các trường đã kiểm soát; không log raw body/cause.
    System.out.printf(
            "kind=%s dependency=%s route=%s status=%s attempt=%d%n",
            e.kind(), d.dependency(), d.routeTemplate(),
            d.httpStatus(), d.attempt());
    throw e;
}
~~~

### 6.1. Những điểm đúng và giới hạn của ví dụ

- Khi JDK `HttpClient.send(...)` nhận status `404/500`, nó thường trả `HttpResponse`; status đó **không tự làm JDK ném HTTP-status exception**.
- `BodyHandlers.ofInputStream()` giúp tránh việc `ofString()` hoặc `ofByteArray()` tải toàn bộ error body vào RAM trước khi adapter áp giới hạn.
- Đóng `InputStream` sau khi đọc prefix giới hạn ngăn rò rỉ tài nguyên; **đóng sớm** một response chưa đọc hết có thể khiến connection không được tái sử dụng. Đây là trade-off cần chấp nhận hoặc xử lý bằng chính sách drain an toàn trong client thực tế.
- `bodyTruncated=true` ở đây có nghĩa **body có nhiều hơn 4096 byte tại thời điểm đọc**, không có nghĩa đã parse toàn bộ JSON. Nếu server không trả body hoặc đóng đúng 4096 byte, cờ là false.
- Lỗi đọc stream sau khi nhận status được gắn nhãn `RESPONSE_BODY_IO` và giữ nguyên `httpStatus`. Lỗi `IOException` xảy ra trước khi có `HttpResponse` được gắn `TRANSPORT` với status null.
- `elapsedMillis` trong ví dụ bao gồm thời gian tới lúc nhận status và đọc prefix giới hạn; không phải một chỉ số chỉ riêng thời gian server xử lý.
- Với `204`, ví dụ mong đợi không có body theo HTTP semantics; với các endpoint trả dữ liệu ở `200`, cần đọc và xác thực success body theo hợp đồng riêng, có giới hạn kích thước tương ứng.
- Enum chỉ phân biệt `TLS`, `TIMEOUT` và lỗi `TRANSPORT` tổng quát. Nếu cần tách DNS/CONNECT trong sản phẩm thật, phân loại thêm dựa trên loại cause và chain mà thư viện thực tế trả về, tránh dựa trên nội dung message.

### 6.2. Vì sao không giữ raw error body trong exception?

Một gateway có thể trả trang HTML dài, phản hồi JSON có giá trị cá nhân hoặc body nhị phân. Đưa nguyên body vào `RemoteCallException` làm exception trở thành nơi lưu dữ liệu ngoài ý muốn và có nguy cơ xuất hiện ở log, error reporting hay API response.

Nếu service cần mã nghiệp vụ cụ thể, có thể mở rộng adapter bằng cách parse **một response JSON nhỏ, chưa bị cắt, đúng media type và schema đã biết**, rồi chỉ giữ giá trị trường `code` sau validation (ví dụ regex `[A-Z][A-Z0-9_]{0,47}`). Nếu parse lỗi hoặc body bị cắt, không cố suy luận business code từ một đoạn text.

Ví dụ đoạn kiểm tra mã được phép sau khi đã parse JSON bằng một JSON parser tin cậy:

~~~java
private static String allowedProviderCode(String rawCode) {
    if (rawCode == null) return null;
    return rawCode.matches("[A-Z][A-Z0-9_]{0,47}")
            ? rawCode : null;
}
~~~

Regex này chỉ là **cổng lọc độ dài/tập ký tự**; còn phải kiểm tra mã có nằm trong tập mã API công bố nếu cần tránh giá trị lạ. Không parse HTML hoặc text không rõ định dạng bằng regex chỉ để “đoán” lỗi.

## 7. Spring RestClient: hai nhánh exception khác nhau

Với Spring `RestClient.retrieve()`, phản hồi `4xx/5xx` thường được biểu diễn bằng `RestClientResponseException` (và các subtype), còn lỗi I/O thường qua `ResourceAccessException`. Vì vậy ánh xạ riêng hai nhánh trước khi dùng một kiểu `RemoteCallException` thống nhất.

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

try {
    restClient.delete()
            .uri("/documents/{id}", "42")
            .retrieve()
            .toBodilessEntity();
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    // Giữ status và cause, chỉ trích xuất header/body theo allowlist.
    // getResponseBodyAsByteArray() có thể đã được buffer từ trước.
    throw mapHttpStatus(status, ex);
} catch (ResourceAccessException ex) {
    // Phân loại timeout, TLS hoặc transport từ chuỗi cause có kiểu rõ.
    throw mapTransport(ex);
}
~~~

`mapHttpStatus(...)` và `mapTransport(...)` trong đoạn trên là các hàm adapter **cần tự triển khai**; đoạn code minh họa vị trí ánh xạ, không phải một class Java độc lập có thể biên dịch nguyên trạng.

Điểm cần chú ý với `RestClient`:

1. `RestClientResponseException` cung cấp status/header/body để phân tích khi lỗi HTTP, nhưng body trong exception có thể đã được buffer; **cắt lại khi log không thay thế giới hạn đọc ở tầng client**.
2. `ex.getMessage()` hoặc `ex.getResponseBodyAsString()` không nên được ghi thẳng vào log. Message có thể gồm response body hay chi tiết từ phía ngoài.
3. Cần kiểm tra request factory, converter và quy tắc giới hạn dữ liệu phù hợp phiên bản Spring đang dùng. Nếu cần kiểm soát nghiêm kích thước error body, dùng cách đọc/stream có giới hạn tại tầng thấp hơn hoặc cấu hình client tương ứng.
4. Khi dùng `RestClient.exchange(...)`, code callback có thể tự xử lý status; cơ chế status handler mặc định của `retrieve()` không được áp dụng theo cùng cách. Hãy chủ động phân loại và tiêu thụ/đóng body đúng cách.

**Không ánh xạ mọi `ResourceAccessException` thành timeout:** nó cũng có thể bao `ConnectException`, `SSLException` và các `IOException` khác. Muốn chính xác, duyệt cause chain có giới hạn số tầng, kiểm tra kiểu exception, không parse nội dung message.

## 8. Spring WebClient: ánh xạ trong reactive pipeline

Với Spring `WebClient.retrieve()`, HTTP `4xx/5xx` thường biến thành luồng lỗi `WebClientResponseException`, còn lỗi kết nối có thể biểu diễn bằng `WebClientRequestException`. Việc ánh xạ nên nằm ở ranh giới adapter, đồng thời tránh tạo thêm một exception chứa toàn bộ response.

Ví dụ đơn giản có giới hạn kích thước decode body thông qua cấu hình codec:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(8 * 1024))
        .build();

Mono<Void> result = webClient.delete()
        .uri("/documents/{id}", "42")
        .retrieve()
        .onStatus(HttpStatusCode::isError, response ->
            response.bodyToMono(byte[].class)
                .defaultIfEmpty(new byte[0])
                .map(bytes -> new ProviderHttpFailure(
                        response.statusCode().value(),
                        bytes.length)))
        .bodyToMono(Void.class)
        .onErrorMap(WebClientRequestException.class,
                ex -> mapTransport(ex));
~~~

Trong ví dụ, `ProviderHttpFailure` là exception nội bộ cần định nghĩa và `mapTransport(...)` là hàm ánh xạ do ứng dụng cung cấp. Đoạn code nhấn mạnh **điểm xử lý error signal** và việc không ghi bytes lỗi vào exception. Khi dùng cấu hình này, `maxInMemorySize` đặt giới hạn bộ đệm của các decoder liên quan; lỗi vượt giới hạn có thể phát sinh trước khi callback ánh xạ HTTP-status được hoàn tất. Cần test trường hợp body lỗi lớn để phân loại được `DataBufferLimitException` hoặc lỗi decode tương ứng.

Một số lưu ý riêng:

- `Mono` chỉ thực thi khi được subscribe; lỗi có thể xuất hiện trong giai đoạn subscribe, kết nối, nhận headers hoặc decode body.
- `onStatus(...)` phù hợp khi cần định nghĩa xử lý status; `exchangeToMono(...)` hữu ích khi muốn kiểm soát từng nhánh response và tiêu thụ body tương ứng.
- Khi `retrieve()` dùng mặc định, `WebClientResponseException` có status, headers và response body đã được buffer theo cơ chế client; không copy nguyên đối tượng đó vào log.
- Các error signal có thể là timeout/cancel, lỗi decoder, lỗi HTTP hoặc lỗi nghiệp vụ; phân loại chúng trước khi retry.
- Hãy giữ original exception làm cause của exception đã chuẩn hóa, đồng thời kiểm soát việc log stack trace và message từ đối tác.

## 9. Thiết kế pipeline ánh xạ lỗi nhất quán

Một adapter có thể dùng quy trình sau:

~~~mermaid
flowchart TD
    A["Có kết quả HTTP hoặc exception"] --> B["Xác định loại nguồn lỗi"]
    B --> C{"Có HTTP status?"}
    C -- "Không" --> D["Phân loại DNS, connect, TLS, timeout, I/O"]
    C -- "Có" --> E["Ghi status; chọn header theo allowlist"]
    E --> F{"Body cần cho lỗi nghiệp vụ?"}
    F -- "Có" --> G["Đọc/parse có giới hạn, schema đã biết"]
    F -- "Không" --> H["Không giữ body"]
    G --> I["Chọn mã lỗi hợp lệ, loại dữ liệu nhạy cảm"]
    H --> I
    D --> I
    I --> J["Tạo kind + diagnostic bất biến + cause"]
    J --> K["Log/metric từ trường an toàn"]
    K --> L["Trả lỗi chuẩn hóa cho caller"]
~~~

### 9.1. Thứ tự phân loại tránh mất dữ liệu

1. **Giữ tầng nguồn:** có response HTTP hay lỗi không có response?
2. **Chọn thông tin chắc chắn:** status, request ID hợp lệ, thời gian, attempt, lỗi gốc.
3. **Đọc body theo ngân sách:** chỉ nếu hợp đồng cần; giải mã đúng media type/charset.
4. **Ánh xạ semantics:** `HTTP_STATUS`, `CONTRACT`, `BUSINESS_REJECTED` hoặc `PENDING` theo API.
5. **Giữ cause:** không ném `new RuntimeException("failed")` làm mất ngoại lệ gốc.
6. **Đảm bảo thông tin không lan ra ngoài:** chia mô hình diagnostic nội bộ và thông báo đối ngoại.

Nếu lớp service chỉ cần biết “đối tác tạm không sẵn sàng”, tầng trên có thể sử dụng `failureKind` để quyết định. Khi cần điều tra, đội vận hành tra cứu theo `traceId`/`providerRequestId` và xem diagnostic nội bộ; không cần response body đầy đủ xuất hiện trong exception.

### 9.2. Thời điểm tính duration

Dùng đồng hồ đơn điệu như `System.nanoTime()` để đo thời lượng; không lấy hiệu hai giá trị wall-clock vì đồng hồ hệ thống có thể được đồng bộ hoặc thay đổi. Có thể ghi thêm timestamp UTC cho phép đối chiếu log, nhưng đo elapsed nên dùng monotonic clock.

Nếu request gồm ba lần thử, phân biệt **thời gian từng attempt** và **tổng thời gian cả thao tác**. Không cộng nhầm latency của retry vào một “server latency” đơn lẻ.

## 10. Xử lý cause chain đúng cách

Java thường bọc nguyên nhân nhiều tầng:

~~~text
RemoteCallException(kind=TRANSPORT)
  caused by ResourceAccessException
    caused by ConnectException
      caused by SocketException
~~~

Không nên đọc trực tiếp chuỗi message để xác định loại lỗi, bởi message có thể thay đổi theo hệ điều hành, locale hoặc phiên bản thư viện.

Một hàm duyệt cause chain **có giới hạn** có thể hữu ích:

~~~java
import java.net.ConnectException;
import java.net.UnknownHostException;
import java.net.http.HttpTimeoutException;
import javax.net.ssl.SSLHandshakeException;

static String classifyCause(Throwable error) {
    Throwable current = error;
    for (int depth = 0; depth < 12 && current != null; depth++) {
        if (current instanceof HttpTimeoutException) return "TIMEOUT";
        if (current instanceof SSLHandshakeException) return "TLS";
        if (current instanceof UnknownHostException) return "DNS";
        if (current instanceof ConnectException) return "CONNECT";
        Throwable next = current.getCause();
        if (next == current) break;
        current = next;
    }
    return "TRANSPORT";
}
~~~

Đây là ví dụ cơ bản: phân loại đầu tiên tìm thấy từ ngoài vào trong, phù hợp với nhiều wrapper nhưng **không phải quy luật tuyệt đối**. Trong code production, cần kiểm tra các loại timeout của thư viện cụ thể, tránh vòng lặp cause và test những chain thường gặp. Giới hạn độ sâu giúp tránh dữ liệu lỗi bất thường hoặc vô tình tốn tài nguyên khi duyệt.

Đừng lấy toàn bộ `Throwable.toString()` làm structured log field. Chuỗi này có thể bao gồm message nhạy cảm. Khi cần debug sâu, chỉ cho phép ghi cause/stack trace trong hệ thống hạn chế truy cập, với chính sách redaction và thời gian giữ log phù hợp.

## 11. Liên hệ với retry và tính bất định của thao tác

Thông tin chẩn đoán là đầu vào để quyết định retry, nhưng **một mã lỗi không tự quyết định retry an toàn**.

| Lỗi | Có thể retry? | Điều kiện quan trọng |
| --- | --- | --- |
| DNS transient | Có thể, giới hạn | Cần phân biệt hostname sai cấu hình với lỗi DNS tạm thời |
| Connect timeout | Có thể, giới hạn | Xem loại thao tác và deadline |
| TLS certificate không tin cậy | Thường không nên retry nguyên trạng | Sửa certificate/trust store/hostname |
| HTTP `429` | Có thể sau khi chờ | Tôn trọng `Retry-After`, giới hạn ngân sách và tính lặp lại |
| HTTP `503` | Có thể trong một số API | Backoff, jitter, deadline, nguy cơ side effect |
| HTTP `400/422` | Thường không retry nguyên trạng | Sửa request hoặc dữ liệu nghiệp vụ |
| Timeout sau khi gửi `POST` | **Không retry mù** | Đối soát hoặc idempotency key được server hỗ trợ |
| HTTP `200` với `DECLINED` | Không phải lỗi mạng | Xử lý kết quả nghiệp vụ |

**Điểm nguy hiểm:** một client gửi `POST /payments` rồi timeout. Không có HTTP response không có nghĩa server chưa ghi giao dịch. Khi ánh xạ lỗi, cần truyền đủ tín hiệu cho tầng điều phối biết trạng thái từ xa có thể là **UNKNOWN**, thay vì chỉ trả `FAILED` và tự động tạo một request mới.

Có thể thêm trường `remoteOutcomeCertainty` như `UNKNOWN` hoặc `CONFIRMED_REJECTED` nếu domain cần phân biệt. Không suy diễn “no response = no side effect”. Một idempotency key chỉ có tác dụng khi server thực sự hỗ trợ và xác định phạm vi sử dụng.

## 12. Quan sát: log, metrics, tracing không dùng cùng một lượng dữ liệu

### 12.1. Structured log an toàn

Ví dụ sự kiện đã loại dữ liệu nhạy cảm:

~~~json
{
  "event": "remote_http_call_failed",
  "dependency": "payment-provider",
  "operation": "authorizePayment",
  "method": "POST",
  "routeTemplate": "/payments",
  "failureKind": "HTTP_STATUS",
  "httpStatus": 429,
  "providerRequestId": "req_8fa2",
  "attempt": 2,
  "elapsedMillis": 317,
  "bodyTruncated": false,
  "retryableCandidate": true
}
~~~

Trường `retryableCandidate` là thông tin điều hành, **chưa phải quyết định retry cuối**; quyết định phải tính method, idempotency, số attempt, deadline và chính sách đối tác.

Không ghi `requestBody`, `responseBody`, `Authorization` hay full URI. Nếu có log lỗi mức debug, kiểm tra chính sách phân quyền và cấu trúc logger để không vô tình in `cause` nguyên văn vào log chung.

### 12.2. Metrics nên ít nhãn

Nhãn metric phù hợp: `dependency`, `operation`, `method`, `failureKind`, nhóm status `2xx/4xx/5xx`. Tránh dùng `providerRequestId`, customer ID, raw URL, exception message hoặc mã lỗi tùy ý làm nhãn metric vì chúng có cardinality cao.

Một bộ metric hữu ích có thể gồm:

- Tỷ lệ lỗi transport theo `failureKind`.
- Tỷ lệ HTTP `429` và `5xx` theo dependency/operation.
- Độ trễ request, attempt, số lần retry.
- Số lần cắt body do vượt ngân sách chẩn đoán.
- Số lỗi contract/schema và tỷ lệ nghiệp vụ bị từ chối.

### 12.3. Distributed tracing

Trace/span giúp nối lời gọi giữa các service. Span có thể giữ status và failure kind dạng thuộc tính an toàn, liên kết với trace ID. Không đưa body hay header bí mật làm span attribute. Nếu đối tác cung cấp request ID, có thể giữ như thuộc tính có kiểm soát, nhưng không dùng request ID có giá trị thay đổi liên tục làm nhãn metric.

## 13. Bảo mật khi ánh xạ ngoại lệ

Dữ liệu phía server là **đầu vào không tin cậy**, kể cả khi đến qua HTTPS và từ nhà cung cấp quen thuộc. Một exception hoặc phản hồi lỗi có thể chứa dữ liệu cá nhân được server phản chiếu từ request.

Những trường hợp cần chú ý:

- **Header injection/log forging:** request ID có CR/LF, ký tự điều khiển hoặc chuỗi quá dài. Lọc theo ký tự và giới hạn độ dài trước khi ghi.
- **Body chứa secret:** một error page có thể phản chiếu query string hay token. Không giữ raw body.
- **Dữ liệu Unicode dài:** cắt theo byte ở tầng đọc và theo ký tự ở tầng hiển thị, tránh tràn bộ nhớ hoặc chuỗi lỗi quá dài.
- **Message của exception thư viện:** có thể chứa host, path, URL hoặc nội dung upstream; không tự ghép message vào thông báo trả cho người dùng.
- **Cause/stack trace:** hữu ích nội bộ nhưng có thể được logger tự động in ra. Chỉ bật ở môi trường/bộ ghi log được kiểm soát.
- **Lưu trữ ngoài ứng dụng:** error reporting, alerting, APM có thể chuyển metadata sang hệ thống khác; chính sách allowlist áp dụng trước khi xuất dữ liệu.
- **Dữ liệu file upload:** không đưa byte file, tên file chứa PII hay đường dẫn file nội bộ vào exception.
- **Chuẩn hóa thông điệp ra ngoài:** API của ứng dụng nên trả một mã lỗi an toàn và correlation ID thay vì stack trace hoặc raw upstream response.

Giới hạn lưu trữ không chỉ là số byte trong exception: cần xét retention, quyền truy cập, khả năng tìm kiếm theo correlation ID và quy trình loại bỏ dữ liệu nhạy cảm nếu bị ghi nhầm.

## 14. Kiểm thử thiết kế ánh xạ lỗi

Một bộ test hiệu quả kiểm tra **những gì còn giữ** và **những gì đã bị loại bỏ**.

| Tình huống giả lập | Kết quả cần xác minh |
| --- | --- |
| DNS thất bại trước khi gửi request | `failureKind=DNS/TRANSPORT`, `httpStatus=null`, có cause đúng loại |
| TLS certificate không tin cậy | `failureKind=TLS`, không gắn HTTP `500` giả |
| Kết nối bị reset khi đọc response | Ánh xạ lỗi I/O, có status nếu header đã nhận, cause được giữ |
| HTTP `429` + `Retry-After` hợp lệ | Giữ `429` và thời gian chờ đã parse/giới hạn; không tự retry sai |
| HTTP `422` + JSON `code=LIMIT_EXCEEDED` | Chỉ giữ code hợp lệ; bỏ `detail` chứa PII |
| HTTP `500` với body 5 MB | Không buffer toàn bộ vào diagnostic; cờ truncation bật theo ngân sách |
| HTTP `500` body HTML | Không parse HTML thành business code |
| HTTP `200` body JSON không hợp đồng | `CONTRACT`, không gán lỗi transport |
| HTTP `202` đang chờ xử lý | Trả pending/operation ID theo hợp đồng, không coi đã hoàn tất |
| Header `X-Request-ID` rất dài hoặc chứa CR/LF | Bỏ/chuẩn hóa ID; không log injection |
| URL chứa email hoặc token trong query | Log chỉ có route template; không có query và secret |
| Cause message chứa dữ liệu nhạy cảm | Structured log không in raw cause/message |
| HTTP `503` bị lỗi khi đọc body | Status `503` vẫn được giữ; `failureKind=RESPONSE_BODY_IO` |
| Timeout sau POST có thể đã commit | Kết quả từ xa là unknown; chính sách retry cần idempotency/đối soát |
| Body chứa UTF-8 bị cắt giữa ký tự | Không dùng mẫu cắt để kết luận JSON hợp lệ/không hợp lệ |
| Nhiều lớp exception wrapper | Giữ nguyên cause chain, không mất status/provider code |

Có thể dùng WireMock hoặc MockWebServer để tạo status, header, body lớn, response chậm và ngắt socket. Với TLS/DNS thật, dùng môi trường integration test kiểm soát được certificate và resolver. Kiểm thử log bằng logger giả và assert trực tiếp rằng output **không chứa** token, email, raw body, URL đầy đủ hoặc chuỗi message nhạy cảm.

Khi thử body lớn, phải kiểm tra **bộ nhớ/buffer ở tầng đọc** chứ không chỉ assert chiều dài chuỗi được log. Cắt thông tin sau khi cả body đã vào RAM không đạt mục tiêu giới hạn tài nguyên.

## 15. Bài tập tình huống tổng hợp

Ứng dụng bán vé gọi đối tác qua `POST /reservations` với correlation ID riêng. Đối tác có thể trả:

1. `409 Conflict` cùng mã `RESERVATION_EXISTS` và request ID hợp lệ.
2. `429 Too Many Requests` cùng `Retry-After: 3`.
3. `502 Bad Gateway` trả trang HTML lớn chứa một phần URL có email người dùng.
4. HTTP `200` với JSON `{"state":"DECLINED","detail":"..."}`.
5. Timeout ngay sau khi gửi body; phía đối tác có thể đã tạo vé.

Hãy thiết kế `RemoteCallException` và `CallDiagnostic` sao cho:

- Tầng điều phối phân biệt lỗi HTTP, từ chối nghiệp vụ và timeout.
- Người vận hành biết dependency/operation, status, request ID, attempt và độ trễ mà không xem toàn bộ payload.
- Không lưu HTML hoặc email trong exception/log.
- Với `429`, có thể xác định khi nào thử lại theo chính sách, nhưng không tự giả định POST an toàn.
- Với timeout, trạng thái remote được đánh dấu chưa xác định và có bước tra cứu/idempotency.
- Test chứng minh dữ liệu nhạy cảm không vượt qua ranh giới adapter.

**Tiêu chí đạt:** lỗi được phân loại có cấu trúc, giữ được nguyên nhân gốc để điều tra khi được phép, giữ thông tin chẩn đoán trong ngân sách xác định và không làm lộ dữ liệu riêng tư.

## 16. Những điểm cần nhớ

1. **Ánh xạ ngoại lệ phải giữ sự thật ở từng tầng:** không có response khác với HTTP `4xx/5xx`; HTTP status khác kết quả nghiệp vụ.
2. **Thông tin chẩn đoán cần có ngân sách:** giới hạn byte đọc, độ dài giá trị, tập header và số trường được giữ, trước cả bước ghi log.
3. **Ưu tiên dữ liệu có cấu trúc:** dependency, operation, route template, HTTP status, failure kind, provider code đã kiểm tra, request ID, attempt và duration.
4. **Giữ cause nhưng kiểm soát cách hiển thị:** bảo toàn chuỗi nguyên nhân qua exception, không tự động xuất raw message/stack trace ra log hoặc API response công khai.
5. **Thiết kế retry dựa trên tình trạng thực tế:** timeout sau một request thay đổi dữ liệu có thể khiến kết quả phía server chưa xác định; cần idempotency hoặc đối soát.
6. **Thử cả tình huống xấu:** body hàng MB, HTML lỗi, JSON không đúng schema, header độc hại, mất kết nối giữa chừng, exception bị bọc nhiều tầng.

Một HTTP client đáng tin cậy cần đủ thông tin để giải thích lỗi và vận hành hệ thống, đồng thời giới hạn rõ dữ liệu thu thập. Đây là nền tảng để xây dựng adapter tích hợp dịch vụ có khả năng quan sát, bảo mật và xử lý các tình huống mạng bất thường.

