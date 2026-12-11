# Phân biệt HTTP error, lỗi kết nối, timeout và lỗi giải mã

Khi gọi dịch vụ bên ngoài, ứng dụng thường chỉ hiển thị một thông báo chung: “Không gọi được API”. Cách diễn đạt đó che giấu bốn tình huống rất khác nhau: **máy chủ đã trả một HTTP status biểu thị lỗi**, **không thiết lập hoặc duy trì được kết nối**, **lời gọi không hoàn tất trong thời gian cho phép**, hoặc **đã nhận response nhưng không thể giải mã dữ liệu**. Mỗi tình huống có bằng chứng, khả năng retry, tác động nghiệp vụ và cách quan sát riêng.

Bài học thuộc chương **Phản hồi và lỗi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: phân biệt lỗi ở ranh giới mạng/HTTP/dữ liệu, xử lý bằng Java 21 `HttpClient`, Spring Framework `RestClient`/`WebClient`, chọn timeout/retry, lưu thông tin chẩn đoán và kiểm thử mạng bất thường.

Xuyên suốt bài, hãy hình dung `OrderService` truy vấn tồn kho và thu tiền qua HTTP. Nếu `GET /stock` trả `503`, điều đó khác với `GET` bị DNS error. Nếu `POST /payments` bị timeout, càng không thể kết luận cổng thanh toán chưa thu tiền. **Phân loại lỗi đúng là điều kiện để xử lý nghiệp vụ đúng.**

## 1. Phân loại trước hết theo bằng chứng mà client có

Có thể chia lỗi thành hai nhánh: **đã có HTTP response đáng tin cậy ở phía client** hoặc **không hoàn tất được giao dịch HTTP ở mức client**.

```mermaid
flowchart TD
    A["HTTP client gọi dịch vụ ngoài"] --> B{"Có HTTP response hoàn chỉnh theo API đang dùng?"}
    B -- "Có" --> C{"Status và body thế nào?"}
    C -- "4xx / 5xx" --> D["HTTP error: lưu status, headers, body lỗi"]
    C -- "2xx, body sai" --> E["Lỗi giải mã hoặc hợp đồng dữ liệu"]
    C -- "2xx, body hợp lệ" --> F["Kiểm tra kết quả nghiệp vụ"]
    B -- "Không" --> G{"Điều gì xảy ra?"}
    G -- "DNS / TCP / TLS / reset" --> H["Lỗi kết nối / truyền thông"]
    G -- "Quá thời gian cho phép" --> I["Timeout"]
    G -- "Body đang đọc bị cắt" --> J["Lỗi I/O khi đọc response"]
```

Sơ đồ là **mô hình cho xử lý lỗi**, không phải khẳng định mọi exception phản ánh chính xác một giai đoạn duy nhất. Trong thực tế, thư viện HTTP có thể nhận được status line rồi gặp lỗi khi đọc body; phương thức trả response hoàn chỉnh có thể **ném exception trước khi trả đối tượng response cho code gọi**. Cần xem kiểu exception, nguyên nhân gốc và mức thông tin thư viện còn giữ lại.

| Nhóm | Ví dụ | Client biết chắc điều gì? | Điều không thể tự suy ra |
|---|---|---|---|
| **HTTP error** | `400`, `401`, `404`, `429`, `503` | Đã nhận response mang status và thường có headers/body | Mọi `4xx` đều do user; mọi `5xx` đều có thể retry; thao tác có chắc chưa diễn ra |
| **Lỗi kết nối/truyền thông** | DNS failure, TCP refused, TLS handshake failure, connection reset | Không hoàn tất một lần trao đổi HTTP bình thường | Request chắc chắn chưa đến hoặc chưa được xử lý |
| **Timeout** | Connect timeout, response timeout, deadline hết hạn | Một giai đoạn hay toàn bộ lời gọi vượt giới hạn thời gian | Server chắc chắn không xử lý hoặc đã rollback |
| **Lỗi giải mã** | JSON hỏng, charset sai, body rỗng ngoài hợp đồng | Có dữ liệu nhưng client không diễn giải được đúng contract | Dữ liệu đó tương đương lỗi `500` hay nghiệp vụ thất bại |
| **Lỗi nghiệp vụ** (bổ sung) | `200` với trạng thái `DECLINED` | HTTP và có thể cả JSON đều hợp lệ | Thao tác nghiệp vụ thành công chỉ vì HTTP status là `200` |

**Chẩn đoán dựa trên bằng chứng, không chỉ tên exception.** Ví dụ `504 Gateway Timeout` là **HTTP response từ gateway**, khác với `HttpTimeoutException` do client chờ quá lâu và không nhận được response hoàn chỉnh.

## 2. HTTP error: có response, status mang ngữ nghĩa

HTTP status là kết quả của xử lý request ở tầng HTTP. Mã `4xx` và `5xx` thường được coi là phản hồi lỗi, nhưng API vẫn có thể định nghĩa chúng như các nhánh nghiệp vụ dự kiến.

### 2.1. Không gom toàn bộ 4xx thành “request sai”

| HTTP status | Ý nghĩa phổ biến | Xử lý phù hợp ở client |
|---|---|---|
| `400 Bad Request` | Request không hợp lệ theo server | Xem URI, headers, body, schema; retry y nguyên thường vô ích |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực | Có thể làm mới token theo chính sách; không retry vô hạn |
| `403 Forbidden` | Server từ chối quyền truy cập | Kiểm tra quyền và phạm vi token; không cố retry nguyên trạng |
| `404 Not Found` | Tài nguyên hoặc route không tìm thấy | Có thể là “không có SKU” hợp lệ, cũng có thể URL cấu hình sai |
| `409 Conflict` | Xung đột trạng thái tài nguyên | Có thể cần đồng bộ/đối soát; không tự ghi đè dữ liệu |
| `412 Precondition Failed` | Điều kiện như `If-Match` không còn đúng | Đọc lại phiên bản rồi quyết định thay đổi theo nghiệp vụ |
| `415 Unsupported Media Type` | Server không chấp nhận representation hoặc content coding đã gửi | Sửa `Content-Type`/`Content-Encoding`; không retry y nguyên |
| `422 Unprocessable Content` | Cú pháp có thể hợp lệ nhưng nội dung không thể xử lý theo ngữ nghĩa | Hiển thị/chuẩn hóa lỗi validation đúng contract |
| `429 Too Many Requests` | Server đang giới hạn lưu lượng | Giảm tốc độ, cân nhắc `Retry-After` và deadline |

Một `404` ở `GET /products/{sku}` có thể ánh xạ thành `ProductNotFound`, trong khi cùng status ở `POST /v1/payments` có thể là **sai endpoint hoặc sai version**. Không ánh xạ status chỉ dựa vào chữ số: cần ngữ cảnh method, endpoint và hợp đồng API.

### 2.2. 5xx là lỗi phía server/gateway, nhưng không đảm bảo retry an toàn

| HTTP status | Điểm cần chú ý |
|---|---|
| `500 Internal Server Error` | Upstream báo lỗi xử lý chung; thao tác có tác dụng phụ có thể đã bắt đầu |
| `502 Bad Gateway` | Gateway nhận response không hợp lệ từ upstream; client vẫn **có HTTP response** |
| `503 Service Unavailable` | Server quá tải/bảo trì; có thể kèm `Retry-After` |
| `504 Gateway Timeout` | Gateway hết thời gian chờ upstream; **không phải timeout exception ở client** |

Ví dụ proxy trả `504` sau khi cổng thanh toán đã nhận lệnh thu tiền nhưng response không đến kịp gateway. Client nhận được status lỗi, song trạng thái thanh toán vẫn có thể **chưa xác định**. Retry `POST` vô điều kiện có nguy cơ thu tiền hai lần.

### 2.3. Giữ thông tin response lỗi

Một response lỗi có thể gồm:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
X-Request-Id: req-7f82

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too many requests",
  "status": 429,
  "detail": "Rate limit exceeded"
}
```

Client nên giữ **status**, các header có ích như `Retry-After` và request ID, cùng thông tin lỗi an toàn để chẩn đoán. Trường `status` trong JSON của Problem Details là dữ liệu body, **không thay thế HTTP status line**. Nếu body lỗi bị cắt, sai JSON hoặc media type không phù hợp, client vẫn cần giữ **status HTTP gốc** thay vì chuyển toàn bộ thành “lỗi parse JSON” làm mất `429`.

**Không giả định error body luôn là JSON.** Gateway có thể trả `502 text/html`, server có thể trả lỗi không có body hoặc trả `application/problem+json` trong khi response thành công dùng `application/json`.

## 3. Lỗi kết nối và truyền thông: không hoàn tất request/response

Một HTTP call cần nhiều công đoạn trước khi ứng dụng xử lý response:

```text
Dựng URI / xác thực
       ↓
DNS (nếu cần)
       ↓
Lấy kết nối tái sử dụng hoặc tạo TCP mới
       ↓
TLS handshake (với HTTPS, nếu cần)
       ↓
Gửi headers / body request
       ↓
Server xử lý
       ↓
Nhận status / headers / body
       ↓
Giải mã nội dung
```

Các giai đoạn có thể bị hỏng theo những cách khác nhau:

| Sự cố | Triệu chứng thường gặp | Hướng điều tra |
|---|---|---|
| DNS không phân giải | Không tìm được địa chỉ host | Hostname, DNS resolver, cấu hình môi trường, mạng nội bộ |
| TCP connection refused | Đích từ chối kết nối mới | Host/port, firewall, ứng dụng có lắng nghe không |
| Network unreachable / reset | Đường mạng không thông hoặc kết nối bị ngắt | Routing, NAT, proxy, load balancer, kết nối idle bị đóng |
| TLS handshake/certificate failure | Không thiết lập được kênh HTTPS tin cậy | CA/trust store, hostname, chứng chỉ, phiên bản TLS, mTLS |
| Kết nối ngắt khi upload | Request body chưa truyền xong ở phía client | Upstream đã nhận bao nhiêu byte, proxy đóng kết nối, retry safety |
| Kết nối ngắt khi download | Response body không hoàn chỉnh | Không parse partial JSON thành dữ liệu hợp lệ |
| Connection pool cạn/đang chờ | Request không lấy được slot để gửi trong thời gian dự kiến | Pool size, giới hạn đồng thời, downstream chậm, leak tài nguyên |

Không phải thư viện nào cũng báo “connect failure” bằng cùng exception. Cũng không nên giả định **lỗi kết nối đồng nghĩa server chưa xử lý**: với một kết nối đã tồn tại, request có thể đã được gửi, server xử lý xong, rồi đường truyền mới bị ngắt khi trả response. Dựa vào **giai đoạn quan sát được** và nghiệp vụ để đánh giá khả năng retry.

### TLS error khác HTTP 401/403

Một certificate failure xuất hiện **trước khi có HTTP response ứng dụng**, trong khi `401`/`403` là status HTTP từ server. Thay token không sửa được TLS trust error; tắt xác thực chứng chỉ để “fix” SSL là không an toàn. Lỗi TLS cần kiểm tra cấu hình trust store, chứng chỉ, tên host, mTLS, proxy và đường kết nối.

## 4. Timeout: có giới hạn chờ nhưng không có kết luận nghiệp vụ

Timeout là một **chính sách giới hạn thời gian**. Khi hết hạn, client ngừng chờ hoặc hủy thao tác theo khả năng thư viện/transport. Timeout không phải bằng chứng server đã rollback request.

### 4.1. Phân biệt các loại thời gian chờ

| Loại giới hạn | Phạm vi thường gặp | Ví dụ |
|---|---|---|
| **Connect timeout** | Lập kết nối mới tới đích, tùy transport có thể có các pha riêng | TCP connect không thành trong 500 ms |
| **Response/read timeout** | Chờ phản hồi hoặc chờ bytes đến trong khoảng nào đó theo transport | Không có dữ liệu response trong 2 s |
| **Request timeout** | Một HTTP exchange theo định nghĩa cụ thể của thư viện | `HttpRequest.Builder.timeout(...)` của JDK |
| **Connection-pool acquisition timeout** | Chờ một kết nối được cấp từ pool | Pool bận, hết chỗ trước khi gửi |
| **Total deadline** | Ngân sách cho nghiệp vụ, gồm mọi call, serialize, retry, backoff | Luồng đặt hàng phải kết thúc trong 1,5 s |
| **Reactive pipeline timeout** | Thời gian subscription chờ tín hiệu theo toán tử | Reactor `Mono.timeout(Duration)` |

Tên option như “readTimeout” hay “responseTimeout” **không đồng nhất** giữa JDK HttpClient, Spring request factory và Reactor Netty. Cần kiểm tra định nghĩa của transport thực tế đang dùng, tránh suy ra chúng đều là deadline toàn luồng.

Ví dụ đặt hàng có ngân sách 1.500 ms:

```text
Validate request + DB:             250 ms
Inventory call lần 1:              350 ms
Backoff hợp lệ:                    100 ms
Inventory call lần 2:              350 ms
Thanh toán + hoàn tất nội bộ:       350 ms
Dự phòng:                          100 ms
Tổng:                            1.500 ms
```

Nếu mỗi call có timeout riêng 2 giây, chỉ một lần gọi chậm đã có thể phá hỏng ngân sách 1,5 giây. Deadline tổng phải được theo dõi qua từng bước; một retry mới chỉ được thực hiện nếu còn đủ thời gian hợp lý.

### 4.2. Timeout sau POST có thể là kết quả chưa xác định

```mermaid
sequenceDiagram
    participant O as OrderService
    participant P as Payment API
    O->>P: POST /payments (idempotency-key: order-901)
    P->>P: Ghi nhận giao dịch thu tiền
    P--xO: Response bị mất hoặc về quá muộn
    Note over O: Client bị timeout
    Note over P: Thanh toán có thể đã thành công
    O->>P: GET /payments/by-key/order-901
    P-->>O: Trạng thái giao dịch theo contract
```

Cách xử lý đúng phụ thuộc API:

- Có **idempotency key** được đối tác hỗ trợ: giữ nguyên khóa cho cùng một ý định giao dịch; chỉ retry theo chính sách của đối tác.
- Có **API truy vấn trạng thái**: đối soát trước khi thay đổi trạng thái đơn hàng.
- Có callback/webhook: xử lý kết quả cuối cùng, kiểm tra tính hợp lệ và chống xử lý lặp.
- Không có cơ chế xác minh: giữ trạng thái nghiệp vụ **UNKNOWN/PENDING**, cảnh báo và xử lý theo quy trình đối soát; không suy ra `FAILED` chỉ vì timeout.

Điều này áp dụng cả khi đã nhận `502`/`504` và khi không có response. Cần phân biệt lỗi kỹ thuật với **mức độ chắc chắn về tác dụng phụ**.

## 5. Lỗi giải mã: nhận dữ liệu nhưng chưa dùng được

Lỗi giải mã (*decoding/deserialization failure*) xảy ra khi client cố chuyển response bytes sang kiểu dữ liệu cần dùng, nhưng không thành công. Nó khác với HTTP error: status có thể là `200 OK`, song body không đúng hợp đồng.

### 5.1. Bốn tầng cần kiểm tra

1. **Có body hay không?** `204 No Content` và response của `HEAD` thường không có content; `200` có body rỗng có thể sai contract nếu endpoint bắt buộc trả DTO.
2. **Media type đúng không?** Client mong `application/json` nhưng nhận `text/html` từ proxy hoặc `application/octet-stream`.
3. **Cú pháp/charset/codec đúng không?** JSON hỏng, UTF-8 không hợp lệ theo chính sách parser, response bị cắt, gzip giải nén thất bại.
4. **Schema/ngữ nghĩa đúng không?** JSON hợp lệ nhưng thiếu trường bắt buộc, số âm khi nghiệp vụ chỉ chấp nhận số không âm, trường `sku` không khớp request.

| Response | HTTP status | Vấn đề chính |
|---|---|---|
| `{"sku":"A","available":5}` | `200` | Có thể thành công sau khi validate |
| `{bad-json` | `200` | **Decode/syntax error** |
| `<html>Upstream error</html>` với `Content-Type: text/html` | `200` | **Content-type mismatch** / vi phạm hợp đồng |
| `{"sku":"A","available":-7}` | `200` | **Schema/nghiệp vụ không hợp lệ** dù JSON parse được |
| Empty body | `200` | **Missing payload** nếu contract yêu cầu dữ liệu |
| No content | `204` | Có thể thành công hợp lệ; không ép parse JSON |
| Body JSON lỗi trả cùng `503` | `503` | **HTTP error gốc**; decode error của error-body là thông tin phụ |

Một lỗi deserialize không nên được “sửa” bằng cách trả đối tượng mặc định `available=0`: user sẽ nhận kết luận “hết hàng” dù hệ thống thực sự không đọc được dữ liệu. Hãy định nghĩa loại lỗi tích hợp riêng và bảo toàn nguyên nhân.

### 5.2. Decoder không phải validator nghiệp vụ

Jackson hoặc codec có thể tạo object `Stock(String sku, Integer available)` mà `available == null` nếu trường bị thiếu, tùy cấu hình. Sau deserialize, hãy kiểm tra điều kiện bắt buộc thay vì coi “không ném exception” là đã đúng:

```java
public record Stock(String sku, Integer available) {
    public Stock {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku bắt buộc");
        }
        if (available == null || available < 0) {
            throw new IllegalArgumentException(
                    "available phải là số nguyên không âm");
        }
    }
}
```

Nếu một response có `status=200` nhưng schema sai, đó là lỗi contract giữa client và server. Có thể cảnh báo và mở circuit breaker trong tình huống phù hợp, nhưng **retry nguyên trạng thường không giải quyết** lỗi schema ổn định.

## 6. Bảng phân loại theo JDK, Spring RestClient và WebClient

Tên exception khác nhau theo thư viện; chính sách ứng dụng cần dựa trên **loại lỗi thực chất**.

| Nhóm lỗi | JDK `HttpClient` (Java 21) | Spring Framework 6.1 `RestClient` | Spring Framework 6.1 `WebClient` |
|---|---|---|---|
| Nhận HTTP `404`/`503` | `HttpResponse.statusCode()`; `send` không tự ném exception vì status | `retrieve()` mặc định ném nhóm `RestClientResponseException`, thường `HttpClientErrorException`/`HttpServerErrorException` | `retrieve()` mặc định phát tín hiệu `WebClientResponseException` |
| DNS/TCP/TLS/reset | `IOException` và các nguyên nhân cụ thể | Thường qua `ResourceAccessException` với underlying cause; tùy transport | Thường qua `WebClientRequestException` với underlying cause; tùy connector |
| Connect timeout | `HttpConnectTimeoutException` (thuộc nhóm `HttpTimeoutException`) | Ngoại lệ I/O theo request factory, xem cause | Có thể là cause của `WebClientRequestException` hoặc timeout từ connector |
| Request/response timeout | `HttpTimeoutException` hoặc IOException thích hợp | Timeout của request factory/transport, cần xem cause | Timeout do connector hoặc `TimeoutException` từ Reactor `timeout()` |
| JSON parse/decode | Thư viện JSON được dùng thêm như Jackson; không có parser JSON tích hợp trong `HttpClient` | Lỗi message converter/deserialize, thường thuộc họ `RestClientException` hoặc nguyên nhân chuyển đổi | `DecodingException`/`CodecException` hoặc nguyên nhân trong reactive pipeline |
| JSON đúng nhưng sai quy tắc nghiệp vụ | Exception validation của ứng dụng | Exception validation của ứng dụng | Exception validation của ứng dụng dưới dạng error signal |

Một số lưu ý quan trọng:

- `RestClientResponseException` mang status, headers, response body theo cơ chế Spring. Nó là con của `RestClientException`, vì vậy **bắt loại cụ thể trước**.
- `ResourceAccessException` thường bọc lỗi I/O của transport, không có nghĩa mọi `ResourceAccessException` đều là “TCP refused”. Kiểm tra `cause` khi cần phân biệt TLS, connect timeout hay reset.
- `WebClientResponseException` gắn với response HTTP; `WebClientRequestException` gắn với request/transport. Không nên gom cả hai vào một `onErrorResume(e -> Mono.empty())`, vì mất nguyên nhân.
- `TimeoutException` có thể được tạo bởi một toán tử reactive bên ngoài HTTP transport. Cần biết timeout được đặt ở đâu để phân loại hợp lý.
- Khi dùng `BodyHandlers.ofString()`, JDK có thể trả chuỗi đã decode theo charset mà handler áp dụng; để **kiểm tra content type, kích thước và dữ liệu gốc** có chủ đích, có thể dùng `BodyHandlers.ofByteArray()` và giải mã ở adapter.

## 7. Ví dụ Java 21: tách HTTP status, transport timeout và JSON decoding

Đoạn sau cho thấy **ranh giới của một HTTP adapter**: chỉ bắt lỗi mạng trong vùng `send()`, sau đó kiểm tra status, media type, và giải mã/validate body ở vùng riêng. Jackson là dependency bổ sung do ứng dụng cung cấp, không phải phần tích hợp sẵn của JDK `HttpClient`.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public final class InventoryJdkGateway {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private final ObjectMapper mapper = new ObjectMapper();

    public Stock getStock(String sku) {
        String encodedSku =
                URLEncoder.encode(sku, StandardCharsets.UTF_8);

        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + encodedSku);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<byte[]> response;
        try {
            response = http.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());
        } catch (HttpConnectTimeoutException ex) {
            throw new DownstreamTimeout("CONNECT_TIMEOUT", ex);
        } catch (HttpTimeoutException ex) {
            throw new DownstreamTimeout("REQUEST_TIMEOUT", ex);
        } catch (IOException ex) {
            throw new DownstreamTransportFailure(ex);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new DownstreamTransportFailure(ex);
        }

        // Status là kết quả của HTTP; đừng gửi mọi body vào JSON decoder.
        if (response.statusCode() != 200) {
            throw new DownstreamHttpFailure(response.statusCode());
        }

        String contentType = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .split(";", 2)[0]
                .trim()
                .toLowerCase(Locale.ROOT);
        if (!contentType.equals("application/json")) {
            throw new DownstreamDecodeFailure(
                    "Expected application/json, got " + contentType,
                    null);
        }

        if (response.body().length == 0) {
            throw new DownstreamDecodeFailure("Empty body", null);
        }

        try {
            Stock stock = mapper.readValue(response.body(), Stock.class);
            if (stock.sku() == null || stock.available() == null
                    || stock.available() < 0
                    || !stock.sku().equals(sku)) {
                throw new DownstreamDecodeFailure(
                        "Invalid stock contract", null);
            }
            return stock;
        } catch (JsonProcessingException ex) {
            throw new DownstreamDecodeFailure("Invalid JSON", ex);
        }
    }

    public record Stock(String sku, Integer available) {}

    public static final class DownstreamHttpFailure
            extends RuntimeException {
        public final int status;
        public DownstreamHttpFailure(int status) {
            super("Inventory HTTP " + status);
            this.status = status;
        }
    }

    public static final class DownstreamTransportFailure
            extends RuntimeException {
        public DownstreamTransportFailure(Throwable cause) {
            super("Inventory transport failure", cause);
        }
    }

    public static final class DownstreamTimeout
            extends RuntimeException {
        public DownstreamTimeout(String phase, Throwable cause) {
            super("Inventory " + phase, cause);
        }
    }

    public static final class DownstreamDecodeFailure
            extends RuntimeException {
        public DownstreamDecodeFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

**Điểm chính của ví dụ:**

1. JDK `send()` **trả response cho HTTP `404`/`503`** khi trao đổi hoàn tất; lỗi status do adapter quyết định.
2. `HttpConnectTimeoutException` được bắt **trước** `HttpTimeoutException` vì nó là subtype.
3. `IOException` được bắt riêng quanh `send()`. Nếu đưa `mapper.readValue(...)` vào chung khối `try` rồi bắt `IOException` chung, lỗi parse JSON (vốn có thể là subtype của `IOException`) dễ bị phân loại nhầm thành **lỗi mạng**.
4. `InterruptedException` cần khôi phục interrupt flag, không lặng lẽ bỏ qua việc hủy tác vụ.
5. Mã kiểm tra media type đơn giản theo contract JSON; trong ứng dụng tổng quát nên dùng parser media type đúng cú pháp và giới hạn kích thước response.
6. Lỗi hợp đồng dữ liệu được phát hiện **sau** JSON parse, không bị gộp vào HTTP status error.
7. Ví dụ không tự retry. Retry là quyết định của adapter/chính sách nghiệp vụ dựa trên loại lỗi và tính idempotent.

Để đơn giản, ví dụ phân loại mọi status khác `200` thành `DownstreamHttpFailure`. Trong thực tế `404` có thể được ánh xạ thành “không tìm thấy SKU”, `304` hoặc `204` có thể hợp lệ ở endpoint khác; không sao chép quy tắc `status != 200` cho mọi API.

Việc giữ nguyên `HttpResponse<byte[]>` cũng giúp đọc status, headers và body lỗi theo hợp đồng. Khi parse body lỗi, phải giới hạn độ dài và **không để lỗi decode body lỗi che mất status HTTP gốc**.

## 8. Spring Framework 6.1 RestClient: catch response error trước transport error

Với `RestClient` trong ứng dụng Spring Boot 3.3, `retrieve()` có cơ chế mặc định báo lỗi HTTP `4xx`/`5xx`. Trong mã tích hợp, có thể nhận body dạng bytes trước, sau đó giải mã trong một hàm riêng để giữ rõ ranh giới lỗi.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Service
public class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public byte[] fetchStockBytes(String rawSku) {
        try {
            ResponseEntity<byte[]> response = client.get()
                    .uri(uri -> uri.path("/v1/stock")
                            .queryParam("sku", rawSku)
                            .build())
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .toEntity(byte[].class);

            byte[] body = response.getBody();
            if (body == null) {
                throw new IllegalStateException(
                        "Inventory response body is missing");
            }
            return body;
        } catch (RestClientResponseException ex) {
            // HTTP status hiện hữu (4xx/5xx); giữ status/headers/body lỗi.
            throw new InventoryHttpException(
                    ex.getStatusCode().value(), ex);
        } catch (ResourceAccessException ex) {
            // I/O hoặc timeout từ request factory: xem cause.
            throw new InventoryTransportException(ex);
        } catch (RestClientException ex) {
            // Lỗi client khác: converter, cấu hình, execution...
            throw new InventoryClientException(ex);
        }
    }

    public static class InventoryHttpException
            extends RuntimeException {
        public final int status;
        public InventoryHttpException(int status, Throwable cause) {
            super("Inventory HTTP " + status, cause);
            this.status = status;
        }
    }

    public static class InventoryTransportException
            extends RuntimeException {
        public InventoryTransportException(Throwable cause) {
            super("Inventory transport failure", cause);
        }
    }

    public static class InventoryClientException
            extends RuntimeException {
        public InventoryClientException(Throwable cause) {
            super("Inventory client failure", cause);
        }
    }
}
```

Đây là một ví dụ về **phân loại thô tại ranh giới HTTP**. Cần thêm hàm `decodeStock(byte[])` có kiểm tra `Content-Type` và schema sau khi lấy response; nếu cần validate `Content-Type`, hãy trả kèm headers hoặc đổi sang `exchange(...)` để xử lý response tại chỗ. Không mặc định mọi lỗi thuộc `RestClientException` (ngoài hai loại trên) đều là decode error: chúng có thể là lỗi converter, setup hoặc thực thi khác.

Nếu API xem `404` là nhánh nghiệp vụ thông thường, có thể dùng `onStatus(...)` với mapper chuyên biệt, hoặc `exchange((request, response) -> ...)` để chủ động đọc status và body. Với `exchange(...)`, ứng dụng phải xử lý HTTP status một cách tường minh vì đường xử lý status mặc định của `retrieve()` không được áp dụng theo cùng cách.

**Timeout và connection pool phụ thuộc request factory:** `RestClient` là facade đồng bộ; hoạt động TCP/TLS/timeout có thể đi qua JDK request factory, Apache HttpComponents hoặc transport khác. Nếu cần phân biệt connect timeout với read timeout, hãy kiểm tra request factory cụ thể và các nguyên nhân exception, không dựa duy nhất vào tên `ResourceAccessException`.

## 9. Spring Framework 6.1 WebClient: phân biệt error signal trong reactive pipeline

`WebClient` dùng `Mono`/`Flux`. Với `retrieve()`, status `4xx`/`5xx` thường trở thành `WebClientResponseException`; lỗi request/transport thường trở thành `WebClientRequestException`; lỗi decode có thể xuất hiện dưới dạng `DecodingException` hoặc exception liên quan codec.

Ví dụ dưới ánh xạ các lỗi thông dụng thành nhóm lỗi tại ranh giới ứng dụng:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.springframework.core.codec.DecodingException;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

@Service
public class InventoryWebGateway {
    private final WebClient api;

    public InventoryWebGateway(WebClient.Builder builder) {
        this.api = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public Mono<Stock> getStock(String rawSku) {
        return api.get()
                .uri(uri -> uri.path("/v1/stock")
                        .queryParam("sku", rawSku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(Stock.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Missing stock body")))
                .timeout(Duration.ofSeconds(2))
                .onErrorMap(WebClientResponseException.class, ex ->
                        new InventoryFailure("HTTP_"
                                + ex.getStatusCode().value(), ex))
                .onErrorMap(TimeoutException.class, ex ->
                        new InventoryFailure("DEADLINE_TIMEOUT", ex))
                .onErrorMap(WebClientRequestException.class, ex ->
                        new InventoryFailure("TRANSPORT", ex))
                .onErrorMap(DecodingException.class, ex ->
                        new InventoryFailure("DECODE", ex));
    }

    public record Stock(String sku, Integer available) {}

    public static class InventoryFailure extends RuntimeException {
        public InventoryFailure(String kind, Throwable cause) {
            super(kind, cause);
        }
    }
}
```

**Các điểm cần bổ sung cho production:**

- `switchIfEmpty(...)` phát hiện thiếu body nhưng đang tạo `IllegalStateException`; nên thay bằng một exception thuộc nhóm **contract/decode** của ứng dụng.
- Phép decode object thành công chưa đảm bảo `available >= 0` hay `sku` khớp đầu vào. Thêm validation với `map(...)` hoặc một DTO có validation.
- `Mono.timeout(Duration)` giới hạn thời gian cho publisher được subscribe tại vị trí nó được đặt; khi retry, cần thiết kế **deadline tổng** không bị reset ngoài ý muốn theo từng lần thử.
- Một timeout từ connector/Netty có thể được bọc trong `WebClientRequestException`, thay vì thành `TimeoutException` của Reactor. Muốn chia nhỏ “connect vs response timeout”, phải xem chuỗi nguyên nhân và cấu hình connector.
- Khi dùng `retrieve()`, một error body `application/problem+json` có thể được lưu trong `WebClientResponseException`; nên phân tích có giới hạn để tạo domain error và luôn giữ HTTP status gốc.
- Với `exchangeToMono(...)`, có thể đọc status và header trước khi decode để xử lý hợp đồng đặc biệt; phải tiêu thụ/giải phóng response body theo cơ chế API.
- Không dùng `onErrorResume(e -> Mono.empty())` cho mọi lỗi chỉ để giữ luồng chạy: hành vi đó có thể che HTTP `503`, timeout hoặc response sai schema thành dữ liệu trống.
- Không gọi `block()` trong reactive event loop. Nếu ứng dụng MVC cần kết quả đồng bộ, xác định rõ boundary và thread model.

Mã ví dụ tập trung vào **phân loại exception**. Trong dự án sử dụng nhiều endpoint, nên đưa bộ phân loại lỗi và mẫu metric/trace vào client adapter dùng chung, còn quy tắc retry riêng theo operation.

## 10. Thiết kế error model cho ứng dụng tích hợp

Các thư viện HTTP và transport có exception khác nhau. Lớp nghiệp vụ không nên phải bắt trực tiếp `IOException`, `WebClientResponseException` hoặc `ResourceAccessException` để quyết định cách báo kết quả cho người dùng. Một adapter có thể ánh xạ chúng vào **mô hình lỗi ổn định**:

| Loại lỗi chuẩn hóa | Thông tin quan trọng | Ví dụ quyết định của nghiệp vụ |
|---|---|---|
| `REMOTE_HTTP` | Downstream, method, endpoint template, HTTP status, retry-after, request ID | `404` → SKU không tồn tại; `429` → điều tiết |
| `NETWORK` | Thời điểm/giai đoạn quan sát được, nguyên nhân TLS/DNS/reset | Đánh dấu downstream chưa khả dụng |
| `TIMEOUT` | Connect/response/total deadline, elapsed time, số lần thử | Trạng thái chưa xác định cho thao tác có tác dụng phụ |
| `DECODE` | Expected/actual media type, lỗi parser, body size | Báo lỗi hợp đồng, cảnh báo tích hợp |
| `CONTRACT` | Field thiếu, schema version, giá trị nghiệp vụ không hợp lệ | Không dùng dữ liệu trả về |
| `BUSINESS_REJECTED` | Mã từ chối nghiệp vụ do API định nghĩa | Hiển thị thông báo nghiệp vụ đúng ngữ cảnh |

Một ví dụ model độc lập transport:

```java
public enum DownstreamFailureKind {
    REMOTE_HTTP,
    NETWORK,
    TIMEOUT,
    DECODE,
    CONTRACT,
    BUSINESS_REJECTED
}

public record DownstreamFailure(
        DownstreamFailureKind kind,
        String service,
        String operation,
        Integer httpStatus,
        String requestId,
        boolean outcomeKnown,
        String safeMessage
) {}
```

Trường `outcomeKnown` **không được suy chỉ từ việc có status HTTP hay không**: `503` cho một giao dịch thanh toán không đảm bảo không có tác dụng phụ, còn `200` có thể đi kèm trạng thái `PENDING`. Trong hệ thống thực tế, nên định nghĩa trạng thái kết quả cụ thể hơn như `CONFIRMED_SUCCESS`, `CONFIRMED_FAILURE`, `UNKNOWN` theo contract, nếu điều đó cần thiết.

**Tách đối tượng lỗi dùng nội bộ với phản hồi trả người dùng.** Log/trace có thể giữ exception chain, status và request ID an toàn; response ra ngoài không nên tiết lộ hostname nội bộ, access token, raw body chứa thông tin cá nhân hoặc stack trace.

## 11. Retry: chỉ thử lại khi có căn cứ

Phân loại lỗi phục vụ quyết định retry, nhưng **không tự động tạo quyền retry**. Một request có an toàn để lặp hay không phụ thuộc method, idempotency key, contract phía đích và trạng thái nghiệp vụ.

| Lỗi | GET tra cứu tồn kho | POST tạo thanh toán |
|---|---|---|
| `400`/`415` do request sai | Không retry nguyên trạng; sửa request | Không retry nguyên trạng |
| `401` token hết hạn | Có thể refresh token đúng chính sách rồi thử lại một lần | Chỉ khi bảo đảm request an toàn/idempotent và còn deadline |
| `404` | Thường trả “không tìm thấy” nếu contract quy định | Cần điều tra route/contract; không suy ra an toàn retry |
| `429` | Có thể retry ít lần sau backoff/`Retry-After` | Chỉ theo contract/idempotency; tránh tạo giao dịch trùng |
| `503`/`504` | Có thể retry có giới hạn nếu còn deadline | Đối soát hoặc dùng cùng idempotency key trước khi retry |
| DNS/connect failure | Có thể retry lỗi tạm thời, tránh retry lỗi cấu hình/TLS bền vững | Phải đánh giá mức chắc chắn và cơ chế chống lặp |
| Timeout sau gửi request | Có thể retry GET trong ngân sách | **UNKNOWN**; không tự gửi lại |
| JSON/schema invalid | Thường không retry, báo lỗi hợp đồng | Không retry, giữ bằng chứng và điều tra |
| Response `200` nhưng `DECLINED` | Theo contract nghiệp vụ | Không biến từ chối nghiệp vụ thành lỗi mạng để retry |

Các giới hạn cần thiết:

1. **Số lần thử tối đa** và thời gian còn lại trong deadline.
2. **Exponential backoff với jitter** để các client không gọi lại đồng loạt.
3. **Tôn trọng `Retry-After`** nếu có, parse giá trị hợp lệ và xét deadline.
4. **Chỉ một tầng chịu trách nhiệm chính về retry** khi có thể, tránh gateway, service, SDK cùng nhân số lần thử.
5. **Giới hạn đồng thời, connection pool, bulkhead/circuit breaker** để một downstream quá tải không làm hỏng toàn ứng dụng.
6. **Theo dõi idempotency/outcome** cho thao tác có tác dụng phụ; không coi retry thành công là bằng chứng lần trước chưa xử lý.

HTTP `GET` thường có ngữ nghĩa safe và idempotent theo đặc tả, nhưng một API triển khai sai vẫn có thể sinh tác dụng phụ. `PUT`/`DELETE` có ngữ nghĩa idempotent, song client vẫn cần đọc contract cụ thể; `POST` không mặc định idempotent, dù có API cung cấp `Idempotency-Key` để khử trùng giao dịch.

### Retry-After cần hiểu đúng

`Retry-After` có thể biểu diễn **số giây trì hoãn** hoặc **ngày HTTP-date**, không chỉ có một dạng số nguyên. Nếu nhận `429` hoặc `503` và header này hợp lệ, client có thể xem đó là gợi ý thời gian thử lại; nếu thời gian chờ vượt deadline hoặc quota, nên kết thúc có kiểm soát thay vì chờ vô hạn.

## 12. Observability: đo các nhóm lỗi riêng

Một metric “HTTP client failed” duy nhất khiến việc tìm nguyên nhân khó hơn. Trong hệ thống tích hợp thực tế, nên đo và ghi nhận:

| Chỉ số/thuộc tính | Giá trị gợi ý | Mục đích |
|---|---|---|
| `service` / `operation` | `inventory / get-stock` | Phân biệt phụ thuộc và ngữ nghĩa |
| `http.status_code` | `429`, `503` hoặc **không có** | Chỉ có khi đã nhận HTTP response |
| `failure.kind` | `HTTP`, `NETWORK`, `TIMEOUT`, `DECODE`, `CONTRACT` | Đọc xu hướng lỗi chính xác |
| `duration_ms` | Tổng thời gian call | Phát hiện độ trễ p95/p99 |
| `timeout.phase` | `connect`, `response`, `total` khi xác định được | Biết giai đoạn hỏng |
| `retry.attempt` | Số lần đã thực hiện | Biết retry có khuếch đại tải không |
| `downstream.request_id` | ID do API cấp | Đối chiếu log và support ticket |
| `trace_id` | Trace phân tán | Nối call qua nhiều dịch vụ |

Khi không có HTTP response, đừng tự gán status `500` hay `504` cho một kết nối timeout. Dùng trường “no response” hoặc không có status và phân loại lỗi riêng. Ngược lại, nhận `504` từ gateway phải được ghi là **status HTTP 504**, không xóa status để gắn thành timeout nội bộ.

**Tránh dữ liệu nhạy cảm và cardinality cao:** không dùng nguyên URL với mã khách hàng, token, session ID hay response body làm nhãn metric. Log nên dùng endpoint template, elapsed time, status, loại lỗi, request ID và message đã được che dữ liệu. Với decode error, nếu cần chẩn đoán body, chỉ lưu trữ mẫu được kiểm soát, giới hạn kích thước và loại bỏ thông tin cá nhân.

## 13. Kiểm thử bốn nhóm lỗi bằng HTTP mock server

Unit test cho phương thức ánh xạ exception giúp kiểm tra domain error. Integration test qua WireMock, MockWebServer hoặc HTTP test server khác giúp tái tạo HTTP response, delay, đóng kết nối và body bị hỏng. Một mock chỉ trả JSON thành công **không chứng minh được** client xử lý mạng bất thường.

### 13.1. Ma trận test tối thiểu

| Trường hợp | Máy chủ/mạng giả lập | Phân loại và hành vi cần kiểm chứng |
|---|---|---|
| HTTP `404` | Trả `404 application/problem+json` | Có status; ánh xạ theo contract; không thành network error |
| HTTP `429` | Trả `429` + `Retry-After: 2` | Giữ header, chỉ retry nếu deadline/contract cho phép |
| HTTP `503` | Trả `503`, rồi `200` | Retry có giới hạn cho GET; ghi số lần thử |
| HTTP `504` | Gateway trả status `504` | Ghi HTTP status; không nhầm với timeout exception |
| DNS failure | Host không phân giải được trong môi trường test có kiểm soát | `NETWORK`, status không có |
| TCP refused | Không có server lắng nghe tại test port | `NETWORK`, không có HTTP response |
| TLS certificate mismatch | Server TLS có certificate không tin cậy | `NETWORK/TLS`, không tắt certificate verification |
| Connect timeout | Endpoint kết nối không thành trong hạn định ở môi trường test phù hợp | `TIMEOUT/connect` khi xác định được |
| Response timeout | Server giữ connection nhưng không gửi response đủ nhanh | `TIMEOUT`, deadline được tôn trọng |
| Reset khi đọc body | Server trả một phần rồi đóng kết nối | Không parse partial JSON thành dữ liệu hợp lệ |
| Status `200` + HTML | `Content-Type: text/html` và body HTML | `DECODE/CONTRACT`, giữ thông tin response |
| Status `200` + JSON hỏng | `{bad-json` | `DECODE`; không suy thành HTTP `500` |
| Status `200` + JSON thiếu trường | `{"sku":"A"}` | `CONTRACT` hoặc validation error |
| `204` hợp lệ | Response không có body | Không cố deserialize |
| HTTP `500` + body hỏng | Trả `500 application/json` nhưng JSON không parse được | Giữ HTTP `500` làm nguyên nhân chính |
| Timeout sau `POST /payments` | Server đã ghi giao dịch nhưng response trễ | Không tạo thanh toán trùng; đối soát/idempotency |
| Nhiều call cùng timeout | Nhiều kết nối đang chờ downstream | Không làm cạn pool/thread; giới hạn đồng thời |

Không phải mọi trường hợp đều làm được bằng một bộ mock tại chỗ. Connect timeout thực có thể cần test network/proxy điều khiển kết nối riêng; TLS mismatch cần HTTPS server test; giới hạn pool cần kiểm thử với transport thật. Các test phụ thuộc thời gian nên dùng ngưỡng ổn định và tránh `Thread.sleep` không kiểm soát.

### 13.2. Kiểm chứng status không bị che bởi lỗi parser

Một test quan trọng:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
X-Request-Id: upstream-abc

{invalid-json
```

Kết quả mong muốn: adapter báo **HTTP `503`** và giữ request ID; việc không đọc được JSON lỗi có thể là thuộc tính chẩn đoán phụ. Nếu code xử lý response bằng cách parse body **trước khi kiểm tra status**, `JsonProcessingException` có thể che mất nguyên nhân `503`.

Ngược lại:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{invalid-json
```

Kết quả mong muốn: **decode error**, không giả lập status `500` do client tạo ra. Nếu hệ thống cần trả status cho người dùng, status của API nội bộ là quyết định riêng của tầng ứng dụng; đừng ghi nó như status thực nhận từ downstream.

### 13.3. Tình huống mô phỏng mạng “thành công ở server, thất bại ở client”

Test một `POST` có idempotency key:

1. Server ghi nhận `paymentId`, sau đó cố tình trì hoãn response vượt timeout của client.
2. Client nhận timeout, phân loại `UNKNOWN` và lưu `idempotencyKey`.
3. Client **không tự gửi một giao dịch mới với khóa khác**.
4. Client gọi API tra cứu trạng thái hoặc retry theo hợp đồng với **cùng khóa**.
5. Assert server chỉ tạo **một** thanh toán và hệ thống cập nhật trạng thái cuối đúng.

Bài test này xác minh một thuộc tính nghiệp vụ quan trọng hơn việc “gọi lại là thành công”: hệ thống vẫn an toàn khi client không biết request trước đó đã được thực hiện tới đâu.

## 14. Tình huống tổng hợp: OrderService phụ thuộc ba API

Một luồng đặt hàng cần:

- `Inventory API`: `GET /stock?sku=...`.
- `Pricing API`: `GET /prices/{sku}`.
- `Payment API`: `POST /payments`.

Giả sử kết quả xuất hiện như sau:

| Kết quả thực tế | Phân loại đúng | Ứng xử gợi ý |
|---|---|---|
| Inventory trả `404` | HTTP response có status; có thể là sản phẩm không tồn tại | Xác nhận contract, báo không có sản phẩm |
| Pricing bị `java.net.UnknownHostException` | Network/DNS | Báo phụ thuộc không khả dụng; không thay bằng giá `0` |
| Inventory chờ quá deadline | Timeout | Nếu GET an toàn và còn ngân sách, có thể retry giới hạn; nếu không, báo chưa xác định |
| Pricing trả `200` với `{"price":"N/A"}` | Decode/schema mismatch | Không ép thành `0`; cảnh báo lỗi dữ liệu |
| Payment trả `409` với mã “duplicate-idempotency-key” | HTTP response; tình huống nghiệp vụ do API định nghĩa | Đối soát giao dịch cũ theo contract |
| Payment timeout sau upload | Timeout, trạng thái side effect chưa xác định | Giữ đơn ở trạng thái chờ, đối soát bằng idempotency key |

Có thể tổ chức adapter theo luồng:

```text
HTTP transport / client library
             ↓
Phân loại HTTP status vs network vs timeout vs decode
             ↓
Chuẩn hóa lỗi theo downstream + operation + bằng chứng
             ↓
Áp dụng retry/bulkhead/deadline có giới hạn
             ↓
Lớp nghiệp vụ:
  - NotFound => thông báo phù hợp
  - Unavailable => báo tạm thời không xử lý được
  - Contract error => cảnh báo tích hợp, không dùng dữ liệu sai
  - Payment UNKNOWN => đối soát, chống lặp giao dịch
             ↓
Log/metric/trace an toàn để theo dõi và khôi phục
```

Không có một “công thức catch exception” áp dụng giống nhau cho mọi endpoint. Cùng một timeout, `GET` tra cứu và `POST` thu tiền đòi hỏi cách xử lý khác nhau vì **tác dụng phụ và mức chắc chắn về kết quả khác nhau**.

## 15. Câu hỏi tự kiểm tra

1. Tại sao `504 Gateway Timeout` là HTTP error, còn `HttpTimeoutException` là timeout phía client?
2. Vì sao có HTTP `200` không đảm bảo dữ liệu JSON hợp lệ hoặc kết quả nghiệp vụ thành công?
3. Khi `send()` của JDK trả `503`, nó có mặc định ném exception HTTP status không?
4. Vì sao `HttpConnectTimeoutException` cần được bắt trước `HttpTimeoutException` trong Java?
5. Trong Spring RestClient, khác biệt giữa `RestClientResponseException` và `ResourceAccessException` là gì?
6. Trong WebClient, phân biệt `WebClientResponseException`, `WebClientRequestException` và `DecodingException` như thế nào?
7. Vì sao không nên dùng một khối `catch (IOException)` bao cả `http.send()` lẫn JSON parser nếu muốn phân loại lỗi?
8. Nếu server trả `503` với body JSON lỗi cú pháp, nên giữ lỗi nào làm nguyên nhân chính?
9. Khi nào `404` là kết quả nghiệp vụ bình thường, khi nào là lỗi cấu hình endpoint?
10. Timeout của `POST` sau khi request đã gửi chứng minh điều gì về việc thanh toán đã được thực hiện?
11. Tại sao timeout trên từng HTTP call không thay cho deadline toàn nghiệp vụ?
12. `Retry-After` có những dạng gì, và vì sao không được chờ vô hạn theo header?
13. Khi không có HTTP response, metric `http.status_code` nên được xử lý ra sao?
14. Những test nào cần mock HTTP, những test nào phải đi qua TLS/transport/mạng thực?
15. Làm sao chứng minh hệ thống không thu tiền hai lần khi response của lần đầu bị mất?

**Ghi nhớ:** **HTTP error** có bằng chứng response và status; **lỗi kết nối** liên quan việc tạo/duy trì đường truyền; **timeout** nói rằng giới hạn chờ đã hết, không nói giao dịch thất bại; **lỗi giải mã** nói rằng dữ liệu nhận được không thể sử dụng theo hợp đồng. Thiết kế HTTP client tin cậy phải giữ được sự khác biệt này từ thư viện Java/Spring đến domain error, metric, retry và quy trình đối soát. Chỉ khi phân loại đúng, ứng dụng mới tránh được các hành vi nguy hiểm như retry giao dịch trùng, biến lỗi dữ liệu thành “hết hàng” hoặc che `503` bằng exception parse JSON.
