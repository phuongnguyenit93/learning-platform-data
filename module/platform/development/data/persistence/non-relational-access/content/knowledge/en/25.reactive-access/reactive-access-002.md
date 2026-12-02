# Thư viện phản ứng không tự biến mọi thao tác thành không chặn

Một API Java sử dụng **Spring WebFlux** và trả về **Mono&lt;Course&gt;** từ phương thức controller. Nhìn chữ *reactive*, nhóm phát triển cho rằng dịch vụ đã trở thành **non-blocking**. Nhưng bên trong service, một repository vẫn gọi **MongoDB synchronous driver** rồi mất 300 ms để chờ mạng. Khi tải tăng, event-loop threads bị giữ lại; những request không liên quan cũng bắt đầu chậm. Chỉ đổi kiểu trả về từ **Course** sang **Mono&lt;Course&gt;** đã không thay đổi được bản chất của thao tác I/O.

Trọng tâm bài học là một nguyên tắc: **reactive là mô hình phối hợp luồng dữ liệu và tín hiệu; non-blocking là thuộc tính của cách một thao tác chờ và tiến triển.** Một chuỗi sử dụng Reactor, RxJava hay Reactive Streams có thể chứa lời gọi chặn. Tương tự, một API trả **CompletableFuture** có thể thực hiện lệnh chặn trên một thread pool. Để hệ thống thực sự tránh giữ event-loop threads trong lúc chờ database, phải nhìn tới **driver, transport, scheduler, serialization, mapping, transaction và toàn bộ call chain**.

Bài thuộc chương **Bất đồng bộ và phản ứng** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j, cùng thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Chúng ta sẽ phân biệt native reactive/async drivers với synchronous clients, cách dùng Reactor an toàn và những giới hạn không tự biến mất khi đổi lập trình sang kiểu phản ứng.

Sau bài này, bạn có thể:

- Phân biệt **synchronous**, **asynchronous**, **non-blocking**, **reactive**, **backpressure** và **parallelism**.
- Chỉ ra chính xác lệnh **blocking** trong call chain thay vì dựa vào tên method hoặc kiểu **Mono/Flux**.
- Giải thích tại sao **Mono.just(blockingCall())** và **map(x -&gt; blockingCall(x))** vẫn có thể làm nghẽn event loop.
- Bọc một thao tác blocking bắt buộc bằng **Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())**, hiểu đây là **cách cô lập**, không phải non-blocking I/O thật.
- Sử dụng reactive driver cho MongoDB hoặc async driver cho Redis/Cassandra, phân biệt driver và adapter Publisher.
- Hiểu **publishOn/subscribeOn**, demand/backpressure, bounded concurrency, timeout, cancellation và resource cleanup.
- Thiết kế xử lý kết quả nhiều trang hoặc nhiều item mà không gây heap overflow/queue overload.
- Kiểm thử và đo **event-loop blocking**, thread pool saturation, connection pool, latency, error propagation và cancellation.

## 1. Một lời gọi reactive có thể vẫn chặn

Xét hai đoạn xử lý gần giống nhau:

~~~java
Course findCourse(String id) {
    return blockingRepository.findById(id); // chờ I/O trên thread hiện tại
}
~~~

~~~java
Mono<Course> findCourse(String id) {
    Course course = blockingRepository.findById(id);
    return Mono.just(course);
}
~~~

Đoạn thứ hai trả **Mono**, nhưng **findById** đã thực thi trước khi Mono được tạo. Nếu phương thức này chạy trên một Netty event-loop thread, thread vẫn bị giữ trong suốt thời gian gọi database.

Một cách sửa tạm:

~~~java
Mono<Course> findCourse(String id) {
    return Mono.fromCallable(
            () -> blockingRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

Ở đây phép gọi được **hoãn tới lúc subscription** và được lên lịch trên một pool thích hợp cho tác vụ blocking. Nó **vẫn chặn một worker thread** khi chờ database. Sự khác biệt là không chặn event loop nếu chuỗi được tổ chức đúng. Giải pháp tốt hơn khi có điều kiện là dùng **driver bất đồng bộ/reactive thật**.

### 1.1. Sơ đồ đường đi dữ liệu

~~~mermaid
flowchart TD
    A["WebFlux controller trả Mono"] --> B{"Repository sử dụng I/O nào?"}
    B -- "Synchronous driver" --> C["findById: giữ thread cho đến khi I/O xong"]
    B -- "Reactive/async driver" --> D["Driver quản lý I/O bất đồng bộ"]
    C --> E{"Chạy ở thread nào?"}
    E -- "Netty event loop" --> F["Có thể gây nghẽn event loop"]
    E -- "boundedElastic worker" --> G["Cô lập blocking; worker vẫn bị giữ"]
    D --> H["Publisher/CompletionStage báo kết quả"]
    G --> I["Reactor phát tín hiệu"]
    H --> I
~~~

Sơ đồ không có nghĩa **mọi** hành vi của một reactive driver đều không thể chặn. Kết nối ban đầu, DNS, TLS, codec, chuyển đổi dữ liệu, callback do người dùng viết, hoặc native dependencies có thể phát sinh chi phí và một số chỗ chặn theo implementation. Cần đo **toàn bộ luồng thực**.

## 2. Định nghĩa đúng các thuật ngữ

| Thuật ngữ | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Synchronous** | Caller thường đợi kết quả trước khi thực hiện bước tiếp | Mọi hoạt động đều không mở rộng được |
| **Asynchronous** | Kết quả đến qua callback, future hoặc signal về sau | Thao tác thực thi không giữ thread nào |
| **Blocking I/O** | Thread gọi bị giữ trong lúc đợi I/O hoặc tài nguyên | Chắc chắn lỗi nếu dùng đúng pool riêng |
| **Non-blocking I/O** | Không cần giữ thread đang gọi chỉ để chờ socket sẵn sàng theo cơ chế I/O | Toàn bộ CPU/mapping/callback tự động không chặn |
| **Reactive** | Phối hợp stream/events bằng Publisher/Subscriber, operators, signals | I/O bên trong chắc chắn non-blocking |
| **Backpressure** | Downstream truyền nhu cầu (demand) để giới hạn item từ Publisher tuân thủ giao thức | Database hoặc queue luôn giảm work theo đúng demand ngay lập tức |
| **Concurrency** | Nhiều công việc đang tiến triển trong cùng khoảng thời gian | Chúng được thực thi đồng thời trên nhiều CPU |
| **Parallelism** | Nhiều công việc thực sự chạy đồng thời | Cần thiết cho mọi I/O-bound request |

### 2.1. “Không chặn thread” không đồng nghĩa “không có chờ đợi”

Vẫn có network latency, queueing, lock contention, pool wait, rate limit và thời gian database chạy query. Non-blocking chủ yếu thay **cách quản lý thread đang chờ**, không làm lệnh truy vấn từ 300 ms thành 3 ms.

### 2.2. Reactive Streams là giao thức giữa Publisher và Subscriber

Với **Publisher&lt;T&gt;**, subscriber nhận **onSubscribe**, có thể **request(n)**, rồi nhận tối đa số onNext phù hợp demand, cuối cùng **onComplete** hoặc **onError**; subscriber cũng có thể **cancel**. Reactor **Mono** và **Flux** là hai kiểu cung cấp thêm nhiều operators trên nền Reactive Streams:

- **Mono&lt;T&gt;**: 0 hoặc 1 giá trị rồi hoàn tất hoặc lỗi.
- **Flux&lt;T&gt;**: 0 tới nhiều giá trị rồi hoàn tất hoặc lỗi.
- Không phải tất cả Publisher đều hỗ trợ cùng scheduling, cancellation và resource semantics.

Một operator Reactor có thể là non-blocking, nhưng callback đưa vào operator lại có thể gọi synchronous SDK, sleep, file I/O hoặc lock. **Kiểu Publisher không kiểm tra hay sửa tính chất lời gọi bên trong callback.**

## 3. Event loop và vì sao blocking ở đây đặc biệt nguy hiểm

Trong một deployment WebFlux dùng Reactor Netty, **số event-loop threads thường nhỏ**, mỗi thread phục vụ nhiều kết nối và xử lý các sự kiện I/O. Nếu một callback trên event loop chờ MongoDB synchronous query 300 ms, event loop đó không thể tiến triển những callback khác trong khoảng thời gian bị giữ.

~~~text
Event loop A:
  request 1 -> blocking DB wait 300 ms
  request 2 -> chưa được xử lý trong khoảng wait
  request 3 -> chờ callback
  ...

Worker pool cho blocking:
  event loop A -> schedule task -> tiếp tục xử lý event khác
  worker X     -> blocking DB wait 300 ms
  task xong    -> phát kết quả về chuỗi Reactor
~~~

**Chuyển blocking sang worker pool giảm ảnh hưởng tới event loop**, nhưng vẫn chiếm một worker mỗi thao tác đang chờ, còn queue/pool hữu hạn. Nếu số request đồng thời vượt khả năng worker/DB pool, vẫn có latency, xếp hàng, từ chối hoặc timeout.

### 3.1. Hai giới hạn thường gặp

Một service có:

~~~text
Netty event loops         = số lượng nhỏ do runtime cấu hình
boundedElastic workers    = có trần, có queue
MongoDB JDBC-like pool    = pool kết nối hữu hạn
MongoDB synchronous driver = giữ worker chờ query
~~~

Tăng số boundedElastic workers không tạo thêm năng lực xử lý database một cách tuyến tính. Nếu connection pool chỉ có 50 kết nối và DB đã hết throughput, đẩy 500 thao tác blocking song song có thể làm tăng queueing, context switching và timeout.

### 3.2. Tại sao Servlet MVC không đồng nghĩa với “tồi hơn”?

Ứng dụng Spring MVC với synchronous drivers có thể là lựa chọn phù hợp cho tải vừa phải và code đơn giản. Thread-per-request hoặc virtual threads (nếu môi trường hỗ trợ) có những tradeoff khác. **Mục tiêu của reactive không phải “càng ít thread càng tốt” bằng mọi giá**, mà là quản lý concurrency/demand và I/O phù hợp workload.

Java virtual threads có thể giúp nhiều tác vụ blocking đồng thời với chi phí thread thấp hơn trong các điều kiện phù hợp, nhưng **blocking API không vì thế biến thành một native non-blocking protocol**, và giới hạn DB/pool vẫn tồn tại. Không kết luận reactive luôn có latency thấp hơn MVC/virtual threads mà không benchmark.

## 4. Những dấu hiệu blocking cần kiểm tra trong Java call chain

| Thao tác | Nguy cơ blocking | Cách đánh giá |
| --- | --- | --- |
| **Thread.sleep(...)** | Chặn thread hiện tại | Dùng delay non-blocking phù hợp nếu chỉ cần timer |
| **Mono.block() / Flux.blockFirst()** | Chặn caller đợi tín hiệu | Không gọi trên event loop |
| **Future.get()/join()** | Có thể chặn caller | Dùng Publisher/CompletionStage composition |
| **Synchronous MongoDB client.find().first()** | Chờ I/O đồng bộ | Reactive MongoDB driver hoặc boundedElastic |
| **JDBC executeQuery()** | Blocking I/O theo API JDBC thông thường | R2DBC ở hệ hỗ trợ hoặc cách ly blocking |
| **Redis synchronous commands** | Có thể chặn caller | Lettuce async/reactive commands hoặc cách ly |
| **Cassandra synchronous execute()** | Caller đợi query | executeAsync và adapter không chặn |
| **FileInputStream.read()/Files.readAllBytes()** | I/O file đồng bộ | Bounded I/O pool hoặc API async được kiểm chứng |
| **RestTemplate synchronous call** | Blocking HTTP | Async/non-blocking HTTP client |
| **JSON codec/CPU xử lý lớn** | Có thể giữ CPU quá lâu dù không đợi I/O | Đo CPU/event-loop, tách CPU-heavy nếu cần |
| **synchronized/Lock wait** | Có thể giữ thread khi đợi lock | Sửa contention, không bọc Mono để che |
| **Logging appender đồng bộ chậm** | Có thể block khi ghi console/file/network | Cấu hình log queue/async và đo tail latency |

Một method tên **getAsync**, **findReactive** hoặc trả **CompletableFuture** không đủ để phân loại. Cần biết **implementation**: có gọi synchronous method trên thread pool, sử dụng non-blocking socket, hay trả future đã được hoàn thành sau I/O chặn?

### 4.1. Ba cấp độ cần review

1. **API surface:** return type Mono, Flux, CompletionStage, blocking value?
2. **Execution semantics:** phần I/O thực sự chạy ở đâu, có giữ thread trong lúc chờ không, queue/pool nào quản lý?
3. **Operational semantics:** demand/backpressure có đi tới driver không, cancellation có hủy query không, timeout/retry/memory/connection pool giới hạn ra sao?

Chỉ kiểm tra cấp 1 sẽ dễ tạo “reactive facade” cho một hệ thống thực sự vẫn blocking.

## 5. Các lỗi Reactor phổ biến nhất

### 5.1. Mono.just không làm biểu thức thành lazy

~~~java
// SAI: database call diễn ra trước khi Mono.just được gọi.
Mono<Course> getById(String id) {
    return Mono.just(blockingStore.find(id));
}
~~~

Nếu **blockingStore.find(id)** mất 300 ms, method getById cũng mất khoảng thời gian đó trước khi trả Mono. Chưa có subscriber nào, nhưng I/O đã chạy.

Thay bằng:

~~~java
Mono<Course> getById(String id) {
    return Mono.fromCallable(
            () -> blockingStore.find(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

**Mono.fromCallable** đưa lời gọi vào lúc subscription, còn **subscribeOn** chọn Scheduler thực thi subscription/nguồn khi chuỗi được subscribe theo semantics Reactor.

### 5.2. Mono.defer giúp hoãn việc xây Publisher

~~~java
// Dùng khi một method trả Mono cần được gọi lúc subscribe.
Mono<Course> getById(String id) {
    return Mono.defer(() -> reactiveStore.find(id));
}
~~~

Nếu **reactiveStore.find(id)** tự trả publisher lazy, việc defer đôi khi không bắt buộc; nhưng nó hữu ích khi method tạo publisher có side effects hoặc cần lấy dữ liệu/configuration tại thời điểm subscription.

**Mono.defer không làm blocking I/O bên trong trở thành non-blocking.** Nếu lambda trong defer gọi blockingStore.find rồi Mono.just, sự chặn chỉ được dời từ assembly time sang subscription time, vẫn có nguy cơ chặn event loop.

### 5.3. map chạy callback trên thread đang xử lý tín hiệu

~~~java
Mono<CourseView> view(String id) {
    return reactiveRepository.find(id)
        .map(course -> {
            // SAI nếu method này chặn:
            String price = legacyHttpClient.fetchPrice(course.id());
            return new CourseView(course.id(), price);
        });
}
~~~

**map** không tự cấp một thread khác cho callback. Nếu driver phát onNext trên event-loop hoặc một thread nhạy cảm, callback blocking ở đó sẽ gây nghẽn. Tương tự **doOnNext**, **filter**, **handle**, **flatMap mapper**, **onErrorResume** đều có thể thực hiện code blocking nếu người viết đưa vào.

Muốn dùng một lời gọi chặn tạm thời ở nhánh map, hãy tạo một Publisher riêng có Scheduler:

~~~java
Mono<CourseView> view(String id) {
    return reactiveRepository.find(id)
        .flatMap(course ->
            Mono.fromCallable(() ->
                    legacyHttpClient.fetchPrice(course.id()))
                .subscribeOn(Schedulers.boundedElastic())
                .map(price -> new CourseView(
                    course.id(), price))
        );
}
~~~

Ở đây một nhánh blocking được cách ly. Nếu một danh sách hàng nghìn course đều gọi HTTP đồng thời, còn cần giới hạn concurrency, connection pool và rate limiting; từCallable/boundedElastic không tự tạo ngân sách đó.

### 5.4. block() là ranh giới bắt buộc phải review

~~~java
// SAI trong một WebFlux controller / event-loop callback:
Course course = reactiveRepository.find(id).block();
return Mono.just(course);
~~~

**block()** khiến caller chờ completion. Reactor còn phát hiện và từ chối một số thao tác blocking trên các threads đánh dấu non-blocking (tùy Scheduler/runtime), nhưng **không nên phụ thuộc hoàn toàn vào exception** để bảo vệ hệ thống: blocking khác, như JDBC hoặc sleep, không nhất thiết bị chặn tự động.

**block() không hoàn toàn bị cấm trong mọi bối cảnh**: tại entrypoint đồng bộ rõ ràng như command-line program hoặc một migration tool không chạy trên event loop, có thể dùng block theo contract. Tuy nhiên, trong pipeline reactive, nên **compose** bằng map/flatMap/zip thay vì block rồi tạo Mono trở lại.

## 6. subscribeOn khác publishOn và tại sao tên Scheduler không đủ

**subscribeOn** ảnh hưởng scheduling của quá trình subscribe/nguồn upstream; **publishOn** chuyển execution context của các tín hiệu xuống các operators ở phía sau nó trong chuỗi. Vị trí operators và cách nguồn phát tín hiệu rất quan trọng.

~~~java
Mono<String> example() {
    return Mono.fromCallable(() -> {
            // Blocking call trên boundedElastic worker.
            return blockingStore.findTitle();
        })
        .subscribeOn(Schedulers.boundedElastic())
        .map(String::trim)
        .publishOn(Schedulers.parallel())
        .map(String::toUpperCase);
}
~~~

**parallel()** hợp với nhiều tác vụ CPU-bound ngắn; **boundedElastic()** được thiết kế để chứa các tác vụ blocking có giới hạn. Không dùng một Scheduler cho mọi loại công việc. Dùng **publishOn(parallel())** sau một source chặn không chữa việc source đã chặn trước publishOn.

### 6.1. Một lỗi rất hay gặp

~~~java
// SAI: synchronous DB call xảy ra trước khi Mono được tạo.
return Mono.just(blockingStore.find(id))
    .publishOn(Schedulers.boundedElastic());
~~~

Lúc **publishOn** có thể chuyển tín hiệu sang pool thì thao tác **blockingStore.find(id)** đã chạy xong trên thread gọi.

### 6.2. Không dùng parallel() cho I/O chặn

~~~java
// KHÔNG NÊN: chặn CPU worker pool bằng synchronous DB call.
return Mono.fromCallable(() -> blockingStore.find(id))
    .subscribeOn(Schedulers.parallel());
~~~

Nếu pool CPU bị giữ chờ database, những tác vụ computation ngắn cũng bị chậm. **boundedElastic** là một giải pháp tạm cho blocking I/O, nhưng nó vẫn hữu hạn. Với throughput cao, chuyển sang native asynchronous driver thường thích hợp hơn.

### 6.3. Scheduler không thay thế deadline và pool control

Ngay cả khi request được cách ly đúng:

~~~text
Request rate       = 500/s
DB average latency = 200 ms
Work-in-flight     ~= 100 thao tác (ước lượng theo Little's Law)
DB connection pool = 30 connections
~~~

Nếu 100 operations đồng thời cần 30 connections, sẽ có queueing. Phải đo phân phối latency, số connections, pool wait và khả năng DB thay vì chỉ tăng worker threads. Con số 100 ở đây là ước lượng khi hệ ở trạng thái tương đối ổn định, không phải giới hạn cứng hoặc bảo đảm throughput.

## 7. Chọn driver: lớp API mới không sửa implementation cũ

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java có thể kết nối MongoDB, Redis, Cassandra và Neo4j bằng các thư viện có những đặc tính khác nhau. Cần xác định chính xác **loại driver và lời gọi** ở runtime.

| Engine | Ví dụ lời gọi có thể blocking | Hướng async/reactive | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **MongoDB** | Synchronous Java Driver **MongoCollection.find(...).first()** | MongoDB Reactive Streams Java Driver, Spring Data Reactive MongoDB | Đúng package client, cursor, driver lifecycle, backpressure |
| **Redis** | Lettuce synchronous commands hoặc Jedis API đồng bộ | Lettuce async **RedisFuture**, Lettuce reactive API | Connection pool, startup, timeout, command queue, serialization |
| **Cassandra** | Java Driver **CqlSession.execute(...)** | **executeAsync(...)** trả CompletionStage; adapter Reactor | Paging state, query fan-out, connection pool, callback/mapping |
| **Neo4j** | Session.executeRead/executeWrite với synchronous driver API | Reactive API của Neo4j Java Driver theo phiên bản, hoặc async API phù hợp | Transaction scope, streaming record, close/cancel, query cost |
| **DynamoDB** | AWS SDK v2 **DynamoDbClient.getItem(...)** | **DynamoDbAsyncClient** trả CompletableFuture | NIO HTTP provider, connection/credential setup, retry/throttling |
| **Elasticsearch/OpenSearch** | Search HTTP client synchronous | Async transport/client tương thích version | Client/server compatibility, response size, query execution |
| **SQL nếu tích hợp thêm** | **JDBC** synchronous blocking | **R2DBC** qua driver hỗ trợ | Transaction context, connection pool, semantics khác JDBC |

**Lưu ý:** tên của một sản phẩm không xác định API. Chẳng hạn **MongoCollection** xuất hiện ở những package khác nhau; một loại synchronous trả document/cursor, loại reactive trả **Publisher**. Với Cassandra, async completion stage không tự sinh một **Flux** có backpressure chặt tới từng row. Với Neo4j, những API **RxSession/ReactiveSession** và transaction methods khác nhau giữa các major versions; tránh sao chép ví dụ không khớp dependency.

### 7.1. Checklist trước khi gọi là “native non-blocking”

- Đường I/O có trả quyền điều khiển khi socket đang chờ hay giữ worker thread?
- Code tạo client/connection có chặn không, và có vô tình tạo client cho từng request?
- Callback convert/map có làm I/O hoặc CPU nặng không?
- Publisher có kết nối với **demand** của DB cursor/page fetch không?
- Hủy subscription có dừng fetch/close cursor/session hay chỉ bỏ consumer?
- Query có thể load toàn bộ kết quả vào memory trước khi phát onNext không?
- Giới hạn kết nối, in-flight operations, page size, queue và timeout đặt ở đâu?
- Các overload và API names có đúng với **phiên bản dependency đang chạy**?

## 8. MongoDB: synchronous Java Driver so với Reactive Streams Driver

### 8.1. Ví dụ synchronous client

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;

public final class SyncCourseStore {
    private final MongoCollection<Document> courses;

    public SyncCourseStore(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    public Document find(String tenantId, String courseId) {
        return courses.find(and(
            eq("tenantId", tenantId),
            eq("courseId", courseId)
        )).first(); // synchronous API: có thể chờ I/O trên caller.
    }
}
~~~

Lời gọi **first()** ở synchronous API có thể giữ thread trong khi chờ database. Trả **Mono.just(store.find(...))** không thay đổi điều đó.

### 8.2. Ví dụ Reactive Streams MongoDB driver

~~~java
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;
import static com.mongodb.client.model.Filters.*;

public final class ReactiveCourseStore {
    private final MongoCollection<Document> courses;

    public ReactiveCourseStore(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    public Mono<Document> find(
            String tenantId, String courseId) {
        return Mono.from(courses.find(and(
            eq("tenantId", tenantId),
            eq("courseId", courseId)
        )).first());
    }

    public Flux<Document> publishedCourses(String tenantId) {
        return Flux.from(courses.find(and(
            eq("tenantId", tenantId),
            eq("status", "PUBLISHED")
        )).limit(100));
    }
}
~~~

Hai class có **MongoCollection** nhưng thuộc **hai package khác nhau**. Ví dụ reactive **Mono.from(Publisher)** lấy tối đa một kết quả; **Flux.from(Publisher)** phát nhiều document. Nó không tự bảo đảm:

- Index theo tenantId/courseId/status đã được tạo.
- Query đủ giới hạn; ví dụ limit(100) là chính sách minh họa.
- TenantId đã qua **authorization** trước khi truy vấn.
- Callback downstream không làm blocking work.
- Mọi cursor/session cleanup đáp ứng yêu cầu khi cancel/timeout; cần kiểm chứng driver version và thực nghiệm.

Không dùng **Flux.fromIterable(syncFindIterable)** như một cách thay thế native driver rồi gọi đó là non-blocking I/O. Iterable có thể gọi synchronous cursor.next() trên thread đang subscribe.

### 8.3. Spring Data Reactive MongoDB

Với Spring Data Reactive MongoDB:

~~~java
import org.springframework.data.mongodb.repository.ReactiveMongoRepository;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

public interface ReactiveCourseRepository
        extends ReactiveMongoRepository<CourseDocument, String> {

    Mono<CourseDocument> findByTenantIdAndCourseId(
        String tenantId, String courseId);

    Flux<CourseDocument> findByTenantIdAndStatus(
        String tenantId, String status);
}
~~~

**CourseDocument** là domain document class do dự án định nghĩa, có mapping field phù hợp. Repository reactive phải được cấu hình dùng **Reactive Mongo infrastructure/driver**, không chỉ đổi kiểu return trên một synchronous repository rồi cast. Cũng cần giới hạn cardinality của method trả Flux; một find theo status có thể phát rất nhiều items. Cân nhắc paginated/sort query, backpressure và server-side limits theo API cụ thể.

### 8.4. Reactive query vẫn có thể chậm

Nếu MongoDB phải COLLSCAN hàng triệu documents do thiếu index, non-blocking driver không biến query thành nhanh. Worker threads có thể rảnh hơn, nhưng connection/DB vẫn bận và request vẫn có latency lớn. Đo query plan, **batchSize**, number of documents, p95/p99 latency và buffer pressure. Tránh gọi **collectList()** không giới hạn trên một Flux trả hàng triệu document.

## 9. Redis: Lettuce synchronous, asynchronous và reactive interfaces

Redis phục vụ các truy vấn key-value nhanh, nhưng một network round trip vẫn có thời gian chờ. Tùy client và method, Java caller có thể bị chặn.

### 9.1. Synchronous Lettuce command

~~~java
import io.lettuce.core.api.StatefulRedisConnection;

String readSync(
        StatefulRedisConnection<String, String> connection,
        String key) {
    return connection.sync().get(key); // synchronous command
}
~~~

Nếu được gọi trong event-loop callback, lệnh này có thể giữ thread trong khi chờ Redis.

### 9.2. Asynchronous Lettuce + Reactor adapter

~~~java
import io.lettuce.core.api.async.RedisAsyncCommands;
import reactor.core.publisher.Mono;

public final class RedisCourseCache {
    private final RedisAsyncCommands<String, String> commands;

    public RedisCourseCache(
            RedisAsyncCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String cacheKey) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(commands.get(cacheKey))
        );
    }
}
~~~

**commands.get(cacheKey)** trả một RedisFuture theo Lettuce API async; adapter sang CompletionStage/Mono giúp tiếp tục Reactor pipeline. **Mono.defer** giữ lời gọi phát command tới lúc subscription. Bản chất asynchronous đến từ **Lettuce async commands và implementation/network transport**, không đến từ việc Mono có tồn tại.

Đừng tạo **RedisClient.connect()** trên mỗi GET request rồi kỳ vọng vì kết quả bọc trong Mono nên kết nối cũng non-blocking. Thiết lập connection, DNS/TLS và credential có lifecycle/chi phí riêng. Khởi tạo client và quản lý connection phù hợp vòng đời ứng dụng.

### 9.3. Reactive Lettuce commands

Lettuce cũng cung cấp reactive API cho nhiều lệnh (phụ thuộc version):

~~~java
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

public final class RedisReactiveCache {
    private final RedisReactiveCommands<String, String> commands;

    public RedisReactiveCache(
            RedisReactiveCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return commands.get(key);
    }
}
~~~

Không vì một command trả Mono mà Redis tự xử lý 100.000 GET/second dưới mọi điều kiện. Phải giới hạn in-flight commands, cache key cardinality, payload size, connection health và Redis server throughput. Một subscriber chậm chưa chắc làm **Redis server-side work** dừng tương ứng từng item, nhất là khi command đã được gửi.

### 9.4. Cache miss, timeout và fallback

Redis **GET** có thể trả không có value, adapter thường thể hiện dưới dạng Mono.empty/giá trị null được chuyển đổi theo API. Không dùng **onErrorResume(e -> Mono.empty())** cho mọi lỗi, vì:

- Cache miss là kết quả hợp lệ.
- Lỗi timeout/network/credential cần metric khác.
- Fallback MongoDB có thể gây **cache stampede** nếu Redis down.
- Một fallback synchronous MongoDB trực tiếp trong flatMap lại đưa blocking vào pipeline.

Fallback hợp lý phải phân loại lỗi, giới hạn concurrency/retries và dùng đúng driver ở nhánh đọc dữ liệu gốc.

## 10. Cassandra: CompletableFuture không tự là Publisher có backpressure theo row

Với Java Driver 4.x, **CqlSession.execute(...)** là API synchronous, còn **executeAsync(...)** trả completion stage cho một trang kết quả bất đồng bộ.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> queryFirstPage(
        CqlSession session, String tenantId) {
    SimpleStatement statement = SimpleStatement.builder(
            "SELECT course_id, title FROM courses_by_tenant "
            + "WHERE tenant_id = ?")
        .addPositionalValue(tenantId)
        .setPageSize(100)
        .build();

    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)));
}
~~~

Đoạn này sử dụng **CompletionStage** do async Java Driver trả về; không cần **subscribeOn(boundedElastic)** nếu đường executeAsync thực sự là I/O bất đồng bộ theo driver/runtime cấu hình. **Mono.defer** giúp thao tác được khởi động khi có subscriber. Dù vậy:

- **Session** cần được tạo/quản lý theo vòng đời ứng dụng; kết nối ban đầu và credential có thể tốn chi phí.
- **SimpleStatement** phải dùng key partition hợp lệ; query ngoài khóa có thể thất bại hoặc rất đắt.
- **executeAsync** trả một trang; không tự tạo Flux toàn bộ row với backpressure hoàn chỉnh.
- Mapping row, fetch next page, cancellation, timeout/retry phải có quy tắc.
- Completion callbacks có thể chạy trên driver threads; không đặt blocking work nặng trong chúng.

### 10.1. Phân trang bất đồng bộ

Ở Java Driver 4.x, **AsyncResultSet.currentPage()** biểu diễn các row của trang hiện tại và **fetchNextPage()** có thể trả CompletionStage cho trang sau:

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Flux<Row> streamPages(Mono<AsyncResultSet> firstPage) {
    return firstPage
        .expand(page -> page.hasMorePages()
            ? Mono.fromCompletionStage(page.fetchNextPage())
            : Mono.empty())
        .concatMapIterable(AsyncResultSet::currentPage);
}
~~~

Đây là một **mô hình minh họa**: **expand** có thể chủ động truy vấn các trang tiếp trước khi downstream tiêu thụ hết row của trang hiện tại, tùy semantics/prefetch. Vì vậy **đừng tuyên bố đây là streaming từ Cassandra với backpressure chặt trên mỗi row**. Với job lớn hoặc cần giới hạn bộ nhớ và I/O, thiết kế cursor/paging adapter có **bounded prefetch**, không fetch next page trước khi cần, có khả năng dừng khi cancel và lưu paging state nếu cần resume.

**Cassandra paging state không tự là token tùy ý để client dùng trên query khác**; nếu HTTP API cung cấp continuation, phải gắn với tenant/query/page size và kiểm tra quyền/định dạng/phiên bản.

## 11. Neo4j, DynamoDB và search clients: đọc đúng semantics

### 11.1. Neo4j

Neo4j Java Driver cung cấp các API synchronous và reactive/async theo phiên bản. Với synchronous API:

~~~java
try (var session = driver.session()) {
    return session.executeRead(tx ->
        tx.run(
            "MATCH (c:Course {tenantId:$tenantId, courseId:$id}) "
                + "RETURN c.title AS title",
            org.neo4j.driver.Values.parameters(
                "tenantId", tenantId, "id", id))
        .single().get("title").asString()
    );
}
~~~

Đây là **fragment synchronous** sử dụng biến **driver, tenantId, id** đã tồn tại, không phải reactive driver. Bọc cả fragment vào **Mono.just(...)** vẫn chặn. Với native reactive Neo4j API, chọn loại **ReactiveSession/RxSession** và transaction API chính xác theo major version, chuyển Publisher thành Mono/Flux, thực hiện mapping không chặn và quản lý close/cancel của session/transaction.

**Neo4j query có path expansion lớn** vẫn có thể chậm dù Java không giữ thread đợi. Giới hạn depth, fan-out, result count, deadline, tenant/path boundary và index theo workload. Reactive driver không cho phép bỏ qua kiểm tra quyền trên các node/relationship trung gian.

### 11.2. DynamoDB AsyncClient

Với AWS SDK Java 2.x:

~~~java
import reactor.core.publisher.Mono;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public Mono<GetItemResponse> getItemAsync(
        DynamoDbAsyncClient client, GetItemRequest request) {
    return Mono.defer(() ->
        Mono.fromFuture(client.getItem(request)));
}
~~~

**DynamoDbAsyncClient.getItem** trả **CompletableFuture**. Với HTTP async provider hỗ trợ non-blocking I/O, caller không phải chờ socket như synchronous DynamoDbClient. Tuy nhiên:

- Credentials/region/HTTP client bootstrap có thể có hành vi riêng.
- Retry/throttling vẫn có thể kéo dài latency.
- GetItem theo key đầy đủ, GSI và Query paging vẫn có giới hạn DynamoDB.
- Future hoàn tất không có nghĩa business transaction trên nhiều hệ đã hoàn thành.
- Tác vụ map response, parse payload lớn, verify signature trong callback vẫn tốn CPU.

Không dùng **Mono.just(client.getItem(request).join())**: join đợi future và chặn caller.

### 11.3. Elasticsearch/OpenSearch async transport

Một client tìm kiếm có async methods hoặc future response giúp HTTP I/O được phối hợp bất đồng bộ. Nhưng Query DSL nặng, deep pagination, wildcard/fuzzy/aggregation lớn vẫn tiêu tốn CPU/heap tại search cluster. Nếu Java chuyển JSON response lớn thành **List** hàng trăm nghìn hits trước khi phát Flux, pipeline **không còn streaming memory-efficient** mặc dù HTTP client được gọi bất đồng bộ.

Điều quan trọng là **API pagination + response limit + backend query budget**, không chỉ tên async method. Khi thay Elasticsearch bằng OpenSearch, kiểm tra client/server compatibility, auth, cancellation và transport behavior.

## 12. Backpressure: downstream request(n) không điều khiển tất cả tài nguyên

Reactive Streams mô tả **demand** giữa Publisher và Subscriber. Subscriber có thể request tối đa n items, và Publisher tuân thủ giao thức không được phát onNext vượt demand đó. Nhưng ở tầng database, một query đã được gửi có thể đang chạy; client có thể đã đọc một batch hoặc trang; connection pool, socket buffers và queues vẫn cần được quản lý riêng.

~~~mermaid
flowchart LR
    A["Subscriber request(n)"] --> B["Reactor operators"]
    B --> C["Reactive driver Publisher"]
    C --> D["Client/page/network buffers"]
    D --> E["NoSQL server query"]
    E --> D
    D --> C
    C --> B
    B --> F["Subscriber onNext"]
~~~

### 12.1. Những mức giới hạn khác nhau

| Tầng | Cần giới hạn | Nếu bỏ qua |
| --- | --- | --- |
| HTTP/API | pageSize, byte size, request timeout | Client đòi toàn bộ dữ liệu |
| Reactor | demand, concurrency, prefetch, buffering | Heap/queue tăng khi downstream chậm |
| Driver | batch size, in-flight requests, connections | Pool/transport quá tải |
| NoSQL server | page/read/write limits, query timeout, cost | CPU, disk, network và hot partition cao |
| Worker | số task blocking / queue | boundedElastic saturation |
| Cross-system | retries, rate limit, tenant quota | Retry storm, noisy neighbor |

**Backpressure không thay thế bất kỳ hàng nào trong bảng.** Một publisher có thể tôn trọng request(n), nhưng nguồn đã load toàn bộ dữ liệu vào List từ trước thì heap vẫn bị chiếm.

### 12.2. collectList có thể làm hỏng streaming

~~~java
// Nguy hiểm với kết quả không có giới hạn:
Mono<java.util.List<Course>> all =
    reactiveStore.findAll().collectList();
~~~

**collectList** giữ các items trong bộ nhớ tới lúc source hoàn tất. Nếu 5 triệu documents hoặc một stream không bao giờ hoàn tất, đây có thể là memory hazard/hang dù source native reactive. Khi UI cần 20 items, hãy đặt giới hạn ở **query/database** và API; không dùng collectList để thay cho pagination.

~~~java
// Ví dụ an toàn hơn khi source đã giới hạn bởi query:
Mono<java.util.List<Course>> page =
    reactiveStore.findPublishedPage(tenantId, 50)
        .collectList();
~~~

Method **findPublishedPage** là abstraction minh họa và **phải thật sự dùng server-side limit/cursor paging**. Chỉ gọi **take(50)** trên một nguồn đã eager-fetch hàng triệu items có thể không giúp giảm chi phí tại DB.

### 12.3. limitRate là công cụ điều tiết demand, không phải LIMIT trong query

~~~java
Flux<Course> courses =
    reactiveStore.findAll()
        .limitRate(32);
~~~

**limitRate** điều chỉnh cách downstream demand được request upstream theo semantics Reactor; nó **không phải server-side LIMIT 32** và không giảm tổng số rows kết quả nếu subscriber tiêu thụ hết. Nếu source fetch theo batches lớn, network/driver vẫn có thể prefetch nhiều hơn kích thước request từ downstream tùy implementation.

### 12.4. onBackpressureBuffer có thể chỉ chuyển nghẽn sang heap

~~~java
Flux<Event> events = fastEventSource
    .onBackpressureBuffer(100);
~~~

Đây là buffer bounded về số lượng item ở operator tương ứng, không bảo đảm cả pipeline có tối đa 100 items đang tồn tại. Khi nguồn phát quá nhanh, buffer có thể overflow theo semantics operator/version. Nếu dùng buffer không giới hạn, hệ thống có thể tăng memory liên tục. Chọn overflow policy rõ: drop hợp lệ hay không, error, backpressure upstream, hoặc rate limit ở nguồn.

**Không drop sự kiện ghi tiền, thay đổi quyền hoặc dữ liệu cần xử lý đầy đủ** chỉ để tránh backpressure. Với nghiệp vụ này, dùng broker/queue có retention, checkpoint, retry và cơ chế phục hồi.

## 13. flatMap concurrency, thứ tự và mức tải

Một API nhận 500 course IDs rồi cần đọc thêm metadata từng course. Nếu dùng **flatMap** tự do trên một nguồn lớn, nhiều requests có thể in-flight cùng lúc. Reactor flatMap có overload **concurrency** giúp đặt trần:

~~~java
Flux<Course> loadCourses(
        Flux<String> ids, ReactiveCourseStore store) {
    return ids.flatMap(
        id -> store.find("org-42", id),
        8
    );
}
~~~

**8** là concurrency limit tại operator này, không tự là global limit qua tất cả HTTP requests. Nếu 100 request cùng mở flatMap 8, database có thể thấy tới hàng trăm operations đồng thời (tùy các yếu tố khác). Cần kiểm soát thêm ở service, driver pool, rate limiter hoặc tenant quotas.

### 13.1. flatMap có thể đổi thứ tự kết quả

~~~java
Flux<Course> unordered = ids.flatMap(
    id -> reactiveStore.find(tenantId, id),
    8
);
~~~

Các query trả về theo thời gian khác nhau; kết quả có thể không giữ thứ tự IDs ban đầu. Nếu cần thứ tự đó:

~~~java
Flux<Course> ordered = ids.concatMap(
    id -> reactiveStore.find(tenantId, id)
);
~~~

**concatMap** xử lý các publisher con theo thứ tự và thường không cho nhiều inner publishers tiến triển đồng thời như flatMap; giảm fan-out nhưng có thể tăng latency. Khi muốn có concurrency mà vẫn giữ thứ tự output, cân nhắc **flatMapSequential** với giới hạn rõ và đo memory/latency.

### 13.2. Prefetch khác concurrency

Reactor operators có thể prefetch upstream/inner streams theo chiến lược riêng. Concurrency giới hạn số inner publishers đang được phối hợp; prefetch ảnh hưởng demand/buffer. Đừng mặc định **flatMap(..., 8)** có nghĩa toàn pipeline chỉ giữ đúng 8 items trong memory. Kiểm tra overload/version và đo heap khi items có payload lớn.

### 13.3. Khi nào nên batch thay vì N lần query?

Trước khi tối ưu flatMap, đặt câu hỏi có thể:

- Query MongoDB với **IN** list bounded thay vì 100 Get/Find calls?
- Redis **MGET** hoặc pipelining theo contract phù hợp?
- Cassandra thiết kế bảng theo access pattern để Query một partition, thay vì fan-out tùy ý?
- DynamoDB **BatchGetItem** với unprocessed keys/retry thay vì GetItem từng ID?
- Neo4j dùng **UNWIND $ids** cho nhiều lookup trong một query có giới hạn?

Batch cũng có giới hạn kích thước, số item và chi phí; không tạo batch vô hạn. Một API reactive không chữa thiết kế truy vấn N+1 kém hiệu quả.

## 14. Cancellation: không phải lệnh hủy tuyệt đối ở database

Khi HTTP client đóng kết nối, một subscription có thể được **cancel**. Nhưng kết quả cancellation phụ thuộc từng lớp:

~~~text
HTTP client disconnect
   -> WebFlux downstream cancel
   -> Reactor subscription cancel
   -> driver publisher/future cancellation (nếu hỗ trợ)
   -> network command đang chạy?
   -> database server query đã được gửi?
~~~

Một thao tác có thể đã commit/write trước khi cancellation tới. Một future đã hoàn tất có thể không còn gì để hủy. Một blocking thread chạy method không phản ứng interruption vẫn tiếp tục cho tới khi I/O timeout. Vì vậy:

- **Cancel không phải rollback transaction**.
- **Cancel không bảo đảm query đã dừng chạy trên DB**.
- **Cancel không chứng minh write không xảy ra**.
- **Cancel không thay server-side time limit/deadline**.
- Driver/resource cleanup cần được kiểm tra theo version và kiểu API.

### 14.1. Timeout giới hạn thời gian đợi tín hiệu, không chắc chặn được work nguồn

~~~java
Mono<Course> timed =
    reactiveStore.find(tenantId, id)
        .timeout(java.time.Duration.ofSeconds(2));
~~~

**timeout** tạo lỗi nếu nguồn không phát tín hiệu kịp theo semantics operator và có thể cancel upstream. Nhưng database có thể vẫn đang chạy. Nếu điều kiện nghiệp vụ đòi query không chiếm tài nguyên quá 2 giây, cần kết hợp **driver request timeout**, **server execution timeout** khi hỗ trợ, connection deadlines và API deadline tổng.

### 14.2. Timeout trên blocking wrapper

~~~java
Mono<Course> timedBlocking =
    Mono.fromCallable(() -> blockingStore.find(id))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(java.time.Duration.ofSeconds(2));
~~~

Downstream có thể nhận timeout sau 2 giây, nhưng worker có thể vẫn đang chờ driver I/O nếu nó không hỗ trợ hủy/interruption hiệu quả. Lúc đó có nguy cơ **worker pool bị lấp bởi những task quá hạn**. Bản thân timeout của Reactor không thay thế timeout của MongoDB synchronous driver.

### 14.3. doFinally để quan sát completion, error và cancellation

~~~java
Flux<Course> monitored = reactiveStore.findPublished(tenantId)
    .doFinally(signalType -> {
        metrics.recordTermination(signalType.toString());
    });
~~~

**metrics** là abstraction do ứng dụng định nghĩa. **doFinally** có thể nhìn thấy tín hiệu kết thúc như complete, error hoặc cancel theo Reactor; đây là điểm phù hợp ghi nhận metrics hoặc cleanup callback nhẹ, **không nên chứa lệnh đóng session chặn lâu** nếu callback đang ở event loop.

### 14.4. usingWhen cho tài nguyên bất đồng bộ

Khi tài nguyên như async session/transaction cần close/rollback bất đồng bộ, Reactor có **usingWhen** để phối hợp acquisition, usage và cleanup theo complete/error/cancel:

~~~java
// Pseudocode: sessionApi.open/close/rollback đều trả Publisher.
Flux<Row> rows = Flux.usingWhen(
    sessionApi.open(),
    session -> sessionApi.query(session, tenantId),
    session -> sessionApi.close(session),
    (session, err) -> sessionApi.rollbackAndClose(session),
    session -> sessionApi.close(session)
);
~~~

Đây là **pseudocode**, các kiểu **sessionApi/Row** không phải API chung của mọi driver. Nếu session.close thực sự blocking, phải chuyển cleanup sang boundedElastic hoặc dùng driver API khác; chỉ bọc trong Mono/Flux không làm thao tác close trở thành non-blocking. Kiểm tra rollback semantics và read-only/write scope theo database.

## 15. Retry trong reactive pipeline có thể khuếch đại tải

Một lỗi transient có thể được retry, nhưng một operator **retry** không tự biết lệnh có idempotent không:

~~~java
Mono<Course> read = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, java.time.Duration.ofMillis(100))
    );
~~~

Ví dụ này retry khi có lỗi theo Retry policy, nhưng **chưa phân loại lỗi**. Không áp nguyên xi cho ghi tiền hay cập nhật counter. Production cần lọc rõ loại exception:

~~~java
Mono<Course> read = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry
            .backoff(2, java.time.Duration.ofMillis(100))
            .filter(this::isTransientReadFailure)
    );
~~~

**isTransientReadFailure** là method nghiệp vụ do adapter triển khai, phải hiểu exception codes của driver thực tế. Không retry lỗi validation, syntax, unauthorized hoặc business conflict.

### 15.1. Cold Publisher và side effects khi retry

Nhiều Publishers là **cold**: mỗi subscription mới có thể kích hoạt một lần I/O mới. Retry thường tạo subscription lại. Vì thế:

~~~java
// Không nên dùng cho operation không idempotent nếu không có dedup.
Mono<Void> charge = billingAdapter.charge(orderId, amount)
    .retry(3);
~~~

Một attempt đã commit nhưng response timeout có thể làm lần retry charge thêm. Với DynamoDB, MongoDB, Cassandra hoặc Neo4j, cần **operationId ổn định, business key/condition, transaction/consistency phù hợp và đối soát unknown outcome**, không tin Mono retry tự bảo vệ duplicate effects.

### 15.2. hot vs cold và cache()

~~~java
Mono<Course> source = reactiveStore.find(tenantId, id);
Mono<Course> shared = source.cache();
~~~

**cache()** có thể lưu terminal signal/value và chia sẻ cho nhiều subscribers theo Reactor semantics; nó cũng có thể giữ dữ liệu stale hoặc error lâu hơn mong muốn. Không dùng cache() vô hạn cho dữ liệu chứa permission hoặc giá thay đổi thường xuyên. Nếu cần cache, thiết kế TTL, invalidation, tenant scope và memory bounds.

Ngược lại, gọi **source.subscribe()** thủ công bên trong một service method rồi trả Mono khác có thể làm tác vụ chạy độc lập với HTTP lifecycle và cancellation. Ưu tiên **trả Publisher để framework subscribe** và compose toàn bộ công việc trong chuỗi.

## 16. Reactive transaction và ThreadLocal không tự tương thích

Trong imperative code, transaction hoặc security context có thể gắn với **ThreadLocal**. Trong reactive pipeline, execution có thể đổi thread qua publishOn/subscribeOn, callbacks từ driver và scheduler khác nhau. **Không thể giả định một transaction/thread-bound context tự đi theo mọi operators**.

### 16.1. Spring reactive transactions

Khi dùng Spring reactive transaction infrastructure với driver hỗ trợ, transaction context thường được quản lý qua **Reactor Context** thay vì đơn thuần một ThreadLocal; người viết code cần compose các operations trong scope reactive transaction.

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

public Mono<OrderResult> transfer(
        ReactiveStore store,
        TransactionalOperator operator,
        String tenantId, String fromId, String toId) {
    return operator.transactional(
        store.debit(tenantId, fromId)
            .then(store.credit(tenantId, toId))
            .thenReturn(new OrderResult("OK"))
    );
}
~~~

Đây là **ví dụ ứng dụng mô hình transaction**, không phải một transaction triển khai được trên mọi NoSQL store. **ReactiveStore** và **OrderResult** là abstraction dự án. MongoDB transaction nhiều document, Redis MULTI/EXEC, Cassandra lightweight transaction, Neo4j transactions và DynamoDB TransactWriteItems có phạm vi/giới hạn khác nhau. Không thể gói debit ở MongoDB và credit ở Cassandra bằng một TransactionalOperator rồi khẳng định atomicity liên database.

### 16.2. Blocking trong callback transaction vẫn chặn

~~~java
return operator.transactional(
    reactiveStore.find(tenantId, id)
        .map(course -> {
            legacyAuditClient.writeSync(course.id()); // blocking
            return course;
        })
);
~~~

**TransactionalOperator** không tự chuyển **legacyAuditClient.writeSync** thành non-blocking và không biến hệ audit ngoài DB thành một phần của transaction. Tách side effect ra một flow/outbox được thiết kế idempotent, hoặc nếu bắt buộc gọi blocking thì cô lập, giới hạn và công bố semantics rõ.

### 16.3. Reactor Context không phải security authorization

~~~java
Mono<String> trace = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("traceId", "unknown"))
);

Mono<String> traced = trace.contextWrite(
    reactor.util.context.Context.of("traceId", "trace-123")
);
~~~

**Reactor Context** giúp truyền metadata theo subscription. Tuy vậy, một **tenantId string trong Context** không tự chứng minh user được phép truy cập tenant đó. Context phải được thiết lập bởi security infrastructure đã xác thực và cần kiểm tra quyền trước DB request. Khi chuyển sang CompletableFuture, callback ngoài Reactor hoặc một scheduler tự tạo, context propagation có thể cần cầu nối riêng; không dựa vào ThreadLocal/MDC một cách ngầm định.

### 16.4. Cancellation và transaction

Nếu downstream cancel trước khi transaction hoàn tất, framework/driver cần thực hiện rollback/cleanup theo semantics thực tế. Nhưng khi client nhận timeout, không nên kết luận chắc chắn database chưa commit. Với write không idempotent, thiết kế read-back/reconciliation theo operationId. Không đưa side effects (gửi mail, thanh toán hệ khác) vào transaction callback có thể retry.

## 17. Một API end-to-end: kết hợp MongoDB và Redis không chặn event loop

Giả sử catalogue có **MongoDB là source-of-truth**, **Redis làm cache**, và một **WebFlux controller** trả về **Mono&lt;CourseView&gt;**. Luồng hợp lý:

~~~mermaid
flowchart TD
    A["GET /tenants/{tenant}/courses/{id}"] --> B["Authentication + authorization"]
    B --> C["Validate tenantId/courseId"]
    C --> D["Lettuce async/reactive GET tenant-scoped key"]
    D --> E{"Cache hit?"}
    E -- "Có" --> F["Deserialize nhỏ, map DTO"]
    E -- "Không" --> G["Mongo reactive find by tenant + courseId"]
    G --> H["Cache put async có giới hạn / TTL"]
    H --> F
    F --> I["Mono<CourseView> tới WebFlux"]
    D -- "Redis lỗi" --> J["Circuit breaker + controlled fallback"]
    J --> G
~~~

**Hai điểm đặc biệt:**

1. Các API **Redis/Mongo thật sự async/reactive** giúp tránh giữ event loop chờ socket, nhưng deserialize/map và authorization code vẫn có thể ngốn CPU hoặc chặn nếu developer đưa I/O khác vào.
2. Redis outage làm nhiều request miss/fallback cùng lúc có thể gây **cache stampede** lên MongoDB. Cần giới hạn concurrency, deadline và circuit breaker; không dùng **onErrorResume** vô điều kiện cho mọi lỗi rồi gửi hàng nghìn requests tới DB.

### 17.1. Phác thảo service composition

~~~java
import reactor.core.publisher.Mono;

public final class CourseReadService {
    private final CourseCache cache;
    private final CourseRepository repository;

    public CourseReadService(
            CourseCache cache, CourseRepository repository) {
        this.cache = cache;
        this.repository = repository;
    }

    public Mono<CourseView> find(
            String authorizedTenantId, String courseId) {

        String cacheKey = "course:"
            + authorizedTenantId + ":" + courseId;

        Mono<CourseView> source = Mono.defer(() ->
            repository.find(authorizedTenantId, courseId)
                .map(CourseView::from)
                .flatMap(view ->
                    cache.put(cacheKey, view)
                        .onErrorResume(
                            CacheWriteException.class,
                            err -> Mono.empty())
                        .thenReturn(view)
                )
        );

        return cache.get(cacheKey)
            .switchIfEmpty(source)
            .onErrorResume(
                CacheReadException.class,
                err -> source
            );
    }
}
~~~

Đây là **application skeleton**, các interface **CourseCache, CourseRepository, CourseView** và exception classes là domain abstractions chưa được định nghĩa ở đây. **cache.get/put** phải là Publisher thực sự bất đồng bộ, repository phải dùng reactive MongoDB driver. **source** dùng Mono.defer để không chạy Mongo query trong lúc assembly. Logic này cố tình chỉ fallback cho lỗi đọc cache đã được phân loại; không che lỗi authentication, decoding, database hay business validation.

**Lưu ý:** thực tế onErrorResume cho cache.put phải tránh che những lỗi đáng báo động; ít nhất ghi metrics/log phù hợp. Nếu cacheKey ghép raw IDs có ký tự phân cách, phải dùng encoding không nhập nhằng và không chứa PII trực tiếp. TTL, stale values, invalidation và cache key version cần được thiết kế ở cache adapter.

### 17.2. Endpoint ở ranh giới WebFlux

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public final class CourseController {
    private final CourseReadService service;
    private final CourseAuthorizer authorizer;

    public CourseController(
            CourseReadService service,
            CourseAuthorizer authorizer) {
        this.service = service;
        this.authorizer = authorizer;
    }

    @GetMapping("/tenants/{tenant}/courses/{id}")
    public Mono<CourseView> get(
            @PathVariable String tenant,
            @PathVariable String id) {
        return authorizer.requireReadAccess(tenant)
            .then(service.find(tenant, id));
    }
}
~~~

Đây cũng là skeleton: **CourseAuthorizer.requireReadAccess** phải kiểm tra principal, tenant membership, quyền read và trả Mono phản ánh quyết định; không phải một hàm luôn hoàn thành. **service.find** chỉ tạo Publisher khi controller được gọi; cache/repository trong đó phải lazy, không gây I/O trước authorization. Dữ liệu thiếu cần được map thành HTTP 404 theo quy tắc ứng dụng, lỗi phụ thuộc không được biến thành 404.

Trong production cần thêm input validation, deadline, typed error mapping, trace context, rate limit, metrics và cấu hình service client lifecycle. Không đồng nhất WebFlux với việc mọi middleware, logging filter và security adapter đều non-blocking; phải review chúng.

### 17.3. Khi nào chọn synchronous architecture thay vì pipeline reactive?

Nếu hầu hết libraries (JDBC, SDK cũ, file system) đều synchronous và throughput hiện tại vừa phải, **Spring MVC + synchronous clients + bounded worker/virtual threads** có thể dễ bảo trì hơn nhiều lớp reactive facade và scheduler shifts. Khi muốn dùng WebFlux để xử lý nhiều I/O-bound requests, cần đầu tư **native async clients**, kiểm soát toàn chuỗi và đào tạo nhóm.

Một quyết định kỹ thuật có trách nhiệm phải dựa vào **số requests đồng thời, loại I/O, latency, DB capacity, heap, thread utilization, độ phức tạp nghiệp vụ và khả năng debug**, không dựa vào tên framework.

## 18. Quan sát: chứng minh thao tác nào đang blocking

### 18.1. Dấu hiệu trên production

| Tín hiệu | Có thể cho biết |
| --- | --- |
| Event-loop p95 task delay tăng | Có callback giữ event loop lâu, hoặc CPU contention |
| Thread dump cho thấy reactor-http-nio tại synchronous driver | Có khả năng blocking I/O trên event loop |
| boundedElastic active tasks/queue tăng | Quá nhiều blocking wrappers hoặc downstream chậm |
| Connection pool wait tăng | Driver/DB pool là nút thắt |
| MongoDB/Cassandra query p99 tăng | Query/index/hot partition/cluster overload |
| Retry attempts tăng cùng timeout | Retry storm hoặc lỗi hạ tầng |
| In-flight subscriptions nhiều | Chưa giới hạn fan-out, slow downstream |
| Heap tăng theo số records | collectList/buffer/prefetch không bounded |
| Cancellation tăng nhưng DB ops vẫn cao | Work nguồn không bị hủy tương ứng |
| Response 5xx/429 tăng | Quá tải, queue exhaustion, rate limit |
| Nhiều sessions/cursors còn mở | Resource cleanup/lifecycle bug |

**Không dùng mỗi số lượng threads để kết luận tốt/xấu.** Native async có thể cần ít threads nhưng thêm queue/network/DB time, trong khi synchronous với pool hợp lý có thể đạt SLA. Cần đo **throughput, latency p50/p95/p99, CPU, heap, in-flight, queue depth, resource leaks và lỗi** cùng lúc.

### 18.2. Java Flight Recorder, thread dumps và tracing

JFR/async-profiler/thread dump có thể giúp xem CPU hotspots, lock contention, stack khi chờ I/O và callback chạy trên thread nào. Đối với Reactor/Netty, trace các đoạn:

~~~text
HTTP incoming
  -> authorize
  -> cache GET
  -> Mongo find
  -> deserialize/map
  -> response encode
~~~

Gắn trace ID vào metrics/logs có kiểm soát và đo duration từng giai đoạn. **Đừng log toàn bộ Mongo query parameters, Redis values, session tokens, tenant secrets** hoặc payload nhạy cảm để debug reactive scheduling. Truyền tracing context qua Reactor Context và connector adapters một cách đúng đắn; ThreadLocal MDC không tự được bảo đảm xuyên scheduler shifts.

### 18.3. BlockHound và các công cụ phát hiện blocking

**BlockHound** có thể instrument và phát hiện một số thao tác blocking trên threads được đánh dấu non-blocking trong môi trường Reactor. Đây là công cụ **hữu ích trong test/dev**, không phải bằng chứng mọi thao tác blocking đều bị phát hiện:

- Có yêu cầu tương thích Java/JVM instrumentation, thư viện và phiên bản BlockHound.
- Có thể có false positives hoặc những thao tác blocking không được nhận diện.
- Nếu blocking xảy ra trên boundedElastic, công cụ có thể không coi đó là lỗi; pool vẫn có thể saturation.
- Không tự cài instrument vào production mà chưa đánh giá overhead/compatibility.

Một bản test minh họa có thể gọi **BlockHound.install()** ở test bootstrap rồi cố tình đặt **Thread.sleep** trong callback chạy trên Reactor parallel event-like worker; mong đợi test phát hiện. Nhưng phải kiểm chứng cài đặt đúng với JDK và Reactor version của dự án. Điều quan trọng hơn là **review API và đo runtime behavior**.

### 18.4. Thử nghiệm tải với hai implementation

Tạo hai endpoints cùng query và data shape:

~~~text
A. WebFlux -> Mono.just(syncMongo.find(...))
B. WebFlux -> ReactiveMongoDriver.find(...)
C. WebFlux -> Mono.fromCallable(syncMongo.find(...))
              .subscribeOn(boundedElastic())
~~~

Đo ở nhiều mức concurrency, sử dụng cùng MongoDB backend/dataset/index/query, chia giai đoạn warm-up và tránh cache bias. Kết quả dự kiến về mặt kiến trúc:

- **A** có nguy cơ giữ event-loop threads khi sync call xảy ra ở đó.
- **B** có thể sử dụng I/O threads hiệu quả hơn, nhưng hiệu suất còn phụ thuộc driver/DB.
- **C** tránh giữ event loop bằng worker pool nhưng có giới hạn worker/queue/pool kết nối.

Không mặc định **B luôn thắng A và C về latency tuyệt đối**: nó còn phụ thuộc số connections, chi phí scheduler/callback, serialization, CPU và workload. Cần benchmark rồi chọn.

## 19. Kiểm thử Reactor và kiểm tra lỗi phối hợp

### 19.1. StepVerifier: kiểm tra tín hiệu, không chỉ giá trị cuối

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveSignalsTest {
    @Test
    void emitsOneCourseAndCompletes() {
        Mono<String> publisher = Mono.just("course-42");
        StepVerifier.create(publisher)
            .expectNext("course-42")
            .verifyComplete();
    }

    @Test
    void propagatesErrors() {
        Mono<String> failed = Mono.error(
            new IllegalStateException("db unavailable"));

        StepVerifier.create(failed)
            .expectErrorMatches(error ->
                error instanceof IllegalStateException
                    && error.getMessage().contains("unavailable"))
            .verify();
    }
}
~~~

**reactor-test** là dependency test riêng. StepVerifier giúp kiểm tra onNext/onError/onComplete và có các công cụ liên quan đến request/cancellation. Nó **không chứng minh MongoDB driver thật non-blocking**, vì Mono.just không có I/O.

### 19.2. Kiểm tra demand theo Reactive Streams

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandTest {
    @Test
    void subscriberRequestsInBatches() {
        StepVerifier.create(Flux.range(1, 5), 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenRequest(3)
            .expectNext(3, 4, 5)
            .verifyComplete();
    }
}
~~~

Test trên minh họa demand của **Flux.range**, không chứng minh Redis/Mongo/Cassandra làm cùng số lần đọc network. Muốn kiểm chứng driver, cần instrument số query, page fetches, connection usage và cancellation bằng integration tests.

### 19.3. Virtual time cho timers

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class VirtualTimeTest {
    @Test
    void testsDelayWithoutRealWaiting() {
        StepVerifier.withVirtualTime(
                () -> Mono.delay(Duration.ofSeconds(10)))
            .thenAwait(Duration.ofSeconds(10))
            .expectNext(0L)
            .verifyComplete();
    }
}
~~~

**Virtual time** có thể làm test delay/timeout nhanh và xác định khi các operators sử dụng scheduler ảo đúng; nó **không tăng tốc I/O thật** hoặc biến synchronous DB call thành non-blocking. Dùng supplier để publisher được tạo sau khi virtual scheduler được thiết lập theo contract của StepVerifier.

### 19.4. Test blocking-wrapper chạy trên Scheduler nào

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class BlockingIsolationTest {
    @Test
    void blockingTaskIsOffloaded() {
        AtomicReference<String> name = new AtomicReference<>();

        Mono<String> result = Mono.fromCallable(() -> {
                name.set(Thread.currentThread().getName());
                return "ok";
            })
            .subscribeOn(Schedulers.boundedElastic());

        StepVerifier.create(result)
            .expectNext("ok")
            .verifyComplete();

        assertNotNull(name.get());
        assertTrue(name.get().contains("boundedElastic"));
    }
}
~~~

Test này dựa vào **tên thread trong runtime Scheduler** để minh họa, có thể cần điều chỉnh khi môi trường dùng VirtualThread-backed boundedElastic hoặc custom Scheduler. Nó chỉ chứng minh task được lên lịch khác với dòng code gọi ở cấu hình test, **không chứng minh thao tác I/O bên trong native non-blocking**, không đo throughput và không bảo đảm production event-loop safety.

### 19.5. Integration test cho driver và cancellation

Test thực tế cần:

1. Dùng MongoDB/Redis/Cassandra/Neo4j test instance hoặc môi trường thử chuyên dụng phù hợp driver version.
2. Tạo dữ liệu lớn hơn một page, gồm tenant khác, dữ liệu thiếu và item lỗi kiểu.
3. Thực hiện một **reactive find**, xác minh kết quả/tenant scope.
4. Đặt **slow downstream** hoặc request(n) nhỏ; theo dõi số page/network fetch thực tế.
5. Cancel sau vài items; đo cursor/session/connection cleanup và query còn chạy bao lâu.
6. Thử timeout của Reactor và timeout server/driver, xác minh connection pool không rò.
7. Gây throttling/transient failure; kiểm tra retry bounded và không retry business errors.
8. Tạo nhiều request đồng thời, đo queue, p95/p99 latency, heap, boundedElastic và DB pool.
9. Đảm bảo không có block()/synchronous client call trong event-loop callbacks.
10. Kiểm tra transaction/write idempotency khi response timeout hoặc client disconnect.

Những test này phải được chạy trên môi trường test được kiểm soát; **không dùng cluster production để cố tình tạo lock, timeout hoặc connection saturation**. Không tự sửa QA script hoặc cấu trúc module từ bài học này; phần QA chuyên môn do quy trình riêng thực hiện.

## 20. Bảng quyết định kiến trúc cho một service Java

Chọn cách truy cập theo yêu cầu thay vì kết luận “dùng Reactor là đủ”:

| Bối cảnh | Hướng khả thi | Điều kiện quan trọng |
| --- | --- | --- |
| Java service đồng bộ, tải vừa, driver ổn định | Synchronous MVC/imperative | Threads/pool/DB capacity và timeout rõ |
| WebFlux, cần đọc MongoDB nhiều request đồng thời | Reactive MongoDB driver / Spring Data Reactive | Toàn call chain không chứa blocking, query/index/paging đúng |
| WebFlux nhưng phải gọi SDK synchronous cũ | fromCallable + boundedElastic | Giải pháp cô lập; có queue/concurrency/deadline, kế hoạch thay thế |
| Redis cache với Lettuce | Async/reactive commands | Connection lifecycle, cache stampede, fallback |
| Cassandra theo partition key và nhiều pages | executeAsync/CompletionStage + paging adapter | Backpressure/prefetch/cancel không tự đến từ future |
| DynamoDB GetItem/Query | DynamoDbAsyncClient | NIO transport, throttling, pagination, business key |
| Neo4j traversal lớn | Reactive driver theo phiên bản | Giới hạn graph expansion, transaction, resource cleanup |
| Blocking I/O trong workload lớn trên Java hỗ trợ virtual threads | MVC/virtual threads là lựa chọn đáng benchmark | Blocking API vẫn giữ semantics; DB pool và external systems vẫn giới hạn |
| Batch export hàng triệu rows | Streaming/paging có checkpoint và bounded buffering | Không collectList toàn bộ, cancellation/partial failure rõ |

**Tính đúng dữ liệu đứng trước phong cách API.** Một query theo partition key có index tốt, có limit rõ trên synchronous driver có thể đáng tin hơn một Flux phát hàng triệu item từ truy vấn sai thiết kế. Reactive không thay mô hình dữ liệu và không sửa được hot partition.

### 20.1. Tổng ngân sách tài nguyên phải nhất quán

Ví dụ policy API:

~~~text
GET /courses?tenantId=...

authorization:  phải kiểm tra trước DB
maxPageSize:    100 documents
maxInFlight:    bounded theo service và tenant
DB deadline:    1.5 s
API deadline:   2 s
driver pool:    hữu hạn và có metrics
retry:          chỉ transient read errors, tổng attempts hữu hạn
buffer:         có trần, không collectList toàn history
cancel:         cố gắng cleanup, không tuyên bố DB đã rollback
~~~

Các con số chỉ để minh họa và phải dựa vào SLO, p95/p99 thực tế, DB throughput và môi trường triển khai. **API deadline không phải một phép bảo đảm tuyệt đối rằng query server đã dừng ngay**, nên cần cấu hình timeouts phù hợp ở nhiều tầng.

## 21. Checklist code review cho reactive data access

- Có chính xác tên **driver và package API** được dùng ở runtime?
- Lệnh I/O có thật sự async/non-blocking hay chỉ được bọc trong Mono/CompletableFuture?
- Có **Mono.just(blockingCall())**, **Future.join()** hoặc **block()** trên event loop?
- Có **map/filter/doOnNext/flatMap/onErrorResume** chứa synchronous I/O, sleep hoặc CPU nặng?
- Các synchronous SDK bắt buộc có được **defer + boundedElastic** đúng vị trí?
- Các Scheduler có được chọn đúng cho blocking I/O và CPU-bound work?
- boundedElastic, connection pool và queue có giới hạn/metrics?
- MongoDB đang dùng **com.mongodb.reactivestreams.client** hay synchronous package?
- Redis dùng đúng Lettuce async/reactive commands và không connect theo từng request?
- Cassandra executeAsync được adapter đúng, pagination/prefetch có kiểm soát?
- Neo4j transactions/cursors đóng đúng theo phiên bản driver?
- DynamoDbAsyncClient có HTTP transport/credentials/timeout cấu hình phù hợp?
- Query có tenant authorization, index, partition/graph bounds và limit?
- Có **collectList**, cache hoặc buffer không giới hạn trên stream lớn?
- flatMap có concurrency budget và thứ tự output phù hợp nghiệp vụ?
- Downstream backpressure có được hiểu đúng so với driver batch/network?
- Cancellation, timeout và error path có cleanup session/cursor/connection?
- Có tách **cache miss** khỏi **cache outage**, không biến lỗi thành 404?
- Retry có phân loại transient vs validation/business/authorization?
- Các write/retry/unknown commit outcomes có idempotency key và reconcile?
- Transaction có đúng phạm vi engine, không lẫn ThreadLocal và Reactor Context?
- Không dùng subscribe thủ công để làm tác vụ cần sống/chết cùng request?
- Có unit tests StepVerifier và integration tests đo I/O/paging/cancel/timeout?
- Có metrics event-loop latency, worker queue, DB pool wait, heap, p99?
- Có benchmark đồng bộ/async/reactive trên cùng dataset và workload?

## 22. Các hiểu lầm cần loại bỏ

**“Trả Mono nghĩa là non-blocking.”** Sai. Mono chỉ biểu diễn tín hiệu; Mono.just(syncCall()) vẫn thực thi syncCall ngay và có thể chặn.

**“Mono.defer tự biến synchronous I/O thành bất đồng bộ.”** Sai. Nó dời thời điểm tạo Publisher/thực thi lambda; nếu lambda gọi blocking method, thao tác vẫn chặn khi chạy.

**“subscribeOn(boundedElastic) làm database operation thành non-blocking I/O.”** Sai. Nó cách ly blocking lên worker thread hữu hạn, worker vẫn bị giữ trong thời gian chờ.

**“publishOn ở sau Mono.just sẽ sửa lỗi blocking trước đó.”** Sai. Blocking đã xảy ra trước khi publishOn nhận tín hiệu.

**“map tự chạy trên một thread khác.”** Sai. Callback chạy trong execution context của tín hiệu, trừ khi được chuyển rõ ràng hoặc nguồn quyết định khác.

**“parallel() luôn giúp I/O nhanh hơn.”** Sai. Chặn parallel worker có thể làm trì hoãn tác vụ CPU khác.

**“Có CompletableFuture thì socket I/O chắc chắn không chặn thread.”** Không chắc. Future có thể là kết quả của blocking work trên executor; phải xem implementation.

**“Reactive driver biến một query thiếu index thành nhanh.”** Sai. Query plan, server workload, shard/partition và network vẫn là giới hạn.

**“Backpressure giảm số item mà database đã query xuống đúng request(n).”** Không mặc định. Driver có thể fetch page/batch, có queue và work đã gửi.

**“limitRate(20) tương đương LIMIT 20 trên database.”** Sai. limitRate điều tiết demand, không phải giới hạn tổng kết quả trên server.

**“collectList là cách tiện để bảo đảm không mất item khi stream lớn.”** Sai. Nó có thể giữ toàn bộ kết quả trong heap, gây OOM/hang.

**“flatMap mặc định giữ thứ tự input.”** Sai. Kết quả inner publishers có thể đến khác thứ tự; dùng concatMap hoặc flatMapSequential nếu cần.

**“flatMap concurrency=8 nghĩa toàn service chỉ có 8 DB calls.”** Sai. Giới hạn chỉ áp tại operator/subscription tương ứng; nhiều request có thể cộng dồn.

**“Cancel subscription đồng nghĩa DB đã rollback.”** Sai. Query/write có thể đã chạy/commit, cleanup tùy driver/version.

**“timeout(2s) chắc chắn dừng MongoDB query ở server sau 2 giây.”** Sai. Timeout tín hiệu có thể cancel upstream nhưng không bảo đảm hủy work tại server.

**“retry(3) luôn an toàn vì driver reactive tự làm idempotency.”** Sai. Retry có thể lặp write không idempotent, tạo duplicate hoặc tăng counter hai lần.

**“Reactive transaction của Spring bảo đảm atomicity giữa MongoDB và Redis.”** Sai. Phạm vi transaction được engine/driver hỗ trợ, không tự trở thành distributed transaction.

**“Reactor Context có tenantId nên không cần authorization.”** Sai. Metadata không tự chứng minh quyền.

**“BlockHound không báo lỗi nghĩa là không có blocking.”** Sai. Công cụ có giới hạn, phụ thuộc thread instrumentation/runtime.

**“Nhiều thread ít hơn luôn có throughput cao hơn.”** Không đủ cơ sở. Cần đo throughput, p99, DB pool, CPU, memory và error budget.

## 23. Bài tập tình huống

**Câu 1 — Mono.just.** Một WebFlux controller gọi **Mono.just(syncMongo.find(id))**. Tác vụ chờ MongoDB diễn ra khi nào và tại sao đây không phải non-blocking?

**Câu 2 — fromCallable.** Viết lại câu 1 bằng cách dời lời gọi sang subscription và cách ly trên boundedElastic. Đã trở thành native non-blocking I/O chưa?

**Câu 3 — defer.** Code **Mono.defer(() -> Mono.just(syncMongo.find(id)))** có tránh blocking event loop không?

**Câu 4 — map callback.** Một source Mongo reactive phát document, **map(doc -> syncRedis.get(doc.key()))**. Blocking có thể xảy ra ở đâu?

**Câu 5 — subscribeOn/publishOn.** Vì sao **Mono.just(syncCall()).publishOn(boundedElastic)** không sửa được blocking?

**Câu 6 — parallel.** Nhóm chuyển synchronous database call sang **Schedulers.parallel()**. Rủi ro gì?

**Câu 7 — Reactive driver.** Hai lớp cùng tên **MongoCollection** nhưng một import từ com.mongodb.client, một từ com.mongodb.reactivestreams.client. Khác biệt nào cần kiểm tra?

**Câu 8 — Lettuce.** Một service tạo RedisClient, connect, GET synchronous rồi close cho từng request, trả Mono. Vì sao API vẫn có thể chậm/chặn?

**Câu 9 — CompletableFuture.** Một method có tên getAsync trả CompletableFuture nhưng bên trong gọi JDBC sync trên executor. Có phải non-blocking I/O thật không?

**Câu 10 — Cassandra.** Dùng executeAsync lấy AsyncResultSet. Có thể tự kết luận mọi rows của query đã được streaming với backpressure không?

**Câu 11 — Cassandra paging.** Driver trả trang đầu 100 rows nhưng downstream chỉ request(1). Bao nhiêu data đã có thể được fetch trước?

**Câu 12 — collectList.** API đọc 5 triệu course documents rồi collectList. Những rủi ro nào dù Mongo driver reactive?

**Câu 13 — limitRate.** Đặt limitRate(10) trên Flux trả cả bảng. Nó có tự biến query thành server LIMIT 10 không?

**Câu 14 — fan-out.** flatMap(id -> asyncGet(id), 8) được chạy trong 200 HTTP requests cùng lúc. Tổng in-flight requests có bị chặn ở 8 không?

**Câu 15 — order.** Người dùng nhập IDs A,B,C và muốn trả theo đúng thứ tự đó. Nên dùng flatMap hay concatMap? Đánh đổi?

**Câu 16 — cancel.** Client đóng HTTP connection khi một PutItem đang chạy. Có chắc PutItem không commit không?

**Câu 17 — timeout.** Reactor timeout 2 giây nhưng synchronous driver không có socket timeout và không phản ứng interruption. Worker có thể ra sao?

**Câu 18 — Retry write.** A POST dùng retry(3) trên một thao tác tăng số dư. Sau timeout lần đầu, kết quả bị tăng hai lần. Thiết kế nào cần thêm?

**Câu 19 — Cache outage.** Redis lỗi, onErrorResume gọi Mongo cho mọi request và DB overload. Cần kiểm soát gì?

**Câu 20 — Transaction.** Một reactive pipeline ghi Neo4j và MongoDB bên trong cùng một Java method, rồi nói rằng đã có ACID transaction liên database. Đúng không?

**Câu 21 — ThreadLocal.** Request đổi thread sau publishOn; code tìm tenantId bằng ThreadLocal cũ và nhận null. Cần làm gì?

**Câu 22 — Reactor Context.** Một client HTTP gửi tenantId tùy ý và ứng dụng đưa nó vào Context. Đã đủ quyền chưa?

**Câu 23 — StepVerifier.** Test Mono.just("ok") hoàn thành nhanh. Có đủ bằng chứng database access non-blocking không?

**Câu 24 — BlockHound.** BlockHound không cảnh báo trong test. Có thể kết luận không có synchronous I/O không?

**Câu 25 — Driver selection.** Tại sao DynamoDbAsyncClient.getItem có semantics khác với Mono.fromCallable(() -> DynamoDbClient.getItem(...))?

**Câu 26 — Performance.** Một WebFlux endpoint có p99 cao; thread dump thấy event loop rảnh nhưng MongoDB query p99 chậm. Nên kiểm tra gì thay vì tăng Scheduler workers?

**Câu 27 — Cursor cleanup.** Một Flux đọc hàng trăm nghìn rows bị cancel ở row 50; vì sao phải kiểm tra driver cursor/session cleanup?

**Câu 28 — Streaming vs paging.** Một Elasticsearch async client trả toàn bộ 50.000 hits vào List rồi Flux.fromIterable(list). Có phải đã tiết kiệm bộ nhớ nhờ Flux?

### Gợi ý trả lời

1. **syncMongo.find** chạy ngay khi tạo Mono; caller có thể bị giữ trong lúc chờ I/O, thường gây nguy cơ cho event loop.
2. Dùng **Mono.fromCallable(() -> syncMongo.find(id)).subscribeOn(Schedulers.boundedElastic())**. Đây là offloading blocking I/O, không phải non-blocking socket I/O thật.
3. Không. Defer chỉ làm lambda chạy lúc subscription; syncMongo.find vẫn chặn thread thực thi lambda nếu không cách ly.
4. Trong callback **map** nhận document; nếu chạy trên driver/event-loop thread, synchronous Redis GET có thể làm nghẽn.
5. Vì **syncCall()** đã chạy trước khi Mono.just nhận giá trị, publishOn chỉ chuyển tín hiệu về sau.
6. **parallel** hướng tới CPU tasks; blocking DB call chiếm worker CPU khiến các toán tử khác bị chậm.
7. Synchronous MongoCollection trả kết quả/cursor theo blocking API; reactive MongoCollection trả Publisher, có semantics demand/cancel khác; cần xác minh package/runtime.
8. Kết nối/DNS/TLS và synchronous GET/close có thể block, tạo nhiều connections và tốn round trips; quản lý client/connection lifecycle và dùng async/reactive commands nếu cần.
9. Không chắc. Có thể chỉ dùng executor để chạy JDBC blocking; Future biểu diễn kết quả về sau chứ không bảo đảm non-blocking I/O.
10. Không. executeAsync có thể trả một page; paging adapter và demand/cancel phải thiết kế thêm.
11. Có thể đã fetch cả page theo page size/driver buffering dù downstream chỉ request một row; đo thực tế và dùng bounded paging.
12. **collectList** giữ mọi item trong heap, có thể OOM, GC pressure và tăng latency; dùng query/page limit, streaming bounded job.
13. Không. limitRate thay request pattern upstream, không phải SQL/NoSQL server LIMIT.
14. Không. Concurrency=8 áp từng subscription/operator, nhiều requests có thể nhân lên; cần global/tenant rate limiter và pool budgets.
15. **concatMap** giữ thứ tự, thường giảm parallelism; **flatMapSequential** có thể kết hợp concurrency với output order theo semantics Reactor.
16. Không. Cancellation không xác nhận rollback; write có thể đã commit, cần read-back và idempotency/operationId.
17. Downstream có thể nhận timeout trong khi worker còn kẹt chờ driver, làm đầy boundedElastic queue/pool; cần driver/socket/server deadline.
18. Dùng operationId/dedup/conditional version hoặc transaction phù hợp, đối soát unknown commit outcome; không retry vô điều kiện.
19. Circuit breaker, bounded fallback concurrency, cache stampede prevention, rate limits, error classification và metrics.
20. Không. Mỗi datastore có transaction scope riêng; cần saga/outbox/reconciliation cho cross-system workflow.
21. Dùng reactive Context hoặc security context propagation đúng theo framework, không dựa ngầm vào ThreadLocal khi đổi scheduler.
22. Chưa. Context mang metadata; cần authentication và authorization thực trước khi đặt tenantId đã được phép.
23. Không. Test chỉ xác nhận Reactor signals của source in-memory; cần integration test với driver, thread observation, paging/timeout/load.
24. Không. BlockHound có phạm vi instrument/compatibility giới hạn, không phát hiện mọi blocking hoặc resource bottleneck.
25. AsyncClient dùng asynchronous transport/CompletionStage theo client; fromCallable wrapper vẫn giữ worker thread trong synchronous GetItem. Cả hai vẫn chịu DynamoDB capacity/throttling.
26. Kiểm tra query plan/index/partition, MongoDB server load, connection pool wait, batch size, network/timeout và concurrency; scheduler rảnh không sửa DB chậm.
27. Cancel upstream có thể cần kill cursor/close session; nếu không resource có thể tồn tại tới timeout. Kiểm tra đúng driver/version và sự kiện cancel/error/complete.
28. Không. List đã giữ 50.000 hits trước khi Flux phát item; async transport không thay đổi memory footprint. Dùng server-side pagination/search_after và bounded page processing.

## Ghi nhớ

**Một API trả Mono, Flux hoặc CompletableFuture không tự biến I/O bên trong thành non-blocking.** Hãy xem **driver và toàn bộ call chain**: tạo Publisher có lazy không, synchronous SDK có chặn trên event loop không, callbacks có chờ file/DB/network không và Scheduler nào đang thực thi. **Mono.fromCallable + boundedElastic** là cách cô lập tác vụ chặn khi chưa thể thay driver; **native async/reactive driver** mới là hướng loại bỏ việc giữ một worker chỉ để đợi network theo implementation tương ứng. Cả hai đều cần **server-side limits, query/index đúng, connection pool, concurrency, backpressure, timeout, cancellation, idempotency và resource cleanup**. Đánh giá bằng **integration tests, thread dumps, BlockHound trong điều kiện tương thích, StepVerifier, metrics và load benchmark**, không dựa vào tên framework hay số lượng threads.
