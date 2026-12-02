# Phân biệt máy chủ HTTP với mã nghiệp vụ phía sau

Khi client gửi `GET /v1/products/42`, thường ta nghe câu “server đọc sản phẩm và trả JSON”. Cách nói này tiện lợi, nhưng dễ làm lẫn hai phần khác nhau:

- **Máy chủ HTTP (HTTP server)** chịu trách nhiệm tiếp nhận giao tiếp HTTP, hiểu request, chuyển request đến thành phần xử lý thích hợp và tạo/gửi response hợp lệ.
- **Mã nghiệp vụ (business logic)** quyết định một thao tác có được thực hiện hay không, dữ liệu nào là đúng, tài nguyên có tồn tại không, trạng thái có thể chuyển đổi thế nào và cần gọi các hệ thống phụ thuộc nào.

Hai phần phối hợp trong cùng một lượt request–response, đôi khi cùng một tiến trình, nhưng **không có cùng trách nhiệm**. Nếu biết tách chúng khi đọc log, thiết kế API và chẩn đoán sự cố, ta sẽ phân biệt được lỗi URL/method/header/body với lỗi quy tắc nghiệp vụ, hiểu đúng ý nghĩa status code và biết đâu là tầng kiểm soát cache, redirect, content negotiation hay kết nối.

## 1. “HTTP server” có thể chỉ nhiều cấp thành phần

Trước hết cần làm rõ cách dùng từ **server** trong thực tế.

| Cách gọi | Nghĩa chính | Ví dụ |
| --- | --- | --- |
| **Máy vật lý/máy ảo** | Nơi tiến trình chạy; một máy có thể chạy nhiều tiến trình | VM, máy trong datacenter |
| **HTTP server software/runtime** | Phần mềm nhận kết nối, phân tích HTTP và gửi response | Nginx, Apache HTTP Server, Tomcat, Jetty, Undertow, Netty khi được cấu hình phục vụ HTTP |
| **Ứng dụng web/API** | Phần mềm thực hiện các endpoint và nghiệp vụ, thường chạy trong/qua HTTP runtime | Spring Boot application |
| **Origin server** | Vai trò có thẩm quyền tạo response cho tài nguyên đích | Product API chịu trách nhiệm `/v1/products/**` |
| **Reverse proxy/API gateway** | Thành phần đứng trước origin, chuyển tiếp hoặc tự xử lý request theo chính sách | CDN edge, gateway, proxy L7 |

Trong một Spring Boot API dùng Spring MVC, HTTP server có thể là **Tomcat được nhúng vào ứng dụng**. Tomcat nhận và xử lý giao thức/kết nối, sau đó giao request cho chuỗi Servlet/filter và `DispatcherServlet` của Spring MVC. Controller và các service của lập trình viên quyết định dữ liệu, quy tắc và phần lớn nội dung response.

Nếu ứng dụng dùng Spring WebFlux với Netty, chi tiết runtime và mô hình đồng thời sẽ khác, nhưng ranh giới ý nghĩa vẫn tồn tại: **tầng HTTP vận hành giao tiếp; tầng nghiệp vụ quyết định kết quả nghiệp vụ**.

> **Không đồng nhất:** một tiến trình có thể chứa cả HTTP server và business code. “Có hai vai trò” không có nghĩa phải triển khai thành hai microservice, hai máy hoặc hai tiến trình.

## 2. Từ client đến nghiệp vụ: một request đi qua những tầng nào?

Giả sử client yêu cầu thông tin sản phẩm:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-42

```

Một hành trình có thể như sau:

```mermaid
flowchart TD
    C["Client\nHTTP request"] --> E["Reverse proxy / Gateway\n(có thể có hoặc không)"]
    E --> H["HTTP server runtime\nTLS nếu terminate ở đây;\nHTTP parser, connection, I/O"]
    H --> F["Framework pipeline\nfilters / interceptors / router"]
    F --> A["Controller / HTTP adapter\nđọc path/query/body, tạo response"]
    A --> S["Application / Domain service\nquy tắc nghiệp vụ"]
    S --> R["Repository / integration clients"]
    R --> D[("Database / dịch vụ khác")]
    D --> R
    R --> S
    S --> A
    A --> F
    F --> H
    H --> E
    E --> C
```

Sơ đồ là **một khả năng triển khai**, không phải đường đi cố định của mọi framework. Tầng proxy có thể trả response sớm, tầng filter có thể chặn request trước controller, service có thể trả dữ liệu từ cache và một endpoint đơn giản có thể không gọi database.

Ta có thể đọc theo bốn câu hỏi:

1. **Request đã tới HTTP runtime chưa?** Nếu DNS/TCP/TLS thất bại ở client, chưa chắc có HTTP request nào tới ứng dụng.
2. **Runtime/framework đã định tuyến tới handler nào?** Nếu không có route hoặc method sai, có thể trả lỗi trước khi chạy nghiệp vụ.
3. **Nghiệp vụ đã thực hiện đến đâu?** Service có thể thành công, từ chối theo quy tắc, chờ database hoặc gọi dịch vụ khác.
4. **Response đã được gửi đầy đủ về client chưa?** Server đã tạo dữ liệu không đồng nghĩa client đã nhận đủ status/header/body.

## 3. Trách nhiệm của HTTP runtime so với nghiệp vụ

### 3.1. Máy chủ HTTP và framework HTTP làm gì?

Một HTTP runtime thường phối hợp với framework để:

- **Nhận kết nối:** lắng nghe port, quản lý socket, TLS khi kết thúc HTTPS tại đây, timeout, giới hạn và tái sử dụng kết nối.
- **Hiểu framing/giao thức:** phân tích HTTP/1.1 start line, field headers và body framing; hoặc xử lý frame/stream HTTP/2, HTTP/3 nếu runtime/chặng hỗ trợ.
- **Kiểm tra thông điệp:** phát hiện cú pháp HTTP không hợp lệ, header vượt giới hạn, body truyền không đúng framing hoặc các tình huống không hỗ trợ.
- **Điều phối request:** đưa yêu cầu tới router, filter, middleware, servlet/controller/handler được cấu hình.
- **Hỗ trợ đọc/ghi body:** nhận body streaming hoặc buffered; cung cấp API cho ứng dụng parse JSON/XML/form; mã hóa response theo giao thức chặng hiện tại.
- **Gửi response:** phát status code, header và body với các quy tắc về loại response, body length, connection và HTTP version.
- **Vận hành đồng thời:** quản lý thread/event loop, queue, backpressure hoặc cơ chế I/O phù hợp; xử lý client disconnect ở mức giao thức.

Những khả năng này phụ thuộc sản phẩm và các middleware được lắp vào. Chẳng hạn, **Tomcat** không tự biết “đơn hàng đủ tồn kho hay chưa”; **Spring MVC** không tự biết “người dùng được sửa đơn này hay không” nếu ứng dụng chưa viết hoặc cấu hình quy tắc tương ứng.

### 3.2. Mã nghiệp vụ làm gì?

Mã nghiệp vụ thường chịu trách nhiệm:

- **Quy tắc dữ liệu:** sản phẩm có tồn tại không, đơn hàng được tạo ở trạng thái nào, số lượng có hợp lệ không.
- **Ràng buộc nghiệp vụ:** không bán quá tồn kho; thanh toán đã hoàn tất không được thanh toán lại.
- **Quyền đối với tài nguyên:** user/tenant nào được xem, sửa hoặc xóa bản ghi.
- **Giao dịch và tính nhất quán:** cập nhật dữ liệu đúng điều kiện, quản lý transaction, concurrency và idempotency theo nghiệp vụ.
- **Phối hợp phụ thuộc:** truy vấn repository, gửi request tới service khác, phát sự kiện hoặc đồng bộ cache.
- **Kết quả nghiệp vụ:** trả một giá trị thành công hoặc báo lỗi nghiệp vụ có ý nghĩa, chẳng hạn `ProductNotFound` hoặc `InsufficientStock`.

Phần **chuyển đổi** giữa lỗi nghiệp vụ và HTTP status/header/body thường nằm ở **controller, exception handler hoặc HTTP adapter**, chứ không cần cài trực tiếp mã status HTTP vào lõi domain.

### 3.3. Bảng phân công theo một API đọc đơn hàng

| Tình huống | Thành phần thường xử lý | Lý do |
| --- | --- | --- |
| Không thiết lập được TCP/TLS | Client, mạng, proxy hoặc HTTP server endpoint | Chưa tới xử lý nghiệp vụ |
| HTTP header sai cú pháp | HTTP parser/runtime | Thông điệp không hợp lệ ở tầng giao thức |
| `GET /v1/orders/123` chọn route | Router/framework | Liên hệ URL/method với handler |
| Bearer token thiếu/không hợp lệ | Security middleware/gateway theo cấu hình | Xác thực ở điểm được giao trách nhiệm |
| User A không được đọc đơn của user B | Logic phân quyền ở domain/application hoặc chính sách tương đương | Quyền theo tài nguyên cụ thể |
| Đơn `123` không tồn tại | Service/repository xác định; HTTP adapter ánh xạ `404` | Nghiệp vụ biết dữ liệu |
| Database chậm | Repository/downstream; controller/runtime quản lý timeout | Phụ thuộc nghiệp vụ ảnh hưởng thời gian HTTP |
| Trả `200` + JSON | Handler/framework tạo HTTP representation và runtime gửi đi | Kết hợp kết quả nghiệp vụ với giao thức |
| Client ngắt kết nối khi server đang ghi response | HTTP runtime/transport, có thể lan tín hiệu hủy về ứng dụng | Lỗi truyền tải sau hoặc trong xử lý |

Không có quy tắc “mọi việc trước controller đều do máy chủ HTTP thuần xử lý”. Security filter, CORS, routing và serialization là **khả năng do framework/middleware/ứng dụng cấu hình** chạy trên HTTP runtime, không nhất thiết là tính năng cốt lõi của TCP/HTTP parser.

## 4. Một máy chủ có thể trả HTTP response mà không chạy nghiệp vụ

Có ít nhất ba tình huống phổ biến:

### 4.1. Message không hợp lệ

Ví dụ client gửi request HTTP/1.1 thiếu thông tin bắt buộc, header vượt giới hạn hoặc framing không thể phân tích. HTTP runtime có thể chặn yêu cầu và trả `400 Bad Request`, `431 Request Header Fields Too Large` hoặc một lỗi phù hợp **trước khi controller được gọi**. Với request không thể phân tích hoặc kết nối đã hỏng nghiêm trọng, runtime cũng có thể đóng kết nối mà không gửi được response hoàn chỉnh.

### 4.2. Không có route hoặc method không được hỗ trợ

Giả sử ứng dụng đăng ký `GET /v1/products/{id}` nhưng không đăng ký `DELETE` tương ứng. Framework/router có thể trả `404 Not Found` hoặc `405 Method Not Allowed` tùy trạng thái match route; `405` phải kèm header `Allow` thể hiện những method được hỗ trợ cho tài nguyên đích theo quy tắc HTTP.

Kết quả này có thể phát sinh ở **API gateway, router hoặc application framework**, không nhất thiết tại service đọc database.

### 4.3. Middleware trả trước

Security middleware có thể trả `401 Unauthorized` hoặc `403 Forbidden`; rate limiter có thể trả `429 Too Many Requests`; CORS preflight `OPTIONS` có thể được xử lý tại gateway hoặc middleware. Các trường hợp này **không tự động gọi mã nghiệp vụ**.

```mermaid
sequenceDiagram
    participant C as Client
    participant H as HTTP runtime / Framework
    participant M as Middleware
    participant S as Business service

    C->>H: GET /v1/orders/123
    H->>M: Chạy kiểm tra policy
    alt Thiếu credential hợp lệ
        M-->>H: 401 + WWW-Authenticate
        H-->>C: HTTP 401
        Note over S: Không được gọi
    else Cho phép tiếp tục
        M->>S: Đọc đơn hàng với identity đã kiểm tra
        S-->>M: Order object
        M-->>H: 200 + JSON
        H-->>C: HTTP 200
    end
```

Hình trên đơn giản hóa bước controller/adapter để tập trung vào việc middleware có thể dừng request sớm.

## 5. Một service có thể thực thi nghiệp vụ mà không biết HTTP

Một nguyên tắc thiết kế hữu ích là **lõi nghiệp vụ không phụ thuộc vào cách yêu cầu đến từ HTTP, CLI, message consumer hay job định kỳ**.

Ví dụ, cùng thao tác “kiểm tra tồn kho” có thể được kích hoạt bởi:

- Endpoint `GET /v1/stock/42`.
- Một sự kiện `OrderRequested` từ message broker.
- Một batch job báo cáo tồn kho.
- Một lệnh CLI phục vụ vận hành.

Nếu mã nghiệp vụ chỉ nhận input nghiệp vụ và trả output/lỗi có nghĩa, các adapter khác nhau có thể sử dụng lại.

```mermaid
flowchart LR
    HTTP["HTTP controller"] --> S["InventoryService\nbusiness rules"]
    MSG["Message consumer"] --> S
    JOB["Scheduled job"] --> S
    S --> DB[("Inventory repository")]
```

Ngược lại, nếu service nhận trực tiếp `HttpServletRequest` và gọi `response.sendError(404)` ở mọi nhánh, nó bị gắn chặt vào HTTP; viết unit test, chạy batch hoặc tiêu thụ message thường phức tạp hơn. Có trường hợp xử lý ở controller vẫn đủ đơn giản, nhưng **khi nghiệp vụ lớn lên**, tách HTTP adapter khỏi nghiệp vụ giúp tái sử dụng và kiểm thử rõ ràng.

## 6. Ví dụ Java Spring Boot: HTTP adapter và business service

Giả sử ứng dụng Spring Boot 3 dùng Java 17 trở lên và đã có **Spring Web** cùng JSON message converter (thông thường được cung cấp qua Spring Boot web starter). Ta tạo API lấy sản phẩm theo ID.

### 6.1. Lõi nghiệp vụ: ProductService.java

```java
package example.products;

import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Service;

@Service
public class ProductService {
    // Dữ liệu giả để minh họa; ứng dụng thật dùng repository/database.
    private final Map<Long, Product> products =
        new ConcurrentHashMap<>(Map.of(
            42L, new Product(42L, "Bình giữ nhiệt", 250_000L)
        ));

    public Optional<Product> findById(long id) {
        return Optional.ofNullable(products.get(id));
    }
}

record Product(long id, String name, long priceVnd) {}
```

Ở đây `findById` **không biết** request dùng `GET` hay `POST`, không tạo status code và không phát HTTP header. Nó diễn đạt thao tác *tìm sản phẩm theo ID* và trả một giá trị nghiệp vụ (`Optional<Product>`). Để minh họa rõ tầng, dữ liệu được giữ trong `Map`; cache/database thật đòi chiến lược giao dịch, thay đổi dữ liệu và đồng bộ phù hợp.

### 6.2. HTTP adapter: ProductController.java

```java
package example.products;

import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/products")
public class ProductController {
    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Product> getById(@PathVariable long id) {
        return products.findById(id)
            .map(product -> ResponseEntity.ok()
                .cacheControl(CacheControl
                    .maxAge(60, TimeUnit.SECONDS)
                    .cachePublic())
                .body(product))
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Đọc theo trách nhiệm:

| Dòng/chức năng | Thuộc tầng nào? |
| --- | --- |
| `@GetMapping("/{id}")` | Framework ánh xạ HTTP method/path vào controller |
| `@PathVariable long id` | HTTP adapter nhận/thích nghi tham số URI thành kiểu Java |
| `products.findById(id)` | Gọi mã nghiệp vụ |
| `Optional.empty()` | Thông tin nghiệp vụ: không tìm thấy sản phẩm |
| `ResponseEntity.notFound()` | Adapter ánh xạ việc thiếu tài nguyên thành HTTP `404` |
| `ResponseEntity.ok().body(product)` | Adapter tạo HTTP `200` và biểu diễn JSON thông qua serializer |
| `Cache-Control` | HTTP metadata điều khiển caching response, phù hợp vì dữ liệu ví dụ là công khai |
| Tạo socket, gửi frame/body | HTTP runtime/web server và framework serialization |

Trong ứng dụng thực tế, chỉ thêm `cachePublic()` khi representation **thực sự công khai và không phụ thuộc người dùng**. `Product` ở ví dụ không chứa dữ liệu riêng; API thực tế có thể cần `private` hoặc `no-store`.

### 6.3. Ai thực sự lắng nghe port?

`ProductController` không tự gọi `ServerSocket.bind(...)` hay giải mã TLS. Khi ứng dụng Spring Boot chạy với web server phù hợp, runtime có thể mở port `8080` (giá trị mặc định thường gặp, có thể cấu hình). Framework phát hiện controller, đăng ký handler mapping và gọi nó khi request hợp lệ tới.

```text
Client
  -> TCP/TLS endpoint của HTTP server (Tomcat/Jetty/Netty...)
  -> HTTP parser + framework dispatcher
  -> ProductController.getById(id)
  -> ProductService.findById(id)
  -> ProductController tạo ResponseEntity
  -> JSON converter + HTTP runtime ghi response
  -> Client
```

**Chú ý:** trong mô hình có reverse proxy, HTTPS có thể terminate tại Nginx/API gateway rồi proxy dùng HTTP/1.1 nội bộ tới Spring Boot. Khi đó process Spring Boot **không nhất thiết nhận trực tiếp kết nối TLS từ browser**, nhưng vẫn xử lý HTTP request tại chặng gateway → origin.

### 6.4. Quan sát bằng curl

Giả sử đã khởi chạy ứng dụng này trên `localhost:8080`:

```bash
# Sản phẩm có tồn tại: handler trả kết quả, framework serialize JSON
curl --include \
  -H 'Accept: application/json' \
  http://localhost:8080/v1/products/42

# Sản phẩm không tồn tại: adapter ánh xạ thành HTTP 404
curl --include \
  http://localhost:8080/v1/products/999

# Method không có mapping: thông thường framework xử lý 405
curl --include \
  -X DELETE http://localhost:8080/v1/products/42
```

Quan sát dự kiến trong điều kiện cấu hình như ví dụ:

- `GET /v1/products/42` → `200 OK`, `Content-Type: application/json`, `Cache-Control` và body chứa `id`, `name`, `priceVnd`.
- `GET /v1/products/999` → `404 Not Found`; business service không tự tạo status.
- `DELETE /v1/products/42` → thường `405 Method Not Allowed` do routing/mapping; behavior thực tế còn phụ thuộc các route và security filter khác của ứng dụng.

Đây là **request thật được gửi đến endpoint local khi có ứng dụng đang chạy**; các snippet chỉ là ví dụ code, không phải bằng chứng đã chạy một server trong môi trường bài học.

## 7. Phân biệt lỗi giao thức, lỗi dữ liệu đầu vào và lỗi nghiệp vụ

Một request có thể thất bại ở các tầng khác nhau:

| Dấu hiệu | Nguyên nhân điển hình | Tầng thường quyết định |
| --- | --- | --- |
| Không có HTTP status vì DNS/TCP/TLS thất bại | Không liên lạc được endpoint | Client/transport/network |
| `400 Bad Request` | HTTP request sai cú pháp hoặc input không hợp lệ theo quy ước API | Runtime/parser, validator hoặc adapter |
| `405 Method Not Allowed` | Method không được cho phép đối với tài nguyên có route phù hợp | Router/framework |
| `413 Content Too Large` | Request body vượt giới hạn | Runtime, gateway hoặc middleware |
| `415 Unsupported Media Type` | Endpoint không hỗ trợ media type của request body | Framework/controller/policy |
| `422 Unprocessable Content` | Hiểu cú pháp/media type nhưng nội dung không xử lý được | Validation/domain và HTTP adapter |
| `401 Unauthorized` | Yêu cầu xác thực hợp lệ chưa được thỏa mãn | Gateway/security middleware |
| `403 Forbidden` | Hiểu request nhưng từ chối thực hiện | Security policy/domain authorization |
| `404 Not Found` | Tài nguyên không có hoặc chính sách muốn ẩn sự tồn tại | Router hoặc nghiệp vụ + adapter |
| `409 Conflict` | Thao tác xung đột trạng thái hiện tại của tài nguyên, ví dụ version conflict | Domain/application và adapter |
| `500 Internal Server Error` | Lỗi xử lý không dự kiến, chưa được ánh xạ phù hợp | Application/framework xử lý exception |
| `502 Bad Gateway` / `504 Gateway Timeout` | Gateway gặp lỗi phản hồi hoặc đợi upstream quá lâu | Proxy/gateway |
| Client timeout khi đọc response | Có thể chưa nhận đủ response, dù nghiệp vụ đã chạy | Transport/client và đường đi |

**Status code chỉ diễn đạt kết quả HTTP, không phải bằng chứng tuyệt đối về vị trí gây ra lỗi.** `404` có thể do gateway không có route hoặc service không tìm thấy bản ghi; `500` có thể được phát bởi chính gateway hoặc ứng dụng; `502` có thể do lỗi TCP, TLS hoặc response upstream không hợp lệ.

### Ánh xạ domain error sang HTTP

Giả sử nghiệp vụ tạo đơn hàng có các kết quả:

- `OrderCreated(orderId)`: tạo thành công.
- `ProductNotFound(productId)`: sản phẩm không có.
- `InsufficientStock(productId)`: không đủ tồn kho.
- `OrderVersionConflict(orderId)`: cập nhật xung đột phiên bản.

Tầng domain có thể trả một kiểu kết quả rõ nghĩa hoặc ném exception nghiệp vụ đã định nghĩa. Controller/exception mapper lựa chọn status và error body phù hợp với **hợp đồng API**. Ví dụ:

| Kết quả nghiệp vụ | Phương án HTTP thường dùng | Lưu ý |
| --- | --- | --- |
| Tạo đơn thành công | `201 Created` + `Location` | Trả thông tin tài nguyên mới khi phù hợp |
| Sản phẩm không tồn tại | `404 Not Found` | Không phải mọi lỗi input đều là `404` |
| Không đủ tồn kho | `409 Conflict` hoặc `422 Unprocessable Content` tùy ngữ nghĩa và hợp đồng | Phải nhất quán để client biết cách xử lý |
| Không có quyền tạo đơn thay user khác | `403 Forbidden` | Phân quyền có thể phải kiểm tra trong nghiệp vụ |
| Xung đột khi cập nhật | `409 Conflict` hoặc `412 Precondition Failed` nếu dùng HTTP precondition | `412` gắn với điều kiện HTTP như `If-Match` |
| Lỗi nội bộ không đoán trước | `500 Internal Server Error` | Ghi log nội bộ; không lộ stack trace hoặc secret cho client |

**HTTP không quy định “hết hàng bắt buộc là `409`”**. Hợp đồng API cần chọn một cách biểu diễn nhất quán. Lõi domain không cần biết `409` hay `422`; HTTP adapter mới quyết định.

### Định dạng response lỗi

Một API có thể dùng JSON thống nhất cho error response, ví dụ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://docs.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "Sản phẩm 42 không đủ số lượng yêu cầu"
}
```

`application/problem+json` là media type dùng cho mô tả vấn đề theo chuẩn Problem Details. URL `docs.example.test` chỉ để minh họa. Không đưa exception stack, mật khẩu, token hay thông tin nội bộ không cần thiết vào body trả cho client. Response status thực tế vẫn là thứ client cần kiểm tra; body lỗi cung cấp thông tin để hiển thị và xử lý.

## 8. URL, method, header, body: tầng nào nên hiểu thông tin gì?

Có thể phân chia theo mức độ trừu tượng:

| Thành phần HTTP | Tầng HTTP/adapter quan tâm | Tầng nghiệp vụ thường quan tâm |
| --- | --- | --- |
| **URL** | Scheme/host, path/query, phân giải route và path parameter | ID hoặc bộ lọc đã được kiểm tra và chuyển thành input nghiệp vụ |
| **Method** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`; routing và semantics | Mục đích nghiệp vụ: đọc, tạo, sửa, hủy; không nhất thiết biết method |
| **Request headers** | `Authorization`, `Accept`, `Content-Type`, conditional headers, tracing | Identity đã xác minh, context nghiệp vụ cần thiết; tránh phụ thuộc trực tiếp toàn bộ header |
| **Request body** | Content framing, media type, parse JSON/XML, giới hạn kích thước | Dữ liệu đầu vào đã được validate về kiểu và ràng buộc |
| **Status code** | Quyết định `200`/`201`/`404`/`409`... trong adapter hoặc middleware | Thành công, thiếu dữ liệu, xung đột, từ chối, lỗi phụ thuộc dưới dạng kết quả nghiệp vụ |
| **Response headers** | `Content-Type`, `Location`, `Cache-Control`, `ETag`, CORS | Dữ liệu/phiên bản để xây metadata khi cần |
| **Response body** | Serialization và truyền byte theo HTTP | Dữ liệu nghiệp vụ do service tạo/cung cấp |

Ví dụ, `Content-Type: application/json` trong request cho adapter biết **body hiện có** là JSON; `Accept: application/json` cho biết client **muốn nhận** JSON. Nếu JSON cú pháp sai, adapter có thể trả `400` trước khi gọi service. Nếu JSON hợp lệ nhưng yêu cầu mua 100 sản phẩm trong khi chỉ còn 5, đây là vấn đề **nghiệp vụ** và HTTP adapter phải chọn status phù hợp theo hợp đồng.

### Vì sao không nhận thẳng toàn bộ HttpServletRequest ở mọi service?

Phần lớn business service không cần biết các field `Host`, `User-Agent`, `Connection` hay chi tiết body framing. Nếu bắt mọi service xử lý trực tiếp HTTP request:

- Nghiệp vụ bị phụ thuộc framework và transport.
- Dễ kiểm tra dữ liệu không nhất quán khi nhiều endpoint gọi cùng service.
- Unit test phải dựng nhiều đối tượng HTTP không cần thiết.
- Khó dùng lại logic từ message consumer, CLI hoặc scheduled job.

Tách input DTO/command/domain object cho business service giúp code rõ và kiểm thử dễ hơn, nhưng **không bắt buộc phải tạo nhiều lớp rỗng cho endpoint nhỏ**. Mục tiêu là ranh giới trách nhiệm hợp lý.

## 9. Cache và conditional request: tầng HTTP hợp tác với nghiệp vụ

Giả sử origin phục vụ tài nguyên sản phẩm công khai. Nghiệp vụ biết **phiên bản dữ liệu**, còn HTTP adapter có thể tạo `ETag` từ phiên bản representation phù hợp và thực hiện conditional GET.

Lượt đầu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-json-v7"

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Lượt sau, client hoặc cache gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-json-v7"

```

Nếu representation có validator tương ứng vẫn không thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-json-v7"
Cache-Control: public, max-age=60

```

`304` **không có response body**. Cache có thể dùng body đã lưu. Trách nhiệm có thể được chia như sau:

- Domain/repository xác định dữ liệu hoặc version hiện tại.
- HTTP adapter/framework xác định có thể dùng `304` không, dựa trên điều kiện request và representation.
- HTTP runtime phát response với status/header hợp lệ.
- Browser/CDN cache tuân theo `Cache-Control`, `Vary`, `ETag` và quy tắc tuổi dữ liệu.

Một **shared HTTP cache** ở CDN có thể trả response ngay cả trước khi request chạm vào origin; đó là cache ở một thành phần khác. **Application cache** trong service (RAM/Redis) chỉ giúp lấy dữ liệu nhanh hơn sau khi origin nhận request, trừ khi kiến trúc còn có cache tầng ngoài.

### Cache metadata là trách nhiệm phối hợp

Không dùng `public` cho dữ liệu riêng theo người dùng/tenant nếu shared cache có thể gây lộ dữ liệu. Domain có thể cung cấp thông tin về tính công khai hoặc version; tầng HTTP quyết định `private`, `no-store`, `Vary` và các header tương ứng. Không thể kết luận dữ liệu chắc chắn fresh theo database chỉ vì response còn `max-age`.

## 10. Redirect và content negotiation: ai quyết định?

### Redirect

Redirect là HTTP response `3xx` kèm `Location` hướng client tới một URL khác; proxy, framework hoặc nghiệp vụ có thể quyết định tạo redirect.

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

Ví dụ:
- Reverse proxy chuyển hostname cũ sang hostname mới trước khi request tới origin.
- Controller trả `303 See Other` để client truy xuất kết quả của một thao tác qua URL khác.
- Domain quyết định một tài nguyên đã chuyển nơi, adapter tạo response redirect theo hợp đồng.

**Redirect không phải forwarding nội bộ**: proxy chuyển tiếp request đến upstream thường không yêu cầu client phát request mới; redirect trả một response để client quyết định gửi tiếp. Với `307`/`308`, client tự theo redirect phải giữ method/body; `303` thường dẫn đến `GET` (trừ `HEAD`).

### Content negotiation

Client gửi:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

Framework/adapter có thể chọn representation PDF tiếng Việt nếu hỗ trợ, hoặc báo `406 Not Acceptable` theo điều kiện phù hợp. Domain có thể cung cấp dữ liệu báo cáo trung lập với format; adapter hoặc service chuyên trách trình bày tạo PDF/JSON. Nếu client gửi `POST` body ở định dạng server không hỗ trợ, `415 Unsupported Media Type` thường phù hợp hơn `406`.

Nếu response được nén, cần phân biệt:
- `Accept-Encoding`: client sẵn sàng nhận encoding nào.
- `Content-Encoding`: encoding của representation/body thực tế.
- TLS: bảo vệ kết nối giữa các đầu mút TLS, không phải một giá trị `Content-Encoding`.
- `Vary`: cho cache biết các request header nào ảnh hưởng đến representation cần phân biệt.

Cơ chế thương lượng thường thuộc HTTP adapter/framework; business service chỉ cần biết nghiệp vụ phải tạo dữ liệu gì, trừ khi định dạng là một phần thiết yếu của yêu cầu nghiệp vụ.

## 11. Kết nối và phiên bản HTTP thuộc trách nhiệm tầng nào?

Máy chủ HTTP hoặc thành phần biên chịu trách nhiệm vận hành kết nối và giao thức của chặng mà nó phục vụ.

| Khái niệm | Tầng HTTP/runtime/infra | Domain/service |
| --- | --- | --- |
| TCP handshake, TLS handshake | Endpoint TCP/TLS, reverse proxy/web server | Không trực tiếp thao tác trong business code thông thường |
| HTTP/1.1 parsing | Start line, `Host`, headers và message framing | Không cần đọc raw bytes |
| HTTP/2 | Frame/stream, multiplexing, flow control | Nhận request đã được framework diễn giải |
| HTTP/3 | HTTP trên QUIC, stream và connection behavior | Ngữ nghĩa nghiệp vụ cơ bản không đổi |
| Keep-alive/connection pool | Giảm mở kết nối lặp, quản lý timeout | Có thể ảnh hưởng độ trễ nhưng thường không quyết định quy tắc đơn hàng |
| Request body streaming | Cơ chế đọc byte bất đồng bộ hoặc tuần tự | Chọn cách xử lý nội dung nghiệp vụ khi stream đến |
| Backpressure/cancellation | Runtime/reactive framework điều phối luồng | Cần hợp tác hủy tác vụ nếu phù hợp, nhất là xử lý dài |
| Response framing | Chọn cách phát body và kết thúc message | Trả dữ liệu/kết quả có nghĩa |

Một request logic có thể đi qua nhiều kết nối và phiên bản HTTP:

```text
Browser --HTTP/3, QUIC--> CDN/Gateway
        --HTTP/2 + TLS----> Reverse proxy
        --HTTP/1.1--------> Spring Boot origin
```

Chặng khác nhau có thể terminate và thiết lập lại TLS. Vì vậy khi client dùng HTTP/3, **không có nghĩa business service hoặc origin process đang trực tiếp xử lý HTTP/3**. Ứng dụng nhận ngữ nghĩa request qua framework ở chặng nội bộ.

### Đọc body streaming không giống đọc một JSON nhỏ

Với JSON vài KB, framework thường parse body thành DTO. Với upload hàng GB hoặc streaming response:

- HTTP runtime cần xử lý framing, giới hạn kích thước, flow control và client disconnect.
- Application code có thể xử lý dữ liệu theo luồng để tránh giữ toàn bộ body trong RAM.
- Mã nghiệp vụ phải xác định file có được phép tải lên, thuộc ai, lưu ở đâu và kiểm tra các ràng buộc.
- Response có thể bắt đầu gửi trước khi toàn bộ nghiệp vụ hoàn tất; lỗi xảy ra sau khi header đã gửi **không nhất thiết còn đổi được status code**.

Ví dụ khi server đã gửi status `200` và một phần response stream rồi gặp lỗi đọc dữ liệu, không thể đơn giản thay response đã gửi thành `500` như thể client chưa nhận byte nào. Ứng dụng và client phải thiết kế giao thức/định dạng stream và cách nhận biết stream thiếu dữ liệu.

## 12. Thread, event loop, timeout và trách nhiệm hủy tác vụ

Cách ứng dụng chạy dưới HTTP runtime ảnh hưởng tới độ trễ và khả năng chịu tải:

- **Servlet/MVC đồng bộ** thường xử lý request trên thread do container quản lý, trừ khi dùng các cơ chế async cụ thể. Lệnh gọi database hoặc HTTP blocking có thể chiếm thread trong lúc chờ.
- **Reactive/event-loop** như mô hình Netty thường cần tránh chặn event-loop bằng I/O blocking; mã nghiệp vụ phải phối hợp cơ chế async/non-blocking của framework.
- **Timeout** có thể tồn tại ở client, gateway, HTTP runtime, database và HTTP client đi downstream. Chúng không bắt buộc giống nhau.
- **Client disconnect** không đảm bảo transaction nghiệp vụ được tự động rollback hoặc tác vụ backend tự ngừng; điều đó tùy runtime và application code.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant H as HTTP runtime + controller
    participant S as OrderService
    participant D as Database

    C->>G: POST /v1/orders
    G->>H: Chuyển request
    H->>S: createOrder
    S->>D: COMMIT tạo đơn
    D-->>S: Đã ghi thành công
    Note over C,G: Client hết timeout trước khi nhận response
    S-->>H: OrderCreated(123)
    H-->>G: 201 Created
    Note over G,C: Response có thể không đến client
```

Client không nhận `201` **không chứng minh đơn hàng chưa được tạo**. Khi retry `POST`, cần cơ chế idempotency key hoặc truy vấn đối soát trạng thái theo API. HTTP runtime có thể thấy kết nối bị hủy; nghiệp vụ vẫn có thể đã commit trước thời điểm hủy.

**Điều chỉnh đúng tầng:** tăng connect timeout để chữa lỗi tồn kho không đủ không có ý nghĩa. Ngược lại, sửa rule tồn kho không giải quyết lỗi TCP/TLS. Chẩn đoán phải bắt đầu từ tầng có bằng chứng.

## 13. Quan sát và xác định lỗi thuộc tầng nào

### 13.1. Dùng status, log và trace một cách có ngữ cảnh

Giả sử client nhận `504 Gateway Timeout`. Có thể là gateway không nhận response từ origin đủ kịp, do:
- Kết nối gateway → origin chậm hoặc lỗi.
- Origin đang chờ connection pool, thread pool, database hoặc downstream.
- Timeout ở gateway ngắn hơn thời gian xử lý thực tế.

`504` là HTTP response từ gateway; **origin không nhất thiết đã gửi status `504`**. Nếu client báo `java.net.ConnectException` hoặc `fetch()` reject do lỗi mạng, có thể **không có response HTTP** để đọc. Đừng ghi “status = 0” như thể 0 là HTTP status hợp lệ; 0 trong một số API công cụ chỉ là quy ước giao diện báo không có status HTTP.

Để tìm tầng gây lỗi, nên kết hợp:

1. **Client:** URL, method, request headers quan trọng, thời điểm, lỗi transport hay status HTTP.
2. **Edge/proxy:** request có tới không, route/cache HIT/MISS, upstream status, timeout/connection failures.
3. **HTTP server:** request có được parser nhận hợp lệ và đưa vào handler không, có bị từ chối vì kích thước, timeout hoặc method không?
4. **Framework/controller:** route đã match, auth/filter/validation kết quả gì, đã tạo response nào?
5. **Business service:** quy tắc nào được chạy, dữ liệu/transaction nào đã thay đổi?
6. **Dependencies:** database/query, cache, downstream HTTP call, response và timeout.
7. **Response path:** response đã được phát đầy đủ qua proxy về client hay bị ngắt giữa chừng?

### 13.2. Request ID giúp nối các lớp

Khi có gateway, có thể truyền **request ID/trace context** theo kiến trúc:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
X-Request-ID: req-2026-042

```

Gateway và ứng dụng có thể tạo hoặc kiểm tra ID, rồi ghi vào log cùng route và thời gian. Tuy nhiên, **ID do client tự gửi không chứng minh danh tính**; hệ thống phải có ranh giới tin cậy và chính sách chuẩn hóa để tránh giả mạo và log injection. Tránh ghi `Authorization`, cookie hay dữ liệu bí mật.

Bảng log giả định:

| Thành phần | ID | Kết quả | Ý nghĩa |
| --- | --- | --- | --- |
| Gateway | `req-2026-042` | Upstream response `404` | Đã chuyển đến ứng dụng |
| HTTP runtime | `req-2026-042` | Request accepted | Thông điệp hợp lệ, route được xử lý |
| ProductController | `req-2026-042` | `findById(999)` | Đã gọi nghiệp vụ |
| ProductService | `req-2026-042` | `Optional.empty()` | Không tìm thấy dữ liệu |
| HTTP adapter | `req-2026-042` | `404 Not Found` | Đã ánh xạ dữ liệu thiếu sang HTTP |

Các dòng này là **minh họa khái niệm**. Phần mềm thật có thể log ở chặng khác hoặc chỉ một phần chuỗi xử lý. Đừng giả định chỉ dựa trên status mà biết chính xác nguồn trả lời.

### 13.3. Quan sát bằng curl

Khi có ứng dụng local trên `localhost:8080`:

```bash
# Đọc cả status, header và body
curl --include http://localhost:8080/v1/products/42

# Xem chặng kết nối, HTTP request và response mà curl quan sát được
curl --verbose http://localhost:8080/v1/products/42

# Thử URL không có dữ liệu nghiệp vụ
curl --include http://localhost:8080/v1/products/999

# Thử method không được đăng ký trong ví dụ
curl --include -X DELETE http://localhost:8080/v1/products/42
```

`curl --verbose` có thể in thông tin nhạy cảm trong môi trường thật; cần che/redact token, cookie hoặc nội dung cá nhân trước khi chia sẻ log. Trên hệ thống có proxy, curl thường chỉ quan sát **chặng public/client**; để thấy downstream và controller cần log/trace nội bộ.

## 14. Khi nào nên đưa logic vào máy chủ/gateway, khi nào vào service?

Không có quy tắc rằng toàn bộ logic phải đặt vào controller hay service. Phân theo **phạm vi trách nhiệm**:

| Việc cần làm | Vị trí thường hợp lý | Cần cân nhắc |
| --- | --- | --- |
| TLS termination, port/socket, HTTP version | HTTP server/reverse proxy | Tầng nào terminate TLS? Có mã hóa lại tới origin? |
| Giới hạn kích thước request/timeout | Gateway/runtime | Có phù hợp nhu cầu upload/stream? |
| Route method/path tới handler | HTTP framework/gateway | Có xung đột version, host/path rewrite? |
| Parse JSON và validate kiểu/cú pháp | Controller/adapter, framework | Lỗi input được trả status/body nhất quán? |
| Xác thực token chung | Gateway/security middleware theo thiết kế | Origin có chặn đường đi vòng gateway? |
| Phân quyền theo chủ sở hữu tài nguyên | Application/domain service hoặc policy engine được tin cậy | Có đủ dữ liệu nghiệp vụ để xác định quyền? |
| Tính giá, kiểm tra tồn kho, tạo đơn | Domain/application service | Transaction, race, idempotency được xử lý thế nào? |
| Đọc database hoặc gọi HTTP service khác | Repository/integration layer | Timeout, retry, cache và lỗi phụ thuộc |
| Chọn `201`/`404`/`409`, dựng error response | HTTP adapter/exception mapping | API contract có nhất quán không? |
| Cache-Control, ETag, Vary | HTTP adapter/framework/proxy có phối hợp với version/visibility từ domain | Có rò rỉ dữ liệu riêng tư qua shared cache? |
| Structured logging, trace/metrics | Cả gateway/runtime/framework/service | ID thống nhất, ẩn dữ liệu nhạy cảm |

Ở hệ thống đơn giản, controller có thể gọi repository trực tiếp. Khi quy tắc nghiệp vụ phức tạp, nên có service rõ ràng; nhưng tránh tạo tầng chỉ để chuyển tiếp lời gọi mà không mang ý nghĩa.

## 15. Những nhầm lẫn thường gặp

- **“HTTP server chính là business service.”** Chúng có thể chạy chung tiến trình nhưng là hai trách nhiệm khác nhau: tiếp nhận/gửi HTTP so với xác định quy tắc nghiệp vụ.
- **“Mọi request tới port ứng dụng đều chạy controller.”** HTTP parser, router hoặc filter có thể từ chối trước khi controller được gọi.
- **“Status `404` luôn do database trả.”** Database không trả HTTP status cho client; `404` có thể do router hoặc adapter ánh xạ kết quả không có dữ liệu.
- **“`500` nghĩa là server HTTP không hoạt động.”** Runtime có thể vẫn nhận/đáp ứng HTTP bình thường nhưng mã ứng dụng gây exception; ngược lại một số lỗi transport không có HTTP response.
- **“`502` và `504` là lỗi do business method ném ra.”** Thường chúng biểu thị vấn đề gateway/upstream; cần trace để tìm nguyên nhân gốc.
- **“Controller trả object là đã gửi xong response.”** Framework/runtime còn phải serialize và truyền byte; client có thể mất kết nối trong quá trình đó.
- **“`ResponseEntity.ok()` chứng minh dữ liệu đúng.”** `200` chỉ thể hiện kết quả HTTP theo chương trình; dữ liệu vẫn cần đúng quy tắc nghiệp vụ và API contract.
- **“Cứ nhận `Content-Type: application/json` thì business service phải hiểu JSON.”** Adapter thường parse JSON thành input nghiệp vụ trước; service không bắt buộc biết media type.
- **“HTTP/3 nghĩa là business code xử lý QUIC.”** Protocol có thể terminate tại edge hoặc runtime; business code thường nhận dữ liệu đã được framework giải mã.
- **“Client timeout thì thao tác ghi chắc chắn rollback.”** Không. Tác dụng phụ có thể đã commit; cần idempotency/đối soát.
- **“CORS là nghiệp vụ bảo mật đủ cho API.”** CORS do browser thực thi trong ngữ cảnh web, không thay thế xác thực/phân quyền của backend.

## 16. Câu hỏi tự kiểm tra

**Tình huống A.** Client gửi một request HTTP/1.1 có header sai cú pháp và runtime từ chối trước khi vào controller. Business service có cần biết mã status HTTP không? Tầng nào nên xử lý?

**Tình huống B.** Controller gọi `ProductService.findById(999)` và nhận `Optional.empty()`. Ai quyết định trả `404 Not Found`? Vì sao không nên ghi `HttpServletResponse` vào lõi service?

**Tình huống C.** Gateway trả `401 Unauthorized` vì thiếu access token. Origin service không có log của request. Đây có nhất thiết là lỗi mất log không?

**Tình huống D.** Business service vừa commit đơn hàng, nhưng client timeout trước khi nhận `201`. Vì sao gửi lại `POST` có thể nguy hiểm? Cần cơ chế gì?

**Tình huống E.** Server trả `304 Not Modified` sau conditional GET. Vai trò của business data/version, HTTP adapter và cache trong trường hợp này là gì?

**Tình huống F.** Trình duyệt dùng HTTP/3 đến CDN; Spring Boot origin nhận HTTP/1.1. Có mâu thuẫn không? Business service có cần phân biệt hai phiên bản này không?

**Tình huống G.** Ứng dụng cần cả HTTP endpoint và tác vụ xử lý message để kiểm tra tồn kho. Nên đặt quy tắc kiểm tra tồn kho ở đâu để dùng lại được?

**Tình huống H.** Client nhận `504`. Làm sao xác định nguyên nhân nằm ở gateway timeout, HTTP server origin hay database downstream?

### Gợi ý đối chiếu

1. A: Runtime/parser kiểm tra cú pháp HTTP và tạo lỗi thích hợp nếu có thể; business service không cần xử lý raw HTTP.
2. B: Controller/HTTP adapter ánh xạ “không có sản phẩm” thành `404`. Service nên trả kết quả nghiệp vụ để còn dùng được từ message/job/CLI.
3. C: Không. Gateway có thể trả `401` trước khi forward, nên origin không nhận request.
4. D: Commit có thể đã xảy ra. Cần **idempotency key**, truy vấn kết quả hoặc cơ chế đối soát và chính sách retry phù hợp.
5. E: Domain cung cấp trạng thái/version; HTTP adapter kiểm tra validator và có thể chọn `304` không body; cache tái sử dụng representation đã lưu.
6. F: Không mâu thuẫn. Mỗi chặng thương lượng HTTP version riêng; business logic có thể giữ nguyên.
7. G: Tạo service nghiệp vụ dùng chung; HTTP controller và message consumer là các adapter gọi tới service đó.
8. H: Dùng request ID/trace, log gateway và origin, thời gian kết nối/đợi upstream, số liệu thread/connection pool, log truy vấn và downstream; status `504` một mình chưa chứng minh tầng nào là nguyên nhân gốc.

---

**Ghi nhớ:** **HTTP server/runtime** chịu trách nhiệm nhận kết nối, đọc/gửi thông điệp theo phiên bản HTTP, quản lý I/O và chuyển request vào framework; **HTTP adapter/controller** chuyển URL, method, header, body thành đầu vào nghiệp vụ rồi ánh xạ kết quả thành status/header/body; **business service** quyết định quy tắc dữ liệu và thao tác thực tế. Chúng có thể cùng chạy trong một ứng dụng, nhưng có thể thất bại ở các tầng khác nhau. Đọc đúng ranh giới này giúp giải thích cache, redirect, content negotiation, HTTP error và network failure mà không nhầm “server đã xử lý” với “client đã nhận response”.
