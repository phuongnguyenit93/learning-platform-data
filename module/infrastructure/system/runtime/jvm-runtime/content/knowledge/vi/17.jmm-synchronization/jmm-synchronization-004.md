# volatile và bảo đảm truy cập so với phép toán ghép

Trong Java, từ khóa `volatile` giúp các luồng nhìn thấy những lần ghi mới nhất vào một field và đặt ra các ràng buộc thứ tự truy cập theo Java Memory Model (JMM). Tuy nhiên, `volatile` không biến một chuỗi thao tác đọc, tính toán và ghi thành một hành động không thể bị xen giữa. Vì vậy, `volatile int count` không làm cho `count++` trở thành phép tăng nguyên tử.

Để chọn đúng cơ chế đồng bộ, cần tách ba thuộc tính:

- **Visibility (khả năng nhìn thấy):** một luồng có quan sát được dữ liệu mà luồng khác đã ghi hay không.
- **Ordering (thứ tự):** JMM giới hạn việc sắp xếp lại các thao tác bộ nhớ như thế nào giữa các luồng.
- **Atomicity (tính nguyên tử):** một thao tác có được quan sát như một đơn vị không thể bị xen giữa hay không.

`volatile` cung cấp visibility và ordering cho các lần đọc/ghi field volatile; mỗi lần đọc hoặc ghi volatile là một hành động nguyên tử. Nhưng một phép toán ghép như `count++`, `if (state == READY) state = BUSY` hoặc `balance += amount` gồm nhiều hành động và không tự trở thành nguyên tử chỉ vì field được khai báo volatile.

Bài học này giải thích quy tắc happens-before, cách volatile công bố dữ liệu giữa các luồng, giới hạn với read-modify-write và check-then-act, cùng các lựa chọn như `AtomicInteger`, `AtomicReference` và `synchronized`.

## 1. Ba thuộc tính cần phân biệt

Một chương trình đa luồng có thể gặp ba loại vấn đề khác nhau:

| Thuộc tính | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Visibility | Thread B có nhìn thấy dữ liệu Thread A đã ghi không? | Thread B tiếp tục đọc giá trị cũ của cờ dừng |
| Ordering | Các thao tác có được quan sát theo thứ tự cần thiết không? | Thread B thấy cờ “sẵn sàng” nhưng chưa thấy dữ liệu được chuẩn bị trước đó |
| Atomicity | Một thao tác ghép có thể bị luồng khác xen giữa không? | Hai thread cùng tăng counter và làm mất một lần tăng |

Một cơ chế có thể giải quyết một số thuộc tính nhưng không giải quyết tất cả. Ví dụ, volatile đảm bảo visibility/order cho các lần truy cập volatile nhưng không làm cho một read-modify-write tùy ý trở thành nguyên tử.

~~~mermaid
flowchart TD
    A["Thao tác chia sẻ giữa nhiều thread"] --> B{"Cần bảo đảm điều gì?"}
    B --> C["Visibility / ordering"]
    B --> D["Atomic read-modify-write"]
    B --> E["Nhiều thao tác giữ invariant"]
    C --> F["volatile hoặc cơ chế đồng bộ phù hợp"]
    D --> G["AtomicInteger / AtomicReference / lock"]
    E --> H["synchronized / Lock / thiết kế state nguyên tử"]
~~~

## 2. Java Memory Model và happens-before

JMM định nghĩa những quan hệ nào giữa các hành động bộ nhớ mà chương trình đa luồng được phép quan sát. Nó không yêu cầu lập trình viên điều khiển trực tiếp cache CPU hoặc suy luận từ một kiến trúc phần cứng cụ thể.

Một quan hệ quan trọng là **happens-before** (HB). Nếu hành động A happens-before hành động B, các hiệu ứng của A được đảm bảo nhìn thấy theo quy tắc JMM khi thực hiện B.

Các quy tắc HB thường gặp:

- **Program order:** trong một thread, các hành động được sắp theo thứ tự chương trình với những ràng buộc JMM tương ứng.
- **Monitor unlock/lock:** thao tác unlock trên một monitor happens-before các lần lock tiếp theo trên cùng monitor.
- **Volatile write/read:** một lần ghi vào volatile field synchronizes-with các lần đọc volatile tương ứng theo synchronization order; quan hệ synchronizes-with tạo ra happens-before.
- **Thread start:** lời gọi `Thread.start()` happens-before các hành động trong thread được khởi chạy.
- **Thread termination/join:** mọi hành động trong một thread happens-before thread khác hoàn tất thành công `join()` trên thread đó.
- **Transitivity:** nếu A happens-before B và B happens-before C, thì A happens-before C.

Happens-before là quan hệ về tính đúng đắn và khả năng quan sát. Nó không có nghĩa CPU phải thực thi mọi instruction theo đúng thứ tự source nếu các biến đổi vẫn bảo toàn ngữ nghĩa được JMM cho phép.

## 3. volatile bảo đảm điều gì?

Khai báo một field volatile:

~~~java
class SharedState {
    volatile boolean ready;
}
~~~

Khi một thread ghi `ready = true` và thread khác đọc `ready`, các lần truy cập volatile tham gia vào synchronization order. Một lần volatile read quan sát lần volatile write thích hợp theo thứ tự đồng bộ, và các thao tác thường trước volatile write có thể được nhìn thấy bởi thread thực hiện volatile read sau đó.

Có thể hiểu volatile như một cơ chế công bố trạng thái giữa các thread:

- Ghi volatile có semantics release: các thao tác trước lần ghi không được phép bị đẩy qua ranh giới theo cách phá vỡ quan hệ công bố.
- Đọc volatile có semantics acquire: các thao tác sau lần đọc không được phép bị đưa lên trước theo cách phá vỡ quan hệ nhận dữ liệu.

Release/acquire là cách diễn giải hữu ích về ordering. Quy tắc chính thức của Java vẫn là JMM và quan hệ synchronizes-with/happens-before.

### 3.1. Ví dụ: cờ dừng

~~~java
class Worker {
    private volatile boolean stopRequested;

    void requestStop() {
        stopRequested = true;
    }

    void run() {
        while (!stopRequested) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Xử lý một đơn vị công việc.
    }
}
~~~

Thread điều khiển gọi `requestStop()`; worker thread liên tục đọc field volatile. Việc ghi volatile và đọc volatile cho phép worker quan sát cờ dừng theo JMM. Nếu field chỉ là boolean thường và không có cơ chế đồng bộ khác, chương trình có data race; compiler/runtime có thể tối ưu việc đọc theo cách khiến vòng lặp không quan sát được lần ghi như lập trình viên mong đợi.

Trong code thực tế, cần bảo đảm worker không bị mắc kẹt vô hạn bên trong `doOneUnitOfWork()`. Cờ volatile không tự interrupt I/O hoặc đánh thức thread đang chờ trên queue.

### 3.2. volatile không phải lệnh “flush cache” theo cách đơn giản

Không nên giải thích volatile chỉ là “ghi thẳng xuống RAM” hoặc “đọc lại từ RAM”. CPU có cache coherence, compiler có tối ưu và JVM có memory barriers tùy kiến trúc. JMM định nghĩa kết quả quan sát được, còn implementation chọn cách hiện thực.

Một chương trình đúng cần dựa vào ngữ nghĩa JMM, không dựa trên giả định rằng mọi thread đều đọc/ghi RAM vật lý theo từng dòng source.

## 4. volatile công bố dữ liệu đã chuẩn bị

volatile hữu ích khi một thread chuẩn bị dữ liệu rồi công bố rằng dữ liệu đã sẵn sàng.

~~~java
class MessageBox {
    private int message;
    private volatile boolean ready;

    void publish(int value) {
        message = value;
        ready = true;
    }

    int receive() {
        while (!ready) {
            Thread.onSpinWait();
        }
        return message;
    }
}
~~~

Nếu thread nhận đọc được `ready == true` qua volatile read, lần đọc đó đồng bộ với lần volatile write công bố trạng thái. Theo program order và transitivity:

1. Thread gửi ghi `message`.
2. Sau đó thread gửi ghi volatile `ready = true`.
3. Thread nhận đọc volatile `ready` và thấy true.
4. Sau lần đọc đó, thread nhận đọc `message`.

Lần ghi `message` happens-before lần đọc `message`, nên thread nhận phải thấy giá trị được công bố. Ví dụ giả định chỉ có một lần publish và một lần nhận; nếu cần tái sử dụng MessageBox cho nhiều message, phải thiết kế protocol trạng thái để không ghi đè dữ liệu khi reader chưa tiêu thụ.

~~~mermaid
sequenceDiagram
    participant A as Thread gửi
    participant B as Thread nhận
    A->>A: message = value
    A->>A: volatile ready = true
    B->>B: volatile read ready
    Note over A,B: volatile write/read tạo synchronizes-with
    B->>B: đọc message
~~~

### 4.1. Công bố object qua volatile reference

~~~java
class Config {
    final String endpoint;
    int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

class ConfigHolder {
    private volatile Config current;

    void reload() {
        Config next = new Config("https://api.example", 3000);
        current = next;
    }

    Config current() {
        return current;
    }
}
~~~

Các thao tác khởi tạo object xảy ra trước volatile write `current = next`. Thread đọc `current` qua volatile read sẽ thấy object đã được công bố và các giá trị được ghi trước lần publish đó theo quan hệ HB.

Điều này không làm mọi mutation về sau trên object tự động thread-safe. Nếu một thread tiếp tục thay đổi `timeoutMillis` sau khi publish trong khi thread khác đọc field đó, cần một cơ chế đồng bộ cho những mutation tiếp theo.

### 4.2. volatile reference không làm object mutable trở thành volatile

~~~java
class Holder {
    volatile int[] values;
}
~~~

volatile áp dụng cho field tham chiếu `values`: việc thay array reference có semantics volatile. Các phần tử `values[i]` không tự động là volatile. Nếu nhiều thread đọc/ghi phần tử array đồng thời, cần cơ chế đồng bộ hoặc cấu trúc dữ liệu phù hợp.

Tương tự, `volatile List<Item> items` không làm các field bên trong List hoặc Item trở thành volatile. Nó bảo đảm việc công bố/thay thế reference theo JMM, không biến toàn bộ object graph thành cấu trúc thread-safe.

## 5. Mỗi volatile read/write là atomic, nhưng phép toán ghép thì không

Đây là điểm quan trọng nhất khi dùng volatile.

~~~java
class Counter {
    private volatile int count;

    void increment() {
        count++;
    }
}
~~~

Lập trình viên có thể nghĩ rằng `count` volatile nên `count++` an toàn giữa nhiều thread. Thực tế, `count++` là read-modify-write:

1. Đọc giá trị hiện tại của `count`.
2. Cộng thêm 1 trong thread hiện tại.
3. Ghi kết quả trở lại `count`.

Hai thread có thể cùng đọc một giá trị rồi ghi cùng một kết quả. Một lần tăng bị mất.

Ví dụ khi ban đầu `count = 0`:

| Thứ tự | Thread A | Thread B |
|---|---|---|
| 1 | Đọc count = 0 | |
| 2 | | Đọc count = 0 |
| 3 | Tính 1 | |
| 4 | | Tính 1 |
| 5 | Ghi count = 1 | |
| 6 | | Ghi count = 1 |

Kết quả cuối là 1 dù có hai lần gọi increment. Mỗi lần đọc và ghi volatile riêng lẻ vẫn là atomic; toàn bộ chuỗi đọc-cộng-ghi không phải một thao tác atomic.

### 5.1. Bytecode minh họa

Một phép tăng field instance có thể được compiler Java biểu diễn bằng các bytecode tương tự:

~~~text
aload_0
dup
getfield      # count
iconst_1
iadd
putfield      # count
~~~

Các bytecode `getfield` và `putfield` truy cập field volatile theo semantics volatile của field. Nhưng giữa lần đọc và lần ghi vẫn có khoảng thời gian mà thread khác có thể thực hiện cùng phép tăng.

Bytecode thực tế phụ thuộc source, compiler và ngữ cảnh. Điểm cần nhớ là phép tăng gồm nhiều hành động, không phải một lệnh nguyên tử duy nhất.

### 5.2. Các phép toán ghép dễ bị race condition

Không chỉ `++`, các biểu thức sau cũng là read-modify-write hoặc check-then-act:

~~~java
volatile int balance;
balance += amount;

volatile boolean initialized;
if (!initialized) {
    initialize();
    initialized = true;
}

volatile State state;
if (state == State.IDLE) {
    state = State.RUNNING;
}
~~~

volatile không làm các chuỗi này thành nguyên tử. Hai thread có thể cùng vượt qua điều kiện, cùng khởi tạo hoặc ghi đè trạng thái của nhau.

## 6. Check-then-act và invariant nhiều field

Một phép toán ghép có thể bao gồm đọc trạng thái, kiểm tra điều kiện và cập nhật. Nếu các bước không được bảo vệ như một đơn vị, nhiều thread có thể cùng hành động trên một trạng thái cũ.

Ví dụ:

~~~java
class ConnectionGate {
    private volatile boolean connected;

    void connectIfNeeded() {
        if (!connected) {
            openConnection();
            connected = true;
        }
    }

    private void openConnection() {
        // Mở kết nối.
    }
}
~~~

Hai thread có thể cùng đọc `connected == false`, rồi cả hai gọi `openConnection()`. Việc ghi volatile sau đó chỉ công bố trạng thái; nó không bảo đảm chỉ một thread thực hiện hành động.

Nếu yêu cầu “chỉ một lần connect”, cần bảo vệ toàn bộ check-then-act bằng lock hoặc dùng một thiết kế state machine/CAS thích hợp.

### 6.1. Hai field volatile không tạo snapshot nguyên tử

~~~java
class Range {
    volatile int lower;
    volatile int upper;
}
~~~

Mỗi field có semantics volatile riêng, nhưng cập nhật cặp `lower` và `upper` không phải một transaction. Reader có thể quan sát `lower` từ phiên bản mới và `upper` từ phiên bản cũ, nếu hai field được cập nhật riêng rẽ.

Nếu invariant yêu cầu `lower <= upper` tại mọi snapshot, hãy gom state vào một immutable object và publish qua một volatile reference, hoặc dùng lock:

~~~java
record Bounds(int lower, int upper) {}

class BoundsHolder {
    private volatile Bounds bounds = new Bounds(0, 10);

    void update(int lower, int upper) {
        bounds = new Bounds(lower, upper);
    }

    Bounds snapshot() {
        return bounds;
    }
}
~~~

Reader lấy một reference duy nhất và thấy một snapshot nhất quán của hai giá trị. Cần bảo đảm object được publish là immutable hoặc không bị mutate sau khi công bố.

## 7. Khi nào nên dùng volatile?

volatile phù hợp khi các điều kiện sau đúng:

- Trạng thái được biểu diễn bằng một field độc lập.
- Một thread ghi và các thread khác đọc, hoặc các lần ghi không cần phối hợp thành phép toán ghép.
- Không cần giữ invariant nguyên tử qua nhiều field.
- Mỗi lần đọc/ghi riêng lẻ là đủ cho logic.

Các trường hợp điển hình:

- Cờ yêu cầu dừng.
- Cờ bật/tắt một tính năng đã được cấu hình trước.
- Publish một immutable snapshot qua volatile reference.
- Thay thế reference đến cấu hình hoặc bảng tra cứu bất biến.
- Công bố một trạng thái đơn giản sau khi dữ liệu liên quan đã được chuẩn bị.

Không nên dùng volatile đơn độc cho:

- Counter cần tăng chính xác từ nhiều thread.
- Balance cần cộng/trừ đồng thời.
- Check-then-act cần bảo đảm chỉ một thread thực hiện.
- Cập nhật nhiều field như một transaction.
- Collection mutable có nhiều thao tác phối hợp.
- Queue hoặc protocol producer-consumer phức tạp.

## 8. AtomicInteger và các lớp atomic

Khi cần read-modify-write nguyên tử cho một biến số, có thể dùng `AtomicInteger`, `AtomicLong` hoặc lớp atomic phù hợp.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class Counter {
    private final AtomicInteger count = new AtomicInteger();

    int increment() {
        return count.incrementAndGet();
    }

    int current() {
        return count.get();
    }
}
~~~

`incrementAndGet()` thực hiện phép tăng như một thao tác atomic. Hai thread gọi đồng thời không làm mất lần tăng.

### 8.1. Compare-And-Set (CAS)

Các lớp atomic thường cung cấp thao tác CAS:

~~~java
boolean compareAndSet(int expectedValue, int newValue)
~~~

CAS cập nhật giá trị nếu giá trị hiện tại vẫn bằng `expectedValue`. Việc so sánh và cập nhật được thực hiện nguyên tử.

Ví dụ:

~~~java
AtomicInteger state = new AtomicInteger(0);

boolean acquired = state.compareAndSet(0, 1);
if (acquired) {
    // Thread này đã chuyển state từ 0 sang 1.
}
~~~

Chỉ một thread có thể thành công trong việc chuyển state từ 0 sang 1 nếu các thread cùng cạnh tranh trên cùng AtomicInteger và không có thao tác đưa state về 0 ở giữa.

### 8.2. updateAndGet và hàm cập nhật

~~~java
AtomicInteger count = new AtomicInteger();
int updated = count.updateAndGet(value -> value + 1);
~~~

Hàm cập nhật có thể được thực thi lại khi CAS thất bại. Vì vậy, lambda truyền vào các phương thức như `updateAndGet` nên không có side effect bên ngoài và không giả định chỉ được gọi đúng một lần.

### 8.3. AtomicReference cho state phức hợp

~~~java
record AccountState(long balance, long version) {}

class Account {
    private final AtomicReference<AccountState> state =
        new AtomicReference<>(new AccountState(1000, 0));

    AccountState snapshot() {
        return state.get();
    }

    boolean withdraw(long amount) {
        for (;;) {
            AccountState current = state.get();
            if (amount < 0 || current.balance() < amount) {
                return false;
            }

            AccountState next = new AccountState(
                current.balance() - amount,
                current.version() + 1
            );

            if (state.compareAndSet(current, next)) {
                return true;
            }
        }
    }
}
~~~

Thay vì cập nhật hai field riêng lẻ, ví dụ tạo một immutable state mới rồi CAS reference. Nếu thread khác cập nhật trước, CAS thất bại và vòng lặp đọc lại state mới. Cách này giữ hai giá trị balance/version trong cùng một snapshot.

CAS có thể thất bại nhiều lần khi contention cao; cần đánh giá throughput và starvation trong workload thực tế. Với logic nhiều bước hoặc cần bảo vệ nhiều object, lock có thể đơn giản và phù hợp hơn.

## 9. LongAdder khi cần throughput cho counter thống kê

Nếu nhiều thread cập nhật một counter thống kê với contention cao, `LongAdder` có thể phân tán cập nhật vào nhiều cell rồi cộng lại khi đọc:

~~~java
import java.util.concurrent.atomic.LongAdder;

class RequestMetrics {
    private final LongAdder requests = new LongAdder();

    void recordRequest() {
        requests.increment();
    }

    long totalRequests() {
        return requests.sum();
    }
}
~~~

`LongAdder` thường phù hợp với metric thống kê có nhiều writer và chấp nhận việc đọc tổng không phải một snapshot atomic tại một thời điểm duy nhất trong lúc cập nhật đang diễn ra.

Không dùng LongAdder cho logic cần giá trị chính xác ngay trong một phép so sánh-cập nhật, ví dụ kiểm tra số lượng còn lại rồi cấp phát tài nguyên theo giới hạn cứng. Trường hợp đó cần atomic operation hoặc lock bảo vệ invariant.

## 10. synchronized khi cần bảo vệ một chuỗi thao tác

`synchronized` cung cấp mutual exclusion trên monitor và quan hệ happens-before giữa unlock và lần lock tiếp theo trên cùng monitor.

~~~java
class SafeCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int current() {
        return count;
    }
}
~~~

Chỉ một thread tại một thời điểm thực hiện code synchronized trên cùng monitor. Vì cả đọc và ghi đều dùng cùng monitor, thao tác `count++` được bảo vệ như một đơn vị.

Có thể đồng bộ trên một private lock:

~~~java
class Inventory {
    private final Object lock = new Object();
    private int available;

    boolean reserve(int quantity) {
        synchronized (lock) {
            if (quantity <= 0 || available < quantity) {
                return false;
            }
            available -= quantity;
            return true;
        }
    }
}
~~~

Ở đây, kiểm tra và cập nhật `available` diễn ra trong cùng critical section. Lock bảo vệ invariant giữa điều kiện và phép trừ.

### 10.1. synchronized và volatile khác nhau

| Đặc điểm | volatile | synchronized |
|---|---|---|
| Visibility | Có cho volatile access và quan hệ HB tương ứng | Có qua monitor unlock/lock |
| Ordering | Có ràng buộc JMM cho volatile read/write | Có ràng buộc qua monitor |
| Atomic read/write field | Có | Có khi truy cập trong critical section phù hợp |
| Atomic read-modify-write | Không tự bảo đảm | Có nếu toàn bộ chuỗi được bảo vệ cùng monitor |
| Mutual exclusion | Không | Có |
| Bảo vệ invariant nhiều field | Không tự bảo đảm | Có nếu mọi truy cập liên quan dùng cùng lock |
| Chi phí/contension | Thường phù hợp cho state đơn giản, không lock | Có thể block khi contention; cần đo |

Không nên chọn volatile chỉ vì nghe nói nó “nhanh hơn synchronized”. Chọn theo semantics cần bảo đảm trước, rồi mới đo hiệu năng.

## 11. Double-checked locking và volatile

Double-checked locking (DCL) là ví dụ cho thấy volatile có thể cần thiết ngay cả khi có synchronized:

~~~java
class ServiceProvider {
    private static volatile Service instance;

    static Service getInstance() {
        Service result = instance;
        if (result == null) {
            synchronized (ServiceProvider.class) {
                result = instance;
                if (result == null) {
                    result = new Service();
                    instance = result;
                }
            }
        }
        return result;
    }
}
~~~

volatile trên `instance` bảo đảm việc publish reference có semantics cần thiết. Reader không lấy lock ở fast path nhưng đọc volatile reference. Sau khi quan sát reference đã được publish, reader nhìn thấy trạng thái khởi tạo trước volatile write.

Nếu bỏ volatile, DCL cổ điển không an toàn theo JMM: thread khác có thể quan sát reference trong tình huống mà các thao tác khởi tạo object chưa được công bố đúng thứ tự.

Trong nhiều trường hợp, initialization-on-demand holder idiom đơn giản hơn:

~~~java
class ServiceProvider {
    private ServiceProvider() {}

    private static class Holder {
        static final Service INSTANCE = new Service();
    }

    static Service getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

Class initialization được JVM đồng bộ theo quy tắc của JMM, nên holder idiom thường là lựa chọn rõ ràng cho singleton khởi tạo lazy.

## 12. volatile không làm cho mọi biến primitive tự nhiên an toàn

Đối với field primitive, cần phân biệt atomicity của một lần đọc/ghi với atomicity của phép toán ghép.

- Đọc/ghi field volatile là atomic theo JMM, kể cả `long` và `double`.
- Với field `long` hoặc `double` không volatile, JLS cho phép một số implementation thực hiện đọc/ghi như hai hành động 32-bit; không nên dựa vào tính atomic của chúng nếu không có đồng bộ.
- Với `int`, `boolean`, reference và các primitive khác, một lần đọc/ghi đơn lẻ có semantics atomic tương ứng, nhưng phép toán ghép vẫn có thể race.

Ví dụ, `volatile long total; total += delta;` vẫn không nguyên tử dù lần đọc và ghi long riêng lẻ là atomic.

## 13. volatile và final không thay thế nhau

`final` field có semantics đặc biệt liên quan đến quá trình khởi tạo object. Nếu object được xây dựng đúng cách (không để `this` thoát khỏi constructor), các thread khác có bảo đảm đặc biệt khi quan sát final fields sau khi object được tạo.

Nhưng final không có nghĩa field có thể thay đổi để publish state mới. volatile dành cho field có thể được cập nhật và cần visibility/order giữa các thread.

| Từ khóa | Mục đích chính |
|---|---|
| `final` | Giá trị field không được gán lại sau khi constructor hoàn tất; có semantics an toàn đặc biệt cho final fields |
| `volatile` | Cho phép cập nhật field và thiết lập visibility/order giữa các volatile access |
| `synchronized` | Mutual exclusion và visibility qua monitor |
| `Atomic*` | Các thao tác atomic trên giá trị hoặc reference |

Một field không thể đồng thời khai báo `final volatile` trong Java vì hai modifier có mục đích không tương thích cho cùng field.

## 14. VarHandle và các memory access mode

Từ Java 9, `VarHandle` cung cấp cách truy cập field hoặc phần tử array với nhiều memory ordering mode:

- `getPlain` / `setPlain`: semantics gần với truy cập thường, không tạo đồng bộ liên thread.
- `getOpaque` / `setOpaque`: bảo đảm coherence cho một biến nhưng ordering yếu hơn acquire/release.
- `getAcquire` / `setRelease`: semantics acquire/release.
- `getVolatile` / `setVolatile`: semantics volatile.
- `compareAndSet`, `compareAndExchange` và các biến thể: thao tác cập nhật có điều kiện atomic.

Ví dụ:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

class Flag {
    private int state;
    private static final VarHandle STATE;

    static {
        try {
            STATE = MethodHandles.lookup()
                .findVarHandle(Flag.class, "state", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(int value) {
        STATE.setRelease(this, value);
    }

    int read() {
        return (int) STATE.getAcquire(this);
    }
}
~~~

VarHandle hữu ích cho thư viện concurrent hoặc cấu trúc dữ liệu cần ordering cụ thể. Nó làm API phức tạp hơn; chỉ dùng khi hiểu rõ memory semantics và có benchmark/kiểm thử concurrency phù hợp. Với state đơn giản, volatile hoặc Atomic class thường dễ đọc hơn.

## 15. Data race và race condition

Hai thuật ngữ thường được dùng gần nhau nhưng không hoàn toàn giống nhau:

- **Data race:** hai hành động xung đột trên cùng biến, ít nhất một là ghi, diễn ra bởi các thread khác nhau và không được sắp thứ tự bởi happens-before.
- **Race condition:** kết quả chương trình phụ thuộc vào timing/interleaving giữa các thread. Có thể xuất hiện ngay cả khi từng truy cập biến không có data race, nếu protocol hoặc thao tác ghép không được bảo vệ đúng.

Ví dụ data race:

~~~java
class UnsafeFlag {
    boolean ready;
}
~~~

Một thread ghi `ready`, thread khác đọc mà không có đồng bộ. Chương trình không có HB giữa hai hành động đó.

Ví dụ race condition với field volatile:

~~~java
class UnsafeOnce {
    volatile boolean initialized;

    void initializeOnce() {
        if (!initialized) {
            doInitialize();
            initialized = true;
        }
    }

    void doInitialize() {
        // Có thể bị chạy đồng thời bởi nhiều thread.
    }
}
~~~

Các truy cập volatile có visibility/order, nhưng check-then-act không phải atomic. Vì vậy, race condition vẫn tồn tại dù field volatile.

## 16. Kiểm thử concurrency đúng cách

Concurrency bug phụ thuộc interleaving nên có thể không xuất hiện trong một lần chạy. Một test dùng `Thread.sleep()` để “tạo thời gian” không chứng minh được quan hệ happens-before.

Các công cụ và cách tiếp cận:

- Dùng `CountDownLatch`, `CyclicBarrier` hoặc `Phaser` để điều phối điểm bắt đầu/kết thúc.
- Chạy test lặp lại với nhiều thread và nhiều iteration.
- Dùng **jcstress** để khảo sát các kết quả được phép theo JMM cho những đoạn code nhỏ.
- Dùng code review để xác định tất cả đường đọc/ghi của shared state.
- Dùng thread dump/JFR khi điều tra contention hoặc trạng thái chờ trong ứng dụng.

### 16.1. Test logic check-then-act

Ví dụ kiểm thử một counter:

~~~java
var counter = new Counter();
int workers = 8;
int incrementsPerWorker = 100_000;

// Mỗi worker thực hiện incrementsPerWorker lần increment().
// Dùng CountDownLatch để đồng bộ bắt đầu và chờ hoàn tất.
// Kết quả mong đợi: workers * incrementsPerWorker.
~~~

Với counter dùng `volatile int` và `count++`, kết quả có thể thấp hơn mong đợi. Với `AtomicInteger.incrementAndGet()` hoặc phương thức synchronized, kết quả phải đúng nếu mọi cập nhật đi qua cơ chế đó.

Đây là ví dụ kiểm tra ý tưởng; trong test thực tế cần tạo executor, latch, xử lý exception từ worker và shutdown executor trong `finally`.

### 16.2. jcstress

jcstress là harness của OpenJDK để kiểm thử các tương tác concurrency và hành vi JMM. Nó chạy nhiều actor với các cách xen kẽ khác nhau và phân loại kết quả quan sát được.

Ví dụ, với một biến thường và một biến volatile, có thể thiết kế test để kiểm tra reader có thể quan sát trạng thái nào. Không nên thay jcstress bằng một vòng lặp stress test tự viết rồi kết luận mọi interleaving đã được kiểm tra.

## 17. Chọn cơ chế theo loại bài toán

| Bài toán | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Cờ dừng cho worker | `volatile boolean` hoặc interrupt theo hợp đồng | Một trạng thái đơn giản, đọc thường xuyên |
| Publish immutable config | `volatile Config` | Công bố reference mới và dữ liệu đã khởi tạo |
| Counter chính xác nhiều writer | `AtomicLong` hoặc lock | Cần atomic increment |
| Counter telemetry contention cao | `LongAdder` | Tăng throughput, chấp nhận snapshot sum không atomic |
| Kiểm tra rồi cập nhật nhiều field | `synchronized` hoặc `Lock` | Bảo vệ toàn bộ invariant |
| State machine CAS | `AtomicReference` hoặc `VarHandle` | Chuyển state nguyên tử có điều kiện |
| Queue producer-consumer | Concurrent collection hoặc BlockingQueue | Protocol và coordination đã được triển khai |

Đây là gợi ý khởi đầu, không phải quy tắc cứng. Cần xem semantics, contention, fairness, latency và yêu cầu nhất quán của ứng dụng.

## 18. Những lỗi thiết kế thường gặp

### 18.1. Dùng volatile cho counter

~~~java
private volatile int requests;

void record() {
    requests++;
}
~~~

Sai nếu nhiều thread cùng ghi và cần đếm chính xác. Dùng AtomicInteger/LongAdder hoặc lock tùy yêu cầu.

### 18.2. Dùng volatile cho check-then-act

~~~java
if (!started) {
    started = true;
    startService();
}
~~~

Ngay cả khi `started` là volatile, nhiều thread vẫn có thể cùng đọc false trước khi bất kỳ thread nào ghi true. Bảo vệ cả kiểm tra và hành động bằng lock hoặc CAS state transition.

### 18.3. Chỉ volatile một field nhưng đọc các field liên quan không có protocol

Nếu field volatile là cờ công bố, hãy bảo đảm writer ghi dữ liệu trước cờ và reader đọc dữ liệu sau khi thấy cờ. Đảo thứ tự hoặc cập nhật dữ liệu sau publish có thể phá vỡ ý định.

### 18.4. Publish object rồi tiếp tục mutate không đồng bộ

volatile reference chỉ bảo đảm công bố object tại thời điểm ghi reference. Các mutation sau đó cần cơ chế đồng bộ riêng, hoặc object nên immutable.

### 18.5. Dùng nhiều volatile field để biểu diễn một state

Nhiều volatile field không cung cấp snapshot atomic cho cả nhóm. Nếu invariant trải qua nhiều giá trị, dùng immutable holder qua một reference hoặc lock.

## 19. Quan sát đồng bộ trong runtime

JMM correctness không thể được chứng minh chỉ bằng một thread dump hoặc JFR recording, nhưng công cụ runtime hữu ích khi tìm contention và hành vi thực tế.

### 19.1. Thread dump

Có thể lấy thread dump bằng:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc:

~~~bash
jstack <pid>
~~~

Thread dump giúp tìm:

- Thread đang BLOCKED để lấy monitor.
- Thread đang WAITING hoặc TIMED_WAITING.
- Stack trace chỉ ra critical section hoặc lock acquisition.
- Deadlock được JVM phát hiện.

Thread dump không chứng minh field volatile được dùng đúng hoặc không có data race. Nó là snapshot trạng thái thread tại thời điểm chụp.

### 19.2. JFR monitor và thread events

JFR có thể ghi nhận monitor contention, thread park, execution sample và các event liên quan. Có thể bắt recording:

~~~bash
jcmd <pid> JFR.start name=concurrency settings=profile duration=120s filename=concurrency.jfr
~~~

Mở recording bằng Java Mission Control để tìm lock contention, thời gian park và CPU usage. Event cụ thể và mức chi tiết phụ thuộc JDK và recording settings.

### 19.3. Đọc bytecode

Để quan sát bytecode của class:

~~~bash
javap -c -p -v Counter.class
~~~

Bytecode giúp nhận ra chuỗi load/add/store trong `count++`. Nhưng bytecode không cho biết toàn bộ memory barrier hoặc native instruction mà JIT sẽ phát ra. Để xem compiler behavior, cần compilation log hoặc công cụ JIT assembly phù hợp.

## 20. Bảng so sánh tổng hợp

| Cơ chế | Visibility | Ordering | Atomic read-modify-write | Mutual exclusion |
|---|---|---|---|---|
| Plain field không đồng bộ | Không có bảo đảm liên thread tổng quát | Không có HB giữa các thread | Không | Không |
| volatile field | Có cho volatile access theo HB | Có | Không tự động | Không |
| AtomicInteger/AtomicReference | Có theo memory semantics của API | Có | Có cho thao tác atomic được cung cấp | Không khóa monitor |
| synchronized | Có qua unlock/lock | Có qua monitor HB | Có nếu toàn bộ chuỗi được bảo vệ cùng monitor | Có |
| Lock | Có qua lock/unlock | Có theo hợp đồng Lock | Có nếu thao tác nằm trong critical section | Có |
| LongAdder | Có theo hợp đồng concurrent class | Có cho các thao tác của lớp | Increment atomic theo cell, tổng đọc không phải snapshot nguyên tử toàn cục | Không phải lock bảo vệ invariant |

“Atomic read-modify-write” ở bảng nói về thao tác API cụ thể, không có nghĩa mọi chuỗi nhiều thao tác của lớp atomic tự động thành transaction.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| volatile làm `count++` atomic | Mỗi read/write volatile atomic riêng lẻ; read-modify-write gồm nhiều hành động |
| volatile chỉ cần cho boolean | volatile có thể áp dụng cho field nhiều kiểu, kể cả reference và primitive |
| volatile ghi thẳng xuống RAM | JMM định nghĩa visibility/order; implementation dùng cache coherence và memory barriers phù hợp |
| Đọc volatile là đủ để bảo vệ mọi field khác | Cần protocol publish đúng thứ tự và quan hệ HB; mutation sau publish cần đồng bộ riêng |
| volatile reference làm object graph thread-safe | Chỉ field reference đó có semantics volatile; object mutable bên trong cần cơ chế riêng |
| Hai volatile field tạo snapshot nhất quán | Mỗi field được truy cập riêng; cặp field không được cập nhật như một transaction |
| AtomicInteger chỉ là volatile int | Atomic class cung cấp thao tác read-modify-write như CAS/increment |
| LongAdder thay thế AtomicLong ở mọi nơi | LongAdder phù hợp counter thống kê contention cao; sum không phải snapshot atomic cho invariant |
| synchronized luôn chậm hơn volatile | Hai cơ chế có semantics khác nhau; chọn đúng trước rồi benchmark |
| Thread.sleep tạo happens-before | Sleep không thiết lập quan hệ đồng bộ giữa hai thread |
| Không tái hiện được race trong test nghĩa là không có race | Interleaving lỗi có thể hiếm; dùng jcstress và phân tích JMM |
| volatile sửa được check-then-act | Cần atomic state transition hoặc lock bảo vệ toàn bộ chuỗi |

## Ghi nhớ

`volatile` bảo đảm visibility và ordering cho các lần đọc/ghi field volatile theo Java Memory Model. Một volatile write và volatile read tương ứng tạo quan hệ synchronizes-with, từ đó hình thành happens-before với các thao tác trước/sau theo program order. Điều này hữu ích cho cờ dừng, publish immutable snapshot và công bố dữ liệu đã chuẩn bị.

Mỗi lần đọc hoặc ghi volatile là atomic, nhưng phép toán ghép như `count++`, `balance += amount` và check-then-act vẫn có thể bị xen giữa. Dùng `AtomicInteger` hoặc `AtomicReference` cho thao tác cập nhật nguyên tử phù hợp; dùng `LongAdder` cho counter thống kê nhiều writer khi chấp nhận snapshot sum không atomic; dùng `synchronized` hoặc `Lock` khi cần bảo vệ một chuỗi thao tác hay invariant nhiều field. Chọn cơ chế theo semantics cần bảo đảm, rồi kiểm chứng contention và hiệu năng bằng workload thực tế.
