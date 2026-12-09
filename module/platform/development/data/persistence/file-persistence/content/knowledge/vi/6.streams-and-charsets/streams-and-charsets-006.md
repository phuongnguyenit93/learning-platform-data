# Xử lý BOM, ký tự xuống dòng và dòng cuối tệp

Khi đọc hoặc ghi dữ liệu văn bản bằng Java, việc chọn đúng charset mới chỉ giải quyết cách chuyển byte thành ký tự. Một tệp còn có thể bắt đầu bằng BOM (Byte Order Mark), dùng ký tự xuống dòng LF, CRLF hoặc CR, và kết thúc bằng một ký tự xuống dòng hoặc kết thúc ngay sau nội dung cuối cùng. Những khác biệt này có thể khiến parser đọc sai ký tự đầu tiên, làm thay đổi nội dung khi ghi lại, hoặc nối hai bản ghi thành một dòng khi append.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, ứng dụng cần bảo toàn dữ liệu qua các lần chạy và có thể khôi phục bản ghi khi gặp lỗi. Vì vậy, khi làm việc với `InputStream`, `OutputStream`, `Reader`, `Writer`, `Path` và `Files`, cần quy định rõ charset, cách xử lý BOM, chuẩn xuống dòng và chính sách dòng cuối tệp. Các quy tắc này là một phần của định dạng lưu trữ, không nên để phụ thuộc ngẫu nhiên vào máy đang chạy ứng dụng.

## 1. Byte, ký tự và charset là ba lớp khác nhau

Tệp trên filesystem chứa byte. Khi đọc tệp văn bản, chương trình cần giải mã byte thành ký tự theo một charset. Khi ghi, chương trình mã hóa ký tự thành byte theo charset đã chọn.

Trong Java:

- `InputStream` và `OutputStream` làm việc với byte.
- `Reader` và `Writer` làm việc với ký tự.
- `InputStreamReader` và `OutputStreamWriter` là cầu nối giữa byte stream và character stream; chúng cần một charset để giải mã hoặc mã hóa.
- `BufferedReader` và `BufferedWriter` thêm bộ đệm và các thao tác tiện ích như đọc từng dòng hoặc ghi ký tự xuống dòng.

Ví dụ, hai tệp có thể hiển thị cùng một chữ tiếng Việt nhưng byte khác nhau nếu chúng dùng UTF-8 và UTF-16. Ngược lại, cùng một dãy byte có thể tạo ra ký tự khác nhau nếu được giải mã bằng charset sai.

Hãy chỉ định charset rõ ràng:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        StringBuilder result = new StringBuilder();
        String line;
        while ((line = reader.readLine()) != null) {
            result.append(line).append('\n');
        }
        return result.toString();
    }
}
```

Ví dụ trên đọc UTF-8 và dựng lại nội dung bằng LF. Nó hữu ích khi ứng dụng chủ động chuẩn hóa xuống dòng, nhưng không bảo toàn kiểu xuống dòng ban đầu hoặc việc tệp có ký tự xuống dòng cuối hay không. Phần sau sẽ phân tích sự khác biệt này.

Không nên dựa vào charset mặc định của máy để đọc dữ liệu đã lưu. Hãy chọn charset theo định dạng tệp hoặc cấu hình đã được công bố. Với dữ liệu mới cần trao đổi giữa nhiều hệ điều hành, UTF-8 thường là lựa chọn phù hợp.

## 2. BOM là gì?

BOM là một dấu hiệu ở đầu luồng byte, được dùng để nhận diện byte order trong một số encoding và đôi khi để báo hiệu encoding cho phần mềm đọc tệp. Trong Unicode, BOM tương ứng với ký tự U+FEFF khi nó được giải mã thành ký tự. Trong tệp UTF-8, BOM là tùy chọn; trong UTF-16, BOM thường được dùng để chỉ thứ tự byte.

Một số chữ ký byte thường gặp:

| Encoding | Byte BOM ở đầu tệp | Ý nghĩa |
|---|---|---|
| UTF-8 | `EF BB BF` | Dấu hiệu UTF-8; không cần để xác định thứ tự byte |
| UTF-16BE | `FE FF` | Byte có trọng số cao đứng trước |
| UTF-16LE | `FF FE` | Byte có trọng số thấp đứng trước |
| UTF-32BE | `00 00 FE FF` | Dấu hiệu UTF-32 big-endian |
| UTF-32LE | `FF FE 00 00` | Dấu hiệu UTF-32 little-endian |

UTF-32LE bắt đầu bằng hai byte `FF FE`, trùng tiền tố với BOM UTF-16LE. Vì vậy, nếu ứng dụng hỗ trợ cả hai encoding, phải kiểm tra chữ ký UTF-32 dài hơn trước khi kiểm tra UTF-16. Ví dụ Java ở bài này hỗ trợ UTF-8 và UTF-16 có BOM, đồng thời từ chối UTF-32 để tránh giải mã nhầm.

BOM chỉ có ý nghĩa nhận diện ở đầu tệp. Một ký tự U+FEFF xuất hiện ở vị trí khác có thể là nội dung thực và không nên bị xóa hàng loạt.

## 3. Khi nào nên giữ hoặc loại bỏ BOM?

Quyết định phụ thuộc vào định dạng và các hệ thống sẽ đọc tệp:

- Nếu định dạng quy định UTF-8 không BOM, khi ghi hãy tạo byte UTF-8 trực tiếp và không thêm `EF BB BF`.
- Nếu một công cụ nhập dữ liệu yêu cầu UTF-8 BOM để nhận diện encoding, có thể ghi BOM đúng một lần ở đầu tệp.
- Nếu đọc tệp UTF-8 có BOM, ứng dụng thường nên loại bỏ dấu này trước khi đưa nội dung cho parser hoặc logic nghiệp vụ, trừ khi định dạng yêu cầu giữ nguyên U+FEFF.
- Với UTF-16, cần xác định byte order. Có thể dựa vào BOM nếu định dạng cho phép; nếu không có BOM, phải dùng quy ước encoding đã biết.
- Không tự đoán charset từ vài byte nội dung. Nhiều encoding có thể giải mã cùng dãy byte theo những cách khác nhau.

Một lỗi thường gặp là đọc UTF-8 bằng `StandardCharsets.UTF_8` rồi so sánh ký tự đầu tiên với `{`, `[`, `#` hoặc tên cột. Nếu tệp bắt đầu bằng BOM, ký tự đầu tiên sau giải mã có thể là U+FEFF, khiến phép so sánh hoặc parser thất bại dù phần nội dung phía sau hợp lệ.

Với UTF-8, cách xử lý đơn giản khi đã biết chắc charset là:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8RemovingBom(Path path) throws IOException {
    String text = Files.readString(path, StandardCharsets.UTF_8);
    if (!text.isEmpty() && text.charAt(0) == '\uFEFF') {
        return text.substring(1);
    }
    return text;
}
```

Đoạn mã này chỉ xử lý BOM UTF-8 đã được giải mã thành U+FEFF ở đầu chuỗi. Nó không nhận diện UTF-16 hoặc UTF-32 và cũng không kiểm tra byte đầu vào có phải UTF-8 hợp lệ hay không theo một chính sách lỗi tùy chỉnh. Nếu định dạng cho phép nhiều encoding, hãy kiểm tra BOM trên byte trước khi giải mã.

## 4. Nhận diện BOM trước khi giải mã

Để chọn đúng charset, hãy đọc byte đầu tệp trước, xác định chữ ký được hỗ trợ, bỏ qua chính các byte BOM rồi giải mã phần còn lại. Nếu không có BOM, dùng charset mặc định đã quy định cho định dạng; ví dụ dưới đây chọn UTF-8.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

record DecodedText(String text, Charset charset, boolean hadBom) {}

final class TextFileReader {
    static DecodedText read(Path path) throws IOException {
        byte[] bytes = Files.readAllBytes(path);
        int offset = 0;
        Charset charset;

        // Kiểm tra UTF-32 trước UTF-16 vì BOM UTF-32LE có tiền tố FF FE.
        if (startsWith(bytes, 0x00, 0x00, 0xFE, 0xFF)
                || startsWith(bytes, 0xFF, 0xFE, 0x00, 0x00)) {
            throw new IOException("Tệp dùng UTF-32 nhưng reader này chưa hỗ trợ");
        } else if (startsWith(bytes, 0xEF, 0xBB, 0xBF)) {
            charset = StandardCharsets.UTF_8;
            offset = 3;
        } else if (startsWith(bytes, 0xFE, 0xFF)) {
            charset = StandardCharsets.UTF_16BE;
            offset = 2;
        } else if (startsWith(bytes, 0xFF, 0xFE)) {
            charset = StandardCharsets.UTF_16LE;
            offset = 2;
        } else {
            charset = StandardCharsets.UTF_8;
        }

        CharsetDecoder decoder = charset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);
        String text = decoder.decode(
                ByteBuffer.wrap(bytes, offset, bytes.length - offset)).toString();
        return new DecodedText(text, charset, offset != 0);
    }

    private static boolean startsWith(byte[] bytes, int... signature) {
        if (bytes.length < signature.length) {
            return false;
        }
        for (int i = 0; i < signature.length; i++) {
            if ((bytes[i] & 0xFF) != signature[i]) {
                return false;
            }
        }
        return true;
    }
}
```

Ví dụ yêu cầu Java 17 vì dùng `record`. `Files.readAllBytes(...)` phù hợp với tệp nhỏ hoặc vừa; không nên nạp toàn bộ một tệp rất lớn vào heap. Với tệp lớn, hãy đọc một số byte đầu bằng `InputStream` hoặc `PushbackInputStream`, xác định BOM, rồi chuyển phần còn lại qua `InputStreamReader` với charset đã chọn.

`CodingErrorAction.REPORT` yêu cầu decoder báo lỗi khi gặp dãy byte không hợp lệ hoặc không thể ánh xạ. Điều này giúp phát hiện dữ liệu hỏng thay vì âm thầm thay byte sai bằng ký tự thay thế. Tùy yêu cầu sản phẩm, ứng dụng có thể chọn `REPLACE`, nhưng phải ghi nhận rằng nội dung đã bị thay đổi trong lúc giải mã.

## 5. Các kiểu xuống dòng phổ biến

Ký tự xuống dòng là ký tự điều khiển trong nội dung văn bản. Ba dạng thường gặp:

| Tên | Ký hiệu | Byte trong UTF-8 | Nơi thường gặp |
|---|---|---|---|
| LF | `\n` (U+000A) | `0A` | Linux, macOS hiện đại và nhiều định dạng văn bản |
| CRLF | `\r\n` (U+000D U+000A) | `0D 0A` | Windows |
| CR | `\r` (U+000D) | `0D` | Một số tệp cũ, đặc biệt từ hệ thống Mac cổ điển |

Đây là quy ước phổ biến, không phải bảo đảm rằng mọi tệp trên một hệ điều hành đều dùng cùng kiểu. Tệp có thể được tạo bởi công cụ khác, sao chép từ máy khác hoặc chứa nhiều kiểu xuống dòng trộn lẫn.

Trong UTF-16, ký tự xuống dòng được mã hóa thành nhiều byte theo byte order; vì vậy, bảng byte UTF-8 ở trên không áp dụng trực tiếp cho UTF-16. Hãy giải mã theo charset trước khi phân tích ký tự dòng.

## 6. Java đọc dòng như thế nào?

`BufferedReader.readLine()` nhận biết LF, CRLF và CR. Phương thức trả về nội dung dòng mà không kèm ký tự kết thúc dòng. Khi đã dùng `readLine()`, chương trình không còn biết dòng gốc kết thúc bằng LF hay CRLF.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void printLines(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            System.out.println("Dòng: " + line);
        }
    }
}
```

`Files.readAllLines(path, charset)` cũng trả về danh sách dòng không chứa ký tự kết thúc dòng. `Files.lines(path, charset)` tạo một `Stream<String>`; stream phải được đóng, thường bằng `try-with-resources`:

```java
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    lines.forEach(System.out::println);
}
```

Các API đọc dòng phù hợp khi ứng dụng chỉ cần nội dung từng bản ghi. Nếu cần giữ nguyên định dạng byte, phân biệt CRLF với LF, hoặc biết tệp có kết thúc bằng newline hay không, hãy đọc toàn bộ văn bản hoặc xử lý luồng ký tự mà không loại bỏ terminator.

## 7. Chuẩn hóa line ending khi đọc và ghi

Một kho dữ liệu thường nên chọn một kiểu xuống dòng chuẩn để tránh khác biệt giữa môi trường. Với tệp văn bản cần trao đổi giữa nhiều nền tảng, LF là lựa chọn phổ biến. Khi đọc dữ liệu cũ, có thể chuẩn hóa CRLF và CR thành LF:

```java
static String normalizeLineEndings(String text) {
    return text.replace("\r\n", "\n").replace('\r', '\n');
}
```

Thứ tự thay thế có ý nghĩa. Hãy thay CRLF trước, sau đó mới thay CR đơn. Nếu thay CR trước, một cặp CRLF có thể trở thành hai LF liên tiếp.

Khi ghi, `Files.writeString(...)` ghi đúng các ký tự trong chuỗi theo charset đã chọn; nó không tự chuyển mọi newline sang quy ước của hệ điều hành. `BufferedWriter.newLine()` và `PrintWriter.println(...)` ghi dấu xuống dòng theo quy ước của nền tảng chạy chương trình. Nếu định dạng yêu cầu LF trên mọi hệ điều hành, hãy ghi `\n` tường minh.

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeCanonicalLf(Path path, Iterable<String> lines) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        for (String line : lines) {
            writer.write(line);
            writer.write('\n');
        }
    }
}
```

Ví dụ ghi mỗi phần tử thành một dòng LF và luôn có newline sau dòng cuối. Nếu định dạng yêu cầu không có newline cuối, hoặc chỉ thêm newline khi danh sách không rỗng, hãy thể hiện chính sách đó trong hàm ghi thay vì phụ thuộc vào `newLine()`.

Mỗi phần tử `lines` trong ví dụ cần là một dòng logic không chứa ký tự kết thúc dòng. Nếu phần tử đã chứa `\n` hoặc `\r`, writer vẫn ghi các ký tự đó rồi thêm một LF nữa ở cuối phần tử.

Chuẩn hóa newline có thể làm thay đổi byte của tệp dù nội dung từng dòng không đổi. Không áp dụng tự động với dữ liệu nhị phân, tệp chữ ký số, tệp có checksum trên byte gốc hoặc định dạng mà CR và LF có ý nghĩa riêng.

## 8. Dòng cuối tệp và final newline

Một tệp có thể kết thúc theo hai cách:

```text
Tệp A: alpha LF beta
Tệp B: alpha LF beta LF
```

Ở tệp A, byte cuối cùng thuộc nội dung `beta`. Ở tệp B, sau `beta` còn một ký tự kết thúc dòng. Cả hai có thể tạo ra cùng hai dòng logic khi đọc bằng `BufferedReader.readLine()`, vì phương thức bỏ ký tự kết thúc dòng và trả về `null` khi hết dữ liệu.

Final newline có thể quan trọng khi:

- Nối thêm bản ghi: nếu tệp cũ không có newline cuối, bản ghi mới có thể dính vào cuối dòng trước.
- So sánh phiên bản hoặc tạo patch: công cụ diff thường phân biệt tệp có và không có newline cuối.
- Đọc bởi parser dòng: một số parser chấp nhận dòng cuối không có terminator, số khác yêu cầu delimiter.
- Trao đổi tệp văn bản: nhiều quy ước dự án yêu cầu một newline cuối để công cụ xử lý dòng nhất quán.

Nếu đã đọc toàn bộ văn bản, có thể kiểm tra newline cuối theo các terminator CR/LF:

```java
static boolean hasFinalLineTerminator(String text) {
    if (text.isEmpty()) {
        return false;
    }
    char last = text.charAt(text.length() - 1);
    return last == '\n' || last == '\r';
}
```

Hàm này nhận biết LF, CRLF và CR ở cuối chuỗi sau khi đã giải mã. Nó không xem các ký tự phân dòng Unicode khác như U+2028 là newline của định dạng tệp đang xét; nếu định dạng có hỗ trợ các ký tự đó, cần mở rộng quy tắc.

Để ghi một chuỗi với chính sách final newline rõ ràng:

```java
static String withFinalLf(String text) {
    String normalized = normalizeLineEndings(text);
    if (normalized.isEmpty() || normalized.endsWith("\n")) {
        return normalized;
    }
    return normalized + "\n";
}
```

Hàm trên chuẩn hóa mọi kiểu newline về LF rồi thêm một LF nếu nội dung không rỗng và chưa có newline cuối. Nếu nội dung rỗng, kết quả vẫn là tệp rỗng; nếu nghiệp vụ cần một dòng trống, hãy biểu diễn rõ thành `"\n"`.

## 9. Phát hiện kiểu xuống dòng và tệp trộn lẫn

Khi cần chẩn đoán tệp đến từ hệ thống bên ngoài, có thể đếm các dạng newline sau khi giải mã:

Đoạn mã dùng `record`, nên yêu cầu Java 16 trở lên (Java 17 là một lựa chọn LTS phổ biến).

```java
record LineEndingCounts(int crlf, int lf, int cr) {}

static LineEndingCounts countLineEndings(String text) {
    int crlf = 0;
    int lf = 0;
    int cr = 0;

    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);
        if (current == '\r') {
            if (i + 1 < text.length() && text.charAt(i + 1) == '\n') {
                crlf++;
                i++;
            } else {
                cr++;
            }
        } else if (current == '\n') {
            lf++;
        }
    }

    return new LineEndingCounts(crlf, lf, cr);
}
```

Vòng lặp xử lý CRLF như một terminator duy nhất bằng cách tăng `i` để bỏ qua LF kế tiếp. Nếu kết quả có nhiều hơn một loại newline, tệp đang dùng kiểu trộn lẫn. Ứng dụng có thể từ chối, chuẩn hóa hoặc giữ nguyên theo yêu cầu; đừng âm thầm đổi nếu byte gốc cần được bảo toàn.

Khi định dạng yêu cầu bảo toàn chính xác từng terminator, cần lưu cả nội dung và loại newline của mỗi dòng hoặc xử lý luồng ký tự ở mức thấp hơn `readLine()`. Chỉ lưu danh sách các dòng đã tách sẽ làm mất thông tin này.

## 10. Append bản ghi và newline cuối

Với tệp nhật ký dạng một bản ghi trên mỗi dòng, writer thường thêm newline sau mỗi bản ghi. Tuy nhiên, nếu tệp đã có dữ liệu cũ không có newline cuối, lần append đầu tiên có thể nối bản ghi mới vào cùng dòng.

Một quy trình append an toàn về mặt định dạng cần:

1. Xác định charset của tệp, ví dụ UTF-8.
2. Kiểm tra tệp có tồn tại và byte/ký tự cuối có phải terminator hay không.
3. Nếu tệp có nội dung nhưng không có terminator cuối, ghi một LF trước bản ghi mới.
4. Ghi bản ghi mới và một LF theo định dạng đã chọn.
5. Phối hợp writer nếu nhiều luồng hoặc tiến trình có thể append cùng lúc.

Ví dụ đơn giản dưới đây minh họa phần ghi một bản ghi mới khi ứng dụng đã biết trạng thái newline cuối. Trong ứng dụng thực tế, việc kiểm tra trạng thái và append phải được phối hợp dưới cùng một khóa nếu có nhiều writer:

Ví dụ này dành cho tệp nhật ký có hợp đồng UTF-8 và LF.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendRecord(Path path, String record, boolean needsSeparator)
        throws IOException {
    String prefix = needsSeparator ? "\n" : "";
    Files.writeString(
            path,
            prefix + record + "\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND,
            StandardOpenOption.WRITE);
}
```

Tham số `needsSeparator` phải được tính từ trạng thái tệp đã đọc theo đúng charset và quy tắc newline. Đoạn mã không tự kiểm tra hoặc khóa tệp; hai tiến trình có thể cùng quan sát một trạng thái rồi append cạnh tranh. Với dữ liệu quan trọng, cần `FileLock` hoặc một cơ chế single-writer và phải kiểm thử hành vi trên filesystem triển khai.

Không ghi BOM ở mỗi lần append. BOM chỉ có thể xuất hiện ở đầu toàn bộ tệp; nếu chèn BOM trước mỗi bản ghi, các byte đó sẽ trở thành U+FEFF nằm giữa nội dung và có thể làm hỏng parser.

## 11. Ghi UTF-8 có hoặc không có BOM

`Files.writeString(..., StandardCharsets.UTF_8, ...)` mã hóa chuỗi thành UTF-8 và không tự thêm BOM. Ví dụ ghi tệp UTF-8 không BOM:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeUtf8WithoutBom(Path path, String content) throws IOException {
    Files.writeString(
            path,
            content,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);
}
```

Nếu định dạng yêu cầu UTF-8 BOM, hãy ghi ba byte BOM một lần trước phần nội dung:

```java
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeUtf8WithBom(Path path, String content) throws IOException {
    try (OutputStream output = Files.newOutputStream(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        output.write(new byte[] {(byte) 0xEF, (byte) 0xBB, (byte) 0xBF});
        output.write(content.getBytes(StandardCharsets.UTF_8));
    }
}
```

Hai hàm trên ghi nội dung theo đúng charset và tùy chọn mở tệp, nhưng chưa thực hiện ghi nguyên tử, `fsync`, khóa hoặc kiểm tra toàn vẹn. Với dữ liệu quan trọng, hãy ghi vào tệp tạm trong cùng thư mục, đồng bộ theo yêu cầu, rồi công bố phiên bản bằng quy trình ghi nguyên tử đã thiết kế. Chính sách BOM và newline phải được áp dụng cho nội dung trước khi công bố.

## 12. Tách chuẩn hóa văn bản khỏi lưu trữ byte

Một thiết kế dễ bảo trì có thể chia thành các bước:

```mermaid
flowchart TD
    A[Byte trong tệp] --> B[Nhận diện BOM / chọn charset]
    B --> C[Giải mã byte thành ký tự]
    C --> D[Kiểm tra newline và final newline]
    D --> E[Phân tích bản ghi]
    E --> F[Cập nhật dữ liệu trong ứng dụng]
    F --> G[Chọn charset và chính sách newline]
    G --> H[Mã hóa thành byte]
    H --> I[Ghi tệp theo quy trình persistence]
```

Các bước này có trách nhiệm riêng:

- Nhận diện BOM và charset quyết định byte được giải mã như thế nào.
- Xử lý newline quyết định cách tách hoặc chuẩn hóa dòng.
- Parser quyết định nội dung nào là bản ghi hợp lệ.
- Writer quyết định định dạng byte đầu ra, BOM và newline cuối.
- Persistence quyết định ghi tệp có nguyên tử, đồng bộ và được phối hợp với tiến trình khác hay không.

Không nên để parser tự đoán encoding hoặc để logic nghiệp vụ tự nối separator theo hệ điều hành. Cấu hình định dạng văn bản nên được đặt ở một nơi và dùng chung cho reader lẫn writer.

## 13. Kiểm thử BOM, newline và dòng cuối

Các ca kiểm thử nên bao gồm cả byte đầu vào và kết quả ký tự sau giải mã:

1. Tệp UTF-8 không BOM, có ký tự ASCII và tiếng Việt.
2. Tệp UTF-8 có BOM; xác minh U+FEFF đầu tệp được loại bỏ đúng một lần nếu chính sách yêu cầu.
3. Tệp UTF-16BE và UTF-16LE có BOM; xác minh chọn đúng byte order.
4. Tệp có BOM UTF-32; xác minh reader hỗ trợ rõ ràng hoặc từ chối, không giải mã nhầm thành UTF-16.
5. Tệp chứa byte UTF-8 không hợp lệ; xác minh chính sách REPORT/REPLACE đúng như thiết kế.
6. Tệp dùng LF, CRLF và CR riêng biệt.
7. Tệp trộn nhiều kiểu newline; xác minh chính sách giữ nguyên, chuẩn hóa hoặc từ chối.
8. Tệp rỗng, tệp có một dòng trống, tệp có nhiều dòng và tệp có/không có final newline.
9. Append vào tệp đã có newline cuối và tệp chưa có newline cuối.
10. Ghi UTF-8 có BOM và không BOM; xác minh byte đầu tệp đúng chính sách.
11. Đọc rồi ghi lại dữ liệu; xác minh newline và nội dung có được giữ hoặc chuẩn hóa đúng như hợp đồng định dạng.
12. Nhiều writer cùng append; xác minh bản ghi không bị ghép hoặc xen kẽ ngoài dự kiến.

Khi cần kiểm tra byte chính xác, dùng `Files.readAllBytes(...)` trong test với tệp nhỏ và so sánh byte mong đợi. Khi kiểm tra logic dòng, kiểm tra danh sách bản ghi và trạng thái final newline riêng; hai loại kiểm tra này phát hiện những lỗi khác nhau.

## 14. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| UTF-8 luôn có BOM | BOM UTF-8 là tùy chọn; nhiều tệp UTF-8 không có BOM |
| Chọn `StandardCharsets.UTF_8` sẽ tự bỏ BOM | BOM UTF-8 có thể được giải mã thành U+FEFF đầu chuỗi |
| Không có BOM thì có thể đoán chắc charset | Byte không đủ để xác định đáng tin cậy encoding trong mọi trường hợp |
| `readLine()` giữ nguyên kiểu xuống dòng | Nó bỏ CR, LF hoặc CRLF khi trả nội dung dòng |
| `Files.writeString()` tự thêm newline cuối | Nó ghi đúng chuỗi được truyền vào |
| `BufferedWriter.newLine()` luôn ghi LF | Nó dùng line separator của nền tảng chạy |
| Tệp không có newline cuối là tệp hỏng | Đây là một lựa chọn định dạng; parser phải quy định có chấp nhận hay không |
| Có thể thêm BOM trước mỗi lần append | BOM chỉ thuộc đầu tệp, không thuộc đầu mỗi bản ghi |
| Chuẩn hóa newline không làm thay đổi dữ liệu | Nó thay đổi byte và có thể ảnh hưởng checksum, chữ ký hoặc định dạng nhạy cảm |

## 15. Checklist thiết kế

- [ ] Chọn charset tường minh cho mọi thao tác đọc/ghi văn bản.
- [ ] Quy định tệp có cho phép BOM hay không và xử lý BOM ở đầu tệp.
- [ ] Nếu hỗ trợ nhiều encoding, kiểm tra BOM trước khi giải mã và xử lý UTF-32 trước UTF-16.
- [ ] Không đoán charset khi không có BOM; dùng cấu hình hoặc hợp đồng định dạng.
- [ ] Chọn chính sách lỗi giải mã: REPORT hay REPLACE.
- [ ] Quy định newline chuẩn: LF, CRLF hoặc giữ nguyên dữ liệu gốc.
- [ ] Không dùng `readLine()` nếu cần giữ kiểu terminator ban đầu.
- [ ] Quy định tệp có bắt buộc final newline hay không.
- [ ] Khi append, kiểm tra trạng thái newline cuối và phối hợp writer.
- [ ] Không ghi BOM khi append bản ghi.
- [ ] Tách chuẩn hóa văn bản khỏi ghi nguyên tử, đồng bộ và khóa tệp.
- [ ] Kiểm thử byte thực tế, nội dung dòng và final newline trên các môi trường mục tiêu.

## 16. Tự kiểm tra

1. BOM UTF-8 có những byte nào và vì sao decoder UTF-8 có thể trả về U+FEFF ở đầu chuỗi?
2. Vì sao cần kiểm tra BOM UTF-32 trước UTF-16 khi nhận diện encoding?
3. Khác biệt giữa LF, CRLF và CR là gì?
4. Vì sao `BufferedReader.readLine()` không thể cho biết tệp gốc dùng CRLF hay LF?
5. `Files.writeString()` và `BufferedWriter.newLine()` có hành vi gì khác nhau khi ghi newline?
6. Vì sao hai tệp có cùng các dòng văn bản vẫn có thể khác nhau do final newline?
7. Điều gì có thể xảy ra khi append một bản ghi vào tệp không có newline cuối?
8. Vì sao không nên ghi BOM ở đầu mỗi lần append?

Một định dạng văn bản bền vững cần quy định cả encoding lẫn cách biểu diễn ranh giới dòng. BOM giúp nhận diện một số encoding nhưng phải được xử lý đúng vị trí; LF, CRLF và CR quyết định cách tách dòng; final newline ảnh hưởng đến việc nối và so sánh tệp. Khi reader và writer tuân theo cùng một hợp đồng charset, BOM và newline, dữ liệu có thể được trao đổi và khôi phục nhất quán giữa các môi trường khác nhau.
