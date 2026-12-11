# Giới hạn blocking và tránh dùng trực tiếp trên event loop

> **Chương:** Spring Cloud OpenFeign  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, phương thức và phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường.  
> **Đối tượng:** Lập trình viên Java/Spring sử dụng `@FeignClient` trong ứng dụng Spring MVC hoặc ứng dụng có Reactor, Spring WebFlux và Reactor Netty.

## 1. Bài toán: HTTP request đã gửi, nhưng event loop ngừng phục vụ

Một service WebFlux gọi API kiểm tra tồn kho bằng Spring Cloud OpenFeign:

```java
@GetMapping("/api/items/{sku}")
public Mono<InventoryItem> item(@PathVariable String sku) {
    InventoryItem result = inventoryFeign.getItem(sku);
    return Mono.just(result);
}
```

Nhìn bề ngoài, controller trả `Mono<InventoryItem>` nên có vẻ là reactive. Nhưng **lời gọi `inventoryFeign.getItem(sku)` vẫn đồng bộ và blocking**. Nếu controller method chạy trên Reactor Netty event-loop thread, thread ấy có thể bị giữ cho đến khi Feign nhận xong response hoặc timeout. Trong thời gian đó, các kết nối khác đang được cùng event loop phục vụ cũng bị ảnh hưởng.

Giả sử upstream có p95 latency 800 ms và ứng dụng nhận nhiều request đồng thời. Một event-loop thread bị chặn 800 ms không thể liên tục xử lý I/O event cho các kết nối đang phụ thuộc vào nó. Nếu nhiều event loops cùng bị chặn, server có thể xuất hiện latency tăng, timeout dây chuyền và throughput sụt ngay cả khi CPU còn thấp.

**Nguyên lý:** `Mono` ở **kiểu trả về** không làm một API gọi mạng đồng bộ trở thành non-blocking. Bạn phải phân biệt **mô hình thực thi của transport thực** và **thread nơi lời gọi được thực hiện**.

```mermaid
flowchart TD
    A["HTTP request vào WebFlux"] --> B["Reactor Netty event-loop"]
    B --> C{"Code gọi Feign trực tiếp?"}
    C -- "Có" --> D["Feign synchronous HTTP call<br/>chặn thread cho tới response/timeout"]
    D --> E["Event-loop không xử lý<br/>I/O khác trong lúc chờ"]
    C -- "Không: offload có kiểm soát" --> F["boundedElastic / dedicated executor"]
    F --> G["Feign blocking call<br/>ở worker thread"]
    B --> H["Event-loop tiếp tục phục vụ I/O"]
    G --> I["Chuyển kết quả / lỗi về Mono"]
    H --> I
```

Sau bài học, bạn sẽ:

1. Biết **Spring Cloud OpenFeign** thực thi request đồng bộ như thế nào và vì sao `@FeignClient` không phải reactive client.
2. Phân biệt event-loop, request thread của Spring MVC, worker pool và virtual threads.
3. Nhận diện lỗi khi ghép Feign với `Mono.just`, `Mono.defer`, `map` hoặc tự `subscribe()`.
4. Biết khi nào bọc Feign bằng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` và giới hạn giải pháp này.
5. Thiết lập connect/read timeout, concurrency/bulkhead, retry và idempotency đúng cách.
6. Kiểm thử thread thực thi, số HTTP requests, thời điểm subscription và lỗi chậm/reset bằng server cục bộ.
7. Quyết định khi nào tiếp tục dùng OpenFeign và khi nào nên dùng `WebClient` hoặc Spring HTTP Interface với `WebClientAdapter`.

## 2. Spring Cloud OpenFeign là client blocking

Spring Cloud OpenFeign dựa trên **Feign declarative HTTP client**: lập trình viên khai báo Java interface và các mapping, framework tạo proxy để thực thi HTTP calls. Ví dụ:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "inventory",
        url = "${clients.inventory.url}")
public interface InventoryFeignClient {

    @GetMapping("/v1/items/{sku}")
    InventoryItem getItem(@PathVariable("sku") String sku);

    @PostMapping("/v1/reservations")
    ReservationReceipt reserve(
            @RequestBody ReservationRequest request,
            @RequestHeader("Idempotency-Key") String key);
}
```

Khi thực hiện:

```java
InventoryItem item = inventoryFeign.getItem("P-42");
```

…**thread hiện tại** thường chờ trong khi Feign chuẩn bị request, dùng transport đồng bộ, đọc/giải mã response và trả `InventoryItem` (hoặc ném exception). Dù phần transport dưới Feign sử dụng Apache HttpClient 5, OkHttp hay client mặc định, cách gọi Spring Cloud OpenFeign này **vẫn là đồng bộ ở giao diện caller**.

### 2.1. Ba khái niệm thường bị lẫn

| Thuật ngữ | Nó biểu thị | Đừng hiểu thành |
| --- | --- | --- |
| **Declarative** | Khai báo hợp đồng dưới dạng Java interface và annotation | Mặc định bất đồng bộ |
| **Blocking** | Thread đang gọi phải đợi hoàn tất I/O/response | Lúc nào cũng CPU-bound hoặc luôn kém hiệu năng |
| **Reactive/non-blocking** | Publisher và transport có thể dùng event-loop, tiến trình không cần giữ một thread trong khi chờ I/O | Tự có retry/idempotency hoặc không cần giới hạn tài nguyên |

**Spring Cloud OpenFeign theo cách dùng phổ biến không cung cấp reactive client chỉ vì method trả `Mono<T>` hoặc `Flux<T>`.** Không nên sửa interface:

```java
// KHÔNG coi đây là cách tự động biến Spring Cloud OpenFeign thành reactive:
// @GetMapping("/v1/items/{sku}")
// Mono<InventoryItem> getItem(@PathVariable String sku);
```

Khả năng hỗ trợ và kết quả thực tế tùy tích hợp/encoder/decoder và phiên bản; đối với giải pháp reactive đúng nghĩa, **chọn transport và adapter hỗ trợ reactive**, chẳng hạn WebClient hoặc HTTP Interface dùng WebClientAdapter. Đừng mặc định một kiểu trả về reactive sẽ được Feign proxy diễn giải theo hợp đồng Publisher.

### 2.2. Hành trình một lời gọi Feign

```mermaid
sequenceDiagram
    participant R as Request thread / Worker
    participant F as @FeignClient proxy
    participant C as Feign Client + Encoder/Decoder
    participant P as Forward proxy / LB
    participant S as Upstream API
    R->>F: getItem("P-42")
    F->>C: Tạo request + interceptor
    C->>P: HTTP request (đồng bộ)
    P->>S: Chuyển tiếp request
    Note over R,C: Caller thread đợi kết quả
    S-->>P: 200 JSON / 404 / timeout...
    P-->>C: HTTP response
    C->>C: Decode body / ErrorDecoder
    C-->>F: DTO hoặc exception
    F-->>R: Method return / throw
```

Vòng đời request còn có thể có connection pooling, proxy authentication, retry, circuit breaker và observability tùy cấu hình. Nhưng **không phần nào làm biến mất việc caller phải đợi kết quả** của API đồng bộ.

## 3. Event loop là gì, và vì sao không được block?

Trong một HTTP server dùng Reactor Netty, một nhóm nhỏ event-loop threads xử lý nhiều network channels. Một event-loop thread thường:

- Nhận và xử lý I/O events.
- Điều phối non-blocking reads/writes.
- Thực thi callback/operations đủ ngắn của reactive pipeline khi chúng đang chạy trên thread đó.
- Quay lại xử lý events của những kết nối khác.

Điều này có hiệu quả vì event loop **không giữ riêng một thread để chờ từng socket**. Nếu một callback bắt đầu một Feign call đồng bộ và chờ tới 5 giây, event loop bị giữ quá lâu, các connections khác phụ thuộc vào nó có thể bị trì hoãn.

### 3.1. Phân biệt bốn loại thread

| Thread/mô hình | Tác vụ điển hình | Feign blocking có phù hợp không? |
| --- | --- | --- |
| **Spring MVC servlet request thread** | Mỗi request đồng bộ được phục vụ bằng một thread/container execution model | Có thể, nếu giới hạn concurrency, timeouts và tài nguyên; blocking là một phần mô hình |
| **Reactor Netty event-loop thread** | Phục vụ nhiều socket cùng lúc | **Không** gọi Feign blocking trực tiếp |
| **boundedElastic hoặc dedicated worker** | Cô lập tác vụ blocking khỏi event loop | Có thể, nếu giới hạn thread/queue, timeout, cancellation và downstream load |
| **Virtual thread (Java 21+, nếu được bật)** | Làm blocking code dễ scale theo số tác vụ hơn trong nhiều tình huống | Có thể cải thiện chi phí thread, **không biến Feign thành non-blocking API**, và không nên chạy trực tiếp trên event loop |

Với Spring MVC, thread chờ upstream không tự là một lỗi thiết kế; hệ thống cần thread pool sizing, rate limiting và timeout phù hợp. Với WebFlux, vấn đề quan trọng là **blocking xảy ra trên event-loop**. Một ứng dụng reactive vẫn có thể tích hợp thư viện blocking khi tách sang scheduler có kiểm soát.

### 3.2. Tên thread giúp chẩn đoán, không phải chính sách bảo mật

Khi chạy Reactor Netty, thread names thường có dạng gần giống `reactor-http-nio-*`. boundedElastic worker có tên gần giống `boundedElastic-*`. Đây là dấu hiệu chẩn đoán, **không nên kiểm tra tên thread để quyết định cấp quyền hoặc định tuyến nghiệp vụ**. Tên cụ thể và execution strategy thay đổi theo runtime/framework.

Một annotated WebFlux controller cũng có thể được cấu hình thực thi trên executor khác theo return type và chính sách framework. Vì vậy, thay vì tuyên bố **mọi controller method luôn chạy trên event loop**, hãy xác minh thread thực tế và **chủ động chọn ranh giới offload** khi dùng Feign đồng bộ.

### 3.3. Triệu chứng nghẽn event loop

Những dấu hiệu thường gặp:

- p95/p99 latency của **nhiều endpoint không liên quan** tăng cùng lúc khi một downstream chậm.
- CPU chưa cao nhưng số request đang chờ và client timeouts tăng.
- Thread dump cho thấy các thread thực hiện network read/blocking I/O bên dưới Feign ngay trong đường xử lý WebFlux.
- Connection pool phía client có thể chưa đầy nhưng server vẫn không phục vụ kịp I/O.
- Thông báo của Reactor/BlockHound về blocking operation trên non-blocking thread, nếu công cụ được cấu hình.

**Phân biệt:** pool kết nối hết lease, worker pool bão hòa và event-loop bị block là ba nguyên nhân khác nhau. Chúng có thể xuất hiện cùng lúc nhưng cần metrics và thread dumps để xác định.

## 4. Các phản mẫu làm mất tính non-blocking

### 4.1. Gọi Feign trước khi tạo Mono

```java
// PHẢN MẪU trong đường xử lý WebFlux:
public Mono<InventoryItem> find(String sku) {
    InventoryItem item = inventoryFeign.getItem(sku);
    return Mono.just(item);
}
```

`inventoryFeign.getItem(sku)` thực hiện **ngay lúc method được gọi**, trước khi có subscription vào `Mono`. `Mono.just(...)` chỉ bọc **kết quả đã có**. Nếu method chạy trên event loop, event loop bị block tại lời gọi Feign.

### 4.2. Dùng Mono.defer nhưng không chuyển scheduler

```java
// Đã lazy, nhưng vẫn có thể BLOCK subscriber thread:
public Mono<InventoryItem> find(String sku) {
    return Mono.defer(() ->
            Mono.just(inventoryFeign.getItem(sku)));
}
```

`Mono.defer` trì hoãn việc tạo publisher đến **subscription time**, nhưng supplier mặc định thực thi trên thread đang subscribe nếu không có operator điều phối phù hợp. Nếu subscriber chạy trên event-loop, Feign **vẫn block event loop**.

### 4.3. Dùng map với Feign blocking

```java
// PHẢN MẪU khi upstream Mono được xử lý trên event-loop:
return Mono.just(sku)
        .map(inventoryFeign::getItem);
```

`map` là phép biến đổi đồng bộ, thực thi ở nơi upstream phát tín hiệu; nó không tự chuyển lời gọi blocking sang worker.

### 4.4. Đặt publishOn sau đoạn code blocking

```java
// Sai vị trí: Feign đã chạy trong map trước publishOn.
return Mono.just(sku)
        .map(inventoryFeign::getItem)
        .publishOn(Schedulers.boundedElastic());
```

`publishOn` ảnh hưởng đến các operators **phía sau nó**, không sửa việc một `map` upstream đã block. Nếu dùng `publishOn` trước `map` có thể chuyển `map` sang worker, nhưng với tác vụ blocking cụ thể, `Mono.fromCallable(...).subscribeOn(...)` trực tiếp, dễ review và dễ test hơn.

### 4.5. Tự subscribe trong service

```java
// PHẢN MẪU:
public Mono<InventoryItem> find(String sku) {
    Mono<InventoryItem> pending = blockingFeignAsMono(sku);
    pending.subscribe(); // Một HTTP call bị tách khỏi request gốc.
    return pending;      // WebFlux sẽ subscribe -> một HTTP call nữa.
}
```

Với cold publisher, hai subscriptions có thể gây **hai Feign calls**. Nếu đó là POST tạo giữ hàng, kết quả có thể là **hai reservations**, không chỉ lãng phí kết nối.

## 5. Mẫu bọc Feign đúng với Mono.fromCallable và boundedElastic

Nếu đang dùng WebFlux nhưng **chưa thể chuyển ngay sang HTTP client reactive**, một bridge thực dụng là bọc lời gọi Feign đồng bộ trong `Mono.fromCallable` và chuyển sang scheduler dành cho blocking:

```java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Service
public final class InventoryGateway {
    private final InventoryFeignClient feign;

    public InventoryGateway(InventoryFeignClient feign) {
        this.feign = feign;
    }

    public Mono<InventoryItem> getItem(String sku) {
        return Mono.fromCallable(() -> feign.getItem(sku))
                .subscribeOn(Schedulers.boundedElastic());
    }
}
```

Khi controller trả `gateway.getItem(sku)`, Reactor sẽ tạo subscription và thực hiện callable trên worker `boundedElastic`. Thread đang điều phối non-blocking I/O có thể tiếp tục phục vụ những công việc khác, thay vì chờ response Feign trực tiếp.

### 5.1. Vì sao đây chỉ là giải pháp chuyển tiếp?

`Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())`:

- **Có:** offload phần blocking khỏi event-loop.
- **Có:** trả kết quả/exception dưới dạng tín hiệu Mono để có thể compose với pipeline.
- **Có:** giữ nguyên code/contract Feign đang có khi cần migration dần.
- **Không:** biến socket I/O bên dưới Feign thành non-blocking.
- **Không:** loại bỏ việc worker thread phải chờ network.
- **Không:** tự bảo đảm giới hạn request đồng thời, retry an toàn hoặc deadline tổng.
- **Không:** bảo đảm hủy subscription sẽ dừng ngay HTTP call đang block.
- **Không:** tự truyền mọi ThreadLocal/MDC/security context đúng khi đổi thread.

Đây là giải pháp có thể dùng được khi có **giới hạn tải và quan sát được**, không phải thay thế hoàn toàn cho một HTTP client reactive nếu workload cần rất nhiều cuộc gọi I/O đồng thời.

### 5.2. Controller WebFlux trả publisher, không tự subscribe

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public final class InventoryController {
    private final InventoryGateway gateway;

    public InventoryController(InventoryGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/api/items/{sku}")
    public Mono<InventoryItem> item(@PathVariable String sku) {
        return gateway.getItem(sku);
    }
}
```

Spring WebFlux sẽ subscribe vào publisher theo vòng đời xử lý response. Không cần `block()`, `subscribe()` hoặc tạo `CompletableFuture` ngoài luồng không được quản lý.

### 5.3. Vì sao fromCallable tốt hơn Mono.just?

| Mẫu | Khi Feign chạy | Có phù hợp trên event loop không? |
| --- | --- | --- |
| `Mono.just(feign.getItem(sku))` | **Ngay** lúc biểu thức Java được tính | Không |
| `Mono.defer(() -> Mono.just(feign.getItem(sku)))` | Khi subscribe, trên thread subscription mặc định | Chưa đủ |
| `Mono.fromCallable(() -> feign.getItem(sku))` | Khi subscribe, trên thread subscription mặc định | Chưa đủ |
| `Mono.fromCallable(...).subscribeOn(boundedElastic())` | Khi subscribe, trên blocking worker | **Có thể**, kèm giới hạn tải/timeout |
| `webClient.get(...).retrieve().bodyToMono(...)` | Network work khi subscribe qua connector reactive | Phù hợp với mô hình non-blocking nếu không thêm blocking logic vào pipeline |

Ngay cả mẫu đúng vẫn có thể gây POST trùng khi **subscribe hai lần** hoặc dùng `retry` thiếu kiểm soát.

## 6. Cấu hình Feign client và timeout trước khi offload

Không để một lời gọi blocking chờ vô hạn chỉ vì nó đã chuyển khỏi event loop. Mỗi worker bị giữ trong lúc chờ network cũng là một tài nguyên hữu hạn.

### 6.1. Khai báo Feign client

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(
        name = "inventory",
        url = "${clients.inventory.url}")
public interface InventoryFeignClient {

    @GetMapping("/v1/items/{sku}")
    InventoryItem getItem(@PathVariable("sku") String sku);
}
```

Trong ứng dụng Spring Boot, bật Feign client discovery theo cấu hình:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = InventoryFeignClient.class)
public class InventoryConsumerApplication {
}
```

Với Maven/Gradle, thêm Spring Cloud OpenFeign starter phù hợp và dùng **Spring Cloud BOM tương thích với dòng Spring Boot đang chạy**. Không chọn phiên bản ngẫu nhiên của Feign core, Spring Cloud và Boot rồi trộn, vì integration/transport/annotation resolution có thể thay đổi giữa các release trains.

### 6.2. Cấu hình connect/read timeout theo client

Ví dụ dạng cấu hình thường dùng với Spring Cloud OpenFeign thế hệ 4.x:

```yaml
clients:
  inventory:
    url: https://inventory.example.test

spring:
  cloud:
    openfeign:
      client:
        config:
          inventory:
            connectTimeout: 2000
            readTimeout: 5000
```

Các giá trị minh họa là **mili giây** trong cấu hình Feign tương ứng. Phải kiểm tra tên property, đơn vị và ưu tiên override theo **phiên bản Spring Cloud** của dự án. Hai timeout không tự tạo **deadline tổng** cho workflow gồm nhiều HTTP Calls, token refresh, retry và backoff.

### 6.3. Phân biệt các timeout

| Loại giới hạn | Điều giới hạn | Ví dụ lỗi vận hành |
| --- | --- | --- |
| **Connect timeout** | Thiết lập kết nối mới đến origin/proxy theo transport | TCP connect chậm/không tới được |
| **Read timeout** | Chờ dữ liệu khi đọc response theo transport | Origin trả headers/body chậm |
| **Connection pool lease timeout** | Chờ pool cấp connection nếu dùng pool có cơ chế lease | Pool hết connection vì tải cao hoặc rò response |
| **Bulkhead queue timeout** | Chờ quyền vào nhóm Feign calls có giới hạn | Workload vượt concurrency đã cho phép |
| **Reactor timeout** | Deadline của reactive publisher theo operator | Caller ngừng chờ nhưng Feign worker có thể vẫn chạy |
| **Business deadline** | Toàn bộ thao tác nghiệp vụ nhiều bước | Token refresh + GET + POST + polling quá SLA |

Với Apache HttpClient 5/OkHttp, vị trí cấu hình timeout kết nối/pool khác nhau. Không mặc định một `readTimeout=5000` có nghĩa toàn workflow chắc chắn dừng sau đúng 5 giây.

## 7. Scheduler không phải connection pool và cũng không phải rate limiter

`Schedulers.boundedElastic()` cung cấp một nhóm worker phù hợp để cô lập tác vụ blocking, nhưng không tự giới hạn số request tới một downstream theo hợp đồng SLA. Một scheduler có thể phục vụ **nhiều loại blocking work**, khiến một upstream chậm giữ worker lâu và ảnh hưởng công việc khác.

### 7.1. Ba giới hạn độc lập

```text
Inbound WebFlux requests
      |
      v
Bulkhead / concurrency gate  ---> quá tải: reject / queue có giới hạn
      |
      v
boundedElastic hoặc dedicated scheduler ---> worker threads có giới hạn
      |
      v
Feign HTTP transport ---> connection pool total / per-route có giới hạn
      |
      v
Origin API ---> capacity + rate limit + SLA
```

| Thành phần | Giới hạn cái gì? | Không thay cho |
| --- | --- | --- |
| Bulkhead/semaphore | Số tác vụ Feign đồng thời được chấp nhận | Thời gian xử lý một request |
| boundedElastic scheduler | Số thread/queued tasks theo cấu hình scheduler | Pool HTTP connections hay quota upstream |
| Connection pool | Số socket/connection vật lý có thể lease/reuse | Số request logic tổng khi có retry |
| Rate limiter | Tần suất calls theo thời gian | Số request đang giữ socket tại một thời điểm |
| Timeout/deadline | Thời gian chờ/cho phép xử lý | Bảo đảm idempotency khi retry |

**Nếu chỉ chuyển toàn bộ blocking calls vào boundedElastic mà không đặt giới hạn**, hệ thống có thể thay lỗi nghẽn event-loop bằng **hàng đợi worker tăng, thread pressure và pool bão hòa**.

### 7.2. Giới hạn concurrency khi gọi nhiều items

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Flux<InventoryItem> getMany(java.util.List<String> skus) {
    return Flux.fromIterable(skus)
            .flatMap(sku ->
                    Mono.fromCallable(() -> feign.getItem(sku))
                            .subscribeOn(Schedulers.boundedElastic()),
                    8); // Tối đa 8 inner subscriptions đồng thời trong pipeline.
}
```

`flatMap(..., 8)` đặt một giới hạn **trong pipeline này**, không phải giới hạn toàn service: 100 requests vào controller có thể tạo nhiều pipeline tương tự. Để khống chế tổng Feign concurrency theo upstream, dùng bulkhead chung hoặc semaphore/cơ chế giới hạn toàn cục phù hợp.

Nếu kết quả phải theo thứ tự `skus`, `flatMap` không bảo đảm giữ thứ tự; cân nhắc `concatMap` hoặc `flatMapSequential` tùy yêu cầu và độ trễ.

### 7.3. Không block chỉ để lấy Semaphore trên event loop

Phản mẫu:

```java
// KHÔNG gọi semaphore.acquire() ngay trên event-loop:
// permits.acquire();          // có thể block
// return gateway.getItem(sku);
```

Nếu muốn dùng semaphore trước Feign, hãy đặt thao tác chờ/block trong worker đã được offload, hoặc dùng non-blocking bulkhead/limiter theo framework phù hợp. Cần cài giới hạn queue và policy **reject/fail fast** khi quá tải, không để mọi request xếp hàng vô hạn.

## 8. Tách scheduler cho một downstream quá chậm

Khi nhiều API có SLA rất khác nhau, một scheduler dùng chung cho mọi blocking calls có thể gây **noisy neighbor**. Một adapter có thể dùng scheduler riêng với tài nguyên hạn chế:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Component
public final class IsolatedInventoryAdapter {
    private final InventoryFeignClient feign;
    private final Scheduler workers =
            Schedulers.newBoundedElastic(
                    12, 200, "inventory-blocking");

    public IsolatedInventoryAdapter(InventoryFeignClient feign) {
        this.feign = feign;
    }

    public Mono<InventoryItem> find(String sku) {
        return Mono.fromCallable(() -> feign.getItem(sku))
                .subscribeOn(workers);
    }

    @PreDestroy
    public void shutdown() {
        workers.dispose();
    }
}
```

Ví dụ có tối đa 12 backing threads và giới hạn queue do API scheduler quy định. Số `200` và `12` chỉ để minh họa, **không phải recommendation mặc định**. Reactor có thể sử dụng cơ chế worker/queue phức tạp; đừng suy ra queue capacity hệ thống bằng một phép nhân tùy tiện, hãy kiểm tra semantics/metrics trên phiên bản Reactor đang chạy.

Khi scheduler bị bão hòa, task có thể bị từ chối với exception tương ứng. Phân loại lỗi này thành **local overload**, không giả lập HTTP 503 từ upstream nếu chưa có response HTTP thực. Khi shutdown, phải ngừng nhận công việc, xử lý graceful shutdown và dispose scheduler đúng ownership; không tạo mới scheduler trong từng HTTP request.

**Cân nhắc chi phí:** một scheduler riêng cho mỗi downstream làm tổng số thread/queue tăng nhanh. Chỉ tách khi có mục tiêu cách ly đo được và ngân sách tài nguyên tổng.

## 9. Retry với Feign và Reactor: đếm attempts qua nhiều tầng

Spring Cloud OpenFeign, Feign core, Spring Retry/Resilience4j, Reactor, gateway và service mesh có thể có các cơ chế retry khác nhau. **Không được coi một lỗi sẽ chỉ được thử lại một lần ở một tầng**.

### 9.1. Mặc định Spring Cloud OpenFeign cần kiểm chứng riêng

Với các dòng Spring Cloud OpenFeign phổ biến, framework cung cấp `Retryer.NEVER_RETRY` mặc định để tránh hành vi retry sẵn có của Feign core. **Đừng suy ra từ Feign core rằng Spring Cloud ứng dụng của bạn chắc chắn retry I/O mặc định.** Nếu có custom Retryer, circuit breaker hoặc wrapper, phải kiểm tra bean/configuration và đo số attempts thực tế.

Một request có thể được gửi lại do:

- Custom Feign `Retryer` hoặc transport/gateway.
- Resilience4j/Spring Retry bao quanh method.
- Reactor `retryWhen` làm **resubscribe** `Mono.fromCallable(...)`.
- API gateway hoặc service mesh thử lại request.
- Auth challenge/redirect tạo follow-up theo client/transport.

### 9.2. Reactor retry làm Feign call chạy lại

```java
Mono<InventoryItem> call = Mono.fromCallable(
        () -> feign.getItem("P-42"))
        .subscribeOn(Schedulers.boundedElastic())
        .retry(2);
```

`retry(2)` có thể kích hoạt **ba lần Feign method invocation**: một lần đầu và hai lần retry. Đây không phải “đọc lại dữ liệu đã có”; mỗi resubscription thực thi callable mới.

Không đặt `retry(2)` không lọc lỗi vào production: nó có thể thử lại HTTP `400`/`401`/`403`, lỗi schema hoặc POST không an toàn.

### 9.3. Retry có giới hạn cho GET và status tạm thời

```java
import feign.FeignException;
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.retry.Retry;

public Mono<InventoryItem> lookupWithLimitedRetry(String sku) {
    return Mono.fromCallable(() -> feign.getItem(sku))
            .subscribeOn(Schedulers.boundedElastic())
            .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .filter(error -> {
                        if (error instanceof FeignException e) {
                            return e.status() == 429 || e.status() == 503;
                        }
                        return false;
                    }))
            .timeout(Duration.ofSeconds(8));
}
```

**Giới hạn của ví dụ:** không đọc `Retry-After`, chưa phân biệt body lớn/transport reset, chưa xử lý tổng attempts tại gateway và chưa đưa circuit breaker/rate limiter. `Mono.timeout` không bảo đảm hủy ngay một Feign I/O call đã bắt đầu trên worker; hãy cấu hình **timeout thật ở Feign transport** và giới hạn retry theo tổng deadline.

### 9.4. POST và kết quả chưa xác định

Giả sử `inventoryFeign.reserve(...)` gửi POST:

```http
POST /v1/reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: operation-42

{"sku":"P-42","quantity":2}
```

Origin tạo reservation rồi connection bị reset trước khi response trở về. Client ném exception, nhưng **không biết reservation đã được tạo hay chưa**. Nếu `retryWhen` hoặc custom Retryer gọi lại với **idempotency key mới**, server có thể tạo reservation thứ hai.

Nguyên tắc:

1. Server phải **thực sự hỗ trợ** `Idempotency-Key` và có retention/conflict policy rõ ràng.
2. Một thao tác logic giữ **cùng key** qua các attempts; không sinh key mới trong từng retry.
3. Chỉ retry khi hợp đồng cho phép, có giới hạn số attempts và deadline.
4. Nếu outcome unknown, ưu tiên tra cứu operation/reservation status hoặc đối soát.
5. Không xem một lỗi do `timeout()` của Reactor là bằng chứng server chưa xử lý.

## 10. Cancellation: hủy Mono không chắc ngừng Feign call ngay

`Mono.fromCallable(...).subscribeOn(...)` có thể được hủy khi caller đóng kết nối, `timeout` kích hoạt hoặc subscriber chủ động `dispose()`. Tuy nhiên, lời gọi Feign đang chờ network trong một thư viện blocking có thể không dừng ngay tại thời điểm reactive subscription bị cancel.

```mermaid
sequenceDiagram
    participant C as Caller
    participant M as Mono / Reactor
    participant W as Blocking worker
    participant U as Upstream
    C->>M: Subscribe
    M->>W: Schedule feign.getItem()
    W->>U: GET /v1/items/P-42
    Note over W,U: Worker chờ upstream
    C->>M: Cancel / timeout
    M-->>C: Kết thúc publisher phía caller
    Note over W,U: Feign I/O có thể tiếp tục<br/>tới khi transport timeout / abort
    U-->>W: Response tới muộn / socket reset
```

Một số kết hợp scheduler/transport có thể phản ứng với interruption/cancellation, nhưng **không xây cam kết an toàn nghiệp vụ dựa trên việc interrupt sẽ lập tức hủy remote operation**. Cần:

- Connect/read timeout thật ở Feign/transport.
- Deadline nghiệp vụ tổng và chính sách cancellation rõ.
- Connection pool có giới hạn và cơ chế release đúng.
- Tách phản hồi quá muộn khỏi trạng thái business outcome.
- Thử nghiệm reset, slow body, cancel giữa chừng dưới tải.

### 10.1. Cancellation cũng không phải rollback

Nếu POST đã được server tiếp nhận, callback Reactor bị cancel không thể bảo đảm server hủy giao dịch. Cần endpoint cancellation, idempotency hoặc saga/đối soát theo contract. **Không dùng cancellation để thay transaction boundary giữa các microservices**.

## 11. Authentication, headers và context khi chuyển thread

OpenFeign thường dùng `RequestInterceptor` để gắn bearer token, correlation ID hoặc custom headers. Khi gọi từ WebFlux, phải tránh lấy context theo `ThreadLocal` một cách mù quáng vì logic có thể chạy trên boundedElastic worker.

### 11.1. Vấn đề ThreadLocal / MDC

```java
// Phản mẫu khi chạy trên worker mà không propagate context:
RequestInterceptor interceptor = template -> {
    String token = SecurityContextHolder.getContext()
            .getAuthentication().getCredentials().toString();
    template.header("Authorization", "Bearer " + token);
};
```

Đoạn code này vừa giả định `SecurityContextHolder` trên worker có cùng dữ liệu với request reactive, vừa nguy hiểm vì credential có thể không phải bearer string hoặc có thể null. Không log token và không truyền mọi giá trị `Authentication.getCredentials()` qua network.

Trong WebFlux, security principal có thể nằm trong **Reactor Context**, không phải cùng một `ThreadLocal` ở mọi worker. Tracing/MDC cũng cần context propagation theo công cụ và phiên bản đang dùng.

### 11.2. Truyền dữ liệu cần thiết bằng tham số rõ ràng

Một cách dễ hiểu với gateway là lấy token trong reactive pipeline, rồi chuyển thành tham số Feign:

```java
@FeignClient(name = "inventory", url = "${clients.inventory.url}")
interface InventoryFeignClient {
    @GetMapping("/v1/items/{sku}")
    InventoryItem getItem(
            @PathVariable("sku") String sku,
            @RequestHeader("Authorization") String authorization,
            @RequestHeader("X-Correlation-ID") String correlationId);
}
```

Gateway reactive minh họa:

```java
public Mono<InventoryItem> getItem(
        String sku, Mono<String> accessToken, String correlationId) {
    return accessToken.flatMap(token ->
            Mono.fromCallable(() -> feign.getItem(
                            sku, "Bearer " + token, correlationId))
                    .subscribeOn(Schedulers.boundedElastic()));
}
```

Ví dụ giả định `accessToken` là nguồn token reactive an toàn được tạo cho đúng principal/audience. Không truyền token của user A cho user B, không lưu một header `Authorization` tĩnh lên Feign client toàn cục và không phát credentials đến dynamic host không đáng tin.

### 11.3. Tách token refresh khỏi Feign callback lặp

Nếu access token hết hạn và upstream trả 401, không gọi refresh token endpoint theo cách tạo **đệ quy Feign interceptor** vô hạn. Nếu hệ thống chọn refresh rồi retry:

- Giới hạn tối đa số lần refresh và follow-up của một logical call.
- Nếu token mới bằng token cũ hoặc bị 401 lần nữa, dừng.
- Đồng bộ hóa refresh theo principal để tránh refresh storm.
- Có timeout/cooldown với identity provider và phân biệt lỗi 401/403/407.
- Không để RequestInterceptor dùng một thread-local bị bỏ trống sau offload.

**407** là proxy authentication, không giải quyết được bằng cách đổi bearer token của origin. Cấu hình credential proxy tại transport phù hợp, khác với `Authorization` của API.

## 12. FeignException và lỗi transport không phải một loại lỗi

Feign thường ném `FeignException` (hoặc subtype) cho HTTP status lỗi theo decoder/error handling mặc định; transport exceptions và retryable exceptions cần được phân loại thêm. Nếu code chọn `ErrorDecoder` tùy chỉnh, **kiểu exception thực tế có thể khác**.

| Tình huống | Đã nhận HTTP response? | Hướng xử lý |
| --- | --- | --- |
| `404 Not Found` | Có | Map sang `ItemNotFound` nếu đúng contract |
| `401 Unauthorized` | Có | Kiểm tra token/challenge, refresh hữu hạn |
| `403 Forbidden` | Có | Kiểm tra quyền/tenant/scope |
| `409`/`412` | Có | Domain conflict/precondition |
| `429 Too Many Requests` | Có | Rate-limit, có thể đọc `Retry-After` |
| `503 Service Unavailable` | Có | Retry có điều kiện nếu còn deadline và idempotent |
| DNS/TCP connect error | Không có HTTP response origin | Phân loại transport, không giả lập 500 |
| TLS handshake/certificate failure | Không có HTTP response origin | Sửa trust/policy, không tắt verification |
| Body reset giữa chừng | Có thể đã nhận headers một phần hoặc chưa | Không coi DTO thành công; đóng/exhaust resource |
| Timeout sau POST | Chưa biết side effect | **Outcome unknown**, idempotency/đối soát |

### 12.1. Một adapter map HTTP và transport error

```java
import feign.FeignException;
import feign.RetryableException;

public InventoryItem load(String sku) {
    try {
        return feign.getItem(sku);
    } catch (FeignException.NotFound ex) {
        throw new InventoryNotFoundException(sku, ex);
    } catch (FeignException e) {
        throw new InventoryUpstreamHttpException(
                e.status(), exSafeMessage(e), e);
    } catch (RuntimeException e) {
        // Các lỗi transport khác tùy client, custom decoder,
        // circuit breaker và version. Không tự coi là HTTP 500.
        throw new InventoryTransportException(e);
    }
}
```

`InventoryNotFoundException`, `InventoryUpstreamHttpException`, `InventoryTransportException` và `exSafeMessage(...)` là thành phần **ứng dụng phải định nghĩa**, không phải class của Spring Cloud. Trong production, tránh xử lý chung mọi RuntimeException là “transport” nếu đó có thể là bug Java (NullPointerException, IllegalArgumentException). Nên thu hẹp catch theo transport/decoder cụ thể và giữ nguyên nguyên nhân để vận hành.

**Lưu ý phân loại:** `RetryableException` có thể biểu diễn lỗi có thể retry, bao gồm một số trường hợp liên quan đến I/O hoặc status; cần kiểm tra exception tree và status thực tế. Một số custom `ErrorDecoder` có thể map 404/429/503 thành kiểu domain ngay trong Feign.

### 12.2. Không nuốt lỗi trong Mono

Phản mẫu:

```java
// KHÔNG nên:
return Mono.fromCallable(() -> feign.getItem(sku))
        .subscribeOn(Schedulers.boundedElastic())
        .onErrorResume(error -> Mono.empty());
```

Đoạn code biến cả timeout, 401, 403, 503 và lỗi JSON thành “không có item”. Caller không thể biết downstream lỗi và có thể ghi nhầm dữ liệu nghiệp vụ. Chỉ dùng `onErrorResume` có điều kiện, ví dụ 404 theo đúng hợp đồng là `Optional.empty()`, và giữ số liệu lỗi rõ.

## 13. Không bỏ qua response entity và connection manager

Khi một Feign call đã được offload, nó vẫn sử dụng **HTTP connections** thật. Pool/connection manager và body lifecycle quyết định request sau có reuse socket được không.

### 13.1. Feign transport thay đổi nhưng blocking semantics vẫn còn

| Underlying HTTP client | Điểm cần cấu hình | Không thay đổi |
| --- | --- | --- |
| Client mặc định | Connection/timeout/proxy theo implementation | Feign caller vẫn blocking |
| Apache HttpClient 5 | Pool total/per-route, connect/read/lease timeout, TTL, idle eviction, manager lifecycle | Feign proxy method vẫn synchronous |
| OkHttp | ConnectionPool, dispatcher, connect/read/write/call timeout, response body lifecycle | Feign method gọi đồng bộ vẫn chờ |
| Transport/LoadBalancer tùy chỉnh | Route, retry, SSL, cancellation, metrics | Không tự có backpressure/reactive contract |

Không kết luận “dùng OkHttp nên Feign đã non-blocking”: OkHttp hỗ trợ asynchronous API riêng, nhưng **Spring Cloud OpenFeign integration thường gọi transport đồng bộ theo method signature Feign**.

### 13.2. Tăng pool không chữa event-loop blocking

Giả sử connection pool có 100 connections nhưng WebFlux event loop trực tiếp gọi Feign và giữ thread 2 giây. Tăng `maxConnTotal` từ 100 lên 500 không giải phóng event loop; nghẽn nằm ở **thread placement**, không chỉ pool. Ngược lại, offload toàn bộ sang boundedElastic nhưng pool chỉ cho 2 connections/route có thể làm worker chờ **connection lease** lâu. Cần cấu hình cả hai.

### 13.3. Streaming và body lớn

Một method Feign trả `byte[]` cho file vài GB có thể làm cạn heap, dù đang chạy trên worker. Nếu cần streaming:

- Chọn API/decoder/response type hỗ trợ stream an toàn theo phiên bản Feign.
- Đảm bảo response/body stream được **đóng** trong phạm vi có ownership rõ ràng.
- Đặt giới hạn byte, time, disk quota và xử lý file tạm khi lỗi.
- Không trả stream gắn với response đã đóng cho caller rồi đọc sau.
- Tránh để một stream chậm chiếm worker + connection quá lâu; tách concurrency cho download lớn.

Với yêu cầu streaming thực sự non-blocking và backpressure, cân nhắc `WebClient` với codec/connector phù hợp thay vì chỉ bọc Feign trong `Mono`.

## 14. Context propagation và observability

Trong hệ thống có tracing, một request có thể đi qua:

```text
Inbound WebFlux request (traceparent)
  -> Reactor Context / Security context
  -> boundedElastic worker
  -> Feign RequestInterceptor
  -> X-Correlation-ID / W3C traceparent
  -> proxy/gateway
  -> inventory service
```

Nếu không propagate context khi chuyển thread, log có thể mất trace ID hoặc Feign interceptor không đọc được principal đúng. **Không cố sửa bằng một ThreadLocal global dùng chung cho mọi request**, vì rất dễ lẫn user/tenant.

### 14.1. Những gì nên ghi

| Số liệu/sự kiện | Ý nghĩa |
| --- | --- |
| `http.client.requests` theo downstream/route template | Tổng requests, status và latency |
| Feign invocation count | Số lần gọi Java proxy method |
| Underlying HTTP attempts | Bao gồm retry/redirect/auth challenge |
| Worker scheduler active/queued/rejected | Phát hiện bão hòa offload |
| Pool leased/available/pending | Phát hiện connection contention |
| Feign connect/read timeout count | Phân biệt lỗi mạng và quá tải |
| Circuit breaker/bulkhead rejects | Phát hiện local overload |
| Retry attempts/logical operation | Nhận diện retry amplification |
| Final business outcome | Phân biệt response 202 với job hoàn tất |

Không đưa access token, refresh token, cookie, raw URL có PII hoặc correlation ID riêng từng request vào **metric label**. Không bật full Feign logging bừa bãi trên production: headers và body có thể chứa credential hay thông tin nhạy cảm.

### 14.2. Quan sát nơi chạy Feign

Trong test/staging có thể log một lần có redaction:

```java
String thread = Thread.currentThread().getName();
log.debug("inventory client invocation on threadCategory={}",
        thread.startsWith("boundedElastic") ? "blocking-worker"
                : "other");
```

Tránh dùng thread name làm logic production. Nếu được phép, kiểm tra stack trace trong thời gian upstream chậm: `Feign client → socket read → reactor eventloop` là dấu hiệu đáng điều tra.

## 15. Kiểm thử bọc Feign đúng thread mà không chỉ mock Mono

Để chứng minh một caller WebFlux không bị Feign chặn event-loop, test cần **đếm request trên HTTP server thực** và quan sát thread **trước lời gọi Feign**. Chỉ `Mockito.when(feign.getItem(...)).thenReturn(...)` không chứng minh network blocking, timeout hay mapping HTTP.

### 15.1. Unit test về Reactor thread placement

Đoạn JUnit + Reactor sau không phụ thuộc HTTP server; nó kiểm tra phần **scheduler bridge**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingBridgeThreadTest {

    @Test
    void callableRunsOnWorkerInsteadOfTestThread() {
        Thread caller = Thread.currentThread();
        AtomicReference<Thread> ranOn = new AtomicReference<>();

        Mono<String> call = Mono.fromCallable(() -> {
                    ranOn.set(Thread.currentThread());
                    return "ok";
                })
                .subscribeOn(Schedulers.boundedElastic());

        assertNull(ranOn.get()); // Chưa subscribe -> chưa chạy.
        StepVerifier.create(call)
                .expectNext("ok")
                .expectComplete()
                .verify(Duration.ofSeconds(3));

        assertNotNull(ranOn.get());
        assertNotEquals(caller, ranOn.get());
    }
}
```

**Test chứng minh được:** callable thực hiện khi có subscription và không chạy trên test thread. **Test chưa chứng minh:** servlet/WebFlux event-loop thực tế đã được giải phóng, Feign request đúng URL, pool, TLS hoặc timeout. Cần thêm test tầng HTTP và một integration test dưới tải.

### 15.2. Contract test với HTTP server cục bộ

Một Spring Cloud Feign test ở mức tích hợp nên:

1. Boot Spring context với `@EnableFeignClients(clients = InventoryFeignClient.class)`.
2. Dùng `@DynamicPropertySource` cấp `clients.inventory.url` là URL HTTP server loopback khởi tạo trước context.
3. Server ghi **method, raw path/query, Authorization/correlation headers và số request**.
4. Cố ý trì hoãn 200–500 ms để mô phỏng upstream chậm.
5. Gọi Feign qua `Mono.fromCallable(...).subscribeOn(boundedElastic())` rồi dùng `StepVerifier`.
6. Kiểm tra chưa có subscription thì server nhận 0 request; sau subscription có 1 request; sau hai subscriptions có thể có 2 requests.
7. Xác nhận callable được gọi từ worker, không từ event-loop.
8. Đặt timeouts cho cả Feign client lẫn test để tránh treo CI.

Ví dụ Java 17+ dưới đây ghép một HTTP server loopback và Spring Boot test. Phần Feign interface `InventoryFeignClient` và DTO đã được định nghĩa ở các ví dụ phía trên; phần Spring Boot test configuration dùng những annotation quen thuộc:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

@SpringBootTest(
        classes = FeignWireTest.FeignTestConfig.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
class FeignWireTest {
    private static final AtomicInteger CALLS = new AtomicInteger();
    private static final HttpServer SERVER = startServer();

    static HttpServer startServer() {
        try {
            HttpServer server = HttpServer.create(
                    new InetSocketAddress("127.0.0.1", 0), 0);
            server.createContext("/v1/items/P-42", exchange -> {
                CALLS.incrementAndGet();
                byte[] payload =
                        "{\"sku\":\"P-42\",\"available\":12}"
                        .getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders()
                        .set("Content-Type", "application/json");
                exchange.sendResponseHeaders(200, payload.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(payload);
                }
            });
            server.start();
            return server;
        } catch (IOException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("clients.inventory.url", () ->
                "http://127.0.0.1:" + SERVER.getAddress().getPort());
        registry.add(
                "spring.cloud.openfeign.client.config.inventory.connectTimeout",
                () -> "1000");
        registry.add(
                "spring.cloud.openfeign.client.config.inventory.readTimeout",
                () -> "2000");
    }

    @TestConfiguration
    @EnableAutoConfiguration
    @EnableFeignClients(clients = InventoryFeignClient.class)
    static class FeignTestConfig {}

    @Autowired
    InventoryFeignClient feign;

    @Test
    void defersFeignCallUntilSubscription() {
        Mono<InventoryItem> call =
                Mono.fromCallable(() -> feign.getItem("P-42"))
                        .subscribeOn(Schedulers.boundedElastic());

        assertEquals(0, CALLS.get());
        StepVerifier.create(call)
                .assertNext(item ->
                        assertEquals("P-42", item.sku()))
                .verifyComplete();
        assertEquals(1, CALLS.get());
    }

    @AfterAll
    static void stopServer() {
        SERVER.stop(0);
    }
}
```

Ví dụ giả định DTO:

```java
// Đặt record ở file Java phù hợp.
public record InventoryItem(String sku, int available) {}
```

**Giới hạn của test:** phải có Spring Cloud BOM/auto-configuration tương thích; `@SpringBootTest` có thể cần các bean bổ sung của ứng dụng tùy starter đã cài. Test plaintext chỉ chạy loopback, không chứng minh TLS, forward proxy hoặc auth production. Khi đưa vào CI, giữ test isolation để `CALLS` không bị dùng lại giữa các test cùng JVM; không chạy test khác cùng server/AtomicInteger một cách ngẫu nhiên.

### 15.3. Test HTTP error và transport exception

Server test nên có endpoints:

```text
/ok             -> 200 application/json
/not-found      -> 404 application/problem+json
/rate-limited   -> 429 Retry-After: 2
/unavailable    -> 503 application/problem+json
/slow-header    -> đợi quá readTimeout trước khi trả headers
/slow-body      -> gửi vài bytes, ngừng một thời gian
/reset          -> đóng socket giữa request/response
/accepted       -> 202 với operation ID
```

Kiểm tra `FeignException.status()` khi có HTTP response, phân loại lỗi connect/read timeout không thành HTTP 500, và kết thúc trong deadline hợp lý. Nếu dùng `ErrorDecoder` riêng, test chính exception mapping đó.

## 16. Load test: offload thành công chưa có nghĩa capacity đủ

Giả sử upstream p95 = 2 giây, adapter nhận 500 concurrent requests và có 20 worker slots hữu dụng. Ngay cả khi tất cả Feign calls đã được offload, về lý thuyết chỉ 20 calls đang chờ upstream cùng lúc; phần còn lại **đợi trong queue, bị reject hoặc hết deadline** tùy policy. Nếu có pool per-route 10 connections, lượng calls thực sự gửi đồng thời có thể còn thấp hơn.

### 16.1. Trường hợp nghi nghẽn

```text
Inbound concurrency              500
Worker active                      20
Worker queued                     200
Pool max per route                 10
Pool leased                        10
Pool pending                       10
Upstream p95                        2s
HTTP client read timeout            5s
Global request deadline             8s
```

Điều tra:

1. Thread nào đang chờ Feign? Event-loop, boundedElastic hay dedicated worker?
2. Queue worker có tăng không? Có rejection hay delay trước khi Feign call bắt đầu?
3. Pool leased/pending có bão hòa không? Nếu Feign đã bắt đầu mà chờ pool, worker cũng bị chiếm.
4. Upstream có giới hạn rate/concurrency hay trả 429/503 không?
5. Retry có khuếch đại số attempts và chiếm worker/pool nhiều hơn không?
6. Khi traffic giảm, worker/pool có phục hồi về idle mà không rò response/stream không?

**Tăng worker cap lên 500 không hẳn sửa được lỗi.** Nó có thể đẩy 500 calls đồng thời tới upstream vốn chỉ đáp ứng 20; timeouts và retry storm có thể khiến hệ thống suy giảm hơn.

### 16.2. Ba mức bảo vệ tải

- **Admission control:** từ chối/queue có giới hạn trước khi chiếm worker.
- **Connection budget:** pool per-route và total phù hợp hạ tầng.
- **Deadline + retry budget:** tránh để request chờ từ queue tới network rồi retry quá thời gian caller có thể chấp nhận.

Sử dụng bulkhead/rate limiter chỉ khi đã định nghĩa rõ cách trả lỗi cho caller: local rejection có thể được map thành một lỗi service riêng, không nói dối là upstream trả 503 nếu thực tế chưa gửi request.

## 17. Nên giữ Feign, offload hay chuyển sang WebClient?

Không có lựa chọn phù hợp mọi hệ thống:

| Trường hợp | Hướng phù hợp | Lý do |
| --- | --- | --- |
| Spring MVC thuần blocking, lưu lượng vừa | **Giữ OpenFeign**, tối ưu timeout/pool/resilience | Đúng programming model; không cần reactive nếu không có mục tiêu |
| WebFlux có ít call Feign cũ, migration chưa khả thi | **Offload có kiểm soát** bằng boundedElastic/dedicated worker | Tránh block event loop, ít thay đổi hơn |
| WebFlux có hàng nghìn outbound I/O calls đồng thời | **Đánh giá WebClient** | Non-blocking transport/backpressure giúp tránh giữ một worker mỗi cuộc gọi đang chờ |
| Muốn declarative interface nhưng thực thi reactive | **Spring HTTP Interface + WebClientAdapter** | Giữ hợp đồng dạng interface và chọn reactive transport phù hợp |
| Cần typed generated client từ OpenAPI | **Đánh giá codegen cùng library option** | Chọn theo chất lượng spec, serializer, transport và lifecycle |
| Java 21 virtual threads được triển khai có kiểm soát | **Đo đạc blocking/virtual-thread model** | Có thể giảm chi phí threads ở một số workload, nhưng vẫn cần network budgets |

### 17.1. Cùng ý định gọi API, hai cách thực thi

**OpenFeign đồng bộ:**

```java
InventoryItem item = feign.getItem("P-42");
// Caller thread phải chờ.
```

**WebClient reactive:**

```java
Mono<InventoryItem> item = webClient.get()
        .uri("/v1/items/{sku}", "P-42")
        .retrieve()
        .bodyToMono(InventoryItem.class);
// Request bắt đầu khi publisher được subscribe.
```

Nếu gọi `item.block()` trên event-loop thì lợi thế không-blocking bị phá vỡ. Nếu WebClient interceptor/filter chứa I/O blocking, vẫn có thể gây nghẽn event-loop. **Đúng API chỉ là một phần; đúng scheduler và toàn bộ pipeline mới quyết định mô hình thực thi.**

### 17.2. Migration không chỉ đổi @FeignClient thành @GetExchange

Cần kiểm tra:

- Kiểu lỗi: `FeignException`, `WebClientResponseException` và domain errors.
- URI encoding, query/path/header và content negotiation.
- Authentication và context propagation.
- Timeout connect/read/response/workflow, connection pool, TLS và proxy.
- Retry/circuit breaker fallback, số attempts và idempotency.
- Response streaming, body size và resource cleanup.
- Tracing/metrics/redaction và test fault injection.
- Việc `Mono` thường cold: hai subscriptions có thể tạo hai requests.

Chỉ đổi annotation có thể làm mất semantics mà code nghiệp vụ đang dựa vào, nhất là 202 Accepted, 204 No Content, 401 refresh token, 429/503 retry và reset sau POST.

### 17.3. Virtual threads không phải ngoại lệ của nguyên tắc event-loop

Java virtual threads giúp nhiều tác vụ blocking có thể tiêu thụ ít platform threads hơn trong những trường hợp phù hợp. Nhưng:

1. Feign vẫn cung cấp API đồng bộ; ứng dụng cần giới hạn concurrent requests và pool.
2. Không được gọi Feign trực tiếp trên Reactor event-loop chỉ vì runtime có virtual threads ở nơi khác.
3. Một số library/synchronized/native/blocking operation có hành vi pinning hoặc giới hạn riêng; cần profiling khi áp dụng.
4. Timeout, idempotency và cancellation semantics không tự biến thành hoàn hảo.

Đánh giá theo **đường thực thi đã đo** thay vì kết luận “bật Loom là WebFlux không còn lo blocking”.

## 18. Bài tập tình huống và trả lời định hướng

### Tình huống A — Mono.just làm latency toàn WebFlux tăng

Controller:

```java
@GetMapping("/api/stock/{sku}")
Mono<InventoryItem> stock(@PathVariable String sku) {
    return Mono.just(feign.getItem(sku));
}
```

Upstream tồn kho mất 1–3 giây mới trả response. Khi tải tăng, endpoint health cũng chậm.

**Câu hỏi:** Vì sao `Mono` không giúp? Hướng sửa ít xáo trộn?

**Định hướng:** Feign đã chạy ở thời điểm tính tham số `Mono.just`; nếu đang ở event-loop thì nó giữ thread trong lúc chờ. Bọc `Mono.fromCallable(() -> feign.getItem(sku)).subscribeOn(Schedulers.boundedElastic())`, cấu hình Feign read/connect timeout, giới hạn concurrency và kiểm thử số thread/requests.

### Tình huống B — Đổi sang Mono.defer vẫn lỗi

```java
return Mono.defer(() ->
        Mono.just(feign.getItem(sku)));
```

**Câu hỏi:** Code đã lazy, tại sao vẫn nghẽn?

**Định hướng:** `defer` dời công việc tới subscription nhưng không đổi execution thread. Nếu subscribe trên event-loop, supplier chạy tại đó. Thêm offload bằng `subscribeOn` với boundedElastic hoặc chọn reactive transport.

### Tình huống C — Worker pool đầy, không còn block event-loop

Sau khi offload, event-loop khỏe nhưng scheduler queue tăng và nhiều request hết deadline. Feign pool per-route có 5 connections, upstream p95 2 giây.

**Định hướng:** Offload mới giải quyết **vị trí blocking**, chưa giải quyết capacity. Đo worker active/queued, pool leased/pending, upstream latency và retry. Dùng bulkhead/rate limiter, điều chỉnh pool nếu downstream chịu được, có reject/deadline hợp lý.

### Tình huống D — POST reservation bị tạo hai lần

`Mono.fromCallable(() -> feign.reserve(request, key)).retry(1)` và server tạo reservation nhưng mất response. Lần thứ hai dùng key khác vì code tự sinh key trong interceptor.

**Định hướng:** Retry resubscribe vào Feign call, có thể tạo POST tiếp theo. Sinh **một key theo logical operation** trước pipeline, giữ nguyên qua các attempts và chỉ retry nếu provider hỗ trợ idempotency; nếu outcome unknown cần tra cứu/đối soát.

### Tình huống E — Authorization mất khi sang boundedElastic

RequestInterceptor đọc security context bằng `ThreadLocal`; sau chuyển sang boundedElastic, header Authorization bị trống, API trả 401.

**Định hướng:** Đừng phụ thuộc ThreadLocal không được propagate. Lấy principal/token từ reactive security context và truyền theo tham số vào gateway hoặc dùng cơ chế context propagation được cấu hình/kiểm thử. Không đặt token global dùng chung.

### Tình huống F — timeout() báo lỗi nhưng server vẫn xử lý

Reactor `timeout(Duration.ofSeconds(1))` kích hoạt khi Feign POST đang chờ response; 2 giây sau server ghi nhận đã tạo đơn.

**Định hướng:** Reactor timeout/cancellation chỉ kết thúc chờ ở caller; không bảo đảm đã abort HTTP transaction phía server. Thêm timeout thực ở Feign và idempotency/đối soát; không retry POST mù sau timeout.

### Tình huống G — Bật HTTP/2/OkHttp cho Feign để hết blocking

Nhóm thay transport Feign từ client mặc định sang OkHttp, nhưng vẫn gọi `feign.getItem(sku)` trực tiếp trong WebFlux handler.

**Định hướng:** Transport có thể cải thiện connection reuse/TLS/multiplexing tùy cấu hình, nhưng Feign method synchronous vẫn chờ kết quả. Phải offload hoặc dùng API reactive thực sự.

### Tình huống H — “BlockHound không báo lỗi” nên không có blocking

Ứng dụng chưa cài BlockHound hoặc chỉ test vài endpoint không đi qua Feign. Nhóm kết luận WebFlux thuần non-blocking.

**Định hướng:** Không có cảnh báo chưa chứng minh không có blocking. Kiểm thử đường gọi thực, đo thread placement, thread dumps, latency khi upstream cố ý chậm, BlockHound nếu phù hợp runtime và các integration tests ở mức HTTP.

## 19. Checklist triển khai Spring Cloud OpenFeign an toàn

### Kiến trúc và execution model

- [ ] Xác nhận `@FeignClient` hiện tại là API đồng bộ; không coi annotation/interface là reactive.
- [ ] Phân biệt WebFlux event-loop với MVC request threads và blocking worker.
- [ ] Không gọi Feign trực tiếp trong callback/controller chạy trên event-loop.
- [ ] Không dùng `Mono.just(feign.call())`, `Mono.defer` không offload hoặc `map(feign::call)` sai scheduler.
- [ ] Với giải pháp bridge, dùng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` hoặc dedicated bounded scheduler.
- [ ] Không gọi `block()` ở event-loop; controller WebFlux trả Mono cho framework subscribe.
- [ ] Không `subscribe()` rồi trả cùng publisher gây hai HTTP requests.
- [ ] Đã xác định số worker threads và queue capacity, có overload/rejection policy.

### HTTP reliability

- [ ] Dùng Spring Cloud BOM tương thích Spring Boot/JDK và cấu hình Feign client theo đúng release train.
- [ ] Thiết lập connect/read timeout; với pool có lease timeout riêng và workflow deadline.
- [ ] Có connection pool phù hợp, không tạo HTTP client/pool mới cho mỗi request.
- [ ] Cấu hình TLS, proxy và proxy 407 đúng transport; không tắt hostname verification.
- [ ] Không dựa vào `Mono.timeout` như cơ chế hủy Feign network call chắc chắn.
- [ ] Có bulkhead, concurrency/rate limit theo upstream và queue hữu hạn.
- [ ] Kiểm tra `Retryer.NEVER_RETRY` mặc định theo Spring Cloud/version và mọi Retryer tùy chỉnh.
- [ ] Không dùng `retry(2)` cho mọi lỗi; phân loại 401/403, 429/503, transport và lỗi JSON.
- [ ] Không retry POST side effect khi không có idempotency/đối soát; giữ nguyên operation key qua attempts.
- [ ] Phân biệt HTTP errors với network errors và outcome unknown.
- [ ] Với response body lớn/stream, giới hạn bộ nhớ và giải phóng body/connection đúng cách.

### Security và observability

- [ ] Token, tenant, correlation và tracing context được truyền chính xác khi đổi thread.
- [ ] Không lấy principal sai từ ThreadLocal không được propagate.
- [ ] Không đặt token của một user vào Feign client dùng chung cho nhiều user.
- [ ] Không log Authorization, Cookie, Proxy-Authorization, refresh token, body nhạy cảm.
- [ ] Đo event-loop latency, worker active/queued/rejected, pool leased/pending, timeout và retry count.
- [ ] Không dùng raw URL/token/user ID làm metrics labels có cardinality cao.

### Testing và migration

- [ ] Có unit test chứng minh callable lazy và chạy ở worker thay vì test/event-loop thread.
- [ ] Có HTTP integration test với Spring Cloud Feign proxy thật; mock Java interface là chưa đủ.
- [ ] Test slow headers/body, reset, 404/401/429/503, timeout, proxy, TLS và pool saturation.
- [ ] Test hai subscriptions có thể gọi Feign hai lần; không dùng retry mù với POST.
- [ ] Có contract tests cho raw URI, headers, response status, encoding và DTO.
- [ ] Khi cần non-blocking thật, đánh giá WebClient/HTTP Interface WebClientAdapter và migration policy.

**Kết luận:** Spring Cloud OpenFeign giúp khai báo HTTP client gọn và phù hợp với nhiều ứng dụng Spring đồng bộ, nhưng **lời gọi Feign thông thường vẫn blocking**. Trong hệ thống WebFlux, đưa kết quả vào `Mono` không làm biến mất blocking; cần **tránh gọi Feign trực tiếp trên event loop**, hoặc offload có kiểm soát bằng scheduler và giới hạn tài nguyên. Muốn đạt độ tin cậy production phải phối hợp đúng thread, timeout, pool, bulkhead, auth, retry/idempotency, cancellation và test request thực sự xảy ra trên đường mạng.
