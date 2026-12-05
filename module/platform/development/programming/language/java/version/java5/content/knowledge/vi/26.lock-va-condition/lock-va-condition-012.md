# Phối hợp thứ tự khóa để phòng tránh deadlock

## 1. Vì sao thứ tự lấy khóa quyết định khả năng tiến triển?

Một thao tác nghiệp vụ có thể cần bảo vệ nhiều tài nguyên cùng lúc. Ví dụ, chuyển tiền cần khóa cả tài khoản nguồn và tài khoản đích; cập nhật đơn hàng có thể cần khóa đơn hàng và kho; một service có thể giữ lock của cache rồi gọi thành phần quản lý metadata cũng cần lock khác.

Nếu các thread lấy cùng tập khóa theo thứ tự khác nhau, chúng có thể giữ khóa mà thread kia đang cần và chờ nhau vô thời hạn. Đây là **deadlock**.

Một cách phòng tránh nền tảng là thiết lập **thứ tự khóa toàn cục (global lock order)**:

1. Gán một thứ tự ổn định cho từng lock hoặc tài nguyên được bảo vệ.
2. Mọi đường code cần nhiều lock đều acquire theo thứ tự tăng dần đó.
3. Chỉ sau khi lấy đủ lock mới thực hiện thay đổi trên trạng thái chung.
4. Release theo thứ tự ngược để cấu trúc sở hữu dễ kiểm tra.

Nếu mọi thread đều tuân thủ cùng một thứ tự nghiêm ngặt, chu trình chờ khóa không thể hình thành. Kỹ thuật này áp dụng cho cả monitor của `synchronized` và các implementation của `Lock` như `ReentrantLock`.

Bài học thuộc chương **Lock và Condition** của module `JAVA_VERSION_JAVA5`. Các nguyên tắc này vẫn là nền tảng trong Java hiện đại.

Sau bài học, bạn có thể:

- Nhận diện deadlock do lấy khóa theo thứ tự ngược.
- Giải thích wait-for graph và circular wait.
- Thiết kế lock hierarchy bằng khóa định danh ổn định.
- Acquire nhiều lock theo thứ tự thống nhất và release an toàn.
- Áp dụng quy tắc cho monitor, `Lock` và các method gọi lồng nhau.
- Nhận diện các điểm chờ ngoài lock như I/O, Future, Condition và callback.
- Dùng timeout/`tryLock` như phương án bổ sung khi không thể áp dụng thứ tự toàn cục.
- Chẩn đoán deadlock bằng thread dump và `ThreadMXBean`.

## 2. Deadlock hình thành khi các thread chờ khóa theo chu trình

Xét hai tài nguyên có hai lock: `lockA` và `lockB`.

Một thread lấy A trước rồi chờ B:

```java
// Thread 1
synchronized (lockA) {
    synchronized (lockB) {
        updateAAndB();
    }
}
```

Thread khác lấy B trước rồi chờ A:

```java
// Thread 2
synchronized (lockB) {
    synchronized (lockA) {
        updateBAndA();
    }
}
```

Một lịch thực thi có thể xảy ra:

1. Thread 1 lấy được `lockA`.
2. Thread 2 lấy được `lockB`.
3. Thread 1 cần `lockB`, nhưng Thread 2 đang giữ.
4. Thread 2 cần `lockA`, nhưng Thread 1 đang giữ.
5. Cả hai thread đều không thể đi tiếp để nhả lock.

```mermaid
flowchart TD
    A["Thread 1 giữ lockA"] --> B["Thread 1 chờ lockB"]
    C["Thread 2 giữ lockB"] --> D["Thread 2 chờ lockA"]
    B --> E["lockB do Thread 2 giữ"]
    D --> F["lockA do Thread 1 giữ"]
    E --> C
    F --> A
```

Đây là một chu trình trong đồ thị chờ: Thread 1 chờ tài nguyên do Thread 2 giữ, đồng thời Thread 2 chờ tài nguyên do Thread 1 giữ.

### 2.1. Bốn điều kiện thường có trong deadlock

Một deadlock cổ điển có thể hình thành khi đồng thời tồn tại bốn điều kiện:

| Điều kiện | Ý nghĩa |
| --- | --- |
| Mutual exclusion | Tài nguyên chỉ được một thread sở hữu tại một thời điểm |
| Hold and wait | Thread đang giữ ít nhất một tài nguyên và chờ thêm tài nguyên khác |
| No preemption | Không thể tùy tiện lấy lock khỏi thread đang sở hữu |
| Circular wait | Có chuỗi thread chờ tài nguyên theo vòng khép kín |

Quy tắc thứ tự khóa tập trung phá điều kiện **circular wait**. Nếu mỗi thread chỉ lấy lock có thứ hạng cao hơn lock đang giữ, không thể tạo vòng quay giảm dần rồi trở lại tài nguyên ban đầu.

### 2.2. Deadlock không nhất thiết chỉ có hai thread

Với ba lock A, B, C, chu trình có thể dài hơn:

```text
Thread 1 giữ A, chờ B
Thread 2 giữ B, chờ C
Thread 3 giữ C, chờ A
```

Vì vậy, review chỉ hai lock hoặc chỉ hai method chưa đủ; cần xem toàn bộ đồ thị phụ thuộc giữa tài nguyên.

## 3. Lock hierarchy: đặt một thứ tự toàn cục

Một **lock hierarchy** gán thứ hạng cho từng lock. Ví dụ:

```text
RANK 10: lock cấu hình
RANK 20: lock tài khoản
RANK 30: lock ledger
RANK 40: lock audit
```

Quy tắc:

- Nếu đang giữ lock rank 10, có thể lấy rank 20, 30 hoặc 40.
- Nếu đang giữ lock rank 30, không được lấy rank 10 hoặc 20.
- Không có đường code nào lấy lock rank thấp hơn khi vẫn giữ lock rank cao hơn.
- Khi cần nhiều lock cùng rank, phải có một quy tắc tie-break ổn định và duy nhất.

Với thứ tự A < B < C, các thread chỉ được acquire theo A rồi B rồi C. Mọi thread đều tuân thủ thứ tự này nên không thể có thread giữ C chờ A trong khi thread khác giữ A chờ C.

### 3.1. Thứ hạng phải ổn định và duy nhất

Thứ tự khóa nên dựa trên một thuộc tính:

- Bất biến trong suốt vòng đời tài nguyên.
- Duy nhất trong phạm vi các tài nguyên có thể bị khóa cùng nhau.
- Có thể so sánh nhất quán ở mọi nơi.
- Không phụ thuộc trạng thái mutable đang được bảo vệ bởi chính lock đó.

Ví dụ tốt là account ID duy nhất, resource ID bất biến hoặc lock rank được cấp khi tạo đối tượng.

Không nên xếp thứ tự bằng số dư tài khoản, trạng thái đơn hàng hoặc timestamp có thể thay đổi. Nếu thứ tự thay đổi giữa hai lần gọi, hai thread có thể acquire cùng một cặp lock theo thứ tự khác nhau.

### 3.2. Không dùng identityHashCode làm thứ tự duy nhất mà không xử lý collision

`System.identityHashCode(object)` có thể hữu ích để phân biệt object trong một số tình huống, nhưng không bảo đảm duy nhất. Hai object khác nhau có thể có cùng identity hash code.

Nếu dùng nó để sắp thứ tự lock mà không có tie-break khi trùng, hai thread có thể chọn thứ tự không nhất quán. Ưu tiên ID duy nhất do ứng dụng cấp. Nếu phải dùng hash để tạo thứ tự, cần một cơ chế tie-break chung và được đồng bộ đúng cách.

### 3.3. Lock hierarchy phải bao phủ mọi đường code

Quy tắc chỉ có tác dụng khi tất cả đường code cùng chia sẻ tài nguyên đều tuân thủ. Một method lấy A rồi B không đủ nếu method khác, callback hoặc listener lấy B rồi A.

Hãy ghi thứ tự khóa trong thiết kế của module và review cả các method gọi lồng nhau. Lock hierarchy là quy ước ở cấp hệ thống, không phải lựa chọn riêng của từng method.

## 4. Ví dụ sai: chuyển tiền khóa theo tham số đầu vào

Nếu thread khóa tài khoản nguồn trước rồi tài khoản đích, hai giao dịch ngược chiều có thể deadlock.

```java
final class Account {
    final long id;
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

void transfer(Account from, Account to, long amount) {
    from.lock.lock();
    try {
        to.lock.lock();
        try {
            from.balance -= amount;
            to.balance += amount;
        } finally {
            to.lock.unlock();
        }
    } finally {
        from.lock.unlock();
    }
}
```

Nếu Thread 1 chuyển A sang B và Thread 2 chuyển B sang A:

- Thread 1 lấy lock A.
- Thread 2 lấy lock B.
- Thread 1 chờ lock B.
- Thread 2 chờ lock A.

`try-finally` bảo đảm lock được nhả khi stack unwind, nhưng **không ngăn deadlock**. `finally` giải quyết việc release sau khi có thể đi tới đó; nó không giúp thread thoát khỏi một lần acquire đang chờ vô hạn.

## 5. Ví dụ đúng: acquire theo account ID

Nếu mỗi account có ID duy nhất và bất biến, mọi giao dịch có thể lấy lock theo thứ tự ID tăng dần, không phụ thuộc chiều chuyển tiền.

```java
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

    boolean transfer(Account from, Account to, long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (from == to) {
            return true;
        }

        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        first.lock.lock();
        try {
            second.lock.lock();
            try {
                if (from.balance < amount) {
                    return false;
                }

                from.balance -= amount;
                to.balance += amount;
                return true;
            } finally {
                second.lock.unlock();
            }
        } finally {
            first.lock.unlock();
        }
    }
}
```

Giả sử A có ID 10 và B có ID 20:

- Giao dịch A → B lấy A rồi B.
- Giao dịch B → A cũng lấy A rồi B.
- Cả hai cùng tuân thủ một thứ tự nên không thể xảy ra tình huống một thread giữ A chờ B trong khi thread kia giữ B chờ A.

Chiều chuyển tiền chỉ quyết định tài khoản nào bị trừ và tài khoản nào được cộng; nó không quyết định thứ tự acquire.

### 5.1. Vì sao release theo thứ tự ngược?

Sau khi lấy `first` rồi `second`, release `second` trước rồi `first`. Với lock có ownership theo thread như `ReentrantLock`, thứ tự release ngược giúp cấu trúc nested critical section rõ ràng và dễ review.

Điều quan trọng để tránh deadlock là mọi đường acquire cùng tuân thủ thứ tự toàn cục. Release ngược là quy ước tốt để giảm lỗi quản lý ownership và làm code đối xứng với quá trình acquire.

### 5.2. Bảo đảm ID duy nhất

Ví dụ trên giả định `id` là duy nhất. Nếu hai Account khác nhau có cùng ID, biểu thức so sánh không tạo được thứ tự toàn phần. Trong domain thật, dùng khóa chính duy nhất hoặc một immutable lock rank.

Nếu ID có thể bằng nhau do dữ liệu lỗi, nên phát hiện và từ chối thay vì tự suy ra thứ tự dựa trên số dư hay trạng thái mutable.

## 6. Cấp lock rank cho object trong cùng JVM

Khi không có domain ID, có thể cấp một thứ hạng duy nhất khi tạo resource. Ví dụ dùng `AtomicLong`:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;

final class LockResource {
    private static final AtomicLong NEXT_RANK = new AtomicLong();

    final long rank = NEXT_RANK.getAndIncrement();
    final ReentrantLock lock = new ReentrantLock();
}
```

Mỗi object nhận một rank tăng dần trong JVM. Khi cần lấy nhiều lock, sắp xếp theo rank rồi acquire theo thứ tự đó.

Lưu ý:

- Rank phải được tạo một lần và giữ nguyên.
- Không reset counter khi vẫn còn resource đang tồn tại.
- Nếu resource cần phối hợp giữa nhiều process, counter trong một JVM không tạo thứ tự toàn cục giữa các process.
- Với hệ thống phân tán, lock trong JVM không thay thế cơ chế khóa/transaction ở tầng lưu trữ hoặc distributed coordination.

### 6.1. Cùng một lock xuất hiện nhiều lần

Một danh sách resource có thể chứa cùng một object hai lần do alias. Trước khi acquire nhiều lock theo danh sách, cần loại bỏ duplicate theo identity hoặc xử lý riêng trường hợp hai tham chiếu cùng trỏ tới một resource.

`ReentrantLock` cho phép cùng thread acquire lại lock, nhưng việc acquire lặp không cần thiết làm hold count tăng và yêu cầu số lần unlock tương ứng. Với monitor, nested `synchronized` trên cùng object là reentrant nhưng vẫn làm code khó hiểu hơn.

Thiết kế API nên nhận tập resource đã được chuẩn hóa, không để caller vô tình truyền duplicate.

## 7. Áp dụng lock ordering cho synchronized

Quy tắc thứ tự khóa không chỉ dành cho `ReentrantLock`. Monitor của `synchronized` cũng có thể deadlock khi acquire ngược thứ tự.

Ví dụ:

```java
final class Resource {
    final long id;
}

void update(Resource first, Resource second) {
    Resource low = first.id < second.id ? first : second;
    Resource high = first.id < second.id ? second : first;

    synchronized (low) {
        synchronized (high) {
            updateBoth(first, second);
        }
    }
}
```

Mọi method cần cả hai monitor phải dùng cùng cách sắp thứ tự. Nếu một method khác vẫn lấy `second` rồi `first`, quy tắc toàn cục đã bị phá.

### 7.1. Không trộn thứ tự monitor và explicit lock tùy tiện

Một ứng dụng có thể dùng cả `synchronized` lẫn `ReentrantLock`. Nếu một đường code giữ monitor A rồi lấy explicit lock B, trong khi đường khác giữ B rồi vào monitor A, deadlock vẫn có thể xảy ra.

Hãy đưa mọi loại lock tham gia cùng một quan hệ phụ thuộc vào một hierarchy thống nhất. Ghi rõ ranh giới và tránh gọi code bên ngoài khi đang giữ lock.

## 8. Method gọi lồng nhau có thể phá thứ tự khóa

Deadlock thường không nằm trong một đoạn code có hai dòng acquire rõ ràng. Nó có thể xuất hiện qua chuỗi method:

```java
void updateOrder() {
    orderLock.lock();
    try {
        inventoryService.reserve(); // Có thể lấy inventoryLock.
    } finally {
        orderLock.unlock();
    }
}

void updateInventory() {
    inventoryLock.lock();
    try {
        orderService.recalculate(); // Có thể lấy orderLock.
    } finally {
        inventoryLock.unlock();
    }
}
```

Một thread đi theo `orderLock → inventoryLock`; thread khác đi theo `inventoryLock → orderLock`. Dù mỗi method riêng lẻ có `try-finally`, chu trình chờ vẫn tồn tại.

Cách xử lý:

- Xác định lock nào được phép acquire trong từng tầng.
- Đưa thứ tự khóa vào contract của service nội bộ.
- Tránh gọi callback/listener hoặc method không kiểm soát khi đang giữ lock.
- Nếu phải gọi method khác, biết rõ method đó có thể acquire những lock nào.
- Cân nhắc lấy đủ lock ở tầng điều phối rồi gọi hàm nội bộ không acquire thêm lock.

Một nguyên tắc hữu ích là **không gọi code tùy ý khi đang giữ lock**. Callback, plugin, listener và method override có thể lấy lock khác mà caller không biết.

## 9. Giữ critical section ngắn và tránh chờ tài nguyên ngoài

Lock ordering ngăn chu trình giữa các lock có thứ tự, nhưng không làm mọi kiểu chờ trở nên an toàn. Một thread có thể giữ lock trong lúc chờ một tài nguyên không phải lock:

- `Future.get()` hoặc `CompletableFuture.join()`.
- Network/database I/O.
- `BlockingQueue.take()`.
- Semaphore permit.
- `Condition.await()`.
- Callback hoặc response từ service khác.

Nếu task cần giải phóng tài nguyên đó cũng cần lock đang bị giữ, hệ thống có thể ngừng tiến triển.

Ví dụ không nên làm:

```java
lock.lock();
try {
    Future<Result> future = executor.submit(this::loadResult);
    Result result = future.get(); // Có thể chặn trong khi vẫn giữ lock.
    apply(result);
} finally {
    lock.unlock();
}
```

Một hướng tốt hơn là thực hiện phần I/O hoặc tính toán ngoài critical section, sau đó lấy lock ngắn để kiểm tra trạng thái và cập nhật:

```java
Result result = loadResultFromRemoteService();

lock.lock();
try {
    applyIfStillCurrent(result);
} finally {
    lock.unlock();
}
```

Cách tách này chỉ đúng nếu dữ liệu có thể được đọc bên ngoài lock và có bước kiểm tra lại tính hợp lệ trước khi commit. Nếu cần snapshot nhất quán, hãy tạo snapshot dưới lock rồi xử lý bên ngoài; khi cập nhật lại, kiểm tra version hoặc điều kiện cạnh tranh.

## 10. Condition và thứ tự khóa

`Condition` gắn với một `Lock`. Khi thread gọi `await()`, lock liên kết được nhả trong lúc chờ và được acquire lại trước khi phương thức trả về bình thường hoặc ném `InterruptedException`.

Ví dụ:

```java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    consume();
} finally {
    lock.unlock();
}
```

Cần lưu ý:

- `await()` chỉ nhả lock mà Condition gắn vào.
- Nếu thread đang giữ lock khác, các lock khác vẫn được giữ trong lúc chờ.
- Thread thức dậy phải acquire lại lock liên kết trước khi tiếp tục.
- Luôn kiểm tra điều kiện trong vòng `while`, không dùng `if` đơn lẻ.

Vì vậy, không nên giữ một lock rank cao rồi gọi `await()` trên condition thuộc lock rank thấp nếu thread khác cần lock cao để làm điều kiện trở thành true. Hãy xác định lock nào cần được nhả để producer/consumer của condition có thể tiến triển.

`Condition.await()` không phải giải pháp tự động cho mọi deadlock; nó chỉ nhả lock liên kết theo hợp đồng API.

## 11. Khi không thể áp dụng thứ tự toàn cục

Có trường hợp tập lock được xác định động hoặc thứ tự domain không thể chuẩn hóa. Khi đó có thể dùng timed `tryLock()` như một phương án bổ sung:

1. Thử lấy lock thứ nhất trong thời hạn còn lại.
2. Thử lấy lock tiếp theo trong phần thời gian còn lại.
3. Nếu một bước thất bại, nhả tất cả lock đã lấy.
4. Chờ backoff có giới hạn rồi thử lại hoặc trả lỗi.
5. Chỉ thực hiện side effect sau khi đã acquire đủ lock.

Ví dụ:

```java
boolean updateBoth(
        ReentrantLock first,
        ReentrantLock second,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    long deadline = System.nanoTime() + unit.toNanos(timeout);
    boolean firstLocked = false;
    boolean secondLocked = false;

    try {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !first.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        firstLocked = true;

        remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !second.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        secondLocked = true;

        updateState();
        return true;
    } finally {
        if (secondLocked) {
            second.unlock();
        }
        if (firstLocked) {
            first.unlock();
        }
    }
}
```

Ví dụ này minh họa một deadline tổng và nhả lock đã acquire nếu bước tiếp theo thất bại. Nó không tự ngăn livelock: hai thread có thể liên tục lấy lock đầu, thất bại ở lock sau, nhả ra rồi thử lại cùng nhịp.

Nếu dùng retry, thêm backoff/jitter và giới hạn số lần thử. Khi có thể, lock ordering vẫn dễ chứng minh và vận hành hơn.

### 11.1. Không thực hiện side effect trước khi lấy đủ lock

Nếu đã cập nhật một phần trạng thái rồi mới thử lock tiếp theo, thất bại ở bước sau sẽ để lại trạng thái dở dang khi nhả lock. Hãy acquire đủ tập lock trước khi bắt đầu thay đổi invariant chung, hoặc có transaction/rollback rõ ràng.

### 11.2. Timeout không phải cơ chế phục hồi dữ liệu

`tryLock(timeout, unit)` chỉ giới hạn thời gian chờ acquire. Nó không rollback thay đổi, không tự retry nghiệp vụ và không đảm bảo thread đang giữ lock sẽ hoàn tất. Phần phục hồi thuộc trách nhiệm của ứng dụng.

## 12. Lock ordering trong cấu trúc nhiều tài nguyên

Một hệ thống có thể cần khóa nhiều loại tài nguyên. Hãy xây một hierarchy có ý nghĩa nghiệp vụ:

```text
10 - Tenant metadata
20 - Customer
30 - Account
40 - Ledger entry
50 - Audit state
```

Nếu một giao dịch cần Account và Ledger entry, nó lấy Account trước Ledger. Nếu một giao dịch khác cần Customer và Account, nó lấy Customer trước Account.

Không được có đường code giữ Ledger rồi gọi service lấy Customer. Nếu cần đi từ tầng thấp lên tầng cao, hãy nhả lock hiện tại trước hoặc thiết kế lại ranh giới nghiệp vụ.

### 12.1. Hierarchy theo loại lock và theo từng object

Có thể có hai cấp:

- **Cấp loại tài nguyên:** Customer trước Account, Account trước Ledger.
- **Cấp object cùng loại:** trong nhóm Account, khóa theo account ID tăng dần.

Khi một thao tác cần nhiều object cùng loại, sắp theo ID bất biến. Khi cần nhiều loại, sắp theo rank loại trước rồi theo ID object.

Điều này tạo một thứ tự toàn phần có thể áp dụng nhất quán.

### 12.2. Cẩn thận với lock ẩn bên trong thư viện

Một thư viện hoặc framework có thể dùng lock nội bộ. Khi gọi API của nó trong critical section, ứng dụng có thể vô tình tạo thứ tự khóa giữa lock riêng và lock thư viện.

Không phải lúc nào cũng biết lock nội bộ; vì vậy, tránh gọi code ngoài hoặc callback trong khi giữ lock. Đọc contract thread-safety của API và dùng ranh giới đồng bộ rõ ràng.

## 13. Chẩn đoán deadlock trong Java

### 13.1. Thread dump

Thread dump giúp thấy thread nào đang giữ hoặc chờ monitor/ownable synchronizer. Khi nghi deadlock:

- Lấy thread dump trong lúc ứng dụng không tiến triển.
- Tìm phần JVM báo Java-level deadlock nếu có.
- Xem stack trace của từng thread bị kẹt.
- Xác định lock identity, owner thread và chuỗi chờ.
- Đối chiếu với lock hierarchy và đường gọi method.

Một thread ở trạng thái `BLOCKED` hoặc `WAITING` không tự chứng minh deadlock. Worker có thể đang chờ bình thường; cần tìm chu trình hoặc xác định không còn đường tiến triển.

### 13.2. ThreadMXBean

Có thể kiểm tra deadlock bằng API quản lý JVM:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

ThreadMXBean threadMXBean =
        ManagementFactory.getThreadMXBean();

long[] deadlockedIds = threadMXBean.findDeadlockedThreads();

if (deadlockedIds != null) {
    System.err.println(
            "Deadlocked thread IDs: "
            + Arrays.toString(deadlockedIds));
}
```

`findDeadlockedThreads()` có thể phát hiện chu trình liên quan monitor và ownable synchronizer. Đây là công cụ chẩn đoán; nó không tự sửa deadlock hoặc đảm bảo mọi kiểu chờ tài nguyên ngoài JVM đều được phát hiện.

### 13.3. Logging và metrics

Nên ghi nhận:

- Thời gian chờ acquire lock.
- Thời gian giữ lock.
- Số lần timed acquire thất bại.
- Thread name và operation/correlation ID.
- Lock rank hoặc resource ID khi cần điều tra.
- Số lượng request đang chờ một nhóm tài nguyên.

Không log dữ liệu nhạy cảm trong lock/resource identifier. Tránh ghi log quá dày ngay trong vòng retry vì chính logging có thể làm tăng contention.

## 14. Kiểm thử quy tắc thứ tự khóa

Một test concurrency không thể chứng minh tuyệt đối mọi lịch chạy đều an toàn, nhưng có thể giúp phát hiện vi phạm.

Các hướng kiểm thử:

1. Tạo hai thread thực hiện thao tác trên cùng hai resource theo chiều ngược nhau.
2. Lặp nhiều lần với barrier/latch để tăng khả năng hai thread cạnh tranh cùng lúc.
3. Đặt timeout cho test để phát hiện thao tác không hoàn tất.
4. Khi timeout, lấy thread dump hoặc gọi `ThreadMXBean` để xác định trạng thái.
5. Kiểm tra tất cả method dùng chung resource đều gọi helper acquire theo cùng thứ tự.
6. Kiểm tra exception ở giữa critical section vẫn nhả đủ lock.
7. Kiểm tra interrupt và timeout khi acquire nhiều lock.

Ví dụ test ý tưởng nên gọi `transfer(A, B)` và `transfer(B, A)` đồng thời. Cả hai phải dùng cùng quy tắc sắp xếp theo ID; kết quả là không có chu trình chờ khóa do cặp account đó.

Không dựa vào `Thread.sleep()` để đồng bộ test. Dùng `CountDownLatch`, `CyclicBarrier` hoặc `Phaser` để điều khiển thời điểm các thread bắt đầu cạnh tranh.

## 15. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Mỗi method tự chọn thứ tự lock | Các method khác nhau có thể acquire ngược chiều | Định nghĩa lock hierarchy toàn cục |
| Khóa theo thứ tự tham số đầu vào | Giao dịch ngược chiều có thể deadlock | Sắp theo ID/rank bất biến |
| Dùng mutable field làm rank | Thứ tự có thể đổi giữa các lần gọi | Dùng immutable unique key |
| Chỉ dùng `identityHashCode` mà không xử lý trùng | Không tạo thứ tự duy nhất | Cấp rank duy nhất hoặc tie-break an toàn |
| Dùng `try-finally` rồi nghĩ deadlock đã được xử lý | finally không chạy khi thread còn mắc ở acquire | Ngăn circular wait bằng thứ tự khóa |
| Gọi callback/service ngoài khi đang giữ lock | Code ngoài có thể acquire lock khác theo thứ tự ngược | Thu hẹp critical section và tránh callback dưới lock |
| Giữ lock khi chờ I/O hoặc Future | Tài nguyên bị giữ trong lúc chờ, tạo chu trình phụ thuộc | Thực hiện chờ ngoài lock khi semantics cho phép |
| Dùng Condition nhưng vẫn giữ lock khác | Thread báo điều kiện có thể cần lock đang bị giữ | Chỉ giữ lock cần thiết và xem xét thứ tự acquire |
| Timeout rồi retry đồng bộ vô hạn | Có thể tạo livelock và tải CPU cao | Backoff/jitter, giới hạn retry hoặc trả lỗi |
| Thực hiện side effect trước khi acquire đủ lock | Trạng thái dở dang nếu bước sau thất bại | Acquire đủ lock trước khi thay đổi invariant |
| Chỉ kiểm thử một chiều giao dịch | Bỏ sót đường acquire ngược chiều | Test đồng thời cả hai chiều và review mọi caller |
| Nghĩ lock ordering giải quyết lock phân tán | Lock JVM không phối hợp giữa process | Dùng transaction/coordination ở tầng phù hợp |

## 16. Bài tập tự đánh giá

### Bài 1. Hai lock, hai thứ tự

Thread A lấy lock X rồi Y. Thread B lấy Y rồi X. Điều kiện nào tạo deadlock và cách phòng tránh trực tiếp là gì?

**Đáp án:** Nếu mỗi thread lấy lock đầu rồi chờ lock còn lại, circular wait hình thành. Gán thứ tự toàn cục, ví dụ X trước Y, và yêu cầu cả hai thread acquire theo cùng thứ tự.

### Bài 2. Release trong finally

Code đã lấy lock A rồi chờ lock B vô hạn. `finally` có giúp giải phóng A không?

**Đáp án:** Không trong lúc thread vẫn mắc ở lời gọi acquire B. finally chỉ chạy khi stack tiếp tục unwind hoặc method thoát. Phải ngăn deadlock bằng thứ tự khóa hoặc chiến lược chờ có giới hạn.

### Bài 3. Giao dịch ngược chiều

Hai giao dịch chuyển A → B và B → A. Vì sao khóa theo account ID giải quyết circular wait?

**Đáp án:** Cả hai giao dịch đều lấy account có ID nhỏ hơn trước, rồi account có ID lớn hơn. Không có thread nào giữ lock lớn hơn trong khi chờ lock nhỏ hơn, nên chu trình giảm dần không thể hình thành.

### Bài 4. ID trùng

Hai object khác nhau có cùng lock rank. Có thể khẳng định thứ tự acquire đã được xác định không?

**Đáp án:** Không nếu không có tie-break duy nhất. Rank phải duy nhất trong phạm vi các lock có thể được lấy cùng nhau, hoặc có một tie-break ổn định được mọi thread dùng giống nhau.

### Bài 5. Lock và callback

Một method giữ lock A rồi gọi listener. Listener có thể lấy lock B; một đường khác giữ B rồi gọi listener cần A. Rủi ro là gì?

**Đáp án:** Có thể tạo chu trình A → B và B → A. Tránh gọi callback tùy ý trong critical section hoặc định nghĩa contract thứ tự khóa cho callback.

### Bài 6. Condition.await()

Thread giữ lock A và lock B, sau đó gọi `condition.await()` trên Condition gắn với A. Lock nào được nhả?

**Đáp án:** Chỉ lock A được nhả trong lúc chờ. Lock B vẫn được giữ. Nếu thread cần điều kiện đánh thức đang giữ B, có thể vẫn tạo deadlock.

### Bài 7. tryLock không có backoff

Hai thread liên tục thử lấy A rồi B; nếu không lấy được B thì nhả A và thử lại ngay. Deadlock đã được loại bỏ chưa?

**Đáp án:** Có thể tránh chờ khóa vô hạn trong một lần thử, nhưng hai thread có thể liên tục tranh chấp mà không tiến triển (livelock). Cần backoff/jitter, giới hạn retry hoặc một thứ tự khóa thống nhất.

### Bài 8. Deadlock qua nhiều loại tài nguyên

Service giữ account lock rồi chờ database connection; một thread khác giữ connection rồi gọi service cần account lock. Vì sao lock hierarchy đơn thuần có thể chưa đủ?

**Đáp án:** Chu trình bao gồm cả tài nguyên ngoài lock JVM. Phải đưa dependency tài nguyên vào phân tích, tránh giữ lock khi chờ connection/I/O và xác định thứ tự hoặc giới hạn tài nguyên thống nhất.

## 17. Checklist áp dụng trong production

1. Liệt kê mọi lock và tài nguyên có thể được giữ đồng thời.
2. Gán rank hoặc immutable unique key cho các lock có thể kết hợp.
3. Xác định thứ tự toàn cục giữa các loại tài nguyên và giữa các object cùng loại.
4. Đảm bảo mọi method, callback và service lồng nhau tuân thủ cùng thứ tự.
5. Acquire theo thứ tự tăng dần và release theo thứ tự ngược.
6. Không dựa vào tham số đầu vào hoặc mutable state để quyết định thứ tự.
7. Xử lý duplicate reference trước khi acquire một tập lock động.
8. Thu hẹp critical section và tránh gọi code bên ngoài khi đang giữ lock.
9. Không giữ lock trong lúc chờ I/O, Future, queue hoặc tài nguyên downstream nếu có thể tách.
10. Với Condition, nhớ await chỉ nhả lock liên kết, không nhả mọi lock thread đang giữ.
11. Nếu dùng timed tryLock, tính deadline chung và nhả tất cả lock đã lấy khi thất bại.
12. Retry phải có backoff/jitter và giới hạn để tránh livelock.
13. Acquire đủ lock trước khi thay đổi invariant chung.
14. Theo dõi lock wait/hold time và dùng thread dump/ThreadMXBean khi có dấu hiệu kẹt.
15. Kiểm thử các đường gọi ngược chiều, exception, timeout và interruption.

## 18. Tài liệu tham khảo

- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng acquire/release và memory synchronization của Lock.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock có ownership theo thread, reentrancy, fairness và timed acquisition.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, interruption và việc reacquire lock.
- [Java SE 25 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): phát hiện deadlock liên quan monitor và ownable synchronizer.
- [Java SE 25 API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): cấp rank tăng dần trong một JVM.
- [Java Language Specification `17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): ngữ nghĩa monitor, wait và đồng bộ bộ nhớ.

**Ghi nhớ:** Deadlock do nhiều lock thường xuất hiện khi các thread acquire cùng tài nguyên theo thứ tự ngược nhau. Hãy định nghĩa một lock hierarchy dựa trên ID/rank bất biến, yêu cầu mọi đường code tuân thủ thứ tự tăng dần và release theo thứ tự ngược. Đồng thời tránh gọi code ngoài hoặc chờ I/O/Future khi đang giữ lock; lock ordering chỉ có tác dụng khi bao phủ toàn bộ quan hệ phụ thuộc của hệ thống.
