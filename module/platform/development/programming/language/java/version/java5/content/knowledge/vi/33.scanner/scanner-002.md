# Nguồn String, Readable, luồng vào và tệp

## 1. Scanner có thể đọc từ nhiều loại nguồn

**Scanner** là lớp tiện ích trong package **java.util** để đọc văn bản và phân tích dữ liệu thành token hoặc từng dòng. Lớp này được đưa vào Java 5 và vẫn hữu ích trong Java hiện đại, đặc biệt với dữ liệu đầu vào vừa phải, công cụ dòng lệnh, file cấu hình đơn giản và dữ liệu có delimiter rõ ràng.

Một Scanner có thể đọc từ:

- Chuỗi **String** có sẵn trong bộ nhớ.
- Đối tượng triển khai giao diện **Readable**, chẳng hạn **StringReader** hoặc **BufferedReader**.
- Luồng byte **InputStream** như **System.in** hoặc luồng nhận từ mạng.
- Tệp **File** hoặc **Path** trên hệ thống tệp.

Mỗi loại nguồn có cách tạo Scanner, cách chọn charset và quy tắc đóng tài nguyên khác nhau. Cần xác định rõ ai sở hữu nguồn dữ liệu để tránh đóng nhầm luồng mà thành phần khác vẫn đang sử dụng.

## 2. Đọc từ String

Khi dữ liệu đã có trong bộ nhớ dưới dạng chuỗi, truyền trực tiếp chuỗi cho constructor:

```java
import java.util.Scanner;

public class ScannerFromString {
    public static void main(String[] args) {
        String input = "Lan 28 Hanoi";
        Scanner scanner = new Scanner(input);
        try {
            String name = scanner.next();
            int age = scanner.nextInt();
            String city = scanner.next();
            System.out.println(name + " " + age + " " + city);
        } finally {
            scanner.close();
        }
    }
}
```

Constructor **Scanner(String)** xem nội dung chuỗi là nguồn đầu vào. Theo mặc định, Scanner tách token bằng whitespace, vì vậy các lời gọi next lần lượt trả về Lan, 28 và Hanoi.

### 2.1. String không phải tên tệp

```java
Scanner scanner = new Scanner("data.txt");
```

Đoạn trên chỉ đọc chuỗi ký tự data.txt; nó không mở tệp có tên đó. Muốn đọc tệp, phải dùng constructor nhận File hoặc Path. Đây là khác biệt quan trọng khi nguồn đầu vào đến từ cấu hình.

Nguồn String phù hợp khi phân tích một dòng cấu hình đã được tải vào bộ nhớ, dữ liệu mẫu trong kiểm thử, chuỗi do API trả về hoặc văn bản nhỏ được tạo trong chương trình. Không có tệp hoặc luồng bên ngoài cần đóng, nhưng gọi close vẫn đánh dấu Scanner đã đóng; các thao tác đọc sau đó ném IllegalStateException.

## 3. Đọc từ Readable

**Readable** là giao diện trừu tượng biểu diễn một nguồn ký tự có thể đọc vào CharBuffer. Constructor **Scanner(Readable)** cho phép Scanner làm việc với nhiều nguồn ký tự mà không cần biết lớp cụ thể.

Các lớp triển khai Readable thường gặp:

- **StringReader**: đọc ký tự từ một String.
- **BufferedReader**: đọc văn bản có đệm từ một Reader.
- **CharBuffer**: đọc từ vùng đệm ký tự.
- Reader hoặc nguồn ký tự tùy chỉnh triển khai Readable.

Ví dụ:

```java
import java.io.StringReader;
import java.util.Scanner;

public class ScannerFromReadable {
    public static void main(String[] args) {
        StringReader source =
                new StringReader("order-17 3 149.50");
        Scanner scanner = new Scanner(source);
        try {
            String orderId = scanner.next();
            int quantity = scanner.nextInt();
            double unitPrice = scanner.nextDouble();
            System.out.println(orderId + " " + quantity + " " + unitPrice);
        } finally {
            scanner.close();
        }
    }
}
```

Scanner đọc ký tự thông qua hợp đồng Readable. Nó không cần biết nguồn là StringReader hay một Reader khác.

### 3.1. Kết hợp BufferedReader

Nếu đã có Reader cần dùng lại, có thể bọc nó bằng BufferedReader rồi truyền cho Scanner:

```java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.Scanner;

public class ScannerFromBufferedReader {
    public static void main(String[] args) throws IOException {
        BufferedReader reader =
                new BufferedReader(new FileReader("orders.txt"));
        Scanner scanner = new Scanner(reader);
        try {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        } finally {
            scanner.close();
        }
    }
}
```

Ví dụ dùng FileReader để minh họa nguồn Reader. Trong ứng dụng hiện đại, khi cần kiểm soát charset của tệp, nên tạo InputStreamReader với charset tường minh rồi bọc bằng BufferedReader. Đóng Scanner sẽ đóng Reader nguồn nếu nguồn triển khai Closeable; không được tiếp tục dùng reader sau đó.

## 4. Đọc từ InputStream

**InputStream** cung cấp byte, trong khi Scanner phân tích văn bản. Khi nhận InputStream, Scanner phải giải mã byte thành ký tự bằng charset.

```java
Scanner scanner = new Scanner(System.in);
```

Constructor trên dùng charset mặc định của nền tảng. Với dữ liệu có encoding đã biết, nên chỉ định charset rõ ràng:

```java
import java.io.InputStream;
import java.util.Scanner;

public class ScannerFromInputStream {
    // Hợp đồng của phương thức: read nhận quyền sở hữu input và sẽ đóng nó.
    public static void read(InputStream input) {
        Scanner scanner = new Scanner(input, "UTF-8");
        try {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }
        } finally {
            scanner.close();
        }
    }

    private static void process(String line) {
        System.out.println(line);
    }
}
```

Constructor nhận tên charset giúp tránh phụ thuộc cấu hình mặc định của máy chạy. Ví dụ trên dùng overload có từ Java 5. Nếu tên charset không được hỗ trợ, constructor có thể ném IllegalArgumentException.

Nếu input chỉ được mượn từ caller và caller cần tiếp tục sử dụng sau lời gọi, không áp dụng mẫu đóng Scanner trong phương thức này. Hãy thiết kế hợp đồng ownership rõ ràng; Scanner không có chế độ close mà vẫn giữ nguồn Closeable mở.

### 4.1. Quyền sở hữu InputStream

Khi gọi close trên Scanner, Scanner đóng nguồn bên dưới nếu nguồn đó triển khai Closeable. Với InputStream, điều này thường đồng nghĩa luồng byte cũng bị đóng.

- Nếu phương thức tự mở InputStream và sở hữu nó, phương thức nên đóng Scanner khi hoàn tất.
- Nếu InputStream do caller truyền vào và caller vẫn cần dùng sau khi phương thức kết thúc, không được đóng Scanner theo cách làm đóng luôn luồng đó. Hợp đồng phương thức phải nói rõ việc sở hữu tài nguyên.
- Với System.in, đây thường là luồng dùng chung toàn ứng dụng. Một hàm đọc dữ liệu không nên tùy tiện đóng Scanner bọc System.in nếu các phần khác còn cần đọc.

Ví dụ hàm đọc dữ liệu console:

```java
Scanner console = new Scanner(System.in);
System.out.print("Enter user name: ");
String userName = console.nextLine();
System.out.println("Hello " + userName);

// Không đóng console ở đây nếu ứng dụng còn cần System.in.
```

Quyết định đóng System.in thuộc về thành phần sở hữu luồng chuẩn, không nên bị ẩn trong một helper đọc dữ liệu.

### 4.2. Scanner và lỗi I/O

Khi nguồn ném IOException trong lúc đọc, Scanner lưu lỗi và thường coi nguồn như đã hết dữ liệu thay vì ném IOException trực tiếp từ các phương thức đọc token. Có thể kiểm tra lỗi cuối cùng bằng ioException:

```java
Scanner scanner = new Scanner(input, "UTF-8");
try {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
    if (scanner.ioException() != null) {
        throw new IllegalStateException(
                "Could not read the input source",
                scanner.ioException());
    }
} finally {
    scanner.close();
}
```

Không nên coi hasNextLine trả về false luôn đồng nghĩa đã đọc EOF bình thường. Với nguồn có thể gặp lỗi, kiểm tra ioException sau quá trình đọc để phân biệt kết thúc bình thường với lỗi I/O được Scanner ghi nhận.

## 5. Đọc từ File

Scanner có constructor nhận **File**. Constructor này mở tệp để đọc văn bản:

```java
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Scanner;

public class ScannerFromFile {
    public static void main(String[] args) {
        Scanner scanner = null;
        try {
            scanner = new Scanner(new File("users.txt"), "UTF-8");
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
            if (scanner.ioException() != null) {
                throw new IllegalStateException(
                        "Error while reading users.txt",
                        scanner.ioException());
            }
        } catch (FileNotFoundException ex) {
            System.err.println("Cannot open users.txt: " + ex.getMessage());
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }
}
```

Constructor Scanner(File, String) mở tệp và giải mã bằng charset được chỉ định. Ví dụ dùng UTF-8 để kết quả không phụ thuộc charset mặc định của hệ điều hành. Nếu tệp không mở được, constructor ném FileNotFoundException. Scanner sở hữu luồng đọc mà nó mở cho File; đóng Scanner sẽ đóng luồng tệp.

### 5.1. Đọc tệp theo token hoặc theo dòng

Nếu tệp chứa dữ liệu phân tách bằng whitespace:

```java
Scanner scanner = new Scanner(new File("scores.txt"), "UTF-8");
try {
    while (scanner.hasNext()) {
        String student = scanner.next();
        int score = scanner.nextInt();
        System.out.println(student + ": " + score);
    }
} finally {
    scanner.close();
}
```

Nếu tệp là văn bản tự do hoặc mỗi dòng có cấu trúc riêng, đọc theo dòng thường dễ kiểm soát hơn:

```java
Scanner scanner = new Scanner(new File("messages.txt"), "UTF-8");
try {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        parseMessage(line);
    }
} finally {
    scanner.close();
}
```

Đọc theo dòng giữ nguyên khoảng trắng bên trong một dòng và cho phép chuyển phần phân tích từng dòng sang hàm riêng. Đọc theo token phù hợp khi whitespace thực sự là delimiter của định dạng dữ liệu.

## 6. Đọc từ Path trong Java hiện đại

Từ Java 7, NIO.2 bổ sung **Path** để biểu diễn đường dẫn tệp. Scanner có constructor nhận Path, thuận tiện khi ứng dụng đã sử dụng API java.nio.file:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public class ScannerFromPath {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("config", "service.txt");
        try (Scanner scanner = new Scanner(path, "UTF-8")) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        }
    }
}
```

Ví dụ này dùng try-with-resources, được bổ sung từ Java 7. Đây là phần mở rộng hiện đại, không phải cú pháp Java 5. Nếu cần giữ mã tương thích Java 5, dùng mẫu try/finally như ví dụ File ở trên.

Path thuận tiện khi kết hợp với Files, chuẩn hóa đường dẫn hoặc làm việc với nhiều filesystem provider. Scanner vẫn là công cụ đọc văn bản; Path chỉ là cách biểu diễn nguồn tệp.

## 7. Charset: giải mã byte thành ký tự

Charset quyết định cách diễn giải dãy byte thành ký tự. Nếu writer ghi UTF-8 nhưng reader giải mã bằng charset khác, dữ liệu tiếng Việt có thể bị lỗi dấu hoặc ký tự thay thế.

Với nguồn byte như InputStream hoặc File, hãy chỉ định charset khi định dạng dữ liệu quy định charset cụ thể:

```java
Scanner scanner = new Scanner(new File("customers.txt"), "UTF-8");
```

Với nguồn đã là ký tự như String hoặc Readable, dữ liệu đã được giải mã trước khi Scanner nhận vào. Charset không còn là tham số của constructor Scanner trong trường hợp đó.

Nguyên tắc:

- Ghi rõ charset trong đặc tả file hoặc giao thức.
- Dùng cùng charset khi ghi và đọc.
- Tránh phụ thuộc charset mặc định của máy.
- Không dùng Scanner để đọc dữ liệu nhị phân.
- Với định dạng có quy tắc byte phức tạp, dùng API byte/NIO phù hợp rồi giải mã có kiểm soát.

## 8. Token, dòng và delimiter khi đọc từ các nguồn

Scanner hỗ trợ hai cách đọc:

- next lấy token tiếp theo theo delimiter hiện tại.
- nextLine lấy phần còn lại của dòng hiện tại.

Mặc định delimiter là whitespace. Có thể thay đổi bằng useDelimiter:

```java
String csv = "alice,28,Hanoi";
Scanner scanner = new Scanner(csv);
scanner.useDelimiter(",");
try {
    String name = scanner.next();
    int age = scanner.nextInt();
    String city = scanner.next();
    System.out.println(name + " " + age + " " + city);
} finally {
    scanner.close();
}
```

Scanner dùng biểu thức chính quy cho delimiter. Điều này tiện cho định dạng đơn giản nhưng không biến Scanner thành parser CSV đầy đủ. CSV có dấu ngoặc kép, delimiter nằm trong trường, escape và xuống dòng bên trong trường cần parser hiểu đúng grammar CSV.

### 8.1. Tránh trộn nextInt và nextLine mà không xử lý newline

```java
Scanner scanner = new Scanner("25" + ((char) 10) + "Nguyen An");
int age = scanner.nextInt();
String name = scanner.nextLine();
```

Sau nextInt, token số đã được lấy nhưng ký tự phân cách cuối dòng vẫn còn trong nguồn. Lần nextLine ngay sau đó có thể trả về chuỗi rỗng vì nó đọc phần còn lại của dòng hiện tại. Nếu muốn đọc dòng tiếp theo, cần tiêu thụ phần còn lại của dòng trước:

```java
int age = scanner.nextInt();
scanner.nextLine(); // Tiêu thụ phần còn lại của dòng chứa số
String name = scanner.nextLine();
```

Hoặc đọc tất cả bằng nextLine rồi tự phân tích từng dòng. Cách thứ hai thường dễ kiểm soát hơn với đầu vào tương tác.

## 9. Kiểm tra dữ liệu trước khi đọc

Các phương thức hasNext... cho phép kiểm tra dữ liệu kế tiếp có tồn tại hoặc có thể chuyển đổi theo kiểu mong muốn hay không:

```java
Scanner scanner = new Scanner("42 forty 17");
try {
    while (scanner.hasNext()) {
        if (scanner.hasNextInt()) {
            int value = scanner.nextInt();
            System.out.println("number=" + value);
        } else {
            String token = scanner.next();
            System.out.println("text=" + token);
        }
    }
} finally {
    scanner.close();
}
```

Nếu gọi nextInt khi token kế tiếp không phải số nguyên, Scanner ném InputMismatchException. Sau lỗi mismatch, token không hợp lệ vẫn chưa bị tiêu thụ; có thể gọi next để bỏ qua hoặc xử lý token đó.

Scanner có thể chờ thêm dữ liệu khi nguồn là luồng tương tác. hasNext hoặc hasNextLine không nhất thiết trả về ngay nếu Scanner chưa thể xác định token/dòng đã hoàn tất, ví dụ khi đang đọc từ terminal hoặc pipe chưa đóng.

## 10. Vòng đời và đóng nguồn

Scanner triển khai Closeable. Khi đóng Scanner:

- Scanner chuyển sang trạng thái đóng.
- Các thao tác đọc tiếp theo sẽ ném IllegalStateException.
- Nếu nguồn bên dưới triển khai Closeable, Scanner gọi close trên nguồn đó.

| Nguồn | Ví dụ | Khi đóng Scanner |
| --- | --- | --- |
| String | Scanner từ chuỗi | Không có stream ngoài cần đóng |
| Readable không Closeable | Nguồn ký tự tùy chỉnh không có close | Scanner đóng nhưng không có close trên nguồn |
| Readable là Closeable | StringReader, BufferedReader | Đóng Reader nguồn |
| InputStream | System.in, file/network stream | Đóng InputStream nguồn |
| File hoặc Path | Constructor Scanner mở tệp | Đóng luồng tệp do Scanner mở |

Nguyên tắc là thành phần sở hữu tài nguyên quyết định thời điểm đóng. Không đóng một Scanner bọc nguồn dùng chung nếu việc đó làm hỏng luồng đọc của thành phần khác.

## 11. Các giới hạn cần biết

- Scanner không được thiết kế để nhiều thread cùng truy cập đồng thời; nếu chia sẻ giữa thread, cần đồng bộ bên ngoài hoặc tạo mô hình sở hữu riêng.
- Không tạo nhiều Scanner cùng đọc một InputStream. Mỗi Scanner có thể đọc trước và đệm dữ liệu; chúng sẽ tranh nhau tiêu thụ cùng nguồn.
- Scanner tiện cho token và dữ liệu vừa phải, nhưng regex parsing có thể tốn chi phí với file rất lớn hoặc throughput cao.
- Với file lớn chỉ cần xử lý từng dòng, BufferedReader thường đơn giản và hiệu quả hơn.
- Với dữ liệu nhị phân, dùng InputStream, ByteBuffer hoặc API NIO, không dùng Scanner.
- Scanner không tự xác thực ý nghĩa nghiệp vụ của dữ liệu. Giá trị đọc được vẫn cần kiểm tra miền hợp lệ, giới hạn độ dài và quy tắc bảo mật.

## 12. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Dùng Scanner với chuỗi input.txt để mở tệp | Constructor này đọc nội dung String | Dùng constructor nhận File hoặc Path |
| Không chỉ định charset cho nguồn byte | Kết quả phụ thuộc charset mặc định | Dùng overload nhận tên charset |
| Đóng Scanner bọc System.in trong helper dùng chung | Luồng chuẩn bị đóng cho phần khác của ứng dụng | Xác định rõ ai sở hữu System.in |
| Không đóng Scanner đọc File | Tài nguyên tệp có thể bị giữ lâu | Đóng trong finally hoặc try-with-resources ở Java 7+ |
| Nghĩ lỗi I/O luôn được ném trực tiếp từ next | Scanner lưu lỗi I/O của nguồn | Kiểm tra ioException sau khi đọc |
| Dùng nextLine ngay sau nextInt | Phần còn lại của dòng trước chưa được tiêu thụ | Đọc bỏ phần còn lại hoặc đọc theo dòng từ đầu |
| Dùng Scanner cho CSV phức tạp | Delimiter regex không xử lý đầy đủ grammar CSV | Dùng parser CSV chuyên dụng |
| Dùng nhiều Scanner trên cùng InputStream | Các scanner cạnh tranh và đọc trước dữ liệu | Chỉ một thành phần sở hữu reader/stream |
| Dùng Scanner cho file lớn cần throughput cao | Chi phí tokenization/regex không phù hợp | Cân nhắc BufferedReader hoặc NIO |

## 13. Bài tập tự kiểm tra

1. Tạo Scanner từ một String gồm tên, tuổi và thành phố; đọc ba token theo đúng kiểu.
2. Giải thích vì sao constructor Scanner(String) không mở tệp.
3. Tạo một StringReader, truyền vào Scanner qua kiểu Readable, rồi đọc từng dòng.
4. Viết phương thức nhận InputStream, đọc UTF-8 và nêu rõ phương thức có đóng stream hay không.
5. Đọc một tệp UTF-8 bằng constructor Scanner(File, charsetName) và xử lý FileNotFoundException.
6. Giải thích điều gì xảy ra với nguồn Reader khi Scanner được đóng.
7. Vì sao không nên đóng Scanner bọc System.in trong một hàm tiện ích?
8. Mô tả cách kiểm tra lỗi I/O được Scanner lưu qua ioException.
9. Viết đoạn đọc số nguyên rồi đọc dòng tên tiếp theo mà không bị chuỗi rỗng.
10. Khi nào nên chọn BufferedReader thay vì Scanner?

## 14. Nguyên tắc áp dụng trong Java hiện đại

- Chọn constructor theo đúng loại nguồn: String, Readable, InputStream, File hoặc Path.
- Nhớ String constructor đọc nội dung chuỗi, không diễn giải chuỗi thành đường dẫn.
- Chỉ định charset tường minh cho nguồn byte và tệp văn bản.
- Quy định rõ thành phần nào sở hữu InputStream/Reader và chịu trách nhiệm đóng nó.
- Kiểm tra ioException sau khi đọc nguồn có thể gặp lỗi I/O.
- Dùng hasNext... trước các phép chuyển đổi có thể thất bại.
- Tránh trộn token và line API nếu chưa xử lý delimiter còn lại.
- Không chia sẻ một Scanner cho nhiều thread hoặc tạo nhiều Scanner trên cùng một stream.
- Dùng Scanner cho dữ liệu văn bản vừa phải; cân nhắc BufferedReader/NIO hoặc parser chuyên dụng cho nhu cầu lớn và định dạng phức tạp.

## Tài liệu tham khảo

- [Java SE 25 API – Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — constructor cho String, Readable, InputStream, File, Path; charset, delimiter, đọc token/dòng, close và ioException.
- [Java SE 25 API – Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html) — hợp đồng nguồn ký tự.
- [Java SE 25 API – InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html) — nguồn byte và vòng đời luồng.
- [Java SE 25 API – BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html) — đọc văn bản theo dòng với bộ đệm.
- [Java SE 25 API – Path](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html) — biểu diễn đường dẫn trong NIO.2.
