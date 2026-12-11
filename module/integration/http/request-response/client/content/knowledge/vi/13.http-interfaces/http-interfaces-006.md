# Tách interface nghiệp vụ tích hợp khỏi cấu hình transport

## 1. Bối cảnh: khi code nghiệp vụ biết quá nhiều về HTTP

Giả sử hệ thống Đặt hàng cần kiểm tra tồn kho trước khi xác nhận đơn. Một cách triển khai nhanh là để service nghiệp vụ trực tiếp tạo `RestClient`, ghép URL, gắn Bearer token, gọi `retrieve()`, bắt `404` và xử lý timeout ngay trong phương thức `placeOrder()`. Cách này có thể chạy được, nhưng khi thay địa chỉ upstream, đổi cơ chế xác thực hoặc chuyển từ HTTP client đồng bộ sang reactive, nhiều lớp nghiệp vụ phải sửa theo.

Ví dụ mô hình bị kết dính:

```java
// Anti-pattern: nghiệp vụ, endpoint, transport và HTTP status trộn lẫn.
public boolean canPlaceOrder(String sku) {
    RestClient client = RestClient.create(
            "https://inventory.example.com");
    StockDto stock = client.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .body(StockDto.class);
    return stock != null && stock.available() > 0;
}
```

Đoạn mã trên không cho biết ai quản lý connection pool, timeout, authentication hay retry; khi nhận `404` nó có thể ném exception trước khi trả giá trị, trái với kỳ vọng “không còn hàng”. Cũng không thể kiểm thử logic nghiệp vụ đơn giản nếu mọi lần gọi đều đi qua mạng.

Spring cung cấp **HTTP Interface** (*declarative HTTP client*) để định nghĩa API bên ngoài dưới dạng **Java interface có annotation** và để Spring tạo proxy gọi HTTP. Tuy nhiên, để tách biệt thật sự, nên phân biệt **hai interface có mục đích khác nhau**:

1. **Cổng nghiệp vụ (domain/application port):** mô tả ứng dụng cần năng lực gì, bằng ngôn ngữ miền nghiệp vụ.
2. **HTTP interface:** mô tả hợp đồng giao tiếp HTTP của upstream: method, path, query, headers, request body và response DTO.

Thêm một tầng nữa là **transport**: HTTP client, proxy, TLS, timeout, connection pool, codec, authentication và policies kết nối.

Bài học thuộc chương **HTTP Interface** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, hướng tới thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, headers, phương thức và phản hồi; xác thực; timeout, retry, quản lý kết nối; thực hành JDK HttpClient và Spring RestClient/WebClient; quan sát và kiểm thử bất thường mạng.

Sau bài học, bạn sẽ:

- Phân biệt rõ **domain port**, **HTTP interface**, **adapter** và **transport configuration**.
- Sử dụng `@HttpExchange`, `@GetExchange`, `@PostExchange` cùng các annotation tham số.
- Tạo HTTP proxy bằng `HttpServiceProxyFactory` với `RestClientAdapter` hoặc `WebClientAdapter`.
- Thiết kế cách ánh xạ DTO, status, timeout, auth và lỗi transport mà không làm nhiễm bẩn domain model.
- Thay transport, cấu hình kết nối hoặc API upstream mà không phải sửa service nghiệp vụ.
- Kiểm thử nghiệp vụ bằng fake port, kiểm thử HTTP interface bằng mock response và kiểm thử network transport bằng server thật.

> **Phạm vi phiên bản:** Các ví dụ tập trung vào Spring Framework **6.1+**, Java **17+**, Spring WebFlux/Reactor khi dùng `WebClient`. Tên builder/adapter và một số API mở rộng có thể thay đổi giữa các dòng Spring; cần kiểm tra đúng dependency được dự án khóa. `@HttpExchange` và HTTP service proxies không phải tính năng tự động của mọi HTTP client Java.

## 2. Ba ranh giới kiến trúc cần nhìn thấy

```mermaid
flowchart LR
    A["OrderService\nnghiệp vụ"] --> P["StockGateway\napplication port"]
    P --> B["InventoryGatewayAdapter\nánh xạ domain / lỗi"]
    B --> I["InventoryHttpApi\n@HttpExchange contract"]
    I --> F["HttpServiceProxyFactory\nproxy runtime"]
    F --> T["RestClient / WebClient\nHTTP transport"]
    T --> X["DNS, TLS, proxy, gateway,\nInventory API"]
```

| Ranh giới | Phụ thuộc nên thấy | Không nên chứa |
| --- | --- | --- |
| **Application/domain port** | SKU, tồn kho, đối tượng nghiệp vụ, trường hợp không tìm thấy | `RestClient`, `Mono` nếu domain không reactive, `HttpStatusCode`, URL, header |
| **Adapter tích hợp** | Port nghiệp vụ và HTTP interface; quy tắc chuyển đổi dữ liệu/lỗi | Tự tạo HTTP client/connection pool ở mỗi lời gọi |
| **HTTP interface** | Method, URI template, query/path/header/body, kiểu response thuộc contract upstream | Quy tắc quyết định đặt hàng, vòng đời TLS/connection pool |
| **Proxy factory + transport** | Cách thực hiện HTTP, timeout, proxy, SSL, codecs, interceptors, observability | Quy tắc “thiếu SKU” hay “được phép xác nhận đơn” của miền nghiệp vụ |

**Lợi ích không chỉ là ít dòng code.** Kiến trúc này cho phép thay cơ chế kết nối mà giữ nguyên contract HTTP, hoặc thay contract HTTP của nhà cung cấp trong adapter mà giữ nguyên service nghiệp vụ.

### 2.1. Hai loại interface, hai loại ổn định

`StockGateway` thuộc ứng dụng, được đặt tên theo nhu cầu của hệ thống: “tìm tình trạng tồn kho của SKU”. `InventoryHttpApi` thuộc integration, phản ánh API bên ngoài: “GET `/v1/stocks/{sku}`”. Nếu upstream đổi từ JSON `{"available":3}` thành wrapper `{"data":...}`, chỉ adapter/HTTP DTO nên bị ảnh hưởng, không phải tất cả lớp đặt hàng.

**HTTP interface không tự động thay thế domain port.** Nếu cho `OrderService` phụ thuộc trực tiếp vào `InventoryHttpApi` và dùng kiểu `StockWire` từ nhà cung cấp, ứng dụng vẫn phụ thuộc vào chi tiết tích hợp dù không còn tự gọi `RestClient`.

## 3. HTTP Interface trong Spring là gì?

Một HTTP service interface là Java interface có annotation **`@HttpExchange`** ở cấp type hoặc method và các annotation chuyên cho phương thức:

| Annotation | Vai trò |
| --- | --- |
| `@HttpExchange` | Khai báo URL prefix, method, `accept` hoặc `contentType` chung/theo method |
| `@GetExchange` | HTTP GET tới path cụ thể |
| `@PostExchange` | HTTP POST, thường có request body |
| `@PutExchange` | HTTP PUT |
| `@PatchExchange` | HTTP PATCH |
| `@DeleteExchange` | HTTP DELETE |
| `@PathVariable` | Điền biến trong URI template |
| `@RequestParam` | Tham số query/form phù hợp với hợp đồng và adapter |
| `@RequestHeader` | Header hoặc giá trị header của request |
| `@RequestBody` | Request body được serializer xử lý |
| `@RequestPart` | Phần của multipart request theo contract |

Thư viện tạo proxy runtime thực thi method của interface thông qua một **HTTP client adapter** được cấu hình từ `RestClient` hoặc `WebClient`. Từ phía caller, việc gọi `httpApi.getStock("SKU-42")` có cảm giác như gọi một phương thức Java thông thường, nhưng bên dưới nó vẫn là **lời gọi mạng có thể chậm/thất bại**.

### 3.1. Interface là contract, không phải nơi tạo kết nối

```java
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.bind.annotation.PathVariable;

@HttpExchange(url = "/v1", accept = "application/json")
public interface InventoryHttpApi {

    @GetExchange("/stocks/{sku}")
    StockWire getStock(@PathVariable("sku") String sku);
}
```

`StockWire` là DTO đại diện JSON do API bên ngoài trả; sẽ được định nghĩa ngay sau đây. Interface này **không có hostname, pool size, truststore, connect timeout hay Bearer token cố định**. Những thứ đó thuộc cấu hình transport/adapter.

Nếu API khác công bố cùng path nhưng khác base URL, một interface có thể được dùng để tạo một proxy khác. Tuy nhiên, **đừng gọi chung một interface cho hai upstream có contract khác nhau chỉ vì đường dẫn trông giống nhau**; version và ngữ nghĩa lỗi cũng là phần của hợp đồng.

## 4. Tách domain model khỏi wire DTO

Ví dụ upstream trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "stock-42-v3"

{"sku":"SKU-42","available":7}
```

HTTP DTO có thể đơn giản là:

```java
// Thuộc package integration.inventory.http
public record StockWire(String sku, int available) {}
```

Trong domain/application:

```java
// Thuộc package application.inventory
public record StockAvailability(String sku, int quantity) {
    public StockAvailability {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU không hợp lệ");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException(
                    "Số lượng tồn kho không thể âm");
        }
    }
}
```

Tách kiểu có vẻ tốn thêm vài dòng, nhưng giải quyết các vấn đề thực:

- Upstream có thể đổi `available` thành `inStockQuantity` mà domain vẫn dùng `quantity`.
- JSON có thể chứa nhiều field hạ tầng không liên quan quy tắc nghiệp vụ.
- Lỗi giải mã/field trống cần được phát hiện tại **ranh giới tích hợp**.
- Domain không nên phải import package Spring HTTP chỉ để biểu diễn trạng thái tồn kho.
- Khi cần chuyển nhà cung cấp Inventory, port nghiệp vụ vẫn giữ contract của ứng dụng.

**Không suy luận rằng chỉ cần decode JSON thành record là dữ liệu đã đúng.** Record có thể nhận `available = -3` hay `sku = null`; adapter/domain phải validate theo contract và quy tắc miền trước khi công bố kết quả.

## 5. Định nghĩa cổng nghiệp vụ độc lập transport

`StockGateway` nên được đặt theo ngôn ngữ ứng dụng:

```java
import java.util.Optional;

public interface StockGateway {
    Optional<StockAvailability> findBySku(String sku);
}
```

Tại sao trả `Optional`? Trong ví dụ **hợp đồng nghiệp vụ** quy định SKU không tồn tại là tình huống có thể dự đoán và được biểu diễn bằng `Optional.empty()`. Không phải API nào cũng nên ánh xạ `404` thành Optional; nếu `404` là lỗi cấu hình route hoặc upstream có hợp đồng khác, phải xử lý theo đúng contract.

Trong domain service:

```java
public final class OrderService {
    private final StockGateway stockGateway;

    public OrderService(StockGateway stockGateway) {
        this.stockGateway = stockGateway;
    }

    public boolean canReserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng không hợp lệ");
        }
        return stockGateway.findBySku(sku)
                .map(stock -> stock.quantity() >= quantity)
                .orElse(false);
    }
}
```

`OrderService` không biết RestClient, WebClient, HTTP path, status, proxy, TLS hay token. Nó chỉ biết **năng lực cần dùng**. Đây là ranh giới giúp unit test cực kỳ nhanh mà không cần mở TCP socket.

### 5.1. Đừng ép domain thành reactive nếu chưa có chủ trương kiến trúc

Nếu cả application layer là đồng bộ, có thể giữ port `Optional<StockAvailability>` và triển khai bằng `RestClient`. Nếu hệ thống là end-to-end reactive, một port riêng với `Mono<...>` có thể hợp lý **nếu Reactor là lựa chọn kiến trúc đã chấp nhận**; nhưng không nên vô tình đưa `Mono` vào domain chỉ vì bên dưới đang dùng WebClient.

**Thay transport từ blocking sang reactive có thể là thay đổi mô hình lập trình**, không chỉ đổi một dòng cấu hình. Cần phân biệt việc thay **HTTP engine** với việc thay **kiểu kết quả và threading của toàn stack**.

## 6. Ví dụ khai báo đầy đủ HTTP interface

Một API Tồn kho giả định có cả tra cứu và giữ hàng:

```http
GET /v1/stocks/SKU-42 HTTP/1.1
Accept: application/json

POST /v1/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-842

{"sku":"SKU-42","quantity":2}
```

Định nghĩa interface:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(url = "/v1", accept = "application/json")
public interface InventoryHttpApi {

    @GetExchange("/stocks/{sku}")
    StockWire getStock(@PathVariable("sku") String sku);

    @PostExchange(
            url = "/reservations",
            contentType = "application/json")
    ResponseEntity<ReservationWire> reserve(
            @RequestBody ReservationWireRequest body,
            @RequestHeader("Idempotency-Key") String idempotencyKey);
}

record StockWire(String sku, int available) {}
record ReservationWireRequest(String sku, int quantity) {}
record ReservationWire(String reservationId, String status) {}
```

**Chú ý:** Các record ở đây là DTO theo contract minh họa, không phải domain entities. `ResponseEntity<ReservationWire>` cho phép adapter thấy status và headers như `Location` khi trả `201 Created`; HTTP error 4xx/5xx vẫn có thể trở thành exception theo chính sách của client adapter.

Không cần truyền `RestClient` vào `InventoryHttpApi`. Interface chỉ có annotation và kiểu dữ liệu. Spring tạo implementation proxy khi khởi tạo application.

### 6.1. Path variable và query parameter

Ví dụ list endpoint phân trang:

```java
import java.util.List;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;

// Một method được bổ sung vào cùng @HttpExchange interface:
@GetExchange("/stocks")
List<StockWire> listStocks(
        @RequestParam("warehouse") String warehouse,
        @RequestParam("page") int page);
```

Đây là **đoạn method** để đặt bên trong một HTTP interface, không phải chương trình Java độc lập. Spring resolver xử lý query và URI template thay vì người viết ghép `"?warehouse=" + input` thủ công. Dù vậy, phải xác thực input và chính sách URL ở ranh giới ứng dụng; không đưa URL/host tùy ý từ người dùng vào client đã gắn credential.

## 7. Tạo proxy đồng bộ bằng RestClientAdapter

Với service đồng bộ, `RestClient` làm transport phù hợp. Spring tạo proxy qua `HttpServiceProxyFactory`:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

HttpClient jdkClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdkClient);
requestFactory.setReadTimeout(Duration.ofSeconds(4));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(requestFactory)
        .build();

HttpServiceProxyFactory proxyFactory =
        HttpServiceProxyFactory.builderFor(
                RestClientAdapter.create(restClient))
                .build();

InventoryHttpApi inventoryApi =
        proxyFactory.createClient(InventoryHttpApi.class);

StockWire result = inventoryApi.getStock("SKU-42");
```

Đoạn minh họa này có thể gọi mạng thật nếu chạy `getStock(...)`, nhưng hostname `example.com` là địa chỉ ví dụ, không phải dịch vụ đang sẵn sàng. Các điểm đáng lưu ý:

1. **Base URL** nằm trong `RestClient`, không gắn cứng hostname vào `@GetExchange`.
2. **Connect timeout, redirect policy và request factory** nằm tại transport.
3. `HttpServiceProxyFactory` tạo implementation cho interface; người viết không phải viết code gọi `retrieve()` ở mỗi method.
4. `getStock(...)` là **lời gọi đồng bộ**, có thể chặn thread, có thể ném exception HTTP/transport.
5. `JdkClientHttpRequestFactory` có tính năng/config theo phiên bản Spring; đoạn code đặt timeout ở factory theo API Spring Framework 6.1+ tương thích.
6. Interface không tự tạo connection pool: chính **HTTP client bên dưới** sở hữu reuse, DNS, TLS và các policy kết nối.

### 7.1. Cấu hình timeout đúng phạm vi

`connectTimeout` không đồng nghĩa deadline cho toàn operation. Thời gian có thể còn nằm ở DNS, proxy, TLS, chờ response, đọc body, retry và business orchestration. Nếu một hệ thống có API gateway hoặc service mesh, mỗi hop cũng có timeout riêng.

**Không “chữa lỗi timeout” bằng cách thêm `@GetExchange` hoặc đổi return type**; phải xác định timeout xảy ra tại chặng nào và sửa cấu hình transport/hạ tầng tương ứng.

## 8. Tách transport thành cấu hình ứng dụng

Một ứng dụng nên tạo HTTP client/proxy ở một nơi cấu hình, không tạo mới trong mỗi request nghiệp vụ. Ví dụ Spring Configuration:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class InventoryHttpConfiguration {

    @Bean
    InventoryHttpApi inventoryHttpApi() {
        HttpClient jdk = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        JdkClientHttpRequestFactory transport =
                new JdkClientHttpRequestFactory(jdk);
        transport.setReadTimeout(Duration.ofSeconds(4));

        RestClient client = RestClient.builder()
                .baseUrl("https://inventory.example.com")
                .requestFactory(transport)
                .build();

        return HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(client))
                .build()
                .createClient(InventoryHttpApi.class);
    }

    @Bean
    StockGateway stockGateway(InventoryHttpApi httpApi) {
        return new InventoryGatewayAdapter(httpApi);
    }
}
```

Để dễ tập trung, URL và timeout được minh họa trực tiếp. Trong môi trường thực tế, đưa chúng vào **cấu hình được quản lý và validate** (ví dụ properties theo environment) thay vì hard-code. Không cho đầu vào HTTP từ người dùng tự thay host URL có quyền truy cập token; chỉ cho phép đích đã cấu hình/tin cậy.

`InventoryGatewayAdapter` sẽ được định nghĩa ở phần tiếp theo. Bean `InventoryHttpApi` và transport nên được **tái sử dụng**; không lặp lại `HttpServiceProxyFactory.builderFor(...)` cho mỗi nghiệp vụ.

## 9. Adapter ánh xạ HTTP DTO và HTTP error sang domain port

HTTP interface diễn tả contract upstream, adapter nhận trách nhiệm **chuyển đổi** từ contract này sang kết quả ứng dụng:

```java
import java.util.Optional;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class InventoryGatewayAdapter implements StockGateway {

    private final InventoryHttpApi httpApi;

    public InventoryGatewayAdapter(InventoryHttpApi httpApi) {
        this.httpApi = httpApi;
    }

    @Override
    public Optional<StockAvailability> findBySku(String sku) {
        try {
            StockWire wire = httpApi.getStock(sku);
            if (wire == null || wire.sku() == null
                    || wire.sku().isBlank() || wire.available() < 0) {
                throw new InventoryContractException(
                        "Upstream trả Stock không hợp lệ");
            }

            if (!sku.equals(wire.sku())) {
                throw new InventoryContractException(
                        "SKU response không khớp SKU request");
            }
            return Optional.of(
                    new StockAvailability(wire.sku(), wire.available()));

        } catch (HttpClientErrorException.NotFound notFound) {
            // Chỉ đúng khi 404 nghĩa là SKU không tồn tại theo contract.
            return Optional.empty();

        } catch (RestClientResponseException httpError) {
            // 401/403/429/5xx không tự biến thành "hết hàng".
            throw new InventoryDependencyException(
                    "Inventory HTTP " + httpError.getStatusCode().value(),
                    httpError);

        } catch (ResourceAccessException networkError) {
            throw new InventoryDependencyException(
                    "Không giao tiếp được với Inventory API", networkError);
        }
    }
}

class InventoryContractException extends RuntimeException {
    InventoryContractException(String message) { super(message); }
}

class InventoryDependencyException extends RuntimeException {
    InventoryDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Ví dụ dựa trên **chính sách xử lý status mặc định của RestClient**; nếu có status handler tùy biến, cách ném exception có thể khác. Cần kiểm thử contract thực tế thay vì giả định mọi 404 đến từ API nghiệp vụ (404 do gateway route sai là tình huống khác).

**Điểm chính:**

- Port trả `Optional<StockAvailability>`, không trả `RestClientResponseException` hoặc `ResponseEntity<StockWire>`.
- `404` có thể được ánh xạ thành `Optional.empty()` **chỉ khi API định nghĩa như vậy**.
- `429`, `503` và lỗi mạng được báo là **upstream unavailable/dependency failure**, không tự coi là thiếu tồn kho.
- `200` nhưng JSON sai field hoặc thiếu SKU trở thành **contract error**.
- Không log `Authorization`, `Cookie` hay error body nhạy cảm trong exception.

### 9.1. Khi upstream trả 204 hoặc 202

Nếu API định nghĩa `204 No Content` là một kết quả hợp lệ, HTTP interface/adapter phải thể hiện rõ **không có body**; không tự ép `204` thành `StockWire`. Nếu API trả `202 Accepted` cho tác vụ async, adapter nên trả loại kết quả như `PendingReservation` và theo dõi job theo contract, không giả định đã giữ hàng thành công.

**Một interface return type không thể thay thế hợp đồng status.** Nếu endpoint có nhiều nhánh response phức tạp, chọn `ResponseEntity<T>` hoặc đọc response thô ở adapter/client phù hợp rồi ánh xạ thành các variant domain.

## 10. Nhận ResponseEntity khi cần status và headers

Một HTTP interface có thể biểu diễn rằng caller cần metadata HTTP:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;

// Method đặt trong InventoryHttpApi:
@GetExchange("/stocks/{sku}")
ResponseEntity<StockWire> getStockWithMetadata(
        @PathVariable("sku") String sku);
```

Adapter có thể dùng:

```java
ResponseEntity<StockWire> result =
        httpApi.getStockWithMetadata("SKU-42");

int status = result.getStatusCode().value();
String etag = result.getHeaders().getETag();
StockWire body = result.getBody();
```

Đây là hai **đoạn code minh họa**, không phải class chạy độc lập. `ResponseEntity` giữ metadata của response đã được xử lý bình thường; **nó không tự vô hiệu hóa status handler mặc định**. Với 4xx/5xx, cần chính sách lỗi của client adapter.

Sử dụng `ResponseEntity` khi metadata có ý nghĩa: `ETag` cho caching/conditional requests, `Location` cho `201 Created`, `Retry-After` để quyết định retry hoặc `Content-Range` cho tải theo vùng. Nếu nghiệp vụ không cần chúng, không đưa HTTP response type xuyên suốt domain chỉ để tiện debug.

## 11. Không gắn transport details vào annotation interface

HTTP interface nên chứa **contract**, không chứa những quyết định chỉ có ở một môi trường triển khai.

| Thuộc contract, đặt trong HTTP interface | Thuộc transport/configuration, đặt ngoài interface |
| --- | --- |
| HTTP method: GET, POST, DELETE | Connect/read/response timeout |
| Path `/v1/stocks/{sku}` | Hostname/port riêng cho dev, staging, production |
| Query `warehouse=HCM`, `page=2` | Proxy host, bypass proxy, proxy authentication |
| `Accept: application/json`, request content type | TLS truststore, client certificate/mTLS, DNS |
| Tham số `Idempotency-Key` nếu API đòi | Connection pooling, idle eviction, socket tuning |
| Kiểu JSON request/response theo wire contract | Reactor Netty vs JDK vs Apache HttpClient 5 |
| Ngữ nghĩa `404`/`202`/`429` theo tài liệu API | Thread/executor, logging, tracing, metrics |

**Cẩn thận:** một số header có thể vừa nằm trong contract vừa liên quan policy hạ tầng, ví dụ Bearer `Authorization` hoặc correlation ID. Interface có thể khai báo một header parameter nếu caller phải cung cấp giá trị theo API; nhưng **cơ chế sinh/làm mới credential** nên ở một provider/interceptor có lifecycle, không hard-code token trong annotation.

Không đặt một địa chỉ backend cố định trong `@HttpExchange(url="https://...")` nếu mục tiêu là đổi môi trường bằng cấu hình. Sử dụng relative path và base URL ở client giúp tách môi trường.

## 12. So sánh RestClientAdapter và WebClientAdapter

`HttpServiceProxyFactory` có thể tạo proxy dựa trên nhiều client adapter. Hai lựa chọn Spring thông dụng:

| Tiêu chí | `RestClientAdapter` | `WebClientAdapter` |
| --- | --- | --- |
| HTTP client nền | Spring `RestClient` đồng bộ | Spring `WebClient` reactive |
| Return type tự nhiên | DTO, `ResponseEntity<T>`, kiểu đồng bộ | `Mono<T>`, `Flux<T>` và các dạng reactive phù hợp |
| Cách thực thi | Caller có thể chờ HTTP I/O | Request thực thi khi có subscription của publisher |
| Backpressure/cancellation | Không có Reactive Streams như API trả về | Reactive Streams, hủy subscription và xử lý stream |
| Timeout/connection pool | Theo request factory: JDK, Apache, v.v. | Theo ClientHttpConnector, ví dụ Reactor Netty |
| Trường hợp phù hợp | MVC/application service đồng bộ | WebFlux pipeline non-blocking, streaming |

**Không thay `RestClientAdapter` bằng `WebClientAdapter` rồi kỳ vọng interface có return type đồng bộ tự động trở thành non-blocking.** Hình dạng phương thức, thread model và khả năng của adapter phải phù hợp; một số loại return chỉ được hỗ trợ bởi adapter tương ứng.

### 12.1. Một HTTP interface reactive riêng

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1", accept = "application/json")
public interface ReactiveInventoryHttpApi {

    @GetExchange("/stocks/{sku}")
    Mono<StockWire> getStock(@PathVariable("sku") String sku);
}
```

Tạo proxy bằng `WebClientAdapter`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

ReactiveInventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build()
        .createClient(ReactiveInventoryHttpApi.class);

Mono<StockWire> result = api.getStock("SKU-42");
```

Với publisher WebClient thông thường, **lời gọi HTTP bắt đầu khi có subscription**, không phải khi chỉ tạo biến `result`. `Mono<StockWire>` là một phần của reactive contract; không gọi `block()` trên WebFlux event loop để ép trở lại đồng bộ.

### 12.2. Port reactive có thể là một lựa chọn riêng

```java
public interface ReactiveStockGateway {
    Mono<StockAvailability> findBySku(String sku);
}
```

Nếu kiến trúc đã chọn reactive từ controller tới repository, port này có thể phù hợp. Khi unit test, dùng `StepVerifier` hoặc test publisher. Nếu domain thuần và không muốn phụ thuộc Reactor, có thể dùng abstraction khác ở ranh giới phù hợp. Không có một kiểu port áp dụng đúng cho mọi ứng dụng.

## 13. Cấu hình transport WebClient theo hệ thống thực tế

Với `WebClient` và Reactor Netty, timeout được cấu hình ở **HTTP connector**, không ở `@GetExchange`:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(4));

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

Với mạng thật còn cần cân nhắc connection pool, TLS, idle timeout, DNS, proxy CONNECT, service mesh và deadline tổng. `responseTimeout` của Reactor Netty không phải deadline nghiệp vụ cho mọi lời gọi nối tiếp hoặc một stream vô hạn.

**Reactive không đồng nghĩa miễn phí:** nếu adapter tạo `flatMap` fan-out không giới hạn, hàng trăm HTTP request vẫn tiêu thụ socket, buffer, CPU và quota upstream. Thiết kế concurrency limit, rate limit và retry budget ở cấp application/connector.

## 14. Cấu hình Apache HttpClient 5 mà không đổi HTTP interface

Nếu ứng dụng đồng bộ cần pool và giới hạn số connection theo route, có thể thay request factory từ JDK sang Apache HttpClient 5 mà **không sửa `InventoryHttpApi`**:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

ConnectionConfig connectionConfig = ConnectionConfig.custom()
        .setConnectTimeout(Timeout.ofSeconds(2))
        .build();

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(4))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apacheClient))
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(client))
        .build()
        .createClient(InventoryHttpApi.class);
```

Trong ví dụ, `HttpServiceProxyFactory`, `RestClientAdapter` và `InventoryHttpApi` đã được giải thích ở các phần trước. Dùng Apache HttpClient 5.x tương thích với Spring Framework 6.x và giữ đúng các import `org.apache.hc.client5...`; không trộn package Apache HttpClient 4.x.

**Sự tách biệt thể hiện rõ:** những annotation `@GetExchange`, path, return DTO và mã xử lý nghiệp vụ **không đổi** khi thay JDK request factory bằng Apache pooling transport.

Các tài nguyên `apacheClient` và `manager` phải được quản lý theo lifecycle ứng dụng (Spring bean/shutdown); không close sau mỗi method call. `maxConnTotal` là giới hạn tổng connection, `maxConnPerRoute` là giới hạn theo route, không phải request/giây.

## 15. Auth và correlation ID: xử lý ở đúng ranh giới

HTTP interface có thể nhận `@RequestHeader("Authorization")`, nhưng không nên bắt service nghiệp vụ **tạo Bearer token** chỉ để gọi tồn kho. Một chính sách machine-to-machine có thể được đặt ở transport:

```java
import org.springframework.web.client.RestClient;

// tokenProvider là service quản lý credential/refresh thực tế.
RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestInterceptor((request, body, execution) -> {
            String token = tokenProvider.currentServiceToken();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        })
        .build();
```

`tokenProvider` chỉ là ví dụ một dependency được inject, không phải API mặc định của Spring. Hệ thống thật cần làm rõ:

- Credential là **service token** hay **on-behalf-of-user token**?
- Token có expiry, refresh, thread-safety và context riêng cho từng caller không?
- Host/path có nằm trong danh sách đích được phép nhận credential không?
- Redirect có thể gửi credential đến host khác không?
- `Authorization` và `Proxy-Authorization` có được quản lý tách biệt không?

`X-Request-ID`, `traceparent` hoặc thông tin tracing cũng nên được gắn tại một lớp quan sát thống nhất. Không buộc mọi phương thức nghiệp vụ truyền một chuỗi request ID nếu phần tracing có thể quản lý context phù hợp.

**Không hard-code Bearer token trong annotation, không lưu token người dùng trong field mutable của singleton interceptor và không log credential.**

## 16. Timeout và retry không nằm trong @HttpExchange

Một lời gọi `httpApi.getStock("SKU-42")` có thể thất bại ở nhiều chặng:

```mermaid
flowchart TD
    A["HTTP Interface proxy"] --> B["Transport / connection pool"]
    B --> C["DNS / TCP / TLS / proxy"]
    C --> D["API Gateway / service mesh"]
    D --> E["Inventory Service"]
    B -.-> F["Pool lease timeout"]
    C -.-> G["Connect / TLS failure"]
    D -.-> H["502 / 503 / 504"]
    E -.-> I["404 / 429 / 5xx hoặc body lỗi"]
```

| Lỗi thấy ở adapter | Nguồn có thể | Cách phân loại |
| --- | --- | --- |
| `404 Not Found` | Dịch vụ không có SKU, hoặc route sai ở gateway | Xác minh contract và nguồn phát sinh trước khi ánh xạ thành Optional |
| `401` / `403` | Credential/quyền ở gateway hoặc service | Không đổi thành “không tồn kho”; kiểm tra auth policy |
| `429` + `Retry-After` | Rate limit của API/gateway | Giới hạn retry theo ngân sách, không thử lại vô hạn |
| `503 Service Unavailable` | Gateway, mesh hoặc upstream | Có HTTP response; xem trace/health và khả năng retry |
| `504 Gateway Timeout` | Upstream timeout tại gateway | Không phải connect/read timeout cục bộ mặc định |
| DNS/TCP/TLS/connect timeout | Transport/network | Không có HTTP status hoàn chỉnh |
| `200` + dữ liệu sai schema | Decoder/contract/upstream data | Không coi thành công nghiệp vụ |

**Annotation interface không mang thông tin “retry an toàn” của thao tác.** `GET` kiểm tra tồn kho có thể retry theo chính sách; `POST` tạo reservation có side effect phải có idempotency key, deadline, số attempt và quy tắc đối soát.

### 16.1. Retry ở nhiều tầng

Nếu ứng dụng retry 3 lần, gateway retry 2 lần và mesh retry 2 lần cho mỗi attempt, trong trường hợp xấu có thể có tới **12 upstream attempts** cho một thao tác. Đây là ví dụ về **retry amplification**. Không triển khai retry chỉ ở interceptor mà quên retry của gateway/mesh. Port nghiệp vụ có thể biết thao tác cần idempotency, nhưng transport/retry policy phải được phối hợp giữa các lớp.

## 17. Idempotency của POST ở HTTP interface

Ví dụ POST đặt giữ hàng:

```java
@PostExchange(url = "/reservations", contentType = "application/json")
ResponseEntity<ReservationWire> reserve(
        @RequestBody ReservationWireRequest body,
        @RequestHeader("Idempotency-Key") String idempotencyKey);
```

Giữ `Idempotency-Key` là một **tham số của HTTP contract** hợp lý nếu upstream yêu cầu header này và adapter quản lý vòng đời của một thao tác ghi. Tuy nhiên:

1. Cùng một logical operation được retry thì phải dùng **cùng key**, theo hợp đồng của server.
2. Một operation mới phải nhận key mới đúng phạm vi.
3. Header này chỉ có tác dụng nếu **server thực thi semantics idempotency**; không có bảo đảm chung từ HTTP client.
4. Timeout hoặc `Call.cancel()` không chứng minh request chưa đến server/không có side effect.
5. Khi kết quả không rõ, có thể cần **API tra cứu reservation**, webhook hoặc quy trình đối soát, không lập tức gửi lại.

Không đặt `UUID.randomUUID()` bên trong một HTTP interceptor được gọi lại cho **mỗi attempt** nếu như vậy khiến cùng một giao dịch mất khóa idempotency cũ. Key nên thuộc trạng thái của **logical business operation**.

## 18. Giữ kiểu generic và metadata khi API phát triển

Một HTTP interface có thể khai báo response là collection hoặc wrapper generic:

```java
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.web.service.annotation.GetExchange;

// Các method đặt trong @HttpExchange interface:
@GetExchange("/stocks")
List<StockWire> listStocks();

@GetExchange("/stocks/page")
ResponseEntity<StockPageWire> getPage();

record StockPageWire(
        List<StockWire> items,
        String nextCursor) {}
```

Phần code trên mang tính minh họa **chữ ký method + DTO**; không đặt khai báo `record` trực tiếp giữa các method trong Java interface ở project thật nếu không chủ định khai báo nested type và cấu trúc chính xác. Thường đặt DTO thành type riêng trong package integration.

Với response dạng `ApiEnvelope<List<StockWire>>`, kiểu return phải thể hiện generic đầy đủ; converter của Spring sẽ cần thông tin type để decode chính xác. Không dùng `List.class` rồi ép các `LinkedHashMap` thành `StockWire`.

**Phân trang không tự biến thành streaming.** `getPage()` chỉ nhận một trang; adapter muốn duyệt cursor phải gửi request mới có giới hạn số trang, timeout và dừng đúng contract. HTTP interface chỉ mô tả **một request/response**, không tự xây workflow nhiều trang.

## 19. Kiểm thử domain bằng fake port, không cần mạng

Lợi ích đầu tiên của tách lớp là test logic Đặt hàng mà **không phụ thuộc status HTTP**. Ví dụ:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class OrderServiceTest {

    @Test
    void allowsOrderWhenStockIsEnough() {
        StockGateway fakeGateway = sku ->
                Optional.of(new StockAvailability(sku, 5));
        OrderService orderService = new OrderService(fakeGateway);

        assertTrue(orderService.canReserve("SKU-42", 2));
        assertFalse(orderService.canReserve("SKU-42", 6));
    }

    @Test
    void rejectsWhenSkuNotFound() {
        StockGateway fakeGateway = sku -> Optional.empty();
        OrderService orderService = new OrderService(fakeGateway);

        assertFalse(orderService.canReserve("MISSING", 1));
    }
}
```

Đây là **unit test của domain/application**, không cần `RestClient`, proxy factory, token, HTTP test server hay network. Nếu ngày mai Inventory chuyển từ REST sang gRPC hoặc nhà cung cấp khác, test này vẫn có giá trị vì contract của `StockGateway` không đổi.

**Không dùng network test thay cho unit test nghiệp vụ.** HTTP test có chi phí và độ bất định cao hơn; test thuần giữ thông tin lỗi của domain rõ hơn.

## 20. Kiểm thử HTTP interface bằng MockRestServiceServer

Đối với proxy đồng bộ `RestClientAdapter`, `MockRestServiceServer` của Spring Test cho phép kiểm tra việc annotation tạo **method, path, query/header và body** đúng, và cách JSON được decode:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryHttpApiTest {

    @Test
    void proxySendsGetToExpectedPathAndDecodesDto() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.com");

        MockRestServiceServer mockServer =
                MockRestServiceServer.bindTo(builder).build();

        InventoryHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(InventoryHttpApi.class);

        mockServer.expect(requestTo(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-42\",\"available\":7}",
                        MediaType.APPLICATION_JSON));

        StockWire wire = api.getStock("SKU-42");

        assertEquals("SKU-42", wire.sku());
        assertEquals(7, wire.available());
        mockServer.verify();
    }
}
```

Đây là ví dụ cho Spring Framework 6.1+ với Spring Test trên test classpath. `MockRestServiceServer` gắn vào `RestClient.Builder` **trước khi tạo proxy**; như vậy mock thực sự nhận request mà interface proxy thực hiện.

Kiểm thử tối thiểu khác:

- `@PathVariable` được encode đúng cho SKU có ký tự đặc biệt;
- `@RequestParam` sinh query đúng và không làm mất giá trị;
- `@RequestBody` có `Content-Type`, JSON và field đúng;
- `@RequestHeader("Idempotency-Key")` không bị bỏ sót khi POST;
- `ResponseEntity` giữ `Location`, `ETag` và body theo contract;
- `404`, `429`, `503` đi vào nhánh lỗi được mong đợi.

**Giới hạn:** MockRestServiceServer chủ yếu xác minh request/response ở tầng Spring. Nó **không chứng minh** connect timeout, DNS, TLS hoặc connection pool trên transport thật. Không xem test mock thành chứng cứ hạ tầng đã được cấu hình đúng.

## 21. Kiểm thử adapter: ánh xạ lỗi không làm rò HTTP vào domain

Để test `InventoryGatewayAdapter`, có thể thay `InventoryHttpApi` bằng một fake:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class InventoryGatewayAdapterTest {

    @Test
    void mapsRemoteWireDtoToDomain() {
        InventoryHttpApi fakeApi = new InventoryHttpApi() {
            @Override
            public StockWire getStock(String sku) {
                return new StockWire(sku, 4);
            }

            @Override
            public org.springframework.http.ResponseEntity<ReservationWire>
                    reserve(ReservationWireRequest request, String key) {
                throw new UnsupportedOperationException();
            }
        };

        StockGateway gateway = new InventoryGatewayAdapter(fakeApi);
        Optional<StockAvailability> found =
                gateway.findBySku("SKU-42");

        assertTrue(found.isPresent());
        assertEquals(4, found.orElseThrow().quantity());
    }
}
```

Nếu interface thực tế có thêm method `listStocks()` hoặc `getStockWithMetadata()` như những **đoạn mở rộng minh họa** ở trên, fake phải implement tương ứng; test này dùng đúng phiên bản interface cơ bản gồm `getStock` và `reserve` đã được định nghĩa ở mục 6.

Unit test adapter nên kiểm tra thêm:

1. `200` nhưng `wire == null` hoặc `available < 0` → lỗi contract.
2. `200` có SKU trả về khác request → lỗi contract.
3. `404` theo API contract → `Optional.empty()`.
4. `401/403/429/503` → lỗi dependency có phân loại, không trả hết hàng.
5. DNS/TLS/timeout → lỗi transport được đóng gói thích hợp.

Không cần khởi động Spring context cho mọi unit test của adapter; fake/stub giữ test nhanh. Với ngoại lệ HTTP, có thể dùng mock HTTP interface hoặc kết hợp test integration mock server khi cần xác minh exception thật do Spring phát sinh.

## 22. Test transport riêng bằng HTTP server thật và failure injection

Muốn kiểm chứng lớp network, cần HTTP test server/proxy có socket thật; có thể dùng MockWebServer, WireMock hoặc server kiểm thử tương đương theo dependency của dự án.

| Kịch bản | Lớp test | Điều cần xác minh |
| --- | --- | --- |
| Domain không phụ thuộc network | Fake `StockGateway` | Quy tắc đặt hàng đúng với các trạng thái tồn kho |
| HTTP annotation mapping | `MockRestServiceServer` | Method/path/query/header/body và generic DTO đúng |
| Adapter ánh xạ contract | Fake `InventoryHttpApi` hoặc mock response | 404/429/503/response sai thành đúng lỗi application |
| Connect timeout | Test network/proxy có kiểm soát | Không kết nối được → lỗi transport, không giả HTTP 500 |
| Response/read timeout | Server giữ im lặng sau khi nhận request | Lỗi timeout theo request factory |
| Body bị cắt | Server đóng kết nối giữa body | Không phát DTO thành công, tài nguyên được thu hồi |
| Pool lease timeout | Apache pool nhỏ, nhiều request giữ connection | Request chờ lease và bị giới hạn |
| TLS chứng chỉ sai | HTTPS test server với trust setup không hợp lệ | Bị từ chối an toàn, không tắt hostname verification |
| Gateway 504 | Proxy trả `504` trước deadline client | Phân biệt HTTP response do gateway sinh với timeout client |
| POST đã xử lý nhưng mất response | Server ghi side effect rồi reset | Không tự retry sinh giao dịch trùng, có idempotency |
| Thay JDK ↔ Apache transport | Cùng HTTP interface + test contract | Contract HTTP không đổi, chỉ cấu hình transport |

**Không chỉ kiểm tra response status.** Với các lỗi mạng bất thường, cần đếm **số request thực đến backend**, số attempt, connection được đóng/giải phóng và thời điểm phát sinh lỗi. Một retry ở gateway có thể khiến request upstream thực nhận nhiều lần dù Java chỉ gọi proxy method một lần.

## 23. So sánh trước và sau khi tách interface

| Khía cạnh | Nghiệp vụ gọi RestClient trực tiếp | Port + adapter + HTTP interface |
| --- | --- | --- |
| URI và method | Lặp ở nhiều service | Đặt tại HTTP interface |
| Timeout/proxy/TLS | Dễ rải rác hoặc tạo client mới | Tập trung ở transport configuration |
| Kiểu dữ liệu | DTO upstream lọt vào domain | Mapper chuyển wire DTO sang domain type |
| HTTP 404/429/503 | `catch` rải rác, dễ thiếu nhánh | Adapter phân loại nhất quán |
| Unit test nghiệp vụ | Dễ phải mock HTTP client | Fake `StockGateway` không cần network |
| Test HTTP contract | Nằm lẫn với test service | Test proxy interface riêng |
| Thay HTTP stack | Sửa nhiều caller | Thay adapter/request factory khi return model tương thích |
| Thay nhà cung cấp | Business service có thể phải sửa | Thay HTTP interface, DTO và adapter |
| Rủi ro | Ít lớp nhưng khó nhất quán khi lớn | Tốn thêm lớp/type, cần thiết kế ranh giới rõ |

**Không phải mọi ứng dụng đều cần cùng số lớp.** Với một script ngắn chỉ gọi GET một lần, một `RestClient` đơn giản có thể đủ. Với integration module có nhiều API, auth, retry, timeout và test, sự tách biệt giúp giảm chi phí thay đổi và rủi ro về tính đúng đắn.

### 23.1. Migration từ RestTemplate/RestClient gọi trực tiếp

Một lộ trình chuyển đổi an toàn:

1. **Xác định hợp đồng hiện có:** method/path/headers/body, status/error semantics và timeout.
2. **Định nghĩa domain port** với kiểu trả về/lỗi theo nhu cầu nghiệp vụ.
3. **Đưa DTO upstream sang package integration**, thêm mapper/validator.
4. **Tạo `@HttpExchange` interface** mô tả endpoint; tạo proxy từ transport hiện tại.
5. **Bọc proxy bằng adapter** thực thi port, xử lý 404/429/503 và lỗi network rõ ràng.
6. **Chuyển domain service** chỉ phụ thuộc port.
7. **Viết test từng lớp**: fake port → mock HTTP interface → test network; so sánh behavior trước/sau.
8. **Chỉ sau đó cân nhắc đổi transport** sang JDK/Apache/WebClient, từng bước kiểm chứng timeout, pooling và observability.

Nếu mới chuyển từ RestTemplate sang HTTP Interface, không nên đồng thời viết lại toàn bộ model thành reactive khi chưa có kế hoạch cho transaction, threading, tracing và test.

## 24. Những hiểu nhầm thường gặp

| Hiểu nhầm | Sự thật |
| --- | --- |
| “Thêm `@HttpExchange` là domain đã độc lập HTTP.” | Chỉ khi domain phụ thuộc **port nghiệp vụ**, không phụ thuộc interface/DTO của upstream. |
| “HTTP interface thay thế connection pool.” | Proxy gọi qua HTTP client; pool thuộc request factory/connector. |
| “Có thể đặt connect timeout trong `@GetExchange`.” | Method annotation mô tả HTTP contract; timeout ở transport/operation policy. |
| “Đổi RestClientAdapter sang WebClientAdapter luôn không cần sửa code.” | Return type và mô hình đồng bộ/reactive phải tương thích; thường phải thiết kế ranh giới. |
| “`Mono<T>` bắt đầu gọi mạng ngay khi tạo biến.” | Publisher WebClient thông thường cần subscription. |
| “`ResponseEntity<T>` luôn trả được cả 404/500.” | Status handler mặc định vẫn có thể ném exception trước khi trả entity. |
| “404 luôn tương đương không còn tồn kho.” | Có thể do route/gateway lỗi; chỉ map theo contract endpoint đã xác minh. |
| “200 và DTO parse được là dữ liệu nghiệp vụ hợp lệ.” | Cần validate schema, field, SKU và quy tắc miền. |
| “Gắn Bearer token trong annotation là đủ.” | Cần refresh, scope, trust boundary, xử lý redirect và không lộ bí mật. |
| “Retry chỉ là gọi lại phương thức Java của proxy.” | Mỗi lần có thể tạo HTTP request mới, gây side effect trùng. |
| “Idempotency-Key tự bảo vệ mọi POST.” | Chỉ có tác dụng nếu API đích thực sự hỗ trợ và contract định nghĩa đúng. |
| “MockRestServiceServer chứng minh timeout TLS/pool đúng.” | Nó chủ yếu xác minh HTTP contract, cần test network riêng. |
| “Đổi request factory là đổi nghiệp vụ.” | Khi tách lớp đúng, chỉ transport và behavior network được điều chỉnh. |

## 25. Checklist áp dụng trong production

1. **Domain port:** có interface dùng ngôn ngữ nghiệp vụ, không bị trói vào URI, Spring HTTP types hoặc JSON của nhà cung cấp không?
2. **HTTP interface:** có mô tả đúng method, URI template, query/header/body và kiểu response, không hard-code environment/credential?
3. **DTO mapping:** có validate dữ liệu, version JSON/schema và ánh xạ Optional/NotFound/DependencyError theo contract?
4. **Factory:** có `HttpServiceProxyFactory` và adapter phù hợp `RestClient`/`WebClient`, khởi tạo một lần theo lifecycle?
5. **Transport:** đã chọn request factory/connector, DNS, proxy, TLS, connection pool và timeout đúng môi trường?
6. **Timeout budget:** có phân biệt connect, pool lease, response/read timeout và deadline toàn workflow?
7. **Credential:** token theo caller/service, refresh, redirect host trust, log redaction và proxy auth có chính sách rõ?
8. **Status/error:** có phân biệt HTTP 401/403/404/429/503/504, lỗi transport, decode và lỗi nghiệp vụ?
9. **Retry/idempotency:** có số attempt tối đa, backoff/jitter, `Retry-After` và tránh POST trùng side effect?
10. **Lifecycle/tài nguyên:** response body được tiêu thụ/đóng, shared pool/client chỉ đóng lúc shutdown?
11. **Observability:** có trace/request ID, latency per-attempt, error class, connection/pool metrics mà không lộ dữ liệu nhạy cảm?
12. **Test coverage:** có fake port, HTTP contract mock và network fault tests, đếm số request backend nhận khi retry/cancel?

## 26. Tổng kết

**Tách interface nghiệp vụ tích hợp khỏi cấu hình transport** là đặt mỗi quyết định ở đúng ranh giới:

- **`StockGateway`** thể hiện năng lực mà OrderService cần, không nói đến TCP, HTTP status hay token.
- **`InventoryGatewayAdapter`** chuyển đổi dữ liệu và lỗi của upstream thành kết quả/lỗi được domain hiểu.
- **`InventoryHttpApi`** với **`@HttpExchange`, `@GetExchange`, `@PostExchange`** mô tả hợp đồng HTTP một cách khai báo.
- **`HttpServiceProxyFactory`** và **`RestClientAdapter`/`WebClientAdapter`** tạo implementation thực hiện request.
- **Transport configuration** sở hữu base URL, proxy, TLS, timeout, connection pool, retry/resilience policies phù hợp và quan sát mạng.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, một HTTP client đáng tin cậy không chỉ là “gọi URL thành công”. Nó phải cho phép kiểm tra hợp đồng request/response, đổi transport mà không làm sai nghiệp vụ, giữ credential và idempotency an toàn, phân loại lỗi chính xác, giới hạn timeout/retry và kiểm thử các sự cố mạng khó tái hiện. Khi domain port, HTTP interface và transport được tách rõ, hệ thống có thể phát triển mà không biến những thay đổi hạ tầng thành sửa đổi lan rộng trong logic nghiệp vụ.
