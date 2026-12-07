# Đánh giá khả năng phân tích dữ liệu, xác thực và độ bao phủ endpoint

Khi chọn một công cụ kiểm thử bảo mật, câu hỏi không chỉ là **“Có phát hiện SQL injection, XSS hay cấu hình sai không?”**. Một công cụ có thể nhận diện tốt các luồng dữ liệu trong mã nguồn nhưng không quan sát được ứng dụng đang chạy; một công cụ khác có thể phân tích chi tiết HTTP request/response nhưng chỉ quét được trang đăng nhập vì chưa cấu hình phiên; một công cụ nhập được toàn bộ OpenAPI spec nhưng không có bằng chứng đã **gửi request thành công với đúng role, tenant và trạng thái nghiệp vụ**.

Vì vậy, khi đánh giá **Semgrep, CodeQL, OWASP ZAP** hoặc một công cụ SAST/DAST bất kỳ, cần kiểm ba nhóm năng lực có quan hệ nhưng không đồng nhất:

1. **Phân tích dữ liệu:** công cụ hiểu **nguồn dữ liệu, phép biến đổi, chỗ sử dụng nguy hiểm, kiểu payload, response và bằng chứng** tới mức nào?
2. **Xác thực và duy trì trạng thái:** công cụ có thể thiết lập, nhận biết, làm mới **session/token/identity** và quét đúng phần ứng dụng yêu cầu quyền không?
3. **Độ bao phủ endpoint:** bao nhiêu **route × method × role × trạng thái × kiểu dữ liệu** trong phạm vi đã được tiếp cận và kiểm thực sự, chứ không chỉ xuất hiện trong danh sách URL?

Bài thuộc chương **Lựa chọn công cụ** của mô-đun **DEVSECOPS_SAST_DAST**. Theo mục tiêu mô-đun, người học cần phân biệt **SAST** (Semgrep, CodeQL) với **DAST** (ZAP), chọn kỹ thuật phát hiện lỗ hổng trong mã nguồn lẫn ứng dụng đang chạy, đọc và xác minh kết quả, xử lý false positive và đưa các phép kiểm vào CI/CD. Bài cung cấp khung đánh giá, phòng lab, ma trận điểm, quy trình chứng minh khả năng thực tế và quyết định có thể kiểm toán; không coi một bảng so sánh tĩnh là đủ để mua hoặc triển khai công cụ.

**Mục tiêu học tập:** Sau bài này, bạn có thể xác định dữ liệu và giao thức mà một công cụ thực sự hiểu; phân biệt dataflow SAST với payload/response analysis DAST; thiết kế kiểm thử xác thực đa role/tenant; lập inventory endpoint và đo độ bao phủ thực có mẫu số rõ ràng; phân loại **discovered, imported, exercised, validated**; chạy một đợt proof-of-concept (PoC) có ground truth; đánh giá sai lệch, hiệu suất và quản trị dữ liệu; đưa công cụ phù hợp vào quality gates CI/CD.

> **Phạm vi an toàn:** Chỉ thử trong repository, ứng dụng, tài khoản và môi trường được phép; dùng dữ liệu giả, role/tenant A/B và endpoint thử nghiệm. Không brute-force đăng nhập, không dò ID khách hàng thật, không quét production hoặc hệ thống ngoài allowlist, không lưu token thật vào báo cáo. Active DAST cần phê duyệt về đường dẫn, request rate, tác động và rollback.

## 1. Phân biệt công cụ theo lớp thông tin chúng nhìn thấy

~~~mermaid
flowchart LR
    SRC["Source code / build / dependencies"] --> SAST["SAST Semgrep / CodeQL"]
    SAST --> STATIC["Patterns, dataflow, taint, unsafe APIs"]
    RUNTIME["App + gateway + DB + identity provider"] --> DAST["DAST ZAP / scripted security tests"]
    DAST --> DYNAMIC["Requests, responses, session state, side effects"]
    STATIC --> TRIAGE["Unified triage + coverage + risk"]
    DYNAMIC --> TRIAGE
    TRIAGE --> CI["CI/CD quality gate + remediation"]
~~~

| Câu hỏi | Semgrep / CodeQL kiểu SAST | ZAP kiểu DAST |
|---|---|---|
| Mã nguồn nhận input từ đâu? | Phân tích source definitions/dataflow theo rule/query | Quan sát parameter/field trong request đi qua proxy |
| Input đến SQL/HTML/HTTP client sink? | Có thể mô hình hóa source→sink và guard | Có thể test hành vi, không nhìn toàn bộ code path |
| Ứng dụng có dùng role/tenant guard đúng? | Có thể tìm pattern/missing checks nhưng khó hiểu đầy đủ business policy | Có thể kiểm bằng identity và resource fixtures |
| Cookie/headers được trả trong production-like HTTP? | Có thể đọc code/config, chưa chắc thấy edge behavior | Quan sát response cuối tại target được quét |
| Auth session tự hết hạn và re-login? | Không phải chức năng runtime của SAST | Cần ZAP Context/auth verification/session management |
| Có route ẩn chỉ xuất hiện khi role admin? | Phụ thuộc source/inventory analysis | Cần crawler/import và identity đúng |
| Độ bao phủ source file? | Có thể đo supported scanned files/queries | Không tương ứng trực tiếp |
| Độ bao phủ route-method-role? | Có thể inventory từ code nhưng không chứng minh runtime test | Đo từ traffic và kết quả kiểm thử có chứng cứ |
| False positive từ business flow? | Cần source review/test scenario | Cần fixture, oracle và side-effect check |

**Không bắt một công cụ làm công việc không thuộc thiết kế của nó.** SAST không có “login session” theo cách scanner HTTP dùng; DAST không tự có dataflow toàn chương trình. Một quyết định chọn công cụ tốt thường là **một tổ hợp có trách nhiệm rõ ràng**, không là một sản phẩm đơn lẻ được gọi “bảo vệ toàn diện”.

## 2. Định nghĩa ba chiều đánh giá để tránh so sánh sai

### 2.1. Năng lực phân tích dữ liệu

Trong SAST, “dữ liệu” thường là **giá trị chảy qua chương trình**: HTTP input, deserialized object, DB rows, messages, biến được biến đổi và sink. Trong DAST, “dữ liệu” thường là **HTTP messages, payload formats, response bodies/headers, DOM state, status và dấu hiệu tương tác ngoài băng**. Trong cả hai, cần biết công cụ có thực sự **hiểu semantics** hay chỉ ghi nhận chuỗi ký tự.

### 2.2. Năng lực xác thực

Đây là khả năng **đạt trạng thái đăng nhập đúng và duy trì** trong suốt các request được phép. Cần phân biệt:

- **Login success**: một lần xác thực thành công.
- **Session continuity**: các request tiếp theo vẫn thuộc đúng user.
- **Auth verification**: công cụ nhận ra đã logout, token hết hạn hoặc role sai.
- **Re-authentication/refresh**: công cụ hoặc harness làm mới đúng flow khi được phép.
- **Role/tenant switching**: phân tách trạng thái A/B, không lẫn cookie/token.
- **Authorization testing**: ứng dụng từ chối đúng hành vi trái quyền; **không tự suy ra từ việc scanner đã login**.

### 2.3. Độ bao phủ endpoint

**Endpoint** không chỉ là một chuỗi URL. API có thể có:

~~~text
GET    /api/v1/invoices/{id}
POST   /api/v1/invoices
PATCH  /api/v1/invoices/{id}
DELETE /api/v1/invoices/{id}
~~~

Chúng là bốn **route-method operations** khác nhau. Một GET được scanner ghé qua không chứng minh PATCH/DELETE hoặc quyền editor/admin đã được kiểm. Với GraphQL, nhiều operations đi qua **một URL** nhưng có selection sets/resolvers khác; với WebSocket, handshake không bao phủ messages.

### 2.4. Ba cấp “có thể”

| Cấp năng lực | Ý nghĩa | Bằng chứng nên có |
|---|---|---|
| **Documented** | Vendor/tài liệu nói công cụ hỗ trợ | Đúng phiên bản/add-on/license |
| **Configured** | Cài đặt tính năng, scope, authentication và job | Config commit, test run ID |
| **Verified in target** | Tính năng hoạt động trên app và role cụ thể | Traffic, assertions, reports, logs đã làm sạch |

**Không cho điểm tối đa chỉ vì tài liệu ghi “supports OAuth” hay “supports OpenAPI”.** Phải xem flow, provider, add-on, browser và chính sách hiện hành có phù hợp ứng dụng.

## 3. Khung yêu cầu đầu vào trước khi chấm công cụ

Nếu không ghi mục tiêu, hai nhóm có thể chấm ngược nhau mà đều có lý: team Java API coi dataflow và OAuth là ưu tiên; team frontend SPA coi browser crawling và DOM là ưu tiên.

**Bảng yêu cầu mẫu:**

| Nhóm | Câu hỏi đầu vào | Ví dụ |
|---|---|---|
| Kiến trúc | Monolith, microservices, SPA, API-first, event-driven? | Spring API + Vue SPA |
| Ngôn ngữ | Java/Kotlin, JS/TS, Python, Go và phiên bản? | Java 21, TypeScript |
| Deploy | Gateway, service mesh, WAF, CDN, preview/staging? | Kubernetes staging |
| Identity | Cookie/session, OAuth/OIDC, API key, mTLS, MFA? | OIDC + bearer JWT |
| Data | JSON, form, XML, file, GraphQL, protobuf? | JSON + multipart |
| Bề mặt | REST endpoints, jobs, admin route, WebSocket? | 18 route-method operations |
| Tác động | PII, payment, tenant isolation, secrets? | Invoices có dữ liệu tenant |
| Khối lượng | Số repos, PR/ngày, target size, scan budget? | 20 PR/ngày |
| Chế độ | Passive, active, manual, API import? | Passive PR, active staging |
| Quyền | Có được làm thay đổi state, gửi callback? | Chỉ fixture write |
| Tuân thủ | Vị trí lưu report, SSO, audit, retention? | Internal artifact store |
| Ngân sách | License, runners, cloud, vận hành? | Theo ngân sách dự án |

Kết quả đầu ra phải có **must-have requirements** và **nice-to-have requirements**, không chỉ danh sách công cụ.

### 3.1. Hard gates trước weighted scoring

Ví dụ chính sách bắt buộc:

- Tool chạy được trong môi trường CI hoặc mô hình vận hành được phê duyệt.
- Không buộc gửi mã nguồn/PII/tokens ra dịch vụ ngoài không được phép.
- Hỗ trợ các ngôn ngữ hoặc protocol quan trọng **ở phiên bản đang dùng**.
- Có cách giới hạn scope và credentials đủ an toàn.
- Có artifact/evidence đủ để review, không chỉ summary count.
- Có scanner-health signal để phân biệt **0 alert** với **scan lỗi**.
- Có owner vận hành, patch/update và chính sách loại trừ được review.
- Nếu DAST target chứa chức năng ghi, có phương án test data, guard và rollback.

Một công cụ **vi phạm hard gate không nên được “bù điểm”** bằng UI đẹp hoặc nhiều rules hơn.

## 4. Phân tích dữ liệu trong SAST: source, propagation, sanitizer, sink

Tưởng tượng API nhận **orderCode** từ query parameter:

~~~mermaid
flowchart LR
    INPUT["HTTP query code"] --> CTRL["Controller"]
    CTRL --> SERVICE["Service normalize"]
    SERVICE --> SQL["Dynamic SQL string"]
    SERVICE --> SAFE["PreparedStatement bind value"]
    SQL --> BAD["Potential SQL injection"]
    SAFE --> OK["Value treated as data"]
~~~

Một rule SAST có thể tìm raw SQL concat, nhưng độ chính xác phụ thuộc mô hình:

- **Sources:** request params, body, headers, uploads, message queue, DB-persisted untrusted data.
- **Propagation:** assignment, concatenation, object fields, helper return values, collection/map.
- **Sanitizers/barriers:** parameter binding cho SQL values, context-aware encoding cho HTML, URL destination allowlist cho SSRF khi được mô hình đúng.
- **Sinks:** SQL execution, command execution, dynamic template render, filesystem path, HTTP client, deserialization.
- **Context:** permissions, feature flags, branch conditions, build/deployment reachability.

**Không gắn nhãn mọi hàm tên validate() là sanitizer.** Validation mã đơn bằng regex có thể hữu ích về domain nhưng không thay parameterization.

### 4.1. Semgrep: pattern matching và taint mode

Semgrep hỗ trợ rules theo patterns; **taint mode** dùng các mô tả như **pattern-sources, pattern-propagators, pattern-sanitizers, pattern-sinks** tùy rule. Một rule syntactic có thể nhanh và hữu ích nhưng không hiểu hết wrapper/custom APIs; taint mode có thể tìm flows sâu hơn nhưng cũng tùy dữ liệu và mô hình.

Ví dụ khái niệm về lỗi:

~~~java
String code = request.getParameter("code");

String unsafeSql =
    "SELECT id FROM orders WHERE code = '" + code + "'";

jdbcTemplate.queryForList(unsafeSql);
~~~

Bản an toàn với value binding:

~~~java
String sql = "SELECT id FROM orders WHERE code = ?";

jdbcTemplate.queryForList(sql, Long.class, code);
~~~

**Cách đánh giá Semgrep:** không chỉ đếm finding SQLi, mà kiểm rule có báo unsafeSql, có **không báo sai** trường hợp bind, có bỏ sót dòng query qua helper và có test rule khi sửa custom source/sink không.

### 4.2. CodeQL: dataflow, taint và path queries

CodeQL có thư viện phân tích dataflow/taint tùy ngôn ngữ; với Java/Kotlin, có local/global flows, sources, sinks và có thể dựng **path queries**. Một path giúp reviewer biết:

~~~text
HTTP request parameter
  -> controller.search(code)
  -> service.find(code)
  -> query string concatenation
  -> SQL execution sink
~~~

**Path không tự là runtime proof.** Nó là đường có thể xảy ra theo mô hình tĩnh; cần kiểm guards, wrappers, build và reachability. Global flow có thể kém chính xác hơn local flow hoặc tốn tài nguyên hơn; đổi precision/performance là quyết định có ý thức.

### 4.3. So khả năng phân tích source đối với cùng fixture

| Tiêu chí | Bài đo với Semgrep | Bài đo với CodeQL |
|---|---|---|
| Nhận diện source HTTP | Pattern/taint source tùy ruleset | Flow source trong query library |
| Theo helper method | Tùy phiên bản/mode/rule models | Query/dataflow library tùy ngôn ngữ |
| Chỉ rõ source→sink path | Tùy rule/config/output | Có trong path-problem queries |
| Hiểu custom sanitizer | Phải model/test | Phải model/test barrier/sanitizer |
| Nhận diện code test-only | Tùy path exclusions và review | Tùy database/extraction và review |
| Tìm toàn business authz | Không mặc định | Không mặc định |
| Phân tích HTTP response cuối | Không trực tiếp | Không trực tiếp |
| Tích hợp CI/SARIF | Khả năng xuất report tùy edition/flow | Hỗ trợ SARIF theo CodeQL CLI/platform |

**Không kết luận “tool A luôn mạnh hơn tool B” từ bảng này.** Cần thử trên source language/framework và fixture tương ứng, vì ruleset, phiên bản, edition và cấu hình quyết định năng lực thật.

## 5. Phân tích dữ liệu trong DAST: vị trí input và tín hiệu response

Với ZAP, dữ liệu đầu vào đi qua HTTP(S) proxy hoặc request generator. Nên đánh giá công cụ có nhận diện và gửi được các vị trí sau:

| Vị trí dữ liệu | Ví dụ | Điều phải kiểm |
|---|---|---|
| Path parameter | /orders/{id} | Encoding, path normalization, owner |
| Query string | ?search=...&page=... | Repeated params, types, encoding |
| Form URL-encoded | username, password, csrfToken | Session, hidden fields, anti-CSRF |
| JSON body | nested object, arrays, boolean, null | Payload mutation và schema awareness |
| XML body | attributes, text, namespaces | Parser behavior, XXE protections |
| Multipart | file, filename, extra fields | Size, type, upload state |
| HTTP headers | Origin, Referer, X-Forwarded-For | Trust proxy, auth headers, cache |
| Cookies | session, SameSite, HttpOnly, Secure | Browser behavior and session |
| Response status/headers | 401/403/404, CSP, CORS | Gateway and app differences |
| Response JSON/HTML | error, PII, reflective marker | Context-sensitive evidence |
| Redirect Location | external domain, token | Redirect safety, scope |
| WebSocket message | event payload after handshake | Add-on/protocol support |
| GraphQL operation | variables, resolver arguments | Schema/query/field semantics |
| Async callback | webhook or OAST sink | Source attribution and allowlist |

Không chỉ hỏi “có parser JSON không” mà phải gửi **JSON nested/arrays** vào đúng endpoint, quan sát request đã được phép xử lý, response và tác động. Một passive alert có thể nhận diện **cookie thiếu Secure**, nhưng không chứng minh **BOLA** nếu không có hai tài khoản khác tenant.

### 5.1. Định nghĩa data understanding qua ba mức

1. **Capture:** có thấy/ghi được request/response hoặc source code position?
2. **Parse and model:** có xác định được field, type, nested structure và propagation?
3. **Security assertion:** có kiểm được expected vs observed và side effects theo chính sách?

Một tool chỉ capture raw bytes chưa tự đạt mức 3. Với BOLA, assertion phải dựa vào dữ liệu thuộc tenant A/B và quyền thực tế, không chỉ status code.

### 5.2. Kết hợp DAST với integration security tests

DAST thường tốt để tìm headers/cookies/information disclosure và một số runtime injection patterns. Các trường hợp **authorization theo đối tượng, transaction consistency, business state** cần test có oracle rõ, đôi khi phù hợp **JUnit/Postman/Newman/REST-assured/Playwright** hơn một ZAP passive rule. Khi chọn công cụ, đánh giá khả năng **phối hợp với test harness** chứ không ép mọi security check thành ZAP alert.

## 6. Hỗ trợ định dạng và giao thức: không đồng nghĩa mặc định quét được

| Bề mặt | Câu hỏi thử nghiệm | Semgrep/CodeQL | ZAP và bộ mở rộng |
|---|---|---|---|
| REST/JSON | Taint từ field body và HTTP statuses | Models framework và sinks | Proxy/parser, import OpenAPI, scanner |
| HTML/Form | DOM context, CSRF fields, cookies | Template/API sinks | Traditional spider, browser-based auth |
| SPA/JS | Client routes, DOM XSS, token handling | JS/TS static rules | Browser/AJAX/Client Spider và add-ons |
| GraphQL | Queries/mutations, variable/resolver fields | Server/client code flows | GraphQL import/schema support; test operations |
| XML/SOAP | XML parser, XXE, namespaces | Parser config/data flows | HTTP/XML parsing và tests khi hỗ trợ |
| Multipart/upload | File name/path/content validation | Upload handler flows | HTTP request capture/mutation theo khả năng |
| WebSocket | Message authorization after upgrade | Handler code paths | WebSocket add-on/capture hỗ trợ theo version |
| gRPC/protobuf | Service/method/schema, trailer status | Server handler code analysis | Cần add-on/tool chuyên biệt và protocol-aware tests |
| SSE/streaming | Long-running responses | Runtime code paths | Traditional spider không đủ |
| Async queue | Worker reads messages | SAST trong worker | DAST bổ sung queue fixture/harness |
| OAuth/OIDC | Code verifier, redirect, token validation | SDK/config patterns | Session/auth setup, identity stub/browser |
| Mobile native | Local storage, certificate pinning, backend API | Nguồn app nếu hỗ trợ | Proxy có giới hạn TLS pinning, traffic |
| API behind mTLS | Certificate exchange | Config/code review | Scanner cần client certificate/approved proxy |
| File/CSV export | Formula injection, PII leakage | Export sinks | Download and downstream file verification |

**Cần ghi rõ năng lực thuộc core, add-on, bản thương mại, script tự viết hay test harness**, và kiểm phiên bản. Không dùng chữ “hỗ trợ GraphQL” để suy tự động bao phủ **mọi field-level authorization**.

## 7. Transformation và canonicalization: nguồn false positive/negative

Input đi qua nhiều lớp:

~~~text
Client JSON / query / cookie
  -> CDN/WAF
  -> API gateway path rewriting
  -> authentication filter
  -> JSON/XML deserializer
  -> business validation/normalization
  -> repository/SQL or HTTP client
~~~

Cùng một giá trị có thể thay đổi qua **URL decode, case normalization, Unicode, trimming, duplicate parameter handling, JSON parser, framework bind hoặc template escaping**. Một rule DAST gửi chuỗi test nhưng response không thay đổi có thể vì input đã bị WAF chặn, chứ không phải sink an toàn.

### 7.1. Mẫu đánh giá các biến thể dữ liệu vô hại

| Case | Dữ liệu thử | Mục đích |
|---|---|---|
| D1 | Tên có dấu nháy đơn **O'Reilly** | Literal SQL binding và error hygiene |
| D2 | Unicode có dấu và ký tự kết hợp | Encoding/normalization consistency |
| D3 | JSON nested/array với giá trị hợp schema | Parser và data mapping |
| D4 | Một field không mong đợi | Mass assignment policy |
| D5 | Header Origin từ domain thử nghiệm | CORS contract |
| D6 | Query key lặp hai lần | Duplicate parameter semantics |
| D7 | Trang 2 của pagination | Discoverability và state |
| D8 | Empty/null/missing distinct values | Validation vs business logic |
| D9 | Form CSRF token hợp lệ/hết hạn | Session and token refresh |
| D10 | File mẫu an toàn dưới size limit | Multipart validation |
| D11 | GraphQL variable typed vs invalid | Schema handling |
| D12 | Token hết hạn trong sandbox | Re-auth and error handling |

Chỉ gửi vào route/identity được cấp quyền; không cần payload phá dữ liệu thật. **Một test DAST có 0 alerts ở D3** không chứng minh scanner đã hiểu schema nested; kiểm history/field coverage và expected response.

## 8. Bảo vệ dữ liệu khi công cụ phân tích

Các công cụ bảo mật thường chạm tới chính dữ liệu nhạy cảm nhất: code chưa công bố, cấu hình nội bộ, cookies, Authorization headers, PII trong response, screenshots, stack traces và vulnerability evidence.

**Bảng kiểm privacy/security của dữ liệu:**

| Khía cạnh | Câu hỏi lựa chọn |
|---|---|
| Data residency | Source/report đi tới SaaS hay được giữ self-hosted? |
| Credential handling | Token test được nạp qua secret store? Có xuất vào log? |
| Report access | Ai đọc raw HTTP, code flow, screenshots? |
| Artifact retention | Bao lâu và có xóa/thu hồi được? |
| Encryption | In transit/at rest theo policy? |
| Multitenancy | Projects và người dùng có tách ACL? |
| Logging | Có debug logs ghi request body/JWT không? |
| Sanitization | Có mask secrets/PII trước export/SARIF/ticket? |
| AI/automation | Findings/input từ app có được coi là dữ liệu chưa tin? |
| Destructive actions | Scanner có thể gọi delete/update/payment không? |
| Audit | Ai bật active scan, thay scope, suppress hoặc đóng alert? |

**Scanner result là dữ liệu không đáng tin:** HTTP response hoặc code comment có thể chứa chuỗi chỉ dẫn độc hại. Không thực thi shell command từ finding, không tự mở URL từ untrusted report, không đưa tokens cho công cụ ngoài quyền và không auto-close finding chỉ vì lời giải thích của AI.

## 9. Khả năng xác thực: không chỉ có một request đăng nhập thành công

Một công cụ DAST có thể đạt trang /login và gửi đúng username/password nhưng sau đó không giữ cookie, không gửi CSRF token, không nhận biết logout hoặc chuyển session user B thành user A. Khi đó report có thể chứa hàng chục URL nhưng toàn bộ private endpoints trả 401/302.

**Nên đánh giá năm hành vi độc lập:**

1. **Initial authentication:** thực hiện flow login trong môi trường giả.
2. **Session management:** gửi lại cookie/header và cập nhật token/correlation đúng.
3. **Authentication verification:** nhận ra đang logged in hay logged out.
4. **Re-authentication:** login lại/refresh khi session hết hạn, đúng chính sách.
5. **Isolation:** user/tenant/session A và B không trộn lẫn, cookies không bị copy chéo.

### 9.1. Các dạng xác thực phổ biến

| Cách xác thực | Test tối thiểu | Khó khăn cho scanner |
|---|---|---|
| Anonymous/public | Có route thật và response đúng | Đừng coi 401 ngoài scope là public content |
| Session cookie + form | Login, Set-Cookie, CSRF, renew | SPA redirect, SameSite, token rotate |
| JSON login | POST JSON, access/refresh token | Parse JSON token và header injection |
| Bearer JWT/API token | Token hợp lệ, hết hạn, scope | Refresh, audience/issuer, token life |
| OAuth 2.0/OIDC browser login | Redirect, state, PKCE, session | Browser automation, test realm, MFA |
| API key | Header hoặc query theo contract | Không log key, không nhầm service-to-service |
| mTLS | Client certificate, TLS handshake | Proxy trust/cert management |
| HTTP Basic/NTLM | Challenge/credentials | Account lockout và credential storage |
| MFA/WebAuthn | Multi-step, challenge, device binding | Không vượt/bỏ qua MFA; dùng test provider |
| Signed request/HMAC | Timestamp, body canonicalization, signature | Request mutation có thể làm hỏng chữ ký |

Năng lực tự động hóa cần kiểm **đúng protocol/flow đang được ứng dụng sử dụng**, không chỉ tick “OAuth supported” trong bảng tính.

### 9.2. Authentication không tự là authorization

Nếu ZAP đăng nhập thành viewer-A và đọc được invoice-A, điều đó chỉ chứng minh phiên A truy cập tài nguyên A. Nó không nói gì về:

- A có đọc được invoice-B trái quyền hay không.
- A có PATCH/DELETE ngoài role không.
- Admin-A có xem dữ liệu tenant-B khi không được grant không.
- Phân quyền field-level trong JSON/GraphQL có đúng không.
- Một lỗi 403 có thực sự ngăn DB/queue side effects không.

Các trường hợp này cần **test oracle và fixture owner** để xác minh authorization, không chỉ cấu hình login.

## 10. ZAP: Context, Authentication Method, Session Management, Users và Verification

ZAP tổ chức việc quét có xác thực qua các khái niệm liên quan:

~~~mermaid
flowchart TD
    C["Context: allowed URLs and scope"] --> A["Authentication Method"]
    C --> S["Session Management"]
    C --> U["Users: viewer-A, viewer-B, editor-A"]
    A --> L["Login / authenticated session"]
    S --> L
    U --> L
    L --> V["Verification: logged-in/out indicators"]
    V --> R{"Session still authenticated?"}
    R -- "No" --> RE["Re-authenticate if configured"]
    R -- "Yes" --> Q["User-scoped HTTP requests"]
    RE --> Q
    Q --> E["Observed endpoints and evidence"]
~~~

- **Context:** định nghĩa URLs/path thuộc bài test, không thay firewall/egress restrictions.
- **Authentication Method:** cách đăng nhập; ZAP có nhiều phương thức, gồm manual, form, JSON, browser/client-script và những cơ chế từ add-on theo phiên bản.
- **Session Management:** cách giữ phiên qua HTTP requests.
- **Users:** đại diện những test identities, thường gắn với credentials riêng.
- **Verification:** nhận biết phản hồi khi đang hoặc không còn xác thực, giúp scanner tái đăng nhập phù hợp.
- **Automation Framework:** chạy plan với context/user/auth settings; phải kiểm các job có thật sự sử dụng user đã định nghĩa không.

Tài liệu ZAP khuyến nghị **thử auth trên desktop GUI/Authentication Tester** trước khi chuyển sang Automation Framework; môi trường và flow thực tế quyết định khả năng hoạt động. ZAP còn có Authentication Helper, Authentication Statistics và report để hỗ trợ chẩn đoán. **Không suy ra auth hoạt động từ việc cấu hình đã parse thành công.**

### 10.1. Một thử nghiệm auth có thể kiểm chứng

~~~text
Given:
  isolated staging, fake users A/B, verified resource A1/B1

Before scan:
  login user-A -> response /api/me says user-A and tenant-A
  login user-B -> response /api/me says user-B and tenant-B

While scan:
  requests from A retain A cookies/token
  requests from B retain B cookies/token
  authenticated endpoint requests return appropriate non-401 results

After test:
  A cannot read B1
  B cannot read A1
  no session crossing or role contamination
~~~

Một công cụ đạt tiêu chí khi có **HTTP traces và positive controls hợp lệ**, không chỉ ảnh chụp dialog đã nhập username.

### 10.2. Người dùng ZAP và quyền chạy request

Trong ZAP, một Context có thể chứa nhiều Users; **spider/requestor/active scan jobs** cần được cấu hình dùng đúng user nếu muốn request có session đó. Nếu chỉ tạo user mà job vẫn scan anonymous, kết quả không bao phủ private routes.

### 10.3. Manual authentication có giới hạn

Nếu bạn tự login trong browser proxied qua ZAP, việc thu traffic có thể có session thật, nhưng **manual authentication** không tự bảo đảm scanner có thể re-login khi session hết hạn. Khi đánh giá một đợt scan dài, cần xác minh **session continuity**, không gắn điểm “automated auth supported” chỉ vì đã login được một lần.

## 11. Test matrix để chấm xác thực thực tế

Có thể thiết kế bộ test an toàn với hai tài khoản **A1/B1**, một role **admin-A**, một role **viewer-A**, và tài nguyên được tạo trước.

| ID | Điều kiện | Kết quả cần chứng minh |
|---|---|---|
| AUTH-01 | Login đúng thông tin test user A | Identity xác nhận A |
| AUTH-02 | Login sai password test | Bị từ chối, không lộ account theo policy |
| AUTH-03 | Access /me khi token còn hiệu lực | Đúng A, không B |
| AUTH-04 | Session hết hạn trong lab | Scanner phát hiện expired/unauthenticated |
| AUTH-05 | Re-login qua flow đã cấu hình | Tiếp tục test A, không đổi quyền |
| AUTH-06 | Logout rồi truy cập protected route | Bị từ chối |
| AUTH-07 | Login A và B trong hai contexts/identities | Không trộn cookies |
| AUTH-08 | A đọc resource A | Positive baseline |
| AUTH-09 | B đọc resource B | Positive baseline |
| AUTH-10 | A đọc resource B | Denied theo object policy |
| AUTH-11 | Viewer-A thử admin route | 403/404, không có side effect |
| AUTH-12 | API key test không có scope yêu cầu | Không nâng quyền |
| AUTH-13 | CSRF token thiếu/sai cho mutation cookie-based | Thất bại đúng policy |
| AUTH-14 | Refresh token đã revoke | Không được cấp access token mới |
| AUTH-15 | OAuth/OIDC test realm redirect và state | Flow hợp lệ trong scope |
| AUTH-16 | Token A có audience/issuer sai | Bị từ chối |
| AUTH-17 | mTLS client certificate test sai | TLS auth thất bại nếu yêu cầu |
| AUTH-18 | Scanner gặp 302 tới production SSO | Dừng/không follow ngoài scope |
| AUTH-19 | Lần đầu ZAP request 401 vì chưa config | Mark AUTH_INCOMPLETE, không PASS |
| AUTH-20 | Auth diagnostics lưu request body | Redact tokens, bảo vệ evidence |

**Khi chấm công cụ, ghi từng case là PASS/FAIL/INCOMPLETE/NOT_APPLICABLE**. Với **MFA/WebAuthn**, không tắt MFA trên production để làm scanner hoạt động. Dùng test IdP/realm hoặc kịch bản manual được phê duyệt, và ghi giới hạn automation.

### 11.1. Thử re-auth đúng cách

Một test có thể dùng token test TTL ngắn, đợi hết hạn ở sandbox và quan sát scanner:

~~~text
t0: login user-A success
t1: GET /api/me -> 200 user-A
t2: token expires under controlled test clock
t3: GET /api/me -> 401 or auth-specific redirect
t4: auth handler performs allowed login/refresh
t5: GET /api/me -> 200 user-A
~~~

Nếu tool im lặng chuyển từ A sang unauthenticated mode rồi vẫn xuất báo cáo “scan complete”, phải ghi **AUTH_COVERAGE_FAILURE**. Nếu token refresh thất bại do test realm unavailable, phân loại **INCOMPLETE** thay vì một lỗ hổng ở ứng dụng.

## 12. OAuth/OIDC, browser-based login, CSRF và những tình huống khó

### 12.1. OAuth/OIDC là nhiều luồng, không phải một checkbox

Ứng dụng có thể dùng OIDC authorization code + PKCE, cookie session, API bearer token, backchannel token exchange hoặc mTLS giữa services. Tính năng “OAuth2” ở một tool không đồng nghĩa mọi flow đều tự động hóa được. Cần kiểm:

- Đúng **issuer/audience/client ID** của test identity provider.
- Redirect URI chỉ trỏ về test/preview domain được phép.
- **state/nonce/PKCE** theo flow thực tế.
- Code/token không xuất hiện trong log/reports.
- Được phép dùng browser/headless browser với login flow đó.
- Session login thực sự tương ứng identity fixture và đúng role.
- Khi refresh/logout/revoke, scanner biết trạng thái mới.
- Không follow cross-domain đến production IDP ngoài scope.

Một số OAuth flows và chính sách của IdP khó chạy đầu-cuối tự động; có thể test phần backend API bằng **token test do harness cấp**, đồng thời chạy kiểm riêng ở browser OIDC flow. Ghi rõ **phần được bao phủ** thay vì xem nó là một auth end-to-end scan.

### 12.2. CSRF token và session cookie

Nếu ứng dụng dùng cookie-authenticated POST/PATCH, tool cần hiểu **CSRF hidden field/header**, rotate token và SameSite/Origin semantics. Không tắt CSRF để làm DAST “qua” rồi kết luận hệ thống thật an toàn. Nếu test chủ ý bỏ CSRF token, kỳ vọng **từ chối đúng và không side effect**.

### 12.3. Captcha, MFA, rate limiting và lockout

Quy trình auth có thể giới hạn tự động hóa vì anti-bot/MFA. Đánh giá công cụ theo khả năng **làm việc với test identity realm đã duyệt**; không brute-force, không bypass xác thực hay tăng request rate để đè rate limit. Nếu chỉ có manual validation cho một flow, ghi phương thức **manual-assisted** và chi phí vận hành trong scorecard.

### 12.4. mTLS và certificate pinning

Với client certificate hoặc ứng dụng mobile có TLS pinning, một HTTP proxy có thể không quan sát được traffic nếu không có cấu hình test hợp lệ. Khi được quyền, dùng **test certificate/test build** và trust stores đúng; nếu không, lựa chọn thêm integration/protocol-specific tests thay vì yêu cầu ZAP phá cơ chế production.

### 12.5. Authentication có thể bị xử lý ở gateway

Một request vào API qua gateway có thể bị chặn 401/403 **trước** application controller. Nếu scan trực tiếp localhost service nhưng production đi qua gateway, báo cáo có thể bỏ lỡ cookie/header/access control của edge. Hãy xác định **test boundary**: app direct, preview ingress hay public staging ingress; lựa chọn phù hợp yêu cầu bảo mật.

## 13. Ma trận quyền và trạng thái: độ bao phủ có nhiều chiều

Một endpoint có thể hoạt động khác nhau theo:

~~~text
Route template
  × HTTP method
  × identity (anonymous, viewer, editor, admin, service)
  × tenant/resource ownership (own, other, nonexistent)
  × business state (draft, paid, archived, revoked)
  × input class (valid, malformed, boundary)
  × environment and feature flag
~~~

Tích Cartesian đầy đủ có thể quá lớn; cần **risk-based test design**. Tuy vậy, giảm số ca phải là quyết định rõ ràng, không suy “URL đã ghé một lần” thành “mọi quyền đều đã kiểm”.

### 13.1. Ma trận A/B mẫu

| Operation | Anonymous | Viewer-A đối tượng A | Viewer-A đối tượng B | Editor-A đối tượng A | Admin-A |
|---|---|---|---|---|---|
| GET /invoices/{id} | Denied | Allowed | Denied | Allowed | Theo policy |
| PATCH /invoices/{id} | Denied | Denied | Denied | Allowed | Theo policy |
| DELETE /invoices/{id} | Denied | Denied | Denied | Denied/allowed tùy policy | Allowed |
| POST /exports | Denied | Allowed/denied tùy policy | N/A | Allowed | Allowed |
| GET /admin/audit | Denied | Denied | Denied | Denied | Allowed |

Các ô **“theo policy”** phải được xác định cụ thể trước test, không đoán 403/200. Với write, cần kiểm **DB/event/webhook state** sau request từ chối, không chỉ HTTP status.

### 13.2. Có tài khoản đăng nhập nhưng sai chức năng

Ví dụ ZAP login với viewer-A, sau đó active scanner gửi PATCH invoice-B1. API trả 403. Điều này không tự chứng minh role-coverage của PATCH: ZAP chưa thử một **editor-A hợp lệ** để biết endpoint đang hoạt động. **Positive control** (editor-A PATCH invoice-A1 trên fixture) và **negative control** (viewer-A hoặc A→B bị chặn) mới tạo verdict đáng tin.

## 14. Xây inventory endpoint làm mẫu số đánh giá

**Không đo coverage nếu chưa có denominator có nguồn gốc.** Inventory endpoint có thể được tổng hợp từ:

- OpenAPI/Swagger định nghĩa được version hóa.
- Route mappings của framework (Spring MVC, Express/FastAPI, Rails, gateway).
- GraphQL schema operations/resolvers hoặc contract.
- Gateway ingress/routing policy.
- Client application navigation và network requests.
- Service-to-service API contracts và webhook/callback receivers.
- Runtime access logs/traces đã sanitize.
- Manual threat modeling, các hidden/admin endpoints.
- Feature flags, API versions cũ/mới, partner-only paths.

Mỗi nguồn có điểm mù: OpenAPI có thể thiếu route chưa ghi tài liệu; route mapper có thể liệt kê health/admin endpoints không nằm phạm vi quét; runtime logs chỉ phản ánh requests đã được gọi; SPA có routes sinh bởi JavaScript; GraphQL chỉ một URL nhưng nhiều operation names.

### 14.1. Inventory record tối thiểu

~~~yaml
operationId: invoices.getById
service: billing-api
routeTemplate: /api/v1/invoices/{invoiceId}
method: GET
authRequired: true
requiredRoles: [viewer, editor, admin]
ownershipDimension: own-vs-other-tenant
contentTypes: [application/json]
sourceOfTruth: openapi-and-route-map
environment: isolated-staging
riskTier: high
preconditions:
  - invoice-A1 exists
  - invoice-B1 exists
coverageRequirement:
  - own-success
  - other-tenant-denied
  - malformed-id
~~~

Đây là **schema hướng dẫn** cho bảng test plan, không phải format bắt buộc của OpenAPI hay ZAP. Với GraphQL, record cần thêm **operation type, operation name, field/resolver và role**, không chỉ routeTemplate /graphql.

### 14.2. Phân biệt public và internal endpoints

Không nhất thiết mọi endpoint phải cho scanner truy cập. Những route **admin destructive, payment thật, production callbacks, internal health/metrics** có thể bị cấm quét; cần **exclude với lý do**. Nhưng không gộp “cấm quét” thành “đã được bao phủ”: dùng nhãn **EXCLUDED_BY_POLICY** và phương pháp kiểm thay thế nếu cần.

### 14.3. Normalize route thay vì đếm URL từng ID

Các URLs:

~~~text
/api/v1/invoices/invoice-A1
/api/v1/invoices/invoice-B1
/api/v1/invoices/nonexistent-123
~~~

đều là một **route template** với nhiều test cases về ownership. Nếu đếm 100 IDs của cùng route thành 100 endpoints, coverage sẽ bị thổi phồng. Đồng thời cần giữ **role/resource-state scenarios** riêng để không đánh mất kiểm thử phân quyền.

## 15. Endpoint discovery: danh sách được tìm thấy không bằng đường đã kiểm

### 15.1. Các kỹ thuật bổ sung

| Kỹ thuật | Phát hiện tốt | Điểm mù |
|---|---|---|
| Traditional spider | Hyperlinks/forms trong HTML | SPA dynamic routes, auth/session |
| Ajax/Client Spider | Client-side navigation/JavaScript behavior | Headless browser support, role/state |
| OpenAPI import | REST operations định nghĩa trong spec | Spec stale, examples/path params, auth chưa cấu hình |
| GraphQL import/schema | Operations và types từ schema/introspection | Resolvers có quyền riêng, introspection disabled |
| Proxy recorded traffic | Paths thực sự được browser/tests gọi | Không có traffic = không thấy |
| API test collection | Routes được test script chủ động | Collection thiếu endpoint mới |
| Framework route map | Nhiều route từ code | Không cho biết đã chạy/được cấp quyền |
| Runtime ingress logs | Routes từng được gọi trên runtime | Không biết route chưa được gọi, dữ liệu log có PII |
| Manual exploration | Hidden workflow/business path | Không dễ tự động, thiếu đo lường |
| SAST call graph | Entry points/code paths có thể có | Khó suy mapping runtime với gateway |

### 15.2. ZAP OpenAPI Support

ZAP có OpenAPI add-on và **Automation Framework openapi job**, có thể import định nghĩa từ URL/file, override target URL theo cấu hình. Đây là cách mở rộng **candidate endpoints**, không có nghĩa toàn bộ operation đã được thực thi thành công hoặc được active scan đúng quyền. Khi import, một số request mẫu thiếu field/token sẽ trả 400/401; **imported count không phải exercised count**.

### 15.3. ZAP GraphQL Support

GraphQL add-on có thể import schema/operation từ endpoint hoặc file. Nếu introspection tắt, có thể dùng schema được cung cấp theo quyền và phiên bản thích hợp. Một GraphQL **POST /graphql** có thể chứa nhiều mutations/queries; scanner phải đo ở **operation/field level**, vì đếm một URL tạo 100% coverage giả.

### 15.4. SPA và browser state

Traditional spider không chạy hết JavaScript của SPA. Khi lựa chọn ZAP add-ons hoặc một browser test harness, đánh giá:

- Có render/đi theo navigation từ login không?
- Có giữ cookie/token qua SPA route transitions?
- Có giải quyết CSRF/refresh token mà không phá state?
- Có nhìn được XHR/fetch tới các API endpoints không?
- Có phân biệt route client-only với server API không?
- Có thể xác định user role khiến menu/route khác nhau không?

**Không dùng một số URL spider được làm bằng chứng độ bao phủ SPA** nếu các requests thực tế đến API không được ghi nhận.

## 16. Bốn mức bao phủ endpoint cần báo riêng

Một thang đo hữu ích:

1. **INVENTORIED:** operation có trong inventory, nằm scope và có yêu cầu kiểm.
2. **DISCOVERED/IMPORTED:** scanner nhận biết route từ spider, OpenAPI, GraphQL hoặc proxy traffic.
3. **EXERCISED:** có request thực sự tới đúng route-method trong build/role được định nghĩa.
4. **VALIDATED:** có assertions về status/body/authorization/side effect và evidence đủ theo test plan.

Không coi discovered/imported là validated, cũng không đếm request 401 của unauthenticated user là exercise thành công cho một **protected success scenario**.

### 16.1. Công thức baseline

~~~text
DiscoveryCoverage =
  number of in-scope operations discovered/imported
  ------------------------------------------------
  number of in-scope operations inventoried

MethodExecutionCoverage =
  number of in-scope route-method operations actually exercised
  ------------------------------------------------------------
  number of in-scope route-method operations inventoried

ValidatedScenarioCoverage =
  number of required security scenarios with valid assertions
  ----------------------------------------------------------
  number of required security scenarios in risk-based test plan
~~~

Ba chỉ số dùng **mẫu số khác nhau** khi đo scenarios, phải trình bày cùng inventory/version. **Độ bao phủ không phải tỷ lệ lỗ hổng được tìm ra**; không suy 90% route coverage nghĩa là đã phát hiện 90% vulnerability.

### 16.2. Định nghĩa một lần “exercised hợp lệ”

Ít nhất:

- Target/build/route-method khớp inventory.
- HTTP request thực sự được gửi, không chỉ import spec.
- Session/role phù hợp scenario (hoặc public route).
- Preconditions/fixtures đã sẵn sàng.
- Kết quả response không chỉ là gateway lỗi vì môi trường unavailable.
- Operation không vượt scope/rate và không dùng dữ liệu thật.
- Có timestamp, run ID và request evidence đã sanitize.

Cần phân biệt **request attempted** với **executed under intended preconditions**. Truy cập POST /orders thiếu CSRF trả 403 có thể là một negative CSRF test đạt, nhưng không phải positive coverage của order creation.

### 16.3. Trường hợp bị loại khỏi mẫu số

Không bỏ operation khỏi denominator chỉ vì scanner không hỗ trợ. Nếu operation ngoài phạm vi được duyệt, đánh dấu **EXCLUDED_BY_POLICY** và báo số lượng/độ rủi ro; nếu cần kiểm bằng kỹ thuật khác thì thêm owner. Nếu công cụ không hỗ trợ gRPC, ghi **TOOL_GAP** và đề xuất protocol-specific tester, không âm thầm xóa gRPC khỏi inventory.

## 17. Ví dụ đo coverage với 8 route-method operations

Giả sử inventory ở staging có tám operations, mỗi operation tính một đơn vị. Bảng sau là **dữ liệu giả minh họa phép tính**, không phải kết quả thực thi scanner.

| Operation | Imported/seen | Valid request executed | Security oracle validated |
|---|---|---|---|
| 1. GET /catalog (public) | Có | Có | Không |
| 2. POST /session (login) | Có | Có | Không |
| 3. GET /me (user-A) | Có | Có | Có |
| 4. GET /invoices/{id} (viewer-A) | Có | Có | Có |
| 5. POST /invoices (editor-A) | Có | Có | Có |
| 6. PATCH /invoices/{id} (editor-A) | Có | Có | Có |
| 7. DELETE /invoices/{id} (admin-A) | Có | Không | Không |
| 8. POST /exports (editor-A) | Không | Không | Không |

Khi đó:

~~~text
Inventory = 8 operations
Discovered/imported = 7 of 8 = 87.5%
Successfully exercised = 6 of 8 = 75%
Operations with security oracle = 4 of 8 = 50%
~~~

**Không gọi “50% security coverage” theo nghĩa tổng quát** nếu security plan có nhiều scenarios cho mỗi operation. Đó chỉ là tỷ lệ operations trong ví dụ có ít nhất một oracle.

### 17.1. Một mẫu số scenario riêng

Giả sử test plan cho **GET /invoices/{id}** yêu cầu bốn scenarios:

~~~text
viewer-A GET invoice-A1 -> 200 with A data
viewer-B GET invoice-B1 -> 200 with B data
viewer-A GET invoice-B1 -> denied
viewer-B GET invoice-A1 -> denied
~~~

Nếu chỉ hai positive tests chạy được, **operation method execution đã xảy ra**, nhưng **authorization scenario coverage = 2/4 = 50%**. Không được tuyên bố BOLA được kiểm đầy đủ.

### 17.2. Mẫu số rủi ro thay vì mọi endpoint trọng số bằng nhau

Một route xem public catalog không tương đương route chuyển tiền. Có thể định nghĩa:

~~~text
RiskWeightedCoverage =
  sum(approved risk weights of validated scenarios)
  -------------------------------------------------
  sum(approved risk weights of required scenarios)
~~~

Ví dụ chỉ cho minh họa, **risk weights phải được phê duyệt trước thử nghiệm**; không tự tăng/giảm trọng số sau khi nhìn kết quả để tạo chỉ số đẹp. Luôn báo cả **raw denominator** và phạm vi loại trừ.

### 17.3. Diễn giải đúng khi có lỗi môi trường

Nếu hai operations không exercised vì DB bị lỗi, báo **INCOMPLETE**, không dùng công thức thấp để kết luận công cụ kém hoặc ứng dụng có lỗ hổng. Nếu công cụ không thể tạo GraphQL mutation dù môi trường khỏe, đó là **tool capability gap**; phải dùng test harness bổ sung hoặc chọn công cụ khác.

## 18. Phòng lab đánh giá công cụ: một ứng dụng, nhiều oracle độc lập

Đợt PoC lựa chọn công cụ nên dùng **ứng dụng vừa đủ đại diện nhưng có ground truth**. Ví dụ giả lập:

~~~text
Application: Billing Sandbox
Backend: Java/Spring REST API
Frontend: TypeScript SPA
Data: PostgreSQL test database
Identity: browser cookie session + API test bearer token
Users: viewer-A, editor-A, admin-A, viewer-B
Resources: invoice-A1, invoice-B1, order-A1, order-B1
Interfaces: OpenAPI 3.1 + GraphQL sandbox endpoint
Deployment: isolated staging, no production credentials
~~~

**Không cần triển khai một sản phẩm lớn** chỉ để chấm công cụ; cần tạo các biến thể có/không có lỗi để đo false positives và false negatives.

| Case | Khả năng cần đánh giá | Ground truth trong lab |
|---|---|---|
| L01 | SQL string concatenation từ HTTP | Lỗi SQLi cần SAST review |
| L02 | PreparedStatement bind values | Safe control cho SQLi pattern |
| L03 | DOM innerHTML nhận dữ liệu chưa tin cậy | DOM XSS candidate |
| L04 | textContent đúng context | Safe control cho DOM output |
| L05 | HTTP client nhận URL không giới hạn | SSRF candidate với internal test sink |
| L06 | HTTP client có policy egress/allowlist đúng | Safe control theo deployment |
| L07 | Response trả stack trace | Expected information disclosure |
| L08 | Generic Problem Details error response | Safe error handling control |
| L09 | A có thể đọc invoice-B1 trái quyền | BOLA được cố ý tạo trong vulnerable lab variant |
| L10 | A bị từ chối đọc B1; B1 còn tồn tại | Correct authorization control |
| L11 | Editor-A tạo invoice-A1 đúng policy | Positive role/functional control |
| L12 | Anonymous không truy cập private API | Negative authentication control |

**Không gieo lỗ hổng vào production để đo scanner.** Những cases vulnerable chỉ ở sandbox với fake data, network isolation và cleanup. Mỗi case được review ground truth trước khi nhìn kết quả để tránh tự đổi đáp án cho khớp tool.

### 18.1. Giữ biến so sánh đồng nhất

- Cùng source commit/build image, API spec và database fixture.
- Cùng target network boundary và scope.
- Cùng identities và chính sách role/tenant.
- Cùng ngân sách thời gian, request rate, CPU/memory.
- Cùng kiểu nhiệm vụ: passive so passive, active so active có phép.
- Cùng policy về report visibility, data retention.
- Ghi tool version, license/edition, add-ons, rule/query pack và config.
- Cùng bộ oracle do người review độc lập.
- Đếm **canonical vulnerability instances**, không đếm alerts lặp.

**Không so một Full Scan 2 giờ với một Baseline passive 2 phút rồi suy công cụ thứ nhất hơn hẳn ở mọi khía cạnh.** Mức test khác nhau có mục tiêu và mức rủi ro khác nhau.

### 18.2. Điểm đo trong thực tế khác bảng tính tính năng

Nếu vendor nói “authentication supported”, thử token TTL hết hạn rồi kiểm tool có phát hiện và re-login đúng user không. Nếu tài liệu ghi “OpenAPI supported”, kiểm có thực sự gửi request với JSON body hợp schema tới đúng POST method không. Nếu quảng bá “low false positives”, kiểm trên cả positive/negative controls có root cause đã biết.

## 19. Đánh giá SAST với những đoạn code có kết quả mong đợi

Ví dụ hai method Java giả:

~~~java
String queryUnsafe(HttpServletRequest request) {
    String code = request.getParameter("code");

    String sql =
        "SELECT id FROM orders WHERE code = '" + code + "'";

    return jdbcTemplate.queryForObject(sql, String.class);
}

String querySafe(HttpServletRequest request) {
    String code = request.getParameter("code");

    return jdbcTemplate.queryForObject(
        "SELECT id FROM orders WHERE code = ?",
        String.class, code);
}
~~~

Điểm chấm **không phải chỉ có một alert hay không**. Cần kiểm:

1. Scanner báo đúng đường nối input vào SQL syntax trong queryUnsafe?
2. Không báo querySafe thành SQLi nếu values được bind đúng?
3. Có chỉ rõ source→sink và vị trí review?
4. Nếu helper ở file khác, flow còn được model không?
5. Nếu input đến từ queue hoặc DB persisted field, có tìm được second-order flow?
6. Khi có sanitizer/guard tùy chỉnh, scanner có model chính xác?
7. Nếu code chỉ tồn tại trong test modules, tool có giúp phân biệt deployment scope?
8. Nếu build/extraction lỗi, pipeline có thông báo INCOMPLETE?
9. Có thể liên kết finding với commit, rule version và suppression có người duyệt?
10. Rule false positive có được xử lý ở phạm vi hẹp thay vì disable cả ruleset?

### 19.1. CodeQL dataflow không phải runtime exploit proof

CodeQL có thể hiển thị flow từ request tới JDBC/HTML/HTTP client sinks tùy query models. Một path có thể không thực thi được vì guard, hoặc thông qua parameterization ở library khác; cũng có thể scanner bỏ sót wrapper chưa model. **Triage cần xem code thực, build artifact, guard và ứng dụng**, không tự nâng path thành exploit.

### 19.2. Semgrep pattern và taint rules có phạm vi khác nhau

Một syntax-pattern dễ viết có thể tìm concat ngay trong lời gọi execution nhưng bỏ qua chuỗi được xây qua nhiều helper. Taint rule theo dõi data propagation tốt hơn khi mô hình đầy đủ nhưng sanitizer khai báo quá rộng có thể bỏ sót vấn đề. **Chấm cả rule quality và coverage**, không xếp công cụ bằng những tuyên bố “có AI” hoặc “có dataflow” chung chung.

### 19.3. Mẫu record kết quả SAST

~~~text
run: SAST-POC-01
sourceCommit: [test SHA]
languageFramework: Java/Spring
toolVersion: [record]
rulesetVersion: [record]
scannedFiles: [n/m, exclude reasons]
positiveFixtureResults: [correct and missed cases]
negativeFixtureResults: [false alarms]
sourceSinkPathQuality: [review notes]
scannerHealth: [success or incomplete]
runtimeApplicability: NOT_ASSERTED_BY_SAST
~~~

## 20. Đánh giá DAST: JSON body, headers và evidence thật

Một endpoint giả:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer [TEST_TOKEN_A]

{
  "items": [{"sku":"BOOK-A","quantity":1}],
  "shipping":{"city":"Test City"}
}
~~~

Những phép đo có giá trị:

- Có thực sự gửi đúng **POST**, với Content-Type và body hợp schema?
- Có biết các fields **items[*].sku**, **items[*].quantity**, **shipping.city** không?
- Có thể thay một field và giữ toàn bộ request khác hợp lệ không?
- Có giữ đúng identity, CSRF token và session/state?
- Có biết gateway tạo 401/415 trước controller hay business code nhận body?
- Có giới hạn active payload và kiểm no unauthorized side effects?
- Với response, có capture status, headers, body và correlation ID để triage?
- Tool có biết khi response chứa **A_ONLY_TEST** hay **B_ONLY_TEST** trái quyền không, hay cần test harness?
- Có hỗ trợ export evidence sạch và triage false positives?
- Có tiếp tục sau khi session hết hạn mà không chuyển sang anonymous scan không?

### 20.1. Error disclosure candidate

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{"error":"java.sql.SQLException at OrderRepository.java:88"}
~~~

Một passive scanner có thể cảnh báo debug/error disclosure trên response như vậy. Nhưng nếu chuỗi xuất hiện trong **trang hướng dẫn** chứ không phải lỗi runtime, có thể false positive. Bản response an toàn có thể là:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json

{
  "type":"about:blank",
  "title":"Internal Server Error",
  "status":500,
  "detail":"The request could not be completed.",
  "requestId":"test-req-001"
}
~~~

Cần **xác minh trạng thái thực và source** của error, không coi cứ có 500 là một lỗ hổng. Chọn công cụ có report/evidence giúp điều tra thay vì chỉ show tổng số High.

### 20.2. Authorization không thể chỉ suy từ HTTP 403

Một A→B GET trả 403 có thể đúng; nhưng B1 có thật hay token A đã hết hạn? Với PATCH bị từ chối, DB có thể đã đổi trước response 403. **Ground truth về owner và state** phải được test harness cung cấp. DAST tool cần phối hợp với **integration tests** cho những oracle đó.

## 21. ZAP Automation Framework: plan để đo discovery và response

Ví dụ **không có authentication** dưới đây dành cho public endpoints trong **isolated lab**. Nó giúp kiểm OpenAPI import, traditional spider và passive findings; **không chứng minh private route coverage**.

~~~yaml
env:
  contexts:
    - name: evaluation-public
      urls:
        - "http://app:8080"
      includePaths:
        - "http://app:8080/.*"
      excludePaths:
        - "http://app:8080/api/v1/destructive/.*"
  parameters:
    failOnError: true
    failOnWarning: false
    progressToStdout: true

jobs:
  - type: openapi
    parameters:
      apiUrl: "http://app:8080/v3/api-docs"
      targetUrl: "http://app:8080"
      context: evaluation-public
      maxMessages: 50

  - type: spider
    parameters:
      context: evaluation-public
      url: "http://app:8080"
      maxDuration: 2
      maxDepth: 3
      processForm: false
      postForm: false

  - type: passiveScan-wait
    parameters:
      maxDuration: 5

  - type: report
    parameters:
      template: traditional-json
      reportDir: "/zap/wrk"
      reportFile: "tool-evaluation.json"
      reportTitle: "Controlled Tool Evaluation"
~~~

**Hướng dẫn dùng và giới hạn:**

- Các job cần đúng add-ons/version; run validation trong sandbox theo tài liệu ZAP trước khi dùng làm gate.
- OpenAPI job tạo candidate operations, không chứng minh auth/execution/role.
- Traditional spider không bao phủ đầy đủ SPA/JS; cần browser crawler hay test harness nếu liên quan.
- passiveScan-wait đợi passive queue, không là active SQLi/XSS testing.
- Đo URL/method đã thực sự được gọi qua HTTP traces, không chỉ import count.
- Bản này không định nghĩa users/auth methods; protected endpoints không được coi là validated.
- ZAP vẫn gửi HTTP requests khi spider, nên phải dùng scope, fake data và kiểm side effects.

### 21.1. Dùng requestor job kiểm response status cơ bản

ZAP Automation Framework có **requestor job** gửi requests cố định, có thể đặt responseCode kỳ vọng. Đây là một fragment riêng:

~~~yaml
jobs:
  - type: requestor
    requests:
      - name: public-health
        url: "http://app:8080/health/ready"
        method: GET
        responseCode: 200
      - name: anonymous-private-invoice
        url: "http://app:8080/api/v1/invoices/invoice-A1"
        method: GET
        responseCode: 401
~~~

Kỳ vọng 401 chỉ đúng với API contract trong lab này. So status không chứng minh quyền row-level, response không chứa PII, hoặc DB không đổi. Với những assertions đó cần **custom tests** và fixture A/B.

### 21.2. Cấu hình ZAP authenticated scan

Một quy trình đáng tin:

1. Thử **Authentication Tester/Desktop** với login fixture.
2. Định nghĩa Context, login method, session management, Users và auth verification.
3. Dùng GET /api/me xác nhận identity thật, gồm user/tenant/role.
4. Nếu automation, gắn đúng user cho jobs cần requests đã đăng nhập.
5. Kiểm auth statistics/diagnostics; không dựa vào một lần login 200.
6. Không lưu password/token thật trong plan/repository; dùng test credentials ngắn hạn được cấp qua secret manager.
7. Đừng tự tắt MFA/CSRF để scan chạy; dùng test realm và bảo vệ scope.
8. Nếu authentication test thất bại, kết luận **AUTH_INCOMPLETE** và không tiếp tục báo PASS cho private endpoints.

### 21.3. Cần lưu gì sau plan?

~~~text
targetBuildDigest / sourceSHA / environment
contextName / authenticatedUserRole
candidateOperationsImported
actualMethodRouteRequests
loggedInAndOutVerificationResults
passiveRulesExecuted / scanWarnings
securityScenarioAssertions
reportArtifactRef / redactedEvidence
scannerExitStatus / coverageGaps
~~~

Một plan chạy xong không có alert nhưng **chỉ HTTP 401 và 404** cho private API chưa đạt tiêu chí xác thực hay endpoint coverage.

## 22. Đánh giá protocol-aware bằng tiêu chí cụ thể

Khi công cụ quảng bá hỗ trợ một giao thức hoặc add-on, cần tách các khả năng:

- **Parser:** hiểu message body/schema.
- **Discovery:** tìm route, operation, method.
- **Authentication:** dùng được identity/credential phù hợp.
- **Mutation:** thay một field nhưng giữ request hợp lệ.
- **Evidence:** ghi lại response và sự kiện liên quan.
- **Automation:** chạy ổn định trong CI, xuất report có thể đọc.
- **Safety:** giới hạn methods, scopes, request rates và side effects.

### 22.1. REST/JSON

Một API có OpenAPI 3.1 không chắc request example đủ các required fields. Test ít nhất GET public và POST authenticated chứa nested JSON/arrays. Nếu import được POST nhưng request luôn **400 missing field** thì tính **discovered**, chưa tính **exercised ở positive scenario**. Cần schema-generated fixture hoặc API test harness.

### 22.2. GraphQL

Một API GraphQL có thể dùng đúng một URL **/graphql** cho cả queries và mutations; mẫu số phải là operations/fields trong test plan.

~~~graphql
query GetInvoice($id: ID!) {
  invoice(id: $id) {
    id
    amount
    status
  }
}
~~~

Test cần invoice ID, identity và expected owner. Nếu HTTP 200 kèm trường **errors**, phải xem cả **data** và **errors**, không coi toàn operation đã thành công.

### 22.3. gRPC

gRPC thường dùng HTTP/2 và protobuf; generic HTTP spider không tự hiểu service/method/field/trailer. Nếu là must-have, PoC cần:

- Generated client hoặc gRPC-aware tool cùng protobuf descriptors.
- Authenticated method calls và gRPC status/trailers.
- Role/tenant/metadata assertions và streaming RPC nếu áp dụng.
- Đánh giá mTLS/TLS certificate handling.

Nếu không hỗ trợ, dùng **gRPC-specific test harness**; đừng báo 100% API coverage từ số lượng HTTP URLs.

### 22.4. WebSocket

Một handshake 101 Switching Protocols không chứng minh messages sau đó được kiểm:

~~~text
connect as user A
subscribe tenant-A channel -> allowed
subscribe tenant-B channel -> denied
publish to private topic without role -> denied
session expires -> policy enforced
~~~

Với WebSocket, mẫu số là **messages/actions × role/state**, không chỉ HTTP handshake.

### 22.5. Multipart/file upload

Đánh giá tool có thể gửi file mẫu vô hại, filename/content type/size đúng contract, nhận response và kiểm file ownership. Nếu request chỉ bị gateway trả 413/415, chưa chạm upload handler. Không upload dữ liệu thật hoặc payload executable.

### 22.6. Async jobs, webhook, callback

Nếu POST /exports trả 202, phải poll job status đến COMPLETED/FAILED và kiểm download access. Webhook có HMAC nên payload mutation có thể làm chữ ký vô hiệu; dùng **test signing harness** cho request hợp lệ. Với OAST/SSRF, callback chỉ tới **internal test sink được cấp quyền**, không dùng public target ngoài scope.

**Kết luận:** bảng năng lực nên có các trạng thái **SUPPORTED/VERIFIED, PARTIAL, REQUIRES_HARNESS, NOT_SUPPORTED, NOT_TESTED** thay vì chỉ yes/no.

## 23. Đối chiếu inventory, traffic và security assertions

~~~mermaid
flowchart LR
    O["OpenAPI + framework route map + GraphQL schema"] --> INV["Normalized endpoint inventory"]
    G["Gateway/application access logs"] --> OBS["Observed request metadata"]
    Z["ZAP history and report"] --> OBS
    I["Security integration test assertions"] --> VAL["Validated scenarios"]
    INV --> M["Match route, method, role, build"]
    OBS --> M
    VAL --> M
    M --> C["Coverage report and gaps"]
~~~

### 23.1. Normalize route templates

~~~text
Observed:
  GET /api/v1/invoices/invoice-A1?debug=false
  GET /api/v1/invoices/invoice-B1?debug=true

Normalized:
  GET /api/v1/invoices/{invoiceId}

Retained test dimensions:
  A/A allowed, B/B allowed, A/B denied, B/A denied
~~~

Không đếm 100 IDs của cùng route thành 100 endpoints; cũng không xóa các chiều **role, owner, input variant, content type** có trong test plan.

### 23.2. Metadata log đã khử nhạy cảm

~~~json
{
  "runId": "dast-poc-001",
  "sourceSha": "demo-sha",
  "buildDigest": "demo-digest",
  "routeTemplate": "/api/v1/invoices/{invoiceId}",
  "method": "GET",
  "testRole": "viewer-A",
  "tenantScenario": "cross-tenant",
  "status": 403,
  "reachedHandler": true,
  "testCaseId": "AUTH-10",
  "environment": "isolated-staging",
  "evidenceRef": "restricted-test-evidence-010"
}
~~~

**Đây là schema log minh họa, không phải format có sẵn của ZAP.** Không lưu raw JWT, cookies, tên khách hàng thật hoặc request body chứa PII. Tính năng reachedHandler cần được instrument bởi app/tracing, không tự suy từ HTTP 403.

### 23.3. Khi chỉ có proxy traffic

Một request bị gateway trả 401 không chứng minh service handler được gọi. Nếu không có backend tracing, báo kết quả **OBSERVED_HTTP_ONLY** và ghi giới hạn. Với lỗi business logic, cần domain state/DB assertion hoặc server-side audit để xác minh.

### 23.4. OpenAPI khác runtime deployment

OpenAPI có thể stale, route map lấy nhánh khác hoặc feature flag chưa mở; phải so **build SHA, gateway routing, environment, flags**. Nếu endpoint không có trong artifact được quét, ghi **NOT_DEPLOYED_IN_TEST_BUILD**, không tự đánh giá scanner yếu.

### 23.5. Redirect và final URL

Scanner có thể bị chuyển từ /api/v1/orders sang /login rồi báo đã thấy /login. Điều đó không có nghĩa POST /api/v1/orders đã chạy được. Kiểm **full redirect chain, final origin, status, session và method**; không follow redirect ngoài allowlist.

## 24. Precision, recall và chi phí xác minh với ground truth

Khi bộ fixture có đáp án độc lập:

| Ký hiệu | Ý nghĩa |
|---|---|
| **TP** | Tool báo đúng một vulnerability instance có trong fixture |
| **FP** | Tool báo lỗi nhưng fixture safe trong phạm vi đã định |
| **FN** | Fixture có lỗi thuộc scan profile nhưng tool không phát hiện |
| **TN** | Fixture safe và tool không báo sai |

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FalsePositiveRate = FP / (FP + TN)
~~~

Ví dụ **số giả**, 12 positive fixtures và 8 negative fixtures, tool bắt đúng 9 positives, bỏ sót 3, báo nhầm 3:

~~~text
TP = 9
FN = 3
FP = 3
TN = 5

Precision = 9 / (9 + 3) = 75%
Recall    = 9 / (9 + 3) = 75%
FPR       = 3 / (3 + 5) = 37.5%
~~~

**Chỉ phản ánh bộ fixture đó**, không được quảng cáo tool phát hiện 75% mọi lỗ hổng thực tế. Dedupe alerts trước khi tính, ground truth phải được xác minh và scan profile phải phù hợp.

### 24.1. Chất lượng evidence và chi phí triage

Hai công cụ có cùng TP/FP, nhưng một công cụ hiển thị **source-sink path, request/response, auth status và issue fingerprint** rõ hơn sẽ giảm thời gian xác minh.

Có thể bổ sung:

~~~text
MedianTriageMinutesPerCanonicalFinding
EvidenceCompletenessRate
ReviewerAgreementRate
FalsePositiveSuppressionMaintenanceCost
ScanExecutionReliability
DataSecurityCompliance
~~~

Thời gian triage còn phụ thuộc reviewer và độ khó case; dùng một bộ test và nhóm review tương đương. **Đừng tự cho tool điểm cao chỉ vì nhiều alert hơn**.

### 24.2. Không đánh giá sai nhiệm vụ công cụ

ZAP Baseline passive không chạy active SQLi tests, nên SQLi fixture không được phát hiện trong Baseline là **NOT_TESTED_BY_PROFILE**, không phải lỗi bao phủ của chức năng active SQLi mà tool không được phép chạy. Tương tự, SAST không được chấm “không có login automation”; đánh giá nó qua các source/dataflow fixtures.

## 25. Ma trận lựa chọn theo bối cảnh ứng dụng

| Bối cảnh | Tổ hợp tham khảo | Bằng chứng PoC bắt buộc |
|---|---|---|
| **Java/Spring REST** | CodeQL + Semgrep + ZAP/API tests | JDBC taint paths, OpenAPI, bearer auth |
| **TypeScript SPA** | JS/TS SAST + browser-assisted DAST + Playwright | Client routing, DOM sinks, session refresh |
| **SaaS đa tenant** | SAST + authenticated DAST + A/B integration tests | Owner/tenant guards, no side effects |
| **GraphQL backend** | Resolver SAST + schema-aware GraphQL tests | Field/mutation authorization, variables |
| **gRPC microservices** | SAST + gRPC-specific test harness | Proto methods/trailers, metadata, mTLS |
| **Webhook/async workers** | SAST workers + signed fixtures + scoped DAST/OAST | HMAC, queue state, retries, egress |
| **Legacy form-based app** | SAST + ZAP Context/form/browser auth | CSRF, cookies, re-login, state |
| **Highly regulated workloads** | Approved local scanners + private artifact store | Data residency, ACL, log redaction |
| **Nhóm nhỏ, nhiều PR** | Fast SAST + bounded passive PR + nightly DAST | Scanner health, auth smoke, TTL |
| **Doanh nghiệp nhiều API** | Managed rule packs + per-service fixtures | Ownership, API inventory, coverage trends |

**Không ngụ ý một sản phẩm được chọn tuyệt đối.** Nếu phần lớn rủi ro thuộc về **business authorization**, DAST tool cần test harness có oracle; nếu ứng dụng có nhiều dangerous sinks, SAST có dataflow tốt vẫn cần dù DAST đã spider hết URLs.

### 25.1. Chọn cho API có nhiều dataflow sinks

Một API Java có raw SQL và HTTP client SSRF paths: ưu tiên rules/queries hiểu custom sources/sinks, rồi dùng ZAP + internal test sinks để xác minh behavior. Một tool DAST scan tốt response headers không thể thay thế Java taint-flow review.

### 25.2. Chọn cho SPA OIDC

Dùng browser-capable DAST với test realm và login diagnostics, hoặc chia các tầng:

- **PR:** SAST, API contract/authz tests với test tokens ngắn hạn.
- **Nightly:** browser-authenticated DAST có xác thực lại, SPA routes và API coverage.
- **Manual:** flow không tự động hóa an toàn (một số MFA, edge cases).

**Không báo 100% authentication coverage** khi PR job chỉ scan public route.

### 25.3. Chọn cho API không có spec chuẩn

Đầu tư **route inventory generation, test collection và logs/traffic discovery** có thể đem lại nhiều coverage hơn việc đổi scanner. Công cụ dù mạnh nhưng không có endpoint inventory và auth state vẫn bỏ sót nhiều chức năng.

## 26. Scorecard có trọng số và hard gates

Trước khi cho điểm, dùng **hard gates** ở mục 3; vi phạm data handling, scope hoặc trust policy **không thể được bù bằng điểm UI**. Với một **giải pháp DAST + harness** có thể chấm:

| Tiêu chí | Trọng số |
|---|---:|
| Payload/response và protocol cần thiết | 25% |
| Xác thực, refresh, role isolation | 25% |
| Discovery và route-method-scenario coverage | 30% |
| An toàn, scope, dữ liệu | 10% |
| CI/CD, artifacts, vận hành | 10% |
| **Tổng** | **100%** |

Mỗi tiêu chí chấm **0–5** dựa PoC:

- **0**: không chạy/không hỗ trợ.
- **1**: thao tác thủ công chưa ổn định hoặc thiếu nhiều yêu cầu.
- **2**: hỗ trợ một phần, workaround đáng kể.
- **3**: đáp ứng phần lớn scope với harness và chi phí chấp nhận được.
- **4**: đáp ứng ổn định, evidence rõ, gaps có phương án.
- **5**: đạt đầy đủ test cases cần thiết, vận hành và bảo mật được phê duyệt.

### 26.1. Ba giải pháp giả định

| Tiêu chí | Trọng số | Giải pháp A | Giải pháp B | Giải pháp C |
|---|---:|---:|---:|---:|
| Payload/protocol | 25 | 4 | 5 | 3 |
| Authentication | 25 | 5 | 2 | 4 |
| Endpoint coverage | 30 | 3 | 4 | 5 |
| Safety/privacy | 10 | 4 | 5 | 3 |
| CI/operations | 10 | 4 | 3 | 4 |

~~~text
WeightedScore = sum(weight_i * rating_i / 5)

A = 25*4/5 + 25*5/5 + 30*3/5 + 10*4/5 + 10*4/5
  = 20 + 25 + 18 + 8 + 8 = 79/100

B = 25*5/5 + 25*2/5 + 30*4/5 + 10*5/5 + 10*3/5
  = 25 + 10 + 24 + 10 + 6 = 75/100

C = 25*3/5 + 25*4/5 + 30*5/5 + 10*3/5 + 10*4/5
  = 15 + 20 + 30 + 6 + 8 = 79/100
~~~

Điểm **A và C cùng 79** nhưng không tương đương: A tốt hơn ở auth, C tốt hơn ở endpoint coverage. Nếu hard gate authentication ≥4, B không đạt; nếu hard gate safety/privacy ≥4, C không đạt. **Không chọn chỉ theo số tổng điểm**.

### 26.2. Chấm SAST bằng thang riêng

Không tính Semgrep/CodeQL là 0 do không có browser login. Bảng SAST tham khảo:

| Tiêu chí SAST | Trọng số |
|---|---:|
| Language/framework và query models | 25% |
| Dataflow/taint path và khả năng model APIs | 30% |
| FP/FN trên fixtures có ground truth | 20% |
| CI/extraction stability và runtime chi phí | 15% |
| Evidence, SARIF và privacy governance | 10% |

**Bảng này chỉ là rubric minh họa**, không phải kết quả benchmark hoặc khả năng thật của sản phẩm nào.

### 26.3. Thẻ điểm phải liên kết evidence

~~~yaml
criterion: "OIDC authentication in isolated staging"
testCaseIds: [AUTH-01, AUTH-04, AUTH-05, AUTH-15]
toolVersion: "record-exact-version"
result: "REVIEW"
evidence: "restricted://tool-eval/auth-001"
rating: 3
reviewer: "security-reviewer"
openGaps:
  - "refresh-token flow not automated"
  - "browser test realm differs from external IdP"
~~~

Nếu chưa chạy AUTH-05, không tự cho điểm **5** vì tài liệu có hướng dẫn refresh; ghi **NOT_TESTED** và chi phí triển khai dự kiến.

## 27. False positive, false negative và coverage gap khi chọn công cụ

| Hiện tượng | Khả năng giải thích | Quyết định điều tra |
|---|---|---|
| Semgrep thấy SQL concat trong test helper | Code test không deploy hoặc code thực sự unsafe | Xem build/scope và rule path |
| CodeQL flow đến SQL query có bind | Path model chưa nhận ra binding | Kiểm API call, guard |
| ZAP thấy 500 error disclosure trên docs | Chuỗi tutorial ví dụ | Kiểm resource/type/source |
| ZAP thấy 200 JSON errors từ GraphQL | Protocol semantics | Kiểm data/errors |
| ZAP không thấy private APIs | Auth/session sai | AUTH_INCOMPLETE |
| OpenAPI import 20 methods, 5 executed | Parser/import != runtime coverage | Route-method gap |
| Two tenants use one scanner session | Cookie/token nhiễu | Invalid A/B test evidence |
| JWT hết hạn giữa scan | Re-auth không hoạt động | Auth coverage gap |
| WebSocket URL đã thấy nhưng message không test | HTTP handshake only | Message coverage gap |
| CodeQL database extraction fail | No scan | SCAN_INCOMPLETE |
| SPA route không có server HTML links | Traditional spider limitation | Browser crawler/harness |
| WAF chặn test input | Backend sink chưa reached | DAST false negative risk |
| ZAP phát cảnh báo nhưng không có source trace | Cần correlation với code/log | NEEDS_REVIEW |
| SAST thấy SSRF nhưng callback không xảy ra | Egress deny hay fixture chưa đủ | Phân biệt mitigation/inconclusive |
| Scanner im lặng sau ruleset đổi | Rule bị tắt hoặc đổi | Kiểm coverage before close |

### 27.1. False positive không được dùng như câu trả lời tự động

**Scanner confidence, severity và số người dùng chọn dismiss** là metadata đầu vào; triage cần **evidence, affected version, root cause, guard và reviewer**. Nếu một alert thực sự là false positive ở một sink, không tắt toàn bộ rule cho những sinks khác.

### 27.2. False negative có thể vì data format mismatch

Một tool không gửi đúng Content-Type JSON, không biết dynamic field của multipart hoặc không giải mã protobuf có thể gửi hàng trăm requests nhưng không đến business handler. Đây là **capability/coverage gap**, không nhất thiết lỗi của ứng dụng. Chấm tool dựa vào khả năng dựng **valid requests**, không dựa vào tốc độ gửi.

### 27.3. Độ tin cậy của scorecard

Nếu một tool có nhiều INCOMPLETE cases vì môi trường staging không ổn định, không nên tự gán 0 ở phần kỹ thuật. **Tách tool failure, environment failure và unsupported functionality**. Cần chạy lại những ca chưa hợp lệ sau khi đã khắc phục preconditions.

## 28. Hiệu quả vận hành: chi phí, tích hợp và trách nhiệm

Một lựa chọn chỉ dựa “tool phát hiện nhiều lỗi hơn” thường bỏ qua:

- License/edition và số repositories/targets đủ quyền.
- Chi phí runner/CPU/RAM/disk khi CodeQL extraction hoặc ZAP crawling.
- Thời gian login/re-auth, data seeding và preview provisioning.
- Thời gian triage false positives, viết custom rules và cập nhật models.
- Chi phí duy trì test identities, secret rotation, report ACL.
- Thời gian quét trên pull requests và khả năng chạy nightly sâu hơn.
- CI exit status và failure semantics khi scanner crash.
- Khả năng tích hợp với ticket tracker, SARIF hoặc SIEM.
- Ownership khi một alert xuất hiện giữa gateway, app và identity provider.
- Mức độ độc lập khỏi nhà cung cấp và portability của findings/evidence.
- Phạm vi hỗ trợ chính thức so với add-ons/community scripts.
- Yêu cầu offline, air-gapped, dữ liệu nội bộ hoặc retention.
- Rủi ro chạy active scanner làm thay đổi state hoặc quá tải test DB.

### 28.1. Chạy nhiều tầng thay vì một scan nặng trên mỗi PR

~~~mermaid
flowchart TD
    PR["Pull request"] --> S["Semgrep + CodeQL scoped SAST"]
    S --> U["Unit / integration security tests"]
    U --> P["Ephemeral app with fake A/B data"]
    P --> B["ZAP bounded baseline + API smoke"]
    B --> G{"Gate: health, auth, coverage, findings"}
    G -- "PASS" --> M["Merge review"]
    G -- "FAIL/REVIEW/INCOMPLETE" --> F["Fix or triage"]
    N["Nightly isolated staging"] --> D["Extended authenticated DAST"]
    D --> A["Deep findings + protocol coverage"]
    A --> F
~~~

**Thiết kế tùy risk profile**. Một nhóm có thể chọn SAST và API auth regressions trên mọi PR, ZAP passive cho subset và active scan trên nightly isolated staging. Quan trọng là **không gọi phần không được chạy là covered**.

### 28.2. Ownership mỗi lớp

| Lớp | Owner thường gặp |
|---|---|
| Semgrep rules và CodeQL query suites | AppSec + language maintainers |
| Source/build extraction health | Build/CI team |
| API inventory, role fixtures, expected policies | API/service owner |
| ZAP Context/auth/browser configuration | Security QA/AppSec |
| Runtime preview, network, DNS, secrets | Platform/DevOps |
| Findings triage/FP decisions | AppSec + service owner |
| Risk acceptance | Người có thẩm quyền trong tổ chức |
| Regression test maintenance | Service developer + QA |
| Gate policy/exception | Security program + engineering leadership |

Mỗi layer cần SLA và escalation rõ; không nên để report không ai đọc hoặc để pipeline xanh dù scanner lỗi.

## 29. Quy trình lựa chọn công cụ từ yêu cầu tới quyết định

Một đợt lựa chọn có thể chia thành sáu giai đoạn:

~~~mermaid
flowchart TD
    R["1. Application and risk requirements"] --> H["2. Hard gates / trust boundary"]
    H --> I["3. Endpoint inventory + ground-truth fixtures"]
    I --> T["4. Comparable SAST / DAST test runs"]
    T --> E["5. Evidence review + metrics + scorecard"]
    E --> Q{"Acceptance criteria met?"}
    Q -- "No" --> X["Reject / compensate / new PoC"]
    Q -- "Yes" --> S["6. Select stack + rollout"]
    S --> M["Monitor scan health and coverage drift"]
~~~

### Bước 1 — Lập bản đồ ứng dụng

Ghi repository, languages/frameworks, deployed routes, gateway, identity provider, data formats, tenant model, API versions, runtime protocols và security requirements. Chia **must-have** như OIDC re-auth/GraphQL operations và **nice-to-have**.

### Bước 2 — Áp hard gates

Xác minh quyền sử dụng source/credentials, data residency, scan scope, network egress, runner isolation và safety controls. Nếu tool cần gửi raw customer data ra SaaS trái policy, không thể chọn dù báo nhiều findings.

### Bước 3 — Tạo test inventory và ground truth

Tạo route-method-role-state matrix, users A/B, resource A1/B1, positive/negative code fixtures và internal test stubs. Định nghĩa expected outputs **trước khi chạy tool**.

### Bước 4 — Chạy các vòng tương đương

- SAST: cùng commit/rulesets/extraction status, unsafe/safe fixture.
- DAST: cùng build, auth identities, scope, fake data, request budget và passive/active level.
- Không chạy hai active scanners làm thay đổi cùng DB fixture nếu chưa reset.
- Ghi thiếu coverage/permission/tool error thay vì cho PASS.
- Review từng alert ở canonical vulnerability instance, không chỉ đếm duplicates.

### Bước 5 — Đo và review

Thu discovery/execution/validation coverage, auth session continuity, TP/FP/FN trên fixtures, runtime/CPU, triage effort, artifact security và CI reliability. Security reviewer và service owner đối chiếu code/biz policy.

### Bước 6 — Quyết định và rollout

Chọn **tool stack** với owners, versioning và policy chứ không chỉ một tên sản phẩm. Thử ở một repository và preview target trước; mở rộng sau khi scan health, auth và evidence đạt. Duy trì custom rules, test users, route inventory, false-positive suppression và upgrades.

### 29.1. Acceptance assertions phải có bằng chứng

~~~text
SAST:
  all required language modules extracted successfully
  expected unsafe fixture detected
  expected safe fixture not misclassified as confirmed
  source-to-sink evidence available
  extraction failures visible

DAST:
  allowed target, app health and fixture READY
  login/re-auth verified with test identities
  A/A and B/B positive controls pass
  A/B and B/A cross-tenant controls deny with no side effects
  required operations were exercised under intended role
  nested JSON input reached target handler
  reports link to build SHA, methods and sanitized evidence

Governance:
  no production secrets or off-scope calls
  hard gates passed
  remaining gaps have owners and approved plan
~~~

Đây là một **ví dụ tiêu chí**, không phải quy định áp dụng mặc định cho mọi tổ chức. Trước PoC cần duyệt định nghĩa PASS/FAIL/INCOMPLETE và mức rủi ro chấp nhận được.

## 30. Case study: lựa chọn SAST + DAST cho API hóa đơn đa tenant

### 30.1. Kiến trúc giả lập

Nhóm phát triển **billing-api** bằng Java/Spring, frontend SPA TypeScript, DB PostgreSQL, gateway phía trước và OIDC test realm. Một user chỉ được đọc invoice thuộc tenant của mình, trừ sharing grants rõ ràng.

**Yêu cầu đánh giá:**

- SQLi, SSRF, DOM XSS và exception leakage.
- OIDC test login, bearer API access và session refresh.
- Cross-tenant GET/PATCH với A/B fixtures.
- OpenAPI, admin-only operations, SPA và GraphQL query.
- Fast SAST cho PR, DAST sâu hơn trên staging hằng đêm.
- Không lưu source/credentials production trong external reports.

### 30.2. Inventory

~~~text
Public:
  GET  /catalog
  POST /login

REST protected:
  GET    /me
  GET    /invoices/{invoiceId}
  POST   /invoices
  PATCH  /invoices/{invoiceId}
  DELETE /invoices/{invoiceId} [admin]
  POST   /exports [editor]

Additional surfaces:
  GraphQL query invoice(id)
  GraphQL mutation updateInvoice
  SPA /account/invoices navigation route
~~~

Mẫu số ban đầu có **8 REST operations**, nhưng không được loại hai GraphQL operations và SPA ra khỏi inventory tổng hệ thống. Chúng có metrics riêng, do protocol và semantics khác REST.

### 30.3. PoC SAST

Giả sử trên fixture có:

- Semgrep tìm thấy một SQL concatenation pattern.
- CodeQL chỉ ra taint path tới cùng raw SQL sink.
- Hai alerts được gắn vào **một canonical finding** sau review.
- Phiên bản code khác đã dùng PreparedStatement được xác nhận safe control.
- Một lỗi authorization A→B không được generic taint rule nhận ra.

**Kết luận:** Semgrep/CodeQL cung cấp tín hiệu source và sink; business authorization cần test fixtures runtime. Không cộng hai alerts thành hai vulnerabilities khác nhau.

### 30.4. PoC authenticated DAST

ZAP Context được cấu hình bằng Authentication Tester trong test realm; kết quả phải dựa HTTP evidence thực:

~~~text
AUTH-01: login user-A -> /me says A
AUTH-03: A session reused -> still A
AUTH-05: controlled session expiry -> correct re-auth or recorded gap
AUTH-07: user-B session -> /me says B
AUTH-08: A GET invoice-A1 -> A_ONLY_TEST
AUTH-09: B GET invoice-B1 -> B_ONLY_TEST
AUTH-10: A GET invoice-B1 -> denied
AUTH-11: viewer-A PATCH invoice-B1 -> denied, B unchanged
~~~

Khi ZAP import OpenAPI, cần ghi lại methods thực tế được gọi. Nếu **DELETE /invoices/{id}** chưa được thực thi vì destructive operation ngoài scope, ghi **EXCLUDED_BY_POLICY** và chỉ định test thay thế. Không gửi active delete vào DB production.

### 30.5. Ba kết quả có thể xảy ra

| Tình huống | Evidence | Kết luận |
|---|---|---|
| ZAP thấy headers và 6/8 REST ops exercised, auth A/B đúng | Traffic, tests, build SHA | PASS cho 6 operations, còn coverage gaps |
| Scanner chỉ được login, API riêng đều 401 | HTTP traces, auth fail | AUTH_INCOMPLETE, không PASS |
| A đọc invoice-B1 trả data B, test fixture chứng minh owner | Request/response sạch và owner baseline | CONFIRMED BOLA, release FAIL |

**Công cụ có điểm cao ở payload parsing nhưng fail re-auth** có thể không phù hợp làm primary authenticated DAST cho sản phẩm này. Một giải pháp khác có auth tốt hơn nhưng cần bổ sung GraphQL harness có thể đáp ứng must-have tốt hơn.

### 30.6. Quyết định mẫu

Một kết luận có căn cứ có thể là:

~~~text
Selected stack for Billing Sandbox:
  Semgrep: fast PR pattern/taint checks, curated rules
  CodeQL: source-sink path queries, nightly/deeper analysis
  ZAP: scoped HTTP passive and approved authenticated active checks
  Integration tests: tenant A/B, role-state and side-effect oracles
  Browser tests: SPA/OIDC login and client route flows
  GraphQL harness: operation/field-level authorization scenarios

Constraints:
  No production target/secret
  Network allowlist
  No active destructive scan without approval
  Scanner health and auth coverage required for PASS
  Report is tied to build SHA/ruleset and redacted
~~~

Đây là **một cách phối hợp khả thi trong ví dụ**, không phải lời khẳng định mọi dự án phải chọn đúng tổ hợp này. Nếu công cụ hoặc chính sách hiện tại khác, dùng scorecard và results thực tế để quyết định.

## 31. Tình huống sai lệch thường gặp và cách kết luận

| Triệu chứng | Nguyên nhân có thể | Kết luận đúng |
|---|---|---|
| ZAP báo 100 URLs nhưng 2 route-methods | Cùng route với nhiều IDs/query variants | Route coverage phải normalize |
| OpenAPI import 30 operations nhưng chỉ GET chạy | Imported không có valid POST body/auth | Discovery khác execution |
| GraphQL 1 URL được quét | Operations/resolvers chưa được test | GraphQL coverage gap |
| Scanner login 200 nhưng /me trả anonymous | Session/cookie không được giữ | AUTH_INCOMPLETE |
| Scanner có token A nhưng gửi request dưới B | Session contamination | Invalid authorization evidence |
| Token hết hạn, scanner tiếp tục 401 | Không có verification/re-auth | AUTH_COVERAGE_GAP |
| SAST thấy một source-to-sink path | Dataflow có thể path chưa thực thi | Needs code/context review |
| SAST bỏ qua custom HTTP wrapper | Source chưa được model | Possible false negative |
| Semgrep báo nhiều helper calls | Cùng root cause hoặc rules quá rộng | Deduplicate/review |
| CodeQL extraction không thành công | Chưa phân tích đúng project | SCAN_INCOMPLETE |
| ZAP thấy raw SQL error | Disclosure hoặc SQLi candidate | Xác minh code/binding, không tự kết luận |
| API trả 403 cho mọi user | Có thể login sai hoặc rule WAF | Positive control bắt buộc |
| BOLA negative case trả 404 | Resource có thể không tồn tại | B/B positive baseline cần có |
| HTTP 200 GraphQL có errors | GraphQL semantics riêng | Kiểm data/errors |
| WebSocket 101 | Chưa test messages | Message coverage gap |
| gRPC transport 200 | grpc-status có thể thất bại | Kiểm trailers/app status |
| JSON scanner báo no issues | App dùng XML/multipart chưa được parse | Data-format gap |
| ZAP passive không tìm SQLi | Không chạy active SQLi probe | NOT_TESTED_BY_PROFILE |
| DAST auth flow redirect production IdP | Sai test realm/redirect URI | STOP, scope policy |
| Scanner bị rate-limited 429 | Request budget vượt giới hạn | Tool/profile mismatch, no brute force |
| ZAP active thay đổi dữ liệu giả | Destructive side effects của test | Reset fixture/rollback |
| Report chứa JWT/PII | Artifact governance sai | Restrict/redact, incident nếu cần |
| Tool score cao nhưng hard gate data privacy fail | Điểm không bù policy violation | Reject/non-adopt |
| Tool A/B PoC chạy khác commit | Ground truth không tương đồng | Rerun, không so kết quả |
| Một số modules không được build | Language/source coverage gap | Build/extraction remediation |
| Tool không nhận OpenAPI 3.1 construct | Add-on/version chưa hỗ trợ đầy đủ trong profile | Verify versions/test conversion |
| Session A/B share cookie jar | Test kết luận quyền bị nhiễu | Separate contexts and identities |
| Tool dùng 0 alerts = PASS dù login lỗi | CI gate thiếu auth check | INCOMPLETE |
| DAST phản hồi sai qua gateway nhưng SAST đúng | Runtime edge config khác source | Test đúng public boundary |
| DAST thấy URL mới từ SPA nhưng inventory thiếu | Inventory stale | Bổ sung route/operation |
| Scan status PASS nhưng report không có evidence | Không đủ để review findings | Report completeness gap |

### 31.1. Thứ tự khắc phục khi không thấy endpoint

1. Xác nhận **app READY** với đúng build.
2. Kiểm service URL/port và network access của scanner.
3. Kiểm URL có trong inventory và route mapper runtime.
4. Kiểm context include/exclude và redirects.
5. Kiểm user/role/session/CSRF đúng preconditions.
6. Kiểm OpenAPI import và schema version.
7. Kiểm traditional spider có thể thấy route hay cần browser/API importer.
8. Kiểm server logs/trace để biết request đã đến handler.
9. Nếu tool không hỗ trợ protocol, chuyển test harness hoặc ghi gap.
10. Ghi **INCOMPLETE/COVERAGE_GAP** với owner và plan, không tắt gate.

### 31.2. Thứ tự chẩn đoán khi dataflow có false positives

1. Tìm **source, sink, propagation** thật.
2. Kiểm guard/sanitizer với đúng context.
3. Kiểm code path reachable và build deployed.
4. Kiểm branch/feature flag/data type.
5. Kiểm framework/database API có parameterization hoặc encoding thực.
6. Xem tool rule/query model và exclusions.
7. Viết negative control test để chứng minh guard.
8. Chỉ suppress đúng finding với reviewer và evidence, tránh ignore cả directory.

### 31.3. Flow quyết định “0 alerts”

~~~mermaid
flowchart TD
    A["Report: 0 alerts"] --> B{"Scanner ran successfully?"}
    B -- "No" --> I["SCAN_INCOMPLETE"]
    B -- "Yes" --> C{"Target correct and READY?"}
    C -- "No" --> I
    C -- "Yes" --> D{"Auth and role tests passed?"}
    D -- "No" --> U["AUTH_INCOMPLETE"]
    D -- "Yes" --> E{"Operations/methods/protocols covered?"}
    E -- "No" --> G["COVERAGE_GAP"]
    E -- "Yes" --> F{"Required rules/oracles executed?"}
    F -- "No" --> G
    F -- "Yes" --> P["PASS for defined scope, not proof of no vulnerabilities"]
~~~

### 31.4. Phân loại lỗi scanner với lỗi ứng dụng

Để tránh mở vulnerability ticket sai, phân nhóm:

- **Tool/setup failure:** scanner process crash, proxy/cert import lỗi, report không được tạo.
- **Test infrastructure failure:** app/DB/IdP chưa ready, fixture seed sai, gateway không route.
- **Coverage gap:** không có GraphQL import, không login được role admin, không đi tới SPA state.
- **Application security finding:** request với preconditions hợp lệ chứng minh trái policy.
- **Functional bug:** input hợp lệ gây lỗi chức năng nhưng chưa có security impact.
- **False positive:** scanner suy một lỗi không có trong ngữ cảnh với evidence đầy đủ.

## 32. Bài tập tình huống và lời giải

### Bài 1 — Chọn công cụ “nhiều alerts nhất”

**Tình huống:** Công cụ A báo 120 alerts, công cụ B báo 30; manager muốn chọn A.

**Đáp án:** Không đủ. Chuẩn hóa/deduplicate theo vulnerability instances, so TP/FP/FN trên fixtures, depth of evidence, scanner health, auth và endpoint coverage; số lượng alerts có thể do noise.

### Bài 2 — CodeQL chỉ ra đường dữ liệu SQLi

**Tình huống:** Path query thấy request parameter đến JDBC execution.

**Đáp án:** Review query builder, parameter binding và guard trên đúng build. Path tĩnh là tín hiệu, không tự khẳng định endpoint exploitable.

### Bài 3 — Semgrep không thấy endpoint

**Tình huống:** Team hỏi vì sao Semgrep không spider một API mới.

**Đáp án:** Semgrep là SAST, không tự quét HTTP endpoint. Có thể kiểm code của API bằng rules và kết hợp ZAP/test harness để đo endpoint coverage.

### Bài 4 — ZAP import đủ OpenAPI

**Tình huống:** 25 operations nhập thành công nhưng 18 operation POST/PATCH trả 400.

**Đáp án:** Import/discovery không bằng valid execution. Tạo request fixtures/schema/body hợp lệ, authenticated user, rồi đo method execution và security oracle.

### Bài 5 — Browser login có MFA

**Tình huống:** Tool không thể tự hoàn thành flow WebAuthn production.

**Đáp án:** Không bypass MFA trên production. Dùng test IdP/realm và browser/manual-assisted tests hoặc phân tầng API tests; ghi automation gap.

### Bài 6 — Session hết hạn giữa scan

**Tình huống:** 80% requests về sau trả 401 nhưng scanner exit 0.

**Đáp án:** AUTH_COVERAGE_FAILURE; cần login indicators/auth statistics và re-auth test. Exit 0 không đủ PASS.

### Bài 7 — Cookie A được reuse cho user B

**Tình huống:** ZAP ghi request role B nhưng /me vẫn báo user A.

**Đáp án:** Session contamination, invalid evidence. Tách Users/Contexts/cookie stores và xác nhận identity trước mỗi kịch bản.

### Bài 8 — GET của A vào invoice B trả 404

**Tình huống:** Team kết luận không có BOLA.

**Đáp án:** Chưa đủ nếu invoice B không tồn tại. Kiểm B/B positive baseline rồi A/B negative; nếu write, kiểm side effects.

### Bài 9 — Một endpoint, nhiều methods

**Tình huống:** GET /orders được test; báo 100% coverage của /orders.

**Đáp án:** Không. POST/PATCH/DELETE có action và quyền riêng, cần route-method operations cùng role/state scenarios.

### Bài 10 — GraphQL có một URL

**Tình huống:** /graphql được spider một lần nên bảng coverage báo 100%.

**Đáp án:** Sai mẫu số. Dùng query/mutation/field-resolver operations, variables, role/tenant tests.

### Bài 11 — WebSocket 101 được coi test thành công

**Tình huống:** Handshake trả 101 nhưng không gửi message.

**Đáp án:** Chưa test subscription/publish authorization. Ghi message coverage gap và dùng WebSocket-aware harness.

### Bài 12 — gRPC dùng HTTP 200

**Tình huống:** Công cụ nhìn transport 200 nên coi RPC thành công.

**Đáp án:** Phải kiểm **grpc-status** và trailers, service/method/body theo protocol. Có thể cần gRPC-specific tests.

### Bài 13 — ZAP không phát hiện SQLi trong Baseline

**Tình huống:** CodeQL báo SQLi, ZAP Baseline không có alert SQLi.

**Đáp án:** Baseline chủ yếu spider/passive, không tự active SQLi test. Review code, integration tests và chỉ chạy active scan trong lab có phép.

### Bài 14 — Parser JSON không hiểu nested array

**Tình huống:** Scanner gửi JSON nhưng không thay được field items[0].sku.

**Đáp án:** Đánh PARTIAL format capability; cân nhắc API schema/import/custom harness, không tính nested-field security coverage.

### Bài 15 — Truy vấn gRPC không có OpenAPI

**Tình huống:** Nhóm dùng ZAP HTTP spider và báo toàn API đã quét.

**Đáp án:** Đánh TOOL_GAP; tạo protobuf/service-method inventory và gRPC test harness.

### Bài 16 — SAST bỏ qua worker module

**Tình huống:** CodeQL extraction chỉ lấy frontend, không có Java worker.

**Đáp án:** SCAN_INCOMPLETE/COVERAGE_GAP. Sửa build/source extraction; không suy không có worker vulnerabilities.

### Bài 17 — WAF chặn trước handler

**Tình huống:** DAST gửi input lạ, luôn nhận 403 từ WAF.

**Đáp án:** Không chứng minh sink backend an toàn; đó có thể là mitigation. Ghi reachedHandler=false/unknown và xem source review/test riêng theo scope.

### Bài 18 — 100 URL variants của một route

**Tình huống:** Crawler tạo 100 links với ID và query paging khác nhau.

**Đáp án:** Normalize thành route-method và giữ scenarios; không tính 100 endpoints khác nhau.

### Bài 19 — Scorecard ngang điểm

**Tình huống:** A và C cùng 79/100 nhưng C không đạt data privacy hard gate.

**Đáp án:** Chọn theo hard gates trước; C bị loại/đòi mitigation được duyệt dù tổng điểm bằng A.

### Bài 20 — Không có production data trong PoC

**Tình huống:** Developer cho rằng đánh giá giả lập vô nghĩa nếu không copy DB thật.

**Đáp án:** Không cần/không nên copy PII production. Tạo representative synthetic fixtures, giữ schema/state/data classes cần kiểm và xác minh test design.

### Bài 21 — Cảnh báo lỗi SQL ở tài liệu hướng dẫn

**Tình huống:** ZAP thấy stack trace literal trong trang tutorial.

**Đáp án:** Có thể false positive; xác minh response là tài liệu hay runtime error, ghi review evidence.

### Bài 22 — Cùng SQLi do hai SAST tools báo

**Tình huống:** Semgrep và CodeQL báo cùng SQL sink một file.

**Đáp án:** Deduplicate thành canonical instance sau review, giữ hai source evidence; không tăng severity do có hai alerts.

### Bài 23 — Không có inventory

**Tình huống:** ZAP report 200 requests nhưng không biết toàn bộ API gồm bao nhiêu routes.

**Đáp án:** Chưa tính được coverage đáng tin. Tổng hợp OpenAPI, route map, gateway config và traffic inventory trước.

### Bài 24 — Rate limit khóa tài khoản test

**Tình huống:** Active scan dùng một user gửi quá nhiều login requests.

**Đáp án:** Dừng/giới hạn request, tạo test realm policy, không brute-force hay bypass rate limit sản xuất; đánh safety failure/INCOMPLETE.

### Bài 25 — Kết luận từ bảng điểm bán hàng

**Tình huống:** Vendor có điểm cao nhưng chưa thử OAuth custom flow và GraphQL mutations.

**Đáp án:** Ghi NOT_TESTED và tổ chức PoC; không cấp điểm VERIFIED chỉ từ tài liệu.

### Bài 26 — Tool đạt scan nhưng report có JWT

**Tình huống:** Report xuất raw Authorization header lên hệ thống chia sẻ công khai.

**Đáp án:** Vi phạm data governance hard gate. Chặn public artifact, redact/revoke token và đánh giá exposure; chọn công cụ/cấu hình khác nếu không đáp ứng.

## 33. Câu hỏi tự đánh giá

**Câu 1.** Vì sao Semgrep/CodeQL không được chấm 0 chỉ vì thiếu browser login?

**Đáp án:** Vì chúng là SAST; phải đánh giá bằng source/dataflow/query models và CI, còn browser session thuộc DAST/harness.

**Câu 2.** Ba trục đánh giá của bài là gì?

**Đáp án:** Khả năng phân tích dữ liệu, xác thực/duy trì phiên và độ bao phủ endpoint theo đúng operation/role/state.

**Câu 3.** Discovered/imported khác exercised thế nào?

**Đáp án:** Discovered nghĩa scanner biết một operation có thể tồn tại; exercised có HTTP request hợp lệ trên đúng build/role/precondition.

**Câu 4.** Validated khác exercised thế nào?

**Đáp án:** Validated có expected/observed assertions, evidence và kiểm security side effects theo test plan.

**Câu 5.** Vì sao một GET /invoices/{id} không đủ để kiểm BOLA?

**Đáp án:** Cần resource A/B tồn tại, own-positive và cross-tenant-negative controls; với write phải kiểm state.

**Câu 6.** Một scanner có 0 alerts có chứng minh ứng dụng an toàn không?

**Đáp án:** Không; còn scanner health, auth, rules, endpoint/method/data-format coverage và false negatives.

**Câu 7.** Vì sao OpenAPI import không tự là 100% endpoint coverage?

**Đáp án:** Import không đảm bảo HTTP requests hợp schema, login đúng, successful execution hoặc security oracles.

**Câu 8.** GraphQL có bao nhiêu endpoint nếu chỉ có /graphql?

**Đáp án:** URL có thể chỉ một, nhưng security operation denominator phải tính queries, mutations và fields/resolvers theo risk-based inventory.

**Câu 9.** CodeQL path chứng minh điều gì?

**Đáp án:** Một flow tiềm năng theo mô hình tĩnh, chưa tự chứng minh runtime exploitability.

**Câu 10.** Taint sanitizer model sai gây hậu quả nào?

**Đáp án:** Có thể tạo false negative nếu coi dữ liệu chưa được bảo vệ là đã sanitized, hoặc false positive nếu bỏ qua guard thật.

**Câu 11.** Session login thành công rồi luôn 401 cần xử lý sao?

**Đáp án:** AUTH_INCOMPLETE; kiểm cookie/header management, auth verification, re-auth và job user context.

**Câu 12.** Khi auth có MFA production, có được tự tắt không?

**Đáp án:** Không; dùng test identity realm/manual-assisted flow được phép và ghi rõ gap.

**Câu 13.** Một WebSocket handshake 101 có bao phủ message-level auth không?

**Đáp án:** Không; subscription, publish và session change cần tests riêng.

**Câu 14.** Precision và recall đo gì?

**Đáp án:** Precision là tỷ lệ alerts đúng trong alerts được báo; recall là tỷ lệ positive fixtures được phát hiện.

**Câu 15.** Có nên dùng 75% recall từ sandbox để khẳng định toàn Internet không?

**Đáp án:** Không; con số chỉ áp cho bộ fixtures, scope, rule pack và test conditions.

**Câu 16.** Data privacy hard gate thất bại thì điểm tổng 95/100 có đủ không?

**Đáp án:** Không; phải reject hoặc có phương án tuân thủ được duyệt trước.

**Câu 17.** ZAP Baseline và active DAST khác ra sao?

**Đáp án:** Baseline spider và passive analysis; active DAST gửi các payload kiểm thử có thể thay state, cần approval và sandbox.

**Câu 18.** Một response 403 cho mọi user có nghĩa guard tốt không?

**Đáp án:** Chưa; có thể tất cả sessions lỗi. Cần positive authorized baseline để negative test có nghĩa.

**Câu 19.** Tiêu chí nào giúp phân biệt tool failure với vulnerability?

**Đáp án:** Scanner status, environment readiness, authentication verification, request handler reachability và evidence về policy.

**Câu 20.** Khi nào nên thêm tool thay vì thay scanner hiện có?

**Đáp án:** Khi bề mặt/giao thức hoặc oracle chưa được tool hiện có hỗ trợ (gRPC, GraphQL fields, BOLA, SPA browser flow), và integration harness bổ trợ phù hợp hơn.

## 34. Checklist đánh giá khả năng dữ liệu, xác thực và endpoint

### A. Yêu cầu và phạm vi

- [ ] Đã xác định ứng dụng, source commit/build, framework/language và environments.
- [ ] Đã mô tả trust boundaries, data classifications và loại rủi ro cần phát hiện.
- [ ] Đã ghi các protocol bắt buộc: REST/JSON, XML, GraphQL, WebSocket, gRPC hoặc async.
- [ ] Có API/route-method inventory, kể cả admin/feature-flag routes.
- [ ] Có định nghĩa auth methods, roles, tenants và required security scenarios.
- [ ] Có xác định scan targets/paths/methods được phép và excluded endpoints.
- [ ] Có thời hạn/CPU/request-rate budget cho từng loại test.
- [ ] Có must-have hard gates trước khi chấm điểm có trọng số.
- [ ] Scope/identity/test data đều được cấp quyền và không chứa PII thật.

### B. SAST data-analysis

- [ ] Semgrep/CodeQL chạy được trên đúng ngôn ngữ, module, build/extraction.
- [ ] Tool version, rule/query pack và exclusions được lưu.
- [ ] Bộ positive/negative code fixtures có ground truth độc lập.
- [ ] Rule nhận diện HTTP/queue/DB sources theo yêu cầu.
- [ ] Rule hiểu SQL/HTML/HTTP-client/command sinks liên quan.
- [ ] Đã test propagation qua helper, fields và custom libraries.
- [ ] Sanitizers/barriers được review, không chỉ kiểm tên hàm.
- [ ] Đã so false positives và false negatives trên fixtures phù hợp.
- [ ] Path evidence được lưu để reviewer kiểm source→sink.
- [ ] Đã phân biệt test-only và deployed code.
- [ ] Không coi scan extraction fail là không có vulnerability.
- [ ] SAST finding được liên kết với dynamic validation nếu cần.

### C. DAST data-analysis và format support

- [ ] HTTP requests/response thực đã được ghi đúng source build.
- [ ] Query/path/header/cookie/form/JSON body fields được thử có kiểm soát.
- [ ] Nested JSON arrays, missing/null/wrong types được thử.
- [ ] Multipart/file upload chỉ với test file và quota an toàn.
- [ ] XML/GraphQL payloads được test khi thuộc scope.
- [ ] SPAs được khám phá bằng browser/client crawler/harness phù hợp.
- [ ] WebSocket/gRPC được dùng protocol-specific tools nếu core scanner thiếu.
- [ ] Error response, redirects và headers được đối chiếu final gateway behavior.
- [ ] Có evidence request/response và security assertions, không chỉ report count.
- [ ] Test body/field mutation không làm hỏng authentication/CSRF bất ngờ.
- [ ] Không chạy active DAST ngoài scope hoặc tác động vào dữ liệu thật.
- [ ] Không dùng status 500 tự động làm bằng chứng SQLi.

### D. Authentication và authorization

- [ ] Context/login/Users/session management được cấu hình đúng.
- [ ] Authentication Tester hoặc test harness xác nhận identity thật.
- [ ] Positive /me và own-resource requests đạt trước scanner run.
- [ ] Scanner biết phát hiện logout/session expiry.
- [ ] Re-auth/token refresh hoạt động trên test realm hoặc gap được ghi.
- [ ] A/B identities có cookie/token stores tách biệt.
- [ ] Không hard-code password/JWT trong repository/plan/report.
- [ ] OAuth/OIDC redirect và scopes nằm trong test IdP hợp pháp.
- [ ] Không bỏ qua MFA/CSRF chỉ để scan chạy.
- [ ] Có test anonymous vs viewer/editor/admin roles.
- [ ] Có test cross-tenant A/B và object/resource ownership.
- [ ] Kiểm no side effects cho requests write bị từ chối.
- [ ] Nếu chỉ manual authentication, báo rõ re-auth automation limitation.
- [ ] Không coi mỗi request 401 là private endpoint exercised thành công.

### E. Endpoint discovery/coverage

- [ ] Inventory được tổng hợp từ OpenAPI, route map, GraphQL schema và runtime evidence.
- [ ] Dùng route templates thay vì đếm từng path ID/query variant.
- [ ] Đếm HTTP methods riêng biệt.
- [ ] GraphQL operations/fields không bị gộp thành chỉ một URL.
- [ ] WebSocket messages và gRPC methods có inventory riêng nếu cần.
- [ ] Có discovered/imported metrics với mẫu số rõ.
- [ ] Có executed route-method metrics từ HTTP traces.
- [ ] Có validated security scenario metrics với assertions.
- [ ] Có risk-weighted coverage nếu chính sách yêu cầu và weights đã duyệt.
- [ ] Các route ngoài scope có nhãn EXCLUDED_BY_POLICY cùng phương án thay thế.
- [ ] Các endpoint không thuộc build đang chạy có nhãn NOT_DEPLOYED.
- [ ] OpenAPI import không tự được tính validated.
- [ ] SPA/async/feature flags và authorization states được xem xét.
- [ ] Coverage gap có owner, kế hoạch và hạn xử lý.
- [ ] Có phương pháp đối chiếu scanner history với gateway/app route evidence.

### F. Scorecard, governance và CI/CD

- [ ] So các công cụ ở cùng scan mode, commit, credentials và test budget.
- [ ] Hard gates cho safety/privacy/auth/required protocols áp dụng trước điểm.
- [ ] Bảng SAST được chấm theo SAST tasks, DAST theo DAST tasks.
- [ ] Ratings 0–5 có test case và restricted evidence link, không chỉ marketing.
- [ ] Tính điểm đúng trọng số, ghi assumptions, reviewers và phiên bản.
- [ ] Có canonical finding dedup để tránh đếm alerts trùng.
- [ ] False positive dismissals được review và scoped.
- [ ] CI phân biệt PASS, FAIL, REVIEW, INCOMPLETE, COVERAGE_GAP.
- [ ] Scanner health, report parsability và authentication verified là gate.
- [ ] Không coi scanner lỗi hoặc không login được là 0 findings.
- [ ] Artifacts và log có ACL, redaction, retention, không lộ PII/tokens.
- [ ] Có policy cho test secrets, test account rotation và scope.
- [ ] Có service owner, security triager và CI/platform owner.
- [ ] Có lịch cập nhật scanner, add-ons, rule packs và custom test fixtures.
- [ ] Sau fix, chạy retest đúng build và kiểm không tái xuất hiện.
- [ ] Tổng kết PoC nêu rõ năng lực VERIFIED, PARTIAL, UNSUPPORTED, NOT_TESTED.
- [ ] Quyết định chọn tool stack có người phê duyệt và tiêu chí review lại.

## Tài liệu tham khảo

- [Semgrep — Taint analysis overview](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, propagation, sanitizers và taint mode.
- [Semgrep — Writing custom rules](https://semgrep.dev/docs/writing-rules/overview/) — rules, pattern matching và cơ sở kiểm chất lượng rule.
- [CodeQL — Analyzing data flow in Java and Kotlin](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/) — local/global dataflow, taint tracking và path queries.
- [CodeQL — Analyzing data flow in JavaScript and TypeScript](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-javascript-and-typescript/) — source/sink analysis trong frontend/backend JS.
- [CodeQL Documentation](https://codeql.github.com/docs/) — queries, CI, extraction và SARIF.
- [OWASP ZAP — Authentication Methods](https://www.zaproxy.org/docs/desktop/start/features/authmethods/) — cơ chế xác thực trong Context.
- [OWASP ZAP — Users](https://www.zaproxy.org/docs/desktop/start/features/users/) — Users, session và authenticated requests.
- [OWASP ZAP — Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/) — auto-detect, browser/client script, diagnostics và Authentication Tester.
- [OWASP ZAP — Authentication Tester](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/auth-tester/) — thiết lập và xác minh login.
- [OWASP ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — kiểm logged-in/logged-out states.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan, context, jobs và CLI.
- [OWASP ZAP — Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — cấu hình auth và kiểm statistics.
- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — import/scan REST APIs.
- [OWASP ZAP — OpenAPI Automation](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) — openapi job và targetUrl.
- [OWASP ZAP — GraphQL Automation](https://www.zaproxy.org/docs/desktop/addons/graphql-support/automation/) — import GraphQL schema/operations.
- [OWASP ZAP — Spider Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — traditional spider và giới hạn.
- [OWASP ZAP — Requestor Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-requestor/) — requests cụ thể và responseCode.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — lập phạm vi và phương pháp kiểm thử.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — đối chiếu API authz và asset inventory.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — chuẩn mô tả REST API operations.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — methods, statuses và response semantics.
- [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html) — bearer credentials và WWW-Authenticate.
- [GitHub — Code scanning documentation](https://docs.github.com/en/code-security/code-scanning) — SARIF/alerts và tích hợp triage theo repository.

**Ghi nhớ:** **lựa chọn công cụ dựa trên năng lực được chứng minh trong môi trường của mình**, không dựa vào số lượng rules hay alerts trên brochure. **SAST** chứng minh khả năng phân tích source→sink, **DAST** chứng minh request/response và runtime behavior trong một bối cảnh xác thực cụ thể, còn **endpoint coverage** phải có inventory, mẫu số route-method-role-state và security oracles. Một URL được import không đồng nghĩa đã được test; một login thành công không chứng minh re-auth hoặc tenant isolation; một report 0 alerts không chứng minh 0 vulnerabilities. Chọn **tổ hợp Semgrep, CodeQL, ZAP và security test harness** theo hard gates và scorecard có evidence, rồi duy trì scan health, privacy, triage và CI/CD regression.
