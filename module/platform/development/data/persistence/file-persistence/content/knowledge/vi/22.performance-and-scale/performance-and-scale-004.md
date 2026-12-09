# Lựa chọn kích thước khối và kích thước phân đoạn bằng đo đạc

Kích thước khối (block size) và kích thước phân đoạn (segment size) ảnh hưởng trực tiếp đến tốc độ đọc/ghi, số lần gọi hệ điều hành, dung lượng metadata, bộ nhớ, thời gian khôi phục và chi phí compaction của một file store. Chọn block quá nhỏ có thể tạo nhiều thao tác I/O và checksum; chọn quá lớn có thể làm tăng lượng dữ liệu phải đọc thừa, bộ nhớ đệm và phạm vi phải xử lý lại khi có lỗi. Segment quá nhỏ làm tăng số file và chi phí quản lý; segment quá lớn kéo dài recovery, compaction và thời gian giữ tài nguyên.

Không có một cặp kích thước tối ưu cho mọi ứng dụng. Kích thước phù hợp phụ thuộc kích thước record, tỷ lệ đọc tuần tự/ngẫu nhiên, độ bền cần đạt, thiết bị lưu trữ, hệ thống tệp, concurrency, cache và mục tiêu latency. Cách chọn đáng tin cậy là xác định workload đại diện, tạo ma trận cấu hình, đo trên môi trường gần production, rồi đánh giá cả hiệu năng lẫn chi phí vận hành.

## Phân biệt record, block, buffer và segment

Các khái niệm này thường bị gọi lẫn nhau nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Record | Đơn vị logic mà ứng dụng lưu hoặc truy vấn | Một event, một customer, một giao dịch |
| Block/chunk | Đơn vị dữ liệu được checksum, nén, mã hóa, đọc hoặc sửa chữa theo nhóm | 64 KiB payload cùng CRC |
| I/O buffer | Vùng RAM gom byte trước khi gọi read/write | ByteBuffer 64 KiB |
| Filesystem block/page | Đơn vị quản lý nội bộ của hệ điều hành hoặc thiết bị | Page cache, allocation unit |
| Segment | Một file hoặc vùng log có vòng đời riêng, thường được đóng khi đạt ngưỡng | log-000042.dat |

Một record có thể nhỏ hơn block, bằng block hoặc trải qua nhiều block. Một block có thể nằm trong một segment; segment thường gồm nhiều block và nhiều record. I/O buffer có thể lớn hơn hoặc nhỏ hơn block logic. Không nên giả định tất cả các kích thước này phải bằng nhau.

Ví dụ, ứng dụng có record trung bình 700 byte, gom nhiều record vào block 64 KiB để tính CRC, dùng I/O buffer 256 KiB để ghi tuần tự và đóng segment sau mỗi 256 MiB. Đây là bốn đơn vị khác nhau, được chọn theo các mục tiêu khác nhau.

## Kích thước block tác động như thế nào?

### Block nhỏ

Ưu điểm:

- Đọc ngẫu nhiên một vùng nhỏ mà ít phải đọc thừa.
- Checksum có thể khoanh vùng lỗi chính xác hơn.
- Một block hỏng thường ảnh hưởng ít dữ liệu hơn.
- Dễ tải lại hoặc repair một chunk từ replica.
- Có thể phù hợp với record nhỏ và workload random I/O.

Chi phí:

- Nhiều header, checksum và entry metadata hơn.
- Nhiều lần xử lý block, vòng lặp và lời gọi I/O nếu buffer cũng nhỏ.
- Compression có thể kém hiệu quả vì mỗi block có ít dữ liệu lặp để khai thác.
- Index block tăng kích thước và có thể tốn RAM.
- Một request lớn có thể phải mở và xác minh nhiều block.

### Block lớn

Ưu điểm:

- Ít header/checksum/entry metadata hơn trên mỗi MiB.
- Thuận lợi cho đọc/ghi tuần tự và batching.
- Có thể tăng hiệu quả compression.
- Ít entry index hơn khi truy cập theo block.

Chi phí:

- Đọc một record nhỏ có thể kéo theo nhiều byte không cần thiết.
- Một lỗi checksum có thể buộc đọc lại hoặc phục hồi vùng lớn hơn.
- Buffer và working set lớn hơn, tăng áp lực heap/direct memory và cache.
- Một lần giải nén hoặc mã hóa block có thể tạo latency đột biến.
- Nếu block phải được rewrite khi cập nhật, write amplification có thể tăng.

Kích thước block nên gắn với cách ứng dụng đọc và kiểm tra dữ liệu. Nếu mọi truy vấn lấy một record nhỏ theo key, block lớn có thể gây read amplification. Nếu hệ thống chủ yếu scan log tuần tự, block lớn hơn có thể giảm overhead và tăng throughput.

## Kích thước segment tác động như thế nào?

Segment là đơn vị rollover của log hoặc file dữ liệu. Với append-only log, writer ghi vào segment hiện hành cho đến khi đạt ngưỡng, sau đó đóng segment và mở segment mới.

### Segment nhỏ

- Recovery chỉ cần scan từng file nhỏ hơn; dễ bỏ qua hoặc cách ly một segment lỗi.
- Compaction và upload/backup có thể xử lý từng phần nhỏ.
- Có thể giới hạn thời gian giữ lock hoặc tài nguyên trên mỗi segment.
- Dễ phân phối công việc giữa worker nếu segment độc lập.

Nhưng segment nhỏ tạo nhiều file, manifest entry, file descriptor turnover, directory operation, metadata và tác vụ cleanup. Index có thể cần nhiều mapping hơn. Quá nhiều segment nhỏ làm startup phải mở/scan nhiều file và tăng chi phí scheduling.

### Segment lớn

- Ít file và ít metadata quản lý hơn.
- Ghi tuần tự lâu hơn trên một file, giảm tần suất rollover.
- Có thể thuận lợi cho backup, scan và compression tuần tự.
- Có ít segment để mở và quản lý.

Nhưng segment lớn kéo dài thời gian scan/recovery, tăng phạm vi cần giữ khi reader pin segment, làm compaction tốn nhiều I/O và có thể làm tăng thời gian lock hoặc cleanup. Nếu một segment lỗi ở giữa, lượng dữ liệu cần cách ly hoặc rebuild có thể lớn.

Segment size không chỉ là tham số throughput. Nó còn là giới hạn tự nhiên cho recovery time, retention, compaction scheduling, backup granularity và lượng dữ liệu bị ảnh hưởng khi có lỗi.

## Các workload cần đo

Trước khi chọn kích thước, hãy mô tả workload thực tế:

| Workload | Đặc điểm | Điều cần quan sát |
|---|---|---|
| Append log tuần tự | Nhiều write nối tiếp, ít seek | MiB/s, write latency, rollover cost |
| Read tuần tự | Replay, backup, export, scrub | MiB/s, CPU/checksum, page cache |
| Read ngẫu nhiên | Tra record theo key/offset | p95/p99 latency, read amplification |
| Update nhỏ | Thay index hoặc record nhỏ | Write amplification, lock contention |
| Snapshot | Đọc nhiều block và ghi generation mới | Throughput, peak memory, pause time |
| Compaction | Đọc nhiều segment, ghi lại dữ liệu sống | I/O tổng, CPU, temp space, duration |
| Recovery | Scan segment và replay record | Startup time, bytes scanned, replay rate |
| Scrubbing | Đọc toàn bộ dữ liệu ít được dùng | Full-sweep duration, I/O budget |

Đừng benchmark chỉ bằng một vòng ghi tuần tự rồi kết luận cấu hình tốt cho toàn bộ hệ thống. Một cấu hình có throughput ghi cao có thể làm random read chậm hoặc recovery vượt SLO.

## Xác định mục tiêu trước khi chạy benchmark

Đặt mục tiêu đo được:

- Throughput tối thiểu khi append hoặc scan.
- p95/p99 latency tối đa cho đọc record và commit.
- Thời gian khởi động/recovery tối đa sau crash.
- Thời gian compaction tối đa và I/O budget.
- Dung lượng RAM/direct memory tối đa cho buffer và index.
- Write/read amplification tối đa.
- Thời gian tối đa để scrub toàn bộ dữ liệu.
- Số file/segment tối đa mà startup và catalog có thể quản lý.

Ví dụ một service có thể yêu cầu append đạt 150 MiB/s, p99 random read dưới 8 ms, recovery một node dưới 90 giây và compaction không làm p99 tăng quá 20%. Các giá trị này chỉ minh họa cách viết SLO; phải dùng mục tiêu của hệ thống thực tế.

Nếu không có mục tiêu, benchmark dễ biến thành chọn cấu hình có con số throughput lớn nhất trong một bài test đơn lẻ, dù nó không đáp ứng yêu cầu latency hoặc recovery.

## Xây dựng ma trận cấu hình thử nghiệm

Chọn một tập ứng viên đủ rộng nhưng vẫn có thể chạy lặp lại. Ví dụ ban đầu:

| Tham số | Các giá trị thử nghiệm minh họa |
|---|---|
| Block/chunk | 4 KiB, 16 KiB, 64 KiB, 256 KiB, 1 MiB |
| I/O buffer | 16 KiB, 64 KiB, 256 KiB, 1 MiB |
| Segment | 64 MiB, 256 MiB, 1 GiB |
| Record size | Phân phối thực tế: nhỏ, trung bình, lớn |
| Concurrency | 1, số worker thông thường, peak worker |
| Durability cadence | Theo transaction hoặc theo nhóm byte/record cố định |

Đây là các điểm để khảo sát, không phải mặc định tối ưu. Có thể thu hẹp hoặc mở rộng sau vòng đo đầu tiên. Đảm bảo block, segment và durability cadence tương thích nếu benchmark yêu cầu chúng chia hết cho nhau; nếu không, xử lý rõ phần cuối block/segment.

Không thay block size, segment size, compression, checksum algorithm, thread count và force cadence cùng lúc rồi gán kết quả cho một tham số. Hãy cố định các yếu tố khác khi đo một biến, sau đó chạy một số cấu hình kết hợp tốt nhất để kiểm tra tương tác.

### Hai giai đoạn thử nghiệm

1. **Screening:** thử nhiều giá trị block và segment với workload chính để loại các cấu hình rõ ràng kém.
2. **Validation:** chạy lại một số cấu hình tốt nhất với workload hỗn hợp, durability thực, restart, recovery, compaction và tải peak.

Nếu block và segment có tương tác, dùng factorial matrix cho tập ứng viên đã thu hẹp. Ví dụ block 16/64/256 KiB kết hợp segment 64/256/1024 MiB, cùng một I/O buffer và force policy cố định.

## Thiết kế benchmark công bằng

Một benchmark có ý nghĩa phải giống cách hệ thống thật sử dụng file:

- Dùng cùng record format, framing, checksum và compression như production.
- Dữ liệu thử phải có phân phối kích thước và entropy gần thực tế.
- Dataset phải lớn hơn cache nếu cần đo thiết bị, hoặc cố ý nằm trong cache nếu cần đo workload cache-hit.
- Cùng FileStore, filesystem mount options, JVM, heap, direct memory và CPU quota.
- Cùng số writer/reader, concurrency và tỷ lệ read/write.
- Cùng commit policy và force cadence.
- Dùng thư mục thử mới hoặc reset đúng cách giữa các lượt.
- Không để antivirus, backup, scrubber hoặc tác vụ khác tạo tải không kiểm soát trong một số lượt.

Nên đo cả warm-cache và cold-cache. Warm-cache phản ánh trường hợp dữ liệu đã nằm trong page cache; cold-cache gần hơn với lần đọc từ thiết bị. Không thể giả định một lần restart luôn xóa page cache. Trên môi trường dùng chung, ghi rõ giới hạn khi không kiểm soát được cache.

## Các chỉ số phải ghi lại

Không chỉ ghi MiB/s. Một bảng kết quả nên có:

| Nhóm | Chỉ số |
|---|---|
| Throughput | records/s, MiB/s, transactions/s |
| Latency | p50, p95, p99, max; riêng read, append, commit, force |
| I/O | bytes read/written, IOPS, queue depth, read/write amplification |
| CPU | CPU time, utilization, cycles nếu có, checksum/compression cost |
| Memory | heap, direct buffer, allocation rate, GC pause, page cache nếu quan sát được |
| File layout | số segment, kích thước trung bình, file descriptor, manifest/index size |
| Recovery | thời gian scan, bytes replay, records replay, startup total |
| Maintenance | compaction duration, temporary bytes, scrub duration |
| Correctness | checksum mismatch, record count, invariant, data loss/duplicate |

Read amplification có thể tính:

read amplification = bytes đọc thực tế / bytes payload hữu ích trả về

Write amplification có thể tính:

write amplification = bytes ghi vật lý qua storage layer / bytes dữ liệu logic mà ứng dụng ghi

Nếu không đo được bytes vật lý, hãy ghi rõ proxy đang dùng, ví dụ bytes do FileChannel ghi hoặc bytes từ hệ điều hành báo cáo. Không gọi số liệu ở một tầng là write amplification vật lý nếu chưa đo ở tầng thiết bị.

## Đo latency đúng cách

Throughput trung bình có thể che khuất các lần pause dài. Đặc biệt, p99 có thể tăng khi:

- Buffer lớn gây cấp phát hoặc GC.
- Segment rollover cần tạo file, cập nhật manifest và force.
- Compaction tranh chấp I/O với request.
- Checksum/compression chạy đồng bộ trên writer.
- Force chờ thiết bị hoàn tất.
- Nhiều thread cùng chờ lock hoặc queue.

Đo riêng các pha:

- Thời gian serialize record.
- Thời gian append vào channel.
- Thời gian force/commit.
- Thời gian rollover segment.
- Thời gian đọc block và xác minh checksum.
- Thời gian mở/scan segment lúc recovery.

Ghi histogram hoặc raw latency sample với đơn vị rõ ràng. Không lấy trung bình của p99 từng worker để suy ra p99 toàn hệ thống; hãy gộp histogram hoặc raw sample theo cách đúng.

## Ví dụ Java: benchmark ghi tuần tự theo block và segment

Đoạn code dưới đây là harness đơn giản để so sánh batching và chi phí rollover. Nó dùng direct ByteBuffer, ghi tuần tự, force nội dung theo một cadence cố định và trả lại throughput cùng số segment/force. Để so sánh công bằng, chọn các giá trị sao cho block size chia hết force cadence, segment size chia hết force cadence và tổng byte chia hết segment size.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

record RunResult(
    long bytesWritten,
    long elapsedNanos,
    long segmentCount,
    long forceCount
) {
    double mibPerSecond() {
        return bytesWritten * 1_000_000_000.0
            / elapsedNanos / (1024.0 * 1024.0);
    }
}

final class SegmentBenchmark {
    static RunResult run(
            Path emptyOutputDirectory,
            int blockBytes,
            long segmentBytes,
            long totalBytes,
            long forceEveryBytes) throws IOException {

        if (blockBytes <= 0 || segmentBytes <= 0 || totalBytes <= 0
                || forceEveryBytes <= 0
                || segmentBytes % blockBytes != 0
                || forceEveryBytes % blockBytes != 0
                || segmentBytes % forceEveryBytes != 0
                || totalBytes % segmentBytes != 0) {
            throw new IllegalArgumentException(
                "Các kích thước phải dương và chia hết theo benchmark");
        }

        Files.createDirectories(emptyOutputDirectory);
        ByteBuffer buffer = ByteBuffer.allocateDirect(blockBytes);
        long writtenTotal = 0;
        long writtenInSegment = 0;
        long bytesSinceForce = 0;
        long segmentCount = 0;
        long forceCount = 0;
        FileChannel channel = null;
        long start = System.nanoTime();

        try {
            while (writtenTotal < totalBytes) {
                if (channel == null) {
                    Path segment = emptyOutputDirectory.resolve(
                        "segment-" + segmentCount + ".dat");
                    channel = FileChannel.open(
                        segment,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE);
                    writtenInSegment = 0;
                }

                int count = (int) Math.min(
                    blockBytes, segmentBytes - writtenInSegment);
                buffer.clear();
                buffer.limit(count);
                while (buffer.hasRemaining()) {
                    buffer.put((byte) 0x5A);
                }
                buffer.flip();

                while (buffer.hasRemaining()) {
                    int n = channel.write(buffer);
                    if (n == 0) {
                        Thread.yield();
                    }
                }

                writtenTotal += count;
                writtenInSegment += count;
                bytesSinceForce += count;

                if (bytesSinceForce == forceEveryBytes) {
                    channel.force(false);
                    forceCount++;
                    bytesSinceForce = 0;
                }

                if (writtenInSegment == segmentBytes) {
                    channel.close();
                    channel = null;
                    segmentCount++;
                }
            }
        } finally {
            if (channel != null) {
                channel.close();
            }
        }

        long elapsed = System.nanoTime() - start;
        return new RunResult(
            writtenTotal, elapsed, segmentCount, forceCount);
    }
}
~~~

Mỗi lần chạy cần một output directory rỗng riêng. Ví dụ chỉ đo ghi tuần tự với nội dung lặp để so sánh overhead; nó không đại diện cho entropy, record encoding, checksum hay compression của production. Trong benchmark thực, thay phần fill buffer bằng payload/record thực và kiểm tra kết quả sau ghi.

force(false) được gọi theo cùng một số byte trong mọi cấu hình. Nó yêu cầu đồng bộ nội dung file theo hợp đồng Java, nhưng harness không đồng bộ directory entry và không chứng minh độ bền của tên segment sau power loss. Hãy đo riêng chi phí publish/rename và directory sync trên nền tảng đích. Nếu thay force cadence theo segment size, kết quả sẽ trộn ảnh hưởng của segment với tần suất force.

## Đo recovery và compaction theo segment size

Để chọn segment size, hãy tạo một dataset cố định có tổng dung lượng như nhau, nhưng chia thành các segment khác nhau. Sau đó:

1. Đóng sạch store và đo thời gian mở lại.
2. Giả lập crash ở một segment cuối, chạy recovery và đo bytes/records phải scan.
3. Chạy compaction với cùng tỷ lệ record còn sống.
4. Đo temporary space, số file mở, thời gian publish manifest và cleanup.
5. Chạy scrub toàn bộ và đo số lần mở file/metadata operation.

Segment nhỏ có thể làm startup tốn thời gian mở nhiều file. Segment lớn có thể làm recovery một segment kéo dài hơn. Cấu hình tốt là cấu hình đáp ứng cả recovery SLO và throughput, không chỉ có ít file nhất.

Một ước lượng thô cho số segment:

segment count ≈ ceil(total stored bytes / segment size)

Nếu mỗi segment cần một manifest entry, index entry hoặc metadata cố định, chi phí metadata tăng gần theo số segment. Nhưng thời gian recovery còn phụ thuộc số record, framing, checksum, index và tốc độ đọc thực tế; không thể suy ra chỉ từ số file.

## Ước lượng thời gian recovery

Có thể dùng mô hình gần đúng:

recovery time ≈ open/scan overhead + bytes scanned / scan throughput + records replayed / replay rate

Trong đó:

- Open/scan overhead tăng khi số segment lớn.
- Bytes scanned phụ thuộc checkpoint và kích thước segment cần đọc.
- Replay rate phụ thuộc logic apply, index update, checksum và CPU.

Đặt giới hạn cho thời gian replay sau crash. Nếu segment size làm thời gian recovery vượt giới hạn, giảm segment size hoặc tăng checkpoint frequency; nhưng đo thêm overhead metadata/force mà các thay đổi này tạo ra.

## Đo write amplification và chi phí compaction

Với append-only log, compaction đọc segment cũ, loại record đã bị thay thế/xóa và ghi lại record còn sống. Nếu segment quá lớn:

- Một lần compaction có thể đọc/ghi lượng dữ liệu lớn.
- Cần nhiều temporary space.
- Thời gian giữ file cũ cho reader có thể dài.
- Công việc compaction khó chia nhỏ nếu format chỉ publish theo segment.

Nếu segment quá nhỏ:

- Có thể phải mở/đóng và lập lịch nhiều file.
- Manifest và index chứa nhiều entry.
- Compaction có thể tạo nhiều segment output nhỏ.
- Cleanup và retention tốn nhiều metadata operation.

Đo bytes đọc/ghi trong compaction, tỷ lệ record còn sống, thời gian CPU, temporary space và thời gian file cũ còn bị pin. Chạy ít nhất hai workload: tỷ lệ sống cao và tỷ lệ sống thấp. Một segment size phù hợp cho log gần như append-only có thể kém khi dữ liệu thường xuyên bị xóa/cập nhật.

## Cache, alignment và bộ nhớ

Kích thước block cần được xem cùng cache:

- Block quá lớn có thể đẩy dữ liệu hữu ích khác khỏi page cache.
- Block nhỏ có thể tạo nhiều request và metadata, nhưng giữ working set nhỏ hơn.
- Direct buffer tránh một số lần copy qua heap nhưng tiêu thụ native memory; cần giới hạn tổng dung lượng buffer.
- Heap buffer dễ quản lý nhưng có thể tăng allocation/GC nếu tạo lặp lại.
- Memory-mapped I/O có page fault và eviction behavior khác FileChannel read/write; phải benchmark riêng, không suy kết quả từ một API sang API khác.

Alignment với page hoặc sector có thể ảnh hưởng hiệu quả, nhưng không nên mặc định kích thước filesystem block là kích thước ứng dụng tối ưu. Hệ điều hành và thiết bị có cache, read-ahead, write combining và tầng translation riêng.

Nếu dùng encryption hoặc compression theo block, đo cả kích thước payload sau mã hóa/nén, CPU cost và khả năng đọc một block độc lập. Nonce, authentication tag và checksum cần được gắn đúng với block ID/generation để không trộn dữ liệu giữa các phiên bản.

## Benchmark warm, cold và mixed workload

Thực hiện tối thiểu các nhóm:

| Chế độ | Cách chạy | Câu hỏi |
|---|---|---|
| Warm cache | Lặp đọc cùng dataset | Cache-hit performance ra sao? |
| Cold/large dataset | Dataset lớn hơn cache hoặc cache được kiểm soát | Thiết bị đọc thực tế ra sao? |
| Sequential | Đọc/ghi tuần tự | Throughput tối đa là bao nhiêu? |
| Random | Đọc offset/record ngẫu nhiên | p95/p99 và read amplification ra sao? |
| Mixed | Tỷ lệ read/write production | Các thao tác cạnh tranh thế nào? |
| Maintenance under load | Chạy compaction/scrub trong khi có request | Tail latency bị ảnh hưởng bao nhiêu? |

Nếu không thể xóa page cache trên môi trường benchmark, đừng gọi lần chạy thứ hai là cold-cache. Hãy dùng dataset đủ lớn, ghi rõ trạng thái cache hoặc chạy trên máy/volume thử nghiệm có quy trình kiểm soát cache phù hợp.

## Quy trình chạy và phân tích kết quả

1. **Chốt workload:** lấy trace hoặc thống kê record size, read/write ratio, random/sequential ratio và concurrency.
2. **Chốt SLO:** throughput, p99, recovery, compaction, scrub và memory.
3. **Cố định môi trường:** thiết bị, filesystem, JVM, heap, CPU, cache và force policy.
4. **Chọn candidate:** tạo ma trận block, buffer và segment.
5. **Warm-up:** chạy đủ để JIT, cache và thiết bị đạt trạng thái ổn định; không lấy warm-up làm kết quả.
6. **Lặp nhiều lần:** đảo thứ tự cấu hình để giảm bias do nhiệt độ, cache và tải nền.
7. **Thu thập histogram:** giữ p50/p95/p99 và raw data cần thiết.
8. **Chạy durability:** force theo cùng policy, đo force latency và xác minh sau restart.
9. **Chạy maintenance:** recovery, compaction, scrub và backup.
10. **So sánh SLO:** loại cấu hình vi phạm correctness hoặc recovery trước khi so throughput.
11. **Chọn cấu hình có headroom:** không chọn điểm chỉ vừa đủ trong môi trường benchmark lý tưởng.
12. **Xác nhận canary:** chạy trên workload thật có quan sát và khả năng rollback cấu hình.

Một lượt benchmark cần chạy đủ lâu để quan sát rollover nhiều lần. Nếu dataset chỉ nhỏ hơn một segment, bạn chưa đo được chi phí segment rotation. Nếu chỉ chạy một segment, bạn chưa thấy số file và metadata mà startup thực tế phải quản lý.

## Cách đọc kết quả

Giả sử benchmark thu được:

| Block | Segment | Ghi tuần tự | Random read p99 | Recovery | Số segment |
|---:|---:|---:|---:|---:|---:|
| 16 KiB | 64 MiB | 180 MiB/s | 5.1 ms | 42 s | 64 |
| 64 KiB | 256 MiB | 225 MiB/s | 5.8 ms | 55 s | 16 |
| 256 KiB | 1 GiB | 238 MiB/s | 12.4 ms | 132 s | 4 |

Đây chỉ là dữ liệu giả định để minh họa cách đánh giá. Cấu hình 256 KiB/1 GiB có throughput cao nhất, nhưng random read p99 và recovery kém hơn. Nếu SLO random read hoặc recovery nghiêm ngặt, cấu hình giữa có thể là lựa chọn tốt hơn. Nếu workload chủ yếu scan tuần tự và recovery cho phép lâu hơn, cấu hình lớn hơn có thể phù hợp.

Không cộng các chỉ số khác đơn vị thành một điểm số tùy ý. Trước hết loại các cấu hình không đạt hard SLO; sau đó so sánh headroom, chi phí vận hành, memory và khả năng phục hồi.

## Những lỗi benchmark thường gặp

- Dùng dataset nhỏ hơn RAM rồi kết luận về tốc độ thiết bị.
- Đo một lần và chọn kết quả tốt nhất.
- So sánh cấu hình có force cadence khác nhau.
- Dùng payload toàn byte 0 hoặc dữ liệu quá dễ nén trong khi production chứa dữ liệu khác.
- Bỏ qua segment rollover vì bài test quá ngắn.
- Chỉ đo throughput, không đo p99, recovery và compaction.
- Dùng cùng thư mục output khiến file cũ ảnh hưởng kết quả.
- Để antivirus, backup hoặc scrubber chạy xen kẽ mà không ghi nhận.
- Không xác minh dữ liệu sau benchmark; cấu hình nhanh nhưng ghi sai vẫn bị coi là tốt.
- Đo FileChannel rồi suy ra hiệu năng mmap hoặc filesystem khác.
- So sánh trên thiết bị/driver khác nhau mà không kiểm soát biến môi trường.
- Chọn cấu hình vừa đủ SLO mà không có headroom cho peak load và thiết bị suy giảm.

## Khuyến nghị triển khai sau khi chọn kích thước

Khi đã chọn block và segment:

- Ghi kích thước vào format version hoặc manifest nếu chúng ảnh hưởng layout.
- Có giới hạn min/max khi đọc length từ file; không tin kích thước do file cung cấp.
- Dùng cùng quy tắc ở writer, reader, scrubber, backup và recovery.
- Hỗ trợ đọc segment cũ nếu thay đổi segment size mà không đổi nội dung record.
- Version hóa format nếu block framing/checksum thay đổi.
- Giữ metric về segment count, average segment size, block read/write và rollover.
- Đưa benchmark vào quy trình kiểm tra trước khi đổi cấu hình quan trọng.
- Thử recovery và compaction với dữ liệu có kích thước lớn nhất dự kiến.

Không nhất thiết phải giữ block size và segment size bất biến mãi mãi. Có thể dùng manifest để mỗi generation ghi rõ layout của nó, rồi chuyển dần sang generation mới. Reader phải đọc đúng kích thước theo metadata của generation thay vì dùng một hằng số toàn cục.

## Checklist quyết định

Trước khi chốt cấu hình, hãy trả lời:

- Block size được dùng cho checksum, compression, index, I/O hay tất cả?
- Record size phân phối thế nào; có record lớn hơn block không?
- Random read có phải workload quan trọng không?
- Buffer size có được đo riêng với block size không?
- Segment size làm số file, startup và compaction thay đổi ra sao?
- Recovery có đáp ứng RTO khi scan segment cuối không?
- Force cadence và directory publish policy có giống production không?
- Memory/direct buffer và page cache có đủ headroom không?
- Full scrub và backup có hoàn thành trong cửa sổ cho phép không?
- Cấu hình có được thử với peak concurrency và mixed workload không?
- Kết quả có được lặp lại và xác minh correctness sau restart không?

## Kết luận

Block size quyết định độ hạt của đọc, checksum, compression và repair; segment size quyết định đơn vị rollover, quản lý file, recovery, compaction và retention. Chọn chúng bằng benchmark trên workload và thiết bị đại diện, tách riêng block logic, I/O buffer và segment, đồng thời giữ force policy cố định khi so sánh. Hãy đo throughput, p95/p99, read/write amplification, memory, số file, recovery, compaction và scrub; chạy warm/cold cùng workload hỗn hợp. Cấu hình tốt nhất là cấu hình đạt mọi SLO với headroom và correctness đã xác minh, không đơn thuần là cấu hình có MiB/s cao nhất trong một bài test.
