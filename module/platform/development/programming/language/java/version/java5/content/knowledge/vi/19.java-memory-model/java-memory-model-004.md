# Quan hệ happens-before của khóa monitor

## 1. Vì sao khóa monitor liên quan đến khả năng nhìn thấy dữ liệu?

Trong Java đa luồng, hai thread có thể cùng truy cập một đối tượng. Một thread ghi dữ liệu, thread khác đọc dữ liệu. Nếu chỉ dựa vào thứ tự câu lệnh trong source code, ta có thể nghĩ rằng thread đọc luôn nhìn thấy giá trị mà thread ghi đã đặt trước đó. Nhưng trình biên dịch, JIT và CPU được phép tối ưu thứ tự thực thi trong những giới hạn của Java Memory Model (JMM). Khi không có quan hệ đồng bộ phù hợp, chương trình có thể có *data race* và thread đọc không được bảo đảm quan sát trạng thái mong đợi.

Từ Java 5, JMM xác định rõ quan hệ **happens-before** để diễn tả thứ tự bộ nhớ có thể dựa vào. Với khóa monitor của từ khóa `synchronized`, quy tắc trọng tâm là:

> Một thao tác mở khóa (*unlock*) trên monitor `m` đồng bộ hóa-với (*synchronizes-with*) mọi thao tác khóa (*lock*) tiếp theo trên chính monitor `m` đó.

Kết hợp quan hệ này với thứ tự chương trình trong từng thread và tính bắc cầu, các thao tác trước khi nhả khóa có thể *happens-before* các thao tác sau khi thread khác lấy cùng khóa. Nhờ vậy, dữ liệu được ghi trước khi nhả monitor sẽ được nhìn thấy sau khi thread khác lấy monitor đó.

Đây là kiến thức nền tảng của module `JAVA_VERSION_JAVA5` và vẫn thiết thực trong Java hiện đại. Từ khóa `synchronized`, monitor, JMM, `wait/notify` và các API đồng bộ hóa vẫn được hỗ trợ; bài học tập trung vào ngữ nghĩa hiện hành, không dựa trên giả định cũ kiểu “flush cache về RAM”.

Sau bài học, bạn có thể:

- Phát biểu đúng quy tắc monitor unlock và subsequent lock trên cùng đối tượng.
- Từ quan hệ `synchronizes-with` suy ra `happens-before` bằng thứ tự chương trình và tính bắc cầu.
- Phân biệt khóa cùng monitor với khóa hai đối tượng khác nhau.
- Giải thích visibility, ordering và atomicity mà `synchronized` cung cấp.
- Dùng monitor đúng cách trong synchronized block/method và phối hợp `wait/notifyAll`.
- Nhận diện các lỗi như đọc ngoài khóa, khóa khác nhau, dựa vào `Thread.sleep()` hoặc sửa dữ liệu không nhất quán.
- Phân biệt monitor với `volatile`, `Lock` và các tiện ích đồng bộ hóa hiện đại.

## 2. Ba khái niệm cần phân biệt: program order, synchronizes-with và happens-before

JMM dùng các quan hệ thứ tự để xác định một thao tác có được bảo đảm xảy ra trước thao tác khác về mặt ngữ nghĩa bộ nhớ hay không.

| Quan hệ | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| **Program order** | Các thao tác trong cùng thread có thứ tự theo quy tắc thực thi của chương trình | Trong một thread |
| **Synchronizes-with** | Một số thao tác đồng bộ tạo cạnh thứ tự giữa các thread | Giữa các thread |
| **Happens-before (HB)** | Quan hệ thứ tự được tạo từ program order, synchronizes-with và tính bắc cầu | Có thể nối nhiều thread và nhiều thao tác |

Quy tắc monitor tạo một cạnh `synchronizes-with`:

~~~text
Thread A                         Thread B
--------                         --------
lock(m)
write shared state
unlock(m)  --------------------> lock(m)
                                  read shared state
                                  unlock(m)
~~~

Cạnh từ `unlock(m)` sang `lock(m)` là quan hệ đồng bộ trực tiếp. Vì các thao tác ghi nằm trước unlock trong program order và thao tác đọc nằm sau lock trong program order, ta có:

~~~text
write shared state
       |
       | program order
       v
unlock(m)
       |
       | synchronizes-with
       v
lock(m)
       |
       | program order
       v
read shared state

=> write shared state happens-before read shared state
~~~

Quy tắc này không có nghĩa mọi thao tác trên toàn hệ thống đều được sắp thành một hàng duy nhất. `Happens-before` là **quan hệ thứ tự bộ phận**: chỉ những thao tác được nối bởi các quy tắc JMM mới có bảo đảm tương ứng. Hai thao tác không có quan hệ HB không tự động có thứ tự chỉ vì một lần chạy cụ thể quan sát thấy chúng theo một trình tự.

## 3. Quy tắc chính xác của monitor: phải là cùng một đối tượng

Điều quan trọng nhất là **định danh monitor**, tức hai thread phải khóa cùng một đối tượng monitor. Tên biến không quyết định quan hệ; tham chiếu của chúng phải trỏ đến cùng object.

~~~java
private final Object lock = new Object();

// Thread A
synchronized (lock) {
    sharedValue = 42;
}

// Thread B
synchronized (lock) {
    System.out.println(sharedValue);
}
~~~

Nếu thao tác ghi của A xảy ra trong vùng khóa rồi A rời vùng `synchronized`, sau đó B lấy cùng `lock` và đọc, thao tác ghi happens-before thao tác đọc. B được bảo đảm nhìn thấy giá trị đã công bố, nếu không có một lần ghi có thứ tự sau đó thay thế giá trị ấy.

Ngược lại, hai đối tượng lock riêng biệt không tạo ra cạnh monitor giữa chúng:

~~~java
private final Object writeLock = new Object();
private final Object readLock = new Object();

// Thread A
synchronized (writeLock) {
    sharedValue = 42;
}

// Thread B
synchronized (readLock) {
    System.out.println(sharedValue);
}
~~~

Nếu `writeLock` và `readLock` là hai object khác nhau, unlock trên `writeLock` không synchronizes-with lock trên `readLock`. Cả hai đoạn đều có từ khóa `synchronized`, nhưng **không có quan hệ HB do monitor giữa lần ghi và lần đọc này**.

| Trường hợp | Có quan hệ monitor unlock → lock? |
| --- | --- |
| A unlock object `lock`, B sau đó lock đúng object `lock` | Có |
| A unlock `lockA`, B lock object khác `lockB` | Không |
| A ghi trong `synchronized(this)`, B đọc trong synchronized method trên cùng instance | Có, vì cùng monitor `this` |
| A ghi trong synchronized method của instance X, B đọc trong synchronized method của instance Y | Không, nếu X và Y là hai object khác nhau |
| A dùng `synchronized(SomeClass.class)`, B khóa cùng `SomeClass.class` | Có |
| A khóa `SomeClass.class`, B khóa một instance `new SomeClass()` | Không |

Hãy dùng một trường khóa ổn định như `private final Object lock = new Object();`. Không tạo mới object làm khóa ở mỗi lần gọi, vì mỗi object mới là một monitor khác. Cũng không nên khóa trên object công khai, chuỗi literal hoặc một đối tượng mà thành phần khác có thể tự ý khóa, vì điều đó làm quyền sở hữu đồng bộ hóa khó kiểm soát.

## 4. Synchronized block và synchronized method khóa monitor nào?

Java cung cấp cú pháp block và method. Cả hai đều dựa trên monitor, nhưng đối tượng được khóa khác nhau tùy cách khai báo.

### 4.1. Synchronized instance method

~~~java
public synchronized void update() {
    value++;
}
~~~

Đây là cách viết đồng bộ hóa trên monitor của **đối tượng hiện tại**, tương đương về ý nghĩa khóa với:

~~~java
public void update() {
    synchronized (this) {
        value++;
    }
}
~~~

Một synchronized instance method khác trên cùng instance cũng dùng monitor `this`. Vì thế chúng có thể loại trừ lẫn nhau và tạo quan hệ unlock/lock khi một lần gọi kết thúc rồi lần gọi khác lấy khóa.

### 4.2. Synchronized static method

~~~java
public static synchronized void reload() {
    // cập nhật trạng thái static
}
~~~

Phương thức static không có `this`; monitor được dùng là **đối tượng Class của lớp khai báo phương thức**, tương đương:

~~~java
public static void reload() {
    synchronized (CacheManager.class) {
        // cập nhật trạng thái static
    }
}
~~~

Khóa class object không phải khóa của từng instance. Một synchronized static method và một synchronized instance method trên cùng lớp có thể chạy đồng thời vì chúng khóa hai monitor khác nhau.

### 4.3. Synchronized block

~~~java
synchronized (accountLock) {
    balance -= amount;
}
~~~

Block khóa object được đánh giá trong biểu thức giữa ngoặc. Chỉ thread đang sở hữu monitor đó mới được đi vào block cho đến khi monitor được nhả. Cách này cho phép chọn phạm vi khóa nhỏ hơn toàn bộ phương thức và giúp nhiều thao tác dùng chung một khóa rõ ràng.

| Cú pháp | Monitor |
| --- | --- |
| `synchronized` instance method | `this` của instance |
| `static synchronized` method | `DeclaringClass.class` |
| `synchronized (lockObject)` | Object được biểu thức `lockObject` tham chiếu |

Khi muốn hai phương thức bảo vệ cùng một trạng thái, hãy chắc chắn chúng dùng cùng monitor. Việc một phương thức có từ khóa `synchronized` không tự bảo vệ mọi trường của lớp khỏi mọi thread; nó chỉ phối hợp với các thao tác khác dùng đúng monitor đó.

## 5. Ví dụ chạy được: công bố dữ liệu bằng monitor

Ví dụ sau minh họa một thread công bố thông điệp và một thread chờ thông điệp. Trường `message` và cờ `ready` không khai báo `volatile`; tất cả thao tác đọc/ghi chúng đều được bảo vệ bởi cùng monitor `monitor`.

~~~java
public final class MonitorHappensBeforeDemo {

    private static final class SharedMessage {
        private final Object monitor = new Object();
        private String message;
        private boolean ready;

        public void publish(String value) {
            synchronized (monitor) {
                message = value;
                ready = true;
                monitor.notifyAll();
            }
        }

        public String awaitMessage() throws InterruptedException {
            synchronized (monitor) {
                while (!ready) {
                    monitor.wait();
                }
                return message;
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        final SharedMessage shared = new SharedMessage();

        Thread reader = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    System.out.println(shared.awaitMessage());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        Thread writer = new Thread(new Runnable() {
            @Override
            public void run() {
                shared.publish("message is visible");
            }
        });

        reader.start();
        writer.start();

        reader.join();
        writer.join();
    }
}
~~~

Kết quả khi thread đọc nhận được thông điệp:

~~~text
message is visible
~~~

Diễn biến quan trọng:

1. Writer lấy `monitor`, ghi `message`, ghi `ready = true`, rồi gọi `notifyAll()`.
2. Khi writer thoát khỏi synchronized block, monitor được mở khóa.
3. Reader hoặc đang đợi bằng `wait()`, hoặc sẽ lấy monitor sau khi writer nhả khóa.
4. Nếu reader đang đợi, `wait()` đã nhả monitor; khi được đánh thức, reader phải lấy lại monitor trước khi tiếp tục sau `wait()`.
5. Reader kiểm tra lại `ready` trong vòng `while`. Khi điều kiện đúng, reader đọc `message` trong cùng vùng khóa.

Quan hệ HB được tạo bởi việc writer mở khóa và reader lấy lại cùng monitor. Các thao tác ghi `message` và `ready` đứng trước lần mở khóa; thao tác đọc chúng đứng sau lần lấy khóa. Do đó, reader quan sát trạng thái đã công bố theo quy tắc JMM.

Trong ví dụ, `Thread.start()` còn tạo một quan hệ HB riêng từ các thao tác trước khi gọi `start()` đến các thao tác đầu tiên của thread mới. Tuy nhiên, bảo đảm cho việc writer công bố dữ liệu để reader nhận được trong ví dụ đến từ **monitor và quy tắc wait/reacquire**, không cần dựa vào thời gian chờ tùy ý.

## 6. Vì sao `wait()` phải đi cùng vòng lặp điều kiện?

`Object.wait()` có ngữ nghĩa đặc biệt với monitor:

- Thread gọi `wait()` phải đang sở hữu monitor của object đó.
- Khi chờ, thread nhả monitor để thread khác có thể vào vùng đồng bộ và thay đổi điều kiện.
- Trước khi `wait()` trả về (hoặc ném `InterruptedException`), thread phải lấy lại monitor.
- `wait()` có thể kết thúc do notify/notifyAll, interrupt, timeout hoặc *spurious wakeup*.

Vì vậy, cách viết đúng là:

~~~java
synchronized (monitor) {
    while (!condition) {
        monitor.wait();
    }
    // Tiếp tục chỉ khi điều kiện được kiểm tra lại dưới cùng monitor.
}
~~~

Không nên dùng `if`:

~~~java
synchronized (monitor) {
    if (!condition) {
        monitor.wait(); // Không đủ an toàn nếu thức dậy giả hoặc điều kiện đã đổi.
    }
    useSharedState();
}
~~~

Khi thread được đánh thức, một thread khác có thể đã thay đổi điều kiện trước khi nó lấy lại monitor. Vòng `while` kiểm tra điều kiện sau mỗi lần reacquire và chỉ tiếp tục khi điều kiện thật sự thỏa mãn.

`notify()` và `notifyAll()` **không tự nhả monitor**. Thread gọi notify vẫn giữ monitor cho đến khi rời synchronized block/method. Thread đang chờ chỉ có thể tiếp tục sau khi lấy lại được cùng monitor. Chính chuỗi unlock → subsequent lock thiết lập quan hệ bộ nhớ; không nên coi lời gọi `notifyAll()` đơn lẻ là thao tác publish dữ liệu.

`wait`, `notify` và `notifyAll` là API Java vẫn còn hiệu lực. Trong ứng dụng mới, các tiện ích mức cao như `BlockingQueue`, `CountDownLatch`, `Semaphore`, `Condition` hoặc các API đồng thời phù hợp thường giúp tránh tự quản lý giao thức chờ/đánh thức. Dù dùng công cụ nào, vẫn cần hiểu hợp đồng đồng bộ hóa của nó.

## 7. Happens-before bảo đảm visibility và ordering, không chỉ loại trừ lẫn nhau

`synchronized` thường được giới thiệu như cơ chế chỉ cho một thread vào critical section tại một thời điểm. Đó là tính **mutual exclusion**, nhưng không phải lợi ích duy nhất.

| Bảo đảm | Ý nghĩa |
| --- | --- |
| Mutual exclusion | Hai thread không đồng thời sở hữu cùng monitor |
| Visibility | Thao tác ghi trước unlock được công bố cho thread lấy cùng monitor sau đó |
| Ordering | JMM không cho phép quan sát kết quả vi phạm quan hệ happens-before đã thiết lập |
| Atomicity của critical section | Các thread tranh chấp cùng monitor không xen kẽ thao tác bên trong vùng được bảo vệ |

Không nên mô tả visibility như “JVM luôn ghi dữ liệu xuống RAM ngay khi unlock” hoặc “lock luôn xóa CPU cache”. Đây là cách giải thích vật lý quá đơn giản và không phải hợp đồng của Java. JMM định nghĩa **những quan sát mà chương trình được phép có**; JVM/CPU có thể thực hiện nhiều tối ưu hóa miễn vẫn tuân thủ các bảo đảm đó.

Happens-before cũng không phải cam kết mọi thread sẽ được chạy ngay, không bảo đảm fairness của monitor và không giải quyết deadlock. Nó là quy tắc về thứ tự bộ nhớ, không phải bộ lập lịch thread.

## 8. Visibility không tự động giải quyết mọi bài toán atomicity

Một phép tăng biến đếm:

~~~java
count++;
~~~

không phải một thao tác nguyên tử duy nhất. Về ý nghĩa, nó gồm đọc giá trị, cộng một và ghi lại. Nếu hai thread cùng thực hiện mà không có bảo vệ thích hợp, cả hai có thể đọc cùng giá trị rồi ghi cùng kết quả, làm mất một lần tăng.

Bảo vệ cả đọc lẫn ghi bằng cùng monitor:

~~~java
public final class SafeCounter {
    private final Object lock = new Object();
    private long count;

    public void increment() {
        synchronized (lock) {
            count++;
        }
    }

    public long value() {
        synchronized (lock) {
            return count;
        }
    }
}
~~~

Trong ví dụ, mọi truy cập đến `count` đều dùng cùng `lock`. Ngoài việc ngăn hai lần tăng xen kẽ, unlock/lock còn thiết lập HB để phương thức `value()` nhìn thấy cập nhật đã được công bố.

Nếu chỉ khóa lúc ghi nhưng đọc ngoài khóa:

~~~java
synchronized (lock) {
    count++;
}

// Một thread khác đọc count ở đây mà không khóa:
long current = count;
~~~

thì thao tác đọc không có quan hệ monitor với lần ghi. Việc writer dùng `synchronized` không tự động bảo vệ một reader không tham gia cùng giao thức.

Với bộ đếm đơn giản, `AtomicLong` hoặc `LongAdder` có thể phù hợp tùy yêu cầu. Với bất biến gồm nhiều trường phải được cập nhật cùng nhau, một critical section dùng cùng monitor thường diễn đạt rõ hơn việc chỉ dùng một atomic variable.

## 9. Đọc và ghi phải tuân theo cùng giao thức khóa

Một quy tắc thiết kế thực tế là: **mọi truy cập có thể xung đột vào trạng thái chia sẻ phải tuân theo một giao thức đồng bộ hóa thống nhất**. Nếu một trường được bảo vệ bởi monitor `lock`, hãy bảo vệ cả đường ghi và đường đọc bằng monitor đó.

~~~java
final class Account {
    private final Object lock = new Object();
    private long balance;

    public void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        synchronized (lock) {
            balance = Math.addExact(balance, amount);
        }
    }

    public boolean withdraw(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        synchronized (lock) {
            if (balance < amount) {
                return false;
            }
            balance -= amount;
            return true;
        }
    }

    public long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
~~~

`balance` không cần `volatile` vì mọi đường đọc/ghi trong ví dụ đều khóa cùng monitor. Các thao tác kiểm tra điều kiện và cập nhật được thực hiện trong cùng critical section nên hai lần rút tiền đồng thời không thể cùng dựa vào một số dư cũ để rút vượt số tiền còn lại.

Nếu thêm một getter không đồng bộ, hoặc một phương thức cập nhật dùng monitor khác, hợp đồng bảo vệ trạng thái sẽ bị phá vỡ. Khi codebase lớn, nên ghi rõ monitor nào bảo vệ nhóm trường nào và tránh để trạng thái mutable bị truy cập trực tiếp từ bên ngoài.

## 10. Những quan hệ happens-before khác không phải monitor

Monitor là một trong các cơ chế tạo synchronizes-with. JMM còn quy định những quan hệ khác. Không nên gán mọi bảo đảm bộ nhớ cho `synchronized`.

| Cơ chế | Quan hệ đồng bộ chính |
| --- | --- |
| Monitor | Unlock trên monitor `m` synchronizes-with các lock tiếp theo trên cùng `m` |
| `volatile` | Ghi một biến volatile synchronizes-with các lần đọc volatile tiếp theo của chính biến đó |
| `Thread.start()` | Lệnh gọi `start()` happens-before các thao tác trong thread được bắt đầu |
| `Thread.join()` | Mọi thao tác trong một thread happens-before thread khác trở về thành công từ `join()` của nó |
| `Lock` API | Các thao tác lock/unlock thành công có memory synchronization effects tương ứng với monitor theo hợp đồng của `Lock` |

Ví dụ, `volatile` có thể dùng để công bố một cờ đơn giản:

~~~java
private volatile boolean stopped;

// Thread điều khiển
stopped = true;

// Thread làm việc
if (stopped) {
    // Có thể quan sát lần ghi volatile đã được công bố.
}
~~~

Đây là quan hệ volatile, không phải quan hệ monitor. Nó không cung cấp mutual exclusion cho một chuỗi thao tác đọc-sửa-ghi như `count++`.

Với `ReentrantLock`, mẫu sử dụng cần bảo đảm nhả khóa trong `finally`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedValue {
    private final Lock lock = new ReentrantLock();
    private int value;

    public void set(int next) {
        lock.lock();
        try {
            value = next;
        } finally {
            lock.unlock();
        }
    }

    public int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Khi hai thread dùng cùng một đối tượng `Lock`, một lần lấy khóa thành công sau một lần nhả khóa thực sự sẽ tạo hiệu ứng đồng bộ bộ nhớ theo hợp đồng của `Lock`, tương ứng với monitor. Với khóa có tính reentrant, lần gọi lồng nhau chỉ tăng/giảm số lần giữ khóa; nó không nhả quyền sở hữu cho thread khác cho đến khi lần giữ cuối cùng được giải phóng. Không được trộn lẫn hai giao thức, ví dụ writer khóa `ReentrantLock` nhưng reader lại `synchronized` trên một object khác rồi kỳ vọng chúng tự đồng bộ với nhau.

## 11. Reentrancy, thoát vùng synchronized và ngoại lệ

Monitor của Java có tính **reentrant**: một thread đang sở hữu monitor có thể lấy lại chính monitor đó mà không tự deadlock với bản thân.

~~~java
final class ReentrantExample {
    public synchronized void outer() {
        inner();
    }

    public synchronized void inner() {
        System.out.println("same instance monitor");
    }
}
~~~

`outer()` và `inner()` cùng khóa `this`. Thread gọi `outer()` đang giữ monitor nên có thể đi vào `inner()`. Khi `inner()` kết thúc, monitor vẫn được giữ bởi lời gọi `outer()` cho đến khi `outer()` rời vùng synchronized. Một thread khác chỉ có thể lấy monitor sau khi quyền sở hữu được nhả hoàn toàn.

Java tự giải phóng monitor khi synchronized block/method kết thúc, kể cả khi thoát do exception:

~~~java
synchronized (lock) {
    updateState();
    throw new IllegalStateException("failure");
}
// Monitor vẫn được nhả khi luồng điều khiển rời block.
~~~

Điều này khác với `Lock` API tường minh, nơi lập trình viên phải đặt `unlock()` trong `finally`. Đừng cố gọi `wait()`/`notify()` trên một object mà thread không sở hữu monitor; nếu không giữ đúng monitor, JVM ném `IllegalMonitorStateException`.

Reentrancy không có nghĩa có thể dùng tùy tiện nhiều khóa. Nếu hai thread lấy nhiều monitor theo thứ tự ngược nhau, deadlock vẫn có thể xảy ra. Hãy xác định thứ tự khóa nhất quán và giữ critical section ngắn.

## 12. Các trường hợp không tạo ra quan hệ monitor như mong đợi

| Cách làm | Vì sao không đủ? | Cách sửa |
| --- | --- | --- |
| Writer khóa `lockA`, reader khóa `lockB` khác object | Không có unlock/lock trên cùng monitor | Dùng chung một monitor hoặc cơ chế đồng bộ khác |
| Writer khóa nhưng reader đọc ngoài khóa | Reader không tham gia quan hệ monitor | Bảo vệ cả hai phía theo cùng giao thức |
| Dùng `Thread.sleep()` để “đợi dữ liệu ổn định” | Sleep không tạo synchronizes-with edge | Dùng monitor, volatile, latch hoặc cơ chế đồng bộ phù hợp |
| Gọi `notifyAll()` rồi tiếp tục giữ monitor và nghĩ waiter đã đọc được ngay | Waiter chưa lấy lại được monitor | Thoát vùng khóa; waiter tiếp tục sau khi reacquire |
| Dùng `if` trước `wait()` | Có thể thức dậy giả hoặc điều kiện đã thay đổi | Dùng `while` và kiểm tra predicate dưới monitor |
| Tạo `new Object()` làm lock ở mỗi lần gọi | Mỗi object là monitor khác nhau | Giữ một khóa ổn định, thường là `private final` |
| Đồng bộ một getter nhưng trả về tham chiếu mutable | Caller có thể sửa đối tượng bên trong ngoài monitor | Trả snapshot/copy bất biến hoặc cung cấp API thao tác có kiểm soát |
| Cho `this` thoát ra ngoài trong constructor trước khi khởi tạo xong | Thread khác có thể quan sát object chưa hoàn chỉnh | Khởi tạo xong rồi safe-publish object |
| Khóa nhiều monitor theo thứ tự không nhất quán | Có thể tạo chu trình chờ và deadlock | Quy định thứ tự khóa toàn hệ thống |

Đặc biệt, `Thread.sleep()`, `Thread.yield()` và việc “chạy thử thấy đúng” không thay thế quan hệ HB. Chúng không phải cơ chế công bố dữ liệu giữa các thread theo hợp đồng JMM.

## 13. Data race và safe publication

Một **data race** xuất hiện khi hai thread có các truy cập xung đột đến cùng một biến (ít nhất một truy cập là ghi) mà các truy cập đó không được sắp thứ tự bởi quan hệ happens-before thích hợp. Chương trình có data race không được bảo đảm nhìn thấy giá trị theo trực giác thứ tự source code.

Monitor có thể loại bỏ data race khi mọi truy cập xung đột đều dùng cùng monitor. Tuy nhiên, để dùng monitor đúng, các thread phải thực sự chia sẻ cùng object khóa. Bản thân tham chiếu tới đối tượng chứa monitor cũng phải được công bố an toàn.

Trong ví dụ `MonitorHappensBeforeDemo`, đối tượng `SharedMessage` được tạo trước khi gọi `Thread.start()`. Quy tắc start tạo quan hệ HB từ thao tác trước start đến hoạt động của thread mới, giúp các thread nhận được tham chiếu đã khởi tạo. Sau đó monitor bảo vệ các cập nhật và lần đọc `message`/`ready`.

Các cách phổ biến để safe-publish một đối tượng trong Java hiện đại gồm:

- Khởi tạo đối tượng rồi truyền nó cho thread trước khi gọi `start()`.
- Lưu tham chiếu vào trường `volatile` hoặc trường atomic thích hợp rồi đọc qua cùng giao thức.
- Đưa đối tượng vào một concurrent collection có memory consistency effects được quy định.
- Dùng khóa chung để công bố tham chiếu và đọc lại tham chiếu theo cùng khóa.

Không nên để `this` thoát khỏi constructor qua callback hoặc thread khác trước khi constructor hoàn tất, trừ khi thiết kế có quy tắc đặc biệt bảo đảm an toàn. Monitor bảo vệ trạng thái sau khi object được chia sẻ đúng cách; nó không sửa mọi lỗi publication đã xảy ra trước đó.

## 14. Kiểm thử và quan sát: không suy luận JMM từ một lần chạy

Lỗi visibility thường không xuất hiện ổn định trên mọi máy hoặc mọi lần chạy. Một ví dụ không đồng bộ có thể “luôn đúng” trên máy phát triển, rồi biểu hiện khác khi JIT tối ưu, CPU khác hoặc tải hệ thống thay đổi. Vì vậy:

- Không dùng một lần chạy thành công làm bằng chứng không có data race.
- Không thêm `sleep()` vào test để giả lập quan hệ HB.
- Xác định rõ thao tác nào tạo cạnh synchronizes-with và kiểm tra tất cả đường đọc/ghi.
- Dùng test đồng thời để kiểm tra hành vi ứng dụng, nhưng dựa trên JMM và hợp đồng API để chứng minh tính đúng đắn.
- Với thuật toán concurrency phức tạp, có thể dùng công cụ chuyên biệt như JCStress trong dự án có nhu cầu kiểm tra các outcome ở mức JMM; đây là công cụ kiểm thử bổ sung, không thay thế phân tích quan hệ bộ nhớ.

Một test có thể kiểm tra invariant như số dư không âm hoặc bộ đếm không mất lần tăng, nhưng nếu test không bao phủ mọi lịch chạy thì vẫn không chứng minh mọi execution hợp lệ. Thiết kế đúng phải bắt đầu từ quy tắc đồng bộ hóa, sau đó dùng kiểm thử để phát hiện lỗi triển khai.

## 15. Bài tập suy luận happens-before

Giả sử hai thread dùng một object `lock` chung:

~~~java
final Object lock = new Object();
int data = 0;
boolean ready = false;

// Thread A
synchronized (lock) {
    data = 100;
    ready = true;
}

// Thread B
synchronized (lock) {
    if (ready) {
        System.out.println(data);
    }
}
~~~

**Câu hỏi:**

1. Nếu B vào synchronized block sau khi A đã rời block, B có thể đọc `ready == true` nhưng vẫn đọc `data == 0` do visibility không?
2. Nếu đổi block của B thành `synchronized (new Object())`, quan hệ monitor còn không?
3. Nếu B đọc `ready` và `data` hoàn toàn ngoài khóa, việc A dùng synchronized có đủ bảo vệ B không?
4. Nếu A gọi `lock.notifyAll()` trước khi rời block, B có thể chạy ngay trong lúc A vẫn giữ monitor không?
5. Nếu B dùng `while (!ready) lock.wait()` bên trong synchronized block, vì sao cần vòng lặp?

### Đáp án định hướng

1. Không, trong điều kiện B lấy đúng cùng monitor sau lần unlock của A và không có lần ghi khác chen vào theo thứ tự. Ghi `data` và `ready` của A happens-before các lần đọc tương ứng của B.
2. Không. `new Object()` là monitor khác, không có synchronizes-with edge giữa unlock của A và lock của B.
3. Không. Reader phải tham gia giao thức đồng bộ phù hợp; writer khóa không tự tạo HB đến một lần đọc không khóa.
4. Không. `notifyAll()` không nhả monitor; B chỉ có thể tiếp tục khi A nhả khóa và B reacquire được monitor.
5. `wait()` có thể thức dậy giả, và một thread khác có thể thay đổi điều kiện trước khi B reacquire monitor. Vòng `while` kiểm tra lại predicate sau mỗi lần thức dậy.

## 16. Checklist thiết kế vùng đồng bộ hóa

Khi review code dùng `synchronized`, hãy kiểm tra:

1. **Một monitor rõ ràng:** Các thread có khóa đúng cùng object không?
2. **Cả đọc và ghi:** Mọi truy cập xung đột có tham gia cùng giao thức không?
3. **Thứ tự HB:** Thao tác ghi có đứng trước unlock và thao tác đọc có đứng sau subsequent lock không?
4. **Khóa ổn định:** Monitor có phải một object ổn định, thường là `private final`, không?
5. **Phạm vi khóa:** Critical section có đủ bảo vệ invariant nhưng không giữ khóa lâu không?
6. **Wait/notify:** Predicate có được kiểm tra trong `while`, và wait/notify có dùng đúng monitor không?
7. **Nhiều khóa:** Có thứ tự lấy khóa nhất quán để giảm nguy cơ deadlock không?
8. **Publication:** Tham chiếu đối tượng có được chia sẻ an toàn trước khi thread khác dùng không?
9. **API khác:** Có lý do phù hợp để dùng `volatile`, `Atomic*`, `Lock`, `BlockingQueue` hoặc latch thay cho monitor tự quản lý không?
10. **Kiểm thử:** Test có kiểm tra invariant thực tế mà không dựa vào `sleep()` hoặc thứ tự tình cờ không?

Quan hệ cốt lõi cần nhớ là: **unlock một monitor happens-before lock tiếp theo trên cùng monitor** thông qua cạnh synchronizes-with và tính bắc cầu của JMM. Khi mọi thread cùng tuân thủ một giao thức khóa nhất quán, `synchronized` cung cấp cả loại trừ lẫn nhau lẫn visibility/ordering cho trạng thái được bảo vệ. Đây vẫn là nền tảng quan trọng để đọc, thiết kế và bảo trì chương trình đa luồng trong Java hiện đại.
