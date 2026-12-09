# Thay đổi độ dài tệp và kiểm tra ranh giới truy cập

## Mục tiêu của bài học

Khi lưu dữ liệu bằng tệp, ứng dụng đôi khi cần đọc hoặc ghi một vùng byte cụ thể, cập nhật một bản ghi tại vị trí đã biết, cắt bỏ phần dữ liệu cũ hoặc mở rộng tệp để dành chỗ cho nội dung mới. Các thao tác này đòi hỏi hiểu rõ vị trí hiện tại, kích thước tệp, ranh giới hợp lệ và hành vi khi truy cập vượt quá cuối tệp.

Java NIO cung cấp FileChannel để thao tác với tệp theo vị trí. Ngoài cách đọc và ghi tuần tự thông qua vị trí hiện tại của channel, FileChannel còn có các phương thức positional read/write nhận vị trí tường minh. Nhờ đó, ứng dụng có thể truy cập một vùng dữ liệu mà không phải thay đổi con trỏ vị trí chung của channel.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, truy cập theo vị trí hữu ích khi lưu bản ghi có kích thước cố định, cập nhật một phần header, đọc một vùng dữ liệu theo offset hoặc quản lý tệp nhật ký. Tuy nhiên, việc ghi đúng offset không tự bảo đảm dữ liệu nguyên tử hay nhất quán. Ứng dụng vẫn cần kiểm tra ranh giới, phối hợp truy cập đồng thời và có chiến lược khôi phục khi thao tác thất bại.

Bài học này trình bày:

- Phân biệt vị trí hiện tại, offset và kích thước tệp.
- Đọc/ghi theo vị trí bằng FileChannel.
- Kiểm tra vùng byte theo quy ước khoảng nửa mở.
- Tránh tràn số khi tính offset và độ dài.
- Phân biệt truncate với mở rộng tệp.
- Xử lý EOF và ghi vượt cuối tệp.
- Đồng bộ truy cập khi nhiều luồng hoặc tiến trình cùng thay đổi tệp.
- Kiểm thử ranh giới và các trường hợp lỗi.

## 1. Vị trí, offset và kích thước tệp

Một tệp có thể được xem như một dãy byte có vị trí bắt đầu từ 0. Nếu kích thước tệp là 8 byte, các offset chứa dữ liệu là 0 đến 7; vị trí 8 là ngay sau byte cuối cùng.

~~~text
Offset:   0   1   2   3   4   5   6   7
Data:    [A] [B] [C] [D] [E] [F] [G] [H]
EOF:                                      ^
                                          8
Size = 8 bytes
~~~

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | API Java |
|---|---|---|
| Current position | Vị trí mà thao tác tuần tự tiếp theo sẽ đọc hoặc ghi | FileChannel.position() |
| Offset | Vị trí cụ thể mà một thao tác positional read/write sử dụng | Tham số position của read/write |
| File size | Số byte logic hiện có trong tệp | FileChannel.size() hoặc Files.size(path) |

Offset là một vị trí tính từ đầu tệp, không phải số thứ tự bản ghi trừ khi định dạng quy định như vậy. Muốn chuyển chỉ số bản ghi thành offset, ứng dụng phải biết kích thước header, kích thước bản ghi và công thức ánh xạ.

### Kích thước logic và dung lượng vật lý

Files.size(path) và FileChannel.size() trả về kích thước logic của tệp tính bằng byte. Con số này không nhất thiết bằng số byte thực sự được cấp phát trên thiết bị. Một tệp sparse có thể có kích thước logic lớn nhưng chỉ một số vùng được cấp phát vật lý.

Khi kiểm tra ranh giới đọc, hãy dùng kích thước logic. Không suy ra vị trí EOF từ dung lượng đĩa đã cấp phát.

## 2. Vị trí tuần tự và truy cập theo vị trí

### Vị trí tuần tự

FileChannel có một vị trí hiện tại. Khi đọc hoặc ghi tuần tự, vị trí được cập nhật theo số byte đã xử lý.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readSequentially(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(1024);

        int count;
        while ((count = channel.read(buffer)) != -1) {
            buffer.flip();
            processBytes(buffer);
            buffer.clear();
        }
    }
}
~~~

Mỗi lần đọc tiếp tục từ vị trí hiện tại. Điều này thuận tiện khi duyệt toàn bộ tệp theo thứ tự.

### Truy cập theo vị trí

FileChannel có overload nhận vị trí cụ thể:

- read(ByteBuffer dst, long position)
- write(ByteBuffer src, long position)

Các phương thức này sử dụng offset được truyền vào và không thay đổi vị trí hiện tại của channel. Điều này giúp nhiều thao tác đọc/ghi độc lập không phải liên tục gọi position() để thay đổi một con trỏ dùng chung.

~~~java
int count = channel.read(buffer, 128L);
~~~

Lệnh trên đọc từ offset 128. Vị trí tuần tự của channel không bị thay đổi bởi thao tác positional read này.

Gọi channel.position(128) chỉ di chuyển vị trí tuần tự; nó không làm tệp dài thêm. Nếu vị trí lớn hơn EOF, lần đọc tuần tự tiếp theo sẽ gặp EOF. Tệp chỉ tăng kích thước khi có thao tác ghi tạo ra byte ở vị trí mới.

Tuy nhiên, positional I/O không tự giải quyết xung đột dữ liệu. Hai luồng cùng ghi vào một vùng có thể ghi đè lên nhau; một luồng đọc trong lúc luồng khác truncate có thể nhận dữ liệu ngắn hơn dự kiến. Vẫn phải có giao thức phối hợp khi các vùng dữ liệu có quan hệ.

## 3. Quy ước vùng byte: khoảng nửa mở [start, end)

Một vùng dữ liệu nên được biểu diễn bằng offset bắt đầu và độ dài, hoặc bằng khoảng nửa mở [start, end). Khoảng này bao gồm start nhưng không bao gồm end.

Ví dụ vùng [2, 5) chứa các byte ở offset 2, 3 và 4:

~~~text
Offset:       0   1   2   3   4   5   6   7
Data:        [A] [B] [C] [D] [E] [F] [G] [H]
Range:                |-------|
Included:             [C] [D] [E]
Start = 2, End = 5, Length = 3
~~~

Công thức:

- end = start + length
- length = end - start
- vùng hợp lệ có start >= 0 và length >= 0
- end không được vượt quá kích thước tệp nếu thao tác yêu cầu đọc dữ liệu hiện có

Với tệp có size = 8:

| Yêu cầu | Kết quả |
|---|---|
| offset 0, length 8 | Đọc toàn bộ tệp |
| offset 7, length 1 | Đọc byte cuối cùng |
| offset 8, length 0 | Vùng rỗng ngay tại EOF |
| offset 8, length 1 | Vượt EOF, không đủ dữ liệu |
| offset 9, length 0 | Offset nằm ngoài EOF |
| offset -1, length 1 | Offset không hợp lệ |
| offset 3, length -1 | Độ dài không hợp lệ |

Cho phép vùng rỗng tại offset bằng size giúp biểu diễn một thao tác không đọc byte nào ở cuối tệp. Quy tắc này không có nghĩa là có thể đọc một byte bắt đầu tại EOF.

## 4. Kiểm tra ranh giới mà không bị tràn số

Một lỗi phổ biến là kiểm tra offset + length <= size. Nếu phép cộng tràn long, kết quả có thể trở thành số âm hoặc một giá trị nhỏ hơn thực tế.

Không nên viết:

~~~java
if (offset + length > size) {
    throw new EOFException();
}
~~~

Hãy xác thực từng thành phần trước, sau đó dùng phép trừ:

~~~java
import java.io.EOFException;

static void checkRange(long offset, long length, long size)
        throws EOFException {
    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException(
            "Offset và length không được âm"
        );
    }

    if (offset > size || length > size - offset) {
        throw new EOFException("Vùng yêu cầu vượt quá cuối tệp");
    }
}
~~~

Vì đã xác nhận offset không âm và offset <= size, phép trừ size - offset không bị âm hoặc tràn. So sánh length với phần còn lại giúp tránh phép cộng offset + length.

Cần phân biệt hai nhóm lỗi:

- Offset hoặc length âm là đầu vào không hợp lệ, thường dùng IllegalArgumentException.
- Vùng được yêu cầu vượt quá dữ liệu hiện có là EOF hoặc lỗi định dạng, tùy hợp đồng API.

Nếu API nhận end thay vì length, cũng phải kiểm tra end >= start trước khi tính end - start.

### Giới hạn cấp phát bộ nhớ

Ngay cả khi offset và length nằm trong kích thước tệp, không nên cấp phát một mảng cực lớn chỉ vì tệp lớn. Hãy đặt giới hạn cho kích thước vùng đọc hoặc xử lý theo buffer nhỏ.

Ví dụ một API đọc vùng có thể giới hạn mỗi lần tối đa 16 MiB. Đây là chính sách minh họa; hệ thống cần chọn giới hạn dựa trên kích thước bản ghi và ngân sách bộ nhớ.

## 5. Đọc một vùng byte bằng FileChannel

Ví dụ sau đọc một vùng có độ dài xác định. Method kiểm tra ranh giới trước khi cấp phát, sau đó lặp positional read cho đến khi nhận đủ byte.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static final int MAX_REGION_BYTES = 16 * 1024 * 1024;

static byte[] readRegion(
        FileChannel channel,
        long offset,
        int length) throws IOException {

    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException("Offset hoặc length không hợp lệ");
    }

    if (length > MAX_REGION_BYTES) {
        throw new IllegalArgumentException("Vùng đọc vượt giới hạn cho phép");
    }

    long size = channel.size();

    if (offset > size || (long) length > size - offset) {
        throw new EOFException("Vùng đọc vượt quá kích thước tệp");
    }

    ByteBuffer target = ByteBuffer.allocate(length);
    long position = offset;

    while (target.hasRemaining()) {
        int count = channel.read(target, position);

        if (count == -1) {
            throw new EOFException("Tệp bị rút ngắn trong khi đọc");
        }

        if (count == 0) {
            throw new IOException("Đọc không tiến triển");
        }

        position += count;
    }

    return target.array();
}
~~~

Kết quả là mảng chứa đúng length byte. Nếu length bằng 0, buffer không có byte cần đọc và trả về mảng rỗng.

Ví dụ gọi:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readHeaderAndRecord(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ)) {
        byte[] header = readRegion(channel, 0, 32);
        byte[] record = readRegion(channel, 128, 256);
    }
}
~~~

Trong ví dụ trên, header và record là hai vùng độc lập. Đọc vùng thứ hai không cần thay đổi vị trí tuần tự của channel.

### Vì sao vẫn kiểm tra EOF trong vòng lặp?

Hàm đã kiểm tra channel.size() trước khi đọc. Tuy nhiên, một tiến trình khác có thể truncate tệp sau lần kiểm tra kích thước và trước hoặc trong lúc đọc. Khi đó positional read có thể gặp EOF trước khi nhận đủ dữ liệu.

Kiểm tra kích thước ban đầu giúp từ chối yêu cầu đã vượt giới hạn tại thời điểm kiểm tra. Kiểm tra trong vòng lặp phát hiện thay đổi xảy ra sau đó. Muốn bảo vệ toàn bộ thao tác trước cập nhật đồng thời, cần khóa hoặc giao thức snapshot phù hợp.

## 6. Ghi một vùng byte theo vị trí

Positional write ghi từ offset được chỉ định. Một lần ghi có thể chỉ tiêu thụ một phần ByteBuffer, vì vậy cần lặp đến khi buffer hết dữ liệu.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFullyAt(
        FileChannel channel,
        ByteBuffer source,
        long offset) throws IOException {

    if (offset < 0) {
        throw new IllegalArgumentException("Offset không được âm");
    }

    long remaining = source.remaining();

    if (remaining > Long.MAX_VALUE - offset) {
        throw new IllegalArgumentException("Vùng ghi vượt giới hạn offset");
    }

    long position = offset;

    while (source.hasRemaining()) {
        int count = channel.write(source, position);

        if (count == 0) {
            throw new IOException("Ghi không tiến triển");
        }

        position += count;
    }
}
~~~

Kiểm tra remaining <= Long.MAX_VALUE - offset để bảo đảm vị trí tăng sau mỗi lần ghi không tràn số. Hàm cho phép ghi vượt EOF; FileChannel sẽ mở rộng tệp khi cần.

Ví dụ cập nhật một trường:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateStatus(Path file) throws IOException {
    byte[] encodedStatus = new byte[] { 1, 0, 0, 0 };

    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        writeFullyAt(channel, ByteBuffer.wrap(encodedStatus), 64);
    }
}
~~~

Đoạn mã ghi bốn byte bắt đầu ở offset 64. Trước khi dùng trong ứng dụng, cần kiểm tra offset 64 có đúng là vị trí của trường status theo định dạng tệp hay không.

### Ghi đủ byte không đồng nghĩa với cập nhật nguyên tử

Nếu tiến trình dừng sau khi chỉ ghi được một phần, bản ghi có thể ở trạng thái trộn giữa dữ liệu cũ và mới. Vòng lặp bảo đảm tiếp tục ghi khi API trả short write; nó không bảo vệ trước crash hoặc lỗi I/O giữa các lần ghi.

Nếu bản ghi phải được công bố như một đơn vị, hãy cân nhắc ghi tệp tạm rồi thay thế nguyên tử, dùng journal, double-buffer, generation hoặc checksum để phát hiện cập nhật dở dang. Lựa chọn phụ thuộc vào định dạng và phạm vi dữ liệu cần commit cùng nhau.

## 7. Truy cập bản ghi có kích thước cố định

Khi mọi bản ghi có cùng kích thước, có thể tính offset của bản ghi theo chỉ số.

Giả sử:

- Header chiếm H byte.
- Mỗi bản ghi chiếm R byte.
- Chỉ số bản ghi bắt đầu từ 0.

Offset của bản ghi i:

\[
offset(i) = H + i \times R
\]

Ví dụ header 64 byte, mỗi bản ghi 128 byte:

| Chỉ số | Offset | Vùng |
|---:|---:|---|
| 0 | 64 | [64, 192) |
| 1 | 192 | [192, 320) |
| 2 | 320 | [320, 448) |
| 3 | 448 | [448, 576) |

Dùng Math.multiplyExact và Math.addExact để phát hiện tràn số:

~~~java
static long recordOffset(
        long recordIndex,
        long headerSize,
        long recordSize) {

    if (recordIndex < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Tham số vị trí không hợp lệ");
    }

    try {
        long relative = Math.multiplyExact(recordIndex, recordSize);
        return Math.addExact(headerSize, relative);
    } catch (ArithmeticException e) {
        throw new IllegalArgumentException("Offset bản ghi bị tràn", e);
    }
}
~~~

Sau khi tính offset, vẫn phải kiểm tra toàn bộ vùng bản ghi nằm trong file size. Không chỉ kiểm tra byte đầu tiên.

~~~java
static byte[] readFixedRecord(
        FileChannel channel,
        long index,
        int headerSize,
        int recordSize) throws IOException {

    if (headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Kích thước không hợp lệ");
    }

    long offset = recordOffset(index, headerSize, recordSize);
    return readRegion(channel, offset, recordSize);
}
~~~

Mô hình này thuận tiện cho truy cập trực tiếp theo số thứ tự. Tuy nhiên, nếu một bản ghi thay đổi kích thước, các offset phía sau sẽ không còn đúng. Khi cần bản ghi có độ dài thay đổi, hãy dùng index, length prefix hoặc một cấu trúc phân trang phù hợp.

## 8. Thay đổi độ dài tệp bằng truncate

FileChannel.truncate(newSize) dùng để rút ngắn tệp. Nếu newSize nhỏ hơn kích thước hiện tại, dữ liệu sau vị trí newSize bị loại bỏ. Nếu newSize bằng hoặc lớn hơn kích thước hiện tại, phương thức không mở rộng tệp.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;

static void shrinkTo(FileChannel channel, long newSize)
        throws IOException {

    if (newSize < 0) {
        throw new IllegalArgumentException("Kích thước không được âm");
    }

    long currentSize = channel.size();

    if (newSize > currentSize) {
        throw new IllegalArgumentException(
            "truncate không dùng để mở rộng tệp"
        );
    }

    channel.truncate(newSize);
}
~~~

Ví dụ:

~~~text
Trước:
[A][B][C][D][E][F][G][H]   size = 8

truncate(5)

Sau:
[A][B][C][D][E]             size = 5
                           EOF
~~~

Các byte ở offset 5 trở đi không còn thuộc tệp. Nếu vị trí tuần tự hiện tại của channel lớn hơn kích thước mới, FileChannel điều chỉnh vị trí về kích thước mới.

### Khi nào nên truncate?

- Loại bỏ phần đuôi nhật ký chưa hoàn chỉnh sau recovery.
- Xóa dữ liệu cũ ở cuối tệp theo một chính sách lưu giữ.
- Thu gọn tệp sau khi di chuyển các bản ghi còn hiệu lực.
- Cắt tệp tạm trước khi ghi lại nội dung hoàn chỉnh.

Không nên truncate trước khi đã xác định chính xác offset cuối hợp lệ. Với dữ liệu quan trọng, hãy giữ backup hoặc journal để có thể điều tra và phục hồi nếu việc tính offset sai.

## 9. Mở rộng tệp: truncate không làm việc này

Nếu gọi truncate với kích thước lớn hơn hiện tại, tệp không được mở rộng. Muốn tăng kích thước, ứng dụng phải ghi dữ liệu tại một vị trí mới nằm sau EOF hoặc ghi tuần tự các byte cần thêm.

Ví dụ ghi một byte ở vị trí targetSize - 1 có thể làm kích thước logic tăng đến targetSize:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void extendByWritingLastByte(
        FileChannel channel,
        long targetSize) throws IOException {

    if (targetSize < 0) {
        throw new IllegalArgumentException("Kích thước không được âm");
    }

    long currentSize = channel.size();

    if (targetSize <= currentSize) {
        return;
    }

    ByteBuffer lastByte = ByteBuffer.wrap(new byte[] { 0 });
    writeFullyAt(channel, lastByte, targetSize - 1);
}
~~~

Cần hiểu rõ giới hạn của cách làm này: khi ghi tại vị trí lớn hơn EOF, tệp được mở rộng để chứa byte mới, nhưng giá trị của vùng khoảng trống giữa EOF cũ và byte mới không được Java bảo đảm là số 0 trên mọi implementation. Một số hệ thống tệp dùng sparse allocation và khi đọc hole có thể trả về zero, nhưng không nên dựa vào hành vi đó nếu định dạng yêu cầu byte 0 cụ thể.

### Mở rộng và điền số 0 một cách tường minh

Nếu định dạng yêu cầu mọi byte mới đều bằng 0, hãy ghi toàn bộ vùng mở rộng:

Ví dụ giả định không có writer khác thay đổi kích thước tệp trong lúc chạy. Trong ứng dụng nhiều tiến trình, hãy gọi dưới giao thức khóa đã thống nhất.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void extendWithZeros(
        FileChannel channel,
        long targetSize) throws IOException {

    if (targetSize < 0) {
        throw new IllegalArgumentException("Kích thước không được âm");
    }

    long position = channel.size();

    if (targetSize <= position) {
        return;
    }

    ByteBuffer zeros = ByteBuffer.allocate(8192);

    while (position < targetSize) {
        zeros.clear();

        int chunk = (int) Math.min(
            (long) zeros.capacity(),
            targetSize - position
        );
        zeros.limit(chunk);

        while (zeros.hasRemaining()) {
            int written = channel.write(zeros, position);

            if (written == 0) {
                throw new IOException("Ghi vùng zero không tiến triển");
            }

            position += written;
        }
    }
}
~~~

Phương thức này ghi zero theo từng khối 8 KiB, không cấp phát một mảng có kích thước bằng toàn bộ vùng mở rộng. Nó vẫn có thể để lại tệp được mở rộng một phần nếu xảy ra lỗi giữa chừng. Nếu kích thước mới phải được công bố nguyên tử, hãy tạo một tệp mới hoàn chỉnh rồi thay thế tệp hiện tại theo giao thức an toàn.

## 10. Kiểm tra EOF khi truy cập theo vị trí

Với positional read, offset là vị trí bắt đầu đọc. Nếu buffer còn chỗ và offset nằm tại hoặc sau EOF, FileChannel thường trả -1. Nếu buffer không còn chỗ, thao tác có thể trả 0 vì không cần đọc thêm.

Các trường hợp cần phân biệt:

| Trạng thái | Kết quả hoặc xử lý |
|---|---|
| Offset nằm trong tệp và còn dữ liệu | Đọc một phần hoặc toàn bộ dữ liệu |
| Offset đúng bằng size, buffer còn chỗ | EOF, thường trả -1 |
| Offset lớn hơn size, buffer còn chỗ | EOF, thường trả -1 |
| Buffer không còn chỗ | Không cần đọc, trả 0 |
| Đã kiểm tra size nhưng tệp bị truncate đồng thời | Lần đọc có thể kết thúc sớm hơn dự kiến |

Nếu định dạng yêu cầu đủ một vùng, EOF giữa vùng là lỗi dữ liệu không đầy đủ. Nếu API cho phép đọc tối đa số byte hiện có, kết quả ngắn hơn có thể là hợp lệ. Hợp đồng của hàm cần nói rõ trường hợp nào được chấp nhận.

### Đọc tối đa một vùng

Có API có thể trả về số byte thực nhận thay vì yêu cầu đủ. Khi đó caller cần giữ count và không xử lý phần buffer chưa được lấp đầy.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);
int count = channel.read(buffer, offset);

if (count == -1) {
    // Không còn dữ liệu tại offset.
} else {
    buffer.flip();
    processBytes(buffer, count);
}
~~~

Nếu cần đọc đủ 1024 byte, phải dùng vòng lặp như phần trước. Không dùng một lần read rồi mặc định buffer đã đầy.

## 11. Kiểm tra ranh giới khi cập nhật một bản ghi

Giả sử một bản ghi cố định có 128 byte và nằm tại offset 256. Trước khi cập nhật, cần xác nhận toàn bộ vùng [256, 384) còn tồn tại:

~~~java
import java.io.EOFException;

long offset = 256;
long recordLength = 128;
long size = channel.size();

if (offset < 0 || offset > size || recordLength > size - offset) {
    throw new EOFException("Bản ghi không nằm trọn trong tệp");
}
~~~

Sau khi xác nhận, có thể ghi positional. Nhưng cần thêm các kiểm tra cấp định dạng:

- Bản ghi có đúng version không?
- ID bên trong có đúng với đối tượng dự định cập nhật không?
- Checksum cũ có hợp lệ không?
- Kích thước payload có khớp layout không?
- Các trường reserved có cần giữ nguyên không?

Nếu bản ghi có checksum bao phủ toàn bộ record, sau khi sửa một trường cần tính lại checksum. Nếu checksum nằm ở cuối bản ghi, không được quên cập nhật vùng đó.

### Không để lại bản ghi nửa cũ, nửa mới

Một positional write có thể ghi từng phần. Nếu crash sau khi ghi trường dữ liệu nhưng trước checksum, record có thể không hợp lệ. Một số lựa chọn:

- Ghi toàn bộ record mới vào một tệp tạm hoặc generation mới.
- Dùng hai slot A/B và một metadata pointer để chọn slot hợp lệ.
- Dùng journal ghi ý định trước rồi commit sau.
- Thêm sequence/version và checksum để phát hiện trạng thái ghi dở.

Chọn cơ chế phù hợp với mức độ quan trọng của dữ liệu và chi phí ghi.

## 12. Truy cập đồng thời và thay đổi kích thước

Một luồng có thể gọi size(), kiểm tra vùng hợp lệ rồi bắt đầu đọc. Trong lúc đó, tiến trình khác truncate tệp. Kiểm tra ban đầu không khóa kích thước tệp trong suốt thao tác.

Tương tự, một tiến trình có thể kiểm tra offset còn trong tệp rồi tiến trình khác mở rộng hoặc thay đổi nội dung tại vùng đó trước khi ghi. Đây là một dạng race condition.

### Dùng giao thức khóa

Với dữ liệu chia sẻ giữa nhiều tiến trình, có thể dùng FileChannel.lock() để khóa vùng dữ liệu trong suốt chu trình kiểm tra và thao tác:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderLock(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        long size = channel.size();

        // Kiểm tra vùng byte và thực hiện thao tác khi đang giữ khóa.
    }
}
~~~

Khóa toàn tệp có thể giảm tính song song nhưng dễ hiểu. Nếu khóa theo vùng, mọi bên phải thống nhất cách ánh xạ vùng khóa với vùng dữ liệu. FileLock có khác biệt theo hệ điều hành và hệ thống tệp; trên nhiều nền tảng, đây là khóa advisory nên tiến trình không tuân thủ giao thức vẫn có thể sửa tệp.

Trong cùng JVM, cần phối hợp thêm giữa các luồng. Những khóa chồng lấn trong cùng JVM có thể gây OverlappingFileLockException; không nên giả định gọi lock() từ nhiều thread sẽ tự xếp hàng như ReentrantLock.

### Giữ khóa qua bước kiểm tra và thao tác

Không nên:

1. Khóa.
2. Đọc size.
3. Mở khóa.
4. Ghi positional.

Vì giữa bước 3 và 4, một tác nhân khác có thể thay đổi tệp. Khóa phải bao phủ toàn bộ chu trình cần bảo vệ: đọc metadata, kiểm tra ranh giới, đọc hoặc ghi dữ liệu, cập nhật checksum và công bố trạng thái.

Nếu cần bảo vệ cả backup hoặc restore, hãy xác định rõ các thao tác nào cùng tham gia giao thức khóa.

## 13. FileChannel.position() và positional I/O trong nhiều luồng

Các phương thức positional read/write không thay đổi vị trí tuần tự chung. Đây là lợi thế khi nhiều luồng truy cập các vùng độc lập:

~~~java
// Thread A
channel.read(bufferA, 0L);

// Thread B
channel.read(bufferB, 4096L);
~~~

Hai thao tác dùng hai offset khác nhau. Tuy vậy, nếu hai luồng ghi vào cùng một vùng, kết quả có thể phụ thuộc thứ tự và phạm vi ghi. Nếu một luồng đọc trong khi luồng khác ghi, người đọc có thể thấy dữ liệu trước, sau hoặc một trạng thái trung gian tùy cách triển khai và cơ chế đồng bộ.

Không nên dùng positional I/O như một cơ chế transaction. Nó chỉ loại bỏ phụ thuộc vào con trỏ vị trí hiện tại của channel.

## 14. Tệp sparse và vùng trống

Khi ghi tại offset lớn hơn kích thước hiện tại, hệ thống có thể tạo một vùng hole giữa EOF cũ và vị trí ghi. Tệp vẫn có kích thước logic đến byte cuối mới, nhưng không nhất thiết cấp phát vật lý cho toàn bộ vùng giữa.

Điều cần nhớ:

- Files.size() phản ánh kích thước logic.
- Dung lượng vật lý có thể nhỏ hơn nhiều so với kích thước logic.
- Nội dung của vùng hole khi đọc không nên được giả định theo đặc tính riêng của một hệ thống tệp nếu hợp đồng Java không bảo đảm.
- Một tệp sparse vẫn có thể tiêu thụ dung lượng logic lớn và gây áp lực cho backup, copy hoặc quota.
- Một ứng dụng cần byte zero cụ thể phải ghi zero tường minh.

Nếu dữ liệu được backup bằng công cụ giữ nguyên sparse extents, kích thước logic có thể được bảo toàn mà không cần cấp phát mọi byte. Nếu công cụ không giữ sparse metadata, bản sao có thể chiếm dung lượng vật lý lớn hơn.

## 15. Kiểm thử thay đổi kích thước và ranh giới

Nên kiểm thử cả trạng thái trước và sau mỗi thao tác, không chỉ kiểm tra rằng API không ném exception.

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Kích thước ban đầu | Tệp mới rỗng | size bằng 0 |
| Ranh giới đọc | Đọc byte đầu và byte cuối | Nhận đúng dữ liệu |
| Vùng rỗng | offset bằng size, length bằng 0 | Trả mảng rỗng |
| Vượt EOF | offset bằng size, length bằng 1 | Báo EOF hoặc kết quả theo hợp đồng |
| Offset âm | offset nhỏ hơn 0 | Từ chối đầu vào |
| Length âm | length nhỏ hơn 0 | Từ chối đầu vào |
| Tràn số | offset gần Long.MAX_VALUE, length dương | Phát hiện trước khi truy cập |
| Short read | Nguồn chỉ trả một phần buffer | Vòng lặp đọc đủ hoàn tất hoặc báo EOF |
| Short write | Buffer được ghi theo nhiều lần | Toàn bộ byte được ghi đúng vị trí |
| Truncate nhỏ hơn | Giảm kích thước từ 100 xuống 60 | size mới bằng 60, phần đuôi bị loại bỏ |
| Truncate lớn hơn | Gọi truncate với size lớn hơn hiện tại | Tệp không được mở rộng |
| Mở rộng bằng positional write | Ghi tại offset lớn hơn EOF | size tăng đủ chứa byte mới |
| Điền zero | Mở rộng bằng zero-fill | Mọi byte mới được đọc lại là 0 |
| Tệp sparse | Ghi tại offset xa EOF | size logic đúng; dung lượng vật lý phụ thuộc hệ thống |
| Cập nhật đồng thời | Một tiến trình truncate trong lúc tiến trình khác đọc | Lỗi hoặc phối hợp đúng theo giao thức khóa |
| Record integrity | Dừng giữa cập nhật record | Phát hiện record chưa hoàn chỉnh bằng version/checksum/journal |
| Reopen | Đóng rồi mở lại tệp | Kích thước và dữ liệu phù hợp trạng thái đã commit |

Các kiểm thử nên dùng thư mục tạm và tệp riêng. Không chạy truncate hoặc ghi thử trên dữ liệu thật. Với kiểm thử đồng thời, dùng barrier hoặc latch để điều khiển thứ tự thao tác thay vì dựa vào timing ngẫu nhiên.

## 16. Quy trình thiết kế thao tác theo vị trí

Trước khi triển khai positional I/O cho một định dạng tệp, có thể đi theo trình tự:

1. Định nghĩa layout: header, record, index, checksum và byte order.
2. Chọn quy ước offset và length; dùng khoảng nửa mở để tránh nhầm byte cuối.
3. Xác thực offset, length và giới hạn bộ nhớ trước khi cấp phát.
4. Dùng positional read/write khi cần truy cập độc lập với current position.
5. Lặp cho đến khi đọc/ghi đủ dữ liệu; xử lý EOF và trường hợp không tiến triển.
6. Xác định thao tác có được phép mở rộng tệp hay chỉ cập nhật vùng đã tồn tại.
7. Nếu truncate, tính toán offset hợp lệ cuối cùng trước khi loại bỏ dữ liệu.
8. Nếu mở rộng, xác định vùng mới phải chứa zero hay có thể là hole.
9. Phối hợp khóa khi có thể thay đổi kích thước hoặc nội dung đồng thời.
10. Thiết kế journal, checksum hoặc generation nếu cập nhật phải chịu được crash.
11. Kiểm thử ranh giới, overflow, EOF, short I/O và môi trường triển khai.

## Checklist thiết kế

Trước khi đưa thao tác theo vị trí vào sử dụng, hãy xác nhận:

- Offset được tính từ đầu tệp hay từ một vùng cơ sở?
- Vùng byte được biểu diễn theo [start, end) hay offset và length?
- Có kiểm tra offset và length âm không?
- Có tránh phép cộng gây tràn khi xác thực ranh giới không?
- Kích thước logic được lấy từ FileChannel.size() hoặc Files.size() chưa?
- API có cần đọc đủ dữ liệu hay chỉ đọc tối đa số byte hiện có?
- Positional read/write có được dùng khi cần tránh thay đổi current position không?
- Short read và short write có được xử lý trong vòng lặp không?
- truncate có được hiểu đúng là chỉ rút ngắn tệp không?
- Mở rộng tệp có cần ghi zero tường minh không?
- Có kiểm tra vùng sparse và giới hạn dung lượng logic không?
- Việc kiểm tra size và truy cập dữ liệu có được bảo vệ trước thay đổi đồng thời không?
- Cập nhật một record có thể để lại dữ liệu nửa cũ, nửa mới không?
- Có checksum, journal, generation hoặc backup phù hợp không?
- Đã kiểm thử EOF, overflow, ranh giới cuối tệp và khôi phục sau lỗi chưa?

## Kết luận

Truy cập theo vị trí giúp ứng dụng đọc và ghi một vùng byte cụ thể mà không phụ thuộc vào con trỏ tuần tự của FileChannel. Để dùng an toàn, cần định nghĩa rõ offset, length và ranh giới vùng dữ liệu; kiểm tra kích thước trước khi truy cập; tránh tràn số; và xử lý short I/O cùng EOF đúng cách.

FileChannel.truncate chỉ rút ngắn tệp. Muốn mở rộng, ứng dụng phải ghi tại vị trí mới hoặc ghi rõ toàn bộ vùng cần thêm. Nếu ghi vượt EOF, vùng trống có thể có hành vi phụ thuộc hệ thống tệp; chỉ ghi zero tường minh khi định dạng yêu cầu nội dung zero.

Cuối cùng, positional I/O không tự tạo ra transaction. Khi nhiều luồng hoặc tiến trình cùng thay đổi dữ liệu, hãy phối hợp bằng khóa và bảo vệ toàn bộ chu trình kiểm tra rồi thao tác. Với dữ liệu quan trọng, kết hợp kiểm tra toàn vẹn, journal hoặc generation để phát hiện và phục hồi trạng thái ghi dở.

