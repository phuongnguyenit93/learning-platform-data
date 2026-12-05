# Phân biệt đợi hoàn tất, giới hạn truy cập và hội tụ theo chặng

## 1. Các cơ chế phối hợp thread giải quyết những bài toán khác nhau

Trong ứng dụng nhiều thread, có lúc một thread cần chờ một nhóm công việc kết thúc, có lúc hệ thống phải giới hạn số tác vụ được truy cập tài nguyên cùng lúc, và có lúc nhiều worker phải cùng hoàn thành một chặng trước khi bước sang chặng tiếp theo. Các tình huống này đều có thao tác chờ, nhưng ý nghĩa đồng bộ khác nhau.

Java cung cấp các công cụ riêng trong `java.util.concurrent`:

- `CountDownLatch`: chờ một sự kiện hoặc một nhóm công việc hoàn thành một lần.
- `Semaphore`: quản lý số permit để giới hạn số thread được vào một vùng hoặc sử dụng một tài nguyên cùng lúc.
- `CyclicBarrier`: buộc một nhóm có số party cố định hội tụ tại một điểm rồi cùng đi tiếp; có thể tái sử dụng qua nhiều vòng.
- `Phaser`: đồng bộ theo phase với số party có thể đăng ký hoặc rời nhóm trong quá trình chạy; được bổ sung từ Java 7.

Các API này vẫn được hỗ trợ và hữu ích trong Java hiện đại. Bài học tập trung vào cách chọn đúng cơ chế theo hợp đồng phối hợp, vòng đời, timeout, interruption và memory visibility. Ví dụ chính dùng các API có từ Java 5; phần Phaser được đánh dấu rõ là API Java 7 trở lên.

Sau bài học, bạn có thể:

- Phân biệt chờ hoàn tất, giới hạn concurrency và hội tụ theo phase.
- Chọn CountDownLatch, Semaphore, CyclicBarrier hoặc Phaser theo tình huống.
- Hiểu số lần countDown, số permit và số party có ý nghĩa khác nhau.
- Xử lý interruption, timeout, cancellation và failure.
- Thiết kế vòng đời đồng bộ để không có thread chờ mãi.
- Giải thích memory consistency effects của các cơ chế phối hợp.
- Nhận diện deadlock do party thiếu hoặc semaphore permit không được trả.
- Kết hợp các công cụ với ExecutorService mà không tạo thread dư thừa.

## 2. Bảng phân biệt nhanh

| Nhu cầu | Công cụ | Câu hỏi cốt lõi | Có tái sử dụng? |
| --- | --- | --- | --- |
| Chờ nhiều việc hoàn tất hoặc chờ tín hiệu một lần | `CountDownLatch` | Còn bao nhiêu sự kiện phải xảy ra trước khi được tiếp tục? | Không; count chỉ giảm về 0 |
| Giới hạn số truy cập đồng thời | `Semaphore` | Còn bao nhiêu permit để bắt đầu công việc? | Có; permit được acquire/release nhiều lần |
| Nhiều worker phải cùng đến một điểm trong mỗi vòng | `CyclicBarrier` | Tất cả party của vòng này đã đến chưa? | Có; barrier chuyển sang generation tiếp theo sau khi đủ party |
| Nhiều phase với party đăng ký/rời nhóm linh hoạt | `Phaser` | Phase hiện tại đã có đủ party tham gia hoàn tất chưa? | Có; hỗ trợ đăng ký và deregister |

Ví dụ:

- 5 task phải chạy xong trước khi tổng hợp kết quả: dùng CountDownLatch hoặc chờ Future tương ứng.
- Chỉ cho tối đa 8 request cùng truy cập dịch vụ đối tác: dùng Semaphore với 8 permit.
- 4 worker cùng tính các phần của một mô phỏng, phải chờ nhau sau mỗi vòng: dùng CyclicBarrier.
- Một pipeline nhiều phase có worker tham gia hoặc kết thúc theo dữ liệu: cân nhắc Phaser.

Không chọn công cụ chỉ vì tên phương thức có chữ await. Hãy xác định ai chờ ai, điều kiện nào mở khóa chờ, và điều gì xảy ra khi một thành viên thất bại hoặc không bao giờ đến.

## 3. CountDownLatch: chờ một sự kiện hoàn tất

`CountDownLatch` được khởi tạo với một count không âm. Thread gọi `await()` sẽ chờ cho đến khi count về 0. Những thread khác gọi `countDown()` để giảm count; khi count đạt 0, các thread đang chờ được đánh thức và các lời gọi await sau đó trả về ngay.

~~~java
CountDownLatch completed = new CountDownLatch(3);

// Mỗi task gọi completed.countDown() đúng một lần khi hoàn tất.
completed.await();
~~~

Đặc điểm:

- Count chỉ giảm, không tăng trở lại.
- Một latch chỉ mở một lần; không có reset.
- Nhiều thread có thể cùng chờ trên một latch.
- countDown() không chờ và không cần thread giữ lock.
- countDown() khi count đã bằng 0 không làm count âm.
- await() có thể bị interrupt; overload timeout trả về boolean cho biết latch đã mở hay chưa.

CountDownLatch không lưu kết quả task. Nếu cần lấy kết quả hoặc exception của từng công việc, giữ Future và gọi get(), hoặc dùng một cấu trúc kết quả riêng. Latch chỉ trả lời câu hỏi “tất cả tín hiệu hoàn tất đã đến chưa?”.

## 4. Ví dụ: đợi nhóm task hoàn thành rồi tổng hợp

Một dịch vụ cần tải dữ liệu từ ba nguồn độc lập. Thread điều phối chỉ tổng hợp sau khi cả ba task báo hoàn tất. Dùng CountDownLatch để chờ, còn kết quả và lỗi được lưu riêng.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class LoadCoordinator {
    public static void main(String[] args) throws Exception {
        final CountDownLatch done = new CountDownLatch(3);
        final AtomicReference<Throwable> failure =
                new AtomicReference<Throwable>();

        ExecutorService executor = Executors.newFixedThreadPool(3);

        try {
            for (int i = 0; i < 3; i++) {
                final int source = i;

                executor.execute(new Runnable() {
                    public void run() {
                        try {
                            loadSource(source);
                        } catch (RuntimeException error) {
                            failure.compareAndSet(null, error);
                        } finally {
                            done.countDown();
                        }
                    }
                });
            }

            boolean completed = done.await(10, TimeUnit.SECONDS);
            if (!completed) {
                throw new IllegalStateException("Loading timed out");
            }

            Throwable error = failure.get();
            if (error != null) {
                throw new IllegalStateException("A source failed", error);
            }

            mergeResults();
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }

    private static void loadSource(int source) {
        System.out.println("load source " + source);
    }

    private static void mergeResults() {
        System.out.println("merge results");
    }
}
~~~

Điểm quan trọng:

- Latch được tạo với count 3 vì có đúng ba task phải báo hoàn tất.
- Mỗi task gọi countDown trong finally để cả thành công lẫn thất bại đều được tính là đã kết thúc.
- Nếu chỉ gọi countDown khi thành công, một task lỗi có thể khiến thread điều phối chờ mãi.
- Timeout giúp thread điều phối có đường thoát khi task bị treo.
- Latch không tự hủy các task khi timeout; finally chủ động shutdown executor.
- Trong ứng dụng thật, cần xác định việc shutdownNow có phù hợp và các task có hợp tác với interrupt hay không.

Ví dụ lưu RuntimeException để minh họa việc latch chỉ đếm hoàn tất. Lỗi nghiêm trọng cần được báo cáo theo chính sách riêng; không nên bắt rồi bỏ qua mọi Throwable để tiếp tục xử lý như không có sự cố.

## 5. CountDownLatch cũng dùng làm start gate

Một cách dùng khác là tạo latch count 1 để giữ nhiều worker ở vạch xuất phát. Điều phối viên chỉ mở gate sau khi đã chuẩn bị xong trạng thái chung.

~~~java
final CountDownLatch startGate = new CountDownLatch(1);

Runnable worker = new Runnable() {
    public void run() {
        try {
            startGate.await();
            performWork();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
};

// Submit các worker trước.
// Khi dữ liệu, cấu hình và tài nguyên đã sẵn sàng:
startGate.countDown();
~~~

Start gate giúp tránh worker bắt đầu quá sớm trong khi coordinator còn khởi tạo tài nguyên. Đây vẫn là latch một lần; khi count về 0, mọi worker chờ đều được phép tiếp tục.

Nếu cần mở và đóng nhiều vòng, CountDownLatch không phù hợp vì không thể reset. Chọn CyclicBarrier, Phaser hoặc một giao thức điều phối khác tùy yêu cầu.

## 6. Semaphore: giới hạn số quyền truy cập đồng thời

`Semaphore` quản lý một số permit. Thread gọi `acquire()` để lấy permit; nếu không còn permit, thread phải chờ cho đến khi một thread khác gọi `release()`. Constructor nhận số permit ban đầu và tùy chọn fairness.

~~~java
Semaphore permits = new Semaphore(4);

permits.acquire();
try {
    accessLimitedResource();
} finally {
    permits.release();
}
~~~

Nếu có 4 permit, tối đa 4 thread có thể giữ permit cùng lúc. Semaphore không đếm số task cần hoàn tất; nó quản lý quyền truy cập đang được cấp.

Các API thường dùng:

- `acquire()` lấy một permit, chờ nếu chưa có và có thể bị interrupt.
- `acquire(int n)` lấy nhiều permit.
- `tryAcquire()` thử lấy ngay, không chờ.
- `tryAcquire(timeout, unit)` chờ có giới hạn.
- `release()` trả permit.
- `availablePermits()` xem số permit hiện có; đây là quan sát tức thời, không nên dùng như kiểm tra rồi quyết định thay cho acquire.
- `drainPermits()` lấy toàn bộ permit hiện có về caller; cần dùng thận trọng vì có thể làm thay đổi quyền truy cập của các thread khác.

Semaphore có thể dùng như giới hạn concurrency cho pool kết nối, API đối tác, bộ giải mã nặng hoặc một vùng tiêu thụ tài nguyên. Nó không tự tạo pool, không quản lý vòng đời tài nguyên và không tự bảo đảm request được thực thi trong thời hạn.

## 7. Ví dụ: giới hạn tối đa số request đang gọi dịch vụ ngoài

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class PartnerClient {
    private final Semaphore permits = new Semaphore(8, true);

    public String call(String request) throws InterruptedException {
        boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);

        if (!acquired) {
            throw new IllegalStateException("Partner capacity is busy");
        }

        try {
            return invokePartner(request);
        } finally {
            permits.release();
        }
    }

    private String invokePartner(String request) {
        return "response for " + request;
    }
}
~~~

Với 8 permit, tối đa 8 lời gọi đang giữ permit cùng lúc. Lời gọi thứ 9 phải chờ tối đa 200 ms; nếu không lấy được permit, ứng dụng trả lỗi quá tải hoặc áp dụng fallback.

Dùng boolean acquired giúp chỉ release khi acquire thành công. Nếu gọi release trong finally dù chưa acquire, số permit có thể tăng vượt cấu hình ban đầu, khiến giới hạn concurrency bị phá vỡ.

Trong code production, lời gọi mạng cần timeout riêng. Semaphore giới hạn số lời gọi đồng thời, nhưng không tự giới hạn thời gian một lời gọi giữ permit. Nếu request treo vô hạn, permit có thể bị giữ mãi và các request mới bị chặn.

## 8. Semaphore không phải rate limiter

Semaphore giới hạn số thao tác đồng thời, không giới hạn số thao tác trong một giây.

Ví dụ, 5 permit cho phép tối đa 5 request đang chạy cùng lúc. Nếu mỗi request hoàn tất trong 1 ms, hệ thống vẫn có thể thực hiện hàng nghìn request mỗi giây. Điều này khác với yêu cầu “không quá 100 request mỗi giây”.

| Yêu cầu | Cơ chế |
| --- | --- |
| Tối đa 5 request đồng thời | Semaphore(5) |
| Tối đa 100 request trong một giây | Rate limiter/token bucket hoặc bộ điều tiết theo thời gian |
| Tối đa 20 kết nối database đang được mượn | Semaphore hoặc connection pool chuyên dụng |
| Chờ đến khi 4 tác vụ hoàn tất | CountDownLatch(4) |
| 4 worker phải cùng đến cuối mỗi vòng | CyclicBarrier(4) |

Không cố dùng Semaphore bằng cách acquire rồi sleep một khoảng cố định để mô phỏng rate limit. Cách đó khó kiểm soát burst, fairness và thời điểm phát permit. Hãy chọn thuật toán rate limiting chuyên biệt nếu yêu cầu là giới hạn tốc độ theo thời gian.

## 9. Permit cần được trả đúng một lần

Semaphore không gắn permit với thread đã acquire. Một thread có thể acquire rồi một thread khác release; điều này khác Lock/ReentrantLock, vốn yêu cầu thread sở hữu lock mới unlock.

Tính linh hoạt đó hữu ích khi quyền truy cập được chuyển giao, nhưng cũng dễ gây lỗi:

- Quên release làm rò permit và giảm capacity lâu dài.
- Release hai lần làm tăng permit vượt số ban đầu.
- Release dù acquire thất bại làm sai giới hạn.
- Exception trước khi vào try/finally có thể làm permit không được trả.
- Không biết rõ ai sở hữu permit khiến lifecycle khó review.

Mẫu an toàn:

~~~java
permits.acquire();
try {
    useResource();
} finally {
    permits.release();
}
~~~

Với tryAcquire:

~~~java
boolean acquired = permits.tryAcquire();
if (!acquired) {
    return;
}

try {
    useResource();
} finally {
    permits.release();
}
~~~

Nếu permit đại diện cho một tài nguyên cụ thể như connection, ưu tiên dùng connection pool có quản lý acquire/release và lifecycle chuyên biệt. Semaphore chỉ cung cấp bộ đếm permit, không xác thực tài nguyên nào đang được giữ.

## 10. CyclicBarrier: nhiều party hội tụ tại mỗi chặng

`CyclicBarrier` đồng bộ một nhóm có số party cố định. Mỗi party gọi `await()` khi hoàn thành phần việc của mình. Khi đủ số party đến barrier, barrier mở, mọi party được tiếp tục và barrier chuyển sang generation tiếp theo.

~~~java
CyclicBarrier barrier = new CyclicBarrier(4);

// Mỗi worker gọi:
barrier.await();
~~~

Khác CountDownLatch:

- CyclicBarrier được thiết kế để tái sử dụng qua nhiều vòng.
- Mỗi vòng cần đủ số party đã cấu hình.
- Các party thường là những worker chạy song song qua cùng các phase.
- Có thể cung cấp barrier action chạy một lần khi party cuối cùng đến.
- Nếu một party bị interrupt, timeout hoặc lỗi khi chờ, barrier có thể chuyển sang trạng thái broken và các waiter khác nhận BrokenBarrierException.

CyclicBarrier phù hợp cho mô phỏng chia bước, xử lý ma trận theo vòng, tính toán song song có điểm hội tụ, hoặc pipeline mà mọi worker phải hoàn tất phase N trước khi bắt đầu phase N+1.

Nó không phải công cụ chờ một nhóm task hoàn tất vĩnh viễn. Nếu chỉ cần đợi một lần rồi tổng hợp, CountDownLatch đơn giản hơn.

## 11. Ví dụ: mô phỏng nhiều worker qua các vòng

~~~java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class Simulation {
    private static final int WORKERS = 3;
    private static final int PHASES = 4;

    public static void main(String[] args) throws Exception {
        final CyclicBarrier barrier = new CyclicBarrier(WORKERS,
                new Runnable() {
                    public void run() {
                        System.out.println("all workers reached barrier");
                    }
                });

        ExecutorService executor = Executors.newFixedThreadPool(WORKERS);
        Future<?>[] futures = new Future<?>[WORKERS];

        try {
            for (int i = 0; i < WORKERS; i++) {
                final int workerId = i;

                futures[i] = executor.submit(new Runnable() {
                    public void run() {
                        try {
                            for (int phase = 0; phase < PHASES; phase++) {
                                calculate(workerId, phase);
                                barrier.await(2, TimeUnit.SECONDS);
                            }
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            throw new RuntimeException(e);
                        } catch (Exception e) {
                            throw new RuntimeException(e);
                        }
                    }
                });
            }

            for (int i = 0; i < WORKERS; i++) {
                futures[i].get();
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }

    private static void calculate(int workerId, int phase) {
        System.out.println("worker " + workerId + ", phase " + phase);
    }
}
~~~

Mỗi worker thực hiện phần tính toán của phase rồi chờ. Barrier action chạy một lần khi đủ ba worker đến. Sau đó cả ba có thể bước sang phase kế tiếp.

Trong ví dụ minh họa, exception được bọc thành RuntimeException để làm rõ luồng điều khiển; trong ứng dụng thật cần quan sát lỗi từ Future hoặc dùng cơ chế ghi nhận lỗi và hủy các worker còn lại. Nếu một worker chết trước khi đến barrier mà không phá barrier theo giao thức phù hợp, các worker còn lại có thể chờ mãi. Dùng timeout cho await và có chính sách xử lý broken barrier.

## 12. Barrier action và dữ liệu được tổng hợp

CyclicBarrier có thể nhận một Runnable làm barrier action. Action này được thực thi khi party cuối cùng đến barrier, trước khi các waiter được giải phóng.

Barrier action phù hợp cho thao tác tổng hợp ở ranh giới phase, ví dụ:

- Gộp kết quả cục bộ của các worker.
- Kiểm tra điều kiện kết thúc mô phỏng.
- Chuẩn bị dữ liệu đầu vào cho vòng tiếp theo.
- Cập nhật trạng thái phase dùng chung.

Barrier action chạy trong một thread đến barrier và giữ vai trò trên đường giải phóng barrier. Vì vậy, không nên đặt công việc quá lâu hoặc blocking không cần thiết trong action; các party khác sẽ phải chờ.

Nếu barrier action ném exception, barrier chuyển sang broken state và các party chờ nhận BrokenBarrierException. Hãy xác định rõ action có thể thất bại thế nào, dữ liệu partial có được giữ không và hệ thống có thể khởi tạo generation mới bằng reset hay phải kết thúc cả workflow.

## 13. CyclicBarrier broken, reset và timeout

CyclicBarrier có trạng thái broken khi một party rời quá trình chờ theo cách làm barrier không thể hoàn thành bình thường, ví dụ bị interrupt hoặc timeout. Các thread còn lại đang chờ được thông báo bằng BrokenBarrierException.

Các phương thức quan trọng:

- `await()` chờ vô hạn cho đến khi đủ party hoặc barrier bị phá.
- `await(timeout, unit)` chờ có giới hạn; hết thời gian sẽ ném TimeoutException và phá generation.
- `isBroken()` kiểm tra barrier hiện đang broken.
- `reset()` đưa barrier về trạng thái ban đầu cho generation mới.
- `getNumberWaiting()` quan sát số party đang chờ; đây là thông tin giám sát tức thời.

Không gọi reset tùy tiện trong khi worker cũ còn có thể tiếp tục đến barrier. Reset tạo generation mới và có thể làm waiter của generation cũ nhận BrokenBarrierException. Phải có một quy trình điều phối rõ ràng để mọi worker biết generation nào đang chạy.

Một lỗi thiết kế phổ biến là cấu hình 4 party nhưng chỉ submit 3 worker. Không có timeout thì ba worker có thể chờ vô hạn. Số party phải khớp với số worker thực sự tham gia mỗi generation; nếu một worker có thể bỏ phase, cần xử lý nó như một sự kiện phá vỡ hoặc dùng Phaser với đăng ký linh hoạt.

## 14. Phaser: hội tụ theo phase với party linh hoạt

`Phaser` được bổ sung từ Java 7. Nó mở rộng ý tưởng barrier nhưng cho phép party đăng ký và deregister trong vòng đời điều phối.

Khả năng chính:

- `register()` thêm một party.
- `bulkRegister(n)` đăng ký nhiều party.
- `arrive()` báo party hiện tại đã đến phase, nhưng không nhất thiết chờ phase chuyển.
- `arriveAndAwaitAdvance()` báo đến và chờ phase tiếp theo.
- `arriveAndDeregister()` báo đến rồi rời khỏi các phase sau.
- `awaitAdvance(phase)` chờ phase đã cho chuyển tiếp.
- Có thể override `onAdvance(phase, registeredParties)` để thực hiện action khi phase kết thúc và quyết định phaser có tiếp tục hay terminate.

Phaser hữu ích khi số worker thay đổi theo dữ liệu hoặc phase. Ví dụ, một workflow có thể tạo thêm worker ở phase đầu, một số worker kết thúc sau khi xử lý partition, và các worker còn lại tiếp tục các phase sau.

Nếu số party cố định và chỉ cần barrier lặp lại, CyclicBarrier đơn giản hơn. Nếu chỉ chờ hoàn tất một lần, CountDownLatch dễ hiểu hơn. Chỉ dùng Phaser khi thật sự cần quản lý phase và thành viên linh hoạt.

## 15. Ví dụ Phaser với party đăng ký và rời nhóm

Ví dụ dưới đây dùng API Java 7 trở lên. Hai worker đăng ký với phaser; mỗi worker hoàn thành hai phase rồi deregister.

~~~java
import java.util.concurrent.Phaser;

public final class PhaserExample {
    public static void main(String[] args) throws Exception {
        final Phaser phaser = new Phaser(1); // coordinator là một party

        for (int i = 0; i < 2; i++) {
            final int workerId = i;
            phaser.register();

            Thread worker = new Thread(new Runnable() {
                public void run() {
                    try {
                        for (int phase = 0; phase < 2; phase++) {
                            doPhase(workerId, phase);
                            phaser.arriveAndAwaitAdvance();
                        }
                    } finally {
                        phaser.arriveAndDeregister();
                    }
                }
            });

            worker.start();
        }

        // Coordinator hoàn tất phase đăng ký ban đầu.
        phaser.arriveAndDeregister();
    }

    private static void doPhase(int workerId, int phase) {
        System.out.println("worker " + workerId + ", phase " + phase);
    }
}
~~~

Trong ví dụ, coordinator đăng ký ban đầu để tránh phaser chuyển phase trước khi tất cả worker được đăng ký. Sau khi tạo worker, coordinator deregister. Mỗi worker tiếp tục phối hợp theo phase rồi deregister khi kết thúc.

Phaser có nhiều biến thể và dễ dùng sai nếu party không arrive hoặc deregister đúng số lần. Phải xác định rõ mỗi party tham gia bao nhiêu phase, điều gì xảy ra khi worker lỗi, và ai chịu trách nhiệm terminate phaser. Không để một party bị mất mà các party còn lại vẫn chờ phase không thể hoàn tất.

## 16. Chọn giữa CountDownLatch, Semaphore, CyclicBarrier và Phaser

| Tiêu chí | CountDownLatch | Semaphore | CyclicBarrier | Phaser |
| --- | --- | --- | --- | --- |
| Mục đích | Chờ count về 0 | Giới hạn quyền truy cập | Hội tụ nhóm tại barrier | Hội tụ nhóm qua phase |
| Đối tượng đếm | Sự kiện còn phải báo | Permit còn khả dụng | Party chưa đến trong generation | Party đăng ký và trạng thái phase |
| Thread gọi chờ | await | acquire | await | arriveAndAwaitAdvance hoặc awaitAdvance |
| Mở khóa chờ | countDown | release | Đủ party arrive | Tất cả party của phase arrive/deregister |
| Tái sử dụng | Không | Có | Có | Có |
| Thành viên thay đổi | Không áp dụng sau khi tạo count | Permit có thể cấp/thu hồi | Số party cố định | Có register/deregister |
| Timeout | await(timeout) trả boolean | tryAcquire(timeout) trả boolean | await(timeout) ném TimeoutException | awaitAdvanceInterruptibly có timeout |
| Failure cần chú ý | Count không về 0 | Permit bị rò hoặc release thừa | BrokenBarrierException | Party không arrive hoặc phaser không terminate |

Hãy chọn theo câu hỏi nghiệp vụ:

- “Tất cả task đã xong chưa?” → CountDownLatch hoặc Future.
- “Có còn slot để chạy thêm task không?” → Semaphore.
- “Mọi worker đã đến cuối vòng này chưa?” → CyclicBarrier.
- “Các worker có thể tham gia/rời qua từng phase không?” → Phaser.

Không dùng Semaphore để chờ một nhóm hoàn tất nếu bạn đang phải tự viết bộ đếm và signal. Không dùng CountDownLatch để giới hạn số request đồng thời. Không dùng CyclicBarrier cho nhóm task có thành viên thay đổi tùy ý qua từng vòng nếu Phaser phù hợp hơn.

## 17. Interruption, timeout và cancellation

Các cơ chế phối hợp đều cần chính sách khi thread không thể tiếp tục chờ.

| Công cụ | Thao tác chờ | Khi bị interrupt/timeout |
| --- | --- | --- |
| CountDownLatch | `await()` hoặc `await(timeout, unit)` | await ném InterruptedException; timeout trả false |
| Semaphore | `acquire()` hoặc `tryAcquire(timeout, unit)` | Có thể ném InterruptedException; tryAcquire timeout trả false |
| CyclicBarrier | `await()` hoặc `await(timeout, unit)` | Interrupt/timeout có thể làm generation broken; timeout ném TimeoutException |
| Phaser | `arriveAndAwaitAdvance()` hoặc `awaitAdvanceInterruptibly(...)` | Biến thể interruptible ném InterruptedException; timeout ném TimeoutException |

Không nuốt InterruptedException. Nếu method không thể truyền exception lên, khôi phục interrupt status bằng `Thread.currentThread().interrupt()` rồi kết thúc hoặc chuyển sang đường cleanup phù hợp.

Timeout không tự hủy các task đang chạy. Ví dụ CountDownLatch.await(10, SECONDS) trả false chỉ nói latch chưa mở sau 10 giây. Coordinator phải quyết định cancel Future, shutdown executor, ghi nhận lỗi hoặc tiếp tục chờ theo chính sách.

Với Semaphore, nếu caller timeout trước khi acquire thành công thì không được release permit. Với CyclicBarrier, timeout có thể phá generation và các party khác cần xử lý BrokenBarrierException. Với Phaser, cần cân nhắc deregister party nếu worker không còn tham gia phase sau.

## 18. Memory visibility và phối hợp dữ liệu

Các cơ chế này không chỉ đánh thức thread; chúng còn có memory consistency effects theo hợp đồng API.

- **CountDownLatch:** các hành động trước countDown() của một thread xảy ra-before các hành động sau một await() trả về thành công trên thread khác.
- **Semaphore:** các hành động trước release() xảy ra-before các hành động sau acquire() thành công tương ứng.
- **CyclicBarrier:** hành động của một thread trước await() xảy ra-before barrier action; barrier action xảy ra-before hành động sau await() thành công của các thread khác trong generation đó.
- **Phaser:** hành động trước arrival của party xảy ra-before phase-advance action, và phase-advance action xảy ra-before hành động sau khi phase advance tương ứng được quan sát.

Các bảo đảm này giúp công bố kết quả giữa các thread theo đúng giao thức. Nhưng chúng không biến nhiều thao tác tùy ý thành transaction và không làm object mutable thread-safe nếu có đường đọc/ghi ngoài giao thức phối hợp.

Ví dụ, worker ghi kết quả vào vùng dữ liệu riêng rồi countDown; coordinator await thành công trước khi đọc kết quả là một mẫu publication rõ ràng. Nếu worker vẫn tiếp tục sửa kết quả sau countDown, latch không bảo vệ các cập nhật sau thời điểm đó.

## 19. Kết hợp với ExecutorService và Future

Các primitive phối hợp thường đi cùng executor:

- ExecutorService quản lý việc chạy và vòng đời task.
- Future biểu diễn trạng thái, kết quả và cancellation của một task.
- CountDownLatch chờ nhiều task hoặc một sự kiện tổng hợp.
- Semaphore giới hạn số task được phép vào vùng tiêu thụ tài nguyên.
- CyclicBarrier/Phaser phối hợp các worker chạy qua nhiều phase.

Không cần tạo một Thread mới cho mỗi thao tác acquire/await. Dùng executor có số worker phù hợp và đảm bảo số worker thực sự có thể đạt barrier.

Một nguy cơ deadlock phổ biến: submit nhiều task cần cùng chờ một CyclicBarrier vào pool nhỏ hơn số party. Ví dụ barrier cần 4 party nhưng executor chỉ có 3 worker; ba task chiếm hết worker và chờ party thứ tư, trong khi task thứ tư không có worker để bắt đầu. Hãy bảo đảm executor có đủ worker cho các party đồng thời hoặc thiết kế coordinator khác.

Với CountDownLatch, task cần gọi countDown trong finally để coordinator không chờ vô hạn do exception. Với Semaphore, permit cần được trả trong finally. Với barrier/phaser, worker lỗi phải thông báo hoặc phá vỡ workflow để các party khác không chờ mãi.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng CountDownLatch cho vòng lặp nhiều phase | Latch không reset được | Dùng CyclicBarrier hoặc Phaser |
| Quên countDown khi task lỗi | Coordinator có thể chờ mãi | Đặt countDown trong finally |
| Khởi tạo latch sai count | Chờ quá lâu hoặc mở quá sớm | Count đúng số sự kiện phải báo |
| Release Semaphore dù acquire thất bại | Permit tăng vượt cấu hình | Chỉ release khi acquired thành công |
| Quên release permit | Capacity giảm dần đến 0 | Dùng try/finally |
| Dùng Semaphore như rate limiter | Không giới hạn request theo thời gian | Dùng rate limiter/token bucket |
| Cấu hình barrier nhiều party hơn worker | Tất cả worker có thể chờ deadlock | Đảm bảo đủ worker hoặc đổi thiết kế |
| Một party không đến barrier | Các party khác chờ hoặc barrier broken | Timeout và failure protocol |
| Nghĩ barrier action tự lưu kết quả | Đọc dữ liệu sai thời điểm | Dùng memory consistency đúng hợp đồng |
| Reset barrier khi generation cũ còn chạy | Waiter cũ nhận BrokenBarrierException | Điều phối reset giữa các generation |
| Dùng Phaser mà không deregister | Phase không thể kết thúc | Quản lý vòng đời party rõ ràng |
| Nuốt InterruptedException | Shutdown/cancellation khó hoạt động | Khôi phục interrupt hoặc truyền tiếp |
| Nghĩ timeout tự cancel task | Task có thể tiếp tục chạy | Cancel Future/shutdown theo chính sách |

## 21. Bài tập tình huống

Một hệ thống xử lý ảnh chia ảnh thành 4 vùng. Bốn worker cùng xử lý từng vùng. Sau mỗi vòng lọc, mọi worker phải đợi kết quả của nhau trước khi bắt đầu vòng kế tiếp. Ở một số ảnh lớn, hệ thống có thể tạo thêm worker ở phase tiếp theo.

**Câu hỏi:**

1. Nếu luôn có đúng 4 worker qua mọi vòng, cơ chế nào phù hợp?
2. Nếu số worker thay đổi theo phase, cơ chế nào phù hợp hơn?
3. Nếu coordinator chỉ cần chờ 4 worker hoàn tất một lần trước khi ghép ảnh, nên dùng gì?
4. Nếu chỉ cho phép tối đa 2 worker cùng dùng GPU, nên dùng gì?
5. Vì sao CountDownLatch không thay CyclicBarrier trong vòng lặp nhiều phase?
6. Nếu executor có 3 thread nhưng barrier cần 4 party, điều gì có thể xảy ra?
7. Nếu worker bị lỗi trước khi đến barrier, các worker còn lại cần xử lý gì?
8. Nếu coordinator await latch hết timeout, các worker có tự dừng không?
9. Nếu Semaphore.tryAcquire trả false, có được gọi release không?
10. Nếu cần đọc kết quả worker sau khi latch mở, cần bảo đảm worker ghi kết quả trước hay sau countDown?

### Đáp án định hướng

1. CyclicBarrier với 4 party.
2. Phaser vì hỗ trợ register và arriveAndDeregister.
3. CountDownLatch khởi tạo 4.
4. Semaphore với 2 permit.
5. CountDownLatch chỉ mở một lần khi count về 0 và không thể reset.
6. Ba task có thể chiếm hết worker và cùng chờ party thứ tư không được chạy.
7. Báo lỗi, phá vỡ hoặc kết thúc workflow; dùng timeout và xử lý BrokenBarrierException.
8. Không. Coordinator phải cancel task hoặc shutdown executor theo chính sách.
9. Không. Chỉ release permit nếu acquire/tryAcquire thành công.
10. Ghi kết quả trước countDown để quan hệ happens-before qua latch công bố dữ liệu đó cho coordinator.

## 22. Checklist chọn primitive phối hợp

Trước khi chọn API, hãy trả lời:

1. **Mục tiêu:** chờ hoàn tất, giới hạn concurrency hay hội tụ nhiều worker?
2. **Số lần:** sự kiện xảy ra một lần hay lặp qua nhiều phase?
3. **Party:** số worker cố định hay có thể đăng ký/rời nhóm?
4. **Permit:** ai acquire, ai release, và release đúng một lần ở đâu?
5. **Completion count:** mỗi task có báo hoàn tất đúng một lần trong mọi đường thành công/lỗi không?
6. **Failure:** nếu một worker chết hoặc ném exception, các thread khác thoát chờ bằng cách nào?
7. **Timeout:** deadline áp dụng cho await, acquire hay toàn bộ công việc?
8. **Interrupt:** InterruptedException được truyền tiếp hay khôi phục interrupt status?
9. **Executor sizing:** pool có đủ worker để tất cả party có thể chạy đồng thời không?
10. **Memory visibility:** dữ liệu được publish trước countDown/release/arrival hay chưa?
11. **Lifecycle:** ai đóng executor, terminate phaser hoặc reset barrier?
12. **Observability:** có metrics cho thời gian chờ, permit khả dụng, phase và lỗi barrier không?
13. **API baseline:** Phaser yêu cầu Java 7+; runtime mục tiêu có hỗ trợ không?
14. **Testing:** test task lỗi, timeout, interrupt, party thiếu, permit rò và shutdown.

CountDownLatch chờ một số sự kiện hoàn tất một lần; Semaphore giới hạn số permit đang được sử dụng; CyclicBarrier buộc nhóm cố định hội tụ tại mỗi generation; Phaser mở rộng mô hình phase cho nhóm party thay đổi. Chọn theo hợp đồng phối hợp, quản lý rõ timeout/interruption/failure và dùng đúng memory consistency effects. Khi kết hợp với ExecutorService, bảo đảm pool đủ worker cho các điểm hội tụ và mọi đường kết thúc đều giải phóng latch, permit hoặc party đúng cách. Những nguyên tắc này vẫn thiết thực khi xây dựng ứng dụng đồng thời bằng Java hiện đại.
