# Đầu vào truy vấn (Query input)

Đầu vào truy vấn (query input) là dữ liệu mà client gửi để chọn, lọc, tìm kiếm, sắp xếp, phân trang hoặc xác định tài nguyên trong một request. Dữ liệu này thường xuất hiện trong query string của URL, nhưng cũng có thể nằm trong path parameter, request body, header, cookie hoặc message được chuyển tiếp giữa các service. Vì đầu vào có thể do client kiểm soát, mọi giá trị cần được phân tích cú pháp, xác thực và sử dụng theo đúng ngữ cảnh trước khi tác động tới dữ liệu hoặc hành vi hệ thống.

Một tham số như `id` có thể chọn một bản ghi; `sort` có thể chọn cột sắp xếp; `redirect` có thể quyết định nơi trình duyệt chuyển tới; `url` có thể khiến backend gọi một địa chỉ mạng; `filter` có thể trở thành điều kiện truy vấn database. Nếu ứng dụng nối trực tiếp các giá trị này vào câu SQL, biểu thức NoSQL, lệnh hệ điều hành, đường dẫn tệp hoặc template, dữ liệu đầu vào có thể thay đổi cấu trúc của thao tác thay vì chỉ cung cấp giá trị.

Rà soát query input cần xem cả nguồn dữ liệu, cách parse, quy tắc chuẩn hóa, kiểm tra kiểu và miền giá trị, nơi sử dụng, ranh giới tin cậy và phản hồi khi dữ liệu không hợp lệ. Bài học này tập trung vào cách kiểm kê đầu vào, thiết kế schema và validation, phòng tránh injection và parameter pollution, xử lý encoding nhất quán, kiểm thử an toàn và theo dõi các thay đổi của bề mặt đầu vào.

## 1. Query input trong bề mặt tấn công

Trong HTTP, query string thường nằm sau dấu ? trong URL và chứa các cặp tên-giá trị. Ví dụ:

~~~http
GET /api/orders?status=pending&page=2&limit=25 HTTP/1.1
Host: app.example.org
Accept: application/json
~~~

Trong ví dụ, `status`, `page` và `limit` là đầu vào do client cung cấp. Server cần quyết định tên nào được hỗ trợ, mỗi tham số có kiểu gì, giá trị hợp lệ ra sao và chúng được phép ảnh hưởng tới truy vấn nào.

Không phải mọi đầu vào đều là query string. Bề mặt đầu vào có thể gồm:

| Nguồn | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Query string | `?id=42&sort=createdAt` | SQL/NoSQL injection, tham số trùng, lộ dữ liệu qua URL |
| Path parameter | `/users/{id}` | Truy cập object ngoài quyền, path confusion |
| Request body | JSON, form, XML | Mass assignment, parser ambiguity, injection |
| Header | `X-Tenant-ID`, `X-Filter` | Giả mạo context, parser khác nhau |
| Cookie | Session state, preference | Session tampering, dữ liệu không tin cậy |
| File metadata | Tên file, content type | Path traversal, parser abuse |
| Message / event | Queue payload, webhook | Dữ liệu không tin cậy được xử lý bất đồng bộ |
| Search expression | Filter, query language | Biểu thức quá rộng, injection hoặc tiêu thụ tài nguyên |

Một đầu vào có thể đi qua nhiều thành phần: CDN, WAF, reverse proxy, API gateway, framework, middleware, service và database. Nếu các lớp diễn giải cùng một chuỗi theo cách khác nhau, ứng dụng có thể kiểm tra một giá trị nhưng lại sử dụng một giá trị khác.

## 2. Lập inventory cho đầu vào

Bắt đầu bằng cách liệt kê mọi điểm nhận dữ liệu từ bên ngoài và các tham số có ảnh hưởng tới quyết định nghiệp vụ hoặc kỹ thuật.

### 2.1. Nguồn thu thập

Kết hợp các nguồn có thẩm quyền:

- OpenAPI hoặc API specification.
- Route, controller, resolver và DTO trong source code.
- API gateway, ingress và reverse proxy configuration.
- Form, search, filter và URL trong frontend.
- GraphQL schema và resolver.
- Webhook, queue consumer và scheduled job.
- Log request đã được che dữ liệu nhạy cảm.
- Tài liệu tích hợp với đối tác.
- Test case và contract test hiện có.

Tài liệu API có thể thiếu endpoint cũ hoặc tham số được hỗ trợ ngầm. Đối chiếu specification với route thực tế và nơi tham số được đọc trong code.

### 2.2. Trường thông tin cho mỗi tham số

| Trường | Mục đích |
|---|---|
| Input ID | Mã định danh tham số |
| Endpoint / operation | API hoặc chức năng nhận dữ liệu |
| Tên và nguồn | Tên tham số và vị trí truyền |
| Kiểu dữ liệu | String, integer, boolean, enum, array, object |
| Cardinality | Một giá trị hay nhiều giá trị |
| Required / optional | Có bắt buộc hay không |
| Default | Giá trị mặc định nếu thiếu |
| Allowed domain | Miền giá trị, range hoặc enum |
| Max size | Độ dài, số phần tử hoặc kích thước |
| Normalization | Quy tắc decode và chuẩn hóa |
| Consumer | Thành phần sử dụng dữ liệu |
| Security impact | Có ảnh hưởng truy vấn, quyền, URL, file hoặc command không |
| Owner | Nhóm chịu trách nhiệm |
| Evidence | Schema, code path, test và thời điểm xác minh |

Không ghi giá trị token, mật khẩu hoặc dữ liệu cá nhân thật vào inventory. Nếu tham số có thể chứa dữ liệu nhạy cảm, chỉ lưu tên, kiểu, quy tắc và ví dụ giả lập.

### 2.3. Phân loại mức độ ảnh hưởng

Có thể chia tham số thành các nhóm:

- **Presentation:** ngôn ngữ, theme, định dạng hiển thị.
- **Selection:** ID, status, category, date range.
- **Query control:** filter, search, sort, page, limit.
- **Routing:** redirect, return URL, callback.
- **Network target:** URL, hostname, IP, port.
- **File selection:** filename, path, object key.
- **Identity context:** tenant, account, user, organization.
- **Security control:** role, permission, includeHidden, debug.
- **Expression:** query language, filter expression, template hoặc rule.

Những nhóm điều khiển truy vấn, định tuyến, mạng, tệp, danh tính và quyền cần được xem xét kỹ vì chúng có thể làm thay đổi phạm vi dữ liệu hoặc hành động của hệ thống.

## 3. Ranh giới tin cậy và luồng xử lý

Dữ liệu từ client luôn phải được xem là không đáng tin cậy, kể cả khi giao diện chỉ cung cấp dropdown hoặc date picker. Người gọi có thể tạo request trực tiếp và gửi giá trị không xuất hiện trong giao diện.

~~~mermaid
flowchart LR
    C[Client input] --> E[CDN / WAF]
    E --> G[API gateway]
    G --> P[Parser]
    P --> V[Schema and validation]
    V --> A[Authorization and business rules]
    A --> Q[Safe query or operation]
    Q --> D[(Database / service)]
    P --> L[Sanitized security log]
    V --> L
    A --> L
~~~

Ở mỗi chặng cần trả lời:

1. Dữ liệu được parse ở đâu?
2. Có decode hoặc normalize bao nhiêu lần?
3. Schema nào xác định kiểu và số lượng giá trị?
4. Validation được thực hiện trước hay sau authorization?
5. Tham số có thể tác động tới câu truy vấn, đường dẫn hoặc đích mạng nào?
6. Thành phần downstream có parse lại dữ liệu không?
7. Lỗi validation được xử lý nhất quán ra sao?
8. Log có ghi dữ liệu thô hoặc dữ liệu nhạy cảm không?

Validation tại frontend chỉ cải thiện trải nghiệm. Quy tắc bảo mật phải được thực thi ở server-side và ở mọi service nhận dữ liệu trực tiếp.

## 4. Parse, decode và canonicalization

Một chuỗi có thể có nhiều biểu diễn tương đương hoặc gần tương đương do percent-encoding, Unicode, dấu phân cách, khoảng trắng và quy tắc của framework. Nếu WAF, gateway và ứng dụng chuẩn hóa khác nhau, một giá trị có thể vượt qua kiểm tra ở lớp trước nhưng được hiểu khác ở lớp sau.

### 4.1. Quy tắc xử lý

- Chọn một parser chuẩn cho từng định dạng.
- Xác định rõ query string có cho phép tham số lặp hay không.
- Decode theo đúng quy tắc giao thức và đúng số lần.
- Không decode lặp lại dữ liệu đã được decode.
- Chuẩn hóa Unicode khi nghiệp vụ cần so sánh chuỗi.
- Giữ nguyên phân biệt chữ hoa/thường nếu hệ thống đích phân biệt.
- Xác định cách xử lý dấu +, %20, dấu & và dấu =.
- Từ chối encoding sai định dạng hoặc ký tự không hợp lệ.
- Không tự động sửa dữ liệu mơ hồ rồi tiếp tục dùng cho quyết định bảo mật.

### 4.2. Raw value và canonical value

Trong một số hệ thống, có thể cần giữ metadata về giá trị gốc để điều tra và một giá trị đã parse để xử lý. Hai giá trị phải được phân biệt rõ:

- `raw_input`: chuỗi nhận được từ request, chỉ dùng theo chính sách bảo toàn bằng chứng.
- `parsed_value`: giá trị sau khi parser chuẩn xử lý.
- `validated_value`: giá trị đã vượt qua schema và business validation.

Không dùng raw input sau khi đã quyết định dựa trên validated value. Không tạo một canonical value bằng cách loại bỏ tùy tiện ký tự có thể thay đổi ý nghĩa của dữ liệu.

### 4.3. Percent-encoding và Unicode

Một ký tự có thể xuất hiện trực tiếp hoặc dưới dạng percent-encoded trong URL. Một số ký tự Unicode có thể có nhiều biểu diễn. Cần xác định parser và quy tắc chuẩn hóa trước khi so sánh hoặc áp dụng allowlist.

Đối với tên tài khoản, hostname, identifier và đường dẫn, dùng quy tắc canonicalization phù hợp với chuẩn của từng loại dữ liệu. Không áp dụng cùng một phép biến đổi cho mọi chuỗi.

## 5. Thiết kế schema và validation

Validation xác nhận đầu vào phù hợp với hợp đồng mà ứng dụng hỗ trợ. Một schema tốt định nghĩa kiểu, miền giá trị, cardinality, giới hạn kích thước và quan hệ giữa các trường.

### 5.1. Các lớp validation

| Lớp | Kiểm tra | Ví dụ |
|---|---|---|
| Presence | Có bắt buộc không? | `page` phải có hoặc dùng default |
| Type | Đúng kiểu dữ liệu không? | `limit` là số nguyên |
| Syntax | Đúng định dạng không? | UUID, ngày ISO 8601, email |
| Range | Có nằm trong miền cho phép? | `limit` từ 1 đến 100 |
| Length | Có quá dài không? | `q` tối đa 200 ký tự |
| Cardinality | Có bao nhiêu giá trị? | `sort` chỉ được xuất hiện một lần |
| Enum / allowlist | Có thuộc tập giá trị cho phép? | `status` là pending, paid hoặc cancelled |
| Relationship | Các trường có nhất quán không? | `startDate` không sau `endDate` |
| Business rule | Có hợp lệ theo trạng thái nghiệp vụ? | Chỉ hủy đơn khi chưa giao |

Validation phải chạy ở server-side. Có thể dùng schema validation library hoặc framework binding, nhưng cần hiểu hành vi của parser và cách xử lý trường không được khai báo.

### 5.2. Allowlist thay vì denylist

Ưu tiên xác định giá trị hợp lệ:

- Enum cho trạng thái.
- Số nguyên trong range cho page và limit.
- UUID hoặc identifier theo định dạng cụ thể.
- Hostname thuộc danh sách đã cấu hình.
- Sort key ánh xạ tới tên cột được phép.
- Ngôn ngữ hoặc locale trong tập hỗ trợ.

Denylist thường bỏ sót biến thể encoding, cú pháp hoặc ngữ cảnh. Việc loại một vài ký tự nguy hiểm không bảo đảm dữ liệu còn lại an toàn cho mọi nơi sử dụng.

### 5.3. Validation không thay thế authorization

Một `tenantId` đúng định dạng UUID vẫn có thể thuộc tenant khác. Một `orderId` hợp lệ vẫn có thể không thuộc về người gọi. Sau validation, server cần kiểm tra principal có quyền với tài nguyên và hành động cụ thể.

## 6. Tham số lặp và HTTP Parameter Pollution

HTTP Parameter Pollution (HPP) xảy ra khi cùng một tên tham số xuất hiện nhiều lần và các thành phần xử lý khác nhau. Ví dụ:

~~~http
GET /search?role=user&role=admin HTTP/1.1
Host: app.example.org
~~~

Một parser có thể lấy giá trị đầu, parser khác lấy giá trị cuối, một framework có thể tạo array và một middleware có thể nối thành chuỗi. Nếu gateway kiểm tra một giá trị nhưng ứng dụng sử dụng giá trị khác, quyết định bảo mật có thể bị sai lệch.

Cần xác định cho từng tham số:

- Có cho phép xuất hiện nhiều lần không?
- Nếu có, thứ tự có ý nghĩa không?
- Parser trả về scalar hay array?
- Gateway và ứng dụng có cùng quy tắc không?
- Tham số lặp có bị từ chối ở điểm biên không?
- Có tham số nào bị gộp giữa query và body không?

Đối với tham số nhạy cảm như `role`, `tenant`, `redirect`, `sort` hoặc `limit`, nên từ chối trường hợp lặp nếu nghiệp vụ chỉ cho phép một giá trị. Nếu tham số thực sự là danh sách, định nghĩa rõ schema array và giới hạn số phần tử.

Không giả định mọi framework đều xử lý tham số lặp giống nhau. Kiểm thử qua toàn bộ đường đi từ edge tới ứng dụng.

## 7. SQL injection và truy vấn dữ liệu

SQL injection có thể xảy ra khi dữ liệu đầu vào được ghép trực tiếp vào câu SQL và làm thay đổi cấu trúc truy vấn.

### 7.1. Dùng parameterized query

Ví dụ minh họa không an toàn:

~~~text
sql = "SELECT * FROM users WHERE email = '" + input + "'"
~~~

Cách an toàn hơn là bind giá trị qua parameter:

~~~sql
SELECT id, display_name
FROM users
WHERE email = :email
~~~

Ứng dụng truyền giá trị `email` riêng qua API parameter binding của driver hoặc ORM. Database xử lý giá trị như dữ liệu, không phải cú pháp SQL.

### 7.2. Dynamic identifier

Parameter binding thường áp dụng cho giá trị, không áp dụng trực tiếp cho tên bảng, tên cột hoặc từ khóa SQL. Nếu người dùng chọn sort field, ánh xạ từ enum sang identifier được định nghĩa sẵn:

~~~text
allowedSort = {
  "created": "created_at",
  "name": "display_name"
}

column = allowedSort.get(request.sort)
if column is absent:
    reject request

query = buildQueryUsingTrustedIdentifier(column)
~~~

Không nối trực tiếp `sort` hoặc `order` từ client vào SQL. Với ASC/DESC, dùng enum hoặc lựa chọn boolean đã xác thực.

### 7.3. Search và wildcard

Tham số tìm kiếm có thể chứa wildcard như % hoặc _. Nếu nghiệp vụ yêu cầu tìm literal, cần escape wildcard theo quy tắc của database. Đồng thời giới hạn độ dài, số kết quả, timeout và độ phức tạp của truy vấn.

## 8. NoSQL, search engine và query language

NoSQL database và search engine cũng có cấu trúc biểu thức. Nếu ứng dụng chuyển JSON đầu vào thành query object trực tiếp, client có thể đưa operator hoặc cấu trúc ngoài dự kiến.

Các rủi ro:

- Nhận object thay vì scalar khi schema chỉ cho phép chuỗi.
- Cho phép operator do client gửi thay vì giá trị dữ liệu.
- Dùng trực tiếp filter JSON làm điều kiện database.
- Không giới hạn độ sâu hoặc số phần tử của query.
- Cho phép wildcard hoặc regular expression tốn tài nguyên.
- Dùng field name tùy ý làm đường dẫn truy vấn.

Kiểm soát:

- Định nghĩa schema cho từng filter.
- Chỉ cho phép field và operator nằm trong allowlist.
- Chuyển dữ liệu client thành query object do server xây dựng.
- Giới hạn depth, số điều kiện, số phần tử và thời gian thực thi.
- Không chấp nhận operator hoặc field control ngoài hợp đồng.
- Áp dụng authorization cho từng record và tenant.
- Dùng timeout, quota và pagination có giới hạn.

Với search engine, cần kiểm soát cả query syntax, analyzer, wildcard, regex, aggregation và quyền truy cập index. Một truy vấn hợp lệ về cú pháp vẫn có thể gây tải lớn hoặc trả dữ liệu ngoài phạm vi.

## 9. Command injection và tham số hệ điều hành

Rủi ro command injection xuất hiện khi ứng dụng đưa đầu vào vào shell command hoặc chương trình hệ điều hành theo cách có thể làm thay đổi cấu trúc lệnh.

Ưu tiên không gọi shell nếu có thư viện hoặc API chuyên dụng. Nếu cần gọi process:

- Dùng API truyền executable và từng argument riêng, không ghép thành command string.
- Không cho client quyết định executable hoặc đường dẫn chương trình.
- Dùng allowlist cho argument và giới hạn kiểu dữ liệu.
- Chạy với user và quyền hệ điều hành tối thiểu.
- Giới hạn environment, working directory, file và network access.
- Đặt timeout và giới hạn output.
- Không đưa dữ liệu đầu vào vào shell expansion hoặc script.
- Ghi log metadata nhưng không ghi secret.

Escape chuỗi theo một shell không phải giải pháp phổ quát vì cú pháp khác nhau giữa shell, hệ điều hành và API process. Thiết kế tốt nhất là tránh diễn giải dữ liệu như mã lệnh.

## 10. LDAP, template và các ngữ cảnh biểu thức khác

Đầu vào có thể được dùng trong LDAP filter, template engine, expression language, regular expression hoặc rule engine. Mỗi ngữ cảnh có cú pháp và cách escape riêng.

### 10.1. LDAP

Dùng API xây dựng filter và escaping theo chuẩn LDAP cho từng loại giá trị. Không nối chuỗi đầu vào trực tiếp vào filter. Giới hạn base DN, attribute được tìm và phạm vi kết quả; áp dụng quyền truy cập directory.

### 10.2. Template

Không coi dữ liệu người dùng là template. Dùng template cố định do ứng dụng kiểm soát, truyền dữ liệu qua biến và bật auto-escaping phù hợp với context HTML, attribute, JavaScript hoặc URL.

### 10.3. Regular expression

Nếu người dùng cung cấp pattern, giới hạn độ dài và độ phức tạp, dùng engine có timeout hoặc giới hạn tài nguyên khi hỗ trợ. Tránh để một biểu thức gây backtracking quá lớn. Nếu chỉ cần tìm chuỗi literal, escape theo API của regex engine hoặc dùng phép tìm chuỗi thông thường.

### 10.4. Expression và rule engine

Không thực thi expression tùy ý từ client trong context có quyền của ứng dụng. Định nghĩa DSL hẹp, parser an toàn, operator allowlist, giới hạn độ sâu và tập hàm được phép.

## 11. SSRF và đầu vào URL

Tham số URL có thể khiến backend kết nối tới địa chỉ do client chọn. Đây là bề mặt thường gặp của Server-Side Request Forgery (SSRF), nhất là với chức năng import từ URL, preview link, webhook test hoặc fetch ảnh.

Không chỉ kiểm tra chuỗi URL bằng regex. Cần:

- Chỉ cho phép scheme cần thiết, thường là HTTPS.
- Dùng allowlist hostname hoặc destination theo nghiệp vụ.
- Parse URL bằng thư viện chuẩn và kiểm tra từng thành phần.
- Xác minh DNS resolution và địa chỉ IP đích theo chính sách.
- Chặn loopback, link-local, private network và metadata endpoint khi không được phép.
- Xử lý DNS rebinding và thay đổi địa chỉ sau redirect.
- Tắt redirect hoặc kiểm tra lại mọi hop.
- Giới hạn port, response size, timeout và số redirect.
- Áp dụng egress firewall hoặc proxy kiểm soát.
- Không gửi credential nội bộ tới destination do client chọn.

Nếu nghiệp vụ cần fetch tài nguyên bên ngoài, dùng proxy fetcher được cô lập và giới hạn domain, loại nội dung, kích thước, thời gian và giao thức. Không cho phép URL trở thành đường truy cập tùy ý vào mạng nội bộ.

## 12. Open redirect và callback URL

Tham số `redirect`, `returnUrl` hoặc `next` có thể điều khiển nơi trình duyệt chuyển tới sau đăng nhập hoặc thao tác. Nếu chấp nhận URL tùy ý, ứng dụng có thể trở thành trung gian chuyển hướng tới trang lừa đảo hoặc làm rò rỉ dữ liệu trong một số luồng.

Biện pháp:

- Ưu tiên route tương đối trong ứng dụng thay vì URL tuyệt đối.
- Dùng allowlist origin hoặc callback URI đã đăng ký.
- Parse URL theo thư viện chuẩn, không so sánh bằng prefix chuỗi đơn giản.
- Kiểm tra scheme, hostname, port và path.
- Chuẩn hóa trước khi so sánh và kiểm tra lại sau redirect nếu có.
- Không dùng wildcard domain rộng nếu không cần.
- Với OAuth, so khớp redirect URI chính xác theo cấu hình client.
- Tránh đặt token hoặc mã xác thực trong URL redirect.

Một URL bắt đầu bằng tên miền hợp lệ vẫn có thể chứa hostname khác sau ký tự @ hoặc biến thể encoding. Dùng parser chuẩn và so sánh thành phần hostname thực tế.

## 13. Path, filename và file selection

Tham số `file`, `path`, `name` hoặc object key có thể dẫn tới path traversal nếu được dùng để truy cập filesystem trực tiếp.

Kiểm soát:

- Ưu tiên nhận object ID hoặc logical key, rồi ánh xạ server-side tới vị trí tệp.
- Không nối path do client cung cấp vào thư mục gốc.
- Chuẩn hóa đường dẫn bằng API filesystem phù hợp.
- Kiểm tra canonical path vẫn nằm trong thư mục được phép.
- Xử lý separator khác nhau, symlink và case sensitivity theo hệ điều hành.
- Không dựa vào loại bỏ `../` đơn giản.
- Giới hạn extension, MIME type, kích thước và nội dung file theo nhu cầu.
- Tách vùng upload khỏi vùng thực thi.
- Dùng tên file do server tạo khi lưu.
- Áp dụng authorization cho object và thao tác download.

Không cho phép người dùng chọn đường dẫn hệ thống tùy ý. Với object storage, kiểm tra bucket, prefix, tenant và quyền của object thay vì chỉ kiểm tra chuỗi key.

## 14. JSON input, mass assignment và prototype pollution

JSON có thể chứa object lồng nhau, array và thuộc tính do client tự chọn. Nếu server ánh xạ toàn bộ JSON vào model nội bộ, các trường không được phép có thể bị cập nhật.

Ví dụ, API cập nhật hồ sơ chỉ cần `displayName` và `phone` nhưng client gửi thêm `role`, `tenantId` hoặc `isAdmin`. Validation kiểu dữ liệu không đủ; cần input DTO hoặc field allowlist.

Kiểm soát:

- Định nghĩa schema cho object và nested object.
- Từ chối hoặc bỏ qua trường ngoài hợp đồng theo chính sách rõ ràng.
- Dùng DTO riêng cho request và entity nội bộ.
- Không bind trực tiếp JSON vào model có thuộc tính quyền hoặc trạng thái.
- Kiểm tra quyền theo từng thuộc tính.
- Giới hạn độ sâu, số phần tử và kích thước JSON.
- Xử lý duplicate key theo parser có quy tắc xác định.
- Cập nhật parser và thư viện để xử lý prototype-related keys an toàn.
- Không merge object không tin cậy vào cấu hình hoặc prototype dùng chung.

Prototype pollution chủ yếu liên quan tới môi trường và thư viện JavaScript khi object không tin cậy được merge hoặc xử lý không an toàn. Cần kiểm tra dependency và dùng cấu trúc dữ liệu phù hợp; không giả định mọi parser JSON đều có cùng hành vi.

## 15. GraphQL và query complexity

GraphQL cho phép client chọn field, nested relation, alias và fragment. Query có thể hợp lệ về schema nhưng quá sâu hoặc quá rộng, tạo tải lớn hoặc truy cập dữ liệu ngoài phạm vi nếu resolver thiếu authorization.

Cần:

- Xác thực và phân quyền tại resolver hoặc service layer.
- Kiểm tra quyền trên từng object và field nhạy cảm.
- Giới hạn query depth, complexity và số alias.
- Giới hạn pagination và batch size.
- Dùng allowlist operation hoặc persisted query khi phù hợp.
- Bảo vệ introspection theo chính sách môi trường.
- Giới hạn timeout và tài nguyên.
- Tách cache theo principal và tenant.
- Theo dõi query bất thường và resolver tốn tài nguyên.

Không dựa vào việc GraphQL chỉ có một endpoint để xem nhẹ inventory. Cần kiểm kê query, mutation, field và resolver như các operation có thể tác động tới dữ liệu.

## 16. Pagination, filter, sort và search

Các tham số truy vấn thường được dùng để điều khiển khối lượng dữ liệu. Chúng có thể gây rò rỉ hoặc tiêu thụ tài nguyên nếu không có giới hạn.

### 16.1. Pagination

- Giới hạn `limit` hoặc page size tối đa.
- Xác thực `page`, `offset` hoặc cursor.
- Không cho phép số âm hoặc overflow.
- Ưu tiên cursor pagination cho tập dữ liệu lớn khi phù hợp.
- Kiểm tra quyền trên toàn bộ tập kết quả.
- Không để cursor có thể truy cập tenant hoặc filter khác.
- Giới hạn thời gian truy vấn và tổng số bản ghi xuất.

### 16.2. Filter

- Định nghĩa field và operator được hỗ trợ.
- Xác thực kiểu dữ liệu cho từng field.
- Không chuyển filter JSON tùy ý thành query database.
- Giới hạn số điều kiện và độ sâu lồng nhau.
- Áp dụng tenant và authorization filter ở server-side.
- Xác định cách xử lý null, empty và duplicate value.

### 16.3. Sort

- Dùng allowlist tên field.
- Chỉ cho phép hướng ASC hoặc DESC theo enum.
- Không nối tên cột từ client trực tiếp vào SQL.
- Xác định sort ổn định để pagination không bỏ sót hoặc lặp bản ghi.
- Hạn chế sort trên field tốn tài nguyên nếu không cần.

### 16.4. Search

- Giới hạn độ dài và số token tìm kiếm.
- Giới hạn wildcard, regex và toán tử.
- Áp dụng timeout và quota.
- Kiểm tra quyền trên kết quả, snippet và suggestion.
- Không để autocomplete làm lộ dữ liệu từ tenant khác.

## 17. Lỗi validation và phản hồi

Phản hồi khi input không hợp lệ cần nhất quán và không tiết lộ chi tiết nội bộ. Có thể trả lỗi 400 cho cú pháp hoặc schema sai, 422 cho dữ liệu đúng cú pháp nhưng không hợp lệ về ngữ nghĩa, tùy hợp đồng API.

Nguyên tắc:

- Dùng mã lỗi và cấu trúc response nhất quán.
- Nêu tên trường và quy tắc ở mức đủ giúp client sửa request.
- Không trả stack trace, câu SQL, filesystem path hoặc cấu hình nội bộ.
- Không phản hồi chi tiết làm lộ object hoặc tenant ngoài quyền.
- Không tự động chuyển input không hợp lệ thành hành động khác.
- Ghi log reason code và request ID ở phía server.
- Không log raw payload chứa secret hoặc dữ liệu cá nhân.
- Không trả lại nguyên giá trị nguy hiểm trong HTML mà không encoding.

Validation lỗi nên fail closed: không tiếp tục thực hiện một phần thao tác nếu chưa có chính sách atomic hoặc xử lý partial success rõ ràng.

## 18. Logging và giám sát query input

Log giúp nhận diện xu hướng lạm dụng và hỗ trợ điều tra, nhưng không nên lưu mọi giá trị đầu vào.

Các tín hiệu hữu ích:

- Tham số không được khai báo hoặc xuất hiện nhiều lần.
- Giá trị vượt giới hạn kích thước hoặc cardinality.
- Kiểu dữ liệu không khớp schema.
- Encoding sai hoặc parser error.
- Nhiều request tìm kiếm với độ phức tạp cao.
- Giá trị sort, filter hoặc operator ngoài allowlist.
- URL đích không thuộc allowlist.
- Tham số path hoặc file có dấu hiệu traversal.
- Tỷ lệ validation failure tăng đột biến.
- Một principal truy vấn nhiều object hoặc tenant bất thường.

Trường log có thể gồm:

| Trường | Cách ghi |
|---|---|
| Request ID | Mã tương quan |
| Endpoint / operation | Route hoặc operation |
| Input name | Tên tham số |
| Input source | Query, path, body, header hoặc message |
| Validation rule | Quy tắc bị vi phạm |
| Error code | Mã lỗi chuẩn hóa |
| Principal / tenant | Danh tính đã xác minh, theo chính sách |
| Timestamp | Thời điểm |
| Outcome | Reject, allow hoặc rate-limited |

Che hoặc loại bỏ giá trị nhạy cảm. Không ghi token, password, reset code hoặc dữ liệu cá nhân không cần thiết. Nếu cần điều tra, dùng sample đã làm sạch hoặc fingerprint được thiết kế riêng.

## 19. Quy trình rà soát và kiểm thử đầu vào

### Bước 1: Xác định phạm vi

Ghi rõ hostname, API, version, môi trường, principal thử nghiệm, nguồn request và giới hạn. Chỉ kiểm tra endpoint và dữ liệu thuộc phạm vi được phê duyệt.

### Bước 2: Lập inventory

Liệt kê query, path, body, header và message input. Gắn mỗi tham số với schema, consumer, owner và tác động bảo mật.

### Bước 3: Lần theo luồng sử dụng

Tìm nơi dữ liệu đi vào database query, search engine, command, file path, URL fetcher, redirect, template hoặc policy. Xác định nơi có thể diễn giải lại dữ liệu.

### Bước 4: Đối chiếu parser và validation

So sánh quy tắc tại CDN/WAF, gateway, framework và service. Kiểm tra decode, duplicate parameter, Unicode, content type, nested JSON và giới hạn kích thước.

### Bước 5: Kiểm thử positive và negative

Dùng dữ liệu giả lập để kiểm tra:

- Giá trị hợp lệ được xử lý đúng.
- Kiểu sai, range sai hoặc field lạ bị từ chối.
- Tham số lặp được xử lý theo hợp đồng.
- Sort/filter chỉ chấp nhận field và operator cho phép.
- Input không thể thay đổi cấu trúc query.
- URL và redirect bị giới hạn theo allowlist.
- File selection không thoát khỏi vùng cho phép.
- Tenant và authorization được áp dụng sau validation.
- Query complexity và rate limit hoạt động.

### Bước 6: Ghi nhận kết quả

Mỗi phát hiện cần có endpoint, tham số, nguồn, thành phần sử dụng, điều kiện tái hiện an toàn, tác động, owner và khuyến nghị. Che dữ liệu nhạy cảm và giữ request ID để đối chiếu log.

### Giới hạn an toàn

- Không dùng dữ liệu khách hàng thật để thử injection.
- Không chạy payload gây thay đổi dữ liệu hoặc thực thi lệnh trên production.
- Không thử SSRF tới metadata service hoặc mạng nội bộ thật.
- Không tải hoặc đọc file ngoài phạm vi.
- Không gửi request gây tải lớn hoặc truy vấn không giới hạn.
- Dùng staging, test tenant và dữ liệu giả lập cho kiểm thử chuyên sâu.
- Dừng khi thấy dữ liệu không thuộc phạm vi hoặc hành vi ngoài dự kiến.

## 20. Ví dụ: API tìm kiếm đơn hàng

Một API cung cấp chức năng tìm đơn hàng theo trạng thái, ngày và sắp xếp:

~~~http
GET /api/orders?status=paid&from=2026-01-01&to=2026-01-31&sort=created&page=1&limit=25
~~~

Thiết kế an toàn:

1. Parser chỉ chấp nhận các tham số đã khai báo.
2. `status` được kiểm tra theo enum.
3. `from` và `to` được parse theo định dạng ngày và kiểm tra quan hệ.
4. `sort` được ánh xạ qua allowlist tới cột được hỗ trợ.
5. `page` là số nguyên dương; `limit` nằm trong range cho phép.
6. Tham số lặp bị từ chối vì hợp đồng chỉ cho phép một giá trị.
7. Server xác định tenant từ principal đã xác thực.
8. Truy vấn dùng parameter binding cho giá trị và tenant filter do server tạo.
9. Response chỉ chứa field mà principal được phép đọc.
10. Log ghi request ID, filter name, kết quả validation và thời gian xử lý, không ghi dữ liệu nhạy cảm.

Sơ đồ:

~~~mermaid
flowchart TD
    R[Request query parameters] --> P[Parse once]
    P --> S[Validate schema, type and range]
    S -->|Invalid| E[Reject with safe error]
    S -->|Valid| I[Resolve authenticated identity]
    I --> Z[Authorize tenant and resource scope]
    Z -->|Denied| D[Safe denial]
    Z -->|Allowed| Q[Build parameterized query]
    Q --> DB[(Orders database)]
    DB --> F[Filter allowed response fields]
    F --> O[Return response]
    S --> L[Sanitized validation event]
    Z --> L
~~~

Nếu client gửi một `sort` không được hỗ trợ hoặc nhiều giá trị `tenantId`, API từ chối request thay vì chọn ngầm một giá trị. Tenant được xác định từ danh tính đã xác thực và policy server-side, không lấy từ tham số do client tự đặt.

## 21. Checklist rà soát query input

- [ ] Đã kiểm kê query, path, body, header, cookie và message input.
- [ ] Mỗi tham số có kiểu, cardinality, required/default và giới hạn.
- [ ] Parser và quy tắc decode được xác định rõ.
- [ ] Không decode hoặc normalize lặp lại ngoài thiết kế.
- [ ] Tham số nhạy cảm có quy tắc xử lý duplicate rõ ràng.
- [ ] Validation server-side dùng schema và allowlist.
- [ ] Validation tách biệt với authorization và business rules.
- [ ] SQL dùng parameterized query.
- [ ] Dynamic identifier được ánh xạ qua allowlist.
- [ ] NoSQL/search query được xây dựng từ schema và operator cho phép.
- [ ] Không ghép input trực tiếp vào shell command.
- [ ] LDAP, template và regex có escaping hoặc API phù hợp ngữ cảnh.
- [ ] URL fetch và redirect được giới hạn theo allowlist.
- [ ] File selection không cho truy cập path tùy ý.
- [ ] JSON input chống mass assignment và object merge không an toàn.
- [ ] GraphQL có authorization và giới hạn complexity.
- [ ] Pagination, filter, sort và search có quota và timeout.
- [ ] Error response không tiết lộ stack trace hoặc dữ liệu nội bộ.
- [ ] Log được che dữ liệu nhạy cảm và có request ID.
- [ ] Có positive/negative tests trong phạm vi được phê duyệt.
- [ ] Thay đổi schema hoặc endpoint kích hoạt rà soát lại.

## 22. Sai lầm thường gặp

**Chỉ validate ở frontend.** Client có thể gửi request trực tiếp. Mọi quy tắc bảo mật phải được thực thi ở server-side.

**Dùng denylist ký tự.** Các biến thể encoding và cú pháp khác nhau có thể vượt qua. Xác định schema và allowlist theo ngữ cảnh.

**Nối chuỗi input vào SQL.** Dữ liệu có thể thay đổi cấu trúc truy vấn. Dùng parameter binding và allowlist cho identifier động.

**Tin tham số lặp luôn có một cách xử lý.** Gateway và framework có thể chọn giá trị khác nhau. Định nghĩa cardinality và từ chối trường hợp mơ hồ.

**Decode nhiều lần.** Một lớp có thể kiểm tra biểu diễn khác với lớp sử dụng. Chọn parser chuẩn và chỉ decode theo quy tắc giao thức.

**Dùng regex để xác thực URL hoặc path.** Cú pháp phức tạp và canonicalization dễ bị bỏ sót. Dùng parser chuẩn, allowlist và kiểm soát ở lớp mạng hoặc filesystem.

**Cho client gửi filter JSON tùy ý.** Operator và field ngoài dự kiến có thể thay đổi truy vấn. Chuyển input thành query object do server xây dựng.

**Chỉ kiểm tra định dạng ID.** UUID hợp lệ không chứng minh người gọi có quyền trên object. Kiểm tra authorization và tenant boundary.

**Không giới hạn query complexity.** Search hoặc filter hợp lệ vẫn có thể gây tải lớn. Đặt timeout, quota, depth và page size.

**Ghi toàn bộ request vào log.** Query có thể chứa token hoặc dữ liệu cá nhân. Dùng allowlist và redaction.

**Coi validation thành công là an toàn ở mọi ngữ cảnh.** Một chuỗi hợp lệ cho HTML có thể không an toàn cho SQL, shell hoặc URL. Dùng API và encoding phù hợp với nơi sử dụng.

## 23. Đầu ra cần có

Một hoạt động rà soát query input nên tạo ra:

1. **Input inventory:** endpoint, tham số, nguồn, kiểu, cardinality, giới hạn và owner.
2. **Schema và validation rules:** required, enum, range, length, normalization và lỗi.
3. **Data-flow map:** nơi parse, validate, authorize và sử dụng input.
4. **Parser consistency record:** quy tắc decode, duplicate parameter, Unicode và canonicalization giữa các lớp.
5. **Injection review:** database, search, command, LDAP, template, URL và file path.
6. **Authorization mapping:** tham số chọn object hoặc tenant được kiểm tra theo principal ra sao.
7. **Resource limit policy:** kích thước, số phần tử, pagination, complexity, timeout và quota.
8. **Test evidence:** positive/negative cases, môi trường, principal giả lập và kết quả.
9. **Monitoring plan:** validation failure, parser error, input anomaly và query abuse.
10. **Exception register:** endpoint cũ, parser khác biệt, input chưa có schema và kế hoạch khắc phục.

Các đầu ra cần nối được tham số với endpoint, parser, consumer và quyết định mà nó ảnh hưởng. Khi một API thêm filter, sort key, callback URL hoặc file selector, nhóm có thể xác định dữ liệu được parse thế nào, giới hạn ra sao, có thể tác động tới tài nguyên nào và policy nào cần được kiểm tra.

Query input là điểm bắt đầu của nhiều đường tấn công vì nó nối dữ liệu không tin cậy với logic và tài nguyên nội bộ. Khi hệ thống parse nhất quán, xác thực theo schema, kiểm tra quyền riêng biệt, sử dụng API an toàn theo từng ngữ cảnh và giới hạn tài nguyên, tổ chức có thể giảm injection, parser confusion, truy cập ngoài phạm vi và lạm dụng truy vấn.

