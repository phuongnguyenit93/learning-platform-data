# Thiết kế dừng ứng dụng có kiểm soát và giới hạn chờ ghi

Ứng dụng lưu dữ liệu xuống file phải xử lý hai tình huống cùng lúc: request ghi cần có giới hạn chờ để không giữ thread vô thời hạn, và khi ứng dụng dừng thì các ghi đã được chấp nhận phải được xử lý theo một trình tự có thể phục hồi. Nếu chỉ gọi close() trong shutdown hook, ứng dụng có thể dừng khi queue còn dữ liệu; nếu chỉ đặt timeout cho API ghi, caller có thể nhận timeout trong khi transaction vẫn đang được ghi và commit.

Thiết kế đúng cần phân biệt thời điểm nhận yêu cầu, thời điểm ghi vào journal, thời điểm dữ liệu được force, thời điểm commit được công bố và thời điểm caller nhận ACK. Nó cũng cần một shutdown protocol rõ ràng: ngừng nhận ghi mới, chờ các ghi đang được xử lý, drain queue, force dữ liệu, publish metadata/checkpoint, đóng channel và cuối cùng giải phóng lock.

Bài viết này trình bày lifecycle dừng ứng dụng, bounded queue và backpressure, timeout cho admission và commit, kết quả ghi không xác định khi caller hết thời gian chờ, Java implementation patterns, giới hạn timeout của file I/O và cách kiểm thử crash/restart. Mục tiêu là bảo vệ durability contract trong khi ứng dụng vẫn có thể dừng trong một khoảng thời gian được kiểm soát.

## 1. Vì sao cần shutdown protocol?

Một file store thường có writer thread nhận request từ nhiều thread ứng dụng. Writer gom batch, append record, ghi commit marker, force channel và trả ACK. Nếu ứng dụng dừng ngay khi request cuối cùng được enqueue, queue có thể còn dữ liệu chưa được ghi. Nếu đóng FileChannel trong một thread khác trong khi writer đang ghi, kết quả phụ thuộc trạng thái I/O và provider; việc đó không thay thế một quy trình drain.

Một shutdown protocol cần bảo đảm:

- Không có write request mới được nhận sau khi bắt đầu quiesce.
- Request đã được nhận có kết quả rõ: committed, chắc chắn chưa được xử lý, hoặc outcome unknown cần tra cứu/retry idempotent.
- Writer không bị đóng channel trước khi hoàn thành batch đang xử lý.
- Dữ liệu và commit metadata được force theo durability contract.
- Manifest/current pointer chỉ tham chiếu đến file đã hoàn tất và xác minh.
- Reader cũ và writer lock được xử lý theo lifecycle đã định nghĩa.
- Shutdown có deadline; khi hết hạn, ứng dụng báo rõ công việc nào chưa hoàn tất.

close() chỉ là một thao tác tài nguyên. Shutdown là một protocol điều phối nhiều thành phần và nhiều trạng thái.

## 2. Vòng đời của ứng dụng lưu file

Một state machine đơn giản:

| Trạng thái | Ý nghĩa | Hành vi ghi |
|---|---|---|
| STARTING | Mở storage, recovery journal, lấy lock và kiểm tra manifest. | Chưa nhận request. |
| RUNNING | Storage đã sẵn sàng. | Chấp nhận ghi theo queue capacity. |
| QUIESCING | Bắt đầu dừng, đóng admission. | Từ chối ghi mới. |
| DRAINING | Xử lý request đã được nhận. | Không nhận thêm; hoàn tất queue hiện có. |
| FLUSHING | Force journal/data và commit metadata cuối. | Không nhận thêm. |
| PUBLISHING | Publish checkpoint/manifest cần thiết. | Không nhận thêm. |
| CLOSING | Đóng channel, file handle và tài nguyên. | Không nhận thêm. |
| STOPPED | Đã dừng sạch. | Không nhận ghi. |
| STOP_INCOMPLETE | Hết deadline hoặc lỗi khiến shutdown chưa hoàn tất. | Cần recovery sau restart. |

Luồng dừng:

~~~text
RUNNING
   |
   v
QUIESCING -- reject new writes
   |
   v
DRAINING -- finish accepted requests
   |
   v
FLUSHING -- force journal/data
   |
   v
PUBLISHING -- checkpoint/manifest commit
   |
   v
CLOSING -- close channels, release locks
   |
   v
STOPPED
~~~

Nếu một bước vượt deadline hoặc gặp lỗi, state chuyển thành STOP_INCOMPLETE. Ứng dụng không được báo STOPPED chỉ vì shutdown hook đã chạy xong.

### 2.1. Quiesce trước khi drain

Quiesce có nghĩa là ngừng tạo thêm công việc. Thứ tự này rất quan trọng:

1. Đánh dấu service không còn nhận write request.
2. Ngừng nhận request từ HTTP/RPC/message consumer hoặc scheduler.
3. Ngừng tạo background job mới.
4. Chờ các request đã qua admission hoàn tất bước enqueue hoặc bị từ chối.
5. Sau đó mới drain queue.

Nếu drain trước khi đóng admission, một request có thể được enqueue ngay sau khi worker thấy queue rỗng và kết thúc. Đây là race condition làm mất request đã được API báo accepted.

### 2.2. Phân biệt request đang chạy và request đang chờ

Tại thời điểm shutdown, cần theo dõi:

- Số request đang chờ trong queue.
- Số request writer đã lấy ra nhưng chưa force.
- Số transaction đã force nhưng chưa trả ACK.
- Số caller đang chờ kết quả.
- Số request bị từ chối do quiesce hoặc queue đầy.

Queue rỗng chưa đủ để kết luận đã drain: writer có thể đang xử lý một batch nằm ngoài queue.

## 3. Định nghĩa chính xác write timeout

Từ “timeout ghi” thường bị dùng cho nhiều khoảng chờ khác nhau. Hãy tách chúng:

| Timeout | Bắt đầu/kết thúc | Khi hết hạn |
|---|---|---|
| Admission timeout | Chờ lấy quyền enqueue và chờ queue có chỗ. | Request chưa được nhận; caller có thể retry như request mới nếu chưa tạo side effect. |
| Queue wait timeout | Thời gian request nằm trong queue trước khi writer xử lý. | Có thể báo chậm/stalled; không tự xóa request nếu chưa có cancellation protocol. |
| Commit wait timeout | Caller chờ ACK sau khi request đã được nhận. | Outcome có thể unknown; request vẫn có thể commit sau timeout. |
| Shutdown deadline | Từ lúc bắt đầu quiesce đến khi service dừng. | Báo STOP_INCOMPLETE; không tuyên bố dữ liệu đã force nếu chưa xác nhận. |
| I/O operation timeout | Giới hạn thời gian của write/force syscall. | Java FileChannel không cung cấp timeout portable cho force(). |

Không gộp mọi loại timeout vào một con số mà không định nghĩa semantics. Caller cần biết request đã được nhận hay chưa và timeout có nghĩa là “chắc chắn chưa commit” hay “chưa nhận được kết quả”.

### 3.1. Admission timeout

Admission timeout giới hạn thời gian một request chờ được đưa vào bounded queue. Nếu queue đầy, hệ thống có thể:

- Chờ đến khi còn chỗ trong thời hạn.
- Từ chối nhanh với OVERLOADED.
- Dùng chính sách shedding theo loại request.

Nếu hết admission timeout trước khi enqueue thành công, request chưa được writer nhận. API có thể trả WriteNotAccepted hoặc HTTP 429/503 tùy giao thức.

### 3.2. Commit wait timeout

Sau khi enqueue thành công, request đã được chấp nhận. Nếu caller chờ ACK quá hạn, writer vẫn có thể:

1. Lấy request khỏi queue.
2. Append record và commit marker.
3. Force channel.
4. Hoàn tất future.

Caller đã timeout nhưng transaction vẫn commit. Vì vậy, timeout sau admission phải được biểu diễn là OUTCOME_UNKNOWN, trừ khi storage có bằng chứng chắc chắn request chưa bắt đầu hoặc đã rollback.

Không tự gọi Future.cancel(true) rồi kết luận write bị hủy. Interrupt không bảo đảm dừng một thao tác filesystem đang chạy hoặc đảo ngược byte đã ghi.

### 3.3. Retry phải dùng transaction ID ổn định

Khi caller nhận OUTCOME_UNKNOWN, caller tra cứu transaction ID hoặc retry cùng ID. Storage cần ghi transaction ID trong commit record và khôi phục bảng tra cứu sau restart.

~~~text
Caller submits tx-501
        |
        v
Queue accepts tx-501
        |
        v
Caller reaches commit-wait timeout
        |
        +----> Return OUTCOME_UNKNOWN
        |
        v
Writer may still commit tx-501
        |
        v
Caller queries/retries tx-501
        |
        +---- committed --> return original result
        |
        +---- absent and safely not committed --> execute once
~~~

Nếu retry tạo transaction ID mới, một transaction đã commit nhưng ACK bị mất có thể được áp dụng lần thứ hai. Idempotency key là một phần của write API, không chỉ là tiện ích của client.

## 4. Dùng deadline đơn điệu thay vì giờ hệ thống

Timeout nội bộ nên dựa trên System.nanoTime(), không dựa trên Instant.now() hoặc System.currentTimeMillis() để tính thời gian còn lại. Đồng hồ wall-clock có thể nhảy do NTP, chỉnh giờ thủ công hoặc thay đổi múi giờ.

Mẫu tính deadline:

~~~java
long deadline = System.nanoTime() + timeout.toNanos();

static long remainingNanos(long deadline) {
    return Math.max(0L, deadline - System.nanoTime());
}
~~~

Với thời hạn thực tế ngắn hơn khoảng nửa miền long nanoTime, phép trừ deadline vẫn dùng được khi có wraparound. Validate timeout âm/không hợp lệ và xử lý Duration.toNanos() có thể ném ArithmeticException với duration quá lớn.

Chuyển cùng một absolute deadline qua các bước admission, drain và close. Nếu mỗi bước lại bắt đầu một timeout đầy đủ mới, tổng shutdown có thể dài hơn giới hạn mà orchestrator đã cấp.

### 4.1. Timeout không phải là deadline của mọi syscall

Deadline của ứng dụng có thể giới hạn thời gian chờ queue, lock hoặc future. Nó không tự biến FileChannel.write() hay FileChannel.force() thành I/O có timeout. Một thread có thể bị block trong filesystem/provider lâu hơn thời gian dự kiến.

Do đó, ghi rõ:

- Deadline nào được enforce trong Java.
- Operation nào chỉ có thể kiểm tra deadline trước/sau syscall.
- Khi I/O không trả về, ai chịu trách nhiệm kill/restart process.
- Recovery sẽ xác định commit status thế nào sau restart.

## 5. Bounded queue và backpressure

Unbounded queue khiến producer tiếp tục enqueue trong khi disk chậm. Bộ nhớ tăng cho đến khi GC pressure hoặc OutOfMemoryError làm ứng dụng sụp đổ. Queue có giới hạn tạo ra một điểm backpressure rõ ràng.

### 5.1. Chọn capacity theo byte và latency

Giới hạn số request là chưa đủ nếu payload size khác nhau lớn. Có thể cần:

- Giới hạn số request.
- Giới hạn tổng payload bytes đang chờ.
- Giới hạn kích thước tối đa của một write.
- Giới hạn số batch đang xử lý.

Capacity nên dựa trên memory budget và thời gian queue chờ chấp nhận được. Ví dụ queue 1.000 request có thể nhỏ nếu mỗi request 1 KB nhưng quá lớn nếu mỗi request 8 MB.

### 5.2. Các chính sách khi queue đầy

| Chính sách | Khi phù hợp | Rủi ro |
|---|---|---|
| Block có timeout | Caller có thể chờ trong giới hạn. | Giữ request thread trong lúc disk chậm. |
| Reject nhanh | API latency cần ổn định. | Caller phải retry/backoff. |
| Shed low-priority work | Có thể phân loại request. | Phải bảo đảm không loại bỏ transaction đã được chấp nhận. |
| Separate queues | Workload có class ưu tiên rõ. | Dễ starvation nếu không có quota. |

Không drop một request sau khi đã trả accepted trừ khi API định nghĩa rõ cancellation/rollback. Khi queue đầy, từ chối trước admission là semantics dễ hiểu nhất.

### 5.3. Tránh retry storm

Khi disk chậm, mọi caller cùng retry nhanh có thể làm queue càng quá tải. Dùng exponential backoff có jitter, giới hạn retry, và giữ transaction ID ổn định. Nếu hệ thống trả OUTCOME_UNKNOWN, client nên tra cứu transaction trước khi gửi lại.

## 6. Writer thread và điểm ACK

Với một file append-only, single-writer thread giúp đơn giản hóa ordering và batching. Producer tạo request có transaction ID và future; writer serialize record, append commit marker, force theo batch policy rồi mới complete future.

Một batch:

1. Lấy một nhóm request đã được nhận.
2. Encode mỗi request thành frame có length, transaction ID, payload và checksum/commit metadata.
3. Append toàn bộ frame theo đúng thứ tự.
4. Force channel theo durability contract.
5. Chỉ sau force mới ACK các request trong batch.

Nếu force thất bại hoặc worker dừng giữa batch, kết quả của các request đã bắt đầu ghi có thể không xác định. Recovery phải scan frame/commit marker và dựng lại trạng thái theo transaction protocol.

### 6.1. Batching ảnh hưởng latency và throughput

Batch lớn giảm số lần force nhưng làm request đầu tiên chờ lâu hơn và tăng số transaction có outcome unknown nếu crash giữa batch. Batch nhỏ giảm latency nhưng tăng I/O sync overhead. Chọn theo:

- Target write latency p95/p99.
- Durability requirement.
- Số request mỗi giây.
- Kích thước record.
- Chi phí force trên filesystem/thiết bị.

Có thể flush batch khi đạt một trong các điều kiện: số record, tổng byte hoặc thời gian chờ tối đa. Không để batch chờ vô hạn chỉ để gom thêm request.

### 6.2. Force trước ACK

Nếu API cam kết “ACK nghĩa là durable”, writer chỉ complete future sau channel.force(...) thành công và sau khi commit marker đã nằm trong vùng được force. Với file metadata hoặc file mới, cần xử lý directory entry/manifest theo durability protocol.

Nếu API chỉ cam kết “đã enqueue” hoặc “đã ghi vào page cache”, đặt tên ACK khác như ACCEPTED/BUFFERED. Đừng gọi đó là COMMITTED.

## 7. Java: admission có giới hạn và commit wait timeout

Ví dụ sau dùng Java 17 và minh họa phần admission, chờ ACK. PendingWrite, bounded queue, writer loop và frame encoder thuộc implementation của storage service.

~~~java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.locks.ReentrantLock;

record PendingWrite(
        String transactionId,
        byte[] payload,
        CompletableFuture<Void> committed) {}

final class WriteOutcomeUnknownException extends IOException {
    private final String transactionId;

    WriteOutcomeUnknownException(String transactionId, Throwable cause) {
        super("Commit result is unknown for transaction " + transactionId, cause);
        this.transactionId = transactionId;
    }

    String transactionId() {
        return transactionId;
    }
}

final class WriteAdmission {
    private final ArrayBlockingQueue<PendingWrite> queue =
            new ArrayBlockingQueue<>(512);
    private final ReentrantLock admissionLock = new ReentrantLock();
    private volatile boolean accepting = true;

    void append(String transactionId, byte[] payload, Duration timeout)
            throws IOException, InterruptedException, TimeoutException {
        if (timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be non-negative");
        }
        long deadline = System.nanoTime() + timeout.toNanos();
        CompletableFuture<Void> committed = new CompletableFuture<>();
        PendingWrite request = new PendingWrite(
                transactionId, payload.clone(), committed);

        long remaining = Math.max(0L, deadline - System.nanoTime());
        if (!admissionLock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            throw new TimeoutException("Timed out before write admission");
        }

        try {
            if (!accepting) {
                throw new IOException("Storage is quiescing; write not accepted");
            }
            remaining = Math.max(0L, deadline - System.nanoTime());
            if (!queue.offer(request, remaining, TimeUnit.NANOSECONDS)) {
                throw new TimeoutException("Write queue is full; write not accepted");
            }
        } finally {
            admissionLock.unlock();
        }

        try {
            remaining = Math.max(0L, deadline - System.nanoTime());
            committed.get(remaining, TimeUnit.NANOSECONDS);
        } catch (TimeoutException timeoutAfterAdmission) {
            throw new WriteOutcomeUnknownException(
                    transactionId, timeoutAfterAdmission);
        } catch (InterruptedException interruptedAfterAdmission) {
            Thread.currentThread().interrupt();
            throw new WriteOutcomeUnknownException(
                    transactionId, interruptedAfterAdmission);
        } catch (ExecutionException writeFailure) {
            Throwable cause = writeFailure.getCause();
            if (cause instanceof IOException ioException) {
                throw ioException;
            }
            throw new IOException("Writer failed", cause);
        }
    }

    boolean stopAdmissionUntil(long deadline) throws InterruptedException {
        long remaining = Math.max(0L, deadline - System.nanoTime());
        if (!admissionLock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        try {
            accepting = false;
            return true;
        } finally {
            admissionLock.unlock();
        }
    }
}
~~~

admissionLock đóng race giữa enqueue và quiesce: khi stopAdmissionUntil đặt accepting=false, không request nào có thể enqueue sau đó. queue.offer có timeout nên shutdown chỉ phải đợi admission đang diễn ra trong một khoảng hữu hạn.

Ví dụ giới hạn số phần tử ở 512 nhưng chưa giới hạn tổng payload bytes. Nó cũng clone payload trước khi admission thành công. Trong production, hãy kiểm tra max payload size và reserve byte budget trước khi copy/enqueue; release reservation khi writer lấy request hoặc khi admission thất bại. Nếu chỉ giới hạn số request, một số payload lớn vẫn có thể chiếm hết heap.

Nếu append ném TimeoutException trước khi queue nhận request, request chưa được nhận. Nếu ném WriteOutcomeUnknownException, request đã vào queue và vẫn có thể commit; caller phải tra cứu/retry cùng transaction ID. Code minh họa không tự hủy future khi caller timeout.

Ví dụ dùng một deadline end-to-end cho cả admission và chờ ACK. Nếu API cần hai ngân sách độc lập, hãy tính admissionDeadline và commitDeadline riêng, đồng thời ghi rõ timeout nào đã hết. Không âm thầm cấp lại toàn bộ timeout sau khi request đã vào queue.

Trong implementation thật, writer loop phải complete future sau force thành công. Khi worker gặp lỗi I/O, cần phân biệt request chưa bắt đầu với request đã append một phần; request đã bắt đầu mà chưa xác nhận commit phải được báo outcome unknown. Các request còn nằm trong queue và chắc chắn chưa được worker lấy có thể được fail là not processed.

## 8. Drain queue và dừng writer trong deadline

Sau khi admission đóng, writer tiếp tục lấy request cho đến khi queue rỗng và không còn batch đang xử lý. Chỉ writer thread mới thao tác channel và đóng channel.

Mẫu vòng lặp:

~~~java
boolean writerHealthy = true;
try {
    while (accepting || !queue.isEmpty()) {
        PendingWrite first = queue.poll(100, TimeUnit.MILLISECONDS);
        if (first == null) {
            continue;
        }

        List<PendingWrite> batch = new ArrayList<>();
        batch.add(first);
        queue.drainTo(batch, MAX_BATCH_SIZE - 1);

        try {
            for (PendingWrite request : batch) {
                appendFrame(channel, request.transactionId(), request.payload());
            }
            channel.force(true);

            // Chỉ ACK sau khi batch đã được force.
            for (PendingWrite request : batch) {
                request.committed().complete(null);
            }
        } catch (IOException failure) {
            for (PendingWrite request : batch) {
                request.committed().completeExceptionally(
                        new WriteOutcomeUnknownException(
                                request.transactionId(), failure));
            }
            stopWorkerAndFailUnstartedRequests(failure);
            writerHealthy = false;
            break;
        }
    }

    if (writerHealthy) {
        channel.force(true);
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    stopWorkerAndFailUnstartedRequests(interrupted);
} finally {
    channel.close();
}
~~~

Đây là pseudocode của writer loop: appendFrame, stopWorkerAndFailUnstartedRequests và quản lý lỗi cần được triển khai theo journal format thực tế. Helper xử lý lỗi phải đóng admission, fail các request còn trong queue mà worker chắc chắn chưa lấy và ghi nhận batch đang xử lý là outcome unknown. Nếu queue.poll bị interrupt, worker phải restore interrupt và complete các future còn lại theo trạng thái chắc chắn chưa xử lý; không để caller chờ vô hạn. Trong code đầy đủ, accepting phải là state được cập nhật dưới admission lock; worker có thể dùng poll có timeout để nhận biết khi queue đã drain. Nếu worker chết, mọi future còn lại phải được complete exceptionally để caller không chờ vô hạn.

### 8.1. Shutdown coordinator

Coordinator đóng admission, chờ worker kết thúc và kiểm tra deadline:

~~~java
boolean shutdownWriter(Duration timeout) throws InterruptedException {
    long deadline = System.nanoTime() + timeout.toNanos();

    if (!writeAdmission.stopAdmissionUntil(deadline)) {
        return false;
    }

    long remaining = Math.max(0L, deadline - System.nanoTime());
    if (remaining > 0L) {
        long millis = TimeUnit.NANOSECONDS.toMillis(remaining);
        int nanos = (int) (remaining - TimeUnit.MILLISECONDS.toNanos(millis));
        writerThread.join(millis, nanos);
    }

    return !writerThread.isAlive();
}
~~~

Ví dụ giả định writerThread sở hữu channel và tự force/close khi queue đã drain. Nếu method trả false, writer chưa dừng trong deadline; caller phải ghi nhận STOP_INCOMPLETE. Không đóng channel từ coordinator để ép writer kết thúc vì điều đó có thể cắt ngang I/O và làm kết quả batch không rõ ràng.

## 9. Trình tự shutdown đầy đủ trong ứng dụng

Một ứng dụng thường có HTTP server, message consumer, scheduler, background jobs và file store. Dừng chúng theo dependency order:

1. Đánh dấu instance đang draining để load balancer ngừng gửi request mới.
2. Dừng nhận message mới; commit/ack message broker theo semantics của ứng dụng.
3. Dừng scheduler và không tạo background job mới.
4. Đóng write admission ở application service.
5. Chờ request đang chạy kết thúc hoặc hết request deadline.
6. Drain writer queue và hoàn tất batch.
7. Force journal/data theo durability contract.
8. Ghi checkpoint/manifest cần thiết và publish commit metadata.
9. Đóng file channel, directory watcher và resource khác.
10. Giải phóng writer lock sau khi không còn writer thao tác storage.
11. Đánh dấu STOPPED và cho process kết thúc.

Thứ tự giữa các subsystem phụ thuộc kiến trúc. Ví dụ message consumer cần dừng poll trước khi đóng write admission; nếu ACK broker trước khi file commit thì message có thể bị mất. Nếu file commit trước broker ACK, message có thể được giao lại và cần idempotency key.

### 9.1. Giải phóng lock cuối cùng

Writer lock bảo vệ storage khỏi process khác. Không release lock trong khi worker vẫn có thể append hoặc publish manifest. Nếu lock được release quá sớm, process thứ hai có thể mở storage và ghi đồng thời với process thứ nhất.

Giữ lock đến sau force, publish và close channel. Khi restart, process mới lấy lock rồi chạy recovery trước khi nhận write request.

### 9.2. Shutdown có thể được gọi nhiều lần

Framework, signal handler và shutdown hook có thể cùng yêu cầu dừng. shutdownGracefully nên idempotent:

- Lần đầu chuyển RUNNING sang QUIESCING.
- Lần gọi tiếp theo tham gia chờ cùng completion future.
- Không enqueue nhiều sentinel hoặc chạy nhiều final publish.
- Không force/close cùng channel từ nhiều thread.

Dùng một shutdown coordinator hoặc một CompletableFuture đại diện cho kết quả dừng. Trạng thái cuối cùng phải phản ánh thành công hoặc incomplete, không chỉ là “đã nhận lệnh stop”.

## 10. Shutdown hook: lớp bảo vệ cuối, không phải protocol chính

Java shutdown hook có thể được đăng ký bằng Runtime.getRuntime().addShutdownHook. JVM chạy các hook trong quá trình shutdown, nhưng thứ tự giữa nhiều hook không được bảo đảm và các hook có thể chạy đồng thời.

Shutdown hook nên:

- Gọi cùng một shutdown coordinator idempotent.
- Dùng deadline ngắn và hữu hạn.
- Không phụ thuộc hook khác đã chạy trước.
- Không tạo thread mới để làm công việc cleanup.
- Không chờ vô hạn network call hoặc lock không giới hạn.
- Không gọi System.exit() từ hook.
- Ghi rõ nếu shutdown chưa hoàn tất.

Ví dụ:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        boolean stopped = application.shutdownGracefully(
                Duration.ofSeconds(20));
        if (!stopped) {
            System.err.println(
                    "Shutdown deadline expired; recovery is required");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        System.err.println("Shutdown interrupted; recovery is required");
    }
}, "application-shutdown"));
~~~

Đây chỉ là safety net. Ứng dụng nên có lifecycle callback rõ ràng để orchestration bắt đầu quiesce sớm hơn, ví dụ khi nhận SIGTERM hoặc khi container platform báo termination. Shutdown hook không thể bảo đảm chạy khi mất điện, Runtime.halt, kill -9 hoặc JVM crash.

## 11. Giới hạn timeout của FileChannel và filesystem

FileChannel.write() và FileChannel.force() là thao tác đồng bộ. API không nhận timeout parameter. Interrupt hoặc Future.cancel(true) không bảo đảm hủy syscall đang chờ filesystem/device.

### 11.1. Điều gì có thể giới hạn?

Có thể giới hạn:

- Chờ admission lock bằng tryLock(timeout, unit).
- Chờ queue capacity bằng offer(timeout, unit).
- Chờ commit future bằng get(timeout, unit).
- Chờ worker shutdown bằng join(timeout).
- Thời gian chờ remote backup/KMS nếu client hỗ trợ timeout.

Chỉ có thể kiểm tra trước/sau, không thể đảm bảo hard timeout portable cho:

- Một lần FileChannel.force().
- Một lần synchronous filesystem write bị block.
- Filesystem/provider đang retry lỗi thiết bị.
- Thiết bị lưu trữ hoặc network filesystem không phản hồi.

### 11.2. Không giả định timeout thread sẽ dừng I/O

Mẫu sau không đủ để đảm bảo I/O dừng sau 2 giây:

~~~java
Future<?> force = executor.submit(() -> channel.force(true));
force.get(2, TimeUnit.SECONDS);
~~~

get có thể timeout trong khi task vẫn đang chạy. cancel(true) chỉ yêu cầu interrupt; nó không bảo đảm filesystem syscall đã dừng hoặc không ghi dữ liệu. Không khởi chạy nhiều task force lặp lại sau mỗi timeout vì chúng có thể cùng thao tác lên storage và làm tình hình xấu hơn.

### 11.3. Khi cần hard shutdown deadline

Nếu yêu cầu vận hành buộc process phải kết thúc trong thời gian cứng:

- Thiết kế durability/recovery để process có thể bị dừng ở bất kỳ điểm nào.
- Dùng external supervisor/container orchestrator gửi graceful signal rồi kill process sau grace period.
- Giữ transaction ID để caller tra cứu outcome sau restart.
- Có recovery scan và idempotent replay.
- Theo dõi force latency và thiết bị có dấu hiệu treo.

Có thể tách storage writer thành process/service riêng để cô lập I/O. Khi đó ứng dụng gửi request có ID và deadline qua IPC/RPC; writer service chịu trách nhiệm durability và recovery. Deadline phía client vẫn không có nghĩa request đã bị hủy ở writer.

## 12. Phân biệt graceful shutdown và crash recovery

Graceful shutdown là đường đi tốt nhất khi process có thời gian. Crash recovery là đường đi bắt buộc khi process không có thời gian.

| Thành phần | Graceful shutdown | Crash recovery |
|---|---|---|
| Write admission | Đóng trước khi drain. | Mặc định đóng khi startup. |
| Queue trong RAM | Drain và commit. | Mất; dựng lại từ durable journal/transaction metadata. |
| In-flight batch | Hoàn tất và force nếu còn deadline. | Scan frame/commit marker, bỏ tail chưa commit. |
| Checkpoint | Ghi final checkpoint sau output durable. | Dùng checkpoint cuối hợp lệ và xác minh source identity. |
| Manifest | Publish nếu output hoàn chỉnh. | Chọn manifest/commit point hợp lệ đã tồn tại. |
| Temp file | Có thể dọn sau khi xác minh. | Phân loại orphan; không coi temp là current. |
| Lock | Release sau khi writer dừng. | Process mới lấy lock mới rồi recovery. |

Không dùng graceful shutdown làm lý do bỏ recovery. Process có thể bị kill ngay sau khi nhận tín hiệu stop.

## 13. Timeout cho các lớp ứng dụng

Timeout nên được truyền từ biên request đến storage nhưng mỗi lớp phải có semantics riêng.

### 13.1. HTTP/RPC request

API có thể nhận:

- Request deadline.
- Transaction ID/idempotency key.
- Payload size limit.
- Priority/class nếu có.

Nếu request hết thời gian trước admission, trả lỗi rõ ràng rằng chưa nhận. Nếu timeout sau admission, trả trạng thái pending/unknown cùng transaction ID để caller tra cứu.

### 13.2. Message consumer

Với broker, đừng ACK message trước khi file store commit nếu yêu cầu không mất dữ liệu. Nếu commit xong nhưng broker ACK thất bại, message có thể được giao lại; transaction ID phải chống áp dụng hai lần. Visibility timeout/lease của broker phải lớn hơn hoặc được gia hạn trong lúc xử lý, nhưng không thay thế durability của file store.

### 13.3. Background job

Job dài hạn cần checkpoint và cancellation token. Cancellation nên dừng nhận batch mới, hoàn tất hoặc rollback batch hiện tại theo protocol, force checkpoint và chuyển PAUSED/CANCELLED. Không ngắt thread tùy tiện giữa lúc append record.

## 14. Theo dõi shutdown và write latency

Các metric hữu ích:

| Metric | Loại | Mục đích |
|---|---|---|
| storage_write_queue_depth | Gauge | Queue đang chứa bao nhiêu request. |
| storage_write_queue_bytes | Gauge | Tổng payload bytes đang chờ. |
| storage_write_admission_timeout_total | Counter | Request chưa được nhận do quá hạn. |
| storage_write_commit_wait_timeout_total | Counter | Caller timeout sau admission. |
| storage_write_outcome_unknown_total | Counter | Kết quả cần tra cứu/retry idempotent. |
| storage_write_commit_duration_seconds | Histogram | Thời gian từ admission đến durable ACK. |
| storage_force_duration_seconds | Histogram | Độ trễ force. |
| storage_shutdown_duration_seconds | Histogram | Thời gian dừng theo phase. |
| storage_shutdown_incomplete_total | Counter | Số lần shutdown hết deadline/lỗi. |
| storage_uncommitted_requests | Gauge | Request đã nhận nhưng chưa durable ACK. |
| storage_last_durable_sequence | Gauge | Watermark cuối đã force/commit. |

Không gắn transaction ID hoặc file path làm metric label vì cardinality tăng không giới hạn. Đưa các giá trị đó vào structured log hoặc trace.

### 14.1. Alert nên tập trung vào tác động

- Queue depth/bytes liên tục gần capacity.
- Admission timeout tăng.
- Commit wait timeout hoặc outcome unknown tăng.
- Force p99 vượt budget.
- Uncommitted request count không giảm.
- Shutdown incomplete xảy ra thường xuyên.
- Last durable sequence không tiến triển.
- Shutdown drain duration tiến sát grace period.

Một lần shutdown incomplete có thể là tín hiệu quan trọng hơn log “process stopped”. Theo dõi nguyên nhân và stage cuối cùng đã hoàn tất.

## 15. Kiểm thử shutdown và timeout

Kiểm thử cần xác minh cả trạng thái trả về cho caller và dữ liệu sau restart.

| Tình huống | Kết quả cần xác minh |
|---|---|
| Queue còn chỗ | Request được nhận và ACK sau force. |
| Queue đầy | Admission timeout/reject xảy ra trước khi request được nhận. |
| Caller timeout sau admission | Outcome unknown; writer vẫn có thể commit. |
| Retry cùng transaction ID | Trả kết quả cũ hoặc chỉ commit một lần. |
| Shutdown khi queue rỗng | Writer force/close và dừng trong deadline. |
| Shutdown khi queue có request | Admission đóng trước, queue được drain. |
| Request đua với quiesce | Request hoặc được nhận trước quiesce và drain, hoặc bị từ chối; không rơi vào khe giữa. |
| Shutdown trong batch | Batch được commit đầy đủ hoặc recovery phân loại transaction. |
| Force chậm | Coordinator báo incomplete; không giả vờ I/O đã bị hủy. |
| Shutdown gọi hai lần | Cùng một completion result, không double close/publish. |
| Shutdown hook chạy | Hook gọi coordinator có deadline, không chờ vô hạn. |
| SIGKILL/process halt | Startup recovery xử lý queue đã mất và journal tail. |
| Lock release | Process khác chỉ được ghi sau khi writer cũ đã dừng. |
| Worker lỗi I/O | Future được complete; caller không chờ vô hạn. |

### 15.1. Failpoint quanh shutdown

Đặt failpoint:

- Sau khi đóng admission.
- Sau khi queue drain nhưng trước force.
- Sau force nhưng trước manifest/checkpoint publish.
- Sau publish nhưng trước ACK cuối.
- Sau close channel nhưng trước release lock.
- Sau release lock nhưng trước process exit.

Khởi động process mới, lấy lock, chạy recovery và kiểm tra committed watermark, transaction ID và manifest references. Với power-loss test, cần môi trường mô phỏng mất cache; Runtime.halt() chỉ kiểm tra process crash.

### 15.2. Kiểm tra deadline

Test thời gian không nên yêu cầu chính xác từng millisecond vì scheduler và filesystem có jitter. Kiểm tra:

- Admission wait không vượt quá timeout cộng một tolerance hợp lý.
- Shutdown coordinator trả incomplete khi worker chưa kết thúc trong deadline.
- Không tạo thêm timeout budget ở từng phase.
- Worker có thể tiếp tục drain sau khi caller commit wait timeout.
- Không có thread phụ vô hạn do retry timeout.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ gọi close() trong shutdown hook | Queue và batch có thể chưa được drain/force. | Quiesce, drain, force, publish, close. |
| Drain trước khi đóng admission | Request mới có thể vào sau khi worker thấy queue rỗng. | Đóng admission trước, rồi drain. |
| Queue không giới hạn | Memory tăng khi disk chậm. | Bounded queue và backpressure. |
| Một timeout cho mọi giai đoạn | Caller không biết request đã được nhận chưa. | Tách admission timeout và commit wait timeout. |
| Timeout nghĩa là write bị hủy | Transaction vẫn có thể commit sau timeout. | Outcome unknown và idempotency key. |
| Gọi Future.cancel(true) rồi tin I/O dừng | Filesystem syscall có thể vẫn chạy. | Thiết kế recovery và external process deadline. |
| ACK trước force nhưng gọi là durable | Crash có thể làm mất write đã ACK. | ACK sau commit/force theo contract. |
| Đóng channel từ shutdown thread | Có thể cắt ngang writer đang thao tác. | Writer thread sở hữu và đóng channel. |
| Release lock trước khi writer dừng | Process khác có thể ghi đồng thời. | Release lock sau close. |
| Shutdown hook làm toàn bộ cleanup | Hook có thể không chạy và thứ tự hook không đảm bảo. | Lifecycle coordinator; hook chỉ là safety net. |
| Dùng wall clock để tính timeout | Đồng hồ nhảy làm deadline sai. | System.nanoTime(). |
| Báo STOPPED khi hết grace period | Che giấu dữ liệu chưa force. | STOP_INCOMPLETE và recovery sau restart. |

## 17. Checklist thiết kế

- [ ] Có state machine STARTING/RUNNING/QUIESCING/DRAINING/FLUSHING/PUBLISHING/CLOSING/STOPPED.
- [ ] Đóng write admission trước khi drain queue.
- [ ] Bounded queue giới hạn cả số request và payload bytes nếu cần.
- [ ] Có chính sách backpressure/reject rõ ràng khi queue đầy.
- [ ] Tách admission timeout khỏi commit wait timeout.
- [ ] Timeout sau admission được báo OUTCOME_UNKNOWN nếu chưa biết commit result.
- [ ] Mỗi write có transaction ID ổn định và retry idempotent.
- [ ] Writer ACK sau commit marker và force theo durability contract.
- [ ] Checkpoint/manifest được publish theo đúng write ordering.
- [ ] Dùng monotonic deadline và chia sẻ một deadline qua các phase.
- [ ] Không tuyên bố FileChannel.force() có hard timeout portable.
- [ ] Không coi interrupt/Future.cancel là rollback I/O.
- [ ] Writer thread sở hữu channel và tự đóng channel sau drain.
- [ ] Shutdown coordinator có deadline và báo STOP_INCOMPLETE.
- [ ] Lock chỉ được release sau khi writer đã dừng.
- [ ] Shutdown hook ngắn, idempotent và chỉ là safety net.
- [ ] Có external supervisor để enforce hard process termination nếu cần.
- [ ] Startup recovery xử lý crash giữa batch, force và publish.
- [ ] Có metrics cho queue, timeout, force latency và shutdown phases.
- [ ] Có tests cho queue full, timeout sau admission, retry, shutdown race và process crash.

## Kết luận

Dừng ứng dụng an toàn cần một protocol có thứ tự: quiesce admission, drain request đã nhận, force dữ liệu, publish metadata, đóng channel và release lock. Giới hạn chờ ghi phải tách admission timeout khỏi commit wait timeout. Trước admission, timeout có nghĩa request chưa được nhận; sau admission, timeout có thể chỉ có nghĩa caller chưa nhận ACK trong thời hạn, còn transaction vẫn có thể commit.

Hãy dùng bounded queue để tạo backpressure, transaction ID để retry idempotent và deadline đơn điệu để điều phối các phase. FileChannel.force() không có timeout portable; interrupt không bảo đảm hủy I/O. Khi shutdown vượt grace period, báo STOP_INCOMPLETE và dựa vào recovery sau restart thay vì tuyên bố dữ liệu đã được flush. Shutdown hook chỉ là lớp bảo vệ cuối; lifecycle coordinator và crash recovery mới tạo nên bảo đảm vận hành.
