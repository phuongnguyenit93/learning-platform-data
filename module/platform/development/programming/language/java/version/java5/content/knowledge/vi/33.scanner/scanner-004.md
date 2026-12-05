# Delimiter bằng biểu thức chính quy

## 1. Delimiter quyết định ranh giới token

`Scanner` đọc văn bản theo token. Token là phần dữ liệu nằm giữa các vùng phân cách, còn **delimiter** là mẫu dùng để nhận diện những vùng phân cách đó. Mặc định, Scanner xem các ký tự whitespace liên tiếp là delimiter.

Khi định dạng đầu vào dùng dấu phẩy, dấu chấm phẩy, tab, dấu gạch đứng hoặc một chuỗi phân cách riêng, có thể thay đổi quy tắc bằng `useDelimiter()`. Tham số của phương thức là một biểu thức chính quy (regular expression, regex), vì vậy delimiter có thể mô tả một ký tự, một nhóm ký tự hoặc một mẫu phức tạp.

Regex delimiter có từ Java 5 cùng với Scanner và vẫn hữu ích trong Java hiện đại. Bài học tập trung vào cách viết mẫu, escape trong chuỗi Java, dùng `Pattern.quote()` cho delimiter dạng literal và những giới hạn khi phân tích định dạng dữ liệu có cấu trúc.

Sau bài học, bạn có thể:

- Hiểu delimiter mặc định và cách Scanner tìm ranh giới token.
- Đặt delimiter bằng `useDelimiter(String)` hoặc `useDelimiter(Pattern)`.
- Viết regex cho dấu phẩy, dấu chấm phẩy, pipe, tab và nhiều separator.
- Phân biệt cú pháp regex với escape của string literal Java.
- Dùng `Pattern.quote()` khi delimiter là dữ liệu literal.
- Nhận biết ảnh hưởng của delimiter tới `next()`, `hasNext()` và các phương thức đọc token có kiểu.
- Chọn parser phù hợp khi dữ liệu có empty field hoặc grammar như CSV.

## 2. Delimiter mặc định

Nếu không gọi `useDelimiter()`, Scanner dùng mẫu whitespace làm delimiter. Nói cách khác, một hoặc nhiều ký tự khoảng trắng phân tách các token:

```java
import java.util.Scanner;

public class DefaultDelimiterDemo {
    public static void main(String[] args) {
        String input = "Java   concurrency\tand\ncollections";
        Scanner scanner = new Scanner(input);

        try {
            while (scanner.hasNext()) {
                System.out.println(scanner.next());
            }
        } finally {
            scanner.close();
        }
    }
}
```

Kết quả gồm bốn token:

```text
Java
concurrency
and
collections
```

Các khoảng trắng, tab và ký tự xuống dòng đều có thể làm ranh giới token. Nhiều ký tự whitespace liền nhau được xem như một vùng phân cách; Scanner không trả về token rỗng chỉ vì có nhiều dấu cách liên tiếp.

Mẫu mặc định dựa trên khái niệm Java whitespace. Nếu định dạng đầu vào quy định một loại khoảng trắng cụ thể hoặc cần kiểm soát Unicode, hãy chỉ định mẫu rõ ràng thay vì giả định mọi regex whitespace đều có cùng semantics.

## 3. Đặt delimiter bằng useDelimiter()

Scanner có hai overload phổ biến:

```java
Scanner useDelimiter(String pattern)
Scanner useDelimiter(Pattern pattern)
```

- `useDelimiter(String)` nhận biểu thức chính quy dạng chuỗi và thiết lập mẫu phân cách.
- `useDelimiter(Pattern)` nhận đối tượng Pattern đã biên dịch.

Cả hai trả về chính Scanner hiện tại, vì vậy có thể gọi nối tiếp:

```java
Scanner scanner = new Scanner("red,green,blue")
        .useDelimiter(",");
```

Từ thời điểm đó, các thao tác token như `next()`, `hasNext()` và `nextInt()` sử dụng delimiter mới để xác định ranh giới. `nextLine()` có semantics riêng: nó đọc phần còn lại của dòng hiện tại và không dùng delimiter token để chia dòng.

### 3.1. Delimiter là dấu phẩy

```java
String input = "Lan,28,Hanoi";
Scanner scanner = new Scanner(input);
scanner.useDelimiter(",");

try {
    String name = scanner.next();
    int age = scanner.nextInt();
    String city = scanner.next();
    System.out.println(name + " / " + age + " / " + city);
} finally {
    scanner.close();
}
```

Kết quả:

```text
Lan / 28 / Hanoi
```

Dấu phẩy trong mẫu này là ký tự literal, không phải metacharacter đặc biệt của regex, nên có thể viết trực tiếp.

## 4. Regex cho một hoặc nhiều delimiter

Khi nhiều ký tự đều có thể phân cách token, dùng character class. Ví dụ `[;,]+` có nghĩa một hoặc nhiều dấu phẩy hoặc dấu chấm phẩy:

```java
String input = "red,green;blue,,yellow";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("[;,]+");

try {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
} finally {
    scanner.close();
}
```

Kết quả:

```text
red
green
blue
yellow
```

Các thành phần regex:

| Mẫu | Ý nghĩa |
| --- | --- |
| `,` | Dấu phẩy literal |
| `[;,]` | Một dấu phẩy hoặc chấm phẩy |
| `[;,]+` | Một hoặc nhiều dấu phẩy/chấm phẩy |
| `\\s+` | Một hoặc nhiều ký tự whitespace theo lớp `\s` của regex Java |
| `\\t+` | Một hoặc nhiều tab |
| `\\p{javaWhitespace}+` | Một hoặc nhiều ký tự được Java nhận diện là whitespace |

Dùng `+` khi một hoặc nhiều separator liên tiếp được xem như cùng một ranh giới. Dùng mẫu không có `+` khi mỗi separator riêng lẻ có ý nghĩa và cần được xử lý theo quy tắc khác.

### 4.1. Cho phép khoảng trắng quanh dấu phân cách

Nếu dữ liệu có thể có khoảng trắng quanh dấu phẩy hoặc chấm phẩy, có thể dùng:

```java
String input = "Lan , 28 ; Hanoi";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("\\s*[,;]\\s*");

try {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
} finally {
    scanner.close();
}
```

Mẫu trên cho phép không có hoặc có nhiều whitespace ở hai bên của một dấu phẩy/chấm phẩy. Nếu cần nhận diện Unicode whitespace theo định nghĩa của Java, có thể thay `\\s` bằng `\\p{javaWhitespace}`.

## 5. Escape: phân biệt regex và chuỗi Java

Một regex được truyền vào Scanner dưới dạng Java String phải đi qua hai lớp cú pháp:

1. Trình biên dịch Java xử lý escape của string literal.
2. Regex engine xử lý chuỗi sau khi Java đã tạo ra.

Ví dụ, regex cần nhận diện một hoặc nhiều whitespace là `\s+`. Trong mã Java, dấu gạch chéo ngược phải được escape thành `\\`:

```java
scanner.useDelimiter("\\s+");
```

Một số trường hợp thường gặp:

| Muốn regex nhận diện | Regex | Java string literal |
| --- | --- | --- |
| Whitespace | `\\s+` | `"\\s+"` |
| Tab | `\\t+` | `"\\t+"` |
| Dấu chấm literal | `\\.` | `"\\."` |
| Dấu pipe literal | `\\|` | `"\\|"` |
| Một hoặc nhiều dấu phẩy | `,+` | `",+"` |
| Dấu phẩy hoặc chấm phẩy | `[,;]+` | `"[,;]+"` |

Không nhầm dấu `|` trong regex với dấu pipe literal. Trong regex, `|` là toán tử lựa chọn (alternation). Nếu muốn phân cách bằng pipe, phải escape nó thành `\\|` trong regex, tương ứng Java string `"\\|"`.

## 6. Delimiter là ký tự literal bất kỳ: Pattern.quote()

Nếu separator đến từ cấu hình hoặc dữ liệu người dùng, không nên tự đoán ký tự đó có ý nghĩa đặc biệt trong regex hay không. `Pattern.quote()` chuyển chuỗi thành một mẫu regex khớp literal:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

public class LiteralDelimiterDemo {
    public static void main(String[] args) {
        String separator = "||";
        String input = "north||south||east";

        Scanner scanner = new Scanner(input);
        scanner.useDelimiter(Pattern.quote(separator));

        try {
            while (scanner.hasNext()) {
                System.out.println(scanner.next());
            }
        } finally {
            scanner.close();
        }
    }
}
```

Kết quả:

```text
north
south
east
```

Nếu truyền trực tiếp `||` cho regex, hai dấu pipe được hiểu là toán tử lựa chọn và tạo ra mẫu không có ý nghĩa phân cách mong muốn. `Pattern.quote("||")` bảo đảm hai dấu đó được xem là dữ liệu literal.

Các delimiter như `.`, `|`, `*`, `+`, `?`, `(`, `)` hoặc `[` có ý nghĩa đặc biệt trong regex. Khi separator là dữ liệu cấu hình, `Pattern.quote()` thường an toàn và dễ bảo trì hơn việc tự escape từng ký tự.

## 7. Dùng Pattern đã biên dịch

Khi một mẫu được dùng ở nhiều Scanner hoặc nhiều nơi trong chương trình, có thể biên dịch trước bằng `Pattern.compile()`:

```java
import java.util.Scanner;
import java.util.regex.Pattern;

public class CompiledDelimiterDemo {
    private static final Pattern FIELD_SEPARATOR =
            Pattern.compile("[,;]\\s*");

    public static void main(String[] args) {
        String input = "alpha, beta; gamma";
        Scanner scanner = new Scanner(input);
        scanner.useDelimiter(FIELD_SEPARATOR);

        try {
            while (scanner.hasNext()) {
                System.out.println(scanner.next());
            }
        } finally {
            scanner.close();
        }
    }
}
```

`Pattern` là đối tượng bất biến và có thể dùng lại. Điều này giúp tránh biên dịch lại cùng mẫu trong nhiều vị trí. Nếu mẫu được tạo từ dữ liệu bên ngoài, cần kiểm tra hoặc giới hạn đầu vào vì regex quá phức tạp có thể làm quá trình phân tích tốn nhiều thời gian.

## 8. Delimiter nhiều ký tự và thứ tự khớp

Delimiter không bắt buộc chỉ là một ký tự. Có thể dùng một chuỗi cố định, một nhóm lựa chọn hoặc một mẫu có độ dài thay đổi:

```java
String input = "A<->B<=>C";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("<->|<=>");

try {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
} finally {
    scanner.close();
}
```

Regex `|` là lựa chọn giữa hai mẫu `<->` và `<=>`. Với các lựa chọn có tiền tố chung hoặc độ dài khác nhau, hãy thiết kế thứ tự và nhóm regex sao cho separator dài hơn không bị khớp nhầm bởi separator ngắn hơn. Ví dụ thực tế nên được kiểm thử với mọi biến thể hợp lệ của định dạng.

Có thể kết hợp nhiều loại separator:

```java
String input = "one,two;three|four";
Scanner scanner = new Scanner(input);
scanner.useDelimiter("[,;|]+");
```

Trong character class, pipe ở đây là ký tự literal, không phải toán tử alternation. Nếu biểu thức có nhiều nhánh phức tạp, dùng nhóm `(?:...)` để làm rõ phạm vi lựa chọn.

## 9. Delimiter ảnh hưởng đến các thao tác đọc token

Sau khi thiết lập delimiter, các phương thức đọc token sử dụng cùng quy tắc phân tách:

| Phương thức | Tác động của delimiter |
| --- | --- |
| `hasNext()` | Kiểm tra có token tiếp theo sau khi bỏ qua delimiter hay không |
| `next()` | Bỏ qua delimiter rồi trả token kế tiếp |
| `hasNextInt()` | Kiểm tra token kế tiếp có chuyển đổi được thành int hay không |
| `nextInt()` | Đọc token kế tiếp và chuyển thành int |
| `hasNextDouble()` / `nextDouble()` | Kiểm tra và đọc token số thực |
| `nextLine()` | Đọc phần còn lại của dòng; không dùng delimiter token để tách dòng |

Ví dụ đọc số nguyên phân cách bằng dấu chấm phẩy:

```java
String input = "10;20;35";
Scanner scanner = new Scanner(input);
scanner.useDelimiter(";");

try {
    while (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        System.out.println(value);
    }
} finally {
    scanner.close();
}
```

Nếu token tiếp theo không chuyển đổi được thành kiểu yêu cầu, `nextInt()` có thể ném `InputMismatchException`. Delimiter không xác thực nội dung token; nó chỉ xác định ranh giới.

### 9.1. nextLine() không bị đổi theo useDelimiter()

Ví dụ:

```java
String input = "alpha,beta" + ((char) 10) + "gamma,delta";
Scanner scanner = new Scanner(input);
scanner.useDelimiter(",");

try {
    System.out.println(scanner.next());     // alpha
    System.out.println(scanner.nextLine()); // ,beta
    System.out.println(scanner.next());     // gamma
} finally {
    scanner.close();
}
```

`next()` dùng dấu phẩy làm delimiter token nhưng dừng ở cuối token; delimiter sau token vẫn còn trong nguồn cho lần đọc tiếp theo. Vì vậy, sau khi token `alpha` được đọc, `nextLine()` lấy phần còn lại của dòng hiện tại là `,beta`, bao gồm dấu phẩy. Nó không tiếp tục tách theo delimiter token. Khi cần đọc dữ liệu theo dòng, hãy dùng `nextLine()` rồi tự phân tích nội dung từng dòng theo grammar phù hợp.

## 10. Delimiter và empty field

Scanner hướng tới việc đọc token, nên các delimiter ở đầu, cuối hoặc liền nhau thường được bỏ qua khi tìm token tiếp theo. Nó không phải API chuyên dụng để bảo toàn mọi trường rỗng của định dạng phân cách.

Ví dụ dữ liệu:

```text
red,,blue,
```

Với delimiter là dấu phẩy, cách đọc token không biểu diễn đầy đủ trường rỗng giữa hai dấu phẩy hoặc trường rỗng ở cuối như một giá trị độc lập. Nếu mỗi vị trí trường đều có ý nghĩa, kể cả trường rỗng, Scanner có thể không phải lựa chọn đúng.

Với một chuỗi đơn giản không có quy tắc quote/escape, có thể cân nhắc `String.split(regex, -1)` để giữ các phần tử rỗng ở cuối. Với CSV hoặc định dạng có quote, delimiter nằm bên trong trường, escape và newline trong trường, hãy dùng parser chuyên dụng.

## 11. Regex delimiter không phải parser CSV

Một mẫu như `,` hoặc `\\s*,\\s*` chỉ tách theo dấu phẩy và khoảng trắng. Nó không hiểu dấu phẩy nằm trong trường được đặt trong dấu ngoặc kép:

```text
id,name,note
7,"Nguyen An","likes tea, coffee"
```

Nếu dùng Scanner với delimiter dấu phẩy, dòng dữ liệu thứ hai sẽ bị tách cả dấu phẩy bên trong `"likes tea, coffee"`. Kết quả không còn tương ứng với ba trường logic của CSV.

Regex delimiter phù hợp với định dạng đơn giản có separator rõ ràng và không có trạng thái quote/escape phức tạp. Khi định dạng có grammar riêng, dùng parser hiểu grammar đó thay vì cố mở rộng một delimiter regex thành bộ phân tích cú pháp hoàn chỉnh.

## 12. Lỗi regex và các mẫu khó kiểm soát

Một regex không hợp lệ có thể gây `PatternSyntaxException` khi Scanner biên dịch delimiter từ String hoặc khi gọi `Pattern.compile()`.

Ví dụ mẫu sai:

```java
Scanner scanner = new Scanner("a,b");
scanner.useDelimiter("[,"); // Character class chưa đóng
```

Với delimiter lấy từ cấu hình, nên biên dịch và kiểm tra mẫu ở bước khởi tạo cấu hình để phát hiện lỗi sớm. Nếu separator là chuỗi literal, dùng `Pattern.quote()` để không phụ thuộc cú pháp regex.

Tránh mẫu delimiter có thể khớp chuỗi rỗng hoặc khớp zero-width nếu không có chủ đích rõ ràng. Những mẫu này tạo ranh giới token khó trực quan và dễ làm người đọc hiểu sai dữ liệu. Nếu thực sự cần lookaround hoặc zero-width boundary, hãy tạo test bao phủ đầu chuỗi, cuối chuỗi, separator liền nhau và token rỗng.

Với regex có quantifier lồng nhau hoặc nhánh phức tạp, cần đánh giá nguy cơ backtracking tốn kém trên dữ liệu không tin cậy. Giới hạn kích thước đầu vào và chọn mẫu đơn giản là biện pháp thực tế.

## 13. Chọn mẫu delimiter theo định dạng

| Dữ liệu | Mẫu gợi ý | Ghi chú |
| --- | --- | --- |
| Tách theo whitespace | `\\p{javaWhitespace}+` | Dùng Java whitespace rõ ràng |
| Tách theo dấu phẩy | `,` | Separator đơn giản |
| Dấu phẩy hoặc chấm phẩy | `[,;]+` | Một hay nhiều separator liền nhau |
| Dấu phẩy có khoảng trắng xung quanh | `\\s*,\\s*` | Không xử lý CSV quote |
| Tách theo tab | `\\t+` | Một hay nhiều tab |
| Tách theo pipe literal | `\\|` | Pipe cần escape trong regex |
| Tách theo chuỗi literal bất kỳ | `Pattern.quote(separator)` | Phù hợp separator lấy từ cấu hình |
| Tách theo một trong nhiều chuỗi | `(?:<->|<=>)` | Dùng nhóm và alternation rõ ràng |

Mẫu gợi ý chỉ đúng khi nó phản ánh grammar thực tế của dữ liệu. Cần xác định rõ separator liên tiếp có gộp thành một ranh giới hay tạo trường rỗng, whitespace có được phép quanh separator không và dữ liệu có quote/escape hay không.

## 14. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Truyền `.` để tách theo dấu chấm | Dấu chấm là metacharacter khớp gần như mọi ký tự | Dùng `\\.` hoặc `Pattern.quote(".")` |
| Truyền `|` để tách theo pipe | Pipe là toán tử alternation | Dùng `\\|` hoặc `Pattern.quote("|")` |
| Chỉ escape một lần trong Java String | Java xử lý escape trước regex engine | Viết hai dấu gạch chéo ngược trong mã nguồn khi regex cần một dấu gạch chéo ngược |
| Dùng `\\s` nhưng kỳ vọng mọi Unicode whitespace | `\\s` phụ thuộc semantics/flag của Pattern | Dùng `\\p{javaWhitespace}` khi cần Java whitespace |
| Nghĩ `nextLine()` cũng dùng delimiter mới | nextLine đọc phần còn lại của dòng | Dùng token API hoặc tự phân tích dòng |
| Nghĩ Scanner giữ mọi empty field | Token API bỏ qua vùng delimiter khi tìm token | Dùng parser/approach bảo toàn field rỗng |
| Dùng regex comma để đọc CSV có quote | Regex separator không hiểu trạng thái quote/escape | Dùng CSV parser |
| Dùng delimiter từ cấu hình trực tiếp như regex | Ký tự cấu hình có thể là metacharacter | Dùng `Pattern.quote()` nếu separator là literal |
| Dùng regex phức tạp trên dữ liệu lớn không giới hạn | Có thể gây chi phí backtracking cao | Đơn giản hóa regex và giới hạn input |
| Không xử lý PatternSyntaxException | Regex cấu hình sai chỉ lộ ra lúc đọc | Biên dịch và kiểm tra mẫu lúc khởi tạo |

## 15. Bài tập tự kiểm tra

1. Dùng delimiter mặc định để đọc chuỗi có nhiều dấu cách, tab và newline. Ghi lại các token.
2. Đọc chuỗi `Lan,28,Hanoi` bằng delimiter dấu phẩy và chuyển token thứ hai thành int.
3. Viết regex tách theo dấu phẩy hoặc chấm phẩy, cho phép nhiều separator liền nhau.
4. Tách dữ liệu bằng pipe literal. Giải thích vì sao `|` phải escape trong regex.
5. Dùng `Pattern.quote()` để tách theo chuỗi `||` và theo dấu `.`.
6. Biên dịch một Pattern delimiter rồi tái sử dụng cho hai Scanner.
7. Tạo dữ liệu có dấu phẩy và khoảng trắng quanh separator. Viết regex phù hợp.
8. Giải thích vì sao `nextLine()` không bị tách theo delimiter đặt bằng `useDelimiter()`.
9. Dùng delimiter dấu phẩy với chuỗi `red,,blue,`. Quan sát vì sao cách đọc token không bảo toàn các trường rỗng.
10. Giải thích vì sao regex dấu phẩy không phân tích đúng trường CSV có dấu phẩy bên trong dấu ngoặc kép.
11. Thử một regex không hợp lệ và xác định nơi `PatternSyntaxException` xuất hiện.
12. Nêu cách xử lý khi delimiter được cung cấp từ cấu hình và cần được hiểu là chuỗi literal.

## 16. Nguyên tắc áp dụng trong Java hiện đại

- Xem delimiter là regex, không mặc định là chuỗi literal.
- Dùng `useDelimiter(String)` cho mẫu ngắn và `useDelimiter(Pattern)` khi cần tái sử dụng mẫu đã biên dịch.
- Escape đúng hai lớp cú pháp: Java string literal và regex.
- Dùng `Pattern.quote()` khi separator đến từ dữ liệu và cần so khớp literal.
- Dùng character class và quantifier để mô tả nhiều separator có cùng ý nghĩa.
- Dùng `\\p{javaWhitespace}` nếu cần whitespace theo định nghĩa Java.
- Nhớ `nextLine()` đọc phần còn lại của dòng, không tuân theo delimiter token.
- Không dựa vào Scanner để bảo toàn empty field hoặc phân tích CSV có quote/escape.
- Kiểm tra regex từ cấu hình sớm và tránh mẫu có backtracking không cần thiết.
- Chọn parser theo grammar dữ liệu thay vì cố dùng một delimiter regex cho mọi định dạng.

## Tài liệu tham khảo

- [Java SE 25 API – Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — `useDelimiter`, token methods, line methods và delimiter pattern.
- [Java SE 25 API – Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html) — regex syntax, character classes, `compile()` và `quote()`.
- [Java SE 25 API – Matcher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html) — cách regex engine tìm và khớp mẫu.
- [Java SE 25 API – String.split](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#split(java.lang.String,int)) — tách chuỗi theo regex và giới hạn giữ phần tử rỗng.
