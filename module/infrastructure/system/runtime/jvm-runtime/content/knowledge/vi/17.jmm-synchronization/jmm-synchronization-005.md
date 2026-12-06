# `synchronized`, monitor và bảo đảm khi vào/ra vùng bảo vệ

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích monitor là cơ chế đồng bộ gắn với object và cách `synchronized` sử dụng monitor đó.
- Phân biệt synchronized instance method, static method và synchronized block.
- Mô tả mutual exclusion, tính reentrant và quá trình lấy/nhả monitor.
- Giải thích quan hệ happens-before giữa thao tác unlock và lần lock tiếp theo trên cùng monitor.
- Nhận diện vì sao `synchronized` vừa bảo vệ atomicity của vùng code vừa bảo đảm visibility của dữ liệu chia sẻ.
- Sử dụng `wait()`, `notify()` và `notifyAll()` đúng với điều kiện bảo vệ và monitor ownership.
- Phát hiện race condition, lock contention, deadlock và các lỗi do chọn monitor không phù hợp.
- Đọc bytecode, thread dump và JFR để điều tra vấn đề đồng bộ trong JVM.

## 1. Vì sao cần vùng bảo vệ?

Khi nhiều thread cùng truy cập dữ liệu mutable, một thao tác ở cấp Java có thể gồm nhiều bước đọc, tính toán và ghi. Nếu các bước đó xen kẽ giữa các thread, chương trình có thể tạo ra kết quả sai dù mỗi lệnh riêng lẻ hợp lệ.

Ví dụ, `count++` thường cần đọc giá trị hiện tại, cộng một rồi ghi lại. Hai thread cùng thực hiện có thể đọc cùng một giá trị trước khi thread nào ghi kết quả. Một lần tăng bị mất:

```java
final class Counter {
    private int count;

    void increment() {
        count++;
    }

    int value() {
        return count;
    }
}
```

Nếu hai thread gọi `increment()` đồng thời, kết quả cuối có thể nhỏ hơn số lần gọi. Đây là race condition: kết quả phụ thuộc vào thứ tự xen kẽ thực thi không được kiểm soát.

`synchronized` cung cấp một cơ chế khóa monitor để giới hạn vùng code chỉ cho một thread sở hữu monitor thực thi tại một thời điểm. Nó cũng thiết lập quan hệ bộ nhớ để các thread đồng bộ qua cùng monitor nhìn thấy những ghi dữ liệu được công bố trước đó.

## 2. Monitor là gì?

Trong Java, mỗi object có thể được dùng làm monitor. Một monitor có khái niệm quyền sở hữu: tại một thời điểm, tối đa một thread sở hữu monitor để thực thi vùng `synchronized` bảo vệ bởi monitor đó.

Khi một thread đi vào `synchronized (lock)`:

1. Thread phải lấy được monitor của object `lock`.
2. Nếu monitor đang do thread khác giữ, thread hiện tại phải chờ.
3. Khi lấy được monitor, thread trở thành owner và thực thi vùng bảo vệ.
4. Khi rời vùng `synchronized`, monitor được nhả, kể cả khi block kết thúc do exception.

```mermaid
flowchart TD
    A[Thread muon vao synchronized] --> B{Monitor dang co owner?}
    B -->|Co| C[Cho monitor duoc nha]
    C --> B
    B -->|Khong| D[Lay monitor / tro thanh owner]
    D --> E[Thuc thi vung bao ve]
    E --> F[Thoat block hoac method]
    F --> G[Nha monitor]
    G --> H[Thread khac co the lay monitor]
```

Monitor gắn với identity của object. Hai vùng `synchronized` chỉ loại trừ lẫn nhau nếu chúng khóa cùng một object monitor. Hai object khác nhau tạo hai monitor khác nhau, dù chúng có `equals()` trả về `true`.

## 3. Ba cách dùng `synchronized`

### 3.1. Synchronized instance method

Khai báo `synchronized` trên một instance method tương đương với việc method lấy monitor của `this` trong suốt thời gian thực thi:

```java
final class Account {
    private long balance;

    public synchronized void deposit(long amount) {
        balance += amount;
    }

    public synchronized long balance() {
        return balance;
    }
}
```

Hai thread gọi synchronized method trên cùng một instance `Account` sẽ cạnh tranh cùng monitor `this`. Nếu gọi trên hai instance khác nhau, mỗi instance có monitor riêng và các lời gọi có thể chạy đồng thời.

Điểm cần nhớ: khóa bảo vệ theo object, không theo tên class hoặc tên method. Một synchronized method và một synchronized block dùng `this` có thể loại trừ lẫn nhau vì cùng monitor.

### 3.2. Synchronized static method

Synchronized static method lấy monitor của object `Class` tương ứng:

```java
final class Configuration {
    private static String endpoint;

    public static synchronized void setEndpoint(String value) {
        endpoint = value;
    }

    public static synchronized String endpoint() {
        return endpoint;
    }
}
```

Monitor ở đây tương đương `Configuration.class`, không phải monitor của một instance `Configuration`. Hai static synchronized method trong cùng class sử dụng cùng class monitor. Một instance synchronized method khóa `this`, vì vậy không tự động loại trừ với static synchronized method.

### 3.3. Synchronized block

Synchronized block cho phép chọn monitor và giới hạn phạm vi khóa:

```java
final class Inventory {
    private final Object lock = new Object();
    private int available;

    void reserve(int quantity) {
        synchronized (lock) {
            if (available < quantity) {
                throw new IllegalStateException("Insufficient inventory");
            }
            available -= quantity;
        }
    }
}
```

Chỉ phần code bên trong block giữ monitor. Các thao tác độc lập có thể đặt ngoài block để giảm thời gian khóa. Một lock object riêng, `private final`, thường giúp tránh code bên ngoài vô tình khóa cùng object.

### 3.4. So sánh nhanh

| Cách khai báo | Monitor được khóa | Phạm vi giữ monitor |
|---|---|---|
| `synchronized` instance method | `this` | Toàn bộ method |
| `static synchronized` method | `SomeClass.class` | Toàn bộ method |
| `synchronized (lock)` block | Object được chỉ định | Chỉ block |

## 4. Mutual exclusion và reentrancy

### 4.1. Mutual exclusion

Mutual exclusion bảo đảm chỉ owner hiện tại có thể thực thi vùng code đồng bộ hóa bởi cùng monitor. Thread khác muốn vào vùng đó phải chờ.

```java
final class SafeCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int value() {
        return count;
    }
}
```

Vì cả `increment()` và `value()` khóa cùng monitor `this`, thao tác đọc không xen vào giữa vùng cập nhật được bảo vệ. Nếu mọi đường đọc/ghi dữ liệu mutable đều dùng cùng monitor, trạng thái được bảo vệ nhất quán.

### 4.2. Monitor có tính reentrant

Monitor Java là reentrant: thread đang sở hữu monitor có thể lấy lại chính monitor đó khi gọi method hoặc block synchronized lồng nhau. Nó không tự deadlock khi một thread gọi lại synchronized method trên cùng object.

```java
final class Tree {
    synchronized void visit() {
        update();
    }

    synchronized void update() {
        // Cung thread da so huu monitor cua this.
    }
}
```

Thread gọi `visit()` đã sở hữu monitor `this`. Khi gọi `update()`, nó có thể vào tiếp vì cùng owner. JVM quản lý mức reentrancy và chỉ nhả monitor hoàn toàn khi số lần vào tương ứng đã được cân bằng bằng các lần thoát.

Reentrancy không có nghĩa thread khác cũng được vào. Nó chỉ cho phép owner hiện tại tái nhập monitor.

## 5. `synchronized` và Java Memory Model

### 5.1. Mutual exclusion chưa phải toàn bộ câu chuyện

Một chương trình concurrent cần hai loại bảo đảm:

- **Atomicity ở mức vùng code:** thao tác được bảo vệ không bị thread khác cùng monitor xen vào.
- **Visibility/ordering:** thread sau khi lấy cùng monitor nhìn thấy các ghi được thread trước công bố trước khi nhả monitor.

Nếu chỉ khóa khi ghi nhưng đọc không dùng cùng cơ chế đồng bộ, code có thể vẫn có data race và không có visibility guarantee cần thiết.

### 5.2. Happens-before giữa unlock và lock

Theo Java Memory Model, một hành động unlock trên monitor happens-before mọi hành động lock tiếp theo trên chính monitor đó.

Ví dụ:

```java
final class SharedState {
    private final Object lock = new Object();
    private int value;

    void write() {
        synchronized (lock) {
            value = 42;
        } // unlock
    }

    int read() {
        synchronized (lock) {
            return value;
        } // lock trước khi đọc
    }
}
```

Nếu thread A ghi `value = 42` trong vùng khóa rồi nhả `lock`, thread B sau đó lấy cùng `lock` trước khi đọc sẽ nhìn thấy ghi đó. Quan hệ happens-before cung cấp visibility và ordering theo JMM.

```mermaid
flowchart LR
    A[Thread A: value = 42] --> B[Thread A: unlock lock]
    B -->|happens-before| C[Thread B: lock lock]
    C --> D[Thread B: doc value]
```

Quan hệ này cần cùng monitor. Nếu thread A ghi dưới `lockA`, còn thread B đọc dưới `lockB`, chỉ vì cả hai block đều có từ khóa `synchronized` không tạo ra quan hệ happens-before giữa chúng.

### 5.3. Mọi đường truy cập phải tuân thủ cùng giao thức

Một lỗi thường gặp là chỉ bảo vệ một số method:

```java
final class UnsafeState {
    private final Object lock = new Object();
    private int value;

    void write() {
        synchronized (lock) {
            value = 10;
        }
    }

    int read() {
        return value; // khong khoa cung monitor
    }
}
```

`read()` không tham gia giao thức đồng bộ. Không có happens-before từ unlock của `write()` đến thao tác đọc này chỉ vì nó chạy sau theo thời gian thực trong một lần quan sát. Nếu dữ liệu chia sẻ cần được bảo vệ bằng monitor, hãy bảo vệ mọi lần đọc/ghi bằng cùng monitor hoặc chọn một cơ chế khác có semantics rõ ràng.

### 5.4. Synchronized bảo đảm visibility, không tự biến mọi thao tác thành atomic

Một vùng synchronized là mutual exclusion đối với thread dùng cùng monitor. Nó không tự bảo vệ code bên ngoài vùng đó, object con bị chia sẻ qua đường khác hoặc thao tác trong native library không tuân theo giao thức.

Ví dụ, trả một mutable object ra ngoài sau khi nhả khóa có thể cho phép caller sửa nó mà không lấy monitor. Muốn duy trì invariant, hãy giữ encapsulation, trả snapshot/immutable value hoặc cung cấp API thao tác được đồng bộ hóa.

## 6. Vì sao `synchronized` không chỉ là “khóa một dòng code”?

Compiler và JVM triển khai semantics monitor bằng các cơ chế bytecode/runtime. Với synchronized block, bytecode thường có `monitorenter` và `monitorexit`. Compiler phải bảo đảm monitor được nhả trên mọi đường thoát, kể cả khi có exception, thường bằng cấu trúc xử lý exception phù hợp.

Synchronized method được đánh dấu bằng cờ `ACC_SYNCHRONIZED` trong method access flags của class file. JVM áp dụng semantics monitor khi method được gọi; bytecode method không nhất thiết chứa cặp `monitorenter`/`monitorexit` tường minh.

Có thể xem bytecode bằng:

```bash
javac Example.java
javap -c -v Example
```

Trong output, tìm `monitorenter`, `monitorexit` ở synchronized block hoặc `ACC_SYNCHRONIZED` ở method. Đây là cách quan sát class file; cách JVM hiện thực monitor ở mức native/runtime là chi tiết implementation.

### 6.1. Monitor implementation có thể thay đổi

JVM có thể tối ưu locking bằng các kỹ thuật runtime như fast path, lightweight locking, inflation hoặc monitor structure nội bộ. Các thuật ngữ và chi tiết thay đổi theo phiên bản HotSpot, collector, kiến trúc và cấu hình.

Ứng dụng chỉ nên dựa vào contract của Java: mutual exclusion, reentrancy và happens-before. Không nên phụ thuộc vào object header, bit layout, số byte monitor hay giả định mọi lần vào `synchronized` đều gọi kernel mutex.

## 7. `wait()`, `notify()` và monitor wait set

### 7.1. `wait()` chỉ gọi được khi sở hữu monitor

`Object.wait()` phải được gọi khi thread đang sở hữu monitor của object đó. Nếu không, JVM ném `IllegalMonitorStateException`.

Khi gọi `wait()`:

1. Thread phải đang giữ monitor của object.
2. Thread được đưa vào wait set của object.
3. Thread nhả các lần sở hữu monitor của object đó và chờ.
4. Khi được notify, timeout hoặc interrupt, thread trở thành ứng viên tiếp tục.
5. Trước khi `wait()` trả về hoặc ném `InterruptedException`, thread phải lấy lại monitor.

`wait()` không nhả những monitor khác mà thread đang giữ. Vì vậy, chờ trong khi giữ nhiều khóa có thể tạo deadlock hoặc làm thread khác bị chặn.

### 7.2. `notify()` không chuyển monitor ngay lập tức

`notify()` đánh thức một thread đang chờ trong wait set của object; lựa chọn waiter không được bảo đảm công bằng. `notifyAll()` đánh thức tất cả waiter trên object đó. Các thread được đánh thức phải cạnh tranh để lấy lại monitor trước khi tiếp tục.

Thread gọi `notify()` vẫn giữ monitor cho đến khi rời vùng synchronized. Do đó waiter không chạy tiếp ngay tại dòng `notify()`.

### 7.3. Luôn kiểm tra điều kiện trong vòng lặp

Mẫu đúng:

```java
final class Mailbox {
    private final Object lock = new Object();
    private Message message;

    void put(Message next) throws InterruptedException {
        synchronized (lock) {
            while (message != null) {
                lock.wait();
            }
            message = next;
            lock.notifyAll();
        }
    }

    Message take() throws InterruptedException {
        synchronized (lock) {
            while (message == null) {
                lock.wait();
            }
            Message result = message;
            message = null;
            lock.notifyAll();
            return result;
        }
    }
}
```

Vòng `while` là cần thiết vì:

- Java cho phép spurious wakeup: thread có thể tỉnh dậy mà không có notify tương ứng.
- Một thread khác có thể thay đổi điều kiện trước khi waiter lấy lại monitor.
- `notifyAll()` có thể đánh thức nhiều thread nhưng chỉ một số thread có thể tiếp tục thỏa điều kiện.

### 7.4. Chọn `notify()` hay `notifyAll()`

`notify()` có thể phù hợp khi chỉ có một loại waiter hoặc bất kỳ waiter nào được đánh thức đều có thể tiến triển. Với nhiều loại điều kiện hoặc nhiều nhóm waiter, `notifyAll()` thường an toàn hơn vì không vô tình đánh thức nhầm một waiter không thể xử lý sự kiện.

`notifyAll()` có thể tạo nhiều thread cạnh tranh monitor và làm tăng contention. Hãy chọn theo predicate và cấu trúc producer/consumer; với hệ thống mới, `BlockingQueue`, `Condition` hoặc primitive concurrency chuyên dụng thường giúp diễn đạt giao thức rõ hơn.

## 8. Những gì monitor không bảo đảm

### 8.1. Không bảo đảm fairness

Java monitor không cung cấp bảo đảm FIFO hoặc công bằng cho thread đang chờ. Khi monitor được nhả, thread nào lấy được tiếp theo phụ thuộc runtime và scheduler. Nếu fairness là yêu cầu quan trọng, xem xét `ReentrantLock(true)` và đánh giá chi phí của fairness.

### 8.2. Không hỗ trợ timeout hoặc interruptible lock acquisition trực tiếp

Thread chờ vào intrinsic monitor không có API tương đương `tryLock(timeout)` hoặc `lockInterruptibly()`. Nếu cần timeout, thử lấy khóa hoặc hủy chờ theo interrupt, `Lock` như `ReentrantLock` có thể phù hợp hơn.

### 8.3. Không tự giải quyết deadlock

Nếu thread A giữ lock X và chờ lock Y, còn thread B giữ lock Y và chờ lock X, hai thread có thể deadlock. `synchronized` không tự phát hiện và phá vỡ mọi chu trình khóa.

Một quy tắc phổ biến là quy định thứ tự lấy khóa nhất quán:

```java
void transfer(Account from, Account to, long amount) {
    Account first = from.id() < to.id() ? from : to;
    Account second = first == from ? to : from;

    synchronized (first) {
        synchronized (second) {
            from.withdraw(amount);
            to.deposit(amount);
        }
    }
}
```

Ví dụ dùng thứ tự ID để mọi thread lấy monitor theo cùng thứ tự. Trong production, cần xử lý trường hợp hai tham chiếu cùng một account và định nghĩa invariant nghiệp vụ phù hợp; ý chính là thứ tự khóa phải nhất quán trên tất cả đường code.

## 9. Chọn monitor và giới hạn vùng bảo vệ

### 9.1. Ưu tiên lock object riêng, private và final

```java
private final Object lock = new Object();
```

Lock riêng giúp code bên ngoài không thể lấy cùng monitor một cách vô tình. Tránh khóa trên:

- String literal hoặc object có thể được intern/chia sẻ rộng.
- Wrapper object có thể được cache.
- Collection hoặc object public được caller giữ.
- `this` trong class mà nhiều caller có thể đồng bộ trực tiếp, nếu điều đó không phải chủ đích.

Instance synchronized method khóa `this` theo semantics của ngôn ngữ. Điều này phù hợp nếu class kiểm soát việc chia sẻ instance; nếu không, một private lock có thể giúp encapsulation tốt hơn.

### 9.2. Giữ critical section ngắn

Không thực hiện network I/O, file I/O, sleep, gọi callback không tin cậy hoặc thao tác có thời gian không xác định khi đang giữ monitor nếu có thể tránh. Các hoạt động này kéo dài thời gian giữ khóa và làm thread khác chờ.

Một cách thiết kế là lấy snapshot dưới lock, xử lý bên ngoài lock rồi khóa lại để cập nhật nếu invariant cho phép. Cần cẩn trọng với dữ liệu có thể thay đổi giữa hai giai đoạn; tối ưu lock scope không được làm mất tính đúng đắn.

### 9.3. Không chia nhỏ lock trước khi đo

Một lock lớn có thể gây contention nhưng giữ invariant đơn giản. Chia thành nhiều lock có thể tăng concurrency, đồng thời tạo thêm thứ tự khóa, deadlock risk và độ phức tạp. Dùng thread dump/JFR để xác định monitor thực sự nóng trước khi thay đổi.

## 10. `synchronized` và các primitive khác

| Cơ chế | Điểm mạnh | Cần cân nhắc |
|---|---|---|
| `synchronized` | Cú pháp đơn giản, tự nhả monitor khi thoát block/method, reentrant, có happens-before | Không có timeout/try-lock/fairness API |
| `ReentrantLock` | `tryLock`, timeout, interruptible acquisition, tùy chọn fairness, nhiều `Condition` | Phải unlock trong `finally`; code quản lý lifecycle khóa rõ ràng |
| `ReadWriteLock` | Có thể cho nhiều reader đồng thời và writer độc quyền | Chi phí, fairness và workload read/write quyết định hiệu quả |
| Atomic classes / VarHandle | CAS và thao tác nguyên tử trên biến cụ thể | Không tự bảo vệ invariant nhiều biến hoặc nhiều bước phức tạp |
| Concurrent collections | Cung cấp semantics concurrency cho thao tác collection | Cần hiểu consistency và atomicity của từng operation |

Không có quy tắc rằng `ReentrantLock` luôn nhanh hơn `synchronized`. HotSpot tối ưu monitor rất nhiều; hãy chọn theo semantics cần có và đo trên workload thực tế.

## 11. Chẩn đoán monitor bằng thread dump

### 11.1. Lấy thread dump

Trên HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Thread dump có thể hiển thị thread state, stack trace, monitor đang chờ/đang giữ và ownable synchronizer tùy công cụ/JDK.

### 11.2. Nhận diện monitor contention

Ví dụ minh họa:

```text
"worker-2" BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.acme.Cache.refresh(Cache.java:42)
    - waiting to lock <0x00000007aabbccdd>

"worker-1" RUNNABLE
   java.lang.Thread.State: RUNNABLE
    at com.acme.Cache.rebuild(Cache.java:88)
    - locked <0x00000007aabbccdd>
```

Hai dòng khóa có cùng monitor ID: `worker-2` chờ monitor mà `worker-1` đang giữ. Đây là bằng chứng contention, nhưng chưa đủ kết luận deadlock. Hãy xem `worker-1` đang làm gì trong vùng khóa và lấy dump tiếp theo để xác định nó có tiến triển không.

### 11.3. Phân biệt contention và deadlock

- **Contention:** nhiều thread tranh cùng monitor; owner vẫn có thể hoàn tất và nhả khóa.
- **Deadlock:** tồn tại chu trình chờ tài nguyên; các thread trong chu trình không thể tiến triển nếu không có can thiệp.

Nếu dump có `Found one Java-level deadlock`, JVM đã nhận diện một chu trình deadlock Java. Deadlock liên quan native library hoặc tài nguyên bên ngoài có thể không được nhận diện đầy đủ bằng cơ chế này.

Lấy nhiều dump cách nhau một khoảng ngắn giúp xác định monitor owner, stack và chu trình có giữ nguyên hay không.

## 12. Java Flight Recorder và monitor events

JFR có thể ghi nhận monitor contention và hoạt động wait. Các event thường cần xem, tùy JDK/settings:

| Event | Ý nghĩa |
|---|---|
| `jdk.JavaMonitorEnter` | Thread chờ để lấy intrinsic monitor; event có thể được ghi theo ngưỡng/setting |
| `jdk.JavaMonitorWait` | Hoạt động `Object.wait()` và thời gian chờ liên quan |
| `jdk.ThreadPark` | Thread park, thường liên quan `LockSupport` và synchronizer |
| `jdk.ExecutionSample` | Stack sample giúp xác định CPU hot path của thread giữ monitor |

Bắt đầu recording ngắn:

```bash
jcmd <pid> JFR.start name=monitor-diagnosis settings=profile duration=60s filename=monitor.jfr
```

Sau đó mở `monitor.jfr` trong Java Mission Control, lọc monitor events theo class, thread và stack trace. Event threshold và trường dữ liệu phụ thuộc JDK/settings; không thấy event không nhất thiết chứng minh không có contention nếu recording không bật hoặc threshold loại bỏ event ngắn.

JFR giúp tìm thời gian chờ và call path; thread dump cung cấp snapshot về owner/waiter; cả hai nên được đối chiếu với latency và throughput.

## 13. Các lỗi thiết kế thường gặp

### 13.1. Đọc không khóa, ghi có khóa

Một field được ghi dưới synchronized nhưng đọc ngoài khóa có thể tạo data race. Hãy bảo vệ cả đọc và ghi bằng cùng monitor, hoặc dùng `volatile`/atomic nếu semantics đơn giản và phù hợp.

### 13.2. Khóa trên object có thể bị code ngoài kiểm soát

Nếu dùng `synchronized (publicObject)`, code bên ngoài có thể khóa object đó và làm ứng dụng bị chặn ngoài dự kiến. Dùng private lock để giữ quyền kiểm soát monitor.

### 13.3. Gọi callback khi đang giữ monitor

Callback có thể gọi ngược vào component, lấy khóa khác hoặc thực hiện I/O. Điều này mở rộng lock graph và tăng nguy cơ deadlock. Nếu có thể, chụp dữ liệu cần thiết dưới lock rồi gọi callback sau khi nhả monitor.

### 13.4. Dùng `wait()` mà không có predicate loop

Nếu dùng `if` thay vì `while`, thread có thể tiếp tục dù điều kiện không còn đúng hoặc tỉnh dậy giả. Luôn kiểm tra lại predicate dưới cùng monitor.

### 13.5. `notify()` nhầm nhóm waiter

Nếu nhiều loại waiter dùng chung một monitor wait set, `notify()` có thể đánh thức một thread không thể tiến triển trong khi waiter phù hợp vẫn ngủ. Xem xét `notifyAll()`, tách điều kiện hoặc dùng `Condition`/blocking abstraction.

## 14. Quy trình thiết kế và kiểm tra vùng bảo vệ

1. **Xác định invariant:** dữ liệu nào phải luôn nhất quán khi nhiều thread truy cập?
2. **Chọn monitor:** xác định object lock ổn định, có quyền sở hữu rõ và không bị code ngoài khóa tùy ý.
3. **Bao phủ mọi đường truy cập:** đọc, ghi và thao tác nhiều bước phải dùng cùng giao thức.
4. **Giới hạn critical section:** chỉ giữ lock quanh phần cần bảo vệ; tránh I/O và callback không kiểm soát.
5. **Kiểm tra lồng nhau:** ghi lại thứ tự lấy nhiều lock và bảo đảm thứ tự nhất quán.
6. **Dùng wait/notify đúng predicate:** wait trong vòng lặp, notify sau khi cập nhật trạng thái dưới monitor.
7. **Kiểm thử concurrency:** dùng nhiều thread, lặp đủ lâu và xác nhận invariant; không chỉ test tuần tự.
8. **Quan sát production:** dùng thread dump/JFR để tìm monitor contention hoặc deadlock.
9. **Đo trước/sau:** so sánh throughput, tail latency, CPU và thời gian chờ sau thay đổi.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| `synchronized` khóa method theo class bất kể instance | Instance method khóa `this`; static method khóa object `Class` |
| Hai synchronized block luôn loại trừ nhau | Chỉ loại trừ nếu chúng dùng cùng monitor object |
| Monitor không reentrant | Thread owner có thể lấy lại cùng monitor khi gọi synchronized lồng nhau |
| `synchronized` chỉ bảo vệ atomicity | Nó còn tạo happens-before và visibility khi dùng cùng monitor |
| Ghi có khóa là đủ, đọc không cần khóa | Đọc ngoài giao thức có thể vẫn là data race |
| `wait()` giống `sleep()` | `wait()` nhả monitor của object; `sleep()` không nhả monitor |
| `notify()` chuyển monitor cho waiter ngay | Waiter phải cạnh tranh và lấy lại monitor sau khi notifier nhả |
| `notify()` luôn đánh thức thread phù hợp | Lựa chọn waiter không có bảo đảm phù hợp với predicate của ứng dụng |
| Thread `BLOCKED` nghĩa là deadlock | Nó có thể chỉ đang chờ một critical section bình thường |
| Mọi synchronized đều gọi kernel lock | JVM có thể dùng fast path và tối ưu locking; chi tiết phụ thuộc implementation |
| `synchronized` luôn chậm hơn `ReentrantLock` | Hiệu năng phụ thuộc JVM, workload và semantics; cần đo |

## 16. Tự kiểm tra sau bài học

1. Synchronized instance method và static synchronized method khóa những object nào?
2. Vì sao hai synchronized block trên hai object khác nhau không loại trừ nhau?
3. Monitor reentrant có ý nghĩa gì khi một synchronized method gọi synchronized method khác trên cùng object?
4. Phát biểu quan hệ happens-before giữa unlock và lock trên cùng monitor.
5. Vì sao chỉ khóa thao tác ghi nhưng đọc ngoài khóa vẫn có thể tạo data race?
6. Khi `Object.wait()` được gọi, monitor nào được nhả và thread cần làm gì trước khi tiếp tục?
7. Vì sao cần dùng `while` thay vì `if` quanh `wait()`?
8. `notify()` và `notifyAll()` khác nhau thế nào? Khi nào `notifyAll()` hữu ích?
9. Phân biệt monitor contention và deadlock trong thread dump.
10. Khi nào `ReentrantLock` phù hợp hơn intrinsic monitor?

## Ghi nhớ

`synchronized` dùng monitor của object để bảo đảm mutual exclusion và thiết lập happens-before giữa lần nhả khóa với lần lấy khóa tiếp theo trên cùng monitor. Instance method khóa `this`, static method khóa object `Class`, còn synchronized block khóa object được chỉ định. Monitor reentrant cho phép owner gọi synchronized code lồng nhau; JVM tự nhả monitor khi rời vùng bảo vệ, kể cả do exception. `wait()` nhả monitor của object và phải được dùng với predicate loop; `notify()` chỉ đánh thức waiter, không trao monitor ngay lập tức. Chọn lock riêng, bảo vệ mọi đường đọc/ghi theo cùng giao thức, giữ critical section ngắn và dùng thread dump/JFR để phân biệt contention với deadlock trước khi tối ưu.
