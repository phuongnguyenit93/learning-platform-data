# Đóng Scanner và quyền sở hữu luồng nguồn

## 1. Vì sao đóng Scanner có thể ảnh hưởng tới phần khác của ứng dụng?

`Scanner` là đối tượng đọc và phân tích dữ liệu. Nó có thể nhận nguồn là chuỗi, file, luồng byte, reader hoặc đầu vào chuẩn. Một số nguồn chỉ là dữ liệu trong bộ nhớ; một số nguồn giữ tài nguyên bên ngoài như file descriptor, socket hoặc luồng nhập của tiến trình.

Khi gọi `scanner.close()`, Scanner đánh dấu instance đã đóng. Nếu nguồn underlying cũng triển khai `Closeable`, Scanner gọi phương thức `close()` của nguồn đó. Vì vậy, đóng Scanner có thể đồng thời đóng cả tài nguyên mà Scanner đang đọc.

Điều này đặc biệt quan trọng với `System.in`. Nếu một phương thức tiện ích tự tạo Scanner từ `System.in` rồi đóng nó khi kết thúc, các phần khác của ứng dụng có thể không đọc được console input nữa.

Quy tắc thiết kế cần nhớ: **thành phần tạo hoặc được giao quyền sở hữu nguồn phải quyết định thời điểm đóng nguồn**. Scanner thường là chủ sở hữu tài nguyên khi nó mở file hoặc nhận một reader/stream được chuyển quyền sở hữu cho nó. Với nguồn dùng chung như System.in, cần một owner ở cấp ứng dụng.

## 2. Scanner.close() thực hiện điều gì?

Scanner triển khai `Closeable` và `AutoCloseable`. Khi đóng:

- Scanner chuyển sang trạng thái đã đóng và không thể tiếp tục đọc.
- Nếu nguồn underlying triển khai `Closeable`, Scanner gọi `close()` trên nguồn đó.
- Nếu nguồn không triển khai `Closeable`, Scanner vẫn đóng chính nó nhưng không có phương thức close của nguồn để gọi.
- Gọi `close()` nhiều lần trên cùng Scanner không làm phát sinh thao tác đóng lặp có hiệu lực; lời gọi sau khi đã đóng không làm gì.

Sau khi Scanner đóng, các thao tác đọc hoặc kiểm tra như `next()`, `hasNext()` và `nextLine()` sẽ ném `IllegalStateException`. Không tái sử dụng Scanner đã đóng.

Ví dụ:

```java
import java.util.Scanner;

public class ClosedScannerDemo {
    public static void main(String[] args) {
        Scanner scanner = new Scanner("Java 5");

        System.out.println(scanner.next());
        scanner.close();

        // scanner.next(); // IllegalStateException
    }
}
```

Đóng Scanner từ String không đóng tài nguyên hệ điều hành nào vì String không phải nguồn Closeable. Tuy vậy, bản thân Scanner vẫn đã đóng và không thể đọc tiếp.

## 3. Quan hệ giữa Scanner và nguồn underlying

Cần phân biệt đối tượng Scanner với đối tượng mà nó đọc:

```text
Ứng dụng
   |
   v
Scanner
   |
   v
Nguồn underlying
   |
   +-- File / Path mở thành luồng
   +-- InputStream
   +-- Reader
   +-- ReadableByteChannel
   +-- String hoặc Readable khác
```

Scanner là lớp điều phối tokenization và parsing. Nó không làm mọi nguồn có cùng vòng đời:

| Nguồn Scanner nhận | Nguồn có thể đóng? | Hệ quả khi Scanner.close() |
|---|---|---|
| `String` | Không phải Closeable | Đóng Scanner, không giải phóng tài nguyên ngoài |
| `File` hoặc `Path` qua constructor Scanner | Scanner mở nguồn file | Đóng Scanner sẽ đóng nguồn file đã mở |
| `InputStream` | Thường triển khai Closeable | Đóng Scanner sẽ đóng InputStream |
| `Reader` | Reader triển khai Closeable | Đóng Scanner sẽ đóng Reader |
| `ReadableByteChannel` | Channel triển khai Channel/Closeable | Đóng Scanner sẽ đóng channel |
| `Readable` tùy biến không triển khai Closeable | Không nhất thiết | Scanner đóng chính nó, không đóng được nguồn |

Quyết định đóng Scanner phải dựa trên quyền sở hữu nguồn, không chỉ dựa trên việc biến Scanner được khai báo ở phương thức nào.

## 4. System.in là nguồn dùng chung ở cấp tiến trình

`System.in` là đầu vào chuẩn của tiến trình Java. Nhiều phần trong ứng dụng có thể cần đọc dữ liệu từ nguồn này: menu console, màn hình đăng nhập, lệnh quản trị hoặc công cụ tương tác.

Ví dụ nguy hiểm:

```java
import java.util.Scanner;

public final class ConsoleHelper {
    public static String readName() {
        try (Scanner scanner = new Scanner(System.in)) {
            System.out.print("Ho ten: ");
            return scanner.nextLine();
        }
    }
}
```

Sau khi `readName()` trả về, try-with-resources đóng Scanner và Scanner đóng `System.in`. Lần đọc console tiếp theo ở phần khác của ứng dụng có thể thất bại vì nguồn đã đóng.

Không nên để một hàm tiện ích tự ý đóng nguồn mà nó không sở hữu. Nếu Scanner được tạo từ System.in dùng chung, owner cấp ứng dụng phải quản lý vòng đời của Scanner và nguồn.

## 5. Dùng một Scanner lâu dài cho System.in

Một cách tổ chức đơn giản là tạo một Scanner duy nhất tại composition root hoặc thành phần điều phối console, sau đó truyền Scanner cho các hàm cần đọc.

```java
import java.util.Scanner;

public final class ConsoleApplication {
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);

        runMenu(input);
        // Thành phần sở hữu ứng dụng quyết định thời điểm đóng input.
    }

    private static void runMenu(Scanner input) {
        System.out.print("Lua chon: ");
        if (input.hasNextInt()) {
            int choice = input.nextInt();
            input.nextLine(); // Tiêu thụ phần còn lại của dòng.
            System.out.println("Da chon: " + choice);
        }
    }
}
```

Các phương thức nhận Scanner qua tham số chỉ sử dụng nó; chúng không đóng nó. Quyền sở hữu vẫn thuộc thành phần đã tạo Scanner.

Không tạo một Scanner mới cho mỗi lần hỏi người dùng. Nhiều Scanner cùng đọc `System.in` có thể buffer dữ liệu trước và làm các lần đọc cạnh tranh nhau.

## 6. Khi nào có thể đóng Scanner trên System.in?

Có thể đóng Scanner trên System.in nếu thành phần hiện tại thực sự sở hữu toàn bộ vòng đời console input và không còn phần nào cần đọc nữa.

Ví dụ chương trình console độc lập có thể đóng ở cuối vòng đời:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public final class OneShotConsoleApp {
    public static void main(String[] args) {
        try (Scanner input =
                     new Scanner(System.in, StandardCharsets.UTF_8)) {
            run(input);
        } // Đóng System.in khi ứng dụng đã hoàn tất việc nhập.
    }

    private static void run(Scanner input) {
        System.out.print("Ten: ");
        if (input.hasNextLine()) {
            System.out.println("Xin chao " + input.nextLine());
        }
    }
}
```

Constructor nhận `Charset` trực tiếp có từ Java 10. Với các phiên bản cũ hơn, có thể dùng constructor nhận tên charset hoặc bọc `System.in` bằng `InputStreamReader` với charset tường minh.

Điều kiện quan trọng không phải là chương trình có dùng try-with-resources hay không, mà là thời điểm đóng có trùng với thời điểm kết thúc quyền sử dụng nguồn hay không. Trong test suite hoặc ứng dụng nhúng chạy trong cùng JVM với thành phần khác, không nên đóng System.in nếu test/thành phần khác còn cần nó.

## 7. Truyền Scanner vào hàm: hàm sử dụng không tự đóng

Nếu hàm chỉ mượn Scanner do caller tạo, không đóng Scanner trong hàm:

```java
import java.util.Scanner;

public final class UserInput {
    public static String readName(Scanner scanner) {
        System.out.print("Ho ten: ");
        return scanner.nextLine();
    }

    public static void main(String[] args) {
        try (Scanner scanner = new Scanner(System.in)) {
            String name = readName(scanner);
            System.out.println(name);
        }
    }
}
```

Trong ví dụ:

- `main` tạo Scanner và sở hữu nó.
- `readName` chỉ mượn Scanner để đọc một giá trị.
- `main` đóng Scanner khi hoàn tất.

Đây là quy tắc ownership phổ biến với resource: hàm nhận tham chiếu mượn không nên tự đóng tài nguyên nếu hợp đồng API không nói rằng quyền sở hữu được chuyển giao.

Nếu một hàm tạo Scanner bên trong từ file hoặc Path riêng cho công việc đó, hàm có thể đóng Scanner vì nó cũng sở hữu nguồn đã mở.

## 8. File và Path: Scanner thường sở hữu handle đã mở

Khi tạo Scanner trực tiếp từ File hoặc Path, Scanner mở nguồn để đọc. Nên đặt Scanner trong try-with-resources để file được đóng cả khi đọc xong, return sớm hoặc có exception.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ReadFile {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        } // Scanner đóng file đã mở.
    }
}
```

Constructor `Scanner(Path, Charset)` có từ Java 10. Nó cho phép quy định charset rõ ràng và Scanner chịu trách nhiệm đóng nguồn file mà constructor đã mở.

Nếu dùng constructor File/Path không nhận charset, cách giải mã có thể phụ thuộc charset mặc định của môi trường. Với file trao đổi dữ liệu, hãy chọn charset theo định dạng file thay vì để ngầm định.

## 9. Scanner từ InputStream: đóng Scanner sẽ đóng stream

Khi truyền một InputStream đang mở vào Scanner, Scanner sử dụng stream đó làm nguồn. Vì InputStream thường triển khai Closeable, đóng Scanner sẽ đóng stream.

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public final class ReadStream {
    public static void read(InputStream source) {
        try (Scanner scanner =
                     new Scanner(source, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }
        } // source cũng được đóng.
    }

    private static void process(String line) {
        System.out.println(line);
    }
}
```

Constructor nhận `InputStream` và `Charset` có từ Java 10. Constructor nhận tên charset dạng String có từ Java 5 và vẫn dùng được:

```java
Scanner scanner = new Scanner(source, "UTF-8");
```

Nếu caller cần tiếp tục dùng stream sau khi hàm trả về, không thể vừa đóng Scanner theo cách thông thường vừa kỳ vọng stream còn mở. Hợp đồng phải nói rõ ai sở hữu stream và khi nào nó được đóng.

## 10. Scanner từ Reader: đóng Scanner sẽ đóng chuỗi Reader

Reader thường là Closeable. Khi Scanner bọc Reader, đóng Scanner sẽ gọi close trên Reader; Reader thường tiếp tục đóng nguồn mà nó bọc.

```text
Scanner
  |
  v
BufferedReader
  |
  v
InputStreamReader
  |
  v
InputStream
  |
  v
File hoặc socket
```

Ví dụ:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ScanReader {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("users.txt");
        BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8);

        try (Scanner scanner = new Scanner(reader)) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        } // Đóng Scanner đồng thời đóng reader và file.
    }
}
```

Trong ví dụ này, Scanner là owner của Reader đã mở. Caller không dùng Reader sau khi Scanner đóng.

Có thể dùng try-with-resources cho cả Reader và Scanner nếu muốn thể hiện hai resource riêng, nhưng Reader sẽ được đóng qua Scanner trước, rồi try-with-resources gọi close Reader thêm lần nữa. Với các Reader chuẩn, close lặp là an toàn; để ownership rõ ràng, thường chỉ cần một nơi chịu trách nhiệm đóng chuỗi nguồn.

## 11. Scanner từ String: đóng để kết thúc vòng đời Scanner

String nằm trong bộ nhớ và không triển khai Closeable. Đóng Scanner từ String không đóng file hoặc stream nào.

```java
import java.util.Scanner;

public final class ParseText {
    public static void main(String[] args) {
        String text = "An 25";

        try (Scanner scanner = new Scanner(text)) {
            String name = scanner.next();
            int age = scanner.nextInt();

            System.out.println(name + " - " + age);
        }
    }
}
```

Try-with-resources vẫn có thể dùng để thống nhất phong cách quản lý Scanner. Tuy nhiên, không cần đóng String hoặc giải phóng một handle hệ điều hành vì nguồn chỉ là dữ liệu bộ nhớ.

Sau khi đóng, Scanner không còn dùng được dù String gốc vẫn còn nguyên và có thể tạo một Scanner mới từ String đó.

## 12. Readable tùy biến không nhất thiết có thể đóng

Constructor `Scanner(Readable)` chấp nhận interface Readable. Interface này chỉ mô tả thao tác đọc ký tự; nó không bắt buộc triển khai Closeable.

Nếu nguồn Readable không triển khai Closeable, Scanner không có phương thức để đóng nguồn. Scanner vẫn chuyển sang trạng thái đóng, nhưng vòng đời nguồn do thành phần khác quản lý.

```java
import java.nio.CharBuffer;
import java.util.Scanner;

public final class ReadableSource {
    public static void main(String[] args) {
        Readable readable =
                CharBuffer.wrap("Java Scanner");

        try (Scanner scanner = new Scanner(readable)) {
            System.out.println(scanner.next());
            System.out.println(scanner.next());
        }
    }
}
```

`CharBuffer` ở đây không giữ file descriptor hoặc stream ngoài. Ví dụ cho thấy Scanner có thể đọc từ một Readable không phải Closeable.

Nếu dùng một Readable tùy biến có tài nguyên bên ngoài, hãy định nghĩa rõ một giao diện sở hữu/đóng riêng hoặc giữ reference tới resource owner. Đừng giả định Scanner.close() sẽ giải phóng mọi loại nguồn mà nó nhận.

## 13. ReadableByteChannel và các nguồn có thể đóng

Một ReadableByteChannel là nguồn byte có lifecycle và triển khai Channel/Closeable. Scanner nhận channel có thể đóng channel khi Scanner đóng.

Ví dụ khái quát:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.Files;
import java.util.Scanner;

public final class ScanChannel {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("input.txt");

        try (Scanner scanner = new Scanner(
                Files.newByteChannel(path),
                StandardCharsets.UTF_8.name())) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        }
    }
}
```

Scanner được tạo trực tiếp từ ReadableByteChannel và sở hữu channel được mở trong biểu thức khởi tạo. Khi Scanner đóng, channel cũng được đóng.

Trong code thông thường, chọn một lớp làm owner và tránh mở nhiều wrapper chỉ để đọc văn bản. Nếu dùng Scanner trực tiếp trên channel qua constructor phù hợp, để Scanner quản lý việc đóng channel.

## 14. Try-with-resources và thời điểm đóng

Try-with-resources tự động gọi close khi rời khỏi khối, dù khối kết thúc bình thường, return hay ném exception.

Try-with-resources được bổ sung từ Java 7 và vẫn là cách quản lý resource chuẩn trong Java hiện đại. Bản thân `Scanner` có từ Java 5; các ví dụ dùng try-with-resources thể hiện cách quản lý vòng đời hiện nay.

```java
try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
    process(scanner);
}
// scanner.close() được gọi tự động tại đây.
```

Đây là cách khuyến nghị khi method sở hữu nguồn và muốn kết thúc lifecycle ngay trong phạm vi method.

Lợi ích:

- Không quên đóng khi có exception.
- Không cần viết finally thủ công cho mỗi resource.
- Phạm vi sử dụng và phạm vi sở hữu dễ nhìn thấy.
- Nhiều resource được đóng theo thứ tự ngược với thứ tự khai báo.

Với nguồn dùng chung, try-with-resources chỉ nên đặt ở phạm vi owner cuối cùng. Không bọc một Scanner mượn từ caller trong try-with-resources, vì việc đó sẽ đóng Scanner của caller.

## 15. Không đóng resource mượn từ caller

Một phương thức nhận Scanner như tham số thường không biết liệu caller có còn cần đọc tiếp hay không. Vì vậy, mặc định xem Scanner đó là borrowed resource.

Không nên:

```java
public static int readAge(Scanner scanner) {
    try (Scanner owned = scanner) { // Đóng Scanner do caller truyền vào.
        return owned.nextInt();
    }
}
```

Cách đúng:

```java
public static int readAge(Scanner scanner) {
    if (!scanner.hasNextInt()) {
        throw new IllegalArgumentException("Age is not an integer");
    }

    return scanner.nextInt();
}
```

Caller quản lý lifecycle:

```java
try (Scanner scanner = new Scanner(System.in)) {
    int age = readAge(scanner);
    // Caller có thể tiếp tục dùng scanner cho các trường khác.
}
```

Quy ước này cũng áp dụng cho Reader, InputStream, channel và các resource khác: hàm nhận resource không tự đóng trừ khi API nói rõ quyền sở hữu được chuyển giao.

## 16. Nhiều Scanner trên cùng một nguồn có thể gây mất dữ liệu

Không tạo Scanner độc lập trên cùng một InputStream hoặc Reader để chia việc đọc:

```java
Scanner first = new Scanner(System.in);
Scanner second = new Scanner(System.in);

String one = first.nextLine();
String two = second.nextLine();
```

Mỗi Scanner có trạng thái và buffer riêng. Scanner thứ nhất có thể đọc trước một phần dữ liệu từ nguồn vào buffer của nó; Scanner thứ hai không thể lấy lại phần dữ liệu đã bị Scanner thứ nhất tiêu thụ khỏi nguồn underlying.

Nếu đóng một Scanner, nguồn có thể bị đóng và Scanner còn lại cũng không đọc được.

Hãy dùng một Scanner cho mỗi nguồn và phân phối dữ liệu đã đọc cho các thành phần khác. Nếu cần parsing song song, đọc thành record độc lập rồi đưa record vào queue cho worker xử lý.

## 17. Đóng Scanner không phải là thao tác flush

Scanner là đối tượng đọc, không phải writer. Nó không có dữ liệu output cần flush.

Các khái niệm cần phân biệt:

- `close()` kết thúc việc sử dụng Scanner và đóng nguồn underlying nếu nguồn Closeable.
- `flush()` áp dụng cho một số output stream/writer để đẩy dữ liệu ghi đang buffer ra đích.
- Đóng một Reader/InputStream không tương đương flush output.
- Nếu ứng dụng vừa đọc vừa ghi qua hai resource riêng, mỗi resource có lifecycle riêng.

Không tìm phương thức flush trên Scanner. Nếu dữ liệu được ghi ra file hoặc console, quản lý writer/stream tương ứng.

## 18. Scanner.close() và lỗi đọc nguồn

Scanner có phương thức `ioException()` để lấy IOException cuối cùng xảy ra khi đọc nguồn underlying. Scanner có thể coi IOException khi quét như kết thúc input; nếu cần phân biệt EOF bình thường với lỗi I/O, hãy kiểm tra phương thức này sau vòng đọc.

Ví dụ:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class CheckedFileScan {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("input.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }

            IOException failure = scanner.ioException();
            if (failure != null) {
                throw new IOException("Reading input failed", failure);
            }
        }
    }

    private static void process(String line) {
        System.out.println(line);
    }
}
```

`ioException()` phản ánh lỗi I/O ghi nhận trong quá trình Scanner đọc nguồn. Đừng coi việc vòng lặp kết thúc luôn đồng nghĩa đọc thành công nếu nguồn có thể gặp lỗi I/O.

Với nguồn String, lỗi I/O không phải tình huống thông thường. Với file, socket hoặc Readable tùy biến, hãy có chính sách xử lý lỗi phù hợp.

## 19. Trường hợp cần Scanner tạm thời nhưng phải giữ nguồn mở

Thông thường, cách tốt nhất là dùng một Scanner lâu dài do owner quản lý. Nếu API buộc phải tạo Scanner tạm thời nhưng nguồn underlying phải tiếp tục mở sau khi Scanner đóng, có thể truyền vào một wrapper có close không đóng delegate.

Ví dụ adapter có chủ đích:

```java
import java.io.FilterInputStream;
import java.io.InputStream;

final class NonClosingInputStream extends FilterInputStream {
    NonClosingInputStream(InputStream input) {
        super(input);
    }

    @Override
    public void close() {
        // Không đóng input do thành phần khác sở hữu.
    }
}
```

Sử dụng:

```java
Scanner scanner =
        new Scanner(new NonClosingInputStream(sharedInput), "UTF-8");

try {
    process(scanner);
} finally {
    scanner.close(); // Chỉ đóng wrapper; sharedInput vẫn mở.
}
```

Wrapper này chỉ phù hợp khi hợp đồng ownership được xác định rõ. Nó không giải quyết vấn đề nhiều Scanner cùng đọc một nguồn và không nên dùng như cách mặc định để né quản lý lifecycle.

Nếu nguồn là System.in và ứng dụng có nhiều bước nhập, thường đơn giản hơn khi giữ một Scanner dùng chung cho toàn bộ vòng đời console.

## 20. Resource ownership trong các tầng ứng dụng

Một quy tắc dễ áp dụng là xác định owner tại nơi mở resource:

| Tình huống | Owner nên là | Ai đóng? |
|---|---|---|
| Scanner mở file bằng Path | Method hoặc component đọc file | Scanner trong try-with-resources |
| Scanner bọc BufferedReader mới tạo cho riêng nó | Component đọc file | Scanner hoặc owner quản lý cả chain |
| Scanner nhận System.in dùng chung | Ứng dụng/console coordinator | Owner cấp ứng dụng khi kết thúc nhập |
| Scanner bọc Reader/InputStream do caller truyền vào | Caller nếu chỉ cho mượn nguồn | Caller đóng |
| Scanner đọc String | Scanner instance; String không có lifecycle đóng | Có thể đóng Scanner khi xong |
| Scanner nhận channel dùng riêng | Component mở channel hoặc Scanner theo hợp đồng | Đóng đúng một lần theo ownership đã chọn |
| Scanner đọc Readable không Closeable | Chủ sở hữu nguồn tùy biến | Owner của Readable |

Ownership phải rõ ở ranh giới API. Tên biến hoặc phạm vi lexical của biến không tự chứng minh quyền sở hữu.

## 21. Checklist khi thiết kế hàm đọc dữ liệu

Trước khi thêm `scanner.close()`, hãy trả lời:

1. Ai tạo nguồn underlying?
2. Nguồn có triển khai Closeable không?
3. Scanner có mở nguồn hay chỉ bọc một nguồn caller đã mở?
4. Có thành phần nào khác còn cần dùng nguồn sau khi method hiện tại kết thúc không?
5. Hàm hiện tại sở hữu Scanner hay chỉ mượn Scanner từ caller?
6. Nếu đóng Scanner, nó có đóng System.in, Reader, stream hoặc channel dùng chung không?
7. Try-with-resources nên đặt ở tầng nào để phạm vi đóng trùng với vòng đời tài nguyên?
8. Có cần kiểm tra ioException() để phân biệt lỗi đọc với EOF không?
9. Có nhiều Scanner cùng đọc một nguồn không?
10. Đã kiểm thử đường return sớm, exception và EOF chưa?

Nếu chưa xác định được owner, không nên đóng resource một cách tùy tiện. Hãy làm rõ hợp đồng ownership trong API hoặc cấu trúc lại để một component duy nhất chịu trách nhiệm mở/đóng.

## 22. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đóng Scanner bọc System.in trong helper | Console input của phần khác bị đóng | Caller/ứng dụng sở hữu Scanner dùng chung |
| Mỗi method tạo một Scanner trên System.in | Buffer cạnh tranh và input khó dự đoán | Dùng một Scanner và truyền qua các method |
| Hàm nhận Scanner từ caller rồi tự đóng | Caller không thể đọc tiếp | Xem Scanner là borrowed resource |
| Scanner mở file nhưng không đóng | Giữ file handle lâu hơn cần thiết | Dùng try-with-resources |
| Nghĩ đóng Scanner từ String sẽ đóng tài nguyên ngoài | Hiểu sai lifecycle | String không phải Closeable; chỉ Scanner đóng |
| Nghĩ mọi Readable đều bị đóng | Có thể bỏ quên resource tùy biến | Scanner chỉ đóng underlying nếu nó triển khai Closeable |
| Đóng Scanner rồi tiếp tục gọi next | IllegalStateException | Không tái sử dụng Scanner đã đóng |
| Khai báo nhiều wrapper và nhiều owner không rõ | Khó xác định ai chịu trách nhiệm đóng | Chọn một owner cho chuỗi resource |
| Đọc hết nhưng không kiểm tra lỗi I/O | Có thể nhầm lỗi đọc thành EOF | Kiểm tra ioException() khi nguồn có thể lỗi |
| Dùng non-closing wrapper thay cho ownership rõ ràng | Che giấu lifecycle và dễ rò rỉ nguồn | Chỉ dùng adapter khi có hợp đồng cụ thể |
| Nghĩ Scanner.close() là flush | Nhầm API đọc và ghi | Quản lý writer/output stream riêng |

## 23. Bài thực hành

**Bối cảnh:** Một ứng dụng console có menu, đọc cấu hình từ file UTF-8 và nhận một Reader do thành phần khác quản lý. Hãy thiết kế vòng đời Scanner sao cho mỗi nguồn được đóng đúng thời điểm.

### Bài A — Quan sát đóng System.in

1. Tạo Scanner từ System.in.
2. Đóng Scanner.
3. Thử đọc tiếp từ cùng nguồn bằng Scanner khác.
4. Quan sát lỗi hoặc hành vi của nguồn đã đóng.
5. Giải thích vì sao helper không nên đóng Scanner dùng chung.

### Bài B — Một owner cho console input

1. Tạo Scanner duy nhất ở main hoặc console coordinator.
2. Truyền Scanner vào nhiều hàm nhập.
3. Không đóng Scanner trong các hàm nhận tham số.
4. Đóng đúng một lần khi ứng dụng kết thúc việc đọc.
5. Kiểm thử nhiều màn hình nhập trong cùng một tiến trình.

### Bài C — Đọc file bằng try-with-resources

1. Tạo file UTF-8.
2. Tạo Scanner bằng Path và Charset.
3. Đọc đến EOF.
4. Thử return sớm hoặc ném exception trong lúc xử lý.
5. Xác minh Scanner vẫn được đóng khi rời khối.

### Bài D — Reader được mượn và Reader được chuyển ownership

1. Tạo BufferedReader từ file.
2. Truyền Reader vào Scanner.
3. Xác định caller hay Scanner là owner.
4. Đóng Scanner và quan sát Reader.
5. Viết lại API để hợp đồng ownership được thể hiện rõ.

### Bài E — Phân biệt nguồn Closeable và Readable

1. Tạo Scanner từ String.
2. Tạo Scanner từ CharBuffer.
3. Tạo Scanner từ Reader.
4. Đóng từng Scanner và xác định nguồn nào có lifecycle close.
5. Giải thích điều kiện Scanner đóng nguồn underlying.

**Tiêu chí hoàn thành:** giải thích đúng hiệu ứng của Scanner.close(), xác định owner theo loại nguồn, dùng try-with-resources ở đúng tầng, không đóng System.in dùng chung và tránh nhiều Scanner trên cùng stream.

## 24. Ghi nhớ trọng tâm

- Scanner triển khai Closeable/AutoCloseable; close kết thúc Scanner và đóng nguồn underlying nếu nguồn triển khai Closeable.
- Đóng Scanner từ InputStream, Reader, channel hoặc file có thể đóng tài nguyên nguồn.
- Scanner từ String vẫn có thể đóng, nhưng không có file descriptor hoặc stream ngoài để giải phóng.
- Readable không nhất thiết là Closeable; Scanner không thể đóng một nguồn không cung cấp thao tác close.
- Sau khi đóng, không tiếp tục gọi next/hasNext/nextLine trên Scanner đó.
- Thành phần tạo hoặc nhận quyền sở hữu nguồn phải chịu trách nhiệm đóng; hàm chỉ mượn Scanner từ caller không tự đóng.
- System.in là nguồn dùng chung ở cấp tiến trình; chỉ đóng khi owner cấp ứng dụng đã kết thúc mọi thao tác nhập.
- Dùng một Scanner cho System.in và truyền nó qua các hàm thay vì tạo nhiều Scanner độc lập.
- Với file/Path riêng, dùng try-with-resources để đóng nguồn ngay khi hoàn thành.
- Scanner bọc Reader thường đóng cả chuỗi Reader và nguồn bên dưới.
- Kiểm tra ioException() nếu cần phân biệt lỗi I/O với EOF.
- Scanner là API đọc, không có flush; output writer/stream có lifecycle riêng.
- Non-closing wrapper chỉ là adapter đặc biệt; không thay thế một ownership contract rõ ràng.

### Tài liệu tham khảo chuẩn

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html)
- [Java SE API — Closeable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Closeable.html)
- [Java SE API — AutoCloseable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE API — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html)
- [Java SE API — Reader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html)
- [Java SE API — Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html)
- [Java SE API — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#newBufferedReader(java.nio.file.Path,java.nio.charset.Charset))
- [Java Language Specification — try-with-resources](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3)
