# So khớp toàn bộ, tìm đoạn khớp và trích xuất nhóm

Biểu thức chính quy (regular expression, regex) mô tả một mẫu ký tự cần nhận diện. Nhưng cùng một mẫu có thể được dùng theo nhiều mục đích: xác nhận toàn bộ chuỗi có đúng định dạng hay không, tìm một đoạn xuất hiện bên trong văn bản, hoặc lấy riêng các phần có ý nghĩa từ đoạn đã khớp.

Trong Java, ba thao tác thường gặp của Matcher là:

- **matches():** yêu cầu toàn bộ vùng đang xét khớp với mẫu.
- **find():** tìm một đoạn con khớp với mẫu; có thể gọi nhiều lần để tìm các đoạn tiếp theo.
- **lookingAt():** yêu cầu một đoạn khớp bắt đầu ngay tại đầu vùng đang xét.

Sau khi có kết quả, các nhóm bắt (capturing groups) cho phép trích xuất từng thành phần như mã, ngày, trạng thái hoặc giá trị. Chọn sai thao tác so khớp là nguyên nhân phổ biến khiến chương trình chấp nhận chuỗi không hợp lệ, bỏ sót dữ liệu hoặc trích xuất nhầm trường.

## 1. Ba cách so khớp có ý nghĩa khác nhau

Giả sử mẫu là một mã đơn hàng gồm tiền tố ORD- và sáu chữ số:

~~~java
Pattern pattern = Pattern.compile("ORD-\\d{6}");
~~~

Với cùng mẫu và các đầu vào khác nhau:

| Đầu vào | matches() | find() | lookingAt() |
|---|---:|---:|---:|
| ORD-123456 | true | true | true |
| Mã ORD-123456 đã tạo | false | true | false |
| ORD-123456-OLD | false | true | true |
| XORD-123456 | false | true | false |
| ORD-123 | false | false | false |

Lý do:

- matches() yêu cầu toàn bộ đầu vào trong vùng đang xét là mã đơn hàng.
- find() chỉ cần tìm thấy một đoạn con khớp ở bất kỳ vị trí nào.
- lookingAt() chỉ tìm từ đầu vùng; phần còn lại phía sau đoạn khớp có thể tồn tại.

Ví dụ Java:

~~~java
String input = "Mã ORD-123456 đã tạo";
Pattern pattern = Pattern.compile("ORD-\\d{6}");

boolean whole = pattern.matcher(input).matches(); // false
boolean found = pattern.matcher(input).find();     // true
~~~

Trong thực tế, hãy tạo Matcher riêng cho từng phép thử hoặc gọi reset() khi muốn bắt đầu lại. Matcher là đối tượng có trạng thái: các lần gọi find() tiếp theo tiếp tục tìm từ vị trí sau lần khớp trước.

### matches(): kiểm tra toàn bộ đầu vào

matches() phù hợp khi cần xác nhận một giá trị chỉ chứa nội dung đúng mẫu, ví dụ mã định danh, mã bưu chính, chuỗi ngày theo một định dạng hoặc một token cấu hình.

~~~java
Pattern codePattern = Pattern.compile("ORD-\\d{6}");

boolean valid = codePattern.matcher("ORD-123456").matches();
// true

boolean invalid = codePattern.matcher("prefix-ORD-123456").matches();
// false
~~~

matches() không yêu cầu phải thêm dấu neo đầu và cuối chỉ để buộc khớp toàn bộ. Bản thân phương thức đã yêu cầu toàn bộ vùng matcher khớp. Dùng mẫu có phần tùy chọn hoặc toán tử lặp cho phép chuỗi rỗng vẫn có thể khiến matches() trả true với đầu vào rỗng; cần kiểm tra ngữ nghĩa mẫu.

### find(): tìm một đoạn con trong văn bản

find() phù hợp khi cần quét log, email, văn bản hoặc nội dung có cấu trúc lỏng để lấy các đoạn có dạng nhất định.

~~~java
Pattern codePattern = Pattern.compile("ORD-\\d{6}");
Matcher matcher = codePattern.matcher(
    "Đơn ORD-123456 đã tạo; đơn ORD-987654 đang giao"
);

while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

Kết quả gồm hai mã đơn hàng. Mỗi lần find() thành công, Matcher cập nhật vùng khớp hiện tại; lần tiếp theo tiếp tục tìm sau vùng đó. Nếu không còn đoạn phù hợp, find() trả false.

find() có thể tìm cả những đoạn khớp không chồng lấn. Nó không tự tìm mọi tổ hợp chồng lấn có thể có. Nếu bài toán cần các vị trí chồng lấn, phải thiết kế cách dịch chuyển vị trí tìm kiếm phù hợp.

### lookingAt(): kiểm tra tiền tố

lookingAt() phù hợp khi muốn biết văn bản có bắt đầu bằng một token hay cấu trúc cụ thể không, nhưng phần sau vẫn được phép chứa nội dung khác.

~~~java
Pattern header = Pattern.compile("HTTP/\\d\\.\\d");

boolean startsWithVersion =
    header.matcher("HTTP/1.1 200 OK").lookingAt();
// true
~~~

Nó khác với find(): nếu mẫu chỉ xuất hiện ở giữa chuỗi, lookingAt() không tìm đến vị trí đó. Nó cũng khác matches(): phần còn lại sau đoạn khớp không bắt buộc phải khớp.

## 2. Vai trò của anchor và vùng so khớp

Anchor là thành phần xác định vị trí trong chuỗi thay vì tiêu thụ ký tự. Các anchor thường gặp:

| Anchor | Ý nghĩa thường dùng |
|---|---|
| ^ | Đầu đầu vào; với chế độ MULTILINE còn có thể khớp đầu mỗi dòng. |
| $ | Cuối đầu vào hoặc cuối dòng theo chế độ MULTILINE; có quy tắc liên quan đến dấu kết thúc dòng cuối. |
| \A | Đầu tuyệt đối của đầu vào. |
| \z | Cuối tuyệt đối của đầu vào. |
| \Z | Cuối đầu vào, có ngoại lệ trước dấu kết thúc dòng cuối theo ngữ nghĩa Java regex. |
| \b | Ranh giới từ theo định nghĩa word character của engine và chế độ đang dùng. |

Ví dụ, nếu dùng find() với mẫu không có anchor:

~~~java
Pattern p = Pattern.compile("\\d{4}");
Matcher m = p.matcher("year=2026");

boolean found = m.find(); // true
~~~

Mẫu tìm thấy bốn chữ số bên trong chuỗi. Nếu cần toàn bộ đầu vào chỉ là bốn chữ số, dùng matches():

~~~java
boolean onlyYear = p.matcher("2026").matches();       // true
boolean notOnlyYear = p.matcher("year=2026").matches(); // false
~~~

Cũng có thể viết mẫu có anchor rõ ràng:

~~~java
Pattern p = Pattern.compile("\\A\\d{4}\\z");
~~~

Anchor hữu ích khi mẫu được dùng qua nhiều API hoặc khi muốn diễn đạt rõ ràng ranh giới chuỗi. Tuy nhiên, ^ và $ chịu ảnh hưởng của MULTILINE; \A và \z thể hiện ranh giới tuyệt đối của đầu vào rõ hơn.

### Matcher region có thể làm thay đổi phạm vi

Matcher cho phép đặt một vùng bằng region(start, end). Khi đó matches() yêu cầu toàn bộ vùng này khớp, không nhất thiết toàn bộ CharSequence ban đầu. Anchor cũng có thể chịu ảnh hưởng của anchoring bounds và transparent bounds.

~~~java
Pattern p = Pattern.compile("\\d+");
Matcher m = p.matcher("ID-12345-END");

m.region(3, 8);
boolean regionMatches = m.matches(); // true: vùng "12345"
~~~

Nếu kết quả không như mong đợi, hãy kiểm tra matcher có được đặt region hay không, có gọi reset() hay không và các cờ Pattern đang bật.

## 3. Nhóm bắt dùng để trích xuất thành phần

Dấu ngoặc đơn tạo một capturing group. Nhóm 0 là toàn bộ đoạn khớp; các nhóm bắt được đánh số theo thứ tự dấu ngoặc mở từ trái sang phải.

Ví dụ, nhận diện một dòng log:

~~~java
Pattern logPattern = Pattern.compile(
    "(INFO|WARN|ERROR)\\s+(\\d{4}-\\d{2}-\\d{2})\\s+(.*)"
);

Matcher matcher = logPattern.matcher(
    "ERROR 2026-12-09 Payment gateway unavailable"
);

if (matcher.matches()) {
    String whole = matcher.group(0);
    String level = matcher.group(1);
    String date = matcher.group(2);
    String message = matcher.group(3);
}
~~~

Các nhóm có ý nghĩa:

- group(0): toàn bộ dòng đã khớp.
- group(1): mức log INFO, WARN hoặc ERROR.
- group(2): ngày.
- group(3): phần thông điệp còn lại.

groupCount() trả số nhóm bắt, không tính nhóm 0. start(group) và end(group) trả vị trí bắt đầu và kết thúc của nhóm trong đầu vào; end là vị trí ngay sau ký tự cuối cùng của vùng khớp.

### Nhóm không bắt: (?:...)

Không phải mọi cặp ngoặc đều cần lưu kết quả. Nếu chỉ muốn gom các lựa chọn hoặc áp dụng lượng từ cho một cụm, dùng nhóm không bắt:

~~~java
Pattern p = Pattern.compile("(?:INFO|WARN|ERROR)\\s+\\d+");
~~~

Nhóm (?:INFO|WARN|ERROR) giúp gom các lựa chọn nhưng không tạo chỉ số nhóm. Điều này làm group(1), group(2) ổn định và dễ hiểu hơn khi mẫu có nhiều cấu trúc phụ.

### Nhóm có tên

Java hỗ trợ nhóm có tên theo cú pháp (?<name>...):

~~~java
Pattern logPattern = Pattern.compile(
    "(?<level>INFO|WARN|ERROR)\\s+" +
    "(?<date>\\d{4}-\\d{2}-\\d{2})\\s+" +
    "(?<message>.*)"
);

Matcher matcher = logPattern.matcher(
    "ERROR 2026-12-09 Payment gateway unavailable"
);

if (matcher.matches()) {
    String level = matcher.group("level");
    String date = matcher.group("date");
    String message = matcher.group("message");
}
~~~

Nhóm có tên giúp tránh nhầm số thứ tự khi mẫu dài hoặc thường xuyên được chỉnh sửa. Tên nhóm phải tuân theo quy tắc đặt tên của Java Pattern và không được trùng nhau trong cùng mẫu.

## 4. Nhóm tùy chọn và kết quả không khớp

Một nhóm có thể là tùy chọn bằng dấu ?. Nếu phần đó không xuất hiện, toàn bộ mẫu vẫn có thể khớp nhưng giá trị của nhóm tương ứng sẽ là null.

~~~java
Pattern p = Pattern.compile("([A-Z]{2})-(\\d+)(?:-(\\w+))?");
Matcher m = p.matcher("AB-123");

if (m.matches()) {
    String prefix = m.group(1); // AB
    String number = m.group(2); // 123
    String suffix = m.group(3); // null
}
~~~

Nhóm thứ ba là tùy chọn. Phần (?:...) không bắt, còn nhóm bên trong nó vẫn là nhóm bắt số 3. Nếu dùng code trích xuất, phải xử lý null thay vì gọi phương thức trên giá trị nhóm mà không kiểm tra.

~~~java
String suffix = m.group(3);
if (suffix != null) {
    // Xử lý hậu tố nếu có
}
~~~

Nếu toàn bộ mẫu không khớp, các lời gọi group() trước khi có kết quả khớp sẽ ném IllegalStateException. Vì vậy, chỉ đọc nhóm sau khi matches(), find() hoặc lookingAt() trả true.

## 5. Nhóm lặp, greedy và reluctant

Lượng từ quyết định một phần được lặp bao nhiêu lần:

| Lượng từ | Ý nghĩa |
|---|---|
| * | Không hoặc nhiều lần, greedy. |
| + | Một hoặc nhiều lần, greedy. |
| ? | Không hoặc một lần, greedy. |
| {m,n} | Từ m đến n lần, greedy. |
| *? / +? / ?? | Dạng reluctant, ưu tiên khớp ngắn nhất có thể. |
| *+ / ++ / ?+ | Dạng possessive, không trả lại ký tự đã lấy khi backtracking. |

Ví dụ với văn bản có hai thẻ:

~~~java
String input = "<b>one</b><b>two</b>";

Matcher greedy = Pattern.compile("<b>.*</b>").matcher(input);
Matcher reluctant = Pattern.compile("<b>.*?</b>").matcher(input);
~~~

greedy ưu tiên lấy đoạn dài nhất thỏa mẫu nên có thể khớp từ thẻ mở đầu tiên đến thẻ đóng cuối cùng. reluctant ưu tiên đoạn ngắn hơn và khi dùng find() có thể tìm từng thẻ riêng. Cần chọn lượng từ theo cấu trúc thực tế, không chỉ theo kết quả của một ví dụ.

### Nhóm bắt nằm trong phần lặp

Trong Java Matcher, nếu một capturing group nằm trong phần lặp và khớp nhiều lần, group() thường trả về giá trị của lần bắt cuối cùng, không phải danh sách tất cả các lần bắt.

~~~java
Pattern p = Pattern.compile("(\\w+)(?:,(\\w+))*");
Matcher m = p.matcher("red,green,blue");

if (m.matches()) {
    String first = m.group(1); // red
    String lastRepeated = m.group(2); // blue
}
~~~

Nếu cần lấy mọi phần tử lặp, nên dùng find() với mẫu cho từng phần tử, hoặc dùng một parser/logic tách phù hợp. Đừng mong group(2) tự trả về một mảng các giá trị green và blue.

## 6. Trích xuất nhiều trường bằng find()

Một tình huống thường gặp là văn bản chứa nhiều cặp khóa-giá trị. Ta có thể dùng find() để lấy từng cặp:

~~~java
String input = "id=42; status=PAID; region=NORTH";

Pattern pairPattern = Pattern.compile(
    "(?<key>[A-Za-z_][A-Za-z0-9_]*)=(?<value>[^;]+)"
);
Matcher matcher = pairPattern.matcher(input);

while (matcher.find()) {
    String key = matcher.group("key");
    String value = matcher.group("value").trim();
    System.out.println(key + " -> " + value);
}
~~~

Kết quả lần lượt là id -> 42, status -> PAID và region -> NORTH. Mẫu này phù hợp với định dạng minh họa đơn giản; nếu giá trị có thể chứa dấu chấm phẩy được escape hoặc có dấu nháy, cần một grammar đầy đủ hơn.

### Lấy vị trí đoạn khớp

Ngoài nội dung nhóm, start() và end() giúp biết vị trí đoạn khớp. Điều này hữu ích khi cần tô sáng, thay thế hoặc gắn kết quả với văn bản gốc.

~~~java
Pattern p = Pattern.compile("ORD-\\d{6}");
Matcher m = p.matcher("Đơn ORD-123456 đã tạo");

if (m.find()) {
    int from = m.start();
    int to = m.end();
    String code = m.group();
}
~~~

Các chỉ số của Java String và Matcher là chỉ số theo đơn vị char UTF-16. Một ký tự Unicode ngoài BMP có thể chiếm hai char; nếu giao tiếp với hệ thống dùng chỉ số Unicode code point hoặc byte UTF-8, cần chuyển đổi rõ ràng.

## 7. Thay thế bằng nhóm bắt

Nhóm bắt cũng có thể được dùng trong replacement. replaceAll() thay tất cả đoạn khớp; replaceFirst() chỉ thay đoạn đầu tiên.

~~~java
String input = "2026-12-09";

String reformatted = Pattern
    .compile("(\\d{4})-(\\d{2})-(\\d{2})")
    .matcher(input)
    .replaceAll("$3/$2/$1");
// 09/12/2026
~~~

Trong chuỗi thay thế, $1, $2, $3 tham chiếu các nhóm bắt theo thứ tự. Với nhóm có tên, Java hỗ trợ cú pháp replacement tham chiếu tên nhóm.

Nếu replacement chứa ký tự $ hoặc dấu gạch chéo ngược cần được xem là văn bản literal, dùng Matcher.quoteReplacement(value). Nếu mẫu được tạo từ dữ liệu người dùng cần khớp đúng như văn bản, dùng Pattern.quote(value) để tránh coi ký tự đầu vào là cú pháp regex.

## 8. Cờ regex và Unicode có thể thay đổi kết quả

Pattern có các cờ ảnh hưởng cách diễn giải mẫu:

| Cờ | Tác động |
|---|---|
| CASE_INSENSITIVE | So khớp không phân biệt hoa/thường theo quy tắc của engine. |
| UNICODE_CASE | Kết hợp với CASE_INSENSITIVE để dùng quy tắc chữ hoa/thường Unicode. |
| MULTILINE | Thay đổi ý nghĩa của ^ và $ để làm việc theo từng dòng. |
| DOTALL | Cho phép dấu chấm . khớp cả ký tự xuống dòng. |
| COMMENTS | Cho phép khoảng trắng và chú thích trong mẫu ở những vị trí được quy định. |
| UNICODE_CHARACTER_CLASS | Thay đổi một số lớp ký tự dựng sẵn như \w, \d, \s theo quy tắc Unicode. |

Ví dụ, nếu cần tìm một dòng log không phân biệt hoa/thường:

~~~java
Pattern p = Pattern.compile(
    "error\\s+\\d+",
    Pattern.CASE_INSENSITIVE
);
~~~

Nếu mẫu dùng . để lấy thông điệp và thông điệp có thể kéo dài qua nhiều dòng, cần cân nhắc DOTALL hoặc một mẫu lớp ký tự khác. Không nên bật cờ toàn cục mà không hiểu ảnh hưởng của nó tới toàn bộ mẫu.

### Escape trong Java String và trong regex

Regex có dấu gạch chéo ngược, nhưng Java String cũng dùng dấu này để escape. Vì vậy, mẫu regex \d+ phải viết thành chuỗi Java "\\d+".

~~~java
Pattern digits = Pattern.compile("\\d+");
~~~

Trong file cấu hình hoặc một ngôn ngữ regex khác, quy tắc escape có thể khác. Khi debug, hãy phân biệt chuỗi Java sau khi compiler xử lý với mẫu regex mà Pattern nhận được.

## 9. Những lỗi thường gặp khi chọn thao tác

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng find() để kiểm tra mã phải đúng toàn bộ | Chấp nhận chuỗi có tiền tố hoặc hậu tố ngoài ý muốn. | Dùng matches() hoặc anchor phù hợp. |
| Dùng matches() để quét log | Không tìm thấy token nằm giữa dòng. | Dùng find() trong vòng lặp. |
| Dùng lookingAt() khi cần tìm bất kỳ vị trí nào | Bỏ sót đoạn khớp ở giữa chuỗi. | Dùng find(). |
| Đọc group() khi chưa có match thành công | IllegalStateException. | Kiểm tra boolean trả về trước. |
| Giả định nhóm tùy chọn luôn có giá trị | NullPointerException hoặc xử lý sai. | Kiểm tra null. |
| Thêm ngoặc bắt cho mọi cụm | Số nhóm tăng, code group(n) dễ sai. | Dùng nhóm không bắt khi không cần trích xuất. |
| Nghĩ nhóm lặp trả về mọi lần bắt | Chỉ nhận giá trị lần bắt cuối cùng. | Dùng find() hoặc parser phù hợp. |
| Quên reset hoặc dùng lại Matcher đang ở vị trí cũ | Lần tìm tiếp theo bắt đầu từ vị trí không mong muốn. | Tạo Matcher mới hoặc reset() đúng lúc. |
| Ghép trực tiếp input vào regex | Ký tự đặc biệt làm thay đổi ý nghĩa mẫu. | Dùng Pattern.quote() cho văn bản literal. |

## 10. Hiệu năng và an toàn của regex

Regex engine trong Java có thể dùng backtracking để thử các cách phân chia chuỗi khác nhau. Mẫu có nhiều lượng từ lồng nhau hoặc nhiều nhánh mơ hồ có thể khiến số lần thử tăng rất nhanh khi đầu vào gần khớp nhưng thất bại ở cuối.

Ví dụ mẫu có lượng từ lồng nhau như (a+)+$ có thể tạo backtracking lớn trên một chuỗi dài gồm nhiều chữ a rồi kết thúc bằng ký tự không khớp. Nếu regex xử lý dữ liệu do người dùng kiểm soát, đây có thể trở thành rủi ro Regular Expression Denial of Service (ReDoS).

Một số cách giảm rủi ro:

- Tránh lượng từ lồng nhau hoặc các nhánh có tiền tố giống nhau nếu không cần thiết.
- Dùng lớp ký tự và dấu phân cách rõ ràng thay vì mẫu quá rộng như .* khi có thể.
- Giới hạn kích thước đầu vào trước khi chạy regex.
- Kiểm thử cả trường hợp khớp, không khớp gần cuối và chuỗi dài bất thường.
- Dùng nhóm không bắt để giảm trạng thái không cần thiết, nhưng nhớ rằng điều này không tự giải quyết mọi vấn đề backtracking.
- Với nhu cầu xử lý regex trên dữ liệu không tin cậy và yêu cầu thời gian tuyến tính, cân nhắc engine có bảo đảm phù hợp như RE2/J nếu cú pháp cần dùng được hỗ trợ.

Pattern là đối tượng mô tả mẫu đã biên dịch và có thể được tái sử dụng. Matcher giữ trạng thái của một lần so khớp nên không nên chia sẻ cùng một Matcher giữa nhiều luồng. Một cách dùng phổ biến là biên dịch Pattern một lần, tạo Matcher mới cho từng đầu vào.

## 11. Regex phù hợp đến đâu với một grammar?

Regex rất hữu ích để kiểm tra token, định dạng cục bộ, trích xuất trường và nhận diện mẫu có cấu trúc đơn giản. Ví dụ:

- Mã đơn hàng hoặc mã bưu chính.
- Ngày theo một hình thức văn bản cụ thể.
- Dòng log có các trường phân cách rõ ràng.
- Tìm URL, email hoặc định danh theo quy tắc đã giới hạn.
- Trích xuất key-value từ định dạng đơn giản.

Nhưng regex không phải parser tổng quát cho mọi ngôn ngữ lồng nhau. Nếu cần xử lý JSON, XML, biểu thức ngoặc lồng nhau, cú pháp có đệ quy hoặc cấu trúc phụ thuộc ngữ cảnh, hãy dùng parser hoặc thư viện hiểu grammar tương ứng. Một regex có thể nhận ra một số dạng lồng nhau giới hạn, nhưng thường khó bảo trì và dễ sai khi grammar mở rộng.

Đặc biệt, regex kiểm tra hình thức không thay thế kiểm tra ngữ nghĩa. Mẫu \d{4}-\d{2}-\d{2} nhận chuỗi có dạng bốn chữ số, hai chữ số, hai chữ số; nó vẫn có thể nhận ngày 2026-19-45. Sau khi kiểm tra hình thức, hãy parse thành kiểu ngày phù hợp và xác minh ngày hợp lệ.

## 12. Quy trình chọn thao tác và kiểm thử

Khi thiết kế một bước xử lý văn bản, hãy đi theo trình tự:

1. **Xác định mục tiêu:** xác nhận toàn bộ giá trị, kiểm tra tiền tố hay tìm một hoặc nhiều đoạn bên trong văn bản?
2. **Chọn thao tác:** matches() cho toàn bộ vùng, lookingAt() cho đầu vùng, find() để tìm đoạn con.
3. **Thiết kế nhóm:** chỉ bắt những thành phần cần dùng; đặt tên nhóm khi mẫu dài; dùng nhóm không bắt cho cấu trúc phụ.
4. **Xác định trường hợp thiếu:** nhóm tùy chọn có thể trả null; không đọc group khi chưa có kết quả.
5. **Xác định ranh giới:** kiểm tra anchor, MULTILINE, DOTALL và region.
6. **Kiểm tra dữ liệu thực:** Unicode, xuống dòng, khoảng trắng, giá trị rỗng, ký tự escape và dữ liệu không hợp lệ.
7. **Đo hiệu năng:** thử chuỗi dài, gần khớp, nhiều lần lặp và dữ liệu không tin cậy.
8. **Xác minh ngữ nghĩa:** nếu regex chỉ kiểm tra định dạng, tiếp tục parse và kiểm tra giá trị thực tế.

Một bộ kiểm thử nên có ít nhất:

- Chuỗi hợp lệ khớp toàn bộ.
- Chuỗi hợp lệ nằm trong văn bản dài hơn.
- Chuỗi có tiền tố hoặc hậu tố không mong muốn.
- Chuỗi rỗng và chuỗi chỉ có khoảng trắng.
- Nhóm tùy chọn có và không có giá trị.
- Nhiều lần xuất hiện để kiểm tra find() lặp.
- Chuỗi Unicode, xuống dòng và ký tự đặc biệt.
- Chuỗi dài gần khớp nhưng thất bại ở cuối.

## Ghi nhớ

matches() xác nhận toàn bộ vùng đang xét; find() tìm đoạn con và có thể lặp để lấy nhiều kết quả; lookingAt() kiểm tra đoạn khớp ngay từ đầu vùng. Nhóm bắt cho phép trích xuất các thành phần của mỗi kết quả, còn nhóm không bắt giúp tổ chức mẫu mà không tạo chỉ số. Hãy kiểm tra trạng thái Matcher, nhóm tùy chọn, anchor, cờ Unicode và độ phức tạp của mẫu; nếu dữ liệu có cấu trúc lồng nhau hoặc cần xác nhận ngữ nghĩa, hãy dùng parser và bước kiểm tra kiểu dữ liệu phù hợp.
