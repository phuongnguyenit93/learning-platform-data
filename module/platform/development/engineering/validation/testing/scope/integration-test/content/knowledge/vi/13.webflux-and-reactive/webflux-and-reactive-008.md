# Nhận diện thao tác blocking gây vấn đề trong pipeline

> **Chương:** WebFlux và reactive  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mô hình **non-blocking I/O** và vai trò của **event-loop threads** trong Spring WebFlux/Reactor Netty; phân biệt *blocking* với thao tác bất đồng bộ hoặc tính toán CPU dài.
2. Nhận diện mã có nguy cơ gây nghẽn: **block()**, **Thread.sleep()**, **Future.get()**, JDBC/JPA, synchronous HTTP clients, file I/O, các lời gọi chờ lock, và thao tác tốn CPU chạy trên event loop.
3. Phân tích các lỗi thường gặp khi dùng **Mono.just(...)**, **Mono.fromCallable(...)**, **defer(...)**, **publishOn(...)**, **subscribeOn(...)** và **Schedulers.boundedElastic()**.
4. Dùng **StepVerifier**, WebTestClient, log/metrics và **BlockHound** (khi runtime hỗ trợ) để xây bằng chứng phát hiện blocking; biết giới hạn của từng kỹ thuật.
5. Thiết kế integration test **HTTP → WebFlux → service → PostgreSQL R2DBC** với **Spring TestContext** và **Testcontainers**, phân biệt kết quả nghiệp vụ đúng với bằng chứng không nghẽn event loop.
6. Chọn biện pháp sửa an toàn, thiết kế fixture/transaction, xử lý messaging và đưa kiểm thử vào CI mà không tạo false positive vì thời gian chạy biến động.

## 1. Blocking trong một pipeline reactive là gì?

Trong lập trình reactive, một **Publisher** như **Mono** hoặc **Flux** biểu diễn chuỗi tín hiệu có thể được phát ra sau này: dữ liệu (**onNext**), hoàn tất (**onComplete**) hoặc lỗi (**onError**). WebFlux dùng mô hình xử lý phù hợp **non-blocking I/O**: một số lượng thread tương đối nhỏ có thể phục vụ nhiều kết nối khi các công việc chờ I/O không chiếm giữ thread.

**Blocking** xảy ra khi một thread phải *đợi đồng bộ* một điều kiện hoặc kết quả thay vì trả quyền xử lý để thread thực hiện công việc khác. Các ví dụ:

- Thread gọi **Thread.sleep(1000)** và không thể xử lý request khác trong khoảng chờ.
- Thread gọi **Future.get()** hoặc **CountDownLatch.await()** và chờ một công việc hoàn thành.
- Thread gọi JDBC **queryForObject(...)**, đợi network/database trả kết quả trong cùng lời gọi.
- Thread gọi HTTP client đồng bộ để chờ phản hồi từ dịch vụ khác.
- Thread chờ một lock hoặc một đoạn xử lý file I/O đồng bộ.

**Blocking không đồng nghĩa với “một thao tác mất nhiều thời gian”.** Ví dụ **Mono.delay(Duration.ofSeconds(1))** có thể đợi một giây mà **không giữ thread chờ một giây**; nó đăng ký một tín hiệu được lên lịch và trả quyền điều khiển. Ngược lại **Thread.sleep(1000)** giữ thread ở trạng thái chờ.

Một phép tính CPU rất nặng có thể **không dùng API blocking** nhưng vẫn chiếm event-loop thread lâu, gây độ trễ cho các request khác. Vì thế, cần tách hai lớp vấn đề:

| Hiện tượng | Ví dụ | Ảnh hưởng đến event loop |
|---|---|---|
| **Blocking wait** | sleep, JDBC, HTTP đồng bộ, Future.get | Thread bị giữ trong lúc đợi I/O hoặc điều kiện |
| **CPU-bound work dài** | Nén/giải nén, mã hóa hoặc thuật toán vòng lặp lớn | Thread liên tục tính toán, không quay lại xử lý I/O |
| **Non-blocking wait** | R2DBC publisher, WebClient, Mono.delay | Thread thường được trả về khi chờ tín hiệu |
| **Backpressure/chậm downstream** | Publisher phát nhanh, consumer xử lý chậm | Cần điều tiết lưu lượng và quan sát queue/buffer |

Không phải code dùng **Mono/Flux** là tự động non-blocking. API reactive có thể che bên trong một lời gọi đồng bộ; phải xem **thực sự chạy công việc gì**, ở thread nào và khi nào.

## 2. Vì sao blocking gây hại đặc biệt trong WebFlux?

Trong ứng dụng sử dụng **Reactor Netty**, các event-loop threads phụ trách xử lý hoạt động mạng và các bước callback gắn với pipeline. Chúng không được thiết kế để bị giữ lâu cho những công việc như truy vấn JDBC đồng bộ hoặc chờ HTTP client blocking.

~~~mermaid
flowchart TD
    R1[Request A] --> E[Netty event-loop thread]
    R2[Request B] --> E
    R3[Request C] --> E
    E --> C[Handler reactive]
    C --> Q{Công việc phía sau?}
    Q -->|Non-blocking| N[Đăng ký I/O, trả quyền xử lý]
    N --> E
    Q -->|Blocking JDBC/sleep| B[Giữ thread chờ]
    B -. Các request khác phải đợi .-> R2
    B -. Độ trễ tăng .-> R3
~~~

Một thao tác có vẻ bình thường khi có một request có thể gây **event-loop starvation** khi nhiều request đến cùng lúc:

1. Request A vào một event-loop thread.
2. Handler gọi client blocking hoặc **block()** để chờ kết quả.
3. Trong thời gian chờ, thread đó không phục vụ các callback/request khác.
4. Nếu nhiều event-loop thread đều bị chiếm, latency tăng, timeout xuất hiện, throughput giảm.
5. Retry từ client có thể làm hệ thống càng quá tải, dù database/broker chưa nhất thiết bị lỗi.

Các triệu chứng có thể gồm **p95/p99 latency tăng mạnh**, request timeout trong lúc CPU chưa chắc cao, log cho thấy event-loop thread đợi I/O/lock, health endpoint đôi khi chậm và test chạy riêng xanh nhưng tải đồng thời thì kém ổn định.

**Lưu ý:** Reactor có thể chủ động chặn một số phương thức blocking của nó, ví dụ **Mono.block()** khi gọi trên thread được đánh dấu **NonBlocking**, gây **IllegalStateException**. Nhưng các API blocking khác như JDBC hoặc sleep không nhất thiết tự ném lỗi tương tự. Vì vậy, **không thấy IllegalStateException** không chứng minh pipeline an toàn.

## 3. Nhận diện thao tác blocking bằng cách đọc mã nguồn

### 3.1. Danh sách dấu hiệu cần rà soát

| Dấu hiệu trong code | Vì sao nguy hiểm nếu nằm trên event loop | Thay thế hoặc hướng điều tra |
|---|---|---|
| **Mono.block() / Flux.blockFirst() / blockLast()** | Chờ đồng bộ Publisher kết thúc/phát giá trị | Ghép pipeline bằng map/flatMap, trả Mono/Flux đến framework |
| **Thread.sleep(...)** | Giữ thread trong thời gian chờ | **Mono.delay(...)**, **delayElement(...)** cho delay bất đồng bộ |
| **Future.get() / CompletableFuture.join()** | Chờ task hoàn thành đồng bộ | Dùng callback/bridge async phù hợp; không dùng join trong event loop |
| **JdbcTemplate / JPA EntityManager** | JDBC/JPA thường dùng I/O blocking | R2DBC nếu reactive end-to-end là mục tiêu, hoặc offload boundary có kiểm soát |
| **RestTemplate / HttpURLConnection** | HTTP request đồng bộ giữ thread | **WebClient** reactive, hoặc offload client blocking khi chưa thể thay |
| **Files.readAllBytes / InputStream.read** | I/O file đồng bộ có thể giữ thread | API async, streaming hoặc offload công việc vào scheduler phù hợp |
| **CountDownLatch.await / Semaphore.acquire / synchronized chờ lock** | Có thể giữ thread đợi tài nguyên/lock | Thiết kế async coordination, giảm tranh chấp, đổi vị trí thực thi |
| **ThreadLocal-based state bridge** | Có thể sai context khi chuyển thread, dù không blocking | Reactor Context, context propagation phù hợp |
| **JSON/XML mapping lớn hoặc mã hóa CPU-heavy** | Không nhất thiết blocking nhưng chiếm event loop | Đánh giá CPU, phân đoạn/offload có kiểm soát |
| **Sử dụng .subscribe() thủ công trong controller** | Không tự blocking nhưng tách xử lý khỏi lifecycle HTTP và lỗi | Trả publisher, dùng composition/flatMap |

Danh sách này là **điểm bắt đầu để xem xét**, không phải mọi lần gọi API đều luôn nguy hiểm. Một lời gọi blocking **trên thread worker riêng** với tải thấp và giới hạn rõ có thể được chấp nhận khi tích hợp hệ thống legacy; vấn đề là để nó chạy **trên event loop** hoặc làm bão hòa toàn bộ scheduler, connection pool.

### 3.2. Anti-pattern 1: gói JDBC blocking bằng Mono.just(...)

~~~java
@GetMapping("/v1/stock/{sku}")
Mono<StockView> stock(@PathVariable String sku) {
    Integer available = jdbcTemplate.queryForObject(
        "select available from stock where sku = ?",
        Integer.class,
        sku
    );
    return Mono.just(new StockView(sku, available));
}
~~~

**Sai ở đâu?** **jdbcTemplate.queryForObject(...)** đã chạy **đồng bộ ngay khi controller method được gọi**. Chỉ đến sau khi query trả về mới có **Mono.just(...)**; Mono ở đây không làm I/O trở nên non-blocking.

Ngay cả dạng viết ngắn:

~~~java
return Mono.just(legacyJdbcLookup(sku));
~~~

cũng có cùng vấn đề: Java đánh giá đối số **legacyJdbcLookup(sku)** trước khi tạo Mono.

### 3.3. Anti-pattern 2: tưởng fromCallable tự chạy ở thread khác

~~~java
@GetMapping("/v1/stock/{sku}")
Mono<StockView> stock(@PathVariable String sku) {
    return Mono.fromCallable(() -> legacyJdbcLookup(sku));
}
~~~

Đoạn này **trì hoãn** lời gọi đến lúc subscribe nhưng **không tự di chuyển nó sang scheduler khác**. Nếu subscription xảy ra trên event-loop thread và không có chuyển scheduler phù hợp, lời gọi JDBC vẫn blocking event loop.

**Mono.defer(...)** có vai trò trì hoãn việc tạo publisher đến lúc subscribe. Nó cũng **không tự offload** I/O. Laziness và non-blocking execution là **hai khái niệm khác nhau**.

### 3.4. Anti-pattern 3: tự block một Mono để biến nó thành object

~~~java
@GetMapping("/v1/stock/{sku}")
StockView stock(@PathVariable String sku) {
    return reactiveStockRepository.findBySku(sku).block();
}
~~~

Phần **block()** làm thread phải chờ kết quả. Trên thread Reactor được đánh dấu **NonBlocking**, một số lời gọi block của Reactor sẽ ném lỗi ngay:

~~~text
IllegalStateException:
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread ...
~~~

Không được xử lý bằng cách chỉ thay thread name, nuốt exception hay gọi **block()** ở nơi khác trong cùng event-loop pipeline. Cách viết reactive đúng là:

~~~java
@GetMapping("/v1/stock/{sku}")
Mono<ResponseEntity<StockView>> stock(
        @PathVariable String sku) {
    return reactiveStockRepository.findBySku(sku)
        .map(ResponseEntity::ok)
        .defaultIfEmpty(ResponseEntity.notFound().build());
}
~~~

Controller **trả Publisher** để WebFlux quản lý subscription, backpressure phù hợp và error propagation. Không cần dùng **subscribe()** thủ công chỉ để “kích hoạt” query.

### 3.5. Anti-pattern 4: chờ bằng sleep trong retry

~~~java
// Không nên chạy trên event loop.
for (int attempt = 0; attempt < 3; attempt++) {
    if (tryOnce()) {
        return Mono.just("OK");
    }
    Thread.sleep(500);
}
~~~

Đoạn mã trên còn thiếu xử lý checked exception của Thread.sleep và chỉ minh họa lỗi kiến trúc. Dạng reactive có thể dùng **retryWhen(Retry.backoff(...))** khi có lỗi có thể retry, hoặc **delayElement/Mono.delay** cho sự trì hoãn bất đồng bộ; phải đặt **giới hạn retry**, điều kiện retry và chính sách idempotency.

~~~java
return inventoryWebClient.get()
    .uri("/v1/stock/{sku}", sku)
    .retrieve()
    .bodyToMono(StockView.class)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, Duration.ofMillis(200)
        ).filter(this::isTransientFailure)
    );
~~~

Đây là **mẫu cho lỗi transient**, giả định inventoryWebClient, phương thức isTransientFailure và import Duration có sẵn. **Không retry** mọi lỗi 4xx, đặc biệt không tự retry command không idempotent. Trong test, cần assert số lần gọi và side effect thật thay vì chỉ nhìn response cuối.

## 4. Những lỗi gây nghẽn khó nhìn thấy

### 4.1. Synchronous HTTP client ẩn bên trong một service

~~~java
@Service
class PricingService {
    private final RestTemplate restTemplate;

    Mono<Price> getPrice(String sku) {
        return Mono.fromSupplier(() ->
            restTemplate.getForObject(
                "/v1/prices/{sku}", Price.class, sku
            )
        );
    }
}
~~~

Mặc dù method trả **Mono<Price>**, RestTemplate vẫn là **HTTP client đồng bộ**. **fromSupplier(...)** chỉ trì hoãn lời gọi, không bảo đảm đường thực thi là non-blocking. Một cách chuyển kiến trúc là dùng **WebClient**:

~~~java
Mono<Price> getPrice(String sku) {
    return webClient.get()
        .uri("/v1/prices/{sku}", sku)
        .retrieve()
        .bodyToMono(Price.class);
}
~~~

Đây chỉ là lời gọi client; **WebClient** vẫn cần cấu hình timeout, HTTP error mapping, connection pool và retry phù hợp. “Reactive” không có nghĩa tự miễn nhiễm timeout hoặc lỗi mạng.

### 4.2. Repository trả Mono nhưng driver thực vẫn là JDBC

Một adapter dùng **Mono.fromCallable(...)** để bọc **JpaRepository.findById(...)** không làm JPA thành R2DBC. Nếu ứng dụng cần tính chất non-blocking xuyên suốt, cân nhắc **Spring Data R2DBC** hoặc reactive database driver thực. Nếu không thể chuyển ngay, phải đặt boundary blocking trên scheduler phù hợp và ghi rõ tradeoff.

### 4.3. Blocking tại serialization, security filter và logging

Không chỉ controller/service có nguy cơ blocking. Một **WebFilter** xác thực có thể gọi API đồng bộ để lấy user, một formatter ghi log đồng bộ quá nặng, một interceptor kiểm tra token bằng JDBC hoặc một custom codec có I/O cũng có thể giữ event loop.

Khi kiểm tra code, đừng chỉ tìm **.block()** trong controller. Hãy theo dõi **call graph** từ WebFlux handler, filter, gateway, exception handler tới các thư viện legacy.

### 4.4. Blocking và CPU-bound đều cần xử lý nhưng không cùng giải pháp

**Schedulers.boundedElastic()** được thiết kế phục vụ các tác vụ blocking có thể offload; không nên coi nó là “kho thread vô hạn” để đổ mọi xử lý.

Một công việc mã hóa CPU-heavy có thể cần chia workload, tối ưu thuật toán hoặc dùng scheduler/executor dành cho CPU (**Schedulers.parallel()** trong bối cảnh phù hợp). Một JDBC blocking call lại cần một bounded scheduler và giới hạn connection pool. **Chuyển scheduler đúng không tự làm công việc nhanh hơn** và có thể chỉ chuyển bottleneck từ event loop sang hàng đợi khác.

## 5. Sửa đúng vị trí bằng Reactor Scheduler

### 5.1. Biện pháp chuyển tiếp khi bắt buộc gọi một API blocking

Nếu không thể thay ngay **legacy JDBC** hoặc HTTP client đồng bộ, Reactor có thể **offload** phần blocking sang một scheduler dành cho công việc có khả năng chờ:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

class LegacyStockAdapter {
    private final BlockingStockGateway legacy;

    LegacyStockAdapter(BlockingStockGateway legacy) {
        this.legacy = legacy;
    }

    Mono<StockView> find(String sku) {
        return Mono.fromCallable(() -> legacy.find(sku))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

Các điểm quan trọng:

1. **fromCallable** trì hoãn lời gọi blocking đến lúc subscribe.
2. **subscribeOn(boundedElastic)** sắp xếp việc subscribe và thực hiện source trên scheduler có khả năng xử lý công việc blocking.
3. **Mono** vẫn biểu diễn một kết quả hay lỗi; exception từ callable sẽ trở thành tín hiệu **onError**.
4. **boundedElastic** có giới hạn số worker và số tác vụ chờ, không tạo tài nguyên vô hạn. Khi quá tải, việc queue lâu hoặc từ chối task vẫn có thể xảy ra.
5. Connection pool, driver timeout và cancellation vẫn cần xử lý. Offload chỉ giúp **không chiếm event-loop thread trong thời gian chờ**, chứ không biến JDBC thành asynchronous I/O.

Nếu **legacy.find** có thể trả null, **Mono.fromCallable** hoàn tất rỗng khi callable trả null theo ngữ nghĩa Reactor; hãy quy định rõ cách biểu diễn resource không tồn tại (empty so với lỗi) trong ứng dụng. Không dùng **Mono.just(null)**, vì nó không chấp nhận null.

### 5.2. subscribeOn và publishOn không có cùng tác dụng

**subscribeOn** tác động đến **nguồn và quá trình subscribe upstream**. **publishOn** thay đổi thread/scheduler xử lý **downstream** từ vị trí operator đó. Vì thế hai pipeline sau khác nhau:

~~~java
// Đúng hướng cho một nguồn blocking:
return Mono.fromCallable(() -> legacy.find(sku))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toResponse);

// Không đủ: publishOn được đặt SAU nguồn blocking.
// Nguồn có thể đã chạy trên event-loop thread trước khi downstream được chuyển.
return Mono.fromCallable(() -> legacy.find(sku))
    .publishOn(Schedulers.boundedElastic())
    .map(this::toResponse);
~~~

**publishOn** có thể phù hợp nếu muốn chuyển một phần downstream thực hiện một tác vụ riêng, nhưng nó **không hồi tố** để di chuyển source blocking đã chạy trước nó. Cần xem **vị trí operator**, luồng subscription và context trong call graph, không chỉ tìm tên scheduler xuất hiện ở đâu đó.

### 5.3. Đặt scheduler ở ranh giới blocking, không rải khắp code

Một service gọi nhiều nguồn:

~~~java
Mono<Customer> customer = customerWebClient.get()
    .uri("/v1/customers/{id}", customerId)
    .retrieve()
    .bodyToMono(Customer.class);

Mono<LegacyRisk> risk = Mono.fromCallable(
        () -> legacyRiskEngine.evaluate(customerId))
    .subscribeOn(Schedulers.boundedElastic());

return Mono.zip(customer, risk)
    .map(tuple -> buildDecision(tuple.getT1(), tuple.getT2()));
~~~

Đoạn trên minh họa việc chỉ offload **legacyRiskEngine.evaluate(...)**; WebClient đã sử dụng non-blocking I/O nên thường không cần chuyển toàn bộ pipeline sang boundedElastic. Ví dụ giả định tất cả biến, lớp và phương thức đã có, chưa phải code độc lập.

Không lạm dụng **subscribeOn(...)** ở từng tầng controller/service/repository. Một ranh giới offload rõ và một giới hạn concurrency có thể quan sát được dễ bảo trì hơn.

### 5.4. Timeout và cancellation không bảo đảm dừng được JDBC blocking

~~~java
return Mono.fromCallable(() -> legacy.find(sku))
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(Duration.ofSeconds(2));
~~~

Operator **timeout** có thể chuyển kết quả thành lỗi sau hai giây nếu publisher chưa phát tín hiệu đúng hạn. Nhưng nếu lời gọi JDBC blocking bên dưới vẫn đang chờ network hoặc driver không hỗ trợ interrupt/cancel phù hợp, **timeout reactive không bảo đảm giải phóng ngay thread hoặc connection**.

Để sửa thực chất, cần phối hợp:

- Connection timeout, statement/query timeout và read/socket timeout ở driver/client.
- Connection pool size và thời gian chờ lấy connection phù hợp.
- Giới hạn concurrency để không tạo hàng chờ vô tận.
- Retry chỉ cho lỗi transient phù hợp với idempotency.
- Observability cho queue depth, active worker, pool utilization và thời gian chạy truy vấn.

Đối với API lấy dữ liệu, timeouts có thể tương đối dễ xử lý. Với API command giữ hàng hay thanh toán, **timeout không đồng nghĩa thao tác bên nhận chưa xảy ra**; cần idempotency key và cơ chế đối chiếu trạng thái thật.

### 5.5. Khi nào cần chuyển hẳn sang driver reactive?

Giải pháp lâu dài có thể là:

| Nhiệm vụ | Driver/client blocking | Hướng reactive |
|---|---|---|
| Query PostgreSQL | JDBC, JpaRepository | Spring Data **R2DBC**, R2DBC DatabaseClient |
| Gọi HTTP service | RestTemplate hoặc client đồng bộ | **WebClient** |
| Giao tiếp event | Publisher/consumer blocking theo client | API async/reactive thích hợp với client và framework |
| Đọc file lớn | InputStream đồng bộ | Streaming/async I/O hoặc tác vụ offload có kiểm soát |
| Delay và retry | Thread.sleep trong loop | Mono.delay, retryWhen/backoff |

R2DBC hỗ trợ non-blocking database access nhưng **không phải bản thay thế 1:1 của JPA**: lazy ORM behavior, entity relationships, transaction model và driver tính năng có thể khác. Khi chuyển stack, phải thiết kế lại mapping, query, transaction và kiểm thử với PostgreSQL thật.

## 6. Phát hiện blocking từ log, metrics và thread dump

### 6.1. Nhận diện bằng stack trace

Nếu WebFlux báo:

~~~text
IllegalStateException:
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread reactor-http-nio-...
~~~

đây là tín hiệu rõ rằng Reactor blocking API đang được gọi trên thread không được phép blocking. Tên thread thực tế thay đổi theo runtime, scheduler và cấu hình nên đừng gắn assertion vào một prefix duy nhất.

Khi không có exception, vẫn nên kiểm tra:

- **Thread dump** trong lúc hệ thống chậm: các event-loop threads nằm ở đâu? Có xuất hiện JDBC, socketRead, Thread.sleep, park, lock hoặc thao tác file không?
- **Latency theo endpoint** và tỷ lệ timeout, đặc biệt p95/p99 khi tăng concurrency.
- **Số request đang xử lý**, Netty event-loop backlog, scheduler metrics, độ đầy connection pool.
- **BlockHound** hoặc instrumentation phù hợp phát hiện các lời gọi blocking nổi bật.
- **Tracing** phân biệt thời gian ở controller, database, WebClient, broker và queue.

Không dùng một phép đo thời gian duy nhất trên CI để “chứng minh không blocking”; máy CI có độ biến động lớn về CPU, network và startup. Các quan sát về latency có giá trị khi được kết hợp với thread dump, profile, instrumentation và giới hạn workload rõ.

### 6.2. Lập bảng triệu chứng → nguyên nhân

| Triệu chứng | Có thể do | Bước xác minh |
|---|---|---|
| Một request thành công, 100 request đồng thời timeout | Event-loop starvation, pool saturation hoặc downstream chậm | Concurrency test có giới hạn, thread dump, pool/scheduler metrics |
| CPU thấp nhưng response chậm | Thread đợi JDBC, HTTP, lock, file I/O | Stack trace/trace timeline, connection pool |
| CPU rất cao, event loop ít rảnh | Xử lý CPU-intensive, loop vô hạn, codec nặng | CPU profiler, thread stack và method hot spots |
| Mono.block() ném IllegalStateException | Gọi blocking Reactor API từ NonBlocking thread | Tìm block() và cách ghép publisher |
| Tăng boundedElastic rồi vẫn chậm | Blocking I/O vẫn chậm, queue/pool bottleneck | Pool JDBC, query execution, giới hạn scheduler |
| Test WebTestClient xanh nhưng production lag | Web slice mock service, không đi qua legacy blocking dependency | Full integration test và profiling dưới concurrency |
| R2DBC truy vấn tốt nhưng Kafka consumer chậm | Consumer hoặc callback chứa blocking/CPU-heavy | Quan sát consumer thread, lag, handler và DB writes |

Một triệu chứng có nhiều nguyên nhân khả dĩ. Ví dụ timeout cũng có thể do database connection pool quá nhỏ dù event loop không bị chặn. Chỉ kết luận **blocking trên event loop** khi có bằng chứng về call site/thread và cơ chế thực thi.

## 7. Unit/reactor test: phát hiện sai ngữ nghĩa mà không phụ thuộc thời gian máy

### 7.1. Dùng StepVerifier để kiểm tra tín hiệu reactive

Giả sử service có:

~~~java
Mono<StockView> find(String sku) {
    return reactiveRepository.findBySku(sku);
}
~~~

Test:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.mockito.Mockito.when;

@Test
void findsStockWithoutForcingBlockingRead() {
    when(reactiveRepository.findBySku("SKU-1"))
        .thenReturn(Mono.just(new StockView("SKU-1", 3)));

    StepVerifier.create(service.find("SKU-1"))
        .expectNext(new StockView("SKU-1", 3))
        .verifyComplete();
}
~~~

Ví dụ giả định **StockView là record**, service và reactiveRepository đã được khai báo. Nó chứng minh giá trị và completion được xử lý đúng, **không chứng minh không tồn tại blocking bên trong service** nếu service vẫn gọi JDBC hoặc sleep trước khi trả publisher. Để kiểm tra non-blocking, cần nhìn call path và instrumentation.

### 7.2. Virtual time cho delay reactive

Không cần **Thread.sleep(5000)** để chờ một **Mono.delay** trong test. Với operator phụ thuộc scheduler tương thích:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void delayPublishesAfterVirtualFiveSeconds() {
    StepVerifier.withVirtualTime(
            () -> Mono.delay(Duration.ofSeconds(5))
                .thenReturn("READY")
        )
        .expectSubscription()
        .thenAwait(Duration.ofSeconds(5))
        .expectNext("READY")
        .verifyComplete();
}
~~~

**Lưu ý:** Publisher được tạo **bên trong supplier** của withVirtualTime, để operator nhận virtual scheduler tại thời điểm cần thiết. Test chứng minh **ngữ nghĩa timing của operator**, không đo độ trễ mạng/DB thật. Virtual time không thể làm **Thread.sleep** hoặc một JDBC query blocking tự động “trôi qua” mà không dùng thời gian thật.

### 7.3. Không gọi block() trong code production chỉ để test pass

Trong một **JUnit test method** chạy trên thread thông thường, gọi **Mono.block(Duration)** có thể được phép khi cần thiết để đọc kết quả ở **ranh giới test**. Điều đó khác với gọi block() bên trong WebFlux controller, service reactive hoặc một operator đang chạy trên event loop.

Vẫn nên ưu tiên **StepVerifier** để xác nhận **onNext / onError / onComplete** và cancellation. Với integration test HTTP, dùng **WebTestClient** để assert contract. Nếu code test buộc cần block() để setup fixture, đặt timeout rõ ràng và tuyệt đối không mang pattern đó vào production reactive pipeline.

## 8. BlockHound: một công cụ phát hiện blocking trong đường reactive

**BlockHound** là công cụ instrument để phát hiện **một số lời gọi blocking** khi chúng chạy trên thread được xem là non-blocking. Nó đặc biệt hữu ích khi source code không gọi **Mono.block()** trực tiếp, nhưng vô tình dùng **Thread.sleep**, JDBC blocking hoặc một API chờ khác trong pipeline.

### 8.1. Ví dụ test minh họa

~~~java
import java.time.Duration;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import reactor.blockhound.BlockHound;
import reactor.blockhound.BlockingOperationError;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class BlockingDetectionTest {

    @BeforeAll
    static void install() {
        // Khởi tạo instrumentation một lần trong test JVM.
        BlockHound.install();
    }

    @Test
    void sleepingOnReactiveSchedulerIsDetected() {
        Mono<String> badPipeline =
            Mono.delay(Duration.ofMillis(1))
                .map(tick -> {
                    try {
                        Thread.sleep(50); // Cố ý sai để demo.
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(ex);
                    }
                    return "done";
                });

        StepVerifier.create(badPipeline)
            .expectError(BlockingOperationError.class)
            .verify(Duration.ofSeconds(5));
    }
}
~~~

**Điều kiện quan trọng:**

- BlockHound cần một **phiên bản tương thích với JDK, Reactor, cơ chế instrumentation và JVM flags** của môi trường. Một số JDK/agent configuration có thể yêu cầu cờ JVM bổ sung hoặc không hỗ trợ phiên bản BlockHound đang dùng.
- **BlockHound.install()** có tác động ở mức process instrumentation, nên nên đưa vào **một bộ test riêng hoặc test JVM riêng** với thiết lập xác định. Không gọi install lặp trong mọi method và không giả định có thể uninstall giữa tests.
- Nó chỉ phát hiện các lời gọi đã instrument và phù hợp với nhận diện NonBlocking thread. Không phải một phép chứng minh rằng **mọi thao tác I/O đều non-blocking**.
- Bài demo cố tình gọi sleep trên scheduler do Mono.delay sử dụng. Nếu instrumentation không được hỗ trợ, test có thể fail do setup môi trường chứ không phải service production.

Trong CI, có thể dùng một job chạy riêng **blocking-detection tests** với JDK/flags phù hợp, đồng thời giữ các component integration tests nghiệp vụ bình thường. Phải ghi rõ phiên bản BlockHound được dùng và theo dõi khả năng tương thích khi nâng cấp JDK.

### 8.2. BlockHound false positive và giới hạn

Một số thư viện có thể cố ý dùng thao tác chờ ngắn ở thread không phải event loop hoặc có hành vi internal cần được hiểu rõ. Nếu cần allow-list một call site, phải xác minh:

1. Thread nào thực hiện lời gọi?
2. Thao tác đó có thể gây starvation khi tải đồng thời không?
3. Vì sao không thể sửa hoặc offload?
4. Allow-list có hẹp theo class/method và được document không?

Không tắt toàn bộ detection vì một stack trace “phiền”. Cũng không xem việc BlockHound chạy xanh là bằng chứng throughput, transaction hoặc idempotency đúng.

## 9. WebTestClient phát hiện lỗi hợp đồng, không tự chứng minh event loop an toàn

**@WebFluxTest** với service mock giúp kiểm tra routing, JSON, validation, advice và HTTP status. Nó không chạy repository/JDBC thật. Một test web slice có thể trả **200** rất nhanh trong khi production service dùng JDBC blocking trên event loop.

~~~java
@WebFluxTest(controllers = StockController.class)
class StockControllerSliceTest {

    @Autowired WebTestClient client;
    @MockitoBean StockService service;

    @Test
    void stockResponseHasExpectedBody() {
        when(service.find("SKU-1"))
            .thenReturn(Mono.just(new StockView("SKU-1", 3)));

        client.get()
            .uri("/v1/stock/SKU-1")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sku").isEqualTo("SKU-1")
            .jsonPath("$.available").isEqualTo(3);
    }
}
~~~

Đây là **mẫu minh họa**, giả định StockController, StockService, StockView và imports phù hợp đã có. Nó cho bằng chứng tốt về **HTTP contract**, nhưng không chứng minh service thật không blocking. Để phân tích blocking của service, cần test service thực với instrumentation, test đầy đủ Spring + dependency thật, hoặc profiling phù hợp.

### So sánh loại bằng chứng

| Cách kiểm thử | Có thể kết luận | Không nên kết luận |
|---|---|---|
| JUnit gọi method trực tiếp và mock dependency | Logic đơn vị và cách composition publisher | Netty event loop không bị nghẽn |
| StepVerifier + virtual time | Signal và timing operator được mô phỏng | DB/network thực chạy nhanh hoặc non-blocking |
| @WebFluxTest + WebTestClient | HTTP routing/binding/validation trong slice | Service/JDBC/Kafka bên ngoài slice đúng |
| BlockHound trên đường reactive | Một số blocking call xuất hiện trên thread non-blocking | Hệ thống không có bất kỳ bottleneck nào |
| @SpringBootTest + R2DBC Testcontainers | Tương tác HTTP/service/DB thật trong môi trường test | Production dưới mọi mức tải/độ trễ sẽ luôn ổn |
| Load/concurrency test + profiler/metrics | Đặc tính performance quan sát ở workload cụ thể | Toàn bộ trường hợp tương lai đều đạt SLA |

## 10. Integration test với WebFlux, R2DBC và PostgreSQL Testcontainers

### 10.1. Mục tiêu của scenario

Giả sử Inventory Service cung cấp **GET /v1/stock/{sku}**. Ta muốn:

- Khởi động Spring Boot WebFlux và PostgreSQL thật trong môi trường test.
- Repository dùng **R2DBC** để truy vấn database theo publisher, thay vì bọc JDBC blocking.
- Dùng **WebTestClient** gọi HTTP tới server thực trên một cổng ngẫu nhiên.
- Seed và cleanup fixture có định danh riêng bằng **DatabaseClient**.
- Assert API trả đúng thông tin stock khi có row và **404** khi không có row.
- Không sử dụng **block()** trong controller/repository production.

Đây là **kiểm thử tích hợp chức năng của đường HTTP → WebFlux → R2DBC → PostgreSQL**, không phải phép chứng minh performance không blocking ở mọi workload. Để tìm blocking ẩn ở filter/library hoặc đánh giá concurrency, còn cần instrumentation và đo lường ở những mục trước.

~~~mermaid
flowchart LR
    J[JUnit 5 + WebTestClient] --> H[WebFlux HTTP server]
    H --> C[StockController]
    C --> R[ReactiveStockRepository]
    R --> D[DatabaseClient R2DBC]
    D --> PG[(PostgreSQL Testcontainers)]
    J -. Seed + readback + cleanup .-> D
~~~

### 10.2. Schema nghiệp vụ tối giản

Giả sử migration của ứng dụng đã tạo bảng:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(120) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);
~~~

Nếu ứng dụng dùng Flyway/Liquibase, **migration thường yêu cầu JDBC connection** dù runtime repository dùng R2DBC. Khi ấy cần cấu hình datasource JDBC/driver cho migration cùng trỏ vào PostgreSQL test container; không giả định property **spring.r2dbc.url** tự thiết lập toàn bộ công cụ migration.

### 10.3. Reactive repository

~~~java
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Mono;

record StockView(String sku, Integer available) {}

@Repository
class ReactiveStockRepository {
    private final DatabaseClient database;

    ReactiveStockRepository(DatabaseClient database) {
        this.database = database;
    }

    Mono<StockView> findBySku(String sku) {
        return database.sql("""
                SELECT sku, available
                FROM stock
                WHERE sku = :sku
                """)
            .bind("sku", sku)
            .map((row, metadata) -> new StockView(
                row.get("sku", String.class),
                row.get("available", Integer.class)
            ))
            .one();
    }
}
~~~

Điểm khác với JDBC: **DatabaseClient** dùng R2DBC connection factory và trả **Publisher** cho truy vấn. Việc **.one()** chưa có nghĩa truy vấn đã thực hiện đồng bộ và không cần gọi **block()**; framework sẽ subscribe khi xử lý HTTP response.

### 10.4. Reactive controller

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/stock")
class StockController {
    private final ReactiveStockRepository repository;

    StockController(ReactiveStockRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{sku}")
    Mono<ResponseEntity<StockView>> find(@PathVariable String sku) {
        return repository.findBySku(sku)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

Controller không chặn thread để lấy **StockView**; nó trả **Mono<ResponseEntity<StockView>>**. Khi repository phát **Mono.empty()** vì không có row, **defaultIfEmpty** chuyển sang 404 theo hợp đồng minh họa.

### 10.5. Tích hợp Spring TestContext và Testcontainers

Ví dụ dùng **JUnit Jupiter**, **Spring Boot 3.x**, **PostgreSQL Testcontainers Java 1.x**, R2DBC PostgreSQL driver và WebFlux. Với các major version khác, cần đối chiếu module dependency và API. Giả định application có controller/repository vừa mô tả, migration và cấu hình R2DBC tương thích.

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import reactor.test.StepVerifier;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@AutoConfigureWebTestClient
class StockReactivePostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.r2dbc.url",
            () -> "r2dbc:postgresql://"
                + postgres.getHost() + ":"
                + postgres.getMappedPort(5432) + "/"
                + postgres.getDatabaseName()
        );
        registry.add(
            "spring.r2dbc.username",
            postgres::getUsername
        );
        registry.add(
            "spring.r2dbc.password",
            postgres::getPassword
        );

        // Nếu dùng Flyway/Liquibase dựa trên JDBC, cấp thêm
        // datasource JDBC tới cùng container và đảm bảo driver có sẵn.
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired WebTestClient http;
    @Autowired DatabaseClient database;

    private final String sku =
        "SKU-R2DBC-" + UUID.randomUUID();

    @BeforeEach
    void seed() {
        StepVerifier.create(
            database.sql("""
                    INSERT INTO stock(sku, available)
                    VALUES (:sku, :available)
                    """)
                .bind("sku", sku)
                .bind("available", 3)
                .fetch()
                .rowsUpdated()
        )
        .expectNext(1L)
        .verifyComplete();
    }

    @AfterEach
    void clean() {
        StepVerifier.create(
            database.sql("DELETE FROM stock WHERE sku = :sku")
                .bind("sku", sku)
                .fetch()
                .rowsUpdated()
                .then()
        ).verifyComplete();
    }

    @Test
    void apiReadsStockFromRealPostgres() {
        http.get()
            .uri("/v1/stock/{sku}", sku)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.sku").isEqualTo(sku)
            .jsonPath("$.available").isEqualTo(3);
    }

    @Test
    void unknownSkuIs404() {
        String unknown = "SKU-ABSENT-" + UUID.randomUUID();

        http.get()
            .uri("/v1/stock/{sku}", unknown)
            .exchange()
            .expectStatus().isNotFound();
    }
}
~~~

**Lưu ý cấu hình:** Để ví dụ chạy được, project phải có **spring-boot-starter-webflux**, **spring-boot-starter-data-r2dbc**, driver **r2dbc-postgresql**, **spring-boot-starter-test**, **reactor-test**, Testcontainers JUnit/PostgreSQL và Spring Boot application/migration. Nếu Spring Boot tự cấu hình Flyway dựa trên JDBC, cần JDBC driver và cơ chế migration phù hợp. Các thành phần này phải dùng version tương thích; không suy luận một bộ dependency chính xác chỉ từ đoạn test.

### 10.6. Đọc kết quả đúng phạm vi

Tại sao đây là integration test?

- **WebTestClient** gọi server Spring Boot thật ở **RANDOM_PORT** theo cấu hình WebFlux.
- Controller, repository và **R2DBC driver** được dùng thật, không có mock repository.
- **PostgreSQL Testcontainers** xử lý SQL và schema thật.
- **Fixture** được seed qua connection thật và dọn bằng query thật.
- HTTP response được kiểm tra ở thời điểm truy vấn thực đã phát kết quả.

Nhưng hai test này **không chứng minh** rằng không có blocking code ở bất kỳ filter/library nào; chúng cũng **không đo** phản ứng hệ thống khi có 500 request đồng thời. Tốt nhất kết hợp với static review, BlockHound nếu tương thích và kiểm thử concurrency/observability.

### 10.7. Không chờ bằng blocking API trong reactive production

Trong **@BeforeEach/@AfterEach** của JUnit, dùng **StepVerifier** để subscribe và chờ một thao tác fixture hoàn tất **ở test harness** là chấp nhận được. Đây là ranh giới test được quản lý bên ngoài HTTP event loop.

Nếu mã production tương tự làm:

~~~java
// Không dùng trong controller hoặc service reactive:
database.sql("...")
    .fetch()
    .rowsUpdated()
    .block();
~~~

thì sẽ xuất hiện một blocking bridge rất khác. Khi lập luận về blocking, cần phân biệt **điểm chờ thuộc JUnit test harness** với **điểm chờ thuộc request-processing pipeline**.

## 11. Transaction và dữ liệu nhất quán trong pipeline reactive

### 11.1. Reactive transaction là một phần của publisher

Với **R2DBC** và transaction reactive, state transaction thường được gắn với **Reactor Context** và subscription tương ứng, thay vì chỉ dựa vào một JDBC transaction gắn ThreadLocal theo cách truyền thống.

Ví dụ một transaction operator:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

class ReservationService {
    private final TransactionalOperator tx;
    private final ReactiveStockRepository stock;
    private final ReactiveReservationRepository reservations;

    Mono<Void> reserve(String orderId, String sku, int quantity) {
        return stock.decreaseIfAvailable(sku, quantity)
            .flatMap(updated -> {
                if (updated == 0) {
                    return Mono.error(
                        new IllegalStateException("OUT_OF_STOCK")
                    );
                }
                return reservations.insert(orderId, sku, quantity);
            })
            .as(tx::transactional)
            .then();
    }
}
~~~

Đây là đoạn minh họa architecture; **decreaseIfAvailable(...)**, **insert(...)**, repository implementation và cấu hình TransactionalOperator phải tồn tại. Điều quan trọng là **các thao tác R2DBC nằm trong cùng publisher được quản lý bởi operator**, với connection/transaction context phù hợp.

Không mặc định rằng một JDBC call được bọc bằng **subscribeOn(boundedElastic)** sẽ tự tham gia **R2DBC reactive transaction**. Hai loại database connection và cơ chế transaction khác nhau; nếu cần một atomic write, phải chọn ranh giới transaction thực sự được cùng driver/manager hỗ trợ.

### 11.2. @Transactional trong JUnit không tự rollback HTTP server

Khi test gọi **WebTestClient** tới ứng dụng chạy **RANDOM_PORT**, server thực thi request ở thread/process context khác với method JUnit. Một transaction do JUnit test quản lý không tự rollback commit mà server thực hiện.

Nếu mục tiêu kiểm tra giữ hàng thật:

~~~text
Given:
  stock.available = 3
  chưa có reservation orderId-IT

When:
  POST giữ 2 sản phẩm qua WebFlux HTTP thật

Then:
  HTTP 201
  stock.available = 1
  đúng một reservation đã commit
~~~

Hãy dùng fixture có định danh riêng và cleanup hoặc database/schema cấp riêng theo run. Nếu dùng transaction rollback trong cùng test JVM để dọn fixture, phải biết nó có thực sự bao trùm thao tác HTTP/consumer cần kiểm tra hay không.

### 11.3. Đừng dùng blocking để “giữ” transaction còn sống

Một anti-pattern:

~~~java
@Transactional
public Mono<Void> reserve(...) {
    // Gọi JDBC/JPA blocking, sau đó .block() một Mono khác.
    // Annotation không tự biến JDBC thành reactive transaction.
}
~~~

Giải pháp không phải thêm **@Transactional** rồi cho rằng mọi thread/scheduler chia sẻ connection. Cần xác định transaction manager, driver, context propagation và phạm vi publisher. Với workflow gồm **database + Kafka**, một transaction R2DBC cũng không tự cung cấp atomicity xuyên broker; có thể cần transactional outbox hoặc thiết kế nhất quán cuối cùng.

## 12. Messaging và blocking trong Kafka consumer

Một consumer nhận **reservation.requested** rồi cập nhật Inventory có thể gặp blocking nếu handler:

- Gọi **block()** trên một Publisher để đợi DB.
- Gọi **JdbcTemplate** hoặc HTTP client đồng bộ ngay trên thread quản lý message.
- Dùng **Thread.sleep** để retry.
- Ghi log/audit bằng I/O đồng bộ tốn nhiều thời gian.

Điều này có thể làm **consumer lag** tăng, xử lý message chậm và dẫn tới redelivery/rebalance tùy client và cấu hình. Không phải mọi Kafka consumer thread đều là Reactor NonBlocking thread, nhưng những lời gọi chờ dài vẫn có thể làm nghẽn throughput và ảnh hưởng timeout xử lý.

### 12.1. Phân biệt callback sync và reactive composition

Giả sử listener nhận event rồi gọi:

~~~java
// Ví dụ sai với một callback có yêu cầu không blocking:
void onEvent(ReservationRequested event) {
    inventoryService.reserve(event).block();
}
~~~

Nếu listener/callback thuộc một runtime reactive non-blocking, **block()** có thể gây lỗi hoặc starvation. Trong listener do framework Kafka classic quản lý, **block()** có thể không tự ném IllegalStateException, nhưng vẫn giữ listener thread chờ và làm tăng lag.

Nếu framework hỗ trợ xử lý Publisher/async acknowledgment, nên dùng API được **chính Kafka integration library/framework** hỗ trợ, đồng thời hiểu quy tắc ack/offset commit, retry và DLQ. **Không** thay **block()** bằng:

~~~java
inventoryService.reserve(event).subscribe();
~~~

rồi lập tức ack message mà không theo dõi completion: như vậy có thể commit offset **trước khi ghi DB thành công**, làm mất sự đảm bảo xử lý.

### 12.2. Integration test messaging cần bằng chứng phía consumer

Một scenario đáng kiểm tra:

~~~gherkin
Scenario: Replay của một event không tạo hai reservation
  Given Inventory stock có available = 3
  And chưa có reservation cho orderId = ORD-IT
  And inbox chưa ghi nhận eventId = EVT-IT
  When publish event EVT-IT hai lần qua Kafka thật
  Then consumer đã xử lý hoặc bỏ qua cả hai message
  And Inventory có đúng một reservation
  And available còn 1
~~~

Test cần chạy Kafka broker, consumer và DB thật trong phạm vi mục tiêu, ví dụ Testcontainers. Dùng **Awaitility** hoặc polling có timeout hữu hạn để xác minh trạng thái cuối, và có tín hiệu cho biết cả hai message đã thực sự được xử lý/bỏ qua trước khi khẳng định idempotency.

**Không suy ra “consumer không blocking”** chỉ từ việc eventually có reservation. Cần quan sát thêm message lag, thời gian xử lý, thread dumps/scheduler metrics hoặc instrumentation khi cần đánh giá starvation.

### 12.3. Offload và acknowledgment là hai quyết định riêng

Nếu một consumer phải gọi API blocking legacy trên worker riêng, cần đồng thời đảm bảo:

1. Offload không giữ thread xử lý I/O quan trọng trong thời gian chờ.
2. Có giới hạn concurrency/queue và backpressure phù hợp.
3. Ack/commit offset chỉ được thực hiện theo chính sách sau khi xử lý thực sự đạt.
4. Retry không tạo side effect trùng; eventId/inbox/dedup được thiết kế đúng.
5. Failure/timeout được chuyển thành retry/DLQ hoặc trạng thái lỗi có thể quan sát, không bị swallow.

Chỉ đổi scheduler mà không xem lại acknowledgment có thể gây một loại lỗi dữ liệu mới dù latency có vẻ cải thiện.

## 13. Cách thiết kế test phát hiện starvation mà không flaky

### 13.1. Tách ba loại phép kiểm tra

| Phép kiểm tra | Mục đích | Tiêu chí kết quả |
|---|---|---|
| **Correctness test** | HTTP và state nghiệp vụ đúng | Response, dữ liệu DB/Kafka, số side effect |
| **Blocking detection test** | Phát hiện API blocking trên thread không được phép | BlockHound/stack trace hoặc instrumentation báo đúng call site |
| **Concurrency/performance experiment** | Quan sát throughput và latency khi tăng tải | Metrics, thread dump, pool usage, p95/p99 trên môi trường kiểm soát |

Đừng gộp mọi thứ thành một JUnit assertion kiểu “20 requests phải xong trong 200 ms trên CI”. Kết quả phụ thuộc CPU được chia sẻ, image pull, context startup, migration, GC, scheduler và độ trễ network. Một test thời gian quá chặt có thể vừa flaky, vừa không chỉ ra nguồn blocking.

### 13.2. Đề xuất thiết kế một bài test concurrency có ích

Giả sử **GET /v1/stock/{sku}** đọc PostgreSQL qua R2DBC. Bài test concurrency nên:

1. Dựng một fixture đã hoàn tất migration và seed stock **trước** khi bắt đầu gửi request.
2. Dùng client có giới hạn concurrency, ví dụ 20–50 request như một **workload minh họa**, không coi đó là con số SLA chung.
3. Gửi nhiều request tới các SKU hoặc cùng SKU theo mục tiêu, có correlation ID cho từng request.
4. Đợi **toàn bộ request** hoàn tất hoặc timeout hữu hạn; assert đúng response/body và không có response bị mất.
5. Thu thập latency distribution, event-loop thread state, R2DBC pool metrics và DB query time.
6. So sánh với một workload cố ý bọc JDBC blocking trên event loop trong môi trường test riêng nếu cần minh họa, **không đưa code sai vào production**.

Không chạy nhiều truy vấn nặng chỉ để tạo nghẽn rồi kết luận WebFlux sai; có thể bottleneck là database connection pool hoặc CPU CI. Cần đối chiếu metrics để phân biệt.

### 13.3. Phân biệt fixed sleep với polling điều kiện

Với async consumer:

~~~java
// Không ổn định: ngủ một khoảng cố định rồi đoán event đã được xử lý.
Thread.sleep(3000);
assertEquals(1, repository.countByOrderId(orderId));
~~~

Mẫu tốt hơn:

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertEquals(1, repository.countByOrderId(orderId));
    });
~~~

Ở đây **Awaitility** chạy trong **JUnit test thread** để chờ điều kiện nghiệp vụ, không phải để đặt **Thread.sleep** vào production event loop. Đoạn ví dụ giả định **repository**, **orderId** đã khai báo; kết luận idempotency cần thêm tín hiệu xử lý đủ message, không thể chỉ chờ một row xuất hiện.

### 13.4. Đừng assert cứng tên thread làm “bằng chứng”

Ví dụ:

~~~java
assertTrue(
    Thread.currentThread().getName().startsWith("reactor-http-nio")
);
~~~

Assertion này **không xác nhận** non-blocking. Tên thread có thể thay đổi theo server, framework version, cấu hình scheduler hoặc virtual threads. Một callback ở thread có tên “parallel-1” vẫn có thể gọi JDBC blocking; ngược lại một callable trên boundedElastic có thể là giải pháp offload chủ đích.

Nếu cần kiểm tra ranh giới scheduler, hãy quan sát **Scheduler/NonBlocking marker** trong test chuyên biệt và kết hợp với **instrumentation call site**, không chỉ kiểm tra string của thread name.

### 13.5. Failure injection có ích hơn một timeout ngẫu nhiên

Có thể mô phỏng downstream chậm trong một test adapter, ví dụ server stub HTTP trả chậm để xác minh:

- WebClient có timeout và error mapping đúng.
- API không giữ event-loop thread bằng một call đồng bộ.
- Retry có số lần giới hạn, không retry 4xx hoặc command không idempotent.
- Trường hợp timeout ở command không khẳng định thao tác chưa commit.
- Các request khác vẫn phản hồi hợp lý ở tải đã chọn.

**HTTP stub chậm** có thể điều khiển latency tốt để test timeout/error semantics, nhưng không chứng minh đối tác production hoạt động đúng. Với dependency thật, cần thêm integration/system tests theo mục tiêu.

## 14. Spring TestContext, Testcontainers và các vòng đời khác nhau

### 14.1. Context cache và container lifecycle

Spring TestContext có thể dùng lại **ApplicationContext** giữa nhiều test classes có cấu hình tương đương. Nếu mỗi class khai báo một PostgreSQL container theo class và container trước đã dừng, context cache có thể vẫn giữ R2DBC connection details dẫn tới container đã chết.

Khi lỗi **connection refused** xuất hiện sau khi chạy class trước, đừng vội quy cho “WebFlux blocking”. Hãy kiểm tra:

- Spring context đang dùng connection URL nào?
- Container được khởi động/dừng ở scope nào?
- Context đã được cache qua test class khác chưa?
- Dynamic properties của các lớp có đủ phân biệt context không?
- Fixture/migration đã khởi tạo đúng container/database chưa?

Giải pháp là **đồng bộ lifecycle context và container** hoặc làm mới context có mục đích khi cần, không gắn **@DirtiesContext** lên mọi test để che thiết kế state không nhất quán.

### 14.2. Fixture có giá trị nghiệp vụ và cleanup an toàn

Trong bài GET stock, fixture tối thiểu là một row:

~~~sql
INSERT INTO stock(sku, available)
VALUES ('SKU-IT-UNIQUE', 3);
~~~

Tuy nhiên, **SKU-IT-UNIQUE** là nhãn minh họa; test thực nên dùng ID duy nhất theo lần chạy để tránh tranh khóa. Đối với test reserve/transaction:

- Seed stock available và xác nhận không có reservation của orderId.
- Test thành công đọc cả **reservation row** và **available** cuối.
- Test thất bại kiểm tra **không có effect dở dang**.
- Test retry/replay dùng **cùng business key/eventId** theo hợp đồng, không tạo key mới cho retry.
- Cleanup xóa đúng dữ liệu do test sở hữu, theo thứ tự FK và chỉ sau khi các consumer liên quan đã xử lý/kết thúc.

**Một container không đồng nghĩa một fixture sạch sau mọi test method**. Database bên trong container vẫn giữ dữ liệu cho đến khi test rollback, dọn, reset schema hoặc container bị giải phóng.

### 14.3. @DirtiesContext không sửa blocking

Nếu một WebFlux controller gọi **Mono.block()** trên event loop, khởi tạo lại Spring context không làm call site đó trở thành non-blocking. **@DirtiesContext** chỉ loại ApplicationContext khỏi cache. Nếu vấn đề nằm ở **JDBC/HTTP sync** trong service, phải sửa boundary hoặc chuyển client/driver, không dùng context refresh như một giải pháp runtime.

## 15. Những anti-pattern thường gặp và cách thay

| Anti-pattern | Vì sao có vấn đề | Biện pháp thích hợp |
|---|---|---|
| **Mono.just(jdbcCall())** | JDBC chạy đồng bộ trước khi tạo Mono | Thay bằng R2DBC, hoặc fromCallable + subscribeOn boundedElastic |
| **Mono.fromCallable(jdbcCall) không có scheduler** | Lazy nhưng vẫn chạy ở thread subscription | Chuyển source blocking sang scheduler phù hợp |
| **Mono.fromCallable(...).publishOn(boundedElastic)** | publishOn ở sau source, không offload source upstream | Đặt subscribeOn cho source blocking |
| **Mono.block() trong controller** | Giữ hoặc bị cấm trên NonBlocking thread | Trả Mono/Flux; map/flatMap/zip các publisher |
| **Thread.sleep trong retry loop** | Chiếm thread, không có backpressure/cancellation đúng | retryWhen/backoff cho lỗi phù hợp, có deadline |
| **Future.join() trong map** | Thread chờ task async | Dùng bridge async và flatMap phù hợp |
| **subscribe() thủ công rồi trả 200 ngay** | HTTP/ack có thể hoàn tất trước DB/message side effect | Trả publisher cho framework quản lý completion/error |
| **Đổ mọi thứ vào boundedElastic** | Queue/pool có thể quá tải, che lỗi thiết kế | Offload chính xác, đặt giới hạn, giám sát pool/latency |
| **Reactive timeout thay cho JDBC timeout** | Hủy subscription không nhất thiết dừng network call | Cấu hình driver, socket/query timeout, idempotency |
| **Chỉ test @WebFluxTest với service mock** | Không chạy dependency thật nên không thấy legacy blocking | Thêm test service/full integration, BlockHound/observability |
| **BlockHound xanh tức là nhanh** | Công cụ chỉ phát hiện một số blocking calls | Đo workload thực, queue, CPU, connection pool |
| **Đo 100 ms cứng trên runner CI** | Dễ flaky do tài nguyên biến động | Test chức năng/contract, đo performance ở môi trường được kiểm soát |
| **block() để setup DB ngay trong event loop** | Lẫn test harness và code production | Setup trong JUnit, production trả publisher |
| **Thêm @Transactional để gộp R2DBC/JDBC/Kafka** | Các transaction managers và brokers khác ranh giới | Thiết kế transaction/consistency thực, outbox/idempotency |
| **Ack Kafka ngay sau subscribe()** | Có thể mất message khi xử lý async thất bại | Tích hợp đúng completion/ack với framework |

## 16. Quy trình điều tra blocking theo từng bước

1. **Xác định request hoặc consumer nào chậm**, workload và endpoint cụ thể. Phân biệt cold startup, migration hay steady-state traffic.
2. **Lập call graph** từ HTTP handler/WebFilter/consumer đến service, repository, HTTP client, security, codecs và external dependencies.
3. **Tìm blocking APIs**: block(), sleep, JDBC/JPA, RestTemplate, Future.join/get, file I/O, lock waits.
4. **Xác định scheduler tại call site**: nguồn đang chạy trên event loop, worker blocking hay thread khác? Dựa vào stack/metrics chứ không chỉ tên thread.
5. **Dựng test tái hiện có phạm vi**: web slice cho contract, StepVerifier cho publisher, BlockHound cho blocking calls nếu tương thích, full integration với dependency thật nếu cần.
6. **Chọn sửa đúng ranh giới**: WebClient/R2DBC non-blocking hoặc fromCallable + subscribeOn(boundedElastic) khi phải dùng legacy.
7. **Kiểm tra transaction và side effect** sau khi chuyển async boundary; không đánh mất error propagation, completion, Kafka ack hoặc idempotency.
8. **Giới hạn tài nguyên và quan sát**: timeouts, concurrency, pool size, queue depth, metrics/tracing.
9. **Chạy lặp lại với fixture độc lập**, rồi thử concurrency/performance ở workload có kiểm soát; không dùng random sleep làm “kiểm chứng”.
10. **Ghi rõ kết luận có căn cứ**: “không phát hiện Thread.sleep trong đường test bằng BlockHound” khác với “hệ thống đã chứng minh không có mọi blocking call”.

## 17. Bài tập thực hành

### Bài tập A — Nhận diện và sửa blocking

Cho service:

~~~java
Mono<OrderView> findOrder(String id) {
    OrderEntity entity = jpaRepository.findById(id)
        .orElseThrow();
    return Mono.just(toView(entity));
}
~~~

Hãy trả lời:

1. Lời gọi nào thực sự blocking và **khi nào** nó được thực thi?
2. Vì sao thay **Mono.just** bằng **Mono.fromCallable** nhưng không đặt scheduler vẫn chưa đủ?
3. Viết một giải pháp chuyển tiếp bằng **subscribeOn(Schedulers.boundedElastic())**.
4. Nếu cần reactive end-to-end, nên đánh giá driver/repository nào thay cho JPA?
5. Với Testcontainers PostgreSQL, assertion nào chứng minh đúng dữ liệu, còn công cụ nào hỗ trợ nhận diện blocking?

**Gợi ý:** Không kết luận non-blocking chỉ vì kiểu trả về là Mono.

### Bài tập B — So sánh subscribeOn và publishOn

Cho hai pipeline:

~~~java
Mono.fromCallable(() -> legacyHttpClient.get("SKU-1"))
    .publishOn(Schedulers.boundedElastic())
    .map(this::convert);

Mono.fromCallable(() -> legacyHttpClient.get("SKU-1"))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::convert);
~~~

Hãy chỉ ra pipeline nào thực hiện **source blocking** trên worker phù hợp và vì sao **publishOn** ở phía sau callable không đủ. Nêu giới hạn về connection timeout, queue saturation và cancellation của giải pháp chuyển tiếp.

### Bài tập C — Thiết kế test kiểm tra reactive HTTP và dữ liệu thật

Ứng dụng có endpoint **GET /v1/stock/{sku}**, database PostgreSQL qua R2DBC. Hãy mô tả:

- Cách khởi động PostgreSQL Testcontainers và cấp **spring.r2dbc.url** động.
- Schema và fixture có SKU duy nhất, available=3.
- Test **200** cho SKU có thật, **404** cho SKU không tồn tại.
- Cleanup khi assertion lỗi.
- Vì sao **WebTestClient pass** chưa đủ chứng minh không có blocking.
- Bằng chứng bổ sung: BlockHound khi tương thích, thread dump/metrics, workload concurrency.

**Tiêu chí đạt:** Không viết SQL fixture trong web slice rồi claim đã chạy DB thật; phải đưa R2DBC/DB vào phạm vi test.

### Bài tập D — Kafka consumer vừa chậm vừa trùng dữ liệu

Một consumer gọi:

~~~java
void onEvent(PaymentCompleted event) {
    paymentService.apply(event).subscribe();
    acknowledge();
}
~~~

Hãy phân tích:

1. Vì sao callback có thể ack trước khi ghi database hoàn tất?
2. Nếu đổi thành **block()**, vấn đề nào có thể xuất hiện trên listener/reactive thread?
3. Tại sao chỉ chuyển sang **boundedElastic** chưa giải quyết ack/consistency?
4. Thiết kế test chạy Kafka + database thật, publish event trùng và đợi bằng chứng xử lý đủ các message.
5. Dùng eventId, inbox/dedup marker và trạng thái nghiệp vụ nào để khẳng định không có side effect hai lần?

### Bài tập E — Điều tra latency khi CPU không cao

Một API chạy tốt với 1 request nhưng **p99 tăng mạnh** khi có 100 request đồng thời; CPU thấp, R2DBC connection pool không đầy, và thread dump cho thấy event-loop threads đang chờ HTTP response từ một client đồng bộ.

Hãy:

1. Chỉ ra bằng chứng nào hỗ trợ giả thuyết **event-loop starvation**.
2. Đề xuất cách sửa bằng WebClient.
3. Nêu một giải pháp tạm thời nếu client không thể thay đổi ngay.
4. Đề xuất một phép correctness test và một concurrency/performance experiment riêng.
5. Giải thích vì sao tăng số event-loop thread hoặc tăng timeout không phải cách sửa nguyên nhân gốc.

## 18. Checklist cho code review và CI

- [ ] Mọi controller WebFlux trả **Mono/Flux** thay vì gọi **block()/blockFirst()/blockLast()** để lấy kết quả.
- [ ] Đã rà soát các callback của WebFilter, security, codec, service, repository và consumer chứ không chỉ controller.
- [ ] Không dùng **Thread.sleep**, **Future.get/join** hoặc I/O blocking trên event-loop thread.
- [ ] Không nhầm **Mono.just(blockingCall())**, **fromCallable** hoặc **defer** với việc tự động chuyển công việc sang non-blocking.
- [ ] Nếu bắt buộc dùng client/driver blocking, **fromCallable + subscribeOn(boundedElastic)** được đặt ở đúng boundary.
- [ ] Không đặt **publishOn** sau blocking source rồi tưởng đã offload source.
- [ ] Có giới hạn worker/queue/concurrency và metrics khi dùng boundedElastic.
- [ ] Timeout reactive được kết hợp với timeout driver/client phù hợp; hiểu cancellation không bảo đảm dừng network blocking.
- [ ] Không gọi **subscribe()** thủ công trong controller rồi bỏ qua completion/error; không ack Kafka trước khi xử lý xong.
- [ ] Reactive transaction dùng driver, manager và Reactor Context phù hợp; không tự suy diễn JDBC/JPA sẽ tham gia.
- [ ] Test có **StepVerifier** cho semantics publisher và dùng virtual time khi phù hợp, không dùng sleep cố định.
- [ ] Nếu dùng BlockHound, đã quản lý instrument/phiên bản/JDK flags trong một job/test JVM có kiểm soát.
- [ ] WebTestClient được dùng để kiểm tra HTTP contract, không nhầm nó là phép chứng minh performance.
- [ ] Có integration test với R2DBC/PostgreSQL Testcontainers cho persistence thật; migration và connection URL đúng.
- [ ] Fixture độc lập, setup/cleanup có chủ đích, không dựa vào state còn sót lại trong container.
- [ ] Spring TestContext cache và Testcontainers lifecycle tương thích; không dùng @DirtiesContext để che lỗi blocking.
- [ ] Test messaging có broker/consumer thật khi cần, timeout hữu hạn, ack/error/idempotency được kiểm chứng.
- [ ] Load/concurrency test có workload và metrics rõ, không dựa vào mốc milliseconds cứng trên CI runner dùng chung.
- [ ] Khi có incident, thu thread dump, trace, R2DBC/JDBC pool metrics, scheduler metrics và log theo correlation ID.
- [ ] Báo cáo test nêu **bằng chứng thực sự đạt** và giới hạn về dependency, thread và môi trường.

**Ghi nhớ:** Kiểu trả về **Mono/Flux** chỉ mô tả giao diện reactive; **nó không bảo đảm code bên trong không blocking**. Hãy truy vết nguồn I/O, scheduler và thời điểm subscription, phát hiện những chỗ giữ event-loop thread, rồi sửa đúng ranh giới: ưu tiên **WebClient/R2DBC non-blocking**, hoặc offload legacy blocking qua **boundedElastic có kiểm soát**. Kết hợp kiểm thử tín hiệu với **StepVerifier**, kiểm tra HTTP và PostgreSQL thật bằng **JUnit/Spring TestContext/Testcontainers**, instrumentation phát hiện blocking và quan sát concurrency để bộ test trong CI vừa đúng nghiệp vụ vừa không che những rủi ro vận hành.
