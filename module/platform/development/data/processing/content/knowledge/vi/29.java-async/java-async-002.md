# Quản lý `ExecutorService` và vòng đời nhóm luồng

Khi xử lý hàng nghìn bản ghi, đọc nhiều tệp hoặc gọi đồng thời các dịch vụ để làm giàu dữ liệu, một chương trình Java thường cần thực hiện nhiều công việc bất đồng bộ. `ExecutorService` giúp **tách việc gửi tác vụ khỏi việc tạo và quản lý luồng**, đồng thời cung cấp cơ chế chờ kết quả, hủy tác vụ và đóng nhóm luồng (thread pool) có kiểm soát.

Trong pipeline xử lý dữ liệu, quản lý vòng đời đặc biệt quan trọng: dừng nhận dữ liệu mới nhưng vẫn hoàn tất lô đang chạy, tránh bỏ sót kết quả, không để luồng tồn tại sau khi dịch vụ dừng, và tránh tạo quá nhiều tác vụ khiến bộ nhớ hoặc hệ thống phía sau bị quá tải.

## 1. Hiểu vai trò của `ExecutorService`

`ExecutorService` là giao diện mở rộng `Executor` trong `java.util.concurrent`. Thay vì tạo `new Thread(...)` cho mỗi công việc, ta gửi `Runnable` hoặc `Callable<T>` tới executor. Tùy cách cấu hình, executor phân phối công việc lên một số luồng, xếp hàng khi bận và quản lý vòng đời của các luồng đó.

| Thành phần | Vai trò | Điểm cần nhớ |
| --- | --- | --- |
| `Runnable` | Tác vụ không trả về kết quả | Phù hợp ghi log, gửi sự kiện, cập nhật trạng thái. |
| `Callable<T>` | Tác vụ trả về giá trị và có thể ném ngoại lệ | Phù hợp đọc, biến đổi hoặc tính toán một phần dữ liệu. |
| `execute(Runnable)` | Gửi tác vụ nhưng không nhận `Future` | Ngoại lệ không được truyền về luồng gửi tác vụ. |
| `submit(...)` | Gửi tác vụ và nhận `Future` | Có thể lấy kết quả, phát hiện lỗi hoặc yêu cầu hủy. |
| `Future<T>` | Đại diện cho kết quả của một tác vụ | `get()` chờ; `cancel(true)` **yêu cầu** ngắt nếu tác vụ đang chạy. |
| `ExecutorService` | Quản lý việc chạy tác vụ và vòng đời executor | Phải được đóng khi không còn sử dụng. |

Ví dụ, pipeline có thể gửi mỗi tệp đầu vào thành một `Callable<List<Record>>`, nhận kết quả qua `Future`, rồi hợp nhất các bản ghi. Số luồng thực thi và số tác vụ đang xếp hàng cần được kiểm soát riêng với tổng số bản ghi đầu vào.

> **Bất đồng bộ không đồng nghĩa với xử lý phân tán.** `ExecutorService` chạy các tác vụ trong cùng một tiến trình JVM. Nó không tự cung cấp hàng đợi bền vững, cơ chế khôi phục sau khi JVM chết hay bảo đảm xử lý đúng một lần.

## 2. Vòng đời: nhận việc, ngừng nhận việc và kết thúc

Một executor thông thường trải qua các trạng thái khái niệm sau:

```mermaid
flowchart TD
    A[RUNNING<br/>Nhận và thực thi tác vụ] -->|shutdown()| B[SHUTDOWN<br/>Không nhận tác vụ mới]
    A -->|shutdownNow()| C[STOP<br/>Cố gắng ngắt tác vụ đang chạy]
    B -->|shutdownNow()| C
    B -->|Tác vụ đã nhận hoàn thành| D[TERMINATED]
    C -->|Các luồng thực sự kết thúc| D
```

`RUNNING`, `SHUTDOWN`, `STOP` và `TERMINATED` mô tả vòng đời quen thuộc của `ThreadPoolExecutor`; các cách triển khai `ExecutorService` khác có thể quản lý nội bộ khác nhau, nhưng vẫn tuân theo hợp đồng đóng và kiểm tra trạng thái của giao diện.

| Phương thức | Tác động | Có đợi mọi tác vụ xong không? |
| --- | --- | --- |
| `shutdown()` | Ngừng nhận tác vụ mới; tác vụ đã nhận, kể cả đang chờ trong hàng đợi, vẫn được xử lý theo chính sách executor. | **Không**: trả về ngay. |
| `shutdownNow()` | Cố gắng ngắt tác vụ đang chạy, ngừng xử lý tác vụ chưa bắt đầu và trả về danh sách những `Runnable` còn chờ. | **Không**; việc ngắt không bảo đảm tác vụ dừng. |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc sau khi đã có yêu cầu đóng. | **Có giới hạn thời gian**; trả về `true` nếu đã kết thúc, `false` nếu hết hạn. |
| `isShutdown()` | Cho biết executor đã nhận yêu cầu đóng. | Không có nghĩa mọi tác vụ đã xong. |
| `isTerminated()` | Cho biết mọi tác vụ đã thực sự kết thúc sau khi đóng. | Là kiểm tra trạng thái, không chờ. |

Ba tình huống dễ nhầm:

1. Gọi `shutdown()` xong **không có nghĩa** các phép ghi cơ sở dữ liệu, biến đổi hay tổng hợp đã hoàn tất.
2. Gọi `awaitTermination()` trên executor vẫn đang nhận việc thường chỉ chờ đến khi hết hạn; cần chủ động gọi `shutdown()` hoặc `shutdownNow()` trước.
3. `shutdownNow()` dùng cơ chế ngắt (interrupt) theo nỗ lực tốt nhất. Tác vụ không hợp tác với tín hiệu ngắt, hoặc đang gọi một API không phản hồi với interrupt, có thể tiếp tục chạy.

Sau khi `shutdown()` hoặc `shutdownNow()`, việc gửi tác vụ mới không còn được chấp nhận theo hợp đồng của `ExecutorService`. Với chính sách từ chối mặc định, chương trình nhận `RejectedExecutionException`; chính sách tùy chỉnh có thể xử lý khác.

## 3. Ví dụ hoàn chỉnh: gửi tác vụ, lấy kết quả và đóng an toàn

Ví dụ sau mô phỏng bước chuẩn hóa dữ liệu từ ba dòng đầu vào. Mã dùng API phổ biến có từ Java 8, chạy được trên Java 17 trở lên.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ExecutorLifecycleDemo {

    static String normalize(String value) {
        return value.trim().toUpperCase(Locale.ROOT);
    }

    static void stopPool(ExecutorService pool) {
        pool.shutdown(); // Ngừng nhận việc; cho phép việc đã nhận hoàn thành.

        try {
            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                // Quá hạn: yêu cầu ngắt và thu hồi tác vụ chưa khởi chạy.
                List<Runnable> pending = pool.shutdownNow();
                System.err.println("Tác vụ chưa bắt đầu: " + pending.size());

                if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Pool vẫn chưa kết thúc; cần kiểm tra tác vụ bị kẹt");
                }
            }
        } catch (InterruptedException e) {
            // Luồng điều phối bị ngắt: yêu cầu dừng và phục hồi cờ interrupt.
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);
        List<Future<String>> futures = new ArrayList<>();

        try {
            for (String value : List.of("  ha noi  ", "  hue ", "  da nang ")) {
                futures.add(pool.submit(() -> normalize(value)));
            }

            for (Future<String> future : futures) {
                try {
                    System.out.println(future.get());
                } catch (ExecutionException e) {
                    System.err.println("Chuẩn hóa thất bại: " + e.getCause());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        } finally {
            // Có lỗi trong bước gửi/lấy kết quả vẫn phải giải phóng pool.
            stopPool(pool);
        }
    }
}
```

Kết quả dự kiến (với đầu vào ở ví dụ):

```text
HA NOI
HUE
DA NANG
```

Điểm cần rút ra từ ví dụ:

- `submit()` trả về ngay một `Future`; `future.get()` mới chờ để lấy kết quả hoặc nhận lỗi của tác vụ.
- `Future.get()` ném `ExecutionException` khi tác vụ thất bại; nguyên nhân gốc nằm ở `getCause()`. `CancellationException` có thể xuất hiện nếu tương lai bị hủy.
- `finally` bảo đảm yêu cầu đóng executor ngay cả khi khối xử lý gặp lỗi. Thời gian chờ cần được thiết kế theo yêu cầu dừng dịch vụ thực tế.
- Sau lần chờ đầu hết hạn, các tác vụ chưa chạy do `shutdownNow()` trả về cần được đối soát nếu nghiệp vụ yêu cầu không mất dữ liệu.

Nếu ứng dụng dùng Java 21 trở lên, `ExecutorService` triển khai `AutoCloseable` và có thể viết `try (ExecutorService pool = ...) { ... }`. `close()` yêu cầu đóng có trật tự và chờ executor kết thúc; nó **không thay thế** chính sách timeout và xử lý tác vụ bị kẹt khi hệ thống cần thời hạn dừng rõ ràng.

## 4. Lựa chọn loại executor theo công việc

| Cách tạo | Phù hợp với | Cần lưu ý |
| --- | --- | --- |
| `Executors.newFixedThreadPool(n)` | Giới hạn số luồng làm việc đồng thời, nhất là tác vụ CPU. | Hàng đợi mặc định không giới hạn dung lượng thực tế; producer quá nhanh có thể gây áp lực bộ nhớ. |
| `Executors.newSingleThreadExecutor()` | Cần xử lý tuần tự một luồng theo thứ tự gửi. | Hàng đợi có thể tăng nếu tốc độ gửi lớn hơn tốc độ xử lý. |
| `Executors.newCachedThreadPool()` | Tác vụ ngắn, không đều, khối lượng đã được kiểm soát từ ngoài. | Có thể tạo rất nhiều luồng khi lượng yêu cầu tăng đột biến. |
| `Executors.newScheduledThreadPool(n)` | Chạy công việc sau một khoảng trễ hoặc định kỳ. | Cần tránh chạy chồng lịch hoặc tác vụ định kỳ kéo dài ngoài dự kiến. |
| `Executors.newWorkStealingPool(n)` | Chia công việc tính toán thành nhiều tác vụ độc lập. | Dùng cơ chế work stealing; không dựa vào thứ tự thực thi. |
| `Executors.newVirtualThreadPerTaskExecutor()` (Java 21+) | Nhiều thao tác chờ I/O, chẳng hạn gọi HTTP hoặc JDBC. | Tạo virtual thread cho mỗi tác vụ; vẫn phải giới hạn mức tải lên DB/API và các tài nguyên phía sau. |

**Chọn theo loại tải:** Tác vụ tính toán CPU nặng thường bắt đầu với mức song song gần số lõi khả dụng, rồi đo thực tế. Tác vụ chờ I/O có thể cần mức đồng thời cao hơn, nhưng phải dựa trên giới hạn kết nối, độ trễ, quota API và bộ nhớ. Virtual thread giúp giảm chi phí giữ nhiều luồng đang chờ, không làm một phép tính CPU tự chạy nhanh hơn.

## 5. Kiểm soát hàng đợi và quá tải bằng `ThreadPoolExecutor`

Một sai lầm phổ biến trong xử lý dữ liệu là giới hạn *số luồng* nhưng gửi toàn bộ hàng triệu bản ghi vào executor. Với `newFixedThreadPool`, số luồng được giới hạn nhưng hàng đợi mặc định có thể tiếp tục tăng. Để ràng buộc tổng số công việc tồn đọng, sử dụng hàng đợi có dung lượng cố định và một chính sách xử lý khi đầy.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,                       // corePoolSize
    4,                       // maximumPoolSize
    30, TimeUnit.SECONDS,    // Thời gian sống của luồng dư
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);

try {
    for (String record : records) { // records: nguồn dữ liệu của ứng dụng
        pool.execute(() -> process(record));
    }
} finally {
    stopPool(pool); // Hàm đóng pool đã định nghĩa ở ví dụ trên.
}
```

Ở đây, executor giữ tối đa 100 tác vụ **đang chờ trong hàng đợi**, còn các tác vụ đang chạy nằm ngoài hàng đợi. Khi tất cả luồng bận và hàng đợi đầy, pool có thể mở rộng từ 2 lên tối đa 4 luồng; sau đó `CallerRunsPolicy` thường buộc **luồng gửi tác vụ tự thực thi** công việc mới. Việc gửi dữ liệu vì thế chậm lại và hình thành backpressure đơn giản. Với các ứng dụng không được phép để luồng tiếp nhận yêu cầu bị chặn, có thể chọn `AbortPolicy` (ném `RejectedExecutionException`) và chủ động trả lỗi hoặc lên lịch thử lại.

`CallerRunsPolicy` sẽ **bỏ qua tác vụ khi executor đã shutdown**. Do đó phải có quy trình ngừng producer trước khi đóng pool, không dùng chính sách này như một cam kết rằng mọi tác vụ chắc chắn được nhận.

Giới hạn hàng đợi cũng không thay thế giới hạn dữ liệu trong từng tác vụ. Một tác vụ giữ toàn bộ tệp nhiều GB vẫn có thể làm cạn bộ nhớ dù hàng đợi nhỏ; nên chia thành batch phù hợp, giới hạn lượng bản ghi trong bộ nhớ và tránh tạo lượng lớn `Future` chưa được thu gom.

## 6. Xử lý lỗi, hủy tác vụ và tín hiệu ngắt

Tác vụ bất đồng bộ có ba kết cục quan trọng: hoàn tất thành công, thất bại bởi ngoại lệ hoặc bị hủy. `Future.isDone()` trả về `true` cho **cả ba** kết cục; không thể dùng một mình nó để kết luận thành công.

Với `submit()`, ngoại lệ của `Callable`/`Runnable` được giữ trong `Future`: phải gọi `get()` hoặc có cơ chế ghi nhận lỗi riêng. Nếu bỏ quên `Future`, chương trình có thể không nhìn thấy lỗi tác vụ. Với `execute()`, ngoại lệ không được trả về qua `Future`; cần cấu hình quan sát lỗi phù hợp cho loại executor đang dùng.

`Future.cancel(true)` yêu cầu hủy và có thể ngắt luồng đang chạy. Muốn tác vụ phản ứng với `shutdownNow()` hay `cancel(true)`, mã thực thi phải hợp tác với interrupt:

```java
Runnable worker = () -> {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            // Mô phỏng chờ thêm một phần dữ liệu từ nguồn đầu vào.
            TimeUnit.MILLISECONDS.sleep(200);
        } catch (InterruptedException e) {
            // sleep() xóa cờ interrupt khi ném ngoại lệ: khôi phục rồi thoát.
            Thread.currentThread().interrupt();
            return;
        }
    }
};
```

Với phép tính CPU dài, hãy kiểm tra `Thread.currentThread().isInterrupted()` tại những điểm hợp lý; với I/O, cần hiểu rõ API bên dưới có hỗ trợ hủy, timeout hoặc đóng kết nối hay không. Không nuốt `InterruptedException` rồi tiếp tục vòng lặp vô hạn. Cũng không dùng `Thread.stop()` để cưỡng bức dừng tác vụ.

Khi một phần pipeline thất bại, cần xác định rõ chính sách: bỏ qua bản ghi hỏng có ghi nhận, thử lại với giới hạn, hủy cả lô, hay chuyển bản ghi vào hàng đợi lỗi. `shutdownNow()` không hoàn tác những thao tác đã ghi xuống DB hay gửi ra ngoài; nếu cần chạy lại, thiết kế tác vụ idempotent hoặc có checkpoint/đối soát để giảm nguy cơ xử lý trùng hay mất dữ liệu.

## 7. Thu kết quả và tránh chặn pipeline vô ích

Trong ví dụ ban đầu, duyệt `Future` theo thứ tự gửi khiến luồng điều phối có thể phải chờ một tác vụ chậm, dù nhiều tác vụ phía sau đã hoàn thành. Khi kết quả độc lập và không cần giữ thứ tự, `ExecutorCompletionService` cho phép lấy kết quả **theo thứ tự hoàn thành**:

```java
ExecutorCompletionService<String> completed =
    new ExecutorCompletionService<>(pool);

for (String record : records) {
    completed.submit(() -> normalize(record));
}

for (int i = 0; i < records.size(); i++) {
    Future<String> finished = completed.take(); // Chờ một tác vụ hoàn thành.
    String result = finished.get();               // Có thể ném ExecutionException.
    consume(result);
}
```

Đoạn minh họa giả định `pool` đang chạy, `records` có kích thước xác định và caller xử lý `InterruptedException`/`ExecutionException` cũng như đóng pool ở tầng bao ngoài. Khi số tác vụ rất lớn, cần giới hạn số tác vụ đang gửi và đang chờ kết quả; `CompletionService` tự nó không đặt giới hạn hàng đợi. Nếu đầu ra cần giữ đúng thứ tự, gắn chỉ số/ID với bản ghi và sắp xếp hoặc ghép lại trước khi ghi kết quả.

## 8. Quy trình dừng dịch vụ xử lý dữ liệu

Trong một dịch vụ có producer, worker và nơi ghi kết quả, thứ tự dừng quan trọng không kém cách tạo thread pool:

1. **Ngừng nhận dữ liệu mới** từ API, timer hoặc nguồn streaming; đánh dấu dịch vụ đang dừng để producer không gửi thêm tác vụ.
2. **Kết thúc công việc đang gửi dở** và yêu cầu `shutdown()` đối với executor sở hữu bởi dịch vụ đó.
3. **Chờ có giới hạn** với `awaitTermination()`; đồng thời quan sát số tác vụ đang chạy, độ dài hàng đợi và thời gian xử lý.
4. **Xử lý quá hạn**: yêu cầu `shutdownNow()` nếu chính sách cho phép, ghi nhận tác vụ chưa khởi chạy và các công việc có thể đã thực hiện một phần.
5. **Đối soát kết quả**: xác nhận các batch đã commit/checkpoint, lưu công việc cần thử lại rồi mới đóng các tài nguyên liên quan (kết nối, file, client) khi chúng không còn được worker sử dụng.

Đối với chương trình chạy lâu dài, không tạo và đóng executor cho từng bản ghi; thường tạo một executor cho phạm vi có chủ sở hữu rõ ràng (dịch vụ, job hoặc batch) rồi đóng đúng khi phạm vi đó kết thúc. Nếu executor được chia sẻ giữa nhiều thành phần, chỉ thành phần sở hữu vòng đời mới được phép shutdown.

Các dấu hiệu nên theo dõi trong vận hành gồm số tác vụ gửi vào/hoàn thành/thất bại/bị từ chối, thời gian nằm trong hàng đợi, thời gian chạy, số luồng đang hoạt động và trạng thái shutdown. `ThreadPoolExecutor.getActiveCount()` hay `getQueue().size()` chỉ là số đo gần đúng tại thời điểm lấy mẫu, nên kết hợp với các bộ đếm ứng dụng và log chứa ID của batch/tác vụ.

## 9. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tạo executor rồi không gọi `shutdown()`/`close()` | Luồng còn sống, tiến trình khó kết thúc hoặc rò rỉ tài nguyên | Định nghĩa rõ chủ sở hữu và đóng trong `finally` hoặc lúc dừng dịch vụ. |
| Cho rằng `shutdown()` đồng nghĩa đã xong việc | Mất dữ liệu chưa được ghi xong | Chờ `awaitTermination()`, lấy kết quả và đối soát các batch. |
| Dùng pool cố định nhưng gửi tác vụ không giới hạn | Hàng đợi phình to, tốn bộ nhớ | Dùng queue có giới hạn, batch, backpressure và giám sát. |
| Bỏ qua `Future.get()` | Lỗi trong tác vụ `submit()` bị bỏ sót | Thu kết quả hoặc xử lý lỗi qua cơ chế quan sát được. |
| Nuốt `InterruptedException` | Shutdown kéo dài hoặc không kết thúc | Khôi phục cờ interrupt, thoát tác vụ hoặc truyền tín hiệu lên caller. |
| Dùng `shutdownNow()` như một lệnh dừng tuyệt đối | Tác vụ vẫn có thể chạy, tác dụng phụ không được rollback | Thiết kế tác vụ có khả năng hủy, timeout và checkpoint. |
| Đóng pool dùng chung từ một tác vụ con | Các thành phần khác bị từ chối gửi việc | Tập trung quyền sở hữu và quản lý vòng đời ở tầng ứng dụng. |

**Ghi nhớ:** Để một pipeline Java bất đồng bộ hoạt động ổn định, cần đồng thời quản lý *bao nhiêu tác vụ được nhận*, *bao nhiêu tác vụ chạy hoặc xếp hàng*, *lỗi và kết quả được thu thập ra sao*, và *khi nào executor thực sự kết thúc*. `ExecutorService` cung cấp các công cụ cho việc đó; chính sách backpressure, hủy, retry và đối soát phải được thiết kế theo yêu cầu dữ liệu của ứng dụng.
