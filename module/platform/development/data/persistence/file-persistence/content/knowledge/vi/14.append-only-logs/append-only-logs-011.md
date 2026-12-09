# Thiết kế xác nhận ghi theo mức độ bền đã chọn

Một hệ thống lưu trữ bằng nhật ký nối tiếp (append-only log) cần trả lời rõ cho caller rằng một bản ghi đã được lưu đến đâu. Nếu API trả về “thành công” ngay sau lời gọi write, caller có thể hiểu nhầm rằng dữ liệu đã bền vững qua mất điện. Nếu API chờ force sau từng bản ghi, độ trễ có thể tăng và throughput giảm đáng kể.

Vì vậy, dịch vụ ghi log cần định nghĩa **mức độ bền** và **ý nghĩa của xác nhận (acknowledgement)**. Một xác nhận có thể chỉ có nghĩa yêu cầu đã được nhận vào hàng đợi, dữ liệu đã rời bộ đệm Java, lời gọi ghi đã hoàn tất, hay hệ thống đã yêu cầu đồng bộ tệp. Caller phải biết chính xác điều gì được bảo đảm trước khi tiếp tục một hành động nghiệp vụ phụ thuộc vào bản ghi.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Với append-only log, cần thiết kế framing, thứ tự ghi, force, group commit, xử lý kết quả chưa xác định và phục hồi. Mục tiêu là đưa ra xác nhận phù hợp với yêu cầu dữ liệu, thay vì dùng một trạng thái “ghi thành công” cho mọi mức bảo đảm.

Các ví dụ dùng API Java 11 trở lên. Ví dụ batch dùng cú pháp record, có từ Java 16; với Java 11, có thể thay PendingRecord bằng một lớp static final chứa các trường tương ứng.

## 1. Vì sao phải định nghĩa mức xác nhận?

Giả sử dịch vụ nhận một yêu cầu ghi giao dịch. Nó ghi payload vào log rồi trả HTTP 200 hoặc hoàn tất một CompletableFuture. Caller có thể xem phản hồi đó là bằng chứng giao dịch đã được lưu. Nhưng nếu dữ liệu mới chỉ nằm trong bộ đệm Java hoặc page cache của hệ điều hành, sự cố mất điện có thể làm dữ liệu biến mất.

Ngược lại, nếu mỗi lần ghi đều chờ đồng bộ thiết bị, độ trễ có thể tăng lên. Với tải lớn, chi phí force cho từng record có thể làm giảm throughput, trong khi nhiều record có thể được đồng bộ cùng một lần bằng group commit.

Trước khi thiết kế API, cần trả lời:

- Caller cần biết yêu cầu đã được tiếp nhận hay dữ liệu đã được lưu?
- Có thể chấp nhận mất các bản ghi gần nhất khi tiến trình crash không?
- Có thể chấp nhận mất dữ liệu khi hệ điều hành hoặc máy mất điện không?
- Có cần bảo đảm record đã commit trước khi gửi phản hồi nghiệp vụ không?
- Có thể gom nhiều record để đồng bộ cùng lúc không?
- Nếu force trả lỗi hoặc client timeout, làm sao xác định record đã được commit hay chưa?

Một API tốt mô tả mức xác nhận ngay trong tên phương thức, kiểu kết quả hoặc tài liệu hợp đồng. Không dùng từ “durable” nếu chỉ mới gọi write hoặc flush.

## 2. Phân biệt write, flush, close và force

Dữ liệu khi ghi tệp đi qua nhiều lớp. Với luồng ký tự, dữ liệu có thể đi qua bộ đệm ký tự, bộ mã hóa charset, bộ đệm byte, API Java, cache trang của hệ điều hành, filesystem, driver và thiết bị lưu trữ.

| Thao tác | Ý nghĩa | Điều chưa được bảo đảm |
|---|---|---|
| Đưa yêu cầu vào hàng đợi | Dịch vụ đã nhận trách nhiệm xử lý theo chính sách queue | Dữ liệu có thể chưa được ghi vào tệp |
| write hoàn tất | Các byte đã được chuyển qua lời gọi ghi theo hợp đồng API | Chưa chứng minh chúng đã xuống thiết bị ổn định |
| flush | Xả bộ đệm của các lớp luồng Java liên quan | Không tương đương fsync |
| close | Hoàn tất và giải phóng luồng/channel; luồng ghi có bộ đệm thường xả phần còn lại | Không tự tạo cam kết đồng bộ vật lý |
| FileChannel.force | Yêu cầu đồng bộ cập nhật tệp theo hợp đồng API | Còn phụ thuộc provider, filesystem, driver và thiết bị |
| FileDescriptor.sync | Yêu cầu đồng bộ dữ liệu và thuộc tính đã sửa của file descriptor | Không thay thế giao dịch, backup hoặc phục hồi |
| Commit giao dịch | Ứng dụng công bố một trạng thái logic đã hoàn tất | Cần định nghĩa rõ commit marker và thứ tự đồng bộ |

Với FileChannel, phương thức force(boolean metaData) yêu cầu đồng bộ các cập nhật của tệp. force(false) yêu cầu đồng bộ nội dung; metadata cũng có thể được đồng bộ nếu cần để bảo đảm nội dung. force(true) yêu cầu đồng bộ cả nội dung và metadata của tệp.

Bảo đảm mạnh nhất của force áp dụng cho tệp trên thiết bị lưu trữ cục bộ theo hợp đồng Java. Với tệp từ xa, không có cùng mức bảo đảm. Ngoài ra, phần cứng, firmware hoặc controller có thể có cache và hành vi riêng. Vì vậy, force là ranh giới API quan trọng, nhưng không phải lời hứa độc lập với môi trường rằng mọi thiết bị đều không thể mất dữ liệu.

## 3. Định nghĩa các mức xác nhận

Một dịch vụ append-only log có thể định nghĩa các mức sau. Tên mức là quy ước của ứng dụng; cần ghi rõ điều kiện để đạt từng mức.

| Mức | Tên gợi ý | Điều kiện xác nhận | Rủi ro còn lại |
|---|---|---|---|
| A0 | ACCEPTED | Yêu cầu đã được kiểm tra cơ bản và đưa vào hàng đợi nội bộ | Có thể mất nếu tiến trình chết trước khi worker ghi |
| A1 | WRITTEN | Toàn bộ frame đã được ghi qua API tệp; buffer được tiêu thụ hết | Có thể còn trong cache của hệ điều hành |
| A2 | JAVA_FLUSHED | Các bộ đệm Java liên quan đã được flush/close | Chưa bảo đảm đồng bộ thiết bị |
| A3 | FILE_SYNCED | force hoặc sync hoàn tất thành công trên tệp | Còn phụ thuộc provider, filesystem, controller và thiết bị |
| A4 | COMMITTED | Record đã được ghi, đồng bộ theo chính sách, và commit marker/metadata cần thiết đã được công bố | Cần hiểu giới hạn đồng bộ thư mục và môi trường triển khai |

Không phải ứng dụng nào cũng cần tất cả các mức. Một logger phục vụ chẩn đoán có thể chấp nhận A0 hoặc A1. Một nhật ký phục vụ phục hồi nghiệp vụ có thể cần A3 hoặc A4 trước khi trả xác nhận.

A2 chỉ là mốc trung gian hữu ích khi đường ghi có bộ đệm Java như BufferedOutputStream hoặc BufferedWriter. Với FileChannel ghi ByteBuffer trực tiếp, không có bộ đệm luồng Java tương ứng để xả; khi đó cần mô tả trạng thái theo các bước ghi channel và force.

Cũng cần phân biệt **visibility** với durability. Một tiến trình khác có thể đọc thấy dữ liệu từ page cache trước khi dữ liệu bền vững. Việc reader nhìn thấy record không chứng minh record đã đạt A3.

### 3.1. Hợp đồng xác nhận phải nói rõ đối tượng nào được bảo vệ

Khi xác nhận một record, ứng dụng cần nói rõ:

- Record ID hoặc sequence number nào đã đạt mức xác nhận.
- Mức xác nhận nào đã đạt.
- Xác nhận áp dụng cho một record hay cả batch.
- Nếu ghi lỗi, kết quả là FAILED hay UNKNOWN.
- Caller có thể retry hay phải tra cứu trạng thái trước.
- Xác nhận có bao gồm metadata cần thiết để tìm lại record sau restart không.

Ví dụ một kết quả có thể chứa sequence number, transaction ID, durability level và thời điểm hoàn tất. Không nên chỉ trả boolean nếu caller cần phân biệt “chưa ghi”, “đã ghi nhưng chưa sync” và “không rõ kết quả”.

## 4. Thiết kế frame cho append-only log

Append-only log thường lưu nhiều record nối tiếp trong cùng tệp. Để xác nhận và phục hồi chính xác, mỗi record cần có ranh giới rõ ràng.

Một frame đơn giản có thể gồm:

~~~text
+----------+---------+----------+-------------+----------+
| Magic    | Version | Length   | Sequence ID | Payload  |
+----------+---------+----------+-------------+----------+
| 4 bytes  | 2 bytes | 4 bytes  | 8 bytes     | N bytes  |
+----------+---------+----------+-------------+----------+
| Checksum |
+----------+
~~~

Các trường thường có vai trò:

- **Magic:** nhận diện loại log và phát hiện nhầm tệp.
- **Version:** xác định cấu trúc frame.
- **Length:** số byte payload hoặc tổng phần dữ liệu theo quy ước.
- **Sequence ID:** thứ tự record trong log.
- **Transaction ID:** định danh thao tác để retry an toàn.
- **Payload:** nội dung nghiệp vụ hoặc event.
- **Checksum:** phát hiện frame bị cắt hoặc byte bị thay đổi ngoài dự kiến.

Cần quy định byte order, encoding, giới hạn length, cách tính checksum và cách xử lý version chưa hỗ trợ. Không dùng số ký tự Java để tính độ dài payload nếu payload được mã hóa thành UTF-8; length phải là số byte thực tế.

Length phải được kiểm tra trước khi cấp phát buffer. Nếu header khai báo payload hàng gigabyte trong khi giới hạn ứng dụng chỉ vài megabyte, reader phải từ chối thay vì cấp phát theo dữ liệu đầu vào một cách mù quáng.

CRC32C có thể phù hợp để phát hiện lỗi ngẫu nhiên trong frame. Checksum không xác thực nguồn gốc: nếu người sửa tệp có thể sửa cả payload và checksum, cần MAC hoặc chữ ký số với khóa được quản lý riêng.

## 5. Ghi đủ một frame trước khi xác nhận

Một lần FileChannel.write không nhất thiết tiêu thụ hết ByteBuffer. Ứng dụng phải tiếp tục ghi cho đến khi buffer hết dữ liệu. Không được xác nhận WRITTEN khi mới ghi một phần frame.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);

        if (written < 0) {
            throw new IOException("Kênh kết thúc trong khi ghi");
        }
        if (written == 0) {
            throw new IOException("Ghi không tiến triển");
        }
    }
}
~~~

Đoạn helper coi một lần ghi không tiến triển trên file channel đang mở theo chế độ blocking là lỗi để tránh vòng lặp bận vô hạn. Trong thiết kế cụ thể, cần kiểm tra hành vi provider và chiến lược xử lý lỗi phù hợp.

Ví dụ append một frame đã được mã hóa sẵn:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long appendFrame(Path log, byte[] frame) throws IOException {
    Path absolute = log.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    try (FileChannel channel = FileChannel.open(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        long offset = channel.size();
        channel.position(offset);

        writeFully(channel, ByteBuffer.wrap(frame));
        return offset;
    }
}
~~~

Hàm trên chỉ minh họa việc ghi đủ frame. Nó giả định đã có **một writer duy nhất** hoặc caller đang giữ khóa writer bao trọn thao tác lấy size, đặt position và ghi. Nếu nhiều writer cùng thực hiện đồng thời, hai writer có thể cùng lấy một offset hoặc ghi xen kẽ. Dùng một writer thread/queue, khóa trong JVM và FileLock sidecar nếu có nhiều tiến trình.

Hàm này cũng chưa gọi force, vì vậy kết quả chỉ có thể được xem là mức ghi qua API, không phải xác nhận bền vững.

## 6. Xác nhận sau khi ghi và đồng bộ tệp

Nếu yêu cầu là chỉ trả xác nhận sau khi nội dung log đã được yêu cầu đồng bộ, hãy gọi force sau khi toàn bộ frame đã được ghi.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long appendAndForce(Path log, byte[] frame) throws IOException {
    Path absolute = log.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    try (FileChannel channel = FileChannel.open(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        long offset = channel.size();
        channel.position(offset);

        writeFully(channel, ByteBuffer.wrap(frame));
        channel.force(true);

        return offset;
    }
}
~~~

Khi phương thức trả về bình thường, toàn bộ frame đã được ghi và lời gọi force(true) hoàn tất theo hợp đồng của channel. Dịch vụ có thể dùng đây làm ranh giới A3 trên filesystem cục bộ đã được kiểm chứng.

Các giới hạn cần hiểu:

- Phương thức giả định một writer duy nhất hoặc khóa writer đang được giữ.
- Nếu log mới được tạo, độ bền của tên tệp trong thư mục có thể cần đồng bộ metadata thư mục theo nền tảng.
- force(true) không tự bảo đảm mọi filesystem mạng có cùng ngữ nghĩa.
- Nếu force ném IOException, một phần hoặc toàn bộ dữ liệu vẫn có thể đã tới thiết bị; trạng thái nghiệp vụ có thể là UNKNOWN.
- Đóng channel sau force giải phóng tài nguyên, không thay thế force.

Không nên trả A3 chỉ vì lời gọi write thành công hoặc vì reader khác đã nhìn thấy dữ liệu.

## 7. FileDescriptor.sync khi dùng OutputStream

Nếu ứng dụng dùng FileOutputStream, có thể xả bộ đệm Java rồi gọi sync:

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void appendAndSync(Path log, byte[] frame) throws IOException {
    try (FileOutputStream output =
            new FileOutputStream(log.toFile(), true)) {
        output.write(frame);
        output.flush();
        output.getFD().sync();
    }
}
~~~

Constructor thứ hai với append=true yêu cầu ghi nối thêm. Tuy nhiên, ví dụ này vẫn cần một giao thức single-writer hoặc khóa liên tiến trình để tránh các writer cạnh tranh. Không giả định một lời gọi write cho toàn bộ frame luôn tạo record nguyên vẹn trước các writer khác.

sync() yêu cầu đồng bộ dữ liệu và thuộc tính đã sửa của file descriptor. Nó có thể ném SyncFailedException. Nếu sync thất bại, không trả xác nhận bền vững.

Với append log cần kiểm soát offset, partial write và batch, FileChannel thường cung cấp cách điều khiển rõ ràng hơn. Dù dùng API nào, hợp đồng xác nhận phải dựa trên thao tác đồng bộ thực sự đã hoàn tất.

## 8. Vì sao không force sau mọi record?

Force có thể cần đợi kernel, filesystem, driver và thiết bị hoàn tất các công việc đồng bộ. Nếu force sau từng record, hệ thống có thể phải trả chi phí đồng bộ cho từng giao dịch.

Ví dụ, nếu 1.000 record đến trong một khoảng thời gian ngắn, force từng record có thể tạo 1.000 lần chờ. Nếu gom 100 record rồi force một lần, một lần đồng bộ có thể bảo vệ cả batch, miễn là ứng dụng chỉ xác nhận các record sau khi force của batch hoàn tất.

Đây là **group commit**.

Group commit có thể tăng throughput nhờ:

- Gom nhiều frame vào một hoặc một số lần ghi.
- Giảm số lần force.
- Giảm số lần chuyển đổi giữa ứng dụng và kernel.
- Tận dụng cache và khả năng xử lý hàng đợi của thiết bị.

Đổi lại, các record đầu batch phải chờ các record khác hoặc chờ ngưỡng batch/time window. Vì vậy, group commit là lựa chọn cân bằng giữa latency và throughput.

## 9. Thiết kế group commit

Một writer duy nhất có thể nhận yêu cầu từ nhiều thread qua queue:

~~~text
Caller A ----\
Caller B -----+--> Queue --> Single writer --> Append frames
Caller C ----/                              |
                                             v
                                      Batch threshold
                                             |
                                             v
                                       force(true)
                                             |
                         +-------------------+------------------+
                         |                   |                  |
                      Ack A               Ack B              Ack C
~~~

Một batch có thể được đóng khi đạt một trong các điều kiện:

- Đủ số record tối đa.
- Đủ số byte tối đa.
- Đã chờ quá thời gian gom batch.
- Có một record yêu cầu mức xác nhận cao hơn.
- Dịch vụ đang shutdown và cần flush batch cuối.

Cần giới hạn queue để tạo backpressure. Nếu queue không giới hạn và tốc độ producer cao hơn tốc độ ghi, bộ nhớ có thể tăng liên tục. Khi queue đầy, API phải chờ, từ chối hoặc trả trạng thái quá tải theo hợp đồng.

### 9.1. Các mốc trong một batch

Một batch nên có trạng thái rõ ràng:

1. **ENQUEUED:** record được chấp nhận vào queue.
2. **ENCODING:** frame đang được tạo và kiểm tra.
3. **WRITING:** writer đang ghi frame vào log.
4. **WRITTEN:** mọi byte của các frame trong batch đã được ghi qua channel.
5. **SYNCING:** writer đang gọi force.
6. **DURABLE:** force hoàn tất thành công theo mức yêu cầu.
7. **ACKED:** kết quả được gửi cho caller.

Chỉ chuyển record sang DURABLE sau khi force thành công. Nếu caller cần A1, dịch vụ có thể xác nhận sau WRITTEN; nếu caller cần A3, phải chờ DURABLE.

Không gửi ack cho record sau khi mới enqueue nếu API đã hứa A3. Nếu API hỗ trợ nhiều mức, mức caller yêu cầu phải được lưu cùng yêu cầu và writer phải đáp ứng mức cao nhất cần thiết trước khi hoàn tất từng future.

## 10. Ví dụ khái niệm về batch và CompletableFuture

Mẫu dưới đây minh họa việc gom record và hoàn tất future sau force. Các chi tiết quản lý queue, shutdown và retry cần được triển khai trong writer service thực tế.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.List;
import java.util.concurrent.CompletableFuture;

record PendingRecord(
    long sequence,
    byte[] frame,
    CompletableFuture<Long> durableAck
) {}

static void writeBatch(
        FileChannel channel,
        List<PendingRecord> batch) throws IOException {

    for (PendingRecord record : batch) {
        writeFully(channel, ByteBuffer.wrap(record.frame()));
    }

    channel.force(true);

    // Chỉ hoàn tất ack sau khi force thành công.
    for (PendingRecord record : batch) {
        record.durableAck().complete(record.sequence());
    }
}
~~~

Ví dụ này giả định channel đang được sở hữu độc quyền bởi writer thread và batch đã được đóng băng, không còn producer sửa frame. Trong mã thật, cần xử lý trường hợp:

- Ghi thất bại giữa batch.
- Force thất bại.
- Future đã bị caller hủy.
- Writer đang shutdown.
- Một record yêu cầu A1 trong khi record khác yêu cầu A3.
- Exception khi hoàn tất callback hoặc phát kết quả.

Không nên gọi complete trước force rồi hy vọng có thể sửa kết quả nếu force thất bại. Caller có thể đã thực hiện hành động nghiệp vụ dựa trên ack.

## 11. Ghi và force thất bại: kết quả có thể là UNKNOWN

Nếu write ném IOException, có thể một phần frame đã được ghi. Nếu force ném lỗi, dữ liệu có thể đã được đồng bộ một phần hoặc toàn bộ, nhưng ứng dụng không có xác nhận thành công theo hợp đồng.

Không nên tự động phân loại mọi lỗi thành “chưa ghi gì”. Một trạng thái thực tế hơn là:

- **NOT_WRITTEN:** biết chắc chưa có byte nào được gửi tới tệp.
- **PARTIALLY_WRITTEN:** đã ghi một phần frame.
- **WRITTEN_NOT_SYNCED:** toàn bộ frame đã được ghi nhưng chưa force thành công.
- **SYNC_UNKNOWN:** force đã được gọi nhưng trả lỗi hoặc kết nối bị gián đoạn khiến kết quả không xác định.
- **DURABLE_ACKED:** force hoàn tất thành công và ack đã được phát theo chính sách.

Nếu trạng thái là UNKNOWN, caller không nên retry bằng một record mới có ID khác vì có thể tạo giao dịch trùng. Dùng transaction ID/idempotency key ổn định để xác định yêu cầu đã xuất hiện trong log hay chưa.

## 12. Idempotency và sequence number

Một caller có thể gửi lại yêu cầu khi timeout vì không biết server đã ghi xong chưa. Nếu server đã commit nhưng phản hồi bị mất, retry có thể tạo duplicate.

Để xử lý:

- Mỗi thao tác nghiệp vụ có một **idempotency key** ổn định.
- Mỗi record có sequence number hoặc log sequence number (LSN).
- Log có thể lưu transaction ID và kết quả nghiệp vụ.
- Khi nhận retry, writer tra cứu transaction ID đã commit trước khi ghi record mới.
- Caller có thể hỏi trạng thái theo transaction ID sau timeout.

Ví dụ:

~~~text
Request transaction ID = TX-8F2A
        |
        v
Append record TX-8F2A
        |
        v
force thành công
        |
        v
Server gửi ack
        |
        +---- phản hồi bị mất trên mạng
                    |
                    v
Caller retry TX-8F2A
                    |
                    v
Server tra cứu log/index
                    |
                    v
Đã commit -> trả lại kết quả cũ, không append lần nữa
~~~

Sequence number giúp phát hiện khoảng trống hoặc thứ tự sai. Tuy nhiên, sequence number cần được cấp dưới cùng cơ chế writer độc quyền. Không cấp số ở nhiều thread độc lập rồi giả định thứ tự append sẽ trùng thứ tự cấp số.

Nếu transaction ID chưa có trong index sau restart, cần quét log hoặc xây lại index từ các record đã commit. Index có thể được xem là cấu trúc tăng tốc; log là nguồn dữ liệu chính nếu thiết kế xác định như vậy.

## 13. Phục hồi log sau crash

Khi khởi động, reader nên quét log theo frame thay vì chỉ đọc tới EOF rồi coi mọi byte là record hợp lệ.

Quy trình quét:

1. Đọc magic và version.
2. Đọc length, kiểm tra giới hạn.
3. Đọc đủ sequence ID, transaction ID và payload.
4. Đọc checksum.
5. Tính lại checksum và so sánh.
6. Xác minh sequence theo quy tắc log.
7. Chỉ thêm frame hợp lệ vào trạng thái phục hồi.
8. Ghi nhận offset của frame hợp lệ cuối cùng.

Nếu EOF xảy ra giữa frame cuối, đây có thể là tail bị cắt do crash. Ứng dụng có thể xác định offset cuối hợp lệ và áp dụng chính sách truncate phần đuôi dưới khóa writer, sau khi đã lưu log chẩn đoán hoặc backup theo yêu cầu.

Nếu checksum sai ở giữa log, không nên tự động cắt bỏ mọi dữ liệu phía sau và tiếp tục như không có gì. Đây có thể là hỏng dữ liệu nghiêm trọng. Hãy cách ly log, báo lỗi và phục hồi từ backup hoặc bản sao phù hợp.

Một frame cuối hợp lệ không tự chứng minh nó đã được ack A3. Nếu ứng dụng crash trước khi gửi ack sau force, record có thể đã bền vững nhưng caller không nhận được phản hồi. Idempotency key cho phép caller hỏi lại hoặc retry mà không tạo duplicate.

## 14. Xử lý tail chưa hoàn chỉnh

Append-only log có thể có một frame cuối không đầy đủ nếu tiến trình dừng giữa lúc ghi. Cần có quy tắc phân biệt:

- EOF đúng tại ranh giới frame: log kết thúc sạch.
- EOF giữa header: frame cuối bị cắt.
- EOF giữa payload: frame cuối bị cắt.
- EOF trước checksum: frame cuối chưa hoàn chỉnh.
- Checksum không khớp: frame bị hỏng hoặc sai định dạng.

Khi phát hiện tail không hoàn chỉnh, không nên lập tức trả dữ liệu đã quét như thể log hoàn toàn khỏe mạnh. Trình phục hồi cần ghi nhận tình trạng và thực hiện thao tác sửa chữa dưới khóa độc quyền.

Nếu truncate về offset hợp lệ cuối cùng, cần:

1. Lấy khóa writer.
2. Xác nhận không có writer khác đang append.
3. Giữ bản sao hoặc log lỗi nếu chính sách yêu cầu.
4. Gọi truncate(offset) trên FileChannel.
5. Gọi force(true) để yêu cầu đồng bộ thay đổi kích thước.
6. Xây lại index và sequence state.
7. Ghi nhận rằng tail đã được phục hồi.

Không truncate khi reader hoặc tiến trình khác vẫn đang sử dụng log mà không có giao thức phối hợp.

## 15. Đồng bộ nội dung và metadata

Append vào một tệp hiện có thường cập nhật nội dung và có thể thay đổi kích thước tệp. force(false) yêu cầu đồng bộ nội dung; metadata cũng có thể được đồng bộ nếu cần để bảo đảm nội dung. force(true) yêu cầu đồng bộ cả nội dung và metadata.

Với log mới được tạo, ngoài nội dung tệp còn có mục tên trong thư mục. Java NIO không cung cấp một cách đồng bộ metadata thư mục hoạt động đồng nhất trên mọi nền tảng. Vì vậy, nếu cam kết cần chịu mất điện ngay sau khi tạo hoặc đổi tên log, phải xác định cơ chế đồng bộ thư mục phù hợp với hệ điều hành và filesystem triển khai.

Không nên tuyên bố một lần force(true) trên file mới luôn bảo đảm tên log tồn tại sau mọi kiểu mất điện trên mọi provider. Hãy kiểm thử trên môi trường đích và ghi rõ phạm vi cam kết.

## 16. Shutdown có kiểm soát

Khi dịch vụ append-only log dừng bình thường, cần xử lý các yêu cầu đang chờ:

1. Ngừng nhận yêu cầu mới hoặc chuyển sang trạng thái draining.
2. Đợi producer đang hoạt động hoàn tất việc enqueue.
3. Đóng batch hiện tại.
4. Ghi toàn bộ record đã được chấp nhận theo chính sách.
5. Gọi force nếu cần đạt mức xác nhận bền vững.
6. Hoàn tất future của các record đã đạt mức yêu cầu.
7. Từ chối hoặc đánh dấu lỗi các record chưa được xử lý.
8. Đóng FileChannel và executor.

Shutdown hook có thể hỗ trợ yêu cầu dừng bình thường nhưng không chạy trong mọi kiểu crash hoặc kill. Không dựa vào shutdown hook để bảo đảm dữ liệu khi mất điện.

Nếu thời gian shutdown có giới hạn, cần định nghĩa rõ record nào được phép chưa ghi. Những record đã được ack A3 trước đó phải đáp ứng cam kết đã công bố; record chỉ đạt A0 có thể bị mất theo chính sách đã nói với caller.

## 17. Timeout và phản hồi bị mất

Có thể xảy ra tình huống server đã force thành công nhưng caller timeout trước khi nhận ack. Từ góc nhìn caller, trạng thái không rõ. Đây không giống trường hợp server báo lỗi trước khi bắt đầu ghi.

Thiết kế API nên hỗ trợ:

- Gửi idempotency key trong mỗi yêu cầu.
- Tra cứu trạng thái theo key.
- Trả lại sequence number và durability level đã đạt.
- Cho phép retry cùng key mà không append duplicate.
- Phân biệt timeout chờ ack với lỗi ghi thực tế.
- Không hứa rằng timeout có nghĩa giao dịch đã rollback.

Một phản hồi có thể chứa trạng thái PENDING, WRITTEN, DURABLE, FAILED hoặc UNKNOWN. Tên trạng thái phải được định nghĩa trong hợp đồng; đừng dùng một enum mơ hồ như SUCCESS/ERROR cho mọi trường hợp.

## 18. Lựa chọn mức xác nhận theo loại dữ liệu

| Loại dữ liệu | Mức có thể phù hợp | Lý do |
|---|---|---|
| Debug log có thể tái tạo | A0 hoặc A1 | Ưu tiên throughput; chấp nhận mất phần log gần nhất |
| Telemetry và metric | A1 hoặc batch A3 | Có thể chấp nhận mất một cửa sổ nhỏ nếu đã định nghĩa |
| Audit log | A3 hoặc A4 | Cần xác nhận sau đồng bộ theo chính sách |
| Giao dịch tài chính hoặc trạng thái quan trọng | A3/A4 cùng idempotency và recovery | Không được xác nhận trước commit bền vững đã định nghĩa |
| Event dùng để rebuild state | Group commit A3 | Có thể gom batch nhưng cần sequence và kiểm tra frame |
| Cache có thể dựng lại | A0/A1 | Có thể ưu tiên độ trễ hơn độ bền |

Đây chỉ là ví dụ định hướng. Mức cuối cùng phải xuất phát từ yêu cầu nghiệp vụ, quy định lưu trữ, khả năng phục hồi và đặc tính phần cứng.

Không phải mọi audit log đều tự động cần force sau từng record. Có thể dùng group commit nếu caller chỉ nhận ack sau force của batch và độ trễ batch đáp ứng yêu cầu.

## 19. Kiểm thử hợp đồng xác nhận

Cần kiểm thử đúng ý nghĩa từng mức, không chỉ kiểm tra hàm ghi trả về mà không ném ngoại lệ.

| Kiểm thử | Cách thực hiện | Điều cần xác nhận |
|---|---|---|
| A0 queue | Enqueue record rồi dừng writer trước khi ghi | API không mô tả A0 như dữ liệu đã bền vững |
| A1 write | Ghi frame và xác nhận buffer đã hết | Sequence và byte count đúng |
| A2 flush | Dùng BufferedOutputStream/Writer và flush | Bộ đệm Java được xả; không tuyên bố force |
| A3 force | Ghi batch rồi force(true) | Ack durable chỉ phát sau force thành công |
| Force lỗi | Inject IOException tại force | Không phát durable ack; kết quả có thể UNKNOWN |
| Partial write | Dùng channel thử nghiệm ghi từng phần | Writer tiếp tục cho tới hết frame hoặc báo lỗi |
| Crash giữa frame | Kill tiến trình khi đang append | Recovery phát hiện tail không đầy đủ |
| Crash sau force trước ack | Dừng tiến trình sau force trước khi phản hồi | Retry cùng idempotency key không tạo duplicate |
| Group commit | Gửi nhiều record trong một batch | Tất cả ack durable chỉ sau force của batch |
| Queue đầy | Tạo tải producer vượt tốc độ writer | Backpressure hoặc reject đúng hợp đồng |
| Sequence | Gửi đồng thời nhiều yêu cầu | Sequence tăng theo thứ tự commit |
| Checksum | Thay byte trong frame | Reader phát hiện lỗi |
| Corruption giữa log | Làm sai một frame không phải frame cuối | Recovery cách ly/báo lỗi thay vì truncate mù |
| Shutdown | Dừng dịch vụ khi có batch đang chờ | Record được xử lý theo chính sách drain |
| Mất phản hồi | Server commit nhưng caller timeout | Tra cứu/retry theo transaction ID trả kết quả nhất quán |

Dùng tiến trình thử nghiệm riêng để mô phỏng kill và crash. Không dùng việc đóng ứng dụng bình thường để đại diện cho mất điện. Không thực hiện thử nghiệm mất điện hoặc lỗi thiết bị trên kho dữ liệu thật.

## 20. Quan sát và vận hành

Để đánh giá mức xác nhận, nên ghi metric riêng:

- Số record được enqueue.
- Số record đã ghi đủ frame.
- Số record đã force thành công.
- Số batch và số record trung bình mỗi batch.
- Thời gian chờ queue.
- Thời gian write.
- Thời gian force.
- Thời gian từ enqueue tới durable ack.
- Số lỗi partial write, force failure và trạng thái UNKNOWN.
- Số tail record bị phục hồi khi startup.
- Số retry trùng theo idempotency key.

Không ghi payload nhạy cảm vào log vận hành. Dùng sequence number, transaction ID và record ID đã được bảo vệ để truy vết.

Theo dõi percentile p50, p95 và p99 cho thời gian durable ack. Throughput cao nhưng p99 lớn có thể làm caller timeout và retry nhiều, tạo áp lực lên hệ thống.

## 21. Checklist thiết kế trước khi phát ack

- Xác định chính xác caller đang yêu cầu A0, A1, A2, A3 hay A4.
- Không gọi write hoặc flush là durable.
- Ghi đủ toàn bộ frame trước khi đánh dấu WRITTEN.
- Dùng một writer hoặc khóa phù hợp để bảo vệ offset và thứ tự append.
- Kiểm tra length, version, sequence và checksum.
- Chỉ gọi force sau khi tất cả byte cần thiết đã được ghi.
- Chỉ phát durable ack sau khi force hoàn tất thành công.
- Nếu dùng group commit, xác định batch nào được bảo vệ bởi cùng lần force.
- Giới hạn queue và batch để kiểm soát bộ nhớ, latency và backpressure.
- Dùng transaction ID để xử lý timeout và retry không tạo duplicate.
- Phân biệt FAILED với UNKNOWN khi force hoặc network trả lỗi.
- Có quy trình recovery cho frame cuối không hoàn chỉnh.
- Không truncate corruption giữa log một cách tự động.
- Kiểm tra metadata thư mục nếu cam kết phụ thuộc vào create/rename.
- Kiểm thử trên filesystem và thiết bị triển khai.
- Ghi rõ mức bảo đảm và giới hạn trong hợp đồng API.

## 22. Những nguyên tắc cần giữ trong mã nguồn

- Mỗi API ghi phải nói rõ điều kiện để trả xác nhận thành công.
- Tách trạng thái accepted, written, flushed, synced và committed.
- Không trả durable ack trước khi force/sync bắt buộc hoàn tất.
- Ghi đủ byte của từng frame và kiểm tra partial write.
- Dùng framing, length limit, sequence, transaction ID và checksum.
- Dùng single writer hoặc khóa writer để bảo vệ thứ tự append.
- Dùng group commit khi cần cân bằng latency và throughput.
- Hoàn tất future/callback sau mốc xác nhận mà caller đã yêu cầu.
- Khi force thất bại, coi kết quả là chưa xác định cho tới khi recovery xác minh.
- Dùng idempotency key để xử lý retry sau timeout hoặc mất phản hồi.
- Phục hồi log bằng cách quét frame và xác định offset cuối hợp lệ.
- Phân biệt tail bị cắt với corruption ở giữa log.
- Không nhầm khả năng đọc thấy dữ liệu với độ bền sau mất điện.
- Không nhầm force nội dung tệp với đồng bộ metadata thư mục.
- Kiểm thử crash, shutdown, group commit và các lỗi đồng bộ trên môi trường thử nghiệm.

Thiết kế xác nhận ghi là một phần của giao thức lưu trữ, không chỉ là chi tiết trả về của một phương thức Java. Khi mức xác nhận được định nghĩa rõ, append-only log có thể cân bằng độ trễ và throughput mà vẫn giữ lời hứa đúng với caller. Một record chỉ nên được gọi là bền vững khi các bước ghi và đồng bộ cần thiết đã hoàn tất theo chính sách, và hệ thống có cách phục hồi cũng như nhận diện retry khi kết quả bị gián đoạn.

