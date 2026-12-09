# Chọn regex, parser hoặc xử lý trực tiếp theo cấu trúc dữ liệu

Khi cần đọc hoặc kiểm tra dữ liệu, ta thường đứng trước ba lựa chọn: dùng biểu thức chính quy (regex) để nhận diện mẫu, dùng parser để phân tích cú pháp, hoặc truy cập trực tiếp các trường và phần tử của một cấu trúc dữ liệu đã có. Cả ba đều hữu ích, nhưng giải quyết những lớp vấn đề khác nhau.

**Regex phù hợp với mẫu cục bộ và cấu trúc văn bản đơn giản; parser phù hợp khi đầu vào tuân theo một grammar có cấu trúc; xử lý trực tiếp phù hợp khi dữ liệu đã được biểu diễn bằng kiểu, object, collection hoặc cây dữ liệu.** Chọn đúng cách giúp mã rõ ràng, dễ kiểm thử và ít lỗi khi định dạng thay đổi.

Không nên chọn công cụ chỉ vì một cách viết ngắn hơn. Hãy xác định dữ liệu đang ở dạng nào, cần xác nhận điều gì, cấu trúc có lồng nhau hay không, và chương trình cần trích xuất hay biến đổi phần nào.

## 1. Ba cách tiếp cận giải quyết ba lớp khác nhau

| Cách tiếp cận | Đầu vào điển hình | Công việc chính | Kết quả thường nhận |
|---|---|---|---|
| Regex | Văn bản hoặc một đoạn chuỗi. | Tìm mẫu ký tự, kiểm tra định dạng cục bộ, trích xuất nhóm. | Boolean, đoạn khớp, nhóm bắt và vị trí. |
| Parser | Văn bản hoặc luồng token theo một grammar. | Phân tích cấu trúc, thứ tự thành phần, biểu thức lồng nhau và quan hệ cú pháp. | Parse tree, AST, object hoặc lỗi cú pháp có vị trí. |
| Xử lý trực tiếp theo cấu trúc | Object, DTO, collection, JSON tree, AST, record hoặc cấu trúc đã parse. | Đọc trường, duyệt phần tử, kiểm tra kiểu và áp dụng quy tắc nghiệp vụ. | Giá trị đã kiểm tra, kết quả biến đổi hoặc quyết định nghiệp vụ. |

Ba cách có thể được dùng nối tiếp. Một parser có thể dùng regex hoặc lexer để nhận diện token; parser tạo AST; chương trình sau đó duyệt AST và xử lý trực tiếp theo cấu trúc. Với JSON, thư viện parser tạo object hoặc cây node rồi ứng dụng truy cập trường cần thiết.

Điểm quan trọng là không yêu cầu regex làm nhiệm vụ của parser, cũng không phân tích lại văn bản khi chương trình đã có cấu trúc dữ liệu phù hợp.

## 2. Khi nào regex là lựa chọn phù hợp?

Regex mô tả một mẫu trên chuỗi. Nó phù hợp khi cấu trúc cần nhận diện có phạm vi rõ, ít phụ thuộc ngữ cảnh và không cần hiểu một cây cú pháp phức tạp.

Ví dụ, mã đơn hàng có dạng ORD- theo sau bởi sáu chữ số:

~~~java
Pattern orderCode = Pattern.compile("ORD-\\d{6}");

boolean valid = orderCode.matcher("ORD-123456").matches();
~~~

Ở đây, regex thể hiện đúng một quy tắc cục bộ: tiền tố cố định và sáu chữ số. Không cần xây dựng parser chỉ để kiểm tra chuỗi này.

Regex cũng hữu ích để trích xuất một trường từ dòng log có cấu trúc đơn giản:

~~~java
Pattern logLine = Pattern.compile(
    "(?<level>INFO|WARN|ERROR)\\s+" +
    "(?<date>\\d{4}-\\d{2}-\\d{2})\\s+" +
    "(?<message>.*)"
);

Matcher matcher = logLine.matcher(
    "ERROR 2026-12-09 Payment gateway unavailable"
);

if (matcher.matches()) {
    String level = matcher.group("level");
    String date = matcher.group("date");
    String message = matcher.group("message");
}
~~~

Mẫu trên hợp lý nếu định dạng log thực sự ổn định: mức log, khoảng trắng, ngày và thông điệp. Nếu thông điệp có thể chứa nhiều dòng, có dấu phân cách phức tạp hoặc định dạng thay đổi theo phiên bản, cần xác định lại grammar thay vì tiếp tục mở rộng một regex duy nhất.

### Dấu hiệu nên dùng regex

- Cần kiểm tra một token hoặc một trường có mẫu ký tự cụ thể.
- Cần tìm một đoạn văn bản trong log hoặc tài liệu.
- Cấu trúc phẳng, ranh giới trường rõ và không có lồng nhau tùy ý.
- Cần trích xuất một vài nhóm từ một dòng có định dạng ổn định.
- Quy tắc có thể diễn đạt ngắn gọn và dễ đọc bằng regex.

### Khi regex bắt đầu trở thành dấu hiệu cảnh báo

- Mẫu có nhiều nhóm tùy chọn lồng nhau và nhiều nhánh khó hiểu.
- Phải đếm dấu ngoặc mở/đóng hoặc theo dõi trạng thái lồng nhau.
- Ý nghĩa của một thành phần phụ thuộc vào thành phần trước đó ở nhiều mức.
- Cần báo lỗi cú pháp chính xác, vị trí lỗi và phục hồi để tiếp tục phân tích.
- Mỗi lần thay đổi định dạng phải thêm nhiều ngoại lệ vào regex.
- Regex vừa nhận diện cú pháp vừa cố thực hiện quy tắc nghiệp vụ.

Regex engine hiện đại có thể cung cấp phần mở rộng như recursion hoặc balancing groups; khả năng này tùy engine và không thuộc cùng một ngữ nghĩa chuẩn ở mọi ngôn ngữ. Với một grammar lồng nhau cần bảo trì lâu dài, parser thường rõ ràng và dễ kiểm soát hơn.

## 3. Khi nào cần parser?

Parser phân tích đầu vào theo một grammar. Grammar mô tả những thành phần nào được phép xuất hiện, cách chúng kết hợp và thứ tự cấu trúc. Parser kiểm tra đầu vào có tuân theo grammar hay không và thường tạo ra một biểu diễn có cấu trúc.

Ví dụ, một ngôn ngữ biểu thức số học có thể có grammar:

~~~text
expression  := term (("+" | "-") term)*
term        := factor (("*" | "/") factor)*
factor      := NUMBER | "(" expression ")"
~~~

Grammar này biểu diễn độ ưu tiên toán tử: phép nhân và chia thuộc term, phép cộng và trừ thuộc expression. Nó cũng cho phép biểu thức lồng nhau qua dấu ngoặc.

Với đầu vào:

~~~text
12 + 3 * (4 - 1)
~~~

parser có thể tạo AST với phép cộng ở gốc, nhánh trái là số 12 và nhánh phải là phép nhân giữa 3 với biểu thức 4 - 1. Sau đó, evaluator duyệt AST để tính giá trị. Cách này tách cú pháp khỏi ý nghĩa tính toán.

### Parser đem lại điều gì?

- **Cấu trúc rõ:** biểu diễn được quan hệ cha-con, danh sách, biểu thức lồng nhau và thứ tự thành phần.
- **Thông báo lỗi tốt:** có thể chỉ ra token hoặc vị trí không hợp lệ, thiếu dấu phân cách hay sai kiểu cấu trúc.
- **Tách lớp:** lexer nhận diện token, parser dựng cấu trúc, bước semantic analysis kiểm tra ý nghĩa.
- **Mở rộng có kiểm soát:** grammar có thể được chia thành quy tắc nhỏ, dễ xem xét và kiểm thử.
- **Biến đổi an toàn hơn:** chương trình thao tác trên AST hoặc object thay vì cắt ghép chuỗi bằng regex.

### Dấu hiệu nên dùng parser

- Đầu vào có cú pháp lồng nhau hoặc đệ quy, như biểu thức, ngôn ngữ cấu hình hay truy vấn.
- Có nhiều loại câu lệnh hoặc thành phần và mỗi loại có quy tắc riêng.
- Cần xây dựng AST, kiểm tra cú pháp, định dạng lại hoặc chuyển đổi mã nguồn.
- Cần thông báo lỗi có vị trí và ngữ cảnh.
- Định dạng là một chuẩn đã có parser/thư viện đáng tin cậy.

Parser có chi phí thiết kế và phụ thuộc cao hơn một regex đơn giản. Nếu đầu vào chỉ là một mã cố định, xây parser riêng sẽ tạo thêm mã mà không mang lại lợi ích tương xứng.

## 4. Khi nào nên xử lý trực tiếp theo cấu trúc dữ liệu?

Nếu dữ liệu đã là object, record, DTO, collection hoặc cây node do thư viện tạo ra, hãy truy cập cấu trúc đó trực tiếp. Không cần chuyển dữ liệu về chuỗi rồi dùng regex để phân tích lại.

Ví dụ, ứng dụng đã có danh sách đơn hàng:

~~~java
List<Order> orders = orderRepository.findPaidOrders();

List<Order> largeOrders = orders.stream()
    .filter(order -> order.total().compareTo(
        new BigDecimal("10000000")) >= 0)
    .toList();
~~~

Dữ liệu đã có kiểu Order và BigDecimal. Điều kiện nghiệp vụ nên làm việc trên các trường có kiểu thay vì tạo chuỗi đại diện rồi tìm chữ số bằng regex.

Với JSON, nếu thư viện đã parse nội dung thành cây node:

~~~java
JsonNode root = objectMapper.readTree(jsonText);

JsonNode statusNode = root.path("status");
JsonNode amountNode = root.path("amount");

if (statusNode.isTextual() && amountNode.isNumber()) {
    String status = statusNode.asText();
    BigDecimal amount = amountNode.decimalValue();
}
~~~

Ứng dụng đọc trường theo cấu trúc JSON và kiểm tra kiểu node. Nó không cần regex để tìm đoạn có chữ status hoặc amount trong văn bản thô. Cách truy cập cụ thể phụ thuộc thư viện JSON; ví dụ này dùng Jackson JsonNode.

### Dấu hiệu nên xử lý trực tiếp

- Dữ liệu đã được parse thành object hoặc cấu trúc có kiểu.
- Schema hoặc kiểu dữ liệu đã xác định.
- Cần duyệt collection, lọc object, đọc trường hoặc áp dụng quy tắc nghiệp vụ.
- Cần kiểm tra quan hệ giữa nhiều trường bằng kiểu dữ liệu thực.
- Không cần phân tích lại cú pháp văn bản nguồn.

Nếu cấu trúc dữ liệu chưa được kiểm tra, xử lý trực tiếp vẫn cần bước xác thực. Một object có thể được tạo từ dữ liệu không tin cậy hoặc có trường null, thiếu trường, sai kiểu. Có cấu trúc không đồng nghĩa dữ liệu đã hợp lệ về nghiệp vụ.

## 5. Phân biệt parse, validate và xử lý nghiệp vụ

Một quy trình dữ liệu thường có ít nhất ba bước:

1. **Parse:** chuyển văn bản hoặc byte thành cấu trúc dữ liệu theo grammar/format.
2. **Validate:** kiểm tra kiểu, trường bắt buộc, miền giá trị, quan hệ và quy tắc nghiệp vụ.
3. **Process:** tính toán, biến đổi, lưu trữ hoặc thực hiện hành động dựa trên dữ liệu hợp lệ.

Ví dụ với một yêu cầu JSON tạo đơn hàng:

~~~text
JSON bytes
    |
    v
JSON parser
    |
    v
OrderRequest object
    |
    v
Validation
    |-- customerId phải có
    |-- items không rỗng
    |-- quantity > 0
    |-- mã sản phẩm phải tồn tại
    |
    v
Business processing
    |
    v
Tạo đơn hàng
~~~

Parser xác nhận văn bản có cú pháp JSON hợp lệ và tạo object. Validation xác nhận request có đủ trường, đúng kiểu và thỏa quy tắc. Business processing mới tính giá, kiểm tra tồn kho hoặc ghi đơn hàng.

Regex có thể xuất hiện trong validation cho một trường như mã đơn hàng hoặc mã bưu chính. Nó không thay thế JSON parser và cũng không thay thế việc kiểm tra sản phẩm có tồn tại hay số lượng có được phép đặt hay không.

## 6. Ví dụ: xử lý JSON, CSV và biểu thức

### JSON: dùng parser JSON

JSON hỗ trợ object, array, string, number, boolean và null; các object/array có thể lồng nhau. Dùng thư viện JSON để parse, sau đó truy cập cấu trúc:

~~~java
ObjectMapper mapper = new ObjectMapper();
JsonNode root = mapper.readTree(jsonText);

JsonNode items = root.path("items");
if (!items.isArray()) {
    throw new IllegalArgumentException("items phải là mảng");
}

for (JsonNode item : items) {
    String sku = item.path("sku").asText();
    int quantity = item.path("quantity").asInt();
}
~~~

Regex có thể nhận diện một chuỗi con giống tên trường, nhưng không thể thay thế parser để xác định trường đó thuộc object nào, nằm trong array nào hoặc có đúng kiểu dữ liệu hay không. Một số regex engine có phần mở rộng cho cấu trúc lồng nhau, nhưng thư viện JSON vẫn là lựa chọn phù hợp vì nó thực thi đúng grammar và quy tắc escape của JSON.

### CSV: dùng parser hiểu quy tắc trích dẫn

CSV nhìn có vẻ đơn giản vì các trường thường được phân cách bằng dấu phẩy. Nhưng một trường có thể chứa dấu phẩy bên trong dấu nháy, dấu nháy kép được escape hoặc xuống dòng. Ví dụ:

~~~csv
id,name,note
42,"Nguyen, An","Gọi lại vào ngày mai"
43,"Tran Binh","Nội dung có ""dấu nháy"""
~~~

Tách dòng bằng split(",") hoặc regex đơn giản sẽ làm hỏng dữ liệu có dấu phẩy trong trường được trích dẫn. Nên dùng thư viện CSV có hỗ trợ dialect cần thiết, quy tắc quote, escape và newline.

Sau khi parser tạo từng record, xử lý trực tiếp các trường đã tách: kiểm tra id, chuyển kiểu, xác thực tên và áp dụng quy tắc nghiệp vụ.

### Biểu thức số học: dùng parser khi có ngoặc và độ ưu tiên

Nếu đầu vào chỉ là một số nguyên không dấu, regex như \d+ có thể đủ để kiểm tra hình thức. Nhưng nếu đầu vào là biểu thức có ngoặc, toán tử ưu tiên và dấu âm, parser giúp xây AST và đánh giá đúng cấu trúc.

Không nên dùng một regex dài để thay thế parser khi grammar có đệ quy. Parser cũng cho phép báo lỗi như thiếu dấu ngoặc đóng, toán tử ở cuối biểu thức hoặc token không hợp lệ tại vị trí cụ thể.

## 7. So sánh theo hình dạng dữ liệu và yêu cầu

| Tình huống | Lựa chọn ưu tiên | Lý do |
|---|---|---|
| Kiểm tra mã có tiền tố và số chữ số cố định | Regex | Mẫu phẳng, cục bộ và dễ diễn đạt. |
| Tìm mã lỗi trong log | Regex với find() | Cần tìm các đoạn con và trích xuất nhóm. |
| Phân tích JSON/XML | Parser chuyên dụng | Định dạng có cấu trúc lồng nhau, escape và quy tắc cú pháp riêng. |
| Đọc CSV có dấu nháy và newline | CSV parser | Phải tuân thủ quy tắc quoting và dialect. |
| Đánh giá biểu thức có ngoặc | Parser | Cần grammar, độ ưu tiên và cấu trúc đệ quy. |
| Lọc danh sách DTO đã có kiểu | Xử lý trực tiếp/Stream | Dữ liệu đã được cấu trúc và có kiểu. |
| Kiểm tra quan hệ giữa các trường của request | Validation trên object | Quy tắc nghiệp vụ cần hiểu kiểu và quan hệ dữ liệu. |
| Chuyển đổi AST hoặc cây cấu hình | Duyệt cấu trúc trực tiếp | Cấu trúc đã được parse, không cần quay lại chuỗi. |
| Kiểm tra một trường bên trong object JSON đã parse | Truy cập JSON node hoặc DTO | Đường dẫn và kiểu trường đã rõ. |

## 8. Một số yếu tố quyết định lựa chọn

### Độ phức tạp của grammar

Nếu mẫu chỉ gồm tiền tố, hậu tố, chữ số hoặc một vài trường phẳng, regex thường dễ đọc. Nếu có ngoặc lồng nhau, danh sách lồng nhau, precedence hoặc cú pháp phụ thuộc ngữ cảnh, parser sẽ diễn đạt cấu trúc rõ hơn.

### Mức độ cần chẩn đoán lỗi

Regex thường trả về khớp/không khớp hoặc vị trí nhóm. Parser có thể chỉ ra token sai, vị trí lỗi và kỳ vọng tại điểm đó. Với công cụ dành cho người dùng viết cấu hình hoặc ngôn ngữ riêng, chất lượng thông báo lỗi thường là yêu cầu quan trọng.

### Dữ liệu đã được cấu trúc chưa?

Nếu API đã cung cấp DTO, object hoặc AST, xử lý trực tiếp thường đơn giản và ít chuyển đổi hơn. Nếu dữ liệu vẫn là byte hoặc văn bản, cần parser hoặc một bước nhận diện mẫu phù hợp để tạo cấu trúc trước.

### Khả năng mở rộng định dạng

Một regex có thể trở nên khó bảo trì khi định dạng có thêm trường tùy chọn, lồng nhau, escape hoặc phiên bản. Grammar tách thành quy tắc nhỏ thường giúp mở rộng có kiểm soát hơn. Ngược lại, dựng parser riêng cho một định dạng nhỏ, cố định có thể là đầu tư quá mức.

### Hiệu năng và kích thước dữ liệu

Regex thường nhanh cho mẫu đơn giản, nhưng backtracking có thể tăng mạnh với mẫu mơ hồ và đầu vào bất lợi. Parser có chi phí tokenization và xây cấu trúc; với dữ liệu lớn, có thể dùng parser streaming để không giữ toàn bộ cây trong bộ nhớ. Xử lý trực tiếp tránh parse lại, nhưng cần cân nhắc số lần duyệt, cấp phát và kích thước collection.

Không có lựa chọn nào luôn nhanh nhất. Hãy đo trên dữ liệu đại diện, bao gồm trường hợp hợp lệ, không hợp lệ và dữ liệu lớn.

## 9. Tránh parse lặp và chuyển đổi không cần thiết

Một anti-pattern phổ biến là chuyển object thành chuỗi, dùng regex để lấy lại một trường, rồi parse chuỗi đó thành kiểu khác. Việc này làm mất lợi ích của cấu trúc dữ liệu và có thể gây sai lệch do escaping hoặc định dạng.

Ví dụ, nếu đã có:

~~~java
Order order = repository.findById(orderId).orElseThrow();
BigDecimal total = order.total();
~~~

thì hãy dùng total trực tiếp. Không cần gọi toString() rồi tìm số bằng regex để chuyển ngược về BigDecimal.

Với dữ liệu JSON, parse một lần thành DTO hoặc JsonNode rồi truyền cấu trúc đó qua các tầng xử lý. Tránh parse lại cùng văn bản ở nhiều thành phần nếu schema và vòng đời dữ liệu cho phép tái sử dụng object đã kiểm tra.

Tuy nhiên, không phải lúc nào cũng nên giữ toàn bộ cấu trúc đã parse. Với tệp rất lớn hoặc luồng sự kiện liên tục, parser streaming có thể phát từng record để ứng dụng xử lý rồi giải phóng, giúp giới hạn bộ nhớ.

## 10. Bảo mật và độ tin cậy

Regex, parser và xử lý trực tiếp đều có rủi ro nếu đầu vào không đáng tin cậy.

### Rủi ro của regex

- Mẫu backtracking mơ hồ có thể gây ReDoS.
- Ghép trực tiếp dữ liệu người dùng vào regex có thể làm thay đổi mẫu.
- Regex kiểm tra hình thức không bảo đảm giá trị hợp lệ về ngữ nghĩa.
- Mẫu quá rộng có thể chấp nhận đầu vào ngoài ý muốn.

Giới hạn độ dài đầu vào, dùng Pattern.quote() khi cần khớp văn bản literal, tránh lượng từ lồng nhau mơ hồ và kiểm thử trường hợp gần khớp.

### Rủi ro của parser

- Đầu vào quá sâu hoặc quá lớn có thể gây cạn stack, heap hoặc CPU.
- Parser cấu hình không an toàn có thể cho phép truy cập tài nguyên hoặc gọi chức năng không mong muốn.
- XML parser cần được cấu hình để ngăn truy cập external entity khi xử lý dữ liệu không tin cậy.
- JSON/YAML parser có thể có giới hạn riêng về độ sâu, số phần tử, alias hoặc kích thước.
- Grammar mơ hồ hoặc error recovery không phù hợp có thể tạo AST không như mong đợi.

Hãy cấu hình giới hạn kích thước, độ sâu, thời gian và tính năng parser; không bật các khả năng thực thi hoặc truy cập ngoài nếu không cần.

### Rủi ro khi xử lý cấu trúc trực tiếp

- Dữ liệu có thể thiếu trường, null hoặc sai kiểu.
- Kiểu dữ liệu có thể hợp lệ về cú pháp nhưng không hợp lệ về nghiệp vụ.
- Một object mutable có thể bị thay đổi sau khi validation.
- Dữ liệu đến từ nhiều nguồn có thể có quy tắc chuẩn hóa khác nhau.

Kiểm tra schema và kiểu dữ liệu, áp dụng validation ở ranh giới tin cậy, và tránh để object chưa hợp lệ đi sâu vào phần xử lý nghiệp vụ.

## 11. Quy trình quyết định

Có thể dùng các câu hỏi sau để chọn công cụ:

1. **Đầu vào đã có cấu trúc chưa?** Nếu đã là object, DTO, collection hoặc AST, xử lý trực tiếp theo kiểu và trường.
2. **Nếu là văn bản, mẫu có phẳng và cục bộ không?** Nếu có, regex có thể đủ.
3. **Có lồng nhau, đệ quy hoặc độ ưu tiên không?** Nếu có, chọn parser hoặc thư viện chuyên dụng.
4. **Định dạng đã có chuẩn và thư viện không?** Ưu tiên parser tương ứng thay vì tự viết regex để mô phỏng grammar.
5. **Cần báo lỗi đến mức nào?** Nếu cần vị trí, loại lỗi và phục hồi, parser thường phù hợp hơn.
6. **Có cần kiểm tra ý nghĩa nghiệp vụ không?** Thực hiện validation trên cấu trúc đã parse, không trộn hết vào regex.
7. **Dữ liệu lớn hoặc đến liên tục không?** Xem parser streaming và xử lý từng record thay vì materialize toàn bộ.
8. **Rủi ro đầu vào là gì?** Giới hạn kích thước, độ sâu, thời gian và khả năng gây backtracking hoặc cạn tài nguyên.

Một thiết kế thường gặp là regex nhận diện token đơn giản, parser xây cấu trúc, validator kiểm tra ngữ nghĩa, rồi bộ xử lý thao tác trực tiếp trên object/AST. Đây là các lớp có trách nhiệm riêng và có thể được kiểm thử độc lập.

## 12. Kiểm thử lựa chọn đã dùng

Không chỉ kiểm thử trường hợp thành công. Hãy kiểm tra cả ranh giới của công cụ:

- **Regex:** chuỗi rỗng, tiền tố/hậu tố thừa, ký tự Unicode, newline, chuỗi gần khớp dài, nhóm tùy chọn và nhiều kết quả.
- **Parser:** cú pháp hợp lệ, token thiếu, dấu phân cách thừa, lồng nhau sâu, escape sai, input bị cắt giữa chừng và thông báo vị trí lỗi.
- **Xử lý cấu trúc:** trường thiếu, null, sai kiểu, collection rỗng, phần tử trùng, giá trị vượt miền và object đã bị thay đổi.
- **Validation:** quy tắc liên trường, quy tắc nghiệp vụ, dữ liệu không nhất quán và phiên bản schema.
- **Hiệu năng:** dữ liệu nhỏ/lớn, phân bố bất thường, thời gian parse, bộ nhớ đỉnh, số lần cấp phát và số lần duyệt.

Nếu thay regex bằng parser hoặc chuyển xử lý từ chuỗi sang object, hãy dùng cùng bộ dữ liệu kiểm thử để so sánh kết quả. Đặc biệt kiểm tra các trường hợp trước đây được chấp nhận hoặc bị từ chối; thay đổi công cụ có thể làm thay đổi ranh giới ngữ nghĩa.

## Ghi nhớ

Chọn regex khi cần nhận diện mẫu văn bản cục bộ; chọn parser khi cần hiểu grammar và cấu trúc lồng nhau; chọn xử lý trực tiếp khi dữ liệu đã có kiểu hoặc đã được parse thành object, collection hay AST. Ba cách có thể kết hợp theo chuỗi parse → validate → process. Hãy đặt mỗi công cụ đúng lớp công việc, dùng parser chuyên dụng cho định dạng chuẩn, và kiểm tra hiệu năng cùng giới hạn tài nguyên với dữ liệu thực tế.
