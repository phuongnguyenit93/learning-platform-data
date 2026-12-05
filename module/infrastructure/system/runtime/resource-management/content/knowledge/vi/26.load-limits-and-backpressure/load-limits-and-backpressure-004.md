# Semaphore và hàng đợi chờ permit có giới hạn

Semaphore giới hạn số operation được phép đi vào một vùng xử lý cùng lúc. Mỗi operation phải lấy một hoặc nhiều permit trước khi sử dụng tài nguyên; khi hoàn tất, nó trả permit để caller khác có thể tiếp tục. Cơ chế này thường dùng để bảo vệ database, HTTP downstream, file I/O, CPU-heavy work, buffer pool hoặc một dịch vụ có capacity hữu hạn.

Tuy nhiên, Semaphore chỉ giới hạn số permit đang được giữ. Nó không tự đặt giới hạn cho số thread/caller đang chờ permit. Nếu hàng nghìn request cùng gọi acquire() trên một Semaphore nhỏ, số operation đang chạy vẫn bị giới hạn nhưng hàng nghìn waiter có thể giữ thread, request context, future và object trên heap.

Vì vậy, cần tách hai ngân sách: **concurrency permit** giới hạn công việc đang được phép sử dụng tài nguyên; **waiter capacity** giới hạn số caller được phép chờ. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, hai giới hạn này giúp kiểm soát cả tải đang chạy lẫn backlog đang giữ tài nguyên runtime.

## 1. Semaphore là gì?

Semaphore là cơ chế đồng bộ hóa dựa trên một số lượng permit. Khi tạo Semaphore với 10 permit, tối đa 10 caller có thể giữ permit cùng lúc nếu mọi caller tuân thủ hợp đồng acquire/release.

- acquire() lấy permit và chờ nếu chưa có.
- tryAcquire() thử lấy ngay, không chờ.
- tryAcquire(timeout, unit) chờ trong thời gian giới hạn.
- release() trả permit về Semaphore.
- availablePermits() cho biết số permit hiện đang sẵn sàng.

Ví dụ:

~~~java
Semaphore permits = new Semaphore(10);

if (!permits.tryAcquire()) {
    throw new RejectedExecutionException("Capacity is full");
}

try {
    callDependency();
} finally {
    permits.release();
}
~~~

Đoạn code giới hạn tối đa 10 operation đang giữ permit. tryAcquire() trả false ngay khi không còn permit; finally bảo đảm trả permit nếu operation ném exception.

Semaphore không tự kiểm tra caller có thực sự đang sở hữu permit hay không. Một lời gọi release() thừa có thể làm số permit vượt mức dự kiến và phá vỡ giới hạn concurrency.

## 2. Permit giới hạn concurrency, không phải tạo resource

Semaphore chỉ là admission/concurrency gate. Nó không tạo connection, socket, thread hay buffer và cũng không reset hoặc cleanup resource.

Ví dụ, 20 permit có thể giới hạn 20 request cùng gọi một HTTP client. Client vẫn tự quản lý connection pool và stream. Nếu pool chỉ có 8 connection, 20 operation được phép vào có thể tiếp tục chờ ở tầng pool.

Do đó, permit count phải được chọn dựa trên tài nguyên thật sự cần bảo vệ. Nếu giới hạn HTTP downstream, cần tính cả stream/concurrency của client và năng lực server; nếu giới hạn database, cần đối chiếu với số connection dành cho service trong tổng database budget.

## 3. Phân biệt concurrency permit và waiter slot

Hai loại permit phục vụ hai mục đích khác nhau:

| Giới hạn | Đo lường | Bảo vệ |
|---|---|---|
| Active permits | Số operation được phép chạy trong vùng tài nguyên | Dependency, connection, CPU hoặc resource pool |
| Waiter slots | Số caller đang được phép chờ active permit | Thread, request context, heap và latency backlog |
| Queue capacity | Số task đã được nhận nhưng chưa bắt đầu | Pending task memory và thời gian chờ |
| Request deadline | Tổng lifetime của request | Ngăn request sống quá lâu |

Semaphore active có 20 permit nhưng không có waiter limit vẫn có thể có 10.000 caller chờ. Nếu thêm waiterSlots = 30, hệ thống chỉ nhận tối đa 20 operation đang giữ permit và khoảng 30 caller đang chờ permit; caller vượt giới hạn bị từ chối sớm.

Waiter slot không phải permit sử dụng dependency. Nó chỉ cho phép caller ở lại hàng chờ trong một khoảng thời gian hữu hạn.

## 4. Vì sao Semaphore đơn lẻ không giới hạn hàng chờ?

Semaphore quản lý số permit và có thể làm các thread không lấy được permit phải chờ. Hàng đợi waiter nội bộ của Semaphore không có capacity do ứng dụng cấu hình.

Ví dụ:

~~~java
Semaphore permits = new Semaphore(8);

for (int i = 0; i < 10_000; i++) {
    executor.submit(() -> {
        permits.acquire();
        try {
            callDependency();
        } finally {
            permits.release();
        }
    });
}
~~~

Đoạn code chỉ cho tối đa 8 operation giữ permit. Nhưng nếu executor có đủ worker hoặc dùng virtual thread cho mọi task, hàng nghìn task vẫn có thể tồn tại và chờ. Nếu executor dùng unbounded queue, backlog còn có thể tích lũy trước khi task bắt đầu.

Semaphore bảo vệ concurrency, không bảo vệ số waiter. Cần admission gate riêng trước khi cho caller chờ.

## 5. Mô hình hai Semaphore

Một mô hình phổ biến dùng:

- activePermits: số operation tối đa được phép vào vùng xử lý.
- waiterSlots: số caller tối đa được phép chờ active permit.

Luồng cơ bản:

1. Thử lấy active permit ngay.
2. Nếu lấy được, bắt đầu operation.
3. Nếu chưa lấy được, thử lấy waiter slot không chờ.
4. Nếu không còn waiter slot, thử lại active permit một lần để xử lý trường hợp permit vừa được trả; nếu vẫn không có thì reject.
5. Nếu có waiter slot, chờ active permit trong thời gian hữu hạn.
6. Trả waiter slot ngay sau khi lấy được active permit hoặc khi timeout/interruption.
7. Trả active permit khi operation thực sự kết thúc.

Việc trả waiter slot ngay sau khi acquire active permit rất quan trọng. Waiter slot chỉ đại diện cho thời gian chờ; active permit đại diện cho thời gian sử dụng tài nguyên.

## 6. Ví dụ Semaphore với waiter limit và timeout

~~~java
final class DatabaseGate {
    private final Semaphore activePermits = new Semaphore(20, true);
    private final Semaphore waiterSlots = new Semaphore(30, true);

    <T> T execute(
            Duration configuredWait,
            Deadline deadline,
            Callable<T> operation) throws Exception {

        if (deadline.remainingNanos() <= 0) {
            throw new TimeoutException("Request deadline exceeded");
        }

        boolean acquired = activePermits.tryAcquire();

        if (!acquired) {
            if (!waiterSlots.tryAcquire()) {
                // Permit có thể vừa được trả giữa lần thử đầu và lúc hết slot.
                acquired = activePermits.tryAcquire();

                if (!acquired) {
                    throw new RejectedExecutionException(
                            "Database waiter capacity is full");
                }
            } else {
                try {
                    long remaining = deadline.remainingNanos();
                    long configured = configuredWait.toNanos();
                    long waitNanos = Math.min(configured, remaining);

                    if (waitNanos <= 0) {
                        throw new TimeoutException(
                                "No time remains to wait for a permit");
                    }

                    try {
                        acquired = activePermits.tryAcquire(
                                waitNanos,
                                TimeUnit.NANOSECONDS
                        );
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                        throw interrupted;
                    }
                } finally {
                    waiterSlots.release();
                }
            }
        }

        if (!acquired) {
            throw new TimeoutException(
                    "Timed out waiting for database permit");
        }

        try (PermitLease ignored = new PermitLease(activePermits)) {
            if (deadline.remainingNanos() <= 0) {
                throw new TimeoutException("Request deadline exceeded");
            }
            return operation.call();
        }
    }
}
~~~

Ví dụ dùng Deadline là abstraction lưu deadline đơn điệu trong process. remainingNanos() trả thời gian còn lại dựa trên System.nanoTime(). Các import và kiểm tra overflow của Duration được lược bỏ.

Nếu không còn waiter slot, code thử active permit lần nữa vì một permit có thể vừa được trả. Nếu vẫn không lấy được, caller bị reject ngay. Khi đã lấy waiter slot, mọi đường thành công, timeout hoặc interruption đều trả slot trong finally.

Các lời gọi activePermits.tryAcquire() và waiterSlots.tryAcquire() là thao tác không chờ; chúng có thể lấy permit bất chấp hàng chờ của Semaphore fair. Nếu fairness nghiêm ngặt là yêu cầu, dùng API timed tryAcquire với timeout bằng 0 và xử lý InterruptedException phù hợp cho cả hai gate. Mẫu trên ưu tiên admission nhanh, không cam kết FIFO tuyệt đối.

## 7. PermitLease giúp ghép acquire/release thành một vòng đời

Java Semaphore cho phép bất kỳ thread nào gọi release(); nó không gắn permit với thread đã acquire. Điều này hữu ích khi ownership được chuyển qua callback, nhưng cũng khiến release nhầm hoặc release hai lần dễ xảy ra.

Có thể bọc permit bằng lease AutoCloseable:

~~~java
final class PermitLease implements AutoCloseable {
    private final Semaphore semaphore;
    private final AtomicBoolean closed = new AtomicBoolean();

    PermitLease(Semaphore semaphore) {
        this.semaphore = semaphore;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            semaphore.release();
        }
    }
}
~~~

Chỉ tạo PermitLease sau khi acquire thành công. try-with-resources sẽ đóng lease khi operation kết thúc, kể cả khi có exception. AtomicBoolean bảo vệ close lặp trên cùng lease.

Lease không làm operation đang chạy trở nên thread-safe. Nếu callback bất đồng bộ còn dùng tài nguyên, lease phải sống tới khi callback thực sự kết thúc.

## 8. Không release nếu chưa acquire thành công

Một lỗi dễ gặp là đặt release trong finally dù acquire đã thất bại:

~~~java
try {
    if (!permits.tryAcquire()) {
        throw new RejectedExecutionException();
    }
    operation.run();
} finally {
    permits.release(); // Sai: vẫn release khi không acquire được.
}
~~~

Nếu tryAcquire() trả false, release() làm tăng số permit và hệ thống có thể cho phép concurrency vượt giới hạn ban đầu.

Dùng cờ acquired hoặc chỉ tạo lease sau khi acquire thành công. Với nhiều permit, release đúng số lượng đã acquire.

## 9. acquire(), tryAcquire() và timed tryAcquire()

| API | Hành vi | Dùng khi |
|---|---|---|
| acquire() | Chờ vô hạn, có thể bị interrupt | Chỉ khi caller được phép chờ vô hạn theo contract |
| tryAcquire() | Thử ngay, trả boolean | Fail-fast admission |
| tryAcquire(timeout, unit) | Chờ tối đa một khoảng thời gian | Bounded wait theo deadline |
| release() | Trả permit | Kết thúc ownership |

Không dùng acquire() vô hạn trên request thread hoặc thread cần phục vụ event loop. Một dependency bị treo có thể khiến waiter tồn tại rất lâu, giữ stack và request context.

Timed tryAcquire() nên nhận phần thời gian còn lại của deadline, không phải một timeout mới đầy đủ ở mỗi tầng.

## 10. Waiter slot phải được trả khi timeout hoặc interrupt

Khi caller đã lấy waiter slot nhưng chờ active permit không thành công, waiter slot phải được trả ngay.

Các đường kết thúc cần xử lý:

- Lấy được active permit.
- Hết thời gian chờ.
- Thread bị interrupt.
- Request bị cancel và interrupt được chuyển tới waiter.
- Exception trong quá trình chờ.
- Service shutdown hoặc admission gate đóng.

Dùng finally quanh timed tryAcquire() để waiter slot không bị giữ lại. Nếu waiter slot bị leak, hệ thống sẽ reject caller mới dù active permit đã được trả và không còn nhiều caller thực sự chờ.

## 11. Interruption và cancellation

Semaphore.acquire() và timed tryAcquire() có thể ném InterruptedException. Khi bắt exception rồi chuyển lên tầng cao hơn, nếu code không tiếp tục ném trực tiếp, cần khôi phục interrupt status:

~~~java
try {
    permits.acquire();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new CancellationException(
            "Interrupted while waiting for capacity");
}
~~~

Interrupt có thể là tín hiệu cancellation hoặc shutdown. Không nuốt interrupt rồi tiếp tục chờ permit.

Nếu caller có cancellation token nhưng không interrupt thread, cần tích hợp token với cơ chế chờ. Có thể dùng API async admission hoặc chờ theo các khoảng ngắn có kiểm soát để kiểm tra cancellation; tránh polling dày gây CPU overhead.

## 12. Deadline tổng phải giới hạn thời gian chờ permit

Một request có deadline 500 ms nhưng semaphore timeout cố định 2 giây vẫn có thể giữ caller quá lâu. Trước khi chờ, lấy phần nhỏ hơn giữa configuredWait và deadline còn lại:

~~~java
long remaining = deadline.remainingNanos();
long waitNanos = Math.min(
        configuredWait.toNanos(),
        remaining
);

if (waitNanos <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

boolean acquired = permits.tryAcquire(
        waitNanos,
        TimeUnit.NANOSECONDS
);
~~~

Deadline nên được tạo một lần bằng monotonic clock như System.nanoTime() và truyền qua các phase trong cùng process. Không reset full timeout ở mỗi tầng hoặc truyền trực tiếp giá trị nanoTime sang process khác.

## 13. Waiter limit là một admission policy

Nếu waiterSlots đã hết, caller mới có thể bị từ chối ngay. Đây là fail-fast overload policy.

Tầng API có thể ánh xạ kết quả theo contract:

- HTTP 429 khi caller/tenant vượt quota.
- HTTP 503 khi service tạm thời hết capacity.
- Một mã lỗi domain khi tác vụ nội bộ không được nhận.
- Deferred/durable acceptance nếu công việc cần được xử lý sau.

Không trả success chỉ vì request đã đi vào một hàng chờ nội bộ nếu hệ thống không bảo đảm xử lý. Nếu từ chối, caller cần biết có thể retry hay không và phải tuân thủ backoff/jitter.

## 14. Tính active capacity theo dependency

Permit count nên phản ánh capacity downstream mà service được phép sử dụng.

Ví dụ database có thể chịu tối đa 300 connection cho service này trên toàn bộ deployment. Nếu có 10 replica, mỗi replica không thể tùy ý đặt 300 permit. Ngân sách local phải tính theo replica tối đa, các pool khác và phần reserve cho job/monitoring/admin.

Một ước lượng ban đầu:

~~~text
local permit budget
    <= service-wide concurrency budget / maximum replica count
~~~

Đây là giới hạn đơn giản, chưa tính phân bổ động hoặc workload khác nhau giữa replica. Nếu autoscaling tăng số instance, tổng permit tăng theo. Muốn giới hạn global chính xác cần quota/distributed coordination hoặc giới hạn phía dependency; Semaphore trong JVM chỉ có hiệu lực trong một process.

## 15. Waiter capacity dựa trên latency và memory budget

Waiter limit không nên chọn theo số thread tối đa đơn thuần. Mỗi waiter có thể giữ request context, payload, tracing span, security context và một số object khác.

Cần cân nhắc:

- Số caller chờ tối đa.
- Thời gian chờ mục tiêu.
- Kích thước payload/request context.
- Platform thread hay virtual thread.
- Deadline và SLA.
- Arrival rate trong burst.
- Khả năng caller retry sau rejection.

Một queue chờ lớn có thể làm hệ thống giữ nhiều request đã hết giá trị. Nếu deadline thường chỉ còn 100 ms, không nên cho caller chờ 5 giây chỉ vì còn heap.

## 16. Ước lượng waiter count bằng Little's Law

Trong trạng thái ổn định, Little's Law cho biết:

~~~text
average waiters = arrival rate x average wait time
~~~

Ví dụ có 200 caller mỗi giây cần permit và thời gian chờ trung bình là 100 ms:

~~~text
200 x 0.1 = 20 average waiters
~~~

Đây là số trung bình trong hệ thống ổn định, không phải capacity an toàn cho burst. Cần đo p95/p99 wait, phân phối arrival và thời gian giữ permit. Waiter cap nên đủ hấp thụ burst ngắn nhưng vẫn từ chối trước khi backlog làm cạn thread/heap hoặc vượt deadline.

## 17. Fair Semaphore và starvation

Semaphore có constructor nhận fair:

~~~java
Semaphore fairPermits = new Semaphore(20, true);
Semaphore nonFairPermits = new Semaphore(20, false);
~~~

Fair Semaphore ưu tiên caller chờ lâu hơn theo thứ tự hàng đợi nội bộ khi các thao tác acquire có cạnh tranh. Điều này có thể giảm starvation nhưng thường có overhead và giảm throughput so với non-fair trong một số workload.

Fairness không đồng nghĩa mọi API luôn FIFO. Các lời gọi tryAcquire() không timeout có thể lấy permit bất chấp fairness queue. Nếu cần thứ tự chặt, phải chọn API và cấu trúc queue có semantics phù hợp.

## 18. Tránh nested acquire gây deadlock

Semaphore không reentrant. Nếu operation đã giữ permit rồi gọi một hàm con acquire cùng Semaphore, nó có thể chờ permit mà chính operation đang giữ.

Ví dụ Semaphore có 10 permit; 10 operation cùng giữ một permit và mỗi operation gọi nested acquire thêm một permit. Không còn permit trống, cả 10 operation cùng chờ và không thể hoàn tất để trả permit đầu tiên.

Tránh acquire lồng nhau trên cùng gate. Nếu cần nhiều resource, xác định tổng permit cần thiết ngay từ đầu hoặc dùng thứ tự acquire thống nhất. Khi cần acquire nhiều loại permit, luôn áp dụng cùng một thứ tự toàn hệ thống để giảm deadlock do lock/resource ordering.

## 19. Weighted permits cho công việc có chi phí khác nhau

Semaphore có thể acquire/release nhiều permit cùng lúc. Điều này hữu ích khi một operation tiêu thụ nhiều đơn vị capacity hơn operation khác.

~~~java
int weight = estimateCost(request);

if (weight <= 0 || weight > totalCapacity) {
    throw new IllegalArgumentException("Invalid request weight");
}

permits.acquire(weight);
try {
    processLargeRequest(request);
} finally {
    permits.release(weight);
}
~~~

Ví dụ có thể dùng permit như đơn vị memory budget hoặc số slot downstream. Tuy nhiên, ước lượng weight phải ổn định và release đúng số permit đã acquire. Một request trọng số lớn có thể bị starvation nếu nhiều request nhỏ liên tục lấy permit trước; fairness và scheduling cần được xem xét.

## 20. Semaphore không phải queue có thứ tự nghiệp vụ

Semaphore chỉ điều khiển số lượng caller được vào vùng xử lý. Nó không lưu task payload, không bảo đảm thứ tự xử lý nghiệp vụ và không cung cấp durability.

Nếu cần xếp hàng công việc theo FIFO, priority, retry hoặc persistence, hãy dùng queue/broker phù hợp. Có thể kết hợp queue bounded với Semaphore:

- Queue quản lý task pending và thứ tự.
- Worker lấy task từ queue.
- Semaphore giới hạn số worker/task được vào dependency.
- Khi permit không có, worker chờ có giới hạn hoặc task được giữ ở queue theo thiết kế.

Tránh để cả queue lẫn Semaphore cùng tạo hai hàng chờ không quan sát được. Chọn một tầng sở hữu backlog và đặt capacity rõ cho từng tầng.

## 21. Tích hợp với ThreadPoolExecutor

Có hai cách đặt permit khác nhau:

**Acquire trước khi submit:** permit giới hạn tổng task được nhận, gồm task đang chờ trong executor queue và task đang chạy. Cách này bảo vệ tổng in-flight work nhưng caller có thể phải chờ hoặc bị reject trước khi submit.

**Acquire bên trong worker:** permit chỉ giới hạn task đang thực sự dùng dependency. Tuy nhiên, executor queue vẫn có thể tích lũy nhiều task pending; cần queue bounded riêng.

Nếu acquire trước khi submit, task bị executor reject phải trả permit ngay. Task bị remove trước khi chạy hoặc được trả về từ shutdownNow() cũng cần cleanup permit; task đã bắt đầu phải tự release trong finally. Không dùng DiscardPolicy/DiscardOldestPolicy mà không có cơ chế báo và cleanup cho task bị loại.

## 22. Ví dụ acquire trước khi submit và cleanup khi reject

~~~java
void submit(
        ThreadPoolExecutor executor,
        Semaphore inFlight,
        Runnable operation) {

    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException(
                "In-flight capacity is full");
    }

    AtomicBoolean started = new AtomicBoolean();

    Runnable wrapped = () -> {
        started.set(true);
        try {
            operation.run();
        } finally {
            inFlight.release();
        }
    };

    try {
        executor.execute(wrapped);
    } catch (RejectedExecutionException rejected) {
        if (started.compareAndSet(false, true)) {
            inFlight.release();
        }
        throw rejected;
    }
}
~~~

Ví dụ đơn giản hóa race giữa submit và executor shutdown; started chỉ minh họa việc phân biệt task chưa chạy với task đã chạy. Với production, dùng một TaskLease/TaskState atomic có các trạng thái QUEUED, RUNNING, CANCELLED và RELEASED để bảo đảm chỉ một bên trả permit.

Khi shutdownNow() trả về pending tasks, coordinator phải gọi cleanup cho từng task chưa chạy. Không release permit của task đang chạy; worker chịu trách nhiệm release trong finally.

## 23. Task bất đồng bộ cần chuyển ownership của permit

Với CompletableFuture hoặc callback, method submit có thể return trước khi operation hoàn tất. Nếu permit được release ngay khi method return, concurrency gate không còn bao phủ operation thật.

Giữ lease tới khi future kết thúc:

~~~java
if (!permits.tryAcquire()) {
    throw new RejectedExecutionException("Capacity is full");
}

PermitLease lease = new PermitLease(permits);

CompletableFuture<Response> source;
try {
    source = client.callAsync(request);
} catch (RuntimeException failure) {
    lease.close();
    throw failure;
}

source.whenComplete((result, error) -> lease.close());
return source;
~~~

Ví dụ giả định callAsync() trả future đại diện cho toàn bộ thời gian sử dụng resource. Nếu future hoàn tất trước khi response body được consume/close, permit phải được giữ lâu hơn đến khi body lifecycle kết thúc. Nếu future mà caller có thể cancel chỉ là wrapper hoàn tất sớm, hãy gắn lease vào tín hiệu hoàn tất thực tế của operation/transport, không gắn vào wrapper đó.

Nếu caller cancel future, cần xác minh cancellation có dừng operation thật hay chỉ kết thúc việc chờ. Chỉ release permit khi operation không còn chiếm capacity mà permit đại diện.

## 24. Không block event loop để chờ permit

Event loop thường xử lý nhiều connection hoặc channel trên một thread. Nếu gọi acquire() hoặc timed tryAcquire() và block event loop, các connection khác trên cùng loop có thể ngừng tiến triển.

Với event-loop/reactive code:

- Ưu tiên admission bất đồng bộ.
- Dùng non-blocking tryAcquire() và reject/defer theo contract.
- Dùng reactive backpressure hoặc bounded async queue.
- Không gọi blocking semaphore wait trên event-loop thread.
- Đặt timeout và cancellation cho waiter bất đồng bộ.
- Cleanup waiter state khi subscription bị cancel.

Nếu API buộc phải blocking, chuyển sang worker thread có giới hạn và vẫn đặt waiter cap. Không dùng event loop làm hàng chờ permit.

## 25. Virtual threads không làm waiter vô hạn trở nên miễn phí

Virtual thread giúp chi phí chờ blocking thấp hơn platform thread trong nhiều trường hợp; khi chờ trên synchronizer tương thích, virtual thread có thể unmount khỏi carrier thread.

Nhưng mỗi waiter vẫn giữ object, stack state, request context, payload, deadline và các reference liên quan. Hàng triệu virtual thread chờ vẫn có thể gây heap pressure, GC overhead và latency lớn.

Giới hạn waiter vẫn cần thiết ngay cả khi dùng virtual thread. Virtual thread cải thiện cách sử dụng thread, không thay thế admission control hoặc bounded queue.

## 26. Cancellation và shutdown khi caller đang chờ permit

Khi request bị cancel hoặc service bắt đầu shutdown, waiter không nên tiếp tục chờ tới hết timeout nếu có thể dừng sớm.

Cần bảo đảm:

- Waiter được interrupt hoặc nhận cancellation signal.
- Waiter slot được trả trong finally.
- Caller không chạy operation sau khi cancellation đã thắng.
- Nếu permit vừa được cấp đồng thời với cancellation, permit được trả đúng một lần.
- Không giữ waiter slot trong lúc operation đang chạy.
- Shutdown từ chối waiter mới và đánh thức/chấm dứt waiter hiện có theo policy.

Race giữa acquire thành công và cancellation cần một state transition nguyên tử hoặc lease wrapper để chỉ một nhánh sở hữu permit cuối cùng.

## 27. Nhiều semaphore cho nhiều dependency

Một service có thể cần giới hạn riêng cho database, HTTP downstream và CPU-heavy task:

~~~java
Semaphore databasePermits = new Semaphore(20);
Semaphore paymentPermits = new Semaphore(12);
Semaphore imageWorkPermits = new Semaphore(4);
~~~

Tách gate giúp một dependency chậm không chiếm hết concurrency của dependency khác. Nhưng mỗi gate có waiter budget, timeout và metrics riêng.

Nếu một operation cần giữ nhiều permit cùng lúc, xác định thứ tự acquire thống nhất và thời gian giữ mỗi permit. Không giữ database permit trong lúc chờ payment permit nếu có thể acquire theo phase riêng; tránh chiếm tài nguyên một dependency khi chưa sẵn sàng dùng nó.

## 28. Permit count phải gắn với resource budget cụ thể

Không chọn permit count chỉ dựa vào số CPU hoặc số thread. Hãy gắn mỗi gate với giới hạn thật:

- Database: số connection budget dành cho service.
- HTTP downstream: concurrent request/stream mà dependency chịu được.
- File I/O: số file descriptor và khả năng IOPS.
- CPU work: số operation chạy đồng thời phù hợp CPU quota.
- Buffer processing: tổng bytes in-flight, không chỉ số buffer.
- Native operation: giới hạn handle hoặc memory theo process/container.

Nếu operation có chi phí rất khác nhau, dùng weighted permits hoặc nhiều class riêng. Một permit đại diện cho một đơn vị capacity phải được định nghĩa rõ.

## 29. Permit leak và permit inflation

Hai lỗi đối nghịch:

- **Permit leak:** acquire thành công nhưng không release vì exception, timeout, cancellation hoặc task bị bỏ trước khi chạy. Capacity giảm dần và hệ thống reject dù resource đã rảnh.
- **Permit inflation:** release nhiều lần hoặc release dù chưa acquire. Available permits tăng vượt mức ban đầu và hệ thống cho phép concurrency vượt giới hạn.

Các nguyên nhân phổ biến:

- Release không nằm trong finally.
- Release ở cả callback timeout và worker finally.
- Executor reject nhưng wrapper không trả permit.
- Task bị remove/shutdownNow nhưng pending permit không được cleanup.
- Retry tạo lease mới mà quên đóng lease cũ.
- Caller tự release permit thay vì đóng lease owner.

Ghép acquire/release bằng lease và state machine. Không dựa vào availablePermits() để tự sửa số permit trong production; số liệu này không cho biết owner nào đang giữ permit.

## 30. Fairness, throughput và tail latency

Fair Semaphore có thể giảm starvation nhưng có thể làm giảm throughput do điều phối thứ tự chặt hơn. Non-fair có thể cho caller mới lấy permit trước waiter cũ, giúp tăng throughput nhưng làm một số waiter chờ lâu hơn.

Chọn theo mục tiêu:

- Workload tương tác cần giới hạn p99 wait có thể ưu tiên fairness.
- Workload throughput cao có thể chấp nhận non-fair nếu có deadline và waiter cap.
- Multi-tenant cần quota riêng để một tenant không chiếm toàn bộ waiter slots.
- Priority work cần queue/scheduler có semantics rõ, không dựa vào Semaphore fairness.

Đo p50/p95/p99 wait time và starvation thực tế trước khi chọn.

## 31. Metrics cần theo dõi

Một gate nên có metric cho cả permit lẫn waiter:

| Metric | Ý nghĩa |
|---|---|
| gate_permits_total | Tổng permit cấu hình |
| gate_permits_available | Permit còn sẵn |
| gate_active_operations | Operation đang giữ permit |
| gate_waiters | Caller đang chờ permit |
| gate_waiter_capacity | Số waiter tối đa |
| gate_waiter_rejected_total | Caller bị reject vì hết waiter slot |
| gate_acquire_timeout_total | Hết thời gian chờ permit |
| gate_acquire_wait_seconds | Thời gian từ yêu cầu tới acquire |
| gate_permit_hold_seconds | Thời gian giữ permit |
| gate_interrupted_total | Waiter bị interrupt |
| gate_cancelled_total | Waiter/operation bị cancel |
| gate_permit_release_errors_total | Lỗi release hoặc state imbalance |
| gate_active_after_shutdown | Permit/operation còn giữ khi shutdown |

Tên metric là gợi ý. Semaphore.getQueueLength() chỉ là ước lượng số thread đang chờ và không nên dùng làm admission control. Dùng waiterSlots để giới hạn thực tế; instrument acquire/release để theo dõi active count.

Dùng label cardinality thấp như dependency, gate name và outcome. Không gắn request ID hoặc user ID vào metric label.

## 32. Cách chẩn đoán khi gate bão hòa

| Quan sát | Hướng điều tra |
|---|---|
| Available permits = 0, waiters tăng | Concurrency đang chạm giới hạn |
| Waiter slots đầy, reject tăng | Downstream chậm hoặc admission budget quá nhỏ |
| Permit hold time tăng | Operation giữ tài nguyên lâu hoặc bị block |
| Acquire wait cao nhưng hold time thấp | Burst hoặc fairness/arrival pattern |
| Active count không giảm sau lỗi | Permit leak hoặc task chưa kết thúc |
| Available permits vượt tổng ban đầu | Release thừa/permit inflation |
| Waiters cao, CPU thấp | Có thể đang chờ I/O hoặc dependency |
| Gate bão hòa đồng thời pool bão hòa | Permit cap có thể lớn hơn pool capacity |
| Gate active thấp nhưng queue executor cao | Task chờ ở executor trước khi acquire permit |

Không tăng permit count chỉ vì waiter reject tăng. Trước tiên kiểm tra dependency latency, connection pool, task hold time và resource budget tổng.

## 33. Kiểm thử semaphore và waiter bound

Một test lifecycle nên bao gồm:

1. Khi permit còn, caller acquire ngay.
2. Khi permit hết, caller được phép chờ trong waiterSlots.
3. Khi waiterSlots đầy, caller mới bị reject.
4. Permit được trả, waiter đang chờ được tiếp tục.
5. Timed wait hết hạn, waiter slot được trả.
6. Interrupt/cancellation khi chờ, waiter slot được trả.
7. Operation ném exception, active permit được trả.
8. Executor reject, permit đã acquire trước submit được trả.
9. Task pending bị remove hoặc shutdownNow, permit được cleanup đúng một lần.
10. Task đang chạy bị cancel, permit chỉ được trả sau khi operation ngừng dùng tài nguyên.
11. Concurrent acquire/release không làm available permits vượt capacity.
12. Shutdown ngừng nhận waiter mới và kết thúc waiter hiện có theo policy.

Dùng CountDownLatch, CyclicBarrier hoặc test scheduler để điều khiển thứ tự. Tránh dùng Thread.sleep() làm bằng chứng queue đã đầy hoặc task đã dừng.

## 34. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng một Semaphore | Số waiter có thể tăng không giới hạn | Thêm waiterSlots |
| Dùng acquire() vô hạn | Thread và request context bị giữ lâu | Timed tryAcquire theo deadline |
| Dùng getQueueLength() để admission | Race và số liệu chỉ là ước lượng | Dùng waiter permit riêng |
| Release trong mọi nhánh mà không state | Double release/permit inflation | PermitLease hoặc state machine |
| Không release khi executor reject | Permit leak | Cleanup ở submit failure |
| Release ngay khi future timeout | Operation có thể vẫn đang chạy | Chờ owner thực sự kết thúc |
| Block event loop | Nhiều connection cùng loop bị đình trệ | Async admission hoặc reject |
| Dùng virtual thread để bỏ waiter limit | Heap và context vẫn tăng | Bounded waiter capacity |
| Dùng local semaphore làm global quota | Tổng concurrency tăng theo replica | Tính replica budget hoặc quota phân tán |
| Nested acquire cùng gate | Deadlock do giữ permit chờ permit | Tránh reentrant acquisition |
| Cache permit count từ availablePermits | Quyết định dựa trên snapshot stale | Dùng acquire API nguyên tử |
| Không theo dõi hold time | Khó tìm operation giữ capacity | Histogram permit hold duration |

## 35. Quy trình thiết kế Semaphore gate

1. **Chọn tài nguyên cần bảo vệ:** database, downstream, CPU, file, buffer hoặc native operation.
2. **Định nghĩa một permit:** một operation, một connection hay một đơn vị capacity có trọng số.
3. **Tính active capacity:** theo dependency budget, replica count và reserve.
4. **Đặt waiter capacity:** dựa trên latency, heap/thread budget và burst.
5. **Chọn admission policy:** immediate reject hoặc timed wait.
6. **Gắn deadline:** waiter không chờ lâu hơn remaining request budget.
7. **Định nghĩa lease:** acquire thành công tạo ownership; close trả permit đúng một lần.
8. **Xử lý async:** permit sống tới khi operation thực sự kết thúc.
9. **Xử lý cancellation/shutdown:** waiter slot, pending task và active operation có cleanup riêng.
10. **Instrument và load test:** active, waiters, acquire wait, hold time, rejection và permit balance.

## 36. Checklist review

- [ ] Semaphore giới hạn đúng tài nguyên và concurrency cần bảo vệ.
- [ ] Đã phân biệt active permit với waiter slot.
- [ ] Số waiter có giới hạn hữu hạn.
- [ ] Caller vượt waiter capacity bị reject theo contract.
- [ ] Timed wait không vượt request deadline.
- [ ] Không block event loop hoặc thread cần tiến triển để giải phóng permit.
- [ ] Waiter slot được trả khi acquire thành công, timeout, interrupt hoặc cancel.
- [ ] Active permit chỉ được tạo lease sau khi acquire thành công.
- [ ] Permit được release đúng một lần trên success, exception và cancellation.
- [ ] Async permit sống đến khi operation thật sự kết thúc.
- [ ] Executor reject/remove/shutdownNow có cleanup permit cho task chưa chạy.
- [ ] Queue capacity và in-flight budget được tính riêng.
- [ ] Fairness được chọn theo yêu cầu latency/starvation.
- [ ] Không nested acquire gây deadlock.
- [ ] Local permit count tính theo replica và tổng resource budget.
- [ ] Metrics có active, available, waiters, timeout, rejection và hold time.
- [ ] Đã test saturation, burst, interruption, cancellation và shutdown.

Semaphore giới hạn số operation đang được phép dùng tài nguyên; waiterSlots giới hạn số caller được phép chờ để lấy permit. Hai giới hạn phải đi cùng timeout/deadline và ownership cleanup: trả waiter slot ngay sau khi acquire hoặc khi chờ thất bại, giữ active permit cho tới khi operation thực sự kết thúc, và release đúng một lần trong mọi đường lỗi/cancel/reject. Khi active concurrency, pending waiters và permit hold time đều được quan sát, hệ thống có thể từ chối tải vượt capacity sớm mà không biến hàng chờ thành một nguồn tiêu thụ thread và heap không giới hạn.

