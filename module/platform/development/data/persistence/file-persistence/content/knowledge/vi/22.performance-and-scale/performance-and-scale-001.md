# Đo độ trễ, thông lượng và số thao tác đọc ghi

## Mục tiêu của bài học

Một hệ thống lưu trữ bằng tệp có thể chạy đúng nhưng vẫn chậm khi số record, số reader hoặc tốc độ ghi tăng lên. Muốn cải thiện hiệu năng, trước hết cần đo đúng. Một con số thời gian trung bình hoặc số byte mỗi giây thường không đủ để giải thích người dùng đang chờ ở đâu, writer bị nghẽn vì force hay reader thực hiện quá nhiều lần đọc nhỏ.

Ba nhóm chỉ số nền tảng là:

- **Độ trễ (latency):** thời gian một thao tác hoặc một yêu cầu hoàn tất.
- **Thông lượng (throughput):** số thao tác hoặc lượng dữ liệu hoàn tất trong một đơn vị thời gian.
- **Số thao tác đọc ghi (I/O operation counts):** số yêu cầu logic, số lời gọi I/O ở tầng ứng dụng và số hoạt động I/O mà hệ điều hành/thiết bị thực sự thực hiện.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, cần đo các đường đi qua Path, Files, FileChannel, buffer, checksum, index, lock, append, force và recovery. Đo lường phải gắn với workload thực tế, có thể lặp lại và không làm thay đổi dữ liệu chỉ vì đang quan sát.

Bài học này trình bày cách định nghĩa metric, đo latency theo percentile, tính throughput, đếm read/write, tách thời gian chờ lock và force, xây benchmark và diễn giải kết quả.

## 1. Đo để trả lời câu hỏi nào?

Trước khi thêm counter hoặc chạy benchmark, hãy viết rõ câu hỏi cần trả lời:

- Một lần lookup key mất bao lâu?
- p99 latency tăng khi có nhiều reader hay khi writer force?
- Một request đọc tạo ra bao nhiêu lần FileChannel.read?
- Một record append gây bao nhiêu byte ghi và bao nhiêu lần force?
- Throughput giảm ở mức concurrency nào?
- Thời gian chờ lock chiếm bao nhiêu phần trăm latency?
- Đọc ngẫu nhiên có chậm hơn đọc tuần tự bao nhiêu?
- Index có giảm số lần đọc data file không?
- Group commit cải thiện throughput nhưng làm p99 commit latency thay đổi thế nào?
- Sau khi cache nóng, số byte đọc từ thiết bị có giảm hay chỉ số lần gọi Java API không đổi?

Một metric chỉ hữu ích khi gắn với câu hỏi và quyết định kỹ thuật. Không thu thập hàng trăm số liệu mà không biết chúng sẽ dùng để đánh giá điều gì.

## 2. Phân biệt latency, throughput và I/O count

| Nhóm | Đơn vị thường dùng | Câu hỏi |
|---|---|---|
| Latency | ns, µs, ms | Một thao tác mất bao lâu? |
| Throughput | ops/s, records/s, MiB/s | Hệ thống hoàn tất bao nhiêu việc? |
| Logical I/O count | request, record lookup, append | Ứng dụng yêu cầu bao nhiêu thao tác? |
| Java I/O call count | read/write calls, force calls | Code gọi API bao nhiêu lần? |
| OS/device I/O | syscalls, block requests, IOPS | Hệ điều hành và thiết bị thực hiện bao nhiêu I/O? |
| Amplification | calls/op, bytes/op | Một thao tác logic gây ra bao nhiêu công việc bên dưới? |

Không cộng các loại count khác tầng vào cùng một chỉ số. Một logical read có thể dùng nhiều FileChannel.read; một lần FileChannel.read có thể được phục vụ từ page cache mà không phát sinh I/O thiết bị.

## 3. Định nghĩa đơn vị đo trước khi đếm

Một thao tác logic cần có định nghĩa ổn định. Ví dụ:

- Lookup: một yêu cầu tìm một key và trả về record hoặc not-found.
- Append: một record được chấp nhận vào log.
- Transaction: một nhóm thay đổi được commit cùng nhau.
- Batch: một nhóm record được xử lý theo một lần submit.
- Recovery: một lần startup scan hoặc replay một phạm vi log.

Nếu một API lookup nội bộ gọi ba segment reader, hãy đếm một logical lookup và ba segment probes. Nếu không định nghĩa tầng này, so sánh giữa hai phiên bản có thể gây hiểu nhầm vì cách chia nhỏ helper đã thay đổi.

Nên đặt tên metric có cả đơn vị, chẳng hạn logical_lookup_total, filechannel_read_calls_total, bytes_read_total và force_calls_total.

## 4. Độ trễ cần được đo theo phân phối

Không chỉ báo cáo latency trung bình. Một hệ thống có thể có phần lớn request hoàn tất rất nhanh nhưng một số request bị chậm do lock contention, page fault, GC, force hoặc scan lớn.

Các percentile thường dùng:

| Chỉ số | Ý nghĩa |
|---|---|
| p50 | Một nửa thao tác hoàn tất không chậm hơn giá trị này |
| p90 | 90% thao tác hoàn tất không chậm hơn giá trị này |
| p95 | 95% thao tác hoàn tất không chậm hơn giá trị này |
| p99 | 99% thao tác hoàn tất không chậm hơn giá trị này |
| p99.9 | Nhìn rõ hơn phần đuôi rất chậm |
| max | Giá trị lớn nhất quan sát được trong cửa sổ đo |

Ví dụ minh họa:

| Metric | Giá trị |
|---|---:|
| p50 lookup | 0,4 ms |
| p95 lookup | 2,8 ms |
| p99 lookup | 24 ms |
| max lookup | 190 ms |

p50 thấp nhưng p99 cao có thể cho thấy một nhóm request bị chờ lock, cache miss hoặc I/O chậm. Đây là tín hiệu cần phân tích tail latency thay vì chỉ tối ưu đường đi trung bình.

## 5. Vì sao average có thể che giấu vấn đề?

Giả sử 99 request mất 1 ms và một request mất 1.000 ms. Trung bình là khoảng 11 ms. Con số này không cho thấy phần lớn request rất nhanh nhưng một request bị treo một giây.

Ngoài ra, percentile không thể được tính chính xác bằng cách lấy trung bình percentile của nhiều worker hoặc nhiều cửa sổ. Để có percentile toàn cục, cần merge histogram tương thích hoặc tính trên tập quan sát phù hợp.

Khi báo cáo, ghi rõ:

- Số mẫu.
- Cửa sổ đo.
- Phạm vi request.
- Cách tính histogram/percentile.
- Có loại bỏ warm-up hay lỗi timeout không.

Nếu chỉ có vài chục mẫu, p99 gần như không ổn định. Cần đủ mẫu để percentile cao có ý nghĩa.

## 6. Đo thời gian bằng đồng hồ đơn điệu

Trong Java, dùng System.nanoTime() để đo khoảng thời gian. Không dùng System.currentTimeMillis() để tính duration vì đồng hồ hệ thống có thể được điều chỉnh.

Mẫu cơ bản:

~~~java
long started = System.nanoTime();
try {
    performLookup();
} finally {
    long elapsed = System.nanoTime() - started;
    metrics.recordLatency(elapsed);
}
~~~

Đặt điểm bắt đầu và kết thúc quanh đúng phạm vi muốn đo. Nếu đo API end-to-end, latency cần bao gồm queue wait, lock wait, I/O và decode. Nếu muốn tìm nguyên nhân, đo thêm các đoạn con.

Không dùng thời gian bắt đầu ở một thread rồi trừ timestamp lấy từ một đồng hồ không cùng miền. nanoTime phù hợp cho duration trong một process; không dùng giá trị nanoTime làm timestamp lưu bền vững hoặc so sánh giữa các process/máy.

## 7. Đo latency end-to-end và latency từng giai đoạn

Một lookup có thể gồm:

~~~text
Request arrives
    |
    v
Queue wait
    |
    v
Acquire lock
    |
    v
Read index
    |
    v
Read data
    |
    v
Decode + checksum
    |
    v
Return result
~~~

Nên có một histogram cho end-to-end lookup và các histogram cho giai đoạn quan trọng:

- queue_wait
- lock_wait
- index_read
- data_read
- decode
- checksum
- total_lookup

Không cộng percentile của các giai đoạn để suy ra percentile end-to-end. p99 của queue wait và p99 của data read có thể thuộc các request khác nhau. Đo trực tiếp end-to-end cho từng request, đồng thời dùng giai đoạn con để tìm nguyên nhân.

## 8. Đo lock wait riêng với lock hold time

Khóa có thể làm latency tăng ngay cả khi I/O rất nhanh. Đo hai khoảng khác nhau:

- Lock wait: từ lúc bắt đầu yêu cầu khóa đến khi lấy được khóa.
- Lock hold: từ lúc lấy được khóa đến lúc nhả khóa.

Ví dụ:

~~~java
long waitStarted = System.nanoTime();
lock.lock();
long acquiredAt = System.nanoTime();

metrics.recordLockWait(acquiredAt - waitStarted);
try {
    performCriticalSection();
} finally {
    metrics.recordLockHold(System.nanoTime() - acquiredAt);
    lock.unlock();
}
~~~

Nếu lock wait cao nhưng hold thấp, có nhiều contender hoặc concurrency policy quá hạn chế. Nếu hold cao, cần xem code bên trong critical section có scan, force hoặc encode lớn không.

Đối với FileLock, đo cả thời gian chờ acquire và thời gian giữ lock. Không lấy mẫu bằng cách bỏ qua lock vì điều đó thay đổi semantics của workload.

## 9. Đo force/fsync riêng

Trong storage bền vững, force thường ảnh hưởng lớn tới commit latency. Đừng gộp force vào một chỉ số write chung.

Nên đếm:

- Số lần FileChannel.force.
- Tổng thời gian force.
- p50/p95/p99 force latency.
- Số byte được ghi trước mỗi force.
- Số record/transaction được bao phủ bởi một force.
- Số lần force thất bại.

Ví dụ:

~~~java
long started = System.nanoTime();
channel.force(true);
metrics.recordForce(System.nanoTime() - started);
~~~

force(true) yêu cầu đồng bộ nội dung và metadata file theo khả năng của provider. Nó không đồng nghĩa một cách portable với việc mọi directory entry hoặc mọi file trong transaction đã được đồng bộ. Hãy đo và kiểm thử trên filesystem thực tế.

## 10. Throughput là số việc hoàn tất trong một khoảng thời gian

Công thức cơ bản:

\[
Throughput = \frac{CompletedOperations}{ElapsedTime}
\]

Nếu trong 30 giây hệ thống hoàn tất 150.000 lookup:

\[
Throughput = \frac{150000}{30} = 5000\ lookups/s
\]

Với dữ liệu, có thể báo cáo thêm:

\[
ByteThroughput = \frac{BytesReadOrWritten}{ElapsedTime}
\]

Không nhầm số request đã gửi với số request hoàn tất. Request còn trong queue hoặc bị timeout không phải throughput thành công.

## 11. Phân biệt throughput theo đơn vị

Một benchmark có thể báo cáo nhiều throughput:

- requests/s: số API request hoàn tất.
- records/s: số record đọc/ghi.
- transactions/s: số transaction commit.
- batches/s: số batch hoàn tất.
- MiB/s read/write: lượng byte ứng dụng xử lý.
- bytes/s device: lượng byte thiết bị thực sự đọc/ghi nếu có số liệu OS.

Một transaction chứa 100 record có thể tăng records/s mà transactions/s không đổi. Vì vậy cần báo cả đơn vị nghiệp vụ lẫn đơn vị I/O.

## 12. Little's Law giúp hiểu concurrency

Trong một hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- L là số request trung bình đang ở trong hệ thống.
- λ là throughput trung bình.
- W là thời gian trung bình một request ở trong hệ thống.

Ví dụ nếu throughput là 2.000 request/s và thời gian trung bình trong hệ thống là 5 ms:

\[
L = 2000 \times 0.005 = 10
\]

Trung bình có khoảng 10 request đang xử lý hoặc chờ. Little's Law hữu ích để kiểm tra tính nhất quán giữa concurrency, throughput và latency. Nó giả định hệ thống ổn định và các đại lượng dùng cùng phạm vi.

## 13. Đếm logical read và logical write

Logical read/write là yêu cầu ở tầng nghiệp vụ hoặc storage API:

- lookup(key)
- scan(range)
- append(record)
- replace(file)
- commit(transaction)

Ví dụ một request lookup có thể:

1. Tra Bloom filter.
2. Đọc sparse index.
3. Probe ba segment.
4. Đọc một data record.
5. Xác minh checksum.

Đó vẫn là một logical lookup, nhưng có nhiều thao tác con. Đếm logical operation giúp phát hiện một API thay đổi chi phí nội bộ theo thời gian.

## 14. Đếm Java I/O calls và bytes

Đếm số lần gọi FileChannel.read/write ở vị trí call site:

~~~java
int read = channel.read(buffer, position);
metrics.fileReadCalls.increment();

if (read > 0) {
    metrics.bytesRead.add(read);
}
~~~

Với write:

~~~java
int written = channel.write(buffer, position);
metrics.fileWriteCalls.increment();

if (written > 0) {
    metrics.bytesWritten.add(written);
}
~~~

Một lần gọi có thể đọc/ghi ít byte hơn yêu cầu. Nếu helper lặp đến khi buffer hết, hãy đếm mỗi lần gọi riêng và đồng thời đếm logical frame/record hoàn tất.

EOF trả về -1 không làm tăng bytesRead. Một lần read trả về 0 có thể không tiến triển; nếu xảy ra trong loop blocking, cần tránh busy-spin và xử lý theo semantics của channel.

## 15. Java API calls không phải device IOPS

FileChannel.read có thể được phục vụ từ OS page cache. FileChannel.write có thể chỉ làm dirty page trong cache; dữ liệu được ghi xuống thiết bị sau đó. force có thể kích hoạt flush, nhưng mapping cụ thể phụ thuộc OS, filesystem và thiết bị.

Vì vậy:

| Chỉ số | Có thể đo ở đâu? | Không chứng minh điều gì? |
|---|---|---|
| FileChannel.read calls | Instrument trong Java | Không chứng minh số lần đọc thiết bị |
| Bytes returned by read | Java wrapper | Không phải bytes từ ổ đĩa |
| Syscall count | OS tracing/monitor | Không nhất thiết là IOPS vật lý |
| Block I/O requests | OS/device metrics | Có thể được merge/split bởi stack I/O |
| Device IOPS | Công cụ hệ thống/thiết bị | Không cho biết logical request nào gây ra |

Khi cần biết IOPS thiết bị, dùng công cụ hệ điều hành phù hợp và đồng bộ cửa sổ đo với benchmark. Không đổi tên counter FileChannel thành disk_read_iops.

## 16. Đo operation amplification

Amplification mô tả số công việc tầng dưới trên mỗi thao tác logic.

Ví dụ:

\[
ReadCallAmplification =
\frac{FileChannelReadCalls}{LogicalLookups}
\]

\[
WriteCallAmplification =
\frac{FileChannelWriteCalls}{CommittedRecords}
\]

\[
ReadByteAmplification =
\frac{BytesRead}{UsefulPayloadBytesReturned}
\]

\[
ForcePerTransaction =
\frac{ForceCalls}{CommittedTransactions}
\]

Nếu một lookup tăng từ 1,2 lên 8 read calls sau khi số segment tăng, đây là dấu hiệu fan-out lookup hoặc index layout cần xem lại.

Amplification cao không luôn xấu. Một full scan có nhiều read calls nhưng throughput MiB/s tốt có thể hiệu quả. Cần đọc cùng latency, bytes và workload.

## 17. Đếm số lần mở file và metadata operations

Storage dạng tệp chịu chi phí từ cả data I/O và metadata operations:

- open/close channel.
- stat/readAttributes.
- exists checks.
- directory listing.
- create directories.
- move/rename.
- delete.
- lock acquire/release.

Một request có thể chậm do mở file nhiều lần dù số byte đọc nhỏ. Cache channel hoặc metadata có thể giảm overhead, nhưng phải xử lý file rotation, descriptor limit và invalidation.

Đếm open/close và metadata calls giúp phát hiện code path đang thực hiện quá nhiều thao tác nhỏ.

## 18. Đo kích thước thao tác

Số lần gọi không đủ. Hãy đo phân phối kích thước:

- Bytes mỗi read call.
- Bytes mỗi write call.
- Records mỗi batch.
- Bytes mỗi force interval.
- Số record mỗi transaction.
- Kích thước file/segment.
- Số index probes mỗi lookup.

Một triệu lần đọc 4 KiB khác với một triệu lần đọc 1 MiB. Báo cáo count cùng tổng byte và histogram kích thước.

## 19. Đếm cache hit và miss

Nếu storage có cache ở ứng dụng, đo:

- Cache lookup count.
- Cache hit count.
- Cache miss count.
- Eviction count.
- Cache load duration.
- Bytes/entries trong cache.
- Hit ratio.

\[
HitRatio = \frac{CacheHits}{CacheHits + CacheMisses}
\]

Hit ratio cao không tự chứng minh latency tốt. Cache có thể chứa dữ liệu nóng nhưng lock contention trong cache lại cao. Cần đo cache lookup latency và miss path riêng.

OS page cache là một lớp khác với application cache. Không cộng hit của hai lớp thành một hit ratio duy nhất.

## 20. Histogram không cần giữ từng mẫu trong heap

Một histogram có thể dùng các bucket theo khoảng latency. Ví dụ:

| Bucket upper bound | Ý nghĩa |
|---:|---|
| 1 µs | Rất nhanh |
| 10 µs | Nhanh |
| 100 µs | Dưới 0,1 ms |
| 1 ms | Dưới 1 ms |
| 10 ms | Dưới 10 ms |
| 100 ms | Dưới 100 ms |
| 1 s | Dưới 1 giây |
| Overflow | Lớn hơn bucket cuối |

Bucket càng hẹp thì percentile càng chính xác nhưng memory/cpu overhead càng cao. Histogram logarithmic thường cân bằng tốt cho latency trải qua nhiều bậc độ lớn.

Nếu dùng histogram dạng bucket, percentile là xấp xỉ theo biên bucket. Báo rõ độ phân giải. Nếu cần percentile chính xác hơn, dùng thư viện histogram đã được kiểm chứng và cấu hình phù hợp.

## 21. Java: bộ đếm tích lũy chi phí thấp

LongAdder phù hợp cho counter được cập nhật đồng thời từ nhiều thread. Snapshot của nhiều LongAdder không phải một giao dịch nhất quán tuyệt đối; phù hợp cho telemetry gần đúng, còn benchmark có thể dừng worker rồi chụp snapshot cuối.

~~~java
import java.util.concurrent.atomic.LongAdder;

final class IoCounters {
    final LongAdder logicalLookups = new LongAdder();
    final LongAdder logicalAppends = new LongAdder();

    final LongAdder fileReadCalls = new LongAdder();
    final LongAdder fileWriteCalls = new LongAdder();
    final LongAdder forceCalls = new LongAdder();

    final LongAdder bytesRead = new LongAdder();
    final LongAdder bytesWritten = new LongAdder();

    final LongAdder recordsRead = new LongAdder();
    final LongAdder recordsWritten = new LongAdder();

    void recordReadCall(int bytes) {
        fileReadCalls.increment();
        if (bytes > 0) {
            bytesRead.add(bytes);
        }
    }

    void recordWriteCall(int bytes) {
        fileWriteCalls.increment();
        if (bytes > 0) {
            bytesWritten.add(bytes);
        }
    }
}
~~~

Không tạo một counter object mới cho mỗi record. Tái sử dụng metric registry và đặt tên ổn định. Nếu contention counter đáng kể, dùng per-thread counters rồi merge định kỳ.

## 22. Java: histogram latency theo bucket

Ví dụ sau dùng bucket upper-bound để minh họa. Đây không phải histogram chính xác tới từng nanosecond.

~~~java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

final class LatencyHistogram {
    private static final long[] UPPER_BOUNDS_NANOS = {
        1_000L,
        5_000L,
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
        5_000_000_000L,
        Long.MAX_VALUE
    };

    private final LongAdder[] buckets =
        new LongAdder[UPPER_BOUNDS_NANOS.length];

    private final LongAdder count = new LongAdder();
    private final LongAdder totalNanos = new LongAdder();
    private final AtomicLong maxNanos = new AtomicLong();

    LatencyHistogram() {
        for (int i = 0; i < buckets.length; i++) {
            buckets[i] = new LongAdder();
        }
    }

    void record(long elapsedNanos) {
        long value = Math.max(0L, elapsedNanos);
        count.increment();
        totalNanos.add(value);

        maxNanos.accumulateAndGet(value, Math::max);

        for (int i = 0; i < UPPER_BOUNDS_NANOS.length; i++) {
            if (value <= UPPER_BOUNDS_NANOS[i]) {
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

    long bucketCount(int index) {
        return buckets[index].sum();
    }

    long bucketUpperBoundNanos(int index) {
        return UPPER_BOUNDS_NANOS[index];
    }

    long percentileUpperBoundNanos(double percentile) {
        if (!(percentile > 0.0 && percentile <= 1.0)) {
            throw new IllegalArgumentException("Percentile phải thuộc (0, 1]");
        }

        long samples = count.sum();
        if (samples == 0) {
            return -1L;
        }

        long targetRank = (long) Math.ceil(percentile * samples);
        long cumulative = 0L;
        for (int i = 0; i < buckets.length; i++) {
            cumulative += buckets[i].sum();
            if (cumulative >= targetRank) {
                return UPPER_BOUNDS_NANOS[i];
            }
        }
        return UPPER_BOUNDS_NANOS[UPPER_BOUNDS_NANOS.length - 1];
    }
}
~~~

Để tính percentile, xác định rank cần tìm, cộng dồn bucket count và chọn bucket đầu tiên đạt rank. Kết quả là upper bound của bucket, không phải latency chính xác của mẫu ở rank đó. Khi histogram đang được cập nhật, snapshot có thể lệch nhẹ giữa các counter; chụp sau khi dừng workload nếu cần báo cáo chính xác.

## 23. Java: đo latency một operation

~~~java
long started = System.nanoTime();
boolean success = false;

try {
    Record record = store.lookup(key);
    success = true;
    return record;
} finally {
    long elapsed = System.nanoTime() - started;
    lookupLatency.record(elapsed);

    if (success) {
        successfulLookups.increment();
    } else {
        failedLookups.increment();
    }
}
~~~

Trong ví dụ, exception vẫn được tính vào latency và failure count. Nếu muốn tách timeout, not-found và I/O error, hãy có outcome counters riêng. Không loại bỏ các request chậm hoặc lỗi khỏi histogram vì chúng là một phần của trải nghiệm thực tế.

## 24. Đo throughput bằng cửa sổ thời gian

Một benchmark có thể dùng:

~~~java
long start = System.nanoTime();
long completedBefore = completedOperations.sum();

runWorkloadForConfiguredDuration();

long elapsed = System.nanoTime() - start;
long completedAfter = completedOperations.sum();

long completed = completedAfter - completedBefore;
double seconds = elapsed / 1_000_000_000.0;
double throughput = completed / seconds;
~~~

Đo cửa sổ steady-state riêng với warm-up. Nếu workload chạy xong trước khi hết thời gian, dùng thời gian thực tế. Nếu có timeout hoặc error, báo riêng số thành công, thất bại và còn pending.

Không đo elapsed bằng cách cộng latency từng request để suy throughput; các request chạy song song có thể overlap.

## 25. Open-loop và closed-loop workload

Hai kiểu benchmark có hành vi khác nhau:

- **Closed-loop:** worker gửi request tiếp theo sau khi request trước hoàn tất. Khi hệ thống chậm, tốc độ gửi tự giảm.
- **Open-loop:** generator phát request theo lịch độc lập với thời gian hoàn tất. Khi hệ thống chậm, queue/backlog tăng hoặc request bị drop.

Closed-loop dễ tạo coordinated omission: lúc hệ thống bị chậm, generator cũng chờ nên không phát các request lẽ ra đã đến trong khoảng đó. Latency report có thể đánh giá thấp tail latency dưới tải.

Open-loop phản ánh tải đến từ bên ngoài tốt hơn nhưng cần giới hạn queue và ghi nhận dropped/late requests. Không tạo queue vô hạn rồi gọi số request gửi vào là throughput.

## 26. Coordinated omission

Giả sử benchmark dự định gửi một request mỗi 1 ms. Hệ thống bị pause 100 ms. Với closed-loop, worker chỉ gửi request tiếp theo sau khi request hiện tại hoàn tất; 100 request dự kiến đã không được tạo ra.

Kết quả histogram chỉ ghi một request 100 ms, trong khi workload thực có thể đã có nhiều request phải chờ. Đây là coordinated omission.

Để giảm vấn đề:

- Dùng open-loop generator khi cần mô phỏng arrival rate cố định.
- Ghi intended arrival time và actual start time.
- Ghi queue wait riêng.
- Ghi số request bị drop hoặc trễ lịch.
- Dùng công cụ histogram có hỗ trợ correction nếu hiểu rõ giả định.
- Báo rõ mô hình tải trong kết quả.

Không áp dụng correction mù quáng cho workload vốn có closed-loop semantics, chẳng hạn client chỉ gửi request kế tiếp sau khi nhận response.

## 27. Thiết kế workload có tính đại diện

Workload benchmark nên mô tả:

- Tỷ lệ read/write.
- Random hay sequential access.
- Key distribution đều hay skew/hot key.
- Record size và payload distribution.
- Batch size.
- Transaction size.
- Reader/writer concurrency.
- Số segment và kích thước segment.
- Index density và cache size.
- Tần suất force/checkpoint/rotation.
- Tỷ lệ not-found, update và delete.
- Thời gian chạy và số lần lặp.

Một benchmark chỉ đọc tuần tự không đại diện cho workload lookup ngẫu nhiên trên nhiều segment. Một benchmark chỉ append trong RAM cache không đại diện cho commit cần force xuống thiết bị.

## 28. Dataset và trạng thái cache

Phân biệt ít nhất:

- Warm application cache.
- Warm OS page cache.
- Cold-ish cache với dataset lớn hơn RAM.
- Startup/recovery scan.
- Steady-state operation.

Đóng FileChannel rồi mở lại không đồng nghĩa OS page cache đã bị xóa. Không dùng một lệnh clear cache không được kiểm soát trên máy dùng chung. Cách thực tế hơn là dùng dataset lớn hơn RAM, môi trường benchmark cô lập hoặc công cụ hệ điều hành được quản trị viên cho phép.

Ghi rõ dataset size, RAM, cache policy và cách chuẩn bị cache cho mỗi lần chạy.

## 29. Concurrency và điểm bão hòa

Chạy nhiều mức concurrency, ví dụ 1, 2, 4, 8, 16, 32 worker. Ở mỗi mức ghi:

- Throughput.
- p50/p95/p99 latency.
- Error/timeout rate.
- Queue depth.
- Lock wait.
- CPU utilization.
- I/O wait.
- Bytes và I/O calls.
- GC pause.
- Disk utilization/latency nếu có.

Thông thường throughput tăng theo concurrency tới một điểm rồi chững hoặc giảm. Khi đó latency có thể tăng nhanh do queueing, lock contention, memory pressure hoặc storage saturation.

Điểm bão hòa là nơi tăng concurrency không còn đem lại throughput tương xứng và làm tail latency xấu đi.

## 30. Batch và group commit

Batching giảm số lời gọi và chi phí cố định trên mỗi record. Group commit gom nhiều transaction vào một lần force.

Đo các chỉ số:

- Records per batch.
- Bytes per write call.
- Transactions per force.
- Force latency.
- Commit latency.
- Batch wait time.
- Queue delay.
- Throughput và p99.

Batch lớn có thể tăng throughput nhưng tăng thời gian chờ để batch đầy. Nếu batch timeout quá dài, p99 commit latency có thể xấu dù I/O calls giảm.

Đừng chỉ tối ưu force_calls/transaction. Đánh giá cả durability contract và latency mà caller nhìn thấy.

## 31. Read pattern và index effectiveness

Đối với lookup, đo:

- Bloom filter checks.
- Bloom false-positive count nếu có thể xác định.
- Index probes.
- Segment probes.
- Data reads.
- Bytes read.
- Records decoded.
- Checksum verifications.
- Cache hits/misses.

Một lookup cần 1.000 byte payload nhưng đọc 64 KiB index/data có read amplification khoảng 64 lần theo byte. Cần xác định bytes useful và bytes overhead nhất quán trước khi tính.

Sau compaction hoặc index rebuild, so sánh cùng dataset/workload để xem số segment probes và data reads có giảm không.

## 32. Write path và durability cost

Đối với append/update, đo:

- Encode time.
- Checksum time.
- Lock wait/hold.
- Log append calls.
- Data write calls.
- Bytes written.
- Force count/time.
- Rotation time.
- Manifest publication time.
- Commit ACK latency.

Tách write vào page cache khỏi force completion. Một benchmark chỉ đo thời gian FileChannel.write mà không force có thể đo tốc độ copy vào cache, không phải thời gian commit bền vững mà ứng dụng yêu cầu.

Nếu protocol force mỗi transaction, benchmark phải giữ hành vi đó. Nếu production dùng group commit, benchmark phải dùng cùng group size và timeout.

## 33. Recovery và maintenance cũng cần đo

Các tác vụ nền có thể ảnh hưởng latency của request:

- Startup scan và recovery.
- Checksum verification.
- Index rebuild.
- Segment rotation.
- Snapshot creation.
- Compaction/merge.
- Backup.
- Retention cleanup.

Đo duration, bytes scanned, throughput và lock hold cho từng tác vụ. Đồng thời đo tác động lên foreground workload: p99 lookup/commit có tăng khi compaction chạy không?

Không chỉ đo thời gian maintenance khi không có tải. Cần kiểm tra contention khi maintenance và request chạy đồng thời.

## 34. Warm-up, steady-state và số lần lặp

Một benchmark Java cần tách:

1. Startup/JVM initialization.
2. Warm-up JIT.
3. Cache warm-up.
4. Steady-state measurement.
5. Cooldown hoặc cleanup.

Chạy nhiều lần độc lập, cùng cấu hình và seed. Báo cáo median và độ phân tán giữa các run. Nếu một run khác biệt lớn, tìm nguyên nhân thay vì tự động loại nó.

JMH phù hợp để đo microbenchmark như encode/decode, checksum, comparator hoặc buffer copy. Để đo storage end-to-end, cần harness macro có process, filesystem, concurrency và durability behavior gần production.

## 35. Tránh benchmark làm sai kết quả

Các lỗi thường gặp:

- Dataset nhỏ hơn RAM nhưng kết luận về disk throughput.
- Không force nhưng báo durable write latency.
- Không warm-up JVM.
- Chỉ chạy một lần.
- Dùng closed-loop nhưng diễn giải như arrival rate cố định.
- Bỏ request timeout khỏi histogram.
- Không đếm request dropped/pending.
- Tạo queue vô hạn.
- In log mỗi operation và làm benchmark chậm vì console.
- Dùng counter có contention quá cao.
- So sánh hai phiên bản với dataset, cache hoặc filesystem khác nhau.
- Chạy benchmark trên máy đang có workload không kiểm soát.
- Dùng thời gian wall clock để tính duration.

Benchmark là một thí nghiệm. Mỗi biến ngoài ý muốn đều có thể làm kết luận sai.

## 36. Báo cáo benchmark có thể tái lập

Một report nên lưu:

~~~text
benchmarkId=store-io-2026-12-09-01
applicationVersion=3.4.1
formatVersion=2
javaVersion=21
os=Windows
filesystem=NTFS
storageDevice=...
datasetBytes=...
recordCount=...
recordSizeDistribution=...
readWriteRatio=90:10
accessPattern=random
concurrency=16
durationSeconds=300
warmupSeconds=60
forcePolicy=group-commit-5ms
results:
  lookupP50Ms=...
  lookupP95Ms=...
  lookupP99Ms=...
  throughputOpsPerSecond=...
  fileReadCallsPerSecond=...
  fileWriteCallsPerSecond=...
  bytesReadPerSecond=...
  bytesWrittenPerSecond=...
  forceCallsPerSecond=...
  errors=...
  dropped=...
~~~

Không để các trường chưa đo thành số 0. Ghi NA hoặc unknown và giải thích nguồn dữ liệu. Lưu script/config/seed cùng report để người khác có thể lặp lại thí nghiệm.

## 37. Java: đo read/write calls tại FileChannel

Có thể bọc call site bằng helper:

~~~java
static int measuredRead(
        FileChannel channel,
        ByteBuffer buffer,
        long position,
        IoCounters counters) throws IOException {

    int read = channel.read(buffer, position);
    counters.recordReadCall(read);
    return read;
}

static int measuredWrite(
        FileChannel channel,
        ByteBuffer buffer,
        long position,
        IoCounters counters) throws IOException {

    int written = channel.write(buffer, position);
    counters.recordWriteCall(written);
    return written;
}
~~~

Nếu helper readFully lặp 4 lần, counter tăng 4 lần. Ở tầng logical record, chỉ tăng recordsRead sau khi frame được đọc đủ và xác minh. Đừng tăng logical count cho mỗi partial call.

Đo cả lỗi và EOF ở counter riêng nếu chúng có ý nghĩa vận hành.

## 38. Java: đo force và lock

~~~java
static void measuredForce(
        FileChannel channel,
        IoCounters counters,
        LatencyHistogram forceLatency) throws IOException {

    long started = System.nanoTime();
    try {
        channel.force(true);
        counters.forceCalls.increment();
    } finally {
        forceLatency.record(System.nanoTime() - started);
    }
}
~~~

Trong code production, nếu force thất bại thì cần failure counter riêng. Không chỉ đếm force thành công. Tương tự, lock wait và lock hold cần hai histogram khác nhau.

Không ghi metric bằng một thao tác I/O đồng bộ ngay trên đường commit. Dùng counter in-memory hoặc exporter bất đồng bộ để tránh telemetry tự tạo thêm latency.

## 39. Diễn giải kết quả bằng giả thuyết

Khi thấy p99 tăng, hãy hình thành giả thuyết có thể kiểm tra:

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| p99 cao, lock wait cao | Lock contention |
| p99 cao, force latency cao | Storage flush hoặc force batching |
| Read calls/op tăng theo segment count | Lookup fan-out |
| Bytes/op tăng nhưng useful payload không đổi | Read amplification |
| Throughput chững, CPU thấp, I/O wait cao | Storage bottleneck |
| Throughput chững, CPU cao | Encode/checksum/serialization hoặc CPU saturation |
| p50 ổn, p99 tăng khi concurrency cao | Queueing hoặc tail contention |
| Startup chậm theo log size | Recovery scan/checkpoint policy |
| Write calls giảm nhưng commit latency tăng | Batch wait hoặc group commit delay |
| Open/close tăng mạnh | Channel lifecycle/metadata overhead |

Đây là giả thuyết, không phải kết luận. Xác nhận bằng profile, OS metrics, trace hoặc một benchmark cô lập.

## 40. Checklist trước khi công bố số liệu

- Đã định nghĩa logical operation và đơn vị throughput chưa?
- Latency được đo bằng nanoTime chưa?
- Có p50/p95/p99 và số mẫu không?
- Có tính request lỗi, timeout và dropped không?
- Có tách queue wait, lock wait, I/O và force không?
- Có đếm logical operations, Java I/O calls và bytes riêng không?
- Có tránh gọi FileChannel calls là device IOPS không?
- Có báo operation amplification không?
- Dataset, cache state và access pattern có được mô tả không?
- Benchmark có warm-up và nhiều lần lặp không?
- Có dùng open-loop khi cần arrival rate cố định không?
- Có ghi rõ force/durability policy không?
- Có đo maintenance khi foreground workload đang chạy không?
- Có lưu version, OS, filesystem, cấu hình và seed không?
- Có kiểm tra tính đúng của dữ liệu sau benchmark không?

## Kết luận

Đo hiệu năng storage cần ba góc nhìn bổ sung cho nhau. Latency cho biết một thao tác mất bao lâu và phải được xem theo percentile; throughput cho biết bao nhiêu thao tác hoàn tất trong một khoảng thời gian; I/O counts cho biết một thao tác logic tạo ra bao nhiêu lời gọi, byte và công việc tầng dưới.

Phải phân biệt logical read/write, Java FileChannel calls, syscall và device IOPS. Một lần đọc Java có thể được phục vụ từ page cache; một lần ghi có thể chưa xuống thiết bị cho tới khi force. Vì vậy benchmark phải giữ đúng durability policy, workload, dataset và trạng thái cache của tình huống cần đánh giá.

Dùng System.nanoTime cho duration, histogram cho tail latency, counter chi phí thấp cho operation counts và benchmark có thể tái lập. Đo end-to-end cùng các giai đoạn con, tính cả timeout/dropped request và kiểm tra kết quả dữ liệu sau chạy. Khi metric gắn với giả thuyết cụ thể, nhóm phát triển có thể xác định bottleneck và đánh giá thay đổi bằng bằng chứng thay vì cảm giác.

