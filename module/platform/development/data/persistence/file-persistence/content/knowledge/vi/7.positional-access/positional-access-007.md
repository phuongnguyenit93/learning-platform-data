# Thiết kế truy cập bản ghi theo độ lệch byte

Khi một tệp chứa hàng triệu bản ghi, đọc tuần tự từ đầu tệp mỗi lần cần tìm một bản ghi có thể tốn nhiều thời gian. Nếu ứng dụng biết chính xác vị trí byte của bản ghi, nó có thể chuyển thẳng đến vị trí đó và chỉ đọc phần dữ liệu cần thiết. Cách làm này gọi là **truy cập theo vị trí** (positional access).

Trong Java, **FileChannel** hỗ trợ đọc và ghi tại một độ lệch byte cụ thể mà không cần thay đổi vị trí hiện tại của channel. Để dùng hiệu quả, ứng dụng phải thiết kế định dạng bản ghi, quy tắc tính offset, cách kiểm tra dữ liệu và cơ chế phối hợp khi nhiều bên cùng truy cập. Một offset tính sai vài byte có thể khiến ứng dụng đọc nhầm bản ghi hoặc ghi đè lên dữ liệu lân cận.

Bài học này tập trung vào cách tổ chức bản ghi theo vị trí trong tệp dữ liệu bền vững: khi nào dùng bản ghi cố định, khi nào cần chỉ mục cho bản ghi biến độ dài, cách dùng ByteBuffer và FileChannel, và cách bảo vệ dữ liệu trước ghi dở hoặc truy cập đồng thời.

## 1. Truy cập tuần tự và truy cập theo vị trí

Với truy cập tuần tự, ứng dụng đọc từ đầu tệp, phân tích từng bản ghi cho đến khi gặp bản ghi cần tìm. Cách này đơn giản và phù hợp khi cần xử lý toàn bộ tệp, nhưng thời gian tìm kiếm tăng theo số bản ghi phải đi qua.

Với truy cập theo vị trí, ứng dụng tính offset của bản ghi rồi đọc trực tiếp tại vị trí đó. Nếu mọi bản ghi có cùng kích thước, offset có thể được tính từ chỉ số bản ghi mà không cần quét các bản ghi trước.

~~~text
Tệp có các bản ghi cùng kích thước

Header       Record 0       Record 1       Record 2       Record 3
+----------+--------------+--------------+--------------+--------------+
| 16 byte  |   24 byte    |   24 byte    |   24 byte    |   24 byte    |
+----------+--------------+--------------+--------------+--------------+
             ^                             ^
             |                             |
        offset(0)                      offset(2)

offset(i) = HEADER_SIZE + i * RECORD_SIZE
~~~

Truy cập theo vị trí đặc biệt hữu ích khi ứng dụng thường xuyên đọc hoặc cập nhật một số bản ghi riêng lẻ, chẳng hạn tra cứu hồ sơ theo ID, cập nhật một slot tồn kho hoặc đọc một trang dữ liệu trong tệp chỉ mục.

| Đặc điểm | Tuần tự | Theo vị trí |
|---|---|---|
| Cách tìm bản ghi | Đọc và bỏ qua các bản ghi trước | Tính offset hoặc tra chỉ mục |
| Phù hợp | Quét toàn bộ, import/export, replay journal | Tra cứu ngẫu nhiên, cập nhật một vùng |
| Yêu cầu định dạng | Có thể chỉ cần dấu phân cách | Cần vị trí hoặc chỉ mục đáng tin cậy |
| Rủi ro chính | Chi phí quét tăng theo dữ liệu | Offset sai, ghi chồng vùng, dữ liệu bị ghi dở |

Hai cách không loại trừ nhau. Một ứng dụng có thể dùng quét tuần tự để xây dựng chỉ mục lúc khởi động, rồi dùng truy cập theo vị trí cho các yêu cầu tra cứu sau đó.

## 2. Thiết kế bố cục tệp trước khi tính offset

Offset chỉ có ý nghĩa khi định dạng tệp được xác định rõ. Một định dạng nhị phân nên mô tả ít nhất:

- Header của tệp: magic number, phiên bản định dạng, kích thước bản ghi hoặc các tham số cần thiết để đọc tệp.
- Thứ tự byte (endianness) cho số nguyên và số thực.
- Kích thước và vị trí từng trường trong bản ghi.
- Quy tắc biểu diễn chuỗi, giá trị null, trường tùy chọn và vùng dự phòng.
- Cách phát hiện dữ liệu hỏng: checksum, độ dài, version hoặc marker.
- Quy tắc mở rộng định dạng và cách tương thích với phiên bản cũ.

Ví dụ, một tệp có header 16 byte, sau đó là các bản ghi cố định 24 byte. Mỗi bản ghi có bố cục:

| Offset trong bản ghi | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 4 byte | magic | Nhận diện loại bản ghi |
| 4 | 4 byte | version | Phiên bản cấu trúc bản ghi |
| 8 | 8 byte | id | Định danh bản ghi |
| 16 | 4 byte | quantity | Số lượng |
| 20 | 4 byte | CRC32C | Kiểm tra 20 byte đầu |
| | **24 byte** | **Tổng** | Kích thước cố định |

Đây là một ví dụ minh họa; ứng dụng thực tế phải chọn trường và giới hạn theo nghiệp vụ. Trước khi phát hành định dạng, cần ghi rõ cách xử lý byte dự phòng, version chưa hỗ trợ và cách nâng cấp tệp.

### Chọn thứ tự byte

ByteBuffer mặc định dùng BIG_ENDIAN. Dù vậy, nên đặt thứ tự byte tường minh để định dạng không phụ thuộc vào giả định ngầm:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(24)
        .order(ByteOrder.BIG_ENDIAN);
~~~

BIG_ENDIAN lưu byte có trọng số cao trước; LITTLE_ENDIAN lưu byte có trọng số thấp trước. Điều quan trọng là mọi thành phần đọc và ghi cùng tuân thủ một quy tắc. Không dùng thứ tự byte gốc của CPU làm định dạng tệp nếu muốn dữ liệu có thể đọc nhất quán trên các nền tảng khác nhau.

### Không lấy độ dài ký tự làm offset byte

Offset của FileChannel được tính bằng byte. Với văn bản UTF-8, một ký tự có thể chiếm từ một đến nhiều byte. Do đó, String.length() hoặc số ký tự không cho biết vị trí byte của bản ghi trong tệp.

Nếu tệp chứa văn bản, ứng dụng phải tính offset từ byte đã mã hóa hoặc xây dựng chỉ mục trong lúc quét tệp. Với dữ liệu cần truy cập ngẫu nhiên thường xuyên, định dạng nhị phân có trường độ dài rõ ràng hoặc một chỉ mục byte riêng thường dễ kiểm soát hơn.

## 3. Tính offset cho bản ghi có kích thước cố định

Nếu header chiếm H byte và mỗi bản ghi chiếm R byte, bản ghi có chỉ số i bắt đầu tại:

\[
offset(i) = H + i \times R
\]

Chỉ số bắt đầu từ 0. Ví dụ với header 16 byte và record 24 byte:

| Chỉ số bản ghi | Offset bắt đầu |
|---:|---:|
| 0 | 16 |
| 1 | 40 |
| 2 | 64 |
| 3 | 88 |

Không nên tính offset bằng phép nhân và cộng thông thường mà bỏ qua tràn số. Với tệp lớn, chỉ số và offset phải dùng kiểu long. Java cung cấp Math.multiplyExact và Math.addExact để phát hiện tràn:

~~~java
static final long HEADER_SIZE = 16L;
static final int RECORD_SIZE = 24;

static long offsetOf(long recordIndex) {
    if (recordIndex < 0) {
        throw new IllegalArgumentException("Chỉ số bản ghi không hợp lệ");
    }

    long relative = Math.multiplyExact(recordIndex, (long) RECORD_SIZE);
    return Math.addExact(HEADER_SIZE, relative);
}
~~~

Nếu dữ liệu đến từ người dùng hoặc một chỉ mục có thể bị hỏng, hãy kiểm tra cả miền giá trị của recordIndex trước khi tính offset. Phát hiện tràn số không thay thế kiểm tra offset có nằm trong kích thước tệp hay không.

Trước khi đọc một bản ghi hoàn chỉnh, cần xác nhận:

1. Header đã tồn tại và hợp lệ.
2. Offset không âm và không vượt giới hạn kiểu số.
3. Toàn bộ vùng từ offset đến offset + RECORD_SIZE nằm trong tệp.
4. Kích thước phần dữ liệu sau header chia hết cho RECORD_SIZE nếu định dạng yêu cầu tệp chỉ chứa các bản ghi hoàn chỉnh.

Không dùng phép cộng offset + size mà không xét tràn. Có thể kiểm tra bằng cách so sánh offset với fileSize - RECORD_SIZE sau khi đã bảo đảm fileSize đủ lớn.

## 4. Đọc tại offset bằng FileChannel

FileChannel có các phương thức đọc/ghi theo vị trí:

- read(ByteBuffer dst, long position) đọc từ offset được chỉ định.
- write(ByteBuffer src, long position) ghi từ offset được chỉ định.

Các phương thức này không thay đổi vị trí hiện tại của channel. Điều đó giúp nhiều thao tác có thể dùng cùng channel mà không cần lần lượt gọi position(offset) rồi đọc hoặc ghi. Tuy nhiên, nó không tự đồng bộ nhiều luồng hay bảo vệ dữ liệu khỏi cập nhật đồng thời.

Một lần gọi read không nhất thiết lấp đầy buffer. Cần lặp cho đến khi buffer đầy hoặc gặp EOF:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFully(
        FileChannel channel, ByteBuffer destination, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Offset âm");
    }

    long position = offset;
    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Tệp kết thúc giữa bản ghi");
        }
        if (count == 0) {
            throw new IOException("Đọc tệp không tiến triển");
        }
        position = Math.addExact(position, count);
    }
}
~~~

Khi đọc thành công, buffer đã được lấp đầy và position của buffer nằm ở cuối dữ liệu. Trước khi giải mã, gọi flip() để chuyển buffer sang chế độ đọc:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE);
readFully(channel, buffer, offset);
buffer.flip();
~~~

Đối với tệp thông thường, đọc theo FileChannel thường có tiến triển khi buffer còn chỗ. Vòng lặp vẫn phải xử lý EOF và không được giả định một lần read luôn trả về toàn bộ số byte yêu cầu.

## 5. Ghi tại offset bằng FileChannel

Tương tự, một lần positional write có thể chỉ ghi một phần buffer. Cần lặp đến khi toàn bộ dữ liệu được ghi:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(
        FileChannel channel, ByteBuffer source, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("Offset âm");
    }

    long position = offset;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Ghi tệp không tiến triển");
        }
        position = Math.addExact(position, count);
    }
}
~~~

Sau khi ghi xong, buffer đã được tiêu thụ hết. Với dữ liệu cần yêu cầu đồng bộ xuống thiết bị lưu trữ, gọi channel.force(true) theo chính sách độ bền của ứng dụng. force yêu cầu đồng bộ nội dung và metadata của tệp; mức bảo đảm thực tế vẫn phụ thuộc hệ điều hành, hệ thống tệp, thiết bị và bộ đệm phần cứng.

Ghi thành công toàn bộ buffer chỉ xác nhận các lời gọi ghi đã hoàn tất theo API. Nó không bảo đảm một bản ghi được cập nhật nguyên tử khi mất điện hoặc tiến trình bị dừng giữa các lần ghi. Phần kiểm soát tính toàn vẹn và phục hồi được trình bày ở các mục sau.

## 6. Mã hóa và giải mã bản ghi với ByteBuffer

Một định dạng cố định cần có đúng một nơi định nghĩa kích thước và thứ tự trường. Ví dụ dưới đây dùng bản ghi 24 byte gồm magic, version, ID, số lượng và CRC32C. CRC kiểm tra 20 byte đầu, giúp phát hiện nhiều dạng hỏng dữ liệu.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

static final int RECORD_MAGIC = 0x52454331;
static final int RECORD_VERSION = 1;

static byte[] encodeRecord(long id, int quantity) {
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE)
            .order(ByteOrder.BIG_ENDIAN);

    buffer.putInt(RECORD_MAGIC);
    buffer.putInt(RECORD_VERSION);
    buffer.putLong(id);
    buffer.putInt(quantity);

    CRC32C crc = new CRC32C();
    crc.update(buffer.array(), 0, 20);
    buffer.putInt((int) crc.getValue());

    return buffer.array();
}

static InventoryRecord decodeRecord(byte[] bytes) throws IOException {
    if (bytes.length != RECORD_SIZE) {
        throw new IOException("Kích thước bản ghi không hợp lệ");
    }

    CRC32C crc = new CRC32C();
    crc.update(bytes, 0, 20);
    int expectedCrc = ByteBuffer.wrap(bytes, 20, 4)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();

    if ((int) crc.getValue() != expectedCrc) {
        throw new IOException("Checksum bản ghi không hợp lệ");
    }

    ByteBuffer buffer = ByteBuffer.wrap(bytes)
            .order(ByteOrder.BIG_ENDIAN);

    int magic = buffer.getInt();
    int version = buffer.getInt();
    long id = buffer.getLong();
    int quantity = buffer.getInt();

    if (magic != RECORD_MAGIC) {
        throw new IOException("Magic number không hợp lệ");
    }
    if (version != RECORD_VERSION) {
        throw new IOException("Phiên bản bản ghi chưa được hỗ trợ");
    }
    if (quantity < 0) {
        throw new IOException("Số lượng không hợp lệ");
    }

    return new InventoryRecord(id, quantity);
}
~~~

Trong ví dụ, InventoryRecord là kiểu dữ liệu của ứng dụng, có thể được khai báo thành class hoặc record tùy phiên bản Java. CRC32C có trong JDK từ Java 9. Nếu dự án dùng Java 8, cần chọn thuật toán hoặc thư viện tương thích và giữ nguyên quy tắc checksum của định dạng.

Checksum giúp phát hiện dữ liệu bị hỏng; nó không sửa được dữ liệu và không phải cơ chế xác thực chống sửa đổi có chủ đích. Nếu cần chống giả mạo, phải dùng MAC hoặc chữ ký số với khóa được bảo vệ.

## 7. Đọc một bản ghi cố định hoàn chỉnh

Kết hợp offset, readFully và decodeRecord để đọc bản ghi:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static InventoryRecord readRecord(
        FileChannel channel, long recordIndex) throws IOException {
    long offset = offsetOf(recordIndex);
    long fileSize = channel.size();

    if (fileSize < HEADER_SIZE
            || offset > fileSize - RECORD_SIZE) {
        throw new EOFException("Bản ghi nằm ngoài phạm vi tệp");
    }

    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE);
    readFully(channel, buffer, offset);
    return decodeRecord(buffer.array());
}
~~~

Đoạn mã giả định header đã được đọc và xác thực trước đó, và offsetOf cùng RECORD_SIZE dùng chung một định nghĩa định dạng. Nếu tệp chứa header không hợp lệ, không được tiếp tục tính offset như thể header có kích thước đúng.

Khi mở tệp:

~~~java
try (FileChannel channel = FileChannel.open(
        dataFile, StandardOpenOption.READ)) {
    InventoryRecord record = readRecord(channel, 125L);
}
~~~

Channel chỉ đọc không thể dùng để cập nhật bản ghi. Khi cần đọc và ghi, mở với cả READ và WRITE; việc cấp quyền hệ thống tệp vẫn phải cho phép thao tác đó.

## 8. Cập nhật bản ghi tại chỗ

Nếu bản ghi có kích thước cố định, có thể mã hóa phiên bản mới rồi ghi tại offset tương ứng:

~~~java
static void updateRecord(
        FileChannel channel,
        long recordIndex,
        long id,
        int quantity) throws IOException {
    long offset = offsetOf(recordIndex);
    long fileSize = channel.size();

    if (fileSize < HEADER_SIZE
            || offset > fileSize - RECORD_SIZE) {
        throw new EOFException("Không có slot bản ghi cần cập nhật");
    }

    byte[] bytes = encodeRecord(id, quantity);
    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    writeFully(channel, buffer, offset);
    channel.force(true);
}
~~~

Đoạn mã minh họa cách ghi; trước khi dùng trong ứng dụng nhiều tiến trình, phải đặt thao tác trong giao thức khóa phù hợp. Cần xác minh ID của bản ghi hiện tại và quy tắc nghiệp vụ trước khi thay thế. Nếu chỉ số bản ghi được suy ra từ ID, ứng dụng cần chỉ mục ánh xạ ID sang offset thay vì giả định ID chính là recordIndex.

Không nên thay đổi kích thước bản ghi tùy tiện. Khi bản ghi mới dài hơn slot, nó có thể ghi đè sang bản ghi kế tiếp. Khi bản ghi ngắn hơn, phần byte cũ còn lại có thể bị hiểu nhầm là dữ liệu hợp lệ. Với định dạng cố định, phải mã hóa đúng RECORD_SIZE byte, kể cả các trường reserved hoặc padding.

## 9. Bản ghi biến độ dài cần chỉ mục

Nếu bản ghi có độ dài thay đổi, không thể tính offset bằng một phép nhân cố định. Ví dụ, một bản ghi JSON có thể dài 80 byte, bản ghi kế tiếp 240 byte và bản ghi tiếp theo 115 byte. Muốn tìm bản ghi thứ n, ứng dụng phải:

- Quét từ đầu và đọc trường length của từng bản ghi trước đó; hoặc
- Duy trì một chỉ mục lưu offset và độ dài của từng bản ghi; hoặc
- Dùng cấu trúc trang/slot có chỉ mục nội bộ để định vị bản ghi.

Một khung bản ghi biến độ dài thường có dạng:

~~~text
+-------------+-----------+-------------------+--------------+
| Length      | Version   | Payload           | Checksum     |
| 4 byte      | 4 byte    | N byte            | 4 byte       |
+-------------+-----------+-------------------+--------------+
~~~

Reader phải kiểm tra length không âm, không vượt giới hạn cấu hình và toàn bộ khung nằm trong kích thước tệp trước khi cấp phát buffer. Nếu không giới hạn length, một tệp hỏng có thể khai báo kích thước cực lớn và khiến ứng dụng cấp phát quá nhiều bộ nhớ.

Một chỉ mục đơn giản có thể ánh xạ ID sang offset:

| ID | Offset byte | Length | Version |
|---:|---:|---:|---:|
| 1001 | 16 | 92 | 1 |
| 1002 | 112 | 240 | 1 |
| 1003 | 356 | 115 | 1 |

Khi cập nhật hoặc compaction làm thay đổi vị trí bản ghi, chỉ mục cũng phải được cập nhật nhất quán. Có thể ghi lại chỉ mục bằng ghi thay thế, dùng journal để phục hồi hoặc tái tạo chỉ mục bằng cách quét các khung hợp lệ trong tệp dữ liệu.

Với dữ liệu lớn, chỉ mục có thể là bảng offset cố định, sparse index hoặc cấu trúc nhiều tầng. Sparse index lưu offset cho mỗi nhóm bản ghi, giúp giảm dung lượng chỉ mục nhưng vẫn phải quét một đoạn nhỏ từ điểm gần nhất.

## 10. Đọc và ghi theo vị trí không thay thế khóa

Positional I/O không dùng vị trí hiện tại của channel, nhưng hai tiến trình vẫn có thể cùng đọc hoặc ghi một vùng byte. Nếu một bên đang cập nhật bản ghi, bên còn lại có thể đọc đúng lúc dữ liệu mới chỉ được ghi một phần.

Một số cách phối hợp:

- Dùng một writer duy nhất và đưa các yêu cầu cập nhật qua hàng đợi.
- Dùng FileLock trên vùng dữ liệu hoặc toàn bộ tệp; mọi tiến trình phải tuân thủ cùng giao thức.
- Dùng khóa trong JVM để điều phối các luồng trong cùng tiến trình, kết hợp FileLock khi cần phối hợp giữa các tiến trình.
- Dùng snapshot hoặc copy-on-write để reader tiếp tục đọc phiên bản ổn định trong khi writer chuẩn bị phiên bản mới.

FileLock là khóa do hệ điều hành quản lý. Tính advisory hay mandatory và hành vi trên network filesystem phụ thuộc nền tảng. Trên nhiều hệ thống, tiến trình khác phải tự nguyện tuân thủ khóa. Trong cùng JVM, các khóa chồng lấn có thể gây OverlappingFileLockException; FileLock không thay thế mutex cho các luồng trong tiến trình.

Ví dụ khóa toàn bộ tệp trong lúc cập nhật:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateWithFileLock(
        Path file, long index, long id, int quantity)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
                 file, StandardOpenOption.READ, StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        updateRecord(channel, index, id, quantity);
    }
}
~~~

Ví dụ giả định mọi tiến trình đọc/ghi liên quan đều tuân thủ cùng khóa. Nếu nhiều luồng trong một JVM cùng gọi phương thức này, cần thêm khóa nội bộ như ReentrantLock để tránh xung đột khóa chồng lấn. Khóa toàn tệp đơn giản nhưng giảm mức đồng thời; khóa theo vùng có thể tăng khả năng song song nhưng phải thiết kế cẩn thận để không có vùng cập nhật giao nhau.

Nếu reader cần tránh đọc một bản ghi đang được sửa, reader phải tham gia giao thức khóa hoặc dùng cơ chế versioning phù hợp. Chỉ khóa writer là chưa đủ nếu reader không có quy tắc phối hợp.

## 11. Ghi tại chỗ có thể bị dở: checksum không phải giao dịch

Một bản ghi 24 byte có thể được ghi thành nhiều thao tác hệ thống. Nếu tiến trình bị dừng giữa chừng, một phần byte mới có thể đã thay thế byte cũ. CRC32C giúp phát hiện bản ghi không hợp lệ khi đọc lại, nhưng không biết phải khôi phục byte cũ như thế nào.

Với dữ liệu quan trọng, có thể chọn một trong các chiến lược:

1. **Write-ahead log:** ghi thông tin đủ để redo hoặc undo vào journal, đồng bộ journal trước khi cập nhật vùng dữ liệu chính; khi khởi động, replay giao dịch chưa hoàn tất theo sequence hoặc transaction ID.
2. **Hai slot luân phiên:** giữ hai bản của một trạng thái, mỗi bản có generation và checksum; ghi bản không hoạt động, force, xác thực rồi đánh dấu generation mới hợp lệ.
3. **Copy-on-write:** ghi phiên bản mới vào vùng khác, đồng bộ dữ liệu, rồi cập nhật một con trỏ hoặc manifest để công bố phiên bản.
4. **Append-only:** không sửa bản ghi cũ; ghi sự kiện mới ở cuối tệp và dựng trạng thái bằng replay, kết hợp snapshot định kỳ.

Mỗi phương án có chi phí về dung lượng, độ phức tạp và thời gian phục hồi. Lựa chọn phải dựa trên mức độ quan trọng của dữ liệu, tần suất cập nhật và giới hạn của hệ thống tệp.

## 12. Mở rộng tệp và kiểm tra vùng dữ liệu

Khi ghi tại offset vượt quá cuối tệp, một số hệ thống tệp cho phép tạo vùng trống (hole) hoặc mở rộng tệp. Các byte trong vùng chưa được ghi không được xem là một bản ghi hợp lệ. Không dùng thao tác ghi ở offset tùy ý như cách tạo bản ghi mới nếu chưa cập nhật header, số lượng bản ghi và chỉ mục.

Với tệp bản ghi cố định, kích thước hợp lệ thường có dạng:

\[
fileSize = HEADER\_SIZE + recordCount \times RECORD\_SIZE
\]

Khi mở tệp, hãy kiểm tra:

- Kích thước tệp ít nhất bằng header.
- Header có magic, version và record size được hỗ trợ.
- Phần dữ liệu sau header không chứa một đoạn dư không đủ tạo thành bản ghi, trừ khi định dạng có quy tắc xử lý rõ ràng.
- recordCount và offset không gây tràn số.
- Các checksum hoặc marker cần thiết hợp lệ trước khi tin vào bản ghi.

Nếu phát hiện phần đuôi không hoàn chỉnh, chỉ được truncate khi định dạng và quy trình phục hồi xác nhận đó là phần ghi dở cuối cùng. Lỗi checksum ở giữa tệp có thể chỉ ra hỏng dữ liệu nghiêm trọng; không tự động cắt bỏ toàn bộ phần sau vì có thể làm mất nhiều bản ghi hợp lệ.

## 13. Tệp văn bản và offset theo byte

Truy cập theo vị trí vẫn có thể dùng với tệp văn bản, nhưng phải cẩn thận với encoding. Trong UTF-8, một ký tự có thể chiếm nhiều byte; offset ở giữa một chuỗi byte có thể không phải ranh giới ký tự hợp lệ.

Nếu tệp văn bản có bản ghi một dòng:

- Có thể quét một lần bằng luồng byte để xây dựng chỉ mục offset đầu dòng.
- Khi đọc tại offset, dùng decoder được cấu hình đúng charset và xác nhận ranh giới bản ghi.
- Không dùng số ký tự, chỉ số char trong String hoặc số dòng làm offset byte.
- Nếu nội dung có thể chứa ký tự xuống dòng bên trong một bản ghi, cần parser theo định dạng thay vì giả định mỗi dòng là một record.

Với tệp cần cập nhật ngẫu nhiên thường xuyên, cấu trúc nhị phân có kích thước và trường rõ ràng thường phù hợp hơn chỉnh sửa văn bản trực tiếp. Việc chèn hoặc xóa ký tự trong tệp văn bản có thể làm dịch chuyển offset của toàn bộ nội dung phía sau.

## 14. Kiểm thử truy cập theo vị trí

Các kiểm thử nên bao phủ cả công thức offset, định dạng và hành vi khi lỗi:

- Đọc bản ghi đầu tiên, bản ghi giữa, bản ghi cuối và chỉ số âm.
- Đọc tại offset đúng cuối tệp, vượt cuối tệp một byte và tệp bị cắt giữa bản ghi.
- Dùng chỉ số lớn khiến phép nhân hoặc phép cộng offset bị tràn.
- Thay đổi byte magic, version, trường dữ liệu và checksum để xác nhận reader từ chối dữ liệu sai.
- Ghi bản ghi có giá trị biên, sau đó đọc lại và so sánh từng trường.
- Chạy nhiều reader và writer; xác minh giao thức khóa ngăn cập nhật chồng lấn và reader không nhận bản ghi dở.
- Dừng tiến trình giữa thao tác ghi; kiểm tra journal, hai slot hoặc cơ chế phục hồi đã chọn.
- Thử tệp rỗng, header sai, record size không tương thích và phần đuôi chưa hoàn chỉnh.
- Chạy trên hệ thống tệp thực tế, bao gồm network filesystem nếu triển khai có sử dụng.

Nên có bài kiểm thử round-trip: mã hóa một bản ghi thành byte, ghi vào offset, đọc lại đúng số byte, giải mã và so sánh với dữ liệu ban đầu. Ngoài ra, kiểm thử với dữ liệu tệp đã bị sửa trực tiếp để bảo đảm checksum và các ràng buộc định dạng được áp dụng.

## 15. Quy trình thiết kế đề xuất

Khi xây dựng một kho dữ liệu truy cập theo vị trí, hãy đi theo trình tự:

1. Xác định workload: tỷ lệ đọc/ghi ngẫu nhiên, kích thước tệp, số bản ghi và số tiến trình cùng truy cập.
2. Chọn bản ghi cố định hay biến độ dài. Chọn cố định nếu kích thước trường có thể xác định trước; chọn biến độ dài khi cần tiết kiệm dung lượng hoặc nội dung thay đổi nhiều.
3. Định nghĩa header, version, byte order, kích thước trường, checksum và giới hạn dữ liệu.
4. Xác định công thức offset hoặc cấu trúc chỉ mục; kiểm tra tràn số và ranh giới tệp.
5. Dùng FileChannel positional read/write và vòng lặp đọc đủ/ghi đủ; không dựa vào một lần gọi.
6. Thiết kế khóa và quy tắc phối hợp reader/writer.
7. Chọn chiến lược phục hồi cho cập nhật dở: journal, hai slot, copy-on-write hoặc append-only.
8. Kiểm thử dữ liệu hỏng, lỗi giữa thao tác, cạnh tranh và phục hồi trên hệ thống tệp mục tiêu.

## Kết luận

Truy cập bản ghi theo độ lệch byte giúp định vị dữ liệu nhanh khi ứng dụng có định dạng và chỉ mục rõ ràng. Với bản ghi cố định, offset có thể tính bằng header cộng chỉ số nhân kích thước bản ghi; với bản ghi biến độ dài, cần quét hoặc tra chỉ mục. FileChannel positional I/O và ByteBuffer cung cấp công cụ đọc ghi trực tiếp, nhưng ứng dụng vẫn phải kiểm tra ranh giới, byte order, version, checksum, khóa và khả năng phục hồi. Thiết kế tốt biến offset thành một phần có kiểm soát của định dạng tệp, thay vì một con số rời rạc được tính tùy tiện trong mã nguồn.
