# Danh mục trusted sink và dangerous sink

Một ứng dụng có thể nhận dữ liệu không tin cậy từ HTTP request, file upload, message queue, database cũ, webhook hoặc dịch vụ bên ngoài. Dữ liệu đó đi qua nhiều lớp xử lý rồi đến một sink: nơi ứng dụng hiển thị, thực thi, lưu, gửi hoặc diễn giải dữ liệu. Nếu sink hiểu dữ liệu như markup, code, câu lệnh, đường dẫn hoặc header, một giá trị vốn chỉ là text có thể làm thay đổi hành vi của hệ thống.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Quản trị và tuân thủ** và tập trung vào việc lập danh mục trusted sink và dangerous sink. Danh mục giúp đội phát triển biết API nào có thể nhận dữ liệu không tin cậy, điều kiện nào làm một sink an toàn, lớp encode/validation/sanitization nào phải có, ai sở hữu và test nào chứng minh ranh giới được giữ. Không có một danh sách API “an toàn tuyệt đối”: cùng một API có thể là trusted sink trong một context nhưng trở thành dangerous sink khi nhận sai loại dữ liệu hoặc bị dùng sai cách.

## 1. Source, transformation và sink

Để lập danh mục có ích, cần theo dõi luồng dữ liệu từ source đến sink thay vì chỉ tìm một hàm có tên nguy hiểm.

- **Source:** nơi dữ liệu không tin cậy đi vào, ví dụ request parameter, header, body, cookie, upload, queue message, webhook, database record có nguồn gốc người dùng hoặc output từ process ngoài.
- **Transformation:** bước parse, canonicalization, validation, authorization, sanitization, encoding, mapping hoặc serialization.
- **Sink:** API hoặc thao tác cuối cùng tiêu thụ dữ liệu, ví dụ DOM insertion, URL navigation, SQL execution, shell process, file write, log event hoặc HTTP response.
- **Trust boundary:** ranh giới mà dữ liệu thay đổi chủ sở hữu hoặc mức tin cậy, ví dụ từ browser sang server, từ service ngoài vào queue hoặc từ worker sang filesystem.

Ví dụ:

~~~text
HTTP query parameter
        |
        v
Parse + canonicalize theo contract
        |
        v
Validate kiểu, range và quyền
        |
        v
Map sang logical value
        |
        v
HTML text sink bằng textContent
~~~

Trong luồng này, input validation kiểm tra dữ liệu có hợp lệ theo nghiệp vụ; canonicalization tạo biểu diễn chuẩn; authorization kiểm tra actor có quyền; textContent đặt dữ liệu như text. Không có bước nào tự thay thế các bước còn lại.

Một luồng khác có thể đi từ cùng source đến một sink nguy hiểm:

~~~text
HTTP query parameter
        |
        v
Nối vào HTML string
        |
        v
innerHTML
        |
        v
Browser parse markup
~~~

Nếu chuỗi chứa markup hoặc event handler, browser diễn giải nó như cấu trúc HTML. Cùng một input có thể an toàn khi dùng textContent và nguy hiểm khi dùng innerHTML. Vì vậy, catalog phải ghi rõ context và điều kiện sử dụng, không chỉ ghi tên hàm.

## 2. Trusted sink không có nghĩa là tin dữ liệu

Trusted sink là một API hoặc đường xử lý có semantics phù hợp để tiêu thụ dữ liệu đã được chuẩn bị đúng. Ví dụ:

- textContent hiển thị string như text trong DOM.
- PreparedStatement bind value như dữ liệu SQL, tách khỏi SQL syntax.
- JSON serializer tạo representation theo JSON grammar.
- XMLStreamWriter.writeCharacters tạo XML text node.
- Process API nhận executable và argument array mà không gọi shell.
- Structured logger ghi field có schema thay vì nối chuỗi log tùy ý.

Các API này vẫn có điều kiện. textContent không phù hợp khi sản phẩm cần render rich HTML; PreparedStatement không bind được table/column identifier trong hầu hết trường hợp; argument array không ngăn option injection ở executable; JSON serializer không quyết định field nào được phép trả về client; structured logger không tự redaction secret.

Dangerous sink là API hoặc thao tác có thể diễn giải dữ liệu thành cú pháp hoặc hành vi có quyền cao hơn nếu dữ liệu không được kiểm soát. Ví dụ:

- innerHTML với chuỗi không tin cậy.
- eval hoặc Function với source động.
- SQL string được nối từ request.
- shell command string được tạo bằng nối chuỗi.
- File path lấy trực tiếp từ filename client.
- Log line được nối từ input chứa CR/LF.
- HTTP header value không được kiểm tra.
- XML parser cho phép external entity khi xử lý document không tin cậy.

Catalog nên phân loại sink theo mức rủi ro và context, đồng thời ghi rõ mitigation cần thiết. Không chỉ đánh dấu một API là “safe” rồi cho phép mọi input đi vào.

## 3. Cấu trúc một sink catalog

Một catalog tốt là tài liệu sống, được cập nhật cùng code và có owner. Mỗi record nên có tối thiểu:

| Trường | Nội dung |
|---|---|
| Sink ID | Mã định danh ổn định để liên kết finding, test và review. |
| Context/category | HTML, JavaScript, URL, CSS, SQL, shell, filesystem, log, HTTP, serialization hoặc parser. |
| API/operation | Tên API, method, wrapper hoặc call site cụ thể. |
| Trust classification | Trusted with conditions, dangerous, prohibited hoặc exception được phê duyệt. |
| Accepted data type | Text, URL component, enum, numeric value, sanitized HTML, identifier logic hoặc binary stream. |
| Required controls | Validation, canonicalization, authorization, sanitizer, context encoder, allowlist, parameterization, limits. |
| Forbidden usage | Những kiểu input hoặc cách gọi không được phép. |
| Source paths | Các source có thể đi tới sink. |
| Owner | Team và người chịu trách nhiệm duy trì. |
| Evidence | Code reference, test ID, static analysis rule hoặc review record. |
| Review status | Pending, approved, exception, deprecated hoặc remediation required. |
| Last reviewed / next review | Ngày rà soát và thời điểm cần đánh giá lại. |

Không đưa giá trị secret, payload thật hoặc dữ liệu cá nhân vào catalog. Dùng tên field, schema, source code reference và test fixture giả. Catalog cần đủ cụ thể để reviewer biết phải tìm ở đâu và kiểm tra điều kiện nào.

## 4. Danh mục sink cho HTML và DOM

HTML/DOM sink cần được phân loại theo cách browser diễn giải dữ liệu:

| API/sink | Phân loại mặc định | Điều kiện hoặc cách thay thế |
|---|---|---|
| textContent | Trusted for text | Dùng khi cần hiển thị text; không render markup. |
| innerText | Trusted for text display | Có semantics layout/style; cân nhắc chi phí reflow. |
| createTextNode | Trusted for text | Tạo text node rồi gắn bằng DOM API. |
| setAttribute với attribute tĩnh an toàn | Conditional | Attribute name phải do code kiểm soát; value cần validation theo semantics. |
| setAttribute("href", value) | Conditional/dangerous nếu URL tùy ý | Parse và allowlist scheme/origin, sau đó gán; không cho javascript: hoặc đích ngoài policy. |
| setAttribute("src", value) | Conditional | Validate URL/source và loại tài nguyên được phép. |
| innerHTML | Dangerous | Chỉ dùng với output từ sanitizer HTML chuyên dụng theo allowlist, hoặc thay bằng DOM API/textContent. |
| outerHTML | Dangerous | Thay đổi cấu trúc node; dùng DOM construction an toàn. |
| insertAdjacentHTML | Dangerous | Có cùng rủi ro parse HTML như innerHTML. |
| document.write / writeln | Dangerous | Tránh; dùng DOM API. |
| Range.createContextualFragment | Dangerous | Parser nhận HTML string; chỉ dùng với markup đã được kiểm soát/sanitize. |
| DOMParser.parseFromString với text/html | Conditional/dangerous | Parse HTML không làm sạch; không đưa node không tin cậy vào live DOM. |
| jQuery html(), append(string) | Dangerous với string | Dùng text(), createElement hoặc node đã sanitize. |
| Template raw/unescaped expression | Dangerous với dữ liệu không tin cậy | Dùng auto-escaping; raw HTML chỉ nhận sanitized content có nguồn gốc rõ. |

### 4.1. Ví dụ trusted DOM sink

~~~js
const message = response.displayMessage;
const target = document.querySelector("#status");

target.textContent = message;
~~~

Giá trị được hiển thị như text. Nếu nghiệp vụ yêu cầu format rich text, không đổi sang innerHTML trực tiếp; dùng sanitizer parser-based với allowlist tag/attribute/URL rồi đưa kết quả qua một abstraction đã review.

### 4.2. Attribute API không tự động an toàn

setAttribute là API DOM, nhưng độ an toàn phụ thuộc attribute:

- title, aria-label hoặc data-* có thể phù hợp với text value đã giới hạn.
- href và src mang URL semantics; cần URL validation.
- style có CSS semantics; không gán raw CSS từ người dùng.
- onclick và các on* attribute là event handler; không gán code động.
- srcdoc chứa HTML; cần sanitizer/isolation phù hợp hoặc tránh.

Không phân loại toàn bộ setAttribute là trusted. Catalog phải ghi cả attribute name và validation rule. Dùng addEventListener với function do ứng dụng kiểm soát thay cho event handler string.

## 5. JavaScript execution sink

Các sink nhận hoặc tạo JavaScript source cần được coi là dangerous:

| API/sink | Phân loại | Cách xử lý |
|---|---|---|
| eval(string) | Prohibited for untrusted data | Dùng parser cho format dữ liệu hoặc logic cố định. |
| new Function(string) | Prohibited for untrusted data | Không tạo code từ input; dùng function đã định nghĩa. |
| setTimeout(string, delay) | Dangerous | Truyền function reference, không truyền string source. |
| setInterval(string, delay) | Dangerous | Truyền callback function cố định. |
| Inline script text được sinh động | Dangerous | External module/static script; data qua JSON/API. |
| Event handler attribute như onclick | Dangerous | addEventListener với handler do code quản lý. |
| Dynamic script.src | Conditional/dangerous | URL từ allowlist logic, CSP và integrity/provenance phù hợp. |
| Dynamic import(path) | Conditional/dangerous | Map logical module key sang import path cố định; không dùng path từ request. |
| Worker constructor với URL động | Conditional | URL script do code quản lý, CSP worker-src và origin policy. |

Ví dụ:

~~~js
// Dangerous: input trở thành JavaScript source.
eval(requestValue);

// Trusted pattern: dữ liệu được truyền như argument cho function cố định.
function renderStatus(value) {
  document.querySelector("#status").textContent = value;
}
renderStatus(requestValue);
~~~

CSP có thể chặn một số inline/eval behavior khi policy phù hợp, nhưng không làm eval an toàn. Không dùng CSP như lý do để giữ lại code execution sink nhận input. Nếu một tính năng thực sự cần biểu thức do người dùng định nghĩa, dùng ngôn ngữ biểu thức giới hạn, parser và interpreter có sandbox/quyền tối thiểu; không dùng JavaScript eval.

## 6. URL, navigation và network sink

URL có thể được browser dùng để điều hướng, tải resource hoặc gửi dữ liệu; backend có thể dùng URL để fetch tài nguyên. Cần phân biệt:

| Sink | Rủi ro | Required controls |
|---|---|---|
| location.href / assign / replace | Open redirect, javascript scheme hoặc điều hướng tới site giả mạo | Parse URL; allowlist scheme/origin/path; ưu tiên relative path cho redirect nội bộ. |
| window.open | Phishing, tabnabbing hoặc mở scheme nguy hiểm | Validate đích; dùng noopener/noreferrer khi phù hợp; không lấy URL tùy ý. |
| anchor.href | Link giả mạo hoặc scheme không an toàn | Validate URL semantics; HTML attribute encoding nếu render markup. |
| iframe.src | Nạp nội dung ngoài và mở rộng trust boundary | Origin allowlist, sandbox, frame policy và postMessage validation. |
| script.src | Thực thi code từ nguồn tải | Inventory, pin version, SRI khi phù hợp, CSP và owner. |
| fetch / XMLHttpRequest | Gửi dữ liệu đến endpoint ngoài hoặc SSRF ở backend tương ứng | Endpoint/origin allowlist, authorization, CSRF/credential policy và egress control. |
| Server-side HTTP client | SSRF, redirect tới mạng nội bộ hoặc đọc tài nguyên nhạy cảm | Parse URL, allowlist scheme/host/port, DNS/IP validation, redirect policy và egress restrictions. |
| URL builder với query component | Parameter injection nếu nối chuỗi | URI builder và encode từng component; host/base path do code quản lý. |

### 6.1. URL validation không phải URL encoding

Encode component bảo vệ cấu trúc của một phần URL. Nó không xác nhận URL có được phép điều hướng hoặc fetch hay không. Ví dụ, encode đúng chuỗi javascript:alert(1) không làm scheme đó trở nên hợp lệ cho href.

Một URL policy cần xác định:

- Scheme được phép, thường chỉ https và có thể http trong môi trường cụ thể.
- Host/origin chính xác, bao gồm port nếu cần.
- Có cho phép relative URL không.
- Có cho phép userinfo, fragment hoặc query không.
- Redirect chain được kiểm tra như thế nào.
- DNS resolution và IP range nào được phép với server-side fetch.
- Có chặn loopback, link-local, private network và metadata endpoints theo threat model không.

Không dùng substring hoặc startsWith để kiểm tra host. Parse URL bằng thư viện chuẩn, so sánh origin/host canonical theo policy và kiểm tra redirect sau mỗi hop nếu backend theo redirect.

## 7. CSS sink

CSS có parser và grammar riêng. Một giá trị có thể nằm trong CSS string, property value, selector, stylesheet hoặc URL. Không coi một hàm CSS string encoder là bảo vệ chung:

| Sink | Phân loại | Điều kiện |
|---|---|---|
| element.classList.add với class cố định | Trusted with allowlist | Chỉ dùng class name từ enum/map. |
| element.style.color = value | Conditional | Parse màu theo allowlist hoặc format/range chặt. |
| element.style.setProperty(property, value) | Conditional | Property name và value phải được kiểm soát riêng. |
| element.style.cssText = string | Dangerous | Không nhận CSS declaration string từ input. |
| style element textContent | Dangerous/conditional | CSS source có grammar riêng; tránh dynamic stylesheet. |
| CSS selector được tạo từ input | Dangerous | Dùng selector API với escaping đúng hoặc map key logic; không nối selector tùy ý. |
| CSS url(...) từ input | Dangerous | Validate URL và kiểm soát scheme/origin; tốt nhất dùng asset ID do server map. |

Nếu chỉ cần đổi theme, nhận khóa như light/dark/high-contrast và map sang class cố định. Nếu cần numeric dimension, parse thành số, giới hạn range và thêm unit do code quyết định. Không nhận raw style string.

## 8. Database sink

SQL sink cần phân biệt value, identifier, keyword và expression:

| API/operation | Phân loại | Required controls |
|---|---|---|
| PreparedStatement bind parameter | Trusted for values | Bind mọi value; validation và authorization vẫn cần. |
| ORM parameter binding | Trusted for values | Xác minh API thực sự bind, không phải raw fragment. |
| Query builder composable identifier | Conditional | Chọn logical key qua allowlist trước khi quote identifier. |
| Statement.execute với SQL nối chuỗi | Dangerous | Thay bằng prepared statement hoặc query builder có binding. |
| ORM raw query / literal fragment | Dangerous | Không nội suy input; review query source và bind values. |
| Dynamic ORDER BY/column/table | Conditional/dangerous | Allowlist logical key sang identifier/keyword cố định. |
| Stored procedure nhận dynamic SQL | Conditional/dangerous | Parameterize value; allowlist identifier; review quyền và execution context. |

Prepared statement không thể thông thường bind tên table hoặc column. Nếu cần sort column, nhận khóa API như createdAt rồi map sang identifier cố định; không nhận tên SQL nguyên văn. Identifier quoting bảo vệ cú pháp nhưng không quyết định actor có quyền truy cập cột/bảng đó hay không.

### 8.1. Trusted SQL value binding

~~~java
String sql = "SELECT id, display_name FROM app_user WHERE tenant_id = ? AND id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, tenantId);
    statement.setLong(2, userId);
    try (ResultSet result = statement.executeQuery()) {
        // Map các field được phép trả về.
    }
}
~~~

Query structure cố định, value được bind riêng. Vẫn phải kiểm tra tenant authorization và chỉ chọn cột cần thiết. Không trả entity hoặc row đầy đủ nếu caller không có quyền xem mọi field.

## 9. Shell và process execution sink

| API/operation | Phân loại | Required controls |
|---|---|---|
| Process API với executable cố định và argument array, shell disabled | Trusted with conditions | Allowlist executable/options; validate semantics; path/cwd/env/permissions/timeout/output limits. |
| Java ProcessBuilder với List<String> | Trusted with conditions | Không truyền command string qua shell; kiểm soát từng argument. |
| Python subprocess với list và shell=False | Trusted with conditions | Không bật shell; allowlist executable và option. |
| Node spawn/execFile với array và shell:false | Trusted with conditions | Executable cố định, argument mapping, option injection defense. |
| exec(commandString), shell=True hoặc cmd /c với input động | Dangerous | Loại bỏ; thay bằng argument array hoặc API chuyên dụng. |
| Shell script được tạo từ input | Prohibited for untrusted data | Script cố định; dữ liệu qua stdin/file format có cấu trúc. |

Argument array ngăn shell diễn giải ký tự trong argument, nhưng chương trình đích vẫn có thể coi một argument bắt đầu bằng dấu gạch ngang là option. Dùng delimiter -- nếu tool hỗ trợ, tên file do server tạo, logical option mapping và quyền tối thiểu. Không đưa secret vào command-line argument vì có thể lộ qua process listing hoặc telemetry.

## 10. Filesystem và upload sink

File sink có thể ghi đè file, đọc ngoài workspace hoặc phục vụ active content cùng origin ứng dụng:

| Sink/operation | Phân loại | Required controls |
|---|---|---|
| Storage API với object ID do server tạo | Trusted with conditions | Authorization, tenant scope, quota và object lifecycle. |
| Path resolve dưới root cố định | Conditional | Canonical path containment, symlink/reparse handling và race-resistant open. |
| File write với raw filename từ client | Dangerous | Tạo storage key mới; filename chỉ là metadata hiển thị đã validate. |
| Path concatenate từ request | Dangerous | Không ghép raw path; dùng server-side mapping. |
| Archive extract | Dangerous | Chặn path traversal, absolute path, symlink escape, entry count/size/depth. |
| File download | Conditional | Authorization, Content-Type, Content-Disposition, nosniff và origin policy. |
| HTML/SVG upload render inline | Dangerous | Sanitization/cô lập origin/sandbox hoặc attachment theo use case. |
| Temporary file | Conditional | Thư mục riêng, permission tối thiểu, tên ngẫu nhiên, cleanup và quota. |

Không dùng tên file do người dùng làm đường dẫn trực tiếp. Lưu filename gốc như metadata đã giới hạn; tạo storage key ngẫu nhiên và map qua database. Khi cần đọc/ghi, resolve object ID sau khi kiểm tra quyền. Kiểm tra containment và symlink ở thời điểm mở file, không chỉ normalize string trước đó.

## 11. Log, telemetry và audit sink

Log là một output sink có thể bị log injection hoặc rò rỉ dữ liệu:

| Sink/operation | Phân loại | Required controls |
|---|---|---|
| Structured logger với event schema allowlist | Trusted with conditions | Redact secret trước sink; giới hạn field và độ dài. |
| String concatenation vào log line | Dangerous | Tránh; chống CR/LF/control characters và log forging. |
| Ghi raw request/response/exception | Dangerous | Chỉ ghi metadata đã chọn; restricted diagnostics có policy riêng. |
| Metric label từ user input | Dangerous | Enum/cardinality giới hạn; không dùng raw ID/email/path. |
| Audit event append-only | Trusted with conditions | Actor/action/target/outcome, integrity, authorization và retention. |
| Trace baggage/attribute | Conditional | Allowlist field; không đưa token/PII vào span hoặc baggage. |

Structured logging không tự redaction. Một field JSON có thể chứa password hoặc token; JSON escaping chỉ giữ syntax hợp lệ. Không log toàn bộ exception object nếu message/stack có thể chứa query, URL, path hoặc dữ liệu nhạy cảm.

## 12. HTTP response, header và serialization sink

| Sink/operation | Phân loại | Required controls |
|---|---|---|
| JSON serializer từ response DTO allowlist | Trusted with conditions | Content-Type đúng; authorization và field exposure review. |
| XML serializer/marshaller | Trusted with conditions | XML grammar; parser/serializer config; không tự nối markup. |
| String concatenation tạo JSON/XML | Dangerous | Dùng serializer/marshaller chuẩn. |
| Response header API với giá trị đã validate | Conditional | Header grammar, CR/LF rejection và allowlist tên header. |
| Header value nối từ request | Dangerous | Không nhận raw input; dùng framework API và validation. |
| Content-Type chọn từ server-side representation | Trusted | Media type theo endpoint contract. |
| Content-Type lấy từ filename hoặc client header để phản hồi | Dangerous | Xác định từ server-side content detection/policy và contract. |
| Error response với code/message chung | Trusted with conditions | Không lộ stack trace, path, SQL hoặc secret. |

Response serializer không thay response DTO allowlist. Nếu entity có trường internalToken, passwordHash hoặc administrativeFlag, serialize trực tiếp có thể lộ chúng dù JSON syntax hoàn toàn hợp lệ.

HTTP header value phải tuân thủ grammar của header cụ thể. Không dùng HTML encoder cho header. Từ chối CR/LF và các control character không hợp lệ; không nối dữ liệu người dùng vào Location, Set-Cookie, Content-Disposition hoặc custom header mà không kiểm tra semantics.

## 13. Deserialization, template và parser sink

Một số sink không phải output trực tiếp nhưng diễn giải dữ liệu có thể kích hoạt code hoặc resource access:

| API/operation | Phân loại | Required controls |
|---|---|---|
| JSON parser với schema/DTO và limits | Trusted with conditions | Strict type/unknown-field policy, depth/size limits và no mass assignment. |
| XML parser hardened | Trusted with conditions | Tắt DTD/external entities/XInclude, secure processing và resource limits. |
| Java native ObjectInputStream trên dữ liệu không tin cậy | Dangerous/prohibited | Tránh native object deserialization; dùng format dữ liệu có schema và allowlist type nếu bắt buộc. |
| YAML loader safe mode | Conditional | Dùng safe loader, schema/type allowlist và giới hạn alias/depth/size. |
| Template engine auto-escaped | Trusted with conditions | Dùng đúng context và không bật raw/unescaped mode cho input. |
| Template raw HTML insertion | Dangerous | Chỉ nhận sanitized HTML từ pipeline được quản lý. |
| Regular expression với pattern do người dùng tạo | Dangerous | Allowlist/DSL giới hạn, timeout hoặc engine chống catastrophic backtracking. |

JSON parsing an toàn về mặt code execution không có nghĩa object được phép mass-assign vào domain entity. Parse vào DTO rõ ràng, validate, authorize và map field theo allowlist. Với XML, parser phải được harden trước khi xử lý document không tin cậy. Với template, auto-escaping phụ thuộc engine và cú pháp; raw mode phải được coi là dangerous sink.

## 14. Bảng tổng hợp trusted và dangerous sink

Bảng tổng hợp sau dùng làm điểm bắt đầu cho review. “Trusted with conditions” luôn yêu cầu các điều kiện ghi trong catalog và test tương ứng:

| Context | Trusted sink/pattern | Dangerous sink/pattern |
|---|---|---|
| HTML text | textContent, createTextNode, template auto-escape | innerHTML, outerHTML, document.write |
| HTML rich content | Sanitizer parser-based + allowlist + sink được review | Raw user HTML, sanitizer tự viết bằng regex |
| DOM attribute | Attribute tĩnh an toàn, value đã validate | Event handler, srcdoc, attribute name từ input |
| JavaScript | Function cố định, data qua JSON/text | eval, Function, string timer, inline handler |
| Script loading | Static pinned source, SRI/CSP theo policy | Dynamic script URL từ request hoặc remote config không kiểm soát |
| URL/navigation | URI builder, parsed URL allowlist | Raw redirect URL, javascript scheme, server fetch tùy ý |
| CSS | Class enum, typed/allowlisted property value | cssText, raw stylesheet, selector từ input |
| SQL | PreparedStatement bind value; identifier allowlist | SQL concatenation, raw query fragment |
| Shell | Fixed executable + argument array + shell disabled | Command string, shell=True với input động |
| Filesystem | Server-generated storage key, contained path | Raw filename/path concatenation, unsafe archive extract |
| Logging | Structured event allowlist + redaction | Raw payload, string-concatenated log line |
| HTTP response | Serializer + DTO allowlist + correct Content-Type | Manual JSON/XML concatenation, unvalidated header |
| XML parsing | Hardened parser with external access disabled | Parser cho phép external entity/DTD không cần thiết |
| Deserialization | Schema-bound data parser with limits | Native object deserialization từ nguồn không tin cậy |

Không sao chép bảng này như một allowlist API chung cho mọi ngôn ngữ. Tên hàm, default và behavior có thể khác theo framework/version. Catalog của tổ chức phải trỏ tới API cụ thể đang dùng, phiên bản thư viện và test xác nhận.

## 15. Cách xây dựng catalog từ code

Một quy trình kiểm kê có thể bắt đầu bằng tìm kiếm tĩnh rồi xác minh thủ công:

1. Tìm các API sink phổ biến trong frontend/backend code.
2. Tìm wrapper nội bộ như renderHtml, runCommand, executeQuery, writeUpload, logRequest.
3. Theo dataflow từ request/queue/file/database tới call site.
4. Xác định context thực tế và loại dữ liệu tại thời điểm sink nhận.
5. Kiểm tra transform trước sink: validation, authorization, canonicalization, sanitizer, encoder hoặc parameter binding.
6. Xem wrapper có bị bypass hoặc có overload nguy hiểm không.
7. Gắn test ID và owner vào từng record.
8. Phân loại finding: compliant, needs review, prohibited hoặc approved exception.
9. Cập nhật catalog khi thêm framework, dependency hoặc sink mới.

Ví dụ pattern tìm kiếm có thể gồm innerHTML, insertAdjacentHTML, document.write, eval, Function, exec, queryRaw, createStatement, ProcessBuilder, shell, FileOutputStream, Paths.get, logger calls, response header APIs và XML parser factories. Tìm kiếm chỉ là cách phát hiện candidate; không thể kết luận một call site an toàn hoặc nguy hiểm chỉ dựa trên tên API.

Static analysis có thể giúp theo dõi source-to-sink flow, phát hiện taint chưa được xử lý hoặc ngăn API bị cấm. Nhưng rule cần phù hợp với framework và wrapper nội bộ. False positive cần được giải quyết bằng annotation/abstraction có review, không bằng cách tắt toàn bộ rule.

## 16. Wrapper an toàn và API nội bộ

Tạo wrapper có thể làm cách dùng đúng trở nên dễ hơn:

- renderPlainText(element, value) luôn dùng textContent.
- buildAllowedRedirect(logicalTarget) chỉ map các route nội bộ đã định nghĩa.
- queryRecords(sqlTemplate, values) dùng parameter binding và không nhận raw value fragment.
- runApprovedTool(toolKey, args) map toolKey sang executable cố định và kiểm tra schema argument.
- writeUserUpload(objectId, stream) resolve storage location từ server-side metadata.
- logSecurityEvent(eventType, fields) dùng schema allowlist và redaction.

Wrapper không được che giấu rủi ro hoặc biến thành một API nhận raw string tổng quát. Ví dụ runCommand(commandString) chỉ đổi tên dangerous sink, không làm nó an toàn. Wrapper cần API typed, input contract rõ, quyền tối thiểu và test. Không cung cấp escape hatch như rawHtml, rawSql hoặc shellFragment cho code nghiệp vụ thông thường.

## 17. Quản trị exception và risk acceptance

Một số use case có thể cần sink vốn bị phân loại dangerous, ví dụ rich HTML editor, template engine hoặc công cụ phân tích biểu thức. Khi không thể loại bỏ:

1. Mô tả business purpose và lý do không có lựa chọn an toàn hơn.
2. Xác định source, actor, tenant, data classification và threat model.
3. Giới hạn context, route, quyền và thời gian sử dụng.
4. Chỉ định owner kỹ thuật và risk owner có thẩm quyền.
5. Ghi mitigation cụ thể, ví dụ sanitizer, sandbox, allowlist, resource limits hoặc isolated origin.
6. Tạo test bắt buộc và regression gate.
7. Đặt ngày hết hạn exception và lịch review.
8. Thu hồi exception khi tính năng bị bỏ hoặc mitigation không còn đúng.

Không chấp nhận exception vô thời hạn chỉ vì code đã tồn tại lâu. Không ghi raw payload hoặc dữ liệu nhạy cảm vào exception record. Risk acceptance không thay thế nghĩa vụ xử lý lỗ hổng theo policy và không được dùng để bỏ qua security invariant.

## 18. Kiểm thử catalog và source-to-sink flow

Mỗi trusted sink cần test chứng minh điều kiện an toàn. Mỗi dangerous sink cần test hoặc static rule chứng minh input không thể đến đó theo đường không được phép:

| Context | Test/kiểm soát | Kết quả mong đợi |
|---|---|---|
| HTML text | Input chứa markup và event-like text đi vào textContent | DOM chỉ có text node, không tạo element/handler. |
| HTML rich content | Fixture ngoài allowlist qua sanitizer | DOM cuối không có tag/attribute/URL ngoài policy. |
| DOM attribute | URL scheme lạ và event attribute | URL bị từ chối; không tạo event handler. |
| JavaScript | Tìm eval/Function/string timer; thử input vào data path | Không có code execution từ input; data được truyền như value. |
| Script loading | Dynamic URL ngoài allowlist hoặc SRI mismatch | Không tải script ngoài policy; integrity mismatch bị browser chặn. |
| URL | Open redirect, host lookalike, scheme-relative URL, redirect chain | Chỉ đích được phép được chấp nhận. |
| CSS | Value chứa declaration separator hoặc URL | Chỉ class/typed value được phép; không thêm declaration khác. |
| SQL | Input chứa quote/comment và identifier lạ | Value được bind; identifier ngoài allowlist bị từ chối. |
| Shell | Argument có metacharacter và option-like filename | Không có shell interpretation; option không được phép bị từ chối. |
| Filesystem | Traversal, symlink escape, absolute path và archive entry | Không đọc/ghi ngoài workspace. |
| Log | CR/LF, token marker và payload dài | Không giả mạo log; secret bị redaction; field bị giới hạn. |
| HTTP header | CR/LF và giá trị sai grammar | Request bị từ chối hoặc header không được tạo; không có response splitting. |
| JSON/XML | Unknown field, duplicate key, XXE và deep nesting | Schema/parser policy được áp dụng; không có external access hoặc cạn tài nguyên. |
| Governance | Sink mới không có owner/test/catalog record | CI/review yêu cầu phân loại trước khi merge. |

Kiểm thử không chỉ so sánh output string. Với browser sink, kiểm tra DOM cuối và network behavior; với SQL, kiểm tra query structure và data access; với shell, kiểm tra argument vector/process config trong helper test; với filesystem, xác minh file không thể thoát workspace; với log, tìm secret marker sau formatter/collector.

## 19. Governance trong vòng đời phát triển

Catalog cần gắn với quy trình thay đổi phần mềm:

- **Design review:** kiến trúc sư xác định source/sink mới và yêu cầu control.
- **Pull request:** developer cập nhật catalog khi thêm sink, wrapper hoặc dependency có semantics mới.
- **CI:** static analysis, forbidden API rules, unit/integration tests và dependency checks.
- **Release review:** xác minh exception còn hiệu lực, test pass và owner được chỉ định.
- **Runtime monitoring:** theo dõi CSP violation, validation failure, blocked URL, command failure và log redaction event theo policy.
- **Periodic review:** rà soát sink không còn dùng, dependency thay đổi, exception hết hạn và finding tồn đọng.
- **Incident response:** cập nhật catalog khi phát hiện đường source-to-sink mới hoặc bypass control.

Đặt tiêu chí hoàn thành rõ: không có dangerous sink mới chưa phân loại; trusted sink có điều kiện phải có test; exception có owner và expiry; finding nghiêm trọng có remediation hoặc risk acceptance hợp lệ. Không biến catalog thành tài liệu chỉ cập nhật khi audit sắp diễn ra.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Gắn nhãn API là safe tuyệt đối | Call site có thể dùng sai context hoặc loại dữ liệu. | Ghi điều kiện và accepted data type. |
| Chỉ liệt kê hàm nguy hiểm, không theo dataflow | Bỏ sót wrapper và source gián tiếp như queue/database. | Theo source-to-sink flow và trust boundary. |
| Cho rằng validation thay encoding | Dữ liệu hợp lệ vẫn có thể phá parser context. | Encode/sanitize đúng sink. |
| Cho rằng encoder thay authorization | Có thể hiển thị hoặc truy cập dữ liệu actor không có quyền. | Kiểm tra quyền độc lập. |
| Cho rằng prepared statement bind identifier | Dynamic table/column vẫn có thể bị nối chuỗi. | Allowlist identifier và bind value riêng. |
| Cho rằng argument array ngăn mọi command abuse | Executable vẫn có option injection hoặc quyền quá rộng. | Allowlist option, path, cwd, env và quyền. |
| Cho rằng setAttribute luôn an toàn | href/src/style/event attribute có semantics riêng. | Phân loại theo attribute name và value policy. |
| Chỉ redaction ở log viewer | Secret đã được gửi tới storage/collector. | Redact trước sink đầu tiên. |
| Exception không có expiry | Dangerous sink trở thành nợ bảo mật vô thời hạn. | Owner, mitigation, test và ngày hết hạn. |
| Tắt static analysis vì false positive | Dangerous sink mới không được phát hiện. | Cải thiện rule/wrapper và review suppression từng finding. |

## 21. Checklist lập và rà soát sink catalog

1. Catalog có bao phủ HTML/DOM, JavaScript, URL, CSS, SQL, shell, filesystem, log, HTTP và serialization/parser không?
2. Mỗi sink có API/call site cụ thể, context và accepted data type không?
3. Source-to-sink flow có bao gồm request, upload, queue, webhook, database và dependency output không?
4. Trusted sink có ghi điều kiện, giới hạn và API misuse cần tránh không?
5. Dangerous sink có remediation, forbidden API rule hoặc exception được quản lý không?
6. Validation, canonicalization, authorization, sanitizer và output encoding có được phân biệt rõ không?
7. Test có xác minh behavior cuối tại DOM/database/process/filesystem/log/HTTP response không?
8. Wrapper nội bộ có typed contract và không nhận raw fragment tổng quát không?
9. Mỗi record có owner, evidence, review date và trạng thái không?
10. Exception có risk owner, mitigation, test và expiry không?
11. CI có phát hiện sink mới hoặc call site bypass wrapper không?
12. Catalog có được cập nhật khi nâng framework, parser, ORM, process API hoặc logging library không?
13. Có quy trình xử lý finding và incident khi phát hiện source-to-sink path mới không?

Danh mục trusted sink và dangerous sink giúp biến quy tắc xử lý dữ liệu không tin cậy thành kiểm soát có thể review và kiểm thử. Hãy ghi rõ source, context, API, điều kiện an toàn, owner và evidence cho từng sink. Trusted sink chỉ đáng tin khi dùng đúng loại dữ liệu và đúng điều kiện; dangerous sink cần bị loại bỏ, bọc bằng abstraction có kiểm soát hoặc được chấp thuận ngoại lệ có thời hạn. Duy trì catalog cùng code, CI và incident process để các thay đổi framework hoặc dependency không âm thầm mở lại đường injection.
