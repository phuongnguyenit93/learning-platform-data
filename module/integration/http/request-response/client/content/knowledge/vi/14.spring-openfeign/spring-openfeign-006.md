# ErrorDecoder và ánh xạ lỗi từ dịch vụ đích

Một ứng dụng gọi dịch vụ đơn hàng qua **Spring Cloud OpenFeign**. Khi đối tác trả `404 Not Found`, ứng dụng muốn biết đơn không tồn tại; khi trả `409 Conflict`, phải nhận diện xung đột nghiệp vụ; khi trả `429` hoặc `503`, phải giữ mã HTTP và thông tin `Retry-After` để điều phối giới hạn tải. Nhưng gateway đôi khi trả một trang HTML thay cho JSON lỗi; có lần lại đóng kết nối trước khi client nhận đủ phản hồi. Nếu tất cả những trường hợp này được bắt chung bằng `catch (Exception)` rồi chuyển thành lỗi “không tìm thấy”, hệ thống vừa che khuất outage vừa có thể retry sai một giao dịch đã được xử lý.

**`feign.codec.ErrorDecoder`** giúp chuyển **HTTP error response** thành kiểu exception mà adapter/nghiệp vụ có thể hiểu. Để thiết kế đúng, cần xác định rõ phạm vi của ErrorDecoder, đọc error body một cách an toàn, giữ nguyên HTTP status, phân biệt mã lỗi đối tác với lỗi truyền tải, và không nhầm **khả năng retry** với **quyền được gửi lại thao tác nghiệp vụ**.

Bài thuộc chương **Spring Cloud OpenFeign** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Kiến thức được đặt trong mục tiêu thiết kế HTTP client tin cậy từ URI, header, method, response tới xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Ví dụ sử dụng **Java 17, Spring Boot 3.x, Spring Cloud OpenFeign 4.x và Jackson** như bối cảnh minh họa; khi triển khai phải đối chiếu phiên bản Spring Cloud release train, Feign core và HTTP transport thực tế.

## 1. ErrorDecoder nằm ở đâu trong đường xử lý response?

`@FeignClient` khai báo một client Java và Spring Cloud OpenFeign xây proxy để thực hiện HTTP. Khi có HTTP response, Feign xử lý theo nhánh phù hợp với status và cấu hình decoder:

```mermaid
flowchart TD
    A["Ứng dụng gọi phương thức @FeignClient"] --> B["Feign proxy, encoder, HTTP transport"]
    B --> C{"Nhận được HTTP response?"}
    C -->|Không| T["Lỗi I/O, TLS, DNS, timeout<br/>không có status từ server"]
    C -->|Có| D{"Status thuộc nhánh thành công?"}
    D -->|Có, thường 2xx| E["Decoder chuyển response body thành DTO"]
    E --> F["DTO hoặc lỗi decode/schema"]
    D -->|Không| G{"Status/cấu hình đặc biệt,<br/>ví dụ 404 được cho phép decode?"}
    G -->|Có| E
    G -->|Không| H["ErrorDecoder.decode(methodKey, response)"]
    H --> I["Exception chứa status,<br/>loại lỗi, metadata an toàn"]
    I --> J["Adapter / service quyết định nghiệp vụ và retry"]
    T --> J
    F --> J
```

**Phân biệt ba đường lỗi:**

| Tình huống | ErrorDecoder có xử lý không? | Trọng tâm |
| --- | --- | --- |
| Nhận `404`, `409`, `429`, `503` dưới dạng HTTP response | **Thông thường có**, trừ các cấu hình/đường xử lý đặc biệt | Giữ HTTP status và ánh xạ lỗi |
| DNS thất bại, TLS handshake lỗi, connect/read timeout trước response hoàn chỉnh | **Không được trông chờ ErrorDecoder** | Exception từ transport/Feign, có thể không có HTTP status |
| `200` với JSON sai cú pháp, body rỗng hoặc DTO sai schema | **Không phải công việc mặc định của ErrorDecoder** | Decoder của response thành công, validation và lỗi dữ liệu |
| `204 No Content` đúng hợp đồng | Không phải lỗi HTTP | Không cố deserialize object bắt buộc |
| `404` với chính sách `dismiss404` phù hợp | Có thể đi qua nhánh decode bình thường | Phải kiểm tra cấu hình cụ thể và contract |
| Error body là HTML hoặc JSON hỏng nhưng status `503` hợp lệ | ErrorDecoder được gọi khi Feign phân loại là error response | Giữ `503`; body chỉ là nguồn chẩn đoán bổ sung |

Tùy phiên bản Feign, cách xử lý redirect, các status trung gian và cấu hình 404 có thể khác. **Không được suy ra rằng mọi response không phải 200 đều đi qua ErrorDecoder**, cũng không được thiết kế ErrorDecoder để sửa lỗi giải mã JSON của nhánh `2xx`.

## 2. Hợp đồng của `feign.codec.ErrorDecoder`

Giao diện cốt lõi:

```java
package feign.codec;

import feign.Response;

public interface ErrorDecoder {
    Exception decode(String methodKey, Response response);
}
```

Đây là cách trình bày chữ ký API; mã nguồn thư viện có thể chứa thêm JavaDoc và class lồng. Hai đối số:

- **`methodKey`:** định danh phương thức Feign, thường có dạng gần với `PartnerOrderClient#findById(String)`. Không phải route HTTP đầy đủ và không nên dùng làm metric label chứa dữ liệu tùy ý.
- **`Response`:** chứa status, reason (nếu có), headers, request metadata và response body. Error body có thể **không tồn tại**, rất lớn, chỉ đọc được một lần hoặc bị lỗi khi đọc.

Phương thức trả về một `Exception`; Feign sẽ dùng exception này để báo thất bại của lời gọi. Nếu exception được tạo có chứa status và loại lỗi rõ ràng, tầng service có thể phân biệt điều cần sửa ở đầu vào, vấn đề xác thực, xung đột nghiệp vụ và lỗi tạm thời ở downstream.

**Không nên làm**:

```java
@Override
public Exception decode(String methodKey, Response response) {
    return new RuntimeException("Remote service failed");
}
```

Lối viết trên làm mất thông tin `response.status()`, `Retry-After`, mã lỗi nghiệp vụ và nguyên nhân body không đọc được. Nếu lớp gọi chỉ có thể bắt `RuntimeException` chung, việc triển khai retry, logging và xử lý lỗi trở nên thiếu căn cứ.

## 3. Thiết kế bản đồ lỗi trước khi viết code

Một tích hợp đáng tin cậy nên có mô hình nội bộ độc lập với văn bản lỗi của đối tác:

| HTTP status / tình huống | Loại lỗi nội bộ gợi ý | Hành động ở tầng gọi |
| --- | --- | --- |
| `400 Bad Request` | `REMOTE_BAD_REQUEST` | Sửa dữ liệu request hoặc mapping |
| `401 Unauthorized` | `REMOTE_AUTHENTICATION` | Kiểm tra/refresh token theo hợp đồng; chặn vòng lặp vô hạn |
| `403 Forbidden` | `REMOTE_FORBIDDEN` | Kiểm tra quyền và phạm vi credential |
| `404 Not Found` trên **endpoint tra cứu tài nguyên** | `ORDER_NOT_FOUND` | Trả not-found nếu contract định nghĩa rõ |
| `404` do sai route/gateway hoặc endpoint không có contract not-found | `REMOTE_HTTP_ERROR` | Điều tra version/URI/route; không giả lập “không có đơn” |
| `409 Conflict` | `REMOTE_CONFLICT` | Giải quyết xung đột/thay đổi trạng thái |
| `412 Precondition Failed` | `REMOTE_PRECONDITION_FAILED` | Đọc lại ETag/trạng thái, không bỏ điều kiện rồi retry |
| `422 Unprocessable Content` | `REMOTE_VALIDATION` | Chuẩn hóa lỗi input/nghiệp vụ |
| `429 Too Many Requests` | `REMOTE_RATE_LIMITED` | Tôn trọng quota và `Retry-After` trong retry budget |
| `502`/`503`/`504` | `REMOTE_UPSTREAM_FAILURE` | Cân nhắc retry có giới hạn theo method/idempotency |
| Status khác, không được contract định nghĩa | `REMOTE_HTTP_ERROR` | Giữ status, đánh giá thay đổi API |
| Response `2xx` sai JSON/schema | `INVALID_REMOTE_RESPONSE` | Phân loại decoder/validation, không coi là HTTP error status |
| Socket/DNS/TLS/timeout không có response hoàn chỉnh | `TRANSPORT_FAILURE` | Không bịa status; kiểm tra khả năng request đã tới server |

Đây là **bảng chính sách minh họa**, không phải chuẩn mặc định của Spring hay Feign. Ví dụ `404` chỉ là “đơn không tồn tại” khi endpoint `GET /orders/{id}` xác nhận điều đó; trong một API khác, `404` có thể biểu thị thiếu route, không đủ quyền xem hoặc lỗi định tuyến.

### HTTP status và mã lỗi trong body là hai nguồn khác nhau

Một response có thể mang:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Correlation-Id: p-83f

{
  "type": "https://api.partner.example/problems/order-state",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order has already shipped",
  "instance": "/v1/orders/42",
  "code": "ORDER_ALREADY_SHIPPED"
}
```

Trong trường hợp này:

1. **HTTP status thực = `409`**: giữ nguyên làm dữ kiện giao thức đáng tin cậy nhất.
2. `Content-Type: application/problem+json`: format lỗi theo Problem Details (RFC 9457).
3. `type` hoặc extension `code`: có thể giúp phân loại nghiệp vụ **nếu đối tác đã công bố chúng là identifier ổn định**.
4. `detail`/`title`: nội dung để chẩn đoán, có thể thay đổi theo ngôn ngữ, phiên bản hoặc chứa dữ liệu nhạy cảm; **không dùng so khớp chuỗi tự do để quyết định retry**.
5. `status` trong JSON chỉ là một trường của problem document; nếu khác mã HTTP thực, **không thay status HTTP bằng giá trị trong body**.

Một số API không dùng Problem Details mà có schema riêng như `{"errorCode":"ORDER_LOCKED","message":"..."}`. ErrorDecoder chỉ nên hiểu **những schema đã được hợp đồng xác nhận**; không tự dùng chung parser lỗi giữa mọi đối tác.

## 4. Ví dụ Spring Cloud OpenFeign client theo hợp đồng

Giả sử đối tác có các endpoint:

| Endpoint | Kết quả thành công | Những lỗi đã công bố |
| --- | --- | --- |
| `GET /v1/orders/{id}` | `200` + JSON đơn hàng | `404` không tìm thấy, `429` quota, `503` tạm thời |
| `POST /v1/orders` | `201` + JSON và `Location` | `400`/`422` sai dữ liệu, `409` xung đột, `429`/`503` |
| `PUT /v1/orders/{id}` | `200` hoặc `204` | `412` khi ETag không còn hợp lệ |

Client khai báo:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
    name = "partnerOrders",
    url = "${integration.partner-orders.base-url}",
    configuration = PartnerOrderFeignConfiguration.class)
public interface PartnerOrderClient {

    @GetMapping(
        value = "/v1/orders/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
    OrderDto findById(@PathVariable("id") String id);

    @PostMapping(
        value = "/v1/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> create(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody CreateOrderRequest request);
}
```

`OrderDto` và `CreateOrderRequest` là DTO do ứng dụng tự định nghĩa. Trong ứng dụng Spring Boot, cần bật nhận diện Feign client (ví dụ `@EnableFeignClients` ở cấu hình phù hợp) và có dependency Spring Cloud OpenFeign tương thích với phiên bản Boot.

`configuration = PartnerOrderFeignConfiguration.class` giới hạn chính sách ErrorDecoder cho **đối tác này**. Nếu để class cấu hình riêng vô tình lọt vào phạm vi component scan chung và tạo bean toàn cục, decoder có thể ảnh hưởng các Feign client khác. Nên sắp xếp package và cấu hình sao cho phạm vi bean đúng mong muốn.

## 5. Tạo exception nội bộ có dữ liệu cấu trúc

Đây là mô hình tối thiểu mà service có thể bắt và phân loại:

```java
public final class PartnerRemoteException extends RuntimeException {
    public enum Kind {
        ORDER_NOT_FOUND,
        BAD_REQUEST,
        AUTHENTICATION,
        FORBIDDEN,
        CONFLICT,
        PRECONDITION_FAILED,
        VALIDATION,
        RATE_LIMITED,
        UPSTREAM_UNAVAILABLE,
        OTHER_HTTP_ERROR
    }

    private final int httpStatus;
    private final Kind kind;
    private final String remoteCode;
    private final String retryAfter;
    private final String diagnostic;

    public PartnerRemoteException(
            int httpStatus, Kind kind, String remoteCode,
            String retryAfter, String diagnostic, Throwable cause) {
        super("Partner HTTP " + httpStatus + " (" + kind + ")", cause);
        this.httpStatus = httpStatus;
        this.kind = kind;
        this.remoteCode = remoteCode;
        this.retryAfter = retryAfter;
        this.diagnostic = diagnostic;
    }

    public int httpStatus() { return httpStatus; }
    public Kind kind() { return kind; }
    public String remoteCode() { return remoteCode; }
    public String retryAfter() { return retryAfter; }
    public String diagnostic() { return diagnostic; }
}
```

Lợi ích:

- `httpStatus` lấy từ **status line của response**, không phải JSON field `status`.
- `kind` là tập loại lỗi đã được adapter kiểm soát, không chịu ảnh hưởng bởi thông điệp tự do.
- `remoteCode` chỉ chứa identifier đã kiểm tra cú pháp (và khi cần, đối chiếu allowlist hợp đồng).
- `retryAfter` giữ raw header để tầng policy parse và xác thực; không mặc định tin đó là một thời gian chờ hợp lệ.
- `diagnostic` là mã chẩn đoán giới hạn như `missing_error_body` hoặc `malformed_error_json`, **không** chứa raw payload.
- Cause có thể giữ exception xảy ra khi đọc body, giúp tìm gốc lỗi mà không đánh mất status.

Không nhất thiết mọi ứng dụng đều phải dùng `RuntimeException`; có thể dùng hierarchy riêng hoặc chuẩn hóa vào `Result<T>`. Quan trọng là tránh để tầng nghiệp vụ phải so sánh chuỗi `"Order has already shipped"`.

## 6. Viết ErrorDecoder đọc body có giới hạn

Error body của dịch vụ đích là dữ liệu **không tin cậy**. Nó có thể dài hàng MB, rỗng, là HTML do gateway sinh ra, là JSON hỏng hoặc stream bị ngắt khi đọc.

Ví dụ sau:

1. Lấy status và `Retry-After` từ HTTP response.
2. Đọc tối đa **16 KiB + 1 byte** để phát hiện body quá dài, tránh buffer không giới hạn.
3. Chỉ cố parse JSON khi media type nằm trong tập được hợp đồng cho phép.
4. Chỉ lấy mã lỗi dạng identifier ngắn, không sao chép `detail` thô vào exception.
5. Trả exception có kiểu `PartnerRemoteException` cho **mọi HTTP error response** mà decoder nhận được.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import feign.Response;
import feign.codec.ErrorDecoder;
import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.Collection;
import java.util.Locale;
import java.util.Map;

public final class PartnerOrderErrorDecoder implements ErrorDecoder {
    private static final int MAX_ERROR_BYTES = 16 * 1024;
    private final ObjectMapper mapper;

    public PartnerOrderErrorDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public Exception decode(String methodKey, Response response) {
        int status = response.status();
        String retryAfter = firstHeader(response, "Retry-After");
        PartnerRemoteException.Kind kind = classify(status, methodKey);
        byte[] bytes = new byte[0];

        if (response.body() != null) {
            try (InputStream stream = response.body().asInputStream()) {
                bytes = stream.readNBytes(MAX_ERROR_BYTES + 1);
            } catch (IOException readFailure) {
                return new PartnerRemoteException(
                    status, kind, null, retryAfter,
                    "error_body_read_failed", readFailure);
            }
        }

        boolean tooLarge = bytes.length > MAX_ERROR_BYTES;
        if (tooLarge) {
            // Không parse toàn bộ body; đã đóng stream trong try.
            bytes = Arrays.copyOf(bytes, MAX_ERROR_BYTES);
        }

        String diagnostic = tooLarge
            ? "error_body_too_large"
            : bytes.length == 0 ? "empty_error_body" : "none";
        String remoteCode = null;

        String mediaType = firstHeader(response, "Content-Type");
        if (!tooLarge && bytes.length > 0 && isAllowedJson(mediaType)) {
            try {
                JsonNode root = mapper.readTree(bytes);
                if (root != null && root.isObject()) {
                    JsonNode code = root.get("code");
                    if (code == null) {
                        code = root.get("errorCode");
                    }
                    if (code != null && code.isTextual()) {
                        String value = code.asText();
                        if (value.matches("[A-Za-z0-9._-]{1,64}")) {
                            remoteCode = value;
                        }
                    }
                }
            } catch (IOException malformed) {
                diagnostic = "malformed_error_json";
            }
        } else if (bytes.length > 0 && !tooLarge) {
            diagnostic = "unexpected_error_media_type";
        }

        return new PartnerRemoteException(
            status, kind, remoteCode, retryAfter, diagnostic, null);
    }

    private static PartnerRemoteException.Kind classify(
            int status, String methodKey) {
        // Chỉ map 404 -> ORDER_NOT_FOUND cho endpoint tra cứu
        // đã được contract định nghĩa, không áp dụng cho mọi 404.
        if (status == 404
                && methodKey.contains("PartnerOrderClient#findById(")) {
            return PartnerRemoteException.Kind.ORDER_NOT_FOUND;
        }
        switch (status) {
            case 400: return PartnerRemoteException.Kind.BAD_REQUEST;
            case 401: return PartnerRemoteException.Kind.AUTHENTICATION;
            case 403: return PartnerRemoteException.Kind.FORBIDDEN;
            case 409: return PartnerRemoteException.Kind.CONFLICT;
            case 412: return PartnerRemoteException.Kind.PRECONDITION_FAILED;
            case 422: return PartnerRemoteException.Kind.VALIDATION;
            case 429: return PartnerRemoteException.Kind.RATE_LIMITED;
            case 502:
            case 503:
            case 504: return PartnerRemoteException.Kind.UPSTREAM_UNAVAILABLE;
            default: return PartnerRemoteException.Kind.OTHER_HTTP_ERROR;
        }
    }

    private static boolean isAllowedJson(String header) {
        if (header == null) {
            return false;
        }
        String type = header.split(";", 2)[0]
            .trim().toLowerCase(Locale.ROOT);
        return type.equals("application/json")
            || type.equals("application/problem+json")
            || type.equals("application/vnd.partner.error+json");
    }

    private static String firstHeader(Response response, String name) {
        for (Map.Entry<String, Collection<String>> entry
                : response.headers().entrySet()) {
            if (entry.getKey().equalsIgnoreCase(name)) {
                Collection<String> values = entry.getValue();
                if (values != null && !values.isEmpty()) {
                    return values.iterator().next();
                }
            }
        }
        return null;
    }
}
```

### Giới hạn và quyết định thiết kế của ví dụ

- Đoạn mã dùng `InputStream.readNBytes(...)` của Java 11+, phù hợp Java 17. Việc đọc tối đa `MAX_ERROR_BYTES + 1` giúp phân biệt body bị cắt bởi **giới hạn ứng dụng** với body nhỏ; nó không khẳng định body gốc hoàn chỉnh.
- Stream được đóng trong `try-with-resources`. Việc dừng đọc sớm một response quá dài có thể khiến kết nối không được tái sử dụng tùy transport; đây là **đánh đổi hợp lý để bảo vệ bộ nhớ**, cần đo trong thực tế.
- Khi `Content-Type` là `text/html` hoặc thiếu, decoder **không đoán JSON từ bytes**. `409` vẫn được giữ là `409` dù gateway có gửi HTML.
- Ví dụ chỉ chấp nhận những media type đã nêu; nếu đối tác dùng loại `+json` khác, bổ sung cụ thể sau khi xác minh hợp đồng, không mở rộng mọi media type vô điều kiện.
- `"code"`/`"errorCode"` là giả định về extension của đối tác. **Problem Details chuẩn không bắt buộc có `code`**; khi không có, `remoteCode` để null và dùng status/`type` theo contract nếu đã xác nhận ổn định.
- Không dùng `detail`/`message` như mã phân loại, không lưu raw body vào exception. Nếu nghiệp vụ cần báo lỗi validation theo field, xây parser và DTO riêng có allowlist, redaction, giới hạn độ sâu/kích thước và kiểm thử dữ liệu lạ.
- Việc chỉ đọc một phần body rồi đóng nghĩa là **không thể chuyển nguyên `Response` đã tiêu thụ cho decoder khác** mà không dựng lại body. Ví dụ cố ý trả exception của chính nó, không delegate sau khi đã đọc.
- `methodKey.contains(...)` là cách minh họa để giới hạn mapping cho endpoint; trong hệ thống lớn, nên giữ một bảng mapping có test hoặc các decoder tách theo client để không phụ thuộc quá nhiều vào định dạng method key.

Không dùng chung một ErrorDecoder này cho tất cả API nếu chúng có bộ mã lỗi/semantics khác nhau. Với những hệ thống thanh toán, identity hoặc healthcare, việc phân biệt sai `404`, `409` hay `429` có thể gây hậu quả nghiệp vụ lớn.

## 7. Đăng ký decoder cho đúng Feign client

Spring Cloud OpenFeign cho phép cung cấp bean `ErrorDecoder` trong cấu hình riêng của một `@FeignClient`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import feign.codec.ErrorDecoder;
import org.springframework.context.annotation.Bean;

public class PartnerOrderFeignConfiguration {
    @Bean
    public ErrorDecoder partnerOrderErrorDecoder(ObjectMapper mapper) {
        return new PartnerOrderErrorDecoder(mapper);
    }
}
```

Với khai báo `@FeignClient(..., configuration = PartnerOrderFeignConfiguration.class)` ở trên, decoder được dùng trong context cấu hình tương ứng. Class này không bắt buộc phải đặt `@Configuration` nếu được khai báo qua `configuration`, nhưng cần kiểm tra cách Spring khởi tạo/đăng ký theo phiên bản đang dùng.

### Tránh tạo cấu hình toàn cục ngoài ý muốn

Một Feign client đối tác Order có thể coi `404` là “đơn không tồn tại”, trong khi một client Billing có thể coi `404` là “sai endpoint”. Nếu config của Order bị component scan như bean chung, policy lỗi có thể bị sử dụng nhầm.

Các nguyên tắc:

1. Đặt cấu hình Feign riêng **ngoài phạm vi component scan chung**, hoặc quản lý rõ ràng việc import/override.
2. Không tái sử dụng bean decoder của một đối tác cho mọi client chỉ để giảm số lớp.
3. Khi nhiều cấu hình cùng đặt `ErrorDecoder`, xác định **cấu hình nào thực sự có hiệu lực** trong context Feign.
4. Không thay thế exception decoder mặc định bằng logic trả `null` hoặc một exception không chứa HTTP status.

### Cấu hình timeout và logging là trách nhiệm khác

Ví dụ cấu hình Spring Cloud OpenFeign thường có nhóm property theo **client name**:

```yaml
integration:
  partner-orders:
    base-url: https://api.partner.example

spring:
  cloud:
    openfeign:
      client:
        config:
          partnerOrders:
            connectTimeout: 2000
            readTimeout: 5000
            loggerLevel: basic
```

Các giá trị timeout là **millisecond** trong cấu hình minh họa của các phiên bản Spring Cloud OpenFeign phổ biến; xác minh version cụ thể. `loggerLevel: basic` chủ yếu giúp quan sát request method/URL/status/thời gian, nhưng URI có thể chứa query nhạy cảm. Không bật log `FULL` vô điều kiện ở production vì có thể ghi cả headers/body/credential.

**Cấu hình timeout không phải chính sách retry.** Một kết nối timeout có thể xảy ra khi server đã xử lý POST; ErrorDecoder có thể không hề được gọi vì chưa có HTTP response.

## 8. Default ErrorDecoder, FeignException và cơ chế retry

Nếu không đăng ký ErrorDecoder tùy chỉnh, Feign cung cấp `ErrorDecoder.Default`. Với HTTP error response, mặc định thường tạo `FeignException` hoặc một exception dạng retryable trong những điều kiện như `Retry-After`. Tên class, khả năng đọc body và hành vi cụ thể phụ thuộc phiên bản Feign.

`FeignException` có thể cung cấp mã HTTP thông qua `status()`, request metadata và thông tin response tùy phiên bản; nhờ đó không cần luôn tự viết decoder để biết HTTP status. Tuy nhiên, khi cần map mã lỗi nghiệp vụ riêng và đảm bảo schema lỗi nhất quán, một decoder có cấu trúc giúp adapter dễ kiểm thử.

### 8.1. ErrorDecoder không phải Retryer

| Thành phần | Nhiệm vụ |
| --- | --- |
| `ErrorDecoder` | Biến một HTTP error response thành exception |
| `Retryer` của Feign | Xử lý việc thử lại khi gặp `RetryableException` theo chính sách |
| HTTP client/transport | Có thể có khôi phục kết nối hoặc retry nội bộ tùy cấu hình |
| Resilience4j / Spring Retry / service wrapper | Có thể thêm circuit breaker, retry, rate limiter, backoff |
| Tầng nghiệp vụ | Quyết định thao tác có thể phát lại an toàn, cần idempotency/đối soát hay không |

**Spring Cloud OpenFeign thường cung cấp `Retryer.NEVER_RETRY` mặc định**, khác với hành vi retry mặc định của Feign core trong một số trường hợp. Điều này có nghĩa khi thêm custom ErrorDecoder tạo `RetryableException` hoặc gắn retry policy mới, hành vi thực tế phải được test theo bean và property của dự án; đừng giả định Feign luôn retry `503` hoặc luôn không retry `IOException`.

Ví dụ chọn rõ chính sách không retry ở tầng Feign:

```java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class NoFeignRetryConfiguration {
    @Bean
    Retryer feignRetryer() {
        return Retryer.NEVER_RETRY;
    }
}
```

Ví dụ class trên là cấu hình có thể sử dụng **trong context Feign phù hợp**, không có nghĩa buộc phải tạo thêm một cấu hình mới trong dự án đang có `PartnerOrderFeignConfiguration`. Nếu dự án muốn retry tại tầng service, bảo đảm retry ở Feign/core/transport không âm thầm chồng thêm lượt thử.

### 8.2. `Retry-After` không phải lệnh retry mọi request

`Retry-After` có thể là:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

hoặc:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Giá trị thứ nhất là **số giây trì hoãn** (delta-seconds), giá trị thứ hai là **HTTP-date**. Parser ở tầng chính sách cần:

- Chấp nhận cả hai dạng mà hợp đồng cho phép; xử lý header thiếu hoặc sai cú pháp.
- Không chờ âm, vô hạn hoặc thời gian quá lớn; đặt một mức tối đa theo deadline.
- Xử lý sai lệch đồng hồ server/client khi dùng HTTP-date.
- Chỉ retry nếu method, body và nghiệp vụ cho phép; **`Retry-After` không làm POST thanh toán tự nhiên trở nên idempotent**.
- Phối hợp với rate limit, circuit breaker và backoff có jitter để không tạo thundering herd.

Decoder ví dụ giữ giá trị raw header, **không tự ngủ hoặc retry trong `decode`**. Đó là chủ ý: ErrorDecoder chỉ phân loại response, còn tầng có ngữ cảnh mới biết có nên gửi lại hay không.

### 8.3. Retry an toàn theo từng loại request

| Request | Lỗi | Nhận định về retry |
| --- | --- | --- |
| GET thuần đọc | `503`, reset, timeout | Có thể retry hữu hạn khi còn deadline và không vi phạm quota |
| HEAD | `429` | Tôn trọng `Retry-After` và budget |
| PUT cùng resource, cùng biểu diễn | Kết nối mất sau gửi | Về HTTP thường idempotent, nhưng kiểm tra `If-Match` và lost update |
| DELETE | `404` ở lần thử sau | Trạng thái có thể đã được xóa; quyết định theo hợp đồng, không mặc định lỗi vận hành |
| PATCH kiểu tăng số lượng/append | Timeout sau khi server nhận request | Không retry mù quáng vì phép biến đổi có thể không idempotent |
| POST tạo đơn/thanh toán | Timeout/reset sau gửi | **Trạng thái phía server chưa xác định**; cần idempotency key/đối soát |
| Request body từ stream chỉ đọc một lần | Bất kỳ retry có body | Không phát lại nếu không thể tái tạo bytes nhất quán |

**Khi mất response sau khi server đã commit, ErrorDecoder không giải quyết được vấn đề** vì client có thể chưa nhận một HTTP error response nào để decoder xử lý.

## 9. Mã lỗi trong body: parse có kiểm soát, không đánh mất status

Một số tình huống thực tế:

| Response đích trả về | Điều decoder nên làm |
| --- | --- |
| `409` + `application/problem+json`, extension `code` hợp lệ | Giữ `409`, map `CONFLICT`, lấy code đã được validate |
| `409` + JSON hợp lệ nhưng field code thiếu | Giữ `409`, `remoteCode=null`; không coi là JSON lỗi |
| `503` + `text/html` từ gateway | Giữ `503`, `UPSTREAM_UNAVAILABLE`, diagnostic `unexpected_error_media_type` |
| `429` + body rỗng, có `Retry-After` | Giữ `429`, raw header, diagnostic `empty_error_body` |
| `422` + JSON bị cắt dù HTTP response đã hoàn chỉnh | Giữ `422`, diagnostic `malformed_error_json` |
| `502` + error body lớn hàng MB | Không nạp vô hạn; giới hạn bytes và đánh dấu quá lớn |
| `401` + body chứa thông tin đăng nhập/secret | Không log raw body; trả exception an toàn |
| Không có HTTP status do TLS/timeout | **Không đi qua bảng mã HTTP này**; xử lý transport failure |

### Cẩn thận với `type`, `detail` và schema của Problem Details

Trong RFC 9457, `type` xác định loại vấn đề, `title` là mô tả ngắn, `detail` là giải thích và `instance` có thể định danh một sự kiện/vấn đề. Không giả định mọi server đều cung cấp `code`. Nếu đối tác dùng `type` làm mã ổn định, tạo một allowlist hoặc bảng ánh xạ URI type được công bố; không lấy bất kỳ URI `type` nào từ body để **tự động gọi qua mạng**.

HTTP status là dữ liệu quan trọng nhất để ra quyết định điều phối. Nếu body có `{"status":200}` nhưng HTTP status thực là `503`, vẫn phải giữ `503`. Có thể ghi metric cảnh báo `problem_status_mismatch` mà không cần ghi raw body.

### Error body có thể bị tiêu thụ một lần

Một số `feign.Response.Body` không repeatable. Sau khi `asInputStream()` đã đọc hoặc đóng, **không thể mặc định đọc lại** để tạo exception khác, log hoặc parse thêm schema. Vì vậy:

- Đọc **tối đa** một lần theo một chiến lược đã chọn.
- Nếu cần chuyển qua `ErrorDecoder.Default` sau khi đã đọc, phải dựng một `Response` mới có body snapshot phù hợp, ví dụ qua `response.toBuilder().body(bytes).build()` khi API/version hỗ trợ.
- Nếu body quá lớn hoặc đang stream, không cố “cache toàn bộ để giữ compatibility”; giới hạn bảo vệ tài nguyên phải ưu tiên.
- Không đọc body trong interceptor chỉ để log rồi để ErrorDecoder tự đọc lại nếu transport không buffer một cách an toàn.

Một ErrorDecoder tốt **không cần giữ nội dung lỗi thô** để phân loại; status, header đã allowlist và identifier hợp đồng thường đủ.

## 10. Xử lý exception ở tầng adapter và service

Lớp gọi không nên phụ thuộc vào thông điệp exception:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderLookupService {
    private final PartnerOrderClient client;

    public OrderLookupService(PartnerOrderClient client) {
        this.client = client;
    }

    public OrderDto getRequiredOrder(String id) {
        try {
            OrderDto order = client.findById(id);
            if (order == null) {
                throw new IllegalStateException(
                    "Partner returned success without order body");
            }
            return order;
        } catch (PartnerRemoteException ex) {
            switch (ex.kind()) {
                case ORDER_NOT_FOUND:
                    throw new OrderNotFoundException(id);
                case RATE_LIMITED:
                    throw new PartnerQuotaException(ex.retryAfter(), ex);
                case UPSTREAM_UNAVAILABLE:
                    throw new PartnerUnavailableException(ex);
                default:
                    throw new PartnerIntegrationException(
                        ex.httpStatus(), ex);
            }
        }
    }
}
```

`OrderNotFoundException`, `PartnerQuotaException`, `PartnerUnavailableException` và `PartnerIntegrationException` là các exception của ứng dụng; định nghĩa thêm theo kiến trúc dự án. Đoạn mã dùng `switch` với enum, không so sánh chuỗi từ đối tác.

**Đừng tạo vòng retry ngay trong catch chỉ vì gặp `UPSTREAM_UNAVAILABLE`.** Lớp service phải biết tổng deadline, backoff, idempotency, chính sách rate limit và liệu một thao tác trước đó đã được đối soát hay chưa. Đối với GET tìm kiếm, retry có thể hợp lý; với POST thanh toán, chưa chắc.

### Thế nào là lỗi có thể hiển thị cho người dùng?

Exception từ đối tác là dữ liệu **ngoài ranh giới tin cậy**. Khi trả lỗi từ API ứng dụng cho người dùng:

1. Dùng mã nghiệp vụ nội bộ ổn định (`ORDER_NOT_FOUND`, `PARTNER_UNAVAILABLE`).
2. Không lộ domain nội bộ, request URL có query nhạy cảm, token hay raw `detail` của đối tác.
3. Giữ correlation ID để hỗ trợ điều tra.
4. Mapping HTTP status của **API ứng dụng** là quyết định riêng; không mặc định trả cùng mã status của mọi đối tác.

Ví dụ đối tác trả `503` có thể khiến API ứng dụng trả lỗi tạm thời đã chuẩn hóa; không nên để raw HTML của gateway xuất hiện trước người dùng.

## 11. Kiểm thử ErrorDecoder trực tiếp

Kiểm thử đơn vị có thể dựng `feign.Response` giả, gọi thẳng `decode(...)` và kiểm tra exception. Ưu điểm: nhanh, độc lập mạng, kiểm tra chính xác parse giới hạn body.

### 11.1. Những case cần kiểm chứng

| Test input | Assert quan trọng |
| --- | --- |
| `404` cho `PartnerOrderClient#findById(...)` | `ORDER_NOT_FOUND` và `httpStatus=404` |
| `404` cho `create(...)` | `OTHER_HTTP_ERROR`, không tự map thành không có đơn |
| `409` + JSON `{"code":"ORDER_LOCKED"}` | `CONFLICT`, code được giữ |
| `409` + Problem Details thiếu `code` | `CONFLICT`, `remoteCode=null` |
| `422` + JSON hỏng | `VALIDATION`, diagnostic `malformed_error_json` |
| `429` + `Retry-After: 7` | `RATE_LIMITED`, raw header bằng `7` |
| `503` + HTML | `UPSTREAM_UNAVAILABLE`, diagnostic unexpected media type |
| `503` + body rỗng | Giữ `503`, `empty_error_body` |
| `502` + body vượt 16 KiB | Không đọc không giới hạn, `error_body_too_large` |
| Header `content-type` viết thường | Vẫn nhận ra JSON theo so sánh case-insensitive |
| Body chỉ đọc một lần | Không parse thêm lần nữa hoặc cố log raw body |
| JSON chứa code dài/ký tự lạ | `remoteCode=null`; không cho chuỗi không tin cậy vào metric |
| Body stream ném `IOException` | Có exception chứa status và cause; không mất nguyên nhân |

### 11.2. Ví dụ JUnit 5 kiểm tra 409 và JSON không hợp lệ

Ví dụ dưới đây dùng `feign.Response.builder()` để tạo response có body lặp lại được **trong test**. Trong production body có thể là một stream chỉ đọc một lần.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import feign.Response;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PartnerOrderErrorDecoderTest {
    private final PartnerOrderErrorDecoder decoder =
        new PartnerOrderErrorDecoder(new ObjectMapper());

    @Test
    void mapsConflictAndRemoteCode() {
        Response response = Response.builder()
            .status(409)
            .reason("Conflict")
            .headers(Map.of(
                "Content-Type", java.util.List.of("application/json")))
            .body("{\"code\":\"ORDER_LOCKED\"}",
                StandardCharsets.UTF_8)
            .build();

        Exception decoded = decoder.decode(
            "PartnerOrderClient#create(String,CreateOrderRequest)",
            response);

        assertInstanceOf(PartnerRemoteException.class, decoded);
        PartnerRemoteException error = (PartnerRemoteException) decoded;
        assertEquals(409, error.httpStatus());
        assertEquals(
            PartnerRemoteException.Kind.CONFLICT, error.kind());
        assertEquals("ORDER_LOCKED", error.remoteCode());
    }

    @Test
    void keepsHttpStatusWhenErrorJsonIsMalformed() {
        Response response = Response.builder()
            .status(503)
            .reason("Service Unavailable")
            .headers(Map.of(
                "Content-Type", java.util.List.of("application/json"),
                "Retry-After", java.util.List.of("5")))
            .body("{\"code\":", StandardCharsets.UTF_8)
            .build();

        PartnerRemoteException error = (PartnerRemoteException)
            decoder.decode("PartnerOrderClient#findById(String)", response);

        assertEquals(503, error.httpStatus());
        assertEquals(
            PartnerRemoteException.Kind.UPSTREAM_UNAVAILABLE,
            error.kind());
        assertEquals("malformed_error_json", error.diagnostic());
        assertEquals("5", error.retryAfter());
    }
}
```

Nếu Feign version cụ thể yêu cầu một `Request` trên `Response.builder()` khi một helper/decoder nội bộ sử dụng request metadata, hãy bổ sung request fixture an toàn. Đoạn test trên chỉ sử dụng status/headers/body của response nên không phụ thuộc vào request.

## 12. Kiểm thử tích hợp với Feign proxy và HTTP stub thật

Unit test decoder chưa kiểm chứng nó **đã được gắn vào đúng client**. Cần ít nhất một test đưa `@FeignClient` thật qua HTTP stub trên loopback để xác minh cấu hình Spring Cloud, đường đi của request, exception và hành vi retry.

Ví dụ test tích hợp dưới đây dùng `MockWebServer` và một Spring Boot test configuration tối giản. `@DynamicPropertySource` cung cấp URL cho Feign client tại lúc tạo context; server được start trước khi property được sử dụng.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(classes = PartnerOrderFeignIntegrationTest.TestApp.class)
class PartnerOrderFeignIntegrationTest {
    private static final MockWebServer server = new MockWebServer();

    static {
        try {
            server.start();
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableFeignClients(clients = PartnerOrderClient.class)
    static class TestApp {}

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "integration.partner-orders.base-url",
            () -> server.url("/").toString());
    }

    @org.springframework.beans.factory.annotation.Autowired
    PartnerOrderClient client;

    @AfterAll
    static void stop() throws IOException {
        server.shutdown();
    }

    @Test
    void mapsNotFoundFromTheActualFeignClient() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(404)
            .addHeader("Content-Type", "application/problem+json")
            .setBody("{\"title\":\"Not Found\",\"status\":404}"));

        PartnerRemoteException error = assertThrows(
            PartnerRemoteException.class,
            () -> client.findById("missing-42"));

        assertEquals(404, error.httpStatus());
        assertEquals(
            PartnerRemoteException.Kind.ORDER_NOT_FOUND,
            error.kind());

        RecordedRequest request = server.takeRequest(
            3, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals("/v1/orders/missing-42",
            request.getRequestUrl().encodedPath());
    }
}
```

Ví dụ giả định `PartnerOrderFeignConfiguration` đã khai báo decoder như phần 7 và dependency Feign/Spring Boot/Jackson tương thích. Trong test suite thực, bảo đảm các ca test sử dụng server riêng hoặc reset fixture và chạy không song song nếu cùng queue; không giả định số request toàn cục là một nếu các test chia sẻ server.

**Đừng nhầm** MockWebServer với mock Java interface: gọi `client.findById(...)` qua Feign thật kiểm tra việc áp dụng ErrorDecoder. Test transport khác (TLS/mTLS, proxy, HTTP client implementation, connect/read timeout) cần HTTPS stub hoặc staging tương ứng và không được thay bằng một mock chỉ trả exception thủ công.

### Ma trận test mạng bất thường

| HTTP stub / mạng tạo ra | Kỳ vọng |
| --- | --- |
| `GET 404` có Problem Details | Feign proxy ném đúng `ORDER_NOT_FOUND`, giữ status |
| `POST 409` có JSON code | Parse code, giữ `CONFLICT` và không để body lỗi trôi sang success DTO |
| `GET 429` có `Retry-After` | Exception giữ header; retry policy riêng có giới hạn |
| `GET 503` body HTML | Giữ `503`, diagnostic format; không phụ thuộc JSON |
| `GET 503` body rỗng | Vẫn có HTTP status để phân loại |
| `GET 200` nhưng JSON hỏng | **Không** đợi ErrorDecoder; kiểm thử success decoder/schema |
| Server chỉ gửi headers rồi ngắt body | Phân loại lỗi đọc/truyền tải; không tạo DTO thành công |
| DNS/connect/TLS thất bại | Không bịa `httpStatus=503`; exception transport |
| Timeout sau server xử lý POST | Không retry khi chưa có idempotency/đối soát |
| `PUT If-Match` trả `412` | Không bỏ precondition để retry |
| Body lỗi rất lớn/không hợp lệ | Không tràn heap; ghi diagnostic có giới hạn |
| Nhiều request đồng thời | Không dùng state mutable của response trên bean decoder dùng chung |
| Client có custom config, client khác không | ErrorDecoder không bị áp nhầm sang client khác |
| Bật circuit breaker hoặc Retryer | Kiểm tra tổng số HTTP requests thật, tránh nhân lượt thử |

## 13. Quan sát và bảo mật trong ErrorDecoder

ErrorDecoder thường thực thi ở thời điểm có nhiều thông tin nhạy cảm (request URL, headers, error body). Không nên log nguyên `Response` hoặc `Exception#getMessage()` của mọi thư viện bên dưới nếu thông điệp có thể chứa URL/token/payload.

Log an toàn có thể có:

```text
partner=partner-orders
client_method=PartnerOrderClient.findById
http_status=503
error_kind=UPSTREAM_UNAVAILABLE
remote_code=none
error_body_diagnostic=unexpected_error_media_type
retry_after_present=true
elapsed_ms=288
trace_id=<trace-id>
```

Chỉ log `remote_code` sau khi đã validate và chấp nhận nó thuộc tập identifier an toàn. Không ghi raw `Retry-After` làm metric label; có thể ghi cờ present/missing hoặc giá trị đã chuẩn hóa trong trace nội bộ khi phù hợp.

### Không ghi những dữ liệu nào?

- `Authorization`, `Cookie`, `Set-Cookie`, client secret, API key.
- URI query chứa PII, token hoặc dữ liệu giao dịch.
- `detail` của problem document, HTML gateway, raw JSON error body chưa redact.
- Chứng chỉ khóa riêng/mTLS credential hoặc thông điệp lỗi TLS chứa thông tin nhạy cảm.
- Giá trị `X-User-Id`, order ID hoặc arbitrary text làm metric label có cardinality cao.

Nếu cần chụp payload để điều tra, thực hiện **trong cơ chế có kiểm soát dữ liệu**: giới hạn bytes, redaction, quyền truy cập, thời hạn lưu giữ, audit và phê duyệt phù hợp. Việc này không nên là hành vi mặc định của `ErrorDecoder`.

### Thread safety và đối tượng ErrorDecoder

Bean ErrorDecoder thường được tái sử dụng cho nhiều request đồng thời. Hãy giữ decoder **stateless** hoặc chỉ chứa dependency thread-safe. `ObjectMapper` của Jackson được cấu hình hoàn chỉnh trước khi dùng chung thường hỗ trợ đọc đồng thời; **không sửa cấu hình mapper trong lúc xử lý request**.

Không lưu `lastResponse`, `lastErrorCode` hay `retryAfter` trong field mutable của decoder, vì chúng có thể bị ghi đè giữa hai request và làm rò thông tin tenant.

## 14. Các lỗi thiết kế phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Map mọi `404` thành `Optional.empty()` | Che giấu route sai hoặc lỗi quyền | Map theo endpoint và contract cụ thể |
| Dùng `response.body().toString()` để parse | Không phải JSON body thực; có thể chỉ là mô tả object | Đọc `asInputStream()` an toàn và có giới hạn |
| Đọc body hai lần | Lỗi stream một lần/thiếu dữ liệu | Đọc một lần hoặc dựng snapshot có kiểm soát |
| Ghi raw error body vào exception/log | Lộ secret, tăng dữ liệu và memory | Chuẩn hóa status/kind/remote code đã validate |
| Chỉ parse body, bỏ qua HTTP status | `503` với HTML biến thành lỗi JSON chung | Status trước, parse body sau |
| Coi JSON `status` là HTTP status thực | Tin dữ liệu body không chắc đúng | Dùng `response.status()` |
| Parse mọi `application/*+json` như cùng một schema | Nhầm Problem Details với custom error | Allowlist media type và schema cụ thể |
| Xem lỗi `200` JSON hỏng là nhiệm vụ ErrorDecoder | Lỗi success decoder không được phân loại | Xử lý validation/decoder nhánh thành công riêng |
| Return `RetryableException` cho mọi `5xx` | Có thể lặp POST có side effect | Retry phải xét idempotency, replay body và deadline |
| Cho rằng `Retry-After` buộc phải retry | Vi phạm ngữ nghĩa POST, chờ vượt deadline | Parse giới hạn và chỉ thử lại khi an toàn |
| Quên cấu hình per-client, để bean global | Client khác nhận mapping lỗi sai | Cô lập `@FeignClient(configuration=...)` |
| Bật logging FULL khi debug production | Log token, cookie, raw body | Logging hạn chế, redaction và trace metadata |
| Chỉ unit test decoder mà không test proxy | Decoder không được wire đúng nhưng test vẫn xanh | Test Feign proxy với HTTP stub thật |
| Không xác định Feign Retryer hiện hành | SDK và service retry chồng tầng | Explicit policy và đo số request thật |

## 15. Bài tập suy luận

**Tình huống A.** `GET /orders/42` trả `404` với body rỗng. Có nên coi là JSON parse error?

**Đáp án:** Không. Status `404` vẫn đầy đủ để phân loại theo hợp đồng. Nếu endpoint quy định đây là not-found, decoder có thể trả `ORDER_NOT_FOUND`; body rỗng chỉ là metadata chẩn đoán.

**Tình huống B.** `POST /payments` trả `503` và `Retry-After: 5`, nhưng client không biết request đã được server xử lý chưa. Có nên trả `RetryableException` và để Feign retry ngay?

**Đáp án:** Không mặc định. `503`/`Retry-After` báo lỗi tạm thời và gợi ý thời điểm thử lại, nhưng không chứng minh giao dịch trước chưa tạo. Chỉ retry khi có idempotency key/đối soát và chính sách hợp lệ.

**Tình huống C.** `GET` trả `200 OK`, `Content-Type: application/json` nhưng body chỉ là `{"id":`. ErrorDecoder có được gọi không?

**Đáp án:** Thông thường không; status thuộc nhánh thành công. Decoder JSON hoặc bước kiểm tra response sẽ báo lỗi. Không trộn lỗi này vào `REMOTE_HTTP_ERROR`.

**Tình huống D.** `GET` gặp TLS certificate không tin cậy. Có HTTP status để log không?

**Đáp án:** Thông thường không có HTTP response hoàn chỉnh. Log loại `TLS_HANDSHAKE_FAILURE` và cause; không bịa `503`. Không tắt certificate/hostname validation để tránh lỗi.

**Tình huống E.** Response `409` mang `application/problem+json` với `detail` bằng tiếng Anh; tuần sau server đổi sang tiếng Việt. Có nên dựa vào câu chữ để map nghiệp vụ?

**Đáp án:** Không. Dùng HTTP status và identifier được công bố ổn định (`type`/extension `code`) nếu có. `title/detail` là văn bản mô tả có thể đổi.

**Tình huống F.** ErrorDecoder đọc 5 MB để ghi debug, rồi gọi `new ErrorDecoder.Default().decode(methodKey,response)`. Có nguy cơ gì?

**Đáp án:** Vừa có nguy cơ dùng bộ nhớ quá mức, vừa khiến body stream bị tiêu thụ trước khi decoder mặc định đọc. Chỉ đọc có giới hạn; nếu cần delegate, xây response snapshot tương thích thay vì đưa stream đã cạn.

**Tình huống G.** Client A `404` nghĩa là “không tìm thấy”, client B `404` nghĩa là “endpoint sai”. Một decoder chung map cả hai thành `Optional.empty()`. Sửa thế nào?

**Đáp án:** Dùng ErrorDecoder riêng hoặc mapping theo client/method contract, giữ status trong exception. Không để handler chung che giấu lỗi của client B.

## 16. Checklist trước khi triển khai

- [ ] Đã phân biệt **HTTP error response**, **transport failure** và **success response decode/schema error**.
- [ ] `ErrorDecoder.decode(methodKey,response)` giữ HTTP status thực và không tự biến mọi lỗi thành exception chung.
- [ ] Mapping `404`/`409`/`412`/`422`/`429`/`503` dựa trên hợp đồng endpoint, không chỉ status toàn cục.
- [ ] Error body được đọc một lần, giới hạn dung lượng, đóng stream và không ghi nguyên văn vào log/exception.
- [ ] Hỗ trợ body rỗng, HTML gateway, `application/problem+json` và JSON sai cú pháp mà không làm mất status.
- [ ] Chỉ chấp nhận mã lỗi/Problem Details type trong schema và allowlist đã được công bố.
- [ ] `Retry-After` được giữ/parse có giới hạn và phân biệt số giây với HTTP-date.
- [ ] Không retry POST/PATCH có side effect chỉ vì status `5xx` hoặc Feign trả `RetryableException`.
- [ ] Retry policy xác định rõ ở Feign `Retryer`, transport và tầng ứng dụng; có ngân sách thời gian và số lần thử.
- [ ] Idempotency key và trạng thái giao dịch được đối soát khi request có thể đã được server xử lý trước timeout.
- [ ] Decoder được đăng ký **đúng Feign client**; không bị component scan làm áp chính sách sai sang client khác.
- [ ] ErrorDecoder thread-safe, không giữ response/remote error trong field mutable dùng chung.
- [ ] Metric/log/trace giữ method/status/loại lỗi/correlation ID an toàn, không chứa token, cookie, PII hoặc raw payload.
- [ ] Có unit test decoder cho status, media type, body giới hạn và header; có integration test proxy qua HTTP stub.
- [ ] Đã kiểm thử timeout, TLS, proxy, connection reset và response `2xx` lỗi JSON bằng transport/decoder tương ứng.

**Ghi nhớ:** **`ErrorDecoder` biến một HTTP error response thành lỗi có cấu trúc của ứng dụng; nó không thay thế parser của response thành công và không xử lý mọi lỗi DNS/TLS/timeout.** Khi thiết kế, hãy giữ **HTTP status → phân loại theo hợp đồng → parse error body có giới hạn → metadata retry an toàn**, rồi để tầng có ngữ cảnh nghiệp vụ quyết định có được gửi lại request hay không. Đó là ranh giới giúp Spring Cloud OpenFeign xử lý lỗi dịch vụ đích rõ ràng, có thể quan sát và tránh tạo giao dịch trùng.
