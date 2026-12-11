# exchange để kiểm soát phản hồi và khác biệt với retrieve

## 1. Bối cảnh: một HTTP response không chỉ là DTO

Giả sử dịch vụ Đặt hàng gọi API Tồn kho và cần quyết định có tiếp tục xử lý đơn hàng hay không. API có thể trả:

- `200 OK` cùng JSON số lượng tồn kho và header `ETag`;
- `204 No Content` cho một thao tác không có payload;
- `404 Not Found`, được hợp đồng API hiểu là không tồn tại mã sản phẩm;
- `429 Too Many Requests` kèm `Retry-After` để gợi ý trì hoãn;
- `503 Service Unavailable` cùng body mô tả lỗi từ gateway;
- lỗi DNS, TLS hoặc timeout **không có HTTP response hoàn chỉnh**.

Nếu mọi lời gọi chỉ dùng `.retrieve().body(Stock.class)`, code rất gọn nhưng có thể không giữ đủ **status**, **headers** và **error body** để ra quyết định. Ngược lại, tự đọc response thô ở mọi endpoint làm tăng trách nhiệm xử lý lỗi, giải mã và tài nguyên.

Bài này thuộc chương **Spring RestClient** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, phục vụ mục tiêu thiết kế HTTP client tin cậy trong ứng dụng tích hợp: URI, header, phương thức, response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường.

Chủ đề trực tiếp là **`exchange` để kiểm soát phản hồi và sự khác biệt với `retrieve`**. Sau bài học, bạn có thể:

1. Chọn `retrieve()`, `retrieve().toEntity(...)`, `onStatus(...)` hoặc `exchange(...)` theo yêu cầu của endpoint.
2. Hiểu rõ cơ chế **status handler mặc định** của `retrieve` và vì sao `exchange` **không tự áp dụng** các handler đó.
3. Kiểm tra status, headers, body và chuyển chúng thành kết quả nghiệp vụ có kiểu, kể cả trường hợp lỗi HTTP.
4. Giới hạn body, giữ lifecycle response đúng và tránh làm mất lỗi transport hoặc lỗi giải mã.
5. Thiết kế kiểm thử cho `200`, `201`, `202`, `204`, `304`, `404`, `429`, `503`, timeout và body bất thường.

> **Phạm vi:** `RestClient` được giới thiệu trong **Spring Framework 6.1** và là API HTTP client **đồng bộ** với phong cách fluent. Ví dụ sử dụng Java 17+ và API Spring Framework 6.1+ thông dụng. Khi triển khai, xác nhận phiên bản Spring và request factory của dự án; các chi tiết mở rộng có thể khác theo phiên bản.

## 2. Hai con đường xử lý response trong RestClient

```mermaid
flowchart TD
    A["RestClient: GET/POST/PUT/..."] --> B{"Chọn cách nhận response"}
    B -->|retrieve| C["ResponseSpec"]
    C --> D["Status handlers của retrieve"]
    D --> E["Message converter: body / ResponseEntity"]
    E --> F["DTO hoặc exception theo policy"]
    B -->|exchange| G["ExchangeFunction: request + raw response"]
    G --> H["Ứng dụng tự đọc status, headers, body"]
    H --> I["Kết quả hoặc exception theo contract riêng"]
```

| Cách gọi | Nhận kết quả | 4xx/5xx theo mặc định | Trách nhiệm của ứng dụng |
| --- | --- | --- | --- |
| `retrieve().body(Stock.class)` | DTO hoặc `null` tùy body | Spring báo lỗi qua status handler mặc định | Xác định DTO/schema và xử lý exception |
| `retrieve().toEntity(Stock.class)` | `ResponseEntity<Stock>` gồm status, headers, body | Vẫn áp dụng status handler mặc định | Dùng metadata của response thành công |
| `retrieve().toBodilessEntity()` | `ResponseEntity<Void>` | Vẫn áp dụng status handler mặc định | Xử lý endpoint không cần body |
| `retrieve().onStatus(...).body(...)` | DTO với quy tắc lỗi được tùy biến | Theo handler tùy biến và các handler còn lại | Quyết định status lỗi nào cần ánh xạ đặc biệt |
| `exchange((request, response) -> ...)` | Bất kỳ kiểu do callback trả về | **Không tự động áp dụng các status handler của `retrieve`** | Tự phân loại **mọi** status, đọc body và quản lý tài nguyên đúng callback |

**Quy tắc thực dụng:** bắt đầu với `retrieve` khi cần DTO và chấp nhận quy tắc lỗi thông thường. Chuyển sang `exchange` khi **quyết định nghiệp vụ phụ thuộc trực tiếp vào tổ hợp status + headers + body**, hoặc khi muốn nhận và diễn giải cả HTTP error response mà không để status handler chuyển đổi trước.

Đừng chọn `exchange` chỉ vì muốn lấy `ETag` trên một lời gọi `200`; `retrieve().toEntity(...)` đã cung cấp status, headers và body cho trường hợp đó.

## 3. `retrieve()` làm những việc gì?

Một lời gọi đồng bộ thường có cấu trúc:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

Stock stock = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(Stock.class);

record Stock(String sku, int available) {}
```

URL ví dụ chỉ minh họa. Các bước khái niệm:

1. `RestClient` xây request theo URI, method, header và request factory.
2. Transport gửi request, đọc response từ server/gateway.
3. `retrieve()` cung cấp `ResponseSpec`; khi phương thức terminal như `body(...)` được gọi, Spring xử lý status theo policy.
4. Nếu status được chấp nhận, **`HttpMessageConverter`** phù hợp giải mã body thành `Stock` theo media type.
5. Nếu status bị coi là lỗi, status handler có thể ném exception **trước khi trả về một `Stock`**.

**Điểm quan trọng:** `retrieve()` không tự biến tất cả những response 2xx thành một DTO hợp lệ. Ví dụ `204` có thể dẫn đến `body(...)` trả `null` vì không có nội dung; `202` chỉ chứng tỏ công việc được chấp nhận chứ không bảo đảm tác vụ nghiệp vụ đã hoàn tất. Schema/validation vẫn phải được xử lý.

### 3.1. Mặc định với HTTP error

Không có status handler tùy biến, `retrieve` thường coi **4xx** và **5xx** là lỗi; Spring tạo ngoại lệ thuộc họ `RestClientResponseException` (chẳng hạn các biến thể `HttpClientErrorException` / `HttpServerErrorException` theo trường hợp), có thể chứa:

- HTTP status thực nhận;
- response headers;
- bytes hoặc text của error body theo khả năng thu nhận;
- thông tin bổ trợ của exception.

Với lỗi **kết nối, DNS, TLS, socket timeout** không nhận được HTTP response hoàn chỉnh, exception thuộc nhóm truy cập/transport khác; không tự gán cho chúng một status HTTP.

## 4. `toEntity`: nhận metadata mà vẫn dùng retrieve

Nếu API Tồn kho trả `200` cùng JSON và `ETag`, `toEntity` có thể đủ:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create(
        "https://inventory.example.com");

ResponseEntity<Stock> entity = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .toEntity(Stock.class);

int status = entity.getStatusCode().value();
String etag = entity.getHeaders().getETag();
Stock body = entity.getBody();  // Có thể null.
```

Đoạn ví dụ giả định `Stock` đã được khai báo. Lợi ích:

- Có cả status, headers và body của **response được xử lý thành công**.
- Vẫn tận dụng message converter của Spring.
- Không cần viết parser body hoặc quản lý trực tiếp response input stream.

Tuy nhiên, **`toEntity(...)` không tắt status handler mặc định**. Với `404` hay `503`, bạn thông thường nhận exception thay vì `ResponseEntity<Stock>`. Nếu mục tiêu là coi `404` như một nhánh kết quả nghiệp vụ bình thường, cần `onStatus` hoặc `exchange` theo contract.

### 4.1. Endpoint không có body

```java
ResponseEntity<Void> result = client.delete()
        .uri("/v1/reservations/{id}", "R-42")
        .retrieve()
        .toBodilessEntity();

if (result.getStatusCode().value() == 204) {
    // Xóa thành công, không parse JSON rỗng.
}
```

Với `204 No Content`, thiết kế đầu ra không nên tạo một DTO giả. Với `202 Accepted`, yêu cầu đã được chấp nhận để xử lý nhưng có thể chưa hoàn tất; nếu endpoint hỗ trợ job URL/ID, đọc theo hợp đồng riêng.

## 5. `onStatus`: đổi cách xử lý một status mà vẫn tận dụng retrieve

Khi hầu hết response dùng một DTO thông thường, nhưng một số status cần ánh xạ khác, `ResponseSpec.onStatus(...)` giúp giữ mô hình `retrieve`:

```java
import java.util.NoSuchElementException;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create(
        "https://inventory.example.com");

Stock stock = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new NoSuchElementException(
                            "Không có SKU theo contract Tồn kho");
                })
        .body(Stock.class);
```

Ở đây `404` được biến thành exception nghiệp vụ đã chọn. Các 4xx/5xx khác vẫn đi qua những handler phù hợp còn lại, bao gồm mặc định nếu không bị xử lý trước.

**Ba điều phải nhớ:**

1. `onStatus` chỉ định **handler cho một điều kiện status**; nó không tự đưa toàn bộ raw response thành kết quả trả về.
2. Nếu handler **trả về bình thường mà không ném exception**, chuỗi `retrieve` có thể tiếp tục đọc body theo `Stock.class`. Nếu `404` trả body lỗi có schema khác, việc “bỏ qua lỗi” không tự tạo `Optional.empty()` đúng nghĩa.
3. Những handler đăng ký trên builder và trên request có quy tắc ưu tiên; khi nhiều handler có thể khớp, phải kiểm tra chính sách đã cấu hình thay vì đăng ký chồng lấp tùy tiện.

Đối với yêu cầu **404 → NotFound result, 429 → RateLimited(retry hint), 200 → Found DTO**, `exchange` thường diễn đạt luồng nhiều nhánh rõ hơn là cố dùng `onStatus` để bỏ qua status rồi ép tất cả body về cùng một DTO.

## 6. `exchange()` cung cấp khả năng kiểm soát gì?

`exchange` nhận một callback với **request** và **response thô**. Callback quyết định kiểu kết quả cuối cùng:

```java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.create(
        "https://inventory.example.com");

int status = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) ->
                response.getStatusCode().value());
```

Giá trị trả về là `int`. Khác với `retrieve().body(Stock.class)`, Spring **không tự giải mã response thành `Stock`** trong callback này. Nếu muốn trả DTO, ứng dụng phải có bước chuyển đổi thích hợp hoặc tự định nghĩa kiểu trả về từ dữ liệu đã đọc.

### 6.1. Khác biệt quan trọng nhất: status handler không chạy

Trong `exchange(...)`, các **status handler liên quan tới `retrieve()`**, kể cả handler mặc định và những handler đăng ký qua `defaultStatusHandler` cho cơ chế retrieve, **không được tự áp dụng**.

Ví dụ, nếu upstream trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"title":"Stock not found","status":404}
```

Thì callback `exchange` vẫn có cơ hội đọc `response.getStatusCode().value() == 404` và `response.getBody()` để trả `StockNotFound` theo contract. Nó **không được tự động chuyển thành một đối tượng lỗi nghiệp vụ**; nếu callback chỉ lấy body mà không kiểm tra status, ứng dụng có thể nhầm error body là dữ liệu thành công.

**Kết luận:** dùng `exchange` là **nhận thêm quyền kiểm soát, đồng thời nhận thêm trách nhiệm**. Không có status handler tự động cứu bạn khỏi việc bỏ qua `401`, `403`, `429` hay `503`.

### 6.2. Request và response trong callback

Trong callback:

- `request.getURI()`, `request.getMethod()` và `request.getHeaders()` giúp quan sát **request đã tạo**.
- `response.getStatusCode()` cho status HTTP thực nhận.
- `response.getHeaders()` cho response metadata như `Content-Type`, `ETag`, `Retry-After`, `Location`.
- `response.getBody()` cho một **InputStream** (ở API blocking) có thể chỉ đọc được một lần.

Nên đọc thông tin cần thiết và **hoàn tất việc tiêu thụ body trong callback**. Không trả `ClientHttpResponse`/`InputStream` để sử dụng tùy tiện bên ngoài vì lifecycle response do tầng thực thi quản lý và có thể bị đóng sau khi callback kết thúc.

## 7. Ví dụ exchange: trả status, headers và body đầy đủ

Đây là ví dụ Java 17+ với **giới hạn error/body tối đa 64 KiB**. Nó dùng `ResponseEntity<byte[]>` để bảo toàn status/headers/body sau khi callback kết thúc; thích hợp cho response nhỏ phục vụ adapter. Trong production, nên tách giới hạn cho các loại dữ liệu theo contract.

```java
import java.io.IOException;
import java.io.InputStream;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class RawStockClient {
    private static final int MAX_BODY_BYTES = 64 * 1024;
    private final RestClient client;

    public RawStockClient(RestClient client) {
        this.client = client;
    }

    public ResponseEntity<byte[]> fetch(String sku) {
        return client.get()
                .uri("/v1/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();

                    // Không parse body rỗng thành JSON.
                    byte[] bytes = status == 204 || status == 304
                            ? new byte[0]
                            : readLimited(
                                    response.getBody(), MAX_BODY_BYTES);

                    return ResponseEntity
                            .status(response.getStatusCode())
                            .headers(response.getHeaders())
                            .body(bytes);
                });
    }

    private static byte[] readLimited(InputStream body, int maxBytes)
            throws IOException {
        byte[] bytes = body.readNBytes(maxBytes + 1);
        if (bytes.length > maxBytes) {
            throw new IOException(
                    "Response vượt giới hạn " + maxBytes + " byte");
        }
        return bytes;
    }
}
```

Cách tạo và gọi:

```java
RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

RawStockClient gateway = new RawStockClient(restClient);
ResponseEntity<byte[]> raw = gateway.fetch("SKU-42");

System.out.println("Status: " + raw.getStatusCode().value());
System.out.println("ETag: " + raw.getHeaders().getETag());
System.out.println("Body length: "
        + (raw.getBody() == null ? 0 : raw.getBody().length));
```

**Điểm cần quan sát:**

1. Nếu upstream trả `404` hoặc `503` và transport nhận được response, `exchange` có thể **trả `ResponseEntity<byte[]>` mang status đó** mà không để `retrieve` tự ném lỗi status.
2. `ResponseEntity` lưu **giá trị status, headers và bytes đã đọc**, không giữ mở `InputStream` sau callback.
3. `readNBytes(maxBytes + 1)` chỉ có nghĩa “đọc tối đa lượng được yêu cầu để phát hiện vượt ngưỡng”, **không chứng minh body hợp lệ, JSON đúng schema hay server đã hoàn tất nghiệp vụ**.
4. Với response không có body theo protocol như `204`/`304`, không cố parse JSON rỗng.
5. `MAX_BODY_BYTES` là ví dụ giới hạn hợp lý cho phản hồi nhỏ; **không áp dụng máy móc cho download file lớn hoặc stream vô hạn**.
6. Nếu đọc body phát sinh `IOException` hoặc vượt giới hạn, lời gọi có thể thất bại **dù đã nhận status 200**. Đây là lỗi ở giai đoạn tiêu thụ response, không nên ghi nhận thành công.

### 7.1. Vì sao không chỉ dùng readAllBytes?

`response.getBody().readAllBytes()` gọn nhưng không có giới hạn kích thước ở phía ứng dụng. Một lỗi gateway trả HTML hàng megabyte hoặc một server trả dữ liệu bất thường có thể làm client tốn nhiều RAM, đặc biệt khi số request đồng thời lớn. Đặt giới hạn/streaming theo nhu cầu, kiểm tra `Content-Type` và không tin hoàn toàn `Content-Length` vì header có thể không có hoặc sai.

Đoạn trên là ví dụ **đọc nguyên body nhỏ**. Khi làm streaming, phải thiết kế riêng lifecycle, giới hạn byte, cancellation và thời gian tải; không đưa `InputStream` ra khỏi `exchange` khi chưa có chiến lược sở hữu tài nguyên rõ ràng.

## 8. Phân loại response thành kết quả nghiệp vụ có kiểu

Một adapter tốt không nhất thiết lộ `ResponseEntity<byte[]>` lên mọi service. Nó có thể chuyển response thành **kiểu kết quả ổn định** theo contract:

| HTTP response | Kết quả ở adapter (minh họa) | Điều cần giữ |
| --- | --- | --- |
| `200` + JSON tồn kho hợp lệ | `Found(stock, etag)` | DTO và ETag để xử lý cập nhật có điều kiện |
| `204` khi API cho phép | `SuccessWithoutBody` | Không cố parse DTO |
| `404` + error code `SKU_NOT_FOUND` | `NotFound` | Không quy thành lỗi kết nối |
| `429` + `Retry-After` | `RateLimited(retryHint)` | Header gợi ý và policy retry |
| `503` + error body | `UpstreamUnavailable` | Status, mã lỗi, trace ID nếu có |
| `200` nhưng body sai schema | `InvalidUpstreamPayload` | Tách khỏi HTTP error và transport |
| DNS/TCP/TLS thất bại | `TransportFailure` | Không bịa ra HTTP status |

Các tên kết quả là **kiểu do ứng dụng định nghĩa**, không phải class mặc định của Spring.

Ví dụ Java record cho kết quả gọn:

```java
public record StockReply(
        int status,
        String etag,
        String retryAfter,
        byte[] body) {}
```

Khi `exchange` trả `StockReply`, phía ứng dụng có thể dùng `switch`/`if` để phân loại. Nhưng điều quan trọng là **tất cả nhánh trạng thái phải được xét**: không viết `return new StockReply(200, ... )` bất kể upstream trả gì. Để giảm dữ liệu nhạy cảm, không tự động cho toàn bộ error body vào exception hoặc log.

### 8.1. Mẫu callback ánh xạ một số status

```java
StockReply reply = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            String etag = response.getHeaders().getETag();
            String retryAfter =
                    response.getHeaders().getFirst("Retry-After");
            byte[] bytes = status == 204 || status == 304
                    ? new byte[0]
                    : readLimited(response.getBody(), 64 * 1024);
            return new StockReply(status, etag, retryAfter, bytes);
        });
```

`readLimited(...)` là helper trong ví dụ `RawStockClient`; nếu đặt đoạn mã ở lớp khác phải cung cấp helper tương ứng. Kết quả vẫn là **dữ liệu thô có kiểu**, chưa phải JSON DTO đã validate. Giới hạn và parser phù hợp với `Content-Type` phải được áp dụng trước khi tin nội dung.

## 9. Xử lý đúng các status không có body hoặc chưa hoàn tất

Một lỗi thường gặp khi chuyển sang `exchange` là **luôn dùng JSON parser** trên mọi status. Điều này sai với nhiều response hợp lệ.

| Status/method | Ngữ nghĩa liên quan | Điều callback cần làm |
| --- | --- | --- |
| `200 OK` | Thành công theo HTTP; body tùy contract | Kiểm tra media type và schema nếu body bắt buộc |
| `201 Created` | Đã tạo tài nguyên | Đọc `Location` và các header quan trọng; body có thể có hoặc không |
| `202 Accepted` | Đã nhận để xử lý, **chưa chắc hoàn tất** | Trả trạng thái Accepted, đọc job ID/URL nếu contract hỗ trợ |
| `204 No Content` | Không có content | Không parse JSON; trả kết quả không payload |
| `205 Reset Content` | Không được tạo response content | Không kỳ vọng body |
| `206 Partial Content` | Chỉ trả một phần | Kiểm tra `Content-Range` trước khi coi file hoàn chỉnh |
| `304 Not Modified` | Dữ liệu không đổi theo conditional request | Dùng representation từ cache hợp lệ; response không có content |
| Request `HEAD` | Response không có content dù headers mô tả representation | Chỉ đọc status/headers |
| `404 Not Found` | Tùy contract có thể là NotFound nghiệp vụ | Không ép error body sang DTO success |

**Lưu ý về `304`:** không thể chỉ trả `NotModified` như thể client đã có tài nguyên. Nếu hệ thống **không có cache hợp lệ**, response `304` không đủ để dựng DTO; cần có chính sách tải lại hoặc báo lỗi cache theo ngữ cảnh.

## 10. Đọc headers ảnh hưởng quyết định

Lợi thế của `exchange` là có thể xem metadata **trước khi quyết định đọc và diễn giải body**:

| Header | Thường xuất hiện ở | Ứng dụng làm gì? |
| --- | --- | --- |
| `Content-Type` | Response có nội dung | Chọn decoder phù hợp; kiểm tra JSON, Problem Details, XML, binary |
| `Content-Length` | Khi server biết kích thước payload | Dùng để phát hiện vượt ngưỡng sớm nếu đáng tin, nhưng vẫn giới hạn lúc đọc |
| `Content-Encoding` | Nội dung nén/mã hóa biểu diễn | Đảm bảo transport/decoder xử lý đúng; không hiểu byte nén là JSON |
| `Location` | `201` hoặc redirect 3xx | Lấy URL tài nguyên/job/đích chuyển hướng theo contract |
| `ETag` | Cache, cập nhật có điều kiện | Lưu validator, dùng với `If-None-Match`/`If-Match` |
| `Cache-Control` | Cache và kiểm soát stale data | Tôn trọng chính sách cache phù hợp |
| `Retry-After` | `429`, `503`, đôi khi 3xx | Đọc hint và cân nhắc backoff theo deadline/idempotency |
| `WWW-Authenticate` | `401` | Diễn giải yêu cầu xác thực, không retry token cũ vô hạn |
| `Content-Range` | `206`/`416` | Kiểm tra phạm vi byte trong download |
| `X-Request-ID` hoặc `traceparent` | Observability tùy contract | Liên hệ log/trace nhưng không đưa ID ngẫu nhiên làm metric label |

### 10.1. Không coi mọi header là chuỗi đơn

Tên header **không phân biệt chữ hoa/thường**; một tên có thể có nhiều field value. `getFirst(name)` trả chuỗi đầu tiên mà thư viện lưu, không phải parser ngữ nghĩa của một danh sách.

Ví dụ:

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly
Set-Cookie: preference=dark; Path=/; SameSite=Lax
```

Hai field `Set-Cookie` không được gộp tùy tiện thành một chuỗi phân cách bằng dấu phẩy. Khi dùng cookie, ưu tiên cookie handler/cookie jar và giữ đúng quy tắc scope, Secure, SameSite; không tự cho mọi cookie vào request tiếp theo.

### 10.2. `Retry-After` không luôn là số giây

Server có thể gửi:

```http
Retry-After: 10
```

hoặc:

```http
Retry-After: Wed, 21 Oct 2015 07:28:00 GMT
```

Một giá trị là **delay-seconds**, giá trị còn lại là **HTTP-date**. Parser phải nhận được cả hai nếu hợp đồng yêu cầu, xử lý giá trị lỗi/quá khứ, áp giới hạn thời gian chờ, và không tự retry request gây side effect chỉ vì có header.

## 11. Error body và Problem Details

API có thể trả mô tả lỗi ở dạng `application/problem+json` theo **RFC 9457**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req-8a21

{
  "type": "https://errors.example.com/invalid-stock",
  "title": "Invalid stock request",
  "status": 422,
  "detail": "Quantity must be greater than zero",
  "instance": "/v1/stocks/requests/req-8a21"
}
```

Nhưng **không phải mọi API/gateway đều dùng Problem Details**. Lỗi có thể là JSON với schema riêng, văn bản, trang HTML do proxy tạo ra hoặc body rỗng.

Trong `exchange`:

1. Đọc **HTTP status từ response**, không coi trường `status` trong JSON là nguồn duy nhất.
2. Kiểm tra `Content-Type`, có thể chọn parser cho Problem Details hoặc error schema riêng.
3. Giới hạn byte đọc; **không giữ error body không giới hạn** để gắn vào exception.
4. Nếu parse error body thất bại, vẫn giữ thông tin **HTTP 422 + error-body invalid** thay vì đánh mất status.
5. Chuẩn hóa mã lỗi nghiệp vụ ổn định nếu contract có; đừng dựa vào toàn bộ chuỗi `detail` dễ thay đổi.
6. Không trả nguyên error body của upstream ra client bên ngoài nếu có thông tin nhạy cảm.

Đặc biệt, một response `200` với JSON sai schema vẫn là **lỗi contract/decoder hoặc dữ liệu**, không thể coi là thành công nghiệp vụ chỉ nhờ status.

## 12. Sự khác nhau về xử lý exception

| Hiện tượng | Với `retrieve` | Với `exchange` |
| --- | --- | --- |
| `200` + JSON hợp lệ | Message converter trả DTO | Callback tự đọc/parse hoặc trả raw result |
| `404` + error JSON | Status handler mặc định thường ném exception | Callback nhận `404` và tự quyết định |
| `429` + `Retry-After` | Thường là exception có status/headers | Callback đọc `429` và header, trả RateLimited hay ném lỗi tùy contract |
| `503` + body HTML | Thường lỗi HTTP đã được Spring gói | Callback đọc status/content type, quyết định cách giữ chẩn đoán |
| DNS/TLS không thành công | Transport exception | **Vẫn là transport exception**; callback không có response hợp lệ để phân loại |
| Body bị cắt khi đọc | Có thể lỗi decode/IO từ converter | Có thể lỗi IOException ngay trong callback |
| `204` không body | Body có thể `null` | Callback nên tạo kết quả no-content |

**Quan trọng:** `exchange` không có nghĩa nó “nuốt mọi exception”. Lỗi tạo URI, serialization request, network, TLS, timeout, stream read, và chính exception do callback ném vẫn có thể làm lời gọi thất bại.

Chọn `exchange` để **tự phân loại HTTP response**, không phải để ẩn lỗi network. Đừng bịa `status=500` khi client không nhận được HTTP status thực.

### 12.1. Không nuốt lỗi bằng một kết quả “success mặc định”

Ví dụ anti-pattern:

```java
// SAI: 404, 401, 429, 503 đều biến thành thành công giả.
String result = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) ->
                "SUCCESS");
```

Nếu sau đó nghiệp vụ nghĩ đã giữ hàng thành công, có thể phát sinh đơn hàng sai. `exchange` chỉ phù hợp khi callback thực hiện **quy tắc phân loại rõ ràng**.

## 13. Buffering, streaming và vòng đời ClientHttpResponse

`RestClient.exchange(...)` đưa response thô vào callback. Trong phần lớn trường hợp:

- Đọc status, headers và body **bên trong callback**.
- Trả **DTO**, `ResponseEntity<byte[]>` hoặc kiểu kết quả độc lập với stream.
- Không giữ `ClientHttpResponse` hoặc `InputStream` để dùng sau khi callback kết thúc.
- Đừng tùy tiện đóng response trước khi đọc dữ liệu cần dùng, và đừng giữ stream mở vượt lifecycle mà framework quản lý.

**Đường đi bình thường sẽ được Spring quản lý việc đóng response** sau khi callback hoàn tất; nếu dùng transport trực tiếp ngoài `RestClient`, bạn vẫn phải đóng response theo API transport đó. Không xem việc trả ra raw stream là một cách mặc định để tải file lớn.

### 13.1. Không đọc body hai lần

`response.getBody()` là stream. Nếu gọi:

```java
byte[] first = response.getBody().readAllBytes();
byte[] second = response.getBody().readAllBytes();
```

Thì lần đọc thứ hai **không mặc nhiên nhận lại nội dung**. Với body tiêu thụ một lần, nó có thể rỗng hoặc gây lỗi. Nếu cần parse và log cùng một payload nhỏ, hãy **đọc tối đa một lần vào buffer có giới hạn**, sau đó dùng bản đã lưu cho hai thao tác; vẫn phải redact trước khi log.

Khi response là file lớn hoặc stream dài hạn, cần cách xử lý streaming riêng trong scope callback/transport với giới hạn phù hợp. Không dùng `readAllBytes()` để xử lý dữ liệu không tin cậy.

### 13.2. Body rỗng và body bị cắt

Các trường hợp cần tách biệt:

- `204` có body rỗng: hợp lệ, không parse JSON.
- `200` với body rỗng nhưng contract yêu cầu JSON: **lỗi hợp đồng**.
- `200` có headers hợp lệ nhưng kết nối đứt giữa body: **chưa có kết quả đầy đủ**, dù đã thấy status thành công.
- `200` có JSON đúng cú pháp nhưng dữ liệu trái quy tắc miền nghiệp vụ: **không thể trả success**.

## 14. RestClient đồng bộ; exchange không giống WebClient.exchangeToMono

`RestClient` là client **đồng bộ**. Gọi `exchange` không làm I/O trở thành non-blocking; thread gọi vẫn thực thi quy trình HTTP cho đến khi callback hoàn thành hoặc lỗi.

| Khía cạnh | `RestClient.exchange` | `WebClient.exchangeToMono` |
| --- | --- | --- |
| Loại client | Spring HTTP client đồng bộ | Spring reactive HTTP client |
| Kiểu kết quả | Giá trị `T` do callback trả | `Mono<T>` |
| Đọc body | Qua `ClientHttpResponse`/`InputStream` của request factory | Qua `ClientResponse` và reactive body extractors |
| Xử lý status | Tự quyết định trong callback, không dùng status handlers của `retrieve` | Tự quyết định trong reactive lambda |
| Vòng đời | Theo callback/lifecycle response đồng bộ | Theo body consumption và reactive signal/cancellation |

Không sao chép `block()` vào request thread WebFlux hoặc trộn API `ClientResponse` của WebClient với `ClientHttpResponse` của RestClient. Dù hai API có tên gần nhau, **threading, backpressure, decoding và cancellation** khác nhau.

Khi hệ thống hiện tại đồng bộ, `RestClient.exchange` thường là lựa chọn rõ ràng để xử lý status đặc biệt. Nếu ứng dụng đã tổ chức reactive pipeline, hãy cân nhắc `WebClient`/`exchangeToMono` theo kiến trúc, không đổi chỉ vì tên `exchange`.

## 15. Request factory, timeout và việc chọn exchange không thay transport

`exchange` và `retrieve` là **hai cách xử lý response**, không phải hai loại transport. Chúng dùng cấu hình `RestClient` đã build, như:

- Base URL, URI builder, request headers và interceptors;
- `ClientHttpRequestFactory` và HTTP stack nền;
- Kết nối TCP, proxy, TLS, redirect, connection pooling;
- Connect timeout, read/response timeout và những giới hạn transport tương ứng;
- Message converter của Spring trong luồng `retrieve` hoặc khi ứng dụng chủ động dùng cơ chế chuyển đổi thích hợp.

Ví dụ cấu hình `RestClient` dùng JDK HttpClient thông qua request factory:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkClient);

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();
```

JDK `connectTimeout` không phải tổng deadline của mọi request. Timeout cho response và body phụ thuộc request factory/transport, phiên bản Spring và cấu hình tương ứng. Có thể dùng Apache HttpClient 5 với `HttpComponentsClientHttpRequestFactory` nếu cần pool/route limits; **không cấu hình Apache pool rồi kỳ vọng ảnh hưởng khi RestClient đang dùng JDK request factory**.

Với `exchange`, một callback đọc body chậm hoặc một server stream không kết thúc vẫn có thể giữ thread và tài nguyên. Đặt **ngân sách nghiệp vụ tổng**, không chỉ điều chỉnh một connect timeout.

## 16. Interceptors, status handlers và thứ tự trách nhiệm

Một số ứng dụng dùng interceptor để gắn:

- `Authorization` hoặc chữ ký request;
- `X-Request-ID` và `traceparent`;
- Header `Accept` và thông tin caller;
- Metrics, logging và trace.

**Interceptor không đồng nghĩa status handler.** Một interceptor quanh `execution.execute(...)` có thể thấy response status trước khi tầng `retrieve` áp dụng error handler, và vẫn có thể chạy cho request dùng `exchange`. Nhưng `exchange` không tự gọi các status handlers của `retrieve`.

```text
Client configuration + request
           |
           v
    Interceptor chain
           |
           v
     HTTP transport
           |
           v
    Response từ upstream
           |
           +--> retrieve: status handlers + converter
           |
           +--> exchange: callback tự xử lý
```

Đừng đặt các quy tắc retry trong nhiều tầng cùng lúc. Nếu interceptor tự gửi lại `POST` và gateway/service mesh cũng retry, một thao tác logic có thể tạo nhiều side effects. Status handler chỉ nên **phân loại HTTP response**, còn retry cần hợp đồng idempotency, giới hạn attempt, backoff và deadline.

### 16.1. Thứ tự default và request status handler

Khi dùng `retrieve`, status handlers khai báo riêng cho response có thể có ưu tiên trước default handlers theo cách Spring tổ chức. Nếu hai handler cùng khớp, thứ tự đăng ký có thể quyết định handler nào thực thi. Nên giữ **chính sách lỗi rõ ràng, không đăng ký nhiều handler chồng lấp** mà không có test xác nhận.

Với `exchange`, không kỳ vọng `defaultStatusHandler` đã cấu hình tại builder bắt lỗi cho bạn. Đây là khác biệt dễ bỏ sót khi refactor một endpoint từ `retrieve` sang `exchange`.

## 17. Tình huống thực tế: 429 và retry theo hợp đồng

Giả sử API Tồn kho trả:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 5
X-Request-ID: req-2c01

{"title":"Rate limit reached","status":429}
```

Với `retrieve().body(Stock.class)`, Spring thường ném exception HTTP có status và có thể có headers/body. Ứng dụng phải bắt và phân loại exception để biết đây là **rate limit**, không phải “không có tồn kho”.

Với `exchange`:

```java
StockReply reply = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            String retryAfter =
                    response.getHeaders().getFirst("Retry-After");

            byte[] bytes = readLimited(
                    response.getBody(), 64 * 1024);
            return new StockReply(
                    status, response.getHeaders().getETag(),
                    retryAfter, bytes);
        });

if (reply.status() == 429) {
    // Phân loại RateLimited và chuyển retry hint lên tầng policy.
    // Không tự retry vô hạn trong callback exchange.
}
```

`StockReply` và `readLimited` là những thành phần đã minh họa ở trên; đoạn này không phải chương trình độc lập. **Retry-After** là gợi ý, không tự trao quyền gửi lại một thao tác gây side effect. Với `GET` có thể cân nhắc retry giới hạn; với `POST` tạo thanh toán hay đơn hàng, cần idempotency/tra cứu trạng thái.

## 18. Tình huống thực tế: timeout khác HTTP 504

Hai hiện tượng có thể đều xuất hiện khi upstream chậm:

**Trường hợp A:** client nhận được response:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Upstream timed out","status":504}
```

Đây là **HTTP status 504 do một gateway/proxy có thể đã tạo**, không phải tự động là timeout exception của socket client. Với `exchange`, callback có thể thấy `response.getStatusCode().value() == 504` và error body. Với `retrieve`, mặc định status handler có thể chuyển nó thành exception.

**Trường hợp B:** DNS thất bại, TLS handshake lỗi hoặc kết nối bị reset **trước khi nhận HTTP response**. Khi đó **không có status HTTP 504 để đọc**; dù dùng `retrieve` hay `exchange`, tầng transport báo lỗi. Không dùng một `catch` chung để tạo status giả `500` hoặc `504`.

Để phân tích, cần log được **tên upstream, HTTP method, loại lỗi, thời gian đã chờ và correlation ID**, tránh log credential hay full URI nhạy cảm.

## 19. Kiểm thử retrieve và exchange bằng MockRestServiceServer

Spring Test có `MockRestServiceServer` để mô phỏng request/response ở mức `RestClient`. Với phiên bản Spring phù hợp, có thể bind trực tiếp vào `RestClient.Builder`.

Ví dụ JUnit 5 kiểm tra `exchange` giữ status `404`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class ExchangeStatusTest {

    @Test
    void exchangeCanRead404WithoutDefaultStatusException() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.com");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo(
                        "https://inventory.example.com/v1/stocks/MISSING"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.NOT_FOUND)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"code\":\"SKU_NOT_FOUND\"}"));

        int status = client.get()
                .uri("/v1/stocks/{sku}", "MISSING")
                .exchange((request, response) ->
                        response.getStatusCode().value());

        assertEquals(404, status);
        server.verify();
    }
}
```

Test trên chứng minh `exchange` **cho phép callback đọc 404** mà không bị default status handler của `retrieve` chặn. Nó chưa kiểm tra body, validation hay transport timeout: cần test bổ sung.

### 19.1. Test đối chứng với retrieve

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.springframework.web.client.HttpClientErrorException;

// Với server mock được cấu hình trả 404:
assertThrows(HttpClientErrorException.NotFound.class,
        () -> client.get()
                .uri("/v1/stocks/{sku}", "MISSING")
                .retrieve()
                .body(String.class));
```

**Đây là phần đối chứng về mặt ý tưởng, không phải phần nối chạy trực tiếp sau test trước:** mock server phải đăng ký một **expectation riêng** cho request mới. Nếu chỉ đăng ký một expectation 404 rồi gọi cả `exchange` và `retrieve`, test sẽ thất bại vì có hai request nhưng một expectation.

### 19.2. Ma trận kiểm thử nên có

| Kịch bản | `retrieve` | `exchange` |
| --- | --- | --- |
| `200` JSON đúng | DTO hợp lệ | Callback đọc 200 và body, parse/validate |
| `201` + `Location` | `toEntity` giữ metadata | Callback trả Created với Location |
| `202` + job ID | Body hoặc entity tùy contract | Không báo tác vụ đã hoàn tất |
| `204` rỗng | Không cố dùng DTO bắt buộc | Trả SuccessWithoutBody |
| `304` | Cần policy cache phù hợp | Không parse body, dùng cache nếu có |
| `404` | Mặc định exception HTTP | Trả NotFound hoặc exception riêng |
| `429` + `Retry-After` | Bắt HTTP exception, đọc header | Trả RateLimited với retry hint |
| `503` + Problem Details | Bắt exception và parse error body có giới hạn | Phân loại status, content type và body |
| `200` body bị cắt | Lỗi đọc/decoder | Lỗi đọc stream trong callback |
| Body quá lớn | Cần giới hạn converter/transport | Callback đọc giới hạn, không `readAllBytes` vô điều kiện |
| DNS/TLS/timeout | Lỗi transport | Lỗi transport, callback có thể chưa chạy |
| Default status handler tùy biến | Áp dụng theo `retrieve` | Không tự áp dụng trong `exchange` |

## 20. Kiểm thử thực tế transport và tài nguyên

`MockRestServiceServer` chủ yếu kiểm tra **logic request/response**, không chứng minh TCP timeout, TLS, proxy, connection pool hay body bị cắt thật. Với các điều kiện đó, cần **HTTP test server có socket thực** hoặc test proxy/gateway có kiểm soát.

Các tình huống quan trọng:

1. Server nhận request nhưng trì hoãn response headers, để xem **read/response timeout** của request factory.
2. Gateway trả `504` sớm hơn timeout client, để kiểm tra phân loại **HTTP response** chứ không phải IOException.
3. Server gửi `200` + headers rồi đóng kết nối giữa body, để kiểm tra **không báo thành công** khi dữ liệu chưa đủ.
4. Server trả error body lớn hơn giới hạn, để kiểm tra cắt/dừng và release tài nguyên.
5. Nhiều request đồng thời gây **pool lease wait** trong Apache HttpClient 5, để nhận diện bottleneck không phải backend.
6. `POST` được xử lý nhưng response mất, để chắc chắn adapter **không retry tạo trùng** nếu thiếu idempotency.
7. Interceptor thêm token/request ID, để kiểm tra cả `retrieve` lẫn `exchange` nhận đúng headers theo ngữ cảnh.

Khi test, đo số request backend thực nhận và số attempt. Không chỉ đo một elapsed time bằng `Thread.sleep` rồi kết luận đó là connect/read timeout; phải tạo **pha mạng cụ thể** và xem loại lỗi thực.

## 21. Bảo mật và observability khi dùng exchange

Vì `exchange` có thể truy cập cả raw body, người viết adapter dễ muốn lưu **toàn bộ response** để chẩn đoán. Đây là rủi ro khi API trả thông tin cá nhân, session cookie hoặc nội dung thanh toán.

Chính sách quan sát nên gồm:

- Ghi **HTTP status**, tên upstream, method, route chuẩn hóa, thời gian thực thi và request/trace ID;
- Phân biệt **HTTP 4xx/5xx** với lỗi DNS/TLS/connect/read timeout và lỗi decode;
- Chỉ ghi error code ổn định theo contract; không dùng nguyên `detail`/body không tin cậy làm metric label;
- Giới hạn byte được lưu và **redact `Authorization`, `Cookie`, `Set-Cookie`, API key, PII**;
- Tách metric cho lỗi parse/schema, vì một response `200` vẫn có thể chứa dữ liệu sai;
- Quan sát số lần retry ở cả client/gateway/service mesh nếu hệ thống có nhiều hop.

**Cẩn trọng với redirect:** nếu request có Bearer token của API A, không mặc nhiên truyền credential đó sang mọi host do `Location` chỉ tới. Cấu hình redirect và auth ở request factory/interceptor theo trust boundary; `exchange` không thay thế chính sách bảo mật transport.

## 22. Những hiểu nhầm phổ biến

| Hiểu nhầm | Sự thật cần nhớ |
| --- | --- |
| “`retrieve().body(...)` và `exchange(...)` khác nhau chỉ ở cú pháp.” | `retrieve` dùng status handlers và converters; `exchange` trao quyền tự xử lý raw response. |
| “Muốn đọc ETag thì bắt buộc dùng exchange.” | `retrieve().toEntity(...)` đã cung cấp status, headers và body. |
| “`exchange` tự ném exception cho mọi 4xx/5xx.” | Không áp dụng status handlers của `retrieve`; callback tự quyết định. |
| “`exchange` bỏ qua mọi lỗi.” | Lỗi transport, TLS, decode và lỗi do callback ném vẫn xảy ra. |
| “Đã đặt `defaultStatusHandler` thì exchange cũng tự áp dụng.” | Status handler thuộc cơ chế `retrieve`; `exchange` không tự áp dụng. |
| “`onStatus` có thể tự biến `404` thành `Optional.empty()`.” | Handler xử lý status; nếu trả bình thường, bước đọc body vẫn tiếp tục. Muốn kết quả có nhiều nhánh, thiết kế rõ loại kết quả. |
| “Body 204/304 rỗng là server bị lỗi.” | Đây là những status có ngữ nghĩa không có content. |
| “Có HTTP 200 nghĩa là dữ liệu chắc chắn hợp lệ.” | Cần validate Content-Type, schema và quy tắc nghiệp vụ. |
| “Response status 504 nghĩa là client timeout.” | `504` là HTTP response; timeout cục bộ thường là lỗi I/O không có status. |
| “Có thể trả InputStream từ callback rồi đọc sau.” | Lifecycle response có thể kết thúc sau callback; phải tiêu thụ/thiết kế tài nguyên an toàn. |
| “`readAllBytes` luôn an toàn cho error body.” | Body từ upstream có thể rất lớn, cần giới hạn và redact. |
| “RestClient.exchange là non-blocking như WebClient.” | `RestClient` là synchronous client; `WebClient` dùng reactive pipeline. |
| “Dùng exchange là có thể retry POST bất cứ khi nào gặp 503.” | Retry phải xét idempotency, deadline, số attempt và contract. |

## 23. Checklist chọn retrieve hay exchange

Trước khi chọn API cho một endpoint, hãy trả lời:

1. **Có cần DTO thành công thông thường và cơ chế lỗi 4xx/5xx mặc định không?** Nếu có, ưu tiên `retrieve().body(...)`.
2. **Có cần status/headers của response thành công?** Cân nhắc `retrieve().toEntity(...)` trước khi dùng `exchange`.
3. **Có cần ánh xạ một số status lỗi thành exception đặc biệt?** `retrieve().onStatus(...)` có thể đủ.
4. **Có cần phân loại đồng thời `200`, `204`, `404`, `429`, `503` thành các kết quả có kiểu?** `exchange` thường rõ ràng hơn.
5. **Có đang phụ thuộc `defaultStatusHandler`?** Nếu chuyển sang `exchange`, phải viết lại và test **toàn bộ policy status**.
6. **Có giới hạn body và biết cách đọc stream an toàn không?** Nếu chưa, đừng dùng `readAllBytes` vô điều kiện.
7. **Có phân biệt HTTP error với transport/decode/business error không?** Đừng tạo status giả khi server không phản hồi.
8. **Timeout, proxy, TLS, pool, retry thuộc đâu?** Xem request factory, interceptor và kiến trúc operation; không coi `exchange` là cấu hình transport.
9. **Có cơ chế idempotency cho POST nếu response bị mất không?** Hủy/timeout không bảo đảm server chưa commit.
10. **Đã kiểm thử status handler, body lifecycle và network fault chưa?** Dùng mock-level test cùng test server thực.

## 24. Tổng kết

**`retrieve()`** là con đường ngắn gọn để lấy DTO với status handlers và message converters của Spring. Khi muốn giữ metadata của response thành công, **`retrieve().toEntity(...)`** thường là giải pháp đơn giản nhất. **`onStatus(...)`** cho phép thay đổi cách xử lý một số status cụ thể mà vẫn giữ mô hình retrieve.

**`exchange(...)`** phù hợp khi cần **điều khiển toàn bộ cách diễn giải response**: đọc status, headers, body; chuyển `404` thành NotFound, `429` thành RateLimited, `202` thành Accepted, hoặc giữ error body có giới hạn để phân loại. Đổi lại, các status handlers của `retrieve` không tự chạy; callback phải xử lý đủ status, body, lỗi decode và lifecycle.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, lựa chọn đúng giữa `retrieve` và `exchange` phải đi cùng thiết kế URI/header/body, timeout và connection pool ở transport, xác thực an toàn, retry có idempotency, quan sát và kiểm thử mạng bất thường. **Mục tiêu không phải lúc nào cũng lấy được một DTO, mà là giữ đủ thông tin để ứng dụng đưa ra quyết định đúng trước mọi loại response.**
