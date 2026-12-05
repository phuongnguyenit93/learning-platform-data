# Quan hệ bộ nhớ khi bắt đầu và chờ kết thúc luồng

## 1. Vấn đề: truyền dữ liệu vào luồng và nhận kết quả từ luồng

Một chương trình Java thường tạo một luồng để xử lý công việc nền. Luồng gọi tạo tác vụ cần **công bố dữ liệu đầu vào** cho worker; sau khi worker hoàn tất, luồng gọi cần **đọc kết quả** mà không gặp lỗi do bộ nhớ đệm hoặc sắp xếp lại thao tác.

Ví dụ:

```java
final class Calculation extends Thread {
    int result;

    @Override
    public void run() {
        result = 21 * 2;
    }
}

public class JoinVisibilityDemo {
    public static void main(String[] args) throws InterruptedException {
        Calculation worker = new Calculation();

        worker.start();
        worker.join();

        System.out.println(worker.result); // 42
    }
}
```

Trong ví dụ, `result` không cần khai báo `volatile` hoặc đọc qua `synchronized`, vì có hai quan hệ bộ nhớ được Java Memory Model bảo đảm:

- Các thao tác trong luồng gọi **trước khi gọi `start()`** xảy ra trước các thao tác trong luồng mới được bắt đầu.
- Các thao tác của worker **trước khi luồng kết thúc** xảy ra trước khi luồng khác **trở về thành công từ `join()`** trên worker đó.

Hai bảo đảm này là phần quan trọng của mô hình bộ nhớ Java (JMM), có từ Java 5 và vẫn còn hiệu lực trong Java hiện đại. Chúng cho phép truyền trạng thái ban đầu và thu nhận kết quả sau khi worker hoàn tất mà không phải dựa vào giả định về tốc độ CPU hay lịch chạy thread.

## 2. Happens-before: quy tắc nền tảng của JMM

**Happens-before** (xảy ra trước) là quan hệ thứ tự giữa các hành động trong mô hình bộ nhớ Java. Nếu hành động A happens-before hành động B, các hiệu ứng bộ nhớ của A được bảo đảm nhìn thấy theo thứ tự tại B.

Quan hệ này không đơn giản có nghĩa “A xảy ra sớm hơn trên đồng hồ”. JMM định nghĩa nó bằng các quy tắc như:

1. **Program order:** trong một luồng, các hành động được sắp theo thứ tự chương trình.
2. **Synchronizes-with:** một số hành động đồng bộ tạo quan hệ giữa các luồng, ví dụ ghi/đọc cùng biến volatile, unlock/lock cùng monitor, bắt đầu thread và phát hiện thread kết thúc.
3. **Transitivity:** nếu A happens-before B và B happens-before C thì A happens-before C.

Sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Hành động A"] -->|"program order / synchronizes-with"| B["Hành động B"]
    B -->|"happens-before"| C["Hành động C"]
    A -. "tính bắc cầu" .-> C
```

JMM giúp xác định những gì một luồng được phép quan sát khi nhiều luồng truy cập cùng dữ liệu. Khi có quan hệ happens-before từ thao tác ghi tới thao tác đọc, luồng đọc có bảo đảm về khả năng nhìn thấy thao tác ghi đó.

**Không có happens-before không có nghĩa chắc chắn đọc sai**, nhưng chương trình không được quyền dựa vào việc tình cờ chạy đúng trên một máy, một JVM hay một lần kiểm thử. Nếu hai luồng truy cập cùng biến có ít nhất một thao tác ghi và không có quan hệ thứ tự phù hợp, chương trình có thể có data race.

## 3. Quan hệ bộ nhớ do Thread.start() tạo ra

Theo JMM, **một lời gọi `Thread.start()` happens-before mọi hành động trong thread được bắt đầu**.

Điều này tạo ra một điểm công bố dữ liệu rất hữu ích: luồng tạo có thể khởi tạo đối tượng và thiết lập các trường trước `start()`; worker có thể đọc các giá trị đó khi chạy.

```java
final class JobConfig {
    int batchSize;
    String destination;

    JobConfig(int batchSize, String destination) {
        this.batchSize = batchSize;
        this.destination = destination;
    }
}

public class StartPublicationDemo {
    public static void main(String[] args) {
        final JobConfig config =
                new JobConfig(500, "archive");

        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(config.batchSize);
                System.out.println(config.destination);
            }
        });

        worker.start();
    }
}
```

Luồng main tạo và thiết lập `config` trước khi gọi `worker.start()`. Theo program order, các thao tác khởi tạo đó đứng trước lời gọi start; theo quan hệ start, chúng happens-before các thao tác trong worker. Vì thế worker có thể nhìn thấy `batchSize = 500` và `destination = "archive"` mà không cần đánh dấu các trường này là volatile chỉ để truyền trạng thái ban đầu.

### 3.1. Chuỗi quan hệ

```mermaid
sequenceDiagram
    participant M as Luồng main
    participant W as Worker

    M->>M: config.batchSize = 500
    M->>M: config.destination = "archive"
    M->>W: worker.start()
    Note over M,W: start() happens-before mọi hành động trong worker
    W->>W: đọc batchSize và destination
```

Cần phân biệt:

- Dữ liệu được ghi **trước** lời gọi `start()` được công bố cho worker.
- Một thao tác ghi trong main **sau** `start()` không tự động được công bố cho worker bằng chính quan hệ start đó.
- `start()` không bảo đảm worker chạy ngay trước khi main tiếp tục; nó chỉ tạo thread và thiết lập quan hệ bộ nhớ theo JMM.

## 4. Khởi tạo đầy đủ rồi mới start: tránh this escape

Một lỗi thiết kế là khởi động thread từ constructor khi đối tượng chưa được khởi tạo xong. Khi đó worker có thể bắt đầu đọc một số trường trước khi constructor hoàn tất việc thiết lập chúng.

Ví dụ không nên dùng:

```java
class UnsafeService {
    int port;

    UnsafeService() {
        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(port);
            }
        });

        worker.start();       // this đã thoát ra ngoài
        port = 8080;          // ghi sau start, không được cạnh start công bố
    }
}
```

Ở đây thread được bắt đầu trước khi `port` được gán. Việc gán sau `start()` không nằm trong chuỗi happens-before từ main sang worker. Worker có thể đọc giá trị mặc định `0`.

Cách rõ ràng hơn là khởi tạo đầy đủ trước khi tạo và bắt đầu worker:

```java
class SafeService {
    private final int port;

    SafeService(int port) {
        this.port = port;
    }

    void startWorker() {
        final SafeService service = this;

        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(service.port);
            }
        });

        worker.start();
    }
}
```

Constructor hoàn tất trước khi bên gọi gọi `startWorker()`; các thao tác khởi tạo đối tượng vì thế nằm trước `start()` theo program order của luồng gọi. Cách tổ chức này tránh công bố `this` khi trạng thái đối tượng còn dang dở.

**Quy tắc thực tế:** tạo object, gán đủ trạng thái cần thiết, sau đó mới chuyển tham chiếu cho worker và gọi `start()`.

## 5. start() khác run(): gọi run() không tạo thread mới

`Thread` có phương thức `run()`, nhưng gọi trực tiếp `run()` không khởi động luồng mới. Nó chỉ là lời gọi phương thức thông thường trên luồng hiện tại.

```java
Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
});

worker.run();   // Chạy trên luồng đang gọi, thường là main.
worker.start(); // Khởi động một luồng mới.
```

| Cách gọi | Điều xảy ra | Quan hệ start của JMM |
|---|---|---|
| `worker.run()` | Thân phương thức chạy trực tiếp trên luồng gọi | Không có; không có thread mới được bắt đầu |
| `worker.start()` | JVM bắt đầu một thread mới để thực thi `run()` | Có; lời gọi start happens-before các hành động trong thread mới |

Nếu gọi `run()` trước `start()`, phần thân đã chạy đồng bộ trên luồng gọi; việc này không thay thế quan hệ công bố dữ liệu do `start()` tạo ra. Một đối tượng `Thread` chỉ được start một lần; gọi `start()` lần nữa sau khi đã bắt đầu sẽ ném `IllegalThreadStateException`.

## 6. Quan hệ bộ nhớ do join() tạo ra

`Thread.join()` cho phép một thread chờ thread khác kết thúc. Khi một luồng **trở về bình thường từ `join()`** trên một thread đã kết thúc, mọi hành động của thread được chờ happens-before các hành động tiếp theo trong luồng chờ.

Đây là cơ chế thu nhận kết quả sau khi worker hoàn tất:

```java
final class ReportWorker extends Thread {
    int total;

    @Override
    public void run() {
        total = 100 + 200 + 300;
    }
}

public class JoinResultDemo {
    public static void main(String[] args) throws InterruptedException {
        ReportWorker worker = new ReportWorker();

        worker.start();
        worker.join();

        // Đọc sau khi join trở về bình thường.
        System.out.println(worker.total); // 600
    }
}
```

`total` không cần `volatile` trong ví dụ này vì main chỉ đọc sau khi worker đã kết thúc và main đã join thành công. Quan hệ happens-before bảo đảm thao tác ghi `total` của worker được nhìn thấy tại thao tác đọc sau join.

### 6.1. Chuỗi happens-before khi nhận kết quả

```mermaid
sequenceDiagram
    participant W as Worker
    participant M as Luồng main

    W->>W: total = 600
    W->>W: Hoàn tất run() và kết thúc
    M->>W: worker.join()
    W-->>M: join() trở về bình thường
    Note over W,M: Các hành động trong worker happens-before các hành động sau join
    M->>M: đọc worker.total
```

`join()` không cần phải được gọi ngay sau `start()`. Worker có thể kết thúc trước khi luồng main gọi join; nếu thread đã kết thúc, join trở về ngay, và quan hệ bộ nhớ vẫn áp dụng.

## 7. Kết hợp start và join thành một chuỗi truyền dữ liệu hai chiều

Hai cạnh happens-before tạo thành một mô hình dễ hiểu:

1. Main khởi tạo input.
2. Main gọi `start()`.
3. Worker đọc input, xử lý và ghi output.
4. Worker kết thúc.
5. Main gọi `join()` và chờ trở về.
6. Main đọc output.

```text
Luồng main                           Worker
-----------                          ----------------------
input = 21
start()  --------------------------> đọc input
                                     output = input * 2
join()    <------------------------- kết thúc
đọc output

Quan hệ:
- Ghi input trước start
  happens-before đọc input trong worker.
- Ghi output trong worker
  happens-before đọc output sau join.
```

Ví dụ hoàn chỉnh:

```java
final class CalculationTask implements Runnable {
    final int input;
    int output;

    CalculationTask(int input) {
        this.input = input;
    }

    @Override
    public void run() {
        output = input * 2;
    }
}

public class StartJoinChain {
    public static void main(String[] args) throws InterruptedException {
        final CalculationTask task = new CalculationTask(21);
        Thread worker = new Thread(task);

        worker.start();
        worker.join();

        System.out.println(task.output); // 42
    }
}
```

Chuỗi này là ví dụ trực tiếp của **safe publication đầu vào** và **visibility kết quả đầu ra**. Nó không cần biến kết quả là volatile khi chỉ đọc sau khi join thành công.

## 8. Tính bắc cầu: nối nhiều cạnh happens-before

Happens-before có tính bắc cầu. Nếu:

- A happens-before B.
- B happens-before C.

thì A happens-before C.

Trong ví dụ start/join:

- Ghi input trước `start()` happens-before worker đọc input.
- Worker ghi output trước khi kết thúc happens-before main trở về từ `join()`.
- Các thao tác trong main sau join nằm sau các thao tác trước join theo program order.

Do đó main có thể quan sát kết quả mà worker đã ghi. Tương tự, nếu main sau khi join lại công bố kết quả cho một thread thứ ba bằng `start()` hoặc một cơ chế đồng bộ khác, quan hệ có thể tiếp tục được nối qua các cạnh mới.

Không nên hiểu tính bắc cầu như một cơ chế toàn cục khiến **mọi thread trong JVM** tự động nhìn thấy mọi dữ liệu. Nó chỉ áp dụng theo các cạnh happens-before thực sự được tạo ra.

## 9. join() không đồng nghĩa với timeout join()

Có các dạng:

```java
worker.join();
worker.join(1000);
worker.join(1000, 500000);
```

- `join()` chờ vô thời hạn cho đến khi worker kết thúc.
- `join(millis)` chờ tối đa số mili giây đã chỉ định.
- `join(millis, nanos)` bổ sung độ chính xác thời gian chờ bằng nano giây trong giới hạn API.

**Một lời gọi `join(timeout)` trở về bình thường không nhất thiết có nghĩa worker đã kết thúc.** Nó có thể trở về vì hết thời gian chờ.

```java
class TimedWorker extends Thread {
    int result;
    boolean completed;

    @Override
    public void run() {
        try {
            Thread.sleep(2000);
            result = 42;
            completed = true;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}

TimedWorker worker = new TimedWorker();
worker.start();
worker.join(1000);

if (worker.isAlive()) {
    System.out.println("Worker vẫn đang chạy hoặc chưa kết thúc");
} else {
    // Thread đã kết thúc; kiểm tra tác vụ có hoàn tất thành công không.
    if (worker.completed) {
        System.out.println("Kết quả: " + worker.result);
    } else {
        System.out.println("Worker kết thúc mà không tạo kết quả");
    }
}
```

Nếu `isAlive()` trả `true` sau timeout, chưa có bảo đảm hoàn tất của worker và không nên đọc kết quả như thể tác vụ đã xong. Nếu thread đã được start và một thread khác phát hiện nó kết thúc (ví dụ `isAlive()` trả `false`), JMM có quy tắc đồng bộ cho hành động phát hiện kết thúc đó.

`join(0)` có nghĩa chờ vô thời hạn giống `join()`, không phải timeout bằng 0 mili giây.

## 10. InterruptedException: bị ngắt khi đang chờ join

`join()` có thể ném `InterruptedException` nếu **luồng đang gọi join** bị interrupt trong khi chờ. Khi exception được ném, luồng chờ chưa chắc đã đợi worker kết thúc.

```java
try {
    worker.join();
    System.out.println(worker.result); // Chỉ chạy nếu join trở về bình thường.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Không được mặc định worker đã kết thúc tại đây.
}
```

Một số quy tắc:

- `InterruptedException` báo rằng thao tác chờ đã bị ngắt.
- Khi exception được ném, trạng thái interrupt của luồng gọi thường đã được xóa; nếu không xử lý tiếp và muốn giữ tín hiệu ngắt, gọi lại `Thread.currentThread().interrupt()`.
- Nếu phương thức có thể khai báo exception, có thể truyền `InterruptedException` lên caller để caller quyết định chính sách.
- Không đọc kết quả như kết quả cuối cùng nếu việc chờ đã bị ngắt và worker còn chạy.
- Nếu cần đợi đến khi hoàn tất bất kể bị ngắt, phải thiết kế vòng chờ và ghi nhận interrupt để khôi phục trạng thái sau; không nuốt interrupt âm thầm.

Mẫu truyền exception lên trên:

```java
static int awaitResult(CalculationTask task, Thread worker)
        throws InterruptedException {
    worker.join();
    return task.output;
}
```

Mẫu này đơn giản và rõ: chỉ trả kết quả sau khi join trở về bình thường.

## 11. isAlive() và việc phát hiện thread đã kết thúc

`isAlive()` trả `true` khi thread đã được start và chưa kết thúc; trả `false` nếu thread chưa được start hoặc đã kết thúc. Vì vậy, chỉ riêng giá trị `false` **không phân biệt** một thread chưa từng chạy với một thread đã hoàn tất.

```java
Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        // Xử lý công việc.
    }
});

System.out.println(worker.isAlive()); // false: chưa start

worker.start();
worker.join();

System.out.println(worker.isAlive()); // false: đã kết thúc
```

Trong JMM, thread có thể xác định một thread khác đã kết thúc bằng cách gọi `join()` hoặc gọi `isAlive()` và nhận `false` (sau khi thread kia đã được start). Hành động cuối cùng của thread kết thúc đồng bộ với hành động phát hiện kết thúc đó.

Đối với code cần kết quả, `join()` thường rõ ràng hơn vì nó vừa chờ vừa xác lập điểm tiếp tục. `isAlive()` chỉ là phép kiểm tra trạng thái; gọi `isAlive()` một lần khi còn `true` không chờ và không bảo đảm kết quả cuối cùng.

## 12. start và join không cung cấp mutual exclusion

Đây là giới hạn rất quan trọng: hai cạnh start/join bảo đảm **visibility và ordering tại các ranh giới tương ứng**, nhưng không khóa dữ liệu trong toàn bộ thời gian hai thread cùng chạy.

Ví dụ:

```java
class SharedCounter {
    int value;
}

SharedCounter counter = new SharedCounter();

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        counter.value++;
    }
});

worker.start();

// Main cũng thay đổi cùng biến trong khi worker có thể đang chạy.
counter.value++;

worker.join();
System.out.println(counter.value);
```

Hai phép tăng `counter.value++` là thao tác đọc-sửa-ghi, không nguyên tử. Main và worker có thể xen kẽ khiến một lần tăng bị mất. `join()` chỉ bảo đảm main chờ worker kết thúc và nhìn thấy các hành động của worker sau khi join trở về; nó không sửa lỗi race condition đã xảy ra trong thời gian chạy đồng thời.

Khi cần nhiều thread cùng cập nhật trạng thái, dùng cơ chế thích hợp:

- `synchronized` hoặc `Lock` để bảo vệ vùng tới hạn.
- `AtomicInteger`, `AtomicLong` hoặc lớp atomic phù hợp cho thao tác nguyên tử trên biến.
- `volatile` cho trường hợp cần visibility/order của một biến đơn, nhưng không làm các phép đọc-sửa-ghi như `count++` trở thành nguyên tử.
- Cấu trúc dữ liệu concurrent khi cần phối hợp nhiều thao tác.

## 13. Ghi sau start không được công bố ngược về worker

Quan hệ start chỉ bảo đảm các hành động trước lời gọi start của luồng tạo xảy ra trước các hành động trong worker. Nó **không** tạo cạnh ngược cho những thao tác mà luồng tạo thực hiện sau start.

Ví dụ:

```java
class SharedConfig {
    int port;
}

SharedConfig config = new SharedConfig();

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        System.out.println(config.port);
    }
});

worker.start();
config.port = 8080; // Ghi sau start; không được cạnh start công bố.
```

Worker có thể đọc giá trị mặc định hoặc giá trị mới tùy lịch thực thi và các quan hệ đồng bộ khác. Đây là data race nếu không có cơ chế phối hợp.

### 13.1. Dùng CountDownLatch để công bố dữ liệu sau start

`CountDownLatch` (có từ Java 5) cung cấp quan hệ bộ nhớ: các hành động trước `countDown()` happen-before các hành động sau khi một thread khác trở về thành công từ `await()` tương ứng.

```java
import java.util.concurrent.CountDownLatch;

class SharedConfig {
    int port;
}

final SharedConfig config = new SharedConfig();
final CountDownLatch ready = new CountDownLatch(1);

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        try {
            ready.await();
            System.out.println(config.port);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});

worker.start();

config.port = 8080;
ready.countDown(); // Công bố các thao tác ghi trước đó.
```

Worker chờ `await()`; sau khi main ghi cấu hình rồi gọi `countDown()`, worker được phép tiếp tục và nhìn thấy giá trị đã công bố. Cơ chế latch vừa tạo điểm đồng bộ vừa thể hiện rõ ý định “chỉ xử lý sau khi cấu hình sẵn sàng”.

## 14. Worker kết thúc do exception: join không truyền exception về caller

Nếu `run()` ném unchecked exception, thread sẽ kết thúc; `join()` vẫn có thể trở về bình thường sau khi thread đó kết thúc. Nhưng `join()` **không ném lại exception của worker** cho luồng gọi.

Nếu cần truyền kết quả lỗi, hãy lưu lỗi trong một kênh chia sẻ có đồng bộ hoặc dùng API task trả kết quả như `Future`.

Ví dụ với holder đơn giản, chỉ đọc sau join:

```java
class Worker extends Thread {
    int result;
    RuntimeException failure;

    @Override
    public void run() {
        try {
            result = 10 / 2;
        } catch (RuntimeException ex) {
            failure = ex;
        }
    }
}

Worker worker = new Worker();
worker.start();
worker.join();

if (worker.failure != null) {
    throw worker.failure;
}

System.out.println(worker.result); // 5
```

Vì main đọc `failure` và `result` sau khi join thành công, các thao tác ghi trong worker được công bố cho main. Trong hệ thống thực tế, nên đóng gói kết quả và lỗi thành một kiểu rõ ràng, tránh chia sẻ nhiều trường mutable không có quy tắc.

Nếu worker không bắt exception mà để thread kết thúc bất thường, có thể dùng `UncaughtExceptionHandler` để ghi log/quan sát lỗi; nhưng handler cũng không tự biến exception thành kết quả trả về của `join()`.

## 15. ExecutorService và Future: cùng nguyên tắc, API tác vụ ở mức cao hơn

`Thread.start()` và `join()` vẫn là API hợp lệ. Tuy nhiên, ứng dụng hiện đại thường quản lý tác vụ qua `ExecutorService` và lấy kết quả bằng `Future` để tránh tự tạo và quản lý vòng đời từng thread.

Java 5 đã đưa vào `ExecutorService`, `Callable` và `Future`. API có bảo đảm memory consistency:

- Các hành động trong luồng gọi trước khi submit một `Runnable`/`Callable` vào `ExecutorService` happens-before các hành động của task.
- Các hành động trong task happens-before hành động lấy kết quả qua `Future.get()`.

Ví dụ:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureVisibilityDemo {
    public static void main(String[] args)
            throws Exception {
        final int input = 21;

        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<Integer> future = executor.submit(
                    new Callable<Integer>() {
                        @Override
                        public Integer call() {
                            return input * 2;
                        }
                    });

            int result = future.get();
            System.out.println(result); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

`Future.get()` chờ kết quả nếu task chưa hoàn tất, và có thể báo lỗi qua `ExecutionException` nếu task thất bại. Nó vừa là điểm nhận kết quả vừa là điểm đồng bộ bộ nhớ được API công bố.

Nếu chỉ cần chạy một task và lấy kết quả, `ExecutorService`/`Future` thường dễ quản lý hơn tự tạo thread. Nếu cần học trực tiếp quan hệ vòng đời thread hoặc xây dựng thành phần quản lý thread chuyên biệt, `start/join` vẫn là nền tảng cần hiểu.

## 16. So sánh start/join với các cơ chế đồng bộ khác

| Cơ chế | Điểm tạo quan hệ bộ nhớ | Phù hợp khi |
|---|---|---|
| `Thread.start()` | Hành động trước start của thread tạo happens-before hành động trong thread mới | Công bố trạng thái khởi tạo cho worker |
| `Thread.join()` | Hành động trong thread kết thúc happens-before luồng khác trở về từ join thành công | Đọc kết quả sau khi worker hoàn tất |
| `volatile` | Ghi volatile happens-before lần đọc volatile tương ứng sau đó theo thứ tự đồng bộ | Trạng thái đơn cần visibility giữa các thread |
| `synchronized` | Unlock monitor happens-before lock tiếp theo trên cùng monitor | Bảo vệ vùng tới hạn và invariant nhiều trường |
| `Lock` | Các thao tác unlock/lock tương ứng tạo bảo đảm đồng bộ theo hợp đồng | Cần lock có tính năng bổ sung như tryLock hoặc interruptible lock |
| `CountDownLatch` | Hành động trước countDown happens-before hành động sau await thành công | Một thread báo hiệu dữ liệu/công việc sẵn sàng |
| `Future.get()` | Task actions happens-before thao tác lấy kết quả thành công | Nhận kết quả task được submit |

Các cơ chế này **không thay thế lẫn nhau hoàn toàn**. Start/join phù hợp với vòng đời của một thread; volatile phù hợp với giao tiếp qua biến; lock bảo vệ vùng tới hạn; latch và Future phối hợp tác vụ theo một giao thức.

## 17. Các lỗi thường gặp khi dùng start và join

| Lỗi/nhầm lẫn | Vì sao sai | Cách sửa |
|---|---|---|
| Gọi `run()` rồi nghĩ đã có thread mới | `run()` chỉ là lời gọi phương thức trên luồng hiện tại | Gọi `start()` |
| Ghi cấu hình sau `start()` và mong worker luôn thấy | Ghi sau start không nằm trong cạnh công bố start | Ghi trước start hoặc dùng latch/volatile/lock |
| Đọc kết quả ngay sau `start()` | Worker có thể chưa chạy hoặc chưa ghi xong | Chờ `join()` hoặc `Future.get()` |
| Dùng `join(timeout)` rồi mặc định worker đã xong | Timeout có thể hết trước khi worker kết thúc | Kiểm tra `isAlive()` sau timeout |
| Bị `InterruptedException` nhưng vẫn đọc kết quả | Luồng chờ có thể rời join trước khi worker kết thúc | Truyền exception, hoặc chờ lại theo chính sách rõ ràng |
| Nghĩ `join()` khóa dữ liệu trong lúc worker chạy | Join chỉ chờ và tạo cạnh visibility sau hoàn tất | Dùng lock/atomic cho cập nhật đồng thời |
| Nghĩ exception trong worker được ném lại bởi join | Join không truyền exception của thread đích | Dùng Future hoặc kênh báo lỗi riêng |
| Dùng một đối tượng Thread để start nhiều lần | Thread instance chỉ được start một lần | Tạo Thread mới hoặc submit task cho executor |
| Chỉ nhìn `isAlive() == false` và cho rằng task đã chạy xong | Thread chưa start cũng trả false | Biết rõ trạng thái lifecycle; dùng join sau start khi cần chờ |

## 18. Quy trình thiết kế an toàn cho tác vụ một lần

Khi dùng trực tiếp `Thread`, có thể kiểm tra theo quy trình:

1. **Tạo dữ liệu đầu vào:** hoàn tất các trường cần worker đọc.
2. **Tạo task:** truyền tham chiếu tới trạng thái đã khởi tạo; tránh để `this` thoát ra khi constructor còn chạy.
3. **Start:** gọi `start()` đúng một lần. Các hành động trước start được công bố cho worker.
4. **Không truy cập mutable state tùy tiện:** nếu main tiếp tục sửa cùng object khi worker đang chạy, thiết lập một giao thức đồng bộ riêng.
5. **Chờ hoàn tất:** gọi `join()` nếu cần đợi thread cụ thể kết thúc.
6. **Xử lý interrupt:** không giả định worker đã kết thúc nếu join bị ngắt.
7. **Đọc kết quả và lỗi:** chỉ đọc kết quả cuối cùng sau join thành công; kiểm tra trạng thái lỗi nếu worker có thể thất bại.
8. **Chọn abstraction phù hợp:** nếu cần quản lý nhiều task, hủy, timeout hoặc lấy kết quả/exception, cân nhắc `ExecutorService` và `Future`.

Quy trình này giúp tách bạch ba vấn đề: **công bố đầu vào, phối hợp trong khi chạy và thu nhận đầu ra**.

## 19. Bài tập vận dụng

### Bài A — Kiểm chứng visibility từ start

Tạo lớp `Config` có trường `int port` không volatile. Trong main, tạo object và gán `port = 8080`, sau đó truyền object cho worker bằng `start()`. Worker đọc và in `port`.

Giải thích tại sao thao tác ghi trước start được nhìn thấy trong worker theo JMM. Thử chuyển phép gán sang sau `start()` và giải thích vì sao không còn cùng bảo đảm.

### Bài B — Đọc kết quả sau join

Tạo worker ghi ba trường `count`, `status` và `message` trong `run()`. Main start worker, join, sau đó đọc cả ba trường. Giải thích vì sao các trường không cần volatile nếu không có truy cập cạnh tranh khác và main chỉ đọc sau join thành công.

### Bài C — Timeout và interrupt

1. Tạo worker ngủ vài giây rồi ghi kết quả.
2. Main gọi `join(100)`.
3. Kiểm tra `isAlive()` và giải thích vì sao có thể vẫn là `true`.
4. Thử interrupt main khi đang join; xử lý `InterruptedException` và giải thích vì sao không được giả định worker đã kết thúc.

### Bài D — Chứng minh run khác start

Ghi tên thread từ bên trong `run()`. Gọi trực tiếp `run()` rồi gọi `start()` trên một Thread mới. So sánh tên thread và thứ tự thực thi.

### Bài E — Tìm race condition

Cho hai thread cùng tăng một trường `int count`. Dù main join cả hai trước khi đọc, giải thích tại sao kết quả vẫn có thể thiếu lượt tăng. Sửa bằng `synchronized` hoặc `AtomicInteger` và nêu cơ chế bảo đảm.

### Bài F — So sánh với Future

Viết cùng tác vụ tính tổng bằng `ExecutorService.submit(Callable)`. Lấy kết quả qua `Future.get()`. So sánh cách quản lý thread, nhận exception và quan hệ memory consistency với `start/join`.

**Tiêu chí hoàn thành:** mô tả đúng hai cạnh happens-before, biết phân biệt dữ liệu ghi trước/sau start, chỉ đọc kết quả sau khi join hoàn tất, hiểu timeout/interrupt và không nhầm visibility với atomicity.

## 20. Ghi nhớ trọng tâm

- **`Thread.start()`:** các hành động trong luồng gọi trước lời gọi start happens-before mọi hành động trong thread được bắt đầu. Đây là điểm công bố trạng thái khởi tạo cho worker.
- **`Thread.join()`:** các hành động trong thread được chờ happens-before các hành động tiếp theo của luồng khác khi luồng đó trở về bình thường từ join sau khi thread đã kết thúc.
- **`join(timeout)`:** có thể trở về vì hết thời gian chờ; kiểm tra `isAlive()` trước khi xem công việc đã hoàn tất.
- **Interrupt:** nếu join bị ngắt, luồng gọi có thể chưa chờ đến lúc worker kết thúc; xử lý và truyền tín hiệu interrupt đúng cách.
- **`run()` khác `start()`:** gọi run trực tiếp không tạo thread mới và không tạo quan hệ start của JMM.
- **Visibility khác atomicity:** start/join không bảo vệ thao tác đọc-sửa-ghi trong lúc các thread đang chạy đồng thời.
- **Ghi sau start:** không tự động được công bố cho worker; cần volatile, lock, latch hoặc cơ chế đồng bộ phù hợp.
- **Exception của worker:** join không truyền exception về caller; dùng kênh báo lỗi riêng hoặc Future khi cần lấy kết quả và lỗi.
- **Java hiện đại:** start/join vẫn hợp lệ; với nhiều tác vụ, ExecutorService/Future thường cung cấp cách quản lý và nhận kết quả rõ ràng hơn.

### Tài liệu tham khảo chuẩn

- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
- [Java API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
