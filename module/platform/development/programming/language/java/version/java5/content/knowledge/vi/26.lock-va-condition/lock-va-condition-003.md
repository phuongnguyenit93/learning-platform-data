# Khóa và mở khóa an toàn với try, finally

## 1. Vì sao phải mở khóa trong finally?

Khi nhiều luồng cùng truy cập dữ liệu dùng chung, một luồng cần có quyền độc quyền trong lúc đọc hoặc cập nhật trạng thái cần bảo vệ. Giao diện `Lock` trong `java.util.concurrent.locks` cung cấp cơ chế lấy và nhả khóa tường minh. Một triển khai phổ biến là `ReentrantLock`.

Điểm quan trọng nhất khi dùng `Lock` là **mọi lần lấy khóa thành công phải có một lần mở khóa tương ứng**. Nếu code ném exception hoặc thoát sớm trước khi gọi `unlock()`, các luồng khác có thể phải chờ mãi. Vì vậy, sau khi lấy khóa, đặt phần code được bảo vệ trong khối `try` và gọi `unlock()` trong `finally`.

Mẫu chuẩn:

~~~java
lock.lock();
try {
    // Truy cập hoặc cập nhật trạng thái được bảo vệ bởi lock.
} finally {
    lock.unlock();
}
~~~

Mẫu này là quy tắc nền tảng khi dùng `Lock` từ Java 5 và vẫn đúng trong Java hiện đại. `finally` chạy khi khối `try` kết thúc bình thường, có `return` hoặc ném exception, nhờ đó khóa được nhả đúng cả trên đường thoát bất thường.

Bài thuộc chương **Lock và Condition** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào vòng đời khóa, cách dùng an toàn với `try/finally`, các phương thức lấy khóa có điều kiện, quyền sở hữu khóa, reentrancy, visibility, phối hợp `Condition` và các lỗi dễ gây deadlock hoặc làm treo hệ thống.

## 2. Lock và ReentrantLock

`Lock` là interface mô tả các thao tác lấy và nhả khóa. Một số phương thức chính:

| Phương thức | Ý nghĩa |
|---|---|
| `lock()` | Lấy khóa; nếu luồng khác giữ khóa thì chờ |
| `lockInterruptibly()` | Chờ lấy khóa nhưng cho phép hủy việc chờ bằng interruption |
| `tryLock()` | Thử lấy khóa ngay; trả `true` nếu lấy được |
| `tryLock(timeout, unit)` | Chờ lấy khóa tối đa thời gian chỉ định |
| `unlock()` | Nhả khóa đang được luồng hiện tại sở hữu |
| `newCondition()` | Tạo một đối tượng `Condition` gắn với khóa |

`ReentrantLock` là triển khai phổ biến của `Lock`. Từ “reentrant” nghĩa là luồng đang sở hữu khóa có thể lấy lại chính khóa đó mà không tự chặn chính mình. Mỗi lần lấy khóa thành công làm tăng số lần giữ khóa; mỗi lần `unlock()` giảm một lần. Khóa chỉ thực sự được nhả khi số lần giữ trở về 0.

Ví dụ:

~~~java
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock lock = new ReentrantLock();

lock.lock();
try {
    lock.lock();
    try {
        updatePart();
    } finally {
        lock.unlock();
    }
} finally {
    lock.unlock();
}
~~~

Trong ví dụ, luồng hiện tại lấy cùng một khóa hai lần và nhả hai lần. Nếu chỉ nhả một lần, khóa vẫn còn được giữ bởi luồng đó; các luồng khác chưa thể lấy khóa.

### Một Lock phải được chia sẻ đúng cách

Khóa chỉ phối hợp các luồng cùng sử dụng **một đối tượng Lock**. Nếu mỗi phương thức tạo một `new ReentrantLock()` riêng, các phương thức đó không bảo vệ chung một trạng thái:

~~~java
void updateA() {
    ReentrantLock lock = new ReentrantLock();
    // Khóa này không đồng bộ với lock trong updateB.
}
~~~

Thông thường, khóa được lưu thành field của đối tượng sở hữu dữ liệu:

~~~java
final class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int quantity;
}
~~~

Mọi đường truy cập cần phối hợp đều phải tuân thủ cùng giao thức khóa. Một luồng đọc hoặc ghi trực tiếp field mà không lấy khóa vẫn có thể tạo race condition.

## 3. Mẫu lock - try - finally - unlock

Mẫu cơ bản nên được viết theo thứ tự:

1. Lấy khóa.
2. Chỉ sau khi lấy thành công mới đi vào `try`.
3. Thực hiện phần code cần bảo vệ.
4. Nhả khóa trong `finally`.

Ví dụ một bộ đếm an toàn luồng:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class SafeCounter {
    private final Lock lock = new ReentrantLock();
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
~~~

Cả thao tác tăng và đọc đều lấy cùng khóa. `return value` nằm trong `try`; trước khi phương thức thực sự trả về, `finally` vẫn chạy và nhả khóa.

### Vì sao phải xác nhận lấy được khóa trước khi unlock?

Đoạn sau có thể sai:

~~~java
try {
    if (lock.tryLock()) {
        updateSharedState();
    }
} finally {
    lock.unlock(); // Sai nếu tryLock() trả false.
}
~~~

Nếu `tryLock()` trả `false`, luồng chưa sở hữu khóa nhưng `finally` vẫn gọi `unlock()`. `unlock()` có thể ném `IllegalMonitorStateException`. Hãy kiểm tra kết quả trước khi đi vào `try/finally`:

~~~java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

Với `lock()` thông thường, lời gọi chờ đến khi lấy được khóa; mẫu chuẩn là gọi `lock.lock()` trước khối `try`, rồi mới vào vùng `try/finally`.

### Không đặt unlock sau phần code nghiệp vụ

~~~java
lock.lock();
updateSharedState();
lock.unlock();
~~~

Nếu `updateSharedState()` ném exception hoặc có `return` sớm, `unlock()` không chạy. Khóa bị giữ lại và những luồng cần khóa có thể bị chặn vô thời hạn.

Hãy dùng `finally` thay vì cố nhớ đặt `unlock()` ở mọi nhánh.

## 4. Quyền sở hữu khóa và IllegalMonitorStateException

Với `ReentrantLock`, luồng lấy khóa thành công là luồng sở hữu khóa. Chỉ luồng sở hữu mới được gọi `unlock()`.

Ví dụ sai:

~~~java
// Thread A
lock.lock();

// Thread B
lock.unlock(); // Không được phép.
~~~

Luồng B không thể nhả khóa mà luồng A đang giữ. Lời gọi có thể ném `IllegalMonitorStateException`.

Không chuyển việc nhả `ReentrantLock` sang một callback hoặc luồng nền khác với ý định “giải phóng hộ”. Hãy giữ cặp lấy/nhả khóa trong cùng luồng và cùng luồng điều khiển:

~~~java
lock.lock();
try {
    doWork();
} finally {
    lock.unlock();
}
~~~

### finally phải tương ứng với lần acquire thành công

Nếu dùng `tryLock()`, chỉ gọi `unlock()` khi kết quả là `true`:

~~~java
if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    handleBusyResource();
}
~~~

Không viết:

~~~java
try {
    if (lock.tryLock()) {
        updateSharedState();
    }
} finally {
    lock.unlock(); // Sai nếu tryLock trả false.
}
~~~

Khi `tryLock()` trả `false`, luồng chưa sở hữu khóa. `finally` không được gọi `unlock()` trong trường hợp đó.

## 5. Dùng tryLock để không chờ vô hạn

`tryLock()` thử lấy khóa ngay lập tức. Nó trả `true` nếu lấy được và `false` nếu khóa đang được luồng khác giữ tại thời điểm thử.

Ví dụ:

~~~java
if (!lock.tryLock()) {
    return;
}

try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Cách này phù hợp khi caller có thể bỏ qua hoặc hoãn thao tác nếu tài nguyên đang bận. Không dùng nó nếu nghiệp vụ bắt buộc thao tác phải được thực hiện và caller không có cơ chế retry hoặc báo lỗi.

### tryLock với timeout

Nếu có thể chờ trong một khoảng thời gian hữu hạn, dùng overload có timeout:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

boolean updateWithTimeout(Lock lock)
        throws InterruptedException {

    if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        updateSharedState();
        return true;
    } finally {
        lock.unlock();
    }
}
~~~

Phương thức này:

- Trả `true` khi lấy được khóa và thao tác đã chạy.
- Trả `false` nếu hết thời gian chờ mà chưa lấy được khóa.
- Có thể ném `InterruptedException` nếu luồng bị ngắt trong lúc chờ.

Overload timeout cho phép caller phản hồi interruption và tránh chờ vô hạn. Khi bắt `InterruptedException` ở một tầng không thể truyền tiếp, hãy khôi phục interrupt status rồi kết thúc theo chính sách của ứng dụng.

### Fairness và tryLock

`ReentrantLock` có thể được tạo với chế độ fairness:

~~~java
ReentrantLock fairLock = new ReentrantLock(true);
~~~

Fair lock cố gắng ưu tiên luồng đã chờ lâu nhất theo hàng đợi chờ của khóa, nhưng không bảo đảm công bằng tuyệt đối cho toàn bộ lịch chạy hệ điều hành và thường có chi phí throughput.

Một chi tiết cần nhớ: lời gọi `tryLock()` không có timeout có thể lấy khóa ngay cả khi có luồng khác đang chờ, kể cả với fair lock. Nếu cần tôn trọng fairness khi chờ, dùng overload `tryLock(timeout, unit)`.

Không bật fairness mặc định cho mọi khóa. Chọn dựa trên yêu cầu latency, starvation và kết quả đo tải thực tế.

## 6. Dùng lockInterruptibly khi việc chờ khóa có thể bị hủy

`lock()` không cung cấp điểm thoát bằng `InterruptedException` khi luồng đang chờ lấy khóa. Nếu luồng nhận interrupt trong lúc chờ, nó vẫn tiếp tục chờ; khi lấy được khóa, interrupt status vẫn được giữ. Nếu muốn hủy việc chờ bằng interruption, dùng `lockInterruptibly()`:

~~~java
void updateInterruptibly(Lock lock)
        throws InterruptedException {

    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

Nếu luồng bị interrupt trước hoặc trong lúc chờ, phương thức có thể ném `InterruptedException` thay vì tiếp tục chờ để lấy khóa. Vì ngoại lệ được ném trước khi lấy được khóa, khối `try/finally` bảo vệ phần xử lý chỉ bắt đầu sau khi acquire thành công.

Đây là lựa chọn phù hợp trong tác vụ nền có thể hủy, worker của executor hoặc request có deadline. Nếu phương thức không thể truyền checked exception, cần bắt, khôi phục trạng thái interrupt và kết thúc theo chính sách.

### Phân biệt các cách lấy khóa

| Cách lấy | Có chờ? | Có timeout? | Phản hồi interruption khi chờ? |
|---|---|---|---|
| `lock()` | Có | Không | Không ném `InterruptedException` để hủy việc chờ |
| `lockInterruptibly()` | Có | Không | Có |
| `tryLock()` | Không | Không | Không chờ nên không có giai đoạn chờ khóa |
| `tryLock(timeout, unit)` | Có, trong giới hạn | Có | Có |

Chọn phương thức dựa trên hợp đồng của tác vụ: bắt buộc chờ, có thể bỏ qua, có deadline hay cần hỗ trợ hủy.

## 7. Khóa bảo vệ dữ liệu như thế nào?

Khóa không chỉ ngăn hai luồng cập nhật cùng lúc. Việc nhả và lấy lại cùng một khóa còn tạo quan hệ visibility theo Java Memory Model.

Khi một luồng nhả một `Lock` thành công, các hành động trước đó trong vùng được bảo vệ xảy ra trước một lần lấy thành công tiếp theo của chính khóa đó bởi luồng khác (happens-before).

Ví dụ:

~~~java
final class SharedState {
    private final Lock lock = new ReentrantLock();
    private int value;

    void setValue(int newValue) {
        lock.lock();
        try {
            value = newValue;
        } finally {
            lock.unlock();
        }
    }

    int getValue() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Khi cả `setValue` và `getValue` dùng cùng một lock, thao tác lấy khóa của reader có thể quan sát cập nhật được công bố qua lần unlock trước đó.

Nếu một đường code đọc `value` mà không lấy khóa, đường đọc đó không tự động nhận được cùng bảo đảm chỉ vì có đường khác dùng lock. Giao thức bảo vệ phải được tất cả các đường truy cập dữ liệu dùng chung tuân thủ.

### Không trả tham chiếu mutable ra ngoài vùng khóa một cách tùy tiện

Ví dụ:

~~~java
List<String> getItems() {
    lock.lock();
    try {
        return items;
    } finally {
        lock.unlock();
    }
}
~~~

Khóa chỉ bảo vệ việc lấy tham chiếu. Sau khi trả về, caller có thể sửa list mà không giữ khóa. Nếu cần snapshot, hãy tạo bản sao bên trong vùng khóa:

~~~java
List<String> getItemsSnapshot() {
    lock.lock();
    try {
        return new ArrayList<String>(items);
    } finally {
        lock.unlock();
    }
}
~~~

Bản sao này chỉ là snapshot nông. Nếu phần tử bên trong cũng mutable và được chia sẻ, cần bất biến hóa hoặc cơ chế đồng bộ phù hợp cho chính các phần tử đó.

## 8. Giữ vùng khóa ngắn và tránh gọi code bên ngoài

Một khóa được giữ càng lâu, các luồng khác càng phải chờ. Hãy chỉ đặt thao tác cần bảo vệ trong vùng khóa:

~~~java
lock.lock();
try {
    updateInMemoryState();
} finally {
    lock.unlock();
}

publishEvent();
~~~

Nếu có thể, hãy thực hiện I/O, gọi network, truy vấn database, ghi log chậm hoặc gọi callback bên ngoài sau khi nhả khóa. Những thao tác này có thể chờ lâu hoặc gọi ngược vào thành phần đang giữ khóa, làm tăng nguy cơ deadlock và latency.

Tuy nhiên, không tách thao tác khỏi vùng khóa nếu điều đó phá vỡ invariant. Hãy xác định chính xác trạng thái nào cần được cập nhật nguyên tử, rồi thu nhỏ vùng khóa quanh phần đó.

### Không chờ Future trong lúc giữ khóa nếu task cần cùng khóa

Một lỗi thường gặp:

~~~java
lock.lock();
try {
    Future<?> future = executor.submit(task);
    future.get();
} finally {
    lock.unlock();
}
~~~

Nếu `task` cần cùng khóa để hoàn tất, luồng hiện tại giữ khóa và chờ future; worker cần khóa để chạy tiếp. Hai bên chờ nhau và hệ thống bị deadlock.

Gửi tác vụ và chờ kết quả ở ngoài vùng khóa nếu không có lý do đồng bộ đặc biệt. Nếu task phải đọc dữ liệu được bảo vệ, hãy chụp snapshot cần thiết trong vùng khóa rồi truyền snapshot cho task.

## 9. Khóa nhiều tài nguyên và thứ tự lấy khóa

Nếu một thao tác cần hai khóa, mọi đường code nên lấy chúng theo cùng một thứ tự toàn cục. Nếu luồng A lấy khóa X rồi chờ Y, trong khi luồng B lấy Y rồi chờ X, cả hai có thể deadlock.

Sơ đồ:

~~~text
Thread A                 Thread B
--------                 --------
lock(X)                  lock(Y)
wait for Y               wait for X
   |                        |
   +------ deadlock --------+
~~~

Cách đơn giản là quy định thứ tự cố định, ví dụ luôn lấy X trước Y:

~~~java
lockX.lock();
try {
    lockY.lock();
    try {
        transferBetweenResources();
    } finally {
        lockY.unlock();
    }
} finally {
    lockX.unlock();
}
~~~

Cả hai luồng đều phải tuân thủ thứ tự này. Lồng `try/finally` giúp mỗi khóa được nhả đúng thứ tự ngược lại khi thoát.

Nếu không thể áp dụng thứ tự toàn cục, có thể cân nhắc `tryLock` cho cả hai khóa và nhả khóa đã lấy nếu không lấy được khóa còn lại, sau đó retry có backoff. Cách này cần giới hạn retry và tránh vòng lặp bận liên tục.

## 10. Condition: chờ một điều kiện trong khi nhả khóa

`Condition` phối hợp với `Lock` để một luồng chờ cho đến khi điều kiện nghiệp vụ trở thành đúng. Nó thay thế các thao tác chờ/đánh thức gắn với monitor trong những tình huống cần nhiều điều kiện trên cùng một lock.

Tạo condition từ lock:

~~~java
private final Lock lock = new ReentrantLock();
private final Condition notEmpty = lock.newCondition();
~~~

Luồng consumer chờ dữ liệu:

~~~java
String take() throws InterruptedException {
    lock.lock();
    try {
        while (items.isEmpty()) {
            notEmpty.await();
        }

        return items.remove(0);
    } finally {
        lock.unlock();
    }
}
~~~

Khi gọi `await()`:

1. Luồng phải đang sở hữu lock liên kết với condition.
2. `await()` tạm thời nhả lock và đưa luồng vào trạng thái chờ.
3. Luồng khác có thể lấy lock, cập nhật điều kiện và gọi `signal` hoặc `signalAll`.
4. Luồng đang chờ được đánh thức và phải lấy lại lock trước khi `await()` trả về bình thường hoặc ném exception theo hợp đồng.

Vẫn phải dùng `while`, không dùng `if`, vì condition có thể thức dậy giả hoặc điều kiện đã thay đổi trước khi luồng lấy lại lock.

Luồng producer:

~~~java
void put(String item) {
    lock.lock();
    try {
        items.add(item);
        notEmpty.signal();
    } finally {
        lock.unlock();
    }
}
~~~

`signal()` đánh thức một luồng đang chờ trên condition; `signalAll()` đánh thức tất cả luồng chờ. Các luồng được đánh thức vẫn phải lấy lại lock trước khi tiếp tục. Chọn signal hay signalAll theo điều kiện và số consumer có thể tiến triển.

### await cũng cần try/finally

`await()` có thể ném `InterruptedException`. Nếu exception xảy ra, `finally` vẫn bảo đảm nhả lock khi luồng hiện tại sở hữu nó theo hợp đồng `Condition`. Không bắt exception rồi tiếp tục dùng trạng thái chưa được kiểm tra.

## 11. Lock không phải AutoCloseable

`Lock` không triển khai `AutoCloseable`, vì vậy không thể dùng trực tiếp try-with-resources như một file hoặc stream:

~~~java
// Không hợp lệ: Lock không phải AutoCloseable.
try (Lock ignored = lock) {
    updateSharedState();
}
~~~

Với `Lock`, mẫu chuẩn vẫn là:

~~~java
lock.lock();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Không tạo một wrapper tự viết chỉ để làm cú pháp ngắn hơn nếu wrapper không thể bảo đảm quyền sở hữu và nhả khóa đúng luồng. `try/finally` thể hiện rõ nhất quan hệ acquire/release.

## 12. Khi nào dùng synchronized, khi nào dùng Lock?

Cả `synchronized` và `Lock` đều có thể bảo vệ vùng dữ liệu dùng chung. `synchronized` thường đơn giản hơn khi chỉ cần khóa monitor theo lexical scope. `Lock` hữu ích khi cần điều khiển lấy khóa linh hoạt.

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Bảo vệ vùng code đơn giản | `synchronized` |
| Cần thử lấy khóa không chờ | `tryLock()` |
| Cần timeout khi chờ khóa | `tryLock(timeout, unit)` |
| Cần hủy việc chờ khóa bằng interruption | `lockInterruptibly()` |
| Cần nhiều condition trên một lock | `Lock` và `Condition` |
| Cần fairness có cấu hình | `ReentrantLock(true)` |
| Muốn code ngắn, tự nhả monitor khi thoát block | `synchronized` |

Không thay `synchronized` bằng `ReentrantLock` chỉ vì API mới hơn. Chọn abstraction đơn giản nhất đáp ứng yêu cầu và bảo đảm mọi đường truy cập trạng thái dùng chung cùng một giao thức.

## 13. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Quên unlock khi exception | Khóa bị giữ, luồng khác chờ mãi | Đặt `unlock()` trong `finally` |
| Gọi unlock dù chưa lấy được khóa | `IllegalMonitorStateException` | Chỉ vào `try/finally` sau acquire thành công |
| Gọi unlock từ luồng khác | Vi phạm quyền sở hữu | Acquire và release trong cùng luồng |
| Chỉ unlock ở nhánh thành công | Nhánh lỗi hoặc return sớm làm rò khóa | Dùng `finally` |
| Tạo một lock mới trong mỗi phương thức | Các phương thức không đồng bộ với nhau | Chia sẻ cùng một lock gắn với trạng thái |
| Dùng `if` trước `Condition.await()` | Có thể tiếp tục khi điều kiện chưa đúng | Kiểm tra điều kiện trong `while` |
| Giữ khóa khi gọi I/O hoặc chờ Future | Tăng latency, có thể deadlock | Thu nhỏ vùng khóa và chờ bên ngoài |
| Lấy nhiều khóa theo thứ tự khác nhau | Deadlock vòng | Quy định thứ tự lấy khóa toàn cục |
| Nghĩ `tryLock()` tôn trọng fairness | Có thể lấy khóa trước luồng đang chờ | Dùng timed `tryLock` nếu cần fairness |
| Nghĩ khóa bảo vệ cả truy cập không lấy khóa | Race condition và visibility không được bảo đảm | Mọi đường truy cập dùng chung cùng giao thức |
| Dùng Lock trong try-with-resources | Không biên dịch vì Lock không AutoCloseable | Dùng `try/finally` |

## 14. Ví dụ hoàn chỉnh: chuyển tiền giữa hai tài khoản

Ví dụ sau bảo vệ số dư bằng khóa riêng của từng tài khoản. Để tránh deadlock khi hai luồng chuyển tiền ngược chiều, hai khóa được lấy theo thứ tự ID cố định:

Trong ví dụ, ID tài khoản phải duy nhất và bất biến. Nếu hai tài khoản khác nhau có cùng ID, quy tắc sắp thứ tự khóa không còn xác định nhất quán và deadlock vẫn có thể xảy ra.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    private final long id;
    private final Lock lock = new ReentrantLock();
    private long balance;

    Account(long id, long initialBalance) {
        this.id = id;
        this.balance = initialBalance;
    }

    long getBalance() {
        lock.lock();
        try {
            return balance;
        } finally {
            lock.unlock();
        }
    }

    private void subtract(long amount) {
        balance -= amount;
    }

    private void add(long amount) {
        balance += amount;
    }

    static boolean transfer(Account from, Account to, long amount) {
        if (from == null || to == null || amount <= 0) {
            throw new IllegalArgumentException("Tham số không hợp lệ");
        }

        if (from == to) {
            return true;
        }

        Account first = from.id < to.id ? from : to;
        Account second = first == from ? to : from;

        first.lock.lock();
        try {
            second.lock.lock();
            try {
                if (from.balance < amount) {
                    return false;
                }

                from.subtract(amount);
                to.add(amount);
                return true;
            } finally {
                second.lock.unlock();
            }
        } finally {
            first.lock.unlock();
        }
    }
}
~~~

Các điểm chính:

- Cả hai khóa luôn được lấy theo thứ tự ID tăng dần.
- Nếu có exception hoặc return sớm, `finally` nhả khóa thứ hai rồi khóa thứ nhất.
- Việc kiểm tra số dư và cập nhật hai tài khoản nằm trong cùng vùng bảo vệ.
- Mọi thao tác đọc số dư bên ngoài phải lấy đúng khóa của tài khoản.
- Các phương thức cập nhật nội bộ chỉ được gọi khi caller đã giữ khóa tài khoản tương ứng.

Đây là ví dụ về cấu trúc khóa nhiều tài nguyên; trong hệ thống thật cần kiểm tra overflow của số tiền, dùng kiểu số phù hợp và giữ các thao tác nội bộ không thể được gọi sai từ bên ngoài.

## 15. Bài tập tự kiểm tra

### Bài 1 — finally có chạy khi return không?

~~~java
lock.lock();
try {
    return readValue();
} finally {
    lock.unlock();
}
~~~

`unlock()` có được gọi trước khi phương thức trả về không?

**Đáp án:** Có. Khối `finally` chạy trước khi quyền điều khiển rời khỏi phương thức, kể cả khi `try` có `return`.

### Bài 2 — tryLock trả false

`lock.tryLock()` trả `false`. Có được gọi `lock.unlock()` trong `finally` không?

**Đáp án:** Không. Luồng chưa lấy được khóa nên không sở hữu khóa. Chỉ gọi unlock khi acquire thành công.

### Bài 3 — Exception trong vùng khóa

Một phương thức lấy khóa, sau đó code trong `try` ném `RuntimeException`. Điều gì xảy ra nếu `unlock()` nằm trong `finally`?

**Đáp án:** `finally` chạy và nhả khóa; exception gốc tiếp tục được truyền lên caller nếu `unlock()` hoàn tất bình thường.

### Bài 4 — ReentrantLock

Một luồng gọi `lock.lock()` hai lần trên cùng `ReentrantLock`. Cần gọi `unlock()` bao nhiêu lần để luồng khác có thể lấy khóa?

**Đáp án:** Hai lần. Mỗi lần acquire thành công phải có một lần release tương ứng.

### Bài 5 — lockInterruptibly

Một worker đang chờ khóa và nhận interrupt. Phương thức nào cho phép việc chờ bị hủy bằng `InterruptedException`?

**Đáp án:** `lock.lockInterruptibly()`. `lock()` thông thường không cung cấp hành vi hủy chờ theo cách đó.

### Bài 6 — Condition

Vì sao điều kiện trước `await()` cần được kiểm tra trong vòng `while`?

**Đáp án:** Vì có thể thức dậy giả hoặc điều kiện thay đổi trước khi luồng lấy lại lock. Vòng lặp buộc kiểm tra lại predicate sau mỗi lần thức dậy.

### Bài 7 — Deadlock do thứ tự khóa

Luồng A lấy X rồi Y; luồng B lấy Y rồi X. Rủi ro là gì và cách phòng tránh đơn giản?

**Đáp án:** Có thể deadlock vòng. Quy định thứ tự lấy khóa toàn cục và bảo đảm mọi luồng lấy theo cùng thứ tự.

### Bài 8 — Lock bảo vệ visibility?

Một luồng ghi field trong khi giữ lock. Luồng khác đọc field mà không lấy cùng lock. Đường đọc đó có nhận được bảo đảm happens-before từ lock không?

**Đáp án:** Không. Bảo đảm visibility dựa trên cặp unlock và lần lock thành công tiếp theo của cùng khóa. Mọi đường truy cập dữ liệu cần tuân thủ cùng giao thức đồng bộ.

## 16. Ghi nhớ khi áp dụng trong Java hiện đại

**Với `Lock`, hãy lấy khóa trước, đặt code được bảo vệ trong `try` và nhả khóa trong `finally`.** Chỉ nhả khóa sau khi acquire thành công và trong cùng luồng sở hữu. `ReentrantLock` cho phép cùng luồng lấy lại khóa, nhưng mỗi lần lấy thành công vẫn cần một lần `unlock()` tương ứng.

Chọn `lock()` khi phải chờ, `lockInterruptibly()` khi cần hủy việc chờ bằng interruption, `tryLock()` khi có thể bỏ qua thao tác nếu khóa bận và `tryLock(timeout, unit)` khi có giới hạn thời gian. Dùng cùng một lock cho mọi đường truy cập trạng thái cần bảo vệ; giữ vùng khóa ngắn, tránh I/O hoặc chờ Future bên trong và lấy nhiều khóa theo một thứ tự thống nhất.

`Condition.await()` nhả lock trong lúc chờ và lấy lại lock trước khi tiếp tục; luôn kiểm tra predicate trong vòng `while`. `Lock` không phải `AutoCloseable`, nên mẫu `try/finally` vẫn là cách rõ ràng để quản lý vòng đời khóa trong Java hiện đại.
