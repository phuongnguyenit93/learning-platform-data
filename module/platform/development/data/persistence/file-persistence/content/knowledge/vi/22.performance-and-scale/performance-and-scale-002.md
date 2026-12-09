# Phân biệt tải tuần tự, ngẫu nhiên và hỗn hợp

Hiệu năng lưu trữ bằng tệp phụ thuộc nhiều vào cách ứng dụng truy cập dữ liệu. Một chương trình đọc hoặc ghi các vùng byte liên tiếp tạo ra tải **tuần tự**. Một chương trình nhảy tới nhiều offset phân tán tạo ra tải **ngẫu nhiên**. Nhiều ứng dụng thực tế kết hợp cả hai: đọc log theo thứ tự, tra cứu index ở offset bất kỳ, cập nhật một số record rồi ghi thêm event mới. Đây là tải **hỗn hợp**.

Ba kiểu tải có thể dùng cùng một API Java nhưng tạo áp lực rất khác lên filesystem, page cache, thiết bị lưu trữ và cấu trúc dữ liệu. Nếu chọn sai kiểu truy cập, một thiết kế có thể chạy nhanh trong benchmark tuần tự nhưng chậm khi phục vụ truy vấn ngẫu nhiên; hoặc có throughput cao khi ghi nối tiếp nhưng latency tăng mạnh khi vừa đọc vừa ghi.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Cần hiểu đặc điểm của tải tuần tự, ngẫu nhiên và hỗn hợp để chọn cách tổ chức file, buffer, index, mức đồng thời, chính sách đồng bộ và phương pháp benchmark phù hợp.

## 1. Ba kiểu tải khác nhau ở đâu?

Điểm khác biệt chính là **mối quan hệ giữa vị trí I/O hiện tại và vị trí I/O tiếp theo**.

- **Tuần tự (sequential):** các lần đọc/ghi đi qua vùng dữ liệu kế tiếp hoặc gần nhau. Ví dụ đọc log từ đầu tới cuối, ghi snapshot mới, copy một file lớn.
- **Ngẫu nhiên (random):** mỗi thao tác có thể truy cập một offset khác, khó dự đoán từ thao tác trước. Ví dụ tra cứu record theo ID qua index, đọc một block bất kỳ hoặc cập nhật slot cố định.
- **Hỗn hợp (mixed):** workload chứa nhiều thao tác với pattern khác nhau, hoặc trộn đọc và ghi trên cùng tập dữ liệu. Ví dụ 80% đọc ngẫu nhiên, 15% ghi ngẫu nhiên và 5% quét tuần tự.

| Kiểu tải | Ví dụ trong ứng dụng | Chỉ số thường quan tâm |
|---|---|---|
| Tuần tự | Append log, replay log, export, backup, snapshot | Throughput MB/s, thời gian hoàn tất, latency theo batch |
| Ngẫu nhiên | Index lookup, đọc record theo ID, cập nhật slot | IOPS, latency p95/p99, queue depth |
| Hỗn hợp | Đọc index, cập nhật record, append event, background scan | Throughput tổng, latency theo loại thao tác, độ công bằng và tail latency |

Không có kiểu nào luôn nhanh nhất. Hiệu năng còn phụ thuộc thiết bị, filesystem, kích thước request, buffer, queue depth, concurrency, cache và yêu cầu durability.

## 2. Tải tuần tự

### 2.1. Cách hoạt động

Với I/O tuần tự, ứng dụng xử lý các vùng dữ liệu liền kề:

~~~text
Offset:
0       4 KiB   8 KiB   12 KiB  16 KiB
|--------|--------|--------|--------|
   Read 1  Read 2  Read 3  Read 4
       -----> -----> -----> ----->
~~~

Ví dụ, một log append-only có thể ghi frame tiếp theo vào cuối file. Khi khởi động, recovery đọc từ đầu log hoặc từ checkpoint tới cuối. Một tác vụ backup có thể đọc file theo block 256 KiB hoặc 1 MiB.

Thiết bị và hệ điều hành thường có thể dự đoán vùng kế tiếp, gom các yêu cầu liền kề và thực hiện read-ahead. Với HDD, truy cập tuần tự giảm số lần đầu đọc phải di chuyển. Với SSD/NVMe, truy cập tuần tự cũng có thể tăng hiệu quả truyền dữ liệu và giảm chi phí xử lý mỗi byte, dù SSD không có độ trễ seek cơ học như HDD.

### 2.2. Ví dụ phù hợp

- Ghi append-only log.
- Đọc journal để replay transaction.
- Ghi snapshot hoặc file export.
- Tính checksum toàn file.
- Sao chép hoặc backup dữ liệu.
- Quét record theo sequence.
- Compaction: đọc các segment cũ rồi ghi segment mới.

### 2.3. Java FileChannel: ghi tuần tự

FileChannel cho phép ghi ByteBuffer tại vị trí hiện tại của channel. Một lần write có thể ghi ít byte hơn số byte còn lại trong buffer, nên cần lặp tới khi buffer hết.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new IOException("Kênh kết thúc khi đang ghi");
        }
        if (written == 0) {
            throw new IOException("Ghi không tiến triển");
        }
    }
}

static long writeSequential(Path file, byte[] data)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(data);
        writeFully(channel, buffer);

        return channel.size();
    }
}
~~~

Ví dụ này ghi một mảng byte đã có sẵn. Với file lớn, không nên nạp toàn bộ dữ liệu vào heap. Hãy chia dữ liệu thành các block có kích thước cố định và tái sử dụng ByteBuffer.

Nếu file cần bền vững qua sự cố mất điện theo hợp đồng của ứng dụng, gọi channel.force(false) hoặc force(true) sau khi ghi theo chính sách đã chọn. Việc channel đóng bình thường không tự thay thế force.

### 2.4. Java FileChannel: đọc tuần tự theo block

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long readSequential(Path file) throws IOException {
    long total = 0;
    ByteBuffer buffer = ByteBuffer.allocateDirect(256 * 1024);

    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ)) {

        int count;
        while ((count = channel.read(buffer)) != -1) {
            if (count == 0) {
                throw new IOException("Đọc không tiến triển");
            }

            total += count;
            buffer.clear();
        }
    }

    return total;
}
~~~

Ví dụ chỉ đếm byte để minh họa pattern. Khi parse record, cần giữ lại phần byte chưa đủ thành frame giữa hai lần đọc; không giả định một lần read trả về đúng một record.

allocateDirect tạo direct buffer, có thể giảm một số lần copy giữa heap và native I/O ở một số đường đi. Nó **không đồng nghĩa** với direct I/O bỏ qua page cache, và không bảo đảm nhanh hơn trong mọi trường hợp. Hãy đo trên môi trường thực tế.

## 3. Tải ngẫu nhiên

### 3.1. Cách hoạt động

Tải ngẫu nhiên truy cập các offset không liền nhau:

~~~text
File:
0       4 KiB   8 KiB   12 KiB  16 KiB  20 KiB
|--------|--------|--------|--------|--------|
    ^                       ^       ^
    |                       |       |
  Read A                  Read B  Read C
~~~

Một ứng dụng có thể dùng index để tìm offset của record theo ID. Sau đó, nó đọc trực tiếp frame ở offset đó thay vì quét từ đầu file.

Với HDD, mỗi lần nhảy xa có thể gây seek và tăng latency đáng kể. Với SSD, không có seek cơ học, nhưng random I/O vẫn có thể chịu chi phí xử lý request, mapping flash, queueing, filesystem metadata và truy cập nhiều block khác nhau. NVMe hỗ trợ nhiều queue và request đồng thời, vì vậy mức đồng thời và queue depth có thể ảnh hưởng rõ đến kết quả.

### 3.2. Ví dụ phù hợp

- Đọc record theo primary key qua index.
- Tra cứu block theo offset.
- Cập nhật một record có vị trí cố định.
- Đọc header hoặc metadata tại vị trí đã biết.
- Phục vụ nhiều truy vấn độc lập tới các vùng khác nhau.
- Đọc page trong một file có cấu trúc như B-tree hoặc hash index.

### 3.3. Java FileChannel: đọc tại vị trí xác định

FileChannel có overload read(ByteBuffer, long position). Thao tác này đọc tại offset được chỉ định mà không thay đổi vị trí hiện tại của channel.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(
        FileChannel channel, ByteBuffer buffer, long position)
        throws IOException {
    long cursor = position;

    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, cursor);

        if (count < 0) {
            throw new EOFException("Không đủ byte tại offset " + position);
        }
        if (count == 0) {
            throw new IOException("Đọc không tiến triển");
        }

        cursor += count;
    }

    buffer.flip();
}

static ByteBuffer readRecord(
        FileChannel channel, long offset, int recordSize)
        throws IOException {
    if (offset < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Offset hoặc size không hợp lệ");
    }
    if (offset > Long.MAX_VALUE - recordSize) {
        throw new IllegalArgumentException("Offset vượt miền long");
    }

    ByteBuffer buffer = ByteBuffer.allocate(recordSize);
    readFullyAt(channel, buffer, offset);
    return buffer;
}
~~~

Trước khi cấp phát buffer, cần kiểm tra recordSize nằm trong giới hạn của format và offset không vượt kích thước file theo quy tắc ứng dụng. Nếu record có length thay đổi, đọc header cố định trước, kiểm tra length, rồi mới đọc phần còn lại.

Positional read hữu ích khi nhiều thread đọc các vùng khác nhau trên cùng FileChannel. Tuy vậy, buffer không được chia sẻ đồng thời nếu không có đồng bộ; và file vẫn cần snapshot hoặc giao thức khóa nếu writer có thể thay đổi nội dung trong lúc đọc.

### 3.4. Java FileChannel: ghi tại vị trí xác định

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFullyAt(
        FileChannel channel, ByteBuffer buffer, long position)
        throws IOException {
    long cursor = position;

    while (buffer.hasRemaining()) {
        int count = channel.write(buffer, cursor);
        if (count < 0) {
            throw new IOException("Kênh kết thúc khi đang ghi");
        }
        if (count == 0) {
            throw new IOException("Ghi không tiến triển");
        }
        cursor += count;
    }
}
~~~

Nếu record có kích thước cố định, có thể tính offset từ record index:

~~~java
static long offsetOf(long recordIndex, int recordSize) {
    if (recordIndex < 0 || recordSize <= 0) {
        throw new IllegalArgumentException();
    }
    return Math.multiplyExact(recordIndex, (long) recordSize);
}
~~~

Math.multiplyExact phát hiện overflow thay vì để offset âm hoặc sai. Cần bảo đảm file đã được cấp phát hoặc có kích thước phù hợp trước khi ghi vào slot. Ghi tại offset không tự tạo record atomic: nếu crash giữa các byte, record có thể bị ghi dở. Dùng checksum, version/sequence, copy-on-write hoặc journal để phát hiện và phục hồi.

Nếu offset nằm ngoài EOF, thao tác ghi có thể mở rộng file và tạo vùng trống (sparse region) tùy filesystem; nó không bảo đảm các block vật lý đã được cấp phát trước. Nếu format dùng slot cố định, hãy khởi tạo/kích thước file theo giao thức riêng và kiểm tra vùng ghi thuộc phạm vi hợp lệ.

Nếu hai thread ghi đè cùng một vùng, positional write không giải quyết xung đột nghiệp vụ. Cần khóa theo record hoặc partition, version check, hoặc một writer điều phối.

## 4. Tải hỗn hợp

### 4.1. Tải hỗn hợp là gì?

Một workload hỗn hợp có nhiều loại thao tác trong cùng một khoảng thời gian. Ví dụ:

- 70% đọc ngẫu nhiên theo ID.
- 20% ghi ngẫu nhiên cập nhật record.
- 10% append event tuần tự vào journal.

~~~text
                    +---------------------+
Random lookups ---->|                     |
Random updates ---->|   File store        |----> Index / data files
Sequential append ->|                     |----> Append-only journal
                    +---------------------+
~~~

Một workload khác có thể đọc tuần tự một segment, đồng thời nhận truy vấn ngẫu nhiên từ ứng dụng và ghi snapshot ở background. Những hoạt động cạnh tranh I/O có thể làm tăng latency của thao tác foreground dù throughput tổng vẫn cao.

### 4.2. Mô tả workload bằng tỷ lệ

Không chỉ nói “tải hỗn hợp”. Hãy ghi rõ:

- Tỷ lệ read/write.
- Tỷ lệ sequential/random.
- Kích thước mỗi request.
- Số thao tác đồng thời.
- Queue depth mục tiêu.
- Tập dữ liệu và vùng dữ liệu nóng.
- Tỷ lệ cache hit dự kiến hoặc trạng thái cache.
- Chính sách force/sync.
- Thời lượng và số lần lặp.

Ví dụ:

| Tham số | Giá trị minh họa |
|---|---|
| Random read | 70% thao tác |
| Random write | 20% thao tác |
| Sequential append | 10% thao tác |
| Read size | 4 KiB |
| Update size | 4 KiB |
| Append batch | 64 KiB |
| Worker threads | 8 |
| Hot set | 20% tổng record |
| Durability | Group commit mỗi batch |
| Dataset | Lớn hơn heap của tiến trình |

Đây là một workload mẫu, không phải cấu hình tối ưu chung. Thay tỷ lệ hoặc kích thước request sẽ tạo một workload khác và có thể đảo ngược kết quả benchmark.

### 4.3. Hot set và phân bố truy cập

Không phải workload random nào cũng chọn offset đồng đều. Ứng dụng thực tế thường có phân bố lệch:

- Một nhóm record được truy cập thường xuyên.
- Một số key mới được truy cập nhiều sau khi tạo.
- Dữ liệu cũ ít được đọc.
- Một số partition nhận phần lớn request.

Nếu benchmark dùng offset ngẫu nhiên đồng đều nhưng production có hot set, kết quả có thể không phản ánh cache hit và tranh chấp thật.

Cần mô tả phân bố:
- Uniform: mọi record có xác suất gần như nhau.
- Hot set: một vùng nhỏ nhận phần lớn request.
- Zipf-like: một số key phổ biến hơn rõ rệt.
- Sequential locality: request kế tiếp thường gần request trước.

Khi kiểm tra random I/O, có thể chạy nhiều phân bố để thấy hệ thống phản ứng thế nào khi cache hiệu quả hoặc kém hiệu quả.

## 5. So sánh tác động trên thiết bị lưu trữ

| Đặc điểm | HDD | SATA SSD | NVMe SSD |
|---|---|---|---|
| Sequential I/O | Thường rất có lợi vì giảm seek | Thường đạt throughput tốt | Có thể đạt throughput rất cao |
| Random I/O | Nhạy với seek và locality | Nhanh hơn HDD nhiều, nhưng vẫn chịu giới hạn IOPS | Có khả năng xử lý nhiều request song song |
| Queue depth | Queue sâu có thể làm tăng thời gian chờ và seek | Có thể cải thiện utilization tới một mức | Có thể tận dụng nhiều queue, nhưng quá sâu vẫn tăng latency |
| Mixed workload | Random I/O có thể làm giảm mạnh sequential throughput | Read/write cạnh tranh controller và flash | Nhiều queue giúp tăng song song nhưng vẫn có contention |
| Durability sync | Có thể chậm do flush cache/seek | Phụ thuộc firmware, cache và flush semantics | Phụ thuộc controller, power-loss protection và filesystem |

Bảng chỉ mô tả xu hướng. Kết quả thực tế phụ thuộc model thiết bị, filesystem, driver, firmware, cache, nhiệt độ, trạng thái dung lượng và workload.

Không suy ra thiết bị NVMe luôn nhanh hơn trong mọi thao tác. Một workload nhỏ, đồng bộ, có lock contention hoặc nhiều force có thể bị giới hạn bởi ứng dụng và filesystem thay vì băng thông thiết bị.

## 6. Các chỉ số cần đo

### 6.1. Throughput

Throughput cho biết lượng dữ liệu hoàn tất trong một đơn vị thời gian:

\[
Throughput = \frac{BytesCompleted}{ElapsedTime}
\]

Thường báo MB/s hoặc MiB/s. Cần nêu rõ dùng MB thập phân hay MiB nhị phân.

Throughput hữu ích cho scan, backup, copy, sequential read/write và compaction.

### 6.2. IOPS

IOPS là số thao tác I/O hoàn tất trong một giây:

\[
IOPS = \frac{OperationsCompleted}{ElapsedTime}
\]

Một benchmark random 4 KiB thường quan tâm IOPS và latency hơn MB/s. Cùng 10.000 IOPS, request 4 KiB và 256 KiB tạo throughput rất khác nhau.

### 6.3. Latency

Latency là thời gian một thao tác từ lúc được phát tới lúc hoàn tất theo ranh giới đã định nghĩa. Nên đo percentile:

- p50: một nửa thao tác hoàn tất nhanh hơn hoặc bằng giá trị này.
- p95: 95% thao tác hoàn tất không vượt giá trị này.
- p99: 99% thao tác hoàn tất không vượt giá trị này.
- p99.9: dùng khi tail latency đặc biệt quan trọng.

Average latency có thể che giấu một số thao tác rất chậm. Một hệ thống có throughput cao nhưng p99 lớn có thể khiến API timeout và caller retry.

### 6.4. Queue depth và concurrency

Queue depth là số yêu cầu I/O đang chờ hoặc đang được xử lý tại một thời điểm theo cách đo của công cụ. Concurrency là số thao tác ứng dụng có thể chạy đồng thời.

Tăng queue depth có thể giúp thiết bị xử lý song song, nhưng cũng có thể tăng thời gian chờ và tail latency. Không tăng số thread vô hạn để tìm throughput tối đa.

## 7. Kích thước request và buffer

Kích thước request ảnh hưởng lớn tới kết quả:

- Request nhỏ: nhiều lần gọi API hơn trên cùng số byte; overhead syscall và scheduling có thể nổi bật.
- Request lớn: tăng throughput tuần tự, nhưng có thể làm tăng latency và bộ nhớ mỗi request.
- Random read nhỏ: IOPS và latency thường là trọng tâm.
- Random write nhỏ: cần chú ý read-modify-write, write amplification và đồng bộ.
- Batch lớn: giảm số lần force hoặc syscall, nhưng caller phải chờ lâu hơn.

Nên thử nhiều kích thước thay vì chọn một con số mặc định:

| Nhóm thử | Kích thước ví dụ |
|---|---|
| Random record/page | 4 KiB, 8 KiB, 16 KiB |
| Sequential block | 64 KiB, 256 KiB, 1 MiB |
| Large streaming | 1 MiB, 4 MiB |
| Append batch | 16 KiB, 64 KiB, 256 KiB |

Các kích thước trên là điểm bắt đầu để đo, không phải yêu cầu alignment chung cho mọi thiết bị. Cấu trúc record và block của ứng dụng có thể cần kích thước khác.

## 8. Page cache và cache của thiết bị

Một lần đọc file có thể được phục vụ từ page cache của hệ điều hành thay vì đọc thiết bị. Vì vậy:

- Lần chạy đầu có thể lạnh (cold cache).
- Lần chạy tiếp theo có thể nóng (warm cache).
- Một dataset nhỏ hơn RAM có thể được cache phần lớn.
- Sequential read có thể được read-ahead.
- Random read trên hot set có thể có tỷ lệ cache hit cao.

Nếu mục tiêu là đo thiết bị, phải kiểm soát trạng thái cache bằng môi trường benchmark phù hợp. Java không cung cấp API portable để xóa toàn bộ page cache của hệ điều hành. Không nên giả vờ rằng đóng FileChannel sẽ làm cache bị xóa.

Nếu mục tiêu là đo ứng dụng production, cache hit là một phần của hiệu năng thật và cần được đo/ghi nhận. Có thể báo riêng cold-start scan và warm steady-state.

DirectByteBuffer không đồng nghĩa bypass page cache. Direct I/O phụ thuộc API, provider và cấu hình hệ điều hành; không suy ra chỉ từ việc dùng allocateDirect.

## 9. Durability làm thay đổi kết quả benchmark

Ghi dữ liệu vào buffer hoặc page cache nhanh hơn nhiều so với chờ dữ liệu được đồng bộ theo yêu cầu bền vững. Do đó, benchmark phải dùng cùng chính sách durability như production.

| Chính sách | Hành vi | Ảnh hưởng đo được |
|---|---|---|
| Write only | Ghi byte qua channel, không force trong mỗi thao tác | Throughput có thể cao; dữ liệu chưa được xác nhận bền vững |
| Force mỗi record | Force sau từng record | Latency mỗi record tăng, IOPS có thể giảm |
| Group commit | Ghi batch rồi force một lần | Tăng throughput, caller chờ batch |
| Force theo checkpoint | Force sau một số record hoặc khoảng thời gian | Cân bằng throughput và cửa sổ mất dữ liệu |
| Force metadata | force(true) | Có thể tốn thêm chi phí metadata |

flush() của luồng Java không tương đương FileChannel.force(). Nếu API hứa durable acknowledgement, benchmark phải tính thời gian tới khi force hoàn tất và ack được phát, không chỉ thời gian write.

Với append-only log, group commit thường phù hợp hơn force từng record khi cần throughput cao nhưng vẫn giữ cam kết bền vững. Với random update, cần xem xét giao thức journal hoặc copy-on-write để bảo vệ record và metadata liên quan.

## 10. Chọn cách tổ chức file theo pattern truy cập

Pattern truy cập nên ảnh hưởng trực tiếp tới layout dữ liệu:

| Nhu cầu | Layout có thể phù hợp | Lý do |
|---|---|---|
| Ghi event nối tiếp | Append-only segment | Ghi tuần tự, replay theo thứ tự |
| Đọc record theo ID | Data file + index | Index ánh xạ key tới offset |
| Quét toàn bộ dữ liệu | File/segment có record liên tiếp | Tăng locality và giảm overhead mở file |
| Cập nhật thường xuyên | Page/slot cố định hoặc journal + snapshot | Kiểm soát random write và recovery |
| Dữ liệu lớn, ít thay đổi | Immutable segment + manifest | Đọc ổn định, dễ checksum và backup |
| Nhiều tenant/partition | File theo partition hoặc segment | Giới hạn phạm vi scan và lock |

Một thiết kế phổ biến là kết hợp:
- Journal append-only cho thay đổi mới.
- Index để tra cứu nhanh theo key.
- Snapshot định kỳ để giảm thời gian replay.
- Compaction để gom dữ liệu và loại bỏ version cũ theo policy.

Khi thiết kế như vậy, benchmark phải đo cả đường đi nghiệp vụ, không chỉ một thao tác FileChannel riêng lẻ.

## 11. Sequential scan kết hợp random lookup

Ví dụ, ứng dụng cần đọc toàn bộ record của một khách hàng:

1. Random lookup customer ID trong index.
2. Lấy danh sách offset hoặc page.
3. Đọc các record tương ứng.
4. Có thể đọc tuần tự trong từng segment sau khi đã định vị vùng.
5. Cập nhật trạng thái truy cập hoặc cache.

Một index tốt có thể biến một scan toàn file thành vài random lookup và một số lần đọc liền kề. Tuy nhiên, nếu index quá lớn hoặc bị phân mảnh, số lần random I/O tăng lên.

Có thể tổ chức index theo B-tree, sorted index, hash index hoặc sparse index tùy nhu cầu. File persistence cần ghi rõ cách rebuild index nếu index là dữ liệu dẫn xuất.

## 12. Tải hỗn hợp và tranh chấp tài nguyên

Một background compaction có thể đọc tuần tự nhiều segment và ghi một segment mới trong khi foreground xử lý random lookup. Nếu compaction chiếm hết băng thông hoặc queue, p99 của lookup có thể tăng.

Một số biện pháp:

- Giới hạn tốc độ background scan/compaction.
- Dùng queue riêng cho foreground và background.
- Giới hạn concurrency của mỗi loại công việc.
- Đặt batch size phù hợp.
- Ưu tiên request có latency objective.
- Đo p95/p99 riêng theo loại thao tác.
- Tránh để một tác vụ dài giữ lock toàn kho.
- Chọn thời điểm chạy compaction theo tải.

Không nên chỉ theo dõi throughput tổng. Nếu background scan tăng throughput nhưng làm request foreground vượt SLA, hệ thống vẫn hoạt động kém.

## 13. Đọc/ghi đồng thời với positional I/O

Positional read/write giúp các thread thao tác tại offset độc lập mà không tranh chấp vị trí hiện tại của channel. Nhưng ứng dụng vẫn cần kiểm soát:

- Hai thao tác ghi có đè cùng record hay không.
- Reader có thể đọc giữa lúc writer cập nhật record hay không.
- Record có được bảo vệ bởi checksum/version không.
- Index và data file được cập nhật theo giao thức nào.
- Có cần lock theo key, page hoặc partition không.
- Crash giữa nhiều lần ghi được phục hồi thế nào.

Không giả định một positional write lớn luôn được ghi như một đơn vị atomic. FileChannel có thể ghi một phần buffer. Dùng vòng lặp write fully, framing, checksum và transaction protocol.

Với nhiều tiến trình, synchronized hoặc ReentrantLock chỉ phối hợp trong một JVM. Cần FileLock hoặc một cơ chế liên tiến trình khác cho các vùng dùng chung, đồng thời lưu ý FileLock có phạm vi và hành vi phụ thuộc hệ điều hành/provider.

## 14. Queue và backpressure

Nếu producer gửi I/O nhanh hơn writer hoặc thiết bị xử lý, queue sẽ tăng. Queue không giới hạn có thể làm heap tăng cho tới khi ứng dụng thiếu bộ nhớ.

Một writer service nên có:
- Queue giới hạn.
- Batch theo số record hoặc byte.
- Ngưỡng thời gian gom batch.
- Backpressure khi queue gần đầy.
- Reject hoặc timeout có hợp đồng rõ khi quá tải.
- Metrics queue depth, wait time và batch size.

Với tải hỗn hợp, có thể dùng queue riêng cho sequential append, random update và background scan. Cần tránh starvation: một loại workload không được chờ vô hạn vì loại khác luôn chiếm slot.

## 15. Thiết kế benchmark công bằng

Một benchmark có ý nghĩa phải mô tả chính xác workload và môi trường.

Các yếu tố cần cố định hoặc ghi lại:

1. Thiết bị lưu trữ và filesystem.
2. Hệ điều hành, runtime Java và phiên bản ứng dụng.
3. Dataset size và trạng thái cache.
4. Request size và tỷ lệ sequential/random.
5. Read/write ratio.
6. Số thread và queue depth.
7. Chính sách force/sync.
8. Thời gian warm-up và thời gian đo.
9. Số lần chạy lặp.
10. Cách tạo offset và phân bố truy cập.

Không so một benchmark sequential 1 MiB với random 4 KiB rồi kết luận chỉ dựa vào MB/s. Cần báo cả request size, IOPS, throughput và latency.

### 15.1. Chuẩn bị dữ liệu

- Tạo file test trước khi đo.
- Không tính thời gian tạo dataset vào thời gian đọc.
- Dùng dữ liệu có kích thước đủ lớn cho mục tiêu thử nghiệm.
- Nếu muốn đo cold cache, kiểm soát cache bằng môi trường phù hợp và báo rõ cách thực hiện.
- Nếu muốn đo warm cache, chạy warm-up và ghi nhận trạng thái.
- Dùng seed cố định để tái tạo random offset.
- Tránh để random offset vượt kích thước file.
- Đảm bảo file không bị writer khác thay đổi ngoài workload.

Dataset nhỏ hơn RAM có thể làm kết quả phản ánh page cache nhiều hơn thiết bị. Đây không phải lỗi nếu đó là mục tiêu benchmark, nhưng cần nói rõ.

### 15.2. Warm-up và đo lặp

Một lần chạy có thể bị ảnh hưởng bởi JIT compilation, filesystem cache, background tasks hoặc thermal throttling.

Một quy trình gợi ý:
- Chạy warm-up trước.
- Đo nhiều vòng độc lập.
- Ghi p50/p95/p99 và throughput từng vòng.
- Báo median và độ phân tán giữa các lần chạy.
- Không chỉ chọn lần chạy nhanh nhất.

Với benchmark Java, có thể dùng JMH cho phần logic CPU hoặc microbenchmark phù hợp. Nhưng I/O end-to-end cần harness đo workload thật, có kiểm soát file, cache, concurrency và force policy. Không để chi phí tạo random number hoặc serialize dữ liệu chiếm phần lớn thời gian nếu mục tiêu là đo storage.

## 16. Tạo offset ngẫu nhiên có thể tái lập

Có thể dùng SplittableRandom với seed cố định để tạo offset:

~~~java
import java.util.SplittableRandom;

static long randomOffset(
        SplittableRandom random,
        long fileSize,
        int requestSize) {
    if (requestSize <= 0 || fileSize < requestSize) {
        throw new IllegalArgumentException("File quá nhỏ hoặc size không hợp lệ");
    }

    long slots = fileSize - requestSize + 1;
    return random.nextLong(slots);
}
~~~

Hàm này tạo offset bất kỳ, không bảo đảm alignment. Nếu format yêu cầu record bắt đầu tại slot cố định, hãy chọn index rồi tính index * recordSize bằng Math.multiplyExact.

Dùng seed cố định để các lần chạy chọn cùng chuỗi offset. Khi đo nhiều worker, có thể tạo seed riêng có quy tắc cho từng worker để tránh tất cả thread đọc cùng một chuỗi giống hệt nhau.

## 17. Ví dụ workload hỗn hợp ở mức thiết kế

Giả sử một kho có:
- records.dat: record kích thước cố định, tra cứu theo offset.
- index.dat: ánh xạ record ID tới slot.
- events.log: append-only event.
- snapshot.manifest: generation hiện tại.

Một workload hỗn hợp có thể là:

~~~text
Mỗi chu kỳ:
  70 lần:
    Chọn ID theo phân bố hot-set
    Tra index
    Đọc record tại offset

  20 lần:
    Chọn record cần cập nhật
    Ghi journal record
    Cập nhật slot theo giao thức
    Đưa vào group commit

  10 lần:
    Append event mới vào events.log
    Ghi nối tiếp theo batch

Background:
  Quét tuần tự segment cũ
  Tạo snapshot mới
  Đối chiếu count/checksum
  Publish manifest khi hoàn tất
~~~

Tỷ lệ này chỉ là ví dụ. Trong ứng dụng thật, tỷ lệ phải lấy từ telemetry hoặc yêu cầu workload. Cần xác định một operation là một request nghiệp vụ hay một lần gọi read/write; một request nghiệp vụ có thể tạo nhiều I/O.

## 18. Phân tích kết quả benchmark

Khi đọc kết quả, hãy tìm mối liên hệ giữa workload và chỉ số:

- Sequential throughput thấp: xem request size, buffer, CPU copy, page cache, filesystem và force.
- Random IOPS thấp: xem latency thiết bị, queue depth, index lookup, lock contention và request size.
- Mixed p99 tăng: xem background I/O, queue starvation, batch force, lock dài và hot partition.
- Warm nhanh nhưng cold chậm: cache có ảnh hưởng lớn; xem cold-start requirement.
- Tăng thread nhưng throughput không tăng: có thể thiết bị đã bão hòa hoặc lock/CPU trở thành bottleneck.
- Throughput tăng nhưng p99 xấu đi: queue depth hoặc batch có thể quá lớn.
- Force chiếm phần lớn latency: cần xem group commit hoặc thay đổi durability contract, không được bỏ force nếu caller cần cam kết bền vững.

Không tối ưu dựa trên một con số đơn. Hãy xem throughput, latency, CPU, queue depth, error rate và độ bền dữ liệu cùng lúc.

## 19. Các lỗi benchmark thường gặp

- Chỉ đo write vào page cache rồi gọi đó là tốc độ lưu trữ bền vững.
- Dùng flush() thay cho force trong khi production chờ force.
- So sánh request size khác nhau mà không báo.
- Đo random workload với dataset quá nhỏ và toàn bộ nằm trong cache.
- Không warm-up hoặc chỉ lấy một lần chạy.
- Để chi phí tạo dữ liệu/offset lấn át I/O.
- Để antivirus, backup hoặc indexing task chạy xen kẽ mà không ghi nhận.
- Không cố định seed hoặc phân bố truy cập.
- Dùng một thread cho NVMe rồi kết luận về throughput tối đa.
- Tăng thread vô hạn và bỏ qua tail latency.
- Đọc/ghi cùng file trong lúc benchmark mà không có giao thức nhất quán.
- Không tính thời gian force hoặc readback vào latency mà caller thực sự trải nghiệm.

## 20. Chọn pattern theo nhu cầu lưu trữ

| Nhu cầu | Pattern ưu tiên | Lưu ý |
|---|---|---|
| Event log | Sequential append | Framing, sequence, checksum, group commit |
| Recovery replay | Sequential read | Checkpoint để tránh quét từ đầu |
| Backup/restore | Sequential read/write | Kiểm tra digest và manifest |
| Key lookup | Random read | Index, locality, cache và IOPS |
| Cập nhật record cố định | Random write | Lock, version, journal và partial-write recovery |
| Compaction | Sequential read + sequential write | Giới hạn background bandwidth |
| Database-like workload | Mixed | Đo read/write ratio, hot set và p99 |
| Snapshot publish | Sequential write + metadata update | Force và commit manifest |

Không nhất thiết phải ép toàn bộ workload thành một kiểu. Có thể tổ chức dữ liệu để mỗi tác vụ có pattern phù hợp: log để append tuần tự, index cho random lookup và snapshot bất biến cho scan/backup.

## 21. Kiểm thử tải và correctness

Benchmark chỉ có giá trị nếu dữ liệu vẫn đúng sau khi chạy. Cần kiểm tra:

- Sequential write/read trả đúng byte.
- Random read tại offset đã ghi trả đúng record.
- Random write không làm hỏng slot lân cận.
- Concurrent write không ghi đè ngoài ý muốn.
- Partial read/write được xử lý.
- Record checksum và version hợp lệ.
- Mixed workload không làm mất record hoặc tạo duplicate.
- Force/group commit đáp ứng durability contract.
- Restart và recovery có thể đọc dữ liệu sau các điểm crash mô phỏng.
- Index và data file vẫn nhất quán.

Không chạy benchmark ghi phá hủy trên kho production. Dùng thư mục test và dữ liệu có thể tái tạo.

## 22. Checklist khi thiết kế workload

- Xác định thao tác thực tế là sequential, random hay mixed.
- Ghi rõ read/write ratio và tỷ lệ mỗi access pattern.
- Chốt request size, batch size và vùng dữ liệu.
- Mô tả hot set và phân bố offset.
- Chọn buffer size dựa trên đo đạc.
- Xác định concurrency và queue depth.
- Dùng positional I/O cho random access khi phù hợp.
- Dùng một writer hoặc giao thức khóa cho vùng ghi chung.
- Kiểm soát partial read/write.
- Định nghĩa durability và force policy trước khi benchmark.
- Đo throughput, IOPS, p50, p95, p99 và queue wait.
- Tách cold-cache và warm-cache test.
- Dùng seed và dataset tái lập.
- Đo cả background compaction/scan khi nó chạy trong production.
- Kiểm tra correctness và recovery sau tải.

## 23. Những nguyên tắc cần giữ trong mã nguồn

- Tổ chức dữ liệu theo pattern truy cập chủ đạo và các workload phụ.
- Append-only log phù hợp với sequential write và replay.
- Index giúp định vị random read nhưng cần có cơ chế rebuild.
- Positional read/write cho phép truy cập offset độc lập, nhưng không giải quyết record atomic hoặc xung đột writer.
- Random write cần kiểm soát partial update, version và checksum.
- Mixed workload cần queue, backpressure và giới hạn background I/O.
- Buffer lớn hơn không tự động tốt hơn; phải đo latency và throughput.
- DirectByteBuffer không đồng nghĩa bypass page cache.
- flush() không thay thế force() khi cần durability.
- Benchmark phải giữ nguyên request size, concurrency và durability policy khi so sánh.
- Đo percentile latency cùng throughput; không chỉ xem average.
- Dùng snapshot hoặc khóa để benchmark không bị writer ngoài tác động.
- Kiểm tra dữ liệu sau benchmark và mô phỏng recovery.

Phân biệt tải tuần tự, ngẫu nhiên và hỗn hợp giúp chọn đúng layout file, API truy cập và cách điều phối I/O. Tải tuần tự thường phù hợp với log, scan và backup; tải ngẫu nhiên phù hợp với tra cứu theo index và cập nhật vị trí; tải hỗn hợp phản ánh các ứng dụng có foreground lookup cùng background append, snapshot hoặc compaction. Khi workload được mô tả bằng request size, tỷ lệ truy cập, concurrency, cache và durability policy, benchmark mới cho kết quả có thể so sánh và có ích cho quyết định thiết kế.

