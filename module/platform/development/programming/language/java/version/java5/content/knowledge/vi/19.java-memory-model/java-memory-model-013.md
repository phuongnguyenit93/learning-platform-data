# Kiểm chứng giả định đồng thời thay cho dựa vào độ trễ hoặc thứ tự log

Trong chương trình Java đa luồng, một lần chạy “có vẻ đúng” không chứng minh chương trình đã đồng bộ đúng. Thread có thể chạy nhanh hoặc chậm tùy tải CPU, JIT, hệ điều hành và phần cứng; log có thể làm thay đổi lịch chạy; còn một bài test lặp lại hàng nghìn lần vẫn có thể không chạm tới interleaving gây lỗi.

Java Memory Model (JMM) cung cấp quy tắc chính thức để suy luận về visibility, ordering và data race. Vì vậy, khi kiểm chứng mã đồng thời, cần kiểm tra **hợp đồng đồng bộ và các kết quả được phép**, thay vì dùng `Thread.sleep`, timestamp hoặc thứ tự dòng log làm bằng chứng. Các công cụ như `CountDownLatch`, `CyclicBarrier`, `Future` và framework kiểm thử concurrency chuyên dụng giúp tạo phép thử có chủ đích; chúng cũng cần được dùng cẩn thận để không vô tình che lỗi đang muốn kiểm tra.

Bài học tập trung vào thực hành vẫn phù hợp với Java hiện đại: xây dựng test có điều phối rõ ràng, xác định assertion đúng, kiểm tra nhiều interleaving, phát hiện test harness tạo thêm happens-before và phân biệt kiểm thử thực nghiệm với chứng minh theo JMM.

## 1. Vì sao độ trễ không phải là cơ chế đồng bộ?

Một cách thường gặp để “đợi thread kia ghi xong” là:

```java
static int data;
static boolean ready;

static void writer() {
    data = 42;
    ready = true;
}

static void reader() throws InterruptedException {
    while (!ready) {
        Thread.sleep(1);
    }
    System.out.println(data);
}
```

Đoạn mã này có data race trên `ready`. `sleep(1)` chỉ yêu cầu thread tạm dừng; nó không tạo quan hệ synchronizes-with hay happens-before với thread ghi. Vòng lặp có thể chạy lâu, đọc giá trị cũ hoặc có hành vi khác với điều mà người viết dự đoán. Compiler/JIT cũng được phép tối ưu cách đọc biến thường theo quy tắc JMM, nên không được giả định vòng lặp sẽ luôn quan sát lần ghi.

Thay `1` bằng `100` hoặc `1000` mili giây chỉ đổi thời gian chờ, không sửa quan hệ bộ nhớ. Tương tự, thêm một khoảng sleep sau khi khởi chạy thread không làm cho dữ liệu chia sẻ trở nên an toàn.

### Kiểm chứng đúng bắt đầu từ hợp đồng

Trước khi viết test, trả lời ba câu hỏi:

1. **Điều gì phải được bảo đảm?** Ví dụ: sau khi một tác vụ hoàn tất, kết quả của nó phải nhìn thấy được; hai lần cập nhật cùng một bộ đếm không được mất.
2. **Cơ chế nào tạo bảo đảm?** Ví dụ: `volatile`, cùng monitor, `Lock`, atomic operation, `CountDownLatch`, `Future.get()` hoặc concurrent collection.
3. **Kết quả nào được phép và kết quả nào bị cấm?** Assertion phải mô tả hợp đồng, không dựa vào một lịch chạy được mong muốn.

Một test có thể kiểm tra hành vi quan sát được của API. Nó không thể thay thế việc xác định rằng đường dữ liệu thực sự có quan hệ happens-before theo JMM.

## 2. Thứ tự log không phải thứ tự bộ nhớ

Giả sử hai thread ghi log:

```java
// Thread A
shared = 10;
logger.info("A wrote shared");

// Thread B
logger.info("B reads shared={}", shared);
```

Nếu log hiển thị dòng A trước dòng B, không thể tự động kết luận lần ghi `shared = 10` happens-before lần đọc `shared`. Log phản ánh thời điểm thông điệp được gửi hoặc được ghi ra sink theo cách triển khai logger, không nhất thiết phản ánh toàn bộ thứ tự truy cập bộ nhớ trong chương trình.

Ngoài ra, logging có thể **làm thay đổi chính lịch chạy cần quan sát**:

- Format thông điệp, lấy timestamp, khóa nội bộ và ghi I/O có thể làm thread chậm đi.
- Logger hoặc appender có thể dùng lock/queue để tuần tự hóa việc ghi log. Các thao tác đó có thể tạo thêm đồng bộ giữa những thread cùng đi qua logger.
- Khi bật log, một lỗi race có thể ít xuất hiện hơn; khi tắt log hoặc thay mức log, lỗi lại xuất hiện.
- Timestamp có độ phân giải và sai số riêng; hai sự kiện gần nhau có thể có timestamp bằng nhau hoặc được ghi ra theo thứ tự khác với lúc phát sinh.

Log hữu ích để chẩn đoán, nhưng **không phải bằng chứng của happens-before**. Hãy dùng nó để tìm manh mối, sau đó xác định quan hệ đồng bộ trong mã và kiểm chứng bằng assertion hoặc công cụ phù hợp.

## 3. Phân biệt ba loại test đồng thời

| Loại kiểm thử | Mục đích | Công cụ/cách làm | Giới hạn |
| --- | --- | --- | --- |
| **Kiểm thử giao thức có điều phối** | Xác nhận các bước nghiệp vụ và trạng thái được phối hợp đúng | `CountDownLatch`, `CyclicBarrier`, `Future`, queue | Harness có thể tự tạo HB và che lỗi nếu đặt latch sai vị trí |
| **Kiểm thử cạnh tranh/stress** | Chạy nhiều thread, nhiều vòng để tăng cơ hội gặp interleaving hiếm | Executor, vòng lặp, workload lặp lại, timeout | Không chứng minh mọi lịch chạy đều đúng; không tái hiện lỗi là chưa đủ |
| **Kiểm thử memory-model/litmus** | Kiểm tra các kết quả quan sát được của một mẫu nhỏ có nhiều cách xen kẽ | JCStress hoặc công cụ chuyên dụng | Cần hiểu trạng thái, outcome và cách công cụ điều phối; không thay thế thiết kế đúng |

Một test tốt thường kết hợp nhiều lớp: test đơn vị cho hợp đồng chức năng, test có điều phối cho giao thức, stress test cho độ bền và litmus test cho các giả định JMM quan trọng.

## 4. Dùng CountDownLatch để điều phối, không dùng sleep

`CountDownLatch` phù hợp khi test cần chờ một hoặc nhiều sự kiện xảy ra. Ví dụ, main thread chờ cả hai worker hoàn tất rồi mới kiểm tra số lần cập nhật:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

class LatchTest {
    public static void main(String[] args) throws InterruptedException {
        AtomicInteger completed = new AtomicInteger();
        CountDownLatch done = new CountDownLatch(2);

        Runnable task = () -> {
            try {
                completed.incrementAndGet();
            } finally {
                done.countDown();
            }
        };

        Thread first = new Thread(task, "worker-1");
        Thread second = new Thread(task, "worker-2");
        first.start();
        second.start();

        done.await();
        System.out.println(completed.get()); // 2
    }
}
```

`countDown()` giảm bộ đếm; `await()` chờ đến khi bộ đếm về 0. Hợp đồng memory consistency của `CountDownLatch` bảo đảm các hành động trước `countDown()` happens-before các hành động sau một `await()` tương ứng trả về thành công.

Trong ví dụ, latch không chỉ làm main thread “đợi đủ lâu”; nó cung cấp một điều kiện hoàn tất có thể kiểm tra. Tuy nhiên, vì `AtomicInteger` vốn đã bảo đảm cập nhật nguyên tử và `await` công bố các hành động trước `countDown`, ví dụ này kiểm tra **giao thức hoàn tất**, không phải kiểm tra xem một biến thường có visibility khi không có đồng bộ hay không.

### 4.1. Dùng timeout để test không treo

Test đồng thời nên có giới hạn thời gian để lỗi deadlock hoặc worker không hoàn tất không làm suite treo vô hạn:

```java
boolean finished = done.await(5, java.util.concurrent.TimeUnit.SECONDS);
if (!finished) {
    throw new AssertionError("Workers did not finish in time");
}
```

Timeout là **giới hạn cho test**, không phải cơ chế đồng bộ dữ liệu. Nếu timeout xảy ra, test biết giao thức không hoàn tất trong thời hạn; nó không chứng minh nguyên nhân là visibility, deadlock hay worker bị lỗi. Cần thu thập trạng thái task và exception để chẩn đoán.

### 4.2. Dùng start gate để tạo điểm bắt đầu gần nhau

```java
import java.util.concurrent.CountDownLatch;

CountDownLatch start = new CountDownLatch(1);
CountDownLatch done = new CountDownLatch(2);

Runnable worker = () -> {
    try {
        start.await();
        performOperation();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    } finally {
        done.countDown();
    }
};

Thread a = new Thread(worker);
Thread b = new Thread(worker);
a.start();
b.start();

start.countDown(); // Cho cả hai worker bắt đầu tiếp tục.
done.await();
```

Start gate giúp tránh việc worker thứ nhất chạy xong trước khi worker thứ hai được tạo. Nó không bảo đảm hai thao tác chạy đồng thời tuyệt đối, cũng không buộc scheduler tạo ra mọi interleaving có thể. Dùng nó để tăng cơ hội cạnh tranh tại một đoạn quan trọng, không dùng nó như một công cụ kiểm soát chính xác từng instruction.

## 5. Cẩn thận: test harness có thể vô tình sửa lỗi

Đây là điểm đặc biệt quan trọng khi kiểm tra JMM. Nếu mục tiêu là kiểm tra một cơ chế công bố dữ liệu, đừng thêm một latch đặt sau thao tác ghi và bắt reader đợi latch đó rồi kết luận cơ chế gốc an toàn.

Ví dụ:

```java
int data;
boolean ready;
CountDownLatch published = new CountDownLatch(1);

// Writer
data = 42;
ready = true;
published.countDown();

// Reader
published.await();
if (ready) {
    use(data);
}
```

Sau khi `await()` trả về, reader có quan hệ happens-before với các hành động trước `countDown()`. Do đó, test harness đã công bố `data` cho reader thông qua latch, bất kể `ready` là volatile hay biến thường. Test này **không còn kiểm tra được** liệu cặp `ready`/`data` tự tạo đúng quan hệ công bố hay chưa.

Đây không phải lỗi của `CountDownLatch`; latch làm đúng hợp đồng của nó. Lỗi nằm ở cách đặt synchronization trong test so với điều đang muốn kiểm chứng.

### Cách nghĩ đúng

- Nếu đang kiểm tra **giao thức có latch**, hãy kiểm tra latch và trạng thái sau khi latch hoàn tất.
- Nếu đang kiểm tra **volatile publication**, test cần quan sát quan hệ volatile của mã sản phẩm, tránh thêm một cạnh đồng bộ khác bao phủ chính dữ liệu đang đo.
- Nếu đang kiểm tra **data race/litmus outcome**, dùng framework chuyên dụng hoặc thiết kế test harness có phân tích rõ các cạnh HB mà harness tạo ra.
- Ghi rõ trong test comment đâu là đồng bộ của sản phẩm và đâu là đồng bộ chỉ phục vụ điều phối test.

Không có mẹo đơn giản nào biến một test đa luồng thông thường thành bằng chứng đầy đủ cho mọi thực thi JMM. Với câu hỏi về tính hợp lệ của một outcome, phải lập luận từ JMM và dùng công cụ kiểm thử chuyên biệt để bổ sung bằng chứng thực nghiệm.

## 6. Dùng Future để thu kết quả và truyền exception

`ExecutorService` và `Future` giúp chạy tác vụ, chờ kết quả và quan sát lỗi. Không cần tự viết biến cờ `done` chỉ để biết task đã hoàn tất:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class FutureTest {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Future<Integer> future = executor.submit(() -> {
                int subtotal = 20;
                return subtotal * 2;
            });

            int result = future.get();
            if (result != 40) {
                throw new AssertionError("Unexpected result: " + result);
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Memory consistency contract của executor bảo đảm hành động trước khi submit happens-before hành động trong task; hành động trong task happens-before hành động sau khi lấy kết quả qua `Future.get()`. `get()` cũng truyền lỗi của task ra caller dưới dạng `ExecutionException`.

Trong test thực tế:

- Dùng `get(timeout, unit)` để giới hạn thời gian chờ.
- Kiểm tra kết quả hoặc exception cụ thể thay vì chỉ chờ task “không còn chạy”.
- Luôn shutdown executor trong `finally` hoặc dùng lifecycle quản lý phù hợp.
- Nếu `get()` ném `InterruptedException`, khôi phục trạng thái interrupt khi tầng hiện tại không thể truyền exception lên: `Thread.currentThread().interrupt()`.

Ví dụ dùng timeout:

```java
Integer result = future.get(3, java.util.concurrent.TimeUnit.SECONDS);
```

`TimeoutException` cho biết kết quả chưa sẵn sàng trong khoảng thời gian quy định. Nó không tự động hủy task; nếu cần hủy, gọi `cancel(true)` và thiết kế task phản ứng đúng với interruption.

## 7. Kiểm chứng tính nguyên tử bằng kết quả cuối, không bằng log

Một ví dụ phổ biến là nhiều thread cùng tăng bộ đếm. Với `volatile int`, phép `count++` không atomic vì gồm đọc, cộng và ghi. Dùng `AtomicInteger` để đảm bảo mỗi lần tăng là một thao tác nguyên tử:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

class CounterStress {
    public static void main(String[] args) throws InterruptedException {
        int workers = 8;
        int incrementsPerWorker = 100_000;
        AtomicInteger count = new AtomicInteger();
        CountDownLatch done = new CountDownLatch(workers);

        for (int i = 0; i < workers; i++) {
            new Thread(() -> {
                try {
                    for (int j = 0; j < incrementsPerWorker; j++) {
                        count.incrementAndGet();
                    }
                } finally {
                    done.countDown();
                }
            }).start();
        }

        done.await();
        int expected = workers * incrementsPerWorker;
        int actual = count.get();
        if (actual != expected) {
            throw new AssertionError(
                    "expected=" + expected + ", actual=" + actual);
        }
    }
}
```

Assertion kiểm tra một bất biến rõ ràng: sau khi mọi worker hoàn tất, tổng số lần increment phải bằng `workers * incrementsPerWorker`. Latch bảo đảm các worker đã hoàn tất trước khi đọc kết quả; `AtomicInteger` bảo đảm mỗi phép increment không bị mất.

Nếu thay `AtomicInteger` bằng một trường `int` thường hoặc `volatile int`, test có thể thất bại và thường bộc lộ lost update khi tải đủ lớn. Nhưng test **có thể vẫn pass** ở một số lần chạy. Một lần pass không chứng minh phép tăng thường là an toàn; kết luận phải dựa vào việc `count++` không phải atomic operation theo JMM.

### Vì sao không log mỗi lần increment?

Ghi log trong vòng lặp hàng trăm nghìn lần:

- Làm test chậm đáng kể và có thể tuần tự hóa thread ở logger.
- Tạo lượng I/O lớn, khiến tải thử không còn giống workload thật.
- Làm khó đọc kết quả và tăng nguy cơ test timeout vì logging.

Nên thu thập kết quả cuối hoặc số liệu tổng hợp thread-local, rồi assert sau khi các worker hoàn tất.

## 8. Dùng CyclicBarrier để kiểm tra các pha cạnh tranh

`CyclicBarrier` cho phép một nhóm thread đợi nhau tại một điểm, sau đó cùng tiếp tục. Nó hữu ích khi test có nhiều vòng hoặc cần đồng bộ các worker trước pha tiếp theo.

```java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class BarrierTest {
    public static void main(String[] args) throws Exception {
        int parties = 2;
        CyclicBarrier barrier = new CyclicBarrier(parties);
        ExecutorService pool = Executors.newFixedThreadPool(parties);

        try {
            Future<?> first = pool.submit(() -> {
                prepareFirst();
                barrier.await();
                runFirstPhase();
                return null;
            });

            Future<?> second = pool.submit(() -> {
                prepareSecond();
                barrier.await();
                runSecondPhase();
                return null;
            });

            first.get();
            second.get();
        } finally {
            pool.shutdown();
        }
    }

    static void prepareFirst() { }
    static void prepareSecond() { }
    static void runFirstPhase() { }
    static void runSecondPhase() { }
}
```

Barrier hữu ích để đảm bảo cả hai worker đã đến điểm rendezvous trước khi tiếp tục. Nó không bảo đảm `runFirstPhase()` và `runSecondPhase()` thực sự chạy song song; scheduler vẫn có thể cho một worker chạy trước. Hợp đồng memory consistency của `CyclicBarrier` cũng tạo đồng bộ giữa hành động trước `await()` của các thread và hành động sau barrier tương ứng.

Vì barrier tạo HB, không dùng nó ở giữa đường ghi/đọc nếu mục tiêu là chứng minh đường dữ liệu đó không cần đồng bộ. Hãy dùng barrier để kiểm tra **pha phối hợp**, và tách riêng test litmus cho visibility nếu cần.

## 9. Kiểm tra publication và visibility theo đúng cơ chế

Khi một thread tạo đối tượng rồi chia sẻ tham chiếu cho thread khác, câu hỏi không chỉ là “reader có thấy object không?” mà còn là “reader có được bảo đảm thấy trạng thái khởi tạo nào?”.

### 9.1. Kiểm tra qua volatile reference

```java
final class Config {
    final int port;
    final String host;

    Config(int port, String host) {
        this.port = port;
        this.host = host;
    }
}

class ConfigPublication {
    private volatile Config current;

    void publish() {
        current = new Config(8080, "api.internal");
    }

    Config read() {
        return current;
    }
}
```

Một test có thể gọi `publish()` rồi dùng một cơ chế hoàn tất rõ ràng để đợi worker đọc kết quả; assertion kiểm tra `port` và `host`. Nhưng cần nhận thức rằng latch/Future dùng để báo hoàn tất cũng có memory consistency effect. Test đó xác nhận **đường API và dữ liệu được trả về**; việc volatile reference tạo publication guarantee vẫn phải được xác định từ JMM và hợp đồng volatile.

### 9.2. Không dùng test có latch để kết luận volatile là thừa

Nếu bỏ `volatile` khỏi `current` mà test vẫn pass vì reader chỉ chạy sau `done.await()`, đó không phải bằng chứng bỏ volatile an toàn. Latch có thể đã công bố đối tượng cho reader. Muốn thay đổi cơ chế đồng bộ trong sản phẩm, phải chứng minh có một cạnh HB khác bảo vệ mọi đường truy cập, không chỉ dựa vào kết quả test.

### 9.3. Kiểm tra bất biến thay vì một thứ tự cụ thể

Ví dụ, nếu API chỉ yêu cầu “mọi task được submit đều hoàn tất trước khi trả về”, test nên kiểm tra số task hoàn tất và kết quả cuối. Không yêu cầu log phải xuất hiện theo thứ tự A, B, C trừ khi thứ tự đó là một phần của hợp đồng.

Nếu thứ tự thật sự quan trọng, phải có một cơ chế xác định thứ tự (sequence number, lock, single-thread executor, ordered queue...) và test chính cơ chế đó.

## 10. Stress test và litmus test: dùng đúng kỳ vọng

### 10.1. Stress test

Stress test tăng số worker, số vòng lặp và độ đa dạng đầu vào để tăng cơ hội gặp interleaving hiếm. Một stress test nên:

- Dùng seed hoặc đầu vào có thể tái hiện nếu test có yếu tố ngẫu nhiên.
- Có giới hạn thời gian và giới hạn tài nguyên.
- Thu thập assertion/result, không phụ thuộc log từng thao tác.
- Ghi nhận JDK, cấu hình, số worker và workload khi báo lỗi.
- Có thể chạy lặp ở CI hoặc môi trường chuyên dụng, nhưng không coi số lần pass là chứng minh.

Stress test tốt giúp **tìm bug**, không thể chứng minh một outcome không bao giờ xảy ra.

### 10.2. Litmus test cho Java Memory Model

Một litmus test là chương trình nhỏ được thiết kế để quan sát các outcome của một mẫu truy cập bộ nhớ. Ví dụ store buffering:

```java
// Shared, ban đầu x = 0, y = 0

// Thread 1
x = 1;
r1 = y;

// Thread 2
y = 1;
r2 = x;
```

Với biến thường không đồng bộ, outcome `r1 == 0 && r2 == 0` là một trong những kết quả cần hiểu theo JMM. Thay đổi biến thành `volatile` làm thay đổi các ràng buộc ordering và tập outcome được phép. Một lần chạy không thấy outcome nào không đủ để kết luận outcome đó bị cấm.

Đối với mẫu memory model, công cụ chuyên dụng như **JCStress** (dự án kiểm thử concurrency của OpenJDK) phù hợp hơn một vòng lặp tự viết. JCStress cho phép mô tả actor, trạng thái và các outcome được phép/bị cấm rồi chạy nhiều lần trên JVM/môi trường khác nhau. Đây là công cụ bổ trợ, không phải API Java SE và cần được thêm vào build/test theo hướng dẫn phiên bản đang dùng.

### 10.3. Mô tả outcome trước khi chạy

Trước khi viết litmus test, lập bảng:

| Outcome | Ý nghĩa | Đánh giá |
| --- | --- | --- |
| `r1 == 1 && r2 == 1` | Cả hai thread đều thấy lần ghi của thread kia | Có thể xảy ra |
| `r1 == 0 && r2 == 1` | Thread 1 chưa thấy y, thread 2 thấy x | Có thể xảy ra |
| `r1 == 1 && r2 == 0` | Thread 1 thấy y, thread 2 chưa thấy x | Có thể xảy ra |
| `r1 == 0 && r2 == 0` | Mỗi thread đọc giá trị khởi tạo của biến kia | Được phép với hai biến thường không đồng bộ; bị cấm nếu cả `x` và `y` là `volatile` |

Khi cả `x` và `y` là `volatile`, các volatile access phải tuân thủ synchronization order toàn cục nhất quán với program order của từng thread. Với store buffering, thứ tự đó không thể đồng thời thỏa mãn cả hai lần đọc đều thấy `0`, nên outcome `r1 == 0 && r2 == 0` bị cấm. Khi chỉ dùng biến thường không đồng bộ, JMM cho phép outcome này do data race và các phép tái sắp xếp hợp lệ. Outcome được phép/bị cấm phải được xác định theo mô hình bộ nhớ, không suy từ số lần test.

## 11. Những điều test đồng thời không thể tự chứng minh

| Quan sát trong test | Không đủ để kết luận | Cần thêm |
| --- | --- | --- |
| Test chạy 10.000 lần đều pass | Không có race hoặc stale read | Phân tích HB, atomicity và các outcome theo JMM |
| Log writer xuất hiện trước log reader | Writer happens-before reader | Xác định đồng bộ thực tế giữa thao tác ghi/đọc |
| Thread reader thấy giá trị mới trên máy local | Mọi CPU/JVM đều phải thấy tương tự | Dựa vào JMM và cơ chế publication |
| Thêm `sleep(100)` thì lỗi biến mất | Đã sửa data race | Thay bằng đồng bộ đúng; sleep không tạo HB |
| Dùng latch rồi bỏ volatile, test vẫn pass | Volatile không cần thiết | Xem latch có tạo cạnh HB bao phủ dữ liệu không |
| Không có `ConcurrentModificationException` | Collection thread-safe | Kiểm tra hợp đồng thread safety của implementation |
| Một test không timeout | Không có deadlock trong mọi lịch chạy | Phân tích lock ordering, timeout và stress test |
| Kết quả cuối đúng trong một lượt | Mọi interleaving đều bảo toàn invariant | Kiểm tra nguyên tử, khóa và outcome bị cấm |

## 12. Checklist xây dựng test đồng thời đáng tin cậy

1. Viết rõ **invariant**: ví dụ số lần cập nhật không bị mất, kết quả chỉ được đọc sau khi công bố, hoặc một task chỉ được nhận một lần.
2. Ghi lại **các biến chia sẻ** và thread nào đọc/ghi chúng.
3. Vẽ các cạnh HB dự kiến: program order, volatile, monitor, lock, latch, barrier, queue, submit/get, start/join.
4. Phân biệt đồng bộ thuộc **mã sản phẩm** với đồng bộ thuộc **test harness**.
5. Dùng latch/barrier để điều phối pha; không dùng sleep làm tín hiệu hoàn tất.
6. Đặt timeout để test không treo, nhưng xử lý timeout như một kết quả thất bại riêng.
7. Assert invariant và outcome của chương trình; không khẳng định một thứ tự log nếu thứ tự đó không thuộc hợp đồng.
8. Thu exception từ worker qua `Future.get()` hoặc một cơ chế truyền lỗi rõ ràng.
9. Chạy stress test để tăng cơ hội gặp lỗi hiếm; dùng JCStress cho các giả định JMM nhỏ, nhạy với ordering.
10. Khi test pass, vẫn kiểm tra logic JMM. Test là bằng chứng thực nghiệm cho những lịch đã chạy, không phải chứng minh cho mọi lịch.

## 13. Bài tập thực hành

### Bài 1 — Vì sao sleep không sửa được visibility?

Một thread ghi `result = 42`, sau đó ghi `done = true`; thread khác lặp `while (!done) Thread.sleep(5)` rồi đọc `result`. Cả hai biến đều là biến thường.

**Đáp án:** sleep không tạo synchronizes-with. `done` có data race và không có bảo đảm reader quan sát được lần ghi; cần dùng volatile, monitor hoặc primitive đồng bộ thích hợp.

### Bài 2 — Latch có làm test mất ý nghĩa không?

Writer ghi `payload = 7`, gọi `ready.countDown()`. Reader gọi `ready.await()` rồi đọc `payload`. Sau đó nhóm phát triển xóa volatile khỏi `payload` và kết luận không cần volatile vì test vẫn pass.

**Đáp án:** kết luận không hợp lệ. Hành động trước `countDown()` happens-before hành động sau `await()` trả về; latch đã công bố `payload`. Test xác nhận giao thức latch, không chứng minh một đường đọc khác không có latch là an toàn.

### Bài 3 — Chọn công cụ điều phối

Một test có hai worker cần cùng hoàn thành bước chuẩn bị rồi mới bắt đầu pha đo. Sau pha đo, main thread cần đợi cả hai kết thúc và lấy exception.

**Đáp án:** dùng `CyclicBarrier` cho điểm rendezvous; dùng `Future`/`Future.get()` để chờ task và nhận exception; đặt timeout cho barrier và get để tránh test treo. Không cần sleep để căn thời gian.

### Bài 4 — Assertion nào đúng?

Một test chạy nhiều worker tăng `AtomicInteger` đúng N lần mỗi worker. Assertion nào phù hợp hơn: (A) log của worker 1 luôn xuất hiện trước worker 2; (B) sau khi tất cả worker hoàn tất, giá trị bằng tổng số lần increment?

**Đáp án:** (B), vì nó kiểm tra invariant của bộ đếm. (A) chỉ hợp lệ nếu thứ tự log là một phần hợp đồng được thiết kế và bảo vệ bằng cơ chế ordering rõ ràng.

### Bài 5 — Stress test có chứng minh không có data race?

Một test chạy một tỷ vòng mà không thấy stale read. Có thể kết luận chương trình không có data race không?

**Đáp án:** không. Stress test chỉ cho biết chưa quan sát thấy lỗi trong những lần chạy đó. Phải phân tích quan hệ HB, atomicity và các outcome JMM; dùng litmus test/JCStress để bổ sung kiểm chứng thực nghiệm khi cần.

## Ghi nhớ

- Độ trễ, sleep, timestamp và thứ tự log **không tạo ra hoặc chứng minh** quan hệ happens-before.
- Dùng `CountDownLatch`, `CyclicBarrier`, `Future` và concurrent API theo đúng hợp đồng để điều phối và thu kết quả.
- Test harness có thể tự tạo HB và vô tình che lỗi của cơ chế đang muốn kiểm tra; luôn phân tích đồng bộ do test thêm vào.
- Assert invariant và outcome của chương trình, không khẳng định một thứ tự log nếu thứ tự đó không thuộc hợp đồng.
- Stress test giúp tìm lỗi hiếm; litmus test/JCStress phù hợp để khảo sát các outcome nhạy với JMM. Không có lần chạy nào thay thế lập luận theo JMM.
- Một test pass không chứng minh mọi interleaving đều an toàn. Kết luận cuối cùng phải dựa trên cơ chế đồng bộ, quan hệ HB và hợp đồng của API.
