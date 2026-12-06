# InputMismatchException và xử lý token không hợp lệ

Scanner đọc dữ liệu từ một nguồn như bàn phím, file hoặc chuỗi, tách đầu vào thành token rồi chuyển token sang kiểu dữ liệu được yêu cầu. Khi gọi nextInt(), nextDouble() hoặc một phương thức next...() có kiểu mà token kế tiếp không phù hợp, scanner có thể ném InputMismatchException.

Điểm quan trọng khi phục hồi là **token gây lỗi vẫn còn nằm trong Scanner**. Nếu chỉ bắt exception rồi gọi lại nextInt(), chương trình sẽ gặp lại cùng token sai và lặp lỗi. Cần chủ động tiêu thụ token không hợp lệ bằng next() hoặc bỏ phần còn lại của dòng bằng nextLine(), tùy quy tắc nhập liệu.

Bài thuộc chương **Scanner** của module JAVA_VERSION_JAVA5. Nội dung tập trung vào cách kiểm tra token, xử lý sai kiểu và sai phạm vi, phân biệt lỗi token với hết input, kiểm soát locale/radix và tránh các lỗi phổ biến khi trộn nextInt() với nextLine(). Đây là các API chuẩn vẫn áp dụng trong Java hiện đại.

## 1. Scanner đọc token theo delimiter

Mặc định, Scanner dùng whitespace làm delimiter. Các phương thức next(), nextInt(), nextDouble() và các phương thức cùng nhóm làm việc trên token kế tiếp.

Ví dụ:

```java
Scanner scanner = new Scanner("12 34 hello");

int first = scanner.nextInt();  // 12
int second = scanner.nextInt(); // 34
String third = scanner.next();  // "hello"
```

Đầu vào được xử lý thành ba token. Nếu token kế tiếp không biểu diễn được kiểu mà phương thức yêu cầu, phương thức chuyển đổi có kiểu sẽ không tự bỏ qua token đó để tìm token hợp lệ ở phía sau.

## 2. InputMismatchException là gì?

InputMismatchException là unchecked exception được ném bởi phương thức đọc có kiểu khi token kế tiếp không khớp với mẫu hoặc không thể chuyển thành kiểu được yêu cầu.

Ví dụ:

```java
Scanner scanner = new Scanner("abc 25");
int age = scanner.nextInt(); // InputMismatchException
```

Token đầu tiên là abc, không phải biểu diễn số nguyên hợp lệ. Lệnh nextInt() ném InputMismatchException.

Một trường hợp khác là token có dạng số nguyên nhưng nằm ngoài phạm vi của int:

```java
Scanner scanner = new Scanner("999999999999999999999");
int value = scanner.nextInt(); // InputMismatchException
```

nextInt() yêu cầu giá trị biểu diễn được bằng kiểu int. Token quá lớn cũng không thể chuyển đổi thành công.

## 3. Token không bị tiêu thụ khi conversion thất bại

Khi nextInt() ném InputMismatchException vì token không hợp lệ, token đó vẫn là token kế tiếp của scanner. Đây là nguyên nhân khiến vòng lặp bắt lỗi sai có thể lặp vô hạn:

```java
Scanner scanner = new Scanner("abc 25");

while (true) {
    try {
        int value = scanner.nextInt();
        System.out.println(value);
    } catch (InputMismatchException e) {
        System.out.println("Input không phải số nguyên");
        // Sai: không tiêu thụ token "abc".
    }
}
```

Mỗi lần lặp, nextInt() lại gặp abc và ném cùng exception. Chương trình không tiến tới token 25.

Quy tắc phục hồi: sau khi xác định token không hợp lệ, hãy tiêu thụ ít nhất token đó hoặc bỏ phần còn lại của dòng trước khi thử lại.

## 4. Cách đơn giản: tiêu thụ token sai bằng next()

Nếu đầu vào là một chuỗi token độc lập, dùng next() trong nhánh lỗi để bỏ token hiện tại:

```java
Scanner scanner = new Scanner("abc 25");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("Số hợp lệ: " + value);
    } else {
        String invalidToken = scanner.next();
        System.out.println("Bỏ token không hợp lệ: " + invalidToken);
    }
}
```

hasNextInt() kiểm tra token kế tiếp có thể đọc thành int hay không mà không tiêu thụ token. Nếu trả false nhưng hasNext() vẫn trả true, có token tồn tại nhưng không hợp lệ theo kiểu số nguyên đang yêu cầu; next() tiêu thụ token đó để vòng lặp tiến lên.

Mẫu này phù hợp khi mỗi token được xử lý độc lập. Nếu toàn bộ dòng là một bản ghi và chỉ một trường sai cũng làm bản ghi mất hiệu lực, nên bỏ phần còn lại của dòng thay vì tiếp tục đọc các token sau trong cùng dòng.

## 5. Dùng hasNextInt() trước nextInt()

Khi không muốn dùng exception cho đầu vào sai thông thường, hãy kiểm tra trước:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Nhập tuổi: ");
if (scanner.hasNextInt()) {
    int age = scanner.nextInt();
    System.out.println("Tuổi: " + age);
} else if (scanner.hasNext()) {
    String invalid = scanner.next();
    System.out.println("Token không hợp lệ: " + invalid);
} else {
    System.out.println("Đã hết input");
}
```

hasNextInt() trả false khi không có token hoặc token kế tiếp không thể đọc thành int theo radix hiện tại. Vì vậy, kết hợp hasNext() để phân biệt token sai với nguồn input đã kết thúc.

Trên nguồn tương tác như System.in, các phương thức hasNext...() có thể chờ dữ liệu tiếp theo; chúng không phải phép kiểm tra non-blocking. Nếu chương trình cần deadline hoặc hủy thao tác chờ, phải thiết kế lớp đọc input phù hợp với yêu cầu đó.

Các cặp phương thức tương ứng cũng có sẵn cho kiểu khác, ví dụ hasNextLong()/nextLong(), hasNextDouble()/nextDouble() và hasNextBigDecimal()/nextBigDecimal().

## 6. hasNextInt() không thay thế việc xử lý EOF

Khi đọc file hoặc input có thể đóng, cần phân biệt:

- hasNext() là false: không còn token.
- hasNextInt() là false nhưng hasNext() là true: có token nhưng không đọc được thành int.
- nextInt() khi không còn token: ném NoSuchElementException.
- nextInt() khi token hiện tại sai kiểu hoặc ngoài phạm vi: ném InputMismatchException.

InputMismatchException là lớp con của NoSuchElementException. Nếu dùng exception handling, catch lớp con trước lớp cha:

```java
try {
    int value = scanner.nextInt();
} catch (InputMismatchException e) {
    // Có token nhưng token không chuyển được thành int.
} catch (NoSuchElementException e) {
    // Không còn phần tử/token để đọc.
}
```

Trong vòng lặp đọc thông thường, kiểm tra hasNext() trước thường đơn giản và dễ hiểu hơn việc dùng exception để điều khiển EOF.

## 7. Chọn cách phục hồi theo đơn vị dữ liệu

Hai cách tiêu thụ đầu vào có ý nghĩa khác nhau:

| Phương thức | Phần input bị tiêu thụ | Khi phù hợp |
| --- | --- | --- |
| next() | Một token theo delimiter hiện tại | Các token độc lập, token sai có thể bỏ riêng |
| nextLine() | Phần còn lại của dòng hiện tại | Một dòng là một bản ghi; sai một trường thì bỏ cả dòng |

Ví dụ bỏ cả dòng nếu trường tuổi không hợp lệ:

```java
Scanner scanner = new Scanner(System.in);

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    try (Scanner fields = new Scanner(line)) {
        if (!fields.hasNextInt()) {
            System.out.println("Bỏ dòng vì tuổi không hợp lệ");
            continue;
        }

        int age = fields.nextInt();
        if (fields.hasNext()) {
            System.out.println("Dòng có dữ liệu thừa");
            continue;
        }

        System.out.println("Tuổi: " + age);
    }
}
```

Scanner con chỉ xử lý một dòng nên việc parse bản ghi không làm ảnh hưởng vị trí đọc của scanner ngoài. Cách này hữu ích khi mỗi dòng có schema riêng.

## 8. Bẫy thường gặp khi trộn nextInt() và nextLine()

nextInt() chỉ tiêu thụ token số nguyên; delimiter theo sau token, thường là ký tự xuống dòng, vẫn còn trong input. nextLine() đọc phần còn lại của dòng hiện tại, vì vậy có thể trả về chuỗi rỗng ngay lập tức:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Nhập tuổi: ");
int age = scanner.nextInt();

System.out.print("Nhập họ tên: ");
String name = scanner.nextLine(); // Thường nhận phần còn lại rỗng.
```

Cách sửa nếu vẫn dùng mô hình token:

```java
int age = scanner.nextInt();
scanner.nextLine(); // Tiêu thụ phần còn lại của dòng tuổi.

String name = scanner.nextLine();
```

Một lựa chọn thường dễ kiểm soát hơn là đọc toàn bộ từng dòng bằng nextLine() rồi parse từng trường từ chuỗi. Khi đó ranh giới bản ghi rõ ràng và không bị lẫn giữa token delimiter với line delimiter.

## 9. Đọc dòng rồi parse bằng Integer.parseInt()

Với biểu mẫu nhập liệu theo dòng, có thể dùng nextLine() kết hợp Integer.parseInt():

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Nhập số lượng: ");
if (!scanner.hasNextLine()) {
    return;
}

String raw = scanner.nextLine().trim();
try {
    int quantity = Integer.parseInt(raw);
    if (quantity < 0) {
        System.out.println("Số lượng không được âm");
    } else {
        System.out.println("Số lượng: " + quantity);
    }
} catch (NumberFormatException e) {
    System.out.println("Vui lòng nhập số nguyên hợp lệ");
}
```

Integer.parseInt() ném NumberFormatException nếu chuỗi rỗng, sai cú pháp hoặc vượt phạm vi int. Cách này tách rõ hai giai đoạn: đọc trọn bản ghi và chuyển đổi/validate nội dung.

Đừng bắt InputMismatchException quanh Integer.parseInt(); hai API có exception khác nhau. InputMismatchException thuộc Scanner, còn parse chuỗi trực tiếp dùng NumberFormatException.

## 10. Locale và cách đọc số thập phân

Scanner dùng locale để nhận diện các biểu diễn số theo quy ước vùng. Dấu thập phân và grouping separator có thể khác nhau:

```java
Scanner scanner = new Scanner("12.5");
scanner.useLocale(Locale.US);
double value = scanner.nextDouble();
```

Nếu input do người dùng nhập theo locale cụ thể, hãy đặt locale phù hợp:

```java
Scanner scanner = new Scanner("12,5");
scanner.useLocale(Locale.GERMANY);
double value = scanner.nextDouble();
```

Không dựa vào locale mặc định của máy nếu input thuộc một hợp đồng cố định. Với dữ liệu trao đổi giữa hệ thống, xác định format rõ ràng và dùng locale ổn định thay vì phụ thuộc cấu hình máy chạy.

Locale không biến mọi chuỗi số thành hợp lệ. Token vẫn phải khớp quy tắc số của locale đã chọn và nằm trong phạm vi kiểu đích.

## 11. Radix khi đọc số nguyên

Scanner mặc định đọc số nguyên ở radix 10. Có thể đổi radix cho scanner hoặc chỉ định radix ở từng lần kiểm tra/đọc:

```java
Scanner scanner = new Scanner("ff 100");
scanner.useRadix(16);

int hex = scanner.nextInt(); // 255
int decimalLookingToken = scanner.nextInt(); // 256 theo radix 16
```

Hoặc chỉ định rõ:

```java
Scanner scanner = new Scanner("ff");
if (scanner.hasNextInt(16)) {
    int value = scanner.nextInt(16);
}
```

hasNextInt(radix) và nextInt(radix) phải dùng cùng radix nếu muốn kiểm tra trước rồi đọc. Token hợp lệ ở radix 10 có thể không hợp lệ ở radix 2, 8 hoặc 16.

## 12. Kiểm tra giới hạn nghiệp vụ sau khi parse

hasNextInt() chỉ kiểm tra token có thể biểu diễn thành int, không kiểm tra quy tắc nghiệp vụ. Ví dụ tuổi có thể parse thành số nguyên nhưng vẫn không nằm trong miền chấp nhận:

```java
if (scanner.hasNextInt()) {
    int age = scanner.nextInt();
    if (age < 0 || age > 130) {
        System.out.println("Tuổi nằm ngoài phạm vi cho phép");
    }
} else if (scanner.hasNext()) {
    scanner.next(); // Tiêu thụ token sai kiểu.
}
```

Tách validation thành hai lớp:

1. **Validation cú pháp/kiểu:** token có chuyển được thành int, long, decimal hay không.
2. **Validation nghiệp vụ:** giá trị có nằm trong miền cho phép, có thỏa invariant và quan hệ với các trường khác hay không.

Không dùng InputMismatchException để biểu diễn mọi lỗi nghiệp vụ. Khi giá trị đã parse thành công nhưng không hợp lệ theo miền nghiệp vụ, trả thông báo validation riêng và yêu cầu nhập lại hoặc từ chối bản ghi.

## 13. Scanner và nguồn input

Scanner có thể đọc từ System.in, File, Readable, ReadableByteChannel hoặc một chuỗi. Chọn constructor phù hợp với nguồn dữ liệu và charset:

```java
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

try (Scanner scanner = new Scanner(
        new File("numbers.txt"),
        StandardCharsets.UTF_8.name())) {
    while (scanner.hasNext()) {
        if (scanner.hasNextInt()) {
            System.out.println(scanner.nextInt());
        } else {
            String invalid = scanner.next();
            System.err.println("Token không hợp lệ: " + invalid);
        }
    }
}
```

Đối với file do chương trình mở, dùng try-with-resources để đóng scanner và nguồn tương ứng. Với System.in, không đóng scanner trong một method tiện ích nếu toàn bộ ứng dụng còn cần đọc console; đóng scanner sẽ đóng nguồn underlying nếu nguồn đó có thể đóng.

Scanner.ioException() trả về lỗi I/O gần nhất mà scanner gặp khi đọc nguồn. Scanner có thể xem lỗi I/O như kết thúc input; nếu việc đọc đầy đủ quan trọng, kiểm tra accessor này sau vòng đọc.

## 14. Những trạng thái và lỗi khác cần phân biệt

| Trường hợp | Kết quả |
| --- | --- |
| Token không chuyển được thành kiểu yêu cầu | InputMismatchException từ phương thức next...() có kiểu |
| Không còn token | NoSuchElementException từ phương thức đọc |
| Scanner đã đóng | IllegalStateException |
| Nguồn gặp lỗi I/O | Xem ioException() |
| Token parse được nhưng sai quy tắc nghiệp vụ | Ứng dụng tự báo lỗi validation |
| Kiểm tra bằng hasNextInt() nhưng token sai | Trả false, không ném InputMismatchException |

Không gộp tất cả trường hợp thành “input sai”. Cần phân biệt dữ liệu người dùng nhập không đúng, input kết thúc bình thường, tài nguyên đã đóng và lỗi đọc từ nguồn.

## 15. Scanner không phải lựa chọn tối ưu cho mọi input lớn

Scanner tiện cho tokenization, regex delimiter và parse nhiều kiểu dữ liệu. Tuy nhiên, nó có thể chậm hơn các cách đọc byte/line đơn giản trên input rất lớn vì có chi phí tokenization và pattern matching.

Với file lớn hoặc throughput cao:

- Đo hiệu năng bằng workload thực tế.
- Cân nhắc BufferedReader để đọc dòng và parse riêng khi dữ liệu có cấu trúc theo dòng.
- Cân nhắc parser chuyên biệt nếu format phức tạp.
- Không chuyển sang API thấp hơn chỉ dựa trên phỏng đoán; ưu tiên độ rõ ràng nếu hiệu năng chưa phải vấn đề.

Scanner không được thiết kế để nhiều thread cùng đọc đồng thời. Nếu cần chia sẻ nguồn input, hãy dùng một thread sở hữu scanner và chuyển dữ liệu đã đọc qua queue hoặc cơ chế phối hợp thread.

## 16. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Catch InputMismatchException rồi gọi lại nextInt() ngay | Gặp lại chính token sai | Tiêu thụ token bằng next() hoặc bỏ dòng bằng nextLine() |
| Dùng hasNextInt() nhưng không phân biệt EOF | Báo dữ liệu sai dù nguồn đã kết thúc | Kết hợp hasNext() hoặc kiểm tra hasNextLine() |
| Dùng next() khi muốn bỏ cả bản ghi | Token còn lại trong dòng có thể bị xử lý nhầm | Dùng nextLine() để bỏ phần còn lại của dòng |
| Trộn nextInt() và nextLine() mà không xử lý delimiter | Chuỗi dòng kế tiếp có thể rỗng | Tiêu thụ phần còn lại hoặc đọc theo dòng nhất quán |
| Nghĩ hasNextInt() kiểm tra miền nghiệp vụ | Giá trị như tuổi âm vẫn được chấp nhận về kiểu | Validate miền nghiệp vụ sau parse |
| Không đặt locale khi parse số bản địa hóa | Dấu thập phân có thể không khớp | Dùng useLocale() tường minh |
| Đổi radix khi kiểm tra nhưng quên khi đọc | Kiểm tra và parse theo hai cơ số khác nhau | Dùng cùng radix cho hasNextInt(radix) và nextInt(radix) |
| Đóng scanner bọc System.in quá sớm | Các phần khác không thể đọc console | Quản lý scanner theo vòng đời ứng dụng |
| Bỏ qua ioException() khi đọc file quan trọng | Có thể coi lỗi I/O như EOF | Kiểm tra lỗi I/O sau khi đọc |
| Chia sẻ một Scanner cho nhiều thread | Các thao tác đọc có thể xen kẽ và làm hỏng luồng token | Một thread sở hữu input, chuyển kết quả qua queue |

## 17. Bài thực hành

### Bài 1: Token không hợp lệ vẫn còn

```java
Scanner scanner = new Scanner("abc 10");
try {
    scanner.nextInt();
} catch (InputMismatchException e) {
    System.out.println(scanner.next());
}
```

**Câu hỏi:** Dòng được in ra là gì?

**Đáp án:** abc. Lệnh nextInt() không tiêu thụ token sai; next() đọc và bỏ token đó.

### Bài 2: Phân biệt token sai và EOF

Scanner có input "hello". hasNextInt() trả về false.

**Câu hỏi:** Làm sao biết đây là token sai chứ không phải EOF?

**Đáp án:** Gọi hasNext(). Nếu true, vẫn còn token nhưng token không chuyển được thành int; nếu false, không còn token.

### Bài 3: Bỏ một dòng sai

Một bản ghi có các trường nằm trên cùng dòng. Trường đầu tiên sai kiểu và cả dòng phải bị loại.

**Gợi ý:** Đọc dòng bằng nextLine() rồi parse bằng scanner con, hoặc trong nhánh lỗi tiêu thụ phần còn lại của dòng bằng nextLine().

### Bài 4: Lỗi do trộn nextInt và nextLine

Sau khi gọi nextInt(), nextLine() trả chuỗi rỗng.

**Đáp án:** nextInt() chỉ tiêu thụ token số; phần delimiter và phần còn lại của dòng chưa được tiêu thụ. Gọi nextLine() một lần để lấy phần còn lại trước khi đọc dòng tiếp theo.

### Bài 5: Sai kiểu hay sai miền nghiệp vụ?

Input là -5, chương trình đọc bằng nextInt() thành công nhưng số lượng không được âm.

**Đáp án:** Đây là lỗi validation nghiệp vụ, không phải InputMismatchException. Parse thành công rồi kiểm tra quantity >= 0.

## 18. Quy tắc áp dụng trong Java hiện đại

1. Dùng hasNextInt()/hasNextDouble() để kiểm tra token trước khi gọi phương thức đọc có kiểu khi input sai là tình huống bình thường.
2. Nhớ hasNext...() không tiêu thụ token; khi trả false, kiểm tra còn token hay đã EOF.
3. Nếu next...() ném InputMismatchException, tiêu thụ token sai bằng next() hoặc bỏ dòng bằng nextLine() trước khi thử lại.
4. Chọn đơn vị phục hồi theo schema: token độc lập thì bỏ token; bản ghi theo dòng thì bỏ cả dòng.
5. Không nhầm InputMismatchException với NoSuchElementException, IllegalStateException, lỗi I/O hoặc lỗi validation nghiệp vụ.
6. Đặt locale và radix tường minh khi hợp đồng input yêu cầu kết quả ổn định.
7. Đọc theo dòng rồi parse riêng khi cần kiểm soát toàn bộ bản ghi hoặc trộn nhiều kiểu trường.
8. Tránh đóng scanner bọc System.in trước khi ứng dụng kết thúc.
9. Kiểm tra ioException() khi độ đầy đủ của nguồn đọc là yêu cầu quan trọng.
10. Không chia sẻ một Scanner cho nhiều thread cùng đọc; tổ chức một chủ sở hữu input và truyền dữ liệu đã parse qua cơ chế thread-safe.

InputMismatchException báo rằng token hiện tại không thể được chuyển theo kiểu mà chương trình yêu cầu. Phục hồi đúng nghĩa là xử lý token hoặc bản ghi gây lỗi, phân biệt nó với EOF và kiểm tra lại điều kiện trước khi tiếp tục. Khi chọn đúng ranh giới token/dòng, Scanner trở thành công cụ đọc input dễ kiểm soát và vẫn hữu ích trong Java hiện đại.
