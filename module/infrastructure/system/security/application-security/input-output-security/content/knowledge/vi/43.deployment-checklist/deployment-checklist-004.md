# Checklist parser, serializer, file, log và header

Một thay đổi bảo mật ở ứng dụng chỉ hoàn tất khi các ranh giới dữ liệu được kiểm tra trong cấu hình triển khai thực tế. Parser có thể nhận payload vượt giới hạn; serializer có thể đưa dữ liệu vào sai context; file upload có thể được lưu hoặc phục vụ như nội dung chủ động; log có thể ghi credential; và proxy có thể thêm, xóa hoặc ghi đè security header. Những lỗi này thường xuất hiện khi ghép nhiều thành phần, dù từng hàm riêng lẻ đã có unit test.

Checklist này giúp đội phát triển, vận hành và security review xác minh các kiểm soát parser, serializer, file, log và HTTP header trước khi phát hành. Mỗi mục cần có bằng chứng kiểm thử hoặc cấu hình, người chịu trách nhiệm và kết quả PASS/FAIL. Không đánh dấu PASS chỉ vì một header hoặc middleware có mặt; cần kiểm tra behavior ở endpoint, proxy, storage, log pipeline và browser thực tế.

Nguyên tắc xuyên suốt là giữ ranh giới rõ: dữ liệu chưa tin cậy không được trở thành cú pháp hoặc quyền điều khiển; dữ liệu chỉ được dùng sau khi parse an toàn, validate theo schema và policy; output phải được serialize theo đúng context; quyền truy cập phải được kiểm tra trước side effect; log chỉ chứa dữ liệu cần thiết.

## Kết quả học tập

Sau bài này, bạn có thể:

- Lập checklist trước triển khai cho parser/deserializer, serializer, file, log và HTTP header.
- Xác minh parser giới hạn kích thước, độ sâu, số phần tử và loại dữ liệu được phép.
- Kiểm tra output encoding theo HTML, attribute, JavaScript, CSS, URL, JSON và HTTP header context.
- Đánh giá upload/download, MIME detection, storage key, quarantine và Content-Disposition.
- Xác nhận log không chứa password, token, secret hoặc payload nhạy cảm.
- Kiểm tra Host, Forwarded, cookie, CORS, CSP, HSTS, cache và header sau proxy.
- Xây dựng release gate có bằng chứng, rollback và post-deploy verification.
- Tổ chức regression test để ngăn cấu hình triển khai làm mất kiểm soát đã có trong code.

## 1. Phạm vi và cách dùng checklist

Checklist áp dụng cho ứng dụng web/API có nhận dữ liệu từ browser, mobile client, partner, queue, file import hoặc service khác; xử lý dữ liệu rồi trả response, file hoặc log. Không phải mọi hệ thống đều dùng tất cả định dạng hoặc header. Với mục không áp dụng, ghi rõ lý do và thành phần thay thế; không bỏ trống mà không giải thích.

### Các ranh giới cần kiểm tra

~~~text
Client / Partner / Queue / File
              |
              v
     Gateway / Reverse Proxy
              |
              v
       Parser / Deserializer
              |
              v
      Schema + Policy Validation
              |
              v
         Business Logic
          /        \
         v          v
  File / Database  Serializer
         |          |
         v          v
    Storage      HTTP Response
         |
         v
 Download Endpoint

Application events ---> Logger ---> Agent/Queue ---> Log Store/Export
~~~

Mỗi đường đi có thể tạo ra một ranh giới khác. Ví dụ, API có thể validate JSON body nhưng một job nền lại deserialize message từ queue bằng parser khác. File có thể được scan khi upload nhưng endpoint download lại phục vụ trực tiếp từ storage với Content-Type do client khai báo. Log application có thể đã redacted nhưng APM agent vẫn tự thu request body.

### Trạng thái kiểm tra

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Có bằng chứng cấu hình hoặc test xác nhận kiểm soát hoạt động |
| FAIL | Kiểm soát thiếu, sai hoặc test cho kết quả ngoài policy |
| N/A | Không áp dụng; có lý do và reviewer chấp thuận |
| BLOCKED | Chưa thể xác minh do thiếu môi trường, quyền hoặc bằng chứng |

Một mục BLOCKED không được tính như PASS. Với kiểm soát quan trọng, release gate cần chỉ định rõ điều kiện chặn phát hành hoặc người có thẩm quyền chấp nhận rủi ro.

## 2. Checklist quản lý thay đổi và cấu hình

Trước khi xem từng nhóm kỹ thuật, xác định đúng phiên bản triển khai và đường đi dữ liệu.

- [ ] Ghi nhận commit/build, version ứng dụng, container/image digest và dependency lockfile.
- [ ] Ghi nhận phiên bản runtime, framework, parser, serializer, web server, proxy, gateway, CDN và logging agent.
- [ ] Xác định endpoint nhận dữ liệu, nguồn queue/file, sink HTML/JS/CSS/URL, download route và log sink.
- [ ] Xác định trust boundary giữa client, proxy, backend, worker, storage và service bên ngoài.
- [ ] Ghi nhận cấu hình production thực tế, không chỉ file mẫu hoặc cấu hình local.
- [ ] So sánh config staging/production và giải thích mọi khác biệt liên quan bảo mật.
- [ ] Xác định owner cho parser, serializer, file pipeline, log pipeline và HTTP edge.
- [ ] Xác định secret/config được cấp qua secret manager hoặc cơ chế quản lý cấu hình phù hợp.
- [ ] Không commit password, token, private key, connection string hoặc log fixture chứa secret thật.
- [ ] Có quy trình review và audit cho thay đổi allowlist, CORS, proxy trust, MIME policy và retention.
- [ ] Có rollback plan cho thay đổi parser, header, file storage hoặc logging pipeline.

### Lập bản đồ dữ liệu

Với mỗi endpoint hoặc job, ghi:

| Trường | Nội dung cần xác định |
|---|---|
| Source | Request body, header, query, path, queue, file, database hoặc partner |
| Format | JSON, XML, YAML, multipart, binary, message schema |
| Parser | Thư viện, version, mode và option bảo mật |
| Validation | Schema, canonicalization, semantic rule |
| Sink | Database, shell/process, HTML, JS, CSS, URL, file, log hoặc response header |
| Authorization | Actor, tenant, resource và action |
| Output control | Parameter binding, context encoding, file disposition hoặc header policy |
| Evidence | Test, config snapshot, trace đã redacted hoặc reviewer sign-off |

Không dùng tên endpoint hoặc tên field để suy ra rằng dữ liệu đã an toàn. Theo dõi payload tới sink cuối cùng.

## 3. Checklist parser và deserializer

Parser phải xử lý input theo grammar được công bố và giới hạn tài nguyên trước khi dữ liệu đi vào business logic.

### Cấu hình và giới hạn

- [ ] Chỉ chấp nhận content type và charset được endpoint hỗ trợ.
- [ ] Giới hạn request body theo byte khi đọc stream, trước khi buffer toàn bộ vào memory.
- [ ] Với compressed body, giới hạn cả compressed size, decompressed size, expansion ratio và thời gian giải nén.
- [ ] Cấu hình maximum nesting depth, tổng node, object member, array length và string length nếu parser hỗ trợ.
- [ ] Có timeout parse và giới hạn concurrency cho endpoint/job tốn tài nguyên.
- [ ] Từ chối byte sequence hoặc encoding không hợp lệ theo policy; không âm thầm thay thế làm thay đổi identifier.
- [ ] Có policy cho duplicate JSON key; ưu tiên từ chối vì parser/proxy có thể chọn giá trị đầu hoặc cuối khác nhau.
- [ ] Kiểm tra numeric precision, integer range, overflow, NaN/Infinity và decimal semantics.
- [ ] Không bật type metadata, dynamic class loading hoặc polymorphic deserialization tùy ý từ input.
- [ ] Không deserialize native object từ nguồn không tin cậy.
- [ ] Parser và dependency đang được hỗ trợ, có bản vá bảo mật và cấu hình được kiểm tra khi nâng version.

### Theo định dạng

| Định dạng | Cần xác minh |
|---|---|
| JSON | Body limit, depth, duplicate key, number precision, unknown field và schema validation |
| XML | DTD/external entity bị tắt khi không cần; giới hạn entity expansion, depth và external resource |
| YAML | Safe loader/data-only mode; không cho tag/constructor tùy ý tạo object |
| Java/.NET/Python/PHP native object | Không dùng native deserialization cho input không tin cậy; thay bằng data format có schema |
| Multipart/file | Giới hạn part count, part size, filename, boundary và tổng body |
| Queue/event | Schema version, producer identity, message size, retry và poison-message handling |

### Validate sau deserialize

- [ ] Parse thành DTO/data structure thuần, không map thẳng vào domain entity.
- [ ] Schema kiểm tra required/optional/null, type, shape, enum, range và length.
- [ ] Unknown field được reject hoặc strip theo policy rõ ràng.
- [ ] Field nhạy cảm như owner, tenant, role, price, balance và workflow state do server quyết định.
- [ ] Canonicalization chỉ áp dụng cho field cần chuẩn hóa; password, token và opaque identifier được giữ nguyên.
- [ ] Semantic invariant giữa nhiều field được kiểm tra trước business logic.
- [ ] Authorization được thực hiện riêng theo actor, tenant, resource và action.
- [ ] Validation failure không tạo database write, message publish, file move hoặc external side effect.
- [ ] Cùng quy tắc áp dụng cho HTTP, queue, import file, cache và mọi trust boundary khác.

Ví dụ pipeline:

~~~text
Body size / encoding limits
          |
          v
     Safe parser
          |
          v
  DTO + schema validation
          |
          v
  Canonicalize selected fields
          |
          v
  Semantic invariants
          |
          v
 Authentication + authorization
          |
          v
    Business service
          |
          v
       Side effect
~~~

### Bằng chứng cần lưu

- Parser configuration đã redacted.
- Test body vượt giới hạn, depth quá lớn, duplicate key và type metadata bất thường.
- Test chứng minh business service không được gọi khi parse/schema validation fail.
- Dependency version và kết quả vulnerability review.
- Log test không chứa raw payload hoặc secret.

## 4. Checklist serializer và output context

Serializer phải giữ dữ liệu ở đúng loại và context. Không có một hàm escape dùng an toàn cho HTML, JavaScript, CSS, URL, JSON và HTTP header cùng lúc.

### HTML và attribute

- [ ] HTML text được render qua auto-escaping hoặc text API.
- [ ] Attribute value có quote và được serialize theo HTML attribute context.
- [ ] Attribute name, event handler và element name do code quyết định, không lấy từ input.
- [ ] URL-bearing attribute như href/src/action được URL-validate trước khi serialize attribute.
- [ ] Raw HTML sink chỉ dùng với nội dung đã sanitize theo allowlist và policy được review.
- [ ] Không dùng innerHTML/outerHTML/insertAdjacentHTML cho dữ liệu text không tin cậy.
- [ ] Test DOM xác minh input không tạo element hoặc attribute ngoài dự kiến.

### JavaScript và JSON

- [ ] Không nội suy raw input vào inline script, event handler hoặc expression.
- [ ] Ưu tiên JSON endpoint và response.json() hoặc framework state binding an toàn.
- [ ] Nếu nhúng JSON vào HTML script data block, dùng serializer dành cho HTML script context và escape ký tự có thể tạo script-closing sequence.
- [ ] JSON.stringify đơn thuần không được coi là đủ khi nhúng trong script element.
- [ ] Không dùng eval, Function hoặc dynamic code generation với input.
- [ ] Test sentinel xác minh input không thực thi; parse lại data phải khôi phục giá trị hợp lệ.

### CSS

- [ ] Không nhận CSS syntax tùy ý từ user.
- [ ] Theme, alignment, color, size và property được chọn từ enum/allowlist hoặc typed value.
- [ ] Không nối input vào selector, stylesheet hoặc cssText.
- [ ] Test computed style và network request để phát hiện declaration hoặc CSS URL ngoài policy.

### URL

- [ ] Parse URL bằng parser chuẩn; kiểm tra scheme, hostname, port, userinfo và destination.
- [ ] Dùng exact host/origin allowlist; không dùng substring hoặc suffix match lỏng lẻo.
- [ ] Encode query value và path segment riêng theo URL component.
- [ ] Không URL-encode toàn bộ URL hoàn chỉnh như một component.
- [ ] Từ chối scheme như javascript/data nếu không có use case đã được review.
- [ ] Redirect target không được lấy nguyên văn từ input.
- [ ] Khi URL nằm trong href, validate URL trước rồi serialize attribute sau.

### JSON API và response

- [ ] Response được serialize bằng serializer chuẩn; không tự nối JSON string.
- [ ] Field nhạy cảm và nội bộ không được trả về client.
- [ ] Number, decimal, timestamp và Unicode giữ đúng semantics đã công bố.
- [ ] Content-Type đúng với representation thực tế.
- [ ] Error response không echo raw input, secret, stack trace hoặc parser internals.
- [ ] Schema response được kiểm tra để tránh accidental data exposure.

### Test context

- [ ] Có fixture cho quote, delimiter, CR/LF, Unicode, script-closing sequence, CSS syntax và URL scheme.
- [ ] Unit test cho encoder/serializer và URL policy.
- [ ] Integration test cho template/API response.
- [ ] Browser E2E kiểm tra DOM, attribute, computed style, URL và navigation.
- [ ] Regression test chạy khi nâng framework, template engine hoặc serializer.

## 5. Checklist file upload

File upload phải được coi là dữ liệu không tin cậy cho tới khi được kiểm tra và xử lý xong. Tên file và MIME type do client gửi chỉ là metadata gợi ý.

### Nhận file

- [ ] Giới hạn tổng request size, mỗi file size, số file, số part và thời gian upload.
- [ ] Kiểm tra Content-Type khai báo như tín hiệu phụ; không tin nó là định dạng thật.
- [ ] Phân tích magic bytes/container và decode bằng thư viện phù hợp.
- [ ] Giới hạn parser theo định dạng; chống archive/decompression bomb.
- [ ] Kiểm tra extension, media type và nội dung có nhất quán theo policy.
- [ ] Quét malware hoặc chạy pipeline xử lý phù hợp với loại file.
- [ ] Re-encode ảnh hoặc tài liệu sang representation được kiểm soát khi có thể.
- [ ] File chưa scan hoặc không đạt policy ở trạng thái quarantine, không thể download hoặc preview.
- [ ] Tên file client không được dùng làm filesystem path, object key, shell argument hoặc URL path.
- [ ] Storage key do server tạo, opaque và không tiết lộ path nội bộ.
- [ ] Không lưu file upload trong web root có thể execute trực tiếp.

### Xử lý filename

- [ ] Từ chối CR, LF, NUL và control character.
- [ ] Xử lý slash, backslash, dot segment, drive prefix và UNC path theo policy.
- [ ] Giới hạn độ dài và xử lý reserved name theo filesystem/browser mục tiêu.
- [ ] Xử lý Unicode và bidi control để tránh tên gây nhầm lẫn.
- [ ] Tách file ID, storage key và display filename.
- [ ] Không dùng filename làm bằng chứng MIME hoặc loại file.

### Storage và quyền

- [ ] Storage bucket/container không public mặc định.
- [ ] Encryption at rest và access policy được cấu hình.
- [ ] File ID không phải authorization; mọi lần đọc đều kiểm tra actor/tenant/resource.
- [ ] File deleted, expired, quarantined hoặc scan pending không thể tải.
- [ ] File access được audit bằng reference, không ghi nội dung hoặc signed URL.
- [ ] Quy trình retention/deletion bao gồm object, version, replica và backup theo policy.

## 6. Checklist file download

Download endpoint phải quyết định disposition, MIME, cache và quyền truy cập dựa trên metadata server đã kiểm soát.

- [ ] Xác thực actor và kiểm tra quyền đọc file cụ thể trước khi stream.
- [ ] Tra metadata bằng file ID; không nhận storage path/bucket làm tham số tự do.
- [ ] Chọn Content-Type từ server-side detection hoặc mapping allowlist.
- [ ] File không tin cậy mặc định dùng Content-Disposition: attachment.
- [ ] Inline chỉ cho MIME/use case đã allowlist và có isolation phù hợp.
- [ ] filename có ASCII fallback; filename* dùng UTF-8 extended parameter theo RFC 8187.
- [ ] Dùng framework/header builder để serialize filename; không nối raw input vào header.
- [ ] Đặt X-Content-Type-Options: nosniff khi phù hợp.
- [ ] HTML/SVG hoặc nội dung active không tin cậy không render cùng origin nhạy cảm.
- [ ] File nhạy cảm có Cache-Control phù hợp, thường private/no-store.
- [ ] CDN/proxy không cache file cá nhân rồi phục vụ cho user khác.
- [ ] Signed URL có scope, expiry, quyền cụ thể và redaction trong log.
- [ ] Range, HEAD và streaming giữ đúng header và kiểm tra authorization trước khi gửi dữ liệu.
- [ ] Client disconnect hoặc lỗi stream giải phóng tài nguyên.

### Ví dụ response

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.pdf
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
~~~

Header là ví dụ; filename phải được tạo bằng serializer chuẩn. Kiểm tra response cuối cùng sau proxy và browser behavior trên các browser/OS được hỗ trợ.

## 7. Checklist log và telemetry

Log thường được sao chép qua application, proxy, agent, queue, APM, dashboard, alert, export và backup. Ngăn secret tại nguồn; redaction ở collector chỉ là lớp bổ sung.

### Không ghi dữ liệu nhạy cảm

- [ ] Không log password, OTP, recovery code, session ID, access/refresh token, API key hoặc private key.
- [ ] Không log Authorization, Proxy-Authorization, Cookie hoặc Set-Cookie.
- [ ] Không log connection string có credential, signing key hoặc client secret.
- [ ] Không log request/response body đầy đủ theo mặc định.
- [ ] Không log URL query/path có reset token, magic link hoặc signed URL.
- [ ] Không log SQL bind values, password hash hoặc dữ liệu thanh toán nhạy cảm.
- [ ] Không log raw file content, private document content hoặc dữ liệu cá nhân nếu không có mục đích hợp lệ.
- [ ] Không log nguyên exception nếu message/cause/context có thể chứa input, URL, query hoặc credential.

### Schema và redaction

- [ ] Structured logging dùng field allowlist, không serialize toàn bộ request/response/domain object.
- [ ] Event name, log level và field name do server định nghĩa.
- [ ] Chỉ ghi request ID, route template, method, status, duration, error code và actor reference cần thiết.
- [ ] Redaction diễn ra tại nơi tạo log trước stdout/file/agent.
- [ ] APM, error tracker, breadcrumb, crash reporter và SQL tracing được kiểm tra auto-capture.
- [ ] Không coi masking vài ký tự hoặc hash thường của token/password là cách loại bỏ secret.
- [ ] Nếu dùng pseudonymous reference/HMAC, có mục đích, key management, rotation và access policy.
- [ ] CR/LF, delimiter, Unicode control và field dài không thể giả mạo log record.
- [ ] Log pipeline có access control, encryption, audit, retention và deletion policy.
- [ ] Alert/chat/email integration không sao chép raw payload hoặc secret.

### Incident readiness

- [ ] Có quy trình xác định sink/bản sao khi secret đã lọt vào log.
- [ ] Có thể revoke session/token/API key và rotate secret bị ảnh hưởng.
- [ ] Có thể purge/expire index, queue, archive và export theo quy trình.
- [ ] Có audit trail để kiểm tra truy vấn/export log.
- [ ] Regression test chứng minh secret không còn xuất hiện ở mọi sink liên quan.

## 8. Checklist HTTP request và proxy trust

Ứng dụng thường nhận request qua CDN, WAF, load balancer hoặc reverse proxy. Header do client gửi không tự động đáng tin chỉ vì tên bắt đầu bằng X-Forwarded.

- [ ] Proxy edge xóa hoặc ghi đè Forwarded và X-Forwarded-* do client tự gửi.
- [ ] Backend chỉ tin forwarded metadata từ proxy/network đã cấu hình.
- [ ] Host và :authority được kiểm tra theo allowlist host.
- [ ] Không tạo absolute URL, redirect, cookie Domain hoặc tenant routing từ Host tùy ý.
- [ ] External scheme/port được lấy từ trusted proxy metadata hoặc cấu hình.
- [ ] TLS termination được kiểm tra để Secure cookie, redirect và absolute URL không sai scheme.
- [ ] Path rewrite/prefix, encoded slash và dot segment có behavior thống nhất giữa proxy và app.
- [ ] Request header duplicate hoặc malformed được xử lý rõ; không để proxy và backend parse khác nhau.
- [ ] Request size và timeout được giới hạn tại edge lẫn backend.
- [ ] Client IP từ forwarded chain chỉ được dùng theo số hop/proxy trust đã định nghĩa.
- [ ] Log không ghi raw forwarded chain hoặc header có thể chứa dữ liệu nhạy cảm ngoài mục đích.

### Kiểm thử giả mạo

Trong môi trường test, gửi Host lạ và forwarded header giả. Xác minh edge ghi đè giá trị, backend nhận đúng metadata tin cậy, và response không tạo redirect/link/cookie theo giá trị giả. Không thử payload gây gián đoạn trên production.

## 9. Checklist response header và browser policy

Security header phải được kiểm tra trên response cuối cùng mà browser nhận sau proxy/CDN.

### Cookie

- [ ] Session cookie dùng Secure và HttpOnly theo yêu cầu.
- [ ] SameSite được đặt tường minh theo flow.
- [ ] Domain/Path được giới hạn; dùng host-only cookie khi phù hợp.
- [ ] Prefix __Host- hoặc __Secure- được dùng đúng điều kiện nếu chọn.
- [ ] Login/session rotation/logout/expiry được test trong browser.
- [ ] Logout xóa cookie với cùng Domain/Path đã đặt và revoke server-side session.

### CORS và cache

- [ ] Access-Control-Allow-Origin chỉ phản hồi origin đã parse và exact allowlist.
- [ ] Không phản chiếu Origin tùy ý, không dùng substring/suffix match lỏng lẻo.
- [ ] Credentialed CORS dùng origin cụ thể; không kết hợp wildcard với credentials.
- [ ] Preflight method/header được chọn từ allowlist theo route.
- [ ] Vary: Origin được merge; preflight Vary có các request header làm thay đổi response.
- [ ] CORS không được dùng thay authentication, authorization hoặc CSRF protection.
- [ ] Response cá nhân có Cache-Control phù hợp; test cache với nhiều user/tenant.

### Browser security headers

- [ ] HSTS chỉ gửi qua HTTPS; max-age và includeSubDomains theo kế hoạch domain.
- [ ] CSP có policy được kiểm thử; không chỉ xác minh header tồn tại.
- [ ] X-Content-Type-Options: nosniff được đặt cho response phù hợp.
- [ ] Referrer-Policy không làm lộ URL/query nhạy cảm.
- [ ] Permissions-Policy chỉ bật capability cần thiết.
- [ ] Access-Control-Expose-Headers chỉ expose field cần thiết.
- [ ] Content-Security-Policy-Report-Only không bị nhầm là policy đang enforce.

### Header integrity

- [ ] Không phản chiếu input vào Location, Content-Disposition hoặc custom header khi chưa validate.
- [ ] CR/LF và control character bị từ chối trước khi tạo response header.
- [ ] Nhiều Set-Cookie được giữ thành các header riêng, không gộp sai.
- [ ] Vary được merge thay vì bị middleware ghi đè.
- [ ] Duplicate CSP/CORS/header policy không tạo semantics mâu thuẫn.
- [ ] Kiểm tra HTTP/1.1, HTTP/2 và HTTP/3 nếu edge hỗ trợ.

## 10. Kiểm soát API, database và shell liên quan

Checklist parser/serializer cần nối tới sink thực tế. Một payload hợp schema vẫn có thể gây injection nếu được nối vào SQL hoặc shell command.

### Database

- [ ] Mọi giá trị query được bind bằng parameterized query/prepared statement.
- [ ] Không nối input vào SQL string hoặc tự escape dấu nháy.
- [ ] Identifier động như table/column/order chỉ được chọn qua allowlist.
- [ ] ORM raw query, stored procedure và dynamic SQL được review riêng.
- [ ] Dữ liệu đã lưu vẫn được xem là untrusted khi dùng lại trong query.
- [ ] Authorization tenant/owner được kiểm tra độc lập với parameter binding.
- [ ] Database runtime account có least privilege.

### Shell/process

- [ ] Ưu tiên API không gọi shell và truyền argument array riêng biệt.
- [ ] Không ghép user input vào command string hoặc shell expression.
- [ ] Executable path và option được chọn từ allowlist.
- [ ] Mỗi argument được validate theo mục đích; không cho input quyết định option ngoài policy.
- [ ] Nếu buộc dùng shell, thiết kế command cố định, disable expansion không cần thiết và review theo OS/shell cụ thể.
- [ ] Process chạy với least privilege, working directory và environment được giới hạn.
- [ ] Timeout, output size và cleanup process được kiểm soát.
- [ ] Test input chứa space, quote, separator, dash-leading option và Unicode không làm thay đổi command structure.

Các kiểm soát này không thay thế validation/schema; chúng bảo vệ sink nơi dữ liệu được dùng làm tham số hoặc nội dung lệnh.

## 11. Release gate trước khi triển khai

Mỗi nhóm kiểm soát cần evidence cụ thể. Có thể dùng bảng sau trong pull request hoặc release ticket:

| Nhóm | Evidence tối thiểu | Gate |
|---|---|---|
| Parser | Config review, body/depth/duplicate-key tests, schema failure tests | Không nhận input ngoài giới hạn |
| Serializer | Context unit tests, template integration, browser DOM assertions | Không tạo syntax hoặc execution ngoài policy |
| File upload | MIME/magic-byte tests, quarantine flow, storage permission review | File chưa sạch không thể truy cập |
| File download | Authorization, disposition, filename, nosniff, cache và range tests | Không đọc chéo user; không render file không tin cậy ngoài policy |
| Log | Secret fixture scan qua app/APM/collector/export | Không xuất hiện credential hoặc payload cấm |
| Proxy/header | Host/Forwarded spoof tests, final response header capture | Chỉ trusted proxy metadata; header policy đúng |
| CORS/cookie | Browser credential/preflight/cache tests | Origin và cookie behavior theo allowlist |
| Database/shell | Parameter binding/argument-array tests | Input không thay đổi command/query structure |
| Operations | Rollback, alert, access, retention và incident runbook | Có khả năng phát hiện và xử lý sự cố |

### Điều kiện chặn release

Không phát hành khi có một trong các tình huống sau, trừ khi quy trình risk acceptance có thẩm quyền cho phép và ghi nhận rõ:

- Parser không có body/resource limit cho endpoint nhận dữ liệu không tin cậy.
- Native deserialization hoặc polymorphic type loading có thể bị điều khiển từ input.
- Business logic chạy trước schema/semantic validation hoặc authorization bắt buộc.
- Output sink dùng raw interpolation không có kiểm soát context.
- File chưa scan/quarantine vẫn có thể download hoặc render.
- Download không kiểm tra quyền theo file/resource.
- Password/token/secret xuất hiện trong log, trace hoặc alert.
- Proxy trust cho phép client giả Host/Forwarded metadata.
- CORS phản chiếu origin tùy ý hoặc credentialed response dùng policy sai.
- Response chứa header injection hoặc cache có thể chia sẻ dữ liệu cá nhân.
- Không có owner hoặc rollback cho thay đổi bảo mật quan trọng.

## 12. Smoke test sau deploy

Sau khi phát hành, xác minh behavior trên đường đi thật. Không chỉ đọc config hoặc gọi backend trực tiếp.

### Parser và API

- [ ] Request hợp lệ được xử lý theo schema.
- [ ] Body quá lớn, depth quá sâu, duplicate key hoặc type sai bị từ chối.
- [ ] Error response không echo raw payload hoặc stack trace.
- [ ] Validation failure không tạo side effect.
- [ ] Queue/import path áp dụng cùng schema và giới hạn.

### Serializer và browser

- [ ] HTML text/attribute hiển thị literal và không tạo DOM ngoài dự kiến.
- [ ] JavaScript data không thực thi input.
- [ ] CSS computed style nằm trong allowlist.
- [ ] URL chỉ điều hướng tới destination được phép.
- [ ] Security headers có mặt và browser thực thi policy.
- [ ] SSR và hydration không tạo output khác nhau ngoài dự kiến.

### File

- [ ] File upload hợp lệ đi qua scan/processing và lưu bằng server-generated key.
- [ ] File bị từ chối/quarantine không thể tải.
- [ ] Download response có Content-Disposition, Content-Type, nosniff và cache policy đúng.
- [ ] User/tenant không có quyền nhận 403/404 theo policy.
- [ ] Range/HEAD và CDN response giữ đúng authorization/header.

### Log và header

- [ ] Synthetic test credential không xuất hiện trong app log, APM, collector hoặc alert.
- [ ] Request ID liên kết được các tầng mà không dùng token làm correlation ID.
- [ ] Host/Forwarded spoof không ảnh hưởng redirect, tenant hoặc scheme.
- [ ] CORS allow/deny, preflight và credential được browser kiểm tra.
- [ ] Cache không trả response cá nhân cho actor khác.

Smoke test production chỉ dùng tài khoản và dữ liệu giả được phê duyệt; không gửi payload khai thác hoặc secret thật.

## 13. Rollback, monitoring và vận hành

Kiểm soát bảo mật có thể gây lỗi tương thích khi policy thay đổi. Rollout cần theo dõi cả lỗi bảo mật lẫn lỗi chức năng.

- [ ] Có dashboard cho parser rejection, validation failure, upload quarantine, download denial và CORS rejection.
- [ ] Metric dùng reason code/route label cố định, không dùng raw input hoặc token làm label.
- [ ] Alert không đính kèm raw request body, cookie hoặc Authorization header.
- [ ] Có ngưỡng phát hiện tăng đột biến payload quá lớn, parse timeout, file scan failure và header anomaly.
- [ ] Có rollback config an toàn; rollback không tắt parser limit, authorization hoặc secret redaction.
- [ ] Có quy trình thu hồi signed URL, session/token và file access khi cần.
- [ ] Thay đổi allowlist có owner, audit và thời hạn review.
- [ ] Sau rollback, chạy lại smoke test cho security header, logging và file access.

Không rollback bằng cách tắt toàn bộ validation hoặc cho phép mọi origin/file chỉ để khôi phục nhanh. Nếu cần giảm chức năng, tạm tắt endpoint hoặc feature bị ảnh hưởng theo quy trình vận hành.

## 14. Bảng bằng chứng và sign-off

Mỗi mục quan trọng cần một bằng chứng có thể review. Bằng chứng phải được sanitize để không lưu secret hoặc dữ liệu người dùng thật.

| Nhóm | Ví dụ evidence |
|---|---|
| Parser | Config excerpt đã redacted, test report body/depth/duplicate key |
| Serializer | Unit/integration test report, browser DOM assertion |
| File | Upload scan result giả, metadata, download response header |
| Log | Secret scan trên fixture, config allowlist, retention/access policy |
| Header | Response capture đã redacted từ edge, browser test |
| Database/shell | Test chứng minh bind parameters/argument array và allowlist |
| Operations | Release ticket, rollback procedure, alert/runbook owner |

Sign-off nên ghi người review, build/version, môi trường, thời gian, mục N/A/BLOCKED và risk acceptance nếu có. Không paste toàn bộ header/request hoặc log raw vào ticket.

### Mẫu ghi kết quả

~~~text
Build:
Environment:
Reviewer:
Parser: PASS / FAIL / N/A / BLOCKED
Serializer: PASS / FAIL / N/A / BLOCKED
File upload/download: PASS / FAIL / N/A / BLOCKED
Log/telemetry: PASS / FAIL / N/A / BLOCKED
HTTP proxy/header: PASS / FAIL / N/A / BLOCKED
Database/shell sinks: PASS / FAIL / N/A / BLOCKED
Smoke test: PASS / FAIL / N/A / BLOCKED
Rollback owner:
Open risks:
Decision: GO / NO-GO
~~~

## 15. Lỗi thường gặp khi dùng checklist

| Lỗi | Vì sao không đủ | Cách xử lý |
|---|---|---|
| Đánh dấu PASS vì middleware tồn tại | Middleware có thể chạy sai thứ tự hoặc thiếu route | Test behavior trên endpoint và mọi trust boundary |
| Chỉ kiểm tra config local | Production proxy/CDN có thể override | Lấy evidence từ môi trường triển khai |
| Chỉ test parser bằng payload hợp lệ | Không kiểm tra resource exhaustion hoặc parser ambiguity | Test size, depth, duplicate key, encoding và malformed data |
| Dùng một encoder cho mọi output | Context HTML/JS/CSS/URL khác nhau | Test từng sink và browser behavior |
| Chỉ scan file extension | Nội dung thật có thể khác extension | Magic bytes, decode, scan và server-side MIME mapping |
| Tin collector redaction | Secret có thể đã vào stdout/queue/APM | Redact tại nguồn và test mọi sink |
| Kiểm tra header ở backend | Proxy có thể thêm/xóa/ghi đè | Capture response cuối ở edge/browser |
| Dùng CORS thay authorization/CSRF | CORS không ngăn mọi request được gửi | Authentication, authorization và CSRF riêng |
| Chỉ smoke test một user | Không phát hiện cache hoặc tenant leakage | Test nhiều actor/tenant và cache order |
| Không kiểm tra rollback | Rollback có thể vô tình tắt security control | Runbook và smoke test sau rollback |
| Evidence chứa raw secret | Tạo thêm bản sao rò rỉ | Dùng fixture giả, redaction và reference an toàn |

## 16. Checklist tổng hợp để đưa vào release ticket

- [ ] Build, dependency, runtime, proxy, CDN và logging agent version đã được ghi nhận.
- [ ] Data-flow map xác định source, parser, validator, sink, authorization và output control.
- [ ] Parser có body, decompression, depth, node, timeout và concurrency limit.
- [ ] Deserializer chỉ tạo data structure/DTO được phép; không dynamic type loading từ input.
- [ ] Schema, canonicalization, semantic validation và authorization chạy trước side effect.
- [ ] HTML, attribute, JavaScript, CSS, URL và JSON output được test đúng context.
- [ ] SQL dùng parameter binding; shell/process dùng argument array và executable/option allowlist.
- [ ] File upload có size/type/scan/quarantine và server-generated storage key.
- [ ] File download có authorization, Content-Disposition, filename serialization, MIME, nosniff và cache policy.
- [ ] Log schema là allowlist; secret/body/header nhạy cảm bị loại tại nguồn.
- [ ] APM, error tracker, SQL trace, alert, export và backup được kiểm tra.
- [ ] Proxy chỉ tin forwarded metadata từ proxy xác định; Host/scheme/path được kiểm tra.
- [ ] Cookie, CORS, CSP, HSTS, Referrer-Policy, Vary và cache được kiểm tra ở browser/edge.
- [ ] Header response không phản chiếu input; CR/LF và duplicate header được xử lý.
- [ ] Có unit, integration, browser E2E, regression và fuzz test phù hợp.
- [ ] Có smoke test sau deploy, dashboard/alert và runbook.
- [ ] Có rollback owner và không vô hiệu hóa security control khi rollback.
- [ ] Evidence đã redacted, reviewer sign-off và quyết định GO/NO-GO được ghi nhận.

## Kết luận

Checklist triển khai chỉ có giá trị khi mỗi mục gắn với một ranh giới dữ liệu, một owner và bằng chứng behavior. Kiểm tra parser trước và sau deserialize; xác nhận serializer theo từng output context; kiểm soát file từ upload đến download; loại secret tại nguồn log; và xác minh header ở response cuối sau proxy. Kết hợp test tự động, browser smoke test, log/telemetry review, rollback và sign-off để bảo đảm các kiểm soát vẫn hoạt động trong cấu hình thật sau mỗi lần phát hành.
