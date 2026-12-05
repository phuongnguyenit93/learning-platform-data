# Giới hạn của volatile với thao tác đọc sửa ghi

## 1. Vấn đề: nhìn thấy giá trị mới không có nghĩa cập nhật nguyên tử

Trong Java Memory Model (JMM), từ khóa `volatile` giúp các luồng nhìn thấy những lần ghi mới theo quy tắc đồng bộ và thiết lập thứ tự bộ nhớ cần thiết. Vì vậy, nó phù hợp với các cờ trạng thái đơn giản, ví dụ báo cho một luồng rằng tác vụ cần dừng.

Nhưng `volatile` **không biến một chuỗi thao tác đọc – tính toán – ghi thành một thao tác nguyên tử**. Đây là giới hạn đặc biệt quan trọng với biểu thức:

```java
private volatile int count;

void increment() {
    count++;
}
```

Thoạt nhìn, `count` là volatile nên có vẻ mỗi lần tăng đều được nhìn thấy. Thực tế, `count++` vẫn gồm nhiều bước: đọc giá trị, cộng 1 rồi ghi kết quả. Hai luồng có thể cùng đọc một giá trị và cùng ghi một kết quả, khiến một lần tăng bị mất (*lost update*).

Bài học tập trung vào các kiến thức Java vẫn áp dụng trong ứng dụng hiện đại:

- Phân biệt **visibility**, **ordering** và **atomicity**.
- Hiểu quan hệ *happens-before* của một lần ghi và đọc volatile.
- Nhận diện các thao tác đọc – sửa – ghi, kiểm tra – rồi hành động không được bảo vệ nguyên tử.
- Chọn `AtomicInteger`, `synchronized`, `Lock` hoặc `LongAdder` đúng mục đích.
- Biết khi nào volatile đủ dùng và khi nào cần bảo vệ một trạng thái gồm nhiều biến.

## 2. volatile bảo đảm điều gì?

Một trường volatile là biến có quy tắc truy cập đặc biệt theo JMM. Khi một luồng ghi vào trường volatile và một luồng khác đọc trường đó sau lần ghi theo thứ tự đồng bộ, lần đọc có thể quan sát giá trị được ghi và các thao tác bộ nhớ trước lần ghi được công bố theo quan hệ *happens-before*.

Ba khái niệm cần tách riêng:

| Khái niệm | Câu hỏi | volatile hỗ trợ? |
| --- | --- | --- |
| **Visibility** | Luồng khác có quan sát được giá trị đã ghi không? | Có, thông qua quy tắc đọc/ghi volatile và happens-before |
| **Ordering** | Các thao tác bộ nhớ trước/sau có thể bị quan sát sai thứ tự không? | Có, volatile đặt ra ràng buộc thứ tự bộ nhớ |
| **Atomicity** | Toàn bộ phép tính gồm nhiều bước có diễn ra như một đơn vị không? | Không, nếu đó là thao tác đọc – sửa – ghi hoặc kiểm tra – rồi hành động |

### 2.1. Một lần đọc và một lần ghi volatile

```java
class SharedState {
    volatile boolean ready;
    int result;
}
```

Một luồng chuẩn bị dữ liệu rồi công bố cờ:

```java
// Luồng producer
state.result = 42;
state.ready = true;
```

Luồng khác chờ cờ rồi đọc dữ liệu:

```java
// Luồng consumer
if (state.ready) {
    System.out.println(state.result); // quan sát 42
}
```

Khi luồng consumer đọc thấy lần ghi `ready = true`, lần ghi volatile đó *synchronizes-with* lần đọc volatile tương ứng. Các thao tác trước lần ghi trong producer *happens-before* các thao tác sau lần đọc trong consumer. Vì vậy, giá trị `result` được ghi trước khi công bố cờ có thể được đọc đúng trong luồng consumer.

Sơ đồ quan hệ:

```text
Producer                         Consumer
--------                         --------
result = 42
    |
ready = true  -----------------> đọc ready == true
  volatile write                 volatile read
    |                                  |
    +---------- happens-before -------+
                                       |
                                  đọc result
```

Ví dụ này có một lần công bố dữ liệu, không có luồng khác tiếp tục sửa `result` đồng thời. Nếu sau khi công bố lại có nhiều lần cập nhật `result`, cần thiết kế đồng bộ cho những lần cập nhật đó; cờ volatile ban đầu không tự bảo vệ mọi truy cập trong tương lai.

### 2.2. volatile không khóa luồng

Đọc và ghi volatile là các hành động đồng bộ theo JMM, nhưng chúng **không tạo vùng tới hạn loại trừ lẫn nhau** như monitor của `synchronized` hoặc lock. Nhiều luồng vẫn có thể thực hiện xen kẽ các đoạn mã dùng cùng một biến volatile.

Vì vậy, volatile có thể giải quyết vấn đề một luồng không nhìn thấy cờ dừng, nhưng không đủ để bảo vệ một bộ đếm được nhiều luồng cùng tăng.

## 3. Vì sao count++ không nguyên tử?

Xét khai báo:

```java
private volatile int count = 0;

void increment() {
    count++;
}
```

Về mặt ý nghĩa, phép tăng tương đương với chuỗi thao tác:

```text
1. Đọc count vào một giá trị tạm.
2. Tính giá trị tạm + 1.
3. Ghi giá trị mới trở lại count.
```

Mỗi lần đọc và ghi trường volatile vẫn tuân thủ quy tắc volatile. Nhưng **cả ba bước không phải một thao tác duy nhất**.

### 3.1. Tình huống lost update

Ban đầu `count = 0`, hai luồng cùng gọi `increment()`:

| Thời điểm | Luồng A | Luồng B | Giá trị trong trường |
| --- | --- | --- | ---: |
| 1 | Đọc `count` → 0 | | 0 |
| 2 | | Đọc `count` → 0 | 0 |
| 3 | Tính 0 + 1 → 1 | | 0 |
| 4 | | Tính 0 + 1 → 1 | 0 |
| 5 | Ghi `count = 1` | | 1 |
| 6 | | Ghi `count = 1` | 1 |

Hai luồng đã thực hiện hai lần tăng nhưng giá trị cuối cùng là 1. Lần cập nhật của một luồng bị ghi đè bởi kết quả tính từ giá trị cũ của luồng kia.

`volatile` bảo đảm từng lần đọc/ghi trường volatile tuân theo quy tắc bộ nhớ; nó **không gộp** đọc, tính toán và ghi thành một đơn vị không thể xen kẽ.

### 3.2. Các dạng tương tự cũng không nguyên tử

Không chỉ `++`; các biểu thức sau cũng là chuỗi đọc – sửa – ghi hoặc kiểm tra – rồi hành động:

```java
volatile int balance;
volatile boolean initialized;
volatile String state;

balance += 100;                 // đọc, cộng, ghi
balance = balance + 100;        // tương tự
initialized = !initialized;     // đọc, phủ định, ghi
state = state + "-ready";       // đọc tham chiếu, tạo chuỗi, ghi

if (balance >= 100) {
    balance -= 100;             // kiểm tra và trừ không nguyên tử cùng nhau
}
```

Một phép gán đơn lẻ như `balance = 100` là một lần ghi volatile. Nhưng điều đó không làm cho điều kiện nghiệp vụ gồm nhiều thao tác trở nên nguyên tử. Khi yêu cầu là “chỉ trừ tiền nếu số dư đủ”, cần bảo vệ **cả kiểm tra và cập nhật** trong cùng một vùng đồng bộ.

## 4. Ví dụ tái hiện bộ đếm volatile bị mất cập nhật

Ví dụ dưới đây dùng `ExecutorService` và `CountDownLatch` (các API đồng thời có từ Java 5). Kết quả chính xác phụ thuộc lịch chạy; chương trình có thể cho ra giá trị nhỏ hơn tổng số lần tăng dự kiến.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class VolatileCounterDemo {
    static final class Counter {
        private volatile int value;

        void increment() {
            value++;
        }

        int get() {
            return value;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int threadCount = 8;
        int incrementsPerThread = 100_000;
        Counter counter = new Counter();

        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        CountDownLatch done = new CountDownLatch(threadCount);

        for (int i = 0; i < threadCount; i++) {
            pool.execute(() -> {
                try {
                    for (int j = 0; j < incrementsPerThread; j++) {
                        counter.increment();
                    }
                } finally {
                    done.countDown();
                }
            });
        }

        try {
            done.await();
        } finally {
            pool.shutdown();
        }

        int expected = threadCount * incrementsPerThread;
        System.out.println("Expected: " + expected);
        System.out.println("Actual:   " + counter.get());
    }
}
```

Tổng dự kiến là 800.000, nhưng không thể khẳng định chương trình luôn in một con số cụ thể nhỏ hơn 800.000: lịch thực thi có thể khác nhau giữa các lần chạy và môi trường. Điều cần chứng minh là **volatile không cung cấp bảo đảm nguyên tử cho phép tăng**; một lần chạy tình cờ ra đúng kết quả không chứng minh mã an toàn.

Trong ví dụ, `done.await()` chờ tất cả tác vụ kết thúc. Điều đó giúp việc đọc kết quả diễn ra sau khi các tác vụ đã hoàn thành; nó không sửa lỗi lost update đã xảy ra trong các lần `increment()`.

## 5. Cách 1: dùng AtomicInteger cho một bộ đếm

Nếu trạng thái cần cập nhật là một số nguyên độc lập và thao tác thường gặp là tăng, giảm hoặc cộng, `AtomicInteger` là lựa chọn trực tiếp:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        return value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
```

`incrementAndGet()` thực hiện phép tăng và trả về giá trị sau tăng như một thao tác nguyên tử. Các phương thức hữu ích khác:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Đọc giá trị hiện tại |
| `set(newValue)` | Ghi giá trị |
| `getAndIncrement()` | Tăng 1, trả về giá trị trước tăng |
| `incrementAndGet()` | Tăng 1, trả về giá trị sau tăng |
| `addAndGet(delta)` | Cộng delta, trả về giá trị sau cộng |
| `getAndAdd(delta)` | Cộng delta, trả về giá trị trước cộng |
| `compareAndSet(expected, update)` | Chỉ cập nhật nếu giá trị hiện tại bằng expected |
| `updateAndGet(function)` | Tính và cập nhật bằng hàm, trả về giá trị mới |

Ví dụ:

```java
AtomicInteger count = new AtomicInteger();
count.incrementAndGet();
count.addAndGet(5);

System.out.println(count.get()); // 6
```

Không cần khai báo biến tham chiếu `AtomicInteger` là volatile trong ví dụ trên vì nó là trường `final` được khởi tạo khi tạo đối tượng và không bị thay thế; chính đối tượng atomic cung cấp các thao tác đồng bộ trên giá trị bên trong.

### 5.1. Compare-and-set (CAS)

CAS là thao tác nguyên tử: so sánh giá trị hiện tại với giá trị kỳ vọng, nếu bằng nhau thì thay bằng giá trị mới; nếu không bằng thì không cập nhật.

```java
AtomicInteger stock = new AtomicInteger(10);

boolean reserved = stock.compareAndSet(10, 9);
System.out.println(reserved);    // true nếu giá trị lúc CAS là 10
System.out.println(stock.get()); // 9
```

Nếu một luồng khác đã thay đổi `stock` trước CAS, phép so sánh thất bại và không ghi đè trạng thái mới. Caller có thể đọc lại, tính lại và thử tiếp theo chính sách nghiệp vụ.

### 5.2. Hàm cập nhật có thể được gọi nhiều lần

Các phương thức như `updateAndGet` hoặc `getAndUpdate` có thể phải thử lại khi CAS thất bại. Vì thế, hàm cập nhật nên **không có side effect**:

```java
AtomicInteger quantity = new AtomicInteger(10);
int updated = quantity.updateAndGet(current -> current + 5);
```

Không nên gửi email, ghi database hoặc tăng một bộ đếm bên ngoài bên trong hàm cập nhật, vì hàm có thể được đánh giá nhiều lần trước khi một lần cập nhật thành công. Thực hiện side effect sau khi atomic operation đã trả về và có kết quả xác định.

## 6. Cách 2: synchronized khi cần bảo vệ cả một thao tác nghiệp vụ

Nếu yêu cầu gồm nhiều bước phải được xem như một đơn vị, `synchronized` thường là cách dễ đọc và an toàn:

```java
final class SynchronizedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
```

Mỗi lần gọi phương thức `synchronized` trên cùng đối tượng phải lấy monitor của đối tượng. Tại một thời điểm, chỉ một luồng giữ monitor đó, nên chuỗi đọc – tăng – ghi trong `increment()` không bị một luồng khác cùng vào vùng tới hạn.

Có thể đồng bộ cả một điều kiện nghiệp vụ:

```java
final class Account {
    private long balance;

    Account(long initialBalance) {
        if (initialBalance < 0) {
            throw new IllegalArgumentException("negative balance");
        }
        this.balance = initialBalance;
    }

    synchronized boolean withdraw(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (balance < amount) {
            return false;
        }
        balance -= amount;
        return true;
    }

    synchronized long balance() {
        return balance;
    }
}
```

Điều kiện `balance >= amount` và phép trừ được bảo vệ trong cùng monitor. Nếu chỉ dùng `volatile long balance`, hai luồng vẫn có thể cùng thấy đủ số dư rồi cùng trừ, dẫn đến số dư âm hoặc cập nhật bị mất.

Một lần unlock monitor (thoát synchronized) *happens-before* lần lock monitor tiếp theo trên cùng monitor. Như vậy `synchronized` vừa cung cấp loại trừ lẫn nhau, vừa cung cấp visibility và ordering cần thiết.

## 7. Cách 3: Lock khi cần điều khiển khóa tường minh

`Lock` và `ReentrantLock` (Java 5) cho phép điều khiển việc lấy và nhả khóa tường minh. Dùng khi cần các khả năng như `tryLock`, chờ có thể bị interrupt hoặc nhiều điều kiện `Condition`.

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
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

`unlock()` phải nằm trong `finally`; nếu code ném exception trước khi nhả khóa, các luồng khác có thể bị chặn mãi.

Không chọn `Lock` chỉ vì thấy nó linh hoạt hơn. Với một vùng tới hạn đơn giản, `synchronized` thường ít mã hơn và tự nhả monitor khi thoát khối, kể cả khi có exception.

## 8. Chọn công cụ theo loại trạng thái

| Nhu cầu | Công cụ thường phù hợp | Lý do |
| --- | --- | --- |
| Một cờ dừng/đã sẵn sàng, một luồng ghi và các luồng khác đọc | `volatile boolean` | Đọc/ghi đơn giản, cần visibility và ordering |
| Một bộ đếm hoặc số dư đơn lẻ với phép cập nhật nguyên tử | `AtomicInteger`, `AtomicLong` | Có thao tác read-modify-write nguyên tử |
| Bộ đếm thống kê có nhiều luồng cập nhật, ưu tiên throughput | `LongAdder` | Phân tán cập nhật để giảm tranh chấp |
| Kiểm tra rồi cập nhật nhiều trường phải nhất quán | `synchronized` hoặc `Lock` | Bảo vệ toàn bộ invariant trong cùng vùng tới hạn |
| Cập nhật một tham chiếu theo điều kiện | `AtomicReference` | CAS trên tham chiếu |
| Thay đổi nhiều trường như một giao dịch trong bộ nhớ | Một lock chung hoặc thiết kế immutable/atomic state object | Atomic riêng lẻ không bảo vệ đồng thời nhiều trường |

### 8.1. LongAdder không thay thế AtomicLong trong mọi trường hợp

`LongAdder` phù hợp cho số liệu thống kê có nhiều cập nhật cạnh tranh, ví dụ tổng số sự kiện đã xử lý. Nó thường tăng throughput khi có nhiều luồng cùng gọi `increment()` hoặc `add()`.

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder requests = new LongAdder();
requests.increment();
requests.add(5);
long snapshot = requests.sum();
```

`sum()` trả về tổng tại thời điểm đọc, nhưng trong khi còn cập nhật đồng thời, kết quả không phải một snapshot nguyên tử theo nghĩa mọi lần tăng được khóa thành một thời điểm duy nhất. Nếu cần một giá trị đơn có phép đọc-sửa-ghi tuyến tính hóa rõ ràng, hoặc cần dùng kết quả trong quyết định đồng bộ, `AtomicLong` thường phù hợp hơn.

Không dùng `LongAdder` làm sequence ID cần duy nhất và có thứ tự cấp phát chặt chẽ; chọn `AtomicLong.getAndIncrement()` hoặc một cơ chế cấp số phù hợp.

## 9. volatile trên tham chiếu không làm mọi trường bên trong trở nên volatile

Một trường tham chiếu volatile chỉ áp dụng quy tắc volatile cho **lần đọc/ghi tham chiếu**:

```java
final class Config {
    int timeoutSeconds;
}

volatile Config currentConfig;
```

Khi gán `currentConfig = new Config()`, tham chiếu được công bố qua volatile. Các thao tác khởi tạo đối tượng trước lần ghi volatile có thể được nhìn thấy bởi luồng đọc tham chiếu sau đó. Nhưng nếu một luồng tiếp tục sửa `currentConfig.timeoutSeconds` và luồng khác đọc trường đó đồng thời, việc sửa trường `timeoutSeconds` không tự trở thành volatile.

Tương tự:

- `volatile int[] values` bảo đảm đọc/ghi **tham chiếu mảng** theo volatile.
- Nó không biến từng `values[index]` thành volatile.
- `volatile List<String> items` không làm các thao tác `add`, `remove` trên danh sách trở nên thread-safe.

Ví dụ:

```java
volatile int[] values = new int[1];

// Việc thay mảng được công bố qua volatile:
values = new int[] {10};

// Nhưng phép tăng phần tử vẫn là read-modify-write:
values[0]++;
```

Ở dòng cuối, volatile chỉ bảo vệ lần đọc tham chiếu `values`; thao tác lấy phần tử, cộng và ghi lại phần tử không phải một thao tác nguyên tử. Hãy dùng cấu trúc dữ liệu đồng thời, atomic element hoặc lock tùy hợp đồng cần bảo vệ.

## 10. Tính nguyên tử của một lần truy cập khác với nguyên tử của biểu thức

JMM quy định thao tác đọc/ghi một trường volatile là hành động đồng bộ. Các lần đọc/ghi volatile không bị xé thành các phần nhỏ theo cách làm hỏng giá trị quan sát được; điều đó vẫn không biến một biểu thức gồm nhiều lần truy cập thành nguyên tử.

Phân biệt:

```java
volatile int state;

state = 3;           // một lần ghi volatile
int current = state; // một lần đọc volatile

state++;              // đọc volatile + tính toán + ghi volatile
state += 2;           // đọc volatile + tính toán + ghi volatile
```

Với một giá trị `volatile long` hoặc `volatile double`, JMM cũng bảo đảm lần đọc/ghi là nguyên tử. Nhưng `volatileLong++` vẫn không nguyên tử vì đó là chuỗi đọc – sửa – ghi.

Không nên nhầm quy tắc nguyên tử của **một lần truy cập biến** với khả năng nguyên tử của **một thao tác nghiệp vụ**.

## 11. Một số lựa chọn nâng cao trong Java hiện đại

### 11.1. AtomicReference cho trạng thái đối tượng

Nếu nhiều trường phải được thay thế cùng lúc, có thể gom chúng vào một đối tượng bất biến và dùng một tham chiếu atomic:

```java
import java.util.concurrent.atomic.AtomicReference;

record Limits(int min, int max) {
    Limits {
        if (min > max) {
            throw new IllegalArgumentException("min > max");
        }
    }
}

AtomicReference<Limits> limits =
        new AtomicReference<>(new Limits(1, 10));

limits.updateAndGet(old -> new Limits(old.min(), old.max() + 5));
```

Việc thay tham chiếu là nguyên tử, nên người đọc thấy một đối tượng `Limits` cũ hoặc mới, không thấy một nửa trường được cập nhật. Điều kiện quan trọng là đối tượng được công bố phải bất biến hoặc không bị sửa sau khi đưa vào atomic reference.

Hàm cập nhật của `updateAndGet` có thể được gọi lại khi CAS thất bại, nên constructor và hàm cập nhật không nên tạo side effect bên ngoài.

### 11.2. VarHandle

`VarHandle` (Java 9) cung cấp API linh hoạt để thao tác với trường, phần tử mảng và biến theo các chế độ bộ nhớ khác nhau, bao gồm volatile access và compare-and-set. Nó hữu ích khi xây dựng thư viện hoặc cấu trúc dữ liệu cần kiểm soát thấp hơn so với các lớp `Atomic*`.

Tuy nhiên, dùng `VarHandle` không làm một chuỗi đọc – sửa – ghi tự động nguyên tử. Phải gọi đúng thao tác nguyên tử như `compareAndSet`, `getAndAdd` hoặc thiết kế vòng lặp CAS. Với ứng dụng thông thường, `AtomicInteger`, `AtomicLong`, `AtomicReference`, `synchronized` và `Lock` thường dễ đọc hơn.

## 12. Cách kiểm tra một đoạn code có cần atomic hay không

Khi review mã đồng thời, hãy đặt các câu hỏi:

1. Một luồng chỉ **ghi một giá trị**, các luồng khác chỉ cần nhìn thấy giá trị mới? Volatile có thể đủ.
2. Có biểu thức `++`, `+=`, `x = f(x)` hoặc `if (condition) update()` không? Đây là dấu hiệu có thao tác nhiều bước; cần xem yêu cầu nguyên tử.
3. Chỉ một biến số cần cập nhật nguyên tử? Cân nhắc `AtomicInteger` hoặc `AtomicLong`.
4. Nhiều trường phải giữ invariant chung? Dùng một lock bao quanh toàn bộ kiểm tra và cập nhật.
5. Chỉ cần thống kê có throughput cao, không yêu cầu snapshot chính xác tại từng thời điểm? Cân nhắc `LongAdder`.
6. Hàm cập nhật CAS có side effect không? Nếu có, tách side effect ra ngoài.
7. Có thay đổi đối tượng mutable sau khi công bố bằng volatile/atomic reference không? Nếu có, cần đồng bộ riêng cho trạng thái bên trong.

Một ví dụ nhận diện nhanh:

| Mã | Chỉ volatile có đủ không? | Lý do |
| --- | --- | --- |
| `volatile boolean stopped; stopped = true;` | Thường đủ cho cờ dừng đơn giản | Một lần ghi, luồng khác đọc |
| `volatile int count; count++;` | Không | Đọc – tăng – ghi không nguyên tử |
| `volatile int state; if (state == 0) state = 1;` | Không | Check-then-act có thể được hai luồng cùng thực hiện |
| `AtomicInteger count; count.incrementAndGet();` | Có cho phép tăng đơn biến | Atomic RMW |
| `synchronized` bao quanh cập nhật `balance` và `reserved` | Có nếu mọi truy cập liên quan dùng cùng monitor | Bảo vệ invariant nhiều trường |
| `volatile List<?> list; list.add(x);` | Không | Volatile chỉ áp dụng cho tham chiếu, không bảo vệ cấu trúc list |

## 13. Bài tập tự kiểm tra

### Bài 1: Dự đoán kết quả có bảo đảm hay không

```java
volatile int counter = 0;

// Hai luồng, mỗi luồng gọi 1000 lần:
counter++;
```

**Câu hỏi:** Có bảo đảm giá trị cuối là 2000 không?

**Đáp án:** Không. Mỗi phép tăng gồm đọc, tính toán và ghi. Hai luồng có thể cùng đọc một giá trị rồi ghi cùng kết quả, làm mất một lần tăng. Dùng `AtomicInteger.incrementAndGet()` hoặc khóa chung.

### Bài 2: Chọn công cụ cho cờ dừng

Một luồng chạy vòng lặp, luồng khác cần báo dừng bằng cách gán `running = false`. Không có thao tác đọc-sửa-ghi nào trên cờ. Chọn gì?

**Đáp án:** `volatile boolean running` thường phù hợp nếu đây là cờ độc lập, một bên ghi và bên kia đọc. Nếu cờ là một phần của trạng thái phức tạp gồm nhiều trường, cần đồng bộ toàn bộ trạng thái.

### Bài 3: Số dư tài khoản

Hai luồng cùng thực hiện “nếu số dư đủ thì trừ tiền”. Có thể dùng `volatile long balance` không?

**Đáp án:** Không. Kiểm tra và trừ phải là một thao tác nghiệp vụ nguyên tử. Dùng `synchronized` hoặc `Lock` để bảo vệ cả điều kiện lẫn phép cập nhật trên cùng tài khoản.

### Bài 4: Bộ đếm thống kê

Một metric chỉ cần tổng số request đã xử lý, có hàng trăm luồng cập nhật. Không cần lấy số thứ tự duy nhất cho từng request. Có thể cân nhắc gì?

**Đáp án:** `LongAdder` phù hợp cho bộ đếm thống kê chịu tranh chấp cao. Nếu cần mỗi lần tăng có một giá trị duy nhất và tuyến tính hóa để cấp ID, dùng `AtomicLong`.

### Bài 5: Atomic update có side effect

```java
AtomicInteger value = new AtomicInteger();
value.updateAndGet(old -> {
    sendNotification();
    return old + 1;
});
```

Vì sao thiết kế này nguy hiểm?

**Đáp án:** Hàm truyền vào `updateAndGet` có thể được thực thi nhiều lần khi CAS phải thử lại. Thông báo có thể bị gửi nhiều lần dù chỉ một cập nhật thành công. Chỉ tính giá trị mới trong hàm; thực hiện thông báo sau khi atomic operation hoàn tất.

### Bài 6: volatile reference

Một trường `volatile int[] values` được dùng bởi nhiều luồng. Một luồng thực hiện `values[0]++`. Thao tác này có nguyên tử không?

**Đáp án:** Không. volatile áp dụng cho tham chiếu mảng, không biến phần tử `values[0]` thành một biến volatile. Phép tăng phần tử vẫn là đọc – sửa – ghi. Dùng lock, cấu trúc atomic phù hợp hoặc thay toàn bộ mảng bằng một snapshot bất biến qua volatile reference.

## 14. Tài liệu đối chiếu

- [Java Language Specification — `17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): quan hệ happens-before, synchronization order và các quy tắc bộ nhớ.
- [Java Language Specification — `8.3.1.4 volatile Fields](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.3.1.4): ngữ nghĩa trường volatile.
- [Java SE 25 API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): các thao tác nguyên tử, CAS và cập nhật.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): cập nhật tham chiếu nguyên tử.
- [Java SE 25 API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): bộ đếm cộng dồn cho môi trường nhiều luồng.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng khóa tường minh.
- [Java SE 25 API — VarHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/VarHandle.html): thao tác biến với các chế độ truy cập bộ nhớ.

**Ghi nhớ:** volatile giải quyết visibility và ordering cho các lần truy cập volatile, nhưng không bảo vệ một chuỗi đọc – sửa – ghi. Với một biến cần cập nhật nguyên tử, dùng atomic class; với invariant gồm nhiều thao tác hoặc nhiều trường, bảo vệ toàn bộ vùng tới hạn bằng `synchronized` hoặc `Lock`.
