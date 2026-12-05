# Đóng FileChannel và tài nguyên mở qua Files

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. File I/O cũng tiêu thụ tài nguyên runtime: một file đang mở thường gắn với file descriptor/handle của hệ điều hành, channel, buffer và đôi khi là lock hoặc vùng nhớ ánh xạ.

`FileChannel`, `SeekableByteChannel`, `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter`, `DirectoryStream` và các `Stream<Path>` được tạo bởi một số API `Files` đều có vòng đời cần được quản lý. Nếu quên đóng, ứng dụng có thể giữ file descriptor, làm file không thể xóa/đổi tên trên một số hệ điều hành, cạn giới hạn open files hoặc giữ tài nguyên lâu hơn request. Cách làm chuẩn là xác định rõ owner và đóng tài nguyên theo scope bằng **try-with-resources**.

## 1. File path không phải file descriptor

`Path` chỉ biểu diễn tên/đường dẫn tới một file hoặc thư mục. Tạo một `Path` bằng `Path.of(...)` không mở file và không giữ file descriptor.

```java
import java.nio.file.Path;

Path path = Path.of("/var/app/data/report.csv");
```

Ngược lại, các API mở file hoặc thư mục có thể trả về một object nắm giữ tài nguyên native:

- `FileChannel` hoặc `SeekableByteChannel`.
- `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter`.
- `DirectoryStream<Path>`.
- `Stream<Path>` từ `Files.list`, `Files.walk`, `Files.find`.
- `Stream<String>` từ `Files.lines`.
- `AsynchronousFileChannel`.

Các object này thường triển khai `AutoCloseable` hoặc `Closeable`, vì vậy có thể quản lý bằng try-with-resources.

### File descriptor là gì?

Trên Unix/Linux, file descriptor (FD) là một số nguyên nhỏ mà process dùng để tham chiếu một open file description, socket, pipe hoặc một số tài nguyên kernel khác. Trên Windows, khái niệm tương ứng thường là handle. Java API che giấu phần lớn chi tiết này, nhưng một channel/stream mở file vẫn có thể tiêu thụ handle hệ điều hành.

Mỗi process có giới hạn số descriptor/handle đang mở. Mở quá nhiều file mà không đóng có thể dẫn đến lỗi như `Too many open files` (`EMFILE` trên Linux), không thể mở socket/file mới hoặc làm các thao tác I/O thất bại.

## 2. Quy tắc ownership: ai mở thì ai đóng

Mọi tài nguyên mở cần có một owner chịu trách nhiệm kết thúc vòng đời. Một quy tắc dễ áp dụng là **component tạo hoặc nhận ownership của tài nguyên phải đóng nó đúng một lần khi scope kết thúc**.

| Trường hợp | Ownership phù hợp | Quy tắc đóng |
|---|---|---|
| Method tự gọi `Files.newInputStream()` | Method/task mở stream | Đóng trong cùng method bằng try-with-resources |
| Method nhận `InputStream` từ caller | Caller thường vẫn sở hữu stream | Không tự đóng nếu hợp đồng chỉ mượn; ghi rõ semantics |
| Service mở `FileChannel` để xử lý một job | Job/service sở hữu channel | Đóng khi job kết thúc hoặc thất bại |
| Method trả stream mở cho caller | Ownership được chuyển cho caller | Caller phải đóng; API cần ghi rõ |
| `Files.lines()` trả stream gắn với file | Caller nhận stream và chịu trách nhiệm đóng | Dùng try-with-resources quanh stream |
| `DirectoryStream` được tạo trong scope | Scope tạo directory stream | Đóng sau khi duyệt xong |

Không nên đóng tài nguyên của caller chỉ vì method hiện tại đã dùng xong một phần dữ liệu. Ngược lại, nếu method tạo resource rồi trả ra ngoài, nó phải chuyển ownership một cách rõ ràng; không được đóng resource trước khi caller sử dụng.

### Phân biệt close wrapper và close tài nguyên gốc

Một wrapper như `BufferedInputStream` hoặc `BufferedReader` thường đóng stream/reader bên dưới khi wrapper được đóng. Vì vậy, chỉ cần đóng wrapper ngoài cùng nếu wrapper sở hữu delegate theo hợp đồng API. Đóng cả wrapper lẫn delegate ở hai scope khác nhau có thể tạo double-close hoặc làm một consumer khác mất quyền sử dụng tài nguyên.

Một số implementation cho phép gọi `close()` nhiều lần mà không gây lỗi, nhưng không nên dựa vào tính idempotent đó nếu API không cam kết. Thiết kế ownership một owner giúp tránh cả quên đóng lẫn đóng nhầm.

## 3. Try-with-resources là cách mặc định

Try-with-resources tự gọi `close()` cho resource khi rời scope, kể cả khi block kết thúc bình thường hoặc ném exception.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("input.txt");

try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`BufferedReader` được đóng tự động. Nó cũng đóng reader/stream bên dưới mà nó sở hữu. Nếu `process()` ném exception, `close()` vẫn được gọi.

### Đóng nhiều resource

Có thể khai báo nhiều resource trong cùng một try-with-resources:

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(destination)) {
    input.transferTo(output);
}
```

Các resource được đóng theo thứ tự ngược với thứ tự khai báo: `output` đóng trước, sau đó `input`. Đây thường là thứ tự mong muốn vì resource phụ thuộc/được tạo sau sẽ kết thúc trước.

### Exception khi close

Nếu phần thân try ném exception và `close()` cũng ném exception, exception từ phần thân vẫn là exception chính; lỗi đóng resource được thêm vào danh sách suppressed exceptions. Có thể đọc qua `Throwable.getSuppressed()`.

Đây là một ưu điểm quan trọng so với `finally` viết thủ công, nơi lỗi từ `close()` có thể vô tình che mất lỗi gốc nếu xử lý không cẩn thận.

## 4. Đóng FileChannel

`FileChannel` là channel đọc/ghi file có hỗ trợ vị trí, kích thước, force dữ liệu xuống storage, file lock và memory mapping. Nó triển khai `AutoCloseable` thông qua `AbstractInterruptibleChannel`/`Channel`, nên dùng try-with-resources.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data.bin");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(new byte[] {1, 2, 3, 4});
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}
```

Khi block kết thúc, channel được đóng và handle hệ điều hành liên quan được giải phóng theo implementation. Vòng lặp `while (buffer.hasRemaining())` quan trọng vì một lần `write()` không bắt buộc ghi hết toàn bộ buffer.

### Đọc bằng FileChannel

```java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(8192);
    int bytesRead;
    while ((bytesRead = channel.read(buffer)) != -1) {
        buffer.flip();
        consume(buffer);
        buffer.clear();
    }
}
```

Đoạn mã giả định `consume()` đọc dữ liệu đồng bộ trước khi buffer được `clear()`. Nếu `consume()` giữ buffer để xử lý bất đồng bộ, cần chuyển quyền sở hữu hoặc sao chép dữ liệu; không tái sử dụng buffer khi consumer vẫn đang đọc.

### Mở channel bằng helper

Nếu method cần trả kết quả đã đọc, nên giữ channel trong scope method và trả dữ liệu đã materialize:

```java
byte[] readAll(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (size > Integer.MAX_VALUE) {
            throw new IOException("File is too large for a byte array");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                break;
            }
        }
        buffer.flip();
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }
}
```

Đây là ví dụ đơn giản cho file nhỏ và giả định file không thay đổi nội dung/kích thước trong lúc đọc. Nếu file bị rút ngắn, code chỉ trả các byte thực sự đọc được; nếu file tăng kích thước sau khi lấy `size`, phần tăng thêm không nằm trong buffer. Việc cấp phát một byte array lớn có thể gây áp lực heap. Với file lớn hoặc file có thể thay đổi đồng thời, nên xử lý theo chunk/stream và xác định semantics nhất quán dữ liệu.

## 5. Đóng tài nguyên do Files mở

`Files` là utility class. Không phải mọi method của nó đều trả về tài nguyên mở. Cần phân biệt method thao tác ngắn hạn nội bộ với method trả về stream/channel mà caller phải đóng.

| API | Giá trị trả về | Có cần caller đóng? |
|---|---|---|
| `Files.newInputStream(path)` | `InputStream` mở | Có |
| `Files.newOutputStream(path, options...)` | `OutputStream` mở | Có |
| `Files.newBufferedReader(path, charset)` | `BufferedReader` mở | Có |
| `Files.newBufferedWriter(path, charset, options...)` | `BufferedWriter` mở | Có |
| `Files.newByteChannel(path, options...)` | `SeekableByteChannel` mở | Có |
| `Files.newDirectoryStream(path)` | `DirectoryStream<Path>` mở | Có |
| `Files.list(path)` | `Stream<Path>` gắn với directory | Có, đóng stream |
| `Files.walk(path)` / `find(...)` | `Stream<Path>` gắn với traversal | Có, đóng stream |
| `Files.lines(path)` | `Stream<String>` gắn với file | Có, đóng stream |
| `Files.readAllBytes(path)` | `byte[]` | Không có resource mở được trả về |
| `Files.readAllLines(path)` | `List<String>` | Không có resource mở được trả về |
| `Files.write(path, bytes, options...)` | `Path` | Method quản lý I/O nội bộ |
| `Files.copy(path, path)` | `long` byte count | Method quản lý I/O nội bộ |

Quy tắc thực tế: nếu API trả về một object stream/channel/iterator tài nguyên có `close()`, hãy đọc Javadoc và quản lý lifecycle của object đó. Đừng chỉ nhìn thấy tiền tố `Files` rồi giả định mọi thứ đã được đóng tự động.

## 6. InputStream và OutputStream mở qua Files

`Files.newInputStream()` và `Files.newOutputStream()` trả stream mở. Caller phải đóng stream sau khi dùng.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("source.bin");
Path target = Path.of("target.bin");

try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

`transferTo()` không tự đóng hai stream. Try-with-resources đảm bảo cả hai được đóng dù copy thất bại.

### Phân biệt overload Files.copy

- `Files.copy(InputStream in, Path target, ...)`: không đóng stream `in`; caller vẫn sở hữu và phải đóng nó.
- `Files.copy(Path source, OutputStream out)`: không đóng stream `out`; caller vẫn sở hữu và phải đóng nó.
- `Files.copy(Path source, Path target, ...)`: method mở và quản lý các tài nguyên nội bộ cần thiết cho thao tác copy.

Quy tắc này quan trọng khi truyền stream giữa các component. Method nhận stream từ caller thường không nên tự đóng stream nếu hợp đồng chỉ mượn; ngược lại, caller không được quên đóng stream mà chính nó đã mở.

## 7. BufferedReader và BufferedWriter

`Files.newBufferedReader()` và `Files.newBufferedWriter()` trả wrapper có buffer và đóng tài nguyên nền khi `close()` được gọi.

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path output = Path.of("events.log");

try (BufferedWriter writer = Files.newBufferedWriter(
        output,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.APPEND)) {
    writer.write("job completed");
    writer.newLine();
}
```

Đóng writer giúp flush dữ liệu buffer và đóng file resource. Nếu chỉ gọi `flush()` mà không `close()`, handle có thể vẫn mở. Nếu ứng dụng cần giữ writer sống qua nhiều request, hãy quản lý nó như một service-level resource có lifecycle rõ ràng, không mở một writer mới mỗi lần ghi rồi quên đóng.

Nên chỉ định charset rõ ràng, ví dụ UTF-8, để tránh phụ thuộc charset mặc định của môi trường. Các option `CREATE`, `TRUNCATE_EXISTING`, `APPEND`, `WRITE` cần chọn theo semantics mong muốn; không kết hợp các option xung đột.

## 8. Files.lines(): Stream cũng là resource

`Files.lines(path)` trả `Stream<String>` được đọc lazy từ file. Stream này giữ resource mở và phải được đóng bằng try-with-resources, kể cả khi terminal operation kết thúc sớm hoặc ném exception.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path path = Path.of("application.log");

try (Stream<String> lines = Files.lines(path)) {
    long errors = lines
        .filter(line -> line.contains("ERROR"))
        .count();
    report(errors);
}
```

Không nên viết:

```java
long errors = Files.lines(path)
    .filter(line -> line.contains("ERROR"))
    .count();
```

Đoạn code thứ hai không có nơi đóng stream. Sau khi đếm xong, file descriptor có thể vẫn được giữ cho đến khi resource được dọn theo cách khác; không nên dựa vào GC để đóng đúng thời điểm.

### Stream có thể kết thúc sớm

Các terminal operation như `findFirst()`, `anyMatch()` hoặc `limit()` có thể dừng đọc trước khi hết file. Dù stream đã không còn được dùng, vẫn phải đóng nó:

```java
try (Stream<String> lines = Files.lines(path)) {
    return lines.anyMatch(line -> line.startsWith("READY"));
}
```

### Lỗi I/O trong pipeline

`Files.lines()` có thể ném `IOException` khi mở stream. Lỗi đọc xảy ra trong quá trình duyệt thường được biểu diễn bằng `UncheckedIOException` từ pipeline stream. Try-with-resources vẫn đóng stream khi pipeline ném exception; caller nên unwrap/ghi nhận nguyên nhân phù hợp.

## 9. Files.list(), walk() và find()

`Files.list()`, `Files.walk()` và `Files.find()` trả stream được gắn với tài nguyên directory traversal. Stream phải được đóng.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path root = Path.of("/var/app/archive");

try (Stream<Path> paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .filter(path -> path.toString().endsWith(".log"))
         .forEach(this::processLog);
}
```

`Files.walk()` có thể mở nhiều directory trong quá trình traversal. Đóng stream sẽ giải phóng các directory stream liên quan. Nếu traversal bị dừng do exception hoặc short-circuit, try-with-resources vẫn đóng resource.

### Không giữ stream qua request mà không có owner

Tránh trả `Files.walk()` hoặc `Files.list()` trực tiếp từ service nếu caller không được thông báo rõ phải đóng stream. Nếu API trả stream, ghi rõ ownership trong Javadoc và caller phải dùng try-with-resources. Trong nhiều API ứng dụng, tốt hơn là xử lý traversal trong service rồi trả danh sách kết quả giới hạn, iterator riêng có `close()`, hoặc callback có scope.

### Traversal lớn và bộ nhớ

`Files.walk()` là lazy, không materialize toàn bộ cây thư mục ngay lập tức. Tuy nhiên, traversal vẫn tiêu thụ directory handle và có thể giữ nhiều trạng thái. Không chạy song song nhiều traversal lớn không giới hạn. Hãy giới hạn concurrency, đóng stream sớm và tránh giữ `Stream<Path>` trong field lâu dài.

## 10. DirectoryStream

`Files.newDirectoryStream()` trả `DirectoryStream<Path>`, là resource phải đóng. Đây là API có thể duyệt entry theo kiểu streaming mà không cần materialize toàn bộ tên file vào một list.

```java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path directory = Path.of("/var/app/incoming");

try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory, "*.csv")) {
    for (Path entry : entries) {
        processFile(entry);
    }
}
```

Iterator của `DirectoryStream` chỉ được lấy một lần theo hợp đồng API. Không nên chia sẻ cùng một `DirectoryStream` cho nhiều thread để duyệt đồng thời. Đóng stream khi kết thúc vòng lặp hoặc khi xử lý lỗi.

### DirectoryStream.Filter

Filter chạy trong lúc duyệt directory. Nên giữ filter nhẹ, tránh gọi network/database hoặc thực hiện công việc dài bên trong filter vì có thể giữ directory handle lâu hơn cần thiết. Nếu cần xử lý nặng, thu thập một batch path giới hạn rồi đóng directory stream trước khi thực thi công việc lâu dài.

## 11. Files.newByteChannel() và SeekableByteChannel

`Files.newByteChannel()` trả về `SeekableByteChannel`, có thể đọc, ghi, truy cập vị trí và kích thước. Nếu cần API channel chung thay vì `FileChannel` cụ thể, đây là lựa chọn phù hợp.

```java
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (SeekableByteChannel channel = Files.newByteChannel(
        Path.of("data.bin"),
        StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    while (channel.read(buffer) >= 0) {
        buffer.flip();
        consume(buffer);
        buffer.clear();
    }
}
```

`SeekableByteChannel` cũng là `AutoCloseable`. Không cần ép kiểu sang `FileChannel` nếu code chỉ cần contract của `SeekableByteChannel`. Nếu cần `map`, `transferTo`, `force` hoặc file lock, mở trực tiếp `FileChannel`.

## 12. AsynchronousFileChannel

`AsynchronousFileChannel` hỗ trợ I/O bất đồng bộ thông qua `Future` hoặc completion handler. Nó vẫn là resource có lifecycle và phải được đóng.

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Future;

try (AsynchronousFileChannel channel = AsynchronousFileChannel.open(
        Path.of("data.bin"), StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    Future<Integer> read = channel.read(buffer, 0);
    int count = read.get();
    if (count > 0) {
        buffer.flip();
        consume(buffer);
    }
}
```

Ví dụ dùng `Future.get()` để minh họa; trong ứng dụng thực tế cần timeout/cancellation và ownership của buffer. Không đóng channel hoặc tái sử dụng buffer trong khi thao tác I/O bất đồng bộ vẫn có thể truy cập chúng, trừ khi API/hợp đồng cancellation bảo đảm operation đã kết thúc. Khi channel đóng, các operation chưa hoàn tất có thể thất bại theo semantics của API.

## 13. FileLock cũng có vòng đời

`FileChannel.lock()` và `tryLock()` trả `FileLock`, một resource cần release. Có thể dùng try-with-resources cho lock:

```java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        Path.of("job.lock"),
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateSharedFile();
}
```

Khi block kết thúc, `FileLock` được release trước, sau đó channel được đóng. Đóng channel cũng giải phóng các lock do channel đó giữ, nhưng khai báo `FileLock` rõ ràng giúp thể hiện scope và ownership. Không nên dựa vào việc đóng channel ở một scope xa để kết thúc lock.

File lock có semantics phụ thuộc hệ điều hành và filesystem; không phải cơ chế thay thế transaction database hoặc distributed lock. Cần hiểu shared/exclusive lock, vùng byte được khóa và cách các process khác tương tác.

## 14. FileChannel.close() và thao tác đồng thời

`FileChannel` được thiết kế để dùng an toàn bởi nhiều thread, nhưng chia sẻ một channel không có nghĩa mọi thao tác có thể chạy song song mà không phối hợp. Các thao tác dùng/chỉnh vị trí hiện tại hoặc thay đổi kích thước file có quy tắc đồng bộ riêng; nhiều thread cùng dựa vào `position()` có thể gây sai lệch logic dù channel không bị hỏng.

### Ai được quyền đóng channel?

Nên có một owner quản lý lifecycle của channel. Nếu thread A đang đọc trong khi thread B đóng channel, thao tác I/O đang chờ có thể thất bại. Với interruptible channel, đóng từ thread khác trong khi I/O đang block có thể làm thread đang thao tác nhận `AsynchronousCloseException`. Nếu thread đang block bị interrupt, channel có thể bị đóng và thao tác ném `ClosedByInterruptException`, đồng thời interrupt status được đặt.

Vì vậy:

- Không để một thread tùy ý đóng channel chỉ vì request của nó timeout nếu worker khác còn dùng channel.
- Khi cần hủy I/O, phối hợp với owner và kiểm tra semantics của API.
- Không chia sẻ một channel qua nhiều task có lifecycle độc lập nếu không có cơ chế ownership/refcount rõ ràng.
- Nếu nhiều thread cần truy cập file, cân nhắc mỗi task tự mở channel riêng, hoặc dùng một owner/service quản lý channel và đồng bộ vị trí.

### Không dùng channel sau close

Sau khi channel đóng, các thao tác I/O tiếp theo sẽ thất bại, thường bằng `ClosedChannelException`. Không giữ channel trong cache rồi tái sử dụng sau khi scope đã đóng. Nếu cần tái sử dụng, giữ channel sống ở service scope và cung cấp API có lifecycle/health rõ ràng; service owner chịu trách nhiệm shutdown.

## 15. Memory-mapped file: channel close không đồng nghĩa unmap

`FileChannel.map()` trả về `MappedByteBuffer`, ánh xạ nội dung file vào vùng nhớ. Đóng `FileChannel` không làm mapping hiện hữu tự động mất hiệu lực; mapping có lifetime riêng và tiếp tục truy cập được theo semantics của `MappedByteBuffer` cho đến khi mapping được giải phóng.

Điều này có nghĩa:

- Đóng channel giải phóng channel/file descriptor, nhưng không nhất thiết giải phóng ngay vùng nhớ mapped.
- Một mapping lớn có thể tiếp tục tiêu thụ address space và resident pages sau khi channel đóng.
- API `MappedByteBuffer` truyền thống không có phương thức `close()` công khai để unmap xác định.
- Không dựa vào GC để đạt thời điểm unmap chính xác trong ứng dụng cần kiểm soát chặt memory/file lifecycle.

Các JDK mới có API mapping tích hợp với Java Foreign Function & Memory API/`Arena`; hãy kiểm tra overload và semantics của phiên bản JDK đang dùng nếu cần lifetime xác định. Không dùng internal API như `Unsafe.invokeCleaner` làm giải pháp mặc định vì đây không phải contract công khai, ổn định.

## 16. Những lỗi quản lý file resource thường gặp

### Quên đóng stream trong nhánh exception

Code gọi `newInputStream()` rồi parse file. Nếu parser ném exception trước khi `close()`, file descriptor bị giữ. Dùng try-with-resources để mọi đường kết thúc đều đóng.

### Trả Stream<Path> mà không ghi rõ caller phải close

Service trả `Files.walk(root)` cho caller. Caller gọi `findFirst()` rồi bỏ stream. Directory traversal có thể giữ directory handle. API trả stream phải ghi rõ `AutoCloseable` ownership và caller dùng try-with-resources.

### Mở nhiều file cùng lúc theo danh sách không giới hạn

Một batch job mở stream cho hàng nghìn file rồi xử lý sau. Dù mỗi stream sẽ được đóng ở cuối, số descriptor đồng thời có thể vượt limit. Dùng giới hạn concurrency, xử lý theo batch hoặc mở file ngay trước khi đọc.

### Đóng channel quá sớm

Task A submit task B với `FileChannel` capture trong lambda rồi đóng channel ngay khi method A return. Task B bắt đầu sau đó và nhận `ClosedChannelException`. Cần chuyển ownership hoặc để task B tự mở channel.

### Double-close qua wrapper và delegate

Một method tạo `BufferedReader` từ stream do caller cung cấp rồi đóng cả reader và stream ở hai tầng. Nếu hợp đồng ownership không rõ, caller khác có thể bị mất stream. Chỉ đóng wrapper nếu wrapper nhận ownership; nếu chỉ mượn delegate, thiết kế wrapper/contract tương ứng.

### Dùng finalize/GC để đóng tài nguyên

Không dựa vào finalizer hoặc cleaner để đóng file đúng thời điểm. Việc dọn dẹp không xác định thời gian và không thay thế explicit close. Tài nguyên native/file descriptor cần được đóng tại scope owner.

## 17. Giới hạn file descriptor và biểu hiện cạn tài nguyên

Process thường có giới hạn số file descriptor. Trên Linux, `RLIMIT_NOFILE` giới hạn số FD mà một process có thể mở. Khi đạt giới hạn, thao tác mở file/socket mới có thể thất bại với `EMFILE`. Nếu toàn hệ thống đạt giới hạn file table, có thể gặp `ENFILE`.

Các dấu hiệu:

- `IOException: Too many open files`.
- Không mở được log file, socket, file upload hoặc connection mới.
- Số FD tăng theo thời gian và không giảm sau khi workload kết thúc.
- Restart process tạm thời khôi phục hoạt động, sau đó lỗi lặp lại.
- File bị giữ không thể rename/delete trên một số hệ điều hành hoặc filesystem.

Không nên chỉ tăng `ulimit -n` để xử lý. Nếu có leak, tăng limit chỉ kéo dài thời gian trước khi cạn tài nguyên và có thể làm hệ thống mở nhiều file/socket hơn khả năng downstream.

## 18. Quan sát open file và tìm file descriptor bị giữ

### Linux

Một số lệnh hữu ích:

```bash
# Giới hạn file descriptor của shell/process khởi chạy
ulimit -n

# Giới hạn process cụ thể
grep -i "open files" /proc/<PID>/limits

# Đếm descriptor hiện tại
ls -1 /proc/<PID>/fd | wc -l

# Liệt kê file/socket mà process đang giữ (nếu có lsof)
lsof -nP -p <PID>
```

`/proc/<PID>/fd` chứa symbolic link tới đối tượng mà descriptor tham chiếu. `lsof` có thể nhóm theo file, socket, pipe và loại tài nguyên. Cần chạy với quyền đủ để xem process đích.

### Theo dõi từ Java

Trên HotSpot/OpenJDK, `com.sun.management.UnixOperatingSystemMXBean` có thể cung cấp `getOpenFileDescriptorCount()` và `getMaxFileDescriptorCount()` trên nền tảng Unix hỗ trợ. Đây là API mở rộng/vendor-specific, không phải contract Java SE portable cho mọi JVM/OS.

```java
import java.lang.management.ManagementFactory;
import com.sun.management.UnixOperatingSystemMXBean;

var os = ManagementFactory.getOperatingSystemMXBean();
if (os instanceof UnixOperatingSystemMXBean unix) {
    long open = unix.getOpenFileDescriptorCount();
    long max = unix.getMaxFileDescriptorCount();
    System.out.printf("openFD=%d maxFD=%d%n", open, max);
}
```

Đoạn mã dùng `var` và pattern matching cho `instanceof`, cần JDK tương ứng; có thể viết kiểu tường minh nếu target JDK cũ hơn. Metric tổng open FD không chỉ là file; nó có thể bao gồm socket, pipe và các descriptor khác.

### Phân tích xu hướng

Ghi nhận FD count cùng số request, số file đang xử lý, số socket, executor active count và thời gian chạy. Nếu FD tăng sau mỗi batch nhưng không giảm khi batch kết thúc, kiểm tra nhánh cleanup, stream traversal và resource được giữ trong collection/field. Nếu FD tăng theo số connection đang mở, có thể là pool được cấu hình lớn hoặc connection chưa được trả.

## 19. Thiết kế API file có ownership rõ ràng

API dễ dùng nên thể hiện rõ ai đóng resource.

### API tự mở và tự đóng

Nếu method chỉ cần đọc file để trả dữ liệu, hãy giữ stream bên trong:

```java
List<String> readLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.toList();
    }
}
```

Ví dụ này materialize toàn bộ dòng vào heap, chỉ phù hợp file có kích thước phù hợp. Với file lớn, hãy xử lý theo callback hoặc batch trong scope method.

### API chuyển ownership cho caller

Nếu cần trả channel/stream, ghi rõ caller chịu trách nhiệm đóng:

```java
FileChannel openForRead(Path path) throws IOException {
    return FileChannel.open(path, StandardOpenOption.READ);
}
```

Javadoc của method nên ghi “caller owns returned channel and must close it”. Không tạo wrapper khiến ownership mơ hồ.

### API mượn stream của caller

Nếu method nhận `InputStream` chỉ để đọc, ghi rõ method không đóng stream:

```java
long countBytes(InputStream input) throws IOException {
    long total = 0;
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        total += count;
    }
    return total;
}
```

Caller mở và đóng stream:

```java
try (InputStream input = Files.newInputStream(path)) {
    long count = countBytes(input);
    report(count);
}
```

Không đóng `input` trong `countBytes()` nếu contract quy định caller vẫn sở hữu nó.

## 20. Checklist review và vận hành

Khi review file I/O, hãy kiểm tra:

1. API có trả về stream/channel/directory stream cần đóng không?
2. Ai là owner: method tạo resource, caller hay background job?
3. Có dùng try-with-resources trên mọi đường success/exception không?
4. `Files.lines`, `list`, `walk`, `find` có được đóng sau terminal operation/short-circuit không?
5. `Files.copy(InputStream, Path)` hoặc `copy(Path, OutputStream)` có giữ đúng ownership của stream caller không?
6. Wrapper có đóng delegate không; có component nào vô tình double-close hoặc close resource của caller không?
7. Async task có dùng channel/stream sau khi scope tạo đã đóng không?
8. Có close channel trong khi thread khác còn I/O hoặc buffer còn được dùng không?
9. File lock, asynchronous channel và mapped memory có lifecycle riêng cần quản lý không?
10. Số file/FD đồng thời có bị giới hạn bởi semaphore/batch/concurrency cap không?
11. Có metric open FD, active file operation và lỗi `Too many open files` không?
12. Có kiểm tra FD count trở về baseline sau tải, lỗi và shutdown không?

## 21. Những điểm cần ghi nhớ

- `Path` không mở file; các stream, channel, directory stream và stream traversal mới là resource cần đóng.
- `FileChannel`, `SeekableByteChannel`, `AsynchronousFileChannel`, `InputStream`, `OutputStream`, reader/writer và `DirectoryStream` có thể quản lý bằng try-with-resources.
- `Files.lines()`, `list()`, `walk()` và `find()` trả stream gắn với tài nguyên; caller phải đóng kể cả khi xử lý kết thúc sớm.
- `Files.readAllBytes`, `readAllLines`, `write` và các thao tác path-to-path thường tự quản lý I/O nội bộ và không trả resource mở cho caller.
- `Files.copy(InputStream, Path)` không đóng input; `Files.copy(Path, OutputStream)` không đóng output. Ownership của stream được giữ bởi caller.
- `FileChannel.close()` giải phóng channel; `FileLock` nên có scope riêng và được release rõ ràng.
- Đóng channel trong khi thread khác đang I/O có thể làm operation thất bại; owner phải điều phối close và cancellation.
- Đóng FileChannel không đồng nghĩa memory mapping đã được unmap; mapped buffer có lifecycle riêng.
- File descriptor/handle là tài nguyên hữu hạn. Theo dõi open FD, process limits và xu hướng sau mỗi workload.
- Không dựa vào GC/finalizer để đóng file; đóng tại owner và scope rõ ràng.

Đóng `FileChannel` và tài nguyên mở qua `Files` đúng cách giúp giải phóng file descriptor đúng thời điểm, tránh rò rỉ handle và ngăn task bất đồng bộ sử dụng tài nguyên đã đóng. Hãy thiết kế ownership rõ, dùng try-with-resources cho mọi resource có scope và theo dõi open FD cùng concurrency của file I/O.
