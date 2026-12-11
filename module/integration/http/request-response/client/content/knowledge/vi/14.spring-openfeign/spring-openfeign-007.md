# Connect timeout, read timeout và transport nền

Trong **Spring Cloud OpenFeign**, một lời gọi như `inventoryClient.getStock("SKU-42")` trông giống phương thức Java thông thường, nhưng thực chất nó đi qua bộ mã hóa request, cơ chế định tuyến, một **HTTP transport** cụ thể, kết nối TCP/TLS và bước đọc phản hồi. Nếu chỉ đặt `connectTimeout` và `readTimeout` mà không hiểu transport đang hoạt động, hệ thống có thể vẫn chờ rất lâu trong connection pool, tạo retry storm hoặc hết thread khi dịch vụ đích chậm.

Bài này thuộc chương **Spring Cloud OpenFeign** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong phạm vi thiết kế HTTP client tin cậy — URI, header, method, response, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường — mục tiêu là **phân biệt connect timeout, read timeout và cấu hình riêng của transport nền**, sau đó biến chúng thành chính sách vận hành có thể đo và kiểm chứng.

> **Ba ý chính:** `connectTimeout` giới hạn một phần giai đoạn thiết lập kết nối; `readTimeout` giới hạn việc chờ dữ liệu/phản hồi theo semantics HTTP engine; **không cái nào tự bảo đảm tổng thời gian của toàn thao tác, toàn retries hay thời gian chờ có connection từ pool**.

Ví dụ sử dụng Spring Cloud OpenFeign hiện đại (nhánh 4.x/5.x; Java và Spring Boot tương thích theo release train). API/property có thể thay đổi giữa phiên bản; cần khóa đúng release train và đối chiếu tài liệu của phiên bản triển khai.

## 1. Tình huống: gọi API kho trong lúc upstream bị chậm

Dịch vụ đặt hàng gọi Inventory API:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
X-Correlation-ID: trace-order-682
~~~

Server có thể:

- Trả HTTP 200 cùng JSON trong 80 ms.
- Từ chối kết nối ngay khi địa chỉ/port không có listener.
- Thiết lập TCP xong nhưng im lặng, không gửi response.
- Gửi response headers rồi **đứng chờ** trước khi gửi body.
- Trả HTTP 503/429, hoặc đóng socket giữa body.
- Đã xử lý POST giữ hàng nhưng response thất lạc.

Những hiện tượng này xảy ra ở **các pha khác nhau**; dùng một timeout duy nhất cho mọi pha sẽ khiến việc chẩn đoán và khắc phục sai lệch.

### Client có tính khai báo không đồng nghĩa mạng là “tự động”

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "https://inventory.example")
public interface InventoryClient {

    @GetMapping("/api/stocks")
    StockDto getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
~~~

`StockDto` là DTO của ứng dụng, ví dụ:

~~~java
public record StockDto(String sku, int available) {}
~~~

Trong ứng dụng thật, không hard-code endpoint ví dụ: cấu hình URL từ nguồn đáng tin cậy, hoặc dùng service discovery/load balancing nếu contract yêu cầu. Domain `inventory.example` là địa chỉ giả định. Caller có thể truyền `"Bearer " + token` nhưng phải lấy token theo đúng phạm vi mỗi request, không giữ một “current token” mutable trong singleton.

Spring Cloud tạo implementation của interface, sử dụng `SpringMvcContract` để đọc các annotation Spring MVC, encoder/decoder để chuyển body, và `feign.Client` để thực hiện HTTP. Interface ở trên là **blocking**: thread gọi `getStock(...)` đợi đến khi có DTO hoặc exception; nó không tự trở thành non-blocking chỉ nhờ dùng HTTP engine hiện đại.

## 2. Lời gọi Feign đi qua những tầng nào?

~~~mermaid
flowchart TD
    A["Business caller: InventoryClient.getStock()"] --> B["Feign proxy / method handler"]
    B --> C["RequestTemplate + RequestInterceptor + Encoder"]
    C --> D["Feign Request.Options: connect/read timeout"]
    D --> E{"Dùng Spring Cloud LoadBalancer?"}
    E -->|Có| F["FeignBlockingLoadBalancerClient"]
    E -->|Không| G["Feign Client / transport nền"]
    F --> G
    G --> H["Route + connection pool / DNS / TCP / TLS"]
    H --> I["Gửi HTTP request, chờ response"]
    I --> J["Status / headers / body"]
    J --> K["ErrorDecoder hoặc Decoder"]
    K --> L["DTO hoặc FeignException/RetryableException"]
~~~

Sơ đồ mang tính khái niệm: thứ tự một số wrapper, decoder và retry có thể khác theo cấu hình từng phiên bản. Điều quan trọng là có **nhiều lớp điều phối riêng biệt**:

| Lớp | Trách nhiệm | Thí dụ vấn đề xảy ra |
| --- | --- | --- |
| Feign proxy và contract | Chuyển method/annotation thành HTTP request | Sai URI, method, param hoặc header |
| `Request.Options` | Truyền lựa chọn connect/read timeout xuống `feign.Client` | Timeout theo client chưa được áp dụng |
| Load balancer (nếu có) | Chọn instance/route của service | Không tìm thấy instance, retry/chuyển instance |
| HTTP transport | DNS, proxy, TCP/TLS, pool, gửi/đọc dữ liệu | Không lấy được socket, timeout, TLS failure |
| Decoder / ErrorDecoder | Ánh xạ response thành DTO hoặc exception | 2xx JSON lỗi, 4xx/5xx bị phân loại sai |
| Gateway/resilience | Deadline tổng, idempotency, retry, admission control | Retry POST gây trùng hoặc vượt SLA |

**Ghi nhớ:** `@FeignClient` không phải “HTTP transport”. Nó là interface khai báo; transport thực tế có thể là Feign default JDK networking, Apache HttpClient 5, JDK HTTP/2 client hoặc loại được cấu hình phù hợp phiên bản Spring Cloud.

## 3. connectTimeout là gì?

`connectTimeout` chủ yếu giới hạn thời gian **thiết lập một kết nối mới** tới đầu bên kia theo semantics của transport. Với TCP thông thường, đó là quá trình mở socket/thiết lập TCP; với proxy/TLS, tổng tiến trình có thể gồm nhiều pha khác mà transport quản lý riêng.

~~~mermaid
sequenceDiagram
    participant F as Feign caller
    participant T as HTTP transport
    participant S as Inventory API
    F->>T: execute(Request, Options)
    Note over T: Có thể DNS, chọn route, chờ pool trước connect
    T->>S: TCP SYN / thiết lập kết nối mới
    alt Kết nối thành công trong hạn
        S-->>T: TCP được thiết lập
        T->>S: TLS handshake và HTTP request nếu HTTPS
    else TCP không thiết lập được trước timeout
        T-->>F: Lỗi connect timeout (có thể được bọc lại)
    end
~~~

**Không nên hiểu `connectTimeout = thời gian tối đa để server xử lý HTTP`.** Khi TCP/TLS đã kết nối xong, server vẫn có thể mất 5 giây xử lý truy vấn database hoặc gửi body chậm. Phần đó thường liên quan `readTimeout`/response timeout và deadline nghiệp vụ.

### 3.1. Những ngoại lệ cần hiểu

- **Connection refused:** địa chỉ/port đích chủ động từ chối; có thể lỗi rất nhanh, **trước** khi hết thời gian connect timeout.
- **DNS lookup chậm:** tùy engine, bước phân giải DNS có thể không nằm gọn trong ngân sách connect timeout. Với nhiều địa chỉ IP, số attempts kết nối còn ảnh hưởng kết quả.
- **Dùng lại connection từ pool:** nếu đã có connection hợp lệ, không cần thiết lập TCP mới; connect timeout có thể không được sử dụng ở request đó.
- **Chờ pool hết connection:** request có thể phải chờ **lease** connection trước khi bắt đầu connect. Đây là timeout khác ở HC5.
- **TLS handshake:** xảy ra sau hoặc bên cạnh việc tạo kết nối TCP; thời gian này cần được kiểm soát theo cấu hình và phiên bản transport. Đừng mặc định TCP connect timeout tự bao phủ mọi chi tiết handshake.
- **Proxy:** kết nối thực tế có thể được thiết lập tới proxy trước, sau đó mới thực hiện tunnel/đàm phán; timeout mỗi pha có thể khác.

Khi service đích đang chạy nhưng **không gửi HTTP response**, tăng connect timeout thường không cải thiện được gì: TCP đã thành công, điểm nghẽn là pha sau connect.

## 4. readTimeout là gì?

`readTimeout` điều khiển việc **đợi nhận dữ liệu HTTP** theo hợp đồng của `feign.Client` và engine được chọn. Thông thường nó giới hạn chờ dữ liệu/phản hồi trên một thao tác đọc hoặc một giai đoạn I/O, **không phải** tổng thời gian của toàn bộ response, và cách thực thi có thể khác giữa transport.

Ví dụ:

~~~text
0 ms       TCP/TLS đã kết nối
100 ms     Client gửi GET xong
2100 ms    Server vẫn chưa trả byte đầu tiên
            -> Nếu readTimeout ~1500 ms: có thể báo timeout.
~~~

Với body gửi từng phần:

~~~text
0s         HTTP response headers
0.5s       Body chunk 1
1.0s       Body chunk 2
1.5s       Body chunk 3
2.0s       Body chunk 4
...
~~~

Nếu mỗi khoảng chờ dữ liệu đều nhỏ hơn read timeout của socket, tổng download có thể kéo dài **lâu hơn nhiều** so với giá trị read timeout. Không xây SLA “toàn request tối đa 2 giây” chỉ bằng `readTimeout=2000`; hãy dùng deadline tổng và giới hạn body/stream.

### 4.1. Điều gì không được đảm bảo?

| Suy luận sai | Vì sao sai |
| --- | --- |
| “Read timeout là toàn bộ thời gian từ gửi GET đến có DTO” | Có thể không bao gồm chờ pool, connect, decode, retry và các đoạn chờ khác |
| “Read timeout 2 giây nghĩa là response lớn tối đa 2 giây” | Nếu tính theo quãng chờ I/O, body gửi đều vẫn kéo dài hơn |
| “Timeout sau POST chứng minh server chưa commit” | Server có thể commit rồi response bị mất/chậm |
| “Feign luôn ném cùng một exception cho mọi engine” | Engine, wrapper, Feign version có thể bọc IOException khác nhau |
| “Read timeout bao gồm mọi timeout TLS/proxy” | Cấu hình handshake, proxy, pool có thể độc lập |

## 5. Đừng nhầm timeout của Feign với timeout transport

Một lời gọi có thể đi qua các pha:

~~~text
Nhận order request
    |
    +-- Chờ quota của InventoryGateway
    +-- Feign chọn instance qua LoadBalancer (nếu có)
    +-- Chờ HC5 connection pool cấp connection
    +-- DNS, TCP connect
    +-- TLS / proxy tunnel
    +-- Ghi headers và request body
    +-- Chờ response status/headers
    +-- Đọc response body (có thể nhiều lần đọc)
    +-- Decoder ánh xạ JSON thành StockDto
    +-- Retry / backoff nếu policy cho phép
    |
Trả kết quả hoặc lỗi
~~~

| Timeout/giới hạn | Đặt ở đâu? | Bảo vệ giai đoạn nào? |
| --- | --- | --- |
| `connectTimeout` | Feign named-client `Request.Options` | Thiết lập kết nối mới, phụ thuộc transport |
| `readTimeout` | Feign named-client `Request.Options` | Chờ dữ liệu/response theo semantics engine |
| `connection-request-timeout` | Apache HC5 pool config | Chờ lấy connection khả dụng từ pool |
| `socket-timeout` | Apache HC5 transport config | Thời gian chờ I/O trên socket khi áp dụng |
| TLS handshake timeout | Cấu hình TLS/connection manager tương ứng | Pha đàm phán TLS |
| Deadline tổng | Gateway/resilience layer | Từ chờ quota đến cuối mọi attempt/parse/retry |
| Max body size / concurrency | Gateway, decoder, proxy | Memory và số request đồng thời, không phải thời gian |

Điểm khác biệt quan trọng: **Feign `readTimeout` và Apache HC5 `socket-timeout` không phải hai giá trị luôn độc lập hoặc luôn cộng dồn**. Feign truyền các `Request.Options` cho `Client`; adapter transport có thể ánh xạ chúng vào cấu hình request/connection, và các property HC5 bổ sung khả năng quản lý socket/pool. Ngữ nghĩa và mức ưu tiên cụ thể phải kiểm tra từ phiên bản Feign/HC5 thực tế và xác minh bằng integration test.

### 5.1. Ví dụ tính ngân sách

Giả sử SLA của API đặt hàng là 2,5 giây:

| Pha | Thời gian đã dùng |
| --- | ---: |
| Chờ bulkhead | 150 ms |
| Chờ pool | 350 ms |
| Connect + TLS | 250 ms |
| Server xử lý + response | 1.400 ms |
| Decode/validate | 100 ms |
| **Tổng** | **2.250 ms** |

Nếu API thất bại sau 2,25 giây, một retry nữa với connect timeout 1 giây và read timeout 2 giây dễ làm vượt SLA 2,5 giây. **Deadline tổng** phải tính thời gian còn lại; giới hạn riêng ở transport chỉ là tuyến phòng thủ phụ.

## 6. Cấu hình timeout theo named Feign client

Spring Cloud OpenFeign hỗ trợ đặt `connectTimeout` và `readTimeout` bằng cấu hình Spring cho **client mặc định** hoặc **client được đặt tên**. Trong YAML dưới đây, đơn vị của hai giá trị này là **mili giây**:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          default:
            connectTimeout: 1500
            readTimeout: 4000
          inventoryClient:
            connectTimeout: 800
            readTimeout: 2000
            loggerLevel: basic
          paymentClient:
            connectTimeout: 1000
            readTimeout: 3000
~~~

Giải thích:

- `default` áp dụng cho các named client không có cấu hình riêng tương ứng.
- `inventoryClient` dùng timeout 800/2000 ms, vì service kho có SLA thấp hơn.
- `paymentClient` dùng 1000/3000 ms nhưng còn cần idempotency, chính sách retry và deadline phù hợp tính chất tài chính.
- Tên key phải khớp với **`name`/`contextId`** của `@FeignClient` thực tế. Không đoán tên theo Java class mà không đối chiếu.
- `loggerLevel: basic` kiểm soát mức nội dung log do Feign logger thực hiện; logging thực tế còn phụ thuộc cấp logger của ứng dụng. Không bật `full` trên dữ liệu chứa token/body nhạy cảm.

Ví dụ interface:

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "${integrations.inventory.base-url}")
public interface InventoryClient {

    @GetMapping("/api/stocks")
    StockDto getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
~~~

Trong ví dụ `${integrations.inventory.base-url}` được Spring thay bằng property do hệ thống cung cấp; phải đặt trong file cấu hình môi trường thật và chỉ tin cậy host đích đã được phê duyệt. Khi chỉ có `name = "inventory"` mà không có `contextId`, cấu hình client có thể lấy key `inventory`; khi chỉ định `contextId = "inventoryClient"` như trên, ta chủ động dùng key đó cho chính sách riêng và xác minh khi test.

Ví dụ Boot:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = InventoryClient.class)
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

`spring-cloud-starter-openfeign` là starter thường dùng; phiên bản cụ thể phải đi theo **Spring Cloud release train tương thích Spring Boot**. Đừng trộn tùy ý Spring Cloud OpenFeign 4.x với Spring Boot không tương thích; không tự gán phiên bản library độc lập khi đã dùng BOM.

### 6.1. Vì sao hai client cùng upstream vẫn có thể có timeout khác nhau?

Một hệ thống có thể có GET tồn kho ưu tiên trả nhanh và POST tạo reservation với SLA khác, dù cùng hostname:

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryReadClient",
        url = "${integrations.inventory.base-url}")
interface InventoryReadClient {
    @GetMapping("/api/stocks")
    StockDto get(@RequestParam("sku") String sku);
}

@FeignClient(
        name = "inventory",
        contextId = "inventoryWriteClient",
        url = "${integrations.inventory.base-url}")
interface InventoryWriteClient {
    @PostMapping("/api/reservations")
    ReservationResponse reserve(@RequestBody ReservationRequest body);
}
~~~

Trong ví dụ này, `ReservationResponse` và `ReservationRequest` là DTO tự định nghĩa; cần import Spring MVC annotations và khai báo property tương ứng. Đặt hai `contextId` khác nhau tránh xung đột cấu hình bean khi cùng `name`. Chính sách về pool/TLS có thể vẫn chia sẻ transport, nhưng **ngân sách timeout/retry nghiệp vụ** có thể khác nhau.

## 7. Cấu hình bằng Request.Options trong Java

Feign lõi cung cấp `feign.Request.Options` với timeout kết nối, timeout đọc và tùy chọn redirect. Nếu cần chính sách cấu hình bằng code, Spring Cloud OpenFeign có thể lấy bean `Request.Options` từ cấu hình riêng của `@FeignClient`:

~~~java
import java.util.concurrent.TimeUnit;
import feign.Request;
import org.springframework.context.annotation.Bean;

// Đặt ở package không bị ComponentScan quét tự động,
// chỉ tham chiếu qua @FeignClient(configuration = ...).
public class InventoryFeignOptions {

    @Bean
    Request.Options inventoryRequestOptions() {
        return new Request.Options(
                800, TimeUnit.MILLISECONDS,
                2_000, TimeUnit.MILLISECONDS,
                false); // Không tự follow redirect.
    }
}
~~~

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "${integrations.inventory.base-url}",
        configuration = InventoryFeignOptions.class)
public interface InventoryClient {
    @GetMapping("/api/stocks")
    StockDto getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
~~~

**Không cấu hình cả property và bean rồi mặc định cho rằng bean sẽ thắng.** Theo Spring Cloud OpenFeign, `spring.cloud.openfeign.client.default-to-properties` mặc định là `true`: cấu hình từ properties có độ ưu tiên cao hơn các bean cấu hình client ở tình huống tương ứng. Nếu muốn đảo ưu tiên, property `spring.cloud.openfeign.client.default-to-properties: false` có thể thay hành vi; nhưng thay đổi toàn ứng dụng cần review cẩn thận.

Một lớp cấu hình client được đánh dấu `@Configuration` và đồng thời bị component scan ở parent application context có thể vô tình **trở thành cấu hình chung cho nhiều Feign clients**. Tách package hoặc loại khỏi component scan để bảo đảm `Request.Options`/retryer/decoder chỉ áp dụng cho client chủ đích.

Khi dùng Spring Boot, cách dễ kiểm toán nhất thường là:

1. Cấu hình timeout bằng `application.yml` có key rõ cho từng named client.
2. Đưa cài đặt transport chung vào nhóm `spring.cloud.openfeign.httpclient.*`.
3. Chỉ viết Java configuration khi có yêu cầu mà properties không biểu diễn được.
4. Dùng integration test xác nhận thực sự đang dùng đúng transport và timeout.

### 7.1. Redirect là một phần chính sách kết nối

Tham số cuối của `Request.Options` có thể bật/tắt follow redirects theo transport được dùng. Theo mặc định một số HTTP client/transport có thể follow redirect, nhưng với Bearer token và API nội bộ nên có chính sách rõ:

- Chỉ cho phép `https` và host/port đã được phê duyệt.
- Không chuyển tiếp `Authorization`, cookie hoặc headers nhạy cảm sang host lạ.
- Kiểm tra redirect của các phương thức có body vì hành vi đổi method/replay có thể khác.
- Timeout/attempt có thể bị tiêu thụ bởi nhiều bước redirect; deadline tổng phải tính tất cả.

Đừng giả định `readTimeout` hoặc `connectTimeout` tự ngăn mọi redirect vô hạn. Cấu hình policy ở transport và kiểm thử chuỗi redirect.

## 8. Transport nền quyết định hành vi mạng thực tế

Trong Spring Cloud OpenFeign, `feign.Client` là abstraction thực hiện HTTP exchange. Những implementation/wrapper thông dụng:

| Transport / wrapper | Khi xuất hiện | Những gì cần chú ý |
| --- | --- | --- |
| `feign.Client.Default` | Fallback khi không có HTTP engine khác được cấu hình, thường dựa trên `HttpURLConnection` | Ít tính năng pool chủ động, cấu hình qua `Request.Options` và JVM behavior |
| Apache HttpClient 5 / Feign HC5 | Khi module phù hợp có trên classpath và auto-configuration HC5 được bật | Pool, per-route, lease timeout, socket/TLS/proxy policies |
| JDK HTTP/2 client / Feign Java 11 | Khi dependency và property HTTP/2 client tương thích được bật | JDK `java.net.http.HttpClient`, HTTP/2 negotiation, multiplexing khi server hỗ trợ |
| OkHttp-backed Feign | Các nhánh Spring Cloud/Feign còn hỗ trợ, cần dependency và property tương ứng | ConnectionPool, connect/read/write/call timeout và HTTP/2 tùy engine |
| `FeignBlockingLoadBalancerClient` | Khi dùng Spring Cloud LoadBalancer cho named service, nếu có dependency | Chọn instance, sau đó ủy quyền cho transport thật; không thay TCP engine |
| Custom `feign.Client` | Khi ứng dụng cung cấp bean hoặc cấu hình riêng | Phải bảo đảm thread-safety, resource ownership và timeout mapping |

**Transport thực tế phụ thuộc vào Spring Cloud release train, classpath và properties**. Từ Spring Cloud OpenFeign 4.x, Apache HttpClient **4** không còn được hỗ trợ; Apache HttpClient **5** là lựa chọn được tài liệu Spring Cloud mô tả cho pooling. Với các phiên bản cũ, có thêm các cơ chế như OkHttp; một số phiên bản mới không còn liệt kê property OkHttp trong danh sách hiện tại. Vì vậy không nên chép cấu hình cũ sang Spring Cloud 5.x mà chưa đối chiếu release notes và dependency.

### 8.1. Apache HC5: phụ thuộc classpath và property

Trong các phiên bản Spring Cloud OpenFeign hiện đại, nếu Apache HttpClient 5 có trên classpath, HC5 được lựa chọn theo cơ chế auto-configuration khi `spring.cloud.openfeign.httpclient.hc5.enabled` không bị tắt (mặc định `true` ở các nhánh tài liệu hiện hành). Khi client chạy cùng Spring Cloud LoadBalancer, wrapper có thể là `FeignBlockingLoadBalancerClient`; hãy kiểm tra **delegate transport** bên trong, không kết luận chỉ từ class của bean bọc ngoài.

~~~yaml
spring:
  cloud:
    openfeign:
      httpclient:
        hc5:
          enabled: true
~~~

Chỉ đặt property này **không cài thêm thư viện HC5** nếu dependency chưa có. Cần bảo đảm artifact OpenFeign HC5 và Apache HttpComponents được Spring Cloud release train quản lý đúng cách; sử dụng Spring Cloud BOM và starter tương ứng. Một số starter hoặc dependency transitives có thể đã mang engine mong muốn vào classpath.

Trong cấu hình tùy biến cao, có thể cung cấp bean Apache:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.context.annotation.Bean;

@Bean(destroyMethod = "close")
CloseableHttpClient feignHttpClient() {
    return HttpClients.custom()
            .disableRedirectHandling()
            .build();
}
~~~

Bean minh họa này tạo HTTP client dùng chung; trong môi trường thật phải cấu hình pool/TLS/proxy/timeout có chủ đích và xác định quyền sở hữu lifecycle. **Không tạo `CloseableHttpClient` mới cho từng method call.** Khi cần cấu hình chuyên biệt mà property không đáp ứng, Spring Cloud OpenFeign cung cấp customizer/builder cho HttpClient 5 trong các phiên bản tương ứng; đối chiếu package và API theo version.

### 8.2. JDK HTTP/2 client

Tài liệu Spring Cloud OpenFeign các nhánh mới có property:

~~~yaml
spring:
  cloud:
    openfeign:
      http2client:
        enabled: true
      httpclient:
        hc5:
          enabled: false
~~~

Cấu hình trên minh họa ý đồ chọn JDK/Feign HTTP/2 client nếu dependency và release train hỗ trợ. Khi cùng lúc có HC5, có thể cần tắt HC5 để tránh auto-configuration ưu tiên transport khác. Bật HTTP/2 client không chứng minh mỗi request thực sự dùng HTTP/2: phụ thuộc TLS/ALPN, server, proxy, negotiation và chính sách downgrade. Dùng HTTP/2 còn có khái niệm **concurrent streams**, không được coi “số connections = số request đồng thời”.

### 8.3. OkHttp tùy phiên bản

Một số nhánh Spring Cloud OpenFeign 4.x cho phép dùng OkHttp bằng dependency và property:

~~~yaml
spring:
  cloud:
    openfeign:
      okhttp:
        enabled: true
~~~

**Không xem đây là property phổ quát cho mọi phiên bản.** Với Spring Cloud OpenFeign 5.1 hiện hành, danh sách cấu hình properties chính thức không còn hiển thị tùy chọn `okhttp.enabled`; cần kiểm tra release train và hỗ trợ thực tế trước khi định dùng OkHttp. Dù dùng được, các timeout riêng của OkHttp (`connectTimeout`/`readTimeout`/`writeTimeout`/`callTimeout`) và cách Feign adapter chuyển `Request.Options` cần được kiểm thử thay vì suy đoán.

### 8.4. Xác nhận transport thực đang chạy

Khi nâng cấp Spring Cloud hoặc thêm dependency, transport có thể đổi mà code `@FeignClient` không đổi. Cách kiểm tra:

1. In dependency tree của **chính build được triển khai** để nhận diện artifact `feign-hc5`, `feign-java11` và các engine khác.
2. Dùng startup diagnostics, auto-configuration report và logs để biết bean `Client` nào được tạo.
3. Nếu có LoadBalancer, xác định delegate của `FeignBlockingLoadBalancerClient`.
4. Kiểm tra bean custom `feign.Client` hoặc Apache HTTP client đã được inject ở phạm vi đúng.
5. Gửi request tới mock HTTP server có thể kiểm soát connect/read/pool, đo hành vi thật — không chỉ dựa vào config file.

Không bật log nguyên `Authorization` hoặc request/response body để tìm transport. Các dữ liệu này không cần thiết để xác nhận HTTP engine.

## 9. Apache HC5: timeout riêng của connection pool và socket

Với Apache HttpClient 5, transport thường có **pool kết nối** để tái sử dụng TCP/TLS thay vì mở socket cho mỗi request. Đây là lợi ích hiệu năng nhưng đồng thời tạo một hàng chờ mới.

~~~mermaid
flowchart TD
    A["Feign execute / caller thread"] --> B["HC5 connection manager"]
    B --> C{"Có connection hợp lệ?"}
    C -->|Có idle| D["Lease connection đã có"]
    C -->|Chưa có nhưng dưới trần| E["Tạo TCP/TLS connection mới"]
    C -->|Pool hết suất| F["Chờ connection được trả về"]
    F -->|Hết lease timeout| G["ConnectionRequestTimeoutException hoặc IOException tương ứng"]
    F -->|Có suất| D
    D --> H["Gửi HTTP request"]
    E --> H
    H --> I["Chờ status/body và decode"]
    I --> J["Release/reuse connection khi phù hợp"]
~~~

### 9.1. Các property HC5 đáng biết

Spring Cloud OpenFeign mô tả các property HC5 cho pooling:

| Property | Vai trò |
| --- | --- |
| `spring.cloud.openfeign.httpclient.max-connections` | Tổng số connections pool cho transport |
| `spring.cloud.openfeign.httpclient.max-connections-per-route` | Số connections tối đa mỗi route, có tính tới đích/proxy |
| `spring.cloud.openfeign.httpclient.time-to-live` | Giới hạn vòng đời kết nối trong pool |
| `spring.cloud.openfeign.httpclient.time-to-live-unit` | Đơn vị thời gian của TTL |
| `spring.cloud.openfeign.httpclient.hc5.connection-request-timeout` | Chờ lấy connection từ pool |
| `spring.cloud.openfeign.httpclient.hc5.connection-request-timeout-unit` | Đơn vị thời gian của thời gian chờ lease |
| `spring.cloud.openfeign.httpclient.hc5.socket-timeout` | Socket I/O timeout cho kết nối HC5 |
| `spring.cloud.openfeign.httpclient.hc5.socket-timeout-unit` | Đơn vị socket timeout |
| `spring.cloud.openfeign.httpclient.hc5.pool-concurrency-policy` | Policy điều phối pool, không thay business bulkhead |
| `spring.cloud.openfeign.httpclient.hc5.pool-reuse-policy` | Thứ tự tái sử dụng connection, như FIFO/LIFO tùy version |

Ví dụ minh họa giới hạn pool:

~~~yaml
spring:
  cloud:
    openfeign:
      httpclient:
        max-connections: 80
        max-connections-per-route: 20
        time-to-live: 60
        time-to-live-unit: seconds
        hc5:
          enabled: true
          connection-request-timeout: 300
          connection-request-timeout-unit: milliseconds
          socket-timeout: 3
          socket-timeout-unit: seconds
~~~

Khi pool của route có tối đa 20 connections mà đã có 20 cuộc trao đổi giữ connection, request mới có thể phải chờ tối đa khoảng **300 ms** để lấy một connection. Trường hợp này **khác** với TCP connect timeout 800 ms và read timeout 2000 ms ở named client.

Các giá trị 80/20/300/3 chỉ dùng để minh họa ý nghĩa, **không phải cấu hình chuẩn**. Spring Cloud docs ở một số nhánh hiện hành công bố default `connection-request-timeout: 3` với đơn vị `minutes`: không nên dựa vào default dài như vậy cho endpoint có SLA chỉ vài giây. Hãy đặt timeout có chủ đích và đo tải.

**Lưu ý phạm vi:** nhiều property `spring.cloud.openfeign.httpclient.*` áp dụng ở tầng transport chung, không nhất thiết tách pool cho từng `@FeignClient`. Muốn cách ly pool theo dependency quan trọng, cần thiết kế transport instances và connection managers riêng phù hợp phiên bản/framework, hoặc admission/bulkhead ở gateway. Đừng giả định đặt `connectTimeout` khác nhau đã tự chia pool.

### 9.2. Khi nào tăng pool gây hại?

Nếu dịch vụ kho đang phản hồi 503 vì quá tải, tăng `max-connections-per-route` từ 20 lên 200 có thể gửi thêm nhiều lời gọi cùng lúc và **làm upstream suy giảm nặng hơn**. Nếu nguyên nhân là caller thread chờ pool dài, tăng quota có thể giảm queue nhưng chỉ khi upstream chịu được tải thêm.

Cần quan sát đồng thời:

- Connection pool leased/available/pending theo route.
- Thời gian chờ lease, TCP connect, chờ response và decode.
- Số requests nghiệp vụ in-flight, queue ở gateway và thread pool.
- Tỉ lệ HTTP 429/503, timeout, retries và p95/p99 của upstream.
- Tài nguyên phía server đích, nếu được phép truy cập metrics.

Pool limits và **business bulkhead** là hai khái niệm khác nhau. Giới hạn pool bằng 20 không tự bảo đảm toàn ứng dụng chỉ tạo 20 lời gọi đang chờ; hàng trăm caller threads vẫn có thể bị giữ trong hàng đợi pool.

## 10. LoadBalancer, URL cố định và ranh giới timeout

`@FeignClient(name = "inventory")` có thể dùng **service discovery/load balancing** nếu không gán URL cố định và Spring Cloud LoadBalancer được cấu hình. Khi đó:

~~~mermaid
flowchart LR
    A["Feign client: inventory"] --> B["Spring Cloud LoadBalancer"]
    B --> C{"Chọn instance"}
    C --> D["inventory-1:8443"]
    C --> E["inventory-2:8443"]
    D --> F["HC5 / JDK transport"]
    E --> F
    F --> G["TCP/TLS + HTTP"]
~~~

Các điểm đáng chú ý:

- Nếu `@FeignClient` đã có `url` hoặc cấu hình URL tường minh, Spring Cloud thường **gọi URL cố định và không load balance qua tên service**.
- Nếu không có URL, `name` có thể được dùng như `serviceId` cho Spring Cloud LoadBalancer. Dependency LoadBalancer là **tùy chọn** trong các starter; thiếu dependency hoặc thiếu instance không tự biến thành lỗi HTTP 503 từ dịch vụ đích.
- `FeignBlockingLoadBalancerClient` là một **wrapper chọn instance**; TCP/TLS và pool vẫn thuộc delegate HTTP transport.
- `connectTimeout` của Feign không nhất thiết bao phủ toàn bộ thời gian chờ discovery/load-balancer/supplier chọn instance, health check hoặc retry trên nhiều instance.
- Với load balancing, có thể có nhiều route/hosts thực tế. Giới hạn pool `per-route` được áp dụng trên những route đó chứ không nhất thiết trên một tên service logic.

### 10.1. So sánh hai kiểu khai báo

Không có URL; chọn endpoint qua discovery/load balancer nếu đã cấu hình:

~~~java
@FeignClient(name = "inventory", contextId = "inventoryClient")
public interface InventoryDiscoveredClient {
    @GetMapping("/api/stocks")
    StockDto getStock(@RequestParam("sku") String sku);
}
~~~

Có URL tường minh, bypass cơ chế load-balancing theo service name trong trường hợp thông thường:

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "${integrations.inventory.base-url}")
public interface InventoryFixedUrlClient {
    @GetMapping("/api/stocks")
    StockDto getStock(@RequestParam("sku") String sku);
}
~~~

Hai đoạn là **hai cấu hình thay thế nhau**, không đăng ký đồng thời với cùng `contextId` trong một application context. Với môi trường production, chỉ tin cậy scheme/host/port định nghĩa bởi cấu hình của tổ chức; không để dữ liệu URL tùy ý từ HTTP caller làm nguồn target, tránh SSRF và rò rỉ bearer token.

### 10.2. Khi upstream đổi IP/instance

DNS caching, TCP keep-alive, TTL, stale connections, server drain và LoadBalancer refresh là các cơ chế khác nhau. Giảm `readTimeout` không làm DNS refresh nhanh hơn; giảm `connectTimeout` không tự đóng connection đã stale trong pool. Khi triển khai rolling update, cần kiểm thử:

1. Một instance bị stop không báo trước: request đang in-flight nhận lỗi gì?
2. Instance mới thay IP/port: client lấy được route mới khi nào?
3. Pool có đưa socket đã chết ra phục vụ lại không?
4. Retry/chọn instance khác có an toàn với method/body đang gửi không?
5. Cấu hình TLS/SNI/hostname đúng với địa chỉ logic và server thực tế không?

## 11. Nhận diện lỗi: timeout, HTTP status và lỗi decode

Spring Cloud OpenFeign xử lý kết quả qua `Decoder` và `ErrorDecoder`. Lỗi HTTP có status hợp lệ, lỗi mạng trước khi có response, và lỗi body JSON sai là **ba nhóm khác nhau**:

| Tình huống | Dấu hiệu thường gặp | Hành động đúng |
| --- | --- | --- |
| HTTP 200 + JSON hợp lệ | Method Feign trả `StockDto` | Validate DTO và trả kết quả |
| HTTP 204 | Không có nội dung response | Xử lý `null`/empty theo contract |
| HTTP 400/422 | `FeignException.BadRequest` hoặc `FeignException` mang status 4xx | Sửa input; không retry request y hệt |
| HTTP 401/403 | `FeignException` 4xx | Kiểm tra auth/permission, không log token |
| HTTP 404 | Exception 404 mặc định, tùy `dismiss404`/decoder config | Map “không tìm thấy” theo từng API |
| HTTP 429/503 | `FeignException` có HTTP status | Có thể retry nếu còn deadline, idempotency và policy cho phép |
| DNS/TCP connect refused/TLS | `RetryableException` hoặc exception có nguyên nhân I/O tùy adapter | Phân loại transport; không biến thành HTTP 500 |
| Connect timeout | Timeout ở pha tạo socket | Kiểm tra route, network, proxy/firewall và chính sách connect |
| Read timeout | Timeout khi đang chờ status/body | Kiểm tra upstream latency, body streaming, socket |
| Chờ HC5 pool timeout | Exception chờ connection từ connection manager | Xem pool leased/pending, quota và overload |
| HTTP 200 nhưng JSON sai | Exception decoder/deserialize | Lỗi contract, không giả làm HTTP timeout |
| Client call bị hủy/caller ngắt | Tùy layer, có thể lỗi/cancel khác nhau | Cleanup resource, không suy ra server chưa commit |

**Không bắt mọi `FeignException` rồi mặc định ghi “network timeout”.** `FeignException` còn dùng cho HTTP 4xx/5xx. Với response có status, có thể đọc `status()`, nhưng ngoại lệ transport có thể không mang status hợp lệ. Phân loại theo **loại lỗi**, HTTP status nếu có, nguyên nhân gốc và giai đoạn diễn ra; tránh dựa trên một message string cố định.

### 11.1. Code gateway phân loại cơ bản

~~~java
import feign.FeignException;
import feign.RetryableException;

public final class InventoryGateway {
    private final InventoryClient client;

    public InventoryGateway(InventoryClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku, String bearerToken) {
        try {
            StockDto stock = client.getStock(
                    sku, "Bearer " + bearerToken);
            if (stock == null || stock.sku() == null
                    || stock.available() < 0) {
                throw new IllegalStateException(
                        "Invalid inventory response");
            }
            return stock;
        } catch (RetryableException transportOrRetryable) {
            // Có thể là lỗi transport hoặc lỗi được ErrorDecoder
            // cố ý chuyển thành RetryableException, không mặc định retry.
            throw new InventoryUnavailableException(
                    "Inventory operation did not complete", transportOrRetryable);
        } catch (FeignException responseOrTransport) {
            // Tránh log raw response body/token.
            int status = responseOrTransport.status();
            if (status == 404) {
                throw new StockNotFoundException(sku);
            }
            throw new InventoryUnavailableException(
                    "Inventory call failed, status=" + status,
                    responseOrTransport);
        }
    }
}
~~~

`InventoryUnavailableException` và `StockNotFoundException` là exceptions thuộc ứng dụng, cần định nghĩa và gắn error contract riêng. Đoạn code chỉ minh họa phân loại: với nhiều client và Feign version khác nhau, status/exception hierarchy cần được xác nhận bằng test. Đặc biệt **một `RetryableException` không chứng minh thao tác an toàn để retry**; `ErrorDecoder` có thể chủ động phát sinh loại này cho HTTP 429/503.

**Lưu ý:** nếu method Feign dùng `url` từ cấu hình, `@FeignClient` `name`/`contextId` không làm token tự xuất hiện. Bearer token phải được đưa vào từ caller, interceptor/provider chính xác hoặc cơ chế OAuth2 của Spring Cloud khi được cấu hình. Không lưu token của người dùng trước đó trong field singleton.

### 11.2. Lỗi không có HTTP status

Một connect/read timeout xảy ra trước khi đọc được status không có nghĩa server trả `HTTP 504`. `504 Gateway Timeout` là **một HTTP response status** do gateway/proxy gửi; timeout ở client là **exception** tại transport. Nếu muốn API của ứng dụng trả 504 cho caller, đó là lựa chọn mapping ở tầng server của ứng dụng, không phải giá trị đến từ Inventory API.

## 12. Retry và deadline: hai timeout không đủ

Một lời gọi HTTP có thể được thử lại do gateway/resilience library, Spring Cloud LoadBalancer retry, hoặc retryer của Feign. **Nhiều tầng retry cùng hoạt động** có thể tạo ra số attempts lớn hơn dự kiến. Cần quyết định nơi duy nhất hoặc các ranh giới rõ để điều phối.

### 12.1. Spring Cloud OpenFeign mặc định không tự retry như Feign lõi

Tài liệu Spring Cloud OpenFeign mô tả bean mặc định `Retryer.NEVER_RETRY`, **vô hiệu retry của Feign**. Điều này khác một số default của Feign core vốn có thể retry `IOException` hoặc `RetryableException`. Khi ứng dụng thêm `Retryer` tùy biến, thư viện resilience hoặc LoadBalancer retry, phải xem chúng kết hợp thế nào.

Ví dụ khai báo rõ ý đồ trong một Feign client configuration:

~~~java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class InventoryFeignRetryConfig {

    @Bean
    Retryer retryer() {
        return Retryer.NEVER_RETRY; // Retry do gateway quyết định.
    }
}
~~~

Chỉ đặt vào context của đúng client dự kiến, không component-scan thành global ngoài chủ đích. Nếu quyết định dùng retry, cần tài liệu chính sách riêng về các lỗi được phép, max attempts, backoff/jitter và deadline; không chỉ thay `Retryer.NEVER_RETRY` bằng một số lần thử cố định mà bỏ qua tính idempotent.

### 12.2. Tính tổng thời gian

Giả sử cấu hình:

~~~text
Feign connectTimeout = 800 ms
Feign readTimeout    = 2000 ms
HC5 lease timeout    = 300 ms
Retry                = tối đa 2 lần thử lại (3 attempts)
Backoff              = 200–800 ms
SLA nghiệp vụ        = 3 giây
~~~

Nếu mỗi attempt gần như dùng hết 300 ms chờ pool + 800 ms connect + 2000 ms chờ read, **một attempt đã có thể vượt 3 giây** nếu không có deadline tổng điều phối. Ba attempts cộng backoff còn lâu hơn; response/body decode và chờ executor chưa tính vào.

~~~mermaid
sequenceDiagram
    participant B as InventoryGateway
    participant F as Feign transport
    participant I as Inventory API
    B->>F: attempt 1
    F->>I: GET
    I-->>F: 503
    F-->>B: HTTP 503
    Note over B: Còn thời gian và retry an toàn?
    B->>B: Backoff có jitter
    B->>F: attempt 2 với ngân sách còn lại
    F->>I: GET
    I-->>F: 200 JSON
    F-->>B: DTO
~~~

**Deadline tổng thể** thường được đặt tại gateway với library/abstraction quản lý timeout và cancellation phù hợp kiểu blocking. Với Spring Cloud CircuitBreaker + Resilience4j TimeLimiter cần kiểm tra thread model và hành vi interruption: timeout trả về phía caller **không nhất thiết hủy được một socket đang blocking ngay tức thì**, và không bảo đảm rollback ở server.

### 12.3. GET và POST không có cùng mức an toàn retry

| Request | Khi timeout/mất response | Chính sách |
| --- | --- | --- |
| GET tồn kho | Thường chỉ đọc, có thể retry hữu hạn | Còn deadline, quota, backoff, server cho phép |
| PUT idempotent theo API contract | Có thể gửi lại cùng trạng thái đích | Cần xác minh contract và kiểm soát concurrency |
| POST tạo reservation | Không biết server đã tạo chưa | Dùng `Idempotency-Key` được server hỗ trợ hoặc đối soát trước retry |
| POST thanh toán | Tác dụng phụ nghiêm trọng | Không retry mù; theo payment provider contract, idempotency và reconciliation |
| Streaming upload one-shot | Body có thể không đọc lại được | Không tự phát lại body đã tiêu thụ; cần thiết kế nguồn repeatable |

Ví dụ POST server commit nhưng response thất lạc:

~~~text
Client gửi POST /reservations
   |
Server tạo reservation và commit database
   |
TCP reset trước khi client nhận response
   |
Feign báo IOException / timeout
   |
Retry mù -> có thể tạo reservation thứ hai
~~~

**Không suy ra connect timeout an toàn còn read timeout nguy hiểm, hoặc ngược lại, cho mọi trường hợp.** Nếu lỗi xảy ra trước khi gửi bất kỳ byte HTTP request nào, khả năng server thực hiện tác dụng phụ thấp; nhưng wrapper/proxy/transport có thể khiến ứng dụng không biết chính xác pha đã xảy ra. Gateway cần thông tin từ contract và idempotency, không quyết định chỉ dựa trên exception class.

## 13. OpenFeign là blocking client: thread vẫn bị giữ

Kể cả khi HTTP engine dùng keep-alive, connection pool hoặc HTTP/2, **method Feign thông thường có dạng blocking**: caller thread đợi nhận DTO hoặc exception. Nếu 200 request đồng thời cùng chờ Inventory API 2 giây, 200 caller threads trong mô hình thread-per-request có thể bị giữ, hoặc giới hạn executor/virtual-thread concurrency sẽ chịu áp lực khác.

Định luật Little trong trạng thái ổn định:

\[
L \approx \lambda W
\]

| Throughput mục tiêu | Latency trung bình mỗi lời gọi | Request in-flight trung bình |
| --- | --- | --- |
| 100/s | 100 ms | 10 |
| 100/s | 500 ms | 50 |
| 100/s | 2 giây | 200 |

Khi upstream chậm, số request đang chờ tăng. Kết quả có thể là:

- Servlet pool hết thread, queue request đến ứng dụng tăng.
- Nhiều thread chờ lease connection của HC5, dù TCP connect timeout không kích hoạt.
- Retry tăng số attempts, làm upstream trả 429/503 nhiều hơn.
- Bị hết memory do pending futures/tasks, decode body lớn hoặc bão hòa queue.

Giải pháp không phải luôn là tăng thread hay tăng pool. Hãy **giới hạn số calls đang in-flight theo dependency** (bulkhead/admission), đặt queue timeout ngắn, từ chối sớm khi upstream hết năng lực và đo SLA ở caller.

### 13.1. Khi cần thực sự non-blocking

Trong ứng dụng **Spring WebFlux**, gọi trực tiếp method OpenFeign blocking trên reactor event loop có thể gây nghẽn nhiều HTTP connections khác. Nếu bắt buộc gọi Feign từ reactive pipeline, phải offload lời gọi sang bounded worker scheduler:

~~~java
Mono<StockDto> stockMono = Mono.fromCallable(
                () -> inventoryClient.getStock(
                        sku, "Bearer " + accessToken))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Ví dụ cần import `reactor.core.publisher.Mono` và `reactor.core.scheduler.Schedulers`; đồng thời phải có `inventoryClient`, `sku` và `accessToken` đúng phạm vi. Cách này **không biến Feign thành non-blocking HTTP client**: một worker thread vẫn có thể bị giữ, và boundedElastic có giới hạn. Nếu cần pipeline reactive end-to-end, cân nhắc `WebClient` hoặc **Spring HTTP Service Clients** với reactive transport phù hợp.

Tài liệu Spring Cloud hiện hành coi OpenFeign là **feature-complete** và khuyến nghị Spring HTTP Service Clients cho hướng phát triển mới khi phù hợp. Điều đó không bắt buộc phải thay thế ngay mọi ứng dụng đang dùng Feign, nhưng là yếu tố cần biết khi chọn công nghệ dài hạn.

## 14. Quan sát để phân biệt nghẽn pool, connect và read

Chỉ có một metric “HTTP call duration” chưa đủ để biết vì sao request mất 3 giây. Một thiết kế quan sát hữu ích phải tách **logical operation** với **mỗi HTTP attempt** và phân loại giai đoạn thời gian:

~~~text
inventory.getStock                   total: 2.7 s
    admission_wait                   0.1 s
    attempt 1:
        connection_lease             0.3 s
        connect/tls                  0.1 s
        response                     1.3 s -> 503
    retry_backoff                    0.2 s
    attempt 2:
        connection_lease             0.1 s
        reused_connection/http       0.5 s -> 200
    decode/validation                0.1 s
~~~

Các số liệu chỉ minh họa. Feign/Micrometer không tự tạo đúng toàn bộ các span theo sơ đồ trên trong mọi cấu hình. Phần chờ pool/connect/TLS chi tiết có thể cần quan sát từ HTTP engine, event listener, connection-manager stats hoặc instrument transport tùy thư viện.

| Metric/log | Mục đích | Phạm vi |
| --- | --- | --- |
| Logical calls, p50/p95/p99 | SLA người dùng nhìn thấy | Gateway bao gồm retry/backoff |
| HTTP attempts, status groups | Số lần thực sự gọi upstream | Feign/Micrometer transport |
| Connect timeouts | Phát hiện vấn đề route/TCP/connect | Transport |
| Read timeouts | Phát hiện server chậm hoặc response stream ngắt | Transport/Feign |
| HC5 leased/available/pending | Nhận diện pool bão hòa | Connection manager |
| Connection request timeout | Có phải chờ pool trước khi gọi HTTP không? | HC5 |
| Load-balancer instance selected | Lỗi chỉ xuất hiện ở một instance? | LoadBalancer |
| Retry count/backoff duration | Phát hiện retry storm | Gateway/resilience |
| Decode and validation failure | Phân biệt HTTP 200 với nghiệp vụ thành công | Gateway |
| Active caller threads/executor queue | Blocking Feign làm đầy worker pool? | Ứng dụng |

### 14.1. Micrometer trong Spring Cloud OpenFeign

Tài liệu Spring Cloud OpenFeign có tích hợp **Feign Micrometer** khi `feign-micrometer` nằm trên classpath và có `ObservationRegistry`/`MeterRegistry` phù hợp. Các property được hỗ trợ tùy version:

~~~yaml
spring:
  cloud:
    openfeign:
      micrometer:
        enabled: true
      client:
        config:
          inventoryClient:
            micrometer:
              enabled: true
~~~

Các property này không tự thêm `feign-micrometer` nếu dependency không có. Nếu đã có instrumentation của Spring Boot/Tracing, xác định metric nào đại diện **mỗi attempt** và metric nào đại diện **logical operation**, tránh đếm trùng. Không tự tạo trace spans không cần thiết chỉ để nhìn thấy HTTP status.

### 14.2. Vì sao log Feign FULL dễ nguy hiểm?

Feign có các mức logging như `NONE`, `BASIC`, `HEADERS` và `FULL`. Mức `FULL` có thể ghi cả request/response headers và body; nguy cơ lộ:

- Bearer token, cookie, API key, OAuth2 credentials.
- Thông tin cá nhân, email, số điện thoại, dữ liệu thanh toán.
- Query parameters chứa khóa truy cập hoặc định danh riêng.
- Body JSON lớn gây log explosion và tăng CPU/I/O.

Ngay cả `BASIC` cũng có thể ghi URL với query parameters; không nên mặc định coi nó an toàn với mọi API. Dùng logging chính sách rõ, redact headers/body, sampling, route template và giới hạn kích thước. Không dùng token, raw SKU hay full URL làm metric tag có cardinality cao.

### 14.3. Bảo mật ở tầng transport

Các timeout không thay thế bảo mật:

- Luôn xác minh TLS certificate và hostname; không bật property tắt SSL validation chỉ để “làm hết lỗi”.
- Với mTLS, dùng đúng client certificate/keystore theo từng upstream; quản lý vòng đời và rotation.
- Với proxy, xác thực proxy riêng, không trộn credential service với proxy secret.
- Cẩn trọng redirect từ HTTPS sang HTTP hoặc sang host không đáng tin cậy; kiểm soát việc forward Authorization.
- Không cho caller thay đổi tùy ý base URL/host/port, chống SSRF.
- Nếu nhiều Feign clients dùng chung Apache HTTP pool, xác định mức cô lập TLS/proxy/credential và thread-safety của customizers.

## 15. Kiểm thử mạng thật: phân biệt connectTimeout và readTimeout

Mocking trực tiếp interface `InventoryClient` chỉ chứng minh logic ứng dụng **không** chứng minh `Request.Options` đã tới đúng HTTP engine. Kiểm thử timeout cần có server/transport thật hoặc proxy mạng test được điều khiển.

### 15.1. Phân biệt test unit và integration

| Test | Công cụ / cách làm | Điều chứng minh được |
| --- | --- | --- |
| Unit test gateway | Mock interface Feign | Mapping kết quả, policy retry/idempotency/exception |
| HTTP integration test | MockWebServer / WireMock | URI, headers, status, body, thời gian server trì hoãn |
| TCP fault test | Toxiproxy, network namespace/netem hoặc môi trường mạng cô lập | Connect timeout, reset, packet loss, half-open |
| Pool contention test | HC5 pool nhỏ + nhiều request song song | Thời gian chờ lease, max per-route, timeout và backpressure |
| Load-balancer test | Nhiều instance mock + Spring Cloud LoadBalancer | Chọn instance, failover, routing và retry |
| TLS test | Mock HTTPS server/chứng chỉ test | Truststore, hostname verification, mTLS |
| Load test | Server kiểm soát latency + metrics | Thread saturation, p95/p99, retry amplification |

**Không test connect timeout bằng “IP công cộng chắc chắn không phản hồi”.** Routing, firewall, VPN và môi trường CI khác nhau có thể trả RST/ICMP nhanh hoặc timeout ở DNS/proxy trước. Muốn kết quả lặp lại, dùng một công cụ network fault có thể **cố ý drop SYN** trong mạng thử nghiệm và đo exception theo transport.

### 15.2. Một integration test xác minh OpenFeign thực gửi HTTP

Ví dụ JUnit 5, Spring Boot test, OkHttp **MockWebServer 4.x** (package `okhttp3.mockwebserver`). Với MockWebServer 5.x, cần đổi dependency/package theo phiên bản đang dùng. Đoạn sau giả định ứng dụng test đã khai báo `@EnableFeignClients(clients = InventoryClient.class)` và client có `url = "${integrations.inventory.base-url}"` như ví dụ phần 6.

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(properties = {
        "spring.cloud.openfeign.client.config.inventoryClient.connectTimeout=400",
        "spring.cloud.openfeign.client.config.inventoryClient.readTimeout=800"
})
class InventoryFeignIntegrationTest {
    private static final MockWebServer SERVER = new MockWebServer();

    static {
        try {
            SERVER.start();
        } catch (IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("integrations.inventory.base-url",
                () -> SERVER.url("/").toString());
    }

    @Autowired
    InventoryClient inventoryClient;

    @Test
    void usesHttpTransportAndDecodesJson() throws Exception {
        SERVER.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"sku\":\"SKU-42\",\"available\":7}"));

        StockDto response = inventoryClient.getStock(
                "SKU-42", "Bearer test-token");

        assertEquals("SKU-42", response.sku());
        assertEquals(7, response.available());

        RecordedRequest sent = SERVER.takeRequest(1, TimeUnit.SECONDS);
        assertNotNull(sent);
        assertEquals("GET /api/stocks?sku=SKU-42 HTTP/1.1",
                sent.getRequestLine());
        assertEquals("Bearer test-token",
                sent.getHeader("Authorization"));
    }

    @AfterAll
    static void shutdown() throws IOException {
        SERVER.shutdown();
    }
}
~~~

Test này xác minh request đi qua HTTP thực và body được decode đúng, nhưng **chưa chứng minh timeout** chỉ vì property đã được đặt. `getRequestLine()` minh họa trao đổi HTTP/1.1; nếu transport trong test được bật HTTP/2, cần kiểm tra path/method qua các accessor phù hợp thay vì cố định raw request line. Lựa chọn MockWebServer artifact và HTTP protocol cần thống nhất với test.

Trong bài tập sản xuất, không đưa token thật vào test. Token `test-token` không có quyền truy cập hệ thống và chỉ phục vụ kiểm tra header.

### 15.3. Test read timeout bằng server gửi trễ

Một server có thể **accept connection ngay**, nhưng hoãn việc trả response:

~~~java
SERVER.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-42\",\"available\":7}")
        .setHeadersDelay(2, TimeUnit.SECONDS));

// Với inventoryClient.readTimeout được đặt thấp hơn delay,
// kỳ vọng một lỗi timeout/transport trong thời gian có giới hạn.
// Test phải phân loại nguyên nhân thực từ Feign/HTTP engine.
~~~

Đoạn trên minh họa ý tưởng test: khi TCP đã thiết lập thành công, server đợi 2 giây mới gửi headers. Cấu hình `readTimeout` nhỏ hơn delay phải làm call không tiếp tục chờ mãi theo semantics transport. Với unit/integration test nghiêm túc, assert:

1. **Không có HTTP 200 DTO** khi server không gửi response trước giới hạn.
2. Loại lỗi là lỗi transport/timeout phù hợp, không phải `FeignException` có status HTTP 503 do server gửi.
3. Wall-clock time nằm trong **khoảng dung sai** thực tế; không khẳng định chính xác bằng timeout đến từng millisecond.
4. Sau lỗi, connection và resources được cleanup; các lời gọi tiếp theo vẫn dùng client bình thường.
5. Không có attempts vượt policy; Spring Cloud mặc định dùng `Retryer.NEVER_RETRY` nếu chưa thay.

Nếu muốn test **đọc body** chậm sau khi nhận headers, dùng `setBodyDelay` hoặc throttled body/chunks tương ứng MockWebServer version. Phân biệt “hoãn headers” với “một số bytes body rồi dừng”: semantics read/socket timeout thường thể hiện rõ khi không có dữ liệu trong một quãng nhất định.

### 15.4. Test HC5 connection pool saturation

Cấu hình trong môi trường test:

~~~yaml
spring:
  cloud:
    openfeign:
      httpclient:
        max-connections: 2
        max-connections-per-route: 2
        hc5:
          enabled: true
          connection-request-timeout: 150
          connection-request-timeout-unit: milliseconds
~~~

Sau đó cho mock server trì hoãn response của hai request đầu trong vài giây, đồng thời gửi request thứ ba. Nếu hai connections đã leased, request thứ ba có thể lỗi do **không lấy được connection trong 150 ms**, dù `connectTimeout` là 1000 ms hoặc lớn hơn. Kiểm tra loại lỗi và metrics:

- Hai request đầu đã kết nối hay chưa?
- Request thứ ba có ở trạng thái pending lease không?
- Khi hết thời gian lease, nó có nhận đúng exception hay không?
- Khi response cũ được xử lý/đóng, pool có dùng lại connection đúng không?
- Có bao nhiêu caller threads đang đợi pool, có vượt giới hạn admission không?

Không dùng test này để kết luận một giá trị pool size tốt cho production: phải đo upstream capacity, latency distribution và mục tiêu SLA.

### 15.5. Ma trận lỗi cần phủ

| Tình huống | Cách mô phỏng | Kỳ vọng / dấu hiệu |
| --- | --- | --- |
| TCP refused | Không có listener ở port test | Lỗi connect nhanh, có thể trước timeout |
| Connect timeout | Proxy/test network drop SYN | Lỗi connect timeout, không phụ thuộc server response |
| Read timeout | Server accept rồi im lặng | Lỗi khi chờ headers/body |
| Slow streaming body | Trả chunks cách nhau nhỏ hơn read timeout | Tổng duration có thể vượt read timeout, cần deadline |
| Pool pending timeout | HC5 max 2, gửi 3+ requests | Request pending hết thời gian lease |
| DNS lỗi | Domain test sai, resolver kiểm soát | Lỗi resolution, không gộp HTTP status |
| TLS handshake lỗi | Cert không tin cậy hoặc sai hostname | Từ chối kết nối an toàn, không tắt validation |
| Proxy không kết nối được | Proxy test hỏng | Phân loại proxy/transport failure |
| HTTP 401/403 | Server trả status | FeignException 4xx, không log token |
| HTTP 404 | Resource không tồn tại | Map theo contract, không coi là timeout |
| HTTP 429/503 | Server trả status lỗi | Không retry vô hạn, áp dụng quota/backoff |
| HTTP 200 JSON sai | Server trả body sai schema | Decoder/validation error, không “retry network” |
| POST commit rồi reset | Server xử lý xong nhưng đóng trước response | Không tạo thao tác trùng khi retry |
| LoadBalancer đổi instance | Chặn instance 1, bật instance 2 | Route, failover và thời gian chuyển instance đúng |
| Startup/shutdown | Client đang dùng pool khi ứng dụng stop | Cleanup có kiểm soát, không đóng shared pool quá sớm |

## 16. Các anti-pattern khi cấu hình timeout và transport

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ đặt `connectTimeout=1000` và gọi là “SLA 1 giây” | Chờ pool, response, decode và retry có thể lâu hơn | Deadline tổng + timeout theo pha |
| Tăng `connectTimeout` khi server đã accept nhưng im lặng | Không sửa được pha chờ response | Xem read/response timeout và upstream latency |
| Đặt `readTimeout` rất lớn để “hết lỗi” | Caller threads chờ lâu, tăng p99 và backlog | Phân loại nguyên nhân; giới hạn timeout theo SLA |
| Giảm `readTimeout` nhưng quên pool lease timeout | Vẫn đợi connection trong nhiều giây/phút | Cấu hình connection-request-timeout rõ ràng |
| Dựa hoàn toàn vào Feign default `Client` | Pool/transport có thể khác kỳ vọng khi thay classpath | Chọn và xác minh HTTP engine |
| Thêm Apache HC5 dependency nhưng không xác nhận delegate | LoadBalancer wrapper che giấu transport thực | Kiểm tra auto-config/bean/HTTP metrics |
| Dùng property OkHttp từ bài cũ trên Spring Cloud bản mới | Có thể không còn được hỗ trợ | Đối chiếu properties đúng release train |
| Ghi bean `Request.Options` trong parent context ngoài chủ đích | Nhiều Feign clients dùng sai timeout | Giới hạn client-specific configuration |
| Cấu hình property và bean mâu thuẫn mà không kiểm tra precedence | Thấy timeout khác mong đợi | Xác nhận `default-to-properties` và test |
| Đặt pool 200 connections cho upstream yếu | Khuếch đại 429/503 và lỗi hàng loạt | Đo upstream, bulkhead, queue timeout |
| Retry mọi `RetryableException` kể cả POST | Có thể tạo tác dụng phụ trùng | Idempotency/đối soát + filter + deadline |
| Bật nhiều tầng retry | Attempts nhân lên, vượt quota | Quy hoạch số attempts tại một ranh giới |
| Dùng chung “currentToken” mutable trong interceptor | Rò rỉ token giữa request/user | Lấy token đúng phạm vi mỗi lần gọi |
| Bật Feign `FULL` cho production | Lộ token/body, tốn I/O và bộ nhớ | Redaction, sampling và logs metadata |
| Tắt TLS verification để đi qua proxy nội bộ | Rủi ro MITM và credential leakage | Truststore/hostname/mTLS đúng chính sách |
| Coi connect/read timeout là bằng chứng rollback | Server có thể đã commit | Idempotency, reconciliation và trạng thái chưa xác định |
| Không đóng HTTP engine riêng khi shutdown | Leak sockets/threads/pool | Quản lý lifecycle bằng Spring và ownership |
| Gọi Feign blocking trên Reactor event loop | Nghẽn I/O của WebFlux | Dùng non-blocking client hoặc offload hữu hạn |

### Checklist phân tích một lỗi timeout thực tế

Khi nhận cảnh báo “Inventory call timeout”, thu thập các thông tin sau trước khi đổi config:

1. Endpoint, HTTP method, client context ID và tên upstream (không log raw token/body).
2. Phiên bản Spring Cloud OpenFeign/Feign/HC5/JDK engine đang chạy; có LoadBalancer wrapper không?
3. Timeout nào thực sự kích hoạt? Connect, read, pool lease, TLS hay deadline ứng dụng?
4. Có phải kết nối mới không, hay reused socket?
5. Địa chỉ/route nào được chọn? Lỗi có tập trung vào một instance không?
6. Connection pool đang leased/available/pending bao nhiêu? Caller threads đang chờ ở đâu?
7. Có retry không? Tổng attempts, backoff, deadline còn lại và HTTP method?
8. Upstream có trả status chưa, có commit POST chưa, hay trạng thái chưa xác định?
9. Kết quả test với server delay/reset có tái hiện được không?
10. Sau khi điều chỉnh, p95/p99, 429/503 và tài nguyên upstream có thực sự cải thiện không?

Không thay config chỉ dựa trên một message như `Read timed out`: hãy xác định **pha mạng, tổng thời gian và trạng thái nghiệp vụ**.

## 17. Bài thực hành: InventoryFeignGateway đáng tin cậy

**Bài toán:** Dịch vụ Orders sử dụng Spring Cloud OpenFeign gọi hai API của Inventory:

1. `GET /api/stocks?sku=...`: chỉ đọc, mục tiêu phản hồi nhanh, có thể thử lại lỗi tạm thời hữu hạn.
2. `POST /api/reservations`: tạo reservation, có tác dụng phụ, cần idempotency key do server hỗ trợ hoặc đối soát trước khi gửi lại.

Đồng thời hệ thống gọi Payment API với mTLS và SLA khác. Hãy tách chính sách ở đúng tầng:

### Chặng A — Feign interface và cấu hình named client

- Tạo hai `@FeignClient` dùng `contextId` khác nhau cho GET và POST nếu cần chính sách timeout riêng.
- `application.yml` có `connectTimeout` và `readTimeout` theo client (đơn vị ms), không hard-code một giá trị cho mọi dependency.
- Dùng request-specific headers cho `Authorization`, correlation ID và `Idempotency-Key`. Không đặt token mutable trong singleton.
- Test các request method, query/path encoding và headers trên mock server.

### Chặng B — Transport

- Chọn Apache HttpClient 5 cho nhu cầu pool, đặt tổng số connections/per-route, lease timeout, socket timeout và TTL.
- Giải thích vì sao `FeignBlockingLoadBalancerClient` không phải HTTP engine.
- Kiểm tra HTTP transport thực tế từ dependency/auto-config/bean delegate và test qua socket.
- Xây policy riêng cho Payment mTLS/proxy; chỉ chia sẻ pool nếu security/transport boundary cho phép.
- Đặt vòng đời owner của `CloseableHttpClient`/connection manager ở mức ứng dụng.

### Chặng C — Deadline và khả năng chịu lỗi

- Áp dụng admission/bulkhead theo dependency, không để caller threads xếp hàng vô hạn.
- Đặt deadline tổng 2,5 giây cho một GET (giá trị ví dụ), và chứng minh các attempts/backoff không vượt ngân sách trong test.
- Chỉ thử lại 429/503 hoặc lỗi mạng tạm thời có chính sách rõ ràng; không retry 400/401/validation error.
- Với POST, dùng idempotency key ổn định nếu upstream hỗ trợ; sau lost response, kiểm tra trạng thái trước khi tạo mới nếu contract không bảo đảm replay an toàn.
- Phân biệt HTTP status lỗi, lỗi transport và lỗi decoder; không trả “còn hàng = 0” khi upstream timeout.

### Chặng D — Thử nghiệm và đo

- MockWebServer accept connection nhưng delay headers/body để kiểm tra read timeout.
- Test network drop SYN có kiểm soát để kiểm tra connect timeout; không dùng external IP ngẫu nhiên.
- Cấu hình pool max 2 và tạo 3–5 lời gọi song song để kiểm tra lease timeout.
- Trả HTTP 503 rồi 200 để xác nhận retry tối đa theo policy.
- Giả lập server đã commit POST rồi reset TCP để xác nhận không tạo reservation trùng.
- Ghi p50/p95/p99, số attempts, caller threads đang chờ, pool pending, HTTP status và error categories.

### Mẫu kết quả thực nghiệm

| Kịch bản | Connect timeout | Read timeout | Lease timeout | Số attempts | p95 end-to-end | Kết quả nghiệp vụ |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| GET nhanh | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |
| TCP refused | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |
| Drop TCP SYN | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |
| Server delay headers | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |
| HC5 pool bão hòa | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |
| HTTP 503 rồi 200 | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |
| POST đã commit rồi mất response | *(cấu hình)* | *(cấu hình)* | *(cấu hình)* | *(đo)* | *(đo)* | *(điền)* |

**Tiêu chí hoàn thành:** người học không chỉ làm cho request trả về được DTO, mà còn **chứng minh bằng test và số đo** sự khác biệt connect/read/pool lease timeout, xác nhận transport nền thật, giới hạn retries và deadline, kiểm soát tác dụng phụ của POST và quản lý pool/TLS an toàn.

## 18. Câu hỏi tự kiểm tra

1. Connect timeout có giới hạn toàn bộ thời gian server xử lý HTTP sau khi TCP đã thiết lập không?
2. Với kết nối keep-alive đã được reuse, connect timeout còn nhất thiết xảy ra trên mỗi request không?
3. Vì sao `Connection refused` có thể xuất hiện ngay trước lúc connect timeout hết hạn?
4. DNS, TCP connect, proxy tunnel và TLS handshake có buộc phải cùng chia sẻ một timeout duy nhất không?
5. Server gửi từng chunk mỗi 500 ms trong 10 giây: read timeout 2 giây có chắc chắn cắt sau 2 giây tổng cộng không?
6. Vì sao pool lease timeout không thể thay bằng `connectTimeout` của Feign?
7. `spring.cloud.openfeign.client.config.inventoryClient.readTimeout` dùng đơn vị nào trong config Spring Cloud?
8. Nếu `@FeignClient(name="inventory", contextId="inventoryClient")`, cần kiểm tra key nào để cấu hình chính sách riêng?
9. Khi bean `Request.Options` và properties cùng định nghĩa timeout, Spring Cloud mặc định ưu tiên nguồn nào?
10. Vì sao cấu hình của một Feign client class bị Spring component-scan toàn cục có thể tác động các client khác?
11. `FeignBlockingLoadBalancerClient` có tự mở TCP socket không, hay ủy quyền cho HTTP engine?
12. Khi `url` có giá trị tường minh, hành vi LoadBalancer theo service name thường thay đổi thế nào?
13. Làm sao kiểm chứng thực tế đang dùng Apache HttpClient 5 thay vì Feign default transport?
14. Vì sao tăng max connections per route có thể làm 429/503 nặng hơn?
15. `Retryer.NEVER_RETRY` trong Spring Cloud OpenFeign khác default retry của Feign lõi ở điểm nào?
16. Có thể suy ra một `RetryableException` là POST chưa được server xử lý không?
17. Khi HTTP client bị timeout nhưng server đã commit reservation, cần idempotency hoặc đối soát ra sao?
18. Tại sao `connectTimeout = 800 ms` và `readTimeout = 2000 ms` không đủ bảo đảm deadline nghiệp vụ 2,5 giây?
19. Bật Feign HTTP/2 transport có chắc mọi request chạy HTTP/2 không?
20. Trong ứng dụng WebFlux, vì sao gọi Feign trực tiếp trên event loop gây hại dù Feign bên dưới có connection pool?
21. Mock Feign interface trong unit test có chứng minh timeout socket/pool thật không?
22. Vì sao cần test “server accept xong nhưng không gửi headers” riêng với “không thiết lập được TCP”?
23. Khi một client dùng HTTP 200 nhưng JSON sai schema, nên phân loại đây là read timeout hay lỗi decoder?
24. Cần đo các metrics nào để biết việc tăng pool thật sự cải thiện SLA, thay vì chỉ đổi loại lỗi?

## 19. Tài liệu tham khảo chính thức

- [Spring Cloud OpenFeign — Features](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): named clients, `@FeignClient`, `Request.Options`, load balancer, Apache HC5, Retryer, Micrometer và chính sách URL.
- [Spring Cloud OpenFeign — Configuration Properties](https://docs.spring.io/spring-cloud-openfeign/reference/configprops.html): các key `spring.cloud.openfeign.client.config.*` và `spring.cloud.openfeign.httpclient.*`, đơn vị/giá trị mặc định theo release.
- [Spring Cloud OpenFeign 4.3 — Configuration Properties](https://docs.spring.io/spring-cloud-openfeign/reference/4.3/configprops.html): tham khảo khi duy trì dự án nhánh 4.x, bao gồm một số property có thể khác 5.x.
- [OpenFeign — dự án và mã nguồn](https://github.com/OpenFeign/feign): `feign.Client`, `Request.Options`, `FeignException`, `Retryer` và adapters theo phiên bản.
- [Apache HttpComponents Client 5](https://hc.apache.org/httpcomponents-client-5.6.x/): connection manager, request/connection/socket timeout, pooling và lifecycle.
- [Spring Cloud LoadBalancer — Reference](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html): chọn instance và các wrapper/chiến lược load balancing.
- [Spring HTTP Service Clients — Reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface): hướng đi khác cho declarative HTTP client với stack synchronous/reactive.

**Tóm lại:** trong Spring Cloud OpenFeign, **`connectTimeout` và `readTimeout` là lựa chọn của Feign cho các pha khác nhau**, còn transport nền quyết định cách áp dụng, connection pool, DNS/TCP/TLS, proxy, socket và khả năng HTTP/2. Với Apache HC5, thời gian **chờ lấy connection** là một ngân sách riêng dễ bị bỏ qua. Một HTTP client đáng tin cậy phải kết hợp cấu hình theo named client, transport được xác minh, deadline tổng thể, giới hạn in-flight, retry/idempotency an toàn và kiểm thử tình huống mạng bất thường. Không dùng bất kỳ timeout đơn lẻ nào làm lời hứa về SLA hay tính đúng đắn nghiệp vụ.
