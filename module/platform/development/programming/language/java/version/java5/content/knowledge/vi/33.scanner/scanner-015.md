# Giới hạn hiệu năng và giới hạn dùng Scanner làm bộ phân tích định dạng phức tạp

## 1. Scanner phù hợp với loại công việc nào?

Scanner là API tiện lợi để đọc input thành token và chuyển token thành kiểu dữ liệu như int, long, double hoặc BigDecimal. Nó phù hợp với:

- Input tương tác từ console.
- File nhỏ hoặc vừa có cấu trúc token đơn giản.
- Công cụ dòng lệnh và tiện ích nội bộ.
- Bài toán cần kiểm tra token theo kiểu dữ liệu ngay khi đọc.
- Dữ liệu có delimiter đơn giản và quy tắc locale rõ ràng.

Scanner không phải lựa chọn mặc định cho mọi luồng dữ liệu. Khi xử lý hàng triệu record, giao thức có grammar phức tạp hoặc dữ liệu cần streaming throughput cao, cần cân nhắc chi phí tokenization, regex và conversion.

Bài học này phân định hai giới hạn: chi phí xử lý của Scanner và giới hạn ngữ nghĩa khi dùng delimiter/token API để phân tích một định dạng có cấu trúc. Các API Scanner được giới thiệu từ Java 5 vẫn còn hữu ích; phần lựa chọn thay thế tập trung vào API và thư viện hiện hành.

## 2. Scanner thực hiện nhiều bước cho mỗi token

Một lời gọi đọc token thường phải thực hiện nhiều công việc:

1. Đọc thêm dữ liệu từ nguồn khi buffer chưa đủ.
2. Xác định ranh giới token theo delimiter pattern.
3. Tìm token kế tiếp.
4. Kiểm tra token có phù hợp conversion được yêu cầu hay không.
5. Chuyển token thành kiểu đích như int, double hoặc BigDecimal.

Scanner hỗ trợ delimiter bằng regular expression và các phép kiểm tra token cũng dựa trên pattern. Sự tiện lợi này có chi phí so với vòng đọc ký tự hoặc đọc dòng đơn giản.

Không nên hiểu điều này thành Scanner luôn chậm trong mọi trường hợp. Với input nhỏ, dễ đọc và không nằm trên đường nóng, chi phí thường không đáng kể so với lợi ích code rõ ràng. Hiệu năng phải được đo trên workload thực tế.

## 3. Những yếu tố ảnh hưởng đến hiệu năng

Chi phí thực tế phụ thuộc vào nhiều yếu tố:

| Yếu tố | Ảnh hưởng có thể có |
| --- | --- |
| Số lượng token | Nhiều token làm tăng số lần tìm delimiter và chuyển đổi |
| Độ dài token | Token dài cần đọc và xử lý nhiều ký tự hơn |
| Delimiter regex | Pattern phức tạp làm tăng chi phí matching |
| Kiểm tra kiểu | hasNextInt/hasNextDouble và conversion phải xác định token có hợp lệ |
| Locale | Phân tích số theo locale có thêm quy tắc dấu thập phân và grouping |
| Kiểu số | BigDecimal/BigInteger cần tạo object và xử lý số lớn |
| Nguồn input | File, network, String hoặc Reader có đặc điểm I/O khác nhau |
| Cách tiêu thụ | Nhiều lần kiểm tra, đọc, đổi cấu hình hoặc tạo Scanner liên tục có thể thêm overhead |

Đây là các yếu tố để thiết kế benchmark, không phải công thức dự đoán tốc độ. Tối ưu một yếu tố trong khi thay đổi nguồn input, kích thước record hoặc cách parse có thể làm kết quả so sánh sai lệch.

## 4. Vì sao regex delimiter có chi phí?

Mặc định Scanner chia token theo whitespace. Khi gọi useDelimiter, ứng dụng có thể cung cấp một regular expression khác. Mỗi ranh giới token cần được xác định theo pattern đó.

Ví dụ delimiter đơn giản:

~~~java
Scanner scanner = new Scanner("red,green,blue");
scanner.useDelimiter(",");

while (scanner.hasNext()) {
    System.out.println(scanner.next());
}
~~~

Delimiter dấu phẩy ở đây đơn giản. Nhưng nếu delimiter chứa nhiều nhánh, lookaround hoặc quantifier phức tạp, việc matching có thể tốn thêm CPU và khó dự đoán.

Không dùng regex phức tạp để mô phỏng cả grammar của một định dạng. Regex có thể phù hợp cho token đơn giản; grammar lồng nhau hoặc có trạng thái cần parser có cấu trúc rõ ràng.

## 5. Không tạo Scanner mới cho từng token

Tạo Scanner cho mỗi token làm mất lợi ích buffering và lặp lại việc khởi tạo cấu hình, pattern cùng trạng thái đọc.

Không nên:

~~~java
for (String token : tokens) {
    Scanner scanner = new Scanner(token);
    int value = scanner.nextInt();
    process(value);
    scanner.close();
}
~~~

Nếu dữ liệu đã được tách thành token, dùng parser trực tiếp cho kiểu mong muốn:

~~~java
for (String token : tokens) {
    int value = Integer.parseInt(token);
    process(value);
}
~~~

Nếu cần phân tích một nguồn input liên tục, tạo một Scanner cho nguồn đó và tái sử dụng trong phạm vi đọc. Vẫn phải quản lý vòng đời Scanner và nguồn underlying đúng quyền sở hữu.

## 6. BufferedReader phù hợp khi cần đọc dòng với overhead thấp hơn

Nếu định dạng là mỗi record một dòng và ứng dụng tự xử lý các trường, BufferedReader thường là lựa chọn gọn và hiệu quả hơn Scanner.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("records.txt");

try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;

    while ((line = reader.readLine()) != null) {
        processLine(line);
    }
}
~~~

Ví dụ dùng Path.of và Files.newBufferedReader với charset tường minh, cần JDK 11+ cho Path.of. Files.newBufferedReader(Path, Charset) có từ Java 7.

BufferedReader đọc dòng và không tự phân tích token số. Ứng dụng có thể dùng parser chuyên biệt hoặc chuyển từng trường bằng Integer.parseInt, Long.parseLong hay BigDecimal.

Không nên chuyển sang BufferedReader chỉ vì nghe nói nó nhanh hơn. Nếu input nhỏ và logic token đơn giản, Scanner có thể dễ đọc hơn và đủ nhanh.

## 7. Tách dòng và parse trường đơn giản

Với định dạng nội bộ đơn giản, không có quote, escape hoặc delimiter xuất hiện trong nội dung trường, có thể đọc dòng rồi tách theo delimiter đã quy định.

~~~java
import java.math.BigDecimal;

String line = "42|An|125.50";
String[] fields = line.split("\\|", -1);

if (fields.length != 3) {
    throw new IllegalArgumentException("Invalid record");
}

int id = Integer.parseInt(fields[0]);
String name = fields[1];
BigDecimal amount = new BigDecimal(fields[2]);
~~~

Tham số limit âm giúp giữ lại các trường rỗng ở cuối dòng. Ví dụ "42|An|" vẫn có ba trường, trong đó trường cuối là chuỗi rỗng.

Cách này chỉ phù hợp khi delimiter không được phép xuất hiện trong trường hoặc có quy tắc escaping rất đơn giản đã được xác định. String.split cũng dùng regex; với dữ liệu rất lớn hoặc grammar phức tạp, hãy chọn parser phù hợp thay vì mặc định split là tối ưu.

## 8. Delimiter không phải grammar parser

Delimiter chỉ mô tả nơi tách token. Một định dạng phức tạp còn có thể có:

- Dấu phân cách nằm bên trong trường được quote.
- Escape sequence để biểu diễn quote hoặc ký tự đặc biệt.
- Trường có thể chứa newline.
- Cấu trúc lồng nhau như object, array hoặc biểu thức.
- Quy tắc thứ tự, kiểu, cardinality và validation giữa các trường.

Scanner không tự hiểu các quy tắc đó. Nếu delimiter là dấu phẩy, nó sẽ không tự biết dấu phẩy trong chuỗi quote là nội dung hay ranh giới trường.

Ví dụ CSV:

~~~text
id,name,note
1,An,"works in Hanoi, Viet Nam"
2,Binh,"said ""hello"""
~~~

Tách mọi dòng bằng dấu phẩy sẽ làm record thứ nhất có thêm trường giả và không xử lý đúng dấu quote escape ở record thứ hai. Cần parser CSV hiểu quoting và escaping theo dialect được chọn.

## 9. Ví dụ vì sao Scanner không đủ cho CSV có quote

Đoạn sau minh họa cách tiếp cận sai:

~~~java
String line = "1,An,\"works in Hanoi, Viet Nam\"";
String[] fields = line.split(",");
~~~

Kết quả split có nhiều phần hơn ba trường mong đợi vì dấu phẩy trong trường note bị xem là delimiter.

Dùng Scanner với useDelimiter(",") cũng có cùng giới hạn ngữ nghĩa. Thay regex delimiter bằng một regex phức tạp để đoán quote không tạo thành parser CSV đầy đủ; nó dễ sai với escaped quote, newline trong trường và các dialect khác nhau.

Với CSV thực tế, dùng thư viện parser CSV đang được duy trì, cấu hình đúng dialect, quote, escape và charset. Chỉ tự viết parser khi grammar nhỏ, được đặc tả đầy đủ và có bộ kiểm thử bao phủ trường hợp biên.

## 10. Định dạng lồng nhau cần parser theo grammar

JSON, XML, biểu thức lồng ngoặc hoặc ngôn ngữ cấu hình có cấu trúc lồng nhau. Một delimiter phẳng không đủ để xác định ranh giới của mọi giá trị.

Ví dụ JSON:

~~~json
{
  "user": {
    "name": "An",
    "roles": ["reader", "reviewer"]
  },
  "active": true
}
~~~

Một dấu phẩy trong JSON có thể ngăn cách phần tử array, thuộc tính object hoặc nằm trong string. Dấu ngoặc đóng còn phụ thuộc nesting depth. Scanner có thể lấy token hoặc đọc từng dòng, nhưng không tự xác thực cấu trúc JSON.

Dùng parser JSON hiện hành cho JSON, parser XML cho XML và parser theo grammar cho ngôn ngữ riêng. Parser cần xử lý cú pháp, escaping, nesting, lỗi và vị trí lỗi theo đặc tả.

## 11. Regex phức tạp có thể tạo chi phí khó dự đoán

Một số regular expression có thể có backtracking lớn khi input không khớp gần cuối pattern. Nếu delimiter hoặc token pattern được xây dựng từ input không tin cậy, một chuỗi được tạo có chủ đích có thể khiến matching mất thời gian đáng kể.

Nguyên tắc an toàn:

- Ưu tiên delimiter đơn giản và dễ chứng minh.
- Tránh các nhóm lặp lồng nhau hoặc nhánh mơ hồ không cần thiết.
- Không ghép trực tiếp chuỗi người dùng vào regex nếu chưa quote/validate.
- Giới hạn kích thước record ở tầng đọc trước khi chạy pattern phức tạp.
- Dùng parser có giới hạn tài nguyên khi grammar phức tạp hoặc input không tin cậy.

Không phải mọi regex đều có vấn đề backtracking. Hãy đánh giá pattern cụ thể và kiểm thử với input lớn, input sai và input gần khớp.

## 12. Locale và numeric conversion cũng có chi phí

Scanner có thể phân tích số theo locale qua useLocale. Việc nhận diện dấu thập phân, grouping và token số phức tạp hơn việc parse một số nguyên theo cú pháp cố định.

Với giao thức máy đọc có decimal canonical, xác định grammar cố định, chẳng hạn dấu chấm làm dấu thập phân và không cho grouping. Sau khi validate token, dùng BigDecimal(String) nếu cần độ chính xác thập phân.

~~~java
String token = "12345.67";

if (!token.matches("-?\\d+(\\.\\d+)?")) {
    throw new IllegalArgumentException("Invalid decimal");
}

BigDecimal amount = new BigDecimal(token);
~~~

Regex trên chỉ là grammar minh họa đơn giản; nó không hỗ trợ exponent, dấu cộng đầu, khoảng trắng hoặc mọi dạng decimal. Điều chỉnh theo schema thực tế. Nếu input là dữ liệu người dùng theo locale, dùng NumberFormat/DecimalFormat phù hợp và kiểm tra đã parse hết token, không đoán locale.

Không dùng double cho số tiền hoặc dữ liệu thập phân cần độ chính xác chính xác theo chữ số thập phân.

## 13. BigDecimal và số lớn không miễn phí

BigDecimal và BigInteger giữ độ chính xác tùy ý trong giới hạn bộ nhớ, nhưng thường cần tạo object và xử lý nhiều chữ số hơn kiểu primitive.

Chọn kiểu theo hợp đồng dữ liệu:

| Dữ liệu | Kiểu thường phù hợp |
| --- | --- |
| Bộ đếm nhỏ, giá trị nằm trong int | int |
| Giá trị nguyên lớn hơn int nhưng nằm trong long | long |
| Số nguyên vượt phạm vi long | BigInteger |
| Decimal cần kiểm soát scale/rounding | BigDecimal |
| Đo đạc khoa học chấp nhận sai số nhị phân | double |

Đừng parse tất cả thành BigDecimal chỉ vì muốn “chính xác” nếu nghiệp vụ không cần độ chính xác decimal. Ngược lại, đừng chọn double chỉ vì nó tiện khi số tiền cần scale và rounding được kiểm soát.

Chi phí kiểu số phải được cân nhắc cùng yêu cầu correctness; không được hy sinh ý nghĩa dữ liệu để đạt một benchmark ngắn hạn.

## 14. hasNext rồi next có mục đích, nhưng không nên lạm dụng

Scanner có các cặp phương thức như hasNextInt()/nextInt() và hasNext(Pattern)/next(Pattern). Kiểm tra trước hữu ích khi input không đồng nhất và ứng dụng cần chọn nhánh xử lý.

~~~java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        process(scanner.nextInt());
    } else {
        String invalid = scanner.next();
        reportInvalid(invalid);
    }
}
~~~

Nếu schema đảm bảo mọi token đều là số nguyên hợp lệ, có thể đọc trực tiếp bằng nextInt() và xử lý InputMismatchException tại ranh giới record thích hợp. Nếu input không tin cậy, kiểm tra trước giúp xử lý lỗi mà không làm vòng lặp mắc kẹt ở token chưa tiêu thụ.

Không gọi nhiều phép hasNext khác nhau trên cùng token một cách dư thừa. Mỗi lần kiểm tra có thể cần xét lại token và pattern tương ứng. Chọn đúng một validation phù hợp với quyết định cần đưa ra.

## 15. Token sai không tự bị bỏ qua

Khi nextInt() gặp token không thể phân tích, Scanner ném InputMismatchException và token không hợp lệ vẫn còn ở đầu input. Nếu bắt exception rồi lặp lại nextInt() mà không tiêu thụ hoặc xử lý token đó, chương trình có thể gặp cùng lỗi vô hạn.

~~~java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        process(value);
    } else {
        String token = scanner.next();
        reportInvalid(token);
    }
}
~~~

Trong parser theo record, thường tốt hơn khi đọc một record hoàn chỉnh, validate toàn bộ trường và trả lỗi có số dòng/field cụ thể. Không để một token lỗi làm lệch toàn bộ trạng thái đọc mà không có recovery strategy.

## 16. Scanner không phải lựa chọn cho mọi luồng streaming

Scanner có thể đọc từ Reader, InputStream, File hoặc các nguồn khác. Nó không có nghĩa vụ lưu toàn bộ nguồn input trong bộ nhớ, nhưng vẫn quản lý buffer và tokenization nội bộ. Token cực dài hoặc pattern phức tạp có thể làm tăng nhu cầu bộ nhớ và CPU.

Với luồng dữ liệu liên tục hoặc record lớn:

- Đọc theo chunk hoặc theo dòng với API buffered phù hợp.
- Tránh giữ cả file lớn trong một String nếu không cần.
- Parse và xử lý từng record rồi giải phóng tham chiếu khi xong.
- Đặt giới hạn kích thước record/token ở tầng đọc.
- Có chính sách xử lý record sai mà không làm mất đồng bộ toàn luồng.
- Dùng parser streaming nếu định dạng có cấu trúc lớn.

Đối với JSON lớn, parser streaming có thể tránh tạo toàn bộ cây object trong bộ nhớ. Với CSV lớn, parser streaming có thể phát từng record cho consumer.

## 17. Xử lý lỗi I/O và quản lý tài nguyên

Scanner có phương thức ioException() để lấy IOException gần nhất phát sinh từ underlying Readable. Scanner không luôn ném trực tiếp IOException từ thao tác đọc; nếu ứng dụng cần phân biệt EOF bình thường với lỗi nguồn, hãy kiểm tra ioException() sau quá trình quét.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;

Path path = Path.of("records.txt"); // Path.of cần JDK 11+

try (Scanner scanner = new Scanner(
        Files.newBufferedReader(path, StandardCharsets.UTF_8))) {
    while (scanner.hasNextLine()) {
        processLine(scanner.nextLine());
    }

    IOException failure = scanner.ioException();
    if (failure != null) {
        throw failure;
    }
}
~~~

Ví dụ cần import IOException, Files, StandardCharsets, Path và Scanner. Scanner đóng nguồn underlying khi đóng Scanner. Chỉ để Scanner sở hữu và đóng Reader nếu quyền sở hữu nguồn thuộc phạm vi phương thức.

Với input console dùng chung như System.in, tránh đóng Scanner trong một helper nếu phần khác của ứng dụng còn cần đọc từ cùng nguồn.

## 18. Scanner không thread-safe

Không chia sẻ một Scanner cho nhiều thread đọc đồng thời nếu không có external synchronization. Các thread có thể cạnh tranh tiêu thụ token và làm thay đổi cấu hình locale/delimiter/radix ngoài dự kiến.

Thiết kế phù hợp hơn:

- Một thread sở hữu nguồn input và Scanner.
- Thread đọc chuyển record đã tách cho worker qua BlockingQueue.
- Worker xử lý record độc lập.
- Nếu buộc phải dùng chung Scanner, khóa toàn bộ chuỗi kiểm tra và đọc; không chỉ khóa riêng một lời gọi.

Không dùng một Scanner chung như nguồn phân phối token cho worker pool. Tách ranh giới đọc và xử lý giúp kiểm soát thứ tự, backpressure và lỗi rõ ràng hơn.

## 19. Khi nào dùng Scanner, khi nào chọn parser khác?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Input console hoặc file nhỏ, token đơn giản | Scanner | Code gọn, có locale và typed token |
| File lớn, mỗi record một dòng | BufferedReader hoặc API streaming | Kiểm soát vòng đọc và parse từng record |
| Dòng có delimiter đơn giản, không quote/escape | BufferedReader + parser trường đơn giản | Tách rõ I/O và validation |
| CSV có quote, escape hoặc newline trong field | Thư viện CSV parser | Hiểu đúng grammar CSV/dialect |
| JSON hoặc XML | Parser JSON/XML chuyên dụng | Hỗ trợ nesting, escaping và schema/structure |
| Giao thức có grammar riêng | Lexer/parser theo grammar | Có trạng thái, precedence và error location |
| Numeric input theo locale | Scanner với locale hoặc NumberFormat | Dùng quy ước locale có chủ đích |
| Decimal canonical trong giao thức | Validate token + BigDecimal(String) | Không phụ thuộc locale môi trường |

Không có một API thắng trong mọi trường hợp. Chọn abstraction theo grammar, kích thước input, yêu cầu latency, khả năng phục hồi lỗi và độ dễ bảo trì.

## 20. Đo hiệu năng đúng cách

Nếu Scanner nằm trên đường nóng, hãy đo trước khi thay thế. Benchmark nên phản ánh:

- Cùng một input và cùng một kết quả parse.
- Cùng charset, locale, delimiter và quy tắc validation.
- Record ngắn, dài, hợp lệ và không hợp lệ theo phân bố thực tế.
- Warmup và nhiều lần đo để tránh kết luận từ một lượt chạy.
- Allocation và garbage collection, không chỉ thời gian tổng.
- Mức đồng thời và loại nguồn input giống môi trường sử dụng.

JMH là framework benchmark JVM phổ biến, phù hợp hơn vòng lặp đo thời gian tự viết vì hỗ trợ warmup, fork và kiểm soát một số sai lệch benchmark. Không so sánh Scanner đọc file với parser đọc String rồi kết luận parser nào nhanh hơn; phải giữ điều kiện tương đương.

Benchmark chỉ giúp trả lời câu hỏi của workload được đo. Nếu thay đổi JDK, locale, dữ liệu hoặc pattern, hãy đo lại.

## 21. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng Scanner cho hàng triệu token mà không đo | Có thể tạo overhead không cần thiết | Benchmark và cân nhắc buffered reader/parser streaming |
| Tạo Scanner mới cho mỗi token | Lặp lại khởi tạo và cấu hình | Tái sử dụng một Scanner cho một nguồn |
| Dùng delimiter regex để parse CSV có quote | Tách sai trường chứa delimiter | Dùng CSV parser theo dialect |
| Dùng Scanner để parse JSON/XML lồng nhau | Không xác thực nesting và escaping | Dùng parser định dạng chuyên dụng |
| Viết regex delimiter quá phức tạp | Khó bảo trì và có thể tốn CPU | Đơn giản hóa hoặc dùng parser theo grammar |
| Dùng String.split như parser CSV đầy đủ | Không xử lý quote, escape và multiline | Chỉ dùng cho delimiter đơn giản đã quy định |
| Dùng double cho decimal nghiệp vụ | Có thể có sai số nhị phân | Dùng BigDecimal theo hợp đồng dữ liệu |
| Bỏ qua locale của nguồn | Dấu thập phân/grouping bị hiểu sai | Đặt locale hoặc schema tường minh |
| Bắt InputMismatchException rồi đọc lại cùng token | Có thể lặp vô hạn | Tiêu thụ token lỗi hoặc dừng record |
| Không kiểm tra ioException() | Có thể nhầm lỗi I/O với EOF | Kiểm tra lỗi nguồn sau khi quét |
| Dùng Scanner chung nhiều thread | Token và cấu hình cạnh tranh | Một thread sở hữu Scanner, phân phối record qua queue |
| Benchmark không tương đương | Kết luận hiệu năng sai | Giữ cùng input, conversion, charset và warmup |

## 22. Bài tập thực hành

**Bài tập 1 — So sánh Scanner và BufferedReader.** Đọc cùng một file gồm các dòng số nguyên bằng Scanner và BufferedReader kết hợp Integer.parseInt. Bảo đảm hai phiên bản xử lý cùng dữ liệu và cùng quy tắc lỗi; đo bằng JMH hoặc quy trình benchmark có warmup.

**Bài tập 2 — Delimiter đơn giản.** Đọc record phân tách bằng dấu pipe, trong đó pipe không xuất hiện trong nội dung field. So sánh Scanner.useDelimiter với BufferedReader và String.split. Giải thích vì sao kết quả không áp dụng cho CSV có quote.

**Bài tập 3 — CSV có quote.** Thử record chứa dấu phẩy trong trường quote và quote escape. Chứng minh split hoặc Scanner delimiter comma không đủ, sau đó xử lý bằng CSV parser được duy trì.

**Bài tập 4 — Regex không tin cậy.** Tạo pattern delimiter đơn giản và pattern có backtracking đáng kể. Kiểm thử input hợp lệ, không hợp lệ và gần khớp; ghi nhận thời gian và giới hạn kích thước input.

**Bài tập 5 — Numeric parsing.** So sánh nextDouble, nextBigDecimal và parse primitive sau khi đọc dòng. Chọn kiểu theo yêu cầu độ chính xác, locale và allocation.

**Bài tập 6 — Error recovery.** Cho input có token sai giữa các token hợp lệ. Viết vòng lặp không mắc kẹt ở token lỗi và báo được record/field sai.

**Bài tập 7 — Streaming.** Xử lý file lớn theo từng dòng bằng BufferedReader. Không giữ toàn bộ record đã xử lý trong collection; theo dõi memory footprint và chính sách backpressure nếu chuyển record sang worker.

**Bài tập 8 — Chọn parser.** Với input console, CSV, JSON, decimal canonical và grammar lồng nhau, chọn Scanner, BufferedReader, NumberFormat/BigDecimal hoặc parser chuyên dụng. Nêu lý do dựa trên grammar và lifecycle.

## 23. Ghi nhớ

- Scanner tiện cho input nhỏ/vừa, token đơn giản và cần chuyển kiểu trực tiếp; không mặc định là lựa chọn tốt nhất cho throughput cao.
- Chi phí phụ thuộc số token, độ dài token, regex delimiter, locale, kiểu số và nguồn input; cần đo bằng workload tương đương.
- Scanner dùng delimiter/token matching, không phải parser grammar tổng quát.
- Regex delimiter và String.split không tự xử lý CSV quoting, escape, multiline hoặc cấu trúc lồng nhau.
- Dùng BufferedReader khi cần đọc dòng và tự kiểm soát parse; dùng parser CSV/JSON/XML hoặc parser theo grammar cho định dạng phức tạp.
- Dùng BigDecimal cho decimal cần chính xác; dùng primitive khi miền giá trị và semantics cho phép.
- hasNext hữu ích khi cần nhánh validation; token sai vẫn còn trong input cho đến khi được tiêu thụ.
- Kiểm tra ioException() khi cần phân biệt lỗi đọc underlying source với EOF; quản lý charset và đóng nguồn đúng quyền sở hữu.
- Scanner không thread-safe; ưu tiên một thread sở hữu input rồi chuyển record đã tách qua queue.
- Benchmark bằng dữ liệu, charset, locale, conversion và warmup tương đương; tối ưu theo số đo và yêu cầu correctness.

