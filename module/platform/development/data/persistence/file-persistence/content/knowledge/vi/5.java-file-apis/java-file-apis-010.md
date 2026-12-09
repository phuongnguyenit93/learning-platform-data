# Lựa chọn API theo yêu cầu bộ nhớ, hiệu năng và tính khả chuyển

Không có một API đọc/ghi tệp nào phù hợp nhất cho mọi dữ liệu. Đọc toàn bộ tệp vào `byte[]` đơn giản và nhanh với dữ liệu nhỏ có giới hạn, nhưng có thể làm tăng mạnh bộ nhớ khi tệp lớn. Stream xử lý tuần tự với bộ nhớ giới hạn; channel hỗ trợ truy cập theo vị trí và thao tác với `ByteBuffer`; memory mapping có thể hữu ích cho dữ liệu lớn cần truy cập ngẫu nhiên; API bất đồng bộ có thể giúp điều phối nhiều thao tác I/O đang chờ. Mỗi lựa chọn có chi phí và giới hạn riêng.

Khi xây dựng lớp lưu trữ bền vững trong Java, cần chọn API theo kích thước dữ liệu, kiểu truy cập, tải đồng thời, yêu cầu durability và filesystem triển khai. Hiệu năng phải được đo trong điều kiện gần với môi trường thật; tính khả chuyển phải được đánh giá theo các khả năng mà provider thực sự hỗ trợ.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`. Java NIO.2 có từ Java 7; các ví dụ dùng thêm `Path.of`, `Files.readString` và `Files.writeString`, nên yêu cầu Java 11 trở lên. Các đoạn mã minh họa phần thân phương thức; hãy khai báo hoặc xử lý các ngoại lệ tương ứng.

## Mục tiêu

Sau bài học, bạn có thể:

- Chọn giữa đọc toàn bộ, stream, buffered I/O, channel, memory mapping và I/O bất đồng bộ.
- Ước lượng tác động của từng cách đọc/ghi đến bộ nhớ, số lần I/O và độ trễ.
- Dùng `ByteBuffer`, `FileChannel` và `SeekableByteChannel` đúng cách khi có partial read/write.
- Phân biệt flush, close, force và các yêu cầu về durability.
- Nhận diện các tính năng phụ thuộc hệ điều hành hoặc filesystem provider.
- Thiết kế phép đo hiệu năng và kiểm thử tính khả chuyển trước khi chọn giải pháp.

## 1. Bắt đầu từ kiểu truy cập dữ liệu

Trước khi chọn lớp Java, hãy xác định cách ứng dụng sử dụng dữ liệu:

| Kiểu truy cập | Đặc điểm | Ví dụ |
|---|---|---|
| Tuần tự (sequential) | Đọc hoặc ghi từ đầu đến cuối, ít quay lại vị trí cũ | Đọc log, import CSV, xuất backup. |
| Theo bản ghi (record-oriented) | Xử lý từng dòng hoặc từng bản ghi có ranh giới rõ | Đọc JSON Lines, journal, tệp cấu hình. |
| Ngẫu nhiên (random access) | Nhảy đến offset hoặc bản ghi cụ thể | Chỉ mục nhị phân, tệp có header và vùng dữ liệu. |
| Nhiều thao tác đồng thời | Có nhiều yêu cầu đọc/ghi đang chờ | Server xử lý nhiều tệp hoặc nhiều client. |
| Ánh xạ dữ liệu (mapped access) | Truy cập vùng tệp như vùng nhớ được ánh xạ | Chỉ mục lớn, cấu trúc dữ liệu truy cập ngẫu nhiên ổn định. |

Đồng thời xác định kích thước nhỏ nhất, trung bình và lớn nhất của tệp; tốc độ tăng trưởng; số reader/writer; mức mất dữ liệu tối đa chấp nhận được; và filesystem có thể là ổ cục bộ, ổ mạng, container volume hay filesystem tùy biến. Những thông tin này thường quyết định lựa chọn tốt hơn việc chỉ nhìn vào một benchmark.

## 2. Đọc toàn bộ dữ liệu vào bộ nhớ

Với tệp nhỏ có giới hạn kích thước rõ ràng, các phương thức tiện ích thường là lựa chọn đơn giản nhất:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path binaryFile = Path.of("data", "settings.bin");
byte[] bytes = Files.readAllBytes(binaryFile);

Path textFile = Path.of("data", "settings.txt");
String text = Files.readString(textFile, java.nio.charset.StandardCharsets.UTF_8);
```

`Files.readAllBytes`, `Files.readString` và `Files.readAllLines` đưa toàn bộ dữ liệu vào bộ nhớ. Với văn bản, `readAllLines` còn tạo danh sách các chuỗi, nên mức sử dụng bộ nhớ có thể lớn hơn đáng kể kích thước byte trên đĩa.

Phù hợp khi:

- Tệp nhỏ và kích thước tối đa được kiểm soát.
- Ứng dụng cần xử lý toàn bộ nội dung cùng lúc.
- Cách triển khai đơn giản có giá trị hơn việc tối ưu một lượng I/O nhỏ.

Không phù hợp khi:

- Tệp có thể tăng đến hàng trăm MB hoặc nhiều GB.
- Nhiều tệp lớn được đọc đồng thời.
- Nội dung có thể được xử lý từng dòng hoặc từng khối.
- Kích thước đầu vào do bên ngoài kiểm soát và chưa có giới hạn tài nguyên.

Một kiểm tra `Files.size(path)` trước khi đọc có thể giúp từ chối tệp quá lớn, nhưng đó chỉ là thông tin tại thời điểm kiểm tra. Tệp có thể thay đổi giữa lần kiểm tra và lần đọc; nếu đầu vào không đáng tin cậy, hãy giới hạn số byte ngay trong lúc đọc.

### Đọc toàn bộ nhưng giới hạn số byte

Ví dụ sau chỉ dành cho dữ liệu nhỏ có giới hạn cứng. Khi vượt quá giới hạn, phương thức dừng đọc và báo lỗi:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] readAtMost(Path path, int maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    try (InputStream input = Files.newInputStream(path);
         ByteArrayOutputStream output = new ByteArrayOutputStream(
                 Math.min(maxBytes, 8192))) {
        byte[] buffer = new byte[8192];
        int total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Input exceeds configured size limit");
            }
            output.write(buffer, 0, count);
            total += count;
        }
        return output.toByteArray();
    }
}
```

`ByteArrayOutputStream.toByteArray()` tạo một bản sao của vùng dữ liệu, vì vậy cách này vẫn có chi phí bộ nhớ bổ sung. Dùng nó cho payload nhỏ đã được giới hạn; với dữ liệu lớn, hãy xử lý từng khối thay vì gom tất cả vào một mảng.

## 3. Stream và buffered I/O cho xử lý tuần tự

Stream phù hợp khi ứng dụng đọc hoặc ghi dữ liệu tuần tự và không cần nhảy đến offset tùy ý. `InputStream`/`OutputStream` làm việc với byte; `Reader`/`Writer` làm việc với ký tự và cần một charset khi chuyển đổi giữa byte với văn bản.

### Đọc tuần tự theo byte

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

void processBinaryFile(Path path) throws IOException {
    byte[] buffer = new byte[16 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            processBytes(buffer, count);
        }
    }
}
```

`processBytes` là phương thức do ứng dụng định nghĩa và chỉ được phép sử dụng các byte từ `0` đến `count - 1` trong buffer hiện tại. Kích thước buffer là một tham số cần đo; buffer lớn hơn không phải lúc nào cũng nhanh hơn.

### Buffer để giảm số lần gọi I/O

`BufferedInputStream` và `BufferedOutputStream` gom nhiều thao tác nhỏ thành các lần đọc/ghi lớn hơn. Với văn bản, `BufferedReader` và `BufferedWriter` hỗ trợ xử lý theo dòng hoặc theo khối ký tự.

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

void copyWithBuffer(Path source, Path target) throws IOException {
    try (var input = new BufferedInputStream(Files.newInputStream(source));
         var output = new BufferedOutputStream(Files.newOutputStream(target))) {
        byte[] buffer = new byte[16 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
    }
}
```

`Files.newInputStream` và `Files.newOutputStream` không cam kết rằng mọi provider đều dùng một kích thước buffer giống nhau. Nếu ứng dụng cần gom các thao tác nhỏ, hãy thêm lớp buffered một cách có chủ đích. Khi thoát `try-with-resources`, `close()` của output stream sẽ flush buffer Java trước khi đóng tài nguyên.

### Đọc văn bản theo dòng

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void importRecords(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            if (line.length() > 1_000_000) {
                throw new IOException("Record is too large");
            }
            processRecord(line);
        }
    }
}
```

Đọc theo dòng giúp giới hạn bộ nhớ theo buffer và bản ghi hiện tại, nhưng một dòng cực lớn vẫn có thể chiếm nhiều bộ nhớ. Nếu định dạng cho phép, hãy đặt giới hạn độ dài bản ghi hoặc dùng parser streaming có giới hạn token/field.

`Files.lines(path, charset)` cũng cung cấp một `Stream<String>` lazy. Stream này giữ tài nguyên đọc tệp và phải được đóng bằng `try-with-resources`; không gọi `Files.lines(...).forEach(...)` mà bỏ qua việc đóng stream.

## 4. Channel cho truy cập theo vị trí và điều khiển byte

Channel làm việc với `ByteBuffer` và có thể cung cấp khả năng mà stream tuần tự không có, như đọc/ghi theo vị trí, truy cập ngẫu nhiên, khóa tệp hoặc memory mapping. Hai abstraction thường gặp là `SeekableByteChannel` và `FileChannel`.

### `SeekableByteChannel`: giao diện truy cập ngẫu nhiên

`SeekableByteChannel` hỗ trợ `read`, `write`, `position`, `size` và `truncate`. Đây là abstraction tương đối tổng quát cho provider có hỗ trợ channel có thể seek.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void readHeader(Path path) throws IOException {
    try (SeekableByteChannel channel = Files.newByteChannel(
            path, StandardOpenOption.READ)) {
        ByteBuffer header = ByteBuffer.allocate(16);
        channel.position(0);

        while (header.hasRemaining()) {
            int count = channel.read(header);
            if (count < 0) {
                throw new IOException("File is shorter than its header");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }

        header.flip();
        processHeader(header);
    }
}
```

`processHeader` là phương thức do ứng dụng định nghĩa. `read` có thể trả về ít byte hơn số byte còn cần; vòng lặp bảo đảm buffer được lấp đầy hoặc phát hiện EOF. Ví dụ dừng với lỗi nếu provider không tạo tiến triển, tránh vòng lặp bận vô hạn.

### `FileChannel`: tính năng chuyên sâu

`FileChannel` cung cấp các tính năng như đọc/ghi tại vị trí, `force`, `lock`, `transferTo`, `transferFrom` và `map`. Nó phù hợp khi ứng dụng cần kiểm soát offset, đồng bộ dữ liệu hoặc làm việc với cấu trúc tệp nhị phân.

Ghi toàn bộ một buffer:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeBytes(Path path, byte[] data) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(data);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(false);
    }
}
```

`FileChannel.write` cũng có thể ghi ít byte hơn yêu cầu. Luôn kiểm tra `buffer.hasRemaining()` cho đến khi toàn bộ dữ liệu được ghi. `force(false)` yêu cầu đồng bộ nội dung tệp; `force(true)` còn yêu cầu đồng bộ metadata của tệp. Mức đảm bảo cuối cùng phụ thuộc provider, filesystem, hệ điều hành và thiết bị lưu trữ.

`transferTo` và `transferFrom` có thể giúp truyền dữ liệu giữa các channel với ít thao tác sao chép trung gian hơn trong một số provider. Không giả định một lời gọi sẽ truyền hết số byte yêu cầu hoặc luôn dùng zero-copy; kiểm tra giá trị trả về và lặp theo offset đến khi hoàn tất. Nếu provider trả về 0 mà dữ liệu vẫn còn, ứng dụng cần chiến lược fallback hoặc xử lý không tiến triển thay vì lặp bận vô hạn.

Khi mở với `StandardOpenOption.APPEND`, thao tác ghi được định vị ở cuối tệp theo quy tắc của provider. Tính nguyên tử của việc chuyển vị trí đến cuối và ghi dữ liệu phụ thuộc hệ thống. Không coi `APPEND` là khóa liên tiến trình hoặc bảo đảm rằng nhiều writer sẽ luôn ghi các bản ghi lớn thành từng khối không xen kẽ.

### Heap buffer và direct buffer

`ByteBuffer.allocate(size)` tạo buffer trên heap; `ByteBuffer.allocateDirect(size)` yêu cầu vùng nhớ direct ngoài heap. Direct buffer có thể giảm một số lần sao chép trung gian trong một số đường I/O, nhưng cấp phát và thu hồi thường tốn chi phí hơn, đồng thời sử dụng bộ nhớ ngoài heap.

Không mặc định rằng direct buffer luôn nhanh hơn. Hãy bắt đầu với heap buffer, đo bằng dữ liệu và tải thực tế, rồi thử direct buffer khi profiling cho thấy chi phí sao chép đáng kể. Tránh cấp phát direct buffer mới cho mỗi bản ghi nhỏ; nếu phù hợp, tái sử dụng buffer theo vòng đời có kiểm soát.

### Khi nào dùng channel thay cho stream?

- Cần đọc/ghi tại offset cụ thể hoặc cập nhật header/index: chọn channel.
- Cần `force`, `FileLock` hoặc memory mapping: chọn `FileChannel` nếu provider hỗ trợ.
- Chỉ xử lý tuần tự byte hoặc văn bản: stream/reader/writer thường đơn giản hơn.
- Cần khả chuyển qua provider chỉ hỗ trợ channel seek tổng quát: cân nhắc `SeekableByteChannel` qua `Files.newByteChannel`.

## 5. Memory-mapped file

`FileChannel.map` ánh xạ một vùng của tệp vào bộ nhớ địa chỉ của tiến trình. Ứng dụng truy cập dữ liệu qua `MappedByteBuffer`, trong khi hệ điều hành quản lý việc đưa các trang dữ liệu vào/ra bộ nhớ vật lý.

Memory mapping có thể hữu ích khi:

- Dữ liệu lớn và được truy cập ngẫu nhiên nhiều lần.
- Cấu trúc tệp có offset ổn định và parser có thể truy cập trực tiếp vùng byte.
- Việc tận dụng cơ chế page cache của hệ điều hành có lợi cho workload.

Nó có thể không phù hợp khi:

- Tệp nhỏ hoặc chỉ được đọc một lần tuần tự.
- Tệp thường xuyên bị thay thế, truncate hoặc xóa.
- Ứng dụng cần vòng đời giải phóng mapping có thể kiểm soát rõ ràng.
- Filesystem provider không hỗ trợ `FileChannel` hoặc mapping theo cách cần thiết.

Ví dụ tối giản cho tệp không rỗng:

```java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void inspectMappedFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long length = channel.size();
        if (length == 0) {
            return;
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, length);
        byte firstByte = mapped.get(0);
        processFirstByte(firstByte);
    }
}
```

`processFirstByte` là phương thức nghiệp vụ do ứng dụng định nghĩa. Đóng `FileChannel` không có nghĩa mapping được giải phóng ngay lập tức; `MappedByteBuffer` có vòng đời gắn với việc thu hồi buffer và cơ chế runtime. Không giả định có thể lập tức đổi tên hoặc xóa tệp đang được map, đặc biệt trên Windows. Kích thước mapping còn bị giới hạn bởi tài nguyên địa chỉ và giới hạn của JVM/provider; không cố ánh xạ tùy ý một tệp rất lớn trong một vùng duy nhất.

Với mapping ghi được, `MappedByteBuffer.force()` yêu cầu ghi các thay đổi của vùng ánh xạ xuống thiết bị theo hợp đồng Java. Nó không thay thế thiết kế commit, checksum, atomic publish hoặc backup. Cần có giao thức riêng để nhiều tiến trình không ghi đè lên cùng vùng dữ liệu mà không phối hợp.

## 6. I/O bất đồng bộ

`AsynchronousFileChannel` cung cấp các thao tác đọc/ghi bất đồng bộ qua `Future` hoặc `CompletionHandler`. Điều này cho phép chương trình tiếp tục làm việc trong khi I/O đang chờ, hữu ích khi có nhiều yêu cầu độc lập đang diễn ra.

Tuy nhiên, tên “asynchronous” không bảo đảm mọi hệ điều hành và provider đều dùng cơ chế I/O không chặn ở tầng kernel. Provider có thể triển khai bằng thread pool. Vì vậy, lợi ích thực tế phụ thuộc workload, provider và cách quản lý executor.

Chọn API bất đồng bộ khi:

- Có nhiều thao tác I/O độc lập và ứng dụng có thể xử lý kết quả khi hoàn tất.
- Cần tránh giữ thread gọi chờ từng thao tác.
- Có mô hình xử lý lỗi, timeout, cancellation và backpressure rõ ràng.

Không cần chọn API bất đồng bộ chỉ vì ứng dụng có một tệp lớn. Nếu luồng công việc vốn phải chờ kết quả trước khi tiếp tục, I/O đồng bộ có thể đơn giản và dễ kiểm soát hơn.

Khi dùng `AsynchronousFileChannel`, cần quản lý vòng đời channel, executor và buffer. Không tái sử dụng một `ByteBuffer` cho thao tác khác khi thao tác bất đồng bộ trước đó chưa hoàn tất. Xử lý lỗi trong callback phải được ghi nhận và chuyển đến luồng điều phối phù hợp; không bỏ qua exception trong `CompletionHandler.failed`.

## 7. Flush, close, force và durability

Các khái niệm này không đồng nghĩa:

| Thao tác | Ý nghĩa | Bảo đảm chính |
|---|---|---|
| `flush()` trên writer/stream có buffer | Đẩy dữ liệu khỏi buffer Java xuống stream bên dưới | Không đồng nghĩa dữ liệu đã bền vững trên thiết bị. |
| `close()` | Hoàn tất tài nguyên, thường flush buffer rồi đóng handle | Giải phóng tài nguyên; không phải cam kết phổ quát về chống mất điện. |
| `FileChannel.force(false)` | Yêu cầu đồng bộ nội dung tệp | Không yêu cầu đồng bộ mọi metadata của tệp. |
| `FileChannel.force(true)` | Yêu cầu đồng bộ nội dung và metadata của tệp | Mức bền vững mạnh hơn theo hợp đồng provider/OS; vẫn phụ thuộc thiết bị và filesystem. |
| `MappedByteBuffer.force()` | Yêu cầu ghi các thay đổi của vùng mapped | Không thay thế giao thức commit cho toàn bộ dữ liệu. |

Nếu dữ liệu chỉ là cache có thể tái tạo, chi phí force sau mỗi bản ghi có thể không cần thiết. Nếu dữ liệu là giao dịch quan trọng, cần xác định điểm commit và mức durability mong muốn. Có thể gom nhiều bản ghi thành một nhóm rồi force theo chính sách, nhưng phải xác định rõ cửa sổ mất dữ liệu có thể xảy ra.

Một quy trình cập nhật quan trọng thường ghi vào tệp tạm cùng filesystem, ghi đủ byte, force tệp tạm, kiểm tra nội dung rồi di chuyển để công bố. Atomic move bảo vệ tính nguyên tử của thay đổi tên khi provider hỗ trợ; nó không tự đảm bảo metadata thư mục đã bền vững sau mất điện. Backup và kiểm thử khôi phục vẫn cần thiết.

## 8. Tính khả chuyển giữa hệ điều hành và provider

Java NIO.2 tạo một giao diện chung, nhưng không làm cho mọi filesystem có cùng khả năng hoặc cùng ngữ nghĩa.

| Khía cạnh | Khác biệt cần dự liệu |
|---|---|
| Tên và dấu phân cách | Ký tự cấm, tên dành riêng, chữ hoa/chữ thường và chuẩn hóa Unicode có thể khác nhau. |
| Symbolic link | Quyền tạo link, cách phân giải và chính sách theo link phụ thuộc hệ thống. |
| Quyền truy cập | POSIX permission, ACL, DOS attributes và owner view không có mặt đồng nhất. |
| Đổi tên/xóa tệp đang mở | POSIX thường cho phép handle cũ tiếp tục truy cập; Windows có thể từ chối tùy cờ chia sẻ. |
| Atomic move | Chỉ được bảo đảm khi provider hỗ trợ và các điều kiện của filesystem đáp ứng. |
| File lock | Cách khóa được triển khai và mức phối hợp trên filesystem mạng có thể khác nhau. |
| Dấu thời gian | Độ chính xác, khả năng cập nhật và ý nghĩa của các mốc thời gian không đồng nhất. |
| File channel, mapping, async | Provider tùy biến có thể không hỗ trợ một số tính năng hoặc có hiệu năng khác provider mặc định. |
| Charset mặc định | Phụ thuộc runtime/cấu hình; luôn chỉ rõ charset cho dữ liệu văn bản có định dạng. |

### Giữ mã ở mức abstraction phù hợp

Nếu chỉ cần đọc/ghi tuần tự, `Files.newInputStream`, `newOutputStream`, `newBufferedReader` và `newBufferedWriter` thường dễ chuyển sang provider khác hơn việc dựa vào tính năng riêng của `FileChannel`.

Nếu cần truy cập ngẫu nhiên nhưng không cần `force`, mapping hay lock, `Files.newByteChannel` trả về `SeekableByteChannel` có thể đủ. Chỉ dùng `FileChannel` khi cần các khả năng bổ sung và đã xác minh provider hỗ trợ.

Không giả định một tính năng được hỗ trợ chỉ vì mã biên dịch được. Hãy kiểm tra tài liệu provider, xử lý `UnsupportedOperationException`, `AtomicMoveNotSupportedException` hoặc `IOException`, rồi chạy kiểm thử trên filesystem đích.

### Tránh phụ thuộc đường dẫn nền tảng

Tạo đường dẫn bằng các thành phần:

```java
Path dataRoot = Path.of(configuredRoot);
Path record = dataRoot.resolve("records").resolve("record-001.dat");
```

Không nối chuỗi đường dẫn bằng dấu phân cách cố định. Đường dẫn tương đối cũng không nên phụ thuộc vào working directory ngẫu nhiên; lấy root từ cấu hình hoặc một vị trí ứng dụng đã xác định.

## 9. Bảng chọn API theo bộ nhớ, hiệu năng và khả năng

| API/cách làm | Mô hình bộ nhớ | Kiểu truy cập | Khi nên cân nhắc | Hạn chế chính |
|---|---|---|---|---|
| `Files.readAllBytes` / `readString` | Tỷ lệ với toàn bộ tệp | Toàn bộ nội dung | Tệp nhỏ, giới hạn kích thước rõ | Dễ gây áp lực heap với tệp lớn. |
| `Files.readAllLines` | Toàn bộ danh sách dòng và chuỗi | Tuần tự nhưng giữ tất cả kết quả | Tệp văn bản nhỏ cần danh sách | Chi phí object/heap cao. |
| `InputStream` / `Reader` | Buffer và dữ liệu đang xử lý | Tuần tự | Import/export, log, dữ liệu lớn | Không seek trực tiếp. |
| Buffered stream/reader/writer | Buffer hữu hạn cộng dữ liệu đang xử lý | Tuần tự | Nhiều thao tác nhỏ | Buffer thêm độ trễ và bộ nhớ nhỏ; cần đo kích thước. |
| `SeekableByteChannel` | Buffer do ứng dụng cấp | Theo vị trí | Truy cập ngẫu nhiên cần tính tổng quát | Không có mọi tính năng riêng của `FileChannel`. |
| `FileChannel` | Buffer do ứng dụng cấp | Tuần tự hoặc theo offset | `force`, lock, transfer, map, random access | Khả năng và ngữ nghĩa phụ thuộc provider. |
| `MappedByteBuffer` | Không gian địa chỉ ánh xạ và page cache | Truy cập vùng dữ liệu | Tệp lớn, truy cập ngẫu nhiên lặp lại | Vòng đời mapping và tính khả chuyển phức tạp. |
| `AsynchronousFileChannel` | Buffer cho mỗi thao tác đang chờ | Bất đồng bộ | Nhiều I/O độc lập, cần callback/future | Quản lý concurrency và executor phức tạp. |

Một quy tắc khởi đầu hợp lý:

1. Tệp nhỏ, có giới hạn: dùng `readString` hoặc `readAllBytes`.
2. Tệp lớn, xử lý tuần tự: dùng stream có buffer.
3. Cần offset, header/index hoặc ghi đồng bộ: dùng channel.
4. Truy cập ngẫu nhiên lớn và lặp lại: thử memory mapping nếu provider hỗ trợ.
5. Nhiều I/O độc lập đang chờ: đánh giá asynchronous channel.

Đây là điểm xuất phát để thử nghiệm, không phải quy tắc hiệu năng tuyệt đối. Thiết bị lưu trữ, cache hệ điều hành, kích thước bản ghi, số thread và filesystem có thể thay đổi kết quả.

## 10. Đo hiệu năng đúng cách

Không chọn API chỉ dựa trên một lần chạy hoặc một con số MB/s. Phép đo nên đại diện cho workload của ứng dụng và ghi nhận cả tốc độ lẫn tác động tài nguyên.

### Những gì cần đo

- **Throughput**: byte hoặc bản ghi xử lý mỗi giây.
- **Latency**: thời gian cho một lần đọc/ghi; xem cả percentile như p95/p99 nếu có tải đồng thời.
- **Heap và allocation**: lượng heap sử dụng, số lần cấp phát và áp lực garbage collection.
- **Native/direct memory**: bộ nhớ ngoài heap khi dùng direct buffer hoặc mapping.
- **CPU**: chi phí parse, copy, checksum, encode/decode và callback.
- **Số thao tác I/O**: kích thước request, số lần read/write và số lần flush/force.
- **Độ bền vững**: thời gian commit khi phải force và kết quả phục hồi sau sự cố.

### Cách tổ chức phép đo

1. Chuẩn bị tập dữ liệu giống kích thước và phân bố của môi trường thật, bao gồm cả tệp nhỏ, tệp lớn và trường hợp biên.
2. Chạy các lựa chọn trên cùng máy, cùng filesystem, cùng dữ liệu và cùng chế độ cache nếu có thể kiểm soát.
3. Tách thời gian mở tệp, đọc/ghi, parse, flush/force và đóng tài nguyên để biết chi phí nằm ở đâu.
4. Có warm-up và nhiều lần chạy; báo cáo median và percentile thay vì chỉ lấy lần tốt nhất.
5. Đo dưới tải đồng thời thực tế, không chỉ một thread tuần tự.
6. Lặp lại trên filesystem và hệ điều hành mà sản phẩm hỗ trợ.
7. Kiểm tra kết quả dữ liệu sau mỗi phép đo để chắc chắn tối ưu không làm mất hoặc thay đổi byte.

Nếu dự án có benchmark harness, hãy dùng nó và giữ cấu hình benchmark cùng phiên bản runtime. Với Java, JMH phù hợp cho microbenchmark mã Java; tuy nhiên, benchmark I/O vẫn cần kiểm soát cache, filesystem, thiết bị và trạng thái môi trường. Một microbenchmark trong bộ nhớ không thể đại diện cho hiệu năng lưu trữ trên đĩa.

## 11. Những lỗi thường gặp khi tối ưu

### Đọc toàn bộ tệp vì mã ngắn hơn

Mã ngắn không đồng nghĩa chi phí thấp. Nếu tệp tăng ngoài dự kiến, `readAllBytes` có thể gây `OutOfMemoryError`. Đặt giới hạn hoặc chuyển sang xử lý theo luồng.

### Tăng buffer mà không đo

Buffer quá lớn làm tăng bộ nhớ trên mỗi thao tác và có thể làm giảm số luồng xử lý đồng thời. Buffer quá nhỏ làm tăng số lần gọi. Thử một số kích thước đại diện và đo trên thiết bị mục tiêu.

### Giả định một lần `read` hoặc `write` xử lý toàn bộ buffer

Channel được phép đọc/ghi một phần. Luôn kiểm tra số byte trả về và lặp đến khi hoàn tất hoặc gặp EOF/lỗi.

### Dùng direct buffer cho mọi trường hợp

Direct buffer có chi phí cấp phát và quản lý riêng. Chỉ dùng khi profiling chứng minh có lợi và vòng đời buffer được quản lý tốt.

### Dùng memory mapping cho tệp thay đổi liên tục

Mapping làm vòng đời tệp phức tạp. Tệp bị truncate hoặc thay đổi trong khi mapping còn được dùng có thể tạo lỗi khó xử lý; trên một số hệ điều hành mapping còn cản trở đổi tên/xóa.

### Gọi `flush()` rồi cho rằng dữ liệu đã bền vững

Flush đẩy dữ liệu khỏi buffer Java, không đảm bảo đã xuống thiết bị. Với yêu cầu durability, xác định điểm commit và cân nhắc `FileChannel.force` theo chính sách.

### Dùng API nâng cao mà không kiểm tra provider

Không phải filesystem nào cũng hỗ trợ file lock, atomic move, mapping hoặc async channel. Kiểm tra và kiểm thử trên provider thực tế.

### Tối ưu throughput nhưng bỏ qua độ trễ và khả năng phục hồi

Một phương án ghi theo lô có thể tăng throughput nhưng kéo dài thời gian dữ liệu chưa được force. Đánh giá cả latency, cửa sổ mất dữ liệu và thời gian phục hồi.

## 12. Quy trình ra quyết định

Khi chọn API cho một thành phần lưu trữ, hãy đi lần lượt qua các câu hỏi:

1. Dữ liệu có kích thước tối đa nhỏ và được kiểm soát không? Nếu có, đọc toàn bộ có thể phù hợp; nếu không, ưu tiên streaming.
2. Dữ liệu được xử lý tuần tự hay cần seek? Tuần tự dùng stream; seek dùng `SeekableByteChannel` hoặc `FileChannel`.
3. Có cần `force`, lock, mapping hoặc transfer không? Nếu có, xác minh `FileChannel` được provider hỗ trợ.
4. Có nhiều thao tác I/O độc lập đang chờ không? Nếu có, benchmark `AsynchronousFileChannel` và tính cả chi phí executor/callback.
5. Có yêu cầu chống mất dữ liệu sau crash không? Xác định điểm commit, buffer flush, force, atomic publish và backup.
6. Sản phẩm chạy trên filesystem nào? Kiểm tra charset, quyền, symbolic link, atomic move, lock và vòng đời handle.
7. Phép đo trên workload đại diện có cho thấy cải thiện không? Nếu chưa, giữ giải pháp đơn giản và dễ kiểm thử.

## Bài tập thực hành

Tạo một tệp nhị phân chứa nhiều bản ghi có độ dài cố định. Viết ba cách đọc: `Files.readAllBytes`, `BufferedInputStream` và `FileChannel`. Mỗi cách phải giải mã cùng số bản ghi và tạo cùng kết quả kiểm tra. Đo thời gian, heap allocation và throughput với nhiều kích thước tệp.

Tiếp theo, thêm truy cập ngẫu nhiên để đọc bản ghi theo offset bằng `SeekableByteChannel` và `FileChannel`. Thử heap buffer với direct buffer, thay đổi kích thước buffer và ghi nhận số lần đọc/ghi thực tế.

Cuối cùng, chạy thử trên ít nhất hai filesystem hoặc hệ điều hành nếu môi trường cho phép. Kiểm tra atomic move, file lock, rename/delete khi channel đang mở và khả năng đóng tài nguyên. Viết bảng quyết định giải thích vì sao API được chọn đáp ứng giới hạn bộ nhớ, yêu cầu hiệu năng và nền tảng triển khai của ứng dụng.
