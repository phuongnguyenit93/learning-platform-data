# Scanner và mô hình tách token từ nguồn văn bản

## 1. Scanner giải quyết bài toán nào?

Khi chương trình nhận dữ liệu từ bàn phím, file, chuỗi hoặc một nguồn ký tự khác, dữ liệu ban đầu thường là một luồng văn bản liên tục. Ứng dụng cần tách luồng đó thành các đơn vị có nghĩa như từ, số nguyên, số thực, ngày hoặc từng dòng.

`Scanner` là lớp trong `java.util` hỗ trợ đọc và phân tích nguồn văn bản theo token. Scanner dùng biểu thức chính quy (regular expression) để xác định dấu phân cách, nhận diện token và chuyển token sang các kiểu dữ liệu cơ bản.

Ví dụ, với đầu vào:

```text
An 28 72.5 true
```

Scanner có thể lần lượt đọc:

- Token thứ nhất: chuỗi `"An"`.
- Token thứ hai: số nguyên `28`.
- Token thứ ba: số thực `72.5`.
- Token thứ tư: giá trị boolean `true`.

Scanner không chỉ đọc từ bàn phím. Nó có thể đọc từ `String`, `File`, `Path`, `InputStream`, `Readable` hoặc các nguồn đầu vào phù hợp khác.

`Scanner` được giới thiệu trong Java 5 và vẫn là API chuẩn hiện đại. Nó phù hợp với input dạng văn bản có cấu trúc đơn giản, công cụ dòng lệnh, file nhỏ và bài toán cần tách token linh hoạt. Với luồng dữ liệu rất lớn hoặc yêu cầu hiệu năng cao, cần cân nhắc cách đọc theo buffer và parser chuyên dụng.

## 2. Mô hình hoạt động: nguồn, delimiter và token

Scanner có thể hiểu qua ba thành phần:

1. **Source:** nơi dữ liệu được đọc, ví dụ bàn phím, chuỗi, file hoặc reader.
2. **Delimiter:** mẫu phân cách token, mặc định là khoảng trắng.
3. **Token:** phần nội dung nằm giữa các delimiter.

Sơ đồ:

```text
Nguồn văn bản
"An   28\n72.5 true"
       |
       v
Scanner đọc theo nhu cầu
       |
       v
Delimiter pattern (mặc định: whitespace)
       |
       +------> "An"
       +------> "28"
       +------> "72.5"
       +------> "true"
```

Scanner không nhất thiết đọc và tách toàn bộ nguồn ngay khi khởi tạo. Nó tiến hành đọc khi các phương thức như `hasNext()`, `next()`, `nextInt()` hoặc `nextLine()` được gọi.

Điểm quan trọng là tokenization phụ thuộc delimiter. Cùng một nguồn có thể được tách thành các token khác nhau nếu đổi delimiter.

## 3. Khởi tạo Scanner từ bàn phím

Cách thường gặp trong chương trình console:

```java
import java.util.Scanner;

public class ConsoleInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Nhap ten: ");
        String name = scanner.next();

        System.out.print("Nhap tuoi: ");
        int age = scanner.nextInt();

        System.out.println(name + " - " + age);
    }
}
```

`System.in` là `InputStream` đại diện cho đầu vào chuẩn. Scanner đọc dữ liệu từ stream này và phân tích thành token.

Constructor `Scanner(InputStream)` dùng charset mặc định của môi trường. Nếu console input có tiếng Việt hoặc cần encoding xác định, hãy chỉ định charset rõ ràng:

```java
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

Scanner scanner = new Scanner(
        new InputStreamReader(System.in, StandardCharsets.UTF_8));
```

Từ Java 10, có thể dùng constructor nhận trực tiếp `InputStream` và `Charset`. Khi cần hỗ trợ JDK cũ hơn, bọc stream bằng `InputStreamReader` như ví dụ trên.

Cần lưu ý về vòng đời:

- Nếu chương trình sở hữu toàn bộ vòng đời của `System.in`, có thể đóng scanner khi chương trình kết thúc.
- Nếu nhiều thành phần còn cần đọc `System.in`, không đóng scanner quá sớm vì đóng Scanner cũng đóng nguồn underlying khi nguồn hỗ trợ đóng.
- Trong ứng dụng có nhiều lớp cùng đọc console, nên tập trung quyền sở hữu input tại một thành phần và truyền dữ liệu đã phân tích cho các lớp khác.

Không tạo nhiều Scanner độc lập cùng đọc `System.in`; chúng có thể đọc trước dữ liệu của nhau do buffering và làm luồng input khó dự đoán.

## 4. Đọc Scanner từ String

Khi dữ liệu đã nằm trong chuỗi, có thể tạo Scanner trực tiếp:

```java
import java.util.Scanner;

public class ScanString {
    public static void main(String[] args) {
        String input = "Java 5 2004";

        Scanner scanner = new Scanner(input);
        try {
            String language = scanner.next();
            int version = scanner.nextInt();
            int year = scanner.nextInt();

            System.out.println(language);
            System.out.println(version);
            System.out.println(year);
        } finally {
            scanner.close();
        }
    }
}
```

Nguồn là String nên đóng Scanner không ảnh hưởng tài nguyên bên ngoài, nhưng đóng trong `finally` giúp thể hiện rõ lifecycle và nhất quán với cách xử lý các nguồn khác.

Scanner từ String hữu ích khi:

- Phân tích một dòng cấu hình.
- Đọc dữ liệu mẫu trong unit test.
- Tách token từ một chuỗi được nhận qua API.
- Kiểm tra định dạng đầu vào trước khi xử lý nghiệp vụ.

Với dữ liệu nhỏ và đã có sẵn trong bộ nhớ, chi phí khởi tạo Scanner thường chấp nhận được. Với parser chạy hàng triệu bản ghi, nên đo hiệu năng trước khi chọn Scanner.

## 5. Đọc file với charset rõ ràng

Văn bản trong file được mã hóa thành byte. Khi đọc, ứng dụng cần giải mã byte theo đúng charset của file.

Trong Java hiện đại, có thể dùng constructor nhận `Path` và `Charset`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public class ScanFile {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                System.out.println(line);
            }
        }
    }
}
```

Constructor `Scanner(Path, Charset)` có từ Java 10. Việc chỉ định UTF-8 giúp chương trình đọc file theo encoding đã xác định, tránh phụ thuộc charset mặc định của môi trường.

Một cách khác là tạo reader có charset tường minh rồi truyền reader vào Scanner:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ScanFileWithReader {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("users.txt");

        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8);
             Scanner scanner = new Scanner(reader)) {
            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                System.out.println(line);
            }
        }
    }
}
```

Khi đóng Scanner, nguồn reader cũng được đóng. Khai báo cả hai trong try-with-resources vẫn an toàn vì reader hỗ trợ đóng lặp, nhưng có thể chọn một owner duy nhất để lifecycle dễ theo dõi hơn. Ví dụ trên khai báo cả hai để thể hiện rõ reader và Scanner đều thuộc phạm vi tài nguyên của thao tác đọc.

## 6. next() và hasNext(): đọc token

Hai phương thức cơ bản:

- `hasNext()`: kiểm tra còn token hay không, không tiêu thụ token.
- `next()`: lấy token kế tiếp và tiêu thụ token đó.

```java
Scanner scanner = new Scanner("red green blue");

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
scanner.close();
```

Kết quả:

```text
red
green
blue
```

`hasNext()` hữu ích để kiểm tra trước khi gọi `next()`, tránh exception khi nguồn đã hết. Tuy nhiên, nếu nguồn là input tương tác hoặc stream chưa kết thúc, lời gọi kiểm tra có thể phải chờ thêm dữ liệu để xác định token tiếp theo.

Các biến thể có thể kiểm tra token theo kiểu hoặc pattern, ví dụ `hasNextInt()`, `hasNextDouble()`, `hasNext(Pattern)`. Chúng giúp quyết định cách đọc mà không cần tự tách chuỗi thủ công.

## 7. Đọc token trực tiếp thành kiểu dữ liệu

Scanner cung cấp các phương thức chuyển token sang kiểu dữ liệu:

| Phương thức | Kiểu kết quả |
|---|---|
| `next()` | `String` |
| `nextInt()` | `int` |
| `nextLong()` | `long` |
| `nextShort()` | `short` |
| `nextByte()` | `byte` |
| `nextFloat()` | `float` |
| `nextDouble()` | `double` |
| `nextBoolean()` | `boolean` |
| `nextBigInteger()` | `BigInteger` |
| `nextBigDecimal()` | `BigDecimal` |

Ví dụ:

```java
Scanner scanner = new Scanner("42 123456789 19.75 true");

int count = scanner.nextInt();
long id = scanner.nextLong();
double price = scanner.nextDouble();
boolean enabled = scanner.nextBoolean();

System.out.println(count);
System.out.println(id);
System.out.println(price);
System.out.println(enabled);
scanner.close();
```

Các phương thức kiểu số áp dụng locale và radix hiện tại của Scanner. Vì vậy, nếu dữ liệu đến từ file hoặc giao thức có định dạng cố định, hãy cấu hình locale/radix rõ ràng thay vì phụ thuộc môi trường.

## 8. hasNextInt() và xử lý dữ liệu không hợp lệ

`hasNextInt()` kiểm tra token kế tiếp có thể được phân tích thành số nguyên theo radix hiện tại hay không. Nếu trả về false, token vẫn chưa bị tiêu thụ.

```java
Scanner scanner = new Scanner("10 abc 20");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("number=" + value);
    } else {
        String invalid = scanner.next();
        System.out.println("invalid token=" + invalid);
    }
}
scanner.close();
```

Kết quả:

```text
number=10
invalid token=abc
number=20
```

Điểm quan trọng: nếu `hasNextInt()` trả false rồi chương trình cứ gọi lại `hasNextInt()` mà không tiêu thụ token sai, vòng lặp sẽ kiểm tra mãi cùng token.

Khi đầu vào không hợp lệ, cần có chính sách cụ thể:

- Tiêu thụ token sai bằng `next()` và báo lỗi.
- Dừng phân tích và trả lỗi đầu vào.
- Đưa token sai vào danh sách lỗi để xử lý sau.
- Dùng parser theo dòng nếu muốn báo số dòng và ngữ cảnh chi tiết hơn.

## 9. nextInt() và InputMismatchException

`nextInt()` đọc token kế tiếp và chuyển sang int. Nếu token không hợp lệ hoặc nằm ngoài miền giá trị của int, Scanner ném `InputMismatchException`.

```java
Scanner scanner = new Scanner("12 abc 34");

int first = scanner.nextInt();

try {
    int second = scanner.nextInt();
} catch (java.util.InputMismatchException ex) {
    System.out.println("Token khong phai so nguyen");
    String invalid = scanner.next();
    System.out.println("Bo qua: " + invalid);
}

int third = scanner.nextInt();
System.out.println(first + ", " + third);
scanner.close();
```

Khi `nextInt()` ném `InputMismatchException`, token gây lỗi không bị tiêu thụ. Vì vậy, muốn tiếp tục, chương trình cần bỏ qua hoặc xử lý token đó trước khi gọi lại.

Không nên bắt exception chung quanh toàn bộ vòng lặp rồi bỏ qua lỗi mà không tiến token; cách đó dễ tạo vòng lặp vô hạn hoặc che mất dữ liệu sai.

## 10. Token và dòng là hai khái niệm khác nhau

Scanner cung cấp hai cách đọc có semantics khác nhau:

- `next()`: đọc một token theo delimiter hiện tại.
- `nextLine()`: trả về phần còn lại của dòng hiện tại và chuyển sang dòng tiếp theo.

Ví dụ:

```java
Scanner scanner = new Scanner(
        "An Nguyen 28\nBinh Tran 31");

String firstToken = scanner.next();
String restOfLine = scanner.nextLine();
String secondLine = scanner.nextLine();

System.out.println(firstToken);
System.out.println(restOfLine);
System.out.println(secondLine);
scanner.close();
```

Kết quả:

```text
An
 Nguyen 28
Binh Tran 31
```

Sau `next()`, phần còn lại của dòng đầu vẫn chưa được tiêu thụ. Do đó, `nextLine()` ngay sau đó trả về phần còn lại của chính dòng đó, có thể là chuỗi bắt đầu bằng khoảng trắng.

Đây là lý do phổ biến khiến chương trình tưởng rằng `nextLine()` bị bỏ qua.

## 11. Lỗi thường gặp khi trộn nextInt() và nextLine()

Giả sử người dùng nhập tuổi rồi nhập họ tên:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Age: ");
int age = scanner.nextInt();

System.out.print("Full name: ");
String fullName = scanner.nextLine();

System.out.println(age + " - " + fullName);
```

Sau khi `nextInt()` đọc số tuổi, ký tự xuống dòng vẫn còn trong input. `nextLine()` đọc phần còn lại của dòng đó, thường là chuỗi rỗng; vì vậy chương trình không chờ người dùng nhập tên như mong đợi.

Có hai cách xử lý thường dùng.

**Cách 1: tiêu thụ phần còn lại của dòng sau khi đọc số**

```java
int age = scanner.nextInt();
scanner.nextLine(); // Bỏ phần còn lại của dòng tuổi.

String fullName = scanner.nextLine();
```

**Cách 2: đọc toàn bộ theo dòng rồi parse**

```java
int age = Integer.parseInt(scanner.nextLine().trim());
String fullName = scanner.nextLine();
```

Cách đọc theo dòng giúp kiểm soát ranh giới bản ghi và thông báo lỗi rõ hơn. Với input tương tác, cần bắt `NumberFormatException` và yêu cầu nhập lại khi dữ liệu không hợp lệ.

Với tên hoặc địa chỉ có khoảng trắng, dùng `nextLine()` cho trường văn bản thay vì `next()`, vì `next()` chỉ trả về một token theo delimiter hiện tại.

## 12. Delimiter mặc định và whitespace

Mặc định Scanner sử dụng delimiter khớp whitespace. Vì vậy, một hay nhiều khoảng trắng, tab hoặc ký tự xuống dòng có thể phân cách token.

```java
Scanner scanner = new Scanner("A   B\tC\nD");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
scanner.close();
```

Kết quả:

```text
A
B
C
D
```

Các chuỗi whitespace liên tiếp không tạo ra token rỗng ở giữa. Scanner bỏ qua delimiter khi tìm token tiếp theo.

Đối với dữ liệu có dấu phân cách riêng như CSV, dấu chấm phẩy hoặc dấu phẩy, cần cấu hình delimiter hoặc dùng parser chuyên biệt. Không nên giả định mọi dấu phẩy đều có thể tách bằng một regex đơn giản, vì CSV thực tế có quoting, escape và dấu phẩy nằm trong trường dữ liệu.

## 13. Thay delimiter bằng useDelimiter()

`useDelimiter(String pattern)` thay mẫu phân cách token. Có thể truyền trực tiếp regex:

```java
Scanner scanner = new Scanner("red,green;blue|yellow");
scanner.useDelimiter("[,;|]");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
scanner.close();
```

Pattern `[,;|]` nghĩa là một trong các ký tự dấu phẩy, chấm phẩy hoặc dấu gạch đứng.

Có thể dùng `Pattern` đã biên dịch:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

Pattern delimiter = Pattern.compile("[,;|]+");

Scanner scanner = new Scanner("red,,green;blue|||yellow");
scanner.useDelimiter(delimiter);
```

Dùng `+` để xem một chuỗi delimiter liên tiếp như một dấu phân cách. Nếu bỏ `+`, mỗi ký tự delimiter riêng lẻ là một lần khớp.

`useDelimiter()` trả về chính Scanner để có thể nối lời gọi. Thay delimiter chỉ ảnh hưởng cách đọc token; nó không thay đổi cách `nextLine()` đọc phần còn lại của dòng.

## 14. Delimiter là regex, không phải chuỗi ký tự thông thường

Vì delimiter là regular expression, các ký tự đặc biệt cần được escape nếu muốn dùng theo nghĩa đen.

Ví dụ tách theo dấu chấm phẩy:

```java
Scanner scanner = new Scanner("A;B;C");
scanner.useDelimiter(";");
```

Ví dụ tách theo dấu chấm `.`:

```java
Scanner scanner = new Scanner("one.two.three");
scanner.useDelimiter("\\.");
```

Dấu chấm trong regex có nghĩa là “bất kỳ ký tự nào”; `\\.` trong Java string tạo regex `\.`, nghĩa là dấu chấm literal.

Một số ký tự đặc biệt thường cần chú ý: `.`, `*`, `+`, `?`, `|`, `(`, `)`, `[`, `]`, `{`, `}`, `^`, `$` và dấu gạch chéo ngược.

Nếu delimiter đến từ input người dùng và ý định là phân cách theo chuỗi literal, dùng `Pattern.quote(delimiter)` để tránh vô tình diễn giải nội dung như regex.

## 15. Dùng delimiter để đọc bản ghi có cấu trúc

Ví dụ dữ liệu dùng dấu `|` phân cách các trường:

```text
user-01|Lan|28
user-02|Minh|31
```

Có thể đọc từng dòng rồi tạo Scanner cho từng bản ghi. Ví dụ hoàn chỉnh:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class PipeRecordReader {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");

        try (Scanner fileScanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (fileScanner.hasNextLine()) {
                String line = fileScanner.nextLine();

                try (Scanner row = new Scanner(line)) {
                    row.useDelimiter("\\|");

                    String id = row.next();
                    String name = row.next();
                    int age = row.nextInt();

                    System.out.println(id + " " + name + " " + age);
                }
            }
        }
    }
}
```

Ví dụ này phù hợp với định dạng đơn giản không có delimiter nằm bên trong trường. Nếu trường có thể chứa dấu `|`, dấu nháy hoặc escape, cần định nghĩa grammar rõ ràng hoặc dùng parser cho định dạng đó.

Trong code ứng dụng, nên dùng try-with-resources cho scanner nguồn file và bảo đảm scanner từng dòng được đóng ngay cả khi parse ném exception. Một ví dụ an toàn hơn:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ValidatedPipeRecordReader {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");
        int lineNumber = 0;

        try (Scanner fileScanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (fileScanner.hasNextLine()) {
                String line = fileScanner.nextLine();
                lineNumber++;

                try (Scanner row = new Scanner(line)) {
                    row.useDelimiter("\\|");

                    if (!row.hasNext()) {
                        continue;
                    }

                    String id = row.next();
                    if (!row.hasNext()) {
                        throw new IllegalArgumentException(
                                "Missing name at line " + lineNumber);
                    }
                    String name = row.next();

                    if (!row.hasNextInt()) {
                        throw new IllegalArgumentException(
                                "Invalid age at line " + lineNumber);
                    }

                    int age = row.nextInt();
                    if (row.hasNext()) {
                        throw new IllegalArgumentException(
                                "Unexpected field at line " + lineNumber);
                    }

                    System.out.println(id + " " + name + " " + age);
                }
            }
        }
    }
}
```

## 16. Locale ảnh hưởng cách phân tích số

Scanner dùng locale để nhận diện dạng số. Dấu thập phân và dấu phân nhóm có thể khác nhau giữa các locale.

```java
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1.234,50");
scanner.useLocale(Locale.GERMANY);

double amount = scanner.nextDouble();
System.out.println(amount);
scanner.close();
```

Với locale Germany, dấu phẩy là dấu thập phân và dấu chấm thường là dấu phân nhóm. Nếu dữ liệu được tạo theo một locale khác, cần cấu hình đúng locale trước khi đọc số.

Đối với file hoặc giao thức trao đổi dữ liệu, không nên phụ thuộc locale mặc định của máy. Hãy quy định định dạng số và locale rõ ràng ở cả bên tạo lẫn bên đọc.

Ví dụ dùng `double` ở đây chỉ minh họa parsing. Với số tiền hoặc phép tính cần thập phân chính xác, hãy cân nhắc `nextBigDecimal()` để tránh sai số biểu diễn nhị phân của `double`.

Có thể kiểm tra locale hiện tại bằng `locale()` và thay đổi bằng `useLocale(Locale)`.

## 17. Radix khi đọc số nguyên

Scanner mặc định đọc số nguyên theo radix 10. Có thể đổi radix:

```java
Scanner scanner = new Scanner("1010 FF");
scanner.useRadix(16);

int first = scanner.nextInt();
int second = scanner.nextInt();

System.out.println(first);  // 4112 (0x1010)
System.out.println(second); // 255
scanner.close();
```

Với radix 16, token `1010` có giá trị 4112 theo hệ thập lục phân; `FF` có giá trị 255.

Có thể đặt radix cho từng lần đọc bằng overload:

```java
Scanner scanner = new Scanner("1010 FF");

int binary = scanner.nextInt(2);
int hexadecimal = scanner.nextInt(16);

System.out.println(binary);      // 10
System.out.println(hexadecimal); // 255
scanner.close();
```

`useRadix()` thay radix mặc định cho các thao tác số nguyên tiếp theo. Overload nhận radix cho phép mỗi token dùng cơ số riêng. Radix phải nằm trong phạm vi được Java hỗ trợ, từ `Character.MIN_RADIX` đến `Character.MAX_RADIX`.

## 18. hasNext(Pattern) và next(Pattern)

Scanner có thể kiểm tra token tiếp theo theo regex:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

Pattern codePattern = Pattern.compile("[A-Z]{2}-[0-9]{4}");

Scanner scanner = new Scanner("AB-1234 invalid CD-5678");

while (scanner.hasNext()) {
    if (scanner.hasNext(codePattern)) {
        String code = scanner.next(codePattern);
        System.out.println("valid=" + code);
    } else {
        System.out.println("invalid=" + scanner.next());
    }
}
scanner.close();
```

`hasNext(pattern)` kiểm tra token kế tiếp có khớp pattern không mà không tiêu thụ token. `next(pattern)` đọc token nếu khớp; nếu không, nó ném `InputMismatchException` và token không bị tiêu thụ.

Mẫu này hữu ích khi token có grammar đơn giản như mã đơn hàng, mã bưu chính hoặc identifier. Với grammar phức tạp nhiều dòng hoặc cần báo lỗi chi tiết theo vị trí ký tự, parser chuyên dụng thường phù hợp hơn.

## 19. nextLine(), hasNextLine() và đọc theo dòng

Khi dữ liệu có cấu trúc theo dòng, có thể dùng:

- `hasNextLine()`: kiểm tra còn dòng đầu vào hay không.
- `nextLine()`: trả phần còn lại của dòng hiện tại, không bao gồm ký tự kết thúc dòng.

```java
Scanner scanner = new Scanner(
        "first line\nsecond line\nthird line");

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    System.out.println("[" + line + "]");
}
scanner.close();
```

Đọc theo dòng phù hợp khi mỗi dòng là một bản ghi hoặc khi muốn tự kiểm soát parsing của từng dòng.

Nếu mỗi dòng có nhiều trường, có thể đọc line rồi dùng một parser hoặc Scanner thứ hai trên String. Cách này giúp thông báo lỗi gắn với số dòng và tránh nhầm lẫn giữa token và line.

## 20. findInLine(), findWithinHorizon() và skip()

Ngoài mô hình token, Scanner còn có các thao tác tìm pattern trong vùng input:

- `findInLine(pattern)`: tìm pattern trong phần còn lại của dòng hiện tại.
- `findWithinHorizon(pattern, horizon)`: tìm pattern trong một vùng giới hạn theo số ký tự; horizon bằng 0 nghĩa là không giới hạn horizon.
- `skip(pattern)`: bỏ qua phần input tiếp theo nếu nó khớp pattern tại vị trí hiện tại.

Ví dụ tìm mã trong một dòng:

```java
Scanner scanner = new Scanner("Order: AB-1234 status: ready");

String orderCode = scanner.findInLine("[A-Z]{2}-[0-9]{4}");
System.out.println(orderCode); // AB-1234

scanner.close();
```

Các phương thức này hữu ích khi nguồn có phần văn bản tự do xen với trường cần trích xuất. Chúng có semantics tiêu thụ input khác với `next()`; cần đọc kỹ vị trí hiện tại và vùng tìm kiếm để tránh bỏ qua dữ liệu không mong muốn.

## 21. Xử lý lỗi và trạng thái Scanner

Một số lỗi phổ biến:

| Exception/API | Nguyên nhân |
|---|---|
| `NoSuchElementException` | Gọi `next()`, `nextInt()` hoặc `nextLine()` khi không còn phần tử/dòng |
| `InputMismatchException` | Token kế tiếp không khớp kiểu hoặc pattern được yêu cầu |
| `IllegalStateException` | Dùng Scanner sau khi đã đóng |
| `ioException()` | Trả về IOException cuối cùng xảy ra khi đọc nguồn underlying, nếu có |

Scanner có thể xem IOException từ nguồn như kết thúc input trong quá trình quét; do đó, khi cần phân biệt EOF bình thường với lỗi I/O, kiểm tra `ioException()` sau khi đọc xong.

Ví dụ:

```java
import java.io.IOException;
import java.util.Scanner;

public final class ReadFailureCheck {
    private static void process(String line) {
        System.out.println(line);
    }

    public static void read(Readable readable) {
        Scanner scanner = new Scanner(readable);

        try {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }

            IOException failure = scanner.ioException();
            if (failure != null) {
                throw new IllegalStateException(
                        "Cannot read input", failure);
            }
        } finally {
            scanner.close();
        }
    }
}
```

Nếu Scanner được tạo từ nguồn String thì lỗi I/O thường không phải mối quan tâm. Với file, socket hoặc reader tùy biến, cần quyết định rõ cách xử lý lỗi và vòng đời nguồn.

## 22. Scanner không thread-safe

Scanner không được thiết kế để nhiều thread gọi đồng thời trên cùng instance. Nếu nhiều thread cùng đọc một Scanner, chúng có thể cạnh tranh việc tiêu thụ token và khiến thứ tự dữ liệu không xác định theo ý định ứng dụng.

Các cách tổ chức tốt:

- Một thread sở hữu Scanner và phân phối các bản ghi đã đọc cho worker khác.
- Dùng một Scanner riêng cho mỗi nguồn độc lập.
- Nếu buộc phải chia sẻ một instance, đồng bộ toàn bộ thao tác đọc liên quan bằng một lock chung, nhưng thường nên tránh vì việc đọc có thể block.

Không nhầm việc nguồn underlying thread-safe với việc Scanner tự thread-safe. Scanner giữ trạng thái nội bộ như delimiter, locale, vị trí token và buffer; những trạng thái này cần một chủ sở hữu rõ ràng.

## 23. Hiệu năng và khi nào không nên dùng Scanner

Scanner tiện lợi vì tích hợp tokenization, regex và parsing số. Đổi lại, nó có chi phí xử lý pattern và chuyển đổi kiểu.

Cân nhắc lựa chọn theo workload:

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Đọc input console tương tác | Scanner |
| Phân tích chuỗi hoặc file nhỏ theo token | Scanner |
| Đọc file lớn theo dòng, parser tự viết | BufferedReader hoặc Files.newBufferedReader |
| Parse định dạng có grammar phức tạp | Parser chuyên dụng |
| Đọc CSV có quoting/escape | CSV parser chuyên dụng |
| Đọc byte/binary protocol | InputStream/DataInputStream hoặc ByteBuffer tùy định dạng |
| Xử lý dữ liệu tốc độ cao | Đọc theo buffer và parser tối ưu, sau khi benchmark |

Scanner không phải API lỗi thời; nó vẫn có vị trí rõ ràng cho parsing văn bản đơn giản. Nhưng không nên dùng nó mặc định cho mọi định dạng hoặc luồng dữ liệu lớn.

Nếu delimiter regex phức tạp và input không tin cậy, cần giới hạn kích thước input và tránh pattern có thể gây backtracking quá mức. Một regex tốn kém có thể làm parsing chậm đáng kể.

## 24. Ví dụ tổng hợp: nhập danh sách điểm có kiểm tra dữ liệu

Ví dụ đọc các số thực, bỏ token sai và kết thúc khi hết input:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Scanner;

public final class ScoreReader {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        scanner.useLocale(Locale.US);

        List<Double> scores = new ArrayList<Double>();

        System.out.println("Nhap diem, token khong hop le se bi bo qua:");

        while (scanner.hasNext()) {
            if (scanner.hasNextDouble()) {
                scores.add(scanner.nextDouble());
            } else {
                String invalid = scanner.next();
                System.out.println("Bo qua token: " + invalid);
            }
        }

        double total = 0.0;
        for (Double score : scores) {
            total += score;
        }

        if (!scores.isEmpty()) {
            System.out.println("Count = " + scores.size());
            System.out.println("Average = " + total / scores.size());
        }

        // Không đóng System.in nếu ứng dụng còn thành phần khác cần đọc.
    }
}
```

Ví dụ này dùng locale US để dấu thập phân có ý nghĩa rõ ràng. Vòng lặp luôn tiêu thụ token dù hợp lệ hay không, tránh kẹt tại token sai.

Trong ứng dụng thật, cần xác định cách kết thúc input, giới hạn số lượng điểm và xử lý IOException nếu nguồn không phải System.in.

## 25. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Trộn `nextInt()` rồi `nextLine()` mà không tiêu thụ phần dòng còn lại | Nhận chuỗi rỗng ngoài ý muốn | Gọi nextLine để bỏ phần còn lại hoặc đọc theo dòng rồi parse |
| `hasNextInt()` false nhưng không tiêu thụ token | Vòng lặp lặp mãi cùng token | Bỏ qua token sai hoặc dừng và báo lỗi |
| Gọi `next()` khi không kiểm tra EOF | NoSuchElementException | Kiểm tra hasNext trước |
| Nghĩ delimiter là chuỗi literal | Regex có thể tách sai | Escape ký tự hoặc dùng Pattern.quote |
| Dùng Scanner cho CSV phức tạp | Hỏng trường có quote/escape/delimiter bên trong | Dùng CSV parser |
| Không cấu hình locale cho dữ liệu số cố định | Dấu thập phân/phân nhóm không khớp | Dùng useLocale rõ ràng |
| Dùng radix mặc định cho số hex/binary | Parse sai hoặc InputMismatchException | Dùng useRadix hoặc overload nextInt(radix) |
| Đóng Scanner trên System.in quá sớm | Các thành phần khác không đọc được input | Quy định một owner cho System.in |
| Không chỉ định charset khi đọc file | Kết quả phụ thuộc môi trường | Dùng Path/Reader với Charset rõ ràng |
| Chia sẻ Scanner giữa nhiều thread | Token bị tiêu thụ cạnh tranh | Một thread sở hữu hoặc đồng bộ rõ ràng |
| Không kiểm tra ioException() | Nhầm lỗi I/O thành EOF | Kiểm tra sau khi quét nguồn có thể lỗi |
| Dùng regex delimiter phức tạp với input không tin cậy | Parsing tốn CPU | Giới hạn input và thiết kế pattern an toàn |

## 26. Bài thực hành

**Bối cảnh:** Xây một công cụ dòng lệnh đọc danh sách người dùng từ console và file. Mỗi bản ghi gồm mã, tên và tuổi; dữ liệu có thể chứa token sai hoặc delimiter tùy cấu hình.

### Bài A — Token cơ bản

1. Tạo Scanner từ một String có tên, tuổi và trạng thái.
2. Đọc bằng next(), nextInt() và nextBoolean().
3. Kiểm tra hasNext trước mỗi lần đọc.
4. Thử thêm token không hợp lệ.
5. Giải thích khi nào Scanner tiêu thụ token.

### Bài B — Token và line

1. Đọc một số nguyên bằng nextInt().
2. Gọi nextLine() và quan sát phần còn lại của dòng.
3. Sửa bằng cách tiêu thụ newline hoặc đọc toàn bộ theo line.
4. Nhập tên có khoảng trắng.
5. Chọn mô hình phù hợp với dữ liệu thực tế.

### Bài C — Delimiter regex

1. Tách chuỗi bằng dấu phẩy, chấm phẩy và pipe.
2. Thử delimiter là dấu chấm literal.
3. Dùng Pattern.quote với delimiter do người dùng cung cấp.
4. Kiểm tra delimiter lặp liên tiếp.
5. Giải thích giới hạn khi dữ liệu có quoting/escaping.

### Bài D — Locale và radix

1. Đọc số thập phân theo Locale.US.
2. Đọc số theo Locale.GERMANY.
3. Đọc token số nguyên ở radix 2 và radix 16.
4. Thử token sai và xử lý InputMismatchException.
5. Kiểm tra kết quả khi đổi locale/radix.

### Bài E — Đọc file và quản lý tài nguyên

1. Tạo file UTF-8 có nhiều dòng.
2. Đọc bằng Scanner(Path, Charset).
3. Phân tích từng dòng thành các trường.
4. Kiểm tra và báo lỗi theo số dòng.
5. Bảo đảm Scanner/Reader được đóng và kiểm tra ioException khi cần.

**Tiêu chí hoàn thành:** giải thích được source/delimiter/token, phân biệt next và nextLine, xử lý token sai không gây vòng lặp vô hạn, cấu hình delimiter/locale/radix, và quản lý charset/lifecycle của nguồn.

## 27. Ghi nhớ trọng tâm

- Scanner đọc nguồn văn bản và tách token dựa trên delimiter regex; delimiter mặc định là whitespace.
- `hasNext()` kiểm tra token mà không tiêu thụ; `next()` đọc và tiêu thụ token.
- Các phương thức `nextInt()`, `nextDouble()`, `nextBoolean()` chuyển token sang kiểu tương ứng; token sai có thể gây InputMismatchException.
- Sau InputMismatchException, token gây lỗi chưa bị tiêu thụ; phải bỏ qua hoặc xử lý token trước khi thử tiếp.
- `nextLine()` đọc phần còn lại của dòng, không tương đương `next()`; chú ý newline còn lại sau nextInt/next.
- `useDelimiter()` nhận regex; escape ký tự đặc biệt hoặc dùng Pattern.quote khi cần delimiter literal.
- Locale ảnh hưởng parsing số; radix ảnh hưởng parsing số nguyên. Cấu hình rõ ràng khi định dạng dữ liệu đã quy định.
- Dùng charset tường minh khi đọc file để kết quả không phụ thuộc môi trường.
- Scanner đóng nguồn underlying khi đóng Scanner; không đóng System.in nếu thành phần khác còn cần dùng.
- Scanner không thread-safe; nên có một thread sở hữu mỗi instance.
- `ioException()` giúp phân biệt lỗi I/O cuối cùng với việc kết thúc input.
- Scanner phù hợp với input văn bản đơn giản; CSV phức tạp, binary protocol hoặc file rất lớn có thể cần parser/reader chuyên dụng.

### Tài liệu tham khảo chuẩn

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html)
- [Java SE API — Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html)
- [Java SE API — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#newBufferedReader(java.nio.file.Path,java.nio.charset.Charset))
- [Java SE API — StandardCharsets](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html)
