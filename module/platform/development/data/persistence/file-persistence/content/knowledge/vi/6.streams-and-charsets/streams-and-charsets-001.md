# Phân biệt luồng byte và luồng ký tự

Khi lưu trữ dữ liệu bằng tệp trong Java, một quyết định nền tảng là chọn cách đọc và ghi dữ liệu: theo byte hay theo ký tự. Hai cách này liên quan với nhau nhưng giải quyết hai loại dữ liệu khác nhau. Luồng byte chuyển các giá trị byte mà không diễn giải nội dung; luồng ký tự chuyển văn bản giữa chuỗi byte trong tệp và các ký tự Java thông qua một bảng mã (charset).

Nếu dùng luồng ký tự cho tệp nhị phân, dữ liệu có thể bị biến đổi hoặc hỏng. Nếu đọc văn bản bằng luồng byte rồi tự chuyển từng byte thành **char**, chương trình có thể làm sai những ký tự được mã hóa bằng nhiều byte. Hiểu đúng ranh giới giữa byte, ký tự và charset giúp ứng dụng lưu dữ liệu ổn định trên nhiều máy và hệ điều hành.

## 1. Tệp lưu byte, còn văn bản cần cách diễn giải

Ở mức hệ thống tệp, nội dung tệp là một dãy byte. Một tệp ảnh PNG, tệp ZIP, tệp PDF hay tệp JSON đều được lưu dưới dạng byte. Điểm khác nhau nằm ở quy tắc diễn giải các byte đó:

- Với dữ liệu nhị phân, byte được hiểu theo cấu trúc của định dạng: chữ ký tệp, trường số, bảng màu, phần nén, checksum...
- Với dữ liệu văn bản, byte được giải mã theo một charset như UTF-8 để tạo ra chuỗi ký tự mà con người đọc được.

Có thể hình dung luồng xử lý văn bản như sau:

~~~mermaid
flowchart LR
    A["Byte trong tệp"] --> B["Decoder theo charset"]
    B --> C["Ký tự Java / String"]
    C --> D["Ứng dụng xử lý văn bản"]
    D --> E["Writer / Encoder"]
    E --> F["Byte được ghi ra tệp"]
~~~

Luồng byte làm việc ở hai đầu của phần dữ liệu lưu trữ. Luồng ký tự thêm bước giải mã khi đọc và mã hóa khi ghi. Chính bước chuyển đổi này là lý do cần chọn charset rõ ràng.

## 2. Luồng byte là gì?

Luồng byte là một chuỗi dữ liệu được đọc hoặc ghi dưới dạng byte. Trong Java, hai lớp trừu tượng gốc là:

- **InputStream:** đọc byte từ nguồn dữ liệu.
- **OutputStream:** ghi byte đến đích dữ liệu.

Các lớp này không tự hiểu nội dung là văn bản, ảnh, âm thanh hay dữ liệu có cấu trúc. Chúng chỉ cung cấp byte cho ứng dụng.

Một số lớp thường gặp:

| Lớp | Vai trò |
|---|---|
| **FileInputStream** | Đọc byte từ tệp |
| **FileOutputStream** | Ghi byte vào tệp |
| **BufferedInputStream** | Đọc byte qua bộ đệm |
| **BufferedOutputStream** | Ghi byte qua bộ đệm |
| **ByteArrayInputStream** | Đọc byte từ một mảng trong bộ nhớ |
| **ByteArrayOutputStream** | Thu byte vào một mảng trong bộ nhớ |
| **DataInputStream** | Đọc các kiểu dữ liệu nguyên thủy từ luồng byte theo định dạng nhị phân |
| **DataOutputStream** | Ghi các kiểu dữ liệu nguyên thủy ra luồng byte theo định dạng nhị phân |

### Đọc một byte

Phương thức **InputStream.read()** trả về một giá trị **int**:

- Từ **0** đến **255** nếu đọc được một byte. Giá trị được mở rộng thành số nguyên không dấu để không nhầm byte **0xFF** với dấu hiệu kết thúc.
- **-1** nếu đã đến cuối luồng (EOF).

Ví dụ:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "sample.bin");

try (InputStream input = Files.newInputStream(file)) {
    int value;
    while ((value = input.read()) != -1) {
        System.out.printf("%02X ", value);
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể đọc tệp nhị phân", e);
}
~~~

Biến nhận kết quả phải là **int**, không phải **byte**, vì **-1** được dành riêng cho EOF. Nếu ép kết quả về **byte** trước khi kiểm tra, byte có giá trị **0xFF** có thể bị nhầm với EOF.

### Đọc theo mảng byte

Đọc từng byte một thường không hiệu quả. Phương thức **read(byte[])** cho phép đọc một nhóm byte vào bộ đệm:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "sample.bin");
byte[] buffer = new byte[8192];

try (InputStream input = Files.newInputStream(file)) {
    int count;
    while ((count = input.read(buffer)) != -1) {
        // Chỉ xử lý buffer[0] đến buffer[count - 1].
        processBytes(buffer, 0, count);
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể đọc dữ liệu", e);
}
~~~

**read(buffer)** có thể trả về ít byte hơn kích thước mảng. Vì vậy, chỉ xử lý đúng số lượng **count** mà phương thức trả về. Không giả định mỗi lần đọc đều lấp đầy toàn bộ bộ đệm.

**processBytes** trong ví dụ đại diện cho hàm xử lý của ứng dụng. Khi viết mã thực tế, hãy truyền đúng phần mảng đã đọc; các vị trí còn lại có thể chứa dữ liệu từ lần đọc trước.

### Ghi byte

**OutputStream.write(byte[], offset, length)** ghi đúng đoạn byte được chỉ định:

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "sample.bin");
byte[] content = {0x50, 0x4B, 0x03, 0x04};

try (OutputStream output = Files.newOutputStream(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {
    output.write(content);
} catch (IOException e) {
    throw new IllegalStateException("Không thể ghi tệp nhị phân", e);
}
~~~

Bốn byte trong ví dụ là phần đầu thường gặp của một tệp ZIP. Luồng byte ghi nguyên giá trị byte đó mà không chuyển chúng thành ký tự.

## 3. Luồng ký tự là gì?

Luồng ký tự làm việc với văn bản thay vì byte thô. Trong Java, hai lớp trừu tượng gốc là:

- **Reader:** đọc ký tự từ nguồn văn bản.
- **Writer:** ghi ký tự đến đích văn bản.

Các lớp này thường được dùng khi ứng dụng xử lý JSON, CSV, XML, tệp cấu hình, nhật ký hoặc nội dung văn bản khác.

Một số lớp thường gặp:

| Lớp | Vai trò |
|---|---|
| **FileReader** | Đọc văn bản từ tệp |
| **FileWriter** | Ghi văn bản vào tệp |
| **BufferedReader** | Đọc ký tự qua bộ đệm, có thêm **readLine()** |
| **BufferedWriter** | Ghi ký tự qua bộ đệm, có thêm **newLine()** |
| **StringReader** | Đọc ký tự từ một **String** |
| **StringWriter** | Thu ký tự vào một vùng đệm dạng **String** |
| **InputStreamReader** | Chuyển byte từ **InputStream** thành ký tự theo charset |
| **OutputStreamWriter** | Mã hóa ký tự thành byte rồi ghi vào **OutputStream** |

**Reader.read()** cũng trả về **int**: giá trị từ **0** đến **65535** đại diện một đơn vị mã UTF-16 (code unit), hoặc **-1** khi hết luồng. Điều này không có nghĩa mỗi lần đọc là một ký tự Unicode hoàn chỉnh. Một ký tự ngoài Basic Multilingual Plane, chẳng hạn emoji, có thể được biểu diễn bằng một cặp surrogate gồm hai đơn vị **char**.

Ví dụ:

~~~java
String text = "Aé😀";

System.out.println(text.length()); // 4 đơn vị char UTF-16
System.out.println(text.codePointCount(0, text.length())); // 3 code point
~~~

Vì thế, **char** trong Java không phải lúc nào cũng tương đương một ký tự mà người dùng nhìn thấy. Khi xử lý văn bản Unicode, hãy phân biệt đơn vị **char**, Unicode code point và grapheme cluster (đơn vị ký tự hiển thị).

## 4. Charset là cầu nối giữa byte và văn bản

Charset (bảng mã) xác định cách ánh xạ giữa dãy byte và các ký tự. Cùng một dãy byte có thể tạo ra văn bản khác nhau nếu được giải mã bằng charset khác nhau.

Các charset thường gặp:

| Charset | Đặc điểm |
|---|---|
| **UTF-8** | Mã hóa Unicode có độ dài từ 1 đến 4 byte cho mỗi code point; phổ biến cho tệp văn bản và trao đổi dữ liệu |
| **UTF-16** | Mã hóa Unicode bằng đơn vị 16 bit; một số code point dùng một cặp đơn vị |
| **ISO-8859-1** | Bảng mã một byte cho một phạm vi ký tự Tây Âu |
| **US-ASCII** | Bảng mã 7 bit cho tập ký tự ASCII cơ bản |

Không có quy tắc chung rằng một ký tự luôn chiếm một byte. Ví dụ chuỗi **Aé😀**:

- **A** dùng 1 byte trong UTF-8.
- **é** dùng 2 byte trong UTF-8.
- **😀** dùng 4 byte trong UTF-8.

Tổng cộng chuỗi có 3 Unicode code point, 4 đơn vị **char** UTF-16 và 7 byte UTF-8.

~~~java
import java.nio.charset.StandardCharsets;

String value = "Aé😀";

byte[] encoded = value.getBytes(StandardCharsets.UTF_8);

System.out.println(value.length()); // 4
System.out.println(value.codePointCount(0, value.length())); // 3
System.out.println(encoded.length); // 7
~~~

### Vì sao phải chỉ định charset?

Nếu ứng dụng ghi văn bản theo charset này nhưng đọc theo charset khác, nội dung có thể bị lỗi hiển thị (mojibake), mất ký tự hoặc bị thay bằng ký tự thay thế. Kết quả còn có thể khác nhau giữa máy phát triển và máy chủ nếu chương trình dựa vào charset mặc định của môi trường.

Với dữ liệu cần trao đổi hoặc lưu lâu dài, nên chọn một charset rõ ràng, thường là UTF-8:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = "Xin chào".getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);
~~~

Hai thao tác dùng cùng UTF-8 nên khôi phục đúng chuỗi ban đầu. Không nên chuyển từng byte sang **char** bằng phép ép kiểu; việc đó bỏ qua quy tắc giải mã của charset và làm sai các ký tự nhiều byte.

## 5. Đọc và ghi văn bản bằng Reader và Writer

Với tệp văn bản, Java NIO cung cấp **Files.newBufferedReader** và **Files.newBufferedWriter**. Hai phương thức này giúp chọn charset ngay tại điểm mở tệp và trả về luồng đã có bộ đệm.

### Đọc văn bản theo dòng

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "settings.txt");

try (BufferedReader reader =
         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể đọc tệp văn bản", e);
}
~~~

**readLine()** trả về nội dung một dòng và loại bỏ dấu kết thúc dòng. Nó trả về **null** khi không còn dòng nào. Nếu ứng dụng cần giữ nguyên dấu xuống dòng hoặc xử lý văn bản theo từng ký tự, hãy dùng **read(char[])** thay vì **readLine()**.

### Ghi văn bản

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "settings.txt");

try (BufferedWriter writer = Files.newBufferedWriter(
        file,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {
    writer.write("theme=dark");
    writer.newLine();
    writer.write("language=vi");
    writer.newLine();
} catch (IOException e) {
    throw new IllegalStateException("Không thể ghi tệp văn bản", e);
}
~~~

Các tùy chọn mở tệp có ý nghĩa:

- **CREATE:** tạo tệp nếu chưa tồn tại.
- **TRUNCATE_EXISTING:** xóa nội dung cũ trước khi ghi.
- **APPEND:** ghi thêm vào cuối tệp.
- **WRITE:** mở tệp để ghi.

**newLine()** ghi dấu kết thúc dòng phù hợp với môi trường chạy. Nếu định dạng yêu cầu dấu xuống dòng cố định, chẳng hạn giao thức yêu cầu LF, hãy ghi chính xác chuỗi **"\n"** thay vì phụ thuộc vào **newLine()**.

## 6. Cầu nối giữa luồng byte và luồng ký tự

Dữ liệu từ tệp hoặc socket thường đến dưới dạng byte, trong khi logic nghiệp vụ cần xử lý văn bản. Java dùng hai lớp cầu nối:

- **InputStreamReader:** nhận byte từ **InputStream**, giải mã theo charset và cung cấp ký tự qua **Reader**.
- **OutputStreamWriter:** nhận ký tự qua **Writer**, mã hóa theo charset rồi ghi byte vào **OutputStream**.

Ví dụ đọc văn bản bằng cầu nối tường minh:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "message.txt");

try (Reader reader = new BufferedReader(
        new InputStreamReader(
            Files.newInputStream(file),
            StandardCharsets.UTF_8))) {
    char[] buffer = new char[2048];
    int count;

    while ((count = reader.read(buffer)) != -1) {
        processText(buffer, 0, count);
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể giải mã văn bản", e);
}
~~~

**processText** đại diện cho logic xử lý chuỗi ký tự của ứng dụng. Trong phần lớn trường hợp đọc tệp thông thường, **Files.newBufferedReader(path, charset)** ngắn gọn hơn. Cầu nối hữu ích khi nguồn byte đến từ một API khác hoặc cần kết hợp nhiều lớp luồng.

Ví dụ ghi văn bản qua cầu nối:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "message.txt");

try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(
            Files.newOutputStream(
                file,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE),
            StandardCharsets.UTF_8))) {
    writer.write("Dữ liệu được mã hóa bằng UTF-8");
    writer.newLine();
} catch (IOException e) {
    throw new IllegalStateException("Không thể mã hóa và ghi văn bản", e);
}
~~~

**OutputStreamWriter** thực hiện chuyển đổi ký tự thành byte. **BufferedWriter** giảm số lần ghi nhỏ xuống luồng bên dưới. Khi đóng writer, bộ đệm được đẩy xuống luồng bên dưới trước khi tài nguyên được đóng.

Không tạo một **InputStreamReader** mới cho từng byte hoặc từng đoạn nhỏ của cùng một tệp. Decoder cần giữ trạng thái giữa các lần đọc để xử lý đúng chuỗi byte nhiều byte và những ký tự nằm vắt qua ranh giới bộ đệm.

## 7. Buffering không làm thay đổi loại luồng

Lớp có tiền tố **Buffered** bổ sung bộ đệm để giảm số lần truy cập nguồn hoặc đích. Nó không biến luồng byte thành luồng ký tự hay ngược lại:

- **BufferedInputStream** vẫn đọc byte.
- **BufferedOutputStream** vẫn ghi byte.
- **BufferedReader** vẫn đọc ký tự.
- **BufferedWriter** vẫn ghi ký tự.

Bộ đệm thường cải thiện hiệu năng khi đọc ghi nhiều phần nhỏ. Tuy nhiên, dữ liệu có thể còn nằm trong bộ đệm của ứng dụng sau khi lệnh **write** trả về. Cần **flush()** nếu muốn đẩy dữ liệu trong bộ đệm xuống luồng bên dưới trước khi tiếp tục; đóng luồng cũng sẽ flush theo hợp đồng của các lớp writer/buffer.

**flush()** không đồng nghĩa dữ liệu đã được đồng bộ bền vững xuống thiết bị lưu trữ. Nếu ứng dụng cần bảo đảm độ bền trước sự cố, phải thiết kế thêm cơ chế đồng bộ phù hợp, ví dụ sử dụng **FileChannel.force(...)** ở tầng byte sau khi đã đẩy writer xuống. Đây là một yêu cầu khác với việc chọn byte stream hay character stream.

## 8. Chọn loại luồng nào cho đúng?

| Nhu cầu | Nên dùng | Lý do |
|---|---|---|
| Sao chép ảnh, PDF, ZIP, âm thanh | **InputStream** / **OutputStream** | Giữ nguyên byte của định dạng |
| Đọc tệp JSON, CSV, XML, cấu hình | **Reader** / **Writer** | Cần giải mã và mã hóa văn bản |
| Đọc văn bản từ socket hoặc nguồn byte | **InputStreamReader** kết hợp **Reader** | Chọn charset ở ranh giới byte-văn bản |
| Ghi văn bản ra socket hoặc đích byte | **OutputStreamWriter** kết hợp **Writer** | Mã hóa văn bản theo charset |
| Đọc hoặc ghi định dạng nhị phân có trường số | **DataInputStream** / **DataOutputStream** | Đọc ghi kiểu dữ liệu nguyên thủy theo quy tắc nhị phân |
| Xử lý tệp lớn theo từng phần | Luồng có bộ đệm | Tránh nạp toàn bộ tệp vào RAM |

Một quy tắc thực tế:

- Nếu nội dung là định dạng nhị phân, dùng luồng byte từ đầu đến cuối.
- Nếu nội dung là văn bản, chuyển sang luồng ký tự tại ranh giới giải mã và chọn charset rõ ràng.
- Nếu ứng dụng cần kiểm tra chữ ký, checksum hoặc cấu trúc byte của một định dạng văn bản, có thể giữ thêm đường xử lý byte riêng thay vì giả định chuỗi ký tự giữ nguyên mọi chi tiết ban đầu.

### Sao chép tệp nhị phân mà không làm thay đổi nội dung

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path source = Path.of("data", "photo.png");
Path target = Path.of("backup", "photo.png");

Files.createDirectories(target.getParent());

try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(
         target,
         StandardOpenOption.CREATE,
         StandardOpenOption.TRUNCATE_EXISTING,
         StandardOpenOption.WRITE)) {

    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
} catch (IOException e) {
    throw new IllegalStateException("Không thể sao chép tệp", e);
}
~~~

Đoạn mã không giải mã dữ liệu. Mỗi đoạn byte đọc được được ghi lại nguyên trạng. Với thao tác sao chép tệp đơn giản, **Files.copy(source, target, ...)** cũng là một lựa chọn cấp cao; luồng tường minh hữu ích khi cần quan sát tiến độ, tính checksum hoặc xử lý dữ liệu theo từng phần.

## 9. Các lỗi thường gặp

### Dùng Reader để đọc tệp nhị phân

Một luồng ký tự phải giải mã byte theo charset. Byte của ảnh, ZIP hoặc dữ liệu nén không phải văn bản theo charset đó. Quá trình giải mã có thể thay đổi dữ liệu và không thể khôi phục chính xác chuỗi byte ban đầu.

### Ép từng byte thành char

Cách làm như sau là sai với văn bản Unicode nói chung:

~~~java
int value;
while ((value = input.read()) != -1) {
    char c = (char) value;
    // Xử lý c như một ký tự văn bản.
}
~~~

Một ký tự UTF-8 có thể gồm nhiều byte. Ép từng byte thành **char** tạo ra các ký tự rời rạc, không thực hiện giải mã UTF-8. Hãy dùng **InputStreamReader** hoặc API đọc văn bản của **Files**.

### Dùng charset mặc định một cách ngầm định

**FileReader** hoặc **FileWriter** khi không truyền charset có thể phụ thuộc vào charset mặc định của môi trường theo phiên bản API và JDK. Khi cùng tệp được đọc trên nhiều máy, kết quả có thể khác nhau. Dùng **StandardCharsets.UTF_8** hoặc charset được quy định trong định dạng.

### Giả định số byte bằng số ký tự

Độ dài chuỗi, số code point và số byte sau mã hóa là ba đại lượng khác nhau. Không dùng **String.length()** để suy ra kích thước tệp văn bản. Nếu cần kích thước byte của chuỗi theo UTF-8, tính trên kết quả **getBytes(StandardCharsets.UTF_8)**.

### Bỏ qua số byte thực tế đã đọc

**InputStream.read(buffer)** và **Reader.read(buffer)** có thể trả về ít phần tử hơn độ dài bộ đệm. Chỉ xử lý số lượng được trả về. Nếu xử lý cả mảng, phần chưa được ghi đè có thể chứa dữ liệu cũ.

### Quên đóng luồng hoặc flush dữ liệu

Luồng không được đóng có thể giữ tài nguyên hệ thống và dữ liệu còn trong bộ đệm. Dùng **try-with-resources** để đóng luồng tự động, kể cả khi có ngoại lệ. Nếu cần đẩy dữ liệu trước khi tiếp tục, gọi **flush()** ở đúng tầng writer hoặc output stream.

### Dùng readLine khi cần giữ định dạng nguyên gốc

**BufferedReader.readLine()** bỏ dấu kết thúc dòng. Nếu cần bảo toàn chính xác CRLF, LF hoặc các ký tự xuống dòng trong tệp gốc, hãy đọc theo mảng ký tự hoặc giữ dữ liệu ở dạng byte tùy yêu cầu.

## 10. Kiểm thử luồng byte và luồng ký tự

Kiểm thử nên xác minh cả nội dung và cách chuyển đổi. Với thư mục tạm của JUnit, có thể tạo một tệp văn bản UTF-8 rồi đọc lại bằng cùng charset:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class TextFileTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void writesAndReadsUtf8Text() throws IOException {
        String expected = "Xin chào, Việt Nam — 😀";
        Path file = temporaryDirectory.resolve("message.txt");

        Files.writeString(file, expected, StandardCharsets.UTF_8);
        String actual = Files.readString(file, StandardCharsets.UTF_8);

        assertEquals(expected, actual);
    }
}
~~~

Để kiểm tra luồng byte, có thể ghi một mảng chứa các giá trị từ **0x00** đến **0xFF**, đọc lại và so sánh bằng **assertArrayEquals**:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class BinaryFileTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void preservesAllByteValues() throws IOException {
        byte[] expected = new byte[256];
        for (int i = 0; i < expected.length; i++) {
            expected[i] = (byte) i;
        }

        Path file = temporaryDirectory.resolve("bytes.bin");
        Files.write(file, expected);

        byte[] actual = Files.readAllBytes(file);

        assertArrayEquals(expected, actual);
    }
}
~~~

Ngoài các kiểm thử trên, nên kiểm tra:

- Văn bản có dấu tiếng Việt, emoji và ký tự nằm ngoài ASCII.
- Tệp rỗng và tệp lớn hơn kích thước bộ đệm.
- Văn bản có LF và CRLF nếu ứng dụng cần xử lý hai dạng.
- Dữ liệu nhị phân có byte **0x00**, **0x80** và **0xFF**.
- Tệp bị cắt cụt hoặc không hợp lệ theo định dạng ứng dụng mong đợi.
- Đọc và ghi bằng cùng charset đã được quy định.

## 11. Nguyên tắc cần nhớ

- Tệp được lưu dưới dạng byte; luồng ký tự bổ sung bước giải mã hoặc mã hóa văn bản.
- **InputStream** và **OutputStream** dùng cho byte; **Reader** và **Writer** dùng cho ký tự.
- **InputStreamReader** và **OutputStreamWriter** là cầu nối giữa hai mô hình.
- Charset quyết định cách chuyển byte thành văn bản; hãy chỉ định rõ, thường là UTF-8.
- **char** là đơn vị mã UTF-16 trong Java, không phải lúc nào cũng là một Unicode code point hoàn chỉnh.
- Bộ đệm cải thiện hiệu năng nhưng không thay đổi loại dữ liệu mà luồng xử lý.
- Dùng **try-with-resources**, kiểm tra số lượng phần tử thực tế đã đọc và xử lý **IOException**.
- Không giải mã dữ liệu nhị phân như văn bản; không tự ép từng byte thành **char**.
- Phân biệt **flush()** với đồng bộ bền vững xuống thiết bị lưu trữ.

## Bài tập tự kiểm tra

1. Tại sao một tệp PNG nên được sao chép bằng **InputStream** và **OutputStream** thay vì **Reader** và **Writer**?
2. **InputStream.read()** trả về những giá trị nào? Vì sao kiểu trả về là **int**?
3. **Reader** khác **InputStream** ở bước xử lý nào?
4. Vì sao cần chỉ định **StandardCharsets.UTF_8** khi đọc và ghi văn bản?
5. Với chuỗi **Aé😀**, vì sao **String.length()**, số Unicode code point và số byte UTF-8 khác nhau?
6. Vai trò của **InputStreamReader** và **OutputStreamWriter** là gì?
7. Vì sao không được giả định một lần gọi **read(buffer)** sẽ lấp đầy bộ đệm?
8. **BufferedWriter.flush()** có đồng nghĩa dữ liệu đã bền vững sau khi mất điện không?
9. Khi cần giữ nguyên dấu xuống dòng trong tệp, vì sao **readLine()** có thể không phù hợp?

Khi chọn API đọc ghi, hãy xác định dữ liệu là nhị phân hay văn bản trước, sau đó chọn luồng tương ứng và quy định charset ở ranh giới byte-văn bản. Quyết định rõ từ đầu giúp dữ liệu không bị diễn giải sai khi ứng dụng chạy trên môi trường khác.

