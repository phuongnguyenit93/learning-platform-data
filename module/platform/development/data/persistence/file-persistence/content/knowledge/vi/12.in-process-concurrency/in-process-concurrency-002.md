# Lựa chọn một luồng ghi và hàng đợi yêu cầu ghi

Khi nhiều luồng trong cùng một ứng dụng cùng muốn cập nhật một tệp, việc để mọi luồng tự mở tệp, di chuyển con trỏ và ghi dữ liệu dễ dẫn đến tranh chấp. Hai luồng có thể cùng tính một offset, ghi đè lên nhau hoặc làm các trường của hai bản ghi xen kẽ. Một cách tổ chức đơn giản là **chỉ định một luồng ghi duy nhất** (*single writer*) và đưa yêu cầu từ các luồng còn lại vào một **hàng đợi ghi** (*write queue*).

Trong mô hình này, các luồng sản xuất (*producer*) chỉ tạo yêu cầu bất biến và gửi vào hàng đợi. Một luồng tiêu thụ (*writer/consumer*) lấy yêu cầu theo thứ tự, tuần tự hóa dữ liệu, ghi vào tệp và hoàn tất kết quả cho từng caller. Vì chỉ một luồng sở hữu channel và vị trí ghi, ứng dụng giảm đáng kể việc đồng bộ con trỏ và tránh nhiều writer trong cùng JVM cùng sửa một vùng dữ liệu.

Mô hình single writer đặc biệt phù hợp với append-only log, tệp bản ghi tuần tự, journal hoặc một kho dữ liệu cục bộ có nhiều yêu cầu ghi nhỏ. Nó không tự tạo giao dịch, không thay thế khóa liên tiến trình và cũng không làm hàng đợi trong RAM trở thành dữ liệu bền vững. Thiết kế phải xác định rõ giới hạn hàng đợi, cách tạo backpressure, thời điểm xác nhận thành công, xử lý lỗi và shutdown.

## Vì sao chọn một luồng ghi?

Giả sử ba luồng cùng ghi bản ghi vào một `RandomAccessFile`. Nếu mỗi luồng lần lượt gọi `seek(length)`, rồi ghi header và payload, một lịch thực thi có thể xảy ra như sau:

```text
Thread A: đọc length = 100
Thread B: đọc length = 100
Thread A: seek(100), ghi header A
Thread B: seek(100), ghi header B
Thread A: ghi payload A
Thread B: ghi payload B
```

Hai bản ghi có thể ghi đè lên cùng vùng byte. Nếu mỗi luồng dùng chung một con trỏ, một lời gọi `seek()` của luồng này còn có thể thay đổi vị trí mà luồng kia sắp đọc hoặc ghi. Đặt `synchronized` quanh từng lệnh riêng lẻ cũng chưa đủ; toàn bộ chuỗi tính offset, ghi header, ghi payload và cập nhật trạng thái phải được phối hợp như một đơn vị.

Single writer chuyển việc điều phối về một nơi:

```text
Producer A ----+
Producer B ----+       bounded queue       single writer
Producer C ----+  ---------------------->  1. lấy request
                                          2. gán sequence/offset
                                          3. ghi frame
                                          4. force theo chính sách
                                          5. hoàn tất kết quả
```

Các producer không thao tác trực tiếp với `FileChannel`, `RandomAccessFile` hoặc con trỏ tệp. Writer là chủ sở hữu duy nhất của trạng thái ghi trong tiến trình.

### Lợi ích

- **Tuần tự hóa cập nhật:** chỉ một luồng quyết định offset và thứ tự ghi.
- **Ít khóa hơn:** producer chỉ cần phối hợp lúc enqueue; không giữ khóa trong lúc ghi đĩa.
- **Dễ quản lý trạng thái:** writer có thể sở hữu sequence number, file channel, checksum, journal và batch.
- **Dễ gom ghi:** nhiều yêu cầu có thể được ghi liên tiếp rồi force một lần theo chính sách group commit.
- **Dễ kiểm thử:** có một đường thực thi ghi chính để kiểm tra thứ tự, lỗi và phục hồi.

### Giới hạn

- **Thông lượng bị giới hạn bởi một writer:** nếu tốc độ yêu cầu cao hơn tốc độ ghi lâu dài, hàng đợi sẽ đầy.
- **Độ trễ chờ queue:** một yêu cầu phải đợi các yêu cầu đứng trước.
- **Điểm lỗi tập trung:** khi writer gặp lỗi I/O, các yêu cầu đang chờ cần được hoàn tất bằng lỗi hoặc chuyển sang trạng thái phục hồi.
- **Chỉ tuần tự hóa trong phạm vi instance:** hai instance writer hoặc hai tiến trình khác nhau vẫn có thể cùng ghi tệp nếu không có giao thức phối hợp chung.
- **Queue trong RAM không bền vững:** tiến trình chết có thể làm mất các yêu cầu mới enqueue nhưng chưa được commit.

## Phân biệt producer, queue và writer

Một thiết kế rõ ràng tách ba vai trò:

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| Producer | Xác thực đầu vào, tạo request ID, serialize hoặc chuẩn bị payload bất biến, gửi yêu cầu | Tự mở tệp và ghi vào cùng file |
| Write queue | Giữ yêu cầu đang chờ, áp dụng giới hạn dung lượng và thứ tự nhận | Tích lũy vô hạn hoặc âm thầm bỏ yêu cầu |
| Single writer | Lấy yêu cầu, gán sequence/offset, ghi frame, force/commit, hoàn tất future | Chia sẻ con trỏ ghi cho producer |

Một `WriteRequest` nên chứa đủ dữ liệu để writer xử lý độc lập: request ID, payload đã serialize hoặc đối tượng bất biến, tùy chọn ghi và đối tượng trả kết quả. Nếu payload là `byte[]`, cần sao chép mảng khi nhận request hoặc quy định rõ quyền sở hữu để producer không sửa byte sau khi enqueue.

Không nên đưa một đối tượng mutable dùng chung vào queue rồi để producer tiếp tục thay đổi nó. Writer có thể đọc payload ở một trạng thái khác với trạng thái caller nhìn thấy lúc gửi yêu cầu. Serialize trước khi enqueue hoặc tạo bản sao bất biến giúp ranh giới ownership rõ ràng.

## Chọn cấu trúc hàng đợi

Với một writer và nhiều producer, các cấu trúc trong `java.util.concurrent` thường phù hợp:

| Cấu trúc | Đặc điểm | Khi nào cân nhắc |
|---|---|---|
| `ArrayBlockingQueue` | Hàng đợi FIFO có dung lượng cố định, dùng mảng vòng | Lựa chọn đơn giản khi cần giới hạn số request và bộ nhớ |
| `LinkedBlockingQueue` | Queue liên kết; có thể đặt capacity, nhưng node tạo thêm allocation | Khi muốn cấu trúc liên kết hoặc dung lượng lớn hơn; luôn đặt capacity rõ ràng |
| `SynchronousQueue` | Không giữ phần tử; producer phải bắt tay trực tiếp với consumer | Khi không muốn buffer và caller có thể chờ writer nhận ngay |
| `PriorityBlockingQueue` | Sắp xếp theo priority, không giới hạn dung lượng mặc định | Chỉ dùng khi ưu tiên quan trọng hơn FIFO và có cơ chế giới hạn riêng |

Với lưu trữ tệp, `ArrayBlockingQueue` thường là điểm bắt đầu dễ dự đoán: số phần tử tối đa cố định, không tạo node cho từng request và hành vi khi đầy rõ ràng. `LinkedBlockingQueue` mặc định có capacity rất lớn nếu không truyền giới hạn; đừng để queue gần như vô hạn chỉ vì constructor mặc định thuận tiện.

`PriorityBlockingQueue` không phù hợp nếu thứ tự commit phải theo thứ tự nhận yêu cầu. Nó có thể làm request ưu tiên thấp chờ lâu, thậm chí bị đói khi request ưu tiên cao liên tục đến. Nếu nghiệp vụ cần thứ tự theo key hoặc partition, hãy thiết kế quy tắc ordering rõ ràng thay vì đưa priority tùy ý vào queue.

### Vì sao queue phải có giới hạn?

Nếu producer gửi nhanh hơn writer ghi trong thời gian dài, queue tăng liên tục. Với payload lớn, mỗi request có thể giữ nhiều byte trong heap. Một queue không giới hạn có thể dẫn đến áp lực GC, `OutOfMemoryError`, độ trễ tăng vô hạn và cuối cùng làm cả tiến trình không phục vụ được.

Giới hạn queue biến quá tải thành một trạng thái có thể xử lý: producer phải chờ, nhận lỗi từ chối hoặc retry theo chính sách. Đây là **backpressure**.

## Chọn chính sách backpressure

Có ba cách phổ biến để phản ứng khi queue đầy:

### Chặn producer

`queue.put(request)` đợi đến khi writer lấy bớt phần tử và có chỗ trống. Cách này tạo backpressure tự nhiên, nhưng có thể làm luồng request bị giữ lâu. Không gọi `put()` từ event loop hoặc thread xử lý request có yêu cầu latency chặt nếu việc chờ có thể làm nghẽn toàn bộ hệ thống.

### Từ chối ngay

`queue.offer(request)` trả `false` nếu queue đầy. API có thể trả `RejectedExecutionException`, HTTP 429/503 hoặc trạng thái retryable tùy tầng ứng dụng. Cách này giúp caller quyết định retry, giảm tải hoặc báo lỗi rõ ràng.

### Chờ trong thời hạn

`queue.offer(request, timeout, unit)` đợi tối đa một khoảng thời gian. Nếu hết thời hạn mà queue vẫn đầy, từ chối request. Cách này cân bằng giữa chờ ngắn và bảo vệ latency, nhưng cần xử lý `InterruptedException` và quy định timeout trong hợp đồng API.

Không được âm thầm bỏ request khi queue đầy. Nếu dữ liệu là yêu cầu nghiệp vụ, caller phải biết yêu cầu chưa được nhận. Nếu hệ thống cần chấp nhận request ngay cả khi tiến trình sắp dừng, cần một ingress queue bền vững hoặc message broker; queue trong RAM không đủ.

## Ước lượng capacity

Capacity không nên được chọn chỉ bằng cảm tính. Hãy xem xét:

- Kích thước payload trung bình và kích thước tối đa.
- Số producer đồng thời.
- Tốc độ request đến trong burst.
- Thông lượng ghi ổn định của writer.
- Độ trễ tối đa mà caller có thể chấp nhận.
- Số byte queue được phép giữ trong heap.

Nếu queue có `C` phần tử và payload trung bình `S` byte, phần dữ liệu payload có thể chiếm xấp xỉ `C × S`, chưa tính object header, future, request ID, buffer và overhead của queue. Với payload có độ dài biến thiên, giới hạn số phần tử không đồng nghĩa giới hạn chính xác số byte. Có thể cần thêm bộ đếm byte đang chờ hoặc semaphore theo trọng lượng payload.

Một queue lớn có thể hấp thụ burst ngắn, nhưng không giải quyết tình trạng writer liên tục chậm hơn producer. Nếu tốc độ đến trung bình là \(\lambda\) request/giây và tốc độ xử lý là \(\mu\), khi \(\lambda > \mu\) kéo dài, mọi capacity hữu hạn cuối cùng cũng đầy. Cần giảm tải, tăng tốc writer, gom commit hoặc chia dữ liệu thành nhiều writer độc lập theo partition.

## Định nghĩa thứ tự ghi

`BlockingQueue` FIFO giữ thứ tự các phần tử được đưa vào queue. Khi nhiều producer đồng thời gọi `offer()`/`put()`, thứ tự queue là thứ tự enqueue thực tế, không nhất thiết là thứ tự thời gian mà nghiệp vụ tạo ra yêu cầu ở các luồng khác nhau.

Nếu nghiệp vụ cần thứ tự theo tài khoản, khách hàng hoặc aggregate, cần định nghĩa thứ tự tại ranh giới nghiệp vụ. Một cách phổ biến là writer gán `sequence` khi lấy request. Sequence phản ánh thứ tự writer xử lý và có thể được lưu trong frame để recovery xác định thứ tự commit.

Không nên cấp sequence bằng một biến `AtomicLong` ở producer rồi cho rằng nó tự đồng bộ với thứ tự queue. Một producer có thể lấy sequence trước nhưng bị tạm dừng, trong khi producer khác enqueue trước. Nếu sequence phải khớp thứ tự ghi, hãy cấp tại writer ngay trước khi ghi.

Với nhiều loại dữ liệu, có thể dùng một writer cho mỗi file hoặc mỗi partition. Khi đó thứ tự chỉ được bảo đảm trong một partition; không có thứ tự toàn cục giữa các writer nếu không có cơ chế phối hợp bổ sung.

## Ví dụ triển khai single writer với queue có giới hạn

Ví dụ sau dùng một `ArrayBlockingQueue`, một writer thread và `CompletableFuture` để caller nhận kết quả sau khi frame đã được append và `force(true)` hoàn tất. Request ID được ghi cùng frame để có thể tra cứu khi caller timeout và retry. Mã dùng Java 17 trở lên cho `record`.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.zip.CRC32;

public final class SingleFileWriter implements AutoCloseable {
    private static final Object STOP = new Object();
    private static final int MAX_ID_BYTES = 256;
    private static final int MAX_PAYLOAD_BYTES = 1_000_000;

    public record WriteReceipt(
        String requestId,
        long offset,
        int frameLength,
        long sequence
    ) {}

    private static final class WriteRequest {
        final String requestId;
        final byte[] payload;
        final CompletableFuture<WriteReceipt> result = new CompletableFuture<>();

        WriteRequest(String requestId, byte[] payload) {
            this.requestId = requestId;
            this.payload = payload.clone();
        }
    }

    private final BlockingQueue<Object> queue;
    private final FileChannel channel;
    private final Thread writerThread;
    private final Object admissionGate = new Object();
    private boolean accepting = true;
    private boolean stopRequested;
    private volatile Throwable writerFailure;
    private long nextSequence;

    public SingleFileWriter(Path file, int capacity) throws IOException {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity phải lớn hơn 0");
        }

        Path absolute = file.toAbsolutePath();
        Path parent = absolute.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        this.channel = FileChannel.open(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE
        );
        this.channel.position(this.channel.size());
        this.queue = new ArrayBlockingQueue<>(capacity);
        this.writerThread = new Thread(this::runWriter, "single-file-writer");
        this.writerThread.start();
    }

    public CompletableFuture<WriteReceipt> submit(
            String requestId, byte[] payload) {
        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException("requestId không được rỗng");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload null hoặc quá lớn");
        }
        if (requestId.getBytes(StandardCharsets.UTF_8).length > MAX_ID_BYTES) {
            throw new IllegalArgumentException("requestId quá dài");
        }

        WriteRequest request = new WriteRequest(requestId, payload);
        synchronized (admissionGate) {
            if (!accepting) {
                throw new RejectedExecutionException("writer đang đóng");
            }
            if (!queue.offer(request)) {
                throw new RejectedExecutionException("write queue đã đầy");
            }
        }
        return request.result;
    }

    private void runWriter() {
        Throwable failure = null;
        try {
            while (true) {
                Object item = queue.take();
                if (item == STOP) {
                    break;
                }

                WriteRequest request = (WriteRequest) item;
                try {
                    WriteReceipt receipt = appendAndForce(request);
                    request.result.complete(receipt);
                } catch (IOException | RuntimeException e) {
                    request.result.completeExceptionally(e);
                    failure = e;
                    break;
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            failure = e;
        } finally {
            if (failure != null) {
                failQueued(failure);
            }
            try {
                channel.close();
            } catch (IOException closeFailure) {
                if (failure == null) {
                    failure = closeFailure;
                } else {
                    failure.addSuppressed(closeFailure);
                }
            }
            writerFailure = failure;
        }
    }

    private WriteReceipt appendAndForce(WriteRequest request)
            throws IOException {
        byte[] id = request.requestId.getBytes(StandardCharsets.UTF_8);
        long sequence = Math.addExact(nextSequence, 1L);
        byte[] sequenceBytes = ByteBuffer.allocate(Long.BYTES)
            .order(ByteOrder.BIG_ENDIAN)
            .putLong(sequence)
            .array();
        CRC32 crc = new CRC32();
        crc.update(sequenceBytes);
        crc.update(id);
        crc.update(request.payload);

        int frameLength = Long.BYTES + Integer.BYTES + id.length
            + Integer.BYTES + request.payload.length + Integer.BYTES;
        ByteBuffer frame = ByteBuffer.allocate(frameLength)
            .order(ByteOrder.BIG_ENDIAN);
        frame.putLong(sequence);
        frame.putInt(id.length).put(id);
        frame.putInt(request.payload.length).put(request.payload);
        frame.putInt((int) crc.getValue());
        frame.flip();

        long offset = channel.size();
        channel.position(offset);
        while (frame.hasRemaining()) {
            channel.write(frame);
        }
        channel.force(true);
        nextSequence = sequence;
        return new WriteReceipt(
            request.requestId, offset, frameLength, sequence);
    }

    private void failQueued(Throwable failure) {
        Object item;
        while ((item = queue.poll()) != null) {
            if (item instanceof WriteRequest request) {
                request.result.completeExceptionally(failure);
            }
        }
    }

    @Override
    public void close() throws IOException {
        boolean enqueueStop;
        synchronized (admissionGate) {
            accepting = false;
            enqueueStop = !stopRequested;
            stopRequested = true;
        }

        boolean interrupted = false;
        if (enqueueStop) {
            while (true) {
                try {
                    queue.put(STOP);
                    break;
                } catch (InterruptedException e) {
                    interrupted = true;
                }
            }
        }

        while (writerThread.isAlive()) {
            try {
                writerThread.join();
            } catch (InterruptedException e) {
                interrupted = true;
            }
        }

        if (interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Bị interrupt khi chờ writer dừng");
        }
        if (writerFailure != null) {
            throw new IOException("Writer đã dừng do lỗi", writerFailure);
        }
    }
}
```

Ví dụ cho thấy các quyết định quan trọng: queue có capacity, producer không ghi trực tiếp, payload được clone, admission và shutdown dùng cùng một gate, writer append tuần tự và future chỉ hoàn tất sau force. Khi queue đầy, request bị từ chối ngay; caller không được hiểu request bị từ chối là đã lưu.

Đây là khung minh họa để giải thích mô hình, chưa phải một storage engine hoàn chỉnh. Trong code sản xuất, cần bổ sung reader/recovery để dựng lại `nextSequence` từ các frame hợp lệ trước khi nhận request mới, kiểm tra frame cuối, xử lý request ID trùng, giới hạn tổng byte chờ, chính sách retry và giám sát lỗi writer. Sequence được ghi vào frame cùng checksum để recovery có thể xác định thứ tự sau restart; không được khởi tạo lại sequence về 0 khi tiếp tục append vào một log cũ.

Ví dụ giả định một `SingleFileWriter` là writer duy nhất của tệp trong toàn bộ thời gian hoạt động. Nếu một tiến trình khác cũng có thể ghi cùng tệp, queue này không điều phối được tiến trình đó. Hãy chuyển quyền ghi cho một dịch vụ duy nhất hoặc bổ sung `FileLock` cùng giao thức liên tiến trình; khi dùng nhiều process, việc đọc/cấp sequence, tính offset, append và force phải nằm trong cùng vùng khóa. `FileLock` chỉ phối hợp các tiến trình tuân thủ; một vùng khóa chồng lấn trong cùng JVM có thể gây `OverlappingFileLockException`, nên cũng không tạo nhiều writer instance cho cùng tệp trong một tiến trình.

Nếu `channel.write()` hoặc `force()` thất bại, một phần frame có thể đã được ghi. Future của request hiện tại hoàn tất exceptional và writer dừng; các request còn trong queue cũng được báo lỗi. Caller cần coi kết quả của request lỗi trong lúc write/force là **không xác định**, vì frame có thể đã tồn tại một phần hoặc thậm chí đã bền vững trước khi lỗi được quan sát. Request ID trong frame cho phép recovery kiểm tra xem thao tác đã commit chưa.

## Không dùng queue không giới hạn một cách vô thức

`Executors.newSingleThreadExecutor()` tạo một executor có một worker thread, nhưng hàng đợi tác vụ mặc định không giới hạn thực tế. Khi writer chậm hơn producer, các `Runnable` và payload có thể tích tụ cho đến khi heap cạn. Nếu dùng `ThreadPoolExecutor`, hãy đặt queue có capacity và chính sách từ chối rõ ràng:

```java
ThreadPoolExecutor writer = new ThreadPoolExecutor(
    1,
    1,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy()
);
```

`AbortPolicy` ném `RejectedExecutionException` khi queue đầy. Không dùng `DiscardPolicy` hoặc `DiscardOldestPolicy` cho yêu cầu lưu dữ liệu quan trọng nếu việc mất request không được nghiệp vụ cho phép. `CallerRunsPolicy` có thể tạo backpressure bằng cách cho luồng gửi request tự chạy task, nhưng khi đó producer có thể thực hiện I/O trực tiếp và phá vỡ nguyên tắc chỉ một writer; chỉ dùng nếu task không đụng đến file hoặc thiết kế cho phép rõ ràng.

Khi dùng executor, phải bảo đảm mọi task ghi đều đi qua cùng executor và không có đường ghi trực tiếp khác. `shutdown()` ngừng nhận task mới nhưng vẫn xử lý task đã nhận; `shutdownNow()` cố gắng ngắt task và trả các task chưa bắt đầu, vì vậy không phù hợp nếu muốn drain queue một cách êm ái mà không có quy trình xử lý kết quả bị hủy.

## Xác nhận thành công ở thời điểm nào?

Queue tạo ra nhiều mốc trạng thái cần phân biệt:

| Mốc | Ý nghĩa | Caller có thể kết luận gì? |
|---|---|---|
| Trước enqueue | Request chưa được writer nhận | Chưa có cam kết lưu |
| Enqueue thành công | Request đã vào queue trong RAM | Được nhận xử lý, nhưng có thể mất khi process crash |
| Writer lấy request | Request đang được xử lý | Chưa chắc byte đã được ghi |
| `write()` hoàn tất | Frame đã được ghi qua channel | Chưa chắc dữ liệu đã bền vững sau mất điện |
| `force(true)` hoàn tất | Đã yêu cầu đồng bộ nội dung và metadata tệp | Có thể ACK durable theo hợp đồng đã định nghĩa, với giới hạn nền tảng |
| Future hoàn tất | Caller nhận receipt | Chỉ có ý nghĩa theo mốc mà writer chọn để complete future |

Nếu future được complete ngay sau `queue.offer()`, nó chỉ xác nhận `ACCEPTED`. Nếu future được complete sau `force(true)`, nó có thể đại diện `DURABLE` theo chính sách. Không gọi cả hai trường hợp là “write succeeded” nếu caller không biết sự khác nhau.

Với một hệ thống cần chịu mất điện, writer có thể append frame, gọi `force(true)` rồi complete future. Nếu dùng group commit, writer có thể ghi nhiều frame rồi force một lần; chỉ sau khi force thành công mới complete các future thuộc batch. Nếu force lỗi, không future nào trong batch được báo durable.

## Group commit và batching

Single writer có thể gom nhiều yêu cầu trước khi force:

```text
Queue: [A] [B] [C] [D]
          |
          v
Writer: append A -> append B -> append C -> append D
          |
          v
       force(true)
          |
          v
       complete A, B, C, D as DURABLE
```

Group commit giảm số lần force trên mỗi bản ghi và thường tăng thông lượng. Đổi lại, request đầu tiên trong batch phải chờ thêm để batch đủ lớn hoặc hết thời gian chờ. Cần quy định:

- Số request tối đa trong một batch.
- Tổng byte tối đa trong một batch.
- Thời gian chờ tối đa trước khi force.
- Thứ tự sequence và vị trí byte của từng frame.
- Hành vi khi một frame không hợp lệ hoặc write thất bại giữa batch.
- Chỉ complete future sau khi force của batch thành công.

Không gom batch vô hạn. Một payload lỗi hoặc quá lớn không nên làm writer giữ mọi request khác vô thời hạn. Giới hạn payload và batch byte giúp kiểm soát bộ nhớ cùng độ trễ.

## Xử lý lỗi writer

Writer là một luồng duy nhất nên lỗi I/O có thể ảnh hưởng tất cả request đang chờ. Cần phân loại lỗi:

- **Lỗi request:** dữ liệu đầu vào không hợp lệ, vượt kích thước hoặc không serialize được. Có thể từ chối riêng request nếu writer vẫn hoạt động.
- **Lỗi I/O tạm thời:** hết dung lượng, thiết bị bận hoặc lỗi truy cập. Cần quyết định writer có thể retry an toàn hay phải dừng.
- **Lỗi cấu trúc:** frame không hợp lệ hoặc trạng thái file không nhất quán. Dừng ghi để tránh làm hỏng thêm dữ liệu.
- **Lỗi force:** kết quả durability có thể không xác định. Không ACK durable; recovery phải kiểm tra request ID và frame.
- **Lỗi đóng channel:** báo lỗi shutdown và không tuyên bố writer dừng sạch nếu tài nguyên chưa được đóng theo dự kiến.

Không nên bắt `IOException` rồi tiếp tục ghi request kế tiếp một cách vô điều kiện. Nếu lỗi xảy ra giữa frame, writer có thể đang đứng ở một offset không còn phù hợp. Cần xác định có thể phục hồi bằng cách cắt tail chưa hoàn chỉnh, append marker hoặc mở lại file sau recovery hay không.

Các future của request đang chờ phải luôn được hoàn tất: hoặc thành công theo hợp đồng, hoặc exceptional. Nếu writer chết mà future vẫn pending vô thời hạn, caller có thể treo mãi và không thể retry có kiểm soát.

## Shutdown đúng thứ tự

Khi ứng dụng dừng, không nên đóng channel trong khi queue vẫn còn request chưa xử lý. Một quy trình shutdown êm ái thường là:

1. Ngừng nhận request mới.
2. Đưa tín hiệu dừng vào queue sau tất cả request đã được chấp nhận.
3. Writer xử lý hết request đứng trước tín hiệu dừng.
4. Writer force theo chính sách và hoàn tất future còn lại.
5. Writer đóng channel.
6. Luồng quản lý chờ writer kết thúc và kiểm tra lỗi shutdown.

Tín hiệu dừng phải được đưa vào queue sau khi admission đã đóng. Nếu producer vẫn có thể enqueue sau sentinel, writer có thể dừng trước khi xử lý một request đã được nhận. Vì vậy, thao tác đóng admission và enqueue request phải được phối hợp bằng cùng một gate hoặc giao thức trạng thái.

Không nên dùng `Thread.stop()` hoặc ngắt writer tùy tiện trong lúc ghi. `interrupt()` có thể làm channel bị đóng do interrupt và để lại frame một phần. Nếu cần dừng khẩn cấp, hãy coi request đang xử lý là trạng thái không xác định và chạy recovery trước khi tiếp tục ghi.

## Queue trong RAM không phải hàng đợi bền vững

Một request được enqueue thành công vẫn có thể mất nếu tiến trình chết trước khi writer ghi nó. Vì vậy, `ACCEPTED` chỉ có nghĩa request đã được nhận vào bộ nhớ của tiến trình.

Nếu caller cần bảo đảm rằng mọi request đã được nhận đều còn sau crash, cần lưu request vào một durable inbox trước khi xác nhận, ví dụ:

- Ghi request vào journal/append-only log và force trước khi trả `ACCEPTED` bền vững.
- Dùng message broker có persistent message và acknowledgement phù hợp.
- Lưu trạng thái pending trong một cơ sở dữ liệu hoặc kho bền vững khác.

Khi khởi động lại, hệ thống đọc durable inbox, tìm các request chưa commit và đưa lại vào writer queue. Request ID giúp tránh thực hiện hai lần nếu crash xảy ra sau commit nhưng trước khi đánh dấu inbox hoàn tất.

## Idempotency và retry

Caller có thể timeout trong khi writer vẫn đang xử lý. Một retry không có định danh có thể tạo bản ghi trùng. Hãy dùng `requestId` ổn định cho một thao tác logic và ghi ID đó vào frame hoặc journal.

Khi nhận request:

1. Kiểm tra request ID đã commit chưa.
2. Nếu đã commit, trả receipt cũ.
3. Nếu chưa commit, enqueue request.
4. Writer ghi request ID cùng payload và force theo hợp đồng.
5. Sau restart, recovery dựng lại tập request ID đã commit từ log.

Kiểm tra trùng trong RAM chỉ giúp tăng tốc. Nguồn sự thật phải nằm trong dữ liệu bền vững hoặc một index có thể tái tạo. Việc kiểm tra request ID và enqueue cũng cần được phối hợp để hai producer gửi cùng ID đồng thời không tạo hai bản ghi. Có thể dùng map trạng thái pending dưới một lock, sau đó gỡ hoặc cập nhật khi future hoàn tất.

## Một writer cho một tệp hay nhiều writer theo shard?

Single writer tạo thứ tự rõ ràng nhưng có giới hạn thông lượng. Khi một writer không đáp ứng tải, có thể chia dữ liệu thành nhiều file hoặc shard độc lập và gán mỗi shard cho một writer:

```text
hash(key) -> shard 0 -> writer 0 -> file-0.log
          -> shard 1 -> writer 1 -> file-1.log
          -> shard 2 -> writer 2 -> file-2.log
          -> shard 3 -> writer 3 -> file-3.log
```

Mỗi shard có queue và writer riêng. Các yêu cầu cùng khóa luôn được gửi đến cùng shard để giữ thứ tự cho đối tượng đó. Cách này tăng khả năng song song nhưng không còn thứ tự toàn cục giữa các shard. Nếu một giao dịch cập nhật nhiều shard, cần giao thức commit riêng; không thể coi việc mỗi writer force thành công là một giao dịch chung.

Chỉ thêm writer khi dữ liệu có thể được phân vùng độc lập. Nếu mọi request cùng cập nhật một tệp và cùng một vùng index, thêm thread sẽ tăng tranh chấp thay vì tăng throughput.

## Single writer trong cùng JVM và nhiều tiến trình

Một queue trong JVM chỉ điều phối các luồng dùng chung instance. Nếu hai tiến trình Java cùng mở một tệp, mỗi tiến trình có thể có một single writer riêng; hai writer vẫn cạnh tranh trên cùng file.

Khi cần nhiều tiến trình truy cập, cần thêm một trong các thiết kế:

- Một tiến trình dịch vụ duy nhất sở hữu tệp; các tiến trình khác gửi request qua IPC hoặc network.
- Dùng `FileLock` với giao thức thống nhất cho mọi writer hợp tác.
- Chia dữ liệu thành các file/shard có ownership rõ ràng, mỗi shard chỉ có một process writer.
- Chuyển sang cơ sở dữ liệu nếu cần nhiều writer, giao dịch và truy vấn phức tạp.

`FileLock` không thay thế queue trong JVM: nó điều phối process ở mức hệ thống tệp và có thể không cung cấp thứ tự công bằng giữa các tiến trình. Trong một JVM, các vùng khóa chồng lấn có thể gây `OverlappingFileLockException`; cần một cơ chế khóa trong tiến trình hoặc một writer instance duy nhất.

## Theo dõi hoạt động của write queue

Một hệ thống có single writer cần quan sát cả queue và writer. Các chỉ số hữu ích:

- Queue depth hiện tại và capacity.
- Tỷ lệ queue đầy và số request bị từ chối.
- Thời gian chờ từ enqueue đến khi writer bắt đầu xử lý.
- Thời gian serialize, write và force riêng biệt.
- Throughput request/byte mỗi giây.
- Kích thước payload trung bình, p95 và tối đa.
- Số request pending và thời gian pending lâu nhất.
- Số lỗi I/O, lỗi force, writer restart và request cần recovery.
- Số bản ghi mỗi group commit nếu có batching.

Nếu queue thường xuyên gần đầy, hãy tìm nguyên nhân: producer tăng đột biến, writer bị chậm do force, thiết bị lưu trữ quá tải, payload lớn hoặc lock ngoài tiến trình. Tăng capacity chỉ hấp thụ burst lâu hơn; nó không sửa được tình trạng thiếu throughput lâu dài.

## Kiểm thử tính đúng đắn và áp lực

Các bài kiểm thử nên bao gồm:

1. Nhiều producer đồng thời enqueue hàng nghìn request; xác minh mỗi request được ghi đúng một lần.
2. Mỗi frame chứa request ID và checksum; đọc lại log để xác minh không có byte xen kẽ hoặc frame thiếu.
3. Queue đầy; xác minh request bị từ chối hoặc producer bị chặn đúng chính sách, không bị mất âm thầm.
4. Producer sửa mảng byte sau khi enqueue; xác minh writer vẫn ghi bản sao payload đã nhận.
5. Writer gặp lỗi giữa frame; xác minh future hiện tại và mọi future đang chờ đều được hoàn tất bằng trạng thái phù hợp.
6. Force thất bại hoặc response bị mất; xác minh caller retry bằng cùng request ID không tạo bản ghi trùng.
7. Shutdown trong lúc queue còn đầy; xác minh mọi request đã nhận được drain hoặc báo lỗi, không bị treo.
8. Nhiều writer instance cùng mở một file; xác minh ứng dụng từ chối cấu hình sai hoặc khóa phối hợp đúng.
9. Dừng tiến trình đột ngột rồi khởi động lại; xác minh recovery tìm được frame hoàn chỉnh và xử lý tail chưa hoàn chỉnh.
10. Tăng tải vượt throughput writer; đo queue depth, rejection rate, latency và bộ nhớ.

Đừng chỉ kiểm tra tổng số request đã submit bằng tổng số future thành công. Cần phân biệt request bị từ chối trước enqueue, request đã accepted nhưng chưa commit, request commit nhưng caller mất phản hồi và request đã durable. Đây là các trạng thái khác nhau.

## Quy trình chọn mô hình

Trước khi triển khai, hãy trả lời:

1. **Tệp nào cần một writer?** Một file log, một snapshot hay mỗi partition một file?
2. **Producer gửi payload dạng gì?** Byte bất biến, record đã serialize hay object cần writer serialize?
3. **Queue giới hạn theo gì?** Số request, tổng byte hoặc cả hai?
4. **Queue đầy thì làm gì?** Chặn, từ chối ngay hay chờ trong thời hạn?
5. **Thứ tự nào cần bảo đảm?** FIFO theo enqueue, sequence do writer cấp hay thứ tự theo aggregate key?
6. **Khi nào future hoàn tất?** Sau enqueue, write, force hay publish/commit?
7. **Writer lỗi thì sao?** Fail pending, retry an toàn hay dừng để recovery?
8. **Shutdown drain như thế nào?** Đóng admission trước, đặt sentinel sau request đã nhận và chờ writer kết thúc.
9. **Có writer ngoài JVM không?** Nếu có, cần process ownership, `FileLock` hoặc shard ownership.
10. **Khi nào cần scale?** Theo dõi queue và throughput; chỉ chia writer khi dữ liệu có thể phân vùng độc lập.

## Kết luận

Một luồng ghi duy nhất giúp nhiều producer cập nhật cùng tệp theo thứ tự, tránh tranh chấp con trỏ và tập trung logic commit ở một nơi. Hàng đợi phải có giới hạn và chính sách backpressure rõ ràng; request nên bất biến, có ID để retry idempotent và chỉ được xác nhận theo đúng mốc `ACCEPTED`, `WRITTEN` hoặc `DURABLE`. Writer phải xử lý lỗi cho cả request đang chạy lẫn request đang chờ, drain queue đúng thứ tự khi shutdown và phối hợp riêng nếu có nhiều tiến trình. Khi tải vượt khả năng một writer, chỉ mở rộng sang nhiều writer sau khi dữ liệu được chia thành các partition độc lập và quy tắc ordering/commit đã được xác định.
