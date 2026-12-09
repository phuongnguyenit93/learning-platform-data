# Đọc ghi theo luồng thay vì nạp toàn bộ tệp vào bộ nhớ

Khi làm việc với tệp nhỏ, gọi **Files.readAllBytes**, **Files.readString** hoặc đọc toàn bộ nội dung vào một danh sách có thể rất tiện. Nhưng với tệp dữ liệu lớn, cách làm này khiến bộ nhớ cần dùng tăng theo kích thước tệp. Một tệp vài gigabyte không thể được nạp an toàn vào heap của một ứng dụng Java có giới hạn bộ nhớ nhỏ hơn nhiều.

Đọc ghi theo luồng (streaming) xử lý dữ liệu từng phần: chương trình đọc một khối byte hoặc một phần văn bản, xử lý phần đó, rồi tiếp tục phần kế tiếp. Khi ghi, chương trình tạo nội dung từng phần và chuyển ngay xuống tệp. Cách này giúp giới hạn bộ nhớ sử dụng, xử lý được tệp lớn và bắt đầu làm việc trước khi toàn bộ dữ liệu đã được đọc.

Trong Java, luồng byte dùng **InputStream** và **OutputStream**; luồng ký tự dùng **Reader** và **Writer**. Các API trong **Files** giúp mở những luồng này trực tiếp từ **Path**. Lựa chọn đúng loại luồng, bộ đệm và bảng mã là nền tảng để xây dựng chức năng nhập, xuất, sao lưu và xử lý dữ liệu bền vững.

## 1. Vì sao không nên luôn đọc toàn bộ tệp?

Giả sử ứng dụng cần sao chép một tệp backup có kích thước 3 GB. Nếu dùng:

~~~java
byte[] content = Files.readAllBytes(source);
Files.write(target, content);
~~~

Ứng dụng phải giữ một mảng byte có kích thước gần bằng tệp nguồn trong heap, đồng thời có thể còn giữ các đối tượng hoặc bản sao dữ liệu khác. Điều đó có thể gây OutOfMemoryError, làm tăng thời gian garbage collection và khiến nhiều yêu cầu đồng thời cạnh tranh bộ nhớ.

Đọc theo luồng thay đổi cách sử dụng bộ nhớ. Chương trình chỉ giữ một buffer có kích thước cố định, ví dụ 64 KiB, rồi tái sử dụng buffer đó cho đến khi hết dữ liệu:

~~~text
Tệp nguồn lớn
     |
     v
+------------------+
| InputStream      |
+------------------+
     |
     v
+------------------+       Xử lý từng khối
| Buffer 64 KiB    | ------------------------+
+------------------+                         |
     |                                        |
     +----------------------------------------+
     |
     v
+------------------+
| OutputStream     |
+------------------+
     |
     v
Tệp đích
~~~

Với buffer cố định, bộ nhớ cho thao tác sao chép không tăng theo tổng kích thước tệp. Tuy nhiên, nếu mỗi bản ghi được chuyển thành một đối tượng lớn hoặc chương trình giữ tất cả kết quả trong danh sách, bộ nhớ vẫn có thể tăng theo dữ liệu. Streaming chỉ giúp giới hạn bộ nhớ khi toàn bộ pipeline cũng xử lý và giải phóng dữ liệu theo từng phần.

## 2. Chọn luồng byte hay luồng ký tự

Trước khi mở tệp, hãy xác định dữ liệu cần xử lý là byte hay văn bản.

| Loại dữ liệu | API chính | Ví dụ |
|---|---|---|
| Byte nhị phân | InputStream, OutputStream | ảnh, PDF, ZIP, tệp backup, dữ liệu đã mã hóa |
| Văn bản | Reader, Writer | TXT, CSV, JSON, XML, log |
| Văn bản có buffer | BufferedReader, BufferedWriter | đọc từng dòng, ghi từng dòng |
| Byte có buffer | BufferedInputStream, BufferedOutputStream | đọc/ghi tuần tự nhiều khối nhỏ |

Luồng byte không diễn giải nội dung theo bảng mã. Nó giữ nguyên byte đầu vào và phù hợp với dữ liệu nhị phân hoặc khi ứng dụng cần tự kiểm soát encoding. Luồng ký tự chuyển byte thành ký tự khi đọc và chuyển ký tự thành byte khi ghi; vì vậy phải chọn Charset phù hợp.

Không nên dùng Reader để sao chép một tệp ZIP hoặc ảnh. Việc giải mã byte nhị phân thành ký tự có thể làm thay đổi dữ liệu hoặc gây lỗi giải mã. Ngược lại, khi xử lý CSV hoặc JSON, dùng Reader/Writer với charset rõ ràng giúp tránh tự chuyển đổi byte thành ký tự không nhất quán.

## 3. Mở luồng byte bằng Files

**Files.newInputStream** mở một InputStream để đọc byte từ tệp. **Files.newOutputStream** mở một OutputStream để ghi byte vào tệp.

Ví dụ đọc một tệp theo từng khối byte:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectBytes(Path file) throws IOException {
    byte[] buffer = new byte[64 * 1024];
    long totalBytes = 0;

    try (InputStream input = Files.newInputStream(file)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            totalBytes += count;

            // Xử lý đúng buffer[0..count), không giả định buffer luôn đầy.
            processChunk(buffer, count);
        }
    }

    System.out.println("Đã đọc " + totalBytes + " byte");
}

static void processChunk(byte[] buffer, int length) {
    // Xử lý tối đa length byte trong buffer.
}
~~~

Giá trị trả về từ read(buffer) là số byte thực sự đọc được. Nó có thể nhỏ hơn kích thước buffer; chỉ giá trị -1 báo hết luồng. Vì vậy, chỉ xử lý vùng từ chỉ số 0 đến count - 1. Không được xử lý toàn bộ mảng nếu phần còn lại vẫn chứa byte từ lần đọc trước.

Đọc theo khối cũng hữu ích khi cần tính checksum, giải mã theo từng khung hoặc gửi dữ liệu đến một dịch vụ khác. Nếu bộ xử lý cần giữ một bản ghi trải qua nhiều khối, nó phải duy trì trạng thái giữa các lần đọc và nhận biết ranh giới bản ghi.

## 4. Sao chép tệp lớn bằng InputStream và OutputStream

Một thao tác sao chép thủ công có thể dùng cùng một buffer để chuyển byte từ nguồn sang đích:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long copyLargeFile(Path source, Path target)
        throws IOException {
    byte[] buffer = new byte[64 * 1024];
    long total = 0;

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(
                 target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE)) {

        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
            total += count;
        }
    }

    return total;
}
~~~

try-with-resources đóng cả luồng đầu vào và đầu ra ngay cả khi có ngoại lệ. Khi đóng OutputStream, các byte còn nằm trong buffer nội bộ của luồng được đẩy ra theo hợp đồng của luồng. Nếu cần bảo đảm độ bền sau sự cố mất điện, đóng luồng đơn thuần chưa thay thế được việc đồng bộ dữ liệu xuống thiết bị lưu trữ; khi đó cần thiết kế phù hợp với FileChannel.force và quy trình công bố tệp.

Đoạn mã trên ghi đè tệp đích. Nếu cần giữ nội dung cũ và ghi nối tiếp, hãy chọn APPEND cùng CREATE:

~~~java
try (OutputStream output = Files.newOutputStream(
        target,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    output.write(nextChunk);
}
~~~

Không dùng APPEND khi ý định là thay thế toàn bộ tệp. Ngược lại, không dùng TRUNCATE_EXISTING cho một journal cần giữ lại lịch sử. Các tùy chọn mở tệp quyết định rõ hành vi khi tệp đã tồn tại.

Với nhu cầu sao chép thông thường, **Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING)** thường ngắn gọn hơn và cho phép provider tối ưu thao tác. Dùng luồng thủ công khi cần xử lý từng khối, tính checksum, giới hạn tốc độ, báo tiến độ hoặc biến đổi dữ liệu trong lúc sao chép.

## 5. Dùng buffer để giảm số lần truy cập hệ thống

Đọc hoặc ghi từng byte bằng một lời gọi riêng có thể tạo nhiều lần gọi phương thức và tăng chi phí I/O. BufferedInputStream và BufferedOutputStream gom nhiều thao tác nhỏ vào một buffer:

~~~java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void copyWithBufferedStreams(Path source, Path target)
        throws IOException {
    try (BufferedInputStream input = new BufferedInputStream(
                 Files.newInputStream(source));
         BufferedOutputStream output = new BufferedOutputStream(
                 Files.newOutputStream(target))) {
        byte[] buffer = new byte[32 * 1024];
        int count;
        while ((count = input.read(buffer)) != -1) {
            output.write(buffer, 0, count);
        }
    }
}
~~~

Khi đã dùng buffer lớn và đọc/ghi theo mảng như ví dụ trên, việc bọc thêm buffered stream có thể không tạo khác biệt lớn. Buffering đặc biệt hữu ích khi mã ứng dụng đọc từng byte hoặc ghi nhiều đoạn nhỏ. Chọn kích thước buffer dựa trên phép đo và đặc điểm workload; buffer quá lớn có thể làm tăng bộ nhớ khi có nhiều luồng đồng thời.

Ví dụ, nếu có 100 tác vụ cùng chạy và mỗi tác vụ cấp phát buffer 1 MiB, riêng các buffer đó đã chiếm khoảng 100 MiB. Vì vậy, cần tính cả số tác vụ đồng thời khi chọn kích thước buffer, không chỉ tốc độ của một tác vụ.

## 6. Đọc văn bản theo từng dòng bằng BufferedReader

Đối với CSV, log hoặc tệp văn bản có cấu trúc theo dòng, **Files.newBufferedReader** giúp đọc lần lượt từng dòng mà không cần nạp toàn bộ tệp vào một String:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void processTextFile(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            file, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;
            processLine(lineNumber, line);
        }
    }
}

static void processLine(long lineNumber, String line) {
    // Phân tích và xử lý dòng hiện tại.
}
~~~

readLine() trả về null khi hết tệp và loại bỏ ký tự kết thúc dòng. Nếu cần ghi lại dòng, hãy dùng BufferedWriter.newLine() để tạo dấu xuống dòng phù hợp hệ điều hành, hoặc quy định rõ định dạng đầu ra nếu giao thức yêu cầu LF/CRLF cụ thể.

Đọc từng dòng giới hạn bộ nhớ theo kích thước dòng lớn nhất đang xử lý, chứ không tuyệt đối giới hạn ở buffer của reader. Một dòng đơn lẻ dài hàng trăm megabyte vẫn có thể tạo ra một String rất lớn. Với định dạng cho phép bản ghi cực dài, cần parser theo khối hoặc giới hạn độ dài bản ghi.

Không nên phân tích CSV bằng cách gọi split(",") nếu trường có thể chứa dấu phẩy, dấu ngoặc kép hoặc ký tự xuống dòng theo quy tắc CSV. Streaming giải quyết cách đưa dữ liệu vào bộ nhớ; parser vẫn phải tuân thủ đúng định dạng bản ghi.

## 7. Duyệt tệp văn bản bằng Files.lines

**Files.lines** trả về một Stream<String> được đọc lười từ tệp. Nó tiện khi muốn lọc, đếm hoặc chuyển đổi từng dòng:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonEmptyLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(
            file, StandardCharsets.UTF_8)) {
        return lines
                .filter(line -> !line.isBlank())
                .count();
    }
}
~~~

Stream này giữ tài nguyên đọc tệp và phải được đóng. Dùng try-with-resources để bảo đảm đóng kể cả khi pipeline ném ngoại lệ. Không nên thu thập toàn bộ bằng collect(toList()) nếu mục tiêu là xử lý tệp lớn, vì thao tác đó lại giữ tất cả dòng trong bộ nhớ.

Trong ví dụ, String.isBlank() có từ Java 11. Với Java 8, có thể thay bằng một kiểm tra phù hợp như !line.trim().isEmpty(), tùy quy tắc khoảng trắng của ứng dụng.

Files.lines thích hợp với pipeline đơn giản. Khi cần báo số dòng lỗi, dừng theo điều kiện, giữ trạng thái parser hoặc xử lý nhiều bước, vòng lặp BufferedReader.readLine() thường dễ điều khiển hơn.

## 8. Ghi văn bản theo từng phần bằng BufferedWriter

**Files.newBufferedWriter** tạo một BufferedWriter để ghi ký tự theo từng phần. Hãy chỉ định charset tường minh, thường là UTF-8 cho dữ liệu trao đổi:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeReport(Path target, Iterable<String> rows)
        throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            target,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write("id,name,status");
        writer.newLine();

        for (String row : rows) {
            writer.write(row);
            writer.newLine();
        }
    }
}
~~~

Ví dụ ghi từng dòng và không tạo một String chứa toàn bộ báo cáo. Tuy nhiên, Iterable<String> vẫn có thể giữ toàn bộ danh sách trong bộ nhớ nếu caller tạo sẵn một danh sách lớn. Để giữ bộ nhớ ổn định, nguồn dữ liệu cũng nên cung cấp từng bản ghi theo yêu cầu, chẳng hạn qua iterator đọc từ tệp khác hoặc một cursor có giới hạn.

Nếu muốn ghi nối tiếp log văn bản:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        logFile,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    writer.write("Đã xử lý một bản ghi");
    writer.newLine();
}
~~~

Nhiều tiến trình cùng append vào một tệp văn bản vẫn cần giao thức phối hợp nếu yêu cầu bản ghi không bị xen kẽ hoặc cần thứ tự xác định. BufferedWriter không tự cung cấp khóa liên tiến trình.

## 9. Chọn charset rõ ràng

Văn bản được lưu thành byte. Charset quy định cách chuyển đổi giữa chuỗi ký tự và dãy byte. Cùng một chuỗi có thể có cách biểu diễn byte khác nhau trong UTF-8, UTF-16 hoặc một bảng mã đơn byte.

Không nên dựa vào charset mặc định của môi trường. Hai máy có thể dùng charset mặc định khác nhau, khiến một tệp được ghi trên máy này hiển thị sai trên máy khác. Hãy chỉ định rõ:

~~~java
try (BufferedReader reader = Files.newBufferedReader(
        inputFile, StandardCharsets.UTF_8)) {
    // Đọc văn bản UTF-8.
}

try (BufferedWriter writer = Files.newBufferedWriter(
        outputFile, StandardCharsets.UTF_8)) {
    // Ghi văn bản UTF-8.
}
~~~

UTF-8 phù hợp với hầu hết dữ liệu văn bản trao đổi hiện nay và biểu diễn được Unicode. Tuy nhiên, nếu hệ thống nguồn quy định một charset khác, ứng dụng phải dùng đúng charset của giao thức đó. Không thể sửa lỗi mojibake bằng cách tùy tiện đổi charset sau khi byte đã bị giải mã sai.

Khi UTF-8 biểu diễn một ký tự bằng nhiều byte, ranh giới ký tự có thể nằm giữa hai lần đọc byte. Dùng InputStreamReader hoặc Files.newBufferedReader để decoder quản lý trạng thái giải mã qua các buffer; không tự chuyển từng khối byte thành String độc lập nếu chưa xử lý trường hợp ký tự bị chia giữa các khối.

Với dữ liệu không tin cậy hoặc cần phát hiện văn bản lỗi, có thể cấu hình CharsetDecoder và CharsetEncoder cùng CodingErrorAction.REPORT để báo chuỗi byte không hợp lệ hoặc ký tự không thể mã hóa. Chính sách thay thế ký tự lỗi bằng dấu hỏi hoặc ký tự thay thế có thể làm mất thông tin; cần chọn chính sách theo yêu cầu dữ liệu.

## 10. Xử lý tệp lớn mà không giữ toàn bộ bản ghi

Streaming hiệu quả nhất khi mỗi bản ghi được xử lý rồi giải phóng trước khi đọc bản ghi tiếp theo. Ví dụ, đọc một tệp JSON Lines, mỗi dòng là một JSON document độc lập:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void importJsonLines(Path source) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            source, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;

        while ((line = reader.readLine()) != null) {
            lineNumber++;
            if (line.isBlank()) {
                continue;
            }

            try {
                importOneRecord(line);
            } catch (IllegalArgumentException e) {
                reportInvalidRecord(lineNumber, e);
            }
        }
    }
}
~~~

Ở đây importOneRecord cần xử lý và lưu từng bản ghi xong trước khi vòng lặp tiếp tục. Nếu nó thêm tất cả bản ghi vào một danh sách toàn cục, lợi ích giới hạn bộ nhớ sẽ mất đi.

Với một tệp CSV rất lớn, quy trình tương tự có thể đọc header, ánh xạ cột, phân tích từng record và ghi kết quả theo từng batch có giới hạn. Cần cân nhắc transaction hoặc checkpoint nếu import có thể dừng giữa chừng. Streaming không tự đảm bảo toàn bộ thao tác nhập là nguyên tử: có thể đã lưu một số bản ghi trước khi gặp lỗi ở phần sau.

Với dữ liệu nhị phân có cấu trúc, không nên giả định ranh giới bản ghi trùng với ranh giới buffer. Một header hoặc payload có thể bị chia giữa hai lần đọc. Parser cần giữ lại phần byte chưa đủ tạo thành bản ghi, đọc thêm khối tiếp theo, kiểm tra độ dài trước khi cấp phát và xử lý trường hợp tệp kết thúc giữa bản ghi.

## 11. Tùy chọn mở tệp và hành vi ghi

Files.newOutputStream và Files.newBufferedWriter nhận các StandardOpenOption phù hợp với chế độ ghi. Một số tùy chọn mở thường gặp:

| Tùy chọn | Ý nghĩa |
|---|---|
| CREATE | Tạo tệp nếu chưa tồn tại |
| CREATE_NEW | Tạo tệp mới; lỗi nếu đã tồn tại |
| TRUNCATE_EXISTING | Xóa nội dung hiện tại khi mở để ghi |
| APPEND | Ghi vào cuối tệp |
| WRITE | Mở để ghi |
| READ | Mở để đọc với API hỗ trợ đọc như FileChannel; không dùng cho newOutputStream/newBufferedWriter |

Nếu không truyền tùy chọn, Files.newOutputStream mặc định mở để ghi và tạo tệp nếu chưa có; nếu tệp đã tồn tại thì nội dung bị cắt về 0 byte. Việc nêu rõ tùy chọn trong mã thường giúp người đọc hiểu được ý định và tránh vô tình xóa dữ liệu cũ.

CREATE_NEW hữu ích khi tên bản xuất phải duy nhất:

~~~java
try (BufferedWriter writer = Files.newBufferedWriter(
        exportPath,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    writer.write("report");
}
~~~

Nếu hai tiến trình cùng tạo một tên, chỉ một tiến trình có thể tạo thành công; tiến trình còn lại nhận lỗi vì tệp đã tồn tại. Đây là cách tránh kiểm tra exists rồi tạo trong một thao tác riêng có nguy cơ race condition.

## 12. Ghi tệp đầu ra an toàn hơn

Khi xuất dữ liệu quan trọng, không nên để người đọc khác mở tệp đích trong lúc ứng dụng đang ghi dở. Một mẫu thường dùng là ghi tuần tự vào tệp tạm, đóng luồng sau khi ghi hoàn tất, rồi đổi tên tệp tạm thành tên công bố:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void publishReport(Path target, Iterable<String> rows)
        throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Đường dẫn đích không có thư mục cha");
    }
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(parent, "report-", ".pending");
    boolean moved = false;
    try {
        try (BufferedWriter writer = Files.newBufferedWriter(
                temp,
                StandardCharsets.UTF_8,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE)) {
            for (String row : rows) {
                writer.write(row);
                writer.newLine();
            }
        }

        Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Tệp tạm nằm cùng thư mục để tăng khả năng đổi tên trong cùng hệ thống tệp. ATOMIC_MOVE yêu cầu provider thực hiện thao tác đổi tên nguyên tử; nếu không hỗ trợ, thao tác ném AtomicMoveNotSupportedException. Hành vi khi đích đã tồn tại có thể phụ thuộc provider, nên cần kiểm thử trên hệ thống tệp triển khai. Mẫu này giúp tránh công bố tệp đang ghi dở, nhưng bản thân việc đóng writer và đổi tên không thay thế FileChannel.force hoặc các bước đồng bộ cần thiết nếu yêu cầu độ bền trước mất điện.

Đoạn mã giả định target có thư mục cha. Trong mã dùng chung, nên kiểm tra parent != null trước khi tạo thư mục hoặc tạo tệp tạm. Cũng cần bảo đảm rows được cung cấp theo từng phần; nếu nó giữ toàn bộ báo cáo trong bộ nhớ thì luồng ghi vẫn bị giới hạn bởi dữ liệu đầu vào.

## 13. Đóng tài nguyên và xử lý lỗi

Luồng gắn với file descriptor hoặc tài nguyên hệ thống. Nếu quên đóng luồng, ứng dụng có thể giữ file descriptor quá lâu, không giải phóng buffer và làm cho tệp khó được đổi tên hoặc xóa trên một số nền tảng.

Hãy dùng try-with-resources:

~~~java
try (InputStream input = Files.newInputStream(source)) {
    // Đọc dữ liệu.
}
~~~

Nếu mở đồng thời reader và writer, đặt cả hai trong cùng câu lệnh try-with-resources. Java đóng tài nguyên theo thứ tự ngược với thứ tự khai báo. Nếu có ngoại lệ khi xử lý, ngoại lệ phát sinh trong quá trình đóng có thể được gắn dưới dạng suppressed exception.

Không nên bắt IOException rồi bỏ qua. Với tác vụ nhập dữ liệu, cần biết bản ghi nào đã xử lý và liệu tác vụ có thể tiếp tục. Với sao lưu, cần đánh dấu bản sao không hoàn chỉnh và không công bố nó như một bản backup hợp lệ. Với xuất báo cáo, nên xóa tệp tạm khi thất bại và trả lỗi cho bên gọi.

## 14. Chọn kích thước buffer và đo hiệu năng

Không có một kích thước buffer tối ưu cho mọi ứng dụng. Buffer nhỏ giảm bộ nhớ mỗi tác vụ nhưng có thể làm tăng số lần đọc/ghi. Buffer lớn giảm số lần gọi nhưng chiếm nhiều heap hơn khi nhiều tác vụ chạy đồng thời.

Một cách tiếp cận thực tế:

1. Bắt đầu với kích thước vừa phải, ví dụ 16 KiB hoặc 64 KiB.
2. Đo thời gian xử lý, throughput và mức sử dụng heap trên kích thước tệp đại diện.
3. Thử số tác vụ đồng thời gần với tải dự kiến.
4. Kiểm tra cả tệp trên ổ cục bộ và hệ thống lưu trữ thực tế nếu môi trường triển khai dùng network filesystem hoặc volume.
5. Chọn kích thước đáp ứng throughput và giới hạn bộ nhớ, không chỉ tối ưu một lần chạy đơn lẻ.

Đối với dữ liệu lớn, tổng bộ nhớ còn phụ thuộc vào số buffer, kích thước record, parser, hàng đợi giữa các bước và số tác vụ đồng thời. Nếu producer đọc nhanh hơn consumer xử lý, hàng đợi không giới hạn có thể tích tụ dữ liệu và làm cạn bộ nhớ. Dùng hàng đợi có giới hạn hoặc cơ chế backpressure để giữ pipeline ổn định.

## 15. Những lỗi thường gặp

- **Dùng readAllBytes cho tệp không giới hạn kích thước:** có thể làm heap tăng theo kích thước tệp. Dùng InputStream và buffer có kích thước cố định.
- **Dùng readString hoặc thu thập Files.lines(...) vào một danh sách cho văn bản rất lớn:** toàn bộ nội dung hoặc toàn bộ dòng có thể bị giữ trong bộ nhớ. Đọc bằng BufferedReader và xử lý từng dòng.
- **Bỏ qua số byte thực đọc:** xử lý cả mảng buffer thay vì chỉ buffer[0..count), dẫn đến byte thừa từ lần đọc trước bị ghi hoặc xử lý lặp.
- **Dùng luồng ký tự cho dữ liệu nhị phân:** byte có thể bị giải mã và thay đổi. Dùng InputStream/OutputStream.
- **Dùng charset mặc định:** kết quả phụ thuộc môi trường chạy. Chỉ định UTF-8 hoặc charset của giao thức.
- **Không đóng Files.lines:** giữ tài nguyên tệp. Đặt Stream trong try-with-resources.
- **Cho rằng đọc từng dòng luôn có bộ nhớ cố định:** một dòng quá lớn vẫn tạo String lớn. Giới hạn độ dài hoặc dùng parser theo khối.
- **Giả định một lần write xử lý hết dữ liệu:** với channel và buffer, phải lặp cho đến khi buffer được tiêu thụ hết; với InputStream, phải xử lý số byte thực đọc.
- **Ghi trực tiếp vào tệp đầu ra đang được người khác đọc:** người đọc có thể nhận nội dung dở. Cân nhắc tệp tạm và bước công bố.
- **Coi streaming là giao dịch:** lỗi ở giữa có thể để lại kết quả một phần. Cần checkpoint, rollback, journal hoặc tệp tạm tùy yêu cầu.

## 16. Kiểm thử xử lý theo luồng

Để xác nhận một chức năng thực sự giới hạn bộ nhớ và xử lý đúng dữ liệu, nên thử:

- Tệp rỗng, tệp nhỏ hơn buffer, tệp đúng bằng buffer và tệp lớn hơn buffer nhiều lần.
- Tệp có byte cuối cùng không đủ tạo thành một record hoàn chỉnh.
- Văn bản UTF-8 có tiếng Việt, ký tự ngoài ASCII, emoji và ký tự kết hợp.
- Văn bản có LF, CRLF và dòng cuối không có ký tự xuống dòng.
- Dòng rất dài, bản ghi lỗi ở giữa tệp và bản ghi vượt giới hạn.
- Tệp nguồn bị xóa, mất quyền đọc hoặc bị thay đổi trong lúc xử lý.
- Tệp đích hết dung lượng, mất quyền ghi hoặc đã tồn tại khi dùng CREATE_NEW.
- Lỗi phát sinh giữa quá trình sao chép/xuất; xác minh tài nguyên được đóng và đầu ra dở không bị công bố là hoàn chỉnh.
- Nhiều tác vụ chạy đồng thời; xác minh tổng bộ nhớ và kích thước hàng đợi không tăng không giới hạn.

Với tệp nhị phân, nên so sánh checksum của nguồn và đích sau khi sao chép. Với văn bản, nên kiểm tra số bản ghi, nội dung sau khi đọc lại bằng cùng charset và cách xử lý ký tự không hợp lệ. Chỉ kiểm tra rằng tệp đích tồn tại là chưa đủ để chứng minh dữ liệu đã được ghi chính xác.

## Kết luận

Đọc ghi theo luồng giúp xử lý tệp lớn mà không cần giữ toàn bộ nội dung trong heap. Dùng InputStream/OutputStream cho byte, Reader/Writer cho văn bản, buffer để giảm chi phí I/O và charset tường minh để bảo toàn nội dung. Xử lý từng khối hoặc từng bản ghi, đóng tài nguyên bằng try-with-resources, giới hạn hàng đợi và xác định rõ hành vi khi lỗi. Với dữ liệu quan trọng, kết hợp streaming với checksum, checkpoint, tệp tạm, khóa và cơ chế đồng bộ phù hợp để đầu ra có thể kiểm tra và khôi phục sau sự cố.
