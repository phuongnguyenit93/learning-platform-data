# Phiên bản hóa tiêu đề tệp và cấu trúc bản ghi

Một tệp dữ liệu có thể tồn tại nhiều năm trong khi ứng dụng, schema và cách diễn giải nghiệp vụ liên tục thay đổi. Nếu tệp không tự mô tả phiên bản, chương trình mới có thể đọc nhầm byte cũ; chương trình cũ có thể diễn giải trường mới theo layout sai; một lần nâng cấp bị gián đoạn có thể để lại nửa tệp theo schema cũ và nửa tệp theo schema mới.

Phiên bản hóa cần được thiết kế ngay trong định dạng lưu trữ. Header của tệp cho biết format nào đang được dùng, các record có thể mang schema version riêng, còn manifest/index có phiên bản và generation độc lập. Reader phải kiểm tra version, kích thước và giới hạn trước khi cấp phát bộ nhớ hoặc diễn giải payload. Writer cần có quy trình nâng cấp có thể phục hồi, thường bằng copy-on-write, xác minh tệp mới rồi mới công bố.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên; codec và schema nghiệp vụ là thành phần do ứng dụng cung cấp.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt file format version, record schema version, manifest version và index version.
- Thiết kế header có magic bytes, version, header length, flags, generation và checksum.
- Thiết kế record framing có length, type, schema version và payload.
- Chọn byte order, encoding và biểu diễn số ổn định giữa các nền tảng.
- Kiểm tra version và kích thước trước khi parse hoặc cấp phát bộ nhớ.
- Hỗ trợ field mới, field không biết, enum mới và record version cũ.
- Xác định chính sách tương thích đọc/ghi và nâng cấp schema.
- Thực hiện migration bằng tệp tạm, force, validation và atomic publication.
- Phục hồi khi migration bị dừng giữa chừng.
- Xây dựng bộ kiểm thử tương thích và kiểm thử dữ liệu hỏng.

## 1. Vì sao phải phiên bản hóa định dạng tệp?

Giả sử phiên bản đầu của ứng dụng lưu record khách hàng theo thứ tự byte:

~~~text
customerId | nameLength | nameBytes | active
~~~

Một phiên bản sau cần thêm email và thời điểm cập nhật:

~~~text
customerId | nameLength | nameBytes | emailLength | emailBytes
           | active | updatedAt
~~~

Nếu reader cũ tiếp tục đọc byte theo layout cũ, nó có thể hiểu `emailLength` là `active`, hoặc đọc nhầm byte email thành trường kế tiếp. File vẫn tồn tại, kích thước có thể hợp lệ, nhưng ý nghĩa dữ liệu đã bị diễn giải sai.

Một định dạng bền vững cần trả lời ngay từ header:

- Đây có phải đúng loại tệp mà reader mong đợi không?
- Tệp được tạo theo format version nào?
- Header dài bao nhiêu byte và có extension nào?
- Payload dùng byte order và encoding nào?
- Tệp thuộc generation nào?
- Có bao nhiêu record hoặc record framing được tổ chức ra sao?
- Header/payload có checksum hay integrity metadata nào?

Mỗi record cũng có thể cần schema version riêng, nhất là khi một file log chứa record được ghi ở nhiều thời điểm hoặc khi migration được thực hiện dần.

## 2. Phân biệt các loại version

Không dùng một trường `version` chung cho mọi thứ. Các version sau có vòng đời và mục đích khác nhau:

| Loại version | Mô tả | Ví dụ |
|---|---|---|
| File format version | Cách diễn giải byte ở cấp tệp: header, framing, byte order, checksum placement | `formatMajor=2`, `formatMinor=1`. |
| Record schema version | Cách diễn giải payload của một loại record | `customerSchema=4`. |
| Manifest version | Cấu trúc metadata liệt kê tệp/generation | `manifestVersion=3`. |
| Index format version | Layout và thuật toán lưu index | `indexFormatVersion=5`. |
| Build algorithm version | Quy tắc normalize hoặc tạo index | `normalizerVersion=2`. |
| Application version | Phiên bản phần mềm triển khai | `appVersion=7.8.0`. |
| Generation | Một snapshot/generation dữ liệu đã công bố | `generation=120`. |

Ứng dụng phiên bản `7.8.0` có thể đọc file format major 1, record schema 2 và manifest version 3. Không suy ra file format version từ application version hoặc tên thư mục.

### Khi nào tăng file format version?

Tăng file format version khi thay đổi cách đọc byte ở cấp tệp, ví dụ:

- Đổi byte order.
- Thay đổi vị trí hoặc kích thước các trường header cố định.
- Thay đổi cách framing record.
- Thay đổi vị trí checksum hoặc cách tính checksum.
- Thay đổi cách nén/mã hóa khiến reader cũ không thể xác định ranh giới payload.

### Khi nào tăng record schema version?

Tăng record schema version khi payload của một loại record thay đổi, ví dụ:

- Thêm field tùy chọn.
- Thêm field bắt buộc có default/migration rule.
- Đổi cách biểu diễn timestamp hoặc decimal.
- Thay đổi semantics của field.
- Loại bỏ field sau một giai đoạn deprecation.

Một thay đổi payload không nhất thiết cần thay file format nếu framing vẫn giữ nguyên và record schema version đã mô tả đủ khác biệt.

## 3. Thiết kế header tự mô tả

Header thường chứa magic bytes để nhận diện loại tệp, version, chiều dài header và metadata cần thiết để kiểm tra trước khi đọc record.

Ví dụ một header có prefix cố định 36 byte và kích thước tối thiểu 40 byte, dùng big-endian:

| Offset | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 8 byte | Magic | Nhận diện loại tệp, ví dụ `FPSTORE1`. |
| 8 | 2 byte | Format major | Version không tương thích. |
| 10 | 2 byte | Format minor | Thay đổi tương thích theo quy ước. |
| 12 | 4 byte | Header length | Tổng chiều dài header, gồm extension và checksum. |
| 16 | 4 byte | Flags | Bit nén, mã hóa hoặc capability được định nghĩa. |
| 20 | 8 byte | Generation | Generation dữ liệu. |
| 28 | 8 byte | Record count | Số record, nếu format yêu cầu khai báo trước. |
| 36 hoặc sau extension | 4 byte | Header CRC32C | Nằm ở cuối header; nếu không có extension thì bắt đầu tại offset 36. |

Đây là một layout ví dụ, không phải chuẩn chung. Khi đã phát hành, không đổi offset hoặc ý nghĩa trường trong cùng một major version.

### Magic bytes

Magic bytes giúp phân biệt file dữ liệu với file văn bản, file index hoặc file thuộc ứng dụng khác. Chọn chuỗi đủ đặc trưng, cố định độ dài và không phụ thuộc encoding mặc định.

Reader phải từ chối magic không khớp. Không cố parse một file không rõ loại chỉ vì vài byte đầu tình cờ giống một giá trị hợp lệ.

### Major và minor

Một quy ước phổ biến:

- Major thay đổi khi reader cũ không thể diễn giải format mới một cách an toàn.
- Minor thay đổi khi bổ sung capability tương thích, chẳng hạn extension tùy chọn mà reader cũ có thể bỏ qua.

Quy ước này chỉ đúng nếu reader thực sự biết cách bỏ qua extension chưa biết. Nếu minor mới thêm một flag bắt buộc mà reader cũ không hiểu, reader cũ phải từ chối thay vì tiếp tục như thể không có flag.

### Header length và extension

Header length cho phép mở rộng header mà không phải đổi vị trí phần record đầu tiên theo một hằng số cố định. Reader:

1. Đọc phần prefix cố định đủ để biết header length.
2. Kiểm tra header length nằm trong khoảng cho phép.
3. Đọc phần header còn lại.
4. Kiểm tra checksum và các extension.
5. Chỉ sau đó mới tính offset record đầu tiên.

Extension nên có ID/type và length để reader có thể bỏ qua extension tùy chọn chưa biết. Extension có cờ critical/required mà reader không hỗ trợ phải khiến file bị từ chối.

## 4. Kiểm tra header bằng Java NIO

Ví dụ sau đọc header cố định, xác minh magic và kiểm tra giới hạn chiều dài trước khi cấp phát buffer header đầy đủ:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class FileHeader {
    static final int FIXED_PREFIX_SIZE = 36;
    static final int MIN_HEADER_SIZE = 40;
    static final int MAX_HEADER_SIZE = 64 * 1024;
    static final byte[] MAGIC =
            "FPSTORE1".getBytes(StandardCharsets.US_ASCII);

    final int major;
    final int minor;
    final int headerLength;
    final long flags;
    final long generation;
    final long recordCount;

    FileHeader(int major, int minor, int headerLength,
               long flags, long generation, long recordCount) {
        this.major = major;
        this.minor = minor;
        this.headerLength = headerLength;
        this.flags = flags;
        this.generation = generation;
        this.recordCount = recordCount;
    }
}

void readFully(FileChannel channel, ByteBuffer target, long position)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target, position);
        if (count < 0) {
            throw new EOFException("Truncated file");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        position += count;
    }
}

FileHeader readHeader(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        if (channel.size() < FileHeader.MIN_HEADER_SIZE) {
            throw new IOException("File is shorter than the minimum header");
        }

        ByteBuffer fixed = ByteBuffer.allocate(FileHeader.FIXED_PREFIX_SIZE)
                .order(ByteOrder.BIG_ENDIAN);
        readFully(channel, fixed, 0);
        fixed.flip();

        byte[] magic = new byte[8];
        fixed.get(magic);
        if (!java.util.Arrays.equals(magic, FileHeader.MAGIC)) {
            throw new IOException("Unrecognized file magic");
        }

        int major = Short.toUnsignedInt(fixed.getShort());
        int minor = Short.toUnsignedInt(fixed.getShort());
        long headerLengthValue = Integer.toUnsignedLong(fixed.getInt());
        long flags = Integer.toUnsignedLong(fixed.getInt());
        long generation = fixed.getLong();
        long recordCount = fixed.getLong();

        if (headerLengthValue < FileHeader.MIN_HEADER_SIZE
                || headerLengthValue > FileHeader.MAX_HEADER_SIZE) {
            throw new IOException("Invalid header length");
        }
        if (generation < 0 || recordCount < 0) {
            throw new IOException("Negative generation or record count");
        }

        int headerLength = Math.toIntExact(headerLengthValue);
        if (channel.size() < headerLength) {
            throw new EOFException("Truncated extended header");
        }

        ByteBuffer complete = ByteBuffer.allocate(headerLength);
        readFully(channel, complete, 0);
        byte[] headerBytes = complete.array();

        int expectedHeaderCrc = ByteBuffer.wrap(
                headerBytes, headerLength - Integer.BYTES, Integer.BYTES)
                .order(ByteOrder.BIG_ENDIAN).getInt();
        verifyHeaderCrc(headerBytes, expectedHeaderCrc);
        validateHeaderExtensions(headerBytes,
                FileHeader.FIXED_PREFIX_SIZE, headerLength - Integer.BYTES);

        return new FileHeader(major, minor, headerLength,
                flags, generation, recordCount);
    }
}
~~~

`verifyHeaderCrc` tính CRC32C trên toàn bộ header trừ 4 byte checksum cuối; `validateHeaderExtensions` đọc TLV từ offset 36 đến ngay trước checksum. Đây là helper do ứng dụng cài đặt theo format đã công bố. Không được bỏ qua checksum chỉ vì chưa triển khai helper.

Ví dụ triển khai checksum:

~~~java
import java.io.IOException;
import java.util.zip.CRC32C;

void verifyHeaderCrc(byte[] headerBytes, int expectedCrc)
        throws IOException {
    if (headerBytes.length < FileHeader.MIN_HEADER_SIZE) {
        throw new IOException("Header is too short for CRC32C");
    }

    CRC32C crc = new CRC32C();
    crc.update(headerBytes, 0, headerBytes.length - Integer.BYTES);
    long expectedUnsigned = Integer.toUnsignedLong(expectedCrc);
    if (crc.getValue() != expectedUnsigned) {
        throw new IOException("Header CRC32C mismatch");
    }
}
~~~

CRC được lưu dưới dạng unsigned 32-bit trong 4 byte cuối theo big-endian. `CRC32C` có trong Java 9 trở lên. Với record, áp dụng cùng nguyên tắc trên byte envelope và payload, bỏ qua 4 byte checksum cuối của record.

`readFully` dùng positional read để không phụ thuộc vị trí hiện tại của channel. Với regular file, thao tác đọc có dữ liệu thường tiến triển; nếu provider trả 0 trong khi buffer còn byte cần đọc, ví dụ chọn báo lỗi thay vì quay vòng vô hạn.

## 5. Kiểm tra version trước khi parse payload

Sau khi header được xác minh:

1. Kiểm tra `major` có nằm trong tập reader hỗ trợ không.
2. Kiểm tra `minor` và flags có capability bắt buộc nào chưa được hỗ trợ không.
3. Xác định byte order, compression và encryption mode.
4. Xác định record framing.
5. Chỉ sau đó mới đọc record đầu tiên.

Ví dụ chính sách:

~~~java
void requireSupportedFormat(FileHeader header) throws IOException {
    if (header.major != 1) {
        throw new IOException("Unsupported file format major: " + header.major);
    }
    if (header.minor > 2) {
        // Chỉ chấp nhận minor mới hơn nếu contract cho phép bỏ qua
        // mọi extension/flag của minor đó.
        throw new IOException("Unsupported file format minor: " + header.minor);
    }
}
~~~

Đoạn code chọn chính sách strict: từ chối minor mới hơn. Một reader khác có thể chấp nhận minor mới nếu format bảo đảm các thay đổi minor luôn additive và reader có thể bỏ qua extension chưa biết. Quyết định cần được ghi rõ trong compatibility contract, không nên dựa trên suy đoán rằng minor luôn an toàn.

Không parse payload rồi mới phát hiện major không hỗ trợ. Khi format không tương thích, reader nên từ chối sớm và giữ nguyên file để migration hoặc công cụ phiên bản phù hợp xử lý.

## 6. Thiết kế record framing

Một file có nhiều record cần cách xác định ranh giới record để reader có thể:

- Đọc tuần tự.
- Bỏ qua record type chưa biết nếu được phép.
- Phát hiện record bị cắt.
- Kiểm tra length trước khi cấp phát.
- Khôi phục đến record cuối hợp lệ nếu format có quy tắc tail recovery.

Một envelope ví dụ:

~~~text
+----------------------+-------------------------------+
| recordLength (4 B)   | Số byte sau trường length     |
+----------------------+-------------------------------+
| recordType (2 B)     | Loại record                    |
| schemaVersion (2 B)  | Version payload                |
| flags (4 B)          | Critical/compression/etc.      |
| recordId (16 B)      | ID ổn định                     |
| payload (...)        | Dữ liệu theo schema            |
| recordCRC32C (4 B)  | Checksum envelope/payload      |
+----------------------+-------------------------------+
~~~

Quy ước trong ví dụ:

- `recordLength` không bao gồm chính 4 byte length prefix.
- Record tối thiểu phải đủ các trường cố định và checksum.
- Payload length được suy ra từ recordLength sau khi trừ envelope cố định.
- Tất cả số nhiều byte dùng big-endian.
- `recordType` và `schemaVersion` là unsigned 16-bit.
- `flags` là bit field unsigned 32-bit.
- `recordCRC32C` tính trên byte từ `recordType` đến hết payload; không bao gồm length prefix và chính trường checksum.

Không thay đổi định nghĩa length giữa các version nếu không tăng file format major hoặc có cơ chế framing version hóa riêng.

## 7. Kiểm tra length và offset an toàn

Length trong file là dữ liệu không tin cậy. Nếu dùng trực tiếp để cấp phát:

~~~java
byte[] payload = new byte[recordLength];
~~~

một file hỏng có thể yêu cầu cấp phát hàng gigabyte hoặc gây `OutOfMemoryError`. Trước khi cấp phát, cần kiểm tra:

- Record length không âm theo cách biểu diễn đã chọn.
- Length không nhỏ hơn envelope tối thiểu.
- Length không vượt `MAX_RECORD_SIZE`.
- `recordStart + prefixSize + recordLength` không overflow.
- End offset không vượt file size/snapshot boundary.
- Payload length không âm sau khi trừ header và checksum.
- Record count không vượt giới hạn manifest hoặc cấu hình.

Ví dụ:

~~~java
long checkedRecordEnd(long recordStart, long recordLength,
                      long fileSize, long maxRecordSize)
        throws IOException {
    if (recordStart < 0 || fileSize < 0
            || recordLength < 0 || recordLength > maxRecordSize) {
        throw new IOException("Record length is outside the allowed range");
    }

    final long end;
    try {
        end = Math.addExact(recordStart,
                Math.addExact(Integer.BYTES, recordLength));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }

    if (end > fileSize) {
        throw new EOFException("Record extends beyond end of file");
    }
    return end;
}
~~~

`MAX_RECORD_SIZE` nên đến từ cấu hình/format contract có giới hạn hợp lý. Không dùng `fileSize` làm giới hạn duy nhất: một file có thể rất lớn nhưng một record đơn lẻ vẫn vượt khả năng xử lý của ứng dụng.

Nếu offset được tính từ `recordIndex * recordSize`, dùng `Math.multiplyExact` và `Math.addExact`. Không để phép nhân long overflow rồi tạo offset âm hoặc trỏ nhầm vùng file.

Với envelope ở phần trước, phần thân record tối thiểu có 24 byte metadata cố định và 4 byte checksum. Reader phải kiểm tra length trước khi đọc metadata hoặc payload:

~~~java
long readRecordBodyLength(FileChannel channel, long recordStart,
                          long fileSize, long maxRecordSize)
        throws IOException {
    if (recordStart < 0 || maxRecordSize < 28) {
        throw new IOException("Invalid record offset or configured record limit");
    }
    ByteBuffer prefix = ByteBuffer.allocate(Integer.BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    readFully(channel, prefix, recordStart);
    prefix.flip();

    long recordLength = Integer.toUnsignedLong(prefix.getInt());
    long minimumBody = 24L + Integer.BYTES;
    if (recordLength < minimumBody) {
        throw new IOException("Record is shorter than its envelope");
    }

    long end = checkedRecordEnd(recordStart, recordLength,
            fileSize, maxRecordSize);
    return end - recordStart - Integer.BYTES;
}
~~~

Giá trị trả về là số byte trong record body sau length prefix. Sau đó reader có thể đọc 24 byte metadata cố định, tính payload length bằng `bodyLength - 24 - 4`, rồi đọc payload và checksum. Kiểm tra checksum trước khi chuyển payload thành object nghiệp vụ. Trong triển khai thực tế, cần giới hạn cả payload length và tổng record count.

## 8. Version hóa payload theo record

Một file append-only có thể chứa nhiều schema version:

~~~text
File format major=1
  record 1: type=CUSTOMER, schema=1
  record 2: type=ORDER,    schema=2
  record 3: type=CUSTOMER, schema=3
  record 4: type=ORDER,    schema=2
~~~

Reader chọn parser dựa trên cặp `(recordType, schemaVersion)`, không dựa vào version của ứng dụng hiện tại.

Ưu điểm:

- Có thể nâng cấp từng record khi được ghi lại.
- Không cần rewrite toàn bộ journal chỉ để thêm một field.
- Reader có thể đọc dữ liệu cũ và mới trong cùng file.
- Migration có thể tiến hành dần nếu semantics cho phép.

Nhược điểm:

- Reader phải giữ parser cho các schema version còn tồn tại.
- Index/rebuild phải xử lý nhiều schema.
- Nếu version cũ bị bỏ hỗ trợ, cần migration/retention policy rõ.
- Không thể suy ra schema chỉ từ record length vì field có thể có kích thước thay đổi.

Với snapshot compacted, có thể yêu cầu mọi record được nâng lên một schema version chuẩn trước khi publish generation mới.

## 9. Field ID và TLV để mở rộng payload

Nếu payload là chuỗi field tuần tự không có tag, thêm field ở giữa có thể làm reader cũ đọc sai tất cả field phía sau. Một giải pháp là dùng TLV (Type-Length-Value):

~~~text
fieldId (2 B) | wireType (1 B) | flags (1 B) | length (4 B) | value (...)
~~~

Mỗi field có ID ổn định. Reader đọc length rồi nhảy qua field chưa biết nếu field đó là optional. Nếu cờ critical được bật mà reader không hiểu, nó phải từ chối record.

Ví dụ:

~~~text
1: CUSTOMER_ID (required)
2: DISPLAY_NAME (required)
3: EMAIL (optional)
4: UPDATED_AT_EPOCH_MILLIS (optional)
5: LOCALE (optional)
~~~

Quy tắc tiến hóa:

- Không tái sử dụng field ID đã phát hành.
- Không đổi wire type của một field ID hiện hữu.
- Thêm field mới dưới ID mới.
- Reader cũ chỉ bỏ qua field không critical.
- Reader mới cung cấp default khi field optional vắng mặt.
- Field required mới cần migration/default rõ ràng trước khi writer phát hành.
- Không đổi semantics mà vẫn giữ cùng field ID; tạo field mới hoặc schema version mới.

TLV không tự giải quyết mọi tương thích. Nếu field mới làm thay đổi bất biến nghiệp vụ hoặc reader cũ không thể xử lý đúng, nó phải được đánh dấu critical hoặc yêu cầu version mới.

## 10. Unknown fields và round-trip preservation

Reader cũ có thể gặp field mà nó không hiểu. Có hai chính sách:

### Bỏ qua khi đọc

Reader dùng các field đã biết và bỏ qua optional field chưa biết theo length. Phù hợp khi reader chỉ cần hiển thị hoặc xử lý một phần dữ liệu.

### Giữ lại khi ghi lại

Nếu reader cũ đọc rồi ghi lại record, việc bỏ các field chưa biết có thể làm mất dữ liệu được tạo bởi phiên bản mới hơn. Nếu ứng dụng cần round-trip preservation, nó phải giữ nguyên byte của unknown fields hoặc giữ raw extension và ghi lại chúng.

Ví dụ: công cụ sửa `displayName` nhưng không hiểu `riskAttributes` mới. Nếu nó serialize lại chỉ các field đã biết, `riskAttributes` bị xóa dù người dùng không yêu cầu.

Chọn chính sách theo use case:

- Read-only tooling có thể bỏ qua optional field.
- Read-modify-write tooling nên giữ unknown fields hoặc từ chối sửa nếu không thể bảo toàn.
- Writer chuẩn có thể migrate record sang schema mới và loại bỏ field đã deprecated theo migration plan.

## 11. Enum và giá trị mới

Enum cũng cần quy tắc tương thích. Giả sử status ban đầu:

~~~text
0 = NEW
1 = PAID
2 = CANCELLED
~~~

Phiên bản mới thêm:

~~~text
3 = REFUNDED
~~~

Reader cũ không nên ép giá trị 3 thành `NEW` hoặc `null` rồi tiếp tục ghi. Cách an toàn:

- Giữ numeric enum value chưa biết nếu cần round-trip.
- Từ chối thao tác nghiệp vụ yêu cầu hiểu semantics của giá trị mới.
- Có fallback display riêng nếu chỉ hiển thị.
- Không tái sử dụng numeric code đã phát hành.
- Đánh dấu enum/field critical nếu không hiểu sẽ làm sai nghiệp vụ.

`Enum.valueOf()` của Java ném `IllegalArgumentException` với tên chưa biết. Với định dạng lưu trữ, có thể parse thành wrapper giữ cả raw code và known value thay vì làm mất code.

## 12. Encoding và byte order phải tường minh

Không dùng charset mặc định của máy:

~~~java
byte[] bytes = text.getBytes();
~~~

Encoding mặc định có thể khác giữa môi trường. Dùng UTF-8 tường minh:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String text = new String(bytes, StandardCharsets.UTF_8);
~~~

Với `ByteBuffer`, đặt byte order rõ ràng:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(64)
        .order(ByteOrder.BIG_ENDIAN);
~~~

Không dựa vào byte order mặc định của code hoặc máy. Ghi byte order trong format specification và giữ ổn định trong cùng format major.

Các quy ước khác:

- String nên có length prefix theo byte, không theo số ký tự Java.
- Kiểm tra length trước khi tạo String.
- Không dùng locale mặc định để format số/ngày.
- Timestamp nên có đơn vị và timezone rõ, ví dụ epoch milliseconds UTC.
- Decimal nghiệp vụ cần biểu diễn chính xác, ví dụ integer minor units hoặc decimal string canonical.
- Phân biệt field không có, field null và field rỗng nếu nghiệp vụ cần.
- Boolean chỉ dùng giá trị byte đã định nghĩa, ví dụ 0/1; từ chối giá trị khác.

## 13. Flags, compression và encryption

Header flags có thể mô tả capability:

~~~text
bit 0: payload compressed
bit 1: payload encrypted
bit 2: record checksums enabled
bit 3: unknown extension is critical
~~~

Chỉ định nghĩa bit theo một registry cố định. Bit chưa biết phải có quy tắc:

- Bit optional: reader có thể bỏ qua nếu semantics không ảnh hưởng cách parse phần còn lại.
- Bit critical: reader không hỗ trợ phải từ chối.

Nếu payload nén, cần xác định codec ID, compressed length, uncompressed length và giới hạn giải nén. Không tin uncompressed length trong file; kiểm tra giới hạn để tránh decompression bomb.

Nếu payload mã hóa, header cần mô tả algorithm/key identifier/nonce format theo protocol. Không lưu secret key trong file. Integrity/authentication tag phải được xác minh trước khi dùng plaintext. CRC phát hiện lỗi ngẫu nhiên, không chống sửa đổi có chủ đích; dùng AEAD hoặc MAC/chữ ký khi cần xác thực.

## 14. Chính sách tương thích đọc và ghi

Tương thích cần được định nghĩa theo cặp reader/writer:

| Reader | File cũ | File mới additive | File major mới |
|---|---|---|---|
| Reader cũ | Đọc nếu còn parser | Chỉ đọc an toàn nếu có thể bỏ qua extension/field mới và semantics không đổi | Từ chối. |
| Reader mới | Đọc qua parser cũ hoặc migration | Đọc theo version mới | Đọc nếu có parser và policy hỗ trợ. |
| Writer cũ | Có thể ghi format cũ | Không được ghi đè file mới nếu không bảo toàn field mới | Không ghi được. |
| Writer mới | Có thể đọc và nâng cấp | Ghi schema mới theo policy | Chỉ phát hành khi toàn bộ reader/consumer đã hỗ trợ. |

Đặc biệt, reader cũ có thể đọc được file mới nhưng writer cũ vẫn có thể phá dữ liệu nếu serialize lại và làm mất unknown fields. Vì vậy, **read compatibility không tự động kéo theo write compatibility**.

### Rolling upgrade

Khi nhiều instance chạy các phiên bản khác nhau:

1. Nâng cấp reader trước để mọi instance hiểu format/schema sắp phát hành.
2. Xác minh không còn writer cũ có thể ghi format cũ hoặc làm mất field mới.
3. Bật feature flag để writer mới phát hành field/format mới.
4. Theo dõi tỷ lệ file/schema version.
5. Chỉ loại bỏ parser cũ sau khi migration và retention window hoàn tất.

Nếu không thể bảo đảm mọi reader tương thích, tạo generation mới trong khi vẫn giữ generation cũ để rollback.

## 15. Migration schema: đọc cũ, ghi mới

Có ba chiến lược thường gặp:

### Read-old, write-new

Reader hỗ trợ schema cũ và mới. Khi một record cũ được cập nhật, writer ghi lại nó theo schema mới. Phù hợp khi dữ liệu được truy cập dần và không cần migrate toàn bộ ngay.

### Background migration

Một job đọc record cũ, chuyển đổi sang schema mới, ghi vào staging và xác minh. Job có checkpoint để tiếp tục sau crash. Reader có thể đọc cả hai schema trong thời gian migration.

### Full generation rewrite

Tạo generation mới chứa toàn bộ dữ liệu đã chuyển schema, kiểm tra count/checksum/invariants rồi công bố pointer. Generation cũ được giữ theo retention để rollback.

Không thay đổi byte trong tệp active tại chỗ nếu migration có thể bị dừng giữa chừng. Copy-on-write giúp giữ bản cũ nguyên vẹn cho đến khi bản mới đã hoàn tất.

## 16. Quy trình migration an toàn bằng copy-on-write

~~~text
Generation cũ (G)
       |
       v
Đọc và parse theo version cũ
       |
       v
Chuyển đổi record sang schema mới
       |
       v
Ghi generation mới (G+1)
       |
       v
Force payload và manifest
       |
       v
Validate checksum/count/invariants
       |
       v
Atomic publish CURRENT -> G+1
       |
       v
Giữ G theo retention/rollback policy
~~~

Các bước:

1. Lấy migration lock hoặc xác nhận chỉ có một migration owner.
2. Pin source generation bất biến.
3. Tạo staging/generation mới trên cùng filesystem với vùng publish.
4. Đọc từng record theo schema version của nó.
5. Chuyển đổi bằng hàm migration có version rõ ràng.
6. Ghi record mới, force theo durability contract.
7. Dựng lại index từ record mới; không copy index cũ nếu layout/semantics đã đổi.
8. Ghi manifest mới với format/schema/index version và checksum.
9. Validate toàn generation.
10. Ghi và force pointer tạm.
11. Atomic move pointer sang `CURRENT`.
12. Ghi migration completion evidence; giữ generation cũ đủ lâu.

Nếu crash trước bước 11, `CURRENT` vẫn trỏ generation cũ. Generation mới chưa publish có thể được xác minh để tiếp tục hoặc dọn theo policy. Nếu crash sau bước 11, startup đọc pointer, xác minh generation mới rồi tiếp tục. Không chọn generation lớn nhất chỉ dựa trên tên thư mục.

## 17. Migration function cần xác định và có thể kiểm thử

Một migration nên là hàm chuyển đổi rõ ràng:

~~~java
CustomerV1 migrateV1ToV2(CustomerV1 oldRecord) {
    return new CustomerV1(
            oldRecord.id(),
            oldRecord.name(),
            null,                 // email chưa có trong schema cũ
            oldRecord.active(),
            2                     // schema version mới
    );
}
~~~

Ví dụ trên chỉ minh họa ý tưởng. Quy tắc default `email=null` phải được nghiệp vụ chấp nhận. Nếu email là bắt buộc, migration cần lấy từ nguồn đáng tin cậy khác hoặc đưa record vào trạng thái cần xử lý; không tự tạo giá trị giả.

Migration nên có:

- Input schema version và output schema version.
- Rule cho field thiếu/null/default.
- Rule chuẩn hóa dữ liệu và xử lý giá trị lỗi.
- Cách giữ unknown fields nếu cần.
- Counter cho migrated/skipped/rejected records.
- Checkpoint để tiếp tục sau crash.
- Version của chính migration algorithm.
- Kiểm tra idempotency hoặc generation staging riêng để tránh ghi đè lẫn nhau.

Tránh migration phụ thuộc thời gian hiện tại, locale máy hoặc thứ tự duyệt thư mục không ổn định. Nếu phải dùng dữ liệu ngoài, ghi lại snapshot/version của nguồn đó để cùng input tạo cùng kết quả.

## 18. Không thay đổi semantics âm thầm

Một field có thể giữ cùng kiểu byte nhưng thay đổi ý nghĩa:

- `amount` từ đơn vị đồng sang đơn vị nghìn đồng.
- `createdAt` từ local time sang UTC.
- `status=2` từ CANCELLED sang REFUNDED.
- `path` từ đường dẫn tương đối sang đường dẫn tuyệt đối.

Reader vẫn parse được nhưng hiểu sai nghiệp vụ. Đây là thay đổi schema/semantics cần version hóa và migration, không phải thay đổi nhỏ vì kích thước field không đổi.

Đối với tiền, ghi rõ currency và scale. Đối với timestamp, ghi rõ epoch unit/timezone. Đối với path, ghi rõ root và quy tắc resolve. Đối với enum, không tái sử dụng code.

## 19. Version hóa file append-only và record log

Append-only log thường giữ record từ nhiều phiên bản writer. Một cách làm:

- Header file mô tả framing version và byte order.
- Mỗi record chứa type, schema version, sequence, payload length và checksum.
- Reader dispatch parser theo record type + schema version.
- Unknown optional record type có thể skip theo length.
- Unknown critical record type làm reader từ chối recovery nếu bỏ qua sẽ thay đổi trạng thái.

Nếu record length hoặc checksum không hợp lệ:

- Với tail bị cắt do crash, có thể dừng tại record cuối hợp lệ theo recovery contract.
- Với corruption giữa log, không tự bỏ qua và tiếp tục như không có gì; cần checkpoint/backup hoặc xử lý sự cố.
- Không diễn giải byte tail dở dang thành một record commit.

Record framing cần có sequence và transaction ID để recovery phát hiện duplicate, gap và record thuộc transaction nào.

## 20. Manifest và index cũng cần version riêng

Không chỉ record payload cần version. Manifest có thể thay cấu trúc khi thêm checksum algorithm, partition list hoặc generation predecessor. Index có thể thay layout khi đổi comparator, normalization hay offset encoding.

Manifest ví dụ:

~~~json
{
  "manifestVersion": 3,
  "fileFormatMajor": 1,
  "generation": 120,
  "recordSchemaVersions": {
    "CUSTOMER": [2, 3],
    "ORDER": [4]
  },
  "indexes": [
    {
      "name": "by-customer",
      "formatVersion": 5,
      "buildAlgorithmVersion": 2,
      "sourceGeneration": 120
    }
  ]
}
~~~

Reader phải kiểm tra manifest version trước khi parse các trường mới. Nếu manifest không hiểu được, không tự đoán layout từ tên field. Index version không khớp source generation thì cần rebuild hoặc migration; không được ghép index từ generation khác chỉ vì file tồn tại.

## 21. Kiểm thử tương thích version

Một ma trận kiểm thử nên bao gồm:

| Dữ liệu | Reader cũ | Reader mới | Writer cũ | Writer mới |
|---|---|---|---|---|
| File version cũ | Đọc đúng | Đọc hoặc migrate | Ghi theo schema cũ | Đọc và nâng cấp. |
| File mới chỉ có field optional | Theo policy bỏ qua | Đọc đủ field | Không được làm mất field khi rewrite | Ghi schema mới. |
| File major mới | Từ chối rõ ràng | Đọc nếu hỗ trợ | Không ghi | Ghi nếu format được chọn. |
| Unknown critical field | Từ chối | Từ chối nếu chưa hỗ trợ | Không rewrite mù | Xử lý theo schema. |
| Unknown optional field | Skip hoặc preserve | Đọc theo parser | Preserve nếu round-trip | Giữ theo policy. |
| File bị cắt/CRC sai | Báo corruption/truncated | Báo corruption/truncated | Không ghi đè tự động | Recovery/migration có kiểm soát. |

### Golden files

Giữ một tập file mẫu được tạo bởi từng phiên bản writer đã phát hành. Test reader mới với tất cả golden files còn nằm trong retention/support window. Không chỉ test file được tạo bởi code hiện tại vì test đó không phát hiện regression tương thích ngược.

### Property và corruption tests

- Thay đổi từng byte header và xác minh checksum/magic/version được phát hiện.
- Cắt file tại mọi offset quan trọng.
- Đặt header length, record length và count vượt giới hạn.
- Tạo offset gây overflow.
- Thêm field unknown optional/critical.
- Đổi enum code thành giá trị chưa biết.
- Tạo string UTF-8 lỗi hoặc length không khớp.
- Tạo record có schema version chưa hỗ trợ.
- Chạy migration hai lần và xác minh kết quả ổn định theo transaction/generation.
- Dừng migration trước và sau publication rồi chạy recovery.

Fuzz parser với input không tin cậy, nhưng giới hạn thời gian và bộ nhớ. Parser phải từ chối dữ liệu lỗi bằng exception có kiểm soát, không treo hoặc cấp phát không giới hạn.

## 22. Các lỗi thường gặp

### Chỉ lưu application version

Application version không mô tả chính xác layout byte. Ghi file format và schema version riêng.

### Thay đổi field mà không tăng schema version

Reader cũ có thể parse thành công nhưng hiểu sai semantics. Tăng schema version hoặc tạo field ID mới.

### Dùng charset/byte order mặc định

File có thể khác nhau giữa máy. Ghi UTF-8 và byte order rõ ràng.

### Tin length từ file

Length hỏng có thể gây OOM hoặc đọc vượt file. Kiểm tra giới hạn và overflow trước khi cấp phát.

### Tái sử dụng field ID hoặc enum code

Reader cũ có thể hiểu giá trị mới theo ý nghĩa cũ. Không tái sử dụng identifier đã phát hành.

### Bỏ unknown field rồi ghi lại record

Tool cũ có thể xóa dữ liệu do writer mới tạo. Preserve unknown fields hoặc từ chối write.

### Migration trực tiếp trên file active

Crash có thể để record cũ và mới trộn lẫn. Dùng staging/generation và atomic publication.

### Chỉ kiểm tra parse thành công

Parse được không chứng minh checksum, reference hoặc business invariants đúng. Chạy validation đầy đủ trước publication.

### Xóa parser cũ quá sớm

Backup cũ có thể vẫn cần restore. Giữ reader/migration path cho mọi version trong retention window.

## 23. Quy trình thiết kế

1. Liệt kê các loại file và record, xác định version nào thuộc format, schema, manifest và index.
2. Định nghĩa magic, byte order, encoding, header length, flags và checksum.
3. Định nghĩa record framing, length bounds, type ID và schema version.
4. Đặt quy tắc field ID, unknown field, enum và default.
5. Viết compatibility matrix cho reader/writer và rolling upgrade.
6. Cài parser kiểm tra header/length/version trước khi đọc payload.
7. Viết migration function có input/output version và rule xác định.
8. Migration bằng staging/copy-on-write; force và validate trước publication.
9. Giữ generation cũ và parser cũ theo retention/rollback policy.
10. Duy trì golden files, corruption tests và fault injection cho migration.

## Bài tập thực hành

Thiết kế định dạng file khách hàng với header có magic 8 byte, format major/minor, header length, flags, generation, record count và CRC32C. Mỗi record có length prefix, record type, schema version, flags, ID và payload. Quy định big-endian, UTF-8 và giới hạn header/record tối đa.

Viết parser Java dùng `FileChannel` và `ByteBuffer`. Parser phải xác minh magic, version, header length, checksum, record length và offset overflow trước khi parse payload. Tạo các file mẫu của schema version 1, 2 và 3; xác minh reader mới đọc được các version được hỗ trợ và từ chối version không tương thích.

Tiếp theo, thêm field email và updatedAt bằng TLV với field ID mới. Thử unknown optional field, unknown critical field, enum code chưa biết và một reader cũ đọc rồi ghi lại record. Xác minh dữ liệu unknown được preserve hoặc thao tác write bị từ chối.

Cuối cùng, triển khai migration generation từ schema cũ sang schema mới: pin source generation, chuyển đổi record, ghi/force payload, dựng index, ghi manifest, kiểm tra checksum/count/invariants rồi atomic publish pointer. Chèn crash trước và sau publication, chạy recovery và chứng minh generation cũ vẫn nguyên vẹn khi migration chưa commit.
