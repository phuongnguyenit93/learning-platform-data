# Injection

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích injection là lỗi xảy ra khi dữ liệu không tin cậy bị diễn giải thành cú pháp hoặc lệnh của một thành phần xử lý phía sau.
- Xác định source, transformation, trust boundary và sink trong luồng dữ liệu.
- Phân biệt các họ injection và ánh xạ chúng tới Common Weakness Enumeration (CWE) phù hợp.
- Nhận diện SQL injection, OS command injection, code/eval injection, LDAP, NoSQL, XPath, template, expression-language, XSS, HTTP header và CSV/formula injection.
- Phân biệt injection với các điểm yếu liên quan như input validation, output encoding, XXE và SSRF.
- Chọn biện pháp phòng ngừa theo interpreter và output context: parameterized query, safe API, contextual encoding, allowlist và sandbox.
- Đánh giá rủi ro của dynamic query, shell invocation, template compilation, parser, plugin và third-party integration.
- Thiết kế least privilege, error handling, logging và monitoring để giảm tác động khi có lỗi.
- Kiểm thử injection bằng fixture và môi trường được phê duyệt, ghi nhận CWE mapping và bằng chứng khắc phục.

## 1. Injection là gì?

**Injection** là nhóm điểm yếu xảy ra khi ứng dụng đưa dữ liệu không tin cậy vào một câu lệnh, biểu thức, truy vấn, template hoặc cấu trúc giao thức mà thành phần phía sau sẽ diễn giải. Nếu dữ liệu không được tách biệt khỏi cú pháp, một phần input có thể bị hiểu thành điều khiển thay vì dữ liệu.

Ví dụ về interpreter hoặc thành phần xử lý:
- Database engine diễn giải SQL hoặc query language.
- Operating system shell diễn giải command và shell metacharacter.
- Runtime diễn giải source code hoặc expression.
- LDAP server diễn giải filter.
- XML/XPath engine diễn giải expression.
- Template engine diễn giải directive và expression.
- Browser diễn giải HTML, JavaScript, CSS và URL.
- HTTP client/server diễn giải header và protocol framing.
- Spreadsheet diễn giải nội dung cell bắt đầu bằng formula marker.

Một chuỗi ký tự do người dùng cung cấp có thể vô hại trong một context nhưng có ý nghĩa điều khiển trong context khác. Vì vậy, kiểm tra injection phải xét đúng interpreter, vị trí chèn dữ liệu và grammar của output.

### 1.1. Dữ liệu trở thành cú pháp như thế nào?

Một luồng phổ biến:

1. Người dùng gửi input qua form, API, file, message hoặc webhook.
2. Ứng dụng nhận input và có thể decode, normalize, concatenate hoặc transform.
3. Input đi qua một trust boundary.
4. Ứng dụng ghép input vào query, command, code, template hoặc header.
5. Interpreter phân tích chuỗi kết quả và thực thi theo grammar của nó.
6. Kết quả có thể vượt quyền dự kiến: đọc, sửa, xóa, thực thi hoặc tiết lộ dữ liệu.

### 1.2. Injection không chỉ là ký tự đặc biệt

Root cause thường là thiết kế trộn data với control. Một chuỗi có dấu nháy hoặc dấu ngoặc không tự động là lỗ hổng. Lỗ hổng xuất hiện khi ứng dụng cho phép input thay đổi cấu trúc hoặc ý nghĩa lệnh theo cách không được phép.

## 2. Vì sao injection thuộc attack surface?

Injection có thể xuất hiện ở bất kỳ điểm nào dữ liệu đi vào một interpreter hoặc parser. Bề mặt tấn công thường rộng hơn form đăng nhập hoặc ô tìm kiếm.

Nguồn dữ liệu có thể gồm:
- HTTP path, query string, header, cookie và request body.
- JSON, XML, YAML, CSV, multipart upload và file archive.
- Message queue, event stream, webhook và callback.
- Dữ liệu từ database, cache, search index hoặc data warehouse.
- Metadata từ cloud, container, orchestration và service discovery.
- Environment variable, command-line argument và configuration file.
- Dữ liệu do administrator hoặc operator nhập.
- Nội dung từ SaaS, partner API, plugin, package hoặc model output.
- Dữ liệu đã lưu từ request trước, được dùng lại trong tác vụ nền.

Sink có thể là:
- SQL/NoSQL query execution.
- Shell, process launcher hoặc operating system command.
- Dynamic code execution, eval hoặc script engine.
- HTML/JavaScript/CSS/URL rendering.
- Template hoặc expression engine.
- LDAP, XPath hoặc search query.
- HTTP header, response, redirect hoặc protocol message.
- Spreadsheet export hoặc document generation.
- XML parser, deserializer và các parser có external resource.

### 2.1. Hậu quả

- Đọc hoặc sửa dữ liệu ngoài quyền được cấp.
- Bypass authentication hoặc authorization.
- Thực thi lệnh dưới identity của ứng dụng.
- Đọc secret, file hoặc environment của process.
- Chiếm phiên người dùng hoặc thao túng giao diện.
- Gửi request tới hệ thống nội bộ qua thành phần xử lý.
- Làm sai lệch response, cache hoặc protocol.
- Tạo dữ liệu độc hại được lưu và kích hoạt khi người khác xem.
- Làm hỏng dữ liệu hoặc gây gián đoạn dịch vụ.

### 2.2. Bối cảnh module

Việc giảm injection cần kết hợp kiểm kê tài sản, điểm vào, luồng dữ liệu và trust boundary. Mỗi nguồn cần được nối với sink và owner tương ứng để ưu tiên gia cố, kiểm thử có phạm vi và theo dõi thay đổi.

## 3. Mô hình source-to-sink

Phân tích injection bắt đầu từ **source** (nguồn dữ liệu) và theo dõi tới **sink** (nơi dữ liệu được diễn giải).

- **Source:** nơi dữ liệu đi vào, ví dụ request parameter, upload, queue hoặc configuration.
- **Transformation:** decode, normalize, concatenate, serialize, template render hoặc format.
- **Validation:** kiểm tra type, range, syntax và business rule.
- **Sanitization/encoding:** chuyển dữ liệu thành representation an toàn cho context cụ thể.
- **Sink:** API hoặc interpreter tiêu thụ dữ liệu.
- **Trust boundary:** điểm thay đổi identity, quyền, network hoặc mức tin cậy.
- **Evidence:** code path, data flow, test case, log và version.

~~~mermaid
flowchart LR
    S[Untrusted source] --> N[Normalize and validate]
    N --> T[Application transformation]
    T --> B{Interpreter boundary}
    B -->|Unsafe concatenation| U[Query / command / template]
    B -->|Safe parameter or API| P[Data remains data]
    U --> X[Unexpected interpretation]
    P --> Y[Expected processing]
    X --> R[Security impact]
    Y --> O[Expected result]
~~~

Sơ đồ minh họa nguyên tắc. Validation có thể phát hiện input không hợp lệ nhưng không thay thế parameterization hoặc contextual encoding tại sink.

### 3.1. Source không nhất thiết là user trực tiếp

Dữ liệu từ database, queue hoặc partner có thể bắt nguồn từ người dùng trước đó. Khi dữ liệu được lưu rồi sử dụng lại, nó vẫn cần được xem là untrusted nếu chưa có bảo đảm về provenance và validation.

### 3.2. Sink có thể nằm ở service khác

Ứng dụng có thể chuyển input qua message broker tới worker, rồi worker mới gọi shell hoặc query database. Trace source qua asynchronous flow và downstream service.

### 3.3. Một input có thể tới nhiều sink

Tên file có thể được dùng trong path, log, SQL metadata và HTTP header. Mỗi sink cần control riêng; encoding phù hợp với HTML không bảo vệ shell hoặc SQL.

## 4. Common Weakness Enumeration và cách mapping

**Common Weakness Enumeration (CWE)** là hệ thống phân loại các loại điểm yếu phần mềm và phần cứng. CWE giúp nhóm phát hiện, mô tả nguyên nhân, so sánh finding và theo dõi remediation.

Injection có một weakness tổng quát và nhiều weakness chuyên biệt theo interpreter hoặc context.

| CWE | Tên weakness thường dùng | Context |
|---|---|---|
| CWE-74 | Improper Neutralization of Special Elements in Output Used by a Downstream Component (Injection) | Họ injection tổng quát |
| CWE-77 | Improper Neutralization of Special Elements used in a Command | Command construction |
| CWE-78 | Improper Neutralization of Special Elements used in an OS Command | OS command injection |
| CWE-79 | Improper Neutralization of Input During Web Page Generation (XSS) | HTML/browser output |
| CWE-89 | Improper Neutralization of Special Elements used in an SQL Command | SQL injection |
| CWE-90 | Improper Neutralization of Special Elements used in an LDAP Query | LDAP injection |
| CWE-93 | Improper Neutralization of CRLF Sequences | CRLF injection |
| CWE-94 | Improper Control of Generation of Code (Code Injection) | Dynamic code generation |
| CWE-95 | Improper Neutralization of Directives in Dynamically Evaluated Code | Eval injection |
| CWE-116 | Improper Encoding or Escaping of Output | Context encoding/escaping |
| CWE-643 | Improper Neutralization of Data within XPath Expressions | XPath injection |
| CWE-917 | Improper Neutralization of Special Elements used in an Expression Language Statement | Expression-language injection |
| CWE-943 | Improper Neutralization of Special Elements in Data Query Logic | NoSQL/query injection |
| CWE-1236 | Improper Neutralization of Formula Elements in a CSV File | CSV/formula injection |
| CWE-1336 | Improper Neutralization of Special Elements Used in a Template Engine | Server-side template injection |

Tên và quan hệ giữa CWE có thể thay đổi theo phiên bản catalog. Khi tạo finding chính thức, đối chiếu phiên bản CWE được tổ chức sử dụng và chọn weakness cụ thể nhất có bằng chứng.

### 4.1. CWE-74 là nhóm tổng quát

CWE-74 mô tả lỗi neutralization trong output được một downstream component diễn giải. Dùng weakness chuyên biệt khi có đủ bằng chứng về interpreter, chẳng hạn SQL, OS command hoặc template engine.

### 4.2. CWE-20 và CWE-116 là weakness liên quan

- CWE-20 (Improper Input Validation) liên quan khi input không được kiểm tra theo yêu cầu.
- CWE-116 (Improper Encoding or Escaping of Output) liên quan khi dữ liệu không được encode/escape đúng context.

Không gán CWE-20 cho mọi injection chỉ vì input chưa validate. Cần xác định nguyên nhân trực tiếp và weakness phù hợp với sink.

### 4.3. Mapping không chỉ dựa trên payload

Không chọn CWE chỉ vì một chuỗi test có ký tự đặc biệt. Cần chứng minh input có thể thay đổi grammar hoặc semantics của interpreter và gây tác động bảo mật.

## 5. Quy trình mapping một finding injection

Dùng một quy trình thống nhất để mapping từ evidence tới CWE.

### Bước 1: Xác định asset và behavior

Ghi application, endpoint/job, data store hoặc resource bị ảnh hưởng và hành vi được mong đợi.

### Bước 2: Xác định source

Ghi field, parameter, file, message, header hoặc configuration tạo ra dữ liệu. Xác định principal có thể kiểm soát source.

### Bước 3: Theo dõi transformation

Ghi decode, normalization, concatenation, escaping, serialization và mapping qua các service. Xác định nơi validation hoặc encoding được áp dụng.

### Bước 4: Xác định sink và interpreter

Ví dụ database driver, shell, template engine, browser parser, LDAP server hoặc spreadsheet consumer. Ghi version và API được gọi khi có thể.

### Bước 5: Xác định cách dữ liệu thay đổi grammar

So sánh behavior với input fixture hợp lệ và fixture kiểm thử an toàn. Xác định liệu input có làm thay đổi cấu trúc query, command, markup hoặc expression không.

### Bước 6: Xác định security impact

Đánh giá confidentiality, integrity, availability, authorization boundary và blast radius. Không phóng đại impact nếu chưa có bằng chứng.

### Bước 7: Chọn CWE

Chọn weakness cụ thể nhất được hỗ trợ bởi evidence. Dùng CWE tổng quát khi chưa đủ thông tin để phân loại sâu hơn và ghi rõ uncertainty.

### Bước 8: Ghi remediation

Nêu control tại sink, validation cần thiết, quyền runtime, test regression và owner chịu trách nhiệm.

### 5.1. Finding record mẫu

| Trường | Nội dung |
|---|---|
| Finding ID | Mã finding |
| Asset/component | Service, endpoint hoặc job |
| Source | Input có thể bị kiểm soát |
| Transformation | Các bước xử lý |
| Sink/interpreter | API hoặc parser nhận input |
| Trust boundary | Ranh giới liên quan |
| Evidence | Code path, test và observed behavior |
| Primary CWE | Weakness cụ thể nhất |
| Related CWE | Weakness nguyên nhân/liên quan nếu có |
| Impact | Dữ liệu, quyền hoặc dịch vụ bị ảnh hưởng |
| Root cause | Vì sao data/control bị trộn |
| Remediation | Parameterize, safe API, encode hoặc redesign |
| Regression test | Test ngăn tái diễn |
| Owner/status | Người xử lý và trạng thái |

## 6. SQL injection — CWE-89

SQL injection xảy ra khi input làm thay đổi cấu trúc SQL query được gửi tới database. Nguyên nhân thường là nối chuỗi input vào câu SQL hoặc xây dựng fragment không an toàn.

### 6.1. Attack surface

- Search, filter, sort và pagination.
- Login hoặc account lookup.
- Report builder và export.
- Admin console.
- Dynamic table/column selection.
- Stored procedure gọi dynamic SQL.
- Background job và import pipeline.
- ORM raw query hoặc query builder escape hatch.

### 6.2. Ví dụ anti-pattern

~~~java
String sql = "SELECT id, name FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);
~~~

Input được ghép trực tiếp vào SQL text. Nếu input có thể làm thay đổi grammar, database có thể diễn giải một phần dữ liệu thành biểu thức SQL.

### 6.3. Parameterized query

~~~java
String sql = "SELECT id, name FROM users WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
ResultSet rows = statement.executeQuery();
~~~

Parameterization tách giá trị khỏi SQL syntax. Database driver xử lý giá trị như data theo protocol/API của nó.

### 6.4. Dynamic identifier

Parameter thường không thay thế được tên table, column hoặc keyword. Với sort field hoặc report dimension:
- Dùng enum hoặc allowlist mapping từ input sang identifier cố định.
- Không ghép identifier tùy ý vào query.
- Kiểm tra quyền trên field/dataset được chọn.
- Không cho user điều khiển arbitrary SQL fragment.

### 6.5. ORM không tự động loại bỏ SQL injection

ORM thường parameterize query API chuẩn, nhưng raw SQL, string interpolation, dynamic order clause và custom expression vẫn có rủi ro. Review code path thực tế.

### 6.6. CWE mapping

- Primary: CWE-89 khi input thay đổi SQL command structure.
- Related: CWE-20 nếu thiếu validation là một nguyên nhân bổ sung; CWE-116 nếu encoding/neutralization sai trong context liên quan.
- Không gán CWE-89 cho mọi query bug; cần chứng minh injection vào SQL grammar.

## 7. OS command injection — CWE-78 và CWE-77

Command injection xảy ra khi dữ liệu không tin cậy được ghép vào command mà shell hoặc command interpreter phân tích.

### 7.1. Attack surface

- Process launch từ web application.
- Image/document converter.
- Archive extraction và compression.
- Git, compiler, package manager hoặc backup tool.
- Diagnostic utility và network tool.
- Script automation và CI job.
- File name hoặc path được đưa vào command.
- Admin feature cho phép chạy tool theo input.

### 7.2. Phân biệt CWE-77 và CWE-78

CWE-77 mô tả neutralization sai trong command nói chung. CWE-78 tập trung vào OS command. Chọn mapping cụ thể theo command sink và catalog version.

### 7.3. Safe process API

~~~python
import subprocess

subprocess.run(
    ["/usr/bin/convert", "--", input_path, output_path],
    shell=False,
    check=True,
    timeout=20
)
~~~

Ví dụ minh họa truyền executable và argument riêng, không tạo shell command string. Cần kiểm tra path, executable, quyền file, option behavior và thư mục output theo policy.

### 7.4. Nếu buộc phải gọi shell

Tránh nếu có API tương đương. Nếu không thể tránh:
- Xác định shell và grammar cụ thể.
- Dùng quoting API đáng tin cậy dành riêng cho shell đó.
- Validate bằng allowlist.
- Không cho input quyết định executable hoặc option tùy ý.
- Chạy với identity và filesystem permission tối thiểu.
- Có timeout, resource limit và output cap.

### 7.5. PATH và executable resolution

Dùng absolute path hoặc môi trường PATH được kiểm soát. Không để user-writable directory đứng trước binary tin cậy. Tránh nhận runtime/loader environment từ input không tin cậy.

## 8. Code injection và eval injection — CWE-94, CWE-95

Code injection xảy ra khi dữ liệu được đưa vào source code hoặc runtime expression và bị thực thi như code.

### 8.1. Attack surface

- eval hoặc dynamic script execution.
- Expression engine.
- Plugin hoặc rule engine.
- Dynamic query builder.
- Runtime compilation.
- Template expression.
- User-defined formula hoặc workflow.
- Automation script và notebook.

### 8.2. CWE-94

CWE-94 liên quan tới việc kiểm soát không đúng quá trình tạo code. Nếu input tác động đến source hoặc code được sinh ra rồi thực thi, đánh giá CWE này.

### 8.3. CWE-95

CWE-95 tập trung vào directive trong code được đánh giá động. Việc đưa expression do user kiểm soát vào eval-like API là dấu hiệu cần điều tra.

### 8.4. Không dùng eval cho dữ liệu

Thay vì diễn giải string thành code:
- Dùng parser cho format dữ liệu cụ thể.
- Dùng expression language giới hạn với grammar và function allowlist.
- Biểu diễn rule bằng AST hoặc cấu trúc dữ liệu.
- Tắt file/network/process capability nếu engine hỗ trợ sandbox.
- Giới hạn CPU, memory, execution time và recursion.
- Không cấp secret hoặc identity có quyền rộng cho evaluator.

### 8.5. Deserialization là weakness liên quan

Unsafe deserialization thường được phân loại riêng, ví dụ CWE-502. Nó có thể dẫn tới code execution tùy runtime và gadget chain, nhưng không nên tự động gán CWE-94 nếu root cause là deserialization. Ghi weakness trực tiếp và impact đã chứng minh.

## 9. Cross-site scripting — CWE-79

Cross-site scripting (XSS) xảy ra khi dữ liệu không tin cậy được đưa vào web page và browser diễn giải thành HTML, script hoặc nội dung có khả năng thực thi.

### 9.1. Các dạng thường gặp

- Reflected XSS: input trong request được phản hồi ngay vào response.
- Stored XSS: input được lưu và hiển thị cho user khác.
- DOM-based XSS: client-side code đưa input vào DOM sink không an toàn.
- Context-specific XSS: lỗi xảy ra trong HTML, attribute, URL, JavaScript hoặc CSS context.

### 9.2. Attack surface

- Search result và error message.
- Comment, profile, support ticket và rich text.
- Admin dashboard và log viewer.
- HTML email hoặc report.
- Client-side route/query parameter.
- Markdown renderer và syntax highlighting.
- Third-party widget hoặc message preview.

### 9.3. Contextual output encoding

Encoding phải phù hợp vị trí:
- HTML text node.
- HTML attribute.
- URL component.
- JavaScript string/data.
- CSS value.
- DOM API.

Không dùng một hàm escape chung cho mọi context.

### 9.4. Safe DOM API

~~~javascript
const label = document.querySelector("#result");
label.textContent = untrustedValue;
~~~

textContent đưa dữ liệu vào text node thay vì yêu cầu browser parse thành markup. Tránh đưa dữ liệu không tin cậy vào innerHTML nếu không có sanitizer được thiết kế và kiểm tra cho HTML context.

### 9.5. HTML sanitizer và Trusted Types

Nếu nghiệp vụ cần rich HTML, dùng sanitizer duy trì allowlist element/attribute/protocol và cập nhật thường xuyên. Trusted Types có thể giúp giới hạn sink nguy hiểm trong ứng dụng hỗ trợ. Content Security Policy là defense-in-depth, không thay output encoding.

### 9.6. CWE mapping

Primary thường là CWE-79. CWE-116 có thể mô tả root cause encoding/escaping sai. Chỉ ghi thêm related CWE khi có bằng chứng riêng.

## 10. LDAP injection — CWE-90

LDAP injection xảy ra khi input thay đổi cấu trúc LDAP search filter hoặc distinguished name (DN).

### 10.1. Attack surface

- Directory login và user lookup.
- Group membership lookup.
- Search/filter endpoint.
- Provisioning và synchronization.
- Admin tool quản lý directory.

### 10.2. Phòng ngừa

- Dùng LDAP API hỗ trợ parameter/filter builder an toàn.
- Escape theo đúng vị trí: filter assertion value khác DN component.
- Không tự tạo filter bằng string concatenation.
- Giới hạn attribute được tìm kiếm bằng allowlist.
- Tách authentication và authorization.
- Dùng service account có quyền đọc tối thiểu.
- Không trả lỗi directory chi tiết cho client.

### 10.3. Mapping

CWE-90 phù hợp khi input thay đổi cấu trúc LDAP query/filter. Ghi rõ sink là filter hay DN vì escaping và semantics khác nhau.

## 11. NoSQL và query logic injection — CWE-943

NoSQL injection xảy ra khi input làm thay đổi cấu trúc query logic trong document database hoặc query engine khác.

### 11.1. Attack surface

- JSON request được dùng trực tiếp làm query object.
- Filter/sort expression do client cung cấp.
- Query operator hoặc selector tùy ý.
- Aggregation pipeline.
- Search query DSL.
- Dynamic field path.

### 11.2. Nguyên nhân thường gặp

Ứng dụng tin rằng JSON là data an toàn và chuyển toàn bộ object từ client sang database driver. Tuy nhiên, query API có thể diễn giải key/operator đặc biệt thành query logic.

### 11.3. Phòng ngừa

- Xây query object từ schema và field allowlist phía server.
- Kiểm tra type và cấu trúc; không nhận arbitrary operator.
- Dùng driver API và query builder an toàn.
- Không chuyển nguyên request object thành filter.
- Hạn chế operator, aggregation stage và collection access.
- Enforce authorization và tenant filter ở server side.

### 11.4. Mapping

CWE-943 là mapping tổng quát cho injection trong data query logic. Cần mô tả rõ engine, operator, input và query structure bị thay đổi.

## 12. XPath và XML-related weakness

### 12.1. XPath injection — CWE-643

XPath injection xảy ra khi input thay đổi biểu thức XPath được dùng để truy vấn XML document.

Phòng ngừa:
- Dùng API hỗ trợ variable binding nếu có.
- Tránh nối input vào XPath expression.
- Allowlist tên node hoặc path động.
- Giới hạn document và quyền truy cập.
- Kiểm tra authorization trước khi trả node.

### 12.2. XML injection và parser behavior

XML có thể chứa markup, entity và cấu trúc lồng nhau. Khi ứng dụng nối chuỗi XML không an toàn, dữ liệu có thể thay đổi cấu trúc document. Dùng XML serializer thay string concatenation và validate schema phù hợp.

### 12.3. XXE không đồng nghĩa với mọi XML injection

XML External Entity (XXE) thường được phân loại riêng là CWE-611 (Improper Restriction of XML External Entity Reference). Đây là vấn đề parser cho phép external entity resolution, có thể dẫn tới đọc file hoặc request ra ngoài. Tắt DTD/external entity theo parser và use case; giới hạn network egress. Không gán CWE-643 nếu sink là XML parser external entity chứ không phải XPath expression.

## 13. Template injection — CWE-1336

Server-side template injection xảy ra khi dữ liệu không tin cậy bị xử lý như template source hoặc directive thay vì chỉ là template data.

### 13.1. Attack surface

- Email/report template editor.
- CMS và document generation.
- User-defined notification.
- Invoice hoặc PDF rendering.
- Workflow/rule template.
- Plugin hoặc extension.
- Dynamic template loaded from database.

### 13.2. Template data và template source

Template source nên được kiểm soát bởi developer hoặc author có quyền. Dữ liệu người dùng được truyền qua context variable đã định nghĩa.

Không ghép user input thành source rồi compile/render như template. Nếu nghiệp vụ cho phép user tạo template, dùng sandbox với function/object allowlist, giới hạn tài nguyên và không cấp filesystem/network/process access không cần thiết.

### 13.3. Autoescape

Autoescape có thể bảo vệ một số output context nhưng không bảo vệ mọi context hoặc mọi template engine. Xác định engine, version, escaping mode và filter. Không tắt autoescape để sửa lỗi hiển thị mà không có đánh giá.

### 13.4. Mapping

CWE-1336 phù hợp với special element trong template engine bị diễn giải không đúng. Expression language injection có thể liên quan CWE-917 tùy engine và root cause.

## 14. Expression-language injection — CWE-917

Expression-language injection xảy ra khi input bị đưa vào biểu thức của một engine có thể truy cập object, function hoặc context runtime.

Ví dụ môi trường có thể gồm:
- Java expression language.
- Spring expression language.
- Unified Expression Language.
- Rule engine hoặc workflow expression.
- BI formula hoặc policy evaluator.

Phòng ngừa:
- Không evaluate expression do user gửi bằng context quyền rộng.
- Dùng expression grammar giới hạn và parser có type checking.
- Allowlist property/function có thể truy cập.
- Không expose application context, filesystem, network hoặc reflection nếu không cần.
- Giới hạn CPU, memory, recursion và execution time.
- Version hóa expression và audit người tạo/sửa.

Chọn CWE-917 khi weakness liên quan neutralization trong expression-language statement. Nếu engine tạo template source hoặc code, xem xét CWE-1336 hoặc CWE-94 theo root cause cụ thể.

## 15. HTTP header và CRLF injection — CWE-93/CWE-113

CRLF injection xảy ra khi ký tự carriage return/line feed không được xử lý phù hợp và làm thay đổi ranh giới header hoặc line trong protocol.

### 15.1. Attack surface

- Header response tạo từ user input.
- Redirect location.
- Cookie hoặc filename trong Content-Disposition.
- Proxy/header forwarding.
- Log format và line-oriented protocol.
- Email header hoặc message metadata.

### 15.2. Phòng ngừa

- Dùng framework response/header API thay string assembly.
- Từ chối CR/LF và control character ở giá trị header theo grammar.
- Validate URL và redirect destination.
- Không cho client tự đặt security header.
- Dùng structured logging thay line concatenation.
- Kiểm tra proxy và framework có normalize header đúng không.

CWE-93 là mapping cho CRLF sequence nói chung; CWE-113 tập trung vào HTTP header response splitting. Chọn theo sink và observed behavior.

## 16. CSV và spreadsheet formula injection — CWE-1236

CSV injection xảy ra khi dữ liệu được export vào CSV và spreadsheet application diễn giải cell như formula thay vì text.

### 16.1. Attack surface

- Report export.
- Download transaction/customer list.
- Admin audit export.
- Data warehouse extract.
- File được mở bằng spreadsheet.
- Integration gửi CSV cho đối tác.

### 16.2. Phòng ngừa

- Xác định consumer và spreadsheet behavior.
- Encode/neutralize formula marker theo policy của consumer.
- Quote field theo CSV grammar; lưu ý quoting CSV không tự vô hiệu hóa formula.
- Có thể prefix hoặc chuyển cell thành text theo yêu cầu tương thích.
- Không làm hỏng dữ liệu hợp lệ hoặc tạo false assurance.
- Kiểm thử bằng spreadsheet consumer được hỗ trợ.
- Nếu có thể, dùng format có kiểu cell rõ ràng và thiết lập cell type là text.

CWE-1236 phù hợp với formula element không được neutralize trong CSV. Ghi rõ dữ liệu export, consumer và cách kiểm tra.

## 17. Injection qua interpreter và parser khác

Không phải mọi injection đều có một CWE chuyên biệt phổ biến. Cần xác định interpreter cụ thể và tìm weakness phù hợp trong catalog.

Các context có thể gồm:
- Search engine query syntax.
- Regular expression (ReDoS là availability weakness khác, không tự động là injection).
- Shell-like configuration.
- Build tool và CI expression.
- Policy language.
- URL/redirect parser.
- Mail header và MIME.
- Document format hoặc markup processor.
- Log query và SIEM search.
- GraphQL filter hoặc custom query DSL.

### 17.1. Search query injection

Dùng API query builder, giới hạn field/operator và scope. Không nối raw query syntax từ người dùng vào search backend nếu không có parser/allowlist.

### 17.2. Regular expression

Regex do user kiểm soát có thể gây catastrophic backtracking (ReDoS). Đây là vấn đề availability cần đánh giá riêng, không mặc nhiên gán injection CWE. Dùng regex an toàn, timeout, length limit và engine phù hợp.

### 17.3. Build/CI expression

Pipeline expression có thể truy cập secret, context hoặc command. Không đưa untrusted branch name, commit message hoặc PR metadata vào expression/command không được escape. Tách job untrusted khỏi job có secret.

### 17.4. Custom DSL

Nếu xây DSL, định nghĩa grammar nhỏ, parser chính thức, type system và capability allowlist. Tránh triển khai parser bằng nhiều regex hoặc eval.

## 18. Injection và các weakness liên quan

Một finding có thể gồm nhiều weakness, nhưng cần phân biệt root cause với hậu quả.

| Weakness | Quan hệ với injection | Ghi chú |
|---|---|---|
| CWE-20 Input Validation | Có thể là nguyên nhân góp phần | Validation không thay parameterization |
| CWE-116 Output Encoding/Escaping | Có thể là root cause hoặc control thiếu | Encoding phải đúng context |
| CWE-74 Injection | Nhóm tổng quát | Dùng khi chưa đủ chi tiết hoặc theo mapping policy |
| CWE-502 Deserialization of Untrusted Data | Liên quan interpreter/object construction | Phân loại riêng nếu root cause là deserialization |
| CWE-611 XXE | Parser external entity | Không đồng nhất với XPath injection |
| CWE-918 SSRF | Server-side request to unintended destination | Thường là weakness riêng; có thể xuất hiện trong flow xử lý URL |
| CWE-400 Uncontrolled Resource Consumption | Hậu quả/weakness availability | Ví dụ query hoặc regex làm cạn tài nguyên |
| CWE-862 Missing Authorization | Có thể kết hợp với injection | Injection có thể bypass control; ghi riêng nếu thiếu authorization độc lập |
| CWE-287 Improper Authentication | Có thể là tác động | Chỉ gán nếu authentication weakness có bằng chứng riêng |

### 18.1. Primary và related weakness

Primary CWE mô tả root cause trực tiếp. Related CWE chỉ dùng khi có weakness độc lập hoặc góp phần rõ ràng. Tránh gắn nhiều CWE chỉ để làm finding có vẻ nghiêm trọng.

### 18.2. CWE, CVE và CVSS

- CWE phân loại weakness.
- CVE định danh vulnerability cụ thể trong sản phẩm hoặc phiên bản.
- CVSS ước lượng severity của vulnerability theo vector và phiên bản chuẩn.

Không dùng CWE ID như mã CVE hoặc xem CWE ID là severity score.

## 19. Root cause phổ biến

- Nối chuỗi input vào query hoặc command.
- Dùng API cho phép raw expression khi có safe API.
- Không tách data khỏi control.
- Chọn encoding sai context hoặc encode quá sớm/quá muộn.
- Validation chỉ kiểm tra blacklist ký tự.
- Tin dữ liệu từ database hoặc internal service.
- Không kiểm soát dynamic identifier, sort key hoặc field name.
- Cho user tạo template/source/expression trong runtime quyền rộng.
- Tắt autoescape hoặc parser hardening.
- Dùng shell khi API process trực tiếp đã đủ.
- Dùng shared service account có quyền quá rộng.
- Không có regression test cho sink.
- Không theo dõi library/framework version và security advisory.

### 19.1. Vì sao blacklist thường thất bại?

Blacklist cố đoán mọi cách input có thể biểu diễn cú pháp nguy hiểm. Khác biệt encoding, Unicode, nested parsing, normalization và parser version khiến danh sách dễ thiếu. Allowlist theo grammar và safe API thường bền vững hơn.

### 19.2. Decode/normalize order

Một layer có thể validate trước khi layer khác decode hoặc normalize. Điều này tạo ra khác biệt giữa giá trị được kiểm tra và giá trị được interpreter nhận. Định nghĩa canonicalization rõ ràng và validate ở boundary thích hợp.

### 19.3. Double encoding

Dữ liệu có thể được encode nhiều lần rồi decode ở downstream. Không giả định chuỗi đã escaped sẽ an toàn ở mọi component. Mỗi sink cần nhận representation đúng context.

## 20. Phòng ngừa theo nguyên tắc thiết kế

### 20.1. Tách data khỏi control

Ưu tiên parameterized API, prepared statement, process argument array, AST hoặc structured API. Không tạo source code/query/command bằng string concatenation với input không tin cậy.

### 20.2. Contextual encoding

Encode ngay trước sink và theo đúng grammar: HTML text, HTML attribute, JavaScript, CSS, URL, shell hoặc protocol. Không tái sử dụng encoded value ở context khác.

### 20.3. Allowlist

Với field, identifier, operation, sort key, template function và destination, định nghĩa tập giá trị được phép. Từ chối giá trị ngoài grammar nghiệp vụ.

### 20.4. Schema và type validation

Kiểm tra type, length, range, encoding, nested depth, enum và business rule. Validation giúp giảm input không hợp lệ nhưng không thay safe sink API.

### 20.5. Safe API

Dùng database driver parameter, DOM text API, process API không shell, XML serializer và template data binding. Kiểm tra API thực sự parameterize/encode context đang dùng.

### 20.6. Least privilege

Database account, process identity, template runtime và service account chỉ có quyền tối thiểu. Nếu injection xảy ra, privilege hạn chế giảm blast radius.

### 20.7. Defense in depth

Kết hợp validation, safe API, authorization, network restriction, sandbox, monitoring và regression test. Không dựa vào một filter hoặc WAF để thay sửa root cause.

## 21. Context-specific encoding và escaping

Encoding chỉ có ý nghĩa khi biết output context.

| Context | Hướng xử lý |
|---|---|
| SQL value | Parameterized query |
| SQL identifier | Allowlist mapping; driver-specific identifier API nếu có |
| Shell argument | Process API với argument array; tránh shell |
| HTML text | HTML text encoding hoặc textContent |
| HTML attribute | Attribute encoding và allowlist attribute |
| JavaScript data | Serialize bằng JSON-safe mechanism; tránh string concatenation |
| URL component | URL component encoding và destination validation |
| CSS value | Allowlist property/value; tránh dynamic stylesheet source |
| LDAP filter | LDAP filter escaping/API theo đúng grammar |
| XPath | Variable binding hoặc safe query API |
| Template | Template source tin cậy, data binding và sandbox |
| HTTP header | Framework API và validation theo header grammar |
| CSV | CSV quoting cộng formula neutralization theo consumer |

### 21.1. Encode tại điểm sử dụng

Không encode mọi input ngay khi nhận. Một giá trị có thể được lưu làm data rồi dùng trong nhiều context. Encode tại output sink phù hợp và giữ canonical data tách biệt.

### 21.2. Không dùng HTML escaping cho SQL hoặc shell

Encoding không chuyển từ context này sang context khác. HTML entity không làm SQL parameter an toàn; shell quoting không bảo vệ HTML.

### 21.3. Sanitization có giới hạn

Sanitizer cần xác định grammar, allowed construct và consumer. HTML sanitizer không phải sanitizer cho JavaScript, CSS, SQL hoặc template source.

## 22. Kiểm soát authorization và blast radius

Injection thường tận dụng quyền của ứng dụng. Vì vậy, phòng ngừa cần gắn với access control.

- Database role chỉ truy cập schema/table cần thiết.
- Query tenant-scoped ở server side.
- Service process không chạy root nếu không cần.
- Shell/process tool không có quyền ghi toàn filesystem.
- Template engine không có filesystem/network capability không cần thiết.
- Egress allowlist cho workload.
- Secret được cấp riêng và short-lived khi phù hợp.
- Export và bulk read cần scope, quota và audit.
- Error response không tiết lộ query, path hoặc secret.

### 22.1. Database privilege

Tách role đọc, ghi, migration và admin. Runtime application không cần quyền CREATE USER, DROP DATABASE hoặc quản trị toàn instance nếu nghiệp vụ không yêu cầu.

### 22.2. Process isolation

Chạy process trong container/user riêng, giới hạn filesystem, syscall, network và resource theo platform. Sandbox là lớp giảm tác động, không thay loại bỏ injection.

### 22.3. Authorization trước và sau query

Kiểm tra quyền trước khi thực hiện action; query cũng phải ràng buộc resource/tenant đúng. Không dựa vào việc user đã đăng nhập hoặc biết object ID.

## 23. Error handling và observability

Error có thể tiết lộ query, command, template, filesystem path, schema hoặc library version. Logging cũng có thể tạo thêm sink injection.

### 23.1. Client response

Trả thông báo chung và correlation ID. Không trả stack trace, SQL text, command line, template source hoặc internal path cho client.

### 23.2. Internal log

Ghi component, operation, result, principal, resource và correlation ID. Redact input nhạy cảm và không log raw secret.

### 23.3. Log injection

Input có CR/LF hoặc control character có thể làm sai cấu trúc log. Dùng structured logging và encode field theo log format; đây là context khác với HTTP header injection.

### 23.4. Alert

Theo dõi lỗi parser/query bất thường, query syntax error, process spawn không mong đợi, template compilation error, egress bất thường và repeated validation failure.

### 23.5. WAF và runtime protection

WAF/IAST/RASP có thể phát hiện một số pattern hoặc execution path nhưng có false positive/negative. Dùng làm defense-in-depth và kiểm tra coverage; remediation vẫn cần sửa source/sink.

## 24. Static analysis, taint analysis và code review

Static Application Security Testing (SAST) có thể tìm source-to-sink path và API nguy hiểm. Taint analysis theo dõi dữ liệu từ source qua transformation tới sink.

### 24.1. Taint source

- Request parameter/header/cookie/body.
- File upload và archive metadata.
- Queue/event payload.
- Environment/configuration có thể bị attacker kiểm soát.
- Database field có nguồn gốc không tin cậy.
- External API response.
- User-generated content.

### 24.2. Taint sink

- SQL query execution.
- Shell/process execution.
- eval/script engine.
- HTML/DOM insertion.
- Template compile/render với source không tin cậy.
- LDAP/XPath/search query.
- HTTP header/redirect.
- CSV export.

### 24.3. Sanitizer và safe transformation

Cần hiểu tool nhận diện sanitizer nào và context nào. Một sanitizer cho HTML text không nên được cấu hình là safe cho JavaScript hoặc SQL.

### 24.4. Code review

Review call site, wrapper, framework helper và downstream API. Abstraction có tên safe không bảo đảm implementation thực sự an toàn; xem parameter binding và escaping behavior.

### 24.5. False positive/negative

- False positive: tool không nhận ra parameterization hoặc data không thể kiểm soát.
- False negative: source qua queue/database, custom wrapper hoặc dynamic call không được model.
- Xác minh bằng code path và test; ghi lý do suppress và reviewer.

## 25. Dynamic testing và verification

Dynamic Application Security Testing (DAST) và kiểm thử integration giúp xác nhận behavior tại runtime. Chỉ thử trong lab, staging hoặc target được phê duyệt.

### 25.1. Chuẩn bị

- Scope host, endpoint, account và thời gian.
- Principal test và data fixture.
- Backup/rollback cho dữ liệu test.
- Rate limit và request cap.
- Logging và người liên hệ.
- Không dùng secret hoặc dữ liệu khách hàng thật làm payload.

### 25.2. Test case

- Input hợp lệ vẫn hoạt động.
- Input có ký tự đặc biệt được xử lý như data.
- Query structure không thay đổi theo input.
- Process launcher không gọi shell hoặc executable ngoài allowlist.
- Template input không được compile như source.
- HTML output không tạo executable markup.
- LDAP/XPath/NoSQL query giữ cấu trúc dự kiến.
- Header không chấp nhận control character trái policy.
- CSV được mở trong spreadsheet theo kiểu text phù hợp.
- Error không tiết lộ implementation detail.

### 25.3. Regression

Mỗi finding đã sửa cần test tái hiện root cause và test input hợp lệ. Kiểm tra mọi code path sử dụng cùng wrapper hoặc helper.

### 25.4. Fuzzing

Fuzz input parser và boundary với giới hạn tài nguyên. Theo dõi crash, timeout, parser divergence và unexpected execution. Fuzzing cần có isolation và corpus không chứa dữ liệu thật.

## 26. Common weakness mapping matrix

Bảng dưới đây giúp chọn CWE khởi đầu. Mapping cuối cùng phải dựa trên evidence, version catalog và root cause.

| Injection family | CWE mapping gợi ý | Sink cần chứng minh | Control chính |
|---|---|---|---|
| Generic injection | CWE-74 | Downstream interpreter | Tách data/control |
| Command construction | CWE-77 | Command parser | Safe process API |
| OS command | CWE-78 | Shell/OS command | No shell, args riêng |
| Cross-site scripting | CWE-79 | Browser HTML/JS context | Contextual encoding, safe DOM |
| SQL injection | CWE-89 | SQL execution | Parameterized query |
| LDAP injection | CWE-90 | LDAP filter/DN | LDAP-safe API/escaping |
| CRLF injection | CWE-93 | Line/header parser | Reject control chars, structured API |
| HTTP response splitting | CWE-113 | HTTP response header | Header API, validation |
| Code injection | CWE-94 | Runtime code generation | Không sinh code từ input |
| Eval injection | CWE-95 | Dynamic evaluation | Không eval, restricted DSL |
| Output encoding weakness | CWE-116 | Output context | Contextual encoding |
| XPath injection | CWE-643 | XPath evaluator | Variable binding |
| Expression-language injection | CWE-917 | EL interpreter | Restricted expression API |
| NoSQL/query injection | CWE-943 | Query logic | Server-built query schema |
| CSV formula injection | CWE-1236 | Spreadsheet formula parser | Formula neutralization |
| Template injection | CWE-1336 | Template engine | Trusted source, data binding |

### 26.1. Ví dụ mapping

**Finding A:** API nhận email và ghép trực tiếp vào SQL WHERE clause. Sink là SQL execution; primary CWE là CWE-89.

**Finding B:** Worker ghép filename vào shell command rồi gọi process. Sink là OS command interpreter; primary CWE là CWE-78, có thể ghi CWE-77 theo taxonomy của tổ chức.

**Finding C:** Comment được lưu rồi đưa vào HTML bằng raw HTML insertion. Sink là browser HTML parser; primary CWE là CWE-79.

**Finding D:** User có thể sửa template source được server render trong runtime. Sink là template engine; xem CWE-1336 hoặc CWE-917 theo engine và root cause.

**Finding E:** Export report chứa cell value được spreadsheet diễn giải như formula. Sink là spreadsheet consumer; xem CWE-1236.

### 26.2. Tránh over-mapping

Một input có thể đi qua nhiều sink nhưng mỗi finding cần mô tả cụ thể. Không gán tất cả CWE injection cho một lỗi nếu chưa có evidence tương ứng.

## 27. Risk prioritization

Severity không chỉ phụ thuộc loại injection. Đánh giá theo khả năng khai thác, quyền cần có, exposure, impact và blast radius.

| Yếu tố | Câu hỏi |
|---|---|
| Reachability | Sink có thể được gọi từ network hoặc user nào? |
| Controllability | Attacker kiểm soát được bao nhiêu phần input? |
| Interpreter | Sink có thực thi code/command hay chỉ parse data? |
| Privilege | Process/database identity có quyền gì? |
| Data sensitivity | Dữ liệu nào có thể bị đọc hoặc sửa? |
| Scope | Một tenant hay nhiều tenant? |
| Network | Có thể truy cập hệ thống nội bộ không? |
| Persistence | Có thể lưu payload để kích hoạt sau không? |
| Detectability | Có audit và alert đủ không? |
| Compensating controls | Có sandbox, allowlist hoặc isolation không? |

### 27.1. Context quan trọng

SQL injection trên endpoint nội bộ có thể vẫn nghiêm trọng nếu process có quyền đọc dữ liệu nhiều tenant. XSS trong admin console có thể có tác động cao nếu người dùng privileged mở nội dung attacker-controlled.

### 27.2. Không đánh giá chỉ theo payload

Một chuỗi test không tạo tác động không chứng minh sink an toàn. Cần xem grammar, path, identity và behavior của interpreter.

## 28. Remediation workflow

### Bước 1: Xác nhận root cause

Xác định source, transformation, sink, interpreter và CWE. Ghi code path và version.

### Bước 2: Chọn control gốc

- SQL: parameterized query.
- Command: process API với argument array và shell disabled.
- XSS: contextual output encoding, safe DOM API và sanitizer phù hợp.
- LDAP/XPath: variable binding hoặc API escape theo grammar.
- NoSQL: query object do server xây dựng.
- Template/EL: source tin cậy, data binding và sandbox.
- HTTP header: framework API và validation.
- CSV: formula neutralization theo consumer.

### Bước 3: Giảm quyền và exposure

Thu hẹp database role, process identity, filesystem, network egress, template capability và data access.

### Bước 4: Xử lý các bản sao và downstream

Nếu payload đã được lưu, tìm record, event, cache, log, export và report có thể kích hoạt khi được đọc/render. Làm sạch hoặc xóa theo retention và incident policy.

### Bước 5: Thêm regression test

Test cả input độc hại giả lập và input hợp lệ. Test wrapper dùng chung và downstream consumer.

### Bước 6: Deploy và xác minh

Theo dõi error rate, latency, query behavior, process spawn, output encoding và security alert. Xác nhận remediation trên đúng version đang chạy.

### Bước 7: Cập nhật mapping và inventory

Ghi CWE, root cause, affected flow, owner, fix version, test evidence và residual risk.

## 29. Ví dụ thực tế: API tìm kiếm sản phẩm

Một API nhận từ client các trường searchTerm, sortBy và pageSize. Backend dùng database query và trả kết quả cho frontend.

Đánh giá:
1. **Source:** JSON body từ browser.
2. **Identity:** user đã đăng nhập; tenant được lấy từ token đã xác minh.
3. **Validation:** searchTerm có type/length limit; pageSize có range; sortBy thuộc allowlist.
4. **Sink:** database query được tạo bằng prepared statement hoặc query builder parameterized.
5. **Dynamic identifier:** sortBy được map sang column cố định; không nối raw string.
6. **Authorization:** query có tenant scope phía server và chỉ trả field user được phép.
7. **Output:** response DTO không serialize toàn bộ database entity.
8. **Browser:** frontend hiển thị product name bằng text API; không đưa vào raw HTML.
9. **Logging:** log query ID và duration, không ghi raw payload hoặc secret.
10. **Test:** fixture kiểm tra input có dấu nháy, ký tự đặc biệt, length vượt giới hạn và sort key không allowlist.
11. **CWE mapping:** nếu SQL grammar có thể bị input thay đổi, ghi CWE-89; nếu response HTML có thể bị thực thi, đánh giá riêng CWE-79.
12. **Monitoring:** cảnh báo query error bất thường, bulk read và request vượt rate.

Kết quả mong muốn là input chỉ cung cấp giá trị được phép, không điều khiển query structure hoặc browser parsing.

## 30. Ví dụ code phòng ngừa theo context

### 30.1. SQL parameter

~~~python
cursor.execute(
    "SELECT id, display_name FROM customer WHERE email = %s",
    (email,)
)
~~~

Placeholder và cú pháp phụ thuộc database driver. Không format string để tạo SQL value.

### 30.2. Process invocation

~~~python
import subprocess

subprocess.run(
    ["/usr/bin/report-tool", "--input", input_file],
    shell=False,
    check=True,
    timeout=15
)
~~~

Executable cố định, argument tách riêng và timeout hữu hạn. Vẫn cần validate input_file, quyền file và option parsing của tool.

### 30.3. Browser text output

~~~javascript
const output = document.querySelector("#message");
output.textContent = messageFromServer;
~~~

Dữ liệu được hiển thị như text. Nếu cần rich HTML, dùng sanitizer đã được đánh giá và allowlist rõ ràng.

### 30.4. Dynamic sort key

~~~python
SORT_COLUMNS = {
    "created": "created_at",
    "name": "display_name",
    "amount": "total_amount",
}

column = SORT_COLUMNS.get(sort_key)
if column is None:
    raise ValueError("Unsupported sort field")

query = "SELECT id FROM orders ORDER BY " + column
~~~

Identifier được chọn từ mapping cố định. Giá trị sort direction cũng cần allowlist riêng; parameter binding thường chỉ dành cho value, không thay identifier.

## 31. Quy trình kiểm thử injection có kiểm soát

### Bước 1: Scope

Ghi asset, endpoint, source, sink, environment, account test, thời gian, request cap và hành động được phép. Không kiểm tra hệ thống ngoài phạm vi.

### Bước 2: Data fixture

Dùng dữ liệu tổng hợp và canary value. Không đưa credential, PII hoặc customer data thật vào payload.

### Bước 3: Source mapping

Ghi nơi input được nhận và principal có thể điều khiển. Theo dõi input qua API, queue, database và background job.

### Bước 4: Sink mapping

Xác định interpreter và API chính xác. Ghi framework, driver, parser và version.

### Bước 5: Safe behavior test

Xác nhận input được xử lý như data và không thay đổi grammar. Không cần thực thi command hoặc truy cập dữ liệu thật để chứng minh control.

### Bước 6: Authorization test

Dùng principal test để xác minh query và process chỉ truy cập resource trong scope.

### Bước 7: Error/log review

Xác minh response không tiết lộ query/command và log không chứa payload nhạy cảm. Kiểm tra log format không bị thay đổi bởi control character.

### Bước 8: Regression

Sau remediation, chạy test positive và negative trên đúng code path và version.

### Bước 9: Evidence

Lưu request fixture đã redact, trace ID, code location, CWE mapping, test result và fix version. Không lưu payload có thể gây hại hoặc secret thật trong ticket.

## 32. Monitoring và detection

Monitoring giúp phát hiện attempted injection, khai thác thành công hoặc lỗi cấu hình.

### 32.1. Tín hiệu cần theo dõi

- Database syntax error hoặc query pattern bất thường.
- Process spawn không nằm trong baseline.
- Command tool chạy với argument hoặc path lạ.
- Template compilation/evaluation error.
- Parser error tăng đột biến.
- HTML output có sanitizer failure.
- LDAP/XPath/NoSQL query error bất thường.
- HTTP header rejection hoặc CRLF validation failure.
- CSV export bất thường hoặc file bị cảnh báo bởi endpoint protection.
- Bulk read, export hoặc egress tăng.
- Repeated request từ cùng principal/IP hoặc endpoint.

### 32.2. Không ghi raw payload vào alert

Ghi event type, source field, sink, principal, request ID, outcome và CWE candidate. Redact input và secret; lưu evidence nhạy cảm trong hệ thống có access control nếu cần.

### 32.3. Detection không thay prevention

WAF hoặc signature có thể bỏ sót encoding, parser difference và business logic. Dùng detection để bổ sung cho safe API và code fix.

## 33. Incident response khi injection bị khai thác

Khi có bằng chứng injection dẫn tới truy cập hoặc thực thi trái phép:

### Bước 1: Xác định phạm vi

Ghi application, endpoint/job, source, sink, principal, thời gian, version, data store và downstream dependency.

### Bước 2: Bảo toàn evidence

Thu thập request metadata đã redact, application/database audit, process event, network flow, trace ID và deployment history. Bảo vệ evidence khỏi bị sửa/xóa.

### Bước 3: Containment

Theo incident commander:
- Tạm dừng endpoint/job bị ảnh hưởng nếu cần.
- Thu hẹp hoặc thu hồi credential có thể bị lạm dụng.
- Chặn egress hoặc process capability ngoài yêu cầu.
- Cô lập workload nghi bị compromise.
- Tắt integration hoặc feature có sink nguy hiểm theo change/incident procedure.
- Bảo toàn log và bản sao cần điều tra.

### Bước 4: Xác định tác động

Kiểm tra dữ liệu bị đọc/sửa/xóa, command/process được chạy, tenant/resource bị ảnh hưởng và secret có thể bị truy cập. Không suy luận toàn bộ impact chỉ từ một request.

### Bước 5: Khắc phục

Sửa source-to-sink path, thay bằng safe API, parameterize, contextual encode, thu hẹp quyền và xử lý persisted payload/bản sao theo policy.

### Bước 6: Phục hồi

Deploy fix đã review, rotate credential nghi bị lộ, xác minh data integrity, authorization và monitoring. Theo dõi regression và downstream.

### Bước 7: Rút kinh nghiệm

Cập nhật CWE mapping, DFD, test suite, secure coding guideline, dependency inventory và owner remediation.

## 34. Checklist rà soát injection

- [ ] Đã inventory source, transformation, trust boundary và sink.
- [ ] Đã xác định interpreter và grammar tại từng sink.
- [ ] Dữ liệu từ user, queue, database và third party được coi là untrusted khi phù hợp.
- [ ] SQL value dùng parameterized query/prepared statement.
- [ ] Dynamic SQL identifier được chọn từ allowlist.
- [ ] ORM raw query và stored procedure được review.
- [ ] Process invocation tránh shell và truyền argument riêng.
- [ ] Executable path, PATH, working directory và process identity được kiểm soát.
- [ ] Không dùng eval hoặc dynamic code với input không tin cậy.
- [ ] Template source được kiểm soát; user data được bind riêng.
- [ ] Expression engine có function/object allowlist và resource limit.
- [ ] LDAP filter/DN dùng API hoặc escaping đúng grammar.
- [ ] XPath dùng variable binding hoặc safe API.
- [ ] XML parser hardening và XXE được đánh giá riêng.
- [ ] NoSQL query được server xây từ schema/allowlist.
- [ ] HTML/DOM output dùng contextual encoding hoặc safe DOM API.
- [ ] Rich HTML được sanitizer với allowlist và policy rõ.
- [ ] HTTP header/redirect từ input được validate theo grammar.
- [ ] CSV export xử lý formula marker theo consumer.
- [ ] Log dùng structured format và control character được xử lý.
- [ ] Error response không tiết lộ query, command, template hoặc path.
- [ ] Database/process/template identity theo least privilege.
- [ ] Tenant và object authorization được enforce phía server.
- [ ] Egress, filesystem và process capability được giới hạn.
- [ ] SAST/taint analysis và code review bao phủ source-to-sink.
- [ ] DAST/fuzz test dùng fixture và scope được phê duyệt.
- [ ] Mỗi finding có primary CWE và related CWE có bằng chứng.
- [ ] Regression test được thêm cho từng root cause.
- [ ] Monitoring phát hiện parser/query/process behavior bất thường.
- [ ] Incident response và evidence handling được xác định.

## 35. Kết luận

Injection xuất hiện khi dữ liệu không tin cậy có thể thay đổi cú pháp hoặc hành vi của một interpreter phía sau. Để mapping chính xác, cần theo dõi source qua transformation và trust boundary tới sink, xác định grammar bị tác động, rồi chọn CWE cụ thể nhất có evidence. CWE-74 là nhóm tổng quát; SQL, OS command, XSS, LDAP, XPath, expression, template, CRLF và CSV có weakness chuyên biệt.

Biện pháp bền vững là tách data khỏi control bằng parameterized query, safe process API, template data binding, contextual output encoding và parser/query API phù hợp. Allowlist và schema validation bổ sung cho safe API; least privilege, isolation, egress control và monitoring giảm blast radius. Mỗi finding cần ghi root cause, primary CWE, impact, remediation và regression test. Kiểm thử bằng fixture trong scope giúp xác minh behavior mà không phơi bày dữ liệu hoặc gây tác động lên production.

## Thuật ngữ cần nhớ

- **Injection:** lỗi khiến dữ liệu không tin cậy bị diễn giải thành cú pháp hoặc lệnh.
- **Source:** điểm dữ liệu đi vào hệ thống.
- **Sink:** API hoặc interpreter tiêu thụ dữ liệu.
- **Taint analysis:** theo dõi dữ liệu không tin cậy từ source tới sink.
- **CWE:** Common Weakness Enumeration, hệ thống phân loại điểm yếu.
- **CVE:** Common Vulnerabilities and Exposures, mã định danh vulnerability cụ thể.
- **Parameterized query:** truy vấn tách câu lệnh khỏi giá trị đầu vào.
- **Contextual encoding:** encode theo đúng grammar của output context.
- **SQL injection:** input thay đổi cấu trúc SQL query.
- **OS command injection:** input thay đổi command được OS interpreter xử lý.
- **XSS:** dữ liệu được browser diễn giải thành nội dung có thể thực thi.
- **LDAP injection:** input thay đổi LDAP filter hoặc DN.
- **NoSQL injection:** input thay đổi query logic của data store.
- **XPath injection:** input thay đổi XPath expression.
- **Template injection:** input bị diễn giải như template source/directive.
- **Expression-language injection:** input bị đánh giá như expression có thể truy cập runtime context.
- **CRLF injection:** control character làm thay đổi ranh giới line/header.
- **CSV injection:** spreadsheet diễn giải cell data như formula.
- **XXE:** XML parser xử lý external entity ngoài policy.
- **SSRF:** server gửi request tới destination không được phép.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

