# DAST không thấy lỗi vì crawler chỉ đến trang đăng nhập

Một pipeline DevSecOps báo cáo **“OWASP ZAP: 0 High, 0 Medium; scan completed”** sau vài phút. Dashboard CI chuyển xanh và nhóm chuẩn bị triển khai. Tuy nhiên, khi mở HTTP History, gần như toàn bộ traffic chỉ là **GET /login**, **GET /assets/login.js**, **POST /login** thất bại hoặc **302 redirect về /login**. Các API sau xác thực, nơi chứa dữ liệu nhạy cảm và có thể chứa lỗi phân quyền, **chưa hề được crawler gọi bằng phiên hợp lệ**.

**Không phát hiện lỗ hổng trong trường hợp này không chứng minh ứng dụng an toàn.** Đó là **coverage gap** do scanner chưa đạt authenticated crawl/execution. Trước khi tăng mức active scanning hoặc thêm payload, phải tìm vì sao chỉ thấy login, thiết lập phép kiểm xác thực có bằng chứng, và sửa chính sách CI không được tự PASS khi các private handlers chưa được kiểm.

Bài **“DAST không thấy lỗi vì crawler chỉ đến trang đăng nhập”** thuộc chương **Tình huống thực tế** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun tập trung vào **phân biệt SAST và DAST; kiểm chứng lỗ hổng với Semgrep, CodeQL, OWASP ZAP và CI/CD**. Bài tái dựng **một tình huống giả lập** theo quy trình điều tra sự cố có thể kiểm toán, rồi thiết kế biện pháp khắc phục, regression tests và quality gates.

**Kết quả học tập:** Sau bài, người học có thể:

1. Giải thích tại sao **scan completed** và **0 alerts** không bằng **private API coverage**.
2. Phân tích **302/303→login**, **401/403**, Cookie, Set-Cookie, CSRF, Authorization, session expiry và redirects.
3. Kiểm **ZAP Context, User, authentication method, verification, session management và job user selection**.
4. Chọn **Authentication Tester, Browser-Based/Client Script Authentication, Client Spider, OpenAPI import và Automation Framework** đúng phiên bản.
5. Dùng **positive controls** và **negative controls** để xác minh login và authorization.
6. Đo **inventory/discovery/import/execution/validation** theo route–method và role–tenant–owner–state.
7. Chặn **false-green CI** khi session, scan health hay coverage không đạt.
8. Bổ sung SAST **Semgrep/CodeQL** trên source khi runtime coverage có khoảng trống, không coi SAST thay DAST.
9. Viết **incident timeline, root-cause analysis, runbook, coverage report và regression plan**.
10. Thực hành với test realm, fake data và phạm vi đã được chủ hệ thống phê duyệt.

> **Phạm vi an toàn:** Mọi domain **example.test**, tài khoản, token marker, số liệu và log trong bài đều là **giả lập**. Chỉ quét ứng dụng staging/sandbox được cấp quyền, dùng fake tenant data, time/rate budget, exclusions và stop conditions. Không chạy active scan trên production, identity provider bên thứ ba hoặc các endpoint không được cho phép. Các cấu hình/lệnh chỉ là tài liệu để người học đối chiếu phiên bản và thực hành trên lab hợp lệ; **không có scanner, code thực tế hoặc network request nào được chạy trong nhiệm vụ viết tài liệu này**.

## 1. Bối cảnh giả lập: Billing Portal nhiều tenant

Đội phát triển quản lý frontend SPA và backend Java/Spring REST API.

~~~text
Frontend: https://portal.example.test
Backend:  https://api.example.test
Test IdP: https://idp.example.test
Environment: isolated staging only

Test identities:
  viewer-A: tenant-A, role viewer
  editor-A: tenant-A, role editor
  viewer-B: tenant-B, role viewer
  admin-A:  tenant-A, role tenant-admin

Synthetic resources:
  invoice-A1 -> tenant-A, marker A_ONLY_TEST
  invoice-B1 -> tenant-B, marker B_ONLY_TEST
~~~

### 1.1. Tài sản và quyền cần kiểm

| Operation | Cần đăng nhập? | Yêu cầu kiểm trong lab |
|---|---|---|
| GET /login | Không | Public login page |
| POST /login | Không trước khi login | Tạo phiên test |
| GET /app | Có | SPA shell sau login |
| GET /api/v1/me | Có | Nhận dạng user/tenant |
| GET /api/v1/invoices | Có | Filter theo tenant |
| GET /api/v1/invoices/{id} | Có | Object-level authorization |
| PATCH /api/v1/invoices/{id} | Editor + ownership | Chỉ fixture draft |
| POST /api/v1/exports | Role theo policy | Sandbox export job |
| GET /api/v1/exports/{jobId} | Job owner | Trạng thái export |
| GET /api/v1/admin/audit | Tenant admin | Function-level access |

Mẫu số để tính coverage phải đến từ **API inventory độc lập** như OpenAPI, Spring route map, gateway và service owner. Nếu crawler chỉ thấy login, các private operations **không được xóa khỏi mẫu số**.

### 1.2. Kiến trúc và dòng dữ liệu

~~~mermaid
flowchart LR
    CI["CI/CD runner"] --> ZAP["OWASP ZAP"]
    ZAP --> WEB["Billing SPA"]
    ZAP --> API["Java/Spring API"]
    WEB --> IDP["Test IdP"]
    WEB --> API
    API --> DB["Synthetic tenant database"]
    ZAP --> REP["DAST report"]
    SCM["Source code"] --> SAST["Semgrep/CodeQL"]
    SAST --> REP
    REP --> GATE["Independent policy gate"]
~~~

Scanner truy cập /login không có session sẽ thấy phần public, còn /app và /api/v1/invoices bị middleware chuyển hướng/deny. Trang login không có findings là kết quả có thể xảy ra **ngay cả khi private API có lỗi**.

## 2. Tín hiệu đầu tiên: báo cáo sạch nhưng chỉ thấy login

### 2.1. CI output ban đầu — số liệu minh họa

~~~text
Job: dast-nightly
Target: https://portal.example.test
ZAP status: completed
Elapsed: 00:04:13
Requests: 138
Site tree nodes: 9
Alerts: high 0, medium 0, low 1
Security decision: PASS   <-- WRONG POLICY
~~~

### 2.2. Các HTTP requests đã ghi — log giả

| Thời điểm | Request | Status | Tín hiệu |
|---|---|---|---|
| T+00:03 | GET / | 302 | Redirect tới login |
| T+00:05 | GET /login | 200 | Trang public |
| T+00:07 | GET /assets/login.js | 200 | Static JS |
| T+00:09 | POST /login | 401 | Login thất bại |
| T+00:12 | GET /app | 302 | Session không hợp lệ |
| T+00:16 | GET /api/v1/me | 401 | Không xác minh được danh tính |
| T+00:18 | GET /api/v1/invoices | 302 | Chuyển về login |
| T+00:22 | GET /login | 200 | Crawler lặp |
| T+00:29 | GET /assets/login.css | 200 | Static CSS |
| T+04:12 | Scan ended | — | Không có protected handler evidence |

**Bài toán không nằm ở alert count.** HTTP History chưa có một lần /me trả identity đúng, chưa có own-resource positive control và chưa thấy API handler trả dữ liệu cho test account. Scanner chưa tiếp cận vùng cần kiểm.

### 2.3. Năm câu hỏi cấp cứu

1. **Target nào được yêu cầu kiểm?** Có inventory chính thức của private routes không?
2. **Crawler thực tế gửi requests nào?** Có chủ yếu là /login và assets không?
3. **Có identity nào thật sự được xác minh?** /me trả viewer-A/tenant-A hay 401?
4. **Job nào chạy?** Spider/passive/active, có user được chọn không?
5. **Gate vì sao PASS?** Dựa exit code và 0 alerts hay coverage/security oracles?

Không bật active scanning mạnh hơn chỉ để có findings; sửa **reachability, authentication và coverage verification** trước.

## 3. Scan completed khác scanning đủ phạm vi

~~~mermaid
flowchart LR
    END["Automation job completed"] --> REPORT["Report generated"]
    REPORT --> ZERO["0 alerts"]
    ZERO --> FALSE["False inference: secure app"]
    END --> TRAFFIC["History/auth statistics"]
    TRAFFIC --> GAP["Login-only coverage gap"]
    GAP --> FIX["Fix context/login/crawler + CI policy"]
~~~

Năm khái niệm khác nhau:

- **Tool health:** scanner có chạy hết đúng phiên bản/config không?
- **Discovery coverage:** crawler/importer nhìn thấy bao nhiêu route-method?
- **Authenticated execution coverage:** bao nhiêu operation chạm handler dưới phiên hợp lệ?
- **Security validation coverage:** có bao nhiêu kịch bản role/resource/state với expected/observed assertion?
- **Detection quality:** checks phù hợp có chạy trên request hợp lệ và findings được triage không?

### 3.1. Ví dụ đo định lượng

~~~text
In-scope operation inventory: 18
Crawler discovered/imported: 2
Authenticated operations exercised: 0
Authorization scenarios validated: 0 out of 24

Discovery coverage = 2 / 18 = 11.1%
Authenticated execution = 0 / 18 = 0%
Authorization validation = 0 / 24 = 0%
Alerts = 0
Verdict: AUTH_COVERAGE_GAP, NOT security PASS.
~~~

Số liệu hoàn toàn giả. Tách **public** và **protected** denominators để không cho assets/login làm tăng sai phạm vi private.

### 3.2. Bảng trạng thái đúng

| Trạng thái | Ý nghĩa |
|---|---|
| INVENTORIED | Operation nằm trong danh mục cần kiểm |
| DISCOVERED | Crawler/import nhận diện route-method |
| AUTH_FAILED | Request bị chặn trước protected handler |
| EXERCISED | Request hợp lệ chạm đúng handler và identity |
| VALIDATED | Có security assertion và bằng chứng |
| EXCLUDED_BY_POLICY | Không được phép quét; có alternative test |
| INCOMPLETE | Tool/auth/scan/report chưa đủ |
| NO_FINDING_IN_TESTED_SCOPE | Checks đã chạy không báo issues trong scope đã thử |

Một GET /me trả 401 **không phải authenticated execution**, nhưng có thể là expected negative assertion trong test anonymous riêng. Không đánh mọi 401 là lỗ hổng.

## 4. Thu thập bằng chứng ZAP thay vì đọc mỗi alert count

| Nguồn | Cần quan sát | Sai lầm |
|---|---|---|
| Automation Framework logs | Job success/warnings, duration, timeouts | Job complete = authenticated |
| HTTP History | Methods, response status, Location, headers | Chỉ đếm requests |
| Sites tree | Branches, discovered URLs | Được liệt kê = được audit |
| Context | Scope include/exclude, auth method | Regex loại API |
| Users | Test user thuộc đúng context? | User tồn tại nhưng job không chọn |
| Authentication Tester | Login được, session xác định? | Chỉ nhìn trang /login HTTP 200 |
| Authentication Statistics | loggedin/loggedout/unknown/noindicator theo component | Indicator sai gây false confidence |
| Cookies/session | Domain/Path/SameSite/Secure, refresh | Browser login = ZAP login |
| API identity | /me đúng user/tenant và content type? | HTML login 200 giả API success |
| Browser/network | JS route/SPA fetch, errors | Traditional spider đủ với SPA |
| Scan plan | Spider/Client Spider/activeScan, user/scope | Có crawler, không có audit |
| Report | SHA/config/run IDs và file timestamps | Nhầm stale report |

### 4.1. Evidence bundle tối thiểu

~~~yaml
# Internal incident evidence model; NOT a native ZAP plan.
investigationId: "LOGIN-ONLY-DAST-DEMO"
targetBuild: "DEMO-SHA"
zapVersion: "RECORD_REAL_VERSION"
planHash: "RECORD_REAL_HASH"
scanId: "RECORD_REAL_SCAN_ID"
context: "billing-staging"
userConfigured: "viewer-A"
userUsedBySpider: "UNKNOWN"
authProbe:
  path: "/api/v1/me"
  expectedIdentity: "viewer-A / tenant-A"
  actualStatus: 401
discoveredProtectedOperations: 0
scanResult: "INCOMPLETE_AUTHENTICATED_COVERAGE"
evidenceRefs: ["restricted://scan-history", "restricted://auth-stats"]
~~~

Không lưu session cookies, JWT hoặc mật khẩu thật trong report, chat, repository hay build log. Ghi có/không có header hoặc identity result với redaction.

## 5. Xây timeline điều tra: triệu chứng, giả thuyết, nguyên nhân

### 5.1. Timeline minh họa

| Mốc | Sự kiện | Chứng cứ |
|---|---|---|
| 09:00 | Build thay login UI | Deploy SHA |
| 09:03 | DAST nightly bắt đầu | CI run |
| 09:04 | Crawler chỉ thấy /login | ZAP History |
| 09:05 | POST login trả 401 | Redacted trace |
| 09:08 | Gate xanh dựa 0 alerts | CI script |
| 09:23 | QA thấy /invoices không được gọi | Inventory diff |
| 09:32 | Login thủ công với test identity thành công | Controlled browser |
| 09:44 | ZAP job thiếu chọn user hoặc auth verification | Config/log review |
| 10:25 | Sửa auth config trong test plan | Authentication Tester |
| 10:48 | /me và private handlers được exercise | Test telemetry |
| 11:15 | Rerun restricted DAST | New scan ID |
| 11:40 | CI có auth/coverage gate | Reviewed policy |

**Không phải incident thật.** Các mốc và root cause giả định dùng để rèn quy trình điều tra: tách những gì quan sát được và những gì đang được kiểm chứng.

### 5.2. Các giả thuyết phải kiểm lần lượt

~~~text
Target reachable?
  -> /login present?
  -> manual login on lab succeeds?
  -> ZAP itself obtains a session?
  -> session remains valid during crawl?
  -> job actually uses configured user?
  -> private route-method operations discovered?
  -> requests hit intended handler with valid body?
  -> active/passive checks applied as authorized?
  -> report belongs to expected build?
  -> business security oracles validated?
~~~

Một redirect về /login có thể vì thiếu cookie, scope, route guard, WAF, expired token hoặc SSO mismatch; không suy ra ngay đó là lỗi của scanner hay target.

## 6. Phân loại các nguyên nhân login-only crawl

| Nhóm | Triệu chứng | Kiểm phân biệt |
|---|---|---|
| Không có auth config | Spider anonymous | Context auth/User |
| Có user nhưng job không chọn | Mọi request anonymous | AF spider user parameter |
| Test credential sai | Login 401 | Authentication Tester |
| Flow nhiều bước/SSO | Login dừng giữa chừng | Browser-based/Client Script |
| CSRF token động | Replay login 403 | Token và session flow |
| Cookie Domain/Path/SameSite/Secure | Browser login nhưng crawler mất session | Redacted Cookie/Set-Cookie |
| Token nằm localStorage | API bearer vắng | Browser client JS/Authorization |
| Logged-in regex sai | false loggedin | Negative control logged-out page |
| Logged-out regex sai | logout không bị phát hiện | Status response chính xác |
| Refresh/token expired | Mid-scan 401 | Re-auth/lifetime telemetry |
| WAF/rate limit | 429/challenge page | Throttling/approved staging |
| MFA/CAPTCHA | Automation không xong | Test IdP và approved auth method |
| Context include/exclude sai | /app/API out of scope | Match regex từng route |
| IdP redirect ngoài network | Auth incomplete | Approved IdP connectivity |
| SPA traditional crawler | Ít JS routes | Client Spider/API import |
| Thiếu API schema | UI không gọi endpoints hiếm | OpenAPI/route inventory |
| Feature flag/role hạn chế | Menu private không xuất hiện | Identity và flags |
| TLS/proxy routing lỗi | HTTPS handshake fails | Cert/network logs |
| Test data chưa seed | UI không có link chi tiết | Synthetic fixtures |
| Chỉ passive scan | Không có active findings | Scan policy / approval |

**Không phải mọi case đều là lỗi bảo mật ứng dụng**. Có trường hợp scanner configuration hoặc environment không đáp ứng; có trường hợp app chặn anonymous đúng policy. Kết luận phải dựa bằng chứng.

## 7. Đọc HTTP redirect, 401 và HTML login trả 200

### 7.1. Redirect do chưa có session

~~~http
GET /app HTTP/1.1
Host: portal.example.test
Accept: text/html
~~~

~~~http
HTTP/1.1 302 Found
Location: /login?next=%2Fapp
Cache-Control: no-store
~~~

Nếu request /app liên tục bị redirect, chưa chứng minh đã đến private SPA. Xem session và redirect chain trước.

### 7.2. API trả 401

~~~http
GET /api/v1/invoices HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"AUTHENTICATION_REQUIRED"}
~~~

Đây là **auth boundary**, chưa phải invoice handler executed. 10.000 requests đều bị 401 không tương đương 10.000 private security checks.

### 7.3. Trang login trả 200 tại API URL

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Sign in</title>...</html>
~~~

Chỉ dựa status 200 có thể tạo false-positive coverage. Phải kiểm Content-Type, JSON schema, /me identity và fixture marker. Đối với GraphQL, HTTP 200 còn có thể bao chứa **errors**.

### 7.4. 403 không luôn là failure

Viewer-A GET hóa đơn tenant B trả 403/404 có thể là kết quả đúng **nếu** viewer-A GET A1 thành công, viewer-B GET B1 thành công, resource tồn tại và không có data/side effects. Nếu cả positive controls đều 401/403, negative assertion **không hợp lệ**.

## 8. Browser login thành công không đồng nghĩa ZAP job đã login

Một browser thủ công có thể giữ cookie, localStorage, PKCE/nonce, SSO state, CSRF hidden input và MFA challenge; ZAP job dùng **Context/User/session handling** khác.

### 8.1. Ba phương pháp hợp lệ theo tình huống

1. **Context-based authentication:** ZAP biết login method, user, session management, verification; job phải chọn user.
2. **Manual/header-based:** cung cấp test token có vòng đời/refresh được quản trị và secrets đúng scope.
3. **Browser-based/Client Script:** thực hiện login flow có JS, SSO, nhiều bước theo công cụ/version được hỗ trợ.

Không dùng production MFA bypass. Thiết kế **test realm** hoặc manual-assisted scan trong phạm vi được phê duyệt nếu flow tự động không phù hợp.

### 8.2. Phải chọn user ở job

ZAP Automation Framework spider job có tham số **user**. Có user trong context nhưng job không gắn user **không đủ** chứng minh crawler được xác thực. Cần kiểm cả spider, Client Spider, active scan hoặc requestor job theo mode thực và quyền.

## 9. Positive và negative controls cho authenticated scan

| Kiểm | Kỳ vọng | Ý nghĩa |
|---|---|---|
| Login handshake | Test session/token mới | Auth flow |
| GET /api/v1/me | JSON userId=viewer-A, tenant-A | Identity confirmed |
| GET own A1 | 200 + A_ONLY_TEST | Own handler reached |
| GET own B1 bằng viewer-B | 200 + B_ONLY_TEST | Resource B exists |
| GET B1 bằng viewer-A | 403/404, không lộ B | Cross-tenant denied |
| Mid-scan /me | Vẫn viewer-A trong tenant-A | Re-auth/session health |
| Expired token | Expected rejection | Negative auth control |
| Request without session | Expected denied | Anonymous boundary |

Một **/me positive** chưa đủ chứng minh mọi role/tenant authorization, nhưng là **điều kiện tối thiểu** trước khi gọi protected DAST execution thành công.

### 9.1. Đừng ghi raw test tokens

JWT/cookie là credentials. Dù chỉ là test tokens, có thể làm side effects; lưu **present, valid, identity marker, expiry time** thay vì giá trị. Mọi request/response evidence cần restricted ACL.

## 10. Hai nguyên nhân phải sửa: cấu hình job và chính sách CI

**Triệu chứng:** DAST thấy 0 vấn đề trong vùng private.

**Nguyên nhân trực tiếp có thể xác minh:** Spider không chọn user, không duy trì được phiên hoặc chọn crawler không đi qua SPA/API.

**Nguyên nhân hệ thống:** CI chỉ xét **scan complete + zero High alerts**, không có **auth smoke, route-method execution floor và security oracle checks**.

~~~mermaid
flowchart TD
    U["User not selected or login broken"] --> L["Login-only crawl"]
    L --> NO["Private API not exercised"]
    NO --> ZERO["0 scanner alerts"]
    ZERO --> PASS["False-green release"]
    G["No auth/coverage gate"] --> PASS
    U --> FIX["Fix Context/User/session"]
    G --> POLICY["Fail-closed CI health+coverage gate"]
~~~

Sửa authentication mà **không sửa CI gate** khiến vấn đề tái diễn khi token hết hạn, UI login đổi, proxy scope sai hoặc engine/browser không khởi chạy.

## 11. ZAP Context: ranh giới kỹ thuật cho mục tiêu, login và user

**Context** của ZAP tập hợp URL patterns, authentication, session management, verification và users. Khi API có nhiều domain hoặc SSO, phải hiểu từng URL có thuộc Context để scanner quản lý auth hay không.

### 11.1. Các quyết định khi tạo Context

- **Tên:** billing-staging, có owner và phiên bản plan.
- **URLs:** chỉ portal, API và các host được chủ hệ thống cho phép.
- **Include regex:** khớp đúng scheme/host/port/path production-equivalent của staging.
- **Exclude regex:** destructive/admin operations chưa được phê duyệt; không loại luôn root API.
- **Authentication method:** browser, client script, form/JSON/script/manual/OAuth2 theo phiên bản và app.
- **Session management:** cookie/header/script, hoặc autodetect khi được add-on hỗ trợ.
- **Verification:** indicator và/or polling URL có phép kiểm dương/âm.
- **Users:** viewer-A, viewer-B, editor-A hoặc các test roles cần thiết.
- **Scan jobs:** spider, Client Spider, requestor, import, activeScan được cấu hình đúng user.

### 11.2. Regex sai có thể loại toàn bộ vùng cần kiểm

| Include pattern | Hiệu quả | Rủi ro |
|---|---|---|
| Chỉ portal.example.test/login | Crawler chỉ vào login | Bỏ /app và API |
| Chỉ portal.example.test | Bao SPA host | api.example.test có thể ngoài scope |
| API host sai scheme hoặc port | Không khớp URLs thực | Import/crawl không exercise |
| Regex quá rộng cả IdP production | Thêm mục tiêu không được phép | Vi phạm scope |
| Exclude /api/v1/.* | Bỏ tất cả API | Không có private findings |

Không nên dùng regex khớp **mọi hostname** để sửa nhanh một lỗi login; nó có thể khiến active scan gửi requests tới IdP, redirect và third-party domains không được cấp quyền.

### 11.3. Chẩn đoán theo URL cụ thể

~~~text
Check these URLs independently:
  https://portal.example.test/login
  https://portal.example.test/app
  https://api.example.test/api/v1/me
  https://api.example.test/api/v1/invoices
  https://idp.example.test/authorize    (login flow only, if approved)

For each, record:
  included in Context? yes/no
  allowed for crawling? yes/no
  allowed for active scanning? yes/no
  auth session should be attached? yes/no
  response and identity under expected test user
~~~

Một IdP có thể cần thiết trong **quy trình login**, nhưng không có nghĩa nó là target **crawl/audit**. Phân biệt **authentication dependency** với **authorized scan target**.

## 12. Thực hành chẩn đoán: ZAP Authentication Tester

Theo tài liệu ZAP **Authentication Helper**, **Authentication Tester** cho phép kiểm liệu ZAP tự đăng nhập và thiết lập session/verification cho một site hay không.

### 12.1. Quy trình thủ công an toàn

1. Chạy ZAP desktop trên máy/lab được phép.
2. Mở **Authentication Tester** theo đường dẫn của phiên bản đang dùng.
3. Chọn login URL **https://portal.example.test/login**.
4. Chọn **Browser Based** (hoặc Client Script nếu flow không tương thích).
5. Cung cấp **test credentials** từ nguồn secrets được cấp quyền, không dán vào tài liệu.
6. Chỉ định test browser có thể khởi chạy; kiểm WebDriver/Firefox nếu dùng headless.
7. Chạy test và quan sát các bước login/redirect/session detection.
8. Kiểm ZAP có nhận ra phương thức session management và verification.
9. Dùng **/api/v1/me** để tự xác minh đúng user/tenant.
10. Thử logout/session expired để kiểm dấu hiệu unauthenticated.
11. Lưu context cho Automation Framework **sau khi** login hoạt động.
12. Dùng context/user đã kiểm trong một scan hẹp, không lập tức bật active scan toàn site.

**Cẩn thận:** Authentication Tester có thể **xóa và tạo lại Context trùng tên** khi được cấu hình theo cách này. Không tùy tiện chạy trên ZAP session đang chứa cấu hình quan trọng chưa backup; ưu tiên test project riêng.

### 12.2. Điều kiện PASS của Authentication Tester

| Thành phần | PASS khi |
|---|---|
| Login page reachable | ZAP browser tải được đúng staging page |
| Username/password flow | Đã đi qua các bước phù hợp |
| Session token/cookie | ZAP xác định và tái sử dụng đúng |
| Login verification | Kết quả dương/âm phân biệt được |
| /me identity | viewer-A/tenant-A đúng trong phiên ZAP |
| Context scope | Protected portal và API nằm trong context |
| Retry/re-auth | Token hết hạn được nhận biết, có quy trình xử lý |
| No side effects | Không tạo dữ liệu thật/ngoài quota |

**Không đánh PASS chỉ vì ZAP tự click nút Sign in.** Nếu login response 200 nhưng /me vẫn 401, authentication chưa hoàn chỉnh.

### 12.3. Khi Browser Based không nhận ra fields

Ứng dụng có thể dùng username ở bước thứ nhất, password ở bước thứ hai, dropdown tenant, hidden input hoặc consent step. ZAP Browser-Based Authentication cho phép mô tả các steps như **AUTO_STEPS, CLICK, CUSTOM_FIELD, USERNAME, PASSWORD, TOTP_FIELD, WAIT** theo add-on/version. Nếu flow không phù hợp, dùng **Client Script Authentication** với test account được phép, chứ không tự tìm cách vượt CAPTCHA/production MFA.

## 13. Authentication verification: phát hiện đúng logged-in và logged-out

Một scanner có thể đăng nhập thành công rồi mất phiên sau 10 phút. Nếu **verification** báo false positive “logged-in” do pattern chung chung, crawler tiếp tục đi tới login page mà không biết.

### 13.1. Chọn chỉ báo có tính phân biệt

**Chỉ báo yếu:**

~~~text
HTML contains "Welcome"
HTTP status == 200
A cookie named session exists
URL does not contain /logout
~~~

Trang login hoặc static HTML cũng có thể chứa Welcome, trả HTTP 200; cookie có thể hết hạn hoặc không tương ứng user.

**Chỉ báo mạnh hơn:**

~~~text
GET /api/v1/me
  when authenticated as viewer-A:
    200 application/json
    userId == viewer-A
    tenantId == tenant-A

  when logged out/expired:
    401 (or documented denial response)
    no protected identity data
~~~

Khi ZAP chỉ hỗ trợ **regex** hoặc **poll strategy** trong phần verification, chọn một marker **đặc thù chỉ xuất hiện khi login**. API /me JSON identity có thể được kiểm **bằng test harness độc lập** nếu regex không đủ để assert nhiều fields.

### 13.2. Positive/negative verification test

| Input | Expected indicator | Thử nghiệm |
|---|---|---|
| Authenticated viewer-A | loggedin | /me returns viewer-A |
| Anonymous | loggedout | /me denies |
| Expired token | loggedout | /me denies |
| Authenticated viewer-B | loggedin, identity B | /me B |
| HTML login returned as 200 | loggedout | Không có identity marker |
| WAF challenge page | unknown/failure | Không nhầm loggedin |
| Gateway 302 loop | failure | Stop/retry config |
| Temporary server 5xx | unknown/incomplete | Không coi là loggedout chắc chắn |

### 13.3. Polling cần kiểm tương tác với session

Verification polling có thể gửi request định kỳ tới URL như **/me**. Nếu cookie Domain/Path không gửi tới API host, polling thất bại dù browser page trên portal vẫn login. Khi đó phải sửa **session propagation/cross-origin auth** theo architecture thay vì đổi regex đến khi luôn “logged-in”.

### 13.4. Đừng bắt buộc pattern cụ thể nếu app không có

Nếu app không có endpoint /me, có thể dùng một **user-specific page** hoặc status endpoint test đã được duyệt. Tốt nhất là thêm một **identity-safe diagnostic** trong staging nếu policy cho phép; không làm lộ PII hoặc tạo backdoor production.

## 14. ZAP Authentication Statistics: đọc đúng các trạng thái

ZAP **Authentication Statistics** có các trạng thái như:

- **loggedin:** tìm thấy logged-in indicator.
- **loggedout:** tìm thấy logged-out indicator.
- **noindicator:** không cấu hình indicator.
- **unknown:** không tìm thấy logged-in lẫn logged-out indicator.
- **loggedinandout:** cả hai cùng xuất hiện; cần xem regex.
- **noauth:** Context không có auth method.
- **nothtml/notsuccess:** response không phải HTML hoặc không phù hợp kiểm indicator theo component.

Statistics có thể phân tách theo **component**, ví dụ **spider, ascan, proxy, manual, auth**.

### 14.1. Cách diễn giải đúng

| Quan sát | Khả năng | Hành động |
|---|---|---|
| spider.loggedout tăng | Crawler đi qua trang login | Kiểm re-auth và session |
| ascan.loggedout tăng | Active scan đang ở trạng thái không login | Không công nhận protected audit |
| loggedin chỉ ở auth component | Login có thể hoạt động lúc đầu | Kiểm spider/ascan riêng |
| noindicator gần như tất cả | Verification chưa cấu hình | Thêm indicator đáng tin |
| unknown cao | Indicator không khớp response | Test logged-in/out evidence |
| loggedinandout > 0 | Regex quá rộng hoặc HTML chứa cả hai | Sửa indicator |
| noauth | Context thiếu auth | Thiết lập auth method |
| nothtml trên JSON API | Có thể là response JSON hợp lệ | Dùng harness /me, không kết luận loggedout |

**Lưu ý:** Stats dựa vào **cách cấu hình indicators và response types**, không tự là một bộ authorization/security assertions hoàn chỉnh. Dùng chúng để phát hiện bất thường và đối chiếu HTTP History, không tính trực tiếp “100% authenticated operations”.

### 14.2. Một báo cáo stats giả lập

~~~text
Before:
  spider.loggedin: 0
  spider.loggedout: 67
  spider.unknown: 11
  ascan.loggedin: 0

After fixing auth and user selection:
  spider.loggedin: 104
  spider.loggedout: 3
  spider.unknown: 8
  ascan.loggedin: 60

Important:
  Need route-method matching and /me checks too.
  Stats alone do not prove all private endpoints exercised.
~~~

Tất cả số giả. Một số có thể không được cung cấp trong mọi version/component; kiểm danh sách actual stats bằng ZAP Internal Statistics/API ở bản đang chạy.

## 15. Chọn phương thức đăng nhập theo loại ứng dụng

| Loại flow | Giải pháp có thể phù hợp trong ZAP | Điểm phải xác minh |
|---|---|---|
| Simple username/password form | Form-based hoặc Browser Based | CSRF/session, field names |
| JSON login trả bearer | JSON-based / header session | Token extraction, refresh |
| Spring Security + cookie | Browser Based + cookie handling | Cookie Domain/Path/SameSite |
| SPA/OIDC multi-step | Browser Based/Client Script | Redirect, PKCE, state, identity |
| SAML with test IdP | Client Script/Browser Based | IdP scope và browser compatibility |
| Multi-factor trong test realm | Supported TOTP field nếu add-on/version phù hợp | Không bypass MFA production |
| OAuth2 client credentials API | API auth strategy/header theo protocol | Scopes/audience/expiry |
| API key của test service | Header-based manual auth | Token rotation/secrets |
| Certificate/mTLS | Scanner/platform networking config | Client cert, TLS trust |
| CAPTCHA challenge | Manual-assisted/test realm strategy | Không cố bypass production |
| Login bằng WebAuthn/passkey | Phụ thuộc ZAP version/integration | Không tự giả support |
| Third-party external identity | Dependency được duyệt cho login | Không audit IdP mặc định |

Các chức năng cụ thể thay đổi theo **ZAP core/add-ons**. Quy tắc chung: **chọn giải pháp ít đặc quyền nhất và kiểm lại bằng identity oracle**, không coi việc đăng nhập thành công thủ công là scanner đã login.

### 15.1. Tránh dán JWT trong Automation YAML

Secret store/CI environment variables có thể cung cấp credentials/token cho run. Không commit password trong config; không in raw Authorization header khi debug. Một manual header cố định có thể hết hạn giữa scan, tạo hiện tượng “đầu scan thấy API, cuối scan lại chỉ /login”.

### 15.2. Không vô hiệu hóa CSRF/SSO của production

Để scan một API staging, có thể tạo **test realm, seeded account, dedicated login flow hoặc integration harness** có quyền theo chính sách; **không** gỡ MFA, giảm CSRF hoặc mở mạng production chỉ để crawler đi sâu. Thay đổi bảo mật chỉ có thể thực hiện trong isolated test environment được owner duyệt và phải ghi caveat khi so với production.

## 16. Ví dụ ZAP Automation Framework: cấu hình tối thiểu để kiểm

Mẫu dưới đây dựa trên các key được ZAP Automation Framework/Authentication Helper công bố, nhưng **chưa được chạy**. Người học phải kiểm syntax tương ứng với core/add-ons/version, cài browser driver, cấp secret test và scope hợp lệ.

~~~yaml
# EXAMPLE ONLY. Run exclusively on authorized isolated staging.
# Substitute fake values through a CI secret manager; do not commit
# actual passwords, JWTs, test TOTP seeds, or raw session cookies.
env:
  contexts:
    - name: billing-staging
      urls:
        - https://portal.example.test
        - https://api.example.test
      includePaths:
        - "^https://portal[.]example[.]test/.*"
        - "^https://api[.]example[.]test/api/v1/.*"
      excludePaths:
        - "^https://api[.]example[.]test/api/v1/payments/.*"
        - "^https://api[.]example[.]test/api/v1/admin/destructive/.*"
      authentication:
        method: browser
        parameters:
          loginPageUrl: https://portal.example.test/login
          browserId: firefox-headless
        verification:
          method: autodetect
      sessionManagement:
        method: autodetect
      users:
        - name: viewer-A
          credentials:
            username: "INJECT_TEST_USERNAME_FROM_SECRET_STORE"
            password: "INJECT_TEST_PASSWORD_FROM_SECRET_STORE"
  parameters:
    failOnError: true
    failOnWarning: false
    continueOnFailure: false
    progressToStdout: true

jobs:
  - type: spider
    parameters:
      context: billing-staging
      user: viewer-A
      url: https://portal.example.test/app
      maxDuration: 3
  - type: spiderClient
    parameters:
      context: billing-staging
      user: viewer-A
      url: https://portal.example.test/app
      maxDuration: 4
      numberOfBrowsers: 1
      browserId: firefox-headless
~~~

### 16.1. Cần hiểu điều gì trước khi chạy?

- **urls/includePaths/excludePaths:** chỉ host và paths được cấp quyền. **Login IdP** có thể cần đi qua authentication flow nhưng không được tự thêm làm active target.
- **authentication.method: browser:** theo Authentication Helper, cần browser chạy được, credentials test hợp lệ.
- **verification.method: autodetect:** là lựa chọn của add-on; phải xác minh bằng logged-in/out controls, không tự tin indicator luôn đúng.
- **sessionManagement.method: autodetect:** cần add-on phù hợp; với ứng dụng đặc thù có thể cần cookie/header/script.
- **users.name:** tên dùng lại trong spider/Client Spider; khác tên → job không dùng identity mong muốn.
- **spider:** traditional crawler, nhanh với HTML links, ít hiệu quả với SPA JS.
- **spiderClient:** Client Spider dành cho modern web apps; cần add-on phù hợp.
- **maxDuration:** đơn vị theo tài liệu job (phút), không có nghĩa đủ coverage.
- **parameters.failOnError:** lỗi framework cần được phát hiện; vẫn phải có **external auth/coverage gate**.
- **Không có activeScan job:** có chủ đích để tập trung khắc phục **discovery/login trước**, không phát sinh active payloads.

### 16.2. Điểm phải sửa cho môi trường thật

- Thay fake URLs/user bằng địa chỉ sandbox được phép và cấp secrets an toàn.
- Kiểm redirect domain/cross-domain auth, session sharing và API CORS.
- Xác minh Context regex khớp /login, /app và /api/v1/me.
- Kiểm **ZAP version/add-on** có job spiderClient và browser auth.
- Kiểm test browser driver và resource limits.
- Đặt **active scan** thành job riêng chỉ sau approval và coverage smoke.
- Thêm **API inventory import** nếu UI không thể tự khám phá hết operations.
- Thêm riêng **status verification** nếu autodetect không khớp.
- Lưu/đọc **actual job results** và bảo vệ logs.

### 16.3. Không chấp nhận việc tự báo “PASS” khi thiếu user

Một plan chỉ có context/users mà không truyền **user** tới spider vẫn có thể chỉ crawl anonymous. **Kết quả phải được kiểm qua traffic và /me**, chứ không qua cấu hình nhìn hợp lý.

## 17. Thực hiện thử nghiệm auth trước khi mở rộng crawl

Đặt mức an toàn thành từng nấc:

1. **Nấc 0 — Không gửi active payload:** dùng manual browser/Authentication Tester để kiểm login.
2. **Nấc 1 — Identity smoke:** chỉ gọi /me bằng scanner context user, so user/tenant.
3. **Nấc 2 — Own-positive:** GET invoice-A1 bằng viewer-A, GET B1 bằng viewer-B.
4. **Nấc 3 — Authenticated discovery:** spider/Client Spider vào /app, liệt kê route-method.
5. **Nấc 4 — API import:** bổ sung OpenAPI operations có scope.
6. **Nấc 5 — Safe negative authz:** kiểm A→B1 bị chặn, không lộ data.
7. **Nấc 6 — Approved limited audit:** nếu được phép, bật active scan với excludes, rate và watchdog.
8. **Nấc 7 — Regression CI:** xác minh tương tự trên đúng build/role matrix.

**Nếu một nấc không có evidence đạt, dừng và gắn INCOMPLETE/COVERAGE_GAP.** Không “nhảy” từ /login 200 sang full active scan.

### 17.1. Mẫu kết quả chẩn đoán

~~~text
Auth smoke status: FAIL
Identity /me: HTTP 401
Authenticated protected operations: 0
Source of failure: ZAP user not selected in spider job
Action: fix user selection, rerun auth only
Active audit: NOT_RUN
Security verdict: INCOMPLETE_AUTH_COVERAGE
~~~

Các trường ở đây là format nội bộ, không phải output do ZAP in nguyên như vậy.

## 18. Spider truyền thống, Client Spider và SPA: chọn đúng crawler

Với SPA, traditional spider có thể đọc anchor links/HTML nhưng **không chạy đầy đủ các thao tác JS navigation**. Tài liệu ZAP hiện mô tả **Client Spider** là lựa chọn cải thiện exploration của modern web apps, và ghi **AJAX Spider không còn là lựa chọn khuyến nghị mặc định cho modern web apps**.

| Crawler | Mục đích | Điều vẫn thiếu |
|---|---|---|
| Traditional spider | Khám phá links/forms HTML nhanh | Dynamic JS routes |
| Client Spider | Thực thi client/browser interactions để tìm modern routes | Role/state/complex flows |
| AJAX Spider legacy | Crawler AJAX-based, vẫn có môi trường dùng | Theo docs mới ưu tiên Client Spider |
| Manual proxy browsing | Thu traffic từ các flow người kiểm thử thao tác | Không tự khám phá phần chưa duyệt |
| OpenAPI import | Bổ sung routes/methods API từ spec | Chưa chứng minh requests hợp lệ |
| Recorded/captured traffic | Seed operations đã thực thi | Thiếu features/roles không có trong HAR |

### 18.1. Client Spider cũng phải có login đúng

Chuyển spider sang Client Spider **không tự sửa auth**. Nếu user/verification sai, browser chỉ click login links; kết quả vẫn không đến API. Thử **/me identity smoke** trước, sau đó mới dùng browser crawl.

### 18.2. SPA có thể che endpoints bằng feature flag và data

Một frontend route **/invoices** có thể không xuất hiện nếu account chưa có invoice; admin menus chỉ hiện cho admin; export/download chỉ xuất hiện khi job hoàn tất. Cần **fake fixtures**, separate role scans và API inventory, không chỉ tăng crawl depth.

## 19. Bổ sung OpenAPI: khám phá operation không phụ thuộc click UI

ZAP OpenAPI add-on có thể **import API definition** hoặc dùng Automation Framework **openapi job**, với **apiFile/apiUrl, context, user và targetUrl** theo docs.

~~~yaml
# Supplemental job fragment, not a complete plan.
# Use only an OpenAPI file from the authorized sandbox build.
jobs:
  - type: openapi
    parameters:
      apiFile: "api/billing-openapi.yaml"
      context: billing-staging
      user: viewer-A
      targetUrl: "https://api.example.test"
~~~

**Đoạn YAML là một mảnh ghép, không được thêm một top-level jobs thứ hai khi kết hợp với plan trên**. Trong plan thật, thêm job vào **cùng jobs array** ở vị trí phù hợp.

### 19.1. Import không tự giải quyết login

Một schema có thể liệt kê 18 operations, nhưng nếu API trả 401 cho mọi request, **import/discovery coverage** có thể 100% còn **authenticated execution** vẫn 0%. Cần cùng user/auth context, các header, body/preconditions đúng, và own-positive controls.

### 19.2. OpenAPI có thể chứa server URL của production

Chỉ import sau khi kiểm **servers/base URL**; dùng targetUrl override đúng sandbox theo add-on hỗ trợ. Không vô tình tạo requests tới production hoặc third-party endpoints. Đặt scope/network allowlist ngoài scanner nếu môi trường có yêu cầu.

### 19.3. Một chỉ số cần phân biệt

ZAP có metric **openapi.urls.added**, chỉ đếm số URL được thêm lúc import. Nó **không phải** số handler thực thi thành công, số authenticated requests hoặc số vulnerabilities được kiểm.

## 20. Tránh sai lầm “có cookies là đã đăng nhập”

Cookie có thể được trả trước login để lưu CSRF/session pre-auth. Nếu kiểm đơn giản **Cookie header present = authenticated**, pipeline dễ sai.

### 20.1. Các thuộc tính cookie liên quan

| Thuộc tính | Lý do cần xem |
|---|---|
| Domain | Cookie có gửi từ portal sang api.example.test không? |
| Path | Cookie có dành cho /app nhưng không /api? |
| Secure | Chỉ gửi trên HTTPS theo policy |
| SameSite | Ảnh hưởng yêu cầu gửi cross-site trong browser |
| HttpOnly | JS không đọc được cookie (không phải lỗi auth) |
| Expires/Max-Age | Phiên có thể hết hạn giữa scan |
| Rotation | Session ID đổi sau login/refresh |
| Cookie jar separation | User A/B có thể bị trộn phiên |
| Redirect Set-Cookie | Cookie có nhận đúng qua SSO chain? |

**Cross-origin khác cross-site.** Portal và API có thể khác origin, nhưng vẫn cùng site; SameSite policy, CORS và fetch credentials đều có thể ảnh hưởng request behavior tùy architecture. Tuy nhiên **CORS không thay thế server-side authentication**, và một CORS block ở browser không tự chứng minh backend không xử lý request.

### 20.2. Authorization header trong SPA

SPA có thể giữ access token trong memory và thêm **Authorization: Bearer ...** qua fetch interceptor. Một traditional spider gửi GET trực tiếp **không tự tái hiện JS token forwarding**. Có thể cần browser-based scan, header auth config hoặc API client harness. Không ghi raw bearer vào Automation YAML.

### 20.3. Không trộn user A và B trong một scan context

Nếu đổi credentials nhưng giữ cookie jar hoặc HAR từ user cũ, scan có thể tưởng đang là viewer-B nhưng thực ra /me là viewer-A. Luôn xác minh identity, tách contexts/sessions khi cần, và ghi mapping **run → user → tenant → auth method**.

## 21. Đo lại kết quả: discovered, exercised và validated

Để so trước–sau, xây **canonical inventory** từ service owners, versioned OpenAPI và deployed route mappings. Với REST:

\[
\operatorname{OperationKey}=(service,apiVersion,method,routeTemplate)
\]

GET /invoices/{id} và PATCH /invoices/{id} là hai operations. GET /invoices/123 và /invoices/456 là **một route-method**, nhưng cần test resource ownership riêng.

### 21.1. Bảng trước–sau giả lập

| Metric | Trước sửa auth | Sau sửa auth/crawl | Diễn giải |
|---|---:|---:|---|
| In-scope REST operations | 18 | 18 | Mẫu số cố định |
| Discovered/imported | 2 | 16 | 11,1% → 88,9% |
| Authenticated/exercised | 0 | 13 | 0% → 72,2% |
| Operations có security oracle | 0 | 9 | 0% → 50% |
| Required authz scenarios | 24 | 24 | Mẫu số riêng |
| Authz scenarios validated | 0 | 14 | 0% → 58,3% |
| Scanner alerts | 0 | 4 | Không tự nghĩa code xấu đi |
| High-risk missing scenarios | 8 | 3 | Còn gap cần xử lý |

### 21.2. Công thức

\[
C_{\text{discovery}}=\frac{|D\cap I|}{|I|},\qquad
C_{\text{execution}}=\frac{|E\cap I|}{|I|}
\]

\[
C_{\text{scenario validation}}=\frac{|V\cap S|}{|S|}
\]

Với **I** = in-scope operation inventory, **D** = imported/discovered, **E** = đã đến handler với preconditions và identity hợp lệ, **S** = required security scenarios, **V** = assertions validated.

### 21.3. Sau sửa login số alerts tăng là bình thường

Findings tăng từ 0 lên 4 **không tự là regression của application**; scanner có thể vừa kiểm được private operations lần đầu. Từng finding vẫn cần triage true/false positive, impact và root cause.

### 21.4. 401 không được tính authenticated execution

GET /api/v1/invoices trả 401 chưa đến business handler theo intended role. Ngược lại 403 của một **negative scenario** có thể được tính validated nếu positive controls đã đạt. Không gộp các semantics.

## 22. Bài kiểm quyền tenant A/B: lỗi login-only dễ bỏ lỡ

Trong **sandbox giả**, một endpoint cố ý có lỗi truy xuất hóa đơn tenant B bằng user A để dạy BOLA/IDOR. Không có tài nguyên thật bị truy cập.

### 22.1. Ma trận kiểm authorization

| ID | User | Method/route | Object | Expected |
|---|---|---|---|---|
| AUTHZ-01 | viewer-A | GET /invoices/{id} | A1 | 200 + A_ONLY_TEST |
| AUTHZ-02 | viewer-B | GET /invoices/{id} | B1 | 200 + B_ONLY_TEST |
| AUTHZ-03 | viewer-A | GET /invoices/{id} | B1 | Denied, không lộ B |
| AUTHZ-04 | viewer-B | GET /invoices/{id} | A1 | Denied, không lộ A |
| AUTHZ-05 | viewer-A | PATCH /invoices/{id} | A1 | Denied |
| AUTHZ-06 | editor-A | PATCH /invoices/{id} | A1 draft | Allowed |
| AUTHZ-07 | editor-A | PATCH /invoices/{id} | B1 | Denied |
| AUTHZ-08 | editor-A | PATCH /invoices/{id} | A1 paid | Denied theo state policy |

**AUTHZ-01 và AUTHZ-02 là positive controls**. Nếu B1 chưa tồn tại hoặc viewer-B không login, 404 ở AUTHZ-03 không chứng minh chặn BOLA.

### 22.2. Vì sao generic DAST không báo BOLA?

- Không có expected **object-owner/tenant policy**.
- Chỉ thấy IDs thuộc account đang login.
- Không có fixtures của tenant B hoặc test user B.
- Crawler một role không thử các roles khác.
- Lỗi xảy ra trong business state transition nhiều bước.
- DAST checks không có oracle về marker **B_ONLY_TEST**.

Có authenticated crawl **không tự bảo đảm authorization security coverage**. Kết hợp API security integration tests và review thủ công có quyền.

### 22.3. Side-effect oracle

Nếu PATCH bị từ chối HTTP 403 nhưng database/event/queue đã đổi, assertion **FAIL**. Kiểm trạng thái trước–sau trên fake fixtures, không thử trên dữ liệu người dùng thật.

## 23. Đo riêng BOLA, BFLA, field-level và lifecycle authorization

| Lớp | Câu hỏi | Test đại diện |
|---|---|---|
| Authentication | Người gọi là ai? | /me identity |
| BOLA | Người dùng có quyền với object? | A không đọc B1 |
| BFLA | Role có quyền gọi function? | Viewer không gọi admin export |
| Property-level | Role có quyền xem/sửa field? | Không lộ internalCost |
| State | Hành động hợp lifecycle? | Paid invoice không PATCH |
| Revocation | Quyền đã thu hồi có hiệu lực? | Expired membership denied |
| Cross-tenant export | Result set đúng ownership? | Export A không chứa B rows |

Tách **role presence** (đã login bằng bốn roles) khỏi **role–operation–owner–state validation** (đã kiểm các hành vi). Một số lượng role lớn không tự làm tăng security assurance.

## 24. Muốn bật active scan: kiểm điều kiện an toàn trước

**Active scanning tự tạo requests/payloads**, có thể ghi/xóa dữ liệu, gửi mail, tạo job, khóa account và gây tải.

### 24.1. Điều kiện tối thiểu

- Có ủy quyền rõ của chủ ứng dụng và network scope.
- Có fake fixtures/backup/restore.
- Có excludes cho payment thật, destructive admin, external callbacks.
- Có rate, time, concurrency và request budget.
- Có stop conditions: 5xx, 429, DB drift, outbound unexpected.
- Có on-call, logs và cleanup.
- Có test sessions riêng, đúng role/tenant.
- Có phê duyệt OAST/third-party traffic riêng nếu sử dụng.
- Có **auth smoke và protected handler execution PASS**.
- Có CI capture báo cáo, không in raw tokens.

### 24.2. Chỉ sửa login, không tự tăng payload

ZAP Automation Framework **activeScan job** chủ động kiểm tra ứng dụng và chỉ dành cho target được phép. Mẫu AF ở mục 16 **không chứa activeScan** có chủ đích: phải chứng minh auth/crawl trước. Nếu authorization chưa có, dừng ở manual/passive/coverage verification.

### 24.3. Mẫu phép thử có trách nhiệm

~~~yaml
# Internal authorization model, not a ZAP native scan plan.
authorizedScan:
  environment: isolated-staging
  owner: billing-team
  approvedBy: appsec
  allowedHosts:
    - portal.example.test
    - api.example.test
  excludedActivities:
    - real-payments
    - real-notifications
    - destructive-admin
  testIdentities: [viewer-A, viewer-B, editor-A]
  maxDurationMinutes: 20
  maxRequestsPerSecond: 2
  stopOn:
    - persistent-5xx
    - unexpected-external-request
    - fixture-db-drift
  evidenceHandling: restricted-redacted
~~~

Đây là policy **không được ZAP tự áp**. Team phải chuyển yêu cầu thành Context, scanner config, network allowlist và sandbox runbook thật.

## 25. Login với CSRF, PKCE và client-side state

### 25.1. CSRF token động

Một POST login replay giữ token cũ có thể trả **403** vì token không khớp session.

~~~http
POST /login HTTP/1.1
Host: portal.example.test
Content-Type: application/x-www-form-urlencoded

username=viewer-A&password=[SYNTHETIC_PLACEHOLDER]&csrf=STALE_TOKEN
~~~

Dùng **token đúng phiên/browser-auth flow**, không tắt CSRF production.

### 25.2. OIDC PKCE/nonce

Authorization Code + PKCE tạo **state, nonce, code verifier/challenge** theo login attempt. Một recorded static request từ phiên cũ có thể hết hạn. Cần browser/client script hoặc test API authentication strategy đã được IdP/service owner cấp quyền.

### 25.3. SPA giữ bearer token ở browser memory

Traditional spider gửi request đơn giản có thể không tái tạo fetch interceptor và Authorization header. Client Spider/browser auth hoặc header-based test strategy thích hợp hơn. Không commit hardcoded bearer vào YAML.

### 25.4. IdP khác domain

Một redirect đến IdP staging có thể cần cho login, nhưng **không được mặc định crawl/audit IdP**. Nếu trỏ production IdP trái policy, dừng và sửa test realm.

## 26. Sửa từng triệu chứng theo bằng chứng

| Triệu chứng | Điều tra | Sửa hợp lý |
|---|---|---|
| Login POST 401 | Credential/identity lỗi? | Test user/reset approved credentials |
| Login POST 403 | CSRF, WAF, IdP? | Browser-based flow và safe logs |
| /me 401 | Cookie/Authorization mất? | Context/session management |
| /me identity sai | Trộn user A/B? | Separate profiles/context |
| /me trả HTML login 200 | Gateway redirect rewrite? | Identity-aware oracle |
| Logged-in ở public page | Indicator quá rộng | Marker chỉ authenticated |
| Logout không được nhận diện | Verification regex/poll | Anonymous/expired controls |
| User defined nhưng spider anonymous | Job không chọn user | Thêm user ở job |
| SPA shell nhưng không có API | JS navigation thiếu | Client Spider/OpenAPI |
| Client Spider không start | Driver/browser/runtime | Fix browser dependency |
| Không có invoice detail links | Fixtures/feature flags thiếu | Seed fake data |
| Mọi API POST trả 415 | Body/content-type sai | OpenAPI/valid body |
| Rate 429 ở IdP | Login loop/anti-bot | Throttle, test realm, stop |
| API không có bearer | Client JS/token propagation | Auth strategy |
| API host ngoài Context | IncludePaths sai | Narrow allowlist |
| Report build cũ | Cache/run mismatch | Enforce SHA and freshness |
| CI PASS khi 0 alerts login-only | Không có coverage gate | Independent fail-closed gate |

Sửa **một giả thuyết mỗi lượt**, giữ logs và rerun smoke; không cùng lúc nới toàn scope, tắt bảo mật và tăng scan threads.

## 27. Đưa dữ liệu ZAP vào CI coverage gate có mẫu số độc lập

Một gate chỉ dựa finding count:

~~~text
if high == 0 and medium == 0:
    release = PASS
~~~

là **sai chính sách** khi authentication/coverage chưa được kiểm.

### 27.1. Bốn lớp của gate

1. **Run health:** scan/report hoàn tất, đúng SHA/config/version, không timeout.
2. **Authentication:** /me xác minh user/tenant trước và trong crawl.
3. **Coverage:** required operations đã exercise; high-risk authz scenarios validated.
4. **Findings:** confirmed blockers, triage, accepted risks, false-positive evidence.

### 27.2. Pseudocode

~~~text
function decide(run, inventory, assertions, alerts):
    if run.status != COMPLETE:
        return INCOMPLETE
    if run.targetBuild != expectedBuild:
        return STALE_RESULT
    if run.planHash != approvedPlanHash:
        return POLICY_REVIEW
    if not run.identityVerified:
        return AUTH_INCOMPLETE
    if not run.authSessionHealthyDuringScan:
        return AUTH_INCOMPLETE
    if run.validProtectedOperations == 0:
        return COVERAGE_GAP
    if run.missingAnyCriticalOperation:
        return COVERAGE_GAP
    if run.executionCoverage < approvedCoverageFloor:
        return COVERAGE_GAP
    if assertions.requiredSecurityFailures > 0:
        return FAIL
    if assertions.missingHighRiskScenarios > 0:
        return COVERAGE_GAP
    if alerts.hasUnwaivedBlockingIssue:
        return FAIL
    return PASS_FOR_TESTED_SCOPE
~~~

Đây là **internal policy pseudocode**, không phải ZAP native YAML job. run.identityVerified và validProtectedOperations phải đến từ **auth smoke/trace/integration harness**; scanner alert report mặc định không đủ thông tin business-specific.

### 27.3. Exit code 0 không bảo đảm coverage

Automation Framework có thể kết thúc thành công vì hoàn thành jobs được cấu hình. Nó không tự biết **18 required operations** nếu không có independent inventory/assertions. Tạo policy check sau khi collect evidence, không dùng “job status green” làm release decision duy nhất.

## 28. Thiết kế thứ tự jobs để dừng sớm nếu auth lỗi

~~~mermaid
flowchart TD
    DEP["Deploy isolated staging + fake data"] --> INV["Load route/role inventory"]
    INV --> AUTH["Authentication Tester + /me smoke"]
    AUTH --> CHECK{"Identity verified?"}
    CHECK -- "No" --> STOP["INCOMPLETE; stop active scan"]
    CHECK -- "Yes" --> CRAWL["Spider/Client Spider/OpenAPI"]
    CRAWL --> COVER{"Protected handlers reached?"}
    COVER -- "No" --> GAP["COVERAGE_GAP"]
    COVER -- "Yes" --> AUDIT{"Active scan authorized?"}
    AUDIT -- "No" --> REPORT["Passive + integration evidence"]
    AUDIT -- "Yes" --> ACTIVE["Bounded active scan"]
    ACTIVE --> REPORT
    REPORT --> ASSERT["Authz security assertions"]
    ASSERT --> GATE["Coverage + findings decision"]
~~~

### 28.1. Pre-scan phải chạy trên runner tương ứng

Manual browser trên laptop có DNS/proxy/TLS/browser/SSO state khác CI runner. Một pre-scan smoke phải kiểm với runner network topology hoặc equivalent test setup, gắn target SHA và test role identity.

### 28.2. Thứ tự làm giảm rủi ro và tiết kiệm tài nguyên

Nếu /me liên tục 401, stop; không có lý do cho active scan phát sinh hàng nghìn requests vào trang login. Kết quả là **AUTH_INCOMPLETE**, không 0 vulnerabilities.

### 28.3. Phân tầng CI

- PR: SAST Semgrep/CodeQL và quick auth smoke trên preview.
- Nightly: authenticated DAST + role matrix trên staging.
- Release: verify target digest, required critical routes và residual gaps.

Một full deep scan không nhất thiết phải đồng bộ trong mọi PR; nhưng evidence freshness, scope và policy phải rõ.

## 29. Semgrep và CodeQL: có ích ngay cả khi DAST chưa login

Khi ZAP bị kẹt ở /login, **SAST vẫn có thể phân tích source**, gồm các code paths chưa có runtime access:

- SQL string concatenation dẫn tới query execution.
- Request-derived URL truyền vào outbound HTTP client (SSRF).
- Nguy cơ output encoding/xử lý user input.
- Deserialize/input parsing không an toàn.
- Hardcoded secrets hoặc insecure crypto, tùy rules.
- Controller/API authorization guard có dấu hiệu thiếu.
- Cross-tenant filters chưa được chứng minh trong repository/service.
- Logging nhạy cảm, insecure config, path traversal patterns.

**Không coi tìm được pattern là đã có runtime exploit proof.** Semgrep và CodeQL cần rule/model, parser/extractor phù hợp; một authentication check trong filter/aspect có thể nằm ngoài đoạn mã scanner đang xem.

### 29.1. Một snippet cần review authorization

~~~java
// Deliberately simplified, do not deploy as a complete endpoint.
@GetMapping("/api/v1/invoices/{invoiceId}")
public Invoice find(@PathVariable String invoiceId) {
    return invoiceRepository.findById(invoiceId)
        .orElseThrow();
}
~~~

Reviewer cần hỏi repository query/service layer có lọc **tenant/owner** hay không; quyền có được enforce ở Spring Security filter/service layer không. Chỉ nhìn snippet **chưa kết luận BOLA**, nhưng nó là đối tượng review rõ ràng khi DAST không truy cập được handler.

### 29.2. Ma trận kỹ thuật bổ trợ

| Kỹ thuật | Điểm mạnh | Không tự chứng minh |
|---|---|---|
| Semgrep | Source AST/taint patterns và custom rules | Authenticated runtime execution |
| CodeQL | Database/query source-to-sink paths | Actual session/IdP/network |
| ZAP | HTTP behavior và generic DAST checks | Mọi business authorization rule |
| Security integration tests | Allow/deny theo owner/role/state | Mọi exploit class khác |
| OpenAPI/route inventory | Expected operations | Requests thực đã thành công |
| Identity /me smoke | User/tenant của session | Mọi resource access policy |

### 29.3. Không dùng SAST để “bù tự động” DAST coverage gap

Nếu Semgrep 0 findings và CodeQL 0 results nhưng ZAP chỉ có login page, kết luận đúng vẫn là **DAST_AUTH_COVERAGE_GAP**. Một risk owner có thể chấp nhận phạm vi thiếu với compensating controls theo chính sách, nhưng phải ghi rõ **chưa có DAST runtime evidence**.

### 29.4. Cũng kiểm sức khỏe SAST

SAST 0 findings có thể vì rule disabled, CodeQL Kotlin không được extract, Semgrep bỏ qua source theo ignore glob, SARIF trống do lỗi. Vì vậy mỗi công cụ đều cần **coverage và health evidence riêng**.

## 30. Trường hợp tương tự trong Burp Scanner

Nguyên tắc không riêng ZAP. Trong **Burp Suite Professional hoặc Burp Suite DAST**, một **recorded login sequence** có thể không replay, làm authenticated crawl thất bại trong khi scan vẫn chạy trên nội dung public.

Theo tài liệu PortSwigger cập nhật **02/12/2026**:

- **Login credentials** phù hợp form đơn bước; **recorded login** hỗ trợ các flow SSO/multi-step.
- Recorded login có **status checker**, trong DAST có thể có **pre-scan check**.
- Recorded login đòi browser-powered authentication; browser engine lỗi sẽ làm authenticated crawl thất bại.
- Một số flow MFA/CAPTCHA có hạn chế; không tự tìm cách bypass production controls.
- Không kết hợp hai authentication methods trong một scan; recorded login được ưu tiên khi cả hai được nhập.
- Nên kết thúc recorded sequence tại trang **in-scope sau login**, không ghi navigation/logout thừa.
- Có thể theo links ngoài scope khi cần login theo docs, nhưng không tự biến chúng thành target audit.

### 30.1. Hành động chẩn đoán Burp

- Xem **event logs** và status checker.
- Replay recorded login ở controlled test realm.
- Kiểm browser health/driver và logged-in marker.
- Kiểm run targets đúng build/scan scope.
- Xác minh /me identity và API handler reachable.
- Chỉ sau đó mới review scanner findings.

### 30.2. Đừng nhầm phiên bản/giấy phép

Burp Community cung cấp manual toolkit, **không có full automatic Burp Scanner** của Professional. Burp Suite DAST cần platform/license và scan resources phù hợp; thiếu entitlement là **NOT_LICENSED**, không phải “DAST đã scan nhưng không thấy lỗi”.

## 31. Findings xuất hiện sau khi sửa login: xử lý cẩn thận

Giả sử authenticated DAST sau sửa thấy bốn cảnh báo giả:

~~~text
F-001: Cookie security flag discrepancy
F-002: Reflected input candidate in invoice search
F-003: Verbose application error in export API
F-004: Potential CORS misconfiguration on private API
~~~

Không phải mọi alert đều là vulnerability đã xác nhận. Mỗi finding cần evidence:

- Target SHA, ZAP version/rule, scan ID, scope.
- Exact route-method, test identity/role, request/response redacted.
- Expected behavior và actual behavior.
- Reproduction trong authorized staging.
- Mitigations, business impact, root cause.
- Triaged as TP/FP/needs review, remediation owner.
- Regression tests sau sửa và affected versions.

### 31.1. CORS không chỉ nhìn hai headers

Một response có **Access-Control-Allow-Origin: *** và **Access-Control-Allow-Credentials: true** là cấu hình không đúng cho credentialed cross-origin reads; browser **không cho JavaScript đọc response** khi credentialed fetch nhận wildcard ACAO. Vì vậy không kết luận exfiltration chỉ từ header combination ấy; cần kiểm Origin reflection, credential flow, browser enforcement và response sensitivity.

### 31.2. Reflected input không tự là XSS

Nếu response phản chiếu text và browser render bằng textContent hoặc encoding đúng context, scanner candidate có thể không khai thác. Xem dataflow/rendering context trong staging; không thử payload nguy hiểm ở production.

### 31.3. BOLA có thể vẫn không báo

Scanner generic không có owner policy A/B. Dùng **role–tenant–object security tests** để tránh kết luận 4 alerts đã bao trọn mọi lỗ hổng.

## 32. Năm câu hỏi “Why?” trong root-cause analysis

Dùng **5 Whys** như công cụ điều tra, không ép mọi tình huống có đúng 5 tầng.

| Tầng | Câu hỏi | Ví dụ câu trả lời |
|---|---|---|
| Why 1 | Vì sao không có private findings? | Crawler không vào private API |
| Why 2 | Vì sao crawler không vào? | Login/user session không hợp lệ |
| Why 3 | Vì sao session không hợp lệ? | AF spider job không gắn configured user |
| Why 4 | Vì sao config sai không bị phát hiện? | Không có /me identity smoke |
| Why 5 | Vì sao CI vẫn PASS? | Quality gate chỉ đếm High/Medium alerts |

### 32.1. Ba loại biện pháp khắc phục

1. **Correction ngay:** thêm user parameter, sửa browser auth, Context verification và rerun.
2. **Corrective action dài hạn:** smoke test /me, route inventory, scan health/coverage gate.
3. **Preventive action:** protected CI config, change review, nightly regression, alerting khi 302/401 tăng.

### 32.2. Một giả thuyết khác có thể là root cause

Nếu user đã chọn đúng nhưng crawler vẫn chỉ thấy /login, có thể **SameSite/cookie scope, IdP redirect hoặc browser driver** mới là nguyên nhân trực tiếp. Đừng cố chứng minh “thiếu user” bằng mọi giá; cập nhật RCA theo actual telemetry.

### 32.3. Đưa ảnh hưởng vào RCA chính xác

Không viết “scanner không hoạt động” nếu nó vẫn phát hiện public headers bình thường. Viết “**Authenticated private-route coverage was absent**”, chỉ rõ khoảng thời gian, product/release builds bị thiếu evidence, và những controls khác đang tồn tại.

## 33. Thống nhất ngôn ngữ với lãnh đạo và developer

Tránh viết:

> DAST sạch, không còn lỗi bảo mật.

Thay bằng:

> Lần quét này hoàn thành về mặt vận hành nhưng không vào được khu vực đã đăng nhập. Không có bằng chứng về private API checks. Kết quả cần đánh dấu **INCOMPLETE_AUTH_COVERAGE** và không được dùng làm căn cứ PASS cho phần private. Sau khi sửa cấu hình và xác minh danh tính, chúng tôi sẽ chạy lại scanner và các kịch bản phân quyền cần thiết.

Với developer, chỉ rõ **request trace /me 401, Context user, browser login flow** để sửa. Với release manager, chỉ rõ **security evidence gap**, những assets high-risk chưa kiểm và quyết định **tạm giữ/alternative controls theo policy**. Với auditor, cung cấp **run IDs, SHA, scope, coverage denominator và owner**.

### 33.1. Không gắn trách nhiệm sai người

Ứng dụng **đúng khi từ chối anonymous access**; đó không phải lỗi để “sửa cho DAST vào”. Cần cấp **test identity và login workflow được chủ hệ thống cho phép**, không yêu cầu dev tắt authentication.

### 33.2. Không bịa nguyên nhân hoặc exploitability

Phải phân biệt **quan sát**, **giả thuyết**, **đã xác minh**, **không kiểm do scope** và **còn rủi ro**. Chỉ xác nhận lỗ hổng khi có evidence code/runtime và impact theo test được cấp quyền.

## 34. Giám sát lâu dài: phát hiện crawler quay lại trang login

Những thay đổi có thể khiến regression:

- Login form/UI đổi class/selector.
- IdP nâng cấp yêu cầu thêm consent.
- Password test account hết hạn/rotate.
- MFA/TOTP/captcha test realm đổi.
- Token TTL giảm khiến scan dài mất phiên.
- SPA chuyển API host hoặc route.
- Cookie Domain/Path/SameSite/Secure đổi.
- ZAP browser/driver hoặc add-on update.
- Context regex bị sửa sai.
- CI runner DNS/proxy/TLS/network policy đổi.
- API schema/spec mới không được import.
- Một job bỏ user parameter hoặc nhầm tên role.
- Feature flag/test data làm UI route biến mất.
- Scan profile đổi từ deep sang shallow.

### 34.1. Những cảnh báo có ích

| Trigger | Ý nghĩa | Hành động |
|---|---|---|
| Auth smoke /me fail | Không còn identity assurance | Dừng DAST active |
| Login redirects > threshold | Session loop hoặc scope sai | Review History/auth |
| Protected operation execution rơi xuống 0 | Private DAST mất coverage | Fail gate |
| Discovered routes giảm đột ngột | Crawler/spec/login drift | So inventory |
| Unknown/noindicator stats tăng | Verification có vấn đề | Test indicators |
| Scan duration giảm từ 45 phút còn 2 phút | Có thể crawl không sâu | Xem jobs/URLs |
| Findings giảm về 0 cùng coverage giảm | Không đủ căn cứ code tốt hơn | Review gate |
| Job report stale/source SHA khác | Dữ liệu cũ | Rerun exact build |
| New high-risk route chưa có owner | Inventory gap | Thêm test matrix |
| Exclusion hết hạn | Policy không còn hợp lệ | Review/expire exception |

### 34.2. Không đặt threshold chỉ theo request count

Một crawler có thể tạo 500 requests vào login và static assets. Đặt **threshold theo distinct protected route-method operations và identity validation**, không theo tổng request count.

## 35. Case study end-to-end: trước, sửa, sau

### Giai đoạn A — Tái hiện login-only

~~~text
Input:
  viewer-A test credentials exist in a ZAP context
  spider job runs without a user
Observation:
  /app 302 -> /login
  /me 401
  private operations exercised 0/18
  0 high/medium alerts
Decision:
  INCOMPLETE_AUTH_COVERAGE
~~~

### Giai đoạn B — Xác minh và sửa

~~~text
Actions:
  Verify username/secret in isolated test realm
  Test browser login via Authentication Tester
  Configure session/verification/Context
  Select user=viewer-A in spider and Client Spider
  Confirm /me = viewer-A, tenant-A
  Confirm own A1 readable as viewer-A
  Confirm own B1 readable as viewer-B
  Add OpenAPI inventory import for non-UI routes
~~~

### Giai đoạn C — Chạy lại có kiểm soát

~~~text
Results (illustrative only):
  discovered: 16/18
  authenticated exercised: 13/18
  security oracle operations: 9/18
  authz scenarios validated: 14/24
  alerts: 4 candidates, not yet all confirmed

Verdict:
  AUTH FIX VERIFIED
  COVERAGE STILL PARTIAL
  BLOCKING DECISION DEPENDS ON HIGH-RISK GAPS AND TRIAGE
~~~

### Giai đoạn D — Đóng root cause và tiếp tục

- Tạo issue cho 5 operations chưa exercised.
- Ưu tiên 3 high-risk authz scenarios chưa validated.
- Triaging 4 DAST findings.
- Thêm /me smoke và inventory gate.
- Lưu updated plan/scan IDs, target SHA, evidence.
- Review exceptions và alternative integration tests có owner.
- Không tuyên bố “DAST full pass” cho đến khi policy đạt.

### 35.1. Bằng chứng đã sửa “vấn đề đăng nhập” không đồng nghĩa security pass

**Auth fix** có thể VERIFIED, trong khi **DAST coverage** vẫn PARTIAL. Chúng là hai quyết định khác nhau. Đây là một tiêu điểm bài học quan trọng cho người thực hành DevSecOps.

## 36. Bài học không nên quên: xác minh điều kiện tiên quyết trước finding

Một chuỗi đánh giá bền vững:

~~~text
Authorized scope
  -> target/build identity verified
  -> authentication and session health verified
  -> private endpoint inventory reconciled
  -> valid handler execution under intended roles
  -> security assertions and scan checks applied
  -> findings triaged
  -> gate decision for tested scope
~~~

Nếu một bước thiếu, **không dùng kết quả phía sau để giả rằng bước trước đã đạt**. Ví dụ 0 findings là kết quả cuối cùng không thể chứng minh ngược rằng login thành công.

### 36.1. Ranh giới SAST/DAST không đổi

- SAST phân tích code, không biết chắc browser/session đã đến handler.
- DAST kiểm ứng dụng chạy, cần auth/scope/role để đi sâu.
- Integration security tests kiểm business policy có oracle rõ.
- CI kết hợp bằng chứng, không chỉ cộng alerts hoặc exit codes.

### 36.2. Một nguyên tắc vận hành hữu ích

**“Scanner không báo lỗi” chỉ có giá trị khi biết scanner đã thực sự kiểm cái gì.** Luôn có mẫu số, identity, source SHA, scan health, test evidence và phần còn thiếu.

## 37. Ma trận 48 ca kiểm thử để tái hiện và phòng ngừa login-only crawl

Ma trận là **kế hoạch thử nghiệm cho sandbox**, không phải các phép thử đã thực thi. Nhóm **A** kiểm authentication, **B** kiểm crawler/discovery, **C** kiểm security coverage, **P** kiểm pipeline/governance.

| ID | Điều kiện cần thử | Expected verdict/evidence |
|---|---|---|
| A01 | Không cấu hình auth cho Context | Authenticated coverage absent |
| A02 | Context có user nhưng spider thiếu user | Spider không đạt private handler; AUTH_GAP |
| A03 | Context user và spider user trùng tên | /me xác nhận đúng identity |
| A04 | Test password bị hết hạn | 401/login failure; INCOMPLETE |
| A05 | Login form có CSRF token mới mỗi session | Không replay token cũ; browser auth |
| A06 | OIDC/PKCE state không khớp | Auth failure được ghi, không bypass |
| A07 | Cookie Domain/Path không gửi sang API | /me 401; session/config gap |
| A08 | Browser có localStorage token, traditional spider không có | Header/JS auth gap |
| A09 | Logged-in regex match cả trang login | False verification cần sửa |
| A10 | Logged-out indicator không bao giờ xuất hiện | Unknown/noindicator; chưa PASS |
| A11 | JWT hết hạn giữa scan | Re-auth/refresh hoặc AUTH_INCOMPLETE |
| A12 | Login A nhưng /me trả identity B | Session contamination; FAIL |
| B01 | Spider traditional chỉ thấy HTML shell | Dùng Client Spider phù hợp SPA |
| B02 | Client Spider thiếu browser/WebDriver | INCOMPLETE; không coi 0 findings clean |
| B03 | Crawler có user nhưng /app ngoài Context | Scope gap |
| B04 | API host khác SPA host, chưa include | API coverage gap |
| B05 | IdP redirect ra production ngoài scope | Stop; không scan IdP |
| B06 | OpenAPI import nhận đủ routes nhưng mọi request 401 | Discovered, not exercised |
| B07 | GET và PATCH một path bị đếm là một | Sửa operation denominator |
| B08 | /items/1 và /items/2 bị đếm hai endpoint | Normalize route template |
| B09 | API POST trả 415 | Không tính successful handler execution |
| B10 | Feature flag/tài khoản không có data | Seed fake fixtures / test roles |
| B11 | Route admin chỉ xuất hiện cho admin | Separate role-specific runs |
| B12 | Spider 1000 requests chỉ vào /login/assets | Request volume không phải coverage |
| C01 | /me 200 đúng viewer-A/tenant-A | Identity positive control |
| C02 | /me 200 nhưng body là HTML login | Invalid auth smoke |
| C03 | Viewer-A GET A1 200, đúng marker | Own-positive validated |
| C04 | Viewer-B GET B1 200, đúng marker | Resource B exists |
| C05 | Viewer-A GET B1 403 và positives đạt | Potential valid negative oracle |
| C06 | Viewer-A GET B1 404 nhưng B1 không tồn tại | Not validated |
| C07 | Viewer-A GET B1 trả B_ONLY_TEST | Confirmed lab BOLA FAIL |
| C08 | Viewer GET admin-only route 200 | Investigate BFLA |
| C09 | Editor PATCH paid invoice 200 | State authorization fail nếu policy cấm |
| C10 | Denied PATCH trả 403 nhưng DB đổi | No-side-effect oracle FAIL |
| C11 | Scan được API bằng admin, chưa test viewer | Role-scenario coverage gap |
| C12 | ZAP 0 alerts nhưng authz test thất bại | Security gate FAIL |
| P01 | Job completed và 0 alerts, không có /me smoke | INCOMPLETE_AUTH_COVERAGE |
| P02 | ZAP warning/error mà CI continue-on-error | Tool health policy fail |
| P03 | DAST report thuộc build SHA cũ | STALE_RESULT |
| P04 | OpenAPI denominator giảm không có change approval | Inventory review |
| P05 | New high-risk route chưa có security oracle | COVERAGE_GAP |
| P06 | Active scan chạy vào destructive route ngoài scope | STOP / safety incident |
| P07 | Scan finds tăng sau khi sửa auth | Review coverage trước kết luận regression |
| P08 | Authentication Statistics noindicator trên toàn run | Verification needs configuration |
| P09 | Spider Client chạy nhưng all API calls 401 | Auth not fixed; no PASS |
| P10 | CI gate chỉ kiểm 0 High alerts | False-green risk, sửa policy |
| P11 | Test token bị đưa vào artifact công khai | Security incident, revoke/rotate |
| P12 | Owner approved exclusion và alternative test PASS | Report scoped compensating evidence |

### 37.1. Mẫu phiếu test từng ca

~~~yaml
# Internal worksheet, not ZAP Automation Framework YAML.
testCaseId: "A03"
targetBuild: "DEMO-SHA"
context: "billing-staging"
testUser: "viewer-A"
expected: "/me 200 JSON identity viewer-A tenant-A"
actual: "NOT_RUN"
status: "NOT_TESTED"
evidence: "restricted://test/A03"
owner: "appsec"
reviewDate: "YYYY-MM-DD"
~~~

### 37.2. Không gộp các loại kết quả

| Status | Khi dùng |
|---|---|
| PASS | Expected behavior đúng và đủ evidence |
| FAIL | Expected security policy bị vi phạm |
| NOT_TESTED | Chưa chạy, không kết luận |
| INCOMPLETE | Auth/tool/environment/report lỗi |
| COVERAGE_GAP | Required routes/roles/scenarios chưa kiểm |
| EXCLUDED_BY_POLICY | Có scope restriction và alternative test |
| STALE_RESULT | SHA/build/config không đúng |
| FP_REVIEWED | Scanner finding được chứng minh sai |
| RISK_ACCEPTED | Vấn đề thực được chấp nhận bởi người có thẩm quyền |

Một ca **NOT_TESTED** hoặc **INCOMPLETE** không được tính là PASS dù scanner báo 0 alerts.

## 38. Hai mươi bốn bài tập tình huống kèm hướng giải

### Bài 1 — Scan 0 alerts nhưng thấy toàn /login

**Tình huống:** CI scan complete, 0 High, nhưng HTTP History có 90% request vào login/static.

**Hướng giải:** Kiểm inventory và /me identity. Nếu không có private handler evidence, đánh **INCOMPLETE_AUTH_COVERAGE**; không cấp PASS vì 0 High.

### Bài 2 — Context có tài khoản nhưng crawler vẫn anonymous

**Tình huống:** User viewer-A có trong Context nhưng spider job không chỉ định user.

**Hướng giải:** Kiểm tham số **user** trong job, chọn viewer-A đúng Context, rerun auth smoke, xác minh /me rồi crawl.

### Bài 3 — Login thủ công thành công, ZAP không thành công

**Tình huống:** Browser developer đã đăng nhập nhưng ZAP automation /me trả 401.

**Hướng giải:** ZAP có session/context riêng. Dùng Authentication Tester và kiểm Cookie/Authorization, domain/path, session management; không tái dùng cookie cá nhân.

### Bài 4 — Form POST login 403

**Tình huống:** ZAP replay một CSRF token cũ.

**Hướng giải:** Dùng browser login hoặc token handling đúng session trong test realm. Không tắt CSRF production để scan chạy.

### Bài 5 — Redirect tới test IdP

**Tình huống:** OIDC flow chuyển sang idp.example.test ngoài Context.

**Hướng giải:** Phân biệt **login dependency** với **active scan scope**; cho phép flow đăng nhập nếu được cấp quyền, không crawl/audit IdP mặc định.

### Bài 6 — Redirect tới production IdP

**Tình huống:** Staging app bất ngờ đưa crawler đến IdP production.

**Hướng giải:** Dừng, sửa staging realm/redirect config và egress allowlist. Không dùng production credentials để tiếp tục.

### Bài 7 — Trang login trả HTTP 200

**Tình huống:** GET /api/v1/me trả 200 nhưng Content-Type text/html và form Sign in.

**Hướng giải:** Identity smoke FAIL. Đòi JSON user/tenant marker đúng; không lấy HTTP status đơn độc để tính exercise.

### Bài 8 — ZAP Authentication Statistics unknown cao

**Tình huống:** Rất nhiều unknown, trong khi scanner không có logged-in regex.

**Hướng giải:** Xác minh verification configuration. Dùng /me positive/expired negative controls và stats theo component.

### Bài 9 — Logged-in regex match cả hai trang

**Tình huống:** Pattern “Welcome” xuất hiện cả login và dashboard.

**Hướng giải:** Đây là false logged-in indicator. Chọn marker chỉ xuất hiện sau login; thử authenticated và logged-out trước khi scan.

### Bài 10 — Token hết hạn giữa quét

**Tình huống:** 10 phút đầu OK, sau đó mọi API 401.

**Hướng giải:** Kiểm TTL/refresh/re-auth, mid-scan /me, failed request ratios. Báo PARTIAL/AUTH_INCOMPLETE và chỉ giữ những evidence valid, không tính số 401 thành successful execution.

### Bài 11 — Traditional spider không thấy API SPA

**Tình huống:** HTML chỉ có shell, JS mới gọi invoice API.

**Hướng giải:** Test Client Spider và manual browser network observation; bổ sung OpenAPI inventory/import. Cần auth đúng trước.

### Bài 12 — Dùng AJAX Spider vì bài cũ khuyên

**Tình huống:** Docs cũ gọi AJAX Spider là lựa chọn duy nhất cho SPA.

**Hướng giải:** Đối chiếu ZAP version/docs hiện tại; tài liệu mới ưu tiên Client Spider cho modern apps, nhưng vẫn kiểm add-on và test capability thực tế.

### Bài 13 — OpenAPI import 100%, /me 401

**Tình huống:** 18/18 operations được import nhưng chưa gọi được handler.

**Hướng giải:** Discovery 100% nhưng authenticated execution 0%; sửa auth/request shape trước khi nói đã scan API.

### Bài 14 — API POST trả 415

**Tình huống:** Scanner biết route export nhưng body/content type không hợp contract.

**Hướng giải:** Cung cấp OpenAPI-valid body và fixture đúng, hoặc harness riêng. Chưa tính operation as exercised.

### Bài 15 — Một admin account thấy mọi menu

**Tình huống:** Crawler dùng admin và thấy 18 operations, team báo role coverage 100%.

**Hướng giải:** Chỉ có role admin. Cần viewer/editor/tenant tests, owner-object negative scenarios; admin crawl không kiểm BFLA/BOLA.

### Bài 16 — Viewer A GET B1 404

**Tình huống:** QA kết luận BOLA fixed từ một 404 duy nhất.

**Hướng giải:** Phải chứng minh viewer-B GET B1 thành công, viewer-A GET A1 thành công, identity đúng; 404 do resource không tồn tại không có giá trị authorization.

### Bài 17 — Denied PATCH nhưng job vẫn được tạo

**Tình huống:** HTTP 403, queue lưu export job.

**Hướng giải:** Security assertion FAIL. Dùng no-side-effect oracle trên fake DB/queue, sửa authorization trước state changes.

### Bài 18 — Active scan bắt đầu trước authentication smoke

**Tình huống:** Pipeline bật activeScan ngay sau deploy, chưa kiểm /me.

**Hướng giải:** Đổi job sequencing; auth smoke/coverage gate trước active work, rate/safety controls và authorization scope.

### Bài 19 — Findings sau sửa auth tăng mạnh

**Tình huống:** Alert count từ 0 lên 4 dù code không đổi.

**Hướng giải:** Scanner có thể vừa khám phá private endpoints; không tự kết luận regression. So inventories, scan config, coverage và từng finding.

### Bài 20 — SAST không thấy issue nên bỏ DAST

**Tình huống:** CodeQL/Semgrep 0 findings, ZAP login-only.

**Hướng giải:** Không thể thay DAST runtime test bằng SAST alone. Báo DAST coverage gap; kiểm SAST health/rules độc lập và alternative tests khi cần.

### Bài 21 — CI parse report cũ

**Tình huống:** ZAP fail nhưng report từ tuần trước còn, parser lấy file đó.

**Hướng giải:** Require new run ID, timestamp, SHA, plan hash; report stale làm gate INCOMPLETE/STALE_RESULT.

### Bài 22 — Query parameter làm URL count phình

**Tình huống:** Spider tìm 500 URLs do invoice ID/page queries.

**Hướng giải:** Normalize route-method operations, đưa các IDs vào object-owner scenarios. Request count/URL variants không thay denominator.

### Bài 23 — Đề xuất tắt auth staging để scanner “quét hết”

**Tình huống:** Developer muốn disable authentication để DAST chạy nhanh.

**Hướng giải:** Không test được authz và sai security behavior. Giữ authentication theo production-equivalent policy, cấp test realm/user có quyền; chỉ dùng isolated test adaptations có owner và caveat.

### Bài 24 — Một endpoint bị loại vì destructive

**Tình huống:** DELETE /payments được exclude dù có trong inventory.

**Hướng giải:** Ghi EXCLUDED_BY_POLICY và owner/approval, test thay thế bằng isolated integration fixture. Không âm thầm xóa operation khỏi mẫu số để đạt 100%.

## 39. Ba mươi câu hỏi tự đánh giá và đáp án

**Câu 1.** Vì sao 0 DAST alerts có thể xảy ra dù ứng dụng có lỗi?

**Đáp án:** Scanner có thể chưa tới vùng cần kiểm do auth/crawl/scope lỗi, chưa bật checks phù hợp hoặc thiếu runtime state.

**Câu 2.** HTTP 302 về /login thường gợi ý gì?

**Đáp án:** Chưa có session phù hợp, nhưng phải xem redirect, Context, auth guard và routing để kết luận.

**Câu 3.** Nếu /api/v1/me 401 thì authenticated execution coverage có đạt không?

**Đáp án:** Không với identity scenario đó; 401 có thể là expected negative test riêng.

**Câu 4.** Vì sao HTML login trả HTTP 200 không phải API success?

**Đáp án:** Status 200 không chứng minh JSON handler/identity đúng; cần schema/marker.

**Câu 5.** Context trong ZAP chứa những gì?

**Đáp án:** URLs/include-exclude scope, authentication/session/verification và users.

**Câu 6.** Có Context user là spider sẽ tự dùng user đó?

**Đáp án:** Không chắc; job phải được cấu hình user tương ứng khi chạy authenticated crawl.

**Câu 7.** Tại sao Authentication Tester quan trọng?

**Đáp án:** Kiểm ZAP có thể login, nhận session và xác minh state trước automation; không chỉ kiểm credentials nhìn đúng.

**Câu 8.** Chỉ báo logged-in tốt cần điều kiện gì?

**Đáp án:** Xuất hiện chỉ khi user thực sự authenticated, có negative control rõ; tốt hơn nếu xác minh user/tenant.

**Câu 9.** Unknown/noindicator trong Authentication Statistics nói gì?

**Đáp án:** Verification chưa rõ hoặc thiếu indicator; cần kiểm configuration/response, không mặc định logged-in.

**Câu 10.** Loggedinandout cao thường gợi ý gì?

**Đáp án:** Cả hai indicators cùng match hoặc thiết kế regex sai, cần sửa.

**Câu 11.** Vì sao Browser Based phù hợp SPA/SSO?

**Đáp án:** Có thể thực thi các bước JS/multi-step login theo add-on/version, nhưng vẫn cần smoke và context.

**Câu 12.** Traditional spider khác Client Spider?

**Đáp án:** Traditional đọc HTML links nhanh, Client Spider khám phá hành vi modern JS apps hiệu quả hơn theo docs.

**Câu 13.** Client Spider tự sửa login sai không?

**Đáp án:** Không. Nó vẫn cần Context/User và session hợp lệ.

**Câu 14.** OpenAPI import 100% chứng minh gì?

**Đáp án:** Các operations được nhận diện theo spec, không chứng minh đã exercise/authenticate/security validate.

**Câu 15.** Vì sao cần route–method denominator?

**Đáp án:** GET và PATCH cùng path có behavior và authorization khác nhau.

**Câu 16.** Authenticated execution khác discovered như thế nào?

**Đáp án:** Exercised cần valid identity/body/state đến handler, còn discovered chỉ có URL/operation nhận diện.

**Câu 17.** /me 200 đúng user có đủ cho BOLA coverage không?

**Đáp án:** Không. Cần object owner/tenant positive–negative scenarios.

**Câu 18.** Positive control cho B1 là gì?

**Đáp án:** Viewer-B có quyền GET B1 và nhận đúng B_ONLY_TEST.

**Câu 19.** Viewer-A GET B1 403 chưa kiểm side effects vì sao chưa hoàn chỉnh?

**Đáp án:** Denied request vẫn có thể ghi DB/queue trước khi trả lỗi; cần state oracle.

**Câu 20.** ZAP có tự biết expected authorization matrix không?

**Đáp án:** Không mặc định; generic DAST cần security integration tests/manual oracles.

**Câu 21.** SAST có thể giúp gì khi ZAP login-only?

**Đáp án:** Phân tích code paths và candidates ngoài runtime reachability; không thay authenticated DAST.

**Câu 22.** CodeQL/ Semgrep 0 findings có chữa được auth gap của ZAP không?

**Đáp án:** Không. Những mức kiểm khác nhau, cần báo status riêng.

**Câu 23.** ActiveScan chạy khi nào?

**Đáp án:** Chỉ sau ủy quyền, auth smoke, scope/rate/fixtures/stop conditions đủ và active scan được phép.

**Câu 24.** Exit code 0 có đủ để cho CI PASS?

**Đáp án:** Không. Cần scan health, target SHA, auth, endpoint execution, security oracles và findings policy.

**Câu 25.** Nếu alerts tăng sau auth fix có nghĩa code vừa regress?

**Đáp án:** Không nhất thiết. Scanner có thể mới tới private attack surface.

**Câu 26.** Nguyên nhân hệ thống quan trọng của false-green CI?

**Đáp án:** Gate chỉ dựa 0 alerts/scan completion mà thiếu auth/coverage evidence.

**Câu 27.** Burp recorded login thất bại thì scan có luôn fail toàn bộ không?

**Đáp án:** Không; theo PortSwigger scan có thể tiếp tục public-only, nên cần status checker và coverage assertions.

**Câu 28.** Tại sao không scan IdP production trong login workflow?

**Đáp án:** Login dependency không cấp quyền audit third-party/production IdP; phải giới hạn scope.

**Câu 29.** Kết quả INCOMPLETE khác FAIL security như thế nào?

**Đáp án:** Incomplete là thiếu evidence do tooling/auth; FAIL là security assertion hoặc confirmed blocker không đạt.

**Câu 30.** Một báo cáo tốt của case này phải có gì?

**Đáp án:** Root cause đã xác minh, run/build/plan IDs, HTTP/auth evidence redacted, before-after coverage, remaining gaps, owner, corrective/preventive actions và retest outcome.

## 40. Checklist kiểm toán DAST khi crawler chỉ thấy login

### A. Giấy phép, phạm vi và an toàn

- [ ] Scanner dùng đúng môi trường staging đã được chủ sở hữu phê duyệt.
- [ ] API/portal/IdP hosts được phân loại authorized target hoặc auth dependency.
- [ ] Không tự active scan IdP hoặc partner ngoài phạm vi.
- [ ] Test identities và tenants dùng synthetic data, không dùng khách hàng thật.
- [ ] Quyền thử nghiệm theo phương thức GET/POST/PATCH/DELETE được phê duyệt.
- [ ] Có excluded destructive paths và alternative security tests.
- [ ] Có rate/time/concurrency budget và stop conditions.
- [ ] Có test data reset/cleanup và on-call owner.
- [ ] Không thu thập JWT/cookies/passwords thật trong báo cáo.
- [ ] DAST active checks chưa được bật khi auth/scope chưa đúng.
- [ ] Có xác minh scanner version/add-ons và browser/driver tương thích.
- [ ] Không coi license tool là quyền quét host bất kỳ.

### B. Inventory và baseline trước scan

- [ ] Có source/build SHA và deployment digest đúng.
- [ ] Có canonical route-method inventory từ API owner/route map.
- [ ] REST GET và PATCH cùng path được đếm là hai operations.
- [ ] Public operations và protected operations được tách.
- [ ] Có GraphQL/WebSocket/gRPC/async operations nếu ứng dụng dùng.
- [ ] Có high-risk resources, tenant roles và ownership matrix.
- [ ] Có expected security positive/negative controls.
- [ ] Có feature flags/test fixtures giúp UI hiển thị flows.
- [ ] API schema import trỏ đúng test host, không phải production.
- [ ] Inventory cùng version với ứng dụng được scan.
- [ ] Đã xác định những routes không được quét, giữ ledger.
- [ ] Mẫu số độc lập với crawler/site map và alert report.

### C. Context, Authentication Tester và Session

- [ ] Context URLs, include/exclude regex khớp portal/API.
- [ ] IdP là approved login dependency, không lẫn target scan.
- [ ] Context có authentication method phù hợp app.
- [ ] Context có Session Management đúng cookie/header/script.
- [ ] Context có user với credentials test trong secret store.
- [ ] Authentication Tester chạy thành công trên sandbox.
- [ ] Authentication Tester không vô ý ghi đè Context quan trọng.
- [ ] Browser/headless driver và TLS trust hoạt động ở CI runner.
- [ ] CSRF token/login flow không dùng stale replay.
- [ ] SSO state/nonce/PKCE flow được xử lý đúng.
- [ ] MFA/CAPTCHA không bị bypass production để chạy scanner.
- [ ] Cookie Domain, Path, SameSite, Secure và expiry đã được kiểm.
- [ ] Bearer header được gửi đúng API host/context khi cần.
- [ ] User A và B không chia sẻ token/cookie jar vô ý.
- [ ] Có detection của logout/expired session.
- [ ] Không có hardcoded secrets trong YAML hay CI logs.

### D. Verification và HTTP evidence

- [ ] GET /me trả JSON identity/tenant đúng.
- [ ] Anonymous /me bị denied theo policy.
- [ ] Expired token không được nhận nhầm là logged-in.
- [ ] Logged-in indicator không match HTML login public.
- [ ] Logged-out indicator có negative control.
- [ ] Loggedinandout/noindicator/unknown được review.
- [ ] ZAP Authentication Statistics được xem theo spider/ascan component.
- [ ] Có mid-scan identity/session health check.
- [ ] GET own A1 thành công và chứa marker A.
- [ ] GET own B1 bằng viewer-B thành công và chứa marker B.
- [ ] Cross-tenant negative được xem cùng positive controls.
- [ ] 302/303 Location chains được kiểm.
- [ ] 401/403/415/429 được giải thích theo context.
- [ ] HTTP 200 trả HTML login không tính là API success.
- [ ] Cookies/tokens trong HTTP History đã redacted.
- [ ] Có evidence từ request tới đúng protected handler, không chỉ middleware.

### E. Crawler, import và scan mode

- [ ] Spider job gắn đúng user name trong Context.
- [ ] Client Spider job gắn đúng user nếu SPA cần.
- [ ] Traditional spider và Client Spider được chọn theo app thực.
- [ ] Chỉ dùng AJAX Spider legacy nếu có lý do/version phù hợp.
- [ ] Browser crawl không rời allowed scope.
- [ ] Login loop không diễn ra trong scan.
- [ ] API definition được import đúng server/operations.
- [ ] Imported operation không bị gọi là exercised khi toàn 401.
- [ ] POST/PATCH request bodies và Content-Type hợp schema.
- [ ] Scan configuration ghi passive/active checks đang bật.
- [ ] Bounded active scan được chủ ứng dụng phê duyệt riêng.
- [ ] OAST/redirects/external calls được kiểm theo egress policy.
- [ ] Scanner warnings/errors/timeouts đã được thu và phân loại.
- [ ] Site map được reconcile với inventory, có danh sách missing.
- [ ] Client/SPA routing và feature flags được đánh giá theo role.

### F. Business authorization và test data

- [ ] Có ít nhất hai identities ở hai tenant giả.
- [ ] Có các resource fixtures A1/B1 tồn tại và hợp lệ.
- [ ] Có own-positive của cả A và B.
- [ ] Có cross-tenant-negative từ A tới B và ngược lại.
- [ ] Có function-level role-negative test.
- [ ] Có property-level security assertions với sensitive fields.
- [ ] Có lifecycle state tests cho draft/paid/export.
- [ ] Có no-side-effect assertions cho denied writes.
- [ ] Admin crawl không bị coi là kiểm quyền viewer/editor.
- [ ] Role-presence và role-scenario coverage tách biệt.
- [ ] Negative 403/404 chỉ validated nếu controls đạt.
- [ ] Các gaps được gán owner và due date.
- [ ] Không gộp findings generic scanner với business policy results.

### G. CI/CD, báo cáo và governance

- [ ] Source SHA, target build, scanner version và plan hash được ghi.
- [ ] Report thuộc run hiện tại, không cached/stale.
- [ ] Scanner failure, auth failure và security finding có trạng thái khác nhau.
- [ ] CI chặn hoặc review khi /me fail.
- [ ] CI phát hiện protected execution = 0.
- [ ] CI có coverage floor được risk owner phê duyệt.
- [ ] High-risk missing route/role cases có hard gates riêng.
- [ ] Coverage report cho xem tử số, mẫu số, exclusions.
- [ ] Alerts 0 không được dùng một mình làm security PASS.
- [ ] SAST Semgrep/CodeQL có evidence/health riêng, không thay DAST.
- [ ] Authentication Stats được dùng làm tín hiệu, không là business oracle.
- [ ] Findings mới sau auth fix được triage theo evidence.
- [ ] Findings trùng được dedupe nhưng giữ provenance.
- [ ] Approved risk exceptions có owner/expiry và compensating controls.
- [ ] Scan profile, Context, authentication và CI policy có change review.
- [ ] Có regression test chống mất user parameter/login selector.
- [ ] Có alert khi login redirects tăng hoặc scan runtime giảm đột ngột.
- [ ] Secrets/PII được redacted, evidence có ACL và retention.
- [ ] Incident report có corrective và preventive actions.
- [ ] Release verdict chỉ áp dụng cho **tested scope/build**, không toàn bộ hệ thống.

## 41. Mẫu báo cáo điều tra và bàn giao kết quả

Mẫu sau dùng cho incident/work item nội bộ; **không phải ZAP AF plan hay một báo cáo quét thật**.

~~~yaml
incident:
  id: "DAST-LOGIN-ONLY-DEMO-001"
  title: "DAST không thấy lỗi vì crawler chỉ đến trang đăng nhập"
  date: "2026-12-07"
  environment: "isolated-staging"
  classification: "INCOMPLETE_AUTHENTICATED_COVERAGE"
  affectedService: "Billing Portal"
  affectedBuild: "DEMO-BUILD-SHA"
  owner: "appsec-and-billing-team"
  approvedScopeRef: "restricted://scan-authorization"

observed:
  zapVersion: "RECORD_ACTUAL_VERSION"
  zapPlanHash: "RECORD_ACTUAL_HASH"
  ciRunId: "DEMO-CI-RUN"
  jobStatus: "COMPLETE"
  highAlerts: 0
  mediumAlerts: 0
  loginRedirectsObserved: true
  identitySmokeStatus: 401
  authenticationStatus: "NOT_VERIFIED"
  networkEvidenceRef: "restricted://history/redacted"
  authStatisticsRef: "restricted://auth-stats"

coverageBefore:
  expectedRestOperations: 18
  discoveredOperations: 2
  authenticatedExercisedOperations: 0
  requiredAuthorizationScenarios: 24
  validatedAuthorizationScenarios: 0
  verdict: "INCOMPLETE_AUTH_COVERAGE"

rootCause:
  symptom: "ZAP only reaches login/static pages"
  directlyObserved: "No authenticated /me response"
  candidateCause: "Spider user not selected or auth flow failed"
  verifiedRootCause: "RECORD_AFTER_INVESTIGATION"
  systemicCause: "CI gate considered zero alerts sufficient"
  confidence: "PENDING"

correctiveActions:
  - action: "Validate ZAP Authentication Tester flow"
    owner: "appsec"
    evidence: "NOT_EXECUTED"
  - action: "Select configured user in spider/Client Spider jobs"
    owner: "platform"
    evidence: "NOT_EXECUTED"
  - action: "Verify /me identity and A/B positive controls"
    owner: "billing-team"
    evidence: "NOT_EXECUTED"
  - action: "Compare protected route-method inventory"
    owner: "api-owner"
    evidence: "NOT_EXECUTED"

preventiveActions:
  - action: "Add fail-closed auth/coverage quality gate"
    owner: "devops"
  - action: "Protect ZAP Context/CI policy changes"
    owner: "appsec"
  - action: "Add nightly login/session regression smoke"
    owner: "platform"

coverageAfter:
  discoveredOperations: "RECORD_ACTUAL"
  authenticatedExercisedOperations: "RECORD_ACTUAL"
  validatedAuthorizationScenarios: "RECORD_ACTUAL"
  highRiskGaps: "RECORD_LIST"
  verdict: "NOT_YET_DETERMINED"

releaseDecision:
  status: "INCOMPLETE"
  approvedBy: "RECORD_AUTHORIZED_ROLE"
  nextReviewDate: "YYYY-MM-DD"
  caveat: "No security pass without verified protected coverage"
~~~

### 41.1. Cách chuyển mẫu thành báo cáo thật

1. Ghi **actual HTTP History và job logs** sau khi đã redacted.
2. Điền root cause chỉ khi có evidence; không biến candidateCause thành verifiedRootCause sớm.
3. Gắn scan ID, build SHA, plan hash và đúng report tương ứng.
4. Điền inventory denominator từ API owner, không từ ZAP crawler.
5. Điền /me identity, positive controls, verified operation counts.
6. Ghi các cases **NOT_TESTED/INCOMPLETE/EXCLUDED_BY_POLICY** rõ ràng.
7. Phân biệt **auth fix verified** với **overall security gate pass**.
8. Giao corrective/preventive actions và due dates cụ thể.
9. Chỉ approve release theo policy hiện hành của tổ chức.
10. Theo dõi regression khi IdP, SPA, cookie hoặc scanner thay đổi.

### 41.2. Một đoạn tóm tắt có thể gửi đội phát triển

> Lần DAST trước không tạo được bằng chứng kiểm các API sau đăng nhập. HTTP History cho thấy crawler tập trung vào /login, còn /api/v1/me không xác minh được test identity. Chúng ta sẽ xác thực lại Context/User/verification bằng Authentication Tester, thử lại với scoped crawler và đối chiếu route-method inventory. Cho đến khi private handler execution và các kiểm thử phân quyền bắt buộc đạt, trạng thái là **INCOMPLETE_AUTH_COVERAGE**, không phải **NO_VULNERABILITIES**.

### 41.3. Phạm vi câu trả lời cho audit và stakeholder

- **Đã xác minh:** job chạy, HTTP traces, hiện trạng auth, route inventory.
- **Chưa xác minh:** root cause nếu cần thêm logs/indicators.
- **Rủi ro:** private API scan coverage thiếu, business authorization tests chưa được thực hiện.
- **Controls đang có:** SAST/other integration tests, với limitations riêng.
- **Hành động:** fix auth, restore coverage, run approved tests, triage findings.
- **Tình trạng release:** dựa vào policy và risk owner, không suy diễn từ scanner alerts.

## 42. Tài liệu tham khảo chính thức

Các nguồn dưới đây là nơi kiểm **cú pháp, hành vi công cụ và giới hạn theo phiên bản**. Những số liệu case study và YAML report nội bộ của bài hoàn toàn minh họa. Tài liệu PortSwigger liên quan đến recorded login được ghi cập nhật **02/12/2026**; tính năng ZAP phụ thuộc **core và add-on versions** thực tế.

### OWASP ZAP — Authentication và verification

- [ZAP — Authentication Overview](https://www.zaproxy.org/docs/authentication/) — phương pháp kiểm authenticated scanning.
- [ZAP — Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) — Context/auth methods, statistics và gợi ý kiểm GUI trước.
- [ZAP — Authentication Helper](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/) — Browser Based, auto-detect và quy trình hỗ trợ.
- [ZAP — Authentication Tester Dialog](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/auth-tester/) — kiểm auth và session, lưu ý Context.
- [ZAP — Browser Based Authentication](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/browser-auth/) — browser steps, browserId và AF config.
- [ZAP — Authentication Statistics](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — loggedin/loggedout/unknown/noindicator theo component.
- [ZAP — Automation Framework Environment](https://www.zaproxy.org/docs/desktop/addons/automation-framework/environment/) — Context, users, verification, session management và parameters.
- [ZAP — Use the Authenticated Context](https://www.zaproxy.org/docs/authentication/use-the-context/) — export context, jobs with user, headless browser.
- [ZAP — Authentication Tester Workflow](https://www.zaproxy.org/docs/authentication/run-auth-tester/) — test phương thức Browser Based trước automation.

### OWASP ZAP — Crawler, API imports và CI

- [ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — plan jobs, -autorun, job order và report.
- [ZAP — Spider Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-spider/) — spider job, context/user/maxDuration.
- [ZAP — Client Side Integration Automation](https://www.zaproxy.org/docs/desktop/addons/client-side-integration/automation/) — spiderClient cho modern web apps.
- [ZAP — AJAX Spider](https://www.zaproxy.org/docs/desktop/addons/ajax-spider/) — khả năng và ghi chú về Client Spider.
- [ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) — API import, targets và openapi.urls.added.
- [ZAP — OpenAPI Automation Framework](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) — openapi job, apiFile/apiUrl/user/targetUrl.
- [ZAP — Active Scan Job](https://www.zaproxy.org/docs/desktop/addons/automation-framework/job-ascan/) — activeScan chỉ dùng với mục tiêu được phép.
- [ZAP — Client Spider](https://www.zaproxy.org/docs/desktop/addons/client-side-integration/client-spider/) — browser/client crawling.
- [ZAP — Authentication Statistics API](https://www.zaproxy.org/docs/desktop/addons/authentication-statistics/) — thống kê theo components.

### Burp Suite — một trường hợp tương tự

- [PortSwigger — Authenticated Scanning](https://portswigger.net/burp/documentation/scanner/authenticated-scanning) — login credentials vs recorded sequences.
- [PortSwigger — Recorded Login Sequences](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-sequences) — SSO/multi-step và recording.
- [PortSwigger — Best Practices for Recorded Logins](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/recorded-login-best-practice) — browser, MFA, login-only risk.
- [PortSwigger — Troubleshooting Recorded Logins](https://portswigger.net/burp/documentation/scanner/authenticated-scanning/troubleshooting-recorded-logins) — event logs/status checker/replay.
- [PortSwigger — DAST Recorded Logins](https://portswigger.net/burp/documentation/dast/user-guide/scanning-web-apps/configure-authentication/recorded-logins) — status checker/pre-scan checks.

### SAST, API security và phương pháp xác minh

- [Semgrep Documentation](https://semgrep.dev/docs/) — SAST patterns/taint và CI.
- [CodeQL Documentation](https://codeql.github.com/docs/) — source analysis, database và dataflow queries.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm authentication, session và authorization.
- [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/) — BOLA, BFLA và API security.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny-by-default, least privilege và authorization verification.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) — canonical API operation inventory.

**Kết luận:** Tình huống **“DAST không thấy lỗi vì crawler chỉ đến trang đăng nhập”** không phải chiến thắng của security controls và cũng chưa đủ để kết luận engine DAST kém hiệu quả. Đó là một vấn đề **authenticated reachability và evidence quality**. Hãy dùng **ZAP Authentication Tester, Context/User, verification indicators, HTTP History, Client Spider và OpenAPI** để chứng minh crawler vào được vùng private; sau đó đo **discovery → authenticated execution → security validation** trên inventory độc lập. Đưa các điều kiện này vào CI fail-closed, giữ Semgrep/CodeQL là lớp SAST bổ trợ và dùng security integration tests cho role/tenant/ownership. Một kết quả 0 alerts chỉ có ý nghĩa khi biết **scanner đã kiểm chính xác những API, phiên đăng nhập và kịch bản bảo mật nào**.
