# API fluent cho GET, POST, PUT, PATCH và DELETE

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy phải xây đúng URI, method, headers và body, nhận diện đúng phản hồi/lỗi, áp dụng xác thực, timeout, retry và quản lý kết nối theo hợp đồng dịch vụ. **Spring RestClient** cung cấp API đồng bộ theo phong cách *fluent*: ta đọc chuỗi lời gọi gần như một câu mô tả yêu cầu HTTP, thay vì tự tạo request và xử lý luồng bytes ở mọi lần gọi.

Bài thuộc chương **Spring RestClient**, tập trung vào năm phương thức thông dụng: **GET, POST, PUT, PATCH và DELETE**. Ví dụ chạy với Java 17+ và Spring Framework 6.1+ (RestClient được giới thiệu từ Spring Framework 6.1). Host `https://api.partner.example` chỉ là địa chỉ minh họa; ứng dụng thật cần endpoint, xác thực và hợp đồng API thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cấu trúc chuỗi lệnh `RestClient.builder() → get()/post()/put()/patch()/delete() → uri()/headers()/body() → retrieve()/exchange()`.
2. Tạo GET có path variables, query parameters và `Accept`; tránh ghép chuỗi URI không an toàn.
3. Tạo POST/PUT/PATCH với DTO, `Content-Type` và JSON message converter đúng hợp đồng.
4. Tạo DELETE, xử lý response không có body và hiểu idempotency không đồng nghĩa status lần nào cũng giống nhau.
5. Phân biệt `retrieve().body()`, `retrieve().toEntity()`, `retrieve().toBodilessEntity()` và `exchange()`.
6. Phân loại lỗi 4xx/5xx, network/timeout và redirect, tránh retry một thao tác ghi không an toàn.
7. Chọn `ClientHttpRequestFactory` phù hợp (JDK, Apache HttpClient 5, ...) và hiểu hành vi transport không do fluent API quyết định hoàn toàn.
8. Viết unit/integration tests kiểm tra method, URI, headers, body và trường hợp lỗi trước khi đưa client vào production.

## 2. Mô hình hoạt động của Spring RestClient

`RestClient` nằm trong `org.springframework.web.client`. Nó là **HTTP client đồng bộ**: lời gọi terminal như `retrieve().body(...)` hoặc `exchange(...)` thực hiện I/O và thường giữ thread gọi cho đến khi có kết quả/lỗi. Khả năng HTTP/2, connection pool, TLS, proxy hoặc redirect phụ thuộc vào **HTTP request factory/engine** được cấu hình bên dưới.

~~~mermaid
flowchart LR
    A["Nghiệp vụ: cần lấy/tạo/cập nhật/xóa đơn"] --> B["RestClient fluent API"]
    B --> C["URI builder, headers, body"]
    C --> D["HttpMessageConverter: JSON/text/binary"]
    D --> E["ClientHttpRequestFactory"]
    E --> F["JDK HttpClient / Apache HttpClient 5 / engine khác"]
    F --> G["Dịch vụ đối tác"]
    G --> H["HTTP status + headers + response bytes"]
    H --> I["retrieve / exchange"]
    I --> J["DTO, ResponseEntity hoặc exception"]
~~~

Các tầng cần được hiểu riêng:

| Tầng | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| **Fluent request spec** | Gửi method nào, URI nào, header/body nào? | `.post().uri("/orders").body(dto)` |
| **HTTP message converter** | DTO Java chuyển thành bytes ra sao? | Jackson JSON converter, String converter |
| **ClientHttpRequestFactory** | Kết nối, timeout, proxy, TLS và redirect được thực hiện thế nào? | `JdkClientHttpRequestFactory` hoặc `HttpComponentsClientHttpRequestFactory` |
| **Response spec** | Đọc body, headers, status và ánh xạ lỗi thế nào? | `retrieve().toEntity(OrderView.class)` |
| **Nghiệp vụ** | Khi nào retry, dùng idempotency key, có quyền truy cập? | Service/gateway policy |

Đặt `Content-Type: application/json` không tự làm một `String` hoặc DTO trở thành JSON hợp lệ. **Message converter** phải hỗ trợ kiểu dữ liệu và media type tương ứng. Tương tự, thấy response `200` không chứng minh dữ liệu đã được parse đúng schema.

## 3. Khởi tạo và tái sử dụng RestClient

### 3.1. RestClient đơn giản

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
        .build();
~~~

`baseUrl(...)` được áp dụng cho URI tương đối. `defaultHeader(...)` cung cấp header mặc định khi request chưa đặt riêng header đó theo quy tắc builder. Không đặt token cá nhân/tenant vào default header của **client dùng chung** nếu credential thay đổi theo request.

`RestClient` sau `build()` có thể được chia sẻ giữa các lời gọi để không phải cấu hình lặp đi lặp lại. Nhưng chính sách kết nối phụ thuộc engine; việc tạo một `RestClient` mới cho mọi API call thường không cần thiết và có thể khiến bạn khó quản lý tài nguyên pool/transport.

### 3.2. Chọn transport một cách tường minh

Khi muốn sử dụng JDK HttpClient bên dưới:

~~~java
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

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(factory)
        .build();
~~~

Trong production, bổ sung timeout phản hồi/đọc, deadline nghiệp vụ và chính sách pool nếu backend hỗ trợ. **`connectTimeout` không phải deadline toàn bộ lời gọi**; không kết luận rằng một request luôn kết thúc trong hai giây chỉ vì connect timeout là hai giây.

Nếu ứng dụng dùng Apache HttpClient 5:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CloseableHttpClient apache = HttpClients.custom()
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();

// Đóng apache/connection manager khi application shutdown.
~~~

`RestClient` không thay thế được quản lý lifecycle của engine. Để dùng lâu dài, tạo transport/client thành bean được quản lý, có cơ chế đóng khi ứng dụng dừng. Hành vi retry, redirect và PATCH có thể khác giữa `JdkClientHttpRequestFactory`, Apache factory và các factory khác; hãy kiểm thử với đúng backend của production.

### 3.3. Không nhầm với các API khác

| API | Phong cách | Khi phù hợp |
| --- | --- | --- |
| **RestClient** | Đồng bộ, fluent | Ứng dụng Spring MVC/worker đồng bộ; cần chain dễ đọc và converters |
| **RestTemplate** | Đồng bộ, nhiều method như `getForObject`/`exchange` | Mã cũ hoặc hệ thống đã có sẵn; RestClient mang API fluent hiện đại hơn |
| **WebClient** | Reactive, `Mono`/`Flux` | Ứng dụng reactive, cần backpressure/async pipeline phù hợp |
| **JDK HttpClient** | HTTP client tiêu chuẩn của JDK | Muốn tự kiểm soát request/BodyPublisher mà không dùng API Spring cấp cao |

Tên method như `post()` có thể giống nhau nhưng **mô hình thực thi không giống nhau**. `RestClient` là blocking API; đừng tưởng nó trở thành non-blocking chỉ vì tên chain trông giống `WebClient`.

## 4. Cú pháp fluent: từ request spec đến response spec

Một chuỗi lệnh điển hình:

~~~java
OrderView order = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);
~~~

Mỗi phần có vai trò riêng:

1. `get()` chọn HTTP method **GET** và tạo request spec.
2. `uri("/v1/orders/{id}", "A-42")` giải path variable theo URI template.
3. `accept(MediaType.APPLICATION_JSON)` yêu cầu server trả JSON.
4. `retrieve()` mở response spec theo cơ chế mặc định (bao gồm xử lý status lỗi).
5. `body(OrderView.class)` thực thi lời gọi và dùng converter giải mã body thành DTO.

Với các method có body, bạn thường bổ sung `contentType(...)` và `body(...)` **trước** `retrieve()`. Một chuỗi chưa có terminal operation tương ứng chưa nhất thiết thực hiện trao đổi HTTP.

~~~mermaid
flowchart TD
    A["RestClient dùng chung"] --> B{"Chọn HTTP method"}
    B --> C["get / post / put / patch / delete"]
    C --> D["uri + headers + accept / contentType"]
    D --> E{"Có request body?"}
    E -- Có --> F["body(dto / text / resource)"]
    E -- Không --> G["Không gắn body"]
    F --> H{"Cách xử lý response"}
    G --> H
    H --> I["retrieve().body / toEntity / toBodilessEntity"]
    H --> J["exchange((request,response) -> ...)"]
    I --> K["Giải mã + default status handling"]
    J --> L["Toàn quyền đọc status/body trong callback"]
~~~

## 5. GET: truy xuất tài nguyên và query parameters

### 5.1. GET một đơn hàng

~~~java
import org.springframework.http.MediaType;

OrderView found = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);
~~~

Response thành công có thể là `200 OK` chứa JSON object. Nếu endpoint trả `204 No Content`, `body(OrderView.class)` có thể trả `null`. Hãy xác định contract: request lấy một đơn có bắt buộc phải có body không, hay cho phép vắng mặt.

**GET là method safe và idempotent** theo semantics HTTP. Nhưng vẫn có thể cần phân quyền, timeout và tránh retry vô hạn. Không gửi body GET khi API không quy định rõ vì các proxy/server có thể xử lý khác nhau.

### 5.2. GET danh sách có phân trang

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;

List<OrderView> orders = restClient.get()
        .uri(builder -> builder
                .path("/v1/orders")
                .queryParam("page", 1)
                .queryParam("size", 20)
                .queryParam("status", "PAID")
                .build())
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(new ParameterizedTypeReference<List<OrderView>>() {});
~~~

Với generic type `List<OrderView>`, dùng `ParameterizedTypeReference` để converter biết kiểu phần tử. `List.class` chỉ biểu diễn raw type, có thể dẫn đến các phần tử được map thành cấu trúc chung như `Map` thay vì `OrderView`.

Trước khi tạo URI phải kiểm tra `page >= 1` và `size` trong giới hạn server cho phép. Không “sửa” `size=0` thành default một cách âm thầm nếu hợp đồng xem đó là giá trị không hợp lệ.

### 5.3. Query chứa ký tự đặc biệt

Giả sử keyword là `"cà phê & bánh"`. Đừng nối `"?keyword=" + keyword` vì dấu `&` sẽ thay đổi cấu trúc query. Hãy dùng **URI template variable** để builder mã hóa giá trị theo ngữ cảnh:

~~~java
import java.util.Map;

String keyword = "cà phê & bánh";

List<OrderView> result = restClient.get()
        .uri(builder -> builder
                .path("/v1/orders")
                .queryParam("keyword", "{keyword}")
                .build(Map.of("keyword", keyword)))
        .retrieve()
        .body(new ParameterizedTypeReference<List<OrderView>>() {});
~~~

Cách mã hóa thực tế chịu ảnh hưởng cấu hình `UriBuilderFactory`/encoding mode. Với cấu hình thông thường của Spring, giá trị URI variable được mã hóa để `&` không tạo thêm query key. **Không percent-encode trước rồi yêu cầu builder encode lần nữa**, vì dễ tạo double encoding (ví dụ `%20` thành `%2520`). Test bằng server thực tế để xác nhận keyword sau decode giữ đúng nghĩa.

Đối với `tenantId`/`orderId` trong path, luôn kiểm tra miền giá trị; encoding không thay thế kiểm tra quyền hay chống chèn path segment.

## 6. POST: tạo tài nguyên hoặc thực hiện thao tác

POST thường mang request body và có thể gây side effect. Giả sử API nhận JSON:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-A42

{"sku":"CA-PHE","quantity":2,"note":"Cà phê sữa"}
~~~

### 6.1. POST DTO qua message converter

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

CreateOrderRequest input = new CreateOrderRequest(
        "CA-PHE", 2, "Cà phê sữa");

ResponseEntity<OrderView> response = restClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", "create-order-A42")
        .body(input)
        .retrieve()
        .toEntity(OrderView.class);

int status = response.getStatusCode().value();
OrderView created = response.getBody();
java.net.URI location = response.getHeaders().getLocation();
~~~

`.body(input)` không gọi `toString()` để tạo JSON. Spring chọn **`HttpMessageConverter`** dựa trên đối tượng, media type và converters có trên classpath. Với Jackson converter, record/DTO được serialize thành JSON; nếu thiếu converter thích hợp, thao tác có thể thất bại trước hoặc khi gửi request.

**`201 Created`** thường dùng khi tạo tài nguyên. `Location`, nếu có, có thể chỉ URI của tài nguyên mới; **201 + Location không phải redirect**. Không giả định mọi POST thành công đều trả 201 và JSON object: server có thể trả 200/202/204 tùy hợp đồng.

### 6.2. Vì sao dùng toEntity thay vì body?

`retrieve().body(OrderView.class)` trả giá trị đã giải mã nhưng không giữ đầy đủ metadata status/headers cho caller. `retrieve().toEntity(OrderView.class)` trả `ResponseEntity<OrderView>` gồm **status, headers và body**.

POST tạo tài nguyên thường cần xử lý:

- `201`: lấy tài nguyên và Location.
- `202`: công việc được chấp nhận nhưng có thể chưa hoàn tất; đọc job ID/URL theo hợp đồng.
- `204`: thành công nhưng không có body; không cố parse JSON.
- `409` hoặc `422`: lỗi trạng thái/dữ liệu theo hợp đồng.
- Timeout sau POST: server có thể đã tạo tài nguyên; không retry mù.

### 6.3. Idempotency-Key và retry

`Idempotency-Key` hữu ích nếu **server có triển khai** cơ chế nhận dạng yêu cầu trùng. Một POST có body hoàn toàn có thể gửi lại về mặt kỹ thuật nhưng **không tự trở thành idempotent**. Nếu retry cùng thao tác, phải giữ đúng key, payload, scope và ngân sách retry; tránh tạo key mới cho mỗi attempt.

Đối với POST thanh toán/tạo đơn, khi client gặp timeout sau khi gửi body, không thể suy ra server chưa ghi dữ liệu. Nên tra cứu trạng thái hoặc dùng idempotency theo contract trước khi thử lại.

## 7. PUT: thay thế trạng thái tài nguyên theo hợp đồng

PUT mang ý nghĩa đặt representation của tài nguyên đích. Nó **idempotent theo hiệu ứng mong muốn** của HTTP: lặp cùng một request có hiệu ứng thay thế tương đương, dù status/metrics/log lần sau có thể khác.

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

ReplaceOrderRequest replacement = new ReplaceOrderRequest(
        "CA-PHE", 3, "Ít đá");

ResponseEntity<Void> response = restClient.put()
        .uri("/v1/orders/{id}", "A-42")
        .contentType(MediaType.APPLICATION_JSON)
        .body(replacement)
        .retrieve()
        .toBodilessEntity();

System.out.println("HTTP " + response.getStatusCode().value());
~~~

Sử dụng `toBodilessEntity()` khi chỉ cần status/headers, không cần parse response body. Trường hợp server trả `204 No Content` là ví dụ thông dụng; **không nên ép mọi PUT phải trả 204**. Nếu server trả JSON của tài nguyên đã cập nhật, có thể chọn `toEntity(OrderView.class)`.

### 7.1. PUT không phải PATCH

Đừng tùy tiện gửi chỉ một field qua PUT nếu contract mô tả PUT là **thay thế toàn bộ**. Một representation thiếu field có thể bị hiểu là xóa/reset phần không được gửi. Ngược lại, một số API ngoài đời định nghĩa PUT theo cách riêng; client phải tuân thủ contract thực tế thay vì tự suy diễn.

### 7.2. Bảo vệ cập nhật đồng thời bằng ETag

Giả sử caller đã đọc tài nguyên với ETag `"v7"` và muốn tránh ghi đè cập nhật mới:

~~~java
ResponseEntity<Void> response = restClient.put()
        .uri("/v1/orders/{id}", "A-42")
        .header("If-Match", "\"v7\"")
        .contentType(MediaType.APPLICATION_JSON)
        .body(replacement)
        .retrieve()
        .toBodilessEntity();
~~~

Server có thể trả **412 Precondition Failed** nếu ETag không còn khớp. ETag/`If-Match` chỉ hoạt động đúng nếu server phát hành và kiểm tra validator theo contract; không tự tạo ETag từ timestamp tùy ý rồi coi là bảo đảm optimistic concurrency.

## 8. PATCH: cập nhật một phần theo media type

PATCH truyền một **patch document** mô tả thay đổi; cú pháp và semantics phụ thuộc `Content-Type`. Không có một cách áp dụng PATCH duy nhất cho mọi server.

Hai media type phổ biến:

| Media type | Dạng payload | Ví dụ semantics |
| --- | --- | --- |
| **`application/merge-patch+json`** | Object JSON chứa field muốn thay đổi | `{"status":"PAID"}` ghi đè field status; `null` có semantics xóa field theo chuẩn Merge Patch |
| **`application/json-patch+json`** | Mảng operations (add/remove/replace/test, ...) | `[{"op":"replace","path":"/status","value":"PAID"}]` |

### 8.1. PATCH bằng JSON Merge Patch

~~~java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

ResponseEntity<Void> changed = restClient.patch()
        .uri("/v1/orders/{id}", "A-42")
        .contentType(
                MediaType.parseMediaType("application/merge-patch+json"))
        .body(Map.of("status", "PAID"))
        .retrieve()
        .toBodilessEntity();
~~~

Đây chỉ là patch hợp lệ khi API phía server hỗ trợ **JSON Merge Patch**. Trường hợp cần set một field về `null`, không dùng `Map.of(...)` vì Java không cho phép null trong `Map.of`; phải dùng một DTO/`Map` có biểu diễn null rõ ràng và cấu hình serializer không vô tình bỏ field đó.

### 8.2. PATCH bằng JSON Patch

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.http.MediaType;

var operations = List.of(
        Map.of("op", "replace", "path", "/status", "value", "PAID"));

ResponseEntity<Void> updated = restClient.patch()
        .uri("/v1/orders/{id}", "A-42")
        .contentType(
                MediaType.parseMediaType("application/json-patch+json"))
        .body(operations)
        .retrieve()
        .toBodilessEntity();
~~~

Đường dẫn `/status` là **JSON Pointer** bên trong tài liệu cần patch, không phải URI path của HTTP request. Server vẫn phải xác thực operations, quyền, schema và điều kiện cạnh tranh.

**PATCH không mặc nhiên idempotent.** Một patch “tăng số lượng lên một” có thể tạo hiệu ứng khác qua mỗi lần gửi, trong khi “thay status bằng PAID” có thể idempotent theo thiết kế. Cần xem semantics cụ thể, cơ chế `If-Match` hoặc idempotency trước khi retry.

### 8.3. PATCH và lựa chọn request factory

Spring `RestClient.patch()` là API cấp cao. Khả năng **gửi PATCH thực sự** phụ thuộc `ClientHttpRequestFactory`. Một số implementation dựa trên `HttpURLConnection` có hạn chế đối với PATCH, trong khi JDK `HttpClient` hoặc Apache HttpClient 5 hỗ trợ method tùy chỉnh tốt hơn.

Nếu gặp exception “Invalid HTTP method: PATCH” hoặc lỗi tương tự, hãy kiểm tra **factory/transport thực tế**, không tự động sửa contract bằng cách biến PATCH thành POST. Không gửi `X-HTTP-Method-Override` nếu đối tác không quy định cơ chế đó.

## 9. DELETE: yêu cầu xóa và phản hồi không có body

~~~java
import org.springframework.http.ResponseEntity;

ResponseEntity<Void> removed = restClient.delete()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .toBodilessEntity();

System.out.println("Delete status = "
        + removed.getStatusCode().value());
~~~

DELETE thường không có request body trong các REST API thông dụng. Một số hệ thống định nghĩa DELETE có body, nhưng semantics chung của HTTP không cho nội dung body DELETE ý nghĩa được tiêu chuẩn hóa; không thêm body nếu contract không yêu cầu. Nếu bắt buộc gửi DELETE có body, `restClient.method(HttpMethod.DELETE)` cung cấp request spec cho method tường minh, nhưng phải kiểm tra backend và server.

DELETE là idempotent về **hiệu ứng mong muốn**: sau khi xóa, tài nguyên không còn. Tuy vậy:

- Lần đầu có thể trả `204 No Content`.
- Lần thứ hai có thể trả `404 Not Found`.
- Một dịch vụ dùng soft-delete có thể có semantics riêng về quyền và khả năng phục hồi.

Không coi 404 sau DELETE luôn là “xóa thất bại”. Tùy contract, ứng dụng có thể xem “đã không tồn tại” là trạng thái mong muốn, nhưng phải quyết định tường minh. Không áp dụng quy tắc này cho mọi endpoint DELETE trong hệ thống.

## 10. Bảng tổng hợp năm HTTP method

| Method | Chuỗi fluent | Request body thường gặp | Response thường dùng | Điều cần chú ý |
| --- | --- | --- | --- | --- |
| **GET** | `.get()` | Thường không có | `.body(Dto.class)` / `.toEntity(...)` | Path/query encoding, cache, 404 |
| **POST** | `.post()` | DTO/JSON, form, file tùy contract | `.toEntity(Dto.class)` | 201/202, Location, idempotency |
| **PUT** | `.put()` | Representation đầy đủ | `.toBodilessEntity()` hoặc DTO | Idempotent, ETag, ghi đè field |
| **PATCH** | `.patch()` | Patch document đúng media type | `.toBodilessEntity()` hoặc DTO | Không mặc nhiên idempotent, factory hỗ trợ method |
| **DELETE** | `.delete()` | Thường không có | `.toBodilessEntity()` | Idempotent về hiệu ứng, 204/404 |

**Cùng một API fluent không có nghĩa năm method có cùng chính sách retry.** Semantics của request và khả năng phát lại body quyết định khi nào được thử lại.

## 11. Headers, authentication và body trong fluent API

### 11.1. Thêm header cho từng lời gọi

~~~java
String token = credentialProvider.getAccessToken();
String correlationId = "req-7f12";

OrderView order = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .headers(headers -> {
            headers.setBearerAuth(token);
            headers.set("X-Correlation-Id", correlationId);
        })
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);
~~~

`credentialProvider.getAccessToken()` trong ví dụ là **API giả định của ứng dụng**; cần thay bằng cơ chế credential thực. `setBearerAuth(token)` nhận **chuỗi token**, không phải toàn giá trị `"Bearer ..."`. Token cần đúng scope/audience và không được log.

Dùng `headers(headers -> ...)` khi cần đặt nhiều header và muốn `set(...)`/`setBearerAuth(...)` đúng semantics. Các lời gọi `header(name, values...)` có thể bổ sung header; đừng tạo nhiều `Authorization` khác nhau do mặc định và per-request cùng áp dụng. Tránh ghi đè `Host`, `Content-Length` và các header do transport quản lý.

### 11.2. Đừng nhầm Accept với Content-Type

~~~java
restClient.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .body(input)
        .retrieve()
        .toBodilessEntity();
~~~

- `Content-Type` mô tả **body request**: ở đây là JSON.
- `Accept` mô tả **representation của response** mà client mong nhận.
- `.body(input)` dùng converter tạo bytes. Nếu serializer không có hoặc content type sai, server có thể trả `415` hoặc client ném lỗi converter.
- Nếu gửi `text/plain`, chọn charset rõ ràng. Với file PDF, không biến bytes thành text rồi gửi để “cho tiện”.

### 11.3. Body streaming và multipart

Không phải mọi request đều chứa JSON nhỏ. Với multipart, cần một converter hỗ trợ `multipart/form-data` và để nó tạo boundary:

~~~java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Báo cáo tháng");
parts.add("file", new FileSystemResource(
        Path.of("reports", "monthly.pdf")));

ResponseEntity<Void> uploaded = restClient.post()
        .uri("/v1/reports")
        .contentType(MediaType.MULTIPART_FORM_DATA)
        .body(parts)
        .retrieve()
        .toBodilessEntity();
~~~

Đoạn này minh họa API fluent cho body multipart; phải kiểm tra size limit, media type mỗi part và tên field đúng hợp đồng. Khi upload lớn, chọn chiến lược streaming và transport phù hợp; không mặc định buffer toàn bộ dữ liệu vào RAM chỉ để retry.

## 12. Xử lý response: body, entity, bodiless và exchange

### 12.1. retrieve() cho ca thường gặp

`retrieve()` tạo `ResponseSpec` và cho phép các terminal methods:

~~~java
// Chỉ cần DTO:
OrderView a = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .body(OrderView.class);

// Cần status/headers và DTO:
ResponseEntity<OrderView> b = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .toEntity(OrderView.class);

// Chỉ cần status/headers, không parse body:
ResponseEntity<Void> c = restClient.delete()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .toBodilessEntity();
~~~

`ResponseEntity<T>` chứa status, headers và body. Không dùng `toBodilessEntity()` nếu cần đọc JSON nghiệp vụ của response. Ngược lại, không parse một `204 No Content` thành DTO bắt buộc.

`retrieve()` **mặc định** phát sinh exception cho status **4xx/5xx** (ví dụ các phân lớp `RestClientResponseException`), trừ khi có handler tùy chỉnh. Một response 404 không tự biến thành `null` chỉ vì method return type là DTO. **HTTP status và exception transport là hai thứ khác nhau.**

### 12.2. onStatus() tùy chỉnh phản hồi lỗi

~~~java
OrderView result = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new IllegalArgumentException(
                            "Order không tồn tại");
                })
        .body(OrderView.class);
~~~

`onStatus` giúp ánh xạ một status cụ thể sang exception phù hợp. Trong ứng dụng thật, nên có exception riêng (ví dụ `OrderNotFoundException`) và mã lỗi ổn định, thay vì ném `IllegalArgumentException` tùy tiện.

Handler còn có thể đọc body lỗi theo hợp đồng, nhưng **phải giới hạn kích thước và tôn trọng charset/media type**. Đừng log nguyên response body nếu có dữ liệu nhạy cảm. Nếu muốn tất cả các lỗi 4xx/5xx được xử lý theo một policy thống nhất, cân nhắc `defaultStatusHandler` khi cấu hình builder và bảo đảm không trùng lặp với handler tại lời gọi.

### 12.3. exchange() khi cần toàn quyền xử lý status

Khác với `retrieve()`, `exchange((request, response) -> ...)` đưa response thô cho callback. **Các status handlers gắn với retrieve không được áp dụng cho exchange**: bạn phải tự kiểm tra status và đọc body nếu cần.

~~~java
import java.util.Optional;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();

Optional<OrderView> maybeOrder = restClient.get()
        .uri("/v1/orders/{id}", "A-42")
        .exchange((request, response) -> {
            int code = response.getStatusCode().value();

            if (code == 404 || code == 204) {
                return Optional.empty();
            }
            if (code < 200 || code >= 300) {
                throw new IllegalStateException(
                        "Partner returned HTTP " + code);
            }

            // Đọc ngay khi callback còn sở hữu response.
            try (var inputStream = response.getBody()) {
                return Optional.of(
                        mapper.readValue(inputStream, OrderView.class));
            }
        });
~~~

Đoạn này giả định response 2xx khác 204 có JSON phù hợp. Ở code production cần xác minh `Content-Type`, response body tối đa và schema trước khi parse. `exchange` **không tự biến 404 thành error** như `retrieve()` mặc định; nhánh `404` trả `Optional.empty()` là **quyết định nghiệp vụ có chủ đích**.

Không trả raw `InputStream` ra khỏi `exchange` để đọc sau khi callback kết thúc: response sẽ được đóng theo vòng đời API. Nếu cần streaming file lớn, hãy xử lý dữ liệu bên trong phạm vi exchange/stream callback, đặt giới hạn bytes và quản lý tài nguyên thích hợp.

### 12.4. Bảng chọn terminal operation

| Nhu cầu | API | Trường hợp phù hợp |
| --- | --- | --- |
| Chỉ lấy body DTO | `retrieve().body(OrderView.class)` | GET trả JSON với status handling mặc định |
| Lấy body generic | `retrieve().body(new ParameterizedTypeReference<List<OrderView>>() {})` | Danh sách/generic result |
| Lấy cả headers/status | `retrieve().toEntity(OrderView.class)` | POST 201 có `Location`/ETag |
| Chỉ quan tâm status/headers | `retrieve().toBodilessEntity()` | PUT/PATCH/DELETE trả 204 |
| Xử lý 404 thành rỗng, đọc body chọn lọc | `exchange((req,res) -> ...)` | Contract đòi kiểm soát status đặc biệt |
| Ánh xạ lỗi riêng | `retrieve().onStatus(...)` | Dịch status thành exception nghiệp vụ |

## 13. DTO và lớp client nghiệp vụ: ví dụ thống nhất

Hãy đặt một lớp riêng che giấu chi tiết HTTP khỏi tầng nghiệp vụ. Dưới đây là ví dụ tự chứa cho **năm method**, dùng Spring RestClient, Java records và JSON converters có sẵn trong ứng dụng:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

record OrderView(
        String id, String sku, int quantity, String status) {}

record CreateOrderRequest(
        String sku, int quantity, String note) {}

record ReplaceOrderRequest(
        String sku, int quantity, String note) {}

public final class PartnerOrdersClient {
    private final RestClient client;

    public PartnerOrdersClient(RestClient client) {
        this.client = Objects.requireNonNull(client);
    }

    public OrderView get(String id) {
        validateId(id);
        OrderView result = client.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderView.class);
        return Objects.requireNonNull(
                result, "API GET trả body rỗng");
    }

    public List<OrderView> list(int page, int size) {
        if (page < 1 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Sai phân trang");
        }

        List<OrderView> result = client.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("page", page)
                        .queryParam("size", size)
                        .build())
                .retrieve()
                .body(
                        new ParameterizedTypeReference<
                                List<OrderView>>() {});
        return Objects.requireNonNull(
                result, "API danh sách trả body rỗng");
    }

    public ResponseEntity<OrderView> create(
            CreateOrderRequest input, String idempotencyKey) {
        Objects.requireNonNull(input);
        if (input.sku() == null || input.sku().isBlank()
                || input.quantity() <= 0) {
            throw new IllegalArgumentException("Đơn hàng sai dữ liệu");
        }
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("Thiếu idempotency key");
        }

        return client.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(input)
                .retrieve()
                .toEntity(OrderView.class);
    }

    public ResponseEntity<Void> replace(
            String id, ReplaceOrderRequest replacement) {
        validateId(id);
        Objects.requireNonNull(replacement);
        return client.put()
                .uri("/v1/orders/{id}", id)
                .contentType(MediaType.APPLICATION_JSON)
                .body(replacement)
                .retrieve()
                .toBodilessEntity();
    }

    public ResponseEntity<Void> updateStatus(
            String id, String status) {
        validateId(id);
        if (status == null
                || !List.of("NEW", "PAID", "CANCELLED")
                        .contains(status)) {
            throw new IllegalArgumentException("Status không hợp lệ");
        }
        return client.patch()
                .uri("/v1/orders/{id}", id)
                .contentType(
                        MediaType.parseMediaType(
                                "application/merge-patch+json"))
                .body(Map.of("status", status))
                .retrieve()
                .toBodilessEntity();
    }

    public ResponseEntity<Void> delete(String id) {
        validateId(id);
        return client.delete()
                .uri("/v1/orders/{id}", id)
                .retrieve()
                .toBodilessEntity();
    }

    private static void validateId(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
    }
}
~~~

**Giới hạn có chủ đích của ví dụ:** DTO và validation chỉ là minh họa hợp đồng đơn hàng đơn giản; chưa có bearer-token provider, circuit breaker, mapping lỗi nghiệp vụ có cấu trúc, quota và deadline tổng. Khi áp dụng thật, cần thêm các chính sách này ở ranh giới phù hợp.

Tuy lớp này che giấu chi tiết HTTP, nó vẫn không đảm bảo caller có quyền truy cập `id`: server phải xác thực và phân quyền độc lập. ID regex chỉ chống dữ liệu sai hình dạng, không cấp quyền.

## 14. Cấu hình lỗi mạng và timeout đúng tầng

`RestClient` giúp diễn đạt HTTP request; nó **không tự cung cấp một chính sách retry nghiệp vụ hoàn chỉnh**. Timeout và retry có nhiều tầng:

| Tình huống | Điều cần phân biệt | Hướng xử lý |
| --- | --- | --- |
| DNS/connect/TLS lỗi | Chưa có response HTTP hợp lệ | Phân loại lỗi transport và backend đang dùng |
| Connect timeout | Thời gian kết nối mới | Cấu hình ở transport/connection manager |
| Pool acquire timeout | Chờ lấy connection từ pool | Phân biệt với TCP connect timeout |
| Read/response timeout | Chờ phản hồi/bytes từ downstream | Có thể xảy ra sau khi server đã xử lý body |
| `400`/`415` | Server nhận request nhưng dữ liệu/media type sai | Sửa request; thường không retry |
| `401`/`403` | Vấn đề xác thực/quyền | Xác minh credential/scope; tránh log token |
| `404` | Resource không tồn tại | Có thể map sang Optional rỗng theo contract |
| `429`/`503` | Upstream giới hạn/không sẵn sàng | Backoff, `Retry-After`, retry budget và idempotency |
| `301/302/303/307/308` | Redirect tới URI khác | Kiểm tra method/body, origin, credential và policy |
| Network reset sau POST | Không biết server đã thực thi hay chưa | Không retry mù; idempotency/kiểm tra trạng thái |

### 14.1. Bắt HTTP error riêng với transport error

~~~java
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    OrderView result = restClient.get()
            .uri("/v1/orders/{id}", "A-42")
            .retrieve()
            .body(OrderView.class);
} catch (RestClientResponseException ex) {
    // Server có status HTTP (4xx hoặc 5xx với default handling).
    int code = ex.getStatusCode().value();
    System.err.println("HTTP status=" + code);
} catch (ResourceAccessException ex) {
    // Lỗi I/O (ví dụ kết nối/timeout), không mặc nhiên có HTTP status.
    System.err.println("Transport failure="
            + ex.getClass().getSimpleName());
}
~~~

Ví dụ chỉ để phân loại; ứng dụng thật không nên dùng `System.err` làm hệ thống observability. Nên dùng logger có cấu trúc, che thông tin nhạy cảm, ghi route template, correlation ID và error class. Không biến mọi lỗi thành HTTP 500 trong lớp client vì làm mất khác biệt giữa upstream status và lỗi kết nối.

### 14.2. Retry phải xét cả ngữ nghĩa lẫn khả năng phát lại body

Với GET idempotent, có thể retry **một số lỗi tạm thời** trong giới hạn. Với POST tạo đơn, ngay cả khi JSON serializer có thể tạo lại bytes, server có thể đã tạo đơn rồi response thất lạc. Idempotency key phải được server hỗ trợ và sử dụng nhất quán. PUT idempotent theo HTTP nhưng vẫn có thể gây xung đột concurrency; PATCH không mặc nhiên idempotent.

Nếu cả Apache HttpClient bên dưới và Resilience4j/ứng dụng phía trên cùng retry, tổng HTTP attempts có thể **nhân lên** ngoài dự kiến. Đặt giới hạn nỗ lực, backoff/jitter và deadline chung; đo số request thực thay vì chỉ đếm số lần gọi fluent API.

## 15. URI, redirect và bí mật: ranh giới tin cậy

`RestClient.baseUrl` lấy từ cấu hình tin cậy. Không nhận **full URL** tùy ý từ caller rồi truyền vào `uri(URI)` hoặc dùng URI builder mà không kiểm tra, vì có nguy cơ **SSRF** và gửi Authorization đến đích không đáng tin.

Các chính sách tối thiểu:

- Xác nhận scheme, hostname, port được phép; trong tích hợp cố định nên dùng allowlist upstream rõ ràng.
- Hạn chế redirect cross-origin và **HTTPS → HTTP downgrade**; xử lý lại credential/scope khi đích đổi.
- Không lưu token vào query; ưu tiên `Authorization` hoặc cơ chế xác thực đúng contract.
- Không log raw URI chứa email, token hoặc body cá nhân; dùng **URI template** và correlation ID.
- Kiểm tra timeout và số hop redirect; redirect có thể tạo **nhiều request vật lý** cho một lời gọi nghiệp vụ.
- Phân biệt `201 Created + Location` với `3xx + Location`: chỉ trường hợp thứ hai mới yêu cầu xử lý chuyển hướng.

Spring fluent API không tự đảm bảo mọi điểm này; chúng phụ thuộc factory, credential management và policy ứng dụng.

## 16. Kiểm thử fluent request với MockRestServiceServer

**Spring Test** cung cấp `MockRestServiceServer` để kiểm tra request do `RestClient` tạo ra mà không cần server mạng thật. Đây là test của **request specification và message conversion** ở tầng Spring, khác với test raw sockets, DNS/TLS hoặc connection pool.

Ví dụ dùng JUnit 5, Spring Test và JSON converter (thường có sẵn trong Spring Boot Web/Jackson setup):

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class PartnerOrdersClientTest {

    @Test
    void postSendsJsonAndReadsCreatedOrder() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient restClient = builder.build();

        server.expect(
                    requestTo("https://api.partner.example/v1/orders"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(content().json(
                        "{\"sku\":\"CA-PHE\","
                                + "\"quantity\":2,"
                                + "\"note\":\"Cà phê sữa\"}"))
                .andRespond(withStatus(HttpStatus.CREATED)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"id\":\"A-42\","
                                + "\"sku\":\"CA-PHE\","
                                + "\"quantity\":2,"
                                + "\"status\":\"NEW\"}"));

        PartnerOrdersClient client =
                new PartnerOrdersClient(restClient);

        var created = client.create(
                new CreateOrderRequest(
                        "CA-PHE", 2, "Cà phê sữa"),
                "create-order-A42");

        assertEquals(HttpStatus.CREATED, created.getStatusCode());
        assertNotNull(created.getBody());
        assertEquals("A-42", created.getBody().id());
        server.verify();
    }
}
~~~

Các điểm được kiểm tra:

1. `POST` thực sự được tạo trong layer Spring.
2. `Content-Type` tương thích `application/json`; body được serialize đúng JSON và UTF-8 tiếng Việt.
3. Ứng dụng đọc response `201` thành `OrderView` qua converter.
4. `server.verify()` xác nhận các kỳ vọng đã được đáp ứng.

Bài test này không mở kết nối mạng thật. Nó **không kiểm chứng** pool, TLS, HTTP/2, redirect, network timeout, các header do transport thêm hay request body ở cấp socket. Muốn kiểm tra các tầng đó, cần integration test với **HTTP test server thật** như WireMock, MockWebServer hoặc server loopback.

### 16.1. Test GET path variable và query

~~~java
server.expect(requestTo(
            "https://api.partner.example/v1/orders/A-42"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
                "{\"id\":\"A-42\","
                        + "\"sku\":\"CA-PHE\","
                        + "\"quantity\":2,"
                        + "\"status\":\"NEW\"}",
                MediaType.APPLICATION_JSON));

OrderView order = client.get("A-42");
assertEquals("A-42", order.id());
server.verify();
~~~

Đây là đoạn **mở rộng trong một test** có `server`/`client` đã khởi tạo (sử dụng một server riêng hoặc reset kỳ vọng để không lẫn với bài test POST). Khi test query phức tạp, kiểm tra URI sau encoding và đặc biệt **giá trị đã decode** ở server, thay vì chỉ so sánh một chuỗi query có thứ tự cố định nếu contract không yêu cầu thứ tự.

### 16.2. Kiểm tra mặc định ánh xạ 404 thành exception

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

server.expect(requestTo(
            "https://api.partner.example/v1/orders/missing"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_JSON)
                .body("{\"code\":\"ORDER_NOT_FOUND\"}"));

assertThrows(
        org.springframework.web.client.HttpClientErrorException.NotFound.class,
        () -> restClient.get()
                .uri("/v1/orders/{id}", "missing")
                .retrieve()
                .body(OrderView.class));
server.verify();
~~~

Khi dùng `retrieve()` theo default, 404 tạo exception; nếu muốn `Optional.empty()`, hãy map có chủ đích bằng `exchange()`/handler phù hợp. Đừng dùng `null` do parser cho body vắng mặt để đại diện 404 một cách ngầm định.

## 17. Kiểm thử network thật và tình huống bất thường

Dùng HTTP server loopback/proxy để test những điều `MockRestServiceServer` không thể xác minh. Một ma trận thực tế:

| Tình huống | Kiểm tra | Điều cần khẳng định |
| --- | --- | --- |
| GET 200 JSON | URI/path/headers trên server | Nhận DTO đúng schema |
| GET có query Unicode | Từ khóa `"cà phê & bánh"` | Server nhận đúng một giá trị keyword |
| POST 201 | Raw JSON request bytes, `Location` | Đúng method/body, đọc response entity |
| PUT 204 | Body và status | Không cố parse body khi trống |
| PATCH merge-patch | Method và `Content-Type` | Payload là patch document, không phải PUT trá hình |
| DELETE 204/404 | Số lần gửi và policy | Đúng ngữ nghĩa xóa, xử lý 404 theo contract |
| 400/415 | Response lỗi | `retrieve()` tạo lỗi status; không retry dữ liệu sai |
| 429/503 | `Retry-After` | Retry có budget/backoff, không tạo bão request |
| Connection reset | Server đóng socket giữa body/response | Lỗi transport, không giả định POST chưa thực thi |
| Slow response | Delay headers/body | Timeout đúng pha và deadline tổng |
| Redirect 302/307/308 | Server điều hướng sang URI mới | Method/body/headers tại đích đúng policy |
| TLS failure | Chứng chỉ test không tin cậy | Không vô hiệu hóa TLS verification để “qua test” |
| Body nhị phân/multipart | Hash/part metadata | Raw bytes và boundary không bị sai |
| Nhiều request đồng thời | Pool nhỏ và downstream chậm | Phân biệt queue/pool wait với response delay |

### 17.1. Lỗi dễ xảy ra khi kiểm thử

- **Chỉ assert response 200:** chưa xác minh method, query, Content-Type hoặc body thực tế.
- **Mock RestClient trực tiếp:** kiểm tra mapping logic nhưng bỏ qua serializer/URI template và status handling.
- **Bật auto redirect ở transport mà test không ghi request đích:** có thể bỏ sót POST→GET hoặc lộ credential.
- **Test timeout bằng sleep ngẫu nhiên:** dễ flaky; cần server kiểm soát delay, timeout hợp lý và bound thời gian.
- **Không tiêu thụ/đóng body stream khi dùng exchange:** có thể làm cạn pool.
- **Retry 503 không giới hạn:** kết quả test có thể thành công nhưng production gây quá tải.
- **Dùng một builder/client cho hai tenant rồi đặt bearer token mặc định:** có nguy cơ rò quyền giữa các lời gọi.

## 18. Sai lầm thường gặp khi sử dụng fluent API

**“RestClient là reactive vì có chain fluent.”** Không. Đây là HTTP client **đồng bộ**; `WebClient` mới có mô hình reactive.

**“`.body(dto)` chắc chắn tạo JSON.”** Không. Phụ thuộc converter có sẵn và `Content-Type`; phải có Jackson hoặc converter phù hợp, và DTO tuân thủ schema.

**“GET có body là bình thường vì builder hỗ trợ.”** GET thường không có body được định nghĩa chung; nhiều trung gian không hỗ trợ. Chỉ sử dụng nếu API quy định rõ.

**“PUT và PATCH như nhau nếu body chỉ có field status.”** Không. PUT thường biểu diễn thay thế trạng thái tài nguyên, còn PATCH là patch document với media type/semantics riêng.

**“DELETE gọi lần hai trả 404 tức không idempotent.”** Không. Idempotency liên quan hiệu ứng mong muốn, không bắt buộc response status giống nhau.

**“`retrieve()` sẽ trả DTO rỗng khi server báo 404.”** Không. Mặc định 4xx/5xx được ánh xạ thành exception.

**“`exchange()` cũng tự chạy onStatus của retrieve.”** Không. Khi dùng exchange phải tự kiểm soát status và cách đọc body.

**“Tạo RestClient mới mỗi lần gọi giúp tách request.”** Request spec là riêng cho mỗi lời gọi; client nên được chia sẻ ở phạm vi phù hợp và transport được quản lý lifecycle.

**“Chỉ cần cấu hình connectTimeout là đủ.”** Không. Cần response/read timeout, pool wait nếu có, deadline tổng và budget retry.

**“HTTP 503 là IOException.”** Không. Đây là response status; các lỗi mạng mới là lỗi transport (hoặc exception đã được application ánh xạ).

**“201 + Location là redirect.”** Không. 201 chỉ ra tài nguyên được tạo; các status 3xx mới là chuyển hướng.

## 19. Bài thực hành tổng hợp

Giả sử cần triển khai client đơn hàng cho đối tác. Hãy:

1. Tạo `RestClient` dùng chung với base URL cấu hình và request factory tường minh; thiết lập timeout và chính sách redirect phù hợp.
2. Viết `GET /orders/{id}` trả `OrderView`, `GET /orders?page=&size=` trả `List<OrderView>` và kiểm tra tham số trước I/O.
3. Viết `POST /orders` nhận DTO, truyền `Idempotency-Key` theo contract, dùng `toEntity(OrderView.class)` để lấy status và `Location`.
4. Viết `PUT /orders/{id}` thay toàn bộ representation có `If-Match` nhằm tránh cập nhật đè.
5. Viết `PATCH /orders/{id}` sử dụng đúng `application/merge-patch+json` hoặc `application/json-patch+json` và kiểm tra transport hỗ trợ PATCH.
6. Viết `DELETE /orders/{id}` với `toBodilessEntity()`, quyết định xử lý 404 rõ ràng.
7. Viết `MockRestServiceServer` tests cho cả năm method, JSON body, headers và status 404/415.
8. Viết thêm network test với test server/proxy để mô phỏng timeout sau POST, redirect 307, read timeout, connection reset và khẳng định số HTTP requests thật.
9. Ghi metric theo method, URI template, status, dependency và thời gian; che Authorization, token và nội dung cá nhân.
10. Xác định tầng sở hữu retry, số attempt tối đa, backoff/jitter và **deadline tổng**, đặc biệt với POST/PATCH.

**Câu hỏi tự kiểm tra**

**1.** Chuỗi fluent cho GET trả DTO thường kết thúc bằng gì?  
**Đáp án:** `restClient.get().uri(...).retrieve().body(Dto.class)`.

**2.** Khi nào nên dùng `toEntity(Dto.class)`?  
**Đáp án:** Khi ngoài body còn cần status/headers như `201 Created` và `Location`.

**3.** Vì sao `toBodilessEntity()` phù hợp cho PUT/DELETE trả 204?  
**Đáp án:** 204 không có response body; vẫn lấy được status/headers mà không ép parse JSON.

**4.** `PATCH` có mặc nhiên idempotent như `PUT` không?  
**Đáp án:** Không. Phụ thuộc patch operations, điều kiện concurrency và hợp đồng server.

**5.** Nếu muốn coi GET 404 là `Optional.empty()`, nên làm gì?  
**Đáp án:** Xử lý tường minh bằng `exchange()` hoặc status handler phù hợp; `retrieve()` mặc định ném exception cho 404.

**6.** Vì sao `RestClient.patch()` có thể thất bại dù API fluent hợp lệ?  
**Đáp án:** Request factory/transport bên dưới có thể không hỗ trợ method PATCH; cần chọn backend thích hợp.

**7.** Tại sao không tự retry POST khi client gặp timeout?  
**Đáp án:** Server có thể đã thực thi POST trước khi response thất lạc; cần idempotency key/tra cứu trạng thái và giới hạn retry.

> **Ghi nhớ:** Spring RestClient cung cấp một **API fluent đồng bộ** để diễn đạt rõ **GET, POST, PUT, PATCH và DELETE**. Hãy chọn đúng URI, body và HTTP semantics; dùng `retrieve()` cho xử lý chuẩn, `exchange()` khi cần điều khiển status; và kiểm thử cả converter lẫn transport để bảo đảm client hoạt động tin cậy trong mạng thực.
