# Kiểm thử bản ghi rỗng, lớn, sai độ dài và hỏng mã kiểm tra

File store thường ghi dữ liệu thành các frame hoặc record có header, payload và mã kiểm tra (checksum/CRC). Parser phải xử lý được cả dữ liệu hợp lệ lẫn dữ liệu bị cắt cụt, length bị sửa, payload quá lớn hoặc checksum không khớp. Đây là ranh giới tin cậy quan trọng: file có thể bị hỏng do crash, lỗi thiết bị, bug ghi dữ liệu, phiên bản format không tương thích hoặc input bị cố ý chế tạo.

Một parser an toàn không cấp phát bộ nhớ theo length chưa được xác minh, không coi EOF giữa record là kết thúc bình thường, không bỏ qua checksum mismatch và không tự sửa dữ liệu chỉ vì phát hiện lỗi. Bộ kiểm thử cần chứng minh các trường hợp biên được phân loại rõ ràng, không gây cấp phát quá mức, không treo, không đọc nhầm record kế tiếp và không làm hỏng trạng thái đã commit.

## Phân biệt bản ghi rỗng và file rỗng

Hai tình huống có ý nghĩa khác nhau:

- **File rỗng:** không có byte nào. Nếu file được kỳ vọng chứa đúng một record, đây là lỗi thiếu record. Nếu đang đọc một log nhiều record, EOF ở ranh giới record có thể là kết thúc bình thường.
- **Record có payload rỗng:** frame vẫn có header, length bằng 0 và checksum hợp lệ. Đây có thể là một record hợp lệ, ví dụ tombstone, heartbeat hoặc event không có payload.

Không nên dùng payload length bằng 0 để biểu diễn file bị thiếu. Nếu ứng dụng cho phép record rỗng, parser phải xác minh header và CRC như mọi record khác.

| Input | Kết quả mong đợi |
|---|---|
| File không có byte, API yêu cầu một record | EMPTY_FILE |
| Stream log EOF đúng ranh giới record | Kết thúc bình thường |
| Frame hợp lệ, payload length = 0 | Record hợp lệ nếu schema cho phép |
| Header chỉ có một phần rồi EOF | TRUNCATED_HEADER |
| Header hợp lệ, payload thiếu byte | TRUNCATED_PAYLOAD |
| Payload đủ nhưng CRC thiếu byte | TRUNCATED_CHECKSUM |

Nếu schema nghiệp vụ không cho phép payload rỗng, đó là lỗi validation ở lớp schema, khác với lỗi framing. Giữ hai lớp riêng giúp chẩn đoán đúng nguyên nhân.

## Thiết kế một frame có length và CRC

Để kiểm thử có cơ sở rõ ràng, dùng một format minh họa:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Magic | 4 byte | Nhận diện file format |
| Version | 1 byte | Phiên bản framing |
| Flags | 1 byte | Các cờ được định nghĩa |
| Payload length | 4 byte | Số byte payload, big-endian |
| Sequence | 8 byte | Thứ tự record, không âm |
| Payload | 0 đến 1 MiB | Nội dung record |
| CRC32C | 4 byte | CRC của header và payload |

Header có 18 byte, trailer CRC có 4 byte. Giới hạn payload tối đa trong ví dụ là 1 MiB. Đây là giới hạn format do ứng dụng đặt ra, không phải giới hạn mà parser suy ra từ file.

~~~text
+----------+---------+-------+---------------+----------+---------+---------+
| Magic 4B | Ver 1B  |Flags  | Length 4B     | Seq 8B   |Payload  | CRC 4B  |
+----------+---------+-------+---------------+----------+---------+---------+
|<-------------------- Header 18 bytes ---------------->|           |
~~~

CRC32C phát hiện lỗi byte ngẫu nhiên. Nó không phải hash mật mã và không chống được attacker chủ động sửa payload rồi tính lại CRC. Nếu cần xác thực nguồn dữ liệu trước đối thủ có thể sửa file, dùng HMAC hoặc chữ ký số trên metadata/payload theo threat model.

CRC phải được tính trên cùng một dải byte ở writer và reader. Trong format này, CRC bao phủ toàn bộ header gồm magic/version/flags/length/sequence và payload; không bao gồm chính trường CRC.

## Các lỗi parser phải phát hiện

### Length âm hoặc không hợp lệ

Nếu length được đọc vào Java int có dấu, giá trị có bit cao nhất bằng 1 trở thành số âm. Parser phải từ chối trước khi cấp phát. Nếu format dùng unsigned length, phải đọc thành long và kiểm tra giới hạn trước khi ép kiểu int.

### Length vượt giới hạn

Không được gọi allocate(length) ngay sau khi đọc header. Kiểm tra length âm, giới hạn format, giới hạn cấu hình và giới hạn tài nguyên trước. Một file có thể khai báo payload hàng gigabyte dù thực tế chỉ chứa vài byte; nếu parser cấp phát trước khi kiểm tra, một record lỗi có thể gây OutOfMemoryError.

### Truncated record

EOF giữa header, payload hoặc checksum là các lỗi khác nhau. Không được coi mọi EOF là kết thúc log bình thường. Chỉ EOF khi chưa đọc byte nào của header mới là ranh giới record sạch.

### Trailing bytes hoặc nhiều record

Một file snapshot được định nghĩa chứa đúng một record phải từ chối byte thừa sau frame. Một append-only log có thể chứa nhiều frame nối tiếp, vì vậy parser log đọc frame tiếp theo thay vì gọi phần còn lại là trailing garbage. Quy tắc phụ thuộc contract của file.

### Checksum mismatch

CRC sai có thể do payload bị đổi, header bị đổi, ghi dở hoặc lỗi thiết bị. Không trả payload cho caller như thể record hợp lệ. Ghi nhận offset/sequence và phân loại lỗi; với log, không bỏ qua record hỏng ở giữa rồi tiếp tục replay event sau.

## Thứ tự kiểm tra an toàn

Một parser nên thực hiện các bước theo thứ tự:

1. Đọc đủ header cố định; nếu EOF trước byte đầu tiên thì trả clean EOF, nếu EOF sau đó thì báo truncated header.
2. Kiểm tra magic và version.
3. Kiểm tra flags có được hỗ trợ không.
4. Đọc length và sequence.
5. Từ chối length âm, length vượt MAX_PAYLOAD và sequence không hợp lệ.
6. Tính kích thước cần thiết bằng long hoặc phép toán có kiểm tra overflow.
7. Chỉ sau các kiểm tra trên mới cấp phát payload buffer.
8. Đọc đủ payload; EOF giữa payload là truncated payload.
9. Đọc đủ CRC; EOF giữa CRC là truncated checksum.
10. Tính lại CRC và so sánh.
11. Chỉ trả record sau khi CRC hợp lệ.
12. Áp dụng validation schema/semantic ở lớp tiếp theo.

Không để parser cấp phát theo một length do file cung cấp trước khi kiểm tra giới hạn. Không deserialize object tùy ý từ byte stream. Hãy parse primitive có giới hạn và kiểm tra schema trước khi tạo object nghiệp vụ.

## Ví dụ Java: parser có giới hạn và phân loại lỗi

Đoạn code sau dùng channel blocking, big-endian và CRC32C. Hàm readNext trả null chỉ khi EOF xảy ra trước byte đầu tiên của một header mới. Các trường hợp EOF giữa frame đều ném CorruptRecordException.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.ReadableByteChannel;
import java.util.zip.CRC32C;

record StoredRecord(long sequence, byte[] payload) {
    StoredRecord {
        if (payload == null) {
            throw new IllegalArgumentException("payload không được null");
        }
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

final class CorruptRecordException extends IOException {
    private final String code;

    CorruptRecordException(String code, String message) {
        super(message);
        this.code = code;
    }

    String code() {
        return code;
    }
}

final class RecordCodec {
    static final int MAGIC = 0x46505231;
    static final byte VERSION = 1;
    static final byte FLAGS = 0;
    static final int HEADER_SIZE = 18;
    static final int CRC_SIZE = 4;
    static final int MAX_PAYLOAD = 1024 * 1024;

    private RecordCodec() {}

    static byte[] encode(long sequence, byte[] payload)
            throws IOException {
        if (sequence < 0 || payload == null
                || payload.length > MAX_PAYLOAD) {
            throw new IllegalArgumentException("Record không hợp lệ");
        }

        ByteBuffer header = ByteBuffer.allocate(HEADER_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
        header.putInt(MAGIC);
        header.put(VERSION);
        header.put(FLAGS);
        header.putInt(payload.length);
        header.putLong(sequence);

        byte[] headerBytes = header.array();
        CRC32C crc = new CRC32C();
        crc.update(headerBytes, 0, headerBytes.length);
        crc.update(payload, 0, payload.length);

        int frameSize = Math.addExact(
            Math.addExact(HEADER_SIZE, payload.length), CRC_SIZE);
        ByteBuffer frame = ByteBuffer.allocate(frameSize)
            .order(ByteOrder.BIG_ENDIAN);
        frame.put(headerBytes);
        frame.put(payload);
        frame.putInt((int) crc.getValue());
        return frame.array();
    }

    static StoredRecord readNext(ReadableByteChannel channel)
            throws IOException {
        ByteBuffer header = ByteBuffer.allocate(HEADER_SIZE);
        readHeaderOrCleanEof(channel, header);
        if (header.position() == 0) {
            return null;
        }
        header.flip();

        byte[] headerBytes = new byte[HEADER_SIZE];
        header.get(headerBytes);
        ByteBuffer fields = ByteBuffer.wrap(headerBytes)
            .order(ByteOrder.BIG_ENDIAN);

        int magic = fields.getInt();
        byte version = fields.get();
        byte flags = fields.get();
        int payloadLength = fields.getInt();
        long sequence = fields.getLong();

        if (magic != MAGIC) {
            throw new CorruptRecordException("BAD_MAGIC", "Magic không hợp lệ");
        }
        if (version != VERSION) {
            throw new CorruptRecordException(
                "UNSUPPORTED_VERSION", "Version không được hỗ trợ");
        }
        if (flags != FLAGS) {
            throw new CorruptRecordException(
                "UNSUPPORTED_FLAGS", "Flags không được hỗ trợ");
        }
        if (payloadLength < 0) {
            throw new CorruptRecordException(
                "NEGATIVE_LENGTH", "Payload length âm");
        }
        if (payloadLength > MAX_PAYLOAD) {
            throw new CorruptRecordException(
                "PAYLOAD_TOO_LARGE", "Payload vượt giới hạn format");
        }
        if (sequence < 0) {
            throw new CorruptRecordException(
                "INVALID_SEQUENCE", "Sequence âm");
        }

        // Chỉ cấp phát sau khi length đã được kiểm tra.
        ByteBuffer payloadBuffer = ByteBuffer.allocate(payloadLength);
        readFully(channel, payloadBuffer, "TRUNCATED_PAYLOAD");
        byte[] payload = payloadBuffer.array();

        ByteBuffer crcBuffer = ByteBuffer.allocate(CRC_SIZE)
            .order(ByteOrder.BIG_ENDIAN);
        readFully(channel, crcBuffer, "TRUNCATED_CHECKSUM");
        crcBuffer.flip();
        int storedCrc = crcBuffer.getInt();

        CRC32C crc = new CRC32C();
        crc.update(headerBytes, 0, headerBytes.length);
        crc.update(payload, 0, payload.length);
        if ((int) crc.getValue() != storedCrc) {
            throw new CorruptRecordException(
                "CHECKSUM_MISMATCH", "CRC32C không khớp");
        }

        return new StoredRecord(sequence, payload);
    }

    static StoredRecord readSingle(ReadableByteChannel channel)
            throws IOException {
        StoredRecord record = readNext(channel);
        if (record == null) {
            throw new CorruptRecordException(
                "EMPTY_FILE", "File không chứa record");
        }

        ByteBuffer extra = ByteBuffer.allocate(1);
        while (true) {
            int count = channel.read(extra);
            if (count < 0) {
                return record;
            }
            if (count > 0) {
                throw new CorruptRecordException(
                    "TRAILING_BYTES", "File có byte sau record duy nhất");
            }
            Thread.yield();
        }
    }

    private static void readHeaderOrCleanEof(
            ReadableByteChannel channel,
            ByteBuffer header) throws IOException {
        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                if (header.position() == 0) {
                    return;
                }
                throw new CorruptRecordException(
                    "TRUNCATED_HEADER", "EOF giữa header");
            }
            if (count == 0) {
                Thread.yield();
            }
        }
    }

    private static void readFully(
            ReadableByteChannel channel,
            ByteBuffer target,
            String eofCode) throws IOException {
        while (target.hasRemaining()) {
            int count = channel.read(target);
            if (count < 0) {
                throw new CorruptRecordException(
                    eofCode, "EOF trước khi đọc đủ trường");
            }
            if (count == 0) {
                Thread.yield();
            }
        }
    }
}
~~~

Parser này dùng giới hạn payload cố định 1 MiB và chỉ chấp nhận flags bằng 0. Với format thực tế, giới hạn có thể đến từ cấu hình nhưng phải có hard upper bound. Các channel được truyền vào phải là blocking channel; với non-blocking channel cần tích hợp selector/deadline thay vì lặp chờ vô hạn khi read trả 0.

readNext phục vụ log nhiều frame; EOF sạch ở ranh giới frame trả null. readSingle phục vụ file được định nghĩa chứa đúng một frame và từ chối byte thừa. Ở tầng file, caller vẫn phải quyết định empty file là hợp lệ hay không theo contract.

## Vì sao phải kiểm tra length trước khi allocate?

Giả sử header khai báo payload length là 2.000.000.000 byte nhưng file chỉ có 18 byte header. Nếu parser allocate theo giá trị đó trước khi kiểm tra, một file nhỏ có thể khiến process hết heap hoặc ném OutOfMemoryError.

Quy tắc:

- Từ chối length âm.
- Từ chối length lớn hơn giới hạn format.
- Nếu format dùng unsigned length, đọc vào long rồi so sánh với giới hạn trước khi ép kiểu.
- Tính tổng kích thước bằng long hoặc Math.addExact.
- Giới hạn số record, tổng bytes và thời gian parse nếu file có thể rất lớn.
- Không tin Content-Length, file size hoặc metadata bên ngoài thay cho kiểm tra bên trong frame.

Khi parse từ byte array, so sánh expected frame length với remaining bytes trước khi tạo slice hoặc copy. Khi parse từ channel, đọc đủ header trước, kiểm tra length rồi mới allocate payload.

## Bộ kiểm thử JUnit 5

Các test nên kiểm tra cả mã lỗi lẫn hành vi tài nguyên. Một test chỉ xác nhận có IOException là chưa đủ: parser có thể từ chối sai lý do, cấp phát quá lớn trước khi lỗi, hoặc coi truncated tail là clean EOF.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.Channels;
import java.nio.channels.ReadableByteChannel;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class RecordCodecTest {
    private static CorruptRecordException expectCode(
            String code, ThrowingRunnable action) throws Exception {
        CorruptRecordException error =
            assertThrows(CorruptRecordException.class, action::run);
        assertEquals(code, error.code());
        return error;
    }

    @Test
    void acceptsValidEmptyPayload() throws Exception {
        byte[] encoded = RecordCodec.encode(7, new byte[0]);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(7, record.sequence());
            assertEquals(0, record.payload().length);
        }
    }

    @Test
    void rejectsEmptyFileWhenOneRecordIsRequired() throws Exception {
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(new byte[0]))) {
            expectCode("EMPTY_FILE", () -> RecordCodec.readSingle(channel));
        }
    }

    @Test
    void rejectsNegativeLengthBeforeReadingPayload() throws Exception {
        byte[] header = headerWithLength(-1);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(header))) {
            expectCode("NEGATIVE_LENGTH", () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsOversizedLengthBeforePayloadAllocation() throws Exception {
        byte[] header = headerWithLength(RecordCodec.MAX_PAYLOAD + 1);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(header))) {
            expectCode(
                "PAYLOAD_TOO_LARGE",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTruncatedHeader() throws Exception {
        byte[] valid = RecordCodec.encode(1, new byte[] {1, 2, 3});
        byte[] truncated = Arrays.copyOf(valid, 9);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(truncated))) {
            expectCode(
                "TRUNCATED_HEADER",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTruncatedPayload() throws Exception {
        byte[] valid = RecordCodec.encode(1, new byte[] {1, 2, 3, 4});
        byte[] truncated = Arrays.copyOf(
            valid, RecordCodec.HEADER_SIZE + 2);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(truncated))) {
            expectCode(
                "TRUNCATED_PAYLOAD",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTruncatedChecksum() throws Exception {
        byte[] valid = RecordCodec.encode(1, new byte[] {1, 2, 3});
        byte[] truncated = Arrays.copyOf(valid, valid.length - 2);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(truncated))) {
            expectCode(
                "TRUNCATED_CHECKSUM",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsCorruptedPayloadChecksum() throws Exception {
        byte[] encoded = RecordCodec.encode(2, new byte[] {10, 20, 30});
        encoded[RecordCodec.HEADER_SIZE + 1] ^= 0x40;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "CHECKSUM_MISMATCH",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsHeaderMutationEvenWhenFieldsRemainValid() throws Exception {
        byte[] encoded = RecordCodec.encode(2, new byte[] {10, 20, 30});
        // Thay byte thấp của sequence: sequence vẫn không âm nhưng CRC cũ sai.
        encoded[RecordCodec.HEADER_SIZE - 1] ^= 0x01;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "CHECKSUM_MISMATCH",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsCorruptedChecksumField() throws Exception {
        byte[] encoded = RecordCodec.encode(5, new byte[] {6, 7});
        encoded[encoded.length - 1] ^= 0x20;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "CHECKSUM_MISMATCH",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void readsMultipleFramesAndAcceptsCleanEofAtBoundary() throws Exception {
        byte[] first = RecordCodec.encode(1, new byte[] {1});
        byte[] second = RecordCodec.encode(2, new byte[] {2, 3});
        byte[] stream = ByteBuffer.allocate(first.length + second.length)
            .put(first)
            .put(second)
            .array();

        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(stream))) {
            assertEquals(1, RecordCodec.readNext(channel).sequence());
            assertEquals(2, RecordCodec.readNext(channel).sequence());
            assertNull(RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsUnsupportedVersion() throws Exception {
        byte[] encoded = RecordCodec.encode(4, new byte[] {1});
        encoded[4] = (byte) (RecordCodec.VERSION + 1);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            expectCode(
                "UNSUPPORTED_VERSION",
                () -> RecordCodec.readNext(channel));
        }
    }

    @Test
    void rejectsTrailingBytesInSingleRecordFile() throws Exception {
        byte[] frame = RecordCodec.encode(3, new byte[] {9});
        byte[] withExtra = Arrays.copyOf(frame, frame.length + 1);
        withExtra[withExtra.length - 1] = 0x55;
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(withExtra))) {
            expectCode(
                "TRAILING_BYTES",
                () -> RecordCodec.readSingle(channel));
        }
    }

    @Test
    void acceptsMaximumPayload() throws Exception {
        byte[] payload = new byte[RecordCodec.MAX_PAYLOAD];
        Arrays.fill(payload, (byte) 0x2A);
        byte[] encoded = RecordCodec.encode(9, payload);
        try (ReadableByteChannel channel =
                Channels.newChannel(new ByteArrayInputStream(encoded))) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(payload.length, record.payload().length);
            assertArrayEquals(payload, record.payload());
        }
    }

    @Test
    void readsHeaderWhenChannelReturnsOnlySmallFragments() throws Exception {
        byte[] encoded = RecordCodec.encode(11, new byte[] {4, 5, 6});
        try (ReadableByteChannel channel = new FragmentedChannel(encoded, 2)) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(11, record.sequence());
            assertArrayEquals(new byte[] {4, 5, 6}, record.payload());
        }
    }

    private static byte[] headerWithLength(int length) {
        return ByteBuffer.allocate(RecordCodec.HEADER_SIZE)
            .order(ByteOrder.BIG_ENDIAN)
            .putInt(RecordCodec.MAGIC)
            .put(RecordCodec.VERSION)
            .put(RecordCodec.FLAGS)
            .putInt(length)
            .putLong(1)
            .array();
    }

    @FunctionalInterface
    interface ThrowingRunnable {
        void run() throws Exception;
    }

    static final class FragmentedChannel implements ReadableByteChannel {
        private final byte[] data;
        private final int maxChunk;
        private int offset;
        private boolean open = true;

        FragmentedChannel(byte[] data, int maxChunk) {
            this.data = data.clone();
            this.maxChunk = maxChunk;
        }

        @Override
        public int read(ByteBuffer target) {
            if (!open) {
                throw new IllegalStateException("Channel đã đóng");
            }
            if (offset == data.length) {
                return -1;
            }
            int count = Math.min(
                Math.min(maxChunk, target.remaining()),
                data.length - offset);
            target.put(data, offset, count);
            offset += count;
            return count;
        }

        @Override
        public boolean isOpen() {
            return open;
        }

        @Override
        public void close() {
            open = false;
        }
    }
}
~~~

Các test này là ví dụ cho format ở trên; khi áp dụng vào dự án, thay fixture theo wire format thực và giữ các assertion về thứ tự kiểm tra. Test oversized length chỉ cung cấp header nhưng mong parser báo PAYLOAD_TOO_LARGE, chứng minh parser không thử đọc hoặc allocate payload trước khi áp giới hạn.

## Kiểm thử file thật với thư mục tạm

Unit test trên byte array/channel giúp kiểm tra parser. Cần thêm test tích hợp với file thật để kiểm tra kích thước, EOF, force và hành vi mở file:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RecordFileTest {
    @TempDir
    Path temp;

    @Test
    void readsValidFrameFromFile() throws Exception {
        Path file = temp.resolve("record.bin");
        byte[] frame = RecordCodec.encode(12, new byte[] {1, 2});
        try (FileChannel writer = FileChannel.open(
                file,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer bytes = ByteBuffer.wrap(frame);
            while (bytes.hasRemaining()) {
                writer.write(bytes);
            }
            writer.force(true);
        }

        try (FileChannel channel = FileChannel.open(
                file, StandardOpenOption.READ)) {
            StoredRecord record = RecordCodec.readSingle(channel);
            assertEquals(12, record.sequence());
            assertArrayEquals(new byte[] {1, 2}, record.payload());
        }
    }

    @Test
    void detectsEmptyFile() throws Exception {
        Path file = temp.resolve("empty.bin");
        Files.createFile(file);

        try (FileChannel channel = FileChannel.open(
                file, StandardOpenOption.READ)) {
            CorruptRecordException error = assertThrows(
                CorruptRecordException.class,
                () -> RecordCodec.readSingle(channel));
            assertEquals("EMPTY_FILE", error.code());
        }
    }

    @Test
    void detectsTruncatedTailAfterRestart() throws Exception {
        Path file = temp.resolve("tail.bin");
        byte[] frame = RecordCodec.encode(13, new byte[] {7, 8, 9});
        Files.write(file, java.util.Arrays.copyOf(frame, frame.length - 1));

        try (FileChannel channel = FileChannel.open(
                file, StandardOpenOption.READ)) {
            CorruptRecordException error = assertThrows(
                CorruptRecordException.class,
                () -> RecordCodec.readSingle(channel));
            assertEquals("TRUNCATED_CHECKSUM", error.code());
        }
    }
}
~~~

Không dùng thư mục production trong test. Mỗi test cần một thư mục tạm riêng để không phụ thuộc thứ tự chạy và không ghi đè dữ liệu khác.

## Kiểm thử length mismatch và overflow

Length mismatch không chỉ có một dạng:

- Header khai báo length âm.
- Header khai báo length lớn hơn MAX_PAYLOAD.
- Header khai báo length hợp lệ nhưng payload thực tế ngắn.
- File có payload đúng length nhưng thiếu CRC.
- File có một frame hợp lệ rồi còn byte thừa trong contract single-record.
- File log có frame hợp lệ rồi một tail frame chưa hoàn chỉnh.

Nếu format dùng unsigned 32-bit length, giá trị tối đa wire format có thể lớn hơn Integer.MAX_VALUE. Đọc vào long:

~~~java
long unsignedLength = Integer.toUnsignedLong(buffer.getInt());
if (unsignedLength > MAX_PAYLOAD) {
    throw new CorruptRecordException(
        "PAYLOAD_TOO_LARGE", "Payload vượt giới hạn");
}
int payloadLength = Math.toIntExact(unsignedLength);
~~~

Khi tính expected frame size:

~~~java
long expected = Math.addExact(
    Math.addExact((long) HEADER_SIZE, payloadLength),
    CRC_SIZE);
~~~

Dùng long và Math.addExact giúp phát hiện overflow trước khi chuyển sang int hoặc cấp phát. Dù MAX_PAYLOAD hiện tại nhỏ, phép tính có kiểm tra vẫn bảo vệ khi format thay đổi.

## Kiểm thử CRC và checksum

Với frame hợp lệ, tạo các biến thể:

1. Flip một bit trong magic; mong BAD_MAGIC.
2. Thay version chưa hỗ trợ; mong UNSUPPORTED_VERSION.
3. Đổi flags không được định nghĩa; mong UNSUPPORTED_FLAGS.
4. Flip một byte payload; mong CHECKSUM_MISMATCH.
5. Flip một byte sequence hoặc length nhưng vẫn hợp lệ cú pháp; CRC phải mismatch.
6. Flip byte trong trường CRC; mong CHECKSUM_MISMATCH.
7. Cắt bớt một đến ba byte cuối CRC; mong TRUNCATED_CHECKSUM.
8. Ghi CRC của payload nhưng bỏ qua header; parser phải phát hiện vì contract bao phủ header.

CRC phải được kiểm tra trước khi payload được chuyển lên lớp nghiệp vụ. Nếu parser cần stream payload lớn, có thể tính CRC theo chunk trong khi đọc nhưng vẫn không publish record cho caller cho đến khi checksum cuối cùng hợp lệ.

## Kiểm thử record lớn và giới hạn tài nguyên

Kiểm thử ít nhất:

- Payload kích thước 0.
- Payload nhỏ.
- Payload đúng MAX_PAYLOAD.
- Payload MAX_PAYLOAD + 1.
- Length âm.
- Nhiều record liên tiếp với tổng stream lớn.
- Record lớn nhưng file bị cắt sau header.
- Nhiều frame nhỏ làm tổng record count rất lớn.

Ngoài correctness, theo dõi:

- Heap/direct memory trước và sau parse.
- Số lần allocate và GC pause.
- Thời gian parse một record MAX_PAYLOAD.
- Thời gian parse stream dài.
- Hành vi khi channel đọc chậm hoặc trả fragment nhỏ.
- Parser không giữ nhiều payload cùng lúc ngoài giới hạn concurrency.

Không dùng test payload cực lớn bằng cách thật sự allocate hàng gigabyte trên CI. Với oversized length, chỉ cần header giả lập để xác minh parser từ chối trước allocation. Test max hợp lệ dùng giới hạn format nhỏ và ổn định.

## Fuzzing và property-based testing

Parser nhị phân là ứng viên tốt cho fuzz testing vì input có thể được biến đổi theo byte:

- Cắt file tại mọi offset từ 0 đến frame length.
- Thay từng byte header, payload và CRC.
- Thay length bằng -1, 0, MAX, MAX+1 và các giá trị biên.
- Tạo nhiều frame nối nhau rồi cắt ở giữa frame bất kỳ.
- Ghép frame hợp lệ với byte rác.
- Tạo sequence trùng, giảm hoặc vượt giới hạn nghiệp vụ.
- Sinh payload ngẫu nhiên và round-trip encode/decode.

Property quan trọng:

~~~text
decode(encode(sequence, payload)) == (sequence, payload)

Với mọi payload length <= MAX_PAYLOAD:
  encode tạo frame có CRC đúng.

Với mọi length > MAX_PAYLOAD hoặc length âm:
  parser từ chối trước khi cấp phát payload.

Với mọi prefix không đầy đủ của một frame:
  parser báo truncated, không trả record giả.

Với mọi thay đổi byte thuộc vùng CRC bao phủ:
  parser không trả record như dữ liệu hợp lệ.
~~~

Fuzzer nên chạy trong process cô lập với giới hạn thời gian và bộ nhớ. Lưu seed gây lỗi để tái hiện regression. Nếu parser nhận input từ file bên ngoài, fuzz cả parser byte-level lẫn pipeline mở file, xác minh manifest và xử lý lỗi.

## Kiểm thử crash giữa lúc ghi record

Writer thường ghi header, payload và CRC thành nhiều lần write. Crash có thể xảy ra sau mỗi lần:

1. Chưa ghi byte nào.
2. Ghi một phần header.
3. Ghi đủ header nhưng chưa ghi payload.
4. Ghi một phần payload.
5. Ghi đủ payload nhưng chưa ghi CRC.
6. Ghi CRC nhưng chưa force.
7. Force file nhưng chưa commit checkpoint/manifest.
8. Commit checkpoint nhưng response chưa trả cho caller.

Sau restart, parser phải phân biệt record chưa hoàn chỉnh với record đã commit. Với append-only log, nếu chỉ tail chưa commit bị cắt cụt và checkpoint xác nhận record đó chưa commit, recovery có thể truncate về offset commit cuối theo protocol. Nếu checksum sai ở giữa log hoặc checkpoint nói record đã commit, không được âm thầm truncate và bỏ dữ liệu; chuyển sang recovery/repair theo chính sách.

Đặt fault injection hook sau từng bước write/force/checkpoint. Mỗi test dừng process hoặc mô phỏng crash, mở process mới, scan lại log và xác minh:

- Không có record chưa commit được trả như committed.
- Mọi record đã commit vẫn tồn tại và checksum hợp lệ.
- Sequence không bị nhân đôi hoặc nhảy ngoài quy tắc.
- Recovery không vượt checkpoint bền vững.
- Một tail chưa hoàn chỉnh có thể được xử lý theo policy đã định.

## Phân loại lỗi và hành vi hệ thống

Không nên gom tất cả lỗi thành một IOException chung rồi tiếp tục đọc:

| Mã lỗi | Phát hiện | Hành động thường dùng |
|---|---|---|
| EMPTY_FILE | File yêu cầu một record nhưng không có byte | Kiểm tra metadata/manifest |
| BAD_MAGIC | File không thuộc format mong đợi | Từ chối parse |
| UNSUPPORTED_VERSION | Format version chưa hỗ trợ | Dùng reader tương thích hoặc migration |
| NEGATIVE_LENGTH | Length có dấu âm | Cách ly record/file |
| PAYLOAD_TOO_LARGE | Length vượt hard limit | Từ chối trước allocation, audit |
| TRUNCATED_HEADER | EOF giữa header | Tail recovery chỉ khi chưa commit |
| TRUNCATED_PAYLOAD | EOF giữa payload | Không trả record |
| TRUNCATED_CHECKSUM | EOF giữa CRC | Không trả record |
| CHECKSUM_MISMATCH | CRC không khớp | Cách ly, verify replica/backup |
| TRAILING_BYTES | File single-record có byte thừa | Từ chối file hoặc kiểm tra format |
| INVALID_SEQUENCE | Sequence không hợp lệ | Dừng replay và điều tra |

Với log nhiều record, phân biệt lỗi ở tail với lỗi ở giữa. Tail có thể là write chưa hoàn tất nếu protocol cho phép; lỗi ở giữa thường có nghĩa dữ liệu đã commit bị hỏng hoặc parser đang đọc sai format. Không skip frame lỗi rồi tiếp tục áp dụng event sau nếu tính đúng đắn phụ thuộc thứ tự.

## Các lỗi trong chính bộ test cần tránh

- Chỉ test payload rỗng mà không test file rỗng.
- Chỉ test length quá lớn nhưng không xác minh lỗi xảy ra trước allocation.
- Dùng một frame hợp lệ cho cả trường hợp truncated header/payload/checksum.
- Chỉ assert exception type mà không assert error code.
- Tạo CRC sai nhưng vô tình làm length/header sai trước đó, khiến test không đi đến checksum branch.
- Không test channel trả partial read.
- Dùng một payload lặp toàn byte 0 cho mọi benchmark và fuzz fixture.
- Cho parser bỏ qua record checksum sai rồi test chỉ đếm số record còn lại.
- Test cleanup bằng cách xóa file thật trong storage root.
- Không chạy test qua process restart cho các tình huống crash durability.

Mỗi test nên cô lập một lỗi chính để chứng minh parser đi đúng nhánh. Có thể có thêm test kết hợp nhiều lỗi để xác nhận thứ tự ưu tiên validation, nhưng không thay thế test đơn lẻ.

## Checklist trước khi phát hành parser

- [ ] Format có magic, version, length và checksum được định nghĩa rõ.
- [ ] Có hard upper bound cho payload và tổng resource.
- [ ] Length được kiểm tra trước allocation.
- [ ] EOF sạch chỉ được chấp nhận tại ranh giới record.
- [ ] Payload rỗng và file rỗng được phân biệt.
- [ ] Truncated header, payload và checksum có mã lỗi riêng.
- [ ] CRC bao phủ đúng header và payload theo format.
- [ ] Checksum mismatch không trả dữ liệu cho caller.
- [ ] Single-record file từ chối trailing bytes.
- [ ] Log parser hỗ trợ nhiều frame và phân loại tail/middle corruption.
- [ ] Partial read được xử lý bằng vòng lặp đọc đủ.
- [ ] Fuzz/property tests có giới hạn CPU và memory.
- [ ] Crash tests xác minh checkpoint và record commit sau restart.
- [ ] Error code, offset và sequence được ghi log mà không lộ payload nhạy cảm.

## Kết luận

Kiểm thử record rỗng, lớn, sai length và checksum hỏng phải bao phủ cả format, parser, tài nguyên và recovery. File rỗng khác record có payload length bằng 0; EOF sạch chỉ hợp lệ ở ranh giới record. Parser phải xác minh magic/version/flags, từ chối length âm hoặc quá giới hạn trước allocation, đọc đủ payload và CRC, rồi mới trả record. Test cần bao gồm truncated header/payload/checksum, byte thừa, partial read, CRC mismatch, payload tối đa, fuzzing và crash ở từng điểm ghi. Khi record đã commit bị hỏng, dừng và phục hồi từ nguồn tin cậy; không bỏ qua checksum hoặc tự sửa length để tiếp tục.
