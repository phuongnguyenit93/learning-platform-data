# tryLock và thao tác thử khóa có thời hạn

## 1. Vì sao cần thử khóa thay vì luôn chờ?

Khi nhiều thread cùng truy cập một trạng thái mutable, khóa giúp bảo vệ critical section. Với `Lock` và `ReentrantLock`, cách thông thường là gọi `lock()` rồi thực hiện công việc. Nếu khóa đang được thread khác giữ, caller phải chờ cho tới khi lấy được khóa.

Trong một số tình huống, chờ vô hạn không phù hợp:

- Request có deadline và không thể dành toàn bộ thời gian để đợi lock.
- Một tác vụ nền chỉ nên chạy khi không có lần chạy khác đang giữ tài nguyên.
- Hệ thống cần bỏ qua hoặc trì hoãn công việc khi có tranh chấp.
- Một thao tác cần nhiều lock và muốn tránh giữ lock thứ nhất quá lâu trong lúc chờ lock thứ hai.
- Thread cần có khả năng hủy việc chờ khi nhận interrupt.

`tryLock()` và `tryLock(timeout, unit)` cung cấp hai lựa chọn:

- **Thử ngay:** nếu lock đang rảnh thì lấy; nếu đang bị giữ thì trả `false` ngay.
- **Thử trong thời hạn:** nếu lock rảnh thì lấy; nếu đang bị giữ thì chờ tối đa khoảng thời gian đã định, rồi trả `false` nếu hết hạn.

Đây là các API chuẩn từ Java 5 và vẫn được dùng trong Java hiện đại. Chúng giúp ứng dụng kiểm soát thời gian chờ và lựa chọn hành vi khi lock contention xảy ra.

Sau bài học, bạn có thể:

1. Phân biệt `tryLock()` với `lock()` và `lockInterruptibly()`.
2. Dùng `tryLock(timeout, unit)` để giới hạn thời gian chờ.
3. Giải phóng lock đúng cách chỉ khi đã acquire thành công.
4. Hiểu tương tác giữa tryLock và fairness của `ReentrantLock`.
5. Xử lý interrupt, timeout và fallback theo deadline nghiệp vụ.
6. Dùng tryLock để giảm rủi ro chờ chéo khi cần nhiều lock.
7. Nhận diện những trường hợp tryLock không giải quyết được deadlock hoặc starvation.

## 2. Các phương thức lấy lock trong Lock

Interface `Lock` cung cấp nhiều cách acquire:

| Phương thức | Khi lock đang bị giữ | Có thể bị interrupt trong lúc chờ? | Kết quả |
| --- | --- | --- | --- |
| `lock()` | Chờ cho tới khi lấy được lock | Không trả `InterruptedException` | Không có giá trị trả về |
| `lockInterruptibly()` | Chờ cho tới khi lấy được lock hoặc bị interrupt | Có | Ném `InterruptedException` nếu bị ngắt |
| `tryLock()` | Không chờ; thử một lần | Không | `true` nếu lấy được, ngược lại `false` |
| `tryLock(timeout, unit)` | Chờ tối đa thời hạn | Có | `true` nếu lấy được, `false` nếu timeout |

`tryLock(timeout, unit)` cũng có thể ném `InterruptedException`. Khi method này ném exception do interrupt, trạng thái interrupt của thread bị xóa theo hợp đồng của thao tác interruptible. Caller cần truyền exception lên, kết thúc công việc hoặc khôi phục interrupt status nếu không thể truyền tiếp.

### 2.1. tryLock() không chờ

Ví dụ:

```java
Lock lock = new ReentrantLock();

if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    handleContention();
}
```

Nếu lock đang rảnh, caller sở hữu lock và có thể vào critical section. Nếu lock đang bị giữ, phương thức trả `false` ngay; caller không được truy cập trạng thái cần lock bảo vệ như thể đã acquire.

Đây là lựa chọn phù hợp khi ứng dụng có hành vi thay thế rõ ràng, ví dụ bỏ qua một lần refresh trùng lặp hoặc trả trạng thái bận cho caller.

### 2.2. tryLock(timeout, unit) chờ có giới hạn

Ví dụ:

```java
Lock lock = new ReentrantLock();

boolean acquired = lock.tryLock(200, TimeUnit.MILLISECONDS);

if (!acquired) {
    return; // Hết thời gian chờ, chưa sở hữu lock.
}

try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Caller có thể chờ tối đa 200 ms để lấy lock. Nếu thành công, phải unlock trong `finally`. Nếu trả false, không gọi unlock vì thread chưa sở hữu lock.

Thời gian thực tế có thể chịu ảnh hưởng của scheduler và hệ điều hành; timeout là giới hạn logic cho việc chờ theo API, không phải cam kết thời gian thực chính xác đến từng millisecond.

### 2.3. Không nhầm timeout với thời gian thực thi

`tryLock(200, MILLISECONDS)` giới hạn thời gian **đợi lấy lock**. Sau khi lấy được lock, critical section có thể chạy thêm 5 giây hoặc lâu hơn.

Nếu nghiệp vụ có deadline tổng thể, cần tính cả:

- Thời gian chờ lock.
- Thời gian thực hiện critical section.
- Thời gian gọi dịch vụ ngoài.
- Thời gian cleanup và trả kết quả.

Không dùng timeout lock như thể nó tự đặt deadline cho toàn bộ request.

## 3. Quy tắc sở hữu lock và finally

Lock thường gắn quyền sở hữu với thread đã acquire. Chỉ thread sở hữu mới được gọi `unlock()` hợp lệ đối với các implementation như `ReentrantLock`.

Mẫu an toàn:

```java
if (lock.tryLock()) {
    try {
        performCriticalSection();
    } finally {
        lock.unlock();
    }
}
```

Mẫu sai:

```java
try {
    if (!lock.tryLock()) {
        return;
    }

    performCriticalSection();
} finally {
    lock.unlock(); // Sai nếu tryLock trả false.
}
```

Trong mẫu sai, `finally` luôn chạy kể cả khi `tryLock()` trả false. Gọi unlock khi chưa sở hữu lock có thể ném `IllegalMonitorStateException` và che khuất kết quả xử lý ban đầu.

Nếu cần viết code dễ đọc với nhiều nhánh, lưu kết quả acquire rồi chỉ unlock khi đã acquire:

```java
boolean acquired = false;

try {
    acquired = lock.tryLock(100, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return;
    }

    performCriticalSection();
} finally {
    if (acquired) {
        lock.unlock();
    }
}
```

Với `ReentrantLock`, lock có tính reentrant: cùng một thread có thể acquire lại lock nó đang sở hữu. Mỗi lần acquire thành công làm tăng hold count; cần có số lần unlock tương ứng để lock thực sự được nhả.

## 4. Ví dụ hoàn chỉnh: thử khóa khi cập nhật cache

Một ứng dụng có nhiều request cùng yêu cầu làm mới cache. Chỉ cần một thread thực hiện refresh; request khác có thể bỏ qua nếu lần refresh đã chạy.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class CacheRefresher {
    private final ReentrantLock refreshLock = new ReentrantLock();

    public boolean refreshIfIdle() {
        if (!refreshLock.tryLock()) {
            return false; // Một lần refresh khác đang giữ lock.
        }

        try {
            refreshCacheFromSource();
            return true;
        } finally {
            refreshLock.unlock();
        }
    }

    private void refreshCacheFromSource() {
        // Đọc dữ liệu mới và cập nhật cache trong critical section.
    }
}
```

Ý nghĩa:

- Request đầu tiên lấy được lock và chạy refresh.
- Request đến trong lúc refresh đang chạy nhận `false` ngay.
- Request không phải xếp hàng chờ cùng một công việc có thể được bỏ qua.
- Lock được giải phóng ngay cả khi refresh ném exception.

Cách làm này chỉ phù hợp khi bỏ qua một lần refresh trùng lặp là chấp nhận được. Nếu request phải nhận dữ liệu mới nhất, cần một giao thức khác như chờ Future của lần refresh hiện tại, dùng trạng thái completion hoặc đưa yêu cầu vào queue.

Không nên trả về `false` rồi giả định cache chắc chắn sẽ được refresh thành công; thread đang giữ lock có thể thất bại. Nếu kết quả refresh ảnh hưởng nghiệp vụ, cần quan sát lỗi và trạng thái freshness.

## 5. Ví dụ thao tác có thời hạn và xử lý interrupt

`tryLock(timeout, unit)` có thể ném `InterruptedException`. Method nên quyết định rõ có truyền exception hay xử lý tại chỗ.

Ví dụ một method có thể truyền exception:

```java
boolean updateWithTimeout(Lock lock)
        throws InterruptedException {

    if (!lock.tryLock(300, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        updateSharedState();
        return true;
    } finally {
        lock.unlock();
    }
}
```

Caller nhận một trong ba kết quả:

- `true`: lấy lock và cập nhật thành công.
- `false`: hết thời gian chờ, không sở hữu lock.
- `InterruptedException`: thread bị yêu cầu ngừng chờ.

Nếu method không thể khai báo checked exception, cần khôi phục interrupt status và kết thúc hoặc trả tín hiệu cancellation theo hợp đồng:

```java
boolean updateWithoutCheckedException(Lock lock) {
    boolean acquired = false;

    try {
        acquired = lock.tryLock(300, TimeUnit.MILLISECONDS);
        if (!acquired) {
            return false;
        }

        updateSharedState();
        return true;
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return false;
    } finally {
        if (acquired) {
            lock.unlock();
        }
    }
}
```

Không bắt `InterruptedException` rồi tiếp tục chờ hoặc tiếp tục công việc như bình thường. Interrupt là tín hiệu điều khiển; hãy truyền tiếp hoặc khôi phục trạng thái nếu method hiện tại không thể truyền exception.

## 6. Fairness và hành vi barging của ReentrantLock

`ReentrantLock` có thể được tạo với chính sách fair:

```java
ReentrantLock fairLock = new ReentrantLock(true);
ReentrantLock nonFairLock = new ReentrantLock(false);
```

Lock fair cố gắng cấp quyền theo thứ tự các thread chờ lâu hơn. Lock non-fair cho phép thread mới giành lock trước thread đang chờ trong một số tình huống; cách này thường có throughput tốt hơn nhưng có thể làm một thread chờ lâu.

Cần chú ý một khác biệt quan trọng:

- `tryLock()` không tham gia hàng chờ fairness như một lần acquire thông thường. Nếu lock đang rảnh, nó có thể lấy ngay dù có thread khác đang chờ trên fair lock. Đây là hành vi **barging**.
- `tryLock(timeout, unit)` tôn trọng chính sách fairness của fair `ReentrantLock` khi phải cạnh tranh để acquire.
- Nếu muốn một lần thử gần như tức thời nhưng vẫn tôn trọng fairness và kiểm tra interrupt, dùng `tryLock(0, TimeUnit.SECONDS)`.

Ví dụ:

```java
ReentrantLock fairLock = new ReentrantLock(true);

// Có thể barging ngay cả khi thread khác đang xếp hàng:
boolean acquired = fairLock.tryLock();

// Lần thử timeout bằng 0 tuân theo fairness của fair lock:
boolean fairAttempt =
        fairLock.tryLock(0, TimeUnit.SECONDS);
```

Fairness không đảm bảo thứ tự chạy của CPU hoặc thời điểm thread được scheduler cấp CPU. Nó là chính sách cạnh tranh lock, không phải bảo đảm mọi thread hoàn tất theo FIFO.

### 6.1. Khi nào chọn fair lock?

Fair lock có thể hữu ích khi thời gian chờ giữa các thread cần cân bằng và starvation do cạnh tranh lock là mối quan tâm. Đổi lại, chi phí điều phối có thể làm giảm throughput.

Không bật fairness chỉ vì nghĩ nó luôn tốt hơn. Hãy đo throughput, tail latency và thời gian chờ thực tế trong workload đại diện.

### 6.2. Khi nào chọn non-fair lock?

Non-fair lock thường là mặc định của `ReentrantLock`. Nó phù hợp khi ưu tiên throughput và chấp nhận việc thread mới đôi khi lấy lock trước thread đã chờ.

Nếu ứng dụng có deadline cho từng request, fair lock không thay thế timeout. Vẫn cần giới hạn thời gian chờ và xử lý trường hợp không acquire được.

## 7. Dùng tryLock để giảm rủi ro deadlock khi cần nhiều lock

Deadlock có thể xuất hiện khi các thread lấy nhiều lock theo thứ tự ngược nhau:

```text
Thread A: giữ lockX -> chờ lockY
Thread B: giữ lockY -> chờ lockX
```

Một cách cơ bản để giảm rủi ro là dùng thứ tự lock toàn cục nhất quán. Nếu không thể bảo đảm thứ tự, có thể thử lấy lock thứ hai với timeout; nếu thất bại, nhả lock đã lấy rồi thử lại hoặc trả lỗi.

Ví dụ:

```java
boolean transferWithTimeout(
        Lock accountA,
        Lock accountB,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    long budget = unit.toNanos(timeout);
    long deadline = System.nanoTime() + budget;

    boolean lockedA = false;
    boolean lockedB = false;

    try {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !accountA.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        lockedA = true;

        remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !accountB.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        lockedB = true;

        transferBalance();
        return true;
    } finally {
        if (lockedB) {
            accountB.unlock();
        }
        if (lockedA) {
            accountA.unlock();
        }
    }
}
```

Đoạn code dùng một deadline chung để tổng thời gian chờ hai lock không bị nhân đôi thành hai lần timeout độc lập. Việc nhả lock theo thứ tự ngược với thứ tự acquire giúp cấu trúc vùng khóa dễ kiểm tra.

Đây là ví dụ minh họa; trong code thực tế, hai account cần được chọn theo định danh ổn định và các thao tác cập nhật phải bảo toàn invariant nghiệp vụ.

### 7.1. Vì sao phải nhả lock thứ nhất nếu lock thứ hai thất bại?

Nếu thread lấy lock A rồi chờ lock B quá lâu, nó tiếp tục giữ tài nguyên A và có thể ngăn các thread khác tiến triển. Khi không lấy được lock B trong deadline, nhả A giúp giảm thời gian giữ tài nguyên.

Tuy nhiên, nếu code đã thực hiện một phần thay đổi dưới lock A trước khi thất bại ở lock B, việc nhả A không tự rollback thay đổi. Hãy acquire đủ lock trước khi thay đổi trạng thái hoặc dùng transaction/rollback phù hợp.

### 7.2. TryLock không tự loại bỏ mọi deadlock

TryLock có thể tránh một số tình huống chờ vô hạn khi phối hợp nhiều lock, nhưng không đảm bảo toàn hệ thống không deadlock:

- Code có thể vẫn gọi `lock()` ở một nhánh khác.
- Task có thể giữ monitor hoặc resource ngoài lock đang thử.
- Hai thread có thể liên tục lấy rồi nhả lock và không tiến triển (livelock).
- Một thread có thể giữ lock trong khi chờ I/O hoặc Future.
- Logic retry có thể tạo starvation nếu không có backoff hoặc fairness phù hợp.

Ưu tiên thứ tự lock nhất quán. Dùng timed tryLock như một lớp bảo vệ bổ sung khi thật sự cần.

## 8. Deadline, retry và backoff

Một lỗi thường gặp là lặp tryLock vô hạn:

```java
while (!lock.tryLock()) {
    // Thử liên tục.
}
```

Đây là busy spin. Nó có thể chiếm CPU, làm thread đang giữ lock khó được scheduler cấp CPU hơn và khiến hệ thống kém ổn định.

Nếu nghiệp vụ cho phép retry, hãy đặt giới hạn:

- Tổng deadline.
- Số lần thử tối đa.
- Khoảng backoff tăng dần hoặc jitter.
- Chính sách khi hết deadline: trả bận, bỏ qua, đưa vào queue hoặc fallback.

Ví dụ retry có backoff đơn giản:

```java
boolean acquired = false;

for (int attempt = 0; attempt < 3; attempt++) {
    if (lock.tryLock()) {
        acquired = true;
        break;
    }

    TimeUnit.MILLISECONDS.sleep(20L * (attempt + 1));
}

if (!acquired) {
    return false;
}

try {
    performCriticalSection();
    return true;
} finally {
    lock.unlock();
}
```

Ví dụ này minh họa giới hạn số lần thử, nhưng `sleep` không tạo bảo đảm bộ nhớ và không phải cách đồng bộ. Trong production, retry phải có deadline và xử lý `InterruptedException` đúng cách; thời gian backoff cũng nên được điều chỉnh theo tải.

### 8.1. Không reset timeout ở mỗi lần retry

Nếu mỗi vòng gọi `tryLock(500, MILLISECONDS)`, tổng thời gian chờ có thể tăng lên nhiều lần 500 ms. Nếu nghiệp vụ đặt deadline tổng, hãy tính thời gian còn lại từ một mốc bắt đầu dùng `System.nanoTime()` rồi truyền phần còn lại vào mỗi lần thử.

Dùng `nanoTime()` cho đo thời gian trôi qua, không dùng `currentTimeMillis()` vì đồng hồ wall-clock có thể thay đổi.

## 9. Xử lý contention: nên làm gì khi tryLock trả false?

`false` chỉ cho biết lần thử không lấy được lock. Nó không cho biết thread nào đang giữ lock, công việc đó còn bao lâu hoặc trạng thái protected data hiện tại là gì.

Một số fallback thường gặp:

| Bối cảnh | Hành vi khi không lấy được lock |
| --- | --- |
| Refresh cache định kỳ | Bỏ qua lần refresh trùng, ghi metric |
| Request tương tác | Trả trạng thái bận hoặc thử lại trong deadline |
| Batch có thể trì hoãn | Đưa yêu cầu vào queue |
| Dữ liệu có bản sao an toàn | Dùng snapshot/stale read nếu nghiệp vụ cho phép |
| Cập nhật quan trọng | Retry có giới hạn hoặc báo lỗi để caller xử lý |
| Nhiều lock | Nhả lock đã lấy, backoff rồi thử lại |

Không chọn fallback làm thay đổi semantics nghiệp vụ một cách âm thầm. Ví dụ bỏ qua refresh có thể chấp nhận được; bỏ qua cập nhật số dư hoặc ghi đơn hàng thì không.

### 9.1. Không truy cập protected state sau khi thất bại

Sai:

```java
if (!lock.tryLock()) {
    return sharedState.value; // Không có bảo vệ của lock.
}
```

Nếu `sharedState` chỉ an toàn khi giữ lock, đọc nó sau khi tryLock thất bại là data race hoặc vi phạm invariant. Chỉ fallback sang stale read nếu có một cơ chế publication khác, chẳng hạn immutable snapshot được công bố qua volatile reference.

## 10. Memory visibility và tryLock thành công

Các implementation `Lock` chuẩn cung cấp semantics đồng bộ bộ nhớ tương ứng với monitor lock/unlock: thao tác unlock thành công happens-before một lần lock thành công tiếp theo trên cùng lock.

Khi `tryLock()` hoặc `tryLock(timeout, unit)` trả true, thread đã acquire lock và có thể truy cập trạng thái được bảo vệ theo giao thức lock. Khi phương thức trả false, không có quyền sở hữu lock và không được suy ra bảo đảm visibility như một lần acquire thành công.

Ví dụ:

```java
private final Lock lock = new ReentrantLock();
private int value;

void increment() {
    lock.lock();
    try {
        value++;
    } finally {
        lock.unlock();
    }
}

int tryRead() {
    if (!lock.tryLock()) {
        throw new IllegalStateException("State is busy");
    }

    try {
        return value;
    } finally {
        lock.unlock();
    }
}
```

Cả hai method bảo vệ `value` bằng cùng lock. `tryRead()` chỉ đọc khi acquire thành công; nếu không, nó báo bận thay vì đọc ngoài critical section.

Không trộn truy cập có lock với truy cập không lock tới cùng mutable state trừ khi có một giao thức đồng bộ khác được chứng minh đầy đủ.

## 11. ReentrantLock và Condition

`Condition` thường được tạo từ lock:

```java
ReentrantLock lock = new ReentrantLock();
Condition changed = lock.newCondition();
```

`Condition.await()` tạm nhả lock trong lúc chờ và reacquire lock trước khi trả về hoặc ném exception theo hợp đồng. Điều kiện luôn phải được kiểm tra trong vòng lặp vì await có thể thức dậy giả hoặc trạng thái có thể thay đổi trước khi thread lấy lại lock.

Ví dụ:

```java
lock.lock();
try {
    while (!ready) {
        changed.await();
    }
    consume();
} finally {
    lock.unlock();
}
```

Nếu đã acquire bằng `tryLock()`, có thể dùng Condition trong critical section theo cùng quy tắc ownership. Nhưng `await()` là thao tác chờ theo điều kiện, không phải timeout lock acquisition. Dùng `await(timeout, unit)` khi cần giới hạn thời gian chờ điều kiện; phân biệt nó với `tryLock(timeout, unit)` vốn giới hạn thời gian lấy lock ban đầu.

## 12. Ví dụ thực tế: cập nhật hai tài khoản

Một giao dịch chuyển tiền cần khóa hai account để tránh cập nhật đồng thời làm sai số dư. Nếu mỗi request có deadline, có thể thử lấy cả hai lock trong thời hạn chung.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    final long id;
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

final class TransferService {

    boolean transfer(
            Account from,
            Account to,
            long amount,
            long timeout,
            TimeUnit unit) throws InterruptedException {

        if (from == to || amount <= 0) {
            throw new IllegalArgumentException();
        }

        long deadline = System.nanoTime() + unit.toNanos(timeout);
        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        boolean firstLocked = false;
        boolean secondLocked = false;

        try {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0
                    || !first.lock.tryLock(
                            remaining, TimeUnit.NANOSECONDS)) {
                return false;
            }
            firstLocked = true;

            remaining = deadline - System.nanoTime();
            if (remaining <= 0
                    || !second.lock.tryLock(
                            remaining, TimeUnit.NANOSECONDS)) {
                return false;
            }
            secondLocked = true;

            if (from.balance < amount) {
                return false;
            }

            from.balance -= amount;
            to.balance += amount;
            return true;
        } finally {
            if (secondLocked) {
                second.lock.unlock();
            }
            if (firstLocked) {
                first.lock.unlock();
            }
        }
    }
}
```

Ví dụ sử dụng thứ tự lock theo account ID để tránh hai request khóa ngược thứ tự. Deadline chung giới hạn tổng thời gian chờ lấy hai lock. Nếu không lấy được lock thứ hai, lock thứ nhất được giải phóng trong finally.

Trong hệ thống thực tế, cần thêm validation số dư, overflow, persistence, transaction và idempotency. Ví dụ này chỉ minh họa phối hợp lock; lock trong JVM không thay thế transaction của database hoặc cơ chế xử lý giao dịch phân tán.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi unlock dù tryLock trả false | Ném IllegalMonitorStateException | Chỉ unlock khi đã acquire |
| Không unlock trong finally | Exception làm lock bị giữ mãi | Dùng try/finally |
| Nghĩ tryLock(timeout) giới hạn cả critical section | Công việc sau acquire vẫn có thể chạy lâu | Đặt deadline riêng cho toàn operation |
| Dùng tryLock() trên fair lock và mong FIFO | Có thể barging trước thread đang chờ | Dùng timed tryLock(0, unit) nếu cần tôn trọng fairness |
| Retry liên tục không backoff | Busy spin và CPU cao | Giới hạn retry, backoff và deadline |
| Mỗi lần retry reset timeout | Tổng thời gian chờ vượt deadline | Tính remaining time từ deadline chung |
| Đọc protected state khi acquire thất bại | Data race hoặc invariant bị phá | Dùng fallback có publication riêng hoặc trả bận |
| Giữ lock khi gọi I/O lâu | Các thread khác bị chặn lâu, tăng contention | Tách phần I/O khỏi critical section nếu an toàn |
| Nghĩ tryLock luôn ngăn deadlock | Deadlock qua resource khác hoặc livelock vẫn có thể xảy ra | Thứ tự lock nhất quán và review dependency |
| Dùng fair lock để thay timeout | Thread vẫn có thể chờ quá lâu | Dùng timeout theo deadline |
| Coi false là lỗi hệ thống | Bỏ lỡ cơ hội fallback bình thường | Xác định semantics khi lock đang bận |

## 14. Bài tập tự đánh giá

### Bài 1. tryLock tức thời

Một thread gọi `tryLock()` khi lock đang được thread khác giữ. Phương thức có chờ không? Giá trị trả về là gì?

**Đáp án:** Không chờ; trả `false` ngay. Caller không sở hữu lock và không được gọi unlock.

### Bài 2. Timed tryLock

Một thread gọi `tryLock(100, MILLISECONDS)`. Có những kết quả nào?

**Đáp án:** Trả true nếu acquire được trong thời hạn; trả false nếu hết thời hạn mà chưa acquire; ném InterruptedException nếu thread bị interrupt trong lúc chờ.

### Bài 3. Unlock trong finally

Vì sao không đặt `lock.unlock()` trong finally bên ngoài nhánh kiểm tra kết quả tryLock?

**Đáp án:** finally luôn chạy kể cả khi tryLock trả false. Unlock khi không sở hữu lock sẽ ném IllegalMonitorStateException. Cần chỉ unlock khi đã acquire thành công.

### Bài 4. Fair lock và barging

Một ReentrantLock được tạo với fair=true. Thread mới gọi `tryLock()` khi lock vừa rảnh nhưng một thread khác đang chờ. Thread mới có thể lấy lock không?

**Đáp án:** Có. tryLock() không chờ và có thể barging ngay cả trên fair lock. Dùng tryLock(0, unit) nếu cần tôn trọng fairness.

### Bài 5. Deadline hai lock

Một method phải lấy lock A rồi B trong tổng thời hạn 300 ms. Nếu mỗi lần gọi timed tryLock với 300 ms riêng biệt, thời gian chờ có thể lên đến bao lâu?

**Đáp án:** Gần 600 ms, chưa kể overhead. Cần tạo một deadline chung và truyền thời gian còn lại cho lần acquire tiếp theo.

### Bài 6. Timeout có dừng công việc không?

Một request timeout khi chờ lock. Nó có tự hủy thread đang giữ lock không?

**Đáp án:** Không. Timeout chỉ làm caller ngừng chờ acquire lock. Thread đang giữ lock tiếp tục công việc theo logic của nó.

### Bài 7. Nhiều lock

Vì sao nên nhả lock A nếu đã lấy A nhưng không lấy được B trong thời hạn?

**Đáp án:** Giảm thời gian giữ tài nguyên A và giúp thread khác tiến triển. Nếu đã sửa state trước đó, cần rollback hoặc transaction; chỉ nhả lock không tự hoàn tác thay đổi.

### Bài 8. Memory visibility

`tryLock()` trả false. Caller có thể đọc biến được bảo vệ bởi lock và dựa vào lần thử thất bại để tin rằng dữ liệu đã được đồng bộ không?

**Đáp án:** Không. Lần thử thất bại không acquire lock, nên caller không có quyền truy cập protected state theo giao thức lock. Cần một cơ chế publication khác nếu muốn đọc không khóa.

## 15. Checklist sử dụng tryLock trong production

1. Có lý do rõ ràng để bỏ qua hoặc giới hạn thời gian chờ lock không?
2. Nếu tryLock trả false, nghiệp vụ sẽ fallback, retry, queue hay trả trạng thái bận?
3. Chỉ unlock khi acquire thành công và luôn dùng finally chưa?
4. Thời hạn chờ có nằm trong deadline tổng thể của request không?
5. Nếu phải lấy nhiều lock, có thứ tự lock toàn cục hoặc một deadline chung không?
6. Khi timeout, lock đã lấy trước đó có được nhả không?
7. Có xử lý InterruptedException và khôi phục interrupt status đúng cách không?
8. Fairness có thực sự cần thiết? Có hiểu barging của tryLock() không?
9. Có vòng retry gây busy spin hoặc livelock không?
10. Có giữ lock khi gọi I/O, chờ Future hoặc truy cập dịch vụ chậm không?
11. Có đọc protected state sau khi acquire thất bại không?
12. Có metric cho acquisition success, contention, timeout và thời gian giữ lock không?
13. Có kiểm thử contention cao, interrupt, timeout và shutdown không?
14. Invariant nghiệp vụ có được bảo vệ xuyên suốt critical section không?

## 16. Tài liệu tham khảo

- [Java SE 25 API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng lock, tryLock, timed acquisition, interrupt và memory synchronization.
- [Java SE 25 API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): reentrancy, fairness, barging và các overload tryLock.
- [Java SE 25 API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): chờ điều kiện, timeout và interruption.
- [Java SE 25 API — `TimeUnit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): chuyển đổi và biểu diễn thời gian chờ.
- [Java SE 25 API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status và cooperative cancellation.

**Ghi nhớ:** `tryLock()` thử lấy lock ngay và trả false nếu đang bận; `tryLock(timeout, unit)` cho phép chờ trong thời hạn và có thể bị interrupt. Chỉ truy cập protected state và unlock sau khi acquire thành công. Với nhiều lock, dùng thứ tự nhất quán hoặc deadline chung rồi nhả các lock đã lấy nếu bước tiếp theo thất bại. TryLock là công cụ kiểm soát contention; nó không thay thế ownership, cleanup, transaction hoặc thiết kế tránh dependency cycle.
