# flatMap, concatMap và giới hạn concurrency trong Reactor

Một ứng dụng cần đồng bộ tồn kho cho 10.000 sản phẩm qua HTTP. Nếu gọi tuần tự từng sản phẩm, thời gian chạy có thể rất dài; nếu khởi tạo đồng thời cả 10.000 request, connection pool, bộ nhớ và upstream có thể bị quá tải. Với **Project Reactor**, hai toán tử rất thường gặp là **flatMap** và **concatMap**, nhưng chúng có ngữ nghĩa khác nhau về **số inner publishers đang hoạt động, thứ tự kết quả và backpressure**. Chọn sai toán tử hoặc quên tham số concurrency có thể biến một tích hợp nhỏ thành hàng nghìn HTTP attempts đang chờ kết nối.

Bài học thuộc chương **Đồng thời và tải** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo mục tiêu module, chúng ta thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Trọng tâm lần này là **flatMap, concatMap và giới hạn concurrency trong Reactor**, đặc biệt khi chúng điều phối **Spring WebClient**.

Sau bài học, bạn có thể:

1. Giải thích **Publisher, Subscriber, subscribe, demand** và vì sao một WebClient Mono thường chỉ bắt đầu network request khi được subscribe.
2. Phân biệt **map**, **flatMap**, **concatMap**, **flatMapSequential** và khi nào thứ tự kết quả là yêu cầu nghiệp vụ.
3. Sử dụng **flatMap(mapper, concurrency)** để giới hạn số inner publishers đồng thời trong một pipeline.
4. Hiểu **prefetch, backpressure, buffering** và vì sao concurrency không phải requests/giây, socket count hay giới hạn RAM.
5. Phối hợp Reactor operators với **WebClient connection pool**, HTTP/1.1, HTTP/2, rate limiter và bulkhead.
6. Đặt timeout/retry/cancellation an toàn, không tạo retry storm hoặc lặp tác dụng phụ của POST.
7. Xử lý lỗi của từng phần tử mà không làm mất phân loại HTTP status và lỗi mạng.
8. Viết JUnit/Reactor Test và integration test qua socket để chứng minh concurrency, output ordering, request count và cleanup.

> **Phạm vi phiên bản:** Các ví dụ dùng Java 17+, Reactor Core 3.5/3.6 và Spring Framework 6.x với WebClient/Reactor Netty. Các overload, mặc định prefetch/concurrency và metric cụ thể có thể khác giữa phiên bản; hãy đối chiếu JavaDoc của dependency thực tế. Những giới hạn 4, 8, 16 trong ví dụ chỉ để minh họa, không phải khuyến cáo cấu hình production.

## 1. Reactor điều phối publishers, không tự tạo “một thread cho mỗi request”

**Flux** phát từ 0 đến nhiều phần tử, còn **Mono** phát 0 hoặc 1 phần tử. Một pipeline được khai báo bằng các toán tử Reactor thường là **lazy**: chưa thực hiện công việc đáng kể cho tới khi có subscriber, ngoại trừ những side effects vô tình được chạy lúc xây pipeline.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> numbers = Flux.just(1, 2, 3);
Flux<Integer> doubled = numbers.map(n -> n * 2);

Mono<String> product = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(String.class);

// Khai báo publisher không đồng nghĩa đã gửi HTTP request.
// Khi một subscriber subscribe, pipeline mới được kích hoạt.
~~~

Trong Spring WebClient, một **Mono** biểu diễn HTTP exchange thường là **cold publisher**: mỗi lần subscribe có thể dẫn đến một HTTP request mới. Nếu một Mono được subscribe hai lần mà không có cơ chế chia sẻ/cache có chủ đích, đừng mặc định chỉ có một HTTP attempt.

### 1.1. map khác flatMap

~~~java
Flux<String> ids = Flux.just("A", "B", "C");

Flux<Mono<ProductDto>> nested = ids.map(id ->
        webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class));

Flux<ProductDto> flattened = ids.flatMap(id ->
        webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class));
~~~

**map** chuyển mỗi ID thành một **Mono<ProductDto>**, nên kết quả là **Flux<Mono<ProductDto>>**. Nó chưa subscribe vào từng Mono bên trong. **flatMap** nhận một mapper trả Publisher, subscribe vào inner publishers, hợp nhất tín hiệu kết quả và tạo **Flux<ProductDto>**.

Khi mapper trả **Mono** từ WebClient, mỗi inner subscription thường tương ứng một logical HTTP request. Khi mapper trả **Flux** streaming, một inner subscription có thể tồn tại rất lâu và phát hàng nghìn phần tử. Vì thế cần xác định **concurrency được đếm theo inner publishers**, không phải theo từng phần tử output.

### 1.2. Không đồng nhất concurrency với parallelism

Các khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Concurrency** | Nhiều tác vụ tồn tại/đang tiến triển trong cùng khoảng thời gian. | Tám HTTP exchanges đang đợi I/O. |
| **Parallelism** | Nhiều tác vụ thực sự chạy trên nhiều tài nguyên CPU cùng lúc. | Giải mã nhiều phần dữ liệu CPU-bound trên nhiều threads. |
| **Non-blocking I/O** | Thread không phải chờ bị chặn cho mỗi thao tác mạng. | Reactor Netty xử lý nhiều kết nối qua event loops. |
| **Backpressure** | Subscriber truyền nhu cầu (demand) tới upstream để giới hạn tín hiệu nhận. | Downstream request một lượng phần tử có kiểm soát. |
| **Rate limiting** | Giới hạn request được phép bắt đầu theo thời gian. | API key tối đa 100 requests/giây. |
| **Connection pooling** | Quản lý/tái sử dụng các socket/HTTP connections. | Pool tối đa 32 TCP connections theo remote endpoint. |

**flatMap(concurrency=8)** không tạo tám threads. Với WebClient/Reactor Netty, nhiều request có thể chia sẻ một nhóm event-loop threads. Ngược lại, **parallel()** và scheduler dành cho tác vụ CPU-bound có mục tiêu khác và không thay cho giới hạn HTTP request concurrency.

### 1.3. Một source và nhiều inner subscriptions

~~~mermaid
flowchart TD
    A["Flux ID: A, B, C, D"] --> B["flatMap mapper"]
    B --> C["Mono GET A"]
    B --> D["Mono GET B"]
    B --> E["Mono GET C"]
    C --> F["Merge các kết quả đã hoàn tất"]
    D --> F
    E --> F
    F --> G["Flux ProductDto"]
~~~

Hình vẽ chỉ thể hiện ý tưởng; nếu đặt **concurrency=2**, tại một thời điểm flatMap chỉ duy trì tối đa hai inner subscriptions từ mapper này. Khi một inner hoàn tất, operator có thể subscribe vào inner tiếp theo. Mức đồng thời thực tế còn phụ thuộc việc source có dữ liệu, downstream demand và thời gian hoàn thành của từng publisher.

## 2. flatMap: eager subscription và kết quả có thể đảo thứ tự

Một overload quan trọng là:

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> fetchProduct(id),
        8);
~~~

Ở đây:

- **ids** là một Flux<String> do ứng dụng cung cấp.
- **fetchProduct(id)** trả **Mono<ProductDto>** (ví dụ WebClient GET).
- **8** là mức **concurrency tối đa của các inner publishers đang subscribe** trong operator này.
- Khi một Mono kết thúc, flatMap có thể bắt đầu Mono tiếp theo mà không chờ các Mono khác.
- **Kết quả phát ra theo lúc inner publishers hoàn thành**, không nhất thiết theo thứ tự IDs đầu vào.

### 2.1. Cùng một tập ID, thứ tự hoàn thành có thể khác

Giả sử:

~~~text
Input IDs: A, B, C

Server latencies:
  A: 300 ms
  B:  50 ms
  C: 120 ms

flatMap(..., 3):
  time 0ms: subscribe A, B, C
  time 50ms:  emit B
  time 120ms: emit C
  time 300ms: emit A

Output theo hoàn thành: B, C, A
~~~

Đây là hành vi hợp lệ. Nếu nghiệp vụ chỉ cần tập ProductDto để tổng hợp sau đó, đảo thứ tự có thể không ảnh hưởng. Nếu dữ liệu phải áp dụng theo trình tự, ví dụ **event cập nhật version 1 → 2 → 3**, flatMap không bảo đảm thứ tự và có thể gây ghi đè trạng thái mới bằng dữ liệu cũ.

### 2.2. Ví dụ WebClient có giới hạn rõ

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

public final class CatalogBatchClient {
    private final WebClient client;

    public CatalogBatchClient(WebClient client) {
        this.client = client;
    }

    public Flux<ProductDto> fetchMany(Flux<String> ids) {
        return ids.flatMap(
                id -> client.get()
                        .uri("/v1/products/{id}", id)
                        .retrieve()
                        .bodyToMono(ProductDto.class)
                        .timeout(Duration.ofSeconds(3)),
                8);
    }
}
~~~

**ProductDto** là DTO nghiệp vụ của ứng dụng. Ví dụ này khởi tạo tối đa tám **inner subscriptions cùng lúc trong một lần subscribe vào fetchMany**. Nó **không giới hạn toàn bộ các request ở những pipelines khác** dùng chung WebClient.

Nếu hệ thống gọi **fetchMany** đồng thời từ 20 workflows, mỗi pipeline đặt concurrency=8, tổng HTTP operations có thể gần **20 × 8 = 160**. Muốn giới hạn chung cho toàn ứng dụng/upstream phải có **bulkhead/semaphore hoặc admission control dùng chung**, bên cạnh cấu hình operator.

### 2.3. Chọn concurrency theo từng loại request

| Loại operation | Concurrency có thể cân nhắc | Ràng buộc phải đo |
| --- | --- | --- |
| GET metadata JSON nhỏ | Có thể cao hơn, với pool/quota phù hợp. | P95/P99 latency, rate limit, decode memory. |
| GET tệp lớn/streaming | Thường cần giới hạn riêng thấp hơn. | Socket/stream age, băng thông, disk, memory. |
| POST thanh toán | Concurrency phải căn cứ quota/giao dịch. | Idempotency, serialization theo entity, timeout/unknown result. |
| Event updates theo cùng entity | Có thể dùng concatMap theo key. | Thứ tự và tính nhất quán của phiên bản. |
| Nhiều entity độc lập | Có thể xử lý song song theo groups. | Không làm hỏng thứ tự trong từng entity. |

Không suy rằng **concurrency càng lớn thì throughput càng cao**. Khi server đạt giới hạn, thêm requests chỉ làm tăng pending queue, latency, 429/503 và retry.

### 2.4. Nếu inner Flux không kết thúc

~~~java
Flux<EventDto> events = tenantIds.flatMap(
        tenantId -> streamEventsFromTenant(tenantId),
        4);
~~~

Nếu mỗi **streamEventsFromTenant** là SSE stream vô hạn, bốn inner publishers đầu tiên có thể giữ cả bốn slots mãi. Các tenant còn lại **không bao giờ được subscribe** trừ khi một stream kết thúc/hủy. Đây không phải lỗi Reactor: operator thực hiện đúng giới hạn concurrency đã yêu cầu.

Giải pháp có thể là **phân vùng streams, quản lý subscriptions riêng, giới hạn thời gian hoặc topology streaming khác**, thay vì tăng concurrency vô hạn. Một stream vô hạn cũng không nên bị đưa vào **collectList()**, vì nó không hoàn tất và có thể tích lũy dữ liệu.

## 3. concatMap: tuần tự từng inner Publisher và giữ thứ tự output

**concatMap** subscribe vào inner Publisher tiếp theo **chỉ sau khi inner hiện tại hoàn tất**, vì vậy phù hợp khi cần thực thi và phát kết quả theo thứ tự nguồn.

~~~java
Flux<ProductDto> products = ids.concatMap(
        id -> fetchProduct(id));
~~~

So với flatMap:

~~~text
Input IDs: A, B, C
Latencies: A=300ms; B=50ms; C=120ms

concatMap:
  0–300ms:    request A
  300–350ms:  request B
  350–470ms:  request C
Output: A, B, C
~~~

### 3.1. “Tuần tự” theo phạm vi inner subscription

concatMap bảo đảm:

1. Với cùng một subscription đến operator, không subscribe vào inner tiếp theo trước khi inner trước kết thúc theo semantics concatMap.
2. Kết quả được phát theo thứ tự inner publishers tương ứng với source.
3. Nếu một inner Flux phát nhiều phần tử, các phần tử của nó được phát trước khi chuyển sang inner tiếp theo.

**Không** bảo đảm rằng các downstream khác trong ứng dụng cũng tuần tự, hay hai subscriptions riêng vào cùng một pipeline không chạy đồng thời. Nếu có nhiều instances cùng xử lý một entity, concatMap trong một JVM **không phải distributed lock**.

### 3.2. Ví dụ cập nhật theo đúng thứ tự phiên bản

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<UpdateResult> results = changes
        .concatMap(change -> webClient.put()
                .uri("/v1/documents/{id}", change.documentId())
                .bodyValue(change)
                .retrieve()
                .bodyToMono(UpdateResult.class));
~~~

Ở đây **changes** là Flux của những cập nhật theo thứ tự cần gửi, **change.documentId()** là giá trị trong record/class domain. concatMap giúp **không bắt đầu request PUT tiếp theo trước khi request trước hoàn tất trong pipeline này**. Tuy nhiên:

- Không tự biến request ghi thành transaction exactly-once.
- Một timeout sau khi gửi không chứng minh server chưa ghi.
- Nếu source có cập nhật nhiều document độc lập, tuần tự toàn bộ stream có thể quá chậm.
- Cần thêm ETag/If-Match, idempotency hoặc version checks khi contract yêu cầu.

### 3.3. concatMap và head-of-line blocking

Nếu request A mất 30 giây, B và C phải chờ dù B/C có thể phản hồi trong vài mili giây. Đây là **head-of-line blocking** ở tầng ứng dụng. Đặt per-attempt timeout/overall deadline, phân loại failure và cân nhắc **nhóm dữ liệu theo key** để giữ thứ tự cần thiết mà không chặn mọi entity độc lập.

Với một inner stream vô hạn, concatMap sẽ không subscribe vào các inner sau. Với pipeline có yêu cầu thứ tự, cần nêu rõ **điều kiện kết thúc của từng inner**.

### 3.4. concatMap không có concurrency > 1 theo cùng mô hình

Không có ý nghĩa cấu hình **concatMap(concurrency=8)** giống flatMap, vì mục tiêu concatMap là chỉ subscribe một inner ở một thời điểm để giữ thứ tự và thực thi tuần tự. Một số overload concatMap cho phép cấu hình **prefetch** hoặc chế độ delay error; **prefetch không phải concurrency**. Nếu cần chạy đồng thời nhưng phát theo thứ tự nguồn, hãy xem **flatMapSequential**.

## 4. So sánh map, flatMap, concatMap, flatMapSequential và switchMap

| Operator | Mapper trả gì? | Inner đồng thời | Thứ tự output | Thích hợp |
| --- | --- | --- | --- | --- |
| **map** | Giá trị thường, không auto-subscribe Publisher. | Không phải merge inner. | Theo thứ tự source. | Biến đổi DTO đồng bộ, thuần hàm. |
| **flatMap** | Publisher. | Nhiều, có thể giới hạn bằng concurrency. | Theo lúc inner phát, có thể đảo. | GET độc lập, fan-out HTTP. |
| **concatMap** | Publisher. | Theo thứ tự, từng inner lần lượt. | Giữ đúng thứ tự. | Cập nhật có thứ tự, side-effect tuần tự. |
| **flatMapSequential** | Publisher. | Có thể nhiều inner đồng thời. | Giữ thứ tự nguồn khi phát output. | Cần throughput cao hơn concatMap nhưng output phải có thứ tự. |
| **switchMap** | Publisher. | Chuyển sang inner mới và hủy inner cũ. | Ưu tiên source mới nhất. | Gợi ý tìm kiếm khi người dùng thay đổi input liên tục. |

### 4.1. flatMapSequential: start song song, emit tuần tự

~~~java
Flux<ProductDto> ordered = ids.flatMapSequential(
        id -> fetchProduct(id),
        8);
~~~

**flatMapSequential** có thể subscribe nhiều inners giống flatMap, nhưng **buffer kết quả của các inner hoàn tất sớm** để phát theo thứ tự tương ứng với source. Nếu A chậm mà B/C đã nhanh xong, B/C có thể bị giữ lại tới khi A được phát.

Điều đó mang lại một trade-off:

- Nhiều HTTP operations có thể chạy đồng thời.
- Output giữ thứ tự nguồn.
- **Bộ nhớ buffering và latency của các kết quả hoàn tất sau** có thể tăng.
- Với inner Flux dài/vô hạn ở vị trí đầu, những kết quả sau có thể bị giữ rất lâu.

Vì vậy, **flatMapSequential không phải “flatMap nhanh mà không mất gì”**. Nó đổi chi phí bộ nhớ/độ trễ lấy tính thứ tự.

### 4.2. switchMap hủy công việc cũ, không áp cho mọi API

Một input tìm kiếm thay đổi A → AB → ABC có thể dùng **switchMap** để không tiếp tục xử lý kết quả cũ. Tuy nhiên, **cancellation không đảm bảo upstream chưa nhận request hoặc chưa xử lý side effect**. Không dùng switchMap để “tự động hủy” các POST thanh toán hoặc tạo đơn hàng mà thiếu hợp đồng nghiệp vụ.

### 4.3. Khi nào chọn operator nào?

~~~mermaid
flowchart TD
    A["Có nhiều phần tử cần gọi HTTP?"] --> B{"Có phải thực hiện theo đúng thứ tự?"}
    B -->|"Không"| C["flatMap với concurrency hữu hạn"]
    B -->|"Có"| D{"Có thể gọi song song nhưng chỉ cần emit đúng thứ tự?"}
    D -->|"Có"| E["flatMapSequential, chú ý buffering"]
    D -->|"Không"| F["concatMap tuần tự"]
    A --> G{"Chỉ biến đổi dữ liệu thuần, không trả Publisher?"}
    G -->|"Có"| H["map"]
~~~

Chọn operator theo **contract nghiệp vụ, dữ liệu, response size và upstream capacity**. Không dựa vào việc flatMap có vẻ “nhanh hơn” trong một micro-benchmark đơn giản.

## 5. Giới hạn concurrency trong flatMap thực sự giới hạn gì?

Ví dụ:

~~~java
Flux<ProductDto> result = Flux.fromIterable(productIds)
        .flatMap(id -> fetchProduct(id), 8);
~~~

**8** nghĩa là flatMap duy trì tối đa tám inner publishers được subscribe cùng lúc cho **subscription đó**. Khi mapper trả WebClient **Mono<ProductDto>** lạnh, đây thường là cách giới hạn số logical HTTP operations đang in-flight trong **một pipeline**.

Nhưng đây **không phải**:

- Giới hạn **toàn JVM** nếu có nhiều pipelines cùng chạy.
- Giới hạn **toàn cluster** khi có nhiều instances.
- Giới hạn số **HTTP requests/giây** hoặc quota API key.
- Giới hạn số **TCP connections** của Reactor Netty.
- Giới hạn số **bytes đang buffer** trong codecs/Flux.
- Bảo đảm **chính xác tám network requests tại mọi thời điểm**; một phần tử có thể trả Mono.empty hoặc cache hit.
- Bảo đảm một inner subscription chỉ tạo một network attempt nếu có retry, redirect hoặc filter.

### 5.1. Thời điểm một slot concurrency được trả lại

Giả sử mapper trả **Mono<ProductDto>** và một request đã nhận HTTP status 200. Inner vẫn có thể đang bận đọc/giải mã body; slot concurrency chỉ được thay thế khi publisher kết thúc (hoặc bị hủy theo đường thực thi). Nếu một inner **Flux** đang streaming liên tục, slot có thể bị giữ lâu.

Nên kết hợp:

- **Timeout tổng/per-attempt** cho requests không tiến triển.
- **Body consumption/cancellation** đúng cách.
- **Bulkhead chung** để giới hạn concurrency qua nhiều pipelines.
- **Connection pool** và giới hạn pending acquire phù hợp.

### 5.2. maxConcurrency và maxConnections thuộc hai tầng khác nhau

~~~text
flatMap(..., concurrency=8)
  -> Có tối đa 8 inner HTTP operations in-flight trong pipeline.

ConnectionProvider.maxConnections(4)
  -> Có giới hạn connection vật lý theo remote endpoint/pool.

Result:
  Có thể 4 requests được phục vụ, 4 requests chờ pool
  trong mô hình HTTP/1.1 đơn giản.
~~~

Với **HTTP/2**, nhiều streams có thể dùng một TCP connection, nên con số 4 connections không tương đương 4 requests. Bất kể protocol, **pending acquisition timeout** là lỗi local resource contention, không phải upstream trả HTTP 503.

### 5.3. Một phép toán nhân dễ bị quên

~~~text
Số server instances:                  6
Các batch pipelines mỗi instance:    5
flatMap concurrency mỗi pipeline:    8

Upper bound inner subscriptions (đơn giản):
  6 × 5 × 8 = 240
~~~

Đây không phải công thức tổng socket hoặc request/giây. Nhưng nó cho thấy tại sao chỉ đặt **flatMap(..., 8)** không đủ làm chính sách global. Nếu upstream chỉ chịu 50 concurrent operations, cần **admission control toàn cụm** hoặc phân bổ quota phù hợp với scale.

## 6. Backpressure và prefetch: hai tham số khác nhau

Theo **Reactive Streams**, Subscriber truyền tín hiệu **request(n)** để biểu thị nhu cầu nhận phần tử. Reactor sử dụng nhu cầu này để điều phối luồng dữ liệu, nhưng một toán tử như flatMap còn cần duy trì nhiều inner publishers và có thể **prefetch** dữ liệu nhằm giữ throughput.

### 6.1. flatMap(mapper, concurrency, prefetch)

~~~java
Flux<InventoryEvent> events = ids.flatMap(
        id -> fetchInventoryEvents(id),
        4,
        16);
~~~

Trong ví dụ:

- **concurrency = 4** giới hạn tối đa bốn inner subscriptions đang hoạt động trong operator.
- **prefetch = 16** định lượng nhu cầu ban đầu hướng tới **mỗi inner Publisher**, với chiến lược bổ sung demand của Reactor.
- Prefetch **không phải số HTTP requests/giây**, số TCP connections hoặc một giới hạn heap toàn bộ pipeline.
- Khi mapper trả **Mono** chỉ phát tối đa một phần tử, prefetch có ý nghĩa nhỏ hơn trường hợp inner **Flux** có nhiều phần tử.
- Mặc định prefetch/concurrency của một số overload có thể thay đổi theo Reactor version; đặt rõ giá trị khi cần kiểm soát.

Outer source cũng có thể được yêu cầu trước một số phần tử để flatMap duy trì đủ inner subscriptions. Điều này không chứng minh mọi phần tử đang chờ đã được phát thành HTTP requests: **lấy ID từ source** và **subscribe vào WebClient Mono** là hai sự kiện khác nhau.

### 6.2. Hình dung các hàng đợi trung gian

~~~mermaid
flowchart LR
    A["Outer Flux: product IDs"] --> B["flatMap concurrency=4"]
    B --> C["Inner Flux A"]
    B --> D["Inner Flux B"]
    B --> E["Inner Flux C"]
    B --> F["Inner Flux D"]
    C --> G["Merge queues / downstream demand"]
    D --> G
    E --> G
    F --> G
    G --> H["Downstream subscriber"]
~~~

Nếu downstream chậm hơn producers, dữ liệu có thể nằm trong các buffers/queues ở tầng operator, codec hoặc transport. Một lượng item nhỏ không nhất thiết chiếm ít bộ nhớ khi từng item là JSON lớn hoặc DataBuffer.

### 6.3. Ước lượng chi phí buffering

Một ước tính mang tính trực giác:

\[
\text{buffered payload} \approx
\text{số inner đang hoạt động}
\times \text{prefetch mỗi inner}
\times \text{kích thước item trung bình}
\]

Ví dụ bốn inner streams, prefetch 16 và item 256 KiB cho khoảng **4 × 16 × 256 KiB = 16 MiB** payload. Đây không phải trần bộ nhớ của Reactor: chưa tính object overhead, Netty buffers, decoder, các queues khác hoặc những item đang xử lý. Nếu response thỉnh thoảng đạt nhiều MiB/item, memory pressure còn tăng mạnh.

### 6.4. concatMap có thể prefetch source mà vẫn tuần tự HTTP

**concatMap** giữ một inner active tại một thời điểm, nhưng có thể prefetch các outer items theo overload/phiên bản. Việc có một số ID được đệm sẵn **không có nghĩa tất cả các inner WebClient Mono đã được subscribe**.

Nếu source là stream vô hạn hoặc data item rất lớn, cần đo memory của cả outer source. ConcatMap tránh phát nhiều HTTP requests đồng thời trong **một subscription**, chứ không tự làm một source không giới hạn trở nên an toàn.

### 6.5. Không chữa throughput chậm bằng buffer vô hạn

~~~java
Flux<InventoryEvent> events = source
        .onBackpressureBuffer()
        .flatMap(event -> sendToPartner(event), 8);
~~~

Đây là một **anti-pattern** nếu producer tạo event nhanh hơn downstream HTTP capacity. Buffer có thể giữ rất nhiều event, tăng heap/GC và khiến caller xử lý công việc đã quá hạn. Cần cân nhắc:

1. Nguồn có backpressure tự nhiên.
2. Bounded buffering và overflow policy theo hợp đồng.
3. Durable queue nếu yêu cầu **không mất sự kiện** và sống qua restart.
4. Rate limiter và concurrency limit theo upstream quota.
5. Drop/latest chỉ với dữ liệu có thể mất mà nghiệp vụ cho phép.

Không áp **onBackpressureDrop** cho payment hoặc event cần đảm bảo đầy đủ chỉ vì muốn hạn chế bộ nhớ. Khi không được mất dữ liệu, dùng lưu trữ bền vững cùng checkpoint/replay.

### 6.6. limitRate khác giới hạn requests/giây

Reactor **limitRate(n)** thay đổi cách chia nhu cầu (demand) tới upstream, không tự đếm requests/giây bằng đồng hồ. Dù limitRate=10, pipeline vẫn có thể gửi hàng trăm HTTP requests/giây khi downstream nhanh. Nếu API key có quota 100 requests/giây, cần **rate limiter** thực sự.

Tương tự, **delayElements** là toán tử trì hoãn phát phần tử, không tự phân phối quota giữa nhiều JVM instances hay tôn trọng Retry-After từ HTTP 429.

## 7. Phối hợp flatMap concurrency với WebClient connection pool

Khi WebClient dùng Reactor Netty, **ConnectionProvider** quản lý socket và hàng chờ xin connection. Ví dụ:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class CatalogHttpConfig {

    @Bean(name = "catalogConnectionProvider", destroyMethod = "dispose")
    ConnectionProvider catalogConnectionProvider() {
        return ConnectionProvider.builder("catalog-http")
                .maxConnections(16)
                .pendingAcquireMaxCount(32)
                .pendingAcquireTimeout(Duration.ofMillis(500))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();
    }

    @Bean
    WebClient catalogWebClient(
            @org.springframework.beans.factory.annotation.Qualifier(
                    "catalogConnectionProvider")
            ConnectionProvider provider) {

        HttpClient transport = HttpClient.create(provider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
                .baseUrl("https://api.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();
    }
}
~~~

Các giá trị **16 connections / 32 pending / 500 ms** chỉ là ví dụ, không được sao chép mặc định vào production.

| Tầng | Cấu hình ví dụ | Trách nhiệm |
| --- | --- | --- |
| flatMap | concurrency=8 | Giới hạn inner subscriptions trong một pipeline. |
| ConnectionProvider | maxConnections=16 | Giới hạn số connection theo pool/remote endpoint. |
| ConnectionProvider | pendingAcquireMaxCount=32 | Giới hạn yêu cầu đang chờ connection. |
| ConnectionProvider | pendingAcquireTimeout=500ms | Thời gian chờ cấp connection tối đa. |
| HttpClient | responseTimeout=5s | Bảo vệ đọc response ở transport, không thay deadline tổng. |

Nếu có 50 pipelines cùng flatMap(...,8), pool 16 connections vẫn có thể saturated. Pending acquisition timeout là **lỗi local capacity**, không phải upstream trả HTTP 503. Hãy đặt **bulkhead dùng chung** hoặc admission controller theo upstream nếu cần giới hạn chung.

### 7.1. HTTP/2 thay đổi quan hệ số request và số connection

Với HTTP/2, nhiều streams có thể đi qua một TCP/TLS connection. Do đó, **maxConnections=4 không bảo đảm chỉ có bốn HTTP requests đồng thời**. Đồng thời upstream còn có quota theo API key và stream limits.

Đo **in-flight HTTP operations, number of attempts, active connections, pending acquisition và protocol thực tế**. Một proxy có thể nhận HTTP/2 từ client nhưng gọi HTTP/1.1 tới server ở hop tiếp theo.

### 7.2. Response body ảnh hưởng thời gian giữ slot

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> client.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class),
        8);
~~~

Inner Mono thường chỉ hoàn tất sau khi body được đọc/giải mã, không phải khi status 200 vừa xuất hiện. Nếu một inner tải file lớn hoặc streaming vô hạn, nó giữ slot concurrency lâu hơn. Với low-level response APIs, phải consume/cleanup body theo contract; không giữ **ClientResponse/DataBuffer** ngoài vòng đời hợp lệ.

### 7.3. Codec buffer limit không giới hạn toàn streaming memory

~~~java
WebClient client = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
~~~

**maxInMemorySize** giới hạn các thao tác codec cần đệm nội dung theo contract, **không phải số byte tối đa của mọi Flux streaming**. Với file lớn, giới hạn số concurrent downloads, số bytes/đĩa, body progress timeout và lifecycle DataBuffer.

## 8. Xử lý lỗi trong flatMap: fail-fast và kết quả từng phần tử

Pipeline này mặc định có thể fail-fast khi một inner Publisher phát onError:

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> fetchProduct(id),
        8);
~~~

Một HTTP 404, 429, 503 hoặc lỗi đọc body của một ID có thể làm **cả Flux phát lỗi**, dẫn tới cancellation của các inner khác. Một số inner đã gửi HTTP bytes trước khi bị cancel; upstream có thể vẫn xử lý chúng. Vì vậy, **flatMap không phải một transaction atomic**.

### 8.1. Chọn semantics lỗi theo contract

| Yêu cầu nghiệp vụ | Cách xử lý có thể phù hợp | Cần thận trọng |
| --- | --- | --- |
| Mọi ID đều phải thành công. | Fail-fast, truyền lỗi đúng loại. | Một số kết quả đã được phát trước lỗi. |
| Một 404 là không tìm thấy, batch vẫn chạy. | Ánh xạ riêng HTTP 404 thành domain not-found. | Không nuốt 401/403/503 cùng lúc. |
| Trả success/error riêng cho mỗi ID. | Inner trả một **Result** chứa status/errorKind. | Có thể cần audit, giới hạn memory khi gom kết quả. |
| Muốn các inner khác hoàn tất rồi mới phát lỗi. | Xem **flatMapDelayError** theo Reactor version. | Không miễn trách nhiệm timeout/cleanup/buffering. |
| Side effects phải đúng thứ tự. | concatMap và contract idempotency. | Head-of-line blocking khi một inner chậm. |

### 8.2. Anti-pattern: nuốt mọi lỗi thành Mono.empty

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id)
                .onErrorResume(error -> Mono.empty()),
        8);
~~~

Đoạn này làm mất mọi lỗi, kể cả **401, 403, 429, 503, certificate failure và malformed JSON**. Consumer có thể coi batch thành công dù thiếu một số records. Không sử dụng chỉ để làm cho test “không đỏ”.

### 8.3. Ánh xạ riêng HTTP 404

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClientResponseException;

record ProductLookup(String id, ProductDto product, String errorKind) {
    static ProductLookup success(String id, ProductDto product) {
        return new ProductLookup(id, product, null);
    }
    static ProductLookup notFound(String id) {
        return new ProductLookup(id, null, "NOT_FOUND");
    }
}

Flux<ProductLookup> lookups = ids.flatMap(
        id -> fetchProduct(id)
                .map(dto -> ProductLookup.success(id, dto))
                .onErrorResume(WebClientResponseException.NotFound.class,
                        ex -> Mono.just(ProductLookup.notFound(id))),
        8);
~~~

**Chỉ 404 được chuyển thành not-found**. Nếu client nền đã cấu hình defaultStatusHandler ánh xạ 404 sang exception khác, phải bắt đúng loại custom exception. Lỗi 503 và transport vẫn đi lên caller để được xử lý theo policy, không biến thành giá trị rỗng.

### 8.4. Result per item có giá trị hơn một danh sách im lặng thiếu dữ liệu

Nếu yêu cầu batch tiếp tục cả khi một số IDs lỗi, có thể tạo record Result gồm:

- **id** tương ứng, không dùng raw URL chứa token làm khoá.
- **success(dto)** sau validate.
- **not_found** khi contract coi 404 là dữ liệu bình thường.
- **transient_failure** giữ status và Retry-After đã sanitize.
- **permanent_failure** khi validation/auth/contract lỗi.
- **attemptCount** và **elapsedMs** cho audit ở tầng gateway.

Không đưa nguyên response body có PII hoặc Authorization vào exception/message trả ra public API. Một 401 có thể cần fail toàn batch thay vì tiếp tục cho các IDs khác; quyết định ở tầng nghiệp vụ.

### 8.5. delayError không biến một luồng vô hạn thành kết thúc

**flatMapDelayError** trì hoãn phát lỗi theo chính sách để các inner khác có thể tiếp tục, nhưng nó vẫn cần một điều kiện để toàn publisher hoàn tất. Nếu có inner Flux vô hạn, lỗi có thể bị giữ rất lâu. Số inner đang hoạt động, kích thước kết quả, buffer và total deadline vẫn phải giới hạn.

**concatMapDelayError** có thể dùng khi muốn thứ tự theo source và trì hoãn lỗi, nhưng không giải quyết vấn đề POST side effects hoặc exactly-once processing.

## 9. Cancellation, timeout và thời điểm HTTP request thực sự được gửi

Một inner có thể bị hủy khi:

- Người dùng đóng trang hoặc caller không cần kết quả.
- **Mono.timeout** hết hạn.
- Một inner khác lỗi làm flatMap fail-fast.
- **switchMap** đổi input và bỏ inner cũ.
- Downstream dùng **take(n)** và kết thúc trước source.
- Một workflow khác hoàn tất hoặc circuit/bulkhead policy yêu cầu dừng.

**Cancellation là best effort.** Một POST có thể đã được server xử lý trước khi client hủy subscription. Không suy rằng cancel thành công đồng nghĩa upstream đã rollback.

### 9.1. Timeout cho mỗi inner

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id)
                .timeout(Duration.ofSeconds(2)),
        8);
~~~

Mỗi **Mono<ProductDto>** có thời gian giới hạn riêng từ lúc subscribe. Nếu một inner timeout và không được xử lý riêng, toàn flatMap có thể phát error và cancel các inner khác. Timeout ở đây không bảo đảm tổng thời gian cả batch tối đa hai giây.

### 9.2. Flux.timeout không phải tổng deadline tuyệt đối

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id),
        8)
        .timeout(Duration.ofSeconds(5));
~~~

**Chú ý:** Với **Flux**, toán tử **timeout(Duration)** giám sát khoảng chờ tới tín hiệu onNext tiếp theo (và ban đầu tới phần tử đầu). Nếu pipeline liên tục phát một kết quả trước mỗi khoảng năm giây, tổng batch có thể kéo dài rất lâu mà toán tử không timeout.

Muốn một **overall deadline** cho batch nhỏ, hữu hạn và có giới hạn số lượng phần tử:

~~~java
Mono<java.util.List<ProductDto>> boundedBatch = ids
        .flatMap(id -> fetchProduct(id), 8)
        .collectList()
        .timeout(Duration.ofSeconds(5));
~~~

**collectList** giữ tất cả kết quả trong bộ nhớ; chỉ dùng nếu batch có số items và response size được kiểm soát. Với stream lớn hoặc vô hạn, cần một deadline bên ngoài theo **tín hiệu kết thúc của toàn operation**, chẳng hạn một cơ chế orchestration hủy publisher khi hết ngân sách, thay vì collectList vô hạn.

### 9.3. Deadline bao trùm retry

~~~java
Mono<ProductDto> product = fetchProduct("SKU-42")
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(3));
~~~

**retryPolicy** là Reactor Retry do ứng dụng định nghĩa. Timeout đặt **sau retryWhen** có thể chặn chuỗi attempts và backoff. Còn per-stage timeouts tại connection pool/connect/TLS/response vẫn cần thiết để phân loại chính xác nguyên nhân.

### 9.4. Quan sát signal cuối

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id)
                .doFinally(signal -> recordSignal(id, signal)),
        8);
~~~

**doFinally** hữu ích để đếm subscriptions còn active và cleanup tài nguyên ứng dụng qua **ON_COMPLETE, ON_ERROR, CANCEL**. **recordSignal** là hàm instrumentation do ứng dụng định nghĩa. Tuy nhiên, tín hiệu CANCEL không chứng minh server chưa commit POST; không log payload/token để điều tra cancellation.

## 10. Retry bên trong và bên ngoài flatMap khác nhau

Xét retry theo từng ID:

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> fetchProduct(id)
                .retryWhen(retryPolicy),
        8);
~~~

Một logical item có thể phát nhiều HTTP attempts qua thời gian vì retry, dù flatMap chỉ giữ tối đa tám inners đồng thời. Nếu 100 IDs và mỗi ID tối đa ba attempts, upstream có thể nhận tới **300 HTTP requests**. Concurrency không phải rate limit và không thay retry budget.

### 10.1. Đặt retry ngoài flatMap có thể phát lại cả batch

~~~java
Flux<ProductDto> products = ids
        .flatMap(id -> fetchProduct(id), 8)
        .retryWhen(retryPolicy);
~~~

**Đây là pattern dễ gây bất ngờ.** Khi một inner làm toàn Flux lỗi, retryWhen bên ngoài có thể **subscribe lại toàn bộ source**, từ đó phát lại những GETs đã thành công trong lần chạy trước. Với POST side effects, replay toàn batch có thể gây hậu quả nghiêm trọng.

Nên đặt retry **theo từng ID** khi hợp đồng muốn retry độc lập, và không đặt nó ở tầng bao ngoài một source chứa thao tác ghi mà thiếu idempotency/reconciliation.

### 10.2. Retry storm vẫn có thể xảy ra với concurrency=8

~~~text
Gateway A -> Service B -> Partner client C
  A retry thêm 2 lần.
  B retry thêm 2 lần.
  C retry thêm 2 lần.

Worst-case partner attempts = 3 × 3 × 3 = 27
cho một logical operation đầu vào.
~~~

Nếu mỗi item của batch chạy trong flatMap(...,8), số HTTP attempts bị khuếch đại mà operator không biết quota upstream. Hãy xác định **một tầng sở hữu retry**, dùng backoff+jitter, giới hạn max attempts và deadline chung.

### 10.3. Retry theo HTTP status và idempotency

| Tình huống | Policy phù hợp |
| --- | --- |
| GET + 502/503/504 | Có thể retry có giới hạn khi upstream có khả năng hồi phục. |
| GET + 429 | Chỉ khi tôn trọng Retry-After và còn deadline. |
| GET + 401/403/404 | Không retry cùng request vô điều kiện. |
| HTTP 501 | Không retry chỉ vì status thuộc 5xx. |
| POST tạo đơn/thanh toán | Không tự động retry nếu thiếu idempotency key được server hỗ trợ. |
| Pool acquire timeout | Local overload, không mặc định retry ngay. |
| JSON decode error | Contract/data failure, không retry mặc định. |
| GET stream bị cắt | Cần kiểm tra cursor, Range/ETag hay restart semantics. |

### 10.4. Retry-After phải nằm trong budget

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

**Retry-After** có thể là số giây nguyên không âm hoặc HTTP-date. Nếu server yêu cầu chờ 30 giây nhưng deadline caller còn bốn giây, không gửi lại sau một giây chỉ để cố đạt SLA; kết thúc hoặc chuyển sang durable deferred workflow có chống trùng khi nghiệp vụ cho phép.

### 10.5. Một inner lỗi không chứng minh các inner khác chưa gây side effects

Nếu flatMap đang có tám POST và một POST bị timeout, các POST khác có thể đã gửi request hoặc commit trên server. Cancellation/fail-fast chỉ thay đổi việc client **tiếp tục lắng nghe**, không tự tạo distributed transaction. Với business operations quan trọng, dùng idempotency, status reconciliation và workflow có state rõ ràng thay vì giả định lỗi batch là rollback.

## 11. Bulkhead và rate limiter: bảo vệ tài nguyên giữa nhiều pipelines

Nếu một batch giới hạn **flatMap concurrency=8**, một request HTTP có thể được bảo vệ tương đối tốt trong phạm vi subscription đó. Nhưng nhiều batch cùng chạy vẫn có thể dồn tải vào một upstream. Để giới hạn chung, cần hiểu sự khác nhau giữa:

| Cơ chế | Đơn vị giới hạn | Phạm vi phổ biến |
| --- | --- | --- |
| **flatMap concurrency** | Số inner publishers của một operator subscription. | Một reactive pipeline. |
| **Bulkhead/semaphore** | Số logical operations đang giữ permit. | Một gateway/client hoặc nhiều pipelines dùng chung. |
| **Rate limiter** | Số requests/attempts theo cửa sổ thời gian/API key. | Một instance hoặc toàn hệ thống nếu có shared state. |
| **Connection pool** | TCP/TLS connections và pending acquisitions. | Một client transport/pool/remote endpoint. |
| **Circuit breaker** | Từ chối lời gọi mới dựa trên trạng thái lỗi/chậm. | Một upstream/operation group. |
| **Retry budget** | Số attempts thêm vào khi gặp lỗi. | Một logical operation hoặc aggregate upstream traffic. |

### 11.1. Bulkhead dùng chung khác operator concurrency

~~~text
Subscription A: flatMap(...,8)
Subscription B: flatMap(...,8)
Subscription C: flatMap(...,8)
                    |
                    v
Shared gateway bulkhead: tối đa 12 in-flight operations
                    |
                    v
HTTP client -> connection pool -> upstream
~~~

Trong ví dụ, tổng inner subscriptions có thể tới 24 ở ba pipelines, nhưng nếu mọi attempt phải xin permit từ bulkhead chung thì chỉ một phần được vào gateway cùng lúc theo chính sách. Những request không được permit có thể bị **fail-fast** hoặc chờ hữu hạn. Không dùng chờ semaphore kiểu blocking trên Netty event loop.

### 11.2. Reactor operator không phải distributed limiter

Một upstream có quota **100 requests/giây trên một API key**. Năm instances, mỗi instance có flatMap(...,8) và trả HTTP 200 rất nhanh, vẫn có thể vượt 100 requests/giây. Đặt một local rate limiter 100/giây trên từng instance có thể khiến tổng gần **500 requests/giây**.

Khi quota tính toàn cụm, cần:

- Distributed rate limiter hoặc một egress gateway quản lý quota tập trung.
- Phân bổ budget theo instances có tính đến autoscaling.
- Tính cả attempts sinh ra từ retry/redirect khi contract tính theo HTTP requests.
- Tôn trọng Retry-After từ 429/503 nếu có.
- Theo dõi quota tại upstream, không chỉ metrics local.

### 11.3. Cẩn thận vị trí của rate limiter so với retry

~~~text
Retry (ngoài)
  -> RateLimiter (trong)
     -> WebClient attempt
~~~

Mỗi attempt có thể xin một quota mới. Nếu đặt **RateLimiter ngoài Retry**, một logical operation có thể dùng một permit rồi phát ba HTTP attempts, không phù hợp khi đối tác giới hạn số requests thực nhận.

Tương tự, bulkhead nằm ngoài retry có thể **giữ permit qua backoff**, còn bulkhead ở từng attempt có thể release giữa các lần thử. Chọn theo chính sách, ghi rõ tầng chịu trách nhiệm và kiểm thử với số HTTP requests thực tế.

### 11.4. Không nhân các lớp queue dài

Một request có thể phải chờ trong:

~~~text
Durable work queue
  -> local admission queue
     -> rate limiter wait
        -> bulkhead wait
           -> connection provider pending queue
              -> response timeout
~~~

Không nên để mỗi hàng chờ giữ request vô hạn. Cần **remaining deadline**, cancellation lan tới mọi tầng và metrics về thời gian chờ riêng. Nếu nghiệp vụ yêu cầu lưu công việc qua restart, dùng durable queue có checkpoint/idempotency, không dùng pending acquire queue trong RAM để lưu job hàng giờ.

## 12. Blocking code phá ưu điểm của non-blocking concurrency

Reactor Netty phục vụ nhiều connections trên event-loop threads. Nếu mapper hoặc downstream callback gọi blocking I/O, Thread.sleep hoặc một database client đồng bộ trên event loop, các request khác có thể chậm dù flatMap concurrency chỉ là 8.

### 12.1. Anti-pattern: block trong reactive mapper

~~~java
Flux<ProductDto> products = ids.flatMap(id -> {
    // SAI: một HTTP call blocking chạy ngay trong mapper.
    ProductDto value = legacyBlockingClient.fetch(id);
    return Mono.just(value);
}, 8);
~~~

**legacyBlockingClient.fetch** có thể block thread đang thực hiện mapper. Việc flatMap trả các Mono.just sau khi blocking xong không biến I/O thành non-blocking. Trong WebFlux, thao tác này có thể chạy trên event loop, làm nhiều requests khác tắc theo.

### 12.2. Cô lập blocking I/O khi bắt buộc

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<ProductDto> products = ids.flatMap(
        id -> Mono.fromCallable(
                    () -> legacyBlockingClient.fetch(id))
                .subscribeOn(Schedulers.boundedElastic()),
        8);
~~~

Ở đây **fromCallable** trì hoãn blocking call đến khi subscribe, **subscribeOn(boundedElastic)** chuyển phần công việc blocking sang scheduler có giới hạn. Tuy nhiên:

- Đây **không** làm client blocking trở thành non-blocking transport.
- boundedElastic có giới hạn threads/queue; vẫn cần concurrency control.
- Timeout/cancel có thể không dừng ngay một blocking socket call nếu transport không hỗ trợ interrupt/cancel đúng.
- Với WebClient HTTP non-blocking, không cần tự chuyển mọi HTTP request sang boundedElastic chỉ vì muốn concurrency.

### 12.3. publishOn khác subscribeOn

| Operator | Tác dụng chính | Sai lầm thường gặp |
| --- | --- | --- |
| **subscribeOn(scheduler)** | Ảnh hưởng scheduler dùng để subscribe và chạy các đoạn upstream theo phù hợp với publisher. | Tưởng mọi callback sau đó đều chắc chắn chạy ở scheduler này. |
| **publishOn(scheduler)** | Chuyển các tín hiệu downstream sang scheduler từ điểm đặt. | Chèn quá nhiều publishOn gây context switching và buffering. |
| **flatMap(mapper, concurrency)** | Subscribe và merge nhiều inner publishers. | Tưởng tự tạo một thread mới cho mỗi inner. |
| **parallel() / runOn()** | Chia xử lý theo rails/schedulers cho một số workload. | Dùng để thay connection limit/rate limiter của HTTP. |

Một WebClient callback xử lý DTO bằng CPU trong **map** có thể cần chuyển một phần CPU-heavy work sang scheduler phù hợp, nhưng chuyển quá nhiều sẽ tạo context switching/buffer. Hãy profile CPU, event-loop latency và heap trước khi thay scheduler.

### 12.4. subscribe thủ công bên trong mapper là anti-pattern

~~~java
Flux<String> wrong = ids.map(id -> {
    fetchProduct(id).subscribe(
            value -> saveProduct(value),
            error -> logError(error));
    return id;
});
~~~

**Sai mô hình:** subscribe thủ công tách request khỏi lifecycle của pipeline gốc. Downstream không biết request thật đã hoàn tất, **flatMap concurrency không bảo vệ**, errors không lan đúng, cancellation của parent không nhất thiết hủy child, và có thể phát sinh hàng nghìn request ngoài giới hạn.

**Cách đúng** là trả Publisher cho flatMap/concatMap điều phối:

~~~java
Flux<SaveResult> saved = ids.flatMap(
        id -> fetchProduct(id)
                .flatMap(product -> saveProductAsync(product)),
        8);
~~~

**saveProductAsync** phải trả Publisher có lifecycle rõ, và các side effects cần có idempotency nếu có thể được retry. Không gọi **block()** trong reactive mapper hoặc callback trên event loop.

## 13. Metrics và tracing cho concurrency trong Reactor

Đặt flatMap concurrency=8 chỉ là một cấu hình; cần đo xem hệ thống có hoạt động như dự định không:

| Chỉ số | Ý nghĩa | Câu hỏi điều tra |
| --- | --- | --- |
| **In-flight logical operations** | Số batch items đang chờ hoàn tất. | Có vượt giới hạn một operator/pipeline không? |
| **HTTP attempts/s** | Số network attempts bao gồm retry. | Có retry amplification hoặc vượt quota? |
| **Per-item latency p50/p95/p99** | Thời gian xử lý một ID. | Upstream chậm hay local queue chậm? |
| **Batch end-to-end latency** | Tổng thời gian batch hoàn tất. | Có item cuối kẹt vì concatMap/head-of-line? |
| **Connection pool active/idle/pending** | Socket/lease pressure. | Có local acquire timeout dù upstream khỏe? |
| **Pool acquire latency** | Thời gian lấy connection. | Concurrency quá cao so với pool hay response body giữ connection lâu? |
| **Rate limiter/bulkhead rejection** | Local capacity policy. | Có đủ quota không, có thừa queue? |
| **HTTP 429/503** | Status thật từ upstream. | Có cần giảm rate hoặc circuit breaker? |
| **Retry attempts/backoff** | Lưu lượng thêm và thời gian retry. | Retry có thực sự tăng success rate? |
| **Cancellation rate** | Số inner bị hủy do caller/error/timeout. | Có source/fallback ngừng đúng khi không cần? |
| **Heap/GC/codec memory** | Buffering của operator và response body. | Prefetch/concurrency có quá lớn? |
| **Event-loop lag/CPU** | Netty event loops có bị chặn không? | Có blocking code trong callback? |

### 13.1. Đếm inner subscriptions và terminal signals

Đây là ví dụ instrumentation cục bộ:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;

AtomicInteger active = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Flux<ProductDto> metered = ids.flatMap(
        id -> fetchProduct(id)
                .doOnSubscribe(subscription -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);
                })
                .doFinally(signal -> active.decrementAndGet()),
        8);
~~~

**active/peak** chỉ theo dõi các inner subscriptions trong đoạn code cụ thể; không phải metrics toàn service hay chắc chắn chính xác với sampling ở một thời điểm đang có race giữa completion và doFinally. Các toán tử **doFinally** được gọi khi complete/error/cancel, nên phù hợp để dọn accounting; với production có nhiều instances, dùng Micrometer/observation có tên metric/tag ổn định.

### 13.2. Tránh metric labels có cardinality cao

Nên dùng **upstream name**, **route template**, **HTTP method**, **status family**, **operation group** và **failure kind**. Không đưa raw product ID, email, token, Authorization hoặc signed query URL vào labels.

Với Spring WebClient có ObservationRegistry/Micrometer và Reactor Netty metrics, có thể quan sát HTTP client attempts và connection pool. Nhưng cần kiểm tra thực tế registry/handler/exporter đã được cấu hình; **có WebClient không tự động đồng nghĩa có dashboard hoàn chỉnh**.

### 13.3. Bóc tách latency khi tăng concurrency

~~~text
Tại concurrency=4:
  HTTP response p99:        180 ms
  pool acquire p99:           3 ms
  batch throughput:          20 items/s

Tại concurrency=64:
  HTTP response p99:      1.700 ms
  pool acquire p99:         900 ms
  upstream 429 rate:       tăng
  batch throughput:         22 items/s
~~~

Tăng concurrency gấp 16 nhưng throughput tăng rất ít, trong khi tail latency và lỗi tăng. Đây có thể là tín hiệu upstream đã saturated, pool đang chờ hoặc có retry storm. **Không chọn mức 64 chỉ vì số batch items hoàn thành trong một lần test ngắn trông lớn hơn**; cần so throughput bền vững, p95/p99, error rate và tài nguyên hai phía.

### 13.4. Correlation giữa logical item và HTTP attempt

Một ID có thể có nhiều attempts. Tracing hữu ích nếu phân biệt:

~~~text
Batch sync catalog
  item: SKU-42
    attempt 1: HTTP 503, 140ms
    backoff: 250ms
    attempt 2: HTTP 200, 110ms
  item outcome: SUCCESS, 2 attempts
~~~

Không log raw response body có PII; chỉ giữ correlation ID được sanitize, route template và status. Nếu batch được ghi ra file, ghi số items success/failure, reconciliation state và tổng attempts để phát hiện mất dữ liệu âm thầm.

## 14. Kiểm thử Reactor operator bằng nguồn dữ liệu có kiểm soát

Trước khi kiểm thử qua socket thật, nên có unit test xác nhận semantics **output order, số inner subscriptions và cancellation**. Các test này nhanh và giúp phân biệt lỗi toán tử với lỗi network.

### 14.1. Test flatMap có thể phát kết quả đảo thứ tự

**Sinks.One** cho phép test chủ động hoàn thành từng inner, thay vì phụ thuộc Thread.sleep và scheduler:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class FlatMapOrderingTest {
    @Test
    void flatMapEmitsSecondWhenItCompletesFirst() {
        Sinks.One<Integer> first = Sinks.one();
        Sinks.One<Integer> second = Sinks.one();

        Flux<Integer> result = Flux.just(1, 2)
                .flatMap(i -> i == 1
                        ? first.asMono()
                        : second.asMono(), 2);

        StepVerifier.create(result)
                .then(() -> second.tryEmitValue(2))
                .expectNext(2)
                .then(() -> first.tryEmitValue(1))
                .expectNext(1)
                .verifyComplete();
    }
}
~~~

Đây là một phép thử **deterministic về thứ tự phát tín hiệu**: inner số 2 hoàn thành trước nên flatMap có thể phát 2 trước 1. Nó không tạo HTTP socket; mục tiêu chỉ là kiểm tra ngữ nghĩa merge của operator.

### 14.2. Test concatMap chỉ subscribe inner tiếp theo sau inner trước

~~~java
import java.util.concurrent.atomic.AtomicInteger;

@Test
void concatMapWaitsForFirstInner() {
    Sinks.One<Integer> first = Sinks.one();
    Sinks.One<Integer> second = Sinks.one();
    AtomicInteger subscribed = new AtomicInteger();

    Flux<Integer> result = Flux.just(1, 2)
            .concatMap(i -> reactor.core.publisher.Mono.defer(() -> {
                subscribed.incrementAndGet();
                return i == 1 ? first.asMono() : second.asMono();
            }));

    StepVerifier.create(result)
            .then(() -> {
                assertEquals(1, subscribed.get());
                second.tryEmitValue(2); // Cấp dữ liệu sớm không gây subscribe sớm.
                first.tryEmitValue(1);
            })
            .expectNext(1, 2)
            .verifyComplete();

    assertEquals(2, subscribed.get());
}
~~~

Test minh họa **thứ tự subscription** và **thứ tự output**. Sinks.One có thể nhận dữ liệu trước khi inner thứ hai subscribe; nhưng concatMap vẫn chưa subscribe vào inner ấy khi inner đầu còn đang chờ. Đừng coi test này là bằng chứng hai HTTP POST từ các threads/instances khác nhau đã được tuần tự hóa toàn cục.

### 14.3. Test flatMapSequential start đồng thời nhưng emit theo source

~~~java
@Test
void flatMapSequentialKeepsOriginalOrder() {
    Sinks.One<Integer> first = Sinks.one();
    Sinks.One<Integer> second = Sinks.one();

    Flux<Integer> result = Flux.just(1, 2)
            .flatMapSequential(i -> i == 1
                    ? first.asMono()
                    : second.asMono(), 2);

    StepVerifier.create(result)
            .then(() -> second.tryEmitValue(2))
            .expectNoEvent(java.time.Duration.ofMillis(10))
            .then(() -> first.tryEmitValue(1))
            .expectNext(1, 2)
            .verifyComplete();
}
~~~

Trong ví dụ, giá trị 2 được cung cấp trước nhưng phải đợi giá trị 1 để phát ra theo thứ tự source. **expectNoEvent(10ms)** chỉ hỗ trợ minh họa, không nên dùng delay cực nhỏ làm tiêu chí ổn định cho CI nhiều tải; có thể thay bằng assert dựa trên tín hiệu điều khiển nếu cần kiểm tra không phát sớm một cách chặt chẽ.

### 14.4. Test giới hạn concurrency của flatMap

Một phép đo có thể tăng bộ đếm khi một inner được subscribe, rồi giảm khi kết quả hoàn tất:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

class ConcurrencyLimitTest {
    @Test
    void neverSubscribesMoreThanThreeInners() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Flux<Integer> result = Flux.range(1, 12)
                .flatMap(i -> Mono.defer(() -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);

                    return Mono.delay(Duration.ofMillis(40))
                            .map(signal -> {
                                active.decrementAndGet();
                                return i;
                            });
                }), 3);

        List<Integer> values = result.collectList()
                .block(Duration.ofSeconds(10));

        assertNotNull(values);
        assertEquals(12, values.size());
        assertTrue(peak.get() <= 3);
        assertEquals(0, active.get());
    }
}
~~~

Ví dụ dùng **Mono.delay** như mô hình một inner asynchronous, không phải HTTP thật. Nó xác minh **upper bound** của inner subscriptions theo operator. Không assert peak phải chính xác bằng 3 trong mọi lần chạy: tốc độ scheduler/source có thể khiến mức đỉnh quan sát thấp hơn.

Đoạn demo giảm bộ đếm ngay lúc tạo giá trị để tránh race trong phép assert. Ở production, **doFinally** phù hợp hơn khi cần accounting bao gồm lỗi/cancel; test lúc đó phải chờ các finalization callbacks kết thúc trước khi assert active trở về 0.

### 14.5. Test lỗi và cancellation của những inner khác

Một test bổ sung nên:

1. Cho inner A trả **Mono.error** sau khi inner B đang active.
2. Gắn **doFinally** vào B để ghi nhận **SignalType.CANCEL**.
3. Subscribe tới outer flatMap bằng StepVerifier.
4. Xác minh outer phát lỗi và B nhận cancellation.
5. Đối với HTTP thật, kiểm tra server count: request B có thể đã được gửi trước khi cancel.

Không mặc định cancellation làm server rollback. Nếu mapper trả POST, test cần xem **side-effect counter/idempotency key** và kết quả đối soát.

### 14.6. Virtual time chỉ áp cho đồng hồ trong Reactor

**StepVerifier.withVirtualTime** hữu ích khi kiểm thử delays/retries bằng Reactor schedulers. Nhưng TCP, TLS, HTTP server và kernel vẫn chạy theo **thời gian thật**. Không nghĩ virtual time có thể tua nhanh một response body bị giữ bởi socket thật.

Nên tách:

- **Unit tests**: operator order, concurrency, timeout/retry signals, exception mapping.
- **Integration tests**: WebClient + Reactor Netty + server loopback, response body, pool saturation, cancellation.
- **Load/soak tests**: throughput, p95/p99, 429/503, heap, event-loop lag và quota toàn cụm.

## 15. Kiểm thử WebClient concurrency qua HTTP server thật

Để chứng minh operator thực sự giới hạn số request đồng thời **tại server**, có thể chạy một Reactor Netty HttpServer trên loopback. Mỗi response được giữ một thời gian ngắn, server đếm số exchanges đang hoạt động.

### 15.1. JUnit integration test với Reactor Netty HttpServer

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.client.HttpClient;
import reactor.netty.http.server.HttpServer;
import reactor.netty.resources.ConnectionProvider;

class WebClientConcurrencyIntegrationTest {

    @Test
    void flatMapLimitsInFlightHttpResponses() {
        AtomicInteger received = new AtomicInteger();
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        DisposableServer server = HttpServer.create()
                .host("127.0.0.1")
                .port(0)
                .route(routes -> routes.get("/slow",
                        (req, res) -> {
                            received.incrementAndGet();
                            Mono<String> body = Mono.defer(() -> {
                                int now = active.incrementAndGet();
                                peak.accumulateAndGet(now, Math::max);
                                return Mono.delay(
                                        Duration.ofMillis(120))
                                        .map(t -> "ok")
                                        .doFinally(signal ->
                                                active.decrementAndGet());
                            });
                            return res.sendString(body);
                        }))
                .bindNow();

        ConnectionProvider pool =
                ConnectionProvider.builder("test-catalog")
                        .maxConnections(8)
                        .pendingAcquireMaxCount(16)
                        .build();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl("http://127.0.0.1:" + server.port())
                    .clientConnector(
                            new ReactorClientHttpConnector(
                                    HttpClient.create(pool)))
                    .build();

            List<String> responses = Flux.range(1, 12)
                    .flatMap(i -> client.get()
                                    .uri("/slow?i={id}", i)
                                    .retrieve()
                                    .bodyToMono(String.class),
                            3)
                    .collectList()
                    .block(Duration.ofSeconds(15));

            assertNotNull(responses);
            assertEquals(12, responses.size());
            assertTrue(responses.stream()
                    .allMatch("ok"::equals));
            assertEquals(12, received.get());
            assertTrue(peak.get() <= 3);
        } finally {
            pool.dispose();
            server.disposeNow();
        }
    }
}
~~~

**Ý nghĩa test:**

1. Dùng **port(0)** để OS chọn cổng không trùng với test khác.
2. **received** đếm requests thực sự tới server.
3. Body được giữ khoảng 120 ms để nhiều HTTP exchanges có cơ hội overlap.
4. **flatMap concurrency=3** giữ tối đa ba WebClient Monos đang active trong pipeline này.
5. **pool maxConnections=8** được chọn cao hơn giới hạn operator để không vô tình biến test thành bài đo pool saturation.
6. **peak <= 3** xác minh giới hạn server-side đang đo; 12 requests đều được nhận.
7. **finally** giải phóng pool và server, không giữ tài nguyên giữa các tests.

Test đo **body publisher đang hoạt động**, không đo mọi thời điểm TCP socket có thể đang open. Nếu muốn khẳng định giới hạn connections, cần một test riêng dùng **ConnectionProvider.maxConnections** nhỏ, đo active/pending pool và ép protocol HTTP/1.1 khi cần.

### 15.2. Test nếu bỏ concurrency limit

Một phép thử đối chứng có thể dùng **flatMap(mapper)** không giới hạn rõ ràng, với số request vừa đủ và server có instrumentation. Không giả định mặc định Reactor sẽ luôn tạo đúng 256 HTTP requests: default concurrency/prefetch phụ thuộc version, downstream demand và source. Điều cần chứng minh là **lượng in-flight quan sát được thay đổi khi đặt concurrency=3 so với cấu hình khác**.

### 15.3. Test concatMap qua socket

Giữ nguyên HttpServer ở trên và thay pipeline thành:

~~~java
List<String> responses = Flux.range(1, 8)
        .concatMap(i -> client.get()
                .uri("/slow?i={id}", i)
                .retrieve()
                .bodyToMono(String.class))
        .collectList()
        .block(Duration.ofSeconds(15));
~~~

Trong một subscription, **concatMap** chỉ subscribe inner tiếp theo sau inner trước hoàn tất, nên số logical HTTP operations in-flight tại operator là một. Với test chặt hơn, server có thể assert **peak active body <= 1** và kiểm tra request order qua recorded IDs.

Một lần nữa, đây là giới hạn **bên trong một pipeline**, không phải distributed serialization giữa các ứng dụng cùng gọi upstream.

### 15.4. Ma trận integration tests HTTP quan trọng

| Kịch bản | Điều cần đo |
| --- | --- |
| 12 GET nhanh, flatMap concurrency=3 | Đủ 12 kết quả, server peak in-flight không vượt 3 theo phép đo. |
| 12 GET chậm, concatMap | Server chỉ nhận tuần tự từng inner, output đúng thứ tự. |
| flatMapSequential với response lệch tốc độ | HTTP requests overlap, output vẫn theo thứ tự source. |
| Một inner trả 404 | Contract fail-fast hoặc Result.notFound được áp đúng. |
| Một inner trả 503 | Retry/abort theo policy, không tạo attempts ngoài budget. |
| 429 + Retry-After | Không gửi retry sớm; rate limiter có hiệu lực. |
| Một server giữ body vô hạn | Per-item timeout/cancellation giải phóng slot đúng. |
| Stream bị cắt giữa chừng | Decode/body error, không báo success giả. |
| Pool maxConnections nhỏ hơn flatMap concurrency | Pending acquire tăng; lỗi local không bị gán HTTP 503. |
| Caller hủy batch | Không tiếp tục subscribe các IDs chưa bắt đầu; các requests đã gửi cần cleanup. |
| Nhiều subscriptions đồng thời | Mỗi pipeline có limit riêng; shared bulkhead giới hạn tổng. |
| HTTP/2 multiplexing | Đếm streams/attempts riêng với TCP socket count. |
| Server chậm 5 giây | P99, CPU và memory phù hợp; không blocking event loop. |
| POST với idempotency key | Không tạo side effects trùng sau timeout/retry. |

### 15.5. Không dùng Thread.sleep để đoán thứ tự

Nếu test phải xác minh request A đã nhận headers trước khi B bắt đầu, hãy dùng **CountDownLatch**, **Sinks.One**, recorded requests hoặc một server test có tín hiệu đồng bộ. Một Thread.sleep(50) chỉ tạo giả định về scheduler; CI chậm có thể khiến B chạy trước A. Khi test timeouts, phải có watchdog hữu hạn và cleanup resource trên đường lỗi.

## 16. Chọn mức concurrency dựa trên số liệu và upstream capacity

Một hệ thống có thể dùng **Little's Law** để ước lượng concurrency ở trạng thái tương đối ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- \(L\): số operations trung bình đồng thời trong phạm vi đang xét.
- \(\lambda\): throughput (operations/giây).
- \(W\): thời gian trung bình một operation chiếm tài nguyên tương ứng (giây).

### 16.1. Ước lượng ban đầu

Giả sử một instance cần xử lý **80 GET/giây**, mỗi exchange mất trung bình **0,2 giây** khi upstream khỏe:

\[
L \approx 80 \times 0{,}2 = 16
\]

Con số **16** là concurrency trung bình lý thuyết, không tự trở thành cấu hình flatMap bắt buộc. Phải xét:

1. P95/P99 latency có thể lớn hơn trung bình nhiều lần.
2. Lưu lượng đến không đều mà theo burst.
3. Response body lớn giữ slot lâu hơn.
4. HTTP/2 multiplexing thay đổi quan hệ request/socket.
5. Một instance có nhiều pipelines chạy đồng thời.
6. Tỉ lệ retry và redirects tạo thêm HTTP attempts.
7. Quota/concurrency limit thực sự do upstream áp đặt.
8. RAM, event-loop CPU và thời gian JSON decode.

### 16.2. Benchmark concurrency bằng ma trận, không đo một điểm

Ví dụ thử các mức **1, 2, 4, 8, 16, 32**, với dataset và server capacity được kiểm soát. Cần ghi ít nhất:

| Concurrency | Throughput | HTTP p99 | Pool acquire p99 | Lỗi 429/503 | Heap/CPU |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 5 items/s | 200 ms | 1 ms | 0% | Thấp |
| 4 | 19 items/s | 230 ms | 2 ms | 0% | Thấp |
| 8 | 35 items/s | 280 ms | 3 ms | 0% | Vừa |
| 16 | 46 items/s | 550 ms | 40 ms | 1% | Vừa |
| 32 | 48 items/s | 1.800 ms | 600 ms | 8% | Cao |

**Đây hoàn toàn là dữ liệu minh họa**, không phải benchmark thực nghiệm hoặc mặc định của Reactor. Nó cho thấy concurrency tăng từ 16 lên 32 có thể chỉ thêm throughput nhỏ nhưng làm tail latency/error rate tăng mạnh. Mức được chọn phải dựa trên **SLA, quota, error budget và ổn định dài hạn**, không chỉ số requests được bắt đầu.

### 16.3. Throughput không tương đương số requests được khởi tạo

Nếu server chỉ phục vụ được 50 requests/giây, client gửi 500 requests/giây không làm server hoàn tất 500 requests/giây; nó có thể tạo:

- Hàng chờ tại client và upstream.
- TCP connection churn hoặc HTTP/2 stream contention.
- HTTP 429/503/504.
- Thêm retry attempts.
- Tăng p99 latency và tỷ lệ timeout.

Quan sát **completed successful operations/s**, không dùng **submitted attempts/s** làm throughput thành công.

### 16.4. Giới hạn theo downstream còn lại

Một pipeline có deadline tổng 3 giây nhưng đã chờ rate limiter 2,8 giây gần như không còn thời gian cho HTTP response. Nếu flatMap vừa lấy một ID từ source vào đúng lúc caller không còn deadline, việc tạo request mới có thể vô ích. Cần cancel upstream hoặc lan truyền remaining deadline tới inner attempts.

Với các tác vụ bền vững phải xử lý đầy đủ, cân nhắc **durable work queue với worker concurrency**, thay vì cố giữ request HTTP trong pending acquisition queue nhiều phút.

## 17. Thiết kế nâng cao: song song giữa các entity, tuần tự trong từng entity

Có những luồng sự kiện cần:

- Cập nhật cho **cùng một order ID** phải theo đúng thứ tự.
- Cập nhật của các orders **khác nhau** có thể chạy song song.

Một lựa chọn là **groupBy + concatMap + flatMap**:

~~~java
import reactor.core.publisher.Flux;

Flux<UpdateResult> results = changes
        .groupBy(ChangeEvent::entityId)
        .flatMap(group -> group.concatMap(
                change -> sendChangeToPartner(change)),
                8);
~~~

Ý nghĩa:

1. **groupBy(entityId)** chia các events theo key.
2. **concatMap trong từng group** xử lý events của cùng entity tuần tự.
3. **flatMap(..., 8)** cho tối đa tám **groups đang được subscribe** đồng thời trong operator.

### 17.1. Rủi ro của groupBy với nhiều key và streams không kết thúc

Nếu **changes** là một Flux dài/vô hạn, mỗi group có thể sống rất lâu. Một group đầu không hoàn tất sẽ giữ một slot của outer flatMap; khi số groups vượt concurrency limit và các groups không được tiêu thụ, có thể xảy ra **backpressure, accumulation hoặc liveness problems** tùy source/operator.

Không nên dùng groupBy với **hàng triệu keys động** mà không có chính sách vòng đời/group eviction. Một số hướng thay thế:

- Partition bằng hash của entity ID thành số shards hữu hạn.
- Durable stream platform có partition keys và consumer ordering rõ.
- Theo dõi active key count, group duration và buffering.
- Nếu cần exactly-once/transactional update, thiết kế version checks, idempotency và consistency ở server.

**groupBy/concatMap không biến nhiều JVM instances thành một distributed lock.** Nếu hai instances nhận events cùng entity, việc giữ thứ tự chỉ trong một pipeline là chưa đủ. Cần partition routing hoặc coordination phù hợp.

### 17.2. Cẩn thận với operator làm thay đổi thứ tự

~~~text
Input: entity X version 1, X version 2, Y version 1

flatMap các requests:
  X version 2 có thể hoàn thành trước X version 1.

concatMap toàn stream:
  Giữ thứ tự, nhưng Y cũng phải đợi X.

Partition/keyed ordering:
  X version 1 -> X version 2 tuần tự.
  Y version 1 có thể xử lý đồng thời với chuỗi của X.
~~~

Phương án cuối giúp throughput tốt hơn nếu số entities độc lập lớn, nhưng cũng phức tạp hơn về partition lifecycle và kiểm soát buffer.

## 18. Anti-patterns khi dùng Reactor cho HTTP concurrency

| Anti-pattern | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| **flatMap không chỉ định concurrency** trên batch rất lớn. | Giá trị mặc định có thể lớn hơn capacity mong muốn. | Đặt giới hạn rõ theo upstream và đo tải. |
| **Dùng concatMap cho mọi GET** dù độc lập. | Chỉ một inner active, throughput thấp và head-of-line blocking. | flatMap giới hạn, nếu không cần thứ tự. |
| **Dùng flatMap cho cập nhật phải tuần tự**. | Response/side effects có thể đảo thứ tự. | concatMap theo entity hoặc per-key ordering. |
| **Dùng flatMapSequential như không có phí tổn**. | Buffer kết quả hoàn tất sớm để giữ thứ tự. | Đo RAM/p99, cân nhắc concatMap hoặc xử lý không giữ thứ tự. |
| **flatMap(..., 8) được coi là global limit**. | Nhiều subscriptions/instances nhân concurrency. | Shared bulkhead, limiter hoặc orchestration tập trung. |
| **flatMap concurrency được coi là requests/giây**. | Requests nhanh có thể lặp rất nhiều mỗi giây. | Rate limiter thực sự theo quota. |
| **maxConnections được coi là max HTTP requests**. | HTTP/2 multiplex hoặc nhiều pools/instances. | Đếm in-flight requests và sockets riêng. |
| **Tăng pendingAcquire queue để ít lỗi hơn**. | Backlog tăng latency và memory, caller hết deadline. | Admission control và queue hữu hạn. |
| **Tăng prefetch để chữa upstream 503**. | Có thể làm buffer lớn hơn mà không tăng capacity upstream. | Giảm tải/giới hạn concurrency và retry. |
| **onBackpressureBuffer() không giới hạn**. | Có thể OOM khi producer nhanh hơn network. | Bounded buffers hoặc durable queue. |
| **Nuốt mọi lỗi bằng Mono.empty()**. | Thiếu dữ liệu mà báo batch success. | Result per item, phân loại status và audit. |
| **retryWhen ở ngoài flatMap** khi không chủ ý. | Có thể replay cả batch sau một lỗi. | Đặt retry theo từng item và idempotency. |
| **Tất cả lỗi đều được retry**. | 401/403/404, JSON malformed và pool overload không tự khỏi. | Filter retryable status/transport cụ thể. |
| **subscribe() trong map/flatMap mapper**. | Child requests tách khỏi backpressure/cancellation/limit. | Trả Publisher để operator quản lý. |
| **block() hoặc Thread.sleep trên Netty event loop**. | Chặn hàng loạt requests khác. | Non-blocking API; isolate blocking work nếu bắt buộc. |
| **collectList trên stream vô hạn**. | Không kết thúc, bộ nhớ tăng. | Xử lý theo stream/window có giới hạn. |
| **Chỉ đo HTTP 200 headers**. | Body có thể đang treo hoặc bị cắt. | Đợi body complete/validate trước khi báo success. |
| **Dùng Flux.timeout làm deadline tổng tuyệt đối**. | Mỗi item có thể reset khoảng inactivity. | Dùng overall operation deadline đúng semantics. |
| **Cancel POST rồi giả định rollback**. | Server có thể đã commit trước khi cancel. | Idempotency key, reconciliation và trạng thái unknown. |
| **groupBy cho vô hạn entity IDs**. | Groups không được tiêu thụ/evict có thể tích lũy. | Partition/shard giới hạn và quản lý group lifecycle. |
| **Dùng Thread.sleep trong test để đoán order**. | Flaky khi chạy CI/song song. | Sinks, latches, StepVerifier, request counters. |

## 19. Checklist triển khai production

1. **Biết source và mapper trả loại Publisher nào**: Mono hữu hạn hay Flux streaming dài.
2. **Dùng map** cho biến đổi thuần dữ liệu, **flatMap** cho HTTP publishers độc lập.
3. **Dùng concatMap** khi business cần thực thi tuần tự, không chỉ muốn output có thứ tự.
4. **Dùng flatMapSequential** nếu cần request overlap và output theo thứ tự, có giới hạn buffering.
5. **Chỉ định concurrency rõ** theo SLA, upstream quota và kết quả load test.
6. **Không nhầm prefetch với concurrency**, không dùng prefetch để giới hạn requests/giây.
7. **Kiểm tra số pipelines và instances**, không lấy concurrency của một subscription làm global cap.
8. **Cấu hình connection pool/pending queue hữu hạn**, đo acquire wait và HTTP protocol.
9. **Kết hợp bulkhead/rate limiter** nếu cần giới hạn toàn gateway hoặc quota theo API key.
10. **Giới hạn response body/memory** theo transport, codec và downstream buffers; không gom stream vô hạn.
11. **Tiêu thụ hoặc đóng response body** đúng lifecycle và lan cancellation tới nguồn.
12. **Tách timeout per-item, HTTP transport và overall deadline**, đặc biệt với Flux.timeout.
13. **Retry theo từng item khi phù hợp**, không replay toàn batch ngoài ý muốn.
14. **Không retry POST không có idempotency**, kể cả khi client timeout hoặc bị hủy.
15. **Tôn trọng Retry-After** và aggregate retry budget để tránh upstream retry storm.
16. **Không block Netty event loop**, cô lập blocking I/O có kiểm soát nếu không thể thay.
17. **Không subscribe thủ công trong mapper**, tránh mất backpressure và lifecycle.
18. **Phân loại HTTP status, transport, decode, pool acquire và local rejection** trong error model.
19. **Theo dõi in-flight, active/pending connections, HTTP attempts, p95/p99 latency, retry và heap**.
20. **Test operator semantics deterministic** bằng Sinks/StepVerifier và test socket thật cho HTTP resource behavior.
21. **Đánh giá sự cần thiết của per-key ordering**; không giả định concatMap trong một JVM là distributed ordering.
22. **Tài liệu hóa concurrency ownership**: operator nào, gateway nào, tenant nào chịu trách nhiệm hạn mức.

### Câu hỏi tự kiểm tra

1. Với ba GET A/B/C có latency lần lượt 300/50/120 ms, flatMap(...,3) và concatMap có thể phát kết quả theo thứ tự nào?
2. Concurrency=8 của flatMap giới hạn số HTTP requests/giây, TCP connections hay inner subscriptions?
3. Nếu 10 pipelines đồng thời, mỗi pipeline concurrency=8, toàn ứng dụng có thể có bao nhiêu inners?
4. flatMapSequential khác concatMap thế nào về thời điểm subscribe và chi phí buffering?
5. Prefetch=16 trong flatMap có nghĩa chỉ tối đa 16 HTTP requests được gửi không?
6. Tại sao tăng onBackpressureBuffer có thể gây OOM khi upstream phục vụ chậm?
7. Nếu một WebClient Mono đang tải body lớn sau khi đã nhận status 200, slot concurrency đã được giải phóng chưa?
8. Tại sao timeout(5s) trực tiếp trên một Flux nhiều kết quả không luôn là overall deadline năm giây?
9. RetryWhen đặt ngoài flatMap và bên trong mapper có thể phát lại dữ liệu khác nhau thế nào?
10. Nếu flatMap được dùng để POST thanh toán song song, làm sao xử lý timeout không rõ kết quả?
11. Khi nào limitRate hữu ích, và vì sao nó không thay một rate limiter requests/giây?
12. Nếu connector là HTTP/2, maxConnections=4 có chứng minh chỉ bốn HTTP streams đồng thời không?
13. Tại sao gọi subscribe bên trong map gây mất quyền kiểm soát concurrency và cancellation?
14. Test nào chứng minh concatMap thực sự chưa subscribe inner tiếp theo?
15. Tại sao test HTTP phải đếm requests server nhận chứ không chỉ assert List có đủ phần tử?
16. Muốn cập nhật theo thứ tự của từng entity nhưng song song giữa entities, groupBy/concatMap có rủi ro gì?

**Kết luận:** **flatMap** cho phép nhiều inner publishers chạy đồng thời và phát kết quả theo tiến độ thực tế; **concatMap** chạy từng inner tuần tự để giữ thứ tự và hạn chế concurrency; **flatMapSequential** cho phép overlap nhưng buffer output để giữ thứ tự nguồn. Tham số **concurrency** chỉ là một giới hạn trong **một Reactor pipeline**, không thay thế connection pool, rate limiter, global bulkhead, retry budget hoặc overall deadline. Một HTTP client đáng tin cậy phải phối hợp **operator semantics, backpressure, resource lifecycle, quota, kiểm thử tải và quan sát lỗi** để tăng throughput mà không phá SLA hoặc tính nhất quán nghiệp vụ.

### Tài liệu tham khảo

- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html) — flatMap, concatMap, flatMapSequential, prefetch, concurrency và delayError.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — Reactor concepts, backpressure, scheduling, testing.
- [Reactor Core — Backpressure và request](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html) — subscribe và request demand.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html) — StepVerifier, virtual time và Publisher testing.
- [Project Reactor — Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html) — publishOn, subscribeOn, boundedElastic.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — request/response, body extraction, cancellation.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — codecs, Reactor Netty resources, connector.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — ConnectionProvider, response timeout và metrics.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead) — isolation và concurrency permits.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter) — requests per period và quota.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — method idempotency, status và HTTP semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — 429 Too Many Requests.
