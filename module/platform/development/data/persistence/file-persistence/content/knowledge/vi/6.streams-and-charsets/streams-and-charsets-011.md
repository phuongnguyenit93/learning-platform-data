# Đọc ghi dữ liệu nhị phân với quy ước kiểu và thứ tự byte rõ ràng

Khi lưu dữ liệu dưới dạng nhị phân, ứng dụng ghi trực tiếp các byte thay vì chuyển nội dung thành văn bản để con người đọc. Cách này phù hợp với bản ghi có cấu trúc, dữ liệu số, tệp chỉ mục, định dạng trao đổi giữa các chương trình hoặc dữ liệu cần kích thước biểu diễn ổn định. Tuy nhiên, một dãy byte không tự nói lên byte nào là số nguyên, số đó có dấu hay không, dùng bao nhiêu byte hoặc được sắp xếp theo thứ tự nào.

Một định dạng nhị phân đáng tin cậy phải quy định rõ cấu trúc trường, kiểu dữ liệu, kích thước, cách biểu diễn số, thứ tự byte (endianness), cách mã hóa chuỗi, cách xác định độ dài và cách xử lý phiên bản. Trong Java, có thể dùng byte stream, `DataInputStream`, `DataOutputStream`, `ByteBuffer` và `FileChannel` để triển khai các quy ước đó.

Sau bài học, người học có thể:

- Phân biệt dữ liệu nhị phân với dữ liệu văn bản và giải thích vì sao phải có định dạng byte rõ ràng.
- Chọn kiểu và kích thước trường phù hợp cho bản ghi.
- Giải thích thứ tự byte big-endian và little-endian.
- Ghi và đọc kiểu nguyên thủy bằng `DataOutputStream` và `DataInputStream`.
- Đặt byte order rõ ràng khi thao tác với `ByteBuffer`.
- Xử lý việc đọc thiếu byte, độ dài trường không hợp lệ và dữ liệu bị cắt cụt.
- Thiết kế header, version và quy tắc kiểm tra để định dạng có thể phát triển an toàn.

## 1. Dữ liệu nhị phân là gì?

Máy tính lưu trữ và truyền dữ liệu dưới dạng các byte. Một byte gồm tám bit, có thể biểu diễn 256 giá trị khác nhau từ `0` đến `255`. Ý nghĩa của một dãy byte phụ thuộc vào quy ước mà chương trình dùng để diễn giải nó.

Ví dụ, bốn byte:

    00 00 01 2C

có thể được diễn giải là:

- Một số nguyên 32 bit có giá trị `300`, nếu dùng big-endian.
- Một chuỗi bốn ký tự điều khiển hoặc ký tự theo bảng mã nào đó.
- Bốn trường độc lập, mỗi trường một byte.
- Một phần của ảnh, âm thanh hoặc định dạng nhị phân khác.

Không có cách diễn giải duy nhất nếu chưa biết định dạng. Hai chương trình chỉ trao đổi dữ liệu chính xác khi chúng thống nhất cách phân chia byte và cách hiểu từng trường.

### 1.1. Văn bản và nhị phân

Với văn bản, ứng dụng chuyển ký tự thành byte thông qua một charset như UTF-8. Ví dụ, ký tự `A` được mã hóa thành byte `41` trong hệ thập lục phân. Khi đọc, chương trình phải dùng cùng quy ước charset để giải mã.

Với dữ liệu nhị phân, chương trình có thể ghi trực tiếp các byte đại diện cho số nguyên, số thực, cờ, mã loại hoặc nội dung byte tùy ý. Không nên đưa các giá trị số qua biểu diễn văn bản nếu định dạng đã quy định một cách biểu diễn nhị phân cụ thể.

Một tệp có thể chứa cả hai loại trường. Ví dụ, header có magic number và các số nguyên nhị phân, trong khi trường tên được mã hóa bằng UTF-8. Định dạng phải chỉ rõ ranh giới và cách mã hóa của từng trường.

### 1.2. Định dạng nhị phân là một hợp đồng

Định dạng nhị phân là hợp đồng giữa bên ghi và bên đọc. Hợp đồng nên trả lời:

- Các trường xuất hiện theo thứ tự nào?
- Mỗi trường dài bao nhiêu byte?
- Số nguyên có dấu hay không dấu?
- Số nhiều byte dùng big-endian hay little-endian?
- Số thực dùng biểu diễn nào?
- Chuỗi dùng charset nào và độ dài được tính theo byte hay ký tự?
- Bản ghi có header, version, độ dài tổng hoặc checksum không?
- Bên đọc xử lý ra sao khi gặp version chưa hỗ trợ, trường thiếu hoặc byte dư?

Nếu các câu hỏi này không được trả lời, định dạng dễ phụ thuộc ngầm vào một cách triển khai Java và trở nên khó tương thích khi đổi phiên bản ứng dụng hoặc trao đổi với ngôn ngữ khác.

## 2. Chọn kiểu và kích thước trường

Mỗi trường cần một kiểu biểu diễn xác định. Không nên chỉ ghi “số” hoặc “chuỗi” trong tài liệu định dạng; cần ghi số bit, tính có dấu và quy tắc mã hóa.

| Ý nghĩa | Biểu diễn thường dùng | Kích thước | Lưu ý |
| --- | --- | ---: | --- |
| Cờ hoặc mã nhỏ | Số nguyên 8 bit | 1 byte | Quy định rõ miền giá trị và byte không dùng |
| Số lượng nhỏ | Số nguyên 16 bit | 2 byte | Xác định signed hay unsigned |
| Bộ đếm hoặc mã 32 bit | Số nguyên 32 bit | 4 byte | Java `int` là signed |
| Thời điểm hoặc giá trị lớn | Số nguyên 64 bit | 8 byte | Cần định nghĩa đơn vị, ví dụ milliseconds |
| Giá trị đo có phần thập phân | IEEE 754 binary32 hoặc binary64 | 4 hoặc 8 byte | Dùng `float` hoặc `double` theo độ chính xác cần thiết |
| Chuỗi | Byte theo charset đã chọn | Biến đổi | Cần quy định độ dài và cách xử lý lỗi giải mã |
| Dữ liệu tùy ý | Dãy byte | Biến đổi | Cần độ dài, giới hạn và ý nghĩa trường |

Java có các kiểu nguyên thủy `byte`, `short`, `int`, `long`, `float`, `double`, `char` và `boolean`. Các kiểu này không tự tạo thành một schema hoàn chỉnh. Định dạng vẫn phải quy định cách ghi từng giá trị và cách đọc tương ứng.

### 2.1. Số nguyên có dấu

Các kiểu `short`, `int` và `long` của Java dùng biểu diễn bù hai (two's complement). Với một trường 32 bit, giá trị có dấu nằm trong khoảng:

\[
-2^{31} \leq n \leq 2^{31}-1
\]

Nếu định dạng yêu cầu số nguyên 32 bit có dấu, có thể dùng `writeInt` và `readInt`. Nếu định dạng yêu cầu số nguyên không dấu 8 hoặc 16 bit, Java có các phương thức đọc như `readUnsignedByte` và `readUnsignedShort`, trả kết quả dưới dạng `int`.

Ví dụ, byte có bit cao bằng `1` có thể được Java `byte` diễn giải thành số âm. Nếu byte đó là một mã 8 bit không dấu, hãy chuyển sang miền `0..255`:

    int value = Byte.toUnsignedInt((byte) 0xE2);
    System.out.println(value); // 226

Với số nguyên 32 bit không dấu, có thể chuyển `int` sang `long`:

    long unsignedValue = Integer.toUnsignedLong(rawInt);

Không được diễn giải một trường unsigned thành kiểu signed nhỏ hơn rồi bỏ qua khả năng tràn số.

### 2.2. Số thực

Java biểu diễn `float` theo IEEE 754 binary32 và `double` theo IEEE 754 binary64. Khi ghi số thực, định dạng nên nêu rõ độ rộng và quy tắc xử lý các giá trị đặc biệt như NaN, dương vô cực, âm vô cực và âm không.

Nếu nghiệp vụ yêu cầu tiền tệ hoặc giá trị cần so sánh chính xác theo đơn vị nhỏ nhất, thường nên lưu số nguyên như số xu hoặc số đơn vị nhỏ nhất thay vì `float`/`double`. Ví dụ, lưu `amountMinorUnits` dưới dạng `long` giúp tránh sai số làm tròn nhị phân trong phép tính tiền.

### 2.3. Boolean và char

`DataOutput.writeBoolean` ghi một byte: `1` cho true và `0` cho false. Khi đọc, `DataInput.readBoolean` xem byte khác `0` là true. Nếu định dạng yêu cầu chỉ chấp nhận đúng hai giá trị `0` và `1`, bên đọc phải tự kiểm tra byte thay vì chỉ gọi `readBoolean`.

`char` của Java là một đơn vị mã UTF-16 dài 16 bit, không phải lúc nào cũng tương ứng với một ký tự Unicode hoàn chỉnh. Nếu trường cần lưu văn bản, hãy quy định charset và độ dài byte, thường là UTF-8. Nếu định dạng thật sự cần một đơn vị mã UTF-16, phải mô tả rõ quy tắc byte order.

## 3. Thứ tự byte: big-endian và little-endian

Một trường nhiều byte cần quy định byte có trọng số cao được ghi trước hay sau. Quy tắc này gọi là thứ tự byte.

- **Big-endian:** byte có trọng số cao nhất được ghi ở vị trí trước.
- **Little-endian:** byte có trọng số thấp nhất được ghi trước.

Xét số 32 bit có giá trị hệ thập lục phân `0x01020304`:

| Thứ tự | Byte 1 | Byte 2 | Byte 3 | Byte 4 |
| --- | --- | --- | --- | --- |
| Big-endian | `01` | `02` | `03` | `04` |
| Little-endian | `04` | `03` | `02` | `01` |

Thứ tự byte chỉ ảnh hưởng cách sắp xếp byte bên trong một giá trị nhiều byte. Nó không có nghĩa đảo thứ tự toàn bộ tệp hoặc đảo các trường trong bản ghi.

### 3.1. Chọn một quy ước cho định dạng

Không có thứ tự byte nào tự động đúng cho mọi định dạng. Nhiều giao thức mạng và định dạng tệp chọn big-endian; một số định dạng hoặc cấu trúc dữ liệu chọn little-endian. Điều quan trọng là định dạng phải quy định một cách duy nhất.

Không nên dùng thứ tự byte gốc của CPU làm quy ước tệp. Cùng một tệp phải được đọc giống nhau trên máy có kiến trúc khác nhau. Hãy ghi rõ `BIG_ENDIAN` hoặc `LITTLE_ENDIAN` trong đặc tả và cấu hình API theo đúng lựa chọn đó.

### 3.2. Các trường một byte không có endianness

Một byte không thể đảo thứ tự bên trong chính nó, vì vậy endianness không áp dụng cho trường dài một byte. Nó vẫn áp dụng cho các trường 16, 32, 64 bit hoặc các giá trị nhiều byte khác.

Nếu một bản ghi gồm các trường `version` một byte, `flags` một byte và `timestamp` tám byte, thứ tự byte chỉ cần quy định cho trường `timestamp`; thứ tự các trường trong bản ghi vẫn phải được định nghĩa riêng.

## 4. Ghi và đọc byte bằng InputStream, OutputStream

`InputStream` đọc dữ liệu dạng byte; `OutputStream` ghi dữ liệu dạng byte. Đây là lớp nền phù hợp khi định dạng tự quản lý cấu trúc byte.

Ví dụ ghi một mảng byte:

    byte[] header = {
        0x52, 0x45, 0x43, 0x31
    };

    try (OutputStream out = Files.newOutputStream(path)) {
        out.write(header);
    }

Ví dụ đọc dữ liệu:

    try (InputStream in = Files.newInputStream(path)) {
        byte[] buffer = new byte[4096];
        int count;
        while ((count = in.read(buffer)) != -1) {
            processBytes(buffer, 0, count);
        }
    }

`InputStream.read(byte[])` có thể trả về ít byte hơn kích thước mảng, ngay cả khi chưa đến cuối luồng. Bên đọc phải xử lý đúng số byte thực tế trả về. Không giả định một lần gọi `read` sẽ lấp đầy buffer.

### 4.1. Đọc đủ một trường

Nếu định dạng yêu cầu đúng N byte cho một trường, có thể lặp cho đến khi đọc đủ hoặc gặp EOF:

    static void readExactly(InputStream in, byte[] target)
            throws IOException {
        int offset = 0;
        while (offset < target.length) {
            int count = in.read(target, offset, target.length - offset);
            if (count < 0) {
                throw new EOFException("Dữ liệu bị cắt cụt");
            }
            offset += count;
        }
    }

Với `DataInput`, có thể dùng `readFully(byte[])`, phương thức này tiếp tục đọc cho đến khi đủ byte hoặc ném `EOFException`.

### 4.2. Phân biệt EOF với dữ liệu bị cắt cụt

EOF có thể là trạng thái bình thường khi một tệp kết thúc đúng ranh giới bản ghi, hoặc là lỗi khi tệp kết thúc giữa một trường. Định dạng phải cho bên đọc biết đang mong đợi thêm dữ liệu hay không.

Ví dụ, nếu một tệp chỉ chứa đúng một bản ghi, thiếu byte trong header hoặc payload là dữ liệu hỏng. Nếu tệp chứa nhiều bản ghi nối tiếp, cần có số lượng bản ghi, độ dài tổng hoặc một quy tắc đọc header giúp xác định EOF tại ranh giới bản ghi.

Không dùng `InputStream.available()` để xác định tổng số byte còn lại trong tệp hoặc để quyết định đã đọc hết dữ liệu hay chưa. Phương thức này chỉ ước lượng số byte có thể đọc mà không bị chặn.

## 5. Dùng DataOutputStream và DataInputStream

`DataOutputStream` và `DataInputStream` cung cấp phương thức ghi/đọc các kiểu dữ liệu nguyên thủy theo quy ước Java. Các phương thức số nhiều byte của `DataOutput` ghi theo big-endian; bên đọc tương ứng của `DataInput` đọc theo cùng thứ tự.

Một số cặp phương thức:

| Ghi | Đọc | Số byte |
| --- | --- | ---: |
| `writeByte` | `readByte` hoặc `readUnsignedByte` | 1 |
| `writeShort` | `readShort` hoặc `readUnsignedShort` | 2 |
| `writeInt` | `readInt` | 4 |
| `writeLong` | `readLong` | 8 |
| `writeFloat` | `readFloat` | 4 |
| `writeDouble` | `readDouble` | 8 |
| `writeBoolean` | `readBoolean` | 1 |

Ví dụ:

    try (DataOutputStream out = new DataOutputStream(
            new BufferedOutputStream(Files.newOutputStream(path)))) {
        out.writeInt(300);
        out.writeLong(1_700_000_000_000L);
        out.writeBoolean(true);
    }

    try (DataInputStream in = new DataInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        int count = in.readInt();
        long createdAt = in.readLong();
        boolean active = in.readBoolean();
    }

Bên đọc phải gọi các phương thức theo đúng thứ tự và đúng kiểu mà bên ghi đã sử dụng. Nếu bên ghi dùng `writeLong` nhưng bên đọc dùng `readInt`, các byte tiếp theo sẽ bị lệch ranh giới trường.

### 5.1. DataOutputStream luôn ghi số nhiều byte theo big-endian

`DataOutputStream` không có tùy chọn chuyển sang little-endian. Đây là quy ước cố định của các phương thức `writeShort`, `writeInt`, `writeLong`, `writeFloat` và `writeDouble`.

Nếu định dạng yêu cầu big-endian, đây là lựa chọn đơn giản. Nếu định dạng yêu cầu little-endian, dùng `ByteBuffer` với `ByteOrder.LITTLE_ENDIAN` hoặc tự mã hóa từng byte theo quy tắc được kiểm thử.

### 5.2. Cẩn thận với writeUTF

`DataOutputStream.writeUTF` không ghi chuỗi theo UTF-8 thông thường. Nó dùng **modified UTF-8** và có tiền tố độ dài 16 bit theo định dạng của Java. Quy tắc modified UTF-8 xử lý ký tự null và các đơn vị mã UTF-16 theo cách riêng.

`DataInputStream.readUTF` đọc đúng định dạng đó. Hai phương thức phù hợp khi hai phía chủ động thống nhất định dạng Java modified UTF-8, nhưng không nên dùng chúng như một cách ghi chuỗi UTF-8 phổ thông để trao đổi với hệ thống khác.

Nếu định dạng cần UTF-8 tiêu chuẩn, hãy tự chuyển chuỗi thành byte bằng `StandardCharsets.UTF_8`, ghi độ dài byte theo quy ước đã chọn rồi ghi mảng byte.

## 6. Ví dụ định dạng bản ghi có cấu trúc

Giả sử ứng dụng cần lưu bản ghi thanh toán đơn giản. Ta định nghĩa định dạng phiên bản 1 như sau:

| Trường | Kiểu định dạng | Kích thước | Quy ước |
| --- | --- | ---: | --- |
| Magic | Số nguyên 32 bit | 4 byte | Giá trị `0x52454331` (ASCII `REC1`), big-endian |
| Version | Unsigned 8 bit | 1 byte | Hiện tại bằng `1` |
| Flags | Unsigned 8 bit | 1 byte | Bit chưa định nghĩa phải bằng `0` |
| ID length | Unsigned 16 bit | 2 byte | Big-endian, tính theo byte UTF-8 |
| Created at | Signed 64 bit | 8 byte | Milliseconds kể từ Unix epoch, big-endian |
| Amount | Signed 64 bit | 8 byte | Đơn vị tiền nhỏ nhất, big-endian |
| ID | Byte UTF-8 | Theo ID length | UTF-8 chuẩn, không có byte kết thúc chuỗi |

Header cố định dài 24 byte. Sau header là chuỗi ID với độ dài được ghi trong trường `ID length`.

### 6.1. Ghi bản ghi

Đoạn mã sau dùng `DataOutput` để thể hiện rõ thứ tự các trường. `DataOutputStream` triển khai giao diện này và ghi các giá trị nhiều byte theo big-endian.

    static final int MAGIC = 0x52454331;
    static final int VERSION = 1;
    static final int MAX_ID_BYTES = 1024;

    static void writeRecord(
            DataOutput out,
            String id,
            long createdAtEpochMillis,
            long amountMinorUnits) throws IOException {

        byte[] idBytes = id.getBytes(StandardCharsets.UTF_8);
        if (idBytes.length == 0 || idBytes.length > MAX_ID_BYTES) {
            throw new IOException("Độ dài ID không hợp lệ");
        }

        out.writeInt(MAGIC);
        out.writeByte(VERSION);
        out.writeByte(0); // Flags hiện chưa sử dụng
        out.writeShort(idBytes.length);
        out.writeLong(createdAtEpochMillis);
        out.writeLong(amountMinorUnits);
        out.write(idBytes);
    }

Mã gọi chịu trách nhiệm sở hữu và đóng stream:

    try (DataOutputStream out = new DataOutputStream(
            new BufferedOutputStream(Files.newOutputStream(path)))) {
        writeRecord(out, "customer-001", 1_700_000_000_000L, 2599L);
    }

Độ dài được tính từ `idBytes.length`, tức số byte UTF-8, không phải số ký tự của chuỗi Java. Một ký tự có thể chiếm nhiều byte trong UTF-8.

### 6.2. Đọc và kiểm tra bản ghi

Khi đọc dữ liệu từ tệp, phải kiểm tra magic, version, flags và độ dài trước khi dùng trường đó. Không cấp phát mảng theo một độ dài tùy ý lấy từ tệp mà chưa giới hạn.

    static BinaryRecord readRecord(DataInput in) throws IOException {
        int magic = in.readInt();
        if (magic != MAGIC) {
            throw new IOException("Magic number không hợp lệ");
        }

        int version = in.readUnsignedByte();
        if (version != VERSION) {
            throw new IOException("Version không được hỗ trợ: " + version);
        }

        int flags = in.readUnsignedByte();
        if (flags != 0) {
            throw new IOException("Có flag chưa được hỗ trợ");
        }

        int idLength = in.readUnsignedShort();
        if (idLength == 0 || idLength > MAX_ID_BYTES) {
            throw new IOException("Độ dài ID không hợp lệ: " + idLength);
        }

        long createdAtEpochMillis = in.readLong();
        long amountMinorUnits = in.readLong();

        byte[] idBytes = new byte[idLength];
        in.readFully(idBytes);

        String id;
        try {
            id = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(idBytes))
                .toString();
        } catch (CharacterCodingException e) {
            throw new IOException("ID không phải UTF-8 hợp lệ", e);
        }

        return new BinaryRecord(id, createdAtEpochMillis, amountMinorUnits);
    }

Đoạn mã giả định lớp `BinaryRecord` là kiểu dữ liệu của ứng dụng, có constructor nhận ba giá trị vừa đọc. Các import cần thiết cho ví dụ gồm:

    import java.io.DataInput;
    import java.io.DataOutput;
    import java.io.IOException;
    import java.nio.ByteBuffer;
    import java.nio.charset.CharacterCodingException;
    import java.nio.charset.CodingErrorAction;
    import java.nio.charset.StandardCharsets;

`readFully` bảo đảm lấy đủ số byte của ID. Nếu tệp kết thúc giữa trường ID, phương thức ném `EOFException`, giúp phát hiện bản ghi bị cắt cụt thay vì âm thầm tạo chuỗi thiếu dữ liệu.

### 6.3. Đọc bản ghi từ tệp

    try (DataInputStream in = new DataInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        BinaryRecord record = readRecord(in);
        System.out.println(record);
    }

Ví dụ này đọc một bản ghi. Nếu tệp chứa nhiều bản ghi nối tiếp, định dạng cần quy tắc xác định ranh giới và số bản ghi. Có thể đặt số lượng bản ghi trong header, đặt độ dài tổng cho từng bản ghi hoặc dùng một container format có framing rõ ràng.

## 7. Dùng ByteBuffer để chỉ định byte order

`ByteBuffer` cho phép đọc và ghi nhiều kiểu số trực tiếp trong buffer. Byte order mặc định của `ByteBuffer` là big-endian; nên đặt tường minh để mã thể hiện đúng hợp đồng định dạng.

Ví dụ ghi số nguyên và số dài theo little-endian:

    ByteBuffer buffer = ByteBuffer.allocate(12)
        .order(ByteOrder.LITTLE_ENDIAN);

    buffer.putInt(0x01020304);
    buffer.putLong(123456789L);

    buffer.flip();

Sau `flip()`, buffer chuyển từ chế độ ghi sang chế độ đọc. Có thể đọc lại theo cùng thứ tự:

    int magic = buffer.getInt();
    long value = buffer.getLong();

Các phương thức `putInt`, `putLong`, `getInt` và `getLong` dùng byte order đang đặt trên buffer. Nếu bên ghi và bên đọc dùng hai byte order khác nhau, kết quả sẽ sai dù số byte vẫn đủ.

### 7.1. Ví dụ byte cụ thể

    ByteBuffer big = ByteBuffer.allocate(4)
        .order(ByteOrder.BIG_ENDIAN);
    big.putInt(0x01020304);

    ByteBuffer little = ByteBuffer.allocate(4)
        .order(ByteOrder.LITTLE_ENDIAN);
    little.putInt(0x01020304);

Sau khi ghi, các byte trong buffer lần lượt là:

| Buffer | Nội dung byte |
| --- | --- |
| Big-endian | `01 02 03 04` |
| Little-endian | `04 03 02 01` |

Đây là test vector đơn giản để xác minh byte order. Có thể dùng `buffer.get(index)` để quan sát byte theo vị trí mà không thay đổi vị trí đọc hiện tại.

### 7.2. Vị trí, giới hạn và flip

`ByteBuffer` theo dõi ba khái niệm quan trọng:

- `capacity`: tổng dung lượng buffer.
- `position`: vị trí đọc hoặc ghi tiếp theo.
- `limit`: giới hạn hiện tại của dữ liệu có thể đọc hoặc vùng có thể ghi.

Sau khi ghi dữ liệu, gọi `flip()` để đặt limit bằng position và position về `0`. Sau khi đọc xong, có thể gọi `clear()` để chuẩn bị ghi lại toàn bộ buffer hoặc `compact()` để giữ phần dữ liệu chưa đọc và dồn nó về đầu buffer.

Nếu đọc một kiểu nhiều byte khi buffer không đủ dữ liệu, `BufferUnderflowException` có thể xảy ra. Nếu ghi vượt giới hạn, `BufferOverflowException` có thể xảy ra. Hãy kiểm tra số byte cần thiết hoặc cấu trúc buffer trước khi thao tác.

## 8. Kết hợp ByteBuffer với FileChannel

`FileChannel` hỗ trợ đọc và ghi dữ liệu qua `ByteBuffer`. API này hữu ích khi cần điều khiển vị trí tệp, xử lý dữ liệu theo khối hoặc kết hợp với cơ chế đồng bộ dữ liệu.

Ví dụ ghi một header 12 byte theo big-endian:

    ByteBuffer header = ByteBuffer.allocate(12)
        .order(ByteOrder.BIG_ENDIAN);
    header.putInt(0x52454331);
    header.putInt(1); // Version hoặc mã kiểu được định nghĩa là 32 bit
    header.putInt(300);
    header.flip();

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        while (header.hasRemaining()) {
            channel.write(header);
        }
    }

Một lần gọi `FileChannel.write` có thể ghi ít byte hơn số byte còn lại. Vòng lặp `while (header.hasRemaining())` tiếp tục cho đến khi ghi hết buffer.

Ví dụ đọc đủ một header:

    ByteBuffer header = ByteBuffer.allocate(12)
        .order(ByteOrder.BIG_ENDIAN);

    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                throw new EOFException("Header bị cắt cụt");
            }
        }
    }

    header.flip();
    int magic = header.getInt();
    int version = header.getInt();
    int recordCount = header.getInt();

Vòng lặp trên dành cho `FileChannel` đọc tệp theo chế độ blocking. Với channel không blocking, `read` có thể trả `0` khi chưa có dữ liệu; ứng dụng phải phối hợp với selector hoặc cơ chế chờ thích hợp thay vì quay vòng bận liên tục.

### 8.1. Đọc một trường có độ dài biến đổi

Giả sử header cho biết payload dài `payloadLength` byte. Trước khi cấp phát, phải kiểm tra giới hạn:

    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
        throw new IOException("Payload length không hợp lệ");
    }

    ByteBuffer payload = ByteBuffer.allocate(payloadLength);
    while (payload.hasRemaining()) {
        int count = channel.read(payload);
        if (count < 0) {
            throw new EOFException("Payload bị cắt cụt");
        }
    }
    payload.flip();

Giới hạn phải xuất phát từ yêu cầu định dạng và tài nguyên của ứng dụng. Không dùng trực tiếp một giá trị length do tệp không tin cậy cung cấp để cấp phát mảng hoặc buffer rất lớn.

## 9. Quy ước cho chuỗi và trường có độ dài biến đổi

Chuỗi không có một biểu diễn nhị phân duy nhất. Định dạng cần xác định:

1. Charset, chẳng hạn UTF-8.
2. Độ dài được tính theo byte hay theo số ký tự.
3. Độ dài dùng một trường cố định hay một encoding biến độ dài.
4. Giá trị tối đa được chấp nhận.
5. Cách xử lý chuỗi có byte không hợp lệ.

Một cách phổ biến là dùng tiền tố độ dài 16 hoặc 32 bit, rồi ghi byte UTF-8:

    byte[] textBytes = text.getBytes(StandardCharsets.UTF_8);
    if (textBytes.length > MAX_TEXT_BYTES) {
        throw new IOException("Chuỗi quá dài");
    }

    out.writeInt(textBytes.length); // Độ dài 32 bit big-endian
    out.write(textBytes);

Bên đọc phải kiểm tra độ dài trước khi cấp phát:

    int length = in.readInt();
    if (length < 0 || length > MAX_TEXT_BYTES) {
        throw new IOException("Độ dài chuỗi không hợp lệ");
    }

    byte[] textBytes = new byte[length];
    in.readFully(textBytes);
    String text = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(textBytes))
        .toString();

Đoạn mã giải mã có thể ném `CharacterCodingException`; phương thức bao quanh nên khai báo hoặc chuyển đổi ngoại lệ đó thành lỗi định dạng phù hợp.

Nếu dùng trường độ dài 16 bit không dấu, hãy kiểm tra giá trị trong khoảng `0..65535` trước khi gọi `writeShort`. `writeShort` ghi 16 bit thấp; nó không tự từ chối một giá trị vượt phạm vi unsigned mà định dạng mong muốn.

## 10. Header, version và khả năng tương thích

Một định dạng nhị phân dùng lâu dài nên có header giúp bên đọc nhận diện dữ liệu và quyết định cách diễn giải.

Header thường chứa:

- **Magic number:** một chuỗi byte hoặc số cố định để nhận diện loại tệp.
- **Version:** phiên bản định dạng.
- **Flags:** các bit bật/tắt tính năng đã được định nghĩa.
- **Record count hoặc total length:** nếu cần xác định phạm vi dữ liệu.
- **Checksum hoặc hash:** nếu định dạng cần kiểm tra hỏng dữ liệu.

Bên đọc nên xác minh magic trước khi diễn giải các trường tiếp theo. Nếu version không được hỗ trợ, hãy báo lỗi rõ ràng hoặc chuyển sang bộ đọc tương thích đã được triển khai. Không nên đoán định dạng từ kích thước tệp hoặc cố đọc tiếp bằng schema hiện tại.

Khi mở rộng định dạng:

- Giữ nguyên ý nghĩa các trường đã công bố.
- Chỉ dùng bit dự trữ theo quy tắc đã định nghĩa.
- Quy định bên đọc xử lý trường chưa biết như thế nào.
- Không thay đổi byte order giữa các version mà không có chỉ báo rõ ràng.
- Nếu cần thay đổi lớn, tăng version hoặc định nghĩa một container format mới.

Một định dạng có version vẫn cần chính sách tương thích: ứng dụng mới có thể đọc version cũ hay không, ứng dụng cũ gặp version mới phải làm gì và quy trình nâng cấp dữ liệu có an toàn khi bị gián đoạn hay không.

## 11. Kiểm tra tính đúng đắn của dữ liệu nhị phân

Kiểm tra round-trip (ghi rồi đọc lại) là cần thiết nhưng chưa đủ. Nếu cả bộ ghi và bộ đọc cùng mắc một lỗi về byte order hoặc kích thước, round-trip vẫn có thể thành công trong khi tệp không tương thích với hệ thống khác.

Nên có các nhóm kiểm thử sau:

### 11.1. Test vector byte cố định

Chọn một giá trị dễ nhận biết như `0x01020304`, xác định trước byte mong đợi rồi so sánh với kết quả thực tế:

    byte[] expected = {
        0x01, 0x02, 0x03, 0x04
    };

    ByteBuffer buffer = ByteBuffer.allocate(4)
        .order(ByteOrder.BIG_ENDIAN);
    buffer.putInt(0x01020304);

    if (!Arrays.equals(expected, buffer.array())) {
        throw new AssertionError("Sai byte order");
    }

Test vector cố định giúp phát hiện trường hợp bên ghi và bên đọc vô tình cùng dùng sai quy ước.

### 11.2. Trường hợp biên

Kiểm tra các giá trị ở biên của kiểu dữ liệu:

- `0`, `1`, giá trị lớn nhất và nhỏ nhất của số nguyên có dấu.
- Giá trị unsigned lớn nhất mà định dạng cho phép.
- Chuỗi rỗng, chuỗi dài tối đa và chuỗi có ký tự nhiều byte trong UTF-8.
- Payload rỗng và payload ở giới hạn cho phép.
- Giá trị số thực đặc biệt nếu định dạng hỗ trợ chúng.

### 11.3. Dữ liệu lỗi và tệp bị cắt

Bên đọc cần được kiểm tra với:

- Magic number không đúng.
- Version không được hỗ trợ.
- Flags có bit chưa định nghĩa.
- Độ dài âm, quá lớn hoặc vượt quá số byte còn lại.
- UTF-8 không hợp lệ.
- Tệp kết thúc giữa header hoặc payload.
- Byte dư sau bản ghi cuối nếu định dạng không cho phép.

Các tình huống này phải dẫn đến lỗi định dạng rõ ràng. Tránh tiếp tục với giá trị mặc định hoặc trả về bản ghi có vẻ hợp lệ nhưng thiếu trường.

### 11.4. Kiểm thử tương thích

Nếu tệp được trao đổi với ứng dụng khác, nên tạo test vector độc lập hoặc chương trình tham chiếu ở ngôn ngữ khác. Cả hai phía phải đọc cùng một dãy byte cố định và tạo ra cùng giá trị. Điều này đặc biệt quan trọng với unsigned integer, floating point, charset và endianness.

## 12. Đọc ghi nhị phân và độ bền của tệp

Định dạng byte đúng không tự bảo đảm dữ liệu đã được ghi nguyên tử hoặc bền vững sau sự cố. Cần phân biệt ba lớp vấn đề:

- **Định dạng:** byte có được diễn giải đúng theo schema hay không.
- **Tính toàn vẹn:** nội dung có bị thiếu, thay đổi hoặc hỏng hay không.
- **Độ bền:** dữ liệu đã được đồng bộ xuống thiết bị và có thể tồn tại qua sự cố hay chưa.

Với bản ghi quan trọng, quy trình lưu có thể ghi nội dung nhị phân vào tệp tạm, kiểm tra kết quả, gọi cơ chế đồng bộ thích hợp trên `FileChannel` khi yêu cầu độ bền cao, rồi di chuyển tệp tạm sang tên đích bằng `ATOMIC_MOVE` nếu nhà cung cấp hỗ trợ. Tính nguyên tử của đổi tên và độ bền sau mất điện là hai bảo đảm riêng; cần kiểm tra hành vi của hệ điều hành, hệ thống tệp và thiết bị triển khai.

Checksum hoặc hash có thể giúp phát hiện nội dung bị thay đổi ngoài dự kiến. Tuy nhiên, checksum không tự sửa được dữ liệu và cũng không thay thế backup. Bản sao lưu cần giữ đủ byte, metadata cần thiết và thông tin version để có thể đọc lại bằng bộ giải mã phù hợp.

## 13. Ví dụ tổng hợp: ghi và đọc header little-endian

Ví dụ ngắn sau minh họa việc ghi một header bằng `ByteBuffer` theo little-endian và đọc lại với cùng quy ước:

    import java.nio.ByteBuffer;
    import java.nio.ByteOrder;

    public class LittleEndianHeader {
        public static void main(String[] args) {
            ByteBuffer output = ByteBuffer.allocate(8)
                .order(ByteOrder.LITTLE_ENDIAN);

            output.putInt(0x01020304);
            output.putInt(300);

            byte[] bytes = output.array();

            ByteBuffer input = ByteBuffer.wrap(bytes)
                .order(ByteOrder.LITTLE_ENDIAN);

            int marker = input.getInt();
            int count = input.getInt();

            System.out.printf("marker=%08X, count=%d%n", marker, count);
        }
    }

Nếu đổi byte order của buffer đọc sang big-endian, các giá trị sẽ khác. Điều này cho thấy byte order là một phần của định dạng và phải được cấu hình nhất quán ở mọi nơi đọc/ghi.

## 14. Nguyên tắc cần ghi nhớ

- Xem định dạng nhị phân là hợp đồng byte rõ ràng giữa bên ghi và bên đọc.
- Ghi rõ kiểu, số bit, tính signed/unsigned, thứ tự trường và byte order.
- Endianness chỉ quy định thứ tự byte trong một giá trị nhiều byte.
- `DataOutputStream` và `DataInputStream` dùng big-endian cho các phương thức kiểu nguyên thủy.
- Dùng `ByteBuffer.order(ByteOrder.BIG_ENDIAN)` hoặc `LITTLE_ENDIAN` để thể hiện rõ quy ước.
- Không giả định một lần `InputStream.read` hoặc `FileChannel.read` sẽ đọc đủ dữ liệu.
- Dùng `readFully` hoặc vòng lặp để lấy đủ số byte đã được định nghĩa.
- Kiểm tra độ dài trước khi cấp phát bộ nhớ hoặc đọc payload.
- Quy định charset và độ dài byte cho chuỗi; không nhầm `writeUTF` với UTF-8 tiêu chuẩn.
- Dùng magic number, version, flags và checksum khi định dạng cần nhận diện, mở rộng hoặc kiểm tra hỏng dữ liệu.
- Kiểm thử bằng byte vector cố định, dữ liệu biên, dữ liệu lỗi và bộ đọc độc lập.
- Phân biệt định dạng đúng với tính nguyên tử và độ bền của thao tác ghi tệp.

Khi kiểu dữ liệu và thứ tự byte được mô tả tường minh, tệp nhị phân có thể được đọc ổn định qua nhiều lần chạy, nhiều phiên bản ứng dụng và nhiều nền tảng. Đây là nền tảng để xây dựng kho dữ liệu Java có khả năng kiểm tra, di chuyển, backup và phục hồi đáng tin cậy.
