# Tài liệu hóa dữ liệu và điều kiện được từng khóa bảo vệ

## 1. Mỗi lock cần có một hợp đồng bảo vệ rõ ràng

Trong chương trình nhiều thread, một đối tượng có thể chứa nhiều field liên quan với nhau. Nếu một thread cập nhật một field trong khi thread khác đọc field khác, chương trình có thể quan sát trạng thái không nhất quán dù từng phép gán riêng lẻ có vẻ đơn giản.

`Lock` giải quyết việc phối hợp truy cập, nhưng chỉ dùng `ReentrantLock` và gọi `lock()`/`unlock()` chưa đủ. Người đọc code cần biết **lock nào bảo vệ dữ liệu nào, invariant nào phải được giữ, và điều kiện nào khiến thread phải chờ**. Nếu hợp đồng đó không được ghi rõ, một phương thức mới có thể đọc hoặc sửa field ngoài lock, signal nhầm condition, hoặc lấy nhiều lock theo thứ tự ngược nhau.

Với `Lock` và `Condition`, tài liệu hóa nên gắn ba khái niệm với nhau:

- **Protected state:** các field và cấu trúc dữ liệu mà lock bảo vệ.
- **Invariant:** quan hệ phải luôn đúng giữa các field khi thread không giữ lock.
- **Guard predicate:** biểu thức trạng thái phải đúng trước khi một thao tác được tiếp tục; nếu sai, thread chờ trên Condition tương ứng.

Ví dụ một buffer có giới hạn chứa mảng `items`, chỉ số `putIndex`, `takeIndex` và `count`. Một lock bảo vệ cả bốn field. Invariant là `0 <= count <= items.length`; producer chỉ được thêm khi `count < items.length`; consumer chỉ được lấy khi `count > 0`. Hai predicate này tương ứng với hai condition `notFull` và `notEmpty`.

API Lock/Condition được đưa vào từ Java 5 và vẫn là nền tảng của đồng bộ hóa tường minh trong Java hiện đại. Bài học tập trung vào cách thiết kế và ghi lại hợp đồng này để người khác có thể kiểm tra tính đúng đắn khi đọc, sửa và mở rộng code.

Sau bài học, bạn có thể:

- Liệt kê chính xác dữ liệu được từng lock bảo vệ.
- Viết invariant và guard predicate có thể kiểm chứng.
- Gắn từng Condition với lock và predicate tương ứng.
- Giải thích vì sao await phải nằm trong vòng while.
- Đặt signal sau khi cập nhật trạng thái dưới cùng lock.
- Phân biệt notification với trạng thái dữ liệu thực tế.
- Tài liệu hóa thứ tự lấy nhiều lock và tránh deadlock.
- Review việc thêm field/phương thức để phát hiện truy cập ngoài lock.

## 2. Lock bảo vệ trạng thái, không chỉ bảo vệ một đoạn code

Một lock có ý nghĩa khi mọi đường đọc/ghi trạng thái dùng chung tuân theo cùng một quy tắc. Nếu `balance` được bảo vệ bởi `accountLock`, tất cả phương thức đọc hoặc thay đổi balance phải giữ lock đó, trừ khi có một giao thức đồng bộ khác được ghi rõ.

~~~java
private final ReentrantLock accountLock = new ReentrantLock();
private long balance;

public long balance() {
    accountLock.lock();
    try {
        return balance;
    } finally {
        accountLock.unlock();
    }
}

public void deposit(long amount) {
    if (amount <= 0L) {
        throw new IllegalArgumentException("amount must be positive");
    }

    accountLock.lock();
    try {
        balance += amount;
    } finally {
        accountLock.unlock();
    }
}
~~~

Ở đây lock bảo vệ field `balance` và invariant nghiệp vụ liên quan đến cập nhật tiền. Phần kiểm tra `amount` là dữ liệu đầu vào cục bộ, có thể thực hiện trước khi lấy lock. Nhưng việc đọc và thay đổi balance phải diễn ra trong critical section.

Tài liệu hóa lock nên nói rõ:

- Tên lock và phạm vi sở hữu.
- Những field/object được bảo vệ.
- Những method phải giữ lock khi truy cập các field đó.
- Invariant phải đúng trước khi unlock.
- Có field nào immutable hoặc volatile và không thuộc lock này không.
- Có method nào yêu cầu caller đã giữ lock hay không.

Không nên ghi chung chung “class này thread-safe”. Cần chỉ ra cơ chế và phạm vi cụ thể để reviewer xác định một field mới có được bảo vệ đúng hay chưa.

## 3. Invariant mô tả trạng thái hợp lệ của dữ liệu

Invariant là điều kiện phải luôn đúng ở mọi điểm mà thread khác có thể quan sát trạng thái được bảo vệ. Trong critical section, một phương thức có thể tạm thời làm invariant sai trong lúc cập nhật nhiều field, miễn là nó khôi phục invariant trước khi nhả lock.

Ví dụ buffer vòng:

| Field | Vai trò | Invariant |
| --- | --- | --- |
| `items` | Mảng lưu phần tử | Không được thay đổi kích thước sau khi tạo |
| `putIndex` | Vị trí ghi tiếp theo | `0 <= putIndex < items.length` |
| `takeIndex` | Vị trí đọc tiếp theo | `0 <= takeIndex < items.length` |
| `count` | Số phần tử hiện có | `0 <= count <= items.length` |

Các invariant liên kết:

- Buffer rỗng khi `count == 0`.
- Buffer đầy khi `count == items.length`.
- Mỗi lần put thành công, `count` tăng đúng một và `putIndex` tiến vòng.
- Mỗi lần take thành công, `count` giảm đúng một và `takeIndex` tiến vòng.
- Một slot được ghi trước khi `count` tăng để consumer không thể đọc một phần tử chưa được publish.
- Slot được xóa tham chiếu khi lấy ra để không giữ object không cần thiết.

Một invariant tốt đủ cụ thể để reviewer có thể tìm các phép gán liên quan và kiểm tra tất cả đều nằm dưới lock phù hợp. Nếu invariant chỉ được mô tả bằng câu “dữ liệu luôn hợp lệ”, tài liệu chưa giúp ích cho việc review.

## 4. Guard predicate là điều kiện để thread được tiếp tục

Guard predicate được tính từ protected state. Nó không phải một flag notification riêng và cũng không phải trạng thái do Condition lưu.

Với bounded buffer:

| Condition | Guard predicate để tiếp tục | Thread chờ khi |
| --- | --- | --- |
| `notEmpty` | `count > 0` | `count == 0` |
| `notFull` | `count < items.length` | `count == items.length` |

Một consumer chỉ được lấy phần tử khi `count > 0`. Một producer chỉ được ghi khi còn chỗ. Predicate phải được kiểm tra trong khi đang giữ lock bảo vệ `count` và `items`.

Điều này tạo thành một giao thức:

1. Lấy lock.
2. Đọc protected state và kiểm tra predicate.
3. Nếu predicate sai, gọi `await()` trên Condition tương ứng.
4. Khi await trả về, thread đã lấy lại lock; kiểm tra predicate lại.
5. Khi predicate đúng, thay đổi state và khôi phục invariant.
6. Signal các waiter có thể tiếp tục nhờ trạng thái mới.
7. Nhả lock trong `finally`.

Nếu predicate được kiểm tra ngoài lock, thread có thể thấy trạng thái cũ hoặc bỏ lỡ thời điểm một thread khác thay đổi state và signal. Predicate, await và cập nhật dữ liệu phải nằm trong cùng giao thức lock.

## 5. Condition gắn với lock nào và predicate nào?

Một `Condition` được tạo từ một đối tượng `Lock` bằng `lock.newCondition()`. Condition đó phối hợp các thread đang giữ cùng lock và chờ một điều kiện trạng thái cụ thể.

~~~java
private final ReentrantLock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
private final Condition notFull = lock.newCondition();
~~~

Hai Condition dùng chung một lock vì cả hai predicate đều phụ thuộc cùng trạng thái buffer. Tuy nhiên, chúng đại diện cho hai nhóm waiter khác nhau:

- Consumer chờ `notEmpty` vì không có phần tử để lấy.
- Producer chờ `notFull` vì không còn chỗ để thêm.

Tài liệu hóa nên ghi cho từng Condition:

| Mục | Cần ghi |
| --- | --- |
| Tên | Tên thể hiện predicate, ví dụ `notEmpty` |
| Lock sở hữu | Condition được tạo từ lock nào |
| Predicate | Biểu thức trạng thái phải đúng để tiếp tục |
| Waiter | Nhóm thao tác/thread nào chờ trên Condition |
| State transition | Phương thức nào có thể làm predicate đổi từ false sang true |
| Notification | Khi nào gọi `signal()` hay `signalAll()` |
| Recheck | Predicate nào được kiểm tra lại sau `await()` |

Không đặt tên condition theo hành động như `wakeProducer` nếu tên đó không thể hiện điều kiện trạng thái. `notFull` nói rõ predicate; nó giúp reviewer tìm ra nơi producer chờ và nơi consumer phải signal sau khi lấy phần tử.

## 6. await phải nằm trong while, không phải if

`Condition.await()` có thể trả về do signal, do interrupt hoặc do spurious wakeup. Ngoài ra, sau khi được đánh thức, một thread có thể phải chờ lấy lại lock; trong lúc đó thread khác có thể thay đổi state khiến predicate lại sai.

Vì vậy, mẫu đúng là:

~~~java
lock.lock();
try {
    while (!predicate()) {
        condition.await();
    }

    // Predicate đúng khi đang giữ lock.
    performStateChange();
} finally {
    lock.unlock();
}
~~~

Không dùng:

~~~java
lock.lock();
try {
    if (!predicate()) {
        condition.await();
    }

    // Không an toàn: predicate có thể vẫn sai.
    performStateChange();
} finally {
    lock.unlock();
}
~~~

Vòng `while` bảo đảm predicate được kiểm tra lại sau mỗi lần thức dậy. Điều này xử lý cả spurious wakeup và cạnh tranh giữa nhiều waiter.

Tài liệu hóa một Condition cần ghi rõ **predicate phải được kiểm tra lại**, không mô tả `signal()` như lời xác nhận rằng waiter chắc chắn được phép tiếp tục. Signal chỉ thông báo có thể đã xuất hiện trạng thái phù hợp; waiter vẫn phải giành lock và kiểm tra state.

## 7. await nhả lock và lấy lại lock như thế nào?

Khi thread gọi `condition.await()` trong lúc giữ lock liên kết, thao tác chờ sẽ atomically nhả lock và đưa thread vào trạng thái chờ. Khi được signal hoặc bị interrupt, thread phải lấy lại lock trước khi await trả về.

Trình tự khái niệm:

~~~text
Thread A: producer                 Thread B: consumer
-------------------                -------------------
lock.lock()
check notFull
write item
count = count + 1
notEmpty.signal()
unlock()
                                   lock.lock()
                                   check count > 0
                                   read item
                                   count = count - 1
                                   notFull.signal()
                                   unlock()
~~~

Trong trường hợp consumer đã chờ:

~~~text
Consumer                         Producer
--------                         --------
lock.lock()
count == 0
notEmpty.await()
  |
  +-- nhả lock và chờ ------------>
                                 lock.lock()
                                 ghi item
                                 count++
                                 notEmpty.signal()
                                 unlock()
  <------------ được đánh thức
lấy lại lock
kiểm tra count > 0
đọc item
unlock
~~~

Signal không tự nhả lock. Producer tiếp tục giữ lock cho đến khi unlock; consumer chỉ có thể tiếp tục sau khi lấy lại được lock. Đây là lý do state transition và signal thường nằm trong cùng critical section.

Nếu gọi await mà không giữ lock liên kết, implementation Condition chuẩn sẽ ném `IllegalMonitorStateException`. Không gọi signal từ thread không sở hữu lock nếu implementation yêu cầu lock phải được giữ; với Condition do ReentrantLock tạo ra, phải giữ lock khi signal.

## 8. Cập nhật state trước, signal sau

Signal không phải dữ liệu và không thay thế việc cập nhật state. Thứ tự đúng là:

1. Giữ lock.
2. Thay đổi protected state.
3. Khôi phục invariant.
4. Signal waiter có predicate có thể đã trở thành true.
5. Nhả lock.

Ví dụ producer:

~~~java
lock.lock();
try {
    while (count == items.length) {
        notFull.await();
    }

    items[putIndex] = element;
    putIndex = (putIndex + 1) % items.length;
    count++;

    notEmpty.signal();
} finally {
    lock.unlock();
}
~~~

Nếu signal trước khi cập nhật `count`, waiter được đánh thức nhưng khi lấy lại lock có thể thấy predicate vẫn false và phải chờ tiếp. Nếu chỉ signal mà không thay đổi state, waiter không có lý do hợp lệ để tiếp tục.

Cũng không nên dựa vào signal như một token được lưu lại. Nếu không có thread nào chờ khi signal được gọi, notification không được giữ để một thread đến sau tự nhận. Trạng thái dữ liệu mới là điều tồn tại; thread đến sau kiểm tra predicate và tiếp tục nếu predicate đã đúng.

## 9. signal hay signalAll?

`signal()` đánh thức một waiter đang chờ trên Condition. `signalAll()` đánh thức tất cả waiter trên Condition; mỗi waiter sau đó phải cạnh tranh lấy lại lock và kiểm tra predicate.

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một phần tử mới được thêm, một consumer có thể lấy | `notEmpty.signal()` | Một waiter có thể tiến hành |
| Một slot được giải phóng, một producer có thể thêm | `notFull.signal()` | Một producer có thể tiến hành |
| Một thao tác giải phóng nhiều slot | Có thể `signalAll()` hoặc signal đủ số waiter theo thiết kế | Nhiều producer có thể tiếp tục |
| Trạng thái thay đổi làm nhiều waiter đủ điều kiện | `signalAll()` | Không để waiter đủ điều kiện tiếp tục ngủ |
| Waiter có predicate khác nhau trên cùng Condition | Tránh trộn predicate; nếu bắt buộc, cần thiết kế notification cẩn thận | signal có thể đánh thức waiter không phù hợp |

`signalAll()` đơn giản và an toàn hơn trong một số tình huống nhiều waiter có thể tiếp tục, nhưng có thể gây thundering herd: nhiều thread thức dậy, tranh lock, rồi phần lớn quay lại chờ. `signal()` tiết kiệm wakeup nhưng cần chắc chắn waiter được đánh thức là nhóm có thể tiến hành.

Một thiết kế tốt thường tạo Condition riêng cho từng predicate độc lập. Khi đó `notEmpty` chỉ chứa consumer và `notFull` chỉ chứa producer, giúp chọn signal chính xác hơn.

## 10. Ví dụ hoàn chỉnh: bounded buffer với hai Condition

Ví dụ dưới đây thể hiện cách ghi rõ protected state, invariant và predicate bằng cấu trúc code. Cú pháp tương thích Java 5.

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

public final class BoundedBuffer<E> {
    private final Object[] items;
    private int putIndex;
    private int takeIndex;
    private int count;

    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();

    public BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        items = new Object[capacity];
    }

    public void put(E element) throws InterruptedException {
        if (element == null) {
            throw new NullPointerException("element");
        }

        lock.lockInterruptibly();
        try {
            while (count == items.length) {
                notFull.await();
            }

            items[putIndex] = element;
            putIndex = (putIndex + 1) % items.length;
            count++;

            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    @SuppressWarnings("unchecked")
    public E take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (count == 0) {
                notEmpty.await();
            }

            E element = (E) items[takeIndex];
            items[takeIndex] = null;
            takeIndex = (takeIndex + 1) % items.length;
            count--;

            notFull.signal();
            return element;
        } finally {
            lock.unlock();
        }
    }

    public int size() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Hợp đồng của lớp:

| Thành phần | Hợp đồng |
| --- | --- |
| Lock | `lock` bảo vệ `items`, `putIndex`, `takeIndex`, `count` |
| Invariant | `0 <= count <= items.length`; hai index luôn nằm trong phạm vi mảng |
| `notEmpty` | Predicate `count > 0`; consumer chờ khi `count == 0` |
| `notFull` | Predicate `count < items.length`; producer chờ khi buffer đầy |
| `put()` | Chờ notFull, ghi slot, tăng count, signal notEmpty |
| `take()` | Chờ notEmpty, lấy và xóa slot, giảm count, signal notFull |
| `size()` | Đọc count dưới cùng lock |

`lockInterruptibly()` cho phép thread bị interrupt trong lúc chờ lấy lock. `await()` cũng có thể ném `InterruptedException`. Trong cả hai trường hợp, `finally` bảo đảm lock được nhả nếu thread đã lấy lock thành công. Nếu await ném exception, Condition đã reacquire lock trước khi ném theo hợp đồng, vì vậy finally vẫn cần unlock.

## 11. Tài liệu hóa lock ngay cạnh field và class

Một comment hữu ích nên nằm gần lock và protected state, nơi người sửa code nhìn thấy trước khi thêm field hoặc method.

~~~java
/**
 * Thread-safety contract:
 *
 * Lock:
 *   stateLock protects entries, size, and generation.
 *
 * Invariants while stateLock is released:
 *   0 <= size && size <= entries.length
 *   size equals the number of occupied entries
 *   generation increases after each committed mutation
 *
 * Conditions:
 *   notEmpty: size > 0; consumers await while size == 0.
 *   notFull: size < entries.length; producers await while full.
 *
 * Signaling:
 *   putEntry updates entries/size before signaling notEmpty.
 *   removeEntry updates entries/size before signaling notFull.
 *
 * Lock order:
 *   stateLock must be acquired before auditLock.
 */
~~~

Comment phải khớp code. Khi thêm field mới thuộc cùng invariant, cập nhật danh sách protected state và các method truy cập. Khi thêm Condition, ghi predicate và nhóm waiter. Khi thay đổi thứ tự lấy lock, cập nhật lock order và kiểm tra mọi call path liên quan.

Không ghi comment “protected by stateLock” cho field mà có một số đường truy cập không giữ lock. Nếu một field được bảo vệ bằng volatile hoặc AtomicLong thay vì lock, ghi rõ cơ chế riêng để tránh người đọc tưởng lock bao phủ nó.

## 12. Một lock bảo vệ nhiều field liên quan

Dùng một lock cho nhiều field có liên hệ thường dễ giữ invariant hơn việc tạo một lock cho từng field. Ví dụ `items`, `count`, `putIndex` và `takeIndex` cùng mô tả một buffer; nếu mỗi field có lock riêng, thao tác put/take phải lấy nhiều lock và giữ chúng theo một thứ tự thống nhất.

Tách lock có thể tăng concurrency khi các vùng trạng thái độc lập, nhưng cần trả lời:

- Các field có invariant chung không?
- Có method cần đọc/cập nhật nhiều field cùng lúc không?
- Có thể chia state thành các partition độc lập không?
- Có thao tác nào cần snapshot nhất quán trên nhiều partition không?
- Chi phí lock contention có thực sự là nút thắt đã đo được không?

Đừng tách lock chỉ vì muốn có nhiều lock hơn. Mỗi lock bổ sung làm tăng số quan hệ cần tài liệu hóa và số thứ tự cần tuân thủ. Nếu hai field luôn phải thay đổi cùng nhau, giữ chúng dưới cùng lock thường giảm nguy cơ quan sát trạng thái nửa chừng.

## 13. Nhiều lock: ghi rõ thứ tự lấy khóa

Deadlock có thể xảy ra khi hai thread lấy cùng hai lock theo thứ tự ngược nhau:

~~~text
Thread A                         Thread B
--------                         --------
holds lockA                      holds lockB
waits for lockB                   waits for lockA
       \                         /
        +------ deadlock --------+
~~~

Ví dụ:

- Thread A giữ `accountLock`, sau đó chờ `auditLock`.
- Thread B giữ `auditLock`, sau đó chờ `accountLock`.
- Mỗi thread giữ một lock mà thread kia cần; cả hai không thể tiếp tục.

Tài liệu hóa phải nêu một thứ tự toàn cục, ví dụ `accountLock` trước `auditLock`, và mọi code path phải tuân thủ. Nếu cần lấy lock theo ID động, định nghĩa một thứ tự ổn định dựa trên ID duy nhất rồi luôn lấy theo thứ tự tăng dần; xử lý trường hợp hai ID trùng nhau để không lock cùng đối tượng hai lần theo hai biến tham chiếu.

Mẫu hai lock cố định:

~~~java
accountLock.lock();
try {
    auditLock.lock();
    try {
        updateAccountAndAudit();
    } finally {
        auditLock.unlock();
    }
} finally {
    accountLock.unlock();
}
~~~

Không gọi callback tùy ý, listener hoặc code bên ngoài trong khi giữ nhiều lock nếu có thể tránh. Code ngoài có thể gọi ngược lại vào hệ thống và lấy lock theo thứ tự khác, làm phát sinh deadlock khó truy vết.

## 14. lockInterruptibly, tryLock và fairness là phần của hợp đồng

`Lock` cung cấp nhiều cách lấy lock:

| API | Ý nghĩa | Khi cân nhắc |
| --- | --- | --- |
| `lock()` | Chờ đến khi lấy được lock; không trả về do interrupt | Đường code cần chờ khóa theo hợp đồng thông thường |
| `lockInterruptibly()` | Có thể kết thúc việc chờ bằng InterruptedException | Task có cancellation hoặc shutdown |
| `tryLock()` | Thử lấy ngay; trả false nếu không lấy được | Tránh chờ hoặc triển khai fallback |
| `tryLock(timeout, unit)` | Chờ có giới hạn và có thể bị interrupt | Cần deadline cho việc lấy khóa |
| `unlock()` | Nhả một lần giữ lock của thread hiện tại | Luôn đặt trong finally sau khi lock thành công |

Với `ReentrantLock`, constructor có thể nhận `true` để bật fairness policy. Fair lock ưu tiên thread chờ lâu hơn theo chính sách của lock, nhưng có thể giảm throughput và không bảo đảm công bằng tuyệt đối ở mọi tầng lập lịch. Fairness của lock cũng không đồng nghĩa fairness của scheduler hoặc toàn bộ ứng dụng.

Nếu dùng `tryLock()` để tránh chờ, phải định nghĩa rõ khi trả false thì caller làm gì: retry, trả lỗi, dùng dữ liệu cache hay bỏ qua thao tác. Không lặp spin liên tục mà không có backoff vì có thể làm CPU contention nặng hơn.

## 15. Lock và memory visibility

Lock không chỉ ngăn hai thread cùng sửa dữ liệu trong critical section. Việc unlock và lock lại trên cùng đối tượng lock còn tạo quan hệ đồng bộ bộ nhớ: các thao tác trước khi một thread unlock được công bố cho thread khác sau khi thread đó lấy thành công cùng lock.

Do đó, nếu thread A cập nhật `count` rồi unlock, thread B lấy cùng lock trước khi đọc `count`, B có thể quan sát cập nhật được công bố qua cơ chế đồng bộ đó.

Nhưng bảo đảm này chỉ áp dụng khi các thread tuân thủ cùng giao thức. Nếu một reader đọc field ngoài lock trong khi writer cập nhật dưới lock, reader không tự nhận được bảo đảm visibility từ lock đó. Hãy ghi rõ mọi đường đọc/ghi đều phải giữ lock hoặc dùng cơ chế publication khác được xác định.

Condition không thay thế lock cho việc bảo vệ dữ liệu. Condition phối hợp chờ/đánh thức; lock bảo vệ state và tạo memory synchronization. Predicate phải được kiểm tra khi đang giữ lock.

## 16. Những lỗi thường gặp khi tài liệu hóa Lock và Condition

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi tên lock mà không liệt kê protected state | Field mới có thể bị truy cập ngoài lock | Ghi danh sách field/object và method liên quan |
| Không ghi invariant | Reviewer không biết trạng thái nào là hợp lệ | Viết biểu thức có thể kiểm chứng |
| Condition không có predicate | Người đọc không biết vì sao thread chờ | Ghi predicate và nhóm waiter |
| Dùng if thay while quanh await | Spurious wakeup hoặc cạnh tranh làm thao tác chạy khi predicate sai | Kiểm tra lại predicate trong while |
| Signal trước khi cập nhật state | Waiter thức dậy nhưng điều kiện vẫn sai | Cập nhật state rồi signal dưới lock |
| Nghĩ signal là token lưu lại | Thread đến sau có thể chờ dù signal đã xảy ra | Predicate state mới là nguồn sự thật |
| Quên unlock trong exception path | Thread khác có thể bị chặn vô thời hạn | Dùng try/finally |
| Reader không lấy lock | Không có visibility/order bảo đảm từ lock writer | Mọi đường truy cập tuân thủ cùng giao thức |
| Tách lock cho field có invariant chung | Trạng thái nửa chừng và deadlock phức tạp | Giữ dưới cùng lock hoặc định nghĩa transaction |
| Không ghi lock ordering | Hai call path lấy ngược thứ tự gây deadlock | Đặt thứ tự toàn cục và tuân thủ |
| Gọi callback khi đang giữ lock | Reentrant call hoặc lock inversion | Thực hiện callback sau khi nhả lock nếu có thể |
| Dùng signalAll ở mọi nơi | Nhiều thread thức dậy và tranh lock không cần thiết | Chọn signal/signalAll theo số waiter có thể tiến hành |

## 17. Quy trình review khi thêm field hoặc Condition

Khi pull request thêm field dùng chung, reviewer có thể đi theo quy trình:

1. Xác định field thuộc lock hiện có nào; nếu không thuộc lock, ghi cơ chế đồng bộ khác.
2. Tìm mọi nơi đọc và ghi field, kể cả getter, logging, callback và phương thức package-private.
3. Kiểm tra mọi đường truy cập có giữ đúng lock không.
4. Cập nhật invariant để mô tả quan hệ giữa field mới và field cũ.
5. Nếu thêm Condition, ghi predicate, waiter và state transition có thể làm predicate đúng.
6. Kiểm tra await nằm trong while và cùng lock bảo vệ predicate.
7. Kiểm tra state được cập nhật trước signal.
8. Kiểm tra signal hay signalAll có thể đánh thức đúng nhóm waiter.
9. Nếu thêm lock thứ hai, cập nhật lock ordering và tìm mọi đường lấy nhiều lock.
10. Kiểm tra exception/interrupt path vẫn nhả lock.
11. Xem có giữ lock trong lúc I/O hoặc gọi code bên ngoài không.
12. Bổ sung test cho trạng thái rỗng/đầy, cạnh tranh, interrupt và shutdown.

Tài liệu hóa không thay thế test hoặc proof, nhưng làm cho giả định đồng bộ hóa hiển thị được. Một reviewer có thể so sánh contract với code và phát hiện đường truy cập không tuân thủ trước khi lỗi xuất hiện ở production.

## 18. Bài tập tình huống

Một lớp `JobRegistry` có các field:

- `jobs`: danh sách job đang chờ.
- `activeCount`: số job đang được worker xử lý.
- `closed`: trạng thái registry đã ngừng nhận job.
- `notEmpty`: Condition để worker chờ có job.
- `hasCapacity`: Condition để producer chờ khi registry đạt giới hạn.

Nhóm phát triển định dùng một `ReentrantLock` tên `stateLock`.

**Câu hỏi:**

1. Những field nào cần được `stateLock` bảo vệ?
2. Hãy viết invariant giữa `jobs`, `activeCount`, giới hạn capacity và `closed`.
3. Predicate nào khiến worker được phép lấy job?
4. Predicate nào khiến producer được phép submit?
5. Khi `submit()` thêm job, phải cập nhật state và signal Condition theo thứ tự nào?
6. Khi worker lấy job ra khỏi `jobs` và tăng `activeCount`, Condition nào có thể cần signal?
7. Vì sao worker phải dùng `while (jobs.isEmpty() && !closed)` quanh `notEmpty.await()`?
8. Nếu `close()` đánh thức tất cả worker, nên dùng signal hay signalAll?
9. Nếu thêm `auditLock` để ghi lịch sử, cần ghi quy tắc thứ tự lấy hai lock ở đâu?
10. Nếu `jobs` là collection đồng thời, có thể bỏ `stateLock` mà không phân tích invariant không?

### Đáp án định hướng

1. Nếu invariant liên quan cả bốn field, ghi rõ `stateLock` bảo vệ `jobs`, `activeCount`, `closed` và các thông tin capacity liên quan.
2. Ví dụ `0 <= activeCount`, `0 <= jobs.size()`, `jobs.size() + activeCount <= capacity`; khi `closed == true`, submit mới bị từ chối. Invariant cụ thể cần khớp định nghĩa capacity của nghiệp vụ.
3. `!jobs.isEmpty() || closed`; worker có thể lấy job khi có job hoặc thoát khi registry đã đóng.
4. `!closed && jobs.size() + activeCount < capacity`.
5. Giữ stateLock, kiểm tra predicate trong while, thêm job, giữ invariant rồi signal `notEmpty`, cuối cùng unlock.
6. Khi activeCount tăng, capacity còn trống có thể giảm nên thường không signal producer; khi job hoàn tất và activeCount giảm, signal `hasCapacity`.
7. Vì có spurious wakeup, waiter cạnh tranh và trạng thái có thể đổi trước khi thread lấy lại lock.
8. Thường dùng signalAll để tất cả worker đang chờ có thể thức dậy và nhận biết `closed`; mỗi worker vẫn kiểm tra predicate trong while.
9. Ghi ở contract của class/lock, gần khai báo lock; mọi call path phải lấy `stateLock` trước `auditLock`.
10. Không. Concurrent collection chỉ bảo vệ thao tác riêng lẻ theo hợp đồng; invariant giữa jobs, activeCount và closed vẫn cần giao thức đồng bộ chung.

## 19. Checklist viết lock contract

Với mỗi lock trong class, ghi đủ:

1. **Lock identity:** tên field lock, loại lock và nơi tạo.
2. **Protected state:** field, array, map, counter hoặc object nào được bảo vệ.
3. **Access rule:** method nào phải giữ lock khi đọc/ghi.
4. **Invariant:** quan hệ nào phải đúng trước khi nhả lock.
5. **Guard predicates:** điều kiện nào cho phép producer, consumer hoặc caller tiếp tục.
6. **Condition ownership:** Condition nào được tạo từ lock nào.
7. **Waiter groups:** nhóm thread nào chờ trên mỗi Condition.
8. **Signal sites:** state transition nào gọi signal/signalAll và vì sao.
9. **Await loop:** predicate nào được kiểm tra lại sau wakeup.
10. **Interrupt policy:** method có interruptible không và caller xử lý interruption thế nào.
11. **Lock ordering:** thứ tự toàn cục khi một thao tác cần nhiều lock.
12. **External calls:** callback/I/O nào phải thực hiện ngoài critical section.
13. **Visibility:** có đường truy cập nào dùng volatile/atomic thay cho lock không?
14. **Lifecycle:** shutdown/close đánh thức waiter và kết thúc thread như thế nào?
15. **Tests:** test invariant, cạnh tranh, wakeup dư, interrupt và deadlock timeout.

Một lock contract tốt cho biết chính xác dữ liệu nào được bảo vệ, trạng thái hợp lệ là gì và waiter được phép tiếp tục khi predicate nào đúng. Condition chỉ là cơ chế chờ gắn với lock; signal không thay thế state transition, và await luôn phải kiểm tra lại predicate trong while. Khi một class có nhiều lock, ghi thứ tự lấy khóa và giữ invariant ở đúng phạm vi sẽ giúp code dễ review, ít lỗi race và tránh deadlock hơn trong Java hiện đại.
