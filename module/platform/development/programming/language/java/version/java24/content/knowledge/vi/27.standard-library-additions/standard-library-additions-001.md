# `Reader.of(CharSequence)` và lựa chọn nguồn đọc ký tự

## 1. Điểm mới trong Java 24: đưa `CharSequence` vào luồng đọc ký tự

Các thư viện phân tích văn bản thường nhận một `java.io.Reader` để đọc từng phần dữ liệu: parser JSON/XML/CSV, bộ phân tích cú pháp, template engine, công cụ chuyển đổi, bộ lọc hoặc API đọc cấu hình. Trong khi đó, dữ liệu đã có sẵn trong bộ nhớ đôi khi là `String`, `StringBuilder`, `StringBuffer` hoặc `CharBuffer` — tất cả đều là các triển khai của `CharSequence`.

Từ **Java 24**, `java.io.Reader` bổ sung phương thức factory:

```java
public static Reader of(CharSequence cs)
```

Nó tạo một `Reader` bắt đầu đọc từ ký tự đầu tiên của `CharSequence` đã cho. Thay vì phải chuyển một `StringBuilder` thành `String` rồi tạo `StringReader`, ứng dụng có thể dùng:

```java
StringBuilder text = new StringBuilder("Xin chào Java");
try (Reader source = Reader.of(text)) {
    // Chuyển source cho parser nhận java.io.Reader
}
```

Đây là bài học **“Reader.of(CharSequence) và lựa chọn nguồn đọc ký tự”** thuộc chương **Bổ sung thư viện chuẩn** của module **JAVA_VERSION_JAVA24**. Trọng tâm không chỉ là cú pháp mới, mà là quyết định **nguồn dữ liệu đang là ký tự hay byte, có thể thay đổi hay không, ai đóng Reader và liệu cần buffer/giải mã hay không**.

> **Trạng thái hiện hành (29/11/2026):** `Reader.of(CharSequence)` là **API chuẩn từ Java 24**, theo thay đổi **JDK-8341566**; vẫn được hỗ trợ trong **JDK 25, 26 và 27**. Không cần `--enable-preview`, không cần `--add-modules` riêng vì `java.io` nằm trong `java.base`. Trên **JDK 25+**, `Reader` còn có `readAllAsString()` và `readAllLines()`; **hai phương thức đó không tồn tại trên Java 24**. Bài này dùng những thao tác tương thích Java 24 và chỉ nêu API mới hơn khi có lợi cho quyết định nâng cấp.

**Kết quả mong đợi:** biết khi nào dùng `Reader.of`, `StringReader`, `CharArrayReader`, `Files.newBufferedReader`, `InputStreamReader` hoặc `Reader.nullReader`; nắm `mark/reset`, EOF, mã hóa ký tự, tính mutable của `CharSequence` và cách dùng `try-with-resources`.

Nguồn xác minh: [Oracle JDK 24 — Reader](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/Reader.html), [JDK 24 Release Notes — JDK-8341566](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 27 — Reader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Reader.html).

## 2. Phân biệt nguồn **ký tự** với nguồn **byte**

`CharSequence` định nghĩa một dãy các giá trị `char` (các **UTF-16 code units**) đã nằm trong bộ nhớ JVM. `Reader.of` **không** nhận `byte[]`, không mở file và **không giải mã UTF-8**.

```mermaid
flowchart TD
    A{Dữ liệu hiện ở dạng nào?}
    A -->|CharSequence: String / StringBuilder / CharBuffer| B[Reader.of]
    A -->|char array| C[CharArrayReader]
    A -->|File văn bản| D[Files.newBufferedReader UTF-8]
    A -->|InputStream / socket / byte array| E[InputStreamReader + Charset]
    A -->|String và API cũ yêu cầu StringReader| F[StringReader]
    A -->|Cố ý nguồn ký tự rỗng| G[Reader.nullReader]
    B --> H[Reader consumer / parser]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
```

**Một quy tắc quan trọng:** chuyển từ bytes thành characters phải qua **charset decoding**, ví dụ UTF-8. Chuyển từ một `CharSequence` sang `Reader` chỉ thay đổi **cách truy cập dữ liệu đã là characters**. Nếu nhận byte UTF-8 từ network hoặc file mà đi thẳng vào `Reader.of(new String(bytes))`, bạn đã giải mã bằng **charset mặc định**, có thể khác yêu cầu giao thức; nên chỉ định charset tường minh.

| Nguồn dữ liệu thật | API khuyến nghị | Có giải mã bytes thành characters? |
| --- | --- | --- |
| `String` đã có sẵn | `Reader.of(string)` | **Không**, vì nguồn đã là ký tự |
| `StringBuilder` / `StringBuffer` không thay đổi trong lúc đọc | `Reader.of(builder)` | Không; không cần gọi `toString()` tại điểm tạo reader |
| `CharBuffer` được giữ ổn định | `Reader.of(charBuffer)` | Không; đọc phần `CharSequence` mà buffer biểu diễn |
| Mảng `char[]` hoặc vùng con của mảng | `new CharArrayReader(array, offset, length)` | Không; đọc trực tiếp ký tự có sẵn |
| File văn bản có charset rõ ràng | `Files.newBufferedReader(path, UTF_8)` | **Có**, giải mã dữ liệu file |
| `InputStream` của socket/HTTP/file/`byte[]` | `new InputStreamReader(stream, UTF_8)` | **Có**, chuyển bytes thành ký tự |
| Nguồn `String` cho code cũ hoặc phải tương thích JDK trước 24 | `new StringReader(string)` | Không |
| Ý định kiểm thử với nguồn trống | `Reader.nullReader()` | Không; EOF ngay từ đầu |

## 3. Hợp đồng API của `Reader.of`: cần nhớ trước khi dùng

Oracle Javadoc của **Java 24** quy định rõ:

1. **Tham số:** `Reader.of(cs)` nhận `CharSequence` không `null`; nếu `cs == null` thì ném **`NullPointerException`**.
2. **Vị trí ban đầu:** reader ở **đầu** dãy ký tự tương ứng với `cs` tại lúc bắt đầu đọc.
3. **`mark` và `reset`:** reader được tạo **hỗ trợ cả hai thao tác**, nên `markSupported()` trả `true`.
4. **Đọc tới cuối:** `read()`/`read(char[])` tuân theo hợp đồng của `Reader`, báo `-1` khi không còn ký tự (trừ trường hợp đọc mảng độ dài 0, kết quả là `0`).
5. **Đóng reader:** `close()` kết thúc việc sử dụng; tiếp tục `read` sau khi đóng sẽ bị từ chối bằng **`IOException`** theo hợp đồng `Reader`.
6. **Không thread-safe:** reader trả về **không an toàn khi nhiều luồng cùng thao tác**; nếu bắt buộc chia sẻ, bên gọi phải có cơ chế đồng bộ thích hợp.
7. **Không được thay đổi nguồn khi reader còn mở:** nếu `CharSequence` thay đổi (chẳng hạn tăng/giảm `length()`), **hành vi không được xác định**. Không dựa vào việc reader “thấy” phần append mới.

Điểm 6 và 7 là **hai vấn đề khác nhau**:

- **Cùng reader nhiều threads**: trạng thái vị trí đọc/mark/reset có thể tranh chấp, dù nguồn là `String` bất biến.
- **Nguồn mutable bị sửa khi reader đang mở**: kết quả không được đặc tả **ngay cả chỉ có một thread**, nếu code của thread đó append/replace builder trước khi đọc xong.

Vì vậy **mẫu an toàn nhất** là **một reader cho một lần đọc**, với một `CharSequence` không đổi trong toàn bộ vòng đời reader. Với dữ liệu bắt buộc phải được snapshot, tạo một `String` độc lập **trước** khi gọi `Reader.of`.

### 3.1. `Reader.of` không phải alias cho `Reader.nullReader`

```java
Reader.of("");                  // Reader đọc 0 ký tự, có hỗ trợ mark/reset
Reader.nullReader();            // Reader rỗng, KHÔNG hỗ trợ mark/reset
Reader.of(null);                // Ném NullPointerException
```

Đừng thay `null` của request bằng `Reader.nullReader()` một cách tự động: `null` có thể biểu thị **thiếu dữ liệu bắt buộc**, còn chuỗi rỗng biểu thị **dữ liệu hợp lệ nhưng không có ký tự**. Hai trạng thái có ý nghĩa nghiệp vụ khác nhau.

## 4. Thực hành Java 24: đọc `StringBuilder` với `mark/reset` và `transferTo`

Ví dụ này chạy bằng **JDK 24** mà không cần tính năng preview, chứng minh factory đọc trực tiếp một `StringBuilder`, có thể đánh dấu vị trí rồi quay lại, và sao chép **các ký tự còn lại** sang `Writer`.

Tạo file `ReaderOfBasics24.java`:

```java
import java.io.IOException;
import java.io.Reader;
import java.io.StringWriter;

public class ReaderOfBasics24 {
    public static void main(String[] args) throws IOException {
        StringBuilder generated = new StringBuilder("Ada\nLinh\n");

        // Không sửa generated khi reader còn mở.
        try (Reader source = Reader.of(generated)) {
            System.out.println("markSupported=" + source.markSupported());
            source.mark(100);

            char[] first = new char[3];
            int count = source.read(first, 0, first.length);
            System.out.println("first=" + new String(first, 0, count));

            source.reset(); // Quay lại vị trí đánh dấu lúc đầu.
            StringWriter sink = new StringWriter();
            long chars = source.transferTo(sink);

            System.out.println("chars=" + chars);
            System.out.println("text=" + sink.toString().replace("\n", "|"));
        }

        Reader closed = Reader.of("x");
        closed.close();
        try {
            closed.read();
            throw new AssertionError("Expected IOException after close");
        } catch (IOException expected) {
            System.out.println("closed=IOException");
        }
    }
}
```

Biên dịch và chạy:

```bash
java --version
javac --version
javac --release 24 ReaderOfBasics24.java
java ReaderOfBasics24
```

Kết quả mong đợi:

```text
markSupported=true
first=Ada
chars=9
text=Ada|Linh|
closed=IOException
```

**Tại sao `chars == 9`?** Nguồn có 3 ký tự `Ada` + 1 newline + 4 ký tự `Linh` + 1 newline. `reset()` đưa reader về đầu trước khi gọi `transferTo`. Nếu bỏ `reset`, dữ liệu đã đọc qua 3 ký tự đầu sẽ không được `transferTo` sao chép lại, vì `transferTo` đọc từ **vị trí hiện tại** cho đến EOF.

**Quyền sở hữu tài nguyên:** `Reader.of` đọc từ bộ nhớ, không có file descriptor để giải phóng như `Files.newBufferedReader`. Nhưng `Reader` vẫn là `Closeable` và nên tuân thủ hợp đồng lifecycle; `try-with-resources` giúp code không phụ thuộc vào chuyện nguồn là memory hay file khi refactor.

## 5. Chọn `Reader.of` hay `StringReader`?

`StringReader` vẫn là một lớp API **hợp lệ và được hỗ trợ**. Java 24 **không deprecate** hay xóa nó. Khác biệt chính:

| Khía cạnh | `Reader.of(CharSequence)` | `new StringReader(String)` |
| --- | --- | --- |
| Có từ JDK | **24** | **1.1**, vẫn dùng tốt trên JDK mới |
| Đầu vào | Bất kỳ `CharSequence` phù hợp | Chỉ `String` |
| Nếu nguồn là `StringBuilder` | Gọi trực tiếp `Reader.of(builder)` | Phải tạo `String` trước: `new StringReader(builder.toString())` |
| Snapshot của mutable source | **Không được tự giả định**; phải cố định hoặc chụp trước | `String` được tạo từ `builder.toString()` là một snapshot về giá trị |
| `mark/reset` | Có | Có |
| Thread-safety | Javadoc **nói rõ không thread-safe** | Implementation có đồng bộ thao tác; việc chia một reader vẫn làm vị trí/mark dùng chung |
| Hiệu suất | Có thể tránh conversion/synchronization trong **một số trường hợp** | Có thể có chi phí thêm khi đầu vào chưa là `String` |
| Mã tương thích JDK 17/21 | **Không** | **Có** |

Oracle JDK 24 release notes ghi `Reader.of` **có thể hiệu quả hơn `StringReader` trong một số trường hợp**, do tránh việc chuyển thành `String` và overhead đồng bộ. Đó **không phải cam kết** nhanh hơn với mọi `CharSequence` hoặc mọi parser. Với nguồn đã là `String`, sự khác biệt có thể không đáng kể; muốn tối ưu cần benchmark trên workload và JDK thật.

### 5.1. Một lựa chọn rõ ràng về mutable input

```java
StringBuilder builder = new StringBuilder("order:42");

// Được: builder không thay đổi cho tới khi reader đóng.
try (Reader reader = Reader.of(builder)) {
    // parser(reader)
}

// Được: chụp snapshot trước khi đưa cho thành phần có vòng đời riêng.
String snapshot = builder.toString();
try (Reader reader = Reader.of(snapshot)) {
    // parser(reader)
}

// Cũng được: giao diện cũ chỉ nhận String.
try (Reader reader = new java.io.StringReader(snapshot)) {
    // parser(reader)
}
```

**Không nên**:

```java
StringBuilder builder = new StringBuilder("abc");
Reader reader = Reader.of(builder);
builder.append("def"); // CharSequence thay đổi khi reader đang mở: undefined!
// Đừng dựa vào reader để đọc "abcdef" theo bất cứ quy tắc nào.
reader.close();
```

Chữ **undefined** ở đây nghĩa là Java **không cam kết hành vi** cho trường hợp thay đổi nguồn, không phải “hệ thống nhất định ném exception”. Test tình cờ chạy đúng trên một bản JVM không biến nó thành một hợp đồng lâu dài.

## 6. `CharBuffer`: lưu ý đặc biệt về `position` và `limit`

`CharBuffer` cũng triển khai `CharSequence`; tuy nhiên, cách `charAt(int)` và `length()` hoạt động **phụ thuộc vào vùng từ `position()` đến `limit()`**. Vì vậy, với `Reader.of(buffer)`, bạn cần hiểu **view hiện tại của buffer** trước khi đọc.

Ví dụ có thể chạy ở Java 24:

```java
import java.io.Reader;
import java.io.StringWriter;
import java.nio.CharBuffer;

public class CharBufferWindow24 {
    public static void main(String[] args) throws Exception {
        CharBuffer buffer = CharBuffer.wrap("prefix:payload");
        buffer.position(7); // Sau "prefix:".

        try (Reader source = Reader.of(buffer)) {
            StringWriter out = new StringWriter();
            source.transferTo(out);
            System.out.println(out); // payload
        }
    }
}
```

```bash
javac --release 24 CharBufferWindow24.java
java CharBufferWindow24
```

Không gọi `buffer.clear()`, `buffer.flip()`, `buffer.position(...)` hoặc `buffer.limit(...)` **trong thời gian reader còn mở**; những thay đổi này làm `CharSequence` được nhìn qua buffer thay đổi. Với `CharBuffer` có thể được thread khác thay đổi nội dung, hãy tạo snapshot `buffer.toString()` trước khi đưa vào `Reader.of`.

**Một nuance:** `buffer.asReadOnlyBuffer()` ngăn viết dữ liệu qua view đó, nhưng vẫn có thể điều chỉnh `position/limit` của view và underlying shared storage có thể đổi qua đối tượng khác. Đừng nhầm **read-only view** với **immutable snapshot**.

## 7. `CharArrayReader`: nguồn đã là `char[]`

Khi parser đã có mảng các giá trị `char` hoặc cần đọc một **đoạn cụ thể** của mảng, `CharArrayReader` là cách biểu đạt trực tiếp:

```java
char[] chars = "prefix:đáp án".toCharArray();
try (Reader source = new java.io.CharArrayReader(chars, 7, chars.length - 7)) {
    // source chỉ đọc phần sau "prefix:".
}
```

Theo [Javadoc CharArrayReader JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/CharArrayReader.html), constructor nhận **mảng không copy**, có thể chỉ rõ `offset` và `length`. Nó cũng hỗ trợ `mark/reset`. Đừng dùng `Reader.of(new String(chars))` nếu chỉ cần wrap một mảng đã có, vì việc tạo `String` trung gian không cần thiết.

**Tránh chỉnh sửa mảng đang được reader dùng**, nhất là khi có nhiều threads. Nếu cần snapshot ổn định, tạo một bản sao trước; nếu cần đọc **bytes**, đừng dùng `CharArrayReader` vì byte và char không cùng loại dữ liệu.

## 8. Từ bytes và files thành ký tự: cần charset rõ ràng

Một file UTF-8 chứa dữ liệu ở dạng **bytes**. `Reader.of` không tự mở file và không giải mã. Hai cách phổ biến trên Java 24 là:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// Trường hợp 1: file có đường dẫn; có buffer và giải mã UTF-8.
try (Reader source =
        Files.newBufferedReader(Path.of("config.txt"), StandardCharsets.UTF_8)) {
    // parser(source)
}

// Trường hợp 2: đã có InputStream (HTTP body, socket, resource…).
try (InputStream bytes = Files.newInputStream(Path.of("config.txt"));
     Reader source = new InputStreamReader(bytes, StandardCharsets.UTF_8)) {
    // parser(source)
}
```

**Hai ví dụ này cần có file `config.txt` thật**; đây là snippet minh họa lựa chọn API, không phải một chương trình sẽ chạy thành công nếu file chưa tồn tại. Trong trường hợp thứ hai, có thể bọc thêm `BufferedReader` nếu đọc nhiều lần hoặc theo dòng.

Sự khác nhau giữa **characters** và **bytes** rất rõ trong văn bản tiếng Việt:

```java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;

String value = "Tiếng Việt";
byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);

try (Reader fromChars = Reader.of(value);
     Reader fromBytes = new InputStreamReader(
             new ByteArrayInputStream(utf8), StandardCharsets.UTF_8)) {
    // Hai reader tạo được nội dung ký tự tương đương,
    // nhưng chỉ fromBytes thực hiện giải mã UTF-8.
}
```

Chọn `StandardCharsets.UTF_8` hoặc charset do giao thức/file format định nghĩa. **Không** dùng `new String(bytes)` mà không nói charset trong code xử lý dữ liệu trao đổi, rồi cho rằng `Reader.of` giải quyết được lỗi ký tự.

## 9. Ví dụ pipeline dùng chung một parser cho memory, bytes và file

Một ích lợi kiến trúc của `Reader` là **parser không cần biết nguồn gốc dữ liệu**. Hàm dưới chỉ cần một `Reader` và đóng reader đó sau khi xử lý; các nguồn in-memory, byte stream và file đều dùng cùng hàm.

Tạo file `ReaderSources24.java`:

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.CharArrayReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReaderSources24 {
    // Hợp đồng ownership: hàm NHẬN quyền đóng Reader được truyền vào.
    static long countNonBlankLines(Reader source) throws IOException {
        try (BufferedReader lines = new BufferedReader(source)) {
            long count = 0;
            String line;
            while ((line = lines.readLine()) != null) {
                if (!line.isBlank()) {
                    count++;
                }
            }
            return count;
        }
    }

    public static void main(String[] args) throws IOException {
        StringBuilder built = new StringBuilder("alpha\n\nbeta\n");
        System.out.println("memory=" +
                countNonBlankLines(Reader.of(built)));

        byte[] data = "gamma\n\ndelta\n"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("bytes=" +
                countNonBlankLines(new InputStreamReader(
                        new ByteArrayInputStream(data),
                        StandardCharsets.UTF_8)));

        char[] chars = "one\n\ntwo\n".toCharArray();
        System.out.println("array=" +
                countNonBlankLines(new CharArrayReader(chars)));

        if (args.length > 0) {
            System.out.println("file=" +
                    countNonBlankLines(Files.newBufferedReader(
                            Path.of(args[0]), StandardCharsets.UTF_8)));
        }
    }
}
```

Trên Java 24:

```bash
javac --release 24 ReaderSources24.java
java ReaderSources24
```

Kết quả khi **không truyền đường dẫn file**:

```text
memory=2
bytes=2
array=2
```

Muốn kiểm tra file thực tế, chạy `java ReaderSources24 /path/to/config.txt`, với file UTF-8 có sẵn. Ví dụ không tự tạo hay sửa file để tránh side effects.

**Thiết kế API rõ ràng:** `countNonBlankLines` **đóng** reader do caller truyền vào; điều đó đúng nếu hợp đồng công khai nêu “ownership được chuyển cho hàm”. Một API khác có thể chọn **không đóng reader do caller sở hữu**; khi đó caller phải quản lý `try-with-resources` ở bên ngoài. Không tạo thư viện gây bất ngờ bằng cách đôi khi đóng, đôi khi không đóng tùy loại nguồn.

**Bộ đệm:** `new BufferedReader(source)` giúp đọc theo dòng và giảm chi phí cho nguồn file/network. Với input nhỏ đã có sẵn trong `String`, thêm buffer chưa chắc cải thiện hiệu năng. Đo thực tế nếu đường đọc nằm trong hot path.

## 10. Các thao tác `Reader` nên hiểu rõ

| API | Ý nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `read()` | Đọc một đơn vị `char`; trả giá trị `0..65535` hoặc `-1` khi EOF | Ép sang `char` trước khi kiểm tra `-1`, làm mất tín hiệu EOF |
| `read(char[], off, len)` | Đọc tối đa `len` ký tự vào mảng | Giả định một lần gọi luôn điền đầy mảng; phải xử lý số ký tự thực tế đã đọc |
| `mark(int)` / `reset()` | Đánh dấu rồi trở lại vị trí; `Reader.of` hỗ trợ | Gọi trên mọi loại reader mà không kiểm tra `markSupported()` |
| `skip(n)` | Bỏ qua một số ký tự còn lại | Giả định lúc nào cũng bỏ qua chính xác `n`, không kiểm tra giá trị trả về |
| `transferTo(Writer)` | Chép **các ký tự còn lại** từ vị trí hiện tại tới writer | Tưởng rằng phương thức tự đóng cả reader và writer |
| `close()` | Kết thúc lifecycle reader | Tiếp tục đọc sau khi close, bỏ qua `IOException` |
| `ready()` | Cho biết liệu lần đọc tiếp theo được bảo đảm không chờ input | Dùng `ready()==false` làm tín hiệu EOF; điều đó **không đúng** |
| `BufferedReader.readLine()` | Đọc một dòng, không gồm line terminator | Quên mất ký tự xuống dòng nếu cần giữ nguyên nội dung |

Với `Reader.of`, `mark/reset` đặc biệt tiện nếu parser cần **nhìn trước một đoạn rồi đọc lại**. Nhưng trong parser streaming của dữ liệu lớn, việc hỗ trợ mark/reset **không đồng nghĩa** rằng nên đọc toàn bộ vào bộ nhớ hoặc gọi `reset` vô hạn. Nếu quấn nó bằng `BufferedReader`, cũng phải tuân theo **hợp đồng mark/read-ahead của wrapper**.

### 10.1. EOF khác với ký tự NUL

`read()` trả **`int`**, không phải `char`, vì cần biểu thị `-1`:

```java
try (Reader source = Reader.of("A")) {
    int first = source.read();  // 65, tương ứng 'A'
    int end = source.read();    // -1, EOF
    System.out.println(first + "," + end);
}
```

Một ký tự `'\u0000'` hợp lệ có giá trị **0**, **khác** `-1`. Đừng dùng điều kiện `while ((char) reader.read() != 0)` để đọc cho tới EOF.

### 10.2. Số `char` không luôn bằng số ký tự Unicode theo cảm nhận

`CharSequence` được đánh chỉ mục bằng **UTF-16 code units**. Một code point nằm ngoài Basic Multilingual Plane như một số emoji được biểu diễn bằng **hai `char` (surrogate pair)**.

```java
String value = "A😀B";
System.out.println(value.length());  // 4 UTF-16 code units
System.out.println(value.codePointCount(0, value.length())); // 3 code points
```

Nếu dùng `Reader.of(value)` rồi đếm `read()`, kết quả sẽ là **4 đơn vị `char`**, không phải 3 Unicode code points hoặc 3 grapheme clusters. Với parser Unicode cần xử lý cặp surrogate và normalization/grapheme boundaries đúng yêu cầu. API `Reader.of` **không tự chuyển** UTF-16 thành UTF-8 bytes và không tự tách grapheme clusters.

## 11. Tính đồng thời, khả năng biến đổi dữ liệu và vòng đời

### 11.1. Không chia sẻ một `Reader.of` giữa các request

Một `Reader` có **trạng thái con trỏ đọc**. Cho hai requests cùng gọi `read`/`reset` trên cùng reader mà không đồng bộ có thể khiến chúng đọc xen kẽ, sai kết quả hoặc làm rối mark. Javadoc `Reader.of` nói rõ **không thread-safe**.

**Lựa chọn thông thường:** một request → một `Reader.of(immutableText)` → một parser. Nếu cần nhiều consumer cùng đọc một `String` bất biến, **tạo reader riêng cho từng consumer**:

```java
String text = "stable input";
try (Reader first = Reader.of(text);
     Reader second = Reader.of(text)) {
    // first và second có trạng thái đọc riêng;
    // không share cùng một Reader.
}
```

**Đặc biệt với virtual threads:** việc một luồng là virtual thread không tự làm `Reader.of` thread-safe. Tránh giữ reader như một singleton trong dependency injection rồi sử dụng cho hàng nghìn request.

### 11.2. `StringBuffer` có synchronized methods nhưng nguồn vẫn mutable

Ngay cả khi phương thức của `StringBuffer` có đồng bộ nội bộ, **thay đổi giá trị hoặc độ dài của nó khi `Reader.of` đang mở** vẫn nằm ngoài hợp đồng được Javadoc bảo đảm. Sự hiện diện của một lock trong nguồn **không biến kết quả `Reader.of` thành snapshot nhất quán**. Hãy chụp `buffer.toString()` nếu dữ liệu còn được sửa trong luồng khác; việc chụp snapshot cần có đồng bộ thích hợp với bên viết để kết quả là một trạng thái đã hoàn tất.

### 11.3. Reader trong bộ nhớ không có nghĩa được phép giữ vô hạn

`Reader.of(cs)` nhận `cs` và sử dụng nó trong suốt vòng đời reader; do đó reader có thể khiến một `StringBuilder`/`CharBuffer` hoặc backing storage lớn vẫn được giữ trong bộ nhớ. Không giữ reader lâu hơn thời gian parse, không lưu mọi reader đã dùng trong cache và không log toàn bộ nội dung nhạy cảm chỉ để debug.

`Reader.of` cũng không áp đặt giới hạn độ dài đầu vào. Nếu parser xử lý dữ liệu do người dùng cung cấp, hãy **đặt giới hạn độ dài/bytes, số dòng, độ sâu nesting và thời gian xử lý** ở tầng giao thức/parser. Dữ liệu ở dạng `CharSequence` vẫn có thể gây DoS nếu quá lớn hoặc bị parser xử lý không có giới hạn.

## 12. Chọn API ở Java 24, Java 25 và JDK hiện nay

| Nhu cầu | Dùng ở Java 24 | Có thể dùng ở JDK 25–27 |
| --- | --- | --- |
| Tạo reader từ `CharSequence` | **`Reader.of(cs)`** | **Giữ nguyên**, vẫn là lựa chọn chuẩn |
| Đọc toàn bộ phần còn lại thành `String` | `StringWriter out = new StringWriter(); reader.transferTo(out); out.toString();` | `reader.readAllAsString()` (**có từ Java 25**) |
| Đọc toàn bộ các dòng thành `List<String>` | `new BufferedReader(reader).lines().toList()`, lưu ý quản lý reader và exception streaming | `reader.readAllLines()` (**có từ Java 25**, trả danh sách không sửa được) |
| Đọc lần lượt từng dòng mà không giữ tất cả | `new BufferedReader(reader).readLine()` trong vòng lặp | **Vẫn nên dùng** khi input lớn |
| Đọc file thành dòng/chars | `Files.newBufferedReader(path, UTF_8)` | **Giữ nguyên** |
| Dữ liệu là `byte[]` | `new InputStreamReader(new ByteArrayInputStream(bytes), UTF_8)` | **Giữ nguyên** |

**Cập nhật quan trọng theo `SPECIAL_NOTE`:** Các API Java 24 trong bảng **vẫn còn áp dụng**. Không nên trình bày `Reader.readAllAsString` và `readAllLines` như những API đã có trong Java 24, cũng không cần giữ cách workaround `transferTo` nếu dự án đã chuẩn hóa JDK 25+ và thực sự muốn đọc toàn bộ dữ liệu nhỏ. Tuy nhiên, đọc tất cả nội dung vào bộ nhớ **không thích hợp với nguồn lớn hoặc kích thước chưa tin cậy**, dù API mới có cú pháp ngắn hơn.

Ví dụ trên **JDK 25+**:

```java
try (Reader reader = Reader.of("red\ngreen\n")) {
    System.out.println(reader.readAllLines()); // [red, green]
}

try (Reader reader = Reader.of("Hello")) {
    System.out.println(reader.readAllAsString()); // Hello
}
```

**Không** biên dịch đoạn trên bằng `javac --release 24`, vì `Reader.readAllLines` và `readAllAsString` được thêm **sau Java 24**. Code Java 24 trong các mục trước không cần những API này.

## 13. Hiệu năng: nên benchmark điều gì?

Mục tiêu của `Reader.of` không phải tối ưu mọi luồng ký tự, mà là **mở một con đường trực tiếp từ `CharSequence` sang `Reader`**. Oracle JDK 24 release notes lưu ý khả năng tránh hai chi phí của `StringReader` trong một số tình huống: **chuyển `StringBuilder` sang `String`** và overhead **synchronization** của lớp đọc cũ.

Thí nghiệm benchmark có ý nghĩa nên phân biệt:

1. **Nguồn là `String`:** `Reader.of(str)` so với `new StringReader(str)` — không có conversion `StringBuilder.toString()` ở cả hai bên.
2. **Nguồn là `StringBuilder`:** `Reader.of(builder)` so với `new StringReader(builder.toString())` — đo rõ **chi phí snapshot `String`** và quyền sở hữu mutable data.
3. **Nguồn là `CharBuffer`:** so sánh sử dụng view trực tiếp với `buffer.toString()`; chú ý view có `position/limit`, còn snapshot giữ nội dung ổn định.
4. **Kích thước input:** nhiều chuỗi rất nhỏ, chuỗi dài, parser phức tạp; microbenchmark của factory có thể không dự đoán tổng thời gian parser.
5. **Concurrency:** mỗi request dùng reader riêng; **đừng benchmark bằng cách chia sẻ một reader giữa nhiều threads** nếu pattern đó không được API hỗ trợ.

Đo bằng **JMH** hoặc công cụ có warmup, kiểm soát JVM/GC, đo **throughput, allocation bytes/op, p95 nếu thích hợp**, và kiểm tra kết quả đọc thực sự giống nhau. Không cố kết luận `Reader.of` luôn nhanh hơn một tỷ lệ cố định; có thể lợi ích nhỏ hoặc bị che lấp hoàn toàn bởi parser/network.

**Một đánh đổi chính đáng:** Nếu dữ liệu có thể thay đổi sau khi được truyền cho parser async, việc gọi `toString()` để chụp snapshot có chi phí nhưng đem lại **tính đúng đắn**. Không loại bỏ snapshot chỉ để giảm allocation mà vi phạm hợp đồng `Reader.of`.

## 14. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| `cannot find symbol: Reader.of` | Biên dịch với `--release 21` hoặc JDK trước 24 | Dùng JDK/toolchain 24+ hoặc `StringReader` khi phải giữ compatibility |
| `Reader.of(null)` ném `NullPointerException` | Factory không chấp nhận `null` | Kiểm tra input; quyết định rõ “thiếu” hay “rỗng” |
| Đọc từ `StringBuilder` nhưng mất/thừa ký tự khó hiểu | `CharSequence` bị sửa khi reader còn mở | Không mutate, hoặc chụp `String` snapshot trước |
| `Reader.of(CharBuffer)` đọc không đúng đoạn mong đợi | `CharBuffer.position/limit` khác suy nghĩ | Kiểm tra view trước khi mở; không thay đổi nó trong thời gian đọc |
| Hai threads đọc cùng reader và kết quả xen kẽ | Reader trả về không thread-safe | Tạo reader riêng hoặc đồng bộ thích hợp |
| `IOException: Stream closed` | Đã `close` reader nhưng vẫn gọi `read` | Quản lý ownership/try-with-resources |
| Đọc mảng độ dài 0 trả `0` rồi vòng lặp bị treo | Nhầm `0` với EOF; `-1` mới là EOF | Sử dụng buffer có kích thước dương, kiểm tra return value |
| `transferTo` chỉ sao chép phần đuôi | Đã đọc một đoạn trước đó | Gọi `reset` khi đúng hợp đồng, hoặc tạo reader mới |
| File UTF-8 thành ký tự lỗi | Đọc bytes với charset sai | `Files.newBufferedReader(path, UTF_8)` hoặc `InputStreamReader(stream, UTF_8)` |
| `Reader.of(byte[])` không compile | `byte[]` **không** triển khai `CharSequence` | Dùng `ByteArrayInputStream` + `InputStreamReader` với charset |
| `readAllAsString()` hoặc `readAllLines()` không compile trên Java 24 | **Đó là API bổ sung từ JDK 25** | Với Java 24 dùng `transferTo(StringWriter)` hoặc `BufferedReader.readLine` |
| `read()` cho emoji thành hai đơn vị | Reader đọc UTF-16 code units | Ghép surrogate pairs hoặc dùng code-point-aware xử lý phù hợp |
| Parser dùng `ready()==false` để kết thúc | `ready` không phải EOF indicator | Đọc tới khi `read()==-1` |
| Dữ liệu lớn gây OOM khi dùng `readAllAsString` | Đọc toàn bộ nguồn chưa giới hạn vào bộ nhớ | Streaming, đặt giới hạn kích thước và parser limits |
| Đổi `StringReader` thành `Reader.of` nhưng performance không cải thiện | Nút thắt ở parser/GC/IO hoặc nguồn vốn là `String` | Benchmark đúng workload, không đổi code chỉ vì API mới hơn |

## 15. Checklist quyết định trước khi đưa vào ứng dụng

1. **Xác nhận JDK:** `Reader.of` có từ **JDK 24**, ổn định đến JDK 27, không cần preview.
2. **Phân loại nguồn:** `CharSequence` → `Reader.of`; `char[]` → `CharArrayReader`; file → `Files.newBufferedReader`; bytes → `InputStreamReader` với charset.
3. **Giữ mutable source ổn định:** không sửa `StringBuilder/StringBuffer/CharBuffer` khi reader đang mở; snapshot thành `String` nếu producer còn ghi.
4. **Không chia sẻ reader không an toàn:** một consumer/thread có reader riêng; hiểu lifecycle khi chạy virtual threads.
5. **Kiểm soát ownership:** ai tạo, ai đóng; dùng `try-with-resources` hoặc hợp đồng rõ ràng trong parser.
6. **Hiểu các hợp đồng:** `mark/reset` có, `-1` là EOF, `transferTo` từ vị trí hiện tại; không dùng `ready()` làm EOF.
7. **Hiểu Unicode:** `read()` trả **UTF-16 code unit**, không tự biểu diễn trọn một Unicode code point hoặc grapheme cluster.
8. **Không bỏ charset:** `Reader.of` không chuyển từ bytes; chọn UTF-8 hoặc charset của giao thức một cách tường minh.
9. **Phân biệt API theo phiên bản:** `readAllAsString/readAllLines` có từ **Java 25**, không dùng trong ví dụ cần `--release 24`.
10. **Bảo vệ tài nguyên:** giới hạn kích thước input khi đến từ người dùng, tránh giữ reader/reference tới buffer lớn quá lâu.
11. **Chọn theo nhu cầu thay vì “mới nhất”:** `StringReader` không bị loại bỏ và vẫn phù hợp khi nguồn đã là `String` hoặc target là JDK cũ.
12. **Benchmark trước khi đổi hot path:** so allocation/throughput của đúng workload, không cam kết `Reader.of` luôn thắng.

## 16. Tài liệu chính thức và tham khảo cập nhật

1. [Oracle Java 24 — `java.io.Reader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/Reader.html): `of(CharSequence)` từ Java 24, `mark/reset`, null input, cảnh báo concurrent và mutable sequence.
2. [Oracle JDK 24 Consolidated Release Notes — New Reader.of(CharSequence) Method, JDK-8341566](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): bổ sung factory method và nhận định hiệu năng so với `StringReader` trong một số trường hợp.
3. [Oracle Java 27 — `Reader` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Reader.html): xác minh `Reader.of` còn áp dụng, `readAllAsString/readAllLines` có `Since: 25`.
4. [Oracle Java 24 — `StringReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/StringReader.html): lớp `StringReader` tiếp tục được hỗ trợ và có ghi chú về `Reader.of`.
5. [Oracle Java 24 — `CharArrayReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/CharArrayReader.html): đọc mảng `char[]`, constructor có offset/length, không copy buffer.
6. [Oracle Java 24 — `CharBuffer` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/CharBuffer.html): `CharSequence` view tính theo `position/limit`, khác snapshot `String`.
7. [Oracle Java 24 — `InputStreamReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/InputStreamReader.html): giải mã bytes thành ký tự với charset xác định.
8. [Oracle Java 24 — `Files.newBufferedReader`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/nio/file/Files.html): đọc file bằng `BufferedReader` và charset, mặc định UTF-8 khi không chỉ định charset.
9. [Oracle Java 24 — `BufferedReader` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/BufferedReader.html): đọc theo dòng, mark/reset/read-ahead và giới hạn buffer.
10. [Oracle Java 24 — `CharSequence` Javadoc](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/CharSequence.html): ngữ nghĩa chuỗi `char`/UTF-16 và các implementation.
