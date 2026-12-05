# ReentrantLock và tính tái nhập

`ReentrantLock` là lock độc quyền trong package `java.util.concurrent.locks`, được đưa vào từ Java 5. Nó cho phép thread đang sở hữu lock lấy lại chính lock đó nhiều lần mà không tự deadlock. Mỗi lần lấy thành công làm tăng số lần giữ lock; mỗi lần `unlock()` giảm số đếm. Thread khác chỉ có thể vào vùng được bảo vệ sau khi số lần giữ trở về 0.

Tính tái nhập hữu ích khi một phương thức đang giữ lock gọi một phương thức khác cũng cần cùng lock. Tuy nhiên, nó không làm một chuỗi thao tác trở nên nguyên tử ngoài phạm vi lock, không cho phép thread khác mở khóa thay owner và không loại bỏ yêu cầu gọi `unlock()` trong `finally`.

Bài học tập trung vào vòng đời sở hữu lock, hold count, memory visibility, fairness, các cách chờ lấy lock có thể interrupt hoặc timeout, và cách phối hợp thread bằng `Condition`.

## 1. ReentrantLock là gì?

`ReentrantLock` triển khai interface `Lock` và cung cấp cơ chế khóa độc quyền có hành vi tương tự monitor của `synchronized`, đồng thời bổ sung khả năng:

- Chờ lấy lock theo cách có thể bị interrupt bằng `lockInterruptibly()`.
- Thử lấy lock ngay mà không chờ bằng `tryLock()`.
- Chờ lấy lock với timeout bằng `tryLock(time, unit)`.
- Chọn chế độ fairness khi tạo lock.
- Tạo nhiều `Condition` khác nhau gắn với cùng một lock.
- Quan sát một số thông tin phục vụ chẩn đoán như hold count hoặc thread đang giữ lock.

`ReentrantLock` không tự bảo vệ dữ liệu. Các thread phải cùng tuân thủ một quy ước: mọi lần đọc/ghi trạng thái cần bảo vệ đều thực hiện khi đang giữ cùng lock.

Ví dụ khai báo:

```java
import java.util.concurrent.locks.ReentrantLock;

public class Counter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    public int getValue() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Hai phương thức increment và getValue dùng cùng một lock, nên các thao tác đọc/ghi value được tuần tự hóa. Nếu một phương thức khác đọc value mà không lấy lock hoặc không dùng cơ chế đồng bộ tương đương, bảo đảm này không còn áp dụng cho đường đọc đó.

## 2. Tính tái nhập và hold count

Một lock là reentrant khi thread đang sở hữu nó có thể lấy lại lock mà không phải chờ chính mình nhả. Với `ReentrantLock`, mỗi lần `lock()` thành công bởi owner hiện tại tăng hold count lên một.

Ví dụ:

```java
ReentrantLock lock = new ReentrantLock();

lock.lock();             // Hold count = 1
try {
    lock.lock();         // Cùng thread lấy lại: hold count = 2
    try {
        doWork();
    } finally {
        lock.unlock();   // Hold count = 1
    }
} finally {
    lock.unlock();       // Hold count = 0, lock được nhả
}
```

Nếu cùng thread gọi `lock()` lần thứ hai trên một lock không tái nhập, nó sẽ chờ chính mình và deadlock. `ReentrantLock` tránh tình huống tự chờ đó.

### 2.1. Phương thức lồng nhau dùng chung lock

Một trường hợp tự nhiên là phương thức công khai gọi phương thức khác trong cùng lớp, và cả hai đều bảo vệ trạng thái bằng cùng lock:

```java
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    private final ReentrantLock lock = new ReentrantLock();
    private int balance;

    public void deposit(int amount) {
        lock.lock();
        try {
            if (amount <= 0) {
                throw new IllegalArgumentException("amount must be positive");
            }
            balance += amount;
        } finally {
            lock.unlock();
        }
    }

    public void depositAndRecord(int amount) {
        lock.lock();
        try {
            deposit(amount); // Lấy lại cùng lock: hợp lệ vì lock tái nhập.
            writeAuditRecord(amount);
        } finally {
            lock.unlock();
        }
    }

    private void writeAuditRecord(int amount) {
        // Ghi audit theo implementation của ứng dụng.
    }
}
```

Khi depositAndRecord lấy lock, hold count là 1. Lời gọi deposit lấy cùng lock lần nữa, hold count thành 2. Khi deposit kết thúc, unlock bên trong giảm về 1; thread vẫn giữ lock trong lúc ghi audit. unlock ở depositAndRecord mới đưa hold count về 0.

Điều này bảo vệ balance xuyên suốt cả thao tác nạp tiền và ghi audit trong phạm vi đối tượng. Tuy nhiên, nếu writeAuditRecord gọi ra hệ thống bên ngoài và giữ lock lâu, các thread khác muốn truy cập account phải chờ. Hãy giữ vùng critical section ngắn và cân nhắc tách side effect chậm khỏi lock nếu invariant nghiệp vụ cho phép.

Giữ cùng lock cũng không biến cập nhật balance và ghi audit thành một transaction có rollback. Nếu ghi audit thất bại sau khi balance đã tăng, trạng thái balance vẫn đã thay đổi. Nếu hai thao tác cần tính nguyên tử ở cấp nghiệp vụ, hãy dùng transaction/outbox hoặc một giao thức bền vững phù hợp; lock trong JVM chỉ điều phối thread cùng chia sẻ instance.

### 2.2. Reentrant không có nghĩa là có thể mở khóa tùy ý

Chỉ thread sở hữu lock mới được gọi `unlock()`. Gọi `unlock()` khi thread hiện tại không sở hữu lock sẽ ném `IllegalMonitorStateException`.

Mỗi lần lấy lock thành công phải có đúng một lần nhả tương ứng. Nếu lấy hai lần nhưng chỉ nhả một lần, lock vẫn bị giữ và các thread khác có thể chờ mãi. Nếu nhả nhiều hơn số lần đã lấy, lần nhả dư sẽ ném exception.

`getHoldCount()` có thể giúp chẩn đoán số lần thread hiện tại đang giữ lock; không dùng nó để thay thế quản lý cấu trúc `try/finally`.

## 3. Luôn unlock trong finally

Khác với `synchronized`, lock tường minh không tự động được nhả khi thoát khỏi block. Nếu code ném exception hoặc return sớm trước `unlock()`, những thread khác có thể bị chặn vĩnh viễn.

Mẫu chuẩn:

```java
lock.lock();
try {
    updateSharedState();
    validateState();
} finally {
    lock.unlock();
}
```

Không viết:

```java
lock.lock();
updateSharedState(); // Nếu ném exception...
lock.unlock();       // ...dòng này có thể không chạy.
```

Nếu lock được lấy nhiều lần, mỗi lần lấy cần có vùng `try/finally` tương ứng hoặc một cấu trúc tương đương bảo đảm mọi đường thoát đều nhả đủ số lần.

### 3.1. Return sớm vẫn phải đi qua finally

```java
lock.lock();
try {
    if (!isReady()) {
        return;
    }
    process();
} finally {
    lock.unlock();
}
```

Trong Java, `finally` vẫn chạy khi phương thức return khỏi block `try`. Vì vậy có thể dùng return sớm bên trong vùng đã khóa nếu `unlock()` nằm trong `finally`.

### 3.2. Không chuyển quyền unlock sang thread khác

`ReentrantLock` gắn quyền sở hữu với thread đã lấy lock. Thread A không thể lấy lock rồi giao cho thread B gọi `unlock()` thay. Nếu công việc cần chuyển sang thread khác, thread A phải kết thúc vùng sở hữu lock trước khi giao dữ liệu; thread B lấy lock riêng khi cần.

## 4. ReentrantLock và Java Memory Model

Lock không chỉ ngăn hai thread vào critical section cùng lúc; nó còn tạo quan hệ visibility theo Java Memory Model.

Một lần `unlock()` thành công trên một lock happens-before một lần `lock()` thành công tiếp theo trên cùng lock. Vì vậy, các ghi dữ liệu trước khi nhả lock được công bố cho thread lấy lock sau đó.

```text
Thread A                         Thread B
--------                         --------
lock.lock()
write shared state
lock.unlock()
       |
       | happens-before
       v
                                 lock.lock()
                                 read shared state
                                 lock.unlock()
```

Ví dụ:

```java
final class Configuration {
    private final ReentrantLock lock = new ReentrantLock();
    private String endpoint;

    public void update(String value) {
        lock.lock();
        try {
            endpoint = value;
        } finally {
            lock.unlock();
        }
    }

    public String currentEndpoint() {
        lock.lock();
        try {
            return endpoint;
        } finally {
            lock.unlock();
        }
    }
}
```

Nếu mọi truy cập tới endpoint đều tuân thủ cùng lock, reader lấy lock sau lần writer unlock sẽ quan sát được giá trị đã ghi trước đó. Không cần khai báo endpoint là volatile chỉ để thay thế cơ chế publication này.

Bảo đảm visibility chỉ áp dụng cho các đường truy cập dùng đúng lock. Một phương thức đọc endpoint trực tiếp không lấy lock sẽ không tự động được bảo vệ chỉ vì lớp có một ReentrantLock.

## 5. Fairness: công bằng khi tranh chấp lock

`ReentrantLock` có hai chế độ:

```java
ReentrantLock nonFair = new ReentrantLock();
ReentrantLock fair = new ReentrantLock(true);
```

- Lock mặc định là non-fair.
- Fair lock ưu tiên thread đã chờ lâu nhất khi nhiều thread tranh chấp theo cơ chế hàng đợi của lock.
- Fairness có thể giảm nguy cơ một thread liên tục bị các thread mới vượt qua, nhưng thường làm giảm throughput trong một số workload.
- Fair lock không bảo đảm công bằng tuyệt đối của scheduler hệ điều hành; thread được cấp lock vẫn cần được CPU để tiếp tục.

### 5.1. Fairness không thay thế thiết kế đúng

Chọn fair lock không sửa được deadlock, vùng critical section quá dài hoặc thứ tự lock không nhất quán. Nó chỉ ảnh hưởng chính sách cấp lock khi có cạnh tranh.

Một chi tiết API cần nhớ: `tryLock()` không tham số có thể lấy lock ngay cả khi thread khác đang chờ, kể cả khi lock được cấu hình fair. Nếu cần một lần thử có xét fairness, có thể dùng overload timeout với thời gian bằng 0:

```java
boolean acquired = lock.tryLock(0, TimeUnit.SECONDS);
```

Overload có timeout có thể ném `InterruptedException`; caller phải xử lý tín hiệu interrupt. Không dùng fairness như một giả định về thứ tự hoàn tất nghiệp vụ.

## 6. Các cách chờ lấy lock

`Lock` cung cấp nhiều cách lấy lock để phù hợp với chính sách dừng và timeout của ứng dụng.

| API | Hành vi | Kết quả |
| --- | --- | --- |
| `lock()` | Chờ đến khi lấy được lock; không hủy việc chờ chỉ vì interrupt | Không trả giá trị |
| `lockInterruptibly()` | Chờ nhưng cho phép thread bị interrupt thoát khỏi việc chờ | Có thể ném `InterruptedException` |
| `tryLock()` | Thử ngay, không chờ | `true` nếu lấy được, ngược lại `false` |
| `tryLock(time, unit)` | Chờ tối đa thời gian chỉ định và có thể bị interrupt | `true` nếu lấy được, `false` nếu timeout |

### 6.1. lockInterruptibly cho tác vụ có thể bị hủy

```java
try {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Không lấy được lock vì thread bị interrupt trong lúc chờ.
}
```

Nếu `lockInterruptibly()` ném `InterruptedException`, thread chưa lấy được lock từ lời gọi đó nên không gọi `unlock()` cho lần lấy này. Khi đã lấy lock thành công, `finally` chịu trách nhiệm nhả lock.

`lock()` không có hành vi hủy chờ theo interrupt. Nếu ứng dụng cần dừng một thread đang chờ lock, `lockInterruptibly()` thường thể hiện ý định rõ hơn.

### 6.2. tryLock không chờ

```java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    // Bận: bỏ qua, thử lại sau hoặc trả trạng thái phù hợp.
}
```

`tryLock()` hữu ích khi không muốn chờ vô hạn. Tuy nhiên, vòng lặp thử liên tục không có backoff sẽ tiêu tốn CPU và có thể tạo tranh chấp thêm. Chọn hành vi khi bận theo nghiệp vụ: bỏ qua, xếp hàng, trả lỗi tạm thời hoặc thử lại sau một khoảng nghỉ có giới hạn.

### 6.3. tryLock với timeout

```java
boolean acquired = false;
try {
    acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return; // Không lấy được lock trong thời hạn.
    }

    updateSharedState();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
} finally {
    if (acquired) {
        lock.unlock();
    }
}
```

Biến acquired bảo đảm chỉ nhả lock nếu lần lấy đã thành công. Timeout giới hạn thời gian chờ nhưng không tự hủy công việc khác đang giữ lock.

## 7. Condition: chờ một điều kiện trạng thái

`Condition` cho phép thread chờ cho đến khi một predicate (điều kiện trạng thái) có thể đúng. Một `ReentrantLock` có thể tạo nhiều condition để phân biệt các nhóm thread chờ khác nhau.

```java
ReentrantLock lock = new ReentrantLock();
Condition notEmpty = lock.newCondition();
Condition notFull = lock.newCondition();
```

Ví dụ hàng đợi có giới hạn:

- Producer chờ trên `notFull` khi queue đã đầy.
- Consumer chờ trên `notEmpty` khi queue đang rỗng.
- Khi producer thêm phần tử, nó signal `notEmpty`.
- Khi consumer lấy phần tử, nó signal `notFull`.

### 7.1. await phải nằm trong vòng lặp kiểm tra predicate

Không viết:

```java
lock.lock();
try {
    if (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Hãy dùng `while`:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    useResource();
} finally {
    lock.unlock();
}
```

Lý do:

- `await()` có thể thức dậy giả (spurious wakeup).
- Thread được signal có thể phải chờ lock được nhả và lấy lại.
- Một thread khác có thể thay đổi trạng thái trước khi thread đang chờ lấy lại lock.
- Signal chỉ báo có thể thử kiểm tra lại điều kiện; nó không chứng minh predicate chắc chắn còn đúng khi thread tiếp tục.

Vì vậy, luôn kiểm tra lại predicate dưới cùng lock trước khi sử dụng trạng thái.

### 7.2. await nhả lock và lấy lại lock

Khi gọi `condition.await()` trong lúc đang giữ lock:

1. Thread phải sở hữu lock liên kết với condition.
2. `await()` đưa thread vào trạng thái chờ và nhả lock để thread khác có thể thay đổi predicate.
3. Khi được signal, interrupt hoặc thức dậy giả, thread cạnh tranh để lấy lại lock.
4. `await()` chỉ trả về sau khi thread đã lấy lại lock.

Với `ReentrantLock`, nếu thread đang giữ lock nhiều lần trước khi gọi `await()`, việc chờ nhả lock và lấy lại sẽ khôi phục số lần giữ tương ứng khi `await()` trả về. Dù vậy, thiết kế dễ hiểu nhất là gọi `await()` tại vùng có một cấp sở hữu lock và luôn giữ cấu trúc `try/finally`.

Nếu `await()` bị interrupt, condition reacquire lock trước khi ném `InterruptedException` cho caller. Vì vậy cấu trúc `try/finally` quanh vùng đã khóa vẫn có thể gọi `unlock()` an toàn khi exception thoát ra.

`signal()` và `signalAll()` phải được gọi khi thread đang giữ lock tương ứng. Chúng đánh thức thread chờ; thread được đánh thức vẫn phải lấy lại lock trước khi tiếp tục.

## 8. Ví dụ bounded buffer với ReentrantLock và Condition

Ví dụ sau minh họa hai condition cho hai predicate khác nhau. Đây là cách triển khai học thuật cho một buffer có giới hạn; trong ứng dụng thông thường, `BlockingQueue` thường là lựa chọn đơn giản hơn nếu semantics queue đáp ứng yêu cầu.

```java
import java.util.LinkedList;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final LinkedList<E> items = new LinkedList<E>();
    private final int capacity;
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.capacity = capacity;
    }

    public void put(E item) throws InterruptedException {
        if (item == null) {
            throw new NullPointerException("item");
        }

        lock.lockInterruptibly();
        try {
            while (items.size() == capacity) {
                notFull.await();
            }
            items.addLast(item);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (items.isEmpty()) {
                notEmpty.await();
            }
            E item = items.removeFirst();
            notFull.signal();
            return item;
        } finally {
            lock.unlock();
        }
    }
}
```

Điểm cần quan sát:

- `items` chỉ được đọc/ghi khi đang giữ `lock`.
- `notFull` và `notEmpty` gắn với chính lock này.
- Producer chờ trong `while` khi buffer đầy.
- Consumer chờ trong `while` khi buffer rỗng.
- Sau khi thêm phần tử, producer signal một consumer đang chờ.
- Sau khi lấy phần tử, consumer signal một producer đang chờ.
- `lockInterruptibly()` cho phép thread dừng khi đang chờ lấy lock; `await()` cũng có thể ném `InterruptedException`.
- `finally` luôn nhả lock nếu đã lấy thành công.

Trong trường hợp nhiều producer/consumer và nhiều điều kiện phức tạp, cần xem xét khi nào dùng `signal()` và khi nào dùng `signalAll()`. `signalAll()` đánh thức mọi thread đang chờ condition; chúng sẽ lần lượt cạnh tranh lấy lock và kiểm tra lại predicate. Nó có thể đơn giản hóa tính đúng nhưng gây nhiều lần thức dậy không cần thiết.

## 9. Deadlock và thứ tự lấy nhiều lock

Tính tái nhập không loại bỏ deadlock giữa nhiều lock. Một tình huống điển hình:

```text
Thread A                         Thread B
--------                         --------
holds lock-1                     holds lock-2
waits for lock-2                 waits for lock-1

Không thread nào có thể tiếp tục.
```

Ví dụ:

```java
// Thread A
lock1.lock();
try {
    lock2.lock();
    try {
        transferA();
    } finally {
        lock2.unlock();
    }
} finally {
    lock1.unlock();
}

// Thread B có thể deadlock nếu lấy lock2 trước rồi chờ lock1.
```

### 9.1. Quy định thứ tự lock toàn cục

Nếu nhiều đường code phải lấy cùng hai lock, hãy quy định một thứ tự duy nhất, ví dụ luôn lấy lock của account có ID nhỏ trước rồi mới lấy lock của account có ID lớn. Mọi đường code phải tuân thủ cùng quy tắc.

Không để một phương thức lấy `lockA` rồi `lockB` trong khi phương thức khác lấy `lockB` rồi `lockA`.

### 9.2. Dùng tryLock timeout khi cần thoát khỏi chờ vòng

`tryLock(timeout, unit)` có thể giúp một thread bỏ cuộc nếu không lấy được lock thứ hai trong thời hạn:

```java
boolean firstHeld = false;
boolean secondHeld = false;

try {
    firstHeld = firstLock.tryLock(1, TimeUnit.SECONDS);
    if (!firstHeld) {
        return false;
    }

    secondHeld = secondLock.tryLock(1, TimeUnit.SECONDS);
    if (!secondHeld) {
        return false;
    }

    performTransfer();
    return true;
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return false;
} finally {
    if (secondHeld) {
        secondLock.unlock();
    }
    if (firstHeld) {
        firstLock.unlock();
    }
}
```

Timeout ngăn việc chờ vô hạn trong ví dụ này, nhưng không tự bảo đảm throughput hoặc công bằng. Nếu nhiều thread liên tục tranh chấp và cùng retry, có thể xảy ra livelock hoặc starvation. Thứ tự lock thống nhất vẫn là biện pháp thiết kế ưu tiên.

## 10. ReentrantLock và synchronized

Hai cơ chế đều có thể bảo vệ critical section và tạo quan hệ visibility. Chọn theo nhu cầu thực tế:

| Tiêu chí | `synchronized` | `ReentrantLock` |
| --- | --- | --- |
| Tự nhả khi thoát block | Có | Không; phải gọi `unlock()` trong `finally` |
| Tái nhập | Có | Có |
| Chờ lấy lock có thể interrupt | Không có API tương ứng cho monitor entry | Có `lockInterruptibly()` |
| Thử lấy lock không chờ | Không có API tương ứng | Có `tryLock()` |
| Chờ lấy lock có timeout | Không có API tương ứng | Có `tryLock(time, unit)` |
| Nhiều condition cho một lock | `wait/notify` gắn với monitor | Có thể tạo nhiều `Condition` |
| Fairness có thể cấu hình | Không có tùy chọn fairness cho monitor | Có constructor fair |
| Độ phức tạp quản lý | Thấp | Cao hơn, phải quản lý ownership và unlock |

Không nên thay mọi `synchronized` bằng `ReentrantLock` chỉ vì API có nhiều tính năng. Với critical section đơn giản, `synchronized` thường dễ đọc và tự quản lý nhả monitor. Chọn `ReentrantLock` khi cần interruptible acquisition, timeout, fairness hoặc nhiều condition tách biệt.

## 11. Các phương thức quan sát và giới hạn của chúng

`ReentrantLock` cung cấp một số phương thức chẩn đoán:

- `isLocked()`: cho biết lock đang được một thread giữ tại thời điểm quan sát.
- `isHeldByCurrentThread()`: cho biết thread hiện tại có đang giữ lock không.
- `getHoldCount()`: số lần thread hiện tại giữ lock.
- `isFair()`: lock có được cấu hình fair hay không.
- `getQueueLength()`: ước lượng số thread đang chờ lấy lock.

Các giá trị này chỉ phục vụ quan sát/chẩn đoán; trạng thái có thể đổi ngay sau khi đọc. Không dùng `getQueueLength()` để quyết định chắc chắn rằng có thể vào critical section, và không dùng `isLocked()` thay cho `tryLock()`.

Nếu cần bảo vệ dữ liệu, hãy dựa vào thao tác lock thực tế và invariant được bảo vệ, không dựa vào snapshot trạng thái chẩn đoán.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Quên `unlock()` khi exception xảy ra | Thread khác có thể chờ mãi | Đặt `unlock()` trong `finally` |
| Lấy lock hai lần nhưng nhả một lần | Hold count vẫn lớn hơn 0 | Cân bằng từng lần lấy/nhả |
| Nghĩ thread khác có thể unlock hộ | Ném `IllegalMonitorStateException` | Owner thread tự nhả lock |
| Cho rằng reentrant ngăn mọi deadlock | Deadlock giữa nhiều lock vẫn xảy ra | Thống nhất thứ tự lấy lock |
| Dùng `tryLock()` lặp liên tục | Busy spinning, contention hoặc livelock | Timeout, backoff và chính sách retry |
| Gọi `await()` ngoài lock tương ứng | Ném `IllegalMonitorStateException` | Lấy lock trước khi chờ |
| Dùng `if` thay vì `while` quanh await | Có thể tiếp tục khi predicate vẫn false | Luôn kiểm tra predicate trong vòng lặp |
| Gọi `signal()` ngoài lock | Ném `IllegalMonitorStateException` | Signal khi đang sở hữu lock |
| Nghĩ signal chuyển quyền lock ngay | Thread được đánh thức vẫn phải lấy lại lock | Giữ predicate và lock đúng quy trình |
| Giữ lock khi gọi I/O chậm | Tăng thời gian chờ và nguy cơ deadlock liên tầng | Giảm critical section; tách I/O khi invariant cho phép |
| Nghĩ fair lock bảo đảm thread luôn được chạy | Scheduler vẫn có thể trì hoãn thread | Theo dõi latency và chọn fairness theo workload |
| Dùng trạng thái chẩn đoán như reservation | Trạng thái có thể đổi ngay sau khi đọc | Dùng `tryLock()` hoặc thao tác đồng bộ thực tế |

## 13. Bài tập thực hành

### Bài 1 — Hold count sau lời gọi lồng nhau

Một thread gọi `lock.lock()`, sau đó gọi một phương thức khác cũng gọi `lock.lock()` trên cùng đối tượng `ReentrantLock`. Hold count thay đổi thế nào?

**Đáp án:** tăng từ 1 lên 2. Khi phương thức bên trong gọi `unlock()`, hold count giảm về 1; lock chỉ được nhả hoàn toàn sau lần `unlock()` tương ứng ở phương thức ngoài.

### Bài 2 — Vì sao phải unlock trong finally?

Một phương thức gọi `lock.lock()`, cập nhật trạng thái rồi gọi một hàm có thể ném exception. Nếu `unlock()` nằm sau lời gọi hàm đó mà không có `finally`, điều gì xảy ra?

**Đáp án:** nếu exception thoát ra, `unlock()` không chạy; lock vẫn bị thread hiện tại giữ và thread khác có thể bị chặn. Đặt `unlock()` trong `finally`.

### Bài 3 — Khi nào dùng lockInterruptibly?

Một worker có thể bị yêu cầu dừng trong lúc chờ lock. Nên dùng `lock()` hay `lockInterruptibly()`?

**Đáp án:** dùng `lockInterruptibly()` nếu chính sách yêu cầu worker có thể bỏ chờ khi bị interrupt. Nếu method ném `InterruptedException`, lần lấy lock đó chưa thành công nên không unlock; khôi phục interrupt nếu không truyền exception lên.

### Bài 4 — Predicate sau signal

Một consumer chờ `notEmpty`. Producer gọi `signal()`. Vì sao consumer vẫn phải kiểm tra `while (queue.isEmpty())` sau khi `await()` trả về?

**Đáp án:** có thể có spurious wakeup, hoặc consumer khác lấy phần tử trước khi thread được signal lấy lại lock. Signal chỉ yêu cầu kiểm tra lại predicate, không bảo đảm predicate vẫn đúng.

### Bài 5 — Fair lock và tryLock

Một `ReentrantLock(true)` đang có thread chờ. Thread mới gọi `tryLock()` không tham số. Có chắc thread đang chờ lâu nhất được ưu tiên không?

**Đáp án:** không. `tryLock()` không tham số có thể lấy lock ngay nếu lock đang rảnh, kể cả khi có thread đang chờ. Nếu cần tôn trọng fairness, dùng overload `tryLock(0, TimeUnit.SECONDS)` và xử lý `InterruptedException`.

### Bài 6 — Deadlock giữa hai lock

Thread A lấy lock X rồi chờ Y; thread B lấy Y rồi chờ X. `ReentrantLock` có ngăn được tình huống này không?

**Đáp án:** không. Tính tái nhập chỉ cho owner lấy lại cùng lock. Cần quy định thứ tự lấy lock nhất quán hoặc dùng timeout/tryLock với chính sách retry phù hợp.

## Ghi nhớ

- `ReentrantLock` cho phép owner lấy lại cùng lock; mỗi lần lấy làm tăng hold count và phải có một lần unlock tương ứng.
- Chỉ thread sở hữu lock được unlock; luôn đặt unlock trong `finally`.
- `unlock()` happens-before lần `lock()` thành công tiếp theo trên cùng lock, tạo bảo đảm visibility cho dữ liệu được bảo vệ đúng cách.
- Fair lock ưu tiên thread chờ lâu hơn khi cạnh tranh, nhưng có thể giảm throughput và không điều khiển fairness của CPU scheduler.
- Dùng `lockInterruptibly()` khi cần hủy việc chờ bằng interrupt; dùng `tryLock` hoặc timed `tryLock` khi cần giới hạn thời gian chờ.
- `Condition.await()` nhả lock và lấy lại trước khi trả về; luôn kiểm tra predicate trong `while`, signal khi đang giữ lock.
- Tính tái nhập không ngăn deadlock giữa nhiều lock; thống nhất thứ tự lấy lock và giữ critical section ngắn.
- `synchronized` vẫn phù hợp cho vùng bảo vệ đơn giản; dùng `ReentrantLock` khi cần các khả năng điều khiển bổ sung.
