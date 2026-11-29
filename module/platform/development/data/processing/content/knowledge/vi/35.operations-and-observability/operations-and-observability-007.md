# Phân biệt dừng có kiểm soát với kết thúc cưỡng bức

Trong chương **Quan sát và vận hành** của module **DATA_PROCESSING**, một pipeline dữ liệu có thể liên tục đọc, chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp bằng Java Collections, Stream API, `ExecutorService` hoặc một nền tảng batch, streaming, phân tán. Bài toán không chỉ là **khởi động và xử lý nhanh**, mà còn là **dừng thế nào để không mất dữ liệu, không ghi trùng và không để tài nguyên bị treo**.

Ví dụ, một dịch vụ có 8 worker đang xử lý giao dịch. Khi triển khai phiên bản mới, hệ thống yêu cầu dừng phiên bản cũ. Nếu tiến trình biến mất khi vừa nhận một sự kiện nhưng chưa ghi kết quả, sự kiện có thể bị mất nếu offset đã được xác nhận trước đó. Nếu kết quả đã ghi nhưng offset chưa được xác nhận, sự kiện có thể bị xử lý lại và ghi trùng. Cách dừng và ranh giới checkpoint/commit vì vậy ảnh hưởng trực tiếp đến **tính đúng của dữ liệu**.

Bài học phân biệt:

- **Dừng có kiểm soát (graceful shutdown):** ngừng nhận việc mới, cho việc đã nhận hoàn tất hoặc bàn giao an toàn, chốt trạng thái, đóng tài nguyên có thứ tự.
- **Dừng cưỡng bức theo hướng hợp tác (forceful shutdown request):** yêu cầu hủy nhanh các tác vụ, ví dụ `ExecutorService.shutdownNow()` gửi interrupt; tác vụ có thể hoặc không đáp ứng.
- **Kết thúc cưỡng bức ở mức tiến trình (hard termination):** hệ điều hành chấm dứt tiến trình, ví dụ `SIGKILL`. Khi đó không thể trông chờ `finally`, JVM shutdown hook, việc flush hoặc checkpoint được chạy.

Sau bài này, bạn sẽ biết cách thiết kế quy trình dừng theo deadline, phân biệt hành vi các API Java 17, đo tiến độ drain hàng đợi, quản lý DB/API và xây phép kiểm chứng dữ liệu khi restart.

## 1. Vì sao dừng pipeline là một phần của thiết kế xử lý dữ liệu?

Một pipeline có thể gồm nhiều giai đoạn:

```mermaid
flowchart LR
    A["Source / broker"] --> B["Reader"]
    B --> C["Queue + worker"]
    C --> D["Normalize / filter / join"]
    D --> E["Aggregate"]
    E --> F["Writer / sink"]
    F --> G["Checkpoint / ack"]
```

Khi nhận lệnh dừng, không thể chỉ hỏi **“đã gọi `shutdown()` chưa?”**. Cần biết:

1. Có còn dữ liệu mới đi vào reader không?
2. Bao nhiêu item hoặc chunk đã nhận nhưng còn nằm trong queue?
3. Worker đang xử lý item nào, có gọi DB/API hoặc giữ khóa/connection không?
4. Những thay đổi nào **đã commit bền vững**, những thay đổi nào còn ở bộ nhớ?
5. Nguồn có thể phát lại item chưa hoàn tất không? Checkpoint/offset đã tiến đến đâu?
6. Writer có flush, close, commit hoặc rollback thành công không?
7. Tiến trình có được phép chờ bao lâu trước khi hệ điều hành buộc kết thúc?

**Ranh giới quan trọng là trạng thái dữ liệu đã được xác nhận bền vững, không phải chỉ trạng thái luồng.** Một worker kết thúc không chứng minh output đã commit; ngược lại, một worker bị interrupt có thể đã ghi thành công một phần trước khi dừng.

## 2. So sánh ba kiểu kết thúc

| Khía cạnh | Dừng có kiểm soát | Yêu cầu dừng nhanh bằng interrupt | Kết thúc tiến trình cưỡng bức |
| --- | --- | --- | --- |
| Ví dụ | Đóng intake, `ExecutorService.shutdown()`, đợi drain | `shutdownNow()`, `Future.cancel(true)` | `SIGKILL`, tiến trình bị terminate ngay |
| Nhận thêm công việc | Ngừng nhận mới | Ngừng nhận mới | Không còn tiến trình để nhận |
| Công việc đang chạy | Thường được phép hoàn tất theo deadline | Được **yêu cầu** dừng qua interrupt | Dừng theo cơ chế OS, không hợp tác |
| Công việc đang xếp hàng | Có thể tiếp tục được xử lý trước khi đóng | `shutdownNow()` trả các task chưa bắt đầu từ queue executor | Mất khỏi bộ nhớ tiến trình; phải dựa vào nguồn bền vững để phục hồi |
| `finally`/shutdown hook | Có cơ hội chạy nếu thời gian đủ | `finally` của task có thể chạy nếu task thực sự thoát | Không được bảo đảm chạy |
| Commit/checkpoint | Có thể chốt theo trình tự | Chỉ phần đã hoàn tất an toàn được xác nhận | Không thể hoàn tất bước mới sau khi bị kill |
| Rủi ro chính | Dừng quá lâu, mắc kẹt vì I/O không có timeout | Task không đáp ứng interrupt, side effect dang dở | Mất state trong RAM, dữ liệu cần replay |
| Cách kiểm chứng | Queue drain, in-flight = 0, output commit và offset hợp lệ | Task đã dừng, phần chưa xong được ghi nhận để replay | So lại nguồn bền vững, checkpoint và sink sau restart |

**Không nên gọi `shutdownNow()` là “giết thread ngay lập tức”.** API này cố ngăn task đang chờ và **thử** ngắt task đang chạy. Nếu một task bỏ qua interrupt, mắc kẹt ở I/O không thể hủy, hoặc chạy vòng lặp không kiểm tra trạng thái interrupt, nó có thể tiếp tục chạy. Java không cung cấp cách an toàn, tổng quát để ép dừng mọi đoạn mã đang chạy trong một thread.

Ngược lại, `SIGTERM` thường là tín hiệu yêu cầu tiến trình chấm dứt có thể được xử lý để dọn dẹp; `SIGKILL` không thể bị bắt hoặc trì hoãn để chạy dọn dẹp trong tiến trình. Ngoài ra, mất điện, kernel crash hoặc lỗi phần cứng có thể không có bất kỳ cảnh báo nào.

## 3. Vòng đời dừng có kiểm soát

Một quy trình dễ vận hành là **stop intake → drain → persist/checkpoint → close**, có thời hạn và hướng xử lý khi quá thời hạn.

```mermaid
flowchart TD
    A["RUNNING: đọc và nhận việc"] --> B["Nhận yêu cầu dừng"]
    B --> C["STOP_ACCEPTING: đóng ingress / stop polling"]
    C --> D["DRAINING: chờ worker và queue hoàn tất"]
    D --> E{"Hoàn tất trong deadline?"}
    E -->|Có| F["Chốt commit/checkpoint, flush output"]
    F --> G["Đóng DB / HTTP / consumer / producer"]
    G --> H["TERMINATED: dừng có kiểm soát"]
    E -->|Không| I["Yêu cầu hủy tác vụ chưa hoàn tất"]
    I --> J["Chờ ngắn và ghi nhận trạng thái cần replay"]
    J --> K["Deadline hệ thống: có thể bị hard kill"]
```

### Bước 1 — Ngừng nhận công việc mới

Nguồn công việc có thể là HTTP request, hàng đợi nội bộ, lịch chạy batch hoặc broker:

- Chuyển instance sang trạng thái **không sẵn sàng nhận tải mới** và dừng tạo thêm batch mới.
- Ngừng `submit/execute` công việc mới vào executor; một yêu cầu gửi trễ phải bị từ chối hoặc được hệ thống đầu vào giữ lại có kiểm soát.
- Với Kafka/streaming consumer, dùng cơ chế pause/stop polling/drain phù hợp thư viện và mô hình consumer group; không dừng tùy ý làm vi phạm quy tắc heartbeat, rebalance và commit offset.
- Với pipeline nhiều stage, dừng **producer của stage kế tiếp** theo thứ tự, không đóng writer khi còn worker đang chuẩn bị gửi kết quả.

Một cờ `accepting=false` giúp điều phối nhưng không đủ để loại bỏ race giữa kiểm tra cờ và `submit()`. Executor phải thực sự được shutdown hoặc cổng intake phải đóng theo một cơ chế đồng bộ phù hợp; code gọi `submit()` phải xử lý `RejectedExecutionException`.

### Bước 2 — Drain hàng đợi và tác vụ đang chạy

**Drain** là cho công việc đã chấp nhận được hoàn tất hoặc bàn giao an toàn trước khi đóng tài nguyên. Chỉ số cần theo dõi:

```text
accepted_tasks
queued_tasks
running_tasks
completed_tasks
failed_tasks
uncommitted_items
last_durable_checkpoint
```

Hàng đợi trong executor giảm về 0 là dấu hiệu tốt nhưng **chưa đủ**: vẫn có worker đang chạy hoặc writer chưa commit. Nên kiểm tra đồng thời queue, active workers, pending DB writes, trạng thái giao dịch và số item chưa xác nhận.

### Bước 3 — Hoàn tất ghi bền vững và checkpoint

Với một item chỉ được coi là hoàn thành sau khi kết quả ghi thành công, trình tự an toàn thông thường là:

```text
Đọc item
  → chuẩn hóa / validate / join / aggregate
  → ghi output thành công, commit
  → xác nhận / checkpoint vị trí đầu vào đã hoàn tất
```

Nếu **ack/checkpoint trước khi commit output**, tiến trình chết có thể làm mất item vĩnh viễn. Nếu **commit output rồi chết trước khi ack**, item có thể được phát lại: sink phải idempotent, có unique key hoặc giao dịch phù hợp để tránh ghi trùng.

Khi output và checkpoint nằm ở hai hệ thống khác nhau, không mặc nhiên có một transaction nguyên tử bao trùm cả hai. Cần thiết kế cho replay, idempotency, outbox hoặc các cơ chế giao dịch/checkpoint thực sự được nền tảng hỗ trợ.

### Bước 4 — Đóng tài nguyên theo thứ tự

Sau khi không còn công việc cần xử lý, hãy flush writer, đóng connection/file/HTTP client, hoàn tất consumer/producers và giải phóng tài nguyên. `try-with-resources`, `finally` và shutdown hook có thể giúp dọn dẹp, nhưng việc đóng từng tài nguyên phải **có deadline** và xử lý lỗi. Đừng giữ một connection mở trong nhiều phút chỉ để chờ hàng đợi drain nếu có thể thiết kế lại phạm vi transaction.

## 4. Các API Java 17 phải phân biệt

| API | Ý nghĩa | Điều **không** bảo đảm |
| --- | --- | --- |
| `executor.shutdown()` | Bắt đầu shutdown có trật tự; không nhận task mới, tiếp tục xử lý task đã gửi | Không chờ đến khi task hoàn tất |
| `executor.awaitTermination(timeout, unit)` | Chờ executor kết thúc hoặc timeout/interrupt | Không tự gửi lệnh dừng và không tự hủy task |
| `executor.shutdownNow()` | Cố ngăn task chờ, thử ngắt task đang chạy, trả list task chưa bắt đầu | Không bảo đảm task đang chạy dừng ngay; không tự phục hồi task trả về |
| `future.cancel(false)` | Thử hủy task chưa chạy; nếu đang chạy không ngắt thread | Không làm đảo ngược side effect đã phát sinh |
| `future.cancel(true)` | Thử hủy, được phép interrupt task đang chạy | Không bảo đảm hủy network I/O hoặc rollback DB |
| `Thread.currentThread().interrupt()` | Đặt lại cờ interrupt cho luồng hiện tại | Không tự ném ngoại lệ hay dừng tất cả tính toán |
| `Thread.interrupted()` | Đọc **và xóa** cờ interrupt của luồng hiện tại | Không giống `isInterrupted()` vốn chỉ đọc trạng thái |
| `Runtime.addShutdownHook(...)` | Đăng ký công việc cần chạy khi JVM bắt đầu shutdown bình thường | Không chạy khi bị `SIGKILL` hoặc `Runtime.halt()`; không có thời gian chạy vô hạn |

**Thứ tự chuẩn khi chủ động dừng một executor** thường có dạng:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        // Đưa danh tính công việc chưa chạy vào cơ chế replay nếu cần.
        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            // Cảnh báo: còn task không chịu dừng.
        }
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Đoạn này chỉ là **khung xử lý vòng đời**; `neverStarted` là các đối tượng `Runnable` chưa chạy từ queue của executor, không tự có mã dữ liệu, checkpoint hay khả năng lưu lại để replay. Pipeline thật cần gắn `taskId`/`batchId` và giữ nguồn đầu vào bền vững.

Đặc biệt, `shutdown()` **không tương đương** `awaitTermination()`; `shutdownNow()` **không tương đương** `SIGKILL`.

## 5. Ví dụ Java 17 hoàn chỉnh: cùng một pipeline, hai chế độ dừng

Ví dụ mô phỏng 15 sự kiện, executor 3 worker và một queue hữu hạn. Mỗi worker chờ 200 ms trước khi “ghi” dữ liệu vào một `ConcurrentHashMap`. `putIfAbsent` mô phỏng một thao tác chống ghi trùng theo `eventId`.

Lệnh chạy ví dụ khi lưu nội dung thành `PipelineStopDemo.java`:

```text
javac PipelineStopDemo.java
java PipelineStopDemo graceful
java PipelineStopDemo force
```

Đây là **mã minh họa có thể tự chạy với JDK 17**; không yêu cầu database hay framework. Các số đếm trong chế độ `force` có thể thay đổi giữa các lần chạy theo lịch thread.

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public class PipelineStopDemo {
    record Event(String id, long amountVnd) {}

    static final class Pipeline {
        private final ThreadPoolExecutor executor =
            new ThreadPoolExecutor(
                3, 3,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(20),
                new ThreadPoolExecutor.AbortPolicy()
            );

        // Demo sink trong RAM: KHÔNG bền vững khi tiến trình chết!
        private final Map<String, Long> output =
            new ConcurrentHashMap<>();
        private final AtomicBoolean accepting =
            new AtomicBoolean(true);
        private final AtomicInteger accepted = new AtomicInteger();
        private final AtomicInteger rejected = new AtomicInteger();
        private final AtomicInteger started = new AtomicInteger();
        private final AtomicInteger finished = new AtomicInteger();
        private final AtomicInteger newWrites = new AtomicInteger();
        private final AtomicInteger interrupted = new AtomicInteger();

        void submit(Event event) {
            if (!accepting.get()) {
                throw new RejectedExecutionException(
                    "Pipeline không nhận thêm việc"
                );
            }
            try {
                executor.execute(() -> process(event));
                accepted.incrementAndGet();
            } catch (RejectedExecutionException ex) {
                rejected.incrementAndGet();
                throw ex;
            }
        }

        private void process(Event event) {
            started.incrementAndGet();
            try {
                // Mô phỏng I/O có đáp ứng interrupt.
                TimeUnit.MILLISECONDS.sleep(200);

                // "Commit" mô phỏng chỉ xảy ra sau khi xử lý xong.
                Long previous =
                    output.putIfAbsent(event.id(), event.amountVnd());
                if (previous == null) {
                    newWrites.incrementAndGet();
                } else if (previous.longValue() != event.amountVnd()) {
                    throw new IllegalStateException(
                        "Cùng eventId nhưng giá trị khác nhau"
                    );
                }
            } catch (InterruptedException e) {
                interrupted.incrementAndGet();
                Thread.currentThread().interrupt();
            } finally {
                finished.incrementAndGet();
            }
        }

        void stopGracefully() throws InterruptedException {
            accepting.set(false);
            executor.shutdown(); // Không nhận task mới, xử lý queue cũ.

            if (!executor.awaitTermination(4, TimeUnit.SECONDS)) {
                System.out.println("Hết hạn drain: chuyển sang hủy");
                List<Runnable> neverStarted = executor.shutdownNow();
                System.out.println(
                    "Task chưa bắt đầu khi escalation: "
                        + neverStarted.size()
                );
                boolean stopped =
                    executor.awaitTermination(2, TimeUnit.SECONDS);
                if (!stopped) {
                    System.err.println(
                        "Cảnh báo: còn worker không chịu dừng"
                    );
                }
            }
        }

        void requestForceStop() throws InterruptedException {
            accepting.set(false);
            List<Runnable> neverStarted = executor.shutdownNow();
            System.out.println(
                "Task chưa bắt đầu, lấy khỏi queue: "
                    + neverStarted.size()
            );
            boolean stopped =
                executor.awaitTermination(2, TimeUnit.SECONDS);
            if (!stopped) {
                System.err.println("Task còn chạy sau shutdownNow");
            }
        }

        void ensureShutdown() {
            if (!executor.isTerminated()) {
                executor.shutdownNow();
            }
        }

        void report() {
            System.out.printf(
                "accepted=%d rejected=%d started=%d finished=%d%n",
                accepted.get(), rejected.get(),
                started.get(), finished.get()
            );
            System.out.printf(
                "newWrites=%d interrupted=%d persistedInMemory=%d%n",
                newWrites.get(), interrupted.get(), output.size()
            );
            System.out.printf(
                "queue=%d active=%d terminated=%s%n",
                executor.getQueue().size(),
                executor.getActiveCount(),
                executor.isTerminated()
            );
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        String mode = args.length == 0 ? "graceful" : args[0];
        if (!mode.equals("graceful") && !mode.equals("force")) {
            throw new IllegalArgumentException(
                "Chọn 'graceful' hoặc 'force'"
            );
        }

        Pipeline pipeline = new Pipeline();
        try {
            for (int id = 1; id <= 15; id++) {
                pipeline.submit(
                    new Event("E-%03d".formatted(id), id * 1_000L)
                );
            }

            // Cho một số worker bắt đầu; force có thể ngắt chúng.
            TimeUnit.MILLISECONDS.sleep(100);
            if (mode.equals("graceful")) {
                pipeline.stopGracefully();
            } else {
                pipeline.requestForceStop();
            }
            pipeline.report();
        } finally {
            // Phòng trường hợp main bị lỗi/ngắt trước khi dừng.
            pipeline.ensureShutdown();
        }
    }
}
```

### Đọc kết quả

Trong chế độ `graceful`, với thời gian mô phỏng và deadline 4 giây, một lượt chạy bình thường sẽ cho:

```text
accepted=15 rejected=0 started=15 finished=15
newWrites=15 interrupted=0 persistedInMemory=15
queue=0 active=0 terminated=true
```

Đây là **kết quả minh họa trong điều kiện bình thường**, không phải khẳng định mọi máy đều đúng chính xác thời gian hay mọi lời gọi `awaitTermination` đều thành công. Nếu máy chậm hoặc task thực tế vượt deadline, nhánh escalation có thể chạy.

Trong chế độ `force`, thường có task chưa bắt đầu bị trả khỏi queue và task đang `sleep` nhận interrupt:

```text
Task chưa bắt đầu, lấy khỏi queue: <số thay đổi theo lịch>
accepted=15 rejected=0 started=<n> finished=<m>
newWrites=<k> interrupted=<i> persistedInMemory=<k>
queue=0 active=0 terminated=true
```

`<n>`, `<m>`, `<k>`, `<i>` trong ví dụ trên là ký hiệu mô tả, **không phải output cố định**. Nếu executor chưa thực sự kết thúc trong deadline, `active` và `finished` còn có thể thay đổi sau lúc in báo cáo.

Các điểm quan trọng:

1. `executor.shutdown()` giữ các việc đã được chấp nhận để thực thi; `shutdownNow()` không làm điều đó.
2. `sleep()` có thể ném `InterruptedException`, giúp worker dừng theo hướng hợp tác. `Thread.currentThread().interrupt()` khôi phục cờ ngắt cho đoạn điều phối cao hơn.
3. `finally` tăng `finished` kể cả khi task dừng do interrupt, vì “kết thúc thực thi” **khác** “commit thành công”.
4. `newWrites` là số khóa mới được đặt trong `ConcurrentHashMap`, không phải số bản ghi đã commit vào database.
5. `putIfAbsent` chỉ minh họa idempotency trong một tiến trình. Nếu JVM chết, map và số đếm biến mất; replay phải dựa vào broker/file/DB bền vững và sink idempotent thật.
6. `accepted` đếm task executor đã nhận; không suy ra mọi task được nhận đều đã chạy hoặc đã ghi thành công khi có `shutdownNow()`.
7. Cờ `accepting` giúp ngăn producer có ý thức, còn `executor.shutdown()`/`shutdownNow()` là ranh giới cuối khi có race submit. Trong dịch vụ thật, cần tính cả nhiều producer và đường xử lý rejection.

**Vì sao ví dụ không tự xác nhận offset?** Vì mô phỏng chưa có nguồn bền vững. Với broker thật, offset chỉ được xác nhận theo chính sách sau khi output được commit; một task bị ngắt hoặc vẫn nằm trong queue cần được phát lại hoặc chuyển sang trạng thái có thể retry.

## 6. Thế nào là một worker xử lý interrupt đúng?

Interrupt là **tín hiệu hợp tác**. Với API blocking có hỗ trợ interrupt, ví dụ `Thread.sleep` hoặc `BlockingQueue.take`, luồng có thể nhận `InterruptedException`. Một vòng xử lý dài nên kiểm tra trạng thái khi phù hợp và dừng tại điểm nhất quán.

```java
void processBatch(List<Record> records)
        throws InterruptedException {
    for (Record record : records) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Dừng trước item kế tiếp"
            );
        }
        // Xử lý một đơn vị có thể hoàn tất hoặc rollback an toàn.
        processOne(record);
    }
}
```

Đây là đoạn minh họa có `Record` và `processOne` do ứng dụng định nghĩa. Phương thức gọi chịu trách nhiệm rollback hoặc bảo đảm item chưa commit sẽ được replay.

**Không nuốt interrupt rồi tiếp tục vô hạn:**

```java
try {
    TimeUnit.SECONDS.sleep(1);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Thoát/ủy quyền cho caller xử lý thay vì cứ tiếp tục công việc.
    return;
}
```

Ngược lại, không tùy tiện interrupt ngay giữa thao tác cập nhật không thể khôi phục. Hãy tổ chức công việc thành đơn vị có checkpoint và transaction rõ ràng để worker có thể dừng **trước** hoặc **sau** một ranh giới an toàn.

Không phải mọi I/O đều đáp ứng interrupt theo cùng cách. Lời gọi JDBC, HTTP, native library hoặc tác vụ giữ lock có thể cần **query timeout**, **request timeout**, **connection timeout** và phương thức hủy riêng của thư viện. `Future.cancel(true)` không tự đóng mọi socket hay rollback transaction.

### Dừng một `CompletableFuture`

`CompletableFuture.cancel(true)` đưa future vào trạng thái bị hủy nếu thành công, nhưng **không nên mặc định rằng nó sẽ interrupt thread đang thực hiện tác vụ** như một `FutureTask` từ executor: đối với `CompletableFuture`, tham số `mayInterruptIfRunning` không điều khiển trực tiếp cơ chế interrupt tác vụ đã chạy.

Vì vậy một pipeline dùng `supplyAsync`/`thenCompose` cần cơ chế hủy/timeout ở client I/O và ở các stage, kèm token hoặc trạng thái cancellation phù hợp. Hủy future quan sát được ở caller **không đủ để bảo đảm** request bên ngoài đã ngừng hoặc phép ghi chưa xảy ra.

## 7. Dừng an toàn với transaction, checkpoint và idempotency

### Ba điểm có thể dừng một item

Giả sử một event `E-101` được đọc từ broker và ghi vào DB:

| Thời điểm xảy ra dừng | Output ở DB | Offset/ack | Điều phải xảy ra khi restart |
| --- | --- | --- | --- |
| Trước khi ghi | Chưa có | Chưa xác nhận | Đọc lại và xử lý bình thường |
| Sau commit nhưng trước ack | Đã có | Chưa xác nhận | Có thể đọc lại; sink phải nhận diện idempotency |
| Sau commit và ack hợp lệ | Đã có | Đã xác nhận | Không cần replay event đó trong luồng thông thường |

Trường hợp nguy hiểm:

```text
ACK nguồn → tiến trình chết → chưa ghi DB
```

Nếu nguồn tin rằng item đã xử lý xong và không phát lại, output bị **mất**. Đừng cố sửa bằng cách gọi `shutdown()`; lỗi thuộc **thứ tự ghi/ack** của thiết kế.

### Ví dụ sink có unique key

Trong PostgreSQL, có thể tạo bảng lưu sự kiện đã xử lý:

```sql
CREATE TABLE processed_events (
    tenant_id UUID NOT NULL,
    event_id TEXT NOT NULL,
    amount_vnd NUMERIC(18, 0) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, event_id)
);

INSERT INTO processed_events(tenant_id, event_id, amount_vnd)
VALUES (:tenant_id, :event_id, :amount_vnd)
ON CONFLICT (tenant_id, event_id) DO NOTHING;
```

`:tenant_id` là placeholder theo cơ chế named parameter của thư viện tương ứng, không phải cú pháp của `PreparedStatement` thuần. Khóa `(tenant_id, event_id)` ngăn lưu trùng một sự kiện **theo phạm vi tenant**. Trong ứng dụng thật cần kiểm tra nếu event ID cũ có nội dung khác, không âm thầm chấp nhận xung đột dữ liệu; đồng thời phải phân quyền tenant đúng trước khi ghi.

**Lưu ý:** Unique key chỉ bảo vệ bảng này. Nếu cùng event còn cập nhật một bảng tổng hợp doanh thu, việc ghi `processed_events` và cập nhật aggregate phải được phối hợp trong transaction thích hợp, nếu không có thể đánh dấu đã xử lý nhưng số tổng chưa được cập nhật. Một sink sang HTTP API hoặc hệ thống khác còn cần idempotency do bên nhận hỗ trợ.

### Chunk và checkpoint trong batch

Với pipeline chunk-oriented:

1. Reader lấy một chunk hữu hạn.
2. Processor chuẩn hóa/lọc/join theo quy tắc.
3. Writer ghi và commit phần output của chunk.
4. Trạng thái restart/checkpoint được cập nhật nhất quán với tiến độ đã commit theo năng lực framework.

Nếu `shutdownNow()` làm worker dừng giữa chunk, cần xác định **chunk đó đã commit chưa**. Không đánh dấu toàn chunk thành công chỉ vì một số item đã đi qua `ItemProcessor`. Với nguồn không transactional (file/API) phải phân biệt con trỏ đọc trong RAM và checkpoint đã lưu bền vững.

## 8. Dừng trong hệ thống streaming và phân tán

### Streaming consumer

Một consumer có thể giữ nhiều message đã poll nhưng chưa ghi sink. Trình tự dừng cần chú ý:

- Ngừng nhận thêm lô mới, dừng/suspend producer tạo công việc mới vào worker.
- Cho các message đã nhận hoàn tất hoặc xác định rõ phần cần replay.
- Chỉ commit offset/checkpoint tương ứng **các message đã hoàn tất an toàn**; với xử lý song song, phải theo dõi khoảng offset liên tục, không lấy offset lớn nhất vừa hoàn tất rồi bỏ qua offset nhỏ hơn còn dang dở.
- Đóng consumer/producer theo API của thư viện và quy định thread ownership; tránh dùng cùng consumer từ nhiều thread nếu thư viện không cho phép.

Ví dụ: partition có offset 10, 11, 12. Offset 12 hoàn tất trước, nhưng 11 còn chạy. Nếu chỉ xác nhận tiến độ đến 12 theo ngữ nghĩa “đã xử lý hết trước mốc đó”, restart có thể bỏ qua 11. Cần theo dõi **contiguous completed prefix** hoặc giao việc/commit theo cơ chế được framework cung cấp.

Kafka có các khái niệm offset, group rebalance và commit riêng; một số nền tảng stream còn checkpoint state và sink giao dịch theo cơ chế tích hợp. **Không đánh đồng “đã đọc message” với “đã xử lý và commit đúng”.**

### Stateful window và event time

Trong pipeline cửa sổ thời gian, một window có thể đang mở khi lệnh dừng đến:

- Checkpoint state của các window chưa hoàn tất theo khả năng engine.
- Bảo toàn watermark/timestamp và thông tin về late event nếu cần phục hồi.
- Không tự xuất bản một aggregate thiếu dữ liệu rồi đánh dấu “final” chỉ để dừng nhanh.
- Khi restart, các event chưa được xác nhận có thể bị replay; cần dedup và sink upsert/retraction phù hợp.

### Phân tán nhiều worker

Mỗi worker có queue và in-flight riêng. Dừng có kiểm soát phải được điều phối ở cấp cụm: ngừng phân công mới, drain theo partition, ghi checkpoint và xử lý việc bàn giao ownership. Một worker đã dừng không có nghĩa **toàn bộ job** đã hoàn tất.

Trong retry/rescale, cùng partition có thể được chạy lại trên node khác; output cần khóa idempotency, version hoặc transaction phù hợp. Hãy đo `active_partitions`, `uncommitted_events` và số checkpoint còn chưa được xác nhận theo từng worker để phát hiện nơi mắc kẹt.

## 9. OS signals, JVM shutdown hook và môi trường container

### Phân biệt `SIGTERM` và `SIGKILL`

Trên môi trường kiểu Unix:

- `SIGTERM` thường được dùng để yêu cầu tiến trình chấm dứt. JVM trong cấu hình thông thường sẽ bắt đầu shutdown và chạy các shutdown hook đã đăng ký, nhưng cơ chế thực tế có thể phụ thuộc môi trường, launcher và signal handler.
- `SIGINT` thường xuất hiện khi người dùng dừng tiến trình tương tác bằng `Ctrl+C` và có thể khởi phát shutdown.
- `SIGKILL` chấm dứt tiến trình mà không cho ứng dụng bắt tín hiệu, hoàn tất transaction còn mở hoặc chạy shutdown hook.
- `System.exit(...)` khởi phát quy trình shutdown của JVM; `Runtime.halt(...)` kết thúc mạnh hơn, bỏ qua quy trình shutdown thông thường.

Không xây tính đúng dữ liệu dựa vào giả định rằng shutdown hook luôn được chạy. Nó **không** thay thế checkpoint và nguồn có thể phát lại.

### Shutdown hook nên làm việc gì?

Đoạn sau minh họa đăng ký một hook để yêu cầu service dừng theo thời hạn:

```java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> {
        try {
            pipeline.stopAccepting();
            boolean drained =
                pipeline.awaitDrain(2, TimeUnit.SECONDS);
            if (!drained) {
                pipeline.requestCancellation();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            pipeline.requestCancellation();
        }
    }, "pipeline-shutdown-hook")
);
```

Đây là **mã khái niệm**, giả định `pipeline` cung cấp ba phương thức điều phối dừng; không phải class được định nghĩa ở ví dụ `PipelineStopDemo`. Trong production, hook nên **idempotent**, có deadline, tránh block vô hạn và chỉ dựa vào những thành phần vẫn còn hoạt động. Nếu nhiều hook cùng chạy, JVM không bảo đảm thứ tự thực thi giữa chúng.

### Trong container/Kubernetes

Khi một container được yêu cầu dừng trong môi trường orchestration:

1. Hệ thống điều phối ngừng hoặc giảm chuyển hướng tải tới instance; ứng dụng cũng cần đóng intake theo cách đáng tin cậy, không chỉ dựa vào việc mọi request dừng ngay lập tức.
2. Tiến trình thường có một khoảng **termination grace period** để xử lý yêu cầu kết thúc.
3. Nếu vượt thời hạn, hệ thống có thể buộc kết thúc tiến trình.

Ví dụ manifest minh họa:

```yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: data-processor
      image: example/data-processor:1.0
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
        periodSeconds: 5
```

Ví dụ cấu hình trên **không tự triển khai graceful shutdown**. Ứng dụng cần thay đổi readiness/intake, quản lý in-flight, có deadline đóng và xử lý timeout. Ngoài ra, thời gian chạy hook của nền tảng, thời gian endpoint được gỡ khỏi load balancer và độ trễ lan truyền route có thể tiêu tốn một phần ngân sách dừng. Hãy đo thời gian dừng thực tế dưới tải.

Đảm bảo tiến trình ứng dụng nhận được tín hiệu kết thúc (ví dụ cách khởi chạy entrypoint và PID 1 phù hợp); cấu hình grace period phải tương thích với thời gian drain cần thiết, không tăng vô hạn để né lỗi retry/checkpoint.

## 10. Theo dõi trạng thái dừng: metric, log và trace

Một pipeline có trạng thái rõ ràng giúp phân biệt trường hợp “đang drain” với “bị treo”:

```text
RUNNING
  → STOP_ACCEPTING
  → DRAINING
  → FLUSHING_AND_CHECKPOINTING
  → TERMINATED

nhánh vượt deadline:
  → CANCELLATION_REQUESTED
  → TERMINATED hoặc STOP_TIMEOUT
```

| Metric hoặc log | Ý nghĩa khi dừng | Cảnh báo cần quan sát |
| --- | --- | --- |
| `shutdown_started_at` / `shutdown_duration_seconds` | Khi nào bắt đầu, dừng mất bao lâu | Vượt ngân sách dừng |
| `pipeline_shutdown_state` | Trạng thái đã vào giai đoạn nào | Kẹt mãi ở `DRAINING` |
| `ingress_accepting` | Còn nhận item mới không | Sau yêu cầu dừng vẫn nhận mới |
| `executor_queue_depth` | Còn bao nhiêu task chờ | Queue không giảm |
| `in_flight_items` / `active_workers` | Còn bao nhiêu công việc đang chạy | Tác vụ bị treo |
| `writer_pending_batches` | Còn output chưa flush/commit | Kẹt writer hoặc DB |
| `last_committed_checkpoint` | Tiến độ bền vững mới nhất | Offset tiến trước output |
| `items_committed_total` | Số item commit thành công | Không tăng dù worker đang chạy |
| `items_replayed_total` | Số item được xử lý lại sau restart | Retry tăng bất thường |
| `shutdown_escalations_total` | Số lần phải gọi hủy thay vì drain hoàn toàn | Grace period hoặc downstream không phù hợp |

Các metric này là **tên minh họa**, không mặc định có trong thư viện Java. Với Prometheus/Micrometer, chọn tên và đơn vị nhất quán, dùng histogram cho thời gian. Không gắn ID từng item làm metric label có cardinality cao; dùng structured log/trace cho `runId`, `batchId` và khóa nghiệp vụ đã được bảo vệ.

Ví dụ log trạng thái:

```text
INFO state=STOP_ACCEPTING runId=B-2026-11-29 reason=deployment
INFO state=DRAINING queued=23 inFlight=4 committed=1173
INFO state=FLUSHING queued=0 inFlight=0 pendingWrites=1
INFO state=TERMINATED committed=1200 checkpoint=offset-1200
```

Không dựa vào một dòng log “shutdown requested” để xác nhận job đã kết thúc. Điều cần kiểm tra là **dòng kết thúc + trạng thái sink/checkpoint nhất quán** và không còn tác vụ cần phục hồi ngoài những task đã được đưa vào nguồn retry bền vững.

## 11. Thiết kế deadline và kịch bản escalation

Hãy xem khoảng thời gian dừng như một **ngân sách hữu hạn**, không phải `awaitTermination(Long.MAX_VALUE, ...)`. Ví dụ service chỉ có tối đa 30 giây trước khi nền tảng có thể buộc kết thúc:

| Giai đoạn | Ngân sách minh họa |
| --- | ---: |
| Ngừng nhận mới, dừng poll/route | 3 giây |
| Drain task và chunk đang chạy | 18 giây |
| Flush, checkpoint, đóng tài nguyên | 5 giây |
| Dự phòng escalation/interrupt và log | 4 giây |
| **Tổng** | **30 giây** |

Con số trên chỉ là ví dụ; ngân sách thật phải tính theo môi trường, kích thước batch, I/O timeout và cách đóng consumer. Một request API có timeout 120 giây sẽ khó drain trong ngân sách 18 giây nếu không có cơ chế hủy phù hợp.

Chính sách escalation:

1. **Quá hạn drain:** không nhận việc mới, ghi lại số item chưa hoàn tất và yêu cầu hủy tác vụ có thể hủy.
2. **Quá hạn hủy:** báo tình trạng stuck; không xác nhận checkpoint cho item chưa commit.
3. **Bị hard kill:** chấp nhận rằng RAM/log chưa flush có thể mất, khôi phục từ dữ liệu bền vững.
4. **Restart:** phát lại phần chưa xác nhận; đối soát count/sum/ID, xử lý idempotency và chặn xuất bản nếu bất biến sai.

**Không được báo “graceful shutdown thành công” chỉ vì process đã thoát với mã 0**, nếu output còn item chưa được xác nhận hoặc bị bỏ khỏi queue mà không có đường replay. Ngược lại, một process thoát bất ngờ vẫn có thể không mất dữ liệu nếu thiết kế source/sink/ack an toàn.

## 12. Cách kiểm thử hai chế độ dừng

### Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Dừng lúc chưa có item | Không treo, tài nguyên được đóng |
| Dừng khi queue có nhiều task | Không nhận thêm, drain trong hạn hoặc ghi nhận task chưa làm |
| Dừng khi worker đang gọi DB | Có timeout/cancellation/rollback phù hợp |
| Dừng khi chunk ghi được một phần | Phần chưa commit được retry; không xuất bản tổng sai |
| Dừng ngay sau commit nhưng trước ack | Replay không tạo output trùng |
| Dừng sau ack đúng thứ tự | Không mất event đã xác nhận |
| Gọi shutdown hai lần | Quy trình idempotent, không đóng tài nguyên trùng gây lỗi |
| `shutdownNow()` trong lúc `sleep` | Task bị interrupt và báo trạng thái phù hợp |
| Worker cố tình bỏ qua interrupt | `awaitTermination` hết hạn; cảnh báo đúng |
| `SIGKILL` hoặc crash | Không tin hook/`finally`; restart từ state bền vững |
| Có nhiều partition song song | Checkpoint không bỏ qua offset chưa xong |
| Có retry API/DB | Giao dịch không bị nhân đôi tại sink |
| Deploy rolling update | Instance cũ drain; instance mới xử lý đúng partition/ownership |

### Kiểm thử có thể tái hiện

Khi thử shutdown trong Java, dùng `CountDownLatch` hoặc công cụ đồng bộ có kiểm soát để giữ task tại điểm xác định thay vì chỉ `Thread.sleep(10)` rồi hy vọng task đang chạy. Ví dụ:

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

executor.execute(() -> {
    entered.countDown();
    try {
        release.await();
        // Ghi kết quả sau khi được cho phép tiếp tục.
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

if (!entered.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Worker chưa bắt đầu");
}
// Tại đây task đang chờ release; có thể kiểm thử shutdown/shutdownNow.
```

Đoạn này là mã minh họa đặt trong phương thức có `executor` và import `CountDownLatch`, `TimeUnit`. Đừng quên gọi `release.countDown()` trong nhánh kiểm thử graceful để tránh tạo test treo vô hạn. Với `shutdownNow()`, `await()` nhận interrupt và task thoát nếu code xử lý đúng.

Sau khi shutdown, phải kiểm chứng thêm **DB hoặc output thật**, không chỉ counter trong RAM. Nên chạy các trường hợp:

- Snapshot nguồn cố định gồm N item; chỉ chấp nhận N item commit duy nhất hoặc một tập item chưa commit có thể replay.
- Gây crash tại nhiều điểm: trước ghi, giữa giao dịch, sau commit, trước ack, sau ack.
- Restart cùng `runId`/job instance khi có hỗ trợ; kiểm tra không mất/nhân đôi ID.
- Đối soát số item đã đọc, đã lọc, bị lỗi, đã commit và phần còn pending theo từng partition.
- Với tổng tiền, dùng số nguyên/`BigDecimal` và so count/sum theo khóa, không chỉ so tổng toàn cụm.

### Không dùng một công thức đơn giản cho mọi pipeline

Ví dụ `accepted = committed + failed + queued` chỉ đúng nếu các tập là rời nhau, mỗi task có đúng một output và mọi trạng thái đã ổn định. Khi một task chứa nhiều item, một phần được filter, một phần commit, hoặc retry làm một item được thử nhiều lần, cần phân biệt:

- **Task attempt**: số lần chạy, có thể tăng vì retry.
- **Business item**: đơn vị đầu vào duy nhất, thường theo `eventId` hoặc `orderId`.
- **Committed output**: dữ liệu đã ghi bền vững vào sink theo chính sách.
- **Checkpoint/ack**: xác nhận với nguồn rằng đã xử lý xong tới phạm vi nào.

Đối soát đúng grain và theo `runId`/partition mới giúp kiểm chứng được cả graceful shutdown và crash recovery.

## 13. Vận hành theo từng loại pipeline

| Hệ thống | Dừng có kiểm soát cần làm | Khi buộc dừng cần gì để phục hồi? |
| --- | --- | --- |
| Java `ExecutorService` | Đóng intake → `shutdown()` → `awaitTermination()` → đóng sink | Task ID bền vững, sink idempotent, replay task chưa commit |
| Spring Batch chunk | Yêu cầu stop job theo cơ chế framework; hoàn tất/rollback chunk và lưu trạng thái | JobRepository/ExecutionContext hợp lệ, writer idempotent, cùng job parameters phù hợp |
| JDBC/DB writer | Ngừng gửi query mới; commit/rollback giao dịch còn mở, đóng connection | Transaction DB và kiểm tra trạng thái commit; upsert hoặc unique key |
| HTTP API làm giàu | Ngừng yêu cầu mới; timeout và cho request đang hoạt động hoàn tất | Retry có deadline, idempotency phía dịch vụ nhận |
| Kafka/stream consumer | Ngừng poll hợp lý, xử lý batch đã nhận, commit offset theo kết quả an toàn | Broker giữ event chưa commit, tracking offset liên tục, sink chống duplicate |
| Stateful streaming engine | Chốt checkpoint/state theo quy tắc engine, đóng operator/sink | Phục hồi từ checkpoint và replay nguồn; xử lý late event |
| Hệ thống phân tán | Dừng phân công mới, drain và bàn giao partition/worker | Durable checkpoint, ownership/version, retry chống trùng |

Với **Spring Batch**, “yêu cầu dừng” được điều phối theo cơ chế job/step và thường có tính hợp tác; không giả định mọi reader hay writer sẽ dừng ngay lập tức. Trạng thái job bị dừng, thất bại hoặc bỏ qua vĩnh viễn có ý nghĩa vận hành khác nhau. Đừng tùy tiện đánh dấu job hoàn tất hoặc bỏ qua khi dữ liệu chưa được đối soát.

Với **streaming**, một tiến trình bị kill không có khả năng “drain hoàn toàn” các sự kiện vô hạn; mục tiêu thực tế là **dừng nhận việc mới, chốt checkpoint nhất quán và để worker khác tiếp quản**, không phải xử lý đến “hết nguồn”.

## 14. Những lỗi triển khai thường gặp

1. **Gọi `shutdown()` rồi lập tức đóng DB pool:** Worker cũ vẫn chạy và không còn connection để ghi.
2. **Tin `shutdownNow()` giết thread tức thì:** Task không hợp tác vẫn có thể tiếp tục, khiến quy trình dừng quá hạn.
3. **Ack offset trước khi writer commit:** Crash có thể làm mất dữ liệu mà nguồn không phát lại.
4. **Không chống ghi trùng khi replay:** Crash sau commit trước ack làm dữ liệu nhân đôi.
5. **Chỉ xét executor queue:** Bỏ quên tác vụ đang chạy và buffer chưa flush trong writer hoặc broker.
6. **Bỏ qua timeout DB/API:** Dừng có kiểm soát có thể chờ vô hạn một lời gọi bị treo.
7. **Chỉ lưu checkpoint trong RAM:** Hard kill làm mất tiến độ hoặc không thể biết phần nào đã hoàn tất.
8. **Cho shutdown hook làm mọi việc nặng:** Hook không luôn chạy, có thể bị cắt bởi deadline hoặc chờ tài nguyên đã đóng.
9. **Không kiểm tra container signal/entrypoint:** Ứng dụng không nhận đúng yêu cầu dừng.
10. **Tự chuyển task chưa chạy sang “thành công”:** Danh sách `shutdownNow()` trả lại chưa được xử lý, phải được tái lập lịch nếu nghiệp vụ yêu cầu.
11. **Dùng `CompletableFuture.cancel(true)` như bảo đảm ngắt I/O:** Hủy trạng thái future không đồng nghĩa hủy tác vụ/side effect.
12. **Commit offset lớn nhất đã xong trong xử lý song song:** Có thể bỏ qua offset nhỏ hơn còn chưa hoàn tất.
13. **Không tính tính đúng khi đổi cấu hình dừng:** Tăng grace period có thể giảm lỗi nhưng không sửa được logic commit/ack sai.
14. **Chỉ nhìn process exit code:** Không đối soát số item, phiên bản output và trạng thái sink sau restart.

## 15. Bài tập thực hành

**Bài 1 — Hai kiểu shutdown:** Chạy `PipelineStopDemo` với `graceful` và `force`. Ghi số accepted, started, finished, interrupted, newWrites và số task chưa bắt đầu. Thử thời gian xử lý 50 ms, 500 ms, 2 giây; giải thích thay đổi.

**Bài 2 — Timeout và escalation:** Đổi deadline graceful thành 300 ms. Quan sát khi nào `shutdownNow()` được gọi và vì sao `terminated=true` không đồng nghĩa tất cả 15 item đã được ghi.

**Bài 3 — Task không đáp ứng interrupt:** Viết một task CPU-bound không kiểm tra cờ interrupt để thấy `shutdownNow()` không ép dừng ngay. Chỉ chạy trong môi trường thực hành có giới hạn thời gian và bảo đảm có cách kết thúc an toàn; sửa task để kiểm tra interrupt định kỳ.

**Bài 4 — Nguồn bền vững:** Thay map trong RAM bằng bảng DB có unique key `(tenant_id, event_id)`, kết hợp transaction và checkpoint của nguồn. Mô phỏng dừng tại ba thời điểm: trước commit, sau commit trước ack, sau ack. Đối soát không mất/ghi trùng dữ liệu.

**Bài 5 — Spring Batch:** Thiết kế một job đọc CSV, chuẩn hóa và ghi JDBC theo chunk. Gửi yêu cầu stop khi đang xử lý chunk thứ ba; xác định checkpoint, phần commit và cách restart. Giải thích vì sao xóa job metadata hoặc đổi job parameters tùy tiện có thể làm mất khả năng khôi phục chính xác.

**Bài 6 — Consumer offset song song:** Xử lý ba event offset 10, 11, 12, cố tình để 12 hoàn tất trước 11. Đặt chính sách chỉ commit contiguous prefix và chỉ ra offset an toàn tại mỗi thời điểm.

**Bài 7 — Dashboard dừng:** Tạo dashboard gồm `shutdown_state`, queue depth, in-flight, pending writes, checkpoint và escalation count. Mô phỏng writer bị treo và đề xuất ngưỡng cảnh báo trước thời điểm hard kill.

**Bài 8 — Rolling deployment:** Thiết kế ngân sách dừng 30 giây, phân bổ thời gian ngừng intake, drain, flush và escalation. Thử nghiệm dưới tải có API chậm và đối soát dữ liệu ở instance mới sau khi instance cũ dừng.

## Ghi nhớ

**Dừng có kiểm soát** là một quy trình bảo toàn trạng thái: **không nhận thêm → xử lý hoặc bàn giao phần đã nhận → commit/checkpoint đúng thứ tự → đóng tài nguyên** trong thời gian cho phép. **`shutdownNow()` và `cancel(true)` chỉ yêu cầu hủy theo cơ chế của Java**, không phải kết thúc tiến trình tức thì; **hard kill** có thể xảy ra mà không chạy bất kỳ dọn dẹp nào.

Với **DATA_PROCESSING**, mục tiêu vận hành không phải là “mọi thread đã chết”, mà là **mọi item đã được commit an toàn hoặc còn đường replay rõ ràng**, và kết quả sau restart vẫn khớp các bất biến của pipeline. Thiết kế idempotency, checkpoint bền vững, timeout, quan sát in-flight và đối soát dữ liệu ngay từ đầu mới giúp dừng, triển khai và khôi phục hệ thống đáng tin cậy.
