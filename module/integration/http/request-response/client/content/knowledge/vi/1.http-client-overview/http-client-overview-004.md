# Phân biệt HTTP client, REST client, SDK và API gateway

Trong ứng dụng tích hợp dịch vụ, các tên gọi **HTTP client**, **REST client**, **SDK** và **API gateway** thường xuất hiện cùng lúc nhưng chỉ những thành phần có vai trò rất khác nhau. Nhầm lẫn chúng dẫn đến thiết kế khó bảo trì: viết lại chức năng SDK đã cung cấp, đặt retry ở nhiều tầng, hoặc tưởng rằng API gateway sẽ tự xử lý lỗi mạng của ứng dụng gọi ra ngoài.

Bài này thuộc chương **Tổng quan HTTP client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là nhận diện đúng từng thành phần, hiểu cách chúng phối hợp khi ứng dụng gửi HTTP request và nhận HTTP response, rồi chọn nơi cấu hình xác thực, timeout, retry, kết nối, xử lý lỗi và quan sát. Những kỹ thuật này là nền tảng cho việc thực hành với **JDK `HttpClient`**, **Spring `RestClient`** và **Spring `WebClient`**.

## 1. Bốn khái niệm ở bốn góc nhìn

| Thành phần | Bản chất | Trách nhiệm điển hình | Ví dụ |
| --- | --- | --- | --- |
| **HTTP client** | Thư viện hoặc thành phần **gửi HTTP request** từ chương trình và nhận HTTP response | Tạo URI, phương thức, header, body; thiết lập kết nối, TLS, timeout; gửi/đọc dữ liệu | JDK `java.net.http.HttpClient`, Apache HttpClient, OkHttp |
| **REST client** | Cách dùng HTTP client hướng tới **REST API**, thường có API thuận tiện cho tài nguyên và biểu diễn dữ liệu | Dựng đường dẫn/biến URI, gửi JSON, chuyển response thành đối tượng, xử lý mã trạng thái | Spring `RestClient`, `WebClient` khi gọi REST API |
| **SDK (Software Development Kit)** | Bộ thư viện giao tiếp với **một sản phẩm hoặc dịch vụ cụ thể**, cung cấp khái niệm nghiệp vụ ở mức cao | Định nghĩa kiểu dữ liệu, hàm nghiệp vụ, xác thực và phân trang theo hợp đồng API; có thể tích hợp retry | `PaymentSdk.createPayment(...)`, SDK của nhà cung cấp cloud |
| **API gateway** | **Dịch vụ trung gian nhận và chuyển tiếp** request qua mạng, thường nằm trước một hay nhiều backend | Định tuyến, kiểm soát truy cập, giới hạn tốc độ, giám sát, đôi khi biến đổi request/response | Gateway công khai `/api/**` chuyển đến các microservice |

**Điểm phân biệt quan trọng:** HTTP client, REST client và SDK là các thành phần mà *ứng dụng gọi API có thể sử dụng trong mã nguồn*. API gateway là một *dịch vụ đang chạy*, nhận lưu lượng mạng tại một địa chỉ endpoint. Đó không phải là một thư viện thay thế việc gọi HTTP từ ứng dụng.

Các khái niệm có thể chồng lấn: Spring `RestClient` vừa là một HTTP client ở góc nhìn chức năng, vừa là một REST client ở góc nhìn API lập trình. SDK có thể dùng `RestClient`, `WebClient`, một HTTP client khác, hoặc thậm chí một giao thức khác. Vì vậy sơ đồ sau mô tả **tầng trách nhiệm**, không yêu cầu hệ thống luôn có đủ bốn lớp tách biệt.

```mermaid
flowchart LR
    A["Ứng dụng tích hợp"] --> B["SDK của dịch vụ B<br/>(nếu sử dụng)"]
    B --> C["REST client / HTTP client"]
    A -. "Có thể gọi trực tiếp" .-> C
    C --> D["API gateway của dịch vụ B<br/>(nếu có)"]
    D --> E["Backend dịch vụ B"]
    C -. "Có thể gọi thẳng" .-> E
```

Ví dụ, ứng dụng bán hàng cần truy vấn đơn hàng tại `https://api.partner.example/v1/orders/123`: ứng dụng có thể tự tạo request bằng JDK `HttpClient`, dùng Spring `RestClient` để ánh xạ JSON thành `OrderDto`, hoặc gọi `partnerSdk.orders().get("123")`. Cả ba cách đều có thể đi qua gateway do đối tác vận hành trước khi đến dịch vụ đơn hàng.

## 2. HTTP client: tầng trao đổi HTTP

HTTP client giải quyết câu hỏi: **"Làm thế nào gửi request HTTP từ tiến trình hiện tại và nhận response?"** Nó có thể gọi REST API, GraphQL, RPC qua HTTP, webhook endpoint hoặc tải một tệp; không bắt buộc tuân theo phong cách REST.

Một request có cấu trúc như sau:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.partner.example
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: a1b2c3
```

Phản hồi có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"123","status":"PAID"}
```

HTTP client xử lý phần vận chuyển request/response, nhưng **không tự hiểu** rằng `PAID` là trạng thái thanh toán, hoặc lỗi nghiệp vụ `ORDER_NOT_FOUND` phải được biểu diễn thành ngoại lệ nào. Với HTTP client cấp thấp, người viết thường tự kiểm tra status code và chuyển JSON thành mô hình dữ liệu.

Ví dụ dùng JDK `HttpClient` (Java 11 trở lên):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

// Tạo một lần rồi tái sử dụng trong vòng đời ứng dụng.
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

// accessToken được cấp từ cơ chế quản lý bí mật/xác thực của ứng dụng.
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.partner.example/v1/orders/123"))
    .timeout(Duration.ofSeconds(4))
    .header("Accept", "application/json")
    .header("Authorization", "Bearer " + accessToken)
    .GET()
    .build();

HttpResponse<String> response =
    http.send(request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() >= 200 && response.statusCode() < 300) {
    String json = response.body(); // Chuyển JSON sang DTO ở đây.
} else {
    // Phân loại 4xx/5xx; không xem mọi phản hồi là thành công.
    throw new IllegalStateException(
        "Partner API returned HTTP " + response.statusCode());
}
```

`connectTimeout` giới hạn thời gian thiết lập kết nối; `HttpRequest.timeout` đặt giới hạn cho request theo cơ chế của JDK. Timeout kết nối, thời gian nhận phản hồi, đọc body và thời hạn toàn luồng nghiệp vụ là những khái niệm cần phân biệt khi chọn từng thư viện. Ví dụ đơn giản đọc toàn bộ response vào chuỗi; với payload lớn phải xem xét đọc theo luồng và giới hạn dung lượng.

**Lưu ý:** URL và token trong ví dụ mang tính minh họa. Trong hệ thống thật, lưu token trong cơ chế quản lý bí mật phù hợp; chỉ dùng HTTPS cho thông tin nhạy cảm, không ghi token vào log, và tái sử dụng client để tận dụng quản lý kết nối.

## 3. REST client: cách gọi API theo tài nguyên và dữ liệu

REST là một *phong cách kiến trúc* cho API, không phải giao thức mới nằm cạnh HTTP. Một API theo REST thường mô hình hóa tài nguyên bằng URI, sử dụng ý nghĩa của các phương thức như `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, và biểu diễn tài nguyên qua JSON hoặc định dạng khác. Một REST client hỗ trợ thuận tiện cho cách làm việc ấy, chẳng hạn mở rộng URI template, thiết lập `Accept`/`Content-Type`, chuyển JSON sang DTO và ánh xạ lỗi HTTP.

Trong hệ sinh thái Spring, cần phân biệt rõ tên API:

- **`RestClient`** (Spring Framework 6.1+) là client đồng bộ, có fluent API để gọi HTTP/REST và có tích hợp chuyển đổi body.
- **`WebClient`** (Spring WebFlux) là client theo mô hình reactive, thuận tiện khi thực hiện các luồng bất đồng bộ, streaming và có nhu cầu xử lý không chặn.
- **`RestTemplate`** là API đồng bộ lâu đời; mã nguồn mới trên Spring hiện đại thường cân nhắc `RestClient` theo khuyến nghị của phiên bản framework đang sử dụng.

Ví dụ với Spring `RestClient`:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record OrderDto(String id, String status) {}

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();

OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "123")
    .headers(headers -> headers.setBearerAuth(accessToken))
    .retrieve()
    .body(OrderDto.class);
```

Ứng dụng không cần tự ghép URI và viết bộ chuyển đổi JSON cơ bản trong từng lần gọi; Spring sử dụng message converter phù hợp có trên classpath. Theo mặc định, `retrieve()` báo lỗi cho phản hồi 4xx/5xx; ứng dụng nên phân loại các lỗi này thành lỗi nghiệp vụ, xác thực hoặc lỗi tạm thời theo hợp đồng của đối tác.

`WebClient` có thể thể hiện cùng yêu cầu theo dạng `Mono<OrderDto>`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

Mono<OrderDto> orderResult = webClient.get()
    .uri("/v1/orders/{id}", "123")
    .headers(headers -> headers.setBearerAuth(accessToken))
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Không nên gọi `.block()` tùy tiện trong luồng xử lý reactive, vì điều đó có thể chiếm giữ luồng thực thi và làm mất lợi ích non-blocking. Ngược lại, hệ thống đồng bộ không cần chuyển toàn bộ mã sang reactive chỉ vì API đích là REST.

**REST client vẫn cần HTTP transport.** Các chức năng như pool kết nối, DNS, TLS, proxy, timeout và truyền body do HTTP stack nằm bên dưới cung cấp. Chọn REST client cũng đồng nghĩa phải biết cấu hình HTTP stack mà nó sử dụng; các giá trị timeout và pool không nhất thiết giống nhau giữa JDK, Apache HttpClient và Reactor Netty.

## 4. SDK: giao diện dành riêng cho nhà cung cấp hoặc miền nghiệp vụ

SDK trả lời câu hỏi: **"Ứng dụng cần làm gì với dịch vụ này?"** Thay vì biết từng URL, header và cấu trúc JSON, mã gọi thao tác theo mô hình của nhà cung cấp:

```java
// Mã minh họa ý tưởng; không phải API của SDK có thật.
PaymentResult payment = paymentSdk.payments().create(
    new CreatePaymentRequest(orderId, amount, currency)
);
```

Một SDK có thể cung cấp DTO kiểu mạnh, phân trang, ký request, lấy/làm mới token, xử lý mã lỗi đặc thù, tải tệp, streaming và retry có kiểm soát. Những tính năng nào thực sự có mặt phải kiểm tra trong tài liệu và phiên bản **SDK cụ thể**; chữ "SDK" không bảo đảm sẵn có timeout, pool hay retry an toàn.

Mặt lợi và chi phí khi dùng SDK:

| Lợi ích | Đánh đổi cần kiểm soát |
| --- | --- |
| Ít mã xử lý endpoint và JSON lặp lại | Phụ thuộc vào phiên bản và lịch phát hành của nhà cung cấp |
| DTO, phân trang, lỗi đặc thù có sẵn | Có thể che giấu HTTP status, header hoặc nguyên nhân lỗi mạng |
| Có thể tích hợp ký request, token, retry | Retry hoặc timeout mặc định có thể xung đột với chính sách ứng dụng |
| Phản ánh quy ước nghiệp vụ của API | Có thể chưa hỗ trợ endpoint/tính năng mới nhất |

Ví dụ, nếu SDK thực hiện tối đa **ba lần thử** cho một `POST /payments` và lớp service wrapper cũng thực hiện tối đa **ba lần thử** đối với lời gọi SDK, có thể phát sinh **chín HTTP request** cho cùng thao tác (nếu tất cả lần thử đều xảy ra). Với thanh toán hay tạo đơn, sự lặp lại có thể gây giao dịch trùng nếu phía server không hỗ trợ idempotency. Cần xác định đúng một nơi chịu trách nhiệm chính cho retry và hiểu chính sách retry nội bộ của SDK.

**SDK không nhất thiết dùng REST.** Nó có thể gọi HTTP API không tuân theo REST, gRPC hoặc các giao thức khác. Nếu API đơn giản, cần kiểm soát hoàn toàn request và không có SDK phù hợp, dùng REST client trực tiếp thường rõ ràng hơn.

## 5. API gateway: điểm vào mạng của phía cung cấp dịch vụ

API gateway thường đứng **trước backend** để nhận lưu lượng của các client. Ví dụ `https://api.partner.example` là hostname gateway: request đến `/v1/orders/123` được gateway xác thực, kiểm tra quota rồi định tuyến đến order service nội bộ. Ứng dụng khách vẫn phải tạo request bằng một HTTP client, REST client hoặc SDK.

```mermaid
sequenceDiagram
    participant App as Ứng dụng tích hợp
    participant Client as HTTP/REST client hoặc SDK
    participant GW as API gateway
    participant Order as Order service
    App->>Client: getOrder("123")
    Client->>GW: GET /v1/orders/123 + Authorization
    GW->>GW: Kiểm tra quyền / quota / route
    GW->>Order: Chuyển tiếp request
    Order-->>GW: 200 + JSON
    GW-->>Client: 200 + JSON
    Client-->>App: OrderDto hoặc giá trị SDK
```

Gateway có thể làm xác thực, giới hạn tốc độ, TLS termination, định tuyến, cân bằng tải, chuyển đổi header, log và đôi khi retry. Nhưng **không nên giả định** gateway luôn thực hiện tất cả chức năng này; khả năng phụ thuộc sản phẩm và cấu hình triển khai. Gateway cũng có thể trả về `401`, `403`, `429`, `502`, `503`, `504` do chính nó tạo ra, trước khi request đến backend.

Trong một tổ chức có gateway nội bộ, gateway thường quản lý **lưu lượng đi vào** các service. Một thành phần khác như egress proxy hoặc service mesh có thể quản lý lưu lượng **đi ra** của ứng dụng. Cả hai không làm biến mất trách nhiệm cấu hình HTTP client ở phía gọi.

## 6. Các trách nhiệm dễ đặt sai tầng

| Vấn đề | Ở client / SDK | Ở gateway / server | Nguyên tắc thiết kế |
| --- | --- | --- | --- |
| **Xác thực** | Gắn Bearer token, API key, chữ ký; làm mới credential khi cần | Kiểm tra token, quyền, quota theo chính sách | Gateway xác minh đầu vào không có nghĩa là client khỏi gửi credential hợp lệ. |
| **Timeout** | Giới hạn kết nối, thời gian request và tổng thời hạn nghiệp vụ | Giới hạn chờ upstream và thời gian xử lý | Thiết kế một **deadline đầu-cuối**; timeout của các tầng phải nhất quán. |
| **Retry** | Chọn lỗi tạm thời, backoff, jitter, số lần tối đa; tôn trọng idempotency | Có thể retry upstream theo cấu hình | Tránh retry chồng tầng gây bùng nổ request và giao dịch trùng. |
| **Quản lý kết nối** | Tái sử dụng client, pool, idle timeout, TLS, proxy | Duy trì kết nối đến backend | Không tạo client/connection pool mới cho mỗi request. |
| **Xử lý lỗi** | Phân biệt lỗi mạng, timeout, 4xx, 5xx; ánh xạ thành lỗi ứng dụng | Trả status chuẩn hoặc lỗi gateway | HTTP response 4xx/5xx khác với tình huống không nhận được response. |
| **Quan sát** | Đo latency, số lần retry, status, exception; gửi trace context | Ghi log, metric, trace cho request vào/upstream | Dùng correlation ID/trace để nối luồng, đồng thời che token và dữ liệu nhạy cảm. |

### Timeout, retry và idempotency phải được xem xét cùng nhau

Giả sử client gửi `POST /v1/orders` để tạo đơn. Sau bốn giây client timeout vì không nhận được response. Điều này **không chứng minh** server chưa tạo đơn: request có thể đã xử lý xong nhưng response bị mất. Retry ngay một `POST` tương đương có thể tạo hai đơn.

Một cách xử lý an toàn hơn là:

1. Nếu server **có hỗ trợ**, gửi `Idempotency-Key` ổn định cho cùng một ý định tạo đơn; đây là hợp đồng do API cung cấp, không phải header có tác dụng tự động với mọi server.
2. Đặt timeout và số lần thử hữu hạn theo ngân sách thời gian nghiệp vụ; giữa các lần thử dùng exponential backoff có jitter, đồng thời tuân thủ `Retry-After` khi phù hợp.
3. Chỉ retry lỗi tạm thời được hợp đồng cho phép, chẳng hạn một số lỗi kết nối, `429`, `502`, `503`, `504`; không retry mù quáng `400`, `401`, `403` và các lỗi nghiệp vụ vĩnh viễn.
4. Nếu không chắc server đã xử lý chưa, ưu tiên truy vấn trạng thái bằng mã yêu cầu duy nhất hoặc dùng cơ chế đối soát; đừng giả định timeout đồng nghĩa thất bại.

HTTP quy định ngữ nghĩa phương thức: `GET` được thiết kế an toàn và idempotent; `PUT`/`DELETE` có ngữ nghĩa idempotent; `POST` nói chung không idempotent. Tuy vậy, hành vi thực tế của API vẫn phải được kiểm chứng qua tài liệu hợp đồng. Ngay cả request idempotent vẫn có chi phí tải nên không retry vô hạn.

### Hai dạng lỗi khác nhau cần được ghi nhận

- **Có HTTP response:** ví dụ `404` đơn hàng không tồn tại, `401` token không hợp lệ, `429` vượt quota, `503` dịch vụ tạm không sẵn sàng. Client có thể đọc status/header/body và đưa ra quyết định theo chính sách.
- **Không có HTTP response hoàn chỉnh:** ví dụ lỗi DNS, từ chối kết nối, TLS handshake lỗi, socket đóng giữa chừng hoặc timeout. Client phải xử lý exception ở tầng I/O; không được tự gán một mã HTTP tưởng tượng cho lỗi đó.

Khi ghi log hoặc metric, nên có tên hệ thống đích, phương thức, mẫu URI (`/v1/orders/{id}` thay vì giá trị nhạy cảm), status nếu có, loại exception, thời gian, số lần retry và trace/correlation ID. Không ghi raw `Authorization`, API key, thông tin thanh toán hay body nhạy cảm.

## 7. Chọn thành phần theo nhu cầu thực tế

| Tình huống | Lựa chọn khởi đầu | Lý do |
| --- | --- | --- |
| Ứng dụng Java nhỏ gọi HTTP endpoint tùy chỉnh, cần kiểm soát request/response | **JDK `HttpClient`** | Có sẵn từ JDK, phù hợp khi chấp nhận tự quản lý JSON/error mapping. |
| Ứng dụng Spring đồng bộ gọi JSON REST API | **Spring `RestClient`** | Fluent API, URI template và ánh xạ DTO tích hợp tốt với Spring. |
| Ứng dụng reactive hoặc streaming cần chuỗi xử lý không chặn | **Spring `WebClient`** | Hỗ trợ `Mono`/`Flux`, streaming và mô hình reactive. |
| Đối tác có SDK Java được duy trì tốt và hỗ trợ đủ API | **SDK của đối tác** | Giảm mã tích hợp đặc thù; cần rà soát timeout, retry và lỗi. |
| Nhiều backend cần một entrypoint với routing, auth và quota tập trung | **API gateway phía cung cấp** | Chính sách ở biên mạng; client ở phía gọi vẫn cần thiết. |

Không có lựa chọn nào thay thế yêu cầu hiểu hợp đồng HTTP. Ví dụ SDK có thể giúp tạo đơn thuận tiện, nhưng ứng dụng vẫn phải hiểu timeout và idempotency; gateway có thể trả `429`, nhưng client vẫn phải tôn trọng giới hạn tốc độ.

## 8. Minh họa thiết kế trong ứng dụng tích hợp

Giả sử một service đồng bộ nhận yêu cầu xem trạng thái vận chuyển và cần gọi REST API của hãng giao hàng. Một thiết kế có thể là:

```text
ShippingController
    -> ShippingService (nghiệp vụ; ngân sách thời gian)
       -> ShippingPartnerAdapter (dịch lỗi đối tác thành lỗi ứng dụng)
          -> RestClient (URI, header, JSON, status)
             -> HTTP transport (TLS, timeout, pool)
                -> Gateway đối tác (nếu có)
                   -> Shipping API
```

Ở `ShippingPartnerAdapter`, ứng dụng đặt chính sách retry có giới hạn cho `GET` truy vấn trạng thái, quản lý token qua thành phần được dùng chung, chuyển `404` từ đối tác thành kết quả phù hợp với nghiệp vụ, và thu thập metric/trace. Nếu thay `RestClient` bằng SDK, trách nhiệm đã có trong SDK không nên được triển khai thêm lần nữa; adapter vẫn hữu ích để không đưa kiểu dữ liệu của nhà cung cấp xuyên suốt ứng dụng.

Khi kiểm thử, nên dùng HTTP stub như WireMock hoặc MockWebServer để mô phỏng phản hồi `200`, `400`, `401`, `429` kèm `Retry-After`, `503`, response chậm và kết nối bị ngắt. Kiểm tra số lần gọi thật, timeout, mapping lỗi và việc không log token. Gateway có thể được kiểm thử tích hợp riêng để xác minh routing, authentication và các lỗi phát sinh tại biên.

## 9. Tự kiểm tra hiểu biết

1. **Ứng dụng gọi REST API qua một gateway. Có cần HTTP client không?** Có. Một thư viện hoặc stack phía ứng dụng vẫn phải tạo và gửi HTTP request; gateway chỉ nhận và chuyển tiếp request qua mạng.
2. **Dùng Spring `RestClient` thì đang dùng HTTP client hay REST client?** Cả hai ở hai mức mô tả: đó là một API client HTTP có giao diện tiện cho REST; phía dưới vẫn có HTTP transport.
3. **SDK có đồng nghĩa với retry an toàn không?** Không. Phải kiểm tra SDK retry các phương thức nào, loại lỗi nào, số lần thử và cách bảo đảm idempotency.
4. **Client timeout khi tạo đơn nghĩa là server chắc chắn không tạo đơn?** Không. Phải xử lý trạng thái chưa xác định bằng idempotency key hoặc truy vấn/đối soát theo hợp đồng API.
5. **Phản hồi `503` và lỗi DNS có giống nhau không?** Không. `503` là HTTP response có status; lỗi DNS xảy ra trước khi nhận response HTTP và thường xuất hiện dưới dạng exception.

**Ghi nhớ:** **HTTP client** thực hiện trao đổi HTTP; **REST client** làm cho việc gọi REST API thuận tiện hơn; **SDK** đóng gói hợp đồng và thao tác của một dịch vụ cụ thể; **API gateway** quản lý request tại biên mạng của hệ thống cung cấp. Khi thiết kế client tin cậy, phải biết *thành phần nào đang quyết định* timeout, retry, xác thực, kết nối và xử lý lỗi ở từng bước của luồng request–response.
