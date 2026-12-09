# Kiểm thử tuần tự hóa hai chiều và bất biến nghiệp vụ

Một hệ thống lưu trữ bằng tệp phải chứng minh được hai điều: dữ liệu được mã hóa rồi giải mã vẫn giữ đúng ý nghĩa, và trạng thái được đọc lại từ đĩa vẫn thỏa các quy tắc nghiệp vụ. Chỉ kiểm tra rằng file tồn tại hoặc số byte sau khi ghi không đổi là chưa đủ. Một file có thể hợp lệ về cú pháp nhưng chứa số dư âm, trạng thái không hợp lệ, tham chiếu bị thiếu hoặc các record mâu thuẫn với nhau.

**Kiểm thử tuần tự hóa hai chiều** xác minh đường đi từ object sang bytes và từ bytes trở lại object. **Kiểm thử bất biến nghiệp vụ** xác minh dữ liệu sau khi parse, persist, restart hoặc recovery vẫn thỏa các điều kiện mà ứng dụng yêu cầu.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, người học thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Vì vậy, các kiểm thử cần đi qua cả codec, file I/O và quy trình phục hồi. Bài này trình bày cách xác định round-trip contract, chọn equality phù hợp, xây dựng fixture, kiểm tra dữ liệu lỗi, kiểm tra tương thích format và bảo vệ các bất biến giữa nhiều record.

## 1. Vì sao cần kiểm thử hai chiều?

Một record thường đi qua chuỗi:

~~~text
Object trong bộ nhớ
       |
       v
  Encoder / Serializer
       |
       v
Bytes theo file format
       |
       v
  File / Segment / Journal
       |
       v
  Decoder / Deserializer
       |
       v
Object sau khi đọc
       |
       v
Business validation
~~~

Mỗi bước có thể làm sai dữ liệu theo cách khác nhau:

- Encoder ghi nhầm field hoặc sai thứ tự.
- Decoder đọc sai offset hoặc sai kiểu dữ liệu.
- Charset mặc định làm thay đổi byte khi chạy trên máy khác.
- Số thập phân bị làm tròn hoặc đổi scale.
- Timestamp mất độ chính xác hoặc bị diễn giải theo timezone khác.
- Enum được lưu bằng ordinal và bị đổi nghĩa khi thứ tự enum thay đổi.
- Length trong header sai khiến decoder cấp phát quá nhiều bộ nhớ.
- File bị truncate hoặc bit bị đảo nhưng parser vẫn tạo object.
- Dữ liệu parse được nhưng vi phạm quy tắc nghiệp vụ.
- Record hợp lệ riêng lẻ nhưng mâu thuẫn với record khác.

Một kiểm thử chỉ gọi serialize rồi deserialize trên cùng một object có thể bỏ sót lỗi ở lớp ghi file, atomic replace, checksum, journal và recovery. Cần kiểm thử theo từng lớp và có ít nhất một số test end-to-end đi qua file thật.

## 2. Định nghĩa round-trip contract

Với hàm encode và decode:

- encode: Object → byte[]
- decode: byte[] → Object

Phép kiểm tra cơ bản là:

\[
decode(encode(x)) \equiv x
\]

Ký hiệu tương đương ở đây là **tương đương theo contract**, không nhất thiết là hai object có cùng identity hoặc bytes luôn giống nhau.

Ví dụ:
- ID, owner, trạng thái và version phải giữ nguyên.
- BigDecimal có thể cần giữ nguyên scale nếu scale là một phần của format.
- Nếu nghiệp vụ chỉ quan tâm giá trị số, 12.0 và 12.00 có thể được coi là tương đương.
- Map có thể không cần giữ thứ tự nếu format không cam kết thứ tự.
- Timestamp có thể chỉ chính xác tới millisecond nếu format được định nghĩa như vậy; nếu nghiệp vụ cần nanosecond thì không được tự cắt độ chính xác.

Round-trip contract cần viết rõ field nào phải giữ nguyên tuyệt đối, field nào được canonicalize và field nào được tính lại từ dữ liệu khác.

### 2.1. Hai chiều cần kiểm tra

**Object → bytes → object**

~~~text
x -> encode(x) -> bytes -> decode(bytes) -> x'
assert equivalent(x, x')
~~~

Kiểm tra này phát hiện field bị mất, đổi kiểu, đổi charset, sai scale hoặc sai thời gian.

**Bytes → object → bytes**

~~~text
bytes -> decode(bytes) -> x -> encode(x) -> bytes'
assert canonical(bytes) == bytes'
~~~

Phép kiểm tra này hữu ích khi format có biểu diễn canonical. Nếu format cho phép nhiều cách biểu diễn cùng ý nghĩa, so sánh bytes trực tiếp có thể quá nghiêm ngặt; khi đó so sánh object sau canonicalization hoặc so sánh các field đã chuẩn hóa.

### 2.2. Round-trip không chứng minh business correctness

Nếu encoder và decoder cùng mắc một lỗi, hai bên có thể triệt tiêu lỗi cho nhau. Ví dụ cả hai cùng ghi và đọc nhầm trường amount thành trường fee. Round-trip vẫn pass vì dữ liệu quay lại giống object ban đầu ở vị trí sai, nhưng format không tương thích với consumer khác hoặc phiên bản cũ.

Do đó, cần thêm:
- Golden fixture với bytes đã được xác định độc lập.
- Test đọc file được tạo bởi phiên bản trước.
- Test đọc file do implementation khác tạo nếu có.
- Test business invariants sau khi decode.
- Test migration và recovery trên file đã lưu thật.

## 3. Phân biệt byte equality, object equality và semantic equality

Ba dạng equality thường bị nhầm:

| Dạng | So sánh | Phù hợp khi |
|---|---|---|
| Byte equality | Hai dãy byte giống hệt | Format canonical, checksum, golden file |
| Object equality | equals/hashCode hoặc từng field giống nhau | DTO có equality contract rõ |
| Semantic equality | Ý nghĩa nghiệp vụ tương đương | Có normalization, field dẫn xuất hoặc precision policy |

Ví dụ BigDecimal:

~~~java
new BigDecimal("12.0").equals(new BigDecimal("12.00")) // false
new BigDecimal("12.0").compareTo(new BigDecimal("12.00")) == 0 // true
~~~

Nếu format cam kết giữ scale, dùng equals. Nếu nghiệp vụ chỉ quan tâm giá trị tiền sau khi chuẩn hóa theo currency scale, hãy canonicalize trước khi so sánh và xác minh currency.

Không dùng một hàm deepEquals chung cho mọi loại record nếu có field cần quy tắc so sánh riêng.

## 4. Thiết kế format có thể kiểm thử

Một format file nên xác định rõ:

- Magic number để nhận diện loại file.
- Format version.
- Record type hoặc schema identifier.
- Length của frame hoặc payload.
- Quy tắc byte order.
- Charset.
- Cách biểu diễn null và optional field.
- Cách biểu diễn số, thời gian và enum.
- Checksum hoặc integrity field.
- Giới hạn length, số phần tử và kích thước record.
- Cách xử lý field không biết và version không hỗ trợ.

Ví dụ cấu trúc frame:

~~~text
+------------+---------+-------------+----------------+----------+
| Magic (4B) | Version | Payload Len | Payload        | CRC32C   |
+------------+---------+-------------+----------------+----------+
| 4 bytes    | 2 bytes | 4 bytes     | N bytes        | 4 bytes  |
+------------+---------+-------------+----------------+----------+
~~~

Decoder cần kiểm tra header và giới hạn length trước khi cấp phát buffer. Không tin length lấy từ file vì file có thể bị hỏng hoặc bị chỉnh sửa.

Checksum giúp phát hiện corruption ngẫu nhiên. Nếu cần chống sửa có chủ ý, cần MAC hoặc chữ ký với khóa được bảo vệ; checksum không phải cơ chế xác thực nguồn dữ liệu.

## 5. Chọn cách biểu diễn field ổn định

### 5.1. Chuỗi và charset

Luôn chỉ định charset, thường là UTF-8:

~~~java
byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
String decoded = new String(encoded, StandardCharsets.UTF_8);
~~~

Khi đọc dữ liệu không tin cậy, nên dùng CharsetDecoder với malformed-input action là REPORT để từ chối byte UTF-8 không hợp lệ thay vì âm thầm thay bằng ký tự thay thế.

Không dùng charset mặc định của máy. Cùng một file phải được giải mã giống nhau trên môi trường có locale hoặc default charset khác.

DataOutputStream.writeUTF sử dụng Modified UTF-8 và giới hạn độ dài encoded ở mức 65.535 byte. Nếu file format cần UTF-8 tiêu chuẩn, string dài hoặc trao đổi với hệ thống khác, hãy ghi length rõ ràng và bytes UTF-8 thay vì dựa vào writeUTF.

Java native serialization với ObjectOutputStream/ObjectInputStream thường không phải lựa chọn tốt cho file format bền vững lâu dài: biểu diễn gắn với class, serialVersionUID và cấu trúc object; thay đổi class có thể gây lỗi tương thích khó kiểm soát. Deserialization dữ liệu không tin cậy còn có rủi ro gadget chain. Nếu buộc phải đọc native serialization cũ, dùng ObjectInputFilter với allowlist giới hạn class và giới hạn depth/reference/array; không mở rộng luồng đó cho dữ liệu tùy ý. Với format mới, ưu tiên schema tường minh, version hóa và kiểm tra length.

### 5.2. Số nguyên và số thập phân

- Chốt byte order, ví dụ big-endian.
- Kiểm tra overflow khi đổi kiểu.
- Không dùng float/double cho tiền nếu cần số học thập phân chính xác.
- Với BigDecimal, định nghĩa rõ scale có được giữ hay chuẩn hóa.
- Giới hạn precision và scale theo miền nghiệp vụ.

Có thể lưu tiền dưới dạng số nguyên minor units nếu currency có quy tắc scale cố định. Nếu dùng BigDecimal, lưu unscaled value và scale hoặc một biểu diễn thập phân canonical.

### 5.3. Thời gian

Dùng Instant khi cần một thời điểm tuyệt đối. Lưu epoch seconds và nano adjustment hoặc một biểu diễn chuẩn có độ chính xác được định nghĩa.

Nếu lưu LocalDateTime, phải có timezone/zone policy ở lớp nghiệp vụ vì LocalDateTime tự nó không xác định một thời điểm tuyệt đối.

Test các trường hợp:
- Trước và sau nửa đêm UTC.
- Offset dương và âm.
- Chuyển DST.
- Nanosecond hoặc millisecond boundary.
- Giá trị trước/sau epoch nếu format cho phép.

### 5.4. Enum và trạng thái

Không lưu ordinal của enum làm định danh bền vững:

~~~java
enum State {
    ACTIVE, FROZEN, CLOSED
}
~~~

Nếu thêm enum ở giữa, ordinal của các giá trị sau có thể thay đổi. Hãy lưu stable code như active, frozen, closed hoặc một số code đã được dành riêng và không tái sử dụng.

Decoder phải có policy rõ khi gặp code không biết: từ chối, giữ unknown value hoặc đưa record vào quarantine. Không tự chuyển unknown status thành ACTIVE.

### 5.5. Null, missing và default

Phân biệt:
- Field không xuất hiện trong version cũ.
- Field xuất hiện với giá trị null.
- Field có giá trị mặc định.
- Field rỗng.
- Field không được hỗ trợ bởi reader.

Các trạng thái này có thể mang nghĩa nghiệp vụ khác nhau. Khi thêm field mới, định nghĩa default cho record cũ và test migration.

## 6. Ví dụ record và business invariants

Giả sử kho file lưu tài khoản:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

enum AccountStatus {
    ACTIVE, FROZEN, CLOSED
}

record AccountRecord(
    String accountId,
    String ownerId,
    BigDecimal balance,
    String currency,
    Instant updatedAt,
    AccountStatus status,
    long version
) {}
~~~

Các bất biến ví dụ:
- accountId và ownerId không rỗng.
- balance không null, có precision và scale trong giới hạn.
- currency là mã được hỗ trợ.
- updatedAt không null.
- status thuộc tập trạng thái hợp lệ.
- version không âm và tăng đơn điệu.
- CLOSED không được nhận giao dịch ghi nợ mới.
- Nếu không cho phép thấu chi thì balance không âm.

Nên đặt validation ở constructor/factory hoặc domain layer để object không hợp lệ khó được tạo. Tuy nhiên, decoder vẫn phải kiểm tra input vì file cũ hoặc file bị sửa có thể chứa giá trị không hợp lệ.

Trong ví dụ, codec kiểm tra các điều kiện cần cho format và object có thể được dựng an toàn. Quy tắc như không cho phép balance âm phụ thuộc sản phẩm, nên đặt ở domain validator riêng và chạy sau decode cũng như trước commit nghiệp vụ. Nếu hệ thống cho phép overdraft, balance âm có thể là trạng thái hợp lệ.

## 7. Ví dụ codec có version và checksum

Ví dụ dưới đây minh họa một frame đơn giản cho AccountRecord. Nó dùng UTF-8 có length prefix, lưu enum bằng code ổn định, lưu BigDecimal bằng unscaled value và scale, lưu Instant bằng seconds/nanos và kiểm tra CRC32C.

Đây là format minh họa để học cách kiểm thử. Một hệ thống thực tế cần chốt giới hạn theo domain, schema evolution và transaction protocol trước khi phát hành format.

~~~java
import java.io.*;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.*;
import java.nio.file.*;
import java.time.Instant;
import java.util.zip.CRC32C;

final class AccountCodec {
    private static final int MAGIC = 0x41434354;
    private static final short VERSION = 1;
    private static final int MAX_STRING_BYTES = 4096;
    private static final int MAX_INTEGER_BYTES = 64;
    private static final int MAX_FRAME_BYTES = 64 * 1024;

    static byte[] encode(AccountRecord record) throws IOException {
        validate(record);

        ByteArrayOutputStream payloadBytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(payloadBytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);

            writeString(out, record.accountId());
            writeString(out, record.ownerId());

            BigDecimal amount = record.balance();
            out.writeInt(amount.scale());
            byte[] unscaled = amount.unscaledValue().toByteArray();
            out.writeInt(unscaled.length);
            out.write(unscaled);

            writeString(out, record.currency());
            out.writeLong(record.updatedAt().getEpochSecond());
            out.writeInt(record.updatedAt().getNano());
            writeString(out, statusCode(record.status()));
            out.writeLong(record.version());
        }

        byte[] payload = payloadBytes.toByteArray();
        if (payload.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame quá lớn");
        }

        CRC32C crc = new CRC32C();
        crc.update(payload, 0, payload.length);

        ByteArrayOutputStream frameBytes = new ByteArrayOutputStream();
        frameBytes.write(payload);
        try (DataOutputStream frame = new DataOutputStream(frameBytes)) {
            frame.writeInt((int) crc.getValue());
        }
        return frameBytes.toByteArray();
    }

    static AccountRecord decode(byte[] frameBytes) throws IOException {
        if (frameBytes == null
                || frameBytes.length < 10
                || frameBytes.length > MAX_FRAME_BYTES + 4) {
            throw new IOException("Frame length không hợp lệ");
        }

        int payloadLength = frameBytes.length - Integer.BYTES;
        CRC32C crc = new CRC32C();
        crc.update(frameBytes, 0, payloadLength);

        int storedCrc = ByteBuffer.wrap(
            frameBytes, payloadLength, Integer.BYTES
        ).getInt();

        if ((int) crc.getValue() != storedCrc) {
            throw new IOException("CRC32C không khớp");
        }

        try (DataInputStream in = new DataInputStream(
                new ByteArrayInputStream(frameBytes, 0, payloadLength))) {

            if (in.readInt() != MAGIC) {
                throw new IOException("Magic number không hợp lệ");
            }

            short version = in.readShort();
            if (version != VERSION) {
                throw new IOException("Không hỗ trợ format version: " + version);
            }

            String accountId = readString(in);
            String ownerId = readString(in);

            int scale = in.readInt();
            if (scale < -18 || scale > 18) {
                throw new IOException("Scale ngoài giới hạn");
            }

            int integerLength = in.readInt();
            if (integerLength <= 0 || integerLength > MAX_INTEGER_BYTES) {
                throw new IOException("Unscaled integer length không hợp lệ");
            }

            byte[] unscaledBytes = new byte[integerLength];
            in.readFully(unscaledBytes);
            BigDecimal balance =
                new BigDecimal(new BigInteger(unscaledBytes), scale);

            String currency = readString(in);
            long epochSecond = in.readLong();
            int nano = in.readInt();
            if (nano < 0 || nano > 999_999_999) {
                throw new IOException("Nano adjustment ngoài range");
            }

            Instant updatedAt;
            try {
                updatedAt = Instant.ofEpochSecond(epochSecond, nano);
            } catch (RuntimeException ex) {
                throw new IOException("Instant không hợp lệ", ex);
            }

            AccountStatus status = parseStatus(readString(in));
            long recordVersion = in.readLong();

            if (in.available() != 0) {
                throw new IOException("Frame có byte dư");
            }

            AccountRecord record = new AccountRecord(
                accountId, ownerId, balance, currency,
                updatedAt, status, recordVersion
            );
            validate(record);
            return record;
        } catch (EOFException ex) {
            throw new IOException("Frame bị truncate", ex);
        }
    }

    private static void writeString(DataOutputStream out, String value)
            throws IOException {
        ByteBuffer encoded;
        try {
            encoded = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));
        } catch (CharacterCodingException ex) {
            throw new IOException("String không phải Unicode hợp lệ", ex);
        }

        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        if (bytes.length > MAX_STRING_BYTES) {
            throw new IOException("String quá dài");
        }
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    private static String readString(DataInputStream in) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > MAX_STRING_BYTES) {
            throw new IOException("String length không hợp lệ");
        }

        byte[] bytes = new byte[length];
        in.readFully(bytes);

        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

        try {
            return decoder.decode(ByteBuffer.wrap(bytes)).toString();
        } catch (CharacterCodingException ex) {
            throw new IOException("UTF-8 không hợp lệ", ex);
        }
    }

    private static String statusCode(AccountStatus status) {
        return switch (status) {
            case ACTIVE -> "active";
            case FROZEN -> "frozen";
            case CLOSED -> "closed";
        };
    }

    private static AccountStatus parseStatus(String code)
            throws IOException {
        return switch (code) {
            case "active" -> AccountStatus.ACTIVE;
            case "frozen" -> AccountStatus.FROZEN;
            case "closed" -> AccountStatus.CLOSED;
            default -> throw new IOException("Status code không hỗ trợ");
        };
    }

    private static void validate(AccountRecord record) throws IOException {
        if (record == null
                || record.accountId() == null || record.accountId().isBlank()
                || record.ownerId() == null || record.ownerId().isBlank()
                || record.balance() == null
                || record.currency() == null
                || record.updatedAt() == null
                || record.status() == null
                || record.version() < 0) {
            throw new IOException("Account record thiếu field bắt buộc");
        }

        if (record.balance().precision() > 38
                || record.balance().scale() < -18
                || record.balance().scale() > 18) {
            throw new IOException("Balance ngoài giới hạn format");
        }

        if (!record.currency().matches("[A-Z]{3}")) {
            throw new IOException("Currency code không hợp lệ");
        }
    }
}
~~~

Ví dụ dùng switch expression nên cần Java 14 trở lên; record cần Java 16 trở lên. Với Java 11, thay record bằng lớp bất biến và switch expression bằng switch statement. CRC32C có từ Java 9.

Lưu ý:
- Code minh họa giới hạn scale và precision; domain thực tế phải quy định theo currency.
- Ví dụ chưa định nghĩa migration reader cho version cũ.
- CRC32C phát hiện lỗi byte ngẫu nhiên, không chống attacker chủ động sửa payload và checksum.
- Nếu format cho phép unknown field hoặc extension, không thể đơn giản từ chối mọi byte dư; cần schema policy cụ thể.
- Frame có giới hạn trước khi cấp phát buffer để tránh length bomb.

## 8. Kiểm thử round-trip cơ bản

Với một record hợp lệ, kiểm tra semantic equality sau encode/decode.

~~~java
@Test
void accountRoundTripPreservesAllFields() throws Exception {
    AccountRecord original = new AccountRecord(
        "acc-100",
        "user-42",
        new BigDecimal("1250.50"),
        "USD",
        Instant.parse("2026-12-09T04:30:15.123456789Z"),
        AccountStatus.ACTIVE,
        7L
    );

    byte[] bytes = AccountCodec.encode(original);
    AccountRecord decoded = AccountCodec.decode(bytes);

    assertEquals(original.accountId(), decoded.accountId());
    assertEquals(original.ownerId(), decoded.ownerId());
    assertEquals(0, original.balance().compareTo(decoded.balance()));
    assertEquals(original.balance().scale(), decoded.balance().scale());
    assertEquals(original.currency(), decoded.currency());
    assertEquals(original.updatedAt(), decoded.updatedAt());
    assertEquals(original.status(), decoded.status());
    assertEquals(original.version(), decoded.version());
}
~~~

Không chỉ kiểm tra một object mặc định. Tạo fixture cho:
- Chuỗi ASCII và Unicode.
- Chuỗi rỗng nếu được phép.
- Giá trị số âm, zero và giới hạn.
- Decimal có scale khác nhau.
- Timestamp có nano khác 0.
- Mọi enum code hợp lệ.
- Optional field có và không có.
- Danh sách rỗng và danh sách ở giới hạn.
- Record có kích thước gần giới hạn frame.

## 9. Test round-trip cho bytes canonical

Nếu encoder tạo một biểu diễn canonical, có thể kiểm tra:

~~~java
@Test
void canonicalEncodingIsStable() throws Exception {
    AccountRecord original = sampleAccount();

    byte[] first = AccountCodec.encode(original);
    AccountRecord decoded = AccountCodec.decode(first);
    byte[] second = AccountCodec.encode(decoded);

    assertArrayEquals(first, second);
}
~~~

Test này phát hiện encoder không deterministic, field order thay đổi, timestamp hoặc decimal bị normalize ngoài ý muốn.

Không áp dụng byte equality nếu format cho phép thứ tự map không cố định, field optional được sắp xếp linh hoạt hoặc nhiều biểu diễn cùng ý nghĩa. Khi đó, kiểm tra semantic equality và canonicalization contract riêng.

## 10. Golden fixtures và test độc lập encoder/decoder

Golden fixture là bộ bytes đã được tạo và review độc lập, kèm mô tả field kỳ vọng.

~~~text
fixtures/
  account-v1-active.bin
  account-v1-frozen.bin
  account-v1-unicode.bin
  account-v1-zero-balance.bin
  account-v1-max-length.bin
~~~

Test đọc fixture:
1. Nạp bytes từ fixture.
2. Decode bằng implementation hiện tại.
3. So sánh từng field với expected values được định nghĩa trong test.
4. Encode object và so với fixture nếu format canonical.

Golden fixture giúp phát hiện lỗi khi encoder và decoder cùng thay đổi theo một cách sai. Không tạo fixture bằng chính implementation đang test rồi mặc định fixture đó là chuẩn; cần review format hoặc dùng một implementation độc lập.

## 11. Kiểm thử business invariants

Round-trip có thể pass nhưng dữ liệu vẫn sai về nghiệp vụ. Ví dụ record có balance âm, owner không tồn tại hoặc version lùi.

Một bất biến là điều kiện phải đúng ở mọi trạng thái hợp lệ. Có thể chia thành:

**Invariant cấp field**
- ID không rỗng.
- Amount nằm trong range.
- Timestamp hợp lệ.
- Version không âm.
- String không vượt giới hạn.

**Invariant cấp record**
- Account CLOSED không được nhận debit mới.
- Record không thể có cả deletedAt và trạng thái ACTIVE.
- Một loại document bắt buộc có owner.
- Số dư không âm nếu sản phẩm không hỗ trợ overdraft.

**Invariant liên record**
- Mỗi ID duy nhất.
- Mọi foreign reference đều trỏ tới record tồn tại.
- Parent và child cùng tenant nếu policy yêu cầu.
- Sequence không trùng hoặc lùi.
- Tổng debit/credit cân bằng theo quy tắc ledger.
- Một transaction chỉ có một kết quả commit.

**Invariant cấp kho**
- Manifest trỏ tới generation tồn tại.
- Index không trỏ ra ngoài file hoặc vào giữa record.
- Record count khớp summary.
- Journal sequence không vượt high-water mark đã commit.
- Checksum và digest đúng.
- Không có hai generation cùng ID với nội dung mâu thuẫn.

## 12. Đặt business validation ở đâu?

Không nên chỉ validate ở UI hoặc API. Dữ liệu có thể đến từ:
- File cũ.
- Backup restore.
- Migration.
- Import.
- Background job.
- Tool vận hành.
- Một phiên bản ứng dụng khác.

Các lớp nên có trách nhiệm:

| Lớp | Kiểm tra |
|---|---|
| Decoder | Cấu trúc, length, magic, version, encoding và checksum |
| Domain constructor/factory | Invariant cấp field và record |
| Repository/store validator | Unique ID, reference, sequence và consistency |
| Recovery/restore validator | Invariant toàn kho sau replay |
| API/service | Quyền và điều kiện nghiệp vụ của thao tác mới |

Decoder không nên tự quyết định mọi quy tắc nghiệp vụ vì nó có thể chỉ nhìn thấy một record. Nhưng decoder phải từ chối cấu trúc không hợp lệ và domain layer phải từ chối record không hợp lệ trước khi đưa vào trạng thái hoạt động.

## 13. Kiểm thử invariant sau khi ghi và đọc file thật

Test codec trong bộ nhớ chưa đủ. Cần một test đi qua repository:

~~~java
@Test
void persistedRecordRoundTripPreservesBusinessState() throws Exception {
    Path file = tempDir.resolve("accounts.dat");
    AccountRecord original = sampleAccount();

    accountStore.write(file, original);
    AccountRecord restored = accountStore.read(file);

    assertAccountEquivalent(original, restored);
    assertTrue(restored.balance().signum() >= 0);
    assertTrue(restored.version() >= 0);
}
~~~

Test này giả định accountStore có giao thức framing và atomic write. Nên kiểm tra thêm:
- File được publish đúng.
- Không còn temp file sau success.
- Temp file được cleanup hoặc quarantine sau failure.
- Read sau restart vẫn trả record đúng.
- Checksum và length được xác minh.
- Không trả record khi manifest hoặc generation chưa commit.

Nếu repository lưu nhiều record, đọc toàn bộ store và chạy invariant cấp kho sau khi write.

## 14. Property-based testing

Example-based test chỉ kiểm tra những giá trị đã chọn. Property-based testing tạo nhiều input theo generator để tìm tổ hợp biên mà người viết test không nghĩ tới.

Các property hữu ích:

- Với mọi record hợp lệ x: decode(encode(x)) tương đương x.
- Với mọi bytes không theo format: decoder từ chối có kiểm soát.
- Encode cùng một object không đổi state của object.
- Normalize hai lần giống normalize một lần.
- Version không được giảm sau update.
- Sau chuỗi thao tác hợp lệ, mọi invariant vẫn đúng.
- Decode không đọc vượt frame boundary.

Pseudo-code:

~~~java
@Property
void everyValidAccountSurvivesRoundTrip(
        @ForAll("validAccounts") AccountRecord account) throws Exception {

    AccountRecord decoded =
        AccountCodec.decode(AccountCodec.encode(account));

    assertAccountEquivalent(account, decoded);
}
~~~

Generator phải tạo dữ liệu hợp lệ theo domain. Tách generator cho dữ liệu hợp lệ và dữ liệu gần hợp lệ/không hợp lệ để kiểm tra cả hai hướng.

Có thể dùng jqwik, QuickTheories hoặc công cụ property-based testing khác. Nếu dự án không có thư viện, viết generator deterministic với seed cố định và ghi seed khi test fail để tái lập.

## 15. Boundary testing

Các giá trị ở ranh giới thường phát hiện lỗi tốt hơn nhiều ví dụ bình thường.

| Field | Trường hợp cần test |
|---|---|
| String | Rỗng, một byte, đúng max, max + 1, Unicode nhiều byte |
| Length | -1, 0, đúng payload length, lớn hơn file, vượt max |
| Decimal | Zero, âm, precision max, scale min/max, ngoài range |
| Timestamp | Epoch, trước epoch, nano 0, nano 999999999, giá trị ngoài range |
| Version | 0, 1, max được hỗ trợ, âm, version tương lai |
| Enum | Mọi code đã biết, code lạ, code rỗng |
| Collection | Rỗng, 1 phần tử, max, max + 1, duplicate key |
| File | Rỗng, chỉ có header, thiếu checksum, thừa byte, truncate ở giữa field |

Test max + 1 phải xác minh decoder từ chối trước khi cấp phát vùng nhớ lớn.

## 16. Corruption và malformed-input testing

Một file hỏng có thể chứa:
- Magic number sai.
- Version không hỗ trợ.
- Length âm hoặc quá lớn.
- UTF-8 không hợp lệ.
- Decimal bytes bị truncate.
- Nano vượt range.
- Enum code không biết.
- CRC sai.
- Frame thiếu byte.
- Byte dư không được format cho phép.
- Nhiều frame nhưng frame thứ hai hỏng.

Các test nên xác minh:
- Decoder trả exception có kiểu và thông điệp phù hợp.
- Không trả object nửa hợp lệ.
- Không làm thay đổi file nguồn khi chỉ đọc.
- Không cấp phát theo length không giới hạn.
- Không lặp vô hạn khi gặp EOF hoặc read không tiến triển.
- Repository không publish record lỗi vào index hoặc manifest.

Không chỉ test một byte flip. Hãy cắt file ở nhiều offset, thay length bằng các giá trị biên và tạo frame có checksum hợp lệ nhưng business field sai.

## 17. Fuzzing decoder

Fuzzing đưa nhiều chuỗi bytes bất kỳ vào decoder để tìm crash, treo, lỗi cấp phát hoặc parser vượt giới hạn.

Một fuzz harness đơn giản có thể gọi decoder với input tùy ý:

~~~java
static void fuzzOneInput(byte[] input) {
    try {
        AccountCodec.decode(input);
    } catch (IOException expected) {
        // Input không hợp lệ được từ chối.
    }
}
~~~

Fuzz test cần quan sát:
- Không có OutOfMemoryError do length bomb.
- Không có vòng lặp vô hạn.
- Không có exception không kiểm soát do input.
- Không có array index hoặc arithmetic overflow.
- Không trả object khi frame không hợp lệ.
- Thời gian decode bị giới hạn hợp lý theo kích thước input.

Trong fuzzing thực tế, đặt giới hạn kích thước input, timeout và memory. Lưu seed/corpus gây lỗi để tạo regression test.

## 18. Kiểm thử tương thích schema và format version

File có thể tồn tại lâu hơn phiên bản ứng dụng đã ghi nó. Vì vậy, test cần bao gồm:
- Reader mới đọc file cũ.
- Writer mới tạo file mà reader cũ xử lý theo policy đã định nghĩa.
- Field mới có default hợp lệ khi đọc version cũ.
- Unknown field được bỏ qua hoặc giữ lại theo contract.
- Unknown enum code không bị biến thành trạng thái mặc định nguy hiểm.
- Migration không làm mất precision hoặc identity.
- Rollback ứng dụng có thể đọc dữ liệu đã ghi hay cần format downgrade.

Golden fixtures nên được giữ trong repository như dữ liệu tương thích lâu dài. Khi thay format, thêm fixture mới và giữ fixture cũ cho các version còn được hỗ trợ.

Không tăng version chỉ vì đổi implementation nội bộ nếu bytes không đổi. Ngược lại, nếu semantics hoặc layout bytes thay đổi, phải version hóa.

## 19. Kiểm thử migration và canonicalization

Migration có thể làm thay đổi representation nhưng phải giữ semantics theo contract.

Ví dụ:
- Version 1 lưu timestamp milliseconds.
- Version 2 lưu epoch seconds và nanoseconds.
- Version 1 lưu status ordinal.
- Version 2 lưu stable status code.
- Version 1 không có currency, version 2 yêu cầu currency.

Test migration cần:
1. Đọc fixture version cũ.
2. Chạy converter.
3. Kiểm tra các field được giữ nguyên.
4. Kiểm tra default field mới.
5. Kiểm tra business invariants.
6. Ghi version mới.
7. Đọc lại bằng reader mới.
8. So sánh semantic state trước và sau.

Nếu normalization đổi representation, xác định canonical form. Ví dụ trim whitespace chỉ khi domain cho phép; không tự lower-case ID hoặc đổi Unicode normalization nếu điều đó có thể làm hai ID khác nhau trở thành một.

## 20. Kiểm thử bất biến liên record

Một số quy tắc chỉ có thể kiểm tra khi đọc nhiều record:

**Tính duy nhất**
- Không có hai account cùng accountId.
- Không có hai transaction cùng idempotency key trong scope không gian/thời gian được định nghĩa.

**Tham chiếu**
- Mỗi ownerId trỏ tới user tồn tại.
- Mỗi child record trỏ tới parent hợp lệ.
- Reference không vượt tenant boundary.

**Trình tự**
- Sequence tăng đơn điệu.
- Version mới phải lớn hơn version cũ.
- Journal không có hai commit cùng transaction sequence.

**Ledger**
- Tổng debit và credit cân bằng theo currency.
- Số dư snapshot khớp số dư sau replay event.
- Không có event sau trạng thái CLOSED nếu policy cấm.

Ví dụ kiểm tra ledger:

~~~java
static void assertBalanced(
        BigDecimal totalDebits,
        BigDecimal totalCredits) {
    if (totalDebits.compareTo(totalCredits) != 0) {
        throw new IllegalStateException("Ledger không cân bằng");
    }
}
~~~

Với nhiều currency, phải group theo currency và áp dụng precision/rounding policy riêng. Không cộng USD và EUR vào cùng một tổng để kiểm tra cân bằng.

## 21. Metamorphic testing cho thao tác nghiệp vụ

Metamorphic test kiểm tra mối quan hệ giữa các lần chạy hoặc biến đổi input, khi không dễ biết trước toàn bộ output.

Ví dụ:
- Ghi rồi đọc một record không đổi số lượng record.
- Encode/decode không làm thay đổi tổng số dư.
- Rebuild index từ data file cho cùng kết quả lookup như index cũ.
- Replay cùng journal hai lần theo idempotent recovery vẫn cho cùng state.
- Sắp xếp lại thứ tự input không đổi kết quả nếu nghiệp vụ không phụ thuộc thứ tự.
- Chạy compaction rồi scan lại vẫn cho cùng tập record hiện hành.
- Snapshot rồi restore tạo ra cùng logical state tại high-water mark.

Metamorphic relation phải phù hợp nghiệp vụ. Nếu thứ tự event có ý nghĩa, không được giả định reorder không đổi kết quả.

## 22. Kiểm thử crash, atomic write và recovery

Serialization đúng không đảm bảo file được publish an toàn. Cần fault injection quanh các điểm:
- Trước khi tạo temp.
- Sau khi tạo temp.
- Giữa lúc ghi header và payload.
- Giữa payload và checksum.
- Sau force file.
- Trước atomic move.
- Sau move nhưng trước cập nhật manifest.
- Giữa cập nhật data và index.
- Trong lúc replay journal.

Sau mỗi điểm crash:
1. Khởi động lại store.
2. Chạy recovery.
3. Đọc tất cả record có thể truy cập.
4. Kiểm tra checksum và format.
5. Chạy business invariants.
6. Xác định transaction nào commit và transaction nào phải rollback.
7. Kiểm tra không có duplicate hoặc mất record đã commit.

Không chỉ test process exception. Một số lỗi cần mô phỏng bằng cách kill process hoặc cắt nguồn trong môi trường test chuyên dụng để kiểm tra persistence semantics.

## 23. Kiểm thử concurrency và tính nhất quán

Khi nhiều thread hoặc process cùng thao tác:
- Hai writer không được tạo duplicate ID.
- Version check phải phát hiện lost update.
- Reader không được thấy record nửa ghi.
- Index và data phải cùng generation hoặc có recovery protocol.
- FileLock phải được dùng theo đúng phạm vi.
- Atomic replace phải không làm reader nhận file tạm.
- Retry không được áp dụng transaction hai lần.

Có thể tạo test với barrier để nhiều writer cùng cập nhật một record. Xác minh một trong các chính sách được thực hiện: serialize bằng lock, compare-and-swap theo version hoặc từ chối conflict.

Không dùng Thread.sleep để giả định thứ tự. Dùng CountDownLatch, CyclicBarrier hoặc công cụ đồng bộ để tạo lịch chạy tái lập.

## 24. Kiểm thử sau backup và restore

Backup/restore cần giữ cả serialization contract và business invariants:

- Backup tạo từ generation đã commit.
- Manifest chứa schema/format version.
- Digest khớp sau copy.
- Restore đọc được bằng reader dự kiến.
- Journal replay dừng ở high-water mark hợp lệ.
- Deletion ledger được áp dụng.
- Index rebuild khớp data.
- Record count và business invariants đúng.
- Không xuất hiện lại record đã xóa.
- Không mất record đã commit trước high-water mark.

Một backup có checksum đúng vẫn có thể chứa trạng thái nghiệp vụ sai nếu snapshot được tạo giữa transaction hoặc lỗi logic đã có trước đó. Vì vậy, restore verification phải bao gồm cả integrity và semantic validation.

## 25. Phân loại test theo tầng

| Tầng test | Mục tiêu | Ví dụ |
|---|---|---|
| Unit codec | Encode/decode từng field | Round-trip, enum, decimal, time |
| Format conformance | Tuân thủ layout/version | Golden fixture, byte order, magic |
| Negative parser | Từ chối bytes lỗi | Truncate, length bomb, CRC sai |
| Domain validation | Invariant cấp record | Balance, status, owner |
| Repository integration | Ghi/đọc file thật | Atomic write, restart, checksum |
| Store consistency | Invariant liên record | Unique ID, references, ledger |
| Recovery | Phục hồi sau crash | Journal replay, temp cleanup |
| Concurrency | Nhiều writer/reader | Lock, version conflict |
| Migration | Tương thích version | Old fixture, converter |
| Backup/restore | Tái tạo generation | Manifest, digest, business checks |

Mỗi tầng có thể chạy nhanh/chậm khác nhau. Unit codec có thể chạy trong mỗi commit; crash test hoặc restore drill có thể chạy theo pipeline hoặc lịch định kỳ.

## 26. Cách tổ chức test data

Dùng fixture có tên mô tả rõ:
- account-v1-active.bin
- account-v1-frozen.bin
- account-v1-unicode.bin
- account-v1-negative-balance.bin
- account-v1-truncated.bin
- account-v1-invalid-crc.bin
- account-v2-with-currency.bin

Kèm metadata:
- Format version.
- Nguồn tạo fixture.
- Expected decoded values hoặc expected error.
- Digest fixture nếu cần bảo vệ.
- Mục đích test.
- Version ứng dụng đã tạo fixture.

Không dùng dữ liệu production thật trong fixture. Dùng dữ liệu giả lập, tránh chứa thông tin cá nhân hoặc secret.

## 27. Những lỗi thường gặp khi kiểm thử

- Chỉ test encode mà không test decode.
- Chỉ test round-trip nên encoder và decoder cùng sai vẫn pass.
- So sánh byte equality khi format không canonical.
- Không test Unicode và charset.
- Dùng enum ordinal.
- Dùng float/double cho tiền.
- Không giới hạn length trước cấp phát.
- Không test truncate ở giữa field.
- Không test version cũ.
- Chỉ validate record đơn lẻ, bỏ qua invariant toàn kho.
- Chỉ test codec trong bộ nhớ, không test file thật.
- Không test crash giữa nhiều file.
- Không test restart và recovery.
- Không test backup restore.
- Dùng dữ liệu mẫu quá đơn giản.
- Bỏ qua seed của property/fuzz test khiến lỗi khó tái lập.

## 28. Checklist cho mỗi file format

- Có magic, version và record type.
- Có byte order và charset được định nghĩa.
- Có quy tắc null, missing và default.
- Có stable enum code.
- Decimal và timestamp có precision policy.
- Length được kiểm tra trước cấp phát.
- Có checksum hoặc integrity mechanism phù hợp.
- Decoder từ chối malformed input có kiểm soát.
- Round-trip test bao phủ mọi field.
- Golden fixture bảo vệ compatibility.
- Migration test giữ semantic state.
- Business invariants được kiểm tra sau decode.
- Repository test đi qua file thật.
- Recovery test xác minh state sau crash.

## 29. Checklist cho bất biến nghiệp vụ

- Viết invariant thành điều kiện có thể assert.
- Xác định invariant cấp field, record, liên record và toàn kho.
- Kiểm tra ở domain boundary và sau recovery.
- Có generator tạo dữ liệu hợp lệ và dữ liệu không hợp lệ.
- Test boundary và overflow.
- Test uniqueness, reference integrity và sequence.
- Test trạng thái trước/sau migration.
- Test replay idempotent.
- Test backup restore và deletion replay.
- Ghi rõ invariant nào cần transaction hoặc lock để bảo đảm khi nhiều writer chạy đồng thời.

## 30. Những nguyên tắc cần giữ trong mã nguồn

- Định nghĩa round-trip contract trước khi viết codec.
- Phân biệt byte equality, object equality và semantic equality.
- Dùng charset, byte order và enum code ổn định.
- Không tin length hoặc version đọc từ file.
- Giới hạn kích thước string, collection, decimal và frame.
- Không để parser tạo object nửa hợp lệ.
- Test cả object-to-bytes-to-object và bytes-to-object-to-bytes.
- Dùng golden fixtures để tránh lỗi đối xứng encoder/decoder.
- Dùng property-based và fuzz testing cho tổ hợp input rộng.
- Kiểm tra business invariants ở record, liên record và cấp kho.
- Test trên file thật, sau restart, recovery và restore.
- Version hóa format và giữ fixture cũ cho compatibility.
- Không coi checksum là bằng chứng chống sửa có chủ ý.
- Lưu seed/corpus của test ngẫu nhiên để tái lập lỗi.
- Chỉ publish generation sau khi dữ liệu và invariant đã được xác minh.

Kiểm thử tuần tự hóa hai chiều chứng minh record có thể đi từ object sang bytes rồi quay lại theo đúng contract. Kiểm thử bất biến nghiệp vụ chứng minh dữ liệu đó vẫn hợp lệ trong ngữ cảnh ứng dụng và toàn bộ kho. Khi kết hợp round-trip, golden fixture, property/fuzz test, kiểm tra corruption, compatibility, file integration và recovery test, hệ thống có thể phát hiện lỗi ở cả format lẫn trạng thái nghiệp vụ trước khi dữ liệu sai được phục vụ hoặc lan sang backup.

