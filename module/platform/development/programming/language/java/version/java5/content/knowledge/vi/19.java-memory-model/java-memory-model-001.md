# Tính nguyên tử, tính hiển thị và thứ tự thực thi giữa các luồng

## 1. Vì sao chương trình nhiều luồng cần mô hình bộ nhớ?

Một chương trình Java có thể chạy nhiều luồng cùng truy cập một vùng dữ liệu. Một luồng ghi trạng thái, luồng khác đọc trạng thái; một luồng khởi tạo đối tượng, luồng khác nhận tham chiếu; hoặc nhiều luồng cùng tăng một bộ đếm. Nhìn từ mã nguồn, thứ tự câu lệnh có vẻ rõ ràng, nhưng trình biên dịch và CPU được phép tối ưu hóa cách thực thi. Nếu không có quan hệ đồng bộ phù hợp, luồng đọc không nhất thiết quan sát được những gì luồng ghi vừa thực hiện theo thứ tự mà lập trình viên mong đợi.

**Java Memory Model (JMM)** định nghĩa những bảo đảm về việc các thao tác bộ nhớ giữa các luồng có thể quan sát lẫn nhau như thế nào. JMM hiện đại được chuẩn hóa từ Java 5 qua JSR 133 và vẫn là nền tảng của Java hiện nay. Các khái niệm cốt lõi là:

- **Tính nguyên tử (atomicity):** một thao tác có diễn ra như một đơn vị không thể bị quan sát ở trạng thái dở dang hay không.
- **Tính hiển thị (visibility):** thao tác ghi của một luồng có được bảo đảm nhìn thấy bởi luồng khác hay không.
- **Thứ tự (ordering):** các thao tác có quan hệ trước–sau nào được bảo đảm giữa các luồng.

Ba khái niệm liên quan nhưng không đồng nghĩa. Một thao tác đọc/ghi có thể nguyên tử mà vẫn không được bảo đảm hiển thị theo cách ứng dụng cần; một biến có thể hiển thị đúng từng lần đọc/ghi nhưng phép cập nhật gồm nhiều bước vẫn không nguyên tử.

Sau bài học, bạn có thể:

1. Nhận diện data race và hiểu vì sao thứ tự mã nguồn trong một luồng không đủ để đồng bộ nhiều luồng.
2. Dùng quan hệ **happens-before** để lập luận về tính hiển thị và thứ tự.
3. Chọn `volatile`, `synchronized`, `Lock` hoặc lớp `Atomic*` theo loại bảo đảm cần có.
4. Công bố đối tượng an toàn cho luồng khác và tránh để `this` thoát khỏi constructor.
5. Hiểu các bảo đảm bộ nhớ của `Thread`, `ExecutorService`, `Future` và tiện ích đồng thời.

## 2. Tính nguyên tử: một lần ghi khác với một phép cập nhật

Một thao tác nguyên tử được quan sát như một đơn vị hoàn chỉnh. Ví dụ, việc đọc/ghi một biến `int` đơn lẻ là nguyên tử theo JMM. Tuy nhiên, biểu thức:

```java
count++;
```

không phải một thao tác nguyên tử. Nó bao gồm tối thiểu các bước đọc giá trị hiện tại, cộng một và ghi giá trị mới. Hai luồng có thể cùng đọc một giá trị trước khi một trong hai ghi kết quả, khiến một lần tăng bị mất.

### 2.1. Ví dụ mất cập nhật

```java
public class UnsafeCounter {
    private int count;

    public void increment() {
        count++;
    }

    public int value() {
        return count;
    }
}
```

Giả sử hai luồng cùng gọi `increment()` khi `count == 10`:

```text
Thread A: đọc count = 10
Thread B: đọc count = 10
Thread A: tính 11
Thread B: tính 11
Thread A: ghi count = 11
Thread B: ghi count = 11

Kết quả: 11, trong khi hai lần tăng đáng lẽ tạo ra 12
```

Đây là **lost update** (mất cập nhật). Việc đọc và ghi riêng lẻ biến `int` nguyên tử không biến cả chuỗi đọc–sửa–ghi thành một thao tác nguyên tử.

### 2.2. `volatile` không làm `count++` nguyên tử

```java
public class StillUnsafeCounter {
    private volatile int count;

    public void increment() {
        count++; // Vẫn là read-modify-write, không nguyên tử
    }

    public int value() {
        return count;
    }
}
```

`volatile` bảo đảm những lần đọc/ghi biến này có ngữ nghĩa hiển thị và thứ tự theo JMM. Nó không khóa đoạn đọc–cộng–ghi và không ngăn hai luồng cùng thực hiện chuỗi thao tác đó. Vì vậy, nếu cần bộ đếm nhiều luồng, hãy dùng `AtomicInteger` hoặc khóa phù hợp.

### 2.3. Đọc/ghi đơn lẻ và trường hợp `long`, `double`

JMM bảo đảm đọc/ghi biến kiểu tham chiếu và hầu hết kiểu primitive đơn lẻ là nguyên tử. Một ngoại lệ cần biết trong đặc tả là **biến `long` hoặc `double` không khai báo `volatile`**: JLS cho phép việc đọc/ghi được xử lý như hai thao tác 32 bit riêng biệt. Nếu cần bảo đảm nguyên tử cho một biến `long` hoặc `double` dùng chung, khai báo `volatile` hoặc dùng cơ chế đồng bộ thích hợp.

Trên nhiều JVM hiện đại, đọc/ghi `long` và `double` thông thường cũng được thực hiện nguyên tử trong thực tế, nhưng ứng dụng không nên dựa vào hành vi ngoài bảo đảm của JLS.

## 3. Tính hiển thị: luồng đọc có nhìn thấy dữ liệu đã ghi?

Xét hai trường:

```java
class WorkerState {
    boolean ready;
    String message;
}
```

Một luồng ghi:

```java
state.message = "finished";
state.ready = true;
```

Một luồng khác đọc:

```java
if (state.ready) {
    System.out.println(state.message);
}
```

Nếu hai luồng không có quan hệ đồng bộ, chương trình có **data race** trên `ready` và `message`. Luồng đọc không có bảo đảm rằng nó sẽ thấy `ready == true`; ngay cả khi thấy `true`, JMM cũng không thiết lập quan hệ hiển thị cần thiết để kết luận nó phải thấy giá trị mới của `message`.

Không nên giải thích vấn đề chỉ bằng câu “CPU có cache nên luồng kia không thấy dữ liệu”. Nguyên nhân là thiếu quan hệ đồng bộ theo JMM; trình biên dịch và phần cứng có thể tối ưu hóa, lưu trữ và sắp xếp thao tác trong phạm vi được đặc tả cho phép.

## 4. Thứ tự và quan hệ happens-before

JMM sử dụng quan hệ **happens-before** (viết tắt HB) để biểu diễn những thao tác được bảo đảm xảy ra trước thao tác khác theo ngữ nghĩa bộ nhớ. Nếu thao tác A happens-before thao tác B, thì các hiệu ứng bộ nhớ của A được bảo đảm hiển thị cho B theo các quy tắc JMM.

Happens-before không đơn giản là thời gian đồng hồ. Hai thao tác có thể xảy ra gần nhau hoặc theo thứ tự thời gian quan sát nhưng nếu không có cạnh quan hệ thích hợp, JMM không tự tạo ra bảo đảm hiển thị.

Các quy tắc quan trọng:

1. **Program order:** trong cùng một luồng, mỗi hành động xảy ra trước hành động đứng sau nó trong thứ tự chương trình của luồng.
2. **Monitor lock:** thao tác mở khóa một monitor xảy ra trước thao tác khóa tiếp theo trên chính monitor đó.
3. **Volatile:** thao tác ghi một biến `volatile` xảy ra trước thao tác đọc tiếp theo của chính biến đó theo thứ tự đồng bộ.
4. **Thread lifecycle:** lời gọi `Thread.start()` xảy ra trước mọi hành động trong luồng được khởi chạy; mọi hành động trong một luồng xảy ra trước khi luồng khác phát hiện luồng đó kết thúc qua `join()`.
5. **Transitivity:** nếu A happens-before B và B happens-before C, thì A happens-before C.
6. **Khởi tạo mặc định:** việc gán giá trị mặc định cho biến xảy ra trước các hành động khác của chương trình.

Sơ đồ một quan hệ hiển thị:

```text
Thread ghi                         Thread đọc
-----------                        ----------
message = "ready"
      |
ready = true (volatile write)
      |                                  |
      +---- happens-before ------------> ready (volatile read)
                                         |
                                         v
                                   đọc message

Kết quả: nếu luồng đọc quan sát ready == true,
thì ghi message trước volatile write được hiển thị
trước thao tác đọc message sau volatile read.
```

Quan hệ HB là **bắc cầu**. Nhờ đó, một thao tác ghi dữ liệu thường trước một thao tác đồng bộ có thể được nhìn thấy bởi luồng thực hiện thao tác đồng bộ tương ứng rồi đọc dữ liệu.

### 4.1. Data race là gì?

Một chương trình có data race khi có ít nhất hai truy cập xung đột tới cùng một biến, ít nhất một truy cập là ghi, và hai truy cập không được sắp thứ tự bởi happens-before. Ví dụ hai luồng đọc/ghi cùng trường thường mà không khóa, không volatile hoặc cơ chế đồng bộ tương đương.

Đọc đồng thời một biến chỉ có đọc, không có ghi cạnh tranh, không tự tạo data race. Một lần ghi và một lần đọc được bảo vệ bởi cùng monitor cũng không tạo data race nếu quan hệ unlock/lock thiết lập HB.

JMM có bảo đảm quan trọng thường gọi là **data-race-free guarantee**: chương trình được đồng bộ đúng, không có data race, có hành vi quan sát tương ứng với một thứ tự thực thi tuần tự nhất quán với thứ tự chương trình của từng luồng (sequential consistency). Điều này giúp lập trình viên suy luận bằng thứ tự logic mà không cần mô phỏng từng tối ưu hóa CPU.

Đừng hiểu điều này thành “mọi chương trình có race sẽ luôn chạy sai ngay lập tức”. Chương trình có data race có thể chạy đúng trong một số lần thử và sai ở lần khác; vấn đề là nó không có những bảo đảm mà code đang dựa vào.

## 5. Dùng `volatile` cho trạng thái chia sẻ đơn giản

`volatile` phù hợp khi một luồng công bố trạng thái và luồng khác cần quan sát trạng thái đó, trong khi mỗi lần cập nhật là một lần đọc/ghi đơn giản, không cần ghép nhiều thao tác thành một giao dịch.

### 5.1. Ví dụ cờ dừng

```java
public class Worker implements Runnable {
    private volatile boolean running = true;

    public void requestStop() {
        running = false;
    }

    @Override
    public void run() {
        while (running) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Xử lý một phần công việc
    }
}
```

Luồng gọi `stop()` ghi `running = false`; luồng chạy đọc cùng biến `volatile`. Khi đọc quan sát giá trị mới, nó có thể thoát vòng lặp. Nếu bỏ `volatile` và không có đồng bộ khác, JMM không bảo đảm luồng chạy sẽ nhìn thấy cập nhật đúng lúc.

Ví dụ này chỉ minh họa cờ trạng thái. Với tác vụ thực tế, có thể dùng cơ chế hủy phù hợp như `Thread.interrupt()`, `Future.cancel(true)` hoặc API quản lý vòng đời của executor, và code xử lý phải đáp ứng đúng hợp đồng interrupt/cancellation.

### 5.2. Công bố dữ liệu bằng volatile

```java
public class MessageBox {
    private String message;
    private volatile boolean published;

    public void publish(String value) {
        message = value;
        published = true;
    }

    public String readIfPublished() {
        if (published) {
            return message;
        }
        return null;
    }
}
```

Ghi `message` trước ghi `published`; đọc `published` thấy `true` rồi mới đọc `message`. Quan hệ volatile tạo HB từ các thao tác trước lần ghi `published` đến các thao tác sau lần đọc quan sát giá trị đó.

Hợp đồng ví dụ này cần một lần công bố và một thông điệp không bị thay đổi sau khi công bố. Nếu nhiều luồng ghi đồng thời hoặc cần thay cả nhóm trường như một đơn vị, hãy dùng một đối tượng bất biến được công bố qua volatile, hoặc khóa thích hợp.

### 5.3. Khi nào không nên dùng volatile?

Không dùng volatile như giải pháp chung cho:

- Bộ đếm tăng/giảm cần không mất cập nhật.
- Điều kiện kiểm tra rồi cập nhật nhiều biến như một giao dịch.
- Cấu trúc dữ liệu có nhiều bước sửa đổi phụ thuộc lẫn nhau.
- Bảo vệ invariant cần nhiều luồng cùng quan sát và thay đổi.

Trong các tình huống đó, dùng `synchronized`, `Lock`, lớp `Atomic*` hoặc cấu trúc đồng thời có hợp đồng phù hợp.

## 6. Dùng synchronized để bảo vệ vùng tới hạn

`synchronized` vừa cung cấp **loại trừ lẫn nhau** trên cùng monitor, vừa tạo quan hệ hiển thị:

- Một luồng chỉ có thể nắm monitor tại một thời điểm.
- Khi luồng rời vùng synchronized, nó mở khóa monitor.
- Lần khóa tiếp theo trên cùng monitor xảy ra sau lần mở khóa đó theo quan hệ đồng bộ và thiết lập happens-before.

Ví dụ bộ đếm:

```java
public class SynchronizedCounter {
    private int count;

    public synchronized void increment() {
        count++;
    }

    public synchronized int value() {
        return count;
    }
}
```

Hai phương thức đồng bộ trên cùng instance đều dùng monitor của đối tượng `this`. Các thao tác tăng và đọc được bảo vệ bằng cùng khóa, nên không có hai lần tăng cạnh tranh trên vùng tới hạn.

Có thể dùng khối synchronized với một khóa riêng:

```java
public class Account {
    private final Object lock = new Object();
    private long balance;

    public void deposit(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
        synchronized (lock) {
            balance += amount;
        }
    }

    public long balance() {
        synchronized (lock) {
            return balance;
        }
    }
}
```

Khóa riêng `lock` giúp giới hạn vùng đồng bộ cho trạng thái nội bộ, tránh vô tình khóa `this` hoặc một đối tượng có thể bị code bên ngoài dùng làm monitor.

### 6.1. Khóa phải giống nhau

Đoạn sau không bảo vệ cùng một dữ liệu:

```java
private final Object lockA = new Object();
private final Object lockB = new Object();

void write() {
    synchronized (lockA) {
        sharedValue = 10;
    }
}

int read() {
    synchronized (lockB) {
        return sharedValue;
    }
}
```

Hai khối dùng hai monitor khác nhau, nên không có quan hệ unlock/lock trên cùng monitor. Việc cả hai cùng có từ khóa `synchronized` không đủ để tạo HB giữa chúng. Mọi luồng truy cập trạng thái cần tuân theo cùng một quy ước khóa hoặc cơ chế đồng bộ khác.

### 6.2. Không giữ khóa lâu hơn cần thiết

Khối synchronized nên bảo vệ đúng trạng thái dùng chung và giữ thời gian ngắn. Tránh gọi dịch vụ mạng, chờ I/O, thực thi callback không tin cậy hoặc thực hiện công việc lâu bên trong khóa, vì điều đó có thể làm giảm khả năng tiến triển của các luồng khác và tăng nguy cơ deadlock.

## 7. Dùng Lock và Atomic cho nhu cầu cụ thể

### 7.1. `Lock` có ngữ nghĩa bộ nhớ tương ứng với monitor

Giao diện `Lock` và các triển khai như `ReentrantLock` cho phép kiểm soát khóa linh hoạt hơn: `tryLock()`, khóa có timeout, khóa có thể interrupt và nhiều `Condition`. Khi khóa và mở khóa thành công theo hợp đồng, thao tác unlock có quan hệ hiển thị với lần lock thành công tiếp theo trên cùng khóa.

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class LockedCounter {
    private final Lock lock = new ReentrantLock();
    private int count;

    public void increment() {
        lock.lock();
        try {
            count++;
        } finally {
            lock.unlock();
        }
    }

    public int value() {
        lock.lock();
        try {
            return count;
        } finally {
            lock.unlock();
        }
    }
}
```

Luôn mở khóa trong `finally` sau khi đã khóa thành công, để ngoại lệ không làm khóa bị giữ mãi. Nếu dùng `tryLock()`, chỉ gọi `unlock()` khi luồng thực sự lấy được khóa.

Với vùng tới hạn đơn giản, `synchronized` thường dễ đọc và ít lỗi hơn. Chọn `Lock` khi cần tính năng cụ thể của API, không chỉ vì nghĩ rằng nó mặc định nhanh hơn.

### 7.2. `AtomicInteger` cho thao tác nguyên tử trên một biến

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int increment() {
        return count.incrementAndGet();
    }

    public int value() {
        return count.get();
    }
}
```

`incrementAndGet()` là thao tác đọc–cập nhật–ghi nguyên tử. Các lớp trong nhóm `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, `AtomicReference` và các biến thể mảng/field updater cung cấp những phép toán nguyên tử phù hợp với kiểu dữ liệu.

Một thao tác cập nhật đơn giản có thể dùng hàm cập nhật nguyên tử:

```java
AtomicInteger count = new AtomicInteger();
int updated = count.updateAndGet(current -> current + 1);
System.out.println(updated); // 1
```

Hàm truyền vào các phương thức cập nhật kiểu này nên thuần và không có side effect, vì trong một số tình huống thao tác cập nhật có thể được thử lại. Nếu cần kiểm tra điều kiện và báo chính xác việc đặt chỗ thành công hay thất bại, dùng vòng lặp CAS:

```java
static boolean reserveOne(AtomicInteger stock) {
    while (true) {
        int current = stock.get();
        if (current <= 0) {
            return false;
        }
        if (stock.compareAndSet(current, current - 1)) {
            return true;
        }
    }
}
```

CAS (compare-and-set) chỉ cập nhật nếu giá trị hiện tại vẫn bằng giá trị đã đọc. Nếu luồng khác thay đổi trước, vòng lặp đọc lại và thử lại.

### 7.3. Atomic không tự bảo vệ nhiều biến như một giao dịch

Nếu invariant phụ thuộc hai trường, ví dụ `available` và `reserved` phải luôn có tổng bằng tổng hàng ban đầu, việc dùng hai `AtomicInteger` riêng không tự bảo đảm cả cặp thay đổi cùng lúc. Dùng một khóa chung, một đối tượng trạng thái bất biến được thay thế nguyên tử qua `AtomicReference`, hoặc thiết kế cấu trúc phù hợp với invariant.

## 8. Quan hệ happens-before từ Thread và API đồng thời

JMM không chỉ định nghĩa `volatile` và monitor. Các API quản lý luồng và tác vụ cũng công bố những bảo đảm bộ nhớ quan trọng.

### 8.1. `Thread.start()` và `Thread.join()`

Các thao tác trong luồng gọi `start()` xảy ra trước mọi hành động của luồng được khởi chạy. Tương tự, mọi hành động trong một luồng xảy ra trước khi một luồng khác phát hiện luồng đó đã kết thúc qua `join()`.

```java
public class ThreadHappensBeforeDemo {
    private int result;

    public static void main(String[] args) throws InterruptedException {
        ThreadHappensBeforeDemo demo = new ThreadHappensBeforeDemo();

        Thread worker = new Thread(() -> demo.result = 42);
        worker.start();
        worker.join();

        System.out.println(demo.result); // 42
    }
}
```

Luồng chính gọi `join()` và chỉ tiếp tục sau khi worker kết thúc. Ghi `result = 42` trong worker xảy ra trước phần đọc sau khi `join()` trở về. Trong ví dụ này, không cần khai báo `result` là volatile chỉ để truyền kết quả sau khi join hoàn tất.

### 8.2. `ExecutorService` và `Future.get()`

Java hiện đại thường dùng executor thay vì tự quản lý vòng đời từng luồng. Hợp đồng bộ nhớ của `ExecutorService` nêu rằng thao tác trong luồng trước khi submit task xảy ra trước các thao tác trong task; các thao tác trong task xảy ra trước khi lấy kết quả thành công qua `Future.get()`.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureHappensBeforeDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            int input = 20; // Được thiết lập trước khi submit

            Future<Integer> future = executor.submit(() -> input * 2);
            int result = future.get();

            System.out.println(result); // 40
        } finally {
            executor.shutdown();
        }
    }
}
```

`Future.get()` đợi task hoàn tất nếu cần và trả kết quả. Bảo đảm happens-before của API giúp luồng nhận kết quả quan sát các thao tác mà task đã thực hiện trước khi hoàn thành. Không cần tự thêm một biến cờ volatile chỉ để công bố kết quả của chính Future.

### 8.3. Tiện ích đồng thời khác

Các cấu trúc như `CountDownLatch`, `Semaphore`, `CyclicBarrier`, `Phaser`, `BlockingQueue` và các concurrent collection đều có hợp đồng đồng bộ/bộ nhớ riêng. Khi dùng, đọc tài liệu API của chính cơ chế đó thay vì tự thêm cờ volatile quanh mọi thao tác.

Ví dụ, `BlockingQueue` không chỉ chuyển dữ liệu giữa producer và consumer; các thao tác đưa phần tử vào và lấy phần tử ra còn thiết lập quan hệ hiển thị theo hợp đồng của concurrent collection. Nếu producer khởi tạo một đối tượng trước khi đưa vào queue, consumer lấy phần tử theo cơ chế queue sẽ có bảo đảm nhìn thấy các thao tác trước khi đưa phần tử vào.

## 9. Công bố đối tượng an toàn (safe publication)

Một đối tượng được khởi tạo xong trong một luồng nhưng tham chiếu được chuyển sang luồng khác mà không có quan hệ đồng bộ phù hợp có thể bị quan sát không an toàn. Người đọc có thể không có bảo đảm nhìn thấy đầy đủ trạng thái đã khởi tạo theo cách code dự kiến.

Một số cách công bố an toàn thường dùng:

- Gán tham chiếu vào trường `volatile`, sau khi hoàn tất khởi tạo.
- Gán và đọc tham chiếu dưới cùng một khóa `synchronized`/`Lock`.
- Công bố qua cấu trúc đồng thời có hợp đồng bộ nhớ rõ ràng, như concurrent collection hoặc `Future`.
- Khởi tạo qua static initializer hoặc khởi tạo trường static theo quy tắc khởi tạo lớp của JVM.
- Dùng đối tượng bất biến với các trường `final`, được xây dựng đúng và không để `this` thoát khỏi constructor.

Ví dụ công bố qua volatile:

```java
final class Configuration {
    final String endpoint;
    final int timeoutSeconds;

    Configuration(String endpoint, int timeoutSeconds) {
        this.endpoint = endpoint;
        this.timeoutSeconds = timeoutSeconds;
    }
}

class ConfigurationHolder {
    private volatile Configuration current;

    void reload() {
        Configuration next =
                new Configuration("https://service.example", 10);
        current = next; // volatile write công bố đối tượng
    }

    Configuration current() {
        return current; // volatile read
    }
}
```

Luồng đọc quan sát tham chiếu qua volatile read sẽ có quan hệ HB với volatile write công bố tham chiếu đó. Các trường đã khởi tạo trước thao tác công bố có thể được quan sát theo quan hệ này.

### 9.1. Không để `this` thoát khỏi constructor

Ví dụ nguy hiểm:

```java
class UnsafeListener {
    private final int id;

    UnsafeListener(Registry registry, int id) {
        registry.register(this); // this thoát ra khi constructor chưa kết thúc
        this.id = id;
    }
}
```

Nếu `register` công bố tham chiếu cho luồng khác, luồng đó có thể quan sát đối tượng trước khi quá trình khởi tạo hoàn tất. Đặc biệt, bảo đảm đặc biệt dành cho trường `final` yêu cầu đối tượng được xây dựng đúng và không để `this` thoát trong quá trình constructor.

Mẫu tốt hơn là khởi tạo xong trước, sau đó mới đăng ký:

```java
class Listener {
    private final int id;

    Listener(int id) {
        this.id = id;
    }
}

Listener listener = new Listener(7);
registry.register(listener); // công bố sau constructor
```

Việc đăng ký sau constructor vẫn cần cơ chế công bố an toàn nếu registry được truy cập từ nhiều luồng; ví dụ registry đồng bộ hóa hoặc là concurrent collection phù hợp.

### 9.2. Trường `final` không làm đối tượng mutable trở nên thread-safe

```java
final class Settings {
    final java.util.List<String> names = new java.util.ArrayList<>();
}
```

Tham chiếu `names` không thể gán lại sau khi khởi tạo, nhưng nội dung list vẫn có thể bị sửa. `final` hỗ trợ bảo đảm khởi tạo và ngăn đổi tham chiếu, không tự tạo mutual exclusion hay biến mọi đối tượng được tham chiếu thành bất biến.

Nếu cần chia sẻ cấu hình ổn định, hãy dùng cấu trúc bất biến, bản sao không thể sửa hoặc đồng bộ hóa mọi thao tác đọc/ghi mutable state theo cùng hợp đồng.

## 10. Phân biệt ba bảo đảm qua ví dụ

| Cơ chế | Atomicity | Visibility | Ordering |
| --- | --- | --- | --- |
| Đọc/ghi đơn lẻ biến `int` | Có cho thao tác đơn lẻ | Không tự tạo quan hệ liên luồng | Không tự tạo HB |
| `volatile int value` | Đọc/ghi đơn lẻ nguyên tử | Có qua volatile write/read tương ứng | Có quy tắc đồng bộ và ràng buộc thứ tự |
| `volatile int count; count++` | **Không** cho cả phép tăng | Có cho đọc/ghi biến volatile | Có, nhưng không ngăn mất cập nhật |
| `synchronized` trên cùng monitor | Vùng tới hạn được loại trừ lẫn nhau | Có qua unlock/lock | Có quan hệ HB |
| `AtomicInteger.incrementAndGet()` | Có cho phép tăng nguyên tử | Có theo hợp đồng atomic | Có ngữ nghĩa bộ nhớ của thao tác atomic |
| `Future.get()` sau khi task hoàn tất | Không tự biến mọi thao tác thành một giao dịch | Có bảo đảm nhìn thấy thao tác của task trước khi lấy kết quả | Có quan hệ HB theo hợp đồng executor/future |

Không có một từ khóa duy nhất thay thế được mọi cơ chế. Chọn theo **đơn vị dữ liệu cần bảo vệ** và **loại bảo đảm cần có**.

## 11. Các cách hiểu sai thường gặp

| Hiểu sai | Cách hiểu đúng |
| --- | --- |
| “Mã nguồn viết trước thì luồng khác chắc chắn thấy trước.” | Thứ tự trong một luồng không tự tạo quan hệ HB với luồng khác. |
| “Biến volatile làm mọi phép toán trên biến nguyên tử.” | Đọc/ghi đơn lẻ được bảo đảm; phép ghép như `++` vẫn không nguyên tử. |
| “Synchronized ở hai nơi bất kỳ đều đồng bộ với nhau.” | Phải khóa cùng monitor (hoặc cùng cơ chế khóa tương ứng) mới tạo quan hệ cần thiết. |
| “Sleep một lúc là luồng khác chắc chắn thấy dữ liệu.” | `Thread.sleep()` không thiết lập happens-before. |
| “In ra console làm dữ liệu tự hiển thị.” | Không dùng side effect như logging để thay cơ chế đồng bộ có hợp đồng. |
| “Mọi trường long/double luôn nguyên tử theo JLS.” | Biến không volatile có ngoại lệ đặc tả; dùng volatile hoặc đồng bộ nếu cần bảo đảm. |
| “Final nghĩa là toàn bộ đối tượng bất biến.” | Final ngăn gán lại biến; đối tượng được tham chiếu vẫn có thể mutable. |
| “Future chỉ trả kết quả, không liên quan JMM.” | Hợp đồng executor/future có quan hệ happens-before rõ ràng. |
| “Data race chỉ là hai luồng cùng ghi.” | Một đọc và một ghi xung đột không được sắp thứ tự HB cũng có thể là data race. |
| “Không nhìn thấy lỗi trong kiểm thử nghĩa là code an toàn.” | Data race có thể phụ thuộc JVM, CPU, tối ưu hóa và lịch thực thi; cần lập luận theo JMM. |

## 12. Quy trình chọn cơ chế đồng bộ

Khi thiết kế trạng thái dùng chung, hãy trả lời theo thứ tự:

1. **Có chia sẻ mutable state không?** Nếu không, ưu tiên dữ liệu cục bộ hoặc đối tượng bất biến.
2. **Một lần đọc/ghi đơn lẻ đã đủ chưa?** Nếu chỉ công bố một trạng thái độc lập như cờ dừng hoặc tham chiếu snapshot, cân nhắc volatile.
3. **Có thao tác đọc–sửa–ghi hoặc invariant nhiều trường không?** Dùng atomic phù hợp cho một biến, hoặc khóa chung cho nhóm trạng thái.
4. **Có chờ, hủy hoặc điều phối tác vụ không?** Dùng `ExecutorService`, `Future`, `BlockingQueue`, `CountDownLatch` hoặc API đồng thời theo hợp đồng thay vì tự dựng cờ và vòng lặp chờ.
5. **Đối tượng được công bố bằng cách nào?** Xác định rõ volatile, cùng monitor, concurrent collection, future hoặc cơ chế an toàn khác.
6. **Có cùng một quy tắc cho mọi đường đọc/ghi không?** Một trường được bảo vệ bằng nhiều khóa khác nhau hoặc vừa volatile vừa sửa không theo quy tắc sẽ khó lập luận.

Đừng dùng `volatile` hoặc `synchronized` chỉ để “thử cho hết race”. Hãy mô tả invariant, xác định các thao tác cần quan hệ HB và chọn cơ chế nhỏ nhất có thể chứng minh đáp ứng hợp đồng.

## 13. Bài tập tự kiểm tra

1. Hai luồng cùng gọi `count++` trên một trường `int`. Giải thích các bước đọc–sửa–ghi và vì sao có thể mất cập nhật.
2. Đổi trường trên thành `volatile int`. Điều gì được cải thiện? Vì sao vẫn chưa có phép tăng nguyên tử?
3. Viết ví dụ cờ `ready` và dữ liệu `message`; thêm volatile vào cờ và xác định thứ tự ghi/đọc cần thiết.
4. Viết bộ đếm bằng `synchronized`, `ReentrantLock` và `AtomicInteger`. So sánh đơn vị trạng thái mà mỗi cơ chế bảo vệ.
5. Tạo một worker ghi kết quả rồi kết thúc; luồng chính gọi `join()`. Giải thích vì sao kết quả có thể được đọc sau join mà không cần biến kết quả volatile chỉ cho lần truyền này.
6. Submit task vào `ExecutorService`, lấy `Future` và gọi `get()`. Xác định các cạnh happens-before giữa luồng submit, task và luồng nhận kết quả.
7. Viết một lớp cấu hình có trường final và công bố qua volatile. Sau đó thử để `this` thoát trong constructor; giải thích bảo đảm nào bị ảnh hưởng.
8. Nêu ví dụ trong đó hai trường phải thay đổi cùng nhau. Vì sao hai `AtomicInteger` riêng lẻ không đủ để bảo vệ invariant của cặp?

## Tài liệu tham khảo

- [Java Language Specification, Java SE 25 – Chapter 17: Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html) — mô hình bộ nhớ, data race, happens-before, volatile, monitor và final-field semantics.
- [Java Language Specification – §17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4) — quan hệ đồng bộ và bảo đảm data-race-free.
- [Java Language Specification – §17.7 Non-Atomic Treatment of double and long](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.7) — ngoại lệ đọc/ghi không nguyên tử của long/double không volatile.
- [Java SE 25 API – `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) và [`Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — quan hệ bộ nhớ khi submit task và lấy kết quả.
- [Java SE API – `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html) — ngữ nghĩa đồng bộ bộ nhớ của thao tác lock/unlock.
- [Java SE 25 API – `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — các thao tác cập nhật nguyên tử.
- [JSR 133: Java Memory Model and Thread Specification](https://www.cs.umd.edu/~pugh/java/memoryModel/jsr-133-faq.html) — bối cảnh và giải thích mô hình bộ nhớ được chuẩn hóa từ Java 5.
