# Ánh xạ khóa nghiệp vụ đến tệp, phân đoạn và độ lệch byte

Khi dữ liệu được lưu trong nhiều tệp hoặc nhiều phân đoạn, ứng dụng cần một cách tìm đúng bản ghi mà không phải quét toàn bộ kho dữ liệu. Một **chỉ mục (index)** giải quyết việc đó bằng cách ánh xạ khóa nghiệp vụ, chẳng hạn `customerId`, `orderId` hoặc `documentKey`, tới vị trí vật lý chứa bản ghi.

Một vị trí thường gồm ba thành phần: **segment ID**, **byte offset** và **độ dài bản ghi**. Segment ID xác định tệp hoặc phân đoạn; offset cho biết bản ghi bắt đầu tại byte nào trong tệp; độ dài cho biết phạm vi byte cần đọc. Chỉ mục có thể lưu thêm generation, version, checksum hoặc trạng thái để phát hiện con trỏ cũ và dữ liệu không còn hợp lệ.

Trong Java, việc tra cứu này kết hợp `Path`, `FileChannel`, positional I/O, định dạng record có framing rõ ràng và một cấu trúc index phù hợp. Bài học tập trung vào cách thiết kế ánh xạ ổn định, đọc đúng byte, duy trì tính nhất quán giữa segment và index, và phát hiện index stale hoặc hỏng.

Các ví dụ dùng `record` và `String.formatted()`, phù hợp với Java 16 trở lên. `CRC32C` có từ Java 9.

## 1. Vì sao cần ánh xạ khóa nghiệp vụ tới vị trí vật lý?

Giả sử kho dữ liệu chứa hàng triệu đơn hàng. Nếu mỗi lần tìm `orderId = "ORD-2026-0042"` ứng dụng phải mở và quét mọi tệp, thời gian tra cứu sẽ tăng theo tổng kích thước dữ liệu. Thay vào đó, index lưu vị trí của từng khóa:

```text
orders/
  segments/
    segment-000041.dat
    segment-000042.dat
    segment-000043.dat
  index/
    orders.idx
```

Một entry minh họa:

```json
{
  "businessKey": "ORD-2026-0042",
  "segmentId": 42,
  "offset": 8192,
  "recordLength": 276,
  "generation": 7
}
```

Khi tra cứu, ứng dụng:

1. Chuẩn hóa khóa nghiệp vụ theo quy tắc đã định nghĩa.
2. Tìm entry tương ứng trong index.
3. Từ `segmentId`, xác định đúng tệp segment.
4. Mở segment và đọc `recordLength` byte bắt đầu tại `offset`.
5. Parse framing, xác minh khóa bên trong record, version và checksum.
6. Trả payload nếu record hợp lệ.

Index là đường dẫn nhanh tới dữ liệu. Nó không thay thế việc xác minh record tại vị trí được trỏ tới.

## 2. Tách khóa nghiệp vụ khỏi vị trí vật lý

Khóa nghiệp vụ biểu diễn danh tính logic của dữ liệu. Vị trí vật lý mô tả nơi dữ liệu hiện đang nằm trên đĩa. Hai khái niệm này cần được tách riêng:

| Thành phần | Ví dụ | Vòng đời |
|---|---|---|
| Khóa nghiệp vụ | `customer-9182`, `order-0042` | Thường ổn định trong suốt vòng đời entity |
| Segment ID | `42` | Ổn định cho tới khi segment được retire và thay thế |
| Byte offset | `8192` | Chỉ hợp lệ trong đúng segment và generation |
| Record length | `276` byte | Mô tả kích thước record tại vị trí đó |
| Generation/version | `7` | Tăng khi record hoặc cấu trúc lưu trữ được thay thế |

Không nên dùng offset làm ID của entity. Khi compaction hoặc rewrite, cùng một record có thể chuyển từ segment 42, offset 8192 sang segment 57, offset 120. Khóa nghiệp vụ vẫn giữ nguyên; index được cập nhật để trỏ tới vị trí mới.

Một entry index tối thiểu nên xác định được:

- Khóa đầy đủ hoặc dữ liệu đủ để xác minh khóa.
- Segment ID hoặc segment key.
- Offset tính theo byte.
- Độ dài record hoặc cách xác định điểm kết thúc.
- Version/generation nếu kho có cập nhật, compaction hoặc snapshot.

Tùy định dạng, có thể lưu thêm checksum, record type, flags, entity version và thời điểm commit. Tránh đưa đường dẫn tùy ý do dữ liệu bên ngoài cung cấp vào index; lưu segment ID rồi tự tạo đường dẫn từ thư mục gốc đáng tin cậy.

## 3. Định nghĩa offset thật chính xác

Offset là số byte tính từ đầu tệp, bắt đầu tại 0. Nó không phải số ký tự, số dòng, số record hay vị trí trong một chuỗi Java.

Ví dụ:

```text
Segment 42

byte 0                                                     byte 8192
  |                                                            |
  v                                                            v
  +----------------+----------------+--------------------------+
  | Record A       | Record B       | Record C                 |
  +----------------+----------------+--------------------------+
  offset 0         offset 120       offset 8192
```

Nếu dữ liệu văn bản có ký tự UTF-8 nhiều byte, `String.length()` không cho biết số byte đã ghi. Offset phải được tính từ byte thực tế sau encode. Với record nhị phân, offset phải tuân theo byte layout đã công bố, bao gồm header, key, payload, checksum và padding nếu có.

Hãy quy định rõ:

- Offset trỏ tới byte đầu tiên của header hay byte đầu tiên của payload?
- Độ dài entry bao gồm header và checksum hay chỉ payload?
- Offset tính từ đầu segment hay từ đầu một vùng dữ liệu bên trong segment?
- Segment có header toàn cục không; nếu có, offset đã bao gồm phần header đó chưa?
- Byte order của các số nguyên trong record là gì?

Trong ví dụ của bài này, `offset` luôn trỏ tới byte đầu tiên của record header ở đầu segment; `recordLength` bao gồm toàn bộ header, key, payload và checksum. Một hợp đồng duy nhất giúp writer, reader, index builder và recovery tính vị trí giống nhau.

## 4. Chọn cấu trúc segment

Có nhiều cách tổ chức dữ liệu:

| Mô hình | Cách lưu | Khi phù hợp |
|---|---|---|
| Một tệp cho mỗi entity | Tên tệp được suy ra từ khóa | Số lượng entity nhỏ, cần truy cập trực tiếp |
| Một tệp lớn với record nối tiếp | Mỗi record có header và length | Append nhiều record, giảm số lượng file |
| Nhiều segment | Chia record thành các tệp có ID riêng | Cần rotation, backup, compaction và giới hạn kích thước tệp |
| Shard theo hash của khóa | Khóa được phân vào nhóm segment hoặc index shard | Cần phân vùng dữ liệu và giảm phạm vi tra cứu |

Với append-only segment, writer nối record mới vào cuối segment hiện hành. Khi segment đạt giới hạn kích thước, ứng dụng đóng nó và tạo segment mới. Index ánh xạ khóa tới segment đã chứa phiên bản hiện hành của record.

Ví dụ quy ước tên:

```java
import java.nio.file.Path;

static Path segmentPath(Path segmentRoot, long segmentId) {
    if (segmentId < 0) {
        throw new IllegalArgumentException("segmentId must be non-negative");
    }
    return segmentRoot.resolve("segment-%06d.dat".formatted(segmentId));
}
```

Tên tệp được tạo từ số nguyên đã xác thực, không ghép trực tiếp chuỗi đường dẫn lấy từ index hoặc request. Cách này giảm nguy cơ path traversal và giữ mọi segment bên trong root đã cấu hình.

Nếu số segment rất lớn, có thể chia thư mục theo prefix hoặc shard, ví dụ `segments/00/segment-000042.dat`. Quy tắc ánh xạ segment ID tới thư mục phải là deterministic và được dùng thống nhất bởi writer, reader, backup và recovery.

## 5. Thiết kế framing cho record

Index chỉ có thể đọc đúng offset nếu record có định dạng xác định. Một record biến độ dài cần framing để reader biết header dài bao nhiêu, key dài bao nhiêu và payload kết thúc ở đâu.

Ví dụ định dạng nhị phân đơn giản dùng byte order big-endian:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Magic | 4 byte | Nhận diện loại record |
| Format version | 2 byte | Phiên bản layout |
| Flags | 2 byte | Trạng thái hoặc loại record |
| Key length | 4 byte | Số byte UTF-8 của khóa |
| Payload length | 4 byte | Số byte payload |
| Key bytes | Biến đổi | Khóa nghiệp vụ đã encode |
| Payload bytes | Biến đổi | Nội dung record |
| CRC32C | 4 byte | Kiểm tra lỗi ngẫu nhiên trên header và body |

Header cố định trong ví dụ có 16 byte. Tổng độ dài record là:

\[
L = 16 + K + P + 4
\]

Trong đó `K` là key length và `P` là payload length, đều tính bằng byte. Record writer phải kiểm tra giới hạn trước khi cấp phát buffer hoặc ghi dữ liệu.

CRC32C giúp phát hiện hỏng byte ngẫu nhiên. Nếu cần chống sửa đổi có chủ ý, dùng MAC hoặc chữ ký số; checksum không phải cơ chế xác thực bảo mật.

## 6. Chuẩn hóa khóa nghiệp vụ trước khi lập index

Index chỉ hoạt động đúng khi writer và reader tạo cùng một biểu diễn khóa. Ví dụ, nếu khóa không phân biệt hoa thường, `Customer-A` và `customer-a` phải được chuẩn hóa thành cùng một key theo quy tắc nghiệp vụ.

Các quyết định cần ghi rõ:

- Có phân biệt hoa thường không?
- Có trim khoảng trắng đầu/cuối không?
- Unicode có được chuẩn hóa NFC/NFKC không?
- Có phân biệt dấu hoặc ký tự tương đương không?
- Locale nào được dùng cho quy tắc chữ hoa/chữ thường?
- Encoding byte của khóa là UTF-8 hay định dạng khác?
- Khóa có giới hạn byte length không?

Ví dụ chuẩn hóa đơn giản:

```java
import java.text.Normalizer;
import java.util.Locale;

static String canonicalCustomerKey(String input) {
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("Customer key is required");
    }
    String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
    return normalized.trim().toLowerCase(Locale.ROOT);
}
```

Không tự ý dùng `trim()` hoặc `toLowerCase()` nếu quy tắc nghiệp vụ phân biệt các giá trị đó. Ví dụ mã đơn hàng có thể phân biệt hoa thường; mã định danh do hệ thống ngoài cấp có thể yêu cầu giữ nguyên byte. Canonicalization là một phần của schema, không phải thao tác tiện ích tùy ý.

Không dùng `String.hashCode()` làm khóa duy nhất. Hash có thể trùng; index hash phải xử lý collision bằng cách lưu hoặc xác minh khóa đầy đủ.

## 7. Cấu trúc một index entry

Một entry logic có thể được biểu diễn như sau:

```java
record IndexEntry(
        String businessKey,
        long segmentId,
        long offset,
        long recordLength,
        long generation) {

    IndexEntry {
        if (businessKey == null || businessKey.isEmpty()) {
            throw new IllegalArgumentException("businessKey is required");
        }
        if (segmentId < 0 || offset < 0 || recordLength <= 0 || generation < 0) {
            throw new IllegalArgumentException("Invalid physical location");
        }
        Math.addExact(offset, recordLength);
    }
}
```

Index có thể được tổ chức thành:

- Hash index: tra cứu trung bình nhanh theo key, phù hợp lookup chính xác.
- B-tree hoặc sorted index: hỗ trợ range query và duyệt theo thứ tự khóa.
- Sparse index: lưu một số key/offset mốc để giảm kích thước index; reader tìm từ mốc gần nhất rồi quét một đoạn segment.
- Sharded index: phân vùng key space để giảm phạm vi cập nhật và tranh chấp.

Không có một cấu trúc tối ưu cho mọi workload. Nếu chỉ cần lookup bằng khóa chính xác, hash index thường phù hợp. Nếu cần truy vấn theo khoảng, prefix hoặc thứ tự, cấu trúc có thứ tự sẽ thuận lợi hơn.

## 8. Hash partition và collision

Với nhiều index shard, có thể chọn shard dựa trên hash của canonical key:

```java
static int shardFor(String canonicalKey, int shardCount) {
    if (shardCount <= 0) {
        throw new IllegalArgumentException("shardCount must be positive");
    }
    return Math.floorMod(canonicalKey.hashCode(), shardCount);
}
```

Đây chỉ là ví dụ phân shard trong một phiên bản cấu hình cố định. Nếu `shardCount` thay đổi, phần lớn key có thể chuyển shard. Khi đó cần migration hoặc consistent hashing có version; không được đổi số shard rồi đọc index theo cách mới trong khi dữ liệu vẫn nằm theo cách cũ.

Hash không phải danh tính. Khi tìm được bucket, phải so sánh canonical key đầy đủ để xử lý collision. Nếu dùng hash mạnh hơn như SHA-256 làm key rút gọn, vẫn nên giữ key đầy đủ hoặc có cơ chế xác minh collision theo yêu cầu correctness.

## 9. Đọc record bằng positional I/O

`FileChannel.read(buffer, position)` đọc từ offset chỉ định mà không thay đổi vị trí dùng chung của channel. Điều này hữu ích khi nhiều reader truy cập các record khác nhau trong cùng segment. Tuy nhiên, positional I/O không tự làm cho record nhất quán nếu writer sửa vùng byte đó đồng thời; segment immutable hoặc khóa/lease vẫn cần thiết.

Hàm đọc đầy đủ:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFullyAt(
        FileChannel channel,
        ByteBuffer destination,
        long position) throws IOException {
    if (position < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }

    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Unexpected end of segment");
        }
        if (count == 0) {
            throw new IOException("Positional read made no progress");
        }
        position = Math.addExact(position, count);
    }
}
```

Không giả định một lần `read` sẽ lấp đầy buffer. EOF trước khi đủ byte cho thấy record bị cắt cụt hoặc index trỏ sai. Zero progress được xử lý thành lỗi để tránh vòng lặp vô hạn.

## 10. Kiểm tra offset và giới hạn trước khi cấp phát

Index có thể bị hỏng, cũ hoặc bị sửa. Không cấp phát bộ nhớ dựa trên length lấy từ index hoặc file header trước khi kiểm tra giới hạn.

Các điều kiện cơ bản:

- `segmentId`, `offset`, `recordLength` phải không âm; độ dài phải lớn hơn 0.
- `offset + recordLength` phải không overflow.
- End offset không vượt quá `FileChannel.size()`.
- Record length không vượt giới hạn cấu hình.
- Key length và payload length không vượt giới hạn riêng.
- Phép cộng header + key + payload + checksum phải dùng checked arithmetic.
- Tổng kích thước phải chuyển sang `int` bằng `Math.toIntExact()` trước khi cấp phát `ByteBuffer`.

Ví dụ:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;

static int checkedRecordLength(
        long offset,
        long recordLength,
        long fileSize,
        int maxRecordBytes) throws IOException {
    if (offset < 0 || recordLength <= 0 || fileSize < 0 || maxRecordBytes <= 0) {
        throw new IllegalArgumentException("Invalid index bounds");
    }

    long end = Math.addExact(offset, recordLength);
    if (recordLength > maxRecordBytes || end > fileSize) {
        throw new IOException("Index entry is outside the segment bounds");
    }
    return Math.toIntExact(recordLength);
}
```

Không dùng phép cộng `offset + recordLength` thông thường nếu giá trị đến từ dữ liệu không tin cậy. Overflow có thể khiến kiểm tra biên bị vượt qua. `Math.addExact()` ném `ArithmeticException` khi phép cộng không biểu diễn được bằng `long`; lớp gọi nên chuyển nó thành lỗi định dạng hoặc lỗi index phù hợp.

## 11. Ví dụ đọc record và xác minh khóa

Ví dụ sau dùng layout 16-byte header đã mô tả. Entry index trỏ tới đầu header và chứa tổng record length. Reader kiểm tra segment bounds, magic, version, key/payload length, khóa đầy đủ và CRC32C trước khi trả payload.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.zip.CRC32C;

final class SegmentReader {
    private static final int MAGIC = 0x46505231;
    private static final short FORMAT_VERSION = 1;
    private static final int HEADER_BYTES = 16;
    private static final int CRC_BYTES = 4;
    private static final int MAX_KEY_BYTES = 4096;
    private static final int MAX_PAYLOAD_BYTES = 8 * 1024 * 1024;
    private static final int MAX_RECORD_BYTES =
        HEADER_BYTES + MAX_KEY_BYTES + MAX_PAYLOAD_BYTES + CRC_BYTES;

    static byte[] readPayload(
            Path segmentPath,
            IndexEntry entry) throws IOException {
        try (FileChannel channel = FileChannel.open(
                segmentPath, StandardOpenOption.READ)) {
            long fileSize = channel.size();
            int expectedLength = checkedRecordLength(
                entry.offset(), entry.recordLength(), fileSize, MAX_RECORD_BYTES);

            ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
                .order(ByteOrder.BIG_ENDIAN);
            readFullyAt(channel, header, entry.offset());
            header.flip();

            byte[] headerBytes = new byte[HEADER_BYTES];
            header.asReadOnlyBuffer().get(headerBytes);

            int magic = header.getInt();
            short version = header.getShort();
            short flags = header.getShort();
            int keyLength = header.getInt();
            int payloadLength = header.getInt();

            if (magic != MAGIC || version != FORMAT_VERSION) {
                throw new IOException("Unknown segment record format");
            }
            if (flags != 0) {
                throw new IOException("Unsupported record flags");
            }
            if (keyLength <= 0 || keyLength > MAX_KEY_BYTES
                    || payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
                throw new IOException("Invalid key or payload length");
            }

            long calculatedLength = Math.addExact(
                Math.addExact((long) HEADER_BYTES, keyLength),
                Math.addExact((long) payloadLength, CRC_BYTES));
            if (calculatedLength != expectedLength) {
                throw new IOException("Index length does not match record header");
            }

            int bodyAndCrcLength = Math.toIntExact(
                Math.addExact((long) keyLength + payloadLength, CRC_BYTES));
            ByteBuffer bodyAndCrc = ByteBuffer.allocate(bodyAndCrcLength);
            long bodyOffset = Math.addExact(entry.offset(), HEADER_BYTES);
            readFullyAt(channel, bodyAndCrc, bodyOffset);

            byte[] body = bodyAndCrc.array();
            int dataLength = Math.addExact(keyLength, payloadLength);
            int storedCrc = ByteBuffer.wrap(body, dataLength, CRC_BYTES)
                .order(ByteOrder.BIG_ENDIAN)
                .getInt();

            CRC32C crc = new CRC32C();
            crc.update(headerBytes, 0, headerBytes.length);
            crc.update(body, 0, dataLength);
            if ((int) crc.getValue() != storedCrc) {
                throw new IOException("Record checksum mismatch");
            }

            String storedKey = decodeUtf8Strict(Arrays.copyOfRange(
                body, 0, keyLength));
            if (!storedKey.equals(entry.businessKey())) {
                throw new IOException("Index key does not match record key");
            }

            return Arrays.copyOfRange(body, keyLength, dataLength);
        } catch (ArithmeticException overflow) {
            throw new IOException("Record offset or length overflow", overflow);
        }
    }

    private static String decodeUtf8Strict(byte[] bytes) throws IOException {
        try {
            return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes))
                .toString();
        } catch (CharacterCodingException invalidUtf8) {
            throw new IOException("Invalid UTF-8 key in segment", invalidUtf8);
        }
    }

    private static int checkedRecordLength(
            long offset,
            long length,
            long fileSize,
            int maximum) throws IOException {
        if (offset < 0 || length <= 0 || length > maximum) {
            throw new IOException("Invalid index location");
        }
        long end = Math.addExact(offset, length);
        if (end > fileSize) {
            throw new EOFException("Index entry exceeds segment size");
        }
        return Math.toIntExact(length);
    }

    private static void readFullyAt(
            FileChannel channel,
            ByteBuffer destination,
            long position) throws IOException {
        while (destination.hasRemaining()) {
            int count = channel.read(destination, position);
            if (count < 0) {
                throw new EOFException("Truncated segment record");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
            position = Math.addExact(position, count);
        }
    }
}
```

Đây là ví dụ minh họa codec và kiểm tra pointer; trong dự án thật, các hằng số, kiểu record và helper nên được đặt trong module định dạng dùng chung giữa writer, reader và recovery. Hàm `checkedRecordLength` trả về số nguyên để chứng minh phép chuyển kiểu an toàn; caller trong ví dụ dùng entry length đã được kiểm tra để cấp phát body.

## 12. Xác minh segment ID và tạo đường dẫn an toàn

Không đọc `segmentPath` trực tiếp từ entry index nếu index có thể bị hỏng hoặc đến từ nguồn không tin cậy. Một giá trị như `../../outside/file` có thể khiến reader mở tệp ngoài kho dữ liệu.

Thay vào đó, lưu segment ID số nguyên hoặc một ID có grammar giới hạn:

```java
import java.nio.file.Path;

static Path resolveSegment(Path trustedRoot, long segmentId) {
    if (segmentId < 0) {
        throw new IllegalArgumentException("Invalid segment id");
    }
    Path root = trustedRoot.toAbsolutePath().normalize();
    Path resolved = root.resolve("segment-%06d.dat".formatted(segmentId))
        .normalize();
    if (!resolved.startsWith(root)) {
        throw new IllegalArgumentException("Segment path escaped storage root");
    }
    return resolved;
}
```

`startsWith` kiểm tra quan hệ thành phần đường dẫn sau normalize, không phải so sánh chuỗi prefix. Với môi trường có symbolic link hoặc thư mục do tác nhân khác sửa được, còn cần kiểm soát quyền và kiểm tra real path/file identity theo mô hình bảo mật của ứng dụng.

## 13. Duy trì index khi append record

Với append-only segment, thứ tự cập nhật rất quan trọng. Segment là nơi chứa record; index chỉ ra vị trí của record đó. Một giao thức đơn giản:

1. Lấy exclusive lock cho writer hoặc shard.
2. Xác định offset hiện tại bằng kích thước segment.
3. Encode record và tính tổng byte length.
4. Append đầy đủ byte vào segment.
5. `force(true)` segment nếu record cần được bảo đảm trước khi index công bố.
6. Cập nhật index entry trỏ tới segment, offset và length.
7. Force/publish index theo giao thức lưu index.
8. Cập nhật cache và nhả khóa.

Nếu crash sau bước 5 nhưng trước bước 6, segment có record mới nhưng index chưa trỏ tới nó. Record đó có thể được tìm lại bằng replay/rebuild index. Nếu index được publish trước khi segment record bền vững, index có thể trỏ tới byte chưa tồn tại hoặc bị cắt cụt sau crash.

Do đó, nếu index có thể được tái tạo từ segment, segment nên là nguồn dữ liệu chuẩn (source of truth), còn index là cấu trúc dẫn xuất. Khi cần commit nhiều tệp với transaction semantics mạnh hơn, dùng journal/manifest hoặc một giao thức commit có generation.

## 14. Ví dụ append record và lấy offset

Offset phải được lấy và append dưới cùng một writer lock. Nếu nhiều writer cùng gọi `channel.size()` rồi ghi, cả hai có thể nhận cùng offset hoặc append đan xen tùy cách mở channel và provider.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

record AppendedLocation(long offset, long length) {}

static AppendedLocation appendBytes(
        Path segment,
        byte[] encodedRecord) throws IOException {
    try (FileChannel channel = FileChannel.open(
            segment,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.READ)) {
        long offset = channel.size();
        ByteBuffer source = ByteBuffer.wrap(encodedRecord);
        long position = offset;

        while (source.hasRemaining()) {
            int count = channel.write(source, position);
            if (count == 0) {
                throw new IOException("Append made no progress");
            }
            position = Math.addExact(position, count);
        }

        channel.force(true);
        return new AppendedLocation(offset, encodedRecord.length);
    }
}
```

Hàm trên giả định caller đã giữ exclusive lock dùng chung giữa các writer và `encodedRecord` đã được validate. Nó dùng positional write để kiểm soát offset; không tự cung cấp tính độc quyền. Nếu không có khóa, hai caller có thể cùng chọn một offset trước khi một bên hoàn tất.

Không chỉ dựa vào `StandardOpenOption.APPEND` để tạo index offset trong môi trường nhiều writer. Append mode điều khiển vị trí ghi theo provider, nhưng ứng dụng vẫn cần một giao thức lấy đúng offset và bảo đảm record không bị xen kẽ hoặc index trỏ sai.

## 15. Cập nhật index và xử lý crash

Segment và index thường là hai tệp khác nhau, nên không có một atomic move đơn giản nào biến cả hai thành một transaction nguyên tử. Hãy định nghĩa trạng thái sau từng điểm crash:

| Điểm crash | Segment | Index | Recovery |
|---|---|---|---|
| Trước append | Không có record mới | Không đổi | Dùng index hiện tại |
| Giữa append | Có thể có tail record dở dang | Không đổi | Scan tail, xác minh framing/checksum và cắt bỏ phần không hoàn chỉnh nếu protocol cho phép |
| Sau append/force, trước index update | Record mới hoàn chỉnh | Chưa có entry | Replay segment và thêm entry còn thiếu |
| Giữa ghi index tạm | Segment có record | Index chính cũ; tệp index tạm có thể dở dang | Bỏ index tạm, rebuild hoặc retry |
| Sau index publish | Segment và index đã được yêu cầu commit theo thứ tự | Entry trỏ tới record | Xác minh generation/checksum khi khởi động |
| Index trỏ tới record không hợp lệ | Record thiếu, sai CRC hoặc ngoài EOF | Entry dangling | Đánh dấu index hỏng và rebuild từ nguồn dữ liệu chuẩn |

Nếu index được lưu trong một tệp riêng, có thể dùng safe replace cho index: ghi index generation mới vào tệp tạm, force, validate rồi atomic move thành tên hiện hành. Manifest có thể ghi generation của segment và index để recovery biết chúng thuộc cùng snapshot.

## 16. Cập nhật và xóa khóa nghiệp vụ

Khi một entity được cập nhật, index thường cần trỏ tới record mới nhất. Trong append-only design, không nhất thiết sửa record cũ; writer append phiên bản mới và thay entry index cho key.

Khi xóa entity, cần một tombstone hoặc record delete để replay biết khóa đã bị xóa. Nếu chỉ xóa entry khỏi index nhưng record cũ còn trong segment, rebuild index từ segment có thể làm entity sống lại. Tombstone phải có sequence/version để xác định thứ tự với record trước đó.

Một quy tắc lựa chọn phiên bản:

- Mỗi key có entity version tăng đơn điệu.
- Index chỉ trỏ tới version đã commit mới nhất.
- Replay áp dụng record theo sequence/transaction order.
- Tombstone có version cao hơn phiên bản bị xóa.
- Record cũ chỉ được reclaim sau khi snapshot, backup và reader không còn cần.

Nếu dùng nhiều writer, version check phải được thực hiện dưới lock hoặc bằng một commit protocol tương đương để tránh hai writer cùng phát hành cùng entity version.

## 17. Segment rotation và index entry

Khi segment hiện hành đạt giới hạn kích thước, writer có thể:

1. Dừng append vào segment hiện hành dưới exclusive lock.
2. Force và đóng segment.
3. Ghi metadata rằng segment đã sealed.
4. Tạo segment ID mới và chuyển writer sang segment đó.
5. Tiếp tục append record vào segment mới.

Index entry của các record cũ vẫn trỏ tới segment cũ. Reader có thể mở cả segment sealed lẫn active. Segment sealed nên bất biến để reader không gặp thay đổi nội dung trong lúc đọc.

Nếu segment ID được tái sử dụng, entry cũ có thể trỏ nhầm tới một tệp khác. Vì vậy, segment ID nên duy nhất trong phạm vi kho hoặc phải kèm generation/UUID để phân biệt lần tạo.

## 18. Compaction và di chuyển record

Compaction gom các record còn sống từ nhiều segment vào segment mới, loại bỏ phiên bản cũ và tombstone đã hết thời hạn. Vì offset thay đổi, index cần được xây dựng lại hoặc cập nhật theo generation mới.

Một quy trình an toàn có thể:

1. Chụp generation index và danh sách segment đầu vào.
2. Ghi các record còn sống vào segment mới.
3. Tạo index generation mới trỏ tới offset mới.
4. Force segment và index tạm.
5. Validate toàn bộ entry mới bằng cách đọc lại record, so key và checksum.
6. Publish manifest/generation mới làm điểm chuyển đổi.
7. Chờ reader/backup không còn dùng generation cũ.
8. Xóa segment cũ sau khi retention và lease cho phép.

Không xóa segment cũ ngay sau khi index mới được ghi trong bộ nhớ. Reader có thể vẫn giữ entry cũ hoặc file handle cũ. Dùng immutable generation, lease hoặc grace period để xác định lúc an toàn reclaim.

## 19. Index stale, dangling pointer và rebuild

Một index entry có thể sai theo nhiều cách:

- Segment ID không tồn tại.
- Offset âm hoặc vượt quá file size.
- Record length quá lớn hoặc tràn khi cộng.
- Header không có magic/version hợp lệ.
- Key trong record không khớp key trong index.
- Checksum sai.
- Entry trỏ tới phiên bản cũ trong khi record mới đã commit.
- Entry trỏ tới segment đã bị compaction xóa.

Khi phát hiện lỗi, không nên trả payload như thể lookup thành công. Tùy mức độ, ứng dụng có thể:

- Trả lỗi corruption cho caller và ghi nhận key/segment/offset.
- Đánh dấu shard index cần rebuild.
- Đọc lại từ nguồn dữ liệu chuẩn nếu có.
- Quét segment theo sequence và checksum để dựng lại index.
- Đưa segment hỏng vào quarantine để điều tra, không tự động xóa dữ liệu gốc.

Nếu segment là nguồn chuẩn, rebuild index bằng cách scan record hợp lệ theo thứ tự commit và giữ phiên bản mới nhất của từng key. Nếu segment không có sequence hoặc tombstone rõ ràng, việc xác định phiên bản đúng có thể mơ hồ; định dạng log cần chứa đủ metadata để recovery.

## 20. Hiệu năng lookup và chi phí index

Index giúp tránh quét toàn bộ segment, nhưng bản thân index cũng tiêu tốn bộ nhớ, I/O và chi phí cập nhật:

| Cách tra cứu | Chi phí điển hình | Điểm cần cân nhắc |
|---|---|---|
| Quét tuần tự | Tăng theo tổng byte/record | Đơn giản, phù hợp kho nhỏ hoặc rebuild |
| Hash index trong RAM | Lookup trung bình gần O(1) | Tốn RAM; cần load/rebuild và persist |
| Hash index trên đĩa | Ít I/O ngẫu nhiên nếu thiết kế tốt | Bucket split, overflow và collision |
| B-tree/sorted index | O(log n) và range scan | Cập nhật page, split/merge, recovery phức tạp |
| Sparse index | Tốn ít metadata hơn | Phải scan một đoạn sau khi tìm mốc |
| Sharded index | Giảm contention và footprint mỗi shard | Phân phối key, migration và quản lý shard |

Đo cả read amplification (số byte đọc để lấy một payload), write amplification (số byte ghi thêm để cập nhật index) và cache hit ratio. Một index quá lớn có thể làm cold start chậm; một sparse index quá thưa có thể khiến lookup phải quét nhiều record.

## 21. Kiểm thử ánh xạ key tới segment/offset

Các kiểm thử cần bao gồm cả kết quả lookup và tính hợp lệ của pointer:

| Tình huống | Kết quả mong đợi |
|---|---|
| Key hợp lệ và entry đúng | Đọc đúng payload |
| Hai key có hash trùng | So sánh key đầy đủ, trả đúng record |
| Key có Unicode nhiều byte | Offset và length tính theo byte, đọc lại đúng key |
| Offset âm hoặc length bằng 0 | Từ chối entry |
| Offset + length overflow | Báo index/format corruption |
| End offset vượt file size | Báo EOF hoặc dangling pointer |
| Header magic/version sai | Từ chối record |
| Key trong record khác key index | Đánh dấu index không nhất quán |
| CRC32C sai | Báo corruption, không trả payload |
| Segment không tồn tại | Báo dangling pointer hoặc rebuild |
| Crash sau append trước index | Recovery thêm entry từ record đã commit |
| Index tạm dở dang | Giữ index chính cũ, rebuild hoặc retry |
| Compaction đang chạy | Reader tiếp tục dùng generation còn hiệu lực |
| Tombstone mới hơn record cũ | Lookup trả trạng thái đã xóa |
| Segment ID giả mạo chứa path traversal | Không thể mở tệp ngoài storage root |

Nên có property-based test sinh key, payload, record length và offset ngẫu nhiên trong giới hạn; encode rồi decode phải trả đúng key/payload. Thêm test fuzz cho header length và index entry không tin cậy để xác minh không có cấp phát quá lớn hoặc arithmetic overflow.

## 22. Quan sát và vận hành index

Theo dõi các chỉ số:

- Số entry index và số record trong segment.
- Tỷ lệ lookup hit/miss và số lần fallback scan.
- Số dangling pointer, checksum mismatch và key mismatch.
- Kích thước index theo shard và thời gian load lúc khởi động.
- Số record cũ, tombstone và byte có thể reclaim.
- Thời gian rebuild/compaction và lượng I/O phát sinh.
- Generation hiện hành của segment, index và manifest.
- Số lần reader phải retry do generation đã retire.

Log lỗi nên chứa key đã được che hoặc mã hóa theo chính sách bảo mật, segment ID, offset, record length, generation và transaction ID. Không ghi payload nhạy cảm vào log chẩn đoán.

Chế độ verify/dry-run có thể quét index, đọc record tại từng pointer và báo cáo lỗi mà không sửa dữ liệu. Trước khi rebuild hoặc compact thật, lưu snapshot/backup có thể phục hồi và ghi nhận generation nguồn.

## 23. Checklist thiết kế và đánh giá index

- Quy tắc canonicalization của business key đã được định nghĩa và version hóa?
- Index lưu segment ID, byte offset và record length theo hợp đồng rõ ràng?
- Offset trỏ tới header hay payload; record length gồm những trường nào?
- Record có magic, version, length, key và checksum không?
- Có giới hạn key/payload/record trước khi cấp phát?
- Mọi phép tính offset/end/length có checked arithmetic?
- Reader dùng positional I/O và xử lý partial read/EOF?
- Reader xác minh key trong record khớp key của index?
- Segment ID được chuyển thành path an toàn bên trong trusted root?
- Writer force segment trước khi publish entry index?
- Index và segment có generation/manifest hoặc recovery protocol?
- Tombstone và entity version ngăn record đã xóa sống lại khi rebuild?
- Compaction chờ reader/backup hết dùng generation cũ trước khi xóa segment?
- Có test collision, Unicode, corruption, overflow, crash và multiwriter?
- Có metric cho stale pointer, rebuild và read amplification?

## Kết luận

Ánh xạ khóa nghiệp vụ tới segment và byte offset tạo đường tra cứu trực tiếp mà không cần quét toàn bộ kho. Để ánh xạ đáng tin cậy, hãy tách key khỏi vị trí vật lý, quy định offset theo byte và framing record rõ ràng, lưu segment ID/offset/length/generation trong index, rồi xác minh lại key và checksum khi đọc. Writer cần commit record trong segment trước khi công bố index entry; recovery phải xử lý được record đã append nhưng chưa được index hóa. Khi compaction di chuyển record, hãy publish generation index mới và chỉ xóa segment cũ sau khi reader không còn sử dụng. Index là cấu trúc dẫn xuất cần kiểm tra và có khả năng rebuild, không phải bằng chứng độc lập rằng dữ liệu tại vị trí đó luôn hợp lệ.
