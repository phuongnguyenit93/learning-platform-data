# Ánh xạ mã trạng thái, error body và exception phía ứng dụng

## Mục tiêu học tập

Khi một Spring Boot service gọi HTTP API bên ngoài, phản hồi lỗi không dừng ở mã `404` hay `503`. Client phải đọc status, kiểm tra body, hiểu mã lỗi nghiệp vụ, phân biệt lỗi mạng với lỗi giao thức, rồi chuyển chúng thành exception và HTTP response phù hợp với **hợp đồng của chính ứng dụng**. Ánh xạ sai có thể khiến API trả “không tìm thấy” khi dependency đang hỏng, tự động retry một thao tác thanh toán không an toàn, tiết lộ thông tin nội bộ của đối tác, hoặc ghi database trước khi phát hiện yêu cầu thực ra đã thất bại.

Bài này thuộc chương **HTTP client và dịch vụ ngoài** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu là thiết kế kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit 5, Spring TestContext, HTTP test server, Testcontainers, fixture và cô lập dữ liệu để bộ test ổn định trong CI.

Sau bài học, bạn có thể:

- Phân biệt **HTTP status**, **error body**, **transport exception**, **exception nghiệp vụ** và **response HTTP của ứng dụng**.
- Định nghĩa bảng ánh xạ dựa trên **ngữ nghĩa** của từng endpoint, thay vì sao chép mọi status upstream sang downstream.
- Hiểu cách Spring `RestClient`, `RestTemplate` và `WebClient` xử lý response lỗi; phân biệt 4xx/5xx với timeout, DNS và lỗi kết nối.
- Xử lý error body thiếu, sai JSON, sai schema, quá lớn hoặc chứa thông tin nhạy cảm.
- Viết integration test cho request đi qua controller → service → HTTP client → mock server chạy socket thật, dùng WireMock và MockMvc.
- Kiểm tác động đối với transaction/database, retry, idempotency, circuit breaker và event khi dependency lỗi.

## 1. Năm lớp thông tin trong một lời gọi HTTP lỗi

Giả sử ứng dụng thương mại điện tử cung cấp endpoint:

~~~http
GET /api/catalog/SKU-123/availability
~~~

Controller gọi dịch vụ tồn kho của đối tác:

~~~http
GET /v1/stock/SKU-123 HTTP/1.1
Host: inventory-partner.example
Accept: application/json
~~~

Đối tác có thể trả:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "Item SKU-123 does not exist",
  "requestId": "partner-req-83f2"
}
~~~

Có **năm lớp** cần xem xét:

| Lớp | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- |
| HTTP status của upstream | `404 Not Found` | Status có ý nghĩa gì **theo hợp đồng của đối tác**? |
| Error body của upstream | `{"code":"SKU_NOT_FOUND"}` | Body parse được không, code có khớp status không? |
| Exception của adapter | `CatalogItemNotFoundException` | Ứng dụng đã chuyển lỗi từ hệ thống ngoài sang khái niệm nội bộ đúng chưa? |
| Quyết định nghiệp vụ | Không tạo đơn hàng cho SKU thiếu | Dữ liệu, event, side effect có bị thay đổi sai không? |
| HTTP response của ứng dụng | `404` cùng `application/problem+json` | Client của ứng dụng có nhận đúng contract ổn định, an toàn không? |

Một upstream `404` **không tự động** có nghĩa downstream phải trả `404`. Nếu upstream gọi một đường dẫn bị lỗi do ứng dụng cấu hình sai, đó là sự cố tích hợp, không phải “SKU không tồn tại”. Ngược lại, upstream `404` với mã nghiệp vụ `SKU_NOT_FOUND` đã được định nghĩa có thể ánh xạ thành downstream `404`.

### Sơ đồ luồng lỗi

~~~mermaid
sequenceDiagram
    participant U as Client của ứng dụng
    participant C as Controller
    participant S as Service
    participant A as HTTP Adapter
    participant P as Partner API
    U->>C: GET /api/catalog/SKU-123/availability
    C->>S: getAvailability(SKU-123)
    S->>A: fetch(SKU-123)
    A->>P: GET /v1/stock/SKU-123
    P-->>A: 404 + {"code":"SKU_NOT_FOUND"}
    A->>A: Kiểm status + parse body an toàn
    A-->>S: CatalogItemNotFoundException
    S-->>C: Lan truyền ngoại lệ nghiệp vụ
    C-->>U: 404 + ProblemDetail (mã public)
~~~

Lớp adapter là nơi diễn dịch **hợp đồng bên ngoài**; tầng service quyết định hệ quả nghiệp vụ; lớp web chuyển exception **nội bộ** thành contract công khai. Chia rõ ba trách nhiệm này giúp test có điểm quan sát cụ thể.

## 2. Phân biệt các nhóm lỗi

### 2.1. HTTP 4xx: request sai hay tài nguyên nghiệp vụ không có?

Status 4xx của upstream thường phản ánh request **gửi tới upstream**, nhưng chưa kết luận client của **ứng dụng** có lỗi.

Ví dụ:

- `400` từ đối tác vì adapter gửi sai định dạng là lỗi tích hợp nội bộ. Client downstream đã gửi request hợp lệ; trả nguyên `400` sẽ quy trách nhiệm sai.
- `401`/`403` từ đối tác do API key hết hạn hoặc scope của credential service sai thường là lỗi cấu hình/phân quyền giữa các service; không nên biến thành `401`/`403` của người dùng cuối.
- `404 + SKU_NOT_FOUND` là tình huống nghiệp vụ dự kiến; có thể dịch thành `404` của ứng dụng nếu SKU đó thuộc tài nguyên người dùng đang tìm.
- `409` do đối tác từ chối giữ tồn kho vì có thao tác tranh chấp có thể trở thành `409` của ứng dụng nếu cùng một ngữ nghĩa conflict.
- `422` chỉ nên tiếp tục thành `422` nếu ứng dụng cũng công bố ràng buộc tương ứng; nếu adapter gửi dữ liệu sai schema, đó là lỗi tích hợp.
- `429` từ đối tác thể hiện quota của dependency. Nó **không có nghĩa** client downstream đã vượt rate limit do ứng dụng quản lý.

### 2.2. HTTP 5xx: dependency đã có phản hồi lỗi

Một upstream `500`, `502` hoặc `503` có nghĩa client đã nhận HTTP response cho lời gọi đó, nhưng dependency hoặc hạ tầng của nó không xử lý thành công. Đây khác với không kết nối được hoặc read timeout.

Tùy hợp đồng downstream, ứng dụng có thể trả:

- `502 Bad Gateway` khi nhận response không đúng hoặc lỗi từ upstream mà ứng dụng đang đóng vai trò gateway.
- `503 Service Unavailable` khi tính năng tạm không khả dụng vì dependency.
- `504 Gateway Timeout` khi request tới dependency hết thời gian chờ, kể cả một số trường hợp upstream trả `504` có ngữ nghĩa timeout phù hợp.
- Một response dự phòng đã công bố, **chỉ** khi dữ liệu fallback được phép sử dụng và không che lỗi nguy hiểm.

Không có bảng ánh xạ “mọi 5xx đều thành cùng một mã” cho mọi hệ thống. Điều quan trọng là chọn bảng, kiểm đúng bảng và giữ contract ổn định.

### 2.3. Lỗi không có HTTP status

Với connection refused, DNS lookup failure, TLS handshake failure, connect timeout hoặc read timeout, ứng dụng có thể **chưa nhận được HTTP status hay error body nào**. Không giả lập một HTTP 500 của đối tác để biểu diễn các lỗi đó.

Trong Spring synchronous HTTP client, chúng thường được bọc trong `ResourceAccessException`/`RestClientException` hoặc exception của request factory. Trong WebClient, lỗi có thể đi qua `WebClientRequestException`. Cần kiểm nguyên nhân gốc khi muốn phân biệt timeout với connection failure, không dựa hoàn toàn vào câu chữ exception.

| Tình huống | Có HTTP response từ upstream? | Loại kết quả tại adapter |
| --- | --- | --- |
| `404` với error JSON hợp lệ | Có | Lỗi nghiệp vụ đã được quy ước |
| `503` với `Retry-After` | Có | Dependency tạm không khả dụng |
| `200` nhưng body sai JSON/schema | Có | Upstream protocol/contract violation |
| Read timeout trước khi nhận đầy đủ response | Có thể không có response dùng được | Transport timeout |
| DNS không phân giải | Không | Transport/connectivity failure |
| TLS lỗi chứng chỉ | Không có HTTP response hợp lệ | Transport/security configuration failure |
| Client bị ngắt hoặc cancel khi đang đọc | Không nhất thiết | Cancellation/I/O error tùy client |
| Lỗi serialize request trước khi gửi | Không | Client-side integration failure |

## 3. Một bảng ánh xạ minh họa có chủ đích

Giả sử partner inventory định nghĩa:

- `GET /v1/stock/{sku}` trả `200` với `{"sku":"SKU-123","available":5}`.
- `404` với `code=SKU_NOT_FOUND` nghĩa là SKU không tồn tại trong catalog của đối tác.
- `409` với `code=STOCK_CONFLICT` nghĩa là dữ liệu tồn kho đang xung đột.
- `429` nghĩa là partner đang giới hạn request.
- `500–599` là lỗi hạ tầng của partner.
- Body của error theo JSON `code`, `message`, `requestId`; body có thể không tồn tại khi hạ tầng gặp sự cố.

Hợp đồng public của ứng dụng trả lỗi theo `ProblemDetail` với trường `code` riêng:

| Đầu vào từ dependency | Exception nội bộ | Response của ứng dụng | Lý do |
| --- | --- | --- | --- |
| `200` + payload hợp lệ | Không | `200` + availability JSON | Thành công |
| `404` + `SKU_NOT_FOUND` | `CatalogItemNotFoundException` | `404` / `CATALOG_ITEM_NOT_FOUND` | Cùng ý nghĩa “SKU không có” |
| `409` + `STOCK_CONFLICT` | `InventoryConflictException` | `409` / `INVENTORY_CONFLICT` | Conflict nghiệp vụ công khai |
| `429` | `PartnerUnavailableException` | `503` / `INVENTORY_TEMPORARILY_UNAVAILABLE` | Quota upstream, không phải quota của client |
| `500`, `502`, `503` | `PartnerUnavailableException` | `503` / `INVENTORY_TEMPORARILY_UNAVAILABLE` | Dependency đang lỗi |
| `504` của upstream | `PartnerTimeoutException` | `504` / `INVENTORY_TIMEOUT` | Timeout trong chuỗi dependency |
| Connection refused, DNS, handshake failure | `PartnerUnavailableException` | `503` / `INVENTORY_TEMPORARILY_UNAVAILABLE` | Không có HTTP status upstream |
| Connect/read timeout | `PartnerTimeoutException` | `504` / `INVENTORY_TIMEOUT` | Hết thời gian chờ |
| `200` nhưng payload sai/thiếu trường | `UpstreamProtocolException` | `502` / `INVENTORY_UPSTREAM_INVALID_RESPONSE` | Trái success contract |
| `204` bất ngờ, `3xx` không xử lý, `404` sai code/body, `400` hoặc `401` bất ngờ | `UpstreamProtocolException` | `502` / `INVENTORY_UPSTREAM_INVALID_RESPONSE` | Không phù hợp giao thức/semantics đã công bố |

Đây là **hợp đồng ví dụ của ứng dụng**, không phải yêu cầu của HTTP hoặc Spring. Với endpoint khác, có thể giữ nguyên trạng thái upstream, chọn `502` thay `503` hoặc bổ sung retry/fallback. Quan trọng là **status và error code phải cùng được đối chiếu**, không dựa vào một thuộc tính đơn lẻ.

### Quy tắc ánh xạ cốt lõi

~~~mermaid
flowchart TD
    A["Gọi dependency"] --> B{"Có HTTP response?"}
    B -->|Không| C{"Timeout?"}
    C -->|Có| D["PartnerTimeoutException → 504"]
    C -->|Không| E["PartnerUnavailableException → 503"]
    B -->|Có| F{"Status và body phù hợp success contract?"}
    F -->|Có| G["Trả dữ liệu thành công"]
    F -->|Không| H{"HTTP status?"}
    H -->|404 + SKU_NOT_FOUND| I["Domain not found → 404"]
    H -->|409 + STOCK_CONFLICT| J["Domain conflict → 409"]
    H -->|429 hoặc 5xx tạm thời| K["Dependency unavailable → 503"]
    H -->|504 timeout upstream| D
    H -->|Khác / body không hợp lệ| L["Protocol failure → 502"]
~~~

Với các mã lỗi được công bố, **status và code cần khớp một cặp hợp lệ**. Ví dụ `500` chứa `"code":"SKU_NOT_FOUND"` không được biến thành `404` vì body có một chuỗi trông quen; status cho biết lời gọi thực tế đã thất bại theo cách khác.

## 4. Thiết kế error body an toàn và có thể mở rộng

Một đối tác có thể dùng JSON tùy biến, RFC 9457 Problem Details, HTML từ reverse proxy, trang lỗi WAF hoặc body rỗng. Client phải chịu được các hình dạng này.

### Ví dụ error body của partner

~~~json
{
  "code": "SKU_NOT_FOUND",
  "message": "Inventory item is missing",
  "requestId": "p-63a19"
}
~~~

### Ví dụ public ProblemDetail của ứng dụng

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Không tìm thấy sản phẩm được yêu cầu",
  "code": "CATALOG_ITEM_NOT_FOUND"
}
~~~

`ProblemDetail` là kiểu dữ liệu Spring dùng để mô tả lỗi HTTP theo mô hình Problem Details; API có thể thêm `type` URI ổn định, `instance` hoặc correlation ID. Ở ví dụ, `code` là extension field do **ứng dụng** công bố, không phải mã lỗi bên thứ ba.

**Không sao chép nguyên error body upstream xuống client downstream.** Message bên ngoài có thể chứa nội dung nhạy cảm (đường dẫn nội bộ, thông tin stack trace, token bị echo), HTML, text không an toàn hoặc chi tiết không phù hợp với ngôn ngữ/contract public.

### Kiểm tra error body theo thứ tự

1. **Mã HTTP:** Đánh giá nhóm status trước, xác định các cặp status/code hợp lệ.
2. **Giới hạn kích thước:** Không đọc error response hàng MB vào heap; đặt giới hạn body phục vụ mapping và logging.
3. **Định dạng:** Parse JSON có xử lý ngoại lệ; không tin body luôn có `Content-Type: application/json` chính xác.
4. **Schema:** Kiểm key `code` có kiểu string, không trống, thuộc tập giá trị đã công bố.
5. **Ngữ nghĩa:** Chỉ map lỗi nghiệp vụ khi **cả** status và code khớp.
6. **Thông tin công khai:** Trả message và code đã chuẩn hóa của ứng dụng; nếu thiếu dữ liệu, dùng lỗi gateway/dependency phù hợp.
7. **Quan sát nội bộ:** Ghi status, error code đã whitelist, latency và request/correlation ID được xác minh/giới hạn; redact credential và payload nhạy cảm.

Nếu body không parse được, không tự động xem như thành công, cũng không gán nghĩa “không tìm thấy” từ `404` chưa đủ thông tin. Một fallback ổn định như `502 INVENTORY_UPSTREAM_INVALID_RESPONSE` giúp client nhận biết đây là lỗi dependency/contract.

## 5. Spring HTTP clients và cách chúng báo lỗi

| Client | Thành công | Response HTTP 4xx/5xx | Lỗi kết nối/timeout |
| --- | --- | --- | --- |
| `RestClient` (Spring Framework 6.1+) | `retrieve().body(...)` hoặc `toEntity(...)` | Mặc định xử lý status lỗi bằng exception; tùy chỉnh bằng `onStatus(...)` | Thường qua `ResourceAccessException` hoặc `RestClientException` |
| `RestTemplate` | `getForObject(...)`, `exchange(...)` | Default `ResponseErrorHandler` ném `HttpClientErrorException` / `HttpServerErrorException` theo status | `ResourceAccessException` |
| `WebClient` | `retrieve().bodyToMono(...)` | Mặc định `WebClientResponseException` cho 4xx/5xx; tùy chỉnh `onStatus(...)`/`exchangeToMono(...)` | `WebClientRequestException` hoặc timeout exception của reactive stack |
| Spring Cloud OpenFeign | Interface HTTP client | Thường qua `FeignException`, `ErrorDecoder` tùy cấu hình | Retryer/transport-specific exceptions |

Tên exception cụ thể phụ thuộc phiên bản framework và underlying request factory, nên cần **test behavior cuối cùng** thay vì trói assertion vào message hoặc tên implementation class không thuộc hợp đồng.

### Điểm dễ nhầm với WebClient

`retrieve()` thường chuyển error status thành `WebClientResponseException` nếu không có handler. Ngược lại, `exchangeToMono(...)` cho phép tự xử lý status/body; nếu nhánh lỗi không phát exception/response đúng, ứng dụng có thể im lặng coi lỗi thành success. Với reactive client, phải tiêu thụ hoặc giải phóng body theo API phù hợp để tránh leak connection/data buffer.

### Tránh che lỗi bằng handler rộng

Bắt `Exception` quanh toàn bộ service rồi trả về `null`/empty list rất dễ biến dependency failure thành “không có dữ liệu”. Chỉ chuyển đổi những lỗi **đã xác định**, giữ log/correlation phù hợp, và cho phép lỗi lập trình không dự đoán được đi qua cơ chế xử lý riêng.

## 6. Ví dụ cấu hình RestClient với timeout hữu hạn

Các đoạn mã từ đây minh họa Spring Boot 3.2+, Spring Framework 6.1+ và Java 17+. Ứng dụng thật cần thêm dependency, khai báo package, cấu hình security và tên bean phù hợp.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(Environment environment) {
        var requestFactory = new SimpleClientHttpRequestFactory();

        // Ví dụ: timeout hữu hạn để không giữ thread vô thời hạn.
        requestFactory.setConnectTimeout(1_000);
        requestFactory.setReadTimeout(1_500);

        return RestClient.builder()
                .baseUrl(environment.getRequiredProperty(
                        "app.inventory.base-url"))
                .requestFactory(requestFactory)
                .build();
    }
}
~~~

Property cấu hình ứng dụng:

~~~yaml
app:
  inventory:
    base-url: https://inventory-partner.example
~~~

Timeout phải được lựa chọn theo SLO, loại client, số lần retry và tổng deadline của request vào ứng dụng. `connectTimeout` giới hạn giai đoạn thiết lập kết nối TCP; `readTimeout` kiểm chờ đọc dữ liệu ở request factory này. Với client/pool/HTTP2 khác, tên và phạm vi timeout có thể thay đổi. Không coi hai thông số này là deadline toàn bộ một chuỗi nhiều attempt.

**Lưu ý:** Trong integration test, giá trị `app.inventory.base-url` phải trỏ tới **HTTP test server trên máy/container test**, không gọi dịch vụ production hay môi trường dùng chung.

## 7. Tạo exception ứng dụng độc lập với HTTP client

Tầng service/controller không cần biết `HttpClientErrorException` hay `WebClientResponseException` của từng thư viện. Định nghĩa các lỗi thể hiện ý nghĩa của ứng dụng:

~~~java
class CatalogItemNotFoundException extends RuntimeException {}

class InventoryConflictException extends RuntimeException {}

class PartnerUnavailableException extends RuntimeException {
    PartnerUnavailableException() {}
    PartnerUnavailableException(Throwable cause) {
        super(cause);
    }
}

class PartnerTimeoutException extends RuntimeException {
    PartnerTimeoutException() {}
    PartnerTimeoutException(Throwable cause) {
        super(cause);
    }
}

class UpstreamProtocolException extends RuntimeException {
    UpstreamProtocolException() {}
    UpstreamProtocolException(Throwable cause) {
        super(cause);
    }
}
~~~

Lớp `PartnerUnavailableException` thể hiện **không thể phụ thuộc vào partner ở thời điểm này**, không mặc định khẳng định partner đã trả `503`. Nguyên nhân có thể là HTTP 503, 429, connection refused hoặc DNS.

Không đưa nguyên văn body upstream vào `exception.getMessage()` rồi gửi thẳng ra client. Nếu cần lưu status/partner code phục vụ metrics, dùng field có kiểu và giá trị đã kiểm tra, giới hạn dữ liệu, tránh log response thô. Với service có nhiều đối tác, có thể định nghĩa loại lỗi chung và adapter-specific metadata, nhưng public API vẫn nên dùng mã lỗi thuộc domain.

## 8. Implement RestClient adapter: đọc status và body đúng cách

Contract thành công của partner:

~~~json
{"sku":"SKU-123","available":5}
~~~

Adapter cần kiểm:

- Body khác null, JSON parse được.
- `sku` trong body khớp SKU đã yêu cầu.
- `available` là số nguyên không âm; không để kiểu `int` primitive che trường vắng mặt bằng giá trị mặc định `0`.
- Status hợp lệ cho success contract (ví dụ `200`, không tự coi `204` là success có sẵn dữ liệu).
- Những error response cần parse có giới hạn byte và fallback.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.InputStream;
import java.io.IOException;
import java.net.SocketTimeoutException;
import java.net.http.HttpTimeoutException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

record PartnerAvailability(String sku, Integer available) {}
record InventoryAvailability(String sku, int available) {}
record PartnerError(String code) {}

@Service
class PartnerInventoryClient {
    private static final int ERROR_BODY_LIMIT = 8 * 1024;

    private final RestClient http;
    private final ObjectMapper json;

    PartnerInventoryClient(
            @Qualifier("inventoryRestClient") RestClient http,
            ObjectMapper json) {
        this.http = http;
        this.json = json;
    }

    InventoryAvailability getAvailability(String sku) {
        try {
            PartnerAvailability payload = http.get()
                    .uri("/v1/stock/{sku}", sku)
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .onStatus(
                        status -> status.value() >= 300,
                        (request, response) -> {
                            int status =
                                    response.getStatusCode().value();
                            PartnerError error =
                                    readErrorSafely(response.getBody());

                            if (status == 404
                                    && "SKU_NOT_FOUND".equals(error.code())) {
                                throw new CatalogItemNotFoundException();
                            }
                            if (status == 409
                                    && "STOCK_CONFLICT".equals(error.code())) {
                                throw new InventoryConflictException();
                            }
                            if (status == 504) {
                                throw new PartnerTimeoutException();
                            }
                            if (status == 429 ||
                                    (status >= 500 && status <= 599)) {
                                throw new PartnerUnavailableException();
                            }
                            // Không biết code hoặc tổ hợp status/code:
                            throw new UpstreamProtocolException();
                        })
                    .body(PartnerAvailability.class);

            if (payload == null
                    || payload.sku() == null
                    || !sku.equals(payload.sku())
                    || payload.available() == null
                    || payload.available() < 0) {
                throw new UpstreamProtocolException();
            }

            return new InventoryAvailability(
                    payload.sku(), payload.available());

        } catch (ResourceAccessException e) {
            if (causedByTimeout(e)) {
                throw new PartnerTimeoutException(e);
            }
            throw new PartnerUnavailableException(e);

        } catch (RestClientException e) {
            // Ví dụ: body 200 không deserialize được.
            throw new UpstreamProtocolException(e);
        }
    }

    private PartnerError readErrorSafely(InputStream body) {
        if (body == null) {
            return new PartnerError(null);
        }

        try {
            byte[] raw = body.readNBytes(ERROR_BODY_LIMIT + 1);
            if (raw.length > ERROR_BODY_LIMIT) {
                return new PartnerError(null);
            }

            JsonNode root = json.readTree(raw);
            if (root == null || !root.isObject()) {
                return new PartnerError(null);
            }

            JsonNode code = root.path("code");
            if (!code.isTextual()
                    || code.textValue().length() > 80) {
                return new PartnerError(null);
            }

            return new PartnerError(code.textValue());

        } catch (IOException | RuntimeException ignored) {
            // Lỗi parse/body: không đưa dữ liệu raw ra public API.
            return new PartnerError(null);
        }
    }

    private static boolean causedByTimeout(Throwable error) {
        Throwable current = error;
        while (current != null) {
            if (current instanceof SocketTimeoutException
                    || current instanceof HttpTimeoutException) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }
}
~~~

**Giới hạn của ví dụ:** Đây là adapter minh họa dành cho hợp đồng `GET` đơn giản. Trường hợp HTTP client tự follow redirect, status `3xx` có thể không đến `onStatus`; chính sách redirect cần được cấu hình và test riêng, nhất là khi gọi URL chứa credential. Các request factory khác nhau có thể bọc timeout khác nhau. Nếu framework/client phát exception kiểu khác trước khi vào `onStatus`, kiểm và bổ sung normalization theo runtime đang dùng.

### Vì sao dùng onStatus?

`retrieve()` mặc định có thể ném exception HTTP khi gặp 4xx/5xx; `onStatus` cho phép **quyết định rõ ràng** dựa vào status và error body. Điều này đặc biệt hữu ích khi:

- `404` với code đã biết là kết quả nghiệp vụ dự kiến.
- `404` không có body hợp lệ phải là protocol failure.
- `429` là quota upstream, cần phản hồi dependency unavailable.
- `500` không bao giờ được chuyển thành `404` chỉ vì body có chữ “not found”.

Nếu error body vượt giới hạn hoặc sai JSON, adapter vẫn trả một exception có thể dự đoán. Dữ liệu raw không đi vào message public. Trong môi trường production, cần cân nhắc cơ chế logging có kiểm soát, content type, charset, phản hồi nén và giới hạn data buffer phù hợp với client thực.

### Xử lý 2xx không hợp lệ

Trong ví dụ, `204 No Content` dẫn đến payload null và `UpstreamProtocolException` vì contract chỉ công bố `200` có body. Nếu partner công bố `204` với nghĩa “không có tồn kho”, cần định nghĩa rõ semantics và test riêng, tránh coi `null` mặc định bằng “số lượng 0” khi tài nguyên thực sự bị thiếu.

Lưu ý thêm: `RestClientException` do HTTP message conversion (ví dụ JSON thành record thất bại) được chuyển thành protocol exception; đây khác với transport timeout. Mục tiêu test là **public behavior**, không phải phụ thuộc vào exception gốc xuất hiện dưới class cụ thể nào.

## 9. Chuyển exception nội bộ thành ProblemDetail

Lớp web chỉ biết lỗi nghiệp vụ và lỗi dependency đã chuẩn hóa. Ví dụ controller:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record AvailabilityResponse(String sku, int available) {}

@RestController
@RequestMapping("/api/catalog")
class AvailabilityController {
    private final PartnerInventoryClient inventory;

    AvailabilityController(PartnerInventoryClient inventory) {
        this.inventory = inventory;
    }

    @GetMapping(
        path = "/{sku}/availability",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    AvailabilityResponse availability(@PathVariable String sku) {
        InventoryAvailability result =
                inventory.getAvailability(sku);

        return new AvailabilityResponse(
                result.sku(), result.available());
    }
}
~~~

`@RestControllerAdvice` định nghĩa contract lỗi công khai:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {

    @ExceptionHandler(CatalogItemNotFoundException.class)
    ResponseEntity<ProblemDetail> itemNotFound() {
        return problem(HttpStatus.NOT_FOUND,
                "CATALOG_ITEM_NOT_FOUND",
                "Không tìm thấy sản phẩm được yêu cầu");
    }

    @ExceptionHandler(InventoryConflictException.class)
    ResponseEntity<ProblemDetail> conflict() {
        return problem(HttpStatus.CONFLICT,
                "INVENTORY_CONFLICT",
                "Dữ liệu tồn kho có xung đột");
    }

    @ExceptionHandler(PartnerUnavailableException.class)
    ResponseEntity<ProblemDetail> unavailable() {
        return problem(HttpStatus.SERVICE_UNAVAILABLE,
                "INVENTORY_TEMPORARILY_UNAVAILABLE",
                "Chức năng kiểm tra tồn kho đang tạm không khả dụng");
    }

    @ExceptionHandler(PartnerTimeoutException.class)
    ResponseEntity<ProblemDetail> timeout() {
        return problem(HttpStatus.GATEWAY_TIMEOUT,
                "INVENTORY_TIMEOUT",
                "Hệ thống kiểm tra tồn kho phản hồi quá chậm");
    }

    @ExceptionHandler(UpstreamProtocolException.class)
    ResponseEntity<ProblemDetail> invalidResponse() {
        return problem(HttpStatus.BAD_GATEWAY,
                "INVENTORY_UPSTREAM_INVALID_RESPONSE",
                "Không thể đọc phản hồi từ hệ thống kiểm tra tồn kho");
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String detail) {

        ProblemDetail body =
                ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(status.getReasonPhrase());
        body.setProperty("code", code);

        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(body);
    }
}
~~~

Điều cần kiểm:

- Response mang status đúng theo bảng, header `Content-Type: application/problem+json`, `status` và `code` nhất quán.
- Message public ổn định, không chứa `requestId` hoặc stack trace nội bộ của partner.
- Unknown error của partner không bị đưa ra ngoài dưới dạng status hoặc message trái contract.
- Response lỗi không bị serializer làm rơi thuộc tính bắt buộc, đặc biệt `code`.

**Không dùng handler `@ExceptionHandler(Exception.class)` để biến mọi exception thành lỗi dependency.** Lỗi lập trình, database, validation và security có ngữ nghĩa riêng; xử lý chúng bằng quy tắc ứng dụng tương ứng để tránh che bug.

## 10. Thiết kế integration test có HTTP server thật

Để kiểm adapter, cần tạo tình huống partner **thật sự trả HTTP response** hoặc **không phản hồi**. Mock trực tiếp `PartnerInventoryClient` hoặc mock `RestClient` chỉ xác minh logic giả lập, không chứng minh HTTP status, headers, error body, timeout và response conversion qua client thực.

Một test server như **WireMock** hoặc **MockWebServer** mở cổng local, nhận request của HTTP client, trả body/status do fixture điều khiển.

~~~mermaid
flowchart LR
    T["JUnit + MockMvc"] --> C["Spring MVC Controller"]
    C --> S["Service/Adapter thật"]
    S --> H["RestClient thật"]
    H --> W["WireMock trên localhost"]
    W --> H
    S --> D["PostgreSQL Testcontainer (nếu có state)"]
    T --> V["Assert status, body, SQL, side effects"]
    C --> T
    D --> V
~~~

Phân biệt ba tầng test:

| Tầng | Thực sự được kiểm | Giới hạn |
| --- | --- | --- |
| Unit test hàm ánh xạ | Bảng status/code → exception | Không kiểm HTTP client/serialization |
| `MockRestServiceServer` hoặc client mock phù hợp | Request/response của client với mock request factory | Không chứng minh socket, DNS, TLS, container behavior |
| `SpringBootTest + MockMvc + WireMock` | Controller, service, RestClient, HTTP call thật tới mock server | Inbound HTTP được MockMvc mô phỏng, không qua socket vào app |
| `SpringBootTest(RANDOM_PORT) + WireMock` | Inbound HTTP thật và outbound HTTP thật, transaction request | Tốn chi phí hơn; DB/broker vẫn cần dependency test riêng |

Nhóm test cuối phù hợp khi cần kiểm thêm filter, server encoding, disconnect hoặc timeout ở ingress. Nhóm MockMvc + WireMock thường đủ để bắt những lỗi mapping quan trọng mà vẫn chạy nhanh.

## 11. Viết test JUnit 5 + WireMock + MockMvc

Ví dụ dùng **WireMock 3.x Java API**; version thực tế và import/dependency cần thống nhất trong dự án. Mã dưới đây đặt trong một test class, giả định các bean/controller ở mục 6–9 đã có trong application scan.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InventoryErrorMappingIT {
    private static final WireMockServer partner =
            new WireMockServer(options().dynamicPort());

    static {
        partner.start();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add("app.inventory.base-url", partner::baseUrl);
    }

    @Autowired MockMvc mvc;

    @BeforeEach
    void resetStubs() {
        partner.resetAll();
    }

    @AfterAll
    static void shutdownPartner() {
        partner.stop();
    }

    @Test
    void success_returnsAvailabilityFromRealHttpClient()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-OK"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-OK","available":7}
                    """)));

        mvc.perform(get("/api/catalog/SKU-OK/availability"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value("SKU-OK"))
            .andExpect(jsonPath("$.available").value(7));

        partner.verify(exactly(1),
            getRequestedFor(urlEqualTo("/v1/stock/SKU-OK")));
    }

    @Test
    void notFoundWithKnownCode_mapsToPublic404()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-MISSING"))
            .willReturn(aResponse()
                .withStatus(404)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "code":"SKU_NOT_FOUND",
                      "message":"Internal inventory record missing",
                      "requestId":"partner-secret-trace"
                    }
                    """)));

        mvc.perform(get("/api/catalog/SKU-MISSING/availability"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.code")
                .value("CATALOG_ITEM_NOT_FOUND"))
            .andExpect(content().string(
                org.hamcrest.Matchers.not(containsString(
                    "partner-secret-trace"))));
    }

    @Test
    void partner503_mapsToPublic503() throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-DOWN"))
            .willReturn(aResponse()
                .withStatus(503)
                .withBody("<html>proxy unavailable</html>")));

        mvc.perform(get("/api/catalog/SKU-DOWN/availability"))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code").value(
                "INVENTORY_TEMPORARILY_UNAVAILABLE"));
    }

    @Test
    void unknown404Body_isGatewayFailureNotDomainNotFound()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-UNKNOWN"))
            .willReturn(aResponse()
                .withStatus(404)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"UNEXPECTED_ENDPOINT"}
                    """)));

        mvc.perform(get("/api/catalog/SKU-UNKNOWN/availability"))
            .andExpect(status().isBadGateway())
            .andExpect(jsonPath("$.code").value(
                "INVENTORY_UPSTREAM_INVALID_RESPONSE"));
    }

    @Test
    void invalidSuccessBody_isGatewayFailure()
            throws Exception {
        partner.stubFor(get(urlEqualTo("/v1/stock/SKU-BADJSON"))
            .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"sku":"SKU-BADJSON","available":"not-a-number"}
                    """)));

        mvc.perform(get("/api/catalog/SKU-BADJSON/availability"))
            .andExpect(status().isBadGateway())
            .andExpect(jsonPath("$.code").value(
                "INVENTORY_UPSTREAM_INVALID_RESPONSE"));
    }
}
~~~

**Vòng đời server test:** Test dùng WireMock static khởi động trước khi Spring resolve `@DynamicPropertySource`; WireMock trả endpoint thực trên cổng ngẫu nhiên. Khi nhiều test class tái sử dụng ApplicationContext cache, phải bảo đảm lifecycle server không ngắn hơn vòng đời context có thể dùng bean client đã được tạo. Có thể dùng extension/context lifecycle thống nhất theo suite hoặc giới hạn việc cache context khi cần.

### Những gì test đã chứng minh

- RestClient thật đã gửi request tới đúng đường dẫn ở mock HTTP server.
- Upstream status/body đi qua `retrieve().onStatus`, adapter, exception và advice.
- Public response mang mã lỗi và status đúng; không chứa thông tin không được phép lộ từ partner.
- Payload lỗi không phải JSON vẫn được xử lý có chủ đích ở trạng thái 5xx.
- Success body sai kiểu không biến thành dữ liệu giả hợp lệ.

### Những gì test chưa chứng minh

WireMock mô phỏng response theo fixture. Nó **không chứng minh** partner thật đang triển khai đúng schema, chưa kiểm TLS/credential production và chưa xác minh lỗi DNS thực ngoài môi trường test. Phần này cần thêm contract test giữa hai bên, môi trường sandbox/consumer-driven contract hoặc kiểm thử có kiểm soát với hệ thống thật khi được phép.

## 12. Bổ sung ma trận ca kiểm thử âm tính

Một test `404` và một test `503` là chưa đủ. Nên có ma trận độc lập:

| Stub/điều kiện | Kỳ vọng | Assertion bổ sung |
| --- | --- | --- |
| `200` body đúng | `200`, dữ liệu đúng | Request gửi đúng method/path/header |
| `200` thiếu `available` | `502` | Không mặc định `0` một cách âm thầm |
| `200` available âm | `502` | Domain không nhận dữ liệu vô lý |
| `200` SKU trong body khác request | `502` | Không trả tồn kho của SKU khác |
| `204` trong khi contract chỉ cho `200` | `502` | Không chuyển null thành “hết hàng” |
| `404` + `SKU_NOT_FOUND` | `404` public | Code public và message sạch |
| `404` body rỗng, HTML hoặc code lạ | `502` | Không báo sai “không tìm thấy” |
| `409` + `STOCK_CONFLICT` | `409` | Không ghi state “giữ hàng thành công” |
| `409` với code không phù hợp | `502` | Không coi mọi `409` là conflict nghiệp vụ |
| `400`/`401`/`403` bất ngờ | `502` theo contract mẫu | Không chuyển thành lỗi quyền của người dùng |
| `429` + `Retry-After` | `503` | Retry có chính sách; không copy header vô điều kiện |
| `500`/`502`/`503`, body lỗi hỏng | `503` | Không rò HTML/trace |
| `504` upstream | `504` | Phân biệt lỗi timeout |
| Read timeout | `504` | Client chấm dứt chờ hữu hạn |
| Connection refused | `503` | Không có upstream status giả |
| Body error vượt giới hạn | Fallback theo status | Không nạp toàn bộ body/error |
| Redirect không mong đợi | Theo redirect policy | Không gửi credential sang host lạ |

**Với security:** Một `401` của API do người dùng chưa xác thực phải được tạo bởi **security layer của ứng dụng**. Một `401` từ partner do credential service sai phải được xử lý như dependency/integration error. Dù cùng con số, hai sự kiện mang ý nghĩa và trách nhiệm khắc phục khác nhau.

## 13. Timeout và lỗi kết nối: test không dựa vào internet

WireMock có thể trì hoãn phản hồi để ép read timeout. Với cấu hình read timeout 1.500 ms ở mục 6, test minh họa:

~~~java
@Test
void slowPartner_mapsTo504() throws Exception {
    partner.stubFor(get(urlEqualTo("/v1/stock/SKU-SLOW"))
        .willReturn(aResponse()
            .withStatus(200)
            .withFixedDelay(3_000)
            .withHeader("Content-Type", "application/json")
            .withBody("""
                {"sku":"SKU-SLOW","available":3}
                """)));

    mvc.perform(get("/api/catalog/SKU-SLOW/availability"))
        .andExpect(status().isGatewayTimeout())
        .andExpect(jsonPath("$.code").value("INVENTORY_TIMEOUT"));
}
~~~

Code này là **test method thêm vào class `InventoryErrorMappingIT` ở mục 11**. Độ trễ cố định phải lớn hơn client read timeout với khoảng cách đủ rõ để tránh biến động timing trên CI. Test server sẽ còn xử lý request trong một khoảng thời gian; teardown phải được quản lý và không dùng `Thread.sleep` tùy ý để đợi.

Để test **connection refused**, có thể cấu hình client trỏ tới một cổng local đã biết chắc không có listener, nhưng việc đoán cổng trống là nguồn flaky trong CI. Tốt hơn là dùng một fake server được kiểm soát có thể đóng socket, hoặc một request factory/client test được thiết kế để phát lỗi I/O đã xác định; giữ ít nhất một nhóm test qua HTTP thật cho hành vi network quan trọng.

### Phân biệt timeout trong nhiều giai đoạn

| Thời điểm | Ý nghĩa | Quy tắc mong đợi |
| --- | --- | --- |
| Không lập được TCP connection trong thời hạn | Connect timeout | Dependency timeout/unavailable theo contract |
| Đã kết nối nhưng không nhận response đúng hạn | Read/response timeout | `504` theo contract mẫu |
| DNS/TLS thất bại | Lỗi kết nối/cấu hình | `503` hoặc `502` tùy contract, log nội bộ |
| Tổng thời gian gồm nhiều retry vượt deadline | Overall deadline | Hủy các attempt còn lại, trả lỗi ổn định |
| Client downstream hủy request | Cancellation | Ngừng công việc không cần thiết khi có thể; kiểm side effect riêng |

Không chỉ chỉnh `readTimeout` rồi coi đã giới hạn tổng thời gian của một request có 3 lần retry, backoff và connection pool wait. Cần thiết kế **time budget** toàn bộ đường đi và kiểm số attempt/latency ở tầng phù hợp.

## 14. Retry, rate limit và idempotency

Retry là một hành vi mới, không chỉ là “xử lý status đẹp hơn”. Nếu adapter retry, mỗi lỗi còn ảnh hưởng số lần gọi dependency và thời gian/side effect.

### Chính sách tham khảo

| Điều kiện | Retry tự động? | Lý do |
| --- | --- | --- |
| `GET` tồn kho nhận `503` hoặc timeout ngắn | Có thể, số lần hữu hạn | GET chỉ đọc; mục tiêu giảm lỗi tạm thời |
| `GET` nhận `404 + SKU_NOT_FOUND` | Không | Lỗi nghiệp vụ ổn định |
| `GET` nhận `400` do request sai | Không | Retry lặp lại lỗi cấu hình |
| `429` có `Retry-After` | Có thể theo ngân sách thời gian/quota | Tôn trọng rate limit, tránh thác retry |
| `POST` tạo thanh toán bị read timeout | **Không retry mù** | Upstream có thể đã xử lý thành công trước khi timeout |
| `POST` có idempotency key và contract hỗ trợ | Có thể, theo quy tắc rõ | Lặp request không tạo nhiều side effect |
| `409` conflict nghiệp vụ | Thường không | Cần giải quyết trạng thái, không lặp vô hạn |

Một request thanh toán nhận read timeout **không chứng minh thanh toán chưa xảy ra**. Để tránh double charge, cần idempotency key/correlation ID ổn định, API kiểm tra trạng thái giao dịch hoặc reconciliation flow. Test phải chứng minh cùng key không tạo hai bản ghi/thanh toán khi lỗi mạng diễn ra sau khi upstream đã commit.

### Kiểm số attempt

Ví dụ ứng dụng có policy retry một lần khi `503` cho `GET`. Test phải stub một sequence cụ thể, rồi dùng WireMock `verify(exactly(2), getRequestedFor(...))`. Nếu không cấu hình retry, assertion mong đợi là đúng một request. Tránh viết test “chỉ cần kết quả 200” vì một client thực hiện 100 lần retry cũng có thể trả 200 nhưng gây quá tải.

Trong CI, ưu tiên backoff rất ngắn/có thể cấu hình, fake clock/scheduler khi kiểm thuật toán hoặc tách riêng integration test thực sự cần chờ. Không dùng delay lớn khiến suite chậm và flaky.

### Retry-After không được copy vô điều kiện

Header `Retry-After` có thể là số giây hoặc HTTP-date. Parser phải chịu được giá trị rỗng/sai, giới hạn thời gian tối đa, xem xét deadline và clock skew. Một giá trị từ partner không được phép ra lệnh cho ứng dụng chờ vô hạn hoặc tự biến thành downstream `429` nếu 429 đó không thuộc rate limit của ứng dụng.

## 15. Circuit breaker, fallback và bulkhead

Khi dependency thường xuyên lỗi, ứng dụng có thể dùng circuit breaker để ngừng gửi request tạm thời. Điều này bổ sung một đường failure **không có HTTP response**:

~~~mermaid
flowchart TD
    A["Request vào ứng dụng"] --> B{"Circuit breaker cho phép gọi?"}
    B -->|Không, OPEN| C["Fallback hoặc PartnerUnavailableException"]
    B -->|Có| D["Gọi partner HTTP"]
    D --> E{"Thành công?"}
    E -->|Có| F["Trả dữ liệu và cập nhật metrics"]
    E -->|Không| G["Map lỗi / retry theo policy"]
    G --> H["Circuit breaker ghi nhận failure"]
~~~

Cần kiểm:

- Khi breaker **OPEN**, không phát request ra WireMock; public API trả lỗi/fallback đúng.
- Khi breaker **HALF_OPEN**, số request thăm dò và cách chuyển trạng thái theo cấu hình.
- Một `404` nghiệp vụ dự kiến không nên bị đếm như “dependency đang hỏng” nếu chính sách breaker loại trừ exception đó.
- Fallback không được ghi giá trị “có hàng” khi không có bằng chứng; với dữ liệu tồn kho hoặc thanh toán, fallback sai có thể nguy hiểm hơn lỗi `503`.
- Bulkhead giới hạn tài nguyên (thread/connection/concurrency); lỗi bulkhead phải có mapping riêng hoặc quy về dependency unavailable theo contract.

Ví dụ này mô tả nguyên tắc, không phụ thuộc một thư viện cụ thể. Với Resilience4j hoặc công cụ tương đương, test nên reset state cho từng fixture/context; breaker lưu trạng thái giữa test có thể làm suite phụ thuộc thứ tự.

## 16. Trạng thái database, transaction và side effect khi upstream lỗi

Bài này thuộc module kiểm thử tích hợp nên không dừng ở response code. Giả sử service có nghiệp vụ “giữ hàng”:

1. Nhận request `POST /api/orders`.
2. Kiểm tồn kho qua partner HTTP.
3. Nếu hợp lệ, lưu `Order` trong PostgreSQL.
4. Ghi outbox `OrderCreated` và publisher phát event sau commit.

Nếu partner trả `503`, ứng dụng phải trả lỗi theo contract **và không tạo đơn thành công hay event thành công**. Nếu DB đã ghi trước khi gọi partner, service phải định nghĩa transaction/compensation phù hợp.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as OrderService
    participant P as Partner HTTP
    participant D as PostgreSQL
    participant O as Outbox/Broker
    C->>S: POST /api/orders
    S->>P: Kiểm tồn kho
    P-->>S: 503 Service Unavailable
    S-->>C: 503 public ProblemDetail
    Note over D,O: Không có order/outbox thành công
~~~

Các assertion tích hợp có ý nghĩa:

| Trường hợp | HTTP response | DB state | Messaging |
| --- | --- | --- | --- |
| Partner 200, request hợp lệ | `201` | Order mới đã commit | Outbox/event thành công đúng một lần |
| Partner 404 SKU không có | `404` | Không tạo order mới | Không phát `OrderCreated` |
| Partner 409 conflict | `409` | Không ghi trạng thái “đã giữ hàng” | Không phát event thành công |
| Partner 429/503 | `503` | Không tạo order mới | Không phát success event |
| Partner timeout | `504` | Theo recovery/compensation contract | Không phát event sai |
| Partner 200 nhưng body invalid | `502` | Không sử dụng dữ liệu sai | Không phát success event |

**Transaction database không tự rollback HTTP call của đối tác.** Nếu upstream đã thực hiện thao tác có side effect trước khi trả lỗi/timeout, DB rollback ở ứng dụng không hoàn tác side effect đó. Với luồng reserve/payment, hãy dùng idempotency, saga/compensation hoặc reconciliation theo kiến trúc nghiệp vụ.

### Test bằng Testcontainers khi có dữ liệu thật

- Chạy PostgreSQL với Testcontainers và migration thực của ứng dụng.
- Dùng `@SpringBootTest` để chạy controller, service, repository và HTTP adapter thật; WireMock chỉ thay upstream.
- Seed fixture riêng cho order/customer bằng UUID hoặc namespace mỗi test.
- Với test cần kiểm trạng thái **sau commit**, tránh đặt `@Transactional` trên method test rồi tin rằng server/request đã commit như production.
- Sau request, query repository/JDBC từ transaction phù hợp, kiểm row/outbox/event thực.
- Dùng Kafka/RabbitMQ container hoặc fake có contract phù hợp khi muốn chứng minh phát message thật. Event bất đồng bộ cần polling có deadline.
- Dọn tất cả dữ liệu đã commit cùng object key, outbox và consumer offset/topic fixture liên quan.

Trong `@SpringBootTest + @AutoConfigureMockMvc`, nếu test method mở transaction, controller/service synchronous có thể tham gia transaction test và cuối cùng rollback; điều này che kiểm `AFTER_COMMIT`. Với `RANDOM_PORT`, server request chạy thread khác nên rollback transaction của test **không tự rollback** transaction server.

## 17. Logging, tracing và bảo mật khi ánh xạ lỗi

Trong môi trường phân tán, có hai loại ID khác nhau:

- **Correlation/trace ID của ứng dụng:** do ứng dụng hoặc observability framework quản lý, dùng xuyên request và internal spans.
- **Request ID do partner trả:** thông tin phụ trợ có thể dùng để trao đổi khi hỗ trợ, nhưng là dữ liệu **không được tin cậy trực tiếp**.

Test nên xác minh:

- Request tới partner có header correlation phù hợp theo contract; không lộ access token trong response public.
- Các error response public không chứa raw URL nội bộ, token, secret, cookie, stack trace, HTML upstream hoặc dữ liệu PII không cần thiết.
- Metrics phân loại hợp lý: `upstream_http_status`, `mapped_error_code`, latency, timeout, retries, circuit-open, nhưng tránh label có cardinality cao như SKU/request ID tùy ý.
- Log lỗi thiếu body hoặc parse hỏng có thông tin chẩn đoán giới hạn, không ghi body thô nhạy cảm.
- Trường `Retry-After` hoặc custom header từ partner được kiểm giá trị và chỉ chuyển tiếp khi hợp đồng cho phép.

**Một lỗi bảo mật tinh vi:** Không để client gửi URL tùy ý rồi dùng làm `baseUrl`/redirect của outbound HTTP client. Điều đó có thể gây SSRF hoặc gửi credential tới host không được phép. Integration test có thể xác minh adapter chỉ gọi allowlisted host và không follow redirect sang host khác khi có credential.

## 18. Consumer-driven contract và thay đổi từ partner

WireMock stub có thể phản ánh **giả định của ta**, không tự bảo đảm đối tác thật vẫn tuân theo chúng. Khi partner thay đổi schema error, status hoặc header, phải có chiến lược phát hiện drift:

- **Consumer-driven contract** (ví dụ Pact) định nghĩa request và những response provider cần thỏa mãn; provider verify trong pipeline khi có phối hợp.
- **Sandbox integration** kiểm ứng dụng với môi trường test do partner cung cấp; dùng fixture/idempotency để không tác động dữ liệu thật.
- **Schema fixture versioned** lưu ví dụ payload cũ/mới có thể dùng khi nâng cấp client.
- **Monitoring** phát hiện tỷ lệ `UpstreamProtocolException` tăng, status/code lạ hoặc lỗi deserialization sau deploy.
- **Fallback có chủ đích** khi partner bổ sung trường optional (có thể chấp nhận unknown JSON field) nhưng vẫn từ chối missing required field hoặc thay kiểu.

| Thay đổi của partner | Tác động | Test cần có |
| --- | --- | --- |
| Thêm field JSON không bắt buộc | Có thể không ảnh hưởng | Parse success/error vẫn đúng |
| Đổi `code=SKU_NOT_FOUND` thành `ITEM_ABSENT` | Có thể biến 404 nghiệp vụ thành 502 | Fixture cũ/mới, cập nhật mapping có kiểm soát |
| Đổi error body sang HTML khi 503 | Parser không parse JSON | Vẫn map 503, không rò HTML |
| Trả `200` với `available` thiếu | Dữ liệu có thể bị mặc định thành 0 | Protocol failure 502 |
| Đưa `Retry-After` dạng HTTP-date | Logic retry có thể parse sai | Test cả số giây và HTTP-date |
| Thay đổi URL/redirect host | Rủi ro lỗi hoặc rò credential | Security/redirect policy test |
| Thêm 429 quota mới | Retry storm nếu không nhận diện | Mapping 503 và bounded retry |
| Thay đổi semantics 404 | Client báo sai lý do | Contract review trước khi release |

Không tự đoán mã lỗi mới là tương đương mã cũ chỉ vì tên giống nhau. Contract phải được cập nhật theo nghĩa thực tế và có test bảo vệ.

## 19. Bài thực hành

**Bối cảnh:** Dịch vụ catalog của bạn gọi API tồn kho bên ngoài qua Spring `RestClient`. Endpoint public cần trả availability hoặc lỗi được chuẩn hóa, đồng thời không tạo order/event thành công khi dependency lỗi.

Thực hiện:

1. Định nghĩa bảng mapping upstream status + error code → exception nội bộ → public status/code như mục 3.
2. Cấu hình `RestClient` với timeout hữu hạn và base URL lấy từ property; trong test override URL bằng WireMock cổng ngẫu nhiên.
3. Implement parser cho error body có giới hạn dung lượng, kiểm kiểu `code` và fallback khi body rỗng/sai JSON.
4. Implement `onStatus(...)` và exception riêng cho not found, conflict, unavailable, timeout và protocol failure.
5. Implement `@RestControllerAdvice` trả `ProblemDetail` chuẩn hóa, không echo raw upstream message.
6. Viết test JUnit 5 + Spring TestContext + WireMock + MockMvc cho 200, 404 biết code, 404 code lạ, 409, 429, 503, 504, 204 và 200 body invalid.
7. Viết test timeout bằng WireMock delay dài hơn configured read timeout; kiểm trả `504` và không treo vô hạn.
8. Nếu có retry, stub một lần 503 rồi 200, xác minh chính xác số attempt, backoff/deadline và không retry 404 nghiệp vụ.
9. Nếu service ghi order và event, tích hợp PostgreSQL/broker Testcontainers, assert **không** ghi order/outbox thành công ở mọi nhánh lỗi, cleanup dữ liệu đã commit.
10. Bổ sung fixture của hai phiên bản error schema để phát hiện breaking change trong partner contract.

**Tiêu chí hoàn thành:** Bảng status/code được hiện thực nhất quán ở adapter, controller trả public error contract ổn định, HTTP client thật được kiểm với server giả lập ở mức socket, timeout/retry có giới hạn và các trạng thái DB/messaging không phản ánh thành công giả khi dependency thất bại.

## 20. Checklist khi review một integration test HTTP client

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có phân biệt response HTTP và transport failure? | Test 4xx/5xx riêng với timeout/connection error |
| Có kiểm cả status và error body code? | 404 đúng code map domain; 404 code lạ map protocol |
| Error body thiếu, hỏng, quá lớn có xử lý? | Negative fixtures không gây exception lộ thông tin |
| 2xx payload sai có bị phát hiện? | Test thiếu field, sai kiểu, SKU mismatch |
| Mapping public có ổn định và an toàn? | `ProblemDetail` status/code, không echo raw upstream |
| Có dùng HTTP client thật trong integration test? | WireMock/MockWebServer nhận request trên cổng test |
| Timeout có hữu hạn và phân biệt? | Connect/read/overall budget theo runtime client |
| Retry có điều kiện và giới hạn? | Assert attempt count; tránh retry non-idempotent mù |
| Có chính sách 429, Retry-After và circuit breaker? | Test quota/fallback/circuit-open khi chức năng có |
| Có kiểm phương thức, URI và header request? | WireMock verify đúng endpoint, không rò credential |
| Có test schema drift của partner? | Contract fixtures và consumer-provider verification khi có |
| Có kiểm trạng thái DB sau lỗi? | Không tạo order/outbox thành công, test với repository thật |
| Có kiểm messaging/AFTER_COMMIT? | Event đúng sau commit, không gửi success event khi lỗi |
| Có cô lập fixture và tài nguyên CI? | Dynamic port, reset stubs, test namespace, cleanup |
| Có biết giới hạn của mock server? | Không tuyên bố đã test TLS/DNS/provider production khi chưa kiểm |

**Ghi nhớ:** Ánh xạ lỗi HTTP là một phần của **hợp đồng nghiệp vụ**. Hãy đọc status và error body như hai nguồn thông tin khác nhau, chuẩn hóa chúng thành exception ứng dụng có nghĩa, trả public error body an toàn và kiểm cả đường đi thật qua HTTP client. Một integration test tốt còn chứng minh rằng **khi dependency lỗi, database, message và các side effect không báo thành công sai**.
