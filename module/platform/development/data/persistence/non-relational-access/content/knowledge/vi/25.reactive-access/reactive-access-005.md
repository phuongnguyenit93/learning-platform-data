# Áp lực ngược (backpressure), kích thước trang và giới hạn thao tác đồng thời

## 1. Vì sao truy cập NoSQL bất đồng bộ vẫn có thể quá tải?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập nhiều mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph), cùng các kho chuyên dụng hoặc DynamoDB theo nhu cầu. Ở chương **Bất đồng bộ và phản ứng**, bài học này tập trung vào ba tham số vận hành thường bị trộn lẫn: **backpressure**, **page size** và **concurrency limit**.

Giả sử endpoint trả lịch sử hoạt động của khách:

~~~text
GET /tenants/tenant-a/customers/cust-01/activities?limit=1000
~~~

Dữ liệu lấy từ một kho NoSQL bằng API reactive. HTTP client có thể đọc chậm; database trả nhiều trang; cùng lúc có 500 HTTP requests. Nếu không điều tiết:

- Consumer chậm làm hàng nghìn records chờ trong heap.
- Query đọc cả triệu records dù client chỉ cần một trang.
- Mỗi HTTP request phát hàng trăm subqueries, làm quá tải connection pool hoặc partition nóng.
- Driver prefetch nhiều pages trước khi client sẵn sàng.
- Retry đồng loạt khuếch đại tải khi database bị throttling.
- Client ngắt kết nối nhưng remote query vẫn đang chạy hoặc write đã commit.

**Trả về <code>Flux</code> hoặc <code>Mono</code> không đồng nghĩa đã kiểm soát tải.** Cần kiểm soát đồng thời *nhu cầu phía consumer*, *khối lượng mỗi lần fetch* và *số thao tác đang thực thi*.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích Reactive Streams <code>request(n)</code>, demand, cancellation, terminal signals.
2. Phân biệt backpressure trong Publisher với flow control của driver và khả năng database.
3. Chọn page size theo item size, memory budget, latency và round-trip cost.
4. Sử dụng Reactor <code>flatMap</code>, <code>concatMap</code>, <code>limitRate</code>, prefetch và bounded buffer phù hợp.
5. Giới hạn số truy vấn in-flight, số trang prefetch, và tài nguyên theo tenant.
6. Hiểu đặc thù MongoDB cursors, Redis SCAN/Streams, Cassandra paging, Neo4j records và DynamoDB paginator.
7. Xử lý cancel, timeout, retry, unknown write outcome và idempotency.
8. Viết Java pipeline có deadline, per-request limit, metrics và bulkhead.
9. Kiểm thử để chứng minh không phát tràn queries, không mất dữ liệu nghiệp vụ và tôn trọng cancellation.
10. Đo throughput, queue depth, in-flight operations, p95/p99 và memory trước khi tối ưu.

## 2. Ba lớp điều tiết không được nhầm lẫn

~~~mermaid
flowchart LR
    A["HTTP client"] -->|đọc chậm hoặc nhanh| B["Reactive Publisher"]
    B -->|request n| C["Java operators"]
    C -->|pageSize + cursor| D["NoSQL driver"]
    D -->|requests| E["Database"]
    F["In-flight bulkhead"] -.-> C
    G["Memory & deadline budget"] -.-> C
    H["Retry + backoff"] -.-> D
~~~

| Cơ chế | Câu hỏi được trả lời | Không bảo đảm |
|---|---|---|
| Backpressure/demand | Subscriber còn muốn bao nhiêu phần tử? | DB không bao giờ bị overload |
| Page size | Mỗi fetch có thể mang bao nhiêu rows/items? | Tổng số item toàn request hữu hạn |
| Concurrency limit | Bao nhiêu query đang chạy đồng thời? | Mỗi query đều nhẹ |
| Rate limit | Tối đa bao nhiêu requests/giây? | Số thao tác đang chạy ít |
| Timeout/deadline | Bao lâu thì ngừng đợi? | DB rollback hoặc lập tức dừng làm |
| Buffer cap | Hàng đợi chứa tối đa bao nhiêu? | Không mất event khi overflow |
| Retry budget | Lỗi có thể sinh tối đa bao nhiêu attempts? | Side effect idempotent |
| Tenant quota | Tenant được dùng bao nhiêu tài nguyên? | Physical partition được phân tải đều |

Ví dụ budget minh họa:

~~~text
pageSize = 100 items
maxConcurrentQueries = 8
maxOutputItems = 500
maxPagesPerRequest = 10
requestDeadline = 2 seconds
~~~

Với 8 truy vấn cùng lúc và mỗi query fetch 100 items, heap có thể cùng chứa hàng trăm items. <code>pageSize=100</code> không có nghĩa bộ nhớ chỉ chứa 100 items.

## 3. Reactive Streams: Publisher, Subscriber và demand

Reactive Streams gồm **Publisher**, **Subscriber**, **Subscription** và, nếu cần, **Processor** (vừa subscribe vừa publish).

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(1)
    P-->>S: onNext(item 3)
    P-->>S: onComplete()
~~~

<code>request(n)</code> với <code>n</code> dương cho phép Publisher phát tối đa số <code>onNext</code> đã được yêu cầu nhưng chưa đáp ứng. Subscriber có thể xin thêm. <code>cancel()</code> thể hiện không cần tiếp tục.

### 3.1. Demand phía Java không bằng số network requests

Một Publisher có thể tuân thủ downstream demand nhưng driver vẫn fetch **một batch/page** từ server trước khi phát item đầu tiên, có thể có internal buffers và prefetch. <code>request(1)</code> **không chứng minh** từ server chỉ đọc một record. Cách chuyển demand tới remote I/O phụ thuộc driver, protocol, fetch size và implementation.

### 3.2. Demand thay đổi đơn vị qua operator

~~~text
Flux<Page<Order>>
    -> flatten pages
Flux<Order>
~~~

Downstream <code>request(1)</code> nói về **một Order**. Upstream có thể có Publisher phát **Page** với 100 Order. Operator chuyển demand giữa hai cấp; cần đo số pages fetch thay vì suy từ request(n) ở cuối pipeline.

### 3.3. Kết thúc, lỗi và cancellation

Publisher phát <code>onComplete</code> hoặc <code>onError</code> để kết thúc. Error handling là hợp đồng riêng, không tự được giải quyết bởi backpressure. Với cancellation, driver có thể dừng fetch kế tiếp/đóng cursor nhưng một remote request đã gửi có thể vẫn chạy; **timeout/cancel không chứng minh write chưa commit**.

## 4. Cold vs hot source và reactive không tự là nonblocking

**Cold Publisher** thường khởi động việc tạo dữ liệu cho từng subscription:

~~~java
Mono<Order> source = Mono.defer(
    () -> repository.findById("ord-101"));
~~~

Hai subscriptions có thể dẫn tới hai query calls; <code>retry</code> cũng có thể tạo một subscription mới. Với read, điều này đôi khi chấp nhận được; với write/increment, retry phải có stable operation ID hoặc conditional update.

**Hot Publisher** có thể phát liên tục ngoài tốc độ downstream, ví dụ Redis Pub/Sub hoặc live telemetry. Khi producer gửi 100.000 events/s mà subscriber chỉ xử lý 1.000 events/s, 99.000 events/s còn lại phải được throttle, buffer, drop theo policy hoặc đưa vào durable broker. Không có operator nào tự vừa giữ mọi event vừa dùng memory hữu hạn dưới chênh lệch vô hạn.

### 4.1. Bọc blocking API trong Mono chưa đủ

~~~java
Mono.fromCallable(() -> blockingClient.getItem(key))
~~~

Mã này vẫn là **blocking I/O** khi thực thi. Nếu subscribe trên Netty event loop, nó có thể chặn event loop. Có thể tạm offload sang <code>Schedulers.boundedElastic()</code> với bulkhead/deadline, nhưng không gọi đó là nonblocking driver thật. Ưu tiên SDK async/reactive phù hợp khi workload yêu cầu.

### 4.2. Dữ liệu quan trọng không được drop tùy tiện

Các operators như <code>onBackpressureDrop</code> hoặc <code>onBackpressureLatest</code> có thể hữu ích cho trạng thái UI ephemeral nơi chỉ giá trị mới nhất có nghĩa, nhưng **không** phù hợp cho thanh toán, outbox, audit, transaction events hoặc các phép đếm cần đủ samples. Bản thân lựa chọn “được phép mất dữ liệu” phải là một business contract.

## 5. Page size: độ hạt của một lần fetch

Các driver có các tham số gần nghĩa:

~~~text
MongoDB cursor batchSize
Cassandra pageSize / fetchSize
DynamoDB Query Limit và giới hạn page service
Neo4j fetchSize của driver/protocol
Redis SCAN COUNT (chỉ là hint)
~~~

Không có chuẩn chung nói page size 100 luôn đồng nghĩa 100 rows cho một network round-trip hoặc 100 phần tử tồn tại trong heap. Có thể có giới hạn theo bytes, driver-level prefetch, server-side cursor hoặc API pagination với continuation token.

### 5.1. Page size quá nhỏ

- Tăng round trips và request overhead.
- Latency tổng tăng khi page fetch nối tiếp.
- Giảm throughput khi network RTT lớn.
- Có thể giảm memory/burst nhưng khiến backend xử lý nhiều RPC.

### 5.2. Page size quá lớn

- Tốn heap để deserialize nhiều records.
- Thời gian tới item đầu có thể cao hơn.
- Tăng bytes tải về nếu client cancel sớm.
- Tăng thời gian giữ cursor/connection trong vài implementation.
- Dễ gặp request/payload limits.
- Tăng memory amplification khi nhiều requests song song.

### 5.3. Page size khác total limit

Một HTTP API yêu cầu tối đa 30 Orders có thể dùng DB page size 100 để giảm round trips nhưng **vẫn phải dừng ở 30 phần tử trả HTTP**. Ngược lại, page size 30 không tự dừng truy vấn sau 30 khi subscriber tiếp tục yêu cầu.

### 5.4. Ước lượng memory của các page

Một xấp xỉ:

\[
M_{\text{pages}} \approx C \times P \times B \times K
\]

Trong đó <code>C</code> là số queries đang fetch, <code>P</code> là item/page, <code>B</code> là bytes **decoded** mỗi item, <code>K</code> là số pages tồn tại đồng thời per query do prefetch/buffering. Ví dụ <code>C=16, P=200, B=8 KiB, K=2</code>:

~~~text
16 × 200 × 8 KiB × 2 = 50 MiB
~~~

Con số này **chưa tính** HTTP buffers, object overhead, mapping, thread stacks, retry queues, cache và GC. Item 2 KiB trên wire có thể chiếm nhiều hơn trong JVM; phải đo tải thật.

## 6. Concurrency limit là số thao tác đang xử lý

Concurrency là số query/IO operations **chưa hoàn tất**, không phải số rows trong page hay số requests mỗi giây.

~~~text
maxConcurrentQueries = 8
query latency trung bình = 100 ms

Throughput xấp xỉ lý tưởng:
8 / 0.1s ≈ 80 queries/second
~~~

Nếu latency tăng từ 100 ms lên 500 ms, concurrency=8 có thể chỉ đáp ứng khoảng 16 queries/s. Tăng concurrency gấp mười đôi khi làm backend chậm thêm do tranh tài nguyên. Mục tiêu là tìm **điểm bền vững** theo throughput, p99, queue size và load.

### 6.1. Little's Law

Với hệ ổn định:

\[
L = \lambda \times W
\]

- <code>L</code>: trung bình số work items trong hệ;
- <code>λ</code>: throughput/arrival rate bền vững;
- <code>W</code>: thời gian trung bình một work item tồn tại.

Nếu 100 requests/s với thời gian 0,5 s thì trung bình khoảng 50 requests tồn tại. Nếu database bền vững chỉ làm 60/s trong lúc ingress 100/s, không có admission control thì queue sẽ tiếp tục tăng.

### 6.2. Concurrency phải có nhiều scope

| Scope | Minh họa | Bảo vệ |
|---|---|---|
| Per request | 4 child queries | Một HTTP request không chiếm hết pool |
| Per route | 32 active large reads | Route nặng không lấn route nhẹ |
| Per tenant | 8 active reads | Fair share |
| Per backend | 64 active operations | Database/connection pool |
| Per partition key | 2 hot-key writes | Tránh dồn cùng logical partition |
| Background jobs | 4 backfill workers | Không gây nghẽn online traffic |

Ngưỡng ví dụ cần benchmark. Khi có nhiều bulkheads cần xác định acquisition order, thời gian chờ và release khi complete/error/cancel để không deadlock hoặc leak permits.

## 7. Rate limit, bulkhead và backpressure khác nhau

**Rate limit** giới hạn tần suất khởi phát (ví dụ 100 requests/s). **Concurrency limit/bulkhead** giới hạn số request đang chạy (ví dụ 8 active). Rate limit 100/s vẫn có thể tạo 1.000 requests in-flight khi response mất 10 giây. Backpressure của từng HTTP stream không ngăn 200 streams độc lập cùng mở 200 database cursors.

**Circuit breaker** ngăn gửi tiếp khi backend đã lỗi theo policy; nó không thay rate limit, request deadline hay retry budget. Một hệ thường cần phối hợp tất cả.

### 7.1. Admission control thay vì queue vô hạn

Khi không cấp được slot trong thời gian chờ cho phép, trả lỗi overload có kiểm soát như HTTP 429/503 tùy hợp đồng, có Retry-After khi thích hợp. Không tích lũy vô hạn pending requests dẫn tới OOM rồi làm sập cả service.

### 7.2. Work fairness

Một tenant có lượng request lớn không được chiếm toàn bộ slots đến mức tenant khác starve. Có thể dùng per-tenant quotas, bounded queues và weighted fair scheduling. Phải giám sát theo tenant tier/operation và không dùng từng tenant ID làm metric label unbounded nếu cardinality lớn.

## 8. Mười bất biến thiết kế trước khi viết Reactor

1. Không mất event nghiệp vụ khi downstream chậm, trừ khi contract cho phép drop.
2. DB operations in-flight không vượt giới hạn theo backend và tenant.
3. Bộ nhớ buffer/pages có upper bound và được đo.
4. Không đọc vô hạn khi endpoint chỉ cần 100 items.
5. Page token/cursor gắn đúng tenant, query shape và sort conditions.
6. Cancel giải phóng tài nguyên/ngừng cấp work sớm nhất có thể.
7. Timeout write không tự có nghĩa rollback.
8. Retry không nhân đôi side effects.
9. Tenant nóng không gây starvation cho tất cả tenant khác.
10. Load tests/metrics chứng minh giới hạn, không chỉ nhìn return type Flux.

Một cấu hình minh họa:

~~~text
requestedItems = 100
pageSize = 50
maxPages = 5
queryTimeout = 2s
maxInFlightDbCalls = 2
maxBufferedItems = 100
tenantQueueWait = 50ms
~~~

Nếu còn continuation token sau 5 pages, API phải trả cursor để tiếp tục hoặc báo budget exhausted, không âm thầm kết luận đã trả hết lịch sử.

## 9. Reactor: demand, request(n) và cách quan sát

Project Reactor cung cấp <code>Flux</code> (0..n phần tử) và <code>Mono</code> (0..1 phần tử) theo mô hình Reactive Streams. Một ví dụ không dùng database để quan sát demand:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5)
    .doOnRequest(n -> System.out.println("requested=" + n))
    .doOnNext(n -> System.out.println("emitted=" + n))
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            System.out.println("consumed=" + value);
            request(1);
        }
    });
~~~

Ở mức ví dụ này, mỗi lần downstream yêu cầu một phần tử. Khi thay <code>Flux.range</code> bằng <code>Flux</code> từ driver MongoDB/Cassandra/Neo4j, driver có thể fetch một batch ở tầng network. Ví dụ chỉ chứng minh luồng <code>request(n)</code>, **không đo bytes/round trips của backend**.

### 9.1. doOnRequest để quan sát, không làm quota

~~~java
return source
    .doOnRequest(n -> metrics.recordDemand(n))
    .doOnCancel(() -> metrics.incrementCancel())
    .doFinally(signal -> metrics.incrementTerminal(signal));
~~~

Những hooks trên giúp hiểu subscription lifetime; chúng không tự dừng producer hay giới hạn số DB operations. <code>doFinally</code> chạy khi complete, error hoặc cancel theo contract Reactor và hữu ích cho cleanup/metrics, nhưng không nên dùng hook logging làm nơi thực hiện database write quan trọng không-idempotent.

### 9.2. request(Long.MAX_VALUE) là demand không giới hạn

Một subscriber có thể yêu cầu số lượng rất lớn (thực tế unbounded demand). Nhiều terminal collectors hoặc subscribe consumers có thể truyền upstream demand lớn. Nếu source là stream hàng triệu rows, vẫn cần <code>take</code>, pagination boundary, timeout và memory budget; đừng giả định mọi downstream tự yêu cầu từng item nhỏ.

### 9.3. limitRate chia lô yêu cầu ở pipeline

~~~java
Flux<Order> regulated = orders
    .limitRate(64);
~~~

<code>limitRate</code> là operator điều chỉnh cách **request demand tới upstream theo các đợt**. Nó **không** phải:

- DB page size 64;
- hard upper bound của mọi objects đang nằm trong driver;
- global limit 64 queries;
- giới hạn tổng 64 records trả tới HTTP;
- một rate limiter 64 requests/second.

Reactor có cơ chế replenishment dựa trên high/low tide; cách chính xác phụ thuộc phiên bản/cấu hình. Luôn đo <code>doOnRequest</code> ở từng stage và số DB fetch thực.

## 10. flatMap: concurrency là giới hạn subscriptions đồng thời

Một anti-pattern:

~~~java
Flux<Order> orders = Flux.fromIterable(orderIds)
    .flatMap(id -> repository.findById(id));
~~~

Khi có hàng nghìn IDs, default concurrency/prefetch của <code>flatMap</code> (phụ thuộc overload/phiên bản) có thể cho phép nhiều inner subscriptions đồng thời hơn backend chịu được. Đừng dựa vào default. Ghi rõ limit:

~~~java
Flux<Order> orders = Flux.fromIterable(orderIds)
    .flatMap(
        id -> repository.findById(id),
        8,   // tối đa số inner Publishers đồng thời
        1    // prefetch của mỗi inner Publisher
    );
~~~

Trong ví dụ này, <code>findById</code> trả về <code>Mono&lt;Order&gt;</code>, nên prefetch=1 cho mỗi inner Mono không mang ý nghĩa batching lớn. Giá trị **8** giới hạn những inner publishers đang được subscribe bởi chính operator; nó không tự giới hạn mọi queries từ các HTTP requests khác.

### 10.1. flatMap có thể đổi thứ tự kết quả

Nếu ID1 mất 500 ms nhưng ID2 chỉ 10 ms, kết quả ID2 có thể phát trước ID1. Với endpoint không yêu cầu thứ tự, điều này có thể tốt. Với lịch sử phải giữ ordering, cần chọn:

~~~java
Flux<Order> ordered = Flux.fromIterable(orderIds)
    .concatMap(id -> repository.findById(id));
~~~

<code>concatMap</code> xử lý inner publishers nối tiếp, giữ thứ tự và thường giảm concurrency xuống một trong stage này. Đổi lại, tổng latency tăng nếu phải chờ từng request.

### 10.2. flatMapSequential vẫn có concurrency

~~~java
Flux<Order> orderedConcurrent = Flux.fromIterable(orderIds)
    .flatMapSequential(
        id -> repository.findById(id),
        8,
        1
    );
~~~

<code>flatMapSequential</code> có thể subscribe nhiều inner sources đồng thời nhưng trả kết quả theo thứ tự upstream. Nếu một inner ở đầu rất chậm còn các inner phía sau phát nhiều records nhanh, operator có thể phải **buffer reordering results**. Giữ thứ tự không đồng nghĩa memory vô hạn được giải quyết; vẫn cần concurrency/prefetch/buffer budget.

### 10.3. Khi nào chọn operator?

| Operator | Giữ thứ tự? | Concurrency | Rủi ro cần xét |
|---|---|---|---|
| <code>map</code> | Có | Không tự phát async work | Gọi blocking I/O trong map có thể chặn event loop |
| <code>flatMap</code> | Không cam kết order | Có, nếu giới hạn | Quá nhiều inner sources |
| <code>concatMap</code> | Có | Thường tuần tự một inner | Latency dồn nối tiếp |
| <code>flatMapSequential</code> | Có | Có | Reordering buffer khi first inner chậm |
| <code>switchMap</code> | Chỉ ưu tiên newest inner | Hủy inner cũ | Có thể bỏ kết quả nghiệp vụ cần lưu |
| <code>merge</code> | Không cam kết order | Có | Hot sources và demand |
| <code>zip</code> | Ghép theo cặp tín hiệu | Nhiều nguồn | Chờ nguồn chậm, nguồn hết sớm |
| <code>buffer</code> | Nhóm thành list | Không phải DB page | Memory tăng theo batch size |

### 10.4. flatMap concurrency khác số connections

Driver có thể multiplex requests, chia sẻ connection pool hoặc giữ server-side cursors. <code>flatMap(...,8)</code> không chứng minh backend chỉ mở tám TCP connections; nó giới hạn subscriptions bên trong operator. Đồng thời một inner publisher có thể phát nhiều network fetches và giữ tài nguyên trong vòng đời dài. Cần quan sát connection pool, server request counts và in-flight ops riêng.

## 11. Prefetch không đồng nhất với database page size

Trong nhiều overload Reactor, <code>prefetch</code> là số phần tử được yêu cầu trước từ một inner Publisher, không phải tham số gửi đến database. Ví dụ:

~~~java
Flux<LineItem> lines = orderIdsFlux
    .flatMap(
        orderId -> repository.findLines(orderId),
        4,
        16
    );
~~~

Nếu <code>findLines</code> trả <code>Flux&lt;LineItem&gt;</code>, Reactor có thể yêu cầu một số items từ mỗi inner để duy trì throughput. Driver lại có thể dùng fetch size 100 rows. Một hệ có thể cùng tồn tại:

~~~text
HTTP downstream demand = 1 item
Reactor inner prefetch = 16 items
Cassandra pageSize = 100 rows
flatMap concurrency = 4 query streams
driver internal buffering = tùy implementation
~~~

Không lấy bốn số trên rồi tuyên bố memory chắc chắn bằng 4×16; có thể có pages đã được fetch và decoded. Cần benchmark theo định dạng dữ liệu thật.

### 11.1. Prefetch lớn khi nào có lợi?

- I/O có latency lớn nhưng downstream tiêu thụ nhanh, bộ nhớ đủ.
- Cần pipeline dữ liệu nhỏ đã được kiểm soát.
- Driver có flow control và connection pool phù hợp.
- Có test cho trường hợp client đọc chậm/cancel.

### 11.2. Prefetch nhỏ khi nào có lợi?

- Rows lớn, chứa nested documents/BSON.
- Subscriber xử lý CPU nặng hoặc network HTTP chậm.
- Bài toán cần response nhanh cho từng item, không cần full batch.
- Cần giảm memory amplification khi nhiều subscriptions.

Giảm prefetch quá thấp có thể làm nhiều network/wakeup overhead; không có mặc định tối ưu cho mọi workload.

## 12. Buffering: chấp nhận overflow hay từ chối công việc?

Một buffer vô hạn là cách hoãn lại vấn đề quá tải, không phải giải pháp:

~~~java
// ANTI-PATTERN khi source có thể nhanh hơn downstream vô hạn.
Flux<Event> unsafe = source.onBackpressureBuffer();
~~~

Với nguồn push liên tục, heap sẽ tăng khi producer vượt consumer. Một bounded buffer thay đổi đặc điểm lỗi:

~~~java
Flux<Event> bounded = source
    .onBackpressureBuffer(256);
~~~

Khi buffer tới giới hạn, cách operator báo overflow và dữ liệu bị xử lý theo semantics Reactor phiên bản cụ thể; không tự giả định “đầy thì database sẽ tự chờ” nếu nguồn không thể pause. Với sự kiện giao dịch, **overflow nên được biểu hiện rõ để upstream retry từ durable log**, thay vì âm thầm drop.

### 12.1. Drop và latest chỉ dùng khi domain cho phép

~~~java
// Chỉ phù hợp dữ liệu cập nhật nhanh mà giá trị cũ không còn cần.
Flux<SensorGauge> uiOnly = liveGaugeUpdates
    .onBackpressureLatest();
~~~

Ví dụ UI hiển thị “nhiệt độ hiện tại” có thể chấp nhận bỏ các trạng thái cũ, nhưng ngay cả telemetry dùng để tính **thống kê trung bình** thì drop samples sẽ thay đổi aggregate. Không áp dụng <code>onBackpressureLatest</code> vào event-driven account balance, payment, outbox hoặc audit stream.

### 12.2. Buffer là bytes chứ không chỉ item count

Một buffer 256 items có thể là 256 IDs vài chục bytes, hoặc 256 documents 1 MiB mỗi item. Đặt memory budget theo **decoded bytes** và giới hạn item size/input schema. Nếu value sizes không đồng đều, item-count cap là cần nhưng chưa đủ.

### 12.3. buffer(n) và bufferTimeout

~~~java
Flux<List<Event>> batches = events
    .bufferTimeout(100, Duration.ofMillis(200));
~~~

Operator tạo batches tối đa theo count/time (chi tiết timing/backpressure phụ thuộc version), giúp nhóm writes phù hợp với backend. Nó không tạo exactly-once behavior, không tự flush thành durable transaction và không biến một queue vô hạn thành bounded chỉ vì mỗi list có 100 items. Cần kiểm soát số **batches đang chờ**, batch payload size, error/timeout và retry.

### 12.4. Đừng collectList trên luồng không hữu hạn

~~~java
Mono<List<Event>> all = repository.findAll().collectList();
~~~

Nếu <code>findAll()</code> trả hàng triệu events hoặc vô hạn, <code>collectList()</code> giữ toàn bộ kết quả cho đến khi complete. Nó loại bỏ lợi thế memory-bounded streaming. Chỉ dùng khi có upper bound rõ (ví dụ trước đó đã <code>take(100)</code> và biết driver fetch semantics).

## 13. Scheduler và blocking I/O: boundedElastic là cầu nối, không là phép màu

Khi chỉ có API blocking, một cách bridge tạm thời:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Order> order = Mono
    .fromCallable(() -> legacyBlockingRepository.findById("ord-101"))
    .subscribeOn(Schedulers.boundedElastic());
~~~

<code>boundedElastic</code> đưa blocking work sang scheduler thích hợp hơn event loop, nhưng:

- Vẫn sử dụng threads/connections và có queueing.
- Cần global concurrency, pool size, timeout và cancellation policy riêng.
- Cancel của Reactor không luôn interrupt/abort được blocking driver call đang chạy.
- Nếu mỗi DB call giữ thread đến khi xong, throughput có giới hạn tài nguyên.
- <code>publishOn</code>/<code>subscribeOn</code> thay đổi nơi thực thi signals, **không** tự làm blocking client trở thành async I/O.

### 13.1. Tránh block() trong luồng reactive

~~~java
// ANTI-PATTERN trong WebFlux event-loop.
Order order = repository.findById(id).block();
~~~

<code>block()</code> vừa có nguy cơ làm chậm hoặc bị từ chối trên nonblocking event loop, vừa phá khả năng truyền demand/cancel mạch lạc. Ở boundaries đồng bộ như test/CLI có thể cân nhắc block với timeout; trong request pipeline reactive nên compose Mono/Flux bằng operators.

### 13.2. Phân biệt concurrency và số threads

Một reactive driver có thể xử lý nhiều I/O operations với ít event-loop threads. Nhưng serialization, TLS, BSON decoding, JSON mapping và CPU-heavy transforms vẫn cần CPU. Concurrency lớn hơn số threads không có nghĩa CPU load miễn phí; tránh CPU nặng trên Netty event loop và đặt scheduler riêng khi thích hợp.

## 14. Giới hạn concurrency cục bộ bằng semaphore không chặn

Một bulkhead đơn giản ở JVM có thể từ chối ngay khi không có slot, thay vì dùng <code>Semaphore.acquire()</code> blocking trên event loop.

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import reactor.core.publisher.Mono;

public final class ReactiveBulkhead {
    private final Semaphore slots = new Semaphore(32);

    public <T> Mono<T> guard(Supplier<Mono<T>> operation) {
        return Mono.defer(() -> {
            if (!slots.tryAcquire()) {
                return Mono.error(
                    new RejectedExecutionException("DB bulkhead full"));
            }
            return Mono.defer(operation)
                    .doFinally(signal -> slots.release());
        });
    }
}
~~~

Ví dụ:

~~~java
Flux<Order> results = Flux.fromIterable(orderIds)
    .flatMap(
        id -> bulkhead.guard(() -> repository.findById(id)),
        8
    );
~~~

Bất biến: mỗi subscription gọi <code>guard</code> nhận tối đa một permit; khi operation phát complete/error/cancel, <code>doFinally</code> giải phóng permit. <code>Mono.defer(operation)</code> giúp trường hợp supplier ném lỗi đồng bộ được Reactor chuyển thành lỗi và đi qua cleanup.

### 14.1. Giới hạn của bulkhead minh họa

- **Permit được nhả lúc Publisher kết thúc/cancel**, không phải chắc chắn lúc server kết thúc remote I/O. Nếu remote work không bị hủy ngay, back-end in-flight thực có thể tạm vượt số permit sau cancel rồi tái cấp.
- Chỉ giới hạn trong **một JVM instance**; 20 pods mỗi pod có 32 slots vẫn có thể tạo tới 640 subscriptions.
- Không triển khai fair queue, tenant quota hay wait deadline; thất bại ngay có thể là đúng hoặc cần thay bằng bounded asynchronous admission.
- Permit không đo số server-side cursor/connections chính xác.
- Với <code>Flux</code> streaming, phải có guard tương ứng cho **toàn lifetime stream**, không dùng một <code>Mono</code> guard cho mỗi page rồi bỏ quên aggregate backend quota.

Với production có thể dùng Resilience4j Bulkhead, custom async semaphore hoặc distributed workload control nếu phù hợp, nhưng phải kiểm tra hỗ trợ cancellation, acquire timeout, metrics và fairness theo library version.

### 14.2. Đừng block() hoặc acquire() để chờ permit trên event loop

Một vòng <code>while (!tryAcquire()) Thread.sleep(...)</code> trên Reactor chain là anti-pattern. Nếu cần queue chờ, dùng admission component không chặn với bounded queue và timeout. Khi quá hạn, reject sớm để bảo vệ heap/DB.

## 15. Đọc từng trang qua API bất đồng bộ: abstraction không phụ thuộc kho

Với một backend trả API theo cursor, mô hình:

~~~java
import java.util.List;
import reactor.core.publisher.Mono;

record DbPage<T>(
        List<T> items,
        String nextCursor
) {}

interface PageFetcher<T> {
    Mono<DbPage<T>> fetch(
            String cursor,
            int pageSize);
}
~~~

Hàm dưới xây luồng đọc tuần tự theo pages, với **page budget hữu hạn**. Nó chỉ minh họa kết nối ở tầng ứng dụng; backend SDK phải triển khai <code>fetch</code> sao cho request thực sự nonblocking.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

static <T> Flux<T> readPages(
        PageFetcher<T> fetcher,
        String cursor,
        int pageSize,
        int pagesRemaining) {

    return Flux.defer(() -> {
        if (pageSize < 1 || pageSize > 500) {
            return Flux.error(
                new IllegalArgumentException("invalid pageSize"));
        }
        if (pagesRemaining <= 0) {
            return Flux.error(
                new IllegalStateException("page budget exhausted"));
        }

        return Mono.defer(() ->
                fetcher.fetch(cursor, pageSize))
            .flatMapMany(page -> {
                Flux<T> current =
                    Flux.fromIterable(page.items());

                String next = page.nextCursor();
                if (next == null || next.isBlank()) {
                    return current;
                }
                return current.concatWith(
                    Flux.defer(() ->
                        readPages(
                            fetcher,
                            next,
                            pageSize,
                            pagesRemaining - 1)));
            });
    });
}
~~~

### 15.1. Vì sao dùng concatWith và defer?

<code>current.concatWith(next)</code> giữ thứ tự page, và Publisher của trang kế tiếp được tạo lazy. Trong mô hình tuần tự, chưa cần fetch page sau cho đến khi nối được stage kế. Tuy nhiên Reactor/driver có thể có riêng prefetch và buffering; ví dụ không bảo đảm memory tuyệt đối là một page khi backend tự prefetch.

<code>pagesRemaining</code> đảm bảo một query không tiếp tục vô hạn. Nếu vẫn còn token sau khi hết page budget, ví dụ phát lỗi có chủ đích; trong HTTP API thật có thể trả continuation cursor cho caller. Không nuốt lỗi và trả một danh sách bị cắt mà không báo.

### 15.2. Trang rỗng vẫn có thể còn cursor

Một số API như DynamoDB Query có thể trả <code>items=[]</code> nhưng <code>LastEvaluatedKey</code> vẫn tồn tại do FilterExpression. Hàm trên tiếp tục nếu nextCursor có; không dựa vào <code>items.isEmpty()</code> để kết luận hết dữ liệu.

### 15.3. Tránh cursor token bị lặp

Trong thực tế, <code>nextCursor</code> phải được validate, gắn tenant/query shape, và nếu backend bất ngờ trả token giống trước trong chuỗi không có progress cần đo/raise error; page budget là hàng rào cuối nhưng không thay consistency/replay logic.

### 15.4. take(n) không tự tạo HTTP page cursor đúng

~~~java
Flux<Order> top100 = readPages(fetcher, null, 50, 10)
    .take(100);
~~~

Đoạn này có thể dừng demand sau 100 Order, nhưng khi page size khác kết quả cần trả hoặc có post-filters, token của **trang fetch cuối** không nhất thiết chỉ vị trí sau phần tử thứ 100. Nếu API trả <code>nextCursor</code>, phải có chiến lược giữ offset trong page hoặc chỉ phát token sau khi xử lý đủ page; đừng làm caller bỏ sót items khi resume.

## 16. Work budget nhiều chiều: số trang, bytes, deadline và fairness

Một API có <code>pageSize=100</code> không an toàn nếu mỗi record có thể 2 MiB hoặc 10.000 HTTP streams cùng mở. Nên phối hợp:

~~~text
maxRowsPerResponse = 500
maxPagesPerResponse = 10
maxPageSize = 100
maxDecodedBytesPerResponse = 8 MiB
maxInFlightPerRequest = 2
maxInFlightPerTenant = 8
maxInFlightPerBackend = 64
maxQueueWait = 50 ms
requestDeadline = 2s
retryAttempts = 2 (ví dụ, theo operation)
~~~

Đây là policy minh họa, không phải cấu hình chung mọi ứng dụng. Với một filter loại 99% dữ liệu, có thể duyệt hết maxPages mà chưa đạt 500 items; nên trả cursor/partial-result status theo contract thay vì loop vô hạn.

### 16.1. Sắp ưu tiên deadline

Nếu API deadline 2 giây và DB request đã chờ queue 1,8 giây, thêm ba retries mỗi lần 2 giây là sai budget. Tính **remaining deadline** cho từng query attempt và không khởi động công việc mới khi thời gian còn lại không đủ.

### 16.2. Budget ở biên read/write

- Read endpoint có thể trả continuation token khi chạm budget.
- Write pipeline không thể drop phần còn lại như read; cần durable queue/backpressure upstream hoặc reject trước khi nhận.
- Background backfill có thể tạm dừng ở checkpoint.
- Live dashboard có thể giảm tần suất update hoặc chỉ giữ latest nếu contract cho phép.

### 16.3. Một work item có nhiều resources

Một query có thể dùng một permit backend, một slot per tenant, một chunk decoded memory và một transaction scope. Khi acquisition qua nhiều quotas, thống nhất thứ tự lấy và nhả, không giữ một permit rất lâu trong lúc chờ permit khác. Nếu có queue chờ, phải bounded; không phát triển distributed semaphore khi local quotas đã đủ và có thể đo.

## 17. MongoDB reactive driver: cursor batchSize và bounded query

MongoDB Reactive Streams Driver cung cấp Publisher theo chuẩn Reactive Streams; khi đọc tập document lớn, driver sử dụng cursors và batch fetching. Ví dụ với dependency và imports tương thích:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Flux;

MongoCollection<Document> collection =
    mongoDatabase.getCollection("orders");

Flux<Document> recent = Flux.from(
    collection.find(
            Filters.and(
                Filters.eq("tenantId", tenantId),
                Filters.eq("customerId", customerId)))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")))
        .batchSize(100)
        .limit(500)
);
~~~

<code>batchSize(100)</code> điều chỉnh cỡ batch theo server/driver limits; <code>limit(500)</code> giới hạn **tổng documents của query**. Một batch có thể chứa ít hơn 100 vì response-size/server behavior. Reactive wrapper không bỏ qua nhu cầu compound index trên tenant/customer/createdAt và global concurrency limit.

### 17.1. Cursor, cancellation và server resources

Một subscription có thể mở cursor ở server. Nếu client ngắt, driver có thể cancel/close cursor tùy trạng thái, nhưng remote work đã gửi có thể tiếp tục trong một khoảng thời gian. 500 HTTP requests độc lập, mỗi request một cursor, vẫn có thể tiêu thụ nhiều tài nguyên dù mỗi stream backpressured.

### 17.2. Deep pagination bằng skip không rẻ

<code>skip(999900).limit(100)</code> có thể khiến server bỏ qua nhiều records. Khi cần paging sâu, cân nhắc **keyset/seek pagination** theo <code>(createdAt,_id)</code> với sort, index và cursor bảo vệ tenant/query shape. Không dùng page size nhỏ để che việc backend phải duyệt rất nhiều rows.

### 17.3. Spring Data ReactiveMongoTemplate

<code>ReactiveMongoTemplate</code>/<code>ReactiveMongoRepository</code> có thể mang lại cách truy cập reactive ở Spring. Nhưng <code>Flux&lt;Order&gt;</code> không tự đồng nghĩa SELECT đã có limit/index, cũng không ngăn <code>collectList()</code> giữ hàng triệu documents. Kiểm tra query shape, cursor batch, memory, mapping CPU và error/cancel hooks trên bản driver đang chạy.

## 18. Redis: SCAN COUNT là hint, Pub/Sub không là durable stream

Các kiểu đọc Redis không giống nhau:

- <code>GET</code>/<code>MGET</code> truy cập theo keys, không cần page theo kiểu SQL.
- <code>SCAN</code> duyệt incremental bằng cursor, COUNT hint.
- Redis Streams dùng <code>XREAD</code>/<code>XREADGROUP</code>, COUNT, consumer groups và ACK.
- Redis Pub/Sub push dữ liệu tới subscribers, **không bảo đảm durable replay mặc định**.

### 18.1. SCAN không bảo đảm trả đúng COUNT items

~~~text
SCAN 0 MATCH session:* COUNT 100
~~~

<code>COUNT 100</code> là hint về lượng scan work, không cam kết page chứa đúng 100 keys. Có thể nhận page rỗng và cursor vẫn khác 0. Một loop phải tiếp tục theo **cursor trả về**, không dừng vì page items rỗng.

~~~text
cursor=0  -> keys=[a,b], next=12
cursor=12 -> keys=[],    next=31
cursor=31 -> keys=[c],   next=0
~~~

Redis SCAN cũng không là snapshot transactionally consistent khi keyspace thay đổi: duplicates có thể xảy ra, một số phần tử mới/xóa trong lúc duyệt có semantics riêng. Nếu cần chính xác tập keys tại một thời điểm, cần thiết kế khác thay vì dùng <code>KEYS *</code> trên production.

### 18.2. Redis Pub/Sub là hot producer

Nếu Pub/Sub phát 50.000 updates/s nhưng browser chỉ tiêu thụ 200/s, phải có chính sách: chỉ giữ latest đối với UI state, chuyển qua durable Stream nếu cần replay, throttle upstream hoặc từ chối subscriptions. <code>onBackpressureBuffer()</code> vô hạn sẽ chuyển overload thành heap exhaustion.

### 18.3. Redis Streams COUNT khác max pending work

~~~text
XREADGROUP GROUP group-a worker-1
  COUNT 100 BLOCK 1000 STREAMS order-events >
~~~

Đây là command trình bày trên nhiều dòng để đọc, cần gửi một lệnh Redis hợp lệ ở triển khai thực. COUNT giới hạn entries một lần đọc; nó không bảo đảm số pending records của consumer group hoặc tổng records xử lý đồng thời ở Java có giới hạn. Java phải điều tiết số downstream writes và ACK theo durable processing contract.

Một entry đã được delivery nhưng chưa ACK có thể nằm trong pending list và được redeliver/claim theo cơ chế Streams; cần stable event ID và idempotent write. Không gọi ACK trước khi canonical operation đã durable theo policy.

### 18.4. Lettuce reactive/async

Lettuce có APIs async/reactive theo phiên bản và các giới hạn sử dụng connection/client phù hợp. Không tạo Redis connection mới cho mỗi key khi không cần. Theo dõi pending commands, request timeouts và memory buffers; việc method trả Mono/Flux không tự giới hạn số commands đang xếp hàng gửi Redis.

## 19. Cassandra: pageSize, AsyncResultSet và paging state

Cassandra truy cập theo partition/clustering key; một SELECT có thể có nhiều trang. Với Cassandra Java Driver 4.x tương thích:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT occurred_at, event_id, payload " +
        "FROM activity_by_customer " +
        "WHERE tenant_id = ? AND customer_bucket = ?")
    .addPositionalValues(tenantId, customerBucket)
    .setPageSize(100)
    .build();
~~~

Tên table/columns là ví dụ và phải phù hợp schema thực; không dùng <code>ALLOW FILTERING</code> thay thiết kế partition key.

### 19.1. AsyncResultSet trả page hiện tại

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

CompletionStage<AsyncResultSet> first =
    cassandraSession.executeAsync(statement);

first.thenCompose(result -> {
    for (Row row : result.currentPage()) {
        // Map một page sang DTO.
    }
    if (!result.hasMorePages()) {
        return CompletableFuture.completedFuture(result);
    }
    return result.fetchNextPage();
});
~~~

Đây chỉ là hai bước để minh họa API, không phải vòng lặp đọc hết rows. <code>currentPage()</code> khác toàn bộ kết quả SELECT; để đọc hết cần compose các pages trong một workflow có giới hạn số trang/bytes/deadline và error handling.

### 19.2. Paging state phải có scope

Paging state không phải stable business ID. Nếu đưa token ra public API, phải bảo vệ integrity và ràng buộc với tenant, query, parameters, driver compatibility và expiry. Không lấy paging state của customer A để query customer B. Paging nhiều trang cũng không tự tạo ACID snapshot của toàn bộ tập rows trong khi dữ liệu thay đổi.

### 19.3. Reactive driver cần xác minh version

Các driver generations có thể cung cấp reactive execution API và tự quản lý paging. Tên API/fetch policy khác phiên bản; cần kiểm tra driver đang dùng và thử xem downstream demand dẫn tới bao nhiêu pages thực. Không suy <code>executeReactive</code> ở một bản là cú pháp có sẵn trong mọi major.

### 19.4. Một partition nóng không được cứu chỉ bằng pageSize=100

100 HTTP requests × 8 subqueries mỗi request = 800 active operations (trước driver scheduling). Nếu mọi subquery cùng chạm một hot partition, nhỏ page size không làm phân bố tải đều. Cần query design, partition bucketing, per-key limits và metrics latency/throttling, không tăng flatMap concurrency để chữa coordinator overload.

## 20. Neo4j: result streaming, fetch size và graph fan-out

Neo4j Java Driver có reactive APIs theo các thế hệ/phiên bản. Tên classes có thể khác, nhưng nguyên tắc giữ nguyên:

- Driver sống lâu và quản lý connection pooling.
- Session/transaction thuộc một scope công việc, không chia sẻ đồng thời giữa requests.
- Query cần tenant scoping, selective starting point, bounded traversal và projection.
- Fetch size ảnh hưởng cách lấy records giữa server và driver khi phiên bản hỗ trợ.
- Backpressure ở Subscriber không tự giới hạn số paths database phải duyệt.
- Cancel/error phải đóng session/transaction theo driver contract.

### 20.1. Graph traversal có thể nhân rows

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product)
RETURN o.orderId AS orderId, p.sku AS sku;
~~~

Một Customer nhiều Orders và mỗi Order nhiều Product có thể sinh hàng triệu matches. Chỉ <code>limitRate(10)</code> trên Flux kết quả không làm server-side traversal trở nên nhỏ. Cần index Customer, giới hạn Orders từ đúng stage, giới hạn hop/fan-out và đánh giá plan.

### 20.2. LIMIT khác fetchSize

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
      -[:PLACED]->(o:Order)
WITH o
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT 30
RETURN o.orderId AS orderId;
~~~

<code>LIMIT 30</code> giới hạn rows ở giai đoạn Cypher đã chỉ định. Fetch size là điều chỉnh cách truyền records ở driver. Nhưng ngay cả khi trả 30 rows, database có thể duyệt/sort rất nhiều candidate Orders; kiểm tra <code>EXPLAIN</code>/<code>PROFILE</code> trên môi trường thử nghiệm phù hợp.

### 20.3. Tránh session bị đóng trước khi reactive Publisher được subscribe

Một lỗi lifecycle là tạo Session, dựng Publisher lazy rồi đóng Session ngay trước subscription. Result/cursor có thể cần Session còn sống trong suốt consumption. Dùng resource-managed reactive scope và cleanup trên complete/error/cancel, không return lazy Publisher đang giữ tài nguyên đã bị đóng.

### 20.4. Transaction retry không tự giải quyết side effects

Managed transaction callback có thể retry transient errors theo driver policy. Không gửi email, cập nhật Redis counter hoặc gọi payment service trong callback rồi nghĩ rollback Neo4j sẽ đảo được tác dụng bên ngoài. MERGE graph projection vẫn cần unique constraints, stable event IDs và version guard.

## 21. DynamoDB AsyncClient: QueryPaginator và Limit

AWS SDK for Java 2.x hỗ trợ <code>DynamoDbAsyncClient</code> và paginator publisher theo API tương thích. Với DynamoDB Query, paginator có thể phát **QueryResponse pages**, không phải từng item đơn lẻ.

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import reactor.core.publisher.Flux;

QueryRequest request = QueryRequest.builder()
    .tableName("CustomerOrders")
    .keyConditionExpression("#pk = :pk")
    .expressionAttributeNames(Map.of("#pk", "PK"))
    .expressionAttributeValues(Map.of(
        ":pk",
        AttributeValue.builder().s(customerKey).build()))
    .scanIndexForward(false)
    .limit(100)
    .build();

Flux<QueryResponse> pages =
    Flux.from(asyncClient.queryPaginator(request));

Flux<Map<String, AttributeValue>> items =
    pages.concatMapIterable(QueryResponse::items);
~~~

Biến <code>asyncClient</code> là <code>DynamoDbAsyncClient</code> đã được quản lý từ application. Check SDK version thực tế để bảo đảm async paginator triển khai Publisher tương thích với Reactor.

### 21.1. Limit trong DynamoDB không phải số items cuối khi filter

<code>Limit=100</code> của Query giới hạn số items **được đánh giá** mỗi page theo semantics API, không bảo đảm response trả 100 items sau FilterExpression. Page còn giới hạn dữ liệu theo bytes. Page có thể rỗng nhưng vẫn có <code>LastEvaluatedKey</code>; phải tiếp tục khi token tồn tại, không dừng theo <code>items.isEmpty()</code>.

### 21.2. PagePublisher có thể giữ cả page trong memory

Sau <code>concatMapIterable</code>, downstream có thể request một item, nhưng một <code>QueryResponse</code> đã được fetched/decoded. Vì vậy phải đo response bytes, số pages prefetch và in-flight operations; request(1) không chứng minh chỉ có một AttributeValue map trong heap.

### 21.3. GSI eventual và hot partition key

GSI reads eventual, không hỗ trợ strong read. DynamoDB có giới hạn capacity/hot key ngay cả với async publisher; tăng concurrency hoặc retry đồng loạt khi bị throttle có thể làm tình hình tệ hơn. Giới hạn request rate, in-flight requests và backoff có jitter.

### 21.4. Cursor security

<code>LastEvaluatedKey</code> phải được chuyển đúng sang <code>ExclusiveStartKey</code> nhưng không đưa token tùy ý của user vào query tenant khác. Nếu expose HTTP cursor, gắn token với tenant/query shape/index/sort/expiry và bảo vệ integrity; đây không phải permanent event checkpoint.

## 22. Time-series, ClickHouse và search: small page không đồng nghĩa cheap query

| Hệ chuyên dụng | Đơn vị đọc | Nguy cơ |
|---|---|---|
| Time-series DB | Time range/chunk/blocks | Khung thời gian rộng, nhiều points |
| ClickHouse analytics | Result blocks | Server scan hàng tỷ rows trước khi trả ít rows |
| Elasticsearch/OpenSearch | size, PIT/search_after | Deep pagination, snapshot/cursor lifecycle |
| Object storage | File/part/chunk | Giải nén gây tăng heap |
| Event broker | Fetch batch và ACK | Pending deliveries, retry/duplicate |

### 22.1. Elasticsearch/OpenSearch deep pagination

Không dùng <code>from=1_000_000,size=100</code> cho user API khi không có bằng chứng hiệu năng. Với nhu cầu pagination sâu, có thể dùng **PIT + search_after** theo engine/version hỗ trợ, với deterministic sort/tie-breaker và token/cursor expiry. PIT và snapshots có chi phí server-side; Java limitRate không xóa chi phí đó.

### 22.2. ClickHouse và server work

Query ClickHouse có thể stream blocks, nhưng <code>SELECT ... GROUP BY</code> qua nhiều partitions vẫn phải đọc/sắp xếp lượng lớn data trước khi trả vài rows. Kiểm soát filter/time partition, server query quotas, result size, query planning và concurrency, không chỉ giảm prefetch ở Java.

### 22.3. Time-series chính xác không được drop samples

Một Flux của metrics real-time có thể dùng latest-only cho UI nếu business cho phép. Nhưng nếu đang tính SUM/COUNT/AVG của telemetry lịch sử, drop samples dưới backpressure làm đổi kết quả. Khi cần lossless, dùng durable broker hoặc pause/retry với checkpoint.

## 23. Bảng đối chiếu những điều khiển theo backend

| Backend | Điều khiển đọc thường gặp | Không được suy |
|---|---|---|
| MongoDB | find filter/sort/limit, cursor batchSize | batchSize là total limit |
| Redis SCAN | Cursor, MATCH, COUNT hint | COUNT là page length chính xác |
| Redis Streams | COUNT, BLOCK, consumer group pending/ack | ACK tự cho exactly-once DB effect |
| Cassandra | Statement pageSize, async paging, paging state | Paging tạo snapshot ACID toàn rows |
| Neo4j | Cypher LIMIT/traversal bounds, fetch size | Fetch size là server-side LIMIT |
| DynamoDB | Query Limit, LastEvaluatedKey | Limit là số items sau FilterExpression |
| ClickHouse | Server filters/quotas, blocks | Client đọc ít là query rẻ |
| Elasticsearch | size, PIT/search_after | Response nhỏ là shard search rẻ |

**Nguyên tắc:** giới hạn những gì database **phải làm**, những gì driver **đọc trước**, những gì Java **xử lý đồng thời**, và những gì API **trả ra**. Không thể thay bốn lớp đó bằng một operator duy nhất.

## 24. Cancellation, timeout và resource cleanup

Khi HTTP client ngắt, <code>cancel()</code> có thể đi ngược về Publisher, nhưng cần phân biệt:

~~~text
Work chưa được khởi phát:
  Có thể không cần gửi DB request.

Work đã gửi, đang đọc:
  Driver có thể ngừng fetch/đóng cursor,
  nhưng request remote in-flight có thể tiếp tục.

Work đã gửi để ghi:
  DB có thể đã commit trước khi client cancel/timeout.
  Outcome có thể chưa xác định.
~~~

### 24.1. usingWhen cho tài nguyên bất đồng bộ

Nếu một session/cursor cần mở rồi đóng theo vòng đời subscription, Reactor có <code>usingWhen</code>:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

// SessionFactory/SessionHandle là interfaces minh họa
// của ứng dụng, không phải types từ một DB SDK cụ thể.
Flux<Order> rows = Flux.usingWhen(
    sessionFactory.openAsync(),
    session -> session.queryOrders(),
    session -> session.closeAsync(),
    (session, error) -> session.closeAsync(),
    session -> session.closeAsync()
);
~~~

Ví dụ thể hiện các đường cleanup khi complete, error và cancel. Với driver có lifecycle khác, dùng resource API tương ứng; không return lazy Publisher giữ session đã bị đóng trước subscription. Cleanup cũng có thể lỗi, cần metrics/logging và tránh leaked sessions.

### 24.2. Timeout Reactor không luôn là total request deadline

~~~java
Flux<Order> bounded = repository.findOrders(customerId)
    .take(100)
    .timeout(Duration.ofSeconds(2));
~~~

Với overload thời lượng cơ bản, timeout có thể là **khoảng chờ tín hiệu kế tiếp**, không phải một deadline tuyệt đối từ đầu đến cuối HTTP request. Một stream phát một item mỗi giây có thể chạy lâu hơn 2 giây. Để ràng buộc total deadline, tính deadline ở gateway/app và remaining budget cho toàn bộ operations, đồng thời dùng driver-level request/connect/acquisition timeouts thích hợp.

### 24.3. Retry có thể resubscribe cold Publisher

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Flux<Order> retried = repository.findOrders(customerId)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(1))
            .jitter(0.5)
            .filter(TransientDbFailure.class::isInstance)
    );
~~~

<code>TransientDbFailure</code> là một **exception class minh họa do ứng dụng định nghĩa**, không phải type phổ quát của mọi driver. Với reads theo cursor, retry có thể mở query mới và **lặp items đã phát ra**. Với writes, lost response sau commit khiến retry có thể tạo double side effects. Phải phân loại errors, giới hạn attempts, áp jitter và total deadline, đồng thời xét retries **của cả SDK lẫn Reactor**.

### 24.4. Cancel không tự trả permit theo thời điểm DB dừng

Trong bulkhead ở phần 14, <code>doFinally(CANCEL)</code> nhả permit khi subscription hủy. Nếu remote I/O không hủy ngay, database vẫn có request active sau lúc permit được nhả. Do đó local permits **không phải phép đo tuyệt đối** của server active requests; cần timeouts phía driver/server, metrics và load tests khi cancel dồn dập.

### 24.5. Incomplete stream và API contract

Nếu response streaming đã gửi 100/500 items rồi lỗi, client đã thấy một phần data. Không thể tùy tiện retry toàn query rồi viết lại 100 items đầu lên cùng response như chưa có gì xảy ra. Cần idempotent client processing, continuation cursor có semantics rõ, hoặc một API trả page atomically (không streaming partial response) cho use case yêu cầu.

## 25. Retry, idempotency và nhất quán xuyên nhiều kho

Một Java service có thể ghi MongoDB rồi cập nhật Redis, Cassandra và Neo4j. Không có backpressure operator nào biến các writes này thành một transaction ACID chung.

~~~mermaid
flowchart TD
    A["Business command"] --> B["MongoDB authoritative write"]
    B --> C["Outbox event"]
    C --> D["Bounded consumer/projector"]
    D --> E["Redis cache"]
    D --> F["Cassandra timeline"]
    D --> G["Neo4j graph read model"]
    H["Retry + dedupe + reconciliation"] -.-> D
~~~

### 25.1. Durable backlog là nơi hấp thụ chênh lệch lâu dài

Nếu downstream Cassandra chậm trong 30 phút, buffer JVM không nên giữ vô hạn tất cả events. Với durable broker/outbox, projector giảm số active reads/writes và backlog ở hệ có retention/monitor phù hợp. Chỉ ACK source sau khi đã có durable outcome theo contract; crash sau DB commit trước ACK gây redelivery và đòi idempotent effects.

### 25.2. Concurrency không tạo correctness

Hai workers xử lý cùng eventId:

~~~text
worker A: begin write eventId=e7
worker B: begin write eventId=e7
~~~

Nếu cả hai check Redis “chưa xử lý” rồi ghi một backend không condition, vẫn có race. Cần unique key, conditional update, transaction hoặc dedupe ở authoritative store. Giảm concurrency có thể làm race ít xảy ra hơn nhưng **không chứng minh** exactly-once behavior.

### 25.3. Lỗi và điều nên làm

| Trường hợp | Hướng xử lý |
|---|---|
| Bulkhead full trước khi nhận work | Reject nhanh 429/503 theo contract |
| Read deadline hết | Báo lỗi/partial cursor rõ, không nuốt |
| Write timeout, outcome unknown | Stable ID, status lookup/idempotent retry |
| Projection lag | Trả eventually consistent/pending status |
| Permanent schema/auth error | Reject/quarantine, không retry vô hạn |
| Throttling/transient | Backoff+jitter, giảm concurrency |
| Invalid cursor | Reject, yêu cầu truy vấn lại |
| Replayed event | Dedupe/canonical upsert, không tăng counter hai lần |

### 25.4. Retry budget cùng request deadline

Một HTTP request có deadline 2 giây mà queue wait hết 1,8 giây không nên mở thêm ba attempts với mỗi attempt timeout 2 giây. Tính remaining budget, giới hạn attempts ở tầng app và biết SDK còn có retry nội bộ. Nếu đã quá deadline, không khởi phát một write mới không cần thiết.

## 26. Dynamic concurrency, fairness và hot keys

Một giới hạn concurrency cố định có thể đủ; với workload thay đổi mạnh, một **adaptive concurrency controller** có thể điều chỉnh số slots theo latency/throttling:

~~~text
Backend khỏe, p95 ổn định, ít throttle:
  Tăng slots từ từ tới hard maximum.

p95 tăng mạnh hoặc lỗi throttling:
  Giảm slots nhanh, tăng backoff.

Queue wait cao nhưng backend không bão hòa:
  Kiểm tra bottleneck ở app/driver pool.
~~~

Đây là ý tưởng tổng quát, không phải thuật toán hoàn chỉnh. Thiết kế thực tế cần min/max, hysteresis, cooldown, metric windows và load tests để không dao động.

### 26.1. Sửa query shape trước khi tăng concurrency

Một MongoDB scan thiếu index, Cassandra partition nóng, DynamoDB GSI hot key hoặc Neo4j traversal không giới hạn sẽ không tự nhanh nhờ thêm 20 subscriptions. Cần sửa filter/index/partition/graph query, sau đó mới tune concurrency.

### 26.2. Tách quota theo operation class

~~~text
pointLookup:         64 active slots
customerTimeline:    16 active slots
analyticsExport:      2 active slots
backgroundReindex:    1 active slot
~~~

Các ngưỡng minh họa. Tính thêm **global cap**, vì tổng quotas vượt capacity database vẫn có thể gây quá tải. Cho tenant nhỏ có slots tối thiểu nếu cần fairness; một tenant lớn không được chiếm toàn bộ queue.

### 26.3. Rate limit và inflight budget cùng cần thiết

Rate limiter bảo vệ khỏi burst requests/giây; bulkhead bảo vệ active operations khi latency tăng. Có thể cần per-partition-key limiter nếu hot key được phát hiện; quota toàn backend không luôn ngăn một logical partition bị dồn hàng triệu writes.

### 26.4. Scale-out nhân tổng tải

Nếu mỗi pod có 32 slots và deployment lên 20 pods, ứng dụng có thể tạo tới 640 subscriptions tương ứng. Không suy con số này đúng bằng 640 TCP connections, nhưng nó có thể vượt năng lực database. Khi autoscale, cần capacity budgeting toàn cluster và quan sát backend active work thực.

## 27. Observability: đo theo từng tầng, không chỉ HTTP throughput

Một hệ reactive không thể được đánh giá chỉ bằng số requests/s thành công. Cần metrics cho demand, backend I/O và data correctness.

| Tầng | Chỉ số | Vấn đề phát hiện |
|---|---|---|
| HTTP/WebFlux | Active streams, cancel rate, response bytes, deadline | Client chậm hoặc hủy |
| Reactor | Demand traces theo sampling, buffered count, overflow | Prefetch/queue sai |
| Application bulkhead | In-flight, queue wait, reject count | Admission và fairness |
| Driver | Open cursors, pending requests, pool acquire time | Resource leaks/saturation |
| Database | Slow query, throttle, CPU, latency, DB hits | Hot key/scan/server overload |
| Paging | Pages/request, items/page, scanned vs returned | Work budget/filter waste |
| Memory | Heap, direct buffers, allocation/GC pause | Memory amplification |
| Retry | Attempts/command, exhausted budget | Retry storm |
| Correctness | Missing IDs, duplicate effects, cursor gaps | Không mất/lặp dữ liệu |
| Cross-store | Outbox/projection lag, DLQ age, mismatches | Eventual convergence |

### 27.1. Phân biệt subscription với DB request

Một HTTP stream có thể vẫn mở khi chưa được cấp bulkhead permit. Ngược lại, subscription đã cancel nhưng remote query vẫn còn active trong một thời gian. Vì vậy các số liệu khác nhau:

~~~text
app.active.subscriptions
app.bulkhead.permits.used
sdk.pending.network.requests
db.active.commands
~~~

Không đặt chung tên <code>activeQueries</code> rồi suy chúng có cùng giá trị. Theo dõi thực tế những metrics được driver/backend hỗ trợ.

### 27.2. Đo bytes và items cùng nhau

100 records×100 bytes hoàn toàn khác 100 records×1 MiB. Cần size histograms, maximum decoded item size, page count, number of pages prefetched và buffer occupancy. Giới hạn 256 items không bảo đảm memory nhỏ nếu document size rất lệch.

### 27.3. Count, ScannedCount và request cost

Trong DynamoDB, <code>Count</code> khác <code>ScannedCount</code> khi filter loại các items đã được đánh giá. Với MongoDB/Neo4j/Cassandra, chi phí được quan sát bằng explain/metrics đặc thù, không dùng chung một khái niệm “ScannedCount” cho tất cả NoSQL stores.

### 27.4. Không đưa eventId vào metric labels

Event IDs, full cursor tokens, raw user IDs và timestamps có cardinality cao hoặc nhạy cảm. Dùng operation name, route, backend, error class và tenant tier đã giới hạn cardinality; chi tiết request nằm trong tracing/audit có phân quyền.

### 27.5. Trace một request đọc nhiều trang

~~~text
HTTP GET /activities
 -> authorize tenant
 -> acquire bulkhead
 -> DB page 1
 -> decode and emit
 -> DB page 2
 -> client cancellation
 -> cursor cleanup
 -> release permit
~~~

Ghi page size/count, bytes, duration, in-flight state, cancel signal và cleanup result. Nếu page 3 đã được prefetch trước cancel, kiểm tra driver behavior thay vì mặc định mọi pending remote request dừng tức thì.

## 28. Kiểm thử demand, concurrency và pagination

Dùng Reactor Test <code>StepVerifier</code> để kiểm tra hợp đồng demand trên Publisher nhỏ:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
~~~

Test này minh họa request(n) ở Reactor, **không chứng minh** MongoDB chỉ fetch đúng hai documents từ server.

### 28.1. Peak concurrency ở một flatMap

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

AtomicInteger active = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

var result = Flux.range(0, 100)
    .flatMap(i -> Mono.defer(() -> {
        int now = active.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
        return Mono.delay(Duration.ofMillis(10))
            .thenReturn(i)
            .doFinally(sig -> active.decrementAndGet());
    }), 8)
    .collectList()
    .block(Duration.ofSeconds(10));

// Với JUnit, ưu tiên assertions chính thức.
assert result != null && result.size() == 100;
assert peak.get() <= 8;
~~~

Đây là phép đo **inner Publisher subscriptions trong một operator**, không là số TCP connections backend. Với 20 HTTP requests mỗi request có <code>flatMap(concurrency=8)</code>, cần thêm bulkhead chung để giới hạn tổng.

### 28.2. Test page rỗng nhưng còn token

Fake PageFetcher trả:

~~~text
Page 1: items=[A,B], cursor=t2
Page 2: items=[],    cursor=t3
Page 3: items=[C],   cursor=null

Expected items: [A,B,C]
~~~

Pipeline không được dừng ở page 2. Với maxPages=2, phải phát lỗi work budget hoặc trả continuation cursor, không tự kết luận dataset đã hết. Test thêm token lặp, invalid tenant, query filter thay đổi và cursor bị giả mạo.

### 28.3. Test cancel

1. Subscriber request một item rồi cancel.
2. Assert không tạo pages vượt chính sách prefetch/in-flight cho phép.
3. Verify cleanup cursor/session và permit release.
4. Nếu source hot, kiểm tra bounded buffers/overflow policy.
5. Với backend thật, quan sát server cursor/request, không chỉ tín hiệu Reactor.

### 28.4. Test timeout và retries

Giả lập read bị transient hai lần rồi thành công; assert max attempts, backoff và total deadline. Giả lập write đã commit nhưng ACK mất, rồi retry cùng stable operationId; assert logical effect chỉ xảy ra một lần. Không chỉ test error mapping mà bỏ qua outcome unknown.

### 28.5. Test tích hợp với driver thật

Một fake source không chứng minh paging ở MongoDB/Cassandra/Neo4j/DynamoDB. Dùng test backend tương ứng để kiểm tra query limit, page continuation, cancellation, sort stability, index/partition key và resource cleanup. Local emulators không mô phỏng đầy đủ network latency, failover, throttling hoặc replication lag; hiệu năng và saturation cần benchmark trên staging phù hợp.

### 28.6. Soak test và slow-consumer

Một test vài trăm milliseconds không phát hiện leaks. Chạy nhiều streams lâu hơn với client đọc chậm, cancel giữa page, errors/retries, skewed item sizes và hot tenants. Quan sát heap, GC, direct buffers, open cursors, pending commands, queue depth và semaphore permits. Sau khi mọi subscriptions kết thúc, tài nguyên phải được giải phóng về baseline phù hợp.

## 29. Anti-pattern và hướng khắc phục

| Anti-pattern | Hậu quả | Thay thế |
|---|---|---|
| Return Flux rồi tin DB tự chịu backpressure | Driver vẫn fetch/buffer lớn | Đo remote fetch và paging |
| request(1) nghĩa một network record | Backend fetch cả page | Phân biệt item demand và page I/O |
| limitRate(64) là DB pageSize | Tuning sai tầng | Dùng SDK fetch size |
| flatMap không set concurrency | Quá nhiều queries | Explicit cap + global bulkhead |
| flatMapSequential là không buffer | Reordering backlog | Cap concurrency/prefetch |
| concatMap cho mọi use case | Throughput thấp khi không cần order | Chọn theo contract |
| onBackpressureBuffer() vô hạn | OOM | Bounded queue/durable upstream |
| onBackpressureDrop() cho payment events | Mất giao dịch | Lossless broker/ACK |
| collectList() trên findAll() | Tích toàn bộ dữ liệu trong heap | Query limits/streaming |
| block() trên Netty event loop | Chặn event loop | Compose reactive/offload có giới hạn |
| Semaphore.acquire() trên event loop | Block threads | Nonblocking admission |
| Tăng concurrency khi backend throttled | Retry storm | Giảm tải, sửa hot key/query |
| Page size là total result limit | Đọc/trả quá nhiều | Server limit và API budget |
| SCAN COUNT như exact page length | Sai pagination | Cursor semantics |
| Dừng khi page rỗng | Bỏ sót các pages sau | Continuation token |
| DynamoDB Limit bằng count sau filter | Kết quả thiếu | Page budget/query đúng index |
| MongoDB skip rất sâu | Chậm dần theo offset | Seek pagination |
| Neo4j fetch size thay Cypher LIMIT | Traversal lớn | LIMIT đúng stage/index |
| Cassandra query không hợp partition | Hot/scan read | Model theo access pattern |
| Cursor token không gắn tenant | Cross-tenant leak | Ký/bind với query scope |
| Timeout coi là rollback write | Duplicate effect | Stable key/idempotency |
| retry() vô hạn | Duplicate/livelock | Classified bounded retries |
| Driver client mới mỗi request | Connection churn | Singleton lifecycle |
| Cancel Reactor nghĩa server dừng ngay | Đánh giá sai in-flight | Cleanup + server metrics |
| Bulkhead per pod quên số replicas | Tổng tải vượt backend | Cluster capacity planning |
| Global quota không per-tenant | Tenant nóng gây starvation | Fair quotas |
| Buffer cap theo số item nhưng không bytes | OOM với documents lớn | Size histograms/byte limits |
| Chỉ đo throughput | Bỏ qua p99/GC/correctness | Multi-dimensional SLO |

### 29.1. Ba câu hỏi review bắt buộc

1. **Nếu downstream ngừng đọc 30 giây:** dữ liệu nằm ở đâu, heap có tăng vô hạn không, producer có thể pause không?
2. **Nếu 1.000 requests đến đồng thời:** có bao nhiêu DB calls in-flight, backend/tenant nào được ưu tiên, khi full thì reject như thế nào?
3. **Nếu write đã commit nhưng response bị mất:** retry có làm sai state hay tạo duplicate effects không?

Một câu trả lời tốt cần query/page limits, resource scope, metrics và bằng chứng test, không chỉ tên Reactor operator.

## 30. Case study: lịch sử đơn hàng với slow HTTP clients

**Bối cảnh:** Order Service có MongoDB authoritative, Cassandra activity timeline, Redis cache và Neo4j cho graph recommendations. API <code>/customers/{id}/activities</code> đọc Cassandra và trả tối đa 100 activities gần nhất; một số client di động đọc rất chậm.

Phiên bản ban đầu:

~~~java
Flux<Activity> unsafe = Flux.fromIterable(customerIds)
    .flatMap(id -> activityRepository.findAllByCustomer(id))
    .onBackpressureBuffer()
    .take(100);
~~~

Vấn đề:

- Một request có thể mở nhiều partition queries.
- <code>flatMap</code> không có explicit concurrency.
- Buffer vô hạn khi downstream chậm.
- <code>take(100)</code> không tự thu hồi công việc đã khởi phát phía remote.
- Không có quota theo tenant hay timeout/retry budget.
- Kết quả có thể đổi thứ tự khi inner queries hoàn tất khác nhau.
- Chưa có stable HTTP cursor cho pagination.

### 30.1. Thiết kế lại từ access pattern

Nếu endpoint hỏi **một Customer**, không query mọi customer IDs. Sử dụng Cassandra partition key theo <code>(tenantId,customerId,timeBucket)</code> hoặc model phù hợp, clustering newest-first, page size và cursor với giới hạn rõ.

~~~text
maxResponseItems = 100
driverPageSize = 50
maxPages = 4
perRequestInFlight = 1
perTenantInFlight = 4
perPodBackendInFlight = 24
admissionWait = 50 ms
totalRequestDeadline = 2 seconds
~~~

Các số trên chỉ để thiết kế bài tập. Nếu lịch sử trải nhiều time buckets, đọc buckets theo thứ tự thời gian với giới hạn fan-out, không mở cùng lúc hàng trăm queries tới mọi tháng rồi sort tại Java.

### 30.2. Memory budget minh họa

Một JVM có tối đa C=24 active queries, page size P=100, mỗi decoded row B=4 KiB và K=2 pages tồn tại đồng thời:

~~~text
M_pages ≈ 24 × 100 × 4 KiB × 2
        = 19.200 KiB
        = 18,75 MiB
~~~

Đó là memory của pages ước lượng, chưa gồm HTTP buffers, object mapping và caches. Với 12 pods, 24 subscriptions mỗi pod tạo capacity demand lớn hơn nhiều so với một pod; không suy chính xác số TCP connections, nhưng phải đo database active commands.

### 30.3. Cancel giữa trang thứ hai

~~~mermaid
sequenceDiagram
    participant H as HTTP Client
    participant J as Java Service
    participant D as Driver
    participant C as Cassandra
    H->>J: GET /activities
    J->>D: fetch page 1
    D->>C: query
    C-->>D: 50 records
    D-->>J: page 1
    J-->>H: stream 50 records
    J->>D: fetch page 2
    H-xJ: disconnect
    J->>D: cancel/cleanup
    Note over D,C: In-flight request có thể còn tồn tại
    J->>J: release resources + metrics
~~~

Không cấp page 3 nếu demand đã hủy và driver không còn work bắt buộc; release session/permit và kiểm tra server-side in-flight. Không hứa page 2 chắc chắn không được hoàn tất.

### 30.4. Tenant nóng và fairness

Nếu tenant-a chiếm 90% requests, global bulkhead 24 slots có thể bị chiếm hết. Per-tenant cap=4, bounded wait và early rejection giúp tenants khác không starve. Nhưng cap=4 không biến một Cassandra partition nóng thành nhiều physical partitions; cần xem lại key/bucketing nếu đó là bottleneck.

### 30.5. Khi nào chuyển query sang read model khác?

Một endpoint yêu cầu tìm dữ liệu xuyên nhiều tenants/customers/time ranges với complex filters có thể không phù hợp Cassandra timeline partition. Cân nhắc search/analytics projection phù hợp và consistency contract, thay vì phát hàng nghìn Cassandra queries rồi hợp nhất ở Java.

### 30.6. Nghiệm thu theo SLO

| Mục tiêu minh họa | Bằng chứng |
|---|---|
| Không quá 100 items/response | Response count |
| Không quá 4 queries/tenant | Peak tenant in-flight |
| Không quá 24 active subscriptions/pod | Bulkhead metrics |
| Queue wait dưới 50 ms | Admission p95/p99 |
| Deadline 2s | Whole-request duration |
| Không bỏ/lặp items khi resume | Cursor integration test |
| Cancel không rò cursor | Resource cleanup test |
| Không retry storm Cassandra | Throttle/retry metrics |
| Hoạt động đúng khi events đến trễ | Canonical data reconciliation |

Ngưỡng là bài toán thiết kế, không phải thông số sản xuất được đề xuất chung cho mọi workload.

## 31. Bài thực hành: thiết kế Reactive NoSQL Access có giới hạn

**Bối cảnh:** Một Java WebFlux service đọc activity timeline từ Cassandra và đôi lúc kết hợp thêm MongoDB Order detail. MongoDB là authoritative order store; Cassandra là timeline projection. Service phải chịu được slow consumers và nhiều requests đồng thời.

### Phần A — Định nghĩa API, query và consistency contract

Hai endpoints:

~~~text
GET /activities?customerId=cust-01&pageSize=50&cursor=...
GET /orders/ord-101
~~~

Yêu cầu:

1. Lấy tenantId từ authenticated context, không tin một query parameter do client tự khai báo.
2. <code>customerId</code> và <code>orderId</code> được validate theo business rules.
3. Timeline Query có partition/clustering key đúng, sort ổn định; nếu trải time buckets phải có max buckets/work budget.
4. API trả page response với opaque nextCursor hoặc streaming với continuation semantics riêng; **không** trả một cursor cho page chưa xử lý hết.
5. Ghi rõ eventual consistency của Cassandra projection so với MongoDB authoritative.
6. Giới hạn pageSize trong khoảng 1..100 và tổng bytes/request.
7. Không dùng Cassandra <code>ALLOW FILTERING</code> như cách chữa một access pattern thiếu index.

### Phần B — Thiết kế PageReader và DTO

~~~java
import java.util.List;
import reactor.core.publisher.Mono;

record ActivityDto(
        String activityId,
        java.time.Instant occurredAt,
        String type
) {}

record ActivityPage(
        List<ActivityDto> items,
        String nextCursor
) {}

record QueryScope(
        String tenantId,
        String customerId
) {}

interface ActivityPageReader {
    Mono<ActivityPage> readPage(
            QueryScope scope,
            String cursor,
            int pageSize);
}
~~~

Khi thực thi:

- Cursor token mang/versioned query shape, tenant scope, sort keys và expiry theo contract.
- Nếu backend page rỗng nhưng token còn, API phải xử lý đúng (có thể đọc tiếp trong bounded work hoặc trả token).
- Nếu trả page nhiều items trong một HTTP response, size của list được giới hạn bằng pageSize/bytes.
- Nếu projection thay đổi giữa requests, nêu rõ có/không có snapshot guarantees.
- Không cho user chọn tên database/table/index tự do.

### Phần C — Đọc có bulkhead và deadline

Một controller/service minh họa, với các dependencies đã inject:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<ActivityPage> getActivities(
        QueryScope authorizedScope,
        String cursor,
        int pageSize) {

    if (pageSize < 1 || pageSize > 100) {
        return Mono.error(
            new IllegalArgumentException("pageSize 1..100"));
    }

    return dbBulkhead.guard(() ->
            activityReader.readPage(
                authorizedScope, cursor, pageSize))
        .timeout(Duration.ofSeconds(2));
}
~~~

Mã giả định <code>dbBulkhead</code> và <code>activityReader</code> là objects đã được inject, và <code>authorizedScope</code> đến từ auth layer. Với một <code>Mono</code> trả page đơn lẻ, timeout 2 giây phù hợp làm thời gian chờ tín hiệu/result cho operation này; nếu endpoint phải gọi nhiều pages/retries, cần **total deadline** bên ngoài điều phối toàn workflow.

### Phần D — Chọn operators theo yêu cầu

Giả sử API cần enrich 100 activities từ MongoDB:

~~~java
Flux<ActivityDto> enriched = Flux.fromIterable(activities)
    .flatMap(
        activity -> mongoBulkhead.guard(
            () -> enrichWithOrder(activity)),
        4,
        1
    );
~~~

Trong đây <code>enrichWithOrder</code> là hàm trả <code>Mono&lt;ActivityDto&gt;</code> được cung cấp bởi service. Tạo các biến thể:

1. <code>flatMap(...,4,1)</code>: chấp nhận out-of-order kết quả.
2. <code>concatMap(...)</code>: giữ thứ tự, xử lý tuần tự.
3. <code>flatMapSequential(...,4,1)</code>: giữ thứ tự output với concurrency và có thể buffer.
4. Không enrich 100 activities nếu UI chỉ cần 20; đặt giới hạn trước stage này.
5. Nếu MongoDB bị throttle, giới hạn concurrency/retry và xem xét batch lookup theo IDs thay vì N+1 queries.

So p95, total latency, order correctness, MongoDB pending requests và memory giữa ba cách trên.

### Phần E — Pagination và resource lifecycle

Dùng fake PageFetcher từ mục 15. Thử:

~~~text
page1=[a,b], next=t2
page2=[],    next=t3
page3=[c],   next=null
~~~

Assert kết quả <code>[a,b,c]</code>. Sau đó:

- Set maxPages=2; phải có lỗi/cursor rõ.
- Giả lập t2 trùng lặp vô hạn; page budget phải dừng.
- Thay tenantId sau khi tạo cursor; server phải từ chối.
- Hủy subscription sau item đầu; resources/permits được release.
- Giả lập lỗi sau page2; quyết định retry toàn query, resume hay báo partial.
- Với record lớn hơn byte budget, phải fail/reject theo contract chứ không giữ vô hạn.

### Phần F — Ảnh hưởng của page size và concurrency

Tạo ba kịch bản:

| Kịch bản | Page size | flatMap concurrency | Dự kiến kiểm tra |
|---|---:|---:|---|
| S1 | 10 | 2 | Ít memory, nhiều round trips |
| S2 | 100 | 8 | Throughput cao hơn nếu backend đủ |
| S3 | 500 | 32 | Có thể tăng heap/GC/p99/throttle |

Không mặc định S3 nhanh nhất. Đo:

- p50/p95/p99 HTTP latency.
- Pages/s, DB calls/s và DB in-flight peak.
- Mean/max decoded bytes per page.
- Heap occupancy, GC pause và direct buffer memory.
- Backend throttling, queue wait, rejection counts.
- Data correctness: đúng item IDs/order, không skip/duplicate.
- Tác động của slow client và HTTP cancellations.

Thử 1 pod rồi 12 pods; đánh giá tổng tải khi nhân replica count.

### Phần G — Fault injection

1. MongoDB read bị temporary timeout.
2. Cassandra query page2 thất bại.
3. Client hủy sau page1.
4. Backend vẫn xử lý một remote request sau cancel.
5. Một tenant gửi 90% traffic.
6. Bulkhead full đúng lúc một request khác tới.
7. Retry từ SDK và Reactor cùng được bật.
8. Write operation commit nhưng response mất.
9. Một Redis Pub/Sub producer vượt downstream tốc độ 100 lần.
10. Outbox projector chậm 30 phút rồi phục hồi.

Với mỗi tình huống, nêu API status, retry behavior, resource cleanup, data consistency và metric cảnh báo.

### Phần H — Báo cáo nghiệm thu

| Tiêu chí | Bằng chứng |
|---|---|
| Reactive contract | Test request(n)/cancel |
| Page correctness | Empty page vẫn tiếp tục nếu còn token |
| Query limit | Không truy vấn vô hạn |
| Connection lifecycle | Không rò cursor/session |
| Concurrency | Peak inner và global backend caps |
| Tenant fairness | Một tenant nóng không làm starvation |
| Memory | Giới hạn decoded bytes/queue |
| Error handling | Transient vs permanent |
| Retry correctness | Stable operation ID, no double effects |
| Deadline | Không vượt total budget do retries |
| Cross-store | MongoDB source/Cassandra eventual view |
| Slow consumer | Không tăng heap không giới hạn |
| Observability | Pages, bytes, pending DB, rejects/lag |
| Production readiness | Staging load test và rollback plan |

**Tiêu chí đạt:** hệ không mở vượt số DB operations cho phép trong phạm vi đã định, không giữ buffer vô hạn khi client chậm, có paging/cursor đúng khi page rỗng, giải phóng tài nguyên trên terminal/cancel, có xử lý timeout/retry an toàn và chứng minh các giới hạn bằng tests cùng metrics.

## 32. Câu hỏi tự đánh giá

1. Backpressure trong Reactive Streams là cơ chế điều khiển gì?
2. <code>Publisher</code>, <code>Subscriber</code> và <code>Subscription</code> khác nhau thế nào?
3. <code>request(n)</code> áp dụng tới item hay một database network request?
4. Vì sao <code>request(1)</code> không chứng minh backend chỉ fetch một row?
5. Cancel có bảo đảm remote write chưa commit không?
6. Mono/Flux có chứng minh I/O nonblocking không?
7. Vì sao <code>Mono.fromCallable(blockingCall)</code> vẫn blocking?
8. Khi nào dùng <code>Schedulers.boundedElastic()</code> và cần giới hạn gì?
9. Cold Publisher có thể gây side effect lặp khi nào?
10. Hot Publisher làm gì khi producer nhanh hơn consumer?
11. <code>limitRate(64)</code> có nghĩa 64 requests/giây không?
12. Page size khác total result limit ở điểm nào?
13. Vì sao page size lớn có thể tăng memory/p99?
14. Vì sao page size nhỏ có thể giảm throughput?
15. Ý nghĩa các biến C, P, B và K trong ước lượng page memory?
16. Concurrency limit khác rate limit như thế nào?
17. Little's Law được dùng để suy điều gì về in-flight requests?
18. Vì sao 8 concurrent queries không bảo đảm 8 TCP connections?
19. <code>flatMap</code> có thể thay thứ tự items không?
20. <code>concatMap</code> có đặc điểm gì về thứ tự và concurrency?
21. <code>flatMapSequential</code> có thể buffer vì sao?
22. Prefetch Reactor có tự đổi batchSize MongoDB không?
23. Nếu 20 HTTP requests, mỗi request flatMap concurrency 8, vì sao cần global cap?
24. Khi nào có thể dùng <code>onBackpressureLatest</code> mà không sai nghiệp vụ?
25. Vì sao <code>onBackpressureDrop</code> không hợp payment/audit events?
26. <code>collectList</code> trên findAll có nguy cơ gì?
27. Khi nào dùng semaphore tryAcquire thay blocking acquire?
28. Permit release khi cancel có bảo đảm DB request đã dừng không?
29. MongoDB batchSize khác limit như thế nào?
30. Vì sao MongoDB skip sâu có thể không phù hợp pagination?
31. Redis SCAN COUNT có cam kết số keys trả không?
32. Redis SCAN page rỗng với cursor khác 0 có nghĩa gì?
33. Redis Pub/Sub khác Redis Streams về durable replay?
34. Cassandra AsyncResultSet.currentPage có trả toàn bộ query không?
35. Paging state Cassandra có là business ID không?
36. Neo4j fetch size có thay Cypher LIMIT được không?
37. Vì sao graph traversal có thể lớn dù client yêu cầu ít records?
38. DynamoDB Query Limit có là số items sau FilterExpression không?
39. LastEvaluatedKey cần được sử dụng và bảo vệ thế nào?
40. Vì sao HTTP cursor trả từ giữa một page có thể bỏ sót items?
41. Một page rỗng có luôn nghĩa đã hết dữ liệu không?
42. Timeout Reactor với một stream có thể khác total deadline ra sao?
43. Retry read sau partial stream có thể lặp items như thế nào?
44. Vì sao write timeout tạo unknown outcome?
45. Backoff/jitter có ích khi backend throttling không?
46. Tại sao 32 permits mỗi pod có thể quá nhiều khi scale lên 20 pods?
47. Metric nào phân biệt app subscriptions với remote DB calls?
48. Test StepVerifier có chứng minh backend network paging không?
49. Khi nào phải từ chối 429/503 thay vì queue vô hạn?
50. Bằng chứng nào cho thấy một reactive access layer **an toàn dưới tải**, ngoài throughput cao?

**Kết luận:** Trong truy cập NoSQL bất đồng bộ, **backpressure** điều tiết tín hiệu giữa Publisher và Subscriber, **page size** điều tiết độ hạt dữ liệu được fetch, còn **concurrency limit** bảo vệ số thao tác đang thực thi. Ba cơ chế có liên hệ nhưng không thay thế nhau. Một pipeline Java thực sự bền vững còn cần query/index đúng access pattern, bounded buffers và bytes, global/per-tenant admission, request deadline, cancellation cleanup, pagination cursor có scope, retry có budget cùng idempotency. MongoDB, Redis, Cassandra, Neo4j, DynamoDB và các kho phân tích có semantics fetch/paging khác nhau; không được mặc định Reactor operator sửa được chi phí server. Chỉ khi có tests với slow consumers, cancellation, concurrency, retry và metrics về memory/p95/p99/correctness, hệ thống mới có bằng chứng rằng phản ứng đúng trước áp lực tải.
