# Semaphore và số giấy phép truy cập tài nguyên

## 1. Semaphore giới hạn điều gì?

Khi nhiều thread cùng muốn dùng một tài nguyên có số lượng hữu hạn, ứng dụng cần giới hạn số thao tác được phép diễn ra đồng thời. Ví dụ: tối đa 20 request gọi một dịch vụ phụ thuộc, tối đa 8 tác vụ dùng chung một nhóm kết nối, hoặc tối đa 3 worker thực hiện một bước xử lý nặng.

`Semaphore` giải quyết bài toán này bằng một số lượng **permit (giấy phép)**. Thread phải lấy đủ permit trước khi đi vào vùng công việc bị giới hạn; khi hoàn tất, nó trả permit để thread khác có thể tiếp tục.

Ví dụ khái niệm với 3 permit:

```text
Semaphore có 3 permit

Thread A acquire -> còn 2 permit
Thread B acquire -> còn 1 permit
Thread C acquire -> còn 0 permit
Thread D acquire -> phải chờ

Thread A hoàn tất và release
Thread D có thể lấy permit vừa được trả
```

Semaphore không quản lý thread nào đang chạy công việc hay object tài nguyên cụ thể nào. Nó chỉ điều phối số permit khả dụng. Ứng dụng chịu trách nhiệm gắn permit với vòng đời công việc và trả permit đúng lúc.

`Semaphore` thuộc `java.util.concurrent`, được đưa vào từ Java 5 và vẫn là API chuẩn hiện đại. Nó phù hợp với giới hạn concurrency, bulkhead và phối hợp producer/consumer theo số lượng; nó không tự tạo giới hạn tốc độ theo giây.

## 2. Tạo Semaphore và ý nghĩa số permit

Khởi tạo semaphore với số permit ban đầu:

```java
import java.util.concurrent.Semaphore;

Semaphore semaphore = new Semaphore(5);
```

Số 5 nghĩa là tối đa năm lượt acquire có thể được cấp ngay nếu không có thread nào đang giữ permit. Thread thứ sáu phải chờ cho đến khi có permit được release.

Có thể chọn fairness:

```java
Semaphore nonFair = new Semaphore(5);
Semaphore fair = new Semaphore(5, true);
```

- `new Semaphore(permits)` mặc định non-fair.
- `new Semaphore(permits, true)` bật fairness, ưu tiên thread chờ lâu hơn theo thứ tự FIFO tại các điểm xếp hàng nội bộ.
- Fairness ảnh hưởng thứ tự cấp permit, không bảo đảm thread được cấp permit sẽ được CPU chạy ngay.
- Fairness có thể giảm throughput khi contention cao.

Permit là số lượng quyền truy cập trừu tượng. Một permit không nhất thiết tương ứng với một object hoặc một thread cụ thể.

## 3. acquire() và release(): cặp thao tác cơ bản

`acquire()` lấy một permit. Nếu không có permit khả dụng, thread chờ cho đến khi được cấp hoặc bị interrupt.

`release()` trả một permit, cho phép waiter khác tiếp tục nếu có.

```java
Semaphore permits = new Semaphore(3);

permits.acquire();
try {
    accessLimitedResource();
} finally {
    permits.release();
}
```

Đây là mẫu cơ bản và quan trọng nhất:

1. Acquire trước khi bắt đầu phần công việc cần giới hạn.
2. Đặt công việc trong `try`.
3. Release trong `finally` để permit được trả cả khi công việc ném exception hoặc return sớm.

Nếu quên release, permit bị giữ lại và hệ thống có thể dần cạn permit dù công việc đã kết thúc. Nếu release nhiều hơn số permit đã acquire theo giao thức, số permit khả dụng có thể tăng vượt giới hạn mà ứng dụng mong muốn.

## 4. Ví dụ giới hạn số request đồng thời

Một service có thể giới hạn số lời gọi đồng thời tới downstream:

```java
import java.util.concurrent.Semaphore;

public final class RemoteGateway {
    private final Semaphore permits = new Semaphore(20);

    public Response call(Request request)
            throws InterruptedException {
        permits.acquire();
        try {
            return invokeRemoteService(request);
        } finally {
            permits.release();
        }
    }

    private Response invokeRemoteService(Request request) {
        // Gọi HTTP client hoặc SDK của ứng dụng.
        return new Response();
    }
}
```

Với 20 permit, tối đa 20 thread đã acquire có thể ở trong phần gọi remote tại cùng thời điểm. Request thứ 21 phải chờ trước khi gọi downstream.

Cách này tạo một bulkhead đơn giản: tải ở một dependency có thể bị giới hạn để giảm nguy cơ làm cạn toàn bộ tài nguyên ứng dụng.

Trong hệ thống thực tế, vẫn cần timeout cho HTTP request và cho việc chờ permit. Nếu không, thread có thể chờ permit quá lâu hoặc giữ permit trong một request bị treo.

## 5. Vì sao acquire phải nằm trước try/finally?

Một lỗi dễ mắc:

```java
try {
    permits.acquire();
    performWork();
} finally {
    permits.release();
}
```

Nếu `acquire()` ném `InterruptedException` trước khi lấy được permit, khối finally vẫn chạy và release một permit chưa từng được acquire. Số permit có thể tăng ngoài ý muốn.

Cách đúng:

```java
permits.acquire();
try {
    performWork();
} finally {
    permits.release();
}
```

Nếu acquire thất bại do interrupt, execution chưa vào try nên không release. Khi acquire thành công, finally bảo đảm trả đúng một permit.

Với code cần bắt interrupt tại chỗ:

```java
try {
    permits.acquire();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}

try {
    performWork();
} finally {
    permits.release();
}
```

Đây là điểm kiểm soát quan trọng để tránh permit leak hoặc permit inflation.

## 6. acquire(int permits): lấy nhiều permit cùng lúc

Semaphore hỗ trợ lấy nhiều permit bằng một lần gọi:

```java
semaphore.acquire(3);
try {
    processBatch();
} finally {
    semaphore.release(3);
}
```

Nếu không có đủ ba permit, thread phải chờ; thao tác acquire nhiều permit được xử lý như một yêu cầu lấy đủ số permit, không cấp dở một phần rồi trả về.

Các overload tương ứng:

- `acquire(int permits)`: chờ đến khi lấy đủ số permit hoặc bị interrupt.
- `release(int permits)`: trả số permit chỉ định.
- `tryAcquire(int permits)`: thử lấy ngay đủ số permit.
- `tryAcquire(int permits, timeout, unit)`: chờ có giới hạn để lấy đủ permit.

Số permit không được âm; truyền số âm sẽ gây `IllegalArgumentException`. Số 0 là yêu cầu không lấy permit nên không làm giảm số permit khả dụng. Nếu logic nghiệp vụ yêu cầu ít nhất một permit, hãy kiểm tra điều kiện dương ở tầng ứng dụng.

Khi lấy nhiều permit, fairness và thứ tự waiter có thể khiến một request lớn chờ lâu trong khi các request nhỏ phía sau cũng bị giữ lại. Chọn đơn vị permit phù hợp với workload và tránh yêu cầu số lượng lớn không cần thiết.

## 7. tryAcquire(): không chờ nếu permit chưa có

`tryAcquire()` thử lấy permit ngay. Nếu không có permit, nó trả `false` thay vì block.

```java
if (permits.tryAcquire()) {
    try {
        performOptionalWork();
    } finally {
        permits.release();
    }
} else {
    recordBusy();
}
```

Cách này hữu ích khi ứng dụng muốn từ chối nhanh, fallback hoặc đưa request vào một hàng đợi khác thay vì chiếm thread để chờ.

Không viết check-then-act bằng `availablePermits()` rồi mới acquire:

```java
// Không an toàn: số permit có thể đổi ngay sau khi đọc.
if (permits.availablePermits() > 0) {
    permits.acquire();
}
```

Một thread khác có thể lấy permit giữa hai thao tác. Dùng `tryAcquire()` trực tiếp để phép thử và lấy permit là một thao tác nguyên tử.

## 8. tryAcquire(timeout, unit): chờ có giới hạn

Nếu ứng dụng cho phép chờ trong một khoảng thời gian hữu hạn:

```java
boolean acquired = permits.tryAcquire(
        500,
        TimeUnit.MILLISECONDS);

if (!acquired) {
    return Response.busy();
}

try {
    return invokeRemoteService();
} finally {
    permits.release();
}
```

Nếu không lấy được permit trong thời gian chờ, phương thức trả `false` và không tiêu thụ permit. Phương thức có thể ném `InterruptedException` nếu thread bị interrupt trong lúc chờ.

Ví dụ hoàn chỉnh cần xử lý cả hai nhánh:

```java
public Response callWithTimeout(Request request) {
    boolean acquired;

    try {
        acquired = permits.tryAcquire(
                500, TimeUnit.MILLISECONDS);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return Response.cancelled();
    }

    if (!acquired) {
        return Response.busy();
    }

    try {
        return invokeRemoteService(request);
    } finally {
        permits.release();
    }
}
```

Timeout ở đây giới hạn thời gian **chờ permit**, không giới hạn thời gian gọi remote sau khi permit đã được cấp. Downstream vẫn cần timeout riêng.

## 9. acquire() có thể bị interrupt

`acquire()` là thao tác interruptible. Nếu thread bị interrupt trong lúc chờ permit, nó ném `InterruptedException` và không lấy được permit.

Hai cách xử lý thường gặp:

- Truyền `InterruptedException` lên caller để tầng trên quyết định hủy.
- Bắt exception ở ranh giới phù hợp, thực hiện cleanup và khôi phục interrupt status bằng `Thread.currentThread().interrupt()`.

```java
public void process() throws InterruptedException {
    permits.acquire();
    try {
        doWork();
    } finally {
        permits.release();
    }
}
```

Không nuốt interrupt rồi tiếp tục vòng lặp chờ permit như chưa có gì xảy ra. Interrupt thường là tín hiệu shutdown hoặc cancellation.

## 10. acquireUninterruptibly(): chỉ dùng khi thực sự cần

`acquireUninterruptibly()` chờ lấy permit mà không kết thúc bằng `InterruptedException`. Nếu thread bị interrupt trong lúc chờ, nó vẫn tiếp tục đợi; khi lấy được permit, interrupt status được giữ lại.

```java
permits.acquireUninterruptibly();
try {
    performShortCriticalOperation();
} finally {
    permits.release();
}
```

Phương thức này có thể làm shutdown chậm vì thread không rời thao tác chờ chỉ do interrupt. Chỉ dùng khi hợp đồng nghiệp vụ yêu cầu phải lấy permit bất kể interrupt; với worker và service thông thường, acquire interruptible thường dễ quản lý lifecycle hơn.

## 11. Binary semaphore không hoàn toàn giống mutex

Semaphore khởi tạo với một permit thường được gọi là binary semaphore:

```java
Semaphore binary = new Semaphore(1);
```

Nó có thể giới hạn một thread tại một thời điểm trong vùng công việc. Tuy nhiên, binary semaphore không có ownership theo thread như mutex hoặc `ReentrantLock`:

- Thread A có thể acquire permit.
- Thread B có thể release permit dù B chưa acquire.
- Semaphore không kiểm tra thread nào đang sở hữu permit.
- Semaphore không tái nhập theo thread.
- Một thread đang giữ permit mà gọi acquire lần nữa sẽ chờ nếu không còn permit, có thể tự chặn.

Vì vậy, binary semaphore không phải thay thế trực tiếp cho mutex có ownership. Nó phù hợp với giao thức truyền permit hoặc signaling giữa các thread. Nếu cần mutual exclusion với quy tắc ownership, reentrancy và Condition, dùng `Lock` hoặc `synchronized`.

## 12. Release không cần cùng thread đã acquire

Khác với lock, `Semaphore.release()` không yêu cầu thread gọi nó phải là thread đã acquire permit trước đó.

Ví dụ:

```java
Semaphore completion = new Semaphore(0);

Thread worker = new Thread(() -> {
    performWork();
    completion.release();
});

worker.start();

// Thread điều phối chờ worker báo hoàn tất.
completion.acquire();
```

Thread worker release permit; thread điều phối acquire permit. Đây là một giao thức signaling hợp lệ.

Đặc tính này hữu ích cho producer-consumer, completion signal hoặc truyền quyền giữa các thread. Nhưng nó cũng có nghĩa Semaphore không tự phát hiện lỗi release sai thread hoặc release thừa; ứng dụng phải quản lý số permit theo giao thức của mình.

Nếu mục tiêu chỉ là chờ một sự kiện xảy ra một lần, `CountDownLatch` có thể diễn đạt ý định rõ hơn. Semaphore phù hợp khi cần số lượng permit có thể acquire/release nhiều lần.

## 13. Semaphore không tái nhập

Semaphore không ghi nhận thread sở hữu permit. Nếu chỉ có một permit:

```java
Semaphore semaphore = new Semaphore(1);

semaphore.acquire();
try {
    semaphore.acquire(); // Thread tự chờ vì permit đã hết.
} finally {
    semaphore.release();
}
```

Lời gọi acquire thứ hai sẽ block và thread không thể đi tới finally để release lần đầu. Đây là self-deadlock.

Nếu cần một khóa có reentrancy, dùng `ReentrantLock`. Nếu cần giới hạn số thao tác đồng thời, semaphore vẫn phù hợp; hãy tránh acquire lặp trong cùng call path nếu không có thiết kế permit đủ rõ.

## 14. Fairness: FIFO tại điểm xếp hàng, không phải thứ tự chạy tuyệt đối

Fair semaphore ưu tiên các thread chờ lâu hơn theo thứ tự FIFO tại những điểm nội bộ nơi thao tác acquire xếp hàng. Nó giúp giảm khả năng một thread mới liên tục vượt mặt waiter cũ.

Tuy nhiên:

- FIFO cấp permit không bảo đảm thứ tự thực thi trên CPU.
- Thread được cấp permit có thể chưa được scheduler chạy ngay.
- Fairness có chi phí quản lý hàng đợi và có thể giảm throughput.
- Fairness không áp dụng đồng đều cho mọi phương thức.

Một chi tiết quan trọng: `tryAcquire()` không có timeout **không tôn trọng fairness setting**; nó có thể lấy permit nếu có ngay cả khi waiter khác đang xếp hàng. Nếu muốn thử ngay nhưng vẫn tôn trọng fairness, dùng overload timed như `tryAcquire(0, TimeUnit.SECONDS)`; overload này tuân theo fairness policy và có thể ném `InterruptedException`.

Chọn fairness theo yêu cầu latency và starvation, rồi đo dưới tải thật. Không bật fair mode chỉ vì nghĩ nó luôn nhanh hoặc luôn công bằng tuyệt đối.

## 15. availablePermits(): số permit khả dụng để quan sát

`availablePermits()` trả số permit hiện có tại thời điểm gọi:

```java
int available = semaphore.availablePermits();
System.out.println("available permits = " + available);
```

Đây là metric quan sát, không phải reservation. Giá trị có thể đổi ngay sau khi đọc vì thread khác có thể acquire hoặc release.

Dùng nó cho monitoring, log hoặc chẩn đoán; không dùng để quyết định rằng một thao tác acquire sau đó chắc chắn thành công.

Nếu cần lấy permit, gọi `acquire` hoặc `tryAcquire`. Đừng kiểm tra số permit rồi giả định quyền truy cập đã được giữ.

## 16. drainPermits(): thu hồi các permit đang khả dụng

`drainPermits()` lấy toàn bộ permit hiện đang khả dụng và trả về số permit đã lấy. Các permit đang được thread khác giữ không bị thu hồi.

```java
Semaphore semaphore = new Semaphore(5);

int drained = semaphore.drainPermits();
System.out.println("drained = " + drained);
```

Sau thao tác, số permit khả dụng được đưa về 0 theo kết quả drain tại thời điểm thao tác. Phương thức này có thể hữu ích khi cần tạm ngăn cấp permit mới hoặc thực hiện một giao thức điều phối đặc biệt.

Không dùng `drainPermits()` như thao tác shutdown chung nếu chưa có giao thức rõ ràng cho các thread đang giữ permit và các waiter. Những thread đang giữ permit vẫn có thể release sau đó, làm số permit khả dụng tăng trở lại.

## 17. Semaphore và memory visibility

`Semaphore` có memory consistency guarantee: các hành động trong một thread trước khi gọi `release()` xảy ra trước các hành động sau một lần `acquire()` thành công tương ứng ở thread khác.

Ví dụ producer công bố dữ liệu rồi release; consumer acquire trước khi đọc:

```java
import java.util.concurrent.Semaphore;

public final class SemaphoreVisibilityDemo {
    private static final class SharedResult {
        String value;
    }

    public static void main(String[] args) {
        final SharedResult result = new SharedResult();
        final Semaphore ready = new Semaphore(0);

        // Producer
        Thread producer = new Thread(() -> {
            result.value = "completed";
            ready.release();
        });

        // Consumer
        Thread consumer = new Thread(() -> {
            try {
                ready.acquire();
                System.out.println(result.value);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        producer.start();
        consumer.start();
    }
}
```

Khi consumer acquire thành công permit được producer release, cập nhật trước release được công bố tới consumer theo memory consistency guarantee.

Đây là ví dụ signaling với một permit. Nếu có nhiều producer/consumer hoặc nhiều lần cập nhật, phải thiết kế rõ phép release nào tương ứng với acquire nào và tránh cho phép consumer đọc state chưa được công bố.

Semaphore không tự bảo vệ mọi mutation của object sau khi publish; các cập nhật tiếp theo vẫn cần một giao thức đồng bộ phù hợp.

## 18. Giới hạn concurrency khác với giới hạn tốc độ

Semaphore giới hạn số thao tác đang ở trong vùng được bảo vệ cùng lúc. Nó không giới hạn số thao tác được phép bắt đầu trong một giây.

Ví dụ:

- 10 permit có nghĩa tối đa 10 thao tác đồng thời đang giữ permit.
- Nếu mỗi thao tác hoàn tất trong 1 ms, hệ thống vẫn có thể xử lý hàng nghìn thao tác mỗi giây.
- Nếu mỗi thao tác mất 10 giây, throughput sẽ thấp hơn dù vẫn có 10 permit.

Để giới hạn request theo thời gian (ví dụ 100 request/giây), cần rate limiter/token bucket hoặc cơ chế lịch cấp token. Có thể kết hợp semaphore để giới hạn concurrency và rate limiter để giới hạn tốc độ.

Đừng gọi Semaphore là rate limiter nếu nó chỉ đếm permit đang được giữ.

## 19. Semaphore không phải thread pool hoặc resource pool

Semaphore chỉ điều phối số permit. Nó không:

- Tạo hoặc quản lý thread.
- Lưu task chờ như executor queue.
- Tạo, lấy hoặc trả object connection.
- Tự timeout công việc đang chạy.
- Tự hủy công việc khi caller bị timeout.

Ví dụ nếu cần tối đa 8 kết nối database, connection pool chuyên dụng thường quản lý cả vòng đời connection, validation, timeout và trả connection. Semaphore có thể bổ sung giới hạn concurrency ở một tầng khác, nhưng không thay thế connection pool.

Tương tự, `ThreadPoolExecutor` giới hạn worker và quản lý task queue; Semaphore giới hạn số hoạt động đi qua một vùng code. Hai cơ chế có thể kết hợp nếu mỗi cái có trách nhiệm rõ ràng, nhưng tránh giới hạn trùng lặp khiến request chờ ở nhiều hàng đợi không cần thiết.

## 20. Chọn số permit và tránh quá tải downstream

Số permit nên dựa trên năng lực tài nguyên bị giới hạn, không chỉ dựa vào số CPU hoặc số thread của ứng dụng.

Các yếu tố cần cân nhắc:

- Số connection thực sự có sẵn.
- Giới hạn concurrency của remote API.
- Latency và timeout của downstream.
- Số request đang chờ ở tầng trên.
- Thời gian giữ permit trung bình và percentile cao.
- Tải burst và khả năng từ chối/fallback.

Nếu permit quá lớn, semaphore không bảo vệ được downstream. Nếu quá nhỏ, throughput có thể thấp và request chờ lâu. Hãy đo queueing delay, thời gian giữ permit, số lần tryAcquire thất bại và tỷ lệ timeout.

Không tăng permit chỉ vì thấy availablePermits bằng 0; đó có thể là dấu hiệu hệ thống đang đạt đúng giới hạn bảo vệ tài nguyên.

## 21. Theo dõi semaphore mà không dùng metric như điều kiện đồng bộ

Các phương thức quan sát:

```java
int available = semaphore.availablePermits();
boolean queued = semaphore.hasQueuedThreads();
int waiters = semaphore.getQueueLength();
```

- `availablePermits()`: ước lượng permit đang khả dụng.
- `hasQueuedThreads()`: cho biết có thread đang chờ hay không tại thời điểm quan sát.
- `getQueueLength()`: ước lượng số thread đang chờ.

Đây là thông tin chẩn đoán, không phải snapshot transaction. Giá trị có thể thay đổi ngay khi thread khác acquire, release hoặc rời queue.

Có thể export gauge/counter ở tầng ứng dụng:

- Permit đang khả dụng.
- Số waiter ước lượng.
- Số lần acquire timeout.
- Thời gian chờ permit.
- Thời gian giữ permit.
- Số request bị từ chối nhanh.
- Số lần release theo workflow.

Không dùng `getQueueLength()` để quyết định logic nghiệp vụ như “nếu không có waiter thì bỏ qua acquire”; hãy gọi thao tác acquire/tryAcquire phù hợp.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Acquire rồi quên release | Permit leak, hệ thống dần cạn permit | Release trong finally |
| Đặt acquire bên trong try nhưng release vô điều kiện | Interrupt trước acquire vẫn release permit | Acquire thành công rồi mới vào try/finally |
| Release nhiều hơn permit đã acquire theo giao thức | Số permit vượt giới hạn dự kiến | Quản lý ownership logic và kiểm thử đường lỗi |
| Dùng availablePermits check rồi acquire | Race check-then-act | Dùng tryAcquire trực tiếp |
| Nghĩ binary semaphore là mutex có ownership | Thread khác có thể release | Dùng Lock nếu cần ownership |
| Nghĩ semaphore tái nhập | Thread có thể tự block khi acquire lần hai | Tránh nested acquire hoặc dùng ReentrantLock |
| Dùng semaphore để rate limit | Không giới hạn số request mỗi giây | Dùng token bucket/rate limiter |
| Nghĩ semaphore quản lý connection/thread | Không quản lý lifecycle tài nguyên | Dùng pool/executor chuyên dụng |
| Bỏ qua InterruptedException | Worker khó shutdown | Truyền hoặc khôi phục interrupt |
| Dùng fairness và nghĩ FIFO tuyệt đối | Lẫn lộn cấp permit với scheduling | Hiểu fairness tại điểm xếp hàng |
| Dùng tryAcquire() không timeout và kỳ vọng fair | Có thể vượt waiter đang xếp hàng | Dùng timed acquire nếu cần tôn trọng fairness |
| Drain permit mà không quản lý waiter/holder | Workflow có thể kẹt hoặc permit quay lại | Xây giao thức điều phối rõ ràng |

## 23. Bài thực hành

**Bối cảnh:** Một API gateway chỉ cho phép tối đa 10 request đồng thời tới dịch vụ báo cáo. Request không lấy được permit trong 300 ms phải trả lỗi quá tải.

### Bài A — Giới hạn concurrency

1. Tạo Semaphore với 10 permit.
2. Cho nhiều thread gọi một công việc giả lập mất 1 giây.
3. Acquire trước công việc và release trong finally.
4. Ghi nhận số tác vụ đồng thời cực đại.
5. Xác minh không vượt quá 10 khi mọi đường code tuân thủ permit protocol.

### Bài B — Timeout và interrupt

1. Dùng `tryAcquire(300, TimeUnit.MILLISECONDS)`.
2. Nếu timeout, trả kết quả busy.
3. Interrupt một thread đang chờ permit.
4. Xác minh acquire không lấy permit khi ném InterruptedException.
5. Bảo đảm interrupt status được truyền hoặc khôi phục đúng tầng.

### Bài C — Fair và non-fair

1. Tạo hai semaphore có cùng số permit nhưng fairness khác nhau.
2. Khởi chạy nhiều waiter theo thứ tự xác định.
3. Dùng acquire có timeout và ghi thời điểm được cấp.
4. So sánh thứ tự cấp permit, throughput và độ trễ.
5. Thử untimed `tryAcquire()` khi có waiter để quan sát việc nó có thể vượt waiter; so sánh với `tryAcquire(0, TimeUnit.SECONDS)` trong fair mode.

### Bài D — Binary semaphore và ownership

1. Tạo semaphore một permit.
2. Thread A acquire.
3. Thread B release.
4. Giải thích vì sao thao tác hợp lệ theo Semaphore nhưng không giống mutex ownership.
5. So sánh với ReentrantLock.

### Bài E — Phân biệt concurrency limit và rate limit

1. Tạo 5 permit và chạy tác vụ rất ngắn.
2. Đếm số request hoàn tất mỗi giây.
3. Quan sát throughput có thể lớn hơn 5 request/giây dù chỉ 5 permit.
4. Thiết kế thêm token bucket hoặc rate limiter.
5. Giải thích hai giới hạn có thể kết hợp như thế nào.

**Tiêu chí hoàn thành:** giải thích đúng permit lifecycle, bảo đảm acquire/release cân bằng, phân biệt semaphore với mutex và rate limiter, xử lý timeout/interrupt/fairness, và chọn số permit theo năng lực tài nguyên.

## 24. Ghi nhớ trọng tâm

- Semaphore giữ một số lượng permit; acquire lấy permit, release trả permit.
- Dùng try/finally để bảo đảm release sau khi acquire thành công.
- Đặt acquire trước try/finally để không release permit khi acquire bị interrupt.
- acquire(n) yêu cầu đủ n permit; release(n) trả n permit.
- tryAcquire không chờ; timed tryAcquire giới hạn thời gian chờ và có thể bị interrupt.
- Semaphore không có ownership theo thread; thread khác có thể release permit đã được thread khác acquire.
- Binary semaphore không hoàn toàn là mutex; Semaphore không tái nhập.
- Fair mode ưu tiên waiter tại điểm xếp hàng nhưng không bảo đảm thứ tự chạy CPU; untimed tryAcquire không tôn trọng fairness.
- availablePermits và queue-length getters chỉ phục vụ quan sát, không thay thế thao tác acquire nguyên tử.
- release trước acquire tạo memory visibility theo memory consistency guarantee của Semaphore.
- Semaphore giới hạn concurrency, không giới hạn request mỗi giây; dùng rate limiter cho rate control.
- Semaphore không quản lý thread, task queue hoặc vòng đời connection; kết hợp executor/resource pool khi cần.
- Permit leak làm giảm khả năng tiến triển; release thừa làm tăng số quyền truy cập ngoài giới hạn dự kiến.

### Tài liệu tham khảo chuẩn

- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Java SE API — java.util.concurrent package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
