# Khi nào cần truy cập ngẫu nhiên thay vì đọc tuần tự

Khi làm việc với tệp, ứng dụng có thể đọc từ đầu đến cuối theo thứ tự hoặc nhảy thẳng đến một vùng dữ liệu ở giữa tệp. Cách thứ nhất là **truy cập tuần tự** (*sequential access*); cách thứ hai là **truy cập ngẫu nhiên** (*random access* hoặc positional access). Lựa chọn phù hợp phụ thuộc vào cách ứng dụng tìm dữ liệu, kích thước tệp, định dạng bản ghi, số lần truy cập và yêu cầu cập nhật.

Đọc tuần tự thường hiệu quả khi cần xử lý phần lớn hoặc toàn bộ tệp, vì hệ điều hành và thiết bị lưu trữ có thể đọc trước các vùng kế tiếp. Truy cập ngẫu nhiên hữu ích khi ứng dụng chỉ cần một số bản ghi nằm ở các vị trí đã biết, chẳng hạn đọc một tài khoản theo ID, tra cứu một mục trong tệp chỉ mục hoặc cập nhật một trường có kích thước cố định. Với truy cập ngẫu nhiên, ứng dụng cần cách xác định offset và độ dài dữ liệu; nếu không có chỉ mục hoặc định dạng hỗ trợ, việc tìm một bản ghi vẫn có thể phải quét tuần tự.

Trong Java, `FileChannel` hỗ trợ đọc và ghi tại một vị trí cụ thể mà không cần thay đổi vị trí hiện tại của kênh. `RandomAccessFile` cung cấp thao tác `seek()` dựa trên con trỏ dùng chung. `Path` và `Files` vẫn hữu ích để quản lý đường dẫn, metadata và các thao tác tệp thông thường. Bài học này giải thích khi nào nên dùng mỗi kiểu truy cập, cách thiết kế offset và chỉ mục, cùng những rủi ro về hiệu năng và tính nhất quán.

## 1. Truy cập tuần tự và truy cập ngẫu nhiên

### Truy cập tuần tự

Truy cập tuần tự đọc dữ liệu theo thứ tự vị trí, thường từ đầu tệp đến cuối tệp. Ứng dụng đọc một khối, xử lý nó, rồi đọc khối kế tiếp. Cách này phù hợp với:

- Quét toàn bộ nhật ký hoặc tệp sự kiện.
- Sao chép, nén, mã hóa hoặc tính checksum cho cả tệp.
- Đọc dữ liệu dạng dòng như CSV, JSON Lines hoặc log.
- Xây dựng lại chỉ mục bằng cách duyệt toàn bộ bản ghi.
- Xử lý dữ liệu theo luồng mà không cần giữ toàn bộ tệp trong RAM.

### Truy cập ngẫu nhiên

Truy cập ngẫu nhiên nhảy đến vị trí cần đọc hoặc ghi dựa trên offset tính bằng byte. Ứng dụng có thể đọc một vùng ở đầu tệp, sau đó một vùng gần cuối tệp mà không phải đọc tất cả byte ở giữa. Cách này phù hợp với:

- Tra cứu một bản ghi theo ID khi đã có chỉ mục ánh xạ ID sang offset.
- Đọc một trang hoặc block trong định dạng tệp có cấu trúc.
- Truy cập một bản ghi cố định bằng phép tính vị trí.
- Cập nhật một vùng dữ liệu nhỏ trong tệp lớn.
- Lấy mẫu hoặc đọc một tập con các mục nằm rải rác.

| Tiêu chí | Tuần tự | Ngẫu nhiên |
|---|---|---|
| Thứ tự truy cập | Theo thứ tự vị trí | Có thể nhảy đến offset bất kỳ |
| Dữ liệu cần đọc | Thường là phần lớn hoặc toàn bộ tệp | Chỉ các vùng được chọn |
| Cấu trúc hỗ trợ | Có thể chỉ cần ranh giới bản ghi | Thường cần offset, chỉ mục hoặc bản ghi cố định |
| Tận dụng đọc trước | Thường tốt | Có thể kém nếu vị trí phân tán |
| Độ phức tạp | Thường đơn giản hơn | Cần quản lý chỉ mục, offset và đồng bộ cập nhật |
| Trường hợp điển hình | Quét log, sao chép, import/export | Tra cứu theo khóa, đọc block, cập nhật tại chỗ |

Hai kiểu không loại trừ nhau. Một ứng dụng có thể đọc tuần tự để xây dựng chỉ mục, sau đó dùng chỉ mục để truy cập ngẫu nhiên. Một cơ sở dữ liệu tệp cũng có thể dùng truy cập ngẫu nhiên cho truy vấn và tuần tự cho backup hoặc compaction.

## 2. Chọn kiểu truy cập theo mẫu công việc

Hãy bắt đầu từ câu hỏi: ứng dụng có cần xử lý hầu hết byte trong tệp hay chỉ một phần nhỏ?

| Mẫu công việc | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Tính hash cho toàn bộ tệp | Tuần tự | Mọi byte đều phải được đọc |
| Phát lại toàn bộ journal | Tuần tự | Cần áp dụng các sự kiện theo thứ tự |
| Tìm một bản ghi theo ID với index sẵn có | Ngẫu nhiên | Index cung cấp offset để đọc trực tiếp |
| Đọc bản ghi thứ N có kích thước cố định | Ngẫu nhiên | Có thể tính offset bằng phép nhân và cộng |
| Lọc tất cả bản ghi theo một điều kiện không có index | Tuần tự | Vẫn phải kiểm tra từng bản ghi |
| Cập nhật một trường trong bản ghi cố định | Ngẫu nhiên, có kiểm soát | Có thể ghi đúng vùng byte cần thay đổi |
| Xuất toàn bộ dữ liệu | Tuần tự | Đọc theo thứ tự giúp gom I/O |
| Đọc một số block gần nhau | Ngẫu nhiên theo nhóm hoặc tuần tự trong vùng | Có thể sắp xếp offset để giảm bước nhảy |

Nếu chỉ có một lần truy cập ngẫu nhiên nhưng cần xây dựng index bằng cách quét toàn bộ tệp, chi phí xây dựng index có thể lớn hơn việc quét trực tiếp. Ngược lại, nếu cùng một tệp được tra cứu hàng nghìn lần, chi phí tạo và duy trì index thường được phân bổ qua nhiều lần đọc.

## 3. Đọc tuần tự bằng luồng có bộ đệm

Với thao tác quét toàn bộ tệp, có thể dùng `BufferedInputStream` để đọc theo khối. Ví dụ sau tính tổng số byte đã đọc mà không nạp toàn bộ tệp vào bộ nhớ:

```java
import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static long countBytes(Path path) throws IOException {
    byte[] buffer = new byte[64 * 1024];
    long total = 0;

    try (InputStream in = new BufferedInputStream(
            Files.newInputStream(path), 64 * 1024)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            total += count;
            processBlock(buffer, count);
        }
    }

    return total;
}
```

Mỗi lần `read` có thể trả về ít byte hơn dung lượng mảng. Chỉ `buffer[0]` đến `buffer[count - 1]` là dữ liệu mới hợp lệ. Bộ đệm giúp giảm các lần đọc nhỏ, còn `processBlock` xử lý từng phần ngay khi nhận được. Cách này phù hợp với tệp lớn vì bộ nhớ sử dụng không tăng theo kích thước toàn bộ tệp.

Nếu dữ liệu là văn bản, dùng `BufferedReader` với charset được chỉ định rõ ràng. Nếu dữ liệu có cấu trúc theo bản ghi, parser phải giữ phần dữ liệu chưa đủ giữa các lần đọc; không được giả định mỗi lần `read` trả đúng một bản ghi.

## 4. Truy cập theo vị trí với `FileChannel`

`FileChannel` cung cấp các phương thức đọc và ghi nhận tham số vị trí:

- `read(ByteBuffer dst, long position)` đọc tại offset được chỉ định.
- `write(ByteBuffer src, long position)` ghi tại offset được chỉ định.

Các phương thức này không thay đổi vị trí hiện tại của kênh. Đây là khác biệt quan trọng so với `read(ByteBuffer)` và `write(ByteBuffer)`, vốn dùng vị trí hiện tại và cập nhật nó sau thao tác.

Ví dụ đọc một vùng byte từ tệp:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readRange(Path path, long offset, int length)
        throws IOException {
    if (offset < 0 || length < 0) {
        throw new IllegalArgumentException("Invalid offset or length");
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (offset > size || length > size - offset) {
            throw new EOFException("Requested range exceeds file size");
        }

        ByteBuffer buffer = ByteBuffer.allocate(length);
        long position = offset;
        int zeroReads = 0;

        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0) {
                throw new EOFException("Unexpected end of file");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
                continue;
            }

            zeroReads = 0;
            position += count;
        }

        return buffer.array();
    }
}
```

Hàm kiểm tra offset và length trước khi cấp phát, tránh phép cộng `offset + length` có thể tràn số bằng cách so sánh `length > size - offset`. Vòng lặp tiếp tục cho đến khi nhận đủ byte vì một lần đọc không nhất thiết lấp đầy buffer. Với file channel thông thường, đọc thường có tiến triển; giới hạn số lần trả về 0 giúp tránh vòng lặp không kết thúc nếu provider bất thường.

Offset trong API là số byte tính từ đầu tệp, không phải số ký tự, số dòng hay số bản ghi. Nếu tệp dùng UTF-8, không thể nhân số ký tự với một hằng số để ra offset vì mỗi code point có thể chiếm số byte khác nhau.

## 5. `RandomAccessFile` và con trỏ dùng chung

`RandomAccessFile` cung cấp `seek(long)` để đặt con trỏ đọc/ghi tại một vị trí:

```java
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Path;

static int readIntAt(Path path, long offset) throws IOException {
    try (RandomAccessFile file = new RandomAccessFile(
            path.toFile(), "r")) {
        file.seek(offset);
        return file.readInt();
    }
}
```

Các chế độ phổ biến của constructor là `"r"` để chỉ đọc và `"rw"` để đọc/ghi. `seek` thay đổi con trỏ của đối tượng. Vì vậy, nếu nhiều luồng cùng dùng một `RandomAccessFile`, chuỗi thao tác `seek` rồi `read` có thể xen kẽ và đọc nhầm vị trí. Cần khóa quanh toàn bộ chuỗi thao tác hoặc dùng các thao tác positional của `FileChannel` để tránh chia sẻ một con trỏ hiện tại.

`RandomAccessFile.getChannel()` trả về `FileChannel` chia sẻ vị trí tệp với `RandomAccessFile`. Không nên giả định hai đối tượng có hai con trỏ độc lập. Nếu dùng cả hai API, hãy thống nhất cách quản lý vị trí và đồng bộ.

`RandomAccessFile` thuận tiện cho ví dụ đơn giản hoặc định dạng cũ. Với thiết kế NIO mới, `FileChannel` thường linh hoạt hơn vì hỗ trợ positional read/write, khóa tệp và thao tác buffer.

## 6. Bản ghi có kích thước cố định

Nếu mỗi bản ghi có cùng kích thước byte, vị trí của bản ghi thứ `n` có thể tính trực tiếp:

\[
offset(n) = headerSize + n \times recordSize
\]

Ví dụ, tệp có header 64 byte và mỗi bản ghi dài 128 byte. Bản ghi có chỉ số 10 bắt đầu tại offset `64 + 10 * 128 = 1344`.

```java
static long recordOffset(long index, long headerSize, long recordSize) {
    if (index < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record layout");
    }

    return Math.addExact(
            headerSize,
            Math.multiplyExact(index, recordSize));
}
```

`Math.multiplyExact` và `Math.addExact` phát hiện tràn số thay vì âm thầm tạo offset sai. Sau khi tính, vẫn cần kiểm tra vùng dữ liệu nằm trong kích thước tệp và bản ghi có đúng phiên bản định dạng.

Bản ghi cố định thuận tiện cho truy cập trực tiếp, nhưng cần quy định cách biểu diễn byte rõ ràng:

- Dùng số nguyên có kích thước cố định, chẳng hạn `int` 4 byte hoặc `long` 8 byte.
- Chọn byte order rõ ràng, ví dụ big-endian hoặc little-endian.
- Quy định độ dài trường văn bản và cách padding; không dùng độ dài ký tự thay cho độ dài byte.
- Có trường phiên bản, trạng thái hoặc checksum nếu định dạng cần phát hiện hỏng dữ liệu.
- Không thay đổi kích thước bản ghi giữa các phiên bản mà không có cơ chế migration.

Một bản ghi có trường tên UTF-8 độ dài biến đổi không còn là bản ghi cố định chỉ vì số trường nghiệp vụ giống nhau. Muốn giữ kích thước cố định, cần cấp vùng byte cố định cho trường đó và quy định cách xử lý khi nội dung vượt giới hạn.

## 7. Bản ghi độ dài biến đổi cần chỉ mục

Với bản ghi có kích thước khác nhau, không thể tính offset bằng một phép nhân đơn giản. Ví dụ, một bản ghi JSON dài 80 byte, bản tiếp theo dài 230 byte và bản thứ ba dài 120 byte. Muốn đọc bản ghi thứ ba, ứng dụng cần biết vị trí bắt đầu của nó.

Một chỉ mục có thể lưu ánh xạ:

| Key | Offset | Length | Revision |
|---|---:|---:|---:|
| `user-17` | 64 | 80 | 3 |
| `user-42` | 144 | 230 | 8 |
| `user-91` | 374 | 120 | 2 |

Quy trình tra cứu:

1. Tìm key trong chỉ mục trong bộ nhớ hoặc tệp index.
2. Lấy offset và length của bản ghi.
3. Kiểm tra offset/length nằm trong phạm vi tệp.
4. Dùng positional read để đọc đúng vùng byte.
5. Giải mã, kiểm tra phiên bản và checksum trước khi trả dữ liệu.

Chỉ mục có thể là hash index cho tra cứu theo khóa, B-tree cho truy vấn theo thứ tự hoặc sparse index cho tệp đã sắp xếp. Sparse index chỉ lưu một mốc sau mỗi nhóm bản ghi; ứng dụng nhảy đến mốc gần nhất rồi quét tuần tự một đoạn ngắn. Cách này giảm dung lượng index và giữ được phần lớn lợi ích của truy cập ngẫu nhiên.

Nếu index chỉ có trong RAM, thời gian khởi động có thể phải quét toàn bộ tệp để dựng lại. Với tệp lớn, có thể lưu index bền vững hoặc snapshot index có phiên bản và checksum, nhưng phải có cách xác minh nó khớp với dữ liệu chính.

## 8. Ví dụ đọc bản ghi cố định bằng offset

Giả sử mỗi bản ghi gồm hai trường `long id` và `long balance`, cả hai dùng 8 byte big-endian, tổng cộng 16 byte. Header tệp dài 32 byte.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

record Account(long id, long balance) {}

static Account readAccount(Path path, long index) throws IOException {
    final long headerSize = 32;
    final int recordSize = 16;
    long offset = recordOffset(index, headerSize, recordSize);

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (offset > channel.size() || recordSize > channel.size() - offset) {
            throw new EOFException("Account record is outside the file");
        }

        ByteBuffer buffer = ByteBuffer.allocate(recordSize)
                .order(ByteOrder.BIG_ENDIAN);
        long position = offset;
        int zeroReads = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0) {
                throw new EOFException("Incomplete account record");
            }
            if (count == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
                continue;
            }
            zeroReads = 0;
            position += count;
        }

        buffer.flip();
        return new Account(buffer.getLong(), buffer.getLong());
    }
}
```

Ví dụ giả định header đã được xác minh và `recordOffset` là hàm tính offset ở phần trước. Trong mã sản xuất, cần giới hạn số lần đọc không tiến triển như ví dụ `readRange`, kiểm tra magic/version của header và xác minh checksum nếu định dạng có trường này. `record` ở đây là Java record, cần Java 16 trở lên; với Java cũ hơn có thể dùng lớp thông thường.

Truy cập ngẫu nhiên giúp đọc đúng một bản ghi mà không cần đọc các bản ghi trước. Nhưng nếu cần đọc hàng nghìn bản ghi liên tiếp, đọc từng bản ghi riêng có thể tạo nhiều thao tác nhỏ; đọc một vùng liên tục hoặc nhóm các offset gần nhau có thể hiệu quả hơn.

## 9. Ghi tại vị trí và rủi ro cập nhật tại chỗ

`FileChannel.write(buffer, position)` cho phép ghi tại một offset cụ thể. Ví dụ, ghi lại trường balance trong bản ghi cố định:

```java
static void writeBalance(
        Path path, long recordIndex, long newBalance)
        throws IOException {
    final long headerSize = 32;
    final int recordSize = 16;
    final int balanceOffset = 8;

    long position = Math.addExact(
            recordOffset(recordIndex, headerSize, recordSize),
            balanceOffset);

    ByteBuffer value = ByteBuffer.allocate(Long.BYTES)
            .order(ByteOrder.BIG_ENDIAN)
            .putLong(newBalance);
    value.flip();

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.WRITE)) {
        long size = channel.size();
        if (position > size || Long.BYTES > size - position) {
            throw new IOException("Account record is outside the file");
        }

        int zeroWrites = 0;
        while (value.hasRemaining()) {
            int count = channel.write(value, position);
            if (count == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("Write made no progress");
                }
                Thread.yield();
                continue;
            }
            zeroWrites = 0;
            position += count;
        }
        channel.force(true);
    }
}
```

Đây là ví dụ về positional write, chưa phải giao dịch cập nhật an toàn. Nếu tiến trình dừng giữa lúc ghi, trường có thể chỉ được cập nhật một phần. Nếu nhiều tiến trình cùng cập nhật bản ghi, hai lần ghi có thể ghi đè nhau. `force(true)` yêu cầu đồng bộ dữ liệu và metadata của tệp sau thao tác; nó không biến nhiều lần ghi thành một giao dịch nguyên tử và không giải quyết xung đột đồng thời.

Ví dụ kiểm tra kích thước trước khi ghi vì mục tiêu là cập nhật một bản ghi đã tồn tại. Nếu ghi tại vị trí lớn hơn kích thước hiện tại, tệp có thể được mở rộng; nội dung vùng trống giữa EOF cũ và offset mới không nên được giả định là byte 0. Nếu nghiệp vụ cần tạo vùng mới, hãy khởi tạo vùng đó theo định dạng và cập nhật index/metadata bằng một giao thức có thể phục hồi.

Với dữ liệu quan trọng, có thể dùng write-ahead log, bản ghi phiên bản mới nối tiếp rồi cập nhật index, hoặc ghi tệp snapshot mới và công bố bằng manifest. Với bản ghi cố định, có thể thêm checksum, sequence và trạng thái commit để phát hiện bản ghi ghi dở. Chọn cách làm theo mức độ mất dữ liệu chấp nhận được và chi phí phục hồi.

## 10. Vị trí hiện tại và positional I/O khi có nhiều luồng

`FileChannel` có các phương thức dùng vị trí hiện tại:

```java
channel.position(offset);
channel.read(buffer);
```

Hai lời gọi này dùng trạng thái vị trí của channel. Nếu hai luồng cùng thay đổi `position` rồi đọc, thao tác có thể xen kẽ và đọc vùng không mong muốn. Có thể khóa quanh chuỗi thao tác hoặc dùng positional read:

```java
channel.read(buffer, offset);
```

Positional read không thay đổi vị trí hiện tại của channel, nên nhiều luồng có thể yêu cầu các vùng khác nhau mà không tranh chấp một con trỏ dùng chung. Dù vậy, nó không tự bảo đảm dữ liệu bất biến trong lúc đọc. Nếu một luồng khác đang ghi hoặc thay thế tệp, ứng dụng vẫn cần khóa, snapshot hoặc giao thức phiên bản để đảm bảo người đọc thấy trạng thái nhất quán.

Positional write cũng không thay đổi vị trí hiện tại, nhưng hai luồng ghi vào cùng vùng byte vẫn có thể xung đột. Cần đồng bộ theo bản ghi hoặc vùng dữ liệu, ví dụ `FileLock`, khóa trong JVM hay một writer duy nhất. `FileLock` thường có ngữ nghĩa phụ thuộc hệ điều hành và có thể mang tính advisory; mọi tiến trình cần tuân theo cùng giao thức.

## 11. Truy cập ngẫu nhiên và đặc tính thiết bị

Truy cập ngẫu nhiên không phải lúc nào cũng nhanh hơn đọc tuần tự.

- **HDD:** di chuyển đầu đọc giữa các vị trí có chi phí seek và rotational latency. Nhiều lần đọc nhỏ ở vị trí rải rác có thể chậm hơn đáng kể so với một lần đọc tuần tự.
- **SSD/NVMe:** không có đầu đọc cơ học nên random read thường ít tốn kém hơn HDD, nhưng vẫn có chi phí I/O, queueing, độ trễ controller và xử lý metadata. Đọc tuần tự vẫn có thể đạt thông lượng cao hơn.
- **Hệ thống tệp mạng:** mỗi lần đọc có thể phát sinh độ trễ mạng và giao thức. Gom các vùng gần nhau hoặc cache index có thể quan trọng hơn việc tăng số lần positional read.
- **Page cache:** nếu dữ liệu đã nằm trong RAM, random read có thể nhanh; benchmark nóng có thể che giấu chi phí truy cập thiết bị thật.

Nếu cần đọc nhiều offset, hãy xem xét gom các yêu cầu gần nhau thành vùng lớn, sắp xếp theo offset rồi đọc tuần tự trong vùng. Tuy nhiên, nếu thứ tự kết quả có ý nghĩa nghiệp vụ, hãy giữ lại key hoặc vị trí ban đầu để trả kết quả theo thứ tự yêu cầu.

## 12. Memory-mapped file cho vùng truy cập lặp lại

`FileChannel.map()` ánh xạ một vùng tệp vào bộ nhớ và trả về `MappedByteBuffer`. Ứng dụng có thể truy cập byte qua buffer như vùng nhớ, điều này hữu ích với tệp lớn có cấu trúc và mẫu truy cập lặp lại.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileChannel.MapMode;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte readMappedByte(Path path, long offset) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (offset < 0 || offset >= channel.size()) {
            throw new IndexOutOfBoundsException("Offset outside file");
        }

        ByteBuffer mapped = channel.map(
                MapMode.READ_ONLY, offset, 1);
        return mapped.get(0);
    }
}
```

Ví dụ chỉ ánh xạ một byte để minh họa API. Trong thực tế, ánh xạ các vùng có kích thước lớn hơn để tránh tạo mapping cho từng byte. Kích thước vùng map và giới hạn địa chỉ phụ thuộc JVM, hệ điều hành và phiên bản Java; với tệp rất lớn, thường cần ánh xạ từng cửa sổ (*window*) thay vì toàn bộ tệp một lần.

Memory mapping không có nghĩa toàn bộ dữ liệu được nạp ngay vào RAM. Hệ điều hành đưa các trang vào bộ nhớ khi ứng dụng truy cập. `MappedByteBuffer.force()` có thể yêu cầu ghi các thay đổi của vùng ánh xạ xuống thiết bị, nhưng không thay thế thiết kế transaction hoặc đảm bảo atomicity cho một bản ghi nhiều trường. Vòng đời và giải phóng mapping cũng cần được cân nhắc vì việc unmap không có API đồng nhất, trực tiếp và đơn giản trên mọi phiên bản Java.

Với truy cập ngẫu nhiên nhỏ hoặc ít lần, `FileChannel.read(buffer, offset)` thường dễ quản lý hơn. Với vùng dữ liệu lớn được truy cập lặp lại, memory mapping có thể đáng thử sau khi benchmark.

## 13. Giữ chỉ mục nhất quán với dữ liệu

Truy cập ngẫu nhiên chỉ hữu ích khi index trỏ đến dữ liệu đúng. Nếu bản ghi được ghi nhưng index chưa cập nhật, tra cứu có thể không tìm thấy bản ghi mới. Nếu index được cập nhật trước khi dữ liệu bền vững, index có thể trỏ đến vùng chưa được ghi hoàn chỉnh.

Một quy trình append có thể thực hiện:

1. Cấp sequence và tạo bản ghi mới với key, độ dài, payload và checksum.
2. Ghi bản ghi vào journal hoặc data file tại offset đã xác định.
3. Đồng bộ dữ liệu theo ranh giới commit cần thiết.
4. Cập nhật index để ánh xạ key đến offset mới.
5. Công bố index mới bằng snapshot/manifest an toàn nếu index được lưu thành tệp riêng.

Nếu sự cố xảy ra giữa các bước, lần khởi động sau cần biết index nào đã được xác nhận và có thể dựng lại phần thiếu từ journal. Không nên cập nhật hai tệp độc lập rồi giả định chúng luôn thay đổi cùng lúc. Một cách phổ biến là coi journal là nguồn sự thật và index là dữ liệu dẫn xuất có thể tái tạo.

Với index lưu riêng, có thể ghi phiên bản mới vào tệp tạm, kiểm tra checksum, đồng bộ rồi đổi tên hoặc cập nhật manifest. Giữ lại bản index cũ cho đến khi phiên bản mới được công bố. Nếu index có thể được dựng lại trong thời gian chấp nhận được, quy trình phục hồi có thể xóa index lỗi và tái tạo nó bằng cách quét tuần tự dữ liệu chính.

## 14. Khi nào nên kết hợp hai cách?

Nhiều hệ thống thực tế dùng chiến lược lai:

- Quét tuần tự journal để khôi phục trạng thái hoặc xây dựng lại index.
- Dùng index để tra cứu ngẫu nhiên các bản ghi thường xuyên được yêu cầu.
- Gom các offset gần nhau để đọc theo block thay vì tạo hàng nghìn I/O nhỏ.
- Dùng tuần tự cho backup, export, checksum và compaction.
- Dùng ngẫu nhiên cho lookup, cập nhật một bản ghi và đọc một trang cụ thể.

Ví dụ, một kho dữ liệu lưu bản ghi nối tiếp trong segment. Một index trong RAM ánh xạ key sang segment ID, offset và length. Khi tra cứu, ứng dụng tìm offset trong index rồi positional read đúng vùng. Khi khởi động lại, ứng dụng đọc snapshot index đã lưu và phát lại journal từ sequence cuối cùng để cập nhật index. Khi compaction, ứng dụng quét tuần tự các bản ghi còn hiệu lực và ghi sang segment mới.

Chiến lược lai phù hợp khi có nhiều truy vấn theo khóa nhưng vẫn cần thao tác toàn bộ dữ liệu định kỳ. Tuy nhiên, nó thêm chi phí duy trì index, quản lý phiên bản và phục hồi; chỉ nên triển khai khi mẫu truy cập thực tế cần đến nó.

## 15. Đo hiệu năng và kiểm thử

Để so sánh tuần tự với ngẫu nhiên, cần dùng cùng dữ liệu và cùng điều kiện. Một bài benchmark có thể đo:

- Thời gian quét tuần tự toàn bộ tệp.
- Thời gian đọc ngẫu nhiên một bản ghi theo index.
- Thời gian đọc nhiều bản ghi ngẫu nhiên với phân bố offset khác nhau.
- Hiệu năng khi các offset gần nhau so với khi rải đều toàn tệp.
- Độ trễ p50, p95, p99, thông lượng và số I/O mỗi giây.
- Bộ nhớ index và chi phí dựng lại index khi khởi động.
- Hiệu năng cache nóng và cache lạnh.

Không so sánh một lần quét tuần tự lạnh với hàng nghìn lần random read nóng rồi kết luận chung. Cần tách thời gian xây dựng index khỏi thời gian lookup, hoặc báo cáo cả hai. Với dữ liệu thay đổi thường xuyên, đo thêm chi phí cập nhật và đồng bộ index.

Các tình huống kiểm thử quan trọng:

| Tình huống | Điều cần xác minh |
|---|---|
| Offset âm hoặc vượt kích thước tệp | Bị từ chối trước khi đọc/ghi |
| Vùng đọc nằm một phần ngoài EOF | Báo EOF hoặc xử lý theo chính sách rõ ràng |
| `read` trả ít byte hơn yêu cầu | Vòng lặp tiếp tục cho đến khi đủ hoặc gặp EOF |
| Ghi tại offset làm tệp mở rộng | Kích thước và vùng trống được xử lý đúng theo định dạng |
| Index trỏ sai offset | Checksum, key hoặc revision phát hiện dữ liệu không khớp |
| Tiến trình dừng giữa ghi dữ liệu và cập nhật index | Phục hồi dựng lại index từ nguồn chuẩn |
| Hai luồng đọc/ghi cùng bản ghi | Khóa hoặc versioning ngăn quan sát trạng thái không nhất quán |
| File bị thay thế trong lúc đang dùng | Cơ chế snapshot/khóa xác định phiên bản người đọc sử dụng |

## 16. Checklist chọn kiểu truy cập

Trước khi chọn API, hãy trả lời:

- Ứng dụng cần bao nhiêu phần trăm dữ liệu trong tệp?
- Các lần đọc có theo thứ tự hay tập trung vào một số key cụ thể?
- Có chỉ mục hoặc cách tính offset đáng tin cậy không?
- Bản ghi có kích thước cố định hay biến đổi?
- Offset và length có được kiểm tra giới hạn và tràn số không?
- Nhiều luồng có dùng chung con trỏ hoặc ghi cùng vùng dữ liệu không?
- Index được cập nhật và phục hồi như thế nào nếu tiến trình dừng giữa chừng?
- Thiết bị đích là HDD, SSD, NVMe hay hệ thống tệp mạng?
- Benchmark có đại diện cho phân bố offset và trạng thái cache thực tế không?

Hãy chọn đọc tuần tự khi cần xử lý phần lớn dữ liệu hoặc khi chưa có chỉ mục hữu ích. Chọn truy cập ngẫu nhiên khi ứng dụng đã biết vị trí cần đọc, có định dạng hỗ trợ offset hoặc có index đáng tin cậy. Dùng positional I/O của `FileChannel` khi cần truy cập nhiều vùng mà không chia sẻ một con trỏ hiện tại; dùng `RandomAccessFile` khi mô hình `seek` đơn giản phù hợp và đã kiểm soát đồng thời. Với hệ thống vừa tra cứu theo khóa vừa cần quét toàn bộ dữ liệu, kết hợp index và thao tác tuần tự thường là lựa chọn thực tế.

Truy cập ngẫu nhiên giảm lượng dữ liệu phải đọc khi vị trí đã biết, nhưng yêu cầu thêm cấu trúc để tìm và xác minh vị trí đó. Truy cập tuần tự đơn giản và tận dụng tốt việc đọc theo khối, nhưng có thể phải quét nhiều dữ liệu không cần thiết. Quyết định đúng đến từ mẫu truy cập, cấu trúc tệp, yêu cầu phục hồi và phép đo trên môi trường triển khai.
