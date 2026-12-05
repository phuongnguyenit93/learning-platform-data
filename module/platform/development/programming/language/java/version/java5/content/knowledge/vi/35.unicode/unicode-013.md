# Độc lập giữa biểu diễn UTF-16 trong bộ nhớ và mã hóa tệp

## 1. String trong Java và byte trong tệp là hai lớp khác nhau

Một `String` trong Java là dữ liệu văn bản được thao tác qua API chuỗi. Khi đọc hoặc ghi tệp, dữ liệu văn bản phải đi qua một bước chuyển đổi giữa chuỗi và byte bằng một bộ mã hóa ký tự (charset).

Hai khái niệm này có quan hệ nhưng không đồng nhất:

- **Biểu diễn chuỗi trong Java:** API `String` định nghĩa các thao tác theo UTF-16 code unit. `charAt()` trả về một `char`, `length()` đếm code unit và các API code point hỗ trợ ghép cặp surrogate.
- **Mã hóa tệp:** tệp lưu byte. Charset quy định cách chuyển các giá trị văn bản thành byte và cách giải mã byte trở lại văn bản.
- **Byte không tự mang tên charset:** cùng một dãy byte có thể được giải mã thành văn bản khác nhau nếu chọn charset khác.
- **Đọc và ghi phải thống nhất hợp đồng:** writer và reader cần dùng charset mà định dạng tệp hoặc giao thức quy định.

Ví dụ, chuỗi `"Java"` là cùng một giá trị văn bản trong chương trình, nhưng byte được ghi ra khác nhau giữa UTF-8, UTF-16BE và UTF-16LE.

Bài thuộc chương **Unicode** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào sự độc lập giữa mô hình UTF-16 của `String` và encoding của file, vai trò của `Charset`, UTF-8/UTF-16, byte order mark (BOM), API đọc ghi theo charset, lỗi malformed input, kiểm tra round-trip và những quy tắc cần giữ trong ứng dụng Java hiện đại.

## 2. Mô hình UTF-16 của String là hợp đồng API

Java dùng mô hình UTF-16 cho các thao tác chuỗi ở cấp API:

- `char` là một UTF-16 code unit 16 bit.
- `String.length()` trả số code unit.
- `String.charAt(index)` truy cập một code unit.
- Code point supplementary được biểu diễn bằng một cặp surrogate.
- `codePointAt()` và các API liên quan giúp xử lý code point thay vì từng code unit.

Ví dụ:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.length()); // 4
System.out.println(text.codePointCount(0, text.length())); // 3
~~~

Chuỗi có ba code point nhưng bốn UTF-16 code unit. Đây là quy tắc quan sát được qua API, không phải lời khẳng định rằng mọi phiên bản JVM luôn lưu mỗi `String` bằng một mảng `char[]`.

### Cách lưu vật lý có thể được JVM tối ưu

Từ Java 9, Compact Strings cho phép một số `String` được lưu vật lý bằng byte array với coder thích hợp, chẳng hạn Latin-1 hoặc UTF-16. Đây là chi tiết triển khai nhằm tiết kiệm bộ nhớ. Nó không thay đổi hợp đồng API về chỉ số UTF-16, `length()`, `charAt()` hay cách ứng dụng chọn charset khi ghi file.

Vì vậy, cần phân biệt:

| Lớp | Điều được quy định |
|---|---|
| Mô hình API của String | Thao tác theo UTF-16 code unit |
| Cách JVM lưu object String | Chi tiết triển khai, có thể tối ưu theo phiên bản |
| Charset khi I/O | Quy tắc chuyển văn bản thành byte và ngược lại |
| Định dạng tệp/giao thức | Charset và quy tắc byte cụ thể mà hai bên phải tuân thủ |

Không cố truy cập cấu trúc nội bộ của `String` để suy ra encoding của file. Muốn biết byte đầu ra, phải xem charset được dùng ở bước I/O.

## 3. Charset là ánh xạ giữa văn bản và byte

`Charset` mô tả một bộ ký tự và cách mã hóa/giải mã giữa dãy ký tự và dãy byte. Một charset có thể ánh xạ một code point thành một hoặc nhiều byte, tùy encoding.

Ví dụ với cùng ký tự `A`:

| Charset | Byte ở dạng hexadecimal |
|---|---|
| UTF-8 | `41` |
| UTF-16BE | `00 41` |
| UTF-16LE | `41 00` |

Với supplementary code point `U+1F600`:

| Charset | Byte ở dạng hexadecimal |
|---|---|
| UTF-8 | `F0 9F 98 80` |
| UTF-16BE | `D8 3D DE 00` |
| UTF-16LE | `3D D8 00 DE` |

Chuỗi nguồn có cùng nội dung Unicode, nhưng byte khác nhau. Do đó, không thể nhìn một vài byte rồi mặc định chúng là UTF-8 hoặc UTF-16 nếu không có hợp đồng định dạng.

Các charset phổ biến trong ứng dụng:

- **UTF-8:** mã hóa Unicode bằng một đến bốn byte cho mỗi code point hợp lệ; thường là lựa chọn mặc định cho file và giao thức mới.
- **UTF-16BE:** UTF-16 với byte order big-endian.
- **UTF-16LE:** UTF-16 với byte order little-endian.
- **UTF-16:** encoding UTF-16 có cơ chế xác định byte order qua BOM khi có; khi không có BOM, quy tắc của charset xác định thứ tự mặc định.

Chọn encoding theo đặc tả của hệ thống nhận dữ liệu, không chọn theo cảm giác hoặc theo cấu hình máy đang chạy.

## 4. UTF-8 và UTF-16 mã hóa cùng code point theo cách khác nhau

UTF-8 mã hóa Unicode scalar value bằng số byte thay đổi theo giá trị:

- U+0000 đến U+007F dùng một byte.
- Các giá trị lớn hơn dùng hai, ba hoặc bốn byte theo các dải UTF-8.
- Supplementary code point được mã hóa bằng bốn byte.

UTF-16 dùng một code unit cho code point thuộc BMP ngoài vùng surrogate, và một cặp surrogate cho supplementary code point. Mỗi code unit chiếm hai byte khi ghi thành UTF-16; thứ tự byte phụ thuộc UTF-16BE hoặc UTF-16LE.

Ví dụ `U+1F600`:

- Trong mô hình UTF-16 của Java: high surrogate `D83D` và low surrogate `DE00`.
- Trong UTF-8: byte `F0 9F 98 80`.
- Trong UTF-16BE: byte `D8 3D DE 00`.
- Trong UTF-16LE: byte `3D D8 00 DE`.

Cặp surrogate là chi tiết biểu diễn UTF-16. Không ghi nguyên hai code unit surrogate thành byte UTF-8; encoder chuyển code point tương ứng sang chuỗi byte UTF-8 theo chuẩn.

## 5. Không nhầm byte length với String.length()

`String.length()` trả số UTF-16 code unit. Độ dài byte sau encoding phụ thuộc charset và nội dung.

~~~java
import java.nio.charset.StandardCharsets;

String value = "A" + new String(Character.toChars(0x1F600));

byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
byte[] utf16be = value.getBytes(StandardCharsets.UTF_16BE);

System.out.println(value.length()); // 3
System.out.println(utf8.length);    // 5
System.out.println(utf16be.length); // 6
~~~

Chuỗi có ba UTF-16 code unit: `A` và hai code unit của supplementary character. Trong UTF-8, `A` chiếm một byte và emoji chiếm bốn byte, tổng năm byte. Trong UTF-16BE, ba code unit chiếm sáu byte.

Không dùng `String.length()` để tính kích thước payload mạng hoặc dung lượng file. Nếu cần giới hạn byte, hãy encode bằng charset thực tế rồi đo độ dài byte hoặc dùng encoder theo cách phù hợp với luồng dữ liệu.

## 6. Charset.defaultCharset() và rủi ro phụ thuộc môi trường

Một số API cũ dùng charset mặc định của môi trường nếu caller không chỉ định charset:

~~~java
byte[] bytes = text.getBytes();
String decoded = new String(bytes);
~~~

Hai lời gọi này dùng charset mặc định của JVM. Nếu writer và reader chạy ở hai môi trường có charset mặc định khác nhau, dữ liệu có thể bị mojibake (văn bản sai ký tự).

`Charset.defaultCharset()` cho biết charset mặc định đang được JVM sử dụng. Trong các JDK trước Java 18, giá trị thường phụ thuộc môi trường chạy và cấu hình hệ thống. Từ JDK 18, UTF-8 trở thành charset mặc định trong cấu hình tiêu chuẩn theo JEP 400, nhưng ứng dụng vẫn nên chỉ định charset khi định dạng dữ liệu yêu cầu một encoding cụ thể.

Quy tắc thực tế:

- Với file do ứng dụng tạo và đọc lại, chọn charset rõ ràng.
- Với giao thức hoặc định dạng tệp, tuân theo đặc tả.
- Với dữ liệu người dùng nhập từ nguồn đã quy định encoding, dùng đúng encoding đó.
- Chỉ dùng default charset khi hợp đồng của API thực sự yêu cầu phụ thuộc môi trường.

Không xem việc một máy hiện tại mặc định UTF-8 là bằng chứng mọi file cũ hoặc mọi hệ thống bên ngoài đều dùng UTF-8.

## 7. Khai báo charset tường minh trong Java 5 và Java hiện đại

`Charset` có trong thư viện chuẩn từ Java 1.4, nên Java 5 đã có thể chọn charset tường minh bằng `Charset.forName()`:

~~~java
import java.nio.charset.Charset;

Charset utf8 = Charset.forName("UTF-8");
~~~

Các overload nhận tên charset trong `String` và stream I/O cũng có thể dùng:

~~~java
String text = new String(bytes, "UTF-8");
byte[] bytes = text.getBytes("UTF-8");
~~~

Các overload dùng tên charset có thể yêu cầu xử lý `UnsupportedEncodingException`. Với charset chuẩn mà runtime Java hỗ trợ, tên `UTF-8` là một lựa chọn phổ biến.

Từ Java 7, `StandardCharsets` cung cấp hằng số an toàn kiểu cho các charset chuẩn:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

`StandardCharsets.UTF_8`, `UTF_16`, `UTF_16BE` và `UTF_16LE` giúp tránh lỗi chính tả tên charset và không cần xử lý checked exception chỉ vì tên charset không được hỗ trợ.

Các overload `String.getBytes(Charset)` và `new String(byte[], Charset)` có từ Java 6. Vì vậy, Java 5 dùng overload nhận tên charset; Java 6 có thể truyền `Charset`; Java 7+ có thể kết hợp overload này với `StandardCharsets`.

Khi viết nội dung tương thích Java 5, dùng `Charset.forName("UTF-8")` hoặc overload tên charset. Trong code hiện đại, ưu tiên `StandardCharsets`.

## 8. Chuyển String thành byte[] bằng getBytes()

`String.getBytes(Charset)` (có từ Java 6) chuyển chuỗi thành byte theo charset đã chọn. Ví dụ:

~~~java
import java.nio.charset.StandardCharsets;

String message = "Xin chào";
byte[] payload = message.getBytes(StandardCharsets.UTF_8);
~~~

Không có một cách biểu diễn byte duy nhất cho mọi chuỗi. Chọn UTF-8, UTF-16BE, UTF-16LE hoặc charset khác theo hợp đồng dữ liệu.

Nếu dùng overload không truyền charset:

~~~java
byte[] payload = message.getBytes();
~~~

ứng dụng phụ thuộc charset mặc định. Điều này có thể làm kết quả khác nhau giữa môi trường hoặc phiên bản runtime.

Với Java 5, có thể viết:

~~~java
import java.io.UnsupportedEncodingException;

try {
    byte[] payload = message.getBytes("UTF-8");
} catch (UnsupportedEncodingException e) {
    throw new IllegalStateException("UTF-8 không được hỗ trợ", e);
}
~~~

Với ứng dụng mới, tránh lặp tên charset dạng chuỗi nếu có thể dùng `StandardCharsets.UTF_8`.

## 9. Chuyển byte[] thành String bằng charset tương ứng

Khi giải mã, phải dùng charset phù hợp với encoding đã tạo byte. Constructor `String(byte[], Charset)` có từ Java 6; trong Java 5 dùng overload nhận tên charset:

~~~java
import java.nio.charset.StandardCharsets;

byte[] payload = message.getBytes(StandardCharsets.UTF_8);
String decoded = new String(payload, StandardCharsets.UTF_8);

System.out.println(message.equals(decoded)); // true
~~~

Nếu byte thực tế là UTF-8 nhưng caller giải mã bằng UTF-16LE, kết quả có thể là ký tự vô nghĩa, ký tự thay thế hoặc dữ liệu không mong đợi. Việc tạo ra một `String` không có nghĩa decoder đã chọn đúng charset.

Với Java 5, dùng tên charset:

~~~java
String decoded = new String(payload, "UTF-8");
~~~

Overload tên charset có thể ném `UnsupportedEncodingException`. Khi giải mã byte từ file hoặc mạng, charset cần lấy từ đặc tả, metadata hoặc giao thức đáng tin cậy, không tự đoán dựa trên vài byte đầu.

## 10. Đọc file bằng InputStreamReader và Charset

`InputStream` cung cấp byte. `InputStreamReader` là cầu nối chuyển byte thành ký tự theo một charset:

~~~java
import java.io.BufferedReader;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.nio.charset.Charset;

Charset charset = Charset.forName("UTF-8");

BufferedReader reader = new BufferedReader(
    new InputStreamReader(
        new FileInputStream("messages.txt"),
        charset
    )
);

try {
    String line;

    while ((line = reader.readLine()) != null) {
        process(line);
    }
} finally {
    reader.close();
}
~~~

Ví dụ này dùng API có từ trước Java 5 và chỉ định charset rõ ràng. `InputStreamReader` thực hiện decode byte; `BufferedReader` hỗ trợ đọc từng dòng hiệu quả.

Không dùng `FileReader` mặc định nếu file có encoding đã biết mà constructor đang dùng không cho chỉ định charset. Một lựa chọn rõ ràng là bọc `FileInputStream` bằng `InputStreamReader` với charset cụ thể.

Trong ứng dụng hiện đại, có thể dùng API NIO.2 để đọc file với charset được truyền rõ ràng; phần sau trình bày các API bổ sung theo phiên bản.

## 11. Ghi file bằng OutputStreamWriter và Charset

`OutputStream` ghi byte. `OutputStreamWriter` chuyển ký tự thành byte theo charset đã chọn:

~~~java
import java.io.BufferedWriter;
import java.io.FileOutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.Charset;

Charset charset = Charset.forName("UTF-8");

BufferedWriter writer = new BufferedWriter(
    new OutputStreamWriter(
        new FileOutputStream("messages.txt"),
        charset
    )
);

try {
    writer.write("Xin chào");
    writer.newLine();
} finally {
    writer.close();
}
~~~

`OutputStreamWriter` là lớp chuyển đổi encoding. `BufferedWriter` giảm số lần ghi nhỏ và cung cấp `newLine()`.

Đóng writer để flush dữ liệu còn trong buffer và giải phóng stream. Trong ví dụ, phương thức sở hữu file nên đóng writer. Nếu stream do caller sở hữu, cần tuân theo hợp đồng ownership để không đóng tài nguyên quá sớm.

Không dùng `FileOutputStream` để ghi trực tiếp ký tự bằng cách ép từng `char` sang byte. Cách đó bỏ qua charset và làm hỏng dữ liệu ngoài miền ASCII.

## 12. API NIO hiện đại để đọc và ghi văn bản

Java 7 bổ sung NIO.2 với `Path`, `Files` và `StandardCharsets`. Có thể đọc từng dòng bằng:

~~~java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

Path path = Paths.get("messages.txt");

try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;

    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

Có thể ghi nội dung:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

Path path = Paths.get("messages.txt");

Files.write(
    path,
    "Xin chào".getBytes(StandardCharsets.UTF_8)
);
~~~

Java 11 bổ sung `Files.readString(path, charset)` và `Files.writeString(path, text, charset, options...)` để đọc/ghi văn bản toàn bộ file thuận tiện hơn:

~~~java
String content = Files.readString(path, StandardCharsets.UTF_8);

Files.writeString(
    path,
    content,
    StandardCharsets.UTF_8
);
~~~

`readString` đọc toàn bộ nội dung vào bộ nhớ, nên chỉ dùng cho file có kích thước phù hợp. Với file lớn hoặc cần xử lý streaming, dùng reader/writer có buffer.

Phân biệt phiên bản API:

| API | Phiên bản |
|---|---|
| `Charset`, `InputStreamReader`, `OutputStreamWriter` | Có trước Java 5 |
| `StandardCharsets`, `Path`, `Files.newBufferedReader` | Java 7 |
| `Files.readString`, `Files.writeString` | Java 11 |

Điều này giúp giữ đúng nền tảng Java 5 của bài học đồng thời chỉ ra lựa chọn thuận tiện trong Java hiện đại.

## 13. BOM và byte order của UTF-16

BOM (Byte Order Mark) là dấu hiệu ở đầu luồng byte. Trong UTF-16, BOM có thể cho biết thứ tự byte:

- `FE FF` biểu thị big-endian.
- `FF FE` biểu thị little-endian.

Charset `UTF-16` có thể sử dụng BOM để xác định byte order. Khi không có BOM, UTF-16 mặc định dùng big-endian. `UTF-16BE` và `UTF-16LE` chỉ rõ byte order trong tên charset.

UTF-8 không cần BOM để xác định encoding. Một số công cụ vẫn ghi ba byte `EF BB BF` ở đầu file như dấu hiệu nhận diện. Khi đọc bằng decoder UTF-8 thông thường, BOM có thể được giữ lại như ký tự `U+FEFF` ở đầu nội dung; không giả định mọi API Java đều tự loại bỏ nó.

Nếu định dạng tệp cho phép BOM, hãy xử lý BOM theo đặc tả của định dạng. Không xóa mọi ký tự `U+FEFF` ở bất kỳ vị trí nào trong văn bản vì nó cũng có thể là một ký tự nội dung có ý nghĩa trong dữ liệu.

## 14. Charset không tự chuẩn hóa Unicode

Hai chuỗi có thể nhìn giống nhau nhưng có dãy code point khác nhau. Ví dụ, chữ có dấu có thể được biểu diễn bằng:

- Một code point dựng sẵn (composed form).
- Chữ cái cơ sở cộng với combining mark (decomposed form).

Encoding UTF-8 hoặc UTF-16 chỉ chuyển các code point hiện có thành byte. Nó không tự chuẩn hóa hai dạng thành cùng một dãy code point.

Trong Java 6+, `java.text.Normalizer` hỗ trợ chuẩn hóa Unicode:

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
    input,
    Normalizer.Form.NFC
);
~~~

Chọn NFC, NFD, NFKC hoặc NFKD theo hợp đồng dữ liệu và yêu cầu so sánh. Không chuẩn hóa tùy tiện mọi dữ liệu nếu hệ thống cần giữ nguyên dạng nhập ban đầu, chữ ký số hoặc byte gốc.

Charset giải quyết encoding; normalization giải quyết dạng biểu diễn tương đương của văn bản. Hai bước này có thể cùng xuất hiện trong pipeline xử lý nhưng có mục tiêu khác nhau.

## 15. Malformed input và unmappable character

Có hai loại vấn đề thường gặp khi chuyển đổi:

- **Malformed input:** dãy byte hoặc UTF-16 code unit không hợp lệ theo encoding đang dùng, ví dụ byte UTF-8 sai cấu trúc hoặc high surrogate không có low surrogate tương ứng.
- **Unmappable character:** ký tự hợp lệ trong văn bản nhưng không thể biểu diễn bằng charset đích, ví dụ ký tự Unicode không có trong một charset đơn byte cũ.

Một số API tiện dụng có thể thay dữ liệu lỗi bằng ký tự thay thế theo chính sách mặc định. Nếu dữ liệu cần được bảo toàn hoặc phải từ chối khi lỗi, dùng `CharsetEncoder`/`CharsetDecoder` và đặt `CodingErrorAction.REPORT`.

Ví dụ encoder strict:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    ByteBuffer bytes = encoder.encode(CharBuffer.wrap(text));
    // ghi bytes sau khi encoding thành công
} catch (CharacterCodingException e) {
    // từ chối hoặc báo lỗi dữ liệu đầu vào
}
~~~

Decoder strict dùng cấu hình tương tự:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

String decoded = decoder.decode(ByteBuffer.wrap(bytes)).toString();
~~~

`decode()` có thể ném `CharacterCodingException`. Chọn `REPORT` khi cần phát hiện dữ liệu lỗi; chọn `REPLACE` chỉ khi yêu cầu sản phẩm cho phép thay thế và việc mất thông tin đã được chấp nhận.

## 16. Round-trip: encode rồi decode phải dùng cùng charset

Với chuỗi well-formed và charset có thể biểu diễn đầy đủ dữ liệu, encode rồi decode bằng cùng charset phải khôi phục nội dung ban đầu:

~~~java
import java.nio.charset.StandardCharsets;

String original = "Xin chào " + new String(Character.toChars(0x1F600));

byte[] bytes = original.getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);

System.out.println(original.equals(restored)); // true
~~~

Điều kiện để round-trip giữ nguyên:

- Encoder và decoder dùng cùng charset và cùng quy ước byte order.
- Charset có thể biểu diễn nội dung.
- Không có bước normalization hoặc biến đổi nội dung ngoài ý muốn.
- Không có malformed input bị thay thế.
- Không bỏ hoặc thêm BOM trái với hợp đồng file.

Nếu encode bằng một charset rồi decode bằng charset khác, kết quả không được bảo đảm. Nếu encoding đích không biểu diễn được một ký tự, byte có thể chứa replacement theo chính sách API hoặc encoder strict sẽ báo lỗi.

Đừng chỉ kiểm tra file có được tạo ra hay không. Hãy đọc lại bằng charset đã quy định và so sánh nội dung khi cần xác nhận pipeline I/O.

## 17. Mã hóa source code khác mã hóa dữ liệu runtime

Encoding của file mã nguồn Java là một vấn đề khác với encoding của file dữ liệu mà chương trình đọc/ghi.

Ví dụ, file `.java` có thể được lưu bằng UTF-8 và compiler cần biết cách giải mã source:

~~~text
javac -encoding UTF-8 Example.java
~~~

Trong khi đó, chương trình có thể đọc một file dữ liệu bằng UTF-16LE hoặc ghi một giao thức bằng UTF-8. Việc source code được lưu bằng UTF-8 không tự động buộc mọi file runtime phải dùng UTF-8, và ngược lại.

Với build hiện đại, cấu hình source encoding rõ ràng trong build tool và đảm bảo IDE/CI dùng cùng quy tắc. Với file runtime, truyền charset rõ ràng vào API I/O.

Không dựa vào encoding mặc định của editor hoặc máy build để xác định encoding của dữ liệu production.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ String là byte UTF-8 | Đọc sai mô hình dữ liệu | Phân biệt String và byte[] |
| Nghĩ JVM luôn lưu String bằng char[] | Phụ thuộc chi tiết triển khai | Dùng hợp đồng API UTF-16, không dựa vào layout nội bộ |
| Dùng getBytes() không truyền charset | Kết quả phụ thuộc default charset | Truyền charset theo đặc tả |
| Dùng new String(bytes) không truyền charset | Có thể giải mã sai dữ liệu | Dùng charset đã dùng khi encode |
| Giải mã UTF-8 bằng UTF-16 | Mojibake hoặc ký tự thay thế | Đồng bộ charset giữa hai phía |
| Dùng String.length() để tính byte | Giới hạn payload sai | Encode rồi đo byte hoặc dùng encoder |
| Ghi từng char trực tiếp thành byte | Mất dữ liệu Unicode | Dùng Writer/CharsetEncoder |
| Không phân biệt UTF-16BE và UTF-16LE | Đảo byte trong mỗi code unit | Chọn byte order theo format |
| Tự loại bỏ mọi U+FEFF | Xóa nhầm ký tự nội dung | Xử lý BOM ở đầu file theo đặc tả |
| Nghĩ UTF-8 cần BOM | Tạo phụ thuộc không cần thiết | Dùng UTF-8 không BOM trừ khi format yêu cầu |
| Nghĩ encoding tự chuẩn hóa dấu | So sánh chuỗi không như mong đợi | Dùng Normalizer theo hợp đồng |
| Bỏ qua malformed input | Dữ liệu bị thay thế âm thầm | Dùng encoder/decoder strict khi cần |
| Nghĩ source encoding quyết định runtime file encoding | Đọc/ghi file production sai charset | Cấu hình riêng cho source và I/O |

## 19. Ví dụ thực hành: đọc và ghi văn bản UTF-8

Ví dụ dùng API NIO hiện đại, chỉ định UTF-8 ở cả hai chiều:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

public final class Utf8FileExample {

    public static void main(String[] args) throws IOException {
        Path path = Paths.get("message.txt");

        String content = "Xin chào "
            + new String(Character.toChars(0x1F600))
            + System.lineSeparator();

        Files.writeString(
            path,
            content,
            StandardCharsets.UTF_8
        );

        String restored = Files.readString(
            path,
            StandardCharsets.UTF_8
        );

        if (!content.equals(restored)) {
            throw new IllegalStateException("Round-trip không khớp");
        }

        System.out.println("Đã ghi và đọc lại UTF-8 thành công");
    }
}
~~~

`Files.writeString` và `Files.readString` yêu cầu Java 11+. Với Java 7 đến Java 10, dùng `Files.newBufferedWriter` và `Files.newBufferedReader` với `StandardCharsets.UTF_8`. Với Java 5, dùng `OutputStreamWriter` và `InputStreamReader` cùng `Charset.forName("UTF-8")` như các mục trước.

Ví dụ minh họa quy trình văn bản; ứng dụng thực tế cần xác định chính sách ghi đè/nối file, quyền truy cập, kích thước file và xử lý lỗi theo yêu cầu.

## 20. Bài tập tự kiểm tra

### Bài 1 — String và byte

`String.length()` có trả số byte UTF-8 khi ghi file không?

**Đáp án:** Không. Nó trả số UTF-16 code unit theo API String. Số byte phụ thuộc charset và nội dung.

### Bài 2 — Cùng nội dung, byte khác nhau

Vì sao `"A"` có byte UTF-8 là `41` nhưng UTF-16BE là `00 41`?

**Đáp án:** UTF-8 và UTF-16BE là hai encoding khác nhau cho cùng code point. Charset quyết định số byte và thứ tự byte.

### Bài 3 — Default charset

Vì sao không nên dùng `getBytes()` cho file có format quy định UTF-8?

**Đáp án:** Overload này dùng default charset của JVM. Phải truyền UTF-8 rõ ràng để kết quả nhất quán.

### Bài 4 — UTF-16 byte order

`UTF-16BE` và `UTF-16LE` khác nhau ở điểm nào?

**Đáp án:** Chúng quy định thứ tự byte trong mỗi UTF-16 code unit: big-endian và little-endian.

### Bài 5 — BOM

UTF-8 có bắt buộc BOM để decoder nhận biết encoding không?

**Đáp án:** Không. UTF-8 tự xác định cấu trúc byte. Một số định dạng hoặc công cụ có thể thêm BOM theo quy ước riêng.

### Bài 6 — Strict decoding

Khi cần từ chối byte UTF-8 malformed thay vì thay bằng ký tự thay thế, nên dùng chính sách nào?

**Đáp án:** Cấu hình `CharsetDecoder` với `CodingErrorAction.REPORT`.

### Bài 7 — Normalization

Hai chuỗi nhìn giống nhau có thể khác nhau dù cùng được encode UTF-8 không?

**Đáp án:** Có. Một chuỗi có thể dùng code point dựng sẵn, chuỗi kia dùng base character cộng combining mark. Charset không tự chuẩn hóa; dùng `Normalizer` nếu hợp đồng yêu cầu.

### Bài 8 — Source và runtime

File source Java được lưu UTF-8 có bắt buộc file runtime cũng UTF-8 không?

**Đáp án:** Không. Source encoding và charset của dữ liệu runtime là hai cấu hình độc lập.

## 21. Ghi nhớ khi áp dụng trong Java hiện đại

**`String` và file byte thuộc hai lớp khác nhau.** Java String có mô hình API UTF-16 code unit, còn charset quy định cách mã hóa văn bản thành byte. JVM có thể tối ưu cách lưu vật lý String, nhưng điều đó không quyết định encoding của file.

Luôn chọn charset theo hợp đồng dữ liệu. Dùng `Charset.forName("UTF-8")` với API Java 5, `StandardCharsets.UTF_8` từ Java 7 trở đi và các API `Files` hiện đại khi phù hợp. Chỉ định charset ở cả chiều đọc và ghi; tránh phụ thuộc default charset. UTF-8 không cần BOM, còn UTF-16 có quy tắc byte order cần được xác định rõ.

Khi dữ liệu phải được bảo toàn, dùng encoder/decoder với `CodingErrorAction.REPORT` để phát hiện malformed hoặc unmappable input. Kiểm tra round-trip bằng đúng charset, xử lý BOM theo định dạng, và nhớ normalization là bước riêng với encoding. Những nguyên tắc này giúp dữ liệu Unicode nhất quán giữa bộ nhớ, file, môi trường triển khai và hệ thống trao đổi.



