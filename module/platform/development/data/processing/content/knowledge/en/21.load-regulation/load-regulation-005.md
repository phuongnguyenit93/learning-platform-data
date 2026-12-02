# Giới hạn số tác vụ đang thực thi đồng thời

Một pipeline DATA_PROCESSING thường đọc bản ghi, chuẩn hóa, lọc, biến đổi, nhóm, join và tổng hợp rồi ghi kết quả vào cơ sở dữ liệu, kho đối tượng hoặc dịch vụ khác. Tăng số task chạy song song có thể giúp tận dụng CPU và che giấu thời gian chờ I/O. Nhưng **càng nhiều task không đồng nghĩa càng nhiều kết quả hoàn tất**. Nếu 2.000 request cùng gửi tới một cơ sở dữ liệu chỉ xử lý ổn định 50 request, số connection đang chờ, timeout, retry và bộ nhớ có thể tăng nhanh hơn throughput. Ngược lại, giới hạn quá thấp có thể để tài nguyên nhàn rỗi và làm backlog ngày càng lớn.

Trong chương **Điều tiết tải**, bài này giải thích cách xác định và thực thi **giới hạn số tác vụ đang thực thi đồng thời** (*concurrency limit*). Trọng tâm không chỉ là chọn một con số, mà còn xác định **tác vụ bắt đầu khi nào, kết thúc khi nào, ai được quyền nhận thêm việc, xử lý khi đầy ra sao, và bảo vệ tính đúng đắn của dữ liệu khi retry hoặc crash**. Ví dụ sử dụng Java 17, Java Collections và Stream API, kết hợp mô hình batch, streaming và xử lý phân tán.

> **Nguyên tắc:** đặt giới hạn ở **ranh giới tài nguyên thực sự cần bảo vệ**. Một task đã gửi request bất đồng bộ nhưng chưa nhận kết quả vẫn có thể đang chiếm tài nguyên ở hệ downstream, dù thread Java gọi request đã rảnh.

## 1. Định nghĩa tác vụ, công việc đang chạy và đang chờ

Giả sử công đoạn làm giàu đơn hàng gọi API kiểm tồn kho. Có thể có ba con số rất khác nhau:

| Trạng thái | Ví dụ | Có tính là đang thực thi? |
|---|---|---|
| **Queued** | 100 đơn đã vào hàng đợi nhưng chưa gọi API | Không, nếu định nghĩa concurrency là số API call đang chạy |
| **Active / running** | 8 task đang thực thi mã trên executor | Có, đối với giới hạn task Java |
| **In-flight downstream** | 20 API request đã gửi nhưng chưa nhận kết quả cuối | Có, đối với giới hạn request đồng thời, kể cả thread gửi đã rảnh |
| **Completed locally** | `CompletableFuture` của bước map đã hoàn tất | Không nhất thiết là sink đã commit |
| **Committed / acknowledged** | Đích đã xác nhận kết quả theo hợp đồng durability | Có thể kết thúc trách nhiệm của request tương ứng |

Trong một ứng dụng cụ thể, có thể dùng từ “in-flight” để bao gồm cả queue + running; hệ khác chỉ đếm request đã gửi. **Phải ghi rõ định nghĩa metric và permit**. Trong bài này:

- `queuedTasks` = số task đã được nhận nhưng chưa bắt đầu chạy.
- `activeTasks` = số task đang chạy trong executor.
- `inFlightWrites` = số lệnh ghi bên ngoài đã khởi phát nhưng chưa biết kết quả hoàn tất.
- `unfinishedTasks` = queued + active + những bước bất đồng bộ chưa kết thúc, nếu chúng thuộc cùng một đơn vị công việc.

Một hạn mức `maxActiveTasks=4` **không** tự giới hạn `queuedTasks` hoặc số API request khởi phát bằng `thenCompose`. Tương tự, `maxQueuedTasks=100` không nói worker đang có bao nhiêu socket và connection.

## 2. Ba cơ chế thường bị nhầm: concurrency, rate và queue

| Cơ chế | Câu hỏi kiểm soát | Ví dụ | Không tự bảo đảm |
|---|---|---|---|
| **Concurrency limit** | Có tối đa bao nhiêu việc đang chạy tại cùng thời điểm? | Không quá 8 request API chưa hoàn tất | Không tự giới hạn 8 request mỗi giây |
| **Rate limit** | Được khởi phát bao nhiêu việc trong một khoảng thời gian? | Không quá 100 request/giây | Không tự giới hạn số request in-flight khi mỗi request rất chậm |
| **Queue capacity** | Có thể chờ bao nhiêu việc trước khi phải chặn/từ chối? | Tối đa 200 record đang chờ | Không tự giới hạn thời gian chờ hay số bytes |

Ví dụ một hệ nhận đúng 100 request/giây. Khi mỗi request mất 0,05 giây, số request đang xử lý trung bình có thể khoảng 5. Nếu latency tăng lên 2 giây, cùng 100 request/giây có thể có khoảng **200 request đang xử lý**. Chỉ giới hạn rate mà không giới hạn concurrency có thể làm cạn connection khi downstream chậm.

Ngược lại, chỉ giới hạn concurrency 8 mà một request hoàn thành trong 10 ms thì hệ có thể bắt đầu hàng trăm request mỗi giây, vượt quota rate của API đối tác. Khi hợp đồng upstream/downstream yêu cầu cả hai, cần **hai bộ điều tiết độc lập**.

### Cơ chế thứ tư: số bytes/in-memory state

Một queue chứa 200 phần tử có thể chỉ chiếm vài KiB nếu là record nhỏ, hoặc hàng trăm MiB nếu mỗi phần tử có một payload lớn. Giới hạn số task cần đi kèm hạn mức **bytes**, tuổi bản ghi, số group/window đang giữ và state chờ join. Cắt số task đang chạy từ 20 xuống 5 có thể làm queue phình ra nếu nguồn tiếp tục gửi không giới hạn.

## 3. Vì sao chạy quá nhiều task làm pipeline chậm hơn?

Các nguyên nhân thường gặp:

1. **CPU contention:** số tác vụ CPU-bound vượt số lõi có thể làm tăng context switching và cache misses.
2. **Connection pool contention:** 100 request cùng tranh 10 connection sẽ chỉ làm tăng số waiter nếu không có cơ chế admission thích hợp.
3. **Tăng heap và garbage collection:** mỗi task giữ input, buffer, stack, kết quả trung gian và metadata.
4. **Downstream saturation:** DB, API, broker hoặc file store có thể tăng độ trễ mạnh khi vượt ngưỡng tối ưu.
5. **Retry amplification:** task timeout rồi retry đồng thời; hàng nghìn retry tạo tải mới lên dịch vụ đang suy yếu.
6. **Head-of-line blocking:** một vài request chậm chiếm các slot khiến công việc nhanh phải chờ.
7. **Checkpoint/restore nặng:** nhiều state, buffer và kết quả in-flight khó chốt nhất quán; restart kéo dài hơn.
8. **Hot key/lock contention:** cùng một `customerId` bị nhiều task tranh cập nhật hoặc tạo fan-out join quá lớn.

Chạy quá nhiều task có thể gây **concurrency collapse**: input vẫn tăng, active giữ mức tối đa, latency và retry tăng nhưng số commit/giây giảm. Cách đo đúng là **throughput được sink xác nhận**, không phải chỉ “số thread hoạt động” hoặc “số request đã gửi”.

## 4. Ước lượng giới hạn ban đầu bằng tốc độ và latency

Với hệ ổn định, định luật Little cho quan hệ trung bình:

\[
L=\lambda\times W
\]

trong đó `L` là **số việc trung bình đang ở trong hệ được đo**, `\lambda` là tốc độ hoàn tất trung bình và `W` là thời gian trung bình một việc nằm trong **chính hệ đó**. Nếu đo `W` từ lúc gọi API tới lúc nhận xác nhận, `L` tương ứng với số API request in-flight, **không** bao gồm queue chờ trước khi gọi.

Ví dụ:

| Đại lượng | Số đo minh họa |
|---|---:|
| Throughput downstream mục tiêu | 400 commit/giây |
| Latency trung bình của lệnh ghi | 0,2 giây |
| In-flight trung bình tương ứng | 400 × 0,2 = **80** |
| Giới hạn thử nghiệm ban đầu | Có thể thử gần 80, rồi đo và điều chỉnh |

**80 không phải một đáp án cố định.** Đây chỉ là ước lượng trung bình tại tải, phân phối latency, kích thước request và cấu hình dịch vụ cụ thể. Nếu p99 latency là 3 giây, một số request giữ slot rất lâu; nếu downstream chỉ cho 50 connection, đặt 80 request chờ đồng thời chưa chắc hữu ích. Cần đo `p50/p95/p99`, throughput, lỗi và dung lượng thực.

### Với CPU-bound và I/O-bound, giới hạn khác nhau

- **CPU-bound** (parse phức tạp, mã hóa, nén, sort): bắt đầu thử gần số lõi CPU khả dụng cho stage, có tính đến GC và các dịch vụ khác. Không tăng thread vô hạn để làm phép tính nhanh hơn.
- **Blocking I/O** (JDBC, đọc file mạng, HTTP đồng bộ): cần đủ thread để che giấu thời gian chờ, nhưng không vượt connection pool, bộ nhớ và giới hạn downstream.
- **Asynchronous I/O** (HTTP async, non-blocking client): một thread có thể quản lý nhiều request; phải giới hạn **in-flight operation**, không suy từ số thread.
- **Stateful keyed operator**: một khóa có thể cần cập nhật tuần tự để giữ đúng state, dù nhiều khóa khác được xử lý song song.

Không sử dụng `maxThreads = throughput × latency` như công thức áp dụng vô điều kiện. Trước hết phải định nghĩa `latency` gồm những giai đoạn nào và công việc cần giới hạn là thread, API call, chunk hay transaction.

## 5. Vòng đời admission của một tác vụ

Một tác vụ điển hình:

```text
SOURCE (còn quyền replay)
    |
    v
[validate / normalize / estimate resource]
    |
    v
[admission check] --- không đủ slot ---> backpressure / retry / reject
    |
    v
[bounded queue] ------ chưa bắt đầu ---> queued
    |
    v
[running task] ------- active slot ----> transform / compute
    |
    v
[async sink request] -- in-flight -----> chờ durable ack
    |
    v
[commit confirmed] -------------------> output completed
    |
    v
[checkpoint / ack nguồn khi an toàn]
```

Cần xác định:

- **Acquire** permit tại ranh giới nào? Trước khi submit executor, trước khi khởi phát HTTP request, hay lúc nhận vào operator?
- **Release** permit khi nào? Khi hàm Java trả về, khi future hoàn tất, khi sink commit, hay sau khi nhận xác nhận thất bại có thể retry?
- **Rejected** task vẫn thuộc về ai? Nguồn, retry queue bền, hay một nhánh lỗi đã lưu?
- **Timeout** có hủy tác vụ phía remote thực sự không? Nếu không, việc thả permit ngay có thể cho phép nhiều hoạt động remote hơn giới hạn dự định.
- **Crash/restart** có khiến một tác vụ đã ghi bền được xử lý lại không? Idempotency key và checkpoint hỗ trợ thế nào?

### Giới hạn đang chạy khác giới hạn công việc đã nhận

Với executor có 4 worker và queue 8, trong điều kiện tải bão hòa có thể có **4 task chạy, 8 task chờ**. Giới hạn active là 4, còn số việc chưa hoàn tất đã nhận có thể là 12. Nếu yêu cầu “không nhận quá 4 task chưa được giải quyết” thì chỉ cấu hình pool size 4 **không đạt**: cần quota admission cho cả queue/in-flight hoặc từ chối tác vụ thứ 5.

Không dùng một biến tên `maxConcurrent` rồi coi nó đương nhiên biểu diễn cả ba loại. Tên/metric nên nêu rõ **active execution**, **admitted work** và **downstream in-flight**.

## 6. Lựa chọn cơ chế điều tiết trong Java 17

| Công cụ | Cơ chế | Khi phù hợp | Cảnh báo |
|---|---|---|---|
| `ThreadPoolExecutor` có `core=max=C` | Không quá C task chạy đồng thời trong pool | Công việc blocking/CPU trong một JVM | Queue phải bounded; rejected policy phải rõ |
| `ArrayBlockingQueue` | Giới hạn số task chờ | Buffer giữa producer/worker | Không tự giới hạn bytes hoặc durability |
| `Semaphore` | Giới hạn số permit hoạt động | Giới hạn request/resource, cả async | Acquire/release phải đúng vòng đời, kể cả lỗi |
| `CompletableFuture` | Biểu diễn hoàn tất bất đồng bộ | HTTP/DB async và pipeline callback | Không tự áp concurrency limit |
| `BlockingQueue.put/take` | Producer có thể bị chặn khi queue đầy | Kiến trúc thread blocking hỗ trợ backpressure | Không block event-loop; xử lý interrupt |
| `Flow.Subscription.request(n)` | Consumer yêu cầu lượng phần tử theo demand | Reactive Streams có backpressure | Demand không tự bằng số tác vụ chưa hoàn tất |
| Rate limiter/token bucket | Điều tiết tốc độ khởi phát | Quota request/giây của API | Không tự giới hạn request đang chạy |
| Keyed partition/actor | Mỗi key có owner state | Aggregation, dedup, window, join | Không tự giới hạn tải tổng, cần quota và checkpoint |

**Trong Java 17**, các ví dụ dùng platform threads và `java.util.concurrent`. Không áp các giả định về virtual threads của những phiên bản Java mới hơn vào Java 17.

### Bẫy cấu hình executor

```java
import java.util.concurrent.Executors;

var executor = Executors.newFixedThreadPool(4);
```

Hàm này có **4 worker cố định**, nhưng hàng đợi mặc định của pool là **không giới hạn dung lượng bằng cấu hình số phần tử**. Nếu nguồn gửi việc nhanh hơn 4 worker tiêu thụ, số Runnable trong queue có thể tăng rất lớn. Cần xem `ThreadPoolExecutor` với queue bounded hoặc lớp admission riêng nếu muốn bảo vệ bộ nhớ.

Một bẫy khác: dùng `ThreadPoolExecutor` với queue không giới hạn và đặt `maximumPoolSize=100` có thể **không khiến pool mở tới 100 worker** như tưởng tượng, vì executor thường ưu tiên xếp vào queue sau khi đạt core size thay vì tăng worker khi queue còn chỗ. Hãy hiểu chính xác cơ chế `corePoolSize`, queue và rejected policy.

## 7. Java 17: pool có giới hạn task đang chạy và hàng đợi

Ví dụ này xây một công đoạn tính toán theo batch: đọc `WorkItem` gồm mã dòng, số lượng và giá cent; `transform` tạo `WorkResult`. Mỗi result chỉ cho biết **tính toán trong JVM đã xong**, chưa phải output được ghi bền. Giới hạn:

- Tối đa `maxActive=4` Runnable đang thực thi trên executor.
- Tối đa `maxQueued=8` Runnable đã được nhận nhưng đang chờ.
- Khi không còn chỗ và worker bận, `AbortPolicy` từ chối có thể quan sát; **không** tự bỏ việc.

### Một lớp Java 17 có thể chạy độc lập

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedTasksExample {
    record WorkItem(String rowId, long units, long unitPriceCents) {}
    record WorkResult(String rowId, long lineTotalCents) {}

    static final class BoundedProcessor implements AutoCloseable {
        private final ThreadPoolExecutor executor;
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicInteger peak = new AtomicInteger();

        BoundedProcessor(int maxActive, int maxQueued) {
            if (maxActive <= 0 || maxQueued <= 0) {
                throw new IllegalArgumentException("Limits must be positive");
            }
            executor = new ThreadPoolExecutor(
                maxActive,
                maxActive,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(maxQueued),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }

        CompletableFuture<WorkResult> submit(WorkItem item) {
            if (item == null || item.rowId() == null
                    || item.rowId().isBlank()
                    || item.units() < 0
                    || item.unitPriceCents() < 0) {
                throw new IllegalArgumentException("Invalid work item");
            }

            CompletableFuture<WorkResult> result =
                new CompletableFuture<>();
            try {
                executor.execute(() -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);
                    try {
                        long cents = Math.multiplyExact(
                            item.units(), item.unitPriceCents()
                        );
                        result.complete(new WorkResult(
                            item.rowId(), cents
                        ));
                    } catch (RuntimeException error) {
                        result.completeExceptionally(error);
                    } finally {
                        active.decrementAndGet();
                    }
                });
            } catch (RejectedExecutionException rejected) {
                // Không được coi item là đã được xử lý.
                result.completeExceptionally(rejected);
            }
            return result;
        }

        int runningTasks() {
            return active.get();
        }

        int peakActiveTasks() {
            return peak.get();
        }

        int queuedTasks() {
            return executor.getQueue().size();
        }

        @Override
        public void close() {
            // Ngừng nhận task mới; không tự chứng minh mọi task đã xong.
            executor.shutdown();
        }
    }

    public static void main(String[] args) {
        try (BoundedProcessor processor = new BoundedProcessor(4, 8)) {
            List<CompletableFuture<WorkResult>> futures =
                new ArrayList<>();
            for (int i = 0; i < 10; i++) {
                futures.add(processor.submit(
                    new WorkItem("row-" + i, 2L, 150L)
                ));
            }

            int completed = 0;
            int rejected = 0;
            for (var future : futures) {
                try {
                    WorkResult row = future.join();
                    if (row.lineTotalCents() != 300L) {
                        throw new AssertionError("Wrong result");
                    }
                    completed++;
                } catch (CompletionException failure) {
                    if (failure.getCause()
                            instanceof RejectedExecutionException) {
                        rejected++;
                    } else {
                        throw failure;
                    }
                }
            }

            if (processor.peakActiveTasks() > 4
                    || completed + rejected != futures.size()) {
                throw new AssertionError("Concurrency contract violated");
            }
            System.out.printf(
                "done=%d, rejected=%d, peak=%d%n",
                completed, rejected, processor.peakActiveTasks()
            );
        }
    }
}
```

Trong chương trình trên, ta **không khẳng định** bao nhiêu task bị từ chối khi gửi 10 item: chúng có thể được worker xử lý rất nhanh nên queue chưa đầy. Điều bảo đảm về mặt cấu hình là tối đa 4 task thực thi trong executor đồng thời và queue chứa tối đa 8 task chờ. Muốn kiểm rejection chắc chắn cần cố ý giữ worker bận bằng công cụ đồng bộ trong test, như mục kiểm thử sau.

### Những giới hạn cần nhớ

1. `ThreadPoolExecutor` quản lý task **trên một JVM**; không giới hạn số worker ở máy khác.
2. Queue hữu hạn theo **số Runnable**, không giới hạn bytes của item hoặc các bản ghi đang được consumer giữ.
3. `CompletableFuture.join()` chỉ báo kết quả tính toán; chưa ghi database, chưa commit sink.
4. Bài toán có thể nhận lại item khi crash/replay. Muốn chống nhân số liệu cần `eventId`, output key/idempotency và checkpoint tương ứng.
5. `close()` ở đây chỉ gọi `shutdown`, không đợi task hoàn tất; ví dụ `main` đã chờ các future được nhận. Trong chương trình thật cần quy trình shutdown drain, timeout và phản hồi những task chưa xong.
6. `AbortPolicy` giúp quan sát overload, nhưng caller phải giữ item chưa được nhận để retry/backpressure hoặc fail batch. Việc bắt lỗi rồi bỏ qua **không** bảo toàn dữ liệu.
7. `peakActiveTasks` giúp kiểm định ranh giới **thực thi Runnable**, không đo các HTTP request bất đồng bộ mà Runnable đã khởi phát.

## 8. `Semaphore`: giới hạn tài nguyên tại đúng công đoạn

Nếu cùng một thread pool xử lý nhiều loại công việc, có thể chỉ muốn giới hạn **4 phép ghi DB đang hoạt động** chứ không giới hạn toàn bộ việc parse/normalize. Một `Semaphore` đại diện cho số slot ghi DB.

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class SynchronousDbGate {
    private final Semaphore slots;

    SynchronousDbGate(int maxConcurrentWrites) {
        if (maxConcurrentWrites <= 0) {
            throw new IllegalArgumentException("Invalid limit");
        }
        slots = new Semaphore(maxConcurrentWrites);
    }

    void writeWithLimit(Runnable blockingWrite)
            throws InterruptedException {
        if (!slots.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("DB_WRITE_CAPACITY");
        }
        try {
            blockingWrite.run(); // Lệnh đồng bộ, chỉ trả khi đã hoàn tất.
        } finally {
            slots.release(); // Kể cả khi write ném ngoại lệ.
        }
    }
}
```

**Đặt `tryAcquire` trước lời gọi I/O**, thả ở `finally`. Nếu hết slot, producer chờ tối đa 200 ms rồi nhận lỗi rõ; không tiếp tục gửi lệnh ghi vượt quota. Nếu luồng bị interrupt khi đang chờ, `InterruptedException` truyền ra để tầng điều phối xử lý việc dừng; không nên nuốt ngắt rồi nhận thêm vô hạn.

### Lưu ý về fairness và deadline

`new Semaphore(limit, true)` có chính sách xếp hàng công bằng cho **một số thao tác acquire có chờ**; nhưng không thay thế quota per-tenant hoặc cam kết fairness toàn hệ thống, và `tryAcquire()` không có timeout có thể không tôn trọng tính công bằng ấy theo semantics Java. Nếu một request có deadline 300 ms và đã chờ permit 200 ms, không được mặc nhiên cho nó thêm 300 ms downstream mà không xét ngân sách **end-to-end timeout**.

**Quan trọng:** ở ví dụ synchronous, `blockingWrite.run()` trả về có thể chỉ là **đã gửi vào buffer** tùy adapter. `Semaphore` chỉ giới hạn số lời gọi `run()` đang chạy, **không** xác nhận tác động đã commit bền. Giao thức checkpoint vẫn phải dựa trên ack thật của sink.

## 9. Asynchronous I/O: giữ permit cho đến khi có kết quả cuối

Một lỗi phổ biến là giới hạn chỉ đoạn **khởi phát request**:

```java
// SAI VỀ RANH GIỚI: permit được thả ngay sau khi gửi request.
slots.acquire();
try {
    sink.writeAsync(payment); // Trả future ngay, remote vẫn đang chạy.
} finally {
    slots.release();          // Cho request khác vượt giới hạn in-flight.
}
```

Nếu 1.000 lời gọi gửi async trong vài mili-giây, `Semaphore(4)` ở đoạn sai không chặn việc có hàng trăm request remote chưa hoàn tất. Giới hạn đúng là **giữ permit từ lúc bắt đầu request đến khi callback xác nhận kết quả cuối của request ấy**.

### Java 17: limiter cho các phép ghi bất đồng bộ

Adapter sink cần trả một `CompletionStage<CommitReceipt>` chỉ hoàn tất thành công khi sink đã xác nhận ghi theo **hợp đồng bền vững tương ứng**. Limiter không tạo durability; nó chỉ quản lý **admission/in-flight**.

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Function;

record PaymentToWrite(String eventId, long amountCents) {}
record CommitReceipt(String eventId, String commitReference) {}

final class AsyncCommitLimiter {
    private final int limit;
    private final Semaphore inFlight;

    AsyncCommitLimiter(int limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("Limit must be positive");
        }
        this.limit = limit;
        this.inFlight = new Semaphore(limit);
    }

    CompletableFuture<CommitReceipt> submit(
            PaymentToWrite payment,
            Function<PaymentToWrite, CompletionStage<CommitReceipt>> sink) {
        Objects.requireNonNull(payment, "payment");
        Objects.requireNonNull(sink, "sink");
        if (payment.eventId() == null
                || payment.eventId().isBlank()
                || payment.amountCents() < 0) {
            throw new IllegalArgumentException("Invalid payment");
        }

        if (!inFlight.tryAcquire()) {
            // Request chưa được khởi phát. Caller vẫn sở hữu việc retry.
            return CompletableFuture.failedFuture(
                new RejectedExecutionException("SINK_IN_FLIGHT_LIMIT")
            );
        }

        CompletionStage<CommitReceipt> stage;
        try {
            // Khởi phát request CHỈ SAU khi lấy được slot.
            stage = Objects.requireNonNull(
                sink.apply(payment), "sink returned null stage"
            );
        } catch (RuntimeException error) {
            inFlight.release(); // Lỗi đồng bộ trước khi có stage.
            return CompletableFuture.failedFuture(error);
        }

        CompletableFuture<CommitReceipt> result =
            new CompletableFuture<>();
        stage.whenComplete((receipt, error) -> {
            // Khi callback chạy, stage đã báo hoàn tất.
            inFlight.release();
            if (error != null) {
                result.completeExceptionally(error);
            } else if (receipt == null
                    || !payment.eventId().equals(receipt.eventId())
                    || receipt.commitReference() == null
                    || receipt.commitReference().isBlank()) {
                result.completeExceptionally(
                    new IllegalStateException("INVALID_COMMIT_RECEIPT")
                );
            } else {
                result.complete(receipt);
            }
        });
        return result;
    }

    int inFlightCount() {
        return limit - inFlight.availablePermits();
    }
}
```

**Cách hoạt động:** chỉ khi đã lấy permit mới gọi `sink.apply`. Nếu adapter ném lỗi trước khi trả stage, limiter thả permit. Với stage trả về bình thường, permit tiếp tục được giữ cho tới khi callback `whenComplete` chạy, bất kể thành công hay thất bại. Kết quả trả cho caller **không hoàn tất thành công** khi receipt thiếu hoặc không khớp `eventId`.

### Một ví dụ xác định được giới hạn bằng future giả

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.RejectedExecutionException;

AsyncCommitLimiter limiter = new AsyncCommitLimiter(2);
CompletableFuture<CommitReceipt> remoteA = new CompletableFuture<>();
CompletableFuture<CommitReceipt> remoteB = new CompletableFuture<>();

var a = limiter.submit(
    new PaymentToWrite("e1", 1000),
    p -> remoteA
);
var b = limiter.submit(
    new PaymentToWrite("e2", 2000),
    p -> remoteB
);
// Hai request đã khởi phát, stage chưa xong, inFlightCount() == 2.

var rejected = limiter.submit(
    new PaymentToWrite("e3", 3000),
    p -> CompletableFuture.completedFuture(
        new CommitReceipt(p.eventId(), "commit-3")
    )
);
try {
    rejected.join();
    throw new AssertionError("Expected capacity rejection");
} catch (CompletionException expected) {
    if (!(expected.getCause() instanceof RejectedExecutionException)) {
        throw expected;
    }
}

remoteA.complete(new CommitReceipt("e1", "commit-1"));
remoteB.complete(new CommitReceipt("e2", "commit-2"));

if (!a.join().eventId().equals("e1")
        || !b.join().eventId().equals("e2")
        || limiter.inFlightCount() != 0) {
    throw new AssertionError("Incorrect permit lifecycle");
}
```

Đây là **mô phỏng callback**, chưa có API mạng hoặc durable sink. Nó kiểm trực tiếp hai thuộc tính: (1) request thứ ba không được **khởi phát** khi hai slot còn bận và (2) permit được trả khi stage hoàn tất.

### Timeout và cancellation có một bẫy quan trọng

Một timeout phía client **không chứng minh** server chưa commit. Nếu chỉ gọi `future.orTimeout(...)` để future báo lỗi rồi thả permit, request thực tế có thể **vẫn đang chạy trên remote**. Khi đó giới hạn số request thực tế đang chạy ở remote **không còn bảo đảm tuyệt đối**.

Khi cần giới hạn cứng số tác vụ remote, phải có:

- Giao thức **cancel có xác nhận**, hoặc một nguồn sự thật cho biết request đã kết thúc;
- Quota riêng cho các thao tác **unknown commit outcome** đang chờ đối soát;
- Idempotency key và cách truy vấn commit marker trước khi retry;
- Deadline tổng và cơ chế dừng có giới hạn của nhà cung cấp.

`result.cancel(true)` ở future mà limiter trả về **không tự hủy** `CompletionStage` hoặc tác vụ remote. Trong ví dụ, permit vẫn được giữ tới khi stage gốc hoàn tất; nếu stage không bao giờ hoàn tất, slot có thể bị giữ vô hạn. Production cần xử lý timeout, hủy thật hoặc quarantine trạng thái đang không rõ kết quả, **không giải phóng mù quáng rồi tuyên bố chỉ có N request remote**.

## 10. Phân biệt giới hạn task với giới hạn đầu ra và state

Một pipeline ba công đoạn:

```text
                    maxActive=8
Input -> [normalize CPU] ------+
                               |
                               v
                         [bounded queue]
                               |
                               v
                         [enrichment API]
                         maxInFlight=16
                               |
                               v
                         [join / aggregation]
                         maxPendingGroups = ...
                               |
                               v
                         [DB sink]
                         maxInFlightWrites=4
```

Không thể chỉ đặt `maxActive=8` ở bước chuẩn hóa rồi mặc định toàn pipeline được bảo vệ. Mỗi stage có đặc trưng tài nguyên khác nhau: CPU, connection, pending join state, window accumulator và output chờ ack.

Để tránh nghẽn chéo:

- **Stage CPU**: chọn số worker hợp lý và queue bounded, tránh tạo triệu `CompletableFuture` trước khi chờ.
- **Stage API**: dùng in-flight semaphore và quota rate nếu đối tác giới hạn RPS.
- **Stage join/window**: giới hạn state count, bytes, tuổi pending theo event-time/watermark; không xóa state còn cần chỉ để giảm RAM.
- **Stage sink**: chỉ phát lệnh khi có permit, kiểm receipt; checkpoint/progress chỉ tiến qua những kết quả đã xác nhận an toàn.
- **Tại ranh giới giữa các stage**: khi stage sau đầy, truyền backpressure lên stage trước hoặc giữ quyền retry bền, không để queue vô hạn.

Nếu một bước join N:M có 100 bản trái và 50 bản phải cùng khóa, nó có thể phát **5.000 kết quả**. Giới hạn số task join đang chạy không tự giới hạn số output in-flight; phải có quota buffer và downstream phù hợp.

**Đầu ra được “tính xong” khác đầu ra được “ghi bền”.** Một `CompletableFuture` của phép map có thể hoàn tất trước khi request sink khởi phát, trong khi một future của API có thể trả “accepted for processing” nhưng dịch vụ đích chưa commit. Hãy dùng đúng mốc xác nhận theo hợp đồng để quyết định thả permit, ghi trạng thái và lưu checkpoint.

## 11. Batch hữu hạn: không tạo hàng triệu tác vụ rồi mới đợi

Một lỗi phổ biến khi dùng `CompletableFuture` là:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

// Mã chạy được, nhưng cách tổ chức SAI cho tập rất lớn:
List<Integer> source = List.of(1, 2, 3, 4);
var futures = source.stream()
    .map(row -> CompletableFuture.supplyAsync(
        () -> Math.multiplyExact(row, 10)
    ))
    .toList();

CompletableFuture.allOf(
    futures.toArray(CompletableFuture[]::new)
).join();
```

Mặc dù `supplyAsync` chạy trên executor, đoạn trên có thể tạo rất nhiều future và task đang chờ; nếu không truyền executor riêng, `supplyAsync` thường dùng `ForkJoinPool.commonPool` theo hợp đồng Java. Không nên dùng common pool chung cho toàn ứng dụng như một **quota riêng của công đoạn**. Việc gọi `allOf(...).join()` **sau khi đã submit hết** không tạo backpressure trước lúc queue/future phình to.

### `parallelStream()` cũng không phải bộ giới hạn in-flight cho sink

`source.parallelStream().map(...).toList()` có thể hữu ích cho một tập hữu hạn và các phép biến đổi **thuần, CPU-bound**, nhưng mức song song thực tế chịu ảnh hưởng của nguồn, terminal operation và executor/runtime liên quan; nó không cung cấp một tham số quota **theo từng dịch vụ downstream**. Đặc biệt, nếu bên trong `map` gọi `writeAsync` và trả future rất nhanh, việc chỉ điều khiển số thread chạy `map` không bảo đảm giới hạn số lệnh ghi chưa hoàn tất. Hãy áp in-flight gate ngay trước lời gọi sink như ở mục 9.

Không dùng `parallelStream().forEach(...)` để cùng sửa `HashMap`/accumulator chưa đồng bộ. Với các phép tổng hợp có thể phân tách, ưu tiên collector/reduction có combiner đúng, giữ identity của event và bù trừ khi có cập nhật; việc song song hóa không tự khử replay hoặc biến một thao tác có side effect thành idempotent.

### Giữ số tác vụ chưa hoàn tất dưới một ngưỡng

Với batch, có thể dùng `ExecutorCompletionService` để giới hạn số công việc đã submit nhưng chưa thu kết quả. Ví dụ dưới đây chỉ nhằm minh họa **tính toán trong JVM**, không phải ghi sink bền:

```java
import java.util.List;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

List<Integer> rows = List.of(1, 2, 3, 4, 5, 6, 7, 8, 9, 10);
ExecutorService pool = Executors.newFixedThreadPool(4);
ExecutorCompletionService<Long> completed =
    new ExecutorCompletionService<>(pool);

int maxOutstanding = 6; // active + đã submit nhưng chưa thu kết quả
int outstanding = 0;
long checksum = 0L;
try {
    for (int value : rows) {
        if (outstanding >= maxOutstanding) {
            long done = completed.take().get();
            checksum = Math.addExact(checksum, done);
            outstanding--;
        }
        completed.submit(() -> Math.multiplyExact((long) value, 10L));
        outstanding++;
    }
    while (outstanding > 0) {
        long done = completed.take().get();
        checksum = Math.addExact(checksum, done);
        outstanding--;
    }
} finally {
    pool.shutdown();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        pool.shutdownNow();
    }
}
// checksum == 550; tối đa 6 job đã submit mà chưa thu kết quả.
```

Trong Java 17, phép `get()` của `Future` có thể ném `ExecutionException` và `InterruptedException`, vì vậy snippet trên cần nằm trong một phương thức có `throws Exception` hoặc xử lý các ngoại lệ đó. **Nếu một task thất bại hoặc bị ngắt**, vòng xử lý phải đánh dấu batch chưa hoàn tất, lưu quyền replay và kiểm soát các task còn lại; `shutdown()` không tự đảm bảo xuất kết quả hoàn chỉnh.

**Tại sao dùng `newFixedThreadPool(4)` vẫn chấp nhận được trong ví dụ này?** Hàng đợi mặc định không có capacity, nhưng **caller áp `maxOutstanding=6` trước khi submit** nên số tác vụ trong queue của riêng ví dụ được chặn theo một bất biến bên ngoài. Nếu executor được chia sẻ với producer khác, hoặc một đường code bỏ qua quy tắc này, không còn bảo đảm queue bounded toàn cục.

### Một chunk xong tính toán chưa có nghĩa checkpoint được tiến

Khi batch đọc chunk `[100,200)`, quyền lưu `nextOffset=200` chỉ có sau khi **đầu ra của toàn bộ chunk và các nhánh rejected bắt buộc** được xác nhận theo hợp đồng. Việc `Future.get()` thành công chỉ báo tính toán trong executor hoàn tất; không thay thế durable receipt ở sink. Với các chunk chạy song song, checkpoint chỉ tiến tới **ranh giới liên tục đã xác nhận**, không nhảy qua một chunk đang retry vì chunk sau đã xong.

### Chi phí đầu ra còn phải được giới hạn

Nếu một task đọc 1.000 dòng, `flatMap` hoặc join N:M có thể tạo 100.000 kết quả; giới hạn sáu task không giới hạn kích thước result. Cần thêm **maximum output rows/bytes in-flight**, ghi từng chunk và cơ chế spill nếu cần. Với bộ nhớ hạn chế, đừng lưu mọi kết quả của hàng triệu future vào một `List` chờ publish cuối.

## 12. Streaming: backpressure phải đi ngược đến nguồn

Trong pipeline streaming, producer có thể gửi dữ liệu liên tục và không có điểm kết thúc tổng thể. Nếu tốc độ nhận trung bình `\lambda_{\mathrm{in}}` vượt tốc độ xử lý/commit `\lambda_{\mathrm{out}}`:

\[
\Delta \text{backlog} \approx
(\lambda_{\mathrm{in}}-\lambda_{\mathrm{out}})\times \Delta t
\]

với điều kiện các tốc độ gần như ổn định trong khoảng `\Delta t` và không có biện pháp điều tiết. Ví dụ nhận 1.000 event/giây nhưng sink chỉ commit 800/giây trong 5 phút thì backlog tăng xấp xỉ **60.000 event**. Giới hạn concurrency làm giảm số tác vụ chạy, **không tự khiến producer dừng gửi**.

### Tín hiệu ngược dòng

```text
Broker / source (có thể replay)
          |
          v
  [decoder / validator]
          |
          v
  [bounded queue]  <--- đầy
          |              |
          v              v
  [workers / state]   PAUSE / giảm demand / retry sau
          |
          v
  [sink concurrency limiter]
          |
          v
  [durable ack -> checkpoint]
```

Các hệ streaming có thể hỗ trợ **pause/resume partition**, demand-based subscription, bounded mailboxes, operator backpressure, quota theo connector hoặc external retry store. Chọn cơ chế dựa trên runtime thật; không mặc định mọi `Stream` trong Java có chức năng ấy.

### `Flow.Subscription.request(n)` và số lượng đang xử lý

Trong Java `java.util.concurrent.Flow`, một subscriber có thể yêu cầu thêm `n` item bằng `request(n)`. Nhưng **demand còn lại không tự bằng số request HTTP đang xử lý**:

- Subscriber có thể nhận một event rồi khởi phát nhiều operation async.
- Xử lý một event có thể sinh nhiều output từ join/`flatMap`.
- Một event đã được giao tới subscriber nhưng vẫn chưa hoàn tất sink.
- Một lần `request(100)` không tự giới hạn số DB connection ở mức 10.

Với async stage, mô hình thực hành là **chỉ mở thêm demand khi có quota cho các công việc downstream phát sinh**, và có cơ chế quản lý kết quả/ack tương ứng. Nếu một event có thể tạo nhiều request, cần dự toán/quota ở **cấp request**, không chỉ số input item.

### Offset không được đi trước phần đã được xử lý an toàn

Một nguồn có replay có thể được pause khi downstream đầy. Không commit offset chỉ vì event đã vào queue RAM hoặc vì một task đã khởi phát request. Nếu worker crash sau khi commit offset nhưng trước khi sink ghi bền, kết quả có thể mất; nếu sink ghi trước offset, event sẽ được replay, cần idempotent sink.

Với streaming có checkpoint state, watermark và event-time timers, giới hạn concurrency cần phối hợp với **checkpoint barriers**, các bản chưa ack và state snapshot. Cắt task đang chạy mà không hoàn tất/cancel có kiểm soát có thể khiến checkpoint chứa trạng thái không tương thích với output đã phát.

## 13. Theo khóa, theo tenant và theo loại tài nguyên

Giới hạn 20 task toàn job có thể không công bằng khi một tenant tạo 19 task lâu còn các tenant khác chỉ còn một slot. Một hot key có thể khiến tất cả worker bận với cùng khóa mà không tăng throughput vì còn phải khóa state.

Thiết kế quota nhiều tầng:

| Phạm vi | Ví dụ | Mục đích |
|---|---|---|
| **Global/job** | 100 request in-flight | Bảo vệ tổng ngân sách tài nguyên |
| **Per-worker** | 10 request đang xử lý | Tránh một JVM cạn thread/connection |
| **Per-tenant** | 4 request/tenant | Tránh tenant lớn làm đói tenant nhỏ |
| **Per-key** | 1 mutation đang áp dụng cho `orderId` | Bảo vệ bất biến state/changelog |
| **Per-resource** | 6 write vào DB-X, 12 lookup API-Y | Tôn trọng giới hạn của từng downstream |
| **Per-operation** | 2 thao tác export file lớn | Bảo vệ tác vụ tốn bộ nhớ/đĩa đặc biệt |

Khi acquire nhiều permit, phải quy định **thứ tự và cách hoàn lại quota** để tránh deadlock/rò rỉ:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

Semaphore global = new Semaphore(8);
Semaphore tenant = new Semaphore(2); // Ví dụ tenant cụ thể.

void runForTenant(Runnable operation) {
    if (!global.tryAcquire()) {
        throw new RejectedExecutionException("GLOBAL_LIMIT");
    }
    boolean tenantAcquired = false;
    try {
        if (!tenant.tryAcquire()) {
            throw new RejectedExecutionException("TENANT_LIMIT");
        }
        tenantAcquired = true;
        operation.run();
    } finally {
        if (tenantAcquired) {
            tenant.release();
        }
        global.release(); // Kể cả khi không lấy được slot tenant.
    }
}
```

Đây là ví dụ thao tác **đồng bộ**; với async operation phải giữ **cả hai permit tới khi kết quả async tương ứng hoàn tất**, không thả khi chỉ vừa khởi phát. Nếu có nhiều resource cần acquire theo thứ tự khác nhau, phải thiết kế thứ tự cố định hoặc nonblocking rollback/retry để tránh các task giữ quota A mãi trong khi chờ quota B.

### Công bằng không chỉ là dùng `Semaphore(true)`

Fair semaphore có thể giúp về thứ tự một số thao tác chờ, nhưng không bảo đảm công bằng giữa tenant nếu một tenant tạo hàng nghìn request liên tục. Có thể cần **queue per-tenant**, lịch round-robin/weighted fair queuing, concurrency limit per-tenant và policy ưu tiên được xác nhận. Trong một hệ xử lý nghiệp vụ, priority cao cũng không có nghĩa được phép bỏ qua các event priority thấp mà vẫn lưu checkpoint như đã xử lý.

## 14. Retry, timeout và độ nhân tải

Khi request thất bại tạm thời, retry là cần thiết nhưng có thể biến **một** event thành nhiều request đồng thời:

```text
Event E -> request attempt #1 -> timeout (remote có thể vẫn đang chạy)
        -> request attempt #2 -> timeout
        -> request attempt #3 -> thành công

Client nhìn thấy một thao tác nghiệp vụ.
Remote có thể đã thực thi nhiều hơn một attempt.
```

Nếu mỗi lần retry lại cấp `eventId` hoặc idempotency key mới, dịch vụ đích không nhận ra cùng một nghiệp vụ. Tăng concurrency để “bù các request đang timeout” còn có thể làm tải tăng khi downstream đang suy yếu.

### Các chính sách retry cần có

1. **Idempotency key ổn định** cho cùng thao tác nghiệp vụ, được sink hỗ trợ trong thời hạn cam kết.
2. **Retry budget có giới hạn**: tối đa số lần, tổng thời gian và số request chưa biết kết quả.
3. **Backoff với jitter** để các worker không retry cùng một nhịp; tránh retry storm.
4. **Phân loại lỗi**: input invalid hoặc conflict vĩnh viễn không được retry vô hạn như lỗi mạng.
5. **Timeout end-to-end**: thời gian queue + acquire permit + connect + xử lý + ack phải được tính theo SLA.
6. **Circuit breaker / overload response** khi downstream không còn đáp ứng, có cách phục hồi/thăm dò phù hợp.
7. **Quyền sở hữu khi từ chối**: nếu request không được admission, nguồn hoặc retry store phải giữ bản ghi; không ack thành công.

### Hai loại giới hạn trong chuỗi retry

- **Concurrency của attempt:** có bao nhiêu request hiện đang chạy.
- **Concurrency của business operation chưa hoàn tất:** có bao nhiêu sự kiện nghiệp vụ đang chờ kết quả cuối, có thể trải qua nhiều attempt.

Nếu mỗi operation luôn chỉ cho một attempt chạy tại một thời điểm, hai hạn mức gần nhau. Nếu thư viện tự hedge/retry trong nền, một operation có thể tạo nhiều request thực sự; phải kiểm hợp đồng client và giới hạn tổng số attempt, không chỉ số operation.

**Không nhầm timeout với rollback.** Khi remote có thể đã commit nhưng client không nhận ack, trạng thái phải được xem là **UNKNOWN_COMMIT**, cần truy vấn commit marker hoặc retry idempotent, không tự cộng lại tiền rồi cho rằng lần trước thất bại.

## 15. Concurrency trong group, join và keyed state

Tăng số task đồng thời còn liên quan tới **quyền sở hữu trạng thái**:

| Công đoạn | Có thể tăng concurrency ra sao? | Bất biến cần giữ |
|---|---|---|
| Parse/normalize thuần | Chia input, mỗi task tạo record bất biến | Không chia sẻ object mutable bị ghi cùng lúc |
| Filter thuần | Chia theo chunk/partition | Cùng rule/version và không bỏ nhánh lỗi |
| Group/aggregate | Local partial aggregation rồi merge hoặc keyed owner | Không mất update, không cộng replay |
| Dedup | Partition theo event key hoặc atomic idempotency store | Cùng event không được áp tác động hai lần |
| Window | Key/window owner với state và timer | Event-time, watermark, late update đúng |
| Stream join | Partition theo join key và giữ pending mỗi phía | Không bỏ match muộn, không nhân N:M sai |
| Incremental UPSERT/DELETE | Owner theo entity hoặc conditional version update | Revision cũ không ghi đè revision mới |

Một `HashMap` được dùng chung giữa 8 task không trở thành đúng chỉ vì đã giới hạn concurrency xuống 4. Nếu các task cùng sửa state, vẫn có **race/lost update**. Cần thread confinement, `ConcurrentHashMap.compute` đúng phạm vi, lock, transaction hoặc single-writer theo key.

### Nhiều task cùng key không tăng khả năng cập nhật tuần tự

Nếu tất cả event đều là cập nhật của một đơn hàng, các revision cần áp theo logic version/transition. Việc tạo 20 task cùng sửa một entity có thể chỉ tạo contention; tăng số worker không phá giới hạn logic của một owner. Để mở rộng, cần chia theo **khóa độc lập**, có thể tách local pre-aggregation khi phép toán kết hợp được, rồi merge đúng; không tự chia một chuỗi patch có thứ tự cho nhiều owner rồi kỳ vọng kết quả tự hội tụ.

### Concurrency limit và fan-out là hai rủi ro khác nhau

Một join có 10 task active nhưng mỗi task tạo 100.000 output có thể vẫn làm sink/heap quá tải. Ngoài `maxConcurrentJoins`, phải giới hạn output count/bytes, pending-per-key và **số cặp match phát ra đồng thời**. Không cắt số match tùy ý nếu nghiệp vụ yêu cầu đầy đủ; hãy backpressure/spill/chunk output hoặc thay thuật toán join theo cardinality thực.

## 16. Phân tán: giới hạn per-worker khác giới hạn toàn hệ

Giả sử một cluster có 5 worker, mỗi worker cấu hình `maxInFlightWrites=8`. Trong lúc mọi worker bận:

\[
\text{possibleClusterInFlight} \le 5\times 8=40.
\]

Nếu dịch vụ đích chỉ cho phép **20 request đồng thời trên toàn cluster**, cấu hình từng worker 8 **không đạt** quota toàn hệ. Cần:

- Phân bổ ngân sách trước cho từng worker, ví dụ mỗi worker 4 khi có đúng 5 worker và quota tổng 20;
- Hoặc một **shared/distributed concurrency limiter** có thao tác cấp slot nguyên tử, lease/TTL và xử lý crash;
- Hoặc một scheduler tập trung đưa việc tới số worker/slot đã cam kết, với cơ chế failover và fencing.

### Khi worker tự tăng giảm, quota phải được điều phối lại

Một ngân sách cố định per-worker có thể mất đúng đắn khi autoscale từ 5 lên 10 worker. Nếu mỗi worker vẫn cho 4 request, tổng có thể tăng từ 20 lên 40. Phải điều chỉnh lại quota hoặc dùng một giới hạn toàn cục đủ mạnh.

Nhưng **central limiter** cũng không đơn giản là một `AtomicInteger` trong một JVM. Nó cần:

- Cơ chế cấp slot **nguyên tử** trên nhiều node, không cấp cùng slot hai lần do race.
- Xử lý worker chết khi đang giữ permit.
- Timeout/lease có thể thu hồi slot nhưng phải xét **request remote còn chạy**.
- **Fencing token/epoch** nếu owner cũ thức dậy sau khi slot bị chuyển cho owner mới và muốn ghi tiếp.
- Tính nhất quán cần thiết trước network partition; trong trường hợp không thể chắc chắn, chọn từ chối/tạm dừng hơn là vượt quota cứng.
- Metrics per-node và toàn cluster, cùng phiên bản cấu hình.

### Hard global cap và soft operational target

Nên phân biệt:

- **Hard cap:** không được vượt, ví dụ giấy phép/connection tối đa của downstream; khi không chứng minh còn slot thì fail closed hoặc chờ.
- **Soft target:** mức đồng thời giúp throughput/latency tốt; có thể điều chỉnh khi đo đạc thay đổi.

Một hệ điều phối eventual-consistency có thể phù hợp soft target nhưng **không đủ** khi cần hard cap có bảo đảm nghiêm ngặt trong mọi tình huống partition/crash. Đồng thời, một lease hết hạn trong coordinator chưa chắc request ở remote đã chấm dứt; cần xác định chính xác tài nguyên được bảo vệ và khả năng hủy/kiểm tra trạng thái của nó.

## 17. Điều chỉnh động giới hạn đồng thời

Giới hạn cố định là điểm bắt đầu dễ kiểm soát. Khi downstream thay đổi theo giờ hoặc theo tải, có thể xem xét **adaptive concurrency limit** dựa trên quan sát:

| Tín hiệu | Nếu tăng bất thường, có thể chỉ ra |
|---|---|
| `p95/p99 request latency` | Downstream bắt đầu bão hòa, queue hoặc network trễ |
| `timeout/error rate` | Quá tải, lỗi mạng hoặc dependency hỏng |
| `confirmed throughput` | Concurrency tăng nhưng commit không tăng nữa |
| `queue oldest age` | Backlog đang kéo dài |
| `connection pool wait time` | Client đang tranh connection |
| `CPU/GC/memory` | Worker bị giới hạn bởi tài nguyên cục bộ |
| `retry attempts per operation` | Hệ đang khuếch đại tải lên dependency |

Một vòng điều khiển có thể:

1. Chọn `minLimit`, `maxLimit` và hard cap theo hợp đồng dịch vụ.
2. Bắt đầu ở mức an toàn, tăng dần khi throughput còn cải thiện và lỗi/latency trong ngân sách.
3. Giảm giới hạn khi p95 latency, timeout hoặc queue age tăng rõ.
4. Dùng cửa sổ quan sát, hysteresis và thời gian ổn định để tránh tăng/giảm liên tục.
5. Theo dõi chất lượng dữ liệu và số retry, không chỉ tốc độ.

Ví dụ **AIMD (additive increase, multiplicative decrease)** là một họ chiến lược: tăng nhẹ khi hệ ổn định, giảm theo tỷ lệ khi phát hiện quá tải. Đây không phải công thức tối ưu cho mọi workload; cần kiểm bằng load test và quy tắc giám sát cụ thể. **Không vượt hard cap** chỉ để đạt throughput mục tiêu.

### Không điều chỉnh rate để che lỗi cấu trúc

Nếu một hot key làm nghẽn operator, tăng concurrency toàn job có thể không cải thiện. Nếu join thiếu điều kiện và nhân số dòng, tăng quota chỉ làm sai số liệu nhanh hơn. Nếu sink thiếu idempotency, tăng/giảm concurrency không sửa được replay. Hãy xác nhận **nguyên nhân nghẽn và tính đúng đắn nghiệp vụ** trước khi tự động tuning.

## 18. Metrics, cảnh báo và đối soát

Nên đo theo stage/resource/worker và phiên bản cấu hình; tránh dùng từng event ID hoặc ID khách hàng làm metric label có cardinality vô hạn.

| Metric | Ý nghĩa | Mục đích |
|---|---|---|
| `active_tasks` | Số task đang chạy trong pool | Kiểm có vượt `maxActive` không |
| `queued_tasks` / `queued_bytes` | Số task/bytes đang chờ | Phát hiện backlog, rủi ro heap |
| `oldest_queue_age` | Độ tuổi item chờ lâu nhất | Cảnh báo SLA trước khi timeout |
| `inflight_sink_requests` | Lệnh sink đã gửi nhưng chưa hoàn tất | Kiểm hard/soft limit downstream |
| `available_permits` | Số slot hiện còn | Phát hiện thiếu/không trả permit |
| `admission_rejections{reason}` | Số request bị từ chối trước khi chạy | Đo overload và quyền retry |
| `task_completion_rate` | Số phép tính hoàn tất/giây | So với confirmed throughput |
| `sink_commit_rate` | Số kết quả ghi bền/giây | Đo năng lực thật |
| `sink_ack_latency_p95` | Thời gian từ request đến ack | Điều chỉnh in-flight limit |
| `timeout_rate` / `unknown_commit_count` | Không biết kết quả request | Ưu tiên idempotent reconciliation |
| `retry_attempts` / `retry_backlog_age` | Tải do retry | Phòng retry storm |
| `checkpoint_lag` / `restore_failures` | Tiến độ bền và phục hồi | Phát hiện cửa sổ lỗi |
| `state_keys` / `window_state_bytes` | Dung lượng keyed/window state | Theo dõi tác động khi backpressure |
| `hot_key_lag` / `tenant_slot_wait` | Phân bố tải không công bằng | Tuning per-key/tenant |
| `global_quota_usage` | Slot dùng toàn cluster | Kiểm quota phân tán |

**Metric phải có cùng phạm vi và thời gian đo** nếu dùng để đối soát. `task_completion_rate` có thể cao vì hàng nghìn phép map đã xong, trong khi `sink_commit_rate` thấp vì DB chậm. Nếu báo “đã xử lý 1 triệu bản ghi” dựa trên số task hoàn thành nhưng chỉ 800 nghìn kết quả đã commit, báo cáo sẽ sai về mức hoàn tất.

### Bất biến có thể kiểm tra

Cho một stage có định nghĩa rời nhau theo từng **lượt nhận**:

\[
\text{admissionAttempts}
= \text{acceptedAttempts}+\text{rejectedAttempts}.
\]

Trong một snapshot của các công việc đã nhận nhưng chưa kết thúc:

\[
\text{acceptedUnfinished}
=\text{queued}+\text{running}+\text{asyncPending}
\]

**chỉ khi** mỗi việc nằm đúng một trạng thái và các phép đếm dùng cùng một cutoff. Nếu một task vừa chạy vừa chờ I/O async, nó có thể được hai metric khác nhau đếm theo **hai chiều quan sát**, không được cộng vào phương trình rời nhau một cách mù quáng.

Tương tự, trong batch có thể so unique input events với unique committed outputs theo grain **sau validation/dedup/filter/group/join**. Số output rows không nhất thiết bằng input rows: group làm giảm, join N:M làm tăng. Cần một bất biến theo **đơn vị nghiệp vụ**, không chỉ so số dòng.

## 19. Kiểm thử giới hạn đồng thời và xử lý khi quá tải

### Ma trận kiểm thử

| Tình huống | Cách tạo | Kỳ vọng |
|---|---|---|
| Dưới quota | 2 công việc, giới hạn 4 | Tất cả được nhận và hoàn tất |
| Đúng quota active | 4 task giữ worker bận | `activeTasks <= 4` mọi thời điểm |
| Queue đầy | 4 worker + 8 task xếp hàng, thêm task nữa | Rejection rõ, không làm mất input chưa ack |
| Task hoàn tất | Một worker trả kết quả | Slot được tái sử dụng |
| Task ném ngoại lệ | Biến đổi gặp overflow/sai schema | Slot/permit được trả, lỗi không biến thành thành công |
| Semaphore sync | Một write ném exception | `finally` trả permit đúng một lần |
| Async còn pending | 2 future chưa hoàn tất, limit 2 | Request thứ ba bị từ chối **trước khi khởi phát** |
| Async hoàn tất | Future gốc được complete | Thả permit, request mới có thể vào |
| Async cancel ở caller | Cancel future wrapper | Remote request không mặc nhiên hủy; không giải phóng quota thiếu căn cứ |
| Remote timeout chưa biết commit | Future kết thúc lỗi, remote có thể còn chạy | Idempotency/reconciliation, không tự nhận là rollback |
| Producer nhanh, sink chậm | Duy trì `inRate > outRate` | Backpressure, không queue vô hạn |
| Retry storm | Nhiều timeout cùng lúc | Retry budget/backoff, cap attempt và rate |
| Hot key | 90% record cùng entity | Không race, có lag/quota và cảnh báo |
| Hai tenant | Tenant A chiếm nhiều slot | Tenant B vẫn có chính sách admission rõ |
| Global cap | 5 worker, hard cap 20 | Tổng slot không vượt 20 kể cả autoscale |
| Worker crash | Đang giữ lease/permit | Quy trình recover/fencing không tạo hai owner hợp lệ |
| Sink commit rồi checkpoint fail | Replay input | Kết quả không bị áp dụng hai lần |
| Join fan-out | 1 key sinh rất nhiều cặp | Giới hạn output/in-flight, không drop âm thầm |
| Restart/rescale | Đổi số worker | State/offset và quota owner được khôi phục theo contract |

### Test xác định được việc từ chối queue

Trong `BoundedTasksExample`, task tính quá nhanh để dự đoán chính xác thời điểm đầy queue. Đoạn Java 17 dưới đây dùng `CountDownLatch` để **giữ hai worker đang chạy**, sau đó nạp đúng hai task chờ và kiểm chắc task tiếp theo bị từ chối:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class QueueCapacityTest {
    public static void main(String[] args)
            throws InterruptedException {
        ThreadPoolExecutor pool = new ThreadPoolExecutor(
            2, 2, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(2),
            new ThreadPoolExecutor.AbortPolicy()
        );
        CountDownLatch started = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);

        Runnable blockingTask = () -> {
            started.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        };

        try {
            pool.execute(blockingTask);
            pool.execute(blockingTask);
            if (!started.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Workers did not start");
            }

            pool.execute(() -> {}); // queued 1
            pool.execute(() -> {}); // queued 2
            if (pool.getQueue().size() != 2) {
                throw new AssertionError("Queue should be full");
            }

            boolean rejected = false;
            try {
                pool.execute(() -> {}); // vượt capacity
            } catch (RejectedExecutionException expected) {
                rejected = true;
            }
            if (!rejected) {
                throw new AssertionError("Fifth task was not rejected");
            }
        } finally {
            release.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Kiểm thử này xác nhận **pool-local**: 2 active, 2 queued; task thứ 5 bị từ chối. Nó **không** kiểm durably acknowledged sink hay bảo đảm toàn cluster. Production cần test bổ sung:

- Theo dõi số active/queue/in-flight bằng metric ở cùng thời điểm và so với hard cap.
- Inject network timeout, remote ack trễ, retry, cancellation và process crash.
- Kiểm case một thao tác đã commit nhưng client không nhận ack: replay **không làm tăng tác động** nhờ idempotency.
- Thử cả task nhỏ, payload cực lớn, nhóm có hàng triệu key và join fan-out để đo bytes/state.
- Dùng cùng snapshot để đối soát kết quả batch và streaming sau khi chốt; so theo event identity, watermark policy và sink commit cutoff.
- Stress nhiều producer cùng gọi `submit`, nhiều worker autoscale và hot key để tìm race hoặc starvation.

### Đo hiệu năng mà không làm sai mục tiêu

Một kịch bản benchmark nên tăng concurrency theo từng bậc, ghi **throughput commit bền, p95/p99 latency, error rate, bytes/state, CPU, queue age**. Nếu throughput không tăng nhưng p99 tăng mạnh, tăng thêm task chỉ làm hệ chậm/thiếu ổn định hơn. Kiểm kết quả nghiệp vụ trong mọi mức tải, vì một benchmark đạt RPS cao nhưng bỏ bản ghi khi queue đầy không phải một pipeline đúng.

## 20. Checklist trước khi triển khai

1. **Đơn vị “concurrent task” đã rõ chưa?** Thread đang chạy, job đã nhận, hay request remote chưa hoàn tất?
2. **Từng stage có quota riêng chưa?** CPU, blocking I/O, async HTTP, DB sink, pending join và window state cần ngân sách khác nhau.
3. **Rate limit, concurrency limit và queue capacity** có được định nghĩa riêng, tránh lấy một con số thay cả ba không?
4. **Giới hạn được giữ tại admission**, trước khi tạo request/tác động khó đảo ngược, hay chỉ kiểm khi queue đã phình?
5. **Acquire/release permit có đúng vòng đời không?** Ngoại lệ, timeout, cancellation và unknown remote commit đã có chính sách?
6. **Queue và bộ nhớ có bounded không?** Có giới hạn cả số task, bytes, thời gian chờ và in-flight output?
7. **Nguồn có nhận backpressure không?** Khi stage đầy, event chưa được nhận vẫn có quyền replay; có tránh ack quá sớm?
8. **Thread pool có đúng cấu hình không?** `newFixedThreadPool` hoặc common pool có thể để hàng đợi không được giới hạn theo nhu cầu.
9. **Async request được tính tới kết quả cuối chưa?** Không thả permit chỉ vì `writeAsync` trả future.
10. **Retry có giới hạn và idempotent không?** Timeout chưa biết commit không bị coi là rollback mặc định.
11. **State dùng chung có bảo đảm đồng thời không?** Một bộ `get-put` trên map chia sẻ không đủ; keyed ownership, atomic update hay transaction cần được xác nhận.
12. **Hard cap toàn cluster** có còn đúng khi tăng số worker, mất mạng hoặc worker cũ chưa bị fence không?
13. **Per-tenant/per-key fairness** đã được xét để tránh một nguồn nóng dùng hết quota chưa?
14. **Checkpoint/offset** có chỉ tiến qua dữ liệu đã xử lý an toàn và kết quả tương ứng đã được sink xác nhận không?
15. **Giám sát** có phân biệt active, queued, in-flight, attempted, committed, rejected, retried và unknown outcome không?
16. **Test biên** đã có queue đầy chắc chắn, exception, canceled future, remote timeout, worker crash, rescale, hot key và fan-out chưa?
17. **Tuning** có dựa trên confirmed throughput và latency/tỷ lệ lỗi, không chỉ số thread hoặc số message đã gửi?

**Kết luận:** giới hạn số tác vụ đang thực thi đồng thời là **một hợp đồng quản lý tài nguyên và quyền xử lý**, không chỉ là đặt `threadCount`. Cần xác định rõ đơn vị đo, giữ số active và in-flight trong giới hạn, dùng queue bounded/backpressure khi đầy, và bảo đảm tác vụ chưa nhận vẫn có đường retry an toàn. Với Java 17, `ThreadPoolExecutor` phù hợp để giới hạn task đang chạy; `Semaphore` hữu ích để giữ slot cho đến khi công đoạn đồng bộ hoặc bất đồng bộ thật sự hoàn tất. Khi mở rộng sang batch, streaming và phân tán, phải phối hợp điều tiết tải với state ownership, idempotency, checkpoint và xác nhận đầu ra bền. Làm đúng các ranh giới ấy giúp pipeline DATA_PROCESSING ổn định dưới tải cao **mà không đánh đổi tính đầy đủ và chính xác của dữ liệu**.
