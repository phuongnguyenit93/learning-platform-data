# Lựa chọn bộ mã ký tự khi đọc dữ liệu

`Scanner` đọc dữ liệu từ file, `InputStream` hoặc channel theo hai giai đoạn: giải mã byte thành ký tự, sau đó tách ký tự thành token theo delimiter. Charset quyết định byte nào tương ứng với ký tự nào; nó không quyết định token được tách theo dấu cách, dấu phẩy hay biểu thức nào.

Khi nguồn đầu vào là dữ liệu byte, hãy chọn charset theo hợp đồng của file hoặc giao thức. Với văn bản UTF-8, dùng charset UTF-8 tường minh để kết quả không phụ thuộc cấu hình máy chạy. Khi nguồn đã là `Reader` hoặc một `Readable` khác, dữ liệu đã được giải mã trước đó; `Scanner` không nhận thêm charset cho nguồn dạng ký tự.

## 1. Charset nằm ở ranh giới byte và character

File văn bản và network stream thường cung cấp byte. Java cần một charset để giải mã các byte đó thành ký tự Unicode:

```text
File / InputStream / byte channel
              |
              v
        Charset decoder
              |
              v
       Reader / characters
              |
              v
           Scanner
              |
              v
       Tokens / values
```

Hai bước cuối có trách nhiệm khác nhau:

- **Decoding:** chuyển byte thành ký tự theo charset, ví dụ UTF-8.
- **Tokenization:** chia chuỗi ký tự thành token theo delimiter, mặc định là khoảng trắng.

Ví dụ, chuỗi UTF-8 chứa `Hồ Chí Minh` phải được giải mã đúng trước khi `Scanner` tách token. Nếu dùng sai charset, token có thể chứa ký tự sai hoặc ký tự thay thế; thay delimiter sẽ không sửa được lỗi decoding.

## 2. Các constructor Scanner nhận charset

`Scanner` có constructor cho nguồn byte và cho nguồn ký tự. Với nguồn byte, có thể chỉ định charset trực tiếp:

| Nguồn | Constructor có charset | Phiên bản |
| --- | --- | --- |
| `File` | `Scanner(File, String charsetName)` | Java 5 |
| `InputStream` | `Scanner(InputStream, String charsetName)` | Java 5 |
| `ReadableByteChannel` | `Scanner(ReadableByteChannel, String charsetName)` | Java 5 |
| `Path` | `Scanner(Path, String charsetName)` | Java 7 |
| `File`, `InputStream`, `Path`, `ReadableByteChannel` | Các overload nhận `Charset` | Java 10 |

Các overload nhận `String charsetName` vẫn là API hợp lệ. Với code hiện đại, overload nhận `Charset` có lợi thế kiểu dữ liệu rõ ràng và tránh truyền tên charset sai chính tả.

Ví dụ dùng `File` và charset name:

```java
File inputFile = new File("customers.txt");
Scanner scanner = new Scanner(inputFile, "UTF-8");
try {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        process(line);
    }
} finally {
    scanner.close();
}
```

Constructor này có từ Java 5 và vẫn có thể dùng khi dự án phải giữ baseline cũ. Với dự án mới, ưu tiên overload nhận `Charset` nếu runtime mục tiêu hỗ trợ.

## 3. Dùng Charset và StandardCharsets trong Java hiện đại

`Charset` biểu diễn một bộ mã ký tự. `StandardCharsets` cung cấp hằng số cho các charset chuẩn như UTF-8, UTF-16, UTF-16BE và UTF-16LE; lớp này có từ Java 7. Với file văn bản mới và giao thức hiện đại, UTF-8 thường là lựa chọn mặc định phù hợp khi đặc tả không quy định encoding khác.

Trên Java 10 trở lên, có thể truyền `Charset` trực tiếp cho `Scanner`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

Path path = Paths.get("customers.txt");

try (Scanner scanner =
        new Scanner(path, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        process(line);
    }
}
```

Đoạn code dùng:

- `Path` và `Paths` từ Java 7.
- `StandardCharsets.UTF_8` từ Java 7.
- try-with-resources từ Java 7.
- Constructor `Scanner(Path, Charset)` từ Java 10.

Nếu runtime là Java 7 đến Java 9, dùng `Scanner(Path, StandardCharsets.UTF_8.name())`. Nếu baseline là Java 5 hoặc Java 6, dùng constructor nhận tên charset với `File` hoặc `InputStream`, ví dụ `"UTF-8"`.

### 3.1. Đọc từ InputStream

Với nguồn byte không phải file, chỉ định charset tương tự:

```java
InputStream input = openRemoteData();

try (Scanner scanner =
        new Scanner(input, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
}
```

Constructor nhận `Charset` trong ví dụ này yêu cầu Java 10+. Trên Java 5 đến Java 9, dùng `new Scanner(input, "UTF-8")`.

Nếu stream được quản lý bởi thành phần khác, cần thống nhất quyền sở hữu tài nguyên. `Scanner.close()` đóng nguồn underlying nếu nguồn đóng được; không đóng scanner bọc `System.in` hoặc stream dùng chung khi ứng dụng còn cần đọc tiếp.

## 4. Nguồn đã là ký tự thì không chọn charset ở Scanner

Các constructor `Scanner(Readable)` và `Scanner(String)` nhận dữ liệu đã ở dạng ký tự. Charset phải được chọn ở bước tạo `Reader` hoặc bước giải mã trước đó:

```java
Reader reader = new InputStreamReader(
        inputStream, StandardCharsets.UTF_8);

Scanner scanner = new Scanner(reader);
```

Ở đây `InputStreamReader` chịu trách nhiệm giải mã byte theo UTF-8; `Scanner` chỉ đọc ký tự và tách token. Không có constructor `Scanner(Reader, Charset)` vì `Reader` đã cung cấp ký tự.

Tương tự:

```java
String text = "Hồ Chí Minh, Việt Nam";
Scanner scanner = new Scanner(text);
```

Một `String` trong Java đã là chuỗi UTF-16 code unit trong bộ nhớ. Không thể thay charset của `Scanner` để thay đổi cách chuỗi này được diễn giải; charset chỉ có ý nghĩa khi chuyển đổi giữa byte và ký tự.

## 5. Không phụ thuộc charset mặc định khi định dạng dữ liệu đã được quy định

Các constructor không nhận charset, ví dụ `Scanner(File)` hoặc `Scanner(InputStream)`, sử dụng charset mặc định của JVM. Charset mặc định có thể khác giữa môi trường hoặc phiên bản runtime:

- Trước Java 18, charset mặc định thường phụ thuộc môi trường hệ điều hành và cấu hình JVM.
- Từ Java 18, UTF-8 là charset mặc định trong cấu hình thông thường theo thay đổi chuẩn hóa của JDK; chế độ tương thích hoặc cấu hình runtime vẫn có thể ảnh hưởng hành vi.
- Dữ liệu file/giao thức có charset được quy định nên được đọc bằng charset tường minh, không dựa vào mặc định của máy.

Ví dụ dễ gây phụ thuộc môi trường:

```java
Scanner scanner = new Scanner(new File("customers.txt"));
```

Nếu file luôn được tạo theo UTF-8, hãy ghi rõ:

```java
Scanner scanner = new Scanner(
        new File("customers.txt"),
        StandardCharsets.UTF_8);
```

Ví dụ thứ hai dùng overload `File, Charset` từ Java 10. Với baseline thấp hơn, dùng `"UTF-8"` ở overload nhận tên charset.

`Charset.defaultCharset()` hữu ích khi ứng dụng thực sự muốn tuân theo charset mặc định của môi trường, chẳng hạn đọc một input tương tác được quy định theo môi trường triển khai. Không dùng nó cho format dữ liệu cần trao đổi ổn định giữa nhiều máy.

## 6. Chọn charset theo hợp đồng dữ liệu

Charset phải khớp với cách dữ liệu được mã hóa ở phía tạo dữ liệu:

| Loại dữ liệu | Cách chọn charset |
| --- | --- |
| File UTF-8 do ứng dụng tạo | Dùng UTF-8 tường minh |
| Payload văn bản của giao thức | Theo charset được giao thức hoặc header quy định |
| File do hệ thống khác xuất | Xác định encoding từ đặc tả hoặc metadata của file |
| InputStream từ API đã trả `Reader` | Charset đã được chọn ở tầng tạo Reader |
| Nội dung `String` có sẵn trong JVM | Không cần chọn charset ở Scanner |
| Input tương tác phụ thuộc môi trường | Chỉ dùng charset mặc định nếu hợp đồng của input quy định như vậy |

Không suy đoán charset chỉ từ ngôn ngữ văn bản hoặc phần mở rộng file. Hai file có phần mở rộng `.txt` có thể dùng encoding khác nhau. Nếu nguồn dữ liệu không công bố charset, cần thống nhất với bên tạo dữ liệu hoặc bổ sung metadata; đoán encoding có thể tạo lỗi khó phát hiện.

## 7. Charset và delimiter là hai cấu hình độc lập

Sau khi byte được giải mã thành ký tự, `Scanner` mới áp dụng delimiter để tách token. Mặc định delimiter là whitespace:

```java
String data = "An 25\nBinh 31";
Scanner scanner = new Scanner(data);

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
```

Charset không làm thay đổi delimiter. Ngược lại, `useDelimiter()` không sửa được ký tự bị giải mã sai:

```java
Scanner scanner = new Scanner(input, StandardCharsets.UTF_8);
scanner.useDelimiter(",");
```

Trong ví dụ, UTF-8 quyết định cách đọc byte; dấu phẩy quyết định ranh giới token. `useLocale()` lại ảnh hưởng cách phân tích số và giá trị theo locale, không thay đổi charset.

## 8. Khi nào nên tạo Reader trước Scanner?

Tạo `Reader` trước rồi truyền cho `Scanner` khi cần kiểm soát decoding chi tiết hơn constructor Scanner, hoặc khi một tầng khác đã chịu trách nhiệm mở và cấu hình stream:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

Reader reader = new InputStreamReader(inputStream, decoder);
Scanner scanner = new Scanner(reader);
```

Ví dụ cấu hình decoder báo lỗi khi gặp chuỗi byte không hợp lệ hoặc ký tự không thể ánh xạ. Đây là lựa chọn phù hợp khi dữ liệu cần được xác thực nghiêm ngặt thay vì chấp nhận ký tự thay thế.

Nếu dùng constructor Scanner trực tiếp với charset, API tiện lợi hơn nhưng không cung cấp tham số để cấu hình riêng hành vi malformed/unmappable input. Khi yêu cầu decoding nghiêm ngặt, tạo `CharsetDecoder` và `Reader` trước.

Một chi tiết quan trọng: `Scanner` ghi nhận `IOException` từ nguồn đọc thay vì luôn ném trực tiếp exception đó ra khỏi các phương thức đọc token. Sau khi đọc xong, kiểm tra `ioException()` để phát hiện lỗi decoding hoặc I/O:

```java
try (Scanner scanner = new Scanner(reader)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    IOException readFailure = scanner.ioException();
    if (readFailure != null) {
        throw readFailure;
    }
}
```

Đoạn code cần import `java.io.IOException`. Nếu bỏ qua `ioException()`, ứng dụng có thể hiểu nhầm việc đọc dừng sớm do lỗi decoding là file đã kết thúc bình thường.

### 8.1. Xử lý byte không hợp lệ

Một byte sequence không hợp lệ theo charset đã chọn có thể dẫn đến ký tự thay thế trong đường đọc dùng decoder với replacement action. Điều này có thể khiến chương trình vẫn đọc được token nhưng nội dung đã bị biến đổi.

Với dữ liệu quan trọng như mã định danh, chữ ký, dữ liệu tài chính hoặc file trao đổi có schema:

- Chọn charset chính xác theo hợp đồng.
- Cân nhắc decoder với `CodingErrorAction.REPORT`.
- Phát hiện và báo lỗi decoding thay vì âm thầm chấp nhận ký tự thay thế.
- Không tự thử lần lượt nhiều charset rồi chọn kết quả “trông có vẻ đúng” nếu dữ liệu cần tính toàn vẹn.

## 9. BOM và ký tự đầu file

Một số file có byte order mark (BOM) ở đầu. Với UTF-8, BOM là một chuỗi byte mở đầu có thể được giải mã thành ký tự U+FEFF. Không nên mặc định rằng `Scanner` tự loại bỏ BOM khỏi token đầu tiên.

Nếu định dạng file cho phép UTF-8 BOM, hãy xử lý rõ ở ranh giới đọc:

```java
String firstToken = scanner.next();
if (!firstToken.isEmpty() && firstToken.charAt(0) == '\uFEFF') {
    firstToken = firstToken.substring(1);
}
```

Đoạn minh họa chỉ xử lý token đầu tiên khi BOM được giải mã thành ký tự đầu token. Với file có cấu trúc dòng hoặc header, có thể đọc dòng đầu rồi loại BOM ở đầu dòng trước khi parse. Nếu format quy định không có BOM, nên từ chối hoặc ghi nhận dữ liệu sai hợp đồng thay vì âm thầm sửa.

## 10. Quản lý vòng đời nguồn đọc

`Scanner` có thể đóng nguồn underlying khi gọi `close()`. Cần phân biệt nguồn do method sở hữu và nguồn dùng chung:

```java
Path path = Paths.get("input.txt");
try (Scanner scanner =
        new Scanner(path, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
}
```

Đây là trường hợp scanner mở file và sở hữu tài nguyên, nên try-with-resources phù hợp.

Với `System.in`, scanner thường sống theo vòng đời ứng dụng:

```java
Scanner console = new Scanner(System.in, StandardCharsets.UTF_8);
String command = console.nextLine();
dispatch(command);
// Không đóng console ở đây nếu ứng dụng còn cần System.in.
```

Không tạo nhiều `Scanner` độc lập cùng đọc một `InputStream`. Scanner có thể đọc trước dữ liệu để tokenization; nhiều reader cùng tiêu thụ một nguồn sẽ khiến dữ liệu bị lấy mất hoặc thứ tự đọc khó dự đoán.

## 11. Scanner hay BufferedReader?

`Scanner` thuận tiện khi cần token, số, delimiter và kiểm tra `hasNext...()`. Nếu chỉ đọc từng dòng văn bản lớn, `BufferedReader` thường đơn giản và phù hợp hơn:

| Nhu cầu | Lựa chọn |
| --- | --- |
| Tách token theo whitespace hoặc delimiter | `Scanner` |
| Parse int, long, double trực tiếp từ token | `Scanner` |
| Đọc từng dòng để tự parse | `BufferedReader` |
| Đọc file UTF-8 thành dòng với charset rõ ràng | `Files.newBufferedReader(path, UTF_8)` |
| Kiểm soát decoder malformed input | `InputStreamReader` với `CharsetDecoder` |

Ví dụ đọc dòng bằng `Files.newBufferedReader()`:

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

Không chọn `Scanner` chỉ vì nó có thể đọc mọi nguồn. Hãy chọn theo cách ứng dụng cần tiêu thụ dữ liệu; cả hai cách đều cần charset phù hợp khi nguồn là byte.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `Scanner(File)` cho file có encoding đã biết | Kết quả phụ thuộc charset mặc định | Truyền charset tường minh |
| Cho rằng `useDelimiter()` sửa lỗi tiếng Việt | Delimiter chỉ tách ký tự sau decoding | Sửa charset ở nguồn byte |
| Truyền charset cho `Scanner(Reader)` | Không có overload như vậy; Reader đã giải mã | Chọn charset khi tạo Reader |
| Dùng tên charset sai | Constructor có thể ném lỗi lúc tạo Scanner | Dùng `StandardCharsets` hoặc tên chuẩn đã kiểm chứng |
| Nghĩ Java 18 mặc định UTF-8 thì không cần chỉ định | File có hợp đồng riêng vẫn có thể khác charset mặc định | Đọc theo encoding được quy định |
| Bỏ qua BOM | Token/header đầu có thể bắt đầu bằng U+FEFF | Xử lý BOM theo format file |
| Chấp nhận byte sai mà không kiểm tra | Ký tự thay thế có thể làm dữ liệu sai âm thầm | Dùng decoder `REPORT` và kiểm tra `ioException()` khi cần strict validation |
| Đóng Scanner bọc `System.in` quá sớm | Đóng luôn standard input | Quản lý ownership và chỉ đóng khi không còn dùng |
| Nhiều Scanner cùng đọc một stream | Scanner có thể đọc trước và lấy mất dữ liệu của nhau | Một reader duy nhất chịu trách nhiệm stream |
| Dùng Scanner cho file lớn chỉ để đọc dòng | Tốn chi phí tokenization không cần thiết | Cân nhắc `BufferedReader` |
| Nhầm charset với locale | Số thập phân có thể parse sai dù text decoding đúng | Chọn charset và locale độc lập |

## 13. Bài tập thực hành

### Bài 1 — File UTF-8

Một file được đặc tả là UTF-8. Nên dùng `new Scanner(file)` hay constructor có charset?

**Đáp án:** dùng constructor có charset, ví dụ `new Scanner(file, "UTF-8")` trên Java 5+ hoặc overload nhận `StandardCharsets.UTF_8` từ Java 10. Điều này giữ cách đọc nhất quán theo hợp đồng file.

### Bài 2 — Reader đã giải mã

Một `InputStreamReader` đã được tạo với UTF-8. Có cần truyền charset lần nữa cho `new Scanner(reader)` không?

**Đáp án:** không. Reader đã cung cấp ký tự; Scanner chỉ token hóa nội dung đó.

### Bài 3 — Lỗi tiếng Việt

File hiển thị `Hồ Chí Minh` thành ký tự sai. Đổi delimiter từ whitespace sang dấu phẩy có sửa được không?

**Đáp án:** không. Đây là lỗi decoding; cần xác định charset thực tế và chọn đúng charset khi mở nguồn byte.

### Bài 4 — Java 5 và Java hiện đại

Dự án biên dịch trên Java 5 cần chỉ định UTF-8 cho file. Có thể dùng `StandardCharsets.UTF_8` không?

**Đáp án:** không, `StandardCharsets` chỉ có từ Java 7. Dùng overload nhận tên charset như `new Scanner(file, "UTF-8")`. Trên Java 10+, có thể dùng overload nhận `Charset`.

### Bài 5 — Byte sequence không hợp lệ

Ứng dụng cần từ chối file có byte sequence không hợp lệ theo UTF-8. Constructor Scanner nhận charset có đủ để cấu hình `CodingErrorAction.REPORT` không?

**Đáp án:** không có tham số decoder trong constructor đó. Tạo `CharsetDecoder` với `REPORT`, bọc nguồn byte bằng `InputStreamReader`, rồi truyền Reader vào Scanner.

### Bài 6 — BOM

Token đầu tiên của file UTF-8 có ký tự U+FEFF trước tên cột. Vì sao cần xử lý?

**Đáp án:** BOM có thể được giải mã thành ký tự đầu token; Scanner không nên được giả định là tự loại bỏ nó. Xử lý ở đầu file theo quy định format.

### Bài 7 — Scanner hay BufferedReader

Một file rất lớn chỉ cần đọc từng dòng và chuyển nguyên dòng cho parser khác. Lựa chọn nào thường phù hợp hơn?

**Đáp án:** `BufferedReader` thường đơn giản hơn vì không cần tokenization. Vẫn chỉ định charset khi mở reader, ví dụ `Files.newBufferedReader(path, StandardCharsets.UTF_8)`.

## Ghi nhớ

- Charset giải mã byte thành ký tự; delimiter của Scanner tách ký tự thành token. Hai cấu hình độc lập.
- Với `File`, `InputStream` hoặc byte channel, chọn charset theo hợp đồng dữ liệu; tránh phụ thuộc charset mặc định.
- Constructor nhận tên charset có từ Java 5; `StandardCharsets` có từ Java 7; overload Scanner nhận `Charset` có từ Java 10.
- `Scanner(Readable)` và `Scanner(String)` nhận ký tự đã có, nên charset phải được chọn ở tầng tạo Reader hoặc trước đó.
- Từ Java 18, UTF-8 là charset mặc định trong cấu hình thông thường; vẫn nên chỉ định encoding rõ ràng cho file và giao thức.
- Nếu cần từ chối byte sequence sai, tạo `CharsetDecoder` với `CodingErrorAction.REPORT` rồi bọc bằng Reader.
- Xử lý BOM theo format file; không giả định Scanner tự loại bỏ BOM.
- `Scanner.close()` có thể đóng nguồn underlying; quản lý ownership, đặc biệt với `System.in` và stream dùng chung.
- Dùng Scanner cho tokenization; cân nhắc BufferedReader khi chỉ cần đọc dòng hoặc xử lý file lớn.
