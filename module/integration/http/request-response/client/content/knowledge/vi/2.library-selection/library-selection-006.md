# Đối chiếu API với Java 21, Spring Framework 6.1 và Spring Boot 3.3

Khi xây dựng HTTP client cho ứng dụng tích hợp dịch vụ, câu hỏi “dùng API nào?” chỉ có ý nghĩa khi đặt cạnh **phiên bản nền tảng**, kiểu xử lý của ứng dụng và yêu cầu vận hành. Bài học này lấy ba mốc cụ thể: **Java 21**, **Spring Framework 6.1** và **Spring Boot 3.3**. Mục tiêu là biết API nào thật sự tồn tại ở mỗi tầng, viết được cùng một lời gọi bằng các cách khác nhau và tránh nhầm khả năng do framework cung cấp với cấu hình do Spring Boot hỗ trợ.

Ngữ cảnh xuyên suốt là một dịch vụ đặt hàng cần truy vấn Inventory API: `GET https://inventory.example.com/v1/stock?sku=ABC-123`, nhận JSON `{"sku":"ABC-123","available":8}`. Bài tập tập trung vào **lựa chọn thư viện và đối chiếu cú pháp API**; các quyết định về URI, header, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử sẽ được chỉ ra ở đúng điểm mà chúng tác động đến lựa chọn.

## 1. Phân biệt ba tầng: JDK, Spring Framework và Spring Boot

| Nền tảng | API có sẵn trong phạm vi bài học | Vai trò chính | Điều không nên mặc định suy ra |
|---|---|---|---|
| **Java 21** | `java.net.http.HttpClient`, `HttpRequest`, `HttpResponse` | HTTP client tiêu chuẩn của JDK; gọi đồng bộ bằng `send` hoặc bất đồng bộ bằng `sendAsync` | Không tự ánh xạ JSON thành Java object theo hợp đồng nghiệp vụ; không có chính sách retry nghiệp vụ tích hợp |
| **Spring Framework 6.1** | `RestClient` trong `spring-web`, `WebClient` trong `spring-webflux`, `RestTemplate` vẫn sử dụng được | Cung cấp API client theo phong cách Spring, chuyển đổi body, mã hóa URI và xử lý status | Không đồng nghĩa mọi client đều dùng cùng một transport, pool, timeout hoặc cách chạy |
| **Spring Boot 3.3** | Tự cấu hình `RestClient.Builder` và `WebClient.Builder` khi có các thư viện tương ứng | Cung cấp dependency management, builder đã được cấu hình, tích hợp cấu hình/quan sát theo hệ sinh thái Boot | Boot không tạo ra một giao thức HTTP mới; không tự bảo đảm retry, timeout hay idempotency phù hợp nghiệp vụ |

Các mốc tương thích cần nhớ:

- Spring Framework 6.1 yêu cầu **Java 17 trở lên**, vì vậy chạy trên Java 21 là phù hợp.
- Spring Boot 3.3 cũng có mức tối thiểu **Java 17** và quản lý các phiên bản Spring Framework 6.1.x tương ứng trong nhánh phát hành 3.3.x. Bản vá cụ thể phụ thuộc phiên bản Boot được chọn.
- Nếu dự án dùng Spring Boot, ưu tiên để **dependency management của Boot** chọn phiên bản thư viện Spring tương thích; không tự thêm một phiên bản Spring Framework khác chỉ để “khớp” một ví dụ.
- Java 21 cung cấp **virtual threads** chính thức. Chúng có thể giúp nhiều tác vụ đồng bộ chờ I/O cùng tồn tại hiệu quả, nhưng không thay đổi bản chất API `RestClient`/`HttpClient.send` và không làm dịch vụ đích nhanh hơn.
- Bài này cố ý đối chiếu các phiên bản đã nêu, **không khẳng định đây là phiên bản mới nhất** của từng sản phẩm.

Có thể hình dung quan hệ phụ thuộc:

```mermaid
flowchart TB
    A[Ứng dụng trên Java 21] --> B{Chọn cách gọi HTTP}
    B --> C[JDK java.net.http.HttpClient]
    B --> D[Spring Framework 6.1 RestClient]
    B --> E[Spring Framework 6.1 WebClient]
    F[Spring Boot 3.3] -. cấu hình builder và tích hợp .-> D
    F -. cấu hình builder và tích hợp .-> E
    D --> G[ClientHttpRequestFactory / transport HTTP]
    E --> H[ClientHttpConnector / transport HTTP]
    C --> I[JDK HTTP transport]
```

**Điểm quan trọng:** `RestClient` và `WebClient` là lớp API phía ứng dụng. Cơ chế thực sự mở kết nối, quản lý pool, thực thi TLS và áp dụng timeout có thể do một transport khác nhau ở phía dưới đảm nhiệm. Vì thế cùng một cú pháp client **không đảm bảo cùng hành vi kết nối** nếu classpath hoặc cấu hình thay đổi.

## 2. Đối chiếu từng thao tác HTTP

Bảng sau đặt cùng một nhu cầu vào ba cách lập trình. Cột Spring Boot diễn tả phần hỗ trợ của Boot; Boot thường tái sử dụng API Framework thay vì phát minh một cú pháp gọi khác.

| Nhu cầu | JDK `HttpClient` (Java 21) | `RestClient` (Framework 6.1) | `WebClient` (Framework 6.1) |
|---|---|---|---|
| Tạo client | `HttpClient.newBuilder().build()` | `RestClient.builder().build()` | `WebClient.builder().build()` |
| Builder từ Spring Boot 3.3 | Không có builder JDK tự động chỉ vì cài Boot | Inject `RestClient.Builder` | Inject `WebClient.Builder` |
| URI có tham số | Tạo `URI` và mã hóa tham số đúng ngữ cảnh | `uri(...)` với URI template hoặc `UriBuilder` | `uri(...)` với URI template hoặc `UriBuilder` |
| HTTP method | `HttpRequest.newBuilder(uri).GET()` / `.POST(...)` | `get()`, `post()`, `put()`, `delete()`, `method(...)` | Các phương thức tương ứng: `get()`, `post()`, … |
| Header | `HttpRequest.Builder.header(...)` | `header(...)`, `headers(...)`; có thể đặt default header trên builder | `header(...)`, `headers(...)`; có thể đặt default header trên builder |
| Gửi JSON | Tự serialize rồi dùng `BodyPublishers.ofString(...)` hoặc publisher thích hợp | `body(object)` kết hợp message converter | `bodyValue(object)` kết hợp codec |
| Nhận body | `BodyHandlers.ofString()`, `ofByteArray()`, `ofInputStream()`… | `retrieve().body(MyType.class)` | `retrieve().bodyToMono(MyType.class)` |
| Gọi đồng bộ | `send(...)` | Thông thường là lời gọi chặn khi nhận body | Có thể `block()` ở ranh giới phù hợp, nhưng không phải cách dùng mặc định trong reactive |
| Gọi bất đồng bộ | `sendAsync(...)` trả `CompletableFuture` | Không có mô hình reactive cốt lõi như WebClient | `Mono<T>`, `Flux<T>`; thực thi khi có subscription |
| Xử lý `4xx`/`5xx` | Tự kiểm tra `statusCode()` | `retrieve()` có cơ chế ném exception mặc định; tùy biến `onStatus(...)` | `retrieve()` có cơ chế báo lỗi mặc định; tùy biến `onStatus(...)` |
| Toàn quyền đọc phản hồi | `HttpResponse<T>` | `exchange(...)` hoặc status handler phù hợp | `exchangeToMono(...)` / `exchangeToFlux(...)` |
| Connect timeout | `HttpClient.Builder.connectTimeout(...)` | Thiết lập qua request factory/transport | Thiết lập qua connector/transport |
| Retry nghiệp vụ | Tự lập trình hoặc dùng thư viện chuyên dụng | Tự cấu hình ở lớp ứng dụng hoặc cơ chế resilience | Có thể dùng Reactor `retryWhen(...)` với điều kiện và giới hạn thích hợp |

Hai lưu ý khi đọc bảng:

1. **`sendAsync` không tương đương hoàn toàn với `WebClient`.** `CompletableFuture` mô hình hóa kết quả bất đồng bộ của một thao tác; `Mono`/`Flux` thuộc hệ sinh thái Reactive Streams, có subscription, cancellation và cơ chế điều tiết luồng dữ liệu theo nhu cầu (backpressure) ở những nơi hỗ trợ.
2. **Có JSON converter không có nghĩa response luôn hợp lệ.** Spring có thể deserialize JSON thành record hoặc DTO khi dependency và codec phù hợp, nhưng ứng dụng vẫn phải kiểm tra trường bắt buộc, giá trị nghiệp vụ và phản hồi thiếu body.

## 3. Cùng yêu cầu GET với JDK HttpClient trên Java 21

Đoạn sau dùng các API chuẩn của JDK 21, không phụ thuộc Spring. Nó cấu hình connect timeout, timeout cho request, tạo URI từ host cố định và mã hóa tham số query trước khi gửi:

```java
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class InventoryJdkClient {
    // Dùng chung một HttpClient cho nhiều request.
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public String fetchStockJson(String sku)
            throws IOException, InterruptedException {

        String encoded = URLEncoder.encode(sku, StandardCharsets.UTF_8);
        URI uri = URI.create(
                "https://inventory.example.com/v1/stock?sku=" + encoded);

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            return switch (response.statusCode()) {
                case 200 -> response.body();
                case 404 -> throw new IllegalArgumentException(
                        "SKU không tồn tại: " + sku);
                default -> throw new IOException(
                        "Inventory API trả HTTP " + response.statusCode());
            };
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw ex;
        }
    }
}
```

Ví dụ trả về chuỗi JSON để giữ nguyên ranh giới trách nhiệm: JDK xử lý HTTP; mã ứng dụng hoặc thư viện JSON bên ngoài phụ trách chuyển `String` thành kiểu nghiệp vụ. Khi dùng thực tế, nên phân loại lỗi rõ hơn thay vì gộp mọi status ngoài `200` và `404` thành một `IOException`, đồng thời xác minh `Content-Type` và cấu trúc body.

Java 21 còn cung cấp:

- `client.sendAsync(request, BodyHandlers.ofString())` trả về `CompletableFuture<HttpResponse<String>>`, cho phép phối hợp nhiều lời gọi bất đồng bộ mà không chặn luồng gọi.
- HTTP/1.1 và HTTP/2 tùy khả năng máy chủ, cấu hình, TLS và cơ chế thương lượng; chọn ưu tiên HTTP/2 không bảo đảm kết nối cuối cùng dùng HTTP/2.
- Khả năng quản lý vòng đời `HttpClient` với các API kết thúc như `close()`/`shutdown()` ở Java 21. Client nên được tái sử dụng và chỉ đóng ở cuối vòng đời phù hợp; đừng tạo rồi đóng một client riêng cho từng request.
- `HttpClient` có thể chạy thao tác `send` từ virtual thread, nhưng giới hạn kết nối, tốc độ downstream và deadline vẫn phải được kiểm soát riêng.

Với JDK thuần, việc phân loại response, chuyển đổi JSON, chèn token, đo metric và áp dụng retry thường phải được dựng bằng mã ứng dụng hoặc các thành phần bổ sung. Đổi lại, dự án nhỏ có thể tránh mang vào toàn bộ hệ sinh thái Spring chỉ để gọi một endpoint.

## 4. Cùng yêu cầu GET với Spring Framework 6.1 RestClient

**`RestClient` được giới thiệu trong Spring Framework 6.1.** Đây là API HTTP client đồng bộ, có cú pháp fluent và tận dụng các thành phần quen thuộc của Spring Web như URI builder, message converter, interceptor và status handler.

Trong ứng dụng Spring Boot 3.3 đã có `spring-boot-starter-web`, có thể inject `RestClient.Builder` do Boot cấu hình. Mã sau sử dụng `@Value` để đưa host ra cấu hình thay vì nhúng địa chỉ đối tác trong logic:

```java
import java.util.NoSuchElementException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class InventoryRestGateway {
    private final RestClient api;

    public InventoryRestGateway(
            RestClient.Builder builder,
            @Value("${integration.inventory.base-url}") String baseUrl) {
        this.api = builder
                .baseUrl(baseUrl)
                .build();
    }

    public Stock getStock(String sku) {
        Stock stock = api.get()
                .uri(uri -> uri.path("/v1/stock")
                        .queryParam("sku", sku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .onStatus(
                        status -> status.value() == 404,
                        (request, response) -> {
                            throw new NoSuchElementException(
                                    "SKU không tồn tại: " + sku);
                        })
                .body(Stock.class);

        if (stock == null) {
            throw new IllegalStateException("Inventory API trả body rỗng");
        }
        return stock;
    }

    public record Stock(String sku, int available) {}
}
```

Ví dụ cấu hình:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
```

Ở đây `Stock` là Java record. Khi có JSON converter phù hợp trong cấu hình Spring Web, Spring có thể ánh xạ body về record; không cần tự gọi `ObjectMapper.readValue` trong từng phương thức client. Tuy nhiên, record có kiểu `int` vẫn có thể nhận giá trị mặc định khi dữ liệu thiếu theo cách cấu hình converter; nếu hợp đồng bắt buộc phân biệt “thiếu” với “bằng 0”, hãy dùng kiểu nullable/validation hoặc DTO thích hợp để kiểm tra.

Với `retrieve()`, các phản hồi `4xx`/`5xx` không được xử lý riêng sẽ được Spring chuyển thành exception theo hành vi mặc định. Nếu cần đọc mọi phản hồi để ra quyết định tinh vi (ví dụ API dùng `409` làm kết quả nghiệp vụ), có thể dùng `onStatus(...)` hoặc `exchange(...)` để tự xử lý status và body. Khi chuyển sang `exchange(...)`, cần chủ động xử lý trạng thái vì hành vi status handler mặc định của `retrieve()` không áp dụng theo cùng cách.

**`RestTemplate` vẫn tồn tại** trong Spring Framework 6.1 và các hệ thống cũ có thể tiếp tục sử dụng. Không nên tự kết luận `RestTemplate` đã không còn hoạt động hay cần thay toàn bộ ngay khi nâng lên Spring 6.1. Với code đồng bộ mới, `RestClient` thường dễ đọc và mở rộng nhờ fluent API.

## 5. Cùng yêu cầu GET với Spring Framework 6.1 WebClient

`WebClient` nằm trong Spring WebFlux và phù hợp với ứng dụng chọn mô hình reactive hoặc cần kết hợp các luồng dữ liệu bất đồng bộ. Khác với `RestClient`, phương thức trả về `Mono<Stock>` là **mô tả tác vụ**, chưa có nghĩa request đã được gửi; việc thực thi gắn với subscription.

```java
import java.util.NoSuchElementException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class InventoryReactiveGateway {
    private final WebClient api;

    public InventoryReactiveGateway(
            WebClient.Builder builder,
            @Value("${integration.inventory.base-url}") String baseUrl) {
        this.api = builder
                .baseUrl(baseUrl)
                .build();
    }

    public Mono<Stock> getStock(String sku) {
        return api.get()
                .uri(uri -> uri.path("/v1/stock")
                        .queryParam("sku", sku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .onStatus(
                        status -> status.value() == 404,
                        response -> Mono.error(
                                new NoSuchElementException(
                                        "SKU không tồn tại: " + sku)))
                .bodyToMono(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

Trong luồng reactive, tầng gọi nên kết hợp `Mono` qua `map`, `flatMap`, `zip` hoặc các toán tử thích hợp. Không gọi `block()` bên trong luồng xử lý event loop vì có thể chặn các luồng vốn phải phục vụ nhiều kết nối. Nếu ứng dụng MVC đang dùng `WebClient` cho một thao tác riêng lẻ và cần kết quả đồng bộ, việc gọi `block()` có thể chấp nhận ở **ranh giới đồng bộ đã được thiết kế**, sau khi xác định deadline và tài nguyên thực thi.

Với `WebClient.retrieve()`, lỗi HTTP mặc định thường thành `WebClientResponseException`; lỗi trong quá trình gửi request là nhóm khác, chẳng hạn `WebClientRequestException`. Khi cần toàn quyền xử lý status và body, dùng `exchangeToMono(...)`/`exchangeToFlux(...)` và bảo đảm body được tiêu thụ hoặc xử lý đúng vòng đời. Reactor `retryWhen(...)` có thể gửi lại request khi có lỗi; nó không tự hiểu một `POST` thanh toán có được phép lặp lại hay không.

## 6. Spring Boot 3.3 thực sự bổ sung điều gì?

Nếu đã chọn Spring Boot 3.3, không cần tự gọi `RestClient.builder()` hoặc `WebClient.builder()` rải rác trong từng lớp ứng dụng. Boot có thể đưa các builder được cấu hình thông qua dependency injection khi các điều kiện classpath tương ứng được đáp ứng.

Đối chiếu dependency tối thiểu ở mức định hướng (Gradle Kotlin DSL; giả định dự án đã cấu hình plugin/BOM Spring Boot 3.3):

```kotlin
dependencies {
    // Ứng dụng Spring MVC, dùng RestClient và các thành phần Spring Web.
    implementation("org.springframework.boot:spring-boot-starter-web")

    // Chỉ thêm khi cần WebClient / Spring WebFlux.
    // implementation("org.springframework.boot:spring-boot-starter-webflux")

    // Khi cần các tích hợp quan sát/metrics của Spring Boot.
    // implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

| Trường hợp | Dependency/API cần quan tâm | Hệ quả |
|---|---|---|
| Ứng dụng Java 21 không có Spring | JDK `java.net.http` | Không cần starter; tự quản lý JSON và policy |
| Ứng dụng Spring MVC/Boot cần gọi HTTP đồng bộ | `spring-web` / `spring-boot-starter-web`, inject `RestClient.Builder` | Dùng converter và các tích hợp Spring Web |
| Ứng dụng reactive/Boot cần gọi HTTP bất đồng bộ | `spring-webflux` / `spring-boot-starter-webflux`, inject `WebClient.Builder` | Dùng Reactor `Mono`/`Flux` và transport reactive phù hợp |
| Ứng dụng chỉ đang duy trì lời gọi cũ | `RestTemplate` | Vẫn tương thích với Spring 6.1; đánh giá đổi API theo chi phí/lợi ích |

Một ứng dụng Spring MVC vẫn có thể sử dụng `WebClient`; sự hiện diện của `WebClient` **không tự biến** controller đồng bộ thành reactive. Nếu có cả starter Web và WebFlux, Spring Boot thường ưu tiên tự cấu hình ứng dụng web dạng servlet (MVC) trừ khi được chỉ định khác. Hãy chọn dependency theo nhu cầu server và client, tránh kéo thêm cả hai starter một cách vô thức.

Spring Boot có thể tác động đến việc chọn request factory/connector dựa trên thư viện HTTP có mặt ở classpath. Thêm hoặc gỡ dependency về HTTP transport có thể thay đổi hành vi connection pool, TLS và timeout dù source code `RestClient.get()` không đổi. Nếu các thông số đó là yêu cầu hệ thống, hãy **chọn transport có chủ đích và kiểm thử hành vi thực tế**.

Khi dùng builder do Boot inject, các customizer và tích hợp quan sát được cấu hình trên builder có cơ hội được áp dụng; tự tạo builder bằng API tĩnh ở mọi nơi có thể bỏ qua một phần thiết lập trung tâm. Những đặc tính cụ thể còn tùy dependency, cấu hình và cách tạo bean; **Actuator không thay cho chính sách error handling và retry của nghiệp vụ**.

## 7. Cùng khái niệm timeout, nhưng cấu hình khác nhau

Đặt timeout là ví dụ rõ nhất về ranh giới giữa **client API** và **transport**. Ba đoạn sau là các cách cấu hình minh họa, không phải ba thành phần phải đồng thời tồn tại trong một ứng dụng.

### 7.1. JDK: timeout khi kết nối và timeout trên request

```java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

`connectTimeout` trên `HttpClient.Builder` chủ yếu giới hạn thời gian lập kết nối mới; `timeout` trên `HttpRequest.Builder` áp dụng cho lần trao đổi request theo cơ chế của JDK. Nếu một luồng nghiệp vụ có nhiều lần thử, ứng dụng vẫn cần **deadline tổng** không bị phá vỡ khi cộng thời gian retry.

### 7.2. Spring RestClient: tùy request factory

Có thể chỉ định `JdkClientHttpRequestFactory` của Spring Framework 6.1 để sử dụng JDK `HttpClient` phía dưới:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdk);
factory.setReadTimeout(Duration.ofSeconds(3));

RestClient api = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestFactory(factory)
        .build();
```

Ở Spring Boot, có thể áp dụng factory lên `RestClient.Builder` được inject để giữ những tùy chỉnh khác do ứng dụng/Boot cung cấp. Tên `readTimeout` và cách thực thi phụ thuộc request factory; không suy luận mọi transport đều tính thời gian như nhau. Đặc biệt, **read timeout không tự động thay thế deadline của cả nghiệp vụ**.

### 7.3. Spring WebClient: tùy client connector

Với Reactor Netty (một lựa chọn transport phổ biến của WebClient), có thể cấu hình như sau:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

reactor.netty.http.client.HttpClient netty =
        reactor.netty.http.client.HttpClient.create()
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(3));

WebClient api = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

`responseTimeout` của Reactor Netty liên quan thời gian chờ đọc ở tầng mạng, không nên hiểu máy móc là deadline chung cho toàn bộ luồng nghiệp vụ. Trong reactive pipeline có thể đặt thêm deadline riêng, ví dụ `getStock(sku).timeout(Duration.ofMillis(800))`, nhưng việc huỷ subscription sau timeout **không chứng minh upstream chưa xử lý request**.

Lưu ý hai kiểu khác nhau có cùng tên `HttpClient`:

- `java.net.http.HttpClient`: API JDK.
- `reactor.netty.http.client.HttpClient`: transport Reactor Netty.

Dùng tên đầy đủ trong ví dụ cấu hình cả hai để tránh import nhầm.

## 8. Cơ chế lỗi và retry có khác biệt nào?

Giả sử Inventory API trả `503`, ngắt kết nối hoặc trả `200` với body sai schema. Các API phản ánh những lớp lỗi này khác nhau:

| Hiện tượng | JDK `HttpClient` | `RestClient` | `WebClient` |
|---|---|---|---|
| HTTP `503` có phản hồi | `send` vẫn có thể trả `HttpResponse`; phải đọc `statusCode()` | `retrieve()` mặc định báo lỗi status | `retrieve()` phát tín hiệu lỗi trong `Mono`/`Flux` |
| Lỗi kết nối | Thường qua `IOException` và subtype | Có thể qua `ResourceAccessException` và nguyên nhân bên trong | Thường qua `WebClientRequestException` và nguyên nhân bên trong |
| Request timeout | Có thể qua `HttpTimeoutException` hoặc subtype phù hợp | Phụ thuộc transport/request factory; cần phân loại nguyên nhân | Phụ thuộc connector hoặc toán tử timeout; cần phân biệt loại lỗi |
| JSON sai hoặc không thể giải mã | Mã tự parse hoặc thư viện JSON ngoài xử lý | Lỗi chuyển đổi body từ message converter | Lỗi decode/serialization trong reactive pipeline |
| Muốn thử lại | Vòng lặp có giới hạn hoặc thư viện resilience | Chính sách ở tầng gọi/thư viện resilience | Có thể dùng `retryWhen` nhưng phải lọc loại lỗi và giới hạn số lần |

Không nên viết một hàm chung “hễ lỗi thì retry ba lần” cho mọi endpoint. Một request `GET` có thể retry khi lỗi nhất thời và còn deadline; `400` do dữ liệu đầu vào sai thì không. Với `POST` tạo thanh toán, **mất phản hồi không cho biết thao tác đã thất bại**: cần idempotency key hoặc đối soát trạng thái theo hợp đồng đối tác trước khi lặp lại. Dù dùng JDK, `RestClient` hay `WebClient`, đây là quy tắc nghiệp vụ, không phải tính năng tự động đến từ phiên bản Java/Spring.

Với Spring WebClient, `retryWhen` làm subscriber đăng ký lại vào publisher. Đối với HTTP request, điều đó có thể phát sinh **một lần gọi mạng mới**. Phải kiểm soát số lần retry, backoff/jitter, loại lỗi được phép và thời gian còn lại trong deadline; tránh nhiều tầng cùng retry gây bùng số request.

## 9. Xác thực, kết nối, quan sát và kiểm thử: đối chiếu trách nhiệm

Khi thiết kế HTTP client tin cậy, lựa chọn API cần xét cả vận hành:

| Yêu cầu | Java 21 JDK | Framework 6.1 | Spring Boot 3.3 |
|---|---|---|---|
| Bearer token | Thêm header phù hợp cho từng request hoặc qua lớp adapter | `defaultHeader`/interceptor cho RestClient; filter cho WebClient | Có thể tập trung cấu hình qua bean/builder và hệ sinh thái Spring Security khi được bổ sung |
| TLS và redirect | Cấu hình JDK client, `SSLContext`/`SSLParameters` và redirect policy khi cần | Thực hiện qua transport / request factory / connector | Có thể hỗ trợ cấu hình, nhưng phải kiểm tra transport thực sự dùng |
| Tái sử dụng kết nối | Tái sử dụng `HttpClient` | Tái sử dụng `RestClient` hoặc `WebClient` và transport | Quản lý bean, builder và tài nguyên dùng chung theo cấu hình |
| Giới hạn kết nối/đồng thời | Cần kiểm soát qua kiến trúc, executor và khả năng transport | Tùy transport và mô hình blocking/reactive | Boot không tự chọn giới hạn “đúng” cho từng đối tác |
| Metrics/tracing | Tự instrument hoặc dùng thành phần ngoài | Có cơ chế tích hợp quan sát của Framework | Tích hợp Micrometer Observation/Actuator khi có dependency và cấu hình phù hợp |
| Kiểm thử status/body | HTTP server giả lập hoặc fake endpoint | Spring Test, mock server và test adapter | Kết hợp test theo Spring với kiểm thử mạng thật ở mức tích hợp |
| Kiểm thử timeout/TLS/pool | Server kiểm thử có delay/ngắt kết nối | Cần đi qua đúng request factory/connector | Cần kiểm thử cấu hình Boot thực tế và classpath triển khai |

Với `RestClient`, Spring Test có thể dùng `MockRestServiceServer` để kiểm tra method, URI, header và response ở mức ứng dụng. Với `WebClient` hoặc JDK client, một HTTP mock server thực như WireMock hoặc MockWebServer có thể tái hiện tình huống chậm, response bị cắt và lỗi kết nối. Một mock thay thế transport trong bộ nhớ thường **không thể xác nhận** connect timeout, TLS handshake hoặc hành vi của connection pool: các trường hợp này cần integration test với mạng/transport thực.

Các lớp client cũng cần bảo vệ dữ liệu. Không ghi access token, cookie, thông tin thanh toán hoặc toàn bộ body nhạy cảm ra log; kiểm soát host đích để tránh SSRF; không tắt xác minh chứng chỉ TLS để né lỗi kết nối. Quan sát nên phân biệt lỗi HTTP, lỗi mạng, lỗi deserialize và các lần retry thành công sau lỗi.

## 10. Chọn API cho tình huống cụ thể

| Bối cảnh | Lựa chọn khởi đầu | Lý do | Điều phải xác nhận trước khi chốt |
|---|---|---|---|
| Java 21 CLI/worker nhỏ, chỉ gọi vài REST endpoint, không dùng Spring | **JDK `HttpClient`** | Có sẵn trong JDK; hỗ trợ sync/async | JSON mapping, timeout, authentication, retry, metrics do ai quản lý |
| Spring Boot 3.3 MVC, xử lý request/response đồng bộ | **`RestClient`** | Tích hợp Spring Web, JSON converter và builder Boot | Request factory, giới hạn đồng thời, timeout, cách xử lý status |
| Spring WebFlux với các luồng I/O bất đồng bộ | **`WebClient`** | Kết hợp tự nhiên với `Mono`/`Flux` và reactive pipeline | Không block event loop; kiểm soát cancellation, retries và memory |
| Spring MVC đang gọi `RestTemplate` ổn định | **Giữ hoặc chuyển dần sang `RestClient`** | Không phát sinh chi phí migration vô ích nếu chưa có vấn đề | Test so sánh status, interceptor, converter và timeout khi chuyển |
| Java 21 ứng dụng blocking có nhiều request đồng thời | **`RestClient`/JDK client, cân nhắc virtual threads** | Giữ phong cách lập trình đồng bộ và giảm chi phí thread chờ I/O | Virtual threads không giải quyết giới hạn upstream, connection pool hay deadline |
| Hệ thống dùng đồng thời MVC và WebClient | **Chọn riêng theo luồng gọi** | Có thể tích hợp từng client vào đúng ranh giới | Tránh chạy `block()` trên reactive event loop; kiểm tra dependency/transport |

Ví dụ ứng dụng Spring MVC viết `InventoryRestGateway` như phần 4 là một lựa chọn hợp lý nếu service chỉ cần lấy kết quả ngay rồi xử lý đơn hàng. Nếu cùng ứng dụng phải kết hợp hàng chục luồng bất đồng bộ từ nhiều API và trả dữ liệu dần cho client, `WebClient` có thể phù hợp hơn. Tuy nhiên, đổi sang reactive **không tự làm endpoint nhanh lên** nếu nút thắt nằm ở Inventory API hoặc số kết nối cho phép.

Trong Spring Boot 3.3 trên Java 21, tùy kiến trúc có thể bật hỗ trợ virtual threads cho những cơ chế thực thi mà Boot quản lý:

```properties
spring.threads.virtual.enabled=true
```

Thiết lập này không biến mọi request HTTP thành non-blocking, cũng không tự giải quyết giới hạn kết nối. Cần quan sát thread model thực tế, transport và độ trễ dưới tải. Việc sử dụng virtual threads nên được kiểm chứng bằng đo đạc thay vì coi là lý do duy nhất để bỏ WebClient hoặc ngược lại.

## 11. Quy trình tự đối chiếu khi nâng cấp hoặc thay client

Giả sử hệ thống chuyển từ Java 17/Spring Boot cũ sang **Java 21 + Boot 3.3**, đồng thời muốn thay `RestTemplate` bằng `RestClient`. Có thể thực hiện theo thứ tự:

1. **Khoá mốc phiên bản:** xác nhận Java runtime/compile target là 21, Boot 3.3.x và Framework 6.1.x do Boot quản lý; chỉ sử dụng API tồn tại trong các mốc ấy.
2. **Liệt kê hợp đồng gọi:** method, URI template, header, authentication, kiểu body, quy tắc xử lý từng status và yêu cầu idempotency.
3. **Đối chiếu API tương ứng:** cách build request và decode response; đặc biệt xử lý khác biệt giữa `RestTemplate` exception handler và `RestClient.retrieve()`/`exchange()`.
4. **Chọn transport rõ ràng:** biết factory/connector nào đang dùng, cách tái sử dụng connection, TLS, proxy, timeout và giới hạn đồng thời.
5. **Đưa cấu hình vào builder/bean trung tâm:** host, default header, quan sát, timeout và policy cần được quản lý theo từng đối tác thay vì copy-paste.
6. **Kiểm thử cùng bộ tình huống:** `2xx` hợp lệ, `4xx`, `429`, `5xx`, body lỗi, connect/read timeout, ngắt kết nối, retry và tác dụng phụ trùng.
7. **So sánh trước/sau khi thay:** latency p95/p99, số connection, timeout, retry, kết quả nghiệp vụ và log/trace. Chỉ kết luận tương đương khi các hành vi quan trọng đã được xác minh.

### Câu hỏi tự kiểm tra

1. `RestClient` được cung cấp bởi Java 21, Spring Framework 6.1 hay Spring Boot 3.3? Spring Boot bổ sung phần nào?
2. Khác biệt về **kiểu kết quả và thời điểm thực thi** giữa `sendAsync()`, `RestClient.retrieve().body()` và `WebClient.retrieve().bodyToMono()` là gì?
3. Tại sao có `HttpClient.Builder.connectTimeout()` nhưng vẫn cần deadline tổng cho cả luồng nghiệp vụ?
4. Vì sao thay dependency transport có thể làm thay đổi kết nối và timeout trong khi mã `RestClient` giữ nguyên?
5. Trong ứng dụng Spring MVC, khi nào `RestClient` phù hợp hơn và khi nào `WebClient` mang lại lợi ích đáng kể?
6. Nếu `POST /payments` bị timeout, API nào trong ba lựa chọn tự bảo đảm không thanh toán trùng? Điều kiện nào phải do hợp đồng nghiệp vụ đảm nhận?
7. Vì sao không thể dùng một mock chỉ trả JSON thành công để chứng minh client vận hành tin cậy trên Java 21 và Boot 3.3?

**Kết luận học thuật của bài:** Java 21 cung cấp HTTP client chuẩn JDK; Spring Framework 6.1 bổ sung `RestClient` đồng bộ và `WebClient` reactive; Spring Boot 3.3 giúp cấu hình và tích hợp các builder tương ứng. Lựa chọn đúng phải dựa trên **mô hình xử lý, hợp đồng API, transport thực tế và phép kiểm thử hành vi**, đồng thời giữ chính sách xác thực, timeout, retry và quản lý kết nối ở nơi có thể kiểm soát được.
