# Phân biệt nextLine với đọc token

## 1. Scanner có hai cách nhìn dữ liệu nhập

`java.util.Scanner` đọc dữ liệu từ một nguồn như console, file, chuỗi hoặc một `Readable`. Nó có thể chia input thành **token** theo delimiter hoặc đọc **phần còn lại của một dòng**. Hai cách đọc này có quy tắc tiến vị trí khác nhau:

- `next()` lấy token kế tiếp sau khi bỏ qua delimiter.
- `nextInt()`, `nextDouble()` và các phương thức kiểu tương ứng lấy token kế tiếp rồi chuyển thành kiểu dữ liệu.
- `nextLine()` trả về phần còn lại của dòng hiện tại, không bao gồm ký tự kết thúc dòng, rồi chuyển sang dòng kế tiếp.

Nhầm lẫn phổ biến nhất là gọi `nextInt()` rồi gọi `nextLine()` để đọc tên. Nếu sau số nguyên là ký tự xuống dòng, lần gọi `nextLine()` đầu tiên chỉ lấy phần còn lại của dòng chứa số nguyên, thường là chuỗi rỗng. Tên ở dòng sau vẫn chưa được đọc.

Để dùng Scanner đúng, cần xác định input là luồng token phân cách bằng whitespace/delimiter hay là các bản ghi theo dòng. Không nên trộn hai cách đọc tùy tiện.

## 2. Token và line khác nhau như thế nào?

| API | Đơn vị đọc | Cách xử lý delimiter |
| --- | --- | --- |
| `next()` | Một token | Bỏ qua delimiter ở đầu, đọc đến delimiter tiếp theo |
| `nextInt()` / `nextDouble()` | Một token được phân tích thành số | Dùng delimiter để xác định token; chuyển token theo locale/radix |
| `hasNext()` / `hasNextInt()` | Kiểm tra token tiếp theo | Không tiêu thụ token nếu kiểm tra thành công |
| `nextLine()` | Phần còn lại của dòng hiện tại | Không dùng delimiter token; đọc đến line separator |
| `hasNextLine()` | Kiểm tra còn dòng để đọc | Không tiêu thụ nội dung dòng |

Ví dụ input:

```text
42
Nguyen Van An
java concurrency
```

Nếu đọc theo token:

```java
String input = "42\nNguyen Van An\njava concurrency";
Scanner scanner = new Scanner(input);
int age = scanner.nextInt();
String firstName = scanner.next();
String middleName = scanner.next();
String lastName = scanner.next();
String topicFirst = scanner.next();
String topicSecond = scanner.next();
scanner.close();
```

Nếu đọc theo dòng:

```java
String input = "42\nNguyen Van An\njava concurrency";
Scanner scanner = new Scanner(input);
String ageText = scanner.nextLine();
String fullName = scanner.nextLine();
String topic = scanner.nextLine();
scanner.close();
```

Kết quả hai cách đọc khác nhau. Token phù hợp khi whitespace chỉ đóng vai trò phân cách; line phù hợp khi nội dung của một dòng cần được giữ nguyên, kể cả khoảng trắng bên trong.

## 3. Vì sao nextInt() rồi nextLine() thường gây lỗi?

Giả sử người dùng nhập:

```text
21
Nguyen Van An
```

Code dễ mắc lỗi:

```java
import java.util.Scanner;

public class MixedInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in);

        System.out.print("Tuoi: ");
        int age = scanner.nextInt();

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.println(age + " - " + fullName);
    }
}
```

Sau khi `nextInt()` đọc token `21`, vị trí đọc dừng ngay sau token số. Ký tự xuống dòng vẫn thuộc phần còn lại của dòng hiện tại. `nextLine()` tiếp theo lấy phần còn lại đó; nếu người dùng chỉ nhấn Enter sau số, kết quả là chuỗi rỗng. Vì vậy chương trình có vẻ như bỏ qua câu hỏi họ tên.

Sơ đồ vị trí đọc:

```text
Input:  2 1 \n N g u y e n   V a n   A n \n
        |---|
          ^
          nextInt() đã đọc token 21

nextLine() tiếp theo đọc phần còn lại trước \n: chuỗi rỗng
nextLine() lần nữa mới đọc "Nguyen Van An"
```

Đây không phải lỗi của Scanner. Hai phương thức đang tuân theo hai quy tắc đọc khác nhau.

## 4. Cách khắc phục khi phải trộn token và line

Nếu thật sự cần đọc một token số rồi đọc một dòng đầy đủ, hãy chủ động tiêu thụ phần còn lại của dòng chứa token trước khi đọc dòng tiếp theo:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public class MixedInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);

        System.out.print("Tuoi: ");
        int age = scanner.nextInt();
        scanner.nextLine(); // Bỏ phần còn lại của dòng chứa tuổi.

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.printf("Tuoi=%d, ho ten=%s%n", age, fullName);
    }
}
```

Lưu ý:

- Lời gọi `nextLine()` bổ sung sẽ bỏ phần còn lại của dòng số, bao gồm khoảng trắng và line separator.
- Nếu người dùng nhập thêm dữ liệu sau số trên cùng dòng, ví dụ `21 ghi chú`, phần ` ghi chú` cũng bị bỏ. Chỉ dùng cách này khi giao thức input quy định phần còn lại của dòng không có ý nghĩa.
- Nếu phần còn lại của dòng có dữ liệu cần giữ, hãy đọc nó và phân tích theo quy tắc riêng thay vì bỏ đi.

Không nên thêm một `nextLine()` vô điều kiện ở mọi nơi. Hãy thêm nó vì bạn đang chuyển từ cách đọc token sang cách đọc dòng và biết rõ phần còn lại của dòng hiện tại không còn cần thiết.

## 5. Cách đơn giản hơn: đọc toàn bộ theo dòng

Với form console hoặc dữ liệu nhập mà mỗi câu trả lời chiếm một dòng, thường dễ hiểu hơn nếu dùng `nextLine()` cho tất cả rồi phân tích chuỗi sau:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public class LineOrientedInput {
    public static void main(String[] args) {
        Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);

        System.out.print("Tuoi: ");
        String ageText = scanner.nextLine().strip();
        int age = Integer.parseInt(ageText);

        System.out.print("Ho ten: ");
        String fullName = scanner.nextLine();

        System.out.printf("Tuoi=%d, ho ten=%s%n", age, fullName);
    }
}
```

Ưu điểm:

- Mỗi lần đọc tương ứng đúng một câu trả lời.
- Không có tình huống token số để lại newline cho lần đọc sau.
- Có thể kiểm tra toàn bộ dòng, báo lỗi rõ và yêu cầu nhập lại.
- Dễ xử lý khoảng trắng bên trong tên, địa chỉ hoặc nội dung tự do.

`String.strip()` có từ Java 11 và loại bỏ khoảng trắng Unicode ở hai đầu chuỗi. Đây là lựa chọn phù hợp cho code chạy trên Java hiện đại khi muốn chuẩn hóa khoảng trắng ở hai đầu input.

Ví dụ xử lý số không hợp lệ:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);
int age;
while (true) {
    System.out.print("Tuoi: ");
    String line = scanner.nextLine().strip();
    try {
        age = Integer.parseInt(line);
        if (age < 0) {
            System.out.println("Tuoi khong duoc am.");
            continue;
        }
        break;
    } catch (NumberFormatException e) {
        System.out.println("Hay nhap mot so nguyen hop le.");
    }
}
```

Ở đây mỗi lần thử tiêu thụ trọn một dòng. Input sai không còn nằm lại trong Scanner để gây vòng lặp lỗi vô hạn.

## 6. Đọc token khi whitespace chỉ là dấu phân cách

Nếu dữ liệu được định nghĩa là chuỗi token phân cách bằng whitespace, dùng `next()` và các phương thức kiểu:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("100 250 375");
int total = 0;

while (scanner.hasNextInt()) {
    total += scanner.nextInt();
}

System.out.println(total);
scanner.close();
```

Scanner dùng delimiter mặc định là whitespace. Các khoảng trắng, tab và line separator đều có thể phân cách token. Với input:

```text
100
250    375
```

ba lời gọi `nextInt()` vẫn lấy được ba số, không cần quan tâm chúng nằm trên một hay nhiều dòng.

Không dùng `nextLine()` để đọc token tiếp theo nếu bạn không cần ranh giới dòng. Ngược lại, không dùng `next()` để đọc tên đầy đủ vì nó dừng ở khoảng trắng đầu tiên.

## 7. Delimiter tùy chỉnh không làm nextLine đổi nghĩa

Có thể đổi delimiter bằng `useDelimiter(Pattern)` hoặc `useDelimiter(String)`:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("red,green,blue");
scanner.useDelimiter(",");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
```

Delimiter mới tác động đến các thao tác token như `next()` và `hasNext()`. `nextLine()` vẫn đọc phần còn lại đến cuối dòng, không chia dòng theo delimiter tùy chỉnh.

Ví dụ:

```java
Scanner scanner = new Scanner("red,green,blue\nnext,line");
scanner.useDelimiter(",");

String first = scanner.next(); // red
String restOfLine = scanner.nextLine(); // ,green,blue
String nextLine = scanner.nextLine(); // next,line
```

Sau khi `next()` lấy `red`, vị trí đọc nằm trước dấu phẩy. `nextLine()` trả về phần còn lại của dòng, bao gồm các dấu phẩy còn lại. Đây là điểm quan trọng khi kết hợp delimiter tùy chỉnh với đọc dòng.

Nếu dữ liệu là CSV thực tế có dấu phẩy bên trong trường được quote, không nên coi `useDelimiter(",")` là CSV parser hoàn chỉnh. CSV có quy tắc quote, escape và newline riêng; hãy dùng thư viện CSV phù hợp.

## 8. Empty line và dòng cuối không có newline

`nextLine()` có thể trả về chuỗi rỗng nếu dòng hiện tại rỗng:

```text
Alice

Bob
```

Lần đọc dòng thứ hai trả về `""`, không phải bỏ qua dòng. Nếu ứng dụng cần cho phép người dùng gửi câu trả lời rỗng, phải phân biệt chuỗi rỗng với hết input.

`hasNextLine()` giúp kiểm tra còn dòng để đọc:

```java
while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    process(line);
}
```

Dòng cuối không nhất thiết phải kết thúc bằng newline mới đọc được. Nếu còn ký tự ở cuối nguồn, `nextLine()` có thể trả phần còn lại đó. Khi đã hết input và không còn dòng nào, `nextLine()` ném `NoSuchElementException`.

Không dùng `line.isEmpty()` để kết luận input đã kết thúc. Chuỗi rỗng có thể là một dòng hợp lệ.

## 9. hasNext và next có thể chặn

Các phương thức `hasNext()`, `next()`, `hasNextInt()`, `nextInt()`, `hasNextLine()` và `nextLine()` có thể phải chờ nguồn cung cấp thêm dữ liệu. Với console, người dùng có thể cần nhập thêm rồi nhấn Enter; với socket hoặc pipe, nguồn có thể chưa gửi đủ dữ liệu.

Vì vậy:

- Không gọi `hasNext()` trong vòng lặp busy-wait để mong dữ liệu đến ngay.
- Không giả định `hasNextLine()` luôn trả về tức thì.
- Với socket/network, cấu hình timeout ở tầng nguồn hoặc giao thức đọc; Scanner không tự tạo timeout tổng quát cho mọi Readable.
- Nếu cần hủy thao tác đọc, thiết kế cơ chế đóng nguồn hoặc interruption phù hợp với loại nguồn; không phải mọi Readable đều phản hồi interruption giống nhau.

`hasNextX()` là phép kiểm tra trước lần đọc tương ứng, không phải cam kết dữ liệu sẽ còn nguyên nếu nhiều thread cùng dùng một Scanner.

## 10. Xử lý token không đúng kiểu

`nextInt()` ném `InputMismatchException` nếu token tiếp theo không biểu diễn được số nguyên theo radix/locale hiện tại. Khi lỗi này xảy ra, token gây lỗi không bị tiêu thụ. Nếu bắt exception rồi gọi lại `nextInt()` ngay, chương trình sẽ gặp lại đúng token đó và có thể lặp vô hạn.

Có thể dùng `hasNextInt()` để kiểm tra trước, rồi tiêu thụ token sai bằng `next()`:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("12 abc 34");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("number=" + value);
    } else {
        String invalidToken = scanner.next();
        System.out.println("invalid token=" + invalidToken);
    }
}
```

Trong ví dụ này, token `abc` được lấy ra để vòng lặp tiến triển; token `34` tiếp theo vẫn được xử lý.

Nếu muốn bỏ toàn bộ dòng chứa dữ liệu sai, dùng `nextLine()` sau khi xác định lỗi và chấp nhận loại bỏ phần còn lại của dòng. Chọn chiến lược theo định dạng input: bỏ token hay bỏ bản ghi.

## 11. Locale và radix ảnh hưởng đến đọc số

Scanner dùng locale để phân tích các biểu diễn số có dấu phân nhóm hoặc dấu thập phân. Locale mặc định phụ thuộc môi trường chạy; dữ liệu máy đọc nên đặt locale tường minh.

Ví dụ đọc số theo locale US:

```java
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1,234.50");
scanner.useLocale(Locale.US);

double amount = scanner.nextDouble();
System.out.println(amount);
```

Nếu input là dữ liệu trao đổi nội bộ, thống nhất format và locale giữa producer/consumer. Không để cùng một file được diễn giải khác nhau chỉ vì máy chạy có locale khác.

Radix điều khiển cơ số khi đọc số nguyên:

```java
import java.util.Scanner;

Scanner scanner = new Scanner("ff 100");
scanner.useRadix(16);

int first = scanner.nextInt(); // 255
int second = scanner.nextInt(); // 256
```

Có thể truyền radix trực tiếp cho các overload hỗ trợ radix. Khi đọc số, hãy thống nhất radix của dữ liệu và cách validate; chuỗi chữ số hợp lệ ở cơ số 16 chưa chắc hợp lệ ở cơ số 10.

## 12. Đọc file với charset rõ ràng

Khi đọc file văn bản, chỉ định charset thay vì phụ thuộc charset mặc định. Có thể mở BufferedReader bằng Files.newBufferedReader rồi truyền nó vào Scanner:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;

public static void readLines(Path path) throws IOException {
    try (Scanner scanner = new Scanner(
            Files.newBufferedReader(path, StandardCharsets.UTF_8))) {

        while (scanner.hasNextLine()) {
            String line = scanner.nextLine();
            process(line);
        }

        IOException inputFailure = scanner.ioException();
        if (inputFailure != null) {
            throw inputFailure;
        }
    }
}
```

`Scanner` lưu IOException phát sinh từ nguồn Readable và cung cấp qua `ioException()`. Khi cần phân biệt EOF bình thường với lỗi I/O, kiểm tra giá trị này sau vòng đọc. Nếu chỉ dựa vào `hasNextLine()` trả false, có thể bỏ sót việc nguồn đã kết thúc do lỗi.

Trong ví dụ, Scanner là owner của BufferedReader được truyền vào. Đóng Scanner sẽ đóng reader và giải phóng file handle; caller không cần tạo thêm một scope đóng reader riêng.

## 13. Quyền sở hữu Scanner và System.in

`Scanner` triển khai `Closeable`. Gọi `close()` sẽ đóng Scanner và đóng nguồn bên dưới nếu nguồn đó cũng triển khai `Closeable`.

Điều này đặc biệt quan trọng với `System.in`:

- Ở một chương trình CLI độc lập, lớp `main` có thể sở hữu Scanner và đóng nó khi ứng dụng kết thúc.
- Trong helper method hoặc thư viện, nếu Scanner được truyền từ bên ngoài, helper không nên đóng Scanner vì caller sở hữu vòng đời.
- Không đóng `System.in` trong một helper nếu các phần khác của ứng dụng còn cần đọc console.
- Không tạo nhiều Scanner độc lập trên cùng `System.in`; các Scanner có thể buffer trước dữ liệu của nhau và khiến việc đọc bị mất đồng bộ.

Ví dụ helper không đóng Scanner do caller sở hữu:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

static String askName(Scanner scanner) {
    System.out.print("Ho ten: ");
    return scanner.nextLine();
}

public static void main(String[] args) {
    try (Scanner scanner =
            new Scanner(System.in, StandardCharsets.UTF_8)) {
        String name = askName(scanner);
        System.out.println("Xin chao " + name);
    }
}
```

Trong ví dụ, `main` là owner và đóng Scanner ở cuối chương trình. Helper chỉ sử dụng tài nguyên được truyền vào.

## 14. Scanner có thread-safe không?

Scanner không được bảo đảm thread-safe. Không để nhiều thread cùng gọi `next()`, `nextLine()` hoặc các phương thức khác trên cùng một instance nếu không có đồng bộ bên ngoài.

Nếu cần chia sẻ nguồn nhập cho nhiều consumer:

- Dùng một thread chuyên đọc và phân phối bản ghi qua `BlockingQueue`.
- Hoặc đồng bộ toàn bộ thao tác đọc và xử lý trạng thái vị trí nếu giao thức thật sự yêu cầu một Scanner chung.
- Thông thường, tạo Scanner riêng trên nguồn riêng cho từng tác vụ sẽ dễ reasoning hơn.

Đồng bộ từng lời gọi riêng lẻ có thể vẫn sai ở mức nghiệp vụ. Ví dụ `hasNextInt()` và `nextInt()` phải được xem như một cặp kiểm tra/tiêu thụ; nếu thread khác đọc xen giữa, token có thể thay đổi.

## 15. Khi nào nên chọn Scanner, BufferedReader hoặc parser khác?

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Đọc console đơn giản, cần parse token và primitive | `Scanner` |
| Đọc từng dòng văn bản, cần throughput tốt | `BufferedReader` |
| Đọc file lớn, xử lý theo dòng và tự parse | `BufferedReader` hoặc API streaming phù hợp |
| Parse dữ liệu có grammar phức tạp như CSV/JSON/XML | Parser/thư viện chuyên dụng |
| Đọc token theo delimiter regex tùy chỉnh | `Scanner` |

Scanner tiện nhưng có chi phí xử lý regex và chuyển đổi kiểu. Với file lớn hoặc đường đọc hiệu năng cao, `BufferedReader` thường phù hợp hơn; parse số bằng `Integer.parseInt`, `Long.parseLong` hoặc parser tương ứng sau khi đã lấy dòng/token.

Không dùng Scanner như parser đầy đủ cho CSV chỉ bằng cách đặt delimiter dấu phẩy. Dữ liệu có quote, escape, newline trong field và encoding cần parser hiểu đúng định dạng.

## 16. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Gọi `nextInt()` rồi `nextLine()` và mong nhận dòng kế tiếp | `nextLine()` lấy phần còn lại của dòng hiện tại, thường là rỗng | Tiêu thụ phần còn lại có chủ đích hoặc đọc toàn bộ theo dòng |
| Dùng `next()` để đọc họ tên | Token dừng ở whitespace | Dùng `nextLine()` |
| Dùng `nextLine()` khi input là danh sách token | Đọc cả phần còn lại của dòng thay vì token kế tiếp | Dùng `next()`/`nextInt()` |
| Bỏ qua dòng rỗng | Có thể là dữ liệu hợp lệ | Phân biệt chuỗi rỗng với EOF |
| Bắt `InputMismatchException` rồi đọc lại ngay | Token lỗi chưa bị tiêu thụ | Dùng `next()` hoặc bỏ dòng lỗi |
| Cho rằng delimiter tùy chỉnh áp dụng cho `nextLine()` | `nextLine()` vẫn đọc theo line separator | Tách rõ logic token và line |
| Dùng default locale cho dữ liệu trao đổi | Cách parse số có thể phụ thuộc máy | Đặt `useLocale()` rõ ràng |
| Đóng Scanner nhận từ caller | Có thể đóng luôn nguồn dùng chung | Chỉ owner đóng tài nguyên |
| Nhiều Scanner cùng đọc `System.in` | Các bộ đệm có thể đọc trước dữ liệu của nhau | Dùng một Scanner được chia sẻ theo ownership rõ |
| Gọi Scanner đồng thời từ nhiều thread | Vị trí đọc và trạng thái không thread-safe | Một reader thread hoặc đồng bộ giao thức |
| Bỏ qua `ioException()` | Có thể nhầm lỗi I/O thành hết input | Kiểm tra sau vòng đọc khi lỗi nguồn cần được xử lý |
| Dùng Scanner cho file cực lớn hoặc CSV phức tạp | Regex/tokenization có chi phí và không thay parser định dạng | Dùng BufferedReader hoặc parser chuyên dụng |

## 17. Bài tập tự kiểm tra

### Bài 1: nextInt rồi nextLine

Người dùng nhập `18`, nhấn Enter, rồi nhập `Tran Thi B`. Vì sao `nextLine()` ngay sau `nextInt()` có thể trả chuỗi rỗng?

**Đáp án:** `nextInt()` chỉ tiêu thụ token `18`; line separator vẫn còn. `nextLine()` đầu tiên lấy phần còn lại của dòng đó, thường là chuỗi rỗng. Gọi thêm `nextLine()` mới đọc tên, hoặc đọc tuổi bằng cách lấy nguyên dòng rồi parse.

### Bài 2: Đọc họ tên

Input là `Nguyen Van An`. Dùng `next()` có lấy được cả tên không?

**Đáp án:** Không. `next()` chỉ trả token đầu tiên `Nguyen`. Dùng `nextLine()` để lấy cả dòng.

### Bài 3: Token sai kiểu

`nextInt()` gặp token `abc` và ném `InputMismatchException`. Scanner có tự bỏ qua token đó không?

**Đáp án:** Không. Token không khớp vẫn còn ở vị trí đọc. Phải tiêu thụ bằng `next()` hoặc bỏ phần còn lại của dòng trước khi thử lại.

### Bài 4: Delimiter dấu phẩy

Sau khi gọi `useDelimiter(",")`, `nextLine()` có dừng tại dấu phẩy không?

**Đáp án:** Không. Delimiter áp dụng cho thao tác token. `nextLine()` vẫn đọc đến line separator.

### Bài 5: Dòng rỗng

`nextLine()` trả về `""`. Có thể kết luận nguồn đã hết input không?

**Đáp án:** Không. Đó có thể là một dòng rỗng. Dùng `hasNextLine()` hoặc xử lý `NoSuchElementException` để phân biệt hết input.

### Bài 6: Locale

Một file dữ liệu dùng dấu chấm làm dấu thập phân. Vì sao nên gọi `useLocale(Locale.ROOT)` hoặc locale được giao thức quy định?

**Đáp án:** Để cách phân tích số ổn định, không phụ thuộc locale mặc định của máy chạy.

### Bài 7: Ownership

Một helper nhận Scanner đang đọc `System.in`. Helper có nên gọi `close()` khi kết thúc không?

**Đáp án:** Không nếu Scanner do caller sở hữu. Đóng Scanner sẽ đóng nguồn bên dưới nếu nguồn là Closeable, có thể làm phần khác của ứng dụng mất quyền đọc console.

### Bài 8: File lớn

Ứng dụng cần đọc hàng chục GB văn bản theo từng dòng, chỉ parse một số trường đơn giản. Scanner hay BufferedReader phù hợp hơn?

**Đáp án:** Thường chọn BufferedReader để đọc dòng với overhead thấp hơn rồi parse trường cần thiết. Scanner tiện cho token/regex nhưng không phải lựa chọn mặc định cho xử lý file lớn.

## 18. Tài liệu đối chiếu

- [Java SE 25 API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): token, line, delimiter, locale, radix, exception và ioException().
- [Java SE 25 API — Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html): abstraction nguồn ký tự cho Scanner.
- [Java SE 25 API — BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): đọc văn bản theo dòng với buffering.
- [Java SE 25 API — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): mở file văn bản với charset chỉ định.
- [Java SE 25 API — InputMismatchException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/InputMismatchException.html): lỗi token không khớp kiểu yêu cầu.

**Ghi nhớ:** next() và nextInt() đọc token theo delimiter; nextLine() đọc phần còn lại của dòng theo line separator. Sau khi đọc token, nếu cần chuyển sang dòng kế tiếp, hãy xử lý phần còn lại của dòng hiện tại một cách có chủ đích. Với input dạng form, đọc toàn dòng rồi parse thường dễ kiểm soát hơn.
