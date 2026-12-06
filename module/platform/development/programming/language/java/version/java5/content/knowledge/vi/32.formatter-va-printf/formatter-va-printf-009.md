# Xuống dòng bằng %n và dấu phần trăm theo nghĩa đen

## 1. Hai ký hiệu đặc biệt trong format string

Formatter của Java có hai conversion không nhận đối số nhưng thường xuất hiện trong thông báo, log và báo cáo:

- **%n** chèn line separator theo nền tảng đang chạy.
- **%%** chèn một ký tự phần trăm literal (%) vào kết quả.

Cả hai đều là format specifier được phân tích bởi Formatter, String.format() và các phương thức printf(). Chúng không phải chuỗi escape của Java và không tiêu thụ phần tử nào trong danh sách đối số.

Ví dụ:

```java
String report = String.format(
        "Hoan tat: %d%%%nTrang thai: OK",
        80
);
```

Kết quả có dạng:

```text
Hoan tat: 80%
Trang thai: OK
```

Trong format string trên:

- %d lấy một đối số số nguyên.
- %% tạo ký tự % và không lấy đối số.
- %n tạo line separator của nền tảng và không lấy đối số.

Đây là API được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại. Module JAVA_VERSION_JAVA5 hệ thống hóa các nền tảng Java 5 còn thiết thực, vì vậy bài này tập trung vào cách dùng portable, quy tắc đối số, lỗi format và kiểm thử trên nhiều hệ điều hành.

Sau bài học, bạn có thể:

1. Dùng %n để tạo dòng mới phù hợp với nền tảng.
2. Phân biệt %n với \n, \r\n và println().
3. Dùng %% để xuất ký tự phần trăm literal.
4. Giải thích vì sao hai conversion này không tiêu thụ đối số.
5. Kết hợp %d, %.2f, %% và %n trong một template.
6. Hiểu flags, width và precision được phép cho từng conversion.
7. Viết test không phụ thuộc line ending của một hệ điều hành cụ thể.
8. Giữ format string cố định khi dữ liệu đầu vào có thể chứa ký tự %.

## 2. %n tạo line separator của nền tảng

%n yêu cầu Formatter chèn line separator theo nền tảng. Đây là lựa chọn phù hợp khi tạo nội dung văn bản dành cho môi trường Java đang chạy, chẳng hạn:

- Báo cáo hiển thị trên console.
- Nội dung log nhiều dòng.
- Thông báo trạng thái.
- Nội dung text file dùng quy ước line ending của hệ điều hành.
- Chuỗi nhiều dòng được tạo từ template định dạng.

Ví dụ:

```java
String message = String.format(
        "User: %s%nStatus: %s%nAttempts: %d",
        "alice",
        "ACTIVE",
        3
);

System.out.print(message);
```

%n được thay bằng line separator tương ứng. Trên nhiều hệ thống Unix-like, line separator là LF (\n); trên Windows thường là CRLF (\r\n). Code không cần tự quyết định hệ điều hành để tạo line ending thông thường.

### 2.1. %n không phải ký tự xuống dòng trong mọi chuỗi Java

%n chỉ được diễn giải khi chuỗi đi qua một API format. Nó không tự biến đổi trong một chuỗi Java thông thường:

```java
System.out.println("First%nSecond");
```

Lệnh trên in literal %n trong nội dung, rồi println() thêm line separator sau toàn bộ chuỗi. Muốn Formatter diễn giải conversion, phải gọi một phương thức format:

```java
System.out.printf("First%nSecond%n");
```

Hoặc:

```java
String text = String.format("First%nSecond");
```

### 2.2. %n không cần đối số

Format string sau hợp lệ dù không truyền argument:

```java
String text = String.format("Header%nBody%nFooter");
```

Không thêm một giá trị giả để dành cho %n. Nó là conversion không tương ứng với argument.

### 2.3. Dùng System.lineSeparator() khi đang ghép chuỗi thông thường

Nếu không dùng Formatter mà cần ghép chuỗi, Java hiện đại cung cấp System.lineSeparator():

```java
String text = "Header"
        + System.lineSeparator()
        + "Body";
```

Chọn %n khi đang viết format string; chọn System.lineSeparator() khi đang xây chuỗi bằng concatenation hoặc StringBuilder. Cả hai đều biểu đạt line separator của môi trường hiện tại.

## 3. Phân biệt %n, \n, \r\n và println

Các cách xuống dòng có semantics khác nhau:

| Cách viết | Ý nghĩa |
| --- | --- |
| %n trong format string | Line separator theo nền tảng |
| \n trong Java string | Một ký tự LF |
| \r trong Java string | Một ký tự CR |
| \r\n trong Java string | Hai ký tự CR rồi LF |
| System.lineSeparator() | Line separator theo nền tảng |
| println() | Ghi nội dung rồi thêm line separator theo nền tảng |

Ví dụ:

```java
System.out.printf("A%nB%n");
System.out.println("A");
System.out.println("B");
```

Hai cách tạo nội dung trên đều sử dụng line separator theo môi trường. Tuy nhiên, printf() hữu ích khi cần kết hợp xuống dòng với conversion khác trong cùng template.

Không nên thay %n bằng \n một cách máy móc nếu mục tiêu là text output theo quy ước nền tảng. Ngược lại, cũng không thay mọi \n trong dữ liệu giao thức bằng %n: giao thức có thể quy định line ending chính xác.

## 4. Khi nào không dùng %n?

Line separator theo nền tảng phù hợp với text dành cho hệ điều hành hiện tại. Nhưng một số định dạng hoặc giao thức quy định line ending cố định.

Ví dụ, một giao thức mạng có thể yêu cầu đúng CRLF (\r\n). Khi đặc tả yêu cầu byte sequence cụ thể, hãy tạo đúng sequence đó thay vì dùng %n, vì line separator của máy chạy có thể khác.

Tương tự:

- Nội dung chuẩn hóa để ký số hoặc băm cần line ending xác định.
- File golden test có thể yêu cầu newline cố định.
- Một định dạng trao đổi có quy tắc line ending riêng phải tuân theo đặc tả.
- Nội dung gửi tới hệ thống ngoài cần giữ encoding và delimiter mà contract quy định.

Quy tắc thực tế: dùng %n cho văn bản trình bày theo môi trường; dùng line ending được đặc tả rõ cho protocol, canonical format và dữ liệu cần byte-for-byte ổn định.

### 4.1. Line separator và encoding là hai vấn đề khác nhau

%n quyết định ký tự phân cách dòng trong chuỗi. Encoding quyết định cách ký tự được chuyển thành byte khi ghi ra file hoặc stream.

String.format() trả về String; nó chưa tự ghi byte ra file. Khi ghi ra ngoài, charset của writer hoặc stream vẫn phải được chọn đúng theo yêu cầu. Đừng cho rằng dùng %n là đã giải quyết encoding.

## 5. %% tạo dấu phần trăm literal

Trong format string, ký tự % mở đầu một format specifier. Muốn in chính ký tự phần trăm, phải viết %%:

```java
String text = String.format("Disk usage: 75%%");
```

Kết quả:

```text
Disk usage: 75%
```

Nếu viết một dấu phần trăm đơn ở cuối template:

```java
String text = String.format("Disk usage: 75%");
```

Formatter sẽ cố phân tích phần sau % thành conversion nhưng không có conversion hợp lệ, vì vậy format string không hợp lệ và một exception thuộc nhóm IllegalFormatException sẽ được ném.

### 5.1. %% không cần argument

%% là conversion không tương ứng với argument. Vì vậy:

```java
String text = String.format("100%% complete");
```

không cần argument.

### 5.2. Phần trăm trong argument không cần escape

Chỉ format string được Formatter phân tích. Dữ liệu được truyền làm argument được chuyển thành nội dung theo conversion tương ứng.

```java
String userValue = "Disk usage: 75%";

String text = String.format("Message: %s%n", userValue);
```

Ký tự % trong userValue được in nguyên dạng bởi %s. Không cần đổi nó thành %%, vì nội dung argument không bị parse lại như một format string thứ hai.

### 5.3. Không format lồng ngoài ý muốn

Ví dụ:

```java
String input = "Progress is 75%n";

String output = String.format("Input: %s", input);
```

output chứa literal 75%n. Formatter chỉ phân tích template "Input: %s"; nó không parse lại chuỗi được thay vào.

Đây là lý do nên truyền dữ liệu như argument thay vì nối dữ liệu vào format template.

## 6. Kết hợp conversion có argument với %% và %n

Một template thường kết hợp dữ liệu, dấu phần trăm và nhiều dòng:

```java
int completed = 18;
int total = 24;
double ratio = completed * 100.0 / total;

String report = String.format(
        "Completed: %d/%d (%.1f%%)%nRemaining: %d",
        completed,
        total,
        ratio,
        total - completed
);
```

Phân tích thứ tự:

| Format specifier | Loại | Lấy argument? |
| --- | --- | --- |
| %d | Số nguyên | Có |
| %d | Số nguyên | Có |
| %.1f | Số thực, một chữ số thập phân | Có |
| %% | Dấu phần trăm literal | Không |
| %n | Line separator | Không |
| %d | Số nguyên | Có |

Chỉ bốn conversion có argument tiêu thụ bốn giá trị đã truyền. %% và %n không làm thay đổi vị trí argument tiếp theo.

### 6.1. Ví dụ dùng printf trực tiếp

```java
System.out.printf(
        "Success rate: %.2f%%%n",
        98.75
);
```

%.2f định dạng số thực với hai chữ số sau dấu thập phân. %% thêm dấu phần trăm. %n xuống dòng. Chỉ có một argument là 98.75.

### 6.2. Ví dụ dùng argument index

Có thể dùng argument index khi cần tham chiếu lại dữ liệu:

```java
String summary = String.format(
        "Value: %1$d%%%nRepeated value: %1$d",
        42
);
```

%1$d tham chiếu argument thứ nhất. %% và %n vẫn không có argument index vì chúng không đại diện cho giá trị đầu vào.

Nếu dùng relative indexing với flag <, cần nhớ flag này chỉ áp dụng cho conversion lấy argument trước đó. Không dùng nó để biến %% hoặc %n thành conversion có argument.

## 7. Quy tắc flags, width và precision

Hai conversion đặc biệt có quy tắc khác nhau:

| Conversion | Argument | Flags | Width | Precision |
| --- | --- | --- | --- | --- |
| %n | Không | Không áp dụng | Không áp dụng | Không áp dụng |
| %% | Không | Chỉ flag - | Có | Không áp dụng |

Với %n, không thêm flags, width hoặc precision. Các dạng như %5n hoặc %.2n không hợp lệ và Formatter ném exception tương ứng.

Với %%, có thể dùng width để đặt độ rộng tối thiểu và flag - để căn trái:

```java
System.out.printf("|%5%|%n");
System.out.printf("|%-5%|%n");
```

Kết quả minh họa:

```text
|    %|
|%    |
```

- %5% căn phải dấu phần trăm trong trường có độ rộng tối thiểu 5.
- %-5% căn trái dấu phần trăm trong trường có độ rộng tối thiểu 5.
- Precision không có ý nghĩa với percent conversion.
- Các flags khác ngoài - không được hỗ trợ cho percent conversion.

Không nhầm %5% với năm dấu phần trăm. Đây là một format specifier có width bằng 5.

## 8. Những exception thường gặp

Formatter kiểm tra cú pháp và tính tương thích của format string khi chạy. Một số lỗi liên quan trực tiếp tới %n và %%:

| Tình huống | Nhóm exception thường gặp |
| --- | --- |
| Dùng % đơn lẻ, không có conversion hợp lệ | UnknownFormatConversionException |
| Đưa width vào %n | IllegalFormatWidthException |
| Đưa precision vào %n | IllegalFormatPrecisionException |
| Đưa flags vào %n | IllegalFormatFlagsException |
| Đưa precision vào %% | IllegalFormatPrecisionException |
| Dùng flag không hỗ trợ với %% | IllegalFormatFlagsException |
| Thiếu argument cho conversion như %s hoặc %d | MissingFormatArgumentException |
| Kiểu argument không phù hợp conversion | IllegalFormatConversionException |

Ví dụ:

```java
String.format("Progress: 80%%"); // Hợp lệ.
String.format("Line one%nLine two"); // Hợp lệ.

String.format("Progress: 80%"); // Format specifier không hoàn chỉnh.
String.format("%5n"); // Width không áp dụng cho %n.
String.format("%.2%"); // Precision không áp dụng cho %%.
```

Không nên bắt mọi IllegalFormatException rồi âm thầm trả về template gốc. Lỗi format thường là lỗi lập trình hoặc lỗi cấu hình template; nên phát hiện sớm bằng test.

## 9. Chọn đúng API: printf, format hay String.format

Các API tiện ích dùng cùng cú pháp Formatter nhưng khác đích xuất:

| API | Kết quả |
| --- | --- |
| System.out.printf(format, args...) | Ghi nội dung đã format ra console và trả về PrintStream |
| PrintStream.format(format, args...) | Ghi nội dung đã format vào stream đó |
| String.format(format, args...) | Tạo và trả về String |
| Formatter.format(format, args...) | Format vào Appendable mà Formatter quản lý |

Ví dụ tạo chuỗi:

```java
String message = String.format(
        "Order: %s%nTotal: %.2f%%",
        "A-102",
        12.5
);
```

Ví dụ ghi trực tiếp:

```java
System.out.printf(
        "Order: %s%nTotal: %.2f%%%n",
        "A-102",
        12.5
);
```

Dùng String.format khi cần giữ chuỗi để truyền tiếp, kiểm thử hoặc ghi vào một đích khác. Dùng printf khi muốn xuất trực tiếp ra PrintStream.

### 9.1. Locale không làm thay đổi ý nghĩa %n và %%

Locale có thể thay đổi cách hiển thị số, dấu thập phân và grouping separator. Nó không thay đổi ý nghĩa của %n hoặc %%.

Nếu log hoặc output máy đọc cần định dạng số ổn định, chỉ định locale rõ ràng:

```java
String line = String.format(
        Locale.ROOT,
        "Rate: %.2f%%%n",
        12.5
);
```

Nếu bỏ locale, Formatter có thể dùng default locale của môi trường. Điều này quan trọng với số liệu; line separator vẫn theo nền tảng.

## 10. Format string nên là template đáng tin cậy

Một format string không chỉ là text; nó là template điều khiển cách Formatter đọc argument. Nếu dữ liệu bên ngoài được nối trực tiếp vào format string, ký tự % trong dữ liệu có thể bị hiểu nhầm là conversion.

Không nên:

```java
String userMessage = readUserMessage();
System.out.printf(userMessage);
```

Nên dùng template cố định và truyền dữ liệu thành argument:

```java
String userMessage = readUserMessage();
System.out.printf("%s%n", userMessage);
```

Trong ví dụ đúng, mọi ký tự trong userMessage, kể cả %n hoặc %%, được in như nội dung của argument %s. Formatter không parse lại dữ liệu đó.

Điều này giúp tránh format lỗi do input có dấu phần trăm, đồng thời giữ quyền kiểm soát format specifier trong code. Với dữ liệu nhạy cảm, vẫn cần chính sách logging riêng; %s không tự che hoặc sanitize nội dung.

## 11. Kiểm thử line ending portable

Test không nên giả định mọi hệ điều hành dùng cùng line ending. Thay vì hard-code \n, hãy so sánh với System.lineSeparator():

```java
String actual = String.format("First%nSecond");

String expected = "First"
        + System.lineSeparator()
        + "Second";

if (!expected.equals(actual)) {
    throw new AssertionError("Unexpected line separator");
}
```

Có thể kiểm tra thêm ký tự phần trăm:

```java
String actual = String.format(
        "Progress: %d%%%nDone",
        75
);

String expected = "Progress: 75%"
        + System.lineSeparator()
        + "Done";

if (!expected.equals(actual)) {
    throw new AssertionError("Unexpected formatted output");
}
```

Hai test này kiểm tra đồng thời:

- %% không tiêu thụ argument và tạo đúng một dấu phần trăm.
- %n tạo line separator theo môi trường.
- Các conversion có argument vẫn nhận đúng vị trí.
- Template không phụ thuộc line ending được hard-code.

### 11.1. Test protocol dùng line ending cố định

Nếu test đang kiểm tra giao thức quy định CRLF, expected phải dùng đúng \r\n theo đặc tả. Không thay expected thành System.lineSeparator(), vì điều đó có thể che lỗi implementation tạo sai byte sequence.

## 12. Ví dụ thực tế: báo cáo tiến độ

Một hàm tạo báo cáo batch:

```java
String buildProgressReport(
        String jobId,
        int completed,
        int total) {

    double percentage = total == 0
            ? 100.0
            : completed * 100.0 / total;

    return String.format(
            Locale.ROOT,
            "Job: %s%nCompleted: %d/%d%nProgress: %.1f%%%n",
            jobId,
            completed,
            total,
            percentage
    );
}
```

Hàm sử dụng:

- %s cho mã job.
- Hai %d cho số lượng.
- %.1f cho phần trăm có một chữ số thập phân.
- %% để in dấu phần trăm.
- %n để xuống dòng theo nền tảng.

Chú ý điều kiện total == 0 được xử lý trước phép chia. Đây là logic nghiệp vụ của ví dụ, không phải chức năng của Formatter.

### 12.1. Ví dụ bảng console đơn giản

```java
System.out.printf(
        "%-12s %8s%n",
        "SERVICE",
        "SUCCESS"
);

System.out.printf(
        "%-12s %7d%%%n",
        "payment",
        99
);
```

Width và căn lề áp dụng cho các conversion dữ liệu. %% tạo dấu phần trăm literal, còn %n chuyển sang dòng tiếp theo.

## 13. Các lỗi thường gặp

| Lỗi/ngộ nhận | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng %n như chuỗi escape của Java | In literal %n nếu không qua Formatter | Gọi format hoặc printf |
| Dùng \n với kỳ vọng portable line ending | Output luôn chứa LF, kể cả môi trường có quy ước khác | Dùng %n cho format string |
| Dùng % đơn để in phần trăm | Format string không hợp lệ | Dùng %% |
| Nghĩ %% tiêu thụ argument | Lệch cách đọc danh sách argument khi review | Nhớ đây là conversion không argument |
| Nghĩ %n tiêu thụ argument | Sai thứ tự argument trong suy luận | %n không nhận argument |
| Dùng %5n hoặc %.2n | Exception vì width/precision không áp dụng | Chỉ dùng %n |
| Dùng flag khác - với %% | Exception vì flag không hỗ trợ | Dùng %% hoặc %-5% khi cần width |
| Escape dấu % trong dữ liệu argument | Biến đổi dữ liệu không cần thiết | Truyền dữ liệu qua %s |
| Nối input vào format string | Input có % có thể làm hỏng template | Giữ template cố định |
| Dùng %n cho protocol yêu cầu CRLF | Line ending có thể sai trên hệ điều hành khác | Ghi đúng CRLF theo đặc tả |
| Test luôn so sánh với \n | Test phụ thuộc môi trường | Dùng System.lineSeparator() cho output portable |
| Nghĩ %n quyết định encoding | Nhầm line separator với charset | Chọn charset riêng khi ghi byte |
| Không chỉ định locale cho số liệu máy đọc | Dấu thập phân/grouping có thể thay đổi | Chỉ định Locale.ROOT hoặc locale theo contract |

## 14. Bài tập tự đánh giá

### Bài 1. Conversion không argument

Format string "A%nB%%" cần bao nhiêu argument?

**Đáp án:** Không cần argument. %n chèn line separator và %% chèn dấu phần trăm literal.

### Bài 2. Kết hợp số và phần trăm

Với String.format("Progress: %d%%", 75), kết quả là gì?

**Đáp án:** Progress: 75%. Chỉ %d tiêu thụ argument 75.

### Bài 3. Dấu phần trăm trong dữ liệu

Giá trị argument là chuỗi "75%". Có cần đổi thành "75%%" trước khi truyền cho %s không?

**Đáp án:** Không. Argument được format bằng %s không bị parse lại; dấu phần trăm được giữ nguyên.

### Bài 4. Line separator

Vì sao String.format("A%nB") portable hơn "A\nB" khi tạo text theo môi trường?

**Đáp án:** %n dùng line separator của nền tảng; \n luôn là ký tự LF.

### Bài 5. Protocol cố định

Một protocol yêu cầu CRLF. Có nên dùng %n để tạo delimiter không?

**Đáp án:** Không. Dùng đúng \r\n theo đặc tả để byte sequence không phụ thuộc hệ điều hành.

### Bài 6. Width của percent conversion

%5% và %-5% khác nhau thế nào?

**Đáp án:** Cả hai tạo một dấu phần trăm trong trường width tối thiểu 5; dạng đầu căn phải, dạng sau căn trái.

### Bài 7. Width của line separator

%5n có hợp lệ không?

**Đáp án:** Không. Width không áp dụng cho line separator conversion.

### Bài 8. Dữ liệu có %n

Một input chứa literal "ready%nnow" được truyền vào String.format("Input: %s", input). Kết quả có bị xuống dòng không?

**Đáp án:** Không. %n bên trong argument chỉ là dữ liệu; Formatter chỉ phân tích format string bên ngoài.

### Bài 9. Test line ending

Test chuỗi có %n nên xây expected như thế nào trên nhiều hệ điều hành?

**Đáp án:** Ghép các dòng bằng System.lineSeparator() hoặc tạo expected bằng cùng một quy tắc line ending theo môi trường.

## 15. Checklist sử dụng trong production

1. Format string có phải template do ứng dụng kiểm soát không?
2. Mỗi dấu phần trăm literal trong template đã viết thành %% chưa?
3. Các conversion %n và %% đã được tính là không tiêu thụ argument chưa?
4. Có dùng %n cho văn bản theo line ending của nền tảng không?
5. Có dùng line ending cố định khi protocol hoặc canonical format yêu cầu không?
6. Có tránh width, flags và precision không hợp lệ cho %n không?
7. Nếu cần căn lề dấu %, chỉ dùng width và flag - hợp lệ chưa?
8. Dữ liệu đầu vào có được truyền qua %s thay vì nối vào template không?
9. Locale có được chỉ định nếu định dạng số phải ổn định không?
10. Test có tránh hard-code \n khi kỳ vọng line separator theo môi trường không?
11. Charset có được cấu hình riêng khi ghi file hoặc gửi byte không?
12. Các format template quan trọng có test cho argument count và output chính xác không?

## 16. Tài liệu tham khảo

- [Java SE 25 API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): cú pháp format specifier, percent conversion, line separator conversion, flags, width, precision và exception.
- [Java SE 25 API — String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...)): tạo chuỗi bằng format string.
- [Java SE 25 API — PrintStream.printf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html#printf(java.lang.String,java.lang.Object...)): xuất nội dung theo cú pháp Formatter.
- [Java SE 25 API — System.lineSeparator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#lineSeparator()): line separator của hệ điều hành.
- [Java SE 25 API — IllegalFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html): nhóm exception khi format string hoặc argument không hợp lệ.

**Ghi nhớ:** %n tạo line separator theo nền tảng; %% tạo một dấu phần trăm literal. Cả hai không tiêu thụ argument. Dùng %n cho text trình bày theo môi trường, dùng line ending cố định khi đặc tả giao thức yêu cầu, và luôn giữ format template đáng tin cậy để dữ liệu có dấu % được in như dữ liệu thay vì bị diễn giải thành conversion.
