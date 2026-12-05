# Thiết kế đường dừng và đường lỗi cho nhóm tác vụ

## 1. Nhóm tác vụ cần một hợp đồng kết thúc rõ ràng

Một nhóm tác vụ đồng thời thường có nhiều worker chạy độc lập nhưng cùng phục vụ một yêu cầu nghiệp vụ. Khi mọi việc thành công, coordinator thu thập kết quả và chuyển sang bước tiếp theo. Khi một task lỗi, hết thời gian hoặc caller bị interrupt, hệ thống phải quyết định task nào tiếp tục, task nào bị hủy, tài nguyên nào cần giải phóng và kết quả dở dang được xử lý ra sao.

Nếu chỉ submit task rồi chờ Future, luồng thành công có thể hoạt động nhưng hệ thống dễ treo khi một worker bị kẹt hoặc một task thất bại. Thiết kế đúng cần định nghĩa cả **đường thành công, đường lỗi, đường timeout và đường shutdown**.

Trong Java hiện đại, các API nền tảng như `ExecutorService`, `Future`, `CompletionService`, `Callable` và `Thread.interrupt()` vẫn được dùng rộng rãi. Chúng có từ Java 5 và cung cấp đủ cơ chế để xây dựng vòng đời task có kiểm soát. Bài này tập trung vào các API đó, không dựa vào cơ chế dừng thread cưỡng bức.

Sau bài học, bạn có thể:

- Định nghĩa trạng thái và quyền sở hữu vòng đời của một nhóm task.
- Phân biệt shutdown có trật tự với yêu cầu dừng khẩn cấp.
- Thiết kế task phản hồi interruption và tự cleanup.
- Truyền lỗi từ worker về coordinator qua Future.
- Hủy các task còn lại khi một task thất bại hoặc hết deadline.
- Dùng CompletionService để xử lý kết quả theo thứ tự hoàn tất.
- Chọn invokeAll, invokeAny hoặc submit tùy hợp đồng.
- Đặt deadline chung, chờ kết thúc executor và ghi nhận task không dừng.
- Tránh deadlock, mất lỗi, rò tài nguyên và side effect trùng khi retry.

## 2. Mô hình vòng đời của nhóm task

Một nhóm task có thể được mô tả bằng các trạng thái:

~~~text
CREATED
   |
   v
RUNNING  <------ task được submit và thực thi
   |
   +---- tất cả thành công ----------> COMPLETED
   |
   +---- task lỗi -------------------> FAILING
   |
   +---- hết deadline --------------> TIMED_OUT
   |
   +---- caller bị interrupt -------> INTERRUPTED
                                        |
                                        v
                                  CANCELLING
                                        |
                                        v
                                  TERMINATING
                                        |
                         +--------------+--------------+
                         v                             v
                     TERMINATED                 NOT_TERMINATED
~~~

Ý nghĩa:

- **CREATED:** nhóm được tạo nhưng chưa submit task.
- **RUNNING:** executor nhận task và nhóm đang xử lý.
- **COMPLETED:** mọi task cần thiết đã hoàn tất thành công.
- **FAILING:** ít nhất một task thất bại và coordinator đang áp dụng chính sách lỗi.
- **TIMED_OUT:** deadline chung đã hết trước khi nhóm hoàn tất.
- **INTERRUPTED:** thread điều phối nhận yêu cầu hủy qua interruption.
- **CANCELLING:** coordinator gửi yêu cầu cancel cho các Future và/hoặc shutdownNow cho executor.
- **TERMINATING:** executor đang kết thúc worker và cleanup.
- **TERMINATED:** executor đã kết thúc.
- **NOT_TERMINATED:** hết thời gian chờ cleanup nhưng vẫn còn worker chưa dừng.

Không nên coi Future ở trạng thái cancelled là bằng chứng task đã dừng hoàn toàn. Cancellation là yêu cầu điều khiển; task có thể vẫn đang chạy nếu nó không phản hồi interruption hoặc đang ở một thao tác không thể bị ngắt.

## 3. Ai sở hữu executor và ai chịu trách nhiệm dừng?

Quyền sở hữu executor phải rõ ràng:

- Thành phần tạo executor thường chịu trách nhiệm shutdown nó.
- Thành phần chỉ nhận một ExecutorService từ bên ngoài không tự ý shutdown executor dùng chung.
- Nếu một service tạo executor riêng cho một nhóm request, service đó cần cleanup cả khi request lỗi.
- Nếu executor là tài nguyên dùng chung toàn ứng dụng, lifecycle thường do application/container quản lý.

Ví dụ, một method nhận ExecutorService từ caller:

~~~java
public Result calculate(ExecutorService executor) throws Exception {
    Future<Result> future = executor.submit(new Callable<Result>() {
        public Result call() {
            return performCalculation();
        }
    });

    return future.get();
}
~~~

Method này không sở hữu executor nên không nên gọi shutdown sau khi lấy kết quả. Nếu tự shutdown, nó có thể làm hỏng các tác vụ không liên quan đang dùng chung pool.

Ngược lại, nếu method tạo executor cục bộ, nó phải có đường cleanup bằng finally. Tài liệu API nên nói rõ ai tạo, ai đóng, executor có dùng chung hay không và task có thể tiếp tục sau khi method trả về không.

## 4. shutdown: ngừng nhận việc mới và hoàn tất việc đã nhận

`ExecutorService.shutdown()` bắt đầu quá trình shutdown có trật tự:

- Không nhận task mới.
- Các task đã submit trước đó vẫn được phép chạy.
- Method trả về ngay, không đợi tất cả task hoàn tất.
- Có thể gọi `awaitTermination(timeout, unit)` để chờ executor kết thúc.

Mẫu cơ bản:

~~~java
executor.shutdown();

if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

Shutdown không có nghĩa các task đang chạy bị interrupt. Nếu task bị treo, awaitTermination có thể hết thời hạn. Coordinator cần quyết định có chuyển sang shutdownNow, báo timeout hay tiếp tục chờ.

Đường dừng có trật tự phù hợp khi ứng dụng đóng bình thường, batch đã nhận cần hoàn tất, hoặc service cần ngừng nhận request mới nhưng vẫn xử lý hết backlog được chấp nhận.

## 5. shutdownNow: yêu cầu dừng khẩn cấp theo cơ chế best-effort

`ExecutorService.shutdownNow()` cố gắng dừng các task đang chạy bằng cách interrupt worker thread và trả về danh sách task chưa bắt đầu thực thi. Đây là yêu cầu best-effort, không phải lệnh cưỡng bức kết thúc thread.

Điều cần nhớ:

- Task đang chạy chỉ dừng nếu code phản hồi interruption hoặc thao tác blocking của nó bị ngắt.
- Task đang nằm trong hàng đợi nhưng chưa chạy được trả về trong danh sách.
- Không bảo đảm mọi task đang chạy đã kết thúc khi shutdownNow trả về.
- Side effect đã thực hiện không tự rollback.
- Tài nguyên mà task đang sở hữu vẫn phải được task cleanup.

Không dựa vào shutdownNow để bảo đảm một request mạng, vòng lặp CPU hoặc đoạn native code sẽ dừng ngay. Task phải có giao thức cancellation hợp tác và các thao tác I/O cần timeout hoặc cách đóng tài nguyên phù hợp.

## 6. awaitTermination chỉ chờ executor kết thúc

`awaitTermination(timeout, unit)` chờ executor đạt trạng thái terminated sau khi đã shutdown. Method trả true nếu executor kết thúc trong thời hạn, false nếu hết thời hạn mà executor vẫn chưa kết thúc. Nó có thể ném InterruptedException nếu thread chờ bị interrupt.

Mẫu shutdown đầy đủ:

~~~java
private static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Mẫu này ưu tiên hoàn tất bình thường trong 10 giây, sau đó yêu cầu dừng khẩn cấp và chờ thêm 5 giây. Nếu vẫn chưa kết thúc, ứng dụng cần ghi nhận tình trạng và quyết định xử lý ở tầng vận hành.

Không gọi awaitTermination trước shutdown rồi kỳ vọng executor tự đóng. Không dùng một timeout vô hạn trong đường cleanup của server nếu điều đó có thể giữ quá trình shutdown mãi mãi.

## 7. Interruption là giao thức hủy hợp tác

`Thread.interrupt()` đặt interrupt status của thread. Nó không tự giết thread và không tự rollback công việc.

Một task cần kiểm tra interruption tại các điểm an toàn:

~~~java
public void run() {
    while (!Thread.currentThread().isInterrupted()) {
        processNextItem();
    }
}
~~~

Với thao tác blocking có thể ném InterruptedException, task nên cleanup rồi kết thúc hoặc truyền exception lên caller phù hợp.

Khi một method bắt InterruptedException, interrupt status thường đã bị xóa. Nếu không truyền exception tiếp, cần khôi phục status:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    cleanup();
    Thread.currentThread().interrupt();
    return;
}
~~~

Không bắt InterruptedException rồi bỏ qua và tiếp tục vòng lặp như bình thường. Làm vậy khiến coordinator không thể yêu cầu task dừng đáng tin cậy.

Nếu method có thể khai báo throws InterruptedException, thường nên truyền exception lên tầng gọi để tầng sở hữu lifecycle quyết định dừng, retry hay báo lỗi.

## 8. Thiết kế task có điểm dừng và cleanup

Task cần có các điểm kiểm tra cancellation phù hợp với thời gian xử lý và chi phí cleanup.

~~~java
public final class ImportTask implements Runnable {
    public void run() {
        Resource resource = null;

        try {
            resource = openResource();

            while (hasMoreData()) {
                if (Thread.currentThread().isInterrupted()) {
                    return;
                }

                importNextChunk(resource);
            }
        } finally {
            closeQuietly(resource);
        }
    }

    private Resource openResource() {
        return new Resource();
    }

    private boolean hasMoreData() {
        return false;
    }

    private void importNextChunk(Resource resource) {
        // Xử lý một chunk có giới hạn.
    }

    private void closeQuietly(Resource resource) {
        if (resource != null) {
            resource.close();
        }
    }

    private interface Resource {
        void close();
    }
}
~~~

Ví dụ minh họa cấu trúc cleanup; trong ứng dụng thật, close cần ghi nhận lỗi phù hợp và không được âm thầm che khuất lỗi chính. Nếu cleanup có thể ném exception, thiết kế cần giữ lại cả lỗi xử lý và lỗi cleanup theo quy ước của ứng dụng.

Với vòng lặp CPU dài, kiểm tra interruption định kỳ. Với I/O, đặt timeout cho thao tác hoặc đóng resource từ một đường điều khiển được thiết kế an toàn. Không kiểm tra interruption ở mọi phép toán nhỏ nếu chi phí không cần thiết; chọn checkpoint dựa trên latency dừng mong muốn.

## 9. Future.cancel: yêu cầu hủy một task

`Future.cancel(mayInterruptIfRunning)` cố gắng hủy việc thực thi:

- Nếu task chưa bắt đầu, cancellation thành công có thể ngăn task chạy.
- Nếu task đang chạy và mayInterruptIfRunning là true, thread thực thi được yêu cầu interrupt.
- Nếu mayInterruptIfRunning là false, không yêu cầu interrupt thread đang chạy.
- Cancellation không hoàn tác side effect đã thực hiện.
- Future không cung cấp bảo đảm task đã cleanup xong ngay khi cancel trả về.

`isCancelled()` cho biết Future đã bị hủy; `isDone()` cho biết task đã hoàn tất theo trạng thái Future, bao gồm hoàn tất bình thường, exception hoặc cancellation. Hai trạng thái này không thay thế quan sát executor termination.

Mẫu hủy các task còn lại:

~~~java
for (Future<?> future : futures) {
    future.cancel(true);
}
~~~

Chỉ gọi cancel(true) khi chính sách nghiệp vụ cho phép yêu cầu các task còn lại dừng. Nếu một task đã commit dữ liệu hoặc gửi request ngoài, cancellation không tự đảo ngược hành động đó.

## 10. submit và execute khác nhau ở đường truyền lỗi

Hai cách submit công việc có hành vi quan sát lỗi khác nhau:

| Cách gửi | Giá trị nhận được | Quan sát exception |
| --- | --- | --- |
| `execute(Runnable)` | Không trả Future | Exception không được giữ trong Future; xử lý theo cơ chế uncaught exception của worker/thread pool |
| `submit(Runnable)` | Future<?> | Lỗi task được lưu trong Future và quan sát qua get() |
| `submit(Callable<T>)` | Future<T> | Kết quả hoặc lỗi được quan sát qua get() |

Nếu coordinator cần biết task thất bại, dùng submit và giữ Future. Nếu dùng execute, phải thiết kế ErrorHandler/UncaughtExceptionHandler hoặc một kênh báo lỗi riêng; không giả định exception sẽ tự truyền về thread gọi execute.

Khi gọi `Future.get()`:

- Nếu thành công, nhận kết quả.
- Nếu task ném exception, get ném ExecutionException và nguyên nhân nằm trong cause.
- Nếu Future đã bị cancel, get ném CancellationException.
- Nếu thread chờ bị interrupt, get ném InterruptedException.
- `get(timeout, unit)` có thể ném TimeoutException; timeout không tự hủy task.

## 11. Truyền lỗi từ task về coordinator

Một task nên để lỗi được quan sát qua Future thay vì chỉ ghi log rồi trả về giá trị giả. Coordinator cần phân biệt lỗi nghiệp vụ, lỗi hạ tầng, cancellation và timeout để quyết định có tiếp tục nhóm hay không.

~~~java
Future<String> future = executor.submit(new Callable<String>() {
    public String call() throws Exception {
        return loadRequiredData();
    }
});

try {
    String result = future.get();
    consume(result);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    reportTaskFailure(cause);
    throw new IllegalStateException("Required task failed", cause);
}
~~~

Nếu lỗi của một task khiến kết quả nhóm không còn hợp lệ, coordinator nên hủy các task còn lại theo chính sách. Nếu các task độc lập và có thể trả partial result, coordinator có thể thu thập tất cả lỗi và kết quả thành một báo cáo tổng hợp.

Không chuyển mọi exception thành null hoặc chuỗi rỗng. Làm vậy khiến tầng gọi không phân biệt được “không có dữ liệu” với “task thất bại”.

## 12. CompletionService: xử lý task theo thứ tự hoàn tất

`ExecutorCompletionService` kết hợp Executor với một hàng đợi các Future đã hoàn tất. Coordinator gọi `take()` để lấy Future hoàn tất tiếp theo, hoặc `poll(timeout, unit)` để chờ có giới hạn.

Cách này phù hợp khi task có thời gian chạy khác nhau và coordinator muốn phát hiện lỗi sớm thay vì chờ Future theo thứ tự submit.

~~~java
CompletionService<Result> completion =
        new ExecutorCompletionService<Result>(executor);

List<Future<Result>> futures = new ArrayList<Future<Result>>();

for (Callable<Result> task : tasks) {
    futures.add(completion.submit(task));
}

for (int i = 0; i < tasks.size(); i++) {
    Future<Result> completed = completion.take();

    try {
        Result result = completed.get();
        consume(result);
    } catch (ExecutionException e) {
        cancelAll(futures);
        throw new IllegalStateException("Task group failed", e.getCause());
    }
}
~~~

Trong mẫu trên, CompletionService giúp coordinator nhận task hoàn tất trước. Nếu task lỗi, coordinator có thể cancel các Future còn lại ngay. Với timeout tổng thể, dùng poll theo thời gian còn lại thay vì take không giới hạn.

CompletionService không tự hủy sibling task khi có lỗi. Coordinator vẫn phải giữ danh sách Future và thực hiện cancellation.

## 13. Deadline chung cho cả nhóm task

Nếu mỗi task có timeout 10 giây và coordinator chờ tuần tự từng Future, tổng thời gian có thể dài hơn 10 giây nhiều lần. Với một request nhóm, thường cần một deadline chung.

Dùng `System.nanoTime()` để đo thời gian trôi qua vì đây là đồng hồ monotonic; không dùng currentTimeMillis để tính deadline tương đối vì đồng hồ hệ thống có thể được điều chỉnh.

Quy tắc:

1. Tính deadline một lần khi bắt đầu nhóm.
2. Trước mỗi lần chờ, tính remaining = deadline - System.nanoTime().
3. Nếu remaining <= 0, nhóm đã hết thời hạn.
4. Truyền remaining vào poll/get/await tiếp theo.
5. Khi timeout, cancel các task còn lại và bắt đầu cleanup.

Không đặt lại timeout đầy đủ sau mỗi task hoàn tất; làm vậy có thể kéo dài tổng thời gian vượt SLO của request.

## 14. Ví dụ nhóm task: fail-fast, deadline chung và cleanup

Ví dụ sau dùng CompletionService để xử lý kết quả theo thứ tự hoàn tất. Khi task đầu tiên thất bại, coordinator hủy các task còn lại. Khi hết deadline, nó cũng hủy nhóm. Kết quả được trả theo thứ tự hoàn tất, không phải thứ tự submit.

~~~java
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
import java.util.concurrent.TimeoutException;

public final class TaskGroupRunner {
    public static List<String> run(
            List<Callable<String>> tasks,
            int parallelism,
            long timeout,
            TimeUnit unit)
            throws InterruptedException, ExecutionException, TimeoutException {

        if (tasks == null || unit == null) {
            throw new NullPointerException();
        }
        if (parallelism <= 0 || timeout <= 0) {
            throw new IllegalArgumentException();
        }
        if (tasks.isEmpty()) {
            return new ArrayList<String>();
        }

        ExecutorService executor =
                Executors.newFixedThreadPool(parallelism);
        CompletionService<String> completion =
                new ExecutorCompletionService<String>(executor);
        List<Future<String>> futures = new ArrayList<Future<String>>();
        List<String> results = new ArrayList<String>(tasks.size());

        long deadline = System.nanoTime() + unit.toNanos(timeout);
        boolean success = false;

        try {
            for (Callable<String> task : tasks) {
                futures.add(completion.submit(task));
            }

            for (int i = 0; i < tasks.size(); i++) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    throw new TimeoutException("Task group timed out");
                }

                Future<String> finished =
                        completion.poll(remaining, TimeUnit.NANOSECONDS);

                if (finished == null) {
                    throw new TimeoutException("Task group timed out");
                }

                results.add(finished.get());
            }

            success = true;
            return results;
        } catch (CancellationException e) {
            throw e;
        } finally {
            if (!success) {
                for (Future<String> future : futures) {
                    future.cancel(true);
                }
                executor.shutdownNow();
            } else {
                executor.shutdown();
            }

            awaitTermination(executor);
        }
    }

    private static void awaitTermination(ExecutorService executor) {
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("worker threads did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Các điểm cần đọc kỹ:

- Deadline bắt đầu trước khi submit task, nên thời gian submit cũng nằm trong ngân sách nhóm.
- CompletionService trả Future theo thứ tự hoàn tất.
- get() trên Future hoàn tất sẽ trả kết quả hoặc ném ExecutionException/CancellationException.
- Nếu poll hết thời hạn hoặc task lỗi, success vẫn false; finally cancel các Future đã submit và shutdownNow executor.
- Nếu mọi task hoàn tất, executor được shutdown có trật tự.
- awaitTermination chờ cleanup có giới hạn; nếu worker không dừng, ví dụ ghi nhận cảnh báo.
- Nếu thread coordinator bị interrupt trong poll, InterruptedException được truyền ra sau khi finally yêu cầu hủy nhóm.
- Cleanup helper khôi phục interrupt status nếu chính quá trình chờ termination bị interrupt.

Deadline chung trong ví dụ giới hạn thời gian submit và thu thập kết quả. Phần cleanup có ngân sách riêng tối đa hai lần chờ 5 giây, vì hệ thống vẫn cần cơ hội để worker giải phóng tài nguyên sau khi bị cancel. Do đó thời gian method trả về có thể vượt deadline nghiệp vụ thêm thời gian cleanup. Nếu deadline bên ngoài bao gồm cả cleanup, hãy tính thời gian còn lại từ cùng deadline khi gọi awaitTermination và ghi nhận trường hợp hết ngân sách mà worker vẫn chưa dừng.

Ví dụ dùng fixed pool có parallelism do caller chọn. Trong ứng dụng thực tế, không tạo một pool quá lớn theo số task; hãy giới hạn concurrency theo tài nguyên và SLO. Nếu cần kết quả theo thứ tự submit, gắn index với từng Future rồi đặt kết quả vào đúng vị trí thay vì dùng thứ tự completion.

## 15. invokeAll và invokeAny: khi hợp đồng nhóm đơn giản hơn

ExecutorService cung cấp hai phương thức nhóm hữu ích:

- `invokeAll(tasks)` gửi tất cả task và chờ tất cả hoàn tất; trả danh sách Future theo thứ tự collection đầu vào.
- `invokeAll(tasks, timeout, unit)` chờ trong thời hạn; các task chưa hoàn tất bị cancel khi phương thức trả về do timeout.
- `invokeAny(tasks)` trả kết quả của một task hoàn tất thành công; các task còn lại được hủy khi có kết quả thành công.
- `invokeAny(tasks, timeout, unit)` có timeout và có thể ném TimeoutException nếu không có kết quả thành công trong thời hạn.

Dùng invokeAll khi cần kết quả/lỗi của toàn bộ nhóm. Dùng invokeAny khi chỉ cần một kết quả thành công từ nhiều lựa chọn tương đương, ví dụ hỏi nhiều replica và dùng câu trả lời đầu tiên thành công.

Nếu mọi task của invokeAny đều thất bại, method ném ExecutionException. Các method này không thay thế chính sách cleanup của executor; nếu caller sở hữu executor, caller vẫn phải shutdown trong finally.

## 16. Phân biệt timeout, cancellation và failure

Ba tình huống này có ý nghĩa khác nhau:

| Tình huống | Ý nghĩa | Hành động thường cần |
| --- | --- | --- |
| Failure | Task đã kết thúc bằng exception | Đọc cause, phân loại lỗi, quyết định retry hoặc fail nhóm |
| Timeout | Không có kết quả trong deadline | Cancel task còn lại, ghi nhận quá hạn, cleanup |
| Cancellation | Có yêu cầu task không tiếp tục | Task phản hồi interrupt và giải phóng tài nguyên |

Timeout là chính sách của coordinator; Future.get(timeout) không tự cancel. Cancellation là yêu cầu; không bảo đảm task đã dừng. Failure là kết quả thực thi; cần đọc exception để biết nguyên nhân.

Không chuyển TimeoutException thành thành công giả. Không xem CancellationException là lỗi hạ tầng giống ExecutionException. Log và metrics nên phân biệt ba trạng thái để vận hành có thể xác định hệ thống chậm, task lỗi hay coordinator chủ động hủy.

## 17. Task đang block trong I/O cần một đường thoát riêng

Interruption hoạt động tốt với nhiều thao tác chờ của Java như sleep, wait, join, BlockingQueue.take và các thao tác concurrency interruptible. Tuy nhiên, không phải mọi I/O hoặc native call đều phản hồi interruption giống nhau.

Đối với I/O:

- Đặt connect/read/request timeout ở client hoặc socket.
- Nếu task sở hữu resource, đóng resource trong finally khi thoát.
- Nếu cần đóng từ thread khác, thiết kế quyền sở hữu và thread-safety của thao tác close.
- Không giữ permit, lock hoặc transaction lâu hơn cần thiết khi chờ I/O.
- Không dựa vào shutdownNow để ngắt một thư viện không có hợp đồng cancellation.

Một task giữ Semaphore permit rồi bị kẹt trong remote call có thể làm cạn permit. Timeout ở tầng client và cleanup trong finally giúp permit được trả khi lời gọi kết thúc hoặc lỗi.

## 18. Retry phải xét side effect và tính idempotent

Hủy một Future không hoàn tác công việc đã thực hiện. Một task có thể đã gửi request đến hệ thống ngoài nhưng chưa nhận response khi coordinator timeout. Retry có thể gửi cùng request lần thứ hai.

Trước khi retry, cần xác định:

- Task đã tạo side effect chưa?
- Hệ thống đích có idempotency key hoặc deduplication không?
- Có thể kiểm tra trạng thái kết quả trước khi gửi lại không?
- Retry toàn nhóm hay chỉ task thất bại?
- Có giới hạn số lần, exponential backoff và deadline tổng không?
- Kết quả partial có cần lưu lại để tránh làm lại không?

Nếu một nhóm gồm nhiều bước có side effect, cancel sibling task chỉ dừng phần việc còn có thể dừng. Nó không tạo transaction rollback cho những bước đã commit. Muốn all-or-nothing cần transaction ở hệ thống đích hoặc một workflow compensation được thiết kế riêng.

## 19. Thu thập nhiều lỗi và quyết định fail-fast hay fail-after-all

Không phải nhóm task nào cũng nên dừng ngay khi một task lỗi.

- **Fail-fast:** một lỗi làm kết quả tổng thể vô dụng; cancel sibling task càng sớm càng tốt.
- **Fail-after-all:** các task độc lập; cần chờ hết để báo cáo tất cả lỗi.
- **Partial success:** kết quả một phần có giá trị; trả cả thành công, thất bại và trạng thái chưa hoàn tất.
- **Quorum/first-success:** chỉ cần một số lượng hoặc một kết quả đạt yêu cầu; hủy phần còn lại khi đủ điều kiện.

Với fail-after-all, duyệt hết Future và lưu từng ExecutionException vào danh sách lỗi. Với fail-fast, dùng CompletionService để nhận lỗi sớm rồi cancel sibling. Với partial success, kiểu kết quả nên biểu diễn rõ trạng thái từng phần tử thay vì chỉ trả List<T> và bỏ qua lỗi.

Không dùng một chính sách mặc định cho mọi nhóm task. Chính sách phải xuất phát từ yêu cầu nghiệp vụ và khả năng hoàn tác side effect.

## 20. Tránh deadlock khi nhóm task phụ thuộc nhau

Một nhóm task có thể tự deadlock nếu worker trong pool chờ task con được submit vào cùng pool nhưng không còn worker rảnh.

Ví dụ pool có 2 thread. Hai parent task chiếm cả hai thread; mỗi parent submit một child task rồi gọi Future.get(). Child task nằm trong queue và không có thread để chạy. Parent không thể kết thúc vì chờ child; child không thể bắt đầu vì pool hết worker.

Cách xử lý:

- Tránh blocking wait trên task con được submit vào cùng pool giới hạn.
- Tách executor cho loại công việc phụ thuộc nếu cần.
- Dùng composition không chiếm worker khi chờ nếu kiến trúc/runtime hỗ trợ.
- Giới hạn độ sâu fan-out và tính số worker cần thiết.
- Đặt deadline để phát hiện treo, nhưng nhớ timeout không tự sửa deadlock.

Barrier cũng có nguy cơ tương tự: nếu cần N party đồng thời nhưng executor chỉ chạy được N-1 worker, các worker đang chạy có thể chờ party cuối chưa được cấp thread.

## 21. Shutdown ứng dụng và shutdown từng nhóm task

Một service thường có nhiều nhóm task và một executor dùng chung. Không nên shutdown executor sau mỗi request. Thay vào đó:

- Request coordinator có thể cancel Future thuộc nhóm của nó.
- Executor owner quản lý shutdown toàn pool khi service/application dừng.
- Mỗi task tự cleanup tài nguyên riêng.
- Application shutdown ngừng nhận request mới trước khi drain công việc đang chạy.
- Đặt một deadline tổng cho graceful shutdown và một khoảng ngắn cho forced shutdown.

Nếu mỗi request tạo executor riêng, request phải kết thúc cả executor trước khi trả về hoặc chuyển quyền sở hữu rõ ràng. Nếu request trả về trong khi task vẫn chạy, cần có thành phần khác sở hữu task và theo dõi lifecycle; không để executor cục bộ bị bỏ rơi.

## 22. Kiểm thử đường lỗi và đường dừng

Test chỉ xác nhận kết quả thành công không đủ để chứng minh task group có lifecycle đúng. Cần kiểm tra ít nhất:

1. Tất cả task hoàn tất bình thường.
2. Một task ném exception ngay lập tức.
3. Một task thất bại sau khi task khác đã tạo side effect.
4. Một task không phản hồi interruption.
5. Coordinator bị interrupt trong lúc chờ Future.
6. Deadline hết trước khi task hoàn tất.
7. Một Future bị cancel trước khi get.
8. Task block ở queue hoặc semaphore rồi nhận interruption.
9. Executor có worker ít hơn số task/party cần chạy đồng thời.
10. Cleanup của task ném exception.
11. Một số task thành công và một số task thất bại.
12. Executor không terminate trong thời hạn cleanup.

Dùng latch/test hook để điều khiển thời điểm task bắt đầu và kết thúc, tránh test concurrency phụ thuộc sleep tùy tiện. Mỗi test cần có timeout ngoài để test suite không treo vô hạn. Sau test, xác nhận executor đã terminate hoặc báo rõ worker còn tồn tại.

## 23. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ gọi shutdown mà không await | Không biết task đã kết thúc chưa | Chờ termination với deadline |
| Nghĩ shutdownNow giết thread | Task không phản hồi interrupt vẫn chạy | Thiết kế cancellation hợp tác |
| Cancel Future rồi giả định cleanup xong | Resource có thể vẫn đang được giữ | Chờ task/executor kết thúc và theo dõi cleanup |
| Nuốt InterruptedException | Task không dừng theo yêu cầu | Truyền tiếp hoặc khôi phục interrupt |
| Dùng execute khi cần quan sát lỗi qua Future | Coordinator không có Future để get cause | Dùng submit hoặc kênh lỗi rõ ràng |
| Chờ Future theo thứ tự submit | Task lỗi nhanh có thể bị phát hiện muộn | Dùng CompletionService khi cần completion order |
| Timeout từng Future độc lập | Tổng thời gian nhóm vượt deadline | Dùng deadline chung dựa trên nanoTime |
| Timeout get rồi không cancel | Task tiếp tục chạy sau khi caller bỏ cuộc | Cancel theo chính sách và cleanup |
| Quên cancel sibling khi fail-fast | Công việc vô ích vẫn tiếp tục | Giữ danh sách Future và cancel phần còn lại |
| Retry mà không xét side effect | Tạo dữ liệu/giao dịch trùng | Idempotency key và kiểm tra trạng thái |
| Shutdown executor dùng chung trong request | Làm hỏng task của request khác | Chỉ owner của executor mới shutdown |
| Không đợi termination trong shutdown ứng dụng | Worker còn chạy sau khi service đóng | Graceful period rồi forced shutdown có giới hạn |

## 24. Bài tập tình huống

Một request tổng hợp dữ liệu từ bốn dịch vụ. Mỗi dịch vụ được gọi bằng một Callable trên fixed thread pool. Request có deadline tổng 2 giây. Nếu một dịch vụ lỗi, kết quả tổng hợp không còn hợp lệ và các lời gọi còn lại nên dừng sớm. Khi request bị client ngắt kết nối, coordinator cũng cần hủy nhóm task.

**Câu hỏi:**

1. Nên dùng execute hay submit để quan sát lỗi của từng task?
2. Nên chờ Future theo thứ tự submit hay dùng CompletionService để phát hiện lỗi sớm?
3. Deadline 2 giây nên được tính một lần hay cấp lại 2 giây cho từng task?
4. Khi CompletionService trả Future có ExecutionException, coordinator nên làm gì với Future còn lại?
5. Nếu client disconnect làm coordinator bị interrupt, nên xử lý InterruptedException thế nào?
6. Nếu Future.cancel(true) trả về, có thể khẳng định HTTP call đã dừng không?
7. Ai nên shutdown executor nếu pool được chia sẻ giữa nhiều request?
8. Nếu một task đã gửi request ghi dữ liệu trước khi bị cancel, retry có thể gây vấn đề gì?
9. Vì sao cần timeout riêng cho HTTP client dù coordinator đã có deadline?
10. Khi shutdown ứng dụng, nên dùng shutdown hay shutdownNow ngay lập tức?

### Đáp án định hướng

1. Dùng submit để giữ Future và quan sát ExecutionException.
2. Dùng CompletionService để nhận task hoàn tất theo thời điểm, nhờ đó phát hiện lỗi sớm.
3. Tính một deadline chung bằng System.nanoTime và truyền thời gian còn lại cho mỗi lần poll.
4. Cancel sibling Future theo chính sách fail-fast, sau đó cleanup nhóm.
5. Hủy task của request, cleanup, rồi truyền InterruptedException hoặc khôi phục interrupt status ở tầng không thể truyền tiếp.
6. Không. Cancel(true) chỉ yêu cầu interrupt; client và task phải phản hồi cancellation.
7. Owner của shared executor ở cấp service/application.
8. Có thể gửi side effect trùng; cần idempotency key hoặc kiểm tra trạng thái.
9. Vì một số I/O không phản hồi interruption; timeout ở client giúp giải phóng thao tác và permit.
10. Thường bắt đầu bằng shutdown và chờ trong thời hạn; sau deadline mới shutdownNow nếu còn task.

## 25. Checklist thiết kế đường dừng và đường lỗi

Trước khi đưa một nhóm task vào production, xác nhận:

1. **Ownership:** ai tạo và ai shutdown executor?
2. **Success condition:** điều kiện nào làm nhóm thành công?
3. **Failure policy:** fail-fast, fail-after-all, partial success hay quorum?
4. **Error channel:** exception được lấy qua Future hay kênh lỗi riêng?
5. **Deadline:** có một deadline tổng dùng monotonic clock không?
6. **Cancellation:** khi lỗi/timeout/interruption, Future nào bị cancel?
7. **Cooperation:** task kiểm tra interruption ở điểm nào?
8. **Blocking I/O:** có connect/read/request timeout và đường đóng resource không?
9. **Cleanup:** resource, permit, lock và transaction được giải phóng trong finally không?
10. **Termination:** executor có thời gian graceful và forced shutdown hữu hạn không?
11. **Unterminated task:** hệ thống ghi nhận thế nào nếu worker không dừng?
12. **Side effects:** retry có idempotent và có thể kiểm tra trạng thái không?
13. **Executor sizing:** pool có đủ worker cho dependency/barrier không?
14. **Observability:** đo task duration, queue wait, cancellation, timeout, failure và termination?
15. **Tests:** đã kiểm thử lỗi, timeout, interrupt, cancellation, cleanup và shutdown chưa?

Một nhóm task đáng tin cậy cần định nghĩa rõ ai sở hữu executor, điều kiện thành công, cách lỗi truyền về coordinator và giới hạn thời gian cleanup. shutdown cho phép việc đã nhận hoàn tất; shutdownNow và Future.cancel(true) chỉ gửi yêu cầu dừng best-effort. Task phải hợp tác với interruption, giải phóng tài nguyên và kiểm soát side effect. Dùng Future hoặc CompletionService để quan sát lỗi, deadline chung để giới hạn tổng thời gian, và chờ termination có giới hạn để biết worker đã thực sự kết thúc hay chưa. Những nguyên tắc này vẫn áp dụng trực tiếp cho hệ thống đồng thời Java hiện đại.
