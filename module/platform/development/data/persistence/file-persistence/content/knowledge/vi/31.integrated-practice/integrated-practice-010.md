# Đo hiệu năng với chính sách đồng bộ và kích thước dữ liệu khác nhau

Hiệu năng của một file repository không chỉ phụ thuộc vào tốc độ ổ đĩa. Nó còn phụ thuộc vào thời điểm ứng dụng xác nhận một lần ghi đã hoàn tất, số record được gom trước khi đồng bộ, kích thước record, tổng dataset, working set, cache của hệ điều hành và số writer cùng hoạt động. Một benchmark chỉ đo thời gian gọi `FileChannel.write()` có thể cho kết quả rất cao nhưng không phản ánh độ trễ của một commit bền vững.

Bài thực hành này xây dựng một phép đo có kiểm soát để so sánh các chính sách đồng bộ: không gọi force, force sau mỗi record, force sau một batch và force cả nội dung lẫn metadata. Ta thay đổi kích thước record và tổng dữ liệu để quan sát khi workload còn nằm trong page cache, khi working set lớn dần và khi filesystem phải xử lý nhiều file hoặc metadata operation. Kết quả cần thể hiện cả throughput, latency phân vị, chi phí đồng bộ và mức bảo vệ dữ liệu mà mỗi policy thực sự cung cấp.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**, tập trung vào lưu trữ dữ liệu bền vững bằng Java **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt write, flush và force trong pipeline lưu trữ.
- Mô tả mức durability và cửa sổ mất dữ liệu của từng sync policy.
- Thiết kế benchmark thay đổi record size, dataset size, working set và access pattern.
- Đo throughput, P50/P95/P99 latency, bytes written, force latency và lock wait.
- Phân biệt microbenchmark JVM với benchmark repository end-to-end.
- Dùng JMH để đo chi phí ghi và force trong một workload có kiểm soát.
- Thiết kế group commit theo số record, số byte hoặc thời gian chờ tối đa.
- Nhận biết ảnh hưởng của page cache, metadata cache, GC và write amplification.
- Diễn giải kết quả mà không đánh đồng hiệu năng cao với durability tốt.
- Chọn policy phù hợp với yêu cầu mất dữ liệu tối đa và SLO của ứng dụng.

## 1. Cần đo điều gì?

Một lần ghi có thể đi qua nhiều tầng:

~~~text
Application
    |
    | serialize / checksum
    v
Java buffer
    |
    | write()
    v
Kernel page cache
    |
    | force() / fsync request
    v
Filesystem / block layer
    |
    v
Device or storage server cache
    |
    v
Persistent media
~~~

Thời gian của `write()` thường chỉ phản ánh việc dữ liệu được chép qua một số tầng đầu. `flush()` của buffered stream đẩy dữ liệu khỏi buffer của ứng dụng xuống stream/channel bên dưới; nó không mặc nhiên buộc thiết bị lưu trữ bền vững. `FileChannel.force()` yêu cầu cập nhật dữ liệu file tới storage theo semantics của provider và hệ điều hành.

Vì vậy, cần đo riêng:

- **Serialization time**: tạo byte record, encode và tính checksum.
- **Write time**: ghi byte qua API Java.
- **Force time**: thời gian yêu cầu đồng bộ dữ liệu/metadata.
- **Commit latency**: từ lúc caller gửi update tới lúc API được phép xác nhận thành công.
- **Queueing time**: thời gian request chờ writer hoặc group commit.
- **Recovery time**: thời gian khởi động và xác minh/replay dữ liệu sau restart.

Chỉ số quan trọng nhất phụ thuộc vào API contract. Nếu API chỉ được trả success sau khi force hoàn tất, benchmark phải tính force vào commit latency. Nếu API trả success ngay sau write rồi force ở nền, throughput có thể cao hơn nhưng caller đang nhận một mức durability thấp hơn.

## 2. Phân biệt write, flush và force

| Thao tác | Ý nghĩa | Có bảo đảm durable commit không? |
|---|---|---|
| Ghi vào Java buffer | Byte mới nằm trong buffer của ứng dụng | Không. |
| `BufferedOutputStream.flush()` / `Writer.flush()` | Đẩy buffer ứng dụng xuống stream bên dưới | Không tự bảo đảm. |
| `FileChannel.write()` | Ghi byte qua channel; dữ liệu có thể nằm trong page cache | Không tự bảo đảm. |
| `FileChannel.force(false)` | Yêu cầu force nội dung file; metadata không được yêu cầu force đầy đủ | Phụ thuộc contract và provider; không coi metadata đã durable. |
| `FileChannel.force(true)` | Yêu cầu force nội dung và metadata file | Mức yêu cầu cao hơn, nhưng vẫn phụ thuộc OS/provider/storage. |
| Đóng stream/channel | Giải phóng resource và thực hiện close semantics | Không thay thế force một cách portable. |

`force(false)` thường phù hợp khi nội dung file là phần cần đồng bộ và metadata có thể được tái tạo hoặc không cần bảo đảm tại cùng thời điểm. Với append, cập nhật file size hoặc metadata có thể quan trọng; cần xác minh semantics của filesystem và cân nhắc `force(true)`.

Java API không hứa rằng một lời gọi force trên network filesystem có cùng semantics như trên local device. Với network storage, server acknowledgement, cache controller, replication và failover policy ảnh hưởng đến durability. Benchmark phải ghi rõ storage provider và cấu hình.

## 3. Các chính sách đồng bộ cần so sánh

### Policy A: Không force trong mỗi lần ghi

Ứng dụng ghi record và có thể trả success trước khi gọi force. Dữ liệu thường được hệ điều hành ghi xuống storage sau đó.

- Throughput có thể cao vì nhiều write được gom ở kernel/storage layer.
- Latency đo tại API thấp, nhưng đây không phải latency của durable commit.
- Process crash, host crash hoặc power loss có thể làm mất dữ liệu chưa được đồng bộ.
- Phù hợp hơn với cache có thể dựng lại, dữ liệu tạm hoặc workload chấp nhận rõ ràng một cửa sổ mất dữ liệu.

Không được gọi policy này là durable commit chỉ vì `write()` hoặc `close()` đã trả về.

### Policy B: Force sau mỗi record

Sau mỗi record, writer gọi `force(false)` hoặc `force(true)` rồi mới xác nhận record đã commit.

- Dễ hiểu về ranh giới commit.
- Mỗi record chịu chi phí đồng bộ riêng.
- Throughput có thể giảm mạnh khi latency force chi phối.
- P99 latency thường nhạy với storage queue, cache flush và thiết bị chậm.

Đây là baseline tốt để so sánh durability mạnh theo từng record. Cần ghi rõ dùng force có metadata hay không.

Với append hoặc mở rộng file, kích thước file và metadata liên quan cũng có thể cần bền vững để recovery tìm được record cuối. `force(false)` không yêu cầu force metadata đầy đủ; chỉ dùng nó làm durable acknowledgement khi contract của provider và format đã chứng minh rằng metadata cần thiết vẫn được bảo vệ. Nếu chưa chứng minh được, dùng `force(true)` cho baseline nghiêm ngặt hơn.

### Policy C: Group commit theo batch

Writer ghi nhiều record rồi force một lần. Chỉ sau force, writer mới xác nhận các record trong batch đã commit.

- Chi phí force được chia cho nhiều record.
- Throughput thường tăng khi storage có chi phí force cố định đáng kể.
- Mỗi record có thể phải chờ batch đầy hoặc hết thời gian chờ.
- Batch lớn giảm số lần force nhưng tăng queueing delay và lượng dữ liệu đang chờ commit.

Group commit có thể gom theo số record, số byte hoặc giới hạn thời gian. Ví dụ, force khi đạt 64 record, 1 MiB hoặc 5 ms kể từ record đầu tiên. Đây chỉ là giá trị thử nghiệm; không phải cấu hình mặc định cho mọi hệ thống.

### Policy D: Force định kỳ

Writer ghi liên tục và force theo chu kỳ thời gian, chẳng hạn mỗi 100 ms hoặc mỗi giây.

Có hai cách xác định semantics:

1. **Ack sau force**: request chờ cho tới batch định kỳ tiếp theo. Durability của request đã trả success được giữ theo force contract, nhưng latency phụ thuộc thời điểm đến trong chu kỳ.
2. **Ack trước force**: request được báo thành công ngay sau write; dữ liệu có thể mất trong cửa sổ từ lần ack tới lần force kế tiếp.

Hai cách này không tương đương. Benchmark phải đo đúng điểm caller nhận acknowledgement và ghi rõ maximum acknowledged-data-loss window.

### Policy E: Force khi đóng hoặc checkpoint

Ứng dụng force khi đóng repository, rotate segment hoặc tạo snapshot checkpoint. Policy này phù hợp với dữ liệu có thể phục hồi từ nguồn khác hoặc workload có batch lifecycle rõ ràng. Nó không bảo đảm mỗi request đã trả success đều bền vững trước crash bất ngờ.

## 4. Durability và hiệu năng là hai trục riêng

| Policy | Thời điểm ack | Cửa sổ mất dữ liệu đã ack | Chi phí force |
|---|---|---|---|
| Không force | Sau write/buffer flush | Không có giới hạn bền vững portable; có thể mất các write đã ack | Thấp trong đường request. |
| Force từng record | Sau force của record | Theo durability contract của force/provider | Một force mỗi record. |
| Group commit | Sau force của batch | Các record đã ack thuộc batch đã force; batch chưa ack có thể mất | Một force cho nhiều record. |
| Force định kỳ, ack sau force | Sau force định kỳ | Các record đã ack nằm trước force thành công gần nhất | Force theo chu kỳ. |
| Force định kỳ, ack trước force | Sau write | Tối đa phụ thuộc chu kỳ và thời điểm crash; không phải durable ack | Force nền, có cửa sổ mất dữ liệu. |
| Force khi close/checkpoint | Thường sau khi workload kết thúc hoặc checkpoint | Có thể mất các update từ checkpoint gần nhất nếu crash trước lần force | Ít force hơn nhưng durability yếu hơn giữa các checkpoint. |

Không so sánh throughput giữa hai policy mà bỏ qua khác biệt ack semantics. Nếu một policy xác nhận request trước force và policy kia chỉ xác nhận sau force, số request/s không đo cùng một loại công việc.

## 5. Kích thước record ảnh hưởng ra sao?

Kích thước record quyết định số lần gọi API, overhead framing, checksum, số byte mỗi force và tỷ lệ metadata so với payload.

Một bộ giá trị đại diện để bắt đầu:

| Nhóm | Kích thước record mẫu | Điều cần quan sát |
|---|---:|---|
| Rất nhỏ | 128 B | Call overhead, framing và force chiếm tỷ trọng lớn. |
| Nhỏ | 1 KiB | Workload record phổ biến, nhiều record mỗi MiB. |
| Trung bình | 16 KiB | Cân bằng số lần gọi và payload. |
| Lớn | 256 KiB | Throughput byte, buffer copy và write batching. |
| Rất lớn | 1 MiB | Large write, allocation, GC và giới hạn batch byte. |

Đây là điểm lấy mẫu, không phải chuẩn sizing. Thay bằng phân bố kích thước record thật của ứng dụng nếu đã có dữ liệu.

Không chỉ benchmark một record size cố định. Workload thực tế thường có phân bố lệch: nhiều record nhỏ và một số payload lớn. Có thể dùng histogram kích thước từ dữ liệu đã ẩn danh hoặc tạo phân bố tổng hợp có seed cố định.

## 6. Tổng dataset và working set

Record size và dataset size là hai biến khác nhau. Với cùng record size, tăng số record sẽ làm thay đổi:

- Số file và directory entry nếu dùng file-per-record.
- Độ dài log và thời gian scan/recovery nếu dùng append-only.
- Kích thước snapshot và thời gian serialize/rewrite.
- Khả năng dữ liệu nằm trong page cache.
- Kích thước index và xác suất cache hit.
- Dung lượng staging, backup và compaction.

Nên đo ít nhất ba mức dataset:

1. **Nhỏ**: toàn bộ dataset và working set nằm thoải mái trong RAM.
2. **Gần giới hạn cache**: dataset hoặc working set tiến gần bộ nhớ có thể dành cho cache.
3. **Lớn hơn RAM**: working set vượt page cache để thấy rõ I/O storage.

Ví dụ cho một máy có 16 GiB RAM có thể thử 128 MiB, 4 GiB và 32 GiB nếu storage đủ dung lượng. Hãy chọn theo máy benchmark; không dùng các con số này như ngưỡng chung.

Phân biệt **dataset size** với **working-set size**. Dataset 100 GiB nhưng workload chỉ đọc lặp 1 GiB nóng có thể gần như cache-resident. Ngược lại, dataset 4 GiB với truy cập ngẫu nhiên toàn bộ có thể tạo nhiều cache miss.

Với file-per-record, thêm trục số lượng file và số file mỗi directory. Với log/snapshot đơn file, tổng byte và access pattern thường quan trọng hơn số file.

## 7. Access pattern và read workload

Benchmark nên có các pattern:

- **Sequential append**: ghi record nối tiếp vào log.
- **Sequential read**: scan log hoặc snapshot.
- **Random lookup**: đọc record theo ID ngẫu nhiên.
- **Hot-set lookup**: phần lớn request tập trung vào một tập nhỏ record.
- **Random update**: cập nhật record phân tán.
- **Mixed read/write**: reader và writer cùng chạy.
- **Metadata-heavy**: create/stat/open/rename/delete nhiều file nhỏ.

Sync policy chủ yếu ảnh hưởng write path, nhưng read path có thể bị ảnh hưởng gián tiếp bởi writeback, lock contention, page-cache pressure và metadata update. Vì vậy, hãy đo read latency trong khi writer hoạt động, không chỉ đo read-only và write-only.

## 8. Ma trận benchmark

Không nhất thiết chạy toàn bộ tích Descartes của mọi biến. Hãy bắt đầu với ma trận gọn, sau đó mở rộng quanh các điểm bất thường:

| Trục | Giá trị thử nghiệm |
|---|---|
| Sync policy | NONE, force(false) mỗi record, force(true) mỗi record, group commit, periodic force. |
| Record size | 128 B, 1 KiB, 16 KiB, 256 KiB; thêm 1 MiB nếu phù hợp. |
| Batch size | 1, 16, 64, 256 record hoặc giới hạn theo byte. |
| Batch delay | 0, 1, 5, 20 ms; đo queueing và commit latency. |
| Dataset | Nhỏ hơn RAM, gần giới hạn cache, lớn hơn RAM. |
| Access pattern | Sequential, random, hot-set và mixed. |
| Concurrency | 1 writer, nhiều producer/1 writer, nhiều process nếu provider hỗ trợ. |
| Storage | Local filesystem và đúng volume/provider dự kiến triển khai. |

Để so sánh công bằng, giữ cố định record content, checksum, serialization, directory layout và số request. Chỉ thay biến đang nghiên cứu. Nếu một policy dùng compression hoặc checksum còn policy khác không dùng, kết quả không còn cô lập chi phí sync.

Với file-per-record, không ép số file quá lớn khi chỉ muốn đo force latency. Chạy riêng metadata benchmark với số file thực tế dự kiến. Với log, chạy cả file mới và log đã lớn để xem tác động của file size và storage capacity.

## 9. Chuẩn bị môi trường đo

Ghi lại các thông tin sau cùng mỗi kết quả:

- CPU, số core, RAM và kiến trúc máy.
- OS, kernel, JVM vendor/version và JVM flags.
- Filesystem, mount options, volume driver hoặc network storage protocol.
- Loại thiết bị, controller/cache policy và dung lượng trống.
- Power profile, CPU governor nếu có.
- Antivirus/indexer/backup agent có đang scan thư mục benchmark không.
- Storage encryption, compression, deduplication và replication settings.
- Số process/host đang dùng cùng storage.

Dùng một thư mục benchmark riêng, có dung lượng đủ cho file tạm và dữ liệu đo. Không chạy benchmark phá hoại trên repository production. Tắt hoặc tránh workload nền nếu được phép; nếu không thể, ghi lại và lặp test vào nhiều thời điểm.

Không so kết quả từ local SSD với network share rồi quy toàn bộ chênh lệch cho sync policy. So sánh policy trên cùng storage trước, sau đó mới so storage provider.

## 10. Warm-up, cache và thứ tự chạy

JVM cần warm-up để JIT compile và ổn định đường code. Storage cũng có cache riêng:

- Java heap và JIT code cache.
- OS page cache.
- Filesystem metadata cache.
- Controller/device cache.
- Cache của network storage server.

Thực hiện riêng:

1. **Warm-cache run**: lặp workload trên cùng dataset để đo hành vi khi cache nóng.
2. **Cold/large-working-set run**: dùng dataset/working set đủ lớn hoặc môi trường sạch để giảm cache hit.
3. **Steady-state run**: chạy đủ lâu để writeback, queue và compaction đạt trạng thái ổn định.

Không dùng một lệnh xóa page cache tùy tiện trên máy production. Nếu cần cold-cache test, dùng máy thử nghiệm và quy trình được quản trị hệ thống phê duyệt. Ghi rõ cache được làm lạnh bằng cách nào; “restart JVM” không có nghĩa là OS page cache đã bị xóa.

Chạy các policy theo thứ tự xáo trộn hoặc luân phiên. Nếu luôn chạy NONE trước rồi force(true) cuối cùng, nhiệt độ thiết bị, cache và background writeback có thể tạo bias. Lặp nhiều lần và báo median/percentile giữa các lần chạy.

## 11. Các chỉ số cần thu thập

| Chỉ số | Định nghĩa | Dùng để hiểu |
|---|---|---|
| Records/s | Số record hoàn tất mỗi giây | Throughput nghiệp vụ. |
| MiB/s | Byte payload hoàn tất mỗi giây | Throughput dữ liệu. |
| Commit latency | Từ submit tới ack sau commit | Trải nghiệm caller và durability path. |
| P50/P95/P99 | Phân vị latency | Tail latency và outlier. |
| Force latency | Thời gian riêng của force | Chi phí sync trực tiếp. |
| Queue wait | Thời gian chờ batch/writer/lock | Chi phí gom batch và contention. |
| Bytes written | Byte thực tế ghi hoặc ước tính từ thiết bị | Write amplification. |
| CPU time | CPU cho serialize/checksum/coordination | Chi phí xử lý ngoài storage. |
| GC pause/allocation | Pause và byte allocation | Ảnh hưởng của buffer/payload. |
| Recovery time | Từ process start tới ready | Khả năng phục hồi. |
| Error/retry | IOException, timeout, checksum/recovery error | Tính ổn định. |

Không chỉ báo latency trung bình. Một policy có mean thấp nhưng P99 rất cao có thể làm request timeout. Dùng histogram đủ số mẫu và cùng cách tính percentile cho tất cả policy.

Với group commit, đo hai góc:

- **Batch commit latency**: từ lúc batch bắt đầu tới khi force hoàn tất.
- **Per-record end-to-end latency**: từ khi từng producer submit tới khi record được ack.

Record đầu tiên trong batch thường chờ lâu hơn record cuối. Chỉ báo batch latency sẽ che mất queueing delay của producer.

## 12. Throughput phải gắn với acknowledgement

Ví dụ:

~~~text
Policy A: write -> ack -> force later
Policy B: write -> force -> ack
~~~

Policy A có thể báo nhiều request/s hơn vì nó xác nhận trước khi dữ liệu được force. Đây không phải so sánh ngang bằng nếu ứng dụng yêu cầu mỗi success là durable.

Định nghĩa throughput là số operation **đã đạt acknowledgement contract** trong một giây. Nếu policy ack trước force, báo riêng số request ack và số request đã được force tới thời điểm đo.

## 13. Group commit: batch count, byte và time

Một writer gom request vào queue và force khi một trong các ngưỡng đạt tới:

- Đủ N record.
- Tổng payload đạt B byte.
- Thời gian từ record đầu tiên đạt T.
- Có yêu cầu shutdown/checkpoint cần drain queue.

Pseudo-flow:

~~~text
Producers
   |
   v
Bounded queue
   |
   v
Single writer
   |
   +-- collect until count/bytes/deadline
   |
   v
Write every record in batch
   |
   v
force(false or true)
   |
   v
Complete all batch acknowledgements
~~~

Chỉ hoàn tất future/response sau khi force thành công nếu contract yêu cầu durable acknowledgement. Nếu force thất bại, fail cả batch hoặc chuyển repository sang trạng thái cần reconcile; không báo một phần batch thành công khi chưa có commit protocol phân biệt record nào đã commit.

Nếu batch dùng `force(false)`, cùng lưu ý về metadata/file length vẫn áp dụng; batch force không tự làm cho metadata durable.

Queue phải bounded. Nếu producer nhanh hơn storage, queue không giới hạn sẽ biến backlog thành memory exhaustion. Chọn backpressure policy như block, reject hoặc timeout; đo cả queue depth và rejected request.

Khi batch lớn hơn, force cost trên mỗi record có thể giảm nhưng queueing delay tăng. Tìm điểm cân bằng theo SLO latency và giới hạn mất dữ liệu. Đừng tối ưu records/s bằng cách tăng batch mà không đo P99.

## 14. Ví dụ JMH: đo write và force theo batch

JMH phù hợp để đo một đoạn code lặp lại trong JVM, ví dụ ghi payload đã serialize và gọi force. Ví dụ dưới đây đo batch đồng bộ trên một channel riêng cho mỗi thread benchmark. Mỗi invocation là một batch; JMH throughput vì vậy là batch/giây. Nhân với batch size để ước lượng record/giây.

Ví dụ cần JMH trong test/benchmark classpath. Payload được tạo trước khi đo để tách chi phí serialization khỏi write/force. Benchmark này không mô phỏng contention của nhiều producer trên một writer chung.

Tham số `benchmarkDirectory` phải trỏ tới thư mục trên filesystem/volume đang được đánh giá. Khi chạy JMH, truyền `-p benchmarkDirectory=<duong-dan-benchmark-tren-storage-muc-tieu>`; không để mặc định nếu thư mục làm việc nằm trên volume khác. Dùng thư mục thử nghiệm riêng và bảo đảm đủ dung lượng trống.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.TearDown;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode({Mode.Throughput, Mode.SampleTime})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 5)
@Measurement(iterations = 5, time = 5)
@Fork(3)
public class FileSyncBenchmark {
    @Param({"128", "1024", "16384", "262144"})
    public int recordSize;

    @Param({"1", "16", "128"})
    public int batchSize;

    @Param({"NONE", "DATA", "DATA_AND_METADATA"})
    public String syncPolicy;

    @Param({"./benchmark-data"})
    public String benchmarkDirectory;

    private Path file;
    private FileChannel channel;
    private ByteBuffer payload;

    @Setup(Level.Trial)
    public void setupTrial() throws IOException {
        Path directory = Paths.get(benchmarkDirectory);
        Files.createDirectories(directory);
        file = Files.createTempFile(directory, "file-sync-bench-", ".dat");
        channel = FileChannel.open(
                file,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING);

        byte[] bytes = new byte[recordSize];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) (i * 31);
        }
        payload = ByteBuffer.wrap(bytes);
    }

    @Setup(Level.Iteration)
    public void resetIteration() throws IOException {
        channel.truncate(0);
        channel.position(0);
    }

    @Benchmark
    public void appendAndCommitBatch() throws IOException {
        for (int record = 0; record < batchSize; record++) {
            payload.clear();
            while (payload.hasRemaining()) {
                int written = channel.write(payload);
                if (written == 0) {
                    throw new IOException("File write made no progress");
                }
            }
        }

        if ("DATA".equals(syncPolicy)) {
            channel.force(false);
        } else if ("DATA_AND_METADATA".equals(syncPolicy)) {
            channel.force(true);
        } else if (!"NONE".equals(syncPolicy)) {
            throw new IllegalArgumentException(
                    "Unknown sync policy: " + syncPolicy);
        }
    }

    @TearDown(Level.Trial)
    public void tearDownTrial() throws IOException {
        if (channel != null) {
            channel.close();
        }
        if (file != null) {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Diễn giải:

- `batchSize=1` và policy DATA/DATA_AND_METADATA gần với force từng record.
- `batchSize>1` đo batch ghi rồi force một lần.
- Policy NONE đo write path không có force; không được coi là durable commit.
- DATA gọi `force(false)`; DATA_AND_METADATA gọi `force(true)`.
- Mỗi thread có file riêng, nên benchmark không đo lock contention hoặc multi-writer coordination.
- Payload cố định, không bao gồm framing, checksum, serialization hay index.
- File được truncate giữa iteration; đây chủ yếu là warm-cache microbenchmark, không phải cold-storage benchmark.

Chạy thêm một benchmark serialize/checksum riêng để biết chi phí CPU. Sau đó chạy macrobenchmark với repository thật để đo lock, directory layout, index, group queue và nhiều process.

## 15. Đo group commit với nhiều producer

JMH ở trên gom batch trong một thread. Để đo hệ thống group commit thật, cần ít nhất một writer thread và nhiều producer:

1. Producer tạo request và ghi timestamp monotonic lúc submit.
2. Producer gửi request vào bounded queue.
3. Writer lấy request đầu tiên rồi gom theo count/byte/deadline.
4. Writer ghi toàn bộ record trong batch.
5. Writer gọi force đúng policy.
6. Writer hoàn tất future của từng request sau force.
7. Producer ghi timestamp lúc nhận kết quả.

Per-record latency là thời gian từ bước 1 đến bước 7. Nó bao gồm queue wait, batch wait, write và force. Đo riêng các thành phần này để biết batch lớn đang tiết kiệm force hay chỉ đẩy latency sang queue.

Không dùng timestamp từ nhiều host để tính latency nếu clock không được đồng bộ chính xác. Trong benchmark cùng JVM, dùng `System.nanoTime()` cho khoảng thời gian; không dùng wall-clock time để đo duration.

## 16. Tách chi phí serialization, checksum và sync

Thực hiện các phép đo riêng:

| Run | Công việc trong vùng đo | Mục đích |
|---|---|---|
| CPU-only | Serialize payload vào byte array | Chi phí encoding. |
| Checksum-only | Hash payload đã có | Chi phí integrity. |
| Write-only | FileChannel.write, không force | Write path và page cache. |
| Force-only | Force dữ liệu đã ghi trước đó | Chi phí đồng bộ trên file hiện có. |
| Write + force | Write rồi force theo policy | Đường commit. |
| End-to-end | Repository API, lock, index và ack | Hiệu năng người dùng thực tế. |

Không trừ đơn giản thời gian CPU khỏi tổng để suy ra force time nếu các bước chạy song song hoặc bị ảnh hưởng bởi cache/queue. Đo riêng để hiểu xu hướng, rồi vẫn báo end-to-end.

## 17. Ảnh hưởng của số record và layout

Hai dataset có cùng tổng dung lượng nhưng layout khác nhau có thể cho hiệu năng rất khác:

| Layout | Biến cần kiểm tra |
|---|---|
| Một snapshot lớn | Serialize/rewrite bytes, sequential I/O, temp space và atomic replace. |
| Một file mỗi record | File count, directory fan-out, open/stat/close và backup metadata. |
| Append-only log | File length, append position, scan/replay và tail recovery. |
| Segmented log | Segment size, rotation frequency, manifest và retention. |
| Snapshot + WAL | WAL growth, checkpoint frequency, replay length và force cadence. |
| Immutable generations | Copy-on-write ratio, số generation giữ lại, pointer publication và GC. |

Khi so sánh, tạo cùng logical dataset và cùng workload. Nếu layout có index, index phải được xây và cập nhật theo cùng consistency contract; đừng bỏ index ở một model để làm benchmark nhẹ hơn.

## 18. Cache và writeback có thể làm sai kết luận

Một write-only benchmark ngắn có thể đo tốc độ copy vào page cache thay vì tốc độ storage có thể duy trì lâu dài. Khi kernel bắt đầu writeback, throughput có thể giảm và latency tăng.

Để nhận biết:

- Chạy đủ lâu để dữ liệu ghi vượt đáng kể cache budget.
- Theo dõi dirty pages/writeback và device utilization bằng công cụ hệ điều hành phù hợp.
- Đo cả warm-cache và large-working-set.
- Quan sát throughput theo từng cửa sổ thời gian, không chỉ tổng trung bình.
- Chạy lại sau khi storage đã drain pending writes.

Không chủ động flush toàn bộ cache bằng thao tác đặc quyền trên host production. Dùng môi trường benchmark riêng và ghi cách reset cache.

## 19. Force latency và tail latency

Force có thể có latency không ổn định do:

- Storage flush queue.
- Controller cache policy.
- Device garbage collection hoặc internal compaction.
- Network round trip và server queue.
- Filesystem journal/metadata update.
- Các process khác cùng ghi storage.

Do đó, ghi histogram của force và commit latency. Nếu P50 thấp nhưng P99 cao, tìm xem outlier trùng với queue depth, device busy, checkpoint, backup hay network retransmission không.

Không lấy một lần force nhanh làm bằng chứng cho durability hoặc performance ổn định. Cần nhiều iteration, nhiều fork/process và thời gian chạy đủ dài.

## 20. Throughput, batch size và điểm cân bằng

Với group commit, tổng thời gian force được chia cho nhiều record nhưng batch phải chờ đủ dữ liệu. Có thể mô tả sơ bộ:

~~~text
effective record cost
  = write cost per record
  + force cost per batch / records per batch
  + queueing and coordination cost
~~~

Khi batch size tăng:

- Force calls trên mỗi record giảm.
- Throughput có thể tăng tới khi storage hoặc CPU trở thành bottleneck.
- Queue wait và commit latency có thể tăng.
- Memory queue và batch buffer cần nhiều dung lượng hơn.
- Một lỗi force có thể ảnh hưởng nhiều request cùng batch.

Tìm batch size đáp ứng đồng thời throughput target, P99 latency và durability contract. Có thể dùng ngưỡng byte thay vì record count nếu kích thước record biến thiên lớn.

## 21. Đo recovery và chi phí vận hành

Một policy nhanh khi ghi có thể tạo nhiều WAL hoặc pending data khiến recovery tốn thời gian. Đo:

- Process start tới lúc repository ready.
- Bytes/records phải scan hoặc replay.
- Thời gian checksum verification.
- Thời gian rebuild index.
- Số temp/staging file phải dọn.
- Thời gian checkpoint/compaction.
- Backup và restore time.

Đặt recovery target trước khi benchmark. Nếu yêu cầu ready trong 60 giây, một mô hình replay 30 phút log là không đạt dù throughput write rất cao.

## 22. Thử nghiệm crash và durability riêng với benchmark

Benchmark performance không chứng minh dữ liệu sống sót qua mất điện. Thiết kế fault-injection test riêng:

- Kill process trước write.
- Kill process giữa record.
- Kill process sau write nhưng trước force.
- Kill process sau force nhưng trước ack.
- Kill process sau ack.
- Restart host hoặc storage service trong môi trường thử nghiệm phù hợp.

Sau mỗi lần, scan record framing, sequence, checksum và operation ID. Đếm:

- Record đã ack còn tồn tại.
- Record chưa ack có thể tồn tại một phần hoặc toàn bộ.
- Record hỏng hoặc trùng.
- Index/manifest có trỏ tới dữ liệu hợp lệ không.

Không thực hiện power-cut test trên thiết bị chứa dữ liệu quan trọng. Nếu durability contract bao gồm power loss, cần lab phần cứng và quy trình test được phê duyệt. Force API chỉ là một phần của contract; controller và storage server cũng phải tuân thủ.

## 23. Sai lầm phổ biến khi benchmark

### So write-only với durable commit

Write không force có thể trả nhanh nhưng chưa thực hiện cùng công việc. So sánh commit latency theo cùng ack contract.

### Dùng flush thay cho force

Flush chỉ đẩy application buffer. Nó không mặc nhiên đồng bộ tới persistent media.

### Đo quá ít record

Workload ngắn có thể nằm hoàn toàn trong page cache. Chạy đủ lâu và tăng dataset/working set.

### Chỉ dùng một kích thước record

Record nhỏ nhạy với call/metadata/force overhead; record lớn nhạy với byte throughput và memory copy. Đo nhiều mức.

### Không đo P99

Mean không thể hiện tail latency. Ghi P50/P95/P99 và timeout/error.

### Không đo queue wait của group commit

Force cost giảm nhưng producer có thể phải đợi batch. Đo từ submit tới ack.

### Trộn serialization vào một policy nhưng bỏ ở policy khác

Giữ payload và framing như nhau hoặc đo các thành phần riêng.

### Chạy policy theo một thứ tự cố định

Cache và thiết bị thay đổi theo thời gian. Xáo trộn thứ tự, lặp lại và ghi môi trường.

### Dùng benchmark micro để kết luận về multi-process

Một thread ghi file riêng không mô phỏng lock contention, shared directory hay cross-process coordination. Cần macrobenchmark trên topology thực.

### Coi force thành công là chứng minh power-loss safety

Kết quả còn phụ thuộc OS, filesystem, controller, server và thiết bị. Cần fault-injection phù hợp.

## 24. Mẫu báo cáo benchmark

Mỗi kết quả nên ghi:

| Trường | Ví dụ nội dung |
|---|---|
| Environment ID | Host, OS, JVM, filesystem/provider và storage device. |
| Dataset | Tổng byte, record count, record size distribution. |
| Working set | Phần trăm dataset được truy cập thường xuyên. |
| Access pattern | Sequential append, random lookup, mixed. |
| Sync policy | NONE, force(false), force(true), group commit count/bytes/time. |
| Ack contract | Ack trước force hay sau force. |
| Concurrency | Producer, writer, process và host count. |
| Throughput | Records/s, MiB/s và batches/s. |
| Latency | P50/P95/P99 commit, force và queue wait. |
| Resource | CPU, GC, memory, device utilization và queue depth. |
| Recovery | Startup, replay, verify và index rebuild time. |
| Correctness | Record loss/corruption/duplicate sau fault injection. |
| Repetitions | Warm-up, measurement iterations, forks và test order. |

Không gộp các run có dataset, cache state hoặc ack semantics khác nhau vào một trung bình.

## 25. Diễn giải kết quả và chọn policy

Một số pattern thường gặp:

- Nếu NONE nhanh hơn nhiều so với force từng record, storage có chi phí đồng bộ đáng kể; thử group commit.
- Nếu group commit tăng throughput nhưng P99 vượt SLO, giảm batch delay hoặc batch size.
- Nếu force(true) chậm hơn force(false), xác định metadata nào thực sự cần durability và kiểm tra contract trước khi chọn.
- Nếu record nhỏ có throughput thấp, đo overhead framing, checksum, system call và metadata.
- Nếu dataset lớn làm latency tăng, kiểm tra page-cache hit, index size, directory fan-out và storage queue.
- Nếu read latency tăng trong lúc write, xem xét writeback pressure, lock scope và shared-device contention.
- Nếu benchmark local tốt nhưng shared volume kém, đo network round trip, server cache, lock và metadata operations riêng.

Không có một policy luôn tối ưu. Dữ liệu có thể dựng lại có thể dùng write-behind với loss window được chấp nhận. Dữ liệu nghiệp vụ quan trọng thường cần durable acknowledgement. Group commit thường là điểm cân bằng tốt để thử khi force từng record quá đắt nhưng request vẫn phải chờ commit.

## 26. Quy trình thực hành từ đầu tới cuối

1. Viết durability contract: operation nào được ack, dữ liệu nào có thể mất và tối đa bao lâu.
2. Chọn format record cố định có length, sequence/ID và checksum.
3. Tạo dataset với nhiều record size và tổng dataset size.
4. Xác định working set, random/sequential access và concurrency.
5. Chạy write-only baseline không force; ghi rõ đây không phải durable commit.
6. Chạy force(false) và force(true) sau mỗi record.
7. Chạy group commit theo batch count, byte và delay.
8. Chạy periodic force với cả ack-after-force và ack-before-force nếu ứng dụng cân nhắc hai semantics này.
9. Đo throughput, P50/P95/P99, force latency, queue wait, CPU/GC và storage metrics.
10. Lặp lại trên warm-cache và large-working-set dataset.
11. Chạy read workload khi writer đang hoạt động.
12. Đo restart, recovery, backup và restore.
13. Chạy fault injection để xác minh record đã ack.
14. Chọn policy theo correctness contract và SLO, ghi rõ trade-off.

## Bài tập thực hành

Xây một chương trình Java 11 ghi record cố định vào file log. Mỗi record có magic, version, length, sequence, payload và checksum. Dùng cùng một payload generator cho tất cả run. So sánh bốn policy: không force, force(false) mỗi record, force(true) mỗi record và group commit. Với group commit, thử batch 1, 16, 64 và 256 record; thêm giới hạn byte và thời gian chờ.

Chạy các record size 128 B, 1 KiB, 16 KiB và 256 KiB. Tạo dataset nhỏ hơn RAM, gần giới hạn cache và lớn hơn RAM trên máy thử nghiệm. Với file-per-record, thêm biến số file và số file mỗi directory. Với append log, chạy sequential append và recovery scan. Giữ cùng record content, checksum, số operation và ack semantics.

Thu thập records/s, MiB/s, P50/P95/P99 commit latency, force latency, queue wait, bytes written, CPU, GC, recovery time và số lỗi. Chạy ít nhất vài lần sau warm-up và xáo trộn thứ tự policy. Sau đó kill process tại các điểm trước force, sau force và sau ack; restart, scan checksum và xác minh không mất record đã ack theo contract. Viết báo cáo nêu policy nào đạt SLO, policy nào có durability phù hợp, batch size nào tạo cân bằng tốt và giới hạn của kết quả trên filesystem đã thử.
