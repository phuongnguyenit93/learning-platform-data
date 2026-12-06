# next, hasNext và các phương thức đọc kiểu số

## 1. Scanner đọc dữ liệu theo token

`java.util.Scanner` là API chuẩn từ Java 5 để đọc dữ liệu từ `InputStream`, `Readable`, file hoặc chuỗi. Scanner chia dữ liệu thành các token theo delimiter rồi cung cấp phương thức đọc token và chuyển đổi token sang kiểu dữ liệu.

Các thao tác thường dùng:

- `next()` lấy token tiếp theo dưới dạng `String`.
- `hasNext()` kiểm tra có token tiếp theo hay không.
- `nextInt()`, `nextLong()`, `nextDouble()` và các phương thức tương tự đọc token rồi chuyển sang kiểu số.
- `hasNextInt()`, `hasNextLong()`, `hasNextDouble()` kiểm tra token kế tiếp có chuyển đổi được hay không mà không tiêu thụ token.
- `nextLine()` đọc phần còn lại của dòng hiện tại.
- `useDelimiter()` thay đổi quy tắc phân tách token.

Scanner vẫn hữu ích cho chương trình dòng lệnh, dữ liệu đầu vào nhỏ, công cụ quản trị và các tình huống cần đọc token có chuyển đổi kiểu. Với file lớn hoặc đường xử lý cần throughput cao, việc phân tích regex và chuyển đổi linh hoạt của Scanner có thể tạo overhead; hãy benchmark và cân nhắc `BufferedReader` cùng parser chuyên biệt nếu phù hợp.

Bài thuộc chương **Scanner** của module `JAVA_VERSION_JAVA5`. Module tập trung vào các API Java 5 còn được sử dụng trong Java hiện đại. Nội dung giải thích cách đọc token, kiểm tra dữ liệu trước khi chuyển đổi, đọc số theo radix và locale, xử lý EOF, khôi phục sau dữ liệu sai và quản lý tài nguyên.

## 2. Token, delimiter và dòng văn bản

Theo mặc định, Scanner dùng whitespace làm delimiter. Whitespace có thể gồm dấu cách, tab và ký tự xuống dòng.

Với dữ liệu:

```text
42 Alice Nguyen
18 Bob Tran
```

Các lệnh:

```java
Scanner scanner = new Scanner(input);

int age = scanner.nextInt();
String firstName = scanner.next();

int nextAge = scanner.nextInt();
String nextFirstName = scanner.next();
```

đọc theo token, không đọc theo từng dòng. Sau `nextInt()`, Scanner ở ngay sau token số; `next()` tiếp tục lấy token kế tiếp.

Với chuỗi đầu vào `42 Alice Nguyen`, các token là `42`, `Alice`, `Nguyen`. `next()` không biết rằng `Alice Nguyen` có thể là một tên đầy đủ; nó chỉ lấy token theo delimiter.

### 2.1. Đổi delimiter

Có thể dùng `useDelimiter(String)` để chỉ định regex phân tách:

```java
Scanner scanner = new Scanner("red,green,blue");
scanner.useDelimiter(",");

while (scanner.hasNext()) {
    String color = scanner.next();
    System.out.println(color);
}
```

Delimiter là regular expression, không phải chuỗi literal luôn luôn. Nếu delimiter có ký tự mang ý nghĩa đặc biệt trong regex, cần escape đúng.

Ví dụ đọc các trường phân tách bằng dấu phẩy và có khoảng trắng xung quanh:

```java
Scanner scanner = new Scanner("alpha, beta, gamma");
scanner.useDelimiter("\\s*,\\s*");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
```

`useDelimiter` ảnh hưởng các thao tác token như `next()` và `hasNext()`. Nó không biến `nextLine()` thành thao tác đọc token; `nextLine()` vẫn làm việc theo ranh giới dòng.

### 2.2. Scanner không phải CSV parser đầy đủ

Regex dấu phẩy đơn giản chỉ phù hợp với dữ liệu phân tách đơn giản. CSV thực tế có thể chứa:

- Trường được đặt trong dấu ngoặc kép.
- Dấu phẩy nằm bên trong trường được quote.
- Dấu ngoặc kép được escape.
- Trường chứa newline.
- Quy tắc encoding và dòng khác nhau.

Ví dụ `name,description` với description là `"cache, distributed"` không thể được phân tích đúng chỉ bằng `useDelimiter(",")`. Khi xử lý CSV thực tế, dùng thư viện CSV có hỗ trợ quy tắc quoting/escaping thay vì tự mở rộng regex Scanner.

## 3. next() và hasNext()

### 3.1. next() tiêu thụ một token

`next()` trả về token tiếp theo và di chuyển vị trí đọc qua token đó.

```java
Scanner scanner = new Scanner("java concurrency");

String first = scanner.next();  // "java"
String second = scanner.next(); // "concurrency"
```

Nếu không còn token, `next()` ném `NoSuchElementException`. Nếu Scanner đã đóng, thao tác ném `IllegalStateException`.

### 3.2. hasNext() kiểm tra mà không tiêu thụ token

`hasNext()` trả `true` nếu còn token tiếp theo và `false` nếu đã hết input.

```java
Scanner scanner = new Scanner("one two three");

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
```

`hasNext()` không tiêu thụ token. Vì vậy, có thể gọi nó để kiểm tra trước khi gọi `next()`.

Tuy nhiên, với input tương tác hoặc stream chưa kết thúc, `hasNext()` có thể phải chờ dữ liệu đến. Không hiểu `hasNext()` là phép kiểm tra tức thời, không blocking. Khi đọc từ `System.in`, nó thường chờ người dùng nhập thêm hoặc gửi EOF.

### 3.3. hasNext() không kiểm tra kiểu dữ liệu

`hasNext()` chỉ xác nhận còn token. Nó không bảo đảm token có thể chuyển thành số:

```java
Scanner scanner = new Scanner("123 hello");

System.out.println(scanner.hasNext()); // true
System.out.println(scanner.nextInt()); // 123
System.out.println(scanner.hasNext()); // true
```

Sau token `123`, token `hello` vẫn tồn tại nên `hasNext()` trả `true`. Nếu gọi `nextInt()` ở thời điểm đó, Scanner ném `InputMismatchException`.

Khi biết kiểu dữ liệu mong đợi, hãy dùng `hasNextInt()`, `hasNextLong()`, `hasNextDouble()` hoặc phương thức kiểm tra tương ứng thay vì chỉ dùng `hasNext()`.

## 4. Đọc kiểu số bằng nextInt và các phương thức liên quan

Scanner cung cấp các phương thức đọc token thành kiểu số:

| Phương thức | Kiểu kết quả | Phương thức kiểm tra |
| --- | --- | --- |
| `nextByte()` | `byte` | `hasNextByte()` |
| `nextShort()` | `short` | `hasNextShort()` |
| `nextInt()` | `int` | `hasNextInt()` |
| `nextLong()` | `long` | `hasNextLong()` |
| `nextFloat()` | `float` | `hasNextFloat()` |
| `nextDouble()` | `double` | `hasNextDouble()` |
| `nextBigInteger()` | `BigInteger` | `hasNextBigInteger()` |
| `nextBigDecimal()` | `BigDecimal` | `hasNextBigDecimal()` |

Mỗi phương thức `next...` lấy token kế tiếp và chuyển đổi theo quy tắc của kiểu dữ liệu, radix hoặc locale đang áp dụng.

Ví dụ:

```java
Scanner scanner = new Scanner("25 9000000000 3.75");

int count = scanner.nextInt();
long total = scanner.nextLong();
double ratio = scanner.nextDouble();
```

Scanner cũng có `nextBoolean()` và `hasNextBoolean()` để đọc giá trị boolean. Phương thức này nhận token biểu diễn `true` hoặc `false` theo quy tắc của API; token khác không được xem là false mà gây `InputMismatchException` khi gọi `nextBoolean()`.

### 4.1. Kiểm tra trước khi đọc

Khi dữ liệu đầu vào có thể sai, kiểm tra trước giúp tránh exception cho trường hợp thông thường:

```java
Scanner scanner = new Scanner("18 twenty 30");

if (scanner.hasNextInt()) {
    int first = scanner.nextInt();
    System.out.println(first);
}

if (scanner.hasNextInt()) {
    int second = scanner.nextInt();
    System.out.println(second);
} else if (scanner.hasNext()) {
    String invalid = scanner.next();
    System.out.println("Invalid token: " + invalid);
}

if (scanner.hasNextInt()) {
    int third = scanner.nextInt();
    System.out.println(third);
}
```

`hasNextInt()` không tiêu thụ token. Khi token hiện tại không hợp lệ, cần quyết định cách xử lý: bỏ token bằng `next()`, báo lỗi, yêu cầu nhập lại hoặc dừng. Nếu chỉ lặp lại `hasNextInt()` mà không tiêu thụ token sai, vòng lặp sẽ kiểm tra mãi cùng một token.

### 4.2. Kiểm tra không thay thế xử lý exception

Giữa `hasNextInt()` và `nextInt()`, input có thể thay đổi nếu nhiều thread cùng truy cập Scanner; Scanner không thread-safe. Ngoài ra, trạng thái nguồn input có thể phát sinh lỗi. Trong code có yêu cầu độ tin cậy cao, vẫn cần xử lý các exception theo hợp đồng API.

Thông thường nên để một thread sở hữu Scanner và thực hiện cả bước kiểm tra lẫn đọc trong cùng luồng điều khiển.

## 5. InputMismatchException và cách khôi phục

`nextInt()` ném `InputMismatchException` khi token kế tiếp không thể chuyển thành `int`, ví dụ token chứa chữ hoặc số nằm ngoài miền `int`.

Một chi tiết quan trọng: khi `nextInt()` ném `InputMismatchException`, token gây lỗi **không bị tiêu thụ**. Nếu tiếp tục gọi `nextInt()` mà không xử lý token, lỗi sẽ lặp lại.

Ví dụ phục hồi:

```java
Scanner scanner = new Scanner("12 abc 34");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("value=" + value);
    } else {
        String invalid = scanner.next();
        System.out.println("skip invalid token=" + invalid);
    }
}
```

Luồng xử lý:

1. `hasNext()` xác nhận còn token.
2. `hasNextInt()` kiểm tra token hiện tại.
3. Nếu hợp lệ, `nextInt()` tiêu thụ và chuyển đổi.
4. Nếu không hợp lệ, `next()` tiêu thụ token sai để vòng lặp tiến triển.

Không nên bắt `InputMismatchException` rồi bỏ qua mà không tiêu thụ token. Hãy định nghĩa chính sách rõ: bỏ token, yêu cầu nhập lại, ghi lỗi hoặc dừng xử lý.

### 5.1. Phân biệt các exception chính

| Exception | Tình huống |
| --- | --- |
| `InputMismatchException` | Token tồn tại nhưng không chuyển đổi được theo kiểu/radix/locale yêu cầu |
| `NoSuchElementException` | Không còn token hoặc dòng để đọc |
| `IllegalStateException` | Scanner đã bị đóng |
| `IllegalArgumentException` | Một đối số như radix hoặc pattern không hợp lệ |

`InputMismatchException` là một lớp con của `NoSuchElementException`, vì vậy khi bắt exception theo thứ tự, bắt lớp cụ thể trước lớp cha nếu cần xử lý khác nhau.

## 6. Đọc số theo radix

Các phương thức số nguyên có overload nhận radix:

- `nextInt(int radix)`.
- `nextLong(int radix)`.
- `nextShort(int radix)`.
- `nextByte(int radix)`.
- Các phương thức `hasNext...` tương ứng cũng có overload radix.

Radix là cơ số biểu diễn số. Scanner hỗ trợ radix từ `Character.MIN_RADIX` đến `Character.MAX_RADIX`, tức từ 2 đến 36.

Ví dụ đọc hexadecimal:

```java
Scanner scanner = new Scanner("FF 10");

int first = scanner.nextInt(16);  // 255
int second = scanner.nextInt(16); // 16
```

Có thể đặt radix mặc định cho Scanner bằng `useRadix()`:

```java
Scanner scanner = new Scanner("1010 1111");
scanner.useRadix(2);

int first = scanner.nextInt();  // 10
int second = scanner.nextInt(); // 15
```

`radix()` trả về radix hiện tại. Nếu không cấu hình, radix mặc định là 10.

Dùng radix tường minh giúp code dễ đọc khi dữ liệu có quy ước cơ số riêng. Không nên thay đổi radix giữa chừng mà không làm rõ định dạng của từng trường.

## 7. Locale và cách phân tích số

Scanner sử dụng locale để diễn giải các biểu diễn số có dấu phân cách hàng nghìn hoặc dấu thập phân. Locale mặc định lấy từ môi trường JVM, vì vậy cùng một chuỗi có thể được diễn giải khác nhau khi chạy trên máy có locale khác nhau.

Có thể chỉ định locale:

```java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Scanner;

Scanner us = new Scanner("1,234.50");
us.useLocale(Locale.US);

BigDecimal usAmount = us.nextBigDecimal();

Scanner germany = new Scanner("1.234,50");
germany.useLocale(Locale.GERMANY);

BigDecimal germanAmount = germany.nextBigDecimal();
```

Trong ví dụ:

- `Locale.US` dùng dấu phẩy phân nhóm và dấu chấm thập phân.
- `Locale.GERMANY` dùng dấu chấm phân nhóm và dấu phẩy thập phân.
- Cả hai token được chuyển thành `BigDecimal` có giá trị thập phân tương ứng.

### 7.1. Đặt locale trước khi đọc

Locale ảnh hưởng quy tắc phân tích số. Hãy gọi `useLocale()` trước các thao tác `hasNextDouble()`, `nextDouble()` hoặc `nextBigDecimal()`.

Ví dụ:

```java
Scanner scanner = new Scanner("12,75");
scanner.useLocale(Locale.GERMANY);

if (scanner.hasNextDouble()) {
    double value = scanner.nextDouble();
}
```

Nếu không chỉ định locale, Scanner dùng locale mặc định. Điều này có thể gây lỗi khó tái hiện giữa máy developer, CI và production. Với input theo giao thức, file định dạng cố định hoặc dữ liệu máy đọc, hãy quy định locale thay vì dựa vào default locale.

### 7.2. Dùng BigDecimal cho giá trị thập phân cần chính xác

`nextFloat()` và `nextDouble()` tạo giá trị dấu phẩy động nhị phân. Chúng phù hợp cho tính toán khoa học hoặc đại lượng chấp nhận sai số biểu diễn.

Với tiền tệ, số đo cần quy tắc thập phân chính xác hoặc dữ liệu tài chính, cân nhắc `nextBigDecimal()`:

```java
Scanner scanner = new Scanner("1250.30");
scanner.useLocale(Locale.US);

BigDecimal amount = scanner.nextBigDecimal();
```

`BigDecimal` giữ biểu diễn thập phân chính xác theo token đã phân tích. Khi tính toán tiếp, vẫn cần quy định scale và rounding mode phù hợp nghiệp vụ.

## 8. nextLine khác next như thế nào?

`next()` đọc một token theo delimiter. `nextLine()` đọc phần còn lại của dòng hiện tại đến ký tự kết thúc dòng và trả về nội dung dòng đó, không gồm line separator.

Ví dụ:

```java
Scanner scanner = new Scanner("Ada Lovelace\nGrace Hopper");

String first = scanner.nextLine();
String second = scanner.nextLine();
```

`first` là `Ada Lovelace`; `second` là `Grace Hopper`.

### 8.1. Lỗi thường gặp khi trộn nextInt và nextLine

Xét input:

```text
25
Ada Lovelace
```

Code sau thường gây bất ngờ:

```java
Scanner scanner = new Scanner(input);

int age = scanner.nextInt();
String name = scanner.nextLine();
```

`nextInt()` chỉ tiêu thụ token `25`, không tiêu thụ phần còn lại của dòng. Ngay sau token là newline, vì vậy `nextLine()` đọc phần còn lại của dòng hiện tại và thường trả về chuỗi rỗng. Nó không tự chuyển sang dòng kế tiếp.

Cách xử lý khi muốn đọc dòng tiếp theo:

```java
int age = scanner.nextInt();
scanner.nextLine(); // Tiêu thụ phần còn lại của dòng chứa số.
String name = scanner.nextLine();
```

Nếu input có thể chứa khoảng trắng hoặc trường văn bản nhiều từ, nên cân nhắc đọc từng dòng bằng `nextLine()` rồi phân tích riêng từng dòng. Cách đó làm ranh giới bản ghi rõ ràng hơn.

### 8.2. hasNextLine và EOF

`hasNextLine()` kiểm tra còn dòng để đọc hay không; `nextLine()` đọc dòng tiếp theo. Dòng rỗng vẫn là một dòng hợp lệ, nên `nextLine()` có thể trả chuỗi rỗng mà không phải EOF.

Phân biệt:

- `hasNext()` kiểm tra còn token theo delimiter.
- `hasNextLine()` kiểm tra còn dòng.
- `next()` lấy token.
- `nextLine()` lấy phần còn lại của dòng.

Cả `hasNextLine()` và `hasNext()` có thể chờ thêm dữ liệu khi nguồn chưa kết thúc, ví dụ terminal đang chờ người dùng nhập.

## 9. Mẫu đọc input tương tác có kiểm tra

Ví dụ chương trình yêu cầu tuổi là số nguyên dương. Nếu token sai, chương trình tiêu thụ token đó và yêu cầu nhập lại:

```java
import java.util.Scanner;

public class ReadIntegerDemo {

    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);
        int age = -1;

        while (age <= 0) {
            System.out.print("Enter age (positive integer): ");

            if (!scanner.hasNext()) {
                System.out.println("No more input.");
                return;
            }

            if (scanner.hasNextInt()) {
                int candidate = scanner.nextInt();

                if (candidate > 0) {
                    age = candidate;
                } else {
                    System.out.println("Age must be positive.");
                }
            } else {
                String invalid = scanner.next();
                System.out.println("Invalid integer: " + invalid);
            }
        }

        scanner.nextLine(); // Bỏ phần còn lại của dòng chứa tuổi.
        System.out.print("Enter full name: ");

        if (!scanner.hasNextLine()) {
            System.out.println("Name is missing.");
            return;
        }

        String name = scanner.nextLine();
        System.out.println("age=" + age + ", name=" + name);

        // Không đóng scanner vì chương trình không sở hữu System.in.
    }
}
```

Vòng lặp này xử lý được EOF và token không hợp lệ. `hasNext()` có thể block khi đang chờ người dùng nhập, đây là hành vi bình thường của input tương tác.

Trong ứng dụng lớn, nên có một thành phần sở hữu `System.in` và chịu trách nhiệm đóng hoặc giữ nó theo vòng đời ứng dụng. Không tạo nhiều Scanner độc lập cùng đọc một `System.in`, vì chúng có thể đọc trước dữ liệu của nhau.

## 10. Đọc file và quản lý tài nguyên

Scanner có thể đọc file với charset được chỉ định:

```java
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Scanner;

public class ReadFileDemo {

    public static void main(String[] args) throws FileNotFoundException {
        Scanner scanner = null;

        try {
            scanner = new Scanner(
                    new File("numbers.txt"),
                    "UTF-8"
            );

            while (scanner.hasNext()) {
                if (scanner.hasNextInt()) {
                    int value = scanner.nextInt();
                    System.out.println(value);
                } else {
                    String invalid = scanner.next();
                    System.out.println("skip=" + invalid);
                }
            }

            if (scanner.ioException() != null) {
                System.err.println(
                    "Read failed: " + scanner.ioException()
                );
            }
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }
}
```

Dạng `try/finally` được dùng để giữ tương thích với Java 5. `try-with-resources` chỉ có từ Java 7 nên không dùng trong ví dụ yêu cầu chạy trên Java 5.

### 10.1. Scanner đóng nguồn input

Khi gọi `close()`, Scanner đóng nguồn underlying nếu nguồn đó triển khai `Closeable`. Vì vậy:

- Đóng Scanner đọc file khi đã hoàn tất.
- Không đóng Scanner bọc `System.in` nếu ứng dụng hoặc thành phần khác còn cần đọc từ standard input.
- Không tạo nhiều Scanner cùng sở hữu một stream.
- Xác định rõ thành phần nào chịu trách nhiệm vòng đời của nguồn.

Sau khi đóng, các thao tác đọc tiếp theo sẽ ném `IllegalStateException`.

### 10.2. Kiểm tra lỗi I/O

Scanner có thể bắt và lưu `IOException` phát sinh từ nguồn đọc thay vì ném trực tiếp nó trong quá trình quét. `ioException()` trả về IOException cuối cùng mà Scanner ghi nhận, hoặc `null` nếu không có lỗi được ghi nhận.

Nếu cần phân biệt EOF bình thường với lỗi đọc file, hãy kiểm tra `ioException()` sau quá trình quét. Đừng chỉ dựa vào việc `hasNext()` trả `false` để kết luận file được đọc thành công.

## 11. Scanner có thread-safe không?

`Scanner` không thread-safe. Không chia sẻ một instance cho nhiều thread đọc đồng thời nếu không có đồng bộ bên ngoài.

Việc nhiều thread cùng gọi `hasNext()` và `nextInt()` có thể làm thứ tự tiêu thụ token không xác định theo logic ứng dụng. Ngay cả khi đồng bộ từng lời gọi riêng lẻ, cặp thao tác kiểm tra rồi đọc vẫn cần được bảo vệ như một vùng thao tác nếu phải giữ tính nhất quán.

Thiết kế đơn giản thường là:

- Một thread sở hữu Scanner.
- Thread đó đọc và xác thực input.
- Chuyển dữ liệu đã phân tích thành object hoặc message bất biến.
- Đưa object/message vào queue để worker khác xử lý.

Cách này tách việc đọc nguồn tuần tự khỏi xử lý song song, đồng thời tránh tranh chấp trên cùng Scanner.

## 12. Khi nào Scanner không phải lựa chọn phù hợp?

Scanner tiện lợi nhưng không phải parser nhanh nhất cho mọi loại dữ liệu.

| Tình huống | Hướng xử lý |
| --- | --- |
| Đọc lệnh hoặc input tương tác nhỏ | Scanner dễ dùng vì có `hasNext...` và chuyển đổi kiểu |
| Đọc file text nhỏ có token đơn giản | Scanner có thể đủ rõ ràng |
| Đọc file lớn với hàng triệu dòng | Benchmark; cân nhắc `BufferedReader` và parser theo dòng |
| Giao thức có delimiter và escaping phức tạp | Dùng parser theo grammar hoặc thư viện chuyên biệt |
| CSV có quote, escape và newline trong trường | Dùng CSV parser đầy đủ |
| Nhiều thread cần xử lý dữ liệu song song | Một thread đọc, parse thành message rồi phân phối qua queue |
| Cần kiểm soát encoding | Chỉ định charset rõ ràng khi tạo Scanner |

Scanner sử dụng regex để phân tách và nhận diện token. Điều này thuận tiện nhưng có thể tốn CPU và allocation hơn parser chuyên biệt. Hãy đo trên dữ liệu, charset, kích thước record và JDK mục tiêu trước khi tối ưu.

## 13. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `hasNext()` để kiểm tra token có phải số | `hasNext()` chỉ kiểm tra còn token | Dùng `hasNextInt()` hoặc phương thức phù hợp |
| Gọi `nextInt()` khi chưa kiểm tra input không tin cậy | Có thể nhận `InputMismatchException` | Kiểm tra trước hoặc bắt và xử lý exception |
| Bắt mismatch nhưng không tiêu thụ token sai | Lặp lại cùng lỗi vô hạn | Dùng `next()` để bỏ token hoặc dừng |
| Nghĩ `hasNext()` không block | Input tương tác có thể khiến caller chờ | Thiết kế timeout ở tầng nguồn hoặc giao thức |
| Trộn `nextInt()` với `nextLine()` mà không xử lý newline | Nhận chuỗi rỗng ngoài ý muốn | Tiêu thụ phần còn lại của dòng hoặc đọc theo dòng |
| Dựa vào default locale | Parse số khác nhau giữa môi trường | Gọi `useLocale()` rõ ràng |
| Dùng radix không đúng format đầu vào | Parse sai hoặc mismatch | Chỉ định radix và tài liệu hóa quy ước |
| Dùng `double` cho tiền tệ | Sai số dấu phẩy động nhị phân | Dùng `BigDecimal` |
| Dùng delimiter comma để đọc CSV đầy đủ | Sai khi trường có quote hoặc comma bên trong | Dùng CSV parser |
| Đóng Scanner bọc `System.in` quá sớm | Thành phần khác không đọc được standard input | Quản lý ownership của stream |
| Không kiểm tra `ioException()` khi đọc file quan trọng | Nhầm lỗi I/O với EOF | Kiểm tra lỗi sau khi quét |
| Chia sẻ Scanner giữa nhiều thread | Token bị tiêu thụ ngoài thứ tự mong đợi | Một thread sở hữu và phân phối dữ liệu đã parse |
| Dùng Scanner cho hot path lớn mà chưa đo | Regex và chuyển đổi có thể tạo overhead | Benchmark, cân nhắc parser chuyên biệt |

## 14. Checklist khi dùng Scanner

Trước khi đưa đoạn đọc dữ liệu vào ứng dụng, hãy xác định:

1. Nguồn là `System.in`, file, String hay một `Readable` khác?
2. Dữ liệu được phân tách theo token hay theo dòng?
3. Delimiter mặc định có đúng với format đầu vào không?
4. Có cần chỉ định charset khi đọc byte stream không?
5. Locale của số có được quy định rõ không?
6. Radix của số nguyên có phải 10 hay một cơ số khác?
7. Dữ liệu sai được bỏ qua, yêu cầu nhập lại hay làm dừng chương trình?
8. Có xử lý token còn lại sau `InputMismatchException` không?
9. Có trộn `next()`/`nextInt()` với `nextLine()` không?
10. Thành phần nào sở hữu và đóng Scanner?
11. Có cần kiểm tra `ioException()` sau khi đọc file không?
12. Có nhiều thread cùng truy cập một Scanner không?
13. Input có phải CSV hoặc grammar phức tạp cần parser riêng không?
14. Khối lượng dữ liệu có đủ lớn để cần benchmark hiệu năng không?

## 15. Bài tập tự kiểm tra

1. `next()` khác `nextLine()` ở điểm nào?
2. `hasNext()` có tiêu thụ token không?
3. `hasNext()` có thể block khi đọc từ `System.in` không?
4. Vì sao `hasNext()` không thay thế được `hasNextInt()`?
5. Khi `nextInt()` ném `InputMismatchException`, token sai có bị tiêu thụ không?
6. Làm thế nào để vòng lặp bỏ qua token không phải số mà vẫn tiến triển?
7. Radix là gì và Scanner hỗ trợ miền radix nào?
8. `useRadix(16)` ảnh hưởng `nextInt()` như thế nào?
9. Vì sao cần gọi `useLocale()` trước khi parse số?
10. Khi nào nên dùng `nextBigDecimal()` thay cho `nextDouble()`?
11. Vì sao `nextInt()` theo sau bởi `nextLine()` thường trả chuỗi rỗng?
12. `hasNextLine()` khác `hasNext()` như thế nào?
13. Vì sao không nên đóng Scanner bọc `System.in` trong một thành phần dùng chung?
14. `Scanner.ioException()` giúp phân biệt tình huống nào?
15. Vì sao Scanner không phải lựa chọn tốt cho mọi file lớn hoặc CSV phức tạp?
16. Cách tổ chức nào phù hợp khi nhiều worker cần xử lý dữ liệu được đọc tuần tự?

**Gợi ý đáp án:**

1. `next()` đọc một token theo delimiter; `nextLine()` đọc phần còn lại của dòng.
2. Không, nó chỉ kiểm tra.
3. Có, nếu nguồn chưa cung cấp đủ dữ liệu hoặc chưa kết thúc.
4. Vì `hasNext()` không kiểm tra khả năng chuyển token thành số.
5. Không, token gây mismatch vẫn còn.
6. Dùng `hasNextInt()`; nếu sai thì gọi `next()` để tiêu thụ token.
7. Radix là cơ số; Scanner hỗ trợ từ 2 đến 36.
8. `nextInt()` dùng radix hiện tại để diễn giải token.
9. Locale quyết định dấu phân nhóm và dấu thập phân khi parse.
10. Khi cần biểu diễn thập phân chính xác như tiền tệ hoặc dữ liệu tài chính.
11. `nextInt()` dừng sau token, còn newline vẫn thuộc phần còn lại của dòng.
12. `hasNextLine()` kiểm tra dòng; `hasNext()` kiểm tra token theo delimiter.
13. Vì `close()` có thể đóng luôn `System.in`.
14. Lỗi I/O bị Scanner ghi nhận trong quá trình đọc nguồn.
15. Vì Scanner dùng regex và CSV có quy tắc quote/escape phức tạp.
16. Một thread đọc và parse, sau đó gửi message đã parse qua queue cho worker.

## 16. Tài liệu tham khảo

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): token, delimiter, locale, radix, các phương thức `hasNext...` và `next...`.
- [Java SE API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html): lỗi khi token không chuyển đổi được.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): số thập phân chính xác cho nghiệp vụ cần quy tắc decimal.
- [Java SE API — BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): lựa chọn đọc văn bản theo dòng.
- [Java SE API — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): quy ước locale khi định dạng và phân tích dữ liệu.

**Ghi nhớ:** `hasNext()` kiểm tra còn token, `next()` tiêu thụ token, còn `hasNextInt()` kiểm tra khả năng chuyển token kế tiếp thành số mà không tiêu thụ. Khi parse input không tin cậy, phải xử lý token sai để vòng lặp tiến triển; đặt locale và radix theo format dữ liệu; hiểu rõ khác biệt giữa token và dòng; quản lý ownership của nguồn input và kiểm tra `ioException()` khi việc đọc file cần độ tin cậy. Scanner vẫn là API hiện hành, nhưng hãy chọn parser phù hợp với kích thước và grammar của dữ liệu.
