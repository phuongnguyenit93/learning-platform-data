# Chèn biểu thức, template hoặc quy tắc qua dữ liệu không tin cậy

Trong lập trình khai báo, ứng dụng thường nhận một mô tả rồi chuyển nó cho engine để diễn giải: câu truy vấn, biểu thức điều kiện, template hiển thị, rule nghiệp vụ hoặc cấu hình. Cách làm này linh hoạt vì người dùng có thể mô tả điều họ muốn mà không phải viết toàn bộ thuật toán. Nhưng nếu dữ liệu không tin cậy bị ghép vào phần cú pháp rồi được engine phân tích như mã, dữ liệu có thể thay đổi ý nghĩa chương trình.

Đó là nhóm lỗi injection. Vấn đề cốt lõi không nằm ở việc dữ liệu có chứa ký tự đặc biệt hay không; vấn đề nằm ở việc ứng dụng để dữ liệu vượt qua ranh giới từ giá trị thành cú pháp thực thi. Một tên khách hàng, giá trị bộ lọc hoặc nội dung mô tả có thể trở thành một phần của biểu thức, template hoặc quy tắc nếu ứng dụng nối chuỗi rồi parse lại.

Bài học tập trung vào cách nhận diện ranh giới tin cậy, giữ cấu trúc thực thi do ứng dụng kiểm soát, truyền dữ liệu qua binding an toàn và giới hạn quyền của engine. Các ví dụ dùng SQL, Java expression engine, template engine và rule DSL để chỉ ra những điểm cần kiểm soát trong một hệ thống khai báo.

## 1. Injection trong hệ thống khai báo là gì?

Injection xảy ra khi đầu vào không tin cậy được diễn giải như một phần của ngôn ngữ thực thi thay vì chỉ là dữ liệu. Engine có thể là database, expression evaluator, template renderer, rule engine hoặc bộ phân tích cấu hình.

Một luồng rủi ro thường có dạng:

~~~text
Untrusted input
      |
      v
String concatenation / dynamic source generation
      |
      v
Parser or execution engine
      |
      v
Unexpected expression, query, template or rule
      |
      v
Data exposure, unauthorized action or resource exhaustion
~~~

Ví dụ, ứng dụng cho phép người dùng lọc đơn hàng theo một biểu thức. Nếu ứng dụng nối nội dung người dùng vào chuỗi biểu thức rồi gửi chuỗi đó cho evaluator, người dùng có thể tác động đến cấu trúc biểu thức. Tương tự, nếu nội dung người dùng được đưa vào template source, template engine có thể coi nó là chỉ thị cần thực thi.

### 1.1. Phân biệt dữ liệu và cú pháp

Giả sử một quy tắc đáng tin cậy có dạng:

~~~text
order.total >= minimumAmount
~~~

Trong đó:

- Cấu trúc so sánh và tên thuộc tính do ứng dụng hoặc người có quyền quản lý quy tắc xác định.
- Giá trị minimumAmount có thể đến từ người dùng hoặc cấu hình.

Nếu minimumAmount được truyền như một giá trị có kiểu, nó vẫn là dữ liệu. Nếu ứng dụng nối chuỗi người dùng vào source expression rồi parse lại, người dùng có thể làm thay đổi cú pháp.

Nguyên tắc an toàn là giữ source code, template và cấu trúc truy vấn trong vùng tin cậy; truyền giá trị động qua tham số, biến hoặc API dữ liệu riêng.

### 1.2. Các dạng injection thường gặp

| Dạng | Engine diễn giải | Rủi ro điển hình |
|---|---|---|
| SQL injection | SQL parser của database | Đọc/sửa dữ liệu ngoài điều kiện dự kiến |
| Expression language injection | SpEL, OGNL, JEXL hoặc evaluator khác | Đọc thuộc tính ngoài phạm vi, gọi hàm hoặc truy cập tài nguyên |
| Server-side template injection | Template engine | Thực thi biểu thức trong quyền của ứng dụng |
| Rule injection | Rule engine hoặc DSL nghiệp vụ | Thay đổi điều kiện, hành động hoặc thứ tự ưu tiên |
| Query/filter injection | Query builder, search DSL, NoSQL engine | Mở rộng tập dữ liệu hoặc thay đổi logic lọc |
| Configuration injection | Parser hoặc binder cấu hình | Thay đổi endpoint, quyền, bean hoặc hành vi runtime |

Tên gọi khác nhau nhưng điểm chung là dữ liệu đi vào vị trí cú pháp mà không có kiểm soát phù hợp.

## 2. Xác định ranh giới tin cậy

Trước khi chọn biện pháp phòng vệ, cần biết dữ liệu đến từ đâu và ai có quyền thay đổi nó.

Nguồn không tin cậy có thể gồm:

- Form, query parameter, header và request body.
- File CSV, Excel, JSON, XML hoặc YAML do người dùng tải lên.
- Message từ queue hoặc event bus.
- Dữ liệu đồng bộ từ đối tác.
- Bản ghi trong database do người dùng trước đó tạo.
- Rule hoặc template được chỉnh sửa bởi người không có quyền phát hành.
- Biến môi trường hoặc secret được cung cấp sai nguồn.

Dữ liệu trong database không tự động trở thành đáng tin cậy. Nếu người dùng có thể ghi dữ liệu đó, nó vẫn mang nguồn gốc không tin cậy khi được đưa vào expression hoặc template engine.

### 2.1. Mô hình luồng dữ liệu

Có thể phân loại dữ liệu theo nguồn:

~~~text
External input
    |
    v
Validation and normalization
    |
    v
Typed application value
    |
    +----> Parameter binding
    |
    +----> Safe template variable
    |
    +----> Domain object / rule fact
~~~

Việc kiểm tra đầu vào giúp xác minh kiểu, miền giá trị và định dạng. Nó không thay thế parameter binding hoặc context-specific escaping. Một chuỗi hợp lệ về định dạng vẫn có thể nguy hiểm nếu được diễn giải thành cú pháp.

### 2.2. Taint và provenance

Taint tracking là cách theo dõi dữ liệu có nguồn gốc không tin cậy qua các bước xử lý. Provenance ghi lại dữ liệu đến từ đâu, ai tạo, phiên bản nào và được biến đổi như thế nào.

Một ứng dụng có thể gắn metadata cho rule hoặc template:

- Người tạo và người phê duyệt.
- Nguồn nhập: giao diện quản trị, API hay file.
- Thời điểm tạo và phát hành.
- Phiên bản grammar hoặc engine.
- Hash của source đã duyệt.
- Phạm vi tenant hoặc môi trường được phép dùng.

Metadata không tự làm source an toàn, nhưng giúp kiểm soát ai được đưa nội dung vào engine và hỗ trợ điều tra khi có hành vi bất thường.

## 3. SQL injection và parameterized query

SQL injection xảy ra khi ứng dụng ghép dữ liệu vào chuỗi SQL rồi gửi chuỗi hoàn chỉnh cho database parser.

### 3.1. Tránh nối chuỗi SQL

Ví dụ không an toàn:

~~~java
String sql =
    "SELECT id, email FROM users WHERE email = '" + email + "'";

Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Biến email là dữ liệu nhưng đã được đưa trực tiếp vào source SQL. Ký tự trong giá trị có thể làm thay đổi cách parser hiểu câu lệnh.

### 3.2. Dùng PreparedStatement

~~~java
String sql =
    "SELECT id, email FROM users WHERE email = ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
ResultSet result = statement.executeQuery();
~~~

Database nhận cấu trúc câu lệnh và giá trị tham số theo hai vai trò riêng. Giá trị email không được parse lại như một phần cú pháp SQL.

Với ORM hoặc repository, dùng query parameter tương tự:

~~~java
@Query("select u from User u where u.email = :email")
Optional<User> findByEmail(@Param("email") String email);
~~~

Tên property và cấu trúc query thuộc source đáng tin cậy; email được bind như một giá trị.

### 3.3. Parameter không thay thế được identifier

Placeholder thường chỉ bind giá trị, không thể dùng thay tên bảng, tên cột, từ khóa hoặc hướng sắp xếp.

Ví dụ yêu cầu sort theo cột do người dùng chọn cần ánh xạ qua allowlist:

~~~java
Map<String, String> allowedSortColumns = Map.of(
    "created", "created_at",
    "amount", "total_amount",
    "status", "status"
);

String column = requestedSort == null
    ? null
    : allowedSortColumns.get(requestedSort);
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

if (!"asc".equalsIgnoreCase(requestedDirection)
        && !"desc".equalsIgnoreCase(requestedDirection)) {
    throw new IllegalArgumentException("Unsupported sort direction");
}

String direction = "desc".equalsIgnoreCase(requestedDirection)
    ? "DESC"
    : "ASC";

String sql = "SELECT id, total_amount FROM orders ORDER BY "
    + column + " " + direction;
~~~

Trong ví dụ, tên cột và hướng sắp xếp được chọn từ tập giá trị cố định do ứng dụng định nghĩa. Không đưa trực tiếp identifier tùy ý từ request vào câu SQL.

### 3.4. Query builder và NoSQL

Criteria API, query DSL hoặc builder có kiểu giúp giảm việc nối chuỗi, nhưng không tự động bảo đảm an toàn nếu ứng dụng cho người dùng truyền tên field, toán tử hoặc fragment tùy ý.

Nên:

- Dùng schema field được allowlist.
- Ánh xạ toán tử công khai sang enum nội bộ.
- Giới hạn độ sâu và số điều kiện.
- Kiểm tra kiểu của từng toán hạng.
- Từ chối operator hoặc function không được hỗ trợ.
- Giới hạn số hàng và thời gian truy vấn.

Với NoSQL, không nhận nguyên một query object tùy ý rồi chuyển thẳng cho driver nếu người dùng chỉ cần lọc một số trường. Hãy chuyển request thành query model có kiểu và tập phép toán giới hạn.

## 4. Expression language injection

Expression language giúp mô tả điều kiện hoặc phép tính ngắn gọn. Ví dụ:

~~~text
order.total >= minimumAmount
and customer.active == true
~~~

Engine có thể đọc thuộc tính, gọi function hoặc truy cập object tùy khả năng được cấu hình. Nếu source expression đến từ người dùng, quyền của engine trở thành một phần của bề mặt tấn công.

### 4.1. Rủi ro khi nối chuỗi biểu thức

Ví dụ không an toàn:

~~~java
String source =
    "customer.email == '" + inputEmail + "'";

Expression expression = parser.parseExpression(source);
Boolean matches = expression.getValue(context, Boolean.class);
~~~

Input được nối vào source trước khi parse. Nếu input chứa thành phần cú pháp, biểu thức cuối cùng có thể khác với điều mà ứng dụng định kiểm tra.

### 4.2. Giữ expression đáng tin cậy, bind giá trị riêng

~~~java
String trustedSource = "email == #requestedEmail";

Expression expression = parser.parseExpression(trustedSource);
EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();

context.setVariable("requestedEmail", inputEmail);

Boolean matches = expression.getValue(
    context,
    customer,
    Boolean.class
);
~~~

Ví dụ minh họa với Spring Expression Language: source do ứng dụng kiểm soát; inputEmail được gắn thành biến có kiểu dữ liệu. SimpleEvaluationContext có bề mặt chức năng hạn chế hơn StandardEvaluationContext, nhưng vẫn cần kiểm tra property accessor, function và cách expose object theo đúng nhu cầu.

Nếu người dùng cần tự xây điều kiện, nên cung cấp form hoặc AST builder có kiểu thay vì cho họ gửi source expression tổng quát.

### 4.3. Hạn chế quyền của evaluator

Một expression engine nên chỉ được cấp các khả năng thật sự cần:

- Chỉ đọc các thuộc tính được công bố.
- Chỉ gọi các function thuần trong allowlist.
- Không truy cập class hoặc reflection tùy ý.
- Không tạo object tùy ý.
- Không truy cập bean container hoặc application context.
- Không đọc file, environment variable hoặc secret.
- Không mở kết nối mạng hoặc database trực tiếp.
- Không sửa trạng thái domain object.

Không nên đưa toàn bộ Spring ApplicationContext, service locator hoặc object có quyền cao làm root object của expression.

## 5. Sandbox không phải biện pháp duy nhất

Sandbox giới hạn khả năng thực thi của source. Tuy nhiên, một evaluator bị giới hạn vẫn có thể tiêu tốn tài nguyên hoặc đọc quá nhiều dữ liệu nếu API được expose quá rộng.

Một lớp bảo vệ nhiều tầng gồm:

1. Chỉ nhận source từ người có quyền.
2. Giới hạn grammar và kích thước source.
3. Parse thành AST và kiểm tra node được phép.
4. Giới hạn property accessor và function.
5. Giới hạn thời gian, số bước hoặc chi phí đánh giá.
6. Chạy trong process hoặc service có quyền tối thiểu nếu rủi ro cao.
7. Ghi audit và theo dõi hành vi bất thường.

### 5.1. Allowlist AST node

Nếu ứng dụng hỗ trợ một DSL do người dùng định nghĩa, có thể kiểm tra AST sau parse:

~~~text
Allowed:
    BooleanLiteral
    NumberLiteral
    StringLiteral
    PropertyReference from approved schema
    Comparison
    AND / OR / NOT
    ApprovedPureFunction

Rejected:
    ArbitraryMethodCall
    ConstructorCall
    ClassReference
    Reflection
    Assignment
    FileOrNetworkAccess
~~~

Danh sách cụ thể phụ thuộc DSL. Việc kiểm tra AST cần diễn ra trước khi đánh giá và phải từ chối node không nhận diện, không được âm thầm bỏ qua.

### 5.2. Property accessor có giới hạn

Một property path như customer.address.city có thể vô tình đi qua object graph rộng. Nên:

- Công bố schema dữ liệu rõ ràng.
- Chỉ expose field cần thiết.
- Không expose getter có side effect.
- Giới hạn độ sâu property path.
- Chặn truy cập class metadata và internal fields.
- Trả về projection chỉ đọc thay vì domain entity đầy đủ.

### 5.3. Capability security

Capability security cấp cho một thành phần đúng những quyền nó cần. Ví dụ, evaluator điều kiện giảm giá chỉ cần đọc customer tier và order total; nó không cần quyền ghi database, gửi email hoặc gọi payment API.

Tách evaluator khỏi service có tác dụng phụ giúp nếu biểu thức bị lạm dụng, hậu quả vẫn bị giới hạn trong tập capability được cấp.

## 6. Server-side template injection

Template engine kết hợp mẫu trình bày với dữ liệu. Template đáng tin cậy chứa placeholder; dữ liệu được truyền vào khi render.

Rủi ro xuất hiện khi nội dung người dùng được coi là template source và được parse như chỉ thị.

### 6.1. Phân biệt template source và template data

Mô hình an toàn:

~~~text
Trusted template:
    Hello, {{ customerName }}

Untrusted data:
    customerName = value supplied by customer

Renderer:
    parse trusted template
    bind customerName as data
    render with contextual escaping
~~~

Mô hình rủi ro:

~~~text
User input
    |
    v
Concatenate into template source
    |
    v
Parse and render the combined source
~~~

Nếu nội dung người dùng được parse như template, các cú pháp biểu thức hoặc directive trong chuỗi đó có thể được engine thực thi.

### 6.2. Không render lại output như template

Một lỗi thường gặp là:

1. Render template đáng tin cậy với dữ liệu.
2. Lấy kết quả đã render.
3. Đưa kết quả đó trở lại template engine để render lần hai.

Nếu dữ liệu ban đầu chứa ký hiệu template, lần render thứ hai có thể biến dữ liệu thành chỉ thị. Chỉ render source template đã được kiểm soát; không parse lại output hoặc nội dung người dùng.

### 6.3. Auto-escaping phải đúng ngữ cảnh

HTML escaping giúp giảm rủi ro khi chèn văn bản vào HTML text node, nhưng không phải encoding dùng chung cho mọi ngữ cảnh:

| Ngữ cảnh | Kiểm soát cần dùng |
|---|---|
| HTML text | HTML escaping |
| HTML attribute | Attribute-safe encoding và quote attribute |
| JavaScript | Tránh nội suy trực tiếp; dùng serializer tạo dữ liệu JS an toàn |
| CSS | Không đưa giá trị tùy ý vào CSS; dùng allowlist/token |
| URL | Parse URL, allowlist scheme/host và encode từng thành phần |
| Raw HTML | Sanitizer có allowlist nếu thực sự phải hỗ trợ HTML |

Không nối chuỗi người dùng vào script, style, event handler hoặc URL điều hướng chỉ vì template engine có bật auto-escape.

SSTI và XSS là hai vấn đề khác nhau. SSTI xảy ra ở phía server khi template engine diễn giải source không tin cậy. XSS xảy ra khi trình duyệt nhận output có nội dung không an toàn và diễn giải nó như HTML hoặc script. Escape output đúng ngữ cảnh giúp phòng XSS, nhưng không làm cho việc parse template source không tin cậy trở nên an toàn; ngược lại, sandbox template không thay thế output encoding.

### 6.4. Kiểm soát quyền template engine

Template chỉ cần hiển thị dữ liệu nên không cần quyền gọi mọi method của object. Hãy expose view model đơn giản, không expose service, request context đầy đủ, file handle hoặc application context.

Nếu engine hỗ trợ sandbox hoặc restricted mode, cấu hình rõ:

- Không cho phép truy cập class.
- Không cho phép gọi method tùy ý.
- Không cho phép import hoặc include từ đường dẫn không kiểm soát.
- Không cho phép đọc file ngoài thư mục template.
- Không cho phép truy cập biến môi trường hoặc secret.

## 7. Rule injection trong hệ thống chính sách

Rule engine thường nhận các điều kiện và hành động:

~~~text
when order.total >= VND(500000)
and customer.tier == GOLD
then apply discount 10 percent
~~~

Rule có thể được lưu trong database, file cấu hình hoặc công cụ quản trị. Nếu người không có quyền có thể sửa rule source, họ có thể thay đổi quyết định nghiệp vụ mà không cần thay đổi mã ứng dụng.

### 7.1. Phân biệt người dùng dữ liệu và người quản lý quy tắc

Không phải mọi người dùng ứng dụng đều được quyền viết rule. Nên phân quyền riêng:

- Người dùng thông thường chỉ cung cấp fact như số tiền hoặc loại khách hàng.
- Người vận hành có thể chọn policy đã phát hành.
- Người quản trị rule có thể tạo bản nháp.
- Người phê duyệt có quyền publish phiên bản.
- Runtime chỉ nạp phiên bản đã được xác thực và phê duyệt.

Quyền tạo rule, phê duyệt rule và thực thi rule nên được tách biệt khi tác động nghiệp vụ lớn.

### 7.2. Rule DSL giới hạn

Một rule DSL an toàn có thể chỉ hỗ trợ:

- Fact có kiểu từ schema được công bố.
- So sánh số, chuỗi, enum và ngày giờ.
- AND, OR, NOT.
- Tập function thuần có allowlist.
- Kết quả thuộc một tập action đã định nghĩa.

Ví dụ, thay vì cho rule gọi method tùy ý, action có thể là ApplyDiscount, RequireManualReview hoặc RejectOrder. Application service sẽ diễn giải action đã được kiểm tra.

### 7.3. Validate trước khi publish

Trước khi một rule có hiệu lực, cần:

1. Parse source.
2. Kiểm tra AST node được phép.
3. Resolve field và function theo schema.
4. Type-check toán hạng và kết quả.
5. Validate giới hạn nghiệp vụ.
6. Kiểm tra độ phức tạp và chu trình nếu DSL có tham chiếu rule.
7. Chạy bộ test mẫu và test hồi quy.
8. Lưu phiên bản, người phê duyệt và hash source.
9. Publish qua quy trình có audit.

Runtime nên nạp artifact đã validate thay vì parse một chuỗi tùy ý mỗi lần nhận request.

### 7.4. Versioning và rollback rule

Rule có thể tác động giá, quyền truy cập hoặc quyết định tài chính. Cần lưu:

- Version và trạng thái draft/approved/published/retired.
- Người tạo, người phê duyệt.
- Thời điểm có hiệu lực.
- Schema và engine version tương thích.
- Test cases đã chạy.
- Hash của source và artifact.

Nếu rule mới gây lỗi, hệ thống cần có khả năng quay về phiên bản đã biết tốt. Không sửa đè một rule đã phát hành mà không lưu lịch sử.

## 8. Injection qua cấu hình và file dữ liệu

Cấu hình khai báo có thể quyết định endpoint, bean, quyền truy cập, function hoặc template được nạp. Vì vậy, file cấu hình do nguồn không tin cậy cung cấp có thể thay đổi hành vi ứng dụng.

### 8.1. Parse dữ liệu thành cấu trúc an toàn

Với JSON hoặc YAML, dùng parser an toàn và bind vào schema có kiểu. Không dùng cơ chế deserialize cho phép khởi tạo class tùy ý từ dữ liệu bên ngoài.

Nên kiểm tra:

- Schema và version.
- Tên field được phép.
- Kiểu dữ liệu và giới hạn kích thước.
- Giá trị enum hoặc URI theo allowlist.
- Không có key trùng gây cách diễn giải khác nhau.
- Không cho cấu hình người dùng chọn class hoặc bean tùy ý.

### 8.2. Cấu hình không nên trở thành mã thực thi

Một file cấu hình có thể chỉ định:

~~~yaml
discount:
  rate: 0.10
  maximum: 100000
~~~

Đây là dữ liệu có kiểu. Nếu hệ thống mở rộng để nhận một field source expression rồi đánh giá nội dung đó, file cấu hình đã trở thành một kênh phát hành mã. Kênh này cần quyền, kiểm tra, sandbox và audit tương đương một hệ thống quản lý code.

### 8.3. Không tin dữ liệu chỉ vì nó được lưu nội bộ

Rule hoặc template trong database vẫn có thể do người dùng gửi lên trước đó. Khi lấy lại, không được bỏ qua kiểm tra chỉ vì dữ liệu đã được lưu lâu ngày hoặc nằm trong bảng nội bộ.

Có thể lưu trạng thái validation và artifact đã compile, nhưng khi grammar, engine hoặc schema thay đổi, cần xác minh lại tính tương thích trước khi thực thi.

## 9. Kiểm soát tài nguyên và từ chối dịch vụ

Một biểu thức không cần truy cập file hoặc gọi mạng vẫn có thể làm hệ thống chậm bằng cách tạo tính toán quá lớn.

Các nguồn tiêu hao thường gặp:

- Biểu thức lồng nhau quá sâu.
- Nhiều phép toán hoặc function call.
- Đệ quy hoặc tham chiếu rule vòng.
- Regex có backtracking quá lớn.
- Truy vấn không giới hạn hàng.
- Template lặp qua collection rất lớn.
- Join hoặc aggregate trên tập dữ liệu quá rộng.
- Parse lại source giống nhau ở mọi request.

### 9.1. Đặt giới hạn tường minh

Tùy engine, có thể giới hạn:

| Tài nguyên | Ví dụ kiểm soát |
|---|---|
| Kích thước source | Số byte hoặc ký tự tối đa |
| AST | Số node và độ sâu tối đa |
| Đánh giá | Deadline hoặc instruction budget |
| Function | Số lần gọi và tập function cho phép |
| Collection | Số phần tử tối đa |
| Regex | Engine an toàn, timeout hoặc giới hạn pattern |
| Query | Timeout, row limit và pagination |
| Template | Số vòng lặp, độ sâu include và kích thước output |
| Bộ nhớ | Giới hạn heap/process hoặc worker |

Không phải engine nào cũng hỗ trợ instruction budget. Khi không có giới hạn nội bộ đáng tin cậy, có thể cần chạy trong worker/process riêng với timeout và giới hạn tài nguyên ở cấp hệ điều hành hoặc nền tảng.

### 9.2. Regex và catastrophic backtracking

Regex do người dùng cung cấp có thể có cấu trúc khiến một số engine backtrack theo số bước tăng rất nhanh với đầu vào nhất định. Điều này có thể làm một request tiêu thụ CPU kéo dài.

Nếu cho phép regex tùy chỉnh:

- Giới hạn chiều dài pattern và dữ liệu đầu vào.
- Chọn engine có đặc tính thời gian phù hợp.
- Dùng timeout nếu thư viện hỗ trợ đáng tin cậy.
- Tránh cho phép pattern không cần thiết.
- Đo thời gian và ghi nhận pattern gây chậm mà không log dữ liệu nhạy cảm.

### 9.3. Parse và compile một lần

Với source đáng tin cậy và được version hóa, có thể parse/compile một lần rồi tái sử dụng artifact. Cache cần được khóa theo:

- Hash source.
- Grammar hoặc engine version.
- Schema/type environment.
- Function registry và policy version.
- Tenant hoặc security context nếu artifact có phụ thuộc.

Không dùng cache key chỉ dựa trên chuỗi source nếu cùng source có thể được đánh giá với quyền hoặc schema khác nhau.

## 10. Cô lập tenant và quyền thực thi

Trong ứng dụng nhiều tenant, rule hoặc template của tenant A không được đọc dữ liệu hay artifact riêng của tenant B.

Biện pháp cần xem xét:

- Gắn tenant identity vào mọi truy vấn lấy rule và dữ liệu.
- Không cho expression tự chọn tenant hoặc datasource.
- Scope cache theo tenant và version.
- Không chia sẻ mutable evaluation context giữa các tenant.
- Giới hạn function và schema theo tenant nếu cần.
- Audit ai đã tạo, đọc, publish hoặc chạy rule.

Không dựa vào việc source có tên tenant trong nội dung để quyết định quyền. Tenant scope phải được áp đặt từ application context đáng tin cậy.

### 10.1. Quyền tối thiểu của runtime

Evaluator nên chạy với identity chỉ có quyền đọc dữ liệu cần thiết và trả về kết quả hạn chế. Việc ghi dữ liệu hoặc thực hiện action cần qua service riêng có authorization, validation và transaction boundary rõ ràng.

Nếu rule engine có thể trực tiếp gọi mọi service, việc kiểm soát quyền sẽ khó hơn và một rule sai có thể tạo tác động vượt phạm vi dự kiến.

## 11. Xử lý lỗi và audit

Thông báo lỗi từ parser hoặc evaluator có thể chứa source fragment, tên class, đường dẫn file hoặc chi tiết nội bộ. Không trả stack trace và thông tin môi trường cho người dùng cuối.

Nên tách:

- Diagnostic thân thiện cho người tạo rule.
- Mã lỗi ổn định cho client.
- Log kỹ thuật có quyền truy cập hạn chế.
- Audit event cho hành động tạo, sửa, duyệt và chạy rule.

Audit có thể ghi:

- Rule/template/query version.
- Người hoặc service khởi tạo.
- Tenant và request correlation ID.
- Thời gian bắt đầu/kết thúc.
- Kết quả hoặc reason code.
- Trạng thái giới hạn tài nguyên.
- Hash artifact.

Không ghi secret, token, dữ liệu cá nhân nhạy cảm hoặc toàn bộ input nếu không cần thiết. Cần có retention và access policy cho audit log.

## 12. Kiểm thử phòng vệ injection

Kiểm thử cần xác minh cả dữ liệu hợp lệ, đầu vào bất thường và ranh giới quyền.

### 12.1. Test parameter binding

- Giá trị chứa dấu nháy vẫn được xem là dữ liệu.
- Giá trị không thể thêm điều kiện SQL.
- Sort field ngoài allowlist bị từ chối.
- Toán tử query không hỗ trợ bị từ chối.
- NULL và kiểu dữ liệu được xử lý đúng.

### 12.2. Test expression evaluator

- Source expression chỉ đến từ nguồn được phép.
- Biến đầu vào được bind riêng.
- Property ngoài schema không truy cập được.
- Method call hoặc class reference bị từ chối nếu không được hỗ trợ.
- Assignment và function ngoài allowlist bị từ chối.
- Expression quá sâu hoặc quá lớn bị giới hạn.
- Timeout không làm treo worker hoặc request thread vô hạn.

### 12.3. Test template engine

- Nội dung người dùng được render như dữ liệu.
- Template source chỉ được lấy từ kho đã kiểm soát.
- Output được escape theo đúng ngữ cảnh.
- Raw HTML chỉ đi qua sanitizer có allowlist.
- Include/import không thể truy cập đường dẫn tùy ý.
- Không render lại output như template source.

### 12.4. Test rule lifecycle

- Người dùng không có quyền không thể publish rule.
- Rule không hợp lệ không được kích hoạt.
- Rule đã duyệt không bị sửa đè mà không tạo version mới.
- Runtime chỉ tải trạng thái published.
- Rollback version hoạt động.
- Tenant không đọc hoặc chạy rule của tenant khác.
- Audit ghi lại actor và version.

### 12.5. Fuzz và property-based testing

Fuzz testing có thể tạo nhiều biến thể đầu vào gồm Unicode, ký tự phân cách, chuỗi dài, cấu trúc lồng nhau và dữ liệu thiếu. Mục tiêu là phát hiện parser crash, bypass validation, lỗi canonicalization và tiêu hao tài nguyên bất thường.

Property-based test có thể xác minh các bất biến như:

- Dữ liệu truyền qua parameter binding không thay đổi cấu trúc query.
- Giá trị người dùng không thể truy cập property ngoài schema.
- AST không chứa node ngoài allowlist sau validation.
- Template data không làm tăng số directive được thực thi.
- Hai tenant không thể truy xuất artifact của nhau.

Không chỉ kiểm tra rằng request bị từ chối; hãy kiểm tra hệ thống không thực hiện side effect trước khi từ chối.

## 13. Quy trình xử lý một biểu thức hoặc rule không tin cậy

Một pipeline an toàn có thể gồm:

~~~text
Receive source or structured request
              |
              v
Authenticate and authorize author
              |
              v
Validate size, format and schema
              |
              v
Parse with restricted grammar
              |
              v
Resolve names against approved schema
              |
              v
Type check and inspect AST
              |
              v
Apply resource and capability limits
              |
              v
Approve, version and store artifact
              |
              v
Evaluate with typed data bindings
              |
              v
Validate result and authorize action
              |
              v
Audit outcome
~~~

Không phải mọi hệ thống cần đủ mọi bước. Với template tĩnh, có thể không có bước type check; với query builder có kiểu, AST có thể được tạo từ API thay vì source text. Nhưng các nguyên tắc về authorization, giới hạn, binding và kiểm soát side effect vẫn cần được giữ.

### 13.1. Không thực thi ngay khi parse thành công

Parse thành công chỉ chứng minh source phù hợp grammar. Nó không chứng minh:

- Tên được tham chiếu tồn tại và được phép.
- Kiểu dữ liệu tương thích.
- Function không có side effect.
- Rule phù hợp chính sách nghiệp vụ.
- Chi phí đánh giá nằm trong giới hạn.
- Người gửi có quyền phát hành.

Validation ngữ nghĩa, kiểm tra quyền và giới hạn tài nguyên phải hoàn tất trước khi runtime thực thi.

### 13.2. Kết quả rule không tự cấp quyền

Rule có thể trả về action như Approve hoặc Reject, nhưng application service vẫn phải kiểm tra authorization và invariant nghiệp vụ. Không để một rule do người dùng chỉnh sửa tự cấp quyền vượt qua access control.

## 14. Những lỗi thiết kế thường gặp

**Nối dữ liệu người dùng vào SQL hoặc expression source.** Dữ liệu có thể trở thành cú pháp và thay đổi ý nghĩa.

**Cho người dùng nhập tên cột hoặc toán tử tùy ý.** Parameter binding không bảo vệ identifier; cần allowlist hoặc query model có kiểu.

**Cho expression truy cập toàn bộ object graph.** Getter, method hoặc object có quyền cao có thể mở rộng khả năng của evaluator.

**Tin rằng sandbox tự giải quyết mọi rủi ro.** Biểu thức vẫn có thể đọc quá nhiều dữ liệu hoặc tiêu hao CPU/bộ nhớ.

**Đưa nội dung người dùng vào template source.** Template engine có thể diễn giải nội dung đó thành directive.

**Chỉ bật HTML auto-escape rồi nội suy vào JavaScript hoặc URL.** Encoding phải phù hợp với đúng ngữ cảnh.

**Cho rule chạy ngay khi parse thành công.** Cần semantic validation, authorization, versioning và phê duyệt.

**Dùng cache chung cho mọi tenant.** Artifact hoặc context có thể rò rỉ schema, quyền hoặc dữ liệu giữa tenant.

**Bỏ giới hạn độ sâu và thời gian.** Source hợp lệ vẫn có thể gây từ chối dịch vụ.

**Log toàn bộ source và input.** Log có thể làm lộ dữ liệu cá nhân, secret hoặc logic nội bộ.

**Đánh giá rule với quyền ghi trực tiếp.** Một biểu thức sai có thể gây side effect ngoài phạm vi.

## 15. Checklist thiết kế

Trước khi đưa expression, template hoặc rule vào runtime, hãy xác minh:

- Source được tạo hoặc phê duyệt bởi ai?
- Dữ liệu không tin cậy có bị nối vào source không?
- Có API parameter binding hoặc structured AST không?
- Grammar và AST node nào được cho phép?
- Property, function và action nào được expose?
- Engine có quyền truy cập file, mạng, bean hoặc secret không?
- Có giới hạn source size, AST depth, thời gian, bộ nhớ và số hàng không?
- Output có được encode theo đúng context không?
- Rule có version, approval và audit không?
- Tenant scope và cache key có được cô lập không?
- Có test injection, fuzz, timeout và side effect không?
- Runtime có fail closed khi validation hoặc authorization thất bại không?

## 16. Nhìn theo lập trình khai báo

Lập trình khai báo tách mô tả khỏi cách thực thi, nhưng không có nghĩa mọi mô tả đều đáng tin cậy. Khi một hệ thống cho phép dữ liệu bên ngoài trở thành expression, template hoặc rule source, nó đang cho phép nguồn đó tham gia định nghĩa hành vi của runtime.

Ranh giới an toàn là: ứng dụng kiểm soát cấu trúc và khả năng thực thi; dữ liệu động được bind thành giá trị có kiểu; rule và template có quyền chỉnh sửa riêng; engine chạy với capability tối thiểu và giới hạn tài nguyên rõ ràng. Nếu cần cho người dùng tạo logic, hãy cung cấp một DSL có grammar giới hạn và AST được kiểm tra, thay vì một evaluator tổng quát có toàn quyền.

## 17. Kết luận

Injection trong biểu thức, template và rule xuất hiện khi dữ liệu không tin cậy được diễn giải thành cú pháp hoặc hành vi thực thi. Parameterized query, typed binding, context-specific escaping, AST allowlist, sandbox có quyền tối thiểu, versioning và resource limits là các lớp phòng vệ bổ sung cho nhau.

Một thiết kế an toàn phải kiểm soát cả ai được tạo source, engine có thể làm gì, dữ liệu nào được expose và chi phí thực thi ra sao. Kiểm thử cần chứng minh dữ liệu vẫn là dữ liệu, rule không vượt quyền, template không diễn giải lại nội dung người dùng và lỗi validation không tạo side effect. Nhờ vậy, hệ thống vẫn giữ được tính linh hoạt của lập trình khai báo mà không biến dữ liệu đầu vào thành quyền điều khiển runtime.
