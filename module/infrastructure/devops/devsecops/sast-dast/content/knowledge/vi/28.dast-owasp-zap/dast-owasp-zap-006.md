# Cấu hình người dùng, đăng nhập và nhận diện phiên hợp lệ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Authentication** (xác thực danh tính), **Session Management** (duy trì/thu hồi phiên) và **Authorization** (quyền thực hiện hành động trên tài nguyên).
- Xây dựng **Context** trong **OWASP ZAP**, giới hạn đúng host, đường dẫn, loại request và các endpoint được cấp phép; xác định đối tượng được phép quét và các endpoint phải loại trừ.
- Cấu hình các **Users** đại diện cho vai trò, tenant, chủ sở hữu tài nguyên và trạng thái phiên; quản lý tài khoản test/secret một cách an toàn.
- Lựa chọn hoặc thiết kế **authentication method** phù hợp: form login, JSON/API login, browser-based login, script-based hay cơ chế được phiên bản ZAP hỗ trợ.
- Xác định **session management method**, cookie, bearer token, CSRF token, các lần chuyển hướng và bước refresh token khi cần.
- Thiết lập và kiểm chứng **logged-in / logged-out indicators**; tránh nhầm HTTP 200 của login page, 302 tới trang đăng nhập hoặc 403 do thiếu quyền thành “đã đăng nhập và kiểm tra đủ”.
- Chạy kiểm tra có xác thực theo user trong môi trường thử nghiệm, xác nhận **phiên còn hợp lệ xuyên suốt quá trình quét** và đo coverage trên các route private.
- Phân biệt cảnh báo SAST (Semgrep, CodeQL) với bằng chứng DAST (ZAP) trên ứng dụng đang chạy, và biết khi nào cần integration test riêng cho **BOLA/BFLA**.
- Thiết kế luồng CI/CD có bằng chứng **positive/negative controls, scan health, identity, coverage và trạng thái BLOCKED/INCONCLUSIVE** thay vì suy “0 alert = an toàn”.
- Xử lý tình huống MFA, SSO/OIDC, SPA, session timeout, CSRF, logout và giới hạn tốc độ mà không bỏ qua bảo vệ hoặc thực hiện quét ngoài phạm vi.

## 1. Bài toán: quét API riêng tư với một phiên đăng nhập thật sự hợp lệ

Module **DEVSECOPS_SAST_DAST** hướng tới việc phân biệt **SAST** (phân tích mã tĩnh) với **DAST** (kiểm tra hành vi ứng dụng đang chạy), dùng công cụ phù hợp như **Semgrep, CodeQL, ZAP** và đưa kết quả đáng tin cậy vào quy trình CI/CD. Với DAST, chất lượng kết quả phụ thuộc không chỉ vào rule hay số request mà còn vào **đúng vai trò, đúng phiên và đúng tài nguyên**.

Giả sử hệ thống thử nghiệm **reports-api** có:

~~~text
Base URL: https://reports.staging.example.test
Được phép: tài khoản và dữ liệu giả trong staging cô lập
MEMBER_A / tenant T1: sở hữu báo cáo RPT-A
MEMBER_B / tenant T1: không sở hữu, không được chia sẻ RPT-A
MEMBER_C / tenant T2: không được xem báo cáo thuộc T1
ADMIN_TEST: quyền quản trị có giới hạn trong môi trường thử
ANONYMOUS: chưa xác thực
~~~

Một kiểm thử đúng cần trả lời:

1. ZAP có gửi **request đến host, method và route được cấp phép** hay không?
2. Request có thực sự mang danh tính **MEMBER_A** (hoặc actor đã chọn) hay chỉ mang cookie hết hạn?
3. Tài khoản có vào được **route private** mà role đó lẽ ra được phép truy cập không?
4. Nếu thử truy cập chéo đối tượng, phản hồi có được phân tích theo **quy tắc owner/tenant**, không chỉ nhìn status code?
5. Khi phiên hết hạn trong scan dài, ZAP có phát hiện mất xác thực và hồi phục hợp lệ, hay vẫn quét trang đăng nhập?
6. Báo cáo có ghi rõ phần nào **đã kiểm**, phần nào **chưa chạy, bị chặn hoặc ngoài phạm vi**?

**Điểm mấu chốt:** Một lần quét ZAP không có cảnh báo nhưng gửi toàn bộ request dưới danh tính **ANONYMOUS** không đủ để kết luận API private an toàn.

### 1.1. Ba lớp kiểm soát thường bị nhầm

| Lớp | Câu hỏi | Dấu hiệu có thể dùng | Không đủ để kết luận |
|---|---|---|---|
| **Authentication** | Request do principal nào gửi? | Server session/token, endpoint identity fixture, auth event | Có cookie hoặc nhận 200 từ trang login |
| **Session management** | Phiên đó còn hiệu lực, được duy trì và thu hồi đúng không? | Response private hợp lệ theo actor, renewal/logout test | Một lần login success ở đầu job |
| **Authorization** | Principal được phép làm action với object này không? | Matrix actor–action–object–tenant, fixture và kiểm chứng hậu quả | Mọi 403 đều chứng minh business policy đúng |

Ví dụ **MEMBER_A** có thể đã đăng nhập đúng nhưng vẫn không được **DELETE** báo cáo; **MEMBER_B** có thể đăng nhập đúng nhưng không được **GET RPT-A**. Thiếu quyền **không phải** mất đăng nhập. Cần xác định rõ ranh giới trước khi viết indicator.

### 1.2. Vì sao SAST không thay ZAP và ZAP không thay SAST?

| Phân tích tĩnh | Kiểm tra động |
|---|---|
| Semgrep/CodeQL có thể tìm lời gọi guard/sink, đường dữ liệu, cấu hình auth đáng ngờ | ZAP quan sát HTTP response/cookie/redirect khi API vận hành |
| Đọc mã không cần ứng dụng chạy | Cần host đang chạy, mạng và account hợp lệ |
| Có thể thấy code path chưa từng được gọi trong test | Chỉ có bằng chứng về những request/actor/fixture đã thật sự thực hiện |
| Rule có thể báo false positive do thiếu framework context | DAST có thể false negative khi login thất bại hoặc session hết hạn |

Ví dụ một controller thiếu annotation phân quyền chưa chắc có lỗi nếu service hoặc gateway có guard. Ngược lại, ZAP nhận **403** có thể chỉ vì một lớp CSRF/WAF chặn request trước khi vào policy kiểm tra owner. Cần kết hợp bằng chứng và tránh khẳng định quá phạm vi.

### 1.3. Quy trình tổng quan

~~~mermaid
flowchart TD
    A[Phạm vi và môi trường thử được duyệt] --> B[ZAP Context: include/exclude URLs]
    B --> C[Authentication & Session Management]
    C --> D[Users / Roles / Fixtures]
    D --> E[Test login + xác minh identity]
    E --> F{Authenticated positive control PASS?}
    F -->|Không| G[BLOCKED_AUTH, sửa config, không tính private coverage]
    F -->|Có| H[Spider/HTTP/API test đúng scope dưới user]
    H --> I[Giám sát logged-in/out và session expiry]
    I --> J[Test âm cho quyền/tenant với actor phù hợp]
    J --> K[Triage findings, tính coverage, giữ evidence]
    K --> L[CI gate + report theo policy]
~~~

**Không bật active scan trên production hoặc các thao tác ghi/xóa thật** chỉ để đạt số request. Bài này sử dụng tài khoản, đối tượng và endpoint **giả định ở môi trường staging được cấp phép**; không phải quy trình xâm nhập một hệ thống không thuộc quyền kiểm thử.

## 2. Chuẩn bị trước khi cấu hình ZAP

### 2.1. Xác lập scope bằng văn bản

Trước một scan, người sở hữu hệ thống và người kiểm thử thống nhất:

| Thuộc tính | Ví dụ phòng lab |
|---|---|
| Môi trường | staging/test ring cô lập |
| Base URL | https://reports.staging.example.test |
| Host/port | Chỉ hostname/port được ghi rõ trong phê duyệt |
| API scope | GET và những route an toàn được duyệt |
| Authentication | Tài khoản test dùng cookie hoặc bearer token theo app |
| Users | MEMBER_A, MEMBER_B, MEMBER_C, ADMIN_TEST |
| Data | RPT-A, RPT-B được tạo chỉ cho bài lab |
| Không được thử | Production, payment thật, email/SMS thật, logout của người dùng khác, destructive endpoints |
| Tốc độ | Rate/concurrency do owner phê duyệt |
| Thời gian | Test window, owner giám sát và ngưỡng dừng |
| Evidence | Chỉ metadata và HTTP mẫu đã che secret |

Các hostname dùng miền **example.test** chỉ để minh họa; chúng không phải đích hiện hữu. Không đoán host thật từ tên repo hoặc dùng một URL ngẫu nhiên trên internet làm target.

### 2.2. Ma trận người dùng và quyền thử nghiệm

| Principal | Tenant | RPT-A | RPT-B | Chức năng admin |
|---|---|---|---|---|
| ANONYMOUS | Không có | Không | Không | Không |
| MEMBER_A | T1 | Được GET (chủ sở hữu) | Không, nếu RPT-B là riêng của B | Không |
| MEMBER_B | T1 | Không | Được GET nếu thuộc B | Không |
| MEMBER_C | T2 | Không | Không | Không |
| ADMIN_TEST | Theo chính sách lab | Chỉ những quyền đã cấp bằng test policy | Chỉ những quyền đã cấp | Giới hạn |

Với BOLA, một ca test đơn lẻ **MEMBER_A GET RPT-A = 200** chỉ xác nhận đường được phép. Cần thêm ca **MEMBER_B GET RPT-A** và **MEMBER_C GET RPT-A** để kiểm tra sự cô lập theo owner/tenant; những ca âm phải dùng **phiên còn hiệu lực** của B/C.

### 2.3. Chuẩn bị danh tính và fixture

1. Mỗi account test có **principal ID giả lập, role và tenant** được owner xác nhận.
2. Mỗi account có **mật khẩu/token được tạo riêng cho lab**, lưu trong secret store hoặc phương thức bảo mật của môi trường.
3. Tài nguyên có **owner, tenant và trạng thái chia sẻ** xác định; không dùng ID của người dùng thật.
4. Có một route hợp lệ để xác minh account đang hoạt động, ví dụ GET /api/reports/my hoặc **endpoint identity dành riêng cho staging**.
5. Có chính sách reset fixture và thu hồi/đổi credentials sau scan.
6. Có positive control và negative control cho từng actor cần test.

Không đưa plaintext mật khẩu vào bài học, repo, ZAP session file chia sẻ hay CI log. File ZAP session/export có thể chứa request headers, cookie hoặc body nhạy cảm; bảo vệ quyền truy cập và thời gian lưu.

### 2.4. Kiểm tra điều kiện mạng/TLS trước khi đụng đến auth

Xác nhận:

- Target dùng đúng **HTTPS host/port** được phép, chứng chỉ hợp lệ với môi trường kiểm thử.
- ZAP proxy, DNS, container network và browser có thể kết nối đích.
- Reverse proxy/gateway có rewrite path hay session cookie domain/path riêng không.
- Có rate limit/WAF/CSRF policy có thể ảnh hưởng phép test không.
- Mọi chuyển hướng SSO/login sang host khác đã nằm trong **scope được duyệt** hay chưa.

**Không tắt xác minh TLS để “sửa login” một cách mặc định.** Một lỗi chứng chỉ cần được điều tra và cấu hình trust phù hợp cho test environment; không dùng cách bỏ qua chứng chỉ để tăng coverage giả.

## 3. Context trong ZAP: ranh giới của người dùng và phiên

### 3.1. Context là gì?

Trong ZAP, **Context** là nhóm URL/request thuộc cùng phạm vi ứng dụng, nơi có thể gắn các cấu hình như **authentication, session management, users** và các quy tắc include/exclude. Context giúp ZAP hiểu **những request nào thuộc ứng dụng cần thử**; nhưng một Context đúng URL **không tự đồng nghĩa scanner đã có quyền truy cập private API**.

Một kiến trúc hợp lý:

~~~text
Context "reports-staging"
  Included:
    https://reports.staging.example.test/api/...
    và login/identity routes thuộc phạm vi phê duyệt

  Excluded:
    logout, delete/export/admin actions chưa được cấp phép
    các host nằm ngoài scope

  Authentication:
    method + login flow + verification

  Session management:
    cookie/token scheme theo app

  Users:
    MEMBER_A / MEMBER_B / MEMBER_C ...
~~~

Đừng cấu hình include quá rộng như **mọi domain hoặc mọi URL**. Với một ứng dụng có SSO trên domain khác, việc ứng dụng cần redirect qua Identity Provider **không có nghĩa** tự động được phép spider/active-scan Identity Provider đó.

### 3.2. Cách làm trong giao diện ZAP (khái niệm)

Giao diện và tên menu có thể khác nhau giữa phiên bản/add-on. Luồng phổ biến:

1. Mở ZAP trên máy hoặc môi trường thử nghiệm đã phê duyệt.
2. Tạo một **Context** mới, đặt tên diễn đạt đúng scope.
3. Đưa những URL hợp lệ vào **Include in Context** bằng biểu thức/phương thức UI mà phiên bản đó cung cấp.
4. Xác định các đường dẫn **Exclude from Context / scanner scope** cho hành động chưa được phép.
5. Chọn **Authentication** phù hợp với ứng dụng, cùng **Session Management** theo cookie/token.
6. Cấu hình **Users** trong Context, mỗi user mang credentials lab riêng.
7. Đặt **logged-in / logged-out indicators** hoặc cơ chế **verification** được tính năng hiện hành hỗ trợ.
8. **Test Authentication** / kiểm tra bằng request nhỏ nếu tính năng cung cấp, không chạy active scan rộng ngay.
9. Chỉ sau khi positive control PASS mới chạy spider/scan đúng user, đúng phạm vi.

Không giả định mọi phiên bản ZAP đều có cùng nút **Test Authentication**, cùng loại authentication method hoặc cùng cách bật authenticated scan. Cần đối chiếu **Help của bản cài đặt** và các add-on thực tế; nếu chức năng không có, chuyển sang cách xác minh thủ công hoặc script integration được phê duyệt.

### 3.3. Ví dụ regex include/exclude cần giữ đúng scope

Giả sử chỉ cho phép kiểm tra API trong cùng một host:

~~~text
Include (minh họa):
  ^https://reports\.staging\.example\.test/api/.*$

Exclude (minh họa):
  ^https://reports\.staging\.example\.test/api/admin/.*$
  ^https://reports\.staging\.example\.test/api/reports/.*/delete$
~~~

**Regex này là ví dụ, chưa phải bộ lọc hoàn chỉnh**. Đường login có thể nằm ở /auth/login, không khớp /api/; bạn vẫn cần bảo đảm ZAP có thể gửi request xác thực hợp lệ mà **không vô tình mở rộng active-scan scope**. Một endpoint logout qua method POST có thể không thể loại an toàn chỉ bằng regex path nếu cùng route xử lý nhiều method; khi đó phải áp **method/policy constraints** ở công cụ và test harness.

Một quy tắc include/exclude dựa trên URL **không luôn phân biệt được method, body hay tác động nghiệp vụ**. Cần kết hợp test plan, phương pháp gọi có kiểm soát và cơ chế cấm action nguy hiểm của môi trường thử.

### 3.4. Scope của Context khác scope của mọi công cụ

ZAP có nhiều hoạt động: browser/proxy, spider, AJAX/Client Spider tùy add-on, passive scan, active scan, Automation Framework và các script. Không phải mọi hoạt động tự động tuân thủ cùng một chế độ in-scope khi chưa cấu hình đúng.

Trước khi chạy, xác nhận:

- Đúng Context/target đã được chọn.
- Công cụ crawl/scan đang giới hạn **in-scope URLs** theo cơ chế của phiên bản.
- Không có redirect tới host ngoài scope bị gửi request tự động không được duyệt.
- User đang dùng đúng Context và không bị trộn session.
- Các file/tài nguyên generated từ công cụ không chứa credentials bị xuất ra log công khai.

**Không coi “đã tạo Context” là bảo đảm tuyệt đối rằng mọi request ZAP gửi đều an toàn.** Kiểm tra trong History và giữ giới hạn scope ở các lớp hạ tầng khi có thể.

## 4. Chọn phương pháp đăng nhập đúng với ứng dụng

### 4.1. Đầu tiên, hiểu luồng đăng nhập thực

Hãy quan sát **một lần đăng nhập hợp lệ bằng tài khoản test được cấp quyền** trong browser hoặc API client:

~~~text
GET /login                    -> HTML/form hoặc SPA shell
GET /api/csrf                 -> token chống CSRF (nếu có)
POST /auth/session            -> credentials + CSRF/nonce
Set-Cookie: sid=<redacted>    -> session cookie (ví dụ)
GET /api/me                   -> principal identity
GET /api/reports/my           -> private data được phép
~~~

Đây là **luồng giả định**, không phải mô tả bắt buộc của ZAP hay mọi ứng dụng. Một hệ thống JWT có thể không gửi Set-Cookie; một SPA có thể dùng OIDC authorization code + PKCE, redirect nhiều lần và API dùng bearer token. Cần xác định **ứng dụng đang thật sự dùng cơ chế gì** trước khi cấu hình.

### 4.2. Bảng quyết định authentication method

| Kiểu ứng dụng | Đặc điểm | Hướng cấu hình |
|---|---|---|
| HTML form login đơn giản | POST username/password, cookie session | **Form-based authentication** nếu phiên bản hỗ trợ và flow đủ đơn giản |
| API trả JSON token | POST JSON, bearer token cho API | **JSON-based auth hoặc script/token mechanism** theo bản ZAP/add-on, có xác minh renew |
| Basic/Digest/NTLM hoặc auth proxy | Challenge/response hoặc cơ chế mạng | Chọn phương thức được bản ZAP hỗ trợ, không tự đưa password vào URL |
| SPA login với JS/redirect | Form động, browser storage, nonce, CSRF | **Browser-based authentication** hoặc kịch bản được hỗ trợ |
| OIDC/OAuth/SSO | Nhiều redirect, PKCE, callback, refresh | Browser/test-identity integration theo đúng flow và phạm vi được phép |
| MFA/passkey/CAPTCHA | Yêu cầu yếu tố người dùng thật hoặc challenge | Test account/harness được owner duyệt; không tự bypass production MFA |
| App có SAML/cookie đặc biệt | Federated login, session binding | Xác định flow và adapter được hỗ trợ, có thể cần script phù hợp |

**ZAP hỗ trợ những authentication types nào phụ thuộc bản cài đặt và add-on.** Khi nâng cấp từ phương thức cũ sang **Authentication Helper** hoặc browser-based flow, phải xác minh chức năng, lựa chọn giao diện và cách scanner cập nhật phiên thực tế.

### 4.3. Tại sao không chỉ cấu hình username/password?

Một số hệ thống yêu cầu:

- CSRF token lấy từ GET trước khi POST login.
- Cookie ban đầu do gateway cấp.
- Hidden input thay đổi mỗi lần.
- Challenge/nonce hoặc anti-bot phù hợp test.
- Redirect qua host xác thực đã được cấp phép.
- Bearer access token trong Authorization header hoặc cookie HttpOnly.
- Refresh token, session rotation sau login.
- Client JS gắn header tenant, fetch metadata hoặc local/browser storage.

Nếu chỉ POST username/password, endpoint có thể trả HTTP 200 với JSON chứa trường **error** hoặc HTML login page **thất bại**. ZAP cần **verification indicator** ở route private và/hoặc cơ chế xác minh phiên, không dựa vào status 200 của request login.

### 4.4. Không đặt credential thật vào dữ liệu học tập

~~~yaml
# MANIFEST MINH HỌA, không phải cấu hình chạy được của ZAP.
test_users:
  - name: MEMBER_A
    role: member
    tenant: T1
    username_ref: "secret-store://reports-test/member-a/username"
    password_ref: "secret-store://reports-test/member-a/password"
  - name: MEMBER_B
    role: member
    tenant: T1
    username_ref: "secret-store://reports-test/member-b/username"
    password_ref: "secret-store://reports-test/member-b/password"
  - name: MEMBER_C
    role: member
    tenant: T2
    credential_ref: "secret-store://reports-test/member-c/session"
~~~

Các đường secret-store:// chỉ là **placeholder logic**, không phải URI thật. ZAP phải nhận secret qua cơ chế mà tool/runner đang hỗ trợ, và secret không được in trong report hoặc đính kèm PR.

## 5. Session Management: giữ đúng phiên của đúng user

### 5.1. Session không chỉ là một cookie có mặt

Một ứng dụng có thể giữ trạng thái đăng nhập bằng:

- **Session cookie** do server quản lý, ví dụ tên cookie sid hoặc JSESSIONID.
- **Bearer access token** đi qua Authorization header.
- **Cookie chứa token** (có thể HttpOnly) kèm kiểm soát bảo vệ CSRF.
- Một hoặc nhiều cookie liên quan gateway, affinity, anti-CSRF, refresh.
- **Browser storage** và logic client-side trong SPA, tùy kiến trúc.

ZAP cần biết **cơ chế lấy, duy trì và đưa đúng thông tin phiên vào request**. Một chuỗi cookie bị copy từ History chỉ có thể hoạt động đến khi hết hạn hoặc bị rotate; nó không tự trở thành kế hoạch authenticated scan lâu dài.

~~~text
Login success
    ↓
Server tạo session/token và liên kết principal
    ↓
Browser/API client gửi cookie hoặc bearer ở request tiếp theo
    ↓
Server kiểm tra session còn hợp lệ
    ↓
Server áp kiểm tra quyền cho action + object
~~~

**Nhận được 200 từ /api/me chưa đủ** nếu response trả identity từ cache hoặc account không phải user được chọn. Kiểm tra principal/tenant trong dữ liệu fixture và header/cache nếu cần.

### 5.2. Cookie session: cần quan sát những gì?

Ví dụ response đã che dữ liệu:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"login":"ok"}
~~~

Sau đó một request riêng:

~~~http
GET /api/reports/my HTTP/1.1
Host: reports.staging.example.test
Cookie: sid=<REDACTED>
Accept: application/json
~~~

Các thuộc tính cần quan sát đúng ngữ cảnh:

| Thuộc tính | Ý nghĩa để chẩn đoán | Lỗi phổ biến |
|---|---|---|
| Domain | Host/domain cookie có thể được gửi tới | Login ở host khác khiến cookie không tới API |
| Path | Đường dẫn áp dụng cookie | Cookie chỉ cho /auth, không được gửi tới /api |
| Secure | Cookie được gửi qua kết nối bảo mật phù hợp | Test HTTP khiến cookie Secure không được gửi |
| HttpOnly | JS không được đọc cookie này trong browser | Nhầm ZAP phải trích từ JS; thực tế browser vẫn tự gửi |
| SameSite | Chính sách gửi cookie theo ngữ cảnh site | Redirect/cross-site login không tạo phiên như mong đợi |
| Expiration | Tuổi thọ hoặc session cookie | Quét dài dùng cookie đã hết hạn |
| Rotation | Cookie/token có thể thay đổi sau login/refresh | Reuse giá trị cũ khiến authenticated request thất bại |

**Không** bỏ Secure/HttpOnly/SameSite trong ứng dụng thật để làm cho ZAP chạy. Hãy tái tạo **đúng client flow được cấp phép** hoặc sửa cấu hình test harness, không giảm bảo vệ của sản phẩm.

### 5.3. Session management method trong ZAP

ZAP có khả năng quản lý session theo **cookie-based** và các cơ chế khác tùy phiên bản/add-on/script. Hãy chọn dựa trên request thực tế:

1. Nếu ứng dụng dùng HTTP cookie session, kiểm tra cookie được ghi nhận và gửi lại khi scan **as user**.
2. Nếu ứng dụng dùng bearer token, kiểm tra nó được gắn đúng request trong phạm vi và được thay mới khi hết hạn theo cơ chế được hỗ trợ.
3. Nếu nhiều user cùng Context, xác minh **cookie jar/token state được cô lập đúng user**; không cho request MEMBER_B vô tình mang cookie MEMBER_A.
4. Nếu test harness mở browser, kiểm tra browser profile/storage có được tái sử dụng giữa user sessions hay không.
5. Nếu logout/session invalidation xảy ra, scanner phải biết phiên cũ không còn giá trị.

Lưu ý: **ZAP Session Management** và **Authentication** là hai nhóm cấu hình khác nhau. Authentication giúp lấy phiên hợp lệ; session management đảm bảo request tiếp theo **dùng thông tin phiên đúng cách**. Verification xác định còn đăng nhập hay đã logout.

### 5.4. Bearer token và refresh

Một hệ thống API có thể trả:

~~~json
{
  "access_token": "<REDACTED>",
  "token_type": "Bearer",
  "expires_in": 600
}
~~~

Request sau cần:

~~~http
GET /api/reports/my HTTP/1.1
Host: reports.staging.example.test
Authorization: Bearer <REDACTED>
~~~

Các câu hỏi then chốt:

- Token được lấy từ response login/refresh nào, thuộc **user nào**?
- Token là access token hay refresh token, có đúng audience/scope không?
- Nếu access token hết hạn, hệ thống có refresh bằng cơ chế được cấp phép không?
- Nếu refresh thất bại hoặc token bị revoke, scanner phát hiện **BLOCKED_AUTH** thế nào?
- Có cơ chế tránh **in token** vào scan logs, HTTP report hoặc code review không?
- Có kiểm tra request mang token của MEMBER_A không được xem dữ liệu của MEMBER_B nếu policy không cho phép?

**Không tạo token giả bằng cách sửa JWT payload/chữ ký, cũng không dùng refresh token của người thật** để giải quyết việc kiểm thử. Dùng test identity và cơ chế do ứng dụng/IdP cho phép.

### 5.5. Tại sao session fixation và logout cần test riêng?

Quét có xác thực chỉ cần chứng minh **duy trì một session hợp lệ** để đánh giá private routes; nhưng bảo mật session rộng hơn:

- Cookie có rotate sau login không?
- Logout có thu hồi session/refresh token theo chính sách không?
- Session hết hạn có bị server từ chối, hay chỉ UI nghĩ đã logout?
- Khi user đổi role hoặc tenant, quyền có được cập nhật đúng không?
- Concurrent sessions có cần ràng buộc theo device không?

Các câu hỏi này cần **ca integration/DAST được thiết kế riêng**, không thể kết luận chỉ từ ZAP đã duyệt các trang sau đăng nhập.

## 6. Nhận diện phiên hợp lệ: logged-in và logged-out indicators

### 6.1. Authentication verification là phép kiểm chứng độc lập

Một luồng đăng nhập có thể thành công về mặt HTTP nhưng **thất bại về xác thực**:

~~~text
POST /auth/login          -> HTTP 200
Response body             -> {"status":"invalid_credentials"}
Cookie                    -> chỉ có anti-CSRF cookie, chưa có session
GET /api/reports/my       -> HTTP 302 /login
~~~

Nếu ZAP chỉ nhìn **HTTP 200** của POST login, nó có thể tiếp tục gửi hàng trăm request không authenticated. **Verification** cần được áp dụng trên response có khả năng phân biệt **đã đăng nhập** với **chưa đăng nhập**, tốt nhất là một **trang hoặc API riêng ổn định**, và được kiểm chứng bằng test dương/âm.

### 6.2. Một cặp response mẫu

**Đã đăng nhập MEMBER_A, gọi route private được phép:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"principal":"MEMBER_A","tenant":"T1","authenticated":true}
~~~

**Chưa đăng nhập hoặc phiên hết hạn, cùng route:**

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"errorCode":"AUTH_REQUIRED","authenticated":false}
~~~

Đây là **test fixture API minh họa**, không phải một endpoint có sẵn của ZAP hay ứng dụng thật. **Không** thêm endpoint debug trả thông tin nhạy cảm vào production chỉ để quét. Khi cần route identity riêng cho staging, chỉ trả **principal giả/role minimal**, áp đúng quyền và dọn nó theo lifecycle lab.

### 6.3. Indicator tốt có các tính chất gì?

Một **logged-in indicator** phù hợp thường:

- Xuất hiện **ổn định** trong response của endpoint chỉ được gọi khi đã authenticated.
- Không có trong trang login, lỗi chung, anonymous response hoặc SPA shell.
- Nếu dùng role-specific marker, có thể xác định account đúng thay vì chỉ “ai đó đã login”.
- Không chứa literal secret, token, email thật hoặc giá trị thay đổi mỗi lần.
- Được so sánh cùng với response/endpoint và kiểm thử negative control.

Một **logged-out indicator** phù hợp thường:

- Xuất hiện khi app xác thực thiếu/hết hạn **trên endpoint private**.
- Không trùng với response **403 do thiếu quyền** ở một account vẫn authenticated.
- Không dựa vào chuỗi phổ biến trong header/footer mọi trang, như “Login” trong menu.
- Không nhầm với 200 của trang chủ công khai hoặc 302 redirect hợp lệ của workflow khác.

### 6.4. Ví dụ regex và giới hạn

Giả sử response fixture ở trên có field ổn định:

~~~text
Logged-in regex (minh họa):
  "authenticated"\s*:\s*true

Logged-out regex (minh họa):
  "errorCode"\s*:\s*"AUTH_REQUIRED"
~~~

**Chỉ là regex minh họa**. Nếu hai field nằm trong JSON nhưng API còn trả object lồng nhau hoặc message công khai nhắc tới chuỗi này, regex có thể khớp sai. Với các tính năng ZAP cho phép chọn phương pháp verification khác (đọc response, kiểm tra request auth, polling endpoint, scripts), ưu tiên cách được tool/phiên bản hỗ trợ và giảm false-match. Cần kiểm tra **đúng response nào** được ZAP dùng để áp indicators.

Một logged-in regex dùng chuỗi **Welcome** có thể match cả HTML trang chưa login; dùng mẫu **200 OK** cũng không có tính phân biệt. Hãy thử **cả ca đúng và ca sai** rồi mới tin.

### 6.5. Thử nghiệm bảng chân trị

| Request | Identity kỳ vọng | Response minh họa | Logged-in indicator | Logged-out indicator | Kết luận |
|---|---|---|---|---|---|
| GET /api/me với MEMBER_A hợp lệ | MEMBER_A | 200 + authenticated true | Match | Không match | Auth valid theo fixture |
| GET /api/me với cookie hết hạn | Anonymous | 401 + AUTH_REQUIRED | Không match | Match | Logged out |
| GET /api/me không cookie | Anonymous | 401 + AUTH_REQUIRED | Không match | Match | Logged out |
| GET /login không cookie | Anonymous | 200 + login form | Không match | Có thể không match | Không dùng route này làm positive control |
| GET /api/admin với MEMBER_A | MEMBER_A | 403 + ACCESS_DENIED | Có thể không match | **Không** match | Authenticated nhưng thiếu quyền |
| GET /api/me khi upstream 503 | Unknown | 503 + generic error | Không match | Không match | INCONCLUSIVE, không tự coi logged out |
| GET /api/me với token MEMBER_B nhưng đánh nhãn A | MEMBER_B | 200 + identity B | Match nếu regex generic | Không match | Identity mismatch, **FAIL** cho run A |

**Quan trọng:** Regex “authenticated true” chứng minh **có một principal**, chưa chứng minh **đúng principal được chọn**. Với test đa user, cần **identity assertion độc lập** dùng principal ID/tenant fixture (đã che giá trị nhạy cảm).

### 6.6. Nguyên tắc không nhầm 401 và 403

- **401 Unauthorized** thường gợi ý chưa xác thực hoặc credential không hợp lệ, nhưng ứng dụng/gateway có thể dùng semantics riêng; kiểm tra body và request context.
- **403 Forbidden** thường gợi ý đã nhận diện request nhưng không có quyền, tuy nhiên có thể do **CSRF, WAF, policy gateway, IP allowlist** chặn trước; không tự gọi đó là authorization business đúng.
- **302/303** có thể redirect tới login, SSO hay redirect nghiệp vụ hợp lệ; cần xem **Location, chain, cookie và route đầu cuối**.
- **200** có thể trả login HTML/SPA shell hoặc JSON lỗi; không tự gọi authentication success.
- **429/503** là tín hiệu rate-limit/service health; không được dùng làm logged-out indicator mặc định.

Với endpoint kiểm thử quyền object, phải xác nhận request thực sự đến **lớp kiểm tra cần đánh giá**; response bị WAF chặn trước khi tới service chỉ chứng minh WAF chặn trường hợp đó.

### 6.7. Chống “green report” khi phiên đã chết

~~~text
10:00 Scan bắt đầu, MEMBER_A hợp lệ
10:05 Token hết hạn
10:06 Spider thấy /login và vài trang public
10:20 ZAP report: 0 new alerts

Sai: tất cả private routes an toàn
Đúng: private coverage sau 10:05 là UNKNOWN/BLOCKED_AUTH
~~~

Giải pháp vận hành: kiểm tra verification **định kỳ và khi response đổi trạng thái**, dừng hoặc reauthenticate bằng flow hợp lệ; gắn lại đúng user; log coverage theo mốc **last-known-valid-auth** thay vì chỉ thời gian quét bắt đầu.

## 7. Cấu hình Users trong một Context và xác minh đúng danh tính

### 7.1. User là một thực thể cấu hình, không phải username trong URL

Một **User** được cấu hình trong Context của ZAP thường gắn với **credentials** và các thông tin để áp dụng authentication/session management theo workflow. Tên user ZAP là **nhãn thử nghiệm**; nó không tự cấp quyền trên server.

~~~text
Context: reports-staging
  User "member-a"
    Authentication credentials: từ secret store lab
    Expected principal: MEMBER_A
    Expected tenant: T1
    Positive fixture: RPT-A

  User "member-b"
    Authentication credentials: khác user A
    Expected principal: MEMBER_B
    Expected tenant: T1
    Positive fixture: RPT-B

  User "member-c"
    Authentication credentials: khác user A/B
    Expected principal: MEMBER_C
    Expected tenant: T2
    Positive fixture: RPT-C
~~~

**Không dùng cùng một phiên đăng nhập cho nhiều user** rồi đổi tên hiển thị trong ZAP. Nếu request user B vẫn mang cookie A, một bài kiểm tra BOLA có thể trả 200 do đang dùng quyền A và kết luận sai về lỗ hổng.

### 7.2. Các bước thêm user trong ZAP UI (phụ thuộc phiên bản)

1. Tạo/đã chọn **Context** đúng ứng dụng.
2. Cấu hình **authentication method** và **session management** của Context trước.
3. Tại phần **Users** của Context, tạo từng user test với nhãn rõ ràng.
4. Cấu hình credential fields tương ứng auth method; không copy secret vào tài liệu.
5. Bật **enabled** cho các user cần kiểm khi giao diện phiên bản cho phép.
6. Thử login từng user riêng; xác nhận token/cookie không lẫn.
7. Gửi request nhận diện principal đến route test đã được cấp phép.
8. Ghi identity và tenant trong báo cáo **dưới dạng mã test**, không lưu secrets.
9. Xác nhận positive route của chính user trả đúng object test.
10. Chỉ sau đó mới dùng tính năng **spider/scan as user** nếu phiên bản/add-on hỗ trợ và phạm vi cho phép.

Mỗi scan run nên lưu **user label, expected identity, actual identity, request sample, thời điểm xác minh, scan scope**. Nếu actual identity sai hoặc không quan sát được, gắn trạng thái **IDENTITY_MISMATCH/INCONCLUSIVE**.

### 7.3. Login thành công khác identity assertion

~~~text
ZAP user label: member-b
HTTP response to login: 200
GET /api/me body: {"principal":"MEMBER_A","tenant":"T1"}
Expected identity: MEMBER_B

Result: IDENTITY_MISMATCH
~~~

Đây là lỗi cấu hình hoặc cô lập phiên cần xử lý **trước** khi quét quyền. Không gọi 200 của login là thành công nếu request private sau đó đang mang danh tính khác.

### 7.4. Tổ chức phiên theo vòng đời test

Một cách thiết kế ổn định trong lab:

~~~text
Provision fixtures
  -> Reset cookies/storage theo user
  -> Login user A
  -> Verify A identity + A positive route
  -> Run safe A-scoped requests
  -> Verify A identity cuối lượt
  -> Clear/revoke A session theo phương thức được duyệt

  -> Login user B trong session riêng
  -> Verify B identity + B positive route
  -> Run safe B-scoped requests
  -> Verify B identity cuối lượt
  -> Cleanup và lưu evidence đã che secrets
~~~

Khi chạy song song nhiều user, phải biết tính năng ZAP/HTTP client có **cô lập cookie/token context** hay không. Với một test harness không đảm bảo cô lập, **chạy tuần tự hoặc tách môi trường session** để tránh kết quả sai.

### 7.5. Không dùng account quyền cao để thay thế user khác

Admin có thể đọc nhiều báo cáo theo policy lab; nếu mọi request quét bằng **ADMIN_TEST**, scanner có thể không nhận ra một endpoint vốn bị chặn cho member. Ngược lại, nếu chỉ quét bằng user member, các route admin hợp lệ vẫn chưa được kiểm tra.

Vì vậy cần **ma trận vai trò và test scope**: chạy đúng principal cho các tuyến được phép, xác minh cả hành vi cho phép và không cho phép, không kết luận từ một “superuser scan” rằng ứng dụng phân quyền đúng.

## 8. Đăng nhập phức tạp: CSRF, MFA, OIDC/SSO và SPA

### 8.1. Form login có CSRF token động

Một flow minh họa:

~~~text
GET /login
  -> Set-Cookie initial_session=<REDACTED>
  -> hidden field csrf=<ONE_TIME_TOKEN>

POST /auth/login
  -> username/password của account test
  -> csrf hợp lệ từ đúng initial session

GET /api/me
  -> principal test / session hợp lệ
~~~

Nếu ZAP tái sử dụng một CSRF token đã hết hạn, login có thể bị từ chối bằng **403** hoặc quay về login page. Không khắc phục bằng cách **vô hiệu hóa CSRF của ứng dụng thật**. Với tính năng có hỗ trợ anti-CSRF token handling, browser-based authentication hoặc script phù hợp, cấu hình lấy token mới theo đúng flow.

**Mục tiêu:** tái hiện hành vi client hợp lệ, không tự tìm cách vượt qua biện pháp bảo mật.

### 8.2. API trả access token qua JSON

Một API có thể:

~~~http
POST /auth/session HTTP/1.1
Host: reports.staging.example.test
Content-Type: application/json

{"username":"<LAB_USER>","password":"<REDACTED>"}
~~~

Response minh họa:

~~~json
{
  "access_token": "<REDACTED>",
  "refresh_token": "<REDACTED>",
  "expires_in": 600
}
~~~

Cần biết cách trích **access_token**, đưa vào header cho request tiếp, refresh đúng user khi token hết hạn, và xác minh response identity. Một phương thức auth hỗ trợ JSON sẵn có (nếu bản ZAP có) có thể phù hợp; với flow không được hỗ trợ, dùng script/harness đã review thay vì copy token tĩnh và gọi đó là scan có xác thực.

### 8.3. SPA và browser storage

Các SPA có thể nhận token trong browser memory/session storage, cookie HttpOnly hoặc qua OIDC SDK. Một HTTP-only spider có thể **không thực thi JavaScript** để thực hiện những bước cần thiết.

Lựa chọn theo phiên bản/add-on:

- Dùng **browser-based authentication** khi cần JS/redirect và ZAP hỗ trợ.
- Khai báo đúng **login URL** và cách nhận diện khi login hoàn thành.
- Xác minh sau login bằng request private **do chính browser/session** gửi.
- Giám sát nếu browser context bị reset, cookie mất hoặc navigation chuyển sang domain khác.
- Phân biệt route frontend **/app** luôn trả HTML 200 với API private thực.
- Khi cần route động, dùng loại spider/browser phù hợp và giới hạn quyền/scope.

Không mặc định AJAX Spider/Client Spider có thể thực hiện mọi luồng OAuth/OIDC và xử lý cookie giống browser người thật; hãy đo coverage thực tế.

### 8.4. OIDC/OAuth với redirect và PKCE

Một ví dụ:

~~~text
App -> IdP authorization endpoint (test tenant)
    -> login/consent của test account
    -> redirect callback với authorization code
    -> app/backend hoàn thành đổi code và tạo session hợp lệ
    -> /api/me trả principal được chọn
~~~

Những vấn đề cần xem:

- IdP **test tenant** và redirect URI có được phép không?
- Có giới hạn request tới IdP, tránh spider/active-scan nó?
- State/nonce/PKCE được client flow quản lý đúng không?
- Có redirect vòng lặp vì cookie SameSite/third-party restriction không?
- Có cần cấp consent test? Quy trình cấp quyền đã được chủ hệ thống duyệt chưa?
- Sau khi callback hoàn tất, request private có dùng đúng session của account được chọn không?

**Không** đề xuất bỏ state/PKCE hoặc vô hiệu hóa bảo vệ IdP để scan. Nếu test tenant không có cơ chế login tự động phù hợp, có thể **manual authenticated session** trong lab với thời gian hiệu lực rõ hoặc xây **test harness được phê duyệt**, nhưng không coi đó là cơ chế bền vững cho CI nếu token tự hết hạn.

### 8.5. MFA, passkeys, CAPTCHA

Những bước này cố ý bảo vệ tài khoản khỏi đăng nhập tự động trái phép. Với DAST:

- Dùng **account và environment được cấp phép**, không tái sử dụng factor của người thật.
- Xem tổ chức có cung cấp **test identity/IdP sandbox** hoặc cơ chế automation được thiết kế có kiểm soát hay không.
- Có thể cần login thủ công bằng người được ủy quyền trước **một phiên ngắn**, và ghi rõ khi nào session sẽ hết hạn.
- Nếu không thể duy trì session hợp lệ, đánh dấu **BLOCKED_AUTH**, không bypass MFA bằng cách sửa cấu hình production.
- Không chạy brute-force, password spraying hoặc gửi hàng loạt OTP chỉ để vượt login flow.

**Khả năng tự động hóa phải phù hợp yêu cầu an toàn của hệ thống**; việc không có một nút ZAP nào giải quyết hoàn toàn MFA là điều phải tính trong kế hoạch kiểm thử.

### 8.6. Thời gian của token, cookie và hệ thống

Một token có thể bị từ chối dù client logic đúng do:

- Clock skew giữa runner và server/IdP.
- Token audience/scope sai.
- Cookie domain/path không tương thích host hoặc reverse proxy.
- Refresh token rotation khiến token trước bị revoke.
- Session timeout ngắn hơn thời gian scan.
- SameSite hoặc cross-site login flow.
- Tài khoản test bị lock do quá nhiều lần login thất bại.

Chẩn đoán bằng **metadata và log đã che secrets**, không dump raw bearer/JWT vào ticket. Nếu xảy ra lockout hay rate limiting, dừng/giảm tốc, phối hợp owner, không tăng tốc gửi request.

## 9. Quy trình kiểm chứng trước khi quét có xác thực

### 9.1. Một lần login đúng phải được chứng minh

Trước khi chạy Spider as User hoặc Active Scan as User (khi sản phẩm/add-on hỗ trợ), sử dụng một số request **read-only được phê duyệt** theo chuỗi:

~~~text
Step 1: GET /api/me không credentials
  -> response xác thực thiếu, đúng policy lab

Step 2: Login MEMBER_A bằng test credential
  -> auth flow hoàn tất, cookie/token được ghi nhận

Step 3: GET /api/me bằng session A
  -> identity MEMBER_A / tenant T1, không phải HTML login

Step 4: GET /api/reports/RPT-A bằng session A
  -> RPT-A hợp lệ và nội dung fixture A

Step 5: GET /api/me lần nữa bằng session A
  -> identity vẫn là A; session chưa hết hạn

Step 6: Lưu trạng thái, thời điểm, fingerprint request,
  nhưng không lưu nguyên secret vào báo cáo chia sẻ
~~~

Nếu bước 3 hoặc 4 không đúng, **không chạy** authenticated scan tiếp rồi xem findings như hợp lệ. Lỗi có thể ở cookie, redirect, quyền của account, fixture hoặc cấu hình context.

### 9.2. Positive control và negative control khác nhau

**Positive control** chứng minh scanner/test harness thật sự vào được dữ liệu **được phép**. **Negative control** chứng minh nó không truy cập được dữ liệu **không được phép** trong cùng điều kiện phiên hợp lệ.

| Control | Actor | Action | Object | Kết quả mong đợi |
|---|---|---|---|---|
| Positive | MEMBER_A | GET | RPT-A thuộc A | Trả đúng dữ liệu fixture A |
| Positive | MEMBER_B | GET | RPT-B thuộc B | Trả đúng dữ liệu fixture B |
| Negative auth | ANONYMOUS | GET | RPT-A private | Không lộ dữ liệu |
| Negative owner | MEMBER_B | GET | RPT-A | Không lộ dữ liệu A |
| Negative tenant | MEMBER_C tenant T2 | GET | RPT-A tenant T1 | Không lộ dữ liệu T1 |
| Negative role | MEMBER_A | GET | Admin-only resource | Không trả tài nguyên admin |

Với **negative owner**, trước khi thử RPT-A bằng user B, phải xác minh **B đang authenticated** bằng ca positive riêng. Nếu user B đã logout, response 401 có thể chỉ chứng minh login thất bại, không chứng minh object-level guard.

### 9.3. DAST passive và active cần phân biệt

| Loại hoạt động ZAP | Tác động điển hình | Điều kiện vận hành |
|---|---|---|
| Manual proxy/browse | Chuyển tiếp request do browser/client phát | Chỉ truy cập route được phép, bảo vệ credentials |
| Passive scan | Phân tích response đi qua ZAP, không chủ động phát thêm payload của rule passive | Request nguồn vẫn có thể gây side effect, nên client test cần an toàn |
| Spider/crawler | Phát request để khám phá đường dẫn, có thể theo link/action | Phải giới hạn scope, tốc độ và route |
| AJAX/Client Spider | Dùng cơ chế browser để khám phá dynamic content tùy add-on | JS/action có thể tạo side effect; cần kiểm soát |
| Active scan | Chủ động gửi request thử nghiệm, có thể thay tham số/payload | Chỉ khi có phê duyệt, test ring cô lập, rate limit, rollback |
| Scripted API/integration test | Gửi những request và assertions được lập trình | Kiểm soát method/actor/object và expected results rõ |

**Không đồng nhất “passive scan” với “không có network effects”**: passive rules không phát thêm probes, nhưng chính browser/crawler tạo traffic và ứng dụng có thể có GET có side effect không đúng chuẩn. Phải xác nhận các tuyến được phép trước.

### 9.4. Tính năng Spider as User / Scan as User

Với các phiên bản ZAP cung cấp menu/tác vụ **Spider as User**, **AJAX Spider as User** hoặc **Active Scan as User**, quy trình khái niệm:

1. Chọn **đúng Context** và user test đã cấu hình.
2. Xác nhận logged-in/out indicators và identity assertion trước.
3. Chọn **điểm bắt đầu** thuộc private API hoặc trang được phép, không tự mở rộng ra IdP.
4. Giới hạn context/host, tốc độ, số node/độ sâu/thời gian và loại method theo policy.
5. Chạy công cụ ít tác động trước, giám sát **History, authentication status và response**.
6. Dừng nếu request chuyển login page, thay principal, gặp lockout/429, hoặc chạm route bị cấm.
7. Sau scan, thực hiện lại identity/positive control để biết phiên có còn hợp lệ.
8. Chỉ tính coverage của những request thực sự mang danh tính đã xác minh.

Nếu tính năng **Force User Mode** có trong phiên bản đang dùng, nó có thể hữu ích để cưỡng chế một user cho các request trong phạm vi hỗ trợ. Tuy nhiên đây **không phải bằng chứng** rằng ZAP thật sự login và đang dùng đúng principal; vẫn phải có verification. Tránh bật Force User Mode bừa bãi khi muốn so phản hồi anonymous và nhiều user.

### 9.5. Chia scan dài thành những đợt có kiểm tra phiên

~~~text
T0: Login A + verify identity=A
T1: Scan nhóm /api/reports/my, /api/reports/{id} read-only
T2: Verify identity=A, check session expiry
T3: Scan nhóm /api/preferences read-only (nếu được phép)
T4: Verify identity=A, collect coverage
T5: Logout/cleanup test account
~~~

Nếu verification ở T2 thất bại:

- Phần trước **T2** cần được đánh giá theo **last-known-valid-session** và mức độ tin cậy.
- Các request sau đó **không được mặc định tính** là authenticated.
- Có thể reauthenticate đúng flow rồi chạy lại **những ca chưa kiểm được**, tránh gửi trùng thao tác có side effect.
- Báo cáo phải ghi **auth gap**, không chỉ số request đã gửi.

### 9.6. Khi session hỏng, kết quả DAST thay đổi thế nào?

| Triệu chứng | Khả năng | Hành động |
|---|---|---|
| Private API trả 302 tới /login | Session hết hạn hoặc cookies thiếu | Kiểm tra redirect chain và login verification |
| Tất cả API trả 401 | Token thiếu/sai audience/hết hạn | Reauth trong sandbox, kiểm tra header và clock |
| Private API trả 200 HTML giống SPA shell | Đường route vào frontend fallback, không phải API | Kiểm tra Content-Type/schema và endpoint |
| User A request trả identity B | Lẫn cookie/browser storage/runner | Dừng, cách ly state, không dùng coverage |
| Có 403 với user hợp lệ tại /api/admin | Có thể thiếu quyền hợp lệ | Không tự gọi logged out |
| Nhiều 429 sau vài phút | Rate limit/bảo vệ ứng dụng | Dừng hoặc backoff theo owner, không cố vượt |
| Gateway trả 503 | Hạ tầng lỗi/tải quá | INCONCLUSIVE, không gán BOLA/false positive |

Đánh giá **cả response status, body content type/schema, identity và expected policy**. Không dùng một biểu thức tìm chữ “Logout” trên mọi HTML response để quyết định scan thành công.

## 10. Từ xác thực đúng đến kiểm thử quyền (BOLA/BFLA) có căn cứ

### 10.1. BOLA là câu hỏi actor–action–object

Với một ứng dụng đa tenant, kiểm thử có xác thực chỉ có giá trị bảo mật nếu biết **ai** đang gọi, **gọi thao tác gì**, lên **đối tượng nào** và policy **cho phép hay từ chối**.

~~~text
Actor: MEMBER_B (T1, session đã verify)
Action: GET
Object: RPT-A (owner MEMBER_A)
Policy: B không được đọc RPT-A
Expected: Không lộ dữ liệu RPT-A
~~~

Điều này khác với quét tự động “login được và spider được 100 URLs”. Một crawler không nhất thiết biết **RPT-A thuộc user A** hoặc policy chia sẻ phức tạp.

### 10.2. BFLA liên quan chức năng và role

Một ứng viên BFLA là user member gọi được chức năng chỉ dành cho admin. Test đúng cần:

- Account member vẫn **authenticated**.
- Route/method/admin function là **được phép kiểm trong lab**, không gây thay đổi dữ liệu thật.
- Expected policy được owner xác nhận.
- Response cho thấy hành động thực sự được thực thi hoặc bị ngăn đúng lớp.
- Có positive control bằng **ADMIN_TEST** nếu cần để chứng minh route hoạt động, nhưng không trao admin token sang test member.

Không dùng thử một endpoint **DELETE all users** hay reset production làm negative control. Có thể dùng test-only route đọc trạng thái hoặc service integration test với fixture.

### 10.3. Negative response không phải luôn là thành công

| Response quan sát | Có thể kết luận | Cần xác minh thêm |
|---|---|---|
| 403 từ authorization service với user B authenticated | Có bằng chứng policy từ chối trong trường hợp này | Có đúng object/tenant và request đã tới guard không? |
| 401 do token hết hạn | Không có phiên hợp lệ | Chưa kiểm được BOLA |
| 403 do CSRF check fail | CSRF bị ngăn | Chưa xác minh business action/owner guard |
| 404 theo thiết kế chống enumeration | Có thể là cách từ chối an toàn | Đúng route, fixture, identity và absence of data? |
| 200 với body chứa dữ liệu A cho B | Ứng viên hoặc bằng chứng mạnh về lộ dữ liệu | Kiểm tra fixture/response cache, sharing policy, user identity |
| 200 HTML login thay vì JSON | Login redirect/fallback | Không coi là API data access |
| 503/429 | Hạ tầng/rate limit | Chưa xác định policy |

Để khẳng định BOLA, không chỉ xem **status 200**; cần thấy dữ liệu/tác dụng vi phạm policy được gắn với object và session test. Nếu chưa chắc, giữ **NEEDS_REVIEW** thay vì “đã khai thác” hoặc “an toàn”.

### 10.4. Vòng kiểm chứng cho một ca âm

~~~mermaid
flowchart TD
    A[Chuẩn bị RPT-A owner A] --> B[Verify B identity + B positive route]
    B --> C{B đã authenticated đúng?}
    C -->|Không| D[BLOCKED_AUTH, không kiểm BOLA]
    C -->|Có| E[GET RPT-A bằng B trong scope]
    E --> F[Quan sát status, body, schema, redirects, cache]
    F --> G{Có lộ dữ liệu A trái policy?}
    G -->|Có| H[Suspected/confirmed BOLA theo bằng chứng]
    G -->|Không| I[Kiểm tra guard/fixture/route, ghi phạm vi test]
    H --> J[Triaging với code SAST và owner]
    I --> J
~~~

**Không gửi thử những request ghi/xóa hoặc payload phá hoại** nếu không có fixture/test ring và phép thử được phê duyệt. Với các thao tác có side effect, dùng integration test trong transaction cô lập và khả năng dọn dữ liệu đã được kiểm chứng.

### 10.5. SAST hỗ trợ giải thích kết quả DAST

Giả sử Semgrep hoặc CodeQL báo controller dùng ID request và lời gọi repository có thể thiếu owner condition. DAST bằng **MEMBER_B** sau khi verify session quan sát **trả về báo cáo A**. Khi correlation:

~~~text
SAST:
  Source = ID từ request path
  Potential sink = repository load by ID
  Suspected missing owner/tenant guard

DAST / test:
  Actor = MEMBER_B verified
  Object = RPT-A owner MEMBER_A
  Expected = deny
  Observed = content of RPT-A

Triage:
  xem filter/service, cache, sharing policy, deployment SHA
  nếu khớp -> confirmed issue + regression test
~~~

Giữ **hai nguồn evidence riêng**, không biến output SAST thành “đã có payload runtime” hoặc ngược lại. Một kết quả ZAP từ build **c120** không tự xác nhận lỗ hổng trong source PR **c125** nếu deployment khác revision.

## 11. Tự động hóa có xác thực trong CI/CD

### 11.1. Từ thao tác thủ công tới test có khả năng lặp lại

Trong môi trường CI, mục tiêu không phải chỉ “khởi động ZAP và chạy đến khi có report”. Một pipeline đáng tin cậy cần tái tạo:

~~~text
1. Deploy đúng application artifact vào staging/test ring
2. Provision users/fixtures do test harness sở hữu
3. Load ZAP Context và phạm vi kiểm thử được phê duyệt
4. Thiết lập auth/session với secrets test lấy từ nguồn an toàn
5. Verify login, identity và positive control
6. Thực hiện passive/crawl hoặc các API tests được phép
7. Verify identity trong quá trình quét và sau khi quét
8. Chạy negative controls cho owner/tenant/role nếu phù hợp
9. Xuất report + coverage + auth-health + evidence refs đã che secrets
10. Đánh giá gate theo policy, cleanup/revoke fixtures
~~~

Không để một stage chỉ có **ZAP process exited zero** tự chấp thuận phát hành. Có thể có trường hợp process thành công nhưng toàn bộ authenticated route trả login page.

### 11.2. Automation Framework: nguyên lý hơn là một YAML chung

ZAP cung cấp **Automation Framework** cho việc mô tả môi trường, context và các jobs tùy phiên bản/add-on. Cấu hình thật có schema, tên field và loại authentication method cụ thể; không nên lấy một manifest khái niệm rồi chạy trực tiếp.

~~~yaml
# MÔ HÌNH YÊU CẦU BÀI LAB, KHÔNG PHẢI YAML THỰC THI CỦA ZAP.
plan: authenticated-reports-staging
target:
  base_url: "https://reports.staging.example.test"
  context_name: "reports-staging"
  allowed_methods: [GET]
  approved_paths:
    - "/api/me"
    - "/api/reports/my"
    - "/api/reports/RPT-A"
  excluded_actions: [logout, delete, payment, admin_mutation]
identity:
  users: [MEMBER_A, MEMBER_B, MEMBER_C]
  credential_source: "approved CI secret store"
authentication:
  method: "<CHOOSE_SUPPORTED_ZAP_METHOD>"
  login_flow: "<APPROVED_TEST_LOGIN>"
  logged_in_indicator: "authenticated true on verified identity response"
  logged_out_indicator: "AUTH_REQUIRED on identity response"
session:
  mode: "<COOKIE_OR_TOKEN_AS_SUPPORTED>"
  reauth_on_expiry: true
verification:
  positive_controls_required: true
  identity_must_match_selected_user: true
  negative_owner_tenant_tests_required: true
  verify_after_each_scan_phase: true
scan_policy:
  passive_first: true
  active_scan_enabled: false
  rate_limit: "as approved by environment owner"
results:
  redact_headers: [Cookie, Authorization, Set-Cookie]
  report_auth_health: true
  report_coverage_by_user: true
~~~

**Các key như plan, target, identity, verification và scan_policy ở trên là mô hình nghiệp vụ nội bộ, không phải schema của ZAP.** Muốn chạy Automation Framework thật phải dùng **mẫu plan tạo bởi ZAP phiên bản đang cài**, cấu hình tên job/context/users/indicators đúng khả năng hỗ trợ, validate trước khi chạy và chỉ chọn các loại job được duyệt.

### 11.3. Điều kiện cần xác minh ở plan thật

| Nhóm | Câu hỏi kỹ thuật |
|---|---|
| Context | URL include/exclude có match chính xác target/redirect được phép không? |
| Authentication | Method/credentials/verifier được schema phiên bản hỗ trợ không? |
| Session | Cookie/bearer được ZAP xử lý và cập nhật đúng mỗi user không? |
| Users | Có user nào bị disabled, sai tên hoặc trùng credential không? |
| Jobs | Spider/activeScan/script jobs có tự chạy ngoài scope không? |
| Timing | Test window, timeout, retry, tốc độ và quy tắc dừng có rõ không? |
| Output | Có report JSON/HTML nhưng thiếu scan-health/coverage không? |
| Secrets | Token có lộ trong YAML, logs, session file hay CI artifacts không? |
| Release gate | Kết quả auth failure có khiến required check **HOLD** không? |

Không đoán rằng tính năng **Authentication Helper** tự bảo đảm đúng session cho mọi flow. Việc định cấu hình indicator và test lại trên route private vẫn là bước bắt buộc.

### 11.4. Cách gọi CLI Automation Framework ở mức minh họa

Khi đã có **plan thật đúng schema** được kiểm thử, một cách khởi chạy thường gặp ở bản ZAP hỗ trợ Automation Framework là:

~~~bash
# Ví dụ về cách gọi, KHÔNG chạy khi chưa có plan đã duyệt.
# zap.sh hoặc zap.bat tùy môi trường; path plan là placeholder.
zap.sh -cmd -autorun ./approved-zap-plan.yaml
~~~

**Lưu ý:** Tên binary, flags, exit code và cách xử lý automation jobs phụ thuộc phiên bản ZAP/add-on, runner và file plan. Lệnh không tự bảo đảm **plan chỉ chạy passive checks**, không tự cung cấp credentials và không thay thế quy tắc scope. Không dùng lệnh mẫu này làm một job production trực tiếp khi chưa xác minh.

### 11.5. Mẫu pipeline trung lập nền tảng

~~~mermaid
flowchart TD
    A[Build + SAST Semgrep/CodeQL] --> B[Deploy commit SHA tới staging cô lập]
    B --> C[Provision principals/objects test]
    C --> D[Start ZAP with approved context]
    D --> E[Authenticate each user + identity assertion]
    E --> F{Positive controls all pass?}
    F -->|Không| G[BLOCKED_AUTH; required gate HOLD]
    F -->|Có| H[Approved passive/crawl/API authz tests]
    H --> I[Monitor session validity and route coverage]
    I --> J{Required coverage achieved?}
    J -->|Không| K[PARTIAL/INCONCLUSIVE; gate policy]
    J -->|Có| L[Triage vulnerabilities and evidence]
    L --> M[CI decision on correct artifact]
    G --> N[Fix configuration or test identity]
    K --> N
~~~

Quy trình gồm **test environment, trust boundary và quyết định theo artifact**, không chỉ scanner. Khi production đang dùng một build cũ khác staging, kết quả ZAP trên staging **không được mô tả là bằng chứng cho production build khác**.

### 11.6. Phân biệt scan health với security finding

| Loại kết quả | Ý nghĩa | Gate nếu là required control |
|---|---|---|
| **SCAN_COMPLETE_AUTH_VALID** | Có coverage đã đo và session đúng | Tiếp tục đánh giá findings |
| **FAIL_SCAN** | Tool crash, plan parse lỗi, report không hợp lệ | HOLD, sửa scanner/retry |
| **BLOCKED_AUTH** | Login/identity verification sai | HOLD, không coi private coverage đạt |
| **PARTIAL_AUTH_COVERAGE** | Hết phiên giữa quét hoặc thiếu route | HOLD hoặc approved exception theo policy |
| **BLOCKED_SCOPE** | Route/method chưa được phép kiểm | Không tự test; xác định alternative evidence/approval |
| **NEEDS_REVIEW** | Alert/response chưa chứng minh lỗ hổng | Triage, không tự gọi confirmed |
| **CONFIRMED_POLICY_VIOLATION** | Test hợp lệ chứng minh lộ dữ liệu trái quyền | Áp gate rủi ro và yêu cầu fix/regression |
| **PASS_IN_SCOPE** | Required assertions và coverage đạt | Chỉ pass trong phạm vi đã xác minh |

Một **0 alert** trong báo cáo ZAP nhưng auth status = BLOCKED_AUTH vẫn **không đủ để pass**. Ngược lại, một alert severity HIGH từ scanner không tự xác minh exploitability; cần triage với bằng chứng và policy.

### 11.7. Cách giữ credentials an toàn trong CI

- Chỉ dùng **test accounts** có quyền hạn nhỏ và secrets ngắn hạn.
- Secret được cấp từ CI secret manager; không commit vào repo hoặc message PR.
- Với PR từ fork, không chạy script/build chưa tin cậy trong job chứa ZAP credentials có quyền rộng.
- Không echo biến môi trường hoặc raw HTTP headers để debug.
- Che **Authorization, Cookie, Set-Cookie**, request/response bodies có token và session IDs.
- Nếu cần job publisher đặc quyền, nó chỉ nhận kết quả đã validate/provenance, không chạy mã tùy ý trong artifact.
- Tách môi trường scan/IdP khỏi hạ tầng production; restrict network egress nếu có thể.
- Rotate/revoke credential sau test và khi nghi có lộ.

Một ZAP session file được lưu để người khác mở lại **có thể mang session state**; không coi nó như tài liệu vô hại. Áp quyền lưu trữ và retention tương ứng.

### 11.8. Cấm “retry bằng mọi giá” khi auth bị chặn

Nếu hệ thống đang gửi **429**, MFA challenge hoặc lockout, **dừng/giảm tốc và phối hợp owner**. Không tăng số lần login, không thử password khác và không chuyển qua một endpoint khác để vượt rate limit. Retry chỉ nên áp dụng **có giới hạn** cho lỗi tạm thời được xác định, trên cùng môi trường và scope được phép.

## 12. Troubleshooting: lỗi thường gặp khi ZAP quét có xác thực

### 12.1. Bảng chẩn đoán từ triệu chứng đến nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần xem | Cách xử lý an toàn |
|---|---|---|---|
| Login trả 200 nhưng API private trả 401 | JSON login báo lỗi, cookie/token chưa lưu, auth method sai | Body đã che secret, /api/me, cookie/header metadata | Sửa flow; không tính authenticated coverage |
| Sau một lúc chỉ thấy /login trong History | Session expiry, redirect hoặc verifier không phát hiện | Thời điểm expiry, 302 chain, identity checks | Dừng, reauth hợp lệ, chạy lại phần thiếu |
| User B được nhận diện thành A | Dùng chung cookie jar, browser state, token | Identity fixture và session mapping | Cách ly phiên, invalidate run hiện tại |
| Cùng route trả 200 nhưng HTML | SPA fallback hoặc trang login, không phải JSON API | Content-Type, schema, redirect history | Không tính positive control pass |
| Không quét được private endpoints | Context include thiếu route, crawler không thấy link, không login | URL index, /api/me, site tree, scan config | Sửa scope, import API spec hợp lệ nếu được phép |
| 403 ở mọi request POST | CSRF token thiếu/hết hạn, không nhất thiết thiếu role | CSRF sequence, cookie, origin, response code | Dùng flow hợp lệ, không tắt CSRF |
| 403 trên admin endpoint | Role member không được phép hoặc WAF | User identity và lớp trả response | Không dùng làm logged-out indicator chung |
| 429, account bị lock | Quá nhiều request/login hoặc IdP throttle | Rate/timing, error response, owner logs | Dừng/backoff và xin owner điều chỉnh kế hoạch |
| 503 sau khi spider bắt đầu | Hạ tầng quá tải, dependency failure | Target health, request rate | Dừng và báo owner, không tiếp tục active scan |
| Không có alert dù issue đã biết | Auth sai, scope thiếu, rule/scan type không phù hợp | Positive controls, code/route inventory, rule coverage | Không kết luận đã sửa; thiết kế test phù hợp |
| Report gồm request chứa token | ZAP session/HTTP History lưu raw headers | Artifact permission, content inspection | Che/redact, giới hạn chia sẻ, rotate nếu cần |
| OAuth redirect ngoài scope | IdP khác hostname, callback sai | Location chain, approved scope | Dừng trước domain chưa được phép, xin cấp quyền/test IdP |
| MFA challenge chặn bot | Flow yêu cầu user factor | Auth logs đã che, account/test tenant policy | Dùng harness test approved hoặc BLOCKED_AUTH |

Một lỗi “ZAP không login được” có thể do **cấu hình**, **credential**, **quyền tài khoản**, **TLS/network**, **IdP/SSO** hoặc **ứng dụng thực bị lỗi**. Không mặc định đổ cho công cụ hoặc cho ứng dụng trước khi có evidence.

### 12.2. Lỗi phổ biến: logged-in regex khớp cả trang đăng nhập

Giả sử ứng dụng luôn render thanh menu chứa chữ:

~~~html
<nav>Home | Login | Logout help</nav>
~~~

Nếu logged-in indicator chỉ tìm **Logout**, cả HTML lúc anonymous cũng có thể match. ZAP tưởng user vẫn logged in và tiếp tục scan, nhưng private endpoints không truy cập được.

Cách khắc phục:

1. Chọn một **response auth-only thực sự khác biệt**.
2. Dùng indicator dựa trên **identity/authenticated field** ổn định và kiểm tra endpoint phù hợp.
3. Chạy negative control với no-cookie/expired session.
4. Chạy positive control với tài khoản test đã login.
5. Kiểm tra user A/B có ra identity khác nhau.
6. Ghi ví dụ response đã che secret làm bằng chứng.

### 12.3. Lỗi ngược lại: logged-out regex nhận nhầm thiếu quyền

~~~json
{"errorCode":"ACCESS_DENIED","message":"Not allowed for this role"}
~~~

Một user MEMBER_A có session hợp lệ nhưng gọi route admin trả response này. Nếu indicator tìm chữ **denied** để xác định logout, nó có thể reauthenticate lặp lại không cần thiết, làm lock account hoặc tạo noise.

Giải pháp: phân biệt **AUTH_REQUIRED / SESSION_EXPIRED** với **ACCESS_DENIED / INSUFFICIENT_SCOPE** theo contract ứng dụng; kiểm chứng trên endpoint identity riêng. Một lỗi 403 không đủ để kết luận trạng thái authentication.

### 12.4. Token được refresh nhưng user bị đổi

Tình huống:

~~~text
Run under MEMBER_B:
  access token của B hết hạn
  refresh script vô tình dùng credential của A
  /api/me sau refresh: MEMBER_A
  scanner vẫn gắn label "member-b"
~~~

Từ thời điểm refresh sai, dữ liệu không còn phù hợp cho phép thử BOLA bằng B. Cần:

- Dừng run, không dùng phần evidence sau identity mismatch.
- Sửa mapping user credential/token trong test harness.
- Cách ly storage, tránh global variable/token cache dùng chung.
- Kiểm tra đúng identity trước/sau refresh với endpoint read-only.
- Rerun những ca cần xác minh, ghi rõ phiên bản deployment và gap.

Không dùng “đã có bearer token hợp lệ” làm bằng chứng đó là token của **đúng principal**.

### 12.5. API không có endpoint identity riêng

Không phải ứng dụng nào cũng có /api/me. Có thể dùng một private route **đã biết chỉ trả đúng dữ liệu fixture của mỗi user**, ví dụ GET /api/reports/my, làm positive identity proxy. Tuy nhiên:

- Một response 200 rỗng không định danh được user.
- Cache hoặc data sharing có thể khiến response giống nhau.
- Route có thể phụ thuộc feature flag, tenant config hoặc dữ liệu chưa được provision.
- Nếu không có identity assertion đủ chắc chắn, phải ghi **IDENTITY_UNVERIFIED**, tránh khẳng định scan quyền đã đầy đủ.

Nếu được owner cho phép, một **test-only identity endpoint** với giá trị không nhạy cảm giúp giảm ambiguity. Không thêm endpoint production mở rộng dữ liệu danh tính chỉ để phục vụ scanner.

### 12.6. Cấu hình auth chính xác nhưng route không được spider

Một số API không xuất hiện trong HTML navigation; crawler có thể thiếu đường tới chúng. Hãy đánh giá:

1. Có **OpenAPI/API specification** đúng revision và được phép import không?
2. Các route động và parameter mẫu có trong test plan không?
3. Endpoint có phụ thuộc body JSON, headers, tenant hoặc feature flags không?
4. Có bị include/exclude regex loại nhầm không?
5. Có route bị trả 401/404 do role sai, chứ không phải không tồn tại không?
6. Có method nhạy cảm không được phép spider/scan tự động không?

Khi cần, dùng **API-driven integration assertions** với fixture thay vì cố ép crawler khám phá mọi route bằng active request. Đừng thêm endpoint nguy hiểm vào scope chỉ để đạt 100% endpoint count.

### 12.7. Phân tích redirect chain, không chỉ status cuối

~~~text
GET /api/reports/my
  -> 302 Location: /login
GET /login
  -> 200 text/html
~~~

Nếu công cụ chỉ báo status cuối 200 mà không nhìn redirect, một tester có thể tưởng private API trả thành công. Cần xem **URL cuối cùng, Content-Type, body schema, cookies và principal**. ZAP History/HTTP messages (nếu quyền cho phép) hỗ trợ phân tích chain, nhưng phải che session IDs khi chia sẻ.

### 12.8. Lỗi do scan quá nặng

Một số triệu chứng:

- Runner/ZAP quá tải, browser session crash.
- API staging tăng latency, 5xx.
- IdP rate limiting, account lockout.
- Fixture bị thay đổi do request không read-only.
- Session expiry thường xuyên khi batch quá dài.

Hành động ưu tiên:

1. **Dừng** khi vượt ngưỡng owner đã duyệt.
2. Kiểm tra target và runner health, không chỉ retry.
3. Giảm concurrency/rate/depth, chia thành batch nhỏ và test verify giữa batches.
4. Chuyển các ca action có side effect sang test cô lập với rollback.
5. Kiểm tra session lifecycle có đủ dài cho batch mới không.
6. Ghi kết quả chưa kiểm là **PARTIAL_COVERAGE**, không làm tròn thành PASS.

## 13. Đo authenticated coverage và độ tin cậy của kết quả

### 13.1. Chỉ số đúng phải có mẫu số rõ

Một run có **1.200 requests** không hẳn tốt hơn một run có 120 requests đúng role/route. Nhiều request có thể chỉ là login retry, redirection, static assets và 401.

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| Login success rate | Số lần auth flow đạt điều kiện / số lần thử hợp lệ | Login success không tự chứng minh role đúng |
| Identity verification rate | Lần kiểm tra principal khớp / lần kiểm tra identity hợp lệ | Nếu thiếu negative controls, vẫn có blind spot |
| Authenticated route coverage | Route private được test khi user đúng / route private dự kiến | Mẫu số phải theo phiên bản API và scope đã duyệt |
| Actor–route coverage | Cặp user/role–route đã test / các cặp dự kiến | Phù hợp hơn khi có nhiều roles |
| Authorization matrix coverage | Bộ actor–action–object–tenant có assertions / bộ dự kiến | Phải có test dương/âm, không chỉ request counts |
| Session-gap duration | Khoảng thời gian auth không được xác minh hoặc thất bại | Không tự gán request trong gap là authenticated |
| Blocked auth cases | Số ca không thực thi được do login/expiry/IdP | Không tính như PASS |
| Scanner health completion | Run đủ config/report/coverage theo policy / run dự kiến | Không phải tỷ lệ ứng dụng an toàn |
| Confirmed findings | Những vấn đề đã triage đủ bằng chứng | Không đồng nhất alerts thô với confirmed issues |

### 13.2. Ví dụ tính coverage theo vai trò

Giả sử staging có **20 route private read-only**, được phép kiểm với mỗi user A và B:

~~~text
Expected actor-route pairs:
  20 routes × 2 users = 40

Verified while correctly authenticated:
  MEMBER_A: 17 pairs
  MEMBER_B: 11 pairs
  Total:    28 pairs

Missing or invalid:
  40 - 28 = 12 pairs
~~~

**Authenticated actor–route coverage = 28/40 = 70%.** Không phải 100% chỉ vì cùng 20 route có request phát ra dưới một user nào đó. Nếu B bị logout từ giữa scan, những request không xác minh danh tính phải bị loại khỏi numerator hoặc gắn trạng thái không chắc chắn theo phương pháp đo đã công bố.

### 13.3. Ví dụ tính coverage có positive và negative controls

Một bài test BOLA có:

~~~text
Positive controls dự kiến: 3
Positive controls đạt và identity valid: 3

Negative owner/tenant controls dự kiến: 6
Negative controls chạy với identity valid: 4
Negative controls bị BLOCKED_AUTH: 2
~~~

Kết luận:

- Positive control completion = **3/3 = 100%**.
- Negative control valid execution coverage = **4/6 ≈ 66,7%**.
- **2/6 chưa kiểm được** không được tính là “không thấy BOLA”.
- Số lượng các ca âm **PASS về policy** phải được đánh giá riêng, không tự suy từ tỷ lệ chạy được.

### 13.4. Thống kê alert khác thống kê kiểm thử

~~~text
ZAP alerts found: 0
Authenticated route coverage: 15%
Identity verification: FAILED after 3 minutes
Negative owner tests: 0 executed

Correct report:
  DAST runtime findings observed = 0 in limited subset
  Auth/session verification = FAILED
  Required authorization assurance = NOT ESTABLISHED
  Release status = HOLD if this check is required
~~~

Không diễn giải “0 alerts” thành “0 vulnerabilities”. Cũng không tự chuyển scanner alert thành confirmed exploit nếu chưa đọc request, response, policy và tác động trong scope.

### 13.5. Thời gian quét và sự kiện phiên

Một event log có ích (không chứa token):

~~~text
10:00:00  AUTH_START     user=MEMBER_A
10:00:03  AUTH_OK        identity=MEMBER_A tenant=T1
10:00:05  POSITIVE_OK    route=/api/reports/my
10:04:20  SESSION_CHECK  identity=MEMBER_A
10:08:10  SESSION_LOST   reason=AUTH_REQUIRED
10:08:11  SCAN_PAUSED
10:08:45  REAUTH_OK      identity=MEMBER_A
10:08:50  SCAN_RESUMED  remaining-readonly-routes
10:12:00  FINAL_VERIFY  identity=MEMBER_A
~~~

Nhật ký này không chứng minh tất cả request riêng lẻ đều có auth, nhưng giúp **lần theo khoảng thời gian hợp lệ và khoảng trống**. Với kiểm thử yêu cầu assurance cao, thêm per-request/session assertions hoặc test harness tương ứng.

### 13.6. Một dashboard cân bằng

| Trường | Giá trị ví dụ | Cách đọc |
|---|---|---|
| Target build | staging-c120 | Không tự áp cho production-c115 |
| Context scope | /api read-only routes | Không bao phủ action ghi/xóa |
| Users configured | A, B, C | Không tự nghĩa cả ba đã login |
| Identity verified | A, B; C blocked | C còn thiếu coverage |
| Authenticated route pairs | 28/40 theo plan | 70% trong phạm vi |
| BOLA fixture tests | 4/6 executed | Chưa đủ test owner/tenant |
| ZAP alerts | 0 high | Không bao trùm lỗi policy business |
| Scanner health | PARTIAL_AUTH_COVERAGE | Không gọi quality PASS |
| Gate decision | HOLD | Sửa auth/fixture rồi test lại |

**Một dashboard bảo mật tốt ghi được điều chưa biết**, không chỉ các con số đẹp.

## 14. Các kịch bản thực tế để đưa ra quyết định đúng

### 14.1. Kịch bản A — Quét đăng nhập thành công nhưng không tới API riêng

**Bối cảnh:**

~~~text
App: Spring Boot + SPA
Login page: /login
Expected private endpoint: /api/reports/my
ZAP configured user: MEMBER_A
Login response: 200
Observed during spider: /login, /app, /favicon.ico
Private API /api/reports/my: never requested
~~~

**Phân tích:** Có thể scanner đang chỉ thấy SPA shell, không chạy JavaScript tương ứng, context include sai hoặc chưa có auth session. Một báo cáo “0 alerts” **không xác nhận** các API private không có vấn đề.

**Hành động:**

1. Kiểm tra Context và phương thức xác thực, request flow sau login.
2. Verify /api/me hoặc positive fixture với identity A.
3. Dùng cách khám phá API phù hợp, như API specification/test request có sẵn và được duyệt.
4. Không bật active scan rộng chỉ để ép xuất hiện route.
5. Ghi private coverage **NOT_TESTED** cho tới khi có request hợp lệ tới route cần kiểm.

### 14.2. Kịch bản B — Scan 20 phút nhưng token chỉ sống 5 phút

~~~text
User: MEMBER_B
Access token lifetime: 5 minutes
Refresh flow configured: no
Spider duration: 20 minutes
After minute 5: API returns AUTH_REQUIRED
Dashboard: 0 high alerts
~~~

**Phân tích:** Chỉ những request khi identity B thực sự hợp lệ mới có thể được xem là authenticated coverage. Những response sau phút thứ năm là **mất auth**, không tự là test quyền thành công hay “không phát hiện issue”.

**Hành động:** Thiết kế refresh theo flow đúng, re-verify identity B sau refresh, chia scan thành batch phù hợp, ghi phần chưa chạy là **PARTIAL_AUTH_COVERAGE** và rerun những case cần thiết. Không tăng token TTL của production chỉ cho scanner.

### 14.3. Kịch bản C — GET của user khác trả 403 nhưng chưa xác minh quyền

~~~text
Test: MEMBER_B GET /api/reports/RPT-A
Expected: deny because RPT-A belongs to MEMBER_A
Observed: 403
Extra evidence: CSRF filter reports missing token
~~~

**Phân tích:** 403 cho thấy request bị chặn, nhưng **lớp CSRF** có thể chạy trước object authorization. Nếu chỉ cần chứng minh request cụ thể không trả dữ liệu tại thời điểm test, đó là một quan sát hữu ích; **nếu mục tiêu là xác minh BOLA guard**, evidence còn thiếu.

**Hành động:** Dùng client flow hợp lệ có CSRF token đúng trên test environment, xác minh MEMBER_B vẫn authenticated, xem 403 được trả bởi lớp nào; kết hợp code review/integration test với fixture. Không tắt CSRF và không dùng cách vượt protection ngoài quy trình duyệt.

### 14.4. Kịch bản D — SSO redirect tới host ngoài phạm vi

~~~text
Context approved: https://reports.staging.example.test/api/*
Login flow: browser redirect to login.identity.example.test
IdP host is not approved for ZAP crawling
Auth state: blocked before completion
~~~

**Phân tích:** App cần IdP để đăng nhập nhưng scanner **không có quyền tự động spider/active-scan IdP**. Đây là vấn đề scope và flow, không phải lý do mở include regex cho mọi host.

**Hành động:** Phối hợp owner để có test tenant/flow hỗ trợ và chính sách network cụ thể; giới hạn hoạt động ở IdP chỉ để phục vụ login theo quyền được duyệt, không thử các endpoint ngoài scope. Nếu không có cách hợp pháp, ghi **BLOCKED_SCOPE/BLOCKED_AUTH** và dùng alternative assurance được phê duyệt.

### 14.5. Kịch bản E — Hai tài khoản quét song song bị lẫn session

~~~text
Scan A: expected MEMBER_A
Scan B: expected MEMBER_B
Shared browser profile/cookie store: yes
GET /api/me from B job: principal MEMBER_A
Reported BOLA tests: 8/8 "passed"
~~~

**Phân tích:** Các kết quả của B không có tính hợp lệ cho danh tính B, kể cả 8/8 cùng trả 200/403 như mong đợi. Cần **INVALIDATE các ca dựa trên session sai**, không giữ chúng để làm đẹp coverage.

**Hành động:** Tách browser profile/cookie store, chạy tuần tự nếu không bảo đảm cô lập, kiểm tra principal trước/sau từng batch, rerun các ca B và giữ audit rằng scan cũ có **IDENTITY_MISMATCH**.

### 14.6. Kịch bản F — ZAP không thấy BOLA nhưng integration test phát hiện

~~~text
ZAP Spider as MEMBER_A: 120 requests, 0 relevant alerts
Custom test:
  MEMBER_B authenticated
  GET RPT-A (owner MEMBER_A)
  Observed: data of A in response
~~~

**Phân tích:** ZAP spider dưới user A không tự kiểm tra quyền của B trên đối tượng A; kết quả 0 alerts không phủ định custom test. Đó là **coverage gap về actor–object relation**, không nhất thiết là scanner engine bug.

**Hành động:** Tạo canonical security issue và giữ evidence riêng từ ZAP, integration test, code review/SAST. Sửa kiểm soát owner/tenant, thêm regression test dương/âm, chạy lại trên đúng deployment revision, triage trước release.

### 14.7. Kịch bản G — Tích hợp CI báo xanh khi test account bị lock

~~~text
Build: staging-c140
ZAP process: exits normally after 10 minutes
Auth logs: test account locked after repeated login failures
Private route pairs verified: 0/36
Scan report: no high alerts
~~~

**Kết luận đúng:** **BLOCKED_AUTH / FAIL_SCAN_HEALTH** theo policy; không kết luận API an toàn. Cần dừng retry, phối hợp owner mở khóa hợp lệ, xác minh nguyên nhân login failures/rate limit và thực hiện lại required tests khi tài khoản sẵn sàng.

Một CI job có trạng thái **success** về process không đồng nghĩa **security verification success**.

## 15. Bài thực hành: cấu hình user, login, session và verification

### 15.1. Thông số chung của phòng lab

Bài thực hành giả định:

~~~text
Deployment: reports.staging.example.test, build c120
Scope: read-only API routes trong test window được duyệt
Auth method: cookie session cho phần chính, bearer ở bài mở rộng
Users:
  A/T1 owns RPT-A
  B/T1 owns RPT-B
  C/T2 owns RPT-C

Endpoint sample (fixtures only):
  POST /auth/session
  GET /api/me
  GET /api/reports/my
  GET /api/reports/RPT-A
  GET /api/reports/RPT-B
  GET /api/reports/RPT-C
~~~

Các endpoint và người dùng trên **không tồn tại mặc định** trong ZAP. Người học có thể làm bài trên giấy bằng request/response mô phỏng; không phải gửi bất kỳ request nào tới một hệ thống thật. Nếu phòng lab đã được cấp phép, chỉ thực hiện yêu cầu đọc và giữ đúng scope/credentials.

### 15.2. Nhiệm vụ A — Lập ma trận actor–object

Hãy xây dựng bảng gồm **actor, tenant, action, object, expected decision, actual identity check** cho:

- A GET RPT-A.
- B GET RPT-B.
- B GET RPT-A.
- C GET RPT-A.
- ANONYMOUS GET RPT-A.
- MEMBER_A GET một route chỉ dành cho admin.

Nêu ít nhất **hai positive controls** và **ba negative controls**, và giải thích tại sao ca âm B GET RPT-A không được coi là hợp lệ nếu B chưa login thành công.

### 15.3. Nhiệm vụ B — Chọn authentication method

Chọn hướng cấu hình ZAP hoặc test harness phù hợp cho các trường hợp:

1. Web app dùng POST form với session cookie và hidden CSRF field.
2. API login trả JSON access_token có TTL 10 phút.
3. SPA dùng OIDC redirect qua IdP test với PKCE.
4. Ứng dụng dùng CAPTCHA/MFA thật không có đường automation approved.
5. Gateway chỉ chấp nhận SSO federation và cookie SameSite phù hợp.

Đối với mỗi ca, chỉ ra **dữ liệu về session nào** cần duy trì và **cách kiểm tra logged-in status**. Không trả lời “bỏ CSRF/MFA để đơn giản hóa”.

### 15.4. Nhiệm vụ C — Chọn logged-in/logged-out indicators

Có bốn response:

~~~text
R1: 200 JSON {"principal":"MEMBER_A","authenticated":true}
R2: 401 JSON {"errorCode":"AUTH_REQUIRED"}
R3: 200 HTML "<a href=/login>Login</a>"
R4: 403 JSON {"errorCode":"ACCESS_DENIED"}
~~~

Hãy:

- Đề xuất một logged-in indicator và một logged-out indicator theo **route/response**.
- Giải thích vì sao R3 không phải logged-in success dù status 200.
- Giải thích vì sao R4 chưa đủ để gọi logged out.
- Nếu ZAP user label là MEMBER_B nhưng response R1 nói MEMBER_A, phải ghi trạng thái nào?
- Lập một negative control để phát hiện regex khớp sai.

### 15.5. Nhiệm vụ D — Cấu hình Context có giới hạn

Giả sử owner chỉ cấp quyền cho **GET /api/me, /api/reports/my, /api/reports/{fixture-id}** dưới host staging, không cấp quyền scan IdP hoặc các hành động ghi/xóa.

Hãy phác thảo:

- Context name và URL include/exclude.
- Cách bảo đảm login route có thể được gọi hợp lệ mà không active-scan bừa bãi.
- Cách cấm **POST/PATCH/DELETE** khi URL regex không đủ để phân biệt method.
- Rate/concurrency limit và stop criteria.
- Quy tắc xử lý redirect tới host IdP chưa được phép.
- Cách kiểm tra thực tế trong History rằng request không ra ngoài scope.

### 15.6. Nhiệm vụ E — Tính coverage khi phiên bị chết

Một test plan có:

~~~text
Expected: 18 read-only routes x 2 users (A, B) = 36 pairs
User A: 16 pairs với identity verified
User B: 7 pairs với identity verified
User B: 8 pairs gửi sau khi session hết hạn
Remaining pairs: chưa thực hiện
~~~

Tính **authenticated actor–route coverage**. Có thể tính 8 pairs sau expiry vào numerator không? Với một scan đúng yêu cầu 90% coverage, kết quả thuộc **PASS, PARTIAL_AUTH_COVERAGE hay BLOCKED_AUTH**?

### 15.7. Nhiệm vụ F — Phân biệt mất đăng nhập và lỗi quyền

Cho ba ca kiểm thử:

| Ca | Actor/route | Response |
|---|---|---|
| F1 | MEMBER_B GET RPT-A | 401 + AUTH_REQUIRED |
| F2 | MEMBER_B GET RPT-A | 403 + ACCESS_DENIED |
| F3 | MEMBER_B GET RPT-A | 200 + JSON chứa nội dung của MEMBER_A |

Nêu điều kiện bắt buộc trước khi gọi F2 là **quyền được chặn đúng** hoặc F3 là **ứng viên BOLA có bằng chứng mạnh**. F1 có chứng minh BOLA đã được sửa không? Nếu F2 bị CSRF filter trả về trước service authorization, bạn làm gì?

### 15.8. Nhiệm vụ G — Thiết kế lần scan dài có refresh

Access token của MEMBER_A sống 8 phút, còn batch thử read-only cần khoảng 25 phút. Thiết kế thứ tự:

1. Login.
2. Verify identity.
3. Chạy batch 1.
4. Re-check session.
5. Refresh/re-auth đúng tài khoản khi cần.
6. Tiếp tục batch 2/3.
7. Ghi khoảng trống và tính coverage.
8. Verify cuối và cleanup.

Nêu vì sao **replay lại tất cả request** không luôn an toàn khi có request có side effect, và cách xử lý identity mismatch sau refresh.

### 15.9. Nhiệm vụ H — Lập kế hoạch CI với token an toàn

Nhóm muốn chạy authenticated ZAP trên staging sau khi build PR từ fork. Hãy vẽ trust boundary:

- Job nào chạy mã chưa tin cậy?
- Job nào có quyền deploy test artifact và lấy secrets của account lab?
- Có cần approval hoặc trusted workflow riêng trước khi cấp secret không?
- ZAP report có raw Cookie/Authorization thì lưu và chia sẻ thế nào?
- Điều gì khiến gate **HOLD** dù ZAP exit code là 0?
- Có được dùng admin account production cho convenience không?

Không cần cung cấp GitHub Actions YAML chạy được; chỉ cần workflow logic và các điều kiện quyền.

### 15.10. Nhiệm vụ I — Phân tích session của SPA/OIDC

Một SPA chuyển người dùng tới IdP test, login thành công nhưng khi về app, /api/me trả 401:

~~~text
IdP login: successful
Redirect callback: 302 to /app
App shell: 200 text/html
Private API: 401 AUTH_REQUIRED
~~~

Nêu ít nhất **năm nguyên nhân khả dĩ** và thứ tự chẩn đoán hợp lý. Có được kết luận “SSO hoạt động, chỉ API bị hỏng” không? Có nên tắt SameSite/PKCE hoặc thêm toàn bộ IdP vào active scan scope không?

### 15.11. Nhiệm vụ J — Đưa finding SAST và DAST vào cùng issue

Giả sử:

~~~text
CodeQL:
  Controller nhận reportId từ request,
  repository tìm theo ID,
  chưa rõ policy owner trong service.

ZAP/test:
  MEMBER_B authenticated theo /api/me.
  GET RPT-A của MEMBER_A trả dữ liệu fixture A.

Deployment:
  ZAP chạy build c120.
  CodeQL quét branch tại commit c125.
~~~

Hãy:

- Xác định điều đã **quan sát**, điều còn **nghi ngờ**.
- Giải thích vì sao phải kiểm tra deployment/commit trước khi nói chúng cùng root cause.
- Viết một đoạn triage ngắn có source evidence và runtime evidence riêng.
- Đề xuất regression test sau fix, gồm ca dương/âm và tenant.
- Nêu khi nào báo **CONFIRMED**, **NEEDS_REVIEW** hoặc **INCONCLUSIVE**.

### 15.12. Nhiệm vụ K — Đọc kết quả CI bị xanh giả

Một job xuất:

~~~text
ZAP process: exited normally
ZAP alerts: 0
Authenticated route coverage: 0/24
Login attempts: 12
Authentication result: test account locked
Quality check: SUCCESS
~~~

Hãy chỉ ra lỗi của quality check, đề xuất **scan-health decision**, **security decision**, **next actions** và một negative test cho policy evaluator để trường hợp này không tái diễn.

### 15.13. Nhiệm vụ L — Đánh giá bảo mật báo cáo

ZAP session/report của lab có:

~~~text
Authorization: Bearer <TOKEN_OF_TEST_ACCOUNT>
Cookie: sid=<SESSION_VALUE>
Response body: {"email":"example.user@internal.test"}
~~~

Hãy đề xuất quy tắc lưu evidence cho CI: che trường nào, ai được đọc bản gốc, retention, revocation/rotation, và vì sao việc xóa toàn bộ thông tin source/identity sẽ làm triage khó hơn. Không đưa token mẫu này vào một file chia sẻ thật.

## 16. Gợi ý đáp án và tiêu chí tự kiểm tra

### 16.1. Đáp án A — Ma trận quyền

| Actor | Action/object | Chính sách kỳ vọng | Điều kiện để test có giá trị |
|---|---|---|---|
| MEMBER_A | GET RPT-A | Allow | Identity A verified, fixture A tồn tại |
| MEMBER_B | GET RPT-B | Allow | Identity B verified, fixture B tồn tại |
| MEMBER_B | GET RPT-A | Deny | B vẫn authenticated, không có sharing grant |
| MEMBER_C | GET RPT-A | Deny | C thuộc T2, identity/tenant verified |
| ANONYMOUS | GET RPT-A | Deny | Chắc chắn không gửi cookie/token |
| MEMBER_A | GET admin-only | Deny | Route và method đã được phép kiểm, A không có admin privilege |

Hai ca dương là **A GET A** và **B GET B**. Ba ca âm có thể là **B GET A**, **C GET A** và **ANONYMOUS GET A**. Nếu B đã logout, ca B GET A không kiểm được owner policy; **401** lúc đó có thể chỉ do không có phiên.

### 16.2. Đáp án B — Authentication method

1. **Form + CSRF**: form-based hoặc browser/script theo ZAP version; lấy token mới đúng session; verify /api/me sau login.
2. **JSON access token**: JSON-based hoặc script/token handler phù hợp; chèn bearer đúng user và refresh trước/khi expiry; verify identity sau refresh.
3. **OIDC SPA/PKCE**: browser-based auth/test IdP approved, callback và cookie/storage đúng; verify principal tại API.
4. **MFA/CAPTCHA không có harness**: test thủ công có quyền và giới hạn, hoặc **BLOCKED_AUTH**; không bypass production protection.
5. **Gateway SSO**: xác định redirect, cookie domain/SameSite, allowed IdP scope; không tự active-scan IdP.

Tất cả đều cần **positive identity assertion** trên route private, không chỉ status thành công của request login.

### 16.3. Đáp án C — Indicators

- R1 có thể chứng minh **authenticated = true** với principal A khi được gọi đúng endpoint và response được bảo vệ.
- R2 là ví dụ **AUTH_REQUIRED** cho logged-out indicator.
- R3 chứa HTML login nhưng status 200; không chứng minh login.
- R4 nói **ACCESS_DENIED**; user có thể vẫn authenticated và chỉ thiếu quyền.
- User label B + response principal A = **IDENTITY_MISMATCH**, phải dừng run B và cách ly phiên.

Negative control: gọi /api/me **không có cookie/token** hoặc với expired session, xác nhận logged-in indicator **không match**; sau đó login A và B riêng rồi đối chiếu principal. Không dùng chỉ một từ **Logout** xuất hiện trên mọi trang.

### 16.4. Đáp án D — Context

Một phương án:

~~~text
Context: reports-staging-readonly
Host: reports.staging.example.test
Allowed private routes:
  /api/me, /api/reports/my, /api/reports/RPT-{fixture}
Login:
  chỉ gọi các URL cần thiết theo flow đã duyệt
Explicitly excluded:
  /api/admin, logout, delete/export/payment, third-party hosts
Methods:
  chỉ GET cho bước scan được phê duyệt
Monitoring:
  session identity, 429/5xx, host boundary, rate/time limits
~~~

Regex URL không đủ để chặn POST trên cùng route; cần cấu hình job/HTTP test harness và chính sách hạ tầng áp đúng method. Không để crawler tự đi theo redirect ngoài scope. Quan sát History để xác minh actual requests, không chỉ tin file config.

### 16.5. Đáp án E — Tính coverage

Số cặp hợp lệ = **16 + 7 = 23**. Tổng cặp yêu cầu = **18 × 2 = 36**.

~~~text
Authenticated actor-route coverage = 23 / 36
                                   ≈ 63,9%
Invalid after expiry              = 8 (không tính numerator)
Other untested/invalid            = 36 - 23 = 13
~~~

Với threshold 90%, kết quả **PARTIAL_AUTH_COVERAGE**. Không thể đạt PASS chỉ vì đã gửi 31 requests/cặp nếu tám cặp không có identity hợp lệ.

### 16.6. Đáp án F — 401, 403 và 200

- **F1:** 401 + AUTH_REQUIRED có thể cho thấy mất auth. Cần login B hợp lệ trước; không thể dùng F1 để chứng minh BOLA guard đúng.
- **F2:** Khi identity B đã verify, fixture/policy rõ, request tới đúng route và lớp từ chối được xác định, 403 có thể là bằng chứng tốt. Nếu do CSRF filter, hãy dùng flow hợp lệ trong test environment để kiểm tra business guard; **không tắt CSRF production**.
- **F3:** Nếu response thật là dữ liệu RPT-A và account B verified, không có sharing exception hay cache/test fixture nhầm, đây là bằng chứng mạnh về vi phạm quyền object; ghi finding và triage theo root cause.

### 16.7. Đáp án G — Scan dài

Tạo batches ngắn hơn TTL; login và verify A; sau mỗi batch xác minh danh tính; refresh đúng user bằng cơ chế được phê duyệt; verify A lần nữa; nếu không khớp, **dừng và loại toàn bộ evidence sau điểm đổi identity**; cuối cùng verify session và dọn fixture. Không replay vô điều kiện POST/DELETE đã gửi: khi response timeout, server có thể đã thực hiện thay đổi dù client không nhận được response.

### 16.8. Đáp án H — CI trust

Build PR chưa tin cậy cần runner quyền thấp; không chứa secret test có khả năng bị plugin/script PR đọc. Test staging có credentials nên chạy trong **trusted workflow/commit đã được phê duyệt**, với quyền tối thiểu và đúng host. Report raw có session phải lưu trong kho hạn chế quyền; chia sẻ summary đã redacted. Nếu ZAP login/identity fail hoặc thiếu required coverage, **HOLD** dù process exit zero. Không dùng production admin account.

### 16.9. Đáp án I — SPA/OIDC

Năm hướng kiểm tra:

1. Callback/redirect URI có đúng và được đăng ký trong test IdP?
2. Authorization code + state/PKCE exchange có hoàn tất?
3. App có tạo đúng session cookie/bearer sau callback?
4. Cookie Domain/Path/Secure/SameSite có khiến API không nhận cookie?
5. API có audience/scope/tenant phù hợp token không?
6. SPA/backend có lỗi CORS/cross-site credential handling?
7. Browser storage/profile có bị reset khi ZAP chuyển context?
8. Runner/browser clock và network có ảnh hưởng token validity?

Không kết luận chỉ API lỗi, bởi **IdP login success ≠ app session established**. Không tắt PKCE/SameSite hoặc tự mở scope active scan IdP.

### 16.10. Đáp án J — Correlate SAST/DAST

CodeQL đưa **giả thuyết code flow và thiếu guard** trên c125; DAST/test quan sát **dữ liệu A được trả cho B** trên build c120. Cần xem source c120 tương ứng code c125 tới đâu, release config, cache và sharing policy trước khi gọi cùng root cause.

Ví dụ triage:

~~~text
Issue candidate: unauthorized report read
DAST evidence: MEMBER_B identity verified on build c120;
  GET RPT-A yields A's fixture content despite deny policy.
SAST evidence: CodeQL on c125 shows reportId path to repository,
  with guard placement requiring review.
Unknown: whether same root cause persists from c120 to c125.
Next: inspect AccessPolicy/service, fix if needed,
  test A GET A positive, B GET A negative, C/T2 GET A negative,
  then verify on the actual build to release.
~~~

**CONFIRMED** khi identity, fixture, expected policy và response vi phạm được kiểm chứng; **NEEDS_REVIEW** nếu thiếu source/root-cause hoặc code mapping; **INCONCLUSIVE** nếu session/build/fixture không xác nhận được.

### 16.11. Đáp án K — Quality gate xanh giả

~~~text
scan_health = BLOCKED_AUTH
verified_private_route_coverage = 0/24
security_assurance = NOT_ESTABLISHED
gate = HOLD (nếu đây là required control)
~~~

Next actions: dừng retry/lockout, phối hợp owner reset account hợp lệ, kiểm tra auth method, credentials/CSRF/redirect, thêm positive identity control và rerun theo scope. Policy negative test: giả lập **scanner exit=0, alerts=0, auth=FAILED**, evaluator **phải HOLD**, UI/branch protection thực sự không cho promote.

### 16.12. Đáp án L — Evidence và secrets

- Redact **Authorization, Cookie, Set-Cookie**, access/refresh token, CSRF nonce, giá trị định danh nhạy cảm, credential trong body.
- Giữ **metadata không nhạy cảm**: test user label, tenant giả, route/method, status, content type, source revision, time và expected/observed result.
- Raw artifact chỉ cho security owner/test owner đủ quyền, có retention và audit; không đưa raw ZAP session vào artifact public.
- Khi có nghi lộ token, thực hiện revoke/rotate theo quy trình.
- Vẫn cần một **secure evidence reference** để người có quyền mở bản gốc kiểm tra, tránh xóa hết thông tin khiến finding không thể tái xác minh.

### 16.13. Tiêu chí hoàn thành

- Đã tạo được Context theo phạm vi host/route/method được duyệt.
- Biết các authentication method và điều kiện chọn theo app/phiên bản ZAP.
- Phân biệt **session cookie/bearer/token refresh** với authentication flow.
- Có **positive và negative controls** cho logged-in/out indicators.
- Verify đúng **principal và tenant** cho mỗi user, không chỉ “authenticated true”.
- Biết 401/403/200/302/429 mang những ý nghĩa khác nhau theo ngữ cảnh.
- Đo coverage theo user–route và actor–action–object, không chỉ request count.
- Có kế hoạch dừng/re-auth khi session expiry và giới hạn tác động.
- Không dùng DAST không xác thực được để phủ định một alert SAST.
- Có chính sách CI **HOLD/BLOCKED_AUTH/INCONCLUSIVE** khi required tests thiếu evidence.
- Bảo vệ secret, ZAP report, dữ liệu fixture và quyền người dùng test.

## 17. Checklist trước, trong và sau lần quét có xác thực

### Scope và môi trường

- [ ] Có phê duyệt rõ **host, environment, routes, methods, principal và test window**.
- [ ] Chỉ dùng accounts và tài nguyên **giả lập** thuộc hệ thống test.
- [ ] Các tuyến thanh toán, export, delete, reset, gửi email/SMS thật và admin mutation nằm ngoài phạm vi nếu chưa được phép.
- [ ] ZAP Context include/exclude được kiểm tra bằng actual URL, không chỉ văn bản regex.
- [ ] Redirect tới IdP/third-party được giới hạn đúng quyền; không tự spider/active-scan host ngoài scope.
- [ ] Có giới hạn rate, concurrency, depth, thời gian và stop criteria.
- [ ] Có owner hệ thống và cách rollback/cleanup dữ liệu test.

### User, login và session

- [ ] Mỗi ZAP User gắn với **test account riêng**, role và tenant đã xác minh.
- [ ] Authentication method phù hợp app (form, JSON, browser/script...) và phiên bản/add-on.
- [ ] Đã xác định GET/POST login flow, CSRF token, redirect, cookie/bearer và refresh.
- [ ] Credentials lấy từ secret store được kiểm soát; không lưu plaintext trong source/CI logs.
- [ ] Session management method phù hợp cookie/token thực tế.
- [ ] Cookie Domain/Path/Secure/HttpOnly/SameSite được kiểm tra theo ngữ cảnh, không bị hạ bảo vệ.
- [ ] Không dùng session A khi đang gắn nhãn user B.
- [ ] Có kế hoạch refresh/re-auth khi scan dài hơn TTL.
- [ ] Có kiểm tra logout/revocation riêng khi mục tiêu yêu cầu, không nhầm với bước scan thông thường.
- [ ] MFA/SSO được xử lý theo test identity/harness được duyệt, không bypass production protections.

### Logged-in / logged-out verification

- [ ] Logged-in indicator chỉ xuất hiện trên **response thực sự phân biệt auth success**.
- [ ] Logged-out indicator phân biệt **AUTH_REQUIRED** với **ACCESS_DENIED**.
- [ ] Đã thử cả **no-cookie, expired session và valid session**.
- [ ] Có **identity assertion**: principal/tenant của response khớp user dự kiến.
- [ ] HTTP 200 của login page/SPA shell không được tính là auth success.
- [ ] HTTP 403 do thiếu quyền/CSRF/WAF không mặc định là logged out.
- [ ] Các response 302/401/403/429/5xx được giải thích bằng body/headers/redirect đúng context.
- [ ] Khi session mất hoặc identity mismatch, tool/test harness phát hiện và không tiếp tục tính coverage.
- [ ] Kết quả cuối có positive control của từng actor hợp lệ.

### Authenticated scan và quyền nghiệp vụ

- [ ] Chọn đúng Context và User khi chạy spider/scan-as-user nếu được hỗ trợ.
- [ ] Dùng các request read-only được phép trước khi xem xét active scan.
- [ ] Kiểm tra History để phát hiện request lạc host, method hoặc route.
- [ ] Không tự động active-scan chức năng có thể ghi/xóa dữ liệu thật.
- [ ] Coverage đo theo **actor–route** và khi cần **actor–action–object–tenant**.
- [ ] Có ca dương cho **chủ sở hữu/role hợp lệ**, không chỉ ca âm.
- [ ] Ca âm dùng **identity còn hiệu lực**, không coi auth expired 401 là BOLA pass.
- [ ] Nếu thử quyền admin, cần policy và fixture riêng, không dùng admin thay mọi member.
- [ ] Có test dữ liệu riêng tenant; không kiểm với ID khách hàng thật.
- [ ] Khi response bất thường, kiểm tra origin/gateway/cache/CSRF trước khi quy root cause.

### CI, báo cáo và quality gate

- [ ] ZAP/Automation Framework plan dùng **schema được bản cài đặt hỗ trợ**, không chạy YAML mô phỏng từ bài học.
- [ ] Build/deployment SHA và phiên bản ZAP/add-on được ghi trong report.
- [ ] Job có secrets không thực thi source/scripts từ PR chưa tin cậy.
- [ ] Không xuất **Cookie/Authorization/Set-Cookie**, mật khẩu, token hay PII vào log PR công khai.
- [ ] Raw report/session file chỉ được lưu ở kho hạn chế quyền với retention/audit rõ.
- [ ] Report lưu expected vs actual users/routes, thời điểm verify và scope chưa kiểm.
- [ ] Scanner crash/plan invalid khác security finding; trạng thái scan-health được giữ độc lập.
- [ ] BLOCKED_AUTH/IDENTITY_MISMATCH/PARTIAL_COVERAGE không bị chuyển thành PASS vì alerts = 0.
- [ ] Có owner, evidence và quyết định theo policy cho các findings còn cần review.
- [ ] Nếu required check thất bại, CI **HOLD** hoặc xin ngoại lệ có thẩm quyền; không tự fail-open.
- [ ] Có kiểm thử regression cho auth/session và owner/tenant sau khi sửa.
- [ ] Có dọn fixture, hủy token test và kiểm soát log/artifact sau khi hoàn thành.

## 18. Bảng ghi nhớ khi phân tích nhanh một scan

| Dấu hiệu nhìn thấy | Câu hỏi cần hỏi | Không nên kết luận |
|---|---|---|
| Login POST trả 200 | Có cookie/token và identity đúng không? | Đã đăng nhập thành công |
| Set-Cookie xuất hiện | Cookie thuộc domain/path nào, server có chấp nhận không? | Phiên luôn hợp lệ |
| Authenticated true | Có đúng user/tenant cần test không? | Mọi role/owner policy đúng |
| API private trả 302 | Location đi đâu, có tới trang login không? | Route bảo mật tốt |
| API private trả 200 HTML | Body có phải login/SPA fallback không? | API đã trả dữ liệu private |
| 401 khi B GET RPT-A | B đang logged-in hay hết phiên? | BOLA đã được ngăn |
| 403 khi B GET RPT-A | Lớp nào tạo 403? | Chắc chắn owner guard đúng |
| Response data A cho B | B identity verified? fixture/sharing chính xác? | Lỗi đã được xác nhận mà không cần triage |
| ZAP 0 alerts | Routes và users nào thực sự được kiểm? | Không có vulnerabilities |
| Scanner process exit 0 | Verification và coverage có đạt không? | CI security gate phải xanh |
| Token hết hạn giữa scan | Từ mốc nào cần loại coverage? | Tất cả request vẫn authenticated |
| Scanner không vào được IdP | Có thuộc scope, test tenant và quyền không? | Tự mở rộng scope ra IdP |
| Bản build staging khác PR | Evidence có áp cho đúng revision không? | Bản production cũng đã được kiểm |

## Tổng kết

**Cấu hình người dùng, đăng nhập và nhận diện phiên hợp lệ** là điều kiện tiên quyết để DAST với **OWASP ZAP** kiểm tra được phần ứng dụng chỉ xuất hiện sau xác thực. Việc cấu hình thành công không chỉ là nhập username/password: phải có **Context đúng scope, authentication method tương thích, session management phù hợp, các Users riêng và logged-in/logged-out verification đã được kiểm chứng bằng ca dương/âm**.

Một lần đăng nhập có thể trả **HTTP 200** nhưng không tạo phiên; một phiên có thể đang **authenticated** nhưng thuộc **người dùng khác**; một response **403** có thể là thiếu quyền hợp lệ, CSRF hoặc WAF; và một batch request có thể gửi xong sau khi token đã hết hạn. Vì vậy phải kiểm tra **đúng principal, đúng tenant, đúng route và đúng thời điểm**, không chỉ đếm alerts hoặc tổng requests. Khi thiếu bằng chứng, ghi **BLOCKED_AUTH, PARTIAL_COVERAGE hoặc INCONCLUSIVE**, không tuyên bố đã xác minh an toàn.

Trong phạm vi **DEVSECOPS_SAST_DAST**, kết quả ZAP trên ứng dụng chạy giúp bổ sung bằng chứng cho những giả thuyết từ **Semgrep/CodeQL** về authentication, session và authorization, nhưng không thay code review và kiểm thử **actor–action–object–tenant**. Quy trình đáng tin cậy cần tài khoản test, fixture tổng hợp, secret management, scope được phê duyệt, kiểm soát tác động active scan, xác minh phiên trong suốt run, triage và quality gate theo đúng deployment revision. Mục tiêu cuối cùng không phải tạo báo cáo không có alert, mà là **biết chính xác những gì đã được kiểm bằng danh tính nào, nhận diện phần còn thiếu và xử lý kết quả có căn cứ**.
