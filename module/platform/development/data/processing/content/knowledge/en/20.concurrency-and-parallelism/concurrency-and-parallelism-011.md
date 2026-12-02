# Hủy tác vụ và thu hồi tài nguyên khi một nhánh lỗi

> **Chương:** Đồng thời và song song  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Thiết kế pipeline có nhiều nhánh đồng thời để khi một nhánh lỗi, hệ thống quyết định đúng phạm vi thất bại, yêu cầu các nhánh liên quan dừng có kiểm soát, giải phóng tài nguyên, không công bố kết quả thiếu và có thể phục hồi từ ranh giới dữ liệu đã commit.

Trong DATA_PROCESSING, một lô giao dịch có thể được chia theo ngày, productId hoặc shard rồi xử lý song song bằng Java Collections, Stream API và nhiều worker. Sau khi các nhánh hoàn thành, pipeline ghép kết quả, group và aggregate để công bố báo cáo. Nhưng điều gì xảy ra nếu **nhánh C phát hiện một dòng số tiền không hợp lệ** trong khi nhánh A và B vẫn đang tính?

Một cách xử lý sai là bắt exception ở C, cho A và B chạy tiếp rồi công bố tổng của hai nhánh như thể toàn bộ lô đã thành công. Cách xử lý sai khác là bỏ qua exception, không hủy các tác vụ đã chạy, khiến thread, kết nối, cursor hoặc memory buffer tiếp tục tồn tại sau khi coordinator trả lỗi.

Bài toán có hai vế độc lập nhưng phải phối hợp:

1. **Hủy công việc đúng phạm vi:** Những tác vụ nào phải dừng, những tác vụ nào vẫn có thể tiếp tục và ở thời điểm nào được coi là hoàn thành?
2. **Thu hồi tài nguyên và giữ nhất quán:** Ai có trách nhiệm đóng kết nối, file, stream, transaction, lock, buffer; kết quả đã ghi phải được xử lý thế nào khi hủy?

Một lời gọi cancel() không thay thế được rollback, checkpoint, idempotency, hay bằng chứng worker đã thực sự dừng.

## 1. Đồng thời, song song và các nhánh phụ thuộc nhau

**Concurrency** cho phép nhiều công việc cùng tiến triển theo cách xen kẽ. **Parallelism** cho phép nhiều công việc thực thi thực sự cùng lúc trên nhiều lõi hoặc worker. Trong cả hai trường hợp, một sự cố phải được lan truyền đúng tới những công việc có quan hệ phụ thuộc.

Ví dụ:

~~~mermaid
flowchart TD
    S["Input snapshot S42"] --> A["Shard A: normalize/filter"]
    S --> B["Shard B: normalize/filter"]
    S --> C["Shard C: normalize/filter"]
    A --> J["Join outcomes / aggregate"]
    B --> J
    C --> J
    J --> V["Validate counts and sums"]
    V --> P["Publish revision R7"]
    C --> X["Failure on invalid amount"]
    X --> K["Cancel siblings / release resources"]
    K --> Q["Record failure or quarantine"]
~~~

Với một báo cáo cần đầy đủ cả ba shard, A, B và C là **ba thành phần của một đơn vị hoàn tất**. Nếu C không thể tạo kết quả hợp lệ, coordinator không được coi A+B là báo cáo cuối.

Tuy nhiên, không phải mọi nhánh trong hệ thống đều có cùng mức phụ thuộc. Một nhánh metrics bổ sung thất bại có thể không cần hủy nhánh thanh toán chính, miễn hợp đồng cho phép bỏ nhánh đó. Vì thế bước đầu tiên không phải gọi cancel toàn bộ; trước hết phải **định nghĩa failure domain**.

### Bốn trạng thái cần tách riêng

| Thuật ngữ | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| Task failed | Một tác vụ không hoàn thành công việc dự kiến | Mọi sibling đã dừng |
| Cancellation requested | Coordinator đã yêu cầu dừng | Tác vụ đã kết thúc |
| Resource released | Tài nguyên không còn bị giữ | Side effect ngoài hệ đã rollback |
| Batch/revision failed | Đơn vị nghiệp vụ chưa đạt điều kiện công bố | Mọi kết quả staging đã tự động bị xóa |

Một Future báo isCancelled không chứng minh tác vụ đang chạy đã kịp giải phóng file hoặc ngừng gọi API. Phải có quy trình **yêu cầu hủy → tác vụ hợp tác dừng → đóng tài nguyên → quan sát hoàn tất → quyết định publish/retry**.

## 2. Chọn chính sách lỗi cho từng dạng pipeline

| Chính sách | Khi phù hợp | Điều kiện không được bỏ qua |
| --- | --- | --- |
| **Fail-fast toàn bộ lô** | Báo cáo yêu cầu đủ mọi shard | Không publish partial; cancel siblings và giữ nguồn để retry |
| **Fail-isolated theo shard** | Mỗi partition có output độc lập | Shard lỗi không được đánh dấu thành công; upstream/downstream biết phần thiếu |
| **Partial result có nhãn** | Dashboard chấp nhận số tạm | Ghi rõ coverage, missing shard, revision/provisional |
| **Quarantine từng bản ghi** | Contract cho phép bỏ dòng sai, có quyết định bền vững | Không nhầm lỗi parse với lỗi hạ tầng; đối soát đủ raw |
| **Retry có giới hạn** | Timeout mạng, lỗi DB tạm thời | Backoff, deadline, idempotency, tránh retry storm |
| **Fallback/degraded mode** | Một enrichment phụ không bắt buộc | Output phải ghi trạng thái thiếu enrichment, không bịa giá trị đúng |
| **Compensation/saga** | Nhiều side effects đã commit ở hệ khác nhau | Có operationId và thao tác bù theo nghiệp vụ, không gọi cancel thay rollback |

Trong ví dụ chính, ta chọn **fail-fast và all-or-nothing ở mức publish**: chỉ khi cả A, B, C thành công, tổng và số dòng mới được hợp nhất và công bố. Một tác vụ lỗi sẽ làm coordinator yêu cầu dừng những tác vụ còn lại.

**All-or-nothing ở mức publish** không có nghĩa một transaction đã bao trùm tất cả worker. Có thể đã có output staging của A và B; chúng chỉ không được chuyển thành bản đang phục vụ nếu validation toàn lô thất bại.

### Định nghĩa rõ các nhánh tùy chọn

Giả sử nhánh gửi email báo cáo thất bại nhưng tính và ghi doanh thu vẫn thành công. Có thể không cần hủy tính toán nếu email là tác vụ **downstream retryable** và kết quả đã được lưu cùng một outbox. Trái lại, nếu nhánh kiểm tra tính hợp lệ khoản tiền phát hiện conflict, mọi kết quả được tổng hợp từ số tiền ấy phải bị chặn công bố.

Không có chính sách hủy hợp lệ nào được suy ra chỉ từ tên class hoặc việc dùng CompletableFuture. Chính **hợp đồng kết quả** quyết định điều gì là lỗi fatal, recoverable hay optional.

## 3. Sự kiện lỗi phải dẫn tới một chu trình đóng có điểm kết thúc

Một chu trình lỗi tối thiểu có thể được biểu diễn:

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING: Start worker group
    RUNNING --> AGGREGATING: All required branches succeeded
    AGGREGATING --> VALIDATED: Reconcile output
    VALIDATED --> PUBLISHED: Atomic publish
    RUNNING --> CANCELLING: Required branch fails / deadline
    AGGREGATING --> CANCELLING: Validation fails
    CANCELLING --> DRAINING: Signal siblings to stop
    DRAINING --> CLEANED: Tasks terminated / resources closed
    DRAINING --> ESCALATED: Stop deadline exceeded
    CLEANED --> FAILED: Record failure / retry plan
    ESCALATED --> FAILED: Isolate or fence remaining tasks
~~~

**CANCELLING** là một trạng thái quá độ, không phải kết quả cuối cùng. Nếu một nhánh bị kẹt trong I/O không phản hồi interruption, hệ thống phải có deadline cho shutdown và biện pháp cách ly/fencing ở tầng hệ thống.

### Những điều coordinator phải quản lý

- **Nhóm tác vụ:** Tác vụ thuộc input snapshot, batchId, chunkId và output revision nào?
- **Điều kiện thành công:** Có cần cả ba shard và đầy đủ các side outputs hay không?
- **Nguyên nhân đầu tiên:** Nhánh nào thất bại, do dữ liệu hay hạ tầng?
- **Các lỗi thứ cấp:** Sibling bị interrupt, close() lỗi hoặc sink timeout; cần giữ dấu vết không che nguyên nhân chính.
- **Danh sách tài nguyên:** Executor, connection, transaction, file reader, stream, queue, memory buffer và state store.
- **Ranh giới tiến độ:** Offset/chunk nào đã commit an toàn trước lỗi?
- **Trạng thái đầu ra:** Staging nào được phép reuse, phải discard, hoặc cần replay?
- **Deadline hủy:** Có cho phép worker cũ ghi tiếp sau khi coordinator đã tuyên bố thất bại không?

Khi kết thúc, log cần nêu một outcome rõ: SUCCESS, FAILED, CANCELLED hoặc PARTIAL theo đúng policy. Tránh vừa trả FAILED cho caller vừa cho worker cũ tiếp tục publish sau vài giây.

## 4. Cancellation là hợp tác, không phải cưỡng bức mọi thao tác

Trong Java, **Thread.interrupt()** là một yêu cầu hợp tác dừng. Nó không cưỡng bức một thread phải chết ngay lập tức. Tác vụ cần thường xuyên kiểm tra cờ gián đoạn hoặc thực hiện những lời gọi blocking có thể bị ngắt.

Ví dụ điểm kiểm tra:

~~~java
static void checkCancellation() throws InterruptedException {
    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Cancellation requested");
    }
}

static void processRows(List<String> rows)
        throws InterruptedException {
    for (String row : rows) {
        checkCancellation();
        // Validate and transform one row.
        // Do not hold a lock during an unbounded external call.
    }
}
~~~

Việc kiểm tra thường xuyên giúp giới hạn **cancellation latency**. Tần suất kiểm tra phù hợp với số dòng, chi phí xử lý và SLA dừng; tránh kiểm tra duy nhất một lần lúc task bắt đầu.

### Phân biệt interrupt flag với InterruptedException

- **isInterrupted():** Kiểm tra cờ interrupt của thread hiện tại, không xóa cờ.
- **Thread.interrupted():** Kiểm tra **và xóa** cờ interrupt của thread hiện tại.
- **InterruptedException:** Một số thao tác blocking có thể ném exception này và xóa trạng thái interrupt khi ném.
- **Future.cancel(true):** Đánh dấu future bị hủy và **có thể** interrupt thread đang thực thi nếu executor triển khai hỗ trợ; tác vụ vẫn phải hợp tác.

Nếu một tầng xử lý bắt InterruptedException nhưng không thể kết thúc ngay, thông thường cần **khôi phục interrupt flag** rồi trả điều khiển cho tầng gọi có trách nhiệm quản lý vòng đời:

~~~java
try {
    Thread.sleep(100);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
        "Task interrupted, stopping safely", ex
    );
}
~~~

Ví dụ này phù hợp khi API ở tầng hiện tại không khai báo throws InterruptedException. Nếu API cho phép, ưu tiên truyền InterruptedException lên caller sau khi cleanup. Không bắt Exception rồi tiếp tục vòng lặp như thể sự kiện chưa bị hủy.

**Lưu ý:** Một số thao tác blocking I/O hoặc thư viện bên thứ ba không dừng kịp theo interruption. Cần cấu hình connect/read/request timeout, đóng nguồn I/O khi hợp lệ, hoặc dùng API có cancellation thật sự. Không xây SLA dừng trên giả định mọi lời gọi mạng đều interruptible.

## 5. Resource ownership và thứ tự cleanup

Mọi tài nguyên cần có **chủ sở hữu rõ ràng**. Tác vụ tạo một cursor riêng phải đóng cursor đó trong finally hoặc try-with-resources. Coordinator tạo executor phải chịu trách nhiệm shutdown và đợi dừng. Một sink transaction có thể do coordinator/transaction manager sở hữu; worker không nên tự commit kết quả toàn lô khi chưa được chấp thuận.

| Tài nguyên | Ai nên sở hữu? | Dọn khi lỗi thế nào? |
| --- | --- | --- |
| File reader/InputStream | Task/chunk đã mở | try-with-resources, đóng dù parse lỗi |
| JDBC Connection/Statement/ResultSet | Task hoặc transaction scope | Đóng theo thứ tự; rollback nếu còn transaction chưa commit |
| HTTP response/body | Task gọi API | Đóng response; timeout request |
| Semaphore permit | Bên đã acquire thành công | Release đúng một lần trong finally |
| Lock | Thread đã lock | unlock trong finally, không unlock thay thread khác |
| ExecutorService | Coordinator của nhóm task | Cancel outstanding futures, shutdown và awaitTermination |
| Queue/buffer | Stage được gán trách nhiệm | Đưa terminal decision, drain/clear có kiểm soát |
| Checkpoint/state store | Engine/operator owner | Chỉ commit state và source position nhất quán |
| Staging output | Job/revision manager | Giữ riêng, purge/reuse theo runId và validation |
| Outbox side effects | Transaction/outbox manager | Retry giao thông điệp với idempotency key |

### Try-with-resources cho tài nguyên theo task

~~~java
static void readOneFile(java.nio.file.Path path)
        throws java.io.IOException {
    try (var reader = java.nio.file.Files.newBufferedReader(path)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (Thread.currentThread().isInterrupted()) {
                throw new java.io.InterruptedIOException(
                    "Cancelled while reading file"
                );
            }
            // Parse line and hand the result to a staging buffer.
        }
    } // reader.close() kể cả khi exception xảy ra.
}
~~~

Trong code thực tế, không nên tự ném InterruptedIOException mà làm mất nguyên nhân từ I/O; ví dụ chỉ minh họa đóng file khi hủy. Hãy giữ thông tin exception và áp chính sách retry của nguồn.

### Semaphore permit và lock

Một thread chỉ release semaphore nếu nó **thực sự acquire được**. Không viết finally release() vô điều kiện nếu acquire() ném InterruptedException trước khi lấy permit; nếu làm thế, số permit có thể tăng sai:

~~~java
Semaphore slots = new Semaphore(4);
boolean acquired = false;
try {
    slots.acquire();
    acquired = true;
    // Work with a bounded external resource.
} finally {
    if (acquired) {
        slots.release();
    }
}
~~~

Tương tự với ReentrantLock:

~~~java
lock.lockInterruptibly();
try {
    // Update in-memory keyed state under a short lock.
} finally {
    lock.unlock();
}
~~~

**Không giữ lock quanh lệnh I/O chờ không có timeout.** Khi worker bị hủy, lock dài có thể làm cả nhóm không thoát. Nên tách phần tính/đọc từ nguồn ngoài với phần cập nhật state chia sẻ trong critical section ngắn.

## 6. Vì sao không được công bố kết quả của các nhánh còn lại?

Giả sử một batch gồm ba shard:

| Shard | Thanh toán đầu vào | Tổng hợp đúng nếu shard thành công | Kết quả trong lần chạy lỗi |
| --- | --- | ---: | --- |
| A | 100 + 20 + 30 USD | 150.00 USD | Có thể hoàn tất hoặc bị hủy |
| B | 50 + 70 USD | 120.00 USD | Có thể hoàn tất hoặc bị hủy |
| C | 90 USD, thêm một bản ghi amount không hợp lệ | Không đủ điều kiện | FAILED |
| **Báo cáo** | Tất cả shard bắt buộc | Chưa công bố được | **Không có final output** |

Nếu pipeline chỉ dùng A+B và phát 270.00 USD như một **kết quả cuối**, báo cáo sai vì bỏ shard C. Nếu nghiệp vụ chấp nhận **partial**, có thể phát 270.00 với nhãn PARTIAL, coverage 2/3 shard và danh sách shard thiếu, nhưng điều đó là **một hợp đồng khác**.

Với dữ liệu C được sửa về một giao dịch hợp lệ 90 USD và không còn bản ghi lỗi, tổng của cả ba nhánh là:

\[
150{,}00+120{,}00+90{,}00=360{,}00\ \mathrm{USD}.
\]

Một aggregate đã tính được trong RAM từ A hoặc B chưa đủ điều kiện để nâng tiến độ của toàn batch. Ranh giới commit và publish chỉ được tiến khi mọi điều kiện chất lượng của đơn vị bắt buộc đều đạt.

**Tính đúng từng nhánh không kéo theo tính đầy đủ toàn lô.** Đây là bất biến quan trọng khi thiết kế fan-out/fan-in.

## 7. Java 17: Fan-out/fan-in có hủy nhánh còn lại khi một nhánh lỗi

Ví dụ này mô phỏng một batch chia thành ba shard độc lập. Mỗi shard tạo một kết quả cục bộ, không ghi trực tiếp vào nơi công bố. Coordinator dùng **ExecutorCompletionService** để nhận kết quả theo **thứ tự hoàn tất**, nên phát hiện nhánh lỗi mà không bắt buộc đợi nhánh A trước rồi mới xem được nhánh C.

Quy tắc:

- Mọi shard đều là **required**.
- Khi một shard lỗi, coordinator gọi cancel(true) cho các Future còn lại, yêu cầu dừng executor và chờ worker kết thúc trong thời gian hữu hạn.
- Mỗi task mở một tài nguyên mô phỏng và **try-with-resources** đảm bảo đóng khi task hoàn thành, lỗi hoặc bị ngắt.
- Chỉ hợp nhất Map kết quả **sau khi tất cả shard trả về thành công và việc đóng worker được xác nhận**.
- Một lần chạy đầu có amount không hợp lệ tại shard C và phải thất bại, không trả output. Sau đó chạy lại trên snapshot đã sửa minh họa kết quả đúng 360.00 USD.

Code dùng **Java 17**, không cần structured concurrency preview. Thread.sleep trong task chỉ mô phỏng công việc có thể bị interrupt; nó không phải chiến lược xử lý dữ liệu thực.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class CancelSiblingTasksDemo {
    record Raw(
        String eventId,
        String productId,
        String amountText
    ) {}

    record Shard(
        String shardId,
        List<Raw> rows
    ) {}

    record Part(
        String shardId,
        Map<String, BigDecimal> totals,
        long accepted
    ) {}

    record Report(
        Map<String, BigDecimal> totals,
        long accepted
    ) {
        Report {
            totals = Map.copyOf(totals);
        }
    }

    // Chỉ dùng để kiểm chứng vòng đời resource trong demo.
    static final AtomicInteger LIVE_RESOURCES =
        new AtomicInteger();

    static final class ShardResource implements AutoCloseable {
        private boolean closed;

        ShardResource(String shardId) {
            LIVE_RESOURCES.incrementAndGet();
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                LIVE_RESOURCES.decrementAndGet();
            }
        }
    }

    static Part calculateShard(Shard shard)
            throws InterruptedException {

        // Resource do task tạo; task tự đóng trong mọi đường thoát.
        try (ShardResource resource =
                     new ShardResource(shard.shardId())) {

            Map<String, BigDecimal> partial = new HashMap<>();
            long count = 0L;

            for (Raw raw : shard.rows()) {
                if (Thread.currentThread().isInterrupted()) {
                    throw new InterruptedException(
                        "Cancel requested"
                    );
                }

                if (!Set.of("A", "B", "C").contains(
                        raw.productId())) {
                    throw new IllegalArgumentException(
                        "Unknown product in " + shard.shardId()
                    );
                }

                BigDecimal amount;
                try {
                    amount = new BigDecimal(raw.amountText());
                } catch (NumberFormatException ex) {
                    throw new IllegalArgumentException(
                        "Invalid amount in "
                        + shard.shardId()
                        + ", event=" + raw.eventId(), ex
                    );
                }

                if (amount.signum() <= 0) {
                    throw new IllegalArgumentException(
                        "Amount must be positive"
                    );
                }

                // Minh họa blocking work có thể bị interrupt.
                Thread.sleep(80);

                partial.merge(
                    raw.productId(), amount, BigDecimal::add
                );
                count++;
            }

            return new Part(
                shard.shardId(),
                Map.copyOf(partial),
                count
            );
        }
    }

    static Report runRequiredShards(List<Shard> shards) {
        if (shards.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one required shard"
            );
        }

        ExecutorService pool =
            Executors.newFixedThreadPool(
                Math.min(3, shards.size())
            );

        ExecutorCompletionService<Part> completion =
            new ExecutorCompletionService<>(pool);

        List<Future<Part>> futures = new ArrayList<>();
        List<Part> parts = new ArrayList<>();

        Throwable failure = null;
        boolean allSucceeded = false;
        boolean interrupted = false;

        try {
            for (Shard shard : shards) {
                futures.add(completion.submit(
                    () -> calculateShard(shard)
                ));
            }

            // Dùng completion order để nhận lỗi sớm.
            for (int i = 0; i < shards.size(); i++) {
                Future<Part> ready = completion.take();
                parts.add(ready.get());
            }

            allSucceeded = true;
        } catch (ExecutionException ex) {
            failure = ex.getCause();
        } catch (CancellationException ex) {
            failure = ex;
        } catch (InterruptedException ex) {
            failure = ex;
            interrupted = true;
        } finally {
            if (!allSucceeded) {
                for (Future<Part> future : futures) {
                    if (!future.isDone()) {
                        future.cancel(true);
                    }
                }
            }

            pool.shutdownNow();
            boolean stopped = false;
            try {
                stopped = pool.awaitTermination(
                    5, TimeUnit.SECONDS
                );
            } catch (InterruptedException ex) {
                interrupted = true;
                if (failure == null) {
                    failure = ex;
                } else {
                    failure.addSuppressed(ex);
                }
                pool.shutdownNow();
            }

            if (!stopped) {
                IllegalStateException notVerified =
                    new IllegalStateException(
                        "Workers did not confirm termination"
                    );
                if (failure == null) {
                    failure = notVerified;
                } else {
                    failure.addSuppressed(notVerified);
                }
            }

            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }

        // Không bao giờ publish partial Part nếu một nhánh lỗi.
        if (failure != null) {
            throw new IllegalStateException(
                "Required-shard batch FAILED", failure
            );
        }

        if (LIVE_RESOURCES.get() != 0) {
            throw new IllegalStateException(
                "Resource leak detected"
            );
        }

        Map<String, BigDecimal> totals = new TreeMap<>();
        long accepted = 0L;

        for (Part part : parts) {
            accepted += part.accepted();
            part.totals().forEach(
                (product, amount) ->
                    totals.merge(
                        product, amount, BigDecimal::add
                    )
            );
        }

        // Đây là candidate report; chưa ghi sink thật.
        return new Report(totals, accepted);
    }

    static Shard shard(String name, Raw... rows) {
        return new Shard(name, List.of(rows));
    }

    static Raw payment(
        String id, String product, String amount
    ) {
        return new Raw(id, product, amount);
    }

    public static void main(String[] args) {
        Shard a = shard(
            "A",
            payment("E01", "A", "100.00"),
            payment("E02", "A", "20.00"),
            payment("E03", "A", "30.00")
        );
        Shard b = shard(
            "B",
            payment("E04", "B", "50.00"),
            payment("E05", "B", "70.00")
        );
        Shard badC = shard(
            "C",
            payment("ERR", "C", "abc"),
            payment("E06", "C", "90.00")
        );

        boolean failedAsExpected = false;
        try {
            runRequiredShards(List.of(a, b, badC));
        } catch (IllegalStateException ex) {
            failedAsExpected = true;
            System.out.println("failedRunPublished=false");
        }

        if (!failedAsExpected ||
                LIVE_RESOURCES.get() != 0) {
            throw new AssertionError(
                "Failure was not cleaned up"
            );
        }

        // Chạy lại với snapshot đã sửa và có revision riêng.
        Shard correctedC = shard(
            "C", payment("E06", "C", "90.00")
        );

        Report report = runRequiredShards(
            List.of(a, b, correctedC)
        );

        BigDecimal total = report.totals()
            .values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (report.accepted() != 6
                || total.compareTo(
                    new BigDecimal("360.00")
                ) != 0
                || LIVE_RESOURCES.get() != 0) {
            throw new AssertionError(
                "Recovery reconciliation failed"
            );
        }

        System.out.println(
            "accepted=" + report.accepted()
        );
        System.out.println(
            "totals=" + new TreeMap<>(report.totals())
        );
        System.out.println("grandTotal=" + total);
        System.out.println(
            "liveResources=" + LIVE_RESOURCES.get()
        );
    }
}
~~~

Kết quả chính được kỳ vọng:

~~~text
failedRunPublished=false
accepted=6
totals={A=150.00, B=120.00, C=90.00}
grandTotal=360.00
liveResources=0
~~~

### Vì sao không dự đoán nhánh nào bị cancel?

Lịch chạy thread phụ thuộc scheduler và tải máy. Khi C lỗi, A và B có thể vẫn đang chạy, đã xong hoặc chưa bắt đầu. Vì vậy demo **không khẳng định chính xác số task bị hủy**. Điều được kiểm chứng là **khi một nhánh bắt buộc lỗi, không có Report được trả về**; khi worker đã dừng, tài nguyên mô phỏng không còn bị giữ.

Trong production, nếu task không đáp ứng interruption, awaitTermination có thể hết hạn. Khi đó coordinator phải giữ trạng thái FAILED/ESCALATED và áp dụng **isolation/fencing** trước khi cho một run mới công bố kết quả. Không được coi việc pool.shutdownNow() đã gọi là bằng chứng tài nguyên được thu hồi hết.

### Đọc ý nghĩa của code

1. **ExecutorCompletionService:** Nhận task nào xong trước, không chặn ở task chậm theo thứ tự submit trong khi task khác đã lỗi.
2. **ExecutionException.getCause():** Giữ nguyên nguyên nhân nghiệp vụ để phân loại lỗi; không đánh đồng tất cả là timeout.
3. **Future.cancel(true):** Gửi yêu cầu ngắt các tác vụ còn chạy. Task có Thread.sleep và điểm kiểm tra interruption nên hợp tác dừng.
4. **try-with-resources:** Đóng resource của shard cho cả đường success, invalid amount và cancellation.
5. **shutdownNow + awaitTermination:** Yêu cầu dừng và chờ xác nhận; nếu quá deadline, không trả Report.
6. **Hợp nhất sau success:** Không để một shard ghi trực tiếp vào tổng đang publish.
7. **BigDecimal:** Cộng tiền theo decimal; không dùng double làm quy tắc tính tiền.
8. **Stream API:** Chỉ dùng reduce trên collection hữu hạn để kiểm chứng báo cáo cuối; không giả định đây là một engine streaming.
9. **Corrected snapshot:** Lần chạy lại trên input đã sửa là một công việc/revision mới; production cần giữ input snapshot, ruleVersion và lineage để biết tại sao kết quả khác.

**Giới hạn:** Code không có broker, JDBC transaction, source offset, checkpoint hoặc sink bền vững. Đếm LIVE_RESOURCES chỉ kiểm chứng đối tượng Resource mô phỏng, không đo file descriptor/thread handle thật. Đường chạy lại được minh họa bằng invocation mới, không phải cơ chế resume tại checkpoint của hệ thống phân tán.

## 8. Hai cạm bẫy Java: Future và CompletableFuture

### Future.cancel(true) không cam kết tác vụ đã kết thúc

Một Future có thể chuyển sang trạng thái cancelled, khiến get() ném CancellationException. Điều đó **không đủ** chứng minh mọi lệnh I/O đang chạy đã dừng hoặc các finally đã chạy xong. Sau cancel phải chờ vòng đời worker và quan sát tài nguyên được đóng; nếu không chờ được, phải có timeout/fencing.

Với cancel(false), không yêu cầu interrupt một tác vụ đang thực thi. Nó có thể ngăn task chưa bắt đầu chạy nhưng không phải cơ chế đáng tin để dừng một vòng lặp CPU đang hoạt động.

### CompletableFuture.allOf không tự hủy các nhánh còn lại

Ví dụ:

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(futureA, futureB, futureC);
~~~

allOf tạo một future tổng hợp hoàn tất khi **tất cả** các future đầu vào hoàn tất; nếu bất kỳ thành phần nào thất bại, tổng hợp có thể hoàn thành theo trạng thái exceptional. **allOf không được hiểu là một nhóm task tự động fail-fast, tự interrupt siblings hoặc tự rollback side effects**.

Đặc biệt, CompletableFuture.cancel(true) trong Java không có nghĩa giống Future của ExecutorService: tham số mayInterruptIfRunning **không được CompletableFuture dùng để điều khiển thực thi bằng interrupt**. Một CompletableFuture bị cancel vẫn có thể có công việc underlying tiếp tục chạy, tùy cách tạo và quản lý.

Nếu cần fail-fast thật sự với CompletableFuture, phải xây **failure coordination** riêng:

- Theo dõi những tác vụ underlying thực sự.
- Phát cancellation token/deadline đến các nhánh.
- Yêu cầu dừng hoặc đóng handle I/O theo API tương ứng.
- Chờ kết thúc trong giới hạn, xử lý các nhánh không đáp ứng.
- Không publish nếu một required branch lỗi hoặc chưa được xác nhận.

Dùng CompletableFuture để biểu diễn kết quả bất đồng bộ vẫn hữu ích, nhưng **đừng coi một future tổng hợp là cơ chế sở hữu và dọn tài nguyên**.

### parallelStream không phải nhóm tác vụ có vòng đời độc lập

Một biểu thức như:

~~~java
List<Result> outputs = inputs.parallelStream()
    .map(this::transform)
    .toList();
~~~

có thể chạy các phần tử song song. Nhưng nó không cho bạn cùng mức kiểm soát rõ ràng để hủy toàn bộ một công việc phân tán, giới hạn tài nguyên bên ngoài, theo dõi task ownership hay rollback kết quả sink. Nó có thể sử dụng common ForkJoinPool và có những tác vụ còn chạy trong các tình huống lỗi/cancellation phức tạp.

Khi cần **bounded concurrency, timeout, task-level cancellation và cleanup**, nên cân nhắc ExecutorService với quản lý Future rõ ràng hoặc thư viện có structured lifecycle đã được xác minh tương thích với phiên bản Java đang dùng. Với bài học này dùng API ổn định của **Java 17**, không dựa vào structured concurrency preview ở các JDK đời sau.

## 9. Race giữa thất bại, hủy và kết quả về muộn

Một nhánh có thể hoàn thành đúng lúc coordinator phát lệnh cancel. Từ góc nhìn worker:

~~~text
t0: worker A bắt đầu
t1: worker C báo lỗi
t2: coordinator gửi cancel(A, B)
t3: worker A trả kết quả thành công
t4: worker B nhận interruption và đóng resource
~~~

Đây không nhất thiết là bug. Một cancel có thể không thắng race với completion. Cần phân biệt **task result có thể được trả về** với **report toàn lô được phép publish**. Vì C là nhánh required đã lỗi, A thành công lúc t3 vẫn không đủ để phát final output.

### Guard chống late commit

Nếu worker tự ghi thẳng vào sink, một worker đã bị hủy có thể kịp commit sau khi coordinator chọn FAILED. Để tránh:

- Ghi **staging riêng theo runId/revision**, không trực tiếp vào view production.
- Dùng **epoch/fencing token** để worker cũ không được commit khi mất ownership.
- Ghi theo **idempotent output key**, không append vô điều kiện.
- Đặt **publish gate** phía coordinator: chỉ chuyển con trỏ sau khi toàn bộ required stages PASS.
- Kiểm tra **transaction outcome** nếu timeout xảy ra sau khi sink có thể đã commit.

Một boolean cancelled trong RAM không thể thay fencing khi có nhiều tiến trình/máy. Worker có thể mất kết nối với coordinator nhưng vẫn tiếp tục gửi output; bên nhận cần bảo vệ bằng khóa/version/lease phù hợp.

### Lỗi thứ cấp trong cleanup

Đôi khi một task lỗi parse, rồi close() cũng ném lỗi. **try-with-resources** của Java có thể giữ exception ban đầu làm nguyên nhân chính và thêm lỗi close dưới dạng **suppressed exception**. Đó là điều có ích cho điều tra: không nên chỉ ghi "failed to close" rồi xóa mất "invalid amount".

Nếu tự viết finally, hãy giữ nguyên nguyên nhân chính và ghi nhận lỗi dọn dẹp; nếu không, việc thay exception có thể khiến incident khó xác định.

## 10. Deadline, timeout và thời gian hủy

Ba khoảng thời gian khác nhau:

| Thời hạn | Ý nghĩa | Dùng để |
| --- | --- | --- |
| Request/task deadline | Toàn bộ yêu cầu có thể hoàn tất tối đa trong bao lâu | Dừng pipeline trước khi vi phạm SLA |
| I/O timeout | Một lệnh kết nối/đọc/ghi được chờ tối đa bao lâu | Tránh task kẹt trong API ngoài |
| Cancellation grace period | Sau yêu cầu hủy cho phép cleanup trong bao lâu | Đợi finally, rollback, release |
| Source lease/fencing timeout | Worker còn được quyền ghi không | Ngăn worker cũ commit sau rebalance |
| Checkpoint timeout | Lưu state/progress tối đa bao lâu | Phát hiện pipeline không phục hồi an toàn |

**Không dùng một timeout duy nhất cho mọi thứ.** Nếu deadline toàn job là 30 giây mà mỗi request con được quyền chờ 60 giây, việc cancel có thể không đạt SLA. Khi có nhiều tầng nested, nên truyền xuống **remaining time budget**, giới hạn các lời gọi con.

Một mẫu timeout với Future:

~~~java
Future<Result> future = pool.submit(task);
try {
    Result result = future.get(
        2, TimeUnit.SECONDS
    );
    // Chỉ dùng nếu result hợp lệ và cần mọi sibling thành công.
} catch (TimeoutException ex) {
    future.cancel(true);
    // Phát trạng thái FAILED/RETRYABLE; dọn và đợi dừng.
}
~~~

**Timeout ở caller không chứng minh tác vụ đã ngừng.** Nó chỉ là bằng chứng caller đã đợi quá hạn. Sau đó vẫn cần đóng tài nguyên, chờ terminate hoặc cô lập tác vụ không hợp tác. Với nhiều Future, tự gọi get(timeout) tuần tự cho từng future có thể làm tổng thời gian chờ lên tới nhiều lần timeout; hãy dùng **deadline tổng** hoặc CompletionService và đo remaining budget cho từng lần chờ.

### Không bỏ qua interrupt để tiếp tục retry

Khi một nhóm task đã bị cancel, việc catch InterruptedException rồi tự retry ngay thường phá hợp đồng hủy và có thể tạo thêm side effect. Nếu retry cần thiết, một **run mới** với task key và deadline mới nên do coordinator lên lịch, sau khi run cũ được cách ly/thu hồi.

## 11. Thu hồi kết nối, file, stream, transaction và buffer

Cách dọn dẹp phụ thuộc tài nguyên cụ thể; một lời gọi closeAll() chung không chứng minh mọi nguồn và sink đã ở trạng thái an toàn.

### File và stream

- Đặt InputStream, Reader, OutputStream trong try-with-resources của đúng task/chunk sở hữu.
- Nếu ghi file tạm, không rename thành artifact final trước khi close và validate.
- Định danh file staging theo runId/taskKey để retry có thể thay thế, không append không kiểm soát.
- Khi hủy, chỉ xóa dữ liệu tạm thuộc run đã thất bại và sau khi xác minh không còn worker cũ đang ghi.
- Không sử dụng xóa theo wildcard rộng có thể ảnh hưởng output của một run khác.

Một output file đang ghi dở **không tự biến mất** khi Future bị cancel. Cleanup và publish cần là hai quyết định riêng.

### JDBC transaction

Một mẫu transaction do task sở hữu:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Upsert bản ghi với khóa idempotent.
        // Ghi quyết định xử lý và vị trí tiến độ an toàn.
        connection.commit();
    } catch (Exception failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
~~~

Đây là ví dụ **khái niệm**, giả định dataSource và các câu lệnh xử lý đã khai báo. Cần kiểm tra driver, isolation level, transaction ownership và cơ chế đóng connection của pool.

**Rollback chỉ có nghĩa với transaction chưa commit.** Nếu commit thành công nhưng client mất ACK, gọi rollback không thể đảo ngược dữ liệu đã lưu. Phải kiểm tra transaction ID hoặc thực hiện retry idempotent/compensation đúng nghiệp vụ.

Không chia sẻ một Connection có mutable transaction giữa nhiều worker một cách tùy tiện. Một task bị cancel phải đảm bảo connection không được trả về pool với transaction dở dang.

### Lock, semaphore, buffer

- **Lock:** Unlock trong finally bởi thread sở hữu; tránh giữ lock khi gọi mạng lâu.
- **Semaphore:** Chỉ release permit nếu acquire đã thành công, tránh tăng sai số permit.
- **Buffer/queue:** Khi hủy, không clear các message đã ack source nhưng chưa ghi output. Cần retry hoặc lưu trạng thái pending bền vững.
- **State store:** Chỉ checkpoint trạng thái và source position tương ứng với cùng ranh giới.
- **External API:** Request timeout, idempotency key, cancellation handle và retry policy phải được xác định.

Một lỗi cleanup như close() thất bại cần được ghi nhận bên cạnh exception chính, không làm mất dấu vết lỗi nghiệp vụ gây hủy ban đầu.

## 12. Hủy phải phối hợp với checkpoint và tiến độ nguồn

~~~mermaid
flowchart LR
    A["Source positions"] --> B["Normalize / filter"]
    B --> C["Parallel shards"]
    C --> D["Join / aggregate"]
    D --> E["Staging sink"]
    E --> F["Checkpoint / publish"]
    C --> X["Required branch failure"]
    X --> Y["Cancel + cleanup"]
    Y --> Z["Replay from safe boundary"]
~~~

Phân biệt:

| Vị trí/trạng thái | Câu hỏi |
| --- | --- |
| Fetched cursor | Đã nhận bản tin tới đâu? |
| Processed cursor | Đã chạy logic tới đâu, kể cả còn trong RAM? |
| Durable state position | Trạng thái toán tử đã lưu bền vững tới đâu? |
| Sink commit position | Đầu ra bắt buộc đã ghi thành công tới đâu? |
| Published revision | Phiên bản nào đã qua validation và được phục vụ? |

**Không đẩy source offset lên chỉ vì Future đã hoàn thành hoặc đã nhận yêu cầu cancel.** Một Future success có thể chỉ chứa một bản Part trong RAM, chưa được ghi state/sink.

### Hủy một trong bốn chunk song song

| Chunk | Source range | State |
| --- | --- | --- |
| C0 | [0,100) | COMMITTED |
| C1 | [100,200) | FAILED |
| C2 | [200,300) | COMMITTED |
| C3 | [300,400) | CANCELLATION_REQUESTED |

Nếu C1 lỗi nhưng C2 đã commit, **contiguous frontier** vẫn là **100**, không phải 300. Lấy max committed end làm cursor sẽ bỏ sót [100,200). Lưu bảng committed ranges để có thể reuse C2 mà không tuyên bố toàn bộ [0,300) hoàn tất.

Với báo cáo cần đủ toàn batch, dù C0/C2 đã ghi staging, **không publish revision** cho đến khi C1 và mọi nhánh required thành công, các quyết định invalid/replay được ghi và kiểm chứng đủ.

### Streaming cửa sổ và dữ liệu đến muộn

Khi một task window aggregate lỗi, phải khôi phục cả sum/count, dedup IDs, pending join, watermark/timer và source positions đúng ranh giới. Nếu offset đã commit qua một payment nhưng sum chưa được lưu, restart sẽ làm thiếu tiền.

Cancellation không phải một event-time trigger. Không được tăng watermark giả để chốt cửa sổ sớm sau lỗi; late events và correction phải đi theo policy riêng. Nếu state của window đã final và cần backfill, dùng revision hoặc retraction với khóa idempotent.

## 13. Không phải mọi lỗi nhánh đều buộc hủy toàn bộ pipeline

| Tình huống | Phạm vi lỗi hợp lý | Cách xử lý |
| --- | --- | --- |
| Report yêu cầu đủ mọi shard | Cả run/revision | Fail-fast và giữ bản published cũ |
| Các tenant hoàn toàn độc lập | Một tenant | Isolate tenant lỗi, ghi coverage |
| Dòng dữ liệu sai schema nhưng cho quarantine | Một event | Ghi invalid decision, tiếp tục theo policy |
| JOIN chờ đối ứng | Một pending key | Chờ/timeout có nghĩa, không coi là lỗi toàn job |
| State store không khôi phục được | Operator/key partition | Dừng và phục hồi tương ứng checkpoint |
| Notification ngoài nghiệp vụ chính lỗi | Delivery task | Retry/outbox, giữ nghiệp vụ đã commit |
| External API chung bị outage | Nhóm dùng chung dependency | Circuit breaker, bulkhead, backoff |
| Dashboard cho phép kết quả tạm | Window/partition | PARTIAL/PROVISIONAL có nhãn và revision |

**Quarantine khác cancel.** Nếu một event amount=abc được phép đưa vào nhánh INVALID và đối soát đầy đủ, pipeline không nhất thiết phải dừng. Nếu chính sách yêu cầu không được bỏ giao dịch khỏi báo cáo tài chính, cùng dòng này có thể khiến cả run FAILED.

**Fail-fast khác wait-all.** Fail-fast dừng sớm để giảm lãng phí; wait-all thu đầy đủ lỗi của các shard độc lập, phù hợp với một lượt kiểm tra dữ liệu tổng thể. Cả hai cần deadline và không được tự công bố kết quả thiếu. Không bắt mọi exception rồi đổi thành INVALID_INPUT: timeout DB hoặc state store lỗi là vấn đề hạ tầng cần được xử lý khác.

## 14. Bounded concurrency và backpressure khi hủy

Một hệ thống có thể có hàng nghìn partitions; không nên tạo một thread cho mỗi event hoặc hàng nghìn Future/inflight buffers không giới hạn.

Các biện pháp:

- Fixed-size worker pool và bounded task queue.
- Semaphore giới hạn request mạng/DB đồng thời.
- Connection pool có giới hạn và timeout.
- Hạn mức theo số chunk, byte trong buffer và thời gian giữ state.
- Deadline toàn batch, per-I/O timeout và cancellation grace.
- Retry có exponential backoff, jitter, quota và idempotency.
- Metrics về active workers, queued tasks, shutdown lag và leaked resources.

### Minh họa tồn đọng

Nguồn nhận **10.000 event/s**, sink chỉ commit **8.000 event/s**. Nếu không điều tiết, backlog có thể tăng 2.000 event/s, tương đương **120.000 event sau 60 giây**. Không có lời gọi cancel nào biến các event chưa được lưu thành event đã xử lý.

Nếu hủy stage, các message trong queue phải còn đường replay hoặc được lưu bền vững. Không clear queue đồng thời commit cursor vượt qua dữ liệu chưa có hiệu lực.

### Cancellation storm

Khi một dependency chung lỗi, hàng trăm task có thể cancel rồi retry gần như cùng lúc, khiến dịch vụ ngoài tiếp tục quá tải.

- **Circuit breaker:** Ngừng phát thêm request tới dependency lỗi trong khoảng ngắn.
- **Bulkhead:** Tách tài nguyên giữa các nhóm, tránh một nhánh chiếm hết worker.
- **Retry budget và jitter:** Không khởi động mọi attempt lại cùng thời điểm.
- **Failure scope:** Chỉ hủy tập tác vụ phụ thuộc, không hủy hệ thống độc lập.
- **Fencing:** Worker cũ có thể còn chạy khi attempt mới được tạo; chỉ chủ sở hữu hợp lệ được commit.

## 15. Phân tán: Interrupt một thread không dừng được worker ở máy khác

Trong nhiều JVM/container, coordinator không thể dùng Thread.interrupt() cục bộ để dừng một task remote. Phải có giao thức hủy:

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant A as Worker A
    participant B as Worker B
    participant S as Staging/Sink
    B-->>C: Required branch FAILED
    C->>A: Cancel(runId, epoch=12)
    C->>B: Cancel(runId, epoch=12)
    A->>A: Stop intake, rollback, close
    A-->>C: STOPPED + safe progress
    C->>S: Fence older epoch
    C->>C: Mark run FAILED
    C->>C: Plan retry with new attempt
~~~

Thường cần:

- **RunId:** Định danh cả lượt xử lý.
- **TaskKey:** Định danh logic của chunk hoặc partition.
- **AttemptId:** Phân biệt những lần thử khi retry.
- **Epoch/fencing token:** Chặn worker cũ ghi sau khi mất quyền sở hữu.
- **Heartbeat/lease:** Phát hiện worker còn hợp lệ hay không.
- **Cancellation ACK:** Xác nhận đã ngừng và báo safe progress.
- **Terminal decision:** FAILED/CANCELLED/COMPLETED kèm nguyên nhân.

Một lệnh hủy có thể bị mất trên mạng. Không đợi vô hạn; coordinator phải có deadline, hết lease, fencing và khả năng reschedule. Worker cũ có thể vẫn tính trong RAM, nhưng **sink phải từ chối late commit** của epoch không hợp lệ.

### Rebalance và recovery

Sau khi đổi worker sở hữu key/partition, state và source positions phải được restore từ cùng một checkpoint hợp lệ. Hai worker cùng ghi một aggregate do race ownership có thể tạo double count hoặc ghi đè revision mới bằng bản cũ.

Không suy rằng việc tạo lại task trên host khác tự mang đến exactly-once effect. Cần source dedup, state consistency, fencing và sink idempotency theo hợp đồng.

## 16. Cancel không đảo được side effect đã commit

Phân biệt ba loại tác động:

1. **Kết quả chỉ ở RAM:** Có thể bỏ candidate nếu nhánh lỗi.
2. **Staging chưa publish:** Có thể giữ/retry hoặc cleanup theo runId sau khi xác minh không còn writer cũ.
3. **Side effect đã commit:** Ghi DB, phát event, gọi API, gửi email hoặc giao dịch nghiệp vụ; cancellation không tự thu hồi.

| Side effect | Chiến lược kiểm soát |
| --- | --- |
| Upsert dữ liệu theo logical key | Version check + idempotent retry |
| Append log | OperationId và materialization không tính lặp |
| Nhiều bảng trong cùng DB | Transaction nếu được hỗ trợ |
| DB thay đổi rồi cần phát event | Transactional outbox + consumer idempotency |
| Hệ thống phân tán nhiều dịch vụ | Saga/compensation có trạng thái |
| Báo cáo batch | Staging + validation + atomic publish |
| Notification | Delivery record, idempotency key nếu provider hỗ trợ |

### Transactional outbox và cancellation

Nếu worker commit nghiệp vụ cùng một bản ghi outbox rồi bị cancel trước khi phát thông điệp, **không được xóa outbox đã commit** khi cleanup: publisher độc lập phải tiếp tục gửi để downstream biết nghiệp vụ đã xảy ra.

Nếu publisher gửi thành công nhưng mất ACK, lần retry có thể gửi thêm một bản; consumer vẫn cần idempotency. Đó không phải lỗi của hủy tác vụ mà là đặc điểm của giao thức giao hàng.

### Rollback và compensation khác nhau

**Rollback** tác động đến transaction **chưa commit** trong ranh giới atomicity của DB. **Compensation** là một hành động nghiệp vụ mới để bù tác động đã commit, có thể cần retry và ghi vết. Không tự suy rằng trừ một khoản tiền hoặc gửi một sự kiện hủy sẽ đảo ngược mọi side effect khác.

Trong pipeline có thanh toán thật, compensation phải theo quy tắc nghiệp vụ và quyền thực thi đã phê duyệt; bài học chỉ minh họa cách phân biệt các ngữ nghĩa.

## 17. Đo lường và cảnh báo vòng đời hủy

Không nên chỉ đo số Exception. Khi một branch failed, câu hỏi vận hành còn là **mất bao lâu để dừng**, **có tài nguyên nào bị giữ**, **có tác động nào thoát ra ngoài sau cancel** và **có chunk nào bị bỏ qua**.

| Metric/trường | Đo gì? | Lưu ý |
| --- | --- | --- |
| task_started_total | Số attempts bắt đầu | Không phải logical tasks duy nhất |
| task_succeeded_total | Số attempts hoàn thành | Chưa chắc report được publish |
| task_failed_total{reason} | Số attempts thất bại | reason có tập giá trị hữu hạn |
| task_cancel_requested_total | Số lần yêu cầu hủy | Không dùng như số task đã dừng |
| task_cancel_confirmed_total | Số lần worker xác nhận dừng | Cần phân biệt termination và cleanup |
| task_cancel_latency_seconds | Thời gian request → task stopped | Theo p50, p95, p99 |
| task_unresponsive_after_cancel | Task vượt cancellation deadline | Cần alert và fencing |
| open_resources{type} | Connection/file/permit đang giữ | Chú ý resource ownership |
| executor_active_workers | Số worker còn chạy | So với số task đã kết thúc |
| executor_queued_tasks | Số task đợi trong queue | Phục vụ backpressure |
| output_rejected_stale_epoch_total | Lần sink từ chối writer cũ | Phát hiện race |
| batch_incomplete_shards | Số required shards chưa PASS | Cảnh báo trước publish |
| checkpoint_failures_total | Số checkpoint không thành công | Không suy ra state đã commit |
| sink_retry_total | Số lần ghi lại | Có thể lớn hơn logical effects |
| state_restore_duration_seconds | Thời gian phục hồi | Theo dõi recovery SLO |
| staging_orphaned_bytes | Dung lượng output tạm không còn owner | Cần cleanup có kiểm soát |

**Tách attempt khỏi logical effect:** Hai attempts có thể xử lý cùng chunk do retry, nhưng chỉ một kết quả logic được publish. Số task_cancel_requested có thể lớn hơn task_cancel_confirmed trong một thời điểm; không báo rò rỉ tài nguyên chỉ từ chênh lệch tức thời mà không tính grace period, nhưng phải cảnh báo nếu chênh lệch kéo dài.

### Một record lỗi nên có gì?

~~~text
runId
taskKey
attemptId
workerId
epoch
inputSnapshotId
sourceRange
ruleVersion
failureClass: DATA | TRANSIENT | SYSTEM | CANCELLED
failureReasonCode
firstFailureAt
cancelRequestedAt
stopConfirmedAt
resourceCleanupStatus
checkpointId / safeProgress
stagingRevision
publishState: NOT_PUBLISHED
retryPolicyDecision
~~~

Không đưa raw payment payload, credentials hoặc định danh khách hàng vào metric label. Dữ liệu chi tiết cho điều tra nên nằm ở log/audit có phân quyền và retention. Giữ nguyên nguyên nhân chính và các suppressed exceptions khi cleanup lỗi.

## 18. Bất biến và ma trận kiểm thử lỗi

### Bất biến 1 — Báo cáo toàn lô chỉ có khi đủ required shards

Gọi R là tập shard bắt buộc, S là tập shard đã thành công và được xác nhận ở cùng input snapshot/ruleVersion. Với chính sách toàn lô:

\[
\mathrm{publishAllowed}
\iff R\subseteq S\ \land\ \mathrm{validation}=PASS.
\]

Trong fixture có R={A,B,C}. Lần chạy lỗi C: chưa được publish dù A và B có thể đã thành công. Lần chạy với C đã sửa: cả ba shard PASS thì tổng là 360.00 USD.

Một Future bị cancel không nằm trong S. Một kết quả Part trong RAM có thể cần staging/commit và validation trước khi được đánh dấu là thành công tại ranh giới dữ liệu bền vững.

### Bất biến 2 — Không rò rỉ resource đã được quản lý

Khi nhóm task đã **xác nhận dừng hoàn toàn**:

\[
N_{\mathrm{resourcesOpened}}
-
N_{\mathrm{resourcesClosed}}
=
N_{\mathrm{resourcesStillOwned}}.
\]

Với demo, sau mỗi run kết thúc và mọi worker terminate, số resource mô phỏng đang sống phải bằng **0**. Nếu awaitTermination hết hạn, hệ thống **chưa thể** khẳng định vế phải bằng 0; cần đánh dấu ESCALATED hoặc cách ly thay vì tuyên bố cleanup thành công.

### Bất biến 3 — Hủy không làm tiến độ vượt đầu ra đã bền vững

Một source range [start,end) chỉ được commit là complete sau khi tất cả tác động bắt buộc đã đạt trạng thái bền vững hoặc có quyết định terminal hợp lệ theo policy. Không dùng max processed index của worker đã lỗi làm committed cursor.

Với các chunk song song, frontier chỉ đi qua **dải committed liên tiếp**, không vượt chunk lỗi còn nằm giữa.

### Bất biến 4 — Retry không nhân logical effects

Nếu một task có khóa logic K và chạy lần thứ hai sau crash:

\[
\mathrm{effects}(\mathrm{retry}(K))
=
\mathrm{effects}(K)
\]

theo view nghiệp vụ cuối, dù processing attempts có thể nhiều hơn 1. Điều này đòi stable output key, idempotent/transactional sink hoặc cơ chế dedup thích hợp; không đến từ Thread.interrupt().

### Ma trận kiểm thử bắt buộc

| Tình huống | Kỳ vọng |
| --- | --- |
| Ba shard thành công | Merge đúng 150+120+90=360 USD |
| C có amount=abc | C lỗi, không có final Report |
| A/B còn đang chạy khi C lỗi | Gửi cancellation; task hợp tác dừng, close resource |
| A xong ngay lúc C lỗi | Không publish partial A |
| C lỗi trước khi A/B bắt đầu | Future còn queued không được tạo tác động |
| Future.cancel(true) đã trả về | Vẫn phải kiểm tra worker termination/cleanup |
| Task bỏ qua interruption | Cancellation deadline vượt; báo ESCALATED và fence |
| Thread.sleep bị ngắt | Cleanup chạy và không tiếp tục xử lý hàng kế tiếp |
| I/O blocking không interruptible | Request timeout/close/circuit breaker hoặc isolate |
| close() cũng lỗi | Giữ nguyên failure gốc và suppressed cleanup error |
| Semaphore.acquire bị interrupt | Không release permit khi chưa acquire |
| Lock bị giữ khi task lỗi | Unlock trong finally bởi owner |
| Cancellation trước DB COMMIT | Rollback hoặc không có durable output |
| Cancellation sau DB COMMIT nhưng trước ACK | Retry idempotent; không rollback tưởng tượng |
| Consumer source ack trước sink | Test phát hiện nguy cơ mất logical effect |
| Worker cũ ghi sau mất lease | Sink từ chối stale epoch |
| Hai attempts cùng taskKey | Một logical output, conflict/fencing có kiểm soát |
| Chunk giữa thất bại, chunk sau đã commit | Contiguous frontier không vượt lỗ hổng |
| Quarantine sink thất bại | Không ack input invalid như đã ghi quyết định thành công |
| Một optional metrics branch lỗi | Policy vẫn cho nghiệp vụ chính tiếp tục nếu không phụ thuộc |
| Một required validation branch lỗi | Không publish final |
| Shutdown chưa hoàn tất trước deadline | Không tuyên bố resources đều đã released |
| Backpressure làm queue đầy | Không mất dữ liệu đã ack; có retry/bounded buffering |
| Watermark chậm và task bị cancel | Không chốt giả một window chưa đủ điều kiện |
| Rebalance trong lúc cancel | Keyed state/offset và fencing đúng epoch |
| Full replay từ checkpoint | Kết quả logic như bản chạy liên tục trên cùng snapshot |
| Thay ruleVersion sau thất bại | Run mới có provenance rõ, không trộn state không tương thích |

### Fault injection theo thứ tự

Để kiểm chứng vòng đời thực tế:

1. Cho một shard lỗi **trước khi mở resource**.
2. Cho lỗi ngay **sau khi mở resource**, trước khi đọc dữ liệu.
3. Cho lỗi trong parse/normalize sau vài dòng.
4. Cho lỗi sau khi tính xong nhưng trước khi trả Future result.
5. Cho coordinator bị interrupt trong lúc đợi completion.
6. Cho một task không hợp tác dừng và vượt cancellation deadline.
7. Cho sink timeout khi transaction có thể đã commit.
8. Cho failure trong close/rollback, kiểm tra exception chính không bị mất.
9. Cho worker cũ gửi output sau khi epoch đổi.
10. Khôi phục lại cùng source range, xác nhận logical result đúng và không bị nhân.

Test cần kiểm tra **output nghiệp vụ, resource lifecycle, source progress và state ở sink**; một test chỉ đợi exception được ném là chưa đủ.

## 19. Bài thực hành theo mức độ tăng dần

### Bài 1 — Phân biệt failure domain

Cho một pipeline có ba nhánh: normalize payments, join product category và gửi metric phụ. Hãy phân loại nhánh nào required, optional, retryable hoặc quarantine-able theo một hợp đồng đầu ra được đưa ra.

**Đạt khi:** Không áp một chính sách cancel-all máy móc cho mọi nhánh, đồng thời không publish dữ liệu thiếu nhánh required như bản đầy đủ.

### Bài 2 — Xử lý InterruptedException đúng cách

Viết một loop xử lý 10.000 dòng. Thêm điểm check interruption theo chunk, phép sleep giả lập và finally đóng tài nguyên. Sau đó thử catch InterruptedException nhưng không restore/propagate.

**Đạt khi:** Giải thích vì sao phiên bản nuốt interrupt có thể không dừng đúng hạn, và có cách truyền yêu cầu hủy lên coordinator.

### Bài 3 — Chạy demo Java 17

Biên dịch CancelSiblingTasksDemo và chạy hai lượt: C lỗi amount=abc và C đã sửa 90.00. Thay thời gian sleep của A/B để tạo các thứ tự hoàn tất khác nhau.

**Đạt khi:** Lượt lỗi không trả Report, không phụ thuộc thứ tự thread; lượt thành công có 6 event, tổng 360.00, liveResources=0 sau khi tất cả worker dừng.

### Bài 4 — Thử timeout của một nhánh

Tạo một Callable ngủ lâu hơn deadline của nhóm. Thử Future.get(timeout) và cancel(true). Quan sát trạng thái canceled của Future và thời điểm finally của worker thực sự chạy.

**Đạt khi:** Không coi cancel requested là cleanup confirmed; có deadline, awaitTermination và trạng thái ESCALATED nếu chưa dừng.

### Bài 5 — Thiết kế transaction và cursor

Một chunk từ file chứa 500 dòng, DB transaction ghi normalized records và processed_chunk. Cho crash sau ghi DB nhưng trước khi đánh dấu cursor, rồi sau cursor nhưng trước ghi DB trong một thiết kế lỗi.

**Đạt khi:** Chỉ ra nguy cơ double count và data loss; đề xuất transaction/idempotent retry và ranh giới commit an toàn.

### Bài 6 — Resource pool và permit

Dùng Semaphore giới hạn tối đa 4 request đến catalog API. Cố tình hủy task trong lúc chờ acquire, sau khi đã acquire, và khi API timeout.

**Đạt khi:** Không mất hoặc tăng sai permit; có backoff, timeout, close và metric open handles.

### Bài 7 — Worker phân tán bị mất liên lạc

Worker A vẫn ghi staging sau khi coordinator đã nhận lỗi từ worker C và tăng epoch. Thiết kế khóa (runId, taskKey, attemptId, epoch) và kiểm tra bên sink.

**Đạt khi:** Stale writer bị từ chối; run mới không trộn output của worker cũ, dù cancel ACK bị mất.

### Bài 8 — Kết hợp streaming và checkpoint

Một event payment đã cập nhật window aggregate nhưng sink chưa ghi revision. Worker crash; event được replay. Thiết kế keyed state, eventId dedup, checkpoint, source ack và idempotent output để không cộng tiền hai lần.

**Đạt khi:** Window total sau restore giống bản chạy liên tục, side outputs cũng được xác nhận bền vững hoặc có thể retry.

## 20. Checklist hủy tác vụ và thu hồi tài nguyên khi một nhánh lỗi

- [ ] Xác định rõ required/optional branches và failure domain.
- [ ] Nêu chính sách fail-fast, wait-all, quarantine hoặc partial có nhãn.
- [ ] Không publish một report thiếu required shard như kết quả đầy đủ.
- [ ] Ghi runId, taskKey, attemptId, input snapshot, ruleVersion và output revision.
- [ ] Có coordinator sở hữu vòng đời của executor và các Future.
- [ ] Task hợp tác kiểm tra interrupt/cancellation token tại điểm an toàn.
- [ ] Không nuốt InterruptedException rồi tiếp tục xử lý như chưa có gì.
- [ ] Không coi Future.cancel(true) là bằng chứng thread đã kết thúc.
- [ ] Không kỳ vọng CompletableFuture.allOf tự hủy các nhánh còn lại.
- [ ] Có deadline tổng, I/O timeout và cancellation grace period riêng.
- [ ] Resource owner dùng try-with-resources/finally cho file, stream, DB, permit và lock.
- [ ] Không release permit khi acquire thất bại; không unlock thay owner.
- [ ] Không giữ lock quanh I/O không giới hạn thời gian.
- [ ] Giữ lỗi gốc và suppressed errors của cleanup.
- [ ] Đóng/drain queue có chính sách để không làm mất dữ liệu đã ack.
- [ ] Commit source progress không vượt output/state đã bền vững.
- [ ] Checkpoint chứa state/progress và window/join metadata nhất quán.
- [ ] Staging tách khỏi published revision; có quality gate trước publish.
- [ ] Sink dùng idempotent output key hoặc transaction phù hợp khi retry.
- [ ] Dùng outbox/compensation cho side effect ngoài ranh giới transaction.
- [ ] Phân tán có lease/epoch/fencing để worker cũ không late commit.
- [ ] Bounded concurrency, backpressure và retry budget bảo vệ tài nguyên.
- [ ] Monitoring tách cancellation requested với stopped/cleaned confirmed.
- [ ] Test crash và race ở trước/sau COMMIT, ACK, publish và close().
- [ ] Nếu worker không dừng, đánh dấu ESCALATED; không tuyên bố cleanup PASS giả.
- [ ] Khi mọi nhánh required thành công, kết quả phải đối soát đúng trên cùng snapshot.

**Điểm cốt lõi:** **Hủy tác vụ** là yêu cầu dừng một đơn vị công việc theo phạm vi lỗi đã định; **thu hồi tài nguyên** là trách nhiệm của task/coordinator và có thể cần thời gian, timeout hoặc fencing để hoàn tất. Trong DATA_PROCESSING, một nhánh lỗi không chỉ đòi bắt exception: còn phải bảo vệ source progress, state, transaction, sink và bản công bố. Java 17 ExecutorService, Future, try-with-resources và Java Collections/Stream API giúp thể hiện cơ chế này ở một JVM; ở batch, streaming và xử lý phân tán, cần thêm checkpoint, idempotency, backpressure, ownership và kiểm thử lỗi để vừa **không công bố dữ liệu thiếu** vừa **không mất hoặc tính lặp dữ liệu khi phục hồi**.




