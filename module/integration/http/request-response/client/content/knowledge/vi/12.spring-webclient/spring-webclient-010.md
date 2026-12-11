# block, event loop và nguy cơ chặn luồng xử lý I/O

**Spring WebClient** cung cấp API HTTP reactive dựa trên `Mono` và `Flux`. Nhờ non-blocking I/O, một số lượng thread tương đối nhỏ có thể xử lý nhiều kết nối đang chờ mạng. Tuy nhiên, chỉ cần đưa một thao tác **blocking** vào đúng thread xử lý sự kiện — chẳng hạn `block()`, JDBC đồng bộ, `Thread.sleep()` hoặc đọc file chậm — ứng dụng có thể mất khả năng phục vụ nhiều kết nối khác dù CPU chưa hề quá tải.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là thiết kế HTTP client tin cậy từ URI, header, method, phản hồi, xác thực đến timeout, retry, quản lý kết nối, quan sát và kiểm thử lỗi mạng. Bài thuộc chương **Spring WebClient** này tập trung vào câu hỏi vận hành: **vì sao WebClient non-blocking vẫn có thể làm nghẽn server, khi nào `block()` thực sự gây lỗi và làm sao xử lý một dependency blocking mà không chiếm event loop?**

Ví dụ sử dụng Java 17+, Spring Framework 6.x/Spring WebFlux và Reactor/Netty tương thích. Khi áp dụng cho phiên bản mới hơn, hãy đối chiếu API/cấu hình transport đang dùng. Tất cả domain `.example` đều là địa chỉ giả định.

## 1. Tình huống: dịch vụ đặt hàng cần kiểm tra tồn kho

Một endpoint nhận yêu cầu đặt hàng rồi gọi:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

Server trả:

~~~json
{"sku":"SKU-42","available":7}
~~~

Ta muốn trả `StockDto` hoặc lỗi có ý nghĩa. Hai cách viết sau **không tương đương** trong ứng dụng chạy Spring WebFlux:

~~~java
// SAI trong một request handler đang chạy trên event-loop thread.
StockDto stock = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .block();
~~~

~~~java
// ĐÚNG theo mô hình reactive: trả Publisher để framework subscribe.
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

`block()` không đơn thuần “lấy giá trị từ Mono”. Nó **subscribe và chờ đồng bộ**, giữ thread hiện tại cho tới khi có tín hiệu terminal. Reactor phát hiện việc gọi một số API blocking trên thread được đánh dấu `NonBlocking` và ném `IllegalStateException`. Nhưng nếu callback chạy trên một thread không có dấu này, một thao tác blocking khác có thể **không ném exception mà âm thầm giữ thread quá lâu** — tình huống thậm chí khó phát hiện hơn.

## 2. Hiểu đúng WebClient, Publisher và HTTP transport

| Khái niệm | Vai trò | Điều dễ nhầm |
| --- | --- | --- |
| `WebClient` | API xây request HTTP và nhận `Mono`/`Flux` | Không tự đồng nghĩa mọi bước nghiệp vụ là non-blocking |
| `Mono<T>` | Publisher phát tối đa một giá trị rồi kết thúc hoặc báo lỗi | Không phải `T` đã có sẵn để truy cập đồng bộ |
| `Flux<T>` | Publisher phát 0..N giá trị hoặc lỗi | Không có nghĩa mọi dữ liệu luôn streaming không buffer |
| `subscribe()` | Khởi động tiêu thụ Publisher theo subscription | Không nên tự `subscribe()` rồi bỏ kết quả trong controller |
| `block()` | Subscribe và chờ kết quả đồng bộ trên thread hiện tại | Không được gọi trên event-loop/NonBlocking thread |
| HTTP connector | Nối WebClient với Reactor Netty, Jetty, JDK HttpClient, v.v. | Không phải mọi connector đều dùng mô hình event loop giống hệt nhau |
| I/O event loop | Xử lý sự kiện socket, điều phối read/write và phần callback | Không phải thread dành riêng cho một HTTP request |
| Connection pool | Tái sử dụng kết nối và điều phối chờ lấy connection | Không phải giới hạn toàn bộ số Publisher hoặc request nghiệp vụ |

Với cấu hình phổ biến dùng **Reactor Netty**, các thread có tên dạng `reactor-http-nio-*` xử lý I/O; ở ứng dụng WebFlux chạy Netty, client/server thường chia sẻ các event loop resources mặc định. Cấu hình connector khác có thể có threading model khác, nên không dựa chỉ vào tên thread để kết luận.

Một `Mono` tạo từ WebClient thường là **cold publisher**: việc xây dựng pipeline chưa gửi request mạng; mỗi subscription có thể khởi động một HTTP exchange mới. Vì vậy:

~~~java
Mono<StockDto> source = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class);

// Chưa có lời gọi HTTP nào chỉ vì đã tạo biến source.
// Hai subscription độc lập thường tạo hai lần gửi request:
source.subscribe(first -> handleFirst(first));
source.subscribe(second -> handleSecond(second));
~~~

Đoạn trên **chỉ minh họa semantics**, không khuyến nghị tự subscribe hai lần. Nếu muốn nhiều consumer dùng cùng một kết quả, cần quyết định rõ cơ chế cache/share, phạm vi, TTL, tính nhất quán và xử lý lỗi. Không dùng cache vô hạn cho kết quả có token hoặc dữ liệu riêng từng người dùng.

## 3. Event loop làm việc ra sao?

Trong mô hình server thread-per-request, một thread có thể chờ kết nối bên ngoài mà không làm việc gì khác. Với event loop non-blocking, một thread theo dõi nhiều socket và chỉ xử lý khi socket sẵn sàng đọc/ghi. Nhờ đó, chờ mạng không buộc phải giữ một thread cho từng request.

~~~mermaid
sequenceDiagram
    participant U as HTTP caller
    participant E as WebFlux / event loop
    participant W as WebClient
    participant N as Inventory API
    U->>E: GET /orders/check?sku=SKU-42
    E->>W: Tạo & subscribe Mono HTTP
    W->>N: Gửi request non-blocking
    Note over E: Event loop có thể xử lý socket/request khác
    N-->>W: Response ready event
    W-->>E: Phát StockDto hoặc error
    E-->>U: Hoàn tất HTTP response
~~~

**Không có một event loop riêng cho từng request.** Một số ít I/O threads phục vụ rất nhiều socket. Khi một callback giữ một event-loop thread trong vài giây, những sự kiện mạng khác vốn cần thread đó có thể phải chờ.

### Khác nhau giữa I/O wait và CPU work

- **I/O wait non-blocking:** khi response chưa có, connector đăng ký sự kiện và nhường thread để xử lý việc khác.
- **CPU work:** parse JSON, kiểm tra chữ ký, nén/giải nén, xử lý dữ liệu vẫn cần CPU. Công việc CPU nặng kéo dài trên event loop gây trễ dù không gọi API blocking.
- **Blocking work:** `Thread.sleep`, JDBC đồng bộ, đọc stream file, gọi HTTP client sync hoặc chờ lock có thể giữ thread trong lúc chờ.
- **Backpressure:** giúp điều tiết tốc độ tiêu thụ Publisher khi publisher/transport hỗ trợ. Nó không tự giới hạn số HTTP calls mới được tạo từ hàng nghìn subscriptions.

~~~mermaid
flowchart LR
    A["Rất nhiều request HTTP"] --> B["Một nhóm I/O event loop threads"]
    B --> C["Socket A sẵn sàng"]
    B --> D["Socket B sẵn sàng"]
    B --> E["Socket C sẵn sàng"]
    C --> F["Xử lý callback ngắn"]
    D --> G["Xử lý callback ngắn"]
    E --> H["Xử lý callback ngắn"]
    F --> I["Nhường thread"]
    G --> I
    H --> I
~~~

Nếu một callback ở ô `F` chặn 2 giây, các sự kiện khác cần cùng event loop có thể phải xếp hàng. Nguy cơ càng lớn khi chính WebFlux server và WebClient chia sẻ Reactor Netty event loop resources.

## 4. block() làm gì và khi nào ném lỗi?

`Mono.block()` tạo subscription và đợi có kết quả (hoặc lỗi/kết thúc rỗng). Nếu publisher phát một giá trị, nó trả giá trị đó; nếu publisher hoàn tất rỗng, trả `null`; nếu publisher báo lỗi, lỗi được truyền lại theo cơ chế của Reactor.

Các overload như `block(Duration)` thêm thời gian chờ cho **lần block đó**, nhưng không thay thế chính sách deadline nghiệp vụ và không có nghĩa upstream đã hủy giao dịch khi caller hết thời gian.

Trên thread được Reactor đánh dấu `NonBlocking` (thường gồm event-loop/`Schedulers.parallel()`/`Schedulers.single()`), các thao tác như `block()`, `blockFirst()` và `blockLast()` có thể ném:

~~~text
java.lang.IllegalStateException:
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread reactor-http-nio-...
~~~

Thông báo trên là **ví dụ dạng lỗi**, tên thread và stack trace thực tế phụ thuộc runtime.

### 4.1. Sai: gọi block() trong WebFlux controller

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;

@RestController
class BadStockController {
    private final WebClient client;

    BadStockController(WebClient client) {
        this.client = client;
    }

    @GetMapping("/stocks/{sku}")
    StockDto stock(@PathVariable String sku) {
        // ANTI-PATTERN trong controller WebFlux.
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .block();
    }
}
~~~

Tùy cách controller được Spring lập lịch, một phương thức sync có thể được chuyển sang executor khác trong một số cấu hình; **không dựa vào điều đó** để coi `block()` là an toàn cho kiến trúc reactive. Nếu method được chạy trên thread NonBlocking, `block()` gây `IllegalStateException`; nếu chạy trên worker thread bình thường, nó vẫn giữ worker đó để đợi mạng.

### 4.2. Đúng: giữ return type reactive

~~~java
import reactor.core.publisher.Mono;

@RestController
class StockController {
    private final WebClient client;

    StockController(WebClient client) {
        this.client = client;
    }

    @GetMapping("/stocks/{sku}")
    Mono<StockDto> stock(@PathVariable String sku) {
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class);
    }
}
~~~

Framework subscribe để ghi HTTP response. Controller không gọi `block()` và không tự gọi `subscribe()` chỉ để “cho nó chạy”. Nếu controller tự subscribe rồi return giá trị chưa có, lifecycle, error handling, cancellation và propagation của HTTP response dễ bị tách rời.

### 4.3. Khi nào block() có thể chấp nhận?

Tài liệu Spring cho phép **sử dụng WebClient đồng bộ tại biên hệ thống** khi thread hiện tại là thread blocking được quản lý. Ví dụ:

- Lệnh CLI/`main()` ngắn chạy trên thread thông thường.
- Batch job hoặc scheduler đồng bộ có số thread và timeout được giới hạn.
- Một thư viện legacy sync không thể đổi contract ngay; lựa chọn khác có thể là `RestClient`.

~~~java
// Chỉ ở biên đồng bộ hợp lệ, không phải Reactor event loop:
StockDto result = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .block(Duration.ofSeconds(3));
~~~

Điều kiện quan trọng: caller thread được phép blocking, deadline rõ ràng, số lượng lời gọi song song được kiểm soát và có xử lý `null`/exception. Nếu dùng nhiều calls, nên **tổ hợp chúng rồi chỉ block một lần ở biên**, thay vì block từng request tuần tự. Trong WebFlux controller, cách mặc định tốt hơn là trả `Mono`/`Flux`.

## 5. Không có block() vẫn có thể làm nghẽn event loop

Lỗi tinh vi là gọi một hàm blocking trong `map`, `doOnNext`, `filter` hoặc callback:

~~~java
// ANTI-PATTERN: JDBC truyền thống là blocking.
Mono<OrderView> result = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .map(stock -> jdbcRepository.saveAndBuildView(stock));
~~~

`map` thực thi trên thread phát tín hiệu upstream, trừ khi pipeline đã chuyển scheduler. Nếu upstream HTTP hoàn tất trên Reactor Netty event loop, lời gọi JDBC có thể chặn event loop chờ connection pool/database. Reactor không nhất thiết phát hiện được vì đây không phải `Mono.block()`; ứng dụng chỉ thấy throughput giảm và latency tăng.

Các ví dụ blocking khác:

~~~java
// Không nên trong callback/handler chạy trên I/O thread:
Thread.sleep(1000);                         // Giữ thread 1 giây
Files.readAllBytes(veryLargeFile);          // File I/O và nhiều allocation
legacyRestTemplate.getForObject(url, Dto.class); // HTTP đồng bộ
future.get();                               // Đợi Future
lock.lock();                                // Có thể chờ khóa lâu
heavyPdfOrImageEncoding();                  // CPU nặng dù không chờ I/O
~~~

Đây là **các dòng minh họa anti-pattern**, những biến/hàm chưa định nghĩa không nhằm tạo chương trình hoàn chỉnh. Không phải mọi `Files.readAllBytes` đều chậm, nhưng thời lượng không thể bảo đảm ngắn khi gặp file lớn hoặc I/O chậm. Tương tự, parse JSON thông thường có thể đủ nhanh, nhưng deserialize payload lớn cũng có thể chiếm event loop.

### Triệu chứng điển hình

| Triệu chứng | Khả năng xảy ra |
| --- | --- |
| `IllegalStateException` có “block ... not supported” | Có `block()` trên NonBlocking thread |
| CPU không cao nhưng p99 response tăng mạnh | Event loop bị chặn bởi network/file/database wait |
| Nhiều request timeout cùng lúc dù upstream khỏe | Ít event-loop threads bị giữ, callbacks bị trì hoãn |
| Log có `reactor-http-nio-*` chạy trong JDBC/`Thread.sleep` | Blocking call nằm trên I/O path |
| Reactor Netty connection pending tăng | Upstream chậm/quota thấp; có thể kèm event-loop lag |
| Tăng worker threads không cải thiện | Nút thắt nằm ở event loop, upstream hoặc connection acquisition |

**Không nên bắt `IllegalStateException` rồi trả mặc định thành công.** Nó là tín hiệu sai mô hình thực thi; cần sửa nơi blocking thực sự xuất hiện.

## 6. Giữ pipeline bất đồng bộ từ đầu đến cuối

Trong WebFlux, nên **trả Publisher cho framework** và ghép các lời gọi bằng toán tử Reactor thay vì tự đợi kết quả. Ví dụ muốn gọi dịch vụ kho và giá cùng lúc:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

record StockDto(String sku, int available) {}
record PriceDto(String sku, BigDecimal amount) {}
record ProductView(String sku, int available, BigDecimal amount) {}

public Mono<ProductView> loadProduct(
        WebClient inventoryClient,
        WebClient pricingClient,
        String sku) {

    Mono<StockDto> stock = inventoryClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class);

    Mono<PriceDto> price = pricingClient.get()
            .uri("/api/prices/{sku}", sku)
            .retrieve()
            .bodyToMono(PriceDto.class);

    return Mono.zip(stock, price)
            .map(pair -> new ProductView(
                    sku, pair.getT1().available(),
                    pair.getT2().amount()))
            .timeout(Duration.ofSeconds(3));
}
~~~

Hai upstream có thể thực thi **đồng thời khi publisher được subscribe**. Không dùng:

~~~java
// SAI: block tuần tự hai lần trên luồng reactive.
StockDto stock = inventoryClient.get().uri("/...").retrieve()
        .bodyToMono(StockDto.class).block();
PriceDto price = pricingClient.get().uri("/...").retrieve()
        .bodyToMono(PriceDto.class).block();
~~~

`Mono.zip` còn có một chi tiết: nếu một nguồn hoàn tất **rỗng**, zip có thể hoàn tất rỗng mà không tạo `ProductView`. Nếu hợp đồng API yêu cầu stock/price luôn có body, hãy chuyển trường hợp rỗng thành lỗi có ý nghĩa bằng `switchIfEmpty(Mono.error(...))` trước khi zip. Tránh biến response lỗi thành một DTO mặc định trông như dữ liệu thật.

### Quy trình tuyến tính có phụ thuộc

Nếu request B cần dữ liệu từ A, dùng `flatMap`:

~~~java
Mono<ReservationQuote> quote =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .flatMap(stock -> pricingService.quote(
                        stock.sku(), stock.available()));
~~~

Ở đây `pricingService.quote(...)` phải trả `Mono<ReservationQuote>`, không được âm thầm gọi JDBC đồng bộ rồi bọc kết quả bằng `Mono.just(...)` trên event loop. `flatMap` ghép publisher bất đồng bộ, không cần `block()` để lấy `StockDto` ở giữa chuỗi.

### Đừng tự subscribe trong business method

~~~java
// ANTI-PATTERN: fire-and-forget, lỗi và cancellation bị tách khỏi HTTP request.
webClient.get().uri("/api/stocks/{sku}", sku)
        .retrieve().bodyToMono(StockDto.class)
        .subscribe(stock -> cache.put(stock.sku(), stock));
return Mono.just("accepted");
~~~

Đoạn này có thể trả “accepted” trước khi biết việc gọi kho có thành công hay không, bỏ sót lỗi nếu không có error consumer, và request có thể tiếp tục chạy sau khi caller đã hủy. Nếu API thật sự là **fire-and-forget**, cần một hệ thống công việc có ownership, queue, retry và giám sát độc lập; không dùng `subscribe()` ngẫu nhiên trong controller để che giấu I/O.

## 7. Khi buộc phải dùng thư viện blocking: boundedElastic

Không phải hệ thống nào cũng có reactive database driver, API file I/O hoặc SDK bất đồng bộ. Reactor cung cấp `Schedulers.boundedElastic()` để **cách ly công việc blocking** khỏi event loop, có giới hạn thread và hàng chờ. Đây là giải pháp chuyển tiếp, không phải lý do bỏ qua khả năng quá tải.

### 7.1. Mẫu đúng: fromCallable + subscribeOn

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<CustomerRecord> loadCustomer(String customerId) {
    return Mono.fromCallable(() ->
                    blockingCustomerRepository.findById(customerId))
            .subscribeOn(Schedulers.boundedElastic());
}
~~~

Trong ví dụ, `blockingCustomerRepository` là một repository JDBC/SDK đồng bộ thuộc ứng dụng, `CustomerRecord` là DTO của nó. `Mono.fromCallable(...)` **trì hoãn việc gọi hàm cho tới lúc subscription**; `subscribeOn(Schedulers.boundedElastic())` đưa phần chạy của nguồn blocking lên worker phù hợp. Không thực thi JDBC ngay khi dựng pipeline.

So sánh với cách viết sai:

~~~java
// SAI: findById chạy đồng bộ ngay trước khi tạo Mono.
CustomerRecord customer =
        blockingCustomerRepository.findById(customerId);
return Mono.just(customer)
        .subscribeOn(Schedulers.boundedElastic());
~~~

Ở ví dụ sai, `subscribeOn` đến **sau** lời gọi JDBC nên không thể làm cho JDBC vừa chạy trở thành non-blocking.

### 7.2. Ghép WebClient với dependency blocking một cách rõ ràng

~~~java
Mono<CustomerRecord> customer = Mono.fromCallable(
                () -> blockingCustomerRepository.findById(customerId))
        .subscribeOn(Schedulers.boundedElastic());

Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class);

Mono<OrderCheckResult> checked = Mono.zip(customer, stock)
        .map(tuple -> checkOrder(
                tuple.getT1(), tuple.getT2()));
~~~

`checkOrder` trong ví dụ phải là xử lý CPU ngắn và không blocking; nếu nó lại gọi database hoặc SDK đồng bộ, cần cách ly riêng. Sử dụng scheduler giúp event loop không đứng chờ repository, **nhưng vẫn có worker thread phải chờ JDBC**. Với 500 lệnh JDBC đang chạy, boundedElastic cũng có thể bị đầy; cần thêm semaphore/bulkhead hoặc giới hạn concurrency.

### 7.3. subscribeOn khác publishOn thế nào?

| Toán tử | Tác động chính | Cách dùng liên quan bài này |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Chọn scheduler cho giai đoạn subscription và nguồn upstream; thường áp dụng cho cả chuỗi upstream từ điểm khai báo | Mẫu khuyến nghị để bao nguồn blocking bằng `fromCallable` |
| `publishOn(scheduler)` | Chuyển các tín hiệu **downstream kể từ vị trí toán tử** sang scheduler | Tách một đoạn `map`/`doOnNext` phía sau nếu cần xử lý trên pool khác |
| `flatMap(..., concurrency)` | Giới hạn số inner publishers đang subscribe **trong pipeline đó** | Kiểm soát fan-out tới upstream, không phải bulkhead toàn ứng dụng |

Ví dụ `publishOn`:

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .publishOn(Schedulers.boundedElastic())
        .map(item -> legacyBlockingEnrichment(item));
~~~

Lời gọi `legacyBlockingEnrichment` sẽ chạy sau điểm chuyển scheduler trong đường phát tín hiệu thông thường, nhưng đây vẫn là blocking work và cần giới hạn tải. Nếu có thể tách một nguồn blocking độc lập, `fromCallable(...).subscribeOn(...)` thường rõ quyền sở hữu và ranh giới hơn. Đừng rải `publishOn(boundedElastic())` khắp mọi pipeline để “sửa” mọi điểm nghẽn, vì điều đó tạo thêm scheduling/context-switching và che lấp thiết kế sai.

### 7.4. boundedElastic không phải vô hạn

- Nó được thiết kế cho tác vụ I/O blocking kế thừa; thread và số task chờ có **giới hạn**, có thể bị từ chối khi quá tải.
- Trên một số cấu hình Java 21+ và Reactor mới, shared boundedElastic có thể dùng virtual threads. Điều này **không** biến database/socket blocking thành non-blocking I/O hay miễn trừ quota upstream.
- `Schedulers.parallel()` và `Schedulers.single()` không phải nơi chạy blocking I/O. Một số API Reactor blocking sẽ bị từ chối trên các scheduler này.
- Nếu một nguồn blocking không hỗ trợ hủy hoặc timeout, việc cancel Publisher **không bảo đảm** task blocking đang chạy dừng tức thì.

**Khuyến nghị kiến trúc:** nếu có driver/API thực sự non-blocking đáng tin cậy (R2DBC, reactive SDK), dùng nó ở toàn bộ pipeline thường tốt hơn việc bọc hàng nghìn JDBC calls bằng `boundedElastic()`. Nếu không thể thay, giới hạn rõ số worker, hàng chờ, deadline và resource pool của dependency.

## 8. Vòng đời subscription, cancellation và response body

Một chuỗi HTTP từ WebClient có các giai đoạn:

~~~mermaid
flowchart TD
    A["Xây WebClient request/publisher"] --> B["Framework hoặc caller subscribe"]
    B --> C["Chờ quota/connection, gửi request"]
    C --> D["Nhận status và response body"]
    D --> E["Decode thành DTO hoặc streaming Flux"]
    E --> F["onNext / onComplete hoặc onError"]
    B --> G["Caller hủy / client mất kết nối"]
    G --> H["Cancellation lan truyền upstream nếu được hỗ trợ"]
    H --> I["Dọn tài nguyên đang sở hữu"]
~~~

### Những điều dễ nhầm

1. Gọi `bodyToMono(StockDto.class)` **không** gửi request ngay khi method được gọi; việc subscribe mới khởi động publisher lạnh thông thường.
2. `Mono.block()` tự subscribe, nên gọi `block()` hai lần trên cùng publisher WebClient thường có thể tạo **hai HTTP requests**. Không dùng cách đó để “lấy lại” dữ liệu.
3. Khi HTTP caller hủy (ví dụ ngắt kết nối), subscription có thể bị cancel và connector có thể hủy trao đổi I/O đang chạy; không suy ra server đã rollback công việc.
4. Với `retrieve().bodyToMono(...)` hoặc `exchangeToMono(...)` được dùng đúng contract, framework/codec quản lý vòng đời response body trong reactive chain. Không giữ `ClientResponse` rồi đọc body tùy tiện sau khi pipeline đã kết thúc.
5. Với streaming `Flux<DataBuffer>` hoặc custom consumer, ứng dụng có trách nhiệm giải phóng `DataBuffer` khi trực tiếp xử lý và sở hữu buffer, tránh leak bộ nhớ trực tiếp (direct memory).

### exchangeToMono và trách nhiệm body

Nếu chỉ muốn status và JSON, `retrieve()` thường đủ. Khi cần phân nhánh theo status nhưng không muốn xử lý toàn bộ theo mặc định:

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(StockDto.class);
            }
            if (response.statusCode().value() == 404) {
                return Mono.error(new StockNotFoundException(sku));
            }
            return response.createException()
                    .flatMap(Mono::error);
        });
~~~

`StockNotFoundException` là exception do ứng dụng định nghĩa. `exchangeToMono` có cơ chế kiểm soát/release body chưa tiêu thụ sau khi Publisher trả về hoàn tất theo contract Spring; **không** trả `ClientResponse` ra ngoài callback rồi kỳ vọng đọc body vào thời điểm bất kỳ. Không dùng `exchange()` cũ theo cách làm rò rỉ connection/body. Khi tạo custom decoder dùng raw `DataBuffer`, xem tài liệu `DataBufferUtils.release(...)` và quy tắc ownership của loại buffer tương ứng.

### Streaming không có nghĩa buffer vô hạn

Với một JSON array lớn, `bodyToMono(List.class)` có thể buộc bộ giải mã tập hợp toàn bộ nội dung trước khi trả kết quả. Nếu API cung cấp NDJSON hoặc streaming response:

~~~java
Flux<StockDto> stream = webClient.get()
        .uri("/api/stocks/stream")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(StockDto.class);
~~~

Khi đó server phải **thật sự** gửi format/stream tương thích; chỉ gọi `bodyToFlux` không biến mọi JSON array thành streaming hiệu quả trong mọi converter. Cần giới hạn kích thước một phần tử, số request song song và tốc độ consumer.

## 9. Đâu là nơi đặt block()? So sánh các kiến trúc

| Bối cảnh | `block()` có phù hợp không? | Vì sao |
| --- | --- | --- |
| Spring WebFlux controller trên event loop | **Không** | Có thể ném IllegalStateException và chặn I/O |
| `map` / `doOnNext` của WebClient pipeline | **Không** | Phá reactive execution, nguy cơ nghẽn event loop |
| `Schedulers.parallel()`/`single()` | **Không** | Reactor đánh dấu NonBlocking, cấm một số blocking APIs |
| Worker `boundedElastic()` xử lý legacy I/O | Có thể chạy blocking, nhưng **ưu tiên bao nguồn bằng fromCallable** | Có giới hạn thread/queue; dùng `block()` làm bridge thường thừa |
| Spring MVC/servlet sync endpoint | Có thể khi buộc phải đồng bộ; không phải mặc định tối ưu | Giữ servlet thread; cân nhắc `RestClient` hoặc trả async type |
| CLI/batch/test sync thread | Có thể có chủ đích | Có timeout, giới hạn concurrency và xử lý lỗi |
| WebClient filter, event-loop callback | Không | Có thể chặn luồng sự kiện phục vụ nhiều socket |
| `StepVerifier` trong test | Dùng `StepVerifier` thay vì `block()` | Xác minh signals, error và cancellation rõ ràng |

Tài liệu Spring về **synchronous use** ghi nhận có thể `block()` tại biên, nhưng cũng khuyến nghị tránh `block()` trong controller Spring MVC hoặc Spring WebFlux khi có thể trả kết quả theo cơ chế phù hợp với framework. Nếu một service đã dùng `WebClient` mà contract bên ngoài vẫn sync, việc dùng `block()` tại biên có thể là lựa chọn kỹ thuật được cân nhắc, chứ không phải bằng chứng rằng hệ thống end-to-end non-blocking.

## 10. WebClient, Reactor Netty và connection pool

`WebClient` cần một **HTTP connector** để gửi request. Các lựa chọn Spring hỗ trợ có Reactor Netty, JDK HttpClient, Jetty Reactive HttpClient và Apache HttpComponents; không được suy luận tất cả connector đều dùng cùng một mô hình event loop hoặc cùng cấu hình timeout. Trong nhiều ứng dụng Spring WebFlux, connector mặc định dựa trên Reactor Netty.

### 10.1. Tạo WebClient và tái sử dụng

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .defaultHeader("Accept", "application/json")
        .build();
~~~

Giữ `WebClient` dùng chung theo cấu hình của upstream (ví dụ Spring bean). Với mỗi lời gọi, tạo request spec riêng để gắn URI, bearer token, correlation ID và method/body. Không tạo `WebClient` mới theo mỗi request chỉ để thay một header; việc đó có thể cản trở chia sẻ/quan sát tài nguyên, nhất là khi tự tạo HTTP engine/pool mới đi kèm.

`WebClient` không tự giới hạn tổng số request nghiệp vụ đang in-flight. Các request có thể chờ connection pool trong khi Publisher vẫn chiếm memory và giữ context/callback. **Event loop nhỏ không có nghĩa số connection hoặc request cũng nhỏ.**

### 10.2. Cấu hình Reactor Netty bằng ConnectionProvider

Ví dụ dùng một pool riêng cho Inventory API để kiểm soát giới hạn và thời gian đợi:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("inventory-pool")
        .maxConnections(40)
        .pendingAcquireMaxCount(80)
        .pendingAcquireTimeout(Duration.ofMillis(300))
        .maxIdleTime(Duration.ofSeconds(20))
        .build();

HttpClient httpClient = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .codecs(configurer ->
                configurer.defaultCodecs().maxInMemorySize(1024 * 1024))
        .build();

// Chia sẻ inventoryClient và provider trong vòng đời ứng dụng;
// giải phóng provider khi không còn request sử dụng.
~~~

Đây là **cấu hình minh họa**, không phải con số tối ưu cho mọi upstream. Với `maxConnections(40)`, pool có trần connections; `pendingAcquireMaxCount(80)` chỉ cho phép thêm số yêu cầu đang **chờ cấp connection** được chỉ định trong phạm vi pool; `pendingAcquireTimeout` giới hạn việc chờ. Không lấy 40 làm bằng chứng rằng toàn ứng dụng chỉ có 40 HTTP requests đang tồn tại, đặc biệt với protocol có multiplexing hoặc các pipeline tạo request trước khi acquire.

`maxInMemorySize(1 MiB)` áp dụng cho các codec tích hợp có xử lý buffer theo giới hạn phù hợp, giúp tránh việc gom body quá lớn vào bộ nhớ. Đây không phải giới hạn tổng bandwidth/dung lượng file cho mọi cơ chế streaming. Với upload/download file lớn, dùng streaming và chính sách giới hạn từng phần/tổng byte riêng.

### 10.3. Ai đóng connection provider và event loops?

Reactor Netty thường dùng **shared global resources** để tiết kiệm event loop threads và connection pools giữa client/server khi thích hợp. Nếu tạo `ConnectionProvider` riêng như ví dụ trên, ứng dụng phải quản lý lifecycle của nó. **Không gọi `provider.dispose()` sau mỗi HTTP request**; sẽ làm các lời gọi tiếp theo thất bại và phá lợi ích pooling.

Với Spring lifecycle, có thể khai báo connection provider như bean có destroy callback phù hợp. Khi ứng dụng dừng, ngừng tiếp nhận việc mới, dành ngân sách để các exchange đang chạy hoàn tất/hủy rồi giải phóng transport resources **do ứng dụng sở hữu**. Đừng đóng global Reactor Netty resources từ một gateway nếu thành phần khác còn sử dụng chúng. Đối với runtime chạy/khởi động lại Spring context bên trong một process sống lâu, xem xét `ReactorResourceFactory` của Spring để quản lý global resources theo context.

| Tài nguyên | Scope khuyến nghị | Dấu hiệu quản lý sai |
| --- | --- | --- |
| `WebClient` đã build | Singleton hoặc theo policy/upstream | Tạo hàng nghìn instances theo request |
| Reactor Netty event loop | Shared theo quy hoạch process/context | Tạo event loop riêng quá nhiều hoặc dispose khi đang dùng |
| `ConnectionProvider` | Shared theo chính sách pool | Dispose sau một request, pending acquire đột ngột lỗi |
| Access token | Theo request/context xác thực | Ghi “current token” vào field singleton |
| Reactor subscription | Theo logical operation | Tự subscribe rồi mất error/cancellation |

## 11. Timeout: I/O không chặn vẫn có thể chờ quá hạn

Non-blocking không đồng nghĩa request luôn hoàn tất nhanh. API có thể chậm do pool bão hòa, DNS, connect, TLS, server xử lý, download body hoặc decode.

| Cấp timeout | Ví dụ cấu hình | Áp dụng vào đâu? |
| --- | --- | --- |
| Pool acquire | `ConnectionProvider.pendingAcquireTimeout(...)` | Chờ lấy kết nối khả dụng từ pool |
| TCP connect | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Thời gian thiết lập TCP connection mới |
| TLS handshake | Cấu hình SSL provider/handshake trong Reactor Netty | Pha TLS; riêng với TCP connect |
| Response | `HttpClient.responseTimeout(...)` | Chờ phản hồi/I/O của HTTP transport theo semantics Reactor Netty |
| Reactive publisher | `Mono.timeout(Duration)` / `Flux.timeout(...)` | Giới hạn thời gian chờ tín hiệu theo vị trí toán tử |
| Deadline nghiệp vụ | Lớp gateway/controller điều phối | Tổng mọi attempt, backoff, decode, queue và xử lý nghiệp vụ |

### Ví dụ timeout tổng của một publisher

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .timeout(Duration.ofSeconds(3));
~~~

`timeout(Duration)` trong ví dụ theo dõi tín hiệu tiếp theo của Publisher, không thay thế timeout đặc thù transport. Với `Mono<StockDto>` thường có một kết quả cuối, nó giúp không chờ vô hạn trong chuỗi này; nhưng nếu có bước sau `timeout` còn blocking hoặc nếu có retry bên ngoài, **deadline tổng thể** phải tính đúng vị trí toán tử.

### Ví dụ sai về ngân sách retry

~~~java
// Nguy cơ vượt SLA: ba attempts đều có thể chờ riêng 3 giây.
Mono<StockDto> unsafe = getStockMono(sku)
        .timeout(Duration.ofSeconds(3))
        .retry(2);
~~~

`retry(2)` cho phép retry sau lỗi mà không có backoff/jitter. Với môi trường thật, cần lọc lỗi có thể retry và giữ ngân sách bao gồm **tất cả các attempts**. Một số lỗi timeout không chứng minh upstream chưa xử lý giao dịch.

## 12. Lỗi HTTP, lỗi transport và retry an toàn

`WebClient.retrieve()` theo mặc định coi HTTP 4xx/5xx là lỗi và thường phát `WebClientResponseException` với status/header/body lỗi thích hợp. Một số lỗi kết nối như DNS, TCP hoặc TLS xuất hiện qua `WebClientRequestException`. Lỗi `Mono.timeout` của Reactor có thể xuất hiện dạng `TimeoutException` (có thể được bao bọc tùy tầng) và cần phân loại riêng.

| Tình huống | Dấu hiệu | Xử lý ở gateway |
| --- | --- | --- |
| 200 và JSON hợp lệ | `onNext(StockDto)`, rồi complete | Kiểm tra giá trị và trả kết quả |
| 204 hoặc body rỗng | `Mono.empty()` | Quy định rõ “không có dữ liệu” theo contract |
| 400/401/403 | `WebClientResponseException` 4xx | Không retry vô hạn, không log credential |
| 404 | Response lỗi theo mặc định | Map thành “không tìm thấy” nếu contract quy định |
| 429/503 | Status retryable trong một số API | Retry hữu hạn, backoff/jitter, tôn trọng `Retry-After` nếu phù hợp |
| DNS/TCP/TLS | `WebClientRequestException` hoặc nguyên nhân I/O | Phân loại nguyên nhân; không coi là HTTP 500 |
| Response JSON sai | Codec/decoder exception | Lỗi dữ liệu upstream, không giả thành thành công |
| `Mono.timeout` | Timeout của reactive chain | Dừng theo SLA, ghi outcome chưa xác định nếu có side effect |
| Caller cancel | Subscription nhận cancel | Dọn connection/resource; không khẳng định server rollback |

### 12.1. Retry một GET với giới hạn rõ ràng

Ví dụ sau **chỉ** retry HTTP 429 hoặc 503, tối đa hai lần, với exponential backoff và jitter. Nó không thử lại lỗi JSON, 400, 401 hoặc TLS/transport không được phân loại:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .timeout(Duration.ofSeconds(2))     // Mỗi attempt tối đa 2s.
        .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(error -> {
                    if (error instanceof WebClientResponseException ex) {
                        int status = ex.getStatusCode().value();
                        return status == 429 || status == 503;
                    }
                    return false;
                }))
        .timeout(Duration.ofSeconds(4));    // Toàn pipeline gồm backoff.
~~~

`Retry.backoff(2, ...)` nghĩa là **tối đa 2 lần retry sau attempt đầu**, tức tối đa 3 attempts. `timeout` nằm **trước** retry áp dụng cho từng lần subscribe lại; `timeout` sau retry hạn chế thời gian toàn chuỗi ở vị trí đó. Khi không đủ ngân sách, chain sẽ lỗi/cancel upstream. Với API có `Retry-After`, chính sách thực tế nên xử lý header đó với cap và deadline rõ ràng; ví dụ không triển khai đầy đủ phần này.

**Không mở rộng bộ lọc trên một cách tùy tiện cho POST.** Timeout hoặc socket reset xảy ra sau khi server commit có thể làm kết quả không xác định. Nếu API tạo reservation/charge hỗ trợ `Idempotency-Key`, giữ **cùng key** cho mọi attempt của cùng thao tác và chỉ retry theo hợp đồng server. Nếu không, cần tra cứu/đối soát trước khi tạo mới.

### 12.2. onStatus khi có contract lỗi riêng

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                response -> Mono.error(
                        new StockNotFoundException(sku)))
        .bodyToMono(StockDto.class);
~~~

`StockNotFoundException` là exception nghiệp vụ do ứng dụng định nghĩa. `onStatus` cho phép map lỗi tại điểm có đủ thông tin, thay vì bắt mọi exception rồi trả `Mono.empty()`. Tránh tạo fallback “còn hàng = 0” cho 503 hoặc timeout nếu dữ liệu đó có thể khiến người dùng/logic tiếp theo ra quyết định sai.

## 13. Hàng chờ và giới hạn số lời gọi: đừng để event loop che giấu quá tải

Giả sử dịch vụ kho nhận trung bình **200 request/giây**. Theo định luật Little ở trạng thái ổn định:

\[
L \approx \lambda W
\]

| Độ trễ trung bình | Throughput | Request đang in-flight trung bình |
| --- | ---: | ---: |
| 100 ms | 200/s | 20 |
| 500 ms | 200/s | 100 |
| 2 giây | 200/s | 400 |

Với WebClient non-blocking, 400 request có thể không chiếm 400 caller threads; nhưng vẫn tiêu thụ connection/stream, pending acquire, buffers, heap và quota phía upstream. Nếu tăng số request in-flight không giới hạn, non-blocking **không ngăn** nghẽn hoặc sụp đổ dây chuyền.

### flatMap(..., concurrency) giới hạn fan-out theo pipeline

~~~java
Flux<StockDto> allStock = Flux.fromIterable(skus)
        .flatMap(sku -> webClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class), 16);
~~~

Ví dụ chỉ subscribe tối đa khoảng 16 inner publishers cùng lúc **trong luồng Flux này**. Nếu 50 controller requests cùng chạy 50 pipeline tương tự, giới hạn 16 không có nghĩa toàn ứng dụng chỉ có 16 requests tới kho. Muốn quota **toàn dependency**, cần admission control/bulkhead dùng chung giữa các caller (không chặn event loop để đợi `Semaphore.acquire()`), giới hạn pending queue và timeout chờ suất.

Giới hạn của HTTP connection pool **khác** giới hạn logic in-flight. Ở HTTP/2, nhiều streams có thể chia sẻ một connection; ở HTTP/1.1, số kết nối thường liên quan chặt hơn đến song song requests. Dù loại protocol nào, quá nhiều pending publishers vẫn dùng memory và làm tăng latency.

### Kiểm soát batch và tổng số bytes

Nếu một endpoint nhận 100.000 SKU rồi `flatMap` gọi 100.000 GET, ngay cả concurrency 16 cũng có thể duy trì công việc rất lâu và làm hệ thống khó shutdown/cancel. Cần giới hạn kích thước batch, phân trang, quota theo người dùng và thời gian sống của thao tác. Với dữ liệu streaming, kiểm soát backpressure **và** giới hạn số luồng HTTP được mở.

## 14. Context propagation và quan sát event loop

Khi tín hiệu reactive chuyển giữa event loop, boundedElastic và worker scheduler, **thread hiện tại có thể thay đổi**. Vì vậy một `ThreadLocal` tự định nghĩa trong servlet code cũ không đương nhiên giữ được correlation ID/user context trên mọi callback. Dùng cơ chế tracing/context propagation được Spring và Reactor hỗ trợ; với dữ liệu ít và đơn giản, `Reactor Context` là một cách mô tả rõ ràng phạm vi subscription.

### 14.1. Truyền correlation ID qua Reactor Context

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<StockDto> call = Mono.deferContextual(contextView -> {
    String correlationId =
            contextView.getOrDefault("correlationId", "not-provided");

    return webClient.get()
            .uri("/api/stocks/{sku}", sku)
            .header("X-Correlation-ID", correlationId)
            .retrieve()
            .bodyToMono(StockDto.class);
}).contextWrite(Context.of("correlationId", "trace-order-682"));
~~~

Code minh họa giả định `webClient` và `sku` đã có. Trong production, correlation ID phải lấy từ request/tracing context đáng tin cậy, không dùng hằng số. Reactor Context là dữ liệu theo **subscription**, không phải nơi lưu global mutable current-user token. Nếu cần truyền identity/credential, tích hợp Spring Security reactive context hoặc cơ chế xác thực được chọn để tránh gửi token của sai người dùng.

### 14.2. Nên đo những gì?

| Chỉ số / tín hiệu | Ý nghĩa | Lý do cần tách |
| --- | --- | --- |
| p50/p95/p99 latency tổng nghiệp vụ | Thời gian caller thực sự chịu | Bao gồm pool queue, mọi attempts, backoff và decode |
| Thời gian HTTP attempt | Thấy network/upstream latency | Không bao gồm toàn bộ retry |
| Event-loop lag và thread dump | Phát hiện callback/thread bị block | CPU thấp không chứng minh event loop khỏe |
| Connection pool active/idle/pending | Phát hiện pending acquire và quá tải transport | Không đồng nghĩa số logical requests |
| Số request in-flight theo dependency | Phát hiện fan-out không kiểm soát | Pool limit không thay bulkhead |
| Retry count và final outcome | Phát hiện retry storm | 503 sau 3 attempts vẫn là một thất bại cuối |
| Scheduler boundedElastic queue/active | Phát hiện chỗ chuyển blocking bị đầy | Offload không tạo năng lực vô hạn |
| HTTP 429/5xx, timeout, TLS failures | Phân biệt upstream/network/protocol lỗi | Không gộp tất cả thành “HTTP 500” |
| Memory/direct buffers, payload size | Phát hiện buffering hoặc DataBuffer leak | Streaming vẫn có resource ownership |

Có thể dùng Micrometer/Observability, Reactor Netty metrics, thread dumps/JFR và APM để theo dõi. Nếu ứng dụng có tracing tự động, tránh thêm hàng loạt manual spans/metrics trùng nhau. Đặt metric tags theo **dependency name, route mẫu, method, status/nhóm lỗi**, không dùng raw SKU, token, full URL query hoặc body nhạy cảm làm tag.

### 14.3. Phát hiện chặn event loop

- Thread dump cho thấy `reactor-http-nio-*` trong `Thread.sleep`, JDBC, lock wait hoặc file I/O trong thời gian dài.
- Log `IllegalStateException` với nội dung `block()/blockFirst()/blockLast() are blocking ...` chỉ ra việc dùng API blocking Reactor trên NonBlocking thread.
- Đo event-loop lag cho thấy độ trễ xử lý sự kiện tăng kể cả khi server gửi response nhanh.
- **BlockHound** có thể giúp phát hiện một số blocking calls ở thread đánh dấu non-blocking trong môi trường test; không phải mọi API/phiên bản JDK/Reactor đều được hỗ trợ như nhau, và nó không thay thế integration/load testing.
- `Schedulers.isInNonBlockingThread()` có thể dùng để **chẩn đoán** trong test, không phải thủ thuật để tùy ý bỏ qua quy tắc bằng cách chuyển mọi request sang thread khác.

**Đừng tắt cơ chế phát hiện blocking để làm exception biến mất.** Hãy tìm vị trí blocking thực sự và đổi sang API bất đồng bộ hoặc cách ly qua boundedElastic với quota rõ ràng.

## 15. Kiểm thử HTTP và kiểm thử việc chặn thread

Unit test thuần cho reactive service có thể dùng `StepVerifier` để kiểm tra tín hiệu `onNext`, `onComplete`, `onError` và cancellation **mà không gọi `block()` trong code sản xuất**. Với HTTP, dùng một mock server thực sự mở socket để mô phỏng response chậm, status lỗi và reset kết nối.

### 15.1. Ví dụ WebClient + MockWebServer + StepVerifier

Ví dụ dưới đây dùng MockWebServer kiểu **OkHttp 4.x** với package `okhttp3.mockwebserver`. Nếu dự án dùng MockWebServer của OkHttp 5.x, chọn artifact/package tương ứng:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class WebClientStockTest {
    record StockDto(String sku, int available) {}

    @Test
    void decodesStockWithoutBlockingServiceCode() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"sku\":\"SKU-42\",\"available\":7}"));
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<StockDto> result = client.get()
                    .uri("/api/stocks/{sku}", "SKU-42")
                    .retrieve()
                    .bodyToMono(StockDto.class);

            StepVerifier.create(result)
                    .assertNext(stock -> {
                        assertEquals("SKU-42", stock.sku());
                        assertEquals(7, stock.available());
                    })
                    .verifyComplete();

            assertEquals("/api/stocks/SKU-42",
                    server.takeRequest().getPath());
        } finally {
            server.shutdown();
        }
    }
}
~~~

`StepVerifier` được cung cấp bởi dependency `reactor-test`. Cần có Spring WebFlux, Jackson converter, JUnit 5 và MockWebServer tương thích trên classpath. Test này chứng minh HTTP/JSON mapping và luồng tín hiệu, **chưa chứng minh không có event-loop blocking trong mọi code path**. Bổ sung các ca lỗi, giám sát thread và thử nghiệm tải.

### 15.2. Kiểm thử Reactor cấm block trên NonBlocking scheduler

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingDetectionTest {
    @Test
    void blockOnParallelThreadIsRejected() {
        Mono<String> bad = Mono.fromCallable(
                () -> Mono.just("data").block())
                .subscribeOn(Schedulers.parallel());

        StepVerifier.create(bad)
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

Đây là một **negative test cố ý gọi sai** để người học nhìn thấy cơ chế bảo vệ. Không đưa mẫu này vào service thật. Nếu chạy trong môi trường test có scheduler tùy biến, cần đối chiếu xem thread được đánh dấu `NonBlocking` hay không.

### 15.3. Ma trận kiểm thử mạng và tải

| Ca thử | Cách mô phỏng | Kỳ vọng |
| --- | --- | --- |
| GET 200 JSON | Mock HTTP server trả DTO | `Mono<StockDto>` có đúng giá trị, complete |
| GET 204 | Response không có body | Empty được xử lý theo contract; không tạo DTO giả |
| HTTP 401/403 | Token/quyền sai | Phân loại đúng, không log Bearer token |
| HTTP 429/503 | Server trả lỗi tạm | Retry hữu hạn, backoff và deadline toàn chuỗi |
| DNS/TCP/TLS lỗi | Dùng server/proxy/TLS test | `WebClientRequestException` hoặc nguyên nhân phù hợp |
| Server chậm | Delay 2–5 giây | Timeout đúng ngân sách, không chiếm event loop bằng `block()` |
| Connect/pool bão hòa | Pool nhỏ, nhiều calls | Pending acquire có giới hạn, không tạo hàng chờ vô hạn |
| JDBC blocking trong `map` | Dependency test chờ 1 giây | Phát hiện lag; thay bằng reactive driver hoặc boundedElastic |
| boundedElastic đầy | Tạo tải blocking vượt quota | Thấy queue/rejection và cơ chế admission phù hợp |
| Client disconnect/cancel | Hủy subscription giữa call | Upstream được cancel/cleanup khi khả thi |
| POST mất response | Server commit rồi cắt socket | Không retry gây giao dịch trùng khi chưa xác định kết quả |
| Response cực lớn | Payload vượt giới hạn codec | Lỗi có kiểm soát; không giữ body vô hạn |
| NDJSON streaming | Server phát từng object chậm | Consumer xử lý từng object, không gom tất cả ngoài ý muốn |
| Event loop và callback CPU | Việc parse/encode nặng | Chẩn đoán lag, phân bổ scheduler nếu cần |

Để kiểm thử thời gian của toán tử Reactor, có thể dùng `StepVerifier.withVirtualTime(...)` khi nguồn và scheduler của chuỗi phù hợp với virtual time. Nhưng **virtual time không mô phỏng được TCP/TLS thật**; không dùng nó thay integration test cho timeout ở connection pool hoặc transport.

## 16. Anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `.block()` ngay trong WebFlux controller | Có thể ném IllegalStateException hoặc giữ worker | Trả `Mono`/`Flux` |
| `.block()` ở trong `map` | Chặn thread phát tín hiệu; có thể gây deadlock/starvation | Dùng `flatMap` với Publisher |
| `Mono.just(jdbcCall())` | JDBC chạy ngay trước scheduler | `Mono.fromCallable(...).subscribeOn(boundedElastic())` |
| JDBC sync trong `doOnNext` | Giữ thread I/O khi callback chạy trên event loop | Reactive DB/SDK hoặc boundedElastic với quota |
| Tự `subscribe()` trong controller rồi return | Tách errors/cancel và request lifecycle | Trả Publisher cho framework |
| Dùng `Schedulers.parallel()` cho blocking I/O | Reactor cấm API blocking, làm nghẽn pool CPU | boundedElastic cho legacy blocking |
| Bọc mọi operator bằng `publishOn(boundedElastic())` | Tăng context switches và che bottleneck | Chỉ cách ly phần thực sự blocking |
| `flatMap` hàng nghìn calls không giới hạn | Pending acquire, memory và upstream overload | Concurrency theo pipeline + global bulkhead |
| Tăng maxConnections tối đa khi thấy timeout | Có thể làm upstream 429/503 nhiều hơn | Đo pool/upstream trước, giới hạn admission |
| `retry()` không filter/backoff/deadline | Retry storm và kéo dài SLA | `retryWhen` có max attempts, backoff/jitter, deadline |
| `onErrorResume(error -> Mono.empty())` cho mọi lỗi | Biến 401/503 thành “không có dữ liệu” | Chỉ fallback khi contract cho phép |
| Dùng `bodyToMono(List.class)` với response rất lớn | Heap tăng, decoder vượt giới hạn | Phân trang hoặc streaming phù hợp |
| Ghi full URL/token/body vào reactive debug logs | Rò rỉ bí mật và tăng cardinality | Route mẫu, redact và structured tracing |
| Tự dispose shared event loops sau request | Các lời gọi khác mất tài nguyên | Quản lý lifecycle ở scope ứng dụng |
| Coi `timeout` là server rollback | Có thể lặp POST đã commit | Idempotency key/đối soát |

### Quy trình chẩn đoán khi p99 tăng mạnh

1. Kiểm tra lỗi `block()` và stack trace trên các thread `reactor-http-nio-*`.
2. Xem event-loop lag; xác định callback chứa JDBC, file I/O, `sleep`, lock wait hay CPU nặng.
3. Đo connection pool active/idle/pending, pending acquire timeout và tỉ lệ 429/503 của upstream.
4. Đo in-flight requests theo dependency, số inner subscriptions và batch/fan-out.
5. Xem `boundedElastic` có bị đầy hoặc queue quá lâu không; kiểm tra resource pool của JDBC/SDK.
6. Tách thời gian HTTP attempt, retry backoff, JSON decode và business processing.
7. Sửa ranh giới blocking hoặc quota; chạy lại load test cùng lưu lượng/latency upstream để xác minh.

**Chẩn đoán theo bằng chứng:** một exception `block()` chỉ ra ít nhất một lỗi; việc hết exception sau khi chuyển sang boundedElastic không chứng minh throughput, deadline hay backpressure đã đúng.

## 17. Bài thực hành: InventoryGateway chịu tải mà không chặn event loop

**Bối cảnh:** dịch vụ đặt hàng chạy Spring WebFlux; mỗi đơn cần gọi Inventory API và Pricing API. Một bước tra cứu khách hàng vẫn dùng JDBC truyền thống. Các upstream có thể chậm hoặc trả 429/503; khi mất kết nối sau POST giữ hàng, hệ thống không biết server đã commit hay chưa.

**Mục tiêu:** triển khai một luồng bất đồng bộ mà không gọi `block()` trong controller/pipeline, vẫn quản lý được dependency blocking, connection pool, timeout, retry, cancellation và kết quả nghiệp vụ.

### Yêu cầu triển khai

1. **Tạo WebClient dùng chung:** `inventoryClient`, `pricingClient` có base URL cố định, TLS kiểm tra đầy đủ; cấu hình connector và pool phù hợp từng upstream. Không gắn access token toàn cục vào một field mutable.
2. **Controller reactive:** trả `Mono<OrderCheckResult>` thay vì trả giá trị đã được `block()`. Không tự `subscribe()` trong controller.
3. **Hai API HTTP:** dùng `Mono.zip` nếu độc lập hoặc `flatMap` khi phụ thuộc; gắn URI query/path, `Accept`, Authorization và correlation ID đúng theo request.
4. **Legacy JDBC:** sử dụng `Mono.fromCallable(() -> blockingRepository...)` cùng `subscribeOn(Schedulers.boundedElastic())`, hoặc thay bằng reactive repository nếu có.
5. **Giới hạn concurrency:** kiểm soát số inner subscriptions trong batch; áp dụng thêm **bulkhead/quota dùng chung** cho Inventory API giữa mọi requests.
6. **Timeout:** phân biệt pending acquire, connect, HTTP response, `Mono.timeout` và deadline tổng thể qua retry; ghi rõ ngân sách dùng cho mỗi tầng.
7. **Retry:** chỉ retry các lỗi tạm thời được contract cho phép, có max attempts, backoff, jitter và giới hạn tổng thời gian. Với POST giữ hàng, giữ idempotency key hoặc đối soát.
8. **Response:** phân loại 2xx, 204, 4xx, 429/503, JSON sai, network timeout và cancellation. Không dùng `onErrorReturn` tạo “còn hàng = 0” cho lỗi chưa rõ nguyên nhân.
9. **Quan sát:** đo p95/p99 end-to-end, event-loop lag, pool pending, boundedElastic saturation, retry attempts và error categories; không log token hoặc body nhạy cảm.
10. **Kiểm thử:** dùng `StepVerifier` và mock HTTP server để mô phỏng nhiều response/lỗi; tạo một test cố ý đưa JDBC blocking vào `map` để chứng minh tác hại rồi sửa.

### Gợi ý kiến trúc

~~~mermaid
flowchart TD
    A["WebFlux OrderController"] --> B["OrderCheckService trả Mono"]
    B --> C["Inventory WebClient không chặn"]
    B --> D["Pricing WebClient không chặn"]
    B --> E["Mono.fromCallable legacy JDBC"]
    E --> F["boundedElastic có quota"]
    C --> G["Pool/timeout/metrics Inventory"]
    D --> H["Pool/timeout/metrics Pricing"]
    G --> I["Inventory API"]
    H --> J["Pricing API"]
    C --> K["zip/flatMap, validation, retry/deadline"]
    D --> K
    F --> K
    K --> L["Mono<OrderCheckResult> về Controller"]
~~~

Một đoạn code gợi ý:

~~~java
public Mono<OrderCheckResult> check(String sku, String customerId) {
    Mono<StockDto> stock = inventoryClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class);

    Mono<CustomerRecord> customer = Mono.fromCallable(
                    () -> blockingCustomerRepository.findById(customerId))
            .subscribeOn(Schedulers.boundedElastic());

    return Mono.zip(stock, customer)
            .map(pair -> validateAndCombine(
                    pair.getT1(), pair.getT2()))
            .timeout(Duration.ofSeconds(3));
}
~~~

Đoạn gợi ý chưa chứa Pricing API, retry, quota hoặc error mapping: người học phải tự hoàn thiện những phần đó. `validateAndCombine` phải là xử lý ngắn, không chặn, `OrderCheckResult` và `CustomerRecord` là các kiểu ứng dụng. **Deadline 3 giây** chỉ giới hạn chuỗi `Mono` ở vị trí hiện tại, không tự chặn request được sinh ra ngoài subscription hoặc database operation không hỗ trợ hủy.

### Bảng đo kết quả

| Kịch bản | Event-loop lag | Request in-flight | Pool pending | boundedElastic active/queued | p95 end-to-end | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| API trả trong 50 ms | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |
| API chậm 2 giây | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |
| JDBC blocking chạy sai trong `map` | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |
| JDBC chuyển sang boundedElastic | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |
| Pool bão hòa | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |
| HTTP 503 và retry | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |
| POST commit rồi mất response | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(đo)* | *(điền)* |

Đánh giá không chỉ bằng throughput. Một thiết kế có throughput cao nhưng queue vô hạn, p99 tăng, retry storm hoặc tạo reservation trùng **không phải** thiết kế tin cậy.

## 18. Câu hỏi tự kiểm tra

1. `Mono<StockDto>` có đồng nghĩa `StockDto` đã được tải xong chưa? Khi nào một WebClient request thông thường bắt đầu?
2. `Mono.block()` thực hiện những thao tác gì và điều gì xảy ra trên thread được đánh dấu `NonBlocking`?
3. Vì sao một method không gọi `block()` nhưng gọi JDBC trong `map` vẫn có thể làm nghẽn event loop?
4. Tại sao tên thread `reactor-http-nio-*` thường xuất hiện ở stack trace của vấn đề blocking?
5. `Mono.fromCallable(() -> blockingApi())` khác `Mono.just(blockingApi())` ở thời điểm thực thi ra sao?
6. `subscribeOn(boundedElastic())` khác `publishOn(boundedElastic())` ở ranh giới scheduling nào?
7. Chuyển toàn bộ pipeline sang boundedElastic có làm I/O JDBC trở thành non-blocking không?
8. Vì sao `Schedulers.parallel()` không phù hợp cho một lời gọi database đồng bộ?
9. `flatMap(this::callApi, 16)` có đảm bảo tổng số request của **mọi controller requests** tới API là 16 không?
10. Connection pool có giới hạn 40 connections đồng nghĩa mọi logical request sẽ được hoàn tất trong 40 slots không?
11. Khác nhau giữa `pendingAcquireTimeout`, TCP connect timeout, Reactor Netty `responseTimeout` và `Mono.timeout` là gì?
12. Nếu `timeout` được đặt **trước** `retryWhen`, mỗi attempt có thể có ngân sách riêng không? Làm sao thêm deadline tổng?
13. Khi dùng `Mono.zip` mà một nguồn hoàn tất rỗng, có thể mặc định nhận một pair chứa `null` không?
14. Vì sao `subscribe()` thủ công trong controller dễ tách rời lỗi/cancellation khỏi HTTP response?
15. Nếu response trả HTTP 200 nhưng JSON hỏng, metric HTTP latency và outcome nghiệp vụ có thể khác nhau thế nào?
16. Khi caller cancel POST sau lúc server đã ghi dữ liệu, có thể khẳng định server rollback không?
17. Tại sao giới hạn `maxInMemorySize` không thay thế chính sách streaming/giới hạn tổng bytes của mọi loại body?
18. Reactor Context giải quyết khó khăn nào của ThreadLocal khi pipeline chuyển scheduler?
19. Kiểm thử bằng StepVerifier có chứng minh được socket reuse/TLS handshake thật không? Cần thêm loại test nào?
20. Nếu loại bỏ mọi `block()` mà event-loop lag vẫn tăng, ba nhóm nguyên nhân nào cần đo tiếp?

## 19. Tài liệu tham khảo chính thức

- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): API reactive, connectors và mô hình HTTP request/response.
- [Spring Framework — Synchronous Use](https://docs.spring.io/spring-framework/reference/6.2/web/webflux-webclient/client-synchronous.html): `block()` ở ranh giới đồng bộ và việc ghép nhiều calls trước khi chờ.
- [Spring Framework — WebFlux Threading Model](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html): event-loop threads, Reactor Netty và client/server chia sẻ resources.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring/reference/7.0/web/webflux-webclient/client-builder.html): `ClientHttpConnector`, custom Reactor Netty transport và quản lý resources theo context.
- [Project Reactor — Threading and Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html): `parallel`, `single`, `boundedElastic` và hành vi cấm blocking trên NonBlocking threads.
- [Project Reactor — How Do I Wrap a Synchronous, Blocking Call?](https://projectreactor.io/docs/core/release/reference/faq.html): `fromCallable(...)` và `subscribeOn(Schedulers.boundedElastic())`.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pool, pending acquire, response timeout và các cấu hình transport.

**Kết luận:** WebClient cung cấp **khả năng** gọi HTTP không chặn, nhưng hiệu quả phụ thuộc vào **toàn bộ reactive pipeline**. `block()` trên event loop có thể bị Reactor từ chối; các API blocking khác có thể âm thầm giữ thread mà không báo lỗi. Hãy giữ việc gọi HTTP ở dạng `Mono`/`Flux`, ghép bằng `flatMap`/`zip`, chỉ cách ly nguồn blocking không thể tránh bằng boundedElastic có giới hạn, và kiểm soát connection pool, retry, timeout, deadline, backpressure cùng quan sát. Mục tiêu cuối cùng không chỉ là tránh exception, mà là duy trì độ trễ và tính đúng đắn khi upstream chậm hoặc mạng bất thường.
