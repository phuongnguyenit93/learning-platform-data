# Rò rỉ do ThreadLocal, tác vụ chưa hoàn tất và hàng đợi không giới hạn

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích cách ThreadLocalMap gắn dữ liệu với vòng đời của thread và vì sao thread pool có thể giữ request context sau khi request kết thúc.
- Phân biệt weak key của ThreadLocalMap với strong value và hiểu stale entry có thể tồn tại đến khi cleanup.
- Dùng try/finally để remove hoặc khôi phục ThreadLocal đúng cách, kể cả khi có exception, cancellation và nested scope.
- Nhận diện rủi ro của InheritableThreadLocal và context propagation qua executor.
- Giải thích vì sao task, Future, callback, CompletableFuture chain và queue có thể giữ payload hoặc request graph.
- Phân biệt task đang chạy, task đang chờ, task đã cancel nhưng còn trong scheduler queue và task đã hoàn tất nhưng kết quả vẫn được giữ.
- Nhận diện hàng đợi không giới hạn và tình trạng producer tạo task nhanh hơn consumer xử lý.
- Thiết kế bounded queue, backpressure, rejection, timeout, cancellation và cleanup phù hợp với semantics nghiệp vụ.
- Dùng thread dump, heap dump, Eclipse MAT, JFR và executor metrics để tìm retaining path.
- Xác minh leak bằng workload lặp, lifecycle edge cases và xu hướng heap sau GC.

## 1. Vì sao ThreadLocal, task và queue có thể gây retention?

Java garbage collector thu hồi object khi object không còn reachable theo semantics của reference. Object có thể đã hết ý nghĩa nghiệp vụ nhưng vẫn còn strong reference từ thread, task, Future, callback hoặc queue.

Ba tình huống thường gặp:

1. Request kết thúc nhưng worker thread vẫn giữ ThreadLocal value.
2. Task đã không còn cần chạy nhưng queue hoặc scheduler vẫn giữ task object và dữ liệu task capture.
3. Producer liên tục submit task nhanh hơn tốc độ consumer; queue giữ toàn bộ task đang chờ và payload của chúng.

Ví dụ tổng quát:

```text
GC Root
  |
  +--> Worker Thread
  |      |
  |      +--> ThreadLocalMap
  |               |
  |               +--> RequestContext --> User / Payload / Headers
  |
  +--> Executor
         |
         +--> Work Queue
                 |
                 +--> Runnable --> Request / byte[] / Callback
```

Các reference path này có thể làm heap tăng dù từng request đã trả response hoặc từng task đã bị hủy về mặt nghiệp vụ.

### 1.1. Phân biệt leak, backlog và allocation churn

| Hiện tượng | Dấu hiệu chính | Câu hỏi cần kiểm tra |
|---|---|---|
| ThreadLocal retention | Worker thread giữ value sau khi request kết thúc | Code có remove/restore context không? |
| Task retention | Task hoặc Future giữ payload/callback | Task đã hoàn tất, cancel hay còn chờ? |
| Queue backlog | Queue depth và tuổi task tăng | Producer có nhanh hơn consumer không? |
| Allocation churn | Allocation rate cao nhưng live set sau GC ổn định | Object có được thu hồi nhanh không? |
| Legitimate growth | Cache/queue tăng rồi plateau trong giới hạn | Capacity và lifetime có đúng thiết kế không? |

Heap used cao trước GC không tự chứng minh leak. Cần xem heap after GC, retained heap, queue depth, thread count và thời gian tồn tại của object.

## 2. ThreadLocal hoạt động như thế nào?

### 2.1. Dữ liệu thuộc về thread

`ThreadLocal<T>` cung cấp một giá trị riêng cho mỗi thread. Khi gọi `set(value)`, giá trị được lưu trong cấu trúc ThreadLocalMap gắn với thread hiện tại. Khi gọi `get()`, thread hiện tại đọc value của chính nó.

Ví dụ:

```java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Mỗi thread có thể có value khác nhau cho cùng một instance ThreadLocal. ThreadLocal không phải một map dùng chung theo request; nó là cách gắn state vào thread.

### 2.2. ThreadLocalMap nằm trên thread

Về khái niệm, đường reference là:

```text
GC Root
  |
  v
Thread
  |
  v
ThreadLocalMap
  |
  v
Entry
  |       \
  |        \ weak reference
  |         \----> ThreadLocal key
  v
Value
  |
  v
RequestContext
```

ThreadLocalMap là implementation nội bộ của JDK. Không nên phụ thuộc vào chi tiết nội bộ như API công khai; nhưng hiểu reference path này giúp đọc heap dump và giải thích retention.

Thread thường sống lâu hơn request trong server. Nếu worker thread được tái sử dụng, ThreadLocal value có thể tồn tại giữa hai lần thực thi task.

### 2.3. Vì sao thread pool làm vấn đề nghiêm trọng hơn?

Thread pool tạo một số worker thread và tái sử dụng chúng cho nhiều task. Khi một task kết thúc, worker không nhất thiết kết thúc; nó quay lại chờ task tiếp theo.

Nếu task A đặt RequestContext rồi không remove, worker có thể giữ context của A trong lúc xử lý task B hoặc lúc idle. Context đó có thể chứa:

- Request object và body.
- User/session/security context.
- Trace/span data.
- Header map.
- Entity graph.
- Buffer hoặc payload lớn.

Nếu mỗi worker giữ một context lớn, số lượng object có thể không tăng theo mọi request nhưng vẫn giữ một lượng memory đáng kể. Nếu task tiếp tục ghi đè các ThreadLocal khác nhau hoặc có nhiều ThreadLocal key, retention có thể tăng thêm.

### 2.4. Thread kết thúc và ThreadLocal value

Khi thread kết thúc và không còn reference tới thread, ThreadLocalMap cùng các value chỉ được giữ qua thread đó có thể trở thành unreachable. Tuy nhiên, trong thread pool, worker thường sống trong thời gian dài nên không thể dựa vào thread termination để cleanup theo request.

Đừng coi việc thread pool shutdown là cơ chế cleanup bình thường cho request-scoped state. Cleanup phải diễn ra tại ranh giới task.

## 3. Weak key không có nghĩa value tự biến mất ngay

### 3.1. ThreadLocalMap dùng weak key

Trong implementation HotSpot/OpenJDK phổ biến, entry của ThreadLocalMap giữ key bằng weak reference và giữ value bằng strong reference.

Điều này có nghĩa nếu ứng dụng không còn strong reference tới instance ThreadLocal, key có thể bị GC. Nhưng value vẫn được entry giữ mạnh cho tới khi stale entry được phát hiện và dọn khỏi map.

```text
Long-lived Worker Thread
  |
  v
ThreadLocalMap
  |
  v
Entry
  |             \
  |              \ weak key --> ThreadLocal (đã bị GC)
  v
Large RequestContext
  |
  v
Large Payload
```

Stale entry có thể giữ value lâu hơn dự kiến nếu thread vẫn sống và không có thao tác cleanup nào chạm tới vùng entry đó.

### 3.2. Cleanup stale entry là opportunistic

ThreadLocalMap có các đường dọn stale entry trong một số thao tác như set/get/remove và resize. Không nên giả định mọi stale entry được dọn ngay khi key bị GC.

Đặc biệt, một thread idle lâu có thể giữ stale value trong ThreadLocalMap cho tới khi có thao tác liên quan hoặc thread kết thúc.

Giải pháp đúng là quản lý lifecycle của ThreadLocal value rõ ràng, gọi remove() khi scope kết thúc, không dựa vào việc key trở thành weakly reachable.

### 3.3. Value giữ ngược key

Nếu value trực tiếp hoặc gián tiếp tham chiếu tới ThreadLocal key, việc key là weak reference không giúp giải phóng key như mong muốn vì value vẫn reachable qua entry.

Mẫu khái niệm:

```text
Thread
  -> ThreadLocalMap
      -> Entry
          -> strong value
              -> ThreadLocal key
```

Hãy kiểm tra object graph của value. Tuy nhiên, trong phần lớn ứng dụng, cách xử lý đơn giản vẫn là remove value khi scope kết thúc và tránh để ThreadLocal tồn tại ngoài lifecycle cần thiết.

## 4. Cleanup ThreadLocal đúng cách

### 4.1. Dùng try/finally

Mẫu cơ bản:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();

void handle(Request request) {
    CONTEXT.set(RequestContext.from(request));
    try {
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

finally chạy khi block kết thúc bình thường hoặc do exception. Đây là nơi phù hợp để cleanup state gắn với task.

Không đặt remove() chỉ ở cuối happy path:

```java
void handle(Request request) {
    CONTEXT.set(RequestContext.from(request));
    process(request);
    CONTEXT.remove(); // Có thể không chạy nếu process ném exception.
}
```

Nếu process() ném exception, worker vẫn quay về pool và value có thể bị giữ.

### 4.2. Restore giá trị trước đó trong nested scope

Có tình huống một method lồng nhau tạm thời thay context. Nếu method con luôn gọi remove, nó có thể xóa context hợp lệ của method cha.

Dùng save/restore:

```java
void withContext(RequestContext next, Runnable action) {
    RequestContext previous = CONTEXT.get();
    CONTEXT.set(next);
    try {
        action.run();
    } finally {
        if (previous == null) {
            CONTEXT.remove();
        } else {
            CONTEXT.set(previous);
        }
    }
}
```

Ví dụ này giả định null biểu thị không có context. Nếu null là một value hợp lệ, cần biểu diễn trạng thái presence riêng. Cũng cần cân nhắc chi phí tạo context và semantics khi action lồng nhau.

### 4.3. Đóng gói scope để giảm quên cleanup

Có thể tạo helper AutoCloseable:

```java
final class ContextScope implements AutoCloseable {
    private final RequestContext previous;

    ContextScope(RequestContext next) {
        previous = CONTEXT.get();
        CONTEXT.set(next);
    }

    @Override
    public void close() {
        if (previous == null) {
            CONTEXT.remove();
        } else {
            CONTEXT.set(previous);
        }
    }
}
```

Sử dụng:

```java
try (ContextScope ignored = new ContextScope(context)) {
    processRequest();
}
```

Đây là một pattern minh họa. Trong code production, cần xử lý rõ trường hợp context null, nesting, thread confinement và exception trong quá trình restore.

### 4.4. Cleanup nhiều ThreadLocal

Nếu một task đặt nhiều ThreadLocal, mỗi value cần được cleanup. Có thể tập trung cleanup trong một context holder hoặc task decorator.

Ví dụ wrapper:

```java
Runnable contextual(Runnable task, RequestContext context) {
    return () -> {
        RequestContext previous = CONTEXT.get();
        CONTEXT.set(context);
        try {
            task.run();
        } finally {
            if (previous == null) {
                CONTEXT.remove();
            } else {
                CONTEXT.set(previous);
            }
        }
    };
}
```

Wrapper phải khôi phục trạng thái trước đó thay vì luôn xóa nếu task có thể chạy trong một scope lồng nhau. Không chia sẻ mutable context giữa nhiều thread nếu không có đồng bộ phù hợp.

## 5. InheritableThreadLocal và context propagation

### 5.1. Khác biệt với ThreadLocal

InheritableThreadLocal có thể truyền giá trị từ thread cha sang thread con khi thread con được tạo. Đây không phải cơ chế tự động truyền context cho từng task trong một thread pool.

Thread pool thường tạo worker một lần rồi tái sử dụng. Nếu worker được tạo khi context đang được đặt, worker có thể nhận giá trị tại thời điểm tạo; các task sau đó không nhất thiết nhận context mới nhất từ submitter.

### 5.2. Rủi ro trong thread pool

Các vấn đề thường gặp:

- Worker được tạo trong một request nên giữ context từ request đó.
- Task sau chạy trên worker nhưng nhìn thấy context cũ.
- Mutable object được chia sẻ qua các thread.
- Context không được cleanup ở worker.
- Context được copy nông nên các object con vẫn dùng chung.

Đừng dùng InheritableThreadLocal để truyền request context vào executor nếu không hiểu thời điểm tạo worker và semantics copy.

### 5.3. Truyền context tường minh

Các lựa chọn:

- Truyền context qua tham số method.
- Bọc Runnable/Callable bằng task decorator có save/restore.
- Dùng context propagation mechanism của framework với cleanup được xác định.
- Dùng API scope/context phù hợp với JDK và framework đang triển khai.

Truyền tường minh giúp dependency dễ nhìn và ít phụ thuộc thread scheduling. Nếu dùng context propagation tự động, kiểm tra cả submit, execute, cancel, exception và nested task.

### 5.4. Virtual threads

Virtual thread thường được tạo cho một task và kết thúc sau khi task hoàn thành, vì vậy vòng đời ThreadLocal gắn với virtual thread có thể gần với task hơn so với worker platform thread tái sử dụng.

Tuy nhiên:

- ThreadLocal value vẫn sống suốt lifetime của virtual thread.
- Một lượng lớn virtual thread cùng giữ context lớn có thể tạo memory pressure.
- Dùng ThreadLocal để lưu object graph nặng trong hàng trăm nghìn virtual thread có thể tốn heap đáng kể.
- Context cần truyền giữa các thread vẫn phải có semantics rõ ràng.

Virtual threads không tự giải quyết mọi vấn đề retention. Hãy chỉ lưu state cần thiết và giải phóng resource đúng scope.

## 6. Task và callback giữ object như thế nào?

### 6.1. Runnable/Callable capture dữ liệu

Task thường capture biến từ scope tạo task:

```java
executor.submit(() -> {
    process(request, largePayload);
});
```

Lambda có thể giữ request và largePayload cho tới khi task được thực thi và các reference liên quan được giải phóng. Nếu queue chậm drain, toàn bộ payload có thể nằm trong heap cùng task.

Một task nhỏ về code có thể giữ object graph lớn vì captured object tham chiếu tới nhiều object khác.

### 6.2. Task giữ outer instance

Một inner class hoặc lambda dùng field instance có thể giữ this:

```java
final class ReportService {
    private final LargeReportModel model;

    void schedule(Executor executor) {
        executor.execute(() -> model.generate());
    }
}
```

Task có thể giữ ReportService và model. Nếu executor sống lâu và queue giữ task, service/model có thể sống lâu hơn component lifecycle.

Nếu task chỉ cần một ID hoặc snapshot nhỏ, capture đúng dữ liệu cần thiết thay vì toàn bộ request hoặc component.

### 6.3. Future giữ kết quả

Future có thể được giữ trong collection, field hoặc registry. Khi task hoàn tất, Future có thể vẫn giữ result hoặc exception object cho tới khi Future không còn reachable.

Ví dụ:

```java
List<Future<LargeResult>> completed = new ArrayList<>();

for (Callable<LargeResult> task : tasks) {
    completed.add(executor.submit(task));
}
```

Nếu completed list không được clear hoặc loại bỏ Future sau khi lấy kết quả, result có thể bị giữ theo Future.

Kiểm tra:

- Future có được remove sau khi xử lý?
- Kết quả có được lưu ở nơi khác rồi không?
- Có giữ exception với stack trace lớn không?
- Registry lưu Future có lifecycle rõ không?
- Cancellation có thực sự dừng công việc hay chỉ đánh dấu trạng thái?

### 6.4. CompletableFuture chain

Callback trong thenApply, thenAccept, whenComplete, handle hoặc các stage khác có thể capture object cần dùng sau này.

Một chain chưa hoàn tất có thể giữ:

- Callback/lambda.
- Context được capture.
- Kết quả stage trước.
- Future/Completion object.
- Object liên quan đến request.

Nếu một upstream stage không bao giờ complete vì remote call bị treo hoặc timeout không được áp dụng, downstream chain có thể tồn tại lâu hơn dự kiến.

Đặt timeout/cancellation phù hợp, giải phóng registry entry và tránh capture object lớn nếu callback chỉ cần identifier.

### 6.5. Task retry và dead-letter queue

Retry queue có thể giữ task và payload qua nhiều lần retry. Nếu retry vô hạn hoặc delay quá dài, payload có thể tồn tại lâu.

Dead-letter queue trong memory cũng cần giới hạn và retention policy. Nếu cần lưu lâu dài, cân nhắc external durable storage thay vì giữ mọi payload trong heap.

## 7. Hàng đợi không giới hạn và backlog growth

### 7.1. Queue là một owner của task

Queue giữ reference tới phần tử đang chờ. Task giữ reference tới captured state. Vì vậy, retained graph có thể lớn hơn nhiều so với shallow size của queue node.

```text
GC Root
  |
  v
Executor
  |
  v
Work Queue
  |
  +--> Task A --> Request A --> Payload A
  |
  +--> Task B --> Request B --> Payload B
  |
  +--> Task C --> Request C --> Payload C
```

Khi queue depth tăng, retained heap của queue có thể tăng theo số task và payload.

### 7.2. Producer nhanh hơn consumer

Gọi:

- λ (lambda) là tốc độ task được submit mỗi giây.
- μ (mu) là tốc độ task được xử lý xong mỗi giây.

Nếu λ lớn hơn μ trong thời gian kéo dài, queue depth có xu hướng tăng. Nếu tải đến trung bình vượt năng lực xử lý, queue không thể tự ổn định.

Nếu λ thấp hơn μ trong dài hạn, queue có thể drain sau burst, nhưng vẫn cần capacity đủ cho burst và giới hạn latency.

Điều cần theo dõi không chỉ là queue depth hiện tại mà còn:

- Enqueue/dequeue rate.
- Queue depth theo thời gian.
- Tuổi task cũ nhất.
- Task execution duration.
- Active worker count.
- Rejection count.
- Payload size distribution.
- Downstream latency và error rate.

### 7.3. LinkedBlockingQueue mặc định không bounded theo nhu cầu ứng dụng

Ví dụ:

```java
ExecutorService executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<>()
);
```

Constructor LinkedBlockingQueue() sử dụng capacity mặc định rất lớn (Integer.MAX_VALUE). Trong thực tế, heap hoặc memory limit sẽ cạn trước khi đạt capacity này.

Vì queue không gây rejection sớm, ứng dụng có thể tiếp tục nhận request trong khi task chờ ngày càng lâu và giữ nhiều payload.

### 7.4. Bounded queue

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        16,
        30L,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(500),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Queue giới hạn 500 task. Khi worker và queue đều bận, executor áp dụng rejection policy.

Các giá trị 8, 16, 500 chỉ là ví dụ. Capacity cần dựa trên:

- Kích thước task/payload.
- Heap budget.
- Thời gian chờ tối đa.
- Throughput và service time.
- Số worker phù hợp CPU/I/O.
- Downstream capacity.
- Mức burst được chấp nhận.

Bounded queue biến tăng trưởng vô hạn thành một điểm kiểm soát rõ ràng. Nhưng cần xử lý rejection theo semantics nghiệp vụ.

## 8. Backpressure và rejection policy

### 8.1. AbortPolicy

AbortPolicy ném RejectedExecutionException khi không thể nhận thêm task. Caller phải xử lý: trả lỗi, retry có giới hạn, ghi nhận metric hoặc chuyển sang cơ chế khác.

Không để exception bị nuốt mà không có log/metric, vì sẽ khó phát hiện overload.

### 8.2. CallerRunsPolicy

CallerRunsPolicy chạy task trên thread submitter trong một số trường hợp executor chưa shutdown. Điều này có thể tạo backpressure vì submitter phải tự thực hiện công việc.

Cần cân nhắc:

- Submitter có phải request thread không?
- Task có blocking I/O hoặc giữ lock không?
- Chạy inline có làm tăng request latency?
- Có nguy cơ deadlock hoặc reentrancy không?
- Hành vi khi executor đã shutdown ra sao?

Đây không phải lựa chọn mặc định cho mọi hệ thống.

### 8.3. DiscardPolicy và DiscardOldestPolicy

Hai policy này có thể loại bỏ task. Chỉ dùng khi task có thể mất theo semantics được chấp thuận, ví dụ refresh có thể chạy lại hoặc cập nhật telemetry không quan trọng.

Không dùng để xử lý task giao dịch, thanh toán, gửi email bắt buộc hoặc công việc cần đảm bảo durability nếu chưa có cơ chế lưu bền và retry.

DiscardOldestPolicy có thể loại task cũ nhất khỏi queue để nhận task mới; điều này có thể làm mất công việc quan trọng và không đảm bảo công bằng.

### 8.4. Backpressure ở tầng ứng dụng

Ngoài executor rejection, có thể:

- Giới hạn request concurrency bằng semaphore/bulkhead.
- Giảm tốc producer khi queue vượt watermark.
- Dùng bounded channel hoặc reactive demand.
- Từ chối request sớm với mã lỗi phù hợp.
- Persist công việc vào broker/durable queue khi cần.
- Tách workload theo tenant/priority để tránh một nhóm chiếm hết capacity.

Backpressure phải được lan truyền tới nơi tạo tải. Nếu chỉ thêm queue ở tầng khác, backlog có thể chuyển chỗ chứ không biến mất.

### 8.5. Timeout và deadline

Task chờ quá lâu có thể đã mất giá trị khi bắt đầu chạy. Đính kèm deadline hoặc expiry metadata để bỏ qua task đã quá hạn nếu semantics cho phép.

Timeout không tự động giải phóng mọi reference. Cần cleanup queue, Future, registry và callback sau khi timeout.

## 9. Cancellation, scheduled task và queue retention

### 9.1. Cancel không đồng nghĩa object biến mất ngay

Future.cancel() thay đổi trạng thái Future và có thể yêu cầu interrupt task đang chạy. Nhưng cancellation không đảm bảo code task dừng ngay; task phải hợp tác với interrupt hoặc cancellation token.

Task đang chạy có thể tiếp tục giữ stack locals và captured objects cho tới khi nó kết thúc.

Task đang chờ có thể vẫn còn trong queue tùy executor và implementation.

### 9.2. ScheduledThreadPoolExecutor

ScheduledThreadPoolExecutor giữ delayed task trong delay queue. Theo mặc định, một task đã cancel nhưng chưa đến thời điểm delay có thể còn nằm trong queue cho tới khi đến hạn và được xử lý.

Có thể cấu hình:

```java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

scheduler.setRemoveOnCancelPolicy(true);
```

setRemoveOnCancelPolicy(true) yêu cầu scheduler loại cancelled task khỏi queue ngay khi có thể, giúp giảm retention của delayed tasks. Kiểm tra JDK/runtime và chính sách sử dụng thực tế.

### 9.3. purge()

Một số executor hỗ trợ purge() để loại bỏ cancelled task khỏi queue. Đây có thể là công cụ cleanup, nhưng gọi thường xuyên với queue lớn cũng có chi phí.

Ưu tiên cấu hình remove-on-cancel khi phù hợp và theo dõi queue size/cancelled task count. Không dùng purge để che việc tạo task vô hạn.

### 9.4. shutdown và shutdownNow

- shutdown() ngừng nhận task mới nhưng cho phép task đã submit tiếp tục chạy.
- shutdownNow() yêu cầu dừng task đang chạy và trả về danh sách task chưa bắt đầu trong queue; nó không đảm bảo task đang chạy đã dừng.

Caller cần xem danh sách task được trả về và giải phóng registry/reference do ứng dụng giữ. Cũng cần await termination trong thời hạn phù hợp và xử lý interrupt đúng cách.

### 9.5. Future registry

Nếu component giữ map Future theo task ID, phải remove Future khi task hoàn tất hoặc bị cancel. Callback hoàn tất có thể là nơi cleanup registry.

Chỉ minh họa việc đăng ký:

```java
Future<?> future = executor.submit(task);
futures.put(taskId, future);
```

Trong triển khai thực tế cần xử lý race giữa task hoàn tất rất nhanh và thao tác put vào registry. Có thể dùng FutureTask/wrapper hoặc abstraction quản lý lifecycle để bảo đảm entry không bị sót.

## 10. Chẩn đoán bằng thread dump và heap dump

### 10.1. Thread dump

Thread dump cho biết snapshot thread, state và stack. Có thể dùng:

```bash
jcmd <pid> Thread.print
```

Tìm:

- Worker thread đang RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING.
- Stack có ThreadLocal.get, ThreadPoolExecutor, FutureTask, queue take/poll hoặc scheduler.
- Nhiều worker đang chạy cùng loại task lâu.
- Worker idle nhưng giữ context hoặc thread local state.
- Thread pool queue không hiển thị đầy đủ object graph trong thread dump; cần executor metrics/heap dump.

Thread dump là snapshot. Một worker WAITING trên queue không chứng minh không có retention; ThreadLocalMap vẫn có thể giữ value khi worker idle.

### 10.2. Heap dump và MAT

Dùng heap dump khi cần xác định object graph:

```bash
jcmd <pid> GC.heap_dump /secure-dumps/thread-retention.hprof
```

Trong Eclipse MAT:

1. Mở Histogram và tìm RequestContext, task class, FutureTask, payload, byte[] và wrapper.
2. Mở Dominator Tree, sắp xếp theo retained heap.
3. Tìm worker Thread hoặc executor queue đang dominate object graph.
4. Chọn instance và xem Paths to GC Roots.
5. Lần reference từ Thread tới ThreadLocalMap/Entry/value.
6. Lần reference từ Executor tới WorkQueue/task/captured fields.
7. Xác định component chịu trách nhiệm cleanup.

Không kết luận từ tên class đơn lẻ. Cần xác nhận field path và owner trong source/application lifecycle.

### 10.3. JFR và allocation/park events

JFR giúp xác định khi nào workload tăng và task/thread hoạt động ra sao. Tùy JDK/settings, xem:

- Allocation samples để tìm RequestContext, task wrapper hoặc payload được tạo nhiều.
- ThreadPark để thấy thread chờ synchronizer/queue.
- Execution samples để tìm task xử lý CPU lâu.
- Socket/File I/O để phát hiện downstream operation làm worker bị giữ lâu.
- GC events và heap summary để liên hệ allocation/backlog với GC pressure.

JFR allocation sampling cho biết nơi tạo object, heap dump cho biết ai giữ object. Cần kết hợp cả hai nếu muốn phân biệt allocation hot path với retention owner.

### 10.4. Executor metrics

Nên expose metrics cho từng executor:

| Metric | Ý nghĩa |
|---|---|
| Pool size | Số worker hiện tại |
| Active count | Số worker đang thực thi task |
| Queue size | Số task đang chờ |
| Queue remaining capacity | Capacity còn lại |
| Completed task count | Số task hoàn tất |
| Rejected count | Số task bị từ chối |
| Oldest task age | Tuổi của task chờ lâu nhất |
| Task duration | Phân bố thời gian thực thi |
| In-flight count | Task đang chạy hoặc chờ |
| Cancelled task count | Task bị cancel |

Queue size đơn lẻ không đủ. Queue có thể thấp nhưng task đang chạy bị treo; hoặc queue lớn tạm thời trong burst rồi drain nhanh. Theo dõi trend và oldest age.

## 11. Quy trình điều tra ThreadLocal retention

1. **Xác nhận triệu chứng:** heap after GC tăng, worker thread sống lâu hoặc RequestContext còn nhiều sau request.
2. **Thu baseline:** thread count, pool size, request rate, heap, GC và queue metrics.
3. **Tạo heap dump:** trong cửa sổ có retention, bảo vệ file và kiểm tra disk space.
4. **Tìm object:** histogram theo RequestContext, payload, session hoặc buffer.
5. **Mở dominator:** xem Thread/ThreadLocalMap có giữ vùng object lớn không.
6. **Lần path:** xác định worker thread, ThreadLocal entry, value và field nghiệp vụ.
7. **Kiểm tra code:** mọi set có remove/restore trong finally không?
8. **Kiểm tra nested scope:** helper có xóa context của caller không?
9. **Kiểm tra context propagation:** executor decorator, InheritableThreadLocal hoặc framework interceptor có cleanup không?
10. **Sửa lifecycle:** remove/restore đúng ranh giới task và tránh giữ object graph lớn.
11. **Lặp workload:** gửi request, kết thúc request, chờ worker idle và kiểm tra retained heap.
12. **Xác minh:** số context sống giảm về mức dự kiến qua nhiều chu kỳ.

## 12. Quy trình điều tra task và queue retention

1. **Quan sát queue:** queue depth, remaining capacity, oldest task age và rejection rate.
2. **So sánh throughput:** enqueue rate với completion/dequeue rate.
3. **Kiểm tra payload:** task capture object nào, payload size bao nhiêu?
4. **Xác định trạng thái:** queued, running, completed, cancelled hay delayed?
5. **Thu thread dump:** tìm worker bị block, I/O hoặc CPU-bound.
6. **Thu heap dump:** tìm executor, queue, task, Future và retained graph.
7. **Kiểm tra cancellation:** task đã cancel có bị giữ trong scheduler queue không?
8. **Kiểm tra registry:** Future/task ID có được remove khi complete/cancel không?
9. **Thiết kế bound:** queue capacity, concurrency, timeout và rejection policy.
10. **Sửa backpressure:** lan truyền giới hạn tới producer.
11. **Kiểm thử burst và downstream slowdown:** đo queue age, memory và rejection.
12. **Xác minh:** queue drain sau burst và retained heap không tăng qua chu kỳ.

## 13. Ví dụ điều tra: ThreadLocal giữ request context

Một API server dùng fixed thread pool. Sau vài giờ, heap after GC tăng và MAT cho thấy nhiều RequestContext còn sống dù request tương ứng đã kết thúc.

### Bước 1: Histogram

Histogram có nhiều RequestContext, UserSession và byte[]. Số lượng tăng theo số request đã xử lý.

### Bước 2: Dominator Tree

Dominator tree cho thấy một nhóm worker Thread giữ các RequestContext thông qua ThreadLocalMap.

### Bước 3: Path to GC Roots

```text
GC Root
  -> Worker Thread
  -> threadLocals
  -> ThreadLocalMap.Entry
  -> RequestContext
  -> UserSession
  -> byte[]
```

Worker vẫn sống vì thuộc thread pool. ThreadLocal value giữ context sau khi request kết thúc.

### Bước 4: Kiểm tra code

Một nhánh xử lý exception gọi CONTEXT.set() nhưng không chạy remove() vì cleanup chỉ đặt ở cuối happy path.

### Bước 5: Sửa và xác minh

Chuyển cleanup vào finally, thêm test cho exception và cancellation. Chạy lại cùng tải, đợi worker idle rồi chụp heap dump. Số RequestContext retained dưới ThreadLocalMap giảm về mức dự kiến.

Bài học: thread pool worker có lifetime dài; request context phải có scope ngắn và cleanup bắt buộc ở ranh giới task.

## 14. Ví dụ điều tra: hàng đợi giữ payload

Một service nhận upload và submit task xử lý ảnh vào executor. Downstream storage chậm khiến worker xử lý chậm hơn tốc độ submit.

### Bước 1: Metrics

Queue size tăng liên tục, oldest task age vượt deadline và heap after GC tăng. Rejection count bằng zero vì queue không bounded.

### Bước 2: JFR và thread dump

JFR cho thấy worker dành nhiều thời gian trong socket write/read. Thread dump cho thấy phần lớn worker chờ I/O downstream.

### Bước 3: Heap dump

MAT cho thấy executor work queue giữ hàng chục nghìn task. Mỗi task capture upload request và byte array payload.

### Bước 4: Sửa capacity

Đặt bounded queue theo memory budget, concurrency phù hợp và rejection/backpressure policy. Request không thể được nhận thì trả trạng thái overload hoặc ghi vào durable queue đã được thiết kế.

### Bước 5: Xác minh

Tái hiện downstream slowdown. Queue không vượt capacity, rejection/backpressure được ghi nhận, oldest task age bị giới hạn và heap after GC ổn định. Sau khi downstream phục hồi, queue drain.

Bài học: queue backlog là retention có thể đo và dự báo. Tăng heap hoặc queue capacity chỉ trì hoãn OOM nếu throughput vẫn thấp hơn arrival rate.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| ThreadLocal tự cleanup khi method kết thúc | Value gắn với thread, không gắn với lexical method scope |
| Weak key nghĩa value được GC ngay | Entry vẫn giữ value mạnh cho tới khi stale entry được cleanup |
| Thread pool worker kết thúc sau mỗi task | Worker thường được tái sử dụng qua nhiều task |
| InheritableThreadLocal truyền context cho từng task | Nó kế thừa khi tạo thread, không phải khi submit từng task |
| Virtual thread loại bỏ mọi ThreadLocal leak | Value vẫn sống trong lifetime của virtual thread |
| Future hoàn tất thì không còn giữ kết quả | Future còn reachable có thể giữ result/exception |
| Cancel bảo đảm task dừng ngay | Task đang chạy phải hợp tác với interrupt/cancellation |
| Cancel scheduled task luôn remove khỏi queue | Scheduled task đã cancel có thể còn trong delay queue tùy policy |
| shutdownNow bảo đảm mọi task đã dừng | Nó yêu cầu interrupt và trả task chưa bắt đầu; task đang chạy có thể tiếp tục |
| LinkedBlockingQueue mặc định là bounded nhỏ | Constructor không truyền capacity dùng capacity rất lớn |
| Queue lớn chỉ làm tăng latency | Queue giữ task và payload, có thể làm heap cạn |
| Tăng worker luôn giải quyết backlog | Có thể làm downstream quá tải hoặc tăng memory/thread contention |
| CallerRunsPolicy luôn an toàn | Có thể block submitter, làm tăng latency hoặc gây reentrancy/deadlock |
| Heap dump cho biết mọi native memory | Heap dump mô tả Java heap; cần NMT/OS metrics cho native memory |
| Thread dump idle nghĩa worker không giữ object | Thread WAITING vẫn có thể giữ ThreadLocal value |

## 16. Checklist phòng ngừa

- [ ] Mọi ThreadLocal set đều có remove hoặc restore trong finally.
- [ ] Nested context scope bảo toàn giá trị của caller.
- [ ] Task decorator cleanup context trên mọi nhánh complete/exception/cancel.
- [ ] InheritableThreadLocal không được dùng như cơ chế propagation cho thread pool nếu chưa hiểu semantics.
- [ ] Request context không chứa payload lớn nếu task chỉ cần identifier.
- [ ] Mọi executor có queue capacity và rejection/backpressure policy được xác định.
- [ ] Queue depth, oldest task age, active worker và rejection được đo.
- [ ] Future registry được cleanup sau completion/cancellation.
- [ ] Scheduled executor có remove-on-cancel policy khi phù hợp.
- [ ] Retry/dead-letter queue có bound và retention policy.
- [ ] shutdown và shutdownNow có quy trình await/cleanup task rõ ràng.
- [ ] Có test cho exception, timeout, cancellation, disconnect và downstream slowdown.
- [ ] Có workload lặp để xác minh retained heap plateau.

## 17. Tự kiểm tra sau bài học

1. ThreadLocalMap gắn với object nào?
2. Vì sao thread pool có thể giữ request context sau khi request kết thúc?
3. ThreadLocalMap dùng weak key và strong value có ý nghĩa gì?
4. Stale ThreadLocal entry được cleanup khi nào?
5. Vì sao cleanup phải nằm trong finally?
6. Khi nào cần restore context thay vì remove?
7. InheritableThreadLocal khác ThreadLocal ra sao trong thread pool?
8. Virtual threads có loại bỏ nhu cầu cleanup ThreadLocal không?
9. Lambda hoặc Callable có thể giữ object graph nào?
10. Future có thể giữ result/exception sau khi task hoàn tất ra sao?
11. Vì sao cancellation không bảo đảm task đang chạy kết thúc ngay?
12. ScheduledThreadPoolExecutor có thể giữ cancelled task thế nào?
13. Queue không giới hạn gây retention và OOM ra sao?
14. Quan hệ giữa arrival rate, service rate và queue depth là gì?
15. Khi nào dùng AbortPolicy, CallerRunsPolicy hoặc durable queue?
16. Dùng MAT, JFR và thread dump để phân biệt ThreadLocal retention với queue backlog thế nào?

## Tài liệu tham khảo

- [ThreadLocal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html)
- [InheritableThreadLocal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [ThreadPoolExecutor API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [ScheduledThreadPoolExecutor API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledThreadPoolExecutor.html)
- [Future API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [Java jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Ghi nhớ

ThreadLocal value thuộc về thread và có thể sống qua nhiều task nếu worker được tái sử dụng. ThreadLocalMap dùng weak key nhưng strong value; stale entry có thể giữ value cho tới khi cleanup, vì vậy mỗi task cần remove hoặc restore context trong finally. InheritableThreadLocal kế thừa khi thread được tạo, không tự truyền context theo từng task. Runnable, Callable, Future và callback có thể giữ request/payload; queue và scheduler có thể giữ task đang chờ hoặc task đã cancel. Queue không giới hạn cho phép backlog tăng khi arrival rate vượt service rate, kéo theo retained heap và OOM. Dùng bounded queue, backpressure, timeout, cancellation và lifecycle cleanup phù hợp. Kết hợp executor metrics, thread dump, heap dump/MAT và JFR để tìm owner, sau đó xác minh bằng workload lặp và nhiều snapshot.
