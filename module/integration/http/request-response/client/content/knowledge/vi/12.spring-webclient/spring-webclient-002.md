# Mono, Flux và thời điểm subscription làm phát sinh request

> **Chương:** Spring WebClient  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử những tình huống mạng bất thường.  
> **Phạm vi:** Spring `WebClient`, Project Reactor `Mono`/`Flux`, các HTTP exchanges dùng Reactor Netty hoặc connector phù hợp. Ví dụ Java hướng tới Spring Framework 6.x, Reactor 3.x và JDK 17+; kiểm tra chữ ký API nếu dự án chạy dòng thư viện khác.

## 1. Một dòng code WebClient đã gửi HTTP request chưa?

Nhìn hai đoạn code:

```java
Mono<String> result = webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(String.class);

System.out.println("Đã tạo Mono");
```

Và:

```java
String body = result.block();
System.out.println("Đã nhận body: " + body);
```

Với cách dùng WebClient thông thường, **đoạn đầu chủ yếu mô tả phép tính bất đồng bộ; request mạng chưa được gửi**. Đến `block()` ở đoạn sau, một **subscription** được tạo, phép tính mới chạy và WebClient mới thực hiện HTTP exchange. Điều này khác với cách đọc code `RestTemplate.getForObject(...)` hoặc `RestClient.retrieve().body(...)` đồng bộ.

Một sai lầm phổ biến là viết:

```java
public void sendNotification(Notification dto) {
    webClient.post()
            .uri("/notifications")
            .bodyValue(dto)
            .retrieve()
            .bodyToMono(Void.class);
    // Không ai subscribe -> lời gọi HTTP thông thường chưa được thực thi.
}
```

Mặc dù method `sendNotification` đã kết thúc mà không ném exception, điều đó **không chứng minh** notification đã được gửi. Ngược lại, nếu bạn subscribe hai lần vào cùng một pipeline lạnh, có thể phát sinh **hai HTTP requests**.

Đây là chủ đề chính của bài: **`Mono`, `Flux` không phải dữ liệu đã sẵn có; chúng là publisher có hợp đồng về thời điểm và cách thực thi.**

Sau bài, bạn có thể:

1. Phân biệt **assembly time**, **subscription time** và **signal time** của WebClient.
2. Giải thích `Mono` (0–1 giá trị) và `Flux` (0–N giá trị), bao gồm body rỗng và dữ liệu streaming.
3. Biết lúc nào `subscribe()`, `block()`, `StepVerifier` hoặc Spring WebFlux kích hoạt HTTP request.
4. Tránh gửi request trùng do nhiều subscription, `retry`, `repeat`, `zip` hoặc cách tổ chức code sai.
5. Kết hợp WebClient đúng cách với lỗi HTTP, timeout, cancellation, backpressure, auth và idempotency.
6. Viết kiểm thử xác minh **request thực sự xuất hiện trên wire**, không chỉ xác minh đã tạo đối tượng `Mono`.

## 2. Ba khái niệm nền tảng: Publisher, Subscriber, Subscription

Project Reactor triển khai Reactive Streams:

| Khái niệm | Ý nghĩa | Ví dụ với WebClient |
| --- | --- | --- |
| `Publisher<T>` | Nguồn có thể phát tín hiệu khi được đăng ký | `Mono<ProductDto>` hoặc `Flux<ItemDto>` |
| `Subscriber<T>` | Bên đăng ký nhận tín hiệu và điều khiển nhu cầu | Framework WebFlux, `StepVerifier`, callback qua `subscribe` |
| `Subscription` | Mối liên kết cho phép yêu cầu dữ liệu/cancel | Được tạo khi gọi `subscribe()` hoặc qua framework |
| `onNext(T)` | Tín hiệu mang giá trị dữ liệu | Một DTO, một dòng sự kiện |
| `onComplete()` | Hoàn tất bình thường | Body đã được xử lý xong, có thể không phát giá trị nào |
| `onError(Throwable)` | Kết thúc do lỗi | HTTP 503 được WebClient mapping thành exception, hoặc lỗi TCP/TLS |

Với luồng Reactive Streams, `onError` và `onComplete` là **tín hiệu kết thúc**, không có `onNext` sau đó trong cùng một subscription.

### 2.1. Mono: không hoặc một kết quả

`Mono<T>` có thể:

- Phát **một** `onNext(value)` rồi `onComplete`.
- Chỉ phát `onComplete`, tức **không có giá trị**.
- Phát `onError(error)`.
- Chưa phát tín hiệu nếu nguồn bị treo, trừ khi có timeout/cancellation thích hợp.

Ví dụ:

```java
Mono<String> one = Mono.just("ready");
Mono<String> empty = Mono.empty();
Mono<String> failed = Mono.error(
        new IllegalStateException("not ready"));
```

Một response HTTP `204 No Content` được giải mã bằng `bodyToMono(ProductDto.class)` thường tạo **Mono hoàn tất rỗng**. Điều đó khác với `Mono.just(new ProductDto(...))`, cũng khác với `Mono.error(...)`. Không được mặc định “Mono không phát DTO nghĩa là HTTP 404”, vì response có thể là 204 hoặc 200 không body theo hợp đồng.

### 2.2. Flux: nhiều kết quả, có thể kéo dài

`Flux<T>` phát 0, 1 hoặc nhiều `onNext` trước khi hoàn tất/lỗi. Thích hợp cho:

- Danh sách nhiều phần tử được tạo ra từ dữ liệu local.
- HTTP body biểu diễn stream phần tử mà decoder hỗ trợ, như NDJSON.
- Server-Sent Events (SSE) khi endpoint và media type phù hợp.
- Chuỗi nhiều request (nếu code sử dụng operator như `concatMap`/`flatMap`).

`Flux` **không tự chứng minh server đang stream từng phần tử**. Nếu upstream trả một JSON array lớn, decoder/transport có thể đọc và buffer theo cơ chế của codec. Muốn streaming thật phải có **hợp đồng media type, framing, decoder và giới hạn bộ nhớ** tương ứng.

### 2.3. Mono hay Flux không quyết định số HTTP calls

Số tín hiệu dữ liệu **không bằng** số HTTP requests:

| Publisher | Một subscription thường tạo bao nhiêu HTTP exchange? | Vì sao |
| --- | --- | --- |
| `bodyToMono(Product.class)` từ một GET | Một exchange | Nhận một response, decode tối đa một DTO |
| `bodyToFlux(Event.class)` từ một SSE endpoint | Một exchange kéo dài | Một response stream phát nhiều events |
| `Flux.fromIterable(ids).flatMap(id -> fetch(id))` | Nhiều exchanges | Mỗi id tạo một HTTP call riêng |
| `Mono.zip(callA, callB)` | Hai exchanges | Subscribe hai nguồn độc lập |
| `oneCall.retry(2)` | Có thể đến ba attempts | Retry **resubscribe** vào nguồn khi gặp lỗi |
| `oneCall.cache()` | Thường một subscription upstream cho nhiều subscriber trong đời cache | Chia sẻ/cache tín hiệu theo semantics của operator |

Các con số chỉ mô tả **pipeline thông thường**. Redirect, authentication challenge, retry nội bộ của transport hoặc chính sách gateway có thể làm **nhiều network attempts** diễn ra trong một HTTP Call logic. Cần đo bằng server/proxy thật.

## 3. Ba thời điểm: assembly, subscription, signal

### 3.1. Assembly time: xây mô tả công việc

```java
Mono<ProductDto> publisher = webClient.get()
        .uri("/v1/products/{id}", "42")
        .retrieve()
        .bodyToMono(ProductDto.class);
```

Ở **assembly time**, Java tạo pipeline và có thể thực hiện những xử lý đồng bộ như xây URI, kiểm tra tham số hoặc chạy code của lập trình viên khi tạo request spec. **Không có nghĩa mọi biểu thức ở đây đều hoãn tới subscription.** Ví dụ, lời gọi `tokenStore.currentToken()` được đặt trực tiếp khi xây header sẽ chạy ngay.

### 3.2. Subscription time: có người thực sự muốn kết quả

```java
publisher.subscribe(
        item -> System.out.println(item.id()),
        error -> System.err.println(error.getClass().getSimpleName()),
        () -> System.out.println("Completed"));
```

Lúc gọi `subscribe`, pipeline lạnh bắt đầu được thực thi, WebClient khởi động quá trình gửi HTTP request qua connector. Việc gửi **không nhất thiết hoàn thành ngay trong chính dòng gọi**: DNS, TCP/TLS, proxy, request body, response body và scheduler có thể tiếp tục bất đồng bộ.

### 3.3. Signal time: nhận dữ liệu, lỗi hoặc hoàn tất

Sau subscription, caller nhận một trong các chuỗi tín hiệu:

```text
Mono trả DTO:
  subscribe -> HTTP exchange -> onNext(ProductDto) -> onComplete

Mono rỗng (ví dụ 204):
  subscribe -> HTTP exchange -> onComplete

Mono lỗi (ví dụ 503 qua retrieve):
  subscribe -> HTTP exchange -> onError(WebClientResponseException)

Flux SSE:
  subscribe -> HTTP exchange -> onNext(event1) -> onNext(event2) ...
  (có thể tồn tại rất lâu cho tới cancel hoặc lỗi)
```

**Không kết luận “server xử lý xong” chỉ vì `onComplete` của một GET operation status**: HTTP request GET có thể hoàn tất với body `{"state":"RUNNING"}` trong khi job nghiệp vụ vẫn đang chạy. Ngược lại, `Mono` hoàn tất sau response `202 Accepted` chỉ chứng tỏ bước **tiếp nhận công việc** đã có phản hồi.

### 3.4. Sơ đồ thời gian

```mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng
    participant M as Mono / Flux pipeline
    participant W as WebClient connector
    participant API as API đích
    App->>M: Tạo publisher: get().retrieve().bodyToMono(...)
    Note over M,API: Thường chưa có request mạng ở bước assembly
    App->>M: subscribe() / block() / framework subscribe
    M->>W: Thực thi khi subscription
    W->>API: HTTP GET /products/42
    API-->>W: 200 + JSON
    W-->>M: Decode ProductDto
    M-->>App: onNext(ProductDto)
    M-->>App: onComplete()
```

## 4. “Cold Publisher”: mỗi subscription có thể gửi request mới

Pipeline WebClient được tạo theo cách thông thường là **cold**: công việc được thực hiện khi subscriber đăng ký, và **mỗi subscription độc lập có thể thực hiện HTTP exchange mới**.

```java
Mono<String> product = webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(String.class);

String first = product.block();  // Subscription #1: gửi HTTP GET
String second = product.block(); // Subscription #2: gửi HTTP GET lần nữa
```

Đừng hiểu rằng `product` đã “chứa sẵn response đầu tiên” sau lần `block()` đầu. Một `Mono` là biểu diễn pipeline. Muốn lưu kết quả phải sử dụng state/cache phù hợp và hiểu rõ lifecycle.

### 4.1. Một publisher, nhiều subscribers

```java
Mono<String> pipeline = webClient.get()
        .uri("/v1/config")
        .retrieve()
        .bodyToMono(String.class);

pipeline.subscribe(System.out::println);
pipeline.subscribe(System.out::println);
```

Trong cách dùng bình thường, đây là **hai subscriptions** và có thể gây **hai GET**. Chúng có thể chạy gần đồng thời. Nếu endpoint yêu cầu auth, mỗi request cần token hợp lệ; nếu server tính quota theo request, quota bị dùng hai lần.

Một trường hợp nguy hiểm hơn:

```java
Mono<Void> createOrder = webClient.post()
        .uri("/v1/orders")
        .bodyValue(order)
        .retrieve()
        .bodyToMono(Void.class);

createOrder.subscribe();
createOrder.subscribe();
```

Nếu API tạo đơn không có cơ chế idempotency, hai subscriptions có thể tạo **hai đơn hàng**. Tính “cold” là hữu ích cho lập trình nhưng phải được tính đến khi pipeline có **side effect**.

### 4.2. Cold khác hot

| Kiểu nguồn | Thời điểm bắt đầu | Mỗi subscriber thấy gì? | Ví dụ |
| --- | --- | --- | --- |
| **Cold** | Khi subscriber đăng ký | Thường thực hiện nguồn từ đầu | `WebClient...bodyToMono`, `Flux.defer(...)` |
| **Hot** | Có thể phát tín hiệu độc lập subscriber | Subscriber trễ có thể bỏ lỡ dữ liệu | Event source dùng `Sinks` hoặc nguồn external hot |
| **Cached/replayed** | Dựa vào operator và lần subscription đầu | Có thể chia sẻ kết quả trước đó | `Mono.cache()` |

Đây là các **semantics của publisher**, không phải thuộc tính tự động của HTTP request. Cùng một endpoint WebClient có thể trở thành nguồn được cache/chia sẻ sau khi dùng operator, nhưng bạn phải hiểu cache invalidation, security scope và thời gian sống.

## 5. Khi nào subscription thực sự xảy ra?

### 5.1. Gọi subscribe trực tiếp

```java
Disposable handle = publisher.subscribe(
        value -> logResult(value),
        error -> handleError(error));

// handle.dispose() có thể hủy subscription nếu còn hoạt động.
```

`Disposable` thuộc Reactor; hàm `logResult` và `handleError` là callback ứng dụng. Việc subscribe trực tiếp thường dành cho **ranh giới chủ động sở hữu công việc** (ví dụ một thành phần có lifecycle và cơ chế quản lý completion/cancellation). Không nên gọi `subscribe()` rải rác trong service rồi bỏ mặc lỗi và kết quả.

### 5.2. Gọi block

```java
ProductDto product = publisher.block();
```

`block()` **tạo subscription** và chờ tín hiệu kết thúc theo cách blocking. Chỉ phù hợp ở ranh giới imperative được phép chặn thread, ví dụ chương trình CLI hoặc adapter đồng bộ đã có ngân sách timeout. **Không gọi `block()` trên Reactor Netty event-loop / thread được đánh dấu non-blocking**: có thể gây lỗi hoặc làm nghẽn toàn bộ mô hình reactive.

Mỗi lần gọi `block()` là một subscription mới. `block(Duration)` có giới hạn thời gian chờ, nhưng không biến một workflow gồm nhiều HTTP Calls thành atomic hay tự xử lý retry.

### 5.3. Framework WebFlux là subscriber cuối

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ProductController {
    private final CatalogGateway gateway;

    public ProductController(CatalogGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/products/{id}")
    public Mono<ProductDto> product(@PathVariable String id) {
        return gateway.findById(id);
    }
}
```

Trong ứng dụng **Spring WebFlux**, framework sẽ subscribe vào publisher được trả về để viết HTTP response tới caller. Controller **không cần** và **không nên** tự `subscribe()` chỉ để “chắc chắn gọi API”.

Phản mẫu:

```java
@GetMapping("/unsafe/{id}")
public Mono<ProductDto> unsafe(@PathVariable String id) {
    Mono<ProductDto> pending = gateway.findById(id);
    pending.subscribe(); // HTTP call A, bị bỏ kết quả/lỗi.
    return pending;      // Framework subscribe tiếp -> HTTP call B.
}
```

Kết quả có thể là **hai requests tới upstream** trong khi chỉ có một request từ browser vào controller. Đây là một lỗi điều phối thường gặp khi chuyển từ mô hình imperative sang reactive.

### 5.4. StepVerifier cũng subscribe

```java
StepVerifier.create(gateway.findById("42"))
        .assertNext(p -> assertEquals("42", p.id()))
        .verifyComplete();
```

`StepVerifier` từ `reactor-test` tạo subscription trong quá trình kiểm thử. Chỉ viết `StepVerifier.create(mono)` chưa có nghĩa test đã chạy; các phương thức `verify...` mới kích hoạt phần xác minh phù hợp.

## 6. WebClient: đâu là bước định nghĩa exchange, đâu là bước gửi?

```java
WebClient api = WebClient.builder()
        .baseUrl("https://catalog.example.test")
        .build();

Mono<ProductDto> result = api.get()
        .uri("/v1/products/{id}", "42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .bodyToMono(ProductDto.class);
```

Thành phần:

| API | Vai trò | Tác động tại thời điểm gọi |
| --- | --- | --- |
| `WebClient.builder()` / `build()` | Tạo cấu hình client và connector | Có thể khởi tạo tài nguyên, không đồng nghĩa gửi một request API |
| `get()` / `post()` | Chọn HTTP method | Xây request spec |
| `uri(...)` | Chọn URI/template variables | Có thể resolve/encode URI lúc tạo spec |
| `header(...)` / `headers(...)` | Thiết lập request headers | Code tính giá trị header có thể chạy **ngay lúc assembly** |
| `retrieve()` | Chuẩn bị cách xử lý response, gồm status handling mặc định | Chưa tự biến exchange thành network call |
| `bodyToMono(...)` | Tạo publisher để decode body | Phần HTTP exchange được thực thi khi publisher được subscribe |
| `bodyToFlux(...)` | Tạo publisher cho nhiều phần tử | Đọc theo streaming/framing của media type và codec |
| `exchangeToMono(...)` / `exchangeToFlux(...)` | Chọn cách xử lý response theo status/header | Callback được gọi khi response có mặt trong exchange đã được subscribe |

Đặc biệt, **đừng nhầm “chưa phát HTTP request” với “không có code nào đã chạy”**. Các biểu thức Java đặt ngoài những operator lazy như `Mono.defer` chạy lúc tạo pipeline.

## 7. Bẫy thời điểm lấy access token và correlation ID

### 7.1. Token bị “đóng băng” ở assembly time

```java
String token = tokenProvider.currentToken(); // Chạy NGAY.

Mono<ProductDto> pending = webClient.get()
        .uri("/v1/products/42")
        .header("Authorization", "Bearer " + token)
        .retrieve()
        .bodyToMono(ProductDto.class);

// Nhiều phút sau mới subscribe; token có thể đã hết hạn.
```

Vấn đề không phải WebClient gửi request sớm; vấn đề là **ứng dụng lấy credential quá sớm**. Có thể refresh token trong thời gian chờ; publisher vẫn giữ giá trị cũ đã được truyền vào request spec.

### 7.2. Mono.defer để xây request khi subscribe

```java
public Mono<ProductDto> getProduct(String id) {
    return Mono.defer(() -> webClient.get()
            .uri("/v1/products/{id}", id)
            .headers(h -> h.setBearerAuth(tokenProvider.currentToken()))
            .retrieve()
            .bodyToMono(ProductDto.class));
}
```

Giá trị `tokenProvider.currentToken()` giờ được lấy **ở từng subscription**, không phải tại lúc method `getProduct` được gọi. Điều này giúp giảm stale token, nhưng không tự giải quyết việc:

- Token provider có thể phải gọi mạng để refresh.
- Nhiều subscriptions có thể cùng đòi refresh.
- Header vẫn phải được giới hạn theo đúng host/audience/tenant.
- Không được block event-loop trong `currentToken()`.

Nếu lấy token là công việc bất đồng bộ, hãy **compose** thay vì gọi một hàm blocking bên trong `defer`:

```java
public Mono<ProductDto> getProductWithAsyncToken(String id) {
    return tokenProvider.tokenMono()
            .flatMap(token -> webClient.get()
                    .uri("/v1/products/{id}", id)
                    .headers(h -> h.setBearerAuth(token))
                    .retrieve()
                    .bodyToMono(ProductDto.class));
}
```

Ở ví dụ, `tokenProvider.tokenMono()` là API giả định của ứng dụng, phải dùng chung cơ chế quản lý token và làm mới theo principal. `flatMap` nối việc nhận token với request, không cần gọi `subscribe` thủ công.

### 7.3. Reactor Context và dữ liệu theo từng lời gọi

Trong reactive pipeline, `ThreadLocal` không tự động đại diện đúng correlation/tenant context khi công việc di chuyển giữa các thread. Reactor có **`Context`** gắn với subscription.

```java
public Mono<String> fetchWithCorrelation(String id) {
    return Mono.deferContextual(context -> {
        String correlationId =
                context.getOrDefault("correlationId", "generated-if-absent");
        return webClient.get()
                .uri("/v1/products/{id}", id)
                .header("X-Correlation-ID", correlationId)
                .retrieve()
                .bodyToMono(String.class);
    });
}

Mono<String> operation = fetchWithCorrelation("42")
        .contextWrite(ctx -> ctx.put("correlationId", "req-42"));
```

Ví dụ trên minh họa dữ liệu gắn theo **subscription**. Với production, phải kiểm tra/giới hạn correlation ID và dùng cơ chế propagating tracing phù hợp (ví dụ W3C Trace Context qua công cụ quan sát được cấu hình). **Không** dùng correlation ID thay cho authentication, cũng không tự tin một header tenant do caller cung cấp là nguồn phân quyền.

## 8. bodyToMono: một HTTP response, tối đa một object

### 8.1. GET JSON

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public record ProductDto(String id, String name) {}

public final class CatalogGateway {
    private final WebClient api;

    public CatalogGateway(WebClient.Builder builder) {
        this.api = builder
                .baseUrl("https://catalog.example.test")
                .build();
    }

    public Mono<ProductDto> findById(String id) {
        return api.get()
                .uri("/v1/products/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(ProductDto.class);
    }
}
```

`findById` chỉ trả publisher cho caller. Ở Spring WebFlux controller, hãy **trả Mono** thay vì subscribe rồi chặn bằng `block()`.

### 8.2. Kết quả rỗng: 204 và Mono.empty

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

Với endpoint trả body rỗng, `bodyToMono(ProductDto.class)` thường hoàn tất mà **không phát DTO**. Nếu thiết kế API muốn “không thấy tài nguyên” chuyển thành một lỗi miền, phải phân loại dựa trên **HTTP status và contract**, không suy từ một `Mono.empty()` bất kỳ.

Ví dụ xử lý 204 minh bạch:

```java
public Mono<Void> deleteSession(String id) {
    return api.delete()
            .uri("/v1/sessions/{id}", id)
            .retrieve()
            .bodyToMono(Void.class);
}
```

Một `Mono<Void>` hoàn tất thành công thể hiện **HTTP exchange phù hợp đã hoàn tất**, không có giá trị `onNext`. Ở endpoint DELETE có side effect, timeout hoặc cancel giữa chừng không chứng minh server chưa xóa.

### 8.3. switchIfEmpty và defaultIfEmpty

```java
Mono<ProductDto> fallback = api.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .switchIfEmpty(Mono.error(
                new IllegalStateException("No response body")));
```

Mẫu trên phù hợp **chỉ khi hợp đồng nói body là bắt buộc**. Nếu endpoint có thể trả `204` hợp lệ, tự chuyển rỗng thành lỗi sẽ làm sai contract. Ngoài ra, tạo trực tiếp một fallback publisher phức tạp trong tham số `switchIfEmpty(...)` có thể chạy logic **assembly** quá sớm; nếu fallback có side effect khi khởi tạo, bọc trong `Mono.defer(...)`.

`defaultIfEmpty(value)` chỉ thay giá trị khi publisher rỗng; không biến một `onError` thành thành công. `onErrorResume` là một operator khác, dùng để xử lý lỗi có điều kiện.

## 9. bodyToFlux: từ body có nhiều phần tử tới dữ liệu streaming thật

`bodyToFlux(EventDto.class)` thường được dùng khi response chứa chuỗi phần tử mà codec/media type hỗ trợ.

### 9.1. Ví dụ NDJSON

```http
GET /v1/events HTTP/1.1
Host: events.example.test
Accept: application/x-ndjson
```

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson

{"id":"e1","kind":"CREATED"}
{"id":"e2","kind":"UPDATED"}
{"id":"e3","kind":"DELETED"}
```

Mỗi dòng là một JSON value độc lập. Ví dụ Java:

```java
import org.springframework.http.MediaType;
import reactor.core.publisher.Flux;

public record EventDto(String id, String kind) {}

public Flux<EventDto> streamEvents() {
    return webClient.get()
            .uri("/v1/events")
            .accept(MediaType.parseMediaType("application/x-ndjson"))
            .retrieve()
            .bodyToFlux(EventDto.class);
}
```

Một subscription vào `streamEvents()` thường tạo **một HTTP GET**, có thể phát nhiều `EventDto`. Nếu subscriber hủy sau ba events, client có thể cancel/đóng exchange trước khi server phát phần còn lại. **Cancellation không có nghĩa server đã hoàn tác công việc.**

### 9.2. Server-Sent Events

Với SSE, server gửi `text/event-stream` và các event được phân cách theo chuẩn SSE, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream

id: e1
event: stock
data: {"sku":"P-42","qty":10}

id: e2
event: stock
data: {"sku":"P-42","qty":9}

```

Spring có thể giải mã vào `ServerSentEvent<T>`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import reactor.core.publisher.Flux;

public Flux<ServerSentEvent<StockDto>> watchStock() {
    return webClient.get()
            .uri("/v1/stock/stream")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .retrieve()
            .bodyToFlux(new ParameterizedTypeReference<
                    ServerSentEvent<StockDto>>() {});
}
```

`StockDto` là DTO của ứng dụng. Trong thực tế cần đặt chính sách heartbeat, idle timeout, reconnect, resume cursor/`Last-Event-ID` và idempotent event processing theo hợp đồng của server.

### 9.3. Flux từ nhiều HTTP requests khác Flux của một response

```java
Flux<ProductDto> manyRequests = Flux.fromIterable(
        java.util.List.of("P-1", "P-2", "P-3"))
        .flatMap(id -> gateway.findById(id));
```

Ví dụ này tạo **ba HTTP GET** khi subscriber đăng ký, không phải một HTTP response có ba objects. `flatMap` có thể chạy đồng thời và **không đảm bảo giữ thứ tự** theo đầu vào; nếu cần bảo toàn thứ tự, cân nhắc `concatMap` hoặc `flatMapSequential`. Với danh sách rất dài, luôn giới hạn concurrency để không làm nghẽn HTTP connection pool hoặc upstream.

### 9.4. JSON array không mặc nhiên là streaming hữu ích

`bodyToFlux(ProductDto.class)` với `application/json` có thể hoạt động cho JSON array nếu codec hỗ trợ giải mã từng phần tử, nhưng **không nên giả định** server gửi dữ liệu kịp thời theo từng bản ghi hoặc proxy không buffer. Muốn latency theo event, dùng hợp đồng framing streaming (NDJSON/SSE) và kiểm thử với server cố ý trì hoãn từng chunk.

## 10. Operators có thể làm thay đổi số lần HTTP request

### 10.1. map không tự subscribe

```java
Mono<String> name = gateway.findById("42")
        .map(ProductDto::name)
        .map(String::toUpperCase);
```

Hai operator `map` chưa gửi request; chúng chỉ biến đổi tín hiệu khi subscription có mặt.

### 10.2. flatMap nối hai bước bất đồng bộ

```java
Mono<OrderDto> orderWithCustomer = customerClient.getCustomer("C-42")
        .flatMap(customer ->
                orderClient.findLatestOrder(customer.id()));
```

Publisher thứ hai chỉ được subscribe sau khi publisher thứ nhất phát customer. Không cần `customerClient.getCustomer(...).subscribe(...)` trong callback.

### 10.3. zip chạy các nguồn độc lập

```java
Mono<Tuple2<ProductDto, PriceDto>> combined = Mono.zip(
        catalogClient.findById("P-42"),
        priceClient.findPrice("P-42"));
```

Một subscription vào `combined` subscribe cả hai nguồn, thường gây **hai HTTP requests**. Nếu một nguồn rỗng, `zip` có thể hoàn tất không phát tuple và cancellation có thể ảnh hưởng nguồn còn lại; logic nghiệp vụ cần định nghĩa trường hợp thiếu dữ liệu thay vì mặc định đủ cả hai giá trị.

### 10.4. retry thực hiện resubscribe

```java
Mono<ProductDto> fetched = gateway.findById("42")
        .retry(2);
```

`retry(2)` có thể thực hiện **hai lần retry sau lần gọi ban đầu**, tức tới ba subscriptions/HTTP attempts ở pipeline đơn giản. Nó retry trên **mọi `onError`**, bao gồm HTTP 400/401/403 nếu chưa lọc; do đó mẫu này **không thích hợp làm cấu hình production**.

Ví dụ giới hạn retry cho **GET** và HTTP 429/503:

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.util.retry.Retry;

Mono<ProductDto> safeRead = gateway.findById("42")
        .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
                .filter(error -> {
                    if (error instanceof WebClientResponseException ex) {
                        int status = ex.getStatusCode().value();
                        return status == 429 || status == 503;
                    }
                    return false;
                }));
```

Ví dụ có **bộ lọc theo status**, nhưng vẫn chưa đọc `Retry-After`, chưa gắn deadline tổng, jitter policy đầy đủ hay giới hạn retry từ các tầng gateway/mesh. **Không sao chép nguyên policy GET này sang POST có side effect**.

### 10.5. repeat có thể phát lại cả request khi hoàn tất

```java
Mono<ProductDto> once = gateway.findById("42");
Flux<ProductDto> repeated = once.repeat(2);
```

`repeat(2)` phát lại nguồn khi nó **hoàn tất**, không phải khi lỗi. Với nguồn lạnh WebClient, có thể tạo **tới ba HTTP requests**. Đừng dùng `repeat` để “đọc lại một DTO đã có” nếu bạn chỉ cần sử dụng cùng một kết quả.

### 10.6. cache() và share() không miễn phí

```java
Mono<ProductDto> cached = gateway.findById("42").cache();

Mono<ProductDto> firstUser = cached;
Mono<ProductDto> secondUser = cached;
```

Khi `cached` được subscribe lần đầu, nó lấy dữ liệu từ upstream và lưu tín hiệu để các subscriber sau có thể sử dụng lại. Cần hiểu rõ:

- `cache()` có thể lưu cả **giá trị, completion rỗng và error signal**. Một lỗi 503 bị cache vô thời hạn là nguy cơ lớn nếu không có TTL/invalidating policy.
- Cache không được dùng chung giữa tenant/user khác nhau nếu response chứa thông tin theo principal.
- Kết quả có thể trở nên cũ; đặc biệt không cache thông tin số dư, token hoặc trạng thái job khi hợp đồng không cho phép.
- Cache một POST có side effect **không phải** là cơ chế idempotency trên server.
- `share()`/các biến thể replay có ngữ nghĩa subscriber/lifecycle khác `cache()`; phải test rõ một hay nhiều subscriptions và cancellation.

Chỉ cache khi nhu cầu dữ liệu và thời hạn lưu đã được xác định. Không dùng `cache()` như bản vá tổng quát để che một lỗi subscribe trùng từ kiến trúc ứng dụng.

## 11. Ngăn side effect chạy hai lần

### 11.1. Sai: gọi subscribe bên trong service rồi trả Mono khác

```java
public Mono<OrderDto> placeOrder(OrderRequest input) {
    Mono<OrderDto> creation = orderApi.create(input);
    creation.subscribe(); // Side effect A.
    return creation;      // Caller subscribe tiếp -> Side effect B.
}
```

Đây là một **phản mẫu nghiêm trọng** cho POST tạo đơn hàng. Cách đúng ở tầng service:

```java
public Mono<OrderDto> placeOrder(OrderRequest input) {
    return orderApi.create(input)
            .doOnNext(order ->
                    auditLogger.recordResult(order.id()));
}
```

Tuy nhiên, `doOnNext` cũng chạy mỗi lần publisher được subscribe và có thể chạy lại khi retry. Nếu ghi audit log có side effect yêu cầu exactly-once, cần thiết kế idempotency hoặc cơ chế ghi phù hợp ở phía dữ liệu; **`doOnNext` không đảm bảo exactly-once**.

### 11.2. POST retry do 401, 503 hoặc timeout

HTTP request tạo resource:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-operation-42

{"sku":"P-42","quantity":2}
```

Nếu response bị mất sau khi server đã xử lý, client **không biết** đơn hàng đã được tạo hay chưa. `retryWhen` có thể resubscribe và gửi lại POST. Chỉ an toàn khi hợp đồng API bảo đảm idempotency theo một khóa ổn định hoặc có cơ chế đối soát.

Với `202 Accepted`, body thường chứa operation ID/status URL. HTTP Mono hoàn tất không có nghĩa job hoàn tất: đừng retry POST chỉ để “đợi tới 200”. Hãy tạo pipeline **theo dõi operation** bằng các GET theo policy riêng, với deadline và giới hạn polling.

### 11.3. Một pipeline 202 + polling minh họa

```java
public Mono<ReportResult> generateReport(ReportRequest request) {
    return reportsClient.submit(request)          // Mono<Operation>
            .flatMap(operation -> pollUntilDone(
                    operation.id()))              // Mono<ReportResult>
            .timeout(Duration.ofMinutes(2));
}
```

`submit`, `pollUntilDone` và các DTO là API/kiểu do ứng dụng phải định nghĩa. Ví dụ cho thấy **tạo một workflow Mono** để caller subscribe một lần; chưa cài polling/backoff, trạng thái FAILED/CANCELLED, 429 hay deduplication. `timeout` trên Mono tổng hợp là deadline cho publisher tổng, không thay thế HTTP connect/response timeout của từng lần gọi.

## 12. Đọc và phân loại lỗi HTTP đúng lúc

### 12.1. retrieve() và lỗi 4xx/5xx

```java
Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/42")
        .retrieve()
        .bodyToMono(ProductDto.class);
```

Với `retrieve()`, mặc định nhiều response HTTP `4xx`/`5xx` được chuyển thành **error signal** tương ứng, thường là `WebClientResponseException`, khi publisher đã được subscribe. Khác với `HttpClient.send` của JDK (trả `HttpResponse` cho 4xx/5xx), WebClient có chính sách status handler mức cao.

```java
Mono<ProductDto> handled = result
        .onErrorResume(WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
```

Chỉ dùng cách này khi **404 theo contract nghĩa là không tồn tại tài nguyên**. Không nên biến mọi lỗi thành `Mono.empty()` vì sẽ che `401`, `429`, `503` hoặc lỗi mapping DTO.

### 12.2. exchangeToMono: kiểm soát status trước khi giải mã

```java
import org.springframework.http.HttpStatusCode;
import reactor.core.publisher.Mono;

public Mono<ProductDto> findProduct(String id) {
    return webClient.get()
            .uri("/v1/products/{id}", id)
            .exchangeToMono(response -> {
                HttpStatusCode status = response.statusCode();
                if (status.is2xxSuccessful()) {
                    return response.bodyToMono(ProductDto.class);
                }
                if (status.value() == 404) {
                    return Mono.empty();
                }
                return response.createException()
                        .flatMap(Mono::error);
            });
}
```

`exchangeToMono` cho phép ứng dụng chọn nhánh dựa trên **status thực tế** và body. WebClient quản lý việc giải phóng body khi callback trả publisher và publisher đó kết thúc; tuy nhiên, bạn vẫn phải **xử lý/giải mã trong phạm vi hợp lệ**, không lưu `ClientResponse` hoặc data buffer để đọc tùy tiện về sau.

Nếu body là Problem Details `application/problem+json` hoặc JSON vendor, đọc theo **Content-Type và hợp đồng**, không dựa vào chuỗi `detail` để xác định retry. Với response 204, việc chuyển `bodyToMono(ProductDto.class)` thành rỗng có thể hợp lệ; hợp đồng nào đòi body bắt buộc phải tự nêu lỗi.

### 12.3. Mất HTTP response không phải lỗi HTTP status

`WebClientResponseException` mang status/headers/body của response lỗi đã nhận. `WebClientRequestException` thường biểu thị lỗi ở tầng request/transport như DNS/TCP/TLS. Một lỗi timeout cũng có thể xuất hiện dưới dạng Reactor `TimeoutException` do operator `timeout`.

| Quan sát | Có HTTP response chắc chắn? | Quyết định |
| --- | --- | --- |
| `401` | Có | Kiểm tra token/challenge; không retry vô hạn |
| `403` | Có | Kiểm tra quyền, scope/tenant |
| `429` + `Retry-After` | Có | Giảm tải, backoff theo policy |
| `503` + Problem Details | Có | Retry có điều kiện nếu an toàn, giới hạn deadline |
| Connect timeout trước khi gửi request | Không có response | Phân loại transport, điều tra DNS/proxy/TLS |
| Reset sau khi gửi POST | Kết quả nghiệp vụ không chắc chắn | **Outcome unknown**, dùng idempotency/đối soát |
| `timeout(Duration)` ở client | Publisher không hoàn tất kịp | Cancel subscription; không kết luận server đã hủy công việc |

## 13. Timeout: subscription, request và deadline tổng

Có ít nhất ba lớp ngân sách cần tách:

1. **Connection/response timeout của transport:** cấu hình connector, ví dụ Reactor Netty `HttpClient`; giới hạn các pha mạng theo API của transport.
2. **Reactor timeout operator:** `Mono.timeout(Duration)` hoặc `Flux.timeout(Duration)`; kích hoạt lỗi và hủy subscription nếu không nhận tín hiệu theo semantics của operator.
3. **Deadline workflow:** tổng thời gian một thao tác nghiệp vụ, bao gồm refresh token, POST/GET, retry/backoff và polling.

Ví dụ Reactor Netty:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(5));

WebClient api = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(netty))
        .baseUrl("https://api.example.test")
        .build();

Mono<String> call = api.get()
        .uri("/v1/status")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(8));
```

`responseTimeout` của Reactor Netty và `Mono.timeout` không phải cùng một khái niệm. `Mono.timeout` ở ví dụ giới hạn chờ tín hiệu từ pipeline Mono và hủy subscription nếu quá thời gian theo semantics Reactor. Với `Flux` streaming lâu dài, overload `timeout(Duration)` thông thường giới hạn **khoảng im lặng giữa các tín hiệu**, không nhất thiết giới hạn **tổng tuổi đời** của stream; cần thiết kế deadline riêng nếu muốn dừng SSE sau một giờ.

### 13.1. Reactor timeout không chứng minh server chưa xử lý

```mermaid
sequenceDiagram
    participant C as Caller
    participant W as WebClient
    participant S as Upstream
    C->>W: Subscribe POST /orders
    W->>S: Gửi body tạo order
    S->>S: Lưu order-8431
    Note over C,W: Mono.timeout hết hạn
    W-->>C: onError(TimeoutException)
    Note over C,S: Không thể suy luận order chưa được lưu
    S--xW: Response 201 tới muộn / connection đã đóng
```

Hủy subscription là hành động ở **phía caller/transport**, không phải transaction rollback được bảo đảm tại server. Nếu POST có side effect, chỉ retry khi có idempotency key được upstream hỗ trợ hoặc cơ chế tra cứu/đối soát.

## 14. Cancellation và backpressure trong Flux HTTP streaming

### 14.1. take(n) hủy phần còn lại

```java
Flux<EventDto> firstThree = webClient.get()
        .uri("/v1/events")
        .retrieve()
        .bodyToFlux(EventDto.class)
        .take(3);
```

Khi subscriber nhận đủ ba elements và `take(3)` kết thúc, pipeline có thể **cancel upstream subscription**. Tùy transport và trạng thái body, kết nối có thể bị đóng hoặc giải phóng theo cơ chế cụ thể. Đừng giả định socket luôn được đưa về pool để tái sử dụng, cũng đừng giả định server dừng lập tức.

### 14.2. Backpressure điều khiển nhu cầu downstream

Trong Reactive Streams, subscriber có thể yêu cầu `n` phần tử thông qua `Subscription.request(n)`. Reactor operators truyền nhu cầu upstream theo quy tắc riêng; một số operator có **prefetch/buffering**. Transport HTTP, TCP, codec và server cũng có buffers.

Vì vậy:

- `request(1)` **không đảm bảo** server chỉ gửi đúng một dòng qua mạng trước khi đợi.
- Với `Flux.fromIterable(ids).flatMap(fetch)`, lượng request HTTP phụ thuộc concurrency/prefetch của operator.
- Cần giới hạn số request đồng thời, kích thước body/codec buffer, độ dài queue và thời gian sống của stream.
- `onBackpressureBuffer` có thể dồn dữ liệu vào bộ nhớ; **không dùng bộ đệm vô hạn** để chữa nghẽn consumer.
- Với `DataBuffer` trực tiếp, ứng dụng phải chú ý quyền sở hữu và `DataBufferUtils.release(...)` theo hợp đồng framework khi tự xử lý buffer; memory leak trên Netty có thể nghiêm trọng.

### 14.3. Giới hạn concurrency khi gọi nhiều HTTP endpoints

```java
Flux<ProductDto> products = Flux.fromIterable(productIds)
        .flatMap(id -> catalogClient.findById(id), 8);
```

Tham số `8` giới hạn số publisher inner được subscribe đồng thời theo hợp đồng operator này, giúp giảm nguy cơ gửi hàng trăm HTTP calls cùng lúc. Nhưng giới hạn tổng thật còn phụ thuộc bao nhiêu request có trong hệ thống, connection pool, retry và các operator khác. Cần thêm bulkhead/rate limit ở tầng dịch vụ khi thích hợp.

### 14.4. Một request response lớn khác nhiều request nhỏ

Một `Flux<EventDto>` từ NDJSON **một kết nối dài** có rủi ro chiếm tài nguyên lâu. Một `Flux.fromIterable(...).flatMap(...)` chứa hàng trăm `Mono<ProductDto>` lại có rủi ro **bùng số HTTP connections/requests**. Hai tình huống cần giới hạn và metrics khác nhau, không thể dùng một giá trị `flatMap` concurrency để giải quyết mọi loại tải.

## 15. Scheduler và blocking: WebClient không tự biến mọi code thành non-blocking

Reactor `subscribeOn(...)` và `publishOn(...)` điều khiển nơi thực thi một số phần của chuỗi publisher, không tự chuyển I/O blocking trong thư viện bất kỳ thành non-blocking. Reactor Netty sử dụng event-loop để xử lý network I/O; việc gọi hàm blocking nặng trên event-loop có thể làm giảm thông lượng của nhiều request khác.

### 15.1. Không block trong đường xử lý WebFlux

Phản mẫu:

```java
public Mono<ProductDto> unsafe(String id) {
    ProductDto product = webClient.get()
            .uri("/v1/products/{id}", id)
            .retrieve()
            .bodyToMono(ProductDto.class)
            .block(); // Blocking ngay trong đường reactive.

    return Mono.just(product);
}
```

Code trên vừa chặn thread, vừa có thể phát HTTP exchange **trước khi caller subscribe vào Mono được trả về**, làm mất tính lazy mong muốn. Nếu `block()` được gọi trên non-blocking thread, Reactor có thể ném exception.

Đúng hơn:

```java
public Mono<ProductDto> safe(String id) {
    return webClient.get()
            .uri("/v1/products/{id}", id)
            .retrieve()
            .bodyToMono(ProductDto.class);
}
```

### 15.2. Nếu buộc phải gọi API blocking trong pipeline

Ví dụ một thư viện legacy thực hiện blocking I/O:

```java
import reactor.core.scheduler.Schedulers;

Mono<String> legacyResult = Mono.fromCallable(() ->
        legacyBlockingClient.fetchValue())
        .subscribeOn(Schedulers.boundedElastic());
```

`boundedElastic` là lựa chọn phù hợp để cô lập **một số công việc blocking cần thiết** với giới hạn thread/queue, không phải giấy phép chạy vô hạn. Mục tiêu ở đây là *bọc API blocking*, không phải đặt `subscribeOn(boundedElastic())` lên mọi WebClient request — WebClient dùng connector non-blocking không đòi chuyển nguyên pipeline sang worker blocking.

## 16. Quan sát thời điểm subscription và HTTP exchange

Các hooks Reactor giúp nhận biết khi pipeline được subscribe/hoàn tất:

```java
Mono<ProductDto> traced = gateway.findById("42")
        .doOnSubscribe(s -> metrics.increment("product_lookup_subscribed"))
        .doOnNext(p -> metrics.increment("product_lookup_value"))
        .doOnError(e -> metrics.increment("product_lookup_error"))
        .doFinally(signalType ->
                metrics.increment("product_lookup_terminated"));
```

`metrics` là thành phần giả định của ứng dụng. Hook `doOnSubscribe` chạy **mỗi subscription**, nên metric có thể tăng dù transport chưa thiết lập được kết nối; đừng gọi nó “requests actually sent” mà không kiểm chứng.

### 16.1. Phân biệt logical request, subscription, network attempts

| Đại lượng | Đếm cái gì? | Vì sao khác nhau? |
| --- | --- | --- |
| Logical operation | Một hành động nghiệp vụ, ví dụ tạo một đơn | Có thể gồm token refresh, POST, polling |
| Reactor subscriptions | Mỗi lần có subscriber trên publisher | Có thể nhiều hơn logical operation do subscribe trùng |
| HTTP exchanges/attempts | Request thực đi qua connector/proxy | Retry, redirect, auth challenge có thể tạo nhiều attempts |
| HTTP responses | Response đã nhận | Connect timeout không tạo HTTP response |
| Final business completion | Đơn tạo thành công, job hoàn tất | `202` không phải kết quả cuối của job |

Khi điều tra “một người dùng click một lần nhưng origin thấy ba requests”, kiểm tra lần lượt:

1. Controller/service có gọi `subscribe()` rồi **trả cùng Mono** cho framework subscribe tiếp không?
2. Có `block()` nhiều lần trên publisher lạnh không?
3. Có `retry`/`repeat`/`repeatWhen`, hoặc một operator gây resubscribe không?
4. Có redirect/401 challenge ở WebClient connector, gateway hoặc mesh không?
5. Có nhiều caller cùng subscribe vào publisher được chia sẻ sai scope không?
6. Có cơ chế đối soát/idempotency nếu các requests đó chứa side effect không?

Để nối log giữa các hop, dùng tracing/correlation context chuẩn của ứng dụng; tránh log Authorization, cookie, payload nhạy cảm hoặc đưa request ID riêng từng request vào **metric labels** có cardinality cao.

### 16.2. Instrumentation phải phân biệt empty và error

Một `Mono<Void>` hoàn tất mà không `onNext` không phải lỗi. `doOnSuccess` của Mono có thể được gọi với giá trị null khi Mono hoàn tất rỗng; không dereference null trong callback. Dùng `doOnError`/`doFinally` và status metrics để biết chính xác HTTP response 204 có thành công không, thay vì đếm số `onNext` làm success rate.

## 17. Kiểm thử khi nào request xuất hiện trên wire

Một unit test chỉ xác minh method `findById` trả non-null `Mono` **không kiểm tra HTTP call**. Cần một server test để đếm request đã nhận, cùng `StepVerifier` tạo subscription.

Trong các ví dụ dưới, `MockWebServer` của OkHttp 4.x được dùng làm server cục bộ, với package `okhttp3.mockwebserver`. Cần dependency test `reactor-test` và `mockwebserver` tương thích phiên bản; trong một số dòng OkHttp 5, package test khác (ví dụ `mockwebserver3`). Các đoạn minh họa không kết nối Internet.

### 17.1. Test: tạo Mono chưa gửi request

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientSubscriptionTest {
    record ItemDto(String id) {}

    @Test
    void webClientRequestIsDeferredUntilSubscription() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .addHeader("Content-Type", "application/json")
                .setBody("{\"id\":\"42\"}"));
        server.start();
        try {
            WebClient api = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<ItemDto> publisher = api.get()
                    .uri("/items/42")
                    .retrieve()
                    .bodyToMono(ItemDto.class);

            // Đã tạo pipeline, nhưng chưa subscribe.
            assertEquals(0, server.getRequestCount());

            StepVerifier.create(publisher)
                    .assertNext(item -> assertEquals("42", item.id()))
                    .verifyComplete();

            // StepVerifier đã subscribe và nhận đúng một HTTP GET.
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

### 17.2. Test: hai subscriptions tạo hai requests

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientColdPublisherTest {
    @Test
    void twoSubscriptionsProduceTwoHttpCalls() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setBody("first"));
        server.enqueue(new MockResponse().setBody("second"));
        server.start();
        try {
            WebClient api = WebClient.create(
                    server.url("/").toString());

            Mono<String> cold = api.get()
                    .uri("/value")
                    .retrieve()
                    .bodyToMono(String.class);

            StepVerifier.create(cold)
                    .expectNext("first")
                    .verifyComplete();
            StepVerifier.create(cold)
                    .expectNext("second")
                    .verifyComplete();

            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Nếu phía server trả dữ liệu động, hai subscribers có thể nhận **hai kết quả khác nhau**. Với endpoint có side effect, sự khác biệt không chỉ ở dữ liệu mà còn ở số lần thực thi nghiệp vụ.

### 17.3. Test: GET 503 retry một lần, nhưng 400 không retry

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class WebClientRetrySubscriptionTest {
    @Test
    void retryResubscribesOnlyForChosenStatus() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse().setResponseCode(503)
                .setBody("unavailable"));
        server.enqueue(new MockResponse().setResponseCode(200)
                .setBody("healthy"));
        server.start();
        try {
            WebClient api = WebClient.create(
                    server.url("/").toString());

            var source = api.get().uri("/health")
                    .retrieve().bodyToMono(String.class)
                    .retryWhen(Retry.fixedDelay(1,
                            Duration.ofMillis(10))
                            .filter(error ->
                                    error instanceof WebClientResponseException ex
                                    && ex.getStatusCode().value() == 503));

            StepVerifier.create(source)
                    .expectNext("healthy")
                    .verifyComplete();
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test này **chứng minh resubscription** và đếm hai HTTP attempts. Đây không phải policy đầy đủ cho production: `Retry-After`, jitter, deadline và giới hạn nhiều tầng chưa được tích hợp.

### 17.4. Ma trận kiểm thử cho Mono, Flux và subscription

| Kịch bản | Input/fixture | Kỳ vọng |
| --- | --- | --- |
| Không subscription | Tạo Mono rồi không gọi terminal operation | Server nhận **0 request** |
| Một subscription | `StepVerifier.verifyComplete()` hoặc framework subscribe | Server nhận **1 request** bình thường |
| Hai subscriptions | Cùng một Mono lạnh, hai `verify` | Server nhận **2 requests** |
| Một Mono cached | `cache()` và hai subscribers | Số upstream subscriptions theo cache semantics, không tăng không kiểm soát |
| `Mono.defer` | Token store đổi giá trị giữa hai subscriptions | Header đọc token tại subscription, không bị đóng băng |
| `retry(2)` | Server trả 503 rồi 200 | Số requests/attempts đúng policy |
| `repeat(2)` | Server trả 200 ba lần | Lặp nguồn khi complete, không phải đọc lại cached value |
| 204 No Content | Response không body | `Mono<Void>` hoàn tất, không ném lỗi parse |
| 401/403 | Response có error body | Lỗi được phân loại; không retry vô hạn |
| 429 + Retry-After | Header hợp lệ | Backoff theo contract và deadline |
| SSE stream | Event chậm hoặc không bao giờ complete | Subscriber nhận events; cancel giải phóng tài nguyên |
| NDJSON | Nhiều dòng JSON | `Flux<EventDto>` phát từng phần tử theo codec |
| 200 body lớn | Nhiều MB/chunked | Có giới hạn codec/buffer; không OOM |
| Flux flatMap số lượng lớn | 1.000 IDs | Giới hạn concurrent HTTP requests |
| Timeout trước headers | Server delay | Timeout được phân loại; không giả lập HTTP status |
| Timeout sau POST side effect | Origin xử lý rồi cắt response | Outcome unknown; không retry mù |
| Redirect cross-origin | 302/307 sang host khác | Không rò token/cookie; không đổi method/body sai |
| Context propagation | Hai subscribers có correlation ID khác | Header đúng theo từng subscription |
| Không có error callback | Mono lỗi được subscribe thủ công | Test phát hiện unhandled errors; tránh fire-and-forget |

## 18. Những lỗi thiết kế thường gặp

### 18.1. “Tôi gọi bodyToMono rồi nhưng server không thấy request”

**Nguyên nhân:** code mới xây publisher; không có subscriber. **Cách sửa:** trả Mono tới ranh giới WebFlux hoặc compose vào publisher được caller subscribe; không thêm `subscribe()` tùy tiện trong mỗi service.

### 18.2. “Cùng một Mono nhưng upstream nhận hai requests”

**Nguyên nhân có thể:** gọi `block()` hai lần, `subscribe()` và return cùng Mono, hoặc retry/repeat. **Cách sửa:** xác định owner của subscription, kiểm tra operator làm resubscribe và chỉ cache/chia sẻ khi an toàn về dữ liệu, principal và TTL.

### 18.3. “Token sắp hết hạn dù tôi chỉ gửi khi cần”

**Nguyên nhân:** token được đọc ở assembly time hoặc cache quá lâu. **Cách sửa:** dùng `Mono.defer` hoặc token Mono được compose để nhận token đúng thời điểm, kết hợp refresh có giới hạn và bảo vệ scope/audience.

### 18.4. “Flux có backpressure nhưng bộ nhớ vẫn tăng”

**Nguyên nhân:** JSON decoder/gateway buffer, `collectList()` trên stream vô hạn, `onBackpressureBuffer` không giới hạn, hoặc `DataBuffer` chưa release. **Cách sửa:** đo memory/netty buffer metrics, dùng media type streaming, giới hạn codec buffer và concurrency, xử lý DataBuffer ownership.

### 18.5. “timeout() rồi mà server vẫn tạo giao dịch”

**Nguyên nhân:** cancellation ở client không rollback side effect đã bắt đầu phía server. **Cách sửa:** dùng idempotency key và endpoint tra cứu/đối soát; không retry POST chỉ vì `TimeoutException`.

### 18.6. “WebClient dùng rất nhiều threads”

**Nguyên nhân có thể:** tự gọi `block()`, bọc nhiều tác vụ blocking bằng scheduler tùy tiện, tạo `WebClient`/`HttpClient` hoặc event-loop resources mới theo request. **Cách sửa:** tái sử dụng client/connector, tránh block event-loop, quản lý lifecycle và đo số connection/queue/threads.

### 18.7. “Tôi đã subscribe nhưng exception không tới controller”

**Nguyên nhân:** service tạo một subscription **tách khỏi publisher trả về**. Lỗi đi vào error callback riêng hoặc không được xử lý, không nằm trong luồng response của caller. **Cách sửa:** trả và compose publisher để lỗi truyền theo cùng subscription; map lỗi tại adapter và đưa ra contract API phù hợp.

## 19. Bài tập tình huống

### Bài 1 — Vì sao không có HTTP request?

```java
public Mono<Void> notifyUser(String id) {
    webClient.post().uri("/notify/{id}", id)
            .retrieve().bodyToMono(Void.class);
    return Mono.empty();
}
```

**Câu hỏi:** Nếu controller trả `notifyUser("42")`, upstream có nhận POST không?

**Hướng giải:** Không, vì publisher thực hiện POST bị tạo rồi **bỏ đi**. Controller chỉ trả `Mono.empty()`, nên chỉ publisher rỗng được subscribe. Sửa bằng cách **trả trực tiếp** WebClient Mono hoặc compose nó:

```java
public Mono<Void> notifyUser(String id) {
    return webClient.post()
            .uri("/notify/{id}", id)
            .retrieve()
            .bodyToMono(Void.class);
}
```

### Bài 2 — Có bao nhiêu HTTP GET?

```java
Mono<String> one = client.get().uri("/value")
        .retrieve().bodyToMono(String.class);

Mono<String> two = Mono.zip(one, one)
        .map(pair -> pair.getT1() + pair.getT2());
```

**Câu hỏi:** Một subscription vào `two` thường tạo bao nhiêu GET?

**Hướng giải:** `zip` subscribe **hai lần** vào cùng nguồn `one` lạnh, nên bình thường tạo **hai GET**. Nếu thực sự muốn cùng một giá trị được dùng hai lần, hãy map một lần:

```java
Mono<String> combined = one.map(value -> value + value);
```

Không thêm `cache()` một cách máy móc cho dữ liệu theo user/tenant.

### Bài 3 — Một POST bị gửi lại sau timeout

Người dùng thanh toán một lần, WebClient POST nhận timeout. Ứng dụng gắn `retry(3)`, upstream có bốn giao dịch.

**Hướng giải:** `retry` có thể resubscribe nguồn lạnh và **phát lại POST**. Timeout không chứng minh server chưa xử lý. Phải giới hạn attempt, chỉ retry theo hợp đồng idempotency, giữ một `Idempotency-Key` ổn định và đối soát nếu outcome unknown.

### Bài 4 — Vì sao WebClient bị gọi trước khi subscribe?

```java
public Mono<ProductDto> get(String id) {
    String token = remoteBlockingTokenService.fetch();
    return webClient.get()
            .uri("/products/{id}", id)
            .header("Authorization", "Bearer " + token)
            .retrieve().bodyToMono(ProductDto.class);
}
```

**Hướng giải:** Lời gọi lấy token là **code Java chạy ở assembly time**, không được WebClient hoãn tự động. Chuyển sang token Mono và `flatMap`, hoặc `Mono.defer` nếu logic lấy token thực sự không chặn; không gọi blocking token service ngay trên event-loop.

### Bài 5 — Polling một job trả 200 liên tục

`POST /reports` trả `202 Accepted` và `operationId`. `GET /operations/{id}` trả `200 OK {"state":"RUNNING"}` trong 50 giây.

**Hướng giải:** Mỗi GET thành công chỉ xác nhận *truy vấn trạng thái* thành công. Không lấy `onComplete` của GET làm kết quả cuối của job. Thiết kế polling Mono/Flux với backoff, deadline và trạng thái kết thúc `SUCCEEDED`/`FAILED`/`CANCELLED` theo contract; giới hạn concurrency và tránh polling khi client đã cancel.

### Bài 6 — Flux streaming nhưng consumer chỉ cần ba events

Client dùng `take(3)`, sau ba events upstream vẫn tiếp tục xử lý một loạt công việc.

**Hướng giải:** `take(3)` có thể cancel publisher phía client; nó không phải lệnh hủy business job ở origin. Nếu cần hủy công việc, phải có API cancellation riêng và contract xử lý khi đang chạy.

## 20. Checklist đưa WebClient publisher vào production

- [ ] Biết `Mono` có thể rỗng, phát một giá trị hoặc lỗi; `Flux` có thể phát nhiều giá trị hoặc sống lâu.
- [ ] Phân biệt assembly time với subscription time và signal time.
- [ ] Không cho rằng `retrieve().bodyToMono(...)` đã gửi request trước khi có subscriber.
- [ ] Mỗi HTTP side effect có **owner subscription** rõ ràng; service không `subscribe()` rồi trả cùng publisher cho framework.
- [ ] Không gọi `block()` trên Reactor Netty event-loop; chỉ dùng ở ranh giới imperative có kiểm soát.
- [ ] Biết mỗi `block()`/`subscribe()` vào cold publisher có thể tạo một HTTP request mới.
- [ ] Đã kiểm tra các operators `retry`, `repeat`, `zip`, `flatMap`, `cache` và `share` về số nguồn được subscribe.
- [ ] Với POST/PUT/DELETE có side effect, thiết kế idempotency/đối soát; không retry mù sau timeout/reset.
- [ ] Dùng `Mono.defer` hoặc compose token publisher nếu credential phải được đọc tại subscription time.
- [ ] Giữ auth, correlation/trace context và security principal đúng theo mỗi subscriber; không chia sẻ cache/token sai tenant.
- [ ] Phân loại 2xx/202/204, 4xx/5xx, Problem Details và transport exception theo contract.
- [ ] Đặt timeout ở connector và deadline cho workflow; hiểu cancellation không rollback server transaction.
- [ ] Flux streaming dùng framing/media type phù hợp, giới hạn body/buffer/concurrency và quản lý `DataBuffer`.
- [ ] Tái sử dụng WebClient/connector, cấu hình proxy/TLS/pool, không tạo tài nguyên mạng mới theo mỗi request.
- [ ] Đo logical operation, subscriptions, HTTP attempts, retries và final business outcomes riêng biệt.
- [ ] Không ghi bearer token, cookie, refresh token hoặc PII vào log/trace/metrics.
- [ ] Có `StepVerifier` và HTTP mock server tests chứng minh 0 request trước subscribe, 1 request sau subscribe, 2 requests sau hai subscriptions.
- [ ] Kiểm thử retry/cancellation, 401/429/503, 204 empty, SSE/NDJSON, timeout, reset sau POST, cross-origin redirects và load.

**Kết luận:** Với Spring WebClient, `Mono` và `Flux` trước hết là **mô tả một pipeline phản ứng**; thông thường HTTP exchange chỉ bắt đầu khi publisher được **subscribe**. Vì publisher lạnh có thể chạy lại trên mỗi subscription, việc gọi `subscribe`, `block`, `retry` hoặc `repeat` không đơn thuần là thao tác với dữ liệu — chúng có thể **tạo thêm network requests và side effects**. Thiết kế một HTTP client tin cậy đòi hỏi một owner subscription rõ ràng, khả năng compose không blocking, kiểm soát auth/timeout/retry/cancellation và test đếm **request thật** ở upstream.
