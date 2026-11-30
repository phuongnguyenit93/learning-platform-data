# Tránh chặn luồng sự kiện bằng lời gọi lưu trữ đồng bộ

Một dịch vụ Java dùng Spring WebFlux tiếp nhận hàng trăm request tìm khóa học mỗi giây. Controller trả **Mono<CourseView>**, vì vậy nhóm kỹ thuật cho rằng endpoint đã là *non-blocking*. Nhưng service bên dưới gọi **MongoDB synchronous Java Driver** để tải bản ghi, rồi chờ database 250 ms. Khi số kết nối tăng, những luồng xử lý sự kiện (event-loop threads) phải đợi I/O thay vì tiếp tục phục vụ các request khác. Độ trễ của cả hệ thống tăng dù CPU có thể chưa đạt 100%.

**Nguyên tắc cốt lõi: Một API reactive không tự biến lời gọi lưu trữ đồng bộ thành non-blocking.** Để không chặn event loop, cần kiểm tra đường thực thi từ HTTP controller qua repository, driver, connection pool, codec, logging, transaction tới storage server. Khi vẫn phải dùng client đồng bộ, hãy cách ly nó sang một scheduler có giới hạn, không gọi trực tiếp trên event loop. Khi có native async/reactive driver phù hợp, ưu tiên sử dụng đúng API đó và vẫn quản lý concurrency, backpressure, timeout và hủy.

Bài thuộc chương **Bất đồng bộ và phản ứng** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**: khảo sát cách Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trọng tâm ở đây không phải đổi tên method cho “reactive”, mà là **loại bỏ hoặc khoanh vùng blocking I/O ở đường xử lý sự kiện** và thiết kế tài nguyên có giới hạn khi truy cập storage.

Sau khi học, bạn có thể:

- Nhận diện một lời gọi **storage blocking** ngay cả khi nó nằm trong **Mono**, **Flux** hoặc **CompletableFuture**.
- Đọc được sơ đồ thread execution của Reactor Netty, **subscribeOn** và **publishOn**.
- Sửa các mẫu sai như **Mono.just(syncFind())**, **map(x -> syncGet(x))**, **Future.join()** và **block()** trong WebFlux pipeline.
- Khoanh vùng SDK đồng bộ bằng **Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())** mà không nhầm đây là non-blocking I/O thực sự.
- Chọn đúng Java reactive/async driver cho MongoDB, Redis, Cassandra, Neo4j và một số kho NoSQL khác.
- Giới hạn số lời gọi đồng thời, batch/page size, queue, pool, timeout và retry để tránh chuyển nghẽn từ event loop sang database.
- Kiểm chứng bằng **StepVerifier**, integration tests, BlockHound (khi tương thích), thread dumps, tracing và metrics.

## 1. Luồng sự kiện là tài nguyên phải được giữ thông thoáng

Trong cấu hình phổ biến của **Spring WebFlux trên Reactor Netty**, một nhóm nhỏ **event-loop threads** xử lý các sự kiện mạng của nhiều kết nối. Khi socket chưa có dữ liệu, hệ thống có thể chuyển sang xử lý sự kiện của kết nối khác thay vì chờ đồng bộ trên cùng thread.

~~~text
Không bị chặn:
  event loop A
    -> HTTP request R1
    -> khởi động async DB read
    -> HTTP request R2
    -> network callback R3
    -> DB result R1 sẵn sàng
    -> tiếp tục R1

Bị chặn:
  event loop A
    -> HTTP request R1
    -> synchronous DB read, chờ 250 ms
       (không xử lý callback khác trong thời gian chờ)
    -> R1 có kết quả
    -> mới xử lý R2, R3
~~~

Số event-loop threads hữu hạn, nên việc một callback chờ lâu có thể làm nhiều kết nối bị ảnh hưởng. **Thời gian chờ database không biến mất khi chuyển sang async**: sự khác biệt là caller thread có phải bị giữ trong khoảng chờ đó hay không.

### 1.1. Vì sao chỉ nhìn CPU utilization dễ sai?

Một process đang chờ network có thể có **CPU còn rảnh nhưng p99 latency rất cao**. Thread bị block không cần dùng nhiều CPU trong lúc đợi. Cần quan sát đồng thời:

| Dấu hiệu | Giải thích có thể |
| --- | --- |
| Netty event-loop lag tăng | Callback blocking hoặc CPU work quá dài trên loop |
| Thread dump cho thấy event loop trong synchronous driver | Lệnh storage đồng bộ chạy sai thread |
| CPU tổng thấp, response p99 cao | I/O wait, pool queue, lock wait hoặc DB latency |
| boundedElastic queue tăng | Blocking đã được chuyển ra worker nhưng vượt capacity |
| Connection pool wait tăng | Pool hoặc DB xử lý không đủ nhanh |
| Database query p99 tăng | Query/index/hot partition/cluster load |

**Không phải mọi WebFlux deployment đều dùng Netty**. Nếu dùng server khác, tên thread/scheduler và công cụ đo có thể khác; nhưng nguyên tắc không giữ threads xử lý I/O trong lúc chờ storage vẫn áp dụng.

### 1.2. “Event loop bị nghẽn” không đồng nghĩa “database có lỗi”

Nếu synchronous query mất 100 ms đúng theo SLA của database, nó vẫn có thể gây hại khi được chạy **trực tiếp trên event loop**. Ngược lại, một query 10 giây trên reactive driver không giữ event-loop thread chờ socket, nhưng người dùng vẫn nhận phản hồi chậm và database vẫn bị chiếm tài nguyên. Phải giải quyết cả **thread scheduling** lẫn **query performance/giới hạn tải**.

## 2. Phân biệt blocking, asynchronous và reactive

| Thuật ngữ | Điều nó nói đến | Điều nó **không** bảo đảm |
| --- | --- | --- |
| **Blocking I/O** | Thread thực hiện lời gọi phải đợi I/O hoặc tài nguyên | Thao tác chắc chắn sai nếu nằm trên worker phù hợp |
| **Non-blocking I/O** | Không giữ caller thread chỉ để chờ socket sẵn sàng, theo implementation | Query chạy nhanh, callback không tốn CPU |
| **Asynchronous** | Kết quả về sau dưới callback/future/signal | Implementation không dùng worker blocking |
| **Reactive** | Phối hợp Publisher/Subscriber, operators, error/completion và demand | Mọi thư viện được gọi bên trong đều non-blocking |
| **Backpressure** | Downstream điều tiết số onNext được yêu cầu | Database chưa gửi request hoặc chưa fetch page |
| **Offloading** | Chuyển một tác vụ blocking sang pool riêng | Biến nó thành network I/O không chặn |
| **Parallel processing** | Nhiều tác vụ CPU chạy đồng thời | Phù hợp với I/O blocking |

Ví dụ:

~~~java
// Đồng bộ: caller chờ kết quả.
Course course = syncStore.findById(id);

// Bất đồng bộ ở API surface: phải xem implementation của future.
CompletableFuture<Course> future = asyncStore.findById(id);

// Reactive signal: phải xem Publisher và callbacks có blocking không.
Mono<Course> publisher = reactiveStore.findById(id);
~~~

Không thể khẳng định dòng thứ hai hoặc thứ ba thực sự dùng non-blocking network I/O chỉ từ **kiểu trả về**. Một **CompletableFuture** có thể được hoàn thành từ tác vụ đồng bộ chạy trên executor. Một **Mono** có thể chứa JDBC hoặc synchronous MongoDB call ở bên trong.

### 2.1. Reactor Mono/Flux không sở hữu mọi API bên trong

- **Mono<T>** biểu diễn 0 hoặc 1 item, rồi completion hoặc error.
- **Flux<T>** biểu diễn nhiều items theo mô hình reactive signals.
- Operators **map, flatMap, filter, doOnNext, onErrorResume** có thể gọi bất kỳ Java code nào, kể cả blocking code.
- **subscribe** không tạo phép màu: nguồn và callbacks chạy trên threads được quyết định bởi nguồn, scheduler và các operators.
- **request(n)** giới hạn signal theo Reactive Streams contract, nhưng client/driver có thể đã đọc một batch hoặc gửi query trước đó.

## 3. Bốn anti-pattern cần phát hiện ngay

### 3.1. Mono.just(syncCall()) thực thi đồng bộ trước khi Mono tồn tại

~~~java
// SAI trong WebFlux service nếu call này được thực hiện trên event loop.
Mono<Course> findCourse(String id) {
    return Mono.just(syncMongoStore.find(id));
}
~~~

Java phải đánh giá **syncMongoStore.find(id)** trước khi gọi **Mono.just(...)**. Nghĩa là request có thể chặn ngay trong method **findCourse**, dù chưa có subscriber nào.

**Sửa tạm khi bắt buộc dùng synchronous repository:**

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Course> findCourse(String id) {
    return Mono.fromCallable(() -> syncMongoStore.find(id))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

**Mono.fromCallable** chỉ chạy callable lúc subscription; **subscribeOn** đưa source lên **boundedElastic**. Database call vẫn blocking **một worker thread**. Nếu method có thể trả null, **Mono.fromCallable** có thể hoàn thành rỗng theo Reactor semantics; adapter cần phân biệt business not found với lỗi hạ tầng.

### 3.2. Mono.defer() hoãn thực thi, không tự đổi thread

~~~java
// VẪN CÓ NGUY CƠ CHẶN ở lúc subscription:
Mono<Course> findCourse(String id) {
    return Mono.defer(() ->
        Mono.just(syncMongoStore.find(id)));
}
~~~

**defer** chỉ hoãn việc tạo nguồn tới lúc có subscription. Nếu subscription được thực hiện trên event loop và lambda gọi sync DB, event loop vẫn bị giữ. Cần **native reactive driver**, hoặc hoãn bằng fromCallable và offload đúng Scheduler.

### 3.3. map/doOnNext có thể chặn event loop sau khi DB async đã trả dữ liệu

~~~java
Mono<CourseView> view(String id) {
    return reactiveMongoStore.find(id)
        .map(course -> {
            // SAI: sync Redis GET bên trong callback.
            String discount = syncRedis.get(
                "discount:" + course.id());
            return new CourseView(course, discount);
        });
}
~~~

Một native reactive MongoDB Publisher không làm **syncRedis.get()** trở thành non-blocking. Callback có thể chạy trên một thread cần giữ thông thoáng. Chuyển **lệnh chặn cụ thể** sang worker riêng:

~~~java
Mono<CourseView> view(String id) {
    return reactiveMongoStore.find(id)
        .flatMap(course ->
            Mono.fromCallable(() ->
                    syncRedis.get("discount:" + course.id()))
                .subscribeOn(Schedulers.boundedElastic())
                .map(discount -> new CourseView(course, discount))
        );
}
~~~

Đây vẫn là giải pháp chuyển tiếp. Nếu Redis client hỗ trợ **async/reactive GET**, hãy chọn API đó và compose, tránh chiếm worker cho thời gian chờ mạng. Ngoài **map**, phải review callbacks ở **filter, handle, flatMap mapper, doOnNext, doFinally và onErrorResume**.

### 3.4. block(), Future.get() và join() là ranh giới đồng bộ

~~~java
// SAI trong event-loop callback.
Course course = reactiveMongoStore.find(id).block();

// SAI nếu CompletableFuture chưa xong.
Course course2 = asyncRepository.find(id).join();

// SAI nếu đang ở event loop:
Course course3 = asyncRepository.find(id).get();
~~~

**block/get/join** buộc caller đợi kết quả khi nó chưa sẵn sàng; một async driver không cứu được lời gọi chờ đồng bộ ở caller. Trên một số Reactor scheduler đánh dấu non-blocking, **block()** có thể ném exception, nhưng **JDBC, sync MongoDB và các lệnh tự chặn** không phải lúc nào cũng bị phát hiện.

Nếu bắt buộc cần một kết quả đồng bộ ở **CLI/migration program** nằm ngoài event loop, block có thể là ranh giới rõ ràng. Không chuyển thói quen này vào WebFlux controller/handler.

## 4. subscribeOn, publishOn và vị trí offload

Hai operators dễ bị nhầm:

- **subscribeOn(scheduler):** ảnh hưởng cách subscribe/nguồn upstream được thực thi theo Reactor semantics.
- **publishOn(scheduler):** chuyển context thực thi tín hiệu xuống các operators ở phía sau nó.

~~~java
Mono<String> example() {
    return Mono.fromCallable(() -> syncStore.findTitle())
        .subscribeOn(Schedulers.boundedElastic())
        .map(String::trim)
        .publishOn(Schedulers.parallel())
        .map(String::toUpperCase);
}
~~~

Ở đây **syncStore.findTitle()** và phần xử lý upstream được scheduling qua boundedElastic; phần tính toán tiếp sau publishOn có thể chạy trên parallel worker. Cần lưu ý nguồn/worker lifecycle và các đoạn mapping thực tế; đây không phải tuyên bố một pipeline sẽ luôn dùng đúng một thread duy nhất.

### 4.1. publishOn sau Mono.just là quá muộn

~~~java
// SAI: syncStore.find đã chặn trước publishOn.
return Mono.just(syncStore.find(id))
    .publishOn(Schedulers.boundedElastic());
~~~

Giải pháp là **hoãn việc gọi** nguồn đồng bộ và offload tại nguồn; chỉ đặt publishOn ở cuối chuỗi không xóa được khoảng chờ đã xảy ra.

### 4.2. Không đưa blocking I/O lên parallel()

~~~java
// KHÔNG NÊN: giữ worker dành cho CPU trong khi chờ database.
return Mono.fromCallable(() -> syncStore.find(id))
    .subscribeOn(Schedulers.parallel());
~~~

**Schedulers.parallel()** dành cho những công việc CPU-bound ngắn, không phải một pool I/O blocking rộng. Chặn các worker này khiến những xử lý CPU khác bị trì hoãn. **boundedElastic** thường phù hợp hơn để **cô lập** blocking nhưng có giới hạn về active threads/queue.

### 4.3. Không cần publishOn hoặc subscribeOn ở mọi bước

Một native reactive driver đã quản lý I/O bất đồng bộ có thể trả Publisher mà không cần offload. Thêm Scheduler cho mọi operator có thể gây context switching và làm khó tracing. Chỉ chuyển scheduler khi thực sự có nhu cầu về isolation/CPU-bound work/transaction execution context, và đo sau khi thay đổi.

### 4.4. Dùng worker riêng không có nghĩa mọi việc đều đã an toàn

Một boundedElastic pool có thể bị lấp đầy nếu nhiều DB calls chờ quá lâu. Hãy xem:

~~~text
HTTP concurrency  = 400 requests
Sync DB latency    = 250 ms
DB pool            = 40 connections
boundedElastic    = finite workers + finite pending queue
~~~

Nếu mỗi request đều cần một connection, số lượng calls đồng thời có thể vượt pool và tạo xếp hàng. Offload bảo vệ event loop tốt hơn nhưng không tăng throughput database vô hạn. Cần **timeouts ở driver/DB, pool sizing, concurrency budgets, rate limiting** và metrics.

## 5. Checklist nhận diện synchronous storage code

| Dạng lời gọi | Có thể chặn caller? | Hướng xử lý |
| --- | --- | --- |
| **MongoCollection.find(...).first()** từ synchronous package | Có | Reactive MongoDB driver hoặc boundedElastic |
| **MongoCursor.next()/hasNext()** synchronous | Có, nhất là khi getMore | Reactive cursor/Publisher hoặc offload toàn bộ iteration |
| **RedisCommands.get(...)** synchronous Lettuce | Có | Lettuce async/reactive API |
| **Jedis sync command** | Có | Client async phù hợp hoặc bounded isolation |
| **CqlSession.execute(...)** | Có | executeAsync(...) và quản lý pages |
| **Neo4j sync Session.executeRead(...)** | Có | Reactive/async driver API đúng version |
| **DynamoDbClient.getItem(...)** | Có | DynamoDbAsyncClient hoặc offload |
| **JDBC executeQuery(...)** | Có | R2DBC nếu hệ hỗ trợ, hoặc blocking pool |
| **HTTP RestTemplate** synchronous | Có | Non-blocking WebClient/async transport |
| **FileInputStream.read/Files.readAllBytes** | Có thể block | Async file API hoặc cô lập |
| **Thread.sleep** | Có | Mono.delay khi chỉ cần timer |
| **Lock.await/synchronized contention** | Có thể giữ thread | Giải quyết lock contention |
| **Logging appender/codec nặng** | Có thể giữ thread | Giới hạn payload, async logging/CPU isolation |

**Tên “Async” hoặc return type CompletableFuture không đủ để chứng minh native non-blocking I/O.** Nếu code triển khai future bằng cách chạy lời gọi synchronous trên một executor, nó vẫn giữ worker. Cần biết **driver implementation và transport**.

## 6. MongoDB: synchronous client khác Reactive Streams client

MongoDB dễ gây nhầm lẫn vì cả hai API có một class tên **MongoCollection**, nhưng package và execution semantics khác nhau.

### 6.1. Synchronous Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import static com.mongodb.client.model.Filters.*;

public final class BlockingCourseStore {
    private final MongoCollection<Document> courses;

    public BlockingCourseStore(MongoCollection<Document> courses) {
        this.courses = courses;
    }

    public Document find(String tenantId, String courseId) {
        return courses.find(and(
            eq("tenantId", tenantId),
            eq("courseId", courseId)
        )).first();
    }
}
~~~

Ở synchronous API, **first()** có thể giữ thread trong khi chờ MongoDB. **find(...)** có thể chỉ tạo một iterable trước khi I/O xảy ra; **iterator(), hasNext(), next()** và **getMore** là những điểm đọc cursor có thể block. Đừng chỉ offload việc tạo iterable rồi đọc cursor từ event loop.

### 6.2. Cô lập một lookup đồng bộ

~~~java
import org.bson.Document;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class OffloadedCourseStore {
    private final BlockingCourseStore blocking;

    public OffloadedCourseStore(BlockingCourseStore blocking) {
        this.blocking = blocking;
    }

    public Mono<Document> find(
            String authorizedTenantId, String courseId) {
        return Mono.fromCallable(() ->
                blocking.find(authorizedTenantId, courseId))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

**Ưu điểm:** tránh giữ event loop khi chờ database nếu được gọi đúng cách. **Giới hạn:** worker boundedElastic vẫn bị giữ; số request, pool connection và deadline vẫn hữu hạn. Không tạo scheduler/client mới cho mỗi request. Authorization phải kiểm tra tenant trước khi truyền vào adapter; tên tham số **authorizedTenantId** không tự cấp quyền.

### 6.3. Reactive Streams MongoDB driver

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
            String authorizedTenantId, String courseId) {
        return Mono.from(courses.find(and(
            eq("tenantId", authorizedTenantId),
            eq("courseId", courseId)
        )).first());
    }

    public Flux<Document> publishedPage(
            String authorizedTenantId, int limit) {
        if (limit < 1 || limit > 100) {
            return Flux.error(
                new IllegalArgumentException("limit 1..100"));
        }
        return Flux.from(courses.find(and(
            eq("tenantId", authorizedTenantId),
            eq("status", "PUBLISHED")
        )).limit(limit).batchSize(50));
    }
}
~~~

**com.mongodb.reactivestreams.client.MongoCollection** trả Publisher theo Reactive Streams driver. Không phải bọc MongoCursor đồng bộ vào Flux. Vẫn phải có **index, sort, projection/limit đúng, quyền tenant, monitoring và cleanup/cancellation**. Một query không có index phải scan nhiều documents vẫn có thể chậm ở server.

### 6.4. Tránh Flux.fromIterable với synchronous Mongo cursor

~~~java
// SAI nếu iterable là synchronous find iterable:
var iterable = synchronousCollection.find(filter);
Flux<Document> flux = Flux.fromIterable(iterable);
~~~

**Flux.fromIterable** có thể gọi iterator.hasNext/next trên thread nhận subscription; các lần lấy batch mới có thể block. Nếu buộc dùng synchronous driver, **offload cả vòng lặp cursor**, không chỉ phần khởi tạo.

Ví dụ một trang nhỏ với giới hạn rõ:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import java.util.ArrayList;
import java.util.List;
import static com.mongodb.client.model.Filters.eq;

public Mono<List<Document>> readBoundedPage(
        MongoCollection<Document> collection,
        String authorizedTenantId) {
    return Mono.fromCallable(() -> {
        List<Document> result = new ArrayList<>(50);
        try (MongoCursor<Document> cursor = collection
                .find(eq("tenantId", authorizedTenantId))
                .limit(50)
                .batchSize(25)
                .iterator()) {
            while (cursor.hasNext()) {
                result.add(cursor.next());
            }
        }
        return result;
    }).subscribeOn(Schedulers.boundedElastic());
}
~~~

Đây là **fragment method trong adapter**, cố ý giới hạn tối đa 50 documents và đóng cursor bằng try-with-resources. Không thay bằng thu thập mọi records vào List. Hủy Mono không bảo đảm tức thời interrupt/kill synchronous query; kết hợp driver socket/request timeouts và integration test cleanup.

## 7. Redis: chọn Lettuce async/reactive commands

Lettuce cung cấp interfaces synchronous, asynchronous và reactive theo version. Chọn interface đúng quyết định cách Java chờ Redis.

### 7.1. Synchronous Lettuce GET

~~~java
import io.lettuce.core.api.StatefulRedisConnection;

String readSync(
        StatefulRedisConnection<String, String> connection,
        String key) {
    return connection.sync().get(key);
}
~~~

Không gọi method này trong **map/doOnNext** của một reactive MongoDB pipeline chạy trên event loop. Nếu phải giữ SDK cũ tạm thời, cách ly đúng callable sang boundedElastic và kiểm soát concurrency.

### 7.2. Asynchronous Lettuce và Reactor

~~~java
import io.lettuce.core.api.async.RedisAsyncCommands;
import reactor.core.publisher.Mono;

public final class AsyncRedisCache {
    private final RedisAsyncCommands<String, String> commands;

    public AsyncRedisCache(
            RedisAsyncCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return Mono.defer(() ->
            Mono.fromCompletionStage(commands.get(key)));
    }
}
~~~

**commands.get** trả RedisFuture có CompletionStage semantics; **Mono.defer** hoãn gửi command tới subscription. Không nên thay nó bằng **commands.get(key).get()** trên event loop. Asynchronous I/O đến từ Lettuce transport/implementation, không đến từ kiểu Mono.

### 7.3. Reactive Lettuce commands

~~~java
import io.lettuce.core.api.reactive.RedisReactiveCommands;
import reactor.core.publisher.Mono;

public final class ReactiveRedisCache {
    private final RedisReactiveCommands<String, String> commands;

    public ReactiveRedisCache(
            RedisReactiveCommands<String, String> commands) {
        this.commands = commands;
    }

    public Mono<String> get(String key) {
        return commands.get(key);
    }
}
~~~

Không tạo RedisClient, connect, authenticate và close **mỗi GET request** chỉ để trả Mono. Quản lý client/connections theo vòng đời ứng dụng; cấu hình TLS, Redis command timeouts, health checks và error classification.

### 7.4. Cache miss khác cache outage

Một GET không có key là cache miss hợp lệ, còn timeout/credential/connection errors là lỗi hạ tầng:

~~~java
// NGUY HIỂM: mọi Redis error đều bị che thành cache miss.
return cache.get(key)
    .onErrorResume(error -> Mono.empty())
    .switchIfEmpty(mongoStore.find(tenantId, id));
~~~

Trong Redis outage, hàng nghìn requests fallback MongoDB có thể tạo **cache stampede**. Cần phân loại lỗi, metrics, bounded fallback concurrency, circuit breaker/rate limiter, và bảo đảm Mongo fallback cũng sử dụng đúng async/reactive driver hoặc có offload.

## 8. Cassandra: executeAsync không tự cung cấp streaming cho mọi row

DataStax Java Driver 4.x có **CqlSession.execute** đồng bộ và **executeAsync** trả CompletionStage cho kết quả bất đồng bộ của một page.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> firstPage(
        CqlSession session, String authorizedTenantId) {
    SimpleStatement statement = SimpleStatement.builder(
            "SELECT course_id, title FROM courses_by_tenant " +
            "WHERE tenant_id = ?")
        .addPositionalValue(authorizedTenantId)
        .setPageSize(100)
        .build();

    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(statement)));
}
~~~

Đây là **method fragment**, không phải file Java độc lập. **CqlSession** nên được quản lý theo vòng đời ứng dụng. Truy vấn phải dựa vào partition/clustering key và consistency cần thiết; **executeAsync** không biến truy vấn ngoài khóa, ALLOW FILTERING bừa bãi hay hot partitions thành nhanh.

### 8.1. CompletionStage không tự phát toàn bộ rows với backpressure

**AsyncResultSet.currentPage()** đại diện rows hiện có. **hasMorePages()** cho biết còn pages; **fetchNextPage()** tải trang tiếp qua API bất đồng bộ. Để xuất một Flux qua nhiều trang, ứng dụng còn phải thiết kế:

- Thời điểm prefetch trang sau, số trang có thể in-flight.
- Hạn mức pages/bytes được buffer trong memory.
- Cách xử lý downstream demand nhỏ hơn page size.
- Cancellation và cleanup khi khách hàng đóng kết nối.
- Continuation/paging state an toàn theo tenant/query/limit.
- Lỗi giữa chừng khi đã trả một phần dữ liệu.

**Flux.fromIterable(asyncResultSet.currentPage())** chỉ phát rows của trang hiện tại; nó không tự fetch những trang còn lại. Ngược lại, **fetchNextPage().toCompletableFuture().join()** trong mapper có thể chặn thread. Nếu dùng Reactor để phối hợp nhiều pages, tránh hứa rằng network work luôn dừng chính xác sau request(n) rows; driver có thể fetch theo page/batch.

### 8.2. Completion callback cũng cần tránh blocking

Future completion callback có thể được thực thi trên threads nội bộ của driver. Nếu đặt **thenApply(row -> syncHttpClient.get(...))**, bạn có thể giữ một thread driver nhạy cảm. Dùng native async HTTP client hoặc chuyển phần sync work sang executor riêng với hạn mức, đo callback duration và pool usage.

## 9. Neo4j, DynamoDB và search engines: đừng dùng một quy tắc mù

### 9.1. Neo4j synchronous driver

~~~java
// Fragment minh họa synchronous Neo4j Java Driver.
try (var session = driver.session()) {
    String title = session.executeRead(tx ->
        tx.run(
            "MATCH (c:Course {tenantId:$tenant, courseId:$id}) " +
            "RETURN c.title AS title",
            org.neo4j.driver.Values.parameters(
                "tenant", tenantId, "id", courseId))
        .single().get("title").asString());
    // Sử dụng title ở tầng application.
}
~~~

**executeRead** theo synchronous API có thể giữ thread trong khi chờ Neo4j; bọc fragment này trong **Mono.just(...)** vẫn blocking. Neo4j Java Driver hỗ trợ API reactive/async tùy major version; cần đối chiếu đúng **ReactiveSession/RxSession**, transaction methods, record mapping và session close/cancel với dependency đang sử dụng, không suy package hay signature từ tên công nghệ.

Reactive API không làm graph traversal quá sâu tự trở nên rẻ. Query Cypher phải parameterize, giới hạn depth/fan-out và kiểm tra tenant/relationship permission; thêm timeout và xử lý lỗi transaction.

### 9.2. DynamoDB asynchronous Java SDK

~~~java
import reactor.core.publisher.Mono;
import software.amazon.awssdk.services.dynamodb.DynamoDbAsyncClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;

public Mono<GetItemResponse> getItem(
        DynamoDbAsyncClient client, GetItemRequest request) {
    return Mono.defer(() ->
        Mono.fromFuture(client.getItem(request)));
}
~~~

**DynamoDbAsyncClient** cung cấp API CompletableFuture với async HTTP transport theo cấu hình, khác về I/O implementation so với **Mono.fromCallable(() -> syncDynamoClient.getItem(...))**. Tuy nhiên cả hai chịu DynamoDB capacity limits, hot key, throttling, retry, consistency và paging. **GetItem** chỉ đọc item bằng khóa đầy đủ; async không thay access-path design.

### 9.3. Elasticsearch/OpenSearch async clients

Search transport async có thể tránh giữ thread chờ HTTP nhưng **không làm một truy vấn wildcard lớn hoặc aggregation phức tạp rẻ hơn**. Nếu client lấy 50.000 hits vào List rồi tạo **Flux.fromIterable(list)**, memory đã chứa toàn bộ kết quả trước lúc Flux phát item. Với API lớn cần **query/page limits, search_after/PIT khi version hỗ trợ, bounded response size và streaming/paging adapter đúng**.

Client/server compatibility, authentication và cancellation semantics cần được kiểm tra riêng cho Elasticsearch hoặc OpenSearch; không tự cho rằng hai SDK hoán đổi được.

## 10. Một wrapper đồng bộ là giải pháp chuyển tiếp có đánh đổi

Khi chưa thể thay thư viện storage, một adapter synchronous SDK + boundedElastic có thể giúp WebFlux không bị event-loop blocking, nhưng không thay tính chất I/O.

| Tiêu chí | Native async/reactive driver | Blocking SDK + boundedElastic |
| --- | --- | --- |
| Thread chờ network | Không cần giữ caller thread chỉ để đợi I/O, theo implementation | Worker thread vẫn bị giữ trong lúc đợi |
| Quản lý tín hiệu | Publisher/future do driver cung cấp | Callable chạy trên scheduler |
| Database/connection pool limits | Vẫn có | Vẫn có |
| Backpressure | Phụ thuộc driver và batching | Sync operation thường không tạm dừng theo demand |
| Cancellation | Phụ thuộc driver và operation | Có thể không cắt blocking work kịp |
| Retry/idempotency | Phải thiết kế | Phải thiết kế |
| Công sức chuyển đổi | Có thể đổi repository, mapping, transaction, tests | Bắt đầu nhanh hơn nhưng tăng queue/worker budget |
| Hướng mở rộng I/O-bound | Tốt nếu triển khai đúng toàn chain | Bị giới hạn thêm bởi số workers |

**Không đồng nghĩa mọi ứng dụng cần đổi sang reactive.** Với workload nhỏ hoặc phần lớn libraries là synchronous, một ứng dụng Spring MVC hoặc Java virtual threads (trong môi trường phù hợp) có thể đơn giản và đáp ứng SLA. Virtual threads có thể giảm chi phí thread blocking theo điều kiện runtime, nhưng không biến synchronous protocol thành native non-blocking I/O và không tăng database throughput vô hạn.

## 11. Giới hạn đồng thời: offload chỉ dời điểm nghẽn

Giả sử:

~~~text
HTTP arrivals         400 requests/second
Mongo query latency   250 milliseconds
Expected in-flight    khoảng 100 operations nếu tương đối ổn định
Mongo connection pool 40 connections
boundedElastic        workers và pending queue hữu hạn
~~~

Con số **100** là ước lượng theo Little's Law khi arrival rate, service time và hệ ở trạng thái tương đối ổn định. Không phải bảo đảm concurrency chính xác. Nếu Mongo pool chỉ có 40 connections, những thao tác vượt pool có thể phải chờ hoặc timeout. Tăng số boundedElastic threads có thể **tăng cạnh tranh** chứ không tăng throughput.

### 11.1. flatMap có concurrency limit theo subscription

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Course> loadCourses(
        Flux<String> courseIds,
        String authorizedTenantId,
        ReactiveCourseStore store) {
    return courseIds.flatMap(
        id -> store.find(authorizedTenantId, id),
        8
    ).map(doc -> new Course(
        doc.getString("tenantId"),
        doc.getString("courseId"),
        doc.getString("title")));
}
~~~

Đây là **fragment minh họa**, **Course.fromDocument** và cách mapping Document sang domain được dự án định nghĩa. **flatMap(..., 8)** giới hạn inner publishers đang được phối hợp ở **subscription/operator này**. Nếu 100 HTTP requests cùng chạy, toàn service vẫn có thể tạo hàng trăm DB operations, tùy điều kiện. Cần global/tenant rate limiter, driver pool limits và backpressure.

### 11.2. flatMap có thể đổi thứ tự

Nếu input IDs là A, B, C thì các DB lookups có thể trả xong theo C, A, B:

~~~java
Flux<Document> unordered =
    ids.flatMap(id -> store.find(tenantId, id), 8);

Flux<Document> ordered =
    ids.concatMap(id -> store.find(tenantId, id));
~~~

**concatMap** giữ thứ tự nhưng thường giảm số inner publishers thực thi đồng thời. Nếu cần concurrency và giữ order ở output, cân nhắc **flatMapSequential** với giới hạn rõ, đo buffer/memory và latency.

### 11.3. limitRate không phải server-side LIMIT

~~~java
Flux<Document> documents =
    store.readAllReactive(tenantId).limitRate(32);
~~~

**limitRate(32)** điều tiết demand tới upstream theo Reactor semantics; nó không bảo đảm database chỉ đọc 32 documents trong tổng số và không tự ngăn driver fetch batch >32 theo thiết kế. Muốn lấy một trang 32 items từ database, phải **đặt limit/page size ở query** và quản lý continuation.

### 11.4. collectList có thể phá vỡ mục tiêu streaming

~~~java
// Rủi ro OOM nếu source trả rất nhiều documents.
Mono<java.util.List<Document>> all =
    store.readAllReactive(tenantId).collectList();
~~~

**collectList** giữ tất cả items đã nhận cho tới completion. Nếu stream không giới hạn hoặc không bao giờ hoàn tất, có thể tốn memory vô hạn. **Một Flux phát từ List đã eager-load cũng không phải memory-efficient streaming**. Với UI pagination, dùng server-side limited query; với batch jobs, dùng bounded pages/checkpoint và retry/partial failure semantics.

### 11.5. onBackpressureBuffer không tự giải quyết overload

~~~java
Flux<CourseEvent> buffered = eventSource
    .onBackpressureBuffer(100);
~~~

Đây là buffer bounded tại một operator, không phải bảo đảm tổng pipeline chỉ dùng 100 item. Nếu source vẫn đẩy quá nhanh, buffer có thể overflow theo overload/version. **Không drop giao dịch hoặc event cập nhật quyền** để giải quyết overload; cần broker bền vững, replay, dedup, bounded consumers và backpressure hoặc admission control ở nguồn.

## 12. Timeout và cancellation: hai điểm dễ bị hiểu quá mức

Khi HTTP client đóng kết nối, WebFlux có thể **cancel** subscription. Reactor có thể truyền tín hiệu cancel đến driver Publisher hoặc future adapter. Tuy nhiên:

~~~mermaid
flowchart TD
    A["HTTP client disconnect"] --> B["WebFlux cancel subscription"]
    B --> C["Reactor upstream cancel"]
    C --> D{"Driver có hỗ trợ cancel?"}
    D -- "Có" --> E["Hủy/yêu cầu dừng work khi có thể"]
    D -- "Không hoặc quá muộn" --> F["Operation có thể vẫn chạy/đã commit"]
    E --> G["Cleanup cursor, session, resources"]
    F --> G
~~~

**Cancel không đồng nghĩa rollback transaction.** Nếu database nhận lệnh ghi và commit trước khi cancellation tới, client vẫn có thể thấy HTTP timeout/disconnect. Với write không idempotent, phải đối soát bằng operationId/business key.

### 12.1. Timeout tín hiệu không bảo đảm dừng truy vấn server

~~~java
Mono<Document> timed = store.find(tenantId, courseId)
    .timeout(java.time.Duration.ofSeconds(2));
~~~

Reactor **timeout** điều khiển thời gian chờ một tín hiệu theo operator semantics và có thể cancel upstream khi hết hạn. Nhưng MongoDB/Redis/Cassandra có thể vẫn đang xử lý lệnh đã gửi. Cần kết hợp:

- **HTTP request deadline** end-to-end.
- **Driver command/socket/request timeout** phù hợp.
- **Server query execution limit** khi engine/API hỗ trợ.
- **Connection pool acquisition timeout** khi có tranh chấp pool.
- **Cancellation/cleanup** đúng theo driver/session lifecycle.
- **Error mapping** rõ giữa timeout, not-found, business conflict, access denied.

### 12.2. Blocking worker có thể vẫn bị kẹt sau Reactor timeout

~~~java
Mono<Document> isolated =
    Mono.fromCallable(() -> synchronousStore.find(tenantId, id))
        .subscribeOn(Schedulers.boundedElastic())
        .timeout(java.time.Duration.ofSeconds(2));
~~~

Downstream có thể nhận TimeoutException, nhưng synchronous I/O đang chạy trên worker **có thể không phản ứng ngay với interruption/cancel**. Worker tiếp tục chờ tới khi driver timeout hoặc kết thúc. Dưới tải, nhiều worker “đã timeout với client” vẫn đang bận là một nguyên nhân gây saturation nghiêm trọng. Cần đặt deadline **ngay trong driver và database**, không chỉ ở Reactor.

### 12.3. Sự khác nhau giữa read và write khi bị hủy

| Operation | Nếu client cancel khi đang chạy | Cần làm |
| --- | --- | --- |
| **Read by key** | Có thể bỏ response, query còn chạy ngắn hạn | Timeout, close cursor/session, resource metrics |
| **Scan/large query** | Có thể còn giữ cursor/connection nhiều thời gian | Server limit, bounded pages, cancellation test |
| **Idempotent upsert theo key/version** | Có thể đã thành công dù response bị mất | Đối soát revision/operationId |
| **Increment counter / debit** | Có thể lặp nếu retry một cách mù quáng | Conditional write/idempotency ledger |
| **Cross-store workflow** | Một store có thể commit trước khi store khác thất bại | Outbox/saga/reconciliation |

Không biến lỗi timeout thành **Mono.empty()** vì một trang không có item khác hoàn toàn với một truy vấn chưa hoàn tất. Với HTTP streaming response đã gửi một phần, không thể “đổi lại” status 200 thành một response JSON lỗi thông thường ở cuối; cần một protocol streaming có error signal rõ hoặc một endpoint paginated trả theo từng response hoàn chỉnh.

## 13. Resource cleanup: cách tránh leak cursor và transaction

Một chương trình reactive có thể trông sạch vì không dùng **try-with-resources**, nhưng driver connections, cursors và transaction scopes vẫn cần được quản lý.

### 13.1. Với synchronous cursor, close trong worker

Ví dụ mục 6 dùng **try (MongoCursor<...>)** để đảm bảo close khi hoàn thành/lỗi. Đừng mở một synchronous cursor trong event loop, offload một lần rồi sau đó chuyển các lần **next()** về thread khác không phù hợp.

### 13.2. Với tài nguyên bất đồng bộ, usingWhen

Reactor cung cấp **usingWhen** để phối hợp resource acquisition, use và async cleanup theo tín hiệu hoàn tất, lỗi hoặc cancel:

~~~java
// Pseudocode: các method sessionApi đều trả Publisher thực sự
// không chặn và có lifecycle phù hợp với engine.
Flux<Course> results = Flux.usingWhen(
    sessionApi.openAsync(),
    session -> sessionApi.queryPublished(session, tenantId),
    session -> sessionApi.closeAsync(session),
    (session, error) -> sessionApi.rollbackAndCloseAsync(session),
    session -> sessionApi.closeAsync(session)
);
~~~

Đây là **pseudocode**, không phải API chung cho MongoDB, Cassandra, Neo4j. Cleanup action phải đúng semantics: một read-only session không nhất thiết cần rollback; một transaction write thường cần commit/rollback khác nhau. Nếu **closeAsync** thực ra gọi synchronous close rồi mới tạo Mono, event loop vẫn có thể bị chặn.

### 13.3. doFinally dùng cho metrics, không phải nơi tùy ý block

~~~java
Flux<Document> observed = Flux.from(reactiveCollection.find(
        Filters.eq("tenantId", tenantId)))
    .doFinally(signal -> {
        metrics.recordTermination(signal.name());
    });
~~~

Đây là fragment, **reactiveCollection, Filters, metrics** là các đối tượng/import được giả định tại adapter. **doFinally** giúp ghi lại complete, error, cancel theo Reactor signal types, nhưng callback cũng có thể chạy trên thread nhạy cảm. Chỉ đặt logic nhẹ, không gửi synchronous HTTP audit hoặc chờ một DB connection trong doFinally.

### 13.4. Client lifecycle khác request lifecycle

Không tạo mới MongoClient, RedisClient, CqlSession hoặc Neo4j Driver trong mỗi method getById. Các client/session factory thường quản lý pool, sockets và metadata. Dùng application-scoped client và đóng ở shutdown theo framework lifecycle. Transaction/session ngắn hạn cần close đúng phạm vi request/operation; đừng giữ mãi một session dùng chung nếu driver contract không cho phép.

## 14. Retry: một operator ngắn có thể nhân số writes

Ví dụ:

~~~java
Mono<Course> result = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry.backoff(
            2, java.time.Duration.ofMillis(100)));
~~~

**Retry** thường resubscribe nguồn khi lỗi, nghĩa là có thể thực hiện I/O mới. Không phải mọi exception là transient. ValidationError, authorization failure, query syntax lỗi, condition failed hoặc business conflict thường **không nên retry** cùng request.

Một phiên bản đọc có phân loại:

~~~java
Mono<Course> result = reactiveStore.find(tenantId, id)
    .retryWhen(
        reactor.util.retry.Retry
            .backoff(2, java.time.Duration.ofMillis(100))
            .jitter(0.5)
            .filter(this::isTransientReadError));
~~~

**isTransientReadError** là method trong adapter có logic phân loại exception codes của driver thực tế; ví dụ này là method fragment. Cần phối hợp với retry của SDK, gateway và load balancer để có **tổng retry budget**. Nếu mỗi tầng tự retry 3 lần, số attempts có thể nhân lên.

### 14.1. Ghi không idempotent không được retry vô điều kiện

~~~java
// NGUY HIỂM nếu increment không có dedup/version:
return store.incrementAvailableSeats(courseId)
    .retry(3);
~~~

Nếu increment đầu đã commit nhưng response mất, retry có thể tăng nhiều lần. Biện pháp tùy engine:

- MongoDB: update có điều kiện/transaction + operation ID nếu phù hợp.
- Redis: idempotent Lua/script/operation ledger khi cần; không tự coi INCR retry-safe.
- Cassandra: thiết kế write idempotent hoặc conditional LWT theo requirement; lưu ý counter operations.
- Neo4j: uniqueness/transaction + operation ID đối với side effect.
- DynamoDB: condition expressions, transaction/client request token trong giới hạn API, business idempotency lâu dài.

**Reactive composition không cung cấp distributed transaction** cho quy trình ghi từ MongoDB sang Redis hoặc Neo4j. Sử dụng outbox, saga hoặc reconciliation theo business semantics.

### 14.2. Không gọi subscribe() thủ công để “khởi động trước”

~~~java
// NGUY HIỂM: tác vụ thoát khỏi vòng đời HTTP request.
public Mono<Course> get(String id) {
    auditReactive.writeAsync(id).subscribe();
    return courseReactive.find(id);
}
~~~

Một subscription độc lập có thể không được cancel khi request hủy, không nằm trong error propagation, không đi cùng transaction/context, và không được retry/monitor theo contract của request. Nếu audit là side effect bắt buộc, compose trong Publisher; nếu cần tác vụ bền vững tách rời HTTP, dùng outbox/broker/worker có lifecycle rõ.

## 15. Security Context và transaction scope khi đổi thread

Với imperative frameworks, nhiều thư viện lưu state trong **ThreadLocal**. Trong pipeline reactive, một operation có thể chuyển thread bởi driver callback, **publishOn**, **subscribeOn** hoặc các adapter bất đồng bộ. Không thể giả định transaction/security/audit metadata trong ThreadLocal tự theo qua mọi Scheduler.

### 15.1. Reactor Context

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> trace = Mono.deferContextual(ctx ->
    Mono.just(ctx.getOrDefault("traceId", "missing"))
);

Mono<String> requestFlow =
    trace.contextWrite(Context.of("traceId", "trace-123"));
~~~

Reactor Context đi theo **subscription semantics**, hữu ích cho tracing metadata. Tuy nhiên, đặt **tenantId** vào Context không tự chứng minh đã có quyền. Tenant phải đến từ authentication/authorization infrastructure; khi chuyển qua CompletionStage hoặc custom executors, context propagation có thể cần cầu nối được kiểm tra.

### 15.2. Reactive transaction operator không sửa lời gọi blocking

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

Mono<OrderResult> update(
        ReactiveOrderStore store,
        TransactionalOperator tx,
        String tenantId, String orderId) {
    return tx.transactional(
        store.markProcessed(tenantId, orderId)
            .thenReturn(new OrderResult(orderId, "PROCESSED"))
    );
}
~~~

Đây là **application fragment** với **ReactiveOrderStore/OrderResult** giả định, chỉ phù hợp khi store/driver thực sự hỗ trợ transaction reactive tương ứng. **TransactionalOperator** không biến một synchronous SDK bên trong mapper thành non-blocking; không tạo transaction liên MongoDB, Redis, Cassandra và Neo4j.

Khi một transaction được retry hoặc bị cancel, lệnh ghi có thể đã hoàn thành/commit theo thời điểm cụ thể. Cần kiểm tra transaction/session API, retry semantics và idempotency theo database. Không để cache update hoặc gửi mail ngoài transaction lặp lại trong retry callback mà không có cơ chế dedup.

## 16. Tình huống end-to-end: WebFlux, Redis cache và MongoDB

Giả sử một API:

~~~text
GET /tenants/{tenant}/courses/{courseId}

Nhiệm vụ:
  1. Xác thực và kiểm tra quyền đọc theo tenant.
  2. Thử cache Redis theo tenant+courseId.
  3. Cache miss -> đọc MongoDB bằng reactive driver.
  4. Tạo DTO công khai.
  5. Cache put bất đồng bộ với TTL.
  6. Trả HTTP response hoặc lỗi đúng loại.
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    A["WebFlux HTTP handler"] --> B["Authorize user và tenant"]
    B --> C["Validate input, limits, deadline"]
    C --> D["Lettuce reactive Redis GET"]
    D --> E{"Cache hit?"}
    E -- "Có" --> F["Map DTO theo contract"]
    E -- "Không" --> G["Reactive MongoDB find theo tenant+id"]
    G --> H["Redis async PUT với TTL"]
    H --> F
    F --> I["Mono<CourseView> -> HTTP serialization"]
    D -- "Cache error" --> J["Phân loại lỗi, metrics, bounded fallback"]
    J --> G
~~~

**Mọi mũi tên là một nơi cần review.** Nếu authorizer thực hiện synchronous HTTP call, serializer làm disk I/O, cache fallback chạy synchronous MongoDB hoặc logging đẩy dữ liệu vào remote server theo blocking API, event loop vẫn có thể bị chặn dù hai drivers chính là reactive.

### 16.1. Interface ở tầng ứng dụng

~~~java
import reactor.core.publisher.Mono;

public record Course(
    String tenantId, String courseId, String title) {}

public record CourseView(
    String courseId, String title) {
    public static CourseView from(Course course) {
        return new CourseView(
            course.courseId(), course.title());
    }
}

public interface ReactiveCourseRepository {
    Mono<Course> find(
        String authorizedTenantId, String courseId);
}

public interface ReactiveCourseCache {
    Mono<CourseView> get(String key);
    Mono<Void> put(String key, CourseView value);
}

public interface CourseAuthorizer {
    Mono<Void> requireReadAccess(String tenantId);
}
~~~

Các interface này chỉ xác định **reactive contract**; implementation phải thật sự dùng non-blocking driver hoặc cách ly blocking. Chỉ đổi tên implementation thành ReactiveCourseRepository không tạo ra bảo đảm thực thi.

Trong một dự án Java, **mỗi public record/interface trên nên đặt ở file nguồn riêng cùng tên**; chúng được nhóm vào một khối mã ở đây để dễ thấy hợp đồng giữa các tầng.

### 16.2. Service composition không block và có fallback phân loại

~~~java
import reactor.core.publisher.Mono;

public final class CourseReadService {
    private final ReactiveCourseCache cache;
    private final ReactiveCourseRepository mongo;

    public CourseReadService(
            ReactiveCourseCache cache,
            ReactiveCourseRepository mongo) {
        this.cache = cache;
        this.mongo = mongo;
    }

    public Mono<CourseView> find(
            String authorizedTenantId, String courseId) {
        String key = "course:" +
            authorizedTenantId + ":" + courseId;

        Mono<CourseView> source = Mono.defer(() ->
            mongo.find(authorizedTenantId, courseId)
                .map(CourseView::from)
                .flatMap(view ->
                    cache.put(key, view)
                        .onErrorResume(
                            CacheWriteFailure.class,
                            error -> Mono.empty())
                        .thenReturn(view)
                )
        );

        return cache.get(key)
            .onErrorResume(
                CacheReadFailure.class,
                error -> Mono.empty())
            .switchIfEmpty(source);
    }
}
~~~

**CacheReadFailure** và **CacheWriteFailure** là custom exception classes của ứng dụng, chưa được định nghĩa trong snippet. Code có chủ ý chỉ fallback cho lỗi cache đã phân loại; không tự che lỗi database, quyền hoặc schema thành cache miss. Khi cache write lỗi, cần ghi metric/alert ở adapter; việc tiếp tục trả source data có thể được chấp nhận theo SLA nhưng không được coi lỗi đã biến mất.

**Key construction:** ví dụ key dùng ký tự phân cách để dễ đọc. Production cần **encode/normalize IDs không nhập nhằng**, không đưa PII/raw secret vào key, có tenant isolation, TTL và version/invalidation policy. Giá trị cache có thể stale, đặc biệt khi status hoặc quyền nội dung đổi; endpoint nhạy cảm phải kiểm tra source-of-truth.

**Cache stampede:** cùng một key bị miss từ hàng trăm requests có thể tạo hàng trăm Mongo queries. Cache memoization cục bộ, single-flight per key, bounded fallback concurrency hoặc request coalescing có thể hỗ trợ, nhưng phải cân nhắc memory/cardinality và không lưu quyền/stale content vô hạn.

### 16.3. Controller WebFlux kiểm tra quyền trước truy vấn

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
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

    @GetMapping("/tenants/{tenant}/courses/{courseId}")
    public Mono<CourseView> get(
            @PathVariable String tenant,
            @PathVariable String courseId) {
        return authorizer.requireReadAccess(tenant)
            .then(Mono.defer(
                () -> service.find(tenant, courseId)))
            .switchIfEmpty(Mono.error(
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND)));
    }
}
~~~

**CourseAuthorizer.requireReadAccess** phải được triển khai bằng security infrastructure có kiểm tra authenticated principal/tenant membership và trả lỗi thích hợp khi bị từ chối. **Mono.defer** đảm bảo service được gọi sau authorization subscription đã hoàn thành, không chỉ được dựng trước đó. Các endpoints production còn cần validation ID, rate limits, deadlines và HTTP exception mapping.

**Không chạy synchronous authorization lookup trên event loop.** Nếu authorization provider là một API synchronous, phải chuyển nó sang native async API hoặc offload đúng cách; thư viện security/framework không bảo đảm mọi application hook tự non-blocking.

### 16.4. Nếu repository vẫn chỉ có synchronous MongoDB

Thay implementation ReactiveCourseRepository bằng một adapter tạm:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public final class LegacyMongoCourseAdapter
        implements ReactiveCourseRepository {
    private final LegacySyncMongoClient legacy;

    public LegacyMongoCourseAdapter(
            LegacySyncMongoClient legacy) {
        this.legacy = legacy;
    }

    @Override
    public Mono<Course> find(
            String authorizedTenantId, String courseId) {
        return Mono.fromCallable(() ->
                legacy.findCourse(
                    authorizedTenantId, courseId))
            .subscribeOn(Schedulers.boundedElastic());
    }
}
~~~

**LegacySyncMongoClient** là abstraction minh họa cho synchronous client, không phải class của MongoDB driver. Adapter này giúp tách điểm blocking khỏi event loop; cần giới hạn requests, thread queue, pool connections và timeouts. Không coi nó đã hoàn thành migration sang reactive driver.

### 16.5. Nếu cache Redis là synchronous thì sao?

Mọi nhánh Redis GET/PUT synchronous phải được offload hoặc thay implementation bằng Lettuce reactive API. Một API Mongo reactive kết hợp Redis sync trong **map** sẽ vẫn gây nghẽn. **Hãy review từng dependency của service**, không chỉ dependency “database chính”.

## 17. Quan sát event-loop blocking trên môi trường thực

### 17.1. Không đo riêng thời gian response

Một request có latency cao có thể do:

1. Event-loop bị giữ bởi synchronous DB/HTTP/file/lock.
2. DB query chậm do thiếu index hoặc hot partition.
3. Driver pool hết connection.
4. boundedElastic queue tăng vì quá nhiều blocking work.
5. Downstream consumer chậm, serialization lớn hoặc client đọc chậm.
6. Retry storm/throttling làm kéo dài attempts.
7. CPU-heavy mapper chạy trên event-loop dù không có I/O chặn.

Phân biệt bằng metrics:

| Metric/quan sát | Phát hiện |
| --- | --- |
| Event-loop task delay / pending tasks | Callback không trả quyền điều khiển kịp |
| Thread dump stack ở reactor-http-nio | Synchronous driver, sleep, lock hoặc code CPU trên event loop |
| boundedElastic active/queued/rejected | Blocking isolation quá tải |
| Driver pool acquired/pending connections | Wait để lấy kết nối |
| DB query latency, scanned/returned ratio | Query plan/index kém |
| Response p50/p95/p99 | Tác động người dùng khi tải tăng |
| CPU/heap/GC | CPU bound, buffering, collectList |
| Retry attempts/timeout/cancellation | Phụ thuộc bất ổn và unknown outcome |
| Cursor/session count | Resource leak khi error/cancel |
| Fallback requests/second | Cache outage và stampede |

**Đừng kết luận chỉ từ ít thread hoặc CPU thấp.** Native reactive thường giúp dùng threads hiệu quả hơn khi nhiều I/O in-flight, nhưng throughput/latency thực vẫn phụ thuộc DB, pool, heap, contention và application logic.

### 17.2. Java Flight Recorder, thread dump và distributed tracing

Nếu event-loop lag tăng, lấy thread dumps/JFR/trace trong điều kiện an toàn. Hãy tìm stacks thể hiện:

~~~text
reactor-http-nio-...
  -> CourseController.get
  -> CourseReadService.find
  -> LegacyMongoRepository.findById
  -> MongoDB synchronous driver first/next
  -> waiting for socket response
~~~

Đây là **stack minh họa**, các frame thật tùy JVM/driver. Một stack có event-loop thread trong synchronous SDK là dấu hiệu quan trọng, nhưng cần xác nhận nó thực sự chờ lâu qua profiling/tracing thay vì chỉ nhìn một snapshot.

Gắn **traceId/queryShape**, duration từng giai đoạn, driver pool wait và DB command timing. Tránh log raw access tokens, passwords, email, cache values hoặc Mongo query chứa PII. Nếu ThreadLocal MDC không theo qua Scheduler shifts, dùng context-propagation mechanism phù hợp với Reactor/observability stack.

### 17.3. BlockHound: phát hiện có giới hạn

**BlockHound** có thể instrument một số blocking APIs trên threads được đánh dấu non-blocking. Nó hữu ích trong test/dev khi tương thích với JDK, Reactor và thư viện:

- Có thể phát hiện Thread.sleep và một số thao tác blocking không phù hợp trên Reactor scheduler.
- Không bảo đảm phát hiện mọi synchronous storage driver hoặc application-specific blocking.
- Blocking trên boundedElastic có thể là điều được thiết kế và không bị báo như lỗi.
- Cần kiểm tra version compatibility, instrumentation requirements và false positives.

**Không nên dựa vào việc BlockHound không phát hiện gì để kết luận toàn hệ non-blocking.** Phải có code review, load test, thread dumps và integration tests.

### 17.4. Một thử nghiệm đối chiếu thực tế

~~~text
A. WebFlux -> Mono.just(syncMongo.find(...))
B. WebFlux -> Mono.fromCallable(syncMongo.find(...))
              .subscribeOn(boundedElastic)
C. WebFlux -> reactiveMongoDriver.find(...)
~~~

Trên cùng dữ liệu/index, đo concurrency theo các mức tăng dần, warm-up hợp lý, không để cache làm lệch kết quả. So sánh:

- HTTP latency p50/p95/p99 và throughput đạt được.
- Event-loop delay, worker active/queue.
- Mongo pool wait và server query latency.
- Memory/GC, cancellation, error rate.

**A** có nguy cơ nghẽn event loop khi call xảy ra ở đó. **B** cô lập thread chặn nhưng có pool/queue. **C** dùng native reactive I/O, song query vẫn phụ thuộc database. Không tự tuyên bố C luôn thắng A/B về mọi latency khi không có benchmark.

## 18. Kiểm thử Reactor: đừng chỉ test giá trị cuối

Một service có thể trả đúng một course ở test đơn luồng nhưng nghẽn event loop khi chịu tải hoặc quên cleanup khi bị hủy. Cần kiểm tra **onNext/onError/onComplete/cancel, scheduler isolation, driver pagination, timeout và connection lifecycle**.

### 18.1. StepVerifier kiểm tra tín hiệu hợp lệ

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class SignalsTest {
    @Test
    void completedLookup() {
        Mono<String> found = Mono.just("course-100");
        StepVerifier.create(found)
            .expectNext("course-100")
            .verifyComplete();
    }

    @Test
    void failedLookup() {
        Mono<String> error = Mono.error(
            new IllegalStateException("Mongo unavailable"));
        StepVerifier.create(error)
            .expectErrorMatches(e ->
                e instanceof IllegalStateException &&
                e.getMessage().contains("unavailable"))
            .verify();
    }
}
~~~

**reactor-test** là test dependency. Test này xác nhận signals của một nguồn giả, **không chứng minh non-blocking network I/O** vì Mono.just không truy cập database.

### 18.2. Test demand theo Reactive Streams

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class DemandTest {
    @Test
    void subscriberControlsDemand() {
        StepVerifier.create(Flux.range(1, 5), 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenRequest(3)
            .expectNext(3, 4, 5)
            .verifyComplete();
    }
}
~~~

Đây là **Flux.range in-memory**, không phải database source. Với MongoDB Reactive Streams Driver, cần instrumentation/network metrics để xem driver thực sự fetch bao nhiêu documents/batches và làm gì khi request(n) nhỏ hơn batch size.

### 18.3. Virtual time cho timeout và delay

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class VirtualTimeTest {
    @Test
    void delayCanBeTestedWithoutRealWait() {
        StepVerifier.withVirtualTime(
                () -> Mono.delay(Duration.ofSeconds(10)))
            .thenAwait(Duration.ofSeconds(10))
            .expectNext(0L)
            .verifyComplete();
    }
}
~~~

Virtual time giúp kiểm tra timer operators mà không đợi thời gian thật khi scheduler được thay thế đúng. Nó **không làm MongoDB query chạy nhanh hơn** và không giúp mô phỏng chính xác timeout của socket/driver. Supplier tạo publisher sau khi virtual scheduler được thiết lập theo StepVerifier contract.

### 18.4. Kiểm tra offloading vào boundedElastic

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.*;

class IsolationTest {
    @Test
    void callableRunsOnConfiguredWorker() {
        AtomicReference<Thread> observed =
            new AtomicReference<>();
        Thread testThread = Thread.currentThread();

        Mono<String> call = Mono.fromCallable(() -> {
                observed.set(Thread.currentThread());
                return "ok";
            })
            .subscribeOn(Schedulers.boundedElastic());

        StepVerifier.create(call)
            .expectNext("ok")
            .verifyComplete();

        assertNotNull(observed.get());
        assertNotSame(testThread, observed.get());
    }
}
~~~

Test kiểm tra rằng callable không thực thi trên test thread trong cấu hình này; không nên chỉ dựa vào thread name chứa chuỗi **boundedElastic**, vì Scheduler có thể được cấu hình khác hoặc dùng virtual threads. Nó cũng **không chứng minh** rằng database call bản thân non-blocking, chỉ cho biết phần work đã được offload.

### 18.5. Test hủy subscription

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.*;

class CancellationTest {
    @Test
    void observesCancellationSignal() {
        AtomicBoolean cancelled = new AtomicBoolean();
        Flux<Integer> source = Flux.range(1, 100)
            .doOnCancel(() -> cancelled.set(true));

        StepVerifier.create(source, 0)
            .thenRequest(2)
            .expectNext(1, 2)
            .thenCancel()
            .verify();

        assertTrue(cancelled.get());
    }
}
~~~

**Test chỉ kiểm tra Reactor cancel được gửi**, không chứng minh MongoCursor đã đóng hoặc database server đã hủy query. Với live driver, cần đo actual cursor/session close, pool usage và server operations sau cancel. Nếu source đã chạy xong trước khi cancel, kết quả sẽ khác, nên cần xây test có kiểm soát backpressure và timing.

### 18.6. Integration tests với NoSQL thực sự

Một bộ integration tests nên có:

1. Khởi động MongoDB/Redis/Cassandra/Neo4j test instances ở phiên bản phù hợp hoặc môi trường test riêng.
2. Tạo dữ liệu vượt **một DB batch/page**, có tenant A/B và một số documents thiếu thuộc tính.
3. Gọi API bằng reactive/async driver và đo số network round trips, page fetches và connection pool.
4. Cố tình dùng downstream request nhỏ rồi xem prefetch thực tế; không suy network behavior từ StepVerifier trên Flux.range.
5. Cancel ở giữa stream, kiểm tra cursor/session cleanup sau một khoảng chờ bounded.
6. Inject latency/timeouts ở backend, kiểm tra event-loop lag, scheduler saturation và HTTP mapping.
7. Gây Redis cache outage, đo fallback concurrency và MongoDB load.
8. Gây lỗi validation/authorization, xác minh **không retry** những lỗi này.
9. Kiểm tra write timeout với operationId, tránh duplicate side effects.
10. Chạy nhiều requests song song và đo p95/p99, CPU, heap, queue và DB pool wait.

Không chạy fault injection/load tests có thể phá tài nguyên trên cluster production. Emulator hoặc local DB phù hợp cho test API, nhưng **không mô phỏng đầy đủ performance/network/throttling/consistency** của managed service thực. Khi đánh giá tải, dùng môi trường đủ đại diện, quota và cleanup.

## 19. Bảng khắc phục sự cố theo hiện tượng

| Triệu chứng | Cần điều tra trước | Thay đổi thường có ích |
| --- | --- | --- |
| WebFlux p99 cao, thread dump ở sync MongoDB | Event loop bị chặn bởi first/next | Dùng reactive driver hoặc fromCallable+boundedElastic |
| Đã dùng boundedElastic nhưng p99 vẫn cao | Worker/queue/pool wait/DB query time | Giới hạn concurrency, chỉnh query/index/pool |
| Flux nhanh ban đầu rồi heap tăng | collectList/buffering/prefetch | Bounded pages, không giữ toàn bộ results |
| Cassandra executeAsync nhưng response chậm | Query theo key, page fetch, driver pool | Đo từng stage, pagination/limit |
| Redis timeout kéo theo MongoDB quá tải | Cache fallback không bounded | Circuit breaker, single-flight, per-tenant quota |
| map() trên reactive Mongo chạy lâu | Synchronous HTTP/Redis trong mapper | Compose async source hoặc offload đúng branch |
| Reactor timeout nhưng worker vẫn chờ | Driver không dừng được blocking call | Socket/request/server timeout, kiểm tra cancel |
| Tăng flatMap concurrency làm DB chậm | Quá nhiều in-flight operations | Giảm concurrency, batching, pool/load budgets |
| Kết quả bị đảo thứ tự | flatMap phát theo completion order | concatMap/flatMapSequential nếu yêu cầu order |
| Một retry làm counter tăng hai lần | Write không idempotent | OperationId, condition/version và reconcile |
| Transaction context mất sau publishOn | Dựa ThreadLocal | Reactive Context/transaction integration |
| 0 item trả về khi Redis down | Nuốt mọi error thành Mono.empty | Typed error/fallback chính sách |
| MongoDB query bị COLLSCAN | Thiếu index dù dùng reactive driver | Tạo index theo access pattern |
| Netty loop rảnh nhưng DB p99 cao | Nút thắt nằm ở storage | Tối ưu query/partition/index/capacity |

### 19.1. Khi không nên thay code Scheduler ngay

Nếu event-loop threads rảnh nhưng database query vẫn chậm, chuyển thêm publishOn/subscribeOn thường không giải quyết nguyên nhân gốc. Hãy hỏi:

- Query có đúng index/partition key không?
- Có Query/Scan/graph traversal không giới hạn?
- Độ dài cursor/page và payload bytes là bao nhiêu?
- Connection pool đang chờ hay server đã saturated?
- Có retry hoặc cache stampede làm tăng tải không?
- Có hot tenants/partitions hoặc shard imbalance không?

Đây là các vấn đề **mô hình dữ liệu/đường truy cập và vận hành storage**. Reactive chỉ là cách phối hợp I/O ở ứng dụng.

## 20. Tiêu chí chọn giải pháp cho đội Java

| Điều kiện thực tế | Giải pháp đáng cân nhắc | Điều phải công bố |
| --- | --- | --- |
| WebFlux + driver native reactive khả dụng | Dùng driver reactive, compose operators | Query vẫn có cost, cancellation semantics cần test |
| WebFlux + synchronous legacy SDK chưa thay được | fromCallable/defer + boundedElastic | Blocking vẫn chiếm worker, phải đặt pool/deadline |
| Hầu hết dependencies là synchronous | MVC/virtual threads có thể hợp lý hơn | Không bắt buộc chuyển WebFlux bằng mọi giá |
| Streaming hàng triệu rows | Server-side paging/cursor, bounded buffers, checkpoint | Partial results, cancel/cleanup, retry |
| Nhiều side effects liên database | Outbox/saga, idempotency/reconcile | Reactive không tạo atomicity xuyên stores |
| Cache latency nhạy cảm | Lettuce reactive/async, Redis timeout nhỏ | Cache stampede, stale data, quota |
| High concurrency nhưng DB capacity thấp | Admission control, per-tenant quotas, pagination | Không thể mở rộng chỉ bằng threads |
| Write yêu cầu đúng một lần ở business level | OperationId + conditional/transaction semantics | Delivery/response timeout không đồng nghĩa rollback |

**Mục tiêu là đúng dữ liệu và đáp ứng SLO với tài nguyên có giới hạn**, không phải biến mọi phương thức Java thành Mono. Benchmark trên workload thật trước khi thay kiến trúc; nếu phần lớn hệ đang đồng bộ mà chạy tốt, một reactive façade nhiều scheduler có thể phức tạp hơn lợi ích.

## 21. Checklist code review: bảo vệ event loop

Trước khi merge một endpoint WebFlux/Reactive, hãy kiểm tra từng lớp:

| Nhóm | Câu hỏi bắt buộc |
| --- | --- |
| **Controller/handler** | Có **block(), Future.get()/join(), Thread.sleep()** không? |
| **Authorization** | Provider kiểm tra tenant/quyền có dùng synchronous SDK trên loop? |
| **Repository** | Đúng driver/package **sync hay reactive** theo dependency? |
| **MongoDB** | Các thao tác **first, hasNext, next, getMore** nào đang blocking? |
| **Redis** | Dùng **Lettuce sync**, **async** hay **reactive commands**? |
| **Cassandra** | Có **CqlSession.execute** đồng bộ hoặc **fetchNextPage().join()**? |
| **Neo4j** | Đúng session/transaction API theo driver major version? |
| **DynamoDB** | Dùng **DynamoDbClient** hay **DynamoDbAsyncClient**? |
| **Adapter** | Nếu còn sync I/O, có **Mono.fromCallable** và offload đúng nguồn? |
| **Operator callbacks** | Có map/filter/doOnNext/onErrorResume chứa synchronous call? |
| **Scheduler** | Không dùng parallel() cho blocking; boundedElastic được giới hạn/quan sát? |
| **DB access** | Có index/partition key/limit/graph bounds đúng workload? |
| **Concurrency** | Có trần flatMap, connection pool, tenant quota và request admission? |
| **Backpressure** | Demand, batch size, prefetch, buffering đã được hiểu đúng? |
| **Memory** | Có collectList/buffer/cache không giới hạn trên stream dài? |
| **Order** | Có cần giữ thứ tự input, hay flatMap có thể đảo? |
| **Timeout** | Reactor, driver, pool, server và end-to-end deadlines phù hợp? |
| **Cancellation** | Cursor/session cleanup và work in-flight đã được test? |
| **Retry** | Chỉ transient errors; idempotency/unknown outcome của writes đúng? |
| **Transaction** | Scope đúng engine, không phụ thuộc ThreadLocal không được truyền? |
| **Security** | TenantId do authorization cấp, không tự tin raw path param/Context? |
| **Observability** | Có p99, event-loop lag, boundedElastic queue, DB pool wait, query metrics? |
| **Verification** | Có StepVerifier, real driver integration, load test/BlockHound nếu tương thích? |

Một review tốt không chỉ nhìn ở Controller. **Một synchronous audit logger hoặc Redis GET ẩn trong mapper cũng có thể chặn event loop** như synchronous database query.

## 22. Những hiểu lầm phổ biến

**“Controller trả Mono thì không thể block.”** Sai. Java code bên trong controller và service vẫn có thể gọi synchronous driver.

**“Mono.just(syncFind()) sẽ chạy syncFind khi subscribe.”** Sai. Biểu thức được đánh giá trước Mono.just.

**“Mono.defer(() -> Mono.just(syncFind())) tự đổi thread.”** Sai. Nó chỉ hoãn thực thi; vẫn cần offload hoặc native async driver.

**“publishOn đặt cuối pipeline sửa được blocking ở đầu.”** Sai. Nó chỉ chuyển context của các signals phía sau vị trí operator theo semantics Reactor.

**“subscribeOn(parallel()) tốt cho query MongoDB đồng bộ.”** Không nên. Nó giữ CPU worker trong lúc chờ network.

**“boundedElastic làm sync SDK non-blocking.”** Sai. Nó chỉ cách ly blocking sang thread có giới hạn.

**“CompletableFuture chứng minh network I/O không chặn.”** Không. Future có thể được tạo từ synchronous work chạy trên executor.

**“Reactive MongoCollection giống synchronous MongoCollection.”** Không. Package, return type và cách truy cập cursor khác nhau.

**“Flux.fromIterable(syncMongoFindIterable) chắc chắn không chặn.”** Sai. Iterator có thể gọi database/next batch đồng bộ.

**“Redis reactive cache miss và Redis timeout đều có thể coi là Mono.empty.”** Không. Một bên là nghiệp vụ không có key, bên kia là sự cố hạ tầng.

**“Cassandra executeAsync tự tải mọi pages và phát từng row đúng demand.”** Không. CompletionStage có page semantics; cần adapter/cursor paging có kiểm soát.

**“Async Neo4j query tự giới hạn graph traversal.”** Sai. Query vẫn có thể mở rộng rất lớn.

**“DynamoDbAsyncClient giúp query ngoài partition key trở nên rẻ.”** Sai. Key design và capacity vẫn quyết định chi phí.

**“Reactor backpressure đảm bảo database chưa xử lý item ngoài request(n).”** Không mặc định. Driver/server có prefetch/queue/in-flight work.

**“limitRate(32) là server LIMIT 32.”** Sai. Đó là một công cụ điều tiết demand của Reactor.

**“collectList trên Flux lớn là streaming memory-efficient.”** Sai. Nó giữ toàn bộ kết quả trong memory.

**“flatMap(concurrency=8) giới hạn toàn service ở 8 calls.”** Sai. Concurrency limit áp cho từng operator/subscription và có thể nhân qua requests.

**“Timeout(2s) chắc chắn dừng query ở database.”** Sai. Nó có thể cancel upstream nhưng server/work đang chạy có thể chưa dừng.

**“Client cancel trước khi nhận HTTP response nghĩa write chưa commit.”** Sai. Cần đối soát outcome.

**“retry(3) luôn an toàn cho INCR/counter/payment.”** Sai. Side effect có thể bị lặp.

**“Reactor Context có tenantId nên người dùng đã được cấp quyền.”** Sai. Context mang metadata, authorization phải được xác thực riêng.

**“Reactive transaction của Spring tự gộp MongoDB và Redis thành một atomic transaction.”** Sai. Transaction scope theo engine.

**“BlockHound không cảnh báo nghĩa là toàn bộ service không chặn.”** Sai. Instrumentation có giới hạn và không phát hiện mọi vấn đề tài nguyên.

**“Ít Java threads hơn luôn mang lại p99 tốt hơn.”** Không có cơ sở khi chưa đo DB, pool, queue, CPU, memory và workload.

## 23. Bài tập tình huống

**Câu 1 — Blocking controller.** Một controller WebFlux trả Mono.just(mongoSync.find(id)). Điều gì xảy ra trước khi trả Mono?

**Câu 2 — Offloading.** Viết cách cô lập lời gọi MongoDB đồng bộ sang boundedElastic. Đó có phải native non-blocking MongoDB I/O không?

**Câu 3 — Defer.** Vì sao Mono.defer(() -> Mono.just(redisSync.get(key))) chưa bảo đảm event-loop safety?

**Câu 4 — Redis callback.** Mongo Reactive Streams Driver trả Publisher, nhưng map(doc -> redisConnection.sync().get(key)) nằm phía sau. Sự chặn ở đâu?

**Câu 5 — publishOn.** Tại sao publishOn(boundedElastic) đặt sau Mono.just(syncCall()) không cứu được event loop?

**Câu 6 — parallel pool.** Nhóm dùng subscribeOn(Schedulers.parallel()) cho synchronous Cassandra execute. Rủi ro gì?

**Câu 7 — Mongo package.** Hai loại MongoCollection thuộc com.mongodb.client và com.mongodb.reactivestreams.client có khác nhau như thế nào?

**Câu 8 — Mongo cursor.** Một code tạo synchronous FindIterable, rồi Flux.fromIterable(findIterable). Tại sao có thể vẫn chặn khi đọc trang tiếp?

**Câu 9 — Redis client lifecycle.** Tại sao không tạo RedisClient.connect rồi close mỗi HTTP request, dù dùng Mono?

**Câu 10 — Cache outage.** Redis lỗi, onErrorResume trả Mono.empty và mọi request fallback MongoDB. Những giới hạn/biện pháp nào cần có?

**Câu 11 — CompletableFuture.** Một phương thức async trả future được tạo bởi thread pool chạy JDBC synchronous query. Có thể gọi đó là native non-blocking socket I/O không?

**Câu 12 — Cassandra page.** executeAsync trả một AsyncResultSet. Có chắc tất cả rows của query đã được trả về không?

**Câu 13 — Row backpressure.** Downstream chỉ request 1 row nhưng Cassandra driver đã fetch một page 100 rows. Điều đó có thể phù hợp Reactive Streams không?

**Câu 14 — Neo4j.** Reactive API vẫn chạy Cypher traversal không giới hạn depth. Có tránh được DB latency cao không?

**Câu 15 — DynamoDB.** Mono.fromFuture(dynamoAsync.getItem(request)) khác gì Mono.fromCallable(() -> dynamoSync.getItem(request))?

**Câu 16 — collectList.** Một Flux lấy 2 triệu Mongo documents rồi collectList. Vấn đề gì?

**Câu 17 — limitRate.** Dùng limitRate(10) có tương đương server-side query limit 10 không?

**Câu 18 — flatMap.** flatMap(..., 8) chạy trong 200 HTTP subscriptions. Tổng số DB operations in-flight có phải tối đa 8 không?

**Câu 19 — Order preservation.** Input IDs là A, B, C; kết quả phải theo A, B, C. Dùng flatMap hay concatMap? Đánh đổi gì?

**Câu 20 — Cancellation.** Client disconnect sau khi request chuyển khoản đã gửi tới DB. Có thể tuyên bố giao dịch chưa commit không?

**Câu 21 — Timeout.** Reactor timeout 2 giây nhưng synchronous driver không có socket timeout. Điều gì xảy ra với boundedElastic worker?

**Câu 22 — Retry.** API tăng counter bị timeout rồi retry, counter tăng hai lần. Cần gì để tránh?

**Câu 23 — Connection pool.** Đã offload đúng nhưng Mongo pool có 30 connections, service mở 500 concurrent queries. Cần tối ưu ở đâu?

**Câu 24 — Context.** sau publishOn, code dựa vào ThreadLocal để lấy tenantId rồi nhận null. Cách sửa?

**Câu 25 — Authorization.** User truyền tenant khác quyền vào Reactor Context. Context đã tự bảo vệ truy vấn chưa?

**Câu 26 — Resource cleanup.** Flux đọc cursor bị cancel ở item 50 trong khi server còn nhiều records. Cần test điều gì?

**Câu 27 — StepVerifier.** Test Mono.just("ok") pass. Có chứng minh database non-blocking không?

**Câu 28 — BlockHound.** BlockHound không báo blocking. Có thể khẳng định mọi call chain event-loop-safe không?

**Câu 29 — Observability.** Event loops rảnh, boundedElastic queue thấp, nhưng MongoDB p99 rất cao. Tăng Scheduler worker có khả năng giải quyết không?

**Câu 30 — Production decision.** Dự án dùng hầu hết synchronous libraries, tải vừa phải, không có bottleneck ở thread. Có bắt buộc chuyển toàn bộ sang WebFlux không?

### Gợi ý trả lời

1. **mongoSync.find(id)** chạy trước khi Mono.just nhận kết quả; nếu caller là event loop, nó bị chặn.
2. Dùng **Mono.fromCallable(() -> mongoSync.find(id)).subscribeOn(Schedulers.boundedElastic())**. Đây là blocking offload; worker vẫn chờ network.
3. **defer** chỉ hoãn lúc thực thi, không tự chọn thread khác. Cần async Redis commands hoặc offload blocking call.
4. **map** callback gọi Redis synchronous GET, có thể chặn event-loop/driver thread phát signal.
5. Blocking đã diễn ra trước Mono.just; publishOn chỉ chuyển những signals phía sau.
6. Giữ CPU-oriented workers trong lúc chờ Cassandra, ảnh hưởng công việc khác; dùng native executeAsync hoặc boundedElastic khi cần.
7. Synchronous package trả iterable/cursor và các lời gọi blocking; Reactive Streams package trả Publisher với async/reactive execution semantics.
8. Iterator.hasNext/next có thể fetch MongoDB getMore đồng bộ ngay ở thread downstream, gây nghẽn.
9. Connect/DNS/TLS/auth và close có lifecycle/chi phí, có thể chặn và tạo churn; dùng client/connection managed theo ứng dụng.
10. Phân biệt cache miss/lỗi, metrics, circuit breaker, bounded fallback, rate limiting, single-flight và DB pool budgets.
11. Không. Future chỉ biểu diễn kết quả về sau, còn JDBC synchronous query vẫn giữ worker.
12. Không. Nó là một page; cần hasMorePages/fetchNextPage và paging adapter có kiểm soát.
13. Có thể. Reactive Streams giới hạn **onNext signals** theo demand, không yêu cầu DB chưa fetch page lớn hơn demand.
14. Không. Reactive driver không sửa Cypher traversal cost; giới hạn depth/fan-out, query time và index/tenant constraints.
15. AsyncClient có async HTTP transport theo implementation; wrapper đồng bộ giữ worker; cả hai vẫn chịu capacity/throttling.
16. collectList giữ mọi results trong heap, có nguy cơ OOM/GC và latency; dùng server-side limit/pages và bounded processing.
17. Không. limitRate điều tiết demand, không phải giới hạn tổng item được database đọc.
18. Không. Concurrency là giới hạn từng operator/subscription; tổng hoạt động có thể tăng qua requests.
19. **concatMap** giữ thứ tự nhưng thường ít concurrency hơn; **flatMapSequential** kết hợp concurrency với thứ tự output nhưng cần quan sát buffering.
20. Không. Cancellation không rollback đã commit. Cần operationId, idempotency và read-back/reconciliation.
21. Downstream đã timeout nhưng worker có thể vẫn chờ synchronous I/O; queue/workers có thể bị lấp. Đặt driver/socket/server timeouts.
22. Dùng operation ID, conditional version/dedup/transaction phù hợp; không retry counter write mù quáng.
23. Kiểm tra capacity DB, pool wait, query/index, per-request concurrency, admission control và page size; tăng threads không tạo thêm DB connections hiệu quả.
24. Dùng reactive security context/Reactor Context và propagation bridge đúng framework; đừng dựa ThreadLocal ngầm qua thread changes.
25. Không. Context chỉ mang dữ liệu; tenant phải được authentication/authorization kiểm chứng trước khi dùng làm DB filter.
26. Quan sát driver cursor/session close, server operation có được dừng không, connection release, memory và cleanup theo driver/version.
27. Không. Test chỉ xác minh Reactor signals in-memory; phải có integration test/tracing với driver thật.
28. Không. BlockHound có giới hạn instrumentation, có thể không bắt hết blocking hoặc queue saturation.
29. Khó. Nút thắt có thể là query plan/index/hot partition/DB capacity. Tối ưu storage và pool, không chỉ scheduler.
30. Không. Đánh giá MVC/synchronous hoặc virtual threads phù hợp, benchmark và cân nhắc chi phí vận hành/phức tạp; reactive là một lựa chọn kỹ thuật, không phải mục đích.

## Ghi nhớ

**Muốn tránh chặn luồng sự kiện, phải thay đổi nơi và cách I/O được thực thi, không chỉ thay kiểu trả về.** Trong WebFlux/Netty, không gọi trực tiếp synchronous MongoDB, Redis, Cassandra, Neo4j hoặc HTTP/file APIs trên event loop. Chỉ dùng **Mono.fromCallable + boundedElastic** như một ranh giới chuyển tiếp có giới hạn; khi có điều kiện, chọn **native async/reactive driver** phù hợp và kiểm chứng cả callbacks, transaction, cursor, cancellation. Dù dùng cách nào, vẫn phải thiết kế **index/partition key/query limit, connection pool, bounded concurrency, backpressure, timeout, retry/idempotency và tenant authorization**. Chứng minh kết quả bằng **thread dumps, event-loop metrics, StepVerifier, integration tests, fault injection có kiểm soát và load benchmarking**, không bằng tên framework hoặc số lượng threads.
