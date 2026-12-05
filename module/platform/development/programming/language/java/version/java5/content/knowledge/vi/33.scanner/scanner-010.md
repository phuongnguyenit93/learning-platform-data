# NoSuchElementException và cuối nguồn dữ liệu

## 1. Vì sao Scanner có thể ném NoSuchElementException?

`Scanner` đọc dữ liệu từ một nguồn như chuỗi, file, input stream hoặc một đối tượng `Readable`. Nó có thể tách dữ liệu thành token theo delimiter, thường là khoảng trắng, hoặc đọc từng dòng bằng `nextLine()`.

Các phương thức `next()`, `nextLine()` và những phương thức đọc kiểu như `nextInt()` giả định rằng dữ liệu cần đọc đang tồn tại. Nếu gọi chúng khi nguồn đã hết phần tử phù hợp, Scanner có thể ném `NoSuchElementException`.

Ví dụ:

~~~java
Scanner scanner = new Scanner("Java");

String first = scanner.next(); // "Java"
String second = scanner.next(); // NoSuchElementException
~~~

Lỗi không có nghĩa Scanner bị hỏng. Nó cho biết chương trình yêu cầu một token nhưng nguồn không còn token nào để cung cấp.

Trong chương trình đọc dữ liệu, hết file hoặc người dùng kết thúc input là tình huống bình thường. Cần xem EOF (end of file/end of input) là một trạng thái điều khiển có thể dự đoán, kiểm tra bằng `hasNext()` hoặc `hasNextLine()` trước khi gọi phương thức tiêu thụ dữ liệu.

Bài thuộc chương **Scanner** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào quan hệ giữa EOF và `NoSuchElementException`, cách kiểm tra token/dòng, phân biệt lỗi hết dữ liệu với lỗi sai kiểu, xử lý token không hợp lệ, ranh giới giữa `nextInt()` và `nextLine()`, cùng các tình huống nguồn đã đóng hoặc gặp lỗi I/O. Scanner được giới thiệu từ Java 5 và các quy tắc này vẫn áp dụng trong Java hiện đại.

## 2. EOF là trạng thái bình thường của nguồn dữ liệu

EOF là dấu hiệu nguồn không còn dữ liệu để đọc. Với file, EOF thường xuất hiện khi đã đọc hết nội dung. Với input từ terminal, EOF được gửi khi người dùng kết thúc luồng nhập theo cách của hệ điều hành/terminal. Với một chuỗi, EOF xuất hiện khi Scanner đã tiêu thụ hết token hoặc dòng.

EOF không phải lúc nào cũng là một ký tự nằm trong nội dung. Scanner nhận biết trạng thái kết thúc từ nguồn dữ liệu bên dưới.

Phân biệt các trường hợp:

| Tình huống | Ý nghĩa |
|---|---|
| File không còn token | Không có token tiếp theo |
| File không còn dòng | Không có dòng tiếp theo |
| Một dòng rỗng | Có dòng, nhưng nội dung dòng rỗng |
| Chỉ còn delimiter/whitespace | Có thể không còn token, dù nguồn vẫn có ký tự phân cách |
| Token sai định dạng | Có token, nhưng không chuyển được sang kiểu yêu cầu |
| Scanner đã đóng | Scanner không còn được phép sử dụng |

Điểm quan trọng: **hết token không đồng nghĩa với hết dòng hoặc hết byte của nguồn**. Nếu cần phân biệt dòng rỗng với EOF, hãy dùng `hasNextLine()` thay vì chỉ dựa vào `hasNext()`.

## 3. Kiểm tra trước khi đọc token bằng hasNext()

`hasNext()` trả về `true` nếu Scanner có token tiếp theo, và `false` nếu không có token nào còn lại.

~~~java
Scanner scanner = new Scanner("Java 5 concurrency");

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
~~~

Vòng lặp chỉ gọi `next()` khi `hasNext()` xác nhận còn token. Khi Scanner đi đến cuối nguồn, vòng lặp kết thúc bình thường.

Với Scanner dùng delimiter mặc định, khoảng trắng được dùng để phân tách token. Nhiều khoảng trắng liên tiếp không tạo ra token rỗng; chúng chỉ là delimiter.

Không cần bắt `NoSuchElementException` như luồng điều khiển thông thường nếu có thể kiểm tra `hasNext()` trước. Exception vẫn có thể hữu ích ở ranh giới API khi dữ liệu bắt buộc phải có và việc thiếu dữ liệu là vi phạm hợp đồng.

### hasNext() không tiêu thụ token

`hasNext()` chỉ kiểm tra khả năng đọc token kế tiếp; nó không làm Scanner tiến qua token đó.

~~~java
Scanner scanner = new Scanner("42 ready");

System.out.println(scanner.hasNext()); // true
System.out.println(scanner.hasNext()); // true

System.out.println(scanner.next());    // 42
System.out.println(scanner.next());    // ready
System.out.println(scanner.hasNext()); // false
~~~

Vì không tiêu thụ token, có thể gọi nhiều lần để kiểm tra. Tuy nhiên, không chia sẻ cùng Scanner cho nhiều luồng: Scanner không được thiết kế để truy cập đồng thời. Khi nhiều luồng cùng thao tác, kết quả kiểm tra và thao tác đọc có thể không còn thuộc cùng một giao thức.

## 4. Kiểm tra dòng bằng hasNextLine()

`hasNextLine()` kiểm tra xem còn một dòng đầu vào hay không. Nó khác `hasNext()` vì không yêu cầu dòng phải chứa token không phải whitespace.

~~~java
Scanner scanner = new Scanner("first\n\nthird");

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    System.out.println("[" + line + "]");
}
~~~

Kết quả:

~~~text
[first]
[]
[third]
~~~

Dòng thứ hai là dòng rỗng nhưng vẫn tồn tại. `hasNextLine()` trả `true` và `nextLine()` trả chuỗi rỗng.

Nếu nguồn đã hết và không còn dòng tiếp theo, `hasNextLine()` trả `false`. Gọi `nextLine()` trong trạng thái đó sẽ ném `NoSuchElementException`.

Chọn phương thức kiểm tra theo đơn vị dữ liệu:

- Đọc token: `hasNext()` rồi `next()`.
- Đọc nguyên dòng: `hasNextLine()` rồi `nextLine()`.
- Đọc kiểu cụ thể: `hasNextInt()`, `hasNextLong()`, `hasNextDouble()`... rồi phương thức tương ứng.

Không thay `hasNextLine()` bằng `hasNext()` khi dòng rỗng có ý nghĩa trong định dạng dữ liệu.

## 5. next() và nextLine() có hợp đồng khác nhau

`next()` trả token kế tiếp sau khi bỏ qua delimiter. `nextLine()` trả phần còn lại của dòng hiện tại và đưa vị trí đọc sang đầu dòng tiếp theo.

Ví dụ:

~~~java
Scanner scanner = new Scanner("red green\nblue sky");

System.out.println(scanner.next());     // red
System.out.println(scanner.next());     // green
System.out.println(scanner.nextLine()); // phần còn lại đến cuối dòng
System.out.println(scanner.nextLine()); // blue sky
~~~

Sau khi đọc `green`, vị trí Scanner nằm ngay sau token đó, trước ký tự xuống dòng. Lần gọi `nextLine()` tiếp theo tiêu thụ phần còn lại của dòng hiện tại, thường là chuỗi rỗng nếu token vừa kết thúc ngay trước newline.

Đây là lý do một chương trình có thể thấy `nextLine()` trả chuỗi rỗng sau khi gọi `nextInt()` hoặc `next()`. Đó thường không phải EOF và cũng không phải exception; Scanner chỉ đang trả phần còn lại của dòng chứa token vừa đọc.

Nếu định dạng dữ liệu là từng dòng, cách đơn giản là đọc toàn bộ dòng bằng `nextLine()` rồi parse nội dung dòng. Nếu định dạng là các token độc lập, dùng các phương thức token nhất quán.

## 6. nextInt(): phân biệt hết nguồn và token không phải số

`nextInt()` cố đọc token tiếp theo và chuyển nó thành `int`.

Ba trường hợp quan trọng:

1. Có token hợp lệ: trả về giá trị int và tiêu thụ token.
2. Có token nhưng token không khớp số nguyên hoặc vượt miền int: ném `InputMismatchException`.
3. Không còn token: ném `NoSuchElementException`.

`InputMismatchException` là lớp con của `NoSuchElementException`. Vì vậy, một khối `catch (NoSuchElementException e)` có thể bắt cả lỗi sai kiểu lẫn lỗi hết token. Nếu cần phân biệt, bắt `InputMismatchException` trước rồi mới bắt `NoSuchElementException`.

Ví dụ:

~~~java
import java.util.InputMismatchException;
import java.util.Scanner;

Scanner scanner = new Scanner("12 twelve 30");

int first = scanner.nextInt(); // 12

try {
    int second = scanner.nextInt();
} catch (InputMismatchException e) {
    System.out.println("Token không phải int");
}
~~~

Khi `nextInt()` ném `InputMismatchException`, token không hợp lệ vẫn còn ở vị trí hiện tại; Scanner không tự bỏ qua token đó. Nếu gọi `nextInt()` lần nữa mà không xử lý, lỗi sẽ lặp lại.

Cần quyết định rõ: từ chối toàn bộ input, bỏ qua token lỗi, hay ghi nhận lỗi và tiếp tục.

## 7. hasNextInt() giúp tránh exception cho dữ liệu dự kiến không hợp lệ

`hasNextInt()` kiểm tra token kế tiếp có thể chuyển thành int theo radix hiện tại hay không. Nó không tiêu thụ token.

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("12 twelve 30");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("number=" + value);
    } else {
        String invalid = scanner.next();
        System.out.println("invalid=" + invalid);
    }
}
~~~

Kết quả:

~~~text
number=12
invalid=twelve
number=30
~~~

Mẫu này xử lý được cả EOF và token sai:

- `hasNext()` là `false`: không còn token; kết thúc.
- `hasNextInt()` là `true`: có thể gọi `nextInt()`.
- `hasNextInt()` là `false` trong khi `hasNext()` là `true`: còn token nhưng token không phải int hợp lệ; tiêu thụ bằng `next()` hoặc xử lý theo chính sách.

Đừng viết vòng lặp chỉ có `while (!scanner.hasNextInt())` rồi không tiêu thụ token lỗi. Nếu token không đổi, điều kiện vẫn false và vòng lặp không tiến triển.

## 8. Mẫu đọc số an toàn với chính sách lỗi rõ ràng

Ví dụ sau đọc danh sách số nguyên. Token không hợp lệ được ghi nhận rồi bỏ qua để tiếp tục:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("10 20 bad 30");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println("value=" + value);
    } else {
        String token = scanner.next();
        System.out.println("Bo qua token loi: " + token);
    }
}
~~~

Kết quả:

~~~text
value=10
value=20
Bo qua token loi: bad
value=30
~~~

Mẫu này phù hợp khi từng token độc lập và có thể bỏ qua dữ liệu sai. Không dùng nó nếu một token sai khiến toàn bộ bản ghi mất tính nhất quán, ví dụ các cột của một dòng CSV tự định nghĩa.

Nếu input phải hợp lệ hoàn toàn, hãy dừng và trả lỗi thay vì bỏ qua âm thầm. Thông báo lỗi nên chỉ ra token, vị trí hoặc số dòng nếu ứng dụng có thể theo dõi các thông tin đó.

## 9. Đọc dòng trước rồi parse khi bản ghi có cấu trúc theo dòng

Nếu mỗi dòng là một bản ghi, đọc dòng trước giúp xử lý lỗi theo ranh giới bản ghi:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("101,An\nbad,Binh\n103,Chi");

int lineNumber = 0;

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();
    lineNumber++;

    String[] fields = line.split(",", -1);

    if (fields.length != 2) {
        System.out.println("Sai so field o dong " + lineNumber);
        continue;
    }

    try {
        int id = Integer.parseInt(fields[0].trim());
        String name = fields[1].trim();

        System.out.println(id + ": " + name);
    } catch (NumberFormatException e) {
        System.out.println("ID khong hop le o dong " + lineNumber);
    }
}
~~~

Đọc theo dòng giữ được khả năng báo lỗi gắn với một bản ghi. Dùng `split(",", -1)` để giữ cả field rỗng ở cuối; nếu định dạng thực tế có dấu phẩy nằm trong giá trị được quote, `split` không phải parser CSV đầy đủ và cần thư viện xử lý CSV phù hợp.

Đọc từng dòng cũng tránh trộn trạng thái token với phần còn lại của dòng. Tuy nhiên, nếu một dòng rất lớn hoặc nguồn là stream vô hạn, cần cân nhắc giới hạn kích thước và chiến lược xử lý bộ nhớ.

## 10. nextLine() sau nextInt(): lỗi thường gặp không phải EOF

Xét input:

~~~java
Scanner scanner = new Scanner("25\nNguyen An");

int age = scanner.nextInt();
String name = scanner.nextLine();
~~~

`age` là `25`, nhưng `name` thường là chuỗi rỗng vì `nextInt()` chỉ tiêu thụ token `25`, còn `nextLine()` tiêu thụ phần còn lại của dòng hiện tại (đến newline). Dòng `Nguyen An` vẫn chưa được đọc.

Có thể xử lý bằng cách tiêu thụ phần còn lại của dòng trước:

~~~java
Scanner scanner = new Scanner("25\nNguyen An");

int age = scanner.nextInt();
scanner.nextLine(); // bỏ phần còn lại của dòng chứa age

String name = scanner.nextLine();
~~~

Một cách khác là đọc tất cả dưới dạng dòng rồi parse số:

~~~java
Scanner scanner = new Scanner("25\nNguyen An");

int age = Integer.parseInt(scanner.nextLine().trim());
String name = scanner.nextLine();
~~~

Cách đọc dòng rồi parse thường dễ kiểm soát hơn khi dữ liệu đầu vào có cấu trúc theo dòng. Chỉ dùng cách tiêu thụ phần còn lại nếu định dạng thực sự đặt trường tiếp theo trên dòng kế tiếp.

## 11. Hết dòng, dòng rỗng và delimiter không phải một trạng thái

Các tình huống sau khác nhau:

| Input còn lại | `hasNext()` | `hasNextLine()` |
|---|---:|---:|
| `hello` | true | true |
| Một dòng rỗng còn lại | false | true |
| Chỉ còn khoảng trắng rồi EOF | false | true nếu phần dòng còn lại tồn tại |
| Không còn ký tự/dòng nào | false | false |
| `hello world` | true | true |

`hasNext()` tìm token sau khi bỏ qua delimiter. Vì vậy, nếu phần còn lại chỉ là whitespace, không có token nào nhưng có thể vẫn có phần dòng để `nextLine()` tiêu thụ.

Đừng suy ra EOF từ `hasNext() == false` nếu ứng dụng vẫn cần đọc các dòng rỗng hoặc xử lý phần còn lại theo dòng. Chọn API theo cấu trúc nguồn.

## 12. EOF từ terminal và input tương tác

Khi Scanner đọc `System.in`, lời gọi `hasNext()`, `hasNextLine()` hoặc `nextLine()` có thể chờ người dùng nhập thêm dữ liệu. Trong terminal, EOF thường được gửi bằng tổ hợp phím do hệ điều hành/terminal quy định, chẳng hạn Ctrl+D trên nhiều shell Unix-like hoặc Ctrl+Z rồi Enter trong Windows console. Cấu hình terminal, IDE và môi trường chạy có thể thay đổi cách gửi EOF.

Không xem việc người dùng chưa gõ gì là EOF. Input tương tác có thể đang chờ thêm dữ liệu. Nếu chương trình cần giới hạn thời gian chờ, Scanner không cung cấp timeout tổng quát cho thao tác đọc console; cần thiết kế I/O hoặc cơ chế hủy phù hợp với ứng dụng.

Với chương trình CLI, nên mô tả rõ cách kết thúc input và xử lý EOF như một kết thúc bình thường:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner(System.in);

while (scanner.hasNextLine()) {
    String line = scanner.nextLine();

    if ("quit".equals(line)) {
        break;
    }

    System.out.println("received: " + line);
}
~~~

Trong ví dụ, người dùng có thể nhập `quit` hoặc gửi EOF. `quit` là lệnh nghiệp vụ; EOF là trạng thái của nguồn. Hai cách kết thúc có thể được xử lý khác nhau nếu ứng dụng cần lưu trạng thái hoặc xác nhận thao tác.

## 13. Scanner đã đóng: IllegalStateException

Sau khi gọi `close()`, Scanner không còn dùng được. Các thao tác tiếp theo như `hasNext()`, `next()` hoặc `nextLine()` có thể ném `IllegalStateException`.

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("hello");
scanner.close();

boolean more = scanner.hasNext(); // IllegalStateException
~~~

Đây không phải EOF. EOF nghĩa là nguồn đã hết dữ liệu; Scanner đóng nghĩa là đối tượng đã kết thúc vòng đời sử dụng.

Scanner có thể đóng nguồn bên dưới nếu nguồn đó triển khai `Closeable`. Ví dụ, đóng Scanner tạo từ một InputStream hoặc file scanner có thể đóng luôn stream/file. Vì thế:

- Đóng Scanner do phương thức sở hữu tạo ra khi đã đọc xong.
- Không đóng Scanner bọc `System.in` nếu các phần khác của ứng dụng còn cần đọc standard input.
- Không tiếp tục dùng Scanner sau khi đã đóng.
- Nếu nhiều thành phần cần đọc cùng nguồn, hãy thiết kế một nơi sở hữu và điều phối việc đọc.

Không bắt `IllegalStateException` để giả lập EOF. Hãy quản lý vòng đời resource rõ ràng.

## 14. Lỗi I/O bên dưới và ioException()

Scanner đọc từ một nguồn có thể gặp `IOException`. Theo hợp đồng của Scanner, lỗi I/O từ nguồn được xem như kết thúc input trong quá trình quét; có thể truy xuất IOException gần nhất bằng `ioException()`.

Ví dụ minh họa:

~~~java
Scanner scanner = new Scanner(inputStream);

try {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    java.io.IOException problem = scanner.ioException();
    if (problem != null) {
        reportReadFailure(problem);
    }
} finally {
    scanner.close();
}
~~~

Nếu chỉ kiểm tra `hasNextLine()` rồi kết luận “file đọc thành công”, ứng dụng có thể bỏ qua một lỗi I/O đã làm nguồn kết thúc sớm. Khi tính toàn vẹn dữ liệu quan trọng, hãy kiểm tra `ioException()` sau quá trình đọc.

`ioException()` trả về IOException cuối cùng được ghi nhận, hoặc null nếu không có lỗi I/O được ghi nhận. Việc xử lý lỗi cụ thể tùy nguồn và yêu cầu nghiệp vụ; không coi mọi trường hợp hết dữ liệu là lỗi.

## 15. InputMismatchException và NoSuchElementException

`InputMismatchException` kế thừa `NoSuchElementException`. Cả hai có liên quan đến việc yêu cầu phần tử kế tiếp, nhưng nguyên nhân khác nhau:

| Exception | Nguyên nhân điển hình | Trạng thái token |
|---|---|---|
| `NoSuchElementException` | Không còn token/dòng để đọc | Không có phần tử kế tiếp |
| `InputMismatchException` | Token kế tiếp không khớp kiểu hoặc vượt miền | Token không hợp lệ vẫn còn ở vị trí hiện tại |
| `IllegalStateException` | Scanner đã đóng | Không được tiếp tục dùng Scanner |

Nếu cần bắt riêng lỗi sai kiểu và lỗi hết nguồn, thứ tự catch phải cụ thể trước:

~~~java
import java.util.InputMismatchException;
import java.util.NoSuchElementException;

try {
    int value = scanner.nextInt();
} catch (InputMismatchException e) {
    handleInvalidToken();
} catch (NoSuchElementException e) {
    handleEndOfInput();
}
~~~

Nếu bắt `NoSuchElementException` trước, nhánh bắt `InputMismatchException` phía sau sẽ không thể biên dịch vì exception cụ thể đã bị bắt bởi superclass.

Trong luồng đọc bình thường, ưu tiên dùng `hasNextInt()` để quyết định token có hợp lệ trước khi gọi `nextInt()`. Catch exception vẫn cần thiết ở ranh giới nơi dữ liệu có thể bị thay đổi hoặc khi hợp đồng API yêu cầu phần tử bắt buộc.

## 16. Không dựa vào hasNext rồi next khi nhiều luồng dùng chung Scanner

Mẫu:

~~~java
if (scanner.hasNext()) {
    String token = scanner.next();
}
~~~

được thiết kế cho một luồng điều khiển tuần tự. Scanner không thread-safe; không chia sẻ một instance cho nhiều thread cùng đọc. Một thread khác có thể tiêu thụ dữ liệu giữa thao tác kiểm tra và thao tác đọc, làm giả định “token vừa kiểm tra vẫn còn” không còn đúng.

Hãy chọn một trong các hướng:

- Một thread duy nhất sở hữu Scanner và phân phối dữ liệu đã đọc cho worker.
- Đồng bộ toàn bộ thao tác kiểm tra và tiêu thụ trên cùng một khóa nếu thật sự cần chia sẻ.
- Dùng API I/O hoặc cấu trúc producer-consumer phù hợp khi cần đọc bất đồng bộ.

Không chỉ đồng bộ `next()` mà bỏ `hasNext()` bên ngoài khóa. Hai thao tác cần thuộc cùng một vùng phối hợp nếu muốn giữ giả định kiểm tra-rồi-đọc.

## 17. Ví dụ hoàn chỉnh: đọc file đến EOF và báo lỗi dữ liệu

Ví dụ sau đọc file từng dòng, parse số nguyên ở mỗi dòng và tiếp tục sau dòng sai định dạng:

~~~java
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.Scanner;

public class ReadNumbers {

    public static void main(String[] args) {
        Scanner scanner = null;

        try {
            scanner = new Scanner(
                new File("numbers.txt"),
                "UTF-8"
            );

            int lineNumber = 0;
            long total = 0;

            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();
                lineNumber++;

                String trimmed = line.trim();

                if (trimmed.length() == 0) {
                    continue;
                }

                try {
                    int value = Integer.parseInt(trimmed);
                    total += value;
                } catch (NumberFormatException e) {
                    System.err.println(
                        "Dong " + lineNumber + " khong phai so nguyen"
                    );
                }
            }

            IOException readProblem = scanner.ioException();
            if (readProblem != null) {
                throw new IllegalStateException(
                    "Loi khi doc file",
                    readProblem
                );
            }

            System.out.println("Total: " + total);

        } catch (FileNotFoundException e) {
            System.err.println("Khong tim thay file numbers.txt");
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }
}
~~~

Thiết kế của ví dụ:

- `hasNextLine()` xác định còn dòng để đọc, kể cả dòng rỗng.
- `nextLine()` tiêu thụ đúng một dòng.
- Dòng rỗng được xử lý theo chính sách riêng.
- `Integer.parseInt()` phân biệt dữ liệu số hợp lệ và không hợp lệ.
- `NumberFormatException` được xử lý tại ranh giới từng dòng.
- `ioException()` được kiểm tra để phát hiện lỗi I/O có thể khiến Scanner kết thúc sớm.
- `finally` đóng Scanner vì phương thức này sở hữu file scanner.

Không dùng `nextInt()` cho ví dụ theo dòng nếu cần báo lỗi gắn với từng dòng. Đọc nguyên dòng rồi parse giúp giữ ranh giới bản ghi và dễ mở rộng validation.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi `next()` sau khi EOF | `NoSuchElementException` | Kiểm tra `hasNext()` |
| Gọi `nextLine()` sau khi hết dòng | `NoSuchElementException` | Kiểm tra `hasNextLine()` |
| Nghĩ dòng rỗng là EOF | Bỏ mất bản ghi rỗng hợp lệ | Dùng `hasNextLine()` khi cần đọc dòng |
| Nghĩ `hasNext()` kiểm tra dòng | Không nhận biết đúng dòng rỗng | Dùng `hasNextLine()` |
| Gọi `nextInt()` với token sai | `InputMismatchException` | Dùng `hasNextInt()` hoặc xử lý token lỗi |
| Bắt `NoSuchElementException` trước `InputMismatchException` | Nhánh catch cụ thể không biên dịch | Bắt subclass trước superclass |
| Không tiêu thụ token sai | Lặp lại cùng một lỗi | Dùng `next()` để bỏ qua hoặc dừng |
| Gọi `nextLine()` ngay sau `nextInt()` | Nhận phần còn lại của dòng, thường là chuỗi rỗng | Tiêu thụ newline hoặc đọc dòng rồi parse |
| Nghĩ `hasNext()` false luôn là EOF toàn nguồn | Có thể bỏ qua whitespace/dòng rỗng còn lại | Chọn token hay line API đúng mục tiêu |
| Dùng Scanner sau `close()` | `IllegalStateException` | Quản lý vòng đời và quyền sở hữu nguồn |
| Không kiểm tra `ioException()` | Bỏ qua lỗi đọc nguồn | Kiểm tra sau khi quét khi tính toàn vẹn quan trọng |
| Dùng Scanner từ nhiều thread | Race trong thao tác kiểm tra và đọc | Một thread sở hữu hoặc đồng bộ toàn thao tác |
| Đóng Scanner bọc `System.in` quá sớm | Các phần khác mất quyền đọc stdin | Để nơi sở hữu ứng dụng quyết định thời điểm đóng |

## 19. Bài tập tự kiểm tra

### Bài 1 — Hết token

Scanner được tạo từ chuỗi `"Java"`. Gọi `next()` hai lần liên tiếp sẽ xảy ra điều gì?

**Đáp án:** Lần đầu trả `"Java"`. Lần thứ hai ném `NoSuchElementException` vì không còn token.

### Bài 2 — Kiểm tra EOF

Muốn đọc token đến hết nguồn mà không dùng exception làm điều kiện dừng, nên dùng mẫu nào?

**Đáp án:** `while (scanner.hasNext()) { String token = scanner.next(); }`.

### Bài 3 — Dòng rỗng

Scanner đọc chuỗi `"first\n\nthird"`. `hasNextLine()` có nhận biết dòng rỗng ở giữa không?

**Đáp án:** Có. Nó trả true cho dòng rỗng; `nextLine()` trả chuỗi rỗng.

### Bài 4 — Sai kiểu số

`nextInt()` gặp token `"twelve"`. Exception nào được ném và token có bị tiêu thụ không?

**Đáp án:** Ném `InputMismatchException`; token vẫn còn ở vị trí hiện tại cho đến khi được tiêu thụ hoặc xử lý.

### Bài 5 — Quan hệ exception

`InputMismatchException` có phải subclass của `NoSuchElementException` không?

**Đáp án:** Có. Khi bắt riêng, phải bắt `InputMismatchException` trước `NoSuchElementException`.

### Bài 6 — nextInt và nextLine

Sau `nextInt()`, `nextLine()` trả chuỗi rỗng. Đây có nhất thiết là EOF không?

**Đáp án:** Không. `nextLine()` có thể chỉ tiêu thụ phần còn lại của dòng chứa số nguyên. Dòng tiếp theo vẫn còn.

### Bài 7 — Scanner đã đóng

Gọi `hasNext()` sau `scanner.close()` thường gây exception nào?

**Đáp án:** `IllegalStateException`, vì Scanner đã đóng; đây không phải trạng thái EOF.

### Bài 8 — Lỗi nguồn

Vì sao cần kiểm tra `scanner.ioException()` sau khi đọc một nguồn có thể gặp lỗi I/O?

**Đáp án:** Scanner có thể xem IOException từ nguồn như kết thúc input. Kiểm tra `ioException()` giúp phân biệt EOF bình thường với lỗi đọc đã được ghi nhận.

## 20. Ghi nhớ khi áp dụng trong Java hiện đại

**`NoSuchElementException` xuất hiện khi chương trình yêu cầu token hoặc dòng không còn tồn tại.** Dùng `hasNext()` trước `next()`, `hasNextLine()` trước `nextLine()` và các phương thức `hasNextInt()`/`hasNextLong()` trước khi đọc kiểu cụ thể. EOF là trạng thái bình thường của nguồn; dòng rỗng, token sai kiểu và Scanner đã đóng là những tình huống khác nhau.

`InputMismatchException` là subclass của `NoSuchElementException`, nhưng báo token tồn tại mà không khớp kiểu hoặc vượt miền; token lỗi vẫn chưa bị tiêu thụ. Hãy bắt exception cụ thể trước superclass nếu cần phân biệt, hoặc kiểm tra token rồi xử lý bằng `next()` để vòng đọc tiến triển.

Khi đọc theo dòng, dùng `hasNextLine()` để giữ được dòng rỗng và tránh nhầm phần còn lại của dòng sau `nextInt()` với EOF. Quản lý quyền sở hữu Scanner, không dùng chung instance giữa nhiều thread, và kiểm tra `ioException()` khi nguồn có thể gặp lỗi I/O. Các quy tắc này giữ chương trình đọc dữ liệu dự đoán được và vẫn phù hợp với Java hiện đại.
