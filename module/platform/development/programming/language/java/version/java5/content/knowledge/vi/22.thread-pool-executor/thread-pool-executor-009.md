# Ảnh hưởng của việc loại bỏ tác vụ đến Future và bên chờ kết quả

## 1. Loại bỏ task khỏi queue không đồng nghĩa với hủy Future

Một dịch vụ dùng ThreadPoolExecutor thường giữ các task chưa chạy trong hàng đợi. Khi hệ thống quá tải, ứng dụng có thể muốn loại một task khỏi queue để giải phóng chỗ cho công việc mới. Nhưng nếu task được gửi bằng submit(), caller thường đã nhận một đối tượng Future và có thể đang chờ get().

Đây là điểm dễ gây lỗi: **loại một task khỏi hàng đợi không tự chuyển Future của task sang trạng thái hoàn tất hoặc bị hủy**. Nếu task bị lấy khỏi queue trước khi worker chạy mà Future vẫn ở trạng thái chưa hoàn tất, lời gọi get() không có kết quả để nhận và có thể chờ vô hạn.

Cần tách ba hành động:

1. **Remove:** loại một đối tượng Runnable cụ thể khỏi work queue nếu nó còn nằm ở đó.
2. **Cancel:** yêu cầu Future chuyển sang trạng thái bị hủy, đánh thức thread đang chờ và có thể gửi interrupt tới worker đang chạy.
3. **Purge:** dọn các Future task đã bị hủy ra khỏi queue để giải phóng tham chiếu và dung lượng hàng đợi.

Bài này thuộc chương ThreadPoolExecutor của module JAVA_VERSION_JAVA5. Những API như Future, FutureTask, ThreadPoolExecutor.remove(), purge() và các rejection handler vẫn được dùng trong Java hiện đại. Nội dung tập trung vào hợp đồng trạng thái và cách tránh để bên chờ kết quả bị treo khi task bị loại bỏ.

Sau bài học, bạn có thể:

- Giải thích vì sao remove khỏi queue không tự hoàn tất Future.
- Phân biệt queue removal, cancellation, purge và shutdown.
- Nhận diện Future bị bỏ quên bởi các rejection policy.
- Hiểu ảnh hưởng của DiscardPolicy, DiscardOldestPolicy và CallerRunsPolicy.
- Hủy Future đúng cách để giải phóng waiter và xử lý interrupt.
- Phối hợp FutureTask với ThreadPoolExecutor.remove() khi cần loại một task cụ thể.
- Xử lý các task chờ khi gọi shutdownNow().
- Thiết kế rejection handler, timeout và quy trình shutdown không để Future ở trạng thái pending vô thời hạn.

## 2. Future có trạng thái riêng, độc lập với vị trí trong queue

Future<V> đại diện cho trạng thái và kết quả của một computation. Một Future có thể chưa bắt đầu, đang chạy, hoàn tất bình thường, hoàn tất bằng exception hoặc bị hủy. Vị trí của Runnable trong queue là một vấn đề riêng.

Với FutureTask<V>, có thể hình dung vòng đời ở mức API:

~~~text
                 NEW
                  |
          +-------+--------+
          |                |
        run()            cancel()
          |                |
          v                v
     RUNNING*          CANCELLED
       |   |
       |   +---- exception ----> COMPLETED (exceptional)
       |
       +-------- result -------> COMPLETED (normal)

* RUNNING là trạng thái diễn giải; các trạng thái nội bộ chi tiết
  không phải API công khai để ứng dụng tự điều khiển.
~~~

Future.isDone() trả true khi task hoàn tất theo bất kỳ cách nào, kể cả hoàn tất bình thường, thất bại hoặc bị hủy. isCancelled() chỉ trả true khi Future đã bị hủy.

Một task nằm trong queue có thể có Future ở trạng thái NEW. Nếu task bị remove mà không có ai gọi cancel(), Future vẫn chưa hoàn tất. Queue không phải nơi lưu trạng thái Future; nó chỉ quyết định task có cơ hội được worker lấy để chạy hay không.

| Tình huống | Vị trí task | Trạng thái Future |
| --- | --- | --- |
| Submit và đang chờ worker | Trong queue | Thường là NEW |
| Worker đã lấy task, đang chạy | Không còn trong queue | Đang thực thi, Future chưa hoàn tất |
| Task trả kết quả | Không còn trong queue | Done, không cancelled |
| Task ném exception | Không còn trong queue | Done, không cancelled; get ném ExecutionException |
| Future được cancel khi đang chờ | Có thể vẫn còn trong queue cho đến khi dọn | Done và cancelled |
| Runnable bị remove nhưng không cancel | Không còn trong queue | Có thể vẫn NEW và chờ mãi |

Điểm cần ghi nhớ: **Future chỉ kết thúc khi computation hoàn tất hoặc có thao tác chuyển trạng thái như cancellation; việc xóa một tham chiếu khỏi queue không tự thay đổi trạng thái đó.**

## 3. ThreadPoolExecutor.remove(task) thực sự làm gì?

ThreadPoolExecutor.remove(Runnable task) cố gắng loại đúng đối tượng Runnable được truyền vào khỏi work queue nội bộ. Phương thức trả true nếu task đã được loại bỏ, false nếu task không có trong queue hoặc không thể được loại bỏ tại thời điểm đó.

~~~java
boolean removed = executor.remove(task);
~~~

remove() không có nghĩa:

- Không gọi Future.cancel() cho task.
- Không interrupt worker đang thực thi task.
- Không thay đổi kết quả hoặc trạng thái của Future được gắn với task.
- Không bảo đảm task chưa bị worker lấy ra ngay trước lúc remove kiểm tra queue.

Nếu task đã được worker lấy ra khỏi queue, remove() thường trả false. Task có thể đang chạy hoặc đã hoàn tất. Trong trường hợp đó, muốn yêu cầu hủy computation phải thao tác trên Future handle thích hợp.

### Queue removal và Future state là hai trục khác nhau

~~~text
                 Task trong queue?
                 /             \
               Có               Không
               |                 |
          remove(task)       Worker có thể
               |             đã lấy task
          +----+----+             |
          |         |             v
       removed    not found    cancel(Future)
          |
          v
   Future vẫn có thể NEW
          |
          +---- cancel() ----> CANCELLED
          |
          +---- không cancel -> get() có thể chờ vô hạn
~~~

remove() hữu ích khi ứng dụng muốn giải phóng chỗ trong queue, nhưng nếu task có Future handle, phải quyết định rõ trạng thái mà caller sẽ quan sát sau khi bỏ task.

## 4. Ví dụ: remove thành công nhưng get vẫn chờ

Ví dụ độc lập dưới đây tạo một worker đang bận, sau đó đưa một FutureTask khác vào queue. Ta remove FutureTask khỏi queue nhưng chưa cancel nó.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class RemoveWithoutCancelDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(2));

        CountDownLatch workerStarted = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                workerStarted.countDown();
                try {
                    releaseWorker.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            workerStarted.await();

            FutureTask<String> queued =
                    new FutureTask<>(() -> "completed");

            executor.execute(queued);

            boolean removed = executor.remove(queued);
            System.out.println("removed = " + removed); // true
            System.out.println("done = " + queued.isDone()); // false

            // Không gọi queued.get() ở đây:
            // Future chưa hoàn tất và task đã bị lấy khỏi queue.
            queued.cancel(false);
            System.out.println("cancelled = " + queued.isCancelled()); // true
        } finally {
            releaseWorker.countDown();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Sau khi remove(queued) trả true, task không còn được worker lấy từ queue. Tuy nhiên queued.isDone() vẫn là false vì thao tác remove không chạm vào trạng thái FutureTask. Lời gọi queued.get() tại thời điểm đó sẽ chờ cho đến khi task được chạy hoặc được cancel.

Ví dụ chủ động gọi cancel(false) sau khi remove để chuyển Future sang trạng thái kết thúc. Vì task chưa chạy, cancellation thành công và waiter sẽ nhận CancellationException nếu gọi get().

## 5. Vì sao submit() làm việc remove phức tạp hơn?

Khi gọi:

~~~java
Future<String> future = executor.submit(() -> calculate());
~~~

AbstractExecutorService thường bọc Callable hoặc Runnable vào một đối tượng RunnableFuture, thường là FutureTask, rồi mới đưa wrapper đó cho execute(). Queue lưu **wrapper**, không nhất thiết lưu đối tượng Callable hoặc Runnable ban đầu mà caller truyền vào.

Vì vậy, đoạn sau không nhất thiết loại được task đã submit:

~~~java
Runnable original = () -> calculate();
Future<?> future = executor.submit(original);

executor.remove(original); // Có thể false: queue giữ wrapper FutureTask.
~~~

remove() cần đúng đối tượng Runnable đang nằm trong queue. Future<?> là kiểu API trả về, không cam kết mọi implementation đều cho phép ép nó thành Runnable. Một số implementation JDK dùng FutureTask làm wrapper, nhưng ứng dụng không nên dựa vào chi tiết đó khi chỉ có hợp đồng Future.

Nếu cần chủ động remove một task cụ thể, có thể tự tạo FutureTask, giữ cùng đối tượng dưới cả hai vai trò và giao nó bằng execute():

~~~java
FutureTask<String> task = new FutureTask<>(() -> calculate());

executor.execute(task);

// Khi cần hủy task:
task.cancel(false);
executor.remove(task);
~~~

Ở đây task chính là Runnable được đưa vào queue và cũng là Future handle. Mẫu này làm rõ mối liên hệ giữa task và Future, nhưng vẫn cần xử lý race với worker: nếu worker đã lấy task, remove có thể trả false; cancellation vẫn là thao tác cần thiết để cập nhật Future.

Với task đã gửi qua submit(), thường chỉ cần giữ Future để gọi cancel(). Nếu cần dọn wrapper đã cancel khỏi queue, purge() là API phù hợp hơn việc cố ép Future thành Runnable.

## 6. Cancel trước, rồi mới dọn queue

Quy trình thường an toàn và dễ hiểu là:

1. Gọi future.cancel(mayInterruptIfRunning) để Future chuyển sang trạng thái cancelled nếu có thể.
2. Nếu đang dùng ThreadPoolExecutor và cần giải phóng queue ngay, gọi remove(task) với đúng Runnable handle hoặc gọi purge() để dọn Future đã bị hủy.
3. Không tiếp tục chờ kết quả bình thường; caller phải xử lý CancellationException.
4. Nếu task đã chạy, task cần hợp tác với interrupt và giải phóng tài nguyên.

~~~java
FutureTask<String> task = new FutureTask<>(() -> performWork());
executor.execute(task);

// Khi yêu cầu nghiệp vụ hủy công việc:
boolean cancelled = task.cancel(true);
boolean removed = executor.remove(task);

System.out.println("cancelled = " + cancelled);
System.out.println("removed from queue = " + removed);
~~~

Gọi cancel trước giúp waiter được đánh thức và Future có trạng thái kết thúc. Nếu task còn trong queue, remove có thể giải phóng vị trí ngay. Nếu worker đã lấy task, remove thường không thành công nhưng cancel(true) có thể gửi interrupt đến thread đang chạy.

Một cách khác khi có nhiều FutureTask đã cancel là:

~~~java
task.cancel(false);
executor.purge();
~~~

purge() duyệt queue và cố gắng loại các Future đã bị hủy. Nó không thay thế cancel(): purge chỉ dọn các task đã mang trạng thái cancelled.

## 7. purge() khác remove() như thế nào?

| API | Đối tượng xử lý | Tác động lên Future | Mục đích |
| --- | --- | --- | --- |
| remove(task) | Một Runnable cụ thể | Không tự cancel | Xóa task cụ thể khỏi queue |
| purge() | Các Runnable trong queue là Future đã cancelled | Không tạo cancellation; Future phải bị cancel trước | Dọn queue khỏi task đã hủy |
| Future.cancel(...) | Trạng thái Future | Chuyển Future sang cancelled nếu thành công, có thể interrupt worker | Kết thúc handle và giải phóng waiter |
| shutdownNow() | Worker đang chạy và task đang chờ | Không tự động hoàn tất mọi Future đang chờ | Dừng nhận/chạy task và trả task chưa bắt đầu |

Ví dụ:

~~~java
FutureTask<Void> first = new FutureTask<>(() -> doWork());
FutureTask<Void> second = new FutureTask<>(() -> doMoreWork());

executor.execute(first);
executor.execute(second);

first.cancel(false);
second.cancel(false);

// Các Future đã cancelled; purge dọn wrapper khỏi work queue.
executor.purge();
~~~

Sau khi cancel, get() trên từng Future ném CancellationException. Việc purge chỉ giúp queue không tiếp tục giữ tham chiếu đến các task đã bị hủy, đặc biệt hữu ích khi queue có backlog lớn.

Không cần gọi purge sau mọi lần cancel trong mọi hệ thống. Hãy cân nhắc tần suất hủy, dung lượng queue và nhu cầu giải phóng tham chiếu. purge() có chi phí duyệt queue; nếu queue nhỏ hoặc task được lấy ra nhanh, việc gọi quá thường xuyên có thể không mang lại lợi ích tương xứng.

## 8. Rejection policy có thể khiến Future không bao giờ hoàn tất

Một vấn đề nghiêm trọng khác xuất hiện khi queue đầy hoặc executor đã shutdown. ThreadPoolExecutor gọi RejectedExecutionHandler. Một số policy loại bỏ task mà không ném lỗi.

Khi dùng submit(), executor tạo Future wrapper trước rồi gọi execute(wrapper). Nếu rejection handler **âm thầm bỏ wrapper**, submit() có thể trả Future cho caller dù task sẽ không bao giờ được chạy. Future vẫn chưa hoàn tất, nên get() có thể chờ vô hạn.

| Rejection policy | Khi queue đầy và executor còn hoạt động | Khi executor đã shutdown | Rủi ro với Future |
| --- | --- | --- | --- |
| AbortPolicy | Ném RejectedExecutionException | Ném RejectedExecutionException | Caller biết task bị từ chối ngay |
| CallerRunsPolicy | Chạy task trên thread gọi submit | Bỏ task | Trường hợp shutdown có thể để Future pending |
| DiscardPolicy | Bỏ task mới, không báo lỗi | Bỏ task | Future của task bị bỏ có thể pending vô hạn |
| DiscardOldestPolicy | Bỏ task ở đầu queue rồi thử submit task mới | Không chạy lại task | Future của task cũ bị bỏ có thể pending; task mới khi shutdown cũng có thể pending |

### 8.1. DiscardPolicy

DiscardPolicy không ném exception và không tự cancel Future của task bị bỏ. Vì vậy caller có thể nhận Future như thể task đã được nhận, rồi chờ get() mãi.

### 8.2. DiscardOldestPolicy

Policy này lấy task ở đầu queue ra để nhường chỗ cho task mới rồi thử submit lại task mới. Task cũ bị loại khỏi queue không được tự động cancel. Nếu task cũ là FutureTask, handle của nó có thể vẫn ở trạng thái NEW.

Ngoài ra, nếu executor đã shutdown, policy không thực thi lại task mới. Future của task mới cũng có thể chưa hoàn tất nếu handler không báo lỗi hoặc cancel.

### 8.3. CallerRunsPolicy

Khi queue đầy nhưng executor còn hoạt động, task chạy ngay trên thread gọi submit. Khi đó Future có thể hoàn tất bình thường trước khi submit trả về. Nhưng nếu executor đã shutdown, policy không chạy task và bỏ nó; Future được tạo bởi submit có thể vẫn pending.

**Với task có Future handle, không chọn rejection policy bỏ task âm thầm nếu chưa có quy tắc kết thúc Future tương ứng.**

## 9. Ví dụ: submit với DiscardPolicy tạo Future pending

Ví dụ sau cố tình dùng pool một worker và queue một phần tử. Task đầu giữ worker, task thứ hai lấp queue, task thứ ba bị DiscardPolicy loại bỏ.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class DiscardFutureDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.DiscardPolicy());

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.submit(() -> {
                started.countDown();
                release.await();
                return "worker released";
            });

            started.await();

            Future<String> queued = executor.submit(() -> "queued");
            Future<String> discarded = executor.submit(() -> "discarded");

            System.out.println("queued done = " + queued.isDone()); // false
            System.out.println("discarded done = " + discarded.isDone()); // false

            try {
                discarded.get(100, TimeUnit.MILLISECONDS);
            } catch (TimeoutException expected) {
                System.out.println("discarded Future is still pending");
            }

            // Phải kết thúc Future đã bị bỏ để caller không chờ mãi.
            discarded.cancel(false);
            queued.cancel(false);
        } finally {
            release.countDown();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Kết quả quan trọng là Future của task bị bỏ vẫn có thể có isDone() == false. Timeout trong ví dụ chỉ kết thúc lần chờ có thời hạn; nó không tự sửa trạng thái Future. cancel(false) mới chuyển handle sang cancelled và làm waiter được đánh thức.

Trong ứng dụng, cần có cách nhận biết task nào bị bỏ để cancel đúng handle. Nếu handler bỏ task nhưng không trả thông tin cho caller, việc theo dõi Future có thể rất khó; vì vậy AbortPolicy thường dễ xử lý hơn khi không thể mất task im lặng.

## 10. Viết rejection handler có ý thức về Future

Một lựa chọn là từ chối task bằng exception để caller biết rõ việc submit thất bại. Đây là hành vi mặc định của AbortPolicy:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 4, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Nếu nghiệp vụ muốn Future bị từ chối chuyển sang trạng thái cancelled thay vì ném exception, có thể dùng handler chủ động cancel các task có kiểu Future:

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;

public final class CancelRejectedFuturePolicy
        implements RejectedExecutionHandler {

    @Override
    public void rejectedExecution(
            Runnable task, ThreadPoolExecutor executor) {
        if (task instanceof Future<?>) {
            ((Future<?>) task).cancel(false);
            return;
        }

        throw new RejectedExecutionException(
                "Task rejected by executor");
    }
}
~~~

Handler này bảo đảm task Future bị từ chối được chuyển sang cancelled, để caller không chờ vô hạn. Với task không phải Future, handler ném exception để không bỏ công việc một cách âm thầm.

Cần lựa chọn chính sách theo hợp đồng hệ thống. Có hệ thống cần báo lỗi overload cho API caller; có hệ thống muốn trả Future cancelled; có hệ thống phải ghi nhận task vào durable queue để retry. Không có rejection handler nào tự giải quyết được yêu cầu nghiệp vụ nếu chưa xác định task bị từ chối có được phép mất hay không.

Nếu dùng DiscardOldestPolicy hoặc tự viết policy loại task cũ, handler phải xử lý cả **Future của task cũ bị lấy khỏi queue** lẫn task mới đang bị từ chối. Chỉ cancel Future của task mới là chưa đủ. Việc tự thao tác queue trong rejection handler cần tính đến cạnh tranh với worker và trạng thái shutdown; hãy ưu tiên policy đơn giản, dễ kiểm chứng.

## 11. shutdownNow() và những Future của task chưa bắt đầu

shutdownNow() cố gắng interrupt các worker đang thực thi, dừng xử lý các task đang chờ và trả về danh sách Runnable chưa bắt đầu. Nó là yêu cầu dừng mạnh hơn shutdown(), nhưng không phải lời hứa rằng mọi computation sẽ dừng ngay.

Một điểm cần chú ý: **task được trả về trong danh sách chưa chắc đã có Future tự động chuyển sang cancelled**. Nếu caller đang giữ Future cho một task chưa bắt đầu, việc task không còn được thực thi không tự hoàn tất handle đó.

~~~java
List<Runnable> neverStarted = executor.shutdownNow();

for (Runnable task : neverStarted) {
    if (task instanceof Future<?>) {
        ((Future<?>) task).cancel(false);
    }
}
~~~

Đoạn trên xử lý được các task trong danh sách mà chính Runnable cũng triển khai Future, như FutureTask thường được dùng khi submit qua các implementation chuẩn. Nhưng không phải mọi executor hoặc wrapper đều bảo đảm task trả về có thể cast thành Future. Nếu ứng dụng dùng task wrapper riêng, cần có registry ánh xạ wrapper với Future handle hoặc thiết kế wrapper triển khai cả Runnable và Future.

Một quy trình shutdown có quản lý có thể gồm:

1. Ngừng nhận công việc mới bằng shutdown().
2. Chờ một khoảng thời gian để task đã nhận hoàn tất.
3. Nếu quá hạn, gọi shutdownNow().
4. Với các task chưa bắt đầu được trả về, cancel các Future handle tương ứng.
5. Chờ worker kết thúc trong giới hạn thời gian; task đang chạy phải hợp tác với interrupt.
6. Báo cáo các task không dừng được và xử lý theo chính sách vận hành.

Không nên giả định shutdownNow() đồng nghĩa mọi Future đều đã done. Hãy kiểm tra từng handle hoặc dùng cơ chế quản lý task rõ ràng.

## 12. Race giữa worker lấy task, remove và cancel

Các thao tác submit, worker dequeue, remove và cancel có thể xảy ra đồng thời. Vì vậy kết quả của remove() phải được diễn giải đúng.

| Thời điểm | Có thể xảy ra | Hành động phù hợp |
| --- | --- | --- |
| Task vẫn trong queue | remove có thể thành công | Cancel Future rồi dọn queue |
| Worker vừa lấy task khỏi queue | remove có thể trả false | Cancel Future; nếu đang chạy, cân nhắc interrupt |
| Task đang chạy | remove không dừng worker | Dùng Future.cancel(true) nếu muốn yêu cầu interrupt |
| Task vừa hoàn tất | cancel thường trả false | Lấy kết quả hoặc xử lý exception |
| Task đã cancelled nhưng còn trong queue | Future đã terminal, queue còn giữ wrapper | Gọi purge hoặc remove |
| Executor shutdown trong lúc submit | Rejection handler quyết định kết quả | Bảo đảm handler báo lỗi hoặc terminal hóa Future |

Mẫu hủy theo handle:

~~~java
boolean cancelled = future.cancel(true);

// Nếu giữ chính FutureTask được enqueue:
boolean removed = executor.remove(futureTask);

// Có thể dọn các FutureTask cancelled còn sót:
executor.purge();
~~~

Không dùng giá trị trả về của remove để quyết định có cần cancel hay không. Nếu remove trả false, task có thể đã được worker lấy ra, hoặc đã hoàn tất, hoặc không còn trong queue vì một lý do khác. Future vẫn cần được kiểm tra và xử lý theo trạng thái.

Nếu Future được trả về từ một submit() tổng quát, không chắc nó có thể ép sang Runnable để remove. Khi đó giữ Future để cancel và dùng purge để dọn wrapper cancelled khỏi queue là cách phù hợp với ThreadPoolExecutor chuẩn.

## 13. get(), timeout và waiter được đánh thức khi nào?

Future.get() chờ Future đi đến trạng thái terminal. Các trạng thái terminal gồm hoàn tất bình thường, hoàn tất bằng exception hoặc cancelled. Queue removal không phải terminal state.

| Thao tác | Future.get() đang chờ sẽ ra sao? |
| --- | --- |
| Task được worker chạy và trả kết quả | Trả kết quả |
| Task được worker chạy và ném exception | Ném ExecutionException |
| Gọi cancel() thành công | Ném CancellationException |
| Chỉ gọi remove(task) | Tiếp tục chờ nếu Future chưa terminal |
| Chỉ gọi purge() | Không làm Future chưa terminal hoàn tất |
| get(timeout, unit) hết thời gian | Ném TimeoutException; Future vẫn có thể pending |
| shutdownNow() lấy task khỏi queue | Không tự bảo đảm Future tương ứng terminal |

Timeout là giới hạn chờ của caller, không phải deadline thực thi và cũng không phải cancellation. Nếu caller muốn khi timeout thì hủy task, phải viết chính sách rõ:

~~~java
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    future.cancel(true);
    throw e;
}
~~~

Sau khi cancel, caller cần hiểu task có thể vẫn đang dọn dẹp hoặc tiếp tục một đoạn code không hợp tác interrupt. Future có thể đã báo cancelled trong khi worker chưa hoàn toàn thoát khỏi phương thức task.

## 14. Cancellation không bảo đảm computation dừng ngay

cancel(false) và cancel(true) đều có thể làm Future chuyển sang trạng thái cancelled nếu cancellation thành công, nhưng khác nhau ở yêu cầu interrupt:

- cancel(false) không yêu cầu interrupt thread đang chạy. Nếu task chưa bắt đầu, nó có thể bị ngăn không cho chạy; nếu task đã chạy, computation có thể tiếp tục dù Future đã cancelled.
- cancel(true) yêu cầu interrupt thread đang chạy nếu Future implementation biết worker thực thi. Task cần kiểm tra interrupt hoặc sử dụng thao tác blocking có thể bị interrupt.
- isDone() và isCancelled() phản ánh trạng thái Future, không phải bằng chứng tuyệt đối rằng worker đã hoàn tất cleanup.
- Side effect đã thực hiện trước khi hủy không tự rollback.

Ví dụ task hợp tác với interrupt:

~~~java
Runnable work = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            processNextChunk();
        }
    } finally {
        closeCurrentResource();
    }
};
~~~

Nếu processNextChunk() có thể block, nên dùng API có hỗ trợ interrupt hoặc timeout. Khi bắt InterruptedException, không nên bỏ qua; có thể truyền tiếp hoặc khôi phục interrupt status rồi kết thúc. Hủy Future là một phần của giao thức điều khiển task, không thay thế transaction, rollback hoặc cơ chế bù trừ nghiệp vụ.

## 15. Không thao tác trực tiếp work queue như một API submit thông thường

ThreadPoolExecutor.getQueue() cung cấp hàng đợi nội bộ chủ yếu cho mục đích monitoring và debugging. Không nên dùng nó như API gửi task thay cho execute() hoặc submit(), hoặc tự ý thêm/xóa task mà không hiểu các invariant của executor.

- Dùng execute()/submit() để gửi task.
- Dùng remove(task) khi thật sự cần loại một Runnable cụ thể.
- Dùng purge() để dọn Future task đã cancel.
- Dùng shutdown()/shutdownNow() cho vòng đời executor.
- Dùng Future handle để cancel và theo dõi trạng thái.

Với ScheduledThreadPoolExecutor, có chính sách riêng setRemoveOnCancelPolicy để cấu hình việc loại task đã cancel khỏi queue delay. Đây là API của ScheduledThreadPoolExecutor, **không phải phương thức của ThreadPoolExecutor thông thường**. Không nên nhầm hai loại executor hoặc mặc định rằng mọi pool đều tự xóa Future cancelled khỏi queue ngay lập tức.

## 16. Thiết kế registry để quản lý task và Future cùng nhau

Trong ứng dụng lớn, task có thể được submit từ nhiều thành phần và bị hủy từ một thành phần khác. Nếu chỉ giữ Future nhưng không biết task wrapper trong queue, hoặc chỉ giữ Runnable mà không biết Future, quy trình cleanup dễ thiếu bước.

Một cách thiết kế là lưu một handle nội bộ gồm ID nghiệp vụ và FutureTask:

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.FutureTask;
import java.util.concurrent.ThreadPoolExecutor;

final class ManagedTasks {
    private final ThreadPoolExecutor executor;
    private final Map<String, FutureTask<?>> tasks =
            new ConcurrentHashMap<>();

    ManagedTasks(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    void submit(String id, Runnable action) {
        FutureTask<Void> task = new FutureTask<>(action, null);
        FutureTask<?> previous = tasks.putIfAbsent(id, task);

        if (previous != null) {
            throw new IllegalArgumentException("Duplicate task id: " + id);
        }

        try {
            executor.execute(task);
        } catch (RuntimeException rejected) {
            tasks.remove(id, task);
            task.cancel(false);
            throw rejected;
        }
    }

    boolean cancel(String id) {
        FutureTask<?> task = tasks.get(id);
        if (task == null) {
            return false;
        }

        boolean cancelled = task.cancel(true);
        executor.remove(task);
        executor.purge();
        return cancelled;
    }
}
~~~

Đây là khung minh họa cho một registry nhỏ. Ứng dụng đầy đủ còn cần loại entry khỏi map khi task hoàn tất, xác định ID có được tái sử dụng không, ghi nhận lỗi và bảo đảm vòng đời registry gắn với executor. Có thể mở rộng bằng subclass FutureTask override done() để xóa entry, nhưng cần thiết kế tránh callback chạy trước khi registry đã lưu task.

Điểm chính là registry giữ được **cả danh tính Runnable đã enqueue lẫn Future handle**. Điều này giúp cancel, remove và quan sát task nhất quán hơn. Không nên chỉ dựa vào việc ép kiểu Future trả về từ một ExecutorService bất kỳ thành Runnable.

## 17. Kiểm thử các tình huống Future bị bỏ khỏi queue

Một bộ test nên xác nhận trạng thái Future và hành vi của waiter, không chỉ kiểm tra queue size.

Các tình huống quan trọng:

1. **Remove nhưng không cancel:** remove trả true, Future vẫn chưa done; get có timeout sẽ ném TimeoutException.
2. **Cancel rồi remove:** Future chuyển cancelled, get ném CancellationException, queue được dọn.
3. **Purge:** Future đã cancelled trước đó bị loại khỏi queue; trạng thái Future vẫn cancelled.
4. **DiscardPolicy:** task submit khi queue đầy có thể nhận Future pending.
5. **DiscardOldestPolicy:** Future của task cũ bị lấy khỏi queue vẫn có thể pending.
6. **CallerRunsPolicy sau shutdown:** task bị bỏ thay vì chạy, Future có thể pending.
7. **AbortPolicy:** submit bị từ chối bằng RejectedExecutionException; caller biết việc nhận task thất bại.
8. **shutdownNow:** task chưa bắt đầu được trả về; Future tương ứng cần được terminal hóa theo chính sách.
9. **Race remove/dequeue:** remove có thể false vì worker đã lấy task; cancellation vẫn phải xử lý.
10. **Cancel(true):** Future có thể cancelled trước khi worker hoàn tất cleanup; kiểm tra cả trạng thái Future và việc task thực sự thoát.

Không dùng Thread.sleep() để giả định worker đã vào trạng thái cụ thể. Dùng CountDownLatch, Semaphore hoặc cơ chế đồng bộ trong test để điều khiển thời điểm worker bắt đầu và nhả queue. Test nên có timeout hữu hạn để không treo suite nếu Future bị bỏ quên.

## 18. Checklist tránh Future bị treo

Trước khi dùng remove, rejection handler hoặc shutdown:

1. **Giữ Future handle:** Caller nào chịu trách nhiệm chờ và hủy kết quả?
2. **Biết task wrapper:** Queue đang chứa Runnable gốc hay FutureTask được submit tạo ra?
3. **Phân biệt remove và cancel:** Nếu task bị loại khỏi queue, Future sẽ chuyển sang trạng thái terminal bằng cách nào?
4. **Xử lý waiter:** Thread đang gọi get() có nhận kết quả, exception hay CancellationException không?
5. **Chọn rejection policy:** Policy có âm thầm bỏ task hoặc task cũ mà không cancel Future không?
6. **Dọn queue:** Khi Future đã cancel, có cần remove hoặc purge để giải phóng tham chiếu không?
7. **Xử lý shutdownNow:** Future của các task chưa bắt đầu được trả về có được cancel không?
8. **Hợp tác interrupt:** Task đang chạy có kiểm tra interrupt và cleanup tài nguyên không?
9. **Định nghĩa timeout:** Timeout chỉ kết thúc chờ hay sẽ kích hoạt cancellation?
10. **Kiểm tra race:** Worker có thể dequeue task trước khi remove không?
11. **Không phụ thuộc wrapper nội bộ:** Không ép Future thành Runnable nếu hợp đồng API không bảo đảm.
12. **Kiểm thử waiter:** Có test chứng minh Future không bị pending vô thời hạn sau mọi đường loại bỏ không?

Một quy tắc dễ nhớ: **remove thay đổi membership của queue; cancel thay đổi trạng thái Future; purge dọn các Future đã cancel khỏi queue**. Khi task có Future handle bị loại bỏ hoặc bị rejection handler bỏ qua, ứng dụng phải quyết định rõ cách kết thúc handle để mọi bên chờ đều nhận được kết quả, exception hoặc cancellation thay vì chờ vô hạn.
