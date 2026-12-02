# Theo dõi trạng thái chạy, hoàn thành, thất bại và đã hủy

## 1. Vì sao pipeline cần trạng thái vận hành rõ ràng?

Trong module **DATA_PROCESSING**, một pipeline đọc dữ liệu, **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** bằng Java Collections và Stream API. Khi triển khai thành batch, luồng sự kiện liên tục hoặc công việc phân tán, hệ thống không chỉ cần biết **kết quả đúng hay sai** mà còn phải trả lời:

- Công việc đã được tiếp nhận nhưng đang **chờ chạy**, hay thực sự đang dùng CPU/I/O?
- Bản ghi đã qua bước `filter` nhưng chưa qua `join` có được coi là hoàn thành không?
- Một tác vụ thất bại vì dữ liệu hỏng, nguồn I/O lỗi hay executor quá tải?
- Người dùng gửi yêu cầu **hủy** thì chương trình đã dừng thật chưa, hay mới ghi nhận yêu cầu?
- Kết quả tổng hợp đã tính xong nhưng chưa ghi/commit đến đích có được coi là thành công không?
- Sau khi worker mất kết nối hoặc tiến trình chết, ai xác định công việc còn chạy hay đã kẹt?

Nếu chỉ có cờ `isRunning`, ta không thể phân biệt công việc chưa chạy, thất bại, bị hủy hoặc đã chạy xong. Ngược lại, một dashboard chỉ có số “thành công” mà không ghi lỗi hoặc yêu cầu hủy có thể tạo cảm giác hệ thống khỏe dù dữ liệu đang mất.

**Mục tiêu:** định nghĩa trạng thái có ý nghĩa, quản lý chuyển trạng thái đúng, phát sự kiện/metric để quan sát và phục hồi khi lỗi. Đây là nền tảng cho **vận hành, đối soát chất lượng dữ liệu, điều tiết tải và kiểm chứng kết quả**.

## 2. Định nghĩa trạng thái và mốc hoàn thành

Một mô hình phổ biến dành cho **một lần chạy** (*run*) của pipeline:

| Trạng thái | Ý nghĩa | Có kết thúc không? |
| --- | --- | --- |
| `QUEUED` | Đã nhận yêu cầu, chưa bắt đầu xử lý; có thể đang chờ executor hoặc hệ thống điều phối | Không |
| `RUNNING` | Worker đã bắt đầu thực thi công đoạn được giao | Không |
| `CANCEL_REQUESTED` | Đã nhận yêu cầu hủy nhưng chưa xác nhận việc dừng hoàn tất | Không |
| `COMPLETED` | Đã đáp ứng **điều kiện thành công được định nghĩa** cho run | Có |
| `FAILED` | Run không thể hoàn thành đúng hợp đồng và được đánh dấu thất bại | Có |
| `CANCELLED` | Run không tiếp tục xử lý và việc hủy đã được xác nhận theo hợp đồng | Có |

**Trạng thái kết thúc (terminal)** là `COMPLETED`, `FAILED` và `CANCELLED`. Với một lần chạy đã đóng sổ, chỉ **một** trong ba kết quả này được ghi nhận.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker nhận việc
    QUEUED --> CANCELLED: hủy trước khi chạy
    QUEUED --> FAILED: từ chối lập lịch / lỗi điều phối
    RUNNING --> COMPLETED: kết quả đạt điều kiện commit
    RUNNING --> FAILED: lỗi không phục hồi
    RUNNING --> CANCEL_REQUESTED: yêu cầu hủy
    CANCEL_REQUESTED --> CANCELLED: worker dừng và xác nhận
    CANCEL_REQUESTED --> FAILED: hủy không thực hiện được / lỗi được xác nhận
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Sơ đồ là **hợp đồng trạng thái minh họa**, không phải enum bắt buộc của Java hay mọi framework. Một hệ thống có thể bổ sung `VALIDATING`, `RETRY_WAIT`, `COMMITTING`, `TIMED_OUT`; phải định nghĩa các trạng thái đó có kết thúc hay không và cách chúng chuyển tiếp.

### Phải định nghĩa “COMPLETED” ở đúng ranh giới

Ví dụ một batch tổng hợp doanh thu gồm:

1. Đọc thành công 10.000 dòng.
2. Chuẩn hóa/lọc/nhóm và tính xong các kết quả trong RAM.
3. Ghi kết quả vào database.
4. Database xác nhận commit.
5. Ghi nhận run thành công cùng phiên bản dữ liệu đầu ra.

Nếu hợp đồng nghiệp vụ yêu cầu báo cáo đã được **commit**, việc hoàn tất bước 2 **chưa đủ** để gọi là `COMPLETED`. Nó mới là `RESULT_READY` hoặc “đã tính toán xong, chờ công bố”. Trạng thái thành công phải gắn với **sản phẩm đầu ra thực sự cần bàn giao**.

Ngược lại, với một hàm Java chỉ được giao trả `Map<String,Long>`, `COMPLETED` có thể là lúc Future trả map thành công. Hai bài toán dùng mốc hoàn thành khác nhau, nên metric cần ghi rõ phạm vi.

## 3. Chuyển trạng thái phải có người sở hữu và quy tắc

Không cho phép bất kỳ thread nào cũng có thể tùy tiện gọi `state = COMPLETED`. Mỗi chuyển trạng thái cần một **điều kiện**, **người hoặc thành phần thực hiện**, **thời điểm** và **dữ liệu chứng minh**.

| Chuyển trạng thái | Điều kiện gợi ý | Thành phần chịu trách nhiệm |
| --- | --- | --- |
| Nhận việc → `QUEUED` | Đã xác thực request, ghi nhận job và khóa định danh | Scheduler/API |
| `QUEUED → RUNNING` | Worker nhận ownership/lease hợp lệ | Scheduler/worker |
| `RUNNING → COMPLETED` | Tất cả bước bắt buộc và commit đầu ra đã thành công | Worker + tầng commit |
| `RUNNING → FAILED` | Lỗi không thể phục hồi theo chính sách của run | Worker/scheduler |
| `RUNNING → CANCEL_REQUESTED` | Yêu cầu hủy hợp lệ, run chưa terminal | API/scheduler |
| `CANCEL_REQUESTED → CANCELLED` | Không còn công việc ảnh hưởng đầu ra, đã dọn dẹp theo hợp đồng | Worker/scheduler |
| `QUEUED → CANCELLED` | Công việc được loại khỏi khả năng thực thi trước khi chạy | Scheduler |

Ba nguyên tắc vận hành:

1. **Terminal là trạng thái cuối cùng của cùng một run:** không đổi `FAILED` thành `COMPLETED` sau một retry mà không có mô hình attempt rõ ràng. Nếu chạy lại toàn bộ, tạo `attemptId` mới hoặc run mới theo chính sách.
2. **Chuyển trạng thái nguyên tử:** dùng khóa đồng bộ, Compare-And-Set hoặc giao dịch trên kho metadata để tránh vừa hủy vừa hoàn thành cùng lúc.
3. **Bất biến kết quả:** `COMPLETED` chỉ được đánh dấu khi đầu ra đạt hợp đồng; một exception xảy ra sau khi ghi một phần dữ liệu phải được đối soát, không âm thầm gán thành công.

Trên nhiều worker, dùng **version hoặc fencing token**: một worker giữ lease cũ không được phép ghi đè trạng thái mới hay commit kết quả của một attempt đã bị thay thế. Đồng hồ hệ thống có thể lệch giữa máy; các quyết định ownership nên dựa vào cơ chế lưu trữ/lease nhất quán, không chỉ so thời gian từ hai máy.

## 4. Phân biệt trạng thái, tiến độ, sức khỏe và kết quả

Bốn loại thông tin sau cần được quan sát riêng:

| Nhóm thông tin | Trả lời | Ví dụ |
| --- | --- | --- |
| **State/status** | Run đang ở giai đoạn nào, kết thúc bằng kết quả gì? | `RUNNING`, `FAILED` |
| **Progress** | Đã xử lý bao nhiêu đơn vị so với kế hoạch? | 8.500/10.000 bản ghi, 17/20 partition |
| **Health/liveness** | Worker còn sống và tạo tiến triển không? | Heartbeat, thời điểm tiến triển gần nhất, lag |
| **Outcome/artifact** | Đầu ra có hợp lệ và đã công bố chưa? | 6 báo cáo khu vực, checksum, commit ID |

Một worker có trạng thái `RUNNING` không nhất thiết **đang tiến triển**: nó có thể chờ I/O, deadlock hoặc chờ một partition bị kẹt. Heartbeat vẫn được gửi cũng không chứng minh việc xử lý tiến về phía trước.

Ví dụ:

```text
jobId: batch-2026-11-29
state: RUNNING
inputSeen: 8500
validRecords: 8420
rejectedRecords: 80
expectedRecords: 10000       (nếu nguồn có số lượng chắc chắn)
activePartitions: 2
lastProgressAt: 10:14:20Z
lastHeartbeatAt: 10:14:28Z
resultsCommitted: 0
```

**Không mặc định phần trăm tiến độ luôn biết trước.** Trong streaming, nguồn có thể vô hạn. Với batch đọc từ nhiều file, chỉ số số dòng dự kiến cũng có thể chưa biết hoặc thay đổi nếu nguồn không được đóng băng. Khi đó công bố số bản ghi đã xử lý, watermark/offset hoặc số partition đã chốt thay vì hiển thị “87%” thiếu căn cứ.

## 5. Ví dụ Java 11: theo dõi run trên ExecutorService

Ví dụ sau dùng **Java 11+ và JDK thuần** để minh họa:

- Một job được ghi nhận ở `QUEUED` rồi chuyển sang `RUNNING` khi worker bắt đầu.
- Chạy thành công tạo `COMPLETED` và kết quả tổng hợp doanh thu theo khu vực.
- Dòng CSV sai tạo `FAILED` với mã lỗi đã được giảm thông tin.
- Một job bị hủy **trước khi bắt đầu** chuyển sang `CANCELLED`.
- Yêu cầu hủy khi đang chạy chuyển qua `CANCEL_REQUESTED` và worker chỉ xác nhận `CANCELLED` sau khi thoát khỏi vòng xử lý.

Chương trình không có tác dụng phụ bên ngoài: “commit” trong ví dụ là gán kết quả vào đối tượng tracker dưới khóa đồng bộ, **không phải xác nhận ghi database hoặc Kafka**. Trong hệ thống thật, cần mở rộng mốc thành công đến bước công bố theo hợp đồng.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class PipelineStatusDemo {
    enum State {
        QUEUED, RUNNING, CANCEL_REQUESTED,
        COMPLETED, FAILED, CANCELLED
    }

    static boolean isTerminal(State s) {
        return s == State.COMPLETED
                || s == State.FAILED
                || s == State.CANCELLED;
    }

    static final class Snapshot {
        final String jobId;
        final State state;
        final long seen;
        final long accepted;
        final String failureCode;
        final Map<String, Long> result;

        Snapshot(String jobId, State state, long seen, long accepted,
                 String failureCode, Map<String, Long> result) {
            this.jobId = jobId;
            this.state = state;
            this.seen = seen;
            this.accepted = accepted;
            this.failureCode = failureCode;
            this.result = result;
        }

        @Override
        public String toString() {
            return "job=" + jobId + " state=" + state
                    + " seen=" + seen + " accepted=" + accepted
                    + " error=" + failureCode + " result=" + result;
        }
    }

    static final class TrackedJob implements Runnable {
        private final String jobId;
        private final List<String> rows;
        private final CountDownLatch terminated = new CountDownLatch(1);

        // Các trường dưới đây được bảo vệ bằng synchronized(this).
        private State state = State.QUEUED;
        private boolean cancelRequested;
        private Thread runner;
        private long seen;
        private long accepted;
        private String failureCode;
        private Map<String, Long> committed =
                Collections.emptyMap();

        TrackedJob(String jobId, List<String> rows) {
            this.jobId = jobId;
            this.rows = rows;
        }

        synchronized Snapshot snapshot() {
            return new Snapshot(jobId, state, seen, accepted,
                    failureCode, new TreeMap<>(committed));
        }

        synchronized boolean requestCancel() {
            if (isTerminal(state)) {
                return false; // Không hủy lại run đã terminal.
            }
            if (state == State.CANCEL_REQUESTED) {
                return true; // Yêu cầu đã được ghi nhận.
            }

            cancelRequested = true;
            if (state == State.QUEUED) {
                state = State.CANCELLED; // Chưa bắt đầu xử lý.
                terminated.countDown();
            } else {
                state = State.CANCEL_REQUESTED;
                if (runner != null) {
                    runner.interrupt(); // Chỉ là yêu cầu dừng.
                }
            }
            return true;
        }

        synchronized void markRejectedByExecutor() {
            if (state == State.QUEUED) {
                failureCode = "EXECUTOR_REJECTED";
                state = State.FAILED;
                terminated.countDown();
            }
        }

        private synchronized boolean shouldCancel() {
            return cancelRequested;
        }

        boolean awaitTerminal(long seconds) throws InterruptedException {
            return terminated.await(seconds, TimeUnit.SECONDS);
        }

        @Override
        public void run() {
            synchronized (this) {
                if (state != State.QUEUED) {
                    return; // Đã bị hủy hoặc bị từ chối trước khi chạy.
                }
                state = State.RUNNING;
                runner = Thread.currentThread();
            }

            try {
                Map<String, Long> totals = new TreeMap<>();
                for (String row : rows) {
                    if (shouldCancel()
                            || Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException("Job được yêu cầu hủy");
                    }

                    synchronized (this) {
                        seen++;
                    }
                    String[] fields = row.split(",", -1);
                    if (fields.length != 2
                            || fields[0].trim().isEmpty()) {
                        throw new IllegalArgumentException("Sai CSV");
                    }
                    String region = fields[0].trim()
                            .toUpperCase(Locale.ROOT);
                    long amount = Long.parseLong(fields[1].trim());
                    if (amount < 0) {
                        throw new IllegalArgumentException("Amount âm");
                    }
                    totals.merge(region, amount, Math::addExact);
                    synchronized (this) {
                        accepted++;
                    }
                }

                synchronized (this) {
                    if (cancelRequested) {
                        state = State.CANCELLED;
                    } else {
                        // Chỉ bàn giao kết quả khi toàn bộ dữ liệu hợp lệ.
                        committed = Collections.unmodifiableMap(
                                new TreeMap<>(totals));
                        state = State.COMPLETED;
                    }
                }
            } catch (InterruptedException ex) {
                synchronized (this) {
                    state = State.CANCELLED;
                }
                Thread.currentThread().interrupt();
            } catch (RuntimeException ex) {
                synchronized (this) {
                    if (cancelRequested) {
                        state = State.CANCELLED;
                    } else {
                        failureCode = "INVALID_DATA_OR_OVERFLOW";
                        state = State.FAILED;
                    }
                }
            } finally {
                synchronized (this) {
                    runner = null;
                }
                terminated.countDown();
            }
        }
    }

    static void schedule(ExecutorService executor, TrackedJob job) {
        try {
            executor.execute(job);
        } catch (RejectedExecutionException ex) {
            job.markRejectedByExecutor();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        TrackedJob ok = new TrackedJob("job-ok",
                Arrays.asList("HN,120", "HCM,80", "hn,30"));
        TrackedJob bad = new TrackedJob("job-bad",
                Arrays.asList("DN,40", "BROKEN"));
        TrackedJob stopped = new TrackedJob("job-cancelled",
                Arrays.asList("HN,999"));

        // Hủy trước khi worker có cơ hội chạy: kết quả có thể dự đoán.
        stopped.requestCancel();

        try {
            schedule(executor, ok);
            schedule(executor, bad);
            schedule(executor, stopped);

            if (!ok.awaitTerminal(5)
                    || !bad.awaitTerminal(5)
                    || !stopped.awaitTerminal(5)) {
                throw new IllegalStateException("Job chưa terminal");
            }
            System.out.println(ok.snapshot());
            System.out.println(bad.snapshot());
            System.out.println(stopped.snapshot());
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Các trạng thái cuối dự kiến (thứ tự xuất theo thứ tự gọi `println`):

```text
job=job-ok state=COMPLETED seen=3 accepted=3 error=null result={HCM=80, HN=150}
job=job-bad state=FAILED seen=2 accepted=1 error=INVALID_DATA_OR_OVERFLOW result={}
job=job-cancelled state=CANCELLED seen=0 accepted=0 error=null result={}
```

### Những chi tiết cần hiểu

1. Việc tạo `TrackedJob` chỉ đưa vào `QUEUED`. Worker chuyển sang `RUNNING` **trong `run()`**, không phải khi gọi `execute`.
2. `snapshot()` dùng cùng khóa với các lần cập nhật để tránh đọc trạng thái và bộ đếm nửa chừng. Bộ đếm `seen` biểu diễn các bản ghi worker đã bắt đầu xử lý; `accepted` là các bản ghi đã được chấp nhận.
3. Bước tổng hợp chỉ lưu trong biến cục bộ. Nếu gặp lỗi hoặc hủy, `committed` vẫn là map rỗng. Điều này giúp tránh **công bố kết quả một phần trong ví dụ**, không giải quyết giao dịch với sink bên ngoài.
4. `requestCancel()` trên job còn `QUEUED` chuyển trực tiếp sang `CANCELLED`. Runnable có thể vẫn còn trong hàng đợi executor nhưng khi được chạy sẽ thoát ngay, không xử lý bản ghi.
5. Khi `RUNNING`, yêu cầu hủy ghi nhận `CANCEL_REQUESTED` và gọi `interrupt()`. Worker kiểm tra cờ ở ranh giới mỗi bản ghi rồi xác nhận đã dừng. Một lời gọi I/O không hỗ trợ interrupt có thể không dừng nhanh; trong hệ thống thật còn cần timeout/cơ chế đóng client.
6. `markRejectedByExecutor()` đảm bảo việc không thể đưa vào executor không bị bỏ lại vô hạn ở `QUEUED`. Đối với hệ thống có retry tiếp nhận, trạng thái và lý do phải phản ánh chính sách thực tế.
7. Đây là **tracker trong RAM**, không sống qua restart. Khi tiến trình bị chấm dứt bất ngờ, có lỗi dạng `Error` nghiêm trọng hoặc tác vụ bị lấy khỏi queue bởi shutdown, trạng thái có thể không được cập nhật như mong đợi; cần kho trạng thái bền vững và cơ chế reconciliation ở môi trường sản xuất.

Ví dụ ưu tiên minh họa **chuyển trạng thái**; đồng bộ từng bản ghi có thể ảnh hưởng throughput. Trong dịch vụ thực, thường thu thập progress bằng counter thread-safe rồi snapshot theo nhịp, hoặc lưu mốc theo batch/partition để tránh khóa nóng.

## 6. Kết hợp với CompletableFuture: kết thúc Future chưa chắc kết thúc nghiệp vụ

`CompletableFuture` có các trạng thái hoàn thành cơ bản: hoàn thành thành công, hoàn thành ngoại lệ hoặc bị hủy. Ta có thể dùng `isDone()`, `isCompletedExceptionally()`, `isCancelled()` để **quan sát Future**, nhưng đây không phải mô hình đầy đủ của một **pipeline có nhiều công đoạn**.

```java
CompletableFuture<Map<String, Long>> future =
        CompletableFuture.supplyAsync(
                () -> loadAndAggregate(source),
                cpuExecutor
        );

future.whenComplete((result, error) -> {
    if (error == null) {
        // Hoàn thành phép tính, chưa chắc sink đã commit.
        recordStageOutcome("aggregate", "success");
    } else {
        recordStageOutcome("aggregate", "error");
    }
});
```

Các hàm `loadAndAggregate`, `recordStageOutcome`, biến `source` và `cpuExecutor` là thành phần giả định để minh họa API, không phải chương trình tự chạy. Nếu bước tiếp theo cần **ghi kết quả bất đồng bộ**, nên nối chúng thành một stage:

```java
CompletableFuture<CommitReceipt> completePipeline =
        loadFuture
                .thenApplyAsync(this::aggregate, cpuExecutor)
                .thenCompose(result -> sink.writeAsync(result));
```

Ở đây `loadFuture` và `sink` là các thành phần đã được khởi tạo trong ứng dụng; `sink.writeAsync(...)` phải trả Future chỉ hoàn tất khi đạt ranh giới **ghi/ack** đã định nghĩa. Khi đó thành công của `completePipeline` có ý nghĩa mạnh hơn thành công của riêng phép aggregate.

### Những điều không được suy ra từ Future

- `future.isDone() == true` chỉ có nghĩa Future đã hoàn thành dưới một hình thức nào đó, **không đồng nghĩa thành công**.
- `future.isCompletedExceptionally()` có thể đúng với trường hợp hủy; dùng thêm `isCancelled()` khi muốn phân loại.
- `join()` và `get()` có thể chặn thread gọi khi chưa có kết quả. Đặt chúng ở ranh giới điều phối phù hợp, không để worker CPU chờ I/O bất lợi.
- `orTimeout(...)` hoàn tất Future bằng lỗi khi quá hạn, nhưng **không bảo đảm tác vụ I/O nền đã dừng**.
- `CompletableFuture.cancel(true)` đánh dấu Future bị hủy theo hợp đồng Future; trong triển khai CompletableFuture, cờ `mayInterruptIfRunning` **không điều khiển interrupt của công việc đang chạy**. Không lấy việc Future báo cancelled làm bằng chứng chắc chắn rằng thao tác nguồn/đích đã ngừng.

Vì vậy, nếu ứng dụng cần hiển thị rõ `CANCEL_REQUESTED` và `CANCELLED`, hãy có mô hình điều phối/hủy hợp tác riêng; không chỉ copy các cờ của `CompletableFuture` sang dashboard.

## 7. Hủy, timeout và kết thúc một phần

### Hủy là một quy trình, không chỉ là một lời gọi

Một yêu cầu hủy an toàn có thể đi qua các bước:

1. Xác thực quyền hủy, kiểm tra run chưa terminal; ghi yêu cầu với `requestId`.
2. Chuyển `RUNNING → CANCEL_REQUESTED` theo phép cập nhật nguyên tử.
3. Ngừng lấy thêm đầu vào hoặc phân phát partition; báo worker hủy qua cờ, interrupt, cancellation token hoặc API tương ứng.
4. Đợi worker hoàn tất các điểm an toàn, giải phóng nguồn I/O, khép các giao dịch đang mở.
5. Quyết định xử lý **đầu ra đã commit**: giữ, đánh dấu partial, hoặc thực hiện rollback/compensating action theo hợp đồng.
6. Xác nhận `CANCELLED` khi các điều kiện dừng được đáp ứng; nếu không thể xác nhận, tiếp tục cảnh báo hoặc chuyển trạng thái khác theo chính sách.

**Một kết quả đã được database commit có thể không thể “hủy” bằng cách interrupt Java thread.** Nếu job tạo báo cáo một phần trước yêu cầu hủy, cần ghi rõ kết quả nào đã tồn tại và cơ chế dọn dẹp nào đã chạy. Không âm thầm ghi `CANCELLED` rồi coi dữ liệu đã tự trở về ban đầu.

### Timeout không đồng nghĩa hủy thành công

| Tình huống | Sự thật quan sát được | Trạng thái/metric nên thể hiện |
| --- | --- | --- |
| `Future.get(5, SECONDS)` hết thời gian chờ | Thread gọi không đợi tiếp; công việc nền có thể vẫn chạy | Timeout của **lời chờ**, không tự đánh dấu job cancelled |
| HTTP client timeout | Một request lỗi/quá hạn; server ngoài có thể đã thực hiện tác dụng phụ | Lỗi/timeout ở stage I/O, cần đối soát trạng thái đích |
| `orTimeout` của CompletableFuture | Future hoàn thành ngoại lệ | Không khẳng định underlying task bị ngắt |
| Người dùng gửi cancel | Đã có yêu cầu hủy | `CANCEL_REQUESTED` cho tới khi xác minh kết quả |
| Worker dừng thật, output được xử lý đúng hợp đồng | Đã hoàn tất quy trình hủy | `CANCELLED` |

Muốn hiển thị trạng thái `TIMED_OUT` như một terminal riêng cũng được, nhưng phải định nghĩa rõ: đã chỉ **vượt deadline** hay đã **dừng sạch**? Nếu không, dùng `FAILED` với `failureCode=DEADLINE_EXCEEDED` và tách tiến trình dừng/hủy khi phù hợp.

## 8. Retry: phân biệt một job với các attempt

Retry thường làm sai số liệu nếu chỉ theo dõi một trạng thái duy nhất.

Ví dụ:

```text
jobId = revenue-day-2026-11-29
attempt-1: RUNNING -> FAILED       (DB timeout)
attempt-2: QUEUED -> RUNNING -> COMPLETED
job cuối cùng: COMPLETED          (theo chính sách retry của workflow)
```

Không nên đổi record của `attempt-1` từ `FAILED` thành `COMPLETED`: việc đó xóa mất lịch sử lỗi và khiến biểu đồ failure rate bị thấp hơn thực tế.

Một mô hình dữ liệu:

| Đối tượng | Khóa | Trạng thái, ý nghĩa |
| --- | --- | --- |
| **Logical job** | `jobId` | Mục tiêu nghiệp vụ; có thể retry bằng nhiều attempt |
| **Run** | `runId` | Một phiên chạy được điều phối; quy ước có thể tách hoặc gộp với job |
| **Attempt** | `(runId, attemptNo)` | Một lần thực thi thực tế, có thời gian, worker, lỗi và trạng thái riêng |
| **Stage/partition attempt** | `(runId, stageId, partitionId, attemptNo)` | Từng phần công việc trong hệ thống phân tán |

Với mô hình retry, hãy chọn chính sách tổng thể:

- Khi một attempt lỗi nhưng còn được phép retry, logical job có thể là `RETRY_WAIT` hoặc `RUNNING` theo thiết kế, **không nhất thiết `FAILED`**.
- Khi hết retry và không còn khả năng đạt hợp đồng, logical job mới `FAILED`.
- Nếu một attempt đã ghi một phần đầu ra, retry phải dùng giao dịch, upsert, khóa idempotency hoặc đối soát để tránh cộng trùng.
- Nếu job đã thành công, request retry cần thành một **run mới có danh tính rõ ràng** khi có chủ đích tính lại, không âm thầm sửa lịch sử của run cũ.

## 9. Metric cho trạng thái: gauge, counter, histogram

Một hệ thống quan sát tốt thường dùng kết hợp:

| Loại metric | Ví dụ | Mục đích |
| --- | --- | --- |
| **Gauge** | `jobs_in_state{state="RUNNING"}` | Số job đang có ở mỗi trạng thái |
| **Counter** | `job_transitions_total{to="COMPLETED"}` | Số chuyển trạng thái đã xác nhận theo thời gian |
| **Counter** | `job_attempts_total{outcome="FAILED"}` | Theo dõi số attempt thất bại, kể cả có retry |
| **Counter** | `records_handled_total` | Số bản ghi đã được xử lý theo hợp đồng |
| **Counter** | `records_rejected_total{reason="INVALID_SCHEMA"}` | Số bản ghi lỗi theo loại đã phân nhóm |
| **Histogram** | `job_duration_seconds` | Thời lượng mỗi run, từ đó tính phân vị |
| **Histogram** | `stage_duration_seconds{stage="join"}` | Thời gian từng giai đoạn |
| **Gauge** | `last_progress_age_seconds` | Khoảng thời gian từ lần tạo tiến triển gần nhất |
| **Gauge** | `queue_depth`, `consumer_lag` | Phát hiện công việc tồn đọng |

Tên trên là **gợi ý thiết kế**, không phải metric được JDK tự cung cấp. Định nghĩa cách tăng/giảm chính xác, nhãn trạng thái và mức tổng hợp theo service.

### Bất biến kiểm tra số liệu trạng thái

Nếu mỗi job có đúng một trạng thái trong một snapshot nhất quán:

\[
\text{all jobs} =
\text{QUEUED} + \text{RUNNING} +
\text{CANCEL\_REQUESTED} +
\text{COMPLETED} + \text{FAILED} + \text{CANCELLED}
\]

Nếu lấy số lượng ở nhiều database shard hoặc các bản chụp khác thời điểm, có thể thấy chênh lệch tạm thời; khi đó không dùng công thức trên như bảo đảm tức thời nếu chưa có snapshot nhất quán.

Một run ở trạng thái terminal chỉ được tính một lần:

\[
\text{terminal runs} =
\text{completed runs} +
\text{failed runs} +
\text{cancelled runs}
\]

**Không cộng lẫn số attempt với số logical job**. Một job retry 3 lần có thể có 2 attempt thất bại và 1 attempt thành công, nhưng cuối cùng chỉ có **một job thành công**.

### Cẩn trọng với counter khi restart và retry

- Counter trong bộ nhớ có thể reset khi process restart; dashboard phải xử lý reset hợp lệ khi tính `rate`.
- Nếu gửi sự kiện trạng thái lặp do retry, counter tiêu thụ sự kiện có thể tăng hai lần nếu không deduplicate theo `transitionId` hoặc khóa trạng thái.
- Gauge trạng thái dựa trên sự kiện `+1/-1` có thể lệch nếu mất một sự kiện; định kỳ đối soát với kho job bền vững.
- Không đưa `jobId`, `orderId` hoặc email làm **label cho từng series metric**, vì cardinality lớn và có thể lộ dữ liệu. Dùng log/tracing có quyền truy cập phù hợp khi cần tra cứu từng run.

## 10. Log có cấu trúc, tracing và audit trail

Metric cho biết **bao nhiêu** job thất bại; log và trace giúp trả lời **job nào, ở đâu, vì sao**.

Một sự kiện chuyển trạng thái nên có trường:

```json
{
  "eventType": "pipeline.state_changed",
  "runId": "batch-2026-11-29-03",
  "attemptId": "attempt-2",
  "transitionId": "transition-000184",
  "previousState": "RUNNING",
  "newState": "FAILED",
  "stage": "aggregate-by-region",
  "timestamp": "2026-11-29T10:05:00Z",
  "failureCode": "INVALID_INPUT",
  "inputRecordsSeen": 470,
  "inputRecordsAccepted": 469,
  "outputCommitId": null,
  "traceId": "trace-reference-example"
}
```

Đây là dữ liệu **minh họa**, không phải một sự kiện thực. `runId` và `traceId` phải được quản lý theo hợp đồng bảo mật và khả năng liên kết; không chép nguyên payload, token truy cập, email, địa chỉ hoặc dữ liệu khách hàng nhạy cảm vào log.

Các thực hành hữu ích:

1. Mỗi chuyển trạng thái có **timestamp**, `from/to`, `runId`, `attemptId`, `stage` và **mã lỗi chuẩn hóa**; lưu thông báo lỗi kỹ thuật ở nơi có quyền phù hợp.
2. Trace thể hiện các span `read-source`, `normalize`, `filter`, `join`, `aggregate`, `publish`, với mốc thành công/thất bại của từng giai đoạn.
3. Dùng correlation ID để theo dấu job qua API, scheduler, worker và sink; không giả định tất cả công đoạn nằm trong cùng thread hoặc JVM.
4. Đặt chính sách retention, quyền đọc log, bảo vệ PII và số lượng nhãn/thuộc tính. Một alert gửi tới nhóm vận hành không nên chứa toàn bộ dữ liệu bị lỗi.
5. Nếu hệ thống cần audit chặt, lưu lịch sử chuyển trạng thái theo dạng append-only hoặc kho có kiểm soát phiên bản; cập nhật bản ghi trạng thái hiện tại không thể thay thế hoàn toàn audit trail.

**Lưu ý:** một trace kết thúc “thành công” ở phép tổng hợp chưa đủ chứng minh sink đã commit. Muốn theo dõi end-to-end, phải nối tiếp span công bố và xác định ranh giới ghi nhận thành công.

## 11. Batch, streaming và phân tán quan sát trạng thái khác nhau

### Batch hữu hạn

Batch có điểm kết thúc tương đối rõ, ví dụ xử lý 100 file CSV. Ta có thể đo:

- Tổng số file đã nhận, đang chạy, hoàn thành, lỗi hoặc bị hủy.
- Số bản ghi nguồn, số hợp lệ/bị loại, số sau join và tổng kết quả nhóm.
- Thời gian từng giai đoạn và thời gian end-to-end.
- Số partition/file đã commit kết quả; file bị lỗi cần retry hoặc cách ly.

Tuy nhiên, “đã xử lý 100/100 file” **không đồng nghĩa `COMPLETED`** nếu kết quả chưa được công bố. Có thể thêm trạng thái `COMMITTING` hay `VERIFYING` nếu công việc còn bước xác minh đầu ra.

### Streaming liên tục

Một ứng dụng streaming **có thể chạy vô hạn** và giữ `RUNNING` nhiều tháng. Không nên đánh giá nó “chưa thành công” vì chưa đạt `COMPLETED`. Hãy theo dõi:

- **Sức khỏe của ứng dụng**: liveness, restart count, task failures, last checkpoint.
- **Tiến trình dữ liệu**: consumer lag, offset/watermark, số sự kiện theo thời gian, thời điểm cuối tạo tiến triển.
- **Trạng thái cửa sổ**: còn mở, đang giữ sự kiện trễ, đã chốt, đã công bố hay được điều chỉnh.
- **Tình trạng đầu ra**: số cập nhật trung gian và số kết quả cuối được sink xác nhận.
- **Tài nguyên**: state size, queue depth, backpressure, memory, I/O.

Một yêu cầu `CANCEL_REQUESTED` cho streaming job cần làm rõ là **dừng nhận sự kiện nhưng lưu checkpoint** hay **xóa toàn bộ trạng thái**. Hai hành động này khác nhau về khả năng phục hồi và phải có quyền/phê duyệt tương ứng.

### Xử lý phân tán

Driver/scheduler có thể giữ trạng thái **logical job**, còn mỗi executor giữ trạng thái **task/partition attempt**. Một task lỗi và retry **không nhất thiết khiến job tổng thể thất bại**. Có thể quan sát:

- Số task/partition `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED` trong từng stage.
- Số lần retry, partition nóng, thời gian shuffle, task bị treo và xử lý chậm.
- Tiến độ theo **partition đã commit duy nhất**, không cộng số bản ghi của mọi attempt bị retry.
- Lease, fencing token, worker heartbeat và dữ liệu checkpoint để phục hồi.

Nếu job có 10 partition và một partition chạy lại 3 lần, không được ghi “12/10 partition hoàn thành” bằng cách cộng số attempt. Hãy đo **10 partition logic** riêng với số attempt, và chỉ tăng số partition hoàn thành khi có kết quả hợp lệ đã được chấp nhận cho partition đó.

## 12. Phát hiện job kẹt, worker chết và trạng thái mồ côi

Vấn đề vận hành phổ biến: kho trạng thái ghi `RUNNING` nhưng worker đã chết trước khi kịp ghi `FAILED`. Mô hình trong RAM ở mục 5 không thể tự giải quyết trường hợp này.

Một bộ điều phối có thể lưu:

```text
runId
state
attemptNo
ownerWorkerId
leaseVersion
leaseExpiresAt
lastHeartbeatAt
lastProgressAt
recordsHandled
lastCommittedOffsetOrBatch
outputCommitId
failureCode
updatedAt
```

Quy trình reconciliation theo chu kỳ:

1. Tìm job `RUNNING` hoặc `CANCEL_REQUESTED` có lease hết hạn hoặc không có tiến triển vượt ngưỡng.
2. Kiểm tra trạng thái worker, nguồn và sink nếu có thể; phân biệt I/O chậm hợp lệ với worker chết.
3. Dùng cập nhật có điều kiện theo `runId + attemptNo + leaseVersion` để giành quyền điều phối và ngăn worker cũ ghi đè.
4. Theo chính sách, tạo **attempt mới**, đánh dấu thất bại hoặc giữ trạng thái **đang xác minh**, chứ không tự động kết luận mọi job im lặng đều đã chết.
5. Đối soát output/checkpoint trước retry để tránh ghi trùng hoặc mất dữ liệu.
6. Ghi audit sự kiện quyết định và phát cảnh báo nếu không thể làm rõ trạng thái.

**Heartbeat không phải progress.** Worker có thể gửi heartbeat đều đặn nhưng bị kẹt tại một lock. Vì vậy cần giám sát cả `lastHeartbeatAt`, `lastProgressAt`, tuổi job, queue wait time và khoảng thời gian chờ ack của I/O.

### Alert nên hành động được

| Điều kiện quan sát | Nguyên nhân có thể | Hành động ban đầu |
| --- | --- | --- |
| Job `QUEUED` quá lâu | Executor/queue đầy, scheduler không phân phối | Kiểm tra queue depth, rejection, workers |
| `RUNNING` nhưng progress không đổi | I/O blocking, deadlock, hot partition, dữ liệu lệch | Xem trace, thread dump/metrics phù hợp, kiểm tra lease |
| Tỷ lệ `FAILED` tăng | Dữ liệu lỗi, DB/API outage, schema drift | Phân nhóm `failureCode` và stage |
| `CANCEL_REQUESTED` kéo dài | Worker không hợp tác, I/O chưa hết timeout | Kiểm tra cancellation hook, thời hạn và cleanup |
| `COMPLETED` nhưng output không nhìn thấy | Mốc hoàn thành định nghĩa sai hoặc sink/index trễ | Kiểm tra commit receipt, sink visibility |
| Attempts tăng nhanh nhưng job không terminal | Retry loop, rate limit, thiếu backoff | Giới hạn retry, backpressure, dead-letter |
| State gauge không khớp job registry | Sự kiện trạng thái mất/trùng, snapshot lệch | Reconcile và đối chiếu transition IDs |

Ngưỡng cảnh báo phải gắn với SLA và thời gian xử lý kỳ vọng của loại job. Một batch tổng hợp nhiều terabyte có thể chạy lâu hợp lệ, trong khi job báo cáo 5 phút đứng im 20 phút là bất thường.

## 13. Kiểm thử chuyển trạng thái và kiểm chứng đúng đắn

### 13.1. Ma trận tình huống

| Trường hợp | Trạng thái kỳ vọng | Điều cần kiểm tra |
| --- | --- | --- |
| Job hợp lệ, sink commit thành công | `COMPLETED` | Kết quả đúng, commit ID có thật nếu hợp đồng yêu cầu |
| Dữ liệu sai định dạng, không thể tiếp tục | `FAILED` | Mã lỗi, số đã xử lý, không công bố kết quả không hợp lệ |
| Hủy khi còn chờ | `CANCELLED` | Không xử lý dữ liệu; không báo thành công |
| Hủy khi đang chạy | `CANCEL_REQUESTED → CANCELLED` nếu dừng được | Worker kiểm tra cờ, cleanup, xác minh output một phần |
| Hủy sau thành công | Giữ `COMPLETED` | API từ chối/không thay đổi terminal |
| Worker gặp I/O timeout | Theo chính sách retry/failed | Không đánh đồng timeout chờ với cancellation |
| Executor từ chối nộp việc | `FAILED` hoặc `RETRY_WAIT` theo hợp đồng | Không để job kẹt `QUEUED` |
| Attempt 1 thất bại, attempt 2 thành công | Logical job thành công, attempt 1 vẫn failed | Không xóa lịch sử retry |
| Worker chết giữa ghi kết quả | Đang xác minh rồi retry/fail theo chính sách | Idempotency, checkpoint, không báo thành công giả |
| Nhiều yêu cầu cancel đồng thời | Chỉ một kết quả terminal | Chuyển trạng thái nguyên tử và idempotent |

### 13.2. Bất biến kiểm thử

Đối với một run:

1. **Không nhảy sai:** một lần chạy không thể có cả `COMPLETED` và `FAILED` là trạng thái cuối.
2. **Terminal ổn định:** khi đã terminal, yêu cầu hủy hoặc callback đến muộn không làm đổi kết quả của run cũ.
3. **Không đếm đôi:** `createdRuns = activeRuns + terminalRuns` tại snapshot nhất quán; số terminal theo kết quả không cộng trùng.
4. **Progress không tự đảo ngược:** số bản ghi đã chấp nhận có thể tăng theo attempt; khi retry phải có quy tắc reset hoặc dùng attempt mới, không gộp sai các bộ đếm.
5. **Kết quả nghiệp vụ đúng:** khi `COMPLETED`, tổng tiền nhóm bằng tổng những bản ghi hợp lệ đã được chốt, theo giả thiết không trùng và không tràn số.
6. **Hủy có thể quan sát:** nếu `requestCancel` trả kết quả đã nhận, hệ thống không được bỏ qua mà không có phản hồi trạng thái/dấu vết phù hợp.
7. **Mốc thành công đúng:** khi yêu cầu output bền vững, trạng thái `COMPLETED` phải gắn với kết quả commit, không chỉ với lời gọi gửi.

Để kiểm thử race giữa **cancel** và **complete**, dùng `CountDownLatch` hoặc cơ chế điều khiển lịch thực thi trong test để giữ worker tại điểm xác định, gửi cancel từ thread khác rồi cho tiếp tục. Không dựa vào `Thread.sleep(100)` như cách duy nhất tạo race: bài test dễ không ổn định giữa máy chạy nhanh/chậm.

### 13.3. Fault injection và test phục hồi

- Ngắt worker giữa bước đọc và phép `groupingBy`: run không được công bố hoàn thành với dữ liệu thiếu.
- Cho sink trả timeout sau khi đã ghi: đối soát lại thay vì retry mù và ghi hai lần.
- Cho một partition thất bại rồi chạy lại: số partition hoàn thành logic không vượt tổng partition.
- Làm checkpoint chậm hoặc nguồn bị trễ: không coi job streaming thất bại chỉ vì tiến độ đợi watermark theo chính sách.
- Gửi nhiều lệnh hủy cùng lúc: chỉ có một terminal outcome.
- Khởi động lại scheduler sau khi kho metadata ghi `RUNNING`: reconciliation phải phát hiện attempt không còn owner và xử lý theo lease.

Theo STEP 4, các ví dụ và kế hoạch kiểm thử ở đây phục vụ tài liệu học tập; bước QA chuyên môn/tích hợp sẽ được thực hiện ở giai đoạn đánh giá tương ứng.

## 14. Checklist trước khi vận hành pipeline

1. **Có mô hình trạng thái hữu hạn:** `QUEUED`, `RUNNING`, yêu cầu hủy, ba kết quả terminal và quy tắc chuyển trạng thái.
2. **Mốc `COMPLETED` rõ:** hoàn thành phép tính, đã ghi đầu ra hay đã commit và kiểm chứng? Chọn một hợp đồng.
3. **Không đánh đồng progress với status:** theo dõi bản ghi/partition/cửa sổ đã hoàn tất và heartbeat riêng.
4. **Có quyền sở hữu và chuyển trạng thái nguyên tử:** tránh race giữa worker, scheduler, hủy và retry.
5. **Có timeout/hủy hợp tác:** phân biệt yêu cầu hủy, Future cancelled, dừng worker và dọn dẹp tác dụng phụ.
6. **Tách job/run/attempt/stage:** giữ lịch sử lỗi, retry và partition attempt để metrics chính xác.
7. **Có metric, log, trace, audit:** trạng thái theo số lượng, thời gian, mã lỗi, lag, queue, checkpoint và commit receipt.
8. **Có reconciliation:** xử lý job `RUNNING` mồ côi khi worker hoặc scheduler chết; không tin cờ trong RAM là bền vững.
9. **Đối soát đầu ra:** kiểm tra `count`, tổng tiền, số rejected, output đã commit và idempotency khi retry.
10. **Thử tình huống lỗi:** executor rejection, data error, slow I/O, timeout, cancel chạy dở, restart, partial commit và nhiệm vụ phân tán chậm.

**Ghi nhớ:** một trạng thái `RUNNING` chưa chứng minh pipeline có tiến triển; `COMPLETED` chỉ có ý nghĩa khi đáp ứng đúng **ranh giới thành công**; `FAILED` cần giữ được nguyên nhân; và `CANCEL_REQUESTED` **không phải** `CANCELLED`. Theo dõi trạng thái, tiến độ, lỗi, yêu cầu hủy và kết quả công bố như những khía cạnh riêng là điều kiện để vận hành pipeline DATA_PROCESSING một cách có thể kiểm chứng.
