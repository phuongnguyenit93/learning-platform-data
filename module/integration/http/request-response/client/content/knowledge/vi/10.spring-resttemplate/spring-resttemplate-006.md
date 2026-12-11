# ResponseErrorHandler và ánh xạ lỗi

Khi gọi dịch vụ qua **Spring RestTemplate**, một phản hồi HTTP có mã lỗi không tự động trở thành một đối tượng kết quả nghiệp vụ. Theo mặc định, RestTemplate kiểm tra mã trạng thái rồi ném exception cho nhiều phản hồi 4xx/5xx. Nhưng **lỗi HTTP, lỗi mạng, lỗi giải mã và lỗi nghiệp vụ là bốn tình huống khác nhau**: mỗi tình huống cần cách phân loại, quan sát và quyết định retry riêng.

Ví dụ, dịch vụ khách hàng trả `404` khi không tồn tại người dùng; dịch vụ thanh toán trả `409` khi idempotency key đã được xử lý; cổng API trả `504` trong khi tác vụ ở upstream có thể đã commit. Nếu catch mọi `RestClientException` rồi trả `Optional.empty()`, ứng dụng sẽ lẫn “không tìm thấy” với “dịch vụ bị lỗi”; nếu retry mọi exception, một tác vụ ghi dữ liệu có thể chạy hai lần.

Bài thuộc chương **Spring RestTemplate** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, với mục tiêu xây dựng HTTP client tích hợp tin cậy: cấu hình request/response, xác thực, timeout, retry, kết nối, quan sát và kiểm thử mạng bất thường. Trọng tâm là **`ResponseErrorHandler`**, cơ chế mặc định của RestTemplate và cách ánh xạ lỗi kỹ thuật thành các trạng thái nghiệp vụ mà ứng dụng có thể xử lý an toàn. Các ví dụ dùng Java 17+ và API Spring Framework 6.x; khi thay major version cần kiểm tra Javadoc tương ứng.

> **Quy tắc nền tảng:** `ResponseErrorHandler` xử lý **HTTP response đã nhận được**. Nó không thể kết luận kết quả nghiệp vụ của một request khi client bị timeout hoặc mất kết nối trước khi có response; tình huống đó có thể là **UNKNOWN**, không mặc định là FAILED.

## 1. Bốn lớp lỗi cần phân biệt

Ở một HTTP client tích hợp dịch vụ, nên phân loại theo ranh giới quan sát được:

| Lớp tình huống | Ví dụ | RestTemplate thường thể hiện ra sao | Điều có thể suy luận |
| --- | --- | --- | --- |
| **Transport** | DNS không phân giải, connection refused, reset, read timeout | `ResourceAccessException` bọc nguyên nhân I/O (tùy `ClientHttpRequestFactory`) | Client gặp lỗi giao tiếp; nếu request đã đi, kết quả nghiệp vụ có thể chưa xác định |
| **HTTP error response** | `400`, `404`, `409`, `429`, `500`, `503`, `504` | Theo handler mặc định thường là `RestClientResponseException` và các lớp con | Có status/headers/body từ một HTTP response; semantics cần dựa vào API contract |
| **Serialization/decoding** | JSON sai cú pháp, media type không được hỗ trợ, body sai kiểu | Có thể là `RestClientException` liên quan message conversion/extraction | Response có thể đã đến, nhưng không giải mã được thành kiểu ứng dụng mong muốn |
| **Business outcome** | Body `{"status":"PENDING"}` dù HTTP `200`; hoặc `202 Accepted` | Không nhất thiết ném exception | Server có thể chỉ xác nhận đã nhận lệnh, chưa hoàn tất tác vụ |

Sơ đồ vị trí xử lý trong RestTemplate:

```mermaid
flowchart TD
    A[Ứng dụng gọi RestTemplate] --> B[Tạo request và ghi body]
    B --> C[ClientHttpRequestFactory / HTTP transport]
    C -->|Lỗi I/O, không có HTTP response đầy đủ| T[ResourceAccessException hoặc lỗi transport tương ứng]
    C -->|Nhận ClientHttpResponse| D{ResponseErrorHandler.hasError}
    D -->|true| E[handleError: ánh xạ HTTP error]
    E --> F[Exception do handler ném hoặc hành vi tùy handler]
    D -->|false| G[Response extractor / HttpMessageConverter]
    G --> H[ResponseEntity hoặc DTO]
    H --> I[Kiểm tra trạng thái nghiệp vụ trong body]
    I --> J[SUCCEEDED / PENDING / REJECTED / UNKNOWN]
    F --> K[Application error policy / reconciliation]
    T --> K
```

Điểm quan trọng của luồng này:

- `hasError(...)` quyết định phản hồi có được đưa vào `handleError(...)` hay không.
- Nếu `hasError(...)` trả `false`, response được đưa tới bước trích xuất/deserialize thông thường; điều đó **không bảo đảm** body tương thích với DTO thành công.
- Nếu `handleError(...)` ném exception, phương thức `getForObject(...)` hoặc `exchange(...)` không trả kết quả HTTP bình thường về caller.
- Nếu lỗi xảy ra **trước khi nhận HTTP response**, không có `ClientHttpResponse` cho error handler phân tích.
- Với HTTP `200` và body mang mã lỗi nghiệp vụ, application phải tự kiểm tra nội dung; handler mặc định không biết hợp đồng riêng của service.

### Response rỗng không phải không nhận được response

`HTTP 204 No Content` là một response HTTP hoàn chỉnh báo kết quả thành công theo semantics của endpoint dù không có body. `RestTemplate.exchange(..., Void.class)` hoặc `ResponseEntity<Void>` có thể được dùng nếu chỉ cần status/headers.

Ngược lại, read timeout trước khi nhận status hoặc EOF giữa response không thể bị biến thành `204` giả. Client chưa có bằng chứng server đã hoàn tất hành động. Đặc biệt với POST thanh toán, lỗi giao tiếp sau khi gửi request thường cần **idempotency key** hoặc tra cứu operation để đối soát.

## 2. RestTemplate mặc định làm gì với status 4xx/5xx?

RestTemplate mặc định dùng `DefaultResponseErrorHandler`. Handler kiểm tra `ClientHttpResponse` và thường xem nhóm status **4xx/5xx** là lỗi. Khi xử lý error response, handler có thể đọc body, charset và headers để tạo exception giàu thông tin.

Phân cấp exception hữu ích khi ứng dụng muốn tách HTTP response lỗi khỏi lỗi I/O:

```text
RestClientException
├─ RestClientResponseException       (có HTTP status, headers và body)
│  ├─ HttpClientErrorException       (nhóm 4xx)
│  │  ├─ BadRequest                  (400)
│  │  ├─ Unauthorized                (401)
│  │  ├─ Forbidden                   (403)
│  │  ├─ NotFound                    (404)
│  │  ├─ Conflict                    (409)
│  │  └─ TooManyRequests             (429)
│  ├─ HttpServerErrorException       (nhóm 5xx)
│  └─ UnknownHttpStatusCodeException (mã không chuẩn trong tình huống tương ứng)
└─ ResourceAccessException          (lỗi I/O của request/response)
```

Sơ đồ là sự **rút gọn cho mục đích sử dụng**: các lớp con và cách xử lý mã không chuẩn có thể khác nhau theo phiên bản Spring. Đừng dựa vào sơ đồ để khẳng định mọi mã không chuẩn sẽ luôn ném `UnknownHttpStatusCodeException`. Trong Spring 6.x, `HttpStatusCode` có thể biểu diễn các mã nằm ngoài enum `HttpStatus`; nên kiểm tra `getStatusCode().value()` theo số nguyên và contract cụ thể.

Bảng ánh xạ ví dụ:

| HTTP status | Exception thường gặp với handler mặc định | Diễn giải đúng ở tầng tích hợp |
| --- | --- | --- |
| `200` / `201` | Không ném lỗi dựa trên status | Đọc body/headers và xác minh trạng thái nghiệp vụ |
| `202 Accepted` | Không ném lỗi dựa trên status | Yêu cầu đã được chấp nhận, tác vụ có thể còn PENDING |
| `204 No Content` | Không ném lỗi dựa trên status | Thành công không có body; không cố parse JSON rỗng |
| `400 Bad Request` | `HttpClientErrorException.BadRequest` | Xác minh request và lỗi contract; thường không retry nguyên payload |
| `401 Unauthorized` | `HttpClientErrorException.Unauthorized` | Kiểm tra token/credential và quy tắc refresh |
| `403 Forbidden` | `HttpClientErrorException.Forbidden` | Thiếu quyền; không giải quyết bằng retry mù |
| `404 Not Found` | `HttpClientErrorException.NotFound` | Có thể là tài nguyên vắng mặt, route sai hoặc dependency lỗi; xét endpoint |
| `409 Conflict` | `HttpClientErrorException.Conflict` | Version conflict, trạng thái cạnh tranh hoặc idempotency conflict |
| `429 Too Many Requests` | `HttpClientErrorException.TooManyRequests` | Giảm tải, xét `Retry-After` và ngân sách retry |
| `500 Internal Server Error` | `HttpServerErrorException.InternalServerError` | Server lỗi, nhưng với lệnh ghi chưa chứng minh đã rollback |
| `502` / `503` / `504` | `HttpServerErrorException` hoặc lớp con | Có HTTP error response từ server/gateway; kết quả upstream có thể chưa rõ |

Không mặc định mọi `4xx` là lỗi “vĩnh viễn” hay mọi `5xx` là lỗi “tạm thời”. Ví dụ một `404` từ API kiểm tra trạng thái operation có thể là **chưa đồng bộ** thay vì “chưa từng nhận request”; `409` có thể chứa kết quả của lần gửi trước theo hợp đồng idempotency.

### API `exchange()` không tự bỏ qua error handler

`RestTemplate.exchange(...)` hỗ trợ gửi method, headers, body và nhận `ResponseEntity<T>`. Nhưng nó **vẫn đi qua error handler** trước bước chuyển response thành `ResponseEntity<T>`. Vì vậy đoạn sau không cho phép bạn tự đọc `404` trong điều kiện mặc định:

```java
ResponseEntity<UserDto> result = restTemplate.exchange(
        "https://api.example/users/{id}",
        HttpMethod.GET,
        HttpEntity.EMPTY,
        UserDto.class,
        42);

// Nếu upstream trả 404, handler mặc định ném exception trước
// khi result được gán.
```

Muốn phân nhánh theo `404`, hãy bắt exception phù hợp hoặc chủ động thay đổi error policy. Đừng giả định đổi từ `getForObject(...)` sang `exchange(...)` là đã vô hiệu hóa xử lý lỗi mặc định.

## 3. Hợp đồng `ResponseErrorHandler`

Interface `org.springframework.web.client.ResponseErrorHandler` bao gồm hai nhiệm vụ:

1. `boolean hasError(ClientHttpResponse response) throws IOException`: xác định response có lỗi theo policy hay không.
2. `handleError(...)`: xử lý response được đánh dấu là lỗi; thường ném exception có ý nghĩa cho application.

Ở các API Spring hiện đại, có overload nhận ngữ cảnh request `handleError(URI url, HttpMethod method, ClientHttpResponse response)`. Các phiên bản 6.x duy trì phương thức xử lý response cũ, với hành vi mặc định/overload tùy phiên bản. Đối với code cần tương thích cụ thể, nên dựa trên phiên bản Spring đã chốt và kiểm tra phương thức được thực sự gọi.

```java
import java.io.IOException;
import java.net.URI;
import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;

public final class LoggingErrorHandler implements ResponseErrorHandler {
    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return response.getStatusCode().isError();
    }

    @Override
    public void handleError(ClientHttpResponse response) throws IOException {
        throw new IOException("Remote HTTP error " +
                response.getStatusCode().value());
    }

    @Override
    public void handleError(
            URI url,
            HttpMethod method,
            ClientHttpResponse response) throws IOException {
        handleError(response);
    }
}
```

Ví dụ trên chỉ minh họa **hợp đồng callback**, chưa phải một handler production: nó không lưu status/headers/error body và ném `IOException` với rất ít ngữ cảnh. Trong sản phẩm, exception phù hợp thường cần giữ status, remote error code, request ID, retryability theo contract và thông tin có thể ghi log an toàn.

**Quy tắc thực thi quan trọng:**

- `hasError(...)` nên dựa trên status/policy đơn giản. Đừng tùy tiện **đọc hết response body trong `hasError(...)`** vì response stream thường chỉ đọc một lần; handler hoặc message converter có thể không đọc lại được.
- `handleError(...)` có thể đọc error body, nhưng phải giới hạn kích thước và quyết định ai sở hữu stream. Tránh đọc lại body lần hai ở caller.
- Nếu `hasError(...)` trả `false` cho `404`, `RestTemplate` sẽ tiếp tục dùng response extractor; một error JSON không tự trở thành `UserDto` hợp lệ.
- Error handler không nhận lỗi DNS/connect khi chưa có HTTP response. Ngoài error handler, ứng dụng vẫn phải bắt `ResourceAccessException` hoặc exception I/O tương ứng.
- Error handler nên **stateless/thread-safe** vì `RestTemplate` và interceptor có thể được chia sẻ giữa nhiều thread. Hoàn thiện cấu hình trước khi đưa client vào sử dụng đồng thời.

## 4. Ưu tiên mặc định rồi ánh xạ exception tại ranh giới adapter

Trong nhiều API, chiến lược đơn giản và bền vững là giữ `DefaultResponseErrorHandler`, sau đó bắt `RestClientResponseException` ở một adapter chuyên giao tiếp upstream. Đây là cách tránh tự triển khai lại toàn bộ cơ chế đọc status, body, charset và xử lý mã lỗi của framework.

Ví dụ adapter đọc khách hàng theo REST contract (Java 17+):

```java
import java.util.Optional;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;

record UserDto(long id, String displayName) {}

final class CustomerGateway {
    private final RestTemplate restTemplate;

    CustomerGateway(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    Optional<UserDto> findById(long id) {
        try {
            ResponseEntity<UserDto> response = restTemplate.exchange(
                    "https://api.example/users/{id}",
                    HttpMethod.GET,
                    HttpEntity.EMPTY,
                    UserDto.class,
                    id);

            return Optional.ofNullable(response.getBody());
        } catch (HttpClientErrorException.NotFound notFound) {
            // Chỉ áp dụng nếu contract GET /users/{id}: 404 = không tồn tại.
            return Optional.empty();
        } catch (RestClientResponseException httpError) {
            // Có response lỗi HTTP: giữ status và dữ liệu chẩn đoán an toàn.
            throw new UpstreamHttpException(
                    "Customer API failed with HTTP " +
                    httpError.getStatusCode().value(),
                    httpError.getStatusCode().value(),
                    httpError);
        } catch (ResourceAccessException transportError) {
            throw new UpstreamUnavailableException(
                    "Customer API transport failure", transportError);
        }
    }
}

final class UpstreamHttpException extends RuntimeException {
    private final int status;
    UpstreamHttpException(String message, int status, Throwable cause) {
        super(message, cause);
        this.status = status;
    }
    int status() { return status; }
}

final class UpstreamUnavailableException extends RuntimeException {
    UpstreamUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Ở đây adapter trả `Optional.empty()` **chỉ khi** `GET /users/{id}` có contract rõ “404 = không tồn tại”. Một `404` của `/payments/{id}` hay endpoint tra cứu operation có thể mang ý nghĩa khác. Cũng cần phân biệt `200` với body thật sự null và `204`: ví dụ đơn giản dùng `Optional.ofNullable(...)` chỉ phù hợp nếu API cho phép biểu diễn không có người dùng qua response không có body. Nếu contract đòi `200` phải có JSON object, hãy coi body null là **protocol/contract error**, không trả `Optional.empty()`.

**Không catch mọi `RestClientException` rồi trả empty.** Làm vậy che lỗi request sai, thiếu quyền, rate-limit, upstream error và JSON parse; caller mất khả năng quyết định retry, hiển thị lỗi hay đưa operation vào trạng thái chưa xác định.

### Ranh giới giữa exception kỹ thuật và exception nghiệp vụ

Lớp HTTP adapter nên ánh xạ lỗi upstream thành **kiểu exception hoặc kết quả có cấu trúc** mà service layer hiểu, thay vì phơi mọi subclass Spring lên toàn bộ ứng dụng. Tuy nhiên, đừng làm mất thông tin:

- HTTP status và mã lỗi chuẩn hóa của upstream.
- Request/correlation ID, endpoint template và attempt number.
- Khả năng retry theo contract; không suy từ `5xx` duy nhất.
- Trạng thái kết quả nghiệp vụ: đã từ chối, đang xử lý hay UNKNOWN.
- Nguyên nhân kỹ thuật được giữ làm `cause` để debug, không lộ nội dung nhạy cảm ra UI.

Điều này giúp mã nghiệp vụ không phụ thuộc mạnh vào `RestTemplate` và tạo đường chuyển sang `RestClient`/`WebClient` khi cần.


## 5. Đọc error body để lấy mã lỗi có cấu trúc

Một API đáng tin cậy thường trả lỗi với ít nhất **HTTP status**, **mã lỗi ứng dụng**, **thông điệp an toàn để hiển thị** và **correlation ID**. Nếu chỉ dùng `exception.getMessage()`, client dễ đưa cả URL, payload hoặc chi tiết vận hành vào log/UI. Nên tách phần kỹ thuật khỏi mã lỗi nghiệp vụ.

Ví dụ response theo hướng **Problem Details (RFC 9457)**, media type `application/problem+json`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-ID: req-a8b7

{
  "type": "https://errors.example/idempotency-conflict",
  "title": "Operation conflicts with existing request",
  "status": 409,
  "detail": "Operation key is already associated with another payload",
  "instance": "/problems/req-a8b7",
  "code": "IDEMPOTENCY_PAYLOAD_MISMATCH"
}
```

Theo RFC 9457, các member chuẩn gồm `type`, `title`, `status`, `detail` và `instance`; `code` là **extension do API tự định nghĩa**. HTTP status trên đường truyền vẫn là tín hiệu chính; field JSON `status` chỉ là thông tin trong body và cần kiểm tra tính nhất quán. Không tin tuyệt đối giá trị từ error body nếu server/gateway không đáng tin cậy hoặc bị lỗi.

### Parse theo cấu trúc, giữ fallback khi body hỏng

Ví dụ Java với Jackson, có thể đặt trong adapter bắt `RestClientResponseException`:

```java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.web.client.RestClientResponseException;

@JsonIgnoreProperties(ignoreUnknown = true)
record ApiProblem(
        String type,
        String title,
        Integer status,
        String detail,
        String instance,
        String code) {}

final class ErrorBodyDecoder {
    private final ObjectMapper mapper;

    ErrorBodyDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    ApiProblem tryParse(RestClientResponseException error) {
        byte[] raw = error.getResponseBodyAsByteArray();

        // Giới hạn cho bước parse ứng dụng; cần giới hạn cả tầng đọc response
        // nếu muốn bảo vệ chắc chắn trước error body quá lớn.
        if (raw == null || raw.length == 0 || raw.length > 16_384) {
            return null;
        }

        try {
            return mapper.readValue(raw, ApiProblem.class);
        } catch (JsonProcessingException malformed) {
            return null;
        }
    }
}
```

Vì error response của upstream có thể là HTML, plain text, JSON khác schema hoặc 0 byte, **không giả định mọi `RestClientResponseException` đều chứa Problem Details hợp lệ**. Nếu parse thất bại, giữ `HTTP status`, endpoint template và mã lỗi kỹ thuật để chẩn đoán; không đổi lỗi upstream thành “parse failed” duy nhất rồi làm mất HTTP status ban đầu.

**Giới hạn bộ nhớ:** `getResponseBodyAsByteArray()` trả body mà default handler đã thu thập. Kiểm tra `raw.length` **sau đó** chỉ giới hạn phần xử lý tiếp theo, **không giới hạn bộ nhớ đã dùng để đọc body**. Nếu đối tác có thể trả error body rất lớn hoặc không tin cậy, cần chính sách đọc giới hạn ngay trong custom handler, giới hạn response ở transport/gateway hoặc cách xử lý streaming có giới hạn.

### Không ánh xạ chỉ dựa trên `title` hay thông báo tự do

Để phân biệt lỗi nghiệp vụ, nên dùng status + mã lỗi ổn định trong schema, chẳng hạn:

| HTTP status | Remote error code | Ứng dụng nên làm gì theo contract minh họa |
| --- | --- | --- |
| `404` | `USER_NOT_FOUND` | Trả trạng thái không tồn tại với lookup người dùng |
| `404` | `OPERATION_NOT_VISIBLE_YET` | Giữ trạng thái đang đối soát; không kết luận lệnh chưa từng chạy |
| `409` | `VERSION_CONFLICT` | Yêu cầu tải bản mới và giải quyết xung đột |
| `409` | `IDEMPOTENCY_PAYLOAD_MISMATCH` | Không retry cùng key với payload khác; báo lỗi tích hợp |
| `429` | `RATE_LIMITED` | Xem `Retry-After` và retry có giới hạn nếu an toàn |
| `503` | `MAINTENANCE` | Trì hoãn/retry có điều kiện, không gửi bão request |
| `500` | Không có body hợp lệ | Ghi lỗi upstream và giữ trạng thái nghiệp vụ UNKNOWN nếu request tạo tác dụng phụ |

Bảng chỉ là **hợp đồng minh họa**; các mã như `USER_NOT_FOUND` không phải mã chuẩn của HTTP. Đối tác phải cung cấp schema/ý nghĩa cụ thể; client nên có fallback cho mã mới chưa từng gặp để tránh crash hoặc diễn giải thành thành công.

## 6. Viết custom `ResponseErrorHandler` khi nào?

Giữ handler mặc định là lựa chọn tốt nếu application chỉ cần ánh xạ exception ở ranh giới adapter. **Custom handler** hữu ích khi nhiều adapter phải áp cùng một quy tắc HTTP error nhất quán, hoặc muốn giới hạn error body từ upstream trước khi tạo exception.

Tuy nhiên, custom handler cũng có rủi ro:

- Đọc stream hai lần làm mất dữ liệu hoặc gây lỗi parse.
- Gộp mọi status thành một exception làm mất khả năng retry đúng.
- Chặn `404` để “trả kết quả bình thường” nhưng message converter lại cố parse error JSON thành success DTO.
- Nuốt `IOException` hoặc status `5xx` và trả response thành công giả.
- Đưa payload không tin cậy vào message/log, lộ credential hoặc dữ liệu cá nhân.

Dưới đây là một handler **giới hạn dữ liệu lỗi đọc từ response stream**, phân biệt vài status và lưu con số HTTP status. Giả định ứng dụng dùng Spring Framework 6.x và Java 17+:

```java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpMethod;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;

class RemoteApiException extends RuntimeException {
    private final int status;
    private final String remoteCategory;

    RemoteApiException(int status, String remoteCategory) {
        super("Remote service returned HTTP " + status);
        this.status = status;
        this.remoteCategory = remoteCategory;
    }

    public int status() { return status; }
    public String remoteCategory() { return remoteCategory; }
}

public final class BoundedApiErrorHandler implements ResponseErrorHandler {
    private static final int MAX_ERROR_BYTES = 8_192;

    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return response.getStatusCode().isError();
    }

    @Override
    public void handleError(ClientHttpResponse response) throws IOException {
        mapError(response);
    }

    @Override
    public void handleError(
            URI url, HttpMethod method, ClientHttpResponse response)
            throws IOException {
        mapError(response);
    }

    private void mapError(ClientHttpResponse response) throws IOException {
        int status = response.getStatusCode().value();

        // Đọc có giới hạn, tránh gom cả error body không tin cậy vào RAM.
        byte[] sample = response.getBody().readNBytes(MAX_ERROR_BYTES + 1);
        boolean truncated = sample.length > MAX_ERROR_BYTES;

        // Không in nguyên sample vào log. Nếu cần parse, giới hạn, xác thực
        // content type/charset/schema và xử lý truncation riêng.
        String category = switch (status) {
            case 400, 422 -> "INVALID_REQUEST";
            case 401, 403 -> "ACCESS_DENIED";
            case 404 -> "NOT_FOUND";
            case 409 -> "CONFLICT";
            case 429 -> "RATE_LIMIT";
            default -> "UPSTREAM_FAILURE";
        };
        if (truncated) {
            category = "OVERSIZED_ERROR_BODY";
        }

        throw new RemoteApiException(status, category);
    }
}
```

Trong ví dụ, `getBody()` được đọc tối đa `8.193` byte rồi handler ném exception **không chứa raw body**. Nếu body bị cắt tại ngưỡng, connection có thể không đủ điều kiện tái sử dụng: framework/transport sẽ xử lý đóng tài nguyên tương ứng, và client phải chấp nhận đánh đổi này để giới hạn bộ nhớ. `StandardCharsets` được import nhưng không dùng trong snippet; có thể bỏ khi đưa vào mã thật. Nếu cần parse JSON lỗi ngay trong handler, kiểm tra media type, charset, kích thước và trường nào được phép ghi log; không parse chuỗi cắt dở như JSON đầy đủ.

### Đăng ký handler tại thời điểm cấu hình

```java
import org.springframework.web.client.RestTemplate;

RestTemplate template = new RestTemplate();
template.setErrorHandler(new BoundedApiErrorHandler());

// Từ đây, các phương thức getForObject/exchange sẽ
// dùng error handler đã cài đặt khi có HTTP response.
```

Không thay đổi error handler của **một RestTemplate dùng chung** ngay giữa các lời gọi đồng thời. Cấu hình client một lần trước khi publish bean vào ứng dụng. Các handler nên không có mutable state hoặc dùng state thread-safe.

### Khi cần fallback về cơ chế mặc định

Một biến thể thường dùng là kế thừa `DefaultResponseErrorHandler`, chỉ tùy biến vài status đặc biệt, còn lại gọi `super.handleError(...)` để giữ thông tin response body và exception mặc định. Nhưng phải chọn đúng overload được RestTemplate của phiên bản đó gọi; nếu override nhầm phương thức cũ trong khi call đi qua overload có ngữ cảnh, custom policy có thể không hoạt động như mong đợi. Giải pháp là định nghĩa rõ overload theo phiên bản, viết test cho từng status hoặc chọn mô hình adapter bắt exception mặc định để đơn giản hơn.

## 7. Muốn nhận `ResponseEntity` cho cả lỗi: xử lý nhất quán

Trong một số hệ thống (proxy, adapter trả raw response, quy trình đối soát), người phát triển muốn **tự đọc mọi status** mà không để default error handler ném exception. Có thể cấu hình một policy không đánh dấu status nào là lỗi:

```java
import java.io.IOException;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.web.client.ResponseErrorHandler;
import org.springframework.web.client.RestTemplate;

RestTemplate rawTemplate = new RestTemplate();
rawTemplate.setErrorHandler(new ResponseErrorHandler() {
    @Override
    public boolean hasError(ClientHttpResponse response) throws IOException {
        return false;
    }

    @Override
    public void handleError(ClientHttpResponse response) throws IOException {
        // Không được gọi nếu hasError luôn false.
    }
});

ResponseEntity<String> response = rawTemplate.exchange(
        "https://api.example/users/{id}",
        HttpMethod.GET, HttpEntity.EMPTY, String.class, 42);

int httpStatus = response.getStatusCode().value();
String rawBody = response.getBody();

if (httpStatus == 404) {
    // Xử lý theo contract GET /users/{id}.
} else if (httpStatus >= 500) {
    // Xử lý lỗi upstream, không giả định nghiệp vụ đã rollback.
} else if (httpStatus >= 200 && httpStatus < 300) {
    // Parse body success theo schema được thỏa thuận.
}
```

Ở đây response type là `String.class` nhằm tránh trộn schema **success DTO** với schema **error DTO** trước khi phân loại status. Nếu dùng `UserDto.class`, Spring có thể cố deserialize `application/problem+json` thành `UserDto` dù HTTP `404`, hoặc ném lỗi converter khi header/media type khác.

**Hệ quả:** khi `hasError(...)` luôn trả false, **chính application** phải chịu trách nhiệm phân loại tất cả error response. Đừng cấu hình “ignore all errors” trên RestTemplate dùng chung rồi quên kiểm tra status ở một vài call site. Một adapter chuyên dụng với kiểu response an toàn có thể phù hợp hơn.

### Chỉ bỏ qua 404 trong `hasError` có đủ không?

Không nhất thiết. Ví dụ override `hasError` trả false riêng cho `404` khiến RestTemplate tiếp tục chuyển response qua extractor; điều đó **không tự biến `404` thành `Optional.empty()`**. Nếu error response có body `{"error":"USER_NOT_FOUND"}` mà client đang dùng `UserDto.class`, kết quả parse có thể thất bại hoặc trả DTO thiếu field.

Với GET lookup đơn giản, **bắt `HttpClientErrorException.NotFound` và ánh xạ theo contract** thường ít bất ngờ hơn. Nếu cần xử lý raw response của nhiều status, hãy lấy `ResponseEntity<String>` hoặc byte[] trước, rồi tự decode theo schema của từng nhánh.

## 8. Ánh xạ HTTP status thành loại kết quả nghiệp vụ

Một hệ thống lớn không nên để controller/job gọi thẳng `getForObject(...)` rồi tự switch mọi status. Hãy tập trung ánh xạ trong **gateway/adapter** để service layer nhận kết quả ổn định.

Ví dụ tập loại kết quả cho một lệnh thanh toán:

```java
public enum PaymentResultKind {
    CONFIRMED_SUCCESS,
    CONFIRMED_REJECTED,
    PENDING,
    UNKNOWN
}

public record PaymentResult(
        PaymentResultKind kind,
        String operationId,
        Integer httpStatus,
        String remoteCode) {}
```

Tùy hợp đồng của API, cùng một HTTP status có thể mang nhiều ý nghĩa:

| Status và dữ liệu | Kết quả ứng dụng gợi ý | Điều kiện bắt buộc |
| --- | --- | --- |
| `201` cùng transaction ID và trạng thái `SUCCEEDED` hợp lệ | `CONFIRMED_SUCCESS` | Xác minh operation ID, tiền tệ, số tiền và tính nhất quán response |
| `202` cùng operation ID | `PENDING` | Có kênh tra cứu/callback đáng tin cậy |
| `400`/`422` validation | `CONFIRMED_REJECTED` | Contract bảo đảm không có side effect và từ chối cuối |
| `409` với mã `DUPLICATE_OPERATION` | Có thể tra cứu operation cũ | Không tự coi duplicate là thất bại hoặc thành công cuối |
| `429` | Tạm thời chưa thực hiện/giới hạn tải theo contract | Retry có giới hạn và idempotency; không mất thông tin attempt cũ |
| `500`/`502`/`503`/`504` | Thường `UNKNOWN` cho lệnh có side effect | Có khả năng server đã xử lý trước khi lỗi; cần đối soát |
| Read timeout / reset | `UNKNOWN` nếu request có thể đã gửi | Không mặc định rollback |
| GET lookup `404` | Không tìm thấy | Chỉ với contract lookup rõ ràng |

Tên trạng thái là ví dụ nghiệp vụ, **không phải mapping mặc định của Spring**. Với API thuần đọc, `503` có thể ánh xạ “tạm thời không khả dụng”; với API ghi, cùng status có thể đòi đối soát vì server đã xử lý một phần.

**Bẫy phổ biến:** đặt `retryable=true` cho mọi `5xx` trong custom handler rồi framework tự retry POST tạo đơn. Retry an toàn không chỉ phụ thuộc status, mà còn phụ thuộc idempotency, body có thể gửi lại, deadline, backoff, `Retry-After` và trạng thái của các attempt trước đó.


## 9. Lỗi mạng không được đưa qua `ResponseErrorHandler`

Một custom handler rất chi tiết vẫn không nhìn thấy những trường hợp không có HTTP response hợp lệ:

- Không phân giải được tên miền (DNS failure).
- TCP connect bị từ chối, TLS handshake thất bại hoặc proxy không kết nối được.
- Socket bị reset trong lúc client gửi request.
- Server đã nhận yêu cầu, xử lý xong, nhưng response bị mất trên đường về.
- Client nhận response headers nhưng body bị cắt giữa chừng, gây lỗi khi đọc hoặc deserialize.

Với RestTemplate, các lỗi I/O do request factory ném thường được bọc thành `ResourceAccessException`. Nhưng nếu request đã gửi đi, việc nhận `ResourceAccessException` **không có nghĩa** server đã rollback. Trong ứng dụng thanh toán, cần lưu operation ID và xác minh kết quả qua kênh trạng thái nghiệp vụ.

### Phân biệt timeout chờ kết nối, chờ response và deadline tổng

| Giai đoạn | Ví dụ lỗi | Bằng chứng có thể sử dụng |
| --- | --- | --- |
| Connect/DNS/TLS | Connection refused, connect timeout | Nếu chắc chắn request chưa được gửi trên **bất kỳ attempt nào**, attempt đó chưa chạy ở server |
| Gửi request | Broken pipe, reset giữa body | Server có thể nhận một phần hoặc toàn bộ body; trạng thái cần kiểm chứng |
| Chờ response | Read timeout hoặc gateway timeout | Server có thể tiếp tục xử lý/đã commit; không tự kết luận failed |
| Đọc body response | JSON bị cắt, I/O giữa stream | Client có thể đã nhận status nhưng chưa xác nhận được business result |
| Retry nhiều attempts | Attempt cuối connect timeout | Không xóa lịch sử attempt trước có thể đã thực thi thành công |

`connectTimeout` và `readTimeout` là cấu hình trên **transport/request factory**, không thuộc `ResponseErrorHandler`. Tùy `ClientHttpRequestFactory` (JDK, Apache HttpClient 5 hoặc transport khác), cách cấu hình và exception cụ thể có thể khác.

Với một operation gồm nhiều lần gửi, hãy áp **deadline tổng** và giới hạn số attempts. Chờ kết nối 2 giây + chờ response 4 giây trên mỗi lần retry không đồng nghĩa bảo đảm toàn bộ operation hoàn tất trong 4 giây.

### Spring `RestTemplate` với Apache HttpClient 5

Ví dụ tạo client đồng bộ dùng chung connection pool và timeout trong Apache HttpClient 5:

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

PoolingHttpClientConnectionManager manager =
        new PoolingHttpClientConnectionManager();
manager.setMaxTotal(80);
manager.setDefaultMaxPerRoute(16);

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient httpClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

RestTemplate restTemplate = new RestTemplate(
        new HttpComponentsClientHttpRequestFactory(httpClient));

// httpClient được quản lý lifecycle và đóng khi ứng dụng shutdown.
// RestTemplate dùng chung; cấu hình hoàn tất trước khi phục vụ request.
```

Đây là **cấu hình minh họa**, chưa có toàn bộ TLS, connection lifetime và timeout kết nối mới. Cần bổ sung `ConnectionConfig.setConnectTimeout(...)` theo phiên bản HttpClient 5 nếu cần, cũng như quản lý shutdown của `CloseableHttpClient`. Chỉ dùng `ResponseErrorHandler` để phân loại các response đã nhận, không cố biến nó thành bộ cấu hình transport.

**Không tạo một RestTemplate và Apache client mới cho mỗi request.** Kết nối dùng chung giúp giảm chi phí handshake và giới hạn tài nguyên theo route. Pool không giải quyết tính chưa xác định của nghiệp vụ sau read timeout.

## 10. Retry dựa trên policy, không dựa trên exception duy nhất

Khi xây policy retry, cần xét ít nhất: **method**, **ngữ nghĩa endpoint**, **request body có thể gửi lại**, **lỗi quan sát được**, **idempotency**, **Retry-After**, **deadline** và **số lần đã gửi**.

| Tình huống | Có thể cân nhắc retry? | Điều kiện |
| --- | --- | --- |
| GET thuần đọc gặp connect/read timeout | Thường có, trong giới hạn | Không làm quá tải upstream; dùng backoff/jitter và deadline |
| GET nhận `429` | Có thể | Tôn trọng `Retry-After` nếu hợp lệ và còn ngân sách |
| GET nhận `503` | Có thể | Chỉ retry vài lần, giới hạn tổng; không tạo retry storm |
| POST tạo hóa đơn gặp read timeout | **Không tự động** | Server có thể đã commit; cần idempotency key và status lookup/reconciliation |
| POST nhận `500` sau khi gửi | Chưa đủ bằng chứng để retry an toàn | Server có thể đã ghi dữ liệu rồi lỗi khi trả response |
| PATCH thay đổi trạng thái | Phụ thuộc patch contract | Xác minh phép toán idempotent hoặc có concurrency/version |
| `400`/`422` do dữ liệu không hợp lệ | Thường không | Phải sửa payload trước khi gửi lại |
| `401` với token hết hạn | Có thể refresh/reauth theo contract | Hạn chế số lần, tránh vòng lặp vô hạn, không lộ credentials |
| `409` do version conflict | Không retry mù quáng | Đọc version mới và giải quyết xung đột nghiệp vụ |

Một lỗi HTTP được `DefaultResponseErrorHandler` ném ra **không nói sẵn** rằng request có thể retry. `HttpServerErrorException` có thể xảy ra sau khi server thực hiện tác dụng phụ. Trong khi đó, `ResourceAccessException` có thể là connect timeout trước khi gửi hoặc read timeout sau khi gửi; muốn phân biệt cần thông tin transport/attempt đáng tin cậy.

### Đọc `Retry-After` đúng cách

`Retry-After` có thể là số giây không âm hoặc một ngày giờ HTTP theo định dạng giao thức. Đừng mặc định:

```java
int seconds = Integer.parseInt(
        exception.getResponseHeaders().getFirst("Retry-After"));
```

Cách làm trên có thể lỗi khi header vắng mặt, mang HTTP-date hoặc vượt giới hạn số nguyên. Hãy parse theo RFC, giới hạn thời gian đợi tối đa, xét clock skew khi header là ngày giờ và áp jitter khi thích hợp. Header chỉ là **gợi ý từ server**, không thay thế tổng deadline, giới hạn số attempts và điều kiện idempotency.

### Timeout sau khi commit: kết quả là UNKNOWN

Một kịch bản:

```mermaid
sequenceDiagram
    participant A as Service A (RestTemplate)
    participant B as Service B (Billing)
    participant DB as CSDL B
    A->>B: POST /charges + Idempotency-Key
    B->>DB: Commit charge
    DB-->>B: Thành công
    B--xA: Response bị mất
    Note over A: ResourceAccessException: read timeout
    A->>B: GET /operations/{operationId}
    B-->>A: SUCCEEDED + chargeId
    Note over A: Xác nhận thành công, không tạo charge mới
```

Nếu server không hỗ trợ idempotency key hoặc API tra cứu, client không thể tự bảo đảm “exactly once” chỉ bằng tăng timeout và retry. Cần thay đổi hợp đồng tích hợp hoặc xây quy trình đối soát.

## 11. Logging, tracing và bảo mật error handling

Trong code production, đừng ghi nguyên `RestClientResponseException.getResponseBodyAsString()` vào log mặc định. Error body có thể chứa dữ liệu cá nhân, identifier, access token, HTML debug stack trace hoặc nội dung do đối tác không kiểm soát.

Dữ liệu quan sát hữu ích:

| Trường | Ghi thế nào | Mục đích |
| --- | --- | --- |
| Method và endpoint | `GET /users/{id}`, không dùng URL chứa toàn bộ ID/query | Phân loại endpoint, tránh metric cardinality cao |
| HTTP status | `404`, `409`, `429`, `503` hoặc null khi không có response | Tách HTTP error khỏi transport error |
| Remote error code | Ví dụ `IDEMPOTENCY_PAYLOAD_MISMATCH` nếu schema được xác minh | Chẩn đoán lỗi hợp đồng |
| Failure category | `HTTP_4XX`, `HTTP_5XX`, `CONNECT`, `READ_TIMEOUT`, `DECODE`, `UNKNOWN` | Dashboard và retry policy |
| Correlation/trace ID | Header do hệ thống cấp và được xác minh an toàn | Truy vết giữa các dịch vụ |
| Duration và attempt count | Đo tại call boundary | Xác định độ trễ, retry amplification |
| Operation ID | Ở log/traces có phân quyền, không làm nhãn metric | Đối soát các thao tác có side effect |
| Retry decision | `NOT_RETRYABLE`, `RETRY_AFTER`, `RECONCILE` | Giải thích vì sao ứng dụng retry hoặc giữ UNKNOWN |

Spring cung cấp `ClientHttpRequestInterceptor` để thêm correlation header, quan sát các request/response trước hoặc sau thao tác. Nhưng **request interceptor và `ResponseErrorHandler` là hai trách nhiệm khác nhau**: interceptor bao quanh việc thực thi HTTP; error handler quyết định xem HTTP response có lỗi hay không sau khi RestTemplate nhận response.

Một interceptor đọc response body để log rồi trả response cho tầng giải mã có thể khiến body stream bị tiêu thụ. Khi thật sự cần đọc nhiều lần, `BufferingClientHttpRequestFactory` có thể giúp trong một số cấu hình, nhưng buffering tăng bộ nhớ và không phù hợp để ghi log body lớn/nhạy cảm. Ưu tiên quan sát status, headers an toàn và metadata có giới hạn thay vì toàn bộ payload.

### Nguyên tắc an toàn cho thông báo lỗi

- Không đưa raw exception message chứa URL/token/body vào API response cho người dùng cuối.
- Chỉ hiển thị lỗi nghiệp vụ có mã ổn định và thông điệp đã được chọn lọc.
- Che `Authorization`, `Cookie`, `Set-Cookie`, API key và tham số nhạy cảm.
- Giới hạn error body, kiểm tra media type/charset và tránh parser xử lý dữ liệu không tin cậy vô hạn.
- Tránh để remote error body điều khiển trực tiếp retry policy; kết hợp allowlist mã lỗi, status và hợp đồng.
- Không phản ánh tùy tiện error detail của một tenant sang tenant khác; bảo vệ endpoint tra cứu trạng thái bằng authorization.
- Giữ `cause` trong exception nội bộ nhưng sanitize khi log hoặc xuất thông điệp ra ngoài.

## 12. Kiểm thử `DefaultResponseErrorHandler` bằng `MockRestServiceServer`

Spring Test có `MockRestServiceServer` để giả lập HTTP response ngay trong tầng `RestTemplate`, không phải gọi mạng thật. Công cụ này phù hợp cho test **HTTP status → exception → business mapping** mà không phụ thuộc DNS, socket hay upstream thật.

Ví dụ JUnit Jupiter và Spring Test:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestTemplate;

class RestTemplateDefaultErrorTest {
    @Test
    void notFoundBecomesHttpException() {
        RestTemplate template = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.createServer(template);

        server.expect(requestTo("https://api.example/users/42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.NOT_FOUND)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"code\":\"USER_NOT_FOUND\"}"));

        HttpClientErrorException.NotFound error = assertThrows(
                HttpClientErrorException.NotFound.class,
                () -> template.getForObject(
                        "https://api.example/users/42", String.class));

        assertEquals(404, error.getStatusCode().value());
        assertTrue(error.getResponseBodyAsString()
                .contains("USER_NOT_FOUND"));
        server.verify();
    }
}
```

Test này cho thấy: `getForObject(...)` có thể ném lỗi do handler mặc định ngay cả khi response body là JSON hợp lệ. Ở đây kiểm tra body lỗi trong **test** là được; không nên in raw body tương tự trong log production.

### Test handler tùy biến và trạng thái 409

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class RestTemplateCustomErrorTest {
    @Test
    void conflictMapsToDomainCategory() {
        RestTemplate template = new RestTemplate();
        template.setErrorHandler(new BoundedApiErrorHandler());

        MockRestServiceServer server =
                MockRestServiceServer.createServer(template);

        server.expect(requestTo("https://api.example/orders/7"))
                .andExpect(method(HttpMethod.PUT))
                .andRespond(withStatus(HttpStatus.CONFLICT)
                        .body("{\"code\":\"VERSION_CONFLICT\"}"));

        RemoteApiException error = assertThrows(
                RemoteApiException.class,
                () -> template.exchange(
                        "https://api.example/orders/7",
                        HttpMethod.PUT,
                        org.springframework.http.HttpEntity.EMPTY,
                        String.class));

        assertEquals(409, error.status());
        assertEquals("CONFLICT", error.remoteCategory());
        server.verify();
    }
}
```

Đây là ví dụ **ánh xạ HTTP status thành category kỹ thuật**, không phân biệt hai mã `VERSION_CONFLICT` và `IDEMPOTENCY_PAYLOAD_MISMATCH`. Nếu nghiệp vụ cần phân biệt chi tiết, phải parse error body theo schema đã thống nhất, có giới hạn kích thước và fallback hợp lý.

### Test tình huống `200` chứa trạng thái lỗi nghiệp vụ

Handler mặc định không biết `{"status":"REJECTED"}` là lỗi nếu HTTP status là `200`. Vì vậy cần kiểm tra thêm ở service layer:

```java
// Ý tưởng test:
// Upstream: HTTP 200, {"operationId":"op-42","status":"REJECTED"}
// RestTemplate không ném HTTP exception.
// Adapter parse DTO và chuyển thành trạng thái REJECTED theo API contract.
```

Test này rất quan trọng vì “không ném exception” **không đồng nghĩa** thao tác thành công. Ngược lại, khi `202` nghĩa là PENDING, adapter không được trả CONFIRMED_SUCCESS chỉ dựa trên status 2xx.


## 13. Test thực tế: network failure, response body hỏng và contract

`MockRestServiceServer` rất hữu ích cho kiểm tra ánh xạ HTTP status, nhưng nó **không phải** công cụ duy nhất cần dùng. Nếu cần phân biệt connect timeout, read timeout, server gửi một phần body hay server commit rồi response bị mất, hãy chạy **integration test với HTTP test server thực sự** (ví dụ MockWebServer, WireMock hoặc một local test server tùy môi trường). Khi đó RestTemplate phải sử dụng `ClientHttpRequestFactory` giống production ở những khía cạnh đang kiểm tra.

### Ma trận kiểm thử tối thiểu

| Trường hợp | Expected behavior của adapter |
| --- | --- |
| `GET /users/42` trả `200` + JSON user hợp lệ | Trả `UserDto`, không gọi error handler cho 2xx |
| `GET /users/42` trả `404 USER_NOT_FOUND` | Trả not found **nếu** contract quy định, không gộp với timeout |
| `GET /users/42` trả `503` | Lỗi upstream, retry policy có giới hạn hoặc phản hồi tạm thời không khả dụng |
| HTTP `204` không có body | Xử lý thành công theo endpoint; không ép parse JSON |
| HTTP `202` có operation ID | `PENDING`, lưu ID và tra cứu kết quả cuối |
| HTTP `409 VERSION_CONFLICT` | Ánh xạ conflict; caller cần version mới |
| HTTP `409 IDEMPOTENCY_PAYLOAD_MISMATCH` | Từ chối payload/key không tương thích; không retry mù |
| HTTP `429` với `Retry-After: 2` | Parse thông tin chờ, áp tổng deadline và retry policy |
| HTTP `500` với body HTML | Không crash do ép parse Problem Details; giữ status và fallback |
| HTTP `502`/`504` từ gateway | Có HTTP error response; không kết luận upstream chưa commit |
| HTTP `200` với JSON sai schema | Lỗi decode/contract, không coi là thành công |
| HTTP `200` với `{"status":"REJECTED"}` | Ánh xạ thất bại nghiệp vụ dù không có HTTP exception |
| Kết nối bị từ chối | Không có HTTP status; nhận lỗi transport tương ứng |
| Server nhận POST, commit rồi đóng socket | Lưu trạng thái UNKNOWN, sau đó đối soát operation ID |
| Error body lớn bất thường | Giới hạn đọc/parse, không rò rỉ bộ nhớ |
| Header Content-Type hoặc charset sai | Error parser có fallback; không làm mất HTTP status |
| Request đồng thời | Handler stateless/thread-safe; correlation ID không lẫn giữa calls |
| Retry nhiều lần | Không mất operation ID và không vượt retry budget |

**Test contract với đối tác:** kiểm tra không chỉ mã HTTP mà cả semantics lỗi. Ví dụ họ có bảo đảm `400` không có side effect? `409` có trả kết quả operation cũ không? `Retry-After` có giá trị hợp lệ không? Status API có nhất quán và thời gian lưu operation dài bao lâu? Nếu câu trả lời chưa rõ, không thể thiết kế retry an toàn chỉ bằng exception mapping.

### Test “server commit nhưng response bị mất”

Các bước nên mô phỏng:

1. Tạo operation ID ổn định trong client và ghi state `CREATED`.
2. Gửi POST đến fake server kèm idempotency key và payload.
3. Fake server lưu side effect giả lập một lần, rồi **đóng kết nối trước khi gửi response**.
4. RestTemplate ở client gặp lỗi I/O hoặc response không hoàn chỉnh.
5. Gateway chuyển state thành `UNKNOWN` thay vì `FAILED`.
6. Client gọi status API với **cùng operation ID**; fake server trả `SUCCEEDED`.
7. Client kết luận thành công từ lookup, không tạo một lệnh mới.
8. Retry cùng key/payload (nếu API hỗ trợ) phải không tăng số side effect; key cũ với payload khác phải bị từ chối theo contract.

Bài test này phơi bày sai lầm phổ biến: retry sau read timeout với **operation ID mới** có thể thực hiện tác vụ hai lần. Nó cũng kiểm tra error handling vượt khỏi lớp `ResponseErrorHandler`: lỗi I/O không bao giờ tự được chuyển thành một HTTP `500` hợp lệ.

## 14. So sánh xử lý lỗi giữa RestTemplate, RestClient và WebClient

Khi ứng dụng hiện có RestTemplate nhưng đang cân nhắc Spring `RestClient` hoặc `WebClient`, cần phân biệt **semantics của API gọi HTTP** với **policy lỗi nghiệp vụ**.

| Chủ đề | RestTemplate | RestClient | WebClient |
| --- | --- | --- | --- |
| Mô hình lập trình | Đồng bộ, lời gọi method trực tiếp | Đồng bộ, fluent API | Reactive, trả `Mono`/`Flux` |
| Hook lỗi HTTP thông dụng | `ResponseErrorHandler` | `defaultStatusHandler(...)`, `onStatus(...)` hoặc `exchange(...)` | `onStatus(...)`, `exchangeToMono(...)` hoặc status handler theo pipeline |
| Mặc định với 4xx/5xx | Thường ném `HttpClientErrorException`/`HttpServerErrorException` | `retrieve()` thường ném `RestClientResponseException` | `retrieve()` thường tạo `WebClientResponseException` trong reactive pipeline |
| Lỗi transport | Thường `ResourceAccessException` | Thường `ResourceAccessException` hoặc lỗi transport theo request factory | Thường `WebClientRequestException` hoặc lỗi connector |
| Xử lý status thủ công | Custom handler / bắt response exception | `exchange(...)` | `exchangeToMono(...)` |
| Body streaming | Theo request factory và message converter | Theo request factory và converter | Theo reactive codec và backpressure |
| Retry | Không tự giải quyết nghiệp vụ bằng handler | Cần chính sách retry riêng | Reactor `retryWhen` có thể resubscribe, đòi idempotency |

**Điểm chung:** không một API nào tự biến timeout sau khi server commit thành một kết quả nghiệp vụ chắc chắn. Cả ba đều cần deadline, idempotency, operation tracking, tracing và kiểm thử network fault phù hợp.

Việc migrate từ RestTemplate sang `RestClient` không nên đơn thuần thay tên method. Phải rà soát vị trí xử lý status, exception type, interceptor, request factory, timeout và cách tiêu thụ response body. Riêng `WebClient` cần lưu ý publisher lazy: retry/resubscription có thể tạo thêm attempt.

## 15. Bài tập tình huống: dịch vụ đặt hàng và thanh toán

Ứng dụng dùng `RestTemplate` để gọi hai upstream:

**Customer API:** `GET /customers/{id}` trả `200` với DTO hoặc `404 USER_NOT_FOUND`. Khi upstream bị lỗi `503`, ứng dụng phải báo hệ thống không khả dụng chứ không được coi người dùng không tồn tại.

**Payment API:** `POST /charges` có thể trả `201 SUCCEEDED`, `202 PROCESSING`, `409 IDEMPOTENCY_PAYLOAD_MISMATCH` hoặc `504`. Nếu mất kết nối sau khi gửi, ứng dụng có thể không biết charge đã được tạo chưa.

### Yêu cầu thiết kế

- Dùng `RestTemplate` với handler mặc định hoặc custom handler có status/cause rõ ràng.
- Adapter Customer API trả `Optional<Customer>` **chỉ** khi contract cho phép `404 = không tồn tại`; lỗi 503 phải giữ thành lỗi dependency.
- Adapter Payment API tạo operation ID/idempotency key **trước** khi gửi; kết quả gồm `CONFIRMED_SUCCESS`, `PENDING`, `CONFIRMED_REJECTED` và `UNKNOWN`.
- `504` hoặc read timeout sau POST không được tự động thành `CONFIRMED_REJECTED`.
- Có status lookup và công việc đối soát bền vững khi không thể xác nhận kết quả.
- Logs không chứa số thẻ, token, payload thanh toán hoặc error body nguyên văn.

### Phân tích một số phản hồi

| Quan sát | Cách ánh xạ hợp lý |
| --- | --- |
| Customer GET trả `404 USER_NOT_FOUND` | `Optional.empty()` nếu đúng contract |
| Customer GET trả `503` | `UpstreamUnavailableException` hoặc loại lỗi có cấu trúc tương đương |
| Payment POST trả `201` + `chargeId`, `SUCCEEDED` | `CONFIRMED_SUCCESS` sau khi xác minh body |
| Payment POST trả `202 PROCESSING` | `PENDING` và lưu operation ID |
| Payment POST trả `409 IDEMPOTENCY_PAYLOAD_MISMATCH` | Từ chối thay đổi payload với cùng key; yêu cầu sửa logic |
| Payment POST trả `504` | `UNKNOWN`; tra cứu trạng thái operation cũ |
| Payment POST bị read timeout | `UNKNOWN`; không phát POST mới với key mới |
| Payment status lookup trả `SUCCEEDED` | Kết luận thành công; không tạo thêm charge |

**Câu hỏi tự kiểm tra:**

1. Tại sao `exchange(...)` vẫn có thể ném `HttpClientErrorException.NotFound`?
2. `hasError(...)` có nhìn thấy `IOException` ở bước DNS hoặc TCP connect không?
3. Vì sao override `hasError` trả false cho `404` chưa đủ để có `Optional.empty()`?
4. Khi nào nên bắt `RestClientResponseException` thay vì `ResourceAccessException`?
5. Tại sao đọc response body bên trong `hasError(...)` dễ gây lỗi?
6. Vì sao kiểm tra `getResponseBodyAsByteArray().length` sau default handler chưa giới hạn memory trong quá trình thu thập body?
7. `Retry-After` có luôn là số giây không?
8. Một POST gặp `504` có chắc chắn chưa commit không?
9. Tại sao unit test ánh xạ status cần đi kèm test mạng bị mất response?
10. Những thông tin nào nên có trong một domain exception thay vì chỉ lưu message?

**Gợi ý:** (1) `exchange` vẫn dùng error handler. (2) Không. (3) Response extractor vẫn có thể parse error body theo DTO thành công. (4) HTTP error response vs transport error. (5) Body stream thường chỉ đọc một lần. (6) Body đã được đọc vào bộ nhớ trước khi kiểm tra kích thước. (7) Không, có thể là HTTP-date. (8) Không. (9) Timeout không chứng minh transaction chưa chạy. (10) Status, remote error code, category, operation/correlation ID và cause được bảo vệ thông tin.

## 16. Checklist production cho `ResponseErrorHandler`

- [ ] Biết RestTemplate mặc định dùng `DefaultResponseErrorHandler` và nhiều status 4xx/5xx sẽ ném exception.
- [ ] Phân biệt HTTP response lỗi, transport exception, lỗi decode và trạng thái nghiệp vụ trong body.
- [ ] Xác định contract rõ cho `404`, `409`, `429`, `500`/`503`/`504`; không chuyển tất cả thành một loại.
- [ ] Nếu giữ handler mặc định, bắt `RestClientResponseException` để lấy status, headers, error body an toàn và bảo toàn `cause`.
- [ ] Nếu custom handler, không đọc body trong `hasError(...)` và không làm mất error payload khi cần parse.
- [ ] Có giới hạn kích thước error body tại **bước đọc**, không chỉ sau khi đã lưu toàn bộ trong byte[].
- [ ] Không bỏ qua `404` ở global handler nếu các endpoint có semantics khác nhau.
- [ ] Không tự gắn Retry/Failure chỉ dựa trên status; xét method, idempotency, `Retry-After` và deadline.
- [ ] Với POST/PATCH có side effect, mất response có thể là **UNKNOWN**; hỗ trợ operation ID và reconciliation.
- [ ] Cấu hình timeout/connection pool tại `ClientHttpRequestFactory` thực tế; handler không thay thế transport config.
- [ ] Giữ `RestTemplate`/handler cấu hình hoàn tất trước khi dùng đa luồng, không đổi policy giữa chừng.
- [ ] Ghi method, route template, HTTP status, error category, attempt/correlation ID; tránh log token/body nhạy cảm.
- [ ] Có test HTTP 2xx/202/204, 404, 409, 429, 5xx, body sai/thiếu và lỗi mạng ở bước connect/response.
- [ ] Có integration test server đã xử lý request nhưng client không nhận response để ngăn retry gây tác dụng phụ trùng.

### Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — cách dùng `RestTemplate`, `RestClient` và các HTTP client tương ứng.
- [Spring Framework — RestTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html) — request execution, error handler, request factory và response extraction.
- [Spring Framework — ResponseErrorHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/ResponseErrorHandler.html) — `hasError`, `handleError` và contract API.
- [Spring Framework — DefaultResponseErrorHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/DefaultResponseErrorHandler.html) — cách ánh xạ nhóm HTTP error response.
- [Spring Framework — RestClientResponseException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClientResponseException.html) — HTTP status, headers và response body của exception.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — mô phỏng HTTP status/response để kiểm thử RestTemplate.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — ý nghĩa status code, `Retry-After` và HTTP methods.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — cấu trúc `application/problem+json` và extension members.
