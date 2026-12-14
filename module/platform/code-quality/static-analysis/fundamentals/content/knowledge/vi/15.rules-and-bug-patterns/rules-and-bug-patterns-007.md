# Lỗi đồng thời và giới hạn mô hình khóa, bộ nhớ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **data race**, **race condition**, **lost update**, **check-then-act**, **deadlock**, **lỗi công bố đối tượng** (*unsafe publication*) và lỗi về **tính nhìn thấy bộ nhớ** (*visibility*) trong Java.
- Giải thích quan hệ **happens-before** của Java Memory Model (JMM) và vì sao `volatile` không thay thế phép cập nhật nguyên tử hay khóa cho một bất biến nhiều bước.
- Vẽ đồ thị các đối tượng khóa, xác định khi nào hai lệnh `synchronized` thật sự dùng **cùng monitor**, và nhận ra một chu trình thứ tự lấy khóa có thể dẫn đến deadlock.
- Hiểu hai hướng phân tích phổ biến: **lockset analysis** và **happens-before analysis**, cùng yêu cầu mô hình hóa luồng, đối tượng, alias và hiệu ứng phương thức.
- Phân tích **false positive** khi mô hình quá bảo thủ và **false negative** khi thiếu đường chạy, mất alias hoặc giả định sai về khóa/bộ nhớ.
- Viết ví dụ Java và kiểm thử có điều khiển lịch thực thi để tái hiện lỗi khi phù hợp, đồng thời nêu ranh giới giữa **cảnh báo tĩnh** và **bằng chứng runtime**.
- Đọc kết quả công cụ trong IDE, build và CI với giả định rõ ràng về Java, thư viện, bytecode, thread và phạm vi phân tích.

Bài thuộc chương **Luật và mẫu lỗi** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun khảo sát phân tích tĩnh mã nguồn/bytecode Java: từ CFG, luồng dữ liệu và diễn giải trừu tượng tới phát hiện lỗi, nguy cơ bảo mật, nhận diện false positive và tích hợp công cụ vào IDE, build, CI. Ở bài này, một đường điều khiển **đơn luồng** chưa đủ: lỗi có thể chỉ xuất hiện khi **hai hoặc nhiều luồng xen kẽ những thao tác lên cùng trạng thái**.

> **Ý chính:** Không phải cứ có `synchronized` thì mọi truy cập đều an toàn; cũng không phải cứ có hai luồng truy cập cùng đối tượng thì chắc chắn xảy ra race. Phải xác định **vị trí bộ nhớ**, **đối tượng khóa thật**, **thứ tự happens-before**, **đường đi khả thi** và **thuộc tính được kiểm tra**.

## 1. Những lớp lỗi đồng thời thường bị gộp làm một

| Loại vấn đề | Đặc trưng | Hậu quả điển hình |
|---|---|---|
| **Data race** | Hai hành động truy cập cùng một biến, ít nhất một là ghi, và **không được sắp thứ tự bởi happens-before** | Kết quả không được bảo đảm theo trực giác tuần tự; có thể đọc giá trị cũ hoặc gặp xen kẽ không mong muốn |
| **Race condition** | Kết quả đúng/sai phụ thuộc thứ tự hay thời điểm các sự kiện | Check-then-act, cập nhật sai chính sách, trạng thái nghiệp vụ không nhất quán |
| **Lost update** | Hai luồng đọc một giá trị cũ rồi cùng ghi kết quả tính từ đó | Bộ đếm tăng hai lần nhưng kết quả chỉ tăng một |
| **Visibility/publication** | Luồng đọc không có bảo đảm nhìn thấy trạng thái do luồng khác công bố | Trạng thái cũ hoặc trạng thái đối tượng chưa được công bố đúng cách |
| **Deadlock** | Các luồng cùng chờ khóa/tài nguyên, tạo chu trình chờ không thể tiến | Chương trình hoặc một nhóm công việc bị kẹt |
| **Check-then-act / TOCTOU** | Kiểm tra điều kiện và hành động dựa trên điều kiện không nguyên tử | Điều kiện hết đúng trước lúc sử dụng |
| **Inconsistent locking** | Những đường truy cập cùng trạng thái dùng các khóa khác nhau | Khóa không tạo được sự loại trừ lẫn nhau cần thiết |

**Data race** là thuật ngữ có định nghĩa kỹ thuật gắn với JMM. **Race condition** rộng hơn: một luồng có thể dùng những thao tác riêng lẻ hoàn toàn atomic nhưng vẫn sai về logic khi ghép chúng thành một quy trình nhiều bước.

Ví dụ, `ConcurrentHashMap` cung cấp các thao tác thread-safe, nhưng hai lời gọi `containsKey` rồi `put` **không trở thành một thao tác nguyên tử duy nhất** chỉ vì từng lời gọi an toàn.

### Sơ đồ hai trục khi phân loại

```text
           SAI VỀ ĐỒNG BỘ BỘ NHỚ?
                    |
            data race / visibility
                    |
                    v
          SAI VỀ BẤT BIẾN NGHIỆP VỤ?
                    |
        check-then-act / lost update
                    |
                    v
           LỆNH CÓ THỂ TIẾN ĐƯỢC?
                    |
          deadlock / liveness failure
```

Các nhóm có thể giao nhau nhưng **không tương đương**. Một công cụ tốt nên nêu **quy tắc cụ thể** thay vì gắn nhãn chung “concurrency issue”.

## 2. Shared heap và data race: ví dụ tăng bộ đếm

Xét:

```java
final class PlainCounter {
    int count;

    void increment() {
        count++; // Không phải một phép tăng nguyên tử.
    }

    int get() {
        return count;
    }
}
```

Trong bối cảnh hai luồng cùng gọi `increment()` trên **một đối tượng `PlainCounter`**, biểu thức `count++` là thao tác đọc–tính–ghi về mặt ý nghĩa:

```text
Giá trị ban đầu count = 0

          Thread A                     Thread B
      đọc count -> 0
                                      đọc count -> 0
      tính 0 + 1 -> 1
                                      tính 0 + 1 -> 1
      ghi count = 1
                                      ghi count = 1

Kết quả cuối: 1 thay vì 2.
```

Đây là một **lịch xen kẽ khả dĩ** dẫn đến *lost update*. Không có bảo đảm rằng lỗi sẽ xảy ra trên **mọi lần chạy**. Compiler, JVM, CPU và lập lịch có thể thay đổi cách hành động được thực thi; không nên khẳng định `count++` được biên dịch thành đúng ba lệnh máy cố định.

Một bộ phân tích tĩnh cần biết ít nhất:

1. Hai đường gọi có thể **chạy song song** không?
2. `this` ở hai lời gọi có thể tham chiếu đến **cùng `PlainCounter`** không?
3. Những hành động đọc và ghi trên `count` có **happens-before** hay một cơ chế đồng bộ phù hợp không?
4. Thuộc tính cần kiểm tra là **không có data race** hay **mỗi lời gọi increment tăng bộ đếm đúng một lần**?

Nếu các luồng dùng **hai đối tượng `PlainCounter` khác nhau**, ta không có xung đột trên cùng trường của cùng đối tượng chỉ từ ví dụ này. Nếu một đối tượng chỉ được dùng trong một luồng, phân tích đa luồng không nên tự bịa ra một race.

## 3. Hai cách sửa counter: monitor và thao tác atomic

### Dùng chung một monitor với `synchronized`

```java
final class SynchronizedCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int get() {
        return count;
    }
}
```

Hai phương thức instance `synchronized` sử dụng **monitor của `this`**. Khi nhiều luồng gọi trên cùng một đối tượng, việc truy cập `count` trong các phương thức được khóa tương ứng; việc nhả monitor và lấy lại **cùng monitor** cung cấp quan hệ đồng bộ theo JMM.

Điều kiện quan trọng: **mọi đường truy cập trạng thái cần được bảo vệ phải dùng kỷ luật khóa nhất quán**. Nếu còn một phương thức `unsafeSet(int x) { count=x; }` không đồng bộ, lời hứa bảo vệ toàn bộ `count` không còn đúng.

### Dùng `AtomicInteger`

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int get() {
        return count.get();
    }
}
```

`incrementAndGet()` cung cấp thao tác tăng nguyên tử cho **biến atomic này**. Không cần một monitor riêng để bảo đảm tính nguyên tử của phép tăng đơn lẻ.

**Giới hạn:** Nếu invariant bao gồm **nhiều trường**, ví dụ `available + reserved == total`, việc chuyển riêng từng trường sang atomic **không tự động** biến cả giao dịch cập nhật nhiều trường thành nguyên tử. Khi ấy cần một thiết kế đồng bộ bao phủ toàn bộ bất biến hoặc cấu trúc dữ liệu đồng thời thích hợp.

| Cách triển khai | Bảo vệ được gì? | Chưa tự giải quyết gì? |
|---|---|---|
| `count++` trên `int` thường | Không có bảo đảm atomic cho phép tăng nhiều luồng | Lost update, data race |
| `volatile int count` rồi `count++` | Có quy tắc visibility/order cho từng truy cập volatile | Phép tăng **vẫn không atomic** |
| `synchronized increment/get` cùng monitor | Loại trừ lẫn nhau và quan hệ bộ nhớ cho các đường dùng đúng monitor | Đường truy cập không theo monitor; logic phức tạp khác |
| `AtomicInteger.incrementAndGet` | Tăng một biến theo thao tác atomic | Bất biến nhiều đối tượng/trường |

## 4. Java Memory Model và quan hệ happens-before

Java Memory Model mô tả những hành vi nào hợp lệ khi nhiều luồng đọc/ghi bộ nhớ và dùng các hành động đồng bộ. Một cách hữu ích để suy luận là quan hệ:

\[
a\xrightarrow{hb}b
\]

nghĩa là hành động `a` **happens-before** hành động `b`. Đây là quan hệ thứ tự theo đặc tả, **không đồng nhất với đồng hồ vật lý**. Nếu có `a\xrightarrow{hb}b`, chương trình nhận được những bảo đảm về thứ tự/tính nhìn thấy tương ứng mà JMM quy định.

Những nguồn happens-before quan trọng:

| Cơ chế | Quan hệ cơ bản |
|---|---|
| **Program order** | Các hành động trong cùng luồng được sắp theo thứ tự chương trình theo quy tắc JMM |
| **Monitor** | Một lần **unlock** trên monitor `m` happens-before lần **lock tiếp theo** trên **cùng monitor `m`** |
| **Volatile** | Một lần ghi volatile happens-before lần đọc volatile **sau đó** của cùng trường theo thứ tự đồng bộ |
| **Thread start** | Lời gọi `thread.start()` happens-before các hành động trong luồng được khởi động |
| **Thread join** | Các hành động của một luồng happens-before hành động của luồng khác sau khi phát hiện luồng đó đã kết thúc, ví dụ `join()` thành công |
| **Tính bắc cầu** | Nếu `a hb b` và `b hb c`, thì `a hb c` |

Trong phân tích tĩnh, câu hỏi không chỉ là “có `synchronized` hoặc `volatile` xuất hiện không?” mà là **hành động đồng bộ nào bảo đảm thứ tự giữa chính hai truy cập đang xét**.

### Một ví dụ không có data race do `join`

```java
final class JoinExample {
    static int compute() throws InterruptedException {
        final int[] holder = new int[1];

        Thread worker = new Thread(() -> holder[0] = 42);
        worker.start();
        worker.join();

        return holder[0]; // 42 sau khi join thành công.
    }
}
```

Trong ví dụ, luồng worker ghi `holder[0]`; lời đọc ở luồng gọi chỉ diễn ra **sau khi `join()` thành công**. Quan hệ `join` tạo happens-before từ hành động worker tới lời đọc sau `join`. Một công cụ bỏ qua mô hình `Thread.join` có thể nhầm đây là truy cập không đồng bộ.

Đừng suy rằng `Thread.sleep(...)` tạo quan hệ đồng bộ tương tự. Việc chờ một khoảng thời gian **không phải bằng chứng JMM** rằng một ghi từ luồng khác đã xảy ra và sẽ được đọc đúng cách.

## 5. `volatile`: visibility không bằng nguyên tử cho cả biểu thức

`volatile` tạo những ràng buộc quan trọng về visibility và ordering. Nhưng:

```java
final class VolatileCounter {
    volatile int value;

    void increase() {
        value++; // Vẫn là read-modify-write không nguyên tử.
    }
}
```

Hai luồng có thể cùng đọc một giá trị `value` và ghi cùng kết quả. **Mỗi lần đọc/ghi volatile có ngữ nghĩa đồng bộ**, nhưng nhiều hành động tạo thành `value++` không được gộp thành một đơn vị nguyên tử.

### Trường hợp `volatile` thường phù hợp

```java
final class StopFlag {
    private volatile boolean stopped;

    void stop() {
        stopped = true;
    }

    void runLoop() {
        while (!stopped) {
            doOneSmallUnitOfWork();
        }
    }

    private void doOneSmallUnitOfWork() {
        // Công việc có thể được hủy theo cờ giữa các lượt.
    }
}
```

Với cấu trúc đơn giản này, một luồng ghi `stopped=true`; luồng khác đọc lại trường volatile tại các lượt vòng lặp và có thể nhìn thấy trạng thái dừng theo bảo đảm đồng bộ. Tuy nhiên nếu công việc bị **chặn vô thời hạn** trong `doOneSmallUnitOfWork` hoặc không quay lại vòng kiểm tra, `volatile` không tự đánh thức nó; cần thiết kế hủy tác vụ phù hợp.

### Trường hợp `volatile` chưa đủ: check rồi đọc lại

```java
final class Label {
    volatile String text = "ready";

    int length() {
        if (text != null) {
            return text.length(); // Hai lần đọc text riêng biệt.
        }
        return 0;
    }

    void clear() {
        text = null;
    }
}
```

Lịch có thể xảy ra:

```text
Thread A                    Thread B
if (text != null) -> true
                            text = null
return text.length()
       ^
       lần đọc thứ hai thấy null -> NullPointerException
```

Đối với ví dụ trường `String`, một cách xử lý:

```java
int length() {
    String snapshot = text;
    return snapshot == null ? 0 : snapshot.length();
}
```

`snapshot` giữ **một tham chiếu cục bộ**, nên việc luồng khác gán lại trường `text` không làm tham chiếu cục bộ trở thành `null`. Do `String` là bất biến, thao tác `length()` trên chuỗi đã lấy là phù hợp.

**Không tổng quát hóa** sang mọi đối tượng có thể biến đổi: luồng khác có thể sửa **nội dung đối tượng** dù tham chiếu cục bộ không bị gán lại. Khi cần bất biến xuyên nhiều bước, vẫn có thể phải khóa hoặc dùng kiểu dữ liệu thread-safe.

## 6. Khóa nào thật sự bảo vệ dữ liệu? Vấn đề định danh monitor

Mỗi đối tượng Java có monitor được dùng bởi `synchronized`. Hai khối chỉ loại trừ lẫn nhau khi chúng thực sự lấy **cùng một monitor**.

### Khóa sai: ghi và đọc dưới hai monitor độc lập

```java
final class WrongLocks {
    private final Object writeLock = new Object();
    private final Object readLock = new Object();
    private int value;

    void set(int next) {
        synchronized (writeLock) {
            value = next;
        }
    }

    int get() {
        synchronized (readLock) {
            return value;
        }
    }
}
```

`writeLock` và `readLock` là **hai đối tượng khác nhau**. Một luồng có thể vào `set` trong khi luồng khác vào `get`; hai khối synchronized **không tạo mutual exclusion giữa chúng** và không cung cấp quan hệ unlock→lock trên cùng monitor cho hai hành động này. Đó là một ví dụ kỷ luật khóa **không nhất quán**, có nguy cơ data race trên `value`.

### Khóa đúng: cả hai đường dùng cùng đối tượng

```java
final class SharedLock {
    private final Object lock = new Object();
    private int value;

    void set(int next) {
        synchronized (lock) {
            value = next;
        }
    }

    int get() {
        synchronized (lock) {
            return value;
        }
    }
}
```

Khi các lời gọi trên **cùng `SharedLock` instance**, chúng dùng **cùng trường `lock`**. Phân tích cần giữ quan hệ alias từ hai câu `synchronized(lock)` tới một monitor.

**Ngược lại**, nếu analyzer chỉ đọc tên biến `lock` nhưng không phân biệt instance, nó có thể tưởng khóa của hai đối tượng `SharedLock` khác nhau là cùng một monitor và suy ra quan hệ bảo vệ không có thật. Tên trường giống nhau **không chứng minh object identity giống nhau**.

### Kiểm tra monitor qua đồ thị tham chiếu

```text
Instance X                      Instance Y

X.lock -> [monitor M1]          Y.lock -> [monitor M2]
X.value                         Y.value

M1 != M2 cho hai instance khác nhau.

Trong một instance X:
set(...) -> M1
get()    -> M1   => cùng monitor bảo vệ X.value.
```

Điều cốt lõi là **object/alias analysis**; CFG hoặc tìm kiếm từ khóa `synchronized` riêng lẻ không giải quyết được bài toán.

## 7. `ReentrantLock`: đúng lock và đúng đường giải phóng

Ngoài intrinsic monitor, Java có `java.util.concurrent.locks.ReentrantLock`:

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

`try/finally` bảo đảm nhả khóa trên những đường thoát khi đã lấy khóa thành công, kể cả khi thân có ngoại lệ. Không viết:

```java
lock.lock();
updateState();  // Có thể ném ngoại lệ.
lock.unlock();   // Có thể không được thực thi.
```

vì lỗi trong `updateState()` có thể khiến khóa vẫn bị giữ, gây treo những luồng khác. `unlock()` cũng cần được gọi **bởi luồng đang giữ lock**; không thể coi nó như thao tác mở khóa tùy ý.

### Phân tích tĩnh phải hiểu API khóa

Nếu một công cụ chỉ nhận ra `monitorenter`/`monitorexit` của `synchronized` nhưng **không mô hình hóa `ReentrantLock.lock/unlock`**, nó có thể báo race sai khi dữ liệu đã được bảo vệ đúng; hoặc bỏ sót việc không giải phóng khóa trên đường ngoại lệ.

Các chi tiết như `tryLock`, timeout, interruption và reentrancy khiến lockset phụ thuộc điều kiện đường đi, trạng thái trả về và luồng đang giữ khóa.

## 8. Deadlock do thứ tự lấy khóa trái ngược

Lỗi đồng thời không chỉ là đọc/ghi dữ liệu. Hai luồng có thể **cùng giữ một khóa và chờ khóa của nhau**.

Giả sử hai đối tượng tài khoản có monitor riêng:

```java
final class Account {
    final Object lock = new Object();
    int balance;

    Account(int balance) {
        this.balance = balance;
    }
}

final class Transfer {
    static void move(Account from, Account to, int amount) {
        synchronized (from.lock) {
            synchronized (to.lock) {
                from.balance -= amount;
                to.balance += amount;
            }
        }
    }
}
```

Nếu hai luồng gọi:

```java
// Thread 1:
Transfer.move(accountA, accountB, 10);

// Thread 2:
Transfer.move(accountB, accountA, 5);
```

thì có thể có lịch:

```text
Thread 1                      Thread 2
lấy A.lock
                              lấy B.lock
chờ B.lock
                              chờ A.lock

Thread 1 giữ A, chờ B.
Thread 2 giữ B, chờ A.
=> chu trình chờ; không luồng nào tiến được.
```

Đây là **deadlock khả dĩ** nếu `accountA` và `accountB` là hai đối tượng khác nhau và hai luồng cùng tới trạng thái đó. Nếu hai tham số trỏ **cùng một tài khoản**, Java intrinsic monitor là reentrant: một luồng có thể lấy lại monitor mình đang giữ, và ví dụ **không tạo deadlock kiểu A↔B**. Vì thế phân tích alias là thiết yếu cả với quy tắc deadlock.

### Lock-order graph

Từ những đoạn lấy khóa lồng nhau, một bộ phân tích có thể xây dựng đồ thị:

```text
Khi move(A,B): A.lock --> B.lock
Khi move(B,A): B.lock --> A.lock

             +----------+
             v          |
           A.lock ---> B.lock

Chu trình là dấu hiệu nguy cơ deadlock.
```

**Chu trình trong đồ thị thứ tự khóa là ứng viên**, chưa đủ để khẳng định một deadlock runtime: phải có đường gọi khả thi, khóa thực sự khác nhau, các luồng có thể đồng thời giữ/chờ chúng, và không có cơ chế làm đứt chu trình.

### Cách phòng ngừa: thứ tự khóa nhất quán

Một phương án dùng **ID duy nhất, ổn định** cho mỗi tài khoản:

```java
final class OrderedAccount {
    final long uniqueId; // Quy ước: không trùng ID giữa các tài khoản.
    final Object lock = new Object();
    int balance;

    OrderedAccount(long uniqueId, int balance) {
        this.uniqueId = uniqueId;
        this.balance = balance;
    }
}

final class OrderedTransfer {
    static void move(
            OrderedAccount from,
            OrderedAccount to,
            int amount) {
        if (from == to) {
            return;
        }
        if (from.uniqueId == to.uniqueId) {
            throw new IllegalArgumentException("IDs must be unique");
        }

        OrderedAccount first = from.uniqueId < to.uniqueId ? from : to;
        OrderedAccount second = from.uniqueId < to.uniqueId ? to : from;

        synchronized (first.lock) {
            synchronized (second.lock) {
                from.balance -= amount;
                to.balance += amount;
            }
        }
    }
}
```

Cả hai hướng chuyển đều lấy **khóa ID nhỏ trước, ID lớn sau**, nên loại chu trình đảo thứ tự giữa hai khóa đó theo quy ước ID duy nhất. Ví dụ chỉ nói về **thứ tự khóa**, chưa kiểm tra đủ các chính sách tài khoản như số dư không âm, kiểm tra amount, overflow và giao dịch database.

Nếu dùng `System.identityHashCode` để sắp khóa, cần xử lý **trường hợp trùng hash**; giá trị hash không bảo đảm duy nhất. Không nên đưa ví dụ sắp khóa bằng hash mà bỏ qua khả năng va chạm.

## 9. Race condition dù dùng collection concurrent

`ConcurrentHashMap` có các thao tác riêng lẻ thread-safe, nhưng lập trình viên vẫn có thể viết một quy trình nhiều bước không nguyên tử:

```java
import java.util.concurrent.ConcurrentHashMap;

final class Registry {
    private final ConcurrentHashMap<String, String> map =
            new ConcurrentHashMap<>();

    void registerWrong(String key, String value) {
        if (!map.containsKey(key)) {
            map.put(key, value);
        }
    }
}
```

Hai luồng có thể cùng thấy **chưa có key** rồi lần lượt `put`, dẫn đến một đăng ký ghi đè đăng ký trước. Các lời gọi `containsKey` và `put` riêng lẻ có thể thread-safe, nhưng **điều kiện và cập nhật** không tạo thành một thao tác atomic duy nhất.

Nếu yêu cầu là “chỉ đăng ký khi chưa có key”, dùng:

```java
void registerIfAbsent(String key, String value) {
    map.putIfAbsent(key, value);
}
```

`putIfAbsent` gộp điều kiện tồn tại và cập nhật theo đặc tính nguyên tử của API. Đây là ví dụ **race ở tầng nghiệp vụ**, không đồng nghĩa bản thân implementation `ConcurrentHashMap` có data race không hợp lệ.

### Cần kiểm tra cả hợp đồng dữ liệu

`ConcurrentHashMap` không cho phép key hoặc value là `null`. Nếu business logic dùng `null` làm ký hiệu “chưa đăng ký”, phải thiết kế biểu diễn khác. Một quy tắc phân tích tĩnh cần biết **semantics của thư viện**, không chỉ nhìn thấy tên “Concurrent”.

Với collection khác như `HashMap`, truy cập đọc/ghi đồng thời không có đồng bộ còn có thêm vấn đề an toàn luồng của chính cấu trúc. Đừng áp dụng hợp đồng của `ConcurrentHashMap` cho mọi `Map`.

## 10. Công bố đối tượng, `final` và sự khác nhau giữa tham chiếu với nội dung

Một đối tượng được tạo ở một luồng và truy cập ở luồng khác cần được **công bố** qua cơ chế phù hợp. Ví dụ:

```java
final class Config {
    final int limit;
    String label;

    Config() {
        limit = 10;
        label = "ready";
    }
}

final class Holder {
    Config config; // Trường thường, không volatile.

    void publish() {
        config = new Config();
    }

    Config read() {
        return config;
    }
}
```

Nếu `publish()` và `read()` được gọi **trên cùng Holder từ các luồng khác nhau** mà không có cơ chế đồng bộ, tồn tại data race trên `config`. Luồng đọc có thể không nhìn thấy tham chiếu đã công bố kịp thời; các bảo đảm về quan sát trạng thái đối tượng cũng cần xét JMM.

Java có **ngữ nghĩa đặc biệt cho trường `final` được khởi tạo đúng trong constructor**, với điều kiện không làm `this` escape trước khi constructor hoàn tất. Điều đó không có nghĩa:

- Mọi trường khác (`label`) đều được bảo đảm giống `final` trong mọi đường công bố không đồng bộ;
- `final Config config` làm **toàn bộ đối tượng Config bất biến**;
- Một đối tượng được công bố qua tham chiếu thường tự có quan hệ happens-before cho mọi cập nhật sau constructor.

Một cách công bố tham chiếu với visibility thích hợp:

```java
final class PublishedHolder {
    private volatile Config config;

    void publish() {
        config = new Config();
    }

    Config read() {
        return config;
    }
}
```

Nếu luồng đọc quan sát một giá trị `config` được công bố bởi ghi volatile, quan hệ đồng bộ tương ứng giúp nó nhìn thấy các hành động xảy ra trước lần ghi ấy. Nhưng việc **sửa `config.label` về sau không qua đồng bộ** vẫn cần phân tích riêng.

### Không để `this` thoát trong constructor

Nếu constructor đăng ký `this` vào một registry dùng chung hoặc khởi động thread đọc trường của đối tượng **trước khi constructor hoàn tất**, những giả định về invariant và final-field safety có thể không còn phù hợp. Một số rule cảnh báo về *this-escape* xuất phát từ nguy cơ quan sát đối tượng **chưa hoàn tất khởi tạo**, không phải từ một cú pháp `new` “xấu” nói chung.

## 11. Hai hướng phân tích: lockset và happens-before

### 11.1. Lockset analysis

Một cách phân tích race truyền thống theo dõi **tập khóa đang giữ** tại mỗi vị trí truy cập.

Đặt `L(a)` là tập những monitor/lock có thể được giữ, hoặc chắc chắn được giữ, tại hành động `a` tùy định nghĩa của analyzer. Với một cặp truy cập xung đột `a`, `b`:

\[
L(a)\cap L(b)=\varnothing
\]

có thể là **dấu hiệu** không có khóa chung bảo vệ hai hành động.

Tuy nhiên để kết luận chắc chắn, công cụ phải xác định đúng:

- Tập khóa biểu diễn **may-held** hay **must-held**.
- Hai tên khóa có trỏ tới cùng **runtime lock object** không.
- Những truy cập có thể xảy ra **đồng thời** không.
- Có **happens-before khác** ngoài khóa (join, volatile, các primitive đồng bộ) không.
- Đang kiểm tra **data race** hay **quy tắc kỷ luật khóa** (*lock discipline*).

Một rule kỷ luật “mọi truy cập vào `balance` phải dưới `account.lock`” có thể phát cảnh báo ngay cả khi đường đọc hiện tại chỉ chạy đơn luồng. Khi ấy nó kiểm tra **một hợp đồng truy cập**, không khẳng định đã có data race runtime.

### 11.2. Happens-before analysis

Một phân tích happens-before theo dõi quan hệ thứ tự giữa các hành động. Với hai truy cập xung đột trên cùng biến, nếu không có:

\[
a\xrightarrow{hb}b
\quad\text{hoặc}\quad
b\xrightarrow{hb}a,
\]

thì đó là điều kiện quan trọng để xác định **data race** theo JMM. Vẫn cần biết cặp hành động có xuất hiện trong một thực thi hợp lệ và truy cập đúng cùng vị trí bộ nhớ hay không.

Một hệ thống phân tích tĩnh có thể:

- Dựng **CFG** cho từng luồng/lời gọi.
- Dùng **points-to và alias analysis** để biết trường/mảng nào trùng đối tượng.
- Dùng **call graph và summary** cho `Thread.start`, `join`, executor và các API concurrency.
- Dùng **abstract interpretation** để mô tả trạng thái khóa, luồng và heap.
- Dùng **symbolic execution** hoặc kiểm thử điều khiển lịch thực thi để kiểm chứng một lịch lỗi.

Hai cách tiếp cận không loại trừ nhau. Lockset thường rẻ hơn ở một số phạm vi; happens-before có thể phản ánh những quan hệ đồng bộ không thể hiện bằng khóa chung, nhưng mô hình đầy đủ và mở rộng quy mô rất khó.

## 12. False positive: mô hình không nhận ra cùng khóa hoặc thứ tự `join`

Ví dụ `SharedLock` ở phần 6 có cả `set` và `get` giữ **cùng monitor**. Nếu analyzer ghi:

```text
set(): lock = L_set
get(): lock = L_get
L_set != L_get
```

trong khi **runtime `L_set` và `L_get` thực sự là cùng `this.lock`**, nó có thể báo **possible data race** sai. Nguyên nhân không phải Java `synchronized` bị lỗi, mà là **mô hình alias của lock mất độ chính xác**.

Trường hợp khác là `JoinExample` ở phần 4: nếu công cụ không hiểu `join`, nó có thể coi lời đọc sau `join` xung đột với ghi worker. Trong thực tế, những hành động ấy được sắp thứ tự bởi happens-before theo cấu trúc đã cho.

### Còn một loại false positive từ escape analysis

```java
static int localOnly() {
    int[] box = new int[1];
    box[0] = 5;
    return box[0];
}
```

Mảng `box` không được công bố cho luồng khác trong ví dụ. Nếu một mô hình heap quá rộng gộp nó với các mảng có thể chia sẻ ở nơi khác rồi báo race tại `box[0]`, cảnh báo có thể là false positive. Một *escape/thread-confinement analysis* chính xác giúp loại những đối tượng không thể bị luồng khác truy cập.

**Cẩn thận:** “chỉ thấy một luồng trong đoạn code được mở” không chứng minh đối tượng không escape; cần xem các caller và nơi tham chiếu được lưu/truyền.

## 13. False negative: tưởng có khóa chung, bỏ mất đường ghi hoặc thiếu luồng

Với `WrongLocks` ở phần 6, nếu công cụ chỉ nhận ra rằng **hai truy cập đều nằm trong `synchronized`** rồi coi chúng an toàn mà **không xác định monitor identity**, nó có thể bỏ sót data race trên `value`. Đây là false negative do **lập luận khóa không sound**.

Một ví dụ khác:

```java
final class SharedBox {
    int value;
}

final class Helper {
    static void change(SharedBox box) {
        box.value = 99;
    }
}

final class Service {
    static int readAfterExternalChange(SharedBox shared) {
        Helper.change(shared);
        return shared.value;
    }
}
```

Trong ví dụ đơn luồng này, `readAfterExternalChange` trả `99`. Nhưng nếu cùng đối tượng `shared` còn được **luồng khác** sửa và công cụ không mô hình đường ghi ấy, nó có thể suy sai rằng `shared.value` luôn 99 hoặc an toàn trước mọi xen kẽ. Phân tích concurrency cần nhìn **tập đường ghi khả dĩ từ các luồng khác**, không chỉ body của caller hiện tại.

Những nguồn bỏ sót hay gặp:

- Cho rằng mọi field cùng tên `lock` là **cùng monitor** trên các instance khác nhau.
- Không thấy `this` hoặc một tham chiếu đã **escape** sang thread pool/callback.
- Bỏ qua lời gọi thư viện có **side effect**, native code, reflection hoặc dynamic proxy.
- Không phân tích `ExecutorService`, `CompletableFuture`, callback hoặc task được đăng ký.
- Chỉ xem đường trả về bình thường, bỏ qua `finally` hoặc các nhánh xử lý ngoại lệ giữ khóa.
- Giả định mọi hành động của luồng khác đều không thể xen vào, dù không có cơ sở.

**Không có cảnh báo** chỉ có nghĩa scanner không báo theo **rule, phạm vi và mô hình** đang dùng; nó không tự chứng minh chương trình không có mọi race.

## 14. Một kiểm thử có lịch thực thi điều khiển để tái hiện lost update

Kiểm thử concurrency dễ bị **không ổn định (flaky)** nếu phụ thuộc vào `Thread.sleep` để “đợi hai luồng gặp nhau”. Thay vào đó, ta có thể **điều khiển lịch** bằng `CountDownLatch` để chứng minh vấn đề read–modify–write.

Ví dụ JUnit Jupiter (JUnit 5) sau **cố ý tái hiện lỗi**, không phải test yêu cầu hệ thống phải lỗi mãi:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.concurrent.CountDownLatch;
import org.junit.jupiter.api.Test;

class LostUpdateTest {
    static final class Counter {
        int value;
    }

    @Test
    void demonstratesLostUpdateWithControlledInterleaving()
            throws InterruptedException {
        Counter counter = new Counter();
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch allowWrites = new CountDownLatch(1);

        Runnable task = () -> {
            int snapshot = counter.value;
            bothRead.countDown();
            try {
                allowWrites.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
            counter.value = snapshot + 1;
        };

        Thread first = new Thread(task);
        Thread second = new Thread(task);
        first.start();
        second.start();

        bothRead.await();
        allowWrites.countDown();
        first.join();
        second.join();

        // Cả hai đã đọc 0 trước khi được phép ghi 1.
        assertEquals(1, counter.value);
    }
}
```

Hai lần đọc đều diễn ra **trước** khi `allowWrites` được giải phóng; do đó cả hai `snapshot` bằng 0. Sau khi join thành công, mỗi thread đã ghi 1. Test minh họa một lịch mà giá trị cuối là 1 thay vì 2. Cơ chế latch chỉ giúp **điều khiển thứ tự** trong ca kiểm thử; nó không biến thao tác tăng ở mã sản xuất thành an toàn.

**Đánh giá kết quả:** Khi sửa bộ đếm bằng `AtomicInteger.incrementAndGet` hoặc khóa đúng, nên viết **kiểm thử hồi quy cho hành vi mong muốn** (hai lần tăng → 2), không giữ duy nhất một test khẳng định bug cũ còn xuất hiện.

### Vì sao không dùng `Thread.sleep` làm chứng cứ?

`Thread.sleep` không thiết lập happens-before với hành động của luồng khác. Thời gian chờ phụ thuộc scheduler và tải máy. Một ca kiểm thử có thể tình cờ không tái hiện race, dù bug vẫn tồn tại. Dùng latch, barrier, deterministic scheduler hoặc test stress có kiểm soát phù hợp hơn khi cần chứng minh đường lỗi.

## 15. Deadlock và race: cảnh báo về một chu trình chưa phải phản ví dụ

Trong phân tích tĩnh, deadlock và race thường sinh ra **ứng viên vi phạm**:

| Thuộc tính | Bằng chứng sơ bộ | Còn phải xác minh |
|---|---|---|
| **Data race** | Hai access cùng vùng bộ nhớ, ít nhất một ghi, không xác định được HB | Chúng có thể đồng thời xảy ra trong một lần chạy hợp lệ? Alias/monitor có đúng? |
| **Deadlock** | Lock-order graph có chu trình | Các luồng có thể giữ và chờ các khóa đó đồng thời? Các khóa có khác nhau? |
| **Check-then-act** | Hai lời gọi không được gói nguyên tử | Có thread khác sửa điều kiện giữa kiểm tra và dùng? |
| **Unsafe publication** | Tham chiếu đi qua kênh thiếu đồng bộ | Có thread khác đọc cùng tham chiếu trong điều kiện đó? Trường final và cơ chế công bố là gì? |

Một tool bảo thủ có thể phát cảnh báo khi **không chứng minh được an toàn**. Cảnh báo như vậy đáng điều tra nhưng **không được gọi là lỗi runtime đã được tái hiện** khi chưa có lịch/đầu vào khả thi.

### Đừng nhầm deadlock với không kết thúc vì lý do khác

- Vòng lặp vô hạn có thể làm tác vụ không kết thúc mà **không liên quan tới khóa**.
- Chờ network hoặc I/O có thể làm ứng dụng treo dù không có lock cycle.
- `wait()` hoặc `Condition.await()` dùng sai tín hiệu có thể gây chờ vô hạn không giống hai luồng giữ hai monitor theo chu trình.

Phân loại đúng giúp nhóm phát triển sửa **nguyên nhân** thay vì thêm `synchronized` bừa bãi.

## 16. `wait/notify`, condition và các đường wake-up

Java cung cấp cơ chế phối hợp luồng thông qua monitor:

```java
final class Mailbox {
    private final Object lock = new Object();
    private String message;

    void put(String next) {
        synchronized (lock) {
            message = next;
            lock.notifyAll();
        }
    }

    String take() throws InterruptedException {
        synchronized (lock) {
            while (message == null) {
                lock.wait();
            }
            String result = message;
            message = null;
            return result;
        }
    }
}
```

Đây là ví dụ phối hợp **một ô chứa**; chưa giải quyết nhu cầu nhiều producer với khả năng ghi đè message trước khi consumer đọc, nên không được tự coi là queue production.

Các nguyên tắc:

- `wait`, `notify`, `notifyAll` yêu cầu luồng đang giữ monitor tương ứng; gọi sai có thể ném `IllegalMonitorStateException`.
- `wait` **nhả monitor** trong thời gian chờ và lấy lại trước khi tiếp tục.
- Nên kiểm tra điều kiện trong vòng `while`, không dựa vào một lần `if`, vì có thể có **spurious wakeup** hoặc trạng thái bị thread khác thay đổi.
- `notifyAll` chỉ đánh thức các luồng đang chờ; chưa có nghĩa luồng được đánh thức **ngay lập tức sở hữu khóa** hoặc điều kiện còn đúng.

Phân tích tĩnh muốn kiểm tra những vấn đề này phải mô hình không chỉ lock/unlock mà cả **điều kiện chờ, tín hiệu, interruption và luồng sửa trạng thái**.

Trong mã ứng dụng, có thể dùng `BlockingQueue` hoặc primitive cao cấp hơn thay vì tự triển khai mọi giao thức chờ/thức, nếu hợp đồng sử dụng phù hợp.

## 17. Giới hạn của mô hình khóa và bộ nhớ trong phân tích tĩnh

Không thể lấy một CFG đơn luồng rồi tự suy ra mọi lịch thực thi đa luồng. Các hạn chế phổ biến:

| Hạn chế | Vì sao khó | Ảnh hưởng tới cảnh báo |
|---|---|---|
| **Số lịch xen kẽ lớn** (*interleaving explosion*) | Nhiều luồng và hành động cho số cách xếp lịch khổng lồ | Công cụ có thể dùng xấp xỉ, giới hạn đường hoặc không kiểm đủ |
| **Alias/points-to** | Hai tham chiếu có thể cùng đối tượng hoặc khác nhau theo đường đi | Gộp dư → FP; bỏ mất alias thật → FN |
| **Định danh khóa** | Khóa có thể nằm trong trường, array, factory, wrapper | Không biết các `synchronized` có dùng cùng monitor không |
| **Thư viện concurrency** | Executor, task, future, latch, barrier, lock API có semantics riêng | Thiếu summary có thể bỏ sót HB hoặc tạo cảnh báo dư |
| **Heap và escape** | Đối tượng có thể được giữ lại bởi callback, static field, cache | Bỏ sót truy cập từ thread khác |
| **Dynamic dispatch/reflection/native** | Callee thực tế chỉ rõ khi chạy | Mất side effect hoặc luồng gọi |
| **JMM và compiler optimizations** | Visibility/order không theo trực giác “dòng nào viết trước thì thấy ngay” | Mô hình tuần tự đơn giản có thể thiếu hành vi |
| **Exception/interruption/cancellation** | Khóa có thể không nhả, task có thể bị hủy giữa đường | Thiếu đường lỗi hoặc báo deadlock sai |
| **Ngân sách phân tích** | Chi phí trên nhiều module và dependency lớn | Truncated/incomplete result, timeout, giả định fallback |
| **Đặc tả chưa rõ** | Cần bảo vệ biến nào, phép cập nhật nào phải nguyên tử? | Không phân biệt race kỹ thuật với vi phạm nghiệp vụ |

### Nguy cơ mất tính sound khi giản lược

Một mô hình chỉ **mở rộng trạng thái có thể xảy ra** và luôn giữ mọi đường thật thường tạo **cảnh báo dư**, nhưng có thể dùng để chứng minh một thuộc tính an toàn trong phạm vi được nêu.

Ngược lại, các giả định như “không có luồng khác”, “mọi lời gọi thư viện không sửa heap”, hoặc “mọi khóa được đặt tên `lock` đều giống nhau” mà **không có chứng cứ** có thể loại bỏ hành vi thật và tạo **false negative**.

Vì vậy, khi đọc một finding, phải phân biệt:

- **Không có hành vi lỗi theo mô hình đã được chứng minh sound**.
- **Không tìm thấy cảnh báo** sau một lần quét có giới hạn.
- **Có thể lỗi** vì mô hình không chứng minh được tính an toàn.
- **Có phản ví dụ runtime** với lịch, dữ liệu và trạng thái cụ thể.

Những mức kết luận này không tương đương.

## 18. Annotation, IDE, build và CI: dùng cảnh báo đúng phạm vi

Một số hệ phân tích dùng annotation/hợp đồng như `@GuardedBy("lock")`, `@ThreadSafe` hoặc `@Immutable` để biểu diễn quy tắc sử dụng. **Tên và ý nghĩa cụ thể phụ thuộc thư viện/checker**; Java compiler chuẩn không tự xác minh mọi yêu cầu đa luồng chỉ vì annotation có mặt.

Ví dụ hợp đồng được ghi bằng chú thích:

```java
final class Ledger {
    private final Object guard = new Object();
    // Guarded by: guard. Tất cả đọc/ghi amount phải giữ monitor guard.
    private long amount;

    void add(long delta) {
        synchronized (guard) {
            amount += delta;
        }
    }

    long snapshot() {
        synchronized (guard) {
            return amount;
        }
    }
}
```

Ở đây, cách phân tích hợp lý cần kiểm tra **toàn bộ access** trên `amount` và khóa runtime `guard`. Trường `guard` là `final` giúp giữ một tham chiếu lock ổn định, nhưng **không thay cho việc khóa mọi đường truy cập**.

### Quy trình ba tầng

| Thời điểm | Việc nên kiểm tra | Cách diễn giải |
|---|---|---|
| **IDE** | Lock/unlock không ghép cặp, cập nhật không đồng bộ rõ ràng, sử dụng API sai | Nhanh, có thể chưa có đủ caller và framework |
| **Build / PR CI** | Summary qua module, khóa trong callee, source/bytecode đúng dependency, quy tắc `@GuardedBy` | Phạm vi rộng hơn nhưng có thể thiếu mô hình task/callback |
| **Phân tích sâu / kiểm thử** | Thread escape, deadlock cycle, race tại các đường quan trọng, test stress hoặc lịch có điều khiển | Phải ghi điều kiện tái hiện và giới hạn thời gian/coverage |

### Hướng dẫn xử lý một cảnh báo

1. **Đọc rule chính xác**: data race, lock-order reversal, guard violation, unsafe publication hay check-then-act?
2. **Xác định shared state**: cùng trường của cùng đối tượng hay các đối tượng khác nhau?
3. **Vẽ các thread và đường vào**: `Thread`, executor, future, callback, framework hay event handler nào tạo concurrency?
4. **Ghi monitor/lock identity**: `this`, trường `lock` của instance nào, `ReentrantLock` nào?
5. **Tìm thứ tự happens-before**: start/join, volatile, monitor, latch, atomic, concurrent collection.
6. **Xem dữ liệu có escape không** và callee có thể giữ/sửa tham chiếu không.
7. **Kiểm tra đường ngoại lệ và hủy tác vụ**: có bỏ quên `unlock`/`finally` không?
8. **Dựng lịch khả thi hoặc ca tái hiện** cho finding quan trọng, tránh suy diễn từ một mẫu cú pháp đơn lẻ.
9. **Phân loại finding** theo quy tắc được nêu; lưu lý do nếu là false positive.
10. **Sửa bất biến thực**: cùng monitor, atomic operation, thứ tự khóa nhất quán, thread confinement hoặc cấu trúc dữ liệu phù hợp.

### Phiếu báo cáo tái hiện ngắn

```text
Rule:             DATA_RACE / LOCK_ORDER / CHECK_THEN_ACT / ...
Vị trí:           class.method, nguồn/bytecode và bản build
Vùng bộ nhớ:      instance.field, array[index] hoặc static field
Các luồng:        Thread A, Thread B và entry points
Alias:            cùng object? cùng monitor? chứng cứ nào?
Đường A:          những hành động đọc/ghi/lock/unlock
Đường B:          những hành động đọc/ghi/lock/unlock
Happens-before:   quan hệ tồn tại hoặc còn thiếu
Lịch tái hiện:    thứ tự sự kiện, latch/barrier, inputs
Kết quả:         giá trị sai, exception, deadlock, timeout...
Giả định:        JDK, framework, mode phân tích, giới hạn thread
Kết luận:        confirmed / possible / false positive / incomplete
Hồi quy:         test và hành vi đúng kỳ vọng sau sửa
```

Không nên xem riêng **severity** hoặc việc build bị chặn là chứng minh một deadlock hay race đã xảy ra thực tế.

## 19. Bài tập tự kiểm tra

Các câu hỏi dưới đây giả định các ví dụ chạy trong Java theo những điều kiện được mô tả. Hãy nêu **rule**, **đường lỗi có thể xảy ra**, và khi thích hợp là **lý do công cụ có thể cảnh báo sai/bỏ sót**.

### Bài A — Lost update

Hai luồng cùng gọi `counter.increment()` với thân `count++` trên một `int` thường. Ban đầu `count=0`. Giá trị cuối có nhất thiết bằng 2 không? Hãy nêu một lịch làm kết quả bằng 1.

### Bài B — `volatile` có đủ không?

Đổi trường thành `volatile int count` nhưng vẫn dùng `count++`. Có loại bỏ mọi lost update không? Cách sửa cho một biến đếm độc lập?

### Bài C — Hai khóa khác nhau

`set()` ghi `value` trong `synchronized(writeLock)`, `get()` đọc trong `synchronized(readLock)`; hai khóa là hai đối tượng mới khác nhau. Có cùng monitor bảo vệ `value` không?

### Bài D — Join và happens-before

Một thread ghi `holder[0]=42`; caller đợi `thread.join()` thành công rồi mới đọc `holder[0]`. Chỉ từ hai truy cập đó có thể khẳng định data race không?

### Bài E — Deadlock với hai tài khoản

Thread A lấy `account1.lock` rồi `account2.lock`. Thread B lấy `account2.lock` rồi `account1.lock`. Nêu điều kiện để có deadlock thực, và một cách phòng ngừa.

### Bài F — Alias của lock

Hai instance khác nhau đều có trường `lock = new Object()`. Analyzer gộp hai trường thành “cùng một lock” chỉ vì tên `lock` giống nhau. Có thể gây loại kết luận sai nào?

### Bài G — `ConcurrentHashMap`

Hai luồng chạy `if (!map.containsKey(k)) map.put(k, v)`. Bản thân map thread-safe có đủ để bảo đảm “chỉ chèn nếu vắng” như **một thao tác atomic** không? Sửa thế nào?

### Bài H — `volatile String`

Luồng A đọc `if (value != null)` rồi `value.length()`; luồng B có thể gán `value=null` giữa hai lần đọc. Có thể có NPE không? Một cách sửa phù hợp khi `value` là `String`?

### Bài I — Lockset và thứ tự luồng

Hai truy cập tới cùng mảng không dùng chung khóa, nhưng một luồng ghi rồi kết thúc, caller `join` thành công mới đọc. Cảnh báo data race chỉ dựa trên “không có khóa chung” có thể là false positive không?

### Bài J — `ReentrantLock` và ngoại lệ

Một phương thức `lock.lock(); update(); lock.unlock();`, trong đó `update()` có thể ném runtime exception. Có nguy cơ gì? Cấu trúc code chuẩn?

### Bài K — Công bố đối tượng

Một luồng gán một đối tượng mới vào trường tham chiếu thường; luồng khác đọc trường đó mà không có đồng bộ. Có thể mặc định mọi đọc thấy ngay đối tượng và mọi cập nhật của nó không?

### Bài L — Khác biệt giữa rule và lỗi runtime

Static analyzer dựng được chu trình thứ tự khóa `A→B→A`, nhưng hai khóa thực tế được xác nhận luôn là **cùng một intrinsic monitor**. Có chắc deadlock do chu trình đó không?

### Bài M — Mất đường task

Một bộ phân tích chỉ nhận diện `new Thread(...).start()` nhưng không phân tích task trong `ExecutorService.submit`. Có nguy cơ false positive hay false negative nào khi code thật chia sẻ đối tượng với task?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không**. A và B cùng đọc 0 rồi cùng ghi 1 → cuối bằng 1 (*lost update*). |
| **B** | **Không**. `volatile` không làm phép tăng nhiều bước thành atomic. Dùng `AtomicInteger.incrementAndGet` hoặc monitor chung cho cập nhật. |
| **C** | **Không**. `writeLock != readLock`; hai vùng `synchronized` không loại trừ lẫn nhau và không bảo đảm HB qua cùng monitor. |
| **D** | **Không** trong mô hình ví dụ: hành động worker happens-before lời đọc sau `join` thành công. Không nên báo race chỉ từ việc có hai thread. |
| **E** | Cần khóa khác nhau, các đường khả thi, hai thread giữ một khóa và chờ khóa còn lại đồng thời. Dùng **thứ tự khóa toàn cục** nhất quán để phòng ngừa. |
| **F** | Có thể **false negative** nếu công cụ coi hai vùng truy cập là được bảo vệ bởi cùng khóa dù runtime monitors khác nhau. |
| **G** | **Không**. Hai lời gọi thread-safe không làm cả tổ hợp nguyên tử. Dùng `putIfAbsent` cho hợp đồng “chèn nếu vắng”. |
| **H** | **Có thể NPE** vì hai lần đọc volatile riêng. Dùng `String snapshot=value;` và chỉ đọc `snapshot` sau kiểm tra trong ví dụ này. |
| **I** | **Có thể**: `join` cung cấp HB dù không có monitor chung; lockset-only rule dễ cảnh báo dư nếu không mô hình quan hệ ấy. |
| **J** | Ngoại lệ có thể bỏ qua `unlock` khiến lock bị giữ, chặn các luồng khác. Dùng `lock.lock(); try { update(); } finally { lock.unlock(); }`. |
| **K** | **Không**. Thiếu công bố/đồng bộ phù hợp có thể gây vấn đề visibility và trạng thái không được bảo đảm đầy đủ theo JMM. |
| **L** | **Không** đối với chu trình đó. Intrinsic monitor reentrant; phải xác minh lock identity và lịch thực sự. |
| **M** | **False negative** nếu bỏ mất ghi/đọc từ task thật. Cũng có thể cảnh báo dư ở nơi khác khi mô hình fallback quá rộng; phụ thuộc cách công cụ xử lý unknown tasks. |

## 20. Checklist tổng kết

Khi phân tích một finding đồng thời trong Java, hãy đặt theo thứ tự:

1. **Thuộc tính nào bị đe dọa?** Data race, lost update, deadlock, visibility, publication hay kỷ luật khóa?
2. **Có bao nhiêu luồng thực sự có thể chạy các đoạn liên quan?** Chỉ nhìn thấy hai phương thức không có nghĩa chúng chạy đồng thời.
3. **Vị trí bộ nhớ nào xung đột?** `static` field, field của cùng instance, phần tử mảng, cấu trúc trên heap?
4. **Quan hệ alias là may hay must?** Một allocation site có thể đại diện nhiều object; đừng suy cùng monitor chỉ từ tên biến.
5. **Happens-before đến từ đâu?** Monitor, volatile, start/join, latch, atomic hoặc primitive thư viện nào?
6. **Một hành động atomic hay một giao dịch nhiều bước?** `volatile` và thread-safe collection không tự bảo vệ invariant nhiều bước.
7. **Có chu trình lấy khóa không?** Khóa khác nhau, thứ tự lock khả thi, reentrant hay có timeout/tryLock?
8. **Mã gọi ngoài phạm vi có thể sửa heap không?** Executor, callback, framework, JNI, reflection và side effect thư viện.
9. **Đã xét đường ngoại lệ/interruption chưa?** Khóa có được nhả trên mọi đường sau khi lấy thành công?
10. **Công cụ đang báo “possible” hay đã có phản ví dụ?** Đường xếp lịch có tái hiện được với đúng cấu hình JVM không?
11. **Kết luận có phụ thuộc giả định single-threaded hoặc closed world không?** Ghi rõ giới hạn.
12. **Sau sửa có kiểm thử hồi quy không?** Kiểm tra bất biến mong muốn, không chỉ làm cảnh báo biến mất.

**Ghi nhớ:** Muốn phát hiện lỗi đồng thời, bộ phân tích cần kết nối **CFG, luồng dữ liệu, heap/alias, định danh khóa, quan hệ happens-before và lịch thực thi nhiều luồng**. Một mô hình bảo thủ có thể báo **false positive** khi bỏ mất quan hệ đồng bộ hoặc coi đối tượng cục bộ là chia sẻ. Một mô hình thiếu soundness có thể tạo **false negative** khi bỏ mất luồng, side effect, đường truy cập hoặc nhầm các khóa khác nhau là một. Vì vậy, chất lượng phát hiện không đo bằng số lần xuất hiện của `synchronized`, `volatile` hay `AtomicInteger`, mà bằng khả năng chứng minh **đúng hành vi và đúng giới hạn mô hình Java** cho quy tắc đang kiểm tra.
