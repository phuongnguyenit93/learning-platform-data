# Bức tranh tổng thể của `java.util.concurrent`

> **Phạm vi:** Bài thuộc chương **Java 5 trong Java hiện đại** của module `JAVA_VERSION_JAVA5`. Java 5 đặt nền tảng cho lập trình đồng thời cấp cao qua `java.util.concurrent`, `java.util.concurrent.atomic` và `java.util.concurrent.locks`. Bài tập trung vào những khái niệm, API và cách thực hành **vẫn hữu ích trong Java hiện nay**; các API ra đời ở phiên bản sau được ghi rõ khi xuất hiện.

## 1. Vì sao cần `java.util.concurrent`?

Ứng dụng thường phải làm nhiều việc có thể diễn ra đồng thời: nhận yêu cầu HTTP, gọi dịch vụ khác, xử lý dữ liệu, ghi log, tổng hợp kết quả. Nếu tự tạo và điều phối `Thread` cho từng công việc, lập trình viên phải tự giải quyết cả vòng đời luồng, giới hạn tài nguyên, chuyển kết quả, báo lỗi và đồng bộ dữ liệu.

`java.util.concurrent` cung cấp các **khối xây dựng có hợp đồng rõ ràng** để giải quyết những vấn đề đó. Bốn câu hỏi trung tâm là:

1. **Ai thực thi công việc?** `Executor`, `ExecutorService`, các thread pool.
2. **Làm sao biết công việc xong, lỗi hay bị hủy?** `Callable`, `Future`, timeout và cancellation.
3. **Các tác vụ chia sẻ hoặc trao đổi dữ liệu thế nào?** Concurrent collections, `BlockingQueue`, khóa, atomic variables.
4. **Làm sao phối hợp và bảo đảm thấy đúng dữ liệu?** Synchronizers và quan hệ *happens-before* của Java Memory Model (JMM).

Phân biệt ba khái niệm thường bị gộp làm một:

| Khái niệm | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| **Concurrency** (đồng thời) | Nhiều công việc có tiến độ xen kẽ, có thể phải chờ nhau hoặc chờ I/O | Không nhất thiết chạy cùng một thời điểm |
| **Parallelism** (song song) | Nhiều công việc thực sự chạy cùng lúc trên nhiều nhân CPU | Hữu ích nhất khi công việc có thể chia nhỏ và đủ CPU |
| **Thread safety** (an toàn luồng) | Truy cập đồng thời không làm hỏng bất biến hoặc gây kết quả sai theo hợp đồng đã thiết kế | Có nhiều luồng vẫn có thể sai do *data race*, thứ tự hoặc khóa |

**Nguyên tắc nền:** Hãy bắt đầu từ *tác vụ*, *quyền sở hữu dữ liệu* và *giới hạn tài nguyên*. Tạo nhiều thread hơn không tự động tạo thêm năng lực xử lý.

## 2. Bản đồ các nhóm API còn thiết thực

| Nhóm | API tiêu biểu | Vai trò thực tế |
| --- | --- | --- |
| **Thực thi tác vụ** | `Executor`, `ExecutorService`, `Executors`, `ThreadPoolExecutor` | Tách việc gửi tác vụ khỏi cách bố trí thread; kiểm soát vòng đời và mức đồng thời |
| **Kết quả bất đồng bộ** | `Runnable`, `Callable<V>`, `Future<V>`, `FutureTask<V>` | Theo dõi hoàn thành, lấy kết quả, nhận lỗi, hủy hoặc đặt thời hạn chờ |
| **Lập lịch** | `ScheduledExecutorService`, `ScheduledFuture`, `TimeUnit` | Chạy sau một khoảng trễ hoặc chạy định kỳ |
| **Bộ sưu tập dùng chung** | `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `CopyOnWriteArrayList` | Chia sẻ dữ liệu với các bảo đảm đồng thời phù hợp từng cấu trúc |
| **Trao đổi và điều tiết** | `BlockingQueue`, `ArrayBlockingQueue`, `LinkedBlockingQueue` | Kết nối producer–consumer, chờ khi cần, đặt dung lượng để tạo *backpressure* |
| **Phối hợp tác vụ** | `CountDownLatch`, `Semaphore`, `CyclicBarrier` | Chờ một nhóm hoàn thành, giới hạn tài nguyên, hoặc gặp nhau tại một mốc |
| **Bảo vệ trạng thái** | `Lock`, `ReentrantLock`, `ReadWriteLock`, `Condition` | Bảo vệ một chuỗi thao tác cần nhất quán, điều khiển chờ và đánh thức |
| **Biến nguyên tử** | `AtomicInteger`, `AtomicLong`, `AtomicReference` | Cập nhật đơn biến an toàn mà không cần khóa tường minh trong trường hợp phù hợp |

Các ý tưởng chủ đạo ở trên xuất hiện từ Java 5 và vẫn là nền tảng. Java hiện đại bổ sung **`CompletableFuture` (Java 8)** để kết hợp các bước bất đồng bộ, **`LongAdder` (Java 8)** cho bộ đếm bị tranh chấp cao, **`ForkJoinPool` (Java 7)** cho bài toán chia nhỏ và **virtual threads (Java 21)** cho nhiều tác vụ chờ I/O. Chúng bổ sung lựa chọn, không làm mất giá trị của `ExecutorService`, `Future`, `BlockingQueue` và các bảo đảm bộ nhớ.

## 3. Từ `Runnable`/`Callable` đến `ExecutorService`/`Future`

### Tách định nghĩa công việc khỏi nơi chạy

- `Runnable.run()` biểu diễn công việc không có giá trị trả về trực tiếp và không khai báo checked exception.
- `Callable<V>.call()` biểu diễn công việc trả về `V` và có thể ném checked exception.
- `Executor.execute(Runnable)` yêu cầu thực thi một công việc; giao diện này **không trả `Future`**.
- `ExecutorService.submit(...)` trả về `Future` ngay sau khi tiếp nhận tác vụ, **không đợi tác vụ hoàn thành**.

Quy trình thường gặp:

```text
Ứng dụng tạo task
        |
        v
ExecutorService.submit(task) -----> Future<T> trả về ngay
        |                                  |
        v                                  v
Executor bố trí thực thi             get(timeout), cancel(), isDone()
        |
        v
Task chạy, trả kết quả hoặc lỗi --> Future biểu diễn trạng thái hoàn thành
```

`Future.get()` **chặn thread đang gọi** cho tới khi có kết quả, tác vụ bị hủy hoặc thất bại; bản có timeout có thể ném `TimeoutException`. Nếu task ném ngoại lệ, `get()` ném `ExecutionException` và nguyên nhân nằm trong `getCause()`. Tác vụ bị hủy làm `get()` ném `CancellationException` (unchecked). `Future.cancel(true)` yêu cầu ngắt nếu tác vụ đang chạy nhưng **không bảo đảm dừng được**; tác vụ cần hợp tác với interruption.

### Ví dụ hoàn chỉnh: chạy tác vụ và lấy kết quả có thời hạn

Ví dụ sau dùng cú pháp Java hiện đại, chạy được với **JDK 19+** (`ExecutorService` hỗ trợ `AutoCloseable` từ Java 19):

```java
import java.util.concurrent.*;

public class FutureExample {
    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
            Future<Integer> future = executor.submit(() -> {
                TimeUnit.MILLISECONDS.sleep(150); // Giả lập chờ I/O
                return 21 * 2;
            });

            try {
                Integer result = future.get(1, TimeUnit.SECONDS);
                System.out.println("Kết quả: " + result);
            } catch (TimeoutException e) {
                future.cancel(true);
                System.err.println("Tác vụ vượt thời gian chờ");
            } catch (InterruptedException e) {
                future.cancel(true);
                Thread.currentThread().interrupt(); // Giữ tín hiệu ngắt
            } catch (ExecutionException e) {
                System.err.println("Tác vụ thất bại: " + e.getCause());
            }
        } // close(): ngừng nhận task và chờ executor kết thúc
    }
}
```

Điểm cần hiểu:

- Lambda `() -> ...` là cú pháp từ Java 8; thiết kế `Callable`/`Future` có từ Java 5.
- `get(1, SECONDS)` đặt **giới hạn thời gian chờ của người gọi**, không tự động hủy task khi hết hạn; vì thế ví dụ gọi `cancel(true)` riêng.
- `close()` của `ExecutorService` có thể **chờ lâu** nếu task không chịu kết thúc. Với hệ thống dịch vụ, cần có chiến lược timeout và dừng rõ ràng.
- Trên **Java 5–18**, không dùng try-with-resources để đóng `ExecutorService`; gọi `shutdown()` trong `finally`, và dùng `awaitTermination(...)`/`shutdownNow()` có kiểm soát khi cần chờ hoặc buộc hủy.
- Khi gọi `submit(Runnable)` mà không giữ hoặc đọc `Future`, ngoại lệ xảy ra trong tác vụ có thể bị bỏ sót ở tầng quan sát lỗi. Hãy có chính sách xử lý kết quả và lỗi.

### Vòng đời executor không thể bỏ qua

| Phương thức | Ý nghĩa |
| --- | --- |
| `shutdown()` | Dừng nhận công việc mới; công việc đã nhận vẫn được xử lý; **không chờ** hoàn thành |
| `awaitTermination(timeout, unit)` | Chờ sau khi đã yêu cầu shutdown, trả `true` nếu executor kết thúc trong hạn |
| `shutdownNow()` | Cố gắng ngắt tác vụ đang chạy, trả về những tác vụ chưa bắt đầu; **không bảo đảm** mọi tác vụ dừng |
| `close()` (Java 19+) | Yêu cầu shutdown theo thứ tự và chờ executor kết thúc |

Với mã quản lý executor sống lâu, quy trình phổ biến là `shutdown()` → chờ có hạn → `shutdownNow()` nếu quá hạn → giữ lại trạng thái interrupt khi người gọi bị ngắt. Tránh tạo executor mới cho mỗi yêu cầu nếu không có lý do rõ ràng; phải xác định thành phần nào sở hữu và đóng executor.

## 4. Chọn cách thực thi theo loại công việc

| Nhu cầu | Lựa chọn hợp lý | Giới hạn cần cân nhắc |
| --- | --- | --- |
| Tính toán CPU, số tác vụ nhiều nhưng độ song song cần kiểm soát | Pool platform threads có kích thước xấp xỉ năng lực CPU, đo tải để điều chỉnh | Tăng thread quá mức gây tranh CPU và chuyển ngữ cảnh |
| Công việc dùng thread nền lâu dài, cần hàng chờ và chính sách quá tải | `ThreadPoolExecutor` với queue **có giới hạn** và `RejectedExecutionHandler` rõ ràng | Phải quyết định khi queue đầy: từ chối, chờ hoặc giảm tốc đầu vào |
| Nhiều tác vụ chờ mạng/cơ sở dữ liệu trên JDK 21+ | `Executors.newVirtualThreadPerTaskExecutor()` | Virtual threads giúp giảm chi phí thread khi chờ, **không** tăng giới hạn kết nối hay throughput của dịch vụ ngoài |
| Lặp công việc theo lịch tương đối | `ScheduledExecutorService` | Cần xử lý lỗi tác vụ định kỳ, dừng lịch và chênh lệch thời gian |
| Cần ghép nhiều bước phụ thuộc, biến đổi kết quả | `CompletableFuture` (Java 8+) hoặc cách điều phối phù hợp | Chọn executor rõ ràng cho bước tốn CPU/chặn; tránh chờ vòng giữa các tác vụ |

**Cảnh báo quan trọng về factory:** `Executors.newFixedThreadPool(n)` giới hạn số worker, nhưng dùng **hàng chờ không giới hạn**. Trong tải kéo dài, công việc chờ có thể tăng mạnh và tiêu tốn bộ nhớ. `newCachedThreadPool()` có thể tạo số thread rất lớn khi tăng tải. Vì vậy, không xem một factory method là lời giải mặc định cho hệ thống có lưu lượng không kiểm soát.

Khi cần **giới hạn đồng thời lẫn số tác vụ chờ**, có thể tạo pool có queue hữu hạn:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.AbortPolicy()
);

// Khi 4 worker bận và 100 chỗ đợi đã đầy,
// lời gọi execute/submit mới có thể ném RejectedExecutionException.
// Thành phần sở hữu executor phải shutdown/close nó khi kết thúc.
```

Đây là **cấu hình minh họa**, không phải các con số tối ưu cố định. Cần đo độ dài queue, thời gian chờ, tỷ lệ từ chối, thời gian thực thi và khả năng chịu tải của phụ thuộc bên ngoài. `CallerRunsPolicy` có thể làm chậm bên gửi bằng cách cho nó thực thi task khi quá tải, nhưng phải xem liệu việc chặn thread gọi có phù hợp với ứng dụng không; sau khi executor shutdown, chính sách này không xử lý task mới.

### Tác vụ định kỳ: fixed rate và fixed delay

`ScheduledExecutorService` hỗ trợ `schedule(...)`, `scheduleAtFixedRate(...)` và `scheduleWithFixedDelay(...)`:

- **Fixed rate:** cố gắng bám theo các thời điểm cách nhau một chu kỳ; nếu lần chạy trước mất lâu hơn chu kỳ thì lần sau có thể trễ. Các lần chạy của **cùng một tác vụ định kỳ** không chồng lấn nhau trong `ScheduledThreadPoolExecutor`.
- **Fixed delay:** đợi một khoảng cố định **sau khi lần chạy trước kết thúc** rồi mới chạy tiếp.
- Tác vụ định kỳ ném ngoại lệ không được xử lý có thể khiến các lượt chạy kế tiếp bị dừng. Cần log, xử lý lỗi, lưu `ScheduledFuture` để hủy và đóng scheduler đúng lúc.

Các API này lập lịch theo **độ trễ tương đối**, không phải công cụ cron theo múi giờ và lịch kinh doanh.

## 5. Chia sẻ dữ liệu: concurrent collections và hàng đợi

### `ConcurrentHashMap` và thao tác nguyên tử

`ConcurrentHashMap` cho nhiều thread đọc/cập nhật map đồng thời mà không phải khóa toàn bộ map từ phía ứng dụng. Tuy nhiên, một chuỗi `get()` → tính toán → `put()` **không tự trở thành một giao dịch nguyên tử** chỉ vì từng lệnh an toàn.

Ví dụ đếm số sự kiện theo loại, dùng phương thức `merge` (Java 8+):

```java
ConcurrentHashMap<String, Integer> counts = new ConcurrentHashMap<>();
counts.merge("SUCCESS", 1, Integer::sum); // Cập nhật theo key một cách nguyên tử
```

Nếu nhiều luồng tranh chấp cùng một bộ đếm, có thể dùng `LongAdder` (Java 8+):

```java
ConcurrentHashMap<String, LongAdder> counts = new ConcurrentHashMap<>();
counts.computeIfAbsent("SUCCESS", key -> new LongAdder()).increment();
long approximateNow = counts.get("SUCCESS").sum();
```

`sum()` có thể quan sát kết quả trong khi các thread khác vẫn cập nhật, nên **không phải snapshot nguyên tử**. Hàm truyền vào `compute*`/`merge` nên ngắn, không tự cập nhật đệ quy cùng map, tránh I/O hoặc tác vụ chặn dài. `ConcurrentHashMap` không cho key/value `null`; việc duyệt map trong lúc cập nhật không mặc nhiên cho ảnh chụp nhất quán tại một thời điểm.

### `BlockingQueue` và backpressure

`BlockingQueue` giúp tách producer khỏi consumer. `put()` chờ khi queue đầy, `take()` chờ khi queue rỗng. Đặt dung lượng hữu hạn giúp phát hiện và quản trị tải đến nhanh hơn khả năng xử lý.

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(200);

// Trong producer; 'event' là dữ liệu cần đưa vào:
boolean accepted = queue.offer(event, 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Áp dụng chính sách rõ ràng: báo quá tải, retry có giới hạn, v.v.
}

// Trong consumer, ở luồng thực thi khác:
String nextEvent = queue.take(); // Chờ tới khi có phần tử
```

Đây là **hai đoạn trong hai vai trò khác nhau**, không phải chương trình độc lập có thể copy chạy ngay. Cần thêm cơ chế dừng consumer (ví dụ cờ trạng thái kèm ngắt, hoặc tín hiệu kết thúc được thiết kế cẩn thận) và quy định điều gì xảy ra với phần tử chưa xử lý khi shutdown.

Lựa chọn khác: `ConcurrentLinkedQueue` hỗ trợ hàng đợi không chặn, phù hợp khi đã có cơ chế điều phối riêng; `CopyOnWriteArrayList` hữu ích khi **đọc rất thường xuyên, ghi rất hiếm** vì mỗi lần ghi cần sao chép cấu trúc lưu trữ. Không nên xem mọi collection concurrent là thay thế cho mọi bài toán truy cập chung.

## 6. Đồng bộ: lock, atomic và các bộ phối hợp

### Khi nào dùng `synchronized`, `Lock`, `Atomic*`?

| Bài toán | Công cụ thích hợp | Lưu ý |
| --- | --- | --- |
| Bảo vệ một bất biến gồm **nhiều trường/nhiều bước** | `synchronized` hoặc `ReentrantLock` | Tất cả đường đọc/ghi liên quan phải tuân cùng quy tắc khóa |
| Cần `tryLock`, chờ khóa có hạn, hoặc nhiều điều kiện chờ | `ReentrantLock`, `Condition` | Luôn `unlock()` trong `finally` sau khi đã khóa thành công |
| Thao tác nguyên tử trên **một biến** | `AtomicInteger`, `AtomicLong`, `AtomicReference` | Không tự bảo đảm bất biến giữa nhiều biến độc lập |
| Đếm sự kiện với mức tranh chấp cao | `LongAdder` (Java 8+) | Giá trị đọc trong khi cập nhật không phải snapshot giao dịch |
| Nhiều truy cập đọc, ít cập nhật, có đo hiệu quả thực tế | `ReadWriteLock` | Phức tạp hơn và không phải lúc nào nhanh hơn một lock đơn giản |

Ví dụ khóa đúng vòng đời:

```java
private final ReentrantLock lock = new ReentrantLock();
private int balance;

void deposit(int amount) {
    lock.lock();
    try {
        balance += amount;
    } finally {
        lock.unlock();
    }
}
```

Đây là một **đoạn thành viên lớp**, minh họa cách bảo vệ trạng thái; mã thực tế cần kiểm tra tính hợp lệ của `amount` và bảo vệ mọi thao tác khác trên `balance` bằng cùng quy tắc. Với vùng găng đơn giản, `synchronized` vẫn là lựa chọn dễ đọc và đúng đắn.

### Synchronizers giải quyết các vấn đề khác nhau

- **`CountDownLatch(n)`**: một hoặc nhiều thread chờ `n` sự kiện `countDown()`; thích hợp chờ nhóm tác vụ khởi động hoặc hoàn thành. Latch là **dùng một lần**, không reset.
- **`Semaphore(k)`**: quản lý `k` permits; thường dùng giới hạn số lời gọi đồng thời tới một API hay số kết nối được sử dụng. Phải `release()` đúng số permits đã lấy thành công, thường trong `finally`.
- **`CyclicBarrier(n)`**: `n` bên cùng đợi tại một mốc, sau đó có thể sử dụng barrier cho vòng tiếp theo. Phù hợp bài toán chia giai đoạn có số bên tham gia ổn định.
- **`Condition`**: điều kiện chờ gắn với một `Lock`; khi kiểm tra điều kiện trạng thái, dùng vòng `while` để kiểm tra lại sau khi được đánh thức.

Đừng dùng một công cụ chỉ vì nó “an toàn luồng”. Ví dụ `Semaphore` giới hạn số thao tác đang chạy, nhưng **không giới hạn số yêu cầu đã xếp hàng ở nơi khác**. Muốn khống chế bộ nhớ, còn phải giới hạn đầu vào hoặc hàng chờ.

## 7. Java Memory Model: tính đúng đắn không chỉ là có khóa

Các thread có thể quan sát các lần ghi bộ nhớ ở thời điểm khác nhau nếu không có quan hệ đồng bộ phù hợp. JMM xác định điều kiện để một thao tác ghi được bảo đảm nhìn thấy ở thread khác bằng quan hệ **happens-before**. Đây là quan hệ về thứ tự và khả năng nhìn thấy dữ liệu, **không** có nghĩa hai hành động nhất thiết chạy liên tiếp theo thời gian thực.

Các bảo đảm quan trọng còn nguyên giá trị:

1. Một lần **mở khóa** monitor (`synchronized`) happens-before lần **khóa lại sau đó** của cùng monitor; `Lock.unlock()` và `Lock.lock()` tương ứng cũng có bảo đảm đồng bộ.
2. Ghi vào một biến **`volatile`** happens-before lần đọc `volatile` tiếp theo của chính biến đó; `volatile` cho visibility/ordering phù hợp nhưng **không** biến `count++` thành thao tác nguyên tử.
3. Các hành động trước khi **gửi task** vào `Executor`/`ExecutorService` happens-before việc task bắt đầu thực thi; các hành động trong task happens-before phần xử lý **sau khi `Future.get()` lấy được kết quả**.
4. Hành động trước khi producer **đưa phần tử vào concurrent collection** happens-before hành động sau khi consumer truy cập/lấy phần tử tương ứng.
5. Các cặp phương thức như `Semaphore.release()` → `acquire()` và `CountDownLatch.countDown()` → `await()` tạo bảo đảm bộ nhớ theo hợp đồng API.

Hãy so sánh hai đoạn sau:

```java
// Sai khi nhiều thread cùng chạy mà không có bảo vệ phù hợp:
volatile int count;
void increment() { count++; } // đọc + cộng + ghi là nhiều bước

// Đúng cho một bộ đếm đơn lẻ:
AtomicInteger safeCount = new AtomicInteger();
void incrementSafely() { safeCount.incrementAndGet(); }
```

Không thể khai báo `volatile` cho biến cục bộ; ví dụ trên là **các field/method trong một lớp**. Từ khóa `volatile` thích hợp với một số cờ trạng thái hoặc tham chiếu cần công bố an toàn; để quản lý trạng thái gồm nhiều field cần giao thức đồng bộ nhất quán hoặc thiết kế dữ liệu bất biến.

## 8. Kết nối nền tảng Java 5 với cách lập trình Java hiện đại

| Nền tảng | Cách tận dụng trong Java hiện đại |
| --- | --- |
| `ExecutorService` + `Future` (Java 5) | Vẫn là giao diện cốt lõi cho thực thi, hủy, timeout và vòng đời; trong JDK 19+ có thể dùng `try-with-resources` |
| Concurrent collections và synchronizers (Java 5) | Vẫn thiết yếu để tạo pipeline, điều tiết tải, chia sẻ dữ liệu và phối hợp |
| `Atomic*` (Java 5) | Vẫn phù hợp với các cập nhật đơn biến; `LongAdder` (Java 8) mở rộng lựa chọn cho bộ đếm nhiều tranh chấp |
| `CompletableFuture` (Java 8) | Dùng khi cần ghép chuỗi bước, fan-out/fan-in, xử lý lỗi và biến đổi kết quả theo pipeline |
| Virtual threads (Java 21) | Dùng mô hình *thread-per-task* chi phí thấp cho tác vụ chủ yếu chờ I/O; vẫn cần timeout và giới hạn các dịch vụ/tài nguyên bên ngoài |

**Ví dụ quyết định thiết kế:** Dịch vụ cần truy vấn 500 hồ sơ từ API đối tác. Trên Java 21+, mỗi yêu cầu I/O có thể chạy trên virtual thread do `newVirtualThreadPerTaskExecutor()` tạo; thêm `Semaphore(20)` để giới hạn tối đa 20 lần gọi API đang diễn ra và đặt timeout ở client HTTP. Nếu tốc độ đầu vào không giới hạn, vẫn phải hạn chế **số công việc chờ**. Với tác vụ tính toán nặng CPU, pool có mức song song phù hợp tài nguyên thường là lựa chọn khởi đầu tốt hơn. Trong cả hai trường hợp, cần xử lý lỗi từng tác vụ và giải phóng tài nguyên khi dừng.

## 9. Những lỗi thiết kế cần nhận diện sớm

1. **Đồng nhất thread-safe với logic an toàn:** `ConcurrentHashMap` không làm nguyên tử một chuỗi thao tác đọc–sửa–ghi; dùng `merge`, `compute`, khóa hoặc thiết kế khác đúng theo bất biến.
2. **Không giới hạn hàng chờ hoặc số yêu cầu:** pool cố định không ngăn queue tăng vô hạn. Thiết kế backpressure và cách từ chối công việc trước khi hết bộ nhớ.
3. **Chờ `Future.get()` không có chiến lược timeout:** một phụ thuộc bị treo có thể giữ thread đang gọi vô hạn.
4. **Bỏ qua interrupt:** tác vụ chặn cần xử lý `InterruptedException`; nếu quyết định dừng xử lý ở tầng hiện tại, nên khôi phục cờ ngắt với `Thread.currentThread().interrupt()` khi không ném tiếp ngoại lệ.
5. **Nghĩ `cancel(true)` hoặc `shutdownNow()` là lệnh cưỡng bức dừng:** cả hai thường chỉ yêu cầu ngắt, nên tác vụ phải hợp tác.
6. **Task tự chờ task khác trên cùng pool đã bão hòa:** có thể dẫn tới starvation/deadlock khi không còn worker trống để chạy phần đang được chờ.
7. **Quên đóng executor hoặc scheduler:** tài nguyên và tác vụ nền có thể tiếp tục tồn tại ngoài vòng đời dự định.
8. **Đọc `sum()` hay duyệt concurrent map như ảnh chụp giao dịch:** trong lúc cập nhật, những quan sát đó có thể không phản ánh một mốc thời gian duy nhất.
9. **Dùng virtual threads thay cho giới hạn tải:** rẻ hơn khi chờ I/O không có nghĩa cơ sở dữ liệu, API ngoài hoặc bộ nhớ là vô hạn.

## 10. Checklist áp dụng vào một tính năng thực tế

Trước khi triển khai một chức năng chạy đồng thời, tự trả lời:

- Task **CPU-bound hay I/O-bound**? Điều gì thực sự đang giới hạn throughput?
- Ai **sở hữu executor** và chịu trách nhiệm đóng nó? Chuyện gì xảy ra khi ứng dụng dừng?
- Có **giới hạn** số task đang chạy, số task chờ, số kết nối và kích thước payload không?
- Thành phần gọi đợi kết quả bằng cách nào? **Timeout, cancellation, lỗi và retry** có được quy định không?
- Dữ liệu nào được chia sẻ? Dùng **immutable data, concurrent collection, atomic hay lock** để giữ bất biến nào?
- Có cách đo **queue length, latency, failures, rejections, active tasks** để biết khi hệ thống quá tải không?

### Câu hỏi tự kiểm tra

1. Vì sao `Executors.newFixedThreadPool(8)` vẫn có thể gây áp lực bộ nhớ khi tải đến liên tục?
2. `Future.get(200, MILLISECONDS)` và `future.cancel(true)` giải quyết hai vấn đề khác nhau như thế nào?
3. Tại sao `volatile int requests; requests++;` không phải bộ đếm thread-safe?
4. Khi nào cần `CountDownLatch`, khi nào cần `Semaphore`?
5. Với hàng nghìn cuộc gọi HTTP trên Java 21+, lợi ích của virtual threads là gì, và vẫn phải giới hạn tài nguyên nào?

## Tài liệu chuẩn để tra cứu

- [Javadoc `java.util.concurrent` — tổng quan và Memory Consistency Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Javadoc `ExecutorService` — vòng đời, `Future`, shutdown, `close()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Javadoc `Executors` — factory methods và virtual threads](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
- [Javadoc `ThreadPoolExecutor` — hàng chờ, từ chối và giới hạn tài nguyên](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Javadoc `ConcurrentHashMap` — các cập nhật nguyên tử](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Javadoc `ScheduledExecutorService` — lập lịch tác vụ](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)

**Ghi nhớ:** `java.util.concurrent` là bộ công cụ để thiết kế **công việc, phối hợp, quyền truy cập dữ liệu và giới hạn tài nguyên**. Nắm chắc các hợp đồng này từ Java 5 giúp sử dụng chính xác cả thread pool truyền thống lẫn các khả năng mới hơn của Java hiện đại.
