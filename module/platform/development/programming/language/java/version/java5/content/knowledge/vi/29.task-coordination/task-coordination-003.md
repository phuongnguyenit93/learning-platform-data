# await, countDown và quan hệ bộ nhớ của latch

## 1. CountDownLatch dùng để phối hợp điều gì?

Trong một chương trình đa luồng, có lúc một luồng cần chờ một nhóm công việc hoặc một sự kiện hoàn tất trước khi tiếp tục. Ví dụ:

- Luồng chính chờ ba worker hoàn tất xử lý dữ liệu.
- Các worker chờ ứng dụng chuẩn bị cấu hình xong rồi mới bắt đầu.
- Một bước tổng hợp chờ tất cả tác vụ con hoàn thành.
- Một bài kiểm thử chờ các luồng đi đến một điểm xác định trước khi tiếp tục.

`CountDownLatch` trong `java.util.concurrent` cung cấp cơ chế phối hợp bằng một bộ đếm giảm dần. Latch được tạo với một số đếm ban đầu. Mỗi lần gọi `countDown()` giảm bộ đếm một đơn vị; các luồng gọi `await()` chờ cho đến khi bộ đếm về 0.

Hai thao tác chính:

- **`countDown()`:** báo một phần công việc hoặc một sự kiện đã hoàn tất; thao tác không chờ.
- **`await()`:** chặn luồng gọi cho đến khi bộ đếm về 0, hoặc luồng bị interrupt.

CountDownLatch được giới thiệu trong Java 5 và vẫn là công cụ chuẩn, hữu ích để phối hợp tác vụ trong Java hiện đại. Đây là latch một lần: khi về 0, nó không thể được reset để dùng cho vòng tiếp theo.

## 2. Cách hoạt động của bộ đếm

Giả sử tạo latch với count bằng 3:

~~~text
Khởi tạo: count = 3

Worker A gọi countDown()  -> count = 2
Worker B gọi countDown()  -> count = 1
Worker C gọi countDown()  -> count = 0

Các luồng đang await() được phép tiếp tục.
~~~

Một số quy tắc:

- Count ban đầu phải không âm; truyền số âm cho constructor sẽ gây `IllegalArgumentException`.
- Count bằng 0 nghĩa là latch mở ngay từ đầu; `await()` trả về ngay.
- `countDown()` giảm count nếu count còn lớn hơn 0.
- Khi count đã bằng 0, các lần `countDown()` tiếp theo không làm thay đổi trạng thái.
- `countDown()` không chờ các luồng khác và không yêu cầu luồng gọi phải sở hữu lock.
- Bất kỳ luồng nào cũng có thể gọi `countDown()`; latch không gắn một count cụ thể với một thread cụ thể.

CountDownLatch chỉ biết số lần giảm bộ đếm, không biết danh tính worker nào đã hoàn tất và cũng không xác minh công việc có thành công hay không.

## 3. await() chờ đến khi count bằng 0

Phương thức cơ bản:

~~~java
CountDownLatch done = new CountDownLatch(3);

// Luồng điều phối:
done.await();
System.out.println("Tất cả tín hiệu hoàn tất đã đến");
~~~

`await()` có thể chờ vô thời hạn nếu không đủ số lần `countDown()`. Nó trả về bình thường khi count về 0.

Nếu luồng đang chờ bị interrupt, `await()` ném `InterruptedException`. Khi đó luồng gọi không tiếp tục như thể latch đã mở; caller cần xử lý yêu cầu hủy hoặc shutdown theo chính sách ứng dụng.

Một latch có thể có nhiều waiter. Khi count về 0, tất cả waiter đang chờ đều được mở khóa để tiếp tục. Các waiter vẫn cần được scheduler cấp CPU; latch không bảo đảm tất cả chạy ngay cùng một thời điểm.

## 4. countDown() báo hoàn tất mà không chờ

`countDown()` không block để chờ latch mở. Worker chỉ báo rằng một phần công việc đã đến điểm hoàn tất:

~~~java
final CountDownLatch done = new CountDownLatch(2);

Runnable worker = new Runnable() {
    @Override
    public void run() {
        try {
            performWork();
        } finally {
            done.countDown();
        }
    }
};
~~~

Nếu count ban đầu là 2, hai lần gọi `countDown()` sẽ mở latch. Worker thứ nhất không phải đợi worker thứ hai gọi `countDown()`.

Đặt `countDown()` ở `finally` khi ý nghĩa của count là “task đã kết thúc”, bất kể thành công hay thất bại. Nếu chỉ gọi khi thành công, một task lỗi có thể khiến latch không bao giờ về 0 và luồng điều phối chờ mãi.

Nếu nghiệp vụ cần đếm riêng số task thành công, hãy lưu kết quả hoặc bộ đếm thành công riêng; đừng dùng latch completion như bộ đếm success.

## 5. Mẫu fan-out / fan-in

Một mẫu phổ biến:

1. Luồng điều phối tạo nhiều task.
2. Các task chạy độc lập.
3. Mỗi task gọi `countDown()` khi kết thúc.
4. Luồng điều phối gọi `await()` để chờ toàn bộ nhóm.

~~~text
                 Coordinator
                      |
          +-----------+-----------+
          |           |           |
          v           v           v
        Task A      Task B      Task C
          |           |           |
       countDown  countDown   countDown
          |           |           |
          +-----------+-----------+
                      |
                  count = 0
                      |
                      v
              Coordinator tiếp tục
~~~

Đây là fan-out/fan-in: chia công việc ra nhiều nhánh rồi hội tụ tại một điểm đồng bộ.

CountDownLatch không tự tạo thread hoặc submit task. Nó chỉ phối hợp các luồng đã được khởi chạy bằng Thread, ExecutorService hoặc cơ chế khác.

## 6. Ví dụ chờ nhiều worker hoàn tất

Ví dụ dùng ExecutorService để chạy ba tác vụ độc lập. Mỗi task ghi kết quả vào vị trí riêng rồi giảm latch trong `finally`.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class WorkerCompletionDemo {
    private static String compute(int index) throws Exception {
        return "result-" + index;
    }

    public static void main(String[] args) throws InterruptedException {
        final int taskCount = 3;
        final CountDownLatch done = new CountDownLatch(taskCount);
        final String[] results = new String[taskCount];
        final Exception[] failures = new Exception[taskCount];

        ExecutorService pool = Executors.newFixedThreadPool(taskCount);

        try {
            for (int i = 0; i < taskCount; i++) {
                final int index = i;

                pool.execute(new Runnable() {
                    @Override
                    public void run() {
                        try {
                            results[index] = compute(index);
                        } catch (Exception ex) {
                            failures[index] = ex;
                        } finally {
                            done.countDown();
                        }
                    }
                });
            }

            pool.shutdown();

            boolean completed = done.await(30, TimeUnit.SECONDS);
            if (!completed) {
                pool.shutdownNow();
                throw new IllegalStateException("Timed out waiting for workers");
            }

            // Chỉ đọc sau khi latch đã về 0.
            for (int i = 0; i < taskCount; i++) {
                if (failures[i] != null) {
                    System.err.println("Task " + i + " failed: " + failures[i]);
                } else {
                    System.out.println(results[i]);
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Trong ví dụ, mỗi task ghi vào index riêng nên không có hai worker cùng sửa một phần tử mảng. Worker ghi kết quả hoặc lỗi trước khi gọi `countDown()`. Coordinator chỉ đọc các mảng sau khi `await()` trả về thành công vì count đã về 0.

Trong hệ thống thực tế, cần xử lý cả trường hợp task bị từ chối khi submit. Nếu một task không được tiếp nhận nhưng latch vẫn tính task đó, count sẽ không về 0. Khi việc submit thất bại, caller phải dừng quy trình chờ, xử lý phần task đã nhận và đóng executor theo chính sách rõ ràng.

## 7. Dùng latch làm start gate

CountDownLatch cũng có thể giữ các worker ở trạng thái chờ cho đến khi luồng điều phối phát tín hiệu bắt đầu.

~~~java
final CountDownLatch start = new CountDownLatch(1);

Runnable worker = new Runnable() {
    @Override
    public void run() {
        try {
            start.await();
            performWork();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
};

// Khởi chạy các worker trước.
// Sau khi chuẩn bị xong tài nguyên:
start.countDown();
~~~

Vì count ban đầu là 1, mọi worker gọi `await()` đều chờ. Một lần `countDown()` của coordinator đưa count về 0 và mở latch cho tất cả waiter.

Start gate hữu ích để:

- Khởi động đồng thời một nhóm worker sau bước chuẩn bị.
- Trong benchmark, bảo đảm các thread đã sẵn sàng trước khi bắt đầu đo.
- Trong kiểm thử, điều phối các luồng đến cùng một điểm trước khi kích hoạt hành động cạnh tranh.

Đây vẫn là tín hiệu một lần. Nếu cần nhiều vòng start/stop có thể tái sử dụng, hãy chọn công cụ đồng bộ có chu kỳ hoặc tạo latch mới cho mỗi vòng.

## 8. Quan hệ bộ nhớ: happens-before qua countDown và await

CountDownLatch không chỉ đếm. Nó còn cung cấp bảo đảm memory consistency quan trọng:

**Các hành động trong một luồng trước khi gọi `countDown()` happen-before các hành động sau khi một luồng khác `await()` thành công sau khi count về 0.**

Điều này có nghĩa dữ liệu được worker ghi trước `countDown()` được công bố cho luồng điều phối sau khi luồng đó thoát khỏi `await()` thành công.

Ví dụ:

~~~java
final String[] result = new String[1];
final CountDownLatch done = new CountDownLatch(1);

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        result[0] = "ready";
        done.countDown();
    }
});

worker.start();
done.await();

System.out.println(result[0]); // ready
~~~

Worker ghi `result[0]` trước khi gọi `countDown()`. Main thread chỉ đọc sau khi `await()` trả về thành công. Quan hệ happens-before bảo đảm main thread nhìn thấy thao tác ghi trước đó theo Java Memory Model.

Với một latch đếm nhiều worker, mỗi worker cần ghi dữ liệu của mình trước lần `countDown()` tương ứng. Khi count về 0 và await thành công, luồng điều phối có thể đọc các kết quả đã được công bố theo giao thức này.

## 9. Latch công bố dữ liệu, không biến mọi dữ liệu thành thread-safe

Bảo đảm happens-before có phạm vi rõ ràng: các hành động trước `countDown()` được công bố tới các hành động sau một `await()` thành công tương ứng.

Nó không có nghĩa:

- Object mutable tự trở thành thread-safe.
- Hai worker có thể cùng sửa một object mà không đồng bộ.
- Dữ liệu được sửa sau `countDown()` cũng tự động an toàn.
- Luồng điều phối được phép đọc kết quả trước khi latch về 0.
- Latch tạo transaction cho nhiều thao tác hoặc nhiều hệ thống bên ngoài.

Ví dụ không an toàn:

~~~java
final List<String> shared = new ArrayList<String>();
final CountDownLatch done = new CountDownLatch(2);

// Hai worker cùng gọi shared.add(...) mà không có đồng bộ.
~~~

CountDownLatch không bảo vệ cấu trúc ArrayList trong lúc hai worker cùng sửa. Việc mỗi worker gọi `countDown()` sau đó không thể sửa chữa race đã xảy ra trong quá trình `add`.

Hãy bảo vệ dữ liệu trong lúc các worker cùng truy cập bằng lock, concurrent collection hoặc thiết kế ownership riêng. Latch chỉ là điểm hội tụ và công bố kết quả sau khi công việc hoàn tất.

## 10. await(timeout, unit): chờ có giới hạn

Overload có timeout:

~~~java
boolean completed = done.await(5, TimeUnit.SECONDS);

if (completed) {
    System.out.println("Latch đã mở");
} else {
    System.out.println("Hết thời gian chờ, count có thể vẫn lớn hơn 0");
}
~~~

Giá trị trả về:

- `true`: count đã về 0 trước khi timeout.
- `false`: hết thời hạn mà latch chưa mở.

Timed await giúp luồng điều phối tránh chờ vô hạn. Tuy nhiên, timeout chỉ kết thúc lần chờ của caller; nó **không tự hủy worker**, không gọi `shutdownNow()` và không giảm count thay cho các task chưa xong.

Sau khi timeout, worker vẫn có thể tiếp tục chạy và gọi `countDown()` về sau. Nếu caller muốn dừng công việc, phải gửi yêu cầu hủy riêng qua Future.cancel, interrupt, shutdownNow hoặc cơ chế hủy của ứng dụng.

Không đọc kết quả mutable mà worker vẫn đang ghi chỉ vì timed await đã trả về false. Khi chưa có latch completion, chưa có bảo đảm rằng toàn bộ worker đã công bố dữ liệu.

## 11. Interrupt khi gọi await

`await()` và `await(timeout, unit)` đều có thể ném `InterruptedException`. Điều này cho phép luồng chờ phản hồi yêu cầu dừng.

~~~java
try {
    done.await();
    continueAfterWorkers();
} catch (InterruptedException ex) {
    // Chọn một chính sách: truyền tiếp, hủy công việc hoặc khôi phục cờ.
    Thread.currentThread().interrupt();
    cancelRemainingWork();
}
~~~

Khi `InterruptedException` được ném, trạng thái interrupt thường đã được xóa. Nếu tầng hiện tại không truyền ngoại lệ lên và muốn giữ tín hiệu cho tầng gọi, khôi phục bằng `Thread.currentThread().interrupt()`.

Trong phương thức có thể khai báo `throws InterruptedException`, thường nên truyền ngoại lệ để caller quyết định chính sách hủy. Không bắt rồi bỏ qua, sau đó tiếp tục chờ vô hạn.

Khác với `Condition.await()`, CountDownLatch không gắn với một Lock mà caller phải giành lại trước khi xử lý interrupt. Latch là synchronizer độc lập; không cần acquire/unlock một lock bên ngoài để gọi `await()`.

## 12. Đếm hoàn tất khác với đếm thành công

Một lỗi thiết kế thường gặp là chỉ gọi `countDown()` khi task thành công:

~~~java
try {
    performWork();
    done.countDown(); // Nếu performWork ném exception, dòng này không chạy.
} catch (Exception ex) {
    logFailure(ex);
}
~~~

Nếu task lỗi, latch không nhận được tín hiệu và luồng điều phối có thể chờ mãi.

Nếu ý nghĩa latch là “mọi task đã kết thúc”, hãy giảm count trong finally:

~~~java
try {
    performWork();
    successes.incrementAndGet();
} catch (Exception ex) {
    failures.add(ex);
} finally {
    done.countDown();
}
~~~

Trong mẫu này, latch báo mọi task đã kết thúc; bộ đếm hoặc danh sách riêng mô tả số task thành công và lỗi. Khi await trả về, coordinator kiểm tra outcome rồi quyết định bước tiếp theo.

Nếu nghiệp vụ muốn chờ “đủ N task thành công”, cần thiết kế điều kiện và chính sách retry/failure riêng. CountDownLatch không tự hiểu thành công hay thất bại.

## 13. countDown phải tương ứng với count ban đầu

Giả sử latch được tạo với count 5 nhưng chỉ có bốn task thực sự được submit. Nếu không có đường xử lý cho task thứ năm, latch không bao giờ về 0.

Ngược lại, nếu một task gọi `countDown()` hai lần, latch có thể mở trước khi mọi công việc hoàn tất.

Hãy thiết lập invariant rõ ràng:

- Mỗi đơn vị công việc được tính vào count phải có đúng một đường giảm count.
- Mọi đường kết thúc của đơn vị đó, kể cả lỗi hoặc hủy, phải được xử lý theo chính sách.
- Không giảm count cho task chưa được đăng ký nếu điều đó làm sai ý nghĩa của latch.
- Nếu submit thất bại, không tiếp tục await như thể mọi task đã được tiếp nhận.

Ví dụ, với N task được submit thành công, count ban đầu là N và mỗi task giảm đúng một lần trong finally. Nếu submit một task thất bại, caller cần chuyển sang nhánh lỗi/hủy thay vì chờ N lần countdown không thể xảy ra.

CountDownLatch không phát hiện countdown thừa hoặc thiếu theo danh tính task. Đây là trách nhiệm của giao thức ứng dụng.

## 14. getCount chỉ để quan sát

`getCount()` trả về số đếm hiện tại dưới dạng long:

~~~java
long remaining = done.getCount();
System.out.println("Còn " + remaining + " tín hiệu");
~~~

Phương thức hữu ích cho logging, metric và chẩn đoán. Tuy nhiên, không nên dùng nó như một cơ chế kiểm tra rồi hành động:

~~~java
if (done.getCount() > 0) {
    // Không thể suy ra trạng thái sẽ giữ nguyên sau lần đọc này.
}
~~~

Một luồng khác có thể gọi `countDown()` ngay sau khi `getCount()` trả về. Vì vậy, giá trị chỉ phản ánh quan sát tại một thời điểm, không thay thế `await()` và không tạo một điều kiện nguyên tử với hành động tiếp theo.

Dùng `await()` nếu cần đồng bộ; dùng `getCount()` để quan sát tiến độ.

## 15. CountDownLatch không thể reset

Sau khi count về 0, latch luôn ở trạng thái mở. Gọi `countDown()` thêm không đóng latch lại và không thể đặt count về số ban đầu.

Nếu cần một cơ chế có thể dùng qua nhiều vòng:

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| Chờ một nhóm công việc hoàn tất đúng một lần | CountDownLatch |
| Một nhóm thread cố định gặp nhau tại từng phase và tái sử dụng barrier | CyclicBarrier |
| Phối hợp nhiều phase, có thể đăng ký hoặc deregister party | Phaser |
| Chờ kết quả của một task cụ thể | Future |
| Kết hợp nhiều stage bất đồng bộ và kết quả | CompletableFuture (Java 8+) |

Không tạo một CountDownLatch dùng chung rồi mong nó tự reset sau mỗi request. Tạo latch mới cho mỗi đợt công việc hoặc dùng synchronizer có chu kỳ phù hợp.

CyclicBarrier và Phaser không phải bản thay thế tự động cho mọi latch; mỗi công cụ có semantics khác nhau về số party, phase và hành vi khi một bên lỗi.

## 16. CountDownLatch so với Future và ExecutorService

CountDownLatch chỉ báo một điều kiện đếm đã hoàn tất. Nó không mang kết quả của task và không tự lưu exception của task.

| Khả năng | CountDownLatch | Future |
| --- | --- | --- |
| Chờ hoàn tất | Có | Có |
| Lấy kết quả trả về | Không | Có qua get() |
| Quan sát exception của task | Không tự động | Có qua ExecutionException |
| Hủy task | Không | Có cancel() |
| Chờ nhóm task | Có thể bằng count | Cần kết hợp nhiều Future hoặc API khác |
| Báo hiệu một sự kiện chung | Phù hợp | Không phải mục tiêu chính |

Có thể dùng CountDownLatch để chờ nhiều task trong khi lưu kết quả/lỗi vào cấu trúc riêng. Nếu mỗi task có kết quả độc lập và caller cần xử lý cancellation hoặc exception theo từng task, Future thường là abstraction phù hợp hơn.

Java 8+ có `CompletableFuture.allOf(...)` để phối hợp completion của nhiều stage và tiếp tục bằng callback/stage. Đây là lựa chọn hữu ích trong pipeline bất đồng bộ; CountDownLatch vẫn phù hợp khi cần một điểm chặn đồng bộ đơn giản.

## 17. Ví dụ kiểm thử phối hợp hai luồng

CountDownLatch giúp viết kiểm thử có thứ tự xác định thay vì dùng `Thread.sleep()` để hy vọng các luồng chạy đúng lúc.

~~~java
import java.util.concurrent.CountDownLatch;

public class LatchCoordinationTest {
    public static void main(String[] args) throws InterruptedException {
        final CountDownLatch ready = new CountDownLatch(2);
        final CountDownLatch start = new CountDownLatch(1);

        Runnable worker = new Runnable() {
            @Override
            public void run() {
                ready.countDown();

                try {
                    start.await();
                    performConcurrentStep();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        };

        Thread first = new Thread(worker, "worker-1");
        Thread second = new Thread(worker, "worker-2");

        first.start();
        second.start();

        ready.await();   // Cả hai worker đã đến điểm chờ.
        start.countDown(); // Mở cổng để cả hai tiếp tục.

        first.join();
        second.join();
    }
}
~~~

Latch `ready` xác nhận hai worker đã tới điểm sẵn sàng. Latch `start` giữ cả hai lại cho đến khi main phát tín hiệu. `join()` chờ hai thread kết thúc hoàn toàn.

Trong test thực tế, nên có timeout cho các điểm chờ để lỗi không làm suite treo vô hạn. CountDownLatch hỗ trợ điều phối, nhưng test vẫn cần thu thập lỗi từ worker và báo về luồng test chính.

## 18. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tạo count lớn hơn số task có thể hoàn tất | await có thể chờ mãi | Count đúng số đơn vị được đăng ký |
| Chỉ countDown khi thành công | Task lỗi làm latch không về 0 | Đặt countdown trong finally nếu đếm completion |
| Gọi countDown nhiều lần cho một task | Latch có thể mở quá sớm | Mỗi đơn vị công việc chỉ giảm một lần |
| Nghĩ countDown chờ các worker khác | Hiểu sai luồng thực thi | countDown chỉ giảm count, không block |
| Nghĩ latch tự tạo hoặc quản lý thread | Task không tự chạy | Submit task qua executor hoặc khởi chạy thread riêng |
| Nghĩ await timeout sẽ hủy worker | Worker tiếp tục chạy sau timeout | Gửi cancellation/interrupt riêng |
| Đọc kết quả khi timed await trả false | Worker khác có thể còn đang ghi | Chỉ đọc snapshot hoàn tất sau khi có đồng bộ phù hợp |
| Dùng latch để biết task thành công | Count chỉ biểu thị số countdown | Lưu kết quả và lỗi riêng |
| Dùng getCount như điều kiện đồng bộ | Giá trị có thể thay đổi ngay sau khi đọc | Dùng await để chờ |
| Mong latch reset sau khi mở | Các vòng sau không còn chờ | Tạo latch mới hoặc dùng CyclicBarrier/Phaser |
| Nghĩ latch làm mọi object thread-safe | Race trong object vẫn có thể xảy ra | Bảo vệ dữ liệu khi đang được chia sẻ |
| Không xử lý interrupt | Luồng chờ khó dừng theo yêu cầu | Truyền tiếp hoặc khôi phục interrupt |

## 19. Bài tập thực hành

**Bài tập 1 — Fan-out/fan-in.** Tạo latch count 4, chạy bốn task bằng ExecutorService. Mỗi task ghi kết quả vào index riêng rồi gọi countDown trong finally. Luồng chính await và tổng hợp kết quả sau khi latch mở.

**Bài tập 2 — Start gate.** Tạo latch count 1, khởi chạy nhiều worker và cho tất cả gọi await. Sau khi ghi nhận chúng đã sẵn sàng, main gọi countDown một lần. Quan sát các worker cùng được giải phóng.

**Bài tập 3 — Memory visibility.** Worker ghi một phần tử mảng trước countDown. Main chỉ đọc sau await thành công. Giải thích quan hệ happens-before và vì sao không cần volatile riêng cho phần tử đó trong giao thức này nếu không có ghi đồng thời khác.

**Bài tập 4 — Task thất bại.** Cho một task ném exception. So sánh countdown đặt sau câu lệnh xử lý với countdown đặt trong finally. Thiết kế cách lưu lỗi để main biết task kết thúc nhưng thất bại.

**Bài tập 5 — Timed await.** Tạo latch count 2 nhưng chỉ cho một worker countdown. Gọi await với timeout, xác minh trả false. Sau đó cho worker còn lại countdown và gọi await lại.

**Bài tập 6 — Interrupt.** Cho main chờ latch rồi interrupt main từ thread khác. Xử lý InterruptedException theo hai cách: truyền tiếp và khôi phục interrupt khi chuyển thành trạng thái hủy.

**Bài tập 7 — Chọn synchronizer.** Với các bài toán chờ một nhóm task hoàn tất một lần, nhiều thread đồng bộ tại nhiều phase và chờ kết quả task riêng lẻ, chọn CountDownLatch, Phaser/CyclicBarrier hoặc Future. Giải thích khác biệt về lifecycle và kết quả.

## 20. Ghi nhớ

- CountDownLatch khởi tạo với một count không âm; mỗi `countDown()` giảm count nếu nó còn lớn hơn 0.
- `await()` chặn đến khi count về 0; khi mở, tất cả waiter có thể tiếp tục.
- `countDown()` không block và không cần sở hữu lock; nó chỉ báo một đơn vị sự kiện đã đến điểm countdown.
- CountDownLatch là one-shot, không reset được; tạo latch mới cho vòng công việc mới.
- Đặt `countDown()` trong finally nếu latch biểu diễn task đã kết thúc, đồng thời lưu thành công/thất bại riêng.
- Timed `await` trả false khi hết hạn; timeout không tự hủy worker và không cho phép coi toàn bộ kết quả đã hoàn tất.
- Hành động trước `countDown()` happens-before hành động sau một `await()` thành công khi count về 0; đây là bảo đảm công bố dữ liệu quan trọng của latch.
- Latch không làm object mutable thread-safe và không bảo vệ các lần cập nhật đồng thời diễn ra trước khi countdown.
- `getCount()` dành cho quan sát, không thay thế await như cơ chế đồng bộ.
- Dùng CountDownLatch cho phối hợp một lần; dùng Future để lấy kết quả/hủy task và CyclicBarrier hoặc Phaser khi cần nhiều phase.

