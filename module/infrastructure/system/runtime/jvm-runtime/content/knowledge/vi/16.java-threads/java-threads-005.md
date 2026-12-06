# Monitor, wait/notify và cơ chế đánh thức luồng

Trong Java, `synchronized` dùng **intrinsic monitor** của một object để bảo vệ vùng dữ liệu dùng chung. Khi một thread không thể tiếp tục vì điều kiện nghiệp vụ chưa thỏa mãn, nó có thể gọi `wait()` trên chính object đang làm monitor. Thread đó tạm nhường monitor và đi vào wait set. Một thread khác thay đổi trạng thái dùng chung rồi gọi `notify()` hoặc `notifyAll()` để báo cho waiter rằng điều kiện có thể đã thay đổi.

`wait/notify` là cơ chế phối hợp giữa các thread dựa trên monitor và một điều kiện được lưu trong dữ liệu ứng dụng. Lệnh `notify()` không trao quyền sở hữu monitor ngay lập tức; thread được đánh thức phải giành lại monitor trước khi tiếp tục. Vì vậy, code đúng luôn kiểm tra điều kiện trong vòng lặp `while`, dùng cùng một monitor để bảo vệ cả điều kiện lẫn thao tác chờ/thông báo, và xử lý interruption có chủ đích.

## 1. Monitor là gì?

### 1.1 Mỗi object có một intrinsic monitor

Mọi object Java đều có thể được dùng làm monitor. Một thread phải sở hữu monitor trước khi thực thi vùng `synchronized` gắn với object đó. Nếu thread khác đang sở hữu cùng monitor, thread mới phải chờ để lấy khóa.

```java
Object lock = new Object();

synchronized (lock) {
    // Chỉ một thread tại một thời điểm sở hữu monitor của lock.
    updateSharedState();
}
```

Monitor gắn với object `lock`, không gắn với tên biến `lock`. Nếu hai biến reference cùng trỏ đến một object thì chúng dùng cùng monitor. Nếu hai object khác nhau, chúng có hai monitor khác nhau dù có cùng kiểu.

### 1.2 Monitor reentrant

Intrinsic monitor có tính reentrant. Thread đang sở hữu monitor có thể vào thêm một vùng `synchronized` khác dùng cùng monitor mà không tự chặn chính nó. JVM theo dõi mức sở hữu lồng nhau và chỉ giải phóng monitor hoàn toàn khi thread thoát đủ các mức đồng bộ.

```java
final class Account {
    private int balance;

    synchronized void deposit(int amount) {
        updateBalance(amount); // Có thể vào lại monitor của this.
    }

    synchronized void updateBalance(int amount) {
        balance += amount;
    }
}
```

`deposit()` đã sở hữu monitor của `this`; khi gọi `updateBalance()`, cùng thread được phép lấy lại monitor đó. Khi `updateBalance()` kết thúc, mức sở hữu lồng bên trong giảm đi nhưng monitor vẫn do `deposit()` giữ.

### 1.3 Synchronized method dùng monitor nào?

| Cách khai báo | Monitor được sử dụng |
|---|---|
| Instance method `synchronized` | Object nhận lời gọi, tức `this`. |
| Static method `synchronized` | Đối tượng `Class` của lớp khai báo method, ví dụ `Account.class`. |
| Block `synchronized (lock)` | Object được biểu thức `lock` tham chiếu tại thời điểm vào block. |

Một static synchronized method và một instance synchronized method của cùng lớp không tự loại trừ nhau vì chúng khóa hai object khác nhau: class mirror và instance.

## 2. Các trạng thái liên quan đến monitor

Khi nhiều thread cạnh tranh một monitor, có thể hình dung monitor có owner, các thread đang chờ vào monitor và các thread đang chờ điều kiện trong wait set.

```mermaid
flowchart TD
    A[Thread muốn vào synchronized] --> B{Monitor có owner?}
    B -- Không --> C[Thread lấy monitor và chạy]
    B -- Có --> D[Chờ lấy monitor / entry contention]
    D --> C
    C --> E{Gọi wait trên cùng monitor?}
    E -- Không --> F[Tiếp tục critical section]
    E -- Có --> G[Nhả monitor và vào wait set]
    G --> H[Thread khác lấy monitor]
    H --> I[Gọi notify hoặc notifyAll]
    I --> J[Waiter được chuyển sang cạnh tranh monitor]
    J --> K[Waiter lấy lại monitor]
    K --> F
    F --> L[Thoát synchronized và nhả monitor]
```

Các tên entry set/contention set là cách giải thích khái niệm. JVM implementation có thể dùng cấu trúc nội bộ khác nhau, nhưng hành vi đồng bộ quan sát được phải tuân thủ đặc tả Java.

### 2.1 `BLOCKED`, `WAITING` và `TIMED_WAITING`

Các trạng thái thread thường thấy trong thread dump:

| Trạng thái | Tình huống thường gặp |
|---|---|
| `BLOCKED` | Thread đang chờ lấy intrinsic monitor do thread khác sở hữu. |
| `WAITING` | Thread gọi `Object.wait()` không timeout, `Thread.join()` không timeout hoặc một thao tác chờ vô thời hạn khác. |
| `TIMED_WAITING` | Thread gọi `wait(timeout)`, `sleep(timeout)`, `join(timeout)` hoặc một thao tác chờ có thời hạn. |
| `RUNNABLE` | Thread đang thực thi hoặc sẵn sàng chạy theo cách JVM biểu diễn trạng thái. |

Một waiter sau khi được `notify()` có thể vẫn chưa chạy được. Nó phải giành lại monitor; nếu monitor còn do notifier hoặc thread khác sở hữu, waiter tiếp tục chờ lấy khóa và có thể xuất hiện là `BLOCKED` trong thread dump.

## 3. `wait()` làm gì?

### 3.1 Điều kiện bắt buộc: thread phải sở hữu monitor

Các method `wait()`, `wait(long)`, `wait(long, int)`, `notify()` và `notifyAll()` thuộc lớp `Object`. Thread gọi chúng phải đang sở hữu intrinsic monitor của đúng object đó.

```java
Object lock = new Object();

synchronized (lock) {
    lock.wait();
}
```

Nếu gọi `lock.wait()` khi không sở hữu monitor của `lock`, JVM ném `IllegalMonitorStateException`.

Lỗi tương tự xảy ra nếu thread đang khóa object A nhưng lại gọi `wait()` hoặc `notify()` trên object B. Quyền sở hữu monitor được kiểm tra theo đúng receiver của method.

### 3.2 `wait()` nhả monitor và vào wait set

Khi thread gọi `lock.wait()` trong lúc đang sở hữu monitor của `lock`, JVM thực hiện về mặt ngữ nghĩa:

1. Thread được thêm vào wait set của object `lock`.
2. Thread nhả toàn bộ quyền sở hữu monitor của `lock`, kể cả các mức sở hữu reentrant.
3. Thread không tiếp tục vùng code sau `wait()` cho đến khi được đánh thức theo một trong các nguyên nhân hợp lệ.
4. Trước khi `wait()` trả về hoặc ném `InterruptedException`, thread phải giành lại monitor của `lock`.
5. Khi tiếp tục, thread khôi phục số mức sở hữu monitor như trước khi gọi `wait()`.

Điểm quan trọng: `wait()` nhả monitor của object được gọi trên, không tự nhả mọi monitor khác mà thread có thể đang giữ. Giữ một monitor khác trong lúc chờ có thể tạo deadlock nếu thread cần đánh thức lại phải lấy monitor đó.

### 3.3 Các lý do khiến `wait()` kết thúc

Một lần `wait()` có thể kết thúc do:

- Một thread khác gọi `notify()` và chọn thread này.
- Một thread khác gọi `notifyAll()` trên cùng object.
- Timeout hết hạn với dạng `wait` có thời hạn.
- Thread bị interrupt.
- Spurious wakeup (đánh thức không do một thông báo ứng dụng cụ thể).

Do spurious wakeup được phép xảy ra, việc `wait()` trả về không chứng minh điều kiện nghiệp vụ đã đúng. Code phải kiểm tra lại predicate sau khi thức dậy.

## 4. `notify()` và `notifyAll()` làm gì?

### 4.1 `notify()` đánh thức một waiter

Thread sở hữu monitor có thể gọi `lock.notify()`. JVM chọn một thread bất kỳ trong wait set của `lock` để đánh thức. Nếu không có thread nào đang chờ, lời gọi không lưu lại một tín hiệu cho lần `wait()` trong tương lai.

`notify()` không chuyển quyền sở hữu monitor ngay lập tức. Thread gọi `notify()` vẫn tiếp tục giữ monitor cho đến khi thoát khỏi vùng đồng bộ hoặc nhả monitor theo cách khác. Waiter được chọn chỉ có thể tiếp tục sau khi giành lại monitor.

### 4.2 `notifyAll()` đánh thức mọi waiter

`lock.notifyAll()` làm tất cả thread đang nằm trong wait set của `lock` đủ điều kiện cạnh tranh lại monitor. Chúng không cùng chạy bên trong critical section; từng thread phải lấy monitor theo cơ chế đồng bộ bình thường.

`notifyAll()` thường phù hợp khi nhiều loại thread chờ các predicate khác nhau trên cùng monitor, hoặc khi không thể bảo đảm `notify()` chọn đúng loại waiter cần tiến triển. Nhược điểm là nhiều thread có thể thức dậy rồi lại thấy điều kiện chưa thỏa mãn và quay về chờ, gây contention hoặc wakeup storm.

### 4.3 Thông báo không phải là một permit được lưu lại

Nếu không có waiter tại thời điểm `notify()` hoặc `notifyAll()`, thông báo không được giữ để cấp cho thread gọi `wait()` sau đó. Vì vậy, code không được dựa vào thứ tự kiểu “gửi notify trước, thread kia sẽ nhận khi bắt đầu wait”.

Thay vào đó, lưu trạng thái điều kiện trong field được bảo vệ bởi monitor. Waiter kiểm tra trạng thái trước khi gọi `wait()`. Nếu điều kiện đã đúng, nó không cần chờ; nếu chưa đúng, nó gọi `wait()` và nhả monitor một cách nguyên tử theo quy tắc của JVM.

## 5. Mẫu đúng: kiểm tra predicate trong vòng lặp `while`

### 5.1 Vì sao không dùng `if`?

Không nên viết:

```java
synchronized (lock) {
    if (!ready) {
        lock.wait();
    }
    useData();
}
```

Đoạn code trên giả định rằng cứ `wait()` trả về thì `ready` đã là `true`. Giả định đó không hợp lệ vì:

- Thread có thể thức dậy do spurious wakeup.
- `notifyAll()` có thể đánh thức nhiều waiter nhưng chỉ một số thread làm điều kiện đúng.
- Thread khác có thể lấy monitor trước và thay đổi trạng thái trước khi waiter giành lại khóa.
- `notify()` có thể chọn một waiter không phải waiter có predicate vừa trở thành đúng.

### 5.2 Dùng `while` để kiểm tra lại điều kiện

Mẫu đúng:

```java
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
    useData();
}
```

Vòng lặp bảo đảm thread chỉ tiếp tục khi predicate được kiểm tra là đúng trong lúc nó đang giữ monitor. Nếu thức dậy mà điều kiện vẫn sai, thread lại gọi `wait()`.

Predicate là điều kiện nghiệp vụ, ví dụ `queue.isEmpty()`, `queue.size() < capacity`, `state == RUNNING` hoặc `result != null`. Predicate phải được đọc và cập nhật dưới cùng một monitor để tránh race condition và lost wakeup.

### 5.3 Publisher và waiter phải dùng cùng monitor

```java
final class OneShotSignal {
    private final Object lock = new Object();
    private boolean ready;
    private String data;

    void publish(String value) {
        synchronized (lock) {
            data = value;
            ready = true;
            lock.notifyAll();
        }
    }

    String await() throws InterruptedException {
        synchronized (lock) {
            while (!ready) {
                lock.wait();
            }
            return data;
        }
    }
}
```

Trong ví dụ:

- `ready` và `data` chỉ được đọc/ghi khi đang giữ `lock`.
- Publisher ghi dữ liệu và cập nhật predicate trước khi thông báo.
- Waiter kiểm tra predicate trong `while` dưới cùng monitor.
- Nếu publisher chạy trước, waiter thấy `ready == true` và không cần chờ; tín hiệu không bị mất vì trạng thái đã được lưu.
- Nếu waiter chạy trước, nó gọi `wait()`, nhả monitor và được publisher đánh thức sau khi publisher cập nhật trạng thái.

## 6. Lost wakeup và cách phòng tránh

### 6.1 Một interleaving sai

Nếu predicate được kiểm tra ngoài monitor, có thể xảy ra tình huống:

1. Thread A kiểm tra `ready == false`.
2. Thread B đặt `ready = true` và gọi `notify()` khi chưa có waiter.
3. Thread A gọi `wait()` sau thông báo.
4. Không còn thread nào gửi thông báo mới; A có thể chờ mãi dù `ready` đã đúng.

Đây là lost wakeup. Vấn đề không nằm ở việc `notify()` hoạt động sai mà ở chỗ kiểm tra predicate và chuyển sang trạng thái chờ không được phối hợp nguyên tử dưới cùng monitor.

### 6.2 Bảo vệ cả predicate và wait/notify bằng một monitor

Mẫu an toàn:

```java
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
}
```

Thread cập nhật phải dùng chính `lock`:

```java
synchronized (lock) {
    ready = true;
    lock.notifyAll();
}
```

Trong lúc waiter kiểm tra `ready` và gọi `wait()`, publisher không thể vào critical section trên cùng monitor. `wait()` thêm thread vào wait set và nhả monitor như một thao tác phối hợp, nên publisher không thể chen vào khoảng trống giữa kiểm tra và đăng ký chờ.

## 7. Ví dụ thực tế: bounded buffer cho producer/consumer

Một bounded buffer có giới hạn số phần tử. Producer phải chờ khi buffer đầy; consumer phải chờ khi buffer rỗng. Cả hai loại thread dùng chung monitor để bảo vệ queue và predicate.

```java
final class BoundedBuffer<E> {
    private final Object[] items;
    private int head;
    private int tail;
    private int count;

    BoundedBuffer(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        this.items = new Object[capacity];
    }

    public synchronized void put(E item) throws InterruptedException {
        while (count == items.length) {
            wait(); // Buffer đầy: nhả monitor và chờ.
        }

        items[tail] = item;
        tail = (tail + 1) % items.length;
        count++;
        notifyAll(); // Có thể đã có consumer chờ buffer không rỗng.
    }

    @SuppressWarnings("unchecked")
    public synchronized E take() throws InterruptedException {
        while (count == 0) {
            wait(); // Buffer rỗng: nhả monitor và chờ.
        }

        E item = (E) items[head];
        items[head] = null;
        head = (head + 1) % items.length;
        count--;
        notifyAll(); // Có thể đã có producer chờ buffer còn chỗ.
        return item;
    }
}
```

### 7.1 Vì sao dùng `notifyAll()` trong ví dụ?

Producer và consumer cùng chờ trên monitor của `this`, nhưng chờ hai predicate khác nhau:

- Producer chờ `count < items.length`.
- Consumer chờ `count > 0`.

Nếu dùng `notify()` một cách tùy tiện, JVM có thể chọn một producer khác thay vì consumer đang cần được đánh thức. Producer được chọn thức dậy, thấy buffer vẫn đầy và quay lại wait; consumer vẫn ngủ dù buffer có dữ liệu. Với nhiều producer/consumer, điều này có thể gây mất tiến triển.

`notifyAll()` đánh thức cả hai nhóm; mỗi thread giành lại monitor rồi kiểm tra predicate của mình. Những thread chưa đủ điều kiện quay lại wait. Đây là cách đơn giản và đúng đắn cho ví dụ dùng chung một wait set.

### 7.2 Khi nào có thể dùng `notify()`?

`notify()` có thể phù hợp nếu:

- Chỉ có một waiter; hoặc
- Mọi waiter đều chờ cùng một predicate tương đương; và
- Bất kỳ waiter nào được chọn cũng có thể tiến triển sau khi giành lại monitor; và
- Thiết kế không phụ thuộc vào thứ tự đánh thức công bằng.

Nếu có nhiều điều kiện chờ độc lập, `notifyAll()` thường an toàn hơn. Với `ReentrantLock` và `Condition`, có thể tách wait queue theo điều kiện như `notEmpty` và `notFull`, từ đó signal đúng nhóm waiter.

## 8. `wait()` có timeout

### 8.1 Các overload

`Object` cung cấp:

```java
wait();
wait(long timeoutMillis);
wait(long timeoutMillis, int nanos);
```

- `wait()` chờ không có timeout.
- `wait(timeoutMillis)` chờ tối đa khoảng thời gian chỉ định; giá trị `0` nghĩa là chờ vô thời hạn.
- `wait(timeoutMillis, nanos)` cho phép thêm độ phân giải nanosecond vào timeout; `nanos` phải nằm trong khoảng hợp lệ của API.

Timeout không bảo đảm thread sẽ chạy đúng tại thời điểm hết hạn. Sau khi timeout, thread vẫn phải giành lại monitor; scheduler và contention có thể làm thời điểm tiếp tục trễ hơn.

### 8.2 Vẫn phải kiểm tra predicate sau timeout

Không nên coi timeout là bằng chứng predicate đã đúng. Mẫu cơ bản:

```java
synchronized (lock) {
    long deadline = System.nanoTime() + timeoutNanos;

    while (!ready) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            return false;
        }

        long millis = remaining / 1_000_000L;
        int nanos = (int) (remaining % 1_000_000L);
        lock.wait(millis, nanos);
    }

    return true;
}
```

Ví dụ giả định `timeoutNanos` là giá trị dương, hợp lệ và không gây tràn khi tính deadline. Trong thư viện thực tế, cần kiểm tra timeout đầu vào và xử lý overflow nếu nhận thời hạn rất lớn. Dùng `System.nanoTime()` để đo thời gian trôi qua vì nó phù hợp cho elapsed time hơn đồng hồ lịch có thể thay đổi.

Vòng `while` vừa xử lý spurious wakeup vừa tính lại thời gian còn lại sau mỗi lần thức dậy. Nếu chỉ gọi `wait(timeout)` lặp lại với toàn bộ timeout ban đầu, tổng thời gian chờ có thể vượt xa giới hạn mong muốn.

## 9. Interruption khi thread đang `wait()`

### 9.1 `wait()` ném `InterruptedException`

Nếu thread đang chờ bị interrupt, `wait()` có thể kết thúc bằng `InterruptedException`. Khi exception được ném, interrupt status của thread bị xóa theo hợp đồng của API. Thread đã giành lại monitor trước khi exception thoát khỏi lời gọi `wait()`.

Vì thế, code xử lý interruption vẫn đang ở trong vùng `synchronized` tương ứng nếu exception được bắt bên trong block. Khi exception được truyền ra ngoài block, monitor được giải phóng khi thoát khỏi block.

### 9.2 Hai cách xử lý phổ biến

Nếu method có thể truyền interruption cho caller:

```java
void awaitWork() throws InterruptedException {
    synchronized (lock) {
        while (!workAvailable) {
            lock.wait();
        }
        processAvailableWork();
    }
}
```

Nếu tầng hiện tại không thể khai báo `throws InterruptedException`, có thể khôi phục interrupt status rồi kết thúc hoặc chuyển sang đường hủy phù hợp:

```java
void awaitWorkSafely() {
    try {
        synchronized (lock) {
            while (!workAvailable) {
                lock.wait();
            }
            processAvailableWork();
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return; // Hủy công việc hoặc truyền tín hiệu dừng theo thiết kế.
    }
}
```

Không nên bắt `InterruptedException` rồi bỏ qua. Làm vậy có thể khiến tầng quản lý không thể dừng worker đúng cách. Chỉ khôi phục interrupt status khi đã bắt exception và không tiếp tục truyền exception cho caller.

## 10. `wait/notify` và Java Memory Model

### 10.1 Monitor cung cấp visibility

JMM định nghĩa rằng một lần unlock monitor happens-before lần lock tiếp theo trên cùng monitor. Điều này bảo đảm dữ liệu được ghi trong critical section có thể được thread khác nhìn thấy sau khi nó lấy lại cùng monitor.

Trong ví dụ publisher/waiter:

1. Publisher ghi `data` và `ready` khi đang giữ `lock`.
2. Publisher gọi `notifyAll()` nhưng vẫn giữ monitor.
3. Publisher thoát synchronized và unlock `lock`.
4. Waiter được đánh thức, cạnh tranh rồi lock lại `lock`.
5. Các lần ghi trước unlock happens-before các thao tác sau lần lock của waiter.

Visibility đến từ quy tắc unlock/lock của monitor, không phải từ việc gọi `notifyAll()` một cách độc lập. Vì vậy, thông báo và predicate cần được đặt trong giao thức đồng bộ đúng.

### 10.2 Không dùng notify để thay thế lưu trạng thái

Thông báo chỉ cho biết predicate có thể đã thay đổi. Nó không mang payload và không lưu lại số lần sự kiện đã xảy ra. Nếu ứng dụng cần đếm sự kiện hoặc truyền nhiều item, hãy lưu chúng trong queue/counter được bảo vệ, rồi dùng wait/notify để báo rằng trạng thái có thể tiến triển.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi `wait()` ngoài synchronized trên đúng object | `IllegalMonitorStateException`. | Gọi khi đang sở hữu monitor của receiver. |
| Gọi `notify()` trên object khác với object waiter đang chờ | Waiter không được đánh thức bởi thông báo đó; có thể lỗi quyền sở hữu monitor. | Dùng cùng một lock object cho predicate, wait và notify. |
| Dùng `if` thay vì `while` | Thread có thể tiếp tục dù predicate vẫn sai. | Kiểm tra predicate trong `while`. |
| Kiểm tra predicate ngoài monitor | Có thể lost wakeup hoặc data race. | Đọc/ghi predicate dưới cùng monitor. |
| Nghĩ notify nhả monitor | Waiter vẫn phải chờ notifier thoát critical section. | Giữ critical section ngắn và hiểu notify không chuyển quyền sở hữu. |
| Chỉ dùng `notify()` với nhiều nhóm waiter | Có thể đánh thức sai nhóm, làm nhóm cần tiến triển vẫn ngủ. | Dùng `notifyAll()` hoặc tách `Condition`. |
| Bắt rồi bỏ qua `InterruptedException` | Worker có thể không dừng khi shutdown. | Truyền exception hoặc khôi phục interrupt status và thoát. |
| Dùng `sleep()` để chờ predicate | Polling gây trễ, tốn CPU và không có visibility tự động. | Dùng wait/notify hoặc abstraction đồng bộ phù hợp. |
| Giữ monitor khác trong lúc wait | Có thể tạo deadlock với thread cần lấy monitor đó để thông báo. | Giảm lock nesting và thiết kế thứ tự khóa nhất quán. |
| Giả định notify có fairness | Một waiter có thể chờ lâu hoặc bị starvation. | Không dựa vào thứ tự; dùng cấu trúc có fairness nếu yêu cầu nghiệp vụ cần. |

## 12. So sánh với các cơ chế chờ và đánh thức khác

| Cơ chế | Có cần monitor/lock? | Có nhả lock khi chờ? | Đặc điểm |
|---|---|---|---|
| `Object.wait()` | Phải sở hữu monitor của object. | Có, nhả monitor của receiver và lấy lại trước khi tiếp tục. | Wait set gắn với từng object; dùng predicate loop. |
| `Object.notify/notifyAll()` | Phải sở hữu monitor của object. | Không nhả monitor ngay tại lời gọi. | Đánh thức một hoặc tất cả waiter trên object. |
| `Thread.sleep()` | Không cần monitor. | Không nhả monitor đang giữ. | Tạm dừng thread trong thời gian; không phối hợp predicate. |
| `Thread.join()` | Không yêu cầu caller sở hữu monitor của thread đích. | API chờ kết thúc thread; không phải cơ chế condition trên monitor ứng dụng. | Chờ một thread kết thúc. |
| `Lock` + `Condition` | Phải giữ lock tương ứng khi await/signal. | `await()` nhả lock và lấy lại trước khi trả về. | Có thể có nhiều condition queue riêng như `notEmpty`/`notFull`. |
| `LockSupport.park/unpark` | Không yêu cầu intrinsic monitor. | Không tự nhả monitor/lock đang giữ. | `unpark` cung cấp tối đa một permit; `park` có thể spurious và cần kiểm tra predicate. |
| `BlockingQueue` | Người dùng không tự quản lý monitor nội bộ. | Được abstraction xử lý. | Thường là lựa chọn đơn giản cho producer/consumer. |

### 12.1 `wait()` khác `sleep()`

```java
synchronized (lock) {
    Thread.sleep(1_000); // Vẫn giữ monitor của lock trong lúc ngủ.
}
```

`Thread.sleep()` không nhả intrinsic monitor. Thread khác muốn vào `synchronized(lock)` vẫn phải chờ. Ngược lại:

```java
synchronized (lock) {
    lock.wait(1_000); // Nhả monitor trong thời gian chờ.
}
```

`wait()` nhả monitor của `lock` để thread khác có thể cập nhật predicate và thông báo.

### 12.2 Khi nào dùng `Condition`?

Nếu một lock có nhiều điều kiện chờ độc lập, `ReentrantLock` cùng nhiều `Condition` có thể biểu đạt rõ hơn:

```java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

final class Buffer<E> {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();
    // Producer await trên notFull, consumer await trên notEmpty.
}
```

Producer có thể `signal()` waiter trên `notEmpty` sau khi thêm phần tử; consumer có thể `signal()` waiter trên `notFull` sau khi lấy phần tử. `Condition.await()` cũng phải nằm trong vòng lặp predicate và có thể ném `InterruptedException`.

### 12.3 Khi nào dùng BlockingQueue?

Với producer/consumer thông thường, `ArrayBlockingQueue`, `LinkedBlockingQueue` hoặc một implementation `BlockingQueue` phù hợp thường an toàn và dễ bảo trì hơn tự viết wait/notify. Tự quản lý monitor hữu ích khi cần hiểu cơ chế nền hoặc phối hợp trạng thái không thể biểu đạt bằng abstraction có sẵn.

## 13. Fairness, starvation và liveness

Intrinsic monitor không cam kết thứ tự lấy khóa công bằng. `notify()` chọn một waiter bất kỳ theo đặc tả; nó không cam kết chọn thread chờ lâu nhất. Ngay cả sau `notifyAll()`, các thread vẫn cạnh tranh monitor và một thread có thể bị trì hoãn bởi contention hoặc lịch lập lịch của hệ điều hành.

Các vấn đề liveness cần lưu ý:

- **Deadlock:** các thread chờ tài nguyên/monitor theo chu trình.
- **Starvation:** một thread liên tục không giành được monitor hoặc không được chọn để tiến triển.
- **Livelock:** thread liên tục phản ứng và đổi trạng thái nhưng không hoàn tất công việc.
- **Missed/lost wakeup:** thông báo xảy ra khi chưa có waiter do predicate và wait không được phối hợp đúng.
- **Wakeup storm:** `notifyAll()` đánh thức nhiều thread nhưng phần lớn không thể tiến triển.

Nếu yêu cầu fairness là một phần của hợp đồng ứng dụng, cân nhắc `ReentrantLock(true)` hoặc abstraction concurrency có chính sách phù hợp. Fair lock có thể giảm throughput và vẫn không bảo đảm mọi dạng starvation bên ngoài lock đều biến mất.

## 14. Chẩn đoán wait/notify bằng thread dump và JFR

### 14.1 Thread dump

Trên HotSpot, có thể lấy thread dump:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Khi đọc output, chú ý:

- Thread nào đang ở `Object.wait()` và chờ object monitor nào.
- Thread nào đang `BLOCKED` để lấy monitor.
- Thread nào đang giữ monitor cần thiết.
- Nhiều thread có cùng stack trace chờ một điều kiện hoặc một khóa không.
- Có chu trình deadlock được JVM phát hiện không.

Một thread trong `Object.wait()` đã nhả monitor của object đó. Một thread `BLOCKED` đang chờ lấy monitor; hai trạng thái này có ý nghĩa khác nhau.

### 14.2 Java Flight Recorder

JFR có thể ghi nhận monitor wait/contended, thread park, thread state, CPU sample và các sự kiện runtime khác tùy JDK/settings. Có thể bắt đầu recording:

```bash
jcmd <pid> JFR.start name=threads settings=profile duration=60s filename=threads.jfr
```

Phân tích bằng Java Mission Control để xem thread nào chờ monitor, thời lượng chờ và stack trace liên quan. JFR bổ sung góc nhìn theo thời gian; thread dump là snapshot tại một thời điểm.

### 14.3 Quy trình điều tra một waiter không tiến triển

1. Lấy ít nhất một thread dump; nếu sự cố không ổn định, lấy nhiều dump cách nhau một khoảng thời gian.
2. Xác định thread đang `WAITING`, `TIMED_WAITING` hay `BLOCKED`.
3. Xác định object monitor mà thread đang chờ hoặc cần lấy.
4. Tìm thread sở hữu monitor và đọc stack trace của nó.
5. Kiểm tra predicate được bảo vệ bởi monitor có được cập nhật đúng không.
6. Xác minh notifier có dùng đúng object/monitor và có gọi notify sau khi thay đổi trạng thái không.
7. Kiểm tra vòng `while`, interruption, timeout và các đường thoát khi shutdown.
8. Nếu cần, dùng JFR để xác định thời lượng monitor contention/wait và tương quan với latency ứng dụng.

## 15. Nguyên tắc thiết kế giao thức wait/notify

- Dùng một object lock rõ ràng, thường là `private final Object lock` để không cho code bên ngoài tùy tiện khóa.
- Mọi field tạo nên predicate phải được bảo vệ bởi cùng monitor hoặc một giao thức đồng bộ được định nghĩa rõ.
- Waiter luôn kiểm tra predicate trong `while`.
- Notifier cập nhật trạng thái trước khi gọi `notify`/`notifyAll` và vẫn giữ monitor trong toàn bộ thao tác.
- Chọn `notifyAll()` nếu nhiều nhóm waiter dùng chung wait set và không thể chứng minh `notify()` sẽ đánh thức đúng nhóm.
- Giữ critical section ngắn; không gọi I/O hoặc code không kiểm soát khi đang giữ monitor nếu có thể tránh.
- Xử lý `InterruptedException` như tín hiệu hủy/chấm dứt có ý nghĩa.
- Với timeout, dùng deadline dựa trên `System.nanoTime()` và tính lại thời gian còn lại sau mỗi lần thức dậy.
- Không dựa vào fairness hoặc thứ tự đánh thức của intrinsic monitor.
- Ưu tiên `BlockingQueue`, `Semaphore`, `CountDownLatch`, `Condition` hoặc API cấp cao khi chúng biểu đạt trực tiếp nhu cầu.

## 16. Những điểm cần ghi nhớ

- `synchronized` lấy intrinsic monitor của object; monitor reentrant với thread đang sở hữu.
- `wait()` chỉ được gọi khi thread sở hữu monitor của đúng receiver; nếu không sẽ có `IllegalMonitorStateException`.
- `wait()` thêm thread vào wait set và nhả toàn bộ quyền sở hữu monitor của receiver; trước khi trả về hoặc ném `InterruptedException`, thread phải lấy lại monitor.
- `notify()` chọn một waiter bất kỳ; `notifyAll()` làm mọi waiter đủ điều kiện cạnh tranh lại monitor.
- `notify()` không nhả monitor và không lưu permit nếu chưa có waiter.
- Waiter phải kiểm tra predicate trong `while`, không dùng `if`, vì spurious wakeup và trạng thái có thể thay đổi trước khi lấy lại monitor.
- Predicate, thao tác chờ và thông báo phải dùng cùng monitor để tránh lost wakeup và data race.
- Visibility đến từ quy tắc unlock/lock của cùng monitor; lời gọi notify riêng lẻ không thay thế giao thức đồng bộ.
- `wait()` nhả monitor; `sleep()` không nhả monitor. `join`, `Condition` và `park/unpark` có semantics khác nhau.
- Interruption làm `wait()` ném `InterruptedException` và xóa interrupt status; không nên nuốt tín hiệu này.
- Dùng `notifyAll()` khi nhiều loại waiter dùng chung wait set; cân nhắc `Condition` riêng hoặc `BlockingQueue` cho producer/consumer.
- Thread dump và JFR giúp phân biệt waiter đang chờ điều kiện với thread đang chờ lấy monitor.

Khi thiết kế cơ chế đánh thức luồng, hãy bắt đầu từ predicate nghiệp vụ: điều kiện nào cho phép thread tiếp tục, dữ liệu nào bảo đảm điều kiện đó và monitor nào bảo vệ dữ liệu. Sau đó đặt kiểm tra predicate trong `while`, dùng `wait()` để nhả đúng monitor và thông báo sau khi cập nhật trạng thái. Cách tổ chức này tránh lost wakeup, xử lý được spurious wakeup và tạo visibility đúng theo Java Memory Model.
