# Đo thời gian đọc, ghi, đồng bộ và chờ khóa

Một kho lưu trữ tệp có thể chậm vì nhiều nguyên nhân khác nhau: request chờ trong queue, thread chờ khóa, filesystem xử lý read/write, thiết bị hoàn tất đồng bộ, hoặc ứng dụng encode và kiểm tra dữ liệu. Nếu chỉ đo tổng thời gian của một lời gọi lưu trữ, ta không biết nên tối ưu queue, contention, kích thước batch hay storage.

Theo dõi vận hành cần đo riêng thời gian đọc, ghi, đồng bộ và chờ khóa, đồng thời giữ một phép đo end-to-end cho toàn request. Những khoảng thời gian này phải dùng đồng hồ đơn điệu, có đơn vị rõ ràng, được tổng hợp thành histogram và percentile, rồi đối chiếu với throughput, số byte, lỗi I/O và trạng thái queue.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, số đo cần phản ánh đúng các thao tác Java NIO như Path/Files, FileChannel, force, FileLock, append-only log, atomic replace, backup và recovery. Bài học này trình bày cách đặt điểm đo, triển khai instrumentation bằng Java, chọn metric và đọc số liệu để tìm nút thắt.

## 1. Đo để trả lời câu hỏi vận hành nào?

Một bộ đo hữu ích phải trả lời được:

- Một lần đọc mất bao lâu và đọc bao nhiêu byte?
- Một lần ghi mất bao lâu, ghi bao nhiêu byte và có bao nhiêu partial write?
- Thời gian force chiếm bao nhiêu trong tổng latency của write?
- Thread chờ khóa bao lâu trước khi vào critical section?
- Sau khi lấy khóa, critical section được giữ trong bao lâu?
- Request chờ trong queue bao lâu trước khi writer xử lý?
- Batch commit chứa bao nhiêu record và bao nhiêu byte?
- p95/p99 latency thay đổi ra sao khi tải tăng?
- Lỗi I/O, force failure và lock timeout có tăng cùng latency không?

Không dùng một metric duy nhất để trả lời mọi câu hỏi. Tổng latency giúp đánh giá trải nghiệm caller; metric từng giai đoạn giúp xác định nguyên nhân.

## 2. Phân rã latency của một request

Một write request có thể đi qua các giai đoạn:

~~~text
Request arrives
      |
      v
Queue wait
      |
      v
Lock wait
      |
      v
Encode / validate
      |
      v
File write
      |
      v
Force / sync
      |
      v
Commit bookkeeping
      |
      v
ACK caller
~~~

Latency end-to-end là thời gian từ khi request được nhận đến khi caller nhận kết quả. Các stage timer là những khoảng con của luồng xử lý. Một số stage có thể chạy song song hoặc chồng lấn; không cộng tất cả histogram stage để suy ra end-to-end latency.

Với read request, có thể đo queue wait, lock wait, file open/lookup, read call, decode và tổng thời gian trả kết quả. Với backup, cần đo thời gian pin snapshot, copy, verify và publish riêng.

## 3. Phân biệt latency, throughput và thời gian chờ

| Khái niệm | Đơn vị thường dùng | Ý nghĩa |
|---|---|---|
| Latency | ms hoặc s | Thời gian một request hoàn thành |
| Throughput | request/s hoặc byte/s | Lượng công việc hoàn thành trong một khoảng |
| Queue wait | ms hoặc s | Thời gian request chờ trước khi được xử lý |
| Lock wait | ms hoặc s | Thời gian thread chờ lấy khóa |
| Lock hold | ms hoặc s | Thời gian thread giữ khóa |
| I/O service time | ms hoặc s | Thời gian lời gọi read/write chạy |
| Sync time | ms hoặc s | Thời gian force hoặc durability operation |
| Queue depth | request hoặc byte | Công việc đang chờ |

Latency cao không nhất thiết đồng nghĩa storage chậm. Nếu queue wait hoặc lock wait tăng trong khi read/write service time ổn định, bottleneck có thể nằm ở contention hoặc năng lực xử lý của writer.

## 4. Dùng System.nanoTime để đo duration

Đo thời lượng trong cùng JVM bằng System.nanoTime():

~~~java
long started = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - started;
~~~

nanoTime cung cấp mốc thời gian đơn điệu phù hợp để đo khoảng cách giữa hai thời điểm. Không dùng System.currentTimeMillis() để đo latency vì wall clock có thể thay đổi do đồng bộ NTP, chỉnh giờ hoặc cấu hình hệ thống.

Chỉ dùng hiệu của hai giá trị nanoTime trong cùng tiến trình. Không ghi nanoTime vào file để so sánh giữa process hoặc sau restart. Nếu cần timestamp cho log, dùng Instant hoặc wall clock riêng; nếu cần duration, dùng nanoTime.

## 5. Đo bằng try/finally

Timer phải ghi nhận cả thành công lẫn thất bại:

~~~java
long started = System.nanoTime();
boolean success = false;
try {
    performRead();
    success = true;
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.readDuration.record(elapsed);
    if (success) {
        metrics.readSuccess.increment();
    } else {
        metrics.readFailure.increment();
    }
}
~~~

Không chỉ ghi timer khi operation thành công. Nếu lỗi chậm, timeout hoặc permission failure bị bỏ khỏi histogram, dashboard sẽ đánh giá latency tốt hơn thực tế.

Metric recording trong finally cần nhẹ, thread-safe và không ném exception làm che mất lỗi I/O gốc. Một hệ thống metrics bị lỗi không được làm thay đổi kết quả ghi dữ liệu.

## 6. Đặt ranh giới đo read

Đối với một read request, phân biệt:

1. Thời gian chờ queue trước khi worker nhận request.
2. Thời gian chờ lock nếu cần đồng bộ với writer hoặc recovery.
3. Thời gian mở channel hoặc resolve file nếu nằm trong đường đi request.
4. Thời gian gọi read, bao gồm các lần partial read.
5. Thời gian decode, checksum và validate record.
6. Tổng thời gian từ lúc nhận request đến khi trả kết quả.

Không cộng thời gian mở file vào read-call duration nếu mục tiêu là đo riêng syscall/channel I/O. Có thể đo open duration thành metric riêng và giữ request latency tổng để đánh giá tác động thực tế.

## 7. Ví dụ đo read loop và số byte

Ví dụ dưới đây đo tổng thời gian của read loop và tổng byte đã đọc:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ReadableByteChannel;

static long readFullyMeasured(
        ReadableByteChannel channel,
        ByteBuffer target,
        StorageMetrics metrics) throws IOException {

    long started = System.nanoTime();
    long bytesRead = 0;
    boolean success = false;
    try {
        while (target.hasRemaining()) {
            int count = channel.read(target);
            if (count < 0) {
                throw new EOFException("Record bị cắt");
            }
            if (count == 0) {
                throw new IOException("Read không tiến triển");
            }
            bytesRead += count;
        }
        success = true;
        return bytesRead;
    } finally {
        metrics.readLoopNanos.record(System.nanoTime() - started);
        metrics.readBytes.add(bytesRead);
        metrics.readOperations.increment();
        if (success) {
            metrics.readSuccess.increment();
        } else {
            metrics.readFailure.increment();
        }
    }
}
~~~

Đoạn code giả định StorageMetrics là adapter metrics do ứng dụng định nghĩa. Nó đo toàn bộ read loop, không phải từng lần channel.read. Nếu cần biết số lần gọi hoặc partial read, thêm counter cho read calls và short reads. Không gắn path, record ID hoặc transaction ID làm label metric.

## 8. Đo từng lần read và partial read

Để tìm provider hoặc workload gây nhiều partial read, đo từng lần gọi:

~~~java
long callStarted = System.nanoTime();
int count;
try {
    count = channel.read(buffer);
} finally {
    metrics.readCallNanos.record(System.nanoTime() - callStarted);
}

metrics.readCalls.increment();
if (count > 0) {
    metrics.readBytes.add(count);
    if (buffer.hasRemaining()) {
        metrics.partialReadCalls.increment();
    }
}
~~~

Trong ví dụ này, cần bảo đảm biến count chỉ được dùng sau khi lời gọi trả về thành công. Trong code thực tế có thể dùng cờ success hoặc xử lý lỗi riêng. Đếm partial read theo một định nghĩa thống nhất: ví dụ một lần read dương nhưng chưa lấp đầy buffer yêu cầu.

Partial read không phải lỗi. Counter này giúp hiểu đặc điểm I/O và xác minh read loop có hoạt động đúng.

## 9. Đặt ranh giới đo write

Write request có thể gồm:

- Queue wait.
- Lock wait.
- Encode và checksum.
- Các lần FileChannel.write.
- Force file.
- Cập nhật journal/manifest.
- ACK caller.

Đo write loop và force riêng. Nếu chỉ đo toàn bộ write method, force chậm có thể bị nhầm thành write chậm. Nếu group commit được dùng, một lần force có thể phục vụ nhiều request; phải ghi batch size để diễn giải đúng chi phí trên mỗi request.

## 10. Ví dụ đo write loop

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static long writeFullyMeasured(
        FileChannel channel,
        ByteBuffer source,
        long position,
        StorageMetrics metrics) throws IOException {

    long started = System.nanoTime();
    long bytesWritten = 0;
    boolean success = false;
    try {
        while (source.hasRemaining()) {
            int count = channel.write(source, position);
            if (count < 0) {
                throw new IOException("Write trả về giá trị âm");
            }
            if (count == 0) {
                throw new IOException("Write không tiến triển");
            }
            position += count;
            bytesWritten += count;
        }
        success = true;
        return position;
    } finally {
        metrics.writeLoopNanos.record(System.nanoTime() - started);
        metrics.writeBytes.add(bytesWritten);
        metrics.writeOperations.increment();
        if (success) {
            metrics.writeSuccess.increment();
        } else {
            metrics.writeFailure.increment();
        }
    }
}
~~~

Đây là positional write. Nếu dùng channel position chung, phải bảo đảm một writer sở hữu channel hoặc có synchronization. Nếu write lỗi sau khi ghi một phần, metric bytesWritten cho biết lượng byte mà các lần write đã báo thành công; nó không chứng minh các byte đó đã durable.

## 11. Đo force riêng

Force là một ranh giới quan trọng với durability. Đo thời gian force và kết quả thành công/thất bại:

~~~java
static void forceMeasured(
        FileChannel channel,
        boolean metadata,
        StorageMetrics metrics) throws IOException {

    long started = System.nanoTime();
    boolean success = false;
    try {
        channel.force(metadata);
        success = true;
    } finally {
        metrics.forceNanos.record(System.nanoTime() - started);
        metrics.forceCalls.increment();
        if (success) {
            metrics.forceSuccess.increment();
        } else {
            metrics.forceFailure.increment();
        }
    }
}
~~~

force(true) yêu cầu đồng bộ nội dung và metadata của file theo hợp đồng FileChannel. force(false) chỉ yêu cầu đồng bộ nội dung; chọn chế độ theo durability policy. Metric nên ghi mode bằng label có cardinality thấp, chẳng hạn metadata=true/false.

Force duration có thể biến động mạnh theo filesystem, cache, thiết bị, lượng byte và các request khác đang chờ. Một giá trị trung bình thấp không loại trừ p99 rất cao.

## 12. Đo thời gian chờ và giữ khóa riêng

Lock wait là thời gian từ lúc bắt đầu yêu cầu lock đến lúc lấy được lock. Lock hold là thời gian từ khi lấy được lock đến khi release.

Hai metric này trả lời hai câu hỏi khác nhau:

- Wait cao: contention, critical section dài hoặc quá nhiều worker tranh cùng lock.
- Hold cao: code giữ lock quá lâu, làm các thread khác chờ.

Không gộp hai khoảng này thành một lock duration duy nhất. Nếu lock được lấy trước I/O và giữ xuyên suốt force, hold time sẽ bao gồm I/O và sync; cần xem đó là thiết kế chủ ý hay critical section đang quá rộng.

## 13. Ví dụ đo FileLock wait và hold

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runWithMeasuredLock(
        Path lockPath,
        StorageMetrics metrics,
        RunnableWithIo action) throws IOException {

    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        long waitStarted = System.nanoTime();
        final FileLock lock;
        try {
            lock = channel.lock();
        } catch (IOException | RuntimeException acquisitionFailure) {
            metrics.lockWaitFailureNanos.record(
                    System.nanoTime() - waitStarted);
            metrics.lockAcquisitionFailure.increment();
            throw acquisitionFailure;
        }
        long acquiredAt = System.nanoTime();
        metrics.lockWaitNanos.record(acquiredAt - waitStarted);

        try (lock) {
            action.run();
        } finally {
            metrics.lockHoldNanos.record(System.nanoTime() - acquiredAt);
        }
    }
}

@FunctionalInterface
interface RunnableWithIo {
    void run() throws IOException;
}
~~~

Ví dụ đo thời gian chờ lấy lock và thời gian từ lúc lấy được lock đến khi scope kết thúc. Nó giả định không có code nào release lock sớm bên trong action. Nếu channel.lock() ném IOException hoặc lỗi runtime trước khi lấy được lock, ví dụ ghi lock wait failure và acquisition failure riêng; không ghi lần đó thành acquisition thành công. Ví dụ dùng try-with-resources với biến resource có sẵn, yêu cầu Java 9 trở lên.

FileLock là advisory trên nhiều nền tảng: mọi process phải tuân theo cùng protocol. Đo wait time không chứng minh lock có semantics đúng trên network filesystem.

## 14. Đo tryLock và lock timeout

Với tryLock, tổng thời gian chờ bao gồm các lần thử và khoảng backoff:

~~~text
start wait
  |
  +--> tryLock -> unavailable -> backoff
  |
  +--> tryLock -> unavailable -> backoff
  |
  +--> tryLock -> acquired
  |
record wait duration and attempts
~~~

Ghi cả:

- Tổng lock wait duration.
- Số lần thử.
- Acquisition success/failure.
- Timeout count.
- Lock hold duration.

Không spin liên tục khi lock bận. Dùng backoff có giới hạn hoặc API lock blocking theo policy. Timeout cần được tính bằng nanoTime deadline để không bị ảnh hưởng bởi wall-clock adjustment.

## 15. Đo queue wait

Ghi thời điểm enqueue và tính duration khi worker lấy request:

~~~java
record QueuedWrite(WriteRequest request, long enqueuedAtNanos) {}

static QueuedWrite enqueue(WriteRequest request) {
    return new QueuedWrite(request, System.nanoTime());
}

static void onDequeued(QueuedWrite queued, StorageMetrics metrics) {
    long wait = System.nanoTime() - queued.enqueuedAtNanos();
    metrics.queueWaitNanos.record(wait);
}
~~~

Ví dụ dùng record, yêu cầu Java 16 trở lên; với phiên bản cũ hơn có thể dùng class immutable. Giá trị nanoTime chỉ dùng trong cùng JVM. Không serialize enqueuedAtNanos vào disk hoặc truyền qua host khác để so sánh. Nếu request đi qua IPC, mỗi process cần đo stage duration tại nơi nó sở hữu.

Queue wait tăng trong khi write/force time ổn định thường cho thấy producer nhanh hơn writer hoặc worker concurrency bị giới hạn.

## 16. Histogram và percentile

Latency thường có phân phối lệch: phần lớn request nhanh nhưng một số ít request rất chậm. Average không mô tả được tail latency.

| Thống kê | Cách đọc |
|---|---|
| p50 | Một nửa request hoàn thành không lâu hơn giá trị này |
| p90 | 90% request không lâu hơn giá trị này |
| p95 | 95% request không lâu hơn giá trị này |
| p99 | 99% request không lâu hơn giá trị này |
| p99.9 | Phần tail rất chậm |
| max | Trường hợp chậm nhất trong cửa sổ |

Histogram giữ phân phối theo bucket để tính percentile gần đúng. Bucket cần đủ chi tiết quanh SLA và tail quan tâm. Histogram cumulative của hệ thống metrics thường có bucket tăng dần; không cộng percentile của các instance để tính percentile toàn hệ thống.

## 17. Vì sao average dễ gây hiểu nhầm?

Giả sử 990 request mất 2 ms và 10 request mất 500 ms. Average có thể trông khá thấp, nhưng một nhóm caller vẫn gặp latency rất cao. Nếu chỉ nhìn average, tail latency bị che khuất.

Theo dõi ít nhất p50, p95 và p99 cho read, write, force, lock wait và end-to-end request. Với hệ thống ít traffic, p99 trong cửa sổ ngắn có thể không ổn định; kết hợp histogram dài hơn, số mẫu và max.

Không so sánh percentile của hai cửa sổ có số mẫu quá khác nhau mà không xem count.

## 18. Ví dụ histogram đơn giản bằng Java

Ví dụ sau dùng bucket cố định, phù hợp minh họa cách ghi duration mà không giữ từng sample:

~~~java
import java.util.concurrent.atomic.LongAccumulator;
import java.util.concurrent.atomic.LongAdder;

final class NanoHistogram {
    private static final long[] UPPER_BOUNDS = {
            10_000L,
            50_000L,
            100_000L,
            500_000L,
            1_000_000L,
            5_000_000L,
            10_000_000L,
            50_000_000L,
            100_000_000L,
            500_000_000L,
            1_000_000_000L,
            Long.MAX_VALUE
    };

    private final LongAdder[] buckets =
            new LongAdder[UPPER_BOUNDS.length];
    private final LongAdder count = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();
    private final LongAccumulator maxNanos =
            new LongAccumulator(Long::max, 0L);

    NanoHistogram() {
        for (int i = 0; i < buckets.length; i++) {
            buckets[i] = new LongAdder();
        }
    }

    void record(long durationNanos) {
        long value = Math.max(0L, durationNanos);
        count.increment();
        totalNanos.add(value);
        maxNanos.accumulate(value);

        for (int i = 0; i < UPPER_BOUNDS.length; i++) {
            if (value <= UPPER_BOUNDS[i]) {
                buckets[i].increment();
                return;
            }
        }
    }

    long count() {
        return count.sum();
    }

    long totalNanos() {
        return totalNanos.sum();
    }

    long maxNanos() {
        return maxNanos.get();
    }

    long[] bucketCounts() {
        long[] result = new long[buckets.length];
        for (int i = 0; i < buckets.length; i++) {
            result[i] = buckets[i].sum();
        }
        return result;
    }
}
~~~

Các bucket trong ví dụ là bucket rời: mỗi sample chỉ tăng một bucket đầu tiên có upper bound bao phủ nó. Bucket cuối cùng là overflow bucket. Nếu export theo định dạng histogram cumulative như Prometheus, adapter phải cộng dồn bucket rời theo thứ tự trước khi export; không gửi trực tiếp mảng bucket rời dưới dạng cumulative. Snapshot các LongAdder trong lúc ghi đồng thời không phải một ảnh chụp transactionally consistent; đây là trade-off thường chấp nhận cho telemetry. Production nên dùng thư viện metrics đã được kiểm chứng hoặc adapter tương đương, thay vì tự xây toàn bộ registry, export và percentile calculation.

## 19. Chọn bucket theo SLA

Bucket nên bao phủ:

- Vùng latency bình thường.
- Mốc mục tiêu p95/p99.
- Vùng gần timeout.
- Các trường hợp chậm bất thường.

Ví dụ nếu SLA write p99 là 100 ms, cần bucket chi tiết quanh 50–200 ms. Bucket chỉ có 1 ms, 1 s và 10 s sẽ không giúp chẩn đoán gần SLA.

Đừng dùng cùng một bucket layout cho mọi metric nếu read, force và lock wait có scale rất khác nhau. Chọn bucket theo đơn vị và phân phối dự kiến, rồi điều chỉnh bằng dữ liệu thật.

## 20. Metric names và units

Tên metric nên thể hiện operation và đơn vị:

| Metric gợi ý | Type | Ý nghĩa |
|---|---|---|
| storage_read_duration_seconds | Histogram | Thời gian read request hoặc read loop |
| storage_read_call_duration_seconds | Histogram | Thời gian một lần channel.read |
| storage_read_bytes_total | Counter | Tổng byte đọc thành công |
| storage_write_duration_seconds | Histogram | Thời gian write loop |
| storage_write_bytes_total | Counter | Tổng byte đã được write call chấp nhận |
| storage_force_duration_seconds | Histogram | Thời gian force |
| storage_force_failures_total | Counter | Số lần force thất bại |
| storage_lock_wait_seconds | Histogram | Thời gian chờ lấy lock |
| storage_lock_hold_seconds | Histogram | Thời gian giữ lock |
| storage_lock_acquisition_failures_total | Counter | Số lần lấy lock thất bại hoặc bị gián đoạn |
| storage_queue_wait_seconds | Histogram | Thời gian request chờ queue |
| storage_queue_depth | Gauge | Số request đang chờ |
| storage_queue_bytes | Gauge | Tổng byte đang chờ |
| storage_partial_reads_total | Counter | Số lần read trả một phần |
| storage_partial_writes_total | Counter | Số lần write tiêu thụ một phần buffer |

Với hệ thống Prometheus, duration thường được export theo giây; bên trong ứng dụng có thể ghi nanosecond rồi chuyển đổi ở adapter. Không trộn ms và seconds trong cùng metric.

## 21. Đếm bytes và operations cùng latency

Latency mà không có kích thước dữ liệu có thể gây hiểu nhầm. Một lần ghi 100 byte và một lần ghi 20 MiB có profile khác nhau.

Theo dõi:

- Operations per second.
- Bytes per second.
- Average bytes per operation.
- Batch records và batch bytes.
- Read/write calls per logical request.
- Force calls per committed request.
- Partial read/write ratio.

Có thể tính throughput từ counter tăng theo thời gian. Khi so sánh hai cửa sổ, dùng cùng đơn vị và lưu ý counter reset khi process restart.

## 22. Đo group commit đúng cách

Trong group commit, nhiều request chia sẻ một lần force:

~~~text
Request A ----\
Request B -----+--> Batch write --> force once --> ACK A, B, C
Request C ----/
~~~

Đo:

- Số request trong batch.
- Tổng byte của batch.
- Write duration của batch.
- Force duration của batch.
- Queue wait từng request.
- End-to-end latency từng request.
- Số request ACK sau force thành công.

Không gán một force duration như thể mỗi request đã thực hiện một force riêng. Có thể tính amortized sync cost để phân tích, nhưng phải giữ metric force call thực tế riêng biệt.

## 23. Đo lock wait theo loại khóa

Store có thể có nhiều khóa:

- Store-wide writer lock.
- Per-segment lock.
- Snapshot pin/retention lock.
- Recovery lock.
- Index update lock.

Gắn label lock_type có tập giá trị hữu hạn. Không dùng lock file path đầy đủ hoặc transaction ID làm label vì số lượng label sẽ tăng theo thời gian.

Nếu lock wait tăng chỉ ở recovery lock, vấn đề khác với writer lock. Dashboard nên phân biệt operation/lock class nhưng giữ cardinality thấp.

## 24. Đo critical section và phát hiện giữ khóa quá lâu

Ngoài lock hold histogram, có thể ghi cảnh báo khi hold vượt ngưỡng. Log chẩn đoán nên có:

- Lock type.
- Duration.
- Operation class.
- Process instance ID.
- Thread name hoặc thread ID trong log, không phải metric label.
- Correlation ID được sampling nếu cần.

Không log mỗi lần lock thành công ở tải cao. Có thể log các lần vượt ngưỡng hoặc sample một tỷ lệ nhỏ. Khi cần tìm thread giữ khóa, dùng Java Flight Recorder hoặc thread dump để xác định stack.

## 25. Đo queue depth và backpressure

Queue wait và queue depth phải được xem cùng nhau:

- Queue depth tăng, queue wait tăng: writer không theo kịp producer.
- Queue depth thấp nhưng lock wait cao: contention có thể xảy ra sau dequeue.
- Queue depth thấp, force time cao: storage sync có thể là nút thắt.
- Queue depth tăng cùng batch size: batching có thể hấp thụ burst, nhưng cần kiểm tra p99.

Giới hạn queue theo count và bytes. Khi queue đầy, đếm reject/block/timeout và ghi latency chờ producer nếu API có backpressure.

## 26. Đo encode, checksum và decode

CPU có thể là nút thắt dù I/O duration thấp. Tách các stage:

- Encode payload.
- Serialize header/length.
- Compute checksum.
- Compress/encrypt.
- Decode và validate.

Nếu write latency tổng cao nhưng FileChannel write và force thấp, kiểm tra encode/checksum hoặc queue wait. Không gán mọi chậm trễ cho disk chỉ vì module đang lưu trữ dữ liệu.

## 27. Phân biệt application latency và device latency

Timer quanh FileChannel.read/write đo thời gian lời gọi Java trả về. Nó không phải phép đo trực tiếp thời gian thiết bị vật lý xử lý từng request.

Kernel cache, page cache, filesystem journaling, writeback, remote filesystem và device queue đều ảnh hưởng kết quả. force thường chờ một phần công việc được đẩy xuống storage theo contract, nhưng chi tiết phụ thuộc provider và nền tảng.

Kết hợp metrics ứng dụng với:

- OS disk utilization và queue depth.
- IOPS và throughput của volume.
- Filesystem errors.
- CPU, GC pause và thread scheduling.
- Network latency nếu dùng remote filesystem.
- Java Flight Recorder để quan sát thread/blocking.

## 28. Correlation và tracing

Khi một request đi qua nhiều stage, trace hoặc structured log có thể liên kết:

~~~text
request received
queue entered / dequeued
lock requested / acquired
write started / completed
force started / completed
commit recorded
ACK sent
~~~

Không cần tạo một span riêng cho từng syscall ở mọi workload. Có thể tạo span cho request và event cho stage quan trọng, hoặc sample các request chậm. Dùng correlation ID trong trace/log, không dùng làm label metric.

## 29. Cardinality và dữ liệu nhạy cảm

Metric labels phải có tập giá trị hữu hạn. Tránh label:

- Absolute file path.
- User ID hoặc customer ID.
- Transaction ID.
- Record key.
- Request UUID.
- Exception message nguyên văn.

Các giá trị này làm cardinality tăng nhanh và có thể làm lộ thông tin. Dùng operation type, result class, lock type, storage tier hoặc format version với số lượng giới hạn.

## 30. Overhead của instrumentation

Đo lường cũng tiêu tốn CPU và memory. Để hạn chế overhead:

- Dùng histogram/counter thread-safe có chi phí thấp.
- Tránh cấp phát object cho mỗi syscall nếu không cần.
- Không log mọi operation ở tải cao.
- Sample tracing và log chi tiết.
- Không tính percentile trên từng request trong hot path.
- Export metrics theo chu kỳ ở thread riêng.
- Đo overhead khi bật và tắt instrumentation.

Không hy sinh tính đúng của durability để giảm overhead metrics. Nếu telemetry ghi lỗi, operation I/O vẫn phải trả đúng kết quả gốc.

## 31. Đặt alert theo SLO và baseline

Alert nên kết hợp latency với error rate và saturation:

| Tín hiệu | Có thể chỉ ra |
|---|---|
| Read p99 tăng, read error tăng | Filesystem/source file có vấn đề |
| Write p99 tăng, force p99 ổn định | Queue, lock, encode hoặc write path |
| Force p99 tăng | Storage sync, filesystem hoặc device pressure |
| Lock wait p99 tăng, hold p99 tăng | Critical section kéo dài |
| Queue depth và queue wait tăng | Writer không theo kịp producer |
| Force failure tăng | Durability risk, cần cảnh báo ưu tiên cao |
| Bytes/s giảm trong khi queue tăng | Throughput bottleneck |

Ngưỡng cụ thể phải dựa trên SLO, baseline và môi trường. Tránh alert chỉ vì một sample max cao; dùng cửa sổ, số mẫu tối thiểu và thời gian duy trì để giảm false positive.

## 32. Quy trình chẩn đoán một đợt chậm

1. Xác định operation nào có end-to-end p95/p99 tăng.
2. So sánh queue wait, lock wait, read/write và force duration.
3. Kiểm tra throughput, bytes/op, batch size và queue depth.
4. Xem error counters, timeout và force failure.
5. Đối chiếu CPU, GC, thread dump/JFR và OS storage metrics.
6. Phân tách theo storage tier hoặc filesystem class nếu có nhiều backend.
7. Kiểm tra thay đổi gần đây: batch policy, segment size, backup, compaction hoặc retention.
8. Thực hiện benchmark có kiểm soát trước khi thay đổi cấu hình.

Không tăng thread count ngay khi latency tăng. Nếu bottleneck là force hoặc lock, thêm thread có thể làm contention nặng hơn.

## 33. Dashboard vận hành đề xuất

Một dashboard có thể chia thành bốn nhóm:

**Request experience:** end-to-end read/write latency p50/p95/p99, error rate, timeout và ACK rate.

**I/O stages:** read/write call duration, force duration, bytes/op, operations/s, partial I/O count.

**Contention and queues:** lock wait/hold, queue depth/bytes, queue wait, rejected requests, batch size.

**Storage health:** disk utilization, IOPS, throughput, filesystem errors, free space, backup/compaction activity.

Hiển thị count cùng percentile để người vận hành biết mẫu đủ lớn hay chưa. Dùng cùng time range và timezone cho dashboard/trace.

## 34. Kiểm thử instrumentation

Các test nên xác minh:

1. Timer được ghi khi operation thành công.
2. Timer cũng được ghi khi operation ném IOException.
3. Bytes chỉ tăng theo số byte operation báo đã xử lý.
4. Partial read/write counter tăng đúng định nghĩa.
5. Force success và failure có counter riêng.
6. Lock wait và lock hold đo hai khoảng khác nhau.
7. Queue wait dùng nanoTime trong cùng process.
8. Metric recording failure không che exception I/O gốc.
9. Histogram bucket tăng đúng bucket.
10. Snapshot histogram không làm block writer đáng kể.
11. Labels không chứa path hoặc transaction ID.
12. Group commit ghi một force call cho batch, không nhân bản số lần force theo request.
13. Clock wall-time adjustment không làm duration âm.
14. Instrumentation overhead được benchmark ở tải đại diện.

## 35. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng currentTimeMillis để đo duration | Wall clock thay đổi làm sai số | Dùng nanoTime |
| Chỉ đo tổng request latency | Không xác định được stage chậm | Đo queue, lock, I/O, force riêng |
| Gộp write và force | Nhầm sync chậm thành write chậm | Tách timer |
| Chỉ ghi timer khi thành công | Bỏ qua lỗi chậm | Ghi trong finally |
| Chỉ xem average | Che khuất tail latency | Histogram và p95/p99 |
| Cộng percentile của các instance | Kết quả sai | Merge histogram bucket hoặc dùng backend hỗ trợ |
| Không đếm byte | So sánh operation khác kích thước | Đo bytes/op và throughput |
| Gắn path/transaction ID làm label | Cardinality bùng nổ và lộ dữ liệu | Dùng label hữu hạn |
| Ghi log mọi syscall | Tạo tải và noise | Metrics, sampling và slow-operation log |
| Xem timer FileChannel là device latency | Chẩn đoán sai tầng | Kết hợp OS/JFR/storage metrics |
| Coi force failure chỉ là latency | Bỏ qua durability risk | Alert riêng cho force failure |

## 36. Checklist triển khai

- [ ] Dùng System.nanoTime cho duration.
- [ ] Đo end-to-end latency và từng stage.
- [ ] Đo read loop, write loop và force riêng.
- [ ] Đếm operations, bytes và partial I/O.
- [ ] Đo lock wait và lock hold riêng.
- [ ] Đo queue wait, queue depth và queued bytes.
- [ ] Ghi timer cả khi operation thất bại.
- [ ] Dùng histogram và theo dõi p50/p95/p99.
- [ ] Gắn đơn vị rõ ràng trong metric name.
- [ ] Giữ metric labels có cardinality thấp.
- [ ] Tách batch force count khỏi request count.
- [ ] Kết hợp app metrics với OS/JFR/storage metrics.
- [ ] Đặt alert theo SLO và error/saturation signals.
- [ ] Kiểm thử overhead và metric correctness.

## 37. Tự kiểm tra

1. Vì sao System.nanoTime phù hợp để đo duration hơn currentTimeMillis?
2. Queue wait khác lock wait như thế nào?
3. Vì sao phải đo force riêng khỏi write loop?
4. Lock wait và lock hold giúp phát hiện hai vấn đề khác nhau nào?
5. Vì sao average latency có thể che p99?
6. Histogram giúp tổng hợp percentile ra sao?
7. Vì sao không nên dùng file path hoặc transaction ID làm metric label?
8. Group commit làm thay đổi cách diễn giải force duration như thế nào?
9. Timer quanh FileChannel.read có phải device latency không?
10. Nên kết hợp application metrics với tín hiệu hệ điều hành nào khi chẩn đoán?

Đo vận hành tốt phải tách thời gian request chờ queue, chờ khóa, đọc/ghi và đồng bộ; đồng thời giữ latency end-to-end để đánh giá trải nghiệm caller. Dùng nanoTime cho duration, histogram cho tail latency, counter cho bytes/operations/errors và label có cardinality thấp. Khi latency tăng, đối chiếu các stage với queue, contention, batch size và tín hiệu storage của hệ điều hành để tìm đúng nút thắt.
