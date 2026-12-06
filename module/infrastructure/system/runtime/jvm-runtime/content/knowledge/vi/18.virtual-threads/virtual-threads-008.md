# Giới hạn tài nguyên hữu hạn dù số luồng có thể tăng

Virtual threads cho phép một ứng dụng Java biểu diễn số lượng tác vụ đồng thời rất lớn với chi phí quản lý thấp hơn platform threads. Nhưng “có thể tạo rất nhiều virtual threads” không có nghĩa hệ thống có tài nguyên vô hạn. CPU cores, carrier threads, heap, native memory, socket, file descriptor, database connections, giới hạn dịch vụ bên ngoài và ngân sách latency đều hữu hạn.

Một ứng dụng có thể tạo hàng trăm nghìn virtual threads nhưng vẫn chỉ có một số lượng nhỏ kết nối database, một số CPU cores và một quota request mỗi giây từ dịch vụ đối tác. Nếu tạo tác vụ nhanh hơn khả năng xử lý của tài nguyên hữu hạn, các virtual threads sẽ tích tụ để chờ, giữ request context và dữ liệu trên heap, làm tăng memory pressure, tail latency và nguy cơ quá tải dây chuyền.

Vì vậy, khi thiết kế ứng dụng dùng virtual threads, cần tách hai câu hỏi: **có thể biểu diễn bao nhiêu tác vụ đang chờ** và **hệ thống có thể xử lý bao nhiêu tác vụ cùng lúc**. Virtual threads giúp giảm chi phí của tác vụ chờ; chúng không tự tạo thêm CPU, database connection, socket hay năng lực của dịch vụ bên ngoài.

Bài học thuộc chương **Luồng ảo** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động của JVM từ thực thi, bộ nhớ, GC đến thread và quản lý tài nguyên; bài này tập trung vào cách đặt giới hạn, kiểm soát tải, tạo backpressure và đo các điểm nghẽn trong hệ thống dùng virtual threads.

Sau bài học, bạn có thể:

- Giải thích vì sao số lượng virtual threads có thể lớn nhưng tài nguyên hệ thống vẫn hữu hạn.
- Phân biệt số virtual threads, số carrier threads, số CPU cores và số tác vụ thực sự chạy.
- Ước lượng các nguồn tiêu thụ heap, native memory, socket, file descriptor và connection pool.
- Dùng semaphore/bulkhead để giới hạn số thao tác đang chiếm một tài nguyên.
- Thiết kế admission control và bounded queue để giới hạn cả lượng công việc đang chờ.
- Phân biệt concurrency limit với rate limit và timeout.
- Tránh giữ permit hoặc connection trong lúc không cần thiết.
- Nhận diện pinning, CPU oversubscription, ThreadLocal retention và quá tải downstream.
- Dùng JFR, thread dump, metrics và OS counters để chẩn đoán.

## 1. Virtual threads giảm chi phí thread, không xóa giới hạn tài nguyên

Platform thread thường ánh xạ một-một với OS thread trong các JVM phổ biến. Mỗi platform thread cần native thread stack và tài nguyên do hệ điều hành quản lý. Tạo hàng chục nghìn platform threads có thể gây áp lực lớn lên native memory và scheduler.

Virtual thread là thread nhẹ do JVM quản lý. Nhiều virtual threads có thể được multiplex trên một nhóm platform threads gọi là **carrier threads**. Khi virtual thread thực hiện thao tác blocking mà JVM có thể hỗ trợ unmount, nó có thể nhường carrier để carrier chạy virtual thread khác.

Điều đó thay đổi chi phí quản lý tác vụ chờ, nhưng không thay đổi năng lực vật lý của các tài nguyên mà tác vụ cần dùng.

```mermaid
flowchart TB
    subgraph Tasks[Virtual threads / request tasks]
        V1[Task A]
        V2[Task B]
        V3[Task C]
        V4[Task D]
        V5[Task E]
    end
    subgraph Carriers[Carrier platform threads]
        C1[Carrier 1]
        C2[Carrier 2]
    end
    CPU[CPU cores hữu hạn]
    DB[Database pool: 20 connections]
    API[Remote API: quota hữu hạn]
    V1 --> C1
    V2 --> C2
    V3 -. chờ DB permit .-> DB
    V4 -. chờ API quota .-> API
    V5 -. chờ .-> DB
    C1 --> CPU
    C2 --> CPU
```

Sơ đồ nhấn mạnh rằng số task có thể lớn hơn nhiều số carrier hoặc connection. Các task đang chờ vẫn giữ một phần trạng thái và dữ liệu; tài nguyên downstream vẫn có giới hạn riêng.

## 2. Bốn con số không được đánh đồng

Khi vận hành virtual threads, cần phân biệt ít nhất bốn đại lượng:

| Đại lượng | Ý nghĩa | Điều nó không cho biết |
|---|---|---|
| Số virtual threads | Số luồng nhẹ được tạo hoặc còn sống. | Không cho biết bao nhiêu luồng đang chạy trên CPU. |
| Số carrier threads | Số platform threads đang phục vụ virtual-thread scheduler. | Không phải số tác vụ có thể chờ hoặc số database connections. |
| CPU cores/quota | Năng lực thực thi song song khả dụng. | Không cho biết giới hạn socket, DB hoặc remote API. |
| Concurrency của tài nguyên | Số thao tác có thể đồng thời sử dụng một tài nguyên cụ thể. | Không đồng nghĩa với số virtual threads đang tồn tại. |

Ví dụ, service có thể có 80.000 virtual threads đang sống, 8 carrier threads hoạt động, 8 CPU cores khả dụng và pool database chỉ có 24 connections. Con số 80.000 không có nghĩa service có thể chạy 80.000 truy vấn SQL đồng thời.

Một task có thể trải qua các giai đoạn:

1. Được nhận vào hệ thống và tạo virtual thread.
2. Chờ permit hoặc chờ queue.
3. Được lập lịch lên carrier để chạy Java code.
4. Mượn connection hoặc socket.
5. Block chờ I/O và unmount khỏi carrier nếu operation hỗ trợ.
6. Được đánh thức, tiếp tục chạy và trả tài nguyên.
7. Kết thúc; virtual thread và trạng thái liên quan đủ điều kiện thu hồi.

Ở các giai đoạn chờ, virtual thread có thể không chiếm carrier nhưng vẫn có thể giữ request body, context, stack chunks, object graph, timeout state và các reference khác.

## 3. Những tài nguyên vẫn hữu hạn

### 3.1. CPU và carrier threads

CPU-bound code cần thời gian CPU. Virtual threads không làm tăng số core và không giúp một phép tính đơn luồng chạy song song hơn. Nếu quá nhiều virtual threads cùng thực thi vòng lặp CPU-bound, chúng vẫn tranh carrier threads và CPU cores.

Carrier threads do virtual-thread scheduler quản lý. Trên HotSpot, scheduler mặc định dựa trên `ForkJoinPool` với parallelism được điều chỉnh theo năng lực processor khả dụng; các giá trị có thể bị ảnh hưởng bởi JVM flags và container CPU limits. Đây là chi tiết implementation, không phải giới hạn tài nguyên tổng thể của ứng dụng.

### 3.2. Heap và stack chunks

Virtual thread không cần native stack cố định riêng như platform thread. Stack của nó được JVM quản lý dưới dạng các stack chunks trên heap và có thể tăng/giảm theo nhu cầu. Nhưng mỗi virtual thread vẫn có object/state, stack frames, local values và các object mà task giữ tham chiếu.

Nếu 200.000 virtual threads cùng giữ request payload 32 KB, riêng payload đã có thể tạo ra một lượng heap đáng kể, chưa tính object headers, maps, buffers, stack chunks, tracing context và các object phụ trợ. Không nên lấy kích thước native stack của platform thread để nhân trực tiếp cho virtual thread; cũng không nên cho rằng virtual thread không tốn memory.

### 3.3. Native memory và tài nguyên hệ điều hành

Ứng dụng Java còn dùng native memory ngoài heap, chẳng hạn:

- Native stack của carrier/platform threads.
- Metaspace và Code Cache.
- Direct buffers và memory mapping.
- TLS/native library allocations.
- Cấu trúc socket, file descriptor và kernel buffers.
- GC/JIT/runtime structures.

`-Xmx` chỉ giới hạn Java heap tối đa, không giới hạn toàn bộ memory của process. Một ứng dụng có heap còn trống vẫn có thể chạm container memory limit hoặc không mở được file/socket mới.

### 3.4. Database connections

Connection pool thường nhỏ hơn rất nhiều số request đồng thời. Database còn có giới hạn về session, transaction, worker process, lock, I/O và throughput. Tạo nhiều virtual threads chờ connection không làm database xử lý nhanh hơn.

### 3.5. Socket, file descriptor và remote quotas

Mỗi outbound connection hoặc file mở có thể tiêu thụ file descriptor, kernel memory và state ở remote peer. Dịch vụ bên ngoài có thể giới hạn concurrent requests, request rate, số kết nối hoặc quota theo tenant/API key.

### 3.6. Ngân sách latency

Một task chờ quá lâu vẫn giữ tài nguyên. Nếu tổng thời gian chờ connection, queue, retry và remote response vượt deadline của request, việc giữ thêm virtual threads chỉ kéo dài quá trình quá tải. Timeout và cancellation là một phần của quản lý tài nguyên, không chỉ là xử lý lỗi.

## 4. Vì sao “tạo được nhiều” có thể làm hệ thống quá tải?

Giả sử service nhận 10.000 request/giây nhưng database chỉ xử lý ổn định 1.000 truy vấn/giây. Nếu mỗi request tạo một virtual thread rồi chờ database, số thread chờ có thể tăng rất nhanh.

```mermaid
flowchart LR
    IN[Request đến nhanh] --> VT[Tạo virtual thread]
    VT --> SEM[Chờ permit / connection]
    SEM --> DB[Database có capacity hữu hạn]
    DB --> OUT[Hoàn thành chậm hơn tốc độ đến]
    SEM -->|backlog tăng| MEM[Heap giữ request state tăng]
    MEM --> GC[GC pressure và latency tăng]
    GC --> FAIL[Timeout, retry, quá tải dây chuyền]
```

Các hệ quả có thể xuất hiện theo chuỗi:

1. Tốc độ request đến cao hơn tốc độ hoàn thành.
2. Số task đang chờ tăng.
3. Mỗi task giữ payload, context và một phần object graph.
4. Heap occupancy và allocation rate tăng.
5. GC làm việc nhiều hơn, tail latency tăng.
6. Request timeout, client retry làm tải tăng thêm.
7. Database hoặc remote service tiếp tục quá tải.

Virtual threads làm việc biểu diễn nhiều task chờ dễ hơn; vì vậy admission control và backpressure càng quan trọng. Không nên biến một giới hạn connection nhỏ thành hàng trăm nghìn task chờ không giới hạn.

## 5. Concurrency limit: giới hạn số thao tác đang diễn ra

Concurrency limit kiểm soát số thao tác đồng thời đang chiếm một tài nguyên. Công cụ đơn giản là `Semaphore`.

Ví dụ giới hạn tối đa 20 truy vấn database đang thực hiện:

```java
final class DatabaseGate {
    private final Semaphore permits = new Semaphore(20);

    <T> T execute(Callable<T> query) throws Exception {
        permits.acquire();
        try {
            return query.call();
        } finally {
            permits.release();
        }
    }
}
```

`acquire()` chờ khi đã hết permit. `finally` bảo đảm permit được trả lại khi query thành công hoặc ném exception. Nếu thread bị interrupt trong lúc acquire, lời gọi chưa lấy được permit và không đi vào `try`; do đó không có permit nào cần release.

Trong ứng dụng thật, cần xác định permit đại diện cho tài nguyên nào. Nếu database connection pool đã giới hạn số connection, semaphore có thể là bulkhead bổ sung để giới hạn tải sớm hơn, nhưng tránh tạo hai lớp giới hạn không đồng bộ khiến khó hiểu thời gian chờ.

### 5.1. Lấy permit càng gần thao tác được giới hạn càng tốt

Không giữ permit database trong lúc thực hiện công việc không liên quan như gọi remote API, xử lý template hoặc chờ user input. Nếu một request có nhiều giai đoạn, chỉ lấy permit khi chuẩn bị sử dụng tài nguyên tương ứng và trả permit ngay sau khi hoàn tất.

```java
Result handle(Request request) throws Exception {
    ValidatedRequest validated = validate(request);

    Data data;
    databaseGate.acquire();
    try {
        data = repository.load(validated.id());
    } finally {
        databaseGate.release();
    }

    return transform(data);
}
```

Đoạn code minh họa nguyên tắc phạm vi permit. Trong code thực tế, nên đóng gói acquire/release bằng helper hoặc abstraction để tránh quên release và xử lý interruption đúng cách.

### 5.2. Fairness và throughput

`new Semaphore(permits, true)` yêu cầu fairness theo thứ tự chờ gần FIFO hơn, nhưng có thể giảm throughput trong một số workload. Semaphore không công bằng có thể cho throughput tốt hơn nhưng một số waiter có thể chờ lâu hơn.

Chọn fairness theo yêu cầu latency và starvation. Đo p95/p99 wait time; không chỉ nhìn throughput trung bình.

### 5.3. Không dùng semaphore như một connection pool

Semaphore chỉ cấp permit; nó không tạo, validate, reset hay đóng connection. Nếu cần quản lý connection lifecycle, dùng connection pool phù hợp. Có thể dùng semaphore để giới hạn concurrency tổng thể hoặc bảo vệ quota trước khi lấy connection, nhưng không thay thế pool.

## 6. Admission control: giới hạn trước khi tạo thêm công việc

Semaphore bên trong task giới hạn số thao tác đang chạy, nhưng nếu server đã tạo hàng trăm nghìn virtual threads trước khi chúng đợi semaphore, các thread chờ vẫn giữ memory. Muốn giới hạn cả backlog, cần admission control ở điểm nhận request hoặc trước khi tạo task.

Các cách thường dùng:

- Giới hạn số request đang được server tiếp nhận.
- Giới hạn số connection hoặc stream đồng thời ở ingress.
- Dùng bounded queue có capacity hữu hạn.
- Từ chối sớm bằng HTTP 429/503 khi hệ thống quá tải.
- Áp dụng load shedding theo tenant, route hoặc loại tác vụ.
- Dùng semaphore trước khi tạo task/virtual thread nếu kiến trúc cho phép chờ ở caller hoặc từ chối ngay.

Ví dụ một lớp admission gate từ chối ngay khi đã đủ tải:

```java
final class AdmissionGate {
    private final Semaphore slots = new Semaphore(500);

    boolean tryEnter() {
        return slots.tryAcquire();
    }

    void leave() {
        slots.release();
    }
}
```

Ở lớp HTTP handler, nếu `tryEnter()` trả về `false`, server có thể trả 503/429 hoặc đưa request vào một queue có giới hạn. Nếu lấy được slot, cần release trong `finally` khi request kết thúc.

```java
void handleRequest(HttpExchange exchange) throws IOException {
    if (!admission.tryEnter()) {
        exchange.sendResponseHeaders(503, -1);
        return;
    }

    try {
        process(exchange);
    } finally {
        admission.leave();
    }
}
```

Đây là pseudocode theo kiểu handler; API server cụ thể có thể bất đồng bộ và cần gắn release vào completion/cancellation callback. Điểm cốt lõi là slot phải được lấy tại ingress trước khi hệ thống tích lũy vô hạn request state.

## 7. Bounded queue và backpressure

Backpressure làm chậm hoặc từ chối producer khi consumer không xử lý kịp. Queue hữu hạn biến quá tải thành một trạng thái có giới hạn và có thể quan sát.

```mermaid
flowchart LR
    P[Producer / incoming requests] --> Q[Bounded queue: capacity N]
    Q --> W1[Worker 1]
    Q --> W2[Worker 2]
    Q --> W3[Worker 3]
    Q -->|đầy| R[Block, reject hoặc shed load]
```

Lựa chọn khi queue đầy:

- **Block producer:** phù hợp khi upstream có thể chờ và timeout được quản lý.
- **Reject:** trả lỗi nhanh để client giảm tải hoặc retry có backoff.
- **Drop:** chỉ dùng khi dữ liệu có thể bỏ theo chính sách, chẳng hạn telemetry best-effort.
- **Caller-runs:** producer tự xử lý công việc để giảm tốc độ gửi; cần cân nhắc thread affinity và latency của request.

Không dùng unbounded queue cho công việc có thể đến nhanh hơn tốc độ xử lý. Queue vô hạn chỉ trì hoãn thời điểm hệ thống bộc lộ quá tải và thường làm memory tăng đến khi GC hoặc OOM xảy ra.

### 7.1. Bounded worker pool cho CPU-bound work

Virtual threads không phải lý do để chạy vô hạn phép tính CPU-bound cùng lúc. Có thể chuyển phần tính toán nặng sang executor có parallelism và queue hữu hạn:

```java
int parallelism = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        parallelism,
        parallelism,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

Đây là platform-thread pool có giới hạn worker và queue. Nếu queue đầy, `RejectedExecutionException` báo hiệu admission cần xử lý. Trong container, `availableProcessors()` thường phản ánh CPU quota theo JVM/container support, nhưng vẫn cần đo và tính đến tải nền.

### 7.2. Không nhầm queue capacity với concurrency

Queue capacity giới hạn số task chờ. Worker count hoặc semaphore giới hạn số task đang chạy/đang giữ tài nguyên. Một hệ thống thường cần cả hai:

- Tối đa 20 truy vấn database đang thực hiện.
- Tối đa 200 request chờ xử lý database.
- Request vượt quá ngưỡng được từ chối hoặc điều tiết ở ingress.

Nếu chỉ giới hạn concurrency mà để backlog vô hạn, memory vẫn có thể tăng. Nếu chỉ giới hạn queue nhưng worker không bị giới hạn tài nguyên, downstream vẫn có thể quá tải.

## 8. Concurrency limit khác rate limit

Hai giới hạn này giải quyết hai vấn đề khác nhau:

| Loại giới hạn | Câu hỏi | Ví dụ |
|---|---|---|
| Concurrency limit | Có bao nhiêu thao tác đang diễn ra cùng lúc? | Tối đa 20 truy vấn DB đang chạy. |
| Rate limit | Có bao nhiêu thao tác được bắt đầu trong một khoảng thời gian? | Tối đa 500 request/giây đến API đối tác. |
| Queue limit | Có bao nhiêu thao tác được phép chờ? | Tối đa 300 request trong backlog. |
| Deadline/timeout | Một thao tác được phép tồn tại hoặc chờ bao lâu? | Request phải hoàn tất trong 2 giây. |

Một remote API có thể cho phép 100 concurrent requests nhưng chỉ 50 requests/giây. Semaphore 100 không đủ để tuân thủ quota rate; cần rate limiter/token bucket/leaky bucket phù hợp.

Rate limit cũng không giới hạn số task đang giữ memory nếu task bị chậm. Kết hợp concurrency, queue và deadline để bảo vệ toàn bộ lifecycle.

## 9. Timeout, cancellation và deadline propagation

Một virtual thread chờ tài nguyên quá lâu vẫn giữ state. Timeout giúp giới hạn thời gian chờ; cancellation giúp dừng công việc không còn cần thiết.

### 9.1. Timeout khi lấy permit

```java
boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new ServiceUnavailableException("Database capacity is busy");
}

try {
    return repository.query();
} finally {
    permits.release();
}
```

Đoạn code phải nằm trong method xử lý `InterruptedException` phù hợp. Nếu bị interrupt trước khi lấy permit, không release permit. Nếu lấy được permit, `finally` phải trả lại.

### 9.2. Deadline tổng thể thay vì timeout rời rạc quá dài

Một request có thể đi qua queue, DB, remote API và serialization. Nếu mỗi giai đoạn đặt timeout độc lập quá dài, tổng thời gian có thể vượt deadline client. Tốt hơn là truyền một deadline còn lại và tính timeout cho từng bước theo ngân sách còn lại.

Ví dụ tư duy:

```text
Request deadline: 2,000 ms
├── Admission wait: tối đa 100 ms
├── DB acquisition + query: tối đa 500 ms
├── Remote API: tối đa 900 ms
└── Transform/response: phần ngân sách còn lại
```

Đây là ví dụ phân bổ, không phải giá trị mặc định. Hãy dùng deadline thực của hệ thống và tính thời gian đã tiêu thụ trước mỗi call.

### 9.3. Cancellation và interruption

Khi client ngắt kết nối hoặc deadline hết, task không còn giá trị có thể được cancel. Code cần phản hồi interruption và dọn tài nguyên trong `finally`/try-with-resources.

```java
try {
    callRemoteService();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Không nuốt `InterruptedException` rồi tiếp tục chạy như chưa có gì xảy ra. Nếu API cho phép, truyền cancellation xuống DB/HTTP client để ngừng công việc ở downstream. Hủy Future không bảo đảm một native call hoặc remote server lập tức dừng; phải hiểu semantics của client library.

## 10. Giới hạn theo từng tài nguyên: bulkhead

Một ứng dụng thường gọi nhiều downstream khác nhau. Nếu tất cả cùng dùng một giới hạn chung, một dependency chậm có thể chiếm hết capacity và làm các dependency khác bị đói tài nguyên.

Bulkhead tách capacity theo tài nguyên hoặc nhóm request:

```mermaid
flowchart TB
    IN[Incoming virtual-thread requests]
    IN --> A[Permit group: Database]
    IN --> B[Permit group: Payment API]
    IN --> C[Permit group: Search API]
    A --> DB[DB pool]
    B --> PAY[Payment service]
    C --> SEARCH[Search service]
```

Ví dụ:

- Database: tối đa số query đồng thời phù hợp connection pool.
- Payment API: concurrency nhỏ, timeout ngắn và rate limit theo quota.
- Search API: capacity riêng, có thể degrade hoặc trả cache khi quá tải.
- CPU transform: executor riêng với số worker gần CPU capacity.

Tách bulkhead giúp một dependency chậm không giữ hết permit của dependency khác. Cần tránh tạo quá nhiều tầng semaphore lồng nhau gây deadlock hoặc giữ permit trong lúc chờ một tài nguyên khác.

### 10.1. Thứ tự lấy nhiều permit

Nếu một task cần hai tài nguyên, ví dụ DB permit và remote API permit, việc lấy theo thứ tự khác nhau giữa các đường code có thể tạo deadlock hoặc giữ tài nguyên lâu.

Nguyên tắc:

- Thiết kế để không cần giữ đồng thời nhiều permit nếu có thể.
- Nếu bắt buộc, quy định một thứ tự lấy permit thống nhất.
- Dùng timeout và cancellation.
- Release trong `finally` theo thứ tự ngược.
- Đo thời gian chờ từng permit để phát hiện nghẽn.

## 11. ThreadLocal và dữ liệu gắn với virtual thread

Virtual threads không được tái sử dụng như worker platform threads trong pool thông thường. Điều đó giúp tránh một số lỗi rò rỉ context giữa hai request khi thread được tái sử dụng, nhưng không có nghĩa `ThreadLocal` miễn phí.

Nếu mỗi virtual thread tạo một `ThreadLocal` giữ request context lớn, object đó tồn tại ít nhất trong thời gian thread còn giữ reference. Với số lượng virtual threads rất lớn, tổng memory có thể đáng kể.

Các lưu ý:

- Tránh đặt connection, buffer lớn hoặc object cache nặng trong `ThreadLocal` của mỗi virtual thread.
- Không dùng `ThreadLocal` để pool tài nguyên đắt tiền theo cách vốn dành cho platform-thread pool.
- Dọn dữ liệu tạm bằng `remove()` khi vòng đời thread dài hơn scope nghiệp vụ.
- Chú ý `InheritableThreadLocal`: giá trị có thể được kế thừa khi tạo virtual thread; việc copy hoặc giữ reference có thể làm tăng memory.
- Dùng cơ chế truyền context rõ ràng hoặc `ScopedValue` khi phù hợp với JDK/API version của dự án.

`ScopedValue` được thiết kế cho dữ liệu gắn với dynamic scope và có semantics khác `ThreadLocal`; khả năng và mức độ ổn định phụ thuộc phiên bản Java đang dùng. Không tự động thay mọi ThreadLocal bằng ScopedValue mà chưa kiểm tra API và lifecycle.

## 12. Pinning và carrier threads

Virtual thread thường unmount khi block ở các thao tác được JVM hỗ trợ. Nhưng có tình huống nó vẫn giữ carrier trong khi chờ, làm giảm số carrier có thể chạy các virtual threads khác.

### 12.1. Pinning trong các phiên bản JDK

Trong JDK 21–23, blocking khi đang giữ intrinsic monitor (`synchronized`) có thể pin virtual thread vào carrier trong một số tình huống. Native/foreign calls cũng có thể giữ virtual thread gắn với carrier.

JDK 24 cải thiện hành vi monitor qua JEP 491, cho phép virtual threads unmount khi bị block trong nhiều trường hợp đang giữ monitor. Tuy nhiên, native/foreign calls và một số tình huống đặc biệt vẫn cần kiểm tra theo JDK cụ thể. Không áp dụng chẩn đoán pinning của JDK 21–23 nguyên xi cho JDK mới hơn.

### 12.2. Tại sao pinning quan trọng?

Nếu nhiều virtual threads cùng pin carrier khi block, scheduler có thể thiếu carrier để chạy các virtual threads khác. Tăng số virtual threads không giải quyết được vấn đề; cần tìm code path giữ carrier và xem có thể rút ngắn critical section hoặc thay đổi native call pattern không.

### 12.3. Cách quan sát

JFR trên các JDK hỗ trợ virtual threads có thể ghi event như `jdk.VirtualThreadPinned`. Event names, thresholds và cấu hình phụ thuộc runtime. Kiểm tra:

```bash
jfr metadata recording.jfr
jfr summary recording.jfr
```

Sau đó in event nếu tồn tại:

```bash
jfr print --events jdk.VirtualThreadPinned recording.jfr
```

Không có event trong recording không chứng minh pinning chưa từng xảy ra; có thể event không được bật, không được hỗ trợ hoặc không vượt threshold ghi nhận.

## 13. Điều chỉnh scheduler không thay thế admission control

HotSpot cung cấp các system properties liên quan virtual-thread scheduler, ví dụ:

- `jdk.virtualThreadScheduler.parallelism`: mức parallelism mục tiêu của scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: giới hạn tối đa carrier pool theo implementation.

Các giá trị mặc định và khả năng điều chỉnh phụ thuộc JDK. Có thể kiểm tra flags/properties của runtime và tài liệu đúng phiên bản trước khi thay đổi.

Tăng parallelism có thể giúp workload CPU-bound sử dụng nhiều core khả dụng hơn nếu trước đó bị giới hạn thấp, nhưng không tạo thêm CPU quota, DB connections hoặc remote API quota. Tăng max pool size cũng không phải cách chung để giải quyết mọi blocking; nó có thể làm tăng số platform threads và native stack.

Hãy phân biệt:

- **Scheduler tuning:** điều chỉnh số carrier có thể thực thi virtual threads.
- **Admission control:** giới hạn số request/task được nhận.
- **Resource concurrency limit:** giới hạn số thao tác đang dùng một resource.
- **Rate limit:** giới hạn tốc độ bắt đầu thao tác.
- **Backpressure:** điều tiết producer khi consumer không xử lý kịp.

Đặt giới hạn ở đúng tầng trước khi cân nhắc scheduler flags.

## 14. Chọn giới hạn theo capacity thực tế

Không có một con số semaphore đúng cho mọi ứng dụng. Capacity nên được xác định từ đo đạc và giới hạn của tài nguyên.

### 14.1. Database

Nếu connection pool có 30 connections, concurrency query tối đa thường không nên vượt đáng kể capacity connection dành cho service đó. Nhưng cũng không nhất thiết dùng hết 30 nếu các ứng dụng khác chia sẻ database hoặc query nặng gây lock/I/O pressure.

Đo:

- Active/idle connections.
- Waiters và connection acquisition time.
- Query latency và database CPU/I/O.
- Transaction duration, lock wait và timeout.
- Throughput và error rate.

### 14.2. Remote API

Dùng quota của provider và latency quan sát được để đặt rate/concurrency limit. Nếu API có quota theo key hoặc tenant, giới hạn cần áp dụng đúng phạm vi đó. Dùng retry có exponential backoff và jitter; không retry ngay đồng loạt khi nhận 429/503.

### 14.3. CPU work

Đo CPU utilization, runnable queue, throughput và tail latency. Dùng executor có worker count và queue hữu hạn cho CPU-bound tasks. Virtual threads có thể giữ cấu trúc code đồng bộ cho request, nhưng phần tính toán nặng vẫn cần bounded parallelism.

### 14.4. Memory

Đo heap occupancy, allocation rate, live set, GC pause, direct buffer usage, native memory và container RSS. Ước lượng memory của một task chờ bằng cách tạo workload đại diện và so sánh heap histogram/JFR allocation; đừng chỉ nhân kích thước stack giả định.

## 15. Ví dụ thiết kế service có giới hạn tài nguyên

Giả sử service nhận request HTTP, mỗi request cần truy vấn database rồi gọi một remote API. Thiết kế cần:

- Giới hạn request đang được nhận.
- Giới hạn số query DB đồng thời.
- Giới hạn remote API theo concurrency và rate.
- Đặt deadline tổng thể.
- Trả lỗi quá tải sớm.
- Đảm bảo permit được release khi exception hoặc cancellation.

Mẫu khái niệm:

```java
final class ResourceLimits {
    final Semaphore requests = new Semaphore(500);
    final Semaphore database = new Semaphore(20);
    final Semaphore remoteApi = new Semaphore(40);
}

final class RequestService {
    private final ResourceLimits limits;

    RequestService(ResourceLimits limits) {
        this.limits = limits;
    }

    Response handle(Request request) throws Exception {
        if (!limits.requests.tryAcquire()) {
            throw new OverloadedException("Too many in-flight requests");
        }

        try {
            Data data;
            if (!limits.database.tryAcquire(150, TimeUnit.MILLISECONDS)) {
                throw new OverloadedException("Database is busy");
            }
            try {
                data = loadFromDatabase(request);
            } finally {
                limits.database.release();
            }

            RemoteResult remote;
            if (!limits.remoteApi.tryAcquire(100, TimeUnit.MILLISECONDS)) {
                throw new OverloadedException("Remote API is busy");
            }
            try {
                remote = callRemote(data);
            } finally {
                limits.remoteApi.release();
            }

            return buildResponse(data, remote);
        } finally {
            limits.requests.release();
        }
    }
}
```

Đây là ví dụ về phạm vi giới hạn, không phải framework HTTP hoàn chỉnh. Trong production, cần bổ sung:

- Deadline còn lại thay vì chỉ timeout riêng từng permit.
- Rate limiter cho quota theo thời gian.
- Connection pool/client timeout riêng cho DB và HTTP.
- Mapping lỗi quá tải thành HTTP status phù hợp.
- Cancellation khi client disconnect hoặc deadline hết.
- Metrics cho thời gian chờ từng permit và số request bị từ chối.
- Cấu hình capacity theo tải thực và tài nguyên dùng chung.

### 15.1. Điểm cần xem lại trong ví dụ

Permit `requests` bao trùm toàn bộ request; permit `database` và `remoteApi` chỉ giữ trong giai đoạn tương ứng. Nhờ vậy, request không chiếm connection permit khi đang gọi remote API. Nếu cần gọi DB và remote API song song, phải thiết kế lại lifecycle và giới hạn từng nhánh.

Semaphore không thay thế timeout trong driver/client. Một query đã lấy permit có thể vẫn treo trong driver nếu driver không có query timeout hoặc cancellation. Hãy cấu hình timeout ở đúng client API.

## 16. Metrics cần theo dõi

Để biết giới hạn đang hoạt động đúng, thu thập metrics theo từng tầng:

| Tầng | Metrics nên theo dõi |
|---|---|
| Ingress/admission | Requests accepted/rejected, in-flight requests, queue depth, queue wait time. |
| Virtual threads | Live/started/terminated virtual threads nếu runtime cung cấp, số task đang chờ, thời gian task sống. |
| Carrier/scheduler | Carrier count, scheduler parallelism, CPU utilization, pinned events, runnable backlog. |
| Semaphore/bulkhead | Permits available, active operations, acquire wait time, timeout/rejection count. |
| Database | Active/idle connections, acquisition wait, query latency, lock wait, timeout. |
| Remote API | In-flight requests, request rate, 429/5xx, retry count, latency. |
| Memory | Heap used/live set, allocation rate, GC pause, direct buffers, native memory, RSS. |
| OS | Open file descriptors/handles, socket count, CPU quota/throttling, context switches. |
| Service | Throughput, error rate, p50/p95/p99 latency, deadline exceeded. |

Đặc biệt, theo dõi **thời gian chờ permit** riêng với **thời gian sử dụng resource**. Nếu query chỉ mất 30 ms nhưng chờ permit 800 ms, bottleneck nằm ở admission/capacity hoặc downstream saturation chứ không nằm ở tốc độ Java code của query.

## 17. Chẩn đoán bằng JFR, thread dump và OS tools

### 17.1. Java Flight Recorder

JFR có thể ghi các event liên quan virtual threads, thread start/end, park, monitor contention, socket/I/O, allocation và CPU samples tùy JDK/profile. Event names và fields thay đổi theo phiên bản; kiểm tra metadata trước khi lọc:

```bash
jfr metadata recording.jfr
jfr summary recording.jfr
```

Một số event có thể hữu ích nếu runtime hỗ trợ:

- `jdk.VirtualThreadStart` và `jdk.VirtualThreadEnd` để xem lifecycle.
- `jdk.VirtualThreadPinned` để điều tra pinning.
- `jdk.ThreadPark` để xem thời gian park.
- `jdk.JavaMonitorEnter` để xem monitor contention.
- `jdk.SocketRead` / `jdk.SocketWrite` để quan sát socket wait nếu được ghi.
- Allocation events và execution samples để xem memory/CPU.

Ví dụ bắt recording:

```bash
jcmd <pid> JFR.start name=virtual-resource-study settings=profile duration=90s filename=virtual-resource-study.jfr
```

Đọc summary và event phù hợp với metadata:

```bash
jfr summary virtual-resource-study.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.ThreadPark,jdk.JavaMonitorEnter virtual-resource-study.jfr
```

Không có event trong file không chứng minh hiện tượng chưa từng xảy ra; event có thể không được bật, không được hỗ trợ hoặc không vượt threshold.

### 17.2. Thread dump

```bash
jcmd <pid> Thread.print -l
```

Thread dump giúp tìm thread đang chờ semaphore/lock, đang ở JDBC/HTTP call, đang chạy CPU loop hoặc bị pin trong một đoạn code. Cách hiển thị virtual threads phụ thuộc JDK. Một số runtime cung cấp thread dump JSON để bao gồm virtual threads; kiểm tra `jcmd <pid> help` và tài liệu đúng phiên bản.

Thread dump là snapshot. Chụp nhiều lần cách nhau một khoảng để xem backlog có tăng và cùng một stack có lặp lại không.

### 17.3. Native memory và OS resources

Trên HotSpot, Native Memory Tracking (NMT) có thể hỗ trợ quan sát một số nhóm native allocations nếu bật từ lúc JVM khởi động:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT có overhead và không bao phủ mọi allocation của native libraries hoặc mọi kernel resource. Dùng thêm công cụ hệ điều hành để xem file descriptors, socket count, process memory và CPU throttling.

### 17.4. Kết hợp metrics thay vì chỉ nhìn số thread

Nếu live virtual-thread count cao, hãy kiểm tra cùng lúc:

- Queue/admission depth.
- Semaphore waiters và permit availability.
- DB connection acquisition wait.
- Remote API latency/rate limit.
- Heap live set và allocation rate.
- Carrier utilization và pinned events.
- Request deadline exceeded và retry rate.

Số virtual threads cao có thể chỉ phản ánh nhiều request đang chờ I/O bình thường. Chỉ khi liên hệ với backlog, memory và latency mới xác định được quá tải.

## 18. Quy trình xử lý khi số virtual threads tăng bất thường

1. **Xác định điểm vào:** request, message, scheduled task hay background producer nào đang tạo virtual threads?
2. **Đo tốc độ đến và tốc độ hoàn thành:** nếu arrival rate cao hơn completion rate, backlog sẽ tăng.
3. **Tìm trạng thái chờ phổ biến:** DB pool, semaphore, socket, monitor, queue hay sleep.
4. **Xác định tài nguyên hữu hạn:** CPU, carrier, connection, file descriptor, remote quota hoặc memory.
5. **Đo thời gian chờ riêng:** queue wait, permit wait, connection acquisition và remote latency.
6. **Đặt admission limit:** giới hạn số request/task được nhận trước khi tạo backlog lớn.
7. **Đặt resource concurrency limit:** bảo vệ DB, API, file hoặc CPU work bằng bulkhead phù hợp.
8. **Đặt queue capacity và overload policy:** block có timeout, reject hoặc shed load.
9. **Đặt deadline và cancellation:** dừng công việc đã hết giá trị, trả permit và đóng resource.
10. **Kiểm tra pinning/ThreadLocal:** tìm carrier bị giữ và object graph bị giữ lâu.
11. **Đo lại cùng workload:** so throughput, p95/p99, memory, error rate và downstream health.

Không giải quyết backlog bằng cách tăng vô hạn carrier count, tăng `-Xmx` hoặc tăng số connection. Trước tiên xác định tài nguyên nào là bottleneck và capacity nào thực sự có thể tăng.

## 19. Bài thực hành: giới hạn một downstream bằng virtual threads

Mục tiêu là cho thấy virtual threads có thể tạo nhiều tác vụ chờ, nhưng semaphore giới hạn số thao tác đồng thời và admission gate giới hạn số task được nhận.

### 19.1. Mã minh họa

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class VirtualResourceLimitDemo {
    private static final Semaphore admission = new Semaphore(200);
    private static final Semaphore database = new Semaphore(20);
    private static final AtomicInteger activeQueries = new AtomicInteger();
    private static final AtomicInteger peakQueries = new AtomicInteger();

    static void handle(int requestId) throws InterruptedException {
        if (!database.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Database is busy");
        }

        try {
            int active = activeQueries.incrementAndGet();
            peakQueries.accumulateAndGet(active, Math::max);
            try {
                // Giả lập một query đang sử dụng connection.
                Thread.sleep(100);
            } finally {
                activeQueries.decrementAndGet();
            }
        } finally {
            database.release();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 1_000; i++) {
                if (!admission.tryAcquire()) {
                    // Quá tải: từ chối hoặc ghi nhận request bị shed.
                    continue;
                }

                int requestId = i;
                try {
                    executor.submit(() -> {
                        try {
                            handle(requestId);
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        } finally {
                            admission.release();
                        }
                    });
                } catch (RuntimeException e) {
                    admission.release();
                    throw e;
                }
            }
        }

        System.out.println("Peak concurrent queries: " + peakQueries.get());
    }
}
```

Trong ví dụ, tối đa 200 task được nhận đồng thời và tối đa 20 task cùng ở vùng giả lập query. Những request vượt admission limit bị bỏ qua để minh họa load shedding; hệ thống thật cần trả status hoặc ghi nhận kết quả từ chối rõ ràng. Executor được đóng khi các task hoàn tất.

### 19.2. Điều cần quan sát

- `peakQueries` không vượt quá 20.
- Admission gate không cho phép hơn 200 task được nhận cùng lúc.
- Nếu query duration tăng, permit wait tăng và có thể xuất hiện timeout.
- Nếu bỏ admission gate nhưng giữ database semaphore, số virtual threads chờ permit có thể tăng theo số request được submit.
- Nếu bỏ cả hai giới hạn, ứng dụng có thể tạo backlog lớn và gây memory pressure.

### 19.3. Mở rộng bài lab

1. Tăng số request và đo số task bị từ chối.
2. Thay `Thread.sleep()` bằng truy vấn DB thật trong môi trường thử nghiệm có quota nhỏ.
3. Ghi JFR để quan sát virtual-thread lifecycle, park và allocation.
4. Đo p95/p99 thời gian chờ permit và thời gian query.
5. Thử thay concurrency limit và queue/admission limit riêng biệt.
6. Thêm deadline tổng thể và hủy task khi request không còn hợp lệ.
7. So sánh CPU-bound workload với I/O-bound workload.

Đây là bài lab về cơ chế giới hạn; không dùng kết quả sleep giả lập làm benchmark throughput của database hoặc HTTP client.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Có thể tạo nhiều virtual threads nên có thể xử lý vô hạn request. | CPU, memory, connection, socket, quota và latency vẫn hữu hạn. |
| Virtual threads không tốn memory. | Chúng tránh native stack cố định riêng nhưng vẫn có object, stack chunks, locals và request state. |
| Một virtual thread luôn chiếm một carrier. | Nó có thể unmount khi block ở operation được hỗ trợ và mount lại sau đó. |
| Tăng carrier parallelism giải quyết DB bottleneck. | Carrier không tạo thêm database connections hoặc năng lực database. |
| Semaphore trong task là đủ để giới hạn toàn hệ thống. | Nếu tạo vô hạn task trước khi acquire, backlog virtual threads vẫn có thể giữ memory; cần admission control. |
| Semaphore thay thế connection pool. | Semaphore chỉ cấp permit; pool quản lý connection lifecycle. |
| Concurrency limit cũng là rate limit. | Một giới hạn số thao tác đồng thời khác giới hạn số thao tác mỗi giây. |
| Queue vô hạn giúp tránh reject request. | Nó trì hoãn quá tải và có thể làm memory tăng đến OOM. |
| Virtual threads làm CPU-bound code nhanh hơn. | CPU-bound throughput vẫn bị giới hạn bởi cores và carrier scheduling. |
| `ThreadLocal` miễn phí vì virtual thread nhẹ. | Nhiều ThreadLocal values có thể giữ lượng lớn object trong heap. |
| Pinning giống nhau ở mọi JDK. | Hành vi monitor pinning thay đổi từ JDK 24; native/foreign calls vẫn cần xem theo version. |
| Không thấy `VirtualThreadPinned` event nghĩa là không pinning. | Event có thể không được hỗ trợ/bật hoặc không vượt threshold. |
| Tăng `-Xmx` luôn giải quyết quá tải. | Native memory, file descriptors, connection pool hoặc remote quota có thể là bottleneck. |
| Timeout riêng cho từng call luôn bảo vệ deadline request. | Tổng các timeout có thể vượt deadline; cần truyền deadline còn lại xuyên suốt pipeline. |

## 21. Checklist thiết kế hệ thống dùng virtual threads

Trước khi triển khai hoặc tăng concurrency, hãy kiểm tra:

1. Request/task được nhận ở đâu và có admission limit chưa?
2. Tốc độ đến tối đa có thể vượt tốc độ hoàn thành trong bao lâu?
3. Mỗi task giữ bao nhiêu heap/native memory trong lúc chờ?
4. Số carrier và CPU quota có phù hợp với phần CPU-bound không?
5. Database connection pool có giới hạn rõ ràng không?
6. Remote API có concurrency limit và rate limit riêng không?
7. Socket, file descriptor, direct buffer và native resource có giới hạn không?
8. Queue có capacity hữu hạn và overload policy không?
9. Semaphore/permit có được lấy đúng phạm vi và release trong mọi đường thoát không?
10. Có timeout, deadline propagation và cancellation không?
11. Có giữ permit khi chờ một tài nguyên khác không cần thiết không?
12. Có ThreadLocal hoặc context object lớn sống quá lâu không?
13. Có pinning hoặc native blocking giữ carrier không?
14. Metrics có phân biệt queue wait, permit wait và resource service time không?
15. Có đo p95/p99, rejection, retry, GC và downstream health trong cùng workload không?

## 22. Tự kiểm tra

**Tình huống 1:** Service tạo 100.000 virtual threads nhưng database pool có 20 connections. Có thể có bao nhiêu truy vấn đang dùng connection cùng lúc?

**Gợi ý:** Không thể suy ra từ số virtual threads; connection pool giới hạn số connection đồng thời, tối đa khoảng 20 nếu tất cả connection dành cho service này và không có giới hạn thấp hơn.

**Tình huống 2:** Đặt semaphore 20 bên trong mỗi task, nhưng server tạo virtual thread cho mọi request không giới hạn. Hệ thống đã được bảo vệ hoàn toàn chưa?

**Gợi ý:** Chưa. Chỉ thao tác được giới hạn; số task chờ semaphore vẫn có thể tăng và giữ memory. Cần admission control/backpressure trước khi tạo backlog.

**Tình huống 3:** Remote API cho tối đa 100 concurrent calls nhưng quota chỉ 30 calls/giây. Cần cơ chế nào?

**Gợi ý:** Dùng concurrency limit và rate limiter riêng; một semaphore không giới hạn tốc độ bắt đầu theo thời gian.

**Tình huống 4:** CPU-bound workload chậm khi số virtual threads tăng. Vì sao?

**Gợi ý:** Nhiều tác vụ runnable vẫn tranh carrier threads và CPU cores; virtual threads không tạo thêm năng lực tính toán.

**Tình huống 5:** Số virtual threads tăng, heap tăng và p99 latency tăng, nhưng carrier utilization không cao. Nên kiểm tra gì?

**Gợi ý:** Các task có thể đang chờ DB, semaphore, socket hoặc remote service; xem queue depth, permit wait, connection acquisition, request state và timeout.

**Tình huống 6:** Một task đã hết deadline nhưng vẫn giữ DB permit. Cần bổ sung gì?

**Gợi ý:** Cancellation/deadline propagation xuống query client và bảo đảm release permit/connection trong `finally` hoặc resource scope.

**Tình huống 7:** Một `ThreadLocal` giữ payload 1 MB cho mỗi virtual thread. Điều gì xảy ra khi có hàng chục nghìn task sống lâu?

**Gợi ý:** Tổng object graph được giữ có thể tạo memory pressure đáng kể dù mỗi virtual thread nhẹ hơn platform thread.

**Tình huống 8:** Tăng `jdk.virtualThreadScheduler.parallelism` có giải quyết remote API 429 không?

**Gợi ý:** Không. 429 là quota/rate issue; cần rate limit, backoff và admission control theo hợp đồng API.

## Kết luận

Virtual threads làm cho việc biểu diễn nhiều tác vụ đồng thời trở nên nhẹ hơn, đặc biệt với workload thường xuyên chờ I/O. Nhưng chúng không làm CPU, carrier, heap, native memory, connection pool, socket, file descriptor hoặc quota của dịch vụ bên ngoài trở nên vô hạn. Thiết kế đúng cần đặt giới hạn ở nhiều tầng: admission control để giới hạn công việc được nhận, bounded queue để giới hạn backlog, semaphore/bulkhead để giới hạn thao tác đang dùng tài nguyên, rate limiter để bảo vệ quota và deadline/cancellation để không giữ tài nguyên quá lâu. Hãy đo thời gian chờ, resource utilization, memory, pinning và tail latency cùng nhau; số virtual threads đơn lẻ không đủ để đánh giá sức khỏe hệ thống.
