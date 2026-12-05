# Thứ tự lấy nhiều lock và phòng tránh deadlock

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi nhiều thread cùng truy cập tài nguyên dùng chung, lock giúp bảo vệ trạng thái và duy trì tính nhất quán. Nhưng nếu các thread lấy nhiều lock theo thứ tự khác nhau, chúng có thể chờ lẫn nhau vô thời hạn. Hiện tượng đó gọi là **deadlock**.

Một nguyên tắc phòng tránh quan trọng là **quy định một thứ tự toàn cục khi lấy nhiều lock**. Mọi code path phải tuân thủ cùng thứ tự, bất kể thread đang xử lý nghiệp vụ nào. Khi tất cả thread chỉ lấy lock theo một thứ tự nhất quán, chu trình chờ lock không thể hình thành trong phạm vi các lock tuân thủ quy tắc đó. Bài học này giải thích cách thiết kế thứ tự lock, xử lý lock động, giới hạn thời gian chờ và điều tra deadlock trong ứng dụng Java cũng như ở tầng database.

## 1. Lock và critical section

**Lock** là cơ chế đồng bộ để giới hạn quyền truy cập đồng thời vào một vùng trạng thái hoặc tài nguyên dùng chung. Thread cần sở hữu lock trước khi vào critical section; sau khi hoàn tất, thread phải nhả lock để thread khác tiếp tục.

Java có một số cơ chế phổ biến:

- `synchronized`: dùng intrinsic monitor gắn với object hoặc class.
- `ReentrantLock`: lock tường minh có các API như `tryLock`, interruptible acquisition và `Condition`.
- `ReentrantReadWriteLock`: tách read lock và write lock.
- `StampedLock`: hỗ trợ read/write lock và optimistic read với semantics riêng.
- Lock ở tầng database: row lock, table lock, advisory lock hoặc lock do transaction/database engine quản lý.

Lock bảo vệ một invariant, ví dụ hai tài khoản không thể bị trừ tiền đồng thời theo cách làm mất số dư, hoặc một cache map không bị cập nhật dở dang. Phạm vi critical section nên ngắn và chỉ chứa thao tác cần được bảo vệ.

### Reentrant lock

Một số lock trong Java là reentrant: thread đang giữ lock có thể lấy lại cùng lock mà không tự chặn chính nó. `synchronized` và `ReentrantLock` đều có tính reentrant. Reentrancy tránh một số deadlock do gọi lồng nhau trên cùng lock, nhưng không ngăn deadlock giữa hai hoặc nhiều lock khác nhau.

Ví dụ, thread A giữ lock X rồi chờ Y; thread B giữ Y rồi chờ X. Việc X và Y đều reentrant không giúp vì mỗi thread đang chờ một lock mà thread kia giữ.

## 2. Deadlock là gì?

**Deadlock** xảy ra khi một nhóm thread bị kẹt trong trạng thái chờ vòng tròn: mỗi thread đang giữ ít nhất một tài nguyên và chờ tài nguyên do thread khác trong nhóm giữ. Không thread nào có thể tiến triển để nhả tài nguyên đang giữ.

Ví dụ hai lock:

```text
Thread A                         Thread B
--------                         --------
giữ Lock X                       giữ Lock Y
chờ Lock Y                       chờ Lock X
       \\                         //
        không thread nào tiếp tục
```

Thread A không thể lấy Y cho đến khi B nhả Y. Thread B không thể lấy X cho đến khi A nhả X. Vì mỗi thread chỉ nhả lock sau khi hoàn tất phần việc đang bị chặn, cả hai có thể chờ mãi.

### Ví dụ code gây deadlock

```java
final class SharedState {
    private final Object lockA = new Object();
    private final Object lockB = new Object();

    void updateAThenB() {
        synchronized (lockA) {
            pauseBriefly();
            synchronized (lockB) {
                update();
            }
        }
    }

    void updateBThenA() {
        synchronized (lockB) {
            pauseBriefly();
            synchronized (lockA) {
                update();
            }
        }
    }
}
```

Nếu hai method chạy đồng thời, một thread có thể giữ `lockA` trong khi thread kia giữ `lockB`. Khi mỗi thread đi vào lock thứ hai, chúng tạo thành vòng chờ. `pauseBriefly()` chỉ giúp minh họa xác suất xảy ra; deadlock không cần sleep, nó có thể xảy ra do lịch chạy tự nhiên.

Trong snippet trên, `pauseBriefly()` và `update()` là các hàm nghiệp vụ giả lập, được lược bỏ phần triển khai để tập trung vào thứ tự lấy monitor.

### Phân biệt deadlock, contention, starvation và livelock

- **Contention:** nhiều thread cùng cần một lock; một số phải chờ, nhưng thread đang giữ lock vẫn hoàn tất và hệ thống tiếp tục tiến triển.
- **Starvation:** một thread liên tục không được cấp CPU hoặc lock trong khi các thread khác vẫn tiến triển; có thể do fairness, ưu tiên hoặc tải không cân bằng.
- **Livelock:** các thread vẫn hoạt động và liên tục nhường/đổi trạng thái hoặc retry, nhưng không hoàn thành công việc hữu ích.
- **Deadlock:** các thread tạo thành chu trình chờ tài nguyên và không thread nào trong chu trình có thể tiến triển để giải phóng tài nguyên.

Một lock wait dài chưa đủ để kết luận deadlock. Cần xác định có chu trình sở hữu/chờ hay chỉ là contention, starvation hoặc task bị block ở dependency.

## 3. Bốn điều kiện Coffman

Deadlock cổ điển có thể xảy ra khi đồng thời có bốn điều kiện:

1. **Mutual exclusion:** tài nguyên chỉ một thread được sở hữu tại một thời điểm.
2. **Hold and wait:** thread giữ một tài nguyên trong khi chờ tài nguyên khác.
3. **No preemption:** hệ thống không cưỡng bức thu hồi lock từ thread đang sở hữu theo cách an toàn.
4. **Circular wait:** tồn tại chu trình thread chờ tài nguyên do thread kế tiếp giữ.

Phòng tránh deadlock là phá vỡ ít nhất một điều kiện. Trong ứng dụng, mutual exclusion thường cần để bảo vệ invariant; cưỡng bức lấy lock từ thread khác thường không an toàn. Vì vậy, hai hướng thiết kế thực tế là tránh hold-and-wait bằng cách lấy đủ lock theo quy tắc hoặc tránh circular wait bằng một thứ tự lock toàn cục.

### Wait-for graph

Có thể mô hình hóa deadlock bằng đồ thị chờ:

- Node là thread hoặc transaction.
- Cạnh `A → B` biểu thị A đang chờ tài nguyên mà B giữ.
- Một chu trình có hướng trong đồ thị là dấu hiệu deadlock khi các cạnh tương ứng là wait không thể tự giải phóng.

Trong ví dụ trên có chu trình `Thread A → Thread B → Thread A`. Hệ thống phát hiện deadlock thường tìm chu trình trong wait-for graph hoặc lock ownership graph.

## 4. Thứ tự lock toàn cục

**Global lock ordering** là quy tắc gán thứ tự nhất quán cho mọi lock có thể được lấy lồng nhau. Thread chỉ được lấy lock có thứ hạng cao hơn lock đang giữ; khi cần nhiều lock, luôn lấy theo thứ tự tăng dần và nhả theo thứ tự ngược lại.

Ví dụ quy ước:

```text
Lock rank 10: cấu hình ứng dụng
Lock rank 20: cache
Lock rank 30: tài khoản
Lock rank 40: audit state

Thứ tự lấy: 10 -> 20 -> 30 -> 40
Thứ tự nhả: 40 -> 30 -> 20 -> 10
```

Nếu mọi code path tuân thủ thứ tự này, không thread nào đang giữ rank cao lại chờ rank thấp. Một chu trình chờ sẽ buộc các rank tăng nghiêm ngặt rồi quay về rank ban đầu, điều không thể xảy ra. Đây là cơ sở vì sao thứ tự toàn cục loại bỏ circular wait giữa các lock thuộc cùng hệ thứ tự.

### Thứ tự phải ổn định và duy nhất

Không nên quyết định thứ tự dựa trên:

- Giá trị có thể thay đổi trong lúc thread chạy.
- Thứ tự phần tử trong `HashMap` hoặc collection không bảo đảm thứ tự.
- Thứ tự request đến server.
- Tên hiển thị có thể trùng hoặc thay đổi.
- Identity hash code nếu không xử lý trường hợp trùng.

Hãy dùng một rank bất biến, duy nhất trong phạm vi lock domain, ví dụ ID tài khoản duy nhất hoặc thứ tự cố định của loại tài nguyên. Nếu nhiều loại lock có ID riêng, dùng khóa thứ tự tổng hợp như `(lockTypeRank, resourceId)`.

### Thứ tự lock là hợp đồng kiến trúc

Quy tắc phải áp dụng cho mọi đường code, không chỉ method đang được sửa. Nếu một method lấy `cacheLock` rồi `accountLock`, nhưng method khác lấy `accountLock` rồi gọi callback có thể lấy `cacheLock`, quy tắc đã bị phá vỡ dù mỗi method riêng lẻ có vẻ hợp lý.

Nên ghi rõ lock rank trong tài liệu/code, đóng gói thao tác nhiều lock vào một API dùng chung và review mọi call path có nested locking. Khi thêm loại lock mới, phải xác định rank trước khi code bắt đầu sử dụng nó.

## 5. Ví dụ: chuyển tiền giữa hai tài khoản

Giả sử mỗi tài khoản có một lock để bảo vệ số dư. Chuyển tiền cần khóa cả tài khoản nguồn và đích để không có giao dịch khác quan sát trạng thái cập nhật dở dang.

Nếu một giao dịch A chuyển từ tài khoản 1 sang 2, trong khi giao dịch B chuyển từ 2 sang 1, cách khóa theo thứ tự tham số có thể tạo deadlock:

```text
Transfer A: lock(account 1) -> lock(account 2)
Transfer B: lock(account 2) -> lock(account 1)
```

Giải pháp là luôn khóa tài khoản có ID nhỏ hơn trước, không phụ thuộc tài khoản nào là nguồn hay đích.

```java
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    final long lockOrderId; // ID duy nhất, bất biến
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long lockOrderId, long openingBalance) {
        this.lockOrderId = lockOrderId;
        this.balance = openingBalance;
    }
}

final class TransferService {
    void transfer(Account source, Account destination, long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (source == destination) {
            return;
        }

        Account first = source.lockOrderId < destination.lockOrderId
            ? source : destination;
        Account second = first == source ? destination : source;

        first.lock.lock();
        second.lock.lock();
        try {
            if (source.balance < amount) {
                throw new IllegalStateException("insufficient balance");
            }
            source.balance -= amount;
            destination.balance += amount;
        } finally {
            second.lock.unlock();
            first.lock.unlock();
        }
    }
}
```

Ví dụ giả định `lockOrderId` duy nhất và bất biến trên toàn bộ các account có thể được khóa cùng nhau; mọi thao tác đọc/ghi `balance` đều tuân thủ cùng lock. Nếu ID có thể trùng, cần một rank duy nhất khác hoặc khóa thứ tự tổng hợp. Không dùng ID do người dùng tùy ý sửa làm thứ tự nếu nó có thể thay đổi sau khi account được tạo.

Vì cả hai transfer đều lấy account theo ID tăng dần, giao dịch từ 1 sang 2 và từ 2 sang 1 đều lấy lock 1 trước lock 2. Một giao dịch có thể phải chờ, nhưng không hình thành chu trình giữ/chờ hai lock.

## 6. Lấy nhiều lock từ một tập tài nguyên động

Trong thực tế, một task có thể cần khóa nhiều tài nguyên được chọn lúc runtime, ví dụ cập nhật một nhóm tài khoản hoặc nhiều shard cache. Không nên khóa theo thứ tự collection đầu vào vì hai request có thể chứa cùng tài nguyên nhưng thứ tự khác nhau.

Quy trình an toàn:

1. Loại bỏ tài nguyên trùng lặp theo identity/ID ổn định.
2. Tạo danh sách lock kèm rank bất biến.
3. Sắp xếp tăng dần theo rank.
4. Acquire lần lượt theo danh sách đã sắp xếp.
5. Nếu acquire thất bại hoặc bị interrupt, release tất cả lock đã acquire theo thứ tự ngược.
6. Chạy critical section khi đã có đủ lock.
7. Release toàn bộ lock theo thứ tự ngược trong `finally`.

Thứ tự nhả ngược không phải điều kiện duy nhất để tránh deadlock, nhưng giúp code có cấu trúc stack-like, dễ review và phù hợp với quy tắc nesting thông thường.

### Tránh khóa trùng cùng một lock

Nếu danh sách đầu vào có cùng một tài nguyên hai lần, code có thể acquire cùng lock hai lần. Với lock reentrant, điều này có thể làm tăng hold count và yêu cầu unlock đúng số lần; với lock không reentrant, nó có thể tự deadlock. Hãy deduplicate trước khi acquire và xác định rõ identity của resource.

## 7. Nhiều loại lock: thiết lập hierarchy

Ứng dụng thường có nhiều lock thuộc các lớp khác nhau: lock cấu hình, lock cache, lock entity, lock session và lock quản lý resource. Có thể thiết lập hierarchy theo loại:

| Rank | Nhóm lock | Quy tắc |
|---:|---|---|
| 10 | Lifecycle/configuration | Có thể lấy trước các lock nghiệp vụ |
| 20 | Registry/cache metadata | Chỉ lấy sau rank 10 |
| 30 | Entity/resource state | Chỉ lấy sau rank 10–20 |
| 40 | Local statistics/audit state | Chỉ lấy sau các lock nghiệp vụ thấp hơn |

Đây chỉ là ví dụ. Thứ tự thực tế phải dựa trên dependency giữa các component. Không nên khóa audit/logging cuối cùng nếu code audit có thể gọi ngược lại component nghiệp vụ đang giữ lock. Một lock rank thấp hơn không được lấy từ callback chạy bên trong lock rank cao hơn.

### Tránh lock order bị ẩn trong callback

Một method giữ lock rồi gọi callback, listener hoặc overridable method. Callback có thể lấy thêm lock mà caller không biết. Khi review, phải xem call graph có thể chạy trong critical section, kể cả code framework hoặc plugin.

Các lựa chọn tốt hơn:

- Chụp snapshot trạng thái dưới lock rồi nhả lock trước khi gọi callback.
- Ghi event vào queue rồi xử lý sau critical section.
- Định nghĩa rõ lock contract cho callback và cấm callback lấy lock ngược thứ tự.
- Dùng immutable state hoặc message passing để giảm nhu cầu nested locking.

## 8. Release lock đúng cách

Với `ReentrantLock`, mọi lần acquire thành công phải có một lần unlock tương ứng. Đặt `unlock()` trong `finally` để đảm bảo cleanup khi method return hoặc ném exception.

```java
lock.lock();
try {
    updateSharedState();
    validateInvariant();
} finally {
    lock.unlock();
}
```

Không gọi `unlock()` nếu thread hiện tại chưa acquire lock; thao tác đó sẽ ném `IllegalMonitorStateException`. Nếu acquire nhiều lock, cần theo dõi chính xác lock nào đã được acquire thành công trước khi release.

Với `synchronized`, JVM tự nhả monitor khi thoát block/method, kể cả khi exception xảy ra. Tuy vậy, nested synchronized block vẫn có thể deadlock nếu thứ tự khác nhau giữa các code path.

### Không giữ lock qua thời gian không xác định

Critical section không nên bao gồm:

- HTTP/database call có latency biến động.
- Chờ `Future.get()`, `join()` hoặc task khác có thể cần cùng lock.
- Sleep, chờ người dùng hoặc chờ input ngoài.
- Ghi file/network lớn hoặc flush buffer lâu.
- Callback/plugin code không kiểm soát.
- Chờ một semaphore/connection pool nếu đường code khác có thể giữ resource đó rồi cần lock hiện tại.

Nếu phải thực hiện I/O, hãy copy dữ liệu cần thiết dưới lock, nhả lock rồi thực hiện I/O; sau đó reacquire và xác minh trạng thái/version trước khi commit kết quả nếu cần.

## 9. Dùng tryLock và timeout

`ReentrantLock.tryLock()` cho phép thử lấy lock mà không chờ vô hạn. `tryLock(timeout, unit)` chờ trong một khoảng thời gian hữu hạn và có thể ném `InterruptedException`.

Timeout hữu ích khi:

- Muốn request trả lỗi overload/conflict thay vì chờ vô hạn.
- Cần giới hạn thời gian giữ thread trong trạng thái BLOCKED/WAITING.
- Có chiến lược rollback/retry khi không lấy đủ lock.
- Cần phân biệt contention kéo dài với deadlock thực sự.

Timeout không tự chứng minh deadlock và không thay thế lock ordering. Một thread có thể timeout do contention bình thường; ngược lại, timeout quá dài vẫn có thể làm hệ thống mất tiến triển trong thời gian đáng kể.

### Acquire theo thứ tự và rollback khi timeout

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

boolean updateBoth(ReentrantLock first,
                   ReentrantLock second,
                   long timeout,
                   TimeUnit unit) throws InterruptedException {
    boolean firstHeld = false;
    boolean secondHeld = false;

    try {
        firstHeld = first.tryLock(timeout, unit);
        if (!firstHeld) {
            return false;
        }

        secondHeld = second.tryLock(timeout, unit);
        if (!secondHeld) {
            return false;
        }

        updateSharedState();
        return true;
    } finally {
        if (secondHeld) {
            second.unlock();
        }
        if (firstHeld) {
            first.unlock();
        }
    }
}
```

`updateSharedState()` là phần xử lý minh họa. Trong ứng dụng thực tế, hai lock phải là hai lock khác nhau hoặc đã được chuẩn hóa/deduplicate, và được truyền vào theo cùng global order.

Hai lock truyền vào phải được sắp xếp theo cùng global order trước khi gọi method. Ví dụ này dùng timeout riêng cho từng lần acquire nên tổng thời gian chờ có thể gần gấp đôi timeout; nếu cần deadline tổng, tính thời gian còn lại từ một deadline monotonic (`System.nanoTime()`) trước mỗi lần `tryLock`.

Nếu method bị interrupt trong lúc chờ lock thứ hai, `finally` vẫn release lock thứ nhất. Không nuốt `InterruptedException`; để caller quyết định cancel/retry hoặc khôi phục interrupt status khi bắt exception ở tầng cao hơn.

## 10. Deadline tổng cho nhiều lock

Khi lấy nhiều lock, timeout riêng cho từng lock có thể khiến tổng thời gian vượt quá ngân sách request. Dùng deadline tổng giúp giới hạn thời gian chờ toàn bộ chuỗi acquire:

```java
long deadline = System.nanoTime() + timeoutNanos;
for (ReentrantLock lock : orderedLocks) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0 || !lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
        // Release các lock đã lấy theo thứ tự ngược.
        return false;
    }
    acquired.add(lock);
}
```

Đây là pseudocode để minh họa thuật toán; code thực tế phải khai báo `acquired`, xử lý `InterruptedException`, và release trong `finally` kể cả khi `tryLock` ném exception. Deadline nên dùng `System.nanoTime()` vì đây là đồng hồ monotonic phù hợp đo khoảng thời gian, không dùng `currentTimeMillis()` có thể thay đổi theo clock hệ thống.

## 11. Read-write lock và vấn đề nâng cấp lock

`ReentrantReadWriteLock` cho phép nhiều reader cùng giữ read lock, trong khi write lock yêu cầu quyền độc quyền. Điều này có thể tăng throughput khi đọc nhiều và ghi ít.

Tuy nhiên, **không nên nâng cấp trực tiếp từ read lock lên write lock** theo cách giữ read lock rồi gọi `writeLock().lock()`. Nếu hai thread cùng giữ read lock và cùng chờ write lock, mỗi thread đều chờ reader còn lại nhả read lock; chúng tạo deadlock.

Mẫu an toàn phổ biến:

1. Acquire read lock và đọc trạng thái/version.
2. Nếu cần ghi, nhả read lock.
3. Acquire write lock.
4. Kiểm tra lại trạng thái/version vì dữ liệu có thể đã thay đổi.
5. Thực hiện cập nhật rồi nhả write lock.

`ReentrantReadWriteLock` cho phép downgrade từ write sang read bằng cách acquire read lock trước khi nhả write lock. `StampedLock` có API chuyển đổi stamp như `tryConvertToWriteLock`, nhưng không reentrant và cần xử lý trường hợp chuyển đổi thất bại; không áp dụng quy tắc của một loại lock sang loại khác một cách máy móc.

## 12. Deadlock không chỉ đến từ hai synchronized block

Chu trình chờ có thể đi qua nhiều loại tài nguyên:

- Java monitor và `ReentrantLock`.
- Database row lock hoặc transaction lock.
- Connection pool, semaphore hoặc bounded queue.
- Executor worker và task đang chờ `Future`.
- File lock, socket hoặc native mutex.
- Callback đồng bộ giữa hai component.

Ví dụ: thread A giữ application lock rồi chờ database connection; thread B giữ connection/transaction rồi gọi callback cần application lock. Đây là chu trình tài nguyên dù một cạnh không phải Java monitor.

Một deadlock rộng hơn có thể không được `ThreadMXBean.findDeadlockedThreads()` phát hiện nếu chu trình đi qua resource ngoài JVM hoặc logic chờ cấp ứng dụng. Cần kết hợp thread dump, pool metrics, database lock diagnostics và trace.

### Thread pool starvation không nhất thiết là lock deadlock

Một fixed pool có 4 worker. Cả 4 worker chạy task cha, mỗi task cha submit task con vào cùng pool rồi gọi `Future.get()`. Task con nằm trong queue vì không còn worker rảnh; task cha giữ toàn bộ worker trong khi chờ task con. Đây là thread starvation/dependency deadlock, dù không có hai mutex tạo chu trình.

Tránh chờ đồng bộ task con trên cùng executor hữu hạn khi worker có thể bị chiếm hết. Dùng composition bất đồng bộ, executor riêng có capacity phù hợp hoặc thiết kế structured concurrency để quản lý quan hệ cha-con.

## 13. Lock order ở tầng database

Deadlock cũng xảy ra giữa transaction khi chúng khóa nhiều row hoặc bảng theo thứ tự khác nhau.

Ví dụ:

```text
Transaction A                 Transaction B
-------------                 -------------
lock row account 10            lock row account 20
wait row account 20            wait row account 10
```

Quy tắc phòng tránh là mọi transaction khóa row theo một thứ tự nhất quán, ví dụ primary key tăng dần. Với thao tác cập nhật nhiều tài khoản, hãy sắp xếp ID trước khi thực hiện các lệnh khóa/cập nhật.

### Cần kiểm tra execution plan và database semantics

Không phải cứ thêm `ORDER BY` vào query là chắc chắn database sẽ lấy mọi row lock theo thứ tự mong muốn trong mọi execution plan. Cách engine thực thi, index, join và isolation level có thể ảnh hưởng thứ tự khóa. Nếu thứ tự lock là yêu cầu quan trọng, hãy dùng cách khóa tường minh phù hợp database, kiểm tra execution plan và xác minh bằng thử nghiệm concurrency.

### Retry khi database phát hiện deadlock

Nhiều database tự phát hiện deadlock và chọn một transaction làm victim để rollback. Ứng dụng có thể retry transaction thất bại nếu lỗi thuộc loại retryable, nhưng cần:

- Retry toàn bộ transaction từ đầu, không tiếp tục từ trạng thái dở dang.
- Giới hạn số lần retry và dùng backoff/jitter.
- Đảm bảo thao tác idempotent hoặc dùng idempotency key.
- Không gửi email/gọi API/ghi side effect ngoài database trước khi transaction commit nếu không có cơ chế outbox hoặc bù trừ.
- Ghi nhận deadlock rate và query/transaction liên quan.

Retry là cơ chế phục hồi khi deadlock vẫn có thể xảy ra, không thay thế việc sửa thứ tự khóa và giảm thời gian transaction.

## 14. Các cách giảm nhu cầu nested locking

Global lock ordering rất hữu ích, nhưng thiết kế tốt hơn đôi khi là không cần giữ nhiều lock cùng lúc.

- **Immutable state:** tạo snapshot mới rồi publish bằng reference/atomic update thay vì sửa nhiều object đang được chia sẻ.
- **Copy-then-validate:** copy dữ liệu dưới lock, xử lý bên ngoài lock, reacquire để kiểm tra version và commit.
- **Single-writer/actor:** một owner xử lý tuần tự message cho một resource, giảm số thread cạnh tranh lock.
- **Lock striping:** chia resource thành stripe lock có thứ tự ổn định; vẫn cần quy tắc khi một thao tác cần nhiều stripe.
- **Concurrent collection:** dùng cấu trúc dữ liệu concurrent phù hợp để giảm lock ngoài.
- **Partitioning:** phân vùng dữ liệu để một transaction/task thường chỉ cần một lock domain.
- **Short critical section:** giảm thời gian giữ lock và không thực hiện I/O trong lock.

Không thay lock bằng atomic một cách máy móc. Atomic phù hợp cho invariant nhỏ, còn cập nhật nhiều field cần tính nguyên tử tổng thể có thể vẫn cần lock hoặc cấu trúc dữ liệu chuyên biệt.

## 15. Chẩn đoán deadlock trên JVM

### Thread dump

Lấy thread dump bằng `jcmd`:

```bash
jcmd <PID> Thread.print
```

Thread dump có thể cho biết thread đang `BLOCKED`, `WAITING` hoặc `TIMED_WAITING`, lock object nào đang chờ và thread nào đang sở hữu monitor/ownable synchronizer. JVM đôi khi in phần `Found one Java-level deadlock` khi phát hiện chu trình monitor/ownable synchronizer.

Chụp nhiều thread dump cách nhau vài giây giúp phân biệt thread chỉ đang chờ lâu với thread không tiến triển. Nếu cùng các thread giữ/chờ cùng lock qua nhiều snapshot, nghi ngờ deadlock hoặc starvation.

### ThreadMXBean

Có thể dùng `ThreadMXBean` để truy vấn deadlock giữa monitor và ownable synchronizer mà JVM hỗ trợ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.findDeadlockedThreads();

if (ids != null) {
    ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
    for (ThreadInfo info : infos) {
        System.out.println(info);
    }
}
```

`findDeadlockedThreads()` có thể phát hiện deadlock liên quan object monitor và ownable synchronizer được JVM quản lý. `findMonitorDeadlockedThreads()` chỉ xét monitor. Các API này không phát hiện đầy đủ deadlock ở database, connection pool, queue hoặc giao thức chờ tùy chỉnh ngoài phạm vi JVM.

### JFR và metrics

Java Flight Recorder có thể ghi các event như monitor enter/wait, thread park và contention theo cấu hình/JDK. Kết hợp với:

- Lock acquisition wait time và hold duration.
- Số lần timeout/retry khi lấy lock.
- Thread count và trạng thái worker.
- Queue depth và executor active count.
- Connection pool active/idle/pending waiters.
- Database deadlock count và lock wait duration.
- Request latency p95/p99 và timeout rate.

Một lock có thời gian chờ cao chưa chắc deadlock; nó có thể chỉ đang contention. Deadlock thường biểu hiện không tiến triển và có chu trình chờ bền vững. Cần kiểm tra cả progress, throughput và thread ownership.

## 16. Quy trình phòng tránh và review

Khi thiết kế hoặc sửa code có nhiều lock:

1. **Liệt kê tài nguyên khóa:** monitor, explicit lock, row lock, semaphore, connection và các wait dependency.
2. **Xác định invariant:** lock nào bảo vệ trạng thái nào và critical section cần dài bao lâu.
3. **Định nghĩa rank toàn cục:** dùng thứ tự bất biến, duy nhất hoặc khóa tổng hợp.
4. **Chuẩn hóa API:** đóng gói multi-lock acquisition để caller không tự chọn thứ tự.
5. **Acquire và release có cấu trúc:** acquire tăng dần; release ngược; luôn dùng `finally`.
6. **Xử lý failure:** timeout, interrupt, exception và cancellation phải release mọi lock đã acquire.
7. **Kiểm tra call graph:** callback, logging, plugin, I/O và transaction có thể lấy lock ẩn.
8. **Rút ngắn critical section:** không chờ network/database/task khác trong lúc giữ lock nếu có thể.
9. **Load test cạnh tranh:** chạy các thao tác theo thứ tự tham số đảo ngược, cùng lúc và với nhiều tài nguyên.
10. **Quan sát production:** lock wait/hold, thread dump, deadlock detection, pool metrics và database diagnostics.

## 17. Những điểm cần ghi nhớ

- Deadlock là chu trình chờ tài nguyên; các thread trong chu trình giữ lock mà thread khác cần và không thể tự tiến triển.
- Bốn điều kiện Coffman là mutual exclusion, hold-and-wait, no preemption và circular wait.
- Thứ tự lock toàn cục phá vỡ circular wait: mọi thread lấy lock theo cùng thứ tự bất biến và nhả theo thứ tự ngược.
- Thứ tự phải áp dụng xuyên suốt mọi code path, callback và component; không dựa vào thứ tự collection hoặc giá trị có thể thay đổi.
- Khi khóa một tập resource động, deduplicate, sort theo rank rồi acquire; nếu thất bại, release các lock đã lấy.
- `tryLock`/timeout giới hạn thời gian chờ và hỗ trợ fail-fast, nhưng không thay thế lock ordering.
- Không nâng cấp trực tiếp từ read lock sang write lock khi vẫn giữ read lock trong `ReentrantReadWriteLock`; cần nhả và kiểm tra lại trạng thái.
- Giữ critical section ngắn; tránh network, database, callback hoặc chờ task khác khi đang giữ lock.
- Database transaction cũng cần thứ tự khóa row nhất quán; retry deadlock phải có giới hạn, backoff và idempotency.
- Thread dump, ThreadMXBean, JFR và metrics giúp phát hiện deadlock/contention; công cụ JVM không nhìn thấy mọi chu trình ở tầng ngoài JVM.

Thứ tự lấy nhiều lock nhất quán là một hợp đồng cần được thiết kế và duy trì trên toàn hệ thống. Khi kết hợp lock rank ổn định, cleanup trong `finally`, timeout có kiểm soát và quan sát lock wait, ứng dụng có thể bảo vệ trạng thái dùng chung mà vẫn duy trì tiến triển khi concurrency tăng.
