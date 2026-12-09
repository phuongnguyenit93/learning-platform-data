# Lưu và đọc dữ liệu Unicode, số thập phân và ngày giờ

Một file store thực tế thường phải lưu nhiều loại dữ liệu trong cùng một record: tên người hoặc địa điểm có dấu và ký tự ngoài ASCII, số tiền hoặc đại lượng cần độ chính xác thập phân, ngày nghiệp vụ và thời điểm một sự kiện xảy ra. Nếu chuyển mọi giá trị thành chuỗi theo locale của máy, dùng double cho tiền hoặc lưu ngày giờ mà không có múi giờ, dữ liệu có thể đổi nghĩa khi chuyển máy, nâng phiên bản Java hoặc phục hồi trên môi trường khác.

Bài thực hành này xây dựng một record có tên Unicode, giá trị BigDecimal, ngày LocalDate và thời điểm Instant kèm ZoneId cùng offset tại lúc ghi. Ta định nghĩa format có version, length và CRC32C; mã hóa chuỗi bằng UTF-8; parse số thập phân không qua floating point; biểu diễn ngày và thời điểm theo chuẩn rõ ràng; rồi ghi file bất biến qua staging, force và atomic move.

Kết quả mong đợi là dữ liệu đọc lại giữ nguyên nội dung Unicode, giữ nguyên giá trị và scale thập phân theo policy, giữ đúng ngày nghiệp vụ, và phân biệt được hai thời điểm có cùng giờ địa phương trong lúc đổi giờ mùa hè (DST).

## 1. Mô hình dữ liệu cần lưu

Record minh họa:

| Trường | Kiểu Java | Ý nghĩa |
|---|---|---|
| name | String | Tên hiển thị, có thể chứa Unicode |
| amount | BigDecimal | Giá trị thập phân chính xác |
| businessDate | LocalDate | Ngày nghiệp vụ, không có giờ hoặc múi giờ |
| occurredAt | Instant | Thời điểm tuyệt đối trên timeline UTC |
| zoneId | ZoneId | Múi giờ vùng dùng để hiển thị/thực hiện quy tắc |
| originalOffset | ZoneOffset | Offset thực tế tại lúc ghi, phục vụ audit |

Ví dụ:

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

// Giờ 01:30 tại New York xuất hiện hai lần trong ngày kết thúc DST.
// Để chọn chính xác một lần, ví dụ này chọn offset -04:00.
ZonedDateTime chosen = ZonedDateTime.ofLocal(
    LocalDateTime.of(2025, 11, 2, 1, 30),
    ZoneId.of("America/New_York"),
    ZoneOffset.ofHours(-4));

PersistedEntry entry = new PersistedEntry(
    "Nguyễn Ánh",
    new BigDecimal("125.300"),
    LocalDate.of(2025, 11, 2),
    chosen.toInstant(),
    chosen.getZone(),
    chosen.getOffset());
~~~

Đoạn ví dụ minh họa một thời điểm đã được giải quyết rõ ràng. Trong thực tế, không nên gọi một overload tự chọn offset nếu nghiệp vụ cần phân biệt lần xuất hiện đầu và lần xuất hiện thứ hai của giờ trùng; hãy dùng offset đã được người dùng hoặc protocol xác định.

### Phân biệt các kiểu ngày giờ

- **LocalDate:** ngày lịch như 2026-12-09; không có giờ và không có timezone.
- **LocalTime:** giờ trên đồng hồ như 09:30; không xác định một thời điểm tuyệt đối.
- **LocalDateTime:** ngày và giờ địa phương; có thể mơ hồ hoặc không tồn tại khi DST chuyển đổi.
- **Instant:** một thời điểm duy nhất trên timeline UTC.
- **OffsetDateTime:** ngày giờ kèm offset cố định như +07:00.
- **ZonedDateTime:** ngày giờ gắn với ZoneId vùng như Asia/Ho_Chi_Minh, áp dụng bộ quy tắc timezone.

Không lưu LocalDateTime rồi giả định có thể khôi phục duy nhất một Instant. Nếu dữ liệu biểu diễn sự kiện đã xảy ra, lưu Instant. Nếu cần biết múi giờ vùng dùng để hiển thị hoặc tính lịch, lưu thêm ZoneId. Nếu cần lưu lại offset được chọn tại thời điểm giao dịch, lưu cả ZoneOffset.

## 2. Quy tắc Unicode và UTF-8

String trong Java là chuỗi UTF-16 code unit. Khi lưu vào file, cần quy định encoding rõ ràng; không dùng charset mặc định của JVM hoặc hệ điều hành. UTF-8 phù hợp cho format trao đổi vì biểu diễn được Unicode và không phụ thuộc Windows/Linux.

Các nguyên tắc:

1. Serialize bằng StandardCharsets.UTF_8.
2. Lưu độ dài theo số byte UTF-8, không phải String.length().
3. Đặt giới hạn byte và giới hạn ký tự/code point theo nghiệp vụ.
4. Khi decode, dùng CharsetDecoder với malformed/unmappable action là REPORT.
5. Không tự thay ký tự lỗi bằng dấu hỏi hoặc replacement character.
6. Chỉ chuẩn hóa Unicode khi domain yêu cầu; tên hiển thị thường nên giữ nguyên chuỗi người dùng nhập.

Ví dụ tên:

~~~text
Nguyễn Ánh
Đặng Thùy
München
東京
🌱 Café
~~~

Hai chuỗi Unicode có thể hiển thị giống nhau nhưng có biểu diễn code point khác nhau, ví dụ ký tự có dấu dạng precomposed và dạng combining mark. Nếu tên là display text, giữ nguyên byte/code point đã nhận. Nếu tên là khóa so sánh, định nghĩa normalization form (thường NFC) và quy tắc case folding riêng; không dùng quy tắc của filesystem làm quy tắc nghiệp vụ.

Một chuỗi Java có thể chứa surrogate không ghép cặp. CharsetEncoder ở chế độ REPORT sẽ từ chối chuỗi đó thay vì âm thầm thay thế. Đây là hành vi phù hợp cho dữ liệu bền vững cần round-trip chính xác.

## 3. Số thập phân chính xác với BigDecimal

Không lưu tiền hoặc đại lượng yêu cầu độ chính xác thập phân bằng float/double. Các kiểu floating point biểu diễn nhị phân; nhiều số thập phân như 0.1 không có biểu diễn nhị phân hữu hạn. Kết quả phép tính có thể xuất hiện sai số:

~~~java
System.out.println(0.1 + 0.2); // thường hiển thị 0.30000000000000004
~~~

Dùng BigDecimal tạo từ chuỗi:

~~~java
BigDecimal amount = new BigDecimal("1234567890.1200");
~~~

Không tạo BigDecimal từ double nếu cần giữ giá trị thập phân người dùng nhập:

~~~java
new BigDecimal(0.1);       // mang theo xấp xỉ nhị phân của double
new BigDecimal("0.1");     // chính xác theo chuỗi thập phân
~~~

BigDecimal gồm unscaled value và scale. Giá trị 12.30 và 12.300 có cùng giá trị số nhưng scale khác nhau; equals() xem cả scale, còn compareTo() so sánh giá trị số. Format phải quyết định scale là có ý nghĩa hay chỉ là cách trình bày.

Trong bài này, policy ví dụ là:

- Precision tối đa 38 chữ số.
- Scale từ 0 đến 12.
- Không làm tròn khi serialize hoặc deserialize.
- Dùng toPlainString() để tránh exponent notation.
- Giữ trailing zeros nếu chúng có ý nghĩa trong input, ví dụ 12.300.

Nếu lưu tiền theo currency, policy nên gắn với currency code và scale được định nghĩa cho loại tiền đó. Không áp dụng scale 2 cho mọi đại lượng khoa học hoặc mọi currency.

## 4. Ngày, thời điểm và múi giờ

Ngày nghiệp vụ nên lưu LocalDate dưới dạng số ngày tính từ epoch hoặc chuỗi ISO-8601. Thời điểm sự kiện nên lưu Instant bằng epoch second và nano adjustment. ZoneId được lưu bằng ID vùng, không chỉ lưu tên viết tắt như PST hoặc ICT vì viết tắt có thể mơ hồ.

Để giữ ngữ cảnh tại thời điểm ghi, lưu:

- epoch second của Instant.
- nano adjustment trong khoảng 0 đến 999.999.999.
- ZoneId như America/New_York hoặc Asia/Ho_Chi_Minh.
- offset đã áp dụng như -04:00 hoặc +07:00.

ZoneId chứa tên vùng; quy tắc DST được cập nhật theo timezone database. Nếu luật timezone thay đổi trong tương lai, cùng một Instant và ZoneId có thể được hiển thị thành local time khác theo bộ tzdb mới. Lưu originalOffset giúp giữ lại offset đã được dùng tại thời điểm giao dịch; với yêu cầu pháp lý/audit cao, có thể lưu thêm chuỗi local timestamp gốc và phiên bản tzdb.

Khi tạo record mới, hãy lấy Instant, ZoneId và offset từ cùng một ZonedDateTime như ví dụ trên để ba giá trị nhất quán tại thời điểm ghi. Khi đọc record lịch sử, không bắt buộc offset đã lưu phải khớp bộ quy tắc ZoneId của tzdb hiện tại; quy tắc vùng có thể đã thay đổi sau ngày giao dịch. Offset lưu lại là bằng chứng của lần ghi, còn ZoneId giữ danh tính vùng cho cách hiển thị/tính toán theo policy hiện tại.

Khi nhận LocalDateTime từ người dùng, phải giải quyết DST gap và overlap:

- **Gap:** giờ địa phương không tồn tại khi đồng hồ nhảy tới trước.
- **Overlap:** một giờ địa phương xuất hiện hai lần khi đồng hồ lùi lại.

Không để ứng dụng tự chọn một offset mặc định nếu nghiệp vụ cần quyết định rõ. Hãy yêu cầu offset/choice từ caller hoặc áp dụng policy được tài liệu hóa.

## 5. Định nghĩa binary record có version

Ta dùng một frame đơn giản:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Magic | 4 byte | Nhận diện format |
| Version | 1 byte | Phiên bản schema/wire format |
| Payload length | 4 byte | Số byte payload, big-endian |
| Payload | Tối đa 16 KiB | Các trường record |
| CRC32C | 4 byte | Kiểm tra lỗi ngẫu nhiên của header và payload |

Payload theo thứ tự:

1. Tên Unicode: length 4 byte + UTF-8 bytes.
2. BigDecimal: length 4 byte + chuỗi thập phân ASCII.
3. LocalDate: epoch day 8 byte.
4. Instant: epoch second 8 byte + nano 4 byte.
5. ZoneId: length 4 byte + UTF-8 bytes.
6. Original offset: total seconds 4 byte.

~~~text
+----------+---------+----------------+---------------------------+---------+
| Magic 4B | Ver 1B  | Length 4B      | Payload                   | CRC 4B  |
+----------+---------+----------------+---------------------------+---------+
                                                |
                 +------------------------------+----------------------+
                 | name | amount | epochDay | epochSecond | nano       |
                 | zoneId | offsetSeconds                              |
                 +------------------------------------------------------+
~~~

CRC32C phát hiện hỏng byte ngẫu nhiên, không chống được attacker sửa dữ liệu rồi tính lại CRC. Nếu cần xác thực chống giả mạo, dùng HMAC/chữ ký và quản lý key riêng. CRC phải bao phủ đúng bytes đã định nghĩa: toàn bộ magic, version, length và payload; không bao gồm chính CRC.

Giới hạn length là bắt buộc. Parser phải kiểm tra frame length và từng string length trước khi cấp phát. Không đọc một length không tin cậy rồi allocate ngay.

## 6. Java codec: encode và decode strict

Ví dụ sau dùng Java 17 trở lên (CRC32C, record và API hiện đại). Codec không phụ thuộc locale mặc định và từ chối dữ liệu malformed.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.zip.CRC32C;

record PersistedEntry(
    String name,
    BigDecimal amount,
    LocalDate businessDate,
    Instant occurredAt,
    ZoneId zoneId,
    ZoneOffset originalOffset
) {
    PersistedEntry {
        Objects.requireNonNull(name);
        Objects.requireNonNull(amount);
        Objects.requireNonNull(businessDate);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(zoneId);
        Objects.requireNonNull(originalOffset);
        RecordCodec.validateAmount(amount);
    }
}

final class RecordCodec {
    static final int MAGIC = 0x46505231; // FPR1
    static final int VERSION = 1;
    static final int MAX_FRAME_BYTES = 16 * 1024;
    static final int MAX_NAME_BYTES = 4096;
    static final int MAX_AMOUNT_BYTES = 64;
    static final int MAX_ZONE_BYTES = 128;
    static final int HEADER_BYTES = 9;
    static final int CRC_BYTES = 4;

    private RecordCodec() {}

    static void validateAmount(BigDecimal amount) {
        if (amount.precision() > 38
                || amount.scale() < 0
                || amount.scale() > 12) {
            throw new IllegalArgumentException(
                "Amount phải có precision <= 38 và scale từ 0 đến 12");
        }
    }

    static byte[] encode(PersistedEntry entry) throws IOException {
        ByteArrayOutputStream payloadBuffer = new ByteArrayOutputStream();
        try (DataOutputStream payload = new DataOutputStream(payloadBuffer)) {
            writeUtf8(payload, entry.name(), MAX_NAME_BYTES);

            validateAmount(entry.amount());
            writeUtf8(
                payload, entry.amount().toPlainString(), MAX_AMOUNT_BYTES);

            payload.writeLong(entry.businessDate().toEpochDay());
            payload.writeLong(entry.occurredAt().getEpochSecond());
            payload.writeInt(entry.occurredAt().getNano());
            writeUtf8(payload, entry.zoneId().getId(), MAX_ZONE_BYTES);
            payload.writeInt(entry.originalOffset().getTotalSeconds());
        }

        byte[] payload = payloadBuffer.toByteArray();
        int frameLength = Math.addExact(
            Math.addExact(HEADER_BYTES, payload.length), CRC_BYTES);
        if (frameLength > MAX_FRAME_BYTES) {
            throw new IOException("Frame vượt giới hạn");
        }

        ByteArrayOutputStream frameBuffer = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(frameBuffer)) {
            frame.writeInt(MAGIC);
            frame.writeByte(VERSION);
            frame.writeInt(payload.length);
            frame.write(payload);
        }

        byte[] covered = frameBuffer.toByteArray();
        CRC32C crc = new CRC32C();
        crc.update(covered, 0, covered.length);

        ByteArrayOutputStream result = new ByteArrayOutputStream();
        result.write(covered);
        try (DataOutputStream out = new DataOutputStream(result)) {
            out.writeInt((int) crc.getValue());
        }
        return result.toByteArray();
    }

    static PersistedEntry decode(byte[] frameBytes) throws IOException {
        if (frameBytes == null
                || frameBytes.length < HEADER_BYTES + CRC_BYTES
                || frameBytes.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame length không hợp lệ");
        }

        try (DataInputStream frame = new DataInputStream(
                new ByteArrayInputStream(frameBytes))) {
            int magic = frame.readInt();
            int version = frame.readUnsignedByte();
            int payloadLength = frame.readInt();

            if (magic != MAGIC) {
                throw new IOException("Magic không hợp lệ");
            }
            if (version != VERSION) {
                throw new IOException("Version không được hỗ trợ");
            }
            if (payloadLength < 0
                    || payloadLength > MAX_FRAME_BYTES - HEADER_BYTES - CRC_BYTES) {
                throw new IOException("Payload length vượt giới hạn");
            }

            int expectedFrameLength = Math.addExact(
                Math.addExact(HEADER_BYTES, payloadLength), CRC_BYTES);
            if (expectedFrameLength != frameBytes.length) {
                throw new IOException("Frame bị cắt cụt hoặc có byte thừa");
            }

            byte[] payloadBytes = frame.readNBytes(payloadLength);
            if (payloadBytes.length != payloadLength) {
                throw new IOException("Payload bị cắt cụt");
            }
            int storedCrc = frame.readInt();

            CRC32C crc = new CRC32C();
            crc.update(frameBytes, 0, frameBytes.length - CRC_BYTES);
            if ((int) crc.getValue() != storedCrc) {
                throw new IOException("CRC32C không khớp");
            }

            try (DataInputStream payload = new DataInputStream(
                    new ByteArrayInputStream(payloadBytes))) {
                String name = readUtf8(payload, MAX_NAME_BYTES);
                String amountText = readUtf8(payload, MAX_AMOUNT_BYTES);
                BigDecimal amount;
                try {
                    if (!amountText.matches("-?(0|[1-9][0-9]*)(\\.[0-9]+)?")) {
                        throw new IllegalArgumentException(
                            "Decimal phải dùng dấu chấm và không dùng exponent");
                    }
                    amount = new BigDecimal(amountText);
                    validateAmount(amount);
                } catch (IllegalArgumentException invalid) {
                    throw new IOException("Amount không hợp lệ", invalid);
                }

                LocalDate businessDate;
                try {
                    businessDate = LocalDate.ofEpochDay(payload.readLong());
                } catch (RuntimeException invalid) {
                    throw new IOException("LocalDate không hợp lệ", invalid);
                }
                long epochSecond = payload.readLong();
                int nano = payload.readInt();
                Instant occurredAt;
                if (nano < 0 || nano > 999_999_999) {
                    throw new IOException("Nano adjustment không hợp lệ");
                }
                try {
                    occurredAt = Instant.ofEpochSecond(epochSecond, nano);
                } catch (RuntimeException invalid) {
                    throw new IOException("Instant không hợp lệ", invalid);
                }

                ZoneId zoneId;
                try {
                    zoneId = ZoneId.of(readUtf8(payload, MAX_ZONE_BYTES));
                } catch (RuntimeException invalid) {
                    throw new IOException("ZoneId không hợp lệ", invalid);
                }

                ZoneOffset offset;
                try {
                    offset = ZoneOffset.ofTotalSeconds(payload.readInt());
                } catch (RuntimeException invalid) {
                    throw new IOException("ZoneOffset không hợp lệ", invalid);
                }

                if (payload.available() != 0) {
                    throw new IOException("Payload có byte thừa");
                }
                return new PersistedEntry(
                    name, amount, businessDate, occurredAt, zoneId, offset);
            }
        } catch (ArithmeticException invalidLength) {
            throw new IOException("Length overflow", invalidLength);
        }
    }

    private static void writeUtf8(
            DataOutputStream out, String value, int maxBytes)
            throws IOException {
        CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        ByteBuffer encoded;
        try {
            encoded = encoder.encode(CharBuffer.wrap(value));
        } catch (CharacterCodingException malformed) {
            throw new IOException("String chứa UTF-16 malformed", malformed);
        }

        if (encoded.remaining() > maxBytes) {
            throw new IOException("String vượt giới hạn UTF-8 bytes");
        }
        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static String readUtf8(
            DataInputStream in, int maxBytes) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > maxBytes) {
            throw new IOException("UTF-8 length không hợp lệ");
        }
        byte[] bytes = in.readNBytes(length);
        if (bytes.length != length) {
            throw new IOException("UTF-8 field bị cắt cụt");
        }

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        try {
            return decoder.decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException malformed) {
            throw new IOException("UTF-8 không hợp lệ", malformed);
        }
    }
}
~~~

Codec trên có giới hạn tổng frame và từng trường. CRC được kiểm tra trước khi parse payload thành object. String length được kiểm tra trước khi đọc bytes; decoder strict từ chối UTF-8 malformed. Amount được lưu dưới dạng chuỗi thập phân ASCII, tránh chuyển qua double và giữ scale không âm trong policy ví dụ.

Trong code sản phẩm, nên tách exception thành các mã như BAD_MAGIC, UNSUPPORTED_VERSION, FRAME_TOO_LARGE, TRUNCATED_FIELD, INVALID_UTF8, INVALID_DECIMAL và CHECKSUM_MISMATCH để log và recovery có thể phân loại chính xác.

## 7. Ghi file bất biến an toàn

Không ghi đè trực tiếp file đang được reader sử dụng. Một cách đơn giản là tạo file record mới với ID duy nhất, ghi vào temp trong cùng thư mục, force nội dung, rồi atomic move sang tên đích chưa tồn tại.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

final class RecordFiles {
    private RecordFiles() {}

    static Path writeNew(
            Path recordsDirectory,
            byte[] frame) throws IOException {
        Files.createDirectories(recordsDirectory);
        Path parent = recordsDirectory.toRealPath();
        String fileName = "record-" + UUID.randomUUID() + ".bin";
        Path target = parent.resolve(fileName);
        Path temp = Files.createTempFile(parent, ".record-", ".tmp");
        boolean moved = false;
        try {
            try (FileChannel channel = FileChannel.open(
                    temp, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(frame);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
            moved = true;
            return target;
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                "Filesystem không hỗ trợ atomic move", unsupported);
        } finally {
            if (!moved) {
                Files.deleteIfExists(temp);
            }
        }
    }

    static byte[] readBounded(Path file) throws IOException {
        try (var input = Files.newInputStream(file)) {
            byte[] bytes = input.readNBytes(RecordCodec.MAX_FRAME_BYTES + 1);
            if (bytes.length > RecordCodec.MAX_FRAME_BYTES) {
                throw new IOException("Record file vượt giới hạn");
            }
            return bytes;
        }
    }
}
~~~

Ví dụ dùng tên file UUID và giả định thư mục chỉ do service tin cậy quản lý. FileChannel.force(true) yêu cầu force nội dung và metadata file theo provider; nó không tự đồng bộ directory entry sau move. Nếu durability contract cần bảo đảm rename qua power loss, cần directory sync adapter đã kiểm chứng trên filesystem triển khai. Java NIO không cung cấp một giải pháp directory fsync portable cho mọi OS/provider.

Nếu cần cập nhật một record logic đã tồn tại, dùng versioned immutable file và manifest/pointer publish theo transaction protocol. Không thay file đang mở bằng cách dựa vào hành vi xóa/rename khác nhau giữa Windows và Linux.

## 8. Đọc và xác minh record

Đọc record cần giới hạn bytes trước khi decode. Ví dụ readBounded ở trên chỉ đọc tối đa MAX_FRAME_BYTES + 1 byte; byte thứ 17 KiB chứng minh file vượt giới hạn và bị từ chối. Sau đó gọi:

~~~java
byte[] bytes = RecordFiles.readBounded(path);
PersistedEntry entry = RecordCodec.decode(bytes);
~~~

Nếu record file được manifest tham chiếu, kiểm tra thêm digest của toàn file theo manifest trước khi trả dữ liệu cho nghiệp vụ. CRC32C phát hiện corruption ngẫu nhiên bên trong frame; manifest digest giúp xác minh file đúng với generation đã commit. Nếu cần chống giả mạo có chủ đích, dùng HMAC hoặc chữ ký.

Không tự sửa byte lỗi, thay ký tự UTF-8 malformed bằng ký tự thay thế, hoặc parse decimal lỗi thành zero. Những hành vi này làm dữ liệu sai trở thành dữ liệu có vẻ hợp lệ.

## 9. Kiểm thử round-trip

Test phải kiểm tra không chỉ giá trị hiển thị mà cả những thuộc tính có thể bị mất trong serialization:

- Unicode có dấu, CJK và supplementary character.
- Chuỗi rỗng nếu schema cho phép.
- BigDecimal có trailing zeros.
- Precision/scale ở giới hạn và vượt giới hạn.
- LocalDate tại ngày nhuận và mốc epoch.
- Instant có nano adjustment.
- ZoneId vùng hợp lệ và zone không hợp lệ.
- Offset hợp lệ và offset ngoài miền.
- Frame bị cắt cụt, length quá lớn và CRC sai.
- UTF-8 malformed và UTF-16 surrogate không hợp lệ.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.zip.CRC32C;
import org.junit.jupiter.api.Test;

class RecordCodecTest {
    @Test
    void roundTripsUnicodeDecimalAndDateTimeExactly() throws Exception {
        PersistedEntry original = new PersistedEntry(
            "Nguyễn Ánh 🌱 東京",
            new BigDecimal("1234567890.1200"),
            LocalDate.of(2024, 2, 29),
            Instant.parse("2025-11-02T05:30:00.123456789Z"),
            ZoneId.of("America/New_York"),
            ZoneOffset.ofHours(-4));

        byte[] encoded = RecordCodec.encode(original);
        PersistedEntry decoded = RecordCodec.decode(encoded);

        assertEquals(original.name(), decoded.name());
        assertEquals(0, original.amount().compareTo(decoded.amount()));
        assertEquals(original.amount().scale(), decoded.amount().scale());
        assertEquals(original.amount(), decoded.amount());
        assertEquals(original.businessDate(), decoded.businessDate());
        assertEquals(original.occurredAt(), decoded.occurredAt());
        assertEquals(original.zoneId(), decoded.zoneId());
        assertEquals(original.originalOffset(), decoded.originalOffset());
    }

    @Test
    void preservesTrailingZerosInDecimal() throws Exception {
        BigDecimal amount = new BigDecimal("12.300");
        PersistedEntry original = sample(amount);
        PersistedEntry decoded = RecordCodec.decode(
            RecordCodec.encode(original));

        assertEquals("12.300", decoded.amount().toPlainString());
        assertEquals(3, decoded.amount().scale());
    }

    @Test
    void rejectsExcessiveDecimalScale() {
        assertThrows(IllegalArgumentException.class,
            () -> sample(new BigDecimal("1.1234567890123")));
    }

    @Test
    void rejectsCorruptedFrame() throws Exception {
        byte[] encoded = RecordCodec.encode(sample(new BigDecimal("1.25")));
        encoded[encoded.length - 1] ^= 0x01;
        assertThrows(IOException.class, () -> RecordCodec.decode(encoded));
    }

    @Test
    void rejectsOversizedPayloadLengthBeforeParsingPayload() throws Exception {
        byte[] encoded = RecordCodec.encode(sample(new BigDecimal("1.25")));
        ByteBuffer.wrap(encoded).putInt(5, RecordCodec.MAX_FRAME_BYTES);
        assertThrows(IOException.class, () -> RecordCodec.decode(encoded));
    }

    @Test
    void rejectsUnpairedUtf16Surrogate() {
        String malformed = String.valueOf((char) 0xD800);
        PersistedEntry entry = new PersistedEntry(
            malformed,
            new BigDecimal("1.00"),
            LocalDate.of(2026, 12, 9),
            Instant.parse("2026-12-09T02:30:00Z"),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            ZoneOffset.ofHours(7));
        assertThrows(IOException.class, () -> RecordCodec.encode(entry));
    }

    @Test
    void rejectsMalformedUtf8EvenWhenFrameChecksumIsValid() throws Exception {
        ByteArrayOutputStream payloadBytes = new ByteArrayOutputStream();
        try (DataOutputStream payload = new DataOutputStream(payloadBytes)) {
            payload.writeInt(2);
            payload.write(new byte[] {(byte) 0xC3, 0x28});
            writeUtf8Fixture(payload, "1.00");
            payload.writeLong(LocalDate.of(2026, 12, 9).toEpochDay());
            payload.writeLong(Instant.parse("2026-12-09T02:30:00Z")
                .getEpochSecond());
            payload.writeInt(0);
            writeUtf8Fixture(payload, "Asia/Ho_Chi_Minh");
            payload.writeInt(7 * 3600);
        }

        ByteArrayOutputStream coveredBytes = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(coveredBytes)) {
            frame.writeInt(RecordCodec.MAGIC);
            frame.writeByte(RecordCodec.VERSION);
            frame.writeInt(payloadBytes.size());
            frame.write(payloadBytes.toByteArray());
        }
        byte[] covered = coveredBytes.toByteArray();
        CRC32C crc = new CRC32C();
        crc.update(covered, 0, covered.length);
        ByteArrayOutputStream complete = new ByteArrayOutputStream();
        complete.write(covered);
        try (DataOutputStream trailer = new DataOutputStream(complete)) {
            trailer.writeInt((int) crc.getValue());
        }

        assertThrows(IOException.class,
            () -> RecordCodec.decode(complete.toByteArray()));
    }

    private static void writeUtf8Fixture(
            DataOutputStream out, String value) throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static PersistedEntry sample(BigDecimal amount) {
        return new PersistedEntry(
            "Café",
            amount,
            LocalDate.of(2026, 12, 9),
            Instant.parse("2026-12-09T02:30:00Z"),
            ZoneId.of("Asia/Ho_Chi_Minh"),
            ZoneOffset.ofHours(7));
    }
}
~~~

### Kiểm thử ghi và đọc file thật

Unit test codec chứng minh encode/decode; integration test dưới đây kiểm tra thêm đường đi qua filesystem tạm:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.nio.file.Path;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RecordFilesIntegrationTest {
    @TempDir
    Path temp;

    @Test
    void writesAndReadsUnicodeDecimalAndDateTime() throws Exception {
        PersistedEntry expected = new PersistedEntry(
            "Đặng Thùy 🌱",
            new BigDecimal("987654321.4500"),
            LocalDate.of(2024, 2, 29),
            Instant.parse("2025-11-02T06:30:00.987654321Z"),
            ZoneId.of("America/New_York"),
            ZoneOffset.ofHours(-5));

        byte[] frame = RecordCodec.encode(expected);
        Path file = RecordFiles.writeNew(temp, frame);
        PersistedEntry actual = RecordCodec.decode(
            RecordFiles.readBounded(file));

        assertEquals(expected.name(), actual.name());
        assertEquals(expected.amount(), actual.amount());
        assertEquals(expected.amount().scale(), actual.amount().scale());
        assertEquals(expected.businessDate(), actual.businessDate());
        assertEquals(expected.occurredAt(), actual.occurredAt());
        assertEquals(expected.zoneId(), actual.zoneId());
        assertEquals(expected.originalOffset(), actual.originalOffset());
    }
}
~~~

Test này chạy trên filesystem tạm của runner. Nó kiểm tra write/read API và format; không tự chứng minh directory entry đã bền vững qua mất điện. Kiểm thử power-loss durability cần fault injection hoặc môi trường storage thực có khả năng mô phỏng crash.

## 10. Kiểm thử DST overlap và gap

Tại một số vùng, giờ địa phương lặp lại hoặc bị bỏ qua khi DST đổi. Hai sự kiện có thể cùng hiển thị 01:30 nhưng là hai Instant khác nhau:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.zone.ZoneRules;
import java.util.List;
import org.junit.jupiter.api.Test;

class DstTimeTest {
    @Test
    void distinguishesRepeatedLocalTimeDuringOverlap() {
        ZoneId newYork = ZoneId.of("America/New_York");
        LocalDateTime repeated = LocalDateTime.of(2025, 11, 2, 1, 30);
        ZoneRules rules = newYork.getRules();
        List<ZoneOffset> validOffsets = rules.getValidOffsets(repeated);
        assertEquals(2, validOffsets.size());

        ZonedDateTime first = ZonedDateTime.ofLocal(
            repeated, newYork, ZoneOffset.ofHours(-4));
        ZonedDateTime second = ZonedDateTime.ofLocal(
            repeated, newYork, ZoneOffset.ofHours(-5));

        assertNotEquals(first.toInstant(), second.toInstant());
        assertEquals(repeated, first.toLocalDateTime());
        assertEquals(repeated, second.toLocalDateTime());
        assertEquals(Instant.parse("2025-11-02T05:30:00Z"), first.toInstant());
        assertEquals(Instant.parse("2025-11-02T06:30:00Z"), second.toInstant());
    }

    @Test
    void detectsLocalTimeInsideDstGap() {
        LocalDateTime missing = LocalDateTime.of(2025, 3, 9, 2, 30);
        ZoneRules rules = ZoneId.of("America/New_York").getRules();
        assertTrue(rules.getValidOffsets(missing).isEmpty());
    }
}
~~~

Khi serialize, lưu Instant, ZoneId và offset tương ứng cho từng sự kiện. Nếu chỉ lưu chuỗi 2025-11-02 01:30, không thể biết đó là lần đầu hay lần thứ hai.

Policy nghiệp vụ có thể từ chối giờ không tồn tại, dịch sang thời điểm hợp lệ kế tiếp hoặc yêu cầu người dùng chọn. Hãy ghi policy đó vào API và test; không để hành vi mặc định của thư viện trở thành quy tắc nghiệp vụ ngầm.

## 11. Kiểm thử malformed Unicode và dữ liệu không hợp lệ

Ngoài round-trip hợp lệ, cần test dữ liệu xấu:

| Trường hợp | Kết quả |
|---|---|
| UTF-8 sequence bị cắt cụt | Decode lỗi |
| UTF-8 continuation byte sai | Decode lỗi |
| Java String chứa unpaired surrogate | Encode lỗi |
| String UTF-8 vượt byte limit | Encode lỗi trước khi ghi |
| Decimal chứa dấu phẩy locale | Reject nếu format yêu cầu dấu chấm |
| Decimal có exponent ngoài policy | Reject hoặc xử lý theo schema rõ |
| Decimal precision/scale vượt giới hạn | Reject |
| Epoch day ngoài miền LocalDate | Decode lỗi |
| Nano adjustment ngoài 0..999999999 | Decode lỗi |
| ZoneId không được nhận diện | Decode lỗi hoặc migration có policy |
| Offset ngoài miền cho phép | Decode lỗi |
| CRC mismatch | Không trả record cho caller |
| Byte thừa sau payload | Decode lỗi |

Không dùng NumberFormat theo locale máy để parse decimal bền vững. Format đã chọn dùng BigDecimal(String), nên dấu thập phân luôn là dấu chấm và không có dấu phân tách hàng nghìn.

## 12. Versioning và thay đổi schema

Khi thêm field mới, không tự ý đổi thứ tự hoặc ý nghĩa field của version cũ. Tăng version và viết decoder riêng:

~~~java
switch (version) {
    case 1 -> decodeV1(payload);
    case 2 -> decodeV2(payload);
    default -> throw new IOException("Unsupported record version");
}
~~~

Migration nên đọc version cũ, kiểm tra đầy đủ, chuyển sang object domain, encode version mới vào file staging, force, verify và publish generation mới. Giữ backup hoặc generation cũ theo retention cho đến khi migration được xác minh.

Nếu thay đổi policy decimal (ví dụ từ scale tối đa 12 sang scale 2), đó là thay đổi schema/nghiệp vụ, không chỉ là thay đổi parser. Phải xác định có làm tròn hay từ chối record cũ; không tự làm tròn dữ liệu khi đọc.

## 13. Quy trình thực hành hoàn chỉnh

1. **Tạo record:** nhận tên Unicode, decimal string, ngày nghiệp vụ, Instant, ZoneId và offset.
2. **Validate domain:** kiểm tra null, giới hạn tên, precision/scale và timezone policy.
3. **Encode:** dùng UTF-8 strict, BigDecimal.toPlainString, epoch day, epoch second/nano, ZoneId và offset.
4. **Frame:** ghi magic, version, payload length, payload và CRC32C.
5. **Write staging:** tạo temp trong cùng thư mục, ghi hết bytes và force file.
6. **Publish:** atomic move sang tên bất biến duy nhất; fail nếu provider không hỗ trợ yêu cầu.
7. **Read bounded:** giới hạn tổng bytes trước khi decode.
8. **Verify:** kiểm tra manifest digest nếu có, frame length, magic/version, CRC và từng field.
9. **Round-trip:** so sánh Unicode, BigDecimal cả value/scale, ngày và thời điểm.
10. **Recover:** nếu file bị cắt hoặc CRC sai, phân loại corruption; không sửa âm thầm.

## 14. Các lỗi thiết kế thường gặp

- Dùng charset mặc định, khiến file phụ thuộc môi trường.
- Dùng String.length làm UTF-8 byte length.
- Decode với replacement character rồi coi dữ liệu là hợp lệ.
- Dùng double cho tiền hoặc tạo BigDecimal từ double.
- Không định nghĩa scale, precision và rounding policy.
- Lưu ngày giờ địa phương mà không có ZoneId/offset.
- Chỉ lưu timezone abbreviation.
- Dùng timestamp hiện tại của file làm ngày nghiệp vụ.
- Allocate theo length từ file trước khi kiểm tra giới hạn.
- Chỉ dùng CRC nhưng tuyên bố chống giả mạo.
- Ghi đè file đang được reader mở.
- Ghi temp ở filesystem khác rồi move và giả định atomic.
- Chỉ force file nhưng tuyên bố directory entry chắc chắn bền vững.
- Tăng version nhưng không giữ decoder cho version cũ.

## 15. Checklist nghiệm thu

- [ ] Encoding UTF-8 được chỉ định rõ.
- [ ] UTF-8 malformed và UTF-16 malformed bị từ chối.
- [ ] String length được tính theo byte và có hard limit.
- [ ] Unicode display text được giữ nguyên theo policy.
- [ ] BigDecimal được tạo từ chuỗi, không qua double.
- [ ] Precision, scale và rounding policy được định nghĩa.
- [ ] Trailing zeros được giữ nếu scale có ý nghĩa.
- [ ] LocalDate được tách khỏi thời điểm.
- [ ] Instant được lưu cho sự kiện đã xảy ra.
- [ ] ZoneId và original offset được lưu khi cần ngữ cảnh địa phương.
- [ ] DST gap/overlap có policy và test.
- [ ] Frame có magic, version, length và checksum.
- [ ] Length được kiểm tra trước allocation.
- [ ] File được ghi staging, force và publish theo capability đã kiểm chứng.
- [ ] Read path có giới hạn kích thước và strict validation.
- [ ] Round-trip test bao phủ Unicode, decimal, date/time.
- [ ] Test corruption không trả dữ liệu lỗi cho caller.

## Kết luận

Lưu dữ liệu Unicode, số thập phân và ngày giờ an toàn đòi hỏi format phải quy định encoding, độ chính xác và ý nghĩa thời gian một cách tường minh. Dùng UTF-8 strict với byte length có giới hạn; dùng BigDecimal từ chuỗi và xác định precision/scale; dùng LocalDate cho ngày nghiệp vụ, Instant cho thời điểm, ZoneId và offset để giữ ngữ cảnh timezone. Bao các trường trong frame có version, length và CRC32C; ghi file staging, force, publish bằng atomic move theo capability của filesystem; rồi đọc lại và xác minh trước khi đưa dữ liệu cho nghiệp vụ. Bộ test phải chứng minh round-trip chính xác và từ chối dữ liệu malformed thay vì âm thầm biến đổi nó.
