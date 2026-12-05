# Tìm mẫu bằng findInLine, findWithinHorizon và skip

## 1. Bối cảnh và mục tiêu

`Scanner` thường đọc token theo delimiter, chẳng hạn số và từ được phân tách bằng khoảng trắng. Ngoài `next()` và `nextInt()`, Scanner có ba phương thức tìm theo biểu thức chính quy:

- `findInLine(pattern)` tìm lần xuất hiện tiếp theo trong phần còn lại của dòng hiện tại.
- `findWithinHorizon(pattern, horizon)` tìm trong phạm vi ký tự tính từ vị trí hiện tại; horizon bằng 0 nghĩa là không giới hạn.
- `skip(pattern)` chỉ bỏ qua phần input khớp mẫu ngay tại vị trí hiện tại.

Ba phương thức này được cung cấp từ Java 5 và vẫn hữu ích khi phân tích log, header, marker hoặc văn bản bán cấu trúc. Chúng thao tác trực tiếp trên vị trí đọc hiện tại và có quy tắc tìm kiếm khác nhau.

Sau bài học, bạn có thể chọn đúng phương thức, hiểu vị trí scanner sau khi tìm, xử lý trường hợp không khớp, dùng regex có nhóm bắt, kiểm soát horizon và quản lý input dạng stream.

## 2. So sánh ba phương thức

`Scanner` giữ trạng thái vị trí đọc trên nguồn input. Theo mặc định, delimiter là whitespace. Các phương thức token như `next()` thường bỏ qua delimiter rồi đọc token tiếp theo. Các phương thức find/skip làm việc bằng pattern trên input tại vị trí scanner.

| Phương thức | Phạm vi | Khi tìm thấy | Khi không tìm thấy |
| --- | --- | --- | --- |
| `findInLine(pattern)` | Phần còn lại của dòng hiện tại. | Tiến scanner tới cuối match và trả chuỗi khớp. | Trả `null`; vị trí scanner không đổi. |
| `findWithinHorizon(pattern, horizon)` | Phạm vi horizon tính từ vị trí hiện tại; 0 là không giới hạn. | Tiến scanner tới cuối match và trả chuỗi khớp. | Trả `null`; vị trí scanner không đổi. |
| `skip(pattern)` | Chỉ tại vị trí hiện tại. | Bỏ qua phần khớp và trả chính scanner. | Ném `NoSuchElementException`; không tìm kiếm về phía trước. |

~~~text
Input:  prefix=ABC; status=READY
        ^
        vị trí hiện tại

findInLine("status=\\w+")
        tìm về phía trước trong dòng hiện tại
        scanner tiến tới cuối "status=READY"

skip("prefix=")
        chỉ kiểm tra ngay tại vị trí hiện tại
        không tự tìm "prefix=" ở phía sau
~~~

Sau khi find/skip thành công, các lời gọi token tiếp theo bắt đầu từ vị trí mới. Nếu không tìm thấy, hai phương thức find giữ nguyên vị trí và trả null; skip ném exception.

## 3. findInLine: tìm trong dòng hiện tại

Hai overload:

~~~java
String findInLine(String pattern);
String findInLine(Pattern pattern);
~~~

Phương thức tìm lần xuất hiện tiếp theo của pattern trước dấu phân cách dòng kế tiếp. Nó không tìm xuyên newline để sang dòng sau.

Ví dụ đọc mã đơn hàng trong một dòng log:

~~~java
import java.util.Scanner;

String line = "time=10:30 order=ORD-2048 status=PAID";
Scanner scanner = new Scanner(line);

String match = scanner.findInLine("order=[A-Z]+-\\d+");
if (match != null) {
    System.out.println(match);
}
scanner.close();
~~~

Kết quả `match` là toàn bộ phần khớp, ví dụ `order=ORD-2048`. Scanner tiến từ vị trí cũ tới cuối match; phần còn lại vẫn có thể được đọc bằng phương thức khác.

### 3.1. Kết quả không phải capture group

Nếu pattern có nhóm bắt, giá trị trả về vẫn là toàn bộ chuỗi khớp:

~~~java
String match = scanner.findInLine("order=([A-Z]+-\\d+)");
~~~

Muốn lấy riêng mã đơn hàng, dùng `Matcher` trên chuỗi match:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

Pattern orderPattern = Pattern.compile("order=([A-Z]+-\\d+)");
Matcher matcher = orderPattern.matcher(match);
if (matcher.matches()) {
    String orderId = matcher.group(1);
}
~~~

`matches()` phù hợp vì match vốn là toàn bộ chuỗi đã được Scanner xác nhận khớp pattern. Dùng `find()` nếu muốn tìm một đoạn bên trong chuỗi.

### 3.2. Không tìm qua newline

Với input:

~~~text
header=orders
order=ORD-2048
status=PAID
~~~

Nếu scanner đang ở đầu input và gọi `findInLine("status=\\w+")`, phương thức chỉ tìm trong dòng `header=orders`; nó trả `null` và giữ nguyên vị trí. Muốn tìm nhiều dòng, dùng `findWithinHorizon` hoặc đọc từng dòng bằng `nextLine()` rồi phân tích.

## 4. findWithinHorizon: tìm trong phạm vi ký tự

Hai overload:

~~~java
String findWithinHorizon(String pattern, int horizon);
String findWithinHorizon(Pattern pattern, int horizon);
~~~

`horizon` là số ký tự tối đa tính từ vị trí hiện tại mà scanner dùng để tìm mẫu:

- `horizon > 0` giới hạn vùng tìm kiếm.
- `horizon == 0` bỏ giới hạn và tiếp tục tìm tới cuối input.
- `horizon < 0` không hợp lệ và ném `IllegalArgumentException`.

Khác với `findInLine`, phương thức này có thể tìm qua dấu phân cách dòng nếu pattern cho phép.

Ví dụ tìm marker block trong văn bản nhiều dòng:

~~~java
import java.util.Scanner;

String input =
        "header\nBEGIN\nitem=one\nitem=two\nEND\nfooter";
Scanner scanner = new Scanner(input);

String block = scanner.findWithinHorizon(
        "(?s)BEGIN\\s*.*?\\s*END",
        4096);

if (block != null) {
    System.out.println(block);
}
scanner.close();
~~~

Flag regex `(?s)` bật chế độ DOTALL để dấu chấm khớp cả newline. Horizon 4096 giới hạn vùng tìm từ vị trí hiện tại. Nếu marker không xuất hiện trong phạm vi đó, phương thức trả `null` và vị trí không đổi.

### 4.1. Horizon bằng 0

Horizon 0 hữu ích khi nguồn là chuỗi hoặc file hữu hạn và marker có thể nằm xa phía sau:

~~~java
String block = scanner.findWithinHorizon("(?s)BEGIN.*?END", 0);
~~~

Chỉ dùng horizon 0 khi việc tìm tới cuối nguồn là chủ đích. Với log stream, socket hoặc input tương tác, tìm không giới hạn có thể tiếp tục chờ input và tiêu thụ lượng dữ liệu lớn. Nên chọn giới hạn hợp lý hoặc đọc theo từng record/dòng.

### 4.2. Horizon không phải timeout

Horizon giới hạn phạm vi ký tự được tìm, không giới hạn thời gian chờ. Khi nguồn input là stream và chưa có đủ dữ liệu để xác định match, Scanner có thể chặn để chờ thêm input hoặc end-of-input. Nếu ứng dụng cần deadline, hãy quản lý timeout ở tầng đọc nguồn; không dùng horizon như timeout theo mili giây.

## 5. skip: bỏ qua mẫu tại vị trí hiện tại

Hai overload:

~~~java
Scanner skip(String pattern);
Scanner skip(Pattern pattern);
~~~

`skip` không tìm kiếm về phía trước. Pattern phải khớp ngay từ vị trí hiện tại của scanner. Nếu khớp, scanner tiến qua phần input đó và trả về chính scanner.

Ví dụ input bắt đầu bằng khoảng trắng và một nhãn cố định:

~~~java
import java.util.Scanner;

Scanner scanner = new Scanner("   key=42");
scanner.skip("\\s*key=");

int value = scanner.nextInt();
System.out.println(value);
scanner.close();
~~~

Pattern `\\s*key=` tiêu thụ khoảng trắng đầu vào và nhãn `key=` tại vị trí hiện tại. Sau đó `nextInt()` đọc số 42.

### 5.1. Khi pattern không khớp

Nếu pattern không khớp tại vị trí hiện tại, `skip` ném `NoSuchElementException` và không tiến scanner. Điều này khác với hai phương thức find vốn trả `null` khi không tìm thấy.

~~~java
try {
    scanner.skip("key=");
    int value = scanner.nextInt();
} catch (java.util.NoSuchElementException e) {
    // Input không có key= tại vị trí hiện tại hoặc không có token tiếp theo.
}
~~~

Đừng dùng `skip("key=")` để tìm nhãn ở vị trí bất kỳ. Nếu nhãn có thể xuất hiện phía sau, dùng `findInLine` hoặc `findWithinHorizon`.

### 5.2. Tránh pattern khớp chuỗi rỗng

Pattern `\\s*` có thể khớp chuỗi rỗng khi vị trí hiện tại không có whitespace. Khi đó `skip` có thể thành công mà không tiến vị trí đọc. Nếu đặt trong vòng lặp, scanner có thể lặp vô hạn.

Hãy bảo đảm pattern của `skip` tiêu thụ ít nhất một ký tự trong mọi trường hợp thành công hoặc kiểm tra điều kiện vòng lặp để luôn có tiến triển.

## 6. Kết hợp ba phương thức trong một parser

Một dòng cấu hình có thể gồm prefix cố định, một giá trị cần tìm theo pattern và phần token phía sau:

~~~java
import java.util.Scanner;

String line = "record: id=USR-17 active=true";
Scanner scanner = new Scanner(line);

scanner.skip("record:\\s*");
String id = scanner.findInLine("id=[A-Z]+-\\d+");
if (id == null) {
    throw new IllegalArgumentException("Missing id");
}

scanner.skip("\\s*");
String activeToken = scanner.next();

System.out.println(id);
System.out.println(activeToken);
scanner.close();
~~~

Trình tự:

1. `skip` bỏ prefix nếu nó nằm đúng đầu input.
2. `findInLine` tìm trường id trong phần còn lại của dòng.
3. Nếu không có id, `findInLine` trả `null` và parser báo input không hợp lệ.
4. `skip("\\s*")` bỏ whitespace ngay tại vị trí mới.
5. `next()` lấy token tiếp theo.

Đây là parser minh họa cho cấu trúc có kiểm soát. Với định dạng phức tạp hoặc cần báo lỗi chính xác theo vị trí, có thể dùng `Pattern`/`Matcher` trực tiếp trên chuỗi hoặc xây dựng parser theo grammar rõ ràng.

## 7. Delimiter và vị trí scanner

`useDelimiter` ảnh hưởng cách các phương thức token như `next()` và `hasNext()` xác định token. Các phương thức find/skip làm việc bằng regex trên input tại vị trí scanner và có mục đích khác với việc đọc token.

~~~java
Scanner scanner = new Scanner("name=Lan;age=30");
scanner.useDelimiter(";");

String first = scanner.next();
String second = scanner.next();
~~~

Ở đây `next()` đọc token theo dấu chấm phẩy. Nếu cần tìm pattern trong phần input hiện tại, dùng find method; nếu cần tiêu thụ prefix tại đúng vị trí, dùng skip. Không giả định việc đổi delimiter sẽ tự biến `skip` thành thao tác tìm token.

Nguyên tắc:

- `findInLine` giới hạn ở dòng hiện tại, bất kể delimiter token đã cấu hình.
- `findWithinHorizon` dùng phạm vi horizon và có thể đi qua newline.
- `skip` kiểm tra ngay tại vị trí hiện tại và không tìm về phía trước.
- Sau khi find/skip thành công, lời gọi token tiếp theo bắt đầu từ vị trí mới.
- Nếu regex có thể khớp chuỗi rỗng, hãy kiểm tra nguy cơ không tiến vị trí.

## 8. Dùng Pattern để tái sử dụng regex

Khi cùng một regex được dùng nhiều lần, có thể biên dịch thành `Pattern`:

~~~java
import java.util.Scanner;
import java.util.regex.Pattern;

Pattern marker = Pattern.compile("BEGIN-[A-Z]{3}-\\d+");
Scanner scanner = new Scanner("prefix BEGIN-ORD-2048 suffix");

String found = scanner.findWithinHorizon(marker, 256);
if (found != null) {
    System.out.println(found);
}
scanner.close();
~~~

Overload nhận `Pattern` giúp tái sử dụng regex đã biên dịch và cấu hình flags như CASE_INSENSITIVE hoặc MULTILINE. Pattern là immutable và có thể chia sẻ; scanner vẫn là đối tượng giữ vị trí đọc riêng cho từng nguồn.

Kết quả trả về vẫn là toàn bộ phần input khớp pattern. Nếu cần capture group, dùng Matcher trên chuỗi trả về hoặc chọn parser khác để lấy group trực tiếp.

## 9. Input dạng stream và quản lý tài nguyên

`Scanner` có thể đọc từ `InputStream`, `Readable`, file hoặc chuỗi. Với nguồn stream:

- Phương thức tìm kiếm có thể phải đọc thêm dữ liệu trước khi xác định có match hay không.
- Horizon hữu hạn giới hạn vùng tìm nhưng không bảo đảm thời gian trả về.
- Horizon 0 có thể tiếp tục tìm tới EOF.
- Nếu nguồn không bao giờ kết thúc và marker không xuất hiện, thao tác tìm không giới hạn có thể chờ rất lâu.

Ví dụ đọc từ file:

~~~java
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Scanner;

public static String findMarker(File file)
        throws FileNotFoundException {
    Scanner scanner = new Scanner(file, "UTF-8");
    try {
        return scanner.findWithinHorizon(
                "BEGIN-[A-Z]+-\\d+",
                8192);
    } finally {
        scanner.close();
    }
}
~~~

Constructor nhận charset name giúp xác định encoding thay vì phụ thuộc charset mặc định của môi trường. Trong Java 5, overload này phù hợp; các constructor dùng `Charset` xuất hiện ở phiên bản Java sau.

Đóng Scanner sẽ đóng nguồn nếu nguồn đó là `Closeable`. Không đóng một Scanner bọc `System.in` nếu phần khác của ứng dụng còn cần đọc standard input. Hãy để component sở hữu nguồn quyết định thời điểm đóng.

## 10. Locale và token số

Nếu sau khi tìm marker cần đọc số theo locale, có thể cấu hình `useLocale`:

~~~java
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("amount=1.234,50");
scanner.useLocale(Locale.GERMANY);
scanner.skip("amount=");
double amount = scanner.nextDouble();
~~~

`useLocale` ảnh hưởng cách Scanner phân tích token số như `nextDouble()`. Nó không thay đổi cú pháp regex mà `findInLine`, `findWithinHorizon` hoặc `skip` sử dụng.

Với dữ liệu tiền tệ cần độ chính xác thập phân, không nên dùng `double` chỉ vì Scanner có `nextDouble()`. Hãy lấy token dạng chuỗi rồi parse bằng `DecimalFormat` với `setParseBigDecimal(true)` hoặc parser phù hợp với grammar và quy tắc rounding của nghiệp vụ.

## 11. Scanner không thread-safe

`Scanner` không an toàn khi nhiều thread cùng thao tác trên một instance. Các phương thức tìm kiếm và token đều thay đổi hoặc phụ thuộc vào vị trí đọc hiện tại.

Không chia sẻ một Scanner giữa nhiều worker rồi để chúng gọi `next()`, `findInLine()` hoặc `skip()` đồng thời. Một thread có thể làm thay đổi vị trí khiến thread khác đọc nhầm phần input.

Các cách thiết kế:

- Một Scanner thuộc sở hữu của một thread đọc.
- Đọc input thành các record độc lập rồi gửi record cho worker xử lý.
- Nếu bắt buộc chia sẻ, đồng bộ toàn bộ chuỗi thao tác đọc trên cùng monitor; cách này tuần tự hóa việc đọc và thường kém rõ ràng hơn single-reader.

## 12. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `findInLine` tìm đến hết input. | Nó chỉ tìm trong phần còn lại của dòng hiện tại. |
| `findWithinHorizon` với horizon 0 là timeout bằng 0. | 0 nghĩa là không giới hạn phạm vi tìm kiếm tới EOF. |
| `skip` tìm mẫu ở vị trí bất kỳ phía trước. | `skip` chỉ khớp ngay tại vị trí hiện tại. |
| Ba phương thức đều trả null khi không match. | Hai find method trả null; `skip` ném `NoSuchElementException`. |
| Find method trả capture group đầu tiên. | Nó trả toàn bộ chuỗi khớp; dùng Matcher để lấy group. |
| `findInLine` có thể tìm qua newline. | Nó dừng ở cuối dòng hiện tại. |
| Horizon giới hạn thời gian chờ. | Horizon giới hạn phạm vi ký tự, không phải thời gian. |
| `skip("\\s*")` luôn tiến scanner. | Pattern có thể khớp chuỗi rỗng và không làm vị trí thay đổi. |
| `useDelimiter` quyết định phạm vi tìm regex. | Delimiter chủ yếu điều khiển token methods; find/skip có quy tắc pattern riêng. |
| Có thể dùng chung Scanner giữa các worker. | Scanner không thread-safe và giữ một vị trí đọc mutable. |

## 13. Bài tập tự kiểm tra

**Câu 1.** `findInLine("id=\\d+")` có tìm được marker ở dòng kế tiếp không?

**Đáp án:** Không. Nó chỉ tìm trong phần còn lại của dòng hiện tại.

**Câu 2.** `findWithinHorizon(pattern, 0)` có nghĩa là gì?

**Đáp án:** Không giới hạn horizon; tìm tới cuối input nếu chưa thấy match.

**Câu 3.** Nếu `findWithinHorizon` không tìm thấy mẫu, vị trí scanner thay đổi không?

**Đáp án:** Không. Phương thức trả null và giữ nguyên vị trí scanner.

**Câu 4.** `skip("header=")` có tìm chuỗi header ở phía sau không?

**Đáp án:** Không. Pattern phải khớp ngay tại vị trí hiện tại; nếu không, phương thức ném `NoSuchElementException`.

**Câu 5.** `findInLine("id=([A-Z]+)")` trả về gì?

**Đáp án:** Toàn bộ chuỗi khớp, gồm cả `id=`; dùng Matcher để lấy nội dung capture group.

**Câu 6.** Horizon có thể dùng thay timeout đọc socket không?

**Đáp án:** Không. Horizon giới hạn phạm vi ký tự; timeout phải được cấu hình ở tầng I/O hoặc tầng điều phối.

**Câu 7.** Vì sao `skip("\\s*")` có thể gây vòng lặp không tiến triển?

**Đáp án:** `\\s*` có thể khớp chuỗi rỗng; scanner thành công nhưng vị trí không đổi.

**Câu 8.** Có nên chia sẻ một Scanner cho nhiều worker?

**Đáp án:** Không. Scanner không thread-safe và các worker sẽ tranh chấp vị trí đọc.

## Ghi nhớ

`findInLine` tìm mẫu trong phần còn lại của dòng hiện tại; `findWithinHorizon` tìm trong số ký tự giới hạn hoặc tới EOF nếu horizon bằng 0; `skip` chỉ tiêu thụ mẫu khớp ngay tại vị trí hiện tại. Hai phương thức find trả `null` và giữ nguyên vị trí khi không tìm thấy, còn skip ném `NoSuchElementException`. Kết quả find là toàn bộ chuỗi khớp, không phải capture group. Horizon không phải timeout; tránh tìm không giới hạn trên stream vô hạn, tránh regex khớp rỗng trong vòng lặp và không chia sẻ Scanner giữa nhiều thread.

### Tài liệu tham khảo

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): findInLine, findWithinHorizon, skip, delimiter, locale và hành vi input.
- [Java SE API — Pattern](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html): cú pháp biểu thức chính quy và flags.
- [Java SE API — Matcher](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Matcher.html): lấy capture group từ chuỗi đã khớp.
