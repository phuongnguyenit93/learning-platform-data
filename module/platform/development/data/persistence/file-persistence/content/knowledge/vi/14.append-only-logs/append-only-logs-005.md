# Ghi đầy đủ một bản ghi và đánh dấu ranh giới hợp lệ

## 1. Vì sao một lần append chưa chắc tạo ra bản ghi hoàn chỉnh?

Trong kho dữ liệu dạng append-only log, ứng dụng nối các bản ghi mới vào cuối tệp. Cách làm này tránh phải viết lại toàn bộ dữ liệu sau mỗi cập nhật, hỗ trợ phục hồi tuần tự và có thể tăng throughput khi gom nhiều bản ghi.

Tuy nhiên, một lời gọi write() không bảo đảm toàn bộ bản ghi đã được ghi trong một lần. FileChannel.write(ByteBuffer) có thể ghi ít byte hơn số byte còn lại trong buffer. Ứng dụng phải lặp cho đến khi buffer được tiêu thụ hết.

Ngay cả khi vòng lặp ghi hoàn tất, tiến trình vẫn có thể bị dừng giữa chừng trong lúc ghi header, payload, checksum hoặc phần kết thúc. Tệp khi đó có thể chứa một phần bản ghi cuối. Nếu reader coi mọi byte từ đầu đến EOF là dữ liệu hợp lệ, nó có thể đọc nhầm phần dở dang thành một bản ghi hoàn chỉnh.

Một định dạng log cần trả lời được ba câu hỏi:

1. Bản ghi bắt đầu ở byte nào?
2. Bản ghi dài bao nhiêu byte và nội dung có toàn vẹn không?
3. Dấu hiệu nào chứng minh bản ghi đã được ghi đầy đủ theo định dạng?

Đề bài này tập trung vào việc ghi đầy đủ một bản ghi và đánh dấu ranh giới hợp lệ. Đây là nền tảng để xây dựng append-only log có thể quét, kiểm tra và phục hồi sau sự cố.

## 2. Ranh giới bản ghi phải được biểu diễn tường minh

Không nên giả định mỗi lần gọi write() tương ứng với một bản ghi. Một record có thể cần nhiều lần ghi và nhiều lần đọc. Tệp chỉ là một dãy byte liên tục; ứng dụng phải định nghĩa framing để xác định ranh giới.

Một cấu trúc phổ biến:

~~~text
+----------+---------+----------+----------------+----------+-------------+
| Magic    | Version | Sequence | Payload length | Payload | Checksum    |
+----------+---------+----------+----------------+----------+-------------+
                                                               |
                                                               v
                                                        Commit marker
~~~

Các thành phần:

- **Magic:** chuỗi byte hoặc số nhận diện định dạng log.
- **Version:** phiên bản cấu trúc record.
- **Sequence:** số thứ tự tăng dần để phát hiện trùng, thiếu hoặc sai thứ tự.
- **Payload length:** số byte của phần nội dung.
- **Payload:** dữ liệu nghiệp vụ đã mã hóa hoặc tuần tự hóa.
- **Checksum:** phát hiện hỏng hoặc thay đổi ngoài dự kiến.
- **Commit marker:** dấu kết thúc theo quy ước của định dạng, chỉ xuất hiện sau payload và checksum.

Commit marker không làm thao tác ghi trở thành nguyên tử. Nó là một thành phần framing để reader nhận biết một record có đủ cấu trúc. Nếu tiến trình dừng trước khi ghi marker hoàn chỉnh, reader có thể phát hiện record cuối chưa hoàn tất.

Checksum và commit marker cũng không phải cơ chế xác thực chống giả mạo. Nếu cần chống sửa dữ liệu có chủ đích, cần MAC hoặc chữ ký số với quản lý khóa phù hợp.

## 3. Chọn định dạng record cụ thể

Ví dụ trong bài dùng định dạng nhị phân có thứ tự byte big-endian:

| Trường | Kích thước | Ý nghĩa |
| --- | ---: | --- |
| Magic | 4 byte | Nhận diện file format |
| Version | 2 byte | Phiên bản record |
| Flags | 2 byte | Cờ mở rộng; hiện tại bằng 0 |
| Sequence | 8 byte | Số thứ tự record |
| Payload length | 4 byte | Độ dài payload, tính bằng byte |
| Payload | N byte | Nội dung record |
| CRC32C | 4 byte | Checksum của version, flags, sequence, length và payload |
| Commit marker | 4 byte | Hằng số nhận diện record kết thúc đầy đủ |

Header có kích thước cố định 20 byte. Phần trailer có 8 byte. Tổng kích thước record là:

\[
recordSize = 20 + payloadLength + 8
\]

Định dạng phải đặt giới hạn payload tối đa. Nếu không giới hạn, một length hỏng hoặc độc hại có thể khiến reader cấp phát một buffer rất lớn, gây cạn heap.

Ví dụ dùng giới hạn 16 MiB cho payload. Đây là lựa chọn của ứng dụng, không phải giới hạn bắt buộc của Java.

## 4. Quy tắc để một record được coi là hợp lệ

Một reader chỉ chấp nhận record khi tất cả điều kiện sau đúng:

1. Có đủ header cố định.
2. Magic khớp định dạng.
3. Version được hỗ trợ.
4. Flags nằm trong tập giá trị được định nghĩa.
5. Sequence hợp lệ và tăng theo chính sách log.
6. Payload length không âm và không vượt giới hạn.
7. Tệp còn đủ byte cho toàn bộ payload và trailer.
8. CRC32C tính lại trùng với checksum đã lưu.
9. Commit marker khớp giá trị quy định.

Nếu thiếu byte trước khi hoàn tất header hoặc payload, đó có thể là một record cuối bị cắt cụt. Nếu header sai, checksum sai hoặc marker sai trong một record đã có đủ chiều dài, cần xem đó là lỗi dữ liệu cần điều tra; không tự động bỏ qua và tiếp tục đọc record kế tiếp.

Đối với append-only log, reader thường quét tuần tự từ đầu. Record hợp lệ tiếp theo bắt đầu ngay sau record hợp lệ trước đó. Không có cách an toàn để tự tìm ranh giới kế tiếp chỉ bằng cách tìm magic trong payload, vì payload có thể chứa cùng chuỗi byte.

## 5. Chuẩn bị payload trước khi ghi

Nên hoàn tất việc mã hóa payload trước khi bắt đầu append. Ví dụ payload có thể là JSON UTF-8, một DTO đã serialize hoặc định dạng nhị phân riêng.

~~~java
import java.nio.charset.StandardCharsets;

byte[] payload = "{\"event\":\"ORDER_CREATED\","
        .concat("\"orderId\":\"A-1024\"}")
        .getBytes(StandardCharsets.UTF_8);
~~~

Trong ví dụ thực tế, cần xác định rõ charset và schema của payload. Nếu dùng JSON UTF-8, length phải là số byte sau khi mã hóa, không phải số ký tự Java. Một ký tự Unicode có thể chiếm nhiều byte UTF-8.

Việc tạo payload trước khi lấy khóa cũng giúp giảm thời gian giữ vùng tới hạn. Tuy nhiên, nếu payload phụ thuộc vào sequence được cấp trong vùng khóa, hãy cấp sequence và hoàn tất phần đóng khung theo một thứ tự nhất quán.

## 6. Mã hóa record với ByteBuffer

Ví dụ sau tạo một buffer chứa toàn bộ record. CRC32C (có từ Java 9) được tính trên version, flags, sequence, length và payload; magic và commit marker được kiểm tra riêng.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class LogRecordCodec {
    static final int MAGIC = 0x464C4F47; // "FLOG"
    static final short VERSION = 1;
    static final int COMMIT_MARKER = 0x434F4D54; // "COMT"

    static final int HEADER_BYTES = 20;
    static final int TRAILER_BYTES = 8;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    static ByteBuffer encode(long sequence, byte[] payload)
            throws IOException {

        if (sequence < 0) {
            throw new IOException("Sequence không hợp lệ");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("Payload không hợp lệ hoặc vượt giới hạn");
        }

        final int totalBytes;
        try {
            totalBytes = Math.addExact(
                    Math.addExact(HEADER_BYTES, payload.length),
                    TRAILER_BYTES);
        } catch (ArithmeticException e) {
            throw new IOException("Kích thước record bị tràn số", e);
        }

        ByteBuffer record = ByteBuffer.allocate(totalBytes)
                .order(ByteOrder.BIG_ENDIAN);

        record.putInt(MAGIC);
        record.putShort(VERSION);
        record.putShort((short) 0); // Chưa định nghĩa flags.
        record.putLong(sequence);
        record.putInt(payload.length);
        record.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(
                record.array(),
                Integer.BYTES,
                HEADER_BYTES - Integer.BYTES + payload.length);

        record.putInt((int) crc.getValue());
        record.putInt(COMMIT_MARKER);
        record.flip();

        return record;
    }
}
~~~

Buffer được dựng đầy đủ trong bộ nhớ trước khi ghi. Điều đó giúp ứng dụng biết chính xác độ dài record và tránh bắt đầu append khi payload chưa sẵn sàng.

Với payload rất lớn, không nên cấp phát một buffer chứa toàn bộ record. Có thể dùng buffer cố định để ghi từng phần, nhưng khi đó vẫn phải duy trì cùng framing, checksum và thứ tự commit. Mọi lần ghi partial đều phải được xử lý.

## 7. Ghi đầy đủ ByteBuffer

FileChannel.write() trả về số byte thực tế đã ghi. Nếu buffer còn dữ liệu, phải gọi tiếp:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {

    int zeroWrites = 0;

    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);

        if (written == 0) {
            if (++zeroWrites > 16) {
                throw new IOException("Không có tiến triển khi ghi record");
            }
            Thread.yield();
            continue;
        }

        zeroWrites = 0;
    }
}
~~~

Với FileChannel trên tệp thông thường, write thường có tiến triển. Tuy nhiên, vòng lặp vẫn phải kiểm tra hasRemaining() để không giả định một lần ghi đã tiêu thụ hết buffer.

Giới hạn zeroWrites trong ví dụ là biện pháp phòng vệ để tránh vòng lặp vô hạn nếu provider liên tục không ghi được byte nào. Đây không phải cơ chế retry lỗi I/O: IOException thật sự vẫn phải được truyền ra caller.

Không được tăng offset bằng kích thước buffer ban đầu. Chỉ buffer.position() và số byte trả về mới phản ánh phần đã ghi.

## 8. Append record dưới một writer duy nhất

Ví dụ append sau giả định caller đã giữ khóa độc quyền của kho dữ liệu và chỉ có một writer đang ghi log. Trong hệ thống nhiều thread/process, vùng tới hạn phải bao trọn việc lấy kích thước cuối, đặt vị trí, ghi toàn bộ record và force.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static long appendRecord(
        FileChannel log,
        long sequence,
        byte[] payload) throws IOException {

    ByteBuffer record = LogRecordCodec.encode(sequence, payload);
    int recordBytes = record.remaining();

    long startOffset = log.size();
    log.position(startOffset);

    writeFully(log, record);

    // Đồng bộ nội dung và metadata tệp log trước khi xác nhận durable.
    log.force(true);

    return startOffset + recordBytes;
}
~~~

Các điểm cần giữ:

- Channel phải được mở với quyền WRITE.
- Không có writer khác được phép append ngoài cùng giao thức khóa.
- Tính toán startOffset và ghi record phải nằm trong cùng vùng tới hạn.
- Chỉ xác nhận record đã durable sau khi force trả về bình thường.
- Nếu write hoặc force thất bại, trạng thái cuối tệp có thể không xác định; cần chạy recovery trước lần append tiếp theo.

Ví dụ mở channel:

~~~java
FileChannel log = FileChannel.open(
        logPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
~~~

Nếu log đã tồn tại và thư mục chứa nó đã được tạo bền vững từ trước, force(true) đồng bộ nội dung cùng metadata của tệp theo khả năng provider. Nếu đây là lần đầu tạo log và yêu cầu phải sống sót sau mất điện, entry tên tệp trong thư mục cha là metadata riêng; cần cơ chế đồng bộ thư mục phù hợp nền tảng sau khi tạo file. Java SE không cung cấp bảo đảm fsync thư mục portable trên mọi provider.

Bài toán khóa liên tiến trình cần một lock file ổn định riêng nếu log được nhiều process dùng chung. Không nên khóa trực tiếp tệp log rồi thay thế chính tệp đó bằng atomic move, vì khóa có thể gắn với đối tượng tệp cũ.

## 9. Vì sao phải ghi commit marker sau payload và checksum?

Commit marker nằm cuối record. Thứ tự ghi là:

~~~text
Header
   |
   v
Payload
   |
   v
Checksum
   |
   v
Commit marker
~~~

Nếu tiến trình bị dừng trong lúc ghi payload, file có thể thiếu một phần payload hoặc trailer. Reader kiểm tra length sẽ phát hiện tệp không còn đủ byte.

Nếu tiến trình dừng trước khi marker được ghi hoàn chỉnh, reader sẽ không chấp nhận record. Nếu marker tồn tại nhưng payload bị thay đổi, checksum giúp phát hiện lỗi.

Không nên ghi marker trước rồi mới ghi payload. Khi đó reader có thể thấy dấu kết thúc trước khi dữ liệu cần thiết đã được ghi đầy đủ.

Commit marker cũng không thay thế force(). Một record có đủ byte, checksum và marker có thể nhìn thấy trong page cache nhưng vẫn chưa được yêu cầu đồng bộ xuống thiết bị. Vì vậy cần phân biệt:

- **Structurally complete:** record có đủ trường, checksum và marker hợp lệ khi đọc.
- **Durable:** lần force cần thiết đã hoàn tất theo hợp đồng của nền tảng.
- **Acknowledged:** caller đã nhận xác nhận theo chính sách commit của ứng dụng.

## 10. Đọc header bằng positional read

Reader cần đọc đúng số byte của header trước khi diễn giải length. Có thể dùng read(buffer, position) để không thay đổi vị trí hiện tại của channel:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static boolean readFullyAt(
        FileChannel channel,
        ByteBuffer buffer,
        long position) throws IOException {

    int zeroReads = 0;

    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);

        if (read < 0) {
            return false;
        }

        if (read == 0) {
            if (++zeroReads > 16) {
                throw new IOException("Không có tiến triển khi đọc log");
            }
            Thread.yield();
            continue;
        }

        position += read;
        zeroReads = 0;
    }

    return true;
}
~~~

Hàm trả về false nếu EOF xuất hiện trước khi buffer đầy. Caller phải phân biệt EOF tại ranh giới record với EOF giữa header hoặc payload.

Khi đọc một tệp đang được writer cập nhật, reader có thể thấy EOF tạm thời vì record cuối chưa được ghi xong. Reader trực tuyến nên chờ lần cập nhật tiếp theo hoặc phối hợp bằng lock/sequence. Không được tự truncate log chỉ vì reader đang thấy một record chưa hoàn chỉnh trong lúc writer vẫn hoạt động.

## 11. Quét log và xác minh từng ranh giới

Một thuật toán scan nên:

1. Bắt đầu tại offset 0.
2. Đọc đủ header cố định.
3. Kiểm tra magic, version, flags và length.
4. Tính tổng kích thước record bằng phép toán long an toàn.
5. Kiểm tra tệp còn đủ payload và trailer.
6. Đọc payload, checksum và marker.
7. Tính lại CRC32C.
8. Kiểm tra sequence tăng theo quy tắc.
9. Chỉ sau khi mọi kiểm tra thành công mới tăng offset sang record kế tiếp.

Cần tính tổng kích thước bằng kiểu long để tránh tràn số:

\[
recordEnd = offset + HEADER\_BYTES + payloadLength + TRAILER\_BYTES
\]

Trước khi dùng recordEnd, phải kiểm tra payloadLength nằm trong giới hạn và recordEnd không vượt quá kích thước tệp hiện tại.

Có thể tránh phép cộng tràn bằng cách tính kích thước record trong long và so sánh với phần byte còn lại:

~~~java
long remaining = fileSize - offset;
long recordBytes = (long) HEADER_BYTES + payloadLength + TRAILER_BYTES;
if (recordBytes > remaining) {
    // Record cuối chưa có đủ payload hoặc trailer.
}
~~~

Không nên cấp phát buffer dựa trên length trước khi kiểm tra giới hạn. Nếu header bị hỏng và length rất lớn, việc cấp phát ngay có thể gây OutOfMemoryError.

## 12. Phân biệt đuôi log chưa hoàn chỉnh và dữ liệu bị hỏng

Không phải mọi lỗi scan đều có thể xử lý bằng cách cắt bỏ phần đuôi. Cần phân biệt:

| Tình trạng | Cách xử lý |
| --- | --- |
| EOF trước khi đủ header cố định ở cuối tệp | Có thể xem là header cuối bị cắt cụt |
| Header hợp lệ nhưng tệp chưa đủ payload/trailer theo length | Có thể xem là record cuối chưa hoàn tất |
| Magic hoặc version sai | Báo lỗi định dạng hoặc corruption; không tự tìm magic kế tiếp trong payload |
| Length âm hoặc vượt giới hạn | Từ chối record và điều tra dữ liệu |
| Đủ record bytes nhưng checksum sai | Xem là corruption hoặc record lỗi; không âm thầm chấp nhận |
| Commit marker sai dù đã đủ chiều dài | Xem là record chưa hợp lệ/corruption và yêu cầu chính sách phục hồi rõ ràng |
| Sequence lặp hoặc đi lùi | Phát hiện lỗi thứ tự hoặc ghi trùng |

Một record cuối có checksum sai có thể do crash hoặc do hỏng thiết bị. Chỉ nhìn vào checksum không đủ để khẳng định nguyên nhân. Chính sách an toàn là dừng scan, giữ lại bằng chứng và yêu cầu phục hồi có kiểm soát thay vì tự động bỏ dữ liệu.

Nếu định dạng có checkpoint hoặc durable sequence đã được lưu bền vững riêng, có thể dùng nó để xác định ranh giới commit đã xác nhận. Tuy nhiên, checkpoint cũng phải có giao thức durability riêng và không được cập nhật trước dữ liệu mà nó xác nhận.

## 13. Phục hồi phần đuôi bị cắt cụt

Nếu scan xác định chắc chắn rằng chỉ có phần cuối tệp thiếu byte so với header hoặc length hợp lệ, ứng dụng có thể cắt bỏ phần đuôi về offset của record hợp lệ cuối. Việc này phải diễn ra khi đã giữ khóa độc quyền và không có writer đang hoạt động.

~~~java
static void truncateIncompleteTail(
        FileChannel log,
        long lastValidOffset) throws IOException {

    if (lastValidOffset < 0 || lastValidOffset > log.size()) {
        throw new IOException("Offset phục hồi không hợp lệ");
    }

    log.truncate(lastValidOffset);
    log.force(true);
}
~~~

Không gọi hàm này chỉ vì một reader trực tuyến chưa thấy đủ byte. Trước khi truncate phải bảo đảm writer đã dừng hoặc vùng log đang được giữ độc quyền.

Sau khi truncate, force(true) yêu cầu đồng bộ nội dung và metadata kích thước tệp. Nếu thao tác force thất bại, không được báo phục hồi hoàn tất.

Với record đủ chiều dài nhưng checksum sai hoặc marker sai, không nên tự động truncate nếu chưa có chính sách rõ. Hãy lưu bản sao phục vụ điều tra, đối chiếu backup/checkpoint và quyết định phục hồi theo yêu cầu nghiệp vụ.

## 14. Sequence number giúp phát hiện lỗi gì?

Sequence tăng dần giúp reader nhận diện:

- Record bị ghi trùng do caller retry sau khi không nhận được xác nhận.
- Record thiếu do dữ liệu bị mất hoặc quá trình phục hồi không đầy đủ.
- Record bị ghi sai thứ tự.
- Phần log được ghép từ các generation không tương thích.

Ví dụ:

~~~text
Sequence: 41
Sequence: 42
Sequence: 43
Sequence: 43  <- trùng
Sequence: 45  <- thiếu 44
~~~

Sequence không tự ngăn ghi trùng. Writer cần cấp sequence dưới cùng giao thức khóa và lưu trạng thái cấp số nhất quán. Caller nên gửi idempotency key nếu một yêu cầu có thể được retry sau lỗi không rõ trạng thái commit.

Không nên tái sử dụng sequence chỉ vì lần force trước ném lỗi. Record có thể đã được ghi đủ và thậm chí tồn tại sau khởi động lại dù caller chưa nhận xác nhận. Recovery phải scan log trước khi cấp sequence tiếp theo.

## 15. Một lần write lỗi hoặc force lỗi thì làm gì?

Có hai cửa sổ lỗi khác nhau:

**Write thất bại giữa record**

- Một phần header hoặc payload có thể đã được ghi.
- Offset cuối tệp có thể nằm giữa record.
- Không được append record mới ngay sau phần dở dang.
- Cần giữ khóa, xác định trạng thái và chạy recovery/truncate theo chính sách.

**Force thất bại sau khi write hoàn tất**

- Buffer có thể đã được chuyển xuống hệ điều hành.
- Một phần hoặc toàn bộ dữ liệu có thể đã đến thiết bị.
- Ứng dụng không có xác nhận durability thành công.
- Caller không được nhận ack durable.
- Recovery phải scan để xác định record có cấu trúc hợp lệ trước khi retry.

Không tự động ghi lại toàn bộ record vào cuối log khi chưa scan. Làm vậy có thể tạo bản ghi trùng hoặc để lại một đoạn không hợp lệ giữa hai record.

Nếu ứng dụng cần retry an toàn, hãy lưu ID nghiệp vụ hoặc idempotency key trong payload và có quy tắc phát hiện record đã tồn tại.

## 16. Ghi batch nhưng vẫn giữ ranh giới từng record

Một batch có thể chứa nhiều record liên tiếp:

~~~text
[Record 100][Record 101][Record 102][Record 103]
                         |
                         v
                     force(true)
                         |
                         v
                  xác nhận batch durable
~~~

Mỗi record vẫn phải có framing riêng. Nếu crash xảy ra giữa batch, scan có thể chấp nhận các record hoàn chỉnh ở đầu batch và phát hiện record cuối bị cắt cụt.

Tuy nhiên, nếu nghiệp vụ yêu cầu cả batch là một giao dịch nguyên tử, framing từng record chưa đủ. Cần thêm batch header/trailer, transaction ID hoặc commit record cho cả batch. Reader chỉ áp dụng batch sau khi thấy commit marker của batch và xác minh đủ mọi record thành viên.

Phải định nghĩa rõ hợp đồng:

- Commit từng record: record hoàn chỉnh được chấp nhận độc lập.
- Commit theo batch: mọi record trong batch chỉ có hiệu lực khi batch marker hợp lệ.
- Force theo batch: các record được đồng bộ cùng lúc nhưng điều này không tự làm batch trở thành giao dịch nguyên tử.

Đồng bộ I/O và ranh giới giao dịch là hai thuộc tính riêng.

## 17. Nhiều writer cần một giao thức append chung

Nếu hai thread hoặc hai process cùng tính EOF rồi ghi, cả hai có thể chọn cùng offset. Một writer có thể ghi đè hoặc xen kẽ với writer kia tùy cách mở channel và filesystem.

Cần chọn một trong các mô hình:

- Một writer duy nhất nhận yêu cầu qua queue.
- Khóa trong JVM kết hợp FileLock trên lock file ổn định.
- Một giao thức khóa vùng có offset và thứ tự được định nghĩa rõ.

Vùng tới hạn phải bao gồm:

1. Đọc kích thước hoặc xác định offset append.
2. Cấp sequence.
3. Ghi đầy đủ header, payload, checksum và marker.
4. Force theo chính sách commit.
5. Cập nhật trạng thái durable sequence.

Nếu chỉ khóa phần write mà không khóa việc cấp sequence hoặc tính offset, hai writer vẫn có thể tạo bản ghi trùng hoặc sai thứ tự.

## 18. Kiểm thử record hoàn chỉnh và ranh giới hợp lệ

Một bộ kiểm thử nên bao phủ:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Payload rỗng | Record có length bằng 0 nhưng vẫn có header, checksum và marker |
| Payload UTF-8 có ký tự nhiều byte | Length tính theo byte, không theo số ký tự |
| Payload ở giới hạn tối đa | Được chấp nhận và đọc lại đúng |
| Payload vượt giới hạn | Bị từ chối trước khi cấp phát buffer lớn |
| write() partial | Vòng lặp ghi tiếp đến khi buffer cạn |
| Crash giữa header | Scan phát hiện đuôi header thiếu |
| Crash giữa payload | Scan phát hiện thiếu byte theo length |
| Crash trước commit marker | Record cuối không được chấp nhận |
| Checksum sai | Báo corruption, không âm thầm bỏ qua |
| Marker sai | Record không hợp lệ |
| Sequence trùng hoặc lùi | Phát hiện lỗi thứ tự |
| Force thất bại | Không gửi ack durable |
| Hai writer đồng thời | Không chồng lấn offset hoặc sequence |
| Batch crash giữa chừng | Phục hồi theo chính sách record hoặc batch |
| Truncate tail | Chỉ cắt phần cuối đã xác định là incomplete dưới khóa độc quyền |

Nên có unit test cho codec và scanner bằng byte array/tệp tạm, cùng integration test với FileChannel. Có thể tạo fixture bằng cách cắt tệp ở từng offset trong header, payload, checksum và marker để kiểm tra scanner luôn xác định đúng ranh giới cuối hợp lệ.

Kiểm thử kill process giúp kiểm tra process crash, nhưng không chứng minh dữ liệu sống sót sau mất điện. Durability cần bài thử riêng trên môi trường filesystem và thiết bị mục tiêu.

## 19. Quy trình append và phục hồi

Một quy trình triển khai có thể dùng các bước sau:

1. Mã hóa payload và kiểm tra giới hạn kích thước.
2. Lấy khóa writer theo giao thức của kho dữ liệu.
3. Scan hoặc dùng trạng thái đã được xác minh để biết offset và sequence kế tiếp.
4. Tạo buffer chứa header, payload, checksum và commit marker.
5. Đặt channel tại EOF dưới khóa độc quyền.
6. Ghi lặp cho đến khi buffer cạn.
7. Gọi force theo chính sách durability.
8. Chỉ sau force thành công mới xác nhận durable cho caller.
9. Nếu write/force lỗi, đánh dấu log cần recovery và ngừng append tiếp.
10. Khi phục hồi, scan từ đầu đến record hợp lệ cuối, phân biệt tail incomplete với corruption.
11. Chỉ truncate tail khi đã xác định an toàn, giữ khóa độc quyền và force sau truncate.
12. Cấp sequence tiếp theo dựa trên log đã phục hồi.

## 20. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã định nghĩa framing chưa? | Header, length, payload, checksum và marker rõ ràng |
| Có giới hạn payload không? | Length được kiểm tra trước cấp phát |
| Có version và sequence không? | Có thể kiểm tra định dạng và thứ tự |
| Đã xử lý partial write chưa? | Lặp đến khi buffer cạn |
| Marker có được ghi sau payload/checksum không? | Reader chỉ chấp nhận record đủ cấu trúc |
| Checksum bao phủ trường nào? | Phạm vi được định nghĩa cố định |
| Reader có kiểm tra đủ byte không? | Không đọc record vượt EOF |
| Tail incomplete được xử lý thế nào? | Có recovery dưới khóa độc quyền |
| Corruption được phân biệt với tail thiếu không? | Không tự động bỏ qua dữ liệu hỏng |
| Force được gọi khi nào? | Ack durable chỉ sau force thành công |
| Nhiều writer được điều phối thế nào? | Có single writer hoặc lock protocol |
| Retry có tạo duplicate không? | Có sequence/idempotency key |
| Batch có giao dịch riêng không? | Có batch marker nếu cần atomic batch |
| Đã test cắt tệp ở mọi vị trí chưa? | Scanner tìm đúng valid boundary |

Một append-only log đáng tin cậy phải tự mô tả ranh giới bản ghi bằng framing, xác minh length và checksum, rồi dùng commit marker để nhận diện record có cấu trúc đầy đủ. Khi writer xử lý partial write, chỉ xác nhận sau mốc durability đã chọn và recovery phân biệt đuôi bị cắt cụt với corruption, hệ thống có thể phục hồi có kiểm soát mà không nhầm byte dở dang thành dữ liệu hợp lệ.
