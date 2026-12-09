# Quản lý tài nguyên bằng try-with-resources

## 1. Vì sao phải quản lý vòng đời tài nguyên?

Khi đọc hoặc ghi dữ liệu bằng tệp trong Java, ứng dụng thường mở các tài nguyên như InputStream, OutputStream, Reader, Writer, FileChannel hoặc luồng duyệt thư mục. Những tài nguyên này có thể giữ file descriptor, handle của hệ điều hành, bộ đệm, khóa tệp hoặc kết nối đến một nguồn dữ liệu bên ngoài.

Nếu tài nguyên không được đóng đúng lúc, ứng dụng có thể gặp các vấn đề:

- Số file descriptor tăng dần và cuối cùng không thể mở thêm tệp.
- Bộ đệm ghi chưa được đẩy hết, khiến dữ liệu chưa hoàn chỉnh.
- Khóa tệp hoặc tài nguyên hệ điều hành bị giữ lâu hơn cần thiết.
- Tệp bị tiến trình khác giữ hoặc không thể thay thế trên một số nền tảng.
- Ứng dụng khó xác định lỗi xảy ra trong thao tác chính hay trong lúc giải phóng tài nguyên.

Trong Java, **try-with-resources** là cú pháp quản lý vòng đời tài nguyên tự động. Tài nguyên được đóng khi khối try kết thúc, kể cả khi thân khối ném ngoại lệ hoặc có lệnh return. Cơ chế này giảm nguy cơ quên gọi close() và giúp xử lý ngoại lệ trong lúc đóng nhất quán hơn.

Với module lưu trữ dữ liệu bền vững bằng tệp, try-with-resources cần được dùng cùng Path, Files, định dạng bản ghi, bảng mã và các cơ chế đồng bộ phù hợp. Việc đóng stream là một phần của vòng đời I/O; nó không tự thay thế kiểm tra toàn vẹn, atomic move hoặc đồng bộ dữ liệu xuống thiết bị lưu trữ.

## 2. Tài nguyên nào dùng được với try-with-resources?

Một đối tượng có thể được khai báo trong try-with-resources nếu nó triển khai interface AutoCloseable. Interface này có phương thức close(), được gọi tự động khi rời khỏi khối try.

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

Các tài nguyên I/O thường dùng triển khai AutoCloseable:

| Loại tài nguyên | Ví dụ | Mục đích |
| --- | --- | --- |
| Byte stream | InputStream, OutputStream | Đọc/ghi byte |
| Buffered byte stream | BufferedInputStream, BufferedOutputStream | Đọc/ghi theo bộ đệm |
| Character stream | Reader, Writer | Đọc/ghi ký tự |
| Buffered text | BufferedReader, BufferedWriter | Đọc/ghi văn bản hiệu quả |
| Kênh tệp | FileChannel | I/O theo kênh, buffer và force |
| Luồng duyệt tệp | Stream<Path> từ Files.list/walk | Duyệt cây thư mục |
| Bộ đọc token | Scanner | Phân tích dữ liệu đầu vào |

Closeable là interface con của AutoCloseable, thường dùng cho tài nguyên I/O. Phương thức close() của Closeable khai báo IOException và quy ước đóng lặp lại không gây tác động thêm. Với một lớp chỉ triển khai AutoCloseable, không nên mặc định rằng gọi close() nhiều lần là an toàn; hành vi đó phụ thuộc hợp đồng của lớp.

Tài nguyên cần được đóng thường là tài nguyên có vòng đời hữu hạn và do đoạn mã hiện tại sở hữu. Một đối tượng được truyền từ bên ngoài có thể thuộc quyền quản lý của caller; khi đó không nên tự ý đóng nó nếu hợp đồng API không giao quyền sở hữu cho phương thức đang dùng.

## 3. Cú pháp cơ bản

Cú pháp try-with-resources khai báo tài nguyên trong cặp ngoặc sau từ khóa try:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
~~~

Khi luồng điều khiển rời khỏi khối try, reader.close() được gọi tự động. Điều này diễn ra cả khi:

- Thân khối kết thúc bình thường.
- Một lệnh return được thực hiện.
- Thân khối ném IOException hoặc ngoại lệ khác.
- Một lệnh break hoặc continue chuyển luồng điều khiển ra khỏi phạm vi try.

Có thể đặt catch và finally sau try-with-resources:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    process(reader);
} catch (IOException e) {
    // Xử lý lỗi mở, đọc hoặc đóng tài nguyên.
} finally {
    // Thực hiện công việc dọn dẹp không thuộc quyền sở hữu của reader.
}
~~~

Các tài nguyên được đóng trước khi chương trình chạy vào catch hoặc finally tương ứng. Vì vậy, trong catch, ứng dụng có thể xử lý lỗi phát sinh khi mở, đọc hoặc đóng tài nguyên.

### Khai báo tài nguyên trong try và phạm vi biến

Biến tài nguyên được khai báo trong phần đầu try chỉ có phạm vi sử dụng trong thân try. Đây thường là lựa chọn rõ ràng nhất vì vòng đời của tài nguyên nằm ngay cạnh nơi sử dụng.

Từ Java 9, có thể dùng biến đã được khai báo bên ngoài nếu biến đó là final hoặc effectively final:

~~~java
BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8);

try (reader) {
    process(reader);
}
~~~

Với Java 7 và Java 8, cần khai báo tài nguyên ngay trong phần đầu try-with-resources. Khi viết thư viện hoặc dự án hỗ trợ nhiều phiên bản Java, hãy kiểm tra source compatibility của dự án trước khi dùng cú pháp Java 9.

## 4. Thứ tự mở và đóng nhiều tài nguyên

Có thể khai báo nhiều tài nguyên trong một câu lệnh try, ngăn cách bằng dấu chấm phẩy:

~~~java
try (
        InputStream input = Files.newInputStream(source);
        OutputStream output = Files.newOutputStream(target)
) {
    input.transferTo(output);
}
~~~

Java khởi tạo tài nguyên theo thứ tự từ trái sang phải:

1. Mở input.
2. Mở output.
3. Chạy thân khối try.

Khi kết thúc, tài nguyên được đóng theo thứ tự ngược lại:

1. Đóng output.
2. Đóng input.

Thứ tự ngược giúp xử lý đúng quan hệ phụ thuộc. Trong ví dụ, output được đóng trước để hoàn tất việc ghi trước khi input được giải phóng.

Nếu khởi tạo một tài nguyên phía sau thất bại, những tài nguyên đã khởi tạo thành công trước đó vẫn được đóng. Ví dụ, nếu mở input thành công nhưng mở output thất bại, Java vẫn đóng input trước khi truyền lỗi ra ngoài.

Đây là một lợi ích quan trọng khi một thao tác cần mở nhiều tài nguyên. Nếu tự quản lý bằng finally, lập trình viên phải tự theo dõi những tài nguyên nào đã mở thành công và đóng chúng theo đúng thứ tự.

## 5. Cách try-with-resources xử lý ngoại lệ khi close()

Một tài nguyên có thể ném ngoại lệ trong lúc sử dụng và cũng có thể ném ngoại lệ trong lúc đóng. Try-with-resources xác định rõ ngoại lệ nào là ngoại lệ chính và ngoại lệ nào được lưu bổ sung.

### 5.1. Thân try ném lỗi, close() cũng ném lỗi

Nếu thân try ném một ngoại lệ, Java giữ ngoại lệ đó làm lỗi chính. Ngoại lệ phát sinh trong close() được gắn vào lỗi chính dưới dạng **suppressed exception**.

~~~java
try (Resource resource = new Resource()) {
    throw new IOException("Lỗi trong lúc xử lý");
}
~~~

Nếu resource.close() cũng ném IOException, ngoại lệ “Lỗi trong lúc xử lý” vẫn là ngoại lệ được ném ra ngoài. Lỗi khi đóng được lưu trong danh sách suppressed.

Có thể xem các ngoại lệ suppressed như sau:

~~~java
try {
    runOperation();
} catch (Exception e) {
    System.err.println("Lỗi chính: " + e.getMessage());

    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("Lỗi khi đóng: " + suppressed.getMessage());
    }
}
~~~

Không nên bỏ qua suppressed exception trong các tình huống vận hành quan trọng. Chúng có thể chỉ ra rằng dữ liệu chưa được flush, file handle chưa được giải phóng hoặc quá trình dọn dẹp gặp lỗi.

### 5.2. Thân try thành công nhưng close() thất bại

Nếu thân try kết thúc bình thường nhưng close() ném ngoại lệ, ngoại lệ từ close() được truyền ra ngoài như lỗi chính.

Điều này có nghĩa thao tác xử lý dữ liệu có thể đã hoàn tất về mặt logic nhưng việc đóng tài nguyên vẫn thất bại. Với writer có bộ đệm, close() có thể phát hiện lỗi ghi cuối cùng khi đẩy bộ đệm xuống lớp I/O bên dưới. Vì vậy, không nên coi việc không có lỗi trong thân try là bằng chứng duy nhất rằng thao tác ghi đã thành công.

### 5.3. Nhiều close() cùng ném lỗi

Khi nhiều tài nguyên được khai báo, Java vẫn cố đóng các tài nguyên còn lại theo thứ tự ngược, ngay cả khi một lần close() đã ném lỗi. Ngoại lệ đầu tiên trong quá trình đóng sẽ được truyền ra nếu thân try không có lỗi; các ngoại lệ đóng tiếp theo được gắn suppressed. Nếu thân try đã có lỗi, các ngoại lệ đóng đều được gắn suppressed vào lỗi chính.

Nhờ đó, một lỗi đóng không ngăn Java thử đóng các tài nguyên còn lại.

## 6. Vì sao finally thủ công dễ sai?

Trước try-with-resources, mã thường mở tài nguyên trong try rồi đóng trong finally:

~~~java
BufferedReader reader = null;

try {
    reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
    process(reader);
} finally {
    if (reader != null) {
        reader.close();
    }
}
~~~

Cách này có một số vấn đề:

- Phải khởi tạo biến bằng null và kiểm tra null.
- Nếu có nhiều tài nguyên, cần nhiều nhánh đóng và phải chú ý thứ tự.
- Ngoại lệ từ close() có thể che mất ngoại lệ đã xảy ra trong thân try nếu xử lý không đúng.
- Khi thêm tài nguyên mới, mã finally dễ bị thiếu một nhánh đóng.
- Đường đi return hoặc throw làm việc kiểm tra luồng điều khiển phức tạp hơn.

Try-with-resources thể hiện trực tiếp tài nguyên nào thuộc phạm vi của thao tác và giao việc đóng cho ngôn ngữ. Vẫn có thể dùng finally cho công việc dọn dẹp khác, nhưng không cần tự viết finally chỉ để gọi close() cho tài nguyên AutoCloseable.

## 7. Đọc văn bản bằng BufferedReader

Khi đọc văn bản từ tệp, hãy dùng Reader và chỉ định charset rõ ràng. Không nên dựa vào charset mặc định của môi trường vì cùng một tệp có thể được đọc khác nhau trên các máy có cấu hình khác nhau.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void readText(Path path) throws IOException {
    try (BufferedReader reader =
                 Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processLine(line);
        }
    }
}
~~~

Files.newBufferedReader tạo reader có bộ đệm và đóng reader trong try-with-resources sẽ giải phóng tài nguyên bên dưới.

Không cần khai báo thêm một FileInputStream riêng nếu BufferedReader đã sở hữu chuỗi reader/stream được tạo nội bộ. Đóng wrapper ngoài cùng sẽ đóng các lớp bên dưới theo chuỗi bọc.

Nếu cần đọc cả tệp thành một chuỗi, có thể dùng Files.readString (Java 11 trở lên) cho dữ liệu có kích thước phù hợp. API này quản lý tài nguyên nội bộ và không yêu cầu caller tự đóng stream. Với tệp lớn hoặc dữ liệu cần xử lý từng dòng, BufferedReader thường phù hợp hơn vì không phải nạp toàn bộ nội dung vào heap.

## 8. Ghi văn bản bằng BufferedWriter

BufferedWriter gom nhiều thao tác ghi nhỏ vào bộ đệm, giúp giảm số lần gọi I/O. Khi kết thúc try-with-resources, close() được gọi và writer sẽ hoàn tất việc ghi bộ đệm theo hợp đồng của lớp.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeText(Path path, Iterable<String> lines)
        throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {

        for (String line : lines) {
            writer.write(line);
            writer.newLine();
        }
    }
}
~~~

Ví dụ trên tạo tệp nếu chưa có và ghi đè nội dung cũ. Nếu cần nối thêm dữ liệu, hãy dùng CREATE, APPEND và WRITE theo chính sách của ứng dụng:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    writer.write("Một dòng mới");
    writer.newLine();
}
~~~

APPEND không tự biến một chuỗi gồm nhiều lần write thành một giao dịch nguyên tử. Nếu nhiều tiến trình cùng ghi, cần giao thức khóa hoặc một writer được điều phối để tránh trộn dữ liệu.

## 9. Sao chép byte stream với hai tài nguyên

Với dữ liệu nhị phân như ảnh, tệp nén hoặc nội dung không có quy tắc văn bản, hãy dùng InputStream và OutputStream. Không chuyển dữ liệu nhị phân qua Reader/Writer vì quá trình giải mã/mã hóa có thể thay đổi byte.

Với API Files.newOutputStream, các tùy chọn mở tệp là OpenOption. Để tạo tệp mới hoặc thay thế nội dung hiện có, dùng CREATE, TRUNCATE_EXISTING và WRITE:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void copyBytes(Path source, Path target) throws IOException {
    try (
            InputStream input = Files.newInputStream(source);
            OutputStream output = Files.newOutputStream(
                    target,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE)
    ) {
        input.transferTo(output);
    }
}
~~~

transferTo có từ Java 9. Với phiên bản cũ hơn, có thể đọc và ghi qua một mảng byte:

~~~java
byte[] buffer = new byte[8192];
int count;

while ((count = input.read(buffer)) != -1) {
    output.write(buffer, 0, count);
}
~~~

Không cần gọi output.flush() trước khi rời try nếu close() được thực hiện đúng. Có thể gọi flush() sớm nếu cần đẩy dữ liệu qua lớp đệm trước khi tiếp tục một bước khác, nhưng flush() không đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị.

## 10. Stream trả về từ Files.list, Files.walk và Files.lines

Một số API của Files trả về java.util.stream.Stream thay vì một Reader hoặc InputStream. Các stream này có thể giữ tài nguyên hệ thống tệp mở và triển khai AutoCloseable, vì vậy cần được quản lý bằng try-with-resources.

### 10.1. Duyệt nội dung một thư mục

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static void listFiles(Path directory) throws IOException {
    try (Stream<Path> entries = Files.list(directory)) {
        entries.forEach(System.out::println);
    }
}
~~~

Files.list chỉ liệt kê các mục trực tiếp trong thư mục, không đi sâu vào thư mục con. Stream cần được đóng sau khi xử lý.

### 10.2. Duyệt cây thư mục

~~~java
static void walkFiles(Path root) throws IOException {
    try (Stream<Path> paths = Files.walk(root)) {
        paths.filter(Files::isRegularFile)
             .forEach(System.out::println);
    }
}
~~~

Files.walk trả về stream duyệt cây thư mục và giữ tài nguyên cần thiết trong quá trình duyệt. Việc gọi một terminal operation như forEach không tự bảo đảm stream đã được đóng; hãy đóng stream bằng try-with-resources.

### 10.3. Đọc từng dòng với Files.lines

~~~java
import java.nio.charset.StandardCharsets;

static long countLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.count();
    }
}
~~~

Files.lines đọc theo kiểu lazy và có thể giữ tệp mở trong suốt thời gian stream còn được sử dụng. Try-with-resources bảo đảm tệp được đóng kể cả khi pipeline ném lỗi.

Không nên trả một stream gắn với tệp ra ngoài phạm vi try nếu tài nguyên đã bị đóng trước khi caller sử dụng. Nếu API cần trả stream cho caller, phải chuyển quyền sở hữu vòng đời cho caller và ghi rõ caller có trách nhiệm đóng stream.

## 11. Quản lý FileChannel và khóa tệp

FileChannel cũng là tài nguyên cần đóng. Khi sử dụng channel để đọc/ghi hoặc đồng bộ dữ liệu, có thể khai báo trực tiếp trong try-with-resources:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path path, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

Vòng lặp cần thiết vì một lần FileChannel.write có thể ghi ít byte hơn số byte còn lại trong buffer. force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo khả năng của nền tảng; nó không thay thế việc đóng channel và cũng không bảo đảm metadata thư mục sau một lần đổi tên đã được đồng bộ.

Nếu dùng FileLock, có thể quản lý channel và lock trong cùng một try-with-resources:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateUnderLock(Path lockPath) throws IOException {
    try (
            FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
            FileLock lock = channel.lock()
    ) {
        performReadModifyWrite();
    }
}
~~~

Tài nguyên được khai báo sau sẽ đóng trước: FileLock được giải phóng trước khi FileChannel đóng. Điều này làm rõ vòng đời phụ thuộc giữa khóa và channel.

Khóa tệp chỉ phối hợp các tiến trình cùng tuân thủ giao thức khóa. Với nhiều luồng trong một JVM, vẫn cần cơ chế đồng bộ trong bộ nhớ. Try-with-resources giúp giải phóng lock đúng lúc, nhưng không tự bảo đảm mọi cập nhật đều tuân theo cùng một giao thức.

## 12. Xây dựng lớp tài nguyên của riêng ứng dụng

Ứng dụng có thể có tài nguyên riêng cần giải phóng, ví dụ một phiên xử lý, một bộ đọc bản ghi hoặc một đối tượng giữ nhiều handle. Hãy triển khai AutoCloseable để đối tượng có thể được dùng với try-with-resources.

~~~java
import java.io.IOException;

final class ImportSession implements AutoCloseable {
    private boolean closed;

    void importRecord(String record) throws IOException {
        if (closed) {
            throw new IOException("Phiên import đã đóng");
        }
        // Xử lý một bản ghi.
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }

        // Hoàn tất hoặc giải phóng tài nguyên do phiên sở hữu.
        closed = true;
    }
}
~~~

Cách sử dụng:

~~~java
try (ImportSession session = new ImportSession()) {
    session.importRecord("record-001");
    session.importRecord("record-002");
}
~~~

Một lớp tài nguyên tốt cần xác định rõ:

- Tài nguyên nào thuộc quyền sở hữu của đối tượng.
- close() giải phóng những gì và có thể ném ngoại lệ nào.
- Sau khi đóng, các phương thức khác có được phép gọi không.
- close() có an toàn khi được gọi nhiều lần hay không.
- Nếu đóng nhiều thành phần bên trong, lỗi đóng được tổng hợp và truyền ra sao.

Nếu một đối tượng chỉ mượn tài nguyên từ caller, không nên đóng tài nguyên đó trừ khi hợp đồng API quy định quyền sở hữu đã được chuyển giao. Quyền sở hữu cần được mô tả rõ để tránh đóng nhầm stream mà thành phần khác vẫn đang sử dụng.

## 13. Không đóng tài nguyên mà phương thức không sở hữu

Một lỗi phổ biến là bọc một stream do caller truyền vào rồi đóng cả stream gốc:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

static void printFirstLine(InputStream input) throws IOException {
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8))) {
        System.out.println(reader.readLine());
    }
}
~~~

Trong ví dụ này, đóng BufferedReader cũng đóng InputStream bên dưới. Nếu caller sở hữu input và còn cần dùng nó sau khi phương thức kết thúc, cách viết trên vi phạm quyền sở hữu.

Có hai cách thiết kế:

- Ghi rõ phương thức nhận quyền sở hữu stream và sẽ đóng nó.
- Nếu chỉ mượn stream, không đóng wrapper sở hữu stream đó; caller quản lý vòng đời bên ngoài.

Ví dụ phương thức chỉ mượn stream:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

static void printFirstLine(InputStream input) throws IOException {
    BufferedReader reader = new BufferedReader(
            new InputStreamReader(input, StandardCharsets.UTF_8));
    System.out.println(reader.readLine());
    // Không đóng reader vì việc đó cũng đóng input thuộc caller.
}
~~~

Trong trường hợp này, caller cần bảo đảm input được đóng:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    printFirstLine(input);
}
~~~

Cũng cần thận trọng với System.in, System.out và System.err. Đây thường là các stream dùng chung trong suốt vòng đời tiến trình. Đóng wrapper quanh System.in có thể đóng luôn đầu vào chuẩn và làm các thành phần khác không thể đọc tiếp. Chỉ đóng chúng khi ứng dụng thực sự sở hữu và có chủ đích kết thúc việc sử dụng.

## 14. flush(), close() và force() khác nhau thế nào?

Ba thao tác thường bị nhầm lẫn:

| Thao tác | Ý nghĩa | Bảo đảm chính |
| --- | --- | --- |
| flush() | Đẩy dữ liệu đang nằm trong bộ đệm của lớp hiện tại xuống lớp bên dưới | Giảm dữ liệu còn nằm trong buffer của lớp đó |
| close() | Kết thúc sử dụng tài nguyên và giải phóng handle; nhiều writer/stream còn flush trước khi đóng | Hoàn tất vòng đời tài nguyên theo hợp đồng của lớp |
| FileChannel.force(...) | Yêu cầu đồng bộ cập nhật nội dung và có thể cả metadata của tệp xuống thiết bị lưu trữ | Tăng bảo đảm độ bền theo khả năng nền tảng |

Gọi flush() không đồng nghĩa dữ liệu đã nằm bền vững trên thiết bị. Gọi close() cũng không phải một cam kết chung thay cho force(). Nếu ứng dụng cần bảo đảm dữ liệu sau sự cố nguồn điện, phải thiết kế điểm đồng bộ phù hợp, kiểm tra kết quả và xem xét đặc tính của hệ điều hành, hệ thống tệp và thiết bị.

Đối với BufferedWriter, close() thường đẩy bộ đệm ký tự xuống writer bên dưới rồi đóng writer đó. Nếu bước flush trong quá trình close thất bại, close() có thể ném IOException. Vì vậy, try-with-resources cho phép lỗi đóng được quan sát và xử lý.

## 15. Những lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Quên đóng stream | Rò rỉ file descriptor hoặc handle | Dùng try-with-resources |
| Đóng wrapper và stream gốc riêng rẽ | Đóng cùng tài nguyên nhiều lần hoặc làm phức tạp quyền sở hữu | Chỉ quản lý tài nguyên ở lớp sở hữu phù hợp |
| Đóng System.in trong một hàm tiện ích | Thành phần khác không thể đọc đầu vào chuẩn | Không đóng stream được mượn từ caller |
| Bắt và bỏ qua IOException từ close() | Che giấu lỗi ghi hoặc lỗi giải phóng | Ghi log và xử lý lỗi chính cùng suppressed exception |
| Nghĩ rằng flush() tương đương force() | Đánh giá quá cao độ bền dữ liệu | Dùng FileChannel.force khi hợp đồng cần đồng bộ |
| Không đóng Files.lines hoặc Files.walk | Tệp/thư mục vẫn bị giữ mở | Đặt Stream trong try-with-resources |
| Trả resource ra ngoài nhưng đóng trước khi trả | Caller nhận đối tượng đã hết hiệu lực | Chuyển quyền sở hữu hoặc trả một abstraction khác |
| Khai báo cùng một đối tượng tài nguyên hai lần | Có thể gọi close() hai lần | Mỗi tài nguyên chỉ có một chủ sở hữu và một vị trí quản lý vòng đời |
| Mở nhiều tài nguyên nhưng không xét thứ tự | Tài nguyên phụ thuộc bị đóng sai thứ tự | Khai báo theo thứ tự mở và để Java đóng ngược lại |

## 16. Kiểm thử hành vi đóng tài nguyên

Không chỉ kiểm thử dữ liệu đầu ra; cũng cần xác minh tài nguyên được đóng trong cả đường đi thành công và thất bại.

Một tài nguyên giả có thể ghi nhận việc close() được gọi:

~~~java
final class TestResource implements AutoCloseable {
    private boolean closed;

    boolean isClosed() {
        return closed;
    }

    @Override
    public void close() {
        closed = true;
    }
}
~~~

Kiểm thử đường đi bình thường:

~~~java
TestResource resource = new TestResource();

try (resource) {
    // Thực hiện công việc.
}

if (!resource.isClosed()) {
    throw new AssertionError("Tài nguyên chưa được đóng");
}
~~~

Để kiểm tra ngoại lệ suppressed, có thể tạo một tài nguyên mà close() ném lỗi, sau đó chủ động ném lỗi trong thân try. Xác minh ngoại lệ thân try là lỗi chính và lỗi đóng xuất hiện trong getSuppressed().

Ngoài kiểm thử đơn vị, nên kiểm tra trên hệ thống tệp thực tế các tình huống:

- Đọc/ghi thành công và đóng bình thường.
- Lỗi khi mở tài nguyên thứ hai trong một nhóm nhiều tài nguyên.
- Lỗi trong lúc đọc hoặc ghi.
- Lỗi khi flush/close.
- Nhiều tài nguyên cùng ném lỗi khi đóng.
- Luồng Files.lines hoặc Files.walk được đóng sau khi pipeline kết thúc.
- Khóa tệp được giải phóng khi thân try ném ngoại lệ.

Với các lỗi I/O phụ thuộc hệ điều hành, có thể khó tái tạo bằng unit test thông thường. Khi cần, dùng một lớp tài nguyên giả để kiểm tra logic đóng và một bài kiểm thử tích hợp trên môi trường mục tiêu để xác minh hành vi của provider.

## 17. Quy trình áp dụng trong một repository lưu trữ tệp

Khi viết một phương thức repository đọc hoặc ghi dữ liệu, có thể áp dụng trình tự:

1. Xác định tài nguyên nào được phương thức tạo và sở hữu.
2. Chọn đúng abstraction: byte stream cho dữ liệu nhị phân, Reader/Writer cho văn bản, FileChannel cho thao tác kênh hoặc force.
3. Chọn charset tường minh khi đọc/ghi văn bản.
4. Mở tài nguyên trong try-with-resources, khai báo theo thứ tự phụ thuộc.
5. Thực hiện đọc/ghi và kiểm tra cấu trúc dữ liệu.
6. Gọi flush hoặc force tại điểm cần thiết theo hợp đồng lưu trữ.
7. Để try-with-resources đóng tài nguyên và xử lý ngoại lệ đóng.
8. Chỉ công bố snapshot hoặc thay thế tệp sau khi nội dung đã hoàn chỉnh và được xác minh.
9. Ghi nhận ngoại lệ chính cùng các suppressed exception để hỗ trợ chẩn đoán.

Try-with-resources quản lý vòng đời tài nguyên. Nó không tự tạo giao dịch, không tự khóa tiến trình khác, không bảo đảm nội dung hợp lệ và không thay thế quy trình backup/phục hồi. Khi kết hợp đúng với ghi nguyên tử, khóa, checksum và đồng bộ dữ liệu, nó giúp lớp I/O có vòng đời rõ ràng và ít lỗi tài nguyên hơn.

## 18. Checklist trước khi hoàn tất một thao tác I/O

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Tài nguyên có triển khai AutoCloseable không? | Có thể dùng try-with-resources |
| Phương thức có sở hữu tài nguyên không? | Quyền đóng được xác định rõ |
| Có nhiều tài nguyên phụ thuộc nhau không? | Khai báo theo thứ tự mở, đóng ngược |
| Có chỉ định charset không? | Văn bản dùng charset tường minh như UTF-8 |
| Có xử lý lỗi khi close() không? | Không làm mất ngoại lệ chính và suppressed |
| Có cần flush hoặc force không? | Chọn theo yêu cầu buffer và độ bền |
| Stream trả về từ Files có được đóng không? | Files.list, walk, lines nằm trong try-with-resources |
| Có đóng nhầm tài nguyên dùng chung không? | Không tự đóng stream do caller sở hữu |
| Có kiểm thử đường đi lỗi không? | Tài nguyên vẫn được đóng khi thân try thất bại |
| Có kiểm tra kết quả ghi trước khi công bố không? | Dữ liệu được xác minh trước khi thay thế snapshot |

Quản lý tài nguyên bằng try-with-resources giúp mỗi thao tác I/O có một phạm vi sử dụng và điểm kết thúc rõ ràng. Khi kết hợp với charset tường minh, xử lý ngoại lệ đúng và quy trình lưu trữ bền vững, ứng dụng Java có thể hạn chế rò rỉ tài nguyên và xử lý lỗi đọc/ghi đáng tin cậy hơn.
