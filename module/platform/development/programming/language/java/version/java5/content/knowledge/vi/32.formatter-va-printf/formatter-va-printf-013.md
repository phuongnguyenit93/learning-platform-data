# Quản lý đích ghi, tài nguyên và lỗi I/O của Formatter

## 1. Formatter không chỉ là cú pháp printf

`java.util.Formatter` định dạng dữ liệu theo format string rồi ghi kết quả vào một đích ghi. Lớp này triển khai `Appendable`, `Closeable` và `Flushable`, vì vậy có thể làm việc với:

- `StringBuilder` hoặc `StringBuffer` để tạo chuỗi trong bộ nhớ.
- `Writer` để ghi văn bản qua bộ đệm, charset và file.
- `File` hoặc `OutputStream` thông qua các constructor tương ứng.
- `PrintStream`, bao gồm `System.out` và `System.err`.
- Một `Appendable` do ứng dụng tự triển khai.

Điểm cần hiểu rõ là **định dạng dữ liệu và ghi dữ liệu là hai việc khác nhau**. Format string hợp lệ chưa bảo đảm dữ liệu đã được ghi thành công xuống file hoặc terminal. Ngược lại, lỗi định dạng như thiếu đối số hoặc dùng conversion không tương thích kiểu không phải lỗi I/O.

Bài này tập trung vào cách chọn đích ghi, xác định ai sở hữu tài nguyên, chọn charset và locale, đóng/flush đúng lúc, cũng như phát hiện lỗi I/O mà `Formatter` ghi nhận.

## 2. Chọn đích ghi theo mục đích

| Đích ghi | Trường hợp phù hợp | Lưu ý về tài nguyên |
| --- | --- | --- |
| `StringBuilder` | Tạo chuỗi để trả về, kiểm thử hoặc ghép nội dung trước khi ghi | Không có I/O; close Formatter không xóa nội dung builder |
| `Writer` | Ghi văn bản với charset được chỉ định rõ | Nếu Writer triển khai Closeable, đóng Formatter sẽ đóng Writer |
| `BufferedWriter` | Ghi file hoặc luồng văn bản với bộ đệm | Flush/close để đẩy dữ liệu còn trong buffer |
| `File`/`Path` | Ghi báo cáo, log xuất file hoặc nội dung văn bản | Chọn rõ charset và chính sách tạo mới, ghi đè hoặc append |
| `OutputStream` | Ghi qua byte stream | Formatter chuyển ký tự thành byte theo charset được chọn |
| `PrintStream` | In ra console hoặc một stream có semantics như System.out | PrintStream lưu lỗi nội bộ; dùng checkError() |
| Custom `Appendable` | Ghi vào đích do ứng dụng kiểm soát | Có thể ném IOException; Formatter ghi nhận lỗi qua ioException() |

Constructor không truyền đích sẽ dùng bộ đệm chuỗi nội bộ:

```java
import java.util.Formatter;
import java.util.Locale;

Formatter formatter = new Formatter(Locale.ROOT);
formatter.format("id=%d, amount=%.2f%n", 17, 1250.5);
String text = formatter.toString();
formatter.close();
```

Trong trường hợp này, `toString()` trả về nội dung đã định dạng. Không có file hoặc stream nào để flush. Tuy vậy, sau khi close, không tiếp tục gọi format trên Formatter đó.

## 3. Phân biệt charset và locale

Charset và locale giải quyết hai vấn đề độc lập:

- **Charset** quyết định ký tự được mã hóa thành byte như thế nào khi ghi ra file hoặc stream.
- **Locale** quyết định cách một số giá trị được trình bày, ví dụ dấu thập phân, dấu phân nhóm, tên tháng và một số dạng ngày giờ.

Ví dụ cùng giá trị `12345.67` có thể được trình bày khác nhau theo locale:

```java
import java.util.Formatter;
import java.util.Locale;

StringBuilder vietnamese = new StringBuilder();
try (Formatter formatter =
        new Formatter(vietnamese, Locale.forLanguageTag("vi-VN"))) {
    formatter.format("%,.2f", 12345.67);
}

StringBuilder stable = new StringBuilder();
try (Formatter formatter = new Formatter(stable, Locale.ROOT)) {
    formatter.format("%,.2f", 12345.67);
}
```

Khi tạo file hoặc dữ liệu máy đọc, nên chỉ định charset UTF-8 và locale ổn định như `Locale.ROOT` để kết quả không phụ thuộc cấu hình máy chạy. Khi hiển thị cho người dùng, chọn locale phù hợp với ngôn ngữ và quy ước địa phương.

Locale không thay thế charset. Chọn `Locale.forLanguageTag("vi-VN")` không tự làm file thành UTF-8; charset vẫn phải được cấu hình ở Writer hoặc OutputStream.

### 3.1. Chọn locale rõ ràng cho từng lần format

Có thể đặt locale khi tạo Formatter:

```java
Formatter formatter = new Formatter(destination, Locale.ROOT);
```

Hoặc truyền locale cho một lần gọi format:

```java
formatter.format(Locale.US, "%,.2f", 12345.67);
```

Đối với báo cáo máy đọc, log có định dạng cố định hoặc dữ liệu trao đổi, tránh phụ thuộc default locale của JVM. Nếu format string được dùng để tạo dữ liệu mà chương trình khác phân tích, quy ước dấu thập phân và grouping phải ổn định.

## 4. Quản lý quyền sở hữu và vòng đời tài nguyên

`Formatter.close()` đóng Formatter. Nếu đích ghi triển khai `Closeable`, Formatter cũng gọi close trên đích đó. Việc đóng Formatter cũng flush nội dung còn lại. Nếu đích không phải Closeable, Formatter không có tài nguyên ngoài để đóng.

`flush()` đẩy dữ liệu đang được buffer xuống đích nếu đích triển khai `Flushable`. Không phải mọi Appendable đều có flush hoặc close.

| Thao tác | Tác dụng |
| --- | --- |
| `format(...)` / `printf(...)` | Định dạng và append nội dung vào đích |
| `flush()` | Yêu cầu đích ghi flush nếu hỗ trợ |
| `close()` | Flush, đóng đích nếu đích là Closeable, rồi đóng Formatter |
| `out()` | Trả về Appendable đang nhận nội dung |
| `ioException()` | Trả về IOException gần nhất mà đích ghi đã ném và Formatter ghi nhận |

Nếu Formatter được tạo trên một Writer mà lớp khác còn cần sử dụng, không nên đóng Formatter quá sớm vì thao tác đó sẽ đóng Writer. Xác định rõ một nơi sở hữu tài nguyên và để nơi đó quyết định thời điểm đóng.

Sau khi Formatter đã đóng, các thao tác định dạng tiếp theo có thể ném `FormatterClosedException`. Gọi close nhiều lần không làm mở lại Formatter.

## 5. Ghi file với UTF-8 và kiểm tra lỗi I/O

Khi ghi file, nên tạo Writer bằng `Files.newBufferedWriter` để kiểm soát charset và tùy chọn mở file. Sau đó truyền Writer vào Formatter.

Ví dụ ghi một báo cáo văn bản:

```java
import java.io.IOException;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Formatter;
import java.util.List;
import java.util.Locale;

public final class ReportWriter {
    public static void write(Path path, List<ReportRow> rows)
            throws IOException {
        Writer writer = Files.newBufferedWriter(
                path,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE);

        Formatter formatter = new Formatter(writer, Locale.ROOT);
        try {
            formatter.format("BÁO CÁO%n");
            formatter.format("%-8s | %-24s | %12s%n",
                    "ID", "Tên", "Số tiền");
            formatter.format("%s%n", "------------------------------------------------");

            for (ReportRow row : rows) {
                formatter.format("%-8d | %-24s | %,12.2f%n",
                        row.getId(),
                        row.getName(),
                        row.getAmount());
            }
        } finally {
            // Đóng Formatter cũng đóng Writer bên dưới.
            formatter.close();
        }

        // Kiểm tra cả lỗi append trong lúc format và lỗi khi close/flush.
        IOException ioFailure = formatter.ioException();
        if (ioFailure != null) {
            throw ioFailure;
        }
    }
}
```

`ReportRow` trong ví dụ là kiểu dữ liệu của ứng dụng, có các getter `getId()`, `getName()` và `getAmount()`. Phương thức `Files.newBufferedWriter` có thể ném IOException ngay khi mở file. Các lỗi I/O xảy ra trong lúc Formatter ghi hoặc đóng Writer được kiểm tra sau khi đóng bằng `ioException()`.

Ví dụ dùng `TRUNCATE_EXISTING`, nên nội dung file cũ sẽ bị thay thế. Nếu cần nối thêm nội dung, dùng `StandardOpenOption.CREATE`, `StandardOpenOption.APPEND` và `StandardOpenOption.WRITE`; khi append, ứng dụng phải xác định rõ cách phân cách bản ghi và tránh hai writer cùng append không theo giao thức.

### 5.1. Vì sao không chỉ dùng try-with-resources rồi kết thúc?

`Formatter` không truyền trực tiếp IOException từ đích ghi ra khỏi mỗi lời gọi `format()`. Nó lưu lỗi vào `ioException()`. Vì thế, nếu chỉ đóng Formatter trong try-with-resources rồi bỏ qua ioException, ứng dụng có thể không biết việc ghi file đã thất bại.

Mẫu ở trên giữ tham chiếu Formatter sau khi đóng để đọc ioException. Nếu cần dùng try-with-resources, có thể khai báo biến Formatter bên ngoài, đóng nó trong khối quản lý tài nguyên phù hợp, rồi kiểm tra lỗi sau khi khối kết thúc. Điều quan trọng là kiểm tra sau close để bao gồm cả lỗi flush/close.

## 6. Hiểu đúng Formatter.ioException()

Các phương thức định dạng của Formatter không khai báo ném IOException. Khi đích Appendable ném IOException trong lúc append, Formatter ghi nhận lỗi đó và cho phép chương trình truy vấn bằng:

```java
IOException failure = formatter.ioException();
if (failure != null) {
    // Ghi nhận, truyền tiếp hoặc xử lý lỗi I/O.
}
```

`ioException()` trả về IOException gần nhất được ghi nhận, hoặc null nếu chưa có lỗi I/O được ghi nhận. Đây là cơ chế kiểm tra sau thao tác; nó không thay thế việc kiểm tra lỗi format.

Đây là thông tin lỗi gần nhất, không phải bộ đếm lỗi hay cơ chế xác nhận từng lần ghi. Việc đọc `ioException()` không xóa lỗi đã lưu. Nếu kết quả khác null, hãy coi lần ghi đó là thất bại, dừng hoặc kết thúc luồng output theo chính sách ứng dụng và xử lý lỗi; không xem các lần format tiếp theo là đã phục hồi chỉ vì chúng không ném exception.

Một số điểm cần nhớ:

- `format()` có thể tiếp tục trả về Formatter ngay cả khi đích đã gặp lỗi I/O.
- Đọc `ioException()` sau khi hoàn tất ghi và sau khi flush/close.
- Nếu đích là Writer, lỗi flush hoặc close cũng có thể được ghi nhận.
- Nếu đích là StringBuilder, không có lỗi I/O thông thường để truy vấn.
- Nếu đích là PrintStream, cần kiểm tra `PrintStream.checkError()` vì PrintStream lưu lỗi theo cơ chế riêng và không chuyển IOException ra ngoài qua append.

Không được hiểu `formatter.format(...)` trả về bình thường là bằng chứng file đã được ghi thành công.

## 7. Phân biệt lỗi I/O và lỗi format

Hai nhóm lỗi cần được xử lý riêng:

| Loại lỗi | Ví dụ | Cách phát hiện |
| --- | --- | --- |
| I/O | File system hết dung lượng, đích ghi bị đóng, lỗi thiết bị hoặc stream | `Formatter.ioException()`; với PrintStream dùng `checkError()` |
| Format | Thiếu đối số, conversion không tương thích kiểu, format specifier không hợp lệ | Exception unchecked thuộc `IllegalFormatException` |
| Vòng đời | Gọi format sau khi Formatter đã đóng | `FormatterClosedException` |
| Khởi tạo đích | Không mở được file hoặc charset không hợp lệ với constructor tương ứng | Exception từ constructor hoặc `Files.newBufferedWriter` |

Ví dụ lỗi format:

```java
import java.util.Formatter;
import java.util.IllegalFormatException;
import java.util.Locale;

Formatter formatter = new Formatter(new StringBuilder(), Locale.ROOT);
try {
    formatter.format("count=%d", "not-a-number");
} catch (IllegalFormatException e) {
    // Format string không tương thích với kiểu đối số.
} finally {
    formatter.close();
}
```

Lỗi format là lỗi lập trình hoặc dữ liệu đầu vào không đáp ứng hợp đồng format. Không kiểm tra nó bằng ioException. Các lớp con thường gặp gồm `IllegalFormatConversionException`, `MissingFormatArgumentException`, `UnknownFormatConversionException` và `DuplicateFormatFlagsException`.

Nếu format string sai sau khi một phần nội dung đã được ghi, đích có thể đã chứa output một phần. Với báo cáo cần thay thế file theo kiểu tất cả-hoặc-không, hãy định dạng vào bộ đệm trước, kiểm tra thành công, ghi ra file tạm rồi thay thế file đích bằng thao tác move phù hợp.

## 8. Ghi ra console bằng printf và PrintStream.checkError()

`System.out.printf()` và `System.err.printf()` tiện cho console:

```java
import java.util.Locale;

System.out.printf(Locale.ROOT,
        "processed=%d, rate=%.2f%n", 120, 98.75);
if (System.out.checkError()) {
    // Console/PrintStream đã ghi nhận lỗi output.
}
```

`printf()` của PrintStream trả về chính PrintStream để có thể nối lời gọi. Tuy nhiên, PrintStream không ném IOException theo cách của Writer; nó ghi nhận trạng thái lỗi nội bộ. `checkError()` flush stream rồi trả về true nếu stream đã gặp lỗi.

Do đó, khi Formatter ghi vào PrintStream, `formatter.ioException()` không phải cơ chế đáng tin cậy để phát hiện lỗi của PrintStream. Kiểm tra bằng `checkError()` trên PrintStream gốc.

Không dùng System.out làm nơi ghi dữ liệu máy đọc nếu ứng dụng còn in log hoặc thông báo khác vào cùng stream. Trộn output chẩn đoán với output có cấu trúc sẽ làm consumer khó phân tích.

## 9. Flush có cần gọi sau mọi format không?

Thông thường không cần gọi `flush()` sau mỗi lần `format()`. Với BufferedWriter, flush quá thường xuyên làm giảm hiệu quả buffer và tăng số lần ghi xuống tầng thấp.

Nên flush khi:

- Một phần output cần được tiến trình khác đọc ngay.
- Ghi log/console tương tác cần hiển thị sớm.
- Chuẩn bị bàn giao stream cho thành phần khác theo một giao thức rõ ràng.
- Kết thúc một pha ghi dài nhưng tài nguyên vẫn được giữ mở.

Khi kết thúc vòng đời, `close()` đã flush trước khi đóng đích. Nếu không cần chia sẻ stream và đã ghi xong, đóng tài nguyên đúng lúc thường đủ.

Không nhầm flush với bảo đảm dữ liệu đã bền vững trên thiết bị lưu trữ. `flush()` đẩy dữ liệu khỏi buffer của Writer/stream theo hợp đồng của nó; yêu cầu durability ở mức file system có thể cần API riêng như `FileChannel.force()` và thiết kế lưu trữ tương ứng.

## 10. Appendable, Writer và custom destination

`Formatter` làm việc với `Appendable`, là abstraction có phương thức append. Writer, StringBuilder và StringBuffer đều là các implementation quen thuộc.

Một custom Appendable có thể ghi vào đích riêng. Nếu append ném IOException, Formatter lưu lỗi để truy vấn:

```java
import java.io.IOException;
import java.util.Formatter;
import java.util.Locale;

final class FailingAppendable implements Appendable {
    @Override
    public Appendable append(CharSequence value) throws IOException {
        throw new IOException("destination unavailable");
    }

    @Override
    public Appendable append(CharSequence value, int start, int end)
            throws IOException {
        throw new IOException("destination unavailable");
    }

    @Override
    public Appendable append(char value) throws IOException {
        throw new IOException("destination unavailable");
    }
}

Formatter formatter = new Formatter(new FailingAppendable(), Locale.ROOT);
formatter.format("status=%s", "ready");
IOException failure = formatter.ioException();
formatter.close();
```

Ví dụ này minh họa cơ chế ghi nhận lỗi. Trong code thực tế, hãy kiểm tra ioException sau khi hoàn tất và đóng Formatter. Nếu custom destination có tài nguyên cần đóng, cho nó triển khai thêm Closeable hoặc Flushable khi semantics phù hợp; Formatter chỉ gọi các thao tác vòng đời mà destination hỗ trợ.

## 11. Formatter có an toàn khi dùng nhiều thread?

`Formatter` không được bảo đảm thread-safe. Không nên chia sẻ cùng một instance giữa nhiều thread rồi gọi format đồng thời. Nội dung có thể xen kẽ, locale/format context có thể không như mong đợi và trạng thái lỗi I/O khó gắn với từng tác vụ.

Các lựa chọn an toàn hơn:

- Tạo một Formatter riêng cho từng tác vụ hoặc từng buffer.
- Nếu nhiều thread phải ghi vào cùng đích, dùng một cơ chế đồng bộ bao quanh toàn bộ bản ghi, không chỉ từng lời gọi format.
- Dùng một queue và một writer thread chuyên ghi nếu cần tuần tự hóa output khối lượng lớn.
- Với log ứng dụng, ưu tiên logging framework có quản lý concurrency, buffering, rotation và error handling.

Ví dụ đồng bộ một bản ghi:

```java
private final Object outputLock = new Object();
private final Formatter formatter = new Formatter(sharedWriter, Locale.ROOT);

public void writeRecord(long id, String name) {
    synchronized (outputLock) {
        formatter.format("%d | %s%n", id, name);
        formatter.flush();
        IOException failure = formatter.ioException();
        if (failure != null) {
            reportWriteFailure(failure);
        }
    }
}
```

Ví dụ chỉ minh họa việc bảo vệ cả thao tác định dạng và kiểm tra lỗi. Trong ứng dụng thực tế, cần có chính sách đóng Formatter/Writer ở lifecycle owner; không đóng stream dùng chung sau mỗi bản ghi.

## 12. Định dạng ổn định cho báo cáo và dữ liệu máy đọc

Format specifier thường có dạng:

```text
%[argument_index$][flags][width][.precision]conversion
```

Một số conversion thường gặp:

| Specifier | Ý nghĩa |
| --- | --- |
| `%s` | Biểu diễn chuỗi |
| `%d` | Số nguyên thập phân |
| `%f` | Số thực dạng thập phân |
| `%.2f` | Số thực với hai chữ số sau dấu thập phân |
| `%,d` | Số nguyên có dấu phân nhóm theo locale |
| `%tF` | Ngày dạng ISO yyyy-MM-dd |
| `%tT` | Giờ dạng HH:mm:ss |
| `%n` | Ký tự xuống dòng theo nền tảng |

`%n` phù hợp cho dòng văn bản đa nền tảng. Nếu giao thức dữ liệu yêu cầu byte newline cụ thể, hãy quy định riêng thay vì dựa vào line separator của hệ điều hành.

Với dữ liệu máy đọc:

- Dùng format string cố định, không ghép trực tiếp dữ liệu người dùng thành format string.
- Chọn locale rõ ràng để dấu thập phân và grouping không thay đổi theo máy.
- Chọn charset rõ ràng, thường là UTF-8.
- Quy định escape delimiter, newline và ký tự điều khiển nếu tạo CSV/TSV hoặc định dạng trao đổi.
- Không coi Formatter là bộ mã hóa CSV/JSON; các định dạng đó có quy tắc escaping riêng.

## 13. Khi nào nên dùng Formatter, printf hoặc String.format?

| API | Dùng khi | Đặc điểm |
| --- | --- | --- |
| `Formatter` | Cần kiểm soát đích ghi, locale và vòng đời | Làm việc với Appendable, hỗ trợ flush/close và ioException |
| `PrintStream.printf` | In trực tiếp ra console/PrintStream | Tiện, nhưng kiểm tra lỗi bằng checkError |
| `String.format` | Chỉ cần tạo chuỗi đã định dạng | Trả về String, không quản lý file hoặc stream |
| `StringBuilder` + `Formatter` | Tạo nội dung trong bộ nhớ rồi xử lý tiếp | Không có lỗi I/O trong bước format vào builder |

Nếu chỉ cần tạo chuỗi, `String.format(Locale.ROOT, ...)` thường đơn giản. Nếu cần ghi liên tục vào một Writer hoặc file, Formatter cho phép tái sử dụng đích và quản lý lifecycle. Nếu cần console, printf dễ đọc hơn nhưng vẫn cần kiểm tra lỗi khi output là quan trọng.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không gọi close() | Writer hoặc file descriptor có thể còn mở; buffer chưa được flush | Đóng Formatter ở nơi sở hữu tài nguyên |
| Quên kiểm tra ioException() | Ghi file có thể thất bại nhưng ứng dụng vẫn báo thành công | Kiểm tra sau khi ghi và đóng |
| Dùng ioException() để kiểm tra PrintStream | PrintStream giữ lỗi nội bộ, không nhất thiết chuyển IOException cho Formatter | Gọi PrintStream.checkError() |
| Nhầm charset với locale | File có thể sai encoding hoặc số hiển thị không ổn định | Chọn UTF-8 và locale riêng biệt |
| Dùng default locale cho dữ liệu máy đọc | Dấu thập phân/grouping phụ thuộc môi trường | Dùng Locale.ROOT hoặc locale giao thức quy định |
| Chia sẻ Formatter giữa nhiều thread | Nội dung có thể xen kẽ, lỗi khó truy vết | Mỗi thread một Formatter hoặc đồng bộ toàn bản ghi |
| Đóng Formatter trên Writer dùng chung | Các thành phần khác không thể ghi tiếp | Xác định ownership và chỉ đóng ở lifecycle owner |
| Gọi flush sau mọi format | Tăng chi phí I/O và giảm hiệu quả buffer | Flush theo ranh giới cần quan sát output |
| Nghĩ flush bảo đảm dữ liệu bền vững trên đĩa | Flush Writer không tương đương force xuống storage | Dùng API durability phù hợp nếu yêu cầu |
| Dùng Formatter để tạo CSV/JSON trực tiếp | Không tự escape delimiter, quote hoặc newline | Dùng thư viện/encoder đúng định dạng |
| Format string lấy trực tiếp từ input | Có thể sai specifier hoặc gây lỗi runtime | Giữ format string cố định và truyền input làm argument |
| Ghi đè file ngoài ý muốn | Nội dung cũ bị truncate | Chọn rõ APPEND hoặc TRUNCATE_EXISTING |

## 15. Bài tập tự kiểm tra

### Bài 1: Chọn đích ghi

Một phương thức chỉ cần trả về chuỗi báo cáo đã định dạng. Có cần mở Writer và File không?

**Đáp án:** Không. Dùng String.format hoặc Formatter trên StringBuilder. Chỉ mở Writer/File khi cần ghi ra ngoài bộ nhớ.

### Bài 2: Charset và locale

Đặt Locale.ROOT có bảo đảm file được mã hóa UTF-8 không?

**Đáp án:** Không. Locale điều khiển cách trình bày giá trị; charset phải được đặt riêng trên Writer hoặc OutputStream.

### Bài 3: Kiểm tra lỗi file

Vì sao không chỉ bắt IOException quanh formatter.format()?

**Đáp án:** Formatter ghi nhận IOException từ Appendable vào ioException() thay vì khai báo ném nó trực tiếp từ format. Cần kiểm tra sau khi ghi và sau close/flush.

### Bài 4: PrintStream

Formatter ghi vào System.out. Nên kiểm tra formatter.ioException() hay System.out.checkError()?

**Đáp án:** Dùng System.out.checkError(). PrintStream lưu trạng thái lỗi nội bộ thay vì chuyển IOException ra ngoài như Writer.

### Bài 5: Ownership

Một Formatter được tạo từ Writer mà thành phần khác còn dùng. Gọi formatter.close() có thể ảnh hưởng gì?

**Đáp án:** Nếu Writer triển khai Closeable, Formatter sẽ đóng Writer. Cần thống nhất nơi sở hữu tài nguyên và chỉ đóng ở đúng lifecycle owner.

### Bài 6: Format exception

formatter.format("%d", "abc") thất bại. Có nên kiểm tra ioException() để tìm nguyên nhân?

**Đáp án:** Không. Đây là lỗi format unchecked, thuộc IllegalFormatException, không phải IOException từ đích ghi.

### Bài 7: Thread safety

Nhiều worker cần ghi từng dòng vào cùng Formatter. Chỉ đồng bộ lời gọi format() có đủ không nếu sau đó một thread khác có thể đóng Formatter?

**Đáp án:** Không. Phải đồng bộ cả quyền sở hữu và lifecycle, bảo vệ toàn bộ thao tác ghi theo bản ghi, và chỉ đóng khi không còn writer nào sử dụng.

### Bài 8: Append hay truncate

Một file báo cáo cần giữ nội dung cũ và nối bản ghi mới. Nên dùng tùy chọn nào khi tạo Writer?

**Đáp án:** Dùng CREATE, APPEND và WRITE. Nếu dùng TRUNCATE_EXISTING, nội dung file cũ sẽ bị xóa khi mở.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): constructor, format, locale, close, flush và ioException().
- [Java SE 25 API — Appendable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Appendable.html): hợp đồng append và IOException.
- [Java SE 25 API — PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): printf và checkError().
- [Java SE 25 API — Files.newBufferedWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): tạo Writer với charset và open options.
- [Java SE 25 API — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): charset chuẩn như UTF-8.
- [Java SE 25 API — IllegalFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html): nhóm lỗi format string và argument.

**Ghi nhớ:** Formatter ghi ra một Appendable, có thể flush/close đích nếu đích hỗ trợ. Chọn charset và locale riêng biệt, xác định rõ ai sở hữu Writer, kiểm tra ioException() sau khi đóng khi ghi file, và dùng PrintStream.checkError() khi ghi console. Lỗi format thuộc IllegalFormatException, cần xử lý riêng với lỗi I/O.
