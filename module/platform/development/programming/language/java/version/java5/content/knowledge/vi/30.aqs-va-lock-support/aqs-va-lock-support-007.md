# LockSupport.park, unpark và giấy phép cho luồng

## 1. LockSupport giải quyết việc chờ và đánh thức thread

Trong chương trình đồng thời, một thread đôi khi cần tạm dừng cho tới khi thread khác báo rằng có thể tiếp tục. Ví dụ:

- Worker chờ dữ liệu hoặc một trạng thái đã sẵn sàng.
- Thread chờ quyền tiếp tục trong một giao thức đồng bộ.
- Một synchronizer cần tạm dừng thread đang xếp hàng chờ lock.
- Một thành phần điều phối cần đánh thức đúng thread đang chờ.

`LockSupport` cung cấp hai thao tác nền tảng:

- `park()`: tạm dừng thread hiện tại cho tới khi có điều kiện làm nó được phép tiếp tục.
- `unpark(thread)`: cấp giấy phép để thread đích có thể thoát khỏi một lần `park()` đang chờ hoặc làm lần `park()` kế tiếp của nó trả về ngay.

Điểm quan trọng nhất là giấy phép của `LockSupport` được lưu cho từng thread và chỉ có tối đa một giấy phép chưa tiêu thụ. Vì vậy, lời gọi `unpark(thread)` có thể xảy ra **trước** lời gọi `park()` tương ứng mà không làm mất tín hiệu đánh thức. Đây là đặc tính giúp xây dựng synchronizer mà không phải dựa vào thứ tự chính xác giữa hai lời gọi.

`LockSupport` được đưa vào Java 5 cùng nhóm nền tảng concurrency như `java.util.concurrent`, atomic variables và AbstractQueuedSynchronizer (AQS). Các API này vẫn được dùng trong Java hiện đại. Nội dung bài tập trung vào cơ chế permit, cách viết vòng lặp chờ đúng, interruption, timeout và mối quan hệ giữa `LockSupport` với AQS.

## 2. Giấy phép của mỗi thread hoạt động thế nào?

Có thể hình dung mỗi thread có một permit nhị phân:

- Ban đầu permit không có.
- `unpark(thread)` làm permit trở nên sẵn sàng.
- Nếu thread đang ở `park()`, nó có thể tiếp tục.
- Nếu thread chưa gọi `park()`, permit vẫn được giữ cho lần `park()` tiếp theo.
- Khi `park()` tiêu thụ permit, permit trở về trạng thái không có.
- Gọi `unpark()` nhiều lần khi permit đã sẵn sàng không tích lũy thêm permit.

```text
Trạng thái permit của thread T

        unpark(T)
   [Không có permit] ----------> [Có một permit]
          ^                            |
          |                            | park() tiêu thụ
          +----------------------------+

park() khi chưa có permit:
   [Không có permit] ----------> Thread có thể bị park

unpark(T) trong lúc T đang park:
   [T đang chờ] ----------------> T được phép tiếp tục
```

Đây là mô hình một permit, không phải bộ đếm semaphore. Năm lần gọi `unpark(thread)` liên tiếp không tạo ra năm lượt `park()` được bỏ qua.

### 2.1. unpark trước park không làm mất tín hiệu

Ví dụ:

```java
Thread worker = ...;

// Cấp permit trước.
LockSupport.unpark(worker);

// Worker gọi park sau đó.
LockSupport.park();
```

Nếu `worker` đã được khởi chạy và permit được cấp trước khi nó gọi `park()`, lần `park()` đó có thể trả về ngay và tiêu thụ permit. Nếu thread chưa được start, không nên dựa vào `unpark` để giữ tín hiệu; hãy thiết kế predicate trạng thái để thread kiểm tra khi bắt đầu chạy.

Đặc tính giữ permit giúp tránh tình huống thread phát tín hiệu quá sớm rồi thread nhận lại ngủ vô thời hạn vì đã bỏ lỡ tín hiệu.

### 2.2. Nhiều lần unpark được gộp thành một permit

Ví dụ:

```java
LockSupport.unpark(worker);
LockSupport.unpark(worker);
LockSupport.unpark(worker);
```

Nếu worker chưa tiêu thụ permit, các lời gọi trên không tạo ba permit độc lập. Một lần `park()` có thể tiêu thụ permit đang có; lần `park()` sau vẫn có thể chờ nếu không có tín hiệu mới.

Vì vậy, `LockSupport` không thay thế `Semaphore` khi ứng dụng cần đếm số lượng tài nguyên hoặc số lượt cho phép. Nó là primitive cấp phép đánh thức một thread.

## 3. park có thể trả về mà không có unpark

Không được viết code theo giả định rằng `park()` chỉ trả về khi một thread khác gọi `unpark()`.

`park()` có thể trả về vì nhiều nguyên nhân:

- Thread đã có permit từ một lời gọi `unpark()` trước đó.
- Thread nhận interrupt.
- JVM hoặc hệ điều hành tạo ra một lần thức dậy giả (*spurious return*).
- Với biến thể timed park, thời gian chờ đã hết.

`park()` không ném `InterruptedException`. Nếu thread bị interrupt, `park()` trả về và trạng thái interrupt vẫn được giữ. Caller phải tự kiểm tra predicate và chính sách interruption.

Do đó, mẫu đúng luôn có dạng vòng lặp kiểm tra điều kiện:

```java
while (!conditionIsSatisfied()) {
    LockSupport.park();
}
```

Không dùng một lần gọi `park()` như bằng chứng rằng điều kiện đã đúng. Cũng không dùng số lần `park()` trả về để suy ra số lần tín hiệu đã phát.

### 3.1. Vì sao phải kiểm tra predicate?

Giả sử thread A chờ một phần tử, thread B thêm phần tử rồi unpark A. Trước khi A chạy lại, thread C có thể lấy phần tử đó trước. Khi A tiếp tục, queue lại rỗng.

Nếu A chỉ gọi `park()` một lần rồi lấy phần tử, nó có thể thao tác trên trạng thái không còn hợp lệ. Vòng lặp buộc A kiểm tra lại trạng thái chia sẻ trước khi làm việc.

### 3.2. Permit và predicate là hai thứ khác nhau

- **Permit** quyết định một lần park có phải chờ hay có thể trở về.
- **Predicate** quyết định thread có được phép thực hiện thao tác nghiệp vụ hay không.

Một permit có thể đã được cấp trong khi predicate chưa đúng. Ngược lại, predicate có thể đã đúng trước khi thread gọi park. Vì vậy, logic nghiệp vụ phải dựa trên predicate được đọc an toàn; permit chỉ giúp thread không phải chờ khi cần kiểm tra lại.

## 4. Mẫu một lần chờ và đánh thức an toàn

Ví dụ sau minh họa một cổng một lần mở, chỉ có một waiter. Thread chờ ghi nhận chính nó, kiểm tra biến trạng thái `released` rồi mới park. Thread phát tín hiệu ghi trạng thái trước khi gọi unpark.

Tạo tệp `OneShotGate.java`:

```java
import java.util.concurrent.locks.LockSupport;

public final class OneShotGate {

    private volatile boolean released;
    private volatile Thread waiter;

    public void await() throws InterruptedException {
        Thread current = Thread.currentThread();
        waiter = current;

        try {
            while (!released) {
                if (Thread.interrupted()) {
                    throw new InterruptedException();
                }

                LockSupport.park();
            }
        } finally {
            waiter = null;
        }
    }

    public void release() {
        released = true;

        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
```

Cách sử dụng:

```java
final OneShotGate gate = new OneShotGate();

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        try {
            gate.await();
            System.out.println("worker continues");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});

worker.start();

// Một thread khác có thể gọi release().
gate.release();
```

### 4.1. Phân tích các thứ tự có thể xảy ra

| Thứ tự | Kết quả |
| --- | --- |
| `release()` chạy trước khi waiter đăng ký | `released` đã là `true`; waiter kiểm tra thấy điều kiện đúng và không park |
| Waiter đăng ký, kiểm tra `released == false`, rồi `release()` gọi unpark trước park | Permit được giữ; park tiếp theo trả về |
| Waiter đã park, sau đó `release()` chạy | unpark đánh thức waiter |
| park trả về giả khi `released == false` | Vòng lặp kiểm tra lại và park tiếp |
| Waiter bị interrupt khi đang park | park trả về; vòng lặp phát hiện interrupt và ném `InterruptedException` |

Hai trường `released` và `waiter` là `volatile` để thread phát tín hiệu và thread chờ nhìn thấy trạng thái được cập nhật. `LockSupport` điều phối việc tạm dừng/đánh thức; nó không thay thế cơ chế công bố trạng thái chia sẻ.

Ví dụ chỉ hỗ trợ một waiter và một lần mở. Không dùng nguyên mẫu này như một cổng nhiều waiter, một semaphore đếm permit hoặc một lock tổng quát. Nếu nhiều thread cần chờ một điều kiện, hãy cân nhắc `CountDownLatch`, `Condition` hoặc `BlockingQueue` phù hợp hơn.

### 4.2. Vì sao ghi trạng thái trước khi unpark?

Trình tự trong `release()` là:

1. Ghi `released = true`.
2. Đọc thread đang chờ.
3. Gọi `unpark(thread)`.

Thread nhận thức dậy sẽ kiểm tra lại `released`. Biến `volatile` bảo đảm việc công bố trạng thái giữa hai thread. Nếu chỉ gọi `unpark` mà không cập nhật predicate, waiter có thể thức dậy, thấy điều kiện vẫn sai rồi park lại.

Trong giao thức có nhiều trạng thái, hãy xác định rõ trạng thái nào là predicate, ai sở hữu việc cập nhật và thao tác nào công bố thay đổi.

## 5. Xử lý interruption đúng cách

`LockSupport.park()` không ném `InterruptedException`. Khi thread bị interrupt:

- `park()` trả về.
- Cờ interrupt vẫn được giữ.
- Một lần `park()` tiếp theo cũng có thể trả về ngay khi cờ vẫn đang bật.

Nếu code chỉ viết:

```java
while (!ready) {
    LockSupport.park();
}
```

và không kiểm tra interrupt, thread có thể quay vòng liên tục vì mỗi lần park lại trả về ngay.

### 5.1. Mẫu chờ có thể bị interrupt

Nếu API của bạn cần hỗ trợ cancellation qua interrupt, hãy kiểm tra cờ interrupt trong vòng lặp:

```java
while (!ready) {
    if (Thread.interrupted()) {
        throw new InterruptedException();
    }

    LockSupport.park(this);
}
```

`Thread.interrupted()` đọc và xóa cờ interrupt. Trong ví dụ, việc xóa cờ là có chủ đích vì phương thức chuyển tín hiệu thành `InterruptedException`. Caller nhận ngoại lệ và có thể quyết định khôi phục cờ nếu không truyền ngoại lệ lên.

Nếu chỉ cần quan sát mà không xóa cờ, dùng `Thread.currentThread().isInterrupted()`. Tuy nhiên, nếu tiếp tục park khi cờ vẫn bật, park có thể trả về ngay; phải có đường thoát hoặc chính sách xử lý rõ ràng.

### 5.2. Không nuốt interruption

Ví dụ xử lý ở tầng gọi:

```java
try {
    gate.await();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Khôi phục cờ khi phương thức không thể truyền ngoại lệ lên giúp tầng trên vẫn nhận biết yêu cầu interrupt. Không bắt ngoại lệ rồi tiếp tục vòng lặp chờ như thể chưa có gì xảy ra.

### 5.3. Interruption và permit là hai tín hiệu độc lập

Thread có thể vừa có permit vừa đang bị interrupt. Khi park trả về, code không nên suy đoán lý do chỉ từ việc phương thức đã trở về. Hãy kiểm tra predicate và trạng thái interrupt theo chính sách của API.

Một permit không xóa cờ interrupt; kiểm tra interrupt cũng không phải thao tác tiêu thụ permit.

## 6. Chờ có thời hạn với parkNanos

`LockSupport.parkNanos(long nanos)` tạm dừng thread tối đa khoảng thời gian nanosecond được chỉ định. Phương thức có thể trả về sớm do unpark, interrupt hoặc thức dậy giả; vì vậy vẫn cần kiểm tra predicate trong vòng lặp.

Mẫu timeout:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(2);
long startedAt = System.nanoTime();

while (!ready) {
    if (Thread.interrupted()) {
        throw new InterruptedException();
    }

    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;

    if (remaining <= 0L) {
        return false;
    }

    LockSupport.parkNanos(remaining);
}

return true;
```

Dùng hiệu hai lần `System.nanoTime()` để tính thời gian đã trôi qua. Không dùng `System.currentTimeMillis()` cho timeout tương đối vì đồng hồ lịch có thể bị điều chỉnh.

### 6.1. Không đặt lại toàn bộ timeout sau mỗi lần thức dậy

Cách sai:

```java
while (!ready) {
    LockSupport.parkNanos(TimeUnit.SECONDS.toNanos(2));
}
```

Nếu thread liên tục thức dậy giả hoặc nhận unpark nhưng predicate vẫn sai, mỗi vòng lặp lại bắt đầu một timeout hai giây mới. Tổng thời gian chờ có thể vượt xa ngân sách ban đầu.

Cách đúng là giữ `startedAt` và `timeoutNanos`, tính `remaining` sau mỗi lần thức dậy như ví dụ trên.

### 6.2. parkUntil dùng mốc thời gian tuyệt đối

`LockSupport.parkUntil(long deadline)` nhận mốc thời gian tuyệt đối theo milliseconds, thường được biểu diễn từ epoch như `System.currentTimeMillis()`. Nó phù hợp khi yêu cầu gắn với một thời điểm lịch.

Với timeout tương đối kiểu “chờ tối đa 500 ms”, `parkNanos` kết hợp `System.nanoTime()` thường phù hợp hơn vì không phụ thuộc điều chỉnh đồng hồ lịch.

Dù dùng biến thể nào, park vẫn có thể trả về trước khi điều kiện nghiệp vụ đúng. Predicate phải được kiểm tra lại.

## 7. Blocker giúp quan sát thread đang park

Các overload nhận blocker như `park(Object blocker)` và `parkNanos(Object blocker, long nanos)` cho phép gắn một đối tượng mô tả lý do thread đang chờ. API blocker và `LockSupport.getBlocker(Thread)` có từ Java 6; chúng vẫn hữu ích trong JDK hiện đại để chẩn đoán thread.

Ví dụ:

```java
LockSupport.park(this);
```

Khi thread đang park, công cụ chẩn đoán có thể truy vấn blocker:

```java
Object blocker = LockSupport.getBlocker(worker);
```

Blocker có thể là đối tượng synchronizer hoặc một mô tả trạng thái chờ. Nó giúp thread dump và công cụ giám sát giải thích thread đang đợi điều gì.

Blocker chỉ phục vụ chẩn đoán:

- Không phải predicate.
- Không khóa tài nguyên.
- Không cấp permit.
- Không bảo đảm thread sẽ được đánh thức.
- Không thay thế log hoặc metric về vòng đời tác vụ.

Nếu code cần chạy trên Java 5 đúng nghĩa, dùng các overload cơ bản `park()`, `parkNanos(long)` và `parkUntil(long)`. Trong JDK hiện đại, overload blocker giúp quan sát tốt hơn.

## 8. LockSupport liên quan đến AbstractQueuedSynchronizer ra sao?

`AbstractQueuedSynchronizer` (AQS) là nền tảng xây dựng nhiều synchronizer trong `java.util.concurrent.locks` và `java.util.concurrent`. Các cấu trúc như `ReentrantLock`, `Semaphore` và `CountDownLatch` dựa trên giao thức đồng bộ có hàng đợi và trạng thái chia sẻ.

Ở mức khái niệm, AQS phối hợp một số việc:

1. Quản lý state biểu diễn quyền sở hữu hoặc số lượng permit.
2. Xác định thread có thể acquire hay phải chờ.
3. Đưa thread chưa acquire được vào hàng đợi đồng bộ.
4. Park thread đang chờ để không phải busy-wait liên tục.
5. Khi trạng thái thay đổi, unpark một hoặc nhiều waiter phù hợp để họ thử acquire lại.

`LockSupport` cung cấp primitive park/unpark ở bước chờ và đánh thức. Nó không tự quản lý state, hàng đợi, fairness, reentrancy hoặc quy tắc acquire/release.

```text
Caller
  |
  v
AQS acquire
  |
  +---- acquire thành công ----> tiếp tục
  |
  +---- chưa acquire được
            |
            v
       Đưa vào wait queue
            |
            v
       LockSupport.park()
            |
            | trạng thái thay đổi / waiter được đánh thức
            v
       LockSupport.unpark(thread)
            |
            v
       Thử acquire và kiểm tra state lại
```

Sơ đồ là mô hình khái niệm. Chi tiết hàng đợi và điều kiện unpark phụ thuộc synchronizer cụ thể.

### 8.1. Vì sao AQS không chỉ gọi park một lần?

Thread được unpark chỉ có cơ hội chạy lại và thử acquire. Khi nó chạy, một thread khác có thể đã lấy state trước. Vì vậy, waiter phải thử acquire lại theo giao thức AQS; nếu vẫn không thành công, nó tiếp tục chờ.

Điều này cùng nguyên tắc với vòng lặp predicate: thức dậy không đồng nghĩa đã có quyền sở hữu tài nguyên.

### 8.2. Khi nào nên tự dùng LockSupport?

Phần lớn code ứng dụng nên dùng abstraction cấp cao hơn:

- `ReentrantLock` và `Condition` cho mutual exclusion và điều kiện chờ.
- `CountDownLatch` cho chờ một nhóm hoàn tất.
- `Semaphore` cho giới hạn số lượt truy cập tài nguyên.
- `BlockingQueue` cho producer/consumer.
- `Future` cho kết quả bất đồng bộ và cancellation.

Tự dùng `LockSupport` phù hợp khi đang xây dựng một synchronizer hoặc scheduler cấp thấp và đã có giao thức state, waiter ownership, interruption, timeout và cleanup rõ ràng.

Không tự viết lock chỉ để thay một `ReentrantLock` đơn giản. Một synchronizer tự tạo phải giải quyết nhiều trường hợp cạnh tranh và tiến triển, rất dễ sai nếu thiếu giao thức đầy đủ.

## 9. Những bảo đảm và giới hạn cần phân biệt

| Đặc tính | LockSupport cung cấp? |
| --- | --- |
| Park thread hiện tại | Có |
| Unpark một thread cụ thể | Có |
| Giữ tối đa một permit cho mỗi thread | Có |
| Unpark trước park vẫn có thể được ghi nhận | Có, với thread đã được khởi chạy |
| Nhiều permit tích lũy như Semaphore | Không |
| Hàng đợi waiter theo FIFO | Không |
| Mutual exclusion | Không |
| Quyền sở hữu lock | Không |
| Predicate nghiệp vụ | Không |
| Tự xử lý interruption thành exception | Không |
| Tự bảo đảm timeout cho park vô hạn | Không |
| Tự hủy tác vụ đang chạy | Không |

Không nhầm `unpark` với `signalAll`: `unpark` nhắm tới một thread cụ thể. Nếu cần đánh thức nhiều waiter, synchronizer phải quản lý danh sách waiter và gọi unpark theo giao thức của nó, hoặc dùng abstraction đã có.

## 10. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `park()` một lần rồi giả định predicate đúng | Spurious return hoặc thread khác lấy tài nguyên trước | Kiểm tra predicate trong `while` |
| Nghĩ unpark trước park bị mất | Tạo thêm handshake không cần thiết hoặc race | Dùng permit của LockSupport và vẫn kiểm tra predicate |
| Nghĩ nhiều unpark tích lũy nhiều permit | Mong đợi sai số lần park được bỏ qua | Xem permit là một-bit |
| Dùng LockSupport như Semaphore | Không giới hạn được số lượng permit | Dùng Semaphore khi cần đếm |
| Không kiểm tra interrupt | park có thể trả về ngay và tạo busy loop | Kiểm tra cờ interrupt, thoát hoặc chuyển thành exception |
| Dùng park để publish dữ liệu mutable | Thread có thể đọc trạng thái không được công bố an toàn | Dùng volatile, atomic hoặc lock cho predicate/data |
| Nghĩ unpark chuyển quyền sở hữu lock | Thread khác vẫn có thể thắng cuộc đua state | Sau khi thức dậy, thử acquire và kiểm tra state |
| Không quản lý waiter reference | Có thể unpark nhầm thread hoặc giữ tham chiếu lâu | Quản lý vòng đời waiter và đồng bộ trạng thái |
| Đặt lại timeout đầy đủ mỗi lần park trả về | Tổng thời gian chờ vượt ngân sách | Dùng deadline/remaining với nanoTime |
| Dùng blocker như điều kiện đồng bộ | Blocker chỉ phục vụ chẩn đoán | Tách blocker khỏi predicate |
| Dùng park/unpark cho nhiều waiter mà không có queue | Waiter có thể không được đánh thức đúng | Dùng synchronizer cấp cao hoặc quản lý hàng đợi đầy đủ |
| Tự viết lock mà không xử lý cạnh tranh và cancellation | Deadlock, lost progress hoặc waiter mắc kẹt | Ưu tiên synchronizer chuẩn; chỉ tự xây khi có giao thức được kiểm chứng |

## 11. Checklist khi review code park/unpark

Khi review một synchronizer dùng `LockSupport`, hãy kiểm tra:

1. Predicate nào quyết định thread được tiếp tục?
2. Predicate có được đọc và ghi bằng `volatile`, atomic hoặc lock đúng cách không?
3. Thread đích đã được khởi chạy trước khi phụ thuộc vào permit chưa?
4. Nếu unpark xảy ra trước park, giao thức có xử lý đúng không?
5. Nếu park trả về giả, thread có kiểm tra lại predicate không?
6. Nếu thread bị interrupt, nó có thoát hoặc truyền tín hiệu đúng cách không?
7. Timeout có dùng một ngân sách tổng và remaining time không?
8. Có quản lý chính xác waiter reference và vòng đời thread không?
9. Một thread có thể bị unpark bởi nhiều nguồn không? Permit dư có ảnh hưởng lần park tiếp theo không?
10. Có cần đánh thức một waiter hay nhiều waiter?
11. Code có vô tình giả định FIFO, fairness hoặc quyền sở hữu sau unpark không?
12. Có thể dùng `ReentrantLock`, `Condition`, `Semaphore`, `CountDownLatch` hoặc `BlockingQueue` thay cho giao thức tự xây không?

Nếu không trả lời được câu hỏi về predicate, waiter ownership và interruption, chưa nên dùng park/unpark trực tiếp trong code ứng dụng.

## 12. Bài tập tự kiểm tra

1. Permit của LockSupport ban đầu ở trạng thái nào?
2. Điều gì xảy ra nếu gọi `unpark(thread)` trước khi thread gọi `park()`?
3. Nhiều lần `unpark(thread)` liên tiếp có tạo nhiều permit không?
4. Vì sao `park()` có thể trả về dù không có lời gọi unpark mới?
5. `park()` có ném `InterruptedException` không?
6. Khi thread bị interrupt trong lúc park, cờ interrupt được xử lý thế nào?
7. Vì sao cần kiểm tra predicate trong vòng lặp?
8. Permit và predicate khác nhau ở điểm nào?
9. Vì sao trạng thái chia sẻ trong ví dụ cần `volatile`?
10. `parkNanos()` khác `parkUntil()` ở loại mốc thời gian nào?
11. Vì sao nên dùng `System.nanoTime()` cho timeout tương đối?
12. Blocker của `park(Object)` có vai trò gì?
13. AQS dùng LockSupport ở giai đoạn nào của giao thức chờ?
14. Vì sao unpark không có nghĩa thread đã acquire lock?
15. Khi nào nên dùng `Semaphore` thay cho LockSupport?

**Gợi ý đáp án:**

1. Không có permit.
2. Permit được giữ cho lần park tiếp theo nếu thread đã được khởi chạy; park có thể trả về ngay và tiêu thụ permit.
3. Không. Mỗi thread chỉ có tối đa một permit chưa tiêu thụ.
4. Do permit sẵn có, interruption hoặc spurious return; timed park còn có thể trả về khi hết thời gian.
5. Không. `park()` trả về và giữ cờ interrupt.
6. Cờ interrupt vẫn được giữ; code chờ phải tự kiểm tra và xử lý.
7. Vì thức dậy không chứng minh điều kiện nghiệp vụ còn đúng.
8. Permit điều khiển việc park có phải chờ; predicate quyết định có được làm việc hay không.
9. Để công bố trạng thái giữa thread phát tín hiệu và thread chờ; park/unpark không thay thế giao thức dữ liệu.
10. `parkNanos` dùng khoảng thời gian tương đối; `parkUntil` dùng mốc thời gian tuyệt đối tính bằng milliseconds.
11. Vì `nanoTime` đo elapsed time và không phụ thuộc điều chỉnh đồng hồ lịch.
12. Cung cấp thông tin chẩn đoán về lý do thread đang park; không tham gia đồng bộ.
13. AQS park thread đã xếp hàng khi acquire chưa thành công và unpark waiter khi có cơ hội thử lại.
14. Thread chỉ được đánh thức; nó vẫn phải chạy và kiểm tra/acquire state theo synchronizer.
15. Khi cần đếm permit và giới hạn số thread cùng truy cập tài nguyên.

## 13. Tài liệu tham khảo

- [Java SE API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): permit, park/unpark, timed park và blocker.
- [Java SE API — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): nền tảng xây dựng synchronizer có hàng đợi.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): ví dụ abstraction lock cấp cao dựa trên synchronizer.
- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): đồng bộ theo số permit.
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): phối hợp chờ một nhóm tác vụ.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): volatile, happens-before và đồng bộ dữ liệu chia sẻ.

**Ghi nhớ:** `LockSupport` cấp một permit tối đa cho mỗi thread. `unpark` có thể đến trước `park`, nhưng `park` vẫn có thể trả về giả hoặc do interrupt. Luôn kiểm tra predicate trong vòng lặp, xử lý interrupt rõ ràng và dùng volatile/atomic/lock để công bố trạng thái dữ liệu. AQS dùng park/unpark làm nền cho việc chờ và đánh thức; trong ứng dụng thông thường, hãy ưu tiên các synchronizer cấp cao thay vì tự quản lý waiter và permit.
