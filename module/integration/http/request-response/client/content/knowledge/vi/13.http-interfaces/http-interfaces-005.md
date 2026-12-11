# RestClientAdapter, WebClientAdapter và kiểm tra khả năng theo phiên bản

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu không chỉ là gửi đúng method, URI, headers và body; còn phải chọn HTTP engine phù hợp, xác thực, phân loại phản hồi/lỗi, thiết lập timeout, retry, quản lý connection và kiểm thử các trạng thái mạng bất thường. **Spring HTTP Interface** cho phép mô tả hợp đồng gọi dịch vụ bằng Java interface có annotation `@HttpExchange`, rồi tạo client proxy bằng `HttpServiceProxyFactory`. Hai adapter thường được sử dụng là **`RestClientAdapter`** (đồng bộ) và **`WebClientAdapter`** (reactive).

Vấn đề cần đặc biệt quan tâm là **khả năng theo phiên bản Spring Framework**. `@HttpExchange` xuất hiện trước `RestClientAdapter`; các factory methods và interface nền của adapter cũng đã thay đổi giữa Spring 6.0, 6.1, 6.2 và các nhánh sau. Code tìm được trên blog không nhất thiết biên dịch được với dependency thực của dự án.

Bài thuộc chương **HTTP Interface**, sử dụng Java 17+ và trình bày riêng **các mẫu cho Spring Framework 6.1–6.2** cùng hướng di trú từ **6.0**. Các URL như `https://api.partner.example` chỉ là ví dụ. Khi dùng Spring Framework 7.x, cần đối chiếu Javadoc đúng **phiên bản được khóa** trong build và chạy compatibility tests, không giả định mọi API đều bất biến.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Hiểu luồng `@GetExchange`/`@PostExchange` → `HttpServiceProxyFactory` → adapter → HTTP client thật.
2. Phân biệt `RestClientAdapter` (dùng `RestClient` đồng bộ) với `WebClientAdapter` (dùng `WebClient` reactive), cùng ràng buộc kiểu trả về.
3. Xây một Java HTTP Interface và tạo proxy bằng `HttpServiceProxyFactory.builderFor(...)` trên Spring 6.1+.
4. Nhận ra vì sao snippet `WebClientAdapter.forClient(...)` hoặc `HttpServiceProxyFactory.builder(adapter)` của Spring 6.0 có thể sai/đã deprecated khi sang 6.2+.
5. Kiểm tra **Spring Framework version thực tế**, package, overloads và các reactive types có được adapter hỗ trợ hay không.
6. Hiểu rằng interface annotation **không tự cấu hình** timeout, retry, redirect, TLS, authentication hay connection pooling.
7. Viết unit/integration tests cho cả adapter: method/path/headers/JSON, HTTP 4xx/5xx, timeout và lifecycle của response.
8. Thiết kế nâng cấp/migration có compile-test và network-test, tránh `NoSuchMethodError`, lỗi type adapter hoặc lỗi ghi dữ liệu lặp.

## 2. Kiến trúc HTTP Interface: interface không tự gửi HTTP

Ví dụ một hợp đồng client:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

record OrderView(String id, String status) {}
record CreateOrderRequest(String sku, int quantity) {}

@HttpExchange(accept = MediaType.APPLICATION_JSON_VALUE)
interface OrdersHttpApi {
    @GetExchange("/v1/orders/{id}")
    OrderView getById(@PathVariable("id") String id);

    @PostExchange(
            url = "/v1/orders",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    OrderView create(
            @RequestBody CreateOrderRequest input,
            @RequestHeader("Idempotency-Key") String key);
}
~~~

Ở đây:

- `@HttpExchange` định nghĩa metadata chung cho các phương thức, chẳng hạn kiểu response mong muốn.
- `@GetExchange` và `@PostExchange` xác định HTTP method cùng URI template.
- `@PathVariable` dùng để mở rộng thành phần URI từ tham số đã kiểm tra.
- `@RequestBody` gắn dữ liệu để HTTP client serialize, tùy codec/converter.
- `@RequestHeader` thêm header cho **từng lời gọi**, thuận tiện với khóa idempotency/token thay đổi.
- Return type `OrderView` mô tả **giá trị nghiệp vụ** cần giải mã, không phải cách mở TCP connection.

**Interface này chỉ là mô tả.** Nó không tự động phát sinh một bean client nếu chưa tạo proxy hoặc bật cơ chế đăng ký client tương ứng của dự án.

~~~mermaid
flowchart TD
    A["Interface với @HttpExchange"] --> B["HttpServiceProxyFactory.createClient(...)"]
    B --> C{"Adapter nào?"}
    C --> D["RestClientAdapter"]
    C --> E["WebClientAdapter"]
    D --> F["RestClient: request spec + message converters"]
    E --> G["WebClient: reactive pipeline + codecs"]
    F --> H["ClientHttpRequestFactory"]
    G --> I["ClientHttpConnector"]
    H --> J["JDK / Apache HTTP engine"]
    I --> K["Reactor Netty / engine phù hợp"]
    J --> L["HTTP server đối tác"]
    K --> L
~~~

Điểm mấu chốt: **HTTP Interface không phải một HTTP engine mới**. Adapter nối hợp đồng interface với client nền; client/transport quyết định connection, DNS/TLS, pooling, redirect, nhiều phần của timeout và hành vi network.

## 3. Những lớp cần nhớ và đường dẫn package

| Thành phần | Package | Vai trò |
| --- | --- | --- |
| `HttpServiceProxyFactory` | `org.springframework.web.service.invoker` | Tạo Java proxy cho annotated interface |
| `HttpExchangeAdapter` | `org.springframework.web.service.invoker` | Hợp đồng trừu tượng HTTP exchange, từ Spring 6.1 |
| `ReactorHttpExchangeAdapter` | `org.springframework.web.service.invoker` | Hợp đồng cho HTTP exchange reactive |
| `RestClientAdapter` | `org.springframework.web.client.support` | Nối proxy với `RestClient` |
| `WebClientAdapter` | `org.springframework.web.reactive.function.client.support` | Nối proxy với `WebClient` |
| `RestClient` | `org.springframework.web.client` | Fluent synchronous HTTP client |
| `WebClient` | `org.springframework.web.reactive.function.client` | Fluent non-blocking/reactive client |
| `@HttpExchange`, `@GetExchange`, `@PostExchange` | `org.springframework.web.service.annotation` | Khai báo method, URI, media type |
| `@PathVariable`, `@RequestBody`, `@RequestHeader` | `org.springframework.web.bind.annotation` | Ánh xạ tham số Java vào request |

Không nhầm `WebClientAdapter` của Spring với adapter của các thư viện khác; càng không nhầm `org.springframework.web.service.annotation` (HTTP Interface) với `org.springframework.web.bind.annotation.GetMapping` (thường dùng controller phía server). Một interface gọi HTTP phía client dùng `@GetExchange` chứ không cần khai báo `@GetMapping`.

Về dependency: `RestClientAdapter` nằm phía **spring-web**, `WebClientAdapter` nằm phía **spring-webflux**. Chỉ có `spring-web` nhưng import `WebClientAdapter` sẽ gây lỗi biên dịch `cannot find symbol`. Chỉ dùng Spring 6.0 nhưng import `RestClientAdapter` cũng sẽ không có lớp này.

## 4. Ma trận tương thích: 6.0, 6.1, 6.2, 7.x

Đây là cách đọc các thế hệ Spring Framework. Phiên bản trong cột là **Spring Framework**, không phải Spring Boot:

| Khả năng | Spring Framework 6.0 | 6.1 | 6.2 | Nhánh 7.x |
| --- | --- | --- | --- | --- |
| HTTP Interface `@HttpExchange` + `HttpServiceProxyFactory` | Có | Có | Có | Có |
| `WebClientAdapter` | Có | Có | Có | Có |
| `RestClient` | Chưa có | **Có, từ 6.1** | Có | Có |
| `RestClientAdapter` | Chưa có | **Có, từ 6.1** | Có | Có |
| `HttpExchangeAdapter` / `ReactorHttpExchangeAdapter` | Chưa có theo cấu trúc mới | **Có, từ 6.1** | Có | Có |
| `HttpServiceProxyFactory.builder(adapter)` kiểu cũ | Có | Deprecated | **Đã bỏ khỏi API 6.2** | Không nên dùng |
| `HttpServiceProxyFactory.builderFor(adapter)` | Chưa có | **Có, từ 6.1** | Có | Có |
| `WebClientAdapter.forClient(webClient)` | Có | Deprecated | **Đã bỏ khỏi API 6.2** | Không nên dùng |
| `WebClientAdapter.create(webClient)` | Chưa có ở 6.0 | Có | Có | Có |
| `RestClientAdapter.create(restClient)` | Không | Có | Có | Có |

**Cảnh báo phiên bản:** Bảng tập trung vào các API khởi tạo cốt lõi đã được kiểm tra qua Javadoc 6.0, 6.1, 6.2 và tài liệu 7.x; không phải danh sách đầy đủ toàn bộ tính năng của Spring 7. Khi nâng lên phiên bản minor/major mới, kiểm tra chính xác Javadocs và compile/test với các artifact được resolve thật.

### 4.1. Mẫu đúng cho Spring 6.0: WebClientAdapter cũ

Trong nhánh 6.0, bạn có thể gặp code:

~~~java
// Spring Framework 6.0.x: minh họa CÚ PHÁP ĐỜI CŨ.
WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

WebClientAdapter adapter = WebClientAdapter.forClient(webClient);

HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builder(adapter).build();
~~~

Đoạn này **không phải gợi ý dùng cho dự án mới**. Nó giải thích vì sao một ví dụ cũ có vẻ hợp lệ nhưng việc copy sang nhánh 6.2+ sẽ bị lỗi method không tồn tại. RestClient/RestClientAdapter chưa có trong 6.0 nên không thể chỉ đổi tên adapter cho giống đoạn mã mới.

### 4.2. Mẫu khuyến nghị cho 6.1–6.2: builderFor + create

~~~java
RestClientAdapter restAdapter =
        RestClientAdapter.create(restClient);

HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builderFor(restAdapter).build();

OrdersHttpApi api = factory.createClient(OrdersHttpApi.class);
~~~

Tương tự, dùng `WebClientAdapter.create(webClient)` cho WebClient. Mẫu `builderFor(...)` là điểm giao chung từ Spring 6.1, tránh phụ thuộc vào overload `builder(adapter)` đã lỗi thời.

### 4.3. Vì sao Spring Boot version không phải Spring Framework version?

Spring Boot quản lý một **BOM** và tập phiên bản các module Spring; phiên bản runtime thực còn có thể bị thay đổi bởi dependency overrides, plugin, classpath, module khác hoặc packaging.

Nhận định “ứng dụng chạy Boot 3.x nên chắc chắn có `RestClientAdapter`” là **không đủ thông tin**. Cần xem **Spring Framework version mà ứng dụng thực resolve**, đặc biệt `spring-web` và `spring-webflux`. Đừng tự trộn `spring-web 6.2.x` với `spring-webflux 6.0.x` chỉ để một class xuất hiện trong IDE.

## 5. RestClientAdapter: dùng một HTTP Interface theo cách đồng bộ

Với Spring Framework 6.1+ và dependency có JSON converter phù hợp:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .defaultHeader("X-Client-Name", "order-worker")
        .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);

OrdersHttpApi api = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(OrdersHttpApi.class);

// Lời gọi chặn thread theo semantics của RestClient.
OrderView order = api.getById("A-42");
~~~

Điểm cần hiểu:

1. Method `getById` trên proxy **thực hiện HTTP request đồng bộ** và trả `OrderView` (hoặc ném exception) trước khi method kết thúc.
2. `RestClient` sử dụng **HttpMessageConverter**; Jackson converter phải có sẵn cho DTO/JSON.
3. `RestClientAdapter` không biến lời gọi thành asynchronous chỉ vì interface được Java proxy triển khai.
4. URI thực là `baseUrl` cộng với URI trong annotation sau khi mở rộng variables.
5. Header mặc định là metadata bổ sung; headers per-request như `Authorization` hoặc `Idempotency-Key` cần được quản lý an toàn.
6. `RestClientAdapter` không tự cung cấp pool. Pool do request factory và transport thực thi.

### 5.1. Trả ResponseEntity khi cần status/headers

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange
interface OrderMetaApi {
    @GetExchange("/v1/orders/{id}")
    ResponseEntity<OrderView> get(@PathVariable("id") String id);
}
~~~

Ví dụ áp dụng:

~~~java
OrderMetaApi metaApi = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(OrderMetaApi.class);

ResponseEntity<OrderView> response = metaApi.get("A-42");
int status = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
~~~

`ResponseEntity` cần thiết khi hợp đồng sử dụng `ETag`, `Location` hoặc các response headers. Nhưng **mặc định lỗi 4xx/5xx vẫn có thể được RestClient ánh xạ thành exception**, nên không suy rằng mọi status đều sẽ được trả thành ResponseEntity. Nếu cần 404 như giá trị nghiệp vụ, hãy cấu hình status handling phù hợp và kiểm thử.

### 5.2. Void và response body

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.DeleteExchange;

interface OrderCommandApi {
    @DeleteExchange("/v1/orders/{id}")
    void delete(@PathVariable("id") String id);
}
~~~

Khi return type là `void`, caller không yêu cầu response DTO. Adapter vẫn phải xử lý response content/lifecycle phù hợp. **Không** suy rằng `void` bỏ qua HTTP errors: lỗi 4xx/5xx vẫn có thể đi ra theo chính sách của client nền.

### 5.3. Sự khác biệt giữa RestClientAdapter và REST controller

HTTP Interface là **client proxy**; `@RestController`/`@GetMapping` thường dùng để **nhận** request server-side. Cùng một Java interface có thể được dùng trong một số cơ chế server theo tài liệu Spring, nhưng không nên tự suy rằng mọi annotation client và server luôn mang semantics giống nhau. Bài này chỉ áp dụng interface để gọi **đối tác từ client**.

## 6. WebClientAdapter: dùng cùng ý tưởng hợp đồng nhưng return types reactive

Khi tầng gọi đang dùng Project Reactor, bạn có thể viết một HTTP Interface khác trả `Mono` hoặc `Flux`:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@HttpExchange(accept = MediaType.APPLICATION_JSON_VALUE)
interface ReactiveOrdersHttpApi {
    @GetExchange("/v1/orders/{id}")
    Mono<OrderView> getById(@PathVariable("id") String id);

    @GetExchange("/v1/orders/stream")
    Flux<OrderView> streamOrders();
}
~~~

Tạo proxy trên Spring Framework 6.1+:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

WebClientAdapter adapter = WebClientAdapter.create(webClient);

ReactiveOrdersHttpApi api = HttpServiceProxyFactory
        .builderFor(adapter)
        .build()
        .createClient(ReactiveOrdersHttpApi.class);

// Chưa tạo HTTP exchange chỉ vì gọi method trả Mono.
Mono<OrderView> pending = api.getById("A-42");

Flux<OrderView> stream = api.streamOrders();
// HTTP exchange được khởi động khi các publisher được subscribe.
~~~

**Đừng nhầm khác biệt chính:**

| Tiêu chí | RestClientAdapter | WebClientAdapter |
| --- | --- | --- |
| Underlying client | `RestClient` | `WebClient` |
| Programming model | Đồng bộ/blocking | Reactive, `Mono`/`Flux`; có thể hỗ trợ synchronous return bằng block |
| Cấu hình transport | `ClientHttpRequestFactory` | `ClientHttpConnector` |
| DTO conversion | `HttpMessageConverter` | HTTP message readers/writers (codecs) |
| Return types thích hợp | `T`, `ResponseEntity<T>`, `void`, headers | `Mono<T>`, `Flux<T>`, `Mono<ResponseEntity<T>>` và các kiểu hợp lệ khác |
| Body streaming | Tùy API/phiên bản; cần đánh giá resource lifecycle | `Flux<T>` thuận tiện cho NDJSON/SSE khi codec hỗ trợ |
| Timeout | Transport + application deadline | Connector/adapter blocking timeout + reactive operators/deadline |
| Concurrency | Thread-per-blocking-call theo cách dùng | Không blocking event loop với reactive pipelines |

### 6.1. WebClientAdapter có thể phục vụ method trả DTO đồng bộ không?

Có, trong những phiên bản có hỗ trợ reactive exchange adapter và **blocking synchronous return types**: adapter có thể chờ completion để trả dữ liệu đồng bộ theo policy. Nhưng điều đó **không biến** một method trả `OrderView` thành non-blocking. Nếu gọi từ event-loop, việc block có nguy cơ lỗi/đóng băng throughput.

Đối với code reactive, ưu tiên interface khai báo `Mono<OrderView>` và `Flux<OrderView>`. Với hệ thống đồng bộ, ưu tiên `RestClientAdapter` khi yêu cầu không cần reactive composition.

### 6.2. Adapter blockTimeout khác HTTP network timeout

Một số phiên bản Spring có `WebClientAdapter#setBlockTimeout(Duration)` (kế thừa từ `AbstractReactorHttpExchangeAdapter`). Nó hữu ích khi **WebClientAdapter phải thực hiện lời gọi đồng bộ** và chờ completion. Nó không thay thế `connectTimeout`, `responseTimeout`, connection pool acquire timeout hay **deadline tổng khi retry nhiều Call**.

~~~java
// Áp dụng khi interface có method đồng bộ chạy qua WebClientAdapter.
// Spring 6.1/6.2: setBlockTimeout có trên AbstractReactorHttpExchangeAdapter.
WebClientAdapter adapter = WebClientAdapter.create(webClient);
adapter.setBlockTimeout(java.time.Duration.ofSeconds(5));

HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builderFor(adapter).build();
~~~

Theo hướng dẫn của Spring, nên ưu tiên timeout tại HTTP client transport cho việc kiểm soát network chi tiết. Nếu toàn pipeline là `Mono/Flux`, còn phải biết timeout ở Reactor áp dụng cho **một subscription** hay toàn logic nghiệp vụ.

### 6.3. Không trộn kiểu reactive vào RestClientAdapter rồi hy vọng tự động hoạt động

Ví dụ này **không phải** mục tiêu của RestClientAdapter:

~~~java
// Interface reactive; chọn WebClientAdapter là chính xác.
@GetExchange("/v1/orders/{id}")
Mono<OrderView> getReactive(@PathVariable("id") String id);
~~~

`RestClientAdapter` triển khai hợp đồng exchange đồng bộ, không phải transport reactive. Từ Spring 6.1, `ReactorHttpExchangeAdapter` tách riêng các khả năng xử lý publisher. Một method trả `Mono`/`Flux` cần adapter hỗ trợ reactive return; hãy kiểm tra ngay khi tạo proxy và viết integration test, không để lỗi type chỉ xuất hiện ở production.

## 7. Khai báo HTTP Interface có method và tham số thế nào?

Các annotation quen thuộc:

| Annotation | Vai trò | Cảnh báo |
| --- | --- | --- |
| `@HttpExchange` | Đặt đường dẫn chung, media type, headers ở mức interface/method | Không đồng nghĩa cấu hình HTTP engine |
| `@GetExchange` | GET | Thường không có body |
| `@PostExchange` | POST | Kiểm tra idempotency khi retry |
| `@PutExchange` | PUT | Semantics thay thế; có thể cần ETag |
| `@PatchExchange` | PATCH | Transport phải hỗ trợ PATCH; media type patch phù hợp |
| `@DeleteExchange` | DELETE | Idempotent về hiệu ứng, status lần gọi sau có thể khác |
| `@PathVariable` | Thay path variable | Validate ID; tránh double encoding |
| `@RequestParam` | Tham số query/form tùy contract | Không ghép thẳng input thành URL |
| `@RequestHeader` | Header per-request | Không log token; không copy sang redirect khác origin |
| `@RequestBody` | Request body | JSON converter/codec phải có |
| `@RequestPart` | Multipart part | Cần encoder phù hợp, boundary và streaming semantics |

Ví dụ đầy đủ với query, request body và metadata:

~~~java
import java.util.List;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.*;

@HttpExchange(
        url = "/v1",
        accept = MediaType.APPLICATION_JSON_VALUE)
interface PartnerOrdersApi {

    @GetExchange("/orders/{id}")
    OrderView get(@PathVariable("id") String id);

    @GetExchange("/orders")
    List<OrderView> list(
            @RequestParam("page") int page,
            @RequestParam("size") int size);

    @PostExchange(
            url = "/orders",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderView> create(
            @RequestBody CreateOrderRequest input,
            @RequestHeader("Idempotency-Key") String idempotencyKey);

    @DeleteExchange("/orders/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") String id);
}
~~~

**Kiểm tra tham số trước proxy invocation:** `page >= 1`, `size` có giới hạn, `id` đúng format và tenant có quyền. Annotation giúp xây request, **không tự thực hiện validation nghiệp vụ và phân quyền**.

Nếu cần PATCH, ví dụ `@PatchExchange(contentType="application/merge-patch+json")` phải tương ứng với cấu trúc body và server contract; đừng dùng PATCH mà gửi JSON object bất kỳ rồi giả định server hiểu “merge”.

## 8. Kiểm tra khả năng theo phiên bản: làm thế nào cho chắc?

Thứ tự hiệu quả khi gặp code không compile hoặc không chạy đúng:

1. **Xác định phiên bản Spring Framework thật** trên compile classpath và runtime classpath.
2. **Xác định artifact chứa class**: `spring-web`, `spring-webflux`, Reactor/netty khi cần.
3. **Kiểm tra Javadoc đúng phiên bản** đối với tên method/class/interface.
4. **Compile một compatibility smoke test** dùng đúng cách tạo adapter/proxy cần triển khai.
5. **Chạy test HTTP loopback** để kiểm tra method, headers, body, return type, status handling và request count.
6. **Kiểm tra transport thực** để xác nhận timeout, retry, redirect và quản lý pool sau khi proxy đã được dựng.

### 8.1. Lệnh xem dependency đã resolve (không phải lệnh nâng cấp)

Ví dụ Gradle:

~~~bash
./gradlew dependencyInsight \
  --dependency spring-web \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-webflux \
  --configuration runtimeClasspath
~~~

Ví dụ Maven:

~~~bash
mvn dependency:tree -Dincludes=org.springframework:spring-web
mvn dependency:tree -Dincludes=org.springframework:spring-webflux
~~~

Các lệnh là **tư liệu để người học tự kiểm tra dự án của mình**; không cần chạy chúng để hiểu bài. Một bản log “Spring Boot version” không thay thế dependency tree. Khi application đóng gói fat jar hoặc chạy trong container, xác nhận runtime artifacts có khớp compile không.

### 8.2. Nhận biết lớp/API bằng reflection khi chẩn đoán

Đoạn mã sau chỉ để **chẩn đoán khả năng tồn tại**, không phải để quyết định chọn adapter bằng reflection mỗi lần gọi HTTP:

~~~java
public final class SpringAdapterCapabilities {
    private static boolean hasClass(String fqcn) {
        try {
            Class.forName(fqcn, false,
                    SpringAdapterCapabilities.class.getClassLoader());
            return true;
        } catch (ClassNotFoundException | LinkageError ex) {
            return false;
        }
    }

    private static boolean hasBuilderFor() {
        try {
            Class<?> factory = Class.forName(
                    "org.springframework.web.service.invoker."
                            + "HttpServiceProxyFactory");
            Class<?> adapter = Class.forName(
                    "org.springframework.web.service.invoker."
                            + "HttpExchangeAdapter");
            factory.getMethod("builderFor", adapter);
            return true;
        } catch (ReflectiveOperationException | LinkageError ex) {
            return false;
        }
    }

    public static void main(String[] args) {
        System.out.println("RestClientAdapter: " + hasClass(
                "org.springframework.web.client.support.RestClientAdapter"));
        System.out.println("WebClientAdapter: " + hasClass(
                "org.springframework.web.reactive.function.client.support."
                        + "WebClientAdapter"));
        System.out.println("builderFor: " + hasBuilderFor());
    }
}
~~~

**Ý nghĩa và giới hạn:**

- Nếu `RestClientAdapter=false`, có thể đang dùng Spring 6.0 hoặc thiếu `spring-web` phù hợp.
- Nếu `WebClientAdapter=false`, có thể thiếu `spring-webflux` hoặc đang có lỗi classpath/module.
- Nếu `builderFor=false`, phiên bản API có thể là 6.0 hoặc dependencies đang không nhất quán.
- Một lớp **có mặt không chứng minh** nó hoạt động với mọi return type, codec, transport hoặc phiên bản khác.
- `NoClassDefFoundError`, `NoSuchMethodError` hoặc `ClassCastException` sau khi deploy có thể phản ánh **mismatch compile/runtime**; cần xem resolved artifacts chứ không thêm reflection để che lỗi.

Một cơ chế phát hiện khả năng ở runtime chỉ là **diagnostic**. Với service production, nên chọn phiên bản hỗ trợ được trong build và để **compile/test fail fast**, không nên âm thầm chuyển sang adapter khác khi thiếu API.

### 8.3. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/sửa |
| --- | --- | --- |
| `cannot find symbol RestClientAdapter` | Spring 6.0 hoặc thiếu `spring-web` phù hợp | Nâng Spring Framework phù hợp, dùng đúng package `web.client.support` |
| `cannot find symbol WebClientAdapter` | Thiếu `spring-webflux` | Thêm đúng dependency và version tương thích |
| `cannot find symbol builderFor` | Dùng API 6.0 | Dùng builder cũ theo 6.0 hoặc nâng lên 6.1+ |
| `forClient(WebClient) not found` | Code 6.0 trên Spring 6.2+ | Dùng `WebClientAdapter.create(webClient)` |
| `builder(adapter) not found` | Code cũ trên 6.2+ | Dùng `HttpServiceProxyFactory.builderFor(adapter)` |
| `NoSuchMethodError` lúc chạy | Compile/runtime Spring jars không đồng bộ | Kiểm tra runtimeClasspath, BOM, fat jar |
| Proxy khởi tạo nhưng lỗi return `Mono` | Adapter/method không phù hợp kiểu reactive | Chọn `WebClientAdapter` và reactive method |
| `Unsupported HTTP method PATCH` | Backend request factory không hỗ trợ | Chọn request factory phù hợp, test trên wire |
| `415 Unsupported Media Type` | Converter/codec, Content-Type/body không khớp | Kiểm tra serializer và server contract |
| `404` thành exception dù method trả DTO | Default status handling | Cấu hình response/status policy ở client phù hợp |
| Gọi sync từ event-loop bị lỗi/chậm | Block reactive thread | Chuyển interface sang Mono/Flux và xử lý non-blocking |
| Tưởng API chỉ gửi một lần nhưng server nhận nhiều lần | Retry/redirect bên dưới hoặc nhiều subscription | Kiểm tra transport policy và request count thực |

## 9. Cách viết compatibility smoke test theo phiên bản

Thay vì chọn adapter bằng suy đoán, hãy tạo **hai bài test nhỏ** trên đúng dependency project:

~~~java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;

import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class HttpInterfaceCapabilityTest {

    @Test
    void createsRestClientProxy() {
        RestClient client = RestClient.builder()
                .baseUrl("http://127.0.0.1:8080")
                .build();
        OrdersHttpApi proxy = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(client))
                .build()
                .createClient(OrdersHttpApi.class);
        assertNotNull(proxy);
        // Chỉ tạo proxy: chưa gọi HTTP network.
    }

    @Test
    void createsWebClientProxy() {
        WebClient client = WebClient.builder()
                .baseUrl("http://127.0.0.1:8080")
                .build();
        ReactiveOrdersHttpApi proxy = HttpServiceProxyFactory
                .builderFor(WebClientAdapter.create(client))
                .build()
                .createClient(ReactiveOrdersHttpApi.class);
        assertNotNull(proxy);
    }
}
~~~

**Điều kiện:** test trên yêu cầu Spring Framework **6.1+**, module `spring-web` + `spring-webflux` và test dependencies tương thích. Không cần server chạy vì test **không gọi proxy method**. Nó kiểm tra được **API tồn tại và factory tạo được proxy**, nhưng **không kiểm tra request/response trên wire**. Để xác minh method/headers/body/timeout, cần integration test bên dưới.

Nếu chỉ dùng RestClientAdapter trong ứng dụng server đồng bộ, không nhất thiết cần kéo toàn bộ `spring-webflux` vào runtime chỉ để chạy cả hai bài test; tách profile/module compatibility test khi cần.

## 10. Integration test RestClientAdapter bằng MockRestServiceServer

`MockRestServiceServer` từ `spring-test` cho phép kiểm tra request phát ra từ **RestClient** mà không mở HTTP socket. Đây là bài test tốt cho **URI, method, headers và JSON message conversion** của HTTP Interface.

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
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class RestAdapterHttpInterfaceTest {

    @Test
    void sendsGetWithExpandedPath() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        OrdersHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(OrdersHttpApi.class);

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders/A-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andRespond(withSuccess(
                        "{\"id\":\"A-42\",\"status\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));

        OrderView found = api.getById("A-42");
        assertNotNull(found);
        assertEquals("A-42", found.id());
        assertEquals("PAID", found.status());

        server.verify();
    }

    @Test
    void sendsPostBodyAndIdempotencyHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.partner.example");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        OrdersHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(builder.build()))
                .build()
                .createClient(OrdersHttpApi.class);

        server.expect(requestTo(
                    "https://api.partner.example/v1/orders"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(header("Idempotency-Key", "order-create-A42"))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(content().json(
                        "{\"sku\":\"CA-PHE\",\"quantity\":2}"))
                .andRespond(withStatus(HttpStatus.CREATED)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"id\":\"A-42\",\"status\":\"NEW\"}"));

        OrderView created = api.create(
                new CreateOrderRequest("CA-PHE", 2),
                "order-create-A42");

        assertEquals("A-42", created.id());
        server.verify();
    }
}
~~~

**Phạm vi test:** chứng minh adapter/proxy gọi đúng `RestClient`, annotation được chuyển thành HTTP request spec, JSON được serialize/deserialize và status handling hoạt động. Nó **không chứng minh** HTTPS/TLS, connection pool, network retry, redirect hay request body ở cấp TCP socket.

Lưu ý `MockRestServiceServer.bindTo(builder)` gắn interceptor/factory kiểm thử vào builder **trước khi `builder.build()`**. Nếu build RestClient trước rồi bind sang một builder khác, test có thể không quan sát đúng client.

## 11. Integration test WebClientAdapter qua HTTP server thực

Với `WebClientAdapter` và `Mono`, dùng **MockWebServer** cùng `StepVerifier` để tạo HTTP call thật trên loopback. Ví dụ sau sử dụng MockWebServer 4.12.x (package `okhttp3.mockwebserver`), Java 17+, JUnit 5 và Spring WebFlux:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

import reactor.test.StepVerifier;

class WebAdapterHttpInterfaceTest {

    @Test
    void reactiveGetIsSubscribedAndDecoded() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\",\"status\":\"PAID\"}"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            ReactiveOrdersHttpApi api = HttpServiceProxyFactory
                    .builderFor(WebClientAdapter.create(client))
                    .build()
                    .createClient(ReactiveOrdersHttpApi.class);

            StepVerifier.create(api.getById("A-42"))
                    .expectNextMatches(order ->
                            "A-42".equals(order.id())
                            && "PAID".equals(order.status()))
                    .verifyComplete();

            RecordedRequest request =
                    server.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(request);
            assertEquals("GET", request.getMethod());
            assertEquals("/v1/orders/A-42", request.getPath());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Điểm cần ghi nhớ:

- Gọi `api.getById("A-42")` với return `Mono<OrderView>` mới tạo **pipeline**; `StepVerifier` subscribe và thực thi HTTP request.
- Một subscription mới có thể phát request mới, do publisher WebClient thường **cold**. Đừng subscribe hai lần chỉ để lấy kết quả và metric.
- Kiểm tra request count ở server thay vì suy từ số proxy method invocations; redirect/retry có thể tạo nhiều exchange vật lý.
- `MockWebServer` cung cấp socket thật nhưng không tự mô phỏng toàn bộ Internet, DNS/TLS enterprise proxy hay mất gói phức tạp.

### 11.1. Test status lỗi

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"code\":\"TEMPORARILY_UNAVAILABLE\"}"));

StepVerifier.create(api.getById("A-42"))
        .expectErrorMatches(error ->
                error instanceof
                        org.springframework.web.reactive.function.client
                                .WebClientResponseException ex
                && ex.getStatusCode().value() == 503)
        .verify();
~~~

Đoạn này là **mảnh code đặt trong test đang có `server`/`api` và response đã được enqueue**. Với default status handling của `WebClient`, HTTP 503 được map thành lỗi reactive. Chú ý 503 là **HTTP response đã nhận**, không phải lỗi kết nối; lớp exception là cách Spring ánh xạ status cho ứng dụng.

### 11.2. Test streaming

Nếu interface có method `Flux<OrderView> streamOrders()`, server phải trả media type và body hỗ trợ streaming, chẳng hạn `application/x-ndjson`:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/x-ndjson")
        .setBody(
                "{\"id\":\"A-1\",\"status\":\"NEW\"}\n"
                + "{\"id\":\"A-2\",\"status\":\"PAID\"}\n"));

StepVerifier.create(api.streamOrders())
        .expectNextMatches(o -> "A-1".equals(o.id()))
        .expectNextMatches(o -> "A-2".equals(o.id()))
        .verifyComplete();
~~~

Bài thử phải chắc chắn codec nhận dạng định dạng stream; có thể khai báo `accept = "application/x-ndjson"` tại `@GetExchange` hoặc cấu hình headers phù hợp khi hợp đồng yêu cầu. Không dùng `collectList()` trên luồng vô hạn và không cho rằng `Flux` luôn ít RAM nếu decoder phải buffer dữ liệu lớn.

## 12. Lỗi HTTP và transport: adapter không thay đổi bản chất

Ví dụ khi proxy gọi GET:

| Tình huống | RestClientAdapter | WebClientAdapter | Điều cần làm |
| --- | --- | --- | --- |
| 200 JSON | Trả `OrderView` | Phát `OrderView` trong `Mono` | Validate schema và type |
| 204 | Có thể không có DTO | `Mono.empty()` cho body vắng | Xử lý null/empty rõ ràng |
| 404 | Thường exception mặc định từ `RestClient` | `onError` với `WebClientResponseException` | Quyết định 404 là lỗi hay vắng mặt theo contract |
| 429/503 | Lỗi HTTP status có thể được map thành exception | Lỗi HTTP status trong reactive pipeline | `Retry-After`, budget, idempotency |
| DNS/TCP/TLS fail | Exception lớp network/client | `onError` từ transport | Không tự coi là HTTP status 500 |
| Read timeout sau POST | Exception; kết quả server không chắc | Error signal; kết quả server không chắc | Không retry mù; idempotency hoặc truy vấn trạng thái |
| 307/308 | Phụ thuộc `ClientHttpRequestFactory` | Phụ thuộc `ClientHttpConnector` | Kiểm tra body replay, auth, Location |
| Body/codec sai | Message converter error hoặc HTTP 415 | Codec error hoặc HTTP 415 | Kiểm tra charset, media type và DTO |

**Không viết code ứng dụng dựa trên giả định “dùng adapter là có retry an toàn”.** `RestClientAdapter` và `WebClientAdapter` không tự thiết kế retry nghiệp vụ. Retry có thể nằm ở transport, response handling, Resilience4j/Reactor hoặc ứng dụng; nhiều tầng retry đồng thời có thể nhân số request thực tế.

### 12.1. Không retry POST chỉ vì payload replayable

Một HTTP Interface như:

~~~java
@PostExchange(
        url = "/v1/payments",
        contentType = MediaType.APPLICATION_JSON_VALUE)
PaymentResult pay(
        @RequestBody PaymentRequest input,
        @RequestHeader("Idempotency-Key") String key);
~~~

có thể serialize lại JSON, nhưng server có thể đã xử lý lần đầu trước khi client timeout. Muốn gửi lại, phải có **cơ chế idempotency do server hỗ trợ**, dùng lại cùng key đúng scope và payload, biết trạng thái và deadline. Return type thay đổi giữa synchronous/reactive không làm side effect trở nên an toàn hơn.

### 12.2. Phân biệt HTTP Interface annotations với transport policies

- `@HttpExchange`/`@PostExchange` mô tả contract method/path/media type.
- `RestClient.Builder`/`WebClient.Builder` cấu hình base URL, defaults, status handling, codecs/filters.
- `ClientHttpRequestFactory`/`ClientHttpConnector` quyết định cơ chế kết nối, TLS, proxy, redirects, phần timeout.
- Service layer quyết định idempotency/retry/backoff/deadline/circuit breaker.

Đừng gắn trách nhiệm của tầng khác lên annotation vì sẽ khó phát hiện lỗi sau nâng cấp.

## 13. Cấu hình authentication và bảo mật cho HTTP Interface

### 13.1. Credential cố định theo downstream

Trong tích hợp máy-máy, có thể cấu hình credential provider ở client phù hợp. Nhưng tránh đặt token ngẫu nhiên của nhiều tenant vào một `defaultHeader` của client dùng chung rồi cập nhật nó giữa các luồng.

Một cách rõ ràng khi token thay đổi từng request là khai báo:

~~~java
@GetExchange("/v1/orders/{id}")
OrderView getAuthorized(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization);
~~~

Caller cung cấp `"Bearer " + token` từ credential provider an toàn. Với ứng dụng Spring, cũng có thể dùng interceptor/filter riêng để lấy và refresh token mà không đưa credential vào mọi method; lựa chọn phụ thuộc khả năng bảo trì và trust boundary.

### 13.2. Redirect cross-origin

Nếu upstream trả `Location` đến host khác, tự động follow redirect có thể thay URI/method/body. Với 301/302 có thể xảy ra POST→GET; với 307/308 phải giữ method khi follow theo semantics HTTP. Cần kiểm soát:

- Scheme, host, port và allowlist của redirect target.
- HTTPS→HTTP downgrade; không gửi bearer token trên kết nối không được phép.
- Authorization/cookie có thuộc cùng scope không.
- Body publisher có thể phát lại dữ liệu hoàn chỉnh không.
- Hop limit và deadline tổng có đủ không.
- URL đến từ caller có thể gây SSRF qua proxy/redirect không.

HTTP Interface annotations không tự chặn tất cả các tình huống này. Kiểm thử với **request factory/connector production** và server đích mô phỏng redirect thật.

## 14. Nâng cấp giữa các phiên bản: cách di trú có kiểm soát

### 14.1. Từ Spring 6.0 sang 6.1+

Một proxy cũ:

~~~java
// CÚ PHÁP ĐỜI CŨ - Spring 6.0
WebClientAdapter adapter = WebClientAdapter.forClient(webClient);
HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builder(adapter).build();
~~~

Chuyển sang:

~~~java
// MẪU CHUNG TỪ SPRING 6.1
WebClientAdapter adapter = WebClientAdapter.create(webClient);
HttpServiceProxyFactory factory =
        HttpServiceProxyFactory.builderFor(adapter).build();
~~~

Sau đó, nếu application đồng bộ và cần đổi backend, có thể chuyển từ `WebClientAdapter` với sync return sang `RestClientAdapter`; nhưng phải test lại status handling, converter/codec, timeout, callback/interceptor, concurrency và streaming. **Không hứa rằng đổi adapter mà không đổi behavior**.

### 14.2. Từ Spring 6.1 sang 6.2

- Thay mọi `builder(adapter)` bằng `builderFor(adapter)`.
- Thay `WebClientAdapter.forClient(...)` bằng `WebClientAdapter.create(...)`.
- Kiểm tra usage của những API đã deprecated trong 6.1 và bị loại bỏ ở 6.2, ví dụ `HttpClientAdapter` đời cũ.
- Đồng bộ `spring-web` và `spring-webflux` theo BOM; không dùng hai minor versions tùy ý.
- Compile lại, tạo proxy, chạy test với request thật và failure cases.

### 14.3. Khi dự án lên Spring 7.x

- Kiểm tra Javadoc của **đúng minor/patch**. Các API nhóm client và cách hỗ trợ HTTP Interface có thể tiếp tục mở rộng.
- Giữ mẫu `builderFor(...)` và `create(...)` khi API hiện tại vẫn hỗ trợ; không dựa trên blog 6.0.
- Kiểm tra các method mới của proxy/factory có thật trong dependency đã resolve; không suy từ “bản mới hơn chắc chắn có”.
- Đối chiếu Java runtime baseline, Spring Boot BOM, transport, Jackson/JSON mapper và test dependencies theo release đang chạy.
- Đặc biệt kiểm thử **return type** của mọi method interface và **cancellation/resource release** cho WebClient reactive.

### 14.4. Checklist trước khi merge nâng cấp

| Mục kiểm | Đạt khi |
| --- | --- |
| Artifact versions | `spring-web`, `spring-webflux` và dependencies nhất quán |
| Adapter API | Class `RestClientAdapter`/`WebClientAdapter` có mặt |
| Factory API | `builderFor(HttpExchangeAdapter)` compile và chạy |
| Proxy creation | Tạo proxy không lỗi với mọi interface |
| Return types | `T`/`ResponseEntity<T>` với Rest, `Mono/Flux` với Web |
| JSON & headers | DTO, Content-Type, Accept, auth và query đúng |
| 4xx/5xx | Mapping lỗi đúng contract |
| Network failures | Timeout/DNS/TLS được phân loại, không biến thành HTTP status giả |
| Redirect/retry | Method/body, credential, idempotency, số attempts đúng |
| Resource lifecycle | Response bodies được tiêu thụ/release, không cạn pool |
| Observability | Trace/metrics có route template, không lộ token/PII |

## 15. Các hiểu lầm thường gặp

**“`@HttpExchange` xuất hiện khi RestClient được thêm vào.”** Không. Spring HTTP Interface có từ 6.0, còn RestClient/RestClientAdapter có từ 6.1.

**“`WebClientAdapter` chỉ có trong Spring 6.1.”** Không. WebClientAdapter có từ 6.0; API factory đã thay đổi ở 6.1.

**“`HttpServiceProxyFactory.builder(adapter)` luôn đúng vì blog dùng nó.”** Không. Cách cũ đã deprecated trong 6.1 và không còn ở 6.2; dùng `builderFor(...)` trên 6.1+.

**“`RestClientAdapter` và `WebClientAdapter` tương đương về blocking.”** Không. RestClient đồng bộ, WebClient reactive; WebClientAdapter có thể block khi adapter cần trả kiểu đồng bộ, nhưng đó không phải non-blocking.

**“Đổi adapter không thay đổi lỗi/status.”** Không thể bảo đảm. RestClient và WebClient có status handlers, converters/codecs và transport policies khác nhau.

**“Interface định nghĩa POST nên tự có retry/idempotency.”** Không. Annotation chỉ xác định HTTP method/body; nghiệp vụ phải quyết định khi nào được gửi lại.

**“Có adapter class trong classpath nghĩa tất cả methods đều được hỗ trợ.”** Không. Return types, phiên bản, codec, transport và runtime dependency cần test.

**“Dùng reactive return trên RestClientAdapter sẽ biến RestClient thành WebClient.”** Không. Cần adapter reactive tương ứng.

**“RestClientAdapter tự tạo connection pool.”** Không. Pool do HTTP engine/request factory quản lý.

**“Biên dịch thành công là đủ để nâng cấp Spring.”** Không. Cần test thực về request/response và network behavior, kể cả lỗi timeout, redirect và cancellation.

**“MockRestServiceServer chứng minh TLS và kết nối thực.”** Không. Nó kiểm tra request spec/conversion ở tầng Spring; cần HTTP test server/proxy khi kiểm tra mạng thực.

## 16. Bài tập tổng hợp

Bạn phụ trách tích hợp một dịch vụ đơn hàng với hai application:

- **Ứng dụng A:** Spring MVC/worker đồng bộ, muốn nhận `OrderView` trực tiếp.
- **Ứng dụng B:** reactive WebFlux, muốn nhận `Mono<OrderView>` và stream `Flux<OrderView>`.

Hãy thực hiện:

1. Tạo `OrdersHttpApi` có `@GetExchange`, `@PostExchange`, `@PathVariable`, `@RequestBody` và `@RequestHeader`.
2. Tạo `ReactiveOrdersHttpApi` dùng cùng đường dẫn nhưng trả `Mono/Flux` tương ứng.
3. Với Spring Framework 6.1–6.2, tạo proxy bằng `RestClientAdapter.create(...)` hoặc `WebClientAdapter.create(...)` và `HttpServiceProxyFactory.builderFor(...)`.
4. Kiểm tra dự án 6.0: xác định vì sao `RestClientAdapter`/`builderFor(...)` không biên dịch được, và cách dùng `WebClientAdapter` đời 6.0 nếu buộc phải giữ phiên bản.
5. Viết `MockRestServiceServer` test cho GET/POST đồng bộ, kiểm tra JSON body và idempotency header.
6. Viết `MockWebServer` + `StepVerifier` test cho reactive GET và NDJSON stream; assert method/path/request count.
7. Gửi lỗi 404/429/503 và timeout sau POST; phân biệt HTTP status exception với network exception.
8. Bật/tắt redirect và retry ở transport để ghi nhận số request thực; xác minh credential và body không tới host không được phép.
9. Dùng dependency tree và Javadoc đúng phiên bản để lập một bảng compatibility có bằng chứng cho dự án.
10. Tạo smoke test chạy khi CI nâng Spring BOM; nếu thiếu method/class hoặc behavior đổi, fail rõ ràng thay vì dùng reflection fallback âm thầm.

### Câu hỏi tự kiểm tra

**Câu 1.** `RestClientAdapter` có trong Spring Framework 6.0 không?  
**Đáp án:** Không. Nó được đưa vào từ Spring 6.1 cùng RestClient.

**Câu 2.** `WebClientAdapter` có từ phiên bản Spring Framework nào?  
**Đáp án:** Từ Spring Framework 6.0; nhưng factory method phù hợp thay đổi qua các phiên bản.

**Câu 3.** Trên Spring 6.2, nên tạo factory bằng gì?  
**Đáp án:** `HttpServiceProxyFactory.builderFor(adapter).build()`; tránh dùng overload `builder(adapter)` đời cũ.

**Câu 4.** Vì sao không trả `Mono<OrderView>` qua RestClientAdapter mà mặc định coi là reactive?  
**Đáp án:** RestClientAdapter là adapter cho client đồng bộ; reactive return cần WebClientAdapter/ReactorHttpExchangeAdapter hỗ trợ.

**Câu 5.** Tạo thành công proxy có chứng minh method PATCH hoạt động với transport không?  
**Đáp án:** Không. Cần gửi request thật qua request factory/connector và kiểm tra server nhận method/body đúng.

**Câu 6.** Tại sao cần kiểm tra runtimeClasspath ngoài compileClasspath?  
**Đáp án:** Dependencies có thể khác khi deploy; class/method đã biên dịch được có thể tạo `NoSuchMethodError` hoặc lỗi linkage nếu runtime dùng jar không tương thích.

**Câu 7.** Khi WebClient HTTP Interface trả `Mono<OrderView>`, request đã được gửi ngay khi gọi method chưa?  
**Đáp án:** Thông thường chưa; request được thực thi khi publisher được subscribe. Nhiều subscriptions có thể tạo nhiều exchanges.

**Câu 8.** Nếu REST API trả `503`, adapter có tự biến nó thành IOException không?  
**Đáp án:** Không. 503 là HTTP response; client nền có thể ánh xạ thành exception/status error theo cơ chế của nó. IOException là nhóm lỗi transport riêng.

## 17. Tài liệu tra cứu theo phiên bản

Khi có nghi vấn về API, xem Javadoc của **đúng Spring Framework version** đã resolve, đặc biệt các mục:

- [Spring Framework 6.0: HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.0.0/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — builder kiểu cũ.
- [Spring Framework 6.1: HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.1.21/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — `builderFor(...)` và deprecation của API cũ.
- [Spring Framework 6.2: HttpServiceProxyFactory](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — builder API trên nhánh 6.2.
- [Spring Framework 6.2: RestClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html) — `create(RestClient)`, `since 6.1`.
- [Spring Framework 6.2: WebClientAdapter](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html) — `create(WebClient)`, reactive exchange methods.
- [Spring REST Clients reference (nhánh tài liệu hiện hành)](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — mô tả HTTP Interface và cách cấu hình adapter; phải đọc kết hợp Javadoc của phiên bản đang dùng, không đồng nhất trang hiện hành với 6.2.

Không dùng tên phiên bản trong một bài viết làm thay thế **dependency tree** hoặc compile/integration tests của dự án thật. Tài liệu trên cung cấp điểm tra cứu, nhưng artifact đang chạy mới là nguồn quyết định API khả dụng.

> **Ghi nhớ:** `@HttpExchange` định nghĩa **hợp đồng HTTP**, `HttpServiceProxyFactory` tạo **proxy**, `RestClientAdapter`/`WebClientAdapter` nối proxy với **client đồng bộ hoặc reactive**. Trước khi chọn adapter, phải kiểm tra **Spring Framework version, module dependency, factory method, return types và transport**; trước khi deploy, phải kiểm thử method, URI, JSON, lỗi, retry/redirect và tài nguyên mạng trên hệ thống thật.
