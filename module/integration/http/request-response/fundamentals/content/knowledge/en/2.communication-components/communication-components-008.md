# Ranh giới trách nhiệm giữa ứng dụng, thư viện và hạ tầng trong HTTP

Trong một lượt **HTTP request–response**, client gọi URL, truyền method, header và body; phía server trả status code, header và body. Nếu chỉ nhìn phần code gọi API, ta rất dễ tưởng rằng **ứng dụng** tự giải quyết mọi việc từ DNS, TLS, kết nối, retry, redirect đến xử lý nghiệp vụ. Thực tế, một request đi qua nhiều lớp phần mềm và hạ tầng, mỗi lớp có quyền quyết định và kiểu lỗi riêng.

Ví dụ, client nhận `504 Gateway Timeout` khi gọi API tạo đơn hàng. Ai phải sửa: lập trình viên viết logic đơn hàng, thư viện HTTP client, hay người vận hành reverse proxy? Câu trả lời phụ thuộc vào **request đã tới đâu, thành phần nào tạo response và nguyên nhân gây chờ ở chặng nào**. Phân tách trách nhiệm giúp thiết kế giao tiếp đúng ngữ nghĩa, tránh retry sai, giữ bí mật thông tin và chẩn đoán lỗi nhanh hơn.

Bài học này thuộc chương **Thành phần giao tiếp**, tập trung vào ba lớp **ứng dụng**, **thư viện/framework HTTP** và **hạ tầng**. Trong từng phần, ta nối trách nhiệm của các lớp với URL, method, status code, header, body, phiên bản HTTP, cache, redirect, content negotiation và lỗi truyền tải.

## 1. Ba lớp trách nhiệm chính

| Lớp | Câu hỏi chính | Ví dụ việc thường làm |
| --- | --- | --- |
| **Ứng dụng (application code)** | *Muốn thực hiện thao tác nào, dữ liệu nào đúng và xử lý kết quả ra sao?* | Chọn endpoint/method, xây request nghiệp vụ, xác thực/phân quyền tài nguyên, kiểm tra tồn kho, tạo đơn, ánh xạ lỗi nghiệp vụ, quyết định retry an toàn |
| **Thư viện/framework HTTP** | *Biểu diễn, gửi, nhận và phân tích thông điệp HTTP thế nào?* | Tạo request, serialize/deserialize, HTTP framing, quản lý kết nối, TLS client, timeout, redirect/cookie/cache **theo tính năng và cấu hình**, định tuyến controller, ghi response |
| **Hạ tầng (infrastructure)** | *Request đi qua những điểm mạng nào và được vận hành/bảo vệ/phân phối ra sao?* | DNS, routing mạng, CDN, reverse proxy, API gateway, load balancer, TLS termination tại edge, cache chia sẻ, health check, giới hạn lưu lượng, quan sát theo chặng |

Đây là cách **phân chia trách nhiệm**, không bắt buộc là ba tiến trình hay ba nhóm nhân sự hoàn toàn độc lập. Một ứng dụng Spring Boot có thể chạy web server Tomcat nhúng, vừa chứa business code vừa dùng framework HTTP. Một API gateway có thể vừa định tuyến, cân bằng tải, xác thực, cache và tạo response riêng. Điều quan trọng là xác định **thành phần thực sự đang thực thi chức năng** trong kiến trúc đang xét.

### Ba cấp việc trong một lời gọi API

```mermaid
flowchart LR
    A["Application client\nChọn URL/method,\nnghiệp vụ và lỗi"] --> L["HTTP client library\nHeaders/body, TLS,\nconnection, framing"]
    L --> I["Hạ tầng\nDNS, CDN, gateway,\nproxy, LB"]
    I --> H["HTTP server + framework\nParse, route, serialize"]
    H --> B["Application server\nPhân quyền, quy tắc,\ndữ liệu/transaction"]
    B --> H
    H --> I
    I --> L
    L --> A
```

Ở **phía client**, ứng dụng gọi thư viện HTTP để gửi request. Ở **phía server**, ứng dụng nhận kết quả đã được web server/framework giải mã và định tuyến. Ở giữa có thể có nhiều chặng hạ tầng; mỗi chặng có thể mở một kết nối khác và dùng HTTP version khác.

> **Nguyên tắc:** Biết lớp nào *thực hiện thao tác kỹ thuật* và lớp nào *chịu trách nhiệm về chính sách/ý nghĩa*. Thư viện có thể tự gửi lại request nếu được cấu hình, nhưng **ứng dụng và chủ API phải quyết định liệu retry có an toàn đối với thao tác nghiệp vụ**.

## 2. Theo dõi một request từ đầu đến cuối

Giả sử ứng dụng di động yêu cầu chi tiết đơn hàng:

```http
GET /v1/orders/123?include=items HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: req-123

```

Đây là biểu diễn **HTTP/1.1 dạng văn bản để học cấu trúc**. Trên HTTP/2 và HTTP/3, thông tin tương ứng được truyền bằng các trường và frame/stream của phiên bản giao thức, không có nguyên một dòng bắt đầu `GET ... HTTP/1.1` trên đường truyền.

Một luồng khả dĩ:

```mermaid
sequenceDiagram
    autonumber
    participant A as App code (client)
    participant L as HTTP client library
    participant G as Gateway / LB
    participant W as HTTP server + framework
    participant S as OrderService
    participant D as Database

    A->>L: GET URL, Accept, Authorization
    L->>G: HTTPS request (connect, TLS, HTTP)
    G->>W: Chuyển tiếp HTTP request
    W->>S: getOrder(123, identity)
    S->>D: Đọc và kiểm tra quyền truy cập
    D-->>S: Order data
    S-->>W: Kết quả nghiệp vụ
    W-->>G: 200 OK + JSON
    G-->>L: HTTP response
    L-->>A: Status, headers, body
    Note over A: Parse và hiển thị đơn hàng
```

Đọc luồng theo từng trách nhiệm:

1. **App client** quyết định đọc đơn `123` bằng `GET`, yêu cầu JSON và cấp token phù hợp. Nó cũng quyết định khi nào hiển thị spinner, hủy yêu cầu hoặc báo lỗi.
2. **HTTP client library** cấu tạo thông điệp, kết nối tới điểm vào, đàm phán giao thức nếu được hỗ trợ, gửi và nhận dữ liệu. Quyết định có tự theo redirect, lưu cookie, dùng cache hoặc retry **phụ thuộc thư viện và cấu hình**.
3. **DNS/edge/gateway/LB** giúp đến đúng đích, áp chính sách và chọn upstream. Gateway có thể trả response sớm mà không gọi OrderService.
4. **HTTP server/framework** đọc request của chặng hiện tại, áp filter, định tuyến tới handler, parse dữ liệu và serialize response.
5. **OrderService** quyết định đơn hàng có tồn tại và người dùng có được xem hay không; truy vấn database hoặc downstream.
6. **Trên đường về**, gateway có thể bổ sung header, sử dụng cache hoặc xử lý lỗi upstream; thư viện HTTP đưa status/header/body hoặc báo lỗi truyền tải cho app client.
7. **App client** phân biệt kết quả `2xx` với `4xx`/`5xx`, kiểm tra định dạng body, cập nhật giao diện hoặc nghiệp vụ tiếp theo.

**Một request logic** không đồng nghĩa chỉ có một kết nối mạng. Nếu gateway tạo kết nối mới tới origin, mỗi chặng có timeout, TLS, pooling và log riêng.

## 3. Ranh giới với URL, DNS và TLS

### 3.1. Ứng dụng chọn đích; thư viện và hạ tầng tìm đường

URL minh họa:

```text
https://api.example.test:443/v1/orders/123?include=items
└scheme┘ └────host─────┘port└────path─────┘└─query───┘
```

| Quyết định | Ai thường chịu trách nhiệm? |
| --- | --- |
| Gọi API nào, chọn tài nguyên/ID và query nào | Ứng dụng client hoặc cấu hình nghiệp vụ |
| Chuẩn hóa/encode URL và tạo request target | Thư viện URI/HTTP, với dữ liệu do ứng dụng cung cấp |
| Tên miền phải trỏ tới hạ tầng nào | DNS/hạ tầng; phụ thuộc cấu hình zone, resolver và mạng |
| Phân giải hostname trong client | HTTP stack và resolver hệ điều hành hoặc resolver được cấu hình |
| Thiết lập TCP/TLS hoặc QUIC, xác minh chứng chỉ phía client | HTTP/TLS stack theo cấu hình; chứng chỉ và endpoint do hạ tầng vận hành |
| Quyết định backend thực sự nhận request | Reverse proxy/gateway/load balancer và service discovery |
| Path và method nào được xử lý | Route của gateway/framework và hợp đồng API của ứng dụng |

**DNS không tự biết nghiệp vụ** `/v1/orders/123`: DNS thường phân giải tên/địa chỉ, trong khi gateway/L7 proxy có thể route theo host, path và method. Tên miền public có thể phân giải ra IP của CDN hoặc load balancer, không nhất thiết là IP của origin.

### 3.2. HTTPS là trách nhiệm phối hợp

Khi gọi HTTPS, client stack thường xác minh chứng chỉ và hostname theo trust configuration. Hạ tầng quản lý chứng chỉ và điểm kết thúc TLS; ứng dụng cần **không tắt kiểm tra chứng chỉ** chỉ để “sửa nhanh” lỗi kết nối.

```mermaid
flowchart LR
    C["Client + TLS stack"] -->|"HTTPS/TLS #1"| E["Gateway\nTLS termination"]
    E -->|"HTTPS/TLS #2 hoặc HTTP nội bộ"| O["Origin"]
```

Chặng TLS #1 và #2 là hai quan hệ bảo mật riêng. HTTPS từ browser đến gateway **không tự bảo đảm** gateway → origin cũng mã hóa. Ngược lại, một load balancer L4 có thể dùng TLS passthrough mà không giải mã HTTP.

**TLS authentication và user authentication cũng khác nhau.** Chứng chỉ server giúp client xác thực endpoint mạng; bearer token/session cookie giúp API xác thực một người dùng hoặc client theo cơ chế ứng dụng. Dùng mTLS để xác thực service-to-service là lựa chọn hạ tầng/bảo mật riêng, vẫn cần xác định quyền trên từng tài nguyên.

## 4. Ranh giới với HTTP method, header, body và status

| Thành phần HTTP | Ứng dụng quyết định | Library/framework đảm nhiệm | Hạ tầng có thể ảnh hưởng |
| --- | --- | --- | --- |
| `GET`/`POST`/`PUT`/`DELETE` | Method phù hợp ngữ nghĩa API | Biểu diễn method đúng protocol | Gateway có thể chỉ cho phép một số method; không được biến đổi tùy tiện phá ngữ nghĩa |
| URL/path/query | Resource, filter, ID và cách encode dữ liệu đầu vào | Định dạng request target, URI handling | Rewrite path, route hostname, cân bằng đích |
| `Accept` | Media type response muốn nhận | Gửi header; content negotiation ở framework nếu cấu hình | CDN/cache cần phân biệt biến thể khi phù hợp |
| `Content-Type` | Kiểu dữ liệu body gửi/nhận theo hợp đồng | Serializer/parser, có thể tự gán khi API thư viện hỗ trợ | Proxy biến đổi body phải cập nhật metadata tương ứng |
| `Authorization`/cookie | Chọn cơ chế auth, giữ bí mật và cấp đúng credential | Gắn header/cookie theo API, cookie jar nếu cấu hình | Gateway có thể xác minh token; phải thiết lập trusted boundary |
| Request body | Dữ liệu cần tạo/cập nhật, ràng buộc nghiệp vụ | Serialize, encoding, framing, streaming | Giới hạn body, nén/giải nén, routing/filtering |
| HTTP status | Mapping kết quả nghiệp vụ với status hợp đồng | Thực thi response, cung cấp status cho caller | Gateway/proxy có thể **tự tạo** một status hoặc chuyển tiếp từ origin |
| Response body | Dữ liệu đúng và schema ổn định | Serialize/deserialize; xử lý truyền tải | Cache, compression hoặc response transformation theo cấu hình |
| `Cache-Control`/`ETag`/`Vary` | Chọn chính sách freshness, tính riêng tư và validator | Framework có thể hỗ trợ conditional response/cache API | Shared cache/CDN thực thi cache policy và cache key của tầng mình |
| `Location`/redirect | Xác định redirect có đúng nghiệp vụ không | Có thể tự theo redirect nếu cấu hình | Edge có thể redirect HTTPS hoặc đổi hostname |

### 4.1. Content negotiation

Client có thể gửi:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Accept-Encoding: gzip, br

```

**Ứng dụng** quyết định hệ thống có thể cung cấp báo cáo PDF tiếng Việt không; **framework** có thể chọn converter và xây response; **gateway/CDN** có thể cache và nén theo cấu hình. Response cần đặt metadata nhất quán như `Content-Type`, `Content-Language`, `Content-Encoding` và `Vary` khi các header request ảnh hưởng cách biểu diễn.

Không nhầm `Content-Type` của **request body** với `Accept` của **response mong muốn**. Nếu gửi JSON tới endpoint chỉ nhận XML, `415 Unsupported Media Type` có thể thích hợp; nếu client đòi một response format không được hỗ trợ, `406 Not Acceptable` có thể thích hợp theo chính sách thương lượng.

### 4.2. Status đến từ thành phần nào?

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"title":"Order not found","status":404}
```

Một status `404` có thể đến từ **gateway không có route** hoặc từ **OrderService không có đơn hàng**, thông qua adapter/framework. Cùng status không chứng minh cùng nguyên nhân. Tương tự:

- `401 Unauthorized` có thể do gateway hoặc security middleware yêu cầu credential hợp lệ.
- `403 Forbidden` có thể do chính sách edge hoặc domain từ chối quyền.
- `429 Too Many Requests` có thể do gateway áp giới hạn hoặc origin tự giới hạn.
- `502 Bad Gateway` thường do gateway/proxy gặp vấn đề upstream, nhưng vẫn phải đọc log chặng để biết nguyên nhân.
- `504 Gateway Timeout` là một **HTTP response** từ thành phần đóng vai gateway khi chờ upstream không kịp.
- DNS/TLS/connection failure có thể xảy ra khi **chưa hề có HTTP response**; khi đó không có status để ứng dụng đọc.

**Không dựa duy nhất vào status code để quy trách nhiệm cho lớp nào.** Dùng request ID, log từ edge/gateway, metrics upstream, application trace và database timing để tìm chặng gây lỗi.

## 5. Thư viện HTTP làm gì, và ứng dụng phải làm gì?

Một thư viện HTTP có thể cung cấp nhiều tính năng như connection pooling, TLS, redirect, cookies, cache, compression, retries và JSON serialization, nhưng **tập tính năng và mặc định khác nhau theo thư viện/phiên bản/cấu hình**.

| Công việc | Thư viện có thể cung cấp | Ứng dụng vẫn phải quyết định |
| --- | --- | --- |
| Gửi request | API request builder và I/O | Đúng URL/method/credentials |
| JSON request/response | Serializer/parser hoặc integration với JSON library | Schema, validation, lỗi dữ liệu, tương thích phiên bản API |
| Timeout | Connect timeout, request timeout, cancellation | Ngân sách thời gian nghiệp vụ và fallback |
| Redirect | Theo `Location` nếu được bật | Cho phép đi đâu, giữ credential/body ra sao, có rủi ro đổi method không |
| Retry | Có thể có retry trên một số failure, theo policy | Có an toàn với thao tác có side effect; giới hạn, backoff, idempotency |
| Cache | Có thể có HTTP cache nếu cấu hình | Dữ liệu có được cache, private hay public, TTL và invalidation |
| Cookies | Cookie store/jar khi hỗ trợ | Quyền/session, đăng xuất, CSRF và lưu credential an toàn |
| TLS | Verify certificate/hostname theo stack | Chọn trust config hợp lý, không bỏ qua chứng chỉ |
| HTTP version | Negotiation/implementation phù hợp | Không giả định chặng cuối dùng cùng version |
| Metrics/traces | Hook/interceptor/callback | Tên span, correlation ID, ẩn secret, phân tích lỗi nghiệp vụ |

Ví dụ, `java.net.http.HttpClient` của Java hỗ trợ HTTP/2 khi phù hợp, có builder cấu hình redirect và timeout; **không nên mặc định rằng nó tự xử lý JSON thành domain object hoặc tự tạo cơ chế retry an toàn cho đơn hàng**. App vẫn phải đọc status, kiểm tra body và bảo đảm đúng hợp đồng.

## 6. Ví dụ Java: ứng dụng sử dụng HTTP client library

Ví dụ dưới dùng **Java 17+**, chỉ dựa trên JDK (không cần dependency HTTP ngoài). Code minh họa một client đọc sản phẩm công khai. Host `api.example.test` chỉ là địa chỉ ví dụ, cần thay bằng endpoint hoạt động để chạy.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.NoSuchElementException;

public final class ProductApiClient {
    // Một HttpClient có thể được tái sử dụng để hưởng lợi từ connection pool.
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public String getProductJson(long productId)
            throws IOException, InterruptedException {
        if (productId <= 0) {
            throw new IllegalArgumentException("productId must be positive");
        }

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/" + productId))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            http.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();

        if (status == 200) {
            String type = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .toLowerCase(Locale.ROOT);
            if (!type.startsWith("application/json")) {
                throw new IOException("Unexpected Content-Type: " + type);
            }
            // Ví dụ trả chuỗi; ứng dụng thật cần parse và validate JSON.
            return response.body();
        }

        if (status == 404) {
            throw new NoSuchElementException(
                "Product does not exist: " + productId);
        }

        // Bao gồm 3xx, 4xx, 5xx còn lại: caller phải quyết định tiếp.
        throw new IOException("Product API returned HTTP " + status);
    }
}
```

Phân tích trách nhiệm:

1. **Ứng dụng** biết resource `/v1/products/{id}` và method `GET` là thích hợp; kiểm tra `productId` trước khi gửi.
2. **Thư viện JDK** xử lý HTTP request, kết nối, I/O, status và response body dưới dạng chuỗi.
3. **Ứng dụng cấu hình** connect timeout, request timeout và `Redirect.NEVER`. Không tự theo redirect giúp caller đánh giá `3xx`, đặc biệt khi endpoint có thể chuyển sang host khác.
4. **Ứng dụng kiểm tra** status `200`, loại media type và ý nghĩa `404`. `BodyHandlers.ofString()` chỉ chuyển body thành `String`; nó **không validate JSON schema**.
5. **Mọi `3xx`/`4xx`/`5xx` khác** đều được báo cho caller. Một hệ thống thật nên có kiểu lỗi rõ hơn, parser JSON và chính sách retry riêng nếu cần.
6. **Hạ tầng** định tuyến tên miền đến CDN/gateway/origin và có thể tạo response từ cache, redirect hoặc lỗi proxy. Code không thể suy ra điều đó chỉ từ status.

**Lưu ý về timeout:** `connectTimeout` chủ yếu liên quan thiết lập kết nối mới; khi tái sử dụng connection, giới hạn này không giống giới hạn toàn bộ nghiệp vụ. `HttpRequest.Builder.timeout` là giới hạn thời gian cho request ở phía client theo ngữ nghĩa JDK, nhưng không thể thay thế deadline xuyên suốt nhiều chặng downstream.

### 6.1. Phân biệt HTTP response với transport exception

Hai kiểu kết quả của `http.send(...)`:

```text
Trường hợp A: Có HTTP response
  send() -> HttpResponse
  response.statusCode() == 404 hoặc 503
  Ứng dụng đọc status, headers, body theo hợp đồng.

Trường hợp B: Không nhận được response HTTP hoàn chỉnh
  send() -> IOException / HttpTimeoutException / lỗi TLS...
  Không có response.statusCode() để đọc.
  Request có thể chưa đến origin, hoặc đã được xử lý rồi mới mất response.
```

`HttpTimeoutException` là một loại lỗi I/O; nó **không tương đương HTTP 408 hay 504**. `408 Request Timeout` và `504 Gateway Timeout` là status của **response thật** từ thành phần HTTP. Khi request lỗi do transport, việc tác dụng phụ ở server đã xảy ra hay chưa có thể không xác định được.

Một thư viện có thể có các retry nội bộ rất hạn chế theo loại lỗi/protocol, vì vậy phải xem cấu hình và hợp đồng. **Không mặc nhiên coi mọi lời gọi thư viện là đúng một lần truyền tới origin**.

## 7. Ví dụ server: framework chuyển HTTP thành nghiệp vụ

Ở phía server, HTTP runtime và framework quản lý parsing/routing/serialization; business service quyết định dữ liệu. Ví dụ **Spring Boot 3, Java 17+, Spring Web**:

```java
package example.orders;

import java.util.Map;
import java.util.Optional;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderDto(long id, String state) {}

@Service
class OrderService {
    private final Map<Long, OrderDto> orders =
        Map.of(123L, new OrderDto(123L, "CONFIRMED"));

    Optional<OrderDto> findVisibleOrder(long orderId) {
        // Minh họa: ứng dụng thật phải kiểm tra identity và quyền owner/tenant.
        return Optional.ofNullable(orders.get(orderId));
    }
}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> get(@PathVariable long id) {
        return service.findVisibleOrder(id)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Trong ví dụ:

- **Tomcat/Jetty/HTTP runtime** nhận kết nối, parse request và gửi response; **Spring MVC** map `GET /v1/orders/123` tới controller, xử lý tham số path và JSON response.
- **OrderController** là HTTP adapter: gọi service rồi ánh xạ có dữ liệu thành `200` và thiếu dữ liệu thành `404`.
- **OrderService** quyết định dữ liệu nghiệp vụ. Đoạn mã chỉ minh họa với `Map`; ứng dụng thật phải kiểm tra quyền người dùng trước khi trả đơn.
- **Proxy/gateway** phía trước có thể kiểm tra auth hoặc rate limit, route request hay tạo lỗi trước khi controller được gọi.

Nếu client gọi `DELETE /v1/orders/123` nhưng ứng dụng chỉ đăng ký `GET`, framework có thể trả `405 Method Not Allowed` mà **không hề gọi OrderService**. Nếu client gửi JSON sai cú pháp cho endpoint có body JSON, bộ parse/adapter có thể trả lỗi trước khi vào business method. Không đổ mọi `4xx` cho database.

## 8. Hạ tầng có thể tạo response trước ứng dụng

Hạ tầng thường gặp gồm **CDN/reverse proxy**, **API gateway**, **load balancer**, firewall/WAF, DNS và mạng. Chúng có thể có các chính sách riêng:

| Thành phần | Việc có thể thực hiện | Dấu hiệu và giới hạn |
| --- | --- | --- |
| DNS | Phân giải `api.example.test` sang địa chỉ phục vụ | DNS fail thường gây lỗi trước HTTP; DNS không tạo `404` cho route API |
| CDN | Cache response, terminate TLS, chuyển tới origin khi MISS | `200` có thể do cache HIT; origin không nhận request |
| Reverse proxy | Chọn upstream, thêm metadata/tracing, rewrite path, TLS terminate | Có thể trả `502`/`504`, redirect hoặc trang lỗi |
| API gateway | Match method/path, auth/quota/rate limit, CORS | Có thể trả `401`/`403`/`429` trước ứng dụng |
| L4 load balancer | Chuyển flow/kết nối tới endpoint | Không nhất thiết đọc HTTP headers/body |
| L7 load balancer | Phân phối theo HTTP request/host/path và health | Có thể tự tạo HTTP response khi không có upstream hợp lệ |
| Origin runtime | Parse HTTP và chuyển request tới ứng dụng | Có thể từ chối malformed request trước controller |
| Database/cache nội bộ | Cung cấp dữ liệu cho business service | Không tự trả HTTP status tới client trừ khi có lớp chuyển đổi |

### 8.1. Vì sao `200` không chứng minh ứng dụng đã chạy?

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN cache
    participant O as Origin app

    C->>E: GET /v1/products/42
    alt Cache HIT còn fresh
        E-->>C: 200 OK + JSON đã lưu
        Note over O: Không nhận request này
    else Cache MISS / cần revalidate
        E->>O: GET /v1/products/42
        O-->>E: 200 + body hoặc 304
        E-->>C: Response phù hợp
    end
```

Nếu origin trả `304 Not Modified` cho một conditional request của CDN, CDN có thể dùng body cũ để trả `200` cho client không đưa precondition. Vì vậy, status phía client không nhất thiết trùng status trên mỗi chặng.

### 8.2. Vì sao `502`/`504` không tự chỉ ra bug của ứng dụng?

Một gateway có thể trả `502` khi không nhận được phản hồi upstream hợp lệ, hoặc `504` khi upstream không phản hồi kịp. Nguyên nhân gốc có thể ở DNS nội bộ, TCP/TLS, connection pool, thread pool, database, downstream HTTP call hoặc logic nghiệp vụ chậm. Cần đo **connect time**, **upstream response time**, request trace và log tương ứng.

**Hạ tầng có thể tạo status, nhưng nguyên nhân cần sửa vẫn có thể nằm ở ứng dụng hoặc dependency.** Phải dùng bằng chứng thay vì đặt tên chủ sở hữu chỉ từ mã HTTP.

## 9. Ai quyết định retry, timeout và idempotency?

Đây là nơi ranh giới trách nhiệm dễ gây lỗi nghiêm trọng nhất.

### 9.1. Ba kiểu timeout

| Timeout | Chủ yếu áp dụng tại | Ví dụ |
| --- | --- | --- |
| **Connect timeout** | HTTP client / proxy khi thiết lập kết nối upstream | Không kết nối được máy đích trong 3 giây |
| **Read/request timeout** | HTTP client hoặc gateway đang đợi một request/chặng | Gateway chờ origin 5 giây rồi tạo `504` |
| **Business deadline** | Ứng dụng / hệ thống orchestration | Toàn bộ thao tác xem đơn phải có kết quả trong ngân sách 2 giây |

Các giới hạn có thể chồng lắp. Một read timeout của proxy không nhất thiết là giới hạn **tổng thời gian** nếu hạ tầng chỉ đo khoảng giữa các lần đọc; hiểu đúng semantics theo công cụ đang dùng. Với chuỗi client → gateway → origin → database, deadline cần tính đến chi phí mạng, queueing, serialize và downstream, không cộng thời gian một cách máy móc.

### 9.2. Retry là quyết định có tác dụng phụ

Giả sử client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-client-req-9

{"productId":42,"quantity":1}
```

Origin tạo đơn hàng và commit, nhưng kết nối đứt trước khi response `201 Created` tới client:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as OrderService
    participant D as Database
    C->>G: POST /v1/orders + Idempotency-Key
    G->>O: Forward POST
    O->>D: COMMIT đơn #123
    D-->>O: Thành công
    Note over C,G: Mất kết nối trước khi nhận response
    O-->>G: 201 Created + Location
    Note over C: Không rõ request đã hoàn tất hay chưa
```

Trách nhiệm:

- **Ứng dụng/client** quyết định có retry hay tra trạng thái; với thao tác có side effect phải tuân thủ hợp đồng idempotency.
- **Thư viện HTTP** chỉ thực hiện retry nếu được cấu hình/thiết kế; không thể tự biết rằng “đã ghi đơn hàng rồi”.
- **Gateway/LB** không nên tự phát lại mọi `POST` sau timeout mà không hiểu replay safety; retry ở nhiều tầng có thể nhân số request.
- **Origin/application service** phải triển khai quy tắc chống tạo trùng nếu API cam kết `Idempotency-Key`, lưu kết quả và xử lý các lần gọi lặp cùng key theo thiết kế.
- **Database** cung cấp transaction/constraint làm nền tảng cho tính đúng đắn; cache hay TLS không thể thay thế chúng.

`GET` theo ngữ nghĩa HTTP là safe/idempotent nên **thường dễ cân nhắc retry hơn**, nhưng vẫn cần giới hạn số lần, backoff/jitter, xét `Retry-After` và tổng deadline. `PUT`/`DELETE` idempotent theo ngữ nghĩa phương thức **không có nghĩa** mọi endpoint trong thực tế đều được triển khai đúng hoặc mọi hệ quả ngoại vi đều an toàn để retry; luôn xem hợp đồng API.

**Không suy ra “client timeout” nghĩa là server chưa làm việc.** Lỗi truyền tải có thể xảy ra sau khi origin đã hoàn tất xử lý nghiệp vụ.

## 10. Ranh giới của cache: library, CDN và application

Một hệ thống có thể có nhiều lớp cache:

```mermaid
flowchart LR
    B["Browser/app HTTP cache"] --> C["CDN/shared HTTP cache"]
    C --> O["Origin application"]
    O --> R["App cache\nRAM / Redis"]
    R --> D[("Database")]
```

| Lớp | Ai vận hành? | Cần giữ đúng điều gì? |
| --- | --- | --- |
| Browser/private HTTP cache | Browser hoặc thư viện HTTP có cache | Chính sách `private`, freshness, validator, cookie/session context |
| CDN/reverse proxy/shared HTTP cache | Hạ tầng | `Cache-Control`, `Vary`, cache key, dữ liệu công khai/riêng tư |
| App cache RAM/Redis | Ứng dụng và hạ tầng dữ liệu | TTL, invalidation, consistency, permission, cache stampede |
| Database | Hạ tầng lưu trữ và mã ứng dụng | Dữ liệu nguồn và transaction, không tự động thay thế mọi cache |

### 10.1. Ví dụ quy tắc HTTP cache

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

- **Ứng dụng/origin** phải xác định representation công khai hay cá nhân hóa, chọn validator đúng và chỉ định policy phù hợp.
- **HTTP framework** có thể hỗ trợ tạo `ETag`, xử lý `If-None-Match` và trả `304 Not Modified` nếu biểu diễn không đổi.
- **CDN/browser cache** tính freshness, key và `Vary`. Nếu cache HIT còn fresh, origin không nhận request mới.
- **Application cache** trong origin có thể lưu object sản phẩm nhưng không tự động đồng bộ với `max-age=60` ngoài CDN.

`Cache-Control: no-cache` **không cấm lưu**, mà yêu cầu revalidate trước khi dùng lại; `no-store` cấm cache tuân chuẩn lưu response/request tương ứng, nhưng không phải lệnh xóa mọi dữ liệu đã lưu trước đó. `private` ngăn shared cache lưu, có thể vẫn cho private cache lưu theo các điều kiện khác.

### 10.2. Cache và quyền

Không dùng response cacheable công khai cho `GET /v1/me` hoặc dữ liệu đơn hàng riêng theo tài khoản nếu điều đó có thể khiến người khác nhận cùng bản lưu. Gateway/CDN không tự biết JSON nào chứa thông tin nhạy cảm; ứng dụng và hạ tầng phải có hợp đồng cache policy rõ. `Vary` xử lý biến thể theo header nhưng không thay thế authorization và kiểm soát quyền ở origin.

## 11. Redirect và authentication: trách nhiệm chia sẻ

### Redirect

Origin hoặc gateway có thể trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42
```

**Ứng dụng** quyết định có nên chuyển URL nghiệp vụ; **framework/proxy** tạo đúng HTTP status và `Location`; **HTTP client library** có thể tự theo redirect nếu bật. Redirect tạo **request mới** từ client, khác với gateway forwarding nội bộ.

Cần phân biệt:
- `307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu giữ method/body khi tự theo.
- `303 See Other` thường hướng tới `GET` cho URL mới (ngoại trừ `HEAD`).
- `301`/`302` có hành vi tương thích lịch sử ở một số client, đặc biệt với `POST`.
- Chuyển tới origin khác có thể làm thay đổi phạm vi cookie/credentials; không tùy tiện chuyển bearer token tới URL không tin cậy.

### Authentication và CORS

- **Ứng dụng** xác định user/tenant có quyền đọc, tạo, sửa tài nguyên hay không. Gateway có thể kiểm tra token chung nhưng business authorization thường vẫn cần dữ liệu tài nguyên.
- **Security middleware/framework** cung cấp filter và công cụ xác thực; chính sách bảo mật đúng là trách nhiệm của người thiết kế/cấu hình.
- **Hạ tầng** có thể terminate TLS/mTLS, lọc request, chặn quota và cung cấp identity headers trên chặng tin cậy.
- **Trình duyệt** áp chính sách CORS khi JavaScript đọc cross-origin response; backend vẫn phải xác thực/phân quyền. CORS không tự chặn mọi HTTP client khác ngoài browser.

Nếu dùng header `Forwarded` hoặc `X-Forwarded-For`/`X-Forwarded-Proto` để phục hồi IP/scheme client gốc, **chỉ tin giá trị từ proxy đáng tin sau khi chuẩn hóa**. Client Internet có thể giả mạo các header này. Không đưa bearer token, session ID hoặc secret vào URL, query hay log công khai.

## 12. Ranh giới khi dùng HTTP/1.1, HTTP/2 và HTTP/3

Mỗi chặng có thể dùng version khác nhau:

```text
Browser --HTTP/3, QUIC/TLS--> CDN/Gateway
        --HTTP/2, TCP/TLS-----> Reverse proxy
        --HTTP/1.1, TCP-------> Origin HTTP runtime
```

| Vấn đề | HTTP stack/hạ tầng quản lý | Ứng dụng cần nắm |
| --- | --- | --- |
| HTTP/1.1 text start line và framing | Parser, serializer, connection behavior | Method/status/header/body vẫn mang ngữ nghĩa chuẩn |
| HTTP/2 frame/stream multiplexing | Protocol implementation, flow control | Nhiều request có thể dùng chung kết nối |
| HTTP/3 trên QUIC | QUIC stream, TLS, connection management | Không suy ra origin chạy HTTP/3 chỉ từ browser |
| Hop-by-hop fields | Proxy/runtime xử lý `Connection` và các trường liên quan theo phiên bản | Không dùng hop-by-hop headers làm hợp đồng end-to-end |
| End-to-end semantic fields | Proxy chuyển tiếp/biến đổi hợp lệ theo cấu hình | `Accept`, `Content-Type`, `Cache-Control` có ý nghĩa qua các chặng thích hợp |
| Streaming/body limits | Runtime/proxy và I/O library | Không buffer file lớn bất cẩn; xác định xử lý hủy/partial response |

HTTP version không tự giải quyết **ý nghĩa nghiệp vụ**. Ví dụ, HTTP/2 multiplexing không bảo đảm `POST` idempotent; HTTP/3 không thay thế auth hay transaction.

Một số công việc cần phối hợp: response stream có thể đã gửi header `200` và một phần body trước khi mã nghiệp vụ phát hiện lỗi. Khi byte đã gửi ra đường truyền, server có thể **không còn thay được status thành `500`**; phải thiết kế protocol ứng dụng và cách client phát hiện stream thiếu dữ liệu.

## 13. Chẩn đoán bằng bằng chứng thay vì đoán lớp

Một request chậm hoặc lỗi cần được quan sát từ nhiều điểm. Bảng sau hữu ích khi tìm chủ thể cần sửa:

| Biểu hiện | Điểm kiểm tra đầu tiên | Ai có thể cần sửa? |
| --- | --- | --- |
| DNS không phân giải được `api.example.test` | Resolver, DNS config, hostname được chọn | Hạ tầng DNS hoặc ứng dụng cấu hình URL sai |
| TLS certificate validation failure | Certificate chain, hostname, truststore, TLS endpoint | Hạ tầng chứng chỉ hoặc cấu hình client |
| `400` từ request JSON sai cú pháp | Body và `Content-Type`, converter/validation | Client app tạo dữ liệu hoặc server adapter kiểm tra |
| `404` với route không tồn tại | Bảng route gateway/framework | API config hoặc URL do client chọn |
| `404` với ID không có dữ liệu | Log handler/domain | Dữ liệu/nghiệp vụ hoặc client đưa ID sai |
| `401` khi token hết hạn | Token/session validation, `WWW-Authenticate` nếu có | Client auth flow hoặc service auth |
| `403` cho tài nguyên riêng | Identity/permission, policy | Domain authorization hoặc gateway policy |
| `429` | Rate limiter/quota và khóa giới hạn | Hạ tầng gateway hoặc ứng dụng thiết kế quota |
| `502`/`504` | Upstream connect/read log, network, origin processing | Gateway, LB, runtime, DB hoặc service chậm |
| `503` | Health/readiness, overload, maintenance, upstream availability | Hạ tầng hoặc ứng dụng không sẵn sàng |
| Body JSON không đúng schema | Content-Type, body, serializer và API contract | Server application và client parser |
| Client timeout mà server đã ghi đơn | Correlation ID, transaction, idempotency log | Ứng dụng và retry policy, có thể kèm hạ tầng |
| Sai ngôn ngữ từ CDN | `Vary`, cache key, `Accept-Language` | Origin header policy và shared cache config |
| Chỉ một browser thấy dữ liệu cũ | Browser/Service Worker cache và CDN cache HIT | Chính sách cache/invalidation, không nhất thiết lỗi DB |

### 13.1. Request ID và distributed tracing

Mỗi chặng nên có thông tin đủ để nối một request qua hệ thống:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order API
    participant DB as Database
    C->>G: GET /orders/123 + request ID
    Note over G: Ghi route, upstream, timing
    G->>O: Forward + trace context đã chuẩn hóa
    Note over O: Ghi handler, business result, timing
    O->>DB: Query
    DB-->>O: Data
    O-->>G: 200 OK
    G-->>C: 200 OK
```

- **Edge/gateway:** ghi thông tin route, cache HIT/MISS, upstream target, upstream status, timeout và thời gian.
- **HTTP runtime/framework:** ghi handler, validation/auth/filter result, thời gian serialize/đọc body khi có số liệu.
- **Business service:** ghi loại thao tác, kết quả, transaction, downstream duration và lỗi theo mã nghiệp vụ.
- **Client:** ghi URL đã loại secret, status hoặc lỗi transport, request ID và thời gian quan sát.

Có thể dùng `traceparent` theo chuẩn tracing hoặc request ID nội bộ; **ID được client đưa vào phải kiểm tra/chuẩn hóa** theo ranh giới tin cậy. Request ID **không phải** credential/session ID và không nên chứa dữ liệu cá nhân. Không ghi `Authorization`, `Cookie`, token hay raw body nhạy cảm chỉ để debug.

### 13.2. Câu hỏi thực tế trước khi kết luận

1. **Có HTTP response thật không?** Nếu không, ưu tiên lỗi DNS/TCP/TLS, timeout/cancellation và khả năng request đã đi đến server chưa.
2. **Response do ai tạo?** Kiểm tra gateway logs, cache metadata và upstream status; status client thấy có thể khác status origin.
3. **Request có vào handler nghiệp vụ không?** Xem route/filter/validation và logs, thay vì kết luận từ `4xx`.
4. **Đã có side effect chưa?** Với `POST`/`PUT`/`DELETE`, kiểm tra transaction, idempotency key và kết quả thực tế trước retry.
5. **Có bao nhiêu timeout và retry layer?** Một retry ở client + gateway + service có thể nhân lượng request.
6. **Representation có bị cache/biến đổi không?** Kiểm tra `Cache-Control`, `Vary`, `ETag`, `Content-Encoding` và custom cache key.

## 14. Thực hành với curl theo từng trách nhiệm

Các hostname `*.example.test` là địa chỉ minh họa, **không đảm bảo có endpoint hoạt động**. Muốn thử cần thay bằng host trong môi trường học tập.

### 14.1. Xem response từ điểm vào

```bash
# Status, header và body do client thấy
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Quan sát kết nối / protocol ở chặng curl gọi
curl --verbose https://api.example.test/v1/products/42
```

`--verbose` có thể lộ header xác thực, cookie hoặc thông tin nhạy cảm. Chỉ chia sẻ log đã che dữ liệu. Nó không hiển thị đầy đủ kết nối **gateway → origin** nếu không có công cụ/log ở chặng đó.

### 14.2. Xem redirect và cache

```bash
# Mặc định không tự đi theo redirect; có thể thấy 3xx + Location
curl --include https://api.example.test/old-path

# Chủ động theo redirect và xem hành trình
curl --include --location https://api.example.test/old-path

# Conditional GET nếu server có ETag đúng
curl --include \
  --header 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

`304 Not Modified` không có response body. Nếu client/cache chưa có representation tương ứng, không thể coi `304` là JSON rỗng. Việc `curl` gửi request có điều kiện chỉ minh họa giao thức; cache ở thư viện/client muốn tái sử dụng body phải có cơ chế lưu trữ phù hợp.

### 14.3. Phân biệt lỗi server với lỗi đường truyền

```bash
# API trả status 404 hoặc 500 (nếu server thực sự trả): curl vẫn có HTTP response
curl --include https://api.example.test/v1/products/999999

# Giới hạn thời gian phía curl; xảy ra timeout chưa chắc có HTTP status
curl --verbose \
  --connect-timeout 3 \
  --max-time 5 \
  https://api.example.test/v1/products/42
```

Nếu curl hết `--max-time`, kết quả có thể bị dừng giữa đường; tùy tiến trình request, **origin có thể vẫn đang xử lý hoặc đã hoàn thành**. Thời gian chờ của client không thay thế kiểm soát timeout và retry ở gateway/origin.

## 15. Những hiểu nhầm cần tránh

- **“Viết `http.send()` là ứng dụng đang tự điều khiển TCP/TLS.”** Không. Ứng dụng gọi abstraction; thư viện và transport stack thực hiện phần thấp hơn.
- **“HTTP library sẽ hiểu thao tác thanh toán để retry chính xác.”** Không. An toàn nghiệp vụ/idempotency phải do thiết kế ứng dụng/API đảm bảo.
- **“Cấu hình HTTPS public nghĩa là mọi chặng đến origin đều mã hóa.”** Không. Phải kiểm tra TLS termination và upstream transport.
- **“Gateway đã xác thực thì origin không cần phân quyền tài nguyên.”** Không. Phải thiết kế trust boundary và quyền theo resource.
- **“`502` hoặc `504` cho biết chính xác class Java bị lỗi.”** Không. Đó là response của một thành phần gateway trong tình huống upstream; root cause cần tracing.
- **“Có `200` là chắc origin vừa chạy.”** Không. CDN/shared cache có thể trả `200` từ bản lưu.
- **“`404` luôn do nghiệp vụ không thấy bản ghi.”** Không. Gateway/router/framework có thể không tìm thấy route.
- **“`no-cache` nghĩa là không lưu.”** Không. Nó yêu cầu revalidation trước khi dùng bản lưu.
- **“HTTP/3 ở browser nghĩa là Java service phải chạy QUIC.”** Không. Gateway có thể chuyển đổi giao thức trên từng chặng.
- **“TLS certificate hợp lệ nghĩa là user đã đăng nhập.”** Không. Xác thực endpoint transport khác user/session authentication.
- **“Timeout là không có side effect.”** Không. Origin có thể đã commit trước khi response bị mất.
- **“Connection pool, HTTP cache và application cache là một.”** Không. Pool tối ưu kết nối, HTTP cache lưu representation, app cache lưu dữ liệu nghiệp vụ.
- **“Framework quyết định chuẩn nghiệp vụ `409` hay `422` cho hết hàng.”** Framework giúp tạo response; hợp đồng API/ứng dụng phải chọn ánh xạ nhất quán.

## 16. Tình huống tự kiểm tra

**Tình huống A.** Mobile app tạo `GET /v1/orders/123` bằng Java HttpClient, nhưng DNS không phân giải được `api.example.test`. Lớp nào cần kiểm tra đầu tiên? Có HTTP status để đọc không?

**Tình huống B.** Gateway xác thực access token hợp lệ rồi chuyển request đến OrderService. Người dùng A yêu cầu xem đơn hàng thuộc người dùng B. Ai phải quyết định có trả dữ liệu không?

**Tình huống C.** Trình duyệt nhận `200` JSON sản phẩm, nhưng origin không có request log. Có phải ứng dụng đã ghi log sai? Thành phần trung gian nào cần kiểm tra?

**Tình huống D.** Client nhận `504 Gateway Timeout` sau 5 giây, nhưng backend ghi rằng nó tạo đơn hàng thành công ở giây thứ 6. Việc này có thể xảy ra không? Client có nên retry `POST` ngay không?

**Tình huống E.** Ứng dụng gọi `GET /v1/reports/7` với `Accept: application/pdf` nhưng server chỉ có JSON. Lớp nào quyết định API hỗ trợ định dạng nào, và framework có thể giúp việc gì?

**Tình huống F.** Browser nói HTTP/3 với CDN, CDN nói HTTP/2 với gateway và gateway nói HTTP/1.1 với origin. Liệu nghiệp vụ phải sửa logic `GET`/`POST` theo từng phiên bản không?

**Tình huống G.** Client A và B nhận sai ngôn ngữ từ CDN dù origin trả đúng bản `vi` và `en` theo `Accept-Language`. Ai cần xem lại cấu hình nào?

**Tình huống H.** Lập trình viên bật auto-follow redirect cho API gửi bearer token. Response chuyển sang một host khác không tin cậy. Vì sao phải kiểm tra cả chính sách thư viện và hợp đồng ứng dụng?

**Tình huống I.** Origin nhận request hợp lệ, service trả `OrderNotFound`, controller biến thành `404`. Trong ví dụ này HTTP runtime, adapter và domain mỗi bên làm gì?

**Tình huống J.** Khi một request timeout, client, gateway và OrderService đều cấu hình retry ba lần. Vấn đề gì có thể xuất hiện và nên quyết định lại trách nhiệm ở đâu?

### Gợi ý đáp án

1. A: Kiểm tra URL/app config và DNS/resolver/network; đây có thể là lỗi trước HTTP nên không có status code.
2. B: Quyền theo đối tượng tài nguyên phải được kiểm tra ở origin/application hoặc policy engine có đủ dữ liệu và ranh giới tin cậy; token hợp lệ một mình không đủ.
3. C: CDN hoặc reverse proxy cache HIT có thể trả dữ liệu mà không gọi origin; kiểm tra `Age`, cache HIT/MISS và logs edge.
4. D: Có. Gateway có thể timeout trước khi backend hoàn thành; retry `POST` cần idempotency key/đối soát để tránh đơn trùng.
5. E: Ứng dụng và hợp đồng API quyết định định dạng hỗ trợ; framework/controller có thể thương lượng nội dung và tạo `406` hoặc response phù hợp.
6. F: Không. Mỗi chặng HTTP có framing/transport riêng; method/status và nghiệp vụ cơ bản giữ nguyên ngữ nghĩa.
7. G: Origin cần khai báo `Vary: Accept-Language` khi header này ảnh hưởng representation, CDN phải dùng cache key/variant đúng.
8. H: Thư viện có thể tự tạo request mới; app phải xem phạm vi redirect và credential, tránh lộ token sang host không tin cậy.
9. I: Runtime nhận/gửi HTTP; controller/adapter route và ánh xạ kết quả thành `404`; domain xác định đơn hàng không có.
10. J: Có thể tạo **retry amplification** và side effect trùng; cần một chính sách retry thống nhất, giới hạn/deadline, phân biệt idempotent và thao tác ghi, tránh các lớp cùng phát lại vô điều kiện.

---

**Ghi nhớ:** Trong một hành trình HTTP, **ứng dụng** sở hữu ý nghĩa tài nguyên, quy tắc nghiệp vụ, quyền và chính sách xử lý kết quả; **thư viện/framework HTTP** cung cấp cơ chế tạo/parse/gửi request–response, xử lý kết nối và hỗ trợ tính năng theo cấu hình; **hạ tầng** cung cấp DNS, routing, TLS endpoint, proxy, gateway, cân bằng tải và cache ở các chặng. Ranh giới này có thể giao nhau và phải được xác lập bằng cấu hình, hợp đồng API, log và tracing. Khi gặp lỗi, hãy hỏi **request đã tới đâu, response do ai tạo, side effect đã xảy ra chưa và quyết định đúng đắn thuộc lớp nào** trước khi sửa code hoặc thay đổi retry/timeout.
