# Chọn truy cập đồng bộ, bất đồng bộ hoặc phản ứng theo luồng xử lý

## 1. Câu hỏi kiến trúc cần giải quyết

Khi ứng dụng Java truy cập MongoDB, Redis, Cassandra hay Neo4j, lập trình viên thường gặp ba kiểu API:

- Gọi một phương thức và **đợi nó trả về dữ liệu**.
- Gửi một thao tác rồi **nhận kết quả ở thời điểm sau** qua callback hoặc \`CompletionStage\`.
- Mô tả **một luồng dữ liệu và các phép biến đổi** bằng \`Publisher\`, \`Mono\`, \`Flux\` rồi kích hoạt xử lý khi có subscriber.

Ba kiểu này tương ứng với truy cập **đồng bộ**, **bất đồng bộ** và **phản ứng (reactive)**. Chúng có thể phục vụ cùng một nhu cầu nghiệp vụ, nhưng khác nhau về cách chiếm dụng thread, tổ chức luồng điều khiển, truyền lỗi, quản lý tải và độ phức tạp. Không có kiểu nào nhanh hơn trong mọi tình huống.

Trong chương **Kiến trúc tích hợp** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, mục tiêu không chỉ là biết dùng API của driver. Bạn cần chọn mô hình truy cập phù hợp với **luồng xử lý từ đầu đến cuối**, đặc điểm đọc/ghi, độ trễ, thông lượng, giao dịch, tính nhất quán, khả năng mở rộng và cách xử lý lỗi. Các ví dụ dưới đây đặt trong ứng dụng Java có tầng application và tầng adapter/repository.

Sau bài học, bạn có thể giải thích:

1. Truy cập đồng bộ, bất đồng bộ và reactive khác nhau ở **thời điểm hoàn tất, cách biểu diễn kết quả và cách sử dụng tài nguyên**.
2. Tại sao \`CompletableFuture\` không bảo đảm non-blocking và \`Flux\` không tự tạo backpressure xuyên suốt tới mọi nguồn dữ liệu.
3. Trường hợp nào nên giữ repository đồng bộ, dùng client bất đồng bộ hoặc xây dựng đường xử lý reactive trọn vẹn.
4. Những điều kiện phải kiểm tra về timeout, cancellation, transaction, retry và áp lực tải.
5. Cách chọn driver và mô hình API cho MongoDB, Redis, Cassandra, Neo4j bằng bằng chứng đo được.

## 2. Ba mô hình là ba hợp đồng hoàn tất thao tác

### 2.1. Đồng bộ: gọi và nhận kết quả

~~~java
OrderView order = orderStore.findById(orderId);
~~~

Thông thường, lời gọi chỉ trả về khi có kết quả hoặc ném exception. Với **blocking database API**, thread gọi phải chờ I/O. Phương pháp này có luồng điều khiển tuyến tính, dễ đọc, dễ debug và phù hợp nhiều luồng HTTP request-response.

Tuy nhiên, **đồng bộ** (một bước hoàn tất trước bước tiếp theo) và **blocking** (thread bị giữ lại khi chờ) là hai tính chất khác nhau. Một hệ thống có thể xử lý yêu cầu HTTP theo trình tự đồng bộ dù adapter bên trong dùng I/O bất đồng bộ rồi chờ kết quả; ngược lại, luồng nghiệp vụ có thể thực hiện tuần tự bằng \`thenCompose\` mà không giữ thread trong lúc I/O chờ.

### 2.2. Bất đồng bộ: nhận đại diện cho kết quả tương lai

~~~java
CompletionStage<OrderView> pending = orderStore.findByIdAsync(orderId);
pending.thenAccept(order -> render(order));
~~~

Lời gọi trả về trước khi thao tác hoàn tất và cung cấp một **completion signal**. Với Java, \`CompletionStage<T>\` hoặc \`CompletableFuture<T>\` thường biểu diễn **một kết quả hoặc một lỗi**. Phần tiếp theo được gắn bằng \`thenApply\`, \`thenCompose\`, \`handle\`, \`whenComplete\`...

Điều quan trọng: \`CompletableFuture.supplyAsync(() -> blockingDriver.find(...))\` chỉ **chuyển việc blocking sang thread khác**; nó không biến driver thành I/O non-blocking. Kết quả có thể có ích nếu quản lý executor giới hạn tốt, nhưng tiêu thụ thread khi chờ database.

### 2.3. Reactive: khai báo pipeline với tín hiệu luồng

~~~java
Mono<OrderView> pending = orderStore.findByIdReactive(orderId);
Mono<OrderView> response = pending.map(this::decorate);
~~~

\`Mono<T>\` biểu diễn tối đa một giá trị, hoàn tất rỗng hoặc lỗi. \`Flux<T>\` biểu diễn chuỗi từ 0 đến nhiều giá trị, có thể hữu hạn hoặc kéo dài liên tục. Trong Project Reactor, các pipeline thông thường **chưa chạy trước khi được subscribe**; framework như Spring WebFlux thường thực hiện subscription thay cho controller.

Reactive Streams có giao thức **request(n)** để subscriber biểu thị nhu cầu nhận thêm phần tử. Cơ chế này hỗ trợ **backpressure** nếu nguồn và các tầng trung gian thực sự tuân thủ. Không thể suy ra mọi driver, broker hoặc API bên ngoài đều chậm lại đúng theo \`request(n)\` nếu không kiểm chứng.

### 2.4. So sánh ngay trên hợp đồng repository

| Tiêu chí | Đồng bộ (blocking thường gặp) | Bất đồng bộ | Reactive |
|---|---|---|---|
| Kết quả | \`T\`, \`Optional<T>\` hoặc exception | \`CompletionStage<T>\`, callback | \`Mono<T>\`, \`Flux<T>\`, \`Publisher<T>\` |
| Thời điểm trả về lời gọi | Sau khi xong thao tác | Trả về handle kết quả tương lai | Thường trả về mô tả pipeline |
| Số kết quả tự nhiên | Một lần gọi/một collection đã lấy | Chủ yếu một completion; có thể kết hợp nhiều lần | 0..1 hoặc 0..N, có luồng dài |
| Thread chờ I/O | Có, nếu API blocking | Không nhất thiết; phụ thuộc driver và triển khai | Có thể tránh nếu toàn bộ đường I/O non-blocking |
| Điều phối | \`try/catch\`, gọi tuần tự | \`thenCompose\`, \`allOf\`, \`handle\` | \`map\`, \`flatMap\`, \`concatMap\`, \`onErrorResume\` |
| Quản lý lưu lượng | Bounded executor/pool, queue, timeout | Giới hạn in-flight, queue, executor | Demand, bounded concurrency, prefetch, backpressure |
| Độ phức tạp | Thấp đến vừa | Vừa, tăng khi ghép nhiều tác vụ | Cao hơn nếu cả pipeline, transaction và tracing chưa quen |

**Async không đồng nghĩa với reactive.** Một \`CompletionStage\` phản ánh một kết quả tương lai; một \`Publisher\` còn định nghĩa việc phát nhiều phần tử, nhu cầu từ subscriber, hoàn tất và hủy subscription. Đồng thời, “event-driven” qua Kafka/Redis Streams/broker là một vấn đề kiến trúc khác: việc có thông điệp và consumer độc lập **không tự bắt buộc** mã Java phải dùng Reactor.

## 3. Điều xảy ra với thread trong mỗi mô hình

~~~mermaid
flowchart TB
    subgraph S["Đồng bộ với blocking driver"]
        S1["HTTP worker thread"] --> S2["Gọi repository"]
        S2 --> S3["Chờ database I/O trên thread đó"]
        S3 --> S4["Xử lý kết quả và trả response"]
    end
    subgraph A["Bất đồng bộ với non-blocking driver"]
        A1["HTTP handler"] --> A2["Khởi tạo thao tác async"]
        A2 --> A3["Thread handler có thể trả về pool"]
        A2 --> A4["I/O completion callback"]
        A4 --> A5["Tiếp tục xử lý kết quả"]
    end
    subgraph R["Reactive end-to-end"]
        R1["HTTP handler tạo Publisher"] --> R2["Framework subscribe"]
        R2 --> R3["Driver phát dữ liệu theo tín hiệu"]
        R3 --> R4["Operator biến đổi / giới hạn demand"]
        R4 --> R5["Framework trả response / stream"]
    end
~~~

Sơ đồ cho thấy mô hình điều phối, không quy định chính xác mỗi callback chạy trên thread nào. Với reactive, **operator không mặc định chạy trên thread riêng**; \`publishOn\` và \`subscribeOn\` ảnh hưởng scheduling theo quy tắc của framework. Java virtual threads cũng có thể làm cách viết blocking chịu tải đồng thời hiệu quả hơn trong một số ứng dụng, nhưng không xóa giới hạn connection pool, database capacity hoặc hành vi pinning/blocking của thư viện.

**Tài nguyên thường là nút thắt thực:** connection tới database, RAM cho kết quả, CPU deserialization, disk I/O, network, số truy vấn cùng lúc và queue. Việc giảm số thread đang chờ có thể cải thiện mật độ đồng thời, nhưng không tăng vô hạn năng lực xử lý của database.

### 3.1. Ví dụ quy đổi năng lực đồng thời

Giả sử hệ thống ổn định hoàn tất 2.000 thao tác đọc/giây; mỗi thao tác tồn tại trung bình 75 ms trong phạm vi đo.

\[
N \approx \lambda W = 2.000 \times 0{,}075 = 150
\]

Theo định luật Little, có khoảng **150 thao tác đang ở trong hệ thống trung bình**. Với blocking driver, số thao tác có thể bị giới hạn bởi worker và connection. Với async/reactive, số thread đang chờ có thể ít hơn nhưng **150 thao tác vẫn chiếm tài nguyên ở driver và database**. Đây là quan hệ của giá trị trung bình khi hệ ổn định, không phải cách dự đoán p99 hoặc cấu hình chính xác pool size.

Nếu tăng từ 2.000 lên 10.000 thao tác/giây mà database chỉ hoàn tất được 3.000, hàng đợi sẽ tăng hoặc yêu cầu bị từ chối. Chuyển sang \`Flux\` không tự làm biến mất giới hạn này; cần **admission control, bounded concurrency và backpressure**.

## 4. Chọn theo luồng nghiệp vụ thay vì theo tên framework

### 4.1. Trường hợp thường phù hợp với đồng bộ

Ví dụ một API quản trị nội bộ có vài trăm request/s; mỗi request đọc một bản ghi theo ID, kiểm tra quyền và cập nhật một aggregate qua transaction đơn giản. Spring MVC + repository đồng bộ có thể phù hợp vì:

- Mã tuần tự tương ứng trực tiếp với trình tự nghiệp vụ.
- Transaction, exception handling, tracing và debugging được tổ chức theo call stack quen thuộc.
- Nhóm phát triển đã có vận hành và kiểm thử cho đường đồng bộ.
- Tải thực tế vẫn đạt SLO với pool và số kết nối phù hợp.

Tối ưu nên bắt đầu từ **khóa/index, số round trip, kết quả trả về, timeout và pool**. Chọn reactive chỉ vì muốn giảm vài mili giây của một truy vấn vốn đã nhanh thường không giải quyết đúng vấn đề.

### 4.2. Trường hợp bất đồng bộ có lợi

Một use case cần gọi nhiều hệ lưu trữ **độc lập** để dựng một màn hình tổng hợp. Dùng async client cho phép các I/O xảy ra chồng lấp, rồi ghép kết quả khi tất cả hoàn tất.

Ví dụ: lấy tồn kho từ một service và giá tham khảo từ một cache trong cùng yêu cầu. Nếu hai lượt đọc không phụ thuộc nhau, \`thenCombine\` có thể giảm thời gian chờ so với gọi nối tiếp. Tuy nhiên:

- Phải xác định phần nào **thật sự độc lập**; nếu dữ liệu cần cùng thời điểm nhất quán, gọi song song có thể sai nghiệp vụ.
- Mỗi nhánh phải có timeout và phân loại lỗi.
- Concurrency phải có giới hạn; tạo vô hạn future có thể gây quá tải.
- Nếu cả hai nhánh blocking nhưng được đưa lên pool riêng, cần đo lợi ích sau khi tính chi phí thread và queue.

### 4.3. Trường hợp reactive có lợi

Reactive phù hợp khi **đường xử lý** có nhiều công việc I/O non-blocking, lượng yêu cầu đồng thời cao, hoặc cần xử lý kết quả **theo luồng**:

- HTTP streaming/SSE/WebSocket nhận các cập nhật liên tục.
- Tiêu thụ một change stream từ MongoDB hoặc một nguồn sự kiện có thể cung cấp Publisher.
- Truy vấn nhiều trang dữ liệu, xử lý từng phần và truyền kết quả dần thay vì gom tất cả vào RAM.
- Một dịch vụ WebFlux đã dùng reactive end-to-end, với các adapter có driver reactive tương ứng.

Những tình huống này **có thể** được giải bằng async hoặc kiến trúc sự kiện khác; reactive là lựa chọn tốt khi hợp đồng Publisher và backpressure đem lại lợi ích thực, đồng thời nhóm có năng lực quản lý cancellation, lỗi và quan sát pipeline.

### 4.4. Bảng định hướng lựa chọn

| Nhu cầu / ràng buộc | Hướng ưu tiên ban đầu | Cần xác minh trước khi chốt |
|---|---|---|
| CRUD đơn giản, tải vừa, transaction tuyến tính | **Đồng bộ** | p99, pool, query plan và khả năng vận hành |
| Nhiều I/O độc lập cần ghép một kết quả | **Async** | Driver thật sự non-blocking hay dùng worker pool, giới hạn in-flight |
| HTTP streaming hoặc change stream lâu dài | **Reactive/streaming** | Demand, cancellation, resume token, độ bền và backlog |
| Workload batch lớn cần giới hạn đồng thời | **Async có giới hạn** hoặc **reactive** | Tổng thao tác hữu ích/giây, memory, lỗi từng phần, retry |
| Tầng HTTP và repository đã reactive toàn bộ | **Reactive end-to-end** | Không có blocking ẩn, transaction/context propagation |
| Phụ thuộc SDK chỉ có API blocking | **Đồng bộ** hoặc bridge có bounded scheduler | Queue, timeout, worker capacity; không gọi blocking trên event loop |
| Cần phát sự kiện sau commit và cập nhật read model | **Event-driven**, bên trong consumer tùy sync/async/reactive | Outbox, delivery semantics, idempotency, thứ tự, replay |

Đây là **điểm xuất phát**, không phải quy tắc bắt buộc. Một ứng dụng có thể dùng repository đồng bộ cho phần command và reactive read model cho một luồng dữ liệu khác nếu ranh giới được thiết kế rõ và kiểm thử đầy đủ.

## 5. Chọn driver/API cho từng kho NoSQL

Một database có thể có nhiều kiểu client. Điều quan trọng là chọn đúng **API, phiên bản thư viện, tính năng cần dùng và cơ chế thực thi**.

| Kho dữ liệu | Đồng bộ | Bất đồng bộ | Reactive/streaming | Lưu ý thiết kế |
|---|---|---|---|---|
| **MongoDB** | MongoDB Java Sync Driver, Spring Data \`MongoTemplate\` | Async interface/callback tùy driver và thế hệ API; có thể dùng bridge nếu cần | MongoDB Reactive Streams Driver, Spring Data \`ReactiveMongoTemplate\` | Tách rõ sync client và reactive client; kiểm tra transaction/session, change stream, pool và mức read/write concern |
| **Redis** | Jedis hoặc Lettuce sync API, Spring Data Redis | Lettuce async API (\`RedisFuture\` / \`CompletionStage\`) | Lettuce reactive API, Spring Data Reactive Redis | Redis command có thể nhanh nhưng hot key, eviction và cache miss vẫn ảnh hưởng p99 |
| **Cassandra** | Java Driver với \`CqlSession.execute\` | \`CqlSession.executeAsync\` trả \`CompletionStage<AsyncResultSet>\` | Reactive API hoặc adapter Reactor tùy driver/thư viện | Prepared statement, paging, partition key, consistency level và giới hạn in-flight |
| **Neo4j** | Neo4j Java Driver sync API | API bất đồng bộ theo phiên bản driver và abstraction sử dụng | Neo4j reactive API hoặc Spring Data Neo4j reactive repository | Giữ transaction/session đúng vòng đời; consume đầy đủ kết quả và đo chi phí duyệt đồ thị |

Tính năng cụ thể thay đổi theo **phiên bản driver**. Khi triển khai, kiểm tra tài liệu API của phiên bản đang dùng và khả năng tích hợp với Spring Framework/Boot trong dự án; bảng chỉ nêu các hướng công nghệ, không phải cam kết mọi phương thức đều có trong mọi phiên bản.

### Ranh giới kiến trúc nên bộc lộ hợp đồng hoàn tất

Ví dụ cùng nhu cầu đọc một đơn hàng:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletionStage;
import reactor.core.publisher.Mono;

record OrderView(String orderId, String status) {}

interface BlockingOrderReader {
    Optional<OrderView> findById(String orderId);
}

interface AsyncOrderReader {
    CompletionStage<Optional<OrderView>> findById(String orderId);
}

interface ReactiveOrderReader {
    Mono<OrderView> findById(String orderId);
}
~~~

Ba port tách riêng để minh họa **semantics**; không cần tạo đồng thời cả ba trong mỗi dự án. \`Optional.empty()\` biểu diễn không tìm thấy trong API đồng bộ/async; \`Mono.empty()\` tương ứng ở reactive. Lỗi I/O phải giữ là lỗi I/O, không được bị chuyển thành “không tìm thấy”.

Nếu controller trả \`Mono<ResponseEntity<OrderView>>\`, một port trả \`Mono<OrderView>\` sẽ tích hợp trực tiếp hơn. Nếu command handler cần thực thi transaction đồng bộ với \`MongoTemplate\`, chọn blocking port có thể đơn giản và ít chuyển đổi hơn.

## 6. Ví dụ Java: truy cập đồng bộ bằng MongoDB

Đoạn minh họa dùng Spring Data MongoDB, với \`MongoTemplate\` và entity ánh xạ từ collection. Lời gọi \`findById\` là **blocking**; phương thức chỉ trả về khi có kết quả hoặc lỗi.

~~~java
import java.util.Optional;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("orders")
record OrderDocument(@Id String id, String status) {}

final class MongoBlockingOrderReader implements BlockingOrderReader {
    private final MongoTemplate template;

    MongoBlockingOrderReader(MongoTemplate template) {
        this.template = template;
    }

    @Override
    public Optional<OrderView> findById(String orderId) {
        OrderDocument doc = template.findById(
            orderId, OrderDocument.class
        );
        return Optional.ofNullable(doc)
            .map(row -> new OrderView(row.id(), row.status()));
    }
}
~~~

Ưu điểm: luồng điều khiển ngắn; exception được truyền theo call stack. Driver và connection pool nên được **tạo một lần, quản lý qua dependency injection**, không tạo \`MongoClient\` mới cho mỗi request.

Một ứng dụng phục vụ 5.000 request/s bằng blocking driver có thể vẫn đáp ứng tốt nếu thread pool, tài nguyên database và truy vấn phù hợp. Nếu hàng đợi connection tăng, tối ưu \`_id\` lookup hoặc kích thước pool có thể tác động lớn hơn việc đổi sang reactive.

**Chú ý transaction:** với nhiều thao tác MongoDB cần nguyên tử cùng nhau, transaction phải được quản lý bằng session/transaction manager đúng cấu hình. Việc một phương thức Java gọi tuần tự hai lệnh \`save\` **không tự khiến chúng cùng một transaction**.

## 7. Ví dụ Java: bất đồng bộ thật sự qua Redis Lettuce

Lettuce cung cấp các lệnh bất đồng bộ trả về \`RedisFuture\` (tương thích \`CompletionStage\`). Ví dụ sau đọc tóm tắt đơn theo key, xử lý rỗng và ánh xạ thành kết quả nghiệp vụ:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletionStage;
import io.lettuce.core.api.async.RedisAsyncCommands;

final class RedisAsyncOrderStatusReader {
    private final RedisAsyncCommands<String, String> commands;

    RedisAsyncOrderStatusReader(
        RedisAsyncCommands<String, String> commands
    ) {
        this.commands = commands;
    }

    CompletionStage<Optional<OrderView>> findById(String orderId) {
        String key = "order:status:" + orderId;
        return commands.get(key).thenApply(raw ->
            Optional.ofNullable(raw)
                .map(status -> new OrderView(orderId, status))
        );
    }
}
~~~

Ở đây \`commands.get(key)\` bắt đầu thao tác bất đồng bộ thông qua client. \`thenApply\` được gọi khi có kết quả, không cần một thread riêng chỉ để đợi Redis. Hãy quản lý kết nối Lettuce như một dependency dùng chung phù hợp với cấu hình ứng dụng.

**Ghép nhiều I/O độc lập** có thể dùng \`thenCombine\`:

~~~java
CompletionStage<Optional<OrderView>> fromCache =
    cacheReader.findById(orderId);
CompletionStage<Optional<String>> fromOtherSource =
    sourceReader.findSummaryAsync(orderId);

CompletionStage<String> combined = fromCache.thenCombine(
    fromOtherSource,
    (cached, summary) -> cached.map(OrderView::status)
        .or(() -> summary)
        .orElse("UNKNOWN")
);
~~~

Đoạn ghép là minh họa **chỉ hợp lệ nếu hai nguồn không cần được đọc tại cùng một thời điểm nhất quán**. Không nên dùng bản tóm tắt từ cache để đưa ra quyết định nghiệp vụ về thanh toán, phân quyền hoặc tồn kho khi nguồn mới là nơi có thẩm quyền.

### 7.1. Chuỗi bất đồng bộ dễ gặp lỗi ở đâu?

\`thenApply\` biến đổi giá trị ngay trên một completion; \`thenCompose\` phù hợp khi bước sau cũng trả một \`CompletionStage\`. Tránh dùng \`join()\`/\`get()\` trong đoạn async điều phối vì nó biến nơi gọi thành điểm chờ blocking.

Đặc biệt:

- **Timeout** của Future thường là quyết định phía client. Việc hoàn tất exceptionally hoặc cancel không bảo đảm lệnh server đã bị hủy; một lệnh ghi có thể đã được áp dụng.
- **Retry** chỉ an toàn khi phân loại lỗi và kiểm tra tính idempotent. Đừng tự động thử lại lệnh tăng bộ đếm, chuyển tiền hoặc ghi tạo mới không có khóa chống lặp.
- **Callback nặng CPU** có thể chiếm thread callback hoặc event loop của driver. Cần tách tác vụ CPU nặng sang executor phù hợp và kiểm soát hàng đợi.
- **Gộp nhiều Future** phải giới hạn số thao tác đang chờ. Tạo 100.000 future không tương đương với xử lý 100.000 lệnh hữu ích cùng lúc.

Lettuce \`RedisAsyncCommands\` là ví dụ về client async, nhưng **không phải mọi phương thức trả Future đều dùng I/O non-blocking**; phải xem cách driver thực thi.

## 8. Ví dụ Java: truy cập reactive bằng Spring Data MongoDB

Giả sử API dùng Spring WebFlux và truy vấn đơn hàng từ MongoDB thông qua \`ReactiveMongoTemplate\`. Adapter trả về \`Mono<OrderView>\`:

~~~java
import java.time.Duration;
import org.springframework.data.mongodb.core.ReactiveMongoTemplate;
import reactor.core.publisher.Mono;

final class MongoReactiveOrderReader implements ReactiveOrderReader {
    private final ReactiveMongoTemplate template;

    MongoReactiveOrderReader(ReactiveMongoTemplate template) {
        this.template = template;
    }

    @Override
    public Mono<OrderView> findById(String orderId) {
        return template.findById(orderId, OrderDocument.class)
            .map(doc -> new OrderView(doc.id(), doc.status()))
            .timeout(Duration.ofMillis(300));
    }
}
~~~

Với MongoDB Reactive Streams Driver bên dưới, pipeline không cần chặn HTTP event loop để chờ kết quả. \`Mono.empty()\` cho biết không có đơn tương ứng; \`timeout\` phát lỗi khi vượt thời gian quy định, nhưng **không khẳng định database chưa thực thi xong**.

Controller có thể diễn giải đầy đủ thành HTTP response:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
final class OrderController {
    private final ReactiveOrderReader reader;

    OrderController(ReactiveOrderReader reader) {
        this.reader = reader;
    }

    @GetMapping("/orders/{id}")
    Mono<ResponseEntity<OrderView>> get(
        @PathVariable("id") String id
    ) {
        return reader.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
~~~

Framework sẽ subscribe vào \`Mono\` trả về. **Không gọi \`subscribe()\` thủ công bên trong service** để tạo tác vụ “chạy nền” không được quản lý: làm vậy dễ mất error handling, trace, transaction context và khả năng trả tín hiệu hoàn tất lên caller.

Đoạn mã ở các phần 5–8 là các mảnh ví dụ để so sánh; khi tích hợp cần khai báo dependency, cấu hình driver/bean, xác thực dữ liệu đầu vào và xử lý exception thành HTTP status phù hợp.

### 8.1. Phân biệt Mono và Flux

\`Mono<OrderView>\` đại diện cho tối đa một đơn, phù hợp \`findById\`. Một truy vấn danh sách có thể trả \`Flux<OrderView>\`, cho phép tiêu thụ theo từng phần:

~~~java
import org.springframework.data.domain.Sort;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;
import reactor.core.publisher.Flux;

Flux<OrderView> recentOrders(
    ReactiveMongoTemplate template,
    String customerId
) {
    Query query = Query.query(
        Criteria.where("customerId").is(customerId)
    )
        .with(Sort.by(Sort.Direction.DESC, "createdAt"))
        .limit(100);

    return template.find(query, OrderDocument.class)
        .map(doc -> new OrderView(doc.id(), doc.status()));
}
~~~

Ví dụ giả định collection \`orders\` có trường \`customerId\`, \`createdAt\` và index phù hợp; entity cần khai báo/ánh xạ các trường cần thiết trong ứng dụng thật. \`limit(100)\` giữ kích thước kết quả hữu hạn. Khi yêu cầu phân trang ổn định, nên thêm khóa phụ (chẳng hạn \`_id\`) vào sort và xây cursor phù hợp.

\`Flux\` **không tự làm truy vấn rẻ hơn**. Database vẫn phải thực hiện phần việc cần thiết để lọc/sắp xếp; driver có thể fetch theo batch và duy trì buffer. Cần đo memory, lượng dữ liệu fetch và độ trễ đến phần tử đầu tiên cũng như tổng thời gian hoàn tất.

## 9. Backpressure: kiểm soát khi nguồn nhanh hơn nơi tiêu thụ

Giả sử MongoDB change stream hoặc luồng sự kiện đưa dữ liệu đến nhanh hơn khả năng ghi projection vào Cassandra. Nếu consumer cứ nhận không giới hạn rồi giữ mọi phần tử trong RAM, hàng đợi có thể phình to và hệ thống cạn bộ nhớ.

Reactive Streams cung cấp cơ chế subscriber **yêu cầu số lượng phần tử**, còn Reactor có các operator để giới hạn hoạt động đang diễn ra:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record OrderEvent(String eventId, String orderId, String status) {}

interface ReactiveProjectionWriter {
    // Adapter phải chống ghi lặp theo eventId hoặc version.
    Mono<Void> upsertIdempotently(OrderEvent event);
}

final class ProjectionPipeline {
    private final ReactiveProjectionWriter writer;

    ProjectionPipeline(ReactiveProjectionWriter writer) {
        this.writer = writer;
    }

    Flux<OrderEvent> apply(Flux<OrderEvent> events) {
        return events.flatMap(
            event -> writer.upsertIdempotently(event)
                .thenReturn(event),
            16, // số inner publisher đang chạy tối đa
            1   // prefetch cho mỗi inner publisher
        );
    }
}
~~~

Ở đây \`flatMap\` cho phép nhiều ghi cùng lúc và có thể phát kết quả **khác thứ tự input**. Nếu thứ tự theo từng aggregate có ý nghĩa, cần tổ chức partition/key, hoặc dùng \`concatMap\`/điều phối theo key khi phù hợp. \`flatMapSequential\` giữ thứ tự kết quả nhưng vẫn có bộ nhớ đệm và các đánh đổi khác.

**Giới hạn 16** chỉ quản lý số inner publisher đồng thời trong pipeline; nó không tự bảo đảm broker, socket hay database có cùng giới hạn. Cần kiểm tra:

- Nguồn có tôn trọng demand hay tiếp tục đẩy dữ liệu vào một queue riêng?
- Driver writer có giới hạn connection/in-flight requests riêng không?
- Buffer, prefetch, concurrency và chính sách xử lý overflow được thiết lập thế nào?
- Khi consumer chết, offset/resume token/ack đã được ghi bền ở đâu?
- Nếu ghi một phần rồi mất kết nối, retry có idempotent không?

**Không dùng \`onBackpressureBuffer()\` không giới hạn như biện pháp mặc định.** Một buffer chỉ dời vấn đề từ tốc độ xử lý sang tiêu thụ RAM; cần giới hạn, chính sách từ chối hoặc cơ chế giữ backlog bền vững ở broker/nguồn.

### 9.1. Luồng kết quả khác luồng sự kiện

Hai dạng dễ bị nhầm:

1. **Streaming query result:** database đã có dữ liệu; client nhận từng batch/phần tử. Ví dụ truy vấn danh sách đơn hàng thành \`Flux<OrderView>\`. Luồng có điểm kết thúc.
2. **Change/event stream:** client nhận các thay đổi liên tục theo thời gian. Ví dụ MongoDB change stream hoặc consumer Redis Streams. Luồng có thể không kết thúc và cần lưu mốc tiêu thụ để tiếp tục sau sự cố.

Với change stream, **subscription không thay thế chiến lược checkpoint/resume token**. Nếu stream phục vụ projection bền vững, phải xác định lúc nào tiến độ được xác nhận so với lúc nào ghi projection thành công.

## 10. Giao dịch và tính nhất quán trong các luồng

### 10.1. Ranh giới transaction

Trong Java truyền thống, một transaction đồng bộ có thể được quản lý bằng JDBC hoặc transaction manager gắn với thread. Với MongoDB, Neo4j hoặc các kho có cơ chế transaction, cần dùng **transaction/session tương thích với driver và mô hình thực thi đang chọn**.

Reactive có thể lưu ngữ cảnh transaction trong **Reactor Context** thay vì \`ThreadLocal\`. Vì vậy:

- Không giả định \`@Transactional\` với imperative transaction manager sẽ tự bao phủ các thao tác reactive.
- Dùng transaction manager/reactive operator phù hợp với kho và Spring configuration.
- Không tạo subscription độc lập trong một transaction pipeline; làm thế có thể tách thao tác ra khỏi ngữ cảnh transaction dự kiến.
- Với Cassandra, xác định đúng semantics về atomicity/consistency và lightweight transaction nếu dùng điều kiện ghi; không suy ra hành vi ACID đa bản ghi theo mẫu JDBC.
- Với Redis, một số lệnh là nguyên tử ở cấp lệnh, còn multi-command transaction/script có semantics riêng; async/reactive API không tạo giao dịch xuyên nhiều kho.

**Bất đồng bộ không có nghĩa giao dịch phân tán.** Ghi MongoDB rồi gửi broker hoặc cập nhật Redis là hai nguồn kết quả độc lập nếu không có giao thức phối hợp. Với nhu cầu phát sự kiện sau commit, có thể dùng transactional outbox và consumer idempotent.

### 10.2. Đọc song song có thể vi phạm bất biến nghiệp vụ

Ví dụ dựng một trang dashboard từ số dư và hạn mức. Chạy hai truy vấn async song song có thể rút ngắn thời gian chờ, nhưng nếu dữ liệu phải đại diện cho **cùng một snapshot**, kết quả có thể sai khi hai nguồn cập nhật lệch thời điểm. Cần thiết kế snapshot/version hoặc đường đọc có nguồn chịu trách nhiệm phù hợp.

Mô hình thực thi **không quyết định** write concern, read concern, consistency level, isolation hoặc phiên bản dữ liệu. Các bảo đảm đó đến từ kho lưu trữ, topology, cấu hình thao tác và hợp đồng nghiệp vụ.

## 11. Timeout, cancellation, retry và lỗi: quy định theo kết quả nghiệp vụ

### 11.1. Trước tiên phân biệt trạng thái

| Tình huống | Nghĩa của kết quả | Hướng xử lý |
|---|---|---|
| Không tìm thấy dữ liệu | Query hoàn tất, không có bản ghi | \`Optional.empty()\`, \`Mono.empty()\`; có thể trả 404 theo API |
| Timeout | Client không nhận completion trong hạn | Chưa biết lệnh đã thực thi ở server hay chưa; quan sát và xử lý lại có điều kiện |
| Mất kết nối | Client không liên lạc được với server | Retry bounded với backoff nếu an toàn, kiểm tra trạng thái khi cần |
| Xung đột cập nhật/version | Dữ liệu đã đổi hoặc điều kiện không còn đúng | Trả conflict, làm mới dữ liệu hoặc yêu cầu người dùng thử lại |
| Quá tải | Pool/queue/concurrency vượt ngưỡng | Backpressure, rate limit, từ chối sớm hoặc degrade có kiểm soát |
| Sai kiểu/schema | Adapter không ánh xạ được dữ liệu | Báo lỗi dữ liệu, kiểm soát migration; không retry vô hạn |

**Cancellation** là tín hiệu không còn quan tâm đến kết quả; nó không chắc chắn rollback một lệnh đã gửi đến database. Nếu client HTTP đóng kết nối giữa lúc ghi đơn hàng, server vẫn có thể đã commit.

### 11.2. Retry phải dựa trên idempotency

Một ví dụ rủi ro:

~~~text
Client -> tăng số lượt xem bằng Redis INCR -> timeout
Client -> retry INCR                      -> lượt xem có thể tăng hai lần
~~~

Để tránh lỗi, có thể xác định event ID/command ID và cơ chế deduplication, hoặc chuyển sang thao tác có điều kiện và kết quả có thể kiểm chứng. Với truy vấn read-only, retry thường đơn giản hơn nhưng vẫn cần timeout tổng, giới hạn số lần và tránh tạo tải đột biến khi hệ đang lỗi.

Khi dùng Reactor, \`retryWhen\` hay \`onErrorResume\` **không nên bắt mọi exception để trả dữ liệu mặc định**. Phải phân loại lỗi tạm thời, giới hạn lần retry, có backoff và không biến mất thông tin chẩn đoán. Với \`CompletionStage\`, một stage hoàn tất exceptionally cần được xử lý và gắn vào vòng đời request.

### 11.3. Timeout ở nhiều tầng cần ngân sách chung

Giả sử API có SLA 500 ms và cần hai lệnh database nối tiếp. Đặt timeout 500 ms cho từng lệnh có thể khiến tổng thời gian vượt ngân sách. Hãy truyền **deadline hoặc budget còn lại** từ API qua application tới adapter khi cơ chế sử dụng cho phép.

Trong hệ phân tán, cần tách:

- **Server operation timeout** (nếu driver/database hỗ trợ).
- **Client request deadline / read timeout**.
- **Connection acquisition timeout**.
- **Timeout của toàn bộ API**.

Chúng tác động khác nhau; chỉ tăng timeout để “chữa” p99 thường làm tăng số yêu cầu đang chờ và áp lực tài nguyên.

## 12. Ngăn blocking ẩn khi dùng reactive

Một lỗi nguy hiểm là gọi repository blocking ngay trên HTTP event-loop:

~~~java
// Sai khi blockingStore.findById(...) chạy ngay tại đây:
Mono<Optional<OrderView>> wrong =
    Mono.just(blockingStore.findById(orderId));
~~~

\`Mono.just\` nhận một **giá trị đã được tính**, do đó lời gọi DB được thực hiện ngay trước lúc pipeline được dựng. Nếu mã này chạy trên event loop, nó chặn event loop.

Nếu chưa thể thay driver, có thể tạo bridge có giới hạn:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Optional<OrderView>> bridged = Mono.fromCallable(
        () -> blockingStore.findById(orderId)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

Đây là cách **dời blocking I/O sang scheduler phù hợp**, vẫn dùng worker thread trong lúc chờ database và chịu giới hạn capacity/queue của scheduler. Cần đo số lượng task đang chờ, timeout và áp lực lên database. Không coi đây là tương đương với một reactive driver thật.

Tương tự, gọi \`.block()\` hoặc \`.toFuture().join()\` trong pipeline WebFlux phá vỡ ý nghĩa non-blocking ở vị trí đó. Trường hợp cần chuyển từ reactive sang imperative nên thực hiện ở **ranh giới rõ ràng**, hiểu tác động đến scheduling, transaction và error propagation.

Một số CPU-bound conversion hoặc mã hóa lớn cũng có thể làm bận event loop dù không gọi I/O. Cần profiling trước khi đổi scheduler: việc chuyển thread không miễn phí, và mỗi scheduler có mục đích riêng.

## 13. Quan sát, kiểm thử và đánh giá hiệu quả

### 13.1. Mỗi mô hình cần đo cùng kết quả nghiệp vụ

Để so sánh sync, async và reactive công bằng, hãy giữ:

- **Cùng workload**: tỷ lệ đọc/ghi, hot key, kích thước payload, phân bố khóa, số thao tác mỗi request và trường hợp cache hit/miss.
- **Cùng ràng buộc dữ liệu**: độ mới, read/write concern, consistency level, mức bền và giao dịch tương đương về yêu cầu.
- **Cùng phạm vi latency**: p50/p95/p99 ở API, repository; đo throughput *hoàn tất*, không chỉ request gửi vào.
- **Cùng topology**: số nút, khu vực, network, TLS, replica và loại instance tương đương.
- **Cùng tình huống lỗi**: node mất, timeout, mất kết nối, consumer chậm, retry và overload.

Không so một Redis cache hit trong bộ nhớ với một transaction MongoDB phải ghi bền rồi kết luận rằng “async nhanh hơn sync”.

### 13.2. Metrics đặc biệt hữu ích

| Chỉ số | Vì sao cần |
|---|---|
| API và repository **p95/p99** | Phân biệt trải nghiệm người dùng với thời gian I/O |
| **Completed RPS**, error rate | Đo công việc có kết quả đúng |
| **In-flight requests/operations** | Nhìn thấy áp lực đồng thời |
| **Queue length, pool acquisition time** | Phát hiện nghẽn ở client/driver |
| **Event-loop delay và blocked threads** | Phát hiện blocking ẩn trong reactive |
| **Buffer/prefetch, backlog, oldest message age** | Phát hiện nguồn nhanh hơn consumer |
| **Retry/timeout/cancel count** | Xác định retry storm và deadline không phù hợp |
| **Database execution, scan/index và size trả về** | Tìm nguyên nhân gốc ở đường truy vấn |

Khi instrumentation, nên dùng tag hữu hạn như \`operation\`, \`database\`, \`outcome\`; tránh dùng \`userId\`, \`orderId\` làm tag vì cardinality lớn và có nguy cơ lộ dữ liệu. Với async/reactive, trace context có thể đi qua nhiều thread; cần integration đúng cho context propagation thay vì dựa vào \`ThreadLocal\` một cách ngầm định.

### 13.3. Kiểm thử theo hành vi, không chỉ output

Ngoài test giá trị trả về, hãy kiểm tra:

1. **Timeout và cancel**: client dừng chờ thì có rò rỉ connection hoặc task không?
2. **Error propagation**: 404 khác exception, exception không bị nuốt mất.
3. **Bounded concurrency**: khi 10.000 event đến nhanh, lượng công việc đồng thời có giới hạn.
4. **Order/idempotency**: consumer nhận event lặp hoặc sai thứ tự xử lý đúng theo domain.
5. **Transaction scope**: các thao tác cần cùng transaction thật sự dùng đúng manager/session/context.
6. **Replay/stream restart**: lỗi giữa chừng có resume/checkpoint hợp lệ.

Với Reactor, \`StepVerifier\` thích hợp để xác nhận thứ tự tín hiệu, kết quả rỗng, lỗi và hoàn tất. Với \`CompletionStage\`, test nên kiểm tra completion success/failure và timeout. Test tải cần công cụ tạo **arrival rate** đại diện, có tính đến tail latency và tránh coordinated omission.

## 14. Một quy trình ra quyết định có thể áp dụng

~~~mermaid
flowchart TD
    A["Mô tả use case và access pattern"] --> B{"Có luồng nhiều phần tử kéo dài hoặc streaming thật?"}
    B -- "Có" --> C{"Nguồn/driver hỗ trợ Publisher và demand phù hợp?"}
    C -- "Có" --> D["Đánh giá reactive end-to-end"]
    C -- "Không" --> E["Đánh giá streaming/consumer có bounded queue và checkpoint"]
    B -- "Không" --> F{"Có nhiều I/O độc lập hoặc concurrency cao?"}
    F -- "Có" --> G{"Có client non-blocking và giới hạn in-flight?"}
    G -- "Có" --> H["Đánh giá async hoặc reactive theo kiến trúc hiện có"]
    G -- "Không" --> I["Giữ đồng bộ hoặc bridge có bounded executor"]
    F -- "Không" --> J["Ưu tiên thiết kế đồng bộ đơn giản"]
    D --> K["Benchmark với SLO, correctness, lỗi và vận hành"]
    E --> K
    H --> K
    I --> K
    J --> K
    K --> L["Chọn phương án đạt yêu cầu và chi phí phù hợp"]
~~~

Ở bước đầu tiên, hãy thống nhất **hợp đồng nghiệp vụ** trước khi bàn API:

1. Có bao nhiêu thao tác đọc/ghi? Đọc một bản ghi, truy vấn nhiều bản ghi hay stream liên tục?
2. Kết quả phải chính xác và mới đến mức nào? Giao dịch cần bao phủ những bước nào?
3. SLA/SLO đo ở đâu; cần p99 bao nhiêu dưới tải đỉnh?
4. Mỗi lời gọi có thể chờ tới khi nào? Ai chịu trách nhiệm retry/cancel và idempotency?
5. Nút thắt hiện tại là thread chờ I/O, connection, database, network hay bản thân truy vấn?
6. Đội ngũ có thể vận hành và debug mô hình nào một cách tin cậy?

Chỉ đổi mô hình thực thi khi điều đó giải quyết được nút thắt hoặc hỗ trợ một kiểu luồng xử lý cụ thể.

## 15. Bài tập tổng hợp

**Bối cảnh:** Một nền tảng thương mại điện tử viết bằng Java có bốn thành phần:

- **MongoDB:** nguồn dữ liệu đơn hàng; API ghi đơn và cập nhật trạng thái.
- **Redis:** cache tóm tắt đơn theo \`orderId\`; TTL 30 giây.
- **Cassandra:** nhận sự kiện hành vi với tốc độ cao, lưu theo \`customerId\` và khoảng thời gian.
- **Neo4j:** truy vấn đường đi quan hệ người dùng–sản phẩm cho tính năng gợi ý.

Các yêu cầu giả định: API đọc đơn phải trả trong 150 ms ở p99 khi tải đỉnh 2.000 RPS; cập nhật đơn cần bảo đảm quy tắc trạng thái; sự kiện hành vi đến theo burst và có thể xử lý trễ ít phút; giao diện hiển thị thay đổi đơn ngay sau khi người dùng bấm lưu.

**Nhiệm vụ:**

1. Chọn sync, async hoặc reactive cho **bốn đường truy cập**: cập nhật trạng thái đơn; đọc cache đơn; nhận/batch sự kiện hành vi; streaming cập nhật cho dashboard. Nêu lý do và điều kiện để đổi lựa chọn.
2. Vẽ chuỗi controller → application → port → adapter → driver → database và xác định nơi đánh dấu thời gian bắt đầu/kết thúc để tính p99.
3. Mô tả xử lý khi Redis timeout sau khi yêu cầu GET đã được gửi, khi Cassandra consumer ghi xong nhưng chưa ack và khi MongoDB cập nhật đã commit nhưng HTTP client mất kết nối.
4. Thiết kế một giới hạn concurrency/backpressure cho đường nhận sự kiện để không tạo hàng đợi vô hạn.
5. Nêu **ba chỉ số kỹ thuật** giúp phân biệt “thiếu thread” với “database quá tải” và “consumer xử lý chậm”.

**Gợi ý lời giải có điều kiện:**

- **Cập nhật đơn:** một command handler đồng bộ với transaction/session rõ ràng là điểm khởi đầu hợp lý. Có thể dùng reactive transaction nếu toàn bộ ứng dụng vốn reactive và driver hỗ trợ đúng semantics. Cả hai cần version/idempotency và nguồn có thẩm quyền.
- **Redis cache:** đường đọc sync đơn giản có thể đủ nhanh; Lettuce async thuận tiện nếu API điều phối nhiều I/O và đang thiếu tài nguyên do chờ. Cache miss cần fallback nguồn với timeout/budget rõ ràng.
- **Cassandra event ingest:** dùng async có giới hạn in-flight hoặc reactive với concurrency bounded; nếu qua broker cần checkpoint, retry, xử lý event lặp, kiểm soát backlog và phân vùng phù hợp.
- **Dashboard streaming:** \`Flux\`/SSE hoặc một cơ chế stream tương đương có ích nếu có nhiều cập nhật liên tục. Cần dọn subscription, resume khi mất kết nối và giới hạn tốc độ đẩy tới client.
- **Hiển thị ngay sau cập nhật:** client có thể dùng giá trị trạng thái vừa commit được trả từ command, hoặc đọc nguồn/đợi projection đạt version yêu cầu. Không được giả định Redis đã kịp đồng bộ.

Những đề xuất này cần được kiểm tra với tải thật, index, kích thước payload, transaction/consistency level và tài nguyên thực tế của từng driver.

## 16. Ghi nhớ

**Đồng bộ** thuận tiện cho luồng nghiệp vụ tuyến tính và thường là phương án hợp lý khi đáp ứng tải. **Bất đồng bộ** giúp điều phối công việc I/O mà không cần thread chờ cho mỗi thao tác nếu driver thật sự non-blocking. **Reactive** thêm hợp đồng luồng, tín hiệu nhu cầu, phép biến đổi và khả năng quản lý streaming, nhưng yêu cầu kiểm soát backpressure, cancellation và context xuyên suốt.

Chọn mô hình truy cập bằng **ngữ nghĩa nghiệp vụ, đặc điểm workload, hỗ trợ thực của driver, khả năng vận hành và số liệu đo**. MongoDB, Redis, Cassandra và Neo4j có những cách truy cập khác nhau, song nguyên tắc chung vẫn là: đường đọc/ghi phải giữ tính đúng, giới hạn tài nguyên, truyền lỗi trung thực và đáp ứng độ trễ, thông lượng, mở rộng cùng chi phí mà ứng dụng Java cần.
