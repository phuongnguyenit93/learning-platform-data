# Lựa chọn bảng mã tường minh khi lưu văn bản

Một tệp văn bản là dãy byte được diễn giải theo một bảng mã (charset). Java `String` lưu chuỗi ký tự trong bộ nhớ; khi ghi xuống tệp, ứng dụng phải mã hóa chuỗi thành byte. Khi đọc, ứng dụng phải giải mã byte theo đúng bảng mã đã dùng lúc ghi. Nếu hai phía dùng charset khác nhau, nội dung có thể bị lỗi dấu, xuất hiện ký tự thay thế hoặc không thể giải mã.

Trong ứng dụng lưu trữ bền vững, charset là một phần của định dạng dữ liệu. Không nên để cách mã hóa phụ thuộc vào locale, hệ điều hành hoặc cấu hình mặc định của máy chạy ứng dụng. Hãy chọn charset rõ ràng, ghi lại quy ước đó trong hợp đồng định dạng, dùng cùng quy ước khi đọc và ghi, đồng thời xác định cách xử lý dữ liệu không hợp lệ.

## 1. Chuỗi trong Java và byte trên đĩa

Java biểu diễn văn bản trong `String` bằng UTF-16 code unit. Tệp trên filesystem chỉ chứa byte. Charset định nghĩa cách chuyển đổi giữa chuỗi và byte.

```text
Java String
    |
    | encode bằng Charset
    v
Byte sequence trong tệp
    |
    | decode bằng cùng Charset
    v
Java String
```

Ví dụ, chữ `ế` là một giá trị Unicode. Khi mã hóa UTF-8, nó được biểu diễn bằng nhiều byte. Nếu đọc những byte đó bằng một charset khác, ứng dụng có thể nhận được ký tự khác hoặc lỗi giải mã.

Ba khái niệm cần phân biệt:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Unicode | Hệ thống định nghĩa ký tự và code point. | `U+1F642` là một code point. |
| Charset | Quy tắc ánh xạ ký tự sang byte và ngược lại. | UTF-8, UTF-16, Windows-1252. |
| Encoding/decoding | Thao tác chuyển đổi cụ thể. | Mã hóa chuỗi thành byte hoặc giải mã byte thành chuỗi. |

Unicode không phải một charset duy nhất. UTF-8 và UTF-16 đều có thể mã hóa các code point Unicode, nhưng tạo ra dãy byte khác nhau. Chuẩn hóa Unicode NFC/NFD lại là một vấn đề khác: nó quy định cách biểu diễn chuỗi code point tương đương, không quyết định cách chuyển chuỗi thành byte.

## 2. Vì sao phải chỉ định charset tường minh?

Nếu chương trình gọi API dùng charset mặc định, cùng một mã nguồn có thể tạo ra byte khác nhau giữa các môi trường Java hoặc cấu hình chạy. Điều này gây ra các lỗi khó phát hiện:

- Tệp được ghi trên máy này nhưng đọc sai trên máy khác.
- Dữ liệu tiếng Việt hoặc các ngôn ngữ ngoài ASCII bị lỗi dấu.
- Một lần nâng cấp JDK hoặc thay đổi cấu hình môi trường làm thay đổi định dạng tệp.
- Backup được tạo trên máy A nhưng không thể so sánh checksum hoặc nội dung với bản phục hồi trên máy B.
- Dữ liệu cũ bị giải mã theo charset mới rồi ghi lại, làm mất thông tin gốc.

Từ Java 18, UTF-8 là charset mặc định theo JEP 400 trong các cấu hình tiêu chuẩn. Các phiên bản trước thường phụ thuộc môi trường; cấu hình tương thích hoặc triển khai đặc biệt cũng có thể ảnh hưởng. Dù vậy, định dạng lưu trữ không nên phụ thuộc vào `Charset.defaultCharset()`. Chỉ định charset trong mã làm rõ hợp đồng dữ liệu và giữ hành vi ổn định hơn qua các môi trường.

Không nên cố thay đổi `file.encoding` lúc chương trình đang chạy để sửa hành vi của các API mặc định. Hãy truyền charset vào đúng API đọc/ghi.

## 3. Chọn UTF-8 cho dữ liệu văn bản mới

Với phần lớn định dạng văn bản mới, UTF-8 là lựa chọn thực tế:

- Hỗ trợ đầy đủ Unicode.
- Tương thích rộng với công cụ, giao thức và hệ thống hiện đại.
- Các ký tự ASCII giữ nguyên byte ASCII, giúp nhiều tệp cấu hình và định dạng kỹ thuật dễ đọc.
- Không cần quyết định byte order như UTF-16.

Java cung cấp hằng số chuẩn trong `StandardCharsets`, tránh phải gõ tên charset bằng chuỗi:

```java
import java.nio.charset.StandardCharsets;

var charset = StandardCharsets.UTF_8;
```

Các hằng số chuẩn khác gồm `US_ASCII`, `ISO_8859_1`, `UTF_16`, `UTF_16BE` và `UTF_16LE`. Với định dạng văn bản mới, chỉ dùng charset khác UTF-8 khi có yêu cầu tương thích cụ thể hoặc đặc tả định dạng quy định như vậy.

### 3.1. Ghi văn bản với Files.writeString

`Files.writeString` có từ Java 11 và nhận charset trực tiếp:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveText(Path path, String text) throws IOException {
    Files.writeString(
            path,
            text,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);
}
```

Các option trong ví dụ có ý nghĩa rõ ràng:

- `CREATE`: tạo tệp nếu chưa có.
- `TRUNCATE_EXISTING`: xóa nội dung cũ khi tệp đã tồn tại.
- `WRITE`: mở để ghi.

Nếu đang lưu dữ liệu quan trọng, `TRUNCATE_EXISTING` trực tiếp lên tệp đích có thể để lại tệp rỗng hoặc ghi dở nếu thao tác thất bại. Nên ghi vào tệp tạm, đồng bộ và công bố theo giao thức ghi nguyên tử của ứng dụng.

### 3.2. Đọc văn bản với Files.readString

`Files.readString` cũng có từ Java 11:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadText(Path path) throws IOException {
    return Files.readString(path, StandardCharsets.UTF_8);
}
```

API này phù hợp với tệp có kích thước vừa phải và cần nạp toàn bộ nội dung vào bộ nhớ. Với tệp lớn, hãy dùng stream hoặc reader để xử lý từng phần. Khi đọc dữ liệu có yêu cầu nghiêm ngặt về lỗi encoding, cấu hình `CharsetDecoder` rõ ràng như phần sau.

### 3.3. Tương thích Java 8

Trong Java 8, có thể dùng `Files.newBufferedWriter` và `Files.newBufferedReader` với charset được chỉ định:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveTextJava8(Path path, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(text);
    }
}

static String loadTextJava8(Path path) throws IOException {
    StringBuilder result = new StringBuilder();
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
    }
    return result.toString();
}
```

`try-with-resources` bảo đảm reader/writer được đóng và bộ đệm ghi được flush khi đóng. Việc đóng writer không tương đương với `fsync`; nếu cần bảo đảm bền vững trước mất điện, phải kết hợp với giao thức đồng bộ tệp và metadata phù hợp.

## 4. Charset mặc định và các API dễ gây nhầm lẫn

Một số API có overload dùng charset mặc định hoặc từng được dùng theo thói quen cũ:

| API | Vấn đề | Cách dùng phù hợp |
|---|---|---|
| `new FileReader(file)` | Dùng charset mặc định của JVM. | Dùng constructor có charset nếu phiên bản Java hỗ trợ, hoặc `Files.newBufferedReader(path, charset)`. |
| `new FileWriter(file)` | Dùng charset mặc định của JVM. | Dùng constructor có charset hoặc `Files.newBufferedWriter`. |
| `new InputStreamReader(input)` | Dùng charset mặc định. | Truyền `StandardCharsets.UTF_8` hoặc `CharsetDecoder`. |
| `new OutputStreamWriter(output)` | Dùng charset mặc định. | Truyền charset hoặc `CharsetEncoder`. |
| `String.getBytes()` | Mã hóa bằng charset mặc định. | Dùng `getBytes(StandardCharsets.UTF_8)` nếu cần byte UTF-8. |
| `new String(bytes)` | Giải mã bằng charset mặc định. | Dùng `new String(bytes, StandardCharsets.UTF_8)` khi dữ liệu được định nghĩa là UTF-8. |
| `Charset.defaultCharset()` | Phản ánh charset mặc định của JVM. | Chỉ dùng khi thật sự muốn tương tác với định dạng phụ thuộc môi trường. |

Ví dụ tránh dùng overload không có charset:

```java
// Không rõ charset của byte được tạo ra:
byte[] bytes = text.getBytes();
String restored = new String(bytes);

// Hợp đồng rõ ràng là UTF-8:
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
String restoredUtf8 = new String(utf8, StandardCharsets.UTF_8);
```

Không nên dùng `new String(bytes, UTF_8)` để “thử xem có đúng UTF-8 không” nếu cần xác thực nghiêm ngặt. Constructor này sử dụng hành vi giải mã thay thế mặc định cho chuỗi byte lỗi. Để phát hiện dữ liệu sai, hãy dùng decoder có `CodingErrorAction.REPORT`.

## 5. Xử lý dữ liệu không hợp lệ khi decode hoặc encode

Một byte sequence có thể không hợp lệ theo charset đã chọn. Ngược lại, một Java `String` có thể chứa surrogate không ghép cặp hoặc ký tự không biểu diễn được trong charset đích.

Java cung cấp `CharsetDecoder` và `CharsetEncoder` để quyết định cách xử lý:

| Chính sách | Hành vi | Khi nào dùng |
|---|---|---|
| `CodingErrorAction.REPORT` | Ném lỗi khi gặp dữ liệu malformed hoặc unmappable. | Dữ liệu lưu trữ có yêu cầu toàn vẹn; không muốn âm thầm biến đổi. |
| `CodingErrorAction.REPLACE` | Thay phần lỗi bằng ký tự thay thế hoặc byte thay thế. | Nội dung chỉ để hiển thị và ứng dụng chấp nhận mất thông tin. |
| `CodingErrorAction.IGNORE` | Bỏ qua phần dữ liệu lỗi. | Chỉ dùng khi đặc tả nghiệp vụ cho phép mất phần đó. |

Với dữ liệu chuẩn được lưu bền vững, `REPORT` thường là lựa chọn an toàn để phát hiện sai định dạng sớm. `REPLACE` có thể biến dữ liệu gốc thành ký tự `�` (U+FFFD); nếu ghi lại nội dung đã thay thế, byte ban đầu không thể khôi phục. `IGNORE` còn nguy hiểm hơn vì âm thầm bỏ dữ liệu.

### 5.1. Decode nghiêm ngặt bằng CharsetDecoder

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharsetDecoder;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUtf8Strict(Path path) throws IOException {
    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    StringBuilder text = new StringBuilder();
    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(Files.newInputStream(path), decoder))) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            text.append(buffer, 0, count);
        }
    }
    return text.toString();
}
```

Nếu dữ liệu có byte sequence UTF-8 sai, decoder báo lỗi thay vì âm thầm thay bằng ký tự khác. Caller có thể chuyển lỗi thành trạng thái “tệp không hợp lệ”, cách ly tệp và giữ nguyên byte gốc để điều tra.

### 5.2. Encode nghiêm ngặt bằng CharsetEncoder

```java
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharsetEncoder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeUtf8Strict(Path path, String text) throws IOException {
    CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    try (Writer writer = new OutputStreamWriter(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE),
            encoder)) {
        writer.write(text);
    }
}
```

UTF-8 có thể biểu diễn mọi Unicode scalar value, nhưng một `String` Java vẫn có thể chứa surrogate đơn lẻ không tạo thành cặp hợp lệ. Encoder cấu hình `REPORT` giúp phát hiện trường hợp này thay vì ghi byte thay thế. Ví dụ trên vẫn ghi trực tiếp vào tệp đích; với snapshot quan trọng, hãy kết hợp với tệp tạm và commit nguyên tử.

### 5.3. Phân biệt malformed và unmappable

- **Malformed input:** byte sequence không hợp lệ theo cấu trúc charset. Ví dụ byte UTF-8 mở đầu một chuỗi nhiều byte nhưng thiếu byte tiếp theo.
- **Unmappable character:** ký tự hợp lệ trong chuỗi nguồn nhưng không thể biểu diễn bằng charset đích. Ví dụ ký tự tiếng Việt không có trong US-ASCII.

Hai trường hợp đều có thể làm hỏng dữ liệu nếu encoder/decoder thay thế hoặc bỏ qua mà ứng dụng không biết.

## 6. Charset cho dữ liệu cũ và định dạng có sẵn

Không phải mọi tệp văn bản đều là UTF-8. Hệ thống cũ có thể dùng Windows-1252, ISO-8859-1, Shift_JIS, GBK hoặc charset khác do phần mềm tạo ra quy định.

Nếu định dạng cũ có charset được tài liệu hóa, hãy dùng đúng charset đó khi đọc. Ví dụ:

```java
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

Charset legacy = Charset.forName("windows-1252");
String text = Files.readString(Path.of("legacy-export.txt"), legacy);
```

`Charset.forName` có thể ném `IllegalCharsetNameException` hoặc `UnsupportedCharsetException` nếu tên không hợp lệ hoặc JVM không hỗ trợ charset đó. Với charset chuẩn, ưu tiên hằng số trong `StandardCharsets`.

### 6.1. Không thể xác định charset chỉ bằng cách nhìn byte

Nhiều charset có thể giải mã cùng một dãy byte mà không báo lỗi. Một byte sequence hợp lệ theo UTF-8 không chứng minh chắc chắn tệp được tạo ra với ý định UTF-8; tương tự, dữ liệu có thể hợp lệ trong nhiều charset đơn byte.

Nếu không có metadata hoặc đặc tả, nhận diện charset chỉ là suy đoán. Thư viện phát hiện encoding thường trả về ứng viên và độ tin cậy, không phải bằng chứng tuyệt đối. Với dữ liệu quan trọng:

- Ưu tiên thông tin charset từ giao thức, header hoặc tài liệu nguồn.
- Giữ lại bản byte gốc trước khi chuyển đổi.
- Kiểm tra bằng dữ liệu mẫu đã biết và xác nhận với hệ thống tạo tệp.
- Không tự động ghi đè bản gốc sau một lần đoán encoding.

### 6.2. Chuyển đổi định dạng cũ sang UTF-8

Một quy trình migration nên tách đọc và ghi:

1. Xác định charset nguồn bằng hợp đồng hoặc thông tin đáng tin cậy.
2. Đọc byte gốc và giải mã bằng decoder `REPORT`.
3. Kiểm tra nội dung và các bất biến nghiệp vụ.
4. Mã hóa sang UTF-8 bằng encoder `REPORT`.
5. Ghi vào tệp mới hoặc generation mới, đồng bộ và kiểm tra checksum.
6. Chỉ công bố phiên bản mới sau khi xác minh thành công.
7. Giữ bản gốc theo chính sách backup/retention.

Không nên đọc dữ liệu cũ bằng charset mặc định rồi ghi lại UTF-8. Nếu bước đọc đã giải mã sai, việc ghi UTF-8 chỉ làm cho dữ liệu sai trở nên ổn định hơn.

## 7. BOM và byte order mark

BOM (Byte Order Mark) là một dấu hiệu byte ở đầu tệp, có thể dùng để nhận diện byte order hoặc gợi ý encoding. Cách dùng phụ thuộc charset và định dạng.

| Dạng | Byte đầu tệp | Ghi chú |
|---|---|---|
| UTF-8 BOM | `EF BB BF` | Không cần để xác định byte order; một số công cụ thêm vào, một số giao thức không mong đợi. |
| UTF-16BE BOM | `FE FF` | Đánh dấu big-endian. |
| UTF-16LE BOM | `FF FE` | Đánh dấu little-endian. |

Java `StandardCharsets.UTF_8` không tự động thêm BOM khi mã hóa. Khi giải mã UTF-8, ba byte BOM nếu có được giải mã thành ký tự U+FEFF ở đầu chuỗi; ứng dụng cần quyết định giữ hay loại bỏ theo đặc tả định dạng. Không được tùy tiện xóa U+FEFF ở mọi vị trí trong nội dung.

Nếu định dạng quy định UTF-8 không BOM, hãy kiểm thử byte đầu tệp để bảo đảm writer không thêm BOM. Nếu định dạng cho phép BOM, hãy xử lý nhất quán khi đọc và ghi. Không dùng BOM thay cho metadata charset rõ ràng khi bạn kiểm soát định dạng.

## 8. Charset không quyết định line ending hay Unicode normalization

Charset chỉ quyết định cách chuyển ký tự thành byte. Một số quy ước văn bản khác cần được định nghĩa riêng.

### 8.1. Line ending

Các hệ điều hành và định dạng có thể dùng dấu kết thúc dòng khác nhau:

- LF: `\n` (phổ biến trên Unix/Linux và nhiều định dạng mạng).
- CRLF: `\r\n` (phổ biến trên Windows).
- CR: `\r` (gặp trong một số định dạng cũ).

`BufferedWriter.newLine()` ghi dấu kết thúc dòng theo nền tảng. Nếu định dạng tệp yêu cầu LF để nội dung giống nhau trên mọi máy, hãy ghi `\n` tường minh. `BufferedReader.readLine()` đọc một dòng và loại bỏ dấu kết thúc dòng, vì vậy nếu cần bảo toàn byte hoặc phân biệt chính xác CRLF/LF, hãy xử lý byte hoặc parser chuyên biệt.

### 8.2. Unicode normalization

NFC và NFD xác định cách biểu diễn chuỗi Unicode tương đương. UTF-8 xác định cách mã hóa chuỗi đó thành byte. Hai tệp có thể đều là UTF-8 nhưng chứa chuỗi ở hai dạng normalization khác nhau.

Không tự động chuẩn hóa nội dung nếu định dạng yêu cầu giữ nguyên code point, chữ ký số, checksum hoặc byte gốc. Nếu nghiệp vụ muốn chuẩn hóa, hãy làm ở tầng dữ liệu và ghi rõ quy tắc trong schema.

## 9. Một số API và định dạng cần lưu ý

### 9.1. Properties

`Properties` có quy tắc lịch sử dễ gây nhầm lẫn:

- `Properties.load(InputStream)` đọc theo quy ước ISO-8859-1, các ký tự ngoài phạm vi được biểu diễn bằng escape Unicode.
- `Properties.load(Reader)` đọc ký tự từ reader đã được caller cấu hình charset.
- `Properties.store(OutputStream, ...)` ghi theo quy ước ISO-8859-1 và escape ký tự cần thiết.
- `Properties.store(Writer, ...)` ghi qua writer, do caller quyết định charset.

Nếu muốn tệp properties là UTF-8, hãy dùng `Reader`/`Writer` với `StandardCharsets.UTF_8` thay vì overload `InputStream`/`OutputStream`:

```java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}

try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    properties.store(writer, "Application settings");
}
```

### 9.2. DataInputStream.readUTF và modified UTF-8

`DataInputStream.readUTF()` và `DataOutputStream.writeUTF()` dùng dạng Modified UTF-8 của Java, không phải UTF-8 tiêu chuẩn dùng trong các tệp văn bản thông thường. Dữ liệu còn có tiền tố độ dài theo định dạng của API và giới hạn độ dài mã hóa.

Nếu định dạng lưu trữ cần tương thích với công cụ ngoài Java, không nên giả định byte từ `writeUTF()` là UTF-8 tiêu chuẩn. Hãy định nghĩa framing và charset rõ ràng, ví dụ lưu độ dài byte rồi ghi payload UTF-8.

### 9.3. CSV, JSON và định dạng trao đổi

Tên định dạng không tự động xác định mọi chi tiết encoding trong mọi công cụ. Hãy đọc đặc tả và cấu hình rõ charset. Với JSON trao đổi hiện đại, UTF-8 là lựa chọn chuẩn phổ biến và được yêu cầu cho trao đổi mở. Với CSV, cần thống nhất charset, BOM, delimiter, quy tắc quote và line ending vì các ứng dụng bảng tính có thể xử lý khác nhau.

## 10. Gắn charset với định dạng lưu trữ bền vững

Nếu ứng dụng lưu nhiều loại văn bản, nên ghi charset trong hợp đồng định dạng hoặc metadata của từng loại tệp. Ví dụ manifest:

```json
{
  "format": "account-snapshot",
  "version": 3,
  "charset": "UTF-8",
  "bom": false,
  "lineEnding": "LF",
  "normalization": "NFC",
  "generation": 42
}
```

Các trường này có vai trò khác nhau:

- `charset`: cách mã hóa ký tự thành byte.
- `bom`: có BOM ở đầu tệp hay không.
- `lineEnding`: quy ước kết thúc dòng.
- `normalization`: quy tắc chuẩn hóa chuỗi nếu định dạng yêu cầu.
- `version` và `generation`: phiên bản schema và thế hệ dữ liệu.

Không phải tệp nào cũng cần lưu tất cả trường. Điều quan trọng là những quy ước ảnh hưởng đến khả năng đọc lại phải được xác định và có thể khôi phục. Nếu charset là hằng số của định dạng, có thể ghi trong tài liệu schema thay vì lặp lại trong từng tệp.

### 10.1. Kết hợp encoding với ghi nguyên tử

Khi lưu snapshot văn bản, quy trình có thể là:

1. Serialize trạng thái thành `String` theo schema.
2. Encode bằng charset được quy định, thường là UTF-8.
3. Ghi byte vào tệp tạm cùng thư mục với tệp đích.
4. Gọi `FileChannel.force(true)` theo hợp đồng durability.
5. Công bố tệp bằng atomic move nếu filesystem hỗ trợ.
6. Đồng bộ metadata thư mục bằng cơ chế nền tảng nếu cần bảo đảm bền vững của rename.
7. Khi đọc lại, dùng cùng charset và kiểm tra version, checksum cùng bất biến nghiệp vụ.

Charset đúng giúp diễn giải byte thành văn bản đúng. Nó không tự bảo đảm byte đã được ghi hết, đồng bộ bền vững hoặc snapshot đã được công bố nguyên tử.

## 11. Kiểm thử charset

Một bài kiểm thử chỉ ghi ASCII không đủ để xác nhận UTF-8 hoạt động đúng, vì ASCII có byte giống nhau trong nhiều charset. Hãy dùng dữ liệu chứa nhiều loại ký tự:

- Tiếng Việt có dấu: `Tiếng Việt – dữ liệu bền vững`.
- Ký tự ngoài BMP: emoji hoặc ký tự lịch sử.
- Ký tự kết hợp: dạng NFC và NFD của cùng một chữ.
- Ký tự đặc biệt trong định dạng: dấu quote, dấu phân cách, tab và newline.
- Chuỗi có surrogate không ghép cặp để xác nhận encoder `REPORT` từ chối.
- Byte UTF-8 sai cấu trúc để xác nhận decoder `REPORT` phát hiện.

Các phép kiểm thử quan trọng:

| Kiểm thử | Kỳ vọng |
|---|---|
| Encode rồi decode UTF-8 với chuỗi hợp lệ | Chuỗi nhận lại bằng chuỗi ban đầu theo chính sách normalization đã chọn. |
| Đọc tệp UTF-8 trên JVM có default charset khác | Nội dung vẫn đúng vì API chỉ định UTF-8. |
| Đọc byte lỗi bằng decoder `REPORT` | Nhận `CharacterCodingException` phù hợp, không thay âm thầm. |
| Encode surrogate lỗi bằng encoder `REPORT` | Thao tác báo lỗi thay vì thay ký tự. |
| Đọc UTF-8 có BOM | Hành vi giữ hoặc loại U+FEFF đúng đặc tả. |
| Đọc và ghi line ending | Giữ hoặc chuyển đổi theo hợp đồng định dạng. |
| Migration từ charset legacy | Nội dung sau chuyển đổi khớp dữ liệu gốc đã xác minh. |
| Ghi snapshot rồi phục hồi | Byte, checksum, charset và schema đều được xác minh. |

Nên kiểm thử trên phiên bản Java và filesystem thực tế được hỗ trợ. Đừng chỉ dựa vào kết quả trên máy phát triển có locale và cấu hình giống môi trường hiện tại.

## 12. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Dùng `getBytes()` không tham số | Phụ thuộc charset mặc định. | Dùng `getBytes(StandardCharsets.UTF_8)`. |
| Dùng `new String(bytes)` | Giải mã theo charset mặc định và có thể thay dữ liệu lỗi. | Truyền charset hoặc decoder `REPORT`. |
| Dùng UTF-8 để đọc mọi tệp cũ | Tệp nguồn có thể dùng charset khác. | Xác định charset nguồn từ hợp đồng. |
| Dùng `REPLACE` khi lưu dữ liệu chuẩn | Byte lỗi bị biến thành ký tự thay thế. | Dùng `REPORT`, cách ly dữ liệu lỗi. |
| Nghĩ UTF-8 tự thêm hoặc bỏ BOM | Java UTF-8 không tự thêm BOM; BOM đầu vào có thể thành U+FEFF. | Quy định BOM trong định dạng và xử lý rõ ràng. |
| Nghĩ charset quyết định line ending | Line ending là quy ước riêng. | Định nghĩa LF/CRLF độc lập với charset. |
| Nghĩ UTF-8 và NFC là một | Một cái là encoding, một cái là normalization. | Quy định hai thuộc tính riêng. |
| Dùng `writeUTF` cho UTF-8 tiêu chuẩn | API dùng Modified UTF-8. | Dùng encoder UTF-8 và framing của định dạng. |
| Ghi trực tiếp lên snapshot hiện hành | Lỗi giữa lúc ghi có thể để lại dữ liệu dở. | Ghi tệp tạm, force và công bố theo giao thức. |

## 13. Checklist lựa chọn charset

- [ ] Định dạng văn bản đã công bố charset rõ ràng.
- [ ] Dữ liệu mới dùng UTF-8 nếu không có yêu cầu tương thích khác.
- [ ] Mọi API đọc/ghi đều nhận charset tường minh.
- [ ] Không dựa vào `Charset.defaultCharset()` cho định dạng lưu trữ.
- [ ] Dữ liệu legacy được đọc bằng charset đã xác minh.
- [ ] Chính sách malformed/unmappable được xác định; dữ liệu chuẩn ưu tiên `REPORT`.
- [ ] BOM được cho phép hoặc từ chối rõ ràng.
- [ ] Line ending và Unicode normalization được quy định độc lập.
- [ ] Các API đặc biệt như `Properties` và `readUTF` đã được xem xét đúng quy tắc.
- [ ] Ghi văn bản quan trọng qua tệp tạm, đồng bộ và công bố theo giao thức.
- [ ] Có kiểm thử round-trip, dữ liệu lỗi, ký tự ngoài ASCII và môi trường khác charset mặc định.

## Kết luận

Charset là một phần của định dạng dữ liệu, không phải chi tiết trang trí của môi trường chạy. Trong Java, hãy dùng `StandardCharsets.UTF_8` hoặc charset được đặc tả yêu cầu khi đọc và ghi; dùng `CharsetDecoder`/`CharsetEncoder` với chính sách lỗi rõ ràng khi dữ liệu cần được bảo toàn; và ghi nhận các quy ước BOM, line ending cùng normalization riêng biệt.

Với lưu trữ bền vững, phải giữ nguyên byte gốc khi dữ liệu chưa xác định được encoding, migration cần có kiểm chứng và ghi tệp văn bản vẫn phải tuân theo giao thức atomic write, force, checksum và phục hồi. Khi charset được xác định tường minh ở cả writer lẫn reader, dữ liệu có thể được trao đổi và khôi phục ổn định qua các phiên bản Java, hệ điều hành và cấu hình khác nhau.
