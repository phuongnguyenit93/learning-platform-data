# acquire, tryAcquire, release và cân bằng giấy phép

## 1. Semaphore quản lý quyền truy cập bằng permit

Trong ứng dụng nhiều luồng, có những tài nguyên chỉ cho phép một số lượng thao tác đồng thời nhất định. Ví dụ:

- Một HTTP client chỉ nên có tối đa 30 request đang chạy tới một dịch vụ.
- Một nhóm worker chỉ được dùng tối đa 8 kết nối database cùng lúc.
- Một bộ xử lý ảnh chỉ chạy 4 tác vụ nặng đồng thời để giữ CPU và bộ nhớ ổn định.
- Một dịch vụ bên ngoài giới hạn số phiên làm việc đang hoạt động.

`Semaphore` biểu diễn giới hạn đó bằng một số **permit**. Thread cần tài nguyên phải lấy permit trước khi sử dụng; khi hoàn tất, nó trả permit lại. Semaphore chỉ cho phép số lượng thao tác đã acquire permit cùng lúc theo giới hạn được cấu hình.

Khác với lock thông thường, semaphore có thể cấp nhiều permit và không gắn quyền release với chính thread đã acquire. Vì vậy, nó phù hợp để giới hạn số lượng hoạt động đồng thời hoặc biểu diễn số lượng tài nguyên có sẵn.

Semaphore được đưa vào từ Java 5 trong `java.util.concurrent` và vẫn là API chuẩn áp dụng trong Java hiện đại. Bài này tập trung vào ba thao tác cốt lõi `acquire()`, `tryAcquire()` và `release()`, cùng cách giữ cân bằng permit trong mọi đường chạy.

Sau bài học, bạn có thể:

1. Giải thích permit và cách semaphore kiểm soát concurrency.
2. Dùng `acquire()`, `tryAcquire()`, `tryAcquire(timeout, unit)` và `release()`.
3. Đảm bảo permit được trả lại khi tác vụ thành công hoặc ném exception.
4. Hiểu khác biệt giữa fairness và barging.
5. Acquire hoặc release nhiều permit cho tài nguyên có trọng số.
6. Quản lý permit khi công việc chuyển qua thread khác hoặc hoàn tất bất đồng bộ.
7. Phân biệt semaphore với lock, blocking queue và rate limiter.
8. Nhận diện permit leak, over-release, starvation và deadlock do acquire lồng nhau.

## 2. Mô hình permit và giới hạn đồng thời

Một semaphore được tạo với số permit ban đầu:

```java
import java.util.concurrent.Semaphore;

Semaphore semaphore = new Semaphore(3);
```

Giả sử semaphore có 3 permit:

- Ba thread có thể acquire thành công và cùng đi vào vùng công việc được bảo vệ.
- Thread thứ tư gọi `acquire()` sẽ chờ cho tới khi có permit được release.
- Khi một thread release permit, một thread đang chờ có thể tiếp tục.

Mô hình đơn giản:

```text
Tổng permit: 3

Thread A acquire -> còn 2 permit
Thread B acquire -> còn 1 permit
Thread C acquire -> còn 0 permit
Thread D acquire -> phải chờ

Thread B hoàn tất và release -> có 1 permit
Thread D có thể acquire -> còn 0 permit
```

Nếu semaphore chỉ được dùng để giới hạn một loại tài nguyên và mọi lần acquire đều được cân bằng bởi một lần release tương ứng, có thể hình dung:

```text
permit khả dụng + permit đang được giữ = tổng sức chứa
```

Đây là invariant kế toán hữu ích khi review. Nó giả định không có thao tác thay đổi số permit độc lập như drain/reduce và không có release thừa.

### 2.1. Semaphore đếm và binary semaphore

- **Counting semaphore:** có nhiều permit, ví dụ `new Semaphore(10)` để giới hạn tối đa 10 thao tác đồng thời.
- **Binary semaphore:** có một permit, ví dụ `new Semaphore(1)` để chỉ cho phép một thao tác đi qua tại một thời điểm.

Binary semaphore có thể được dùng như một cơ chế loại trừ đơn giản, nhưng không hoàn toàn tương đương `ReentrantLock`:

- Semaphore không theo dõi thread sở hữu permit.
- Một thread khác có thể gọi release.
- Semaphore không reentrant; cùng thread acquire lại permit duy nhất có thể tự chặn.
- Lock cung cấp ownership, reentrancy và các khả năng như `Condition`.

Nếu mục tiêu là bảo vệ critical section với ownership theo thread, `Lock` hoặc `synchronized` thường diễn đạt đúng ý định hơn.

## 3. acquire(): chờ cho đến khi lấy được permit

`acquire()` lấy một permit. Nếu chưa có permit, thread chờ cho đến khi một permit được release hoặc thread bị interrupt.

```java
import java.util.concurrent.Semaphore;

Semaphore semaphore = new Semaphore(2);

semaphore.acquire();
try {
    accessLimitedResource();
} finally {
    semaphore.release();
}
```

`acquire()` là thao tác interruptible và khai báo `InterruptedException`. Caller cần chọn chính sách khi bị interrupt: truyền exception lên, dừng tác vụ hoặc khôi phục interrupt status nếu không thể truyền tiếp.

Ví dụ method truyền exception:

```java
void process() throws InterruptedException {
    semaphore.acquire();
    try {
        doWork();
    } finally {
        semaphore.release();
    }
}
```

Nếu không thể khai báo checked exception, có thể khôi phục interrupt status rồi kết thúc:

```java
void processSafely() {
    boolean acquired = false;

    try {
        semaphore.acquire();
        acquired = true;
        doWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        if (acquired) {
            semaphore.release();
        }
    }
}
```

Cờ `acquired` giúp chỉ release khi lần acquire thực sự thành công. Với mẫu `acquire()` đặt trước `try` như ví dụ đầu tiên, chỉ cần vào `try` sau khi acquire trả về thành công.

### 3.1. acquireUninterruptibly()

`acquireUninterruptibly()` chờ lấy permit nhưng không kết thúc việc chờ chỉ vì thread bị interrupt. Nếu thread bị interrupt trong lúc chờ, nó tiếp tục đợi; interrupt status được giữ lại khi phương thức hoàn tất.

Chỉ dùng khi contract của tác vụ yêu cầu phải lấy permit và không có cách hủy chờ phù hợp. Trong service xử lý request hoặc shutdown có deadline, thao tác interruptible thường dễ phối hợp lifecycle hơn.

## 4. release(): trả permit lại

`release()` trả một permit về semaphore. Nếu có thread đang chờ, một thread có thể được đánh thức để acquire permit đó.

```java
semaphore.acquire();
try {
    callExternalService();
} finally {
    semaphore.release();
}
```

Đặt release trong `finally` để bảo đảm permit được trả khi phần công việc ném exception. Nếu quên release, permit bị giữ mãi; sau đủ số lần rò rỉ, semaphore không còn permit và các thread mới có thể chờ vô hạn.

### 4.1. Semaphore không kiểm tra thread gọi release có từng acquire hay chưa

Đây là khác biệt quan trọng so với `ReentrantLock`. Semaphore không gắn permit với thread cụ thể. Bất kỳ thread nào có tham chiếu tới semaphore đều có thể gọi `release()`.

Điều này hữu ích khi một thread nhận công việc nhưng thread khác hoàn tất và trả permit, chẳng hạn callback hoàn tất request bất đồng bộ. Tuy nhiên, nó cũng có nghĩa semaphore không tự phát hiện release nhầm hoặc release hai lần.

Ví dụ lỗi:

```java
Semaphore semaphore = new Semaphore(1);

semaphore.acquire();
semaphore.release();
semaphore.release(); // Release thừa: số permit tăng lên 2.
```

Release thừa làm giới hạn concurrency ban đầu bị nới lỏng ngoài ý muốn. Nếu semaphore đại diện cho tối đa một kết nối, permit thừa có thể khiến hai caller cùng nghĩ rằng họ được quyền sử dụng một tài nguyên duy nhất.

### 4.2. Cân bằng permit là trách nhiệm của ứng dụng

Với semaphore dùng để giới hạn tài nguyên, hãy xác định rõ:

- Đường code nào acquire permit.
- Sự kiện nào kết thúc thời gian sử dụng tài nguyên.
- Thành phần nào chịu trách nhiệm release.
- Cancellation hoặc timeout có trả permit không.
- Callback có thể chạy nhiều lần hay không.
- Có nhánh exception nào bỏ qua release không.

Nên có một nơi chịu trách nhiệm release và bảo đảm nó chỉ chạy đúng một lần. Với API bất đồng bộ, có thể dùng trạng thái completion nguyên tử để chống callback hoàn tất lặp.

## 5. Mẫu chuẩn: acquire thành công thì release đúng một lần

Một mẫu dễ review là chỉ bước vào `try/finally` sau khi acquire thành công:

```java
Result execute(Semaphore semaphore) throws InterruptedException {
    semaphore.acquire();
    try {
        return performOperation();
    } finally {
        semaphore.release();
    }
}
```

Nếu dùng `tryAcquire()`, phải kiểm tra boolean trước:

```java
if (!semaphore.tryAcquire()) {
    return fallback();
}

try {
    return performOperation();
} finally {
    semaphore.release();
}
```

Không viết release vô điều kiện khi acquire có thể thất bại:

```java
try {
    if (!semaphore.tryAcquire()) {
        return fallback();
    }
    performOperation();
} finally {
    semaphore.release(); // Sai: vẫn chạy khi tryAcquire trả false.
}
```

Mẫu sai này có thể tạo permit thừa và phá vỡ giới hạn concurrency.

### 5.1. Tách phần acquire khỏi phần sử dụng permit

Khi code có nhiều nhánh return hoặc exception, hãy giữ vùng sở hữu permit rõ ràng. Một biến boolean `acquired` có thể hữu ích khi acquire nằm bên trong `try`:

```java
boolean acquired = false;

try {
    acquired = semaphore.tryAcquire(200, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return fallback();
    }

    return performOperation();
} finally {
    if (acquired) {
        semaphore.release();
    }
}
```

Không cần dùng cờ nếu cấu trúc code đã bảo đảm mọi đường vào `try` đều đi sau acquire thành công. Mục tiêu là tránh cả permit leak lẫn over-release.

## 6. tryAcquire(): thử ngay, không chờ

`tryAcquire()` thử lấy một permit ngay tại thời điểm gọi:

- Trả `true` nếu lấy được permit.
- Trả `false` nếu hiện không có permit khả dụng.
- Không chờ cho tới khi permit được release.

Ví dụ:

```java
if (!semaphore.tryAcquire()) {
    return Response.busy();
}

try {
    return processRequest();
} finally {
    semaphore.release();
}
```

Cách này phù hợp khi caller có fallback rõ ràng: trả trạng thái bận, bỏ qua một lần chạy trùng, đưa yêu cầu vào hàng đợi khác hoặc dùng một phương án dự phòng.

`false` không nhất thiết là lỗi hệ thống. Nó chỉ nói rằng lần thử này không lấy được permit; thread khác có thể release ngay sau đó.

### 6.1. tryAcquire không có nghĩa công việc được thực hiện nhanh

`tryAcquire()` không chờ permit. Nhưng sau khi lấy được permit, phần công việc có thể chạy lâu hoặc block vì I/O, lock khác hay dịch vụ ngoài. Nếu cần giới hạn thời gian toàn operation, phải quản lý deadline riêng.

### 6.2. tryAcquire(0, unit) khác tryAcquire()

Overload timed với timeout bằng zero vẫn có thể ném `InterruptedException` và tôn trọng fairness policy của semaphore. Trong khi đó, `tryAcquire()` không tham gia hàng đợi fairness và có thể lấy permit ngay cả khi có thread khác đã chờ trước.

Vì vậy, khi cần một lần thử không chờ nhưng vẫn muốn tuân thủ fairness và quan sát interrupt, có thể dùng:

```java
boolean acquired =
        semaphore.tryAcquire(0, TimeUnit.SECONDS);
```

Đây là khác biệt có ý nghĩa khi semaphore được tạo ở chế độ fair.

## 7. tryAcquire(timeout, unit): chờ có giới hạn

Timed `tryAcquire` cho phép chờ tối đa một khoảng thời gian để lấy permit:

```java
boolean acquired =
        semaphore.tryAcquire(300, TimeUnit.MILLISECONDS);

if (!acquired) {
    return fallback();
}

try {
    return callDownstream();
} finally {
    semaphore.release();
}
```

Phương thức:

- Trả `true` nếu lấy đủ permit trong thời hạn.
- Trả `false` nếu hết thời gian mà chưa lấy được.
- Ném `InterruptedException` nếu thread bị interrupt trong lúc chờ.

Timeout chỉ giới hạn **thời gian chờ permit**, không giới hạn thời gian chạy `callDownstream()` sau khi acquire.

### 7.1. Dùng deadline tổng cho nhiều bước

Nếu một request có deadline 500 ms và cần chờ semaphore trước khi gọi dịch vụ, không nên dùng timeout 500 ms rồi tiếp tục thực hiện các bước khác mà không tính thời gian còn lại.

Dùng `System.nanoTime()` để tạo deadline đơn điệu:

```java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(500);

long remaining = deadline - System.nanoTime();
if (remaining <= 0
        || !semaphore.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    return fallback();
}

try {
    return callDownstreamWithDeadline(deadline);
} finally {
    semaphore.release();
}
```

`nanoTime()` phù hợp đo thời gian trôi qua. Không dùng `currentTimeMillis()` để tính deadline elapsed-time vì wall clock có thể được điều chỉnh.

## 8. Fairness: thứ tự cấp permit cho thread đang chờ

Semaphore có thể được tạo với chính sách fair:

```java
Semaphore fairSemaphore = new Semaphore(5, true);
Semaphore nonFairSemaphore = new Semaphore(5, false);
```

- Fair semaphore ưu tiên các thread chờ theo thứ tự FIFO tại điểm xếp hàng nội bộ.
- Non-fair semaphore có thể cho thread mới lấy permit trước thread đã chờ.
- Fairness có thể giảm starvation do cạnh tranh nhưng thường có chi phí điều phối và throughput.
- Fairness không đảm bảo thread được scheduler chạy ngay sau khi nhận permit.

Một chi tiết quan trọng: `tryAcquire()` không tuân theo fairness setting. Nó có thể barging, lấy permit mới release ngay cả khi có thread đang xếp hàng. Các overload timed `tryAcquire`, kể cả timeout bằng zero, tôn trọng fairness policy.

### 8.1. Fairness không phải thứ tự hoàn tất công việc

FIFO ở đây liên quan đến thứ tự cạnh tranh acquire permit. Nó không bảo đảm công việc của thread được cấp permit trước sẽ hoàn tất trước, vì thời gian xử lý và lịch CPU có thể khác nhau.

Nếu nghiệp vụ cần thứ tự xử lý FIFO, hãy dùng queue hoặc một cơ chế scheduling phù hợp; không suy ra thứ tự hoàn tất từ fair semaphore.

### 8.2. Khi nào bật fair?

Dùng fair semaphore khi thứ tự chờ và giảm nguy cơ một thread bị bỏ đói quan trọng hơn throughput tối đa. Dùng non-fair khi ưu tiên hiệu năng và thời gian chờ không cần FIFO nghiêm ngặt.

Hãy đo dưới workload đại diện. Fairness không sửa được permit leak, over-release, downstream chậm hoặc việc giữ permit quá lâu.

## 9. Acquire và release nhiều permit

Semaphore hỗ trợ thao tác nhiều permit:

- `acquire(n)` chờ đến khi có đủ n permit rồi lấy tất cả.
- `tryAcquire(n)` thử lấy đủ n permit ngay.
- `tryAcquire(n, timeout, unit)` chờ tối đa thời hạn để lấy đủ n permit.
- `release(n)` trả n permit.

Ví dụ tài nguyên có trọng số:

```java
Semaphore capacity = new Semaphore(10);

int required = 3;
capacity.acquire(required);
try {
    processBatchOfThreeUnits();
} finally {
    capacity.release(required);
}
```

Nếu batch cần ba đơn vị capacity, acquire ba permit trước khi chạy. Không lấy từng permit một rồi giữ một phần trong khi chờ phần còn lại nếu có thể tránh; cách đó có thể gây hold-and-wait và làm giảm tiến triển.

### 9.1. Acquire nhiều permit là lấy đủ, không lấy một phần

Nếu gọi `acquire(3)`, thao tác chỉ hoàn tất khi lấy được đủ ba permit. Nó không trả về sau khi lấy được một hoặc hai permit.

Tương tự, `tryAcquire(3)` trả false nếu không lấy đủ cả ba. Không có trạng thái thành công một phần mà caller phải tự đoán số permit đã lấy.

### 9.2. Cân bằng đúng số lượng

Nếu acquire ba permit thành công, đường hoàn tất phải release ba permit đúng một lần. Release một permit sẽ làm rò hai permit; release bốn permit sẽ tạo thêm một permit ngoài sức chứa ban đầu.

Có thể lưu số permit đã acquire trong biến final hoặc một đối tượng scope để tránh nhầm lẫn giữa số lượng yêu cầu và số lượng thực tế.

## 10. Semaphore không gắn ownership với thread

Khác với `ReentrantLock`, semaphore không kiểm tra thread nào đang giữ permit. Một thread có thể acquire, sau đó một thread khác release.

Ví dụ hợp lệ trong một giao thức bất đồng bộ:

```java
Semaphore inFlight = new Semaphore(20);

void submitAsync(Request request) {
    if (!inFlight.tryAcquire()) {
        reject(request);
        return;
    }

    try {
        client.sendAsync(request)
                .whenComplete((response, failure) -> {
                    try {
                        completeRequest(request, response, failure);
                    } finally {
                        inFlight.release();
                    }
                });
    } catch (RuntimeException submissionFailure) {
        inFlight.release();
        throw submissionFailure;
    }
}
```

Thread nhận request acquire permit; callback có thể chạy trên thread khác và release khi request hoàn tất. Điều này hợp lệ với semaphore.

Tuy nhiên, ví dụ cần bảo đảm callback chỉ hoàn tất một lần theo contract của API. Nếu cả callback và nhánh lỗi submit cùng release cho một request, permit sẽ bị trả hai lần. Thiết kế thực tế nên có một nơi sở hữu completion và release duy nhất, kể cả khi cancellation hoặc timeout cạnh tranh với callback.

### 10.1. Semaphore không phải lock reentrant

Với semaphore có một permit, nếu cùng thread acquire rồi lại acquire lần nữa mà chưa release lần đầu, thread sẽ chờ như bất kỳ thread nào khác. Semaphore không nhận diện reentrancy.

Nếu code gọi lồng nhau, tránh acquire lặp cùng semaphore mà không có kế hoạch permit rõ ràng.

## 11. Memory consistency: release công bố dữ liệu cho acquire sau đó

Semaphore không chỉ đếm permit. API còn quy định memory consistency effect:

> Các hành động trong một thread trước khi gọi `release()` xảy ra-before các hành động tiếp theo của một thread khác sau khi `acquire()` thành công.

Điều này cho phép dùng release/acquire như một cạnh đồng bộ khi chuyển trạng thái giữa các thread.

Ví dụ:

```java
final class ResultBox {
    int value;
}

Semaphore ready = new Semaphore(0);
ResultBox result = new ResultBox();

// Producer
result.value = 42;
ready.release();

// Consumer
ready.acquire();
System.out.println(result.value); // 42
```

Producer ghi `value` trước release. Consumer acquire thành công sau đó, nên thao tác đọc sau acquire nhìn thấy phép ghi được công bố theo quan hệ happens-before.

Trong ví dụ này, semaphore bắt đầu với zero permit. Producer release một permit để báo rằng kết quả đã sẵn sàng; consumer acquire permit trước khi đọc.

### 11.1. Publication không biến object mutable thành thread-safe

Cạnh release/acquire công bố các hành động xảy ra trước release. Nếu producer tiếp tục sửa `result.value` sau release trong lúc consumer đọc, những lần ghi sau đó không được bảo vệ bởi cạnh publication ban đầu.

Hãy chuyển trạng thái hoàn chỉnh trước release, dùng immutable message hoặc đồng bộ riêng cho mọi cập nhật tiếp theo.

### 11.2. Permit và dữ liệu phải theo cùng giao thức

Nếu semaphore chỉ được dùng để giới hạn concurrency, không nên suy diễn rằng mỗi permit đại diện cho một object hoặc một message cụ thể. Semaphore không lưu payload và không ghép permit với thread hay resource cụ thể.

Nếu cần trao đổi message, dùng queue. Semaphore có thể phối hợp số lượng hoặc tín hiệu, nhưng queue thường biểu đạt dữ liệu và thứ tự rõ ràng hơn.

## 12. Semaphore, Lock, BlockingQueue và rate limiter

Các abstraction này giải quyết những bài toán khác nhau:

| Abstraction | Tài nguyên được quản lý | Hành vi chính |
| --- | --- | --- |
| Semaphore | Số permit/capacity | Giới hạn số thao tác cùng lúc; có thể acquire nhiều permit |
| ReentrantLock | Quyền sở hữu critical section | Một thread sở hữu lock, có unlock theo ownership, reentrant và Condition |
| BlockingQueue | Các phần tử đang chờ xử lý | Trao đổi dữ liệu; có thể block khi queue rỗng hoặc đầy |
| Rate limiter | Tốc độ sự kiện theo thời gian | Giới hạn số lần gọi trong một khoảng thời gian |

Semaphore giới hạn **concurrency**, không tự giới hạn **rate**. Ví dụ semaphore 10 cho phép tối đa 10 request đang chạy đồng thời; nếu mỗi request hoàn tất rất nhanh, hệ thống vẫn có thể gửi hàng nghìn request trong một giây.

Nếu cần quota 100 request mỗi phút, cần rate limiter hoặc bộ đếm theo cửa sổ thời gian/token bucket phù hợp. Không dùng semaphore như rate limiter chỉ vì cả hai đều có con số giới hạn.

### 12.1. Kết hợp semaphore và BlockingQueue

Một hệ thống có thể dùng queue để giữ công việc và semaphore để giới hạn tài nguyên downstream. Nhưng phải xác định rõ ai chờ ở queue, ai giữ permit và khi nào release. Không acquire permit rồi chờ lâu trong queue nếu mục tiêu của permit là giới hạn số request đang thực sự chạy.

### 12.2. Khi nào không cần semaphore?

Nếu chỉ có một biến counter cần tăng/giảm nguyên tử, dùng atomic scalar. Nếu cần bảo vệ nhiều trường có invariant chung, dùng lock. Nếu cần truyền dữ liệu giữa producer/consumer, dùng queue. Semaphore phù hợp khi số lượng quyền truy cập đồng thời là khái niệm trung tâm.

## 13. Permit leak, over-release và các đường lỗi

Hai lỗi phổ biến nhất là:

- **Permit leak:** acquire thành công nhưng không release trên một nhánh exception, return, cancellation hoặc timeout.
- **Over-release:** release nhiều lần hơn số permit đã acquire, khiến capacity tăng ngoài ý muốn.

Ví dụ permit leak:

```java
semaphore.acquire();
validateRequest(); // Ném exception.
performWork();
semaphore.release(); // Không chạy nếu validateRequest ném exception.
```

Sửa bằng finally:

```java
semaphore.acquire();
try {
    validateRequest();
    performWork();
} finally {
    semaphore.release();
}
```

Ví dụ over-release do release ở cả callback và catch:

```java
semaphore.acquire();
try {
    submitAsync(() -> semaphore.release());
} catch (RuntimeException failure) {
    semaphore.release();
    throw failure;
}
```

Nếu `submitAsync` đã đăng ký callback rồi sau đó vẫn ném exception, cả callback và catch có thể cùng release. Contract của API và trạng thái submission cần được xác định để chỉ có một bên hoàn tất permit.

### 13.1. Dùng trạng thái completion để bảo đảm release một lần

Với callback có thể cạnh tranh cancellation và completion, có thể dùng `AtomicBoolean` làm cổng hoàn tất:

```java
AtomicBoolean released = new AtomicBoolean();

Runnable releaseOnce = () -> {
    if (released.compareAndSet(false, true)) {
        semaphore.release();
    }
};
```

Mọi đường hoàn tất gọi `releaseOnce.run()`. Chỉ một đường thắng CAS và trả permit. Cơ chế này chỉ đúng nếu `released` thuộc về đúng một lần acquire/request và được chia sẻ giữa tất cả đường completion liên quan.

Không tái sử dụng cùng cờ cho nhiều request độc lập.

## 14. Deadlock và starvation khi phối hợp permit

Semaphore có thể tham gia deadlock nếu một thread giữ permit này trong lúc chờ permit khác hoặc tài nguyên khác.

Ví dụ semaphore A và B đều có một permit:

```text
Thread 1: acquire A -> chờ B
Thread 2: acquire B -> chờ A
```

Cả hai giữ một permit và chờ permit do thread kia giữ. Quy tắc thứ tự tài nguyên, acquire đủ permit ngay từ đầu hoặc timed acquisition có thể giảm rủi ro.

Các nguyên tắc:

- Tránh acquire nhiều semaphore theo thứ tự ngược nhau.
- Không giữ permit trong lúc chờ I/O hoặc Future nếu permit nhằm giới hạn tác vụ thực thi.
- Không acquire permit rồi đợi một queue có thể chỉ được xử lý bởi thread cũng đang cần permit.
- Nếu phải acquire nhiều loại permit, định nghĩa thứ tự toàn cục.
- Dùng timeout/deadline và fallback khi không lấy đủ permit.
- Không retry liên tục không backoff.

Fair semaphore giảm một số dạng starvation do thứ tự cấp permit, nhưng không đảm bảo mọi thread đều hoàn tất; thread có thể bị chậm ở CPU, I/O hoặc tài nguyên khác.

## 15. Quan sát và vận hành semaphore

Các phương thức quan sát thường dùng:

- `availablePermits()` trả số permit hiện đang khả dụng.
- `hasQueuedThreads()` cho biết có thread đang chờ hay không.
- `getQueueLength()` trả ước lượng số thread đang chờ.
- `isFair()` cho biết semaphore có cấu hình fair hay không.

Các giá trị queue và permit là dữ liệu quan sát tại thời điểm gọi, không phải khóa để ra quyết định check-then-act. Trạng thái có thể thay đổi ngay sau khi đọc.

Metric hữu ích trong production:

- Số lần acquire thành công.
- Số lần tryAcquire thất bại.
- Thời gian chờ permit.
- Thời gian giữ permit.
- Số request đang in-flight.
- Số lần timeout hoặc interrupt khi chờ.
- Số lần cancellation và completion.
- Số permit khả dụng theo thời gian.

Nếu `availablePermits()` thường xuyên bằng zero và queue chờ tăng, downstream có thể đang chậm hoặc giới hạn concurrency quá thấp. Nếu permit tăng vượt sức chứa dự kiến, điều tra release thừa hoặc lifecycle không cân bằng.

### 15.1. Không dùng availablePermits để kiểm tra rồi acquire

Mẫu sai:

```java
if (semaphore.availablePermits() > 0) {
    semaphore.acquire();
}
```

Giữa lần kiểm tra và acquire, thread khác có thể lấy permit cuối cùng. Hãy gọi trực tiếp `tryAcquire()` nếu muốn thử ngay hoặc `acquire()` nếu muốn chờ.

## 16. Bài tập tự đánh giá

### Bài 1. Semaphore có ba permit

Ba thread đã acquire đủ ba permit. Thread thứ tư gọi `acquire()`. Điều gì xảy ra?

**Đáp án:** Thread thứ tư chờ cho đến khi có permit được release hoặc nó bị interrupt.

### Bài 2. tryAcquire

Semaphore không còn permit. `tryAcquire()` trả gì và có chờ không?

**Đáp án:** Trả false ngay, không chờ.

### Bài 3. Permit leak

Một method acquire permit rồi gọi hàm có thể ném exception. Vì sao release phải nằm trong finally?

**Đáp án:** Nếu exception thoát ra trước release, permit bị giữ mãi. finally bảo đảm trả permit khi stack rời vùng sử dụng sau khi acquire thành công.

### Bài 4. Over-release

Semaphore bắt đầu với một permit. Thread acquire rồi release hai lần. Số permit có thể thành bao nhiêu?

**Đáp án:** Có thể thành hai. Semaphore không gắn ownership với thread và không tự phát hiện release thừa; ứng dụng phải cân bằng permit.

### Bài 5. Thread khác release

Thread A acquire permit, callback chạy trên thread B rồi release. Điều này có hợp lệ không?

**Đáp án:** Có. Semaphore không có thread ownership. Tuy nhiên, callback và mọi nhánh lỗi/cancellation phải bảo đảm chỉ release đúng một lần.

### Bài 6. Fairness và tryAcquire

Semaphore được tạo với `fair = true`. Một thread mới gọi `tryAcquire()` khi có permit vừa được release nhưng thread khác đang chờ. Thread mới có thể lấy permit không?

**Đáp án:** Có. `tryAcquire()` không tuân theo fairness và có thể barging. Timed `tryAcquire`, kể cả timeout bằng zero, tôn trọng fairness policy.

### Bài 7. Nhiều permit

Một batch cần ba đơn vị tài nguyên. `acquire(3)` có thể thành công sau khi chỉ lấy được một permit không?

**Đáp án:** Không. Thao tác chờ cho tới khi lấy đủ ba permit; nó không hoàn tất một phần.

### Bài 8. Concurrency và rate

Semaphore có 10 permit có bảo đảm chỉ gửi tối đa 100 request mỗi phút không?

**Đáp án:** Không. Nó chỉ giới hạn tối đa 10 request đang giữ permit cùng lúc. Rate theo thời gian cần rate limiter hoặc cơ chế quota theo thời gian.

### Bài 9. Memory consistency

Producer ghi dữ liệu rồi release; consumer acquire thành công rồi đọc. Quan hệ bộ nhớ nào áp dụng?

**Đáp án:** Các hành động trước release happens-before các hành động sau acquire thành công ở thread khác. Các cập nhật tiếp theo release vẫn cần đồng bộ riêng.

## 17. Checklist cân bằng permit trong production

1. Permit đại diện chính xác cho tài nguyên hoặc giới hạn nào?
2. Số permit ban đầu có khớp capacity thực tế không?
3. Mọi đường acquire thành công có đúng một đường release không?
4. Release có nằm trong finally hoặc một completion handler duy nhất không?
5. Exception, timeout, interrupt và cancellation có được xử lý không?
6. Nếu callback chạy ở thread khác, ownership và release-once có rõ không?
7. Có nguy cơ callback và catch cùng release không?
8. Có acquire nhiều permit không? Số lượng acquire/release có khớp không?
9. Có acquire lồng nhau hoặc giữ permit trong lúc chờ tài nguyên khác không?
10. Fairness có cần thiết theo yêu cầu latency/starvation không?
11. Có nhầm semaphore concurrency limit với rate limit không?
12. Có dùng `availablePermits()` để check-then-act không?
13. Có metric cho wait time, hold time, timeout, rejection và in-flight không?
14. Có kiểm thử release thừa, permit leak và cancellation race không?

## 18. Tài liệu tham khảo

- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): acquire, tryAcquire, release, fairness, nhiều permit và memory consistency.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): so sánh ownership và semantics của lock.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): trao đổi phần tử và backpressure.
- [Java SE 25 API — AtomicBoolean](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): phối hợp trạng thái completion/release-once.
- [Java SE 25 API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): biểu diễn timeout và đơn vị thời gian.
- [Java SE 25 API — java.util.concurrent package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): các abstraction đồng thời và memory consistency effects.

**Ghi nhớ:** Semaphore quản lý số permit khả dụng. Acquire thành công thì ứng dụng phải bảo đảm release đúng số lượng đúng một lần, kể cả khi có exception, cancellation hoặc callback chạy trên thread khác. `tryAcquire()` thử ngay; timed `tryAcquire()` giới hạn thời gian chờ; fairness điều chỉnh thứ tự cạnh tranh. Semaphore giới hạn số thao tác đồng thời, không tự giới hạn tốc độ theo thời gian và không cung cấp transaction cho trạng thái nghiệp vụ.
