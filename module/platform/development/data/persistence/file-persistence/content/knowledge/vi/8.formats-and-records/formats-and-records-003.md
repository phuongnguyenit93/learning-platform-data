# Thiết kế tiêu đề tệp với dấu nhận diện và phiên bản

Một tệp dữ liệu bền vững cần tự mô tả đủ để ứng dụng biết mình đang đọc loại dữ liệu nào, định dạng được tạo theo phiên bản nào và phần nội dung nằm ở đâu. Nếu ứng dụng chỉ lưu payload mà không có tiêu đề, chương trình phải dựa vào tên tệp hoặc cấu hình bên ngoài để đoán định dạng. Khi tệp bị đổi tên, sao chép nhầm hoặc được mở bởi phiên bản ứng dụng khác, việc đoán này dễ dẫn đến đọc sai byte và làm hỏng dữ liệu.

**Tiêu đề tệp (file header)** là vùng byte ở đầu tệp chứa metadata cần thiết để nhận diện và diễn giải phần dữ liệu phía sau. Một header được thiết kế tốt thường có dấu nhận diện (*magic signature*), số phiên bản, độ dài header, cờ tính năng, độ dài payload và thông tin kiểm tra toàn vẹn. Header phải có bố cục byte rõ ràng, giới hạn kích thước hợp lý và quy tắc tương thích được định nghĩa trước.

Trong Java, có thể dùng `ByteBuffer`, `FileChannel`, `RandomAccessFile` hoặc `DataInputStream`/`DataOutputStream` để đọc và ghi header. API chỉ cung cấp thao tác byte; ứng dụng chịu trách nhiệm định nghĩa byte order, kiểu số, phạm vi giá trị, checksum và cách xử lý phiên bản không hỗ trợ.

## Vì sao tệp cần header?

Tên tệp và phần mở rộng chỉ là gợi ý cho người dùng hoặc công cụ. Một tệp tên `orders.dat` có thể chứa JSON, bản ghi nhị phân, dữ liệu nén hoặc nội dung bị ghi dở. Phần mở rộng không chứng minh cấu trúc bên trong.

Header giúp ứng dụng trả lời những câu hỏi trước khi phân tích payload:

- Đây có phải tệp do hệ thống của ứng dụng tạo ra không?
- Tệp thuộc định dạng nào trong số các định dạng ứng dụng hỗ trợ?
- Bố cục header và payload được xác định bởi phiên bản nào?
- Payload dài bao nhiêu byte và có vượt giới hạn cho phép không?
- Tệp có bị cắt cụt hoặc hỏng trong quá trình lưu trữ không?
- Có cờ nào cho biết payload được nén, mã hóa hoặc dùng tính năng tùy chọn không?

Không có header, ứng dụng thường phải thử nhiều bộ phân tích hoặc dựa vào metadata bên ngoài. Điều đó làm tăng nguy cơ diễn giải nhầm định dạng và khiến việc nâng cấp schema khó kiểm soát.

## Các trường thường có trong header

Một header không cần chứa mọi metadata có thể nghĩ ra. Mỗi trường cần phục vụ một quyết định đọc, ghi, kiểm tra hoặc di chuyển dữ liệu cụ thể.

| Trường | Mục đích | Lưu ý thiết kế |
|---|---|---|
| Magic signature | Nhận diện loại tệp | Dùng chuỗi byte cố định, đủ phân biệt với định dạng khác |
| Major version | Nhận biết thay đổi không tương thích | Reader không hiểu major version phải từ chối hoặc chuyển qua bộ đọc phù hợp |
| Minor version | Nhận biết mở rộng tương thích | Chỉ bỏ qua phần mở rộng nếu quy tắc định dạng cho phép |
| Header length | Xác định vị trí bắt đầu payload | Kiểm tra giới hạn trước khi cấp phát hoặc seek |
| Flags | Bật/tắt tính năng như nén hoặc mã hóa | Quy định rõ bit bắt buộc và cách xử lý bit chưa biết |
| Payload length | Xác định kích thước nội dung | Dùng kiểu đủ rộng và giới hạn tối đa |
| Checksum | Phát hiện hỏng dữ liệu ngoài ý muốn | Nêu rõ checksum bao phủ header, payload hay cả hai |
| Creation time / generation | Hỗ trợ chẩn đoán hoặc quản lý phiên bản | Không dùng thời gian máy làm định danh duy nhất |

Các trường phải có độ rộng và byte order cố định. Không ghi trực tiếp `int` hoặc `long` theo định dạng phụ thuộc vào cách cài đặt của một ngôn ngữ khác. Với Java `ByteBuffer`, có thể đặt `ByteOrder.BIG_ENDIAN` hoặc `ByteOrder.LITTLE_ENDIAN` rõ ràng; với `DataOutput` và `RandomAccessFile`, các phương thức số nguyên như `writeInt()` ghi big-endian.

## Dấu nhận diện (magic signature)

Magic signature là một chuỗi byte cố định ở đầu tệp. Khi mở tệp, reader đọc đúng số byte của chữ ký và so sánh với giá trị định nghĩa trong định dạng.

Ví dụ, định dạng nội bộ có thể dùng 8 byte ASCII:

```text
46 50 44 41 54 41 30 31
 F  P  D  A  T  A  0  1
```

Trong Java:

```java
private static final byte[] MAGIC = {
    0x46, 0x50, 0x44, 0x41, 0x54, 0x41, 0x30, 0x31
};
```

Magic signature nên:

- Có độ dài cố định và được ghi trong tài liệu định dạng.
- Có giá trị riêng cho định dạng, tránh trùng với các loại tệp phổ biến.
- Được kiểm tra trước khi diễn giải những trường còn lại.
- Không phụ thuộc locale, charset mặc định hoặc cách viết hoa/thường của hệ thống.

Magic chỉ giúp nhận diện và phát hiện trường hợp mở nhầm tệp. Nó không chứng minh tệp đến từ một nguồn tin cậy, không chống sửa đổi có chủ đích và không thay thế checksum hoặc chữ ký mật mã.

## Thiết kế phiên bản định dạng

Schema của tệp có thể sống lâu hơn phiên bản ứng dụng đã tạo ra nó. Một người dùng có thể nâng cấp ứng dụng sau nhiều tháng, khôi phục bản backup cũ hoặc chuyển tệp sang một máy có phiên bản phần mềm khác. Vì vậy, phiên bản lưu trong header phải mô tả **định dạng dữ liệu trên đĩa**, không chỉ phiên bản phát hành của ứng dụng.

Một quy ước phổ biến là dùng hai thành phần:

- **Major version:** thay đổi cấu trúc hoặc ngữ nghĩa khiến reader cũ không thể hiểu đúng dữ liệu.
- **Minor version:** mở rộng tương thích theo quy tắc đã công bố, ví dụ thêm trường tùy chọn mà reader cũ có thể bỏ qua an toàn.

Đây là quy ước do hệ thống định dạng tự định nghĩa, không phải hành vi tự động của Java. Nếu một minor version thêm cờ làm thay đổi cách giải mã payload, reader cũ không thể tùy tiện bỏ qua cờ đó. Tài liệu định dạng cần phân biệt trường bắt buộc, trường tùy chọn và bit không được phép xuất hiện.

Ví dụ chiến lược đọc:

| Phiên bản trong tệp | Reader hiện tại | Hành vi |
|---|---|---|
| Major cũ được hỗ trợ | Có bộ đọc tương ứng | Đọc hoặc chuyển đổi theo quy tắc phiên bản cũ |
| Major hiện tại, minor đã biết | Hỗ trợ trực tiếp | Đọc theo schema tương ứng |
| Major hiện tại, minor mới hơn | Chưa biết phần mở rộng | Chỉ tiếp tục nếu định dạng cam kết phần chưa biết có thể bỏ qua an toàn; nếu không thì từ chối |
| Major mới hơn | Không hỗ trợ | Từ chối rõ ràng, không đoán cấu trúc |
| Phiên bản thiếu hoặc giá trị không hợp lệ | Không xác định được schema | Báo lỗi định dạng |

Không nên xử lý phiên bản không hỗ trợ bằng cách đọc payload theo cấu trúc gần giống nhất. Đọc sai offset có thể biến byte metadata thành nội dung, làm hỏng dữ liệu khi ghi lại hoặc dẫn đến cấp phát bộ nhớ ngoài dự kiến.

## Ví dụ một bố cục header cụ thể

Giả sử xây dựng định dạng `FPDATA01` cho một payload nhị phân. Header phiên bản 1.0 có kích thước cố định 44 byte:

| Offset | Kích thước | Trường | Kiểu / quy tắc |
|---:|---:|---|---|
| 0 | 8 byte | Magic | ASCII `FPDATA01` |
| 8 | 2 byte | Major version | Số không dấu, big-endian; giá trị 1 |
| 10 | 2 byte | Minor version | Số không dấu, big-endian; giá trị 0 |
| 12 | 4 byte | Header length | Số byte; phiên bản 1.0 phải bằng 44 |
| 16 | 4 byte | Flags | Bit chưa được định nghĩa phải bằng 0 |
| 20 | 8 byte | Created at | Milliseconds từ Unix epoch, big-endian |
| 28 | 8 byte | Payload length | Số byte payload, big-endian |
| 36 | 4 byte | Payload CRC32 | CRC32 của toàn bộ payload |
| 40 | 4 byte | Header CRC32 | CRC32 của 40 byte đứng trước |
| **Tổng** | **44 byte** | | Payload bắt đầu tại offset 44 |

```text
0                                                               43
+----------+-------+-------+--------------+-------+-------------+
| MAGIC(8) | MAJOR | MINOR | HEADER_LEN   | FLAGS | CREATED_AT |
+----------+-------+-------+--------------+-------+-------------+
| PAYLOAD_LENGTH (8) | PAYLOAD_CRC32 (4) | HEADER_CRC32 (4)      |
+--------------------+-------------------+-----------------------+
| PAYLOAD ...                                                   |
+---------------------------------------------------------------+
```

Trong bố cục này, CRC32 của header không bao gồm chính trường CRC32 cuối cùng. Payload CRC32 chỉ bao phủ payload. Khi đọc, ứng dụng kiểm tra cả hai checksum và xác nhận kích thước tệp khớp với header.

### Tại sao cần cả header length và payload length?

`headerLength` cho biết payload bắt đầu ở đâu. Nếu định dạng sau này thêm trường metadata, header có thể dài hơn mà không cần thay đổi cách xác định vị trí payload. `payloadLength` giúp reader biết nội dung kết thúc ở đâu, phát hiện tệp bị cắt cụt và tránh đọc lẫn dữ liệu nối thêm ngoài dự kiến.

Phiên bản 1.0 trong ví dụ yêu cầu `headerLength == 44`. Một phiên bản sau có thể cho phép header dài hơn, nhưng phải định nghĩa cách bố trí extension, cách tính checksum và quy tắc bỏ qua trường chưa biết. Không được chỉ tăng giá trị `headerLength` mà không định nghĩa ý nghĩa các byte mới.

## Ghi header trong Java

Đoạn mã sau tạo header 1.0 bằng `ByteBuffer`. CRC32 có sẵn trong `java.util.zip`; byte order được đặt tường minh để định dạng không phụ thuộc nền tảng.

```java
private static final int HEADER_SIZE = 44;
private static final int HEADER_PREFIX_SIZE = 40;
private static final int MAJOR_VERSION = 1;
private static final int MINOR_VERSION = 0;

static long crc32(byte[] bytes, int offset, int length) {
    CRC32 crc = new CRC32();
    crc.update(bytes, offset, length);
    return crc.getValue();
}

static byte[] createHeader(byte[] payload, long createdAtMillis) {
    byte[] header = new byte[HEADER_SIZE];
    ByteBuffer buffer = ByteBuffer.wrap(header)
        .order(ByteOrder.BIG_ENDIAN);

    buffer.put(MAGIC);
    buffer.putShort((short) MAJOR_VERSION);
    buffer.putShort((short) MINOR_VERSION);
    buffer.putInt(HEADER_SIZE);
    buffer.putInt(0); // Chưa định nghĩa flags nào trong phiên bản 1.0.
    buffer.putLong(createdAtMillis);
    buffer.putLong(payload.length);
    buffer.putInt((int) crc32(payload, 0, payload.length));

    long headerCrc = crc32(header, 0, HEADER_PREFIX_SIZE);
    buffer.putInt((int) headerCrc);
    return header;
}
```

Trường version được ghi bằng `putShort`; giá trị được giới hạn trong miền 16 bit theo quy ước không dấu của định dạng. `ByteBuffer` trong Java không có kiểu `unsigned short` riêng, vì vậy reader dùng `Short.toUnsignedInt()` để diễn giải đúng.

`CRC32` phát hiện nhiều lỗi ngẫu nhiên như byte bị thay đổi hoặc payload bị hỏng. Nó không chống được người cố ý sửa payload rồi tính lại CRC. Nếu cần xác thực nguồn hoặc chống sửa đổi có chủ đích, dùng MAC như HMAC với khóa bí mật hoặc chữ ký số; nếu cần bảo mật nội dung, dùng cơ chế mã hóa có xác thực như AEAD và quản lý nonce/khóa đúng cách.

## Đọc và xác thực header trước khi đọc payload

Reader phải coi mọi byte trong tệp là dữ liệu không tin cậy, kể cả tệp nằm trong thư mục nội bộ. Một tệp có thể bị cắt cụt, hỏng, được tạo bởi phiên bản khác hoặc bị thay đổi ngoài dự kiến.

Thứ tự kiểm tra nên là:

1. Đảm bảo tệp có ít nhất số byte tối thiểu của header.
2. Đọc đủ header cố định.
3. Kiểm tra magic signature.
4. Đọc version, header length, flags và payload length.
5. Từ chối version hoặc flags không hỗ trợ.
6. Kiểm tra header length và payload length trong giới hạn trước khi cấp phát bộ nhớ hoặc seek.
7. Xác minh header CRC.
8. Kiểm tra kích thước tệp phù hợp với header và payload length.
9. Đọc payload theo khối và kiểm tra payload CRC.

Ví dụ hàm đọc xác thực định dạng 1.0:

```java
record FileHeader(
    int major,
    int minor,
    int flags,
    long createdAtMillis,
    long payloadLength,
    long payloadCrc32
) {}

static final long MAX_PAYLOAD_SIZE = 1L << 30; // 1 GiB
static final int KNOWN_FLAGS = 0;

static FileHeader readAndVerify(Path path) throws IOException {
    try (RandomAccessFile file = new RandomAccessFile(path.toFile(), "r")) {
        long fileSize = file.length();
        if (fileSize < HEADER_SIZE) {
            throw new EOFException("Tệp ngắn hơn header tối thiểu");
        }

        byte[] header = new byte[HEADER_SIZE];
        file.readFully(header);
        ByteBuffer buffer = ByteBuffer.wrap(header)
            .order(ByteOrder.BIG_ENDIAN);

        byte[] magic = new byte[MAGIC.length];
        buffer.get(magic);
        if (!Arrays.equals(magic, MAGIC)) {
            throw new IOException("Magic signature không hợp lệ");
        }

        int major = Short.toUnsignedInt(buffer.getShort());
        int minor = Short.toUnsignedInt(buffer.getShort());
        int headerLength = buffer.getInt();
        int flags = buffer.getInt();
        long createdAtMillis = buffer.getLong();
        long payloadLength = buffer.getLong();
        long payloadCrc32 = Integer.toUnsignedLong(buffer.getInt());
        int storedHeaderCrc = buffer.getInt();

        if (major != MAJOR_VERSION || minor != MINOR_VERSION) {
            throw new IOException("Phiên bản định dạng không được hỗ trợ");
        }
        if (headerLength != HEADER_SIZE) {
            throw new IOException("Header length không hợp lệ cho version 1.0");
        }
        if ((flags & ~KNOWN_FLAGS) != 0) {
            throw new IOException("Tệp có flags chưa được hỗ trợ");
        }
        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_SIZE) {
            throw new IOException("Payload length vượt giới hạn");
        }

        long calculatedHeaderCrc = crc32(
            header, 0, HEADER_PREFIX_SIZE
        );
        if ((int) calculatedHeaderCrc != storedHeaderCrc) {
            throw new IOException("Header checksum không khớp");
        }

        if (payloadLength != fileSize - headerLength) {
            throw new IOException("Kích thước tệp không khớp payload length");
        }

        CRC32 payloadCrc = new CRC32();
        byte[] chunk = new byte[8192];
        long remaining = payloadLength;
        while (remaining > 0) {
            int requested = (int) Math.min(chunk.length, remaining);
            int count = file.read(chunk, 0, requested);
            if (count < 0) {
                throw new EOFException("Payload bị cắt cụt");
            }
            if (count == 0) {
                continue;
            }
            payloadCrc.update(chunk, 0, count);
            remaining -= count;
        }

        if (payloadCrc.getValue() != payloadCrc32) {
            throw new IOException("Payload checksum không khớp");
        }

        return new FileHeader(
            major, minor, flags, createdAtMillis,
            payloadLength, payloadCrc32
        );
    }
}
```

Ví dụ dùng Java 16 trở lên cho `record`, `Short.toUnsignedInt()` và `Integer.toUnsignedLong()` có từ Java 8. `RandomAccessFile.readFully()` bảo đảm đọc đủ header hoặc ném `EOFException`. Payload được kiểm tra theo khối 8 KiB nên không cần nạp toàn bộ payload vào RAM. Vì `RandomAccessFile` nhận `File`, lời gọi `path.toFile()` chỉ dùng được với provider hỗ trợ chuyển sang `File`, thường là default file system; với provider tùy chỉnh, dùng `FileChannel` hoặc API của provider đó.

Trong một ứng dụng thực tế, có thể cần xử lý thêm lỗi `SecurityException`, quyền truy cập, symbolic link và thay đổi tệp đồng thời. Hàm trên giả định tệp không bị writer khác sửa trong lúc xác minh. Nếu cần đọc nhất quán, hãy dùng khóa hoặc cơ chế snapshot/handle thích hợp; kiểm tra checksum không tạo ra snapshot nguyên tử.

## Công bố tệp mới an toàn

Không nên ghi trực tiếp vào tên tệp chính khi người đọc có thể mở nó cùng lúc. Nếu ứng dụng dừng giữa lúc ghi header và payload, tệp chính có thể chứa header mới nhưng payload thiếu hoặc ngược lại.

Một quy trình phổ biến là:

1. Tạo tệp tạm trong cùng thư mục với đích.
2. Ghi header và payload đầy đủ.
3. Gọi `FileChannel.force(true)` để yêu cầu đồng bộ nội dung và metadata của tệp.
4. Đóng channel.
5. Di chuyển tệp tạm sang tên công bố bằng `ATOMIC_MOVE` nếu hệ thống tệp hỗ trợ.
6. Nếu thao tác thất bại, giữ nguyên tệp cũ và dọn tệp tạm theo chính sách.

```java
static void writeNewFile(Path target, byte[] payload) throws IOException {
    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, ".fpdata-", ".tmp");
    boolean published = false;
    try {
        byte[] header = createHeader(payload, System.currentTimeMillis());
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(header));
            writeFully(channel, ByteBuffer.wrap(payload));
            channel.force(true);
        }

        // Dùng tên đích duy nhất trong thư mục do ứng dụng kiểm soát.
        Files.move(temp, absoluteTarget, StandardCopyOption.ATOMIC_MOVE);
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

Ví dụ dành cho tệp mới có tên đích duy nhất. `ATOMIC_MOVE` có thể không được hỗ trợ; khi đó `AtomicMoveNotSupportedException` được ném và ứng dụng phải dừng hoặc dùng fallback đã được thiết kế rõ. Khi đích đã tồn tại, hành vi của `ATOMIC_MOVE` phụ thuộc provider; không nên giả định tùy chọn `REPLACE_EXISTING` luôn có hiệu lực cùng cách với mọi hệ thống tệp. Nếu cần thay phiên bản đang hoạt động, có thể tạo các tệp dữ liệu bất biến theo generation rồi công bố một manifest nhỏ bằng quy trình nguyên tử riêng.

Tệp tạm cùng thư mục giúp tăng khả năng di chuyển nguyên tử vì thường nằm trên cùng hệ thống tệp. `force(true)` yêu cầu đồng bộ nội dung và metadata của tệp, nhưng bảo đảm tên sau rename tồn tại sau mất điện có thể còn phụ thuộc việc đồng bộ metadata thư mục và khả năng của nền tảng. Java NIO không cung cấp một cách di động để bảo đảm mọi hệ thống tệp đều có cùng semantics này.

## Thiết kế tương thích và nâng cấp schema

Header có phiên bản chỉ hữu ích khi ứng dụng có kế hoạch hỗ trợ các phiên bản cũ. Trước khi phát hành thay đổi định dạng, cần xác định reader mới có đọc tệp cũ không, writer mới có tạo tệp mà reader cũ hiểu được không và dữ liệu có cần migration hay không.

### Quy tắc tương thích nên công bố

- **Backward compatibility:** phiên bản reader mới có thể đọc dữ liệu do writer cũ tạo ra.
- **Forward compatibility:** reader cũ có thể đọc dữ liệu do writer mới tạo ra, thường chỉ khi phần mở rộng mới có thể bỏ qua an toàn.
- **Migration:** chuyển nội dung từ schema cũ sang schema mới, có kiểm tra kết quả và khả năng phục hồi.
- **Unknown fields:** xác định trường chưa biết có được bỏ qua, giữ nguyên khi ghi lại hay phải từ chối.
- **Reserved flags:** bit chưa dùng phải có giá trị quy định, thường là 0; reader không hiểu bit có ý nghĩa bắt buộc nên từ chối.

Không nên tăng minor version cho một thay đổi làm thay đổi cách giải mã payload mà reader cũ không thể phát hiện. Nếu ngữ nghĩa không tương thích, tăng major version hoặc dùng một định danh schema riêng.

### Migration không phải sửa mỗi số version

Giả sử version 1 lưu thời gian bằng milliseconds, còn version 2 lưu epoch nanoseconds. Chỉ thay trường major từ 1 thành 2 không chuyển đổi dữ liệu. Reader version 2 sẽ hiểu sai giá trị cũ.

Một quy trình migration an toàn thường là:

1. Đọc header cũ và xác thực checksum, kích thước cùng schema.
2. Giải mã payload theo đúng bộ đọc của phiên bản cũ.
3. Chuyển đổi sang mô hình dữ liệu mới trong bộ nhớ hoặc theo luồng.
4. Ghi tệp mới vào tên tạm với header version mới.
5. Đọc lại và xác minh tệp mới.
6. Công bố tệp mới bằng thao tác nguyên tử hoặc cập nhật manifest generation.
7. Chỉ xóa bản cũ sau khi đã có chính sách backup và khôi phục rõ ràng.

Giữ lại tệp cũ đến khi phiên bản mới được xác minh giúp phục hồi nếu ứng dụng dừng giữa migration. Với tập dữ liệu lớn, có thể cần journal hoặc migration theo từng phần, nhưng điểm commit và cách tiếp tục sau crash phải được định nghĩa.

## Kiểm tra dữ liệu header như dữ liệu không tin cậy

Tệp có thể bị hỏng do mất điện, lỗi thiết bị, phần mềm cũ, người dùng chỉnh sửa hoặc dữ liệu đến từ nguồn bên ngoài. Reader phải xác thực mọi trường trước khi dùng chúng để cấp phát bộ nhớ, tính offset hoặc chọn thuật toán.

Các kiểm tra quan trọng:

- Magic phải khớp chính xác.
- Version phải nằm trong tập phiên bản reader hỗ trợ.
- Header length phải lớn hơn hoặc bằng kích thước tối thiểu và không vượt giới hạn cấu hình.
- Payload length không âm, không vượt giới hạn ứng dụng và không gây tràn phép cộng với header length.
- Flags không chứa bit bắt buộc mà reader không hiểu.
- Reserved fields phải có giá trị theo đặc tả.
- Checksum phải khớp trước khi dữ liệu được sử dụng.
- Kích thước thực của tệp phải khớp với cấu trúc đã khai báo; quy định rõ có cho phép trailing bytes hay không.
- Khi payload có cấu trúc riêng, tiếp tục xác thực từng trường bên trong payload.

Không cấp phát `new byte[(int) payloadLength]` trước khi kiểm tra payload length. Một header hỏng có thể khai báo kích thước cực lớn, gây `OutOfMemoryError` hoặc làm ứng dụng cạn tài nguyên. Với payload lớn, đọc theo khối và áp dụng giới hạn tổng dữ liệu.

## Checksum, CRC và xác thực mật mã

Checksum trong header giúp phát hiện một số dạng hỏng ngẫu nhiên. CRC32 nhanh và phổ biến, phù hợp phát hiện lỗi truyền/lưu trữ không có chủ đích. Tuy nhiên, CRC không phải hàm băm mật mã; người sửa tệp có thể tính lại CRC sau khi thay đổi dữ liệu.

| Cơ chế | Phát hiện lỗi ngẫu nhiên | Chống sửa đổi có chủ đích | Dùng khi |
|---|---:|---:|---|
| CRC32 | Tốt cho nhiều lỗi byte thông thường | Không | Kiểm tra hỏng dữ liệu thông thường |
| SHA-256 | Rất tốt | Không nếu hash được lưu cùng tệp và không được bảo vệ | Định danh nội dung hoặc đối chiếu hash từ kênh tin cậy |
| HMAC | Có | Có, nếu khóa bí mật được bảo vệ | Xác thực dữ liệu giữa các thành phần cùng chia sẻ khóa |
| Chữ ký số | Có | Có, với khóa riêng và kiểm tra khóa công khai tin cậy | Xác minh nguồn phát hành hoặc tính xác thực của tệp |
| AEAD | Có | Có | Mã hóa và xác thực payload trong cùng một thao tác |

Nếu dùng HMAC hoặc AEAD, header phải xác định rõ trường nào được xác thực, cách quản lý khóa, nonce, tag và phiên bản thuật toán. Không tự thiết kế thuật toán mật mã hoặc tái sử dụng nonce không đúng quy tắc.

## Các lỗi thiết kế thường gặp

| Thiết kế sai | Hậu quả | Cách cải thiện |
|---|---|---|
| Chỉ dựa vào phần mở rộng `.dat` | Mở nhầm hoặc đọc sai định dạng | Kiểm tra magic signature và version |
| Không quy định byte order | Reader giữa các ngôn ngữ/nền tảng diễn giải khác nhau | Cố định big-endian hoặc little-endian trong đặc tả |
| Không có header length | Không thể mở rộng metadata mà không phá offset payload | Lưu header length và quy tắc extension |
| Không giới hạn payload length | Cấp phát bộ nhớ quá lớn hoặc offset tràn | Kiểm tra giới hạn trước khi cấp phát/seek |
| Bỏ qua version không hỗ trợ | Diễn giải payload sai cấu trúc | Từ chối rõ hoặc dùng bộ đọc/migration tương ứng |
| Dùng CRC như chữ ký bảo mật | Kẻ sửa tệp có thể tính lại checksum | Dùng HMAC/chữ ký/AEAD khi cần xác thực |
| Chỉ checksum payload | Header hỏng có thể làm reader đi sai offset | Bảo vệ cả header và payload |
| Ghi trực tiếp vào tệp đang hoạt động | Reader có thể thấy header hoặc payload dở dang | Ghi temp, force và công bố nguyên tử |
| Sửa version mà không chuyển schema | Dữ liệu bị diễn giải sai | Migration payload theo từng phiên bản |

## Checklist trước khi chốt định dạng

- [ ] Magic signature có độ dài cố định và được ghi rõ bằng byte.
- [ ] Major/minor version có quy tắc tương thích cụ thể.
- [ ] Byte order và độ rộng mọi trường số đã được định nghĩa.
- [ ] Header length, payload length và giới hạn tối đa đã được xác định.
- [ ] Flags và reserved fields có quy tắc xử lý bit chưa biết.
- [ ] Checksum ghi rõ phạm vi byte được bao phủ.
- [ ] Reader xác thực header trước khi cấp phát hoặc đọc payload.
- [ ] Tệp bị cắt cụt, có trailing bytes hoặc checksum sai được xử lý rõ ràng.
- [ ] Có kế hoạch migration và khả năng đọc dữ liệu phiên bản cũ.
- [ ] Writer công bố tệp hoàn chỉnh bằng quy trình phù hợp với hệ thống tệp.
- [ ] Kiểm thử header hỏng, version lạ, độ dài bất hợp lệ và dừng tiến trình giữa lúc ghi.

## Kết luận

Header giúp một tệp tự mô tả loại dữ liệu, phiên bản schema, kích thước và trạng thái toàn vẹn. Magic signature nhận diện định dạng; version chọn bộ đọc đúng; header length và payload length xác định ranh giới; flags mô tả tính năng; checksum phát hiện hỏng dữ liệu. Trong Java, hãy quy định byte order tường minh, xác thực mọi trường trước khi sử dụng, giới hạn kích thước và từ chối phiên bản không hiểu. Khi ghi, tạo tệp hoàn chỉnh ở vị trí tạm, đồng bộ theo yêu cầu rồi công bố bằng thao tác nguyên tử được hệ thống tệp hỗ trợ. Một định dạng tốt cần có cả quy tắc đọc, ghi, tương thích và migration để dữ liệu vẫn sử dụng được qua nhiều phiên bản ứng dụng.
