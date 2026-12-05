# Đặt tên luồng để theo dõi tác vụ và bộ thực thi

## 1. Vì sao cần đặt tên thread?

Khi ứng dụng chạy nhiều thread, log và thread dump thường có các tên chung chung như `Thread-0`, `pool-1-thread-1`. Những tên này cho biết có thread đang chạy nhưng khó chỉ ra nó thuộc thành phần nào hoặc đang phục vụ loại công việc nào.

Java cho phép đặt tên thread ngay khi tạo hoặc đổi tên thread đang chạy bằng `Thread.setName()`. Với `ExecutorService`, có thể cung cấp `ThreadFactory` riêng để đặt tên các worker thread do pool tạo ra. Đây là các API từ Java 5 và vẫn hữu ích trong Java hiện đại.

Tên thread là metadata phục vụ quan sát và chẩn đoán. Tên tốt giúp người vận hành nhanh chóng nhận ra worker thuộc pool nào, thread nào đang chờ hoặc đang xử lý loại tác vụ nào. Tên thread không thay thế ID định danh, cơ chế đồng bộ, trace ID hay thông tin bảo mật.

Sau bài học, bạn có thể:

- Đặt tên thread bằng constructor hoặc `setName()`.
- Tạo `ThreadFactory` có quy tắc tên ổn định cho executor.
- Phân biệt tên worker thread với tên tác vụ đang chạy trên worker.
- Tạm đổi tên trong lúc thực thi một task và khôi phục tên trong `finally`.
- Chọn thông tin có ích cho log và thread dump mà không để lộ dữ liệu nhạy cảm.
- Áp dụng quy tắc đặt tên cho cả platform thread và virtual thread.

## 2. Đặt tên thread khi tạo

`Thread` có constructor nhận tên:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
}, "report-worker-1");

worker.start();
```

Tên được truyền vào constructor sẽ xuất hiện qua `getName()`. Có thể đọc tên thread hiện tại bằng:

```java
String currentName = Thread.currentThread().getName();
```

Đặt tên ngay lúc tạo thường là lựa chọn rõ ràng cho thread tự quản lý. Đối với thread do executor tạo, nên đặt tên tại `ThreadFactory` để mọi worker trong pool tuân theo cùng quy tắc.

### 2.1. Đổi tên thread đang chạy

Một thread có thể đổi tên chính nó hoặc một thread khác khi có tham chiếu tới thread đó:

```java
Thread.currentThread().setName("report-worker-1");
```

`setName()` đổi tên thread; tên mới có thể được nhìn thấy trong log và công cụ quan sát thread sau thời điểm đổi tên. Khi đổi tên một thread pool worker để phản ánh task hiện tại, cần khôi phục tên ban đầu trước khi worker nhận task tiếp theo.

Không nên dùng tên thread như một biến trạng thái nghiệp vụ. Code không nên kiểm tra `getName()` để quyết định quyền truy cập, loại người dùng hay luồng xử lý bảo mật.

## 3. Tạo ThreadFactory đặt tên worker cho ExecutorService

`ThreadFactory` là abstraction chuẩn để tạo thread. Executor gọi `newThread(Runnable)` khi cần tạo worker; factory quyết định cách tạo thread, tên, daemon policy và các thuộc tính khởi tạo phù hợp.

Ví dụ factory đặt tên theo thành phần và số thứ tự:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedThreadFactory implements ThreadFactory {
    private final String prefix;
    private final AtomicInteger sequence = new AtomicInteger(1);

    public NamedThreadFactory(String prefix) {
        if (prefix == null || prefix.length() == 0) {
            throw new IllegalArgumentException("prefix must not be empty");
        }
        this.prefix = prefix;
    }

    public Thread newThread(Runnable task) {
        String threadName = prefix + "-" + sequence.getAndIncrement();
        Thread thread = new Thread(task, threadName);
        thread.setDaemon(false);
        return thread;
    }
}
```

Sử dụng factory với fixed thread pool:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class NamedPoolDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(
                3, new NamedThreadFactory("billing-worker"));

        for (int i = 1; i <= 5; i++) {
            final int taskId = i;
            pool.execute(new Runnable() {
                public void run() {
                    System.out.println(
                            "Task " + taskId + " on "
                            + Thread.currentThread().getName());
                }
            });
        }

        pool.shutdown();
    }
}
```

Worker được tạo bởi factory sẽ có các tên như:

```text
billing-worker-1
billing-worker-2
billing-worker-3
```

Executor có thể tái sử dụng cùng worker cho nhiều task. Vì vậy, `billing-worker-1` có thể lần lượt xử lý task 1, task 4 hoặc task khác tùy lịch thực thi. Tên này nhận diện worker, không nhận diện task.

### 3.1. Vì sao dùng AtomicInteger cho số thứ tự?

Executor có thể yêu cầu factory tạo nhiều thread từ các luồng khác nhau. `AtomicInteger.getAndIncrement()` cấp số thứ tự duy nhất trong các lần gọi đồng thời của cùng factory.

Không dùng phép tăng `int` thông thường nếu nhiều lời gọi `newThread()` có thể xảy ra đồng thời:

```java
// Không an toàn khi nhiều thread cùng gọi:
int sequence = nextSequence++;
```

Phép đọc, tăng và ghi biến `int` riêng lẻ không tạo thành một thao tác nguyên tử. Dùng `AtomicInteger` giúp tránh cấp trùng số do race condition.

### 3.2. Đặt tên theo thành phần và vai trò

Một tên dễ đọc thường có cấu trúc ngắn, ổn định:

```text
<component>-<role>-<sequence>
```

Ví dụ:

| Prefix | Ý nghĩa |
| --- | --- |
| `http-client-worker` | Worker xử lý tác vụ client HTTP |
| `billing-worker` | Worker của bộ thực thi tính phí |
| `report-scheduler` | Thread của bộ lập lịch báo cáo |
| `cache-refresh` | Thread phục vụ làm mới cache |
| `event-consumer` | Worker nhận và xử lý event |

Nếu ứng dụng có nhiều instance hoặc nhiều pool cùng prefix, thêm tên service hoặc tên pool để tránh các tên giống nhau trong cùng một process. Không cần đưa toàn bộ cấu hình vào tên; mục tiêu là giúp người đọc nhận ra nguồn gốc thread trong vài giây.

## 4. Tên worker khác tên task

Đây là điểm cần phân biệt khi chẩn đoán executor:

- **Worker name** gắn với thread lâu dài do pool tạo. Nó thường không đổi trong suốt vòng đời worker.
- **Task name** mô tả công việc logic đang được worker thực thi. Một worker có thể xử lý hàng trăm task khác nhau.

`ThreadFactory` chỉ biết `Runnable` được dùng để tạo worker. Nó không được gọi lại cho từng task đã submit vào executor. Vì vậy, đặt tên worker bằng ThreadFactory không tự động làm tên thread thay đổi theo task.

Nếu log cần cho biết task nào đang chạy, có thể ghi task ID trong log context hoặc bọc task bằng một `Runnable`/`Callable` có khả năng tạm đổi tên worker trong thời gian thực thi.

## 5. Tạm đổi tên theo task và khôi phục sau khi chạy

Một wrapper `Runnable` có thể lưu tên worker ban đầu, thêm nhãn task trong lúc chạy và khôi phục trong `finally`:

```java
public final class NamedTask implements Runnable {
    private final String taskLabel;
    private final Runnable delegate;

    public NamedTask(String taskLabel, Runnable delegate) {
        if (taskLabel == null || delegate == null) {
            throw new NullPointerException();
        }
        this.taskLabel = taskLabel;
        this.delegate = delegate;
    }

    public void run() {
        Thread current = Thread.currentThread();
        String originalName = current.getName();

        current.setName(originalName + "/" + taskLabel);
        try {
            delegate.run();
        } finally {
            current.setName(originalName);
        }
    }
}
```

Sử dụng:

```java
pool.execute(new NamedTask("invoice-4821", new Runnable() {
    public void run() {
        generateInvoice();
    }
}));
```

Trong lúc task chạy, thread dump có thể hiển thị tên dạng `billing-worker-1/invoice-4821`. Khi task hoàn tất hoặc ném exception, `finally` khôi phục tên `billing-worker-1` trước khi worker nhận task tiếp theo.

Không giữ tên task cũ trên worker sau khi task kết thúc. Nếu quên khôi phục, task kế tiếp có thể bị ghi nhận nhầm dưới tên task trước, làm sai lệch chẩn đoán.

### 5.1. Wrapper cho Callable

Nếu task trả kết quả qua `Callable<V>`, có thể áp dụng cùng nguyên tắc:

```java
import java.util.concurrent.Callable;

public final class NamedCallable<V> implements Callable<V> {
    private final String taskLabel;
    private final Callable<V> delegate;

    public NamedCallable(String taskLabel, Callable<V> delegate) {
        if (taskLabel == null || delegate == null) {
            throw new NullPointerException();
        }
        this.taskLabel = taskLabel;
        this.delegate = delegate;
    }

    public V call() throws Exception {
        Thread current = Thread.currentThread();
        String originalName = current.getName();
        current.setName(originalName + "/" + taskLabel);
        try {
            return delegate.call();
        } finally {
            current.setName(originalName);
        }
    }
}
```

Gửi task qua `submit()`:

```java
Future<String> result = pool.submit(
        new NamedCallable<String>("customer-lookup-73",
                new Callable<String>() {
                    public String call() {
                        return lookupCustomer();
                    }
                }));
```

Tên task nên là nhãn ngắn, ổn định và không chứa payload nhạy cảm. Nếu task ID là mã định danh nội bộ, chỉ đưa vào tên khi chính sách log và vận hành cho phép.

## 6. ThreadFactory không phải nơi đặt tên từng task

Một lỗi thiết kế thường gặp là cố lấy task name từ `Runnable` trong `ThreadFactory`:

```java
public Thread newThread(Runnable task) {
    return new Thread(task, task.toString());
}
```

Cách này không đặt tên task đã submit vào pool. `Runnable` được truyền cho factory là công việc worker mà executor dùng để khởi chạy thread; trong thread pool, worker thường là một vòng lặp lấy và thực thi nhiều task.

Tên của `Runnable.toString()` cũng không phải hợp đồng định danh ổn định. Nó có thể chứa địa chỉ object, nội dung không hữu ích hoặc dữ liệu không mong muốn. Hãy đặt worker name trong factory và truyền task label rõ ràng qua wrapper hoặc logging context.

## 7. Kết hợp tên thread với log và thread dump

Tên thread có giá trị khi xuất hiện ở nơi vận hành thực sự quan sát:

- Log nên ghi thread name cùng timestamp, mức log và logger.
- Thread dump cho thấy tên, trạng thái và stack trace của thread.
- Công cụ giám sát có thể nhóm thread theo prefix để nhận diện pool.
- Khi nhiều worker cùng chờ lock, tên giúp xác định chúng thuộc thành phần nào.

Ví dụ log:

```text
2026-12-05 10:15:12.401 INFO [billing-worker-2] InvoiceService - started
2026-12-05 10:15:12.428 INFO [billing-worker-2/invoice-4821] InvoiceService - generated
```

Thread name nên được dùng cùng stack trace và thông tin task/trace trong log. Chỉ nhìn tên thread không đủ để kết luận thread đang deadlock, bị starvation hay chỉ đang chờ bình thường.

### 7.1. Quan sát bằng thread dump

Trên JDK hiện đại, có thể lấy thread dump của một process Java bằng công cụ JDK:

```text
jcmd <pid> Thread.print
```

Tên thread xuất hiện trong phần tiêu đề từng thread, đi cùng trạng thái và stack trace. Khi tìm pool bị nghẽn, lọc theo prefix như `billing-worker` có thể giúp tập trung vào đúng nhóm worker.

Khi đọc thread dump, cần kết hợp:

1. Tên thread và pool/role.
2. Trạng thái thread.
3. Stack trace hiện tại.
4. Thread đang chờ monitor, lock, condition hay I/O.
5. Số lượng thread cùng có stack trace tương tự.

Tên rõ ràng giúp định hướng điều tra, còn nguyên nhân phải được xác nhận bằng trạng thái và stack trace.

## 8. Quy tắc đặt tên an toàn và hữu ích

- Dùng prefix thể hiện service, component hoặc pool.
- Dùng vai trò như `worker`, `scheduler`, `consumer` hoặc `io`.
- Thêm số thứ tự để phân biệt worker trong cùng pool.
- Giữ tên ngắn, dễ tìm kiếm và nhất quán giữa môi trường.
- Dùng task label ngắn khi cần xem task đang chạy.
- Khôi phục worker name trong `finally` sau khi task kết thúc.
- Không đưa password, token, session ID, email, số điện thoại hoặc payload nghiệp vụ nhạy cảm vào tên.
- Không dùng tên thread làm khóa, quyền truy cập hay định danh duy nhất của một request.
- Không giả định thứ tự số thread thể hiện thứ tự task được thực thi.

Tên thread có thể được ghi vào log, dump và hệ thống giám sát, vì vậy nên coi chúng là dữ liệu vận hành có thể được chia sẻ.

## 9. Virtual thread trong Java hiện đại

Từ Java 21, ứng dụng có thể dùng virtual thread cho mô hình thread-per-task. API `Thread.Builder` cho phép đặt tên bằng prefix và số thứ tự:

```java
ThreadFactory virtualFactory =
        Thread.ofVirtual().name("api-task-", 1).factory();

ExecutorService executor =
        Executors.newThreadPerTaskExecutor(virtualFactory);
```

Ví dụ này dùng API hiện đại Java 21+, tách biệt với các ví dụ Java 5-compatible ở trên. Mỗi task được executor chạy trên một virtual thread mới theo factory. Prefix giúp nhận diện nhóm task trong công cụ quan sát; tên vẫn không thay thế trace ID hoặc metadata của request.

Với platform thread pool, tên thường mô tả worker lâu dài và có thể tạm đổi theo task. Với virtual thread per task, tên có thể mô tả trực tiếp task vì thread được tạo riêng cho mỗi task và không được tái sử dụng như worker của pool truyền thống.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Giữ tên mặc định `Thread-0` hoặc `pool-1-thread-1` ở mọi thành phần | Khó nhận ra thread thuộc service hoặc pool nào | Dùng ThreadFactory có prefix theo component |
| Nghĩ ThreadFactory đặt tên từng task trong pool | Nhầm worker identity với task identity | Dùng wrapper hoặc logging context cho task |
| Đổi tên worker theo task nhưng không khôi phục | Task sau xuất hiện dưới tên task trước | Khôi phục tên trong `finally` |
| Dùng `Runnable.toString()` làm tên | Tên không ổn định hoặc không có ý nghĩa | Truyền task label rõ ràng |
| Dùng biến `int` thường cấp sequence trong factory dùng chung | Có thể cấp số trùng khi gọi đồng thời | Dùng `AtomicInteger` |
| Đưa token hoặc dữ liệu cá nhân vào tên | Rò rỉ thông tin qua log và thread dump | Chỉ dùng nhãn đã được kiểm soát |
| Dùng tên thread làm điều kiện đồng bộ | Tên có thể thay đổi và không có semantics đồng bộ | Dùng lock, atomic hoặc primitive phù hợp |
| Cho rằng thread số 1 luôn xử lý task đầu tiên | Executor không bảo đảm quan hệ đó | Dùng task ID và log để theo dõi công việc |
| Dựa vào tên để kết luận deadlock | Tên không cho biết đầy đủ trạng thái chờ | Kiểm tra stack trace và trạng thái thread |

## 11. Bài tập tự kiểm tra

1. Tạo một `Thread` với tên `report-worker-1`, gọi `getName()` từ bên trong `run()` và giải thích kết quả.
2. Viết `ThreadFactory` dùng `AtomicInteger` để tạo tên `payment-worker-1`, `payment-worker-2`, ...
3. Vì sao `ThreadFactory` không tự biết tên từng task được submit vào một fixed thread pool?
4. Viết wrapper `Runnable` lưu tên worker cũ, thêm task label trong lúc chạy và khôi phục tên bằng `finally`.
5. Nếu task ném unchecked exception, điều gì bảo đảm tên worker vẫn được khôi phục?
6. Nêu sự khác nhau giữa worker name và task name trong thread dump.
7. Vì sao không nên đưa access token hoặc email người dùng vào thread name?
8. Khi thấy nhiều thread cùng prefix ở trạng thái chờ, cần đọc thêm thông tin gì trước khi kết luận pool bị nghẽn?
9. So sánh cách đặt tên platform worker trong pool với virtual thread được tạo riêng cho từng task.
10. Thiết kế một quy tắc đặt tên dùng chung cho web request pool, scheduler và event consumer của cùng một service.

## 12. Nguyên tắc áp dụng trong Java hiện đại

- Đặt tên thread từ lúc tạo; dùng `ThreadFactory` cho worker do executor quản lý.
- Dùng prefix ngắn mô tả component và role, kèm sequence thread an toàn khi nhiều thread được tạo đồng thời.
- Phân biệt tên worker dài hạn với task label ngắn hạn.
- Chỉ tạm đổi tên worker trong task khi thực sự hữu ích cho thread dump; luôn khôi phục trong `finally`.
- Kết hợp tên thread với log, trạng thái và stack trace để chẩn đoán.
- Không dùng thread name làm định danh bảo mật hoặc cơ chế đồng bộ.
- Không đưa thông tin nhạy cảm vào tên vì tên có thể xuất hiện trong log và dump.
- Với virtual thread Java 21+, có thể dùng `Thread.ofVirtual().name(...).factory()` để đặt tên qua ThreadFactory.

## Tài liệu tham khảo

- [Java SE 25 API – Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html) — constructor nhận tên, `getName()` và `setName()`.
- [Java SE 25 API – ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html) — hợp đồng tạo thread cho executor.
- [Java SE 25 API – Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html) — tạo executor và executor theo từng task.
- [Java SE 25 API – AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — cấp số thứ tự an toàn giữa các thread.
- [Java SE 25 API – Thread.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.Builder.html) — đặt tên và tạo platform/virtual thread bằng builder.
- [JDK Tools – jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) — thu thập thông tin chẩn đoán của JVM, bao gồm thread dump.
