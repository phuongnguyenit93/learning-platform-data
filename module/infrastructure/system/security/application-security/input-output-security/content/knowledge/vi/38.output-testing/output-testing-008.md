# Test output từ dữ liệu database và service bên ngoài

Dữ liệu lấy từ database hoặc dịch vụ bên ngoài thường được xem là “đã có sẵn” hoặc “đã được hệ thống khác xử lý”. Giả định đó không đủ để coi dữ liệu là đáng tin cậy. Database có thể chứa nội dung do người dùng nhập từ nhiều năm trước, dữ liệu được import, record bị sửa bởi một luồng khác hoặc giá trị được lưu trước khi validation hiện tại được triển khai. Dịch vụ bên ngoài có thể trả payload sai schema, dữ liệu bị kiểm soát bởi người dùng khác, redirect bất ngờ hoặc nội dung độc hại.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Kiểm thử output** và tập trung vào kiểm thử dữ liệu có nguồn từ database và service bên ngoài khi đi đến output sink. Mục tiêu là xác minh dữ liệu vẫn được kiểm soát đúng ở nơi sử dụng: HTML/DOM, URL, JSON, log, file, message hoặc API downstream. Kiểm thử cần đi qua toàn bộ đường dữ liệu từ nguồn đến sink, xác minh authorization và field exposure, encoding theo context, contract của dịch vụ, giới hạn tài nguyên và cách xử lý lỗi.

## 1. Vì sao dữ liệu database không mặc nhiên đáng tin?

Database là nơi lưu trữ, không phải ranh giới xác nhận an toàn cho mọi cách sử dụng sau này. Một giá trị có thể được lưu hợp lệ theo nghiệp vụ nhưng trở nên nguy hiểm khi được diễn giải trong một context khác.

Ví dụ:

- Tên hiển thị chứa ký tự có ý nghĩa trong HTML có thể an toàn khi render bằng text node nhưng nguy hiểm nếu đưa vào innerHTML.
- Nội dung rich text được lưu từ editor có thể đã qua sanitizer cũ; policy sanitizer có thể thay đổi hoặc thư viện có thể có bypass mới.
- Một URL được lưu trong bảng cấu hình có thể trỏ tới scheme hoặc host không còn được phép.
- Tên file lưu trong database có thể chứa path separator hoặc ký tự điều khiển nếu record được import từ hệ thống cũ.
- Nội dung comment có thể chứa CR/LF và làm giả log nếu nối trực tiếp vào log line.
- Một field role được lưu trong database có thể bị dùng để quyết định quyền mà không kiểm tra authorization hiện tại.
- Record có thể được tạo bởi một service account có quyền rộng, sau đó được hiển thị cho actor không có quyền xem toàn bộ field.

Các nguồn dữ liệu cần xem là không tin cậy hoặc phải xác minh lại:

| Nguồn | Vì sao cần kiểm tra |
|---|---|
| Record do người dùng tạo | Nội dung có thể chứa ký tự hoặc cấu trúc không an toàn cho output sink. |
| Record import từ CSV/legacy system | Có thể không theo validation và schema hiện tại. |
| Database replica/cache/search index | Có thể trễ, thiếu field, khác schema hoặc chứa dữ liệu cũ. |
| Record được cập nhật bởi batch/job | Có thể đi qua đường xử lý khác API hiện tại. |
| Rich HTML đã lưu | Sanitizer version hoặc allowlist có thể đã lỗi thời. |
| Metadata do admin nhập | Quyền admin không đồng nghĩa nội dung an toàn với mọi parser context. |
| Dữ liệu do service khác ghi | Service khác có thể có bug, bị compromise hoặc hiểu contract khác. |

Không dùng “đã lưu trong database” làm bằng chứng rằng dữ liệu đã được encode cho HTML, URL, JavaScript hay SQL. Output encoding phải phù hợp với sink hiện tại và được thực hiện tại điểm xuất dữ liệu.

## 2. Vì sao response từ service bên ngoài không mặc nhiên đáng tin?

Một service có thể thuộc cùng tổ chức nhưng vẫn là trust boundary riêng. Nó có thể có release cadence khác, dependency khác, quyền khác và cách validation khác. Một service ngoài tổ chức còn có thể thay đổi payload, domain, certificate/configuration hoặc behavior mà consumer không kiểm soát.

Các tình huống cần kiểm thử:

- Response đúng HTTP status nhưng body sai schema hoặc thiếu field.
- Response có Content-Type không đúng với body.
- Field string quá dài, collection quá lớn hoặc cấu trúc lồng quá sâu.
- Service trả URL do người dùng của họ kiểm soát.
- Response chứa HTML, Markdown, SVG hoặc nội dung cần render.
- Error body chứa stack trace, internal path, token hoặc dữ liệu cá nhân.
- Redirect đưa client tới host ngoài allowlist.
- Response bị timeout, partial read, compression expansion hoặc malformed encoding.
- API version thay đổi enum, nullability, default hoặc semantics.
- Service trả dữ liệu của tenant/actor khác do lỗi authorization phía provider.

TLS xác minh kênh truyền và danh tính endpoint theo cấu hình; nó không chứng minh nội dung response đúng contract hoặc an toàn để đưa vào HTML, shell, URL hay log. Consumer vẫn phải kiểm tra schema, semantics, quyền và output context.

## 3. Mô hình kiểm thử source-to-sink

Một test output tốt theo dõi dữ liệu qua các bước:

~~~text
Database record / external response
              |
              v
        Parse / deserialize
              |
              v
      Validate contract + limits
              |
              v
      Authorize actor / resource
              |
              v
     Map to response/view model
              |
              v
       Encode for final context
              |
              v
       HTML / JSON / URL / log
              |
              v
       Assert actual output
~~~

Test cần xác định:

1. Dữ liệu đến từ đâu và ai có thể thay đổi nó?
2. Schema/version nào được dùng để đọc dữ liệu?
3. Validation và authorization nào được thực hiện sau khi load?
4. Dữ liệu có được map sang DTO/view model allowlist không?
5. Sink cuối cùng là parser/context nào?
6. Encoding, sanitization hoặc parameterization nào được áp dụng?
7. Test quan sát output thực tế hay chỉ kiểm tra object nội bộ?

Không giả định dữ liệu đã được xử lý an toàn ở một service khác. Nếu producer có sanitizer, consumer vẫn cần hiểu output context của mình; một chuỗi được sanitize để hiển thị HTML không thể tự động dùng làm JavaScript, URL hoặc SQL.

## 4. Phân biệt kiểm thử validation với kiểm thử output encoding

Hai nhóm test có mục tiêu khác nhau:

| Nhóm | Câu hỏi | Ví dụ assertion |
|---|---|---|
| Input/data validation | Dữ liệu có đúng schema, type, range và business rule không? | Record có status thuộc enum được phép; response có field bắt buộc. |
| Authorization | Actor có quyền đọc resource và từng field không? | User tenant A không nhận record hoặc field của tenant B. |
| Canonicalization | Các biểu diễn tương đương có được xử lý nhất quán không? | Unicode/path/URL được chuẩn hóa theo contract trước policy check. |
| Sanitization | Rich content có chỉ chứa cấu trúc được cho phép không? | DOM sau sanitize không có tag/attribute/URL ngoài allowlist. |
| Output encoding | Giá trị có được diễn giải như dữ liệu trong sink cuối không? | HTML text không tạo element; JSON parse được; log không bị giả mạo. |
| Resource controls | Payload có nằm trong ngân sách không? | Response quá lớn/deep bị từ chối trước khi xử lý sâu. |

Một record có thể pass validation nhưng vẫn cần output encoding. Một service response có thể pass schema nhưng vẫn chứa URL không được phép. Một nội dung đã sanitize có thể cần encode lại nếu được đặt vào attribute hoặc context khác. Test không được gộp các cơ chế này thành một assertion “input hợp lệ”.

## 5. Chuẩn bị fixture dữ liệu có nguồn gốc rõ

Fixture nên đại diện cho các nguồn và trạng thái thực tế:

- Record mới được tạo bởi API hiện tại.
- Record cũ được tạo trước khi policy mới có hiệu lực.
- Record import từ hệ thống khác.
- Record được cập nhật bởi background job.
- Response thành công, response rỗng và response partial từ service ngoài.
- Response theo schema version cũ và mới.
- Dữ liệu có Unicode, quote, dấu phân cách và control character.
- Rich content hợp lệ và rich content chứa phần tử ngoài allowlist.
- Record bị xóa, bị archive hoặc không còn thuộc tenant hiện tại.

Không dùng dữ liệu production thật làm fixture nếu có thể chứa bí mật hoặc thông tin cá nhân. Dùng dữ liệu tổng hợp, marker giả và ID không có ý nghĩa ngoài test. Fixture cần ghi rõ nguồn mô phỏng và schema version để người khác hiểu test đang bảo vệ đường nào.

### 5.1. Bộ marker kiểm thử

Có thể dùng marker không thực thi để xác minh encoding và redaction:

~~~text
<tag-marker>plain text</tag-marker>
quote-marker: " ' & >
url-marker: https://example.invalid/path?q=a&next=b
line-marker: first-line / second-line
unicode-marker: Tiếng Việt – café – 😀
long-marker: [chuỗi lặp có độ dài được kiểm soát]
~~~

Marker chỉ dùng để quan sát cách output được serialize/encode; không cần thực thi script hoặc gọi tới host thật. Với URL, dùng domain dành cho test như example.invalid và không phát request mạng. Với CR/LF, tạo fixture trong test code và xác minh log record vẫn giữ đúng cấu trúc.

## 6. Kiểm thử dữ liệu database khi render HTML

Khi lấy dữ liệu từ database để render HTML, xác minh:

- Text field được render bằng text node hoặc template auto-escaping.
- Attribute value được encode theo HTML attribute context và attribute name do code kiểm soát.
- URL field được parse/validate scheme và origin trước khi đặt vào href/src.
- Rich HTML được sanitizer bằng policy hiện tại nếu sản phẩm thật sự cho phép markup.
- Raw/unescaped template mode không nhận dữ liệu database chưa được phân loại.
- Không có field nội bộ hoặc dữ liệu của tenant khác trong DOM.
- Cache/template fragment không tái sử dụng output đã encode cho context khác.

Ví dụ, một test có thể lưu marker vào database, gọi endpoint trang hồ sơ và kiểm tra response HTML:

~~~java
@Test
void profileNameIsRenderedAsText() throws Exception {
    repository.save(new Profile("profile-1", "<tag-marker>"));

    mockMvc.perform(get("/profiles/profile-1"))
        .andExpect(status().isOk())
        .andExpect(content().string(
            org.hamcrest.Matchers.containsString("&lt;tag-marker&gt;")
        ));
}
~~~

Đây là minh họa cho một template/serializer HTML cụ thể. Assertion tốt hơn nên parse HTML response rồi xác minh marker là text node và không tạo element tag-marker. Nếu template engine dùng encoding representation khác hợp lệ, test DOM semantics thay vì khóa vào một chuỗi entity cụ thể.

### 6.1. Test rich HTML đã lưu

Nếu database chứa rich HTML:

1. Tạo fixture theo policy cũ và policy hiện tại.
2. Đưa dữ liệu qua sanitizer version đang triển khai.
3. Parse output thành DOM trong test.
4. Kiểm tra tag, attribute, URL scheme và namespace theo allowlist.
5. Xác minh không có event handler, srcdoc hoặc resource URL ngoài policy.
6. Kiểm tra output không bị ghép thêm raw fragment sau sanitize.

Không chỉ so sánh output string với snapshot. Browser parsing và DOM mutation có thể làm kết quả khác với suy nghĩ khi nhìn chuỗi. Với rich content, test cần quan sát DOM cuối trong parser context thật.

## 7. Kiểm thử dữ liệu database khi trả JSON

Dữ liệu database được serialize thành JSON cần kiểm tra:

- Response DTO chỉ chứa field được phép công khai.
- Authorization được áp dụng ở resource và field level.
- Field missing/null/default giữ semantics contract.
- String có quote, backslash, newline và Unicode được serializer xử lý đúng.
- Number, decimal, timestamp và enum giữ đúng kiểu/format.
- Array/object không vượt giới hạn đã công bố.
- Lazy relationship hoặc entity graph không làm lộ thêm dữ liệu ngoài dự kiến.
- Error path không trả entity, SQL hoặc exception object.

Không serialize trực tiếp ORM entity nếu entity chứa password hash, internal flags, tenant metadata hoặc relationship không dành cho caller. Dùng response DTO allowlist và mapping tường minh.

Ví dụ test response field:

~~~java
mockMvc.perform(get("/api/v1/profiles/profile-1")
        .accept("application/json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.displayName").value("<tag-marker>"))
    .andExpect(jsonPath("$.passwordHash").doesNotExist())
    .andExpect(jsonPath("$.internalNotes").doesNotExist());
~~~

JSON serializer được phép giữ nguyên ký tự nhỏ hơn trong JSON string nếu JSON representation hợp lệ. Không yêu cầu HTML escaping trong JSON response chỉ vì dữ liệu có thể chứa ký tự đó; nếu client đưa giá trị vào HTML, client phải dùng DOM/text sink an toàn. Test JSON parse và schema, không nhầm JSON encoding với HTML encoding.

## 8. Kiểm thử dữ liệu database khi tạo URL hoặc redirect

URL lưu trong database có thể được nhập bởi admin, import hoặc user. Trước khi dùng làm link hoặc redirect:

- Parse URL bằng thư viện chuẩn.
- Allowlist scheme theo use case.
- So sánh hostname/origin chính xác, bao gồm port khi cần.
- Xử lý userinfo, IDN, trailing dot, relative URL và scheme-relative URL.
- Xác định redirect policy; không tin redirect target chỉ vì nó nằm trong database.
- Encode từng query/path component bằng URI builder.
- Khi render trong HTML, encode thêm theo attribute context.

Test các giá trị:

| Dữ liệu lưu | Hành vi mong đợi |
|---|---|
| Relative path nội bộ hợp lệ | Được chấp nhận nếu contract cho phép. |
| HTTPS origin trong allowlist | Được chấp nhận theo policy. |
| Scheme lạ | Bị từ chối. |
| Host gần giống trusted host | Bị từ chối. |
| URL chứa userinfo hoặc port ngoài policy | Bị từ chối. |
| Scheme-relative URL | Xử lý theo policy, không tự tin cậy. |
| Query chứa dấu phân cách | Component được encode; không tạo parameter ngoài ý muốn. |
| Redirect chain sang host khác | Kiểm tra lại từng hop hoặc từ chối. |

Nếu server dùng URL trong database để fetch dữ liệu, đây còn là server-side request và cần SSRF controls: DNS/IP validation, chặn dải địa chỉ không được phép, kiểm tra redirect, giới hạn response bytes/time và egress network. Test URL output trên browser không đủ để chứng minh backend fetch an toàn.

## 9. Kiểm thử dữ liệu database đi vào log

Giá trị trong database có thể chứa CR/LF, token, PII hoặc nội dung dài. Khi ghi log:

- Chỉ chọn field phục vụ chẩn đoán.
- Redact secret và dữ liệu cá nhân trước sink đầu tiên.
- Dùng structured logging thay vì nối chuỗi.
- Giới hạn độ dài field và tổng event bytes.
- Không dùng raw user value làm metric label.
- Không log toàn bộ ORM entity hoặc exception có chứa query/parameter.
- Kiểm tra log sau formatter và collector, không chỉ kiểm tra object trước logger.

Test dùng marker giả để xác minh:

1. Secret marker không xuất hiện trong log output.
2. CR/LF không tạo log record giả.
3. Field quá dài bị truncate hoặc drop theo policy có thể quan sát.
4. Correlation ID và error code vẫn đủ để điều tra.
5. Không có dữ liệu tenant khác hoặc field nội bộ.

Không ghi raw database row vào log để debug một lỗi output. Nếu cần evidence sâu hơn, dùng cơ chế capture có scope, thời hạn, quyền truy cập và audit riêng.

## 10. Kiểm thử response từ external service

Consumer cần kiểm thử cả response thành công và response bất thường từ dependency. Mock service nên có thể trả:

- Status code thành công với schema đúng.
- Status code thành công nhưng body sai schema.
- Status code lỗi với error body lớn hoặc chứa thông tin nội bộ.
- Content-Type không khớp body.
- Body rỗng hoặc partial.
- Timeout và connection reset.
- Redirect tới host không được phép.
- Response có compressed size nhỏ nhưng decoded size lớn.
- Field string/array/depth vượt giới hạn.
- Schema version cũ, enum mới hoặc nullability thay đổi.

Không chỉ mock service trả về object Java đã được tạo sẵn. Cần có integration test đi qua HTTP client, serializer/deserializer và response validation để phát hiện lỗi media type, charset, parsing và redirect.

### 10.1. Test contract trước khi map dữ liệu

Luồng consumer nên:

1. Chọn endpoint từ cấu hình tin cậy.
2. Gửi request với authentication và timeout phù hợp.
3. Kiểm tra status, Content-Type và Content-Encoding.
4. Giới hạn response bytes trước hoặc trong quá trình đọc.
5. Parse theo media type được hỗ trợ.
6. Validate schema/version, required field, type, range và unknown-field policy.
7. Map sang internal DTO rõ ràng.
8. Kiểm tra business invariant và authorization trong hệ thống của mình.
9. Chỉ đưa dữ liệu đã map tới output sink với encoding phù hợp.

Không deserialize một response tùy ý thành domain entity hoặc object graph có behavior. Parse vào DTO/schema cụ thể; không cho response bên ngoài điều khiển class/type được instantiate.

### 10.2. Ví dụ test external service bằng mock HTTP server

Ví dụ khái niệm với một mock server:

~~~java
@Test
void rejectsPartnerResponseWithUnexpectedContentType() {
    partnerMock.stubFor(get("/v1/customer/123")
        .willReturn(ok("{\"name\":\"Example\"}")
            .withHeader("Content-Type", "text/html")));

    assertThrows(PartnerContractException.class,
        () -> partnerClient.loadCustomer("123"));
}
~~~

Tên API của mock server tùy thư viện được dự án sử dụng. Điều quan trọng là response đi qua HTTP client thật và consumer từ chối media type không phù hợp theo contract, thay vì cố đoán parser từ body.

## 11. Kiểm thử dữ liệu external service khi render HTML

Một service ngoài có thể trả description, display name, notification, article content hoặc status message. Dù response đã qua TLS và authentication, nội dung vẫn cần xử lý theo HTML context:

- Text field được render bằng textContent hoặc template auto-escaping.
- HTML field chỉ được render nếu contract xác định đó là rich content và sanitizer được áp dụng ở boundary phù hợp.
- URL field được validate scheme/origin và encode khi đặt vào attribute.
- Không dùng response string làm script source, event handler hoặc CSS.
- Không cho remote service quyết định template name, tag name hoặc attribute name.
- Không dùng innerHTML với response text.

Test external response chứa marker như tag-marker và xác minh DOM cuối chỉ có text. Với rich content, dùng fixture có tag/attribute hợp lệ lẫn ngoài allowlist; kiểm tra output DOM theo policy. Kiểm thử cả trường hợp service trả HTML nhưng contract chỉ cho phép plain text.

Không tin Content-Type text/html như bằng chứng nội dung an toàn. Media type mô tả representation, không xác minh HTML đã được sanitize. Nếu consumer không cần rich HTML, từ chối hoặc xử lý như text.

## 12. Kiểm thử external data khi tạo link, fetch hoặc resource URL

Service ngoài có thể trả avatarUrl, documentUrl, callbackUrl, imageUrl hoặc redirect target. Các field này có thể do user của provider kiểm soát.

Với link trong browser:

- Parse URL và allowlist scheme.
- Quy định origin nào được phép hoặc chỉ cho relative URL.
- Encode URL component khi tạo query/path.
- Encode HTML attribute nếu render thành href/src.
- Dùng rel phù hợp khi mở tab mới và không cho URL điều khiển script source.

Với backend fetch:

- Chỉ fetch host/origin đã cấu hình.
- Kiểm tra DNS resolution và địa chỉ IP theo SSRF policy.
- Kiểm tra lại redirect destination hoặc tắt redirect tự động.
- Giới hạn response size, timeout, decompression và content type.
- Chặn truy cập loopback, link-local, private network hoặc metadata endpoint nếu không thuộc allowlist.
- Không dùng credential của ứng dụng cho URL do service ngoài trả về.

Test một URL hợp lệ, URL có scheme không được phép, host gần giống, IP literal, redirect chain và response quá lớn. Dùng mock DNS/HTTP hoặc network sandbox; không gọi endpoint nội bộ thật trong security test.

## 13. Kiểm thử external response trong JSON và XML

JSON/XML từ service ngoài cần được parse và validate trước khi map:

- Kiểm tra Content-Type và charset.
- Từ chối malformed syntax và trailing data ngoài contract.
- Kiểm tra duplicate JSON key theo policy.
- Giới hạn body bytes, depth, token/node count, array size và string length.
- Kiểm tra numeric precision, timestamp, enum và nullability.
- Với XML, tắt DTD/external entities/XInclude không cần thiết.
- Không tải external schema hoặc entity từ URL trong document.
- Không để response điều khiển class type hoặc deserialization gadget.
- Không chuyển raw error body sang response client.

Nếu service trả XML nhưng consumer chỉ hỗ trợ JSON, không thử parser XML như fallback. Trả lỗi dependency contract rõ ràng và log metadata đã redact.

## 14. Kiểm thử dữ liệu database/service khi đi vào output API

Một API có thể lấy dữ liệu từ nhiều nguồn rồi trả cho client. Kiểm thử cần xác minh:

- Response DTO là allowlist field.
- Object-level và field-level authorization được áp dụng với actor hiện tại.
- Tenant scope không bị mất khi join database hoặc gọi service ngoài.
- Field từ dependency không được tin như quyền hoặc trạng thái xác thực.
- Null/missing/default được map đúng theo API contract.
- Error mapping không phản chiếu internal error body.
- Content-Type và serializer đúng response representation.
- Cache key và cache policy không trộn dữ liệu giữa user/tenant.

Một lỗi phổ biến là service ngoài trả isAdmin, ownerId hoặc tenantId, rồi ứng dụng dùng trực tiếp để quyết định quyền. Những field đó có thể là dữ liệu tham khảo, không phải authority. Quyền phải được xác định từ nguồn xác thực và policy của hệ thống chịu trách nhiệm tài nguyên.

### 14.1. Kiểm thử cache và dữ liệu cũ

Cache hoặc search index có thể giữ bản ghi trước khi policy thay đổi. Test:

- Record được cache trước khi user bị thu hồi quyền.
- Service trả stale response hoặc version cũ.
- Cache key thiếu tenant/user scope.
- Data từ tenant A được phục vụ cho tenant B.
- Sanitized HTML cũ được render sau khi sanitizer policy đổi.
- Cache giữ URL/resource đã bị thu hồi khỏi allowlist.

Authorization nên được kiểm tra tại thời điểm truy cập hoặc theo mô hình cache có invalidation/authorization semantics rõ. Không coi cache hit là bằng chứng user vẫn có quyền.

## 15. Kiểm thử file export và download từ dữ liệu nguồn ngoài

Dữ liệu database hoặc service ngoài có thể được xuất thành CSV, PDF, XML, archive hoặc file download. Kiểm thử:

- CSV cell bắt đầu bằng ký tự có thể bị spreadsheet diễn giải như formula.
- Filename được tạo từ metadata đã giới hạn, không dùng raw path.
- Content-Type và Content-Disposition đúng.
- File có kích thước, số trang, số record và thời gian tạo trong ngân sách.
- PDF/HTML template encode field đúng context.
- Archive không chứa path traversal, symlink escape hoặc entry count quá lớn.
- Nội dung từ service ngoài không được nhúng raw vào HTML/SVG/PDF template.
- File chỉ được tải bởi actor có quyền và không bị cache/public CDN ngoài policy.

Nếu xuất CSV cho spreadsheet, cần policy chống formula injection theo consumer mục tiêu; quoting CSV thuần túy không phải lúc nào cũng ngăn spreadsheet diễn giải cell như công thức. Test file bằng parser/consumer phù hợp, không chỉ kiểm tra chuỗi CSV.

## 16. Kiểm thử output từ message và background job

Dữ liệu từ queue hoặc job có thể bắt nguồn từ database và service ngoài nhưng được xử lý sau nhiều phút hoặc nhiều ngày. Consumer phải kiểm tra lại:

- Schema version và event type.
- Message size, depth, array count và string limits.
- Tenant/resource authorization ở thời điểm thực thi.
- Idempotency và duplicate delivery.
- Output sink tương ứng với worker: database, file, email, log, shell hoặc API.
- Retry/DLQ không làm lộ raw payload.
- Event cũ không ghi đè trạng thái mới hơn nếu ordering/version policy không cho phép.

Không tin message chỉ vì nó đến từ topic nội bộ. Topic có thể có producer khác, replay từ DLQ hoặc dữ liệu cũ. Kiểm thử producer identity, schema, authorization context và side effect của consumer.

## 17. Kiểm thử error path và observability

Khi database hoặc service ngoài lỗi, output vẫn có thể rò rỉ dữ liệu:

- Error response không chứa SQL, stack trace, absolute path, token hoặc raw dependency body.
- Log ghi error code, dependency name, request ID, duration và retry category đã chọn.
- Secret trong exception message được redact trước logger.
- Không log toàn bộ response body hoặc request headers.
- Correlation ID được xác minh; không dùng user-controlled value làm identity.
- Metric label dùng enum/cardinality hữu hạn, không dùng raw URL, email hoặc ID.
- Timeout/retry không tạo log flood hoặc lặp side effect.

Test bằng error fixture chứa secret marker giả và xác minh marker không xuất hiện trong response/log output. Đồng thời xác minh error event vẫn có đủ metadata để tìm trace tương ứng.

## 18. Ví dụ test end-to-end source-to-sink

Một scenario kiểm thử có thể gồm:

1. Lưu một profile với display name chứa marker HTML.
2. Lưu một URL không được phép vào record cấu hình test.
3. Mock external profile service trả response có marker trong description và URL.
4. Gọi endpoint HTML và endpoint JSON bằng actor có quyền.
5. Parse HTML response và kiểm tra marker là text node; link không trỏ tới host ngoài policy.
6. Parse JSON response và kiểm tra schema, field allowlist và Unicode.
7. Gọi endpoint bằng actor khác tenant và xác minh không có dữ liệu bị lộ.
8. Kích hoạt lỗi dependency chứa secret marker và kiểm tra response/log redaction.
9. Gửi response vượt size/depth limit và xác minh bị từ chối trước side effect.
10. Kiểm tra metric/log không dùng raw user value làm label.

Test end-to-end cần dùng database test và mock service có thể điều khiển. Không phụ thuộc một service production hoặc record thật. Giữ fixture deterministic và lưu request/response giả để regression có thể chạy lặp lại.

## 19. Test matrix tổng hợp

| Nguồn | Output sink | Dữ liệu/điều kiện | Kết quả mong đợi |
|---|---|---|---|
| Database profile | HTML text | Marker chứa ký tự markup | DOM chỉ có text node. |
| Database rich content | HTML fragment | Tag/attribute/URL ngoài allowlist | Sanitizer loại bỏ phần không được phép; DOM cuối đúng policy. |
| Database URL field | href/redirect | Scheme lạ, host gần giống, redirect | Bị từ chối; URL hợp lệ được encode theo attribute context. |
| Database entity | JSON API | Entity có internal field | DTO chỉ xuất field được phép. |
| Database comment | Log | CR/LF, PII marker và string dài | Structured event, redaction và size limit hoạt động. |
| External JSON service | HTML | Description chứa markup marker | Render như text hoặc sanitizer theo contract. |
| External service | Backend fetch | URL/IP/redirect ngoài allowlist | Không truy cập host/IP bị cấm. |
| External service | JSON response | Unknown field, duplicate key, number lớn | Parse/contract policy được áp dụng; không mất precision âm thầm. |
| External XML service | XML parser | DTD/external entity/deep nesting | Không external access; resource limits được giữ. |
| External error body | Client error response | Stack trace/token/PII marker | Chỉ trả error code/message chung và request ID. |
| DB/cache | API response | User bị thu hồi quyền hoặc tenant khác | Authorization được kiểm tra; không trả stale unauthorized data. |
| Queue/job | File/shell/API sink | Message cũ hoặc duplicate | Validation, idempotency và sink controls được áp dụng. |
| DB/external data | CSV export | Cell có formula prefix | Output theo policy chống formula injection. |
| Any source | Resource limit | Oversized/deep/large collection | Từ chối có kiểm soát trước side effect. |

## 20. Các lỗi kiểm thử thường gặp

| Lỗi | Vì sao không đủ | Cách cải thiện |
|---|---|---|
| Chỉ test dữ liệu ngay sau khi nhập | Bỏ sót record cũ, import, batch và service khác. | Test dữ liệu lấy lại từ database và external dependency. |
| Tin database là trusted | Persistence không xác nhận context sử dụng sau này. | Xem data là untrusted tại sink và encode theo context. |
| Tin service nội bộ | Service có contract/version/owner riêng và có thể lỗi hoặc bị compromise. | Validate response như trust boundary. |
| Chỉ test DTO, không test HTTP body | Không phát hiện serializer/header/template behavior. | Kiểm tra output thực tế qua HTTP/browser/parser. |
| Chỉ kiểm tra chuỗi escaped | Không chứng minh browser DOM hoặc parser cuối an toàn. | Parse output và assert semantics cuối. |
| Dùng chung một fixture cho mọi context | Không phát hiện encoder sai context. | Tạo test riêng cho HTML, URL, JSON, log, file và các sink khác. |
| Mock external service bằng object Java | Bỏ qua HTTP, Content-Type, charset và deserialization. | Mock raw HTTP response qua client thật. |
| Chỉ test response 200 | Bỏ sót malformed/error/timeout/redirect/oversized body. | Test cả success, failure và boundary cases. |
| Chỉ kiểm tra authorization ở database query | Service/cache/response mapping có thể làm lộ field khác. | Test end-to-end theo actor, tenant và field. |
| Test chỉ chạy với dữ liệu mới | Bỏ sót record legacy và sanitizer policy cũ. | Tạo fixture dữ liệu cũ/import/cache. |
| Log toàn bộ fixture để debug | Test có thể vô tình tạo thói quen log raw payload. | Dùng marker giả và kiểm tra redaction. |

## 21. Checklist thiết kế và review

1. Test có bao phủ dữ liệu mới, legacy, imported, cached, batch và dữ liệu từ service khác không?
2. Mỗi source có provenance/schema version và trust boundary rõ không?
3. Dữ liệu được validate theo contract và resource limits sau khi load/deserialize không?
4. Authorization có được kiểm tra ở resource và field level theo actor hiện tại không?
5. DTO/view model có allowlist field và ngăn serialize trực tiếp entity không?
6. HTML text, attribute, rich HTML, URL, JSON, XML, log và file có test theo context riêng không?
7. URL từ database/service có scheme/origin/redirect policy và SSRF controls khi backend fetch không?
8. External response có Content-Type, charset, schema, size, depth và timeout checks không?
9. XML parser có tắt external entity/DTD/XInclude không cần thiết và được test không?
10. Error response/log có loại bỏ stack trace, token, PII và raw dependency body không?
11. Cache, replica và search index có test stale data, tenant isolation và quyền bị thu hồi không?
12. File export có chống formula injection, path traversal và resource exhaustion không?
13. Message/job có schema validation, idempotency và output sink controls không?
14. Test kiểm tra DOM/parser/file/log cuối cùng thay vì chỉ kiểm tra chuỗi hoặc DTO trung gian không?
15. Fixture có dữ liệu tổng hợp, deterministic và không chứa bí mật production không?

Dữ liệu database và service bên ngoài vẫn là dữ liệu không tin cậy khi đi đến output sink. Hãy kiểm tra provenance, contract, authorization và resource limits sau khi đọc hoặc nhận response; sau đó encode, sanitize hoặc serialize theo context cuối cùng. Kiểm thử cần đi qua đường xử lý thực tế và xác minh DOM, JSON/XML, URL, file, log hoặc API response mà consumer nhận. Một record đã lưu, response có TLS hoặc object đã deserialize không tự chứng minh dữ liệu an toàn để hiển thị hay thực thi.
