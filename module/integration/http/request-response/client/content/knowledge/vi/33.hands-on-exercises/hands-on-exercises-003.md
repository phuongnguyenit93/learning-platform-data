# Tổng hợp nhiều dịch vụ bằng WebClient với giới hạn concurrency

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client tin cậy không chỉ gửi đúng URI, header, method và xử lý response, mà còn phải **điều phối nhiều lời gọi đồng thời** mà không làm cạn connection pool, CPU, bộ nhớ hoặc quota của dịch vụ đối tác. Một request tổng hợp dữ liệu có thể tạo hàng chục hoặc hàng trăm HTTP requests. Nếu mở tất cả cùng lúc, ứng dụng dễ gặp HTTP 429, timeout dây chuyền và retry storm; nếu gọi hoàn toàn tuần tự, độ trễ lại tăng không cần thiết.

Bài thuộc chương **Bài tập tổng hợp**, với chủ đề **Tổng hợp nhiều dịch vụ bằng WebClient với giới hạn concurrency**. Chúng ta sẽ xây dựng một bài lab Java 17+, Spring Boot 3.2+/Spring Framework 6.1+, Reactor, WebClient và JUnit 5. Aggregator nhận danh sách mã đơn hàng; với mỗi mã, nó lấy Order, sau đó gọi song song Customer, Inventory và Payment rồi trả kết quả. Pipeline dùng `Flux.flatMap(..., concurrency)`, `Mono.zip`, timeout, retry bảo thủ, error mapping, giới hạn input và kiểm thử thực tế.

> **Nguyên tắc quan trọng:** `flatMap(mapper, 6)` giới hạn tối đa **sáu inner publishers đang được subscribe đồng thời trong một subscription của pipeline đó**. Nó không mặc nhiên có nghĩa sáu TCP connections, sáu HTTP requests cho cả JVM, hoặc sáu requests/second. Hệ thống thực còn cần phối hợp global bulkhead, connection pool, rate limiter, timeout, retry budget và cancellation.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vẽ dependency của luồng fan-out/fan-in gồm nhiều dịch vụ HTTP.
2. Chỉ gọi Customer/Inventory/Payment sau khi nhận được Order.
3. Dùng `Mono.zip` để gộp ba lời gọi song song mà không `block()`.
4. Giới hạn số orders đang được tổng hợp bằng `Flux.flatMap(..., concurrency)`.
5. Phân biệt concurrent logical operations, HTTP attempts, TCP connections, HTTP/2 streams, QPS và CPU parallelism.
6. Hiểu output của `flatMap` không bảo đảm giữ thứ tự input.
7. So sánh `flatMap`, `flatMapSequential` và `concatMap`.
8. Kiểm soát timeout mỗi attempt và tổng thời gian một order.
9. Retry có giới hạn cho typed transient errors; tránh retry lỗi auth, business hoặc codec.
10. Biết vì sao 429 cần Retry-After và rate budget thay vì retry mù.
11. Trả explicit partial error cho từng ID, không nuốt lỗi bằng `Mono.empty()`.
12. Giới hạn input, decoder memory, backpressure và concurrent subscriptions.
13. Test request/response thực bằng MockWebServer.
14. Test giới hạn concurrency bằng StepVerifier virtual time.
15. Bổ sung global per-downstream bulkhead/rate limiter khi có nhiều callers.
16. Quan sát latency, retries, pool, cancellation và resource usage.
17. Phân biệt bài lab thực hành với yêu cầu hardening production.

## 2. Đề bài: tổng hợp thông tin một danh sách đơn hàng

API Aggregator cung cấp:

~~~http
GET /aggregations/orders?ids=A-1&ids=A-2 HTTP/1.1
Accept: application/x-ndjson
~~~

Với mỗi mã order, client gọi bốn endpoints:

| Dịch vụ | HTTP API | DTO | Phụ thuộc |
| --- | --- | --- | --- |
| Orders | GET `/v1/orders/{orderId}` | `OrderDto(id,customerId,sku)` | Bắt đầu |
| Customers | GET `/v1/customers/{customerId}` | `CustomerDto(id,tier)` | Sau Order |
| Inventory | GET `/v1/inventory/{sku}` | `InventoryDto(sku,available)` | Sau Order |
| Payments | GET `/v1/payments/orders/{orderId}` | `PaymentDto(orderId,status)` | Sau Order |

Các endpoints được giả định **read-only theo partner contract**. Trong môi trường thực phải xác minh semantics và quota; một GET không tự động miễn mọi giới hạn rate/cost.

### 2.1. Một kết quả mẫu

~~~json
{
  "orderId": "A-1",
  "value": {
    "orderId": "A-1",
    "order": {
      "id": "A-1",
      "customerId": "C-1",
      "sku": "SKU-1"
    },
    "customer": {"id": "C-1", "tier": "GOLD"},
    "inventory": {"sku": "SKU-1", "available": 8},
    "payment": {"orderId": "A-1", "status": "SETTLED"}
  },
  "error": null
}
~~~

### 2.2. Sơ đồ fan-out và fan-in

~~~mermaid
sequenceDiagram
    participant Client
    participant A as Aggregator
    participant O as Orders
    participant C as Customers
    participant I as Inventory
    participant P as Payments
    Client->>A: aggregate([A-1,A-2,...])
    A->>O: GET /orders/A-1
    O-->>A: Order(customer=C-1, sku=SKU-1)
    par independent reads
        A->>C: GET /customers/C-1
        C-->>A: Customer
    and
        A->>I: GET /inventory/SKU-1
        I-->>A: Inventory
    and
        A->>P: GET /payments/orders/A-1
        P-->>A: Payment
    end
    A->>A: Mono.zip and map to OrderAggregate
    A-->>Client: one AggregateOutcome for A-1
~~~

`Mono.zip` chỉ thành công khi cả ba Mono đều phát một giá trị. Một Mono lỗi thường khiến zip báo lỗi và hủy các subscriptions còn lại; một Mono hoàn tất rỗng có thể khiến zip hoàn thành mà không có aggregate. Do đó cần map empty-body thành lỗi tường minh.

### 2.3. Ngân sách số HTTP requests

Với 50 IDs, không retry và không lỗi:

\[
50 \times (1 + 3) = 200\ \text{HTTP requests}.
\]

Có 50 calls tới từng hệ thống Orders, Customers, Inventory và Payments. Nếu mỗi GET được phép tối đa hai attempts, worst-case ứng dụng có thể tạo **400 attempts**. Đây chưa bao gồm redirects, auth-token fetch hoặc transparent retries của HTTP engine, nếu chúng được bật.

Mỗi request aggregate từ caller là **một logical batch**; mỗi order là **một logical aggregation unit**; mỗi HTTP GET có thể có nhiều **physical attempts**. Hãy định nghĩa counters riêng để tránh nhầm.

## 3. Phân biệt concurrency, parallelism và rate

| Thuộc tính | Định nghĩa | Ví dụ |
| --- | --- | --- |
| Concurrency | Số công việc in-flight chồng lấn | 6 orders cùng tổng hợp |
| Parallelism | Công việc CPU chạy đồng thời | 4 cores tính toán |
| RPS/QPS | Số HTTP requests bắt đầu mỗi giây | 50 GET/s |
| Pool connections | Số TCP connections quản lý | 10 connections |
| HTTP/2 streams | Số logical streams multiplex | Nhiều streams/connection |
| Bulkhead permits | Giới hạn work chung theo downstream | 8 Payment requests cả JVM |
| Backpressure | Điều tiết demand từ subscriber | Chưa request item tiếp |
| Pending acquire | HTTP calls chờ pool/stream | 12 pending requests |

Trong bài, mỗi active order đang ở một trong hai giai đoạn: **một** GET Order hoặc **ba** GET song song sau khi có Order. Với `maxConcurrentOrders=6` và không có hidden calls, có thể có tối đa khoảng **18 HTTP calls** in-flight cùng thời điểm trên cả bốn downstream. Từng downstream riêng có tối đa khoảng sáu calls trong **một batch subscription**.

Nếu 10 callers cùng subscribe 10 batches, `flatMap(...,6)` có thể cho phép 60 active orders trên JVM. Nó **không phải global bulkhead**. Muốn giới hạn Payments toàn ứng dụng, cần một bulkhead được share giữa mọi subscriptions. Muốn hạn chế 20 QPS thì cần rate limiter riêng.

### 3.1. Ước lượng bằng Little's Law

Khi hệ thống ổn định:

\[
L \approx \lambda \times W
\]

với `L` là average in-flight work, `λ` throughput mỗi giây và `W` average time per operation (giây). Nếu dự kiến 30 order aggregations/s, thời gian trung bình 0,2s, in-flight trung bình xấp xỉ sáu. Không lấy phép tính này làm default maxConcurrency vì p99, retry, pool, quotas và CPU có thể thay đổi khi có tải.

### 3.2. Vì sao concurrency không thay thế rate limit?

Nếu một GET hoàn thành sau 10ms, sáu concurrent operations có thể tạo request rate rất lớn. Một partner chỉ cho 100 requests/s vẫn có thể gửi 429. Rate limiter, concurrency limiter và connection pool bảo vệ **những tài nguyên khác nhau**; chúng không thay thế nhau.

## 4. Lựa chọn Reactor operators

| Operator | Độ đồng thời | Output order | Khi dùng |
| --- | --- | --- | --- |
| `flatMap(mapper, 6)` | Tối đa 6 active inner publishers | Completion order | Tối ưu throughput, không cần order |
| `flatMapSequential(mapper, 6)` | Tối đa 6 active inner publishers | Input order | Cần order nhưng vẫn muốn concurrency |
| `concatMap(mapper)` | Một inner publisher mỗi lúc | Input order | Tuần tự/strong ordering |
| `Mono.zip(a,b,c)` | Subscribe các Mono nguồn | Một tuple khi đủ | Fan-in nhiều lời gọi độc lập |
| `Flux.merge(...)` | Subscribe nhiều nguồn | Không bảo đảm order | Gộp streams có sẵn |

### 4.1. Không block bên trong WebClient pipeline

~~~java
// SAI: block() có thể chặn Reactor Netty event-loop.
Mono<OrderAggregate> bad = getOrder(orderId)
        .map(order -> new OrderAggregate(
                orderId, order,
                getCustomer(order.customerId()).block(),
                getInventory(order.sku()).block(),
                getPayment(orderId).block()));
~~~

Các methods trên là minh họa. Reactive I/O cần composition:

~~~java
Mono<OrderAggregate> good = getOrder(orderId)
        .flatMap(order ->
                Mono.zip(
                        getCustomer(order.customerId()),
                        getInventory(order.sku()),
                        getPayment(orderId))
                .map(tuple -> new OrderAggregate(
                        orderId,
                        order,
                        tuple.getT1(),
                        tuple.getT2(),
                        tuple.getT3())));
~~~

Đây là fragment giải thích operator; code hoàn chỉnh được trình bày ở mục 9.

### 4.2. Không dùng subscribe() thủ công để “chạy song song”

~~~java
// SAI: subscriptions tách rời outer cancellation/deadline.
ids.forEach(id ->
        loadOne(id).subscribe(this::saveResult));
~~~

Bỏ qua error/cancellation/backpressure có thể tạo công việc chạy tiếp sau khi caller đã ngắt kết nối. Dùng một chain trả về `Flux<AggregateOutcome>` để framework quản lý lifecycle.

## 5. Quy định lab và điều kiện thành công

| Ràng buộc | Giá trị bài tập |
| --- | --- |
| Đầu vào | Tối đa 100 order IDs |
| ID format | ASCII chữ/số/gạch nối, 1–64 ký tự |
| Duplicate IDs | Từ chối trước khi gọi HTTP |
| Concurrent orders | Mặc định 6, config từ 1–32 |
| Timeout mỗi HTTP attempt | 2 giây |
| Retry | Một lần, **chỉ HTTP 503** |
| Backoff | 100ms + jitter |
| Deadline mỗi order | 5 giây gồm GET Order + fan-out + retries |
| 429 | Không retry trong lab; trả explicit source error |
| Output | Một outcome per ID hoặc fail-fast với lỗi schema bất ngờ |
| API response | NDJSON để caller nhận từng kết quả |
| Memory | Giới hạn batch và response codec riêng |
| Telemetry | Đếm logical calls, physical attempts, errors và latency |

Giá trị này chỉ dành cho thực hành, không phải default production. Đặc biệt, **total batch** không được giới hạn bởi timeout 5s mỗi order; nếu caller chỉ có 10s cho toàn batch, cần thêm total deadline hoặc async job.

## 6. Thiết lập dependencies và cấu hình

Dùng Java 17+ với Spring Boot WebFlux, JUnit 5, Reactor Test và MockWebServer 4.x. Ví dụ trong `build.gradle`:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}
~~~

Đảm bảo phiên bản phù hợp dependency management. Trong thực tế, Maven/Gradle config còn cần Spring Boot plugin, Java toolchain và test task. Tên MockWebServer ở đây theo package `okhttp3.mockwebserver` của version 4.x.

Đề xuất sắp xếp source:

~~~text
src/main/java/example/integration/
  PartnerClientsConfig.java
  OrderAggregationService.java
  AggregationController.java
src/test/java/example/integration/
  AggregationHttpTest.java
  ConcurrencyBoundTest.java
  FailureAndTimeoutTest.java
~~~

Cấu hình local minh họa:

~~~yaml
partners:
  orders:
    base-url: http://localhost:19081
  customers:
    base-url: http://localhost:19082
  inventory:
    base-url: http://localhost:19083
  payments:
    base-url: http://localhost:19084

aggregation:
  max-concurrent-orders: 6
~~~

Trong test nên dùng dynamic ports của MockWebServer thay vì phụ thuộc port 1908x.

## 7. WebClient riêng cho từng downstream

Tạo bốn clients ở composition root. Dùng Spring Boot-managed `WebClient.Builder` để giữ customizers, nhưng lưu ý **bốn WebClient facades không tự tạo bốn connection pools độc lập**; nếu cần pool isolation, phải thiết lập ClientHttpConnector/ConnectionProvider phù hợp.

~~~java
package example.integration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class PartnerClientsConfig {

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }

    @Bean("customersWebClient")
    WebClient customersWebClient(
            WebClient.Builder builder,
            @Value("${partners.customers.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }

    @Bean("inventoryWebClient")
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            @Value("${partners.inventory.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }

    @Bean("paymentsWebClient")
    WebClient paymentsWebClient(
            WebClient.Builder builder,
            @Value("${partners.payments.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }
}
~~~

Chọn `builder.clone()` để tránh thay đổi state trên builder chia sẻ. Các bean WebClient có thể share Reactor Netty resources; đó là điều phải kiểm tra khi sizing pool và event loops.

### 7.1. Codec memory limit

Nếu mỗi response chỉ là JSON object nhỏ, có thể đặt codec aggregation limit (theo API/version):

~~~java
WebClient client = builder.clone()
        .baseUrl(baseUrl)
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
~~~

`maxInMemorySize` giới hạn một số decoding/aggregation paths, **không phải** tổng heap cap, tối đa số records hoặc timeout. Với giant JSON arrays, cần bounded streaming/NDJSON hoặc async jobs.

## 8. DTO, success và explicit error contract

Giả sử có những Java records:

~~~java
public record OrderDto(
        String id, String customerId, String sku) {}

public record CustomerDto(String id, String tier) {}

public record InventoryDto(String sku, int available) {}

public record PaymentDto(String orderId, String status) {}

public record OrderAggregate(
        String orderId,
        OrderDto order,
        CustomerDto customer,
        InventoryDto inventory,
        PaymentDto payment) {}

public record SourceError(String source, String code) {}

public record AggregateOutcome(
        String orderId,
        OrderAggregate value,
        SourceError error) {
    public boolean succeeded() { return error == null; }
}
~~~

Ở Java, nếu mỗi record là public top-level, cần tách từng `.java`. Ở service code hoàn chỉnh trong mục 9, ta đưa chúng thành nested records của một public class.

Ví dụ một kết quả lỗi tường minh:

~~~json
{
  "orderId": "A-2",
  "value": null,
  "error": {"source": "payments", "code": "HTTP_503"}
}
~~~

Không dùng `onErrorResume(e -> Mono.empty())` vì sẽ làm một order ID biến mất khỏi output. `succeeded()` là tiện ích Java, không mặc nhiên thành JSON property theo mọi Jackson config; nếu contract cần field `succeeded`, hãy khai báo thành record component hoặc dùng `@JsonProperty` cùng golden JSON test.

## 9. OrderAggregationService: code thực hành hoàn chỉnh

Để dễ sao chép vào một file Java, class dùng nested DTO types và typed exceptions. `fetch` chỉ retry 503 đúng một lần; 429, lỗi cấu hình/auth/codec không được retry mù quáng.

~~~java
package example.integration;

import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.TimeoutException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

@Service
public final class OrderAggregationService {

    public record OrderDto(
            String id, String customerId, String sku) {}
    public record CustomerDto(String id, String tier) {}
    public record InventoryDto(String sku, int available) {}
    public record PaymentDto(String orderId, String status) {}

    public record OrderAggregate(
            String orderId, OrderDto order,
            CustomerDto customer,
            InventoryDto inventory,
            PaymentDto payment) {}

    public record SourceError(String source, String code) {}

    public record AggregateOutcome(
            String orderId, OrderAggregate value, SourceError error) {
        public static AggregateOutcome success(
                String id, OrderAggregate value) {
            return new AggregateOutcome(id, value, null);
        }
        public static AggregateOutcome failure(
                String id, SourceError error) {
            return new AggregateOutcome(id, null, error);
        }
        public boolean succeeded() {
            return error == null;
        }
    }

    private static class UpstreamFailure extends RuntimeException {
        final String source;
        final String code;

        UpstreamFailure(String source, String code) {
            super(source + ": " + code);
            this.source = source;
            this.code = code;
        }
    }

    private static final class Retryable503
            extends UpstreamFailure {
        Retryable503(String source) {
            super(source, "HTTP_503");
        }
    }

    private final WebClient orders;
    private final WebClient customers;
    private final WebClient inventory;
    private final WebClient payments;
    private final int maxConcurrentOrders;

    public OrderAggregationService(
            @Qualifier("ordersWebClient") WebClient orders,
            @Qualifier("customersWebClient") WebClient customers,
            @Qualifier("inventoryWebClient") WebClient inventory,
            @Qualifier("paymentsWebClient") WebClient payments,
            @Value("${aggregation.max-concurrent-orders:6}") int maxConcurrentOrders) {

        if (maxConcurrentOrders < 1 || maxConcurrentOrders > 32) {
            throw new IllegalArgumentException(
                    "maxConcurrentOrders must be 1..32");
        }
        this.orders = Objects.requireNonNull(orders);
        this.customers = Objects.requireNonNull(customers);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.maxConcurrentOrders = maxConcurrentOrders;
    }

    public Flux<AggregateOutcome> aggregate(List<String> orderIds) {
        Objects.requireNonNull(orderIds, "orderIds");
        List<String> ids = List.copyOf(orderIds);

        if (ids.size() > 100) {
            throw new IllegalArgumentException(
                    "Maximum 100 IDs per batch");
        }
        if (new HashSet<>(ids).size() != ids.size()) {
            throw new IllegalArgumentException(
                    "Duplicate order IDs");
        }
        for (String id : ids) {
            if (!id.matches("[A-Za-z0-9-]{1,64}")) {
                throw new IllegalArgumentException("Invalid order ID");
            }
        }

        return Flux.fromIterable(ids)
                .flatMap(id -> loadOne(id)
                        .map(value -> AggregateOutcome.success(id, value))
                        .onErrorResume(
                                UpstreamFailure.class,
                                e -> Mono.just(AggregateOutcome.failure(
                                        id, new SourceError(e.source, e.code))))
                        .onErrorResume(
                                TimeoutException.class,
                                e -> Mono.just(AggregateOutcome.failure(
                                        id, new SourceError(
                                                "aggregation",
                                                "DEADLINE_EXCEEDED"))))
                        .onErrorResume(
                                WebClientRequestException.class,
                                e -> Mono.just(AggregateOutcome.failure(
                                        id, new SourceError(
                                                "http", "REQUEST_FAILURE")))),
                        maxConcurrentOrders);
    }

    private Mono<OrderAggregate> loadOne(String id) {
        return fetch(
                orders, "orders",
                "/v1/orders/{id}", OrderDto.class, id)
                .flatMap(order ->
                        Mono.zip(
                                fetch(customers, "customers",
                                        "/v1/customers/{id}",
                                        CustomerDto.class,
                                        order.customerId()),
                                fetch(inventory, "inventory",
                                        "/v1/inventory/{sku}",
                                        InventoryDto.class,
                                        order.sku()),
                                fetch(payments, "payments",
                                        "/v1/payments/orders/{id}",
                                        PaymentDto.class, id))
                                .map(tuple -> new OrderAggregate(
                                        id, order,
                                        tuple.getT1(),
                                        tuple.getT2(),
                                        tuple.getT3())))
                .timeout(Duration.ofSeconds(5));
    }

    private <T> Mono<T> fetch(
            WebClient client,
            String source,
            String uriTemplate,
            Class<T> type,
            Object... variables) {

        return Mono.defer(() ->
                        client.get()
                                .uri(uriTemplate, variables)
                                .accept(MediaType.APPLICATION_JSON)
                                .retrieve()
                                .onStatus(
                                        status -> status.value() == 503,
                                        response -> Mono.just(
                                                new Retryable503(source)))
                                .onStatus(
                                        HttpStatusCode::isError,
                                        response -> Mono.just(
                                                new UpstreamFailure(
                                                        source,
                                                        "HTTP_" +
                                                        response.getStatusCode()
                                                                .value())))
                                .bodyToMono(type)
                                .switchIfEmpty(Mono.error(
                                        new UpstreamFailure(
                                                source, "EMPTY_BODY"))))
                // Per-attempt upper bound.
                .timeout(Duration.ofSeconds(2))
                .onErrorMap(
                        TimeoutException.class,
                        e -> new UpstreamFailure(
                                source, "ATTEMPT_TIMEOUT"))
                // One retry on HTTP 503 only.
                .retryWhen(
                        Retry.backoff(1, Duration.ofMillis(100))
                                .maxBackoff(Duration.ofMillis(250))
                                .jitter(0.5)
                                .filter(e -> e instanceof Retryable503)
                                .onRetryExhaustedThrow(
                                        (spec, signal) -> signal.failure()));
    }
}
~~~

### 9.1. Phân tích semantics của implementation

- `aggregate` kiểm tra input trước HTTP, chặn batch quá lớn và duplicate.
- `Flux.fromIterable(ids)` chưa thực hiện I/O cho tới khi có subscription.
- `flatMap(...,maxConcurrentOrders)` giữ tối đa N logical orders active cho một subscription.
- `loadOne` bắt đầu bằng GET Orders; sau đó `Mono.zip` subscribe ba calls độc lập.
- `timeout(2s)` đặt **trước** retry nên giới hạn từng attempt.
- `retryWhen(Retry.backoff(1,...))` chỉ retry typed 503, tối đa **hai total attempts**.
- `onRetryExhaustedThrow` giữ typed failure để phân loại source.
- `timeout(5s)` bao cả một order: Orders fetch, fan-out và waits.
- `onErrorResume` chuyển các lỗi đã nhận diện thành per-order outcome, không bỏ mất ID.
- Unexpected codec/schema exceptions **fail-fast** ở batch level trong bản lab; không che programmer/protocol bugs.
- Không có `block()` hoặc `subscribe()` tự phát trong mapper.

### 9.2. Retry 429 cố ý chưa được bật

HTTP 429 được map thành `HTTP_429` rồi trả explicit failure. Lab không retry nó vì chưa có `Retry-After` parser và shared partner rate limiter. Trong production có thể cho phép retry 429 khi policy hỗ trợ delay-seconds/HTTP-date, tổng deadline, retry budget và upstream quota. Không retry 429 chỉ bằng `Retry.fixedDelay` rồi giả định đã tuân thủ server.

### 9.3. Giới hạn rõ ràng của phiên bản đầu

Code vẫn cần hardening production: shared bulkhead xuyên batches, rate limiter, dedicated connection provider/pool isolation, auth/TLS/proxy, metrics/tracing, bounded codec, end-to-end **batch** deadline, backpressure tests và mapping errors theo business contract. `WebClientRequestException` được trả `REQUEST_FAILURE`, **không** retry vì nguyên nhân có thể bao gồm TLS trust/hostname failure.

Đặc biệt, một order có deadline 5s không có nghĩa 100 orders với concurrency 6 hoàn thành trong 5s; đó có thể là nhiều waves. Nếu caller có batch deadline 10s, thêm outer timeout hoặc chuyển sang asynchronous job.

## 10. Endpoint WebFlux phát NDJSON

~~~java
package example.integration;

import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/aggregations")
public final class AggregationController {
    private final OrderAggregationService service;

    public AggregationController(OrderAggregationService service) {
        this.service = service;
    }

    @GetMapping(
            value = "/orders",
            produces = MediaType.APPLICATION_NDJSON_VALUE)
    public Flux<OrderAggregationService.AggregateOutcome>
    aggregate(@RequestParam("ids") List<String> ids) {
        return service.aggregate(ids);
    }
}
~~~

Một response NDJSON có thể như sau:

~~~text
{"orderId":"A-2","value":{"orderId":"A-2","order":{"id":"A-2","customerId":"C-2","sku":"SKU-2"},"customer":{"id":"C-2","tier":"SILVER"},"inventory":{"sku":"SKU-2","available":4},"payment":{"orderId":"A-2","status":"SETTLED"}},"error":null}
{"orderId":"A-1","value":null,"error":{"source":"payments","code":"HTTP_503"}}
~~~

NDJSON gồm **mỗi JSON object trên một dòng**, không phải JSON array. Các records có thể phát theo completion order. Nếu business yêu cầu JSON array, có thể dùng `collectList()` **sau khi giới hạn đầu vào và memory**; điều đó đợi cả batch và tăng buffering. Input validation errors nên được map sang HTTP 400 bằng controller advice, không thành HTTP 500 mặc định.

## 11. Giữ thứ tự khi contract yêu cầu

`flatMap` phát kết quả theo thời điểm hoàn thành, không theo thứ tự input. Với `[A-1,A-2,A-3]`, response có thể là `[A-2,A-3,A-1]`. Kết quả luôn mang `orderId` nên caller có thể ghép được.

Nếu API yêu cầu đúng thứ tự:

~~~java
Flux<AggregateOutcome> ordered =
        Flux.fromIterable(ids)
                .flatMapSequential(
                        id -> loadOne(id)
                                .map(value ->
                                        AggregateOutcome.success(id, value))
                                .onErrorResume(
                                        UpstreamFailure.class,
                                        e -> Mono.just(
                                                AggregateOutcome.failure(
                                                        id,
                                                        new SourceError(
                                                                e.source,
                                                                e.code)))),
                        maxConcurrentOrders,
                        1);
~~~

Ví dụ này rút gọn error mapping để tập trung vào operator. `flatMapSequential` vẫn subscribe đồng thời tối đa N inner publishers, nhưng có thể giữ kết quả A-2/A-3 trong buffer khi A-1 chậm (**head-of-line blocking**). `concatMap` giữ thứ tự bằng cách xử lý từng ID một và giảm concurrency xuống 1.

Nếu caller yêu cầu một JSON array:

~~~java
Mono<List<AggregateOutcome>> results =
        service.aggregate(ids).collectList();
~~~

Cách này chỉ nên dùng khi input/output có giới hạn bytes và count. `collectList()` đợi tất cả IDs xong, tăng buffering và không còn stream kết quả incremental.

## 12. Partial results và xử lý lỗi đúng nghiệp vụ

Bài thực hành chọn **per-order outcome**: một order bị lỗi ở Payments sẽ có `SourceError("payments","HTTP_503")`, các orders khác vẫn có thể thành công. Một lỗi schema/decoder không dự đoán được vẫn fail-fast, vì che nó thành “không có dữ liệu” có thể nguy hiểm.

| Policy | Hành vi | Phù hợp |
| --- | --- | --- |
| Fail-fast batch | Một source lỗi làm hủy batch | All-or-nothing processing |
| Per-order outcome | Mỗi ID có success hoặc error | Dashboard/batch read |
| Per-source partial | Có thể thiếu một field với error metadata | Optional enrichment |
| Stale cache | Trả dữ liệu cũ + freshness marker | Có contract freshness |
| Retry bounded | Thử lại typed transient failures | Read-only operation |
| Async reconciliation | Job xử lý tiếp/ghi checkpoint | Batches lớn |

**Không bịa dữ liệu:**

~~~java
// SAI: không thể suy rằng Payments đã thanh toán.
return getPayment(orderId)
        .onErrorReturn(new PaymentDto(orderId, "SETTLED"));
~~~

**Không âm thầm bỏ ID:**

~~~java
// SAI: khi lỗi, orderId biến mất khỏi results.
return loadOne(orderId)
        .onErrorResume(e -> Mono.empty());
~~~

Nếu business chấp nhận payment field optional, hãy dùng `Optional`/nullable field kèm explicit error source/category, không mặc định success.

### 12.1. Phân loại errors

| Lỗi | Category | Retry trong lab |
| --- | --- | --- |
| 200 valid JSON | Success | No |
| 404 | Not found | No |
| 400/422 | Bad input/contract | No |
| 401/403 | Authentication/permission | No |
| 429 | Throttled | No |
| 503 | Transient unavailable | **Một lần** |
| 200 malformed JSON | Decoder/protocol error | No |
| Connect refused | Request failure | No |
| TLS hostname/trust failure | Security/config | No |
| Per-attempt timeout | ATTEMPT_TIMEOUT | No |
| Total order deadline | DEADLINE_EXCEEDED | No |
| Caller cancellation | Cancelled | No |

Một `WebClientRequestException` có thể bọc lỗi TLS/config, nên không retry tất cả theo superclass này. Nếu phiên bản production muốn retry network failures, phải phân loại root cause và chứng minh tính an toàn của operation.

## 13. Timeout có nhiều phạm vi

~~~mermaid
flowchart TD
    A["aggregate(ids): batch subscription"] --> B["flatMap concurrency=6"]
    B --> C["loadOne(A-1): total 5 seconds"]
    C --> D["Orders GET: attempt timeout 2s"]
    D --> E["Optional retry HTTP 503 + backoff"]
    E --> F["Mono.zip Customer/Inventory/Payment"]
    F --> G["Each GET: attempt timeout 2s"]
    G --> H["AggregateOutcome success/error"]
~~~

- `timeout(2s)` **trước** `retryWhen`: mỗi attempt của một GET.
- `retryWhen(Retry.backoff(1,...))`: tối đa một retry, thêm backoff.
- `timeout(5s)` ngoài `loadOne`: tổng một order gồm Orders + ba downstream + retries.
- Không có global batch deadline trong service mặc định.

Với 100 IDs và concurrency=6, batch có nhiều waves. Nhiều orders mỗi cái hoàn thành trong 5s không có nghĩa toàn batch hoàn tất sau 5s.

### 13.1. Cẩn thận với Flux.timeout

~~~java
Flux<AggregateOutcome> idleTimed =
        service.aggregate(ids).timeout(Duration.ofSeconds(10));
~~~

Ở `Flux`, overload `timeout(Duration)` là **timeout giữa các tín hiệu**, không nhất thiết là một total batch wall-clock deadline. Nếu yêu cầu cả batch phải hoàn tất trong 10s và chấp nhận buffering vì input bounded:

~~~java
Mono<List<AggregateOutcome>> wholeBatch =
        service.aggregate(ids)
                .collectList()
                .timeout(Duration.ofSeconds(10));
~~~

`Mono.timeout(10s)` ở đây giới hạn toàn batch completion, nhưng `collectList` tiêu tốn memory và cần cap output bytes. Với streaming, có thể xây total deadline bằng một monotonic time budget/cancellation source và propagate remaining time; phải kiểm thử không biến partial stream bị cắt thành thành công.

### 13.2. Cancellation

Khi caller hủy subscription:

- `flatMap` cancel active inner publishers.
- HTTP connector cố gắng hủy I/O và giải phóng resources.
- Retry timers không nên tiếp tục gửi calls sau cancel.
- Không tạo manual `subscribe()` lồng bên trong mapper.
- Cancellation không bảo đảm remote side effects đã rollback; lab chỉ thực hiện GET.

## 14. Retry amplification dù concurrency giới hạn

50 orders × 4 GETs = 200 requests ban đầu. Nếu mọi GET 503 một lần rồi thành công, **tối đa 400 application-level attempts**.

Actual HTTP requests có thể nhiều hơn do transparent retry, auth refresh, redirect; hoặc ít hơn do `Mono.zip` hủy sibling calls khi một source lỗi. Đếm bằng HTTP loopback server và engine metrics.

### 14.1. Retry giữ slot logical order

Trong service, `fetch(...)` bao gồm backoff, vì thế một order vẫn active trong `flatMap` khi chờ retry. Điều này giảm số orders đang tiến hành nhưng có thể làm throughput thấp hơn. Một shared bulkhead bên ngoài toàn retry chain cũng có thể giữ permit suốt delay; cần lựa chọn thứ tự operators có chủ đích.

### 14.2. 429 và Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 4
~~~

`Retry-After: 4` là **4 giây**, không phải 4ms; header còn có HTTP-date. Reactor `Retry.backoff` không tự parse `Retry-After`. Bài lab cố ý trả `HTTP_429` thay vì retry trước khi có shared rate limiter, deadline và parser.

### 14.3. Không áp dụng GET retry policy cho POST

Một POST có thể được server commit rồi response bị mất. Nếu mở rộng bài với POST, chỉ retry khi upstream có idempotency contract rõ; dùng **cùng key và payload** trong một logical command, và reconcile outcome unknown. Không đồng thời gọi hai payment POST để giảm latency.

## 15. Bulkhead dùng chung giữa các batch subscriptions

Giới hạn `flatMap(...,6)` chỉ tồn tại ở một subscription. Nếu có 10 callers đồng thời, có thể tới 60 active logical orders. Muốn bảo vệ riêng Payments trên toàn JVM, dùng shared bulkhead:

~~~java
import java.time.Duration;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;

import reactor.core.publisher.Mono;

Bulkhead paymentsBulkhead = Bulkhead.of(
        "payments",
        BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build());

Mono<PaymentDto> guarded = fetch(
        payments, "payments",
        "/v1/payments/orders/{id}",
        PaymentDto.class, orderId)
        .transformDeferred(
                BulkheadOperator.of(paymentsBulkhead));
~~~

Đây là fragment, cần Resilience4j Bulkhead và Reactor integration versions tương thích. `paymentsBulkhead` phải là **bean singleton/shared** được inject vào mọi service instances trong JVM, không tạo mới trong từng request. Nó không tự áp dụng global bound qua **nhiều replicas**. Khi hết permit, `BulkheadFullException` cần được map thành overloaded error, không retry vô hạn.

**Thứ tự operator quan trọng:** Ví dụ đặt bulkhead ngoài `fetch` gồm retry; permit có thể bị giữ trong thời gian backoff. Để permit chỉ giữ khi một network attempt active, tách `oneAttempt`, đặt bulkhead vào attempt, retry ở phía ngoài và viết test cancellation/retry.

### 15.1. Các giới hạn không thay thế nhau

| Cơ chế | Giới hạn | Không thay thế |
| --- | --- | --- |
| flatMap concurrency | Active inner publishers/batch | Global JVM protection |
| Shared bulkhead | Active operations/downstream | Rate limit |
| Rate limiter | Requests bắt đầu/giây | Connection pool |
| Connection pool | Connections/streams/pending | Logical batch queue |
| Timeout/deadline | Thời gian chờ | Idempotency |
| Retry budget | Attempts/delay | Server error correction |
| Circuit breaker | Admission khi downstream lỗi | Concurrency/rate policy |

HTTP/2 có thể multiplex nhiều streams trên một TCP connection, vì thế `maxConnections=8` không chứng minh chỉ có tám HTTP requests active. Ngược lại, pool limit nhỏ có thể tạo pending queue rất lớn nếu không có bulkhead/backpressure.

## 16. Pool isolation theo downstream

Bốn WebClient facades ở mục 7 **có thể chia sẻ** Reactor Netty resources. Nếu Catalog streaming hoặc Payments bị chậm, cần đánh giá có nên cô lập connection pools theo downstream/trust boundary không.

Ví dụ tạo connector riêng cho Payments:

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("payments-pool")
                .maxConnections(12)
                .pendingAcquireMaxCount(24)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .build();

HttpClient http = HttpClient.create(pool)
        .responseTimeout(Duration.ofSeconds(2));

WebClient paymentsClient = WebClient.builder()
        .baseUrl(paymentsBaseUrl)
        .clientConnector(new ReactorClientHttpConnector(http))
        .build();

// Dispose provider at managed application shutdown:
// pool.dispose();
~~~

`paymentsBaseUrl` là configuration variable, không được khai báo trong fragment. Khi tự tạo connector, kiểm tra lại Spring Boot customizers, TLS/proxy settings, Observation và lifecycle. `ConnectionProvider` cần được đóng khi hết in-flight requests; tách pool làm tăng tổng resource usage, cần capacity planning. Với nhiều replicas, mỗi instance có pool riêng và tổng connections/rate có thể lớn hơn nhiều.

## 17. Backpressure, buffering và memory

Một batch 100 IDs đã bounded, nhưng nếu downstream consumer rất chậm, completed inner publishers vẫn có thể được buffer; `flatMap(concurrency)` không phải global memory cap. Cần:

- Max input count, request URL/query size.
- Max JSON response decoded bytes/codec memory.
- Bounded orders per batch.
- Shared per-service bulkheads/rate limiter.
- Pool pending limits.
- Không `collectList()` với unbounded source.
- Cân nhắc `flatMapSequential` có thể buffer head-of-line.
- Slow subscriber/cancellation tests.
- CPU/heap/GC and event-loop metrics.
- Batch deadline hoặc async job cho khối lượng lớn.

Khi một batch cần xử lý 100.000 IDs, tổng fan-out có thể lên tới 400.000 GETs chưa retry. Một HTTP connection kéo dài có thể vượt gateway timeout. Hãy cân nhắc async job có checkpoint, persisted outcomes, paging và bounded workers thay vì tăng concurrency vô hạn.

### 17.1. DataBuffer ownership và response body lifecycle

Trong WebFlux/Reactor Netty, một số `DataBuffer` được backed bởi Netty reference-counted `ByteBuf`. Khi dùng `.bodyToMono(OrderDto.class)`, decoder chuẩn quản lý việc tiêu thụ body; nhưng nếu tự nhận raw `DataBuffer`, consumer phải tuân thủ ownership/release semantics của API. Buffer leak có thể xuất hiện khi error hoặc cancellation làm đường xử lý bị bỏ dở.

Ví dụ chỉ đếm kích thước chunks của một binary response, **không** parse JSON:

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;

Flux<Integer> chunkSizes = webClient.get()
        .uri("/v1/binary")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .map(buffer -> {
            try {
                return buffer.readableByteCount();
            } finally {
                DataBufferUtils.release(buffer);
            }
        })
        .doOnDiscard(
                DataBuffer.class,
                DataBufferUtils::release);
~~~

`webClient` là một instance được cấu hình sẵn; đoạn code trên chỉ minh họa lifecycle. Nếu ứng dụng chỉ cần JSON DTO, **đừng** hạ xuống raw DataBuffer rồi chuyển qua String và parse lại. `DataBufferUtils.join(...)` là aggregation có thể tiêu tốn memory/copy, không tự biến pipeline thành zero-copy. Kiểm thử error, cancellation, discard, codec limits và event-loop utilization trước khi thay đổi con đường decode mặc định.

## 18. Metrics và tracing phải đếm đúng

Đề xuất metrics **minh họa** (không mặc định do WebClient cung cấp):

| Metric | Scope |
| --- | --- |
| aggregation.batch.total | Một lần gọi batch API |
| aggregation.order.total | Mỗi order item |
| aggregation.order.inflight | Active logical items |
| aggregation.order.duration | Từ Orders lookup đến fan-in |
| integration.http.attempts | Physical HTTP attempts |
| integration.retry.count | Attempts sau initial |
| integration.source.errors | 404/429/503/timeout/decoder theo source |
| integration.pool.pending | Chờ connection |
| integration.pool.acquire.duration | Acquire wait |
| aggregation.partial.results | Batch có per-ID errors |
| aggregation.batch.duration | Completion toàn batch |
| jvm.gc.pause | GC pressure |

Tags gồm downstream, operation template, outcome, status class và client version; không dùng raw order ID, token, tenant ID, full URL/query hoặc idempotency key trong metric labels.

### 18.1. HTTP 200 không có nghĩa cả batch thành công

Streaming endpoint có thể trả HTTP 200 NDJSON gồm 48 successes và 2 failure objects. Nếu chỉ xem `http.server.requests{status=200}`, dashboard sẽ bỏ sót business failures. Ghi `partial_failure_count` và error categories theo item.

### 18.2. Tracing và context

Một parent span cho batch, mỗi item/HTTP attempt có span/event nếu sampling phù hợp. Trong Reactor, context propagation qua scheduler/thread switch cần được kiểm tra; không dựa vào Java ThreadLocal thủ công mà không có bridge. Tracing 100% cho fan-out lớn có thể tăng overhead, nên chọn sampling và retention đúng chính sách.

## 19. Failure matrix thực hành

| Scenario | Outcome | Cần assert |
| --- | --- | --- |
| Bốn sources trả 200 JSON | Success | Đủ 4 DTO |
| Orders 404 | Failure orders/HTTP_404 | Không gọi 3 sources sau |
| Customer 503 → 200 | Success | Customer gọi đúng 2 attempts |
| Payment 503 → 503 | Failure payments/HTTP_503 | Không có attempt thứ 3 |
| Inventory 429 | Failure inventory/HTTP_429 | Không retry 429 |
| Customer 204 empty | Failure customers/EMPTY_BODY | Không silently empty |
| Slow response >2s | ATTEMPT_TIMEOUT của đúng source | Dừng attempt đúng policy |
| Total order >5s | DEADLINE_EXCEEDED | Không để treo mãi |
| ID invalid/duplicate | Local validation | 0 HTTP calls |
| Caller cancel | Cancelled stream | Không gửi retry mới |
| Malformed JSON | Decoder error | Không biến thành success |

Nếu một nguồn trong `Mono.zip` fail, các nguồn khác có thể đã nhận HTTP requests dù bị cancel. Vì vậy không suy ra chính xác total wire count chỉ từ số outcomes.

## 20. Những anti-pattern cần tránh

**“flatMap không giới hạn luôn an toàn.”** Không. Với input lớn, subscription count và pool queue có thể tăng mạnh.

**“flatMap(...,6) bảo vệ Payments cả cluster.”** Không. Mỗi batch có cap riêng, replicas khác nhau vẫn tăng tải.

**“Pool maxConnections=6 nghĩa sáu HTTP/2 requests.”** Không mặc nhiên; HTTP/2 multiplexing khác HTTP/1.1.

**“Connection cap cũng giới hạn requests/second.”** Sai. Calls nhanh có thể vượt quota.

**“Mono.zip sẽ trả tuple nếu một nguồn Mono.empty().”** Không; phải có một value từ mỗi nguồn.

**“Một downstream lỗi nên giả state=SETTLED.”** Sai nghiệp vụ.

**“onErrorResume(e -> Mono.empty()) là xử lý partial.”** Nó xóa item khỏi output.

**“WebClientRequestException luôn transient.”** Có thể do TLS trust/hostname/config.

**“Retry.backoff tự đọc Retry-After.”** Không.

**“Tăng concurrency càng cao càng nhanh.”** Pool pending, CPU, GC và 429 có thể tăng p99.

**“block() trong map vẫn reactive.”** Nó blocking và có thể làm tắc event-loop.

**“WebClient mới cho từng ID giúp độc lập.”** Tạo engine/connection pools không cần thiết.

**“NDJSON tự giữ order.”** flatMap phát theo completion time.

**“Cancel caller nghĩa partner hủy mọi work.”** Không bảo đảm, nhất là writes.

**“JUnit ra đủ results là đã test concurrency.”** Phải đo peak in-flight hoặc controlled permits.

**“Một 503 retry chỉ thêm một HTTP call cho toàn batch.”** Mỗi source/ID có policy riêng.

## 21. Kiến trúc kiểm thử

| Tầng | Công cụ | Bằng chứng |
| --- | --- | --- |
| Reactor concurrency | StepVerifier virtual time | Active publishers ≤ N |
| Domain JSON mapping | Jackson/JUnit | DTO đúng |
| HTTP request contract | MockWebServer | Method/path/header/body |
| Retry | MockWebServer/virtual scheduler | Đúng attempts và delay policy |
| Partial error | MockWebServer | Có failure item, không mất ID |
| Timeout/cancel | Controlled delayed response | Cancellation/release |
| Shared bulkhead | Fake async Mono và singleton bulkhead | Global per-JVM cap |
| Pool/network | Reactor Netty metrics + loopback load | Connection/queue/tail latency |
| End-to-end | Load test với synthetic server | p95/p99, errors, QPS, GC |

`MockRestServiceServer` là công cụ chặn request-factory của Spring RestClient/RestTemplate, không thích hợp để chứng minh Reactor Netty network behavior trực tiếp. Với WebClient dùng fake `ExchangeFunction`, MockWebServer hoặc WireMock; mỗi công cụ trả lời câu hỏi khác nhau.

## 22. Unit test concurrency với StepVerifier virtual time

Test concurrency đúng phải **đếm số công việc đang active tại cùng một thời điểm**, không chỉ assert cuối cùng nhận đủ kết quả. Dùng `Mono.defer` để tăng counter khi inner publisher được subscribe, `doFinally` để giảm counter khi complete/error/cancel, và `Mono.delay` để mô phỏng một call đang chờ.

~~~java
package example.integration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ConcurrencyBoundTest {

    @Test
    void flatMapNeverSubscribesMoreThanThreeActiveJobs() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Flux.range(1, 12)
                        .flatMap(id -> Mono.defer(() -> {
                            int current = active.incrementAndGet();

                            peak.accumulateAndGet(
                                    current, Math::max);

                            return Mono.delay(
                                            Duration.ofMillis(100))
                                    .map(tick -> id)
                                    .doFinally(signal ->
                                            active.decrementAndGet());
                        }), 3))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(2))
                .expectNextCount(12)
                .verifyComplete();

        assertEquals(3, peak.get());
        assertEquals(0, active.get());
    }
}
~~~

### 22.1. Test chứng minh gì?

- Source có 12 IDs.
- Chỉ tối đa 3 inner Monos active ở một thời điểm.
- Mỗi inner mất 100ms **virtual time**, không cần ngủ 1,2s thực.
- Kết thúc không còn active inner publishers.
- Không kiểm tra TCP, TLS hay WebClient connector — đây là **operator-level test**.

`StepVerifier.withVirtualTime` phải nhận một **supplier tạo publisher bên trong**, để time-dependent operators dùng scheduler ảo; nếu code đã capture một scheduler thật từ trước, virtual time không tự thay thế nó. Test không nên dựa vào thứ tự emissions của `flatMap`; chúng có thể cùng đến một tick.

### 22.2. Cancellation không tạo thêm công việc

~~~java
@Test
void cancellingStopsPendingItems() {
    AtomicInteger subscribed = new AtomicInteger();
    AtomicInteger terminated = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 100)
                    .flatMap(id -> Mono.defer(() -> {
                        subscribed.incrementAndGet();

                        return Mono.delay(Duration.ofDays(1))
                                .map(tick -> id)
                                .doFinally(signal ->
                                        terminated.incrementAndGet());
                    }), 3))
            .expectSubscription()
            .then(() -> assertEquals(
                    3, subscribed.get()))
            .thenCancel()
            .verify();

    assertEquals(3, subscribed.get());
    assertEquals(3, terminated.get());
}
~~~

Đặt method này trong `ConcurrencyBoundTest` ở trên. Nó đo việc Reactor cancel inner publishers, không chứng minh HTTP server đã dừng remote processing; để kiểm tra connector/body release, dùng controlled HTTP integration test.

### 22.3. Đo concurrency **trong cùng service pipeline**

Ở ví dụ trên, mỗi Mono đại diện một logical order. Nếu muốn chứng minh tổng HTTP in-flight trên bốn downstream, đặt counters vào fake HTTP `ExchangeFunction` hoặc test server và phân loại theo service. Đừng dùng counter bên ngoài `Mono.zip` rồi kết luận toàn hệ thống chỉ có ba HTTP requests; mỗi active order có thể fan-out ba requests.

## 23. HTTP integration test với bốn MockWebServer

Để tránh phụ thuộc endpoint production, ta dựng bốn HTTP servers loopback và trả JSON theo ID được gọi. Test xác minh:

- Mỗi order gọi Orders trước, sau đó customer/inventory/payment.
- Hai IDs trả hai outcomes đầy đủ.
- HTTP request count tới mỗi downstream đúng hai.
- GET path và Accept header đúng.
- Kết quả không bị ghép nhầm nếu responses hoàn thành khác thứ tự.

Ví dụ sau sử dụng MockWebServer 4.x:

~~~java
package example.integration;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

import example.integration.OrderAggregationService.AggregateOutcome;

class AggregationHttpTest {

    private static MockResponse json(String body) {
        return new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody(body);
    }

    private static String lastSegment(RecordedRequest request) {
        String path = request.getPath();
        return path.substring(path.lastIndexOf('/') + 1);
    }

    private static final class Partners implements AutoCloseable {
        final MockWebServer orders = new MockWebServer();
        final MockWebServer customers = new MockWebServer();
        final MockWebServer inventory = new MockWebServer();
        final MockWebServer payments = new MockWebServer();

        Partners() throws IOException {
            orders.start();
            customers.start();
            inventory.start();
            payments.start();

            orders.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/orders/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String id = lastSegment(request);
                    String suffix =
                            id.substring(id.lastIndexOf('-') + 1);

                    return json(
                            "{\"id\":\"" + id +
                            "\",\"customerId\":\"C-" + suffix +
                            "\",\"sku\":\"SKU-" + suffix + "\"}");
                }
            });

            customers.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/customers/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String id = lastSegment(request);
                    return json(
                            "{\"id\":\"" + id +
                            "\",\"tier\":\"GOLD\"}");
                }
            });

            inventory.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/inventory/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String sku = lastSegment(request);
                    return json(
                            "{\"sku\":\"" + sku +
                            "\",\"available\":8}");
                }
            });

            payments.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/payments/orders/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String orderId = lastSegment(request);
                    return json(
                            "{\"orderId\":\"" + orderId +
                            "\",\"status\":\"SETTLED\"}");
                }
            });
        }

        OrderAggregationService service(int concurrency) {
            return new OrderAggregationService(
                    WebClient.builder()
                            .baseUrl(orders.url("/").toString())
                            .build(),
                    WebClient.builder()
                            .baseUrl(customers.url("/").toString())
                            .build(),
                    WebClient.builder()
                            .baseUrl(inventory.url("/").toString())
                            .build(),
                    WebClient.builder()
                            .baseUrl(payments.url("/").toString())
                            .build(),
                    concurrency);
        }

        @Override
        public void close() throws IOException {
            orders.shutdown();
            customers.shutdown();
            inventory.shutdown();
            payments.shutdown();
        }
    }

    @Test
    void joinsFourSourcesForEachOrder() throws Exception {
        try (Partners p = new Partners()) {
            List<AggregateOutcome> results =
                    p.service(2)
                            .aggregate(List.of("A-1", "A-2"))
                            .collectList()
                            .block(Duration.ofSeconds(10));

            assertNotNull(results);
            assertEquals(2, results.size());
            assertTrue(results.stream()
                    .allMatch(AggregateOutcome::succeeded));

            Set<String> ids = results.stream()
                    .map(AggregateOutcome::orderId)
                    .collect(Collectors.toSet());

            assertEquals(Set.of("A-1", "A-2"), ids);

            for (AggregateOutcome outcome : results) {
                assertEquals(
                        outcome.orderId(),
                        outcome.value().order().id());
                assertEquals(
                        outcome.value().order().customerId(),
                        outcome.value().customer().id());
                assertEquals(
                        outcome.value().order().sku(),
                        outcome.value().inventory().sku());
                assertEquals(
                        outcome.orderId(),
                        outcome.value().payment().orderId());
            }

            assertEquals(2, p.orders.getRequestCount());
            assertEquals(2, p.customers.getRequestCount());
            assertEquals(2, p.inventory.getRequestCount());
            assertEquals(2, p.payments.getRequestCount());

            RecordedRequest request =
                    p.orders.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(request);
            assertEquals("GET", request.getMethod());
            assertTrue(request.getPath()
                    .startsWith("/v1/orders/"));
            assertEquals(
                    "application/json",
                    request.getHeader("Accept"));
        }
    }

    @Test
    void payment503TwiceProducesExplicitFailure()
            throws Exception {

        try (Partners p = new Partners()) {
            p.payments.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    return new MockResponse().setResponseCode(503);
                }
            });

            List<AggregateOutcome> results =
                    p.service(2)
                            .aggregate(List.of("A-1"))
                            .collectList()
                            .block(Duration.ofSeconds(10));

            assertNotNull(results);
            assertEquals(1, results.size());

            AggregateOutcome failure = results.get(0);
            assertFalse(failure.succeeded());
            assertEquals("A-1", failure.orderId());
            assertEquals("payments", failure.error().source());
            assertEquals("HTTP_503", failure.error().code());

            // Initial + exactly one 503 retry.
            assertEquals(2, p.payments.getRequestCount());
        }
    }

    @Test
    void invalidOrDuplicateIdsNeverStartHttpCalls()
            throws Exception {

        try (Partners p = new Partners()) {
            OrderAggregationService service = p.service(2);

            assertThrows(
                    IllegalArgumentException.class,
                    () -> service.aggregate(
                            List.of("A-1", "A-1")));

            assertThrows(
                    IllegalArgumentException.class,
                    () -> service.aggregate(
                            List.of("invalid/id")));

            assertEquals(0, p.orders.getRequestCount());
            assertEquals(0, p.payments.getRequestCount());
        }
    }
}
~~~

### 23.1. Điều test chứng minh và không chứng minh

Test qua HTTP socket loopback, không chỉ mock Java method. Nó xác minh request paths, Accept, JSON bodies, count và một retry 503. Tuy nhiên:

- Nó không tự chứng minh HTTPS hostname verification, proxy hoặc mTLS.
- `getRequestCount()` đếm requests mà server **đã nhận**, không đếm connect attempts thất bại trước khi đến server.
- Test này không đo max in-flight HTTP requests: muốn đo cần concurrency counters ở Dispatcher/signal lifecycle hoặc engine instrumentation.
- Không dùng response time/latency từ localhost làm đại diện production WAN.
- Test không chứng minh rate limiter hoặc global bulkhead across many callers.

### 23.2. Vì sao test không assert response order?

Hai IDs cùng thực thi qua `flatMap` nên A-2 có thể hoàn thành trước A-1. Test dùng `Set<String>` để kiểm tra IDs, rồi đối chiếu `order.id`/`customer.id`/`inventory.sku`/`payment.orderId` **trong từng AggregateOutcome**. Đó là kiểm tra semantic fan-in đúng.

Nếu dùng `flatMapSequential`, có thể thêm assertion thứ tự A-1 trước A-2, đồng thời phải test head-of-line buffering.

### 23.3. Count tối đa của test Payment 503

Khi Payment cho A-1 trả 503 hai lần, `payments.getRequestCount()==2`. Orders, Customers và Inventory có thể nhận các requests và bị hủy/complete tùy timing; không assert bừa chính xác số requests của sibling sources trong nhánh lỗi, trừ khi Dispatcher/test đã điều khiển timing deterministically.

## 24. Bổ sung test 429, 404 và empty body

Đặt các methods sau trong `AggregationHttpTest` dùng fixture `Partners` ở mục 23.

### 24.1. HTTP 429 không retry trong lab

~~~java
@Test
void inventory429DoesNotRetry() throws Exception {
    try (Partners p = new Partners()) {
        p.inventory.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return new MockResponse()
                        .setResponseCode(429)
                        .addHeader("Retry-After", "3");
            }
        });

        List<AggregateOutcome> outcomes =
                p.service(1)
                        .aggregate(List.of("A-1"))
                        .collectList()
                        .block(Duration.ofSeconds(10));

        assertNotNull(outcomes);
        assertEquals(1, outcomes.size());
        assertFalse(outcomes.get(0).succeeded());
        assertEquals(
                "inventory", outcomes.get(0).error().source());
        assertEquals(
                "HTTP_429", outcomes.get(0).error().code());

        // Intentionally NOT retried by lab policy.
        assertEquals(1, p.inventory.getRequestCount());
    }
}
~~~

`Retry-After: 3` không được parse trong bản lab. Kết quả đúng là trả failure thay vì gửi request trước ba giây. Trong phần nâng cao, nếu muốn retry 429, cần code parser + fake clock/virtual time + tổng deadline và test `Retry-After` seconds/HTTP-date.

### 24.2. Orders 404 không fan-out

~~~java
@Test
void missingOrderNeverRequestsOtherServices()
        throws Exception {

    try (Partners p = new Partners()) {
        p.orders.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return new MockResponse().setResponseCode(404);
            }
        });

        List<AggregateOutcome> outcomes =
                p.service(1)
                        .aggregate(List.of("A-1"))
                        .collectList()
                        .block(Duration.ofSeconds(10));

        assertNotNull(outcomes);
        assertEquals(1, outcomes.size());
        assertEquals(
                "orders", outcomes.get(0).error().source());
        assertEquals(
                "HTTP_404", outcomes.get(0).error().code());

        assertEquals(1, p.orders.getRequestCount());
        assertEquals(0, p.customers.getRequestCount());
        assertEquals(0, p.inventory.getRequestCount());
        assertEquals(0, p.payments.getRequestCount());
    }
}
~~~

### 24.3. Empty body phải có lỗi rõ

~~~java
@Test
void emptyCustomerBodyIsNotTreatedAsSuccess()
        throws Exception {

    try (Partners p = new Partners()) {
        p.customers.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return new MockResponse().setResponseCode(204);
            }
        });

        List<AggregateOutcome> outcomes =
                p.service(1)
                        .aggregate(List.of("A-1"))
                        .collectList()
                        .block(Duration.ofSeconds(10));

        assertNotNull(outcomes);
        assertEquals(1, outcomes.size());
        assertFalse(outcomes.get(0).succeeded());
        assertEquals(
                "customers", outcomes.get(0).error().source());
        assertEquals(
                "EMPTY_BODY", outcomes.get(0).error().code());
    }
}
~~~

Đây là bài lab: một CustomerDto bắt buộc nên 204/empty body được xem là vi phạm response contract. Với một DELETE 204 hợp lệ, mapping phải khác.

## 25. Test deadline, cancellation và backpressure

### 25.1. Delayed response với MockWebServer

MockWebServer có thể trì hoãn headers/body để kiểm tra timeout:

~~~java
new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeadersDelay(3, TimeUnit.SECONDS)
        .setBody("""
                {"id":"A-1","customerId":"C-1","sku":"SKU-1"}
                """);
~~~

Đưa response vào Orders dispatcher/queue test, và assert operation A-1 trả `SourceError("orders","ATTEMPT_TIMEOUT")` khi per-attempt timeout là 2s. Không cần để test chờ nhiều giây nếu đã tách HTTP client adapter và inject Reactor scheduler/fake ExchangeFunction; nên dành các tests socket-level delay ngắn/ít cases, test logic timeout bằng virtual time.

**Lưu ý:** `setHeadersDelay` test timing của local server/HTTP engine, có thể bị ảnh hưởng CI scheduler; nếu cần đo chính xác backoff/deadline và số attempts, ưu tiên virtual-time unit test. Không chạy test suite hàng trăm sleeps thực gây flaky.

### 25.2. Body chậm khác headers chậm

Một response có thể gửi headers ngay nhưng từng chunk body chậm. Nếu chỉ test headers delay, chưa chứng minh behavior với slow body. Reactor Netty response timeout, per-attempt `Mono.timeout` và read timeout có semantics khác nhau. Tạo case body delay/throttle riêng và đo upstream connection release sau cancel.

### 25.3. Cancellation test

Test `cancellingStopsPendingItems` ở mục 22 chứng minh active inner subscriptions kết thúc khi caller cancel. Với WebClient thực:

1. Dispatcher trì hoãn body.
2. Subscribe aggregation.
3. Đợi đến khi một số GETs được nhận.
4. Cancel subscription.
5. Assert không có retry requests mới.
6. Quan sát pool connections/buffers không leak.
7. Kiểm tra metrics cancellation được ghi.
8. Không kết luận server đã undo bất kỳ side effect nào.

### 25.4. Slow consumer

Tạo subscriber request từng item hoặc xử lý kết quả chậm. Test:

- In-flight order count vẫn bounded.
- Không tạo queue không giới hạn từ input.
- Có thể có một số results buffered do flatMap prefetch và completion ordering.
- `flatMapSequential` giữ thêm results nếu phần tử sớm chậm.
- Connection pool pending không tăng vô hạn.
- Cancellation release streams.

Không dùng `Thread.sleep` trên Reactor Netty event-loop; nếu test cần giả lập slow consumer, dùng scheduler/virtual time hoặc controlled demand.

## 26. Bổ sung per-downstream limit, global rate budget và retry controls

Bài chính giới hạn per-batch orders. Phần nâng cao yêu cầu bảo vệ upstream khi nhiều batch đồng thời.

### 26.1. Shared semaphore bulkhead

Định nghĩa một singleton `Bulkhead paymentsBulkhead` với `maxConcurrentCalls=8` và inject vào aggregator. Dùng `BulkheadOperator` ở vùng một HTTP attempt hay toàn operation theo chính sách. Test 5 concurrent batches ×6 orders, dùng fake asynchronous Payments Mono để đo `maxPaymentsInFlight <=8`. Đừng tạo Bulkhead mới trong mapper, vì như vậy không chia sẻ permits.

Nếu bulkhead từ chối request, map `BulkheadFullException` thành explicit `OVERLOADED` và xem có thể fallback/queue theo business policy không. Không retry liên tục ngay khi bulkhead đã đầy.

### 26.2. Rate limiter theo quota

Nếu partner chỉ cho **40 requests/s** trên cùng credential, kể cả retries:

- Token bucket có scope bao phủ tất cả callers/replicas cùng credential hoặc chia quota rõ.
- Đừng áp rate limiter chỉ cho initial attempts rồi bỏ qua retries.
- Shared bulkhead 8 permits vẫn có thể gửi >40 RPS nếu response nhanh.
- Nếu có 4 replicas, mỗi replica quota 40 có thể tạo 160 RPS và vượt quota toàn credential.
- Với HTTP 429, honor `Retry-After` và total operation deadline, không tạo thundering herd.

### 26.3. Cache hoặc deduplicate GET

Nếu 50 orders cùng dùng customer C-1, naïve fan-out gọi Customers 50 lần. Có thể bổ sung per-batch memoization/cache (nếu contract freshness/tenant isolation cho phép) để giảm redundant calls, nhưng phải kiểm soát:

- Cache key gồm tenant/auth scope nếu cần.
- TTL/eviction và memory bound.
- Cache error/empty có được phép không.
- Concurrent same-key subscriptions có chia sẻ one in-flight fetch không.
- Không giữ cached Mono indefinitely.
- Metrics cache hit/miss rõ để không nhầm request counts.

Dùng sharing/caching publisher có lifecycle/cancellation semantics riêng; test trước khi tối ưu.

## 27. Performance test và cách chọn concurrency

Dùng synthetic local server với latency distributions được kiểm soát; không dùng production partner để bắn 100.000 requests. Thử `maxConcurrentOrders` bằng 1, 2, 4, 6, 8, 16 và 32, giữ tổng input size, response shape, QPS và retry policy ổn định khi có thể.

Bảng ghi kết quả:

| Concurrency | Batch completion | p95 per order | Max downstream in-flight | 429/503 | Pool pending | CPU/heap |
| ---: | --- | --- | ---: | --- | --- | --- |
| 1 | Đo | Đo | Đo | Đo | Đo | Đo |
| 2 | Đo | Đo | Đo | Đo | Đo | Đo |
| 4 | Đo | Đo | Đo | Đo | Đo | Đo |
| 6 | Đo | Đo | Đo | Đo | Đo | Đo |
| 8 | Đo | Đo | Đo | Đo | Đo | Đo |
| 16 | Đo | Đo | Đo | Đo | Đo | Đo |
| 32 | Đo | Đo | Đo | Đo | Đo | Đo |

Đừng điền số ảo rồi coi đó là benchmark. Chọn concurrency theo SLO, quota, p95/p99, CPU/GC, downstream saturation và total operation time. Khi concurrency tăng, throughput ban đầu có thể tăng rồi giảm do queueing, GC, TCP/TLS và upstream throttling.

### 27.1. So sánh sequential và concurrent

Với một order, sau khi có Order, ba calls C/I/P có latencies Lc, Li, Lp:

- Tuần tự: xấp xỉ `Lc + Li + Lp`.
- `Mono.zip`: xấp xỉ `max(Lc,Li,Lp)` khi independent, đủ resources, không có pool/CPU queuing.

Đây chỉ là ước lượng lý tưởng. Trong thực tế serialization, scheduling, upstream contention, retries và pool acquire khiến thời gian khác.

### 27.2. Không so throughput mà bỏ qua tail latency

Một cấu hình concurrency=32 có thể xử lý nhiều requests/s hơn nhưng khiến Payments p99 tăng gấp đôi và 429 nhiều hơn. Khi đó cấu hình concurrency=8 có thể cho **throughput hữu ích** và reliability tốt hơn. Đo final success outcomes, không chỉ accepted HTTP requests.

## 28. Checklist trước khi nộp bài

- [ ] Có bốn WebClient cho Orders/Customers/Inventory/Payments.
- [ ] URI templates và JSON DTO đúng contract.
- [ ] Customer/Inventory/Payment chỉ được gọi sau khi lấy Order.
- [ ] Ba downstream reads chạy song song bằng `Mono.zip`.
- [ ] Nhiều orders được xử lý bằng `flatMap(mapper, concurrency)`.
- [ ] Có config maxConcurrentOrders 1–32, mặc định 6.
- [ ] Input tối đa 100 IDs, validate và không gửi trùng ngoài ý muốn.
- [ ] Mọi outcome chứa orderId; không mất records âm thầm.
- [ ] 404/429/503/empty/malformed response được phân loại.
- [ ] 503 có tối đa một retry; 429 không retry trong lab.
- [ ] Có per-attempt timeout và per-order deadline.
- [ ] Per-attempt timeout được phân biệt với whole-order deadline.
- [ ] Không block()/subscribe() trong request mapping.
- [ ] Có JUnit test max active inner ≤ N bằng virtual time.
- [ ] Có cancellation test active publishers được dọn.
- [ ] Có MockWebServer test 2 IDs → 8 requests qua bốn dịch vụ.
- [ ] Có test Payment 503x2 → one error item, không attempt thứ 3.
- [ ] Có test Order 404 → không gọi Customer/Inventory/Payment.
- [ ] Có test Inventory 429 → không retry mù.
- [ ] Có test Customer empty body → explicit EMPTY_BODY.
- [ ] Có test invalid/duplicate IDs → không HTTP requests.
- [ ] Có kế hoạch shared bulkhead/rate limit khi nhiều callers.
- [ ] Có giới hạn body memory và monitoring connection pool.
- [ ] Metrics phân biệt logical orders, physical attempts, retries.
- [ ] Không log raw IDs/secrets/PII trong high-cardinality metrics.
- [ ] Nếu dùng NDJSON, consumer hiểu output có thể out-of-order.
- [ ] Nếu dùng collectList, input/bytes/deadline đã bounded.
- [ ] Không coi cancellation là server-side rollback.

## 29. Các bài tập mở rộng có mức độ

### Mức 1 — Đường chạy đúng

1. Dựng bốn endpoints MockWebServer với JSON được nêu ở mục 2.
2. Chạy service với 2 IDs và assert đủ DTO.
3. Xác minh mỗi order gọi đúng 4 APIs khi không retry.
4. Đổi `maxConcurrentOrders` giữa 1 và 6.
5. Cho một Customer chậm hơn và xem output order thay đổi.

### Mức 2 — Điều tiết và xử lý lỗi

6. Thêm `flatMapSequential` option và test order.
7. Thêm 503→200 retry cho Payments, đếm attempts.
8. Thêm 429 Retry-After và trả failure đúng policy.
9. Thêm validation max IDs/invalid IDs.
10. Thêm timeout per attempt và whole order.
11. Giả lập one upstream empty body.
12. Chuyển một batch lỗi thành partial results có error source rõ.

### Mức 3 — Bảo vệ production

13. Thêm shared Payments Bulkhead maxConcurrentCalls=8.
14. Test nhiều concurrent batches vẫn giữ Payments in-flight ≤8.
15. Thêm rate limit theo credential, không bỏ qua retries.
16. Cô lập connection pools theo downstream nếu cần.
17. Gắn metrics, traces và correlation IDs có redaction.
18. Test cancellation khi client ngắt kết nối trong fan-out.
19. Thêm payload/codec memory bound và slow consumer test.
20. Thêm total batch deadline; không biến truncation thành success.
21. Test HTTP/2 và proxy/TLS trên môi trường được kiểm soát.
22. Tạo kịch bản 100 orders với 503 storm; đo attempts, 429 và p99.

### Mức 4 — Tối ưu hệ thống

23. Thêm per-batch customer memoization có TTL và tenant-safe key.
24. Thêm support NDJSON phía upstream và streaming parser.
25. Chuyển 10.000+ IDs sang async job có checkpoint.
26. So sánh latency/throughput ở concurrency 1/2/4/8/16/32.
27. Viết báo cáo giải thích vì sao chọn concurrency cụ thể.
28. Xây dashboard phân biệt final business outcomes với HTTP 200.

## 30. Rubric đánh giá 100 điểm

| Tiêu chí | Điểm tối đa | Bằng chứng |
| --- | ---: | --- |
| Fan-out/fan-in đúng dependency và DTO | 20 | Orders trước C/I/P, Mono.zip mapping đúng |
| Concurrency hữu hạn và không blocking | 20 | flatMap cap + virtual-time peak test |
| Error/partial-result correctness | 20 | Tests 404/429/503/empty/invalid |
| Timeout/retry/cancellation | 15 | Attempt limit, deadline, no retry storm |
| HTTP integration tests | 15 | MockWebServer path/header/count/body |
| Production reasoning & metrics | 10 | Shared limit, quota, pool, observability |
| **Tổng** | **100** | Không cộng điểm nếu có lỗi dữ liệu nghiêm trọng |

Một lời giải “chạy được” nhưng dùng `Flux.merge` không giới hạn và `block()` trên event-loop sẽ thiếu tiêu chí concurrency. Một lời giải trả HTTP 200 nhưng âm thầm mất IDs sẽ thiếu correctness. Một lời giải có đủ tests mock nhưng không hiểu global concurrency/rate-limit chưa đáp ứng vận hành.

## 31. Câu hỏi tự kiểm tra

**1. `Mono.zip` có gọi Customer/Inventory/Payment tuần tự không?**  
Không. Nó subscribe các nguồn và gộp khi tất cả phát giá trị; độ đồng thời thực tế còn phụ thuộc downstream resources và scheduler.

**2. `flatMap(..., 6)` giới hạn những gì?**  
Tối đa sáu inner publishers active trên một subscription của operator đó, không phải toàn JVM hoặc QPS.

**3. Khi 10 caller cùng tạo batch concurrency=6, shared cap là 6 đúng không?**  
Không. Có thể tới 60 logical orders active, cần shared bulkhead/rate limit nếu muốn global cap.

**4. Vì sao output của flatMap có thể đảo thứ tự?**  
Các inner publishers hoàn thành ở các thời điểm khác nhau; flatMap phát theo signals đến.

**5. Cần operator nào giữ input order mà vẫn bắt đầu nhiều calls đồng thời?**  
`flatMapSequential`, với chi phí có thể giữ buffer khi phần tử trước chậm.

**6. Khi một Mono trong zip hoàn thành rỗng, có được aggregate đầy đủ không?**  
Không. Đổi empty body thành explicit error nếu DTO đó bắt buộc.

**7. 50 IDs tạo tối đa bao nhiêu GET requests nếu không retry?**  
200: một Orders và ba downstream reads cho mỗi ID.

**8. Nếu mỗi GET có một retry 503, max application attempts là bao nhiêu?**  
400; actual wire count có thể khác nếu có cancellation/transparent retries.

**9. HTTP 429 có tự được retry với Retry.backoff không?**  
Không nếu policy không chỉ định; backoff cũng không tự honor Retry-After.

**10. Vì sao không retry mọi WebClientRequestException?**  
Một số nguyên nhân là TLS trust/hostname, auth proxy hoặc configuration errors không sửa được bằng retry.

**11. Mục đích của per-order SourceError?**  
Giữ đúng orderId và phân loại failed dependency để caller không bị mất item im lặng.

**12. `Flux.timeout(10s)` có phải luôn total batch deadline không?**  
Không; overload trên Flux là idle/inter-signal timeout. Muốn total deadline cần thiết kế riêng hoặc bounded `collectList().timeout(...)`.

**13. Hủy subscription có hủy remote side effects không?**  
Không bảo đảm. Với POST outcome có thể đã commit; bài lab chỉ dùng GET.

**14. Tại sao không dùng connection pool maxConnections làm QPS limiter?**  
Pool giới hạn connections/streams; requests có thể hoàn thành rất nhanh và bắt đầu liên tục.

**15. Test gì chứng minh đúng concurrency?**  
Controlled publisher với active/peak counters và StepVerifier virtual time; đếm tổng results không đủ.

**16. MockWebServer chứng minh gì?**  
Actual requests tới loopback HTTP server: method/path/header/body/count. Nó không tự chứng minh TLS/proxy/global concurrency nếu test không cấu hình/đo các thứ đó.

**17. Khi 1 trong 3 downstream lỗi, 2 downstream còn lại có chắc chưa được gọi không?**  
Không. Zip có thể đã subscribe và gửi requests, rồi cancel khi nhận lỗi.

**18. Khi nào chọn async job thay vì HTTP streaming?**  
Khi số IDs, fan-out, thời gian xử lý hoặc gateway timeout làm một HTTP response lâu không an toàn; cần checkpoint, queue và bounded workers.

## Kết luận

**Tổng hợp nhiều dịch vụ bằng WebClient** hiệu quả khi phân tách rõ dependencies: **Orders lookup trước**, rồi **Customer/Inventory/Payment cùng chạy qua `Mono.zip`**, và nhiều orders được xử lý qua `flatMap` với concurrency hữu hạn. Tuy nhiên, giới hạn theo batch **không phải** giới hạn trên toàn ứng dụng; production còn cần shared bulkheads, rate limits, pool settings, timeout/retry budgets, cancellation và observability.

Một bài thực hành đạt yêu cầu không chỉ trả đủ JSON: nó còn phải chứng minh **đúng dữ liệu từng order, đúng số HTTP attempts, không mất IDs khi một source lỗi, không vượt concurrency đã đặt trong batch, và không gửi retry mù khi downstream quá tải**.
