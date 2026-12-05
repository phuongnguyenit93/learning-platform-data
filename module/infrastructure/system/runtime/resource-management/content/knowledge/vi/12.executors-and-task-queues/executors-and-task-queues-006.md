# Caller-runs và tác động đến thread gửi tác vụ

`CallerRunsPolicy` là một rejection policy của `ThreadPoolExecutor`. Khi executor không thể nhận thêm task, policy này có thể chạy task ngay trên thread đã gọi `execute()` hoặc `submit()`. Cách xử lý đó tạo backpressure tự nhiên: thread gửi task phải dành thời gian thực hiện công việc thay vì tiếp tục gửi thêm.

Tuy nhiên, task bị từ chối sẽ chạy trong ngữ cảnh của caller. Nếu caller là request thread, event loop, scheduler, thread đang giữ lock hoặc thread đang nằm trong transaction, việc chạy task đồng bộ có thể làm thay đổi latency và hành vi của cả thành phần đó. `CallerRunsPolicy` cũng không phải giới hạn cứng tổng concurrency: khi nhiều caller cùng gửi task, nhiều task bị từ chối có thể chạy đồng thời trên chính các caller khác nhau.

Muốn dùng policy này an toàn, cần hiểu chính xác lúc nào nó được kích hoạt, thread nào thực thi task, caller phải giữ những tài nguyên gì trong thời gian đó và điều gì xảy ra khi executor đã shutdown.

## 1. Rejection xảy ra khi nào?

`ThreadPoolExecutor` quản lý worker và hàng đợi task. Khi gọi `execute()`, executor cố gắng đưa task vào worker hoặc queue theo trạng thái và cấu hình hiện tại. Rejection có thể xảy ra khi:

- Executor đang chạy, số worker đã đạt `maximumPoolSize` và queue không nhận thêm task.
- Executor đã shutdown hoặc đang dừng, nên không nhận task mới.
- Một queue không có capacity chờ, chẳng hạn `SynchronousQueue`, không thể bàn giao task cho worker đang sẵn sàng và executor không thể tạo thêm worker.
- Một cấu hình hoặc queue cụ thể khiến thao tác enqueue thất bại trong lúc executor đã đạt giới hạn worker.

Rejection không đồng nghĩa task đã chạy hoặc đã thất bại trong phần nghiệp vụ. Nó chỉ có nghĩa executor không nhận task theo đường xử lý thông thường và chuyển quyết định cho `RejectedExecutionHandler`.

### 1.1. Ví dụ executor có giới hạn

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

Pool có tối đa 8 worker và queue tối đa 100 task. Khi 8 worker đã bận và queue đầy, task tiếp theo bị từ chối và `CallerRunsPolicy` có thể chạy task đó trên thread gửi. Các con số chỉ minh họa; worker count và queue capacity cần được chọn theo CPU, memory mỗi task, thời gian chờ và SLO.

### 1.2. Luồng xử lý tổng quát

```mermaid
flowchart TD
    A[Caller gọi execute task] --> B{Executor có nhận task?}
    B -->|Có worker dưới core| C[Tạo worker chạy task]
    B -->|Đã đủ core| D{Queue nhận được task?}
    D -->|Có| E[Task chờ trong queue]
    D -->|Không| F{Tạo worker đến max được không?}
    F -->|Có| G[Tạo worker chạy task]
    F -->|Không| H[RejectedExecutionHandler]
    B -->|Executor đã shutdown| H
    H --> I{CallerRunsPolicy và executor chưa shutdown?}
    I -->|Có| J[Task chạy trên thread caller]
    I -->|Không| K[Task không được chạy bởi policy này]
```

Sơ đồ mô tả luồng khái quát. Chi tiết quyết định tạo worker, enqueue và kiểm tra lại trạng thái chạy phụ thuộc triển khai `ThreadPoolExecutor`; điều quan trọng với caller là rejection handler có thể được gọi đồng bộ ngay trong lời gọi gửi task.

## 2. `CallerRunsPolicy` thực hiện điều gì?

Policy chuẩn của JDK có hành vi cốt lõi:

```java
public static class CallerRunsPolicy implements RejectedExecutionHandler {
    public void rejectedExecution(Runnable task, ThreadPoolExecutor executor) {
        if (!executor.isShutdown()) {
            task.run();
        }
    }
}
```

Khi executor chưa shutdown, `task.run()` được gọi trực tiếp trong thread đang xử lý lời gọi rejection. Không có worker mới được tạo riêng cho task đó. Caller chỉ trở lại sau khi `run()` kết thúc hoặc ném exception.

Khi executor đã shutdown, implementation chuẩn không chạy task và cũng không ném exception; task bị bỏ qua. Đây là khác biệt rất quan trọng so với `AbortPolicy`. Nếu ứng dụng cần biết task không được nhận trong giai đoạn shutdown, không nên dựa vào `CallerRunsPolicy` mặc định mà không bổ sung cơ chế kiểm soát.

### 2.1. `execute()` trở thành lời gọi đồng bộ khi bị reject

Ví dụ:

```java
void handleRequest(Request request) {
    executor.execute(() -> generateReport(request));
    writeAcceptedResponse();
}
```

Khi executor nhận task, `execute()` thường trả về sau khi task đã được giao cho worker hoặc queue. Nhưng nếu task bị reject và policy chạy caller-runs, `generateReport(request)` hoàn tất ngay trên request thread trước khi `writeAcceptedResponse()` được gọi.

Một đường code vốn được thiết kế như submit bất đồng bộ vì vậy có thể chuyển thành xử lý đồng bộ dưới tải cao. Đây là thay đổi hành vi quan sát được, không chỉ là chi tiết nội bộ của executor.

### 2.2. Caller phải gánh thời gian chạy của task

Nếu task mất 300 ms, caller bị giữ lại ít nhất khoảng thời gian task thực thi, cộng các chi phí khác. Nếu task blocking trên DB hoặc HTTP, caller cũng bị block trong thời gian chờ đó.

Điều này có thể làm chậm:

- Trả response cho request hiện tại.
- Nhận và xử lý request tiếp theo trên cùng server thread.
- Phát sự kiện tiếp theo trên event loop.
- Chạy tick tiếp theo của scheduler.
- Hoàn tất transaction hoặc nhả lock mà caller đang giữ.

Task càng dài hoặc càng khó dự đoán, tác động lên caller càng lớn.

## 3. Caller-runs tạo backpressure như thế nào?

Backpressure là cơ chế làm chậm nguồn phát sinh công việc khi hệ thống phía sau không thể xử lý thêm. Với `CallerRunsPolicy`, producer phải tự thực hiện một phần công việc khi executor bão hòa, nên tốc độ submit của producer giảm.

Ví dụ, một producer gửi 1.000 task liên tục. Khi pool và queue đầy, các lần submit tiếp theo có thể phải chạy task ngay trên producer. Producer không thể tiếp tục vòng lặp gửi task cho đến khi task đó hoàn tất.

### 3.1. Backpressure có điều kiện

Caller-runs tạo backpressure hiệu quả khi:

- Producer là thread có thể chấp nhận chạy task.
- Producer tạo task theo một luồng có thể bị chậm lại.
- Task có thời gian chạy và mức tiêu thụ tài nguyên được kiểm soát.
- Caller không giữ tài nguyên hoặc lock mà task cần.
- Việc kéo dài thời gian xử lý của caller không phá vỡ SLO của thành phần đó.

Nếu nhiều producer độc lập cùng gửi task, mỗi producer có thể chạy một task bị reject trên thread riêng. Tổng số task chạy đồng thời khi đó có thể là worker đang chạy cộng các caller đang tự thực thi task. Vì vậy, `maximumPoolSize` không phải trần cứng cho tổng số task đang chạy khi dùng caller-runs.

### 3.2. Ví dụ nhiều producer

Giả sử pool có 8 worker. Có 20 request thread cùng submit task trong lúc queue đầy. Một số task có thể được chạy bởi 8 worker, còn các task bị reject có thể chạy trực tiếp trên các request thread gửi chúng.

Tổng số task đang chạy có thể vượt 8. Nếu mỗi task dùng CPU, memory, connection hoặc downstream resource, tải thực tế có thể vượt ngân sách mà người thiết kế chỉ dựa vào `maximumPoolSize`.

Muốn đặt trần tổng concurrency, cần một giới hạn độc lập như semaphore, admission control hoặc một scheduler/dispatcher có kiểm soát. Caller-runs có thể bổ sung backpressure nhưng không thay thế giới hạn concurrency toàn hệ thống.

### 3.3. Caller-runs không bảo đảm tốc độ đến luôn giảm đủ

Backpressure chỉ truyền ngược đến producer nếu producer thực sự bị chặn bởi lời gọi `execute()` hoặc `submit()`. Nếu producer chỉ là một trong nhiều nguồn độc lập, các nguồn khác vẫn có thể tiếp tục gửi. Nếu producer là thread chuyên nhận network event và không thể dừng nhận, việc chạy task trên thread đó có thể làm backlog chuyển sang tầng khác thay vì biến mất.

Đối với hệ thống có nhiều replica, mỗi JVM có thể tự làm chậm caller của mình nhưng tổng tải đến database hoặc API dùng chung vẫn vượt giới hạn. Cần tính concurrency và connection budget trên toàn fleet.

## 4. Tác động lên latency của thread gửi task

Caller-runs làm thời gian thực thi task trở thành một phần thời gian của lời gọi submit khi có rejection.

Nếu submit nằm trong request path, latency của request có thể tăng từ vài microsecond/millisecond cho thao tác enqueue thành toàn bộ thời gian task chạy. Điều này thường xuất hiện rõ ở p95/p99 khi pool gần bão hòa.

### 4.1. Latency thay đổi theo trạng thái tải

| Trạng thái executor | Hành vi của `execute()` | Tác động thường thấy lên caller |
| --- | --- | --- |
| Pool còn worker/queue capacity | Giao task cho worker hoặc queue | Trả về nhanh sau khi giao task |
| Pool bão hòa, executor chưa shutdown | Caller chạy task | Caller bị giữ đến khi task kết thúc |
| Executor đã shutdown | CallerRunsPolicy chuẩn bỏ qua task | Lời gọi có thể trả về mà task không chạy |

Ứng dụng vì vậy có thể có hai chế độ latency khác nhau: bình thường là enqueue nhanh, lúc quá tải là submit đồng bộ. Cần đo và kiểm thử cả hai trạng thái.

### 4.2. Tác động dây chuyền đến server thread

Nếu request thread chạy task nặng, số thread còn sẵn sàng nhận request giảm. Request khác có thể chờ ở server queue, connection giữ lâu hơn và timeout tăng. Một cơ chế định tạo backpressure ở executor có thể làm nghẽn cả ingress nếu caller là thread phục vụ request.

Với web server, cần xác định task bị reject chạy trên loại thread nào: request worker, acceptor, selector, event loop hay một executor riêng. Không nên cho task blocking chạy trên event loop hoặc thread có trách nhiệm xử lý nhiều connection.

## 5. Rủi ro khi caller đang giữ lock hoặc tài nguyên

Caller-runs thực thi task ngay tại điểm gọi rejection. Nếu caller đang ở trong critical section, transaction hoặc đang giữ connection/permit, task sẽ chạy trong cùng ngữ cảnh đó.

### 5.1. Deadlock do lock reentrancy hoặc lock dependency

Ví dụ:

```java
synchronized (stateLock) {
    executor.execute(() -> {
        synchronized (stateLock) {
            updateState();
        }
    });
}
```

Trong trường hợp task được worker khác chạy, worker có thể phải chờ `stateLock` cho đến khi caller rời khỏi synchronized block. Nếu task bị reject và caller-runs, task chạy ngay trên cùng thread đang giữ monitor. Java intrinsic monitor có tính reentrant, nên cùng thread có thể vào lại monitor đó; ví dụ này không tự động deadlock chỉ vì cùng lock.

Tuy vậy, reentrancy có thể khiến `updateState()` chạy ở giữa một invariant chưa hoàn tất. Đây là lỗi logic có thể khó phát hiện. Nếu task chờ một thread khác cần lock mà caller đang giữ, deadlock vẫn có thể xảy ra.

Nguyên tắc an toàn là không submit task có thể chạy caller-runs khi đang giữ lock mà task hoặc các dependency của nó có thể cần, trừ khi semantics reentrancy đã được thiết kế và kiểm thử rõ.

### 5.2. Giữ connection hoặc permit trong lúc task chạy

Giả sử caller đã acquire một DB connection rồi submit task cũng cần connection từ cùng pool. Khi pool bão hòa, caller-runs có thể chạy task ngay trong lúc caller vẫn giữ connection ban đầu. Nếu DB pool không còn connection, task sẽ chờ connection và caller không thể trả connection cho đến khi task hoàn tất: đây là một dạng deadlock tài nguyên.

Tình huống tương tự có thể xảy ra với semaphore, file lock, transaction, buffer lease hoặc một pool hữu hạn khác.

Trước khi dùng caller-runs, hãy kiểm tra task có thể cần lại tài nguyên mà caller đang giữ hay không. Nếu có, giải phóng tài nguyên trước khi submit, tách pool hoặc dùng policy khác phù hợp hơn.

### 5.3. Transaction và context nghiệp vụ

Nếu caller đang nằm trong transaction, task chạy trực tiếp có thể tham gia cùng transaction context tùy framework và propagation mode. Task vốn được kỳ vọng chạy độc lập trên worker có thể vô tình chạy trong transaction của caller.

Điều này ảnh hưởng đến isolation, rollback, connection lifetime và thời gian giữ lock DB. Không giả định async task luôn tách transaction; caller-runs có thể làm thay đổi context thực thi. Cần xác định transaction propagation và tránh để task dài chạy trong transaction của request.

## 6. Rủi ro với event loop và thread nhạy latency

Một số thread cần quay lại event loop nhanh để xử lý các event khác. Chạy task blocking trên chúng có thể gây ảnh hưởng diện rộng.

Các thread cần đặc biệt thận trọng:

- Event loop của Netty hoặc framework reactive.
- Selector thread quản lý nhiều socket.
- UI thread.
- Scheduler thread chạy các tác vụ định kỳ có deadline.
- Thread nhận message hoặc callback từ client library.
- Thread quản lý health check hoặc control plane.

Nếu `CallerRunsPolicy` được gắn vào executor mà producer là event loop, khi pool bão hòa event loop có thể bị giữ trong task. Nhiều connection dùng chung event loop sẽ cùng bị chậm, dẫn đến timeout và retry tăng.

Trong những hệ thống này, thường nên dùng rejection policy báo lỗi hoặc cơ chế admission control không thực thi công việc blocking trên event loop. Nếu task ngắn, không blocking và đã có giới hạn rõ, vẫn phải kiểm thử worst-case latency.

## 7. Tác động đến ThreadLocal, MDC và security context

Task chạy trên caller thread sẽ thấy trạng thái thread-local của caller. Điều này khác với task chạy trên worker thread có context riêng hoặc được context-propagation framework thiết lập.

Các trạng thái có thể bị ảnh hưởng:

- `ThreadLocal` chứa request context hoặc transaction context.
- MDC/logging context chứa trace ID và user ID.
- Security context hoặc tenant context.
- Context class loader.
- Thread name, priority và uncaught exception handling.
- Interrupt status của thread gửi task.

Vì task chạy trên cùng thread, nếu caller đang có interrupt flag thì task cũng quan sát trạng thái đó. Một thao tác blocking trong task có thể lập tức ném `InterruptedException`; ngược lại, nếu task gọi `Thread.interrupted()` thì nó có thể xóa interrupt flag mà phần code tiếp theo của caller đang cần. Task chạy inline cần có quy tắc rõ về việc kiểm tra và khôi phục interrupt, giống như khi làm việc với bất kỳ thread được chia sẻ nào.

### 7.1. Context có thể bị rò rỉ hoặc bị xóa nhầm

Nếu task đặt ThreadLocal rồi gọi `remove()` khi kết thúc, nó có thể xóa giá trị thuộc request đang chạy trên caller thread. Ngược lại, nếu task thay đổi context mà không khôi phục, phần code sau submit có thể chạy với context đã bị thay đổi.

Task cần lưu context cũ, cài context riêng trong phạm vi thực thi và khôi phục trong `finally` nếu chạy trên thread có thể được tái sử dụng hoặc đang phục vụ caller khác.

### 7.2. Ví dụ lưu và khôi phục MDC

```java
Map<String, String> previous = MDC.getCopyOfContextMap();
try {
    MDC.setContextMap(taskContext);
    runTask();
} finally {
    if (previous == null) {
        MDC.clear();
    } else {
        MDC.setContextMap(previous);
    }
}
```

Mẫu này minh họa nguyên tắc khôi phục context. API MDC cụ thể tùy logging framework. Không chỉ clear context mà không xem xét giá trị trước đó nếu task có thể chạy trực tiếp trên caller thread.

## 8. Exception của task và khác biệt giữa `execute()` với `submit()`

Khi caller-runs gọi `Runnable.run()` trực tiếp, cách exception xuất hiện phụ thuộc loại Runnable được gửi.

### 8.1. `execute(Runnable)`

Nếu gửi một Runnable thông thường qua `execute()` và task bị reject, `CallerRunsPolicy` gọi `run()` trên caller. Nếu `run()` ném unchecked exception, exception có thể thoát trực tiếp khỏi lời gọi `execute()` và ảnh hưởng luồng điều khiển của caller.

```java
try {
    executor.execute(() -> {
        throw new IllegalStateException("task failed");
    });
} catch (IllegalStateException failure) {
    // Có thể bắt được nếu task bị caller-runs.
}
```

Khi task được worker chạy, exception không được ném ngược về thread đã gọi `execute()` theo cách này. Hành vi exception vì vậy có thể khác giữa lúc pool còn capacity và lúc caller-runs xảy ra.

### 8.2. `submit(Callable/Runnable)`

`submit()` thường bọc task trong `FutureTask`. Khi `CallerRunsPolicy` gọi `FutureTask.run()` trên caller, exception từ task được lưu trong Future thay vì ném trực tiếp ra caller tại thời điểm submit.

Caller nhận `Future` và đọc lỗi qua `get()`, thường dưới dạng `ExecutionException`. Nếu caller không kiểm tra Future, lỗi có thể bị bỏ qua về mặt quan sát.

```java
Future<Result> future = executor.submit(this::calculate);

try {
    Result result = future.get();
} catch (ExecutionException failure) {
    handleTaskFailure(failure.getCause());
}
```

Lưu ý: nếu executor đã shutdown và `CallerRunsPolicy` chuẩn bỏ qua task, Future có thể không được chạy và không hoàn tất như mong đợi. Vì vậy, caller không nên dùng policy mặc định như một bảo đảm rằng mọi Future được submit đều sẽ được thực thi.

### 8.3. Không phụ thuộc exception propagation để phát hiện rejection

Với caller-runs, khi task chạy bình thường, caller không nhận tín hiệu rằng task đã bị reject và chạy inline. Nếu cần đo rejection, hãy bọc handler để ghi metric trước khi áp dụng caller-runs hoặc theo dõi riêng số lần task chạy inline.

## 9. Shutdown và hành vi bỏ task

`CallerRunsPolicy` chuẩn chỉ chạy task khi executor chưa shutdown. Nếu executor đã shutdown, policy không thực thi task và không báo lỗi cho caller.

Đây là rủi ro lớn với công việc có nghĩa vụ nghiệp vụ, side effect hoặc tài nguyên cần cleanup. Nếu task bị bỏ qua, caller có thể nghĩ rằng công việc đã được gửi thành công dù không có worker nào chạy nó.

### 9.1. Kiểm tra trạng thái executor trước khi submit

Một cách đơn giản là kiểm tra trạng thái, nhưng việc kiểm tra trước không loại bỏ hoàn toàn race giữa kiểm tra và submit:

```java
if (executor.isShutdown()) {
    throw new RejectedExecutionException("executor is shutting down");
}
executor.execute(task);
```

Executor vẫn có thể shutdown ngay sau kiểm tra. Với công việc quan trọng, nên dùng handler tùy chỉnh hoặc giao thức submit/acknowledgement đảm bảo caller biết task có được nhận hay không.

### 9.2. Handler báo lỗi khi shutdown

Có thể tạo handler riêng để phân biệt executor shutdown với saturation:

```java
RejectedExecutionHandler handler = (task, pool) -> {
    if (pool.isShutdown()) {
        throw new RejectedExecutionException("executor is shut down");
    }
    task.run();
};
```

Ví dụ này vẫn dùng caller-runs khi pool đang chạy và queue/worker đã bão hòa, nhưng ném exception khi pool shutdown. Nó không tự giải quyết các rủi ro về event loop, lock, tài nguyên đang giữ hoặc tổng concurrency; những điều đó vẫn cần được thiết kế.

Nếu task chạy caller-runs ném exception, exception tiếp tục truyền ra caller. Nếu task là `FutureTask` từ `submit()`, exception nghiệp vụ vẫn được giữ trong Future.

## 10. So sánh CallerRunsPolicy với các rejection policy khác

`ThreadPoolExecutor` cung cấp bốn policy chuẩn thường gặp:

| Policy | Khi bị reject | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Caller biết ngay không được nhận task | Tầng gọi phải xử lý quá tải |
| `CallerRunsPolicy` | Chạy task trên caller nếu pool chưa shutdown | Tạo backpressure và tránh bỏ task khi pool còn hoạt động | Caller bị block; có thể chạy trên thread không phù hợp; không tạo trần tổng concurrency |
| `DiscardPolicy` | Bỏ task mới | Giữ caller không bị block | Mất task im lặng nếu không có metric |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit task mới | Ưu tiên task mới hơn trong một số workload | Có thể bỏ công việc cũ quan trọng; retry nội bộ cần được cân nhắc |

### 10.1. Khi nên dùng CallerRunsPolicy

Caller-runs có thể phù hợp khi:

- Producer là thread điều phối có thể bị chậm lại.
- Task ngắn, không blocking hoặc có thời gian chạy được giới hạn.
- Caller không phải event loop hay thread nhạy latency.
- Task không cần tài nguyên mà caller đang giữ.
- Context propagation và exception semantics đã được xác định.
- Tổng concurrency có thêm giới hạn nếu nhiều producer có thể chạy inline cùng lúc.
- Bỏ task khi shutdown được xử lý rõ hoặc handler được tùy chỉnh.

### 10.2. Khi nên chọn AbortPolicy hoặc cơ chế khác

Ưu tiên `AbortPolicy` hoặc một handler báo lỗi rõ ràng khi:

- Caller không được phép chạy task đồng bộ.
- Caller là event loop, acceptor, UI thread hoặc request thread có SLO chặt.
- Task có thể block lâu hoặc dùng nhiều CPU.
- Task có thể cần lock, connection, permit hoặc resource mà caller đang giữ.
- Ứng dụng cần biết chính xác task có được executor nhận hay không.
- Có thể áp dụng retry, queue bền vững hoặc phản hồi quá tải ở tầng trên.

Discard policy chỉ phù hợp với công việc có thể mất theo semantics và có observability đủ tốt. Không dùng discard cho thanh toán, cập nhật trạng thái quan trọng hoặc task cần xác nhận hoàn tất.

## 11. Các mẫu lỗi thường gặp

### 11.1. Caller là event loop

```java
void onMessage(Message message) {
    executor.execute(() -> callBlockingService(message));
}
```

Nếu callback này chạy trên event loop và executor bão hòa, `callBlockingService()` có thể chạy trực tiếp trên event loop. Event loop bị block và không xử lý được message/connection khác.

Hướng xử lý: dùng rejection handler báo quá tải, giới hạn admission trước submit hoặc bảo đảm task inline không blocking và có worst-case latency nhỏ.

### 11.2. Caller giữ connection rồi submit task cần connection khác

```java
try (Connection connection = dataSource.getConnection()) {
    executor.execute(() -> queryAgain(dataSource));
}
```

Nếu caller-runs, task có thể chạy khi connection đầu tiên vẫn đang được giữ. Nếu pool cạn connection, task chờ trong khi caller chưa thể đóng connection đầu tiên cho đến khi task kết thúc. Có thể tạo deadlock hoặc timeout dây chuyền.

Hướng xử lý: không submit trong lúc giữ connection nếu task có thể cần pool đó; rút ngắn thời gian giữ connection hoặc dùng một concurrency budget rõ ràng.

### 11.3. Submit task rồi chờ task khác trong cùng pool

Một task chạy inline có thể submit thêm task vào cùng executor rồi gọi `Future.get()`. Nếu task con bị enqueue vào queue nhưng không có worker rảnh để chạy, task cha inline đang giữ caller thread chờ task con; worker khác có thể cũng đang chờ tài nguyên hoặc Future tương tự. Cấu trúc phụ thuộc này dễ tạo deadlock.

Hướng xử lý: tránh blocking wait cho task con trong cùng bounded executor; dùng composition bất đồng bộ, tách executor hoặc thiết kế task không phụ thuộc vào worker khác để tiến triển.

### 11.4. Caller bị kéo vào task quá dài

Một task batch vài giây có thể chạy trên request thread khi pool bão hòa. Request thread bị giữ lâu, server queue tăng và người dùng nhận timeout. Nếu nhiều caller cùng chạy task inline, tải CPU và downstream có thể tăng đột ngột.

Hướng xử lý: giới hạn task duration, tách batch dài, dùng dedicated worker và trả tín hiệu quá tải thay vì chạy inline trên thread nhạy latency.

## 12. Đo lường tác động của CallerRunsPolicy

Không nên đánh giá policy chỉ qua số rejection. Cần đo task chạy trên caller và ảnh hưởng đến caller thread.

Các metric hữu ích:

- Số lần executor reject task.
- Số task được chạy inline bởi caller-runs.
- Thời gian chạy task inline, p50/p95/p99.
- Thời gian lời gọi submit/execute bị giữ lại.
- Thread name/type chạy task inline.
- Số request thread hoặc event loop bị block.
- Executor active count, queue depth, queue wait và completed task rate.
- Downstream connection pool wait, timeout và error rate.
- CPU usage, context switch, run queue và RSS.

### 12.1. Wrapper handler ghi nhận inline execution

```java
final class ObservedCallerRunsPolicy implements RejectedExecutionHandler {
    private final LongAdder rejected = new LongAdder();
    private final LongAdder inlineRuns = new LongAdder();

    @Override
    public void rejectedExecution(Runnable task, ThreadPoolExecutor executor) {
        rejected.increment();
        if (executor.isShutdown()) {
            throw new RejectedExecutionException("executor is shut down");
        }

        inlineRuns.increment();
        task.run();
    }

    long rejectedCount() {
        return rejected.sum();
    }

    long inlineRunCount() {
        return inlineRuns.sum();
    }
}
```

Đây là handler minh họa. Trong production nên dùng metrics library, ghi thời gian inline và loại thread; cần cân nhắc race với shutdown. Handler tùy chỉnh ném exception khi shutdown để caller không mất task im lặng. Nếu task là FutureTask từ `submit()`, exception nghiệp vụ vẫn được lưu trong Future.

### 12.2. Theo dõi thời gian submit

Có thể đo thời gian quanh `execute()`:

```java
long started = System.nanoTime();
executor.execute(task);
long elapsed = System.nanoTime() - started;
submitDuration.record(elapsed);
```

Nếu task được enqueue, thời gian thường ngắn. Nếu caller-runs, thời gian bao gồm phần thực thi inline. Metric này giúp phát hiện submit path chuyển từ bất đồng bộ sang đồng bộ khi tải cao.

Không chỉ dùng trung bình; phân bố p95/p99 và tương quan với queue depth/rejection mới cho thấy tác động đến latency.

## 13. Kiểm thử CallerRunsPolicy

Kiểm thử cần xác nhận task chạy trên thread nào, lúc nào handler được gọi, hành vi khi shutdown và exception propagation.

### 13.1. Xác nhận task chạy trên caller thread

```java
@Test
void rejectedTaskRunsOnSubmittingThread() throws Exception {
    ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.CallerRunsPolicy());

    CountDownLatch workerStarted = new CountDownLatch(1);
    CountDownLatch releaseWorker = new CountDownLatch(1);

    try {
        executor.execute(() -> {
            workerStarted.countDown();
            await(releaseWorker);
        });
        assertTrue(workerStarted.await(1, TimeUnit.SECONDS));

        executor.execute(() -> await(releaseWorker)); // Lấp queue.

        String callerName = Thread.currentThread().getName();
        AtomicReference<String> taskThread = new AtomicReference<>();

        executor.execute(() -> taskThread.set(Thread.currentThread().getName()));

        assertEquals(callerName, taskThread.get());
    } finally {
        releaseWorker.countDown();
        executor.shutdown();
        assertTrue(executor.awaitTermination(2, TimeUnit.SECONDS));
    }
}
```

Test cố ý giữ worker bận và lấp queue để task thứ ba bị reject. Task thứ ba phải chạy trên thread test. Trong test thực tế, helper `await()` cần xử lý interruption đúng cách và không nuốt interrupt.

Helper có thể dùng trong test:

```java
static void await(CountDownLatch latch) {
    try {
        latch.await();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new AssertionError("test thread interrupted", interrupted);
    }
}
```

### 13.2. Kiểm thử task không chạy sau shutdown

```java
@Test
void standardCallerRunsPolicyDoesNotRunTaskAfterShutdown() {
    ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1, 1,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(1),
            new ThreadPoolExecutor.CallerRunsPolicy());

    executor.shutdown();
    AtomicBoolean ran = new AtomicBoolean();

    executor.execute(() -> ran.set(true));

    assertFalse(ran.get());
}
```

Test này mô tả hành vi của `CallerRunsPolicy` chuẩn trên JDK: khi executor shutdown, handler không chạy task và không ném exception. Với công việc quan trọng, có thể dùng custom handler và kiểm thử rằng caller nhận `RejectedExecutionException`.

### 13.3. Kiểm thử exception propagation

Với `execute()` và Runnable thông thường, có thể kiểm tra unchecked exception từ task inline truyền ra caller. Với `submit()`, kiểm tra exception được giữ trong Future và xuất hiện khi `get()`.

Nên có test riêng cho hai API vì semantics quan sát được khác nhau. Cũng kiểm thử task chạy trên worker để xác nhận hệ thống không dựa vào việc exception luôn truyền về submitter.

### 13.4. Kiểm thử caller nhạy latency

Nếu producer là event loop hoặc request thread, tạo test với task blocking có thời gian được kiểm soát. Xác nhận:

- Submit path có bị giữ lâu khi queue đầy không.
- Event loop/request worker có bỏ lỡ deadline hoặc không xử lý event khác không.
- p95/p99 latency thay đổi thế nào.
- Có xảy ra lock/resource contention khi task chạy inline không.

Không dùng `Thread.sleep()` để tạo race không ổn định nếu có thể dùng latch/barrier để kiểm soát trạng thái pool.

## 14. Cách chọn policy theo ngữ cảnh

| Ngữ cảnh producer | Caller-runs có phù hợp? | Lý do/điều kiện |
| --- | --- | --- |
| Batch producer riêng, có thể chậm lại | Có thể | Tạo backpressure nếu task có thời gian và memory hữu hạn |
| Thread điều phối nội bộ không giữ resource | Có thể | Cần đo latency và tổng caller concurrency |
| HTTP request worker | Cân nhắc kỹ | Task inline kéo dài request và giảm capacity phục vụ request khác |
| Event loop/reactive callback | Thường không | Task blocking có thể chặn nhiều connection/event |
| Scheduler thread | Cân nhắc kỹ | Task inline có thể làm trễ các tick và job khác |
| Thread đang giữ lock/connection/permit | Thường không | Task có thể reenter logic hoặc chờ tài nguyên do caller giữ |
| Công việc quan trọng cần xác nhận nhận task | Dùng custom handler/AbortPolicy | Caller cần biết task có được nhận hay không, nhất là lúc shutdown |
| Task ngắn, không blocking, context an toàn | Có thể | Inline execution có chi phí giới hạn và đã được kiểm thử |

## 15. Quy trình review trước khi bật CallerRunsPolicy

1. **Xác định producer:** thread nào gọi `execute()`/`submit()` trong từng call site?
2. **Xác định trạng thái bão hòa:** queue, worker và maximum pool size khiến rejection xảy ra khi nào?
3. **Đánh giá task:** CPU-bound, blocking I/O, thời gian chạy và memory/task là bao nhiêu?
4. **Kiểm tra tài nguyên caller đang giữ:** lock, transaction, connection, semaphore, buffer lease hoặc request context.
5. **Kiểm tra thread type:** event loop, request worker, scheduler hay batch producer.
6. **Đánh giá context:** ThreadLocal, MDC, security context và interrupt status có bị thay đổi không?
7. **Đánh giá exception:** khác biệt giữa `execute()` và `submit()`; task có thể ném lỗi nào?
8. **Đánh giá shutdown:** task bị bỏ qua có được phát hiện không?
9. **Đặt trần concurrency độc lập:** nhiều caller có thể chạy inline cùng lúc đến mức nào?
10. **Benchmark và kiểm thử:** queue đầy, shutdown, task chậm, task lỗi và caller nhạy latency.

Nếu không trả lời được thread nào có thể chạy task inline và những tài nguyên thread đó đang giữ, chưa nên bật policy trên đường code đó.

## 16. Nguyên tắc thực hành

- Hiểu `CallerRunsPolicy` là chạy `Runnable.run()` đồng bộ trên thread gửi khi bị reject và executor chưa shutdown.
- Nhớ policy chuẩn bỏ qua task khi executor đã shutdown; không dùng nó làm bảo đảm giao task thành công.
- Xem thời gian submit là có thể bao gồm toàn bộ thời gian task chạy inline.
- Không chạy task blocking hoặc dài trên event loop, UI thread hay thread phục vụ nhiều request.
- Không giả định `maximumPoolSize` là trần tổng concurrency khi nhiều caller có thể tự chạy task.
- Kiểm tra caller có đang giữ lock, transaction, connection, permit hoặc buffer mà task cần không.
- Bảo toàn và khôi phục ThreadLocal/MDC/context khi task có thể chạy trên caller.
- Phân biệt exception từ `execute()` với exception được giữ trong Future khi dùng `submit()`.
- Dùng metric riêng cho rejection, inline execution, inline duration và thread type.
- Dùng bounded queue cùng admission control; caller-runs chỉ là một phần của backpressure.
- Dùng custom handler hoặc `AbortPolicy` khi cần báo rõ task không được nhận trong shutdown.
- Kiểm thử queue full, shutdown, task exception, lock/resource interaction và latency của caller.

`CallerRunsPolicy` có thể làm producer chậm lại khi executor bão hòa, nhưng đồng thời đưa công việc vào thread gửi task. Lợi ích backpressure chỉ an toàn khi caller có thể thực thi task, không giữ tài nguyên gây phụ thuộc và chịu được latency phát sinh. Cần tính cả những caller chạy inline vào ngân sách concurrency, theo dõi trạng thái shutdown và xác minh exception/context semantics trước khi dùng trong production.
