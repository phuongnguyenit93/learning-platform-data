# Phát hiện và bỏ qua phần đuôi bị ghi dở khi phục hồi

Nhật ký nối tiếp (append-only log) lưu các thay đổi theo thứ tự bằng cách nối record mới vào cuối tệp. Khi ứng dụng dừng đột ngột trong lúc ghi, record cuối cùng có thể chỉ chứa một phần header, payload hoặc checksum. Nếu quá trình khởi động đọc phần dữ liệu dở này như một record hoàn chỉnh, trạng thái khôi phục có thể sai hoặc parser có thể đọc lệch toàn bộ phần còn lại.

Cách phục hồi an toàn là xác định ranh giới của từng record, chỉ replay record đã được xác thực đầy đủ, rồi dừng tại phần đuôi chưa hoàn chỉnh. Khi đã có quyền ghi độc quyền, ứng dụng có thể cắt tệp về byte offset ngay sau record hợp lệ cuối cùng để lần append tiếp theo bắt đầu đúng ranh giới.

Bài học này tập trung vào phát hiện và loại bỏ phần đuôi bị ghi dở. Phần quan trọng nhất là phân biệt một record cuối bị cắt cụt với dữ liệu đã ghi đầy đủ nhưng bị hỏng. Chỉ trường hợp đầu tiên mới được tự động bỏ qua và truncate; lỗi checksum hoặc sai cấu trúc phải được xem là corruption để tránh âm thầm làm mất dữ liệu.

## 1. Append-only log và tình huống ghi dở

Một append-only log thường có chuỗi record nối tiếp nhau:

~~~text
+----------------+----------------+----------------+----------------+
| Record 1       | Record 2       | Record 3       | Record 4       |
| hợp lệ         | hợp lệ         | hợp lệ         | đang ghi dở    |
+----------------+----------------+----------------+----------------+
                                                   ^
                                                   EOF hiện tại
~~~

Ứng dụng có thể gặp sự cố ở bất kỳ thời điểm nào trong khi ghi record cuối:

- Mới ghi một phần header nên chưa biết độ dài payload.
- Header đã đủ nhưng payload mới ghi được một phần.
- Payload đủ nhưng checksum chưa được ghi xong.
- Checksum đủ nhưng footer đánh dấu hoàn tất chưa có đủ byte.
- Tệp đã chứa toàn bộ record nhưng dữ liệu chưa được force xuống thiết bị lưu trữ khi tiến trình hoặc máy gặp sự cố.

Nếu record cuối chưa hoàn chỉnh, quá trình replay phải giữ nguyên trạng thái sau record hợp lệ trước đó. Không được đưa một phần payload vào state machine, cập nhật một nửa counter hoặc tăng sequence number như thể record đã commit.

### Ví dụ

Giả sử log có ba record hợp lệ, mỗi record được xác định bằng header, payload, checksum và footer:

~~~text
Offset 0       Record 1 hợp lệ
Offset 128     Record 2 hợp lệ
Offset 256     Record 3 hợp lệ
Offset 384     Record 4: header hợp lệ
Offset 402     Record 4: mới có 37/100 byte payload
EOF 439
~~~

Khi phục hồi, reader xác nhận ba record đầu, thấy record 4 có header hợp lệ nhưng số byte còn lại trong tệp không đủ để chứa payload, checksum và footer. Reader dừng replay tại offset 384. Nếu đang giữ quyền ghi độc quyền, nó truncate log về offset 384 rồi tiếp tục hoạt động từ sequence của record 4.

## 2. Record phải có framing rõ ràng

Parser không thể phát hiện record bị cắt cụt nếu định dạng log không cho biết record bắt đầu ở đâu và cần bao nhiêu byte. Vì vậy, record nên có framing (cấu trúc khung) rõ ràng.

Một định dạng minh họa dùng trong bài:

| Thành phần | Kích thước | Vai trò |
|---|---:|---|
| Magic | 4 byte | Nhận diện đầu record |
| Version | 2 byte | Phiên bản định dạng |
| Sequence | 8 byte | Thứ tự record |
| Payload length | 4 byte | Số byte payload |
| Payload | Thay đổi | Nội dung nghiệp vụ |
| CRC32C | 4 byte | Phát hiện payload/header bị thay đổi |
| Footer magic | 4 byte | Dấu hiệu kết thúc record |
| Footer sequence | 8 byte | Đối chiếu với sequence trong header |

Tất cả số nguyên trong ví dụ dùng byte order big-endian. Header có kích thước cố định 18 byte; footer có kích thước 12 byte. Giới hạn payload tối đa phải được quy định trước, ví dụ 16 MiB, để một header hỏng không khiến recovery cấp phát bộ nhớ tùy ý.

CRC32C được tính trên version, sequence, payload length và payload. Footer được ghi sau checksum. Một record chỉ được chấp nhận khi:

1. Header có magic và version được hỗ trợ.
2. Sequence đúng thứ tự mong đợi.
3. Payload length nằm trong giới hạn.
4. Có đủ byte cho toàn bộ payload, checksum và footer.
5. CRC32C khớp với nội dung đã đọc.
6. Footer magic và footer sequence hợp lệ.

Footer là dấu kết thúc của frame, không phải bằng chứng độc lập rằng dữ liệu đã bền vững trên thiết bị. Writer vẫn cần force theo chính sách durability của ứng dụng.

### Vì sao cần cả length, checksum và footer?

- Length cho biết parser phải đọc bao nhiêu byte để tới record kế tiếp.
- Checksum phát hiện nội dung đã thay đổi hoặc bị hỏng.
- Footer giúp phát hiện record chưa ghi đến phần kết thúc và xác nhận parser đang đứng đúng ranh giới.
- Sequence giúp phát hiện record bị lặp, mất hoặc sai thứ tự.

Không nên chỉ dùng ký tự newline để chia record nếu payload có thể chứa newline hoặc nếu encoding có thể bị cắt giữa một ký tự. Định dạng binary có length prefix hoặc định dạng text có escaping và checksum đều có thể dùng được, miễn là parser xác định được ranh giới và kiểm tra tính hoàn chỉnh.

## 3. Phân biệt incomplete tail và corruption

Đây là quyết định quan trọng nhất của recovery. Một log có thể kết thúc giữa record cuối do crash, nhưng cũng có thể bị hỏng ở giữa tệp do lỗi thiết bị, phần mềm khác ghi đè hoặc bug trong writer.

| Tình huống khi scan | Cách xử lý |
|---|---|
| EOF đúng tại ranh giới record | Log hoàn chỉnh |
| Còn ít hơn số byte header cố định | Header cuối bị cắt cụt; dừng và bỏ phần đuôi |
| Header hợp lệ nhưng EOF trước khi đủ payload/checksum/footer | Record cuối bị cắt cụt; dừng và bỏ phần đuôi |
| Header đầy đủ nhưng magic/version/length không hợp lệ | Corruption; dừng và báo lỗi |
| Frame đầy đủ nhưng CRC32C không khớp | Corruption; không tự động bỏ qua |
| Frame đầy đủ nhưng footer sai | Corruption; không tự động bỏ qua |
| Sequence sai hoặc bị nhảy | Corruption hoặc sai log generation; không tự động bỏ qua |

Một chính sách bảo thủ coi checksum mismatch là corruption kể cả khi record đó nằm cuối tệp. Có thể byte cuối bị ghi dở, nhưng cũng có thể dữ liệu đã hỏng sau khi ghi. Nếu tự động truncate mọi lỗi checksum ở cuối, ứng dụng có thể âm thầm xóa một record đã từng được xác nhận là hợp lệ.

Nếu định dạng cần tự phân biệt thêm một số dạng torn write, có thể bổ sung checksum cho header, footer có sequence và commit marker, hoặc lưu metadata commit riêng. Dù vậy, checksum mismatch trên một frame có đủ chiều dài vẫn nên được đưa vào quy trình quarantine/repair rõ ràng, không được coi như EOF bình thường.

### Không tìm magic tiếp theo để bỏ qua lỗi ở giữa log

Khi một frame ở giữa tệp bị hỏng, parser thường không còn biết byte tiếp theo thuộc record nào. Tìm chuỗi magic tiếp theo rồi tiếp tục có thể nhận nhầm dữ liệu payload thành header và tạo ra trạng thái không thể tin cậy.

Recovery an toàn nên dừng ở frame đầu tiên không hợp lệ. Giữ lại bản gốc hoặc sao chép vùng lỗi để điều tra; phục hồi từ backup, checkpoint hoặc công cụ repair có hiểu định dạng. Không âm thầm bỏ qua một record giữa log rồi replay các record phía sau như thể chuỗi sự kiện vẫn liên tục.

## 4. Trình tự ghi record để recovery nhận biết được đuôi dở

Writer nên ghi một record theo đúng thứ tự framing:

1. Xác định sequence tiếp theo và payload đã hoàn chỉnh.
2. Tính CRC32C trên header fields và payload.
3. Ghi header.
4. Ghi toàn bộ payload.
5. Ghi checksum.
6. Ghi footer sau cùng.
7. Gọi force theo yêu cầu durability trước khi xác nhận record đã được lưu bền vững cho caller.

Mỗi lần FileChannel.write có thể chỉ ghi một phần ByteBuffer. Writer phải lặp cho tới khi buffer hết:

~~~java
static void writeFully(FileChannel channel, ByteBuffer source)
        throws IOException {
    while (source.hasRemaining()) {
        int written = channel.write(source);
        if (written == 0) {
            Thread.onSpinWait();
        }
    }
}
~~~

Trong ứng dụng thực tế, toàn bộ chu trình append phải được bảo vệ bởi một cơ chế writer serialization. Nếu có nhiều thread cùng ghi, dùng một lock trong JVM hoặc một writer thread duy nhất. Nếu có nhiều process cùng ghi, cần cơ chế khóa liên tiến trình phù hợp với filesystem. Việc đặt channel position về EOF và ghi frame phải nằm trong cùng vùng độc quyền.

Nếu một lần write thất bại giữa chừng, không được nối ngay record kế tiếp vào cuối phần dở. Writer cần dừng, chạy recovery dưới quyền độc quyền để tìm last-good offset và truncate phần đuôi incomplete, sau đó mới tiếp tục sequence tiếp theo.

## 5. Thuật toán recovery: replay tới last-good offset

Recovery scan từ byte offset 0 hoặc từ offset đã được xác thực trong checkpoint. Với mỗi record, parser đọc header trước, kiểm tra length rồi mới cấp phát buffer payload. Sau khi đọc đủ frame, parser xác minh checksum, footer và sequence. Chỉ sau tất cả bước xác minh mới gọi hàm replay.

Các biến quan trọng:

- currentOffset: vị trí bắt đầu record đang kiểm tra.
- lastGoodOffset: vị trí ngay sau record hợp lệ cuối cùng.
- expectedSequence: sequence mà record tiếp theo phải mang.
- fileSize: kích thước log tại lúc bắt đầu scan.
- incompleteTail: cho biết EOF cắt ngang frame cuối.

~~~mermaid
flowchart TD
    A["Bắt đầu tại lastGoodOffset"] --> B{"Còn byte trong log?"}
    B -->|Không| Z["Recovery hoàn tất"]
    B -->|Có| C{"Đủ header cố định?"}
    C -->|Không| T["Đánh dấu incomplete tail"]
    C -->|Có| D["Đọc và xác thực header"]
    D --> E{"Magic, version, sequence, length hợp lệ?"}
    E -->|Không| X["Báo corruption"]
    E -->|Có| F{"Đủ payload, CRC và footer?"}
    F -->|Không| T
    F -->|Có| G["Đọc payload và checksum"]
    G --> H{"CRC và footer hợp lệ?"}
    H -->|Không| X
    H -->|Có| I["Replay record"]
    I --> J["Cập nhật lastGoodOffset và sequence"]
    J --> B
    T --> K["Dừng replay tại record hợp lệ cuối"]
    K --> L["Có quyền ghi độc quyền?"]
    L -->|Có| M["Truncate về lastGoodOffset và force"]
    L -->|Không| N["Chỉ đọc; không append cho tới khi sửa đuôi"]
~~~

Điều kiện để truncate là writer đã dừng và recovery đang giữ quyền ghi độc quyền trên log. Nếu có writer tiếp tục append trong lúc scan, kích thước và nội dung tệp có thể đổi giữa các bước, khiến lastGoodOffset không còn đáng tin cậy.

### Pseudocode

~~~text
lastGoodOffset = checkpointOffset
expectedSequence = checkpointNextSequence

while currentOffset < fileSize:
    nếu không đủ header:
        incompleteTail = true
        break

    đọc header
    xác thực magic, version, sequence và payloadLength

    nếu không đủ payload + checksum + footer:
        incompleteTail = true
        break

    đọc payload, checksum và footer
    xác thực checksum và footer
    replay record đã xác thực

    currentOffset += frameLength
    lastGoodOffset = currentOffset
    expectedSequence += 1

nếu incompleteTail:
    truncate(log, lastGoodOffset)
    force(log)
~~~

Đối với checkpoint, phải xác minh checkpoint đã commit và chỉ ra một offset nằm đúng ranh giới record. Không được dùng một offset tùy ý hoặc một sequence lấy từ file chưa được xác thực. Nếu checkpoint không hợp lệ, fallback về đầu log hoặc quy trình phục hồi đã định nghĩa.

## 6. Ví dụ Java: đọc đủ byte và xác minh checksum

Các ví dụ dưới đây dùng Java 17 trở lên. Lớp FileChannel hỗ trợ positional read, cho phép đọc tại một offset mà không thay đổi channel position. Recovery dùng positional read để việc tính offset rõ ràng và không phụ thuộc vào trạng thái position ngầm.

### Hằng số và kiểu kết quả

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.zip.CRC32C;

final class AppendLogRecovery {
    private static final int MAGIC = 0x4A4C4F47;         // JLOG
    private static final int FOOTER_MAGIC = 0x454E4421; // END!
    private static final short FORMAT_VERSION = 1;

    private static final int HEADER_BYTES =
        Integer.BYTES + Short.BYTES + Long.BYTES + Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;
    private static final int FOOTER_BYTES =
        Integer.BYTES + Long.BYTES;

    private static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    @FunctionalInterface
    interface RecordConsumer {
        void accept(long sequence, byte[] payload) throws IOException;
    }

    record RecoveryResult(
        long lastGoodOffset,
        long nextSequence,
        long recordsReplayed,
        boolean incompleteTailDiscarded
    ) {}

    static final class CorruptLogException extends IOException {
        CorruptLogException(String message) {
            super(message);
        }
    }
}
~~~

Sequence trong ví dụ bắt đầu từ 1. Nếu log được chia segment hoặc replay từ checkpoint, caller truyền sequence kế tiếp đã được xác thực làm firstExpectedSequence.

### Đọc đủ buffer tại offset cụ thể

FileChannel.read có thể trả về ít byte hơn số byte yêu cầu. Hàm sau tiếp tục đọc cho tới khi buffer đầy hoặc gặp EOF:

~~~java
static boolean readFully(
        FileChannel channel,
        ByteBuffer target,
        long position) throws IOException {

    while (target.hasRemaining()) {
        int count = channel.read(target, position);

        if (count < 0) {
            return false;
        }

        if (count == 0) {
            Thread.onSpinWait();
            continue;
        }

        position = Math.addExact(position, count);
    }

    return true;
}
~~~

Giá trị false nghĩa là EOF xuất hiện trước khi buffer đầy. Nó không có nghĩa checksum sai hoặc header không hợp lệ. Caller phải phân loại EOF dựa trên vị trí đang đọc: thiếu header, payload hay footer đều là dấu hiệu record cuối bị cắt cụt khi file không bị một writer khác thay đổi trong lúc recovery.

### Tính CRC32C nhất quán với writer

CRC được tính trên version, sequence, payload length và payload. Writer và reader phải dùng cùng byte order và cùng thứ tự trường:

~~~java
static int checksum(
        short version,
        long sequence,
        int payloadLength,
        byte[] payload) {

    ByteBuffer input = ByteBuffer.allocate(
        Short.BYTES + Long.BYTES + Integer.BYTES + payload.length
    ).order(ByteOrder.BIG_ENDIAN);

    input.putShort(version);
    input.putLong(sequence);
    input.putInt(payloadLength);
    input.put(payload);

    CRC32C crc = new CRC32C();
    crc.update(input.array(), 0, input.position());
    return (int) crc.getValue();
}
~~~

CRC32C phát hiện lỗi ngẫu nhiên với xác suất cao nhưng không phải mã xác thực chống sửa đổi có chủ đích. Nếu log nằm trong môi trường có đối thủ có thể thay nội dung, cần MAC hoặc chữ ký với khóa được quản lý riêng.

### Scan log và truncate phần đuôi chưa hoàn chỉnh

Phương thức dưới đây minh họa một policy bảo thủ:

- EOF giữa header hoặc giữa phần còn lại của frame được coi là incomplete tail.
- Header đầy đủ nhưng sai magic, version, sequence hoặc length là corruption.
- Frame đủ chiều dài nhưng sai CRC32C hoặc footer là corruption.
- Record chỉ được replay sau khi mọi kiểm tra thành công.
- Khi gặp incomplete tail, truncate về offset sau record hợp lệ cuối và force thay đổi metadata tệp.

~~~java
static RecoveryResult recover(
        Path logPath,
        long firstExpectedSequence,
        RecordConsumer consumer) throws IOException {

    Objects.requireNonNull(logPath, "logPath");
    Objects.requireNonNull(consumer, "consumer");

    if (firstExpectedSequence < 1) {
        throw new IllegalArgumentException(
            "firstExpectedSequence phải lớn hơn 0"
        );
    }

    try (FileChannel channel = FileChannel.open(
            logPath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        long fileSize = channel.size();
        long offset = 0;
        long expectedSequence = firstExpectedSequence;
        long recordsReplayed = 0;
        boolean incompleteTail = false;

        while (offset < fileSize) {
            long remaining = fileSize - offset;

            if (remaining < HEADER_BYTES) {
                incompleteTail = true;
                break;
            }

            ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
                .order(ByteOrder.BIG_ENDIAN);

            if (!readFully(channel, header, offset)) {
                incompleteTail = true;
                break;
            }

            header.flip();

            int magic = header.getInt();
            short version = header.getShort();
            long sequence = header.getLong();
            int payloadLength = header.getInt();

            if (magic != MAGIC) {
                throw new CorruptLogException(
                    "Magic không hợp lệ tại offset " + offset
                );
            }

            if (version != FORMAT_VERSION) {
                throw new CorruptLogException(
                    "Version không được hỗ trợ tại offset " + offset
                );
            }

            if (sequence != expectedSequence) {
                throw new CorruptLogException(
                    "Sequence không liên tục tại offset " + offset
                );
            }

            if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
                throw new CorruptLogException(
                    "Payload length không hợp lệ tại offset " + offset
                );
            }

            long frameLength = (long) HEADER_BYTES
                + payloadLength
                + CHECKSUM_BYTES
                + FOOTER_BYTES;

            if (remaining < frameLength) {
                incompleteTail = true;
                break;
            }

            long payloadOffset = Math.addExact(offset, HEADER_BYTES);
            byte[] payload = new byte[payloadLength];

            if (!readFully(
                    channel,
                    ByteBuffer.wrap(payload),
                    payloadOffset)) {
                incompleteTail = true;
                break;
            }

            long checksumOffset = Math.addExact(
                payloadOffset,
                payloadLength
            );

            ByteBuffer checksumBuffer = ByteBuffer.allocate(CHECKSUM_BYTES)
                .order(ByteOrder.BIG_ENDIAN);

            if (!readFully(channel, checksumBuffer, checksumOffset)) {
                incompleteTail = true;
                break;
            }

            checksumBuffer.flip();
            int storedChecksum = checksumBuffer.getInt();

            long footerOffset = Math.addExact(
                checksumOffset,
                CHECKSUM_BYTES
            );

            ByteBuffer footer = ByteBuffer.allocate(FOOTER_BYTES)
                .order(ByteOrder.BIG_ENDIAN);

            if (!readFully(channel, footer, footerOffset)) {
                incompleteTail = true;
                break;
            }

            footer.flip();
            int footerMagic = footer.getInt();
            long footerSequence = footer.getLong();

            int actualChecksum = checksum(
                version,
                sequence,
                payloadLength,
                payload
            );

            if (storedChecksum != actualChecksum) {
                throw new CorruptLogException(
                    "CRC32C không khớp tại offset " + offset
                );
            }

            if (footerMagic != FOOTER_MAGIC
                    || footerSequence != sequence) {
                throw new CorruptLogException(
                    "Footer không hợp lệ tại offset " + offset
                );
            }

            // Chỉ replay sau khi toàn bộ frame đã được xác thực.
            consumer.accept(sequence, payload);

            offset = Math.addExact(offset, frameLength);
            recordsReplayed = Math.addExact(recordsReplayed, 1);

            try {
                expectedSequence = Math.addExact(sequence, 1);
            } catch (ArithmeticException overflow) {
                throw new CorruptLogException(
                    "Sequence bị tràn sau offset " + offset
                );
            }
        }

        if (incompleteTail) {
            channel.truncate(offset);
            channel.force(true);
        }

        return new RecoveryResult(
            offset,
            expectedSequence,
            recordsReplayed,
            incompleteTail
        );
    }
}
~~~

Trong code production, các phương thức readFully và checksum nằm trong cùng lớp hoặc được đặt ở một helper dùng chung với writer. Ví dụ trên mở log bằng READ và WRITE vì nó thực hiện truncate. Nếu muốn chạy audit chỉ đọc, dùng một phiên bản mở READ, trả về lastGoodOffset và incompleteTailDiscarded, rồi để một bước repair có quyền ghi thực hiện truncate sau đó.

Điều kiện quan trọng: caller phải giữ exclusive lock ổn định trước khi gọi recover. Không chỉ khóa trong JVM nếu có process khác cùng mở log. FileLock thường là khóa advisory và hành vi phụ thuộc filesystem/provider; mọi writer phải tuân thủ cùng giao thức khóa.

### Replay callback phải có semantics rõ ràng

RecordConsumer có thể cập nhật state trong bộ nhớ, dựng index hoặc đưa event vào một reducer. Callback chỉ nhận payload sau khi frame đã được xác thực, nhưng bản thân callback vẫn có thể thất bại giữa lúc áp dụng nghiệp vụ.

Vì vậy:

- Replay nên có thể chạy lại an toàn từ checkpoint hoặc trạng thái ban đầu.
- Nếu callback ghi ra một hệ thống khác, cần idempotency key dựa trên log ID và sequence.
- Không đánh dấu checkpoint tiến lên trước khi state tương ứng đã được commit.
- Nếu callback ném IOException, recovery dừng và không truncate phần log chỉ vì callback lỗi.
- Khi restart, replay có thể gặp lại record cuối đã áp dụng trước khi crash; reducer hoặc checkpoint phải xử lý tình huống đó.

Không có cách nào để một lần đọc record tự động tạo transaction nguyên tử giữa log và một database bên ngoài. Cần thiết kế checkpoint, idempotency hoặc transaction protocol cho ranh giới đó.




