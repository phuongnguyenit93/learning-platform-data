# Tạo proxy bằng HttpServiceProxyFactory

Trong ứng dụng tích hợp HTTP, một đoạn mã gọi `RestClient` hoặc `WebClient` thường lặp đi lặp lại: chọn method, dựng URI, thêm query/header, gửi body, giải mã response và phân loại lỗi. Với nhiều endpoint của cùng một đối tác, việc viết tay các thao tác đó ở từng service dễ dẫn đến sai URI, bỏ sót `Accept`, dùng sai `Content-Type` hoặc trộn lẫn chính sách xác thực.

**HTTP Interface** của Spring cho phép mô tả hợp đồng gọi HTTP bằng một **Java interface có annotation**. `HttpServiceProxyFactory` tạo một proxy triển khai interface đó và chuyển các lần gọi phương thức thành HTTP request thông qua một adapter tới `RestClient`, `WebClient` hoặc `RestTemplate`.

Bài thuộc chương **HTTP Interface** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, tập trung Spring Framework 6.1 và Spring Boot 3.3 trên Java 21. Mục tiêu không chỉ là tạo proxy, mà còn xác định đúng ranh giới của URI, phương thức, header, xác thực, timeout, retry, connection pool, xử lý lỗi, quan sát và kiểm thử trong một HTTP client tin cậy.

## 1. Proxy là gì và nó thực sự làm được việc gì?

Giả sử `OrderService` cần gọi Inventory API:

```http
GET /v1/stock?sku=ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <access-token>
```

Nếu dùng HTTP Interface, code nghiệp vụ có thể trông như một lời gọi Java:

```java
StockResponse stock = inventoryApi.getStock(
        "ABC-123", "Bearer " + token);
```

Điều này **không có nghĩa** Inventory API chạy trong cùng JVM. `inventoryApi` là một **client proxy**; gọi method sẽ gửi HTTP request theo cấu hình đã tạo.

```mermaid
flowchart TD
    A["OrderService gọi inventoryApi.getStock(...)"] --> B["Proxy thực thi interface"]
    C["@HttpExchange / @GetExchange / @RequestParam"] --> B
    B --> D["HttpServiceProxyFactory"]
    D --> E["HttpExchangeAdapter"]
    E --> F{"Underlying HTTP client"}
    F --> G["RestClient đồng bộ"]
    F --> H["WebClient reactive"]
    F --> I["RestTemplate đồng bộ"]
    G --> J["HTTP transport: URI, TLS, pool, timeout"]
    H --> J
    I --> J
    J --> K["Inventory API / Gateway"]
```

Phân định trách nhiệm:

| Thành phần | Chịu trách nhiệm | Không tự cung cấp |
|---|---|---|
| Java interface có annotation | Hợp đồng method/path/query/header/body và kiểu trả về | Máy chủ HTTP, service discovery, độ tin cậy của mạng |
| `HttpServiceProxyFactory` | Tạo đối tượng proxy gọi HTTP theo interface | TCP connection pool, mTLS, timeout, retry |
| `HttpExchangeAdapter` | Cầu nối từ proxy sang HTTP client thực tế | Logic nghiệp vụ và idempotency |
| `RestClient` / `WebClient` | Gửi request, đọc response, xử lý status/codecs | Đảm bảo schema nghiệp vụ đúng |
| HTTP transport bên dưới | DNS, TCP/TLS, proxy, kết nối và timer đặc thù | Kiểm soát giao dịch thanh toán ngoài hệ thống |
| Gateway/adapter của ứng dụng | Ánh xạ lỗi thành nghiệp vụ, validation, deadline, retry theo hợp đồng | Không nên che giấu mọi lỗi thành `null` |

**Proxy làm gọn lời gọi HTTP, không biến một mạng không đáng tin cậy thành lời gọi cục bộ đáng tin cậy.** Lỗi kết nối, timeout sau khi gửi `POST` và response sai schema vẫn cần được xử lý.

## 2. Khai báo interface với @HttpExchange và các annotation HTTP method

Spring Framework 6.1 hỗ trợ `@HttpExchange` ở cấp interface và method. Các annotation rút gọn gồm `@GetExchange`, `@PostExchange`, `@PutExchange`, `@PatchExchange` và `@DeleteExchange`.

Ví dụ một hợp đồng gọi Inventory API:

```java
package example.inventory;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(url = "/v1", accept = MediaType.APPLICATION_JSON_VALUE)
public interface InventoryHttpApi {

    @GetExchange("/stock")
    StockResponse getStock(
            @RequestParam("sku") String rawSku,
            @RequestHeader("Authorization") String authorization);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ReservationResponse> reserve(
            @RequestBody ReservationRequest body,
            @RequestHeader("Authorization") String authorization,
            @RequestHeader("Idempotency-Key") String idempotencyKey);
}
```

Các DTO trên Java 21:

```java
package example.inventory;

public record StockResponse(String sku, Integer available) {}

public record ReservationRequest(String sku, int quantity) {}

public record ReservationResponse(
        String reservationId,
        String state) {}
```

Giải thích:

1. `@HttpExchange(url = "/v1")` khai báo tiền tố đường dẫn chung của interface, không chứa host; host sẽ đến từ client bên dưới.
2. `@GetExchange("/stock")` ánh xạ lời gọi `getStock` thành HTTP GET.
3. `@RequestParam("sku")` đưa giá trị vào query; dùng **giá trị gốc** chứ không tự percent-encode trước.
4. `@RequestHeader("Authorization")` thêm header vào **request cụ thể**, giúp tránh lẫn token giữa caller.
5. `@PostExchange(contentType = "application/json")` xác định request body là JSON theo contract; `@RequestBody` cung cấp body cho serializer.
6. `ResponseEntity<ReservationResponse>` giữ được HTTP status và headers nếu API cần phân biệt `201 Created` với response khác.

Tại interface này, `accept = application/json` mô tả response client mong nhận; không bảo đảm server trả đúng JSON ở mọi status. Các response lỗi có thể dùng `application/problem+json` và cần xử lý ở tầng client/adapter.

### Các annotation có trách nhiệm khác nhau

| Annotation | Tác dụng | Ví dụ |
|---|---|---|
| `@HttpExchange` | Hợp đồng chung hoặc method tùy chỉnh | `@HttpExchange(url="/v1")` |
| `@GetExchange` | Gọi GET | `@GetExchange("/stock")` |
| `@PostExchange` | Gọi POST | `@PostExchange(contentType="application/json")` |
| `@PutExchange` | Gọi PUT | Cập nhật/thay thế tài nguyên theo contract |
| `@PatchExchange` | Gọi PATCH | Cần media type patch đúng ngữ nghĩa |
| `@DeleteExchange` | Gọi DELETE | Xóa theo hợp đồng |
| `@PathVariable` | Điền một biến path | `/items/{id}` |
| `@RequestParam` | Query param hoặc form field theo media type | `sku=ABC-123` |
| `@RequestHeader` | Header của request | `Authorization`, `If-Match` |
| `@RequestBody` | Representation của body request | DTO JSON |
| `@RequestPart` | Thành phần của multipart body | File + metadata |
| `@CookieValue` | Cookie request | Khi API thực sự dựa vào cookie |

Chọn annotation theo semantics HTTP của API, không chỉ theo tên hàm Java. Chẳng hạn, JSON Patch có thể cần `Content-Type: application/json-patch+json`, không thể thay bằng `application/json` chỉ vì body là JSON hợp lệ.

## 3. HttpServiceProxyFactory: bốn bước tạo proxy

Với một interface đã định nghĩa, quá trình tạo proxy gồm:

1. **Tạo HTTP client** đã cấu hình URI cơ sở và transport.
2. **Tạo adapter** thích hợp cho HTTP client.
3. **Dựng factory** bằng `HttpServiceProxyFactory.builderFor(adapter).build()`.
4. **Tạo proxy** bằng `factory.createClient(InventoryHttpApi.class)`.

Ví dụ đầy đủ với Spring Framework 6.1 `RestClient`:

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);

HttpServiceProxyFactory proxyFactory =
        HttpServiceProxyFactory.builderFor(adapter).build();

InventoryHttpApi inventoryApi =
        proxyFactory.createClient(InventoryHttpApi.class);
```

Sau đó:

```java
StockResponse response = inventoryApi.getStock(
        "ABC-123", "Bearer " + token);

if (response == null
        || response.available() == null
        || response.available() < 0) {
    throw new IllegalStateException(
            "Invalid Inventory API response");
}
```

**Đây là proxy cho HTTP client, không phải bean Spring tự sinh chỉ vì có `@HttpExchange`.** Spring Boot 3.3 thông thường cần code cấu hình bean tạo proxy tường minh, hoặc một cấu hình riêng do tổ chức bổ sung. Đặt annotation trên interface không khiến Boot tự tìm base URL, token, timeout hay service discovery.

### builderFor so với các API cũ

Đối với Spring Framework **6.1**, nên dùng:

```java
HttpServiceProxyFactory.builderFor(adapter).build();
```

API `HttpServiceProxyFactory.builder(HttpClientAdapter)` cũ đã được đánh dấu deprecated trong 6.1, chuyển sang mô hình `HttpExchangeAdapter`. `RestClientAdapter` được giới thiệu trong Spring 6.1. Do đó ví dụ từ các bài viết Spring 6.0 có thể dùng tên builder khác; khi làm dự án Java 21/Spring Framework 6.1, nên kiểm tra đúng phiên bản API được quản lý bởi Spring Boot 3.3.

Một proxy có thể dùng lại cho nhiều lời gọi; **không tạo lại factory và proxy ở mỗi HTTP request**. Lựa chọn hợp lý thường là tạo chúng một lần trong Spring application context.

## 4. Tạo proxy thành Spring bean trong Spring Boot 3.3

Spring Boot thường cung cấp `RestClient.Builder` được cấu hình khi dependency phù hợp có mặt. Inject builder đó cho phép hưởng các cấu hình mặc định/customizers của ứng dụng, thay vì tạo mọi client độc lập.

```java
package example.inventory;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class InventoryHttpClientConfiguration {

    @Bean
    InventoryHttpApi inventoryHttpApi(
            RestClient.Builder bootBuilder,
            @Value("${integration.inventory.base-url}") String baseUrl) {

        RestClient restClient = bootBuilder
                .baseUrl(baseUrl)
                .build();

        HttpServiceProxyFactory factory = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(restClient))
                .build();

        return factory.createClient(InventoryHttpApi.class);
    }
}
```

Cấu hình ví dụ:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
```

Property `integration.inventory.base-url` là **do ứng dụng định nghĩa**, không phải một property mặc định mà Boot 3.3 tự biết dùng cho mọi interface. Với nhiều endpoint, nên dùng `@ConfigurationProperties` có validation thay vì sao chép `@Value` dài.

Lớp nghiệp vụ chỉ phụ thuộc interface:

```java
import org.springframework.stereotype.Service;

@Service
public class StockService {
    private final InventoryHttpApi inventory;

    public StockService(InventoryHttpApi inventory) {
        this.inventory = inventory;
    }

    public int available(String sku, String token) {
        StockResponse stock = inventory.getStock(
                sku, "Bearer " + token);

        if (stock == null || stock.available() == null
                || stock.available() < 0 || !sku.equals(stock.sku())) {
            throw new IllegalStateException(
                    "Inventory response violates contract");
        }
        return stock.available();
    }
}
```

**Phân định rõ:** interface định nghĩa remote contract, bean configuration tạo client, service/gateway kiểm tra schema và ánh xạ lỗi nghiệp vụ. Không nhồi logic retry/đối soát vào một annotation không có chức năng đó.

### Nhiều upstream: tạo bean riêng, không dùng chung cấu hình động

Nếu ứng dụng tích hợp Inventory và Payment, mỗi đối tác có thể cần base URL, TLS, pool, token provider và timeout riêng. Tạo các proxy theo **interface và chính sách** riêng; tránh sửa URL/headers mặc định trên một HTTP client đang phục vụ request để chuyển từ host Inventory sang Payment.

## 5. WebClientAdapter: tạo proxy reactive với Mono và Flux

Khi ứng dụng có pipeline reactive hoặc cần phối hợp nhiều HTTP request bất đồng bộ, `HttpServiceProxyFactory` cũng có thể sử dụng `WebClientAdapter`.

Interface reactive tương đương:

```java
package example.inventory;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1", accept = MediaType.APPLICATION_JSON_VALUE)
public interface ReactiveInventoryHttpApi {

    @GetExchange("/stock")
    Mono<StockResponse> getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
```

Tạo proxy qua WebClient đã được Spring Boot cấu hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
class ReactiveInventoryConfiguration {

    @Bean
    ReactiveInventoryHttpApi reactiveInventoryApi(
            WebClient.Builder bootBuilder) {

        WebClient webClient = bootBuilder
                .baseUrl("https://inventory.example.com")
                .build();

        return HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(webClient))
                .build()
                .createClient(ReactiveInventoryHttpApi.class);
    }
}
```

Lời gọi:

```java
Mono<StockResponse> stockMono = reactiveInventoryApi
        .getStock("ABC-123", "Bearer " + token);
```

Với `Mono`, HTTP request thường được thực hiện khi có **subscription**. Không coi việc chỉ tạo `stockMono` là đã gọi server. Đồng thời, một publisher cold có thể phát sinh **một HTTP request mới trên mỗi subscription**; đặc biệt phải lưu ý với `POST` tạo giao dịch.

`WebClientAdapter` có khả năng xử lý return type reactive như `Mono<T>` và `Flux<T>`. Nếu dùng WebClientAdapter với phương thức return kiểu blocking, cơ chế adapter có thể phải block để lấy kết quả; đừng ngầm gọi blocking method trên Reactor Netty event loop. Với use case đồng bộ thuần túy, `RestClientAdapter` thường làm ý định rõ hơn.

### Đừng nhầm factory với WebClient connector

`HttpServiceProxyFactory` tạo proxy và gọi qua `WebClientAdapter`. Nó **không phải** `ClientHttpConnector`. Trong WebClient, connector như `ReactorClientHttpConnector` hoặc `JdkClientHttpConnector` quản lý HTTP I/O; đó mới là nơi cấu hình TCP/TLS/proxy/connection pool và một số timeout.

## 6. Nếu đang dùng RestTemplate thì sao?

Spring Framework 6.1 có `RestTemplateAdapter`, giúp dùng HTTP Interface trên một `RestTemplate` đã tồn tại:

```java
import org.springframework.web.client.RestTemplate;
import org.springframework.web.client.support.RestTemplateAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestTemplate template = new RestTemplate();
// Cấu hình request factory, converters, error handler trước khi chia sẻ.

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestTemplateAdapter.create(template))
        .build()
        .createClient(InventoryHttpApi.class);
```

Cách này hữu ích khi bảo trì một hệ thống đang có nhiều cấu hình RestTemplate/Apache HttpClient 5. Tuy nhiên, nó không tự khắc phục cấu hình connection pool, timeout, thread-safety hoặc error handler sai. Không mutate `setInterceptors`, `setMessageConverters` hay `setRequestFactory` trên shared RestTemplate trong lúc request đang chạy.

| Adapter | HTTP client cơ sở | Dạng dùng thường gặp |
|---|---|---|
| `RestClientAdapter` | Spring `RestClient` (Framework 6.1+) | Đồng bộ, interface trả DTO/ResponseEntity |
| `WebClientAdapter` | Spring `WebClient` | Reactive `Mono`/`Flux`; cũng có thể chuyển về blocking theo cách adapter hỗ trợ |
| `RestTemplateAdapter` | Spring `RestTemplate` | Hệ thống đồng bộ hiện hữu |

Kết quả HTTP và hoạt động proxy phụ thuộc underlying client. Đổi adapter có thể thay cách status/exception, timeout, resource hoặc response buffering được xử lý; cần kiểm thử lại.

## 7. Các loại tham số HTTP Interface cần nhớ

Phương thức Java có thể nhận dữ liệu từ nhiều nguồn. Spring dùng các argument resolver tương ứng để tạo HTTP request.

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;

@GetExchange("/items/{id}")
ItemResponse getItem(
        @PathVariable("id") String id,
        @RequestParam("expand") boolean expand,
        @RequestHeader("X-Correlation-Id") String correlationId);
```

| Loại đầu vào | Cách khai báo | Hệ quả trên HTTP |
|---|---|---|
| Path variable | `@PathVariable("id")` | Điền vào `/items/{id}`, cần encode đúng component |
| Query parameter | `@RequestParam("expand")` | Thêm query theo tên và giá trị |
| Request header | `@RequestHeader("Authorization")` | Thêm header vào request |
| Cookie | `@CookieValue("session")` | Thêm cookie nếu hợp đồng cần |
| Request body | `@RequestBody Dto` | Chuyển đối tượng thành body qua converter/codec |
| Multipart part | `@RequestPart("file") Resource` | Thêm một part theo media type multipart |
| Dynamic URI | Tham số `URI` được framework hỗ trợ | Override URL khai báo trong trường hợp chủ đích |
| Dynamic method | Tham số `HttpMethod` được hỗ trợ | Tùy biến HTTP method theo resolver |

**Không tự ý đưa URI tùy ý từ input bên ngoài vào dynamic URI**. Nếu adapter nhận được full URL do user cung cấp, cần allowlist scheme/host/IP và chặn redirect rủi ro để phòng SSRF. Với API theo một host cố định, URL nên đến từ cấu hình được kiểm soát; method chỉ nhận raw path/query values.

### Query parameter và Content-Type

`@RequestParam` có thể ánh xạ sang **query parameter** hoặc dữ liệu form, tùy `Content-Type` và quy ước request. Đừng mặc định annotation này luôn biến thành query trong mọi trường hợp; khi `application/x-www-form-urlencoded`, nó có thể đại diện form field.

Với những giá trị có khoảng trắng, `+`, `%`, `/`, dấu `&`, cần kiểm thử request target thực tế để tránh double encoding hoặc đổi nghĩa. Các phương thức proxy không miễn trách nhiệm hiểu raw value so với encoded URI.

### Không dùng một DTO làm mọi header

Tham số `@RequestHeader("Authorization") String authorization` cho thấy credential thuộc request cụ thể. Nếu ứng dụng dùng service-to-service token provider, có thể cấu hình interceptor/defaultRequest/filter **thread-safe** để lấy token mới theo mỗi request, nhưng không lưu `currentBearerToken` vào một field mutable rồi đổi từ nhiều thread.

## 8. Return type quyết định cách nhận response

`HttpServiceProxyFactory` có thể tạo proxy với các kiểu trả về được underlying adapter hỗ trợ. Chọn kiểu trả về dựa trên **hợp đồng HTTP và nhu cầu ứng dụng**.

| Return type | Dùng khi nào | Lưu ý |
|---|---|---|
| `StockResponse` | Cần body DTO ở client đồng bộ | Có thể thiếu body hoặc decode không hợp lệ; cần validation |
| `ResponseEntity<StockResponse>` | Cần status, headers và body | Hữu ích cho `201`, `202`, ETag, Location |
| `ResponseEntity<Void>` | Cần status/headers khi response không có body nghiệp vụ | Đừng ép parse JSON khi `204` |
| `void` | Chỉ cần thực hiện request | Không tự bảo đảm request nghiệp vụ thành công khi server trả status đặc biệt |
| `HttpHeaders` | Chỉ cần response headers theo adapter | Không chứa body nghiệp vụ |
| `Mono<StockResponse>` | Reactive single-value với WebClientAdapter | Có thể rỗng hoặc lỗi; subscription thực hiện I/O |
| `Flux<StockResponse>` | Reactive nhiều phần tử/stream với WebClientAdapter | Phụ thuộc media type, codec, lifecycle và backpressure |

Ví dụ đọc status cùng `Location` sau khi tạo reservation:

```java
ResponseEntity<ReservationResponse> result = inventoryApi.reserve(
        new ReservationRequest("ABC-123", 2),
        "Bearer " + token,
        idempotencyKey);

if (result.getStatusCode().value() != 201) {
    // Contract có thể cho phép 202; kiểm tra rõ thay vì giả định.
}
String location = result.getHeaders()
        .getFirst("Location");
ReservationResponse body = result.getBody();
```

Không suy ra việc nhận `201` là JSON schema đã hợp lệ. Với response `204 No Content`, body có thể là `null` như contract; không coi đó là decode error nếu endpoint đã định nghĩa `204`.

**Đừng mặc định `Flux<T>` đồng nghĩa nhận dữ liệu “không giới hạn bộ nhớ”.** Phụ thuộc media type, JSON decoder, kích thước phần tử và cách subscriber tiêu thụ. Nếu gọi `collectList()`, toàn bộ phần tử có thể bị gom vào bộ nhớ.

## 9. Giao diện chỉ mô tả hợp đồng, transport mới quyết định timeout và pooling

Một sai lầm phổ biến là đặt kỳ vọng `HttpServiceProxyFactory` có timeout cho toàn bộ lời gọi. Thực tế factory không tự cung cấp một connection pool hoặc chọn retry policy tối ưu.

### 9.1. RestClientAdapter với JDK HttpClient

Ví dụ tạo RestClient có JDK transport và timeout:

```java
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

java.net.http.HttpClient jdk = java.net.http.HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(600))
        .build();

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(jdk);
requestFactory.setReadTimeout(Duration.ofSeconds(2));

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(requestFactory)
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(InventoryHttpApi.class);
```

`connectTimeout` của JDK dùng cho việc **mở kết nối mới**; thời gian chờ đọc/response trong request factory cần được hiểu theo Spring/JDK adapter tương ứng. Nó không thay business deadline có nhiều call và retry.

Trong ứng dụng Spring Boot, prefer inject `RestClient.Builder` thay vì tạo builder độc lập nếu muốn giữ các customizers/observability của Boot. Mã trên nhấn mạnh vị trí **transport** để học về timeout.

### 9.2. WebClientAdapter với Reactor Netty

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 600)
        .responseTimeout(Duration.ofSeconds(2));

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();

ReactiveInventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(client))
        .build()
        .createClient(ReactiveInventoryHttpApi.class);
```

Đây là cấu hình transport **minh họa**, chưa giới hạn pending acquire/concurrency hay deadline tổng nghiệp vụ. Reactor Netty có thể sử dụng connection provider để quản lý pool; nếu tự tạo provider/resource phải gắn lifecycle Spring phù hợp. Đừng tạo Netty client/connector/pool trên mỗi method call.

### 9.3. Ba loại timeout cần phân biệt

| Giai đoạn | Ví dụ cấu hình | Điểm cần nhớ |
|---|---|---|
| Chờ được cấp connection | Apache pool lease timeout, Reactor Netty pending acquire timeout | Pool cạn trước khi mở connection mới |
| Mở connection mới | JDK/Netty connect timeout | Reused connection không cần mở lại |
| Chờ response | Request factory read timeout, Netty response timeout | Không phải deadline của toàn workflow |

Ngoài ra còn có serializing, JSON decode, backoff, nhiều lần retry và xử lý DB. **Deadline nghiệp vụ** phải do adapter/use case điều phối; không được cộng tùy tiện các timer và cho rằng proxy tự bảo vệ SLA.

## 10. Proxy cũng không tự cung cấp retry và idempotency

Với `GET /v1/stock`, adapter có thể retry một số lỗi tạm thời (ví dụ `503`) trong deadline nếu API đảm bảo safe/idempotent. Với `POST /v1/reservations`, timeout có thể xảy ra **sau khi upstream đã tạo reservation**; proxy không biết request trước đã thành công hay chưa.

Cách thiết kế:

1. Xác định **operation** và tính idempotent theo contract.
2. Cấu hình retry ở một tầng có ownership rõ (Resilience4j, policy trong adapter hoặc Reactor `retryWhen` khi phù hợp).
3. Chỉ retry status/exception được cho phép, có giới hạn attempt và backoff jitter.
4. Giữ idempotency key **không đổi** giữa các lần thử của cùng một ý định giao dịch.
5. Khi outcome chưa rõ, đối soát hoặc truy vấn trạng thái thay vì gửi lại vô điều kiện.
6. Tính thời gian retry/backoff trong deadline tổng.

Ví dụ adapter nghiệp vụ không trộn lỗi mạng thành “hết hàng”:

```java
public int loadAvailable(String sku, String token) {
    StockResponse response = inventoryApi.getStock(
            sku, "Bearer " + token);

    if (response == null || response.available() == null
            || response.available() < 0) {
        throw new InventoryContractException(
                "Invalid availability response");
    }

    return response.available();
}
```

`InventoryContractException` là exception nội bộ do ứng dụng định nghĩa. Nếu HTTP `503` xảy ra, underlying RestClient thường ném exception HTTP status trước khi code tiến tới validation; hãy ánh xạ riêng HTTP error, transport error và decode error.

### Proxy dùng đồng bộ và reactive khác nhau ở nơi retry

Với RestClientAdapter, lời gọi interface đồng bộ bắt đầu HTTP exchange ngay. Có thể đặt resilience decorator bao quanh lời gọi proxy hoặc quanh adapter/service theo chính sách.

Với WebClientAdapter trả `Mono`, HTTP call thường chạy khi subscribe; `retryWhen` có thể **đăng ký lại** publisher, dẫn tới request khác. Đó là hành vi bình thường cho GET idempotent nhưng nguy hiểm với POST có tác dụng phụ nếu thiếu contract idempotency.

## 11. Xử lý lỗi HTTP và lỗi giải mã ở đúng tầng

HTTP Interface không thay thế cách underlying client xử lý response.

| Tình huống | RestClientAdapter | WebClientAdapter | Xử lý nghiệp vụ |
|---|---|---|---|
| Response `404` | Lỗi HTTP status theo handler/contract | Error signal theo WebClient status policy | Có thể là “không có SKU” nếu endpoint định nghĩa |
| Response `429` | HTTP status cùng `Retry-After` nếu có | `WebClientResponseException`/policy tương ứng | Điều tiết, xem deadline trước retry |
| Response `503` | Server/gateway HTTP error | HTTP error signal | Retry giới hạn với GET phù hợp |
| DNS/TCP/TLS lỗi | Lỗi request/transport, thường có underlying cause | Request/transport error signal | Không gán status giả |
| Timeout local | Exception do request factory/transport | Timeout connector/pipeline | Không kết luận tác dụng phụ thất bại |
| `200 text/html` thay JSON | Lỗi converter/media type hoặc contract | Lỗi codec/media type hoặc contract | Báo sai định dạng, không parse bừa |
| JSON hợp lệ nhưng sai schema | Có thể deserialize thành DTO chứa giá trị sai | Tương tự | Validation ở adapter |

**HTTP `504 Gateway Timeout` là response có status 504**, khác với timeout exception do client tự hết thời gian chờ. Khi quan sát lỗi, giữ cả HTTP status nếu có, downstream name, endpoint template, request ID và nguyên nhân; không log raw Authorization hoặc body nhạy cảm.

### Ví dụ tùy chỉnh status handler ở RestClient

Nếu cần ánh xạ status theo hợp đồng, cấu hình underlying client **trước** khi tạo proxy:

```java
RestClient restClient = bootBuilder
        .baseUrl(baseUrl)
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new StockNotFoundException();
                })
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(InventoryHttpApi.class);
```

Trong đó `bootBuilder` và `baseUrl` do Spring config cung cấp, `StockNotFoundException` là exception riêng của ứng dụng. Đây chỉ là ví dụ: nếu dùng cùng RestClient cho nhiều endpoint, handler `404` toàn cục có thể **sai** với endpoint khác. Có thể để status exception được ném rồi phân loại trong InventoryGateway theo từng method/operation.

Không thay default status handler hoặc message converters của một client dùng chung khi đang có lời gọi đồng thời; hãy hoàn tất cấu hình trước khi công bố bean.

## 12. HttpServiceProxyFactory.Builder có thể tùy chỉnh gì?

Trong Spring Framework 6.1, `HttpServiceProxyFactory.Builder` ngoài adapter còn có các điểm mở rộng:

| API Builder | Tác dụng | Khi nào cần |
|---|---|---|
| `builderFor(HttpExchangeAdapter)` | Khởi tạo factory với underlying client | Hầu hết trường hợp |
| `exchangeAdapter(...)` | Cung cấp adapter cho builder rỗng | Cấu hình đặc biệt |
| `conversionService(...)` | Chuyển giá trị method arguments thành chuỗi | Format tham số theo quy ước |
| `customArgumentResolver(...)` | Thêm resolver cho argument đặc biệt, trước mặc định | Framework nội bộ có convention mới |
| `embeddedValueResolver(...)` | Giải quyết placeholder/expression trong URL annotation | Khi URL annotation cố tình dùng placeholder |

Ví dụ với conversion service tùy chỉnh:

```java
import org.springframework.format.support.DefaultFormattingConversionService;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

DefaultFormattingConversionService conversion =
        new DefaultFormattingConversionService();

// Đăng ký formatter/converter riêng nếu contract cần.

HttpServiceProxyFactory factory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .conversionService(conversion)
        .build();
```

Trong đó `restClient` là client đã cấu hình, và việc đăng ký converter riêng chỉ cần khi có kiểu tham số không được định dạng như mong muốn. Mặc định Spring đã có cơ chế conversion cho nhiều kiểu thông dụng.

Các API builder cũ như `blockTimeout(...)` và `reactiveAdapterRegistry(...)` đã được định hướng chuyển xuống reactive exchange adapter trong Spring 6.1. Với WebClientAdapter, việc cấu hình block timeout (nếu bắt buộc dùng blocking return type) phải xét phiên bản adapter và thread model. **Không dùng block timeout để thay thế network response timeout hoặc business deadline.**

### Không nhầm placeholder trong URL với baseUrl

Ví dụ `@HttpExchange(url = "/v1")` dùng đường dẫn tĩnh có thể kết hợp với `RestClient.baseUrl("https://inventory.example.com")`. Nếu annotation có placeholder `${integration.inventory.path}`, cần có cơ chế `embeddedValueResolver` tương ứng, không nên tự giả định factory Java thuần sẽ truy cập toàn bộ Spring Environment như bean container.

Trong phần lớn trường hợp, giữ đường dẫn tĩnh ở interface và host ở cấu hình RestClient/WebClient đơn giản hơn, dễ kiểm thử và tránh SSRF.

## 13. Tạo proxy không có nghĩa tạo service implementation server

HTTP Interface là **declarative client contract**. Một số annotation có thể dùng theo cách server-side phù hợp framework, nhưng ở bài này:

```java
InventoryHttpApi inventoryApi =
        factory.createClient(InventoryHttpApi.class);
```

trả về **đối tượng proxy cho HTTP client**, không tạo Inventory server hoặc database repository. Lời gọi phụ thuộc network, có latency và có thể thất bại bất kỳ lúc nào.

Không nhầm `HttpServiceProxyFactory` với:

- `@FeignClient` của Spring Cloud OpenFeign: đó là cơ chế riêng, dependency và cấu hình riêng.
- `@RequestMapping` của controller server: nó nhận request từ bên ngoài thay vì tự gửi request outbound.
- Java interface có implementation viết tay: proxy được Spring dựng ở runtime từ annotation và adapter.
- Service discovery hoặc load balancing: chỉ tự động có khi tầng underlying client được cấu hình tích hợp tương ứng.
- Circuit breaker/fallback: cần cấu hình resilience riêng, không xuất hiện chỉ vì proxy tạo thành công.

Bản chất của `HttpServiceProxyFactory.createClient(...)` là giảm boilerplate khi gọi HTTP, không xóa đi ranh giới phân tán.

## 14. Các anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Cách làm đúng |
|---|---|---|
| Tạo RestClient/WebClient/factory/proxy ở mỗi lần gọi | Không cần thiết, dễ mất pooling/observability và tăng tài nguyên | Tạo bean dùng chung theo đối tác |
| Cho rằng `@HttpExchange` tự đăng ký bean trong Boot 3.3 | Ứng dụng không có proxy hoặc không được cấu hình đúng | Khai báo `@Bean` và `createClient(...)` rõ ràng |
| Dùng `builder(adapter)` từ bài cũ trong Spring 6.1 | API deprecated, dễ lỗi khi nâng phiên bản | Dùng `builderFor(adapter)` |
| Đặt bearer token của user vào default header có thể mutate | Rò rỉ token giữa các tenant/thread | Truyền request header hoặc provider thread-safe |
| Tự nối raw query vào URL | Sai encoding cho `&`, `+`, `%` | Dùng `@RequestParam` hoặc URI builder |
| Đặt host do người dùng nhập làm dynamic `URI` | SSRF và rò rỉ xác thực qua redirect | Allowlist host/scheme/IP, kiểm soát redirect |
| Dùng WebClientAdapter trả DTO blocking trên event loop | Nguy cơ blocking thread I/O reactive | Prefer `Mono`/`Flux` hoặc RestClientAdapter |
| Tin rằng `200` bảo đảm DTO hợp lệ | JSON có thể thiếu field, schema khác version | Validate ở adapter |
| Retry mọi exception cho `POST` | Có thể tạo giao dịch trùng khi timeout | Idempotency key, truy vấn trạng thái, deadline |
| Chỉ test invocation của proxy bằng mock interface | Không chứng minh URI/header/codec được tạo đúng | Test qua HTTP mock server hoặc Spring HTTP mock |
| Chỉ đặt timeout trong proxy factory | Factory không sở hữu network timers | Cấu hình request factory/connector + deadline |
| Dùng `Flux` rồi `collectList()` với response vô hạn | Vẫn có thể cạn heap | Giới hạn body, stream theo contract và backpressure |

## 15. Kiểm thử proxy qua MockRestServiceServer (Spring Framework 6.1)

Một unit test chỉ mock `InventoryHttpApi` chứng minh phần service dùng interface, nhưng **không chứng minh proxy tạo đúng HTTP method, URL, header và body**. Với RestClientAdapter, Spring Test có thể bind `MockRestServiceServer` vào `RestClient.Builder`.

Ví dụ JUnit 5 tối giản; các import static dùng trong test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryHttpInterfaceTest {

    @Test
    void proxyTranslatesMethodToGetWithQueryAndHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.test");

        // Bind mock trước khi build RestClient.
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        InventoryHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(InventoryHttpApi.class);

        server.expect(requestTo(
                    "https://inventory.example.test/v1/stock?sku=ABC-123"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        "Authorization", "Bearer test-token"))
                .andRespond(withSuccess(
                        "{\"sku\":\"ABC-123\",\"available\":8}",
                        MediaType.APPLICATION_JSON));

        StockResponse stock =
                api.getStock("ABC-123", "Bearer test-token");

        assertEquals("ABC-123", stock.sku());
        assertEquals(8, stock.available());
        server.verify();
    }
}
```

**Điều test này xác nhận:** annotation tạo request GET, ghép đúng base URL/path/query, truyền header Authorization và decode JSON DTO bằng RestClient.

**Điều test chưa xác nhận:** TLS, DNS, TCP, connection pool, connect timeout, response timeout của HTTP transport thật. Với những tính năng ấy cần integration test qua HTTP mock server dùng connector/request factory tương đương production.

### Test reactive với WebClientAdapter

Có thể dùng `StepVerifier` khi interface trả `Mono<StockResponse>`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import reactor.test.StepVerifier;

StepVerifier.create(
        reactiveInventoryApi.getStock(
                "ABC-123", "Bearer test-token"))
        .assertNext(stock -> {
            assertEquals("ABC-123", stock.sku());
            assertEquals(8, stock.available());
        })
        .verifyComplete();
```

Đoạn trên giả định `reactor-test` là test dependency và `reactiveInventoryApi` trỏ đến HTTP mock server đã chuẩn bị response. Nó không tự tạo mock server. Cần xác minh cả số request thực tế, vì subscribe nhiều lần có thể phát sinh nhiều HTTP call.

## 16. Ma trận kiểm thử chức năng, contract và mạng bất thường

| Kịch bản | Mock HTTP / tình huống | Kỳ vọng |
|---|---|---|
| GET có query value đơn giản | `sku=ABC-123` | Đúng method/path/query |
| Query chứa `&`, dấu cách, `+`, `%` | Truyền raw value qua method argument | Không biến thành query param khác, không double encode |
| GET có bearer token | Header per request | Token không lẫn giữa hai caller |
| POST JSON | `Content-Type: application/json`, body DTO | JSON đúng contract, idempotency key đúng |
| 201 Created | Có `Location` và JSON body | `ResponseEntity` giữ status/header/body |
| 204 No Content | Body rỗng hợp lệ | Không ép decode DTO ngoài hợp đồng |
| 404 theo contract | JSON hoặc body rỗng | Ánh xạ thành không tìm thấy nếu endpoint định nghĩa |
| 429 + `Retry-After` | Quá quota | Không retry vô hạn, giữ deadline |
| 503 | Server tạm thời lỗi | Chỉ retry GET khi đủ điều kiện |
| 502 text/html từ gateway | HTTP error không phải JSON | Không che HTTP status bằng decode error |
| 200 nhưng JSON lỗi | Body sai cú pháp | Decode error rõ ràng |
| 200 JSON thiếu field | DTO có field null | Contract validation error |
| TCP refused/DNS | Không có HTTP response | Network error, không tự gắn status 500 |
| TLS certificate không tin cậy | Handshake lỗi | Giữ lỗi TLS, không disable verification |
| Connect stall | Network fault injection | Connect timeout theo transport |
| Server nhận request nhưng giữ response | Delay lớn hơn response timeout | Timeout đúng pha |
| POST xử lý xong nhưng mất response | Timeout sau tác dụng phụ | Không tạo thêm reservation trùng |
| Large response/stream | Body vượt giới hạn | Giới hạn tài nguyên và giải phóng buffer |
| Hai subscribe vào POST Mono | Hai subscription độc lập | Phát hiện nguy cơ gửi hai lần |
| Khởi tạo proxy nhiều lần | Bean factory bị tạo trong request scope | Kiểm tra startup lifecycle và reuse |
| Khác biệt RestClient/WebClient | Hai adapter cho cùng contract | Giữ semantics method/header/body, xử lý lỗi theo transport |

**Quan trọng:** một mock chỉ trả response từ bộ nhớ không chứng minh proxy chạy đúng qua TLS/proxy thật. Khi yêu cầu kiểm tra kết nối, dùng WireMock, MockWebServer hoặc HTTP test server ở transport tương ứng, cộng với network fault injection cho trường hợp connect stall. Handler server ngủ **sau khi accept TCP** kiểm tra response timeout, không phải connect timeout.

## 17. Tình huống thực tế: OrderService có Inventory và Payment interface

Giả sử một ứng dụng Spring Boot 3.3 cần hai đối tác:

- **Inventory API:** `GET /stock` và `POST /reservations`. Body JSON; GET có thể retry một số lỗi; reservation có thể cần idempotency.
- **Payment API:** `POST /payments`. mTLS/service token riêng, xử lý kết quả có thể bất đồng bộ và bắt buộc đối soát khi timeout.

Thiết kế phù hợp:

```mermaid
flowchart TB
    A["OrderService"] --> B["InventoryGateway"]
    A --> C["PaymentGateway"]
    B --> D["InventoryHttpApi proxy"]
    C --> E["PaymentHttpApi proxy"]
    D --> F["HttpServiceProxyFactory + RestClientAdapter"]
    E --> G["HttpServiceProxyFactory + WebClientAdapter"]
    F --> H["Inventory RestClient / Transport"]
    G --> I["Payment WebClient / Transport"]
    H --> J["Inventory API"]
    I --> K["Payment API"]
```

**Quy trình triển khai:**

1. Khai báo hai Java interface với `@HttpExchange` và method annotations, chỉ chứa contract HTTP.
2. Tạo HTTP client riêng theo đối tác khi startup: base URL, TLS, proxy, pool, timeout, codecs, observation.
3. Dùng `HttpServiceProxyFactory.builderFor(adapter).build().createClient(...)` để tạo proxy bean.
4. Các gateway nhận proxy qua constructor injection; thêm validation, ánh xạ status và quản lý retry/deadline.
5. Bearer token, correlation ID, raw SKU, request DTO và idempotency key được cung cấp theo từng call.
6. Với `POST` timeout, giữ ý định giao dịch và khóa chống lặp, tra cứu outcome trước khi quyết định retry.
7. Ghi metric theo downstream service/operation/status hoặc error kind; không log raw token, customer data.
8. Dùng MockRestServiceServer kiểm tra annotation/request mapping và HTTP mock server kiểm tra transport, TLS, timeout và concurrency.

Tách interface (hợp đồng), proxy (cơ chế gửi), gateway (nghiệp vụ tích hợp) và transport (network resources) làm thiết kế dễ thay đổi. Nếu sau này chuyển Inventory từ RestClient sang WebClient, có thể thay adapter và return types ở interface tương ứng, đồng thời kiểm tra lại semantics; không nhất thiết viết lại mọi URI bằng tay.

### Khi nào không nên dùng HTTP Interface?

HTTP Interface hữu ích khi remote API có các endpoint và method được mô tả ổn định. Có thể dùng RestClient/WebClient trực tiếp nếu:

- Request method/host/path được quyết định rất động theo dữ liệu đã kiểm soát.
- Một luồng đặc biệt cần raw streaming, custom multipart encoding hoặc access sâu tới transport.
- Error handling từng request phức tạp đến mức một interface annotation trở thành rào cản.
- Cần thực hiện một call duy nhất đơn giản và thêm proxy không tạo lợi ích bảo trì rõ rệt.

Mục tiêu là **rõ hợp đồng và an toàn vận hành**, không phải dùng proxy cho mọi HTTP request bằng mọi giá.

## 18. Câu hỏi tự kiểm tra

1. `@HttpExchange` và `@GetExchange`/`@PostExchange` đóng vai trò nào khi tạo proxy?
2. Vì sao chỉ đặt annotation lên interface chưa tạo bean proxy tự động trong Spring Boot 3.3?
3. Bốn bước dùng `RestClientAdapter` để tạo proxy là gì?
4. Vì sao dùng `HttpServiceProxyFactory.builderFor(adapter)` thay cho cách gọi builder cũ trong Spring 6.1?
5. `RestClientAdapter` khác `WebClientAdapter` về execution model và return type như thế nào?
6. `@RequestParam` có luôn là query parameter không, hay có ngoại lệ theo media type?
7. Vì sao cần truyền raw SKU và để URI builder encode, thay vì đưa chuỗi đã encode hai lần?
8. Khi nào nên trả `ResponseEntity<T>` thay vì chỉ trả `T`?
9. Vì sao `HttpServiceProxyFactory` không thể thay thế connect timeout, response timeout hay connection pool?
10. Một HTTP `504` khác với timeout exception local của HTTP client ra sao?
11. Vì sao `POST` timeout có thể vẫn tạo reservation hoặc thanh toán thành công ở server?
12. Trong WebClientAdapter, vì sao hai lần subscribe vào một Mono có thể gửi hai HTTP request?
13. Vì sao method `@RequestHeader("Authorization")` hữu ích với nhiều tenant/caller?
14. Khi nào cần custom `conversionService` hoặc `customArgumentResolver`?
15. Vì sao không nên sửa default status handler của shared RestClient giữa những request đang chạy?
16. MockRestServiceServer giúp kiểm thử điều gì, và không thể kiểm thử điều gì về TCP/TLS?
17. Khi một DTO deserialize thành công nhưng thiếu field bắt buộc, lỗi thuộc tầng nào?
18. Proxy HTTP Interface có tự cung cấp service discovery/circuit breaker/fallback không?
19. Khi nào lựa chọn RestClient trực tiếp có thể dễ kiểm soát hơn proxy?
20. Làm sao tổ chức bean để Inventory và Payment có TLS, deadline, retry và pool riêng?

## 19. Tài liệu tham khảo theo phiên bản

- Spring Framework 6.1 Javadoc: [HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) và [HttpServiceProxyFactory.Builder](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.Builder.html).
- Spring Framework 6.1 Javadoc: [HttpExchange](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/annotation/HttpExchange.html), [RestClientAdapter](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html) và [WebClientAdapter](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html).
- Spring Framework 6.1 Javadoc: [MockRestServiceServer](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html), bao gồm overload `bindTo(RestClient.Builder)`.
- Spring Boot 3.3 Reference: hướng dẫn cấu hình các REST client và builder tùy chỉnh. Luôn kiểm tra phiên bản Spring/Boot thực tế do dependency management của dự án chọn trước khi sao chép ví dụ.

**Ghi nhớ:** `HttpServiceProxyFactory` tạo một **HTTP client proxy** từ interface có `@HttpExchange` bằng cách sử dụng `HttpExchangeAdapter`. Trên Spring Framework 6.1, cách điển hình là `HttpServiceProxyFactory.builderFor(RestClientAdapter.create(restClient)).build().createClient(MyApi.class)`, hoặc thay bằng `WebClientAdapter.create(webClient)` cho luồng reactive. Cấu hình URL cơ sở, TLS, timeout, pool, codec và observability nằm ở HTTP client/transport; validation, idempotency, deadline và retry nằm ở thiết kế adapter/nghiệp vụ. Hãy tạo proxy dùng chung khi khởi động, truyền dữ liệu riêng cho từng request và kiểm thử cả mapping HTTP lẫn những trường hợp mạng bất thường.
