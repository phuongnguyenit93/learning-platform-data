# Thứ tự happens-before trong Java Memory Model

Trong chương trình Java đa luồng, việc một thread ghi dữ liệu không có nghĩa thread khác sẽ nhìn thấy dữ liệu đó đúng lúc hoặc theo đúng thứ tự mà lập trình viên dự đoán. **Java Memory Model (JMM)** định nghĩa những quan hệ đồng bộ và quy tắc quan sát bộ nhớ để chương trình có hành vi nhất quán trên các JVM và phần cứng khác nhau.

Khái niệm trung tâm là **happens-before (HB)**: một quan hệ thứ tự giữa các hành động. Nếu hành động A happens-before hành động B, các hiệu ứng bộ nhớ của A được bảo đảm có thể được quan sát theo quy tắc JMM tại B. Quan hệ này là nền tảng để hiểu `volatile`, `synchronized`, `Lock`, `Thread.start()`, `Thread.join()` và các API đồng thời như `ExecutorService`/`Future`.

JMM được chuẩn hóa từ Java 5 và vẫn là nền tảng của Java hiện đại. Các tối ưu của compiler, JIT và CPU được phép thay đổi thứ tự thực thi nội bộ, miễn là hành vi quan sát được vẫn tuân thủ JMM. Vì vậy, lập trình viên cần thiết kế đồng bộ dựa trên **quan hệ happens-before**, không dựa vào phỏng đoán về thứ tự lệnh vật lý.

## 1. Happens-before là gì?

Happens-before là quan hệ thứ tự **một phần** (partial order) giữa các hành động trong chương trình. Nó không phải đồng hồ đo thời gian và cũng không có nghĩa mọi hành động của mọi thread đều được xếp thành một hàng duy nhất.

Nếu A happens-before B:

- A được sắp trước B theo mô hình bộ nhớ.
- Các thao tác ghi được thực hiện trước A có thể được bảo đảm nhìn thấy sau B nếu chúng được nối bằng quan hệ HB thích hợp.
- Compiler/JIT/CPU không được tạo ra kết quả quan sát vi phạm những bảo đảm đó.

Nếu không có quan hệ HB giữa hai hành động, chỉ nhìn thứ tự dòng mã hoặc thời gian dự kiến của thread **không đủ** để kết luận thread kia sẽ thấy giá trị nào.

### 1.1. Hai nguồn tạo quan hệ happens-before

Có thể xây dựng quan hệ HB từ hai nhóm cạnh:

1. **Program order:** trong một thread, hành động trước happens-before hành động sau theo thứ tự chương trình của thread đó.
2. **Synchronizes-with:** một số thao tác đồng bộ tạo quan hệ giữa các thread, ví dụ unlock/lock cùng monitor hoặc ghi/đọc cùng biến `volatile`.

Quan hệ HB là **bắc cầu (transitive)**: nếu A HB B và B HB C thì A HB C.

```text
Program order trong thread A:
  write(data) ──HB──> write(flag)
                            |
                            | synchronizes-with
                            v
Program order trong thread B:
                       read(flag) ──HB──> read(data)

Suy ra: write(data) happens-before read(data).
```

Trong sơ đồ, cạnh đồng bộ nối hai thread; các cạnh program order nằm bên trong từng thread. Chính sự kết hợp và tính bắc cầu tạo nên bảo đảm visibility.

## 2. Các quy tắc synchronizes-with quan trọng

JMM quy định nhiều thao tác tạo cạnh synchronizes-with. Những quy tắc sau là các trường hợp thường gặp trong ứng dụng Java:

| Thao tác đồng bộ | Quan hệ được tạo |
| --- | --- |
| Ghi một biến `volatile` | Một lần ghi vào biến `volatile` happens-before các lần đọc tiếp theo của chính biến đó theo thứ tự đồng bộ |
| Thoát khỏi monitor bằng `synchronized` (unlock) | Happens-before lần vào monitor tiếp theo (lock) trên **cùng monitor** |
| Gọi `Thread.start()` | Lệnh gọi `start()` happens-before mọi hành động trong thread được bắt đầu |
| Thread kết thúc | Các hành động của thread happens-before thread khác phát hiện thread đó đã kết thúc, ví dụ `join()` trả về |
| Gọi `interrupt()` | Lệnh gọi interrupt happens-before điểm thread khác phát hiện trạng thái interrupted theo cơ chế được JMM quy định |
| Khởi tạo mặc định các trường | Việc ghi giá trị mặc định (0, `false`, `null`) happens-before hành động đầu tiên của mỗi thread |

Các API đồng thời trong `java.util.concurrent` cũng định nghĩa các **memory consistency effects** cụ thể. Ví dụ, thao tác submit tác vụ và lấy kết quả bằng `Future.get()` tạo các bảo đảm HB được mô tả ở phần 8.

### 2.1. Program order không đủ để đồng bộ hai thread

Trong một thread, thứ tự:

```java
int data = 42;
boolean ready = true;
```

được giữ theo program order. Nhưng nếu một thread khác đọc `ready` và `data` mà không có cơ chế đồng bộ, program order của thread ghi **không tự tạo cạnh HB sang thread đọc**.

Đây là lý do một biến cờ thông thường không đủ để truyền thông tin giữa các thread.

## 3. Ví dụ data race: ghi dữ liệu rồi bật cờ thường

Xét chương trình:

```java
class UnsafePublication {
    static int data;
    static boolean ready;

    static void writer() {
        data = 42;
        ready = true;
    }

    static void reader() {
        if (ready) {
            System.out.println(data);
        }
    }
}
```

Nếu `writer()` và `reader()` chạy ở hai thread khác nhau, chương trình không có quan hệ đồng bộ giữa lần ghi `ready` và lần đọc `ready`. Nếu reader quan sát `ready == true`, JMM **không bảo đảm** nó sẽ quan sát `data == 42` từ lần ghi tương ứng. Đây là một data race: hai thread truy cập cùng biến `ready`, có ít nhất một thao tác ghi, nhưng các thao tác không được sắp thứ tự bằng HB.

Không nên kết luận kết quả dựa trên một lần chạy thấy đúng trên máy phát triển. Hành vi có thể thay đổi theo JIT, CPU, tối ưu hóa, cách chạy và tải hệ thống.

### 3.1. Sửa bằng volatile flag

```java
class SafePublication {
    static int data;
    static volatile boolean ready;

    static void writer() {
        data = 42;
        ready = true; // volatile write
    }

    static void reader() {
        if (ready) { // volatile read
            System.out.println(data); // Bảo đảm thấy 42 nếu nhánh này chạy.
        }
    }
}
```

Giải thích theo chuỗi HB:

1. Trong writer, `data = 42` happens-before `ready = true` theo program order.
2. Lần ghi `ready = true` là volatile write; lần đọc `ready` quan sát giá trị `true` là volatile read tương ứng, tạo synchronizes-with.
3. Trong reader, lần đọc `ready` happens-before thao tác đọc `data` theo program order.
4. Từ tính bắc cầu, `data = 42` happens-before thao tác đọc `data`.

Vì vậy, khi reader đi vào nhánh `if (ready)`, nó nhìn thấy dữ liệu được công bố trước lần ghi volatile tương ứng.

```text
Writer: data = 42 ──HB──> volatile write ready = true
                                     |
                                     | synchronizes-with
                                     v
Reader:                         volatile read ready
                                     |
                                     | HB
                                     v
                                read data
```

**Điều kiện quan trọng:** reader phải thực sự quan sát lần ghi volatile đã công bố dữ liệu (trong ví dụ chỉ có một lần ghi `true`). Nếu có nhiều lần reset/cập nhật, cần thiết kế giao thức trạng thái rõ ràng; không suy rộng ví dụ thành một giao thức truyền nhiều phiên bản dữ liệu mà không có quy tắc đồng bộ tương ứng.

## 4. Monitor: synchronized tạo HB qua cùng một khóa

`synchronized` vừa cung cấp mutual exclusion vừa tạo quan hệ bộ nhớ. Một lần **unlock** monitor happens-before lần **lock tiếp theo** trên cùng monitor.

```java
class SharedState {
    private int data;
    private boolean ready;
    private final Object lock = new Object();

    void publish(int value) {
        synchronized (lock) {
            data = value;
            ready = true;
        } // Unlock lock.
    }

    int readIfReady() {
        synchronized (lock) {
            if (!ready) {
                return -1;
            }
            return data;
        } // Lock cùng object lock.
    }
}
```

Khi một thread rời khối `synchronized (lock)` trong `publish`, thao tác unlock tạo cạnh synchronizes-with tới lần lock tiếp theo trên **đúng object `lock`**. Các thao tác ghi `data` và `ready` trước unlock vì thế được bảo đảm trước những thao tác đọc trong khối đồng bộ sau đó.

### 4.1. Khóa phải là cùng một monitor

Hai khối `synchronized` khóa hai object khác nhau không tự tạo quan hệ HB với nhau:

```java
private final Object writerLock = new Object();
private final Object readerLock = new Object();

void write() {
    synchronized (writerLock) {
        shared = 10;
    }
}

int read() {
    synchronized (readerLock) {
        return shared;
    }
}
```

Nếu không có cơ chế đồng bộ khác, việc cùng viết `synchronized` không đủ: writer và reader đang khóa **hai monitor khác nhau**. Muốn dùng monitor để bảo vệ một trạng thái, mọi đường đọc/ghi liên quan phải phối hợp trên cùng khóa.

### 4.2. Khóa trên this và khóa class

Hai dạng sau khóa hai monitor khác nhau:

```java
synchronized void update() {
    // Khóa monitor của this.
}

static synchronized void refresh() {
    // Khóa object Class tương ứng.
}
```

Instance synchronized method khóa `this`; static synchronized method khóa object `Class` của lớp. Không được giả định chúng loại trừ lẫn nhau. Hãy chọn một chính sách khóa nhất quán cho trạng thái cần bảo vệ.

## 5. Volatile bảo đảm visibility/order, không làm phép ghép thành atomic

`volatile` phù hợp để công bố trạng thái hoặc giá trị đơn giản giữa các thread. Một volatile write và volatile read tương ứng tạo quan hệ đồng bộ, nhưng thao tác đọc-sửa-ghi gồm nhiều bước vẫn có thể bị xen kẽ.

Ví dụ sai nếu cần đếm chính xác:

```java
class UnsafeCounter {
    volatile int count;

    void increment() {
        count++; // read, cộng 1, write; không phải một thao tác atomic.
    }
}
```

Hai thread có thể cùng đọc `count == 5`, cùng tính `6`, rồi lần lượt ghi `6`. Kết quả cuối là `6` dù đã có hai lần increment. `volatile` bảo đảm các lần đọc/ghi volatile có visibility/order, nhưng **không biến `count++` thành một phép tăng nguyên tử**.

Nếu cần tăng bộ đếm đồng thời, dùng `AtomicInteger`:

```java
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int value() {
        return count.get();
    }
}
```

`AtomicInteger` cung cấp thao tác cập nhật nguyên tử cho một giá trị. Nếu bất biến nghiệp vụ liên quan nhiều trường hoặc nhiều thao tác, một atomic đơn lẻ không thay thế được khóa bao quanh toàn bộ trạng thái.

## 6. Thread.start và Thread.join cũng tạo happens-before

Một thread được khởi chạy bằng `start()` sẽ nhìn thấy những hành động đã xảy ra trước lời gọi `start()` trong thread tạo nó.

```java
class StartJoinExample {
    private int initialValue = 10;

    public static void main(String[] args) throws InterruptedException {
        StartJoinExample example = new StartJoinExample();

        Thread worker = new Thread(() -> {
            System.out.println(example.initialValue); // 10
        });

        // Ghi initialValue đã xảy ra trước start().
        worker.start();
        worker.join();
    }
}
```

Theo JMM, hành động trước `worker.start()` happens-before mọi hành động trong thread `worker`. Vì vậy, worker thấy giá trị đã gán trước khi start.

Khi `worker` kết thúc, các hành động của worker happens-before một thread khác phát hiện nó kết thúc. `join()` trả về bình thường là cách phổ biến để chờ và quan sát việc hoàn tất:

```java
class ResultAfterJoin {
    private int result;

    void runAndRead() throws InterruptedException {
        Thread worker = new Thread(() -> result = 42);
        worker.start();
        worker.join();

        System.out.println(result); // 42
    }
}
```

Sau khi `join()` trả về, thread gọi có thể quan sát kết quả mà worker ghi trước khi kết thúc. Nếu không chờ hoặc dùng cơ chế đồng bộ khác, không được suy ra kết quả đã được công bố an toàn.

## 7. Khởi tạo đối tượng, final fields và safe publication

Một đối tượng được tạo trong một thread rồi chia sẻ cho thread khác cần được **công bố an toàn** (safe publication). Nếu tham chiếu bị chia sẻ mà không có quan hệ HB thích hợp, thread đọc có thể quan sát trạng thái chưa được công bố theo cách mà lập trình viên mong đợi.

### 7.1. Công bố qua volatile reference

```java
class Config {
    final int port;
    String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class ConfigHolder {
    private volatile Config current;

    void publish() {
        current = new Config(8080, "api.internal");
    }

    Config read() {
        return current;
    }
}
```

Việc ghi tham chiếu `current` là volatile write. Thread đọc tham chiếu qua volatile read tương ứng nhận được các bảo đảm công bố các thao tác khởi tạo trước lần ghi đó. Cả trường `port` lẫn `host` được khởi tạo trước khi tham chiếu được công bố.

### 7.2. Công bố qua synchronized

```java
class ConfigRegistry {
    private Config current;

    synchronized void publish(Config config) {
        current = config;
    }

    synchronized Config read() {
        return current;
    }
}
```

Hai phương thức khóa cùng monitor `this`, nên unlock sau `publish` happens-before lock tiếp theo trong `read`. Đây là một cách công bố trạng thái đơn giản khi mọi lần truy cập đều tuân thủ cùng khóa.

### 7.3. Final fields có bảo đảm riêng

JMM có quy tắc đặc biệt cho trường `final`: nếu đối tượng được khởi tạo đúng cách và `this` không bị làm lộ trước khi constructor hoàn tất, thread khác có thể nhận được bảo đảm về giá trị đã thiết lập cho các trường `final` khi truy cập đối tượng đó. Tuy nhiên:

- Quy tắc `final` không thay thế mọi yêu cầu safe publication cho các trường mutable không-final.
- Không để `this` thoát khỏi constructor trước khi hoàn tất khởi tạo.
- Nếu đối tượng được sửa sau constructor, việc sửa đó vẫn cần đồng bộ phù hợp để thread khác quan sát an toàn.

Đối với thiết kế thông thường, ưu tiên đối tượng immutable và công bố qua `volatile`, khóa, static initialization hoặc cơ chế đồng thời có hợp đồng memory consistency rõ ràng. Trường `final` hỗ trợ tính bất biến của trạng thái được thiết lập trong constructor, nhưng không thay thế đồng bộ cho những thay đổi mutable sau đó.

## 8. Happens-before trong ExecutorService và Future

Java 5 bổ sung các API đồng thời cấp cao như `ExecutorService` và `Future`. Chúng không chỉ giúp quản lý thread; hợp đồng memory consistency của chúng cũng tạo quan hệ happens-before hữu ích.

Theo hợp đồng của `ExecutorService`:

1. Các hành động trong thread gọi **trước khi submit** một `Runnable` hoặc `Callable` happens-before các hành động trong tác vụ đó.
2. Các hành động của tác vụ happens-before hành động sau khi thread khác lấy kết quả thành công qua `Future.get()`.

Ví dụ:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class FutureVisibility {
    public static void main(String[] args) throws Exception {
        int input = 40;

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<Integer> future = executor.submit(() -> input + 2);

            int result = future.get();
            System.out.println(result); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ, `future.get()` chờ tác vụ hoàn thành nếu cần và trả kết quả. Các hành động của tác vụ được bảo đảm trước những hành động tiếp theo của thread nhận kết quả qua `get()`. Không cần tự tạo cờ `volatile` chỉ để đọc kết quả đã trả qua `Future`.

`Future.get()` có thể ném `InterruptedException` hoặc `ExecutionException`; ví dụ khai báo `throws Exception` để tập trung vào memory consistency. Mã sản phẩm nên xử lý interruption đúng cách và xử lý lỗi của tác vụ theo hợp đồng.

### 8.1. Lock từ java.util.concurrent.locks

Các implementation của `Lock` phải cung cấp memory synchronization semantics tương ứng với thao tác monitor:

- `unlock()` trên một lock happens-before lần `lock()` thành công tiếp theo trên cùng lock.
- Dùng cùng một instance lock cho các đường đọc/ghi cần phối hợp.
- `tryLock()` chỉ tạo hiệu ứng đồng bộ nếu thực sự lấy được lock theo hợp đồng của implementation; không xem một lần thử thất bại là đã vào vùng bảo vệ.

Ví dụ:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

class LockedState {
    private final Lock lock = new ReentrantLock();
    private int value;

    void write(int next) {
        lock.lock();
        try {
            value = next;
        } finally {
            lock.unlock();
        }
    }

    int read() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

`finally` bảo đảm khóa được nhả khi khối xử lý kết thúc bình thường hoặc ném exception. Nếu quên `unlock`, các thread khác có thể bị chặn vô thời hạn.

## 9. Những thao tác không tự tạo happens-before

Không phải mọi API có vẻ “đợi” hoặc “chuyển nhường CPU” đều tạo quan hệ đồng bộ bộ nhớ.

| Thao tác | Có tự tạo HB để công bố dữ liệu giữa hai thread không? | Giải thích |
| --- | --- | --- |
| `Thread.sleep(...)` | Không | Chỉ tạm dừng thread; không đồng bộ dữ liệu chia sẻ |
| `Thread.yield()` | Không | Gợi ý scheduler; không phải memory barrier |
| Đọc/ghi một biến thường không có đồng bộ | Không | Có thể tạo data race |
| Gọi một phương thức bất kỳ trên cùng đối tượng | Không tự động | Cần hợp đồng đồng bộ cụ thể của phương thức |
| Khóa hai object khác nhau | Không | Monitor khác nhau không tạo cạnh unlock/lock tương ứng |
| `volatile` trên biến A, đọc biến B | Không tự động | Cần đọc đúng biến volatile tạo cạnh công bố |
| Ghi xong rồi `println` | Không phải cơ chế công bố tổng quát | Không dựa vào side effect I/O để thay đồng bộ |

Ví dụ sai:

```java
static int data;
static boolean ready;

static void writer() {
    data = 42;
    ready = true;
}

static void reader() throws InterruptedException {
    while (!ready) {
        Thread.sleep(10); // Không làm ready/data trở nên an toàn.
    }
    System.out.println(data);
}
```

Thêm `sleep` vào vòng lặp không sửa được data race. Nếu cần polling trạng thái, ít nhất biến trạng thái phải có cơ chế công bố thích hợp; trong nhiều trường hợp nên dùng `BlockingQueue`, `CountDownLatch`, `Future`, `Condition` hoặc một abstraction đồng thời phù hợp hơn.

## 10. Data race, race condition và tính nhất quán tuần tự

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Data race:** hai hành động xung đột trên cùng biến (ít nhất một là ghi), thực hiện bởi các thread khác nhau và không được sắp thứ tự bởi happens-before.
- **Race condition:** kết quả chương trình phụ thuộc vào thứ tự/timing tương tác giữa các thao tác; có thể xảy ra ngay cả khi từng truy cập riêng lẻ là atomic hoặc không có data race.
- **Sequential consistency (SC):** một chương trình được thực thi như thể các hành động có một thứ tự toàn cục phù hợp với program order của từng thread.

JMM bảo đảm **chương trình được đồng bộ đúng (correctly synchronized)** có thể được quan sát như sequentially consistent. Nói chính xác hơn, một chương trình được đồng bộ đúng là chương trình mà mọi thực thi tuần tự nhất quán của nó đều không có data race. Đây là lý do việc thiết kế để tránh data race rất quan trọng: lập trình viên có thể suy luận kết quả dựa trên thứ tự chương trình và đồng bộ rõ ràng hơn.

Không phải mọi race condition đều biến mất chỉ vì thêm `volatile`. Ví dụ, kiểm tra rồi cập nhật một biến bằng hai thao tác riêng có thể vẫn không nguyên tử:

```java
if (balance >= amount) {
    balance -= amount;
}
```

Nếu nhiều thread cùng chạy đoạn mã, một thread có thể kiểm tra số dư trước khi thread kia cập nhật. Bảo vệ một biến bằng `volatile` không làm cả chuỗi “kiểm tra + trừ” thành một thao tác nguyên tử. Cần dùng cùng khóa cho toàn bộ invariant hoặc thiết kế thao tác atomic phù hợp.

## 11. Cách phân tích một vấn đề visibility theo HB

Khi đọc một đoạn mã đa luồng, có thể phân tích theo trình tự:

1. **Xác định dữ liệu chia sẻ:** trường nào được nhiều thread đọc/ghi? Có trường hợp đọc-sửa-ghi hay invariant gồm nhiều trường không?
2. **Liệt kê hành động:** xác định các lần ghi, đọc, khóa, mở khóa, submit, get, start và join.
3. **Tìm program order:** nối các hành động theo thứ tự trong từng thread.
4. **Tìm synchronizes-with:** xác định đúng volatile variable, cùng monitor, cùng lock hoặc memory consistency contract của API.
5. **Dùng tính bắc cầu:** kiểm tra thao tác ghi có happens-before thao tác đọc cần bảo vệ không.
6. **Kiểm tra atomicity riêng:** HB bảo đảm visibility/order nhưng không tự biến một chuỗi nhiều thao tác thành atomic.
7. **Kiểm tra đường công bố và vòng đời:** tham chiếu có bị lộ trước constructor không, thread có được join/get không, hoặc queue/future có bảo đảm truyền dữ liệu không?

### Ví dụ phân tích nhanh

```java
class Message {
    int payload;
    volatile boolean published;
}

// Thread A
message.payload = 99;
message.published = true;

// Thread B
if (message.published) {
    use(message.payload);
}
```

Nếu thread B đọc được `published == true` từ lần ghi công bố, ta có:

```text
write payload
   -> program order
write volatile published
   -> synchronizes-with
read volatile published
   -> program order
read payload
```

Suy ra lần ghi `payload = 99` happens-before lần đọc `payload`, nên thread B thấy giá trị đã công bố. Nếu sau đó thread A tiếp tục sửa `payload` mà không có đồng bộ mới, ví dụ đơn giản này không bảo vệ các lần cập nhật sau; phải thiết kế giao thức đồng bộ cho toàn bộ vòng đời dữ liệu.

## 12. Những lỗi thường gặp

| Lỗi | Vì sao sai | Hướng xử lý |
| --- | --- | --- |
| Cho rằng dòng ghi chạy trước theo thời gian là thread khác sẽ thấy | Không có quan hệ HB thì không có bảo đảm visibility | Tạo cạnh đồng bộ rõ ràng |
| Dùng cờ boolean thường để báo dữ liệu sẵn sàng | Có thể tạo data race và thiếu visibility | Dùng `volatile`, monitor hoặc primitive đồng bộ phù hợp |
| Dùng `volatile` để thay `count++` atomic | `count++` gồm đọc, tính, ghi | Dùng `AtomicInteger` hoặc khóa |
| Khóa đọc bằng object A, khóa ghi bằng object B | Không có synchronizes-with qua cùng monitor | Dùng cùng một khóa |
| Gọi `sleep()` để “đợi bộ nhớ cập nhật” | Sleep không tạo HB | Dùng wait/notify, lock, latch, queue hoặc Future đúng hợp đồng |
| Cho rằng `Future` chỉ là nơi giữ kết quả | `get()` có memory consistency effect | Tận dụng submit/get đúng cách, không thêm cờ không cần thiết |
| Để `this` thoát khỏi constructor | Đối tượng có thể bị quan sát trước khi khởi tạo hoàn chỉnh | Tránh escape trong constructor, công bố an toàn |
| Nghĩ `final` bảo vệ mọi trường trong object | Final-field semantics không làm các trường mutable thành thread-safe | Thiết kế immutable hoặc đồng bộ truy cập mutable state |
| Nghĩ không có exception nghĩa là không có data race | Data race có thể biểu hiện như stale read hoặc mất cập nhật | Phân tích JMM, không chỉ dựa vào log/test một lần |

## 13. Bài tập thực hành

### Bài 1 — Tìm cạnh happens-before

Cho:

```java
int data;
volatile boolean ready;

// Writer
data = 7;
ready = true;

// Reader
if (ready) {
    System.out.println(data);
}
```

**Câu hỏi:** nếu reader đọc được `ready == true`, vì sao nó được bảo đảm nhìn thấy `data == 7`?

**Đáp án:** ghi `data` HB ghi volatile `ready` theo program order; volatile write synchronizes-with volatile read tương ứng; volatile read HB lần đọc `data` theo program order. Tính bắc cầu tạo HB từ lần ghi data đến lần đọc data.

### Bài 2 — Vì sao sleep không đủ?

Một thread ghi `value = 10`, sau đó ghi `ready = true`. Thread khác lặp `while (!ready) Thread.sleep(1)` rồi đọc `value`. `ready` là boolean thường.

**Đáp án:** `sleep` chỉ tạm dừng thread, không tạo synchronizes-with. Hai thread vẫn có data race trên `ready` và thiếu quan hệ HB bảo vệ `value`. Cần dùng `volatile`, `synchronized` hoặc primitive đồng bộ phù hợp.

### Bài 3 — Khóa có cùng monitor không?

Thread A ghi `state` trong `synchronized(lockA)`. Thread B đọc `state` trong `synchronized(lockB)`, với `lockA != lockB`.

**Đáp án:** hai monitor khác nhau nên unlock của A không synchronizes-with lock của B. Cần bảo vệ cả đọc và ghi bằng cùng monitor hoặc dùng một cơ chế đồng bộ khác.

### Bài 4 — Volatile có đủ cho bộ đếm?

Một trường `volatile int count` được 10 thread cùng gọi `count++`. Kết quả có bảo đảm bằng tổng số lần gọi không?

**Đáp án:** không. `count++` không atomic. Dùng `AtomicInteger.incrementAndGet()` hoặc bảo vệ phép tăng bằng cùng một khóa.

### Bài 5 — Future công bố kết quả thế nào?

Một thread submit `Callable<Integer>` vào `ExecutorService`, sau đó gọi `future.get()`. Các hành động trong tác vụ có quan hệ thế nào với thread nhận kết quả?

**Đáp án:** hành động trước khi submit happens-before hành động trong task; hành động trong task happens-before hành động sau khi lấy kết quả qua `Future.get()`. Vì vậy, các cập nhật của task được công bố cho thread lấy kết quả theo hợp đồng memory consistency.

## Ghi nhớ

- **Happens-before** là quan hệ thứ tự một phần, được xây từ program order, synchronizes-with và tính bắc cầu.
- **Volatile write/read** trên cùng biến, **unlock/lock** cùng monitor hoặc lock, **start/join**, và các memory consistency effect của concurrent API tạo những cạnh HB quan trọng.
- Khi một thao tác ghi happens-before thao tác đọc, các hiệu ứng bộ nhớ trước lần ghi được công bố theo quy tắc JMM.
- `volatile` bảo đảm visibility/order cho biến đó, nhưng không làm chuỗi `count++` thành atomic; dùng atomic hoặc lock cho cập nhật cần nguyên tử.
- `Thread.sleep()` và `Thread.yield()` không tự tạo quan hệ HB.
- `ExecutorService` và `Future.get()` có hợp đồng memory consistency; tận dụng API cấp cao thay vì tự dựng cờ chia sẻ khi không cần.
- Thiết kế để tránh data race, công bố đối tượng an toàn và bảo vệ toàn bộ invariant chia sẻ bằng cùng một cơ chế đồng bộ.
