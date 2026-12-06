# Thu kết quả theo thứ tự hoàn tất và xử lý hết thời hạn

Khi một ứng dụng gửi nhiều tác vụ độc lập tới thread pool, thời gian hoàn thành của chúng thường khác nhau. Nếu đọc `Future` theo đúng thứ tự submit, một tác vụ chậm ở đầu danh sách có thể giữ kết quả của các tác vụ đã xong ở phía sau. Java 5 cung cấp `CompletionService` và `ExecutorCompletionService` để nhận `Future` theo thứ tự hoàn tất, kết hợp với timeout để giới hạn thời gian chờ của cả nhóm công việc.

Bài thực hành xây dựng một bộ tổng hợp kết quả: submit nhiều `Callable`, xử lý ngay kết quả nào hoàn thành trước, ghi nhận lỗi riêng của từng tác vụ, dừng chờ khi hết deadline chung và hủy những tác vụ còn chạy. Đây là cách dùng còn phù hợp trong Java hiện đại; các ví dụ dùng cú pháp và API nền tảng Java 5 như `ExecutorService`, `Future`, `CompletionService`, `TimeUnit` và `System.nanoTime()`.

## 1. Bài toán: nhiều tác vụ, một deadline chung

Giả sử một endpoint cần lấy dữ liệu từ ba nguồn độc lập:

- Thông tin hồ sơ.
- Báo cáo tổng hợp.
- Trạng thái lưu trữ.

Mỗi nguồn được xử lý bởi một `Callable`. Tác vụ có thể hoàn thành theo thứ tự khác thứ tự submit. Ứng dụng muốn:

1. Nhận kết quả ngay khi từng tác vụ hoàn tất.
2. Không để một tác vụ chậm chặn việc xử lý kết quả nhanh hơn.
3. Ghi nhận lỗi của từng tác vụ mà vẫn tiếp tục thu kết quả còn lại.
4. Giới hạn tổng thời gian chờ cho cả nhóm.
5. Khi hết thời hạn, hủy các tác vụ còn chưa hoàn tất và giải phóng executor có trật tự.

Ví dụ minh họa:

```text
Submit:   archive(1200 ms), profile(200 ms), report(650 ms)
                 |                |              |
                 +----------------+--------------+
                                  |
                                  v
Completion order: profile -> report -> deadline
                  result     failure   archive cancelled
```

Nếu ứng dụng gọi `get()` trên Future theo thứ tự submit, nó phải chờ archive trước, dù profile có thể đã hoàn tất từ lâu. `CompletionService` giải quyết việc lấy kết quả theo thứ tự hoàn tất.

## 2. Future theo thứ tự submit có thể gây head-of-line blocking

`ExecutorService.submit()` trả về một `Future` cho mỗi tác vụ. Cách thông thường là lưu các Future rồi đọc lần lượt:

```java
List<Future<String>> futures =
        new ArrayList<Future<String>>();

futures.add(executor.submit(slowTask));
futures.add(executor.submit(fastTask));

String first = futures.get(0).get();
String second = futures.get(1).get();
```

Nếu `slowTask` mất vài giây nhưng `fastTask` hoàn tất sau vài millisecond, lời gọi `get()` đầu tiên vẫn chờ tác vụ chậm. Kết quả nhanh đã sẵn sàng nhưng chưa được xử lý.

Hiện tượng này thường được gọi là head-of-line blocking ở tầng thu kết quả. Nó không có nghĩa thread pool không chạy song song; các worker vẫn có thể hoàn thành tác vụ độc lập. Vấn đề nằm ở cách consumer chọn Future để chờ.

Đọc Future theo thứ tự submit vẫn phù hợp khi thứ tự đầu ra là yêu cầu bắt buộc. Nếu cần xử lý kết quả ngay khi có, nên dùng CompletionService rồi tự sắp xếp lại theo index nếu đầu ra cuối cùng cần thứ tự ban đầu.

## 3. CompletionService và ExecutorCompletionService

`CompletionService<V>` là abstraction kết hợp cơ chế submit task với một hàng đợi chứa các Future đã hoàn tất:

| API | Công dụng |
| --- | --- |
| `submit(Callable<V>)` | Submit tác vụ và nhận Future đại diện |
| `submit(Runnable, V result)` | Submit Runnable cùng giá trị kết quả cố định |
| `take()` | Chờ vô hạn cho tới khi có Future hoàn tất |
| `poll()` | Lấy Future đã hoàn tất nếu có ngay; nếu chưa có thì trả null |
| `poll(timeout, unit)` | Chờ tối đa khoảng thời gian chỉ định; hết thời gian không có kết quả thì trả null |

`ExecutorCompletionService<V>` là implementation chuẩn, nhận một `Executor` hoặc `ExecutorService` trong constructor:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
CompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

Future<String> submitted = completion.submit(task);
Future<String> finished = completion.take();
String value = finished.get();
```

Future trả về từ `submit()` là handle để theo dõi, hủy hoặc kiểm tra tác vụ đã submit. Future được lấy từ `take()`/`poll()` là một trong các Future đó, được chuyển tới consumer khi tác vụ tương ứng hoàn tất.

`take()` và `poll()` không trả trực tiếp giá trị nghiệp vụ. Chúng trả về `Future<V>`; consumer gọi `get()` để lấy kết quả hoặc nhận exception của tác vụ.

## 4. Thế nào là thứ tự hoàn tất?

CompletionService đưa Future vào completion queue khi computation kết thúc bình thường hoặc exceptional. Future bị cancel cũng chuyển sang trạng thái done; việc consumer nhận được completion notification còn phụ thuộc executor xử lý wrapper tương ứng. Vì vậy, luôn giữ danh sách Future gốc để quản lý cancel và cleanup, không dùng completion queue làm nơi lưu duy nhất các handle.

Điều này có các hệ quả:

- Tác vụ hoàn tất sớm thường được xử lý trước tác vụ hoàn tất muộn.
- Tác vụ thất bại vẫn xuất hiện trong completion queue; lỗi được đọc qua `Future.get()`.
- Future bị hủy có thể được nhận qua completion queue và `get()` sẽ ném `CancellationException`; không dựa vào queue để thay thế danh sách Future gốc khi cleanup.
- Nếu nhiều tác vụ hoàn tất gần như đồng thời, không nên dựa vào thứ tự tuyệt đối giữa chúng cho logic nghiệp vụ.
- Completion order không bảo đảm bằng thứ tự submit và cũng không phải cam kết về thứ tự byte hoặc thời điểm vật lý chính xác giữa các CPU.

Nếu cần thứ tự gốc, gắn index hoặc task ID vào kết quả, thu theo completion order rồi đặt kết quả vào vị trí tương ứng sau khi nhận được.

## 5. Chọn take, poll hay poll có timeout

Ba cách nhận kết quả phục vụ ba chính sách khác nhau:

| Method | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `take()` | Chờ cho tới khi có một completion | Muốn chờ mọi tác vụ và không có deadline |
| `poll()` | Kiểm tra queue ngay, không chờ | Event loop đã có tín hiệu khác để tiếp tục |
| `poll(timeout, unit)` | Chờ tối đa thời lượng chỉ định | Cần giới hạn thời gian chờ |

Ví dụ `poll()`:

```java
Future<Result> finished = completion.poll();
if (finished != null) {
    Result result = finished.get();
    process(result);
}
```

Ví dụ `poll()` có timeout:

```java
Future<Result> finished =
        completion.poll(500L, TimeUnit.MILLISECONDS);

if (finished == null) {
    System.out.println("Chua co tac vu hoan tat trong 500 ms");
} else {
    process(finished.get());
}
```

`poll(timeout, unit)` có thể ném `InterruptedException`. Khi thread điều phối bị interrupt, ứng dụng cần hủy hoặc chuyển giao các tác vụ còn lại theo policy, khôi phục interrupt status nếu không truyền exception đi tiếp, và không âm thầm coi interrupt là timeout thông thường.

## 6. Deadline của một tác vụ và deadline của cả nhóm

Đây là hai giới hạn khác nhau:

- **Timeout từng Future:** `future.get(timeout, unit)` giới hạn thời gian một lần chờ Future đó.
- **Deadline chung:** tổng thời gian từ lúc bắt đầu điều phối đến lúc dừng chờ cả nhóm.

Nếu lần lượt gọi `get(1, SECONDS)` cho năm Future, mỗi lần có thể chờ gần một giây. Tổng thời gian có thể gần năm giây. Đó không phải deadline một giây cho cả nhóm.

Để giới hạn toàn bộ nhóm, tính thời gian còn lại từ một mốc bắt đầu duy nhất:

```java
long timeoutNanos = TimeUnit.SECONDS.toNanos(2L);
long startedAt = System.nanoTime();

while (hasMoreResults()) {
    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;
    if (remaining < 0L) {
        remaining = 0L;
    }

    Future<Result> finished =
            completion.poll(remaining, TimeUnit.NANOSECONDS);
    if (finished == null) {
        break;
    }
    process(finished.get());
}
```

`System.nanoTime()` có từ Java 5 và phù hợp để đo thời lượng đơn điệu. Không dùng `currentTimeMillis()` để tính deadline tương đối vì wall clock có thể được điều chỉnh.

Mốc bắt đầu cần được đặt đúng theo yêu cầu. Nếu deadline bao gồm cả thời gian submit, lấy mốc trước vòng submit. Nếu chỉ giới hạn giai đoạn thu kết quả, lấy mốc sau khi submit xong và ghi rõ semantics đó cho người gọi.

## 7. Vì sao phải tính lại thời gian còn lại?

Không truyền lại toàn bộ timeout ban đầu ở mỗi vòng lặp. Nếu mỗi lần chờ dùng lại hai giây, ba completion liên tiếp có thể kéo tổng thời gian chờ lên gần sáu giây.

Mẫu đúng:

```java
long startedAt = System.nanoTime();
long timeoutNanos = TimeUnit.SECONDS.toNanos(2L);

while (received < expected) {
    long elapsed = System.nanoTime() - startedAt;
    long remaining = timeoutNanos - elapsed;

    if (remaining < 0L) {
        remaining = 0L;
    }

    Future<Result> future =
            completion.poll(remaining, TimeUnit.NANOSECONDS);

    if (future == null) {
        break;
    }
    received++;
    consume(future);
}
```

Khi `remaining` bằng 0, `poll(0, NANOSECONDS)` vẫn có thể lấy một completion đã nằm sẵn trong queue. Nếu queue rỗng, nó trả về ngay. Điều này cho phép xử lý kết quả đã hoàn tất đúng vào thời điểm consumer kiểm tra mà không tiếp tục chờ thêm.

Dùng phép trừ `System.nanoTime() - startedAt` thay vì so sánh hai mốc tuyệt đối. Với khoảng đo thực tế nhỏ hơn giới hạn của `long`, idiom phép trừ vẫn xử lý được trường hợp counter wrap quanh.

## 8. Ví dụ hoàn chỉnh: thu kết quả theo completion order

Ví dụ sau dùng ba tác vụ có thời gian xử lý khác nhau. Tác vụ report cố ý thất bại để minh họa cách đọc `ExecutionException`; tác vụ archive chậm hơn deadline nên bị yêu cầu hủy:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class CompletionOrderExample {

    private CompletionOrderExample() {
    }

    private static final class TaskResult {
        private final String taskId;
        private final String value;
        private final long elapsedNanos;

        TaskResult(String taskId, String value, long elapsedNanos) {
            this.taskId = taskId;
            this.value = value;
            this.elapsedNanos = elapsedNanos;
        }

        public String getTaskId() {
            return taskId;
        }

        public String getValue() {
            return value;
        }

        public long getElapsedNanos() {
            return elapsedNanos;
        }
    }

    private static final class Work implements Callable<TaskResult> {
        private final String taskId;
        private final long delayMillis;
        private final boolean fail;

        Work(String taskId, long delayMillis, boolean fail) {
            this.taskId = taskId;
            this.delayMillis = delayMillis;
            this.fail = fail;
        }

        public TaskResult call() throws Exception {
            long startedAt = System.nanoTime();
            TimeUnit.MILLISECONDS.sleep(delayMillis);

            if (fail) {
                throw new IllegalStateException(
                        "Nguon du lieu loi: " + taskId);
            }

            long elapsed = System.nanoTime() - startedAt;
            return new TaskResult(
                    taskId, "result-" + taskId, elapsed);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        CompletionService<TaskResult> completion =
                new ExecutorCompletionService<TaskResult>(executor);
        List<Future<TaskResult>> submitted =
                new ArrayList<Future<TaskResult>>();

        long timeoutNanos = TimeUnit.MILLISECONDS.toNanos(900L);
        long startedAt = System.nanoTime();
        boolean allObserved = false;

        try {
            // Deadline bat dau truoc submit, nen bao gom ca thoi gian submit.
            submitted.add(completion.submit(
                    new Work("archive", 1200L, false)));
            submitted.add(completion.submit(
                    new Work("profile", 200L, false)));
            submitted.add(completion.submit(
                    new Work("report", 650L, true)));

            int received = 0;
            while (received < submitted.size()) {
                long elapsed = System.nanoTime() - startedAt;
                long remaining = timeoutNanos - elapsed;
                if (remaining < 0L) {
                    remaining = 0L;
                }

                Future<TaskResult> finished =
                        completion.poll(
                                remaining, TimeUnit.NANOSECONDS);

                if (finished == null) {
                    System.out.println("Da het deadline chung.");
                    break;
                }

                received++;
                try {
                    TaskResult result = finished.get();
                    System.out.println(
                            "Hoan tat: " + result.getTaskId()
                            + ", value=" + result.getValue()
                            + ", elapsedNs=" + result.getElapsedNanos());
                } catch (ExecutionException e) {
                    System.out.println(
                            "Tac vu that bai: " + e.getCause());
                } catch (CancellationException e) {
                    System.out.println("Tac vu da bi huy.");
                }
            }

            allObserved = received == submitted.size();
            if (!allObserved) {
                cancelUnfinished(submitted);
            }
        } catch (InterruptedException e) {
            cancelUnfinished(submitted);
            Thread.currentThread().interrupt();
            throw e;
        } finally {
            if (!allObserved) {
                cancelUnfinished(submitted);
            }
            stopExecutor(executor);
        }
    }

    private static void cancelUnfinished(
            List<Future<TaskResult>> futures) {
        for (Future<TaskResult> future : futures) {
            if (!future.isDone()) {
                future.cancel(true);
            }
        }
    }

    private static void stopExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(1L, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(1L, TimeUnit.SECONDS)) {
                    System.err.println(
                            "Executor chua dung sau thoi gian cho.");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Kết quả minh họa thường có profile hoàn tất trước, report xuất hiện như một completion thất bại, sau đó deadline hết trước khi archive hoàn thành. Thời gian thực tế có thể khác do scheduler và tải máy; không dùng các con số delay trong ví dụ như một cam kết thời gian.

Các điểm cần chú ý:

- Danh sách `submitted` giữ mọi Future để có thể hủy tác vụ chưa xong.
- CompletionService chỉ quyết định thứ tự lấy Future; `get()` vẫn là nơi lấy kết quả hoặc nhận exception.
- `received` tăng cả khi tác vụ thành công lẫn thất bại, vì cả hai đều là completion đã được quan sát.
- Khi `poll()` trả null, consumer đã hết thời gian chờ của deadline chung.
- `cancel(true)` yêu cầu interrupt tác vụ đang thực hiện; task cần hợp tác với interruption.
- Executor được shutdown và chờ có giới hạn; nếu không dừng, `shutdownNow()` được yêu cầu như bước cuối.

## 9. Xử lý lỗi của từng tác vụ

CompletionService không tự chuyển exception thành kết quả thành công. Nếu `Callable.call()` ném exception, Future tương ứng vẫn được đưa vào completion queue. Khi consumer gọi `get()`, nó nhận `ExecutionException`; nguyên nhân gốc nằm trong `getCause()`.

Các trường hợp chính:

| Trường hợp | `Future.get()` |
| --- | --- |
| Tác vụ hoàn tất bình thường | Trả về giá trị V |
| Tác vụ ném exception | Ném `ExecutionException` |
| Future đã bị hủy | Ném `CancellationException` |
| Chờ bằng `get(timeout, unit)` hết thời gian | Ném `TimeoutException` |
| Thread gọi get bị interrupt | Ném `InterruptedException` |

Trong consumer, quyết định rõ policy:

- **Partial success:** giữ kết quả thành công và ghi nhận lỗi của từng nguồn.
- **Fail fast:** khi một lỗi làm kết quả tổng thể vô nghĩa, hủy các tác vụ còn lại và trả lỗi.
- **Retry có giới hạn:** chỉ retry lỗi tạm thời, trong deadline còn lại và có giới hạn số lần.
- **Fallback:** dùng nguồn dự phòng nếu policy cho phép và vẫn còn thời gian.

Không retry vô hạn hoặc tạo một timeout mới cho mỗi lần retry. Mọi lần thử phải dùng phần ngân sách thời gian còn lại của deadline chung.

## 10. Timeout không tự hủy tác vụ

Một lỗi phổ biến là nghĩ rằng `poll(timeout, unit)` hoặc `Future.get(timeout, unit)` hết thời gian sẽ tự dừng computation. Thực tế:

- `poll(timeout, unit)` chỉ giới hạn thời gian consumer chờ completion queue.
- `Future.get(timeout, unit)` chỉ giới hạn thời gian thread chờ kết quả Future.
- `TimeoutException` không tự gọi `cancel()`.
- Tác vụ vẫn có thể tiếp tục chạy trong executor sau khi caller ngừng chờ.

Khi hết deadline, ứng dụng phải quyết định hủy:

```java
for (Future<?> future : futures) {
    if (!future.isDone()) {
        future.cancel(true);
    }
}
```

`cancel(true)` cố gắng interrupt thread đang thực hiện tác vụ. Đây là yêu cầu hủy có tính hợp tác, không phải cơ chế cưỡng bức dừng thread. Task phải kiểm tra interrupt hoặc gọi API blocking có thể bị interrupt, giải phóng tài nguyên trong `finally` và không nuốt `InterruptedException`.

Nếu task gọi thư viện không hỗ trợ interruption hoặc mắc kẹt trong I/O không có timeout, nó có thể tiếp tục chạy dù Future đã bị cancel. Hãy cấu hình timeout ở tầng I/O/client tương ứng và thiết kế task có điểm dừng hợp tác.

## 11. Xử lý InterruptedException đúng cách

`take()`, `poll(timeout, unit)`, `Future.get()` và `ExecutorService.awaitTermination()` có thể ném `InterruptedException`. Interrupt thường có nghĩa thread điều phối cần dừng hoặc nhường quyền kiểm soát.

Nếu method hiện tại có thể truyền exception lên caller, khai báo `throws InterruptedException`. Nếu phải xử lý tại chỗ và không truyền đi tiếp, khôi phục interrupt status:

```java
try {
    Future<Result> completed = completion.take();
    consume(completed);
} catch (InterruptedException e) {
    cancelUnfinished(futures);
    Thread.currentThread().interrupt();
    return;
}
```

Không bắt `InterruptedException` rồi bỏ qua. Khi exception được ném, interrupt status thường đã bị clear; gọi `Thread.currentThread().interrupt()` khôi phục tín hiệu cho tầng gọi tiếp theo.

Trong một server, không nên tự ý nuốt interrupt của thread điều phối dùng chung. Hãy xác định owner của lifecycle và chuyển tín hiệu dừng tới component quản lý request hoặc worker.

## 12. Quản lý vòng đời ExecutorService

`CompletionService` không sở hữu lifecycle của executor được truyền vào constructor. Ứng dụng vẫn phải shutdown executor:

| Method | Ý nghĩa |
| --- | --- |
| `shutdown()` | Ngừng nhận task mới, tiếp tục chạy task đã submit |
| `shutdownNow()` | Cố gắng dừng task đang chạy bằng interrupt và trả về task chưa bắt đầu |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc tối đa thời lượng chỉ định |
| `isShutdown()` | Kiểm tra đã yêu cầu shutdown |
| `isTerminated()` | Kiểm tra mọi task đã kết thúc sau shutdown |

Trình tự thường dùng:

1. Khi không nhận thêm việc, gọi `shutdown()`.
2. Chờ một khoảng thời gian hữu hạn bằng `awaitTermination()`.
3. Nếu vẫn chưa dừng, gọi `shutdownNow()`.
4. Chờ thêm có giới hạn và ghi nhận nếu task không dừng.
5. Giữ interrupt status nếu quá trình chờ bị interrupt.

Không gọi `shutdownNow()` ngay sau mỗi request nếu executor là pool dùng chung toàn ứng dụng. Với executor dùng chung, lifecycle thuộc component sở hữu pool; request chỉ được phép cancel các Future mà nó đã submit. Chỉ shutdown pool khi component owner dừng.

Ví dụ hoàn chỉnh ở phần trước tạo executor riêng cho một lần chạy, nên có thể đóng executor trong `finally`.

## 13. Backpressure và số lượng tác vụ đang chờ

`Executors.newFixedThreadPool(n)` giới hạn số worker đang chạy, nhưng hàng đợi task chờ mặc định không giới hạn. Nếu submit hàng trăm nghìn tác vụ cùng lúc, số thread vẫn cố định nhưng hàng đợi, Future và dữ liệu giữ kèm có thể tăng lớn.

Completion queue mặc định của `ExecutorCompletionService` cũng là queue không giới hạn. Constructor cho phép truyền completion queue riêng, nhưng queue được coi là unbounded theo hợp đồng; nếu một queue bounded từ chối thao tác thêm completion, Future đã hoàn tất có thể không được consumer lấy ra qua CompletionService. Không dùng bounded completion queue như cách tạo backpressure.

Các cách kiểm soát tải:

- Giới hạn số task outstanding bằng một cửa sổ submit nhỏ.
- Chỉ submit batch tiếp theo khi đã tiêu thụ completion của batch hiện tại.
- Dùng executor có queue/rejection policy được thiết kế rõ.
- Giới hạn kích thước input và số request đồng thời.
- Dùng semaphore hoặc cơ chế admission control trước khi submit.
- Theo dõi số task đang chạy, đang chờ và đã hoàn tất.

Backpressure phải được đặt ở nơi kiểm soát việc submit, không dựa vào việc làm mất completion notification.

## 14. Giữ thứ tự đầu vào khi cần, dù thu theo completion order

Một số nghiệp vụ muốn xử lý sớm kết quả nhanh nhưng cuối cùng vẫn trả danh sách theo thứ tự yêu cầu ban đầu. Hãy gắn index vào kết quả:

```java
final class IndexedResult {
    final int index;
    final String value;

    IndexedResult(int index, String value) {
        this.index = index;
        this.value = value;
    }
}
```

Consumer nhận `Future<IndexedResult>` theo completion order, nhưng lưu kết quả vào mảng/list theo `index`. Như vậy, tiến trình xử lý có thể phản ứng ngay khi tác vụ hoàn tất, còn bước dựng response cuối cùng vẫn bảo toàn thứ tự đầu vào.

Nếu một tác vụ thất bại hoặc timeout, vị trí tương ứng phải có trạng thái rõ ràng như failed, timed out hoặc cancelled. Không dịch chuyển các kết quả còn lại để lấp chỗ trống, vì điều đó có thể làm sai quan hệ giữa request và response.

## 15. Khi nào nên dùng CompletionService?

| Tình huống | Lựa chọn phù hợp |
| --- | --- |
| Cần lấy kết quả theo thứ tự submit | Danh sách Future và `get()` theo index |
| Cần xử lý kết quả ngay khi task hoàn tất | CompletionService |
| Chỉ chờ một task có timeout | Future `get(timeout, unit)` |
| Cần deadline chung cho nhiều task | CompletionService `poll(remaining, unit)` với một mốc `nanoTime()` |
| Cần kết quả đầu tiên thành công và hủy phần còn lại | CompletionService, policy chọn kết quả, rồi cancel Future còn lại |
| Cần pipeline producer-consumer có backpressure | Executor/BlockingQueue hoặc thiết kế admission control riêng |

CompletionService đặc biệt hữu ích khi nhiều task độc lập, kết quả có thể đến không theo thứ tự, và consumer có thể xử lý từng kết quả riêng. Nếu thứ tự đầu vào là điều kiện cốt lõi và không cần phản ứng sớm, Future list đơn giản có thể dễ đọc hơn.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `get()` theo thứ tự submit | Task chậm đầu danh sách chặn kết quả nhanh | Dùng CompletionService để nhận theo completion order |
| Nghĩ `take()` trả trực tiếp kết quả | Không lấy được value nghiệp vụ | Nhận Future rồi gọi `get()` |
| Dùng `take()` khi cần deadline | Consumer có thể chờ vô hạn | Dùng `poll(remaining, unit)` |
| Truyền lại timeout đầy đủ ở mỗi vòng | Tổng thời gian chờ vượt deadline chung | Tính remaining từ một mốc `nanoTime()` |
| Nghĩ poll timeout tự cancel task | Task tiếp tục chạy sau khi caller hết chờ | Chủ động cancel Future unfinished |
| Không đọc ExecutionException cause | Mất nguyên nhân lỗi thực | Ghi nhận `getCause()` theo task ID |
| Dừng vòng lặp ngay khi một task lỗi | Bỏ qua kết quả khác dù policy cho partial success | Xác định rõ fail-fast hay partial success |
| Bắt InterruptedException rồi bỏ qua | Mất tín hiệu dừng | Truyền exception hoặc khôi phục interrupt status |
| Nghĩ cancel(true) chắc chắn dừng task | Task không cooperative vẫn chạy | Thiết kế interruption và timeout ở tầng I/O |
| Không giữ Future đã submit | Không thể cancel task còn chạy | Lưu Future trong danh sách quản lý |
| Không shutdown executor riêng | Giữ worker thread và tài nguyên | Shutdown trong lifecycle owner/finally |
| Shutdown pool dùng chung từ request | Làm hỏng các request khác | Để component sở hữu pool quản lý shutdown |
| Submit quá nhiều task cùng lúc | Queue và bộ nhớ tăng không giới hạn | Giới hạn outstanding task và áp dụng backpressure |
| Dùng completion queue bounded tùy tiện | Completion có thể không được enqueue | Dùng queue mặc định hoặc tuân thủ hợp đồng unbounded |
| Giả định completion order là thứ tự nghiệp vụ | Kết quả có thể lệch quan hệ đầu vào | Gắn task ID/index và dựng lại thứ tự nếu cần |

## 17. Bài tập thực hành

### Bài 1 — Head-of-line blocking

Hai task được submit theo thứ tự A rồi B. B xong trước A. Vì sao đọc `Future A.get()` trước có thể làm consumer chờ lâu?

**Đáp án:** vì get trên A chờ A hoàn tất dù B đã xong. CompletionService cho phép lấy Future B trước theo completion order.

### Bài 2 — Giá trị trả về

`CompletionService.take()` trả về `String` hay `Future<String>`?

**Đáp án:** trả về `Future<String>`; gọi `get()` để lấy String hoặc nhận exception.

### Bài 3 — Timeout chung

Có bốn task và muốn tổng thời gian chờ tối đa hai giây. Có nên gọi `poll(2, SECONDS)` bốn lần không?

**Đáp án:** không. Tính một `startedAt` bằng nanoTime và truyền `remaining` ở từng vòng.

### Bài 4 — Task thất bại

Callable ném IllegalArgumentException. Future có được đưa vào completion queue không?

**Đáp án:** có. Consumer lấy Future đó rồi `get()` ném ExecutionException; nguyên nhân nằm trong `getCause()`.

### Bài 5 — Hết deadline

`poll(remaining, NANOSECONDS)` trả null. Điều đó có tự dừng các Callable chưa xong không?

**Đáp án:** không. Caller phải quyết định cancel Future unfinished; `cancel(true)` chỉ yêu cầu interrupt theo cơ chế hợp tác.

### Bài 6 — Interrupt

Vì sao không nên bắt InterruptedException rồi tiếp tục chờ như chưa có gì xảy ra?

**Đáp án:** interrupt có thể là tín hiệu shutdown/cancel. Cần truyền exception hoặc khôi phục interrupt status sau khi cleanup.

### Bài 7 — Executor lifecycle

Một request dùng executor pool chung. Khi request hết deadline, có nên gọi `shutdownNow()` trên pool không?

**Đáp án:** không. Request chỉ cancel Future của mình; component sở hữu pool mới quản lý shutdown.

### Bài 8 — Thứ tự đầu vào

Muốn xử lý theo completion order nhưng trả kết quả theo thứ tự submit, cần làm gì?

**Đáp án:** gắn index/task ID vào kết quả và lưu vào vị trí tương ứng trước khi dựng response.

## Ghi nhớ

- `CompletionService` tách việc submit task khỏi việc nhận Future đã hoàn tất; `ExecutorCompletionService` là implementation chuẩn có từ Java 5.
- `take()` chờ vô hạn, `poll()` không chờ và `poll(timeout, unit)` chờ tối đa thời lượng được chỉ định.
- CompletionService trả `Future<V>`, không trả trực tiếp giá trị; `get()` đọc kết quả hoặc ném exception.
- Completion order khác submit order; dùng task ID/index nếu cần dựng lại thứ tự đầu vào.
- Deadline chung cần một mốc `System.nanoTime()` và tính lại `remaining` ở từng vòng; không reset timeout cho mỗi Future.
- Poll timeout không tự dừng task. Chủ động cancel Future chưa hoàn tất khi policy yêu cầu.
- `cancel(true)` chỉ gửi yêu cầu interrupt; task phải hợp tác và I/O cần timeout riêng.
- Xử lý `ExecutionException`, `CancellationException` và `InterruptedException` theo policy rõ ràng.
- ExecutorService thuộc component owner; request không shutdown pool dùng chung.
- Kiểm soát số task outstanding ở bước submit để tạo backpressure; tránh completion queue bounded làm mất khả năng nhận completion.
