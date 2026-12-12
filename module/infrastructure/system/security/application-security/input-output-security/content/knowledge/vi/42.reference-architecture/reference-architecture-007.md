# Điểm kiểm soát cho browser, API và service-to-service

Dữ liệu không tin cậy đi qua nhiều ranh giới trước khi trở thành trạng thái nghiệp vụ hoặc được gửi ra một hệ thống khác. Một người dùng có thể nhập dữ liệu trong trình duyệt, gửi request tới API gateway, kích hoạt một service, rồi service đó gọi thêm các service hoặc nhà cung cấp bên ngoài. Ở chiều ngược lại, dữ liệu từ database, queue, dịch vụ đối tác và file import có thể được đưa trở lại trình duyệt, ghi vào log hoặc chuyển tiếp sang một hệ thống khác.

Kiến trúc input/output an toàn đặt kiểm soát tại từng điểm dữ liệu đổi chủ, đổi định dạng hoặc đổi ngữ cảnh. Browser bảo vệ cách hiển thị và gửi request; edge/gateway giới hạn lưu lượng và chuẩn hóa giao thức; API xác thực, phân quyền và kiểm tra contract; service kiểm tra invariant nghiệp vụ; kết nối service-to-service xác minh danh tính workload và quyền gọi; adapter đầu ra kiểm soát dữ liệu trước khi gửi tới database, shell, file, log hoặc nhà cung cấp. Không có một lớp duy nhất có thể thay thế tất cả các lớp còn lại.

Điều quan trọng là mỗi điểm kiểm soát có một owner, một hợp đồng và một kết quả kiểm chứng được. Nếu gateway đã kiểm tra kích thước body, ứng dụng vẫn cần giới hạn khi đọc stream. Nếu API đã validate schema, service vẫn cần kiểm tra quyền trên tài nguyên. Nếu service nhận response từ một service nội bộ, dữ liệu đó vẫn cần được kiểm tra trước khi dùng ở một sink khác. Ranh giới tin cậy phụ thuộc vào nguồn và mục đích sử dụng, không chỉ phụ thuộc vào vị trí mạng.

## 1. Sơ đồ các ranh giới dữ liệu

Sơ đồ dưới đây mô tả một luồng web điển hình. Các điểm kiểm soát cần được đặt ở cả chiều vào và chiều ra:

```mermaid
flowchart LR
    B[Browser] -->|HTTPS request| E[Edge / WAF / Gateway]
    E -->|Authenticated API request| A[API service]
    A -->|Authorized command| S[Internal service]
    S -->|mTLS + scoped identity| D[Downstream service]
    D --> S
    S --> A
    A -->|Response DTO / JSON| B
    A -.->|Audit / security events| L[Logs and monitoring]
    S -.->|Redacted telemetry| L
    B -.->|Rendered HTML / DOM| V[Browser output controls]
```

Mỗi mũi tên là một ranh giới cần xác định: ai gửi, ai nhận, dữ liệu có định dạng gì, quyền nào được mang theo, giới hạn tài nguyên nào áp dụng và đầu ra được dùng trong ngữ cảnh nào. Dữ liệu đi ngược từ downstream service cũng phải được xem xét như dữ liệu đầu vào của service gọi nó.

| Điểm kiểm soát | Kiểm soát chính | Owner thường gặp | Bằng chứng kiểm tra |
|---|---|---|---|
| Browser trước khi gửi | Client-side validation để hỗ trợ người dùng, CSRF token khi dùng cookie, không gửi trường đặc quyền | Frontend team | Test form và request; không thể thay thế test server |
| Edge / gateway | TLS, giới hạn byte và timeout, rate limit, route/method allowlist, header normalization | Platform/API gateway team | Policy, metric 413/429, test ingress |
| API ingress | Authentication, authorization, content type, schema, DTO, idempotency | API owner | Contract test, authorization test, audit event |
| Domain/service | Invariant nghiệp vụ, quyền trên object và tenant, transaction, state transition | Service owner | Unit/integration test, database state |
| Service-to-service | Workload identity, mTLS, audience/scope, authorization theo operation | Platform và service owners | Certificate/token policy, access log, negative test |
| Egress / adapter | Allowlist đích, parameterization, output encoding, timeout, response validation | Service owner/platform | Egress policy, sink test, outbound telemetry |
| Browser response | Response DTO, CSP, output encoding, cookie/header policy | API và frontend owners | Browser integration test, CSP report/enforce |
| Logs / audit | Redaction, structured logging, access control, retention | Service owner/SecOps | Log sample, DLP checks, access review |

## 2. Browser: dữ liệu nhập và dữ liệu hiển thị

Browser là môi trường do người dùng kiểm soát. Người dùng có thể sửa JavaScript, bỏ qua form validation, thay request bằng công cụ riêng, phát lại request hoặc gửi những trường mà giao diện không hiển thị. Vì vậy, validation ở browser chỉ giúp phản hồi nhanh và cải thiện trải nghiệm; server phải thực hiện lại mọi kiểm tra có ý nghĩa bảo mật.

### Trước khi gửi request

Frontend nên giới hạn dữ liệu theo cùng contract mà API công bố: kiểu, độ dài, miền giá trị, enum và định dạng. Hãy hiển thị lỗi gần trường nhập và tránh tự sửa dữ liệu theo cách làm thay đổi ý nghĩa mà người dùng không biết. Không đưa `role`, `tenantId`, `ownerId`, trạng thái phê duyệt hoặc quyền vào request như thể browser có thể xác định chúng.

Với ứng dụng xác thực bằng cookie tự động được trình duyệt gửi, cần có biện pháp chống CSRF phù hợp, chẳng hạn synchronizer token hoặc double-submit cookie được thiết kế đúng, cùng kiểm tra `Origin`/`Referer` khi phù hợp. Cookie phiên nên dùng `Secure`, `HttpOnly` và `SameSite` theo luồng sản phẩm. `SameSite` giảm một số đường CSRF nhưng không nên được xem là giải pháp duy nhất cho mọi kiểu tích hợp hoặc trình duyệt.

CORS điều khiển việc JavaScript từ origin khác có thể đọc response theo quy tắc browser. CORS không xác thực caller, không phân quyền tài nguyên và không tự ngăn request giả mạo từ các client không phải browser. Nếu API dùng cookie cross-origin, cấu hình origin cụ thể, credentials có chủ đích và CSRF protection; không kết hợp wildcard origin với credentials.

### Khi hiển thị dữ liệu

Mọi dữ liệu đến từ API, query string, fragment, storage, message hoặc nội dung người dùng khác đều có thể không tin cậy. Encode theo đúng context tại nơi render. HTML text, HTML attribute, JavaScript string, URL component và CSS có quy tắc khác nhau. Ưu tiên template engine tự escape đúng context, DOM API như `textContent` và các API tạo node. Tránh `innerHTML`, `document.write`, `eval` và `new Function` với dữ liệu không tin cậy.

Ví dụ, khi chỉ cần hiển thị tên:

```javascript
const nameElement = document.querySelector("#display-name");
nameElement.textContent = profile.displayName;
```

Không dùng `innerHTML` chỉ để đưa một chuỗi vào trang. Nếu sản phẩm cho phép rich text, cần sanitizer chuyên dụng với allowlist tag/attribute/URL scheme, kiểm thử theo corpus và sanitize tại ranh giới phù hợp. Kết quả sanitizer vẫn cần được dùng trong đúng ngữ cảnh; không chuyển HTML đã sanitize thành JavaScript hoặc URL.

CSP là lớp giảm thiểu tác động XSS. Chính sách nghiêm ngặt nên giới hạn script bằng nonce hoặc hash khi cần inline script, chặn object không cần thiết và hạn chế nguồn tài nguyên. Nonce phải ngẫu nhiên, mới theo response và không bị cache tái sử dụng; hash phải khớp chính xác nội dung script. CSP không thay thế output encoding và không làm cho một script được phép chạy trở nên an toàn nếu script đó đưa dữ liệu không tin cậy vào sink nguy hiểm.

### Cookie, response và browser storage

Không đưa token dài hạn hoặc bí mật nhạy cảm vào URL, query string hay fragment vì chúng có thể xuất hiện trong history, referrer, analytics và log. Chọn nơi lưu token theo threat model; `localStorage` có thể bị đọc bởi JavaScript khi có XSS, còn cookie `HttpOnly` giảm khả năng đọc bằng script nhưng yêu cầu kiểm soát CSRF. Không lưu dữ liệu nhạy cảm vào browser storage nếu không cần thiết.

API nên trả response DTO với các trường được phép công bố. Không serialize trực tiếp entity có password hash, token, ghi chú nội bộ, thông tin tenant hoặc cờ vận hành. Cấu hình response security headers phù hợp, chẳng hạn `Content-Type` chính xác, `X-Content-Type-Options: nosniff`, CSP và chính sách cache cho dữ liệu nhạy cảm. JSON serialization không tự bảo đảm an toàn nếu chuỗi JSON được nhúng vào HTML hoặc script.

## 3. Edge và API gateway: kiểm soát trước khi request vào ứng dụng

Edge/gateway là điểm tập trung để áp dụng các quy tắc truyền tải nhất quán. Nó có thể kết thúc TLS, định tuyến, giới hạn request, rate limit, chặn phương thức không hỗ trợ, xác thực một số credential và ghi telemetry. Tuy nhiên, gateway thường không có đủ ngữ cảnh nghiệp vụ để quyết định người dùng có quyền sửa một tài khoản hoặc xem một tài liệu cụ thể hay không.

Các kiểm soát nên được xác định rõ:

- **TLS và host:** chỉ nhận host/protocol đã cấu hình; chuyển tiếp tới backend qua kết nối được bảo vệ theo mô hình mạng.
- **Kích thước:** giới hạn byte thực tế của body, header, URL và số lượng header; trả `413` khi body vượt giới hạn.
- **Thời gian:** timeout kết nối, đọc body, upstream và tổng request; giới hạn số kết nối đồng thời.
- **Rate limit:** áp dụng theo IP, API key, principal hoặc tenant tùy endpoint; tránh chỉ dựa vào IP khi client đi qua NAT hoặc proxy.
- **Method và route:** chỉ công bố method/path cần thiết; từ chối method không hỗ trợ và route nội bộ.
- **Header normalization:** loại bỏ hoặc chuẩn hóa header hop-by-hop; chỉ tin `Forwarded`/`X-Forwarded-*` từ proxy được cấu hình.
- **Content type:** kiểm tra media type được endpoint hỗ trợ; không tự đoán body format.
- **Egress policy:** hạn chế gateway và workload gọi tới host/port ngoài nhu cầu.

Request smuggling và parser differential có thể xuất hiện khi proxy và backend diễn giải framing hoặc header khác nhau. Chuẩn hóa một cách nhất quán, từ chối request mơ hồ và giữ các thành phần proxy/server được cập nhật. Không coi WAF signature là lớp xác thực schema đầy đủ: WAF có thể bỏ sót biến thể mới hoặc chặn nhầm dữ liệu hợp lệ.

Giới hạn ở gateway phải được lặp lại ở ứng dụng. Backend có thể được gọi từ queue, job, mạng nội bộ hoặc một đường đi không qua gateway. Ứng dụng cần tự giới hạn stream trước khi parse, kiểm tra timeout và giới hạn parser/token theo contract.

## 4. API ingress: xác thực, phân quyền và kiểm tra contract

API là nơi chuyển request truyền tải thành command nghiệp vụ. Một pipeline tham chiếu có thể gồm:

1. Kiểm tra method, route, content type, charset và giới hạn body.
2. Xác thực credential hoặc chữ ký webhook theo giao thức.
3. Parse và deserialize vào request DTO cụ thể.
4. Validate schema: required, kiểu, miền giá trị, độ dài, enum, nested object và unknown field.
5. Canonicalize theo quy tắc của từng trường nếu hợp đồng yêu cầu.
6. Kiểm tra quyền trên resource/tenant và quy tắc nghiệp vụ.
7. Kiểm tra idempotency/replay, thực hiện transaction và phát event theo thứ tự an toàn.
8. Ánh xạ sang response DTO, encode theo output context và ghi audit đã redaction.

Thứ tự xác minh chữ ký so với parse phụ thuộc giao thức: webhook ký trên raw body thường yêu cầu giữ nguyên byte để xác minh đúng. Dù thứ tự nào, không thực hiện tác dụng phụ trước khi xác thực, kiểm tra contract, quyền và điều kiện nghiệp vụ cần thiết hoàn tất.

Một request có schema hợp lệ vẫn có thể không được phép. Ví dụ, UUID của tài khoản đúng định dạng nhưng thuộc tenant khác; ID sản phẩm tồn tại nhưng không được bán trong tenant hiện tại; số tiền nằm trong miền nhưng vượt hạn mức. Phân quyền phải dựa trên principal đã xác thực và resource được tải từ nguồn tin cậy, không lấy quyền từ trường `ownerId` hay `tenantId` trong body.

Ví dụ minh họa một endpoint dùng DTO và kiểm tra quyền trong service:

```java
public record UpdateProfileRequest(
    @NotBlank @Size(max = 80) String displayName,
    @Email @Size(max = 254) String email
) {}

@PatchMapping("/accounts/{accountId}/profile")
public AccountResponse updateProfile(
    @PathVariable UUID accountId,
    @Valid @RequestBody UpdateProfileRequest request,
    @AuthenticationPrincipal AppPrincipal principal
) {
    return accountService.updateProfile(accountId, principal.userId(), request);
}

@Transactional
public AccountResponse updateProfile(
    UUID accountId, UUID actorId, UpdateProfileRequest request
) {
    Account account = repository.findById(accountId)
        .orElseThrow(AccountNotFoundException::new);

    authorization.requireCanEditProfile(actorId, account);
    account.changeProfile(request.displayName(), request.email());
    return AccountResponse.from(account);
}
```

Đoạn code minh họa ranh giới: controller nhận DTO và principal; service tải resource, kiểm tra quyền và gọi phương thức domain. Phần cấu hình xác thực, transaction và validation exception handler cần được triển khai trong ứng dụng thực tế. Không copy request tổng quát vào entity bằng mapper không có allowlist.

## 5. Service-to-service: xác minh workload và quyền gọi

Mạng nội bộ không đồng nghĩa với vùng tin cậy tuyệt đối. Service có thể bị xâm nhập, credential có thể bị lộ, một job cũ có thể gọi nhầm endpoint hoặc một service bị cấu hình sai có thể gửi dữ liệu vượt hợp đồng. Mỗi kết nối service-to-service cần xác minh danh tính workload và quyền cho operation cụ thể.

Các thành phần chính gồm:

- **Workload identity:** danh tính ổn định của service hoặc workload, được cấp và quản lý bởi nền tảng; không chỉ dựa vào IP hay tên DNS.
- **mTLS:** xác thực hai đầu và mã hóa kênh khi phù hợp; kiểm tra certificate chain, subject/SAN, thời hạn, rotation và trust bundle.
- **Access token có audience/scope:** token chỉ dành cho resource server đích và chứa quyền tối thiểu cần thiết; service nhận phải kiểm tra issuer, audience, expiry, scope/role và các claim bắt buộc.
- **Authorization theo operation:** service đích vẫn kiểm tra caller có quyền gọi thao tác cụ thể, không chỉ kiểm tra request đến từ mạng nội bộ.
- **Credential lifecycle:** secret/certificate có rotation, thu hồi, thời hạn ngắn và không hard-code trong source hoặc image.
- **Replay/idempotency:** thao tác có tác dụng phụ cần request ID/idempotency key hoặc nonce/timestamp theo giao thức để xử lý retry và replay.

mTLS bảo đảm kết nối tới một workload có danh tính được tin cậy theo cấu hình TLS; nó không tự chứng minh workload được phép đọc mọi dữ liệu hoặc thực hiện mọi hành động. Tương tự, token hợp lệ cần được giới hạn theo audience, scope và resource. Không chuyển tiếp bearer token của người dùng tới mọi service downstream theo mặc định; chỉ truyền user context khi nghiệp vụ cần và theo cơ chế delegation/token exchange có kiểm soát.

Khi service A gọi service B, B nên xác thực danh tính workload A và kiểm tra quyền trên operation. Nếu B cần biết người dùng cuối, hãy truyền thông tin actor đã xác thực theo một cấu trúc tin cậy, có nguồn và integrity rõ ràng; không tin header tùy ý như `X-User-Id` nếu nó có thể được client gửi trực tiếp hoặc gateway không loại bỏ/ghi đè một cách chắc chắn.

## 6. Response từ service khác cũng là input

Một service không nên coi mọi response nội bộ là dữ liệu an toàn. Service downstream có thể lỗi, trả schema version khác, bị xâm nhập hoặc chuyển tiếp dữ liệu từ người dùng khác. Caller phải giới hạn kích thước response, timeout, content type và validate schema trước khi dùng dữ liệu đó.

Đặc biệt, không đưa thẳng response downstream vào HTML, SQL, shell, file path hoặc log. Nếu service A lấy `displayName` từ service B rồi render trên browser, A vẫn phải đảm bảo output encoding tại template/DOM sink. Nếu B trả URL để A tải nội dung, A cần kiểm tra host, scheme, DNS resolution, redirect và địa chỉ IP theo chính sách chống SSRF; không cho dữ liệu downstream quyết định đích mạng tùy ý.

Với JSON nội bộ, dùng DTO/schema version cụ thể và từ chối subtype/field không hỗ trợ theo chính sách. Với response file, kiểm tra kích thước và định dạng thực tế. Với dữ liệu số, thời gian hoặc trạng thái, kiểm tra miền và invariant trước khi cập nhật domain. Nếu downstream trả lỗi, không phản chiếu raw response, stack trace hoặc header nhạy cảm về client.

Timeout, retry và circuit breaker cần có ngân sách rõ ràng. Retry chỉ áp dụng cho lỗi tạm thời và operation idempotent hoặc có cơ chế idempotency. Retry không giới hạn có thể khuếch đại sự cố; circuit breaker và bulkhead giúp giới hạn tác động giữa các service.

## 7. Egress: kiểm soát dữ liệu khi rời service

Egress là nơi dữ liệu rời khỏi một trust boundary: gọi API đối tác, gửi message, truy vấn database, tạo file, gọi shell hoặc ghi log. Kiểm soát cần dựa trên sink cụ thể:

| Sink/đích | Kiểm soát cần áp dụng |
|---|---|
| SQL/database | Prepared statement, parameter binding, quyền DB tối thiểu, transaction và kiểm soát truy cập theo tenant |
| Shell/process | Không ghép command string; gọi executable đã allowlist với argument tách biệt, timeout và quyền OS tối thiểu |
| Filesystem/object storage | Server-generated object key, canonical path, kiểm tra root containment, quyền lưu trữ và trạng thái quét file |
| HTTP/API ngoài | Host/scheme allowlist, DNS/IP policy, redirect limit, timeout, TLS verification và response size limit |
| Queue/event bus | Schema/version, producer identity, topic permission, message size và xử lý poison message/DLQ |
| Browser/HTML | Response DTO, context-specific output encoding, CSP và security headers |
| Logs/telemetry | Structured logging, redaction, control-character handling, access control và retention |

Không có một hàm escape chung dùng được cho mọi sink. SQL parameter binding bảo vệ giá trị truy vấn nhưng không thay thế allowlist cho tên bảng/cột. Shell argument separation tránh shell parsing nhưng chương trình đích vẫn có thể hiểu một argument là option; dùng allowlist và `--` khi chương trình hỗ trợ. URL encoding không thay thế host allowlist hoặc SSRF protection. HTML encoding không xác thực scheme của `href`.

Đối với HTTP egress, áp dụng egress firewall hoặc proxy policy để hạn chế workload truy cập metadata endpoint, loopback, private network hoặc host không được phép. Nếu ứng dụng nhận URL từ người dùng hoặc downstream, parse URL bằng thư viện chuẩn, allowlist scheme/host, kiểm tra DNS resolution và IP đích, xử lý redirect từng bước và ngăn DNS rebinding theo kiến trúc phù hợp. Không chỉ kiểm tra chuỗi URL bằng regex đơn giản.

## 8. Logging và audit xuyên suốt các lớp

Log là một sink nhận dữ liệu từ mọi lớp. Ghi correlation/request ID, actor đã xác thực, service identity, operation, kết quả và mã lỗi cần thiết. Không log toàn bộ request/response body mặc định. Mật khẩu, access token, cookie, session ID, API key, dữ liệu thanh toán và thông tin cá nhân phải được loại bỏ hoặc che theo chính sách.

Dùng structured logging để dữ liệu không thể tự tạo một dòng log mới hoặc thay đổi cấu trúc record. Encode/escape CR, LF và ký tự điều khiển theo format log; giới hạn độ dài trường và số lượng thuộc tính. Không dùng giá trị tùy ý từ client làm metric label có cardinality cao. Audit trail cho thao tác nhạy cảm cần ghi actor, resource, action, thời điểm và kết quả, đồng thời bảo vệ tính toàn vẹn và quyền truy cập.

Khi chuyển request qua nhiều service, correlation ID giúp nối các trace nhưng không phải credential. Không dùng trace ID để quyết định quyền. Không đưa token vào baggage hoặc span attribute; kiểm tra telemetry exporter để tránh gửi dữ liệu nhạy cảm tới hệ thống quan sát ngoài phạm vi được phép.

## 9. Xử lý lỗi và nguyên tắc fail safely

Mỗi lớp cần trả lỗi có cấu trúc và không tiết lộ chi tiết nội bộ. Gateway có thể trả `413` khi body quá lớn hoặc `429` khi vượt rate limit; API trả lỗi schema/authentication/authorization theo contract; service-to-service trả mã lỗi ổn định và correlation ID; adapter ghi nhận lỗi egress mà không phản chiếu bí mật của hệ thống đích.

Không bỏ qua lỗi validation để “cố xử lý phần còn lại” khi dữ liệu có thể tạo trạng thái sai. Với input không hợp lệ, không tạo tác dụng phụ và không acknowledge message như đã thành công. Với dependency tạm thời, retry có backoff và giới hạn; với schema không hỗ trợ hoặc quyền bị từ chối, chuyển sang xử lý lỗi phù hợp thay vì retry vô hạn.

Thiết kế fail closed cho kiểm tra xác thực, quyền, chữ ký, allowlist và trạng thái quét file. Nếu không thể xác minh danh tính workload, không coi kết nối nội bộ là đủ tin cậy. Nếu không thể kiểm tra file theo chính sách, giữ file ở trạng thái cách ly. Nếu egress policy không xác định được đích an toàn, không gửi request tới đích đó.

## 10. Phân định trách nhiệm và kiểm chứng kiến trúc

Không nên để mọi nhóm giả định một nhóm khác đã làm kiểm soát. Một ma trận RACI đơn giản có thể chỉ ra owner chính:

| Kiểm soát | Accountable owner | Responsible team | Phối hợp |
|---|---|---|---|
| Browser validation, DOM và CSP | Product/frontend owner | Frontend team | Security, API team |
| Edge, TLS, rate/body limits | Platform owner | Gateway/infra team | API owners, SecOps |
| Endpoint schema và authorization | API/service owner | Service team | Security, frontend |
| Workload identity và mTLS | Platform/security owner | Platform team | Service owners |
| Domain invariant và transaction | Domain/service owner | Service team | Product, QA |
| Egress allowlist và sink safety | Service owner | Service/platform team | Security, operations |
| Logging, audit và retention | Data/security owner | Service/SecOps | Privacy, platform |

RACI cần được điều chỉnh theo tổ chức thực tế; tên nhóm trong bảng chỉ là ví dụ. Điều quan trọng là mỗi control có một người chịu trách nhiệm cuối cùng, người thực thi, bằng chứng và quy trình xử lý ngoại lệ.

Kiểm chứng kiến trúc bằng test xuyên lớp, không chỉ test từng thư viện riêng lẻ:

- Gửi request từ browser đã sửa thủ công để chứng minh server không dựa vào client-side validation.
- Thử request không có CSRF token, origin không hợp lệ và CORS origin ngoài allowlist.
- Gửi body quá lớn, header mơ hồ, content type sai, duplicate JSON key và payload lồng sâu qua đúng ingress.
- Thử truy cập resource của tenant khác dù token hợp lệ; xác nhận authorization ở service.
- Gọi service-to-service bằng certificate/token sai audience, scope hoặc workload identity; xác nhận bị từ chối.
- Làm downstream trả schema sai, response lớn, redirect bất thường hoặc timeout; xác nhận caller xử lý an toàn.
- Đưa marker fuzz qua HTML, URL, SQL, shell, file và log sink; xác nhận cấu trúc và tác dụng phụ không bị thay đổi ngoài dự kiến.
- Kiểm tra trace/log không chứa token, cookie, password hoặc raw payload nhạy cảm.
- Kiểm tra retry không tạo giao dịch, event hoặc file trùng khi client/service phát lại request.

Các test phải chạy trong môi trường sandbox với dữ liệu giả và dịch vụ downstream kiểm soát được. Với browser, dùng integration test thật để quan sát DOM và CSP enforcement. Với service-to-service, kiểm tra cả policy mạng, TLS identity và quyền ở ứng dụng. Với egress, thay đích thật bằng mock server hoặc executable test để không tạo tác dụng phụ ngoài dự kiến.

## Checklist kiến trúc browser → API → service

- [ ] Browser coi mọi dữ liệu client là không tin cậy; client validation chỉ phục vụ UX.
- [ ] CSRF được xử lý cho luồng cookie; CORS chỉ mở origin cần thiết và không bị xem là authorization.
- [ ] HTML/DOM output được encode theo context; CSP và security headers được áp dụng.
- [ ] Gateway giới hạn body/header/time/rate, chuẩn hóa request và chỉ tin forwarded headers từ proxy xác thực.
- [ ] API xác thực caller, kiểm tra quyền trên resource/tenant, parse vào DTO và validate schema.
- [ ] Service thực thi invariant, idempotency và transaction trước khi tạo tác dụng phụ.
- [ ] Service-to-service dùng workload identity, mTLS và token audience/scope tối thiểu.
- [ ] Response downstream được xem là input; schema, size, timeout và semantics được kiểm tra.
- [ ] Egress kiểm soát host, URL, SQL, shell, file, queue và log theo đúng sink.
- [ ] Logs/audit được redaction, structured, giới hạn quyền và có retention rõ.
- [ ] Có integration test xuyên lớp, negative test và bằng chứng owner cho từng control.
- [ ] Ngoại lệ có owner, lý do, phạm vi, thời hạn và bằng chứng khắc phục.

Kiến trúc an toàn hình thành từ nhiều điểm kiểm soát có trách nhiệm rõ ràng. Browser giảm lỗi hiển thị và request giả mạo; gateway giới hạn giao thức và tài nguyên; API xác minh danh tính, contract và quyền; service giữ invariant nghiệp vụ; kết nối service-to-service xác minh workload; egress bảo vệ từng sink. Khi mỗi lớp kiểm tra dữ liệu theo vai trò của nó và không giả định lớp trước đã làm thay, dữ liệu không tin cậy khó vượt qua ranh giới để tạo injection, XSS, truy cập trái phép hoặc rò rỉ thông tin.
